# Đọc stdout, stderr và mã thoát cùng nhau

Bạn chạy một lệnh trong terminal, thấy dữ liệu xuất hiện nên tưởng thành công. CI lại báo job thất bại. Một chương trình khác in dòng cảnh báo vào **stderr** nhưng vẫn trả **exit code 0**. Một pipeline tạo ra file output, nhưng công đoạn tạo dữ liệu ở đầu pipeline đã lỗi; chương trình cuối vẫn chạy thành công nên status toàn pipeline là 0. Nếu chỉ nhìn **một** trong ba kết quả — stdout, stderr hoặc mã thoát — bạn có thể kết luận sai và thực hiện bước tiếp theo trên dữ liệu không đầy đủ.

Bài **“Đọc stdout, stderr và mã thoát cùng nhau”** thuộc chương **Chẩn đoán** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module trang bị kiến thức về shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, script, quản lý tiến trình, PATH và sự khác biệt giữa Bash với PowerShell. Bài này kết nối các kiến thức ấy thành một quy trình xử lý lỗi có căn cứ, áp dụng được cho terminal cá nhân, shell script, CI, SSH và chương trình gọi tiến trình con.

> **Nguyên tắc cốt lõi:** Đánh giá một lần chạy lệnh bằng **bộ ba** `(stdout, stderr, exit status)` **cùng với ngữ cảnh** (command/arguments, shell, thời điểm, process, timeout, tín hiệu và trạng thái dữ liệu). Ba yếu tố không thay thế cho nhau; không có quy tắc phổ quát “stderr có nội dung thì thất bại” hay “stdout có nội dung thì thành công”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt stdout, stderr và exit status của một process.
- Hiểu sự khác nhau giữa file descriptors 1, 2 và `$?` trong Bash.
- Phân biệt chương trình **có dữ liệu**, **có cảnh báo** và **thành công theo hợp đồng ứng dụng**.
- Giải thích vì sao chương trình có thể ghi cả stdout lẫn stderr rồi trả status 0.
- Phân tích tác động của `>`, `2>`, `2>&1`, `|`, `&>` và thứ tự redirection.
- Hiểu dữ liệu stdout/stderr có thể bị trộn thời gian khi thu log.
- Biết cách capture exit code **ngay sau đúng command** mà không bị lệnh debug ghi đè.
- Dùng `PIPESTATUS` và `pipefail` khi pipeline có công đoạn thất bại.
- Hiểu giới hạn của `set -e`, `ERR` trap và `|| true`.
- Phân biệt lỗi của command được chạy với lỗi của shell/SSH client/CI runner.
- Hiểu Bash, POSIX `sh`, CMD và PowerShell báo trạng thái khác nhau.
- Nắm `$?`, `$LASTEXITCODE` và PowerShell error streams trong đúng context.
- Biết Python `subprocess.run`/`CompletedProcess`, `CalledProcessError` và Node `child_process`.
- Nhận diện `timeout`, signal termination, `SIGPIPE`, `SIGKILL` và OOM trong log.
- Hiểu buffering, ANSI escapes, CRLF, encoding và TTY ảnh hưởng đọc output.
- Không dùng regex tìm chữ “error” như nguồn duy nhất xác định lỗi.
- Giữ stdout sạch cho data, stderr cho diagnostics và exit status cho quyết định máy.
- Thiết kế logging an toàn, tránh rò rỉ passwords/tokens trong debug.
- Phân loại lỗi qua các ví dụ có đáp án và checklist.

## 2. Mô hình quan sát một process

Một process thông thường trên Unix-like có các descriptors chuẩn:

~~~text
fd 0 -> stdin   (dữ liệu đầu vào)
fd 1 -> stdout  (dữ liệu đầu ra chuẩn)
fd 2 -> stderr  (thông tin lỗi/chẩn đoán theo quy ước)
~~~

Khi process kết thúc, parent/shell nhận được **termination status**. Shell chuyển kết quả ấy thành status có thể dùng để quyết định bước tiếp theo.

~~~mermaid
flowchart LR
    A["Shell / parent process"] --> B["Launch command"]
    B --> C["Process"]
    C --> D["stdout fd 1: data"]
    C --> E["stderr fd 2: diagnostics"]
    C --> F["Termination: exit or signal"]
    D --> G["Logs / downstream consumer"]
    E --> G
    F --> H["Exit status / wait result"]
    G --> I["Interpret together"]
    H --> I
~~~

Ba luồng thông tin độc lập nhưng bổ sung:

| Tín hiệu | Trả lời câu hỏi | Không đủ để kết luận |
| --- | --- | --- |
| **stdout** | Lệnh đã xuất dữ liệu chuẩn gì? | Có stdout không bảo đảm command thành công |
| **stderr** | Lệnh đã báo chẩn đoán/cảnh báo gì? | Có stderr không bảo đảm thất bại |
| **exit status** | Command báo kết quả hoàn tất theo contract nào? | Nonzero không luôn là lỗi nghiêm trọng; 0 không chứng minh data đúng |
| **Ngữ cảnh** | Command/tool/version/input/timeout có hợp đồng gì? | Nếu thiếu ngữ cảnh, ý nghĩa của cả ba có thể bị hiểu sai |

### Điều không nên gộp

`stdout` và `stderr` là **streams**, còn exit code là **metadata về kết thúc**, không phải dòng text in ra terminal. Vì thế một chương trình có thể không in gì nhưng vẫn báo lỗi; hoặc in nhiều warnings mà vẫn kết thúc thành công.

## 3. Tạo một ví dụ có đủ ba thành phần

Bash:

~~~bash
bash -c '
  printf "DATA: result=42\n"
  printf "WARN: cached data was used\n" >&2
  exit 0
'
printf 'exit status=%s\n' "$?"
~~~

Kết quả về mặt logic:

- Stdout: `DATA: result=42`.
- Stderr: `WARN: cached data was used`.
- Exit status: `0`.

**Đây không phải mâu thuẫn.** Chương trình có thể định nghĩa rằng có thể hoàn thành tác vụ dù phải dùng cache hoặc muốn cảnh báo điều kiện bất thường.

### Nếu thay `exit 0` thành `exit 7`?

Lúc này command vẫn có thể ghi đủ hai dòng nhưng status là 7. Một downstream parser chỉ thấy `result=42` sẽ không biết ứng dụng đã báo không thành công nếu không đọc status.

### Lỗi không có output

~~~bash
bash -c 'exit 9'
printf 'status=%s\n' "$?"
~~~

Không in stdout/stderr nhưng process trả 9. Không có dữ liệu không phải bằng chứng thành công.

## 4. Mã thoát có ý nghĩa theo hợp đồng của command

Trên Unix-like thông thường:

- `0`: chương trình báo hoàn thành thành công theo quy ước.
- `nonzero`: chương trình báo một trạng thái khác cần caller xử lý.
- **Không có một bảng nghĩa của mọi số cho tất cả commands.**

Ví dụ `grep` thường phân biệt:

| Exit status | Ý nghĩa thông thường của `grep` |
| --- | --- |
| `0` | Có ít nhất một dòng khớp |
| `1` | Không có dòng khớp (thường không phải lỗi vận hành) |
| `2` | Có lỗi xử lý (với GNU grep, lỗi thường là 2; một số implementation có khác biệt) |

Với một truy vấn kiểu “có tìm thấy mẫu này không?”, status 1 là câu trả lời **“không”**, không nhất thiết là sự cố hạ tầng.

Một số tools khác có hợp đồng riêng: `diff` thường dùng 1 khi files khác nhau; các tools kiểm thử dùng nonzero khi test thất bại; `curl` có nhiều numeric codes mô tả lỗi transfer. **Luôn đối chiếu tài liệu của đúng tool và version.**

### Lỗi lập trình phổ biến

~~~bash
grep -q 'READY' ./status.txt
echo "all good"
~~~

Nếu không kiểm tra status của `grep`, script có thể in “all good” khi pattern không có hoặc file không đọc được. Cách đúng là phân nhánh theo status có ý nghĩa.

## 5. Đọc stdout và stderr trên màn hình không có nghĩa hai luồng đã tách

Một terminal thường hiển thị cả stdout và stderr trong cùng cửa sổ:

~~~bash
bash -c 'printf "one\n"; printf "two\n" >&2'
~~~

Bạn có thể thấy hai dòng nối tiếp nhau mà không biết dòng nào thuộc fd 1 hay fd 2.

### Tách bằng redirection

~~~bash
bash -c 'printf "one\n"; printf "two\n" >&2' \
  >stdout.txt 2>stderr.txt
~~~

Sau lệnh:

- `stdout.txt` nhận bytes đã được command ghi đến fd 1.
- `stderr.txt` nhận bytes đã được command ghi đến fd 2.
- File redirection có thể tạo/ghi đè files theo shell semantics.
- Exit code của command phải được capture **ngay**, trước khi bạn chạy thêm lệnh đọc file.

### Tránh đánh mất status vì debug

Không làm:

~~~bash
some-command >stdout.txt 2>stderr.txt
cat stderr.txt
echo "status: $?"
~~~

`$?` lúc này thường là status của `cat`, **không phải** `some-command`.

Mẫu đúng:

~~~bash
some-command >stdout.txt 2>stderr.txt
status=$?
cat stderr.txt
printf 'original status=%s\n' "$status"
~~~

Đoạn này minh họa capture, chưa quản lý `set -e` và chưa bảo vệ secrets trong files. Với pipeline được tự động hóa, nên dùng điều kiện `if` hoặc helper để xử lý status đúng hoàn cảnh.

## 6. File descriptors và cú pháp chuyển hướng trong Bash

Các cách viết hay gặp:

| Bash syntax | Ý nghĩa |
| --- | --- |
| `command >out` | Redirect stdout (fd 1) vào file, ghi đè/truncate theo policy |
| `command >>out` | Append stdout vào file |
| `command 2>err` | Redirect stderr (fd 2) vào file |
| `command 2>>err` | Append stderr |
| `command >out 2>err` | Tách hai luồng thành hai files |
| `command >all 2>&1` | Cho fd 2 cùng đích với fd 1 sau khi fd 1 redirect |
| `command &>all` | Bash shortcut redirect cả stdout/stderr, không thuần POSIX `sh` |
| `command 1>&2` | Gửi stdout đến nơi stderr đang trỏ tại thời điểm redirect |
| `command >/dev/null` | Bỏ stdout, stderr vẫn còn |
| `command >/dev/null 2>&1` | Bỏ cả stdout và stderr |

### Không trộn streams nếu chưa cần

Với command tạo JSON:

~~~bash
json-tool --output json >result.json 2>diagnostics.log
~~~

Cách này giữ dữ liệu JSON có thể parse riêng và cho phép xử lý lỗi độc lập. Nếu redirect tất cả vào một file, warnings có thể làm JSON không còn hợp lệ.

### Không coi `/dev/null` là một giải pháp chẩn đoán

Bỏ cả hai luồng khiến khó xác định nguyên nhân khi status khác 0. Trên Windows, PowerShell có `$null` và CMD có `NUL`; cách redirect và ý nghĩa chi tiết khác Bash/Unix.

## 7. Thứ tự redirection quan trọng

Trong Bash/POSIX-like shell, các redirections thường được xử lý **từ trái sang phải**.

Hai lệnh sau **không tương đương**:

~~~bash
command >combined.log 2>&1
command 2>&1 >stdout.log
~~~

### Lệnh thứ nhất

1. `>combined.log` chuyển fd 1 vào file.
2. `2>&1` duplicate **đích hiện tại của fd 1** cho fd 2.
3. Cả stdout và stderr từ process có thể vào file.

### Lệnh thứ hai

1. `2>&1` đưa fd 2 đến **đích cũ của fd 1** (ví dụ terminal).
2. `>stdout.log` sau đó chuyển fd 1 vào file.
3. Stderr vẫn có thể ra terminal, còn stdout vào file.

