# Chuyển riêng stdout hoặc stderr

Một chương trình dòng lệnh có thể vừa in kết quả bình thường vừa báo cảnh báo hoặc lỗi. Khi tất cả thông báo cùng xuất hiện trên terminal, ta dễ tưởng chúng là một dòng dữ liệu duy nhất. **Chuyển riêng stdout hoặc stderr** giúp quyết định chính xác phần nào được hiển thị, phần nào được lưu vào file, và phần nào được chuyển cho bước xử lý kế tiếp.

Bài này thuộc chương **Luồng và chuyển hướng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung tập trung vào Bash/POSIX shell, PowerShell và Command Prompt: chuyển hướng riêng từng kênh, ghi đè so với nối thêm, bỏ một luồng, ảnh hưởng của pipeline và mã thoát, và mẫu script có thể tự động hóa an toàn, dễ kiểm tra trong CI/CD. Các ví dụ minh họa được thiết kế để không cần dữ liệu hệ thống nhạy cảm.

> **Mục tiêu:** Muốn chỉ lưu *kết quả*, chuyển hướng stdout. Muốn chỉ lưu *chẩn đoán/lỗi*, chuyển hướng stderr. Đừng gộp hai luồng nếu dữ liệu cho máy đọc hoặc yêu cầu log không đòi hỏi điều đó.

## 1. Ba luồng cơ bản: stdin, stdout, stderr

Đối với nhiều tiến trình, ba kênh đầu vào/đầu ra chuẩn là:

| File descriptor | Tên | Vai trò phổ biến |
| --- | --- | --- |
| `0` | `stdin` (standard input) | Nguồn dữ liệu đầu vào |
| `1` | `stdout` (standard output) | Kết quả bình thường |
| `2` | `stderr` (standard error) | Thông báo lỗi, cảnh báo, chẩn đoán |

Sơ đồ:

```text
stdin (0) ----> [ Chương trình ] ----> stdout (1) ----> terminal / file / pipe
                       |
                       +-------------> stderr (2) ----> terminal / file
```

Hai luồng stdout và stderr có thể cùng hiện trên **một terminal** vì chúng đều được nối vào terminal lúc khởi chạy. Nhưng chúng là hai kênh riêng; shell có thể đổi đích của từng kênh.

Trong Bash:

```bash
printf 'RESULT: 3 records\n'
printf 'ERROR: missing input\n' >&2
```

- `printf` đầu tiên ghi vào stdout (descriptor 1).
- `>&2` ở lệnh thứ hai khiến đầu ra của `printf` đi đến descriptor 2.
- Cả hai dòng thường xuất hiện trong terminal, nhưng xuất phát từ các luồng khác nhau.

**Phân biệt quan trọng:** stderr không nhất thiết là lỗi nghiêm trọng. Một ứng dụng có thể in tiến độ hoặc cảnh báo ra stderr nhưng vẫn trả mã thoát `0`. Ngược lại, có chương trình trả mã lỗi mà không in nội dung nào. **Mã thoát và nội dung stderr không phải cùng một thứ.**

## 2. Bash/POSIX shell: chuyển riêng stdout bằng `>`, `1>`

`>` là viết tắt của `1>` khi không có chỉ định descriptor khác:

```bash
printf 'ready\n' > output.log
printf 'ready\n' 1> output.log
```

Mỗi lệnh có thể **tạo file mới hoặc ghi đè nội dung file có sẵn**. Không thử trên file quan trọng. Chúng chỉ chuyển hướng stdout, không tác động đến stderr.

Ví dụ chương trình có cả hai kênh:

```bash
bash -c '
  printf "DATA: one row\n"
  printf "WARN: incomplete input\n" >&2
' > result.txt
```

Kết quả dự kiến:

- `result.txt` chứa dòng `DATA: one row`.
- `WARN: incomplete input` vẫn hiện ở terminal, vì stderr không bị chuyển hướng.

```text
command > result.txt

stdout (1) ----> result.txt
stderr (2) ----> terminal
```

### 2.1. `>>` và `1>>` nối thêm stdout

```bash
printf 'first\n' > result.log
printf 'second\n' >> result.log
```

File `result.log` có nội dung lần lượt `first` và `second`. Dấu `>>` nối thêm, còn `>` thường ghi đè.

| Cú pháp | Kênh | Cách mở file |
| --- | --- | --- |
| `command > out.txt` | stdout | Tạo hoặc ghi đè |
| `command 1> out.txt` | stdout | Tạo hoặc ghi đè |
| `command >> out.txt` | stdout | Tạo hoặc nối thêm |
| `command 1>> out.txt` | stdout | Tạo hoặc nối thêm |

## 3. Bash/POSIX shell: chuyển riêng stderr bằng `2>`, `2>>`

Descriptor `2` là stderr. Chỉ lưu stderr:

```bash
bash -c '
  printf "RESULT: operation complete\n"
  printf "ERROR: example warning\n" >&2
' 2> errors.txt
```

Kết quả:

- Dòng `RESULT: operation complete` vẫn xuất hiện trên terminal.
- `errors.txt` chỉ chứa `ERROR: example warning`.
- Stdout không tự được ghi vào `errors.txt`.

```text
command 2> errors.txt

stdout (1) ----> terminal
stderr (2) ----> errors.txt
```

Dùng `2>>` khi muốn nối thêm stderr:

```bash
bash -c 'printf "ERROR: first\n" >&2' 2> errors.log
bash -c 'printf "ERROR: second\n" >&2' 2>> errors.log
```

| Cú pháp | Tác động |
| --- | --- |
| `2> errors.log` | Tạo hoặc ghi đè file stderr |
| `2>> errors.log` | Tạo hoặc nối thêm stderr |
| `1> output.log` | Chỉ đổi đích stdout |
| `1>> output.log` | Chỉ nối thêm stdout |

**Dễ nhầm:** `2>file` là cú pháp chuyển descriptor số 2, không phải một tên file có tiền tố `2`.

### 3.1. Lệnh thành công vẫn có thể ghi stderr

```bash
bash -c '
  printf "Progress: 50 percent\n" >&2
  printf "data\n"
  exit 0
' 2> diagnostic.log
printf 'Exit code: %s\n' "$?"
```

