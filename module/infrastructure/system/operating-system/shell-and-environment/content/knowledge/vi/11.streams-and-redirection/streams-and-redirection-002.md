# File descriptor trong shell kiểu POSIX

> **Chương:** Luồng và chuyển hướng
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi bạn chạy một lệnh trong terminal, kết quả thông thường hiển thị trên màn hình; thông báo lỗi cũng có thể xuất hiện ở đó. Tuy nhiên, hai loại thông tin này **không nhất thiết đi qua cùng một luồng**. Trong môi trường Unix/POSIX, tiến trình sử dụng các số nguyên nhỏ gọi là **file descriptor (FD)** để tham chiếu những đối tượng I/O đang mở. Theo quy ước, descriptor `0` là **standard input**, `1` là **standard output**, và `2` là **standard error**.

Nhờ mô hình đó, shell có thể chuyển kết quả thành tệp bằng `>`, lấy dữ liệu từ tệp bằng `<`, gửi lỗi vào tệp riêng với `2>`, hoặc ghép stderr với stdout bằng `2>&1`. Muốn viết script đáng tin cậy, bạn cần hiểu **descriptor nào đang trỏ tới đâu tại thời điểm shell áp dụng chuyển hướng**, thay vì chỉ nhớ cú pháp lệnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích file descriptor là gì và phân biệt descriptor với đường dẫn/tệp trên đĩa.
2. Nhận diện ba descriptor chuẩn `0` (stdin), `1` (stdout), `2` (stderr).
3. Đọc và viết đúng cú pháp POSIX `>`, `>>`, `<`, `2>`, `2>>`, `n>&m`, `n<&m` và thao tác đóng descriptor.
4. Dự đoán sự khác nhau giữa `>file 2>&1` và `2>&1 >file` dựa trên **thứ tự trái sang phải**.
5. Kết nối pipeline với stdout/stdin và quyết định stderr có nên đi vào pipeline không.
6. Mở, sử dụng, sao chép và đóng descriptor bổ sung như `3` trong shell script.
7. Dùng descriptor cho log, dữ liệu và lỗi mà không làm thất lạc thông báo chẩn đoán hoặc ghi đè tệp ngoài ý muốn.
8. Phân biệt cơ chế POSIX với những cú pháp mở rộng của Bash và hệ stream của PowerShell.

## 2. File descriptor là gì?

Một **file descriptor** là số nguyên mà tiến trình dùng như một tay nắm (*handle*) để làm việc với tài nguyên I/O đã mở. Tài nguyên đó có thể là:

- Tệp thông thường trên đĩa.
- Đầu đọc hoặc đầu ghi của **pipe**.
- Thiết bị terminal.
- Socket hoặc những đối tượng I/O khác do hệ điều hành cung cấp.

Descriptor **không phải tên tệp**. Tên `report.txt` là một đường dẫn trong hệ thống tệp; descriptor `3` chỉ là số được tiến trình dùng để tham chiếu một tài nguyên đã mở. Nếu chương trình mở `report.txt` bằng một lời gọi hệ thống phù hợp, hệ điều hành có thể trả về FD `3` hoặc một số khác. Descriptor được đánh số **theo từng tiến trình**; FD `3` của tiến trình A không tự là FD `3` cùng tài nguyên trong tiến trình B.

### Mô hình đơn giản

```mermaid
flowchart LR
    subgraph P["Một tiến trình"]
        A["FD 0 — stdin"]
        B["FD 1 — stdout"]
        C["FD 2 — stderr"]
        D["FD 3 — tùy chọn"]
    end
    X["Terminal / tệp / pipe"] --> A
    B --> Y["Terminal / tệp / pipe"]
    C --> Z["Terminal / tệp / pipe"]
    D -.-> W["Tài nguyên I/O bổ sung"]
```

Các mũi tên chỉ **hướng sử dụng thường gặp** của luồng, không bắt buộc descriptor chỉ được gắn với một loại thiết bị. Ví dụ stdin có thể lấy từ một tệp và stdout có thể ghi vào pipe, trong khi stderr vẫn trỏ đến terminal.

> **Ghi nhớ:** FD mô tả một kênh I/O **đang mở** trong tiến trình. Shell chuyển hướng bằng cách thay đổi descriptor và tài nguyên mà descriptor đó tham chiếu trước khi lệnh nhận dữ liệu.

## 3. Ba descriptor chuẩn: 0, 1 và 2

| Descriptor | Tên quy ước | Tên đầy đủ | Vai trò thông thường |
| --- | --- | --- | --- |
| `0` | `stdin` | Standard input | Dữ liệu đầu vào của chương trình. |
| `1` | `stdout` | Standard output | Kết quả thông thường, dữ liệu cần xử lý tiếp. |
| `2` | `stderr` | Standard error | Thông báo lỗi, cảnh báo hoặc chẩn đoán. |

Thông thường, khi khởi chạy lệnh từ terminal tương tác:

- FD `0` nhận đầu vào từ terminal.
- FD `1` hiển thị ra terminal.
- FD `2` cũng hiển thị ra terminal.

Nhưng đó là **cấu hình thường gặp**, không phải thuộc tính cố định của ba descriptor. Khi shell chạy một script với chuyển hướng hoặc pipe, những descriptor này có thể được nối tới tệp, thiết bị khác hoặc tiến trình khác.

### Chương trình tự chọn luồng xuất

Shell không tự phân loại một dòng văn bản là “thông báo lỗi” chỉ dựa trên nội dung. **Chương trình** quyết định ghi thông điệp vào FD `1` hay FD `2`. Ví dụ:

```sh
printf 'Result: OK\n'
printf 'Warning: using default configuration\n' >&2
```

`printf` ở dòng đầu dùng stdout mặc định; dòng sau dùng `>&2` để gửi stdout của **lời gọi printf đó** tới descriptor `2`. Cả hai dòng có thể xuất hiện trên cùng terminal, nhưng chúng đi qua hai kênh logic khác nhau.

Một chương trình cũng có thể in thông báo lỗi lên stdout hoặc dùng stderr để ghi tiến độ; vì vậy quy ước `stdout = dữ liệu`, `stderr = chẩn đoán` là **thiết kế tốt thường được áp dụng**, không phải luật mà kernel ép mọi ứng dụng tuân theo.

## 4. Shell chuyển hướng bằng cách nào?

Một toán tử chuyển hướng là **cú pháp của shell**, được xử lý khi shell chuẩn bị chạy lệnh. Ví dụ:

```sh
some-command > output.txt
```