~~~mermaid
flowchart TD
    A["command >file 2>&1"] --> B["fd 1 -> file"]
    B --> C["fd 2 -> same file"]
    D["command 2>&1 >file"] --> E["fd 2 -> old stdout"]
    E --> F["fd 1 -> file"]
~~~

Đây là một trong các nguyên nhân thường gặp khiến developer nghĩ “đã redirect stderr” nhưng log file không chứa warnings mong đợi.

## 8. Pipeline mặc định thường chỉ phản ánh command cuối

Trong Bash/POSIX-like shell, pipeline:

~~~bash
producer | transformer | consumer
~~~

truyền **stdout của lệnh trước** vào **stdin của lệnh sau**. Nếu không thay cấu hình, status của toàn pipeline thường là status của **command cuối**.

### Ví dụ trực quan

~~~bash
bash -c 'printf "partial\n"; exit 7' | cat
printf 'pipeline status=%s\n' "$?"
~~~

Bash producer đã trả 7, nhưng `cat` có thể đọc input rồi trả 0. Nếu script quyết định thành công từ `$?` của toàn pipeline, lỗi producer đã bị che.

### Quan sát sai rất phổ biến

- File cuối pipeline có dữ liệu → chưa chứng minh producer xử lý đầy đủ.
- Command cuối trả 0 → chưa chứng minh mọi giai đoạn thành công.
- Stderr của producer có warning/error → chưa nói được status thực của giai đoạn ấy.
- Dữ liệu không có → có thể là kết quả hợp lệ, hoặc input stage đã thất bại.

**Hợp đồng pipeline** cần xác định một stage lỗi có làm toàn tác vụ thất bại không, và liệu partial output có được chấp nhận.

## 9. Bash `PIPESTATUS`: status của từng stage

Bash cung cấp array `PIPESTATUS` chứa statuses của các commands trong **foreground pipeline vừa chạy**.

~~~bash
bash -c 'printf "partial\n"; exit 7' | cat
stages=( "${PIPESTATUS[@]}" )
printf 'producer=%s consumer=%s\n' "${stages[0]}" "${stages[1]}"
~~~

Điểm quan trọng: phải **copy ngay** sau pipeline. Chỉ cần chạy một command hoặc assignment khác trước khi đọc, trạng thái mới có thể làm `PIPESTATUS` thay đổi.

### Nếu bạn muốn vừa biết pipeline status vừa biết stages?

~~~bash
set -o pipefail

producer | transformer | consumer
stages=( "${PIPESTATUS[@]}" )

printf 'stages: %s\n' "${stages[*]}"
~~~

Sau khi copy, bạn có thể suy pipeline status theo `pipefail` từ stages hoặc capture có chủ đích. **Không** lấy `$?` sau lệnh `stages=(...)` rồi tưởng đó vẫn là status của pipeline.

### Giới hạn

`PIPESTATUS` là Bash-specific. POSIX `sh`, CMD và PowerShell không cung cấp array đó theo cùng tên/semantics. Thứ tự là từ trái sang phải theo các stages của pipeline.

## 10. `set -o pipefail` chọn status khác mặc định

Trong Bash:

~~~bash
set -o pipefail
bash -c 'exit 7' | cat
printf 'pipeline status=%s\n' "$?"
~~~

Với `pipefail`, pipeline status là **status nonzero của command ở bên phải nhất đã thất bại**, hoặc 0 nếu mọi command trả 0. Không đơn giản là “status đầu tiên bị lỗi” hoặc tổng số lỗi.

### Ví dụ ba stages

~~~bash
set -o pipefail
bash -c 'exit 3' | bash -c 'exit 5' | cat
printf 'status=%s\n' "$?"
~~~

Ở ví dụ Bash trên, pipeline có thể trả 5 theo quy tắc `pipefail`, vì stage giữa nằm bên phải stage đầu và đã trả 5.

### Không dùng `pipefail` để quyết định thay nghiệp vụ

Một số pipelines cố ý để producer nhận SIGPIPE vì consumer dừng sớm, ví dụ `grep -q` hoặc `head -n 1`. Khi bật `pipefail`, bạn cần hiểu “producer bị ngắt” có thực sự là lỗi của workflow không. Chọn command/filter phù hợp và diễn giải stages theo hợp đồng thay vì tự loại bỏ mọi nonzero.

### Shell portability

`pipefail` có trong Bash và một số shells khác, nhưng không được POSIX `sh` truyền thống bảo đảm ở mọi môi trường. Khi viết script portable, chọn shell rõ ràng hoặc kiểm tra feature support.

## 11. `tee` có thể khiến trạng thái gây hiểu nhầm

Một mẫu logging phổ biến:

~~~bash
build-command 2>&1 | tee build.log
~~~

Mục đích: hiển thị và lưu log. Nhưng:

1. `2>&1` trộn stdout/stderr thành một luồng trước khi đến `tee`.
2. Nếu không `pipefail`, status toàn pipeline thường đến từ `tee`.
3. Dù `tee` thành công, `build-command` vẫn có thể thất bại.
4. Sau khi trộn, file log không còn biết từng byte vốn từ stdout hay stderr.

### Khi chỉ cần log và vẫn giữ status của stage build

~~~bash
set -o pipefail
build-command 2>&1 | tee build.log
status=$?
printf 'build pipeline status=%s\n' "$status"
~~~

Mẫu dùng Bash, giả định `set -e` không khiến script rời trước khi capture. Nếu cần **đúng status của build-command** trong mọi trường hợp, lấy `PIPESTATUS` ngay sau pipeline thay vì suy nó từ aggregate status (vì `tee` cũng có thể thất bại).

### Ví dụ xử lý chi tiết

~~~bash
build-command 2>&1 | tee build.log
stages=( "${PIPESTATUS[@]}" )

build_status="${stages[0]}"
tee_status="${stages[1]}"

printf 'build=%s logger=%s\n' "$build_status" "$tee_status"
~~~

Khi `tee_status` khác 0, log có thể không được ghi đầy đủ dù build đã thành công.

## 12. Đọc status ngay, đừng dùng lệnh debug chen vào

Trong Bash `$?` chỉ đại diện cho **foreground pipeline/list command vừa hoàn tất** trong context shell. Một thao tác `printf`, `test`, assignment-only command hoặc `cat` sau đó có thể thay status.

**Sai:**

~~~bash
deploy-command
printf 'deploy finished\n'
code=$?       # thường là status của printf
~~~

**Đúng:**

~~~bash
deploy-command
code=$?
printf 'deploy status=%s\n' "$code"
~~~

Nhưng nếu shell bật `set -e`, một nonzero status ở vị trí thông thường có thể khiến script rời **trước khi** `code=$?`. Khi ấy dùng `if` để quyết định:

~~~bash
if deploy-command; then
    code=0
else
    code=$?
fi

printf 'deploy status=%s\n' "$code"
~~~

### Tránh status “được tái sử dụng” không đúng nguồn

Tên biến `code` nên gắn với command cụ thể (`build_status`, `ssh_status`) và chỉ sử dụng trong scope phù hợp. Nếu script gọi nhiều lệnh, một biến chung `status` dễ bị ghi đè.

## 13. `set -e` không có nghĩa “mọi lỗi đều tự được báo đúng”

Bash `set -e`/`errexit` thường yêu cầu shell rời khi một command đơn giản/pipeline có status nonzero trong những context nhất định. Nhưng semantics có nhiều ngoại lệ:

- Command nằm trong `if`/`while` tests.
- Command trong `&&`/`||` lists ở vị trí đặc biệt.
- Stage không cuối trong pipeline khi `pipefail` không bật.
- `! command` và các context đảo trạng thái.
- Functions hoặc command substitutions khi các flags/context khác nhau.
- Trường hợp output/input là data và nonzero là expected.

### Một ví dụ cảnh báo

~~~bash
set -e
grep -q 'READY' ./status.txt
printf 'ready!\n'
~~~

Nếu `grep` trả 1 vì không tìm thấy chuỗi, shell có thể rời; với nghiệp vụ “READY không tồn tại” là một trạng thái hợp lệ, điều đó không nhất thiết nên được xem là crash.

### Thiết kế thay thế

~~~bash
if grep -q 'READY' ./status.txt; then
    printf 'ready\n'
else
    code=$?
    if (( code == 1 )); then
        printf 'not ready yet\n'
    else
        printf 'grep error: %s\n' "$code" >&2
        exit "$code"
    fi
fi
~~~

Không thay hiểu biết về status của tool bằng `set -e` hoặc `|| true` trên mọi câu lệnh.

## 14. `|| true` có thể che lỗi thật

Bạn có thể gặp:

~~~bash
deploy-command || true
~~~

Nó ép toàn bộ AND/OR list trả 0 nếu `deploy-command` lỗi nhưng `true` chạy thành công. Đây có thể là ý định **chấp nhận một trạng thái cụ thể**, nhưng nếu áp dụng vô điều kiện cho deploy hoặc data validation, nó làm CI báo xanh trên lỗi nghiêm trọng.

### Cách tốt hơn

Phân loại theo status:

~~~bash
if optional-command; then
    printf 'optional feature available\n'
else
    code=$?
    case "$code" in
        2) printf 'optional feature unavailable (expected)\n' ;;
        *) printf 'unexpected failure: %s\n' "$code" >&2; exit "$code" ;;
    esac
fi
~~~

`2` ở đây là **một status giả định do optional-command contract định nghĩa**, không phải quy ước chung cho mọi utility.

### Cấm “swallow” lỗi theo text

Một lệnh có thể in “not found” trên stderr nhưng trả 0/1/2 tùy implementation. Cần dựa trên status contract, không xóa mọi dòng có từ “error” hay “warning” để CI xanh.

## 15. Status của subshell và command substitution

Bash:

~~~bash
result=$(some-command)
status=$?
~~~

`status` thường phản ánh status của command substitution nếu assignment là command đơn và không có lệnh khác che status. Nhưng:

~~~bash
local result=$(some-command)
~~~

trong một Bash function có thể khiến status được nhìn thấy là của built-in `local`, làm lỗi trong substitution bị che. Hãy tách khai báo và assignment khi cần bảo toàn status:

~~~bash
local result
if result=$(some-command); then
    printf '%s\n' "$result"
else
    code=$?
    printf 'some-command failed: %s\n' "$code" >&2
    return "$code"
fi
~~~

### Không quên stderr vẫn có thể xuất hiện

`$(...)` thường capture **stdout**, không tự capture stderr. Stderr có thể hiện ra terminal hoặc được redirect độc lập. Nếu bạn cần thu cả hai, chọn thiết kế phù hợp, không mặc định `result` chứa đầy đủ diagnostics.

### Command substitutions và newline

Bash command substitution loại bỏ trailing newline characters khỏi captured output. Vì vậy nó không phù hợp để lưu **binary/byte-exact output** hoặc dữ liệu mà trailing newlines quan trọng. Sử dụng file/pipe hoặc API khác.

## 16. PowerShell không có cùng mô hình lỗi như Bash

PowerShell phân biệt các **streams của engine** bên cạnh output của native executables.

Các streams được biết đến trong nhiều phiên bản PowerShell hiện đại:

| Stream | Số thường dùng | Ý nghĩa |
| --- | --- | --- |
| Success | `1` | Objects/output thành công của PowerShell |
| Error | `2` | Error records |
| Warning | `3` | Warning messages |
| Verbose | `4` | Verbose diagnostic messages |
| Debug | `5` | Debug messages |
| Information | `6` | Information records (bao gồm một số output từ `Write-Host` trong các phiên hiện đại) |

PowerShell success stream thường chứa **.NET objects** giữa các cmdlets, không chỉ text bytes. Khi chuyển sang native process hoặc file redirection, serialization/formatting/encoding có thể tham gia.

### Ba khái niệm cần tách

