# Ngăn xung đột với tên biến dành cho hệ thống

## 1. Tại sao đặt tên biến là một quyết định kỹ thuật?

Shell dùng biến để giữ đường dẫn, cấu hình, dữ liệu tạm và kết quả thực thi. Đồng thời, **bản thân shell, hệ điều hành và các chương trình** cũng đọc nhiều tên biến có ý nghĩa đặc biệt. Nếu script tự tạo biến bằng tên đã được sử dụng cho mục đích khác, hậu quả có thể khó phát hiện:

- Gán `PATH` làm lệnh `git`, `python` hoặc tiện ích hệ thống không còn được tìm thấy.
- Dùng `IFS` để giữ ký tự phân cách dữ liệu làm thay đổi cách Bash tách từ ở những đoạn lệnh khác.
- Vô tình gán `$ErrorActionPreference` trong PowerShell làm thay đổi cách lỗi được xử lý.
- Đặt tên `$pid` trong PowerShell để lưu mã hồ sơ rồi nhận lỗi vì nó đụng `$PID`, một biến tự động của shell.
- Đặt một tên biến môi trường chung như `DEBUG` hoặc `HOME` có thể tác động đến công cụ hoặc tiến trình con ngoài dự kiến.

Chủ đề nằm trong chương **Biến và phạm vi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là đặt tên nhất quán và kiểm soát phạm vi để thực hành shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, quản lý tiến trình và viết script Bash/PowerShell an toàn, dễ kiểm tra.

> **Nguyên tắc trọng tâm:** Không phải mọi tên viết hoa đều “được hệ thống bảo vệ”. Có tên **không thể gán**, có tên **gán được nhưng làm thay đổi hoạt động**, và có tên **bị công cụ khác sử dụng theo quy ước**. Vì thế phải hiểu tên thuộc loại nào, thay vì chỉ dựa vào chữ hoa hoặc thông báo lỗi.

## 2. Ba nhóm tên nên phân biệt

| Nhóm | Ví dụ | Rủi ro khi tự đặt lại |
| --- | --- | --- |
| Tham số đặc biệt hoặc biến tự động của shell | Bash: `$?`, `$@`, `$$`, `BASH_SOURCE`; PowerShell: `$PID`, `$PSVersionTable`, `$_` | Một số tên chỉ đọc, không có cú pháp gán thường, hoặc liên tục được shell cập nhật. |
| Biến cấu hình có ý nghĩa đối với môi trường thực thi | `PATH`, `HOME`, `IFS`, `LANG`, `TMPDIR`, `$ErrorActionPreference` | Có thể thay đổi việc tìm lệnh, định dạng văn bản, phân tích từ, xử lý lỗi hoặc tìm thư mục. |
| Biến do ứng dụng hoặc công cụ bên ngoài nhận diện | `CI`, `GIT_...`, `PYTHONPATH`, `NODE_OPTIONS`; biến do dự án tự quy định | Có thể kích hoạt chế độ làm việc khác hoặc thay đổi ứng dụng được khởi chạy từ shell. |

Khái niệm “tên dành cho hệ thống” trong bài dùng theo **nghĩa thực hành**: tên đã mang ngữ nghĩa đặc biệt trong shell, hệ điều hành hoặc công cụ. Đây **không phải** một danh sách từ khóa cấm dùng chung cho mọi shell. Ví dụ `PATH` thường gán được, nhưng đó chính là lý do cần bảo vệ giá trị của nó.

### 2.1. Kiểm tra tên hợp lệ không đủ để biết tên an toàn

Trong Bash, tên biến shell thông thường bắt đầu bằng chữ cái hoặc dấu gạch dưới, sau đó là chữ cái, chữ số hoặc dấu gạch dưới:

```bash
lpd_report_dir='./reports'
LPD_BUILD_MODE='test'
```

Không dùng `report-dir=...` để gán biến Bash: dấu `-` không hợp lệ trong tên biến thông thường. Ngược lại, `PATH` là tên **hợp lệ về cú pháp** nhưng mang ý nghĩa đặc biệt.

Trong PowerShell, quy tắc nhận diện biến linh hoạt hơn và có dạng chỉ định scope/namespace như `$script:Name` hay `$env:NAME`. Tuy nhiên, đặt tên đơn giản, rõ nghĩa bằng chữ và số vẫn giúp script dễ đọc và dễ chuyển môi trường hơn.

## 3. Những tên cần đặc biệt lưu ý trong Bash

### 3.1. Tham số đặc biệt: đọc đúng mục đích, không dùng làm tên dữ liệu

Các tham số sau thuộc cú pháp đặc biệt của Bash:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `$?` | Trạng thái thoát của pipeline/lệnh foreground gần nhất. |
| `$$` | PID của shell theo quy tắc Bash; trong một số subshell vẫn biểu thị PID shell gốc. |
| `$!` | PID của công việc bất đồng bộ được đặt nền gần nhất theo ngữ cảnh shell. |
| `$#` | Số đối số vị trí hiện tại. |
| `$@` | Danh sách đối số vị trí; `"$@"` bảo toàn ranh giới từng đối số. |
| `$*` | Các đối số vị trí; khi quote có quy tắc ghép thành một chuỗi khác `"$@"`. |
| `$0` | Tên được dùng để gọi shell/script theo ngữ cảnh. |
| `$1`, `$2`, ... | Các đối số vị trí; được quản lý qua `set --`, `shift` hoặc lời gọi hàm. |

