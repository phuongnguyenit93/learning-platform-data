# Biến cục bộ và biến chỉ đọc

Khi viết một script dài, việc đặt biến như `result`, `path` hoặc `status` trong phạm vi quá rộng dễ khiến hàm này vô tình thay đổi dữ liệu của hàm khác. Ngược lại, một số giá trị như phiên bản giao thức, tham số đã được kiểm tra hoặc tên thư mục cấu hình cần được giữ ổn định trong lúc thực thi. **Biến cục bộ** giúp giới hạn nơi tên biến có ý nghĩa; **biến chỉ đọc** giúp ngăn những phép gán lại ngoài ý muốn.

Trong chương **Biến và phạm vi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giải thích cách quản lý hai tính chất đó trong **Bash** và **PowerShell**, cách chúng tương tác với hàm, script, subshell, môi trường tiến trình và các tình huống tự động hóa thực tế. Trọng tâm là viết script dễ hiểu, an toàn khi bảo trì và có kết quả ổn định giữa terminal tương tác và CI/CD.

## 1. Hai câu hỏi khác nhau: biến sống ở đâu và có được gán lại không?

Một biến có ít nhất hai đặc tính cần phân biệt:

1. **Phạm vi (scope):** những đoạn mã nào có thể tham chiếu đến tên biến này, và biến tồn tại trong khoảng thời gian nào?
2. **Khả năng thay đổi (mutability):** khi biến đã được khai báo, có cho phép thay đổi giá trị gắn với tên biến đó không?

Hai đặc tính là **độc lập**. Một biến có thể cục bộ và thay đổi được, cục bộ và chỉ đọc, hoặc ở phạm vi rộng và chỉ đọc.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ Bash | Ví dụ PowerShell |
| --- | --- | --- | --- |
| Biến thông thường | Có thể gán lại không? | `count=1` rồi `count=2` | `$count = 1` rồi `$count = 2` |
| Biến cục bộ | Ai nhìn thấy biến trong phạm vi hiện tại? | `local count=1` trong hàm | `$local:count = 1` trong hàm |
| Biến chỉ đọc | Có được gán lại tên biến không? | `readonly LIMIT=10` | `New-Variable -Option ReadOnly` |
| Cục bộ và chỉ đọc | Giới hạn phạm vi **và** gán lại | `local -r limit=10` | `New-Variable -Scope Local -Option ReadOnly` |
| Biến môi trường | Có truyền giá trị vào môi trường tiến trình con không? | `export APP_MODE=prod` | `$env:APP_MODE = 'prod'` |

**Lưu ý:** “chỉ đọc” ở đây là **quy tắc quản lý biến trong shell**, không phải cơ chế khóa tệp hay biện pháp bảo mật tuyệt đối. Một tiến trình con, một chương trình khác hoặc người có quyền phù hợp vẫn có thể tạo ra giá trị mới trong ngữ cảnh của họ.

## 2. Tại sao nên dùng biến cục bộ trong hàm?

Hãy xem ví dụ Bash chưa giới hạn phạm vi:

```bash
status='pending'

prepare_job() {
  status='ready'
  printf 'Trong ham: %s\n' "$status"
}

prepare_job
printf 'Ngoai ham: %s\n' "$status"
```

Biến `status` được gán tại phạm vi shell hiện tại. Hàm `prepare_job` thay đổi **cùng một biến**, nên kết quả bên ngoài là `ready`. Điều này có thể được mong muốn trong vài trường hợp, nhưng dễ phát sinh lỗi khi một thư viện hoặc hàm tiện ích vô tình chọn trùng tên biến với script gọi nó.

Phiên bản dùng biến cục bộ:

```bash
status='pending'

prepare_job() {
  local status='ready'
  printf 'Trong ham: %s\n' "$status"
}

prepare_job
printf 'Ngoai ham: %s\n' "$status"
```

Kết quả dự kiến:

```text
Trong ham: ready
Ngoai ham: pending
```

Ở đây, `local status=...` tạo một biến chỉ tồn tại trong thời gian thực thi hàm (và các lời gọi hàm lồng bên trong theo mô hình phạm vi động của Bash). Biến này **che khuất** biến `status` ở phạm vi ngoài. Khi hàm kết thúc, biến bên ngoài vẫn giữ giá trị `pending`.

**Nguyên tắc thực hành:** Các biến dùng để tính toán tạm trong hàm nên là biến cục bộ. Những thay đổi có chủ đích lên trạng thái bên ngoài cần được biểu đạt rõ qua giá trị trả về, đầu ra chuẩn, tệp hoặc một biến đã có hợp đồng sử dụng cụ thể.

## 3. Bash: `local` và vòng đời biến cục bộ

Trong Bash, `local` là builtin dành cho **hàm**. Mẫu cơ bản:

```bash
calculate_total() {
  local price=120
  local quantity=3
  local total=$((price * quantity))

  printf '%s\n' "$total"
}

calculate_total
```