1. **Success/Error/Warning/... streams** do PowerShell cmdlet/engine tạo.
2. **stdout/stderr bytes** do một native executable ghi.
3. **Trạng thái hoàn tất** của cmdlet/PowerShell statement hoặc native process.

Không áp dụng nguyên xi một câu “stderr là fd 2 và exit code là `$?`” từ Bash vào mọi PowerShell pipeline.

## 17. PowerShell `$?` và `$LASTEXITCODE`

PowerShell có:

- `$?`: Boolean cho biết **PowerShell operation gần nhất** báo thành công hay không theo semantics của shell; có thể bị thao tác kế tiếp làm thay đổi.
- `$LASTEXITCODE`: numeric exit code của **native program cuối cùng** hoặc một số trường hợp PowerShell script có exit; nó **không tự được cập nhật bởi mọi cmdlet**.

### Native executable

~~~powershell
& git --version
$psSucceeded = $?
$nativeStatus = $LASTEXITCODE
Write-Output "native exit code: $nativeStatus"
Write-Output "PowerShell success: $psSucceeded"
~~~

Nếu `git` không được cài, command resolution có thể phát sinh PowerShell error; `$LASTEXITCODE` có thể là **giá trị cũ hoặc chưa được đặt** vì chưa có native process nào được khởi chạy. Không coi một `$LASTEXITCODE` còn sót lại là kết quả của command mới.

### Cmdlet không phải native process

~~~powershell
Get-Item -LiteralPath '.\example.txt' -ErrorAction SilentlyContinue
$operationSucceeded = $?
~~~

`Get-Item` là cmdlet; đừng đọc `$LASTEXITCODE` để quyết định một lần gọi `Get-Item` có thành công hay không.

### Quy tắc

Capture ngay biến phù hợp với **loại command**. Đặt tên biến gắn command, không dùng một trạng thái tổng quát xuyên qua nhiều câu lệnh không liên quan.

## 18. PowerShell terminating và non-terminating errors

PowerShell cmdlets có thể phát sinh:

- **Terminating error**: thường ngắt pipeline/statement và có thể được `try/catch` bắt.
- **Non-terminating error**: ghi error record nhưng có thể tiếp tục xử lý các item khác.

### Một `try/catch` không bắt mọi error record theo mặc định

~~~powershell
try {
    Get-Item -LiteralPath '.\missing.txt'
    Write-Output 'continued'
} catch {
    Write-Error "caught: $_"
}
~~~

Một số cmdlets khi gặp lỗi file không tồn tại có thể phát **non-terminating error** theo mặc định. Khi ấy block có thể tiếp tục và `catch` không chạy như người mới học mong đợi.

### Khi một operation phải được xem là lỗi chặn

~~~powershell
try {
    $item = Get-Item -LiteralPath '.\required.txt' -ErrorAction Stop
    Write-Output $item.FullName
} catch {
    Write-Error "Required file access failed: $($_.Exception.Message)"
    throw
}
~~~

`-ErrorAction Stop` yêu cầu chuyển những non-terminating errors phù hợp của cmdlet thành terminating errors để `catch` xử lý. Điều này vẫn cần kiểm tra contract của cmdlet; nó không tự tác động lên mọi external executable.

### Không chỉ kiểm tra độ dài của `$Error`

`$Error` lưu history các PowerShell error records theo preference/capacity. Có error cũ trong history không chứng minh command **vừa chạy** thất bại. Capture error/status của đúng invocation, không dùng `$Error.Count -gt 0` làm điều kiện cuối của CI job.

## 19. PowerShell redirects: streams có thể là objects

Ví dụ PowerShell:

~~~powershell
Get-Item -LiteralPath '.\config.json' 1> success.txt 2> errors.txt
~~~

Nếu cmdlet ghi success objects, PowerShell chuyển chúng thành text theo formatting/encoding rules khi redirect vào file. Error stream được xử lý theo PowerShell error records, không phải luôn raw stderr byte stream.

### Redirect nhiều streams

~~~powershell
Some-Cmdlet *> all-streams.txt
~~~

Toán tử `*>` trong PowerShell hiện đại có thể redirect các redirectable streams vào file. Điều này **gộp thông tin**, không bảo toàn cấu trúc objects hay identity từng stream để parser khôi phục hoàn toàn sau đó.

### `2>&1` trong PowerShell

~~~powershell
Some-Cmdlet 2>&1
~~~

Error stream được chuyển vào success stream, nhưng kết quả có thể là các error-related records/representations. Không giả định giống Bash theo mọi ngữ nghĩa object pipeline.

### Native output và encoding

PowerShell version ảnh hưởng cách stdout/stderr của native commands được xử lý, chuyển đổi text và redirect. Ví dụ PowerShell 7.4 có những thay đổi bảo toàn byte stream trong một số trường hợp native stdout redirection. Khi output là **binary hoặc JSON**, dùng API/files có semantics rõ và kiểm tra đúng version.

## 20. PowerShell native pipeline có thể che exit status của stage trước

Ví dụ:

~~~powershell
& tool-a | & tool-b
~~~

PowerShell pipeline model và status của native commands cần được xét theo **version và cách pipeline hoàn thành**. `$LASTEXITCODE` thường phản ánh native process cuối cùng cập nhật biến, không tự cung cấp array status từng stage tương đương Bash `PIPESTATUS`.

### Cách làm tin cậy

- Chạy commands cần status riêng ở **các bước riêng** và capture ngay.
- Nếu cần streaming pipeline, dùng một orchestrator/process API có thể chờ **mọi process** và giữ từng exit code.
- Không đoán `$LASTEXITCODE` chứa code của producer đầu pipeline.
- Nếu app cho phép output file rõ ràng, lưu/kiểm tra kết quả từng stage trước khi chuyển tiếp.
- Chọn PowerShell version cụ thể trong CI và kiểm thử error handling tương ứng.

### Native failure và PowerShell preferences

`$ErrorActionPreference` ảnh hưởng non-terminating **PowerShell error records**, không phải cách duy nhất điều khiển nonzero exit của mọi native program. Trong một số PowerShell 7.x phiên bản, `$PSNativeCommandUseErrorActionPreference` cho phép điều chỉnh hành vi với nonzero native exit codes; khi dùng phải kiểm tra version/feature availability. Đừng bật một preference rồi suy mọi native command tự throw đúng kiểu.

## 21. PowerShell `Write-Warning` không có nghĩa tác vụ đã fail

~~~powershell
Write-Output 'RESULT:42'
Write-Warning 'Using cached configuration'
~~~

Đây là ví dụ **success data và warning message cùng xuất hiện**. Không mặc định `Write-Warning` làm cả script trả nonzero hoặc `$?` false.

### Điều gì nên quyết định failure?

- Cmdlet có terminating/non-terminating errors trong operation bắt buộc không?
- Native executable trả exit code gì?
- Application contract có yêu cầu cảnh báo phải làm job thất bại không?
- Dữ liệu output có hợp lệ theo schema không?
- Có partial results và chúng được đánh dấu rõ không?

Nếu policy dự án quy định “warnings as errors”, hãy thực hiện **chính sách có chủ đích** tại tầng application/CI, không dùng regex xóa/tìm chữ WARNING trong log làm sự thật duy nhất.

## 22. CMD `ERRORLEVEL` và status propagation

Trong CMD, exit code của command/process thường được diễn giải qua `ERRORLEVEL`, nhưng syntax có nhiều bẫy.

Một ví dụ batch:

~~~bat
@echo off
some-command
if errorlevel 1 (
    echo Command reported a nonzero status 1 or higher
)
~~~

`if errorlevel N` trong CMD có ý nghĩa **status >= N**, không phải “bằng N”; và một số commands có thể không đặt ERRORLEVEL theo cách bạn kỳ vọng. Nếu cần exact value, đọc đúng thời điểm và xử lý phạm vi.

### `%ERRORLEVEL%` trong block `(...)`

~~~bat
@echo off
some-command
set "code=%ERRORLEVEL%"
echo code=%code%
~~~

Khi dùng trong parenthesized batch blocks, percent expansion có thể xảy ra ở parse time và tạo **giá trị cũ**. Không mặc định copy status qua `%ERRORLEVEL%` ở giữa complex blocks là an toàn.

### CMD và pipe

CMD pipeline có thể tạo command processors/contexts riêng, gây khác biệt về variable changes và error status. Nếu muốn đảm bảo mọi stage được kiểm tra, tách commands/đầu ra rõ ràng hoặc dùng orchestrator kiểm soát exit status thay vì suy kết quả từ dòng cuối log.

### Trong batch, `exit /b N`

Một batch script có thể dùng `exit /b N` để trả status N cho caller theo CMD semantics. Không dùng `exit` không có `/b` bừa bãi trong interactive terminal vì nó có thể đóng shell session.

## 23. Python `subprocess.run` thu đủ stdout, stderr và return code

Python có API phù hợp để quản lý một child process và lấy cả ba kết quả:

~~~python
import subprocess

result = subprocess.run(
    ["python", "--version"],
    capture_output=True,
    text=True,
    check=False,
)

print("returncode:", result.returncode)
print("stdout:", repr(result.stdout))
print("stderr:", repr(result.stderr))
~~~

### Những điều cần đọc từ `CompletedProcess`

- `result.stdout`: text nhận từ child stdout khi `capture_output=True, text=True`.
- `result.stderr`: text nhận từ child stderr.
- `result.returncode`: process exit code, hoặc mã âm trong những trường hợp bị signal trên POSIX (theo Python subprocess semantics).
- `result.args`: command/arguments thực tế được gọi (cẩn trọng: có thể chứa secrets).
- `check=False`: Python không tự raise `CalledProcessError` chỉ vì child trả nonzero.

### Vì sao dùng arguments list?

~~~python
subprocess.run(["tool", "--config", "./Quarter 1.json"])
~~~

Danh sách arguments giúp truyền đúng từng argument, tránh tự nối command shell string và các lỗi quoting/injection. Lệnh vẫn cần command/tool tin cậy, PATH phù hợp và validate input.

### Đừng log `args` nếu chứa secret

Dù `CompletedProcess` cho bạn thông tin để debug, việc in toàn bộ argv có thể lộ token hoặc password truyền trên command line. Thiết kế CLI sử dụng secret storage/environment có kiểm soát, redaction và scoped credentials.

## 24. Python `check=True`: báo lỗi bằng exception có dữ liệu

~~~python
import subprocess

try:
    result = subprocess.run(
        ["some-tool", "--report"],
        capture_output=True,
        text=True,
        check=True,
    )
except subprocess.CalledProcessError as exc:
    print("failed returncode:", exc.returncode)
    print("stdout:", repr(exc.stdout))
    print("stderr:", repr(exc.stderr))
else:
    print("success output:", repr(result.stdout))
~~~

`check=True` raise khi child **kết thúc với nonzero return code**; exception `CalledProcessError` giữ nhiều thông tin về lệnh và captured output.

### Chú ý hai nhóm lỗi khác nhau

1. **Process không khởi chạy được**: ví dụ executable không tồn tại → `FileNotFoundError` hoặc `OSError` từ process creation.
2. **Process đã chạy và trả nonzero**: `CompletedProcess.returncode != 0` hoặc `CalledProcessError` nếu `check=True`.

Không gộp “không spawn được” với “spawn được nhưng ứng dụng thất bại”.

### Cẩn trọng với exceptions khi log

Output có thể chứa secrets, user data và escape sequences. Khi report lỗi, chỉ in diagnostics phù hợp và sanitize/redact theo policy. `check=True` không thay thế data validation: một command trả 0 vẫn có thể in JSON sai schema.

## 25. Python: timeout không phải exit code của child

~~~python
import subprocess

