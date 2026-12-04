# Khác biệt cú pháp ghép lệnh theo shell hoặc phiên bản

## 1. Cùng một dòng lệnh, nhưng shell nào đang phân tích?

Xét lệnh:

```bash
prepare && build || recover
```

Trong Bash, đây là một chuỗi điều kiện: chỉ chạy `build` nếu `prepare` thành công; `recover` có thể chạy nếu **cả chuỗi bên trái** kết thúc thất bại. Trong PowerShell 7+, `&&` và `||` cũng là **pipeline chain operators** dùng để chạy bước tiếp theo dựa trên trạng thái thành công; nhưng **Windows PowerShell 5.1 không hỗ trợ cú pháp ấy**. Trong `cmd.exe`, cũng có ký hiệu `&&` và `||`, nhưng quy tắc phân tích chuỗi, mở rộng biến, mã thoát và nhóm lệnh khác với Bash.

Vì vậy, **không thể đánh giá một câu lệnh ghép chỉ bằng cách nhìn ký hiệu**. Cần biết chính xác chương trình đang phân tích nó: Bash, POSIX `sh`, Zsh, `cmd.exe`, Windows PowerShell 5.1 hay PowerShell 7+.

Bài thuộc chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong quá trình làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, tiến trình và script Bash/PowerShell, bạn cần chọn cú pháp hợp lệ với trình thông dịch đang chạy và kiểm tra trạng thái đúng cách.

Sau bài học, bạn có thể:

- Phân biệt **chạy tuần tự**, **chạy có điều kiện**, **pipeline**, **chạy nền** và **nhóm lệnh**.
- Đọc đúng ý nghĩa của `;`, `&&`, `||`, `|`, `&` và `|&` theo từng shell.
- Dự đoán những lệnh nào thực sự được chạy khi một bước trả mã thoát khác 0.
- Hiểu khác biệt giữa Bash/POSIX shell, `cmd.exe`, Windows PowerShell 5.1 và PowerShell 7+.
- Phân biệt status pipeline, `$?` của Bash/PowerShell, `$LASTEXITCODE` của PowerShell và `ERRORLEVEL` của `cmd.exe`.
- Chọn giải pháp tương thích thay vì dùng cú pháp ngắn nhưng không chạy được trên phiên bản đích.
- Tránh nhầm khi ghép shell command vào chuỗi có dữ liệu không tin cậy.

## 2. Bảng định hướng: ký hiệu trùng nhau chưa chắc đồng nghĩa

| Ký hiệu / ý định | Bash và POSIX `sh` | PowerShell 5.1 | PowerShell 7+ | `cmd.exe` |
|---|---|---|---|---|
| Hai lệnh tuần tự | `;` hoặc xuống dòng | `;` hoặc xuống dòng | `;` hoặc xuống dòng | `&` hoặc xuống dòng thích hợp |
| Bước sau nếu bước trước thành công | `&&` | `if ($?) { ... }` hoặc kiểm tra rõ | `&&` hoặc `if` | `&&` |
| Bước sau nếu bước trước thất bại | `\|\|` | `if (-not $?) { ... }` hoặc kiểm tra rõ | `\|\|` hoặc `if` | `\|\|` |
| Pipe đầu ra thành đầu vào | `\|` truyền byte giữa tiến trình | `\|` chủ yếu là object pipeline | `\|` chủ yếu là object pipeline | `\|` nối handle/byte stream của các chương trình |
| Ghép stderr vào pipeline | Bash có `\|&`; POSIX `sh` thường dùng `2>&1 \|` | `2>&1 \|` theo PowerShell streams | `2>&1 \|` theo PowerShell streams | `2>&1 \|` trong ngữ cảnh phù hợp |
| Chạy nền | `command &` | `Start-Job` hoặc cơ chế nền tương ứng | Có job/background operator theo phiên bản, `Start-Job` vẫn rõ ràng | `start` để mở tiến trình theo cách của cmd |
| Gọi tên lệnh lưu trong biến | Mở rộng tên có kiểm soát, tốt nhất argv dạng mảng | `& $command` | `& $command` | Quy tắc riêng, không phải PowerShell `&` |

Bảng chỉ là điểm bắt đầu. Ví dụ dấu `&` trong **Bash** có thể đặt lệnh chạy bất đồng bộ; trong **cmd.exe** nó thường phân cách hai lệnh; trong **PowerShell**, `&` đứng trước một biểu thức là **call operator**. Dùng nhầm sẽ tạo hành vi rất khác.

**Không coi bảng là cú pháp thay thế tự động.** Một lệnh “chạy tiếp khi thành công” còn phụ thuộc định nghĩa thế nào là thành công ở mỗi shell và chương trình đích.

## 3. Năm quan hệ khác nhau cần xác định trước khi ghép

1. **Tuần tự:** làm A, sau đó làm B, không dùng thành công của A làm điều kiện.
2. **AND có điều kiện:** chỉ làm B nếu A được xem là thành công.
3. **OR có điều kiện:** chỉ làm B nếu A được xem là thất bại.
4. **Pipeline:** dữ liệu đầu ra của A trở thành đầu vào của B; kèm quy tắc xác định status.
5. **Bất đồng bộ:** khởi chạy A mà không đợi A hoàn tất trước khi tiếp tục các bước khác.

```mermaid
flowchart TD
    A["Cần phối hợp hai tác vụ"] --> B{"Mục tiêu chính?"}
    B -->|"Thứ tự, không điều kiện"| C["Danh sách tuần tự"]
    B -->|"Chỉ khi thành công/thất bại"| D["Ghép điều kiện && / || hoặc if"]
    B -->|"Truyền dữ liệu"| E["Pipeline |"]
    B -->|"Không đợi hoàn thành"| F["Công việc nền / job"]
    C --> G["Kiểm tra shell và phiên bản"]
    D --> G
    E --> G
    F --> G
    G --> H["Kiểm tra mã thoát, stream và quoting"]
```

Một điểm quan trọng: **`|` không có nghĩa “chỉ chạy B nếu A thành công”**. Các bước trong pipeline thường được tạo và nối lại với nhau; lỗi ở A có thể chỉ được phát hiện qua cơ chế status, chứ không ngăn B được khởi chạy.

## 4. Bash: `;` và xuống dòng là thứ tự, không phải điều kiện

```bash
printf 'Buoc mot\n'; printf 'Buoc hai\n'
```

Hai lệnh chạy lần lượt. Lệnh thứ hai không được **điều kiện hóa** bằng trạng thái của lệnh thứ nhất.

```bash
false; printf 'Van tiep tuc\n'
```

