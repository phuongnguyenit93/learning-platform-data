# Cấu hình công cụ qua đối số, biến môi trường và tệp

Một công cụ dòng lệnh có thể nhận cùng một tùy chọn theo nhiều đường: người dùng gõ `--timeout 30` khi chạy, tiến trình nhận `TOOL_TIMEOUT_SECONDS=30` từ môi trường, hoặc công cụ đọc `timeout_seconds = 30` trong tệp cấu hình. Cả ba đều cung cấp **dữ liệu cấu hình**, nhưng chúng khác nhau về thời điểm áp dụng, phạm vi ảnh hưởng, khả năng lưu lại, quyền truy cập, bảo mật và cách ghi đè. Nếu không phân biệt được các nguồn này, một lệnh có thể chạy khác nhau trên laptop, terminal tích hợp IDE, container, CI và Windows service dù câu lệnh trông giống hệt.

Bài thuộc chương **Môi trường công cụ**, trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát; thực hành script, tiến trình và PATH; phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Trọng tâm bài này là **cách chọn, kết hợp và xác minh cấu hình của một công cụ**, không phải cú pháp riêng của một sản phẩm nhất định.

**Sau bài học, bạn có thể:**

- Phân biệt **đối số/tùy chọn dòng lệnh**, **biến môi trường** và **tệp cấu hình** theo nơi lưu và thời điểm được đọc.
- Đọc tài liệu của một công cụ để xác định **tên tùy chọn, giá trị mặc định, thứ tự ưu tiên và khả năng ghi đè** thay vì áp dụng một thứ tự chung do mình đoán.
- Thiết kế quy tắc ưu tiên có ví dụ kiểm chứng và xử lý đúng các trạng thái **không có giá trị, chuỗi rỗng và giá trị hợp lệ**.
- Dùng quoting và argument boundaries phù hợp trong Bash, PowerShell và CMD để giữ nguyên dữ liệu.
- Giải thích vì sao child process kế thừa environment nhưng không tự đọc profile hoặc cấu hình User/Machine theo cách bạn mong đợi.
- Chọn định dạng, vị trí, quyền và cơ chế validation cho tệp cấu hình.
- Tránh đưa token/password vào command history, process arguments, log hoặc tệp cấu hình không được bảo vệ.
- Thử nghiệm cấu hình bằng script **chỉ in trạng thái đã xác minh**, không tạo thay đổi hệ thống.
- Chẩn đoán tình huống “đặt đúng biến mà công cụ vẫn không nhận”, “flag không có tác dụng” hoặc “chạy trên CI khác local”.

## 1. Ba nguồn cấu hình được sử dụng như thế nào?

| Nguồn | Ví dụ | Được truyền bằng | Thời gian tồn tại điển hình |
| --- | --- | --- | --- |
| Đối số/flag | `mytool --mode summary` | Danh sách đối số khi tạo process | Gắn với một lần gọi |
| Biến môi trường | `TOOL_MODE=summary` | Environment block của process | Theo process và các child được tạo sau, tùy launcher |
| Tệp cấu hình | `mode = "summary"` | Nội dung trên filesystem hoặc nguồn config khác | Có thể tồn tại qua nhiều lần chạy |
| Mặc định nội bộ | `mode = "summary"` trong code | Giá trị trong chương trình | Theo phiên bản/chính sách của công cụ |

Ba nguồn đầu có thể chứa **cùng ý nghĩa nghiệp vụ** nhưng không đồng nghĩa. Một tệp có `TOOL_MODE=summary` không tự động trở thành environment variable; một biến môi trường có tên `TOOL_MODE` không khiến mọi công cụ tự đọc nó. Chỉ **công cụ có logic nhận và giải mã nguồn đó** mới áp dụng giá trị.

### 1.1. Luồng dữ liệu khi công cụ khởi chạy

~~~text
User / shell / task runner
          |
          +-- Command arguments ------+
          |                           |
          +-- Process environment ----+--> Application configuration loader
          |                           |           |
          +-- Config file path -------+           v
          |                               Parse -> merge -> validate
          +-- Defaults / built-in ----------------|
                                                  v
                                          Effective configuration
                                                  |
                                                  v
                                          Execute the operation
~~~

Một mô hình hợp lý là công cụ **thu thập nguồn**, **kết hợp theo hợp đồng**, **kiểm tra kiểu/giá trị**, sau đó mới thực hiện I/O. Nguồn đọc sau không tự động có ưu tiên cao hơn: thứ tự ưu tiên là quyết định rõ ràng của công cụ.

### 1.2. “Cấu hình” khác “quyền”

`TOOL_OUTPUT_DIR=C:\Reports` hoặc `--config /etc/mytool/config.toml` là các chuỗi chỉ ra vị trí. Chúng **không cấp permission** cho tiến trình. Quyền đọc tệp cấu hình và ghi output vẫn phụ thuộc identity/token, ACL, owner, filesystem và chính sách hệ điều hành.

### 1.3. Cấu hình có thể có nhiều tầng hơn ba nguồn

Công cụ thực tế có thể đọc tệp system-wide, tệp user, tệp project, cấu hình từ service manager, secret store, remote configuration, hoặc tham số được build tool truyền qua wrapper. Bài này lấy ba nguồn cơ bản làm trung tâm; khi triển khai phải **vẽ đủ các tầng thực sự có mặt**.

## 2. Vì sao công cụ hỗ trợ nhiều nguồn?

Ba nguồn giải quyết ba nhu cầu khác nhau:

- **Flag/đối số:** ghi đè có chủ đích cho một lệnh cụ thể, dễ nhìn trong script và dễ tái hiện nếu không chứa bí mật.
- **Environment:** cung cấp thông số cho nhiều child process, phù hợp CI, container, launcher hoặc ứng dụng chạy trong một session.
- **Tệp:** lưu tập cấu hình dài và có cấu trúc, có thể review, version hoặc cấp cho nhóm theo quy trình.
- **Mặc định:** giữ command ngắn khi phần lớn người dùng chấp nhận hành vi chuẩn.

Ví dụ công cụ xử lý report được cấu hình theo từng môi trường:

~~~text
Built-in defaults: mode=summary, timeout=30
Project file:      mode=verbose, timeout=60
CI environment:    TOOL_TIMEOUT_SECONDS=20
One invocation:    --mode summary

Effective values (NẾU tool quy định CLI > env > file > defaults):
    mode=summary
    timeout=20
~~~

Đây là **một giả thiết thiết kế minh họa**. Công cụ khác có thể đặt environment cao hơn flag, hoặc không cho phép ghi đè một vài trường. Đọc tài liệu và chạy test cụ thể trước khi khẳng định.

### 2.1. “Một lệnh chạy được” chưa đủ

Một script có thể hoạt động ở terminal hiện tại do shell profile đã bổ sung `PATH`, `TOOL_HOME` hoặc `TOOL_MODE`. Trong CI, launcher không chạy profile đó và tool có thể dùng default khác. Muốn workflow có thể tái hiện, cần **mô tả chính xác nguồn nào cung cấp từng giá trị**.

### 2.2. Tránh lặp cấu hình ở nhiều nơi không có chủ đích

Nếu người dùng đặt timeout trong CLI, environment và file nhưng không biết giá trị nào thắng, thay đổi có thể không có tác dụng. Một hệ thống tốt nên báo **nguồn hiệu lực** khi được yêu cầu chẩn đoán, nhưng không phơi bày secret.

## 3. Bắt đầu từ hợp đồng cấu hình, không bắt đầu từ cú pháp shell

Trước khi viết script, xác định cấu hình của công cụ gồm những key nào, kiểu gì và giới hạn ra sao. Ví dụ một công cụ demo **chỉ hiển thị cấu hình**, không chạm dữ liệu:

| Key hiệu lực | Default | Flag | Env | File | Kiểu/miền hợp lệ |
| --- | --- | --- | --- | --- | --- |
| `mode` | `summary` | `--mode` | `TOOL_MODE` | `MODE` | `summary` hoặc `verbose` |
| `timeout_seconds` | `30` | `--timeout` | `TOOL_TIMEOUT_SECONDS` | `TIMEOUT_SECONDS` | Số nguyên từ 1 đến 100 |
| `config_path` | Không có | `--config` | Không áp dụng trong demo | Không tự tham chiếu | Đường dẫn tệp được phép đọc |

Quy tắc demo:

1. Nếu không có nguồn nào đặt `mode` hoặc `timeout_seconds`, dùng default.
2. Nếu `--config` được cung cấp, đọc file theo grammar đơn giản được nêu rõ ở mục thực hành.
3. Với mỗi key, **CLI thắng environment, environment thắng file, file thắng default**.
4. Một key đã được cung cấp nhưng rỗng hoặc sai định dạng là **lỗi**, không âm thầm coi như không được cung cấp.
5. Tệp chứa key không biết đến hoặc trùng key sẽ bị từ chối trong demo.
6. Sau khi merge, validate **giá trị hiệu lực** trước khi chạy bất kỳ nghiệp vụ nào.
7. Có thể in `value + source` của **các trường không nhạy cảm** cho việc kiểm chứng.

### 3.1. Hợp đồng cần nói rõ kiểu dữ liệu

Đối số CLI, environment và phần lớn giá trị tệp đều bắt đầu từ text. Chẳng hạn `'false'`, `'0'`, `''` và **không có key** là các trường hợp khác nhau; không nên dùng một biểu thức truthiness để quyết định hết.

### 3.2. Hợp đồng cần nói rõ tác động khi lỗi

Ví dụ:

| Lỗi | Chính sách demo |
| --- | --- |
| Flag không biết | Thông báo cách dùng, mã thoát 2 |
| Flag cần giá trị nhưng thiếu | Thông báo lỗi, mã thoát 2 |
| Tệp config không đọc được | Thông báo lỗi, mã thoát 2 |
| Key config lạ hoặc trùng | Thông báo lỗi, mã thoát 2 |
| Giá trị `timeout` không hợp lệ | Thông báo lỗi, mã thoát 2 |
| Config hợp lệ | In trạng thái demo, mã thoát 0 |

Đây là quy ước của ứng dụng demo, không phải mã lỗi tiêu chuẩn của mọi công cụ.

## 4. Đối số và flag: cấu hình gắn với một lần gọi

Các công cụ thường hỗ trợ những mẫu cú pháp sau, nhưng **không phải tool nào cũng hỗ trợ tất cả**:

~~~text
mytool --mode verbose
mytool --mode=verbose
mytool -m verbose
mytool --timeout 30
mytool --config ./settings.conf
~~~

Một **option** gồm tên và giá trị khi cần, còn **positional argument** thường được hiểu theo vị trí. Hai loại này là một phần của interface mà tool tự định nghĩa.

### 4.1. Không mặc định mọi tool chấp nhận =

`--timeout 30` và `--timeout=30` có thể tương đương trong một parser nhưng khác nhau ở parser khác. Không tự thêm `=` hoặc đổi short flag nếu tài liệu không bảo đảm.

### 4.2. '--' là quy ước phổ biến, không phải bắt buộc cho mọi tool

Nhiều CLI dùng `--` để kết thúc phần options:

~~~bash
mytool --mode summary -- "-filename.txt"
~~~

Nếu tool tuân theo quy ước này, `-filename.txt` trở thành positional argument thay vì flag. Nhưng phải đọc help/reference của chính tool để biết `--` có được hỗ trợ không.

### 4.3. Một flag có thể lặp lại theo nhiều cách

Ví dụ `--include a --include b` có thể tích lũy danh sách, dùng giá trị cuối hoặc báo lỗi. Với `--mode summary --mode verbose`, không có quy tắc chung bắt buộc mọi parser lấy `verbose`. Cần mô tả trường lặp theo hợp đồng.

### 4.4. Help và version không nên phụ thuộc cấu hình phức tạp

Trong tool thân thiện với người dùng, `--help` và `--version` thường có thể chạy ngay cả khi file config hỏng. Nếu việc hiển thị help cũng cần đọc secret/config trước, UX và khả năng cứu hộ khi cấu hình sai sẽ kém. Đây là khuyến nghị thiết kế, không là quy tắc của mọi ứng dụng.

## 5. Quoting và ranh giới đối số trong shell

Shell biến text người dùng gõ thành các token/đối số gửi tới process. Cách gõ quyết định tool nhận **một giá trị có khoảng trắng** hay nhiều giá trị rời.

### 5.1. Bash

~~~bash
# Hai đối số: tên option và giá trị một chuỗi có khoảng trắng.
mytool --config "./my configs/settings.conf"

# Dùng array để giữ ranh giới từng argument.
args=(--mode summary --config "./my configs/settings.conf")
mytool "${args[@]}"
~~~

