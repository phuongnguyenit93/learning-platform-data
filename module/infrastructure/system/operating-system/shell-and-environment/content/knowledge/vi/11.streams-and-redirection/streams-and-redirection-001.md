# stdin, stdout, stderr và mã thoát

## 1. Bốn khái niệm cần phân biệt

Khi chạy một lệnh, chương trình có thể **nhận dữ liệu đầu vào**, **xuất kết quả**, **ghi thông báo lỗi** và **báo trạng thái hoàn thành**. Bốn nhu cầu này liên quan nhưng không phải cùng một loại thông tin:

- **stdin** (*standard input*): luồng đầu vào chuẩn, thường nhận từ bàn phím, tệp hoặc pipeline.
- **stdout** (*standard output*): luồng đầu ra chuẩn, thường dành cho dữ liệu kết quả.
- **stderr** (*standard error*): luồng lỗi chuẩn, thường dành cho thông báo lỗi hoặc chẩn đoán.
- **Mã thoát** (*exit status/exit code*): trạng thái do chương trình trả về khi kết thúc, **không phải một dòng văn bản tự động ghi ra stdout hay stderr**.

Bài học thuộc chương **Luồng và chuyển hướng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Hiểu các luồng và mã thoát giúp kết nối kỹ năng shell, đường dẫn, quoting, biến môi trường, pipeline, kiểm soát tiến trình và viết script Bash/PowerShell có thể kiểm tra kết quả, xử lý lỗi và tự động hóa an toàn.

Ví dụ một công cụ lọc nhật ký: nó có thể đọc văn bản từ stdin, in các dòng khớp ra stdout, ghi lỗi truy cập ra stderr và trả mã khác 0 nếu không thể hoàn thành công việc. Trên terminal tương tác, stdout và stderr có thể cùng hiển thị một nơi; điều đó **không có nghĩa chúng là cùng một luồng**.

```mermaid
flowchart LR
    IN["Bàn phím, tệp hoặc pipeline"] -->|"stdin / FD 0"| P["Chương trình"]
    P -->|"stdout / FD 1"| OUT["Terminal, tệp hoặc pipeline"]
    P -->|"stderr / FD 2"| ERR["Terminal hoặc log lỗi"]
    P -.->|"mã thoát"| SH["Shell gọi kiểm tra trạng thái"]
```

Đối với Bash/Unix, hình trên mô tả ba *file descriptor* chuẩn. PowerShell có thêm các luồng thông điệp nội bộ và mô hình pipeline đối tượng, sẽ được phân biệt ở phần sau.

## 2. File descriptor 0, 1, 2: đích có thể thay đổi

| FD | Tên | Hướng đối với chương trình | Đích hoặc nguồn thông dụng |
| --- | --- | --- | --- |
| 0 | stdin | Đọc | Terminal, tệp, pipe |
| 1 | stdout | Ghi | Terminal, tệp, pipe |
| 2 | stderr | Ghi | Terminal, tệp hoặc nơi thu thập log |

**File descriptor (FD)** là tham chiếu tới một tài nguyên/luồng đang mở, không phải lúc nào cũng là tệp trên đĩa. Shell có thể thay đổi nơi các FD trỏ tới khi chạy lệnh mà không cần sửa mã chương trình.

Một quy ước vận hành hữu ích:

1. Kết quả mà chương trình sau phải đọc → stdout.
2. Thông báo lỗi, cảnh báo và chẩn đoán → stderr.
3. Thành công/thất bại hoặc tình huống đặc biệt → mã thoát theo giao diện của chương trình.

Không phải mọi chương trình tuân theo quy ước này hoàn toàn. Một số lệnh dùng stderr cho tiến độ, và không phải mọi mã khác 0 đều có nghĩa là lỗi hệ thống. Hãy xem tài liệu của công cụ thực tế.

## 3. Bash: in kết quả, in lỗi và quan sát mã thoát

Builtin `printf` mặc định ghi stdout:

```bash
printf 'DATA: %s\n' 'ready'
```

Để chuyển thông báo sang stderr:

```bash
printf 'ERROR: khong co dau vao\n' >&2
```

Ở đây `>&2` chuyển stdout của **lệnh printf này** sang đích FD 2 đang trỏ. Nó không thay đổi nội dung chuỗi mà thay đổi **kênh được ghi**.

Ví dụ Bash con xuất dữ liệu, lỗi và mã thoát riêng:

```bash
bash -c 'printf "DATA\n"; printf "DIAGNOSTIC\n" >&2; exit 7'
status=$?
printf 'Ma thoat: %s\n' "$status"
```

Lệnh con in `DATA` qua stdout, `DIAGNOSTIC` qua stderr và thoát với mã `7`. Shell cha đọc trạng thái qua `$?` ngay sau khi lệnh hoàn thành. Tùy buffering và cách terminal thu thập hai luồng, **thứ tự hiển thị giữa stdout và stderr không luôn được bảo đảm** dù câu lệnh được viết tuần tự.

Đừng dùng câu hỏi “có dòng đỏ trên màn hình không?” để quyết định lệnh đã thất bại. Có công cụ in cảnh báo nhưng trả mã 0; có chương trình thoát lỗi mà không in bất cứ thông báo nào.

