# tee và ghi nhận dữ liệu qua nhiều đích

Một lệnh build có thể tạo hàng trăm dòng kết quả. Người vận hành muốn **vừa nhìn thấy tiến trình ngay trong terminal, vừa lưu dữ liệu vào tệp để kiểm tra lại**. Nếu viết `build > build.log`, phần stdout không còn hiện ở terminal. Nếu chỉ để `build` chạy bình thường, người dùng có thể bỏ lỡ dữ liệu khi cuộn màn hình. Tiện ích **`tee`** giải quyết tình huống này bằng cách **đọc một luồng đầu vào và sao chép nội dung đến nhiều đích**.

Bài thuộc chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trọng tâm là cách `tee` phối hợp với **stdin, stdout, stderr, pipe và chuyển hướng**, cách ghi một hay nhiều tệp, phân biệt ghi đè với nối thêm, xử lý **mã thoát của pipeline**, và đối chiếu Bash với PowerShell/CMD. Mục tiêu cuối là xây dựng script và quy trình tự động hóa **an toàn, quan sát được và dễ kiểm tra**.

## 1. `tee` là gì?

Trên hệ Unix-like, `tee` thường có dạng:

```text
tee [OPTION...] [FILE...]
```

Khi chạy, `tee`:

1. **Đọc từ stdin** (file descriptor 0) cho đến EOF hoặc khi gặp lỗi.
2. **Ghi các byte nhận được vào stdout** (file descriptor 1).
3. **Ghi cùng dữ liệu ấy vào từng tệp được chỉ định**.
4. Trả mã thoát tùy kết quả đọc/ghi và quy tắc của bản triển khai.

Không có `FILE`, `tee` thông thường chỉ chuyển dữ liệu từ stdin sang stdout, tương tự một bộ chuyển tiếp. Có một `FILE`, nó ghi vào stdout và file. Có nhiều `FILE`, nó ghi cùng dữ liệu vào stdout và **tất cả các file** đó.

```mermaid
flowchart LR
    P["Chương trình tạo dữ liệu<br/>stdout"] -->|"pipe: stdin"| T["tee"]
    T -->|"stdout"| S["Terminal hoặc lệnh kế tiếp"]
    T --> F1["output.log"]
    T --> F2["archive.log"]
```

**`tee` không chạy lại chương trình phía trước.** Chương trình nguồn thường chỉ được khởi chạy một lần; `tee` sao chép **dữ liệu** mà nguồn phát ra. Tên gọi gợi hình ảnh một khớp nối dạng chữ T chia luồng sang nhiều nhánh.

Ví dụ Bash/Unix-like không cần tệp nào có sẵn:

```bash
printf 'first\nsecond\n' | tee ./demo.log
```

Kết quả:

- `printf` tạo hai dòng văn bản.
- Pipe `|` nối **stdout** của `printf` tới **stdin** của `tee`.
- `tee` in lại hai dòng ra terminal **và** tạo/ghi nội dung vào `demo.log` trong thư mục hiện tại.

Đây là ví dụ **có tạo hoặc ghi đè tệp `demo.log`**. Chỉ chạy trong thư mục thử nghiệm hoặc khi chắc chắn đường dẫn đó không chứa dữ liệu quan trọng.

## 2. Cú pháp cơ bản và một số mục đích

| Cách gọi Unix-like | Tác dụng |
| --- | --- |
| `command | tee output.log` | Vừa hiển thị stdout của `command`, vừa ghi vào `output.log`. |
| `command | tee file-a.log file-b.log` | Ghi cùng dữ liệu vào hai file và stdout. |
| `command | tee -a output.log` | **Nối thêm** vào cuối file thay vì ghi đè. |
| `command | tee output.log > /dev/null` | Ghi vào file, **không** tiếp tục hiển thị bản sao stdout của `tee`. |
| `command 2>&1 | tee all.log` | Gộp stderr vào stdout của `command` trước khi qua `tee`. |
| `command 2> errors.log | tee output.log` | Tách stderr sang file lỗi, stdout qua `tee`. |
| `tee file.log < input.txt` | Đọc từ `input.txt`, ghi ra terminal và `file.log` mà không cần một lệnh nguồn. |

**`tee` không có quyền đặc biệt.** Nó chỉ mở và ghi được những file mà tài khoản chạy có quyền truy cập. Nếu tệp đầu ra đang tồn tại, chế độ thông thường của `tee` có thể **truncate nội dung**; cờ `-a` tránh ghi đè bằng cách nối thêm, nhưng không bảo đảm nhiều tiến trình ghi đồng thời sẽ tạo bản ghi logic không xen kẽ.

### 2.1. Khác nhau giữa `>` và `tee`

So sánh:

```bash
printf 'hello\n' > only-file.log
printf 'hello\n' | tee screen-and-file.log
```