Trong Bash, `"$var"` giữ một đối số; `"${args[@]}"` giữ từng phần tử mảng thành một đối số. Unquoted expansions có thể bị word splitting và pathname expansion; đừng xây command bằng một chuỗi rồi gọi `eval`.

### 5.2. PowerShell

~~~powershell
# Chuỗi được quote là một argument:
mytool --config './my configs/settings.conf'

# Mảng argument đơn giản, không qua Invoke-Expression:
$toolArgs = @('--mode', 'summary', '--config', './my configs/settings.conf')
& mytool @toolArgs
~~~

PowerShell có ngữ nghĩa native argument passing khác giữa phiên bản và platform, đặc biệt khi có empty argument/embedded quotes. Khi script phải hỗ trợ Windows PowerShell 5.1 và PowerShell 7+, kiểm thử **process thật nhận được gì**, không chỉ nhìn cách chuỗi hiển thị.

### 5.3. CMD

~~~bat
rem Quote path chứa khoảng trắng:
mytool --config "C:\My Configs\settings.conf"

rem Trong batch, dùng %~1 để bỏ cặp dấu nháy bao quanh theo cú pháp batch.
rem Nhưng không xem %~1 là validation an toàn cho mọi input.
~~~

CMD có các pha mở rộng `%VAR%`, delayed `!VAR!`, ký tự `^`, `&`, `|`, `<` và `>`. Quote path không tự chống được mọi trường hợp injection, nhất là khi ghép command từ dữ liệu không tin cậy.

### 5.4. Không dùng shell để parse lại dữ liệu đầu vào

~~~bash
# KHÔNG làm với input do người khác kiểm soát:
# eval "mytool $user_args"
~~~

~~~powershell
# KHÔNG ghép input thành source code:
# Invoke-Expression "mytool $userArgs"
~~~

Dùng **array argument**, parser có schema và API process-launcher tách command khỏi arguments. Đối số là dữ liệu, không phải một đoạn ngôn ngữ shell cần thực thi thêm lần nữa.

## 6. Biến môi trường: cấu hình đi theo process

Một environment variable là một cặp **name/value** trong môi trường process. Chương trình chỉ nhận giá trị nếu launcher cung cấp nó và chương trình **đọc đúng tên biến** theo hợp đồng.

Ví dụ tool demo sẽ đọc `TOOL_MODE` và `TOOL_TIMEOUT_SECONDS`. Nếu caller đặt `MYTOOL_MODE` thay vì `TOOL_MODE`, chương trình không tự “đoán” hai tên tương đương.

### 6.1. Environment không phải một kho cấu hình chung được live-sync

~~~text
Launcher / terminal (E0)
       |
       +-- child A tạo lúc T0 -> environment snapshot từ E0
       |
       +-- launcher sửa TOOL_MODE thành E1 lúc T1
       |
       +-- child B tạo lúc T2 -> thường nhận E1

Child A đã chạy không tự chuyển sang E1.
Child A sửa environment của mình không cập nhật launcher.
~~~

Một số launcher có thể thay thế/bớt environment khi tạo child. Cơ chế OS cũng khác giữa Windows, POSIX và runtime khác; **mô hình thông thường là kế thừa bản sao lúc tạo**, không phải chia sẻ một dictionary liên tục được đồng bộ.

### 6.2. Environment chỉ chứa chuỗi, không tự có kiểu

~~~text
TOOL_TIMEOUT_SECONDS=30
TOOL_VERBOSE=false
TOOL_TAGS=alpha,beta
~~~

Đây là ba chuỗi; tool phải parse số, boolean và danh sách theo schema của nó. Đặc biệt `false` là text có nội dung: trong nhiều ngôn ngữ, kiểm tra “chuỗi không rỗng” không tương đương boolean false.

### 6.3. Một biến có thể là “đã đặt nhưng rỗng”

Phải phân biệt:

1. **Absent:** process không có key.
2. **Present-empty:** key có tồn tại, value là chuỗi rỗng.
3. **Present-nonempty:** key có value khác rỗng.

Tool demo coi `TOOL_MODE=""` là **lỗi cấu hình**. Tool khác có thể dùng empty string để tắt chức năng hoặc xóa giá trị từ file. Quy tắc phải được công bố; không nên âm thầm “rơi về default” khi value bị sai.

## 7. Bash: biến shell và environment được export

Trong Bash, một biến tạo bằng phép gán không nhất thiết có mặt trong environment của external child:

~~~bash
TOOL_MODE=verbose
printf 'Shell variable: %s\n' "$TOOL_MODE"

# Export để child tạo sau có thể nhận:
export TOOL_MODE
mytool
~~~

`export` đánh dấu tên biến để đưa vào environment của các command/process con trong ngữ cảnh Bash. Nó không ghi cấu hình hệ thống lâu dài và không tự sửa một Bash session khác đã chạy.

### 7.1. Đặt chỉ cho một lần gọi

~~~bash
TOOL_MODE=verbose TOOL_TIMEOUT_SECONDS=20 mytool --mode summary
~~~

Trong ví dụ gọi external executable, hai phép gán phía trước chỉ cung cấp environment cho lần gọi tương ứng theo ngữ nghĩa shell. Nếu tool dùng quy tắc **CLI > env**, effective `mode` là `summary`, còn timeout là 20.

### 7.2. Dùng subshell để giới hạn thay đổi

~~~bash
(
  export TOOL_MODE=verbose
  export TOOL_TIMEOUT_SECONDS=20
  mytool
)

# Sau subshell, biến của Bash cha được giữ như trước.
~~~

Dấu `(...)` ở Bash tạo ngữ cảnh subshell; **không nhầm** với grouping `(...)` của CMD. Bash shell child/subshell có các quy tắc riêng, nhưng mục tiêu ở đây là giới hạn tác động của các phép gán.

### 7.3. Không tự động source file cấu hình không tin cậy

~~~bash
# Không dùng cho tệp cấu hình thuần dữ liệu không tin cậy:
# source ./tool.conf
# . ./tool.conf
~~~

`source`/`.` thực thi cú pháp Bash trong **shell hiện tại**, không chỉ đọc cặp key/value. Một dòng chứa command substitution, redirection hoặc lệnh ngoài ý muốn sẽ được thực thi với quyền của shell. Với file cấu hình dữ liệu, hãy dùng parser dữ liệu có whitelist/validation.

### 7.4. Unset và chuỗi rỗng trong Bash

~~~bash
unset TOOL_MODE
printf 'Is set? %s\n' "${TOOL_MODE+x}"

TOOL_MODE=''
printf 'Is set? %s\n' "${TOOL_MODE+x}"
~~~

Khi `TOOL_MODE` unset, `${TOOL_MODE+x}` là chuỗi rỗng; khi biến được đặt dù value rỗng, biểu thức thành `x`. Đây là cách kiểm tra **sự hiện diện**, khác với kiểm tra `-n "$TOOL_MODE"`.

## 8. PowerShell: $env: và Environment provider

Trong PowerShell, phép gán:

~~~powershell
$env:TOOL_MODE = 'verbose'
$env:TOOL_TIMEOUT_SECONDS = '20'

& mytool --mode summary
~~~

sửa **Process environment** của PowerShell đang chạy; native command được tạo sau đó thường kế thừa giá trị này. `$TOOL_MODE` là PowerShell variable riêng, **không đồng nghĩa** `$env:TOOL_MODE`.

### 8.1. Kiểm tra qua provider mà không in giá trị

~~~powershell
Test-Path -LiteralPath 'Env:TOOL_MODE'
Get-Item -LiteralPath 'Env:TOOL_MODE' -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty Name
~~~

`Env:` là PowerShell PSDrive của Environment provider. Các lệnh ở trên đọc **Process scope**, không tự tra Windows User/Machine persistent registry.

### 8.2. Tạo environment riêng cho child trong PowerShell

Một cách để tránh lưu thay đổi lâu trong phiên hiện tại là chụp giá trị cũ, chỉnh Process trong `try` rồi khôi phục trong `finally`:

~~~powershell
$name = 'TOOL_MODE'
$path = 'Env:' + $name
$hadValue = Test-Path -LiteralPath $path

$old = if ($hadValue) {
    (Get-Item -LiteralPath $path).Value
}
else {
    $null
}

try {
    $env:TOOL_MODE = 'verbose'

    # Demo chỉ hiển thị; có thể thay bằng native executable đáng tin.
    "One-run TOOL_MODE is $env:TOOL_MODE"
}
finally {
    if ($hadValue) {
        $env:TOOL_MODE = $old
    }
    else {
        Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
    }
}
~~~

Trong PowerShell 7.5+, biến environment có thể tồn tại với value rỗng; PowerShell phiên bản cũ có khác biệt khi gán empty string. Nếu cần phân biệt ba trạng thái absent/empty/nonempty, test trên runtime thật và chọn cách restore phù hợp.

### 8.3. Gọi native program với argument array

~~~powershell
$arguments = @('--mode', 'summary', '--timeout', '20')
& mytool @arguments
~~~

Không ghép `$arguments` thành một source string rồi gọi `Invoke-Expression`. Khi dùng launcher/API thay cho `&`, hãy xem cách truyền environment và argument list cụ thể, đặc biệt trên Windows PowerShell 5.1.

### 8.4. Lưu User/Machine trên Windows là bước riêng

~~~powershell
# CHỈ MINH HỌA API lưu cấu hình lâu dài, KHÔNG chạy trong lab:
# [Environment]::SetEnvironmentVariable(
#     'TOOL_MODE', 'verbose', 'User'
# )
~~~

Bản User/Machine được lưu trên Windows không tự đẩy giá trị vào mọi process đã chạy. Terminal/IDE/runner cũ có thể vẫn giữ environment snapshot trước đó.

## 9. CMD và batch: SET, SETLOCAL, SETX

CMD có cú pháp environment riêng:

~~~bat
rem Chỉ sửa environment của CMD hiện tại:
set "TOOL_MODE=verbose"
set "TOOL_TIMEOUT_SECONDS=20"

rem Tool con được khởi chạy từ CMD thường kế thừa.
mytool --mode summary
~~~

`set "NAME=value"` giúp hạn chế khoảng trắng vô tình ở cuối phép gán. Một batch muốn không làm thay environment của CMD caller có thể dùng:

~~~bat
@echo off
setlocal
set "TOOL_MODE=verbose"
rem mytool --mode summary
endlocal
~~~

### 9.1. SETX không tương đương SET

`setx TOOL_MODE verbose` trên Windows được dùng để lưu cấu hình environment lâu dài cho các process tương lai trong phạm vi thích hợp, **không sửa trực tiếp environment của CMD đang chạy**. `setx` còn có những giới hạn/đặc điểm khi xử lý PATH, expansion và độ dài cần xem kỹ.

Bài này **không yêu cầu chạy setx**. Khi một tool không đọc được biến trong terminal hiện tại, sửa registry lần nữa có thể không giúp, còn dễ tạo cấu hình sai kéo dài.

### 9.2. Percent expansion và nhóm lệnh trong CMD

~~~bat
@echo off
set "TOOL_MODE=summary"
(
    set "TOOL_MODE=verbose"
    echo Current: %TOOL_MODE%
)
~~~

`%TOOL_MODE%` trong khối `(...)` có thể được mở rộng **trước khi** lệnh `set` bên trong thực thi. Delayed expansion `!TOOL_MODE!` có thể giúp trong trường hợp phù hợp, nhưng bật nó cũng có thể làm biến đổi dữ liệu chứa `!`. Đừng học thuộc một cú pháp rồi áp dụng không xét input.

### 9.3. Không dùng ENV: của PowerShell như cú pháp CMD

PowerShell: `$env:TOOL_MODE`. CMD: `%TOOL_MODE%`. Bash: `$TOOL_MODE` hoặc `${TOOL_MODE}`. Cả ba cùng đề cập environment, nhưng **mỗi shell có parser riêng**.

## 10. Khác biệt Windows, Linux/macOS và môi trường công cụ

| Thuộc tính | Windows | Linux/macOS |
| --- | --- | --- |
| Phân biệt hoa/thường tên env | Thông thường **không** | Thông thường **có** |
| Tên PATH phổ biến | `Path`/`PATH` | `PATH` |
| Dấu phân cách các entry PATH | `;` | `:` |
| User/Machine persistent env | Registry/Settings/API Windows | Startup/session/service config, không phải Windows registry |
| Shell thông dụng | CMD, PowerShell | Bash/zsh và PowerShell nếu cài |
| Home/config directory | `APPDATA`, `LOCALAPPDATA`, user profile... | `HOME`, XDG directories, app-specific conventions |

Không có quy tắc chung đảm bảo mọi công cụ trên Windows đọc `%APPDATA%` hoặc mọi công cụ trên Linux dùng XDG. Hợp đồng của từng tool và version mới là nguồn quyết định.

### 10.1. PATH không phải công tắc cấp quyền