## 4. Đọc stdin trong Bash

### 4.1. Đọc một dòng

```bash
if IFS= read -r line; then
    printf 'Nhan duoc: <%s>\n' "$line"
else
    printf 'Khong nhan duoc dong ket thuc bang newline\n' >&2
fi
```

- `read -r` tránh việc dấu gạch chéo ngược trong dữ liệu bị `read` diễn giải đặc biệt.
- `IFS=` giữ khoảng trắng đầu/cuối khi đọc nguyên một dòng.
- `read` có thể trả trạng thái khác 0 nếu gặp EOF trước newline, **kể cả khi đã đọc được một số ký tự**. Đừng tự động coi mọi trạng thái khác 0 của `read` là lỗi đọc đĩa.

Đọc nhiều dòng từ stdin:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf 'Dong: <%s>\n' "$line"
done
```

Điều kiện phụ `[[ -n $line ]]` giúp xử lý dòng cuối **có dữ liệu nhưng không kết thúc bằng newline**. Đây là ví dụ xử lý văn bản theo dòng, không phải bộ đọc dữ liệu nhị phân có thể giữ nguyên byte NUL.

### 4.2. Tệp đầu vào và pipeline

Giả sử có sẵn tệp `input.txt`:

```bash
cat < 'input.txt'
```

Dấu `<` nối nội dung tệp với FD 0 của lệnh; `cat` ở đây đọc stdin. Nếu tệp không tồn tại hoặc không thể đọc, **thiết lập chuyển hướng có thể thất bại trước khi chương trình bắt đầu**.

Chuyển dữ liệu qua pipe:

```bash
printf 'alpha\nbeta\n' | grep 'alpha'
```

stdout của `printf` trở thành stdin của `grep`. Trong Bash, vòng `while` nằm ở phía nhận của pipeline thường chạy trong môi trường subshell (tùy cấu hình có ngoại lệ như `lastpipe`); thay đổi biến bên trong vòng không nhất thiết tồn tại sau pipeline.

Để xử lý dòng từ tệp mà không tạo pipeline:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf '<%s>\n' "$line"
done < 'input.txt'
```

### 4.3. Here-document và here-string

```bash
cat <<'EOF'
Noi dung nguyen van: $HOME
Dong thu hai
EOF
```

Vì delimiter `'EOF'` được quote, nội dung heredoc không thực hiện các phép mở rộng biến như dạng không quote. Bash còn hỗ trợ `<<<` (here-string):

```bash
read -r label <<< 'demo'
printf 'Label=%s\n' "$label"
```

Here-string là tính năng của Bash và một số shell, **không phải cú pháp POSIX sh chung**. Chọn cú pháp theo shell thực sự chạy script.

## 5. Chuyển hướng stdout và stderr trong Bash

| Cú pháp | Tác dụng thường gặp |
| --- | --- |
| `command > file` | Ghi stdout vào tệp, tạo mới hoặc **cắt ngắn** tệp cũ. |
| `command 1> file` | Tương đương `>` cho FD 1. |
| `command >> file` | Nối thêm stdout vào cuối tệp. |
| `command 2> file` | Chuyển stderr vào tệp, tạo hoặc cắt ngắn. |
| `command 2>> file` | Nối thêm stderr vào tệp. |
| `command < file` | Dùng tệp làm stdin. |
| `command 1>&2` | Chuyển stdout sang đích hiện tại của stderr. |
| `command 2>&1` | Chuyển stderr sang đích hiện tại của stdout. |
| `command > file 2>&1` | Cả stdout và stderr cùng về tệp. |
| `command &> file` | Dạng gộp luồng riêng của Bash; không phổ quát cho mọi shell. |

**Cảnh báo mất dữ liệu:** `>` và `2>` có thể cắt ngắn tệp trước khi chương trình chạy. Ví dụ dưới đây dùng tên tệp mới trong thư mục bài tập; không chạy trên log hoặc dữ liệu quan trọng.

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' \
    > 'stdout-demo.log' 2> 'stderr-demo.log'
```

Kết quả dự kiến: `stdout-demo.log` chứa `OUT`, `stderr-demo.log` chứa `ERR`. Muốn giữ dữ liệu cũ và nối thêm dòng mới:

```bash
printf 'Lan 1\n' > 'append-demo.log'
printf 'Lan 2\n' >> 'append-demo.log'
```

### 5.1. Thứ tự chuyển hướng có ý nghĩa

Hai dòng sau **khác nhau**:

```bash
# Cả hai luồng vào combined.log:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > 'combined.log' 2>&1