- Với `>`, **shell** mở `only-file.log` rồi chuyển stdout của `printf` vào đó; nếu thành công, nội dung không in ở terminal qua stdout.
- Với `| tee`, shell tạo pipe; `tee` nhận stdout của `printf`, ghi vào file **và** tiếp tục chuyển dữ liệu ra stdout của chính nó.

Toán tử chuyển hướng `>` và tiện ích `tee` **không thay thế hoàn toàn cho nhau**. `>` chỉ chọn đích cho một luồng; `tee` chủ động **nhân bản dữ liệu** sang nhiều đích.

### 2.2. `tee` trong chuỗi pipeline

```bash
printf 'INFO ready\nERROR disk\nWARN retry\n' |
  tee ./raw.log |
  grep '^ERROR'
```

Đầu ra trên terminal sau pipeline là **dòng bắt đầu bằng `ERROR`**, vì `grep` nằm sau `tee`. Trong khi đó, `raw.log` nhận **toàn bộ dữ liệu gốc** trước khi `grep` lọc. Điều này hữu ích khi cần giữ nguồn chứng cứ nhưng chỉ hiển thị những sự kiện quan trọng.

Đổi vị trí `tee` sẽ đổi nội dung được lưu:

```bash
printf 'INFO ready\nERROR disk\nWARN retry\n' |
  grep '^ERROR' |
  tee ./errors-only.log
```

Lúc này `errors-only.log` **chỉ** chứa dòng đã qua bộ lọc. Câu hỏi phải đặt ra là: **muốn lưu dữ liệu trước hay sau khi xử lý?**

## 3. Thực hành an toàn: thư mục thử nghiệm tạm

Vì `tee` tạo/ghi file, nên dùng **thư mục riêng** trong các ví dụ. Trên Bash có tiện ích `mktemp` của hệ Unix-like:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'alpha\nbeta\n' | tee "$demo_dir/first.log"
  printf '%s\n' '---- file ----'
  cat -- "$demo_dir/first.log"
)
```

Ý nghĩa:

- `mktemp -d` tạo một thư mục tạm duy nhất, thay vì ghi đè ngẫu nhiên một file đang dùng.
- Subshell `( ... )` cô lập các biến và trạng thái shell cho bài thử.
- `trap ... EXIT` dọn thư mục thử nghiệm khi subshell kết thúc thông thường.
- `"$demo_dir/first.log"` được quote để giữ nguyên tên đường dẫn có dấu cách.
- `cat` cho phép kiểm tra nội dung thực được ghi.

**Lưu ý:** ví dụ `rm -rf` chỉ an toàn khi `demo_dir` do `mktemp -d` tạo thành công và được kiểm soát chặt. Không dùng `rm -rf` với đường dẫn nhập tùy ý hoặc biến chưa kiểm tra; `trap` cũng không được thực thi trong mọi tình huống như khi tiến trình nhận `SIGKILL`.

Ở đoạn trên, mẫu `printf '%s\n' '---- file ----'` tách **chuỗi format** khỏi **giá trị cần in**. Đây là lựa chọn dễ kiểm tra hơn việc dùng giá trị tùy ý làm format:

```bash
printf '%s\n' '---- file ----'
```

Khi tự viết ví dụ, ưu tiên dạng `printf '%s\n' "$value"` cho dữ liệu tùy ý thay vì lấy dữ liệu làm chuỗi format.

## 4. Ghi nhiều file cùng lúc

Không cần chạy chương trình nguồn nhiều lần để tạo hai bản ghi:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'event-1\nevent-2\n' |
    tee "$demo_dir/current.log" "$demo_dir/backup.log"

  printf 'Current:\n'
  cat -- "$demo_dir/current.log"
  printf 'Backup:\n'
  cat -- "$demo_dir/backup.log"
)
```

Cả hai tệp nhận cùng dữ liệu từ stdin của `tee`. Đây là ví dụ về **sao chép dữ liệu tới nhiều đích**; nó **không phải hệ thống backup có bảo đảm**. Hai file nằm cùng ổ đĩa hoặc cùng tài khoản có thể cùng chịu sự cố; nếu một lần ghi thất bại, kết quả giữa các file có thể không đồng nhất.

### 4.1. Có thể bỏ stdout nhưng vẫn ghi nhiều file

```bash
printf 'one\ntwo\n' |
  tee first.log second.log > /dev/null
```

Trong câu lệnh này:

1. `tee` vẫn đọc stdin.
2. `tee` vẫn ghi `first.log` và `second.log`.
3. Stdout của `tee` được shell chuyển sang `/dev/null`, nên không xuất hiện ở terminal.

Cú pháp này chỉ thích hợp khi muốn tạo **nhiều bản file** nhưng không muốn hiển thị. Nếu chỉ cần **một file** và không cần hiển thị, `command > file` thường gọn hơn.

### 4.2. Tệp đích được mở lúc nào?

`tee` sẽ mở tệp đích khi nó bắt đầu hoạt động. Nếu tên trỏ tới một file đã tồn tại và không có `-a`, nội dung cũ có thể bị truncate **trước khi chương trình nguồn tạo dữ liệu hữu ích**.