Một tool executable xuất hiện trong PATH chỉ giúp shell **tìm** nó theo search order; không bảo đảm file tồn tại đúng phiên bản, được OS cho phép chạy hoặc binary đáng tin. Nếu command chạy trong process elevated, PATH trỏ tới directory writable bởi bên không tin cậy còn là rủi ro thực thi code trái ý.

### 10.2. HOME/USERPROFILE không phải security identity

Chỉnh `HOME`, `USERPROFILE` hay `USERNAME` làm thay đổi text trong environment, **không tự đổi UID hoặc Windows access token**. Một tool dùng biến này để xác định config file path còn phải kiểm tra quyền đọc/ghi trên đường dẫn thật.

### 10.3. WSL, container và CI là môi trường process khác

Bash trong WSL không tự dùng y hệt environment/registry Windows của một PowerShell process; container có environment riêng do runtime/orchestrator cấp, CI có runner/agent account và startup rules riêng. Đừng suy “cùng laptop” nghĩa là các process đó có cùng cấu hình.

## 11. Tệp cấu hình: dữ liệu được lưu riêng với lần gọi

Khi số lượng option nhiều hoặc cần chia sẻ cùng một tập cấu hình, file thường rõ ràng hơn một câu lệnh dài hay hàng chục environment variables.

~~~text
myproject/
  config/
    tool.conf
  scripts/
    run-report.sh
~~~

Một file demo theo grammar `KEY=VALUE` (giải thích tại mục 20) có thể chứa:

~~~text
# tool.conf — tệp dữ liệu, KHÔNG phải Bash script
MODE=verbose
TIMEOUT_SECONDS=45
~~~

Chỉ khi `mytool` được thiết kế để đọc format này, nó mới biết `MODE` nghĩa là gì. Tên file `tool.conf` không khiến shell tự tải nó; CMD, Bash và PowerShell không mặc định parse file đó khi khởi chạy.

### 11.1. Không nhầm file config với script

- **Config file:** dữ liệu để tool parser đọc và validate.
- **Shell script:** code được shell thực thi.
- **Dotenv file:** một quy ước dữ liệu thường có dòng `KEY=value` nhưng grammar và hành vi load tùy công cụ.
- **PowerShell profile, Bash rc/profile:** script startup, có thể thực thi lệnh, không là “config file thuần dữ liệu”.

Một file tên `.env` không tự thêm giá trị vào environment nếu ứng dụng hoặc launcher không hỗ trợ việc load. Dùng `source .env` trên Bash với file không tin cậy có thể **thực thi code**.

## 12. Các định dạng cấu hình thường gặp

| Định dạng | Ví dụ | Điểm mạnh | Điểm cần xác minh |
| --- | --- | --- | --- |
| JSON | `{"mode":"summary"}` | Kiểu dữ liệu, parser phổ biến | Không hỗ trợ comment theo JSON chuẩn |
| TOML | `mode = "summary"` | Dễ đọc, có kiểu và bảng | Parser/version, key trùng |
| YAML | `mode: summary` | Có cấu trúc lồng nhau | Quy tắc scalar, alias, parser/schema |
| INI | `mode=summary` | Đơn giản với cặp key/value | Không có một grammar INI phổ quát |
| Dotenv-style | `TOOL_MODE=summary` | Tiện để đưa vào env theo tool | Escaping, quote, multiline, substitution tùy loader |
| Format riêng | `MODE=summary` | Kiểm soát schema nhỏ | Phải định nghĩa grammar nghiêm ngặt |

### 12.1. Cùng ý nghĩa, nhiều cách biểu diễn

JSON:

~~~json
{
  "mode": "verbose",
  "timeout_seconds": 45
}
~~~

TOML:

~~~toml
mode = "verbose"
timeout_seconds = 45
~~~

YAML:

~~~yaml
mode: verbose
timeout_seconds: 45
~~~

Format demo của bài:

~~~text
MODE=verbose
TIMEOUT_SECONDS=45
~~~

**Không được lấy parser của format này để parse format kia.** JSON number là kiểu số sau parse; `TIMEOUT_SECONDS=45` trong format line-based bắt đầu là text `'45'` và chỉ thành số sau khi validate.

### 12.2. Comment, trùng key và thứ tự có phải quy tắc chung?

Không. Một parser có thể cấm trùng key, một parser khác lấy giá trị cuối; có parser cho comment, có parser không. Dự án nên quy định **trùng key là lỗi** nếu muốn tránh nhập nhằng. Đừng dựa vào behavior tình cờ của thư viện đã cài.

### 12.3. Encoding và line endings

File có thể là UTF-8, UTF-8 có BOM, UTF-16 hoặc encoding khác, và dùng LF/CRLF. Một Bash parser line-by-line có thể phải xử lý dấu `\r` cuối dòng của file CRLF; một PowerShell reader có thể có mặc định encoding khác theo version. **Khai báo encoding và test trên OS đích**; đừng coi file đọc sai là giá trị config hợp lệ.

## 13. Tìm tệp cấu hình ở đâu?

Các công cụ thường tìm theo một số lớp đường dẫn, nhưng thứ tự không có chuẩn chung. Ví dụ:

- `--config /path/to/file`: đường dẫn explicit do caller đưa.
- `./tool.conf`: tệp theo current working directory của process.
- User config: `~/.config/mytool/config.toml` trên môi trường theo XDG convention.
- Windows user config: thư mục thích hợp dựa trên `APPDATA` hoặc `LOCALAPPDATA`.
- System-level config: vị trí do package/service manager cung cấp.

### 13.1. Current working directory khác thư mục chứa script

Bash:

~~~bash
printf 'Current directory: %s\n' "$PWD"
printf 'Script path argument: %s\n' "$0"
~~~

PowerShell:

~~~powershell
Get-Location
$PSScriptRoot
~~~

`Get-Location` trả current location; `$PSScriptRoot` trong file script phản ánh nơi file đó được đặt. Hai giá trị có thể khác nhau nếu chạy script từ directory khác hoặc từ IDE/CI.

Một đường dẫn config tương đối như `./config/tool.conf` thường được giải quyết theo **working directory** theo hợp đồng tool; đừng mặc định theo vị trí script. Nếu cần location ổn định, xác định rõ base directory và dùng path construction API.

### 13.2. XDG Base Directory chỉ là một quy ước áp dụng khi tool hỗ trợ

Trên nhiều Linux/Unix-like application, `XDG_CONFIG_HOME` có thể cung cấp thư mục config user; nếu không đặt, convention thường dùng `$HOME/.config`. Nhưng **không phải mọi tool** thực hiện quy tắc này, và một số có lựa chọn riêng hoặc ưu tiên legacy paths.

### 13.3. APPDATA và LOCALAPPDATA trên Windows khác mục đích

`APPDATA` thường liên quan roaming application data, `LOCALAPPDATA` liên quan dữ liệu cục bộ cho user trong nhiều ứng dụng. Không hard-code ví dụ path tài khoản khác; dùng Windows known folders/API hoặc quy tắc của tool.

### 13.4. Không giả định file “hiện diện” nghĩa là “đã được nạp”

Một `.mytoolrc` trong home directory hoặc `settings.json` trong project có thể bị bỏ qua vì tool đang dùng `--config`, vì file discovery bị tắt, vì working directory khác hoặc vì parser lỗi. Khi chẩn đoán, phải biết **đường dẫn nào thực sự được đọc**.

## 14. Đường dẫn explicit và file discovery cần chính sách riêng

Nếu tool hỗ trợ `--config`, hãy phân biệt hai trạng thái:

- **Không truyền `--config`:** tool có thể dùng mặc định, tự tìm user/project file hoặc không đọc file nào.
- **Có truyền `--config path`:** tool nên đọc đúng đường dẫn, báo lỗi rõ nếu không tồn tại/không đọc được, trừ khi tài liệu quy định chính sách khác.

Trong demo của bài, **không tự tìm file ngầm**. Chỉ đọc file khi có `--config`. Điều này giúp học viên dự đoán nguồn nào tham gia merge.

### 14.1. Relative path cần được giải quyết nhất quán

Ví dụ `--config ./tool.conf`: nó thường phụ thuộc working directory. Cùng command line ở hai directory khác nhau có thể đọc hai file khác nhau. Một hệ thống reproducible nên log **path đã chuẩn hóa (khi được phép)** và working directory, không nhất thiết log nội dung file.

### 14.2. Symlink và race

Bước `Test-Path` hoặc `-f` chỉ là kiểm tra sơ bộ; file có thể bị thay thế giữa lúc kiểm tra và mở. Với tác vụ đặc quyền, việc đọc config từ directory writable bởi bên không tin cậy có thể dẫn tới thay đổi hành vi ngoài ý muốn. Dùng path/permissions/trust model tương ứng với rủi ro ứng dụng.

### 14.3. Không dùng tệp làm chỗ để thực thi code tùy ý

Một parser cho file dữ liệu nên có whitelist key, validation, cách biểu diễn rõ ràng và từ chối nội dung không hợp lệ. Không dùng `eval`, `Invoke-Expression` hoặc tự ghép script để “hỗ trợ linh hoạt” khi input là cấu hình từ project không tin cậy.

## 15. Thứ tự ưu tiên: một quyết định thiết kế bắt buộc công bố

Ta dùng ví dụ minh bạch:

<escape>CLI > Process environment > explicit config file > built-in defaults.</escape>

Dấu `>` trong câu trên biểu thị “được ưu tiên hơn”, **không phải toán tử redirect của shell**.

~~~text
Field MODE:
  CLI --mode? ----------> dùng CLI
          |
          no
          v
  TOOL_MODE set? -------> dùng env
          |
          no
          v
  config has MODE? -----> dùng file
          |
          no
          v
  built-in summary -----> dùng default
~~~

Quy tắc được áp dụng **theo từng field**, không phải “chọn một nguồn duy nhất cho mọi cấu hình”. Nếu CLI chỉ cung cấp `mode`, timeout vẫn có thể đến từ environment hoặc file.

### 15.1. Ma trận kết quả cho demo

| Default | File | Environment | CLI | Giá trị hiệu lực |
| --- | --- | --- | --- | --- |
| summary | — | — | — | summary |
| summary | verbose | — | — | verbose |
| summary | verbose | summary | — | summary |
| summary | verbose | summary | verbose | verbose |
| summary | — | verbose | summary | summary |
| summary | verbose | *(đã đặt rỗng)* | — | **Lỗi validation** |
| summary | verbose | — | *(đã truyền rỗng)* | **Lỗi validation** |

Dấu “—” ở đây nghĩa là **không có giá trị ở nguồn đó**, không phải một chuỗi literal `-`.

### 15.2. Không có thứ tự ưu tiên phổ quát

Một tool có thể chọn command line override environment; tool khác dùng environment làm “forced policy”; service manager có thể áp một tầng cao hơn; build system có thể có `--no-config` hoặc khóa một vài key. **Đừng áp quy tắc minh họa lên Git, Docker, npm, kubectl hoặc bất kỳ sản phẩm cụ thể nào** nếu chưa xác nhận tài liệu/version của chính nó.

### 15.3. Tránh phát sinh hai nguồn hiệu lực mơ hồ

Nếu trong source code có logic “đọc env nếu truthy, còn lại file”, chuỗi rỗng có thể bị coi như unset. Nếu trong code có chỗ khác lại lấy env rỗng để disable, cùng một nguồn sẽ có ý nghĩa không thống nhất. Viết **một hàm config resolution** và test nó theo ma trận.

## 16. Missing, empty, null, false và zero

Các giá trị này **không thay thế nhau**:

| Trạng thái | Ví dụ | Cần quyết định |
| --- | --- | --- |
| Chưa cung cấp | Không có flag/env/file key | Dùng lower-priority source? |
| Chuỗi rỗng | `--mode ''` hoặc `TOOL_MODE=''` | Chấp nhận hay báo lỗi? |
| Null trong format có kiểu | JSON `null` hoặc YAML `null` | Xóa giá trị, kế thừa hay lỗi? |
| Boolean false | JSON `false` | False là một giá trị có chủ đích |
| Số 0 | `--retries 0` | Zero có thể hợp lệ và khác missing |
| Text `'false'` | Environment `TOOL_ENABLED=false` | Parse boolean theo schema |
| Text `'0'` | Environment `TOOL_RETRIES=0` | Parse số, không chỉ kiểm tra truthiness |

### 16.1. Một flag hiện diện không nhất thiết có giá trị khác rỗng

~~~bash
# Đây là một argument rỗng thực sự trong Bash.
mytool --mode ''
~~~

Nếu parser chỉ viết `if [[ -n $mode ]]` để suy có flag hay không, nó có thể nhầm `--mode ''` với “chưa truyền flag”. Cần track **presence** riêng.