# Chỉ stdout vào separate.log; stderr giữ đích stdout cũ:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > 'separate.log'
```

Shell xử lý các toán tử chuyển hướng từ **trái sang phải**. `2>&1` sao chép đích mà FD 1 đang trỏ tới **ngay tại thời điểm gặp nó**. Nó không phải quy tắc gộp luồng bất kể đặt ở đâu.

### 5.2. Chuyển stderr sang `/dev/null`

```bash
# Minh họa cú pháp, chỉ dùng khi đã biết lỗi nào được phép bỏ qua:
# some_tool 2>/dev/null
```

Trên Unix, `/dev/null` loại bỏ dữ liệu ghi vào. Ẩn stderr không biến lệnh lỗi thành thành công; **mã thoát không tự thay đổi**. Việc loại bỏ toàn bộ thông báo lỗi trong CI có thể khiến sự cố khó chẩn đoán; hãy ưu tiên lưu log an toàn thay vì ẩn nó theo thói quen.

## 6. Pipeline chuyển stdout, không tự chuyển stderr

Lệnh dưới đây có **một dòng dữ liệu** trên stdout và **một dòng chẩn đoán** trên stderr:

```bash
bash -c 'printf "MATCH\n"; printf "DIAGNOSTIC\n" >&2' | grep 'MATCH'
```

`grep` nhận dòng `MATCH` qua stdin do pipe nối từ stdout của lệnh đầu. `DIAGNOSTIC` tiếp tục đi qua stderr tới terminal hoặc log, **không tự trở thành đầu vào của grep**.

Nếu chủ đích muốn lọc cả thông báo stderr:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 | grep 'ERR'
```

Với Bash, toán tử `|&` cũng có thể gộp stderr và stdout của công đoạn bên trái vào pipeline:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' |& grep 'ERR'
```

Khi đã gộp, công đoạn nhận dữ liệu không còn phân biệt rõ đâu là kết quả và đâu là lỗi. Điều này phù hợp khi tìm văn bản trong log tổng hợp, **không phù hợp** nếu công đoạn kế tiếp chỉ chấp nhận JSON, CSV hoặc một danh sách đường dẫn sạch.

### 6.1. `tee` vừa hiển thị vừa ghi tệp

```bash
printf 'alpha\nbeta\n' | tee 'tee-demo.log'
```

`tee` đọc stdin rồi sao chép ra stdout và tệp `tee-demo.log`. Mặc định nó không thu thập stderr của công đoạn phía trước, trừ khi đã chuyển stderr vào pipe một cách rõ ràng.

Ví dụ dùng `tee` có thể tạo hoặc ghi đè tệp; trên nhiều phiên bản, `tee -a` dùng để nối thêm. Quan trọng hơn, việc log được ghi thành công **không chứng minh mọi công đoạn pipeline đã thành công**.

## 7. Mã thoát của Bash: `$?`, `exit` và `return`

Trên Bash và nhiều hệ Unix, `0` theo quy ước thường là thành công; các giá trị khác 0 mô tả không thành công **hoặc một trạng thái đặc biệt** do chương trình định nghĩa.

| Thành phần | Ý nghĩa |
| --- | --- |
| `0` | Thường biểu thị thành công. |
| Mã khác 0 | Có thể là lỗi hoặc kết quả đặc biệt; phải xem giao diện chương trình. |
| `$?` | Trạng thái lệnh/pipeline foreground vừa hoàn thành trong shell hiện tại. |
| `exit N` | Kết thúc script/shell với trạng thái `N`. |
| `return N` | Trả trạng thái từ hàm hoặc script được source, trong ngữ cảnh hợp lệ. |
| `126`, `127` | Bash thường dùng khi lệnh tìm thấy nhưng không thể thực thi, hoặc không tìm thấy lệnh. |
| `128 + tín hiệu` | Quy ước thường thấy khi lệnh bị kết thúc bởi tín hiệu, không phải hợp đồng của mọi chương trình. |

Trên hệ thống Unix, trạng thái chương trình được truyền qua cơ chế hệ điều hành thường được quan sát trong phạm vi 0–255; đừng dựa vào việc mã lỗi rất lớn sẽ được giữ nguyên trên mọi nền tảng.

### 7.1. Lưu `$?` **ngay sau** lệnh cần kiểm tra

```bash
bash -c 'exit 7'
status=$?
printf 'Trang thai truoc do: %s\n' "$status"
```

Biến `status` lưu mã 7 từ Bash con. Nếu chạy `printf` trước khi lưu, `$?` sẽ phản ánh chính `printf`:

```bash
false
printf 'Da chay xong\n'
printf 'Trang thai luc nay: %s\n' "$?"
```

Dòng cuối thường in `0`, không phải `1` của `false`. Một lỗi phổ biến là ghi log xong rồi mới kiểm tra `$?` và vô tình làm mất trạng thái lỗi gốc.

### 7.2. `grep` minh họa vì sao phải hiểu từng mã

Với `grep` thông dụng:

| Mã | Ý nghĩa thường gặp |
| --- | --- |
| `0` | Có ít nhất một dòng khớp. |
| `1` | Không có dòng khớp. |
| `2` | Lỗi theo quy ước GNU grep và nhiều bản grep khác; xem tài liệu môi trường đích. |

“Không có dòng khớp” có thể là kết quả nghiệp vụ bình thường, không nhất thiết là sự cố hệ thống. Không viết một thông báo “Hệ thống hỏng” chung cho mọi mã khác 0 khi chương trình có nhiều loại kết quả.

### 7.3. Không dựa hoàn toàn vào văn bản stderr

Một chương trình có thể in cảnh báo ra stderr rồi thoát mã 0; một chương trình khác có thể trả mã khác 0 mà không in gì; hoặc vừa in dữ liệu stdout vừa trả mã lỗi. **Kênh thông báo và mã trạng thái bổ sung cho nhau** chứ không thay thế nhau.

Nếu cần kiểm tra trạng thái mà không lưu thủ công `$?`:

```bash
if grep -q -- 'ERROR' 'input.txt'; then
    printf 'Tim thay dong loi\n'