`false` trả status 1, nhưng `printf` vẫn được chạy trong ngữ cảnh Bash thông thường. Đây là ví dụ minh họa cách phân cách lệnh, không có nghĩa trong mọi ngữ cảnh shell đều bảo đảm “không bao giờ dừng”: các tùy chọn như `errexit` hoặc lỗi cú pháp có thể ảnh hưởng luồng thực thi.

Viết thành hai dòng cũng biểu đạt ý định tuần tự:

```bash
printf 'A\n'
printf 'B\n'
```

**Mẹo đọc:** dấu `;` kết thúc một command/list element, còn `&&` và `||` mang điều kiện dựa trên status.

## 5. Bash: `&&` chỉ chạy vế phải khi vế trái thành công

```bash
true && printf 'Chay vi buoc truoc thanh cong\n'
false && printf 'Khong duoc in\n'
```

Với lệnh đơn giản, thành công thường là **mã thoát bằng 0**. `true` trả 0; `false` trả 1.

Một ví dụ gần thực tế nhưng không cần file:

```bash
validate_input() {
  [[ -n "${1-}" ]]
}

validate_input 'data' && printf 'Input hop le\n'
validate_input '' && printf 'Khong duoc in\n'

unset -f validate_input
```

`&&` là cách gọn để chạy bước tiếp theo dựa trên status. Nhưng nếu cần báo lỗi rõ ràng, kiểm tra nhiều nhánh hoặc dọn dẹp, câu lệnh `if ...; then ...; else ...; fi` thường dễ hiểu hơn.

### Vế trái có thể là cả một pipeline

```bash
printf 'apple\nbanana\n' | grep -F banana && printf 'Da thay banana\n'
```

`&&` kiểm tra trạng thái của **pipeline bên trái** theo quy tắc của shell, không đơn giản “chạy sau khi stdout có dữ liệu”. Trong Bash mặc định, trạng thái pipeline thường được xác định bởi lệnh cuối. Phần `pipefail` ở dưới giải thích hệ quả.

## 6. Bash: `||` chỉ chạy vế phải khi vế trái thất bại

```bash
false || printf 'Buoc truoc that bai\n'
true  || printf 'Khong duoc in\n'
```

`||` thường dùng để cung cấp fallback, ghi cảnh báo hoặc dừng script có thông báo riêng:

```bash
required=''
[[ -n "$required" ]] || {
  printf 'Thieu gia tri bat buoc\n' >&2
}
```

Ví dụ này không dùng `exit` vì đang mô tả hành vi trong phiên thực hành. Trong script production, cần quyết định rõ khi nào trả mã lỗi hoặc kết thúc để tránh tiếp tục với trạng thái không hợp lệ.

### Cẩn thận: “không có kết quả” không luôn là lỗi hệ thống

`grep` thường trả:

- `0`: có dòng khớp;
- `1`: không có dòng khớp;
- `2` hoặc giá trị khác: lỗi đọc, tham số hoặc tình huống khác tùy triển khai.

```bash
printf 'alpha\nbeta\n' | grep -F gamma || printf 'Khong tim thay (hoac co loi)\n'
```

`||` không biết lý do thất bại. Nếu phân biệt “không khớp” với lỗi I/O là quan trọng, phải chụp và xử lý **mã thoát cụ thể**, không quy mọi status khác 0 thành cùng một nhánh.

## 7. Bẫy phổ biến: `A && B || C` không phải if/else hoàn chỉnh

Một mẫu dễ gây nhầm:

```bash
true && false || printf 'C van chay\n'
```

`A` thành công nên `B` được chạy; `B` thất bại nên `C` tiếp tục chạy. Nghĩa là `C` không chỉ xuất hiện khi A thất bại.

| A | B có chạy? | B trả status | C có thể chạy? |
|---|---|---|---|
| Thành công | Có | Thành công | Không |
| Thành công | Có | Thất bại | Có |
| Thất bại | Không | — | Có |

Khi ý định là **“nếu A đúng thì chạy B, ngược lại chạy C”**, hãy viết:

```bash
if true; then
  printf 'Nhanh then\n'
else
  printf 'Nhanh else\n'
fi
```

Điều kiện trong Bash `if` dựa vào **status của một lệnh hoặc danh sách lệnh**, không trực tiếp dựa vào việc stdout có chữ “true”.

### Mở rộng: `&&` và `||` có thứ tự kết hợp riêng

Trong Bash/POSIX shell, AND-list và OR-list có cùng mức ưu tiên trong nhóm này và được đánh giá theo thứ tự kết hợp từ trái sang phải. Nhưng lệnh trong pipeline thường nhóm chặt hơn:

```bash
false || true && printf 'C van chay\n'
```

Không nên suy diễn kiểu ưu tiên toán tử Boolean của ngôn ngữ lập trình khác. Nếu logic gồm nhiều nhánh hoặc trạng thái không đơn giản, dùng `if` hoặc nhóm lệnh rõ ràng.

## 8. Bash: `|` là pipeline, không phải toán tử điều kiện

```bash
printf 'one\ntwo\nthree\n' | grep -F two | wc -l
```

`|` nối **stdout** của bước trước vào **stdin** bước sau. Trong Bash/Unix, kênh này truyền byte; công cụ có thể hiểu chúng là text hoặc dữ liệu nhị phân.

Hai tình huống khác nhau:

```bash
false && printf 'NOT RUN\n'
false | cat
```

- Với `&&`, `printf` không chạy vì `false` trả status khác 0.
- Với `|`, `cat` vẫn tham gia pipeline nhưng không nhận byte stdout nào từ `false`.

**Pipeline không tự động là cơ chế “chạy tiếp khi A thành công”.** Shell có thể tạo các tiến trình trong pipeline gần như đồng thời. Trạng thái của toàn bộ pipeline không đồng nghĩa mỗi lệnh con đều thành công.

### Stderr không đi vào pipe mặc định

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) | grep -F DATA
```

`grep` chỉ đọc `DATA` từ stdout bên trái. `WARNING` đi theo stderr riêng, thường là terminal. Nếu muốn có chủ đích gộp:

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) 2>&1 | grep -F WARNING
```

Gộp stderr vào stdout có thể làm vỡ JSON/CSV mà consumer mong đợi. Đừng gộp hai luồng chỉ để “thấy đủ log” nếu bước tiếp theo đang parse dữ liệu chuẩn.

## 9. Bash, POSIX `sh` và ký hiệu `|&`

Bash có dạng:

```bash
(
  printf 'OUT\n'
  printf 'ERR\n' >&2
) |& grep -F ERR
```

`|&` là cách ngắn để đưa cả stdout lẫn stderr của lệnh bên trái vào pipe. Trong Bash, redirect ngầm định stderr của `|&` được áp dụng sau những redirect khác của lệnh bên trái; do đó không nên dùng nó tùy tiện khi còn có `>file` trên cùng lệnh.