### 16.2. PowerShell PSBoundParameters giúp phân biệt tham số có được cấp

~~~powershell
param([string]$Mode)

if ($PSBoundParameters.ContainsKey('Mode')) {
    'Caller supplied -Mode'
}
else {
    'Caller omitted -Mode'
}
~~~

Ví dụ minh họa phải nằm ở **đầu file script hoặc scriptblock thích hợp**, vì `param` có quy tắc vị trí trong PowerShell. Phân biệt presence đặc biệt quan trọng với `-Mode ''` hoặc `-TimeoutSeconds 0`.

### 16.3. Khi nào rỗng có nghĩa là “xóa”?

Một số tool cho phép env empty string xóa giá trị của file; số khác sẽ báo lỗi. Trong demo này, empty ở `MODE`/`TIMEOUT_SECONDS` là **lỗi**. Với secret/endpoint, “rỗng” có thể báo thiếu required credential; không tự fallback sang một giá trị cũ từ file mà người vận hành tưởng đã vô hiệu hóa.

## 17. Merge từng field, map và list: phải định nghĩa riêng

Không phải mọi config field là scalar. Ví dụ:

~~~yaml
mode: summary
headers:
  X-Project: alpha
  X-Region: apac
include_paths:
  - ./src
  - ./tests
~~~

Khi CLI truyền `--include ./docs`, các cách hiểu có thể là:

1. **Replace list:** chỉ còn `./docs`.
2. **Append:** thêm `./docs` vào cuối danh sách.
3. **Prepend:** thêm `./docs` vào đầu, thay đổi search order.
4. **Union/deduplicate:** hợp nhất các giá trị duy nhất.
5. **Reject conflict:** báo lỗi nếu vừa có list trong file vừa có CLI.

Map `headers` cũng có thể được **replace nguyên map** hoặc **deep-merge theo key**. Không có quy tắc ngầm thống nhất. Nếu thiết kế parser, cần test list/map riêng, đặc biệt khi thứ tự ảnh hưởng bảo mật hoặc kết quả build.

### 17.1. Mảng PATH không nên merge như một scalar thông thường

`PATH` là danh sách directory với separator OS và thứ tự lookup có ý nghĩa. Việc nối hai PATH có thể thêm entry rỗng, duplicate, directory không tin cậy hoặc thay executable được chọn. Một chương trình muốn bổ sung PATH nên quản lý riêng, không lấy Process PATH tổng hợp ghi đè Windows User PATH.

### 17.2. Cấu hình nested có thể cần provenance theo key

Nếu từ file có `server.tls.enabled=true` còn CLI chỉ đặt `server.port=8443`, không nên báo đơn giản “toàn bộ server config đến từ CLI” khi thực tế TLS vẫn đến từ file. Cần giữ metadata nguồn ở độ hạt phù hợp.

## 18. Validation và normalization: chạy sau merge, có kiểm soát trước merge

Một pipeline thiết kế tốt thường có hai tầng validation:

1. **Khi đọc từng nguồn:** kiểm tra cú pháp, key có được hỗ trợ, duplicate, schema cơ bản, tệp có đọc được, flag có đủ argument.
2. **Sau khi chọn giá trị hiệu lực:** kiểm tra kiểu, miền giá trị, đường dẫn, quan hệ giữa các key và điều kiện nghiệp vụ.

Ví dụ demo:

~~~text
MODE in {"summary", "verbose"}
TIMEOUT_SECONDS là số nguyên thập phân trong [1, 100]
Nếu config chỉ được mở để đọc thì không yêu cầu quyền ghi.
Không có key bí mật trong file demo.
~~~

### 18.1. Một giá trị thấp ưu tiên nhưng sai có cần chặn lệnh?

Có hai chính sách:

- **Strict source validation:** file chứa key không hợp lệ bị từ chối ngay, kể cả CLI sẽ ghi đè key đó.
- **Effective-only validation:** parse file hợp lệ về cú pháp, nhưng chỉ kiểm tra miền giá trị của key sau khi merge, nên CLI có thể ghi đè giá trị sai.

Cả hai đều có tradeoff. Demo sẽ **kiểm tra cấu trúc file trước**, sau đó validate giá trị hiệu lực; tránh khẳng định một chính sách là chuẩn bắt buộc.

### 18.2. Chuẩn hóa không được giấu lỗi

Trim khoảng trắng, mở rộng `~`, normalize path hoặc đổi hoa/thường có thể thay đổi giá trị người dùng thật sự cung cấp. Cần công bố chính sách, đặc biệt với token, identifier, URL, path và boolean. Đừng âm thầm ép `timeout=abc` thành 0 rồi tiếp tục chạy.

### 18.3. Validate đường dẫn không cấp quyền

Path hợp lệ về mặt cú pháp không bảo đảm file đọc được; `Test-Path`/`-f` true cũng không bảo đảm operation thật thành công nếu ACL hoặc file đổi giữa kiểm tra và sử dụng. Chương trình phải xử lý **lỗi I/O tại điểm mở**.

## 19. Trạng thái lỗi và khả năng quan sát nguồn cấu hình

Một công cụ chỉ in `invalid config` thường chưa đủ thông tin để khắc phục. Thông báo tốt nên có **key nào**, **nguồn nào**, **yêu cầu gì** và **hành động khắc phục**, nhưng không in bí mật.

Ví dụ:

~~~text
error: TOOL_TIMEOUT_SECONDS must be an integer from 1 to 100
error: config file contains unknown key on line 7
error: --mode requires a value
~~~

Mã thoát được định nghĩa trong demo:

| Mã | Ý nghĩa |
| --- | --- |
| 0 | Help hoặc cấu hình hiệu lực hợp lệ, thực hiện demo thành công |
| 2 | CLI hoặc cấu hình sai/không đọc được |

Trong ứng dụng thật, phân biệt lỗi config, lỗi I/O công việc chính, lỗi network, lỗi validation đầu ra có thể cần nhiều mã hơn; không nên ép mọi lỗi thành 0 vì đã in một dòng cảnh báo.

### 19.1. Có thể in nguồn cấu hình mà không in value

~~~text
mode source: command-line
timeout_seconds source: process-environment
config loaded: yes
~~~

Một lệnh `--explain-config` hoặc `--check-config` sẽ hữu ích nếu tool hỗ trợ: báo key và provenance, che key nhạy cảm, validate trước khi thực hiện hành động. Không được giả định mọi tool đều có flag này.

### 19.2. Không ghi password ra console để debug

Nếu biến hoặc flag chứa token, việc log `"--token=..."`, in tất cả biến `Env:` hoặc ghi nguyên config file vào CI artifact có thể làm lộ bí mật. Trong diagnostic, hiện **present/missing**, nguồn và tên schema; nếu cần kiểm tra thêm, dùng secret store hoặc phương pháp được kiểm soát.

### 19.3. Không giấu lỗi config bằng fallback im lặng

Nếu operator chủ động đặt `--timeout abc` mà tool chuyển thẳng thành default 30 không cảnh báo, workflow có thể chạy khác ý định. Khi value không hợp lệ, **fail fast** thường an toàn hơn; nếu tool hỗ trợ fallback, phải ghi rõ điều kiện và khả năng quan sát.

## 20. Một script Bash demo đầy đủ, chỉ đọc và báo cấu hình

Script dưới đây **không chạy công cụ thật, không sửa file, không ghi registry hay gửi network**. Nó chỉ nhận flags, đọc một file config **nếu được chỉ định**, chọn giá trị theo thứ tự ưu tiên, validate và in kết quả. Lưu thành `demo-config.sh` trong thư mục thực hành riêng.

**Hợp đồng riêng của demo:**

- `MODE` trong config hoặc `TOOL_MODE` trong environment: `summary` / `verbose`.
- `TIMEOUT_SECONDS` hoặc `TOOL_TIMEOUT_SECONDS`: một số nguyên từ 1 tới 100, không có zero đầu.
- Tệp là các dòng `KEY=VALUE`, dòng rỗng hoặc comment bắt đầu `#`; key phải viết đúng uppercase và không chứa khoảng trắng.
- Trùng key, key không biết đến, dòng không có dấu `=` hoặc giá trị hiệu lực không hợp lệ là lỗi.
- Có thể truyền `--mode VALUE`, `--mode=VALUE`, `--timeout VALUE`, `--timeout=VALUE`, `--config FILE` và `--help`.
- Trùng flag cùng loại bị từ chối trong demo để tránh mơ hồ.
- Không cho positional arguments; `--` chỉ hợp lệ nếu không còn gì phía sau.
- `CLI > environment > config file > defaults` cho **từng field**.

~~~bash
#!/usr/bin/env bash
set -u

usage() {
  cat <<'USAGE'
Usage: demo-config.sh [--config FILE] [--mode MODE] [--timeout N]
       demo-config.sh --help

MODE: summary | verbose
N: integer 1..100
Precedence per key: CLI > environment > file > default
Environment: TOOL_MODE, TOOL_TIMEOUT_SECONDS
File keys: MODE, TIMEOUT_SECONDS (KEY=VALUE, no whitespace)
USAGE
}

fail() {
  printf 'config error: %s\n' "$1" >&2
  exit 2
}

# 1. Parse CLI, recording whether each flag was provided.
mode_cli_set=0
timeout_cli_set=0
config_set=0
mode_cli=''
timeout_cli=''
config_path=''

while (( $# > 0 )); do
  case $1 in
    --help)
      usage
      exit 0
      ;;
    --mode)
      (( mode_cli_set == 0 )) || fail 'duplicate --mode'
      (( $# >= 2 )) || fail '--mode requires a value'
      mode_cli=$2
      mode_cli_set=1
      shift 2
      ;;
    --mode=*)
      (( mode_cli_set == 0 )) || fail 'duplicate --mode'
      mode_cli=${1#--mode=}
      mode_cli_set=1
      shift
      ;;
    --timeout)
      (( timeout_cli_set == 0 )) || fail 'duplicate --timeout'
      (( $# >= 2 )) || fail '--timeout requires a value'
      timeout_cli=$2
      timeout_cli_set=1
      shift 2
      ;;
    --timeout=*)
      (( timeout_cli_set == 0 )) || fail 'duplicate --timeout'
      timeout_cli=${1#--timeout=}
      timeout_cli_set=1
      shift
      ;;
    --config)
      (( config_set == 0 )) || fail 'duplicate --config'
      (( $# >= 2 )) || fail '--config requires a path'
      config_path=$2
      config_set=1
      shift 2
      ;;
    --config=*)
      (( config_set == 0 )) || fail 'duplicate --config'
      config_path=${1#--config=}
      config_set=1
      shift
      ;;
    --)
      shift
      (( $# == 0 )) || fail 'no positional arguments supported'
      break
      ;;
    *)
      fail "unknown argument: $1"
      ;;
  esac
done

# 2. Parse an explicitly specified file. Never source/eval it.
mode_file_set=0
timeout_file_set=0
mode_file=''
timeout_file=''

if (( config_set )); then
  [[ -n $config_path ]] || fail 'empty --config path'
  [[ -f $config_path && -r $config_path ]] ||
    fail 'config file is missing or not readable'

  line_number=0
  while IFS= read -r line || [[ -n $line ]]; do
    line_number=$((line_number + 1))
    line=${line%$'\r'}  # Accept one CR in CRLF files.

    case $line in
      ''|'#'*) continue ;;
    esac

    [[ $line == *=* ]] ||
      fail "missing '=' on config line $line_number"

    key=${line%%=*}
    value=${line#*=}

    case $key in
      MODE)
        (( mode_file_set == 0 )) ||
          fail "duplicate MODE on line $line_number"
        mode_file=$value
        mode_file_set=1
        ;;
      TIMEOUT_SECONDS)
        (( timeout_file_set == 0 )) ||
          fail "duplicate TIMEOUT_SECONDS on line $line_number"
        timeout_file=$value
        timeout_file_set=1
        ;;
      *)
        fail "unknown config key on line $line_number"
        ;;
    esac
  done < "$config_path"
fi

# 3. Resolve each key: default -> file -> env -> CLI.
mode='summary'
mode_source='default'
timeout='30'
timeout_source='default'

if (( mode_file_set )); then
  mode=$mode_file
  mode_source='file'
fi

if (( timeout_file_set )); then
  timeout=$timeout_file
  timeout_source='file'
fi

# Presence test distinguishes an unset var from a set-but-empty var.
if [[ ${TOOL_MODE+x} == x ]]; then
  mode=$TOOL_MODE
  mode_source='environment'
fi

if [[ ${TOOL_TIMEOUT_SECONDS+x} == x ]]; then
  timeout=$TOOL_TIMEOUT_SECONDS
  timeout_source='environment'
fi

if (( mode_cli_set )); then
  mode=$mode_cli
  mode_source='CLI'
fi

if (( timeout_cli_set )); then
  timeout=$timeout_cli
  timeout_source='CLI'
fi

# 4. Validate effective values. No arithmetic parsing of user text.
case $mode in
  summary|verbose) ;;
  *) fail 'mode must be summary or verbose' ;;