else
    status=$?
    printf 'Khong khop hoac gap loi, status=%s\n' "$status" >&2
fi
```

Ví dụ yêu cầu tệp `input.txt` tồn tại. Trạng thái được lưu **ngay ở đầu nhánh else**. Nếu viết `if ! grep ...`, toán tử `!` đảo trạng thái, nên phải chú ý trước khi dùng `$?` để phân biệt `grep` trả 1 hay 2.

## 8. Trạng thái pipeline: mặc định, `pipefail` và `PIPESTATUS`

Theo cấu hình mặc định thường gặp của Bash, trạng thái pipeline là trạng thái của **công đoạn cuối cùng**:

```bash
false | true
status=$?
printf 'Pipeline mac dinh: %s\n' "$status"
```

Trong Bash chưa bật `pipefail`, ví dụ thường in `0`, dù `false` phía trước trả mã 1. Pipeline có thể **che lỗi công đoạn đầu** nếu chỉ xem trạng thái chung.

### 8.1. Bật `pipefail` khi muốn phát hiện công đoạn lỗi

```bash
(
    set -o pipefail
    false | true
    status=$?
    printf 'Pipeline co pipefail: %s\n' "$status"
)
```

Với `pipefail`, Bash trả trạng thái của **công đoạn bên phải nhất có mã khác 0**, hoặc 0 nếu tất cả thành công. Ở ví dụ, trạng thái là 1.

Nhóm `( ... )` dùng subshell để không bật `pipefail` lâu dài trong terminal cha. Không áp dụng máy móc tùy chọn Bash này cho mọi shell POSIX: khả năng hỗ trợ khác nhau.

Tùy chọn `set -e` (*errexit*) cũng không thay thế kiểm tra lỗi có chủ đích: hành vi của nó phụ thuộc ngữ cảnh `if`, `while`, danh sách lệnh, pipeline, command substitution và các chế độ shell. Khi cần xử lý các mã có ý nghĩa khác nhau, dùng câu lệnh `if` và nhánh xử lý rõ ràng.

### 8.2. Lấy mã từng công đoạn

Bash cung cấp mảng `PIPESTATUS`:

```bash
true | false | true
statuses=( "${PIPESTATUS[@]}" )
printf 'Trang thai tung cong doan: %s\n' "${statuses[*]}"
```

Kết quả dự kiến là `0 1 0`. Phải sao chép mảng **ngay sau pipeline** vì một lệnh thực thi khác có thể khiến `PIPESTATUS` được cập nhật. `PIPESTATUS` là thông tin chi tiết hơn trạng thái pipeline chung khi cần biết công đoạn nào lỗi.

## 9. Script Bash: phân biệt dòng khớp, không khớp và lỗi đọc

Một tác vụ thực tế là tìm dòng chứa chuỗi `ERROR` trong tệp nhật ký. Thay vì chỉ xét “có văn bản lỗi không”, script có thể phân biệt ba trường hợp: **tìm thấy**, **không thấy**, **lỗi thực thi**.

Lưu thành `check-log.sh`:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
    printf 'Cach dung: %s LOG_FILE\n' "${0##*/}" >&2
    exit 2
fi

log_file=$1
if [[ ! -f $log_file || ! -r $log_file ]]; then
    printf 'Khong the doc tep: %s\n' "$log_file" >&2
    exit 2
fi

if grep -n -- 'ERROR' "$log_file"; then
    printf 'Tim thay dong ERROR\n' >&2
    exit 0
else
    grep_status=$?
    if (( grep_status == 1 )); then
        printf 'Khong co dong nao khop\n' >&2
        exit 1
    fi
    printf 'Grep gap loi, ma=%s\n' "$grep_status" >&2
    exit "$grep_status"
fi
```

Giải thích:

- Kết quả `grep -n` ghi **dòng khớp** lên stdout để có thể đưa vào file hoặc pipeline khác.
- Thông báo trạng thái tìm kiếm ghi stderr; mã thoát thể hiện tình huống.
- Dạng `if grep ...; then ... else ...` giữ nguyên mã của `grep` khi nhảy vào nhánh else. Không dùng `!` rồi mặc định `$?` vẫn là mã gốc của `grep`.
- `grep -n -- ...` chỉ rõ phần còn lại là dữ liệu/đối số theo quy ước công cụ hỗ trợ. `-f` và `-r` trên tệp là kiểm tra ban đầu; trạng thái quyền hoặc tệp có thể thay đổi trước thao tác đọc thật.

Chạy thử với tệp do bạn sở hữu:

```bash
bash ./check-log.sh 'sample.log' > 'matches.log' 2> 'check-errors.log'
status=$?
printf 'Ma thoat: %s\n' "$status"
```