Không cố tạo biến mang các tên này bằng cú pháp gán thông thường; thay vào đó, **đặt một biến ứng dụng** và lưu giá trị cần dùng:

```bash
run_status=$?
printf 'Trang thai vua luu: %s\n' "$run_status"
```

Nhớ lấy `$?` ngay sau thao tác cần kiểm tra. Mỗi lệnh được thực thi tiếp theo có thể cập nhật trạng thái, nên việc dùng tên như `status` hoặc `lpd_last_command_status` để giữ **bản sao** là rõ ràng hơn.

### 3.2. Biến Bash được shell duy trì hoặc đọc với ngữ nghĩa riêng

Một số tên quan trọng:

| Tên | Vai trò | Cách dùng trong script thông thường |
| --- | --- | --- |
| `BASH_SOURCE`, `FUNCNAME`, `BASH_LINENO` | Cung cấp ngữ cảnh nguồn script/hàm và thông tin vị trí gọi. | Đọc khi cần xác định vị trí hoặc chẩn đoán; không dùng để lưu dữ liệu ứng dụng. |
| `BASHPID`, `UID`, `EUID`, `PPID` | Thông tin tiến trình hoặc danh tính. | Đọc để quan sát; nhiều biến được Bash đặt và không cho gán tùy ý. |
| `PIPESTATUS` | Mảng trạng thái của các thành phần pipeline gần nhất. | Sao chép ngay khi cần giữ kết quả; tránh dùng tên này cho mảng ứng dụng. |
| `RANDOM`, `SECONDS`, `LINENO` | Có hành vi đặc biệt khi đọc hoặc gán trong Bash. | Chỉ thao tác theo tài liệu khi thực sự cần; không dùng làm tên dữ liệu tùy ý. |
| `SHELLOPTS`, `BASHOPTS` | Liên quan các tùy chọn shell. | Không dùng làm tên cấu hình riêng của dự án. |

Ví dụ chụp trạng thái pipeline trước khi lệnh khác chạy:

```bash
false | true
lpd_pipeline_status=( "${PIPESTATUS[@]}" )
printf 'Trang thai moi lenh: %s\n' "${lpd_pipeline_status[*]}"
```

Trong Bash, mảng `PIPESTATUS` được cập nhật theo các lệnh gần nhất; sao chép ngay thành `lpd_pipeline_status` giúp giữ đúng dữ liệu phục vụ xử lý sau. Đây là ví dụ về **đọc giá trị hệ thống và chuyển sang tên ứng dụng**.

Một biến có thể có tính năng đặc biệt ngay cả khi Bash cho phép gán. Chẳng hạn gán `RANDOM` có thể tác động chuỗi số ngẫu nhiên tiếp theo; gán `SECONDS` có thể đặt lại cách đếm số giây. Quyết định không ghi đè là để tránh các **tác động phụ**, chứ không phải vì tất cả tên này đều bất biến.

### 3.3. Biến điều khiển việc chạy lệnh và phân tích dữ liệu

| Tên | Ai sử dụng | Điều gì có thể xảy ra nếu ghi đè |
| --- | --- | --- |
| `PATH` | Shell và nhiều cơ chế khởi chạy chương trình | Không tìm được lệnh hoặc chọn nhầm tệp thực thi. |
| `IFS` | Bash khi thực hiện word splitting và một số thao tác đọc dữ liệu | Chuỗi bị tách từ khác dự kiến. |
| `HOME` | Shell và công cụ cần thư mục home | `~`, đường dẫn cấu hình hoặc tệp mặc định có thể thay đổi. |
| `PWD`, `OLDPWD` | Shell trong việc quản lý thư mục hiện tại/trước đó | Đường dẫn logic hoặc trạng thái phiên không còn đúng kỳ vọng. |
| `CDPATH` | Bash khi tìm thư mục cho `cd` | `cd` chuyển đến vị trí bất ngờ. |
| `BASH_ENV`, `ENV` | Một số kiểu khởi chạy shell và chế độ tương ứng | Shell có thể đọc tệp khởi tạo khác dự kiến. |
| `PROMPT_COMMAND`, `PS1` | Cấu hình prompt trong Bash | Hiển thị prompt hoặc hành vi trước prompt thay đổi. |
| `HISTFILE` | Lịch sử lệnh của Bash | Lịch sử được ghi/đọc từ vị trí khác. |

Không cần ghi nhớ hết từng tên để tránh lỗi. Điều cần làm là **ưu tiên một namespace riêng** cho script và chỉ thay đổi biến có ý nghĩa hệ thống khi đã xác định rõ lý do, phạm vi và cách khôi phục.

### 3.4. Biến môi trường được các chương trình bên ngoài đọc

Ngoài tên riêng của Bash, nhiều phần mềm kiểm tra biến môi trường theo quy ước:

- `LANG`, `LC_ALL`, `LC_CTYPE`, `TZ`: có thể ảnh hưởng ngôn ngữ, mã hóa, quy tắc so sánh văn bản hoặc múi giờ.
- `TMPDIR`, `TEMP`, `TMP`: thường liên quan vị trí tệp tạm, tùy hệ điều hành và chương trình.
- `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`: thay đổi hành vi thời gian chạy của công cụ tương ứng.
- `GIT_CONFIG_...`, `GIT_SSH_COMMAND`: có thể thay đổi cách Git lấy cấu hình hoặc gọi SSH.
- `LD_LIBRARY_PATH` và các biến dành cho bộ nạp thư viện trên những hệ hỗ trợ: có thể ảnh hưởng lựa chọn thư viện lúc chạy.
- `CI`, `DEBUG`: một số công cụ dùng để nhận biết môi trường tự động hóa hoặc bật chế độ ghi log.

Tập tên chính xác phụ thuộc hệ điều hành, shell và ứng dụng; ví dụ `TMPDIR` không phải biến duy nhất chi phối thư mục tạm trên mọi nền tảng. Không được xem những tên này là chỗ giữ dữ liệu tùy ý chỉ vì cú pháp gán cho phép.

**Chú ý bảo mật:** các biến ảnh hưởng tra cứu chương trình, đọc tệp khởi tạo hoặc nạp thư viện có thể thay đổi **mã được thực thi**. Không thêm thư mục không tin cậy lên đầu `PATH` và không nhận giá trị của các biến điều khiển thực thi từ dữ liệu không đáng tin.

## 4. Quy tắc đặt tên tránh đụng biến hệ thống trong Bash

### 4.1. Đặt tiền tố gắn với ứng dụng hoặc tác vụ

Giả sử một script thuộc hệ thống học tập nội bộ cần thư mục đầu ra và chế độ chạy. Các tên sau dễ truy vết:

```bash
lpd_output_dir='./out'
lpd_build_mode='development'
LPD_BUILD_MODE='development'
```

Quy ước tham khảo:

- Tên biến **nội bộ**: `lpd_output_dir`, `lpd_input_file`, `lpd_exit_status`.
- Tên **biến môi trường do dự án sở hữu**: `LPD_OUTPUT_DIR`, `LPD_BUILD_MODE`.
- Tên **hàm**: `lpd_resolve_input`, `lpd_validate_config`.

Tiền tố phải đủ đặc trưng để tránh trùng với dự án khác. `APP_` thường tốt hơn tên một chữ, nhưng vẫn khá chung nếu nhiều ứng dụng chia sẻ môi trường. Quy ước nên được mô tả trong tài liệu cấu hình và dùng nhất quán giữa các script.

Đây là **quy ước phòng tránh xung đột**, không phải cơ chế bảo vệ do hệ điều hành áp đặt. Một công cụ bất kỳ vẫn có thể chọn tên bắt đầu bằng `LPD_`; vì vậy cần xem tài liệu của công cụ tích hợp khi quyết định tên export.

### 4.2. Dùng biến cục bộ trong hàm Bash

Trong Bash, `local` dùng **bên trong hàm** để giới hạn tên biến theo phạm vi hàm. Ví dụ:

```bash
lpd_result='global'

lpd_prepare_result() {
    local lpd_result='local'
    printf 'Trong ham: %s\n' "$lpd_result"
}

lpd_prepare_result
printf 'Ngoai ham: %s\n' "$lpd_result"
# Trong ham: local
# Ngoai ham: global
```

Không đặt `local` bên ngoài hàm. Bash còn có cơ chế **dynamic scoping**: một hàm được gọi bên trong hàm khác có thể nhìn thấy biến `local` của hàm gọi nếu không có biến che khuất. Vì vậy `local` giúp tránh sửa trực tiếp biến toàn cục theo tên, nhưng không tạo “vùng kín tuyệt đối” như ở một số ngôn ngữ lập trình.

Thay vì cho một hàm tùy ý sửa `PATH`, `IFS` hoặc biến người dùng đặt từ trước, hãy truyền tham số qua đối số và trả kết quả theo giao diện rõ ràng:

```bash
lpd_print_target() {
    local lpd_target_dir=$1
    printf 'Target: %s\n' "$lpd_target_dir"
}

lpd_print_target './build output'
```

Dấu `"$lpd_target_dir"` giữ nguyên tên thư mục chứa khoảng trắng khi dùng làm một đối số.

### 4.3. Khi nào nên export?

Biến Bash chỉ cần trong shell/script thì không nhất thiết phải đưa vào môi trường của chương trình con:

```bash
lpd_internal_note='only this shell'
LPD_RUN_MODE='preview'
export LPD_RUN_MODE

bash -c 'printf "Con nhan LPD_RUN_MODE=%s\n" "$LPD_RUN_MODE"'
```

Trong ví dụ, `LPD_RUN_MODE` được export nên Bash con thấy giá trị; `lpd_internal_note` không tự xuất hiện trong môi trường tiến trình con. Chỉ export những biến mà ứng dụng con **có hợp đồng sử dụng rõ ràng**. Việc export mọi biến làm tăng khả năng trùng tên và lộ dữ liệu ngoài ý muốn.