esac

# 1..9, 10..99 or 100; leading zeros are rejected.
case $timeout in
  [1-9]|[1-9][0-9]|100) ;;
  *) fail 'timeout must be an integer from 1 to 100' ;;
esac

# 5. Only display non-secret demonstration values.
printf 'mode=%s (source=%s)\n' "$mode" "$mode_source"
printf 'timeout_seconds=%s (source=%s)\n' \
  "$timeout" "$timeout_source"
exit 0
~~~

### 20.1. Vì sao script theo thứ tự này?

- **Parse flags trước** để biết file nào được chỉ định; không tự tìm file ngầm.
- **Parse file bằng whitelist**: không có `source`, `eval` hay command substitution từ file.
- **Lưu presence bits** cho file và CLI để không nhầm giá trị rỗng với thiếu.
- **Dùng `${TOOL_MODE+x}`** để phân biệt environment không có biến với environment có biến nhưng rỗng.
- **Merge từng field**: một flag `--mode` không làm timeout trong env/file biến mất.
- **Validate sau merge**: giá trị hiệu lực sai sẽ trả lỗi; số nguyên được kiểm tra bằng pattern, không chạy arithmetic trên text đầu vào.
- **In nguồn đi kèm giá trị không nhạy cảm**: học viên có thể quan sát chính sách ưu tiên bằng test.

### 20.2. Những giới hạn có chủ ý

Đây là một parser **giáo dục cho hai key đơn giản**, không phải định dạng dotenv/TOML/INI phổ quát. Nó không trim khoảng trắng, không hỗ trợ quote, escaped newline, multiline, BOM hoặc duplicate trong các dạng khác; key có ký tự khác sẽ bị từ chối. Dòng có tiền tố khoảng trắng trước `#` **không** là comment hợp lệ. Với config có Unicode phức tạp, nested data, untrusted path hoặc schema lớn, hãy dùng thư viện parser chuyên dụng.

Script không tự chứng minh file config là an toàn chỉ vì `-f` và `-r` true: file có thể bị thay/permission đổi giữa kiểm tra và mở. Không sử dụng script này làm đường tải cấu hình cho một process đặc quyền khi file đến từ nơi không tin cậy.

### 20.3. Quy tắc khi mở rộng cho ứng dụng thật

Bổ sung explicit file read errors, giới hạn kích thước file, schema version, cấu hình secret riêng, logging có redaction, atomic update và kiểm tra output. Nếu code bắt đầu thực hiện các thay đổi destructive, hãy thêm dry-run/approval phù hợp và kiểm tra lại tất cả path/identity trước hành động. `exit 0` chỉ nói config demo đã được chọn hợp lệ, không chứng minh bất kỳ công việc nghiệp vụ nào đã hoàn tất.

## 21. Kiểm tra hợp đồng của Bash demo bằng một ma trận

Ví dụ tạo file `tool.conf` **trong thư mục lab mới**. Đây là thao tác ghi **một file thử nghiệm do bạn sở hữu**, không chạm registry, PATH hoặc file production:

~~~bash
cat > tool.conf <<'CONF'
MODE=verbose
TIMEOUT_SECONDS=45
CONF
~~~

Sau khi lưu `demo-config.sh` và cấp quyền chạy phù hợp theo chính sách môi trường, có thể gọi qua `bash` để không cần thay executable bit:

~~~bash
# Không có config: cả hai lấy default.
bash demo-config.sh

# File thắng defaults.
bash demo-config.sh --config tool.conf

# Env thắng file cho timeout, còn mode lấy file.
TOOL_TIMEOUT_SECONDS=20 bash demo-config.sh --config tool.conf

# CLI thắng env cho mode.
TOOL_MODE=verbose bash demo-config.sh \
  --config tool.conf --mode summary

# CLI có thể ghi đè timeout riêng.
TOOL_TIMEOUT_SECONDS=20 bash demo-config.sh \
  --config tool.conf --timeout 60
~~~

### 21.1. Giá trị kỳ vọng

| Lần thử | Effective mode | Effective timeout | Nguồn mode / timeout |
| --- | --- | --- | --- |
| Không flag/env/file | summary | 30 | default / default |
| `--config tool.conf` | verbose | 45 | file / file |
| File + env timeout=20 | verbose | 20 | file / environment |
| File + env mode=verbose + CLI mode=summary | summary | 45 | CLI / file |
| File + env timeout=20 + CLI timeout=60 | verbose | 60 | file / CLI |

Lưu ý: nếu terminal bạn đã có `TOOL_MODE` hoặc `TOOL_TIMEOUT_SECONDS`, phép thử “không env” sẽ khác bảng. Dùng subshell sạch về hai biến demo khi được phép; đừng `unset` biến thật của công cụ khác nếu không chắc phạm vi.

### 21.2. Thử các giá trị lỗi

~~~bash
# Explicit empty mode phải là lỗi, không fallback.
TOOL_MODE='' bash demo-config.sh --config tool.conf

# Number sai schema phải là lỗi.
bash demo-config.sh --timeout abc

# Missing value:
bash demo-config.sh --mode

# Unknown flag:
bash demo-config.sh --unknown
~~~

Kỳ vọng: diagnostic ở stderr, exit status `2`. Nếu muốn kiểm tra mã thoát trong Bash, chụp ngay sau lệnh:

~~~bash
bash demo-config.sh --timeout abc
rc=$?
printf 'Command exit code: %s\n' "$rc"
~~~

Đừng chạy thêm một command rồi mới đọc `$?`: nó là status của **lệnh/pipeline gần nhất**, không lưu lịch sử mã từng bước.

### 21.3. Thử file không có key và file có trùng key

Nếu file chỉ chứa `MODE=verbose` thì timeout lấy default/env/CLI. Nếu file có hai dòng `MODE=...`, demo sẽ báo duplicate ngay cả khi CLI định ghi đè mode. Đây là **strict structural validation** đã công bố ở mục 18.

### 21.4. Thử CRLF và path có khoảng trắng

Một file CRLF thông thường được demo loại bỏ một dấu CR cuối mỗi dòng. File UTF-8 có BOM, dòng chứa khoảng trắng trước `#` hoặc giá trị có khoảng trắng không thuộc grammar đơn giản của demo và có thể bị từ chối. Đường dẫn file config có khoảng trắng phải quote trong shell:

~~~bash
bash demo-config.sh --config "./my configs/tool.conf"
~~~

Điều này không tự bảo đảm file tồn tại; path được giải quyết theo working directory.

## 22. PowerShell: script chỉ đọc và phân giải cùng cấu hình

PowerShell có **parameter binding** và `$PSBoundParameters`, giúp nhận biết một named parameter có được caller cung cấp hay không. Script sau tương đương về **kết quả cấu hình** với Bash demo, nhưng dùng giao diện PowerShell `-Mode`, `-TimeoutSeconds` và `-ConfigFile` thay vì giả vờ PowerShell là Bash.

Lưu `demo-config.ps1` trong thư mục lab. File này **chỉ đọc tệp explicit, in hai giá trị không nhạy cảm và nguồn**, không ghi config/persistent environment.

~~~powershell
[CmdletBinding()]
param(
    [string]$ConfigFile,
    [string]$Mode,
    [string]$TimeoutSeconds
)

try {
    # 1. Parse a simple explicitly specified KEY=VALUE file.
    $fromFile = @{}

    if ($PSBoundParameters.ContainsKey('ConfigFile')) {
        if ([string]::IsNullOrEmpty($ConfigFile)) {
            throw 'ConfigFile cannot be empty'
        }

        if (-not [IO.File]::Exists($ConfigFile)) {
            throw 'ConfigFile is missing or is not a regular file'
        }

        $number = 0
        foreach ($line in [IO.File]::ReadAllLines($ConfigFile)) {
            $number++

            if ($line -eq '' -or $line.StartsWith('#')) {
                continue
            }

            $splitAt = $line.IndexOf('=')
            if ($splitAt -lt 0) {
                throw "Missing '=' on config line $number"
            }

            $key = $line.Substring(0, $splitAt)
            $value = $line.Substring($splitAt + 1)

            switch -CaseSensitive ($key) {
                'MODE' {
                    if ($fromFile.ContainsKey('MODE')) {
                        throw "Duplicate MODE on line $number"
                    }
                    $fromFile['MODE'] = $value
                }
                'TIMEOUT_SECONDS' {
                    if ($fromFile.ContainsKey('TIMEOUT_SECONDS')) {
                        throw "Duplicate TIMEOUT_SECONDS on line $number"
                    }
                    $fromFile['TIMEOUT_SECONDS'] = $value
                }
                default {
                    throw "Unknown config key on line $number"
                }
            }
        }
    }

    # 2. Start from defaults.
    $effectiveMode = 'summary'
    $modeSource = 'default'
    $effectiveTimeout = '30'
    $timeoutSource = 'default'

    # 3. File overrides defaults.
    if ($fromFile.ContainsKey('MODE')) {
        $effectiveMode = $fromFile['MODE']
        $modeSource = 'file'
    }

    if ($fromFile.ContainsKey('TIMEOUT_SECONDS')) {
        $effectiveTimeout = $fromFile['TIMEOUT_SECONDS']
        $timeoutSource = 'file'
    }

    # 4. Process environment overrides file.
    # Provider item existence is tested separately from its value.
    if (Test-Path -LiteralPath 'Env:TOOL_MODE') {
        $effectiveMode = (Get-Item -LiteralPath 'Env:TOOL_MODE').Value
        $modeSource = 'environment'
    }

    if (Test-Path -LiteralPath 'Env:TOOL_TIMEOUT_SECONDS') {
        $effectiveTimeout = (
            Get-Item -LiteralPath 'Env:TOOL_TIMEOUT_SECONDS'
        ).Value
        $timeoutSource = 'environment'
    }

    # 5. Explicitly supplied parameters override environment.
    if ($PSBoundParameters.ContainsKey('Mode')) {
        $effectiveMode = $Mode
        $modeSource = 'CLI'
    }

    if ($PSBoundParameters.ContainsKey('TimeoutSeconds')) {
        $effectiveTimeout = $TimeoutSeconds
        $timeoutSource = 'CLI'
    }

    # 6. Validate effective values, including deliberate empties.
    if ($effectiveMode -cne 'summary' -and
        $effectiveMode -cne 'verbose') {
        throw 'Mode must be summary or verbose'
    }

    if ($effectiveTimeout -cnotmatch '^(?:[1-9]|[1-9][0-9]|100)$') {
        throw 'TimeoutSeconds must be an integer from 1 to 100'
    }

    # 7. Only print safe demonstration values.
    "mode=$effectiveMode (source=$modeSource)"
    "timeout_seconds=$effectiveTimeout (source=$timeoutSource)"
}
catch {
    [Console]::Error.WriteLine(
        "config error: $($_.Exception.Message)"
    )
    exit 2
}
~~~

### 22.1. Ví dụ chạy

~~~powershell
# Khi PowerShell policy/host cho phép chạy script .ps1.
.\demo-config.ps1
.\demo-config.ps1 -ConfigFile '.\tool.conf'
.\demo-config.ps1 -ConfigFile '.\tool.conf' -Mode summary
.\demo-config.ps1 -TimeoutSeconds 60 -Mode verbose
~~~

PowerShell tham số được bind theo tên; không áp dụng máy móc `--mode=...` như parser Bash của bài. Nếu execution policy hoặc tổ chức không cho phép thực thi script, **không tắt/bypass bảo vệ chỉ để chạy lab**; học qua code review hoặc môi trường thử nghiệm được phê duyệt.

### 22.2. Những điểm tương đương với Bash demo

- Có default rõ `summary/30`.
- Có **file chỉ đọc khi caller chỉ định**; không tự load mọi `.env`.
- Có file key whitelist và từ chối duplicate.
- Có precedence **file → environment → CLI**.
- Có phép kiểm tra **presence** trước khi chọn nguồn.
- Có validation và trả lỗi khi giá trị hiệu lực sai.
- Có status 2 cho lỗi nhận biết được trong `try/catch` ở script entry point.

### 22.3. Những điểm không hoàn toàn tương đương

- PowerShell parameter binding có thể từ chối input sai trước khi vào `try`; mã lỗi và thông báo của binding theo runtime/host.
- `[IO.File]::ReadAllLines` xử lý BOM/encoding theo .NET runtime, khác Bash line reader; **không được hứa mọi file bytes sẽ được parse giống nhau**.
- Environment empty string có semantics khác ở Windows PowerShell 5.1 so với các phiên bản PowerShell mới như 7.5+.
- Trên Windows, environment names thông thường không phân biệt case; trên Unix-like thường phân biệt.
- `exit 2` trong **script entry point** phù hợp để báo mã lỗi ra ngoài; không dùng `exit` tùy tiện bên trong function/module library vì có thể kết thúc scope/process ngoài ý muốn.