Với script nhằm tương thích POSIX `sh`, dùng cách biểu đạt tường minh:

```sh
(
  printf 'OUT\n'
  printf 'ERR\n' >&2
) 2>&1 | grep -F ERR
```

Cú pháp `|&` **không phải yêu cầu của POSIX `sh`**. Một shell có thể hỗ trợ nó như phần mở rộng, nhưng không vì chạy được trên Bash mà kết luận chạy được với `/bin/sh` trên mọi hệ.

**Kiểm tra shebang:** `#!/usr/bin/env bash` yêu cầu Bash; `#!/bin/sh` yêu cầu shell theo `sh` của hệ thống. Trên nhiều Linux, `sh` có thể liên kết đến `dash` hoặc shell khác với Bash.

## 10. Bash: `&` là chạy bất đồng bộ, không phải dấu nối tuần tự

```bash
sleep 1 &
job_pid=$!
printf 'Da khoi chay job co PID: %s\n' "$job_pid"
wait "$job_pid"
job_status=$?
printf 'Job ket thuc: %s\n' "$job_status"
```

Trong Bash, dấu `&` đặt sau một lệnh hoặc pipeline có thể khởi chạy nó **bất đồng bộ**. Shell cha không đợi công việc kết thúc ngay lúc gặp `&`. `$!` thường cung cấp PID của job bất đồng bộ gần nhất; `wait` đợi job được chỉ định và cho phép lấy status.

**Không nhầm `&` với `&&`:**

| Bash | Ý nghĩa |
|---|---|
| `A &` | Chạy A bất đồng bộ |
| `A; B` | Chạy A rồi B theo thứ tự thông thường |
| `A && B` | Chạy B nếu A thành công |
| `A \| B` | Nối dữ liệu stdout của A với stdin của B |

Chạy nền không tự tạo cơ chế đồng bộ hóa file, không bảo đảm job hoàn tất trước bước ghi phụ thuộc. Khi dữ liệu của B phụ thuộc kết quả A, hãy dùng `wait` hoặc workflow điều phối có kiểm tra status.

## 11. Bash: nhóm lệnh bằng `{ ...; }` hay subshell `(...)`

Ghép nhiều lệnh thành một nhóm có thể ảnh hưởng cả **phạm vi biến** lẫn cách redirect:

```bash
value='outer'

{
  value='group'
  printf 'Trong group: %s\n' "$value"
}

printf 'Sau group: %s\n' "$value"
```

Với nhóm `{ ...; }` thông thường trong Bash, lệnh chạy trong shell hiện tại, nên `value` có thể đổi thành `group`.

Trong subshell:

```bash
value='outer'

(
  value='subshell'
  printf 'Trong subshell: %s\n' "$value"
)

printf 'Sau subshell: %s\n' "$value"
```

Bên ngoài thường vẫn là `outer`. Subshell cung cấp phạm vi riêng cho biến và trạng thái shell.

### Nhóm lệnh kết hợp với điều kiện

```bash
if true; then
  {
    printf 'Buoc A\n'
    printf 'Buoc B\n'
  }
else
  printf 'Buoc loi\n'
fi
```

Với một khối gồm nhiều thao tác quan trọng, hãy kiểm tra status của bước cần thiết thay vì mặc định **status của dòng cuối nhóm** phản ánh mọi lỗi trước đó.

## 12. Thứ tự kết hợp Bash: pipeline trước, chuỗi điều kiện sau

Xét:

```bash
printf 'alpha\nbeta\n' | grep -F beta && printf 'Found\n'
```

Đọc là: **pipeline lọc dữ liệu** có status thành công, rồi chạy `printf`.

Một sơ đồ ý tưởng:

```mermaid
flowchart LR
    A["producer"] -->|"stdout bytes"| B["grep"]
    B -->|"status của pipeline"| C{"thành công?"}
    C -->|"Có"| D["printf Found"]
    C -->|"Không"| E["Bỏ qua"]
```

Bash không sử dụng cùng quy tắc ưu tiên với toán tử điều kiện ở JavaScript/Python. Một số phép ghép lồng nhau có thể khó theo dõi ngay cả khi hợp lệ. Với logic nhiều nhánh, nên dùng:

```bash
if printf 'alpha\nbeta\n' | grep -F beta > /dev/null; then
  printf 'Da tim thay\n'
else
  printf 'Khong tim thay hoac loi\n'
fi
```

Nhưng vẫn cần phân biệt mã `grep` không khớp với lỗi công cụ, nếu đó là yêu cầu nghiệp vụ.

## 13. Pipeline status Bash: mặc định so với `pipefail`

Trong Bash mặc định, status của pipeline thường theo **lệnh cuối cùng**:

```bash
false | true
status=$?
printf 'Status mac dinh: %s\n' "$status"
```

`false` thất bại nhưng `true` thành công, nên status toàn pipeline thường là `0`.

Muốn xem từng phần:

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'status false=%s; true=%s\n' "${parts[0]}" "${parts[1]}"
```

`PIPESTATUS` là mảng riêng của Bash và cần **chụp ngay sau pipeline**. Bất kỳ lệnh tiếp theo, kể cả một phép gán, có thể cập nhật trạng thái đó.

Bash cung cấp `pipefail`:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Status voi pipefail: %s\n' "$status"
)
```

Khi bật `pipefail`, pipeline trả status của **lệnh thất bại ngoài cùng bên phải** nếu có, còn nếu mọi lệnh thành công thì trả 0. Đặt trong subshell để không thay đổi option của shell cha.

**Không sao chép `set -o pipefail` vào POSIX `sh` với giả định luôn có.** Một số `sh` hỗ trợ, một số không; nó không thuộc những tính năng portable mà có thể tùy ý yêu cầu ở mọi shell.

## 14. `set -e` / `errexit` không tự biến script thành transaction

Một script Bash có thể bật:

```bash
set -e
```

Tùy chọn này khiến shell thoát khi một số lệnh thất bại, **nhưng có nhiều ngoại lệ theo ngữ cảnh**: lệnh nằm trong điều kiện `if`, danh sách `&&`/`||`, pipeline, phép phủ định `!` hoặc hàm được gọi từ những ngữ cảnh ấy có thể được xử lý khác.

Do đó, không nên dựa vào `set -e` để bảo đảm mọi lỗi đều được bắt đúng như một cơ chế ngoại lệ chung. Với bước không được phép lỗi, dùng kiểm tra tường minh:

```bash
important_step() {
  return 7
}

if important_step; then
  printf 'Buoc thanh cong\n'
else
  step_status=$?
  printf 'Buoc that bai voi ma %s\n' "$step_status" >&2
fi

unset -f important_step
```