Lưu ý: ví dụ này **tạo hoặc ghi đè** hai tệp `matches.log` và `check-errors.log`. Khi chưa cần lưu, hãy chỉ chạy `bash ./check-log.sh 'sample.log'` rồi đọc `$?` ngay sau lời gọi. Không dùng script minh họa trên dữ liệu nhạy cảm khi chưa xác định rõ nơi ghi log.

## 10. PowerShell: các stream thông điệp và pipeline đối tượng

PowerShell tổ chức dữ liệu và thông báo thành các **PowerShell streams**. Chúng có những điểm tương đồng với ba luồng chuẩn của hệ điều hành, nhưng không phải chỉ là ba file descriptor kiểu Unix:

| Số stream PowerShell | Tên | Cách tạo thông điệp |
| --- | --- | --- |
| 1 | Success/Output | `Write-Output`, đối tượng do cmdlet trả về |
| 2 | Error | `Write-Error`, lỗi từ cmdlet |
| 3 | Warning | `Write-Warning` |
| 4 | Verbose | `Write-Verbose` |
| 5 | Debug | `Write-Debug` |
| 6 | Information (PowerShell 5+) | `Write-Information`; `Write-Host` liên quan information stream trong PowerShell hiện đại |

Các số 3–6 trên đây là **số stream của PowerShell**, không có nghĩa là hệ điều hành mặc định gắn các FD Unix 3–6 tương ứng. Các luồng warning/verbose/debug/information có cơ chế hiển thị và chính sách riêng.

### 10.1. Success stream có thể chứa đối tượng

```powershell
Get-Process |
    Select-Object -First 2 ProcessName, Id
```

Trong PowerShell, `Get-Process` có thể truyền **đối tượng tiến trình** sang `Select-Object`. Văn bản hiển thị trên terminal là cách PowerShell định dạng đối tượng, không nhất thiết là dữ liệu văn bản thô mà cmdlet đầu đã ghi.

```powershell
$processes = Get-Process | Select-Object -First 2
foreach ($process in $processes) {
    Write-Output $process.ProcessName
}
```

Với các cmdlet PowerShell, pipeline thường chuyển **đối tượng**; với ứng dụng native, đầu ra thường liên quan byte/văn bản và cơ chế chuyển đổi theo phiên bản. Vì vậy không được coi toàn bộ pipeline PowerShell là phiên bản tương đương từng byte của pipe Bash.

### 10.2. Lỗi không kết thúc (*non-terminating error*)

```powershell
Write-Output 'DATA'
Write-Error 'Loi minh hoa'
Write-Output 'Script van co the tiep tuc'
```

- `Write-Error` thường phát một **error record không kết thúc**: thông báo xuất hiện ở error stream nhưng các lệnh sau vẫn có thể tiếp tục.

- `throw` tạo lỗi kết thúc. Với các cmdlet có hỗ trợ tham số chung, `-ErrorAction Stop` biến nhiều lỗi không kết thúc thành lỗi kết thúc có thể bắt bằng `try/catch`.

- Không suy rằng “lệnh có thông báo lỗi” đồng nghĩa “toàn bộ script/tiến trình PowerShell đã thoát với mã khác 0”. Cần xem ngữ cảnh, mã thoát và chính sách xử lý lỗi.

### 10.3. Warning, verbose và information không phải dữ liệu kết quả

```powershell
Write-Output 'ket-qua'
Write-Warning 'Thieu tuy chon phu'
Write-Verbose 'Chi tiet chan doan' -Verbose
Write-Information 'Thong tin bo sung' -InformationAction Continue
```

Theo mặc định, thông điệp verbose có thể không hiển thị nếu chưa bật hành vi verbose; ở đây `-Verbose` yêu cầu phát nó. `Write-Information` chịu cơ chế của information stream. `Write-Host` chủ yếu dành cho hiển thị qua host; trong các bản PowerShell hiện đại nó có liên hệ với information stream, nhưng không nên dùng làm kênh truyền dữ liệu máy đọc thay cho `Write-Output`.

## 11. Chuyển hướng stream trong PowerShell

| Toán tử | Tác dụng |
| --- | --- |
| `command > file` | Chuyển success output vào tệp. |
| `command >> file` | Nối thêm success output vào tệp. |
| `command 2> file` | Chuyển error stream vào tệp. |
| `command 3> file` | Chuyển warning stream vào tệp. |
| `command 4> file` | Chuyển verbose stream vào tệp. |
| `command 5> file` | Chuyển debug stream vào tệp. |
| `command 6> file` | Chuyển information stream vào tệp khi có hỗ trợ. |
| `command *> file` | Chuyển các stream PowerShell có thể chuyển hướng vào tệp. |
| `command 2>&1` | Gộp error stream vào success stream của PowerShell. |

Ví dụ:

```powershell
Write-Output 'DATA' > 'ps-output.log'
Write-Error 'ERROR: demo' 2> 'ps-errors.log'
Write-Warning 'WARNING: demo' 3> 'ps-warning.log'
```

Những lệnh trên **tạo hoặc ghi đè** các tệp tương ứng nếu có quyền. Hãy dùng thư mục bài tập, không lấy tên của log đang dùng thật để thử chuyển hướng.

Để khảo sát lỗi từ một cmdlet:

```powershell
Get-Item -LiteralPath './khong-ton-tai.txt' -ErrorAction Continue 2> 'ps-errors.log'
```