### 22.4. Khi nào nên dùng .NET ProcessStartInfo?

Nếu một script PowerShell phải launch native child với **environment riêng**, cần giảm leak các biến từ host hoặc tránh sửa `$env:` trong process cha, có thể dùng `System.Diagnostics.ProcessStartInfo` và thiết lập argument list/environment cho child theo API/runtime. Phải kiểm tra sự khác nhau giữa .NET Framework và .NET hiện đại (đặc biệt Windows PowerShell 5.1 so với PowerShell 7+). Không tự ghép command string rồi dùng `Invoke-Expression` như một thay thế.

## 23. CMD/batch wrapper: giữ phạm vi environment và mã thoát

Trong Windows CMD, batch thường đóng vai trò **launcher** cho một tool khác. Launcher có thể đặt environment riêng, chuyển flags và nhận mã thoát, nhưng không nên mặc định nó sẽ parse file cấu hình như PowerShell/Bash.

Ví dụ một wrapper **chỉ in cấu hình demo**, không chạy executable khác:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Environment được kế thừa từ CMD cha nếu đã có.
if not defined TOOL_MODE set "TOOL_MODE=summary"
if not defined TOOL_TIMEOUT_SECONDS set "TOOL_TIMEOUT_SECONDS=30"

echo Mode configured for this CMD child: %TOOL_MODE%
echo Timeout configured for this CMD child: %TOOL_TIMEOUT_SECONDS%

rem Trong phiên bản chạy tool thật, phải chụp ERRORLEVEL ngay sau tool.
endlocal & exit /b 0
~~~

### 23.1. SETLOCAL không ghi environment cho các terminal khác

`setlocal`/`endlocal` cô lập các sửa đổi environment trong batch context. Nó không tạo User/Machine persistent variables của Windows và không đồng bộ mọi CMD đang chạy.

### 23.2. Vì sao ví dụ không tự parse file?

Batch có các bẫy percent expansion trong block, delayed expansion với `!`, quoting và cơ chế `CALL` parse lại command. Với config dài, phức tạp hoặc dữ liệu không tin cậy, nên chuyển phần parse cho công cụ/thư viện có API rõ, thay vì cố tạo một trình parse JSON/YAML bằng vài lệnh `FOR /F`.

### 23.3. Truyền mã thoát của tool được gọi

~~~bat
@echo off
setlocal

rem Khi dùng công cụ thật đã cài và có hợp đồng status rõ:
rem mytool.exe --mode summary
rem set "rc=%ERRORLEVEL%"
rem endlocal & exit /b %rc%

endlocal & exit /b 0
~~~

Đây là hai **nhánh mã minh họa**, không phải wrapper chạy tool thật. Ở phiên bản thực tế, hãy chuyển status đúng qua `endlocal & exit /b %rc%` sau khi chụp, không cho một câu `echo`/cleanup sau đó che lỗi gốc.

### 23.4. Không mở CMD elevated chỉ vì tool thiếu config

Một tool không tìm thấy file hoặc không nhận environment thường là lỗi **path, launcher, scope hoặc schema**; tăng quyền Administrator có thể không giải quyết và tăng mức độ rủi ro. Chẩn đoán trước khi nâng quyền.

## 24. Secret và dữ liệu nhạy cảm: chọn nguồn có cân nhắc

Mọi nguồn đều có rủi ro riêng, không tồn tại công thức “đưa token vào environment là an toàn tuyệt đối”.

| Nguồn secret | Rủi ro đáng chú ý | Biện pháp giảm thiểu |
| --- | --- | --- |
| CLI flag | Có thể vào shell history, process list, diagnostic, runner log | Ưu tiên secret injection hoặc kênh chuyên dụng |
| Environment | Có thể được child kế thừa, crash dump/log/debugger truy cập tùy quyền | Chỉ cấp cho process cần dùng, giảm vòng đời, không dump |
| Plaintext config file | Nằm trên đĩa, backup, Git, image layer; ACL có thể quá rộng | Secret store, quyền đọc tối thiểu, không commit |
| CI variable/secret | Có thể bị code job in ra hoặc gửi ra ngoài | Job isolation, protected variables, scoped credentials, redaction |
| Cloud/OS secret store | Có access policy và lifecycle riêng | Dùng API đúng quyền, audit, rotate và hạn chế cache |

### 24.1. Không đặt token vào ví dụ lệnh rồi chia sẻ lịch sử

~~~bash
# Anti-pattern, không dùng với token thật:
# mytool --api-token "actual-secret-value"
~~~

Một số chương trình cho phép dùng biến môi trường chứa token, file descriptor, stdin hoặc identity-based authentication. Chọn phương án **theo tài liệu của công cụ và cơ chế bảo vệ hiện có**, không phát minh một flag bảo mật mà tool không hỗ trợ.

### 24.2. Dùng environment không loại trừ rủi ro lộ secret

~~~bash
# Không nên đăng toàn bộ environment từ CI:
# env
# printenv
~~~

~~~powershell
# Không dump mọi biến trong log có secrets:
# Get-ChildItem Env:
~~~

Việc redaction/masking của CI không bảo đảm che mọi cách biến đổi secret (substring, encoding, format khác). Code chạy trong job có thể chủ động đọc environment nếu được cấp quyền, nên giới hạn danh tính/job và quyền secret ngay từ đầu.

### 24.3. File config đã version control không nên chứa password production

Một mô hình phù hợp:

~~~text
config.example.toml  --> committed, chỉ chứa schema và placeholder
config.local.toml    --> local override, được loại khỏi VCS theo policy
production secrets  --> secret store/CI/service mechanism
~~~

Một `.gitignore` giúp giảm commit nhầm **không phải biện pháp bảo mật duy nhất**: file có thể đã được track, nằm trong backup hoặc bị đọc bởi process khác. Nếu secret bị lộ, cần xử lý theo chính sách, thường gồm **revoke/rotate**, không chỉ xóa dòng khỏi Git ở commit mới.

### 24.4. Cấu hình không đáng tin có thể là một vector tấn công

Ngay cả key không mang secret có thể gây hại: `output_dir` trỏ sang file quan trọng, `plugin_path` trỏ tới code ngoài ý muốn, `shell_command` mang nội dung thực thi, `endpoint` gửi dữ liệu tới nơi khác. Validate **loại giá trị, trust boundary, quyền và side effects**, không chỉ check file có tồn tại.

### 24.5. Không log toàn bộ merged config

Một lệnh `--dump-config` nếu được thiết kế sơ sài có thể lộ password sau khi merge dù nguồn file đã bị che. Khi xây dựng tooling, có metadata `sensitive` cho mỗi key để **che value ở mọi nguồn và mọi log**, không dựa trên tên key có chứa chữ `TOKEN` hay không.

## 25. Tái lập cấu hình (reproducibility) và quản lý thay đổi

Một lệnh chạy được hôm nay chưa chắc chạy giống ngày mai nếu config file, environment hoặc binary version đã thay đổi. Muốn tái lập kết quả, cần quản lý:

1. **Command/arguments** và cách quote thực sự chuyển tới process.
2. **Tool version**, OS/shell/runtime và working directory.
3. **Effective config** và nguồn của từng field quan trọng.
4. **Config file path**, version/schema hoặc checksum khi phù hợp.
5. **Environment được cấp có chủ đích**, thay vì phụ thuộc biến vô tình từ host.
6. **Credentials và quyền truy cập** theo nguyên tắc ít nhất.
7. **Output validation**, exit status và log có redaction.

### 25.1. Một bản ghi chạy hữu ích, không chứa secret

~~~text
run_id: example-2026-12
tool: mytool (version from verified installation)
working_directory: <project workspace>
config_source: explicit file
config_schema_version: 1
effective.mode: summary
effective.timeout_seconds: 20
effective.mode_source: cli
effective.timeout_source: process-environment
secret_sources: injected by job (values omitted)
result_exit_code: 0
~~~

Đây là **template metadata**, không phải output có thật của một ứng dụng. Khi cần làm bằng chứng, dùng dữ liệu đáng tin từ hệ thống đang chạy, không ghi thông số tưởng tượng.

### 25.2. Pin version để không bị đổi parser ngầm

Một tool update có thể thay tên flags, nơi tìm file, thứ tự ưu tiên, validation hoặc cách xử lý giá trị rỗng. Vì vậy CI/release nên ghi/kiểm soát phiên bản tool theo policy, có test cấu hình sau nâng cấp. Không suy phiên bản mới chắc giữ mọi convention cũ.

### 25.3. Tránh cấu hình chỉ tồn tại trong shell profile của một người

Nếu việc chạy build cần profile riêng của developer, CI và đồng đội sẽ khó tái lập. Hãy đặt **yêu cầu cấu hình của project** thành tài liệu và script/launcher rõ nguồn; profile có thể thuận tiện cá nhân nhưng không nên là dependency ngầm của pipeline chung.

### 25.4. Thay đổi config cần review như thay đổi code khi ảnh hưởng lớn

Một key `delete_after_upload=true`, `verify_tls=false` hoặc đổi endpoint có thể làm thay đổi an toàn dữ liệu dù không chỉnh code. Với production, xét quyền sửa file/config store, quy trình review, audit, rollback và test tương tự các thay đổi quan trọng khác.

## 26. CI, container, service và IDE: mỗi launcher có một environment

| Bối cảnh | Nguồn cấu hình thực tế | Lỗi thường gặp |
| --- | --- | --- |
| Terminal cá nhân | Shell profile, user env, flags | Chạy được local vì biến vô tình đã đặt |
| Terminal tích hợp IDE | Environment do IDE host kế thừa | IDE đang giữ PATH/TOOL_MODE cũ |
| CI runner | Job/step vars, secret store, checkout config | Runner account/working directory khác |
| Container | Image defaults, runtime env, mounted config/secrets | Biến host chưa được truyền vào container |
| Linux service | systemd unit/manager, env file/app config | Không source interactive Bash profile |
| Windows service | Service account/launcher, service config | Không nhận User variables của desktop user |
| Scheduled job | Task scheduler, shell được chạy, working directory | Không có HOME/PATH như phiên interactive |
| Remote command | SSH/WinRM session, remote account | Không tự có mọi biến và quyền của local shell |

### 26.1. CI job cần khai báo dependency tường minh

Một job build nên xác định tool/version, file được cung cấp, environment cần thiết, working directory và credential source. Tránh dựa vào một `~/.bashrc` hoặc PowerShell profile trên máy developer.

Nếu script cần `TOOL_TIMEOUT_SECONDS` mà CI không cấp, hãy có default được công bố hoặc fail một cách rõ ràng. Không đọc secret bằng cách dump tất cả `env` ra log để “xem có gì”.

### 26.2. Container: image environment và runtime environment

Một container image có thể khai báo default environment, còn launcher/orchestrator có thể cung cấp giá trị khi tạo container. Container không tự lấy toàn bộ environment của terminal host theo ý người dùng; cần biết chính xác biến nào được forward.

Ví dụ một lệnh **chỉ minh họa cách cấp env**, không thực thi container trong bài:

~~~bash
# Chỉ khi Docker và image được phê duyệt, không dùng secret thật:
# docker run --rm -e TOOL_MODE=verbose my-example-image
~~~

Một `--env-file` của container runtime không mặc nhiên có cùng grammar với Bash `source` hay một format dotenv loader cụ thể. Đọc tài liệu của runtime/version khi chọn cú pháp, escaping và precedence.

### 26.3. Image config khác secret injection

Đóng password production vào Dockerfile/image layer có thể để lại dữ liệu lâu dài trong image cache/distribution. Secret cho container nên được cấp qua cơ chế được phê duyệt tại runtime, hạn chế quyền đọc và vòng đời, không ghi vào layer của image.

### 26.4. Service process không bắt buộc đọc user shell profile

Một systemd service có thể chạy với user riêng và tập environment do manager/unit khai báo; Windows service có service account và process environment từ launcher. Trong cả hai trường hợp, **đặt biến ở terminal của người quản trị không tự sửa môi trường của service đang chạy**.

### 26.5. IDE và Windows Terminal có thể giữ snapshot cũ

Nếu User PATH hoặc biến Windows được lưu sau khi IDE/Windows Terminal host đã mở, terminal mới được tạo bên trong host cũ có thể tiếp tục thấy environment cũ. Kiểm tra Process và nguồn persisted riêng; restart đúng host/launcher theo quy trình trước khi ghi PATH lần nữa.

### 26.6. Profile, config file và environment cần được nêu riêng