Shell mở `output.txt` để ghi (hoặc tạo nếu chưa có) và gắn FD `1` của lệnh vào tệp đó; khi chương trình ghi ra stdout, dữ liệu được gửi vào tệp.

Đối với một *simple command* được shell thực thi bình thường, chuyển hướng thường có hiệu lực **trong thời gian lệnh chạy**. Nó không làm cho mọi lệnh được gõ sau đó trong shell tương tác đều tự ghi vào tệp. Có các ngoại lệ có chủ đích như `exec` không có tên chương trình, được trình bày ở mục 11.

### Tại sao phải phân biệt shell và chương trình?

Khi bạn chạy:

```sh
printf '%s\n' 'hello' > output.txt
```

`printf` nhận đối số `'%s\n'` và `'hello'`. Nó **không nhận ký tự `>` như một đối số cần tự diễn giải**, bởi shell đã xử lý toán tử redirection. Cách phân tách này cho phép cùng một chương trình được gọi với stdout hướng ra terminal, tệp hay pipe mà chương trình không cần tự viết lại logic xử lý đầu ra.

## 5. Các toán tử chuyển hướng cơ bản

Bảng sau sử dụng cú pháp thường gặp trong POSIX `sh`:

| Cú pháp | Descriptor tác động | Ý nghĩa |
| --- | --- | --- |
| `command > file` | FD `1` | Mở tệp để ghi stdout; có thể tạo mới hoặc **cắt ngắn tệp cũ**. |
| `command 1> file` | FD `1` | Tương đương trường hợp trên, nêu rõ số descriptor. |
| `command >> file` | FD `1` | Mở tệp để **ghi nối tiếp** vào cuối (append). |
| `command < file` | FD `0` | Lấy stdin từ tệp. |
| `command 0< file` | FD `0` | Tương đương `< file`. |
| `command 2> errors.log` | FD `2` | Ghi stderr vào tệp lỗi, có thể cắt ngắn tệp. |
| `command 2>> errors.log` | FD `2` | Nối thêm stderr vào tệp lỗi. |
| `command 1>&2` | FD `1` | Cho FD `1` tham chiếu nơi FD `2` đang trỏ đến. |
| `command 2>&1` | FD `2` | Cho FD `2` tham chiếu nơi FD `1` đang trỏ đến. |
| `command 3< file` | FD `3` | Mở tệp để đọc thông qua descriptor `3`. |
| `command 3> file` | FD `3` | Mở tệp để ghi thông qua descriptor `3`. |

Ở những câu lệnh như `2>errors.log`, chữ số `2` phải **đứng sát** toán tử `>` để được hiểu là chỉ số FD. Nếu viết `2 > errors.log`, `2` có thể trở thành **một đối số của chương trình**, còn `>` chuyển hướng stdout như thường lệ.

### Dấu nháy bảo vệ tên tệp, không thay đổi toán tử

```sh
log_file='./logs/error log.txt'

# Cú pháp redirection thuộc shell; biến là tên tệp cần quote.
some-command 2>"$log_file"
```

Ví dụ giả định thư mục chứa log tồn tại và có quyền ghi. Toán tử `2>` vẫn là chuyển hướng stderr, còn `"$log_file"` bảo vệ tên tệp chứa khoảng trắng. Không cần quote chính toán tử `2>`.

## 6. Thực hành: tách stdout và stderr vào hai tệp

Để tránh ghi đè dữ liệu của dự án, hãy thực hiện bài thực hành **trong thư mục riêng mới**. Ví dụ dưới đây dùng `mkdir` **không** có `-p` và dừng nếu thư mục `./fd-lab-lesson` đã tồn tại. Tên thư mục là để thực hành; không dùng trên một vị trí đang chứa dữ liệu quan trọng.

Lưu đoạn mã thành `fd-lab.sh` rồi chạy **`sh fd-lab.sh`** trong thư mục thử nghiệm:

```sh
#!/bin/sh

lab='./fd-lab-lesson'

# Tạo thư mục riêng; không ghi vào thư mục cũ nếu tên đã tồn tại.
if ! mkdir "$lab"; then
    printf 'Khong tao duoc thu muc bai tap: %s\n' "$lab" >&2
    exit 1
fi

sh -c '
    printf "RESULT: success\n"
    printf "WARNING: demo only\n" >&2
' > "$lab/stdout.log" 2> "$lab/stderr.log"

printf '%s\n' '--- stdout.log ---'
cat "$lab/stdout.log"

printf '%s\n' '--- stderr.log ---'
cat "$lab/stderr.log"
```

Kết quả dự kiến:

```text
--- stdout.log ---
RESULT: success
--- stderr.log ---
WARNING: demo only
```

Phân tích:

1. Shell tạo một tiến trình `sh -c` mới chạy hai lệnh `printf`.
2. `> "$lab/stdout.log"` gắn FD `1` của lệnh vào tệp thứ nhất.
3. `2> "$lab/stderr.log"` gắn FD `2` vào tệp thứ hai.
4. `printf` không có chuyển hướng riêng ghi vào stdout; `printf ... >&2` ghi vào stderr.
5. `cat` trong shell gọi script đọc lại hai tệp để kiểm tra; nội dung log không bị lẫn.

Bài thực hành chỉ tạo dữ liệu trong thư mục mới `./fd-lab-lesson`; **không tự xóa** thư mục sau khi chạy để bạn kiểm tra lại. Trước khi dọn, hãy xác minh đúng đường dẫn và nội dung, không chạy lệnh xóa đệ quy với biến đường dẫn chưa kiểm tra.

## 7. `>` và `>>`: cắt ngắn khác với nối thêm

Một lỗi phổ biến là nghĩ `>` chỉ “gửi stdout sang tệp” mà không ảnh hưởng nội dung đã có. Thực tế, chuyển hướng đầu ra kiểu `>` thông thường mở tệp theo cách có thể **cắt ngắn về độ dài 0**, ngay cả khi chương trình sau đó chưa in dữ liệu.

```sh
# Chạy trong thư mục thử nghiệm, với đường dẫn do bạn kiểm soát.
printf 'first\n' > sample.log
printf 'second\n' > sample.log
```

Kết quả tệp `sample.log` chỉ còn:

```text
second
```

Ngược lại:

```sh
printf 'first\n' > sample.log
printf 'second\n' >> sample.log
```

cho ra:

```text
first
second
```

### Có cách nào tránh ghi đè ngoài ý muốn?

Nhiều POSIX shell hỗ trợ tùy chọn `noclobber` qua `set -C`:

```sh
(
    set -C
    # Có thể báo lỗi nếu sample.log đã là tệp thông thường tồn tại.
    printf 'new\n' > sample.log
)
```

Dấu ngoặc tròn giới hạn tác động của `set -C` trong subshell. Cơ chế này giảm rủi ro một số trường hợp ghi đè do sơ suất, **không phải bảo đảm bảo mật tuyệt đối** trước race condition hoặc symlink trong môi trường không tin cậy. POSIX có toán tử `>|` để chủ động ghi đè dù đang bật `noclobber`; hãy dùng rất thận trọng.

**Quy tắc thực tế:** Luôn biết rõ tệp nào có thể bị tạo, ghi đè hay append trước khi gọi script trên dữ liệu quan trọng.

## 8. Sao chép descriptor: `n>&m` và `n<&m`

Trong cú pháp POSIX shell:

- `n>&m` thường dùng để **sao chép FD mở để ghi**: descriptor `n` sẽ tham chiếu kênh mà descriptor `m` đang trỏ tới.
- `n<&m` thường dùng để **sao chép FD mở để đọc** tương ứng.
- `n>&-` đóng descriptor `n` theo dạng hướng xuất.
- `n<&-` đóng descriptor `n` theo dạng hướng nhập.

Ví dụ:

```sh
printf 'Message to stderr\n' >&2
```

Nếu không ghi số `n` trước `>&`, shell dùng descriptor đầu ra mặc định `1`; nên `>&2` tương đương `1>&2`. Lệnh `printf` vẫn ghi theo stdout của nó, nhưng stdout đã được nối tới nơi mà stderr đang trỏ.

Một ví dụ khác:

```sh
sh -c 'printf "hello\n"' 1>&2
```

Dữ liệu vốn được in ra stdout của chương trình con giờ đi qua kênh mà FD `2` đang tham chiếu. Điều này hữu ích khi cần gửi **thông điệp chẩn đoán** tới stderr mà không làm nhiễu dữ liệu stdout.

### Sao chép descriptor không phải nối hai tên biến

Khi áp dụng `2>&1`, shell **sao chép tham chiếu FD hiện tại**, không tạo một liên kết tượng trưng động luôn theo dõi mọi thay đổi về sau của FD `1`. Chính vì vậy, **thứ tự** các phép chuyển hướng trên cùng một câu lệnh rất quan trọng.

Ở cấp hệ điều hành, hai descriptor có thể chia sẻ một **open file description** (ví dụ vị trí đọc/ghi và một số trạng thái liên quan) sau thao tác sao chép thích hợp. Đây là một quan hệ I/O của tiến trình, không phải một phép nối chuỗi như `PATH` hay một bản sao nội dung tệp.

## 9. Thứ tự redirection: `>file 2>&1` khác `2>&1 >file`

POSIX shell xử lý các chuyển hướng của một lệnh **từ trái sang phải**. Hai câu lệnh sau vì thế **không tương đương**:

```sh
command >combined.log 2>&1
command 2>&1 >stdout.log
```

Giả sử lúc đầu FD `1` và FD `2` đều trỏ đến terminal.

### 9.1. `>combined.log 2>&1`: hai luồng vào cùng tệp

Thứ tự:

1. `>combined.log`: FD `1` đổi từ terminal sang tệp.
2. `2>&1`: FD `2` được sao chép từ **FD `1` hiện tại**, lúc này đã trỏ tới tệp.

```text
Ban đầu:
FD 1 ──> terminal
FD 2 ──> terminal

Sau >combined.log:
FD 1 ──> combined.log
FD 2 ──> terminal

Sau 2>&1:
FD 1 ──> combined.log
FD 2 ──> combined.log
```

Kết quả: cả stdout và stderr của chương trình được đưa vào `combined.log`.

### 9.2. `2>&1 >stdout.log`: stderr vẫn theo luồng cũ

Thứ tự:

1. `2>&1`: FD `2` được sao chép từ FD `1` **đang trỏ tới terminal**.
2. `>stdout.log`: chỉ FD `1` được đổi sang tệp mới. FD `2` không tự động theo FD `1` vì nó đã nhận tham chiếu trước đó.

```text
Ban đầu:
FD 1 ──> terminal
FD 2 ──> terminal

Sau 2>&1:
FD 1 ──> terminal
FD 2 ──> terminal

Sau >stdout.log:
FD 1 ──> stdout.log
FD 2 ──> terminal
```

Kết quả: stdout vào `stdout.log`, stderr vẫn ra terminal.

### Thí nghiệm cụ thể

```sh
# Chỉ thử trong thư mục riêng của bài học.
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' >combined.log 2>&1

sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 >stdout.log
```

Ở câu lệnh thứ nhất, `combined.log` chứa cả `OUT` và `ERR`. Ở câu lệnh thứ hai, `stdout.log` chỉ chứa `OUT`, còn `ERR` xuất hiện ở **đầu ra hiện đang nối với stdout trước chuyển hướng**, thường là terminal. Nếu lệnh được gọi từ pipeline hoặc môi trường CI, nơi đến ban đầu có thể khác terminal; nguyên tắc vẫn là **tham chiếu được sao chép tại thời điểm chuyển hướng**.

> **Mẹo kiểm tra:** Đọc câu lệnh redirection từ trái sang phải, vẽ lại nơi FD `0`, `1`, `2` đang trỏ sau mỗi bước. Đừng diễn giải `2>&1` thành một lời hứa rằng stderr sẽ luôn theo mọi thay đổi tương lai của stdout.

## 10. Pipeline: stdout của lệnh trước trở thành stdin của lệnh sau

Toán tử pipe `|` kết nối **stdout (FD `1`) của lệnh bên trái** với **stdin (FD `0`) của lệnh bên phải**. Mặc định, stderr của lệnh bên trái **không** đi qua pipe đó.

```mermaid
flowchart LR
    A["Lệnh A: FD 1 stdout"] --> P["Pipe"]
    P --> B["Lệnh B: FD 0 stdin"]
    E["Lệnh A: FD 2 stderr"] --> T["Terminal / kênh lỗi riêng"]
    B --> O["FD 1 của lệnh B"]
```

Ví dụ:

```sh
sh -c '
    printf "alpha\nbeta\n"
    printf "warning: demo\n" >&2
' | grep 'alpha'
```

Kết quả stdout từ `grep` thường là `alpha`, còn `warning: demo` được ghi ra stderr của chương trình đầu, thường vẫn hiển thị trên terminal. `grep` chỉ đọc stdout của lệnh đầu.