Lệnh thường tạo error record nếu tệp không tồn tại; nội dung và định dạng thông báo có thể khác theo phiên bản PowerShell và ngôn ngữ hệ thống.

### 11.1. `2>&1` trong PowerShell không bảo đảm chỉ tạo chuỗi

```powershell
Get-Item -LiteralPath './khong-ton-tai.txt' 2>&1 |
    ForEach-Object { $_.GetType().FullName }
```

Khi gộp các PowerShell stream, lỗi từ cmdlet có thể được biểu diễn bằng **ErrorRecord** hoặc đối tượng liên quan. Không giả định nó chính là văn bản byte-for-byte từ stderr Unix. Với native command, cơ chế xử lý stderr có thể tiếp tục khác giữa các phiên bản PowerShell.

Nếu muốn xuất dữ liệu có định dạng ổn định, hãy chọn bộ chuyển đổi phù hợp, chẳng hạn `ConvertTo-Json` hoặc `Export-Csv` đối với đối tượng, thay vì trông chờ cách định dạng mặc định trên màn hình.

### 11.2. Khác biệt encoding và đầu ra native theo phiên bản

Trong **Windows PowerShell 5.1**, nhiều thao tác chuyển hướng văn bản thường tạo tệp với encoding UTF-16LE; **PowerShell 7** thường dùng UTF-8 không BOM. Từ **PowerShell 7.4**, chuyển stdout của native command bằng `>`/`>>` có khả năng bảo toàn luồng byte theo cơ chế mới thay vì chuyển qua biểu diễn văn bản như một số phiên bản trước.

Hệ quả: cùng một câu lệnh và cùng nội dung hiển thị, **byte trong tệp log có thể khác nhau**. Khi viết pipeline cần đầu ra byte chính xác hoặc dùng chung giữa Windows/Linux, hãy xác định phiên bản PowerShell, kiểu nguồn dữ liệu và yêu cầu encoding trước khi xử lý.

### 11.3. Khác biệt giữa viết cho terminal và trả dữ liệu

PowerShell khuyến khích phân biệt:

- **Đối tượng trả ra** từ cmdlet/script qua success stream để công đoạn khác xử lý.
- **Lỗi** qua error stream và cơ chế ngoại lệ.
- **Thông tin vận hành** qua warning, verbose, debug hoặc information stream.

Khi chỉ muốn ẩn hiển thị một stream, PowerShell có thể chuyển đến `$null` trong trường hợp thích hợp, chẳng hạn `2>$null`. Tuy nhiên, việc ẩn thông báo cũng không làm thao tác lỗi trở thành thao tác thành công.

## 12. `$?` và `$LASTEXITCODE` trong PowerShell

PowerShell có hai biến tự động dễ nhầm:

| Biến | Kiểu dữ liệu / ý nghĩa |
| --- | --- |
| `$?` | Boolean phản ánh thành công/thất bại của thao tác PowerShell gần nhất. |
| `$LASTEXITCODE` | Mã thoát của **chương trình native gần nhất** chạy theo ngữ cảnh hỗ trợ (và một số ngữ cảnh script dùng `exit`); không tự cập nhật sau mọi cmdlet. |

### 12.1. Kiểm tra cmdlet

```powershell
Get-Item -LiteralPath './khong-ton-tai.txt' -ErrorAction SilentlyContinue
$operationSucceeded = $?
Write-Output "Thanh cong? $operationSucceeded"
```

- `-ErrorAction SilentlyContinue` có thể ẩn hiển thị lỗi không kết thúc nhưng **không tự chuyển lỗi thành thành công**.

- Lưu `$?` ngay sau lệnh cần quan sát, vì một lệnh `Write-Output` thành công sau đó có thể khiến giá trị thay đổi.

- Nếu cần một script thất bại và dừng rõ ràng, xử lý **lỗi kết thúc** bằng `try/catch` và đặt mã thoát có chủ đích.

Ví dụ chạy **bên trong một script PowerShell riêng**, không dán trực tiếp vào phiên tương tác vì có `exit`:

```powershell
try {
    $content = Get-Content -LiteralPath './input.txt' -ErrorAction Stop
    Write-Output $content
} catch {
    [Console]::Error.WriteLine("Khong doc duoc file: $($_.Exception.Message)")
    exit 2
}
```

### 12.2. Kiểm tra chương trình native

```powershell
# Mau minh hoa, thay bang mot chuong trinh native da xac minh:
# & 'C:\Tools\approved-tool.exe' --version
# $nativeStatus = $LASTEXITCODE
# if ($nativeStatus -ne 0) {
#     [Console]::Error.WriteLine("Native command failed: $nativeStatus")
#     exit $nativeStatus
# }
```

Phải sao chép `$LASTEXITCODE` sau **lệnh native** cần kiểm tra, trước khi gọi native command tiếp theo. Một cmdlet thành công có thể làm `$?` thành true trong khi `$LASTEXITCODE` vẫn giữ mã của native command trước đó.

Trong một số phiên bản PowerShell 7.x, còn có cấu hình như `$PSNativeCommandUseErrorActionPreference` tác động cách mã thoát native liên hệ PowerShell error record. Không dựa vào cấu hình này khi cần tương thích Windows PowerShell 5.1 nếu chưa kiểm tra trên môi trường đích.