PowerShell profile có thể gán `$env:TOOL_MODE` lúc shell khởi động; file `tool.conf` có thể được đọc khi app chạy; Windows User variable được lưu lâu dài cho process mới. Ba đường này tạo ra cùng một string hiệu lực trong một phiên, nhưng **nguồn gốc, quyền và thời điểm** rất khác nhau. Một báo cáo có provenance giúp tìm lỗi nhanh hơn.

## 27. Quy trình chẩn đoán khi công cụ không nhận cấu hình

Khi một giá trị trong file hoặc environment “không có tác dụng”, tránh sửa thêm nhiều nguồn cùng lúc. Hãy làm tuần tự:

1. **Xác định tool và version** thực sự được chạy; kiểm tra command resolution và executable path.
2. **Xác định launcher**: Bash, PowerShell, CMD, CI, IDE, service, container hay remote host.
3. **Xác định working directory**, không suy nó là thư mục chứa script.
4. **Đọc hợp đồng cấu hình của tool/version**: tên flag, env key, file format, default, precedence.
5. **Chụp argument boundaries** bằng cơ chế test/diagnostic được phép, không in secret.
6. **Xác nhận Process environment** ngay tại process/child cần cấu hình.
7. **Phân biệt missing và empty**; xác định CLI flag có được truyền hay không.
8. **Xác định file nào thực sự được mở**: đường dẫn explicit, user/project/system discovery.
9. **Kiểm tra format và encoding**: quote, BOM, newline, key case, duplicate và unknown key.
10. **Kiểm tra thứ tự ưu tiên per key**, không xem toàn bộ cấu hình là một scalar.
11. **Kiểm tra parse kiểu**: integer, boolean, URL, duration, list, nested object.
12. **Xác minh quyền đọc file và quyền sử dụng output**, không nhầm tồn tại với permission.
13. **Kiểm tra environment do parent/launcher cung cấp**: profile, service, IDE, runner image.
14. **Chỉ dùng diagnostic có redaction** để xem nguồn hiệu lực; không dump toàn bộ env.
15. **Thử một giá trị dễ nhận biết ở Process scope** và kiểm tra cách tool chọn nguồn.
16. **Dọn/khôi phục biến demo**, không để thay đổi User/Machine registry ngoài dự kiến.
17. **Đối chiếu mã thoát, stderr và output** theo hợp đồng, không suy từ thông báo “Done”.
18. **Ghi nhận nguyên nhân, thay đổi tối thiểu và cách rollback** nếu config được lưu lâu dài.

### 27.1. Bảng triệu chứng – nguyên nhân – xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra đầu tiên |
| --- | --- | --- |
| `--mode verbose` không có tác dụng | Flag sai, wrapper bỏ argument hoặc policy khác | Kiểm tra parser/help và arguments thực |
| Đã export env nhưng tool vẫn dùng file | Tên env sai, tool không hỗ trợ hoặc file ưu tiên hơn | Kiểm tra contract/version và env của child |
| Bash variable có giá trị nhưng child không thấy | Chưa `export` | Kiểm tra export/prefix assignment cho child |
| PowerShell `$Mode` có giá trị nhưng native child không thấy | PowerShell variable không phải env | Dùng `$env:TOOL_MODE` nếu tool cần env |
| CMD `setx` báo thành công nhưng cửa sổ cũ không thấy | Persisted User value không đổi Process cũ | Kiểm tra target riêng; tạo host/process mới |
| Terminal trong IDE dùng timeout cũ | IDE host kế thừa environment trước khi sửa | So Process env trong/ngoài IDE |
| `--config config.toml` “không tìm thấy” | Working directory sai | Kiểm tra cwd và absolute config path |
| File có key nhưng tool dùng default | Sai tên, sai schema, không load file hoặc key bị override | Xem provenance và file path thật |
| File có giá trị hợp lệ nhưng môi trường rỗng | Env empty đang có precedence cao | Phân biệt presence/empty; xem policy |
| Boolean `false` vẫn “bật” | Tool dùng truthiness của string | Parse boolean theo schema |
| Timeout `08` lỗi hoặc thành số khác | Parser số/leading zero chưa quy định | Xem numeric grammar |
| PATH có directory nhưng tool không tìm được | Executable/path/case/order/permission | `Get-Command` hoặc `type -a` |
| Container không nhận biến từ laptop | Runtime không forward biến | Kiểm tra container env theo launcher |
| Service không đọc User config | Service account/home khác desktop | Kiểm tra service identity và config path |
| CI chạy khác local | Tool version, working dir, env, secrets hoặc file khác | In provenance an toàn và version |
| Config commit nhưng có secret lộ | Secret đi vào VCS/backups/log | Theo quy trình thu hồi/rotate |
| Có quyền đọc file, nhưng tool lỗi ghi | Output directory có ACL/quyền khác | Kiểm tra operation thực |
| Flag xuất hiện trong log CI có token | Lộ qua command display/args | Redact, đổi cơ chế injection và rotate |
| Config mới không thay value runtime | Process chỉ đọc lúc khởi động/có cache | Xem lifecycle/reload support |
| Runtime/OS khác parse file khác | BOM, CRLF, case, native-arg rules | Chạy test trên OS/version mục tiêu |

### 27.2. Có thể cùng lúc có nhiều lỗi

Ví dụ tool version cũ **không hỗ trợ flag**, file config đặt sai working directory, và IDE giữ env cũ. Sửa một vấn đề có thể làm lộ vấn đề khác. Giữ bảng chứng cứ: **nguồn cung cấp**, **giá trị dự kiến**, **giá trị thực tế**, **điểm áp dụng**, **mã lỗi và thời điểm**; không kết luận từ một triệu chứng.

### 27.3. Không nâng quyền để che lỗi schema

`Permission denied` khi mở config cần xem ACL/identity; nhưng `unknown option` hoặc `invalid timeout` chủ yếu là interface/schema problem. Chạy sudo/Administrator cho lỗi parse có thể tạo side effects mà không giúp command hiểu thêm option.

## 28. Năm tình huống áp dụng trong thực tế

### 28.1. Tình huống A — Local thành công, CI dùng timeout sai

Developer có file:

~~~text
MODE=verbose
TIMEOUT_SECONDS=60
~~~

CI job đặt `TOOL_TIMEOUT_SECONDS=20` và chạy script với `--config tool.conf` nhưng không có `--timeout`.

Theo **hợp đồng demo**, effective timeout là **20** từ environment, mode **verbose** từ file. Developer chỉ nhìn file và tin timeout 60 sẽ bị ngạc nhiên.

**Bài học:** khi có nhiều nguồn, luôn xác minh precedence **theo từng field**; đặt file trong repo không có nghĩa file thắng runtime env.

### 28.2. Tình huống B — CLI chỉ ghi đè một key

Config file có `MODE=verbose` và `TIMEOUT_SECONDS=45`. Caller chạy `--mode summary`.

Kết quả demo: mode `summary` đến từ CLI; timeout `45` vẫn đến từ file. CLI được cung cấp **không tự xóa những key khác**; một wrapper cài đặt kiểu “có CLI thì bỏ toàn bộ file” sẽ thay đổi hợp đồng.

**Bài học:** merge per field và lưu provenance.

### 28.3. Tình huống C — Env empty vô tình chặn config hợp lệ

File có `MODE=verbose`. CI pipeline tạo biến `TOOL_MODE` nhưng giá trị rỗng do một biểu thức template hoặc secret injection thiếu dữ liệu.

Nếu tool theo quy tắc demo, environment **đã cung cấp nhưng rỗng** và có ưu tiên cao hơn file; kết quả là **lỗi validation**, không phải tự fallback về verbose.

**Bài học:** empty là dữ liệu có thể mang ý nghĩa riêng. Lỗi này dễ bị giấu nếu code chỉ kiểm tra `if [ -n "$TOOL_MODE" ]`.

### 28.4. Tình huống D — IDE mở trước khi User PATH thay đổi

Một trình cài đặt bổ sung directory vào Windows User PATH, nhưng terminal tích hợp IDE mở sau đó vẫn không tìm thấy executable; terminal được mở mới từ launcher đã cập nhật lại tìm thấy.

**Phân tích:** IDE host có thể giữ Process PATH snapshot cũ và truyền cho child terminal. Không cần chạy `setx PATH ...` thêm lần nữa trước khi xác minh.

**Bài học:** **file/config persistence**, **environment trong process** và **command lookup** là ba tầng khác nhau.

### 28.5. Tình huống E — Script privileged đọc config từ project không tin cậy

Một tool quản trị chạy bằng quyền cao và tự tìm file `./tool.conf` trong current working directory. Người khác có quyền ghi workspace, vì vậy có thể đổi `output_dir` hoặc `plugin_path` để ảnh hưởng thao tác.

**Phân tích:** config discovery trong directory không tin cậy có thể trở thành **đường cấp phát hành vi cho process privileged**. Việc file có schema hợp lệ chưa bảo đảm các giá trị an toàn.

**Bài học:** kiểm soát nguồn config, ownership/ACL, đường dẫn và danh sách key có side effects; trong tác vụ nhạy cảm, ưu tiên path explicit/trusted policy và nguyên tắc đặc quyền tối thiểu.

## 29. Bài tập kiểm tra hiểu biết, có đáp án

Các bài tập dựa trên **hợp đồng của demo**: `CLI > environment > file > defaults`, `mode` là `summary/verbose`, timeout là số nguyên 1–100. Nếu đề không nói rõ một nguồn, coi nguồn đó **chưa được cung cấp**. Không áp dụng kết luận về precedence này cho mọi sản phẩm ngoài đời.

### Bài tập A — Ba nguồn có giống nhau?

Một file có dòng `TOOL_MODE=verbose`. Không có chương trình nào đọc file này, Bash cũng không `source` nó.

**Hỏi:** Biến `TOOL_MODE` có tự xuất hiện trong environment của process đang chạy không?

**Đáp án:** Không. File là dữ liệu trên đĩa; chỉ app/launcher/parser có hỗ trợ mới nạp và sử dụng.

### Bài tập B — Tính effective mode từ nhiều nguồn

Có default `summary`, file `MODE=verbose`, env `TOOL_MODE=summary`, CLI `--mode verbose`.

**Đáp án:** `verbose` từ CLI. Cả bốn nguồn có giá trị nhưng CLI cao nhất **trong hợp đồng demo**.

### Bài tập C — CLI không cung cấp timeout

File có `TIMEOUT_SECONDS=45` và env `TOOL_TIMEOUT_SECONDS=20`; CLI chỉ truyền `--mode summary`.

**Đáp án:** Mode `summary` từ CLI, timeout `20` từ env. Ghi đè mode không xóa timeout.

### Bài tập D — Không có bất kỳ override

Không có `--mode`, `TOOL_MODE` và không truyền `--config`.

**Đáp án:** Mode `summary` từ default. Đó là hành vi demo; tool thực tế có thể tự tìm file hoặc đòi option bắt buộc.

### Bài tập E — Environment đã đặt nhưng rỗng

File có `MODE=verbose`; `TOOL_MODE` **được set bằng chuỗi rỗng**; không truyền CLI mode.

**Đáp án:** Demo báo lỗi validation code 2. Không fallback sang file vì **presence** của environment có precedence cao hơn.

### Bài tập F — Empty flag

Caller chạy:

~~~bash
bash demo-config.sh --mode ''
~~~

**Đáp án:** CLI mode được cung cấp nhưng rỗng, nên demo báo lỗi, không coi là “thiếu flag” để dùng default.

### Bài tập G — Bash export

~~~bash
TOOL_MODE=verbose
bash demo-config.sh
~~~

**Hỏi:** Trong một Bash mới, có chắc child nhận biến?

**Đáp án:** Không nếu biến chỉ là shell variable chưa được export theo ngữ nghĩa thông thường. Dùng `export TOOL_MODE` hoặc assignment chỉ cho một external command.

### Bài tập H — Gán chỉ cho một external command

~~~bash
TOOL_MODE=verbose bash demo-config.sh
~~~

**Hỏi:** Phép gán này có tự lưu cấu hình cho Bash session kế tiếp không?

**Đáp án:** Không. Nó cung cấp biến trong environment cho lời gọi tương ứng, không ghi user/system persistence.

### Bài tập I — PowerShell variable khác env

~~~powershell
$TOOL_MODE = 'verbose'
& mytool
~~~

**Hỏi:** Có chắc native tool thấy `TOOL_MODE=verbose` trong environment không?

**Đáp án:** Không. `$TOOL_MODE` là PowerShell variable. Nếu tool yêu cầu environment, dùng `$env:TOOL_MODE` hoặc cơ chế launcher cấp biến.

### Bài tập J — CMD SET và SETX