Nếu chỉ cần biến cho **một lần gọi chương trình ngoài**:

```bash
LPD_RUN_MODE='preview' bash -c 'printf "%s\n" "$LPD_RUN_MODE"'
```

Lệnh này đặt biến môi trường cho lần gọi Bash con trong ví dụ, không cần xuất bản giá trị lâu dài cho toàn bộ phiên tương tác.

### 4.4. Hằng số nội bộ không cần mang tên của hệ thống

Bash cho phép đánh dấu biến chỉ đọc:

```bash
# Vi du dat trong mot script hoac subshell rieng
readonly LPD_MAX_ATTEMPTS=3
printf 'So lan thu: %s\n' "$LPD_MAX_ATTEMPTS"
```

Điều này có thể ngăn vô tình gán lại `LPD_MAX_ATTEMPTS` trong cùng môi trường Bash. Tuy nhiên, `readonly` không thay thế việc **chọn tên tránh xung đột**; nếu dùng trong terminal tương tác, nó có thể giữ thuộc tính chỉ đọc đến khi phiên shell kết thúc. Hãy đặt trong script hoặc phạm vi thử nghiệm riêng.

## 5. PowerShell: biến tự động, biến tùy chọn và namespace

PowerShell có những **automatic variables** cung cấp dữ liệu về phiên, tiến trình, lệnh hoặc pipeline; cùng những **preference variables** điều chỉnh hành vi của cmdlet. Chúng không đồng nghĩa với biến môi trường của hệ điều hành.

### 5.1. Tên biến tự động cần tránh ghi đè

| Biến PowerShell | Ý nghĩa |
| --- | --- |
| `$PID` | Mã tiến trình PowerShell hiện tại. |
| `$PSVersionTable` | Thông tin phiên bản PowerShell và môi trường liên quan. |
| `$Host` | Đối tượng host của phiên PowerShell. |
| `$HOME`, `$PWD` | Thông tin home và vị trí làm việc theo ngữ cảnh PowerShell. |
| `$PSCommandPath`, `$PSScriptRoot` | Đường dẫn script đang thực thi và thư mục chứa script, khi có ngữ cảnh script. |
| `$?`, `$LASTEXITCODE` | Trạng thái thao tác gần nhất và mã thoát gần nhất của chương trình native tương ứng. |
| `$_` / `$PSItem`, `$Matches` | Giá trị liên quan đối tượng pipeline, lỗi hoặc phép so khớp trong ngữ cảnh thích hợp. |
| `$Args`, `$Input`, `$PSBoundParameters` | Dữ liệu đối số hoặc đầu vào tùy theo hàm/script/pipeline. |
| `$Error` | Tập lỗi được PowerShell lưu trong phiên. |

Một số biến ở bảng là chỉ đọc/constant theo cơ chế PowerShell; số khác có thể được gán hoặc được shell cập nhật. Dù có thể gán, **không dùng chúng làm biến dữ liệu của dự án**.

Ví dụ sai ý định:

```powershell
# Khong chay trong script that:
# $pid = 1001
```

PowerShell **không phân biệt chữ hoa/chữ thường khi tra cứu tên biến PowerShell thông thường**. Do đó `$pid` và `$PID` chỉ cùng một tên, và việc gán có thể bị từ chối vì `$PID` là biến tự động chỉ đọc.

Đổi tên rõ nghĩa:

```powershell
$LpdRecordId = 1001
Write-Output "Record ID: $LpdRecordId"
Write-Output "PowerShell process ID: $PID"
```

Ví dụ trên giữ mã bản ghi của ứng dụng tách khỏi PID thật của PowerShell.

### 5.2. Preference variables: gán được nhưng có tác động rộng

Các tên như `$ErrorActionPreference`, `$WarningPreference`, `$ProgressPreference` và `$PSDefaultParameterValues` có tác dụng **điều chỉnh cách PowerShell xử lý hoặc hiển thị thao tác**.

Chẳng hạn, gán một chuỗi lỗi cho biến `$ErrorActionPreference` để lưu thông báo là một quyết định sai về ý nghĩa: biến này được PowerShell dùng để chọn hành vi đối với lỗi không kết thúc. Nếu muốn lưu cấu hình của ứng dụng, dùng `$LpdErrorMode` hoặc `$LpdLastErrorMessage`.

Trong mã cần xử lý một lỗi cụ thể, thường rõ ràng hơn nếu chọn chính sách tại **lời gọi cmdlet**:

```powershell
try {
    $LpdConfig = Get-Content -LiteralPath './config.json' -ErrorAction Stop
    Write-Output "Doc thanh cong $($LpdConfig.Count) dong"
} catch {
    Write-Error "Khong doc duoc cau hinh: $($_.Exception.Message)"
}
```

Ví dụ giả định có tệp `config.json`. Tham số `-ErrorAction Stop` làm các lỗi được hỗ trợ trở thành lỗi kết thúc có thể bắt, thay vì đổi chính sách cho mọi lệnh trong phiên.