### Muốn đưa cả stdout và stderr vào pipe?

Dùng chuyển hướng FD `2` sang FD `1` của **lệnh đầu**:

```sh
sh -c '
    printf "alpha\nbeta\n"
    printf "warning: demo\n" >&2
' 2>&1 | grep 'warning'
```

Ở đây, shell nối stdout của lệnh trái với pipe rồi áp dụng `2>&1`, nên stderr cũng đi vào pipe và `grep` có thể đọc dòng `warning`.

Trong Bash, còn có cú pháp `|&` để đưa stderr vào pipeline trong những ngữ cảnh nhất định; **không nên dùng `|&` trong script yêu cầu POSIX `sh`** nếu chưa xác nhận shell hỗ trợ. Cú pháp `2>&1 |` rõ ý định và dùng được rộng rãi trong shell kiểu POSIX.

### Đừng nhầm kết quả pipeline với mã thoát của mọi lệnh

Trên nhiều shell theo quy tắc pipeline truyền thống, mã thoát của pipeline là mã thoát của **lệnh cuối cùng**. Điều đó có thể che lỗi của lệnh ở đầu pipeline khi lệnh cuối vẫn chạy thành công. Một số shell có tùy chọn như `pipefail`, nhưng tính khả dụng và chi tiết khác nhau; đừng giả định mọi `/bin/sh` hỗ trợ nó.

Nếu tác vụ quan trọng cần kiểm tra lỗi của nhiều lệnh, hãy thiết kế quy trình thu thập mã thoát phù hợp với shell mục tiêu, thay vì chỉ nhìn dữ liệu stdout.

## 11. `exec` có thể thay đổi descriptor của chính shell

Thông thường, redirection gắn với **một lệnh**. Nhưng shell có builtin `exec`. Khi dùng `exec` **không kèm chương trình mới**, các chuyển hướng có thể được áp dụng cho **chính shell đang chạy** và tiếp tục có hiệu lực cho các lệnh sau.

Ví dụ sau cố ý đặt trong subshell `(...)` để **không làm thay đổi stdout của terminal tương tác**:

```sh
(
    exec 3> './fd3-output.log'

    printf 'Data on standard output\n'
    printf 'Data on extra descriptor 3\n' >&3

    exec 3>&-
)
```

Trong subshell:

1. `exec 3> ...` mở tệp cho descriptor `3`.
2. `printf` bình thường ghi qua FD `1`, thường ra terminal.
3. `printf ... >&3` ghi vào tệp đang được FD `3` tham chiếu.
4. `exec 3>&-` đóng FD `3`.

Sau khi subshell kết thúc, trạng thái descriptor của shell cha không bị sửa theo cách trên. Tệp trong ví dụ có thể bị tạo/ghi đè; chỉ chạy trong thư mục thử nghiệm và dùng tên tệp mới.

### `exec command` lại có ý nghĩa khác

```sh
exec some-program
```

Khi có tên chương trình, `exec` thường **thay thế tiến trình shell** bằng chương trình đó nếu thực thi thành công. Đây không phải thao tác “mở thêm một descriptor” mà là thay chương trình đang chạy. Không dùng ví dụ `exec some-program` trong phiên terminal chính chỉ để thử nếu chưa hiểu rằng shell đó có thể bị thay thế.

## 12. Mở, đọc và đóng FD `3`

FD `3` không có vai trò chuẩn bắt buộc như `0`, `1`, `2`; nó thường được script chọn làm kênh bổ sung trong trường hợp đơn giản.

Giả sử có tệp đầu vào riêng của bài tập. Có thể mở nó bằng `3<file` và yêu cầu `read` lấy dữ liệu từ FD `3` bằng `<&3`:

```sh
# Chạy trong thư mục thử nghiệm; tệp có thể được ghi đè.
printf 'first record\nsecond record\n' > './fd-input.txt'

(
    exec 3< './fd-input.txt'

    IFS= read -r first_line <&3
    printf 'Read from FD 3: <%s>\n' "$first_line"

    exec 3<&-
)
```

Kết quả:

```text
Read from FD 3: <first record>
```

Tại sao không phải `<file` cho mỗi lệnh?

- `exec 3<file` mở tệp một lần trong subshell; FD `3` giữ trạng thái đọc.
- `read ... <&3` lấy stdin tạm thời từ nơi FD `3` đang trỏ.
- Nếu đọc lần tiếp theo qua cùng FD đã mở, vị trí đọc đã tiến, nên có thể lấy bản ghi kế tiếp.
- `exec 3<&-` đóng descriptor đọc khi không cần nữa.

### Đọc nhiều dòng qua FD `3`

```sh
(
    exec 3< './fd-input.txt'

    while IFS= read -r line <&3 || [ -n "$line" ]; do
        printf 'Record: <%s>\n' "$line"
    done

    exec 3<&-
)
```

Cú pháp `IFS= read -r line` giúp giữ dấu cách ở đầu/cuối và backslash của dữ liệu. Điều kiện bổ sung `[ -n "$line" ]` xử lý trường hợp dòng cuối không có newline kết thúc. Vòng lặp trên chủ ý chỉ sử dụng FD `3` làm đầu vào, giúp stdin mặc định của các lệnh khác trong script không bị chiếm bởi tệp này.

### Đóng FD sai có thể làm lệnh thất bại

Sau `exec 3<&-`, cố đọc lại từ FD `3` sẽ dẫn đến lỗi descriptor không hợp lệ ở những môi trường phù hợp. Khi chọn một FD bổ sung, hãy quản lý vòng đời **mở → sử dụng → đóng** rõ ràng, đặc biệt nếu script dài hoặc nhiều function cùng dùng FD số nhỏ.

## 13. Sao lưu và khôi phục stdout bằng FD bổ sung

Đôi khi script cần tạm chuyển stdout vào tệp, nhưng vẫn muốn in một thông báo ra **stdout ban đầu**. Có thể sao lưu FD `1` qua FD `3` trước khi đổi nó:

```sh
(
    # FD 3 nhận tham chiếu tới stdout ban đầu.
    exec 3>&1

    # Kể từ đây, stdout của subshell đi vào tệp.
    exec 1> './fd-redirected.log'

    printf 'This goes to the log\n'

    # In qua descriptor 3: đi ra stdout trước khi chuyển hướng.
    printf 'This goes to original stdout\n' >&3

    # Phục hồi stdout từ bản lưu.
    exec 1>&3
    exec 3>&-

    printf 'Stdout restored\n'
)
```