Các biến `price`, `quantity` và `total` có phạm vi trong thời gian hàm `calculate_total` hoạt động. Giá trị có thể thay đổi trừ khi được đánh dấu chỉ đọc.

### 3.1. Không dùng `local` tùy tiện ở cấp script

Đoạn sau **không hợp lệ** khi chạy ở cấp cao nhất của Bash:

```bash
# Không chạy dòng này ở cấp cao nhất của script:
# local project='demo'
```

Bash thường báo lỗi dạng `local: can only be used in a function` nếu gọi `local` bên ngoài hàm. Nếu cần biến ở cấp script, khai báo như biến thông thường và thiết kế ranh giới với mã khác qua cách gọi script, hàm, subshell hoặc tệp cấu hình.

Một ví dụ hợp lệ:

```bash
#!/usr/bin/env bash

project='demo'

run_task() {
  local task_id='build'
  printf 'Project=%s; task=%s\n' "$project" "$task_id"
}

run_task
```

`project` thuộc phạm vi shell của script, còn `task_id` cục bộ trong `run_task`. **Bash không có từ khóa `local` cấp script tương tự cú pháp phạm vi `script:` của PowerShell.**

### 3.2. Biến cục bộ có thể được gán lại

`local` tự nó **không làm biến thành chỉ đọc**:

```bash
increment() {
  local count=0
  count=$((count + 1))
  count=$((count + 1))
  printf 'count=%s\n' "$count"
}

increment
```

Kết quả là `count=2`. Nếu muốn biến không đổi sau khi khai báo, cần thêm thuộc tính `readonly` hoặc `-r` như phần tiếp theo.

### 3.3. Tách khai báo khỏi phép thế lệnh để không che mã thoát

Trong Bash, kết hợp `local` và command substitution trong cùng một câu lệnh có thể làm **mã thoát của builtin `local`** che mất trạng thái thất bại của lệnh bên trong.

Ví dụ dễ gây hiểu lầm:

```bash
get_value() {
  # Tránh cách này khi cần kiểm tra mã thoát thật của chương trình con:
  # local result=$(some_command)

  local result
  if result=$(some_command); then
    printf 'Result: %s\n' "$result"
  else
    printf 'ERROR: some_command failed\n' >&2
    return 1
  fi
}
```

`some_command` là tên minh họa, cần thay bằng chương trình thật. Cách **khai báo trước, gán sau** giúp `if` đánh giá trực tiếp trạng thái của phép chạy lệnh, rất hữu ích trong script kiểm tra lỗi và CI.

## 4. Bash dùng phạm vi động (dynamic scope) cho `local`

Đây là điểm quan trọng khi đọc code Bash. Biến `local` không chỉ được tham chiếu bởi câu lệnh viết trong chính hàm khai báo: **hàm được gọi từ hàm đó cũng có thể thấy biến cục bộ của caller** nếu không có định nghĩa gần hơn cùng tên.

Ví dụ:

```bash
inspect_state() {
  printf 'Trong inspect_state: %s\n' "$current_state"
}

process_job() {
  local current_state='running'
  inspect_state
}

process_job
```

`inspect_state` tham chiếu được `current_state` vì nó được gọi trong lúc phạm vi cục bộ của `process_job` còn hiệu lực.

Sơ đồ:

```text
Phạm vi toàn cục của Bash
        |
        v
process_job()
  local current_state='running'
        |
        v
  inspect_state()
    đọc current_state
        |
        v
  'running'
```

Điều này được gọi là **dynamic scoping** trong Bash. Nó khác với mô hình phạm vi từ vựng (*lexical scope*) trong nhiều ngôn ngữ lập trình, nơi vị trí **định nghĩa** hàm quyết định các biến có thể nhìn thấy.

### 4.1. Cẩn thận khi hàm con sửa biến của hàm gọi

```bash
change_state() {
  current_state='updated'
}

process_job() {
  local current_state='initial'
  change_state
  printf '%s\n' "$current_state"
}

process_job
```

Kết quả có thể là `updated` vì `change_state` gán vào biến cục bộ gần nhất đang có hiệu lực từ caller. Để tránh coupling khó thấy:

- Khai báo `local` trong chính hàm cần biến tạm.
- Truyền dữ liệu qua **tham số hàm** khi có thể.
- Nếu muốn trả kết quả, in ra stdout cho caller nhận hoặc dùng cơ chế truyền dữ liệu được thiết kế rõ.
- Không dựa vào khả năng âm thầm sửa biến cục bộ của caller như một API giữa các hàm.

**Ghi nhớ:** Trong Bash, phạm vi cục bộ là **hàm và lời gọi hàm lồng theo thời gian thực thi**, không nhất thiết giới hạn vào đúng các dòng lệnh viết bên trong một hàm.

## 5. Bash: `readonly` bảo vệ tên biến khỏi việc gán lại