Khi ghép `&&`/`||`, cần hiểu rằng status là **mã từ lệnh**. Một lệnh có thể coi tình huống “không tìm thấy” là status khác 0 nhưng đó vẫn là kết quả dự kiến của ứng dụng.

## 15. Windows PowerShell 5.1: dấu `;` có, nhưng `&&`/`||` không có

Trong **Windows PowerShell 5.1**, viết:

```powershell
Write-Output 'A'; Write-Output 'B'
```

là hợp lệ: dấu `;` phân cách hai statement. Nhưng:

```powershell
# KHÔNG CHẠY được trong Windows PowerShell 5.1:
# Write-Output 'A' && Write-Output 'B'
```

`&&` và `||` theo kiểu pipeline chain operators **chỉ có từ PowerShell 7**. Trong Windows PowerShell 5.1, những token đó có thể gây lỗi parser.

### Tương thích 5.1: dùng `if` với status của lệnh

```powershell
Test-Path -LiteralPath '.'
$ok = $?

if ($ok) {
    Write-Output 'Buoc truoc thanh cong.'
}
else {
    Write-Output 'Buoc truoc that bai.'
}
```

Đây là ví dụ đơn giản về việc **lưu `$?` ngay sau lệnh cần kiểm tra**. Trong công việc thực tế, `Test-Path` còn có giá trị Boolean đầu ra; cần phân biệt:

- **Kết quả trả về:** ví dụ `$false` cho biết đường dẫn không tồn tại.
- **Lệnh có phát sinh lỗi thực thi hay không:** được phản ánh qua `$?` theo ngữ cảnh PowerShell.

`Test-Path` trả `$false` cho một đường dẫn không tồn tại nhưng có thể **thực thi thành công**. Vì thế `if ($?)` không phải một cách kiểm tra thay thế cho giá trị Boolean của `Test-Path`.

Ví dụ minh họa rõ hơn:

```powershell
$exists = Test-Path -LiteralPath './not-created-by-this-lesson.txt'

if ($exists) {
    Write-Output 'Co file'
}
else {
    Write-Output 'Khong co file'
}
```

Kiểm tra **dữ liệu mà cmdlet trả về**, không ép mọi kết quả Boolean thành status lỗi.

## 16. Windows PowerShell 5.1: muốn chạy bước tiếp theo khi có lỗi

Đối với cmdlet, hãy chọn hành vi lỗi rõ ràng:

```powershell
try {
    Get-Item -LiteralPath './missing-file-for-lesson-011.txt' -ErrorAction Stop |
        Out-Null

    Write-Output 'Chi chay neu Get-Item thanh cong.'
}
catch {
    Write-Output "Khong the lay file: $($_.Exception.Message)"
}
```

Vì `-ErrorAction Stop` biến nhiều **non-terminating error** của cmdlet thành **terminating error**, `catch` có thể xử lý. Lưu ý lỗi parse/cú pháp hoặc các lỗi không được triển khai theo hợp đồng cmdlet có thể cần xử lý khác; không xem mọi lỗi PowerShell giống nhau.

Đối với một cmdlet có non-terminating error khi không dùng `-ErrorAction Stop`, pipeline có thể tiếp tục chạy các bước sau. Do đó, để triển khai kiểu “chạy B chỉ khi A thành công”, **mã ngắn nhất không phải lúc nào là mã dễ bảo đảm nhất**: dùng `try/catch`, `-ErrorAction Stop` và kiểm tra đầu ra khi cần.

## 17. PowerShell 7+: pipeline chain operators `&&` và `||`

PowerShell 7 trở lên cho phép:

```powershell
Write-Output 'A' && Write-Output 'B'
```

`&&` chạy pipeline bên phải khi pipeline bên trái được xem là thành công theo trạng thái thực thi của PowerShell. Tương tự:

```powershell
& { Write-Error 'Co loi' -ErrorAction Continue } ||
    Write-Output 'Chay khi pipeline ben trai bao that bai.'
```

Đây là **pipeline chain operators**. Chúng **không** kiểm tra “stdout của lệnh trước có rỗng hay không” hoặc Boolean mà lệnh trả ra.

Ví dụ về giá trị đầu ra Boolean:

```powershell
# Test-Path tra ve False neu duong dan khong ton tai,
# nhung lenh Test-Path van co the thuc thi thanh cong:
Test-Path -LiteralPath './missing-file-for-lesson-011.txt' &&
    Write-Output 'Lenh Test-Path da chay thanh cong.'
```

Nếu bạn muốn chỉ thực hiện khi file tồn tại, dùng chính giá trị trả về trong `if`:

```powershell
if (Test-Path -LiteralPath './missing-file-for-lesson-011.txt') {
    Write-Output 'File ton tai.'
}
else {
    Write-Output 'File khong ton tai.'
}
```

### Không dùng `&&` như thể nó là `-and`

Trong PowerShell:

- `&&`, `||` là **pipeline chain operators** (PowerShell 7+).
- `-and`, `-or` là **toán tử logic trong biểu thức**; thường làm việc với giá trị Boolean.
- `;` phân cách statement, không tạo điều kiện.

Ví dụ hợp lệ trong Windows PowerShell 5.1 và PowerShell 7+:

```powershell
$hasInput = $true
$enabled = $false

if ($hasInput -and (-not $enabled)) {
    Write-Output 'Dieu kien Boolean dung.'
}
```

Đừng biến một lời gọi native có tác dụng phụ thành toán hạng `-and` chỉ vì trông gần `&&`. Chọn cú pháp diễn đạt chính xác ý định **kiểm tra giá trị** hay **kiểm tra thành công của lệnh**.

## 18. PowerShell 7+: bẫy giống Bash ở chuỗi `A && B || C`

Mẫu:

```powershell
Write-Output 'A' && Write-Output 'B' || Write-Output 'C'
```

được đánh giá dựa trên trạng thái của các pipeline, không phải kiểu “if A thì B, ngược lại C” bảo đảm trong mọi trường hợp.

Nếu `A` thành công mà `B` thất bại, `C` có thể được chạy. Khi cần một nhánh `else` đúng nghĩa, ưu tiên:

```powershell
$canRun = $true

if ($canRun) {
    Write-Output 'Nhanh then'
}
else {
    Write-Output 'Nhanh else'
}
```

Lệnh `Write-Output` ở ví dụ đầu hầu như đều thành công, nên nó chỉ chứng minh cú pháp hợp lệ. Khi muốn kiểm tra failure, dùng một hàm/test có kết quả xác định, thay vì tạo thao tác phá hủy file thật.