### 5.3. Biến PowerShell và biến môi trường là hai namespace khác nhau

```powershell
$LpdMode = 'local-only'
$env:LPD_MODE = 'visible-to-child-process'

Write-Output $LpdMode
Write-Output $env:LPD_MODE
```

- `$LpdMode` là biến PowerShell; chương trình native **không tự đọc** nó qua môi trường.
- `$env:LPD_MODE` nằm trong môi trường của **tiến trình** và thông thường được truyền cho tiến trình con khởi chạy sau đó.

PowerShell có các scope như `local:`, `script:` và `global:` cho **biến PowerShell**:

```powershell
$script:LpdTaskCount = 0

function Invoke-LpdTask {
    $local:LpdTaskName = 'compile'
    $script:LpdTaskCount += 1
    Write-Output $LpdTaskName
}

Invoke-LpdTask
Write-Output $script:LpdTaskCount
```

Ví dụ chỉ nên đặt trong một tệp script `.ps1` thử nghiệm. Đặt prefix `Lpd` và scope có chủ đích giúp tránh va chạm với biến tự động; `$script:` dùng cho trạng thái chia sẻ cần thiết trong script, còn `$local:` giữ dữ liệu tạm của hàm.

**Lưu ý:** các biến môi trường như `$env:LPD_MODE` thuộc tiến trình PowerShell; việc gọi script block bằng `& { ... }` tạo scope biến PowerShell mới, **không cô lập môi trường tiến trình**. Nếu script block sửa `$env:LPD_MODE`, thay đổi ấy có thể còn sau khi script block kết thúc. Khi cần cô lập hoàn toàn, hãy dùng tiến trình riêng hoặc sao lưu/khôi phục có chủ đích.

### 5.4. Tên biến môi trường có phân biệt chữ hoa không?

Trong **Windows**, tên biến môi trường thường được xử lý **không phân biệt chữ hoa/chữ thường**. Vì vậy `$env:Path` và `$env:PATH` thường tham chiếu cùng biến.

Trên **Linux/macOS**, tên biến môi trường có phân biệt chữ hoa/chữ thường; phiên bản PowerShell chạy ở đó cũng cần tuân theo tính chất này. `LPD_MODE` và `lpd_mode` có thể là hai biến môi trường khác nhau. Đây là lý do nên thống nhất dùng một kiểu chữ cho các biến môi trường do dự án định nghĩa, thường là chữ hoa.

Không đánh đồng quy tắc này với **tên biến PowerShell thông thường**, vốn không phân biệt chữ hoa/chữ thường trong quá trình tra cứu trên các nền tảng.

## 6. Kiểm tra tên trước khi dùng và khi nghi có xung đột

### 6.1. Trong Bash

Những lệnh chẩn đoán hữu ích trên Bash:

```bash
declare -p PATH           # Thuoc tinh va gia tri bien Bash hien co
declare -p IFS            # Xem bien tach tu
type -a cd                # Xem cd la builtin/ham/alias hay lenh khac
command -v git            # Xac dinh lenh git se duoc tim o dau
```

Để xác định **một tên biến ứng dụng đã tồn tại** mà không tự tạo tên đó, có thể dùng:

```bash
if [[ -v LPD_BUILD_MODE ]]; then
    printf 'LPD_BUILD_MODE da duoc dat\n'
else
    printf 'LPD_BUILD_MODE chua duoc dat\n'
fi
```

Cú pháp `[[ -v NAME ]]` được hỗ trợ trong Bash 4.2 trở lên; nếu cần hỗ trợ phiên bản cũ hoặc một shell POSIX khác, phải chọn cách kiểm tra phù hợp. Lệnh `declare -p NAME` cũng giúp kiểm tra một tên và thuộc tính của nó, nhưng sẽ báo trạng thái khác 0 nếu biến không tồn tại.

Không cần xuất toàn bộ môi trường để chẩn đoán một biến; `env` hoặc `set` không có bộ lọc có thể in cả token/mật khẩu. Chỉ quan sát các **tên không nhạy cảm** mà bạn thực sự cần.

### 6.2. Trong PowerShell

```powershell
Get-Variable -Name PID
Get-Variable -Name ErrorActionPreference
Get-Variable -Name LpdRecordId -ErrorAction SilentlyContinue

Test-Path Variable:LpdRecordId
Test-Path Env:LPD_MODE
```

Các lệnh này giúp phân biệt một biến PowerShell có tồn tại và một biến môi trường có tồn tại. Tuy nhiên, nhìn thấy tên trong danh sách không đủ chứng minh có thể gán tùy ý hoặc không ảnh hưởng hệ thống; cần xét **mục đích** của biến.

Kiểm tra phiên bản để áp dụng đúng cú pháp:

```powershell
$PSVersionTable.PSVersion
```

Trong Windows PowerShell 5.1 và PowerShell 7+, bộ biến tự động và tính năng có thể khác nhau. Với script được chia sẻ nhiều môi trường, hãy kiểm tra theo phiên bản thấp nhất dự kiến hỗ trợ.

## 7. Phân biệt xung đột tên với che khuất tên theo scope