Một pipeline như:

```bash
producer | tee important.log
```

có thể ghi đè `important.log` dù `producer` lỗi hoặc không in gì. **Không dùng tên file dữ liệu quan trọng để thử nghiệm.** Trong tự động hóa thật, chọn đường dẫn log rõ ràng, xét chính sách giữ phiên bản/rotate và kiểm tra quyền sở hữu trước khi mở.

## 5. Ghi nối thêm với `tee -a`

Mặc định, `tee` **ghi đè** các file đầu ra. Với `-a` (*append*), `tee` nối dữ liệu vào cuối tệp:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'start\n' | tee "$demo_dir/run.log"
  printf 'next\n' | tee -a "$demo_dir/run.log"

  printf 'Noi dung cuoi:\n'
  cat -- "$demo_dir/run.log"
)
```

Kết quả file gồm hai dòng `start` và `next`.

| Tình huống | Lựa chọn thường dùng |
| --- | --- |
| Mỗi lần chạy tạo một log mới | `tee run-unique.log` với tên file riêng cho run. |
| Ghi bổ sung vào một log đã có | `tee -a run.log`. |
| Chỉ muốn ghi file, không in terminal | `tee run.log > /dev/null` hoặc chuyển hướng trực tiếp nếu chỉ một đích. |
| Nhiều job chạy song song | Nên tạo log riêng theo job/run, hoặc dùng cơ chế logging hỗ trợ concurrency. |

**Append không đồng nghĩa với thao tác giao dịch** (*transaction*). Nếu nhiều tiến trình đồng thời nối vào cùng file, những lần ghi lớn, nhiều bước hay dữ liệu không chia theo record thích hợp có thể xen kẽ hoặc mất tính nhất quán theo yêu cầu ứng dụng. `tee` không tự cung cấp khóa file, đồng bộ đa máy hay log rotation.

## 6. `tee` mặc định chỉ nhận stdout của lệnh trước

Trong pipeline Unix-like:

```bash
command | tee out.log
```

pipe mặc định nối **stdout** của `command` tới **stdin** của `tee`. **Stderr của `command` không tự nằm trong log**. Thử ví dụ:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' | tee out.log
```

Kết quả thường thấy trên terminal là cả `OUT` và `ERR`, nhưng **chỉ `OUT`** được ghi vào `out.log`. `ERR` đi thẳng tới stderr ban đầu của terminal; nó không đi qua pipe.

Sơ đồ:

```mermaid
flowchart LR
    P["command"] -->|"FD 1: stdout"| T["tee"]
    P -->|"FD 2: stderr"| E["Terminal stderr"]
    T --> L["out.log"]
    T -->|"stdout"| O["Terminal stdout"]
```

Đây là nguyên nhân rất thường gặp của việc **terminal hiện lỗi nhưng log lại không có lỗi**.

### 6.1. Gộp cả stdout lẫn stderr vào một log

Trong Bash/POSIX shell:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 | tee all.log
```

Thứ tự ý nghĩa:

1. Shell thiết lập pipe cho stdout của lệnh bên trái.
2. `2>&1` làm FD 2 **sao chép đích hiện tại của FD 1**, tức đầu ghi pipe.
3. `tee` đọc cả dữ liệu stdout lẫn stderr đã được gộp và ghi vào `all.log` + stdout.

**Đổi lại:** sau khi gộp, không còn phân biệt được một byte ban đầu đến từ stdout hay stderr chỉ dựa trên file `all.log`. Nếu hai luồng phát đồng thời, **thứ tự xen kẽ** có thể phụ thuộc lịch chạy và buffering. Không coi log gộp là bằng chứng tuyệt đối về trình tự thời gian của các sự kiện.

### 6.2. Giữ stdout và stderr thành hai file riêng

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2> errors.log |
  tee output.log
```

Ở đây:

- `errors.log` nhận stderr; mặc định stderr **không** in ra terminal nữa.
- `output.log` nhận stdout và stdout đó vẫn hiện qua `tee`.

Nếu muốn **cả stderr cũng vừa hiện vừa ghi file**, Bash có *process substitution*:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' \
  2> >(tee errors.log >&2) |
  tee output.log