try:
    result = subprocess.run(
        ["some-tool", "--analyze"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
except subprocess.TimeoutExpired as exc:
    print("timed out", repr(exc.cmd))
else:
    print("returncode:", result.returncode)
~~~

Khi `timeout` hết, Python `subprocess.run` có thể kill child và raise `TimeoutExpired` sau khi quản lý communicate/wait. Nhưng:

- “Timeout” là **kết quả của orchestrator**, không chỉ một numeric exit status của app.
- Output có thể đã được ghi một phần trước timeout.
- Child process có thể đã tạo descendants hoặc side effects; kill direct child không bảo đảm dừng toàn cây.
- Process creation có thể có độ trễ không bị timeout kiểm soát chính xác trên mọi platform.
- Khi cần cleanup, phải thiết kế process group/job management phù hợp OS.

### Đừng coi nonzero timeout là lỗi application

Cần phân biệt “application xử lý input lỗi” với “application chưa hoàn tất trong giới hạn”. Retry policy và idempotency có thể khác hẳn.

## 26. Python: text encoding và binary output

Khi `text=True`, Python giải mã bytes nhận từ process thành `str` theo encoding được cấu hình/mặc định.

~~~python
result = subprocess.run(
    ["tool", "--binary-output"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
)

raw_stdout = result.stdout  # bytes
raw_stderr = result.stderr  # bytes
status = result.returncode
~~~

Nếu stdout mang **binary format**, không decode nó bằng UTF-8 hay gộp với stderr tùy tiện. Với text cần encoding rõ:

~~~python
result = subprocess.run(
    ["tool", "--json"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="strict",
    check=False,
)
~~~

### Lỗi decoding không đồng nghĩa exit code lỗi

Một process có thể returncode 0 nhưng output không giải mã được theo UTF-8 mà caller kỳ vọng. Đây có thể là **protocol/encoding mismatch**, không phải lỗi process execution. Cần xem byte stream và contract của tool, không đổi encoding vô tội vạ để “hết exception”.

## 27. Python: không dùng `shell=True` khi chỉ cần argv

So sánh:

~~~python
# Truyền từng argument trực tiếp:
subprocess.run(["tool", "--file", user_supplied_path], check=False)
~~~

với:

~~~python
# Không dùng kiểu nối chuỗi này cho dữ liệu không tin cậy:
subprocess.run("tool --file " + user_supplied_path, shell=True)
~~~

Ở dạng thứ hai, shell có thể diễn giải metacharacters, substitution hoặc redirects; chuỗi `user_supplied_path` có thể khiến command không còn cùng ý định.

### Khi nào dùng shell?

Chỉ khi thực sự cần shell features (pipeline, glob theo contract), và phải thiết kế quoting/validation theo **đúng shell của đúng OS**. Với command thường, ưu tiên argv list và process API.

### Nếu phải dùng pipeline có nhiều stages

Đừng nối shell string ngẫu nhiên rồi chỉ đọc status cuối. Dùng Python `Popen` quản lý các child processes, đóng pipe endpoints đúng thời điểm, gọi `communicate`/`wait` phù hợp, thu từng exit code và tránh deadlock.

## 28. Node.js `spawnSync`: status, signal, error và streams

Node.js có thể khởi chạy native executable không qua shell bằng `spawnSync`:

~~~javascript
const { spawnSync } = require("node:child_process");

const result = spawnSync(
  process.execPath,
  ["--version"],
  { encoding: "utf8" }
);

console.log("status:", result.status);
console.log("signal:", result.signal);
console.log("spawn error:", result.error?.code ?? null);
console.log("stdout:", result.stdout);
console.log("stderr:", result.stderr);
~~~

### Các thuộc tính cần phân biệt

- `status`: numeric exit status nếu process đã kết thúc bình thường và status có sẵn; có thể `null` khi kết thúc bởi signal hoặc execution không có status.
- `signal`: tín hiệu khiến child bị kết thúc nếu có và platform report hỗ trợ.
- `error`: lỗi spawn/sync operation (ví dụ command not found, timeout, maxBuffer).
- `stdout` và `stderr`: dữ liệu thu về theo encoding/stdio configuration.

Một lỗi `ENOENT` khi spawn không phải cùng trường hợp child chạy thành công rồi trả status 127. Với `spawnSync` và `timeout`, cần đọc cả `error`/`signal`/`status`; không ép tất cả thành integer 1.

### `maxBuffer` là điều kiện riêng

APIs capture toàn bộ output vào memory có giới hạn buffer. Output quá lớn có thể gây lỗi buffering hoặc kill child tùy API/config. Trong workload logs lớn, stream ra file/logging sink có giới hạn thay vì giữ tất cả trong RAM.

## 29. Node `spawn` bất đồng bộ cần quan sát cả `error` và `close`

Ví dụ:

~~~javascript
const { spawn } = require("node:child_process");

const child = spawn(process.execPath, ["--version"], {
  stdio: ["ignore", "pipe", "pipe"],
});

let stdout = "";
let stderr = "";

child.stdout.setEncoding("utf8");
child.stderr.setEncoding("utf8");

child.stdout.on("data", chunk => { stdout += chunk; });
child.stderr.on("data", chunk => { stderr += chunk; });

child.on("error", err => {
  console.error("spawn failure:", err.code);
});

child.on("close", (code, signal) => {
  console.log({ code, signal, stdout, stderr });
});
~~~

### `exit` và `close` không đồng nghĩa

- `exit` event biểu thị child đã thoát, nhưng stdio streams có thể chưa đóng hoàn toàn.
- `close` event đến sau khi child đã kết thúc **và stdio streams đóng** theo API.
- `error` có thể được emit khi spawn/kill/send thất bại.
- Không chắc process được spawn thành công chỉ vì đã tạo ra object `ChildProcess`.

### Giới hạn của ví dụ

Ví dụ ghép chunks vào strings chỉ phù hợp output nhỏ và trusted text. Với output lớn, cần streaming/backpressure, size limits, encoding correctness và redaction. Nếu bạn cần thứ tự toàn cục của stdout/stderr, đọc từng stream độc lập **không bảo đảm xác định thứ tự bytes tuyệt đối**.

## 30. PID, signals và cách diễn giải exit code

Trên Unix-like, một process có thể:

- Tự gọi `exit(N)` hoặc kết thúc thông thường.
- Bị signal như `SIGINT`, `SIGTERM`, `SIGKILL` hoặc `SIGPIPE`.
- Bị kernel OOM killer hoặc runtime supervisor kill.
- Kết thúc vì crash như segmentation fault.

Bash thường báo status liên quan signal theo quy ước `128 + signal_number`, nhưng **không phải một bảng mã portable để kết luận nguyên nhân chỉ từ một số**.

### Ví dụ về số 137

Trong nhiều môi trường Linux, code 137 thường được diễn giải là `128 + 9`, có thể liên quan `SIGKILL`. Tuy nhiên `SIGKILL` có thể do:

- Memory pressure/OOM.
- Admin/supervisor kill.
- Container/runtime timeout hoặc policy.
- CI job cancellation.
- Các điều kiện khác.

**137 không chứng minh OOM.** Muốn kết luận, cần cgroup/container OOM flags, kernel/runtime events và timeline đáng tin, không chỉ text của stdout.

### Một status không nói đủ sự kiện

Trong Python `subprocess`, POSIX child bị signal có thể có returncode **âm**; trong shell thường hiện một status khác. Đừng áp quy tắc số của Bash lên Node/Python/Windows mà không xét API.

## 31. SSH: lỗi của client khác lỗi command từ xa

Với:

~~~bash
ssh -T user@remote.example.invalid 'some-command'
status=$?
~~~

một status nonzero có thể đến từ **remote command** hoặc từ **SSH client/transport**. OpenSSH thường trả status remote command nếu nó chạy và kết quả được truyền về, nhưng thường dùng status `255` cho lỗi SSH.

| Lớp | Nguyên nhân | Bằng chứng |
| --- | --- | --- |
| SSH client/transport | DNS, network, host-key, authentication, channel | SSH client stderr, connectivity/transport logs |
| Remote shell/process | Command lookup, ACL, resource error, runtime | Remote command stdout/stderr, exit status khi có |
| Local script gọi SSH | Quoting, local redirect/PATH, retry | Caller shell status, exact argv, cwd |

**Không kết luận chắc từ số 255:** một remote application có thể chủ động trả mã trùng với mã lỗi của SSH client, và khi transport đứt bạn có thể không nhận được status remote.

### Tách streams trong phiên không PTY

~~~bash
if ssh -T user@remote.example.invalid \
    'printf "OK\n"; printf "remote warning\n" >&2' \
    >remote.stdout 2>remote.stderr
then
    ssh_status=0
else
    ssh_status=$?
fi
printf 'ssh status=%s\n' "$ssh_status"
~~~

File stderr cục bộ có thể chứa **SSH-client diagnostics và remote stderr**, nên không thể gán mọi dòng trong file ấy cho remote app.

Hostname `remote.example.invalid` là giả lập. Chỉ thử trong môi trường đã được phép và có host-key/credential policy hợp lệ; không tắt trust checks chỉ để chạy demo.

## 32. SSH PTY có thể gộp remote stdout/stderr

Với:

~~~bash
ssh -tt user@remote.example.invalid \
    'printf "data\n"; printf "warning\n" >&2'
~~~

khi PTY được cấp, remote stdout và stderr có thể cùng nối tới PTY slave và thành một terminal byte stream. Việc redirect local `2>ssh.err` không tự tái tạo hai kênh **trước khi PTY gộp**.

Hệ quả:

- Dữ liệu stdout có thể lẫn warnings hoặc prompts.
- Terminal echo, ANSI escapes và CRLF có thể xuất hiện.
- JSON/CSV parser đọc stdout có thể thất bại.
- Buffering của app có thể khác non-PTY mode.

Đối với **machine-readable data**, ưu tiên SSH không PTY khi command không cần terminal. Nếu command thực sự cần TTY, xử lý output như terminal UI thay vì pure data protocol.

## 33. CI log pane không bảo đảm giữ nguyên stream identity

Runners thường thu stdout/stderr của step rồi hiển thị chung trong log pane; đôi khi timestamps/stream tags được thêm theo collector, đôi khi không.

### Sai lầm thường gặp

- Một dòng màu đỏ trong CI UI bị coi là command thất bại dù chỉ là warning.
- Dòng có từ “fatal” bị coi là nguyên nhân chính nhưng process khác mới là step làm job fail.
- Summary “job failed” bị gán cho dòng cuối, trong khi lỗi gốc nằm trước cleanup.
- Wrapper/action/runner có status khác child process bị gọi.
- Output của nhiều child processes bị trộn thứ tự theo buffering/scheduling.

### Quy trình

Xác định **step và process thật sự trả nonzero**, timestamp, command arguments (đã redacted), shell/runtime và trạng thái runner. Sau đó đọc stdout/stderr theo từng nguồn, đối chiếu exit status của chúng.

**Dòng cuối của log không đồng nghĩa nguyên nhân gốc.** Cleanup, artifact upload hoặc runner diagnostics có thể xuất hiện sau một lỗi ứng dụng từ lâu.

## 34. GitHub Actions: exit status của shell step và outcome khác nhau

Một step:

~~~yaml
- name: Build
  shell: bash
  run: |
    build-command
    printf 'step script continues\n'
~~~

có thể bị hành vi error handling của shell/runner ảnh hưởng. Không dựa vào một lệnh `printf` cuối cùng để quyết định status; cũng không đoán defaults ở mọi CI providers.

### Xử lý rõ command failure

~~~yaml
- name: Build
  shell: bash
  run: |
    set -o pipefail
    if build-command >build.stdout 2>build.stderr; then
      printf 'build succeeded\n'
    else
      code=$?
      printf 'build failed: %s\n' "$code" >&2
      exit "$code"
    fi
~~~

Nếu cần hiển thị diagnostics, chỉ xuất những phần **đã được redaction/sanitization** theo policy, không dump toàn bộ file có thể chứa secrets.

### `continue-on-error`

Một step có thể có failure `outcome` nhưng `conclusion` sau cơ chế “continue-on-error” được xem thành công theo GitHub Actions semantics. Nếu downstream step cần biết lỗi ban đầu, phải đọc đúng provider field và context; không suy chỉ từ màu của job card.

## 35. Mỗi CI provider có wrapper và policies riêng

- GitLab Runner có thể ghép `before_script` và `script` vào cùng shell script tùy executor.
- Jenkins `sh` có options như `returnStatus` hoặc `returnStdout`.
- Azure Pipelines Bash/PowerShell tasks có các lựa chọn về cách xử lý stderr và exit status.
- CircleCI chạy shell trong executor/step được cấu hình.
- Windows runners có thể dùng `pwsh` hoặc CMD thay Bash.

### Jenkins: lấy status có chủ đích

~~~groovy
def code = sh(script: 'some-command', returnStatus: true)
echo "command status: ${code}"
~~~

`returnStatus` trả mã theo API Jenkins thay vì chỉ dựa trên việc step throw theo mặc định. Tuy vậy stdout/stderr logging/capture có rules riêng; không giả định cả ba yếu tố đã được thu riêng.

### Azure “fail on stderr” không phải luật Unix

Một task có thể được cấu hình fail khi stderr có dữ liệu, ngay cả khi tool trả 0 và chỉ ghi warning. Đây là **policy của task wrapper**, không phải quy tắc phổ quát rằng stderr luôn là lỗi. Kiểm tra config và mục tiêu nghiệp vụ trước khi đổi policy.

## 36. Docker: status client, exec và ứng dụng khác nhau

~~~bash
docker exec demo-container sh -c 'printf "ok\n"'
status=$?
printf 'docker exec status=%s\n' "$status"
~~~

Lệnh có thể lỗi tại **Docker client/daemon**, container lifecycle, exec setup hoặc process bên trong. Khi exec thành công, client thường phản ánh exit status process, nhưng nonzero không chứng minh app đã khởi chạy rồi lỗi.

### `docker logs` không phải transcript của mọi lệnh exec

`docker logs` thường đọc output container được logging driver thu; không bảo đảm ghi lại streams của mọi `docker exec` command. Để điều tra một invocation, lấy **stdout/stderr/status của chính invocation**.

### Exit 137 chưa chứng minh OOM

Status 137 có thể liên quan SIGKILL trên Linux. Muốn xác định OOM phải đối chiếu container state, `OOMKilled` metadata, kernel/runtime events và metrics theo timestamp.

## 37. Kubernetes: logs, exec và container state là ba thứ khác nhau

~~~bash
kubectl logs demo-pod
kubectl exec demo-pod -- some-command
~~~

- `kubectl logs` đọc logs của container qua Kubernetes/runtime.
- `kubectl exec` tạo process mới trong container; có thể lỗi do client/API/RBAC hoặc command.
- Container termination reason, restarts và events hỗ trợ điều tra main workload.
- Pod có thể chứa nhiều containers; xác định đúng namespace/container.

Khi điều tra **exec**, đọc streams và status của exec invocation. Khi điều tra **main application**, đọc container logs, termination reason, events và timeline.

`kubectl exec` trả 0 không chứng minh main service healthy; một dòng “fatal” chưa chứng minh container đã chết.

## 38. Timeout, retry và side effects

Khi orchestrator timeout, có thể command chưa hoàn thành, bị kill và không trả business status; cũng có thể command đã gây side effects trước khi caller nhận response.

~~~bash
timeout 5s some-command
status=$?
printf 'wrapper status=%s\n' "$status"
~~~

GNU `timeout` thường trả 124 khi timeout thông thường không dùng `--preserve-status`, nhưng status/options khác theo implementation. Không coi status wrapper là exit code do application tự trả.

### Retry an toàn

Trước khi retry:

- Phân biệt validation failure với transport timeout.
- Kiểm tra side effects và transaction có thể đã hoàn tất một phần chưa.
- Xác định idempotency/correlation IDs.
- Giới hạn retries, áp dụng backoff và rate limits.
- Ghi evidence đủ nhưng không log secrets.
- Kiểm tra trạng thái hệ thống đích trước khi lặp lại tác vụ nhạy cảm.

**Không thấy stdout hoàn chỉnh không chứng minh thao tác chưa xảy ra.**

## 39. SIGPIPE khi downstream đóng stream sớm

~~~bash
producer | head -n 1
~~~

Nếu `head` thoát sau khi nhận đủ dòng, producer có thể gặp `SIGPIPE`/`EPIPE` khi tiếp tục ghi. Với `pipefail`, pipeline có thể trả nonzero tùy producer behavior.

### Hai mục tiêu khác nhau

- Nếu chỉ cần một dòng mẫu, reader đóng sớm có thể là expected.
- Nếu cần validate **toàn bộ input**, reader đóng sớm có thể làm mất các lỗi ở phần sau.

Đừng mặc định mọi SIGPIPE là lỗi nghiêm trọng hoặc mọi SIGPIPE đều vô hại. Chọn hợp đồng stream và kiểm tra statuses theo mục đích.

### `head` làm thay đổi pipeline

`command | head -n 20` không chỉ giảm lượng text hiển thị; nó có thể làm upstream command đổi status. Nếu cần giữ output đầy đủ rồi xem preview, dùng logging sink có giới hạn disk/privacy và đọc lại file.

## 40. Buffering làm thứ tự xuất hiện khác thứ tự tạo sự kiện

Stdout và stderr có thể dùng buffering khác nhau. Khi stdout nối pipe/file, runtime có thể giữ bytes trong buffer; stderr có thể flush sớm hơn. SSH/CI/container collectors cũng có scheduling/queues riêng.

### Ví dụ tình huống

~~~text
Program event 1 -> stdout: starting
Program event 2 -> stderr: failed to open config
Program exit   -> code 2

Log viewer có thể hiển thị stderr trước stdout.
~~~

Không suy chương trình đã thực hiện event 2 trước event 1 chỉ từ log pane.

### Cần timeline tốt hơn

Ghi timestamps và event sequence/correlation IDs ở nguồn, giữ process/step identifiers, chú ý clock skew giữa machines. Nếu collector giữ stream labels, bảo tồn chúng thay vì gộp text rồi đoán.

## 41. ANSI escapes, carriage return và encoding khiến parser đọc sai

Một CLI interactive có thể in ANSI escape sequences, `\r` để cập nhật progress line, CRLF, backspace/control characters hoặc text theo encoding khác.

### Hệ quả

- JSON parser fail vì màu/prompt/warning trộn vào stdout.
- `grep` không match text nhìn thấy vì control bytes chen giữa.
- Log hiển thị nhiều dòng nhưng raw bytes chứa `\r` viết đè.
- Stack trace hoặc filename có Unicode bị decode sai.
- Output thật là binary nhưng caller đọc bằng text mode.

### Thiết kế machine-readable output

Ưu tiên flags `--no-color`, `--no-progress`, `--format=json` khi tool hỗ trợ; không ép PTY nếu downstream cần dữ liệu chính xác. Khi cần inspect raw bytes, dùng công cụ an toàn và không render escape sequences từ nguồn không tin cậy vào terminal nhạy cảm.

## 42. Dò từ “error” trong log không thay exit status

Một dòng như:

~~~text
ERROR_COUNT: 0
~~~

có thể là **dữ liệu** trên stdout, không phải thất bại. Ngược lại, một process có thể trả status 9 mà không in bất kỳ error text nào.

### Vì sao `grep ERROR` không đủ?

~~~bash
some-command | grep -q ERROR
~~~

- Pipe này thường chỉ nhận stdout của producer, không tự nhận stderr.
- Status pipeline mặc định có thể chỉ là status của `grep`.
- Chữ ERROR có thể là data, warning hoặc localization message.
- Program có thể fail mà không có chữ ERROR.
- Pattern có thể bị color/Unicode/encoding ảnh hưởng.

**Hợp đồng tốt:** Kết hợp exit status theo tool manual, structured error code khi có, stdout schema validation và side-effect checks. Log text giúp tìm nguyên nhân, không tự là nguồn quyết định duy nhất.

## 43. Partial output không phải artifact đã hoàn tất

Một command có thể tạo file output, ghi được header và một phần data, rồi gặp lỗi và trả nonzero. Nếu downstream chỉ kiểm tra “file tồn tại”, có thể publish dữ liệu hỏng.

### Quy trình publish an toàn hơn

~~~text
Generate to temp -> check producer status
                 -> validate full output
                 -> atomically publish when supported
~~~

Ví dụ Bash conceptual trong directory được phép:

~~~bash
tmp=$(mktemp ./report.tmp.XXXXXX) || exit 1

if generate-report >"$tmp"; then
    if validate-report "$tmp"; then
        mv -- "$tmp" ./report.json
    else
        code=$?
        rm -f -- "$tmp"
        exit "$code"
    fi
else
    code=$?
    rm -f -- "$tmp"
    exit "$code"
fi
~~~

`generate-report`/`validate-report` là placeholder commands của application. Cần thêm cleanup/locking/concurrency/durability theo OS và threat model; rename trên cùng filesystem thường giúp atomic directory update nhưng không tự bảo đảm fsync hoặc rollback sau crash.

**Có stdout/file output chưa chứng minh thành công.** Phải đọc status và validate trước khi dùng như artifact.

## 44. Logging có thể thay đổi chính hành vi bạn muốn quan sát

Các bước “debug nhanh” đôi khi làm biến dạng kết quả:

- Pipe vào `tee` có thể che status gốc nếu không kiểm tra đúng.
- Pipe vào `head` có thể gây SIGPIPE cho producer.
- Redirect vào file đầy disk làm logger fail, dù business logic đã xong.
- Thu toàn bộ output vào RAM vượt `maxBuffer`/memory limits.
- `set -x` có thể in secrets hoặc thay timing.
- Ép PTY thay stdout/stderr identity, echo, CRLF và buffering.
- Thêm `printf` trước khi lưu `$?` có thể ghi đè status cần quan sát.

### Chọn chiến lược theo mục tiêu

| Mục tiêu | Thiết kế |
| --- | --- |
| Stdout là dữ liệu cho parser | Giữ fd 1 sạch, stderr riêng |
| Root error | Error records + status + command context |
| Log lớn | Streaming sink/backpressure/quota |
| Xem realtime và lưu | `tee` cùng capture mọi stage status |
| Timeline đa process | Timestamps/correlation IDs tại nguồn |
| Audit bảo mật | Redaction, access control, retention, integrity |
| Binary output | Không tự transcoding qua terminal/text layer |

**Observability không được làm đổi exit status mà bạn đang muốn kiểm tra.**

## 45. Stdout/stderr đều có thể làm lộ thông tin bí mật

Cả hai streams có thể chứa passwords/tokens nếu command vô ý in ra, raw HTTP headers, personal data, hostnames, stack traces, internal paths hoặc connection strings.

### Các thao tác dễ gây rò rỉ

~~~bash
env | sort
set -x
curl -v ...
~~~

Đây là **ví dụ nguy cơ**, không phải lệnh khuyến nghị chạy trong CI có credentials. Công cụ masking không đảm bảo phát hiện mọi biến thể của secret (encoding, truncation, split strings).

### Cách log an toàn

- Dùng dummy secrets/test fixtures trong lab.
- Chỉ ghi fields cần phân loại lỗi.
- Redact Authorization/Cookie/session tokens trước khi ghi.
- Không upload raw stdout/stderr có nội dung riêng tư vào artifact công khai.
- Giới hạn quyền đọc log và retention.
- Không in nguyên argv khi arguments chứa credentials.
- Xác định nội dung log là untrusted text; tránh terminal escape injection.

### Không suy ra secret đã bị redaction

Một log chứa marker “REDACTED” chỉ cho biết ứng dụng đã che một phần ở nơi đó; không suy giá trị gốc hoặc coi mọi nguồn phát log đã được che.

## 46. Quy trình chẩn đoán đồng thời ba tín hiệu

~~~mermaid
flowchart TD
    A["Command attempted"] --> B{"Was process launched?"}
    B -->|No| C["Command lookup/permissions/spawn error"]
    B -->|Yes| D{"Completed normally?"}
    D -->|No| E["Signal, timeout, OOM, supervisor, transport"]
    D -->|Yes| F{"Exit status per tool contract?"}
    F -->|Nonzero| G["Expected status or failure?"]
    F -->|Zero| H["Validate stdout/content/side effects"]
    G --> I["Read stderr and provenance"]
    H --> I
    I --> J["Check pipeline and wrapper stage statuses"]
    J --> K["Root cause -> targeted fix -> verify"]
~~~

### Bảy bước

1. **Định danh invocation:** exact tool/version/argv đã che secrets, shell, cwd, platform và input.
2. **Xác nhận launch:** command đã chạy hay fail trước spawn?
3. **Phân loại termination:** exit, signal, timeout, OOM, lost transport hoặc wrapper failure.
4. **Thu status đúng process:** command đơn, từng pipeline stage, task wrapper, child process.
5. **Thu stdout/stderr theo nguồn:** nếu đã bị PTY/collector gộp, ghi giới hạn truy xuất.
6. **Kiểm tra dữ liệu/side effects:** output schema, artifacts, partial results, external state.
7. **Áp business contract:** expected nonzero, warning, retryable/fatal error, hoặc policy warning-as-error.

Không sửa permission, PATH hoặc retry vô hạn chỉ vì một dòng log trông có chữ “error”.

## 47. Ma trận chẩn đoán nhanh

| Biểu hiện | Giả thuyết ưu tiên | Đọc thêm |
| --- | --- | --- |
| Stdout có dữ liệu, exit 7 | Partial output/contract failure | stderr, schema, docs, source stage |
| Stderr warning, exit 0 | Warning không fatal | docs/policy warning-as-error |
| Không output, exit 9 | Silent failure | status contract, input/resource logs |
| Script báo status 0 sau lỗi | Status bị ghi đè | `$?` capture, `set -e`, wrapper |
| `build | tee` báo 0 nhưng build fail | Pipeline status lấy `tee` | `PIPESTATUS`, `pipefail` |
| `grep` trả 1 | Không match expected | Distinguish 1 from 2 |
| `diff` trả 1 | Files khác nhau | Diff semantics |
| SSH báo 255 | SSH client hoặc remote 255 | client stderr/remote logs |
| Docker exec nonzero | Daemon/exec/app | daemon/client errors, command status |
| Kubernetes exec nonzero | API/RBAC/command | API events, stderr, process |
| Exit 137 | SIGKILL-related | OOM flags, runner/container events |
| PowerShell cmdlet lỗi, `LASTEXITCODE` 0 | Last native code cũ | `$?`, cmdlet error record |
| PowerShell ErrorAction Stop thiếu | Non-terminating error tiếp tục | cmdlet error policy |
| CI “fail on stderr” | Wrapper policy | task config |
| JSON parser lỗi dù status 0 | Mixed output/encoding/schema | raw stdout, stderr, ANSI, schema |
| Log hiển thị stderr trước stdout | Buffering/collector ordering | timestamps at source |
| File output tồn tại nhưng không đủ | Partial write | producer status + validation |
| `head` làm pipeline lỗi | SIGPIPE/EPIPE | stages and intended short read |
| Timeout nhưng server đã thay dữ liệu | Partial side effects | transaction/idempotency |
| Python `FileNotFoundError` | Process never spawned | executable PATH/file |
| Node `spawnSync.error` có nội dung | Launcher/runtime error | error code/status/signal |

Ma trận để đặt **giả thuyết**, không phải công thức bỏ qua log. Một triệu chứng có thể đến từ nhiều layers.

## 48. Tình huống A: stderr có warning, exit status bằng 0

**Bằng chứng:**

~~~text
stdout: build finished
stderr: warning: deprecated option
exit: 0
~~~

### Diễn giải

Tool báo build hoàn thành thành công theo exit status, đồng thời phát cảnh báo. Không có mâu thuẫn và không có quy tắc Unix bắt buộc stderr chỉ chứa fatal errors.

### Quyết định đúng

1. Kiểm tra docs của tool: warnings có làm artifact không hợp lệ không?
2. Validate build artifact đầu ra.
3. Nếu tổ chức có policy warnings-as-errors, cấu hình flag/chế độ tương ứng hoặc kiểm tra structured warnings rõ ràng.
4. Nếu warning chỉ cung cấp thông tin, log nó và theo dõi, không tự đánh dấu fail khi status 0.

**Không làm:** Tự redirect stderr vào `/dev/null` để xóa warnings khỏi CI; như vậy sẽ mất tín hiệu hữu ích.

## 49. Tình huống B: stdout có data nhưng command trả nonzero

**Bằng chứng:**

~~~text
stdout: records=10
stderr: failed to read partition 3
exit: 7
~~~

### Diễn giải

Có thể command xử lý một phần và in partial progress/results trước khi thất bại. Caller không được coi `records=10` là toàn bộ report nếu contract yêu cầu tất cả partitions.

### Cách xử lý

- Xác định data là partial hay complete.
- So output schema và expected item count.
- Không publish file/report dựa chỉ trên sự tồn tại của output.
- Giữ exit status 7 trong CI nếu application định nghĩa là failure.
- Nếu cho phép partial output, phải đánh dấu partial explicitly và tách downstream policy.

**Không làm:** Truyền ngay stdout vào parser rồi bỏ status gốc.

## 50. Tình huống C: `build | tee` làm CI xanh sai

**Bằng chứng:**

~~~bash
build-tool 2>&1 | tee build.log
printf 'status=%s\n' "$?"
~~~

`build-tool` thất bại nhưng `tee` trả 0, nên toàn pipeline mặc định có thể trả 0.

### Sửa khi cần status từng stage

~~~bash
build-tool 2>&1 | tee build.log
stages=( "${PIPESTATUS[@]}" )

build_status="${stages[0]}"
tee_status="${stages[1]}"

printf 'build=%s tee=%s\n' "$build_status" "$tee_status"
if (( build_status != 0 || tee_status != 0 )); then
    exit 1
fi
~~~

Mẫu này chỉ minh họa error policy cho một pipeline Bash; nếu cần giữ **mã lỗi gốc**, quyết định chọn `exit "$build_status"` hay `exit "$tee_status"` theo precedence đã được tài liệu hóa. Không mặc định exit 1 luôn phù hợp với callers cần các codes cụ thể.

### Giới hạn

Nếu output chứa secrets, `tee build.log` tạo thêm bản sao cần bảo vệ. Và vì đã `2>&1`, log không còn phân biệt remote/original stdout và stderr.

## 51. Tình huống D: `grep -q` không tìm thấy là expected

Một health check chờ pattern:

~~~bash
grep -q 'READY' status.txt
~~~

Status 1 thường có nghĩa **không match**, còn status 2 thường gợi ý lỗi xử lý (GNU grep). Nếu script dừng toàn job ở status 1, nó có thể làm fail một trạng thái nghiệp vụ “chưa sẵn sàng” được cho phép.

### Phân loại đúng

~~~bash
if grep -q 'READY' status.txt; then
    printf 'ready\n'
else
    code=$?
    if (( code == 1 )); then
        printf 'not ready\n'
    else
        printf 'grep failed: %s\n' "$code" >&2
        exit "$code"
    fi
fi
~~~

**Đừng thay mọi grep nonzero bằng thành công.** Nếu file không đọc được, đó là lỗi riêng cần báo.

## 52. Tình huống E: PowerShell `$LASTEXITCODE` còn giá trị cũ

**Bằng chứng:** Một native command từng trả 3. Sau đó gọi `Get-Item` để đọc file và gặp lỗi, nhưng `$LASTEXITCODE` vẫn có thể là 3.

### Giải thích

`Get-Item` là cmdlet PowerShell, không phải native executable cập nhật `$LASTEXITCODE`. Nếu bạn lấy giá trị đó làm status của `Get-Item`, bạn đang gán nguồn lỗi sai.

### Cách xử lý

- Với native executable: capture `$LASTEXITCODE` sau invocation và xem error stream.
- Với cmdlet: dùng `-ErrorAction Stop` cùng `try/catch` cho lỗi cần chặn, hoặc kiểm tra `$?` ngay.
- Với pipeline phức tạp: xét toàn bộ records/stages, không lấy một biến trạng thái cũ.
- Luôn ghi rõ **tên nguồn của status**.

### Một bẫy khác

Nếu bạn lưu `$?` sau khi chạy thêm `Write-Output`, giá trị có thể phản ánh `Write-Output` chứ không phải command được chẩn đoán.

## 53. Tình huống F: Python không spawn được khác app trả 127

**Tình huống 1:** `subprocess.run(["missing-command"])` raise `FileNotFoundError` trước khi có process hoàn thành.

**Tình huống 2:** Một executable hợp lệ đã được launch và chủ động trả exit status 127.

Hai kết quả khác nhau:

- Trường hợp 1 thuộc **process creation**: PATH, executable path, permission hoặc OS error.
- Trường hợp 2 thuộc **application exit status**: phải đọc stdout/stderr và contract của executable đó.

### Cách xử lý trong Python

~~~python
import subprocess

try:
    result = subprocess.run(
        ["tool", "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
except OSError as exc:
    print("spawn failed:", type(exc).__name__)
else:
    print("exit:", result.returncode)
    print("stdout:", repr(result.stdout))
    print("stderr:", repr(result.stderr))
~~~

Chỉ in output khi không chứa dữ liệu nhạy cảm; với production errors, dùng redaction/sanitization.

## 54. Tình huống G: SSH trả 255, remote output không rõ

~~~text
stdout: (empty)
stderr: ssh: connect to host ... port 22: Connection timed out
exit: 255
~~~

Đây gợi ý lỗi **SSH transport/client**: remote application có thể chưa từng chạy. Không bắt đầu bằng việc sửa application logic khi lỗi nằm ở connection setup.

### Quy trình

1. Xác minh target/port và network policy bằng công cụ được phép.
2. Kiểm tra SSH client stderr và trust/auth status.
3. Xem server logs nếu có quyền.
4. Khi transport thành công mới xét remote command stderr/stdout/status.

**Ngoại lệ:** Một remote application đã được thực thi có thể chủ động trả numeric status 255. Chỉ một số 255 không đủ phân biệt hai trường hợp.

## 55. Tình huống H: status 137 không tự chứng minh OOM

CI job/container exit 137 và không có stack trace. Code này có thể liên quan SIGKILL trên Linux, **nhưng nguồn signal** có thể là OOM, cancellation, timeout escalation, admin action hoặc policy khác.

### Chẩn đoán

Kiểm tra runner/container termination reason, `OOMKilled` metadata, kernel/runtime events và memory metrics tại đúng thời điểm.

### Retry

Không retry vô hạn một memory exhaustion deterministic, cũng không tự cho mọi lần exit 137 là retryable. Với tác vụ có side effects, cần kiểm tra external state và idempotency trước.

## 56. Tình huống I: JSON hợp lệ trên stdout nhưng CI báo thất bại

~~~text
stdout: {"success":true,"items":3}
stderr: post-processing validation failed
exit: 4
~~~

Một parser chỉ đọc JSON có thể kết luận thành công, nhưng output có thể là **kết quả trung gian**, trong khi bước validation cuối chưa đạt.

### Cần xác minh

- JSON là partial hay final result?
- App contract coi exit 4 là gì?
- Stderr thuộc process chính hay task wrapper?
- Artifact có được publish sau validation không?
- Một post-processing step khác có status riêng không?

**Sửa:** Tách data generation và final validation thành stages với status rõ. Downstream không được đánh giá toàn invocation chỉ từ field `success` nếu exit status/policy yêu cầu cả post-validation.

## 57. Tình huống J: log hiển thị stderr trước stdout

Application tạo sự kiện “started” rồi “failed” nhưng collector hiển thị “failed” trước “started”.

### Khả năng

Stdout và stderr có buffering khác nhau; collector giữ hai queues rồi merge theo thời điểm nhận thay vì thời điểm phát sinh.

### Cách cải thiện

- Gắn timestamps/sequence IDs tại nguồn, kèm process/step identifiers.
- Nếu collector hỗ trợ, giữ stream tags.
- Không gộp streams nếu downstream cần phân loại.
- Khi metadata đã mất, ghi rõ không thể khôi phục thứ tự tuyệt đối.
- Không ép PTY hoặc thêm `head` vào pipeline chỉ để “log dễ nhìn”, vì có thể thay status và buffering.

## 58. Phòng lab an toàn: thu ba kết quả của một command

Ví dụ Bash chỉ dùng **lệnh giả lập** trả status 7 và tạo hai files trong thư mục tạm của chính người học. Không dùng mạng hoặc truy cập dữ liệu hệ thống.

~~~bash
#!/usr/bin/env bash
set -u

lab_dir=$(mktemp -d) || exit 1

cleanup() {
    rm -f -- "$lab_dir/out.txt" "$lab_dir/err.txt"
    rmdir -- "$lab_dir"
}
trap cleanup EXIT

if bash -c '
    printf "result=partial\n"
    printf "warning: source B unavailable\n" >&2
    exit 7
' >"$lab_dir/out.txt" 2>"$lab_dir/err.txt"
then
    command_status=0
else
    command_status=$?
fi

printf 'command status=%s\n' "$command_status"
printf '\n=== stdout ===\n'
cat -- "$lab_dir/out.txt"
printf '\n=== stderr ===\n'
cat -- "$lab_dir/err.txt"
~~~

### Dự đoán

- Child command trả **7**.
- Stdout chứa `result=partial`.
- Stderr chứa `warning: source B unavailable`.
- Lab shell vẫn có thể tự trả 0 ở cuối vì lệnh `cat` cuối thành công; nếu CI phải fail theo child, phải trả lại `command_status` sau khi xử lý log.
- Mẫu dùng `mktemp`/`rm`/`rmdir` theo Unix-like tools; có thể khác khi temporary filesystem có policy riêng.

### Thử mở rộng

Đổi child thành `exit 0` và `exit 3`, đổi warning từ stderr sang stdout; so sánh output text và exit status. Chỉ dùng dummy values, không chèn secrets vào temporary files.

## 59. Bài tập thực hành có đáp án

Bộ bài tập sử dụng tình huống giả lập hoặc lệnh quan sát an toàn. Không chạy remote commands ở host chưa được cấp phép, không ghi đè artifacts production hoặc in secrets ra logs. Có thể phân tích trên giấy khi thiếu Bash/PowerShell/Python/Node trong môi trường học.

### Bài 1 — Bộ ba cần đọc

**Câu hỏi:** Ba kết quả tối thiểu để đánh giá một lần chạy process là gì?

**Đáp án:** Stdout, stderr và termination/exit status, kèm command context. Không có riêng một stream nào chứng minh toàn invocation thành công.

### Bài 2 — Stderr có cảnh báo

**Tình huống:** Stdout có `done`, stderr có `warning`, exit 0. Có thể coi là thành công không?

**Đáp án:** Có thể theo contract của command; stderr không tự là fatal error. Cần xem warning policy và validate output.

### Bài 3 — Stdout có dữ liệu nhưng exit 7

**Câu hỏi:** Có được publish output ngay không?

**Đáp án:** Không nếu contract yêu cầu status 0/full output. Phải xác định partial results và validate artifact trước khi publish.

### Bài 4 — Redirect streams

**Yêu cầu:** Trong Bash, ghi stdout vào `out.txt` và stderr vào `err.txt`.

**Đáp án:**

~~~bash
some-command >out.txt 2>err.txt
~~~

Tránh ghi đè file có dữ liệu quan trọng khi chưa được phép.

### Bài 5 — Redirection order

**Câu hỏi:** `command >all 2>&1` và `command 2>&1 >out` có tương đương không?

**Đáp án:** Không. Redirects áp từ trái sang phải; lệnh sau có thể để stderr tới đích stdout cũ.

### Bài 6 — `/dev/null`

**Câu hỏi:** `command >/dev/null` có tắt stderr không?

**Đáp án:** Không; nó bỏ stdout. Muốn bỏ cả hai trên Unix-like có thể dùng `>/dev/null 2>&1`, nhưng khi chẩn đoán không nên bỏ diagnostics.

### Bài 7 — Capture `$?`

**Tình huống:** Sau `build`, chạy `echo done` rồi mới đọc `$?`. Status đó của ai?

**Đáp án:** Thường của `echo`. Capture ngay sau `build` hoặc dùng `if build; then ... else ... fi`.

### Bài 8 — Exit 126/127

**Câu hỏi:** POSIX-like shells thường dùng 126/127 cho gì?

**Đáp án:** 126 thường command có path nhưng không invoke được, 127 thường command not found. Application vẫn có thể trả cùng mã; cần stderr/ngữ cảnh.

### Bài 9 — `grep` không match

**Tình huống:** `grep -q READY status.txt` trả 1. Có luôn là lỗi hạ tầng không?

**Đáp án:** Không. Grep thường dùng 1 là “không match”; phải phân biệt với status báo lỗi và hợp đồng nghiệp vụ.

### Bài 10 — `diff` trả 1

**Câu hỏi:** `diff fileA fileB` trả 1 trong nhiều implementations có nghĩa gì?

**Đáp án:** Hai files khác nhau. Không tự coi đó là command crash nếu mục đích là phát hiện sự khác nhau.

### Bài 11 — PIPESTATUS

**Yêu cầu:** Trong Bash, lấy status hai stages của pipeline ngay sau khi chạy.

**Đáp án:**

~~~bash
stage-a | stage-b
stages=( "${PIPESTATUS[@]}" )
~~~

Đọc `stages[0]` và `stages[1]`; không chạy lệnh debug chen giữa pipeline và copy array.

### Bài 12 — `pipefail`

**Câu hỏi:** `pipefail` luôn trả status stage đầu tiên thất bại không?

**Đáp án:** Không. Trong Bash, nó trả nonzero status của stage bên phải nhất đã thất bại, hoặc 0 nếu tất cả thành công.

### Bài 13 — `tee`

**Tình huống:** `build | tee build.log` trả 0 trong khi build fail. Vì sao?

**Đáp án:** Pipeline mặc định có thể phản ánh status `tee` cuối. Dùng `PIPESTATUS` hoặc `pipefail` và xét logger failure riêng.

### Bài 14 — `head`/SIGPIPE

**Câu hỏi:** Vì sao `producer | head -n 1` đôi khi báo SIGPIPE?

**Đáp án:** `head` đóng đầu đọc sau khi đủ output, producer còn ghi nên gặp broken pipe. Tùy workload, có thể là expected hoặc lỗi cần xử lý.

### Bài 15 — `set -e`

**Câu hỏi:** `set -e` có bảo đảm tự giải quyết mọi nonzero status đúng nghiệp vụ không?

**Đáp án:** Không. Nó có các ngoại lệ theo shell context; một số status 1 là expected và pipeline stages có thể bị che.

### Bài 16 — `|| true`

**Câu hỏi:** `deploy || true` có thể làm gì sai?

**Đáp án:** Che nonzero status từ deploy, khiến pipeline có thể báo xanh dù deploy không đạt. Chỉ chấp nhận statuses cụ thể theo contract.

### Bài 17 — Command substitution

**Tình huống:** `local result=$(some-command)` làm mất error status. Vì sao?

**Đáp án:** Built-in `local` có thể che status của substitution. Khai báo `local result` riêng rồi assignment, kiểm tra status ngay.

### Bài 18 — PowerShell hai status variables

**Câu hỏi:** `$?` và `$LASTEXITCODE` có cùng mục đích không?

**Đáp án:** Không. `$?` phản ánh PowerShell operation gần nhất; `$LASTEXITCODE` thường là exit code của native executable cuối và không được update bởi mọi cmdlet.

### Bài 19 — Cmdlet và `LASTEXITCODE`

**Tình huống:** `Get-Item` lỗi, `$LASTEXITCODE` vẫn là 0 từ native command trước. Kết luận `Get-Item` thành công được không?

**Đáp án:** Không. Dùng `$?` tức thời, error record hoặc `-ErrorAction Stop`/`try/catch` theo cmdlet contract.

### Bài 20 — Non-terminating error

**Câu hỏi:** Vì sao `try/catch` không nhất thiết bắt lỗi từ một cmdlet?

**Đáp án:** Cmdlet có thể ghi non-terminating error rồi tiếp tục. Dùng `-ErrorAction Stop` cho operation bắt buộc khi cmdlet hỗ trợ.

### Bài 21 — `Write-Warning`

**Câu hỏi:** `Write-Warning` có luôn làm PowerShell exit nonzero không?

**Đáp án:** Không. Warning stream khác error/exit status; cần policy riêng nếu muốn warnings-as-errors.

### Bài 22 — `$Error` history

**Câu hỏi:** `$Error.Count -gt 0` có chứng minh command vừa chạy thất bại không?

**Đáp án:** Không. `$Error` có thể chứa historical errors. Đánh giá đúng invocation và records của nó.

### Bài 23 — CMD `if errorlevel`

**Câu hỏi:** Trong CMD, `if errorlevel 1` kiểm tra bằng 1 hay lớn hơn hoặc bằng 1?

**Đáp án:** `>=1` theo CMD semantics. Đừng coi là phép so sánh chính xác bằng 1.

### Bài 24 — CMD percent expansion

**Tình huống:** `%ERRORLEVEL%` trong block `(...)` cho giá trị cũ. Vì sao?

**Đáp án:** CMD có percent expansion tại parse time cho parenthesized blocks. Cần tổ chức lại control flow hoặc capture theo CMD rules đúng thời điểm.

### Bài 25 — Python `CompletedProcess`

**Yêu cầu:** Trong Python, cho biết ba thuộc tính lấy output và status khi `capture_output=True`.

**Đáp án:** `result.stdout`, `result.stderr` và `result.returncode`.

### Bài 26 — Python spawn error

**Tình huống:** `subprocess.run(["no-such-tool"])` raise `FileNotFoundError`. Có phải child đã chạy và trả 127 không?

**Đáp án:** Không. Đây là lỗi tạo process, chưa có `CompletedProcess.returncode` cho invocation thành công.

### Bài 27 — Python `check=True`

**Câu hỏi:** `check=True` làm gì khi child hoàn tất với nonzero status?

**Đáp án:** Raise `subprocess.CalledProcessError`, có metadata về status và captured output nếu đã thu streams.

### Bài 28 — Python timeout

**Tình huống:** `subprocess.run(..., timeout=5)` raise `TimeoutExpired`. Có thể nói app tự exit 5 không?

**Đáp án:** Không. Timeout thuộc orchestrator; child có thể bị kill và đã có partial side effects.

### Bài 29 — Python binary output

**Câu hỏi:** Vì sao `text=True` có thể không phù hợp với binary stdout?

**Đáp án:** Nó decode output thành text theo encoding. Với binary data cần bytes streams và không trộn với diagnostics.

### Bài 30 — Node `spawnSync`

**Yêu cầu:** Nêu bốn thuộc tính phân biệt kết quả spawnSync.

**Đáp án:** `status` (exit), `signal` (termination signal), `error` (spawn/sync failure) và `stdout`/`stderr` (streams).

### Bài 31 — Node `close`

**Câu hỏi:** Vì sao `close` event có thể phù hợp hơn `exit` event để xử lý toàn bộ captured streams?

**Đáp án:** `close` xuất hiện sau khi child kết thúc và stdio streams đóng theo API, trong khi `exit` có thể đến trước khi streams đóng hết.

### Bài 32 — SSH status 255

**Câu hỏi:** Exit 255 của SSH có chắc là lỗi network không?

**Đáp án:** Không. OpenSSH client thường dùng 255 cho errors, nhưng remote command cũng có thể trả cùng status; cần stderr/context và evidence remote.

### Bài 33 — SSH PTY stderr

**Câu hỏi:** `ssh -tt` có thể làm remote stdout và stderr gộp cùng stream không?

**Đáp án:** Có, khi remote app ghi cả hai vào PTY slave. Local redirection không thể tách lại nguồn gốc từng byte sau khi đã gộp.

### Bài 34 — CI `continue-on-error`

**Tình huống:** Một GitHub Actions step có original outcome failure nhưng conclusion được coi success. Vì sao?

**Đáp án:** Có thể được cấu hình `continue-on-error`. Phải xem đúng provider fields và command exit status gốc.

### Bài 35 — Docker logs vs exec

**Câu hỏi:** `docker logs` có chứng minh một `docker exec` child chạy thành công không?

**Đáp án:** Không. Main container log collection và exec process invocation khác nguồn; phải capture exec streams/status.

### Bài 36 — Kubernetes logs vs exec

**Câu hỏi:** `kubectl exec` trả 0 có chứng minh main app trong pod healthy không?

**Đáp án:** Không. Exec command và container main process có lifecycle khác; cần probes/status/events/logs phù hợp.

### Bài 37 — Status 137

**Tình huống:** Container exit 137. Có thể khẳng định OOM không?

**Đáp án:** Không. Có thể liên quan SIGKILL nhưng phải kiểm tra OOMKilled flag, runtime events, memory metrics và cancellation timeline.

### Bài 38 — Ordering của logs

**Câu hỏi:** Vì sao stderr “failed” có thể xuất hiện trước stdout “started” dù application viết ngược lại?

**Đáp án:** Buffering/collector queues/scheduling có thể đổi thứ tự hiển thị. Cần timestamp/event sequence từ nguồn.

### Bài 39 — Partial artifact

**Tình huống:** File output đã tồn tại nhưng command trả exit 4. Có nên upload artifact ngay?

**Đáp án:** Không nếu contract yêu cầu hoàn tất. Xác minh status, schema, completeness và publish atomically khi phù hợp.

### Bài 40 — Checklist bằng chứng

**Yêu cầu:** Nêu ít nhất bảy dữ kiện để điều tra command fail trong CI.

**Đáp án:** Tool/version, exact invocation đã che secrets, OS/shell/cwd, process có khởi chạy không, stdout và stderr phân nguồn, termination status/signal/timeout, pipeline stage statuses, runner/wrapper outcome, input/output schema, resource/side effects, logs/events theo timestamp. Không đoán nguyên nhân từ một dòng error text.

## 60. Checklist đọc stdout, stderr và mã thoát cùng nhau

- [ ] Tôi phân biệt stdin, stdout, stderr và exit status của process.
- [ ] Tôi không suy thành công chỉ vì stdout có dữ liệu.
- [ ] Tôi không suy thất bại chỉ vì stderr có nội dung.
- [ ] Tôi biết exit status phải diễn giải theo tool contract.
- [ ] Tôi phân biệt status 0 với dữ liệu đúng schema/đủ completeness.
- [ ] Tôi biết một command có thể fail mà không in gì.
- [ ] Tôi phân biệt warning, expected nonzero và fatal failure.
- [ ] Tôi kiểm tra `grep`/`diff` status theo tài liệu, không áp một rule chung.
- [ ] Tôi phân biệt stdout (fd 1), stderr (fd 2) và stdin (fd 0).
- [ ] Tôi biết `>` và `2>` redirect hai streams khác nhau trong Bash.
- [ ] Tôi hiểu thứ tự của `>file 2>&1` khác `2>&1 >file`.
- [ ] Tôi không trộn stdout/stderr nếu downstream cần phân loại.
- [ ] Tôi không bỏ cả hai streams vào `/dev/null` khi chưa nắm lỗi.
- [ ] Tôi lưu `$?` ngay sau command, không chèn lệnh debug.
- [ ] Tôi phân biệt exit status của child với status của wrapper/caller.
- [ ] Tôi kiểm tra command được spawn thành công chưa trước khi đọc exit code.
- [ ] Tôi không lấy status của `tee` thay cho stage build.
- [ ] Tôi biết `PIPESTATUS` của Bash cần copy ngay sau pipeline.
- [ ] Tôi hiểu `pipefail` chọn nonzero ở stage bên phải nhất thất bại.
- [ ] Tôi không mặc định `pipefail` portable cho mọi POSIX `sh`.
- [ ] Tôi biết `head`/downstream close có thể làm producer nhận SIGPIPE.
- [ ] Tôi hiểu `set -e` có ngoại lệ và không thay business error contract.
- [ ] Tôi không dùng `|| true` vô điều kiện trên operation quan trọng.
- [ ] Tôi không để `local var=$(cmd)` vô ý che substitution failure.
- [ ] Tôi phân biệt PowerShell success/error/warning/information streams.
- [ ] Tôi lưu PowerShell `$?` ngay sau đúng operation.
- [ ] Tôi biết `$LASTEXITCODE` thường dành cho native process, không mọi cmdlet.
- [ ] Tôi phân biệt terminating và non-terminating PowerShell errors.
- [ ] Tôi dùng `-ErrorAction Stop`/`try/catch` khi cmdlet operation bắt buộc.
- [ ] Tôi không coi `$Error.Count > 0` là lỗi của command vừa chạy.
- [ ] Tôi không coi `Write-Warning` tự làm PowerShell exit nonzero.
- [ ] Tôi kiểm tra PowerShell version khi dựa native stream behavior.
- [ ] Tôi biết CMD `if errorlevel N` thường mang nghĩa status >= N.
- [ ] Tôi tránh percent-expansion stale values trong CMD blocks.
- [ ] Tôi thu Python `stdout`, `stderr`, `returncode` đúng invocation.
- [ ] Tôi phân biệt `OSError` khi spawn và `CalledProcessError` khi child fail.
- [ ] Tôi không coi Python `TimeoutExpired` là exit code ứng dụng.
- [ ] Tôi không decode binary stdout như text theo mặc định.
- [ ] Tôi dùng argv list thay vì nối untrusted input vào `shell=True`.
- [ ] Tôi đọc Node `status`, `signal`, `error` và output streams riêng.
- [ ] Tôi hiểu `close` của Node gắn với kết thúc stdio streams.
- [ ] Tôi có streaming/backpressure và output size limits khi output lớn.
- [ ] Tôi phân biệt SSH client/transport errors với remote command failures.
- [ ] Tôi không coi SSH status 255 tự chứng minh lỗi network.
- [ ] Tôi hiểu remote stderr có thể bị gộp khi SSH cấp PTY.
- [ ] Tôi không dùng PTY cho machine-readable output nếu không cần.
- [ ] Tôi phân biệt CI step outcome/conclusion và native process status.
- [ ] Tôi kiểm tra provider/task wrapper policy như fail-on-stderr.
- [ ] Tôi xác định đúng runner, shell, process và job khi đọc CI log.
- [ ] Tôi không dùng `docker logs` để suy status mọi `docker exec` process.
- [ ] Tôi phân biệt Kubernetes exec, container logs và main workload lifecycle.
- [ ] Tôi không kết luận OOM chỉ từ status 137.
- [ ] Tôi kiểm tra signal, timeout và supervisor cancellation events.
- [ ] Tôi hiểu timeout wrapper status khác application status.
- [ ] Tôi biết retry có thể lặp lại partial side effects.
- [ ] Tôi áp idempotency, backoff và retry budgets khi phù hợp.
- [ ] Tôi hiểu buffering và collector có thể đảo thứ tự hiển thị hai streams.
- [ ] Tôi dùng timestamps/correlation IDs ở nguồn khi cần timeline.
- [ ] Tôi biết ANSI/CRLF/control bytes có thể làm parser đọc sai.
- [ ] Tôi không xem regex chữ ERROR như điều kiện fail duy nhất.
- [ ] Tôi validate stdout schema và số lượng/trạng thái kết quả.
- [ ] Tôi không publish output file chỉ vì nó tồn tại.
- [ ] Tôi xử lý partial artifacts với validation và publish policy.
- [ ] Tôi không làm logging thay đổi status/timing nếu tránh được.
- [ ] Tôi không dump `env`, full args hoặc secrets trong debug logs.
- [ ] Tôi không tin tuyệt đối masking của CI cho mọi biến thể secret.
- [ ] Tôi bảo vệ logs bằng redaction, IAM và retention.
- [ ] Tôi không render raw untrusted terminal escape sequences vô điều kiện.
- [ ] Tôi phân loại lỗi theo launch/termination/wrapper/application/resource.
- [ ] Tôi lấy stdout, stderr và status của đúng command, không phải command kế tiếp.
- [ ] Tôi xác định bước gây thất bại thay vì chỉ đọc dòng cuối CI log.
- [ ] Tôi có thể giải thích quyết định tiếp tục/retry/fail theo application contract.

## 61. Ghi nhớ

**Stdout, stderr và mã thoát là ba tín hiệu khác nhau.** Stdout thường dành cho dữ liệu chuẩn, stderr thường dành cho diagnostics, còn termination status do process/launcher trả về theo contract. Một process có thể in dữ liệu rồi thất bại; có thể in warnings trên stderr rồi trả 0; hoặc trả nonzero mà không in gì. Vì vậy không đánh giá thành công chỉ từ việc **có output**, **có chữ ERROR** hay **có stderr**. Cần đọc cả ba, cùng command, input, tool/version, shell, cwd và trạng thái các tài nguyên được tạo.

**Shell có thể biến đổi những kết quả bạn quan sát.** Trong Bash, `>` và `2>` tách streams, còn `2>&1` gộp và phụ thuộc thứ tự redirection. Pipeline mặc định thường lấy status command cuối; `PIPESTATUS` và `pipefail` giúp nhìn đúng từng stage, đặc biệt khi đi qua `tee`. `$?` phải được lưu ngay sau command; `set -e` có exceptions, `|| true` có thể che lỗi và `head` có thể gây SIGPIPE. Khi xử lý partial output, phải kiểm tra completion/status và validation trước khi publish.

**PowerShell, CMD, Python và Node có error models riêng.** PowerShell có object/error/warning streams, `$?` và `$LASTEXITCODE` khác nhau; cmdlet non-terminating errors không tự throw như bạn mong khi dùng `try/catch`. CMD có `ERRORLEVEL` và parse-time expansion. Python `subprocess` phân biệt spawn error, return code, captured streams, timeout và signal; Node `child_process` phân biệt `status`, `signal`, `error`, `exit` và `close`. Đừng dùng một numeric code duy nhất để suy cùng nguyên nhân trên mọi runtime.

**CI/SSH/container có nhiều lớp wrapper.** Một nonzero status có thể đến từ command, shell step, SSH client, Docker/Kubernetes exec, runner policy hoặc timeout supervisor. SSH PTY có thể gộp streams; CI log viewer có thể ghép stdout/stderr và hiển thị lệch thứ tự vì buffering. Status 137 có thể gợi SIGKILL nhưng **không chứng minh OOM**. Khi retry, phải xét side effects và idempotency thay vì lặp vô hạn chỉ vì không thấy output.

**Quy trình bền vững:** Xác định đúng invocation; kiểm tra process đã launch chưa; phân biệt normal exit/signal/timeout; capture stdout, stderr và status từ **đúng nguồn**; kiểm tra pipeline stages/wrapper; xác minh output schema và side effects; rồi quyết định tiếp tục/fail/retry theo contract đã xác định. Ghi log có kiểm soát, redaction secrets, giữ stream identity nếu cần và không để chính công cụ debug làm thay đổi lỗi bạn đang điều tra. Như vậy việc chẩn đoán shell automation sẽ rõ ràng, tái hiện được và an toàn hơn.