Trong ví dụ, `fd-redirected.log` chứa dòng `This goes to the log`, còn hai dòng thông báo còn lại xuất hiện trên stdout ban đầu của nhóm lệnh.

**Thứ tự có ý nghĩa:** Cần `exec 3>&1` **trước** `exec 1> ...`, nếu không FD `3` sẽ nhận tham chiếu tới stdout đã bị chuyển hướng. Hãy chọn FD dự phòng mà script chưa sử dụng; ví dụ này chỉ minh họa trong một subshell cô lập.

### Vì sao nên dùng subshell cho bài tập?

Nếu chạy trực tiếp:

```sh
exec > './some-file.log'
```

trong shell tương tác, mọi lệnh sau của phiên đó có thể tiếp tục ghi stdout vào tệp, khiến bạn tưởng terminal “không còn hiển thị”. Vì vậy ví dụ thao tác descriptor lâu dài dùng nhóm `(...)` để hạn chế phạm vi.

## 14. Đóng descriptor có giống gửi dữ liệu vào `/dev/null` không?

**Không.** Đóng descriptor và chuyển nó đến thiết bị bỏ dữ liệu là hai hành động khác nhau.

| Cách viết | Ý nghĩa | Hành vi lệnh khi cố ghi |
| --- | --- | --- |
| `command 2>/dev/null` | Stderr được nối tới thiết bị bỏ dữ liệu trên Unix-like. | Lệnh có thể ghi nhưng dữ liệu bị bỏ. |
| `command 2>&-` | Đóng FD `2` cho lệnh. | Lệnh cố ghi stderr có thể gặp lỗi descriptor đã đóng. |
| `command >/dev/null 2>&1` | Cả stdout và stderr đi tới cùng thiết bị bỏ dữ liệu. | Không hiển thị hai luồng. |
| `command 2>/dev/null` và stdout giữ nguyên | Chỉ stderr bị bỏ. | Kết quả stdout vẫn còn. |

`/dev/null` là thiết bị đặc biệt quen thuộc trên hệ Unix-like; nó không phải tên tệp thường trong mọi hệ điều hành. Trên Windows gốc còn có những cơ chế riêng, ví dụ thiết bị `NUL`, và PowerShell có cú pháp/luồng khác.

### Tại sao không nên luôn dùng `2>/dev/null`?

Nó có thể che các thông báo quan trọng: “permission denied”, “file not found”, cấu hình không hợp lệ hoặc sự cố mạng. Hơn nữa, **loại bỏ stderr không tự làm mã thoát trở thành `0`**.

```sh
# Minh họa: một lệnh lỗi vẫn có thể có status thất bại
sh -c 'printf "An error\n" >&2; exit 7' 2>/dev/null
status=$?
printf 'Exit status=%s\n' "$status"
```

Kết quả là `Exit status=7`; thông điệp lỗi đã bị bỏ nhưng script vẫn có thể đọc mã thoát. Cách tốt hơn trong nhiều quy trình là giữ stderr trong log có quyền thích hợp rồi sử dụng mã thoát để quyết định xử lý.

## 15. Chuyển hướng đầu vào và here-document

Đối với stdin, có nhiều cách cung cấp dữ liệu:

```sh
# Đọc dữ liệu từ tệp:
cat < './fd-input.txt'
```

Ở đây shell gắn FD `0` của `cat` vào tệp. Điều này khác với `cat './fd-input.txt'`, nơi chương trình `cat` tự mở tệp từ một **đối số đường dẫn**; đầu ra có thể giống nhau, nhưng cơ chế nhận dữ liệu khác.

### Here-document cũng cung cấp dữ liệu qua stdin

```sh
cat <<'EOF'
Hello from a here-document
Literal $HOME
EOF
```

Nhờ delimiter được quote, `$HOME` không được shell mở rộng trong phần thân. Dữ liệu here-document được cung cấp cho stdin của `cat`, nhưng shell có thể triển khai cách lưu dữ liệu trung gian khác nhau; không cần giả định đây luôn là một tệp đĩa riêng hay pipe cụ thể.

### Đọc dữ liệu vào biến shell

```sh
IFS= read -r name <<'EOF'
Mai Nguyen
EOF

printf 'Name=<%s>\n' "$name"
```

Lệnh `read` nhận dữ liệu từ stdin, lưu vào biến `name` của shell đang chạy. `IFS=` và `-r` được dùng để tránh mất khoảng trắng/backslash khi đó là yêu cầu của dữ liệu. Các chi tiết về `read`, dấu newline cuối và trạng thái trả về cần được xem xét khi xử lý tệp thực tế.

## 16. Chuyển hướng cho nhóm lệnh, function và vòng lặp

Không phải lệnh nào cũng cần lặp lại cùng một chuyển hướng. POSIX shell cho phép áp dụng chuyển hướng cho một **nhóm lệnh**.

### Dùng nhóm ngoặc nhọn

```sh
{
    printf 'First result\n'
    printf 'Second result\n'
    printf 'One warning\n' >&2
} > './group-output.log' 2> './group-errors.log'
```

Trong nhóm này:

- Hai dòng kết quả vào `group-output.log`.
- Thông báo cảnh báo vào `group-errors.log`.
- Cả ba câu lệnh dùng chung chuyển hướng đặt sau dấu `}`.

Nhớ cú pháp `{ ...; }`: cần dấu phân cách lệnh trước dấu `}`. Nhóm ngoặc nhọn thông thường chạy **trong shell hiện tại**, còn nhóm ngoặc tròn `(...)` chạy trong ngữ cảnh **subshell**. Khi nhóm có phép gán biến, hai cách có khác biệt phạm vi dù cú pháp chuyển hướng có thể giống nhau.

### Dùng vòng lặp đọc file

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Read: <%s>\n' "$line"
done < './fd-input.txt'
```

Ở đây, redirection `< file` áp dụng cho **toàn bộ vòng lặp**. Trong nhiều shell, cách này giúp các phép gán biến bên trong `while` còn tồn tại trong shell hiện tại sau vòng lặp; điều đó có thể khác với việc đặt vòng `while` ở phía sau một pipeline vì pipeline có thể tạo subshell.

### Function cũng nhận chuyển hướng tại thời điểm gọi

```sh
produce_report() {
    printf 'OK\n'
    printf 'Diagnostic message\n' >&2
}

produce_report > './report.out' 2> './report.err'
```

Bản thân function không cần “biết” đầu ra đang đi vào terminal hay tệp. Shell thiết lập các descriptor cho lời gọi function phù hợp với chuyển hướng.

## 17. Đường dẫn, quoting và quyền truy cập khi redirection

Chuyển hướng cần tên tệp, nhưng tên tệp có thể chứa khoảng trắng hoặc ký tự đặc biệt. Hãy quote biến đường dẫn:

```sh
output='./logs/report 2026.txt'