```

Giải thích:

- `2> >(tee errors.log >&2)` định tuyến stderr sang một tiến trình `tee` phụ, để `tee` ấy ghi `errors.log` và phát lại qua stderr.
- `| tee output.log` ghi stdout sang `output.log` và phát lại qua stdout.
- Cách viết dùng **tính năng Bash**, không phải POSIX `sh`.

**Giới hạn quan trọng:** tiến trình `tee` sinh bởi process substitution không nhất thiết được chờ hoặc lấy mã lỗi theo cùng cách với các thành phần pipeline thông thường. Nếu việc **ghi đầy đủ và thành công cả hai file là yêu cầu bắt buộc**, hãy dùng một bộ ghi log/điều phối tiến trình có kiểm tra từng trạng thái và thời điểm hoàn thành, không chỉ trông vào mã thoát pipeline đơn giản. Không suy ra các file đã được flush hoàn toàn chỉ vì lệnh nguồn kết thúc.

## 7. Mã thoát pipeline: `tee` có thể che lỗi của chương trình gốc

Một bẫy đặc biệt quan trọng trong CI: **Bash mặc định báo mã thoát của lệnh cuối pipeline**, không tự báo mã của một thành phần bất kỳ bị lỗi.

Ví dụ:

```bash
bash -c 'printf "starting\n"; exit 7' | tee result.log
printf 'Pipeline status: %s\n' "$?"
```

Trong Bash **mặc định, khi `pipefail` chưa bật**, `tee` ghi được log và trả `0`, nên `Pipeline status` có thể là `0` **dù chương trình nguồn đã thoát `7`**. Không có thông báo lỗi trên stderr cũng không chứng minh bước build/test đã thành công.

### 7.1. Dùng `set -o pipefail` trong Bash

Bash có tùy chọn **`pipefail`** để trạng thái pipeline phản ánh **mã khác 0 của lệnh thất bại ở vị trí ngoài cùng bên phải**, hoặc `0` nếu tất cả thành phần thành công.

```bash
(
  set -o pipefail

  if bash -c 'printf "starting\n"; exit 7' | tee result.log; then
    printf 'Pipeline thanh cong\n'
  else
    status=$?
    printf 'Pipeline that bai, ma: %s\n' "$status"
  fi
)
```

Với ví dụ này, pipeline thường trả `7`. Khối `if` giúp xử lý lỗi rõ ràng ngay cả trong các script sử dụng tùy chọn dừng khi lệnh lỗi. `pipefail` là tính năng Bash và một số shell khác, **không phải tùy chọn của mọi POSIX `sh`**.

Dù bật `pipefail`, nếu **cả nguồn và `tee` cùng thất bại**, mã của pipeline chỉ là **một giá trị tổng hợp theo quy tắc trên**; không đủ để kết luận tất cả thành phần có trạng thái gì.

### 7.2. Đọc chính xác mã thoát từng phần bằng `PIPESTATUS`

Trong Bash, mảng đặc biệt **`PIPESTATUS`** lưu mã thoát của từng lệnh trong **pipeline foreground vừa kết thúc**. Phải sao chép nó **ngay sau pipeline**, trước khi chạy lệnh khác khiến thông tin bị ghi đè.

```bash
(
  set +e

  bash -c 'printf "one\n"; exit 7' | tee result.log
  statuses=( "${PIPESTATUS[@]}" )

  printf 'Nguon: %s\n' "${statuses[0]}"
  printf 'tee: %s\n' "${statuses[1]}"
)
```

Kết quả điển hình: nguồn trả `7`, `tee` trả `0`. Dòng `statuses=( "${PIPESTATUS[@]}" )` cố ý nằm **ngay sau pipeline**; lệnh `printf` hoặc phép gán khác sau pipeline có thể thay đổi trạng thái được lưu trong biến đặc biệt.

**Không dùng `PIPESTATUS` trong POSIX `sh`:** đây là phần mở rộng của Bash. Nếu chỉ cần một trạng thái tổng hợp, `pipefail` thường đủ; nếu cần **báo cáo từng bước một cách chính xác**, phải chọn kỹ cách điều phối và thu trạng thái.

### 7.3. Khi lỗi ghi file từ `tee`

Nếu không mở được file vì **permission denied**, đường dẫn không tồn tại hoặc thiết bị đầy, `tee` thường báo lỗi và trả **mã khác 0**, nhưng mức độ tiếp tục ghi sang các đích còn lại có thể phụ thuộc bản triển khai và kiểu lỗi.

Ví dụ minh họa (không ghi vào đường dẫn quan trọng):

```bash
printf 'data\n' | tee /this/path/usually/does-not/exist/log.txt
status=$?
printf 'tee status: %s\n' "$status"
```

Đường dẫn được chọn để **thường thất bại**; không nên dựa vào nó nếu máy thực sự có thư mục này. Dù `tee` báo lỗi, chương trình nguồn có thể đã chạy xong và sinh dữ liệu. Trong một công việc cần log bắt buộc, hãy kiểm tra **cả thành công của tác vụ và thành công của việc ghi log**.

**Mã thoát không chứng minh độ bền dữ liệu trên đĩa:** thành công của thao tác ghi ở tầng ứng dụng không tương đương với dữ liệu đã đồng bộ vật lý. Nếu yêu cầu ghi bền vững/audit, cần cơ chế lưu trữ và kiểm tra phù hợp hơn một pipeline `tee` đơn giản.

## 8. EOF, broken pipe và `tee` có thể bị dừng sớm

`tee` đọc stdin cho tới EOF. Với một pipeline thông thường, EOF xuất hiện khi mọi đầu ghi của pipe từ phía nguồn đã đóng và dữ liệu có trong pipe đã được đọc hết. Nếu một tiến trình con vô tình giữ bản sao đầu ghi mở, `tee` có thể **chờ thêm** dù lệnh chính đã kết thúc.

Ngược lại, nếu đầu **đọc** phía sau `tee` đóng sớm, `tee` có thể gặp lỗi **broken pipe** hoặc tín hiệu `SIGPIPE` trên Unix.

Ví dụ:

```bash
yes 'EVENT' | tee events.log | head -n 1
```

**Không chạy nguyên lệnh này trong môi trường quan trọng**: `yes` tạo dữ liệu vô hạn, `tee` có thể ghi một lượng dữ liệu đáng kể vào `events.log` trước khi nhận broken pipe; kết quả tùy lịch chạy, buffering và bản `tee`. Ví dụ chỉ mô tả cấu trúc:

- `head -n 1` nhận một dòng rồi đóng đầu đọc.
- `tee` cố ghi vào stdout đã không còn reader và có thể bị ngắt hoặc báo lỗi.
- File `events.log` **có thể chỉ chứa một phần dữ liệu**, không phải bản ghi đầy đủ.
- Writer `yes` cũng có thể gặp `SIGPIPE` sau đó.

Một bài thử an toàn hơn dùng một nguồn hữu hạn:

```bash
printf 'first\nsecond\nthird\n' | tee small.log | head -n 1
```

Vì lượng dữ liệu rất nhỏ, toàn bộ dữ liệu có thể đã được gửi trước khi `head` đóng pipe; do đó **không bảo đảm ví dụ này phát sinh lỗi broken pipe**.

### 8.1. Có cờ chống lỗi pipe không?

Một số triển khai `tee` (nhất là GNU coreutils) cung cấp **`-p` hoặc `--output-error=MODE`** để lựa chọn cách xử lý lỗi ghi ra pipe. Chi tiết về mode, mặc định và tín hiệu có thể khác giữa GNU, BSD hoặc bản `tee` tối giản trong container. **Không đưa các tùy chọn này vào script portable khi chưa kiểm tra `tee --help` hoặc tài liệu trên máy đích.**

Dù xử lý broken pipe như thế nào, `tee` không tự biến một luồng vô hạn thành nhật ký hoàn chỉnh hoặc đảm bảo các đích đã nhận đủ dữ liệu.

## 9. Buffering, tốc độ và tài nguyên

`tee` truyền dữ liệu giữa các stream, nhưng **không quyết định một mình độ trễ hiển thị**:

- **Nguồn tạo dữ liệu** có thể buffer stdout khi không còn gắn với terminal mà gắn với pipe. Vì vậy, một job vốn in từng dòng ở terminal có thể in chậm hơn trong `command | tee file`.
- `tee` thực hiện ghi sang stdout và từng file. Nếu một đích rất chậm (ổ đĩa, mạng, hoặc chương trình phía sau), toàn bộ pipeline có thể bị **backpressure** và chậm theo.
- Nếu đích là file lớn và nguồn chạy liên tục, dung lượng ổ đĩa có thể tăng không giới hạn theo thời gian. Cần chính sách rotate/retention.
- Việc **gộp stderr và stdout** có thể làm thứ tự biểu kiến khác trình tự phát sinh ở các nguồn.
- Khi downstream không đọc hoặc writer giữ pipe mở, pipeline có thể đứng chờ; điều này khác lỗi cú pháp.

Một số công cụ có tùy chọn flush hoặc chế độ line-buffered; trên một số hệ có tiện ích `stdbuf`, nhưng không phải phương pháp phổ quát cho mọi runtime, và nó **không thay đổi đảm bảo lưu trữ**. Hãy kiểm tra chính ứng dụng nguồn nếu yêu cầu hiển thị realtime.

### 9.1. `tee` có làm biến dữ liệu thành văn bản không?

Tiện ích `tee` trên Unix-like thường sao chép **dữ liệu byte** từ stdin sang stdout/file; nó không có nhiệm vụ hiểu cú pháp JSON, CSV hay log. Với luồng binary, bản `tee` kiểu Unix có thể chuyển các byte mà không tự tạo dòng.

Tuy nhiên, **nếu phía trước có một shell hoặc công cụ chuyển mã hóa** (chẳng hạn pipeline đối tượng của PowerShell), không được suy ra kết quả là bản sao byte-for-byte của nguồn. Luồng có thể đã được diễn giải, format hoặc encode trước khi đến file.

## 10. PowerShell: `Tee-Object` làm việc với object pipeline

PowerShell có cmdlet **`Tee-Object`**, nhưng một pipeline PowerShell thông thường vận chuyển **đối tượng**, không phải chỉ byte/text giống pipe Unix truyền thống.

Ví dụ chạy trong PowerShell:

```powershell
1..3 |
    Tee-Object -FilePath '.\numbers.txt' |
    Measure-Object -Sum