`readonly` là builtin đánh dấu biến **chỉ đọc** trong shell hiện tại. Ví dụ:

```bash
readonly APP_VERSION='1.0.0'
printf '%s\n' "$APP_VERSION"
```

Sau khi đánh dấu, các phép **gán lại** hoặc `unset` biến đó không được Bash chấp nhận. Để quan sát lỗi mà không làm ảnh hưởng phiên shell chính, dùng một Bash con:

```bash
bash -c 'readonly APP_VERSION=1.0.0; APP_VERSION=2.0.0'
printf 'Child exit code: %s\n' "$?"
```

Bash con thường báo lỗi rằng biến chỉ đọc và trả mã thoát khác 0. Vì `APP_VERSION` nằm trong tiến trình Bash con, ví dụ không tạo ra một biến readonly khó gỡ trong phiên hiện tại.

**Cảnh báo thực hành:** Nếu đặt `readonly` trực tiếp trong shell tương tác, bạn sẽ không thể `unset` hoặc gán lại biến đó trong chính phiên. Khi thử nghiệm, ưu tiên chạy trong subshell hoặc Bash con.

### 5.1. Các cú pháp của Bash

```bash
# Đánh dấu readonly ở cấp shell/script
readonly MAX_RETRIES=3

# Bash cũng hỗ trợ declare -r
declare -r BUILD_TARGET='release'
```

Cả `readonly` lẫn `declare -r` đều đặt thuộc tính chỉ đọc. **`declare` là cơ chế mở rộng của Bash**, còn `readonly` có trong chuẩn POSIX shell. Khi cần khả năng chạy với `/bin/sh` không xác định, phải tránh dựa vào các mở rộng riêng của Bash.

Có thể xem các biến readonly đang có trong phiên Bash bằng:

```bash
readonly -p
```

Hoặc kiểm tra thuộc tính của một biến với builtin Bash:

```bash
declare -p APP_VERSION
```

Kết quả của `declare -p` phụ thuộc biến thực sự đang tồn tại trong phiên đã chạy lệnh; với biến readonly, có thể thấy ký hiệu thuộc tính `-r`. Đây là thao tác tra cứu trạng thái, không làm thay đổi biến.

## 6. Kết hợp `local` và `readonly` trong hàm Bash

Hai tính chất có thể được kết hợp bằng `local -r`:

```bash
show_build_metadata() {
  local -r app_name='shell-demo'
  local -r build_mode='release'
  printf 'app=%s; mode=%s\n' "$app_name" "$build_mode"
}

show_build_metadata
```

`app_name` và `build_mode` có **phạm vi cục bộ** và **chỉ đọc** trong lời gọi hàm. Điều này phù hợp với giá trị đã được xác định một lần và không muốn bị gán lại trong phần còn lại của hàm.

Một ví dụ nhận tham số:

```bash
report_file() {
  if (( $# != 1 )); then
    printf 'Usage: report_file <path>\n' >&2
    return 2
  fi

  local -r file_path=$1

  if [[ ! -f $file_path ]]; then
    printf 'ERROR: file missing: %s\n' "$file_path" >&2
    return 3
  fi

  printf 'File: %s\n' "$file_path"
}

report_file './example.txt'
```

Giá trị `file_path` đến từ đối số. Dùng dấu nháy `"$file_path"` khi chuyển làm tham số cho chương trình để không vô tình chia đường dẫn có khoảng trắng thành nhiều đối số. Trong cú pháp `[[ ... ]]` của Bash, việc mở rộng biến bên trong kiểm tra có quy tắc riêng, nên đây là ví dụ Bash, không phải cú pháp chung cho mọi `sh`.

### 6.1. Khi nào `local -r` có thể gây vướng?

Biến readonly phù hợp khi giá trị **thực sự không cần thay đổi**. Nếu hàm cập nhật bộ đếm, trạng thái vòng lặp hoặc kết quả nhiều bước, `local` thông thường là lựa chọn hợp lý hơn:

```bash
count_items() {
  local count=0

  for item in "$@"; do
    count=$((count + 1))
  done

  printf '%s\n' "$count"
}

count_items a b c
```

Một quy tắc cân bằng: dùng `local` làm mặc định cho biến tạm trong hàm; thêm `-r` cho những giá trị được thiết kế **gán đúng một lần**.

## 7. `export` và biến môi trường là vấn đề khác với phạm vi cục bộ

Trong Bash, **biến shell** và **biến môi trường được xuất sang tiến trình con** có liên hệ nhưng không đồng nhất.

```bash
local_only='A'
export inherited='B'

bash -c 'printf "local_only=%s; inherited=%s\n" "$local_only" "$inherited"'
```

Trong Bash con, `inherited` có giá trị `B` vì đã được `export`, còn `local_only` thường rỗng/chưa được đặt vì chỉ là biến shell không xuất. Tên `local_only` ở ví dụ này chỉ nhằm minh họa tính **không xuất**, không phải biến được khai báo bằng builtin `local`.