Xung đột có thể xuất hiện ngay cả khi không có biến môi trường nào được export:

```bash
lpd_mode='global'
lpd_print() {
    local lpd_mode='function'
    printf '%s\n' "$lpd_mode"
}

lpd_print
printf '%s\n' "$lpd_mode"
```

Giá trị in lần lượt là `function` và `global`. Hàm tạo biến cục bộ **che khuất** biến cùng tên ở phạm vi ngoài. Đây là hành vi hợp lệ khi có chủ đích, nhưng việc đặt cùng tên có thể gây khó hiểu nếu một hàm phụ cũng đọc tên `lpd_mode` trong chuỗi lời gọi theo cơ chế scope của Bash.

Trong PowerShell, biến `$script:LpdMode` và `$local:LpdMode` có thể cùng tồn tại ở các scope khác nhau; một lệnh truy cập `$LpdMode` không có tiền tố sẽ tìm theo quy tắc phân giải scope của PowerShell. Cần làm rõ nơi lưu dữ liệu khi thiết kế hàm, thay vì lạm dụng `global:`.

**Không nhầm với xung đột tên lệnh:** một function hoặc alias mang tên `git` có thể che khuất chương trình ngoài `git`. Vấn đề này được chẩn đoán bằng `type -a git` trong Bash hoặc `Get-Command git -All` trong PowerShell; giải pháp là đặt tên hàm có tiền tố dự án và gọi tường minh chương trình mong muốn khi cần.

## 8. Tình huống thực tế: dữ liệu đặt vào tên hệ thống gây lỗi khó hiểu

### 8.1. Nhầm `PATH` với đường dẫn đầu vào

**Không nên viết:**

```bash
# SAI - chi la vi du minh hoa, khong chay:
# PATH='./input/report.csv'
# git status
```

Ở đây người viết tưởng `PATH` là một biến bất kỳ để giữ đường dẫn tệp. Nhưng shell dùng `PATH` để dò chương trình thực thi, nên các lệnh gọi tiếp theo có thể không được tìm thấy.

**Nên viết:**

```bash
lpd_report_file='./input/report.csv'
printf 'Tep bao cao: %s\n' "$lpd_report_file"
```

Trong PowerShell, cũng không sử dụng `$env:PATH` làm đường dẫn dữ liệu; đặt `$LpdReportFile`. Nếu cần chạy một tiện ích tại đường dẫn cụ thể, có thể truyền **đường dẫn thực thi tường minh**:

```powershell
# Trong script thuc te, $LpdToolExe phai la duong dan hop le
$LpdToolExe = 'C:\Tools\lpd-tool.exe'
# & $LpdToolExe --version
```

Gọi theo đường dẫn đã được cấu hình và kiểm tra giúp giảm việc phải thay đổi `PATH`. Đoạn gọi được chú thích để không giả định công cụ đã tồn tại trên mọi máy.

### 8.2. Dùng `IFS` cho dấu phân cách CSV

Trong Bash, `IFS` liên quan quy tắc tách từ. Đặt `IFS=','` cho toàn bộ script chỉ để ghi nhớ dấu phân cách là một cách tổ chức dữ liệu không rõ ràng.

```bash
lpd_csv_separator=','
printf 'Separator: %s\n' "$lpd_csv_separator"
```

Nếu một lệnh đọc dữ liệu thực sự cần quy tắc tách theo dấu `:`, có thể áp dụng **trong đúng thao tác đọc**, thay vì sửa biến toàn cục lâu dài:

```bash
line='alpha:beta'
IFS=':' read -r lpd_left lpd_right <<< "$line"
printf 'Trai=%s; Phai=%s\n' "$lpd_left" "$lpd_right"
```

Ví dụ này dùng `read` builtin của Bash và here-string; nó không phải trình phân tích CSV tổng quát. CSV có quy tắc quoting, escape và newline phức tạp, nên dữ liệu thực tế cần parser phù hợp.

### 8.3. Gọi biến `$pid` trong PowerShell

```powershell
# SAI - khong thuc thi:
# $pid = 'customer-42'

$LpdCustomerId = 'customer-42'
Write-Output "Khach hang: $LpdCustomerId"
Write-Output "Tien trinh shell: $PID"
```

Vì tên biến PowerShell thông thường không phân biệt chữ hoa/thường, `$pid` trùng với `$PID`. Đổi tên theo đúng ý nghĩa dữ liệu khắc phục xung đột, đồng thời giúp phân biệt ID khách hàng và ID tiến trình.

### 8.4. Nhầm tên biến ứng dụng với chế độ chạy của môi trường CI

Một số công cụ nhận biến `CI` để thay đổi cách hiển thị hoặc hành vi tự động hóa. Nếu chỉ muốn lưu “mã định danh ca kiểm thử”, không dùng `CI` làm biến môi trường của dự án:

```bash
LPD_CASE_ID='case-17'
export LPD_CASE_ID
```

Lệnh con nhận `LPD_CASE_ID` theo hợp đồng cấu hình riêng; `CI` giữ nguyên ý nghĩa cho công cụ hoặc hệ thống CI. Nếu một ứng dụng có yêu cầu **chủ đích** điều chỉnh `CI`, hãy cấu hình rõ nó trong môi trường khởi chạy thay vì mượn tên này cho dữ liệu khác.