`diagnostic.log` có thông báo tiến độ, nhưng mã thoát vẫn là `0`. Không nên xác định “job thất bại” chỉ vì file stderr có nội dung.

## 4. Lưu stdout và stderr thành hai file độc lập

Gắn mỗi descriptor vào đích riêng:

```bash
bash -c '
  printf "DATA: one record\n"
  printf "WARN: example diagnostic\n" >&2
' 1> stdout.log 2> stderr.log
```

`stdout.log` chỉ chứa dữ liệu stdout; `stderr.log` chứa chẩn đoán stderr.

```text
            +---- stdout (1) ------> stdout.log
[ command ]
            +---- stderr (2) ------> stderr.log
```

Có thể viết ngắn:

```bash
command > stdout.log 2> stderr.log
```

**Chú ý:** các ký hiệu `>` mở file đích trước khi chương trình chạy, nên một file cũ có thể bị **xóa nội dung** ngay cả khi lệnh sau đó gặp lỗi. Dùng tên file demo mới hoặc chọn chế độ append theo chính sách lưu trữ.

### 4.1. Ví dụ có thể đọc lại kết quả

Lệnh sau **tạo/ghi đè** hai file trong thư mục hiện tại; chỉ thực hành ở nơi không có file quan trọng trùng tên:

```bash
bash -c '
  printf "apple\nbanana\n"
  printf "WARN: sample\n" >&2
' > demo.out.txt 2> demo.err.txt

printf 'stdout file:\n'
cat demo.out.txt

printf 'stderr file:\n'
cat demo.err.txt
```

Kết quả file:

```text
demo.out.txt:
apple
banana

demo.err.txt:
WARN: sample
```

Nếu cần ghi log liên tiếp qua nhiều lần chạy:

```bash
bash -c 'printf "OK\n"; printf "WARN\n" >&2' >> demo.out.txt 2>> demo.err.txt
```

Lưu hai luồng vào hai file **không đảm bảo đồng bộ thứ tự thời gian** giữa các dòng, do mỗi kênh có thể có buffer và lịch ghi khác nhau. Nếu cần tương quan các sự kiện, ứng dụng nên kèm timestamp hoặc mã yêu cầu.

## 5. Bỏ một luồng, giữ nguyên luồng kia trên Unix

Trên Unix, `/dev/null` là thiết bị nhận và bỏ dữ liệu ghi vào. Dùng khi bạn muốn chỉ giữ một kênh.

**Bỏ stdout nhưng vẫn hiện stderr:**

```bash
bash -c '
  printf "DATA: ignored\n"
  printf "ERROR: visible\n" >&2
' > /dev/null
```

**Bỏ stderr nhưng vẫn thấy stdout:**

```bash
bash -c '
  printf "DATA: visible\n"
  printf "ERROR: ignored\n" >&2
' 2> /dev/null
```

**Bỏ cả hai:**

```bash
bash -c '
  printf "DATA\n"
  printf "ERROR\n" >&2
' > /dev/null 2>&1
```

| Mục tiêu | Bash/POSIX shell |
| --- | --- |
| Bỏ stdout, giữ stderr | `command > /dev/null` |
| Bỏ stderr, giữ stdout | `command 2> /dev/null` |
| Bỏ cả hai | `command > /dev/null 2>&1` |
| Lưu stdout, bỏ stderr | `command > out.txt 2> /dev/null` |
| Lưu stderr, bỏ stdout | `command > /dev/null 2> errors.txt` |

**Cẩn trọng:** Che stderr có thể làm mất chẩn đoán. Nó không sửa mã thoát của chương trình:

```bash
bash -c '
  printf "Fatal condition\n" >&2
  exit 7
' 2> /dev/null

code=$?
printf 'Exit code: %s\n' "$code"
```

Ở đây bạn vẫn thấy `Exit code: 7`, dù nội dung stderr đã bị bỏ. Trong CI, luôn xử lý trạng thái thất bại thay vì chỉ làm log trông “sạch”.

## 6. `2>&1` là sao chép đích descriptor, không phải tách luồng

Cú pháp:

```bash
command > combined.log 2>&1
```

có nghĩa:

1. `> combined.log` chuyển stdout sang file.
2. `2>&1` cho stderr **sao chép đích hiện tại của stdout**.
3. Cả hai luồng cùng ghi vào file.

Nếu muốn **hai file riêng**, dùng:

```bash
command > out.log 2> err.log
```

chứ không dùng `2>&1`.

### 6.1. Thứ tự redirection cực kỳ quan trọng

Hai lệnh sau không tương đương:

```bash
command > combined.log 2>&1
command 2>&1 > out.log
```

Với lệnh thứ hai, stderr được sao chép sang **đích stdout ban đầu** (thường terminal) trước khi stdout chuyển sang file `out.log`.

```text
> combined.log 2>&1          2>&1 > out.log

stdout ---> combined.log      stdout ---> out.log
stderr ---> combined.log      stderr ---> terminal (đích stdout cũ)
```

Shell xử lý redirection theo **thứ tự từ trái sang phải**. Sao chép descriptor không tạo một liên kết “luôn đi theo” những thay đổi tiếp theo.

### 6.2. `1>&2` và `>&2` đưa thông báo vào stderr

```bash
printf 'DIAGNOSTIC\n' 1>&2
printf 'ERROR: failed validation\n' >&2
```

`1>&2` sao chép đích stderr sang stdout của lệnh. Trong nhiều shell, `>&2` là dạng viết gọn thường dùng để một câu `printf` phát thông báo lỗi.

**Phân biệt chiều:** `2>&1` chuyển đích stderr theo stdout; `1>&2` chuyển đích stdout theo stderr.

## 7. Pipeline chỉ dẫn stdout sang chương trình kế tiếp

Trong Bash/POSIX shell:

```bash
producer | consumer
```

thông thường **stdout của producer** được nối vào **stdin của consumer**. Stderr của producer vẫn đến terminal hoặc đích stderr đã được chỉ định.

```bash
bash -c '
  printf "alpha\nbeta\n"
  printf "WARN: sample\n" >&2
' | grep alpha
```

- `grep` nhận dữ liệu stdout và chỉ in `alpha`.
- `WARN: sample` từ stderr vẫn hiện ở terminal, không bị `grep` lọc.
- Bạn giữ được tính thuần nhất của luồng dữ liệu cho bước xử lý sau.