# Giả sử thư mục ./logs đã tồn tại và có thể ghi.
printf '%s\n' 'report data' > "$output"
```

Không dùng `> $output` nếu giá trị có thể chứa khoảng trắng hoặc ký tự shell. POSIX có quy tắc mở rộng redirection word riêng, và shell tương tác có thể khác shell không tương tác; **quote tên đường dẫn là thói quen đúng** để tránh phụ thuộc các trường hợp biên.

### Rủi ro do symlink và tên tệp trùng

Shell mở mục tiêu chuyển hướng ở thời điểm chạy. Nếu đường dẫn đích là symlink, việc mở `> "$output"` có thể đi theo liên kết đến **tệp thật ở nơi khác** và cắt ngắn nội dung của nó. Trong các thư mục không tin cậy, còn có rủi ro *time-of-check to time-of-use* khi mục đường dẫn bị thay đổi giữa kiểm tra và mở tệp.

Các nguyên tắc an toàn:

1. Sử dụng thư mục đầu ra do bạn kiểm soát.
2. Kiểm tra rõ quyền và mục tiêu trước khi ghi; với dữ liệu quan trọng, có chiến lược tạo tệp tạm và thay thế an toàn phù hợp.
3. Không coi `set -C` hoặc kiểm tra `[ -e "$file" ]` trước đó là cơ chế chống race condition tuyệt đối.
4. Không in token, mật khẩu hoặc cấu hình nhạy cảm vào stdout/stderr hay log công khai.
5. Xác định người dùng, container, thư mục hiện tại và quyền truy cập của tiến trình trước khi chạy script tự động.

### Descriptor và quyền truy cập

Mở FD bằng `>` có thể thất bại do quyền ghi hoặc thư mục cha không tồn tại; mở FD bằng `<` có thể thất bại nếu tệp thiếu hoặc không có quyền đọc. Khi **redirection thất bại**, câu lệnh dự kiến thường không được chạy theo cách thông thường; shell báo lỗi và trạng thái thất bại cần được kiểm tra.

## 18. Cẩn trọng với thứ tự dữ liệu và buffering khi ghép luồng

Khi dùng `2>&1`, stdout và stderr có thể đi tới cùng một nơi. Tuy nhiên, đừng mặc định rằng thứ tự dòng trong tệp ghép luôn phản ánh chính xác thứ tự các câu lệnh cấp cao của ứng dụng trong mọi hoàn cảnh.

Nguyên nhân:

- Chương trình có thể dùng bộ đệm (*buffering*) khác nhau cho stdout và stderr.
- Nhiều tiến trình có thể ghi xen kẽ vào cùng một pipe hoặc tệp.
- Các phép ghi lớn có thể được chia thành nhiều lần ghi, và quy tắc atomicity phụ thuộc loại đối tượng I/O, kích thước và hệ điều hành.

Ví dụ, việc một chương trình gọi hàm in stdout trước rồi gọi hàm in stderr sau **không đủ** để bảo đảm hai đoạn văn bản xuất hiện đúng thứ tự đó trong mọi log được hợp nhất. Nếu hệ thống cần nhật ký có thứ tự chính xác, hãy dùng cơ chế log chuyên dụng có timestamp/sequence hoặc một luồng ghi duy nhất được đồng bộ theo thiết kế.

### Sao chép cùng file description có hệ quả gì?

Khi FD `2` được sao chép từ FD `1` sau khi FD `1` đã mở tệp, hai descriptor có thể tham chiếu cùng *open file description*. Điều này khác với mở cùng tên tệp bằng hai thao tác độc lập. Tuy nhiên, ngay cả khi tham chiếu chung, mức độ xen kẽ của các bản ghi vẫn cần được thiết kế và kiểm tra; không xem `2>&1` là giải pháp tự động đồng bộ mọi thông điệp.

## 19. File descriptor được truyền sang tiến trình con ra sao?

Khi shell tạo tiến trình con, nó có thể thiết lập descriptor chuẩn và những descriptor khác để tiến trình con sử dụng. Trên Unix-like, tiến trình thường kế thừa các descriptor đang mở theo cơ chế tạo/chạy tiến trình, **trừ những trường hợp được đóng hoặc đánh dấu close-on-exec hay được shell xử lý riêng**.

Điều này lý giải vì sao một chương trình con có thể nhận FD `3` mà shell đã mở:

```sh
(
    exec 3> './extra-stream.log'

    # Shell con ghi qua FD 3 được truyền theo cách gọi này,
    # nếu FD vẫn được giữ mở qua bước tạo/thực thi.
    sh -c 'printf "from child\n" >&3'

    exec 3>&-
)
```

Trên các hệ shell/POSIX thông thường với FD `3` mở theo cách minh họa, tệp có thể nhận dòng `from child`. Tuy nhiên, không nên dựa vào **mọi FD tùy ý** đều được các runtime, shell, công cụ bọc hoặc sandbox chuyển tiếp y nguyên; một số descriptor có thể bị đóng có chủ đích để bảo mật và giảm rò rỉ tài nguyên.

**So sánh với biến môi trường:** Biến môi trường và file descriptor đều là một phần trạng thái tiến trình có thể ảnh hưởng khi khởi chạy con, nhưng chúng **khác bản chất**. Biến môi trường là dữ liệu tên–giá trị; file descriptor là tham chiếu đến kênh I/O đang mở. Con sửa một biến môi trường không tự sửa môi trường cha; con ghi vào một **tệp/pipe được chia sẻ qua FD** lại có thể tác động đến nội dung chung của tài nguyên đó.

### Đóng descriptor đúng lúc

Giữ quá nhiều FD mở có thể gây rò rỉ tài nguyên, giữ pipe chưa đến EOF, giữ socket hoặc tệp không cần thiết. Khi tổ chức script dài và các tiến trình con, hãy đảm bảo descriptor tạm được đóng đúng phạm vi, hoặc sử dụng cơ chế giới hạn kế thừa thích hợp của ứng dụng.

## 20. POSIX sh, Bash và PowerShell: giống ký hiệu chưa chắc giống cơ chế

Một số cú pháp trông gần giống nhau trên các shell, nhưng không được đánh đồng:

| Tác vụ | POSIX `sh` | Bash | PowerShell |
| --- | --- | --- | --- |
| Chuyển stdout vào tệp | `command > file` | Tương tự. | `command > file`, nhưng ngữ nghĩa stream/định dạng tùy lệnh. |
| Chuyển stderr vào tệp | `command 2> errors.log` | Tương tự. | Cũng có `2>`, nhưng đây là **Error stream của PowerShell** trong ngữ cảnh cmdlet. |
| Ghép stderr vào stdout | `command >file 2>&1` | Tương tự; Bash có thêm `&>file`. | Có `2>&1` nhưng làm việc theo mô hình stream/đối tượng của PowerShell; không áp đặt nguyên toàn bộ ngữ nghĩa POSIX. |
| Ghép stdout và stderr vào pipeline | `command 2>&1 | next-command` | Hỗ trợ, Bash còn có `|&`. | Có pipeline và thao tác stream, nhưng các cmdlet truyền **đối tượng**, không phải luôn byte stdout. |
| FD `3` tự mở bằng `exec 3>file` | Có thể dùng với shell POSIX cho FD thích hợp. | Dùng được; còn nhiều dạng mở rộng khác. | Stream số `3` của PowerShell thường là **Warning stream**, không phải cách gọi trực tiếp FD OS số `3`. |
| Bỏ stdout/stderr | `>/dev/null 2>&1` trên Unix-like | Tương tự. | Có `$null`, các stream và cú pháp redirection riêng. |

PowerShell có nhiều stream ở mức ngôn ngữ như Success (`1`), Error (`2`), Warning (`3`), Verbose (`4`), Debug (`5`) và Information (`6`). Đây là các kênh của PowerShell, **không được coi trực tiếp là bảng file descriptor Unix của từng cmdlet**. Đặc biệt, pipeline PowerShell thường chuyển đối tượng giữa cmdlet, còn POSIX pipeline truyền byte giữa các tiến trình.

Khi viết script cho Windows, hãy xác định bạn đang chạy **PowerShell**, **CMD**, **Git Bash**, **WSL** hay một POSIX shell khác. Việc giống vài ký tự như `2>` không có nghĩa mọi quy tắc về thông điệp lỗi, encoding hay pipeline đều tương thích.

## 21. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| Stderr vẫn xuất hiện trên terminal dù đã dùng `>file`. | `>` mặc định chỉ chuyển FD `1`, không chuyển FD `2`. | Sử dụng `2>errors.log` hoặc `>file 2>&1` theo mục đích. |
| `2>&1 >file` không ghép được lỗi vào tệp. | Thứ tự áp dụng là trái → phải; stderr sao chép stdout trước khi stdout đổi sang tệp. | Dùng `>file 2>&1` nếu muốn cả hai luồng vào tệp. |
| Tệp log cũ bị rỗng sau khi chạy. | `>` có thể cắt ngắn tệp trước khi chương trình ghi dữ liệu. | Dùng thư mục tạm, kiểm tra tên tệp; cân nhắc `>>` khi muốn append. |
| `2 >errors.log` hoạt động không như mong muốn. | Chữ số `2` không đứng sát toán tử `>`. | Viết `2>errors.log`. |
| Lệnh `printf ... >&3` báo lỗi. | FD `3` chưa được mở, đã đóng hoặc không được kế thừa. | Mở `3>file`/`exec 3>file` ở đúng ngữ cảnh, quản lý vòng đời FD. |
| Chạy `exec >file` rồi terminal “không in gì”. | Shell hiện tại đã đổi stdout sang tệp. | Thử trong subshell, hoặc thiết kế bước sao lưu/khôi phục stdout. |
| Lỗi không vào pipe. | Pipe thường chỉ nối stdout của lệnh trái. | Dùng `2>&1` cho lệnh trái nếu muốn đưa stderr vào pipe. |
| Pipeline báo thành công dù lệnh đầu lỗi. | Trạng thái pipeline thông thường phản ánh lệnh cuối. | Thiết kế kiểm tra mã thoát thích hợp, xác định shell hỗ trợ tính năng nào. |
| `2>/dev/null` khiến không thấy lỗi nhưng chương trình vẫn thất bại. | Bỏ stderr không thay đổi mã thoát của chương trình. | Ghi stderr ra log phù hợp và kiểm tra `$?`. |
| Hai dòng OUT/ERR xuất hiện không đúng thứ tự mong đợi. | Buffering hoặc các tiến trình ghi xen kẽ. | Dùng cơ chế log có đồng bộ/timestamp khi thứ tự là bắt buộc. |
| Đường dẫn log có dấu cách gây lỗi. | Không quote biến tên tệp hoặc thư mục chưa tồn tại. | Dùng `2>"$log_file"` và xác minh thư mục cha. |
| Chép lệnh `exec 3>file` sang PowerShell rồi không chạy. | Cơ chế FD POSIX khác stream của PowerShell. | Dùng cú pháp và API phù hợp với PowerShell hoặc chương trình native. |

## 22. Tình huống thực tế: tách kết quả máy đọc và thông báo chẩn đoán

Một script thực thi công cụ kiểm tra dữ liệu muốn:

- Ghi các bản ghi kết quả vào stdout để một chương trình khác có thể đọc.
- Ghi tiến độ hoặc cảnh báo vào stderr để người vận hành biết chuyện gì đang xảy ra.
- Để chương trình gọi kiểm tra mã thoát nhằm phân biệt thành công/thất bại.

Mẫu POSIX `sh` đơn giản:

```sh
#!/bin/sh