### 12.3. So sánh nhanh với Bash

| Chủ đề | Bash | PowerShell |
| --- | --- | --- |
| Dữ liệu ra mặc định | stdout, chủ yếu là byte/văn bản | Success stream, thường là đối tượng từ cmdlet |
| Lỗi ra mặc định | stderr / FD 2 | Error stream 2; có thể chứa ErrorRecord |
| Cảnh báo/verbose/debug | Theo quy ước mỗi ứng dụng, thường stdout/stderr | Có stream riêng: 3, 4, 5 và Information 6 |
| Trạng thái gần nhất | `$?` là mã số | `$?` là Boolean |
| Mã thoát native gần nhất | `$?` ngay sau lệnh | `$LASTEXITCODE` |
| Pipeline thông thường | stdout thành stdin | Pipeline đối tượng giữa các cmdlet |
| Gộp lỗi | `2>&1` sao chép đích FD 1 | `2>&1` gộp PowerShell error stream vào success stream |

Không sao chép nguyên mẫu `if [ "$?" -ne 0 ]` từ Bash sang PowerShell; cú pháp và kiểu dữ liệu trạng thái là khác nhau. Chọn biến và cơ chế lỗi theo đúng loại lệnh đang chạy.

## 13. Lỗi thường gặp và quy trình chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra |
| --- | --- |
| `stdout.log` có cả dữ liệu và thông báo lỗi | Đã gộp bằng `2>&1` hoặc chuyển cả hai luồng đến cùng đích. |
| Tệp log rỗng nhưng lệnh thất bại | Chỉ chuyển stdout; thông báo có thể ở stderr hoặc lệnh không in gì. |
| `$?` báo 0 dù lệnh trước lỗi | Đã chạy lệnh thành công khác trước khi đọc trạng thái. |
| Pipeline trả 0 dù công đoạn đầu lỗi | Bash mặc định thường dùng trạng thái công đoạn cuối; xem `pipefail`. |
| Bộ lọc sau pipe không thấy lỗi | Pipe mặc định không chuyển stderr. |
| Tệp mất nội dung cũ | Dùng `>` thay vì `>>` hoặc chỉ định sai đích chuyển hướng. |
| PowerShell vẫn chạy tiếp sau `Write-Error` | Lỗi có thể là non-terminating; cần `-ErrorAction Stop` hoặc `throw` khi phù hợp. |
| `$LASTEXITCODE` vẫn có mã cũ | Vừa chạy cmdlet PowerShell, không phải native command mới. |
| Tệp log khác encoding giữa máy | Khác phiên bản PowerShell hoặc cách ghi đầu ra native. |
| Bước xử lý sau hiểu log lỗi là dữ liệu | Đã gộp stderr vào stdout dù downstream chỉ cần dữ liệu sạch. |

Quy trình tìm nguyên nhân:

1. Xác định shell/phiên bản và **đúng lệnh** đang được gọi.
2. Xác định stdin lấy từ đâu, stdout và stderr đang trỏ tới đâu.
3. Đọc các chuyển hướng **từ trái sang phải**, đặc biệt `> file 2>&1` khác `2>&1 > file`.
4. Kiểm tra mã thoát **ngay sau lệnh**; với pipeline Bash, xét `PIPESTATUS`/`pipefail` nếu cần.
5. Với PowerShell, phân biệt cmdlet, native command, non-terminating error và stream thông điệp.
6. Không in token, mật khẩu hoặc dữ liệu nhạy cảm ra log; không ẩn lỗi hoặc ghi đè tệp quan trọng để che triệu chứng.

## 14. Bài tập thực hành có đáp án

### Bài tập A — Dòng nào đi stdout, dòng nào đi stderr?

```bash
printf 'OK\n'
printf 'WARN\n' >&2
```

**Đáp án:** `OK` được ghi lên stdout, `WARN` lên stderr. Cả hai có thể cùng hiển thị trong terminal nhưng vẫn là hai luồng khác nhau.

### Bài tập B — Thứ tự `2>&1` có tạo khác biệt không?

Giả sử `some_command` ghi `OUT` ra stdout và `ERR` ra stderr:

```bash
# Minh họa cấu trúc; không chạy khi chưa có chương trình thực:
# some_command > 'all.log' 2>&1
# some_command 2>&1 > 'out-only.log'
```

**Đáp án:** dòng đầu ghi cả `OUT` và `ERR` vào `all.log`; dòng thứ hai chỉ ghi stdout vào `out-only.log`, còn stderr giữ đích stdout ban đầu. Dấu `2>&1` sao chép đích FD 1 tại đúng thời điểm nó được áp dụng.

### Bài tập C — Vì sao mã `$?` thay đổi?

```bash
false
printf 'Xong\n'
printf 'Status=%s\n' "$?"
```

**Đáp án:** thường in `Status=0` vì `$?` trong dòng cuối phản ánh `printf` ngay trước đó. Muốn lấy trạng thái `false`, hãy gán `status=$?` ngay sau `false`.

### Bài tập D — Pipeline có báo lỗi công đoạn đầu?