Muốn **lọc stdout nhưng lưu stderr riêng**:

```bash
bash -c '
  printf "alpha\nbeta\n"
  printf "WARN: sample\n" >&2
' 2> errors.log | grep alpha
```

Ở đây `grep` chỉ nhận stdout qua pipe; `errors.log` chỉ chứa stderr.

### 7.1. Khi cố ý gộp trước pipe

```bash
bash -c '
  printf "DATA: alpha\n"
  printf "ERROR: beta\n" >&2
' 2>&1 | grep 'DATA'
```

`2>&1` khiến cả stdout và stderr cùng được chuyển đến pipe. Điều đó hữu ích nếu bạn **chủ động tìm trong log kết hợp**, nhưng không phù hợp nếu consumer chờ dữ liệu JSON, CSV hoặc một định dạng máy đọc xác định.

**Bẫy:** Lọc một pipeline sao cho chỉ còn dòng `DATA` không có nghĩa ứng dụng nguồn không phát lỗi. Nó chỉ cho thấy bước lọc đã bỏ những dòng khác.

### 7.2. Exit status của pipeline không tự phản ánh mọi lệnh

Theo quy tắc mặc định của nhiều shell, mã thoát pipeline thường là mã của **lệnh cuối**, không phải nhất thiết của producer.

```bash
bash -c 'printf "producer failed\n" >&2; exit 7' | cat
printf 'Pipeline exit code: %s\n' "$?"
```

Nếu `cat` thành công, pipeline có thể trả `0` dù producer đã trả `7`. Đây là vấn đề **mã thoát pipeline**, không phải lỗi của việc chuyển stderr.

Trong Bash, `pipefail` có thể giúp pipeline báo thất bại của thành phần:

```bash
(
  set -o pipefail
  bash -c 'printf "producer failed\n" >&2; exit 7' | cat
  printf 'With pipefail: %s\n' "$?"
)
```

`pipefail` trả trạng thái của lệnh thất bại bên phải nhất, hoặc `0` nếu tất cả thành công. Nó không phải tính năng bắt buộc của mọi POSIX `sh`. Khi cần biết mã của **từng thành phần** trong Bash, có thể đọc mảng `PIPESTATUS` ngay sau pipeline; một lệnh thực thi khác có thể cập nhật mảng đó.

## 8. Chuyển hướng một nhóm lệnh hoặc hàm

Thay vì lặp redirection ở mọi câu lệnh, gắn nó với cả nhóm:

```bash
{
  printf 'step 1\n'
  printf 'step 2\n'
  printf 'WARN: sample\n' >&2
} > group.out.log 2> group.err.log
```

Mọi stdout của nhóm đi đến `group.out.log`; stderr đến `group.err.log`, trừ khi một lệnh trong nhóm tự chỉ định lại kênh.

Hàm Bash cũng có thể được gọi với redirection của toàn hàm:

```bash
run_check() {
  printf 'RESULT: complete\n'
  printf 'WARN: cache incomplete\n' >&2
}

run_check > check.out.log 2> check.err.log
```

Điều này giúp quy tắc logging nằm **ở ranh giới hàm**, không rải rác qua các lệnh bên trong.

### 8.1. Subshell giới hạn phạm vi của những thay đổi

```bash
(
  printf 'inside\n'
  printf 'inside warning\n' >&2
) > isolated.out.log 2> isolated.err.log

printf 'Outside: back to original stdout\n'
```

Chỉ nhóm `( ... )` bị chuyển hướng. Lệnh cuối tiếp tục ghi stdout bình thường của shell cha.

Đừng dùng `exec >file` hoặc `exec 2>file` một cách tùy tiện trong phiên shell tương tác: chúng có thể **thay đổi lâu dài descriptor của cả shell**. Với học tập và script đơn giản, gắn redirection trực tiếp với một lệnh, nhóm hoặc subshell dễ kiểm soát hơn.

## 9. Khi shell không mở được file log

Redirection có thể thất bại **trước khi chương trình chính chạy**, ví dụ đường dẫn đích không tồn tại hoặc người dùng không có quyền ghi:

```bash
# Minh họa lỗi nếu thư mục đích không tồn tại:
command > ./missing-directory/output.log
```

Trong trường hợp này, thông báo lỗi có thể do **shell mở file** tạo ra, chứ không phải do `command`. Vì vậy, kiểm tra thư mục log và quyền ghi thuộc phần chuẩn bị môi trường.

Khi triển khai logging:

- Quy định rõ file nào **ghi đè sau mỗi lần chạy** và file nào **append lịch sử**.
- Không chuyển stdout sang file cũng là **đầu vào quan trọng** của chương trình sắp chạy: `>` có thể làm trống file trước khi ứng dụng đọc.
- File log có thể chứa đường dẫn, thông tin tài khoản hoặc secret; áp dụng quyền đọc phù hợp và tránh ghi giá trị nhạy cảm không cần thiết.
- Nhiều tiến trình append vào cùng file có thể khiến các bản ghi xen kẽ; nếu thứ tự tuyệt đối quan trọng, cần cơ chế log có đồng bộ.
- Bash `set -o noclobber` (tương đương `set -C`) có thể ngăn một số trường hợp ghi đè bằng `>`, nhưng không thay thế kiểm soát quyền hay chống mọi race condition.

**Nguyên tắc:** chuyển đúng luồng và giữ mã lỗi quan trọng hơn việc đơn thuần làm terminal không còn hiện thông báo.

## 10. PowerShell: stdout tương ứng success stream, stderr tương ứng error stream

PowerShell dùng hệ thống **luồng** phong phú hơn Bash. Trong PowerShell, có thể phân biệt:

| Số luồng PowerShell | Tên | Ví dụ thường gặp |
| --- | --- | --- |
| `1` | Success | `Write-Output`, đối tượng đầu ra cmdlet |
| `2` | Error | `Write-Error`, lỗi cmdlet |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` |
| `5` | Debug | `Write-Debug` |
| `6` | Information | `Write-Information` và thông báo của `Write-Host` trong PowerShell hiện đại |

Đối với **ứng dụng native**, stdout và stderr của tiến trình bên ngoài được PowerShell xử lý và chuyển tiếp vào các luồng liên quan. Tuy nhiên, **luồng PowerShell có thể chứa đối tượng**, không chỉ byte văn bản như một file descriptor của Unix; cách định dạng lỗi khi xuất file có thể khác nội dung mà chương trình native thực sự ghi ra.

### 10.1. Chỉ chuyển success stream vào file

```powershell
& {
    Write-Output 'RESULT: one record'
    Write-Error 'ERROR: sample diagnostic' -ErrorAction Continue
} 1> ps.out.txt
```

- `ps.out.txt` nhận dữ liệu từ **success stream** (luồng 1).
- Lỗi từ `Write-Error` vẫn đến **error stream**, thường hiện ở terminal.
- Các đối tượng được chuyển thành văn bản khi viết vào file bằng toán tử `>`.

Viết `> ps.out.txt` tương đương `1> ps.out.txt` cho success stream trong những trường hợp phổ biến.

### 10.2. Chỉ chuyển error stream vào file

```powershell
& {
    Write-Output 'RESULT: one record'
    Write-Error 'ERROR: sample diagnostic' -ErrorAction Continue
} 2> ps.err.txt
```

`RESULT: one record` vẫn được gửi ra success stream, còn `ps.err.txt` nhận lỗi được định dạng từ error stream. File lỗi có thể chứa **thông tin bổ sung của ErrorRecord**, không phải nhất thiết một dòng giống hệt chuỗi truyền cho `Write-Error`.

### 10.3. Lưu hai luồng vào hai file khác nhau

```powershell
& {
    Write-Output 'RESULT: one record'
    Write-Error 'ERROR: sample diagnostic' -ErrorAction Continue
} 1> ps.out.txt 2> ps.err.txt
```

Ví dụ tạo hoặc ghi đè hai file. Nó minh họa cùng mục tiêu tách kết quả khỏi lỗi như Bash, nhưng đối tượng PowerShell và cách định dạng sang file có khác biệt.

| Mục tiêu | PowerShell |
| --- | --- |
| Lưu success stream | `command 1> output.txt` |
| Lưu error stream | `command 2> errors.txt` |
| Lưu riêng hai luồng | `command 1> output.txt 2> errors.txt` |
| Nối thêm success stream | `command 1>> output.txt` |
| Nối thêm error stream | `command 2>> errors.txt` |

**Chú ý:** `Write-Warning` đi vào **warning stream (3)**, không phải error stream (2). Nếu lệnh ghi cảnh báo và bạn chỉ dùng `2>`, cảnh báo thường vẫn xuất hiện, tùy cách hiển thị và cấu hình của phiên PowerShell.

## 11. PowerShell: bỏ luồng và gộp luồng có chủ đích

PowerShell dùng `$null` trong cú pháp chuyển hướng khi muốn **bỏ đầu ra**.

Chỉ bỏ success stream, giữ error stream:

```powershell
& {
    Write-Output 'DATA: discard this'
    Write-Error 'ERROR: keep this' -ErrorAction Continue
} 1> $null
```

Chỉ bỏ error stream, giữ success stream:

```powershell
& {
    Write-Output 'DATA: keep this'
    Write-Error 'ERROR: discard this' -ErrorAction Continue
} 2> $null
```

Trong PowerShell, có thể dùng:

```powershell
# Chỉ bỏ luồng 2:
Get-Item -LiteralPath '.\missing-file-example' 2> $null