Có thể đồng thời dùng `local` và `export` trong hàm:

```bash
run_worker() {
  local -x WORK_MODE='safe'
  bash -c 'printf "child mode=%s\n" "$WORK_MODE"'
}

run_worker
```

`local -x` khai báo biến cục bộ của hàm **và** xuất giá trị của nó sang môi trường tiến trình con được tạo trong thời gian biến có hiệu lực.

Một biến readonly có thể được export:

```bash
(
  export APP_CHANNEL='stable'
  readonly APP_CHANNEL
  bash -c 'printf "channel=%s\n" "$APP_CHANNEL"'
)
```

Bash con nhận **giá trị** trong môi trường nhưng **không tự kế thừa thuộc tính readonly** của biến Bash cha chỉ qua cơ chế môi trường tiến trình. Thuộc tính chỉ đọc không phải ràng buộc bảo mật xuyên tiến trình.

| Tính chất | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `local` | Biến có phạm vi nào trong Bash? | `local job_id=42` |
| `readonly` hoặc `-r` | Trong shell này biến có bị cấm gán lại không? | `readonly job_id=42` |
| `export` hoặc `-x` | Giá trị có đi vào môi trường tiến trình con không? | `export JOB_ID=42` |

**Không đồng nhất** ba khái niệm này khi chẩn đoán biến môi trường, PATH hoặc script chạy trong CI.

## 8. Subshell, tiến trình con, source và phạm vi

Cách gọi script ảnh hưởng phạm vi và dữ liệu được chia sẻ.

Trong Bash:

```bash
answer='original'

(
  answer='changed in subshell'
  printf 'Inside: %s\n' "$answer"
)

printf 'Outside: %s\n' "$answer"
```

Kết quả dự kiến:

```text
Inside: changed in subshell
Outside: original
```

Dấu ngoặc tròn tạo **subshell** (môi trường thực thi tách biệt); thay đổi biến ở đó không làm đổi biến của shell cha. Biến shell có thể hiện diện trong subshell do cơ chế sao chép môi trường shell, nhưng **không vì thế mà mọi biến tự động trở thành biến môi trường export cho một executable khác**.

So sánh các cách chạy script:

| Cách gọi | Mô hình thực thi | Ảnh hưởng lên biến của shell gọi |
| --- | --- | --- |
| `bash ./task.sh` | Bash mới chạy tệp | Thay đổi trong script không sửa trực tiếp biến shell cha |
| `./task.sh` | Chạy tệp như chương trình nếu có shebang/quyền phù hợp | Thường là tiến trình riêng, không sửa biến shell cha |
| `source ./task.sh` | Đọc lệnh của tệp trong shell Bash hiện tại | Các phép gán trong tệp có thể thay đổi biến của shell gọi |
| `. ./task.sh` | Tương tự `source` trong Bash/POSIX | Có thể thay đổi biến của shell gọi |
| `( ... )` | Subshell | Thay đổi thường không truyền ngược lên shell cha |

Ví dụ cấu hình chạy bằng `source` có thể chủ đích thiết lập biến trong shell hiện tại. Nhưng **source một tệp không đáng tin cậy đồng nghĩa thực thi mã của tệp trong phiên shell của bạn**; không dùng nó như cách chỉ đọc dữ liệu cấu hình.

## 9. PowerShell: `local:`, `script:` và `global:`

PowerShell có hệ thống scope khác Bash. Một số phạm vi cơ bản:

- **Local:** phạm vi hiện tại, ví dụ bên trong một lời gọi hàm.
- **Script:** phạm vi của script đang chạy; có thể được nhiều hàm trong cùng script tham chiếu qua `$script:ten`.
- **Global:** phạm vi cấp phiên PowerShell hiện tại; nên hạn chế ghi vào trừ khi thực sự cần.
- **Private:** cơ chế giới hạn khả năng nhìn thấy biến từ phạm vi con, dùng khi cần che dữ liệu; không nên coi là biện pháp bảo mật.

Ví dụ:

```powershell
$script:JobName = 'nightly-build'

function Show-Job {
    $local:Message = 'Starting'
    Write-Output "$Message : $script:JobName"
}

Show-Job
```

Trong hàm, `$local:Message` thuộc phạm vi của lời gọi hàm; `$script:JobName` truy cập biến thuộc phạm vi script. Đối với đoạn chạy trực tiếp ở prompt, nơi được xem là `script` có thể không giống một tệp `.ps1` được gọi thông thường. Ví dụ này nên đặt trong một tệp script khi muốn thực hành phạm vi `script:` đúng mục đích.

### 9.1. Biến trong hàm PowerShell

```powershell
$Stage = 'outside'

function Invoke-Stage {
    $Stage = 'inside'
    Write-Output "In function: $Stage"
}

Invoke-Stage
Write-Output "After function: $Stage"
```