printf 'id,status\n'
printf '101,ok\n'
printf '102,ok\n'

printf 'Diagnostic: processed two records\n' >&2

# Demo thành công. Không thực hiện xử lý dữ liệu thật.
exit 0
```

Khi chạy trực tiếp, hai loại dòng có thể cùng xuất hiện trên terminal. Nhưng bên gọi có thể tách chúng:

```sh
# Giả sử script trên đã được lưu thành report-demo.sh.
sh ./report-demo.sh > './data.csv' 2> './run.log'
status=$?

printf 'Report exit status: %s\n' "$status"
```

Kết quả mong đợi:

- `data.csv` chỉ chứa dữ liệu dạng CSV.
- `run.log` chứa dòng chẩn đoán.
- `status` bằng `0` trong ví dụ minh họa.

Trong một pipeline:

```sh
sh ./report-demo.sh | grep ',ok'
```

`grep` nhận các dòng stdout, không nhận diagnostic stderr. Nếu lệnh đang gọi cần giữ dữ liệu máy đọc sạch, **không dùng `2>&1` một cách máy móc**, vì điều đó đưa cả log vào kênh dữ liệu.

### Thiết kế tốt cần cả nội dung và exit status

Không thể kết luận một chương trình thành công chỉ vì stdout không rỗng. Nó có thể in một phần dữ liệu rồi thất bại; cũng có chương trình thành công mà không in gì. Trong script đáng tin cậy, **luồng dữ liệu**, **luồng chẩn đoán** và **mã thoát** có vai trò khác nhau, cần được dùng kết hợp.

## 23. Bài tập tự kiểm tra

### Bài 1 — Ba descriptor mặc định

**Hỏi:** Trong tiến trình Unix/POSIX thông thường, FD `0`, `1`, `2` lần lượt được dùng vào mục đích gì?

**Đáp án gợi ý:** `0` là stdin, `1` là stdout, `2` là stderr. Chúng thường nối với terminal ở phiên tương tác nhưng có thể được chuyển tới tệp hoặc pipe.

### Bài 2 — Dự đoán hai tệp log

```sh
sh -c '
    printf "HELLO\n"
    printf "ERROR\n" >&2