# Bỏ mọi luồng có thể chuyển hướng (1..6) của lệnh:
Get-Item -LiteralPath '.\missing-file-example' *> $null
```

`*>` là cú pháp PowerShell cho **mọi luồng có thể chuyển hướng**, không phải cú pháp POSIX shell. Đừng nhầm nó với `2>`, vì `2>` chỉ tác động đến error stream.

### 11.1. `Out-Null` và redirection `2> $null` không giống nhau

```powershell
Get-ChildItem -LiteralPath '.' | Out-Null
```

`Out-Null` bỏ các đối tượng của **success pipeline**, nhưng không tự có nghĩa là mọi error/warning/information stream cũng bị bỏ. Nếu cần chỉ loại error stream, `2> $null` thể hiện ý định đó rõ hơn.

**Giới hạn:** dùng `-ErrorAction SilentlyContinue` trên một cmdlet có thể **điều khiển hành vi lỗi của chính cmdlet**, không phải một phép chuyển hướng file descriptor tương đương ở tất cả các tình huống. Nó có thể tác động cách xử lý lỗi; cần chọn theo mục đích.

### 11.2. `2>&1` và `*>` khác nhau

Trong PowerShell:

```powershell
& {
    Write-Output 'RESULT'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1
```

`2>&1` đưa **error stream** vào **success stream**. Với lệnh PowerShell, kết quả có thể chứa **ErrorRecord hoặc đối tượng liên quan** chứ không chỉ chuỗi văn bản thuần. Khi cần hai luồng riêng để xử lý, đừng gộp chúng trước.

Nếu muốn lưu nhiều luồng vào một file theo tính năng PowerShell:

```powershell
& {
    Write-Output 'RESULT'
    Write-Warning 'WARN'
    Write-Error 'ERROR' -ErrorAction Continue
} *> ps.all.log
```

`*>` bao gồm các luồng PowerShell có thể chuyển hướng, không chỉ success và error. Đừng vô ý dùng nó khi log thành công phải được giữ sạch để máy đọc.

### 11.3. Đừng đánh đồng lỗi và mã thoát PowerShell

`Write-Error` thường tạo **lỗi không kết thúc** (*non-terminating error*) theo mặc định, còn `throw` có thể làm điều khiển luồng thay đổi bằng lỗi kết thúc. Với chương trình native, mã thoát được phản ánh trong `$LASTEXITCODE`.

Ví dụ chương trình PowerShell con trả mã 5:

```powershell
$pwshExe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Path
& $pwshExe -NoProfile -Command 'exit 5' 2> $null
Write-Output ("Native process exit code: {0}" -f $LASTEXITCODE)
```

Ví dụ yêu cầu có `pwsh` trong `PATH`. Luồng stderr có thể rỗng, nhưng `$LASTEXITCODE` vẫn là `5`. Việc dùng `2> $null` không biến trạng thái của native process thành thành công.

Với script PowerShell được CI gọi, hãy quyết định rõ cơ chế báo lỗi bằng `throw`, `exit` và quy tắc của runner; không dùng sự hiện diện của nội dung trong `ps.err.txt` làm tiêu chí duy nhất.

## 12. PowerShell: sự khác biệt khi chuyển dữ liệu native sang file

Đối với PowerShell, toán tử `>` thường chuyển **đối tượng PowerShell thành văn bản** theo cơ chế xuất file. Phiên bản PowerShell và loại nguồn dữ liệu có thể ảnh hưởng encoding, cách định dạng và việc giữ nguyên byte.

Một vài nguyên tắc:

- Không mặc định file do `>` ghi từ **cmdlet PowerShell** có định dạng văn bản giống file do Bash ghi từ chương trình native.
- Windows PowerShell 5.1 và PowerShell 7 có khác biệt về encoding mặc định khi ghi file; không suy một encoding cho mọi môi trường.
- Trong PowerShell 7.4 trở lên, chuyển stdout của **ứng dụng native** trực tiếp vào file có thể bảo toàn byte thay vì bắt buộc đi qua chuyển đổi văn bản như trước. Hành vi này không có nghĩa mọi pipeline và mọi luồng lỗi đều là byte stream.
- Nếu đang vận chuyển **dữ liệu nhị phân** qua stdout, cần cơ chế ghi file bảo toàn byte được xác minh theo phiên bản PowerShell đích; `2>` dành cho lỗi/chẩn đoán không thay thế giao diện dữ liệu nhị phân.

**Phân biệt:** bài học đang hướng dẫn **chọn kênh nào được chuyển hướng**, còn định dạng bản ghi, encoding và byte fidelity là các yêu cầu bổ sung phải được xác định khi xây dựng pipeline thật.

## 13. Command Prompt: `>`, `1>`, `2>` và file `NUL`

Command Prompt (`cmd.exe`) cũng dùng descriptor `1` cho stdout và `2` cho stderr của nhiều chương trình.

Ví dụ file batch:

```bat
@echo off

echo RESULT: one row > cmd.out.txt
echo ERROR: sample diagnostic 1>&2
```

Dòng đầu ghi vào file `cmd.out.txt`; dòng thứ hai gửi thông báo sang stderr bằng `1>&2`.

Để chuyển riêng stderr của một lệnh:

```bat
some-command 2> cmd.err.txt
```

`some-command` chỉ là tên minh họa; khi thực hành phải thay bằng lệnh có thật. Câu lệnh trên chuyển **stderr** sang file, còn stdout vẫn theo đích ban đầu.

### 13.1. Nhóm CMD phát hai luồng để thử nghiệm

Ví dụ sau tạo hoặc ghi đè hai file trong thư mục hiện tại:

```bat
@echo off
(
  echo RESULT: two records
  echo ERROR: synthetic diagnostic 1>&2
) 1> cmd.out.txt 2> cmd.err.txt

type cmd.out.txt
type cmd.err.txt
```

Lệnh `type` cuối minh họa đọc lại file. Hai file riêng cho dữ liệu và lỗi tương tự Bash, nhưng CMD có quy tắc riêng về ký tự `%`, `^`, dấu nháy và cú pháp trong khối ngoặc.

### 13.2. `>>` và `2>>` trên CMD

```bat
echo first result 1> cmd.out.log
echo second result 1>> cmd.out.log

echo first diagnostic 2> cmd.err.log 1>&2
echo second diagnostic 2>> cmd.err.log 1>&2
```

`echo` vốn ghi ra stdout, nên ví dụ diagnostic cần đặt `2> cmd.err.log` **trước** `1>&2` để đầu ra của `echo` được nối tới đích stderr mới. Nếu đảo lại thành `1>&2 2> cmd.err.log`, descriptor 1 đã sao chép đích stderr cũ (thường là terminal), nên file có thể không nhận dòng `echo` mong đợi. Trong batch thật, chuyển hướng **cả nhóm lệnh** như mục 13.1 cũng là cách tránh lỗi thứ tự.

### 13.3. Bỏ một luồng trên Windows bằng `NUL`

CMD dùng thiết bị `NUL`, **không dùng `/dev/null`** như Unix.

```bat
REM Bỏ stdout, vẫn hiển thị stderr:
some-command >NUL

REM Bỏ stderr, vẫn hiển thị stdout:
some-command 2>NUL

REM Bỏ cả hai:
some-command >NUL 2>&1

REM Lưu stdout, bỏ stderr:
some-command > cmd.out.txt 2>NUL

REM Lưu stderr, bỏ stdout:
some-command >NUL 2> cmd.err.txt
```

Các dòng là mẫu cú pháp; thay `some-command` bằng chương trình phù hợp trước khi chạy.

### 13.4. `2>&1` trong CMD vẫn cần chú ý thứ tự

```bat
some-command > combined.log 2>&1
some-command 2>&1 > output.log
```

Dạng đầu hướng hai kênh đến `combined.log`; dạng sau **không tương đương** vì stderr đã sao chép đích stdout trước khi stdout chuyển sang `output.log`. Đây là cùng nguyên tắc descriptor của Bash, mặc dù toàn bộ cú pháp parse CMD có chi tiết riêng.

## 14. Bảng đối chiếu Bash, PowerShell, CMD

| Mục tiêu | Bash/POSIX shell | PowerShell | CMD |
| --- | --- | --- | --- |
| Chỉ lưu stdout/success | `cmd > out.log` | `cmd 1> out.log` | `cmd 1> out.log` |
| Chỉ lưu stderr/error | `cmd 2> err.log` | `cmd 2> err.log` | `cmd 2> err.log` |
| Lưu riêng hai kênh | `cmd >out.log 2>err.log` | `cmd 1>out.log 2>err.log` | `cmd 1>out.log 2>err.log` |
| Nối stdout/success | `cmd >>out.log` | `cmd 1>>out.log` | `cmd 1>>out.log` |
| Nối stderr/error | `cmd 2>>err.log` | `cmd 2>>err.log` | `cmd 2>>err.log` |
| Bỏ stdout/success | `cmd >/dev/null` | `cmd 1>$null` | `cmd >NUL` |
| Bỏ stderr/error | `cmd 2>/dev/null` | `cmd 2>$null` | `cmd 2>NUL` |
| Gộp stderr vào stdout | `cmd 2>&1` | `cmd 2>&1` | `cmd 2>&1` |
| Bỏ mọi luồng PowerShell | Không có cú pháp tương đương cho mọi loại stream | `cmd *>$null` | Không có stream PowerShell tương ứng |

Tên `cmd` trong bảng là **chỗ giữ chỗ**, không nhất thiết là chương trình `cmd.exe`. Khi chuyển ví dụ giữa các shell, phải thay ký hiệu null device và hiểu khác biệt giữa **PowerShell success/error streams** và **descriptor byte của tiến trình native**.

## 15. Mã thoát: đừng để redirection che quyết định thành công/thất bại

Cú pháp chuyển hướng định tuyến dữ liệu, **không phải cơ chế xác định thành công**.

Bash:

```bash
bash -c '
  printf "RESULT\n"
  printf "ERROR\n" >&2
  exit 5
' > run.out.log 2> run.err.log

status=$?
printf 'Exit status: %s\n' "$status"
```

`status` là mã của tiến trình Bash con vừa chạy; file log được tách biệt. Nếu dùng pipeline, cần xét `pipefail` hoặc mã của từng lệnh chứ không chỉ `$?` sau consumer.

PowerShell với **native executable**:

```powershell
$pwshExe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Path

& $pwshExe -NoProfile -Command 'Write-Output "RESULT"; [Console]::Error.WriteLine("ERROR"); exit 5' 1> run.out.log 2> run.err.log
$exitCode = $LASTEXITCODE

Write-Output ("Exit status: {0}" -f $exitCode)
```

Mẫu này yêu cầu có `pwsh`. `$LASTEXITCODE` dành cho mã thoát của **ứng dụng native**; lỗi PowerShell `Write-Error` trong cùng phiên có quy tắc xử lý riêng và không tự đặt một mã thoát native tương đương.

CMD:

```bat
@echo off
cmd /d /c "exit /b 5" 2>NUL
echo Exit status: %ERRORLEVEL%
```

Trong CMD, đọc `%ERRORLEVEL%` **ngay sau** lệnh bạn muốn đo. Với các khối ngoặc và delayed expansion, thời điểm mở rộng biến cũng cần được xem xét; không thể sao chép mẫu `$?` của Bash sang CMD.

### 15.1. Khi chính redirection thất bại

Nếu shell không mở được `run.err.log` do quyền hạn, đường dẫn hoặc quota, lệnh đích có thể **chưa bắt đầu chạy**. Trạng thái lúc đó phản ánh lỗi chuẩn bị redirection, không nhất thiết là lỗi của executable. Cần chẩn đoán riêng hạ tầng ghi log và không mù quáng diễn giải một mã thành “lỗi của ứng dụng”.

## 16. Mẫu script Bash tách dữ liệu và log lỗi, bảo toàn mã thoát

Một bước CI có thể cần lưu stdout để máy đọc, lưu stderr để chẩn đoán và **báo thất bại đúng** cho runner.

Ví dụ mô phỏng một tác vụ thất bại với dữ liệu an toàn:

```bash
#!/usr/bin/env bash

out_file='./job.stdout.log'
err_file='./job.stderr.log'

# Chỉ chạy trong thư mục thử nghiệm:
# hai file trên sẽ bị tạo mới hoặc ghi đè.
if bash -c '
  printf "item-1\nitem-2\n"
  printf "ERROR: simulated failure\n" >&2
  exit 4
' > "$out_file" 2> "$err_file"; then
  status=0
else
  status=$?
fi

printf 'stdout saved to: %s\n' "$out_file"
printf 'stderr saved to: %s\n' "$err_file"
printf 'job exit status: %s\n' "$status"

if (( status != 0 )); then
  printf 'Job failed. Inspect stderr log.\n' >&2
  exit "$status"
fi

printf 'Job completed.\n'
```

Điểm đáng học:

1. `> "$out_file"` và `2> "$err_file"` chỉ định **hai file riêng**, không gộp luồng.
2. `if ...; then ... else status=$?` lưu **mã thoát ngay trong nhánh thất bại**. Đừng dùng `if ! command; then status=$?` rồi tưởng `$?` còn là mã gốc; `!` đã đảo điều kiện và trạng thái.
3. Kết quả trong stdout **không bị trộn** với dòng lỗi của tác vụ.
4. Script báo cho CI mã `4` của bước minh họa và ghi thông báo gọn ra stderr.
5. Trong bài tập này, file `job.stdout.log` và `job.stderr.log` có thể bị ghi đè; trên hệ thống thật, chọn thư mục lưu log và chế độ xoay vòng phù hợp.

Với một chương trình thật, thay khối `bash -c` bằng executable và đối số chính xác, ví dụ `"$tool_exe" "$input_file"` nếu chương trình hỗ trợ. Tránh biến dữ liệu người dùng thành chuỗi mã bằng `eval`.

## 17. Logging an toàn và có thể kiểm tra

Tách stdout/stderr hữu ích, nhưng muốn logging đáng tin cần thêm chính sách:

- **Dữ liệu hay nhật ký?** Nếu stdout là JSON hoặc CSV, đừng ghi thông báo tiến độ vào đó. Hãy đưa tiến độ hoặc chẩn đoán vào stderr hay cơ chế log riêng của ứng dụng.
- **Bảo mật:** Stderr có thể chứa đường dẫn, tham số, token hay nội dung file. Không tự động tải toàn bộ stderr lên hệ thống công khai; kiểm tra và che dữ liệu nhạy cảm.
- **Quyền file:** File log cần được tạo tại vị trí tài khoản runner được ghi và có quyền đọc theo nguyên tắc tối thiểu.
- **Ghi đè hoặc append:** `>` thích hợp với output mỗi lần chạy riêng; `>>` phù hợp với log lịch sử khi đã có quy tắc giữ dung lượng.
- **Nhiều tiến trình:** Không suy rằng mọi dòng từ hai tiến trình append cùng file sẽ liên tiếp và có thứ tự tuyệt đối; nếu quan trọng, dùng logger hỗ trợ concurrency.
- **Bộ đệm:** Stdout nối pipe/file có thể được buffer khác stdout gắn terminal. Thứ tự quan sát giữa hai luồng có thể thay đổi.
- **Mã thoát:** Luôn xem mã thoát hoặc quy tắc lỗi của shell, không suy ra thành công chỉ từ việc stderr trống.
- **Tính toàn vẹn dữ liệu:** PowerShell và native executable khác nhau về kiểu luồng/encoding; nếu chuyển dữ liệu nhị phân, phải chọn cách ghi giữ nguyên byte.

### 17.1. Khi nào nên gộp hai luồng?

Việc gộp bằng `2>&1` hoặc cơ chế PowerShell tương ứng có thể có ích khi một hệ thống logging **chỉ chấp nhận một kênh** và bạn cần một transcript tương đối đầy đủ để đọc bằng mắt.

Nhưng trong hệ thống xử lý dữ liệu:

```text
stdout: {"result": 42}
stderr: WARNING: cache was cold
```

Nếu trộn thành một luồng, đầu ra **không còn là một JSON document hợp lệ**. Bởi vậy, khi consumer cần JSON, CSV, dòng số hoặc một protocol cụ thể, hãy **giữ stdout sạch** và chuyển stderr riêng.

### 17.2. Kiểm thử bằng chương trình phát hai luồng thay vì dữ liệu thật

Một đoạn kiểm thử Bash an toàn:

```bash
bash -c '
  printf "OK: test stdout\n"
  printf "WARN: test stderr\n" >&2
'
```

Đây là phép thử **không tạo file**. Hãy áp dụng từng biến thể `> /dev/null`, `2> /dev/null`, `1> new-output.txt`, `2> new-error.txt` để quan sát độc lập. Việc thử trên file **mới trong thư mục được phép** giúp tránh mất dữ liệu vì truncate.

## 18. Chẩn đoán lỗi khi chuyển riêng luồng

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Lỗi vẫn hiện dù đã có `> output.log` | Chỉ stdout được chuyển, stderr còn ở terminal | Dùng `2> error.log` nếu muốn tách lỗi |
| Không thấy stdout nhưng thông báo lỗi vẫn có | Đã dùng `> /dev/null` hoặc `1> $null` | Kiểm tra đúng descriptor và shell |
| File stderr rỗng nhưng job thất bại | Ứng dụng trả mã lỗi không ghi stderr | Kiểm tra `$?`, `$LASTEXITCODE`, `%ERRORLEVEL%` |
| File stderr có nội dung nhưng job thành công | Ứng dụng dùng stderr cho cảnh báo/tiến độ | Xem hợp đồng ứng dụng và mã thoát |
| `2>&1 >out.log` không lưu lỗi vào file | Thứ tự redirection sai mục đích | Dùng `>out.log 2>&1` nếu muốn gộp |
| Hai file log cùng bị trộn | Đã dùng `2>&1` ở một chỗ khác | Đổi thành `1>out.log 2>err.log` |
| Pipeline nhận thông báo lỗi như dữ liệu | Đã merge stderr vào stdout trước `|` | Giữ `2>err.log` riêng trước pipeline |
| Bash pipeline trả 0 dù producer lỗi | Mã thoát mặc định thuộc lệnh cuối | Dùng `pipefail` nếu là Bash và cần quy tắc đó |
| CMD không hiểu `/dev/null` | Sai null device của hệ điều hành | Dùng `NUL` trong CMD |
| PowerShell `Write-Warning` vẫn hiển thị sau `2>` | Warning thuộc luồng 3 | Xử lý luồng phù hợp; đừng coi warning là error stream |
| PowerShell file lỗi chứa nhiều metadata | ErrorRecord có định dạng/đối tượng, không đơn thuần một dòng | Chọn cách format/log có cấu trúc phù hợp |
| Lệnh không chạy sau khi đặt `>file` | Không mở được đích, thiếu quyền/thư mục | Kiểm tra file đích và quyền của runner |
| Log bị xóa ở mỗi lần chạy | Dùng `>` thay vì `>>` | Chọn append hoặc tên file mới theo yêu cầu |

**Ghi nhớ khi debug:** hỏi lần lượt “Dữ liệu này đi từ descriptor/stream nào?”, “Shell nào đang đọc cú pháp chuyển hướng?”, “Đích được mở thành công chưa?”, và “Mã thoát của lệnh nào đang được kiểm tra?”.

## 19. Bài tập thực hành và đáp án

### Bài A — Chỉ lưu stdout trên Bash

```bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' > lesson.out.txt
```

**Câu hỏi:** Dòng nào xuất hiện trên terminal, dòng nào nằm trong file?

**Đáp án:** `lesson.out.txt` chứa `DATA`. `WARN` vẫn được hiển thị ở terminal vì stderr chưa đổi đích. Lệnh **tạo hoặc ghi đè** file demo; chỉ chạy tại thư mục thử nghiệm.

### Bài B — Chỉ lưu stderr

```bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' 2> lesson.err.txt
```

**Đáp án:** stdout in `DATA` trên terminal; `lesson.err.txt` chứa `WARN`. Dấu `2>` không đổi đích stdout.

### Bài C — Hai file độc lập

```bash
bash -c 'printf "OK\n"; printf "ERROR\n" >&2' > lesson.out.txt 2> lesson.err.txt
```

**Đáp án:** `OK` ở `lesson.out.txt`, `ERROR` ở `lesson.err.txt`. Cả hai file có thể bị ghi đè trước khi ứng dụng chạy.

### Bài D — Chỉ bỏ stdout

```bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' >/dev/null
```

**Đáp án:** Chỉ thấy `WARN` trên terminal; `DATA` bị bỏ. Không có lý do để coi mã thoát thay đổi chỉ vì dùng `/dev/null`.

### Bài E — Thứ tự của `2>&1`

So sánh:

```bash
bash -c 'printf "OK\n"; printf "WARN\n" >&2' > merged.txt 2>&1
bash -c 'printf "OK\n"; printf "WARN\n" >&2' 2>&1 > stdout-only.txt
```

**Đáp án:** Câu đầu lưu cả hai luồng vào `merged.txt`. Câu sau lưu stdout vào `stdout-only.txt`, còn stderr về đích stdout ban đầu (thường terminal). Vì thế **thứ tự redirection không hoán đổi tự do được**.

### Bài F — Stderr có đi qua pipeline không?

```bash
bash -c 'printf "alpha\nbeta\n"; printf "WARN\n" >&2' | grep alpha
```

**Đáp án:** `grep` lọc stdout và in `alpha`; `WARN` vẫn ở stderr, thường hiện trên terminal. Dấu `|` mặc định không chuyển stderr của producer vào stdin consumer.

### Bài G — PowerShell success và error

```powershell
& {
    Write-Output 'OK'
    Write-Error 'example error' -ErrorAction Continue
} 1> ps.good.txt 2> ps.bad.txt
```

**Đáp án:** `ps.good.txt` chứa đầu ra success; `ps.bad.txt` chứa error record được PowerShell định dạng. Nội dung file lỗi có thể nhiều hơn một chuỗi văn bản đơn giản. Các file có thể bị tạo/ghi đè.

### Bài H — Warning stream có phải error stream?

```powershell
& {
    Write-Output 'OK'
    Write-Warning 'attention'
} 2> ps.errors.txt
```

**Đáp án:** `Write-Warning` phát thông báo ở **luồng 3**, nên `2>` không phải cách chuyển riêng warning stream. Muốn xử lý cảnh báo, cần xem tham số hoặc redirection tương ứng với luồng 3.

### Bài I — CMD bỏ stderr

```bat
REM Cú pháp ví dụ:
some-command 2>NUL
```

**Đáp án:** CMD bỏ stderr của `some-command`, còn stdout theo đích ban đầu. `NUL` là null device của Windows, không phải `/dev/null`. Thay tên chương trình giữ chỗ trước khi thực hành.

### Bài J — Có stderr không có nghĩa exit status khác 0

```bash
bash -c 'printf "Progress\n" >&2; exit 0' 2> progress.log
printf 'status=%s\n' "$?"
```

**Đáp án:** `progress.log` có nội dung, nhưng mã thoát là `0`. Việc có thông báo stderr và trạng thái thành công **không mâu thuẫn**.

## 20. Câu hỏi tự kiểm tra

1. **File descriptor `1` và `2` thường là gì?** `1` là stdout, `2` là stderr.
2. **`> out.log` tác động luồng nào?** Stdout, tương đương `1> out.log` trong nhiều shell.
3. **`2> err.log` có đưa stdout vào file lỗi không?** Không. Nó chỉ chuyển stderr.
4. **`>>` khác `>` thế nào?** `>>` nối thêm, `>` thường ghi đè.
5. **Muốn tách hai luồng vào hai file, dùng gì trong Bash?** `command >out.log 2>err.log`.
6. **Vì sao `2>&1` không có nghĩa “chỉ lưu stderr”?** Nó sao chép đích stdout hiện tại sang stderr, nên thường gộp hai luồng.
7. **`command 2>&1 >out.log` có giống `command >out.log 2>&1` không?** Không; thứ tự thay đổi đích stderr.
8. **Trên Unix, bỏ stderr bằng gì?** `command 2>/dev/null`.
9. **Trên CMD, bỏ stderr bằng gì?** `command 2>NUL`.
10. **PowerShell `Write-Warning` mặc định thuộc luồng nào?** Warning stream, số `3`.
11. **PowerShell `Write-Error` thuộc luồng nào?** Error stream, số `2`.
12. **`Out-Null` trong PowerShell có tự bỏ mọi luồng không?** Không; nó thường xử lý dữ liệu success pipeline, không phải mọi thông báo.
13. **Trong Bash, pipe `|` truyền luồng nào từ producer?** Stdout theo mặc định.
14. **Vì sao job có file stderr trống vẫn có thể thất bại?** Lỗi có thể được phản ánh ở mã thoát mà không có thông báo stderr.
15. **Vì sao pipeline Bash có thể trả 0 dù producer trả 7?** Quy tắc mặc định lấy trạng thái lệnh cuối; có thể dùng `pipefail` khi thích hợp.
16. **`$LASTEXITCODE` của PowerShell thường dùng khi nào?** Để đọc mã thoát gần nhất của chương trình native.
17. **Khi redirection không mở được file đích, chương trình có chắc đã chạy không?** Không, lỗi có thể xảy ra ở bước shell thiết lập chuyển hướng.
18. **Một file stderr có nội dung chắc chắn nghĩa là job lỗi?** Không; ứng dụng có thể đưa cảnh báo/tiến độ vào stderr rồi thành công.

## 21. Checklist trước khi triển khai

- [ ] Đã xác định lệnh đang ghi **dữ liệu** vào stdout và **chẩn đoán** vào stderr đúng hợp đồng?
- [ ] Đã biết shell sẽ chạy script: Bash/POSIX, PowerShell hay CMD?
- [ ] Đã dùng đúng `1>`, `2>`, `1>>` và `2>>` cho kênh mong muốn?
- [ ] Đã quyết định file log **ghi đè** hay **nối thêm**?
- [ ] Nếu cần hai file riêng, đã tránh vô tình dùng `2>&1` để trộn chúng?
- [ ] Nếu gộp luồng, đã kiểm tra **thứ tự từ trái sang phải** của redirection?
- [ ] Trong pipeline, đã đảm bảo consumer chỉ nhận dữ liệu mong đợi?
- [ ] Đã kiểm tra mã thoát và quy tắc xử lý lỗi phù hợp với từng shell?
- [ ] Đã chọn đúng null device: `/dev/null` (Unix), `NUL` (CMD) hoặc `$null` (PowerShell)?
- [ ] Đã phân biệt PowerShell error stream (2) và warning/information stream (3, 6)?
- [ ] Đã xét encoding và định dạng khi chuyển đối tượng PowerShell hoặc stdout native vào file?
- [ ] Đã bảo vệ thư mục log, quyền truy cập và nội dung nhạy cảm?
- [ ] Đã thử với chương trình phát đồng thời stdout và stderr trong đúng CI runner/môi trường mục tiêu?

**Ghi nhớ:** Chuyển riêng stdout hoặc stderr là cách giữ **dữ liệu cho máy đọc** tách khỏi **thông báo chẩn đoán**. Trên Bash/POSIX và CMD, `>`/`1>` chuyển stdout, `2>` chuyển stderr, còn `>>`/`2>>` nối thêm. PowerShell cũng hỗ trợ số luồng 1 và 2 nhưng có thêm luồng warning, verbose, debug và information. Luôn phân biệt **chuyển kênh**, **gộp kênh** và **mã thoát**; ghi log có chủ đích sẽ giúp script dễ kiểm tra, dễ sửa lỗi và an toàn hơn khi tự động hóa.