Khi hàm thực thi trong phạm vi con thông thường, phép gán `$Stage = 'inside'` tạo/cập nhật biến trong phạm vi hàm; biến `$Stage` ở ngoài giữ giá trị `outside`.

**Khác biệt với Bash:** mô hình scope của PowerShell sử dụng các scope của phiên/script/function và các scope modifier rõ ràng. Không nên mặc định hành vi liên quan đến hàm gọi lồng nhau giống **dynamic scoping** của `local` trong Bash.

### 9.2. Đọc biến từ phạm vi ngoài và ghi có chủ đích

Một hàm PowerShell thường có thể **đọc** biến có trong phạm vi cha nếu không có biến cùng tên ở phạm vi hiện tại. Muốn **ghi cụ thể** vào biến script, dùng modifier rõ:

```powershell
$script:TaskCount = 0

function Add-Task {
    $script:TaskCount = $script:TaskCount + 1
}

Add-Task
Write-Output "Total: $script:TaskCount"
```

Kiểu cập nhật trạng thái script có chủ đích này khác với viết `$TaskCount = ...` không nêu phạm vi, vì cách đó thường tạo biến ở phạm vi hàm. Trong script lớn, nên ưu tiên truyền tham số và trả kết quả, chỉ dùng `$script:` để chia sẻ trạng thái thực sự cần thiết.

## 10. PowerShell: `ReadOnly` và `Constant` không giống nhau

PowerShell cung cấp **tùy chọn biến** thông qua `New-Variable` và `Set-Variable`. Hai tùy chọn quan trọng:

- **ReadOnly:** biến không thể thay đổi hoặc xóa bằng thao tác thông thường, nhưng trong những ngữ cảnh phù hợp có thể dùng `-Force` để ghi đè hoặc xóa.
- **Constant:** biến không thể thay đổi hoặc xóa sau khi tạo, kể cả khi dùng `-Force` trong chính phiên/scope áp dụng.

Một ví dụ **độc lập** chạy trong PowerShell mới hoặc bên trong một hàm thử nghiệm:

```powershell
New-Variable -Name DemoRegion -Value 'east' -Option ReadOnly -Scope Local

Get-Variable -Name DemoRegion |
    Select-Object Name, Value, Options
```

`Options` thường cho thấy `ReadOnly`. Phép gán như `$DemoRegion = 'west'` sẽ bị PowerShell từ chối trong phạm vi bảo vệ tương ứng.

Để minh họa khả năng thay đổi có chủ đích **với ReadOnly**, có thể chạy trong một phiên PowerShell thử nghiệm:

```powershell
New-Variable -Name DemoMode -Value 'test' -Option ReadOnly -Scope Local

# Force được thiết kế để vượt qua trạng thái ReadOnly trong trường hợp cho phép
Set-Variable -Name DemoMode -Value 'release' -Force

Get-Variable -Name DemoMode |
    Select-Object Name, Value, Options
```

**Chú ý:** ví dụ được viết để minh họa tính chất của `ReadOnly` chứ không khuyến nghị dùng `-Force` thường xuyên. Nếu biến thực sự cần thay đổi theo luồng nghiệp vụ, một biến thông thường là lựa chọn rõ ràng hơn.

Với `Constant`:

```powershell
New-Variable -Name DemoProtocol -Value 'v1' -Option Constant -Scope Local

Get-Variable -Name DemoProtocol |
    Select-Object Name, Value, Options

# Không chạy thử sửa/xóa biến constant trong phiên làm việc quan trọng:
# Set-Variable -Name DemoProtocol -Value 'v2' -Force
```

Phép sửa hoặc xóa biến `Constant` bị từ chối, kể cả với `-Force`. Cách an toàn nhất để thử nghiệm tên biến constant là **mở tiến trình PowerShell mới** hoặc đặt khai báo trong một phạm vi hàm không dùng lại.

### 10.1. Đối chiếu Bash và PowerShell

| Mục tiêu | Bash | PowerShell |
| --- | --- | --- |
| Biến cục bộ trong hàm | `local value=1` | `$local:value = 1` hoặc `New-Variable -Scope Local` |
| Khóa biến khỏi gán lại thông thường | `readonly VALUE=1` hoặc `declare -r` | `New-Variable -Option ReadOnly` |
| Cục bộ và chỉ đọc | `local -r value=1` | `New-Variable -Scope Local -Option ReadOnly` |
| Tùy chọn hằng mạnh hơn ReadOnly | Không có cơ chế `Constant` tương ứng trong Bash thông thường | `New-Variable -Option Constant` |
| Vượt qua ReadOnly bằng tham số cưỡng bức? | Không có `-Force` tương đương để gán lại biến readonly trong cùng shell | Có `Set-Variable ... -Force` trong trường hợp phù hợp |
| Xem thuộc tính | `declare -p value`, `readonly -p` | `Get-Variable value \| Select-Object Name,Value,Options` |
| Truyền giá trị cho tiến trình con | `export VALUE=1` | `$env:VALUE = '1'` |