### Vì sao không dùng một ví dụ lỗi không kiểm soát?

Trong PowerShell, cmdlet có *non-terminating errors*, lỗi kết thúc, các stream logic và chương trình native trả mã khác 0. Những tình huống này **không phải lúc nào cũng tương đương**. Dùng các test nhỏ có kiểm soát và quan sát `$?`/`$LASTEXITCODE` giúp tránh kết luận sai về “đã thất bại”.

## 19. PowerShell: native executable và `$LASTEXITCODE`

Khi PowerShell gọi chương trình native, mã thoát của nó thường được ghi vào `$LASTEXITCODE`. Đây là một giá trị số riêng với `$?`, vốn phản ánh thành công của lệnh/pipeline vừa chạy theo PowerShell.

Trên máy có Python:

```powershell
python -c 'import sys; sys.exit(7)'
$nativeCode = $LASTEXITCODE
Write-Output "Native exit code: $nativeCode"
```

Kết quả dự kiến là `7`. Không nên đọc `$LASTEXITCODE` **sau nhiều cmdlet khác** rồi mặc định nó thể hiện trạng thái của cmdlet mới nhất: nó có thể giữ mã từ một lần gọi native trước đó.

### Kiểm tra lệnh native theo cách tương thích cả PowerShell 5.1

```powershell
# Ví dụ chỉ khi Python thực sự đã cài:
python -c 'import sys; sys.exit(7)'
$nativeCode = $LASTEXITCODE

if ($nativeCode -eq 0) {
    Write-Output 'Native command thanh cong.'
}
else {
    Write-Output "Native command that bai: $nativeCode"
}
```

Kiểm tra mã số tường minh là cách dễ lý giải khi phải hỗ trợ Windows PowerShell 5.1, không có `&&`/`||`. Một số bản PowerShell mới còn có thiết lập điều khiển cách xử lý lỗi native; với hệ thống cần độ chắc chắn, kiểm tra đúng phiên bản và hợp đồng của executable.

### Một ví dụ không cần Python trên Windows

Trong PowerShell chạy trên Windows, có thể dùng một chương trình native như `cmd.exe` để tạo exit code có chủ đích; nhưng đừng nhầm lời gọi đó với cú pháp PowerShell. Phần nội dung đưa cho `cmd.exe /c` được **parser của cmd.exe** diễn giải.

## 20. PowerShell: `;`, `|` và `&` là ba cơ chế khác nhau

Trong PowerShell:

```powershell
Write-Output 'A'; Write-Output 'B'
```

`;` phân cách statement.

```powershell
1, 2, 3 | ForEach-Object { $_ * 10 }
```

`|` chuyển **object** giữa các cmdlet. Không nhầm với Bash/Unix pipe chuyển byte giữa tiến trình.

```powershell
$commandName = 'Get-Date'
& $commandName
```

`&` đặt trước biểu thức là **call operator**, dùng để thực thi lệnh được chỉ định. Nó **không** phải dấu phân cách lệnh giống `&` trong `cmd.exe`.

Với PowerShell mới có cơ chế chạy pipeline nền và với các job cmdlet, phải xem phiên bản và mô hình quản lý công việc. Nếu cần mẫu hoạt động rõ ràng trong Windows PowerShell 5.1, có thể dùng `Start-Job` cho tác vụ được hỗ trợ và `Wait-Job`/`Receive-Job` để thu kết quả; job thường có phạm vi và serialization riêng, không giống Bash job về mọi mặt.

## 21. PowerShell: script block và phạm vi lệnh ghép

PowerShell dùng `{ ... }` để định nghĩa **script block**, không thể coi dấu ngoặc nhọn trong PowerShell là cùng cú pháp với nhóm `{ ...; }` của Bash.

```powershell
& {
    Write-Output 'Trong script block'
    Write-Output 'Buoc thu hai'
}
```

Dấu `&` ở trước script block ở đây **gọi** script block. Trong khi đó, Bash có thể thực thi nhóm:

```bash
{
  printf 'Trong nhom\n'
  printf 'Buoc thu hai\n'
}
```

PowerShell còn có dot-sourcing `. { ... }` với ý nghĩa khác về scope; Bash dot command `. ./file.sh` lại là cách source file shell. Các ký hiệu có vẻ tương tự không bảo đảm mọi side effect về biến/hàm đều giống nhau.

Khi logic ghép phức tạp, ưu tiên khai báo hàm rõ đầu vào/đầu ra và dùng `try/catch` hoặc `if`, thay vì dựa vào chuỗi statement khó theo dõi.

## 22. `cmd.exe`: `&`, `&&`, `||` và `|`

Trong Windows **Command Prompt (cmd.exe)**:

```bat
echo A & echo B
```

Dấu `&` phân cách các lệnh — không phải chạy nền kiểu Bash.

```bat
echo A && echo B
```

`&&` chạy lệnh sau nếu lệnh trước được xem là thành công theo cơ chế của `cmd.exe` (thường dựa vào exit code).

```bat
cmd /c exit /b 7 || echo Buoc truoc that bai
```

`||` chạy nhánh sau khi status bên trái báo lỗi; ví dụ minh họa dùng `cmd` con, không thay đổi tệp. Dùng trong ngữ cảnh `cmd.exe`; cách quote khác khi bọc lệnh này bên trong PowerShell hoặc một chương trình khác.

Và:

```bat
echo alpha | findstr alpha
```

`|` nối stdout bên trái với stdin bên phải theo mô hình luồng của các chương trình console.

### Vì sao khác Bash?

Trong `cmd.exe`, dùng `^` để escape nhiều ký tự metacharacter, có cơ chế biến dạng `%VAR%` và `!VAR!` khi bật delayed expansion, cùng luật xử lý dấu ngoặc `(...)` và pipe khác Bash.

Không chép cú pháp:

```bash
command &
```

từ Bash sang `cmd.exe` rồi giả định đây là một công việc nền. Ở `cmd.exe`, `&` là dấu phân cách nên còn cần một lệnh ở bên phải nếu muốn nối lệnh; cơ chế launch/bất đồng bộ dùng `start` hoặc API phù hợp.

## 23. `cmd.exe`: mở rộng biến và nhóm lệnh có thể gây kết quả bất ngờ

Trong batch của `cmd.exe`, các biến `%VAR%` có thể được mở rộng **khi parser xử lý cả một khối lệnh**, trước lúc từng câu lệnh trong khối thay đổi giá trị. Vì vậy:

```bat
@echo off
set "N=old"
(
  set "N=new"
  echo %N%
)
```

`echo %N%` có thể vẫn in `old` vì `%N%` được mở rộng khi cả khối được parse. Đây không phải hành vi của biến Bash `$N` hoặc biến PowerShell `$N`.