```

Diễn giải:

1. `1..3` phát ra ba giá trị.
2. `Tee-Object -FilePath` ghi dạng thể hiện phù hợp của các giá trị ra file `numbers.txt`.
3. Cùng lúc, `Tee-Object` chuyển tiếp các **đối tượng** cho `Measure-Object`.
4. `Measure-Object -Sum` tính tổng các phần tử ở downstream.

Tệp `numbers.txt` được tạo/ghi đè nếu đủ quyền. Kết quả downstream không chỉ là nội dung file được đọc lại; `Tee-Object` **tiếp tục phát ra đối tượng nguồn** cho các lệnh PowerShell sau.

### 10.1. Ghi nối thêm và nhiều đích trên PowerShell

Một ví dụ append:

```powershell
'first' | Tee-Object -FilePath '.\events.txt'
'second' | Tee-Object -FilePath '.\events.txt' -Append
```

Kết quả file thường gồm cả `first` và `second`. Giống Unix `tee`, cần lưu ý quyền, ghi đè và thực hành trong thư mục dành riêng. **Chi tiết encoding mặc định phụ thuộc phiên bản PowerShell và cmdlet**, nên nếu cần kiểm soát encoding hoặc tạo file trao đổi với ứng dụng khác, hãy kiểm tra phiên bản và sử dụng tùy chọn ghi file phù hợp.

Một tính năng hữu ích khác là `-Variable`, để giữ các đối tượng đã qua pipeline:

```powershell
1..3 |
    Tee-Object -Variable captured |
    Measure-Object -Sum