**Đừng nhầm:** `ReadOnly` của PowerShell **không đồng nghĩa** với `readonly` của Bash về khả năng dùng tham số cưỡng bức. Mục đích chung là bảo vệ ý định viết mã; cơ chế cụ thể khác nhau.

## 11. Biến thông thường trong PowerShell và biến môi trường

PowerShell phân biệt **biến PowerShell** và **biến môi trường**.

```powershell
$TaskName = 'build'
$env:TASK_NAME = 'build'

Write-Output $TaskName
Write-Output $env:TASK_NAME
```

`$TaskName` là biến PowerShell thông thường. `$env:TASK_NAME` là một mục trong **Environment provider** của tiến trình; chương trình con có thể nhận giá trị đó theo quy tắc tạo tiến trình. Hai tên này là **hai cơ chế khác nhau**.

Việc đánh dấu `ReadOnly` cho biến PowerShell thông thường **không đồng nghĩa** đặt một biến môi trường chỉ đọc trên toàn hệ thống:

```powershell
New-Variable -Name DemoApi -Value 'v1' -Option ReadOnly -Scope Local
$env:DEMO_API = 'v1'
```

Tùy chọn `ReadOnly` áp dụng cho `DemoApi` thuộc bảng biến PowerShell, không tự khóa `DEMO_API` trong môi trường tiến trình. Con số và chữ trong các ví dụ chỉ là giá trị minh họa.

Bash cũng tương tự: `local` xác định phạm vi shell, `readonly` khóa phép gán trong shell, còn `export` quyết định một giá trị có đi vào môi trường tiến trình con hay không. Trong tự động hóa, cần xác định rõ **biến chỉ dùng cho code nội bộ** và **cấu hình được gửi sang tiến trình con**.

## 12. Thực thi script PowerShell và dot-sourcing ảnh hưởng scope

Có hai cách chạy một tệp PowerShell được nhắc đến nhiều:

```powershell
# Gọi script theo cách thông thường (trong script scope riêng)
& .\task.ps1

# Dot-source: thực thi nội dung trong phạm vi gọi hiện tại
. .\task.ps1
```

Lệnh đầu chạy script trong scope riêng (với ngữ cảnh phù hợp); biến do script tạo ra thường không còn ở scope người gọi sau khi kết thúc. Lệnh thứ hai **dot-source** nội dung, nên các phép gán và định nghĩa hàm trong tệp có thể xuất hiện ở scope người gọi.

Bảng đối chiếu:

| Cách gọi | Shell | Tác động phạm vi điển hình |
| --- | --- | --- |
| `bash script.sh` | Bash | Shell con chạy tệp, không sửa biến của shell cha |
| `source script.sh` | Bash | Chạy trong shell hiện tại, có thể sửa biến/cài hàm |
| `& .\script.ps1` | PowerShell | Gọi script trong scope thực thi riêng |
| `. .\script.ps1` | PowerShell | Dot-source trong scope hiện tại |

**Quy tắc sử dụng:** Chỉ `source`/dot-source khi mục tiêu là nạp hàm, cấu hình hoặc trạng thái vào phiên hiện tại và đã tin cậy nội dung tệp. Nếu mục tiêu là chạy một tác vụ độc lập, gọi script theo cách thông thường và giao tiếp qua tham số, đầu ra và mã thoát.

## 13. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| Bash báo `local: can only be used in a function` | Dùng `local` ở cấp script hoặc prompt | Đưa biến vào hàm, hoặc khai báo biến bình thường |
| Hàm Bash đổi giá trị của script ngoài ý muốn | Không dùng `local`; biến dùng chung tên | Khai báo `local` cho giá trị tạm trong hàm |
| Hàm Bash khác đọc được biến `local` không ngờ tới | Bash có dynamic scope | Dùng tham số và tránh phụ thuộc biến của caller |
| Bash báo `readonly variable` | Gán lại/`unset` biến readonly | Tạo biến mới hoặc thay thiết kế; thử nghiệm trong shell con |
| Script Bash con không thấy biến | Biến chưa `export` | Dùng `export` khi giá trị cần truyền vào môi trường con |
| `source` làm thay đổi cấu hình phiên đang mở | Chạy mã trong shell hiện tại | Chỉ source tệp tin cậy, hoặc chạy script bằng shell con |
| PowerShell gán `$variable` trong hàm nhưng ngoài hàm không đổi | Phép gán thuộc scope của hàm | Trả kết quả hoặc chủ đích dùng `$script:` |
| PowerShell báo biến không thể ghi | Biến có tùy chọn `ReadOnly` hoặc `Constant` | Kiểm tra `Get-Variable ... \| Select Options`, tránh ép thay đổi ngoài ý định |
| Một tiến trình khác sửa “giá trị readonly” được | Readonly chỉ bảo vệ tên trong scope/shell tương ứng | Không xem readonly như cơ chế bảo mật xuyên tiến trình |
| CI và terminal dùng biến khác nhau | Scope, export, profile và môi trường tiến trình khác | Xác định đầu vào, biến môi trường và cách gọi script rõ ràng |