## 9. Khi buộc phải sửa biến hệ thống, giới hạn phạm vi và kiểm tra

Không phải lúc nào cũng phải tránh sửa `PATH`, `LANG` hay `TMPDIR`. Đôi khi công việc cần thay đổi chúng; vấn đề là phải **có chủ đích**.

Nguyên tắc:

1. Xác nhận tài liệu của shell/chương trình dùng biến đó vào việc gì.
2. Chỉ thay đổi trong tiến trình hoặc lời gọi thực sự cần; ưu tiên phạm vi hẹp.
3. Giữ nguyên giá trị ban đầu khi phải sửa tạm trong phiên hiện tại.
4. Xác minh kết quả bằng đúng chương trình, đường dẫn và mã thoát dự kiến.
5. Không chép toàn bộ biến môi trường vào log, đặc biệt trong CI.

Ví dụ Bash cô lập thay đổi trong subshell:

```bash
(
    lpd_old_lang="${LANG-}"
    LANG='C'
    export LANG
    printf 'Lang tam trong subshell: %s\n' "$LANG"
    # Chay cong viec can locale C tai day
)

printf 'Lang o shell cha: %s\n' "${LANG-}"
```

Các thao tác đặt `LANG` trong cặp `( ... )` chỉ tác động đến môi trường subshell; shell ngoài không cần chạy lệnh khôi phục. Biến `lpd_old_lang` chỉ minh họa việc chụp giá trị nếu cần dùng trong khối; với subshell, shell cha vốn được cách ly. Tùy chương trình, `LC_ALL` hoặc các biến `LC_*` có thể ưu tiên hơn `LANG`, nên thay đổi `LANG` chưa chắc làm tất cả định dạng chuyển sang C.

Với PowerShell, có thể lưu trạng thái biến môi trường của tiến trình, thay đổi rồi khôi phục bằng `try/finally`:

```powershell
$LpdVarName = 'LPD_DEMO_MODE'
$LpdHadValue = Test-Path "Env:$LpdVarName"
$LpdOldValue = if ($LpdHadValue) {
    (Get-Item "Env:$LpdVarName").Value
} else {
    $null
}

try {
    $env:LPD_DEMO_MODE = 'preview'
    Write-Output "Mode tam: $env:LPD_DEMO_MODE"
} finally {
    if ($LpdHadValue) {
        $env:LPD_DEMO_MODE = $LpdOldValue
    } else {
        Remove-Item "Env:$LpdVarName" -ErrorAction SilentlyContinue
    }
}
```

Đây là ví dụ với **biến riêng của ứng dụng** để minh họa chiến lược khôi phục, tránh thay trực tiếp cấu hình môi trường thật trong lúc học. Cú pháp đường dẫn `Env:` cho phép quản lý biến môi trường PowerShell; việc sửa biến ở môi trường tiến trình không tự sửa cấu hình vĩnh viễn của hệ điều hành.

## 10. Quy trình rà soát tên biến trong script

| Câu hỏi kiểm tra | Việc cần làm |
| --- | --- |
| Tên này có phải tham số/biến tự động của shell? | Đối chiếu Bash special parameters hoặc PowerShell automatic variables; chọn tên dự án khác. |
| Tên này có làm thay đổi shell/OS? | Xem có phải `PATH`, `IFS`, `HOME`, `LANG`, biến preference hoặc cấu hình đặc biệt không. |
| Chương trình con có dùng tên này? | Kiểm tra tài liệu của Git, Python, Node, CI, dịch vụ hoặc chương trình đích. |
| Tên có thể bị viết lại từ scope khác? | Dùng `local`/hàm Bash, `local:`/`script:` trong PowerShell và hạn chế biến toàn cục. |
| Có cần export ra môi trường? | Chỉ export nếu tiến trình con có hợp đồng đọc biến đó; dùng tiền tố riêng. |
| Tên đã tồn tại ở môi trường khác? | Kiểm tra có chủ đích, tránh in giá trị nhạy cảm. |
| Script chạy trên những nền tảng nào? | Kiểm tra phân biệt chữ hoa/thường và PowerShell/Bash phiên bản đích. |

Một cách kiểm tra ít gây tác động là **đọc** biến hệ thống và lưu giá trị cần thiết dưới tên riêng:

```bash
lpd_original_path=$PATH
printf 'So ky tu PATH hien tai: %s\n' "${#lpd_original_path}"
```

Ví dụ không sửa `PATH` và chỉ hiển thị độ dài; ngay cả danh sách đường dẫn cũng có thể tiết lộ cấu trúc máy, nên cân nhắc trước khi đưa vào log chia sẻ.

Trong PowerShell:

```powershell
$LpdPsVersion = $PSVersionTable.PSVersion.ToString()
Write-Output "PowerShell version: $LpdPsVersion"
```

Đây là cách dùng biến tự động **đúng vai trò**: đọc để lấy ngữ cảnh, rồi tạo biến riêng cho dữ liệu ứng dụng.