$captured
```

Biến `captured` giữ các đối tượng được đưa qua cmdlet trong phạm vi thích hợp. Cách này **không ghi ra file** nếu chỉ dùng `-Variable`. Trong các phiên bản PowerShell thông dụng, `Tee-Object` có các bộ tham số cho file và variable, nhưng **không nên giả định một lời gọi đơn lẻ ghi đồng thời nhiều `-FilePath`** như `tee file1 file2` của Unix. Nếu cần nhiều file, có thể thiết kế thêm bước lưu/điều phối rõ ràng và kiểm tra tính nhất quán.

### 10.2. Tee-Object không thay thế việc bắt stderr và exit code

Ví dụ PowerShell trên Windows, chỉ khi `cmd.exe` tồn tại:

```powershell
& cmd.exe /d /c 'echo OUT' |
    Tee-Object -FilePath '.\out.txt'

$nativeCode = $LASTEXITCODE
"Ma thoat cua cmd.exe: $nativeCode"
```

`Tee-Object` nhận đầu ra thành công mà PowerShell đưa vào pipeline. **Không mặc định stderr native được ghi vào file** nếu không chủ động xử lý luồng đó. Cú pháp gộp luồng PowerShell có thể viết `2>&1` trong những ngữ cảnh phù hợp, nhưng việc diễn giải native stderr thành các đối tượng và encoding khác nhau giữa các phiên bản.

Nếu cần **byte-for-byte logging** của một chương trình binary/native hoặc cần giữ chính xác hai kênh stdout/stderr, hãy chọn API tiến trình/stream phù hợp và xác minh trên phiên bản PowerShell + runtime cụ thể, không coi `Tee-Object` là bản thay thế tuyệt đối cho Unix `tee`.

### 10.3. Thứ tự kết quả và lỗi trong PowerShell

PowerShell có nhiều luồng logic: Success (`1`), Error (`2`), Warning (`3`), Verbose (`4`), Debug (`5`), Information (`6`). `Tee-Object` trong pipeline nhận các đối tượng được gửi đến nó theo **Success stream** trong điều kiện thông thường. Muốn theo dõi lỗi của chương trình native, cần chủ động chọn cách xử lý stderr và dùng **`$LASTEXITCODE`**; với cmdlet, cần xem lỗi và exception theo ngữ nghĩa PowerShell.

**`$?` không phải mã thoát số nguyên của ứng dụng native.** Sau lời gọi native, lưu `$LASTEXITCODE` ngay ở vị trí phù hợp, tránh chạy một lệnh native khác trước khi đọc.

## 11. Windows CMD: không có `tee` builtin tiêu chuẩn

`cmd.exe` có `|`, `>`, `>>`, `2>` và `2>&1`, nhưng **không có một lệnh nội tại tiêu chuẩn tên `tee`** giống tiện ích Unix. Nếu gõ `tee` trong Command Prompt và nó chạy, thường là vì máy đã cài một executable `tee.exe` hoặc công cụ tương ứng có mặt trên `PATH`; hãy xác định nguồn của chương trình trước khi phụ thuộc vào nó.

Trong CMD:

```bat
mytool.exe > output.log
mytool.exe >> output.log
mytool.exe > output.log 2>&1
```

Các ví dụ chỉ hợp lệ khi `mytool.exe` có tồn tại:

- `>` ghi mới/ghi đè file.
- `>>` nối thêm vào file.
- `2>&1` gộp stderr vào stdout **theo thứ tự chuyển hướng**.

Nhưng các toán tử này **không tự nhân đôi stdout ra cả file và terminal**.

Nếu đang làm việc trên Windows và cần hiển thị đồng thời ghi log, có thể:

- Chạy workflow trong **PowerShell với `Tee-Object`** nếu dữ liệu là luồng đối tượng/văn bản phù hợp.
- Chọn một tiện ích `tee` đáng tin đã cài sẵn, kiểm tra tên/đường dẫn qua `where.exe tee` và tính tương thích CLI.
- Sửa script để chương trình nguồn tự hỗ trợ ghi file/console, nếu nó có lựa chọn chính thức.

Không giả định Bash `tee` hoạt động nguyên xi trong CMD, đặc biệt khi chạy CI trên một runner khác hoặc khi `PATH`/`PATHEXT` thay đổi.

## 12. Bảo mật và chất lượng log

Ghi dữ liệu vào nhiều đích làm tăng khả năng quan sát, nhưng cũng mở rộng **bề mặt rò rỉ dữ liệu**.

1. **Tránh ghi secret:** dữ liệu stdout/stderr có thể chứa token, mật khẩu, biến môi trường, thông tin cá nhân hoặc đường dẫn nội bộ. `tee` sao chép nguyên nội dung nhìn thấy, không tự lọc bí mật.
2. **Giới hạn quyền và vị trí file:** log có thể bị người khác đọc hoặc ghi nếu thư mục có quyền không phù hợp. Xem xét `umask`, quyền file, owner và đường dẫn được phép.
3. **Cẩn thận với symlink và overwrite:** nếu đường dẫn log từ đầu vào không tin cậy, một symbolic link có thể trỏ tới file khác. `tee` không kiểm tra chính sách nghiệp vụ; không ghi vào tên file tùy ý bằng tài khoản đặc quyền.
4. **Không cho rằng hai file luôn đồng nhất:** một file có thể đầy đĩa, hỏng hoặc mất quyền ghi trong khi đích còn lại vẫn tiếp tục. Kiểm tra trạng thái, dung lượng và yêu cầu bền vững.
5. **Quản lý tăng trưởng:** `tee -a` không tự giới hạn dung lượng, rotate hay xóa file cũ. Job chạy dài cần retention và giám sát tài nguyên.
6. **Giữ log và exit code là hai kết quả độc lập:** chương trình thành công nhưng ghi log thất bại; chương trình thất bại nhưng ghi log thành công. Cả hai trạng thái đều quan trọng.
7. **Tránh shell injection:** quote đường dẫn/biến như `"$log_path"`; không ghép tên file chưa tin cậy vào lệnh shell rồi dùng `eval`, `sh -c` hoặc `cmd /c`.
8. **Không coi log là bản sao được xác minh:** `tee` không cung cấp chữ ký, tính bất biến, xác nhận toàn bộ byte đã được ghi bền vững hay đảm bảo kiểm toán. Nếu cần các thuộc tính đó, dùng hệ thống logging/audit phù hợp.

### 12.1. Khi nào không nên dùng `tee`?

Nếu ứng dụng đã hỗ trợ **logging có cấu trúc**, mức log, rotate hoặc xuất JSON, có thể nên dùng tính năng chính thức của nó. Nếu cần ghi theo transaction vào nhiều đích khác nhau với bảo đảm đồng bộ, `tee` không phải hệ thống phân phối đáng tin. Nếu nguồn phát binary qua PowerShell object pipeline, cần cách xử lý byte phù hợp. Nếu môi trường rất hạn chế (minimal container, CMD), kiểm tra sự tồn tại/cú pháp của tiện ích trước khi thiết kế script phụ thuộc vào nó.

## 13. Checklist chẩn đoán lỗi `tee`

Khi terminal có dữ liệu nhưng file rỗng, hoặc file có dữ liệu nhưng CI vẫn báo thành công sai, hãy lần lượt kiểm tra:

1. **Dữ liệu đến từ stdout hay stderr?** Pipe thường nhận stdout; muốn ghi cả stderr phải chuyển hướng rõ ràng.
2. **`tee` đang nằm trước hay sau bộ lọc?** Trước `grep` thì lưu nguồn gốc; sau `grep` thì chỉ lưu dữ liệu đã lọc.
3. **Có bị overwrite không?** `tee file.log` ghi mới, `tee -a file.log` nối thêm.
4. **Đường dẫn log có đúng không?** CWD của terminal, IDE, container và CI runner có thể khác.
5. **Có quyền ghi và còn dung lượng không?** `tee` có thông báo lỗi hoặc mã thoát khác 0 không?
6. **Mã pipeline đến từ đâu?** Bash mặc định có thể chỉ dùng mã `tee`; bật `pipefail` hoặc xem `PIPESTATUS`.
7. **Reader downstream có đóng sớm?** `tee ... | head -n 1` có thể nhận broken pipe; file có thể không đầy đủ.
8. **Nguồn có buffering không?** Việc chậm hiển thị chưa chắc do `tee` hay deadlock.
9. **Có luồng native/PowerShell khác nhau không?** `Tee-Object` không tự ghi mọi stream PowerShell.
10. **Log có chứa bí mật?** Không dùng `env`, `Get-ChildItem Env:` hay lệnh dump toàn bộ môi trường vào log công khai để debug.
11. **Đã kiểm tra từng thành phần?** Với công việc quan trọng, không chỉ nhìn file tồn tại hoặc terminal đã hiện chữ “done”.

## 14. Thực hành tự kiểm chứng

### Bài A — Một nguồn, hai đích

Trong Bash, hãy thực hiện trong thư mục tạm riêng:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'alpha\nbeta\n' |
    tee "$demo_dir/one.log" "$demo_dir/two.log"

  printf 'one:\n'
  cat -- "$demo_dir/one.log"
  printf 'two:\n'
  cat -- "$demo_dir/two.log"
)
```