### 13.1. Không lẫn lộn với quyền tệp hoặc bí mật

Một biến tên `PASSWORD` được đánh dấu readonly **không che giấu nội dung**. Giá trị có thể bị in ra log, xuất vào môi trường, truyền sang chương trình con hoặc tồn tại trong bộ nhớ. Các yêu cầu về bảo mật bí mật cần cơ chế quản lý secret và quyền truy cập riêng.

Tương tự, `readonly LOG_PATH=...` chỉ ngăn gán lại tên `LOG_PATH` trong shell đó; nó không làm tệp log ở đường dẫn tương ứng trở thành tệp chỉ đọc. Đây là hai lớp quản lý hoàn toàn khác.

## 14. Mẫu thiết kế script Bash dễ kiểm tra

Ví dụ script nhận đường dẫn một tệp, kiểm tra điều kiện và in ra kết quả. Nó sử dụng `local -r` cho đầu vào chỉ đọc sau khi hàm xác thực tham số, còn trạng thái thay đổi được dùng `local`.

```bash
#!/usr/bin/env bash

check_input() {
  if (( $# != 1 )); then
    printf 'Usage: check_input <file>\n' >&2
    return 2
  fi

  local -r input_path=$1
  local status='missing'

  if [[ -f $input_path ]]; then
    status='present'
  fi

  printf 'Input: %s\n' "$input_path"
  printf 'Status: %s\n' "$status"

  if [[ $status != 'present' ]]; then
    return 3
  fi
}

check_input "$@"
```

Ở đây:

- `input_path` cục bộ và chỉ đọc vì dữ liệu đầu vào của hàm không nên bị gán lại.
- `status` cục bộ nhưng thay đổi được vì nó ghi nhận tiến trình kiểm tra.
- `printf` in kết quả, `return` trả tình trạng cho caller.
- Dòng `check_input "$@"` bảo toàn ranh giới các đối số, kể cả đường dẫn chứa khoảng trắng.

Một script chạy trong CI có thể dựa vào mã thoát để quyết định bước tiếp theo. Mẫu này không cần prompt, alias trong terminal hoặc các biến toàn cục không được khai báo.

**Lưu ý lỗi thiết kế:** Nếu cần kết quả phân tích tệp phức tạp hơn, trả về dữ liệu qua stdout hoặc tệp định dạng rõ ràng; đừng dùng một biến toàn cục chung làm “hộp thư” giữa nhiều hàm nếu không có lý do cụ thể.

## 15. Mẫu PowerShell quản lý biến trong hàm

Ví dụ sau cũng phân biệt dữ liệu đầu vào cục bộ chỉ đọc và trạng thái đang thay đổi:

```powershell
function Test-InputFile {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string] $Path
    )

    New-Variable -Name InputPath -Value $Path -Option ReadOnly -Scope Local
    $status = 'missing'

    if (Test-Path -LiteralPath $InputPath -PathType Leaf) {
        $status = 'present'
    }

    Write-Verbose ("Input: {0}; Status: {1}" -f $InputPath, $status)

    if ($status -ne 'present') {
        return $false
    }

    return $true
}

Test-InputFile -Path '.\example.txt' -Verbose
```

Trong hàm, `InputPath` được tạo với `ReadOnly` để hạn chế gán lại ngoài ý muốn; `$status` là biến thông thường ở scope hàm. `[CmdletBinding()]` cho phép dùng tham số thông dụng `-Verbose`; `Write-Verbose` ghi chẩn đoán ra luồng verbose riêng, còn hàm trả giá trị Boolean trong luồng đầu ra chính, thay vì trực tiếp sửa một biến `$global:status`.

Các script PowerShell chạy không tương tác vẫn cần quy ước **mã thoát tiến trình** rõ ràng nếu được CI gọi. Đối với một chương trình thực thi hoàn chỉnh, lựa chọn xử lý lỗi, `throw`, `exit` hoặc quy ước đầu ra cần được thiết kế theo hợp đồng với runner. Giá trị Boolean do một hàm trả về không tự thay thế mọi quy tắc báo mã thoát của `pwsh -File`.

## 16. Bài tập thực hành

### Bài A — Biến cục bộ có che biến ngoài không?

Trong Bash, chạy:

```bash
message='outside'

show() {
  local message='inside'
  printf '1: %s\n' "$message"
}

show
printf '2: %s\n' "$message"
```

**Dự kiến:** dòng 1 in `inside`, dòng 2 in `outside`. Phân biệt việc thay đổi một biến ở scope ngoài và việc tạo tên cùng tên trong scope hàm.