Nếu cần quan sát giá trị thay đổi **trong cùng khối batch**, `cmd.exe` có **delayed expansion**:

```bat
@echo off
setlocal EnableDelayedExpansion
set "N=old"
(
  set "N=new"
  echo !N!
)
endlocal
```

Ví dụ thường in `new`. **Cảnh báo:** khi dữ liệu có ký tự `!`, delayed expansion có thể ảnh hưởng nội dung. Không bật nó mù quáng trong script xử lý văn bản tùy ý; chọn kỹ cách parse/escape theo nhu cầu.

Điều này cho thấy ngay cả khi `&&` và `||` trông giống Bash, môi trường thực thi và mở rộng biến có thể làm kết quả khác đáng kể.

## 24. Bảng so sánh chính xác hơn về hành vi

| Mục tiêu | Bash / POSIX shell | Windows PowerShell 5.1 | PowerShell 7+ | `cmd.exe` |
|---|---|---|---|---|
| Chạy A rồi B | `A; B` | `A; B` | `A; B` | `A & B` |
| Chỉ chạy B nếu A thành công | `A && B` | `A; $ok=$?; if ($ok) { B }` | `A && B` | `A && B` |
| Chạy B nếu A thất bại | `A \|\| B` | `A; $ok=$?; if (-not $ok) { B }` | `A \|\| B` | `A \|\| B` |
| A gửi output vào B | `A \| B` (byte) | `A \| B` (object/cầu nối native) | `A \| B` (object/cầu nối native) | `A \| B` (console streams) |
| Ghép stderr vào pipeline | `A 2>&1 \| B` | `A 2>&1 \| B` (Error stream) | `A 2>&1 \| B` (Error stream) | `A 2>&1 \| B` |
| Lấy mã thoát native | `$?` ngay sau lệnh | `$LASTEXITCODE` | `$LASTEXITCODE` | `%ERRORLEVEL%` / `if errorlevel` |
| Background thông dụng | `A &` rồi `wait` | `Start-Job` | `Start-Job` và cơ chế job khác | `start` với cú pháp phù hợp |
| Kiểm tra Boolean kết quả | `if command; then ...` khi command trả status | `if (expression) { ... }` | `if (expression) { ... }` | `if` theo cú pháp cmd |

**Caveat về thứ tự và status:** bảng không bao trùm đầy đủ mức ưu tiên, cơ chế stream, exception hay nested parser của mọi lệnh. Với pipeline, kết quả chung có thể che lỗi các bước trước. Với PowerShell, `$?` là trạng thái lệnh; giá trị đầu ra Boolean `$false` không đồng nghĩa lệnh đã thất bại.

## 25. Hãy nhớ sự khác nhau giữa “kết quả là false” và “lệnh lỗi”

Cùng ý tưởng “đường dẫn không tồn tại” có hai cách biểu đạt:

Trong Bash:

```bash
if [[ -e './file-khong-ton-tai-011.txt' ]]; then
  printf 'Co file\n'
else
  printf 'Khong co file\n'
fi
```

`[[ ... ]]` trả status thành công/thất bại theo điều kiện nên có thể dùng trực tiếp trong `if` hoặc `&&`/`||`.

Trong PowerShell:

```powershell
$result = Test-Path -LiteralPath './file-khong-ton-tai-011.txt'

if ($result) {
    Write-Output 'Co file'
}
else {
    Write-Output 'Khong co file'
}
```

`Test-Path` trả về một giá trị Boolean; `$false` ở đây là **dữ liệu đầu ra hợp lệ của lệnh** chứ không nhất thiết là lỗi thi hành. Nếu viết `Test-Path ... && Write-Output ...` trong PowerShell 7+, vế sau kiểm tra thành công của cmdlet, **không kiểm tra giá trị `$false`** mà cmdlet in ra.

Khi chuyển script, hãy hỏi: **đang quan tâm Boolean kết quả hay status thực thi?** Hai câu trả lời dẫn đến hai cấu trúc điều kiện khác nhau.

## 26. Quy tắc chuyển đổi khi chạy lệnh từ shell khác

Một script trong hệ CI có thể được chạy dưới PowerShell dù tác giả viết cú pháp Bash, hoặc được chạy qua `sh` thay vì Bash:

- `Bash`: `./script.sh` hoặc `bash ./script.sh` theo hợp đồng dự án.
- `POSIX sh`: `sh ./script.sh` chỉ khi script thực sự dùng cú pháp portable.
- `PowerShell`: `pwsh -File ./script.ps1` trên máy có PowerShell 7+, hoặc `powershell.exe -File ...` cho Windows PowerShell.
- `cmd.exe`: `cmd.exe /c some-command`; quy tắc quote/escape do cmd áp dụng sau một lớp parse khác.

### Không trộn cú pháp trong cùng một file

```text
Bash:        step1 && step2
PowerShell:  step1 && step2      (chỉ từ PowerShell 7+)
cmd.exe:     step1 && step2
```

Cùng biểu thức bề ngoài **không phải bằng chứng** các lệnh con, biến, quoting hoặc mã thoát giống nhau.

Nếu cần gọi shell khác từ shell hiện tại, sử dụng **tên trình thông dịch rõ ràng và script file đã kiểm soát**, thay vì ghép một chuỗi lệnh động phức tạp vào `-c`, `-Command` hoặc `/c` khi có input chưa tin cậy.

Một ví dụ Bash yêu cầu đúng Bash ở shell con:

```bash
bash -c 'printf "Dang chay trong Bash con\n"'
```

Ví dụ an toàn vì đoạn lệnh là literal, không chứa dữ liệu người dùng. Trong workflow thật, nên truyền dữ liệu vào script qua argv hoặc stdin thay vì nội suy nó thành mã shell.

## 27. Tương thích phiên bản: checklist trước khi dùng toán tử mới

Kiểm tra Bash:

```bash
printf 'Bash: %s\n' "$BASH_VERSION"
```

`$BASH_VERSION` chỉ có ý nghĩa trong Bash; nếu đang chạy `sh`, biến ấy có thể không tồn tại.

Kiểm tra PowerShell:

```powershell
$PSVersionTable.PSVersion.ToString()
```

Để quyết định có dùng `&&`/`||` dạng PowerShell chain operators không, cần phiên bản **PowerShell 7 trở lên**, chứ không chỉ hệ điều hành Windows 10/11 hay một bản PowerShell được cài ở nơi nào đó trên máy.

### Chú ý terminal không quyết định shell

Windows Terminal, VS Code terminal hoặc terminal SSH là **giao diện/host**. Chúng có thể chạy cmd, Windows PowerShell, PowerShell 7, Bash/WSL hoặc shell khác.