Hãy chứng minh chỉ có **một lệnh nguồn** `printf` nhưng có hai file chứa cùng nội dung, đồng thời terminal vẫn hiện dữ liệu. Vì sao điều này chưa phải bảo đảm sao lưu độc lập?

### Bài B — Ghi đè và nối thêm

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'first\n' | tee "$demo_dir/run.log"
  printf 'second\n' | tee -a "$demo_dir/run.log"
  cat -- "$demo_dir/run.log"
)
```

Dự đoán nội dung file. Nếu đổi lệnh thứ hai thành `tee` không có `-a`, vì sao kết quả chỉ còn `second`?

### Bài C — Stdout, stderr và log

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' | tee out.log
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 | tee all.log
```

Hãy xác định trong mỗi ví dụ: nội dung terminal, nội dung file, nguồn stdout và stderr. Việc gộp luồng có đánh mất thông tin về nguồn phát sinh và thứ tự thời gian không?

### Bài D — Pipeline báo trạng thái nào?

```bash
(
  set +e
  bash -c 'printf "finished\n"; exit 7' | tee result.log
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Producer=%s Tee=%s\n' "${statuses[0]}" "${statuses[1]}"
)
```

Vì sao khi log được ghi thành công, **producer vẫn có thể lỗi**? Bật `set -o pipefail` trong một subshell riêng, thử lại và xem mã thoát pipeline. Không chạy thêm lệnh giữa pipeline và thao tác lưu `PIPESTATUS`.