### Bài B — Xác minh readonly mà không khóa phiên hiện tại

```bash
bash -c 'readonly PROTOCOL=v1; PROTOCOL=v2'
printf 'Child exit code: %s\n' "$?"
```

**Dự kiến:** Bash con báo không thể gán lại biến readonly và trả mã thoát khác 0. Shell cha có thể tiếp tục dùng bình thường; biến readonly được thử trong Bash con.

### Bài C — Biến cục bộ có truyền vào tiến trình con không?

```bash
run_demo() {
  local not_exported='local-value'
  local -x exported_value='environment-value'
  bash -c 'printf "not_exported=[%s]\nexported=[%s]\n" "$not_exported" "$exported_value"'
}

run_demo
```

**Dự kiến:** `not_exported` rỗng hoặc chưa có trong Bash con, còn `exported_value` được truyền qua environment. Nếu environment bên ngoài vốn đã có biến trùng tên, cần xóa xung đột trong môi trường thử nghiệm để kết quả dễ quan sát; đây là lý do đặt tên biến minh họa ít trùng với cấu hình thật.

### Bài D — Phân biệt ReadOnly và Constant của PowerShell

Chạy trong PowerShell thử nghiệm:

```powershell
function Test-Options {
    New-Variable -Name DemoReadOnly -Value 1 -Option ReadOnly -Scope Local
    New-Variable -Name DemoConstant -Value 2 -Option Constant -Scope Local

    Get-Variable DemoReadOnly, DemoConstant |
        Select-Object Name, Value, Options
}

Test-Options
```

**Dự kiến:** `Options` lần lượt chứa `ReadOnly` và `Constant`. Bài này **chỉ đọc thuộc tính**, không ép gán lại các biến để tránh gây lỗi ngoài ý muốn.

### Bài E — Đọc lại phạm vi PowerShell sau lời gọi hàm

```powershell
$runId = 'outer'

function Test-Scope {
    $runId = 'inner'
    Write-Output "Function: $runId"
}

Test-Scope
Write-Output "Caller: $runId"
```

**Dự kiến:** hàm in `inner`, caller in `outer`. Biến trong hàm không ghi đè biến ngoài khi dùng phép gán thông thường trong phạm vi con.

## 17. Câu hỏi tự kiểm tra

1. **`local` và `readonly` có cùng mục đích không?** Không. `local` xác định phạm vi; `readonly` ngăn gán lại trong shell.
2. **Bash cho phép `local variable=...` ở cấp cao nhất của script không?** Không; `local` dùng trong hàm.
3. **`local` của Bash có ngăn hàm được gọi từ caller đọc biến không?** Không hoàn toàn; Bash áp dụng dynamic scope cho biến cục bộ.
4. **`local count=1` có làm `count` chỉ đọc không?** Không. Dùng `local -r count=1` khi thực sự muốn cả hai tính chất.
5. **Bash con có tự nhận biến chỉ vì biến đó được khai báo `local` ở hàm cha không?** Không. Giá trị cần được export để đi vào môi trường một tiến trình mới.
6. **Biến readonly đã export sang Bash con có tự readonly ở shell con không?** Không chỉ nhờ environment; thuộc tính readonly của Bash cha không truyền qua ranh giới tiến trình theo cách đó.
7. **PowerShell `ReadOnly` và `Constant` khác nhau ở đâu?** `ReadOnly` có thể được vượt qua bằng `-Force` trong tình huống phù hợp; `Constant` không cho sửa/xóa ngay cả khi dùng `-Force`.
8. **PowerShell muốn chia sẻ trạng thái trong một script rõ ràng thì dùng gì?** Có thể dùng `$script:var` nếu thật sự cần, nhưng truyền tham số và trả kết quả thường dễ kiểm tra hơn.
9. **Vì sao `source file.sh` có thể làm biến của shell hiện tại thay đổi?** Vì lệnh trong tệp được thực thi ngay trong scope của shell gọi, khác với chạy Bash mới.
10. **Readonly có phải là cách lưu mật khẩu an toàn không?** Không. Nó là ràng buộc thao tác với tên biến, không che giá trị hay thay thế secret manager.

**Ghi nhớ:** **phạm vi cục bộ** giúp mỗi hàm kiểm soát dữ liệu của mình, còn **thuộc tính chỉ đọc** giúp giữ những giá trị đã xác định ổn định. Trong Bash, dùng `local`/`local -r` đúng bên trong hàm và nhớ rằng `export`, subshell, `source` có hành vi riêng. Trong PowerShell, phân biệt `local:`/`script:`/`global:` và hai lựa chọn `ReadOnly`/`Constant`. Thiết kế rõ phạm vi, hạn chế biến chia sẻ và trả lỗi có ý nghĩa sẽ giúp script dễ bảo trì và hoạt động ổn định trong môi trường tự động hóa.