' > out.log 2> err.log
```

**Hỏi:** Mỗi tệp chứa gì?

**Đáp án gợi ý:** `out.log` chứa `HELLO`, `err.log` chứa `ERROR`, nếu redirection và các thao tác ghi thành công.

### Bài 3 — Thứ tự trái sang phải

So sánh:

```sh
some-command >all.log 2>&1
some-command 2>&1 >only-out.log
```

**Hỏi:** Câu nào đưa cả stdout và stderr vào cùng tệp khi FD ban đầu trỏ tới terminal?

**Đáp án gợi ý:** Câu đầu. `2>&1` phải đến **sau** khi stdout được chuyển vào `all.log` thì stderr mới nhận tham chiếu đó. Câu thứ hai giữ stderr trên kênh stdout ban đầu.

### Bài 4 — Gửi dữ liệu vào stderr

**Hỏi:** Viết câu lệnh `printf` in `warning` qua stderr thay vì stdout.

**Đáp án gợi ý:**

```sh
printf 'warning\n' >&2
```

### Bài 5 — Pipe và stderr

```sh
sh -c 'printf "OK\n"; printf "WARN\n" >&2' | grep WARN
```

**Hỏi:** Tại sao `grep` thường không nhận được dòng `WARN`? Viết lại để `grep` có thể đọc cả stderr.

**Đáp án gợi ý:** Pipe mặc định nối stdout của lệnh trái tới stdin của `grep`, không nối stderr. Có thể dùng:

```sh
sh -c 'printf "OK\n"; printf "WARN\n" >&2' 2>&1 | grep WARN
```

### Bài 6 — Mở FD `3`

**Hỏi:** Trong một subshell POSIX, làm sao mở FD `3` để ghi vào `extra.log`, ghi một dòng qua FD này, rồi đóng nó?

**Đáp án gợi ý:**

```sh
(
    exec 3>extra.log
    printf 'extra\n' >&3
    exec 3>&-
)
```

### Bài 7 — Phân biệt đóng và bỏ dữ liệu

**Hỏi:** `2>/dev/null` và `2>&-` có giống nhau không?

**Đáp án gợi ý:** Không. Cách đầu nối stderr vào thiết bị bỏ dữ liệu; cách sau đóng FD `2`. Một chương trình cố ghi vào descriptor đã đóng có thể gặp lỗi.

### Bài 8 — `>` và `>>`

**Hỏi:** Hai lệnh sau sẽ để lại gì trong `log.txt`?

```sh
printf 'one\n' > log.txt
printf 'two\n' >> log.txt
```

**Đáp án gợi ý:** Hai dòng `one` và `two` nếu không có lỗi. Lệnh đầu tạo/cắt ngắn tệp, lệnh sau append.

### Bài 9 — Giữ log chẩn đoán sạch

Một script dùng stdout để xuất JSON cho chương trình khác, còn stderr để in tiến độ. Bạn muốn gọi nó trong pipeline mà không làm JSON bị lẫn tiến độ.

**Hỏi:** Nên dùng `script | parser` hay `script 2>&1 | parser`?

**Đáp án gợi ý:** Dùng `script | parser` nếu parser chỉ nên đọc JSON ở stdout; giữ stderr tách biệt hoặc chuyển vào log riêng. `2>&1 | parser` sẽ đưa cả chẩn đoán vào kênh dữ liệu.

### Bài 10 — Vấn đề mã thoát

**Hỏi:** Nếu một lệnh in lỗi qua stderr rồi trả mã thoát `7`, dùng `2>/dev/null` có làm nó thành công không?

**Đáp án gợi ý:** Không. Chuyển hướng chỉ thay đổi nơi dữ liệu được gửi. Mã thoát vẫn phản ánh kết quả chương trình, và bên gọi cần kiểm tra `$?` hoặc cấu trúc `if command; then ... else ... fi`.

## 24. Ghi nhớ

- **File descriptor** là số trong tiến trình tham chiếu một tài nguyên I/O đang mở; FD `0`, `1`, `2` thường dành cho stdin, stdout, stderr.
- **`>`, `>>`, `<`, `2>`** chuyển hướng từng descriptor, không phải biến tên–giá trị. Dùng `>` thận trọng vì nó có thể ghi đè nội dung tệp.
- **`2>&1` sao chép nơi FD `1` đang trỏ** sang FD `2` tại thời điểm chuyển hướng; **thứ tự trái sang phải là quyết định**: `>file 2>&1` khác `2>&1 >file`.
- **Pipe `|` thường nối stdout bên trái với stdin bên phải**. Muốn đưa stderr vào pipe cần chuyển hướng có chủ đích; không luôn luôn ghép log vào dữ liệu.
- **`exec 3>file` có thể mở descriptor bổ sung cho shell hiện tại**; đóng bằng `exec 3>&-`. Hãy thử trong subshell để tránh làm thay đổi terminal.
- **Luồng dữ liệu, luồng lỗi và mã thoát là ba khái niệm khác nhau**. Chuyển hướng stderr vào `/dev/null` không biến lỗi thành thành công.
- **POSIX sh, Bash và PowerShell có cơ chế stream khác nhau**; dùng đúng cú pháp theo shell đang chạy, quote đường dẫn và bảo vệ tệp log quan trọng.

Hiểu cách FD hoạt động giúp bạn xây pipeline sạch, lưu log riêng, kiểm soát tiến trình, kiểm tra lỗi và tự động hóa công việc hệ điều hành một cách minh bạch, an toàn và dễ chẩn đoán.