### Bài E — `tee` trước và sau `grep`

```bash
printf 'INFO ready\nERROR disk\nWARN retry\n' |
  tee raw.log |
  grep '^ERROR'

printf 'INFO ready\nERROR disk\nWARN retry\n' |
  grep '^ERROR' |
  tee filtered.log
```

Dự đoán nội dung `raw.log` và `filtered.log`. Khi một job lỗi, tại sao giữ dữ liệu **trước bộ lọc** có thể hữu ích hơn?

### Bài F — PowerShell `Tee-Object`

Trong PowerShell:

```powershell
1..5 |
    Tee-Object -FilePath '.\powershell-numbers.txt' |
    Measure-Object -Sum

1..5 |
    Tee-Object -Variable captured |
    Where-Object { $_ -gt 3 }

$captured
```

Hãy giải thích vì sao `Measure-Object` và `Where-Object` vẫn nhận **các đối tượng số**, dù dữ liệu đã đi qua `Tee-Object`. So sánh với Unix `tee` vận chuyển các byte trên stdin/stdout. Thử `-Append` trên một file thử nghiệm và quan sát kết quả.

### Bài G — Lỗi vận hành: có log nhưng build thất bại

Một CI step Bash dùng:

```bash
build-tool 2>&1 | tee build.log
echo 'Pipeline done'
```

Nếu `build-tool` thoát mã khác 0 nhưng `tee` ghi file thành công, script có thể không phát hiện đúng lỗi. Hãy đề xuất cách dùng `set -o pipefail` hoặc `PIPESTATUS` và cách báo lỗi, đồng thời cân nhắc trường hợp `tee` không ghi được file hoặc downstream đóng sớm. Không giả định `build-tool` là lệnh có sẵn: đây là ví dụ kiến trúc CI cần thay bằng chương trình thật.

**Kết quả cần đạt:** người học biết dùng `tee` để **sao chép dữ liệu ra terminal và nhiều file**, chọn đúng giữa ghi đè và append, chủ động xử lý stdout/stderr và nơi đặt `tee` trong pipeline, không bỏ sót mã thoát và lỗi ghi log, hiểu giới hạn của PowerShell `Tee-Object` và CMD, và áp dụng vào script/CI an toàn, dễ kiểm tra.