## 11. Thực hành tự kiểm tra

### Bài tập A — Chọn tên đúng

Cần lưu đường dẫn tệp kết quả, ID bản ghi và chế độ chạy thử. Chọn cột phù hợp:

| Nên tránh | Tên đề xuất |
| --- | --- |
| `PATH` cho đường dẫn tệp | `lpd_result_file` hoặc `LPD_RESULT_FILE` |
| `PID` / `$pid` cho ID bản ghi trong PowerShell | `$LpdRecordId` |
| `IFS` cho ký tự phân cách của dữ liệu riêng | `lpd_field_separator` |
| `CI` cho tên ca kiểm thử | `LPD_CASE_ID` |

**Giải thích:** tên đề xuất phản ánh dữ liệu và mang tiền tố của ứng dụng, tránh trùng tên có hành vi khác.

### Bài tập B — Biến export có tự làm đổi shell cha?

Chạy trong Bash:

```bash
(
    LPD_SESSION_ID='demo-17'
    export LPD_SESSION_ID
    bash -c 'printf "Con: %s\n" "$LPD_SESSION_ID"'
)
printf 'Shell cha: <%s>\n' "${LPD_SESSION_ID-}"
```

**Dự đoán:** shell con in `demo-17`; thay đổi bên trong `( ... )` không tự làm biến ở shell cha nhận giá trị đó. Nếu shell cha **đã có** `LPD_SESSION_ID` trước bài tập, nó vẫn giữ giá trị cũ, vì vậy dòng sau cùng có thể không rỗng. Đây là lý do không nên khẳng định biến cha luôn rỗng nếu chưa kiểm tra điều kiện ban đầu.

### Bài tập C — Tại sao khác chữ hoa vẫn đụng tên PowerShell?

Xét:

```powershell
# Khong chay phep gan dong dau:
# $pid = 7
$LpdProcessLabel = 'runner'
Write-Output "$LpdProcessLabel, shell PID = $PID"
```

**Trả lời:** `$pid` và `$PID` là cùng tên biến PowerShell; `$PID` đã có ngữ nghĩa hệ thống. Biến riêng `$LpdProcessLabel` diễn đạt dữ liệu mà không đụng biến tự động.

### Bài tập D — Phân biệt biến Bash và biến môi trường

```bash
(
    unset lpd_internal
    lpd_internal='not-exported'
    LPD_EXTERNAL='exported'
    export LPD_EXTERNAL
    bash -c 'printf "Con nhan: %s\n" "$LPD_EXTERNAL"'
)
```

**Dự đoán:** Bash con nhận `LPD_EXTERNAL=exported`. Biến `lpd_internal` không tự được đưa vào môi trường của tiến trình con vì chưa export, dù nó tồn tại trong shell đang gọi.

### Bài tập E — Đọc tên đặc biệt và lưu bản sao

Trong PowerShell:

```powershell
$LpdCurrentProcessId = $PID
Write-Output "Process ID luc ghi: $LpdCurrentProcessId"
```

Trong Bash:

```bash
lpd_shell_pid=$$
printf 'PID duoc ghi: %s\n' "$lpd_shell_pid"
```

**Giải thích:** đọc PID rồi lưu vào biến riêng là hợp lệ; cố sử dụng `PID`/`PPID` làm tên dữ liệu tùy ý dễ gây nhầm hoặc lỗi. Việc lấy PID như trên chỉ phục vụ quan sát; không dùng PID một mình làm mã định danh lâu dài cho dữ liệu nghiệp vụ.

## 12. Mẫu quy ước tên nên áp dụng trong dự án

Một dự án có nhiều script Bash và PowerShell có thể ghi lại quy ước như sau:

1. Biến cục bộ Bash dùng `lpd_*`, biến PowerShell dùng `$Lpd*`; không dùng tên tự động hoặc biến cấu hình hệ thống để chứa dữ liệu nghiệp vụ.
2. Biến môi trường **do dự án sở hữu** dùng `LPD_*` và có danh sách tên, ý nghĩa, giá trị mặc định được mô tả rõ.
3. Chỉ sửa `PATH`, locale, môi trường runtime hoặc preference variables khi tác vụ thực sự cần, đồng thời giới hạn phạm vi và xử lý khôi phục.
4. Ưu tiên tham số hàm và đường dẫn thực thi tường minh khi có thể; hạn chế chia sẻ trạng thái toàn cục.
5. Kiểm tra script trong cả môi trường tương tác và tự động hóa, trên phiên bản shell/hệ điều hành mà dự án cam kết hỗ trợ.

Với script điều khiển tiến trình, cấu hình `PATH`, xử lý pipeline và kiểm tra mã thoát, việc đặt tên có namespace riêng giúp tách **dữ liệu của ứng dụng** khỏi **trạng thái điều khiển của shell**. Khi tên có ý nghĩa rõ ràng, người đọc biết được biến nào được phép thay đổi, biến nào chỉ nên đọc và thay đổi nào có thể ảnh hưởng tiến trình con. Đây là nền tảng để tự động hóa có thể dự đoán và dễ kiểm tra.