Một tab hiển thị “Terminal” không đủ để suy ra syntax. Kiểm tra executable shell và phiên bản đang thực thi; với script, xem shebang hoặc cấu hình runner.

## 28. Ghép lệnh và option injection là hai vấn đề khác nhau

Giả sử một người dùng cung cấp tên file:

```text
--help
```

Dù bạn truyền đúng một đối số cho một executable, chương trình đích vẫn có thể hiểu `--help` là option. Đây là **option injection**, khác với shell injection khi ký tự `;` hoặc `&&` trong dữ liệu bị parse thành cú pháp shell.

Ví dụ Bash an toàn hơn khi công cụ hỗ trợ `--`:

```bash
filename='--help'
printf 'Ten file nguoi dung cung cap: %s\n' "$filename"

# Một công cụ có hỗ trợ kết thúc option có thể nhận:
# tool -- "$filename"
```

Trong PowerShell, tham số cmdlet có quy tắc binding riêng, có thể dùng `-LiteralPath` khi thao tác đường dẫn có ký tự wildcard, và chương trình native vẫn có parser option riêng.

**Không dùng `eval`, `Invoke-Expression` hoặc `cmd.exe /c` với chuỗi ghép từ dữ liệu người dùng** để “đơn giản hóa” việc ghép lệnh. Việc ấy biến dữ liệu thành mã và khiến nhiều lớp quoting/parser trở nên khó kiểm soát.

## 29. Bài thực hành A: Bash kiểm tra từng toán tử bằng status xác định

Chỉ dùng builtins và không thay đổi file:

```bash
printf '%s\n' '--- ; (tuần tự) ---'
false; printf 'B van chay\n'

printf '%s\n' '--- && (neu thanh cong) ---'
true && printf 'B duoc chay\n'
false && printf 'Khong duoc in\n'

printf '%s\n' '--- || (neu that bai) ---'
false || printf 'Fallback duoc chay\n'
true || printf 'Khong duoc in\n'

printf '%s\n' '--- A && B || C ---'
true && false || printf 'C chay vi B that bai\n'
```

**Quan sát:** `;` không phụ thuộc kết quả lệnh trước; `&&` và `||` có điều kiện; chuỗi `A && B || C` không thể thay thế mọi trường hợp `if/else`.

### Thử pipeline status

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'false=%s true=%s\n' "${parts[0]}" "${parts[1]}"

(
  set -o pipefail
  false | true
  code=$?
  printf 'pipefail=%s\n' "$code"
)
```

Lưu ý `$?` phải được chụp ngay sau lệnh cần quan sát. `pipefail` được bật trong subshell để không ảnh hưởng phiên hiện tại.

## 30. Bài thực hành B: PowerShell 5.1 và 7+ cùng chạy được

Đoạn sau sử dụng `if` và kết quả Boolean nên chạy được trên Windows PowerShell 5.1 và PowerShell 7+:

```powershell
$items = @('a', 'b')

if ($items.Count -gt 0) {
    Write-Output 'Danh sach khong rong.'
}
else {
    Write-Output 'Danh sach rong.'
}

Get-Date -Format 'yyyy-MM-dd'
$ok = $?

if ($ok) {
    Write-Output 'Cmdlet Get-Date da thuc thi thanh cong.'
}
```

Không cần tạo file; dữ liệu đầu vào được dựng trong bộ nhớ. `Get-Date` thành công là ví dụ dễ kiểm tra về status, không dùng kết quả ngày tháng để quyết định nhánh.

### Chỉ chạy phần sau trên PowerShell 7+

```powershell
Write-Output 'A' && Write-Output 'B'

Write-Output 'A'; Write-Output 'C'
```

Nếu đang ở Windows PowerShell 5.1, dòng đầu **không phải cú pháp hợp lệ**; hãy dùng `if` thay vì thử “bao” nó trong một nhánh không được chạy, vì lỗi cú pháp có thể được phát hiện ngay lúc parse script.

## 31. Bài thực hành C: phân biệt pipe byte và object pipeline

Trong Bash:

```bash
printf '1\n2\n3\n' | grep -F 2 | wc -l
```

`printf` tạo bytes văn bản, `grep` lọc dòng, `wc` đếm LF. Không có object kiểu `System.Int32` đi qua pipe giữa các chương trình.

Trong PowerShell:

```powershell
1, 2, 3 |
    Where-Object { $_ -gt 1 } |
    ForEach-Object { $_ * 10 }