```bash
false | true
status=$?
printf 'Ma=%s\n' "$status"
```

**Đáp án:** trong Bash mặc định chưa bật `pipefail`, giá trị thường là `0` do `true` cuối pipeline thành công. Khi bật `pipefail`, trạng thái là `1`.

### Bài tập E — Có stderr thì bắt buộc mã thoát khác 0?

```bash
bash -c 'printf "CANH BAO\n" >&2; exit 0'
status=$?
printf 'Trang thai=%s\n' "$status"
```

**Đáp án:** thông báo xuất hiện trên stderr nhưng mã thoát là `0`. Lỗi/cảnh báo hiển thị và trạng thái hoàn thành là hai loại thông tin độc lập.

### Bài tập F — Mảng `PIPESTATUS` cần lưu khi nào?

```bash
true | false | true
statuses=( "${PIPESTATUS[@]}" )
printf '<%s>\n' "${statuses[@]}"
```

**Đáp án:** mảng lưu các trạng thái `0`, `1`, `0`. Cần sao chép **ngay sau pipeline**; nếu chạy `printf` trước khi chụp, `PIPESTATUS` có thể không còn dữ liệu của pipeline cần quan sát.

### Bài tập G — PowerShell: `$?` hay `$LASTEXITCODE`?

Giả sử một ứng dụng native trả mã 5, rồi script chạy `Write-Output` thành công. Biến nào cần lưu để biết đúng mã lỗi native?

**Đáp án:** lưu `$LASTEXITCODE` **ngay sau lệnh native**; nó thường giữ mã 5 cho đến khi chạy một native command khác. `$?` là Boolean của thao tác PowerShell gần nhất và có thể thành true sau `Write-Output`.

### Bài tập H — Lỗi PowerShell có dừng script không?

```powershell
Write-Error 'DEMO' 2> 'errors.txt'
Write-Output 'Tiep tuc'
```

**Đáp án:** `Write-Error` thường tạo lỗi không kết thúc nên câu lệnh tiếp theo vẫn có thể chạy, dù error stream được chuyển vào tệp. Muốn dừng khi gặp lỗi phù hợp, dùng `throw` hoặc `-ErrorAction Stop` và xử lý `try/catch`.

### Bài tập I — Dòng cuối không có newline

Một tệp văn bản chứa `last` trên dòng cuối nhưng không có ký tự xuống dòng. Vòng `while IFS= read -r line; do ...; done` có thể bỏ qua dòng ấy không?

**Đáp án:** có. Bash `read` có thể trả trạng thái khác 0 khi gặp EOF trước newline. Khi muốn xử lý cả dòng cuối có nội dung, dùng điều kiện `read -r line || [[ -n $line ]]` trong vòng lặp phù hợp.

## 15. Checklist dùng luồng và mã thoát trong tự động hóa

| Câu hỏi tự kiểm tra | Hành động cần thiết |
| --- | --- |
| Đầu vào được lấy ở đâu? | Xác định stdin, tệp qua tham số hoặc nguồn dữ liệu khác; xử lý EOF/tệp rỗng. |
| Output dành cho máy đọc có sạch không? | Chỉ in dữ liệu cần thiết ra stdout, tránh trộn log trạng thái vào định dạng JSON/CSV. |
| Lỗi được báo thế nào? | Dùng stderr hoặc các PowerShell stream phù hợp, không chỉ dựa vào màu sắc terminal. |
| Có nguy cơ ghi đè tệp không? | Kiểm tra `>` so với `>>` và đường dẫn đích, dùng thư mục bài tập khi thử. |
| Thứ tự chuyển hướng đã đúng chưa? | Phân biệt `> file 2>&1` với `2>&1 > file`. |
| Pipeline có thể che lỗi không? | Kiểm tra `pipefail` hoặc `PIPESTATUS` khi cần trên Bash. |
| Mã thoát có được lưu đúng lúc không? | Lưu `$?` hoặc `$LASTEXITCODE` trước khi chạy thêm lệnh có thể làm sai lệch quan sát. |
| Có trộn lẫn trạng thái cmdlet và native không? | Trong PowerShell, phân biệt `$?`, error records, ngoại lệ và `$LASTEXITCODE`. |
| Đầu ra qua các phiên bản có nhất quán không? | Kiểm tra encoding/byte preservation khi lưu output native bằng PowerShell. |
| Log có chứa thông tin nhạy cảm không? | Tránh in secret và không tắt chẩn đoán trước khi hiểu nguyên nhân lỗi. |

**Kết luận:** stdin, stdout và stderr là các kênh truyền dữ liệu/thông điệp, còn mã thoát là tín hiệu trạng thái. Trong Bash, cần nắm FD `0/1/2`, `$?`, thứ tự chuyển hướng, `PIPESTATUS` và `pipefail`. Trong PowerShell, cần hiểu success stream chứa đối tượng, các stream Error/Warning/Verbose/Debug/Information và sự khác biệt giữa `$?` với `$LASTEXITCODE`. Khi giữ riêng **dữ liệu**, **chẩn đoán** và **trạng thái**, script và pipeline trở nên dễ tự động hóa, dễ kiểm tra và an toàn hơn.