**Hỏi:** `set "TOOL_MODE=verbose"` và `setx TOOL_MODE verbose` trong CMD có cùng phạm vi và hiệu lực tức thì không?

**Đáp án:** Không. `set` sửa Process CMD; `setx` thường ghi cấu hình lâu dài cho process tương lai, không tự thay environment của CMD cũ.

### Bài tập K — File được giải quyết theo đường dẫn nào?

Script ở `/home/user/project/scripts`, current directory là `/tmp`, caller truyền `--config ./tool.conf`. Demo Bash đọc đâu?

**Đáp án:** Theo working directory process: `/tmp/tool.conf`. Demo không tự resolve tương đối từ thư mục script.

### Bài tập L — Những dấu ngoặc nháy trong Bash

~~~bash
bash demo-config.sh --config "./my configs/tool.conf"
~~~

**Hỏi:** Đường dẫn trên thành mấy argument sau `--config`?

**Đáp án:** Một argument chứa khoảng trắng, nếu shell expansion diễn ra như Bash đã quy định.

### Bài tập M — Lặp flag

~~~bash
bash demo-config.sh --mode summary --mode verbose
~~~

**Đáp án:** Demo báo duplicate flag code 2. Tool khác có thể lấy giá trị cuối, tích lũy hoặc báo lỗi; phải xem contract.

### Bài tập N — Duplicate file key

~~~text
MODE=summary
MODE=verbose
~~~

**Đáp án:** Demo từ chối file do trùng `MODE`. Điều này tránh lệ thuộc vào thứ tự dòng hoặc behavior parser ngầm.

### Bài tập O — Boolean false

Một tool đọc `TOOL_ENABLED=false` và dùng điều kiện kiểm tra “string không rỗng”.

**Hỏi:** Nó đã parse boolean đúng chưa?

**Đáp án:** Chưa. Chuỗi `'false'` có nội dung; phải parse theo schema boolean với các literal được hỗ trợ.

### Bài tập P — Timeout kiểu số

Bash demo nhận `--timeout 08`. Có được tự chuyển thành 8 không?

**Đáp án:** Không trong hợp đồng demo: giá trị có zero đầu không khớp grammar 1–100 đã quy định. Không dựa vào implicit octal/decimal conversion của ngôn ngữ.

### Bài tập Q — Config file và quyền

`--config /etc/mytool.conf` trỏ tới file có thật nhưng tool không có read permission.

**Đáp án:** File tồn tại không đủ. Phải xử lý lỗi đọc dưới danh tính process thực, không mặc định sửa file thành world-readable hoặc nâng toàn bộ shell.

### Bài tập R — Secret trong flag

Một script ghi `--token real-secret` trực tiếp vào CI command line và log.

**Đáp án:** Rủi ro lộ qua logs, arguments và debugging. Ưu tiên cơ chế cấp secret được tool/CI hỗ trợ, giới hạn quyền, redaction và rotate nếu đã lộ.

### Bài tập S — IDE và host environment

Windows User PATH vừa được cập nhật, nhưng terminal mới trong IDE đang chạy lâu vẫn thấy PATH cũ.

**Đáp án:** IDE parent có thể giữ Process PATH cũ và cấp cho child. Xác minh persisted User PATH và launcher; restart đúng IDE/host phù hợp trước khi tiếp tục ghi PATH.

### Bài tập T — Một field list ghi đè ra sao?

File chứa `include_paths=[A,B]`, CLI truyền `--include C`.

**Hỏi:** Effective list là `[C]` hay `[A,B,C]`?

**Đáp án:** **Không xác định nếu thiếu hợp đồng list merge**. Tool phải định nghĩa replace/append/prepend/union hoặc reject; không suy từ thứ tự ưu tiên scalar.

### 29.1. Bảng Đúng/Sai

| Phát biểu | Đúng/Sai | Lý do |
| --- | --- | --- |
| “File `.env` tự được mọi shell nạp” | Sai | Phụ thuộc launcher/loader |
| “Mọi công cụ áp dụng CLI > env > file” | Sai | Precedence do tool định nghĩa |
| “Flag CLI chỉ tồn tại theo một lần invocation” | Thường đúng | Được cấp qua args cho process đó |
| “Environment mặc định live-sync giữa mọi process” | Sai | Có ranh giới process/lifecycle |
| “Bash variable chưa export luôn có mặt trong native child” | Sai | Cần export hoặc prefix assignment |
| “PowerShell `$Mode` giống `$env:MODE`” | Sai | Khác namespace |
| “CMD `setx` sửa ngay mọi terminal đang mở” | Sai | Persistence khác Process |
| “Không có key và key rỗng có thể mang hai nghĩa” | Đúng | Cần presence bit/schema |
| “JSON null, boolean false và text false là một” | Sai | Khác kiểu/representation |
| “Một flag mode sẽ xóa mọi key từ file” | Sai | Demo merge theo field |
| “Thứ tự list merge luôn được xác định bởi scalar precedence” | Sai | Cần contract cho list |
| “Bất kỳ file hợp lệ cú pháp nào cũng an toàn cho privileged process” | Sai | Trust/ACL/path/side effects |
| “`Get-Command` tìm thấy binary là đã xác minh publisher” | Sai | Command resolution không xác nhận trust |
| “`--config` có đường dẫn tương đối phụ thuộc working directory theo demo” | Đúng | Demo không tự resolve theo script |
| “File schema sai nên được fallback im lặng về default” | Sai | Demo fail fast |
| “Environment là secret manager an toàn tuyệt đối” | Sai | Child/log/debug có thể truy cập |
| “Nên in toàn bộ merged config để debug token” | Sai | Cần redact theo schema |
| “Cấu hình CI có thể khác cấu hình local cùng script” | Đúng | Launcher/env/version/working dir khác |
| “Mã 0 của demo xác minh config, không xác minh nghiệp vụ khác” | Đúng | Demo không thực hiện xử lý dữ liệu |
| “Thứ tự áp dụng có thể khác giữa tool/version” | Đúng | Phải kiểm tra tài liệu và test |

## 30. Checklist trước khi đưa cấu hình công cụ vào automation

- [ ] Tôi đã xác định **đúng tool/version**, không chỉ tên command trong PATH?
- [ ] Tôi đọc hợp đồng flags, environment variables, file format và default của công cụ?
- [ ] Tôi không mặc định mọi tool đều có thứ tự CLI > env > file?
- [ ] Tôi biết rõ **source priority cho từng field** trong workflow này?
- [ ] Tôi biết mỗi option được truyền như một argument riêng, kể cả khi có khoảng trắng?
- [ ] Trong Bash, tôi quote `"$var"` và dùng `"${args[@]}"` khi truyền argument array?
- [ ] Trong PowerShell, tôi phân biệt `$var` với `$env:VAR` và dùng parameter binding thích hợp?
- [ ] Trong CMD, tôi hiểu `%VAR%`, `setlocal` và nguy cơ parse sớm trong block?
- [ ] Tôi không dùng `eval` hoặc `Invoke-Expression` với config/argument không tin cậy?
- [ ] Nếu tool nhận positional bắt đầu bằng `-`, tôi xác nhận nó có hỗ trợ `--`?
- [ ] Tôi định nghĩa hành vi khi một flag/key được lặp lại?
- [ ] Tôi kiểm tra environment trong **đúng child process**, không chỉ shell cha?
- [ ] Tôi biết biến Bash cần export để native child nhận theo cơ chế thông thường?
- [ ] Tôi biết Windows User/Machine persistence không tự cập nhật mọi terminal/IDE đang chạy?
- [ ] Tôi không dùng `setx PATH "%PATH%;..."` để sửa nhầm Process PATH thành User PATH?
- [ ] Tôi phân biệt absent, present-empty, zero, false và null theo schema?
- [ ] Tôi quyết định rõ empty string có ghi đè, xóa, fallback hay báo lỗi?
- [ ] Tôi không dùng truthiness của chuỗi để parse boolean hoặc kiểm tra presence?
- [ ] Tôi có default được mô tả rõ, không thay đổi vô hình giữa các bước?
- [ ] Mỗi key có type, format, miền hợp lệ và mã lỗi khi sai?
- [ ] Tôi đã định nghĩa list/map merge riêng nếu có config cấu trúc?
- [ ] Tôi biết file `.env` không tự được nạp, và `source` có thể thực thi code?
- [ ] Tôi chọn parser đúng với JSON/TOML/YAML/INI hay grammar được công bố?
- [ ] Tôi từ chối unknown keys/duplicate theo hợp đồng đã chọn?
- [ ] Tôi biết config file được tìm theo **working directory hay script directory**?
- [ ] Tôi kiểm tra explicit config path, chứ không nhầm với file cùng tên ở project khác?
- [ ] Tôi xác định encoding, CRLF/BOM và khả năng chạy trên OS đích?
- [ ] Tôi không mặc định Windows và Linux có case sensitivity hoặc PATH separator giống nhau?
- [ ] Tôi biết `PATH` ảnh hưởng command lookup và cần directory đáng tin?
- [ ] Tôi không lấy dữ liệu cấu hình làm quyền truy cập hoặc credential của OS?
- [ ] Tôi kiểm tra quyền đọc file dưới **identity của process thực**, không chỉ tài khoản mình?
- [ ] Tôi không để privileged process tự đọc file config trong directory không tin cậy?
- [ ] Tôi đã xác định các key có thể tạo side effects (plugin path, output dir, endpoint)?
- [ ] Tôi không commit password/token thật vào file config mẫu hoặc image layer?
- [ ] Tôi không in CLI secret, toàn bộ `Env:`, hoặc merged config nhạy cảm lên log?
- [ ] Nếu secret đã lộ, tôi biết cách báo, revoke/rotate theo policy?
- [ ] Tôi có cách chẩn đoán **nguồn config hiệu lực** mà không lộ value nhạy cảm?
- [ ] Tôi ghi nhận working directory, tool version, schema và nguồn từng key khi cần tái lập?
- [ ] Với CI, tôi khai báo variables/dependencies theo job thay vì dựa vào shell profile cá nhân?
- [ ] Với container, tôi biết chính xác runtime đã truyền env/file/secret nào vào process?
- [ ] Với service/scheduled job, tôi xác minh launcher, account và môi trường của chính process đó?
- [ ] Tôi đã thử default-only, file-only, env override, CLI override và config lỗi?
- [ ] Tôi đã thử môi trường rỗng, flag rỗng, duplicate key và unknown flag?
- [ ] Tôi đã thử path chứa khoảng trắng, file bị thiếu và input có ký tự đặc biệt?
- [ ] Tôi không thay User/Machine registry hay PATH production chỉ để chạy lab?
- [ ] Tôi kiểm tra exit code và stderr khi validation thất bại, không chỉ đọc stdout?
- [ ] Khi có I/O thật, tôi xử lý lỗi tại điểm mở/ghi, không chỉ dựa vào preflight?
- [ ] Nếu thay đổi config lâu dài, tôi có review, audit và phương án rollback?
- [ ] Tôi không coi một lệnh demo cấu hình thành công là bằng chứng nghiệp vụ đã xử lý đúng?

### 30.1. Tóm tắt ba nguồn trong một bảng

| Tiêu chí | Đối số/flag | Biến môi trường | Tệp cấu hình |
| --- | --- | --- | --- |
| Phạm vi thường thấy | Một invocation | Process và child theo launcher | Nhiều invocation nếu tệp còn |
| Cách truyền | Argument vector | Environment block | File path + parser |
| Cách ghi đè | Theo parser tool | Theo merge policy tool | Theo file discovery/precedence |
| Cần quoting | Shell argument boundaries | Khi gán/truyền qua shell | Filename và format parser |
| Kiểm tra có được cung cấp | Flag presence/parser | Env presence, khác empty | File/key presence |
| Điểm rủi ro nổi bật | History/process args/log | Child inheritance/debug/log | ACL/VCS/backup/trust |
| Cách quan sát đúng | Arguments + parser trace | Environment của process đích | File thật được mở và schema |

**Kết luận:** cấu hình công cụ qua **đối số, biến môi trường và tệp** là ba cơ chế liên quan nhưng độc lập. Đối số gắn với một invocation, environment gắn với process/launcher, còn file lưu dữ liệu để ứng dụng chủ động đọc. Công cụ phải có **hợp đồng rõ cho tên key, cú pháp, mặc định, thứ tự ưu tiên, empty/null, merge và validation**; không có quy tắc precedence chung cho mọi tool. Khi dùng trong Bash, PowerShell, CMD, CI hoặc container, hãy truyền dữ liệu đúng ranh giới, xác minh environment của process thật, chọn file/path đáng tin, bảo vệ secret và in provenance an toàn. **Cấu hình hiệu lực được kiểm chứng**, cùng quyền tối thiểu và kiểm tra mã thoát/output, mới giúp automation dễ tái hiện và đáng tin cậy.