```

Pipeline của PowerShell truyền giá trị dạng đối tượng, không cần tách text. Những ký hiệu `|` nhìn giống nhau nhưng **hợp đồng dữ liệu** khác.

Nếu PowerShell đang gọi chương trình native, stdout thường được giải mã thành các chuỗi; lúc đó bạn đang đi qua **ranh giới native → PowerShell object**. Không nên giả định mọi dữ liệu nhị phân sẽ còn nguyên sau bước giải mã.

## 32. Bảng xử lý lỗi ghép lệnh thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| `&&` báo lỗi parser trong PowerShell | Đang ở Windows PowerShell 5.1 | Dùng `if` hoặc thực thi bằng PowerShell 7+ |
| `A && B \|\| C` chạy cả B rồi C | B thất bại sau khi A thành công | Dùng cấu trúc `if/else` rõ ràng |
| `A; B` vẫn chạy B sau A lỗi | `;` không điều kiện hóa B | Dùng `&&`/`if` hoặc kiểm tra status |
| Bash `command &` làm bước sau chạy quá sớm | Công việc bất đồng bộ chưa hoàn tất | `wait` hoặc cơ chế đồng bộ phù hợp |
| Dùng `&` trong PowerShell không như Bash | `&` là call operator | Dùng `& $command` khi gọi lệnh; dùng job có quản lý nếu cần nền |
| PowerShell `Test-Path ... && ...` chạy dù file không tồn tại | Cmdlet trả `False` nhưng thực thi thành công | `if (Test-Path ...)` |
| Bash pipeline trả 0 dù lệnh đầu lỗi | Status pipeline mặc định theo lệnh cuối | `PIPESTATUS`/`pipefail` |
| Lệnh sau pipe nhận log lỗi lẫn dữ liệu | Có `2>&1` hoặc merge streams | Tách diagnostics khỏi dữ liệu chính |
| Script viết Bash nhưng chạy `sh` bị lỗi | Dùng `\|&`, array, process substitution không portable | Chọn Bash qua shebang hoặc viết POSIX shell |
| Batch trong ngoặc in giá trị biến cũ | `cmd.exe` mở rộng `%VAR%` theo khối | Hiểu delayed expansion và quote data |
| PowerShell native exit code bị đọc sai | Kiểm tra `$LASTEXITCODE` quá muộn hoặc trên cmdlet | Chụp ngay sau native call |
| Pipeline chứa `sort` làm tiêu tốn nhiều bộ nhớ | Bước phải thu nhiều dữ liệu | Chọn streaming/giới hạn input |
| Lệnh hoạt động khi gõ tay nhưng lỗi trong CI | Shell, version, cwd, PATH, encoding khác | Ghi nhận cấu hình runner và shell thực tế |
| Dữ liệu người dùng làm xuất hiện dấu `;`/`&&` thành lệnh | Ghép chuỗi rồi eval/parse lại | Giữ dữ liệu trong argv/stream, không đánh giá lại thành mã |

Quy trình chẩn đoán: **shell nào parse → phiên bản nào → toán tử ghép có ý nghĩa gì → status nào được dùng → stdout/stderr đi đâu → có lớp parser thứ hai không**. Khi thay đổi cú pháp, kiểm tra từng điểm thay vì thử hoán đổi dấu cho đến khi chạy được.

## 33. Quy tắc chọn cú pháp trong script cần vận hành lâu dài

1. **Ghi rõ interpreter**: Bash, POSIX `sh`, Windows PowerShell 5.1 hay PowerShell 7+.
2. **Chọn biểu thức theo ý định:** tuần tự (`;`), điều kiện (`&&`/`||` hoặc `if`), truyền dữ liệu (`|`), chạy nền (job/`&` theo shell).
3. **Đừng dùng chuỗi `A && B || C` như if/else hoàn chỉnh** nếu B có thể thất bại.
4. **Ưu tiên `if`/`try-catch` cho nhánh phức tạp**, thông điệp lỗi và dọn tài nguyên.
5. **Chụp status kịp thời**: Bash `$?`/`PIPESTATUS`, PowerShell `$?`/`$LASTEXITCODE`, cmd `ERRORLEVEL` theo ngữ cảnh.
6. **Xác định cách đánh giá “thành công”.** Đối với cmdlet trả Boolean, giá trị `$false` có thể là output hợp lệ, không phải error status.
7. **Đừng gộp stderr vào dữ liệu cần parse** trừ khi giao thức bước sau chấp nhận việc đó.
8. **Không giả định pipeline tự chạy tuần tự hoặc song song theo mong muốn.** Cần hiểu job, buffering, scope và mã thoát.
9. **Không trộn cú pháp các shell trong một file** khi không gọi rõ interpreter phụ.
10. **Không ghép dữ liệu chưa tin cậy thành mã lệnh** rồi dùng `eval`, `Invoke-Expression` hay `cmd /c`.
11. **Kiểm tra trên đúng môi trường chạy**: terminal host không phải shell; hệ điều hành không quyết định phiên bản PowerShell.
12. **Thiết kế bài kiểm tra bao gồm thất bại của cả A và B**, lệnh không in stdout, đường dẫn có khoảng trắng và công cụ native trả status khác 0.

## 34. Câu hỏi tự kiểm tra và đáp án định hướng

1. Bash `;` khác `&&` về điều kiện chạy lệnh kế tiếp thế nào?
2. Vì sao `false && printf ...` không in, còn `false; printf ...` vẫn có thể in?
3. `A && B || C` có tương đương một lệnh `if A; then B; else C; fi` trong mọi trường hợp không?
4. Trong Bash, `|` truyền dữ liệu gì? Nó có buộc B chỉ chạy nếu A thành công không?
5. `|&` có phải cú pháp portable của POSIX `sh` không?
6. Tại sao `false | true` có thể có status 0 trong Bash mặc định?
7. Cách dùng `PIPESTATUS` và `pipefail` khác nhau về thông tin thu được?
8. Tại sao phải chụp `$?` ngay sau pipeline hoặc lệnh native?
9. Bash `command &` khác `cmd.exe` `A & B` như thế nào?
10. Dấu `&` trong `& $commandName` của PowerShell dùng để làm gì?
11. Trong Windows PowerShell 5.1, có thể viết `A && B` trực tiếp không?
12. PowerShell từ phiên bản chính nào có pipeline chain operators `&&` và `||`?
13. `-and` có phải cách viết đồng nghĩa hoàn toàn của `&&` trong PowerShell không?
14. Vì sao `Test-Path './missing' && Write-Output ...` có thể chạy Write-Output trong PowerShell 7+ dù Test-Path trả False?
15. `$LASTEXITCODE` và `$?` của PowerShell khác gì?
16. Dùng `try/catch` với cmdlet có non-terminating error cần chú ý gì?
17. Trong cmd.exe, dấu `&` có ý nghĩa chạy nền như Bash không?
18. Vì sao biến `%N%` trong khối ngoặc batch có thể phản ánh giá trị cũ?
19. Vì sao phải chú ý ranh giới object-vs-byte khi chuyển Bash pipeline sang PowerShell?
20. Khi script chạy trong CI, cần xác minh những gì để chọn đúng cú pháp ghép?

**Gợi ý đáp án:** (1) `;` tuần tự, `&&` có điều kiện; (2) `false` trả status 1; (3) không, B lỗi có thể làm C chạy; (4) stdout vào stdin, không phụ thuộc status; (5) không, dùng `2>&1 |`; (6) pipeline thường lấy status lệnh cuối; (7) mảng từng lệnh so với status tổng theo lỗi ngoài cùng bên phải; (8) lệnh sau ghi đè trạng thái; (9) Bash bất đồng bộ, cmd phân cách; (10) call operator; (11) không; (12) PowerShell 7; (13) không, `-and` là logic biểu thức; (14) lệnh thực thi thành công nhưng dữ liệu Boolean là False; (15) trạng thái PowerShell gần nhất so với mã thoát native; (16) thường dùng `-ErrorAction Stop` khi cần catch; (17) không; (18) mở rộng `%VAR%` theo thời điểm parse khối; (19) PowerShell pipeline thường truyền đối tượng và cần chuyển đổi khi native; (20) xác minh shell, phiên bản, cú pháp, status, môi trường, encoding và cách runner gọi interpreter.

**Ghi nhớ:** `;`, `&&`, `||`, `|` và `&` không tự mang một ngữ nghĩa phổ quát độc lập với shell. Hãy xác định **shell và phiên bản**, **mục đích ghép lệnh** (tuần tự, điều kiện, pipeline hay nền) và **cơ chế báo thành công/thất bại**. Bash, `cmd.exe` và PowerShell có những ký hiệu trùng nhau nhưng khác parser, trạng thái, dữ liệu và phạm vi. Khi cần script an toàn, dễ kiểm tra, ưu tiên cấu trúc rõ ràng và kiểm tra kết quả tại đúng lớp.
