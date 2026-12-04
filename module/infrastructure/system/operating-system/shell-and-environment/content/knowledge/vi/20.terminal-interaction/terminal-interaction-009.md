# Phân biệt chạy có terminal và đầu vào bị chuyển hướng

## 1. Cùng một chương trình, hai môi trường sử dụng rất khác nhau

Hãy xét một script yêu cầu người dùng nhập tên:

```sh
#!/bin/sh
printf 'Nhập tên: '
IFS= read -r name
printf 'Xin chào, %s!\n' "$name"
```

Khi khởi chạy từ terminal tương tác, người dùng có thể nhìn thấy lời nhắc, gõ tên rồi nhấn Enter. Nhưng nếu chạy:

```sh
printf '%s\n' 'Minh' | sh ./hello.sh
sh ./hello.sh < './name.txt'
```

thì lệnh `read` **không đọc từ bàn phím** mà đọc từ **stdin được nối bằng pipe** hoặc tệp `name.txt`. Lời nhắc vẫn có thể hiện lên màn hình do stdout chưa được đổi hướng, khiến người quan sát nhầm rằng script đang chờ nhập từ người dùng.

Nguy hiểm hơn, nếu stdin đã ở **EOF** (không còn dữ liệu) mà script không kiểm tra trạng thái `read`, biến `name` có thể rỗng hoặc bị dùng sai; nếu script chờ một prompt từ CI/cron mà không có ai nhập, job có thể thất bại hoặc bị treo.

Bài thuộc chương **Tương tác terminal** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Mục tiêu module là làm chủ shell, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, viết script, kiểm soát tiến trình và phân biệt Bash với PowerShell để tự động hóa công việc **an toàn, dễ kiểm tra**.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **terminal/TTY**, **standard input (fd 0)**, stdout (fd 1), stderr (fd 2) và **stdin bị chuyển hướng**.
2. Kiểm tra stdin có gắn terminal bằng `[ -t 0 ]` trong POSIX sh/Bash và hiểu vì sao **có terminal không đồng nghĩa stdin là terminal**.
3. Thiết kế script có hai đường đi rõ ràng: **interactive** có lời nhắc và **non-interactive** nhận dữ liệu qua tham số, tệp hoặc pipe.
4. Xử lý `read` an toàn: trích dữ liệu, EOF, dòng không có newline cuối, khoảng trắng, thời hạn chờ và mã thoát.
5. Tách lời nhắc/chẩn đoán khỏi stdout khi stdout là dữ liệu của pipeline.
6. Nhận biết ảnh hưởng của SSH, CI/CD, cron, container, tiến trình nền và môi trường Windows PowerShell/CMD.
7. Kiểm thử không tương tác để script không phụ thuộc vào bàn phím hoặc màn hình không tồn tại.

## 2. Mô hình ba luồng chuẩn và terminal

Với tiến trình POSIX thông thường:

| File descriptor | Tên | Vai trò mặc định thường gặp |
|---:|---|---|
| **0** | stdin | Nguồn dữ liệu chương trình đọc |
| **1** | stdout | Kết quả chương trình phát ra |
| **2** | stderr | Thông báo lỗi, lời nhắc và thông tin chẩn đoán |

Khi một tiến trình được chạy trực tiếp từ terminal, ba descriptor **thường** cùng gắn với thiết bị terminal. Nhưng đây là thiết lập của shell/tiến trình cha, **không phải quy tắc bắt buộc**. Chỉ cần chuyển hướng một descriptor, ba luồng có thể đi tới ba nơi khác nhau.

```mermaid
flowchart LR
    T["Terminal người dùng"] -->|"Trường hợp A: fd 0"| P["Chương trình"]
    P -->|"fd 1"| T
    P -->|"fd 2"| T
    F["Tệp hoặc lệnh producer"] -->|"Trường hợp B: fd 0"| Q["Chương trình"]
    Q -->|"fd 1"| O["Terminal hoặc pipe/tệp"]
    Q -->|"fd 2"| E["Terminal hoặc log"]
```

**Terminal** có chức năng đặc biệt mà một tệp thường không có: hỗ trợ nhập phím, echo ký tự, chế độ canonical/raw, tốc độ hiển thị, xử lý các ký tự điều khiển (như Ctrl+C) và khái niệm foreground process group khi môi trường hỗ trợ.

Một **pipe** cũng là luồng byte nhưng không tự cung cấp khả năng nhập tương tác, edit dòng hoặc terminal job control. Một **tệp thường** có thể đọc tới EOF mà không chờ người nhập mới. Vì vậy việc phát hiện đúng **loại nguồn stdin** giúp chương trình chọn cách xử lý hợp lý.

### 2.1. Phân biệt ba khái niệm thường bị đánh đồng

- **Chương trình đang chạy trong phiên có terminal:** có thể tồn tại controlling terminal của process/session.
- **stdin đang gắn với terminal:** fd 0 hiện tham chiếu thiết bị terminal; đây là điều `[ -t 0 ]` có thể kiểm tra.
- **Người dùng hiện sẵn sàng tương tác:** không được bảo đảm chỉ bằng hai điều trên; terminal có thể bị đóng, người dùng không có mặt hoặc chương trình đang ở background.

Một script có thể có controlling terminal nhưng stdin bị chuyển hướng từ file. Ngược lại, một chương trình chạy dưới pseudo-terminal (PTY) do SSH/container cấp có thể thấy stdin là terminal dù không có người thật đang gõ.

### 2.2. Chuyển hướng từng luồng là độc lập

```sh
# Không đổi stdout/stderr; chỉ stdin lấy từ file.
sh ./consumer.sh < './input.txt'

# Stdin đến từ pipe; stdout vẫn có thể là terminal.
printf 'hello\n' | sh ./consumer.sh

# Chỉ stdout ghi sang file; stdin vẫn có thể là terminal.
sh ./consumer.sh > './result.txt'

# Stdin từ file, stdout vào file, stderr vẫn hiện terminal.
sh ./consumer.sh < './input.txt' > './result.txt'

# Chuyển stderr vào log độc lập.
sh ./consumer.sh < './input.txt' > './result.txt' 2> './error.log'
```

Đường dẫn ở ví dụ là tệp giả định; chỉ chạy trong **thư mục thử nghiệm**, vì toán tử `>` có thể tạo/cắt rỗng một tệp đích **trước** khi script thực thi. Tránh ghi đè dữ liệu quan trọng chỉ để thử redirection.

## 3. Phát hiện stdin có phải TTY bằng `[ -t 0 ]`

Trên POSIX sh và Bash, builtin `test` hay `[ ... ]` hỗ trợ kiểm tra descriptor có gắn terminal hay không:

```sh
#!/bin/sh

if [ -t 0 ]; then
    printf 'stdin đang gắn terminal\n' >&2
else
    printf 'stdin KHÔNG gắn terminal (file/pipe/EOF/...)\n' >&2
fi
```

`-t 0` kiểm tra file descriptor **0**, **không** kiểm tra “chương trình có được mở từ một cửa sổ terminal hay không” theo suy đoán. Khi stdin là file, pipe hoặc đã bị đóng, kết quả thường là false.

### 3.1. Thử trên terminal, tệp và pipe

Giả sử lưu đoạn trên thành `detect-stdin.sh`:

```sh
# Chạy trực tiếp trong shell tương tác có stdin là terminal.
sh ./detect-stdin.sh

# Nguồn stdin là file.
sh ./detect-stdin.sh < './sample.txt'

# Nguồn stdin là pipe.
printf '%s\n' data | sh ./detect-stdin.sh

# Không cung cấp stdin hữu ích.
sh ./detect-stdin.sh < /dev/null
```

Ở lệnh đầu, kết quả sẽ là true **chỉ khi terminal thực sự đang nối với fd 0**. Khi chạy qua trình chạy lệnh, IDE, CI hoặc terminal không tương tác, kể cả lệnh đầu cũng có thể báo false. Ba lệnh còn lại thông thường báo false.

### 3.2. Kiểm tra stdin, stdout và stderr riêng

```sh
#!/bin/sh

for fd in 0 1 2; do
    if [ -t "$fd" ]; then
        printf 'fd %s: TTY\n' "$fd"
    else
        printf 'fd %s: NOT TTY\n' "$fd"
    fi
done
```

Với script này, có thể thử:

```sh
sh ./inspect-fds.sh
sh ./inspect-fds.sh < ./sample.txt
sh ./inspect-fds.sh > ./fd-report.txt
sh ./inspect-fds.sh 2> ./fd-error.txt
```

| Kịch bản trong phiên terminal thông thường | fd 0 | fd 1 | fd 2 |
|---|---|---|---|
| Chạy trực tiếp | TTY | TTY | TTY |
| `< sample.txt` | Không TTY | TTY | TTY |
| `> report.txt` | TTY | Không TTY | TTY |
| `2> error.txt` | TTY | TTY | Không TTY |
| `producer \| consumer` với consumer cuối | Không TTY ở consumer | Tùy đích stdout | Tùy đích stderr |

Đây là **kỳ vọng điển hình**, không phải bảng đúng trong mọi CI/container. Thực tế phụ thuộc cha đã cấu hình descriptor nào trước khi gọi script.

### 3.3. Không dùng một descriptor để suy ra descriptor khác

Sai:

```sh
# stdout vẫn là terminal, nhưng stdin có thể đến từ pipe.
if [ -t 1 ]; then
    printf 'Cứ hỏi người dùng vì có terminal\n'
    read answer
fi
```

Khi chạy `printf 'x\n' | sh ./script.sh`, stdout có thể vẫn là TTY (fd 1) nhưng stdin (fd 0) đến từ pipe. `read` sẽ đọc `x`, không đọc bàn phím. **Quyết định có hỏi từ stdin dựa trên `-t 0`, không dựa riêng vào `-t 1`.**

## 4. Các kiểu nguồn stdin: file, pipe, here-document, EOF

### 4.1. Tệp và pipe đều không phải TTY nhưng hành vi có thể khác

Trong cả hai trường hợp dưới đây, `[ -t 0 ]` của consumer thường trả false:

```sh
# File: dữ liệu đã có sẵn trên hệ thống tệp.
sh ./consumer.sh < './input.txt'

# Pipe: dữ liệu có thể được producer tạo dần.
printf '%s\n' 'first' 'second' | sh ./consumer.sh
```

Tuy nhiên, **“stdin không phải TTY” không có nghĩa “đã có toàn bộ dữ liệu ngay lập tức”**. Một pipe có thể chưa nhận byte nào vì producer đang xử lý, mạng đang chậm hoặc một process khác giữ phía ghi; `read` có thể **bị chặn** chờ. Ngược lại, tệp thường có thể trả dữ liệu hoặc EOF ngay.

| Nguồn stdin | Có thể chờ dữ liệu tương lai? | Có thể có EOF ngay? | Điều cần chú ý |
|---|---|---|---|
| Terminal/PTY | Có, chờ người hoặc ứng dụng điều khiển | Có, khi terminal đóng hoặc có thao tác EOF | Prompt, echo, tín hiệu và quyền truy cập |
| Tệp thường | Thường không chờ người nhập | Có, tệp rỗng hoặc đã đọc hết | Encoding, newline cuối, kích thước |
| Pipe | Có, nếu vẫn còn writer | Có, khi các writer đã đóng | Producer chậm, kết thúc sớm, broken pipe |
| FIFO/named pipe | Có, tùy cách mở và writer/reader | Có thể, tùy trạng thái mở | Deadlock và điều phối nhiều process |
| `/dev/null` | Không, trên Unix bình thường | Có, ngay | Dùng để báo “không có input” |

Không dùng `-t` để suy ra “sẽ không block”: nó chỉ kiểm tra kết nối terminal. Nếu tác vụ có giới hạn thời gian, cần chính sách timeout ở **tầng đọc/điều phối** phù hợp.

### 4.2. Here-document và here-string

POSIX sh hỗ trợ **here-document**:

```sh
cat <<'INPUT'
first
second
INPUT
```

Phần `<<'INPUT'` cung cấp dữ liệu từ đoạn văn bản trong script cho stdin của `cat`, không cần người nhập qua terminal. Dấu quote ở delimiter ngăn shell mở rộng biến, command substitution và các dạng expansion liên quan trong nội dung heredoc theo quy tắc của shell.

Bash còn hỗ trợ **here-string**:

```bash
read -r value <<< 'one line'
printf 'value=%s\n' "$value"
```

`<<<` **không thuộc POSIX sh**; không dùng nguyên xi trong script `#!/bin/sh`. Bash here-string cung cấp đầu vào kèm newline phù hợp, trong khi `read` đọc một dòng.

### 4.3. Không nhầm đường nhập và đường xuất trong pipeline

```sh
printf 'alpha\nbeta\n' | sort > './sorted.txt'
```

Ở ví dụ này:

- `sort` có **stdin từ pipe**, không từ bàn phím.
- `sort` có **stdout vào file**, không phải terminal.
- stderr của `sort` vẫn có thể là terminal.
- `sorted.txt` có thể bị tạo/cắt trước khi `sort` thực thi.

Khi producer lỗi, consumer có thể nhận EOF sớm rồi kết thúc. Việc đã đọc tới EOF không tự chứng minh producer hoàn thành thành công; trên Bash có thể cân nhắc `pipefail` hoặc thu mã từng phần tử, tùy yêu cầu.

## 5. Đọc một dòng đúng cách: `IFS= read -r`, EOF và newline

Trong POSIX shell, cú pháp nền tảng để đọc một dòng là:

```sh
IFS= read -r line
```

`IFS=` giúp giữ nguyên khoảng trắng đầu/cuối theo cách `read` phân tách trường; `-r` ngăn dấu backslash bị xử lý như ký tự escape của `read`. Khi cần bảo toàn giá trị, đặc biệt là tên tệp, đây là mẫu dễ dự đoán hơn `read line` trần.

### 5.1. Phải xử lý trạng thái của `read`

```sh
if IFS= read -r line; then
    printf 'Nhận một dòng: <%s>\n' "$line"
else
    printf 'EOF trước khi đọc được dòng đầy đủ\n' >&2
fi
```

`read` thường trả 0 khi đọc được dòng kết thúc bằng delimiter (thường newline). Khi EOF xảy ra trước delimiter, nó có thể trả khác 0 **dù đã gán một phần nội dung vào biến**. Vì vậy, nếu chấp nhận dòng cuối không có newline, không được bỏ giá trị mà `read` đã thu.

Ví dụ đọc toàn bộ dòng, kể cả dòng cuối không có newline:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Dòng: <%s>\n' "$line"
done < './input.txt'
```

Mẫu này phù hợp dữ liệu văn bản được chia dòng. Nó không bảo toàn byte NUL hoặc mọi byte nhị phân; nếu ứng dụng cần đọc dữ liệu nhị phân, dùng công cụ/API hỗ trợ byte stream thay vì nhồi dữ liệu vào biến shell.

### 5.2. “Không có dòng” khác “dòng rỗng”

| Nội dung nguồn | `read` lần đầu thường nhận | Trạng thái cần phân biệt |
|---|---|---|
| Tệp 0 byte | Không có dòng | EOF |
| Tệp chứa một ký tự newline | Dòng rỗng | Đọc thành công, giá trị rỗng |
| Tệp có `abc` và newline | `abc` | Dòng đầy đủ |
| Tệp chứa `abc` không có newline | `abc` | Giá trị có nội dung nhưng `read` có thể trả nonzero do EOF |
| Pipe writer chưa gửi dữ liệu và chưa đóng | Chưa có dòng | `read` có thể chờ |

Nếu tên người dùng hoặc mật khẩu **không được rỗng**, script phải kiểm tra nội dung ngoài việc kiểm tra `read` có trả 0. Nếu dòng rỗng là dữ liệu hợp lệ (ví dụ CSV), không được tự động coi nó là lỗi.

### 5.3. Đừng đọc dữ liệu từ command substitution khi cần giữ newline cuối

```sh
value=$(cat './input.txt')
```

Command substitution loại bỏ các newline cuối theo quy tắc shell. Nó cũng không dùng được để bảo toàn byte NUL trong biến shell. Khi yêu cầu xử lý **dòng hoặc byte chính xác**, nên đọc trực tiếp từ fd 0 hoặc tệp, giữ hợp đồng định dạng rõ ràng.

## 6. Thiết kế lời nhắc không làm bẩn stdout

Nếu stdout của script phải đi vào pipe hoặc file dữ liệu, lời nhắc như `Nhap gia tri:` không được chen vào stdout:

```sh
# Có nguy cơ làm bẩn dữ liệu:
printf 'Nhập tên: '
IFS= read -r name
printf '%s\n' "$name"
```

Khi chạy `./script.sh > result.txt`, file kết quả có thể chứa cả chữ `Nhập tên:` và giá trị — khiến parser downstream hỏng.

Lời nhắc nên đi **stderr**, chỉ khi thật sự đang chạy chế độ tương tác:

```sh
if [ -t 0 ]; then
    printf 'Nhập tên: ' >&2
    if ! IFS= read -r name; then
        printf '\nKhông đọc được đầu vào\n' >&2
        exit 2
    fi
else
    printf 'Đang đọc tên từ stdin không tương tác\n' >&2
    if ! IFS= read -r name; then
        printf 'Không có dòng đầu vào đầy đủ\n' >&2
        exit 2
    fi
fi

printf '%s\n' "$name"
```

Mẫu trên cố ý **từ chối dòng cuối không có newline** do `read` trả khác 0; nếu hợp đồng cần chấp nhận nó, phải xử lý khác như mục 5.1. Quan trọng hơn, mã `! read` trong nhánh trên chỉ kiểm tra thành công/thất bại, không lấy mã chi tiết của chính `read` — khi cần ghi số lỗi, lưu `$?` với cách viết không đảo trạng thái.

### 6.1. Chỉ hiển thị màu khi stdout thực sự là terminal

Nguyên tắc chọn thiết bị cần dựa trên **đích của thông tin**:

- **Cần hỏi từ stdin:** kiểm tra `[ -t 0 ]`.
- **Có thể tô màu/định dạng dữ liệu xuất stdout:** kiểm tra `[ -t 1 ]` và yêu cầu nội dung/khả năng terminal.
- **Muốn ghi chẩn đoán tương tác lên stderr:** kiểm tra `[ -t 2 ]` nếu hiệu ứng chỉ có ý nghĩa với TTY.

Ví dụ:

```sh
if [ -t 1 ]; then
    printf '%s\n' 'stdout là terminal; có thể cân nhắc định dạng tương tác'
else
    printf '%s\n' 'stdout không là terminal; xuất plain text ổn định'
fi
```

`-t 1` là **điều kiện cần nhưng chưa đủ** cho ANSI color; còn phụ thuộc biến `TERM`, khả năng terminal, lựa chọn `NO_COLOR`, yêu cầu accessibility và chính sách API. Khi xuất JSON/CSV/machine-readable, nên bỏ màu/bảng trang trí ngay cả khi stdout là TTY.

## 7. Script POSIX sh hoàn chỉnh: chọn nguồn nhập có chủ ý

Đây là một ví dụ **chạy được trên POSIX sh** (không cần arrays hoặc `[[ ... ]]` của Bash). Công cụ chỉ đọc **một tên** rồi in **một dòng kết quả**; không ghi đè tệp và không gọi ứng dụng ngoài.

**Hợp đồng CLI:**

```text
Usage: greet.sh [--name VALUE | --file PATH | --stdin]

--name VALUE   Sử dụng giá trị đối số, không đọc stdin.
--file PATH    Đọc dòng đầu tiên của tệp.
--stdin        Bắt buộc đọc dòng đầu từ stdin.
--help         In hướng dẫn, trả mã 0.

Không truyền chế độ:
  - Nếu stdin là TTY: hiện prompt và đọc một dòng.
  - Nếu stdin không là TTY: đọc một dòng, không hiện prompt.

Thành công: một dòng dữ liệu trên stdout, mã 0.
Lỗi: thông báo trên stderr, mã khác 0.
```

**Script `greet.sh`:**

```sh
#!/bin/sh

usage() {
    printf 'Usage: %s [--name VALUE | --file PATH | --stdin]\n' "$0"
}

die() {
    code=$1
    shift
    printf 'ERROR: %s\n' "$*" >&2
    exit "$code"
}

# Hàm này gán biến name trong chính shell đang gọi.
# Chấp nhận cả dòng cuối có dữ liệu nhưng không có newline.
read_name() {
    name=
    if IFS= read -r name; then
        return 0
    fi
    [ -n "$name" ]
}

mode=
file=
name=

while [ "$#" -gt 0 ]; do
    case "$1" in
        --help|-h)
            usage
            exit 0
            ;;
        --name|--file)
            flag=$1
            [ "$#" -ge 2 ] || die 2 "Thiếu giá trị cho $flag"
            [ -z "$mode" ] || die 2 'Chỉ được chọn một nguồn đầu vào'
            [ -n "$2" ] || die 2 "$flag không được rỗng"
            if [ "$flag" = '--name' ]; then
                mode=name
                name=$2
            else
                mode=file
                file=$2
            fi
            shift 2
            ;;
        --stdin)
            [ -z "$mode" ] || die 2 'Chỉ được chọn một nguồn đầu vào'
            mode=stdin
            shift
            ;;
        *)
            die 2 "Tùy chọn không hợp lệ: $1 (dùng --help)"
            ;;
    esac
done

# Mặc định: quyết định dựa trên stdin, KHÔNG dựa trên stdout.
if [ -z "$mode" ]; then
    if [ -t 0 ]; then
        mode=interactive
    else
        mode=stdin
    fi
fi

case "$mode" in
    name)
        : # name đã lấy từ CLI, không đọc stdin.
        ;;
    file)
        [ -f "$file" ] || die 3 "Không phải tệp thường: $file"
        [ -r "$file" ] || die 3 "Không đọc được tệp: $file"
        if ! read_name < "$file"; then
            die 3 "Tệp không có dòng đầu hợp lệ: $file"
        fi
        ;;
    stdin)
        if ! read_name; then
            die 3 'stdin không có dòng đầu hợp lệ'
        fi
        ;;
    interactive)
        printf 'Nhập tên: ' >&2
        if ! read_name; then
            die 3 'Không đọc được tên từ terminal'
        fi
        ;;
esac

[ -n "$name" ] || die 3 'Tên không được rỗng'
printf 'Xin chào, %s!\n' "$name"
```

### 7.1. Những điểm đáng chú ý

1. **Không có prompt khi stdin bị chuyển hướng**: pipeline CI không thấy lời nhắc gây hiểu nhầm.
2. **Đối số là ưu tiên có chủ ý**: `--name` không đụng stdin, dù fd 0 gắn TTY hay pipe.
3. **Nguồn được chọn rõ ràng**: không đồng thời chấp nhận `--file`, `--stdin` và `--name`.
4. **Giữ quoting**: `"$file"` và `"$name"` không bị word splitting/globbing.
5. **Phân tách kênh**: stderr cho lỗi và lời nhắc; stdout cho đúng một dòng kết quả.
6. **Nhận diện EOF**: `read_name` chấp nhận dòng cuối có chữ nhưng thiếu newline; từ chối nguồn rỗng.
7. **Mã thoát có hợp đồng**: 2 cho lỗi CLI, 3 cho lỗi input; 0 khi thành công. Đây là quy ước **của ví dụ**, không phải quy định cho mọi CLI.

Hàm `read_name` gán vào biến shell vì **POSIX sh không yêu cầu builtin `local`**. Nếu thay bằng `name=$(read_name)`, cơ chế command substitution chạy ở môi trường riêng và không tự giữ biến theo cách trên. Một API thư viện thực tế cần đặt tên biến cẩn thận để không đè biến toàn cục.

### 7.2. Các cách thử an toàn

```sh
# Không cần tương tác.
sh ./greet.sh --name 'Lan Anh'

# Truyền một dòng qua pipe.
printf 'Minh\n' | sh ./greet.sh

# Yêu cầu đọc stdin tường minh.
printf 'Hoa\n' | sh ./greet.sh --stdin

# File có dấu cách trong tên.
printf 'Ngọc Mai\n' > './ten nguoi dung.txt'
sh ./greet.sh --file './ten nguoi dung.txt'

# Đầu vào rỗng: phải trả mã khác 0, không tự prompt.
sh ./greet.sh < /dev/null

# Xem hướng dẫn mà không cần stdin.
sh ./greet.sh --help
```

Lệnh `printf ... > './ten nguoi dung.txt'` **tạo hoặc ghi đè file**, nên chỉ chạy trong thư mục thử nghiệm riêng. Mẫu `--file` chỉ đọc **dòng đầu**; đây là lựa chọn nghiệp vụ, không thích hợp cho công cụ phải xử lý toàn bộ tệp.

### 7.3. Hạn chế cần cân nhắc

- `[ -t 0 ]` chỉ phát hiện loại descriptor, **không chứng minh đang có người dùng trực tiếp**.
- Đọc từ một **pipe chưa đóng** có thể chờ, dù stdin không là TTY. Nếu cần chạy nhanh khi không có dữ liệu, phải đặt timeout hoặc yêu cầu file/đối số.
- `--file` kiểm tra khả năng đọc trước, nhưng tệp/quyền có thể thay đổi đến lúc mở thực sự (**TOCTOU**); phải xử lý lỗi lệnh đọc.
- `name` chỉ được xác minh không rỗng. Tác vụ thật có thể cần ràng buộc độ dài, encoding, domain nghiệp vụ và khả năng chứa newline/ký tự điều khiển.
- `--name` chỉ nhận **một giá trị**; tên bắt đầu bằng dấu gạch ngang vẫn dùng được nếu đã ở vị trí giá trị của `--name`.

### 7.4. Vì sao không “tự chuyển sang bàn phím” khi pipe rỗng?

Một script thường gặp sai lầm:

```sh
if ! IFS= read -r value; then
    printf 'Không có dữ liệu, thử hỏi người dùng...\n' >&2
    # Tự mở bàn phím khi caller chủ động chuyển stdin là hành vi nguy hiểm.
fi
```

Khi caller chạy `script.sh < /dev/null` để **cấm nhập tương tác**, việc script tự mở thiết bị terminal để hỏi sẽ phá hợp đồng, có thể làm job CI treo. Hợp lý hơn là **báo lỗi rõ** hoặc yêu cầu người gọi chọn một cờ tương tác tường minh.

## 8. Interactive là lựa chọn thiết kế, không phải fallback mặc định

Có ít nhất ba chiến lược CLI phù hợp, tùy đối tượng sử dụng:

| Chiến lược | Cách làm | Phù hợp |
|---|---|---|
| **Interactive mặc định khi có TTY** | Có TTY trên stdin thì prompt; không có thì đọc stdin theo định dạng đã công bố | Công cụ hai mục đích cho người và automation |
| **Non-interactive mặc định** | Luôn yêu cầu đối số hoặc `--input`, chỉ prompt khi có `--interactive` | CI/CD, thao tác nguy hiểm, quản trị hệ thống |
| **Interactive-only** | Từ chối nếu `! [ -t 0 ]` hoặc môi trường host không hỗ trợ | Trình cấu hình dạng wizard, công cụ nhập bí mật |

Một chương trình cấu hình trên máy chủ production thường nên chọn **non-interactive mặc định** để tránh bất ngờ chờ phím và để lộ bí mật. Nếu buộc phải hỏi trước thao tác nguy hiểm, hãy **từ chối** chạy không có terminal thay vì tự chọn “yes” khi stdin là EOF.

### 8.1. Cờ `--yes` và `--non-interactive` không đồng nghĩa

`--non-interactive` thường có nghĩa **không được prompt**, nhưng chưa chắc được phép tự chấp thuận thao tác. `--yes` thường mang nghĩa đồng ý với một lớp xác nhận cụ thể. Với xóa dữ liệu, cấp quyền hoặc triển khai, thiết kế:

1. Công bố rõ hành động cần xác nhận.
2. Quy định cụ thể cờ nào cho phép bỏ prompt.
3. Không suy `stdin không là TTY` thành sự đồng ý.
4. Báo lỗi khi cần xác nhận mà không có quyền hỏi hoặc cờ chấp thuận hợp lệ.

Không dùng `read -p` hoặc lời nhắc interactive trong thư viện được gọi từ pipeline mà không có cơ chế tắt/điều khiển; caller có thể không có terminal.

## 9. Đọc trực tiếp từ `/dev/tty`: kỹ thuật có mục đích và giới hạn

Trên nhiều hệ Unix, `/dev/tty` biểu thị **controlling terminal của tiến trình đang chạy** (nếu có). Nó khác `/dev/stdin`: `/dev/stdin` hoặc `/proc/self/fd/0` phản ánh descriptor 0, có thể là file/pipe. Đọc từ `/dev/tty` có thể bỏ qua việc caller đã redirect stdin.

Ví dụ chỉ để hiểu cơ chế trong một **phiên terminal có controlling TTY**:

```sh
# Cố ý yêu cầu nhập từ controlling terminal,
# kể cả khi stdin gốc đang nhận dữ liệu từ file.
if [ -r /dev/tty ] && [ -w /dev/tty ]; then
    printf 'Gõ xác nhận từ terminal: ' > /dev/tty
    if IFS= read -r answer < /dev/tty; then
        printf 'Đã nhận phản hồi dài %s ký tự\n' "${#answer}" >&2
    else
        printf 'Không đọc được xác nhận\n' >&2
    fi
else
    printf 'Không truy cập được controlling terminal\n' >&2
    exit 2
fi
```

Ví dụ này **không phải** mẫu mặc định để thêm vào mọi CLI. Trong CI, container không cấp TTY, cron, service hoặc phiên SSH không có PTY, `/dev/tty` có thể **không mở được**. Ngay cả khi mở được, thao tác có thể chờ vô hạn nếu không có ai nhập. `[ -r /dev/tty ]` chỉ là kiểm tra sơ bộ; việc mở/đọc thực vẫn có thể thất bại do quyền/thiết bị thay đổi.

### 9.1. Khi nào được phép sử dụng?

- Công cụ **bắt buộc** xác nhận bởi người vận hành và yêu cầu này được công bố trong CLI.
- stdin đang được dành cho **dữ liệu nghiệp vụ** (ví dụ pipeline), nhưng chương trình có chế độ xác nhận riêng bằng controlling terminal.
- Script có chính sách từ chối rõ khi không có terminal thay vì lén mặc định đồng ý hoặc chờ mãi.

Không dùng `/dev/tty` để **vượt qua chủ đích** `< /dev/null` hoặc chế độ non-interactive của caller. Với tự động hóa, nên yêu cầu tham số xác nhận được tài liệu hóa, cơ chế policy riêng hoặc tách thao tác xác nhận thành bước độc lập.

### 9.2. `tty` và `stty` có vai trò khác

Trên Unix:

```sh
# In đường dẫn terminal gắn với stdin, nếu có.
tty

# Test fd 0 có phải terminal mà không cần phân tích output.
if [ -t 0 ]; then
    printf 'stdin có terminal\n'
fi
```

Tiện ích `tty` thường in tên terminal hoặc thông báo `not a tty` cùng mã khác 0 khi stdin không gắn terminal; **định dạng chuỗi có thể khác nhau**. Nếu chỉ cần Boolean, `[ -t 0 ]` là cách gọn hơn và không phụ thuộc vào parse output của `tty`.

`stty` dùng để xem/chỉnh thuộc tính terminal như echo, canonical mode và ký tự điều khiển. Khi stdin là pipe/file, gọi `stty` trên fd không phải terminal có thể báo lỗi “inappropriate ioctl for device”; không dùng `stty` như điều kiện thay thế `-t`.

## 10. Bash có thêm công cụ nhập tương tác, nhưng không thuộc POSIX sh

### 10.1. `read -p`, `-t` và `-s`

Trong Bash, builtin `read` có các tùy chọn tiện lợi:

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'Cần terminal cho thao tác nhập tương tác\n' >&2
    exit 2
fi

if IFS= read -r -t 15 -p 'Nhập nhãn (15 giây): ' label; then
    printf '\nNhãn: %s\n' "$label"
else
    printf '\nHết thời gian chờ, EOF hoặc lỗi đọc\n' >&2
    exit 3
fi
```

Đây là **Bash**, không phải POSIX sh thuần. `-p` yêu cầu hiển thị prompt (trong Bash, prompt chỉ được phát theo điều kiện input thích hợp như terminal), `-t 15` giới hạn thời gian chờ, `-r` giữ backslash. Dòng `[[ ! -t 0 ]]` chủ động từ chối non-TTY trước khi hỏi.

**Không lẫn `read -t` với `[ -t 0 ]`:** một cái là timeout của Bash `read`, cái còn lại là phép kiểm tra fd 0 có gắn terminal hay không. Một số phiên bản/shell khác có option `read -t` riêng, nhưng không thuộc giao diện `/bin/sh` phổ quát.

### 10.2. Không echo bí mật khi nhập

Bash hỗ trợ `read -s` để không hiển thị ký tự gõ vào khi môi trường hỗ trợ:

```bash
#!/usr/bin/env bash

[[ -t 0 ]] || {
    printf 'Cần terminal để nhập bí mật\n' >&2
    exit 2
}

if IFS= read -r -s -p 'Nhập mật khẩu: ' secret; then
    printf '\nĐã nhận dữ liệu (không in giá trị)\n' >&2
    # Gửi secret tới API an toàn của ứng dụng, không echo/log.
else
    printf '\nKhông nhập được mật khẩu\n' >&2
    exit 3
fi
unset secret
```

Không in giá trị nhạy cảm lên stdout/stderr, không bật `set -x` khi nhập secret, không đưa secret vào đối số lệnh có thể bị lộ qua process list nếu có lựa chọn an toàn khác. Việc giữ secret trong biến shell **không bảo đảm xóa khỏi bộ nhớ** sau `unset`; xử lý bí mật nghiêm túc cần cơ chế chuyên dụng theo nền tảng.

### 10.3. `read -d` và giao thức byte

Bash có thể đọc đến delimiter tùy chọn bằng `read -d`, hữu ích khi xử lý bản ghi tách bằng NUL:

```bash
printf 'a b\0c d\0' |
while IFS= read -r -d '' item; do
    printf 'Record: <%s>\n' "$item"
done
```

Mẫu này minh họa giao thức NUL của Bash, **không** dùng được nguyên xi với POSIX sh vì `read -d` không được chuẩn hóa. Bash không thể giữ byte NUL **bên trong biến**, nhưng `read -d ''` dùng NUL như dấu **kết thúc bản ghi**, không đưa delimiter vào nội dung biến. Với byte stream nhị phân tùy ý, đừng thay một parser nhị phân bằng shell `read`.

### 10.4. Đọc trong pipeline và phạm vi biến

Một bẫy Bash:

```bash
value='before'
printf 'after\n' | while IFS= read -r value; do
    printf 'Trong vòng lặp: %s\n' "$value"
done
printf 'Bên ngoài: %s\n' "$value"
```

Trong Bash thông thường, phần `while` ở pipeline có thể chạy trong **subshell**, nên việc gán biến trong vòng lặp **không truyền lại shell cha**. Nếu mục tiêu là đọc một dòng vào biến của shell hiện tại, có thể dùng chuyển hướng:

```bash
IFS= read -r value < './input.txt'
printf 'Giá trị hiện tại: %s\n' "$value"
```

Bash có option `lastpipe` ở một số ngữ cảnh có thể thay đổi cách chạy phần tử cuối pipeline; đừng dựa vào cấu hình mặc định mà không kiểm tra. Vấn đề **phạm vi tiến trình** này khác với việc stdin có là TTY hay không, nhưng ảnh hưởng trực tiếp khi biến dữ liệu qua pipe thành biến shell.

## 11. Tác vụ nền, job control và stdin terminal

Trên POSIX/Bash có job control, **background process group đọc controlling terminal** có thể nhận tín hiệu `SIGTTIN` và bị dừng. Vì vậy, script cứ đọc `read` từ stdin trong background có thể không tiến triển dù terminal vẫn tồn tại.

Trong terminal Bash tương tác, hãy thử với job không làm thay đổi dữ liệu:

```bash
(
    printf 'Background job đang thử đọc một dòng\n' >&2
    IFS= read -r answer
    printf 'Đã nhận: %s\n' "$answer"
) &
jobs -l
```

Tùy Bash/job control, background job có thể bị `Stopped (tty input)` do SIGTTIN, hoặc stdin bị chuyển hướng/ngắt theo quy tắc shell. Nó **không phải** bằng chứng rằng stdin vốn chứa file/pipe. Dùng `jobs` để xem rồi dọn **đúng job của bài thử** bằng `fg` / `kill` phù hợp nếu cần.

### 11.1. Background automation nên có nguồn input tường minh

```sh
# Không cần stdin tương tác.
long_task < /dev/null > './task.out' 2> './task.err' &
pid=$!
```

Đây là mẫu khái niệm: `long_task` là placeholder cho công cụ có thật, `task.out`/`task.err` là tệp sẽ được tạo/ghi đè, nên chỉ thử trong thư mục demo. Khi script không bao giờ được hỏi người dùng, dùng `< /dev/null` hoặc truyền đầy đủ tham số/tệp nguồn cho nó; nếu script cần dữ liệu, không được dùng `/dev/null` rồi bỏ qua lỗi EOF.

**Không nhầm “chạy nền bằng `&`” với “không cần dữ liệu từ stdin”.** Phải quyết định nguồn input theo hợp đồng công việc và kiểm tra mã thoát qua `wait "$pid"` nếu đó là child của shell.

## 12. SSH: kết nối từ xa không đồng nghĩa có TTY trên máy đích

Khi dùng SSH, chương trình chạy **trên máy từ xa** có thể nhận:

- Một **pseudo-terminal (PTY)** được cấp cho phiên tương tác.
- Một **pipe qua kết nối SSH** nếu chạy một lệnh remote không cấp PTY.
- stdin đóng/đọc EOF nếu caller dùng `-n` hoặc chuyển hướng tương ứng.

Các dạng gọi minh họa (chỉ thực hiện với **host và quyền truy cập của chính bạn**):

```sh
# Phiên SSH tương tác thường yêu cầu hoặc được cấp PTY.
ssh example-host

# Không cấp PTY cho lệnh remote: remote stdin thường không phải TTY.
ssh -T example-host 'test -t 0 && echo TTY || echo NOT_TTY'

# Yêu cầu cấp PTY cho lệnh remote.
ssh -t example-host 'test -t 0 && echo TTY || echo NOT_TTY'

# Yêu cầu remote command không đọc stdin của client.
ssh -n example-host 'cat'
```

`example-host` chỉ là tên máy giả định, không phải địa chỉ thật để kết nối. `ssh -T` tắt yêu cầu PTY; `ssh -t` yêu cầu PTY và trong một số trường hợp `-tt` dùng để ép yêu cầu cấp phát. Cấp PTY vẫn có thể thất bại do server policy/quyền, và **có PTY không chứng minh có người vận hành**.

### 12.1. Dữ liệu truyền qua SSH cần được hiểu là stdin

```sh
printf 'record-001\n' | ssh -T example-host 'cat'
```

Nếu kết nối thành công và server cho phép `cat`, dữ liệu đi qua pipe của client và kết nối SSH đến stdin remote. Remote `[ -t 0 ]` thường là false dù bạn gõ lệnh SSH trong một cửa sổ terminal có thật.

Điều này giải thích một lỗi phổ biến: script remote gọi `read` với ý định nhận xác nhận từ **bàn phím người quản trị**, nhưng thực tế lại tiêu thụ **một dòng dữ liệu được pipe qua SSH**, làm mất bản ghi đầu và hỏng giao thức.

### 12.2. Đừng tự nhét prompt vào lệnh remote xử lý dữ liệu

Khi remote command được thiết kế để xử lý stream, yêu cầu prompt có thể làm job treo hoặc đọc nhầm dữ liệu. Hãy:

1. Truyền đầy đủ option qua CLI ở phía remote và trích dẫn **đúng ranh giới shell từ xa**.
2. Dùng chế độ `--non-interactive` nếu công cụ hỗ trợ.
3. Không ép PTY chỉ để làm một công cụ có giao diện tương tác “chạy được” nếu công việc thực sự phải trao đổi dữ liệu máy đọc được.
4. Nếu cần xác nhận thật, thiết kế một bước xác nhận **độc lập** với pipeline dữ liệu.

Khi truyền các giá trị do người dùng cung cấp vào lệnh SSH, cần hiểu rằng câu lệnh remote thường được một shell khác phân tích. Không ghép chuỗi input không tin cậy rồi cho remote shell thực thi bằng `eval` hoặc `sh -c`; hãy dùng phương thức truyền tham số/data an toàn được tool hỗ trợ.

## 13. CI/CD, cron, scheduler và service: không được chờ prompt

Job không tương tác thường được khởi động bởi runner, scheduler hoặc service manager, nơi **không có người trực tiếp đáp lời**:

| Môi trường | Tình huống thường gặp | Chính sách tốt |
|---|---|---|
| CI/CD runner | stdin là pipe/EOF; stdout/stderr được thu làm log | Truyền cấu hình qua env/arg/file, từ chối prompt |
| Cron job | Không có terminal tương tác; stdin có thể là `/dev/null` | Yêu cầu tham số đầy đủ, timeout hợp lý |
| Service/systemd | Tiến trình không chạy trong session terminal người dùng | Không dùng TTY prompt, cung cấp secrets/config theo cơ chế service |
| Docker/Kubernetes job | Tùy `stdin`/`tty` và runtime | Công khai hợp đồng stdin, không giả định có người đọc |
| IDE/test runner | Cửa sổ hiển thị log nhưng fd 0 có thể là pipe/đóng | Kiểm tra fd cụ thể thay vì suy từ giao diện |
| SSH remote command | Có thể có hoặc không có PTY | Thiết kế mode rõ, tránh prompt trong pipeline |

Trên các môi trường trên, lệnh kiểm tra:

```sh
if [ -t 0 ]; then
    printf 'stdin: terminal\n' >&2
else
    printf 'stdin: non-terminal\n' >&2
fi
```

cung cấp thông tin **tại thời điểm chạy**, nhưng không thay cho chính sách non-interactive của ứng dụng. Một CI runner có thể cố ý cấp PTY để chạy test TUI; điều đó không tạo ra người có khả năng bấm Enter.

### 13.1. Xử lý thông tin xác nhận hoặc bí mật không dùng prompt

Nếu workflow triển khai cần API token, mật khẩu hoặc xác nhận, không chọn:

```sh
printf 'Bạn có đồng ý triển khai không? ' >&2
read answer
```

trong job CI mặc định. Tốt hơn là:

- Yêu cầu **explicit approval** trong hệ thống CI trước khi chạy.
- Cung cấp biến cấu hình hoặc secret qua cơ chế secrets của runner, tránh in giá trị.
- Dùng cờ `--approve` khi đã có chính sách xác thực quyền và audit phù hợp.
- Fail sớm với stderr + mã khác 0 khi input bắt buộc thiếu.

Không dùng `yes | destructive_command` để tự động đồng ý thao tác nguy hiểm mà chưa hiểu toàn bộ prompt mà lệnh đích có thể phát ra.

### 13.2. Exit status khi không có người nhập

Một script chạy theo lịch nên **kết thúc rõ ràng** khi stdin rỗng:

```sh
if ! IFS= read -r config_line; then
    printf 'ERROR: không nhận được cấu hình từ stdin\n' >&2
    exit 3
fi

[ -n "$config_line" ] || {
    printf 'ERROR: dòng cấu hình rỗng\n' >&2
    exit 3
}
```

Đoạn minh họa từ chối dòng thiếu newline cuối như mục 6; không dùng nó nguyên xi nếu giao thức chấp nhận partial line tại EOF. Hành vi quan trọng là **không tự fallback sang một prompt khác** sau khi caller cố ý truyền `< /dev/null`.

## 14. Container và PTY: `docker -i` khác `docker -t`

Docker thường sử dụng các tùy chọn sau (cần Docker và image có sẵn; các lệnh dưới đây là **ví dụ đọc hiểu, không phải thao tác bắt buộc**):

```sh
# Giữ stdin mở cho container, không cấp PTY.
docker run --rm -i alpine:latest cat

# Cấp PTY và giữ stdin mở, phù hợp terminal tương tác.
docker run --rm -it alpine:latest sh

# Chạy lệnh không cần input, thường không dùng -it.
docker run --rm alpine:latest sh -c 'printf "ready\n"'
```

| Tùy chọn Docker | Ý nghĩa cơ bản |
|---|---|
| `-i` | Giữ stdin mở/kết nối với container, kể cả khi chưa attach |
| `-t` | Cấp pseudo-TTY cho container |
| `-it` | Kết hợp cả hai, thường cho shell tương tác |
| Không có `-it` | Hợp lý cho công việc batch không cần terminal |

`-i` **không tự khiến stdin là TTY**, vì dữ liệu vẫn có thể đi qua pipe. `-t` tạo PTY nhưng không đồng nghĩa ứng dụng thật sự có một người để prompt. Trong Kubernetes cũng có cấu hình `stdin` và `tty` cho container, mang ý nghĩa tách biệt tương tự ở mức runtime.

### 14.1. Cẩn thận với PTY khi truyền dữ liệu máy đọc được

PTY có thể thực hiện **echo, xử lý ký tự điều khiển, chuẩn hóa dòng** và áp dụng điều kiện terminal. Với luồng byte phải chính xác (archive, binary, JSONL), việc ép PTY có thể làm biến dạng dữ liệu hoặc trộn output theo cách không mong muốn.

Nếu mục tiêu là truyền dữ liệu byte giữa tiến trình, thường nên dùng stdin pipe **không PTY** và giao thức dữ liệu rõ ràng. Nếu mục tiêu là giao diện terminal/tương tác, cấp PTY có thể phù hợp nhưng cần kiểm tra input, signal và chế độ terminal.

### 14.2. Không giả định `TERM` chứng minh stdin là terminal

Biến `TERM` mô tả kiểu terminal/khả năng hiển thị theo thiết lập môi trường, không phải phép kiểm tra fd 0. Một tiến trình có thể có `TERM=xterm` dù stdin đang là pipe/file hoặc không có terminal thật. Với nhu cầu phát hiện stdin trực tiếp, dùng `[ -t 0 ]`; với định dạng terminal, kết hợp kiểm tra stdout/stderr TTY và policy của CLI.

## 15. PowerShell: Console input, host prompt và object pipeline là ba chuyện khác

PowerShell không đơn thuần là POSIX sh với cú pháp khác. **Pipeline PowerShell truyền đối tượng** giữa cmdlet/functions, còn các chương trình native trên Windows dùng các stream stdin/stdout/stderr theo cơ chế OS. Một PowerShell function có thể nhận **pipeline input** ngay cả khi stdin của process PowerShell gắn terminal.

### 15.1. Kiểm tra console input có bị chuyển hướng bằng .NET

Trong host hỗ trợ .NET Console API, có thể quan sát:

```powershell
try {
    $redirected = [Console]::IsInputRedirected
    if ($redirected) {
        'Console standard input is redirected'
    } else {
        'Console standard input is not redirected'
    }
}
catch {
    Write-Warning 'Host không hỗ trợ kiểm tra Console.IsInputRedirected'
}
```

`[Console]::IsInputRedirected` phản ánh **standard input của process .NET Console** theo môi trường hỗ trợ, không phải “PowerShell function này có nhận đối tượng từ pipeline không?” hay “người vận hành đang ở trước màn hình không?”. Với PowerShell ISE, editor host, tích hợp notebook hay dịch vụ đặc biệt, API Console có thể không tồn tại/không sử dụng được như cửa sổ console thường; xử lý ngoại lệ hoặc chọn cách truyền input rõ ràng.

**Đừng thay `[ -t 0 ]` trong Bash bằng `$Host.Name` và cho rằng giống nhau.** `$Host.Name` cho biết tên host PowerShell, không bảo đảm Console stdin đang là terminal và càng không bảo đảm host có thể prompt lúc này.

### 15.2. `Read-Host` là thao tác giao diện, không giống `read` từ stdin

Trong PowerShell:

```powershell
$name = Read-Host -Prompt 'Nhập tên'
"Xin chào, $name"
```

`Read-Host` gọi cơ chế nhập **thông qua PowerShell host UI**; một số host có cách hiển thị/prompt đặc biệt. Không coi nó luôn là đọc byte từ file descriptor 0 như POSIX `read`. Một script chạy trong CI, tác vụ nền hoặc host không tương tác có thể lỗi, chờ hoặc không được hỗ trợ khi gọi `Read-Host`.

Nếu mục tiêu là script tự động hóa, chọn **tham số** làm nguồn cấu hình chính:

```powershell
# File greet.ps1:
param(
    [string]$Name,
    [switch]$Interactive
)

if ($Interactive) {
    try {
        $Name = Read-Host -Prompt 'Nhập tên'
    }
    catch {
        throw "Không thể nhập tên từ host: $($_.Exception.Message)"
    }
}

if ([string]::IsNullOrWhiteSpace($Name)) {
    throw 'Cần -Name hoặc -Interactive với host hỗ trợ nhập'
}

"Xin chào, $Name!"
```

Ví dụ này **không tự prompt khi thiếu `-Name`**. Caller phải yêu cầu `-Interactive` rõ ràng; đây là chính sách phù hợp khi nhiều tác vụ sẽ chạy không có người giám sát. `throw` sinh lỗi terminating, khác với việc phát một chuỗi `ERROR: ...` lên Success stream rồi trả mã thành công.

### 15.3. Pipeline PowerShell chuyển đối tượng, không phải stdin byte mặc định

```powershell
function Convert-Name {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline)]
        [string]$Name
    )

    process {
        if (-not [string]::IsNullOrWhiteSpace($Name)) {
            $Name.Trim().ToUpperInvariant()
        }
    }
}

'lan anh', 'minh' | Convert-Name
```

Hai giá trị chuỗi được binder truyền vào `$Name` cho mỗi lượt `process`; không cần `Read-Host`. Kết quả được xuất qua **Success stream** thành các đối tượng chuỗi, có thể tiếp tục vào `Sort-Object` hoặc `ForEach-Object`.

Nếu thay bằng:

```powershell
Get-Content -LiteralPath '.\names.txt' | Convert-Name
```

thì PowerShell đọc tệp thành các đối tượng dòng rồi truyền qua object pipeline. Cách này **khác** việc shell POSIX mở `./names.txt` thành stdin byte bằng `<` cho một lệnh native.

### 15.4. Đừng dùng cú pháp Bash `< file` nguyên xi trên PowerShell

Trong PowerShell, toán tử chuyển hướng **đầu ra** như `>`, `2>` có cơ chế riêng; cú pháp nhập `< file` theo cách của Bash/CMD **không được hỗ trợ như toán tử redirect stdin tổng quát** trong các phiên PowerShell thông dụng. Để đưa file vào pipeline PowerShell, dùng `Get-Content` hoặc cơ chế input rõ ràng của cmdlet/function.

Khi gọi một **native executable** từ PowerShell, nếu program cần đọc stdin byte, có thể dùng pipeline thích hợp hoặc API khởi chạy process với redirected standard input. Tuy nhiên, PowerShell có thể **chuyển văn bản, encoding và ranh giới dòng** khi nối output của cmdlet sang native process; không mặc định byte stream của file được giữ nguyên.

Với file nhị phân hoặc yêu cầu byte chính xác, ưu tiên option `--input PATH` của chương trình native hoặc .NET stream API thay vì `Get-Content` theo dòng rồi pipe. Phiên bản Windows PowerShell 5.1 và PowerShell 7 cũng có hành vi encoding/tiêu thụ native pipe khác nhau, nên cần thử trên môi trường đích.

### 15.5. Success stream và các thông báo không được trộn

Trong PowerShell, `Write-Output` và biểu thức trần xuất dữ liệu vào **Success stream (stream 1)**, còn `Write-Verbose`, `Write-Warning`, `Write-Error` là các stream chẩn đoán khác:

```powershell
function Get-Ids {
    [CmdletBinding()]
    param()

    Write-Verbose 'Đang lấy danh sách'
    'id-002'
    'id-001'
}

Get-Ids -Verbose | Sort-Object
```

`Sort-Object` chỉ nhận hai id từ Success stream. Cũng giống nguyên tắc stdout sạch của POSIX, prompt và tiến độ không nên xuất thành object dữ liệu nếu downstream cần định dạng chặt chẽ.

**Kết luận cho PowerShell:** chọn theo **hợp đồng API**: input qua tham số, object pipeline, file hay host UI. Đừng để phát hiện Console TTY quyết định mọi trường hợp vì PowerShell có nhiều nguồn input khác nhau.

## 16. Windows CMD: `set /p` chịu ảnh hưởng của redirected stdin

CMD hỗ trợ batch `.bat`/`.cmd`. Lệnh `set /p` đọc một dòng từ stdin, đồng thời có thể hiển thị lời nhắc:

```bat
@echo off
setlocal DisableDelayedExpansion

set "VALUE="
set /p "VALUE=Nhap mot gia tri: "
if not defined VALUE (
    echo ERROR: khong nhan duoc gia tri 1>&2
    exit /b 3
)
echo Da nhan du lieu
exit /b 0
```

Khi stdin của batch được redirect, `set /p` có thể tiêu thụ **dòng đầu của file/pipe**, không nhận từ bàn phím như người dùng mong đợi. Nếu EOF hoặc nhập rỗng, cần kiểm tra giá trị sau khi đọc; gán `set "VALUE="` trước để không dùng lại giá trị cũ. **Không xem kiểu kiểm tra này là parser an toàn cho dữ liệu CMD tùy ý chứa các metacharacter.**

### 16.1. Đọc từ file tường minh thay vì tự prompt

```bat
@echo off
setlocal DisableDelayedExpansion

set "VALUE="
set /p "VALUE=" < "input-demo.txt"

if not defined VALUE (
    echo ERROR: file rong hoac khong doc duoc dong dau 1>&2
    exit /b 3
)

echo Input accepted
exit /b 0
```

Chỉ thử khi `input-demo.txt` là tệp demo có thật. Trên Windows, code page/encoding và newline có thể ảnh hưởng việc `set /p` đọc nội dung Unicode. Đối với input dài, JSON, tên chứa nhiều ký tự đặc biệt hoặc yêu cầu bảo mật, dùng PowerShell/.NET hoặc chương trình chuyên dụng có parser đúng thay vì ghép chuỗi `%VALUE%` vào lệnh CMD.

### 16.2. CMD không có phép thử TTY tương đương hoàn toàn với `[ -t 0 ]`

CMD không cung cấp builtin POSIX `test -t 0` với cùng hợp đồng. Đừng nhầm `if exist CON`, `mode con` hoặc việc có cửa sổ `cmd.exe` với kiểm tra rằng **stdin hiện tại** là một terminal có thể nhập. Device `CON` có ý nghĩa riêng trên Windows; cố mở nó có thể lỗi trong CI/service hoặc làm thay đổi nguồn nhập theo cách caller không yêu cầu.

Đối với batch tự động hóa, thiết kế **không cần prompt mặc định**: truyền tham số đã kiểm tra, file đầu vào tường minh hoặc lựa chọn tương tác cụ thể. Với input không tin cậy và chương trình phức tạp, cân nhắc chuyển phần parser vào PowerShell hoặc công cụ có API vững hơn.

### 16.3. PowerShell, CMD, Bash không dùng chung toán tử

| Việc cần làm | POSIX sh/Bash | PowerShell | CMD |
|---|---|---|---|
| Đọc một dòng stdin | `IFS= read -r x` | Host: `Read-Host`; object pipeline: `process { }` | `set /p "X="` |
| Phát hiện fd 0 là TTY | `[ -t 0 ]` | Console API khi có host phù hợp; không đồng nghĩa object pipeline | Không có builtin tương đương tổng quát |
| Đưa file vào stdin | `cmd < file` | `Get-Content` vào object pipeline hoặc API native stdin | `cmd < file` |
| Đưa dữ liệu từ lệnh khác | `producer \| consumer` (byte stream) | `producer \| consumer` (object/native adapter) | `producer \| consumer` (native byte/text) |
| Prompt trong tương tác | `printf ... >&2` + `read` | `Read-Host` | `set /p`, có giới hạn |
| Lỗi thiếu input | `printf ... >&2; exit N` | `throw` hoặc `exit N` theo hợp đồng | `echo ... 1>&2`, `exit /b N` |
| Script không có terminal | stdin có thể là file/pipe/EOF | Có thể thiếu host UI/Console, vẫn có object pipeline | stdin có thể là file/pipe/EOF |

Không áp dụng `read -p` của Bash lên PowerShell, không áp `Read-Host` vào `/bin/sh`, và không giả định tên tham số/cú pháp chuyển hướng đồng nhất giữa ba môi trường.

## 17. Kiểm thử có hệ thống: ba luồng, mã thoát và không có prompt

Một script dùng trong pipeline phải được kiểm tra không chỉ khi **có người nhập thành công**, mà cả khi stdin là file, pipe, EOF, khi thiếu newline cuối và khi stdout đã chuyển hướng.

### 17.1. Ma trận kiểm thử khuyến nghị

| Tình huống | Cách mô phỏng với `greet.sh` mục 7 | Kỳ vọng |
|---|---|---|
| Giá trị CLI rõ ràng | `sh greet.sh --name Minh` | Mã 0; một dòng kết quả; không đọc stdin |
| File đầu vào | `sh greet.sh --file input.txt` | Mã 0 nếu có dòng hợp lệ |
| Pipe cung cấp dòng | `printf 'Minh\n' \| sh greet.sh` | Mã 0; không có prompt |
| Pipe không có dữ liệu | `printf '' \| sh greet.sh` | Mã 3; lỗi trên stderr |
| stdin ở EOF | `sh greet.sh < /dev/null` | Mã 3; kết thúc, không chờ bàn phím |
| Dòng rỗng | `printf '\n' \| sh greet.sh` | Mã 3 vì hợp đồng cấm tên rỗng |
| Dòng không có newline cuối | `printf 'Minh' \| sh greet.sh` | Mã 0, vẫn nhận tên |
| Nhiều dòng | `printf 'A\nB\n' \| sh greet.sh` | Chỉ lấy dòng đầu theo hợp đồng |
| Thiếu giá trị CLI | `sh greet.sh --name` | Mã 2, thông báo rõ |
| Hai nguồn cùng lúc | `sh greet.sh --stdin --name A` | Mã 2, từ chối |
| Xuất ra tệp | `sh greet.sh --name A > result.txt` | stdout chỉ có dữ liệu hợp lệ |
| Tương tác thật | `sh greet.sh` trong terminal có stdin TTY | Prompt trên stderr; nhận một dòng |
| CI/cron | Chạy với stdin `/dev/null` hoặc file | Không prompt, không chờ người nhập |

Đường dẫn giả định `greet.sh` phải chứa script mẫu mục 7; `input.txt` phải do bạn chuẩn bị. Những lệnh có `> result.txt` **ghi đè dữ liệu tệp đích** — chỉ thực hành trong thư mục demo.

### 17.2. Thu riêng stdout, stderr và exit status

Trong Bash hoặc POSIX sh, có thể kiểm tra một lượt:

```sh
sh ./greet.sh < /dev/null > './greet-out.txt' 2> './greet-err.txt'
rc=$?

printf 'Exit status: %s\n' "$rc"
printf '%s\n' '--- stdout ---'
cat './greet-out.txt'
printf '%s\n' '--- stderr ---' >&2
cat './greet-err.txt' >&2
```

Đoạn trên dùng hai tệp thử nghiệm riêng. Khi chạy với stdin `/dev/null`, script mẫu sẽ không in lời nhắc, thường trả mã 3, stdout rỗng và stderr có `ERROR`. **Lưu `$?` ngay sau câu lệnh gọi**, nếu không sẽ lấy nhầm mã của `printf` hay `cat`.

*Lưu ý về `printf`:* các dòng in tiêu đề ở trên cố ý dùng format cố định `%s\n`, vì một số shell/utilities có thể diễn giải format bắt đầu bằng dấu trừ thành option. Có thể dùng cùng mẫu cho log khác:

```sh
printf '%s\n' '--- stdout ---'
printf '%s\n' '--- stderr ---' >&2
```

### 17.3. Bộ test tự động không cần TTY

Mẫu sau dành cho Bash trên Unix có `mktemp`, `cmp` và `rm` tương thích. Nó chỉ ghi vào **thư mục tạm được tạo mới**, kiểm tra đường thành công và lỗi, rồi dọn đúng thư mục đó. Đặt `greet.sh` ở cùng thư mục chạy test:

```bash
#!/usr/bin/env bash
set -u

test_dir=$(mktemp -d) || {
    printf 'FAIL: không tạo được thư mục test\n' >&2
    exit 1
}
trap 'rm -rf -- "$test_dir"' EXIT

printf 'Xin chào, Minh!\n' > "$test_dir/expected.txt"
printf 'Minh\n' | sh ./greet.sh \
    > "$test_dir/out.txt" 2> "$test_dir/err.txt"
rc=$?

if (( rc != 0 )); then
    printf 'FAIL: đọc từ pipe trả mã %s\n' "$rc" >&2
    exit 1
fi
if ! cmp -s "$test_dir/expected.txt" "$test_dir/out.txt"; then
    printf 'FAIL: stdout sai hoặc chứa prompt/log\n' >&2
    exit 1
fi
if [[ -s "$test_dir/err.txt" ]]; then
    printf 'FAIL: stderr không rỗng khi xử lý pipe thành công\n' >&2
    exit 1
fi

sh ./greet.sh < /dev/null \
    > "$test_dir/eof.out" 2> "$test_dir/eof.err"
rc=$?

if (( rc != 3 )); then
    printf 'FAIL: stdin EOF phải trả mã 3, thực tế %s\n' "$rc" >&2
    exit 1
fi
if [[ -s "$test_dir/eof.out" ]]; then
    printf 'FAIL: stdout phải rỗng khi input thiếu\n' >&2
    exit 1
fi
if ! grep -q '^ERROR:' "$test_dir/eof.err"; then
    printf 'FAIL: thiếu thông báo lỗi trên stderr\n' >&2
    exit 1
fi

printf 'PASS: stdin pipe và EOF đều đúng hợp đồng\n'
```

**Không chạy bài test này từ thư mục chứa tệp quý giá nếu bạn chưa hiểu những redirection được tạo.** Tên tệp đầu ra đều nằm trong `test_dir` do `mktemp -d` sinh, và trap chỉ xóa đúng thư mục đó. Trong hệ thống thử nghiệm dùng chung, có thể kết hợp quyền truy cập thư mục tạm, timeout và cleanup sau crash.

### 17.4. Đề phòng script chờ dữ liệu vô hạn

Kiểm thử non-interactive phải bao gồm trường hợp **pipe còn writer nhưng chưa gửi đủ dữ liệu**. Nếu producer còn giữ phía ghi mở, `read` của consumer có thể block cho dù `-t 0` là false.

Các cách xử lý tùy yêu cầu:

- **Timeout ở công cụ điều phối**: ví dụ GNU `timeout` trên Linux để giới hạn tổng thời gian script chạy; không coi nó là tiện ích POSIX universal.
- **Timeout ở thao tác đọc**: Bash `read -t` khi phù hợp; kiểm tra rõ shell và loại input.
- **Giao thức framing**: producer gửi số byte, delimiter hoặc thông điệp kết thúc được định nghĩa rõ.
- **Yêu cầu tệp/đối số thay vì stream**: khi cần tính quyết định và khả năng chạy lại.
- **Thu kết quả/mã producer**: tránh chờ vô thời hạn khi producer thất bại nhưng descriptor chưa được đóng bởi process khác.

Đặt timeout không có nghĩa được bỏ qua dữ liệu bị cắt dở; với JSON/CSV/transaction, script phải báo lỗi và không công bố đầu ra thiếu.

## 18. Bài tập thực hành có lời giải

### Bài A — Xác định stdin hay stdout bị chuyển hướng

Một chương trình chạy trong terminal:

```sh
printf 'Mai\n' | sh ./greet.sh > './result.txt'
```

**Câu hỏi:** fd 0 và fd 1 của `greet.sh` đang ở đâu?

**Đáp án:** fd 0 của script nhận **pipe** từ `printf`, không phải bàn phím; fd 1 ghi **tệp `result.txt`**, không phải màn hình. stderr vẫn có thể đi terminal. `[ -t 0 ]` và `[ -t 1 ]` đều thường false. Tệp `result.txt` có thể bị ghi đè.

### Bài B — Cửa sổ terminal không chứng minh stdin là TTY

Bạn chạy:

```sh
sh ./detect-stdin.sh < './input.txt'
```

**Đáp án:** Trong script, `[ -t 0 ]` thường false mặc dù bạn gõ lệnh từ terminal. Descriptor 0 đã được shell chuyển sang tệp; lời nhắc của script không thể tự suy ra người dùng sẽ nhập tiếp qua stdin.

### Bài C — Chọn descriptor đúng cho lời nhắc và màu

**Yêu cầu:** Muốn kiểm tra có thể prompt từ stdin thì dùng `[ -t 0 ]` hay `[ -t 1 ]`? Muốn quyết định có nên tô màu stdout thì dùng kiểm tra nào?

**Đáp án:** Kiểm tra **fd 0** cho nguồn nhập tương tác; kiểm tra **fd 1** cho đầu ra stdout. Với màu còn cần chính sách định dạng/khả năng terminal, không chỉ `-t 1`.

### Bài D — EOF khác dòng rỗng

So sánh:

```sh
printf '' | sh ./greet.sh
printf '\n' | sh ./greet.sh
```

**Đáp án:** Lệnh đầu đưa stdin đến EOF ngay; không có dòng. Lệnh thứ hai cung cấp **một dòng rỗng**. Script mẫu mục 7 trả mã 3 cho cả hai do tên phải khác rỗng, nhưng **nguyên nhân khác nhau**; với giao thức cho phép dòng rỗng, cần xử lý chúng khác nhau.

### Bài E — Dòng cuối không có newline

```sh
printf 'Minh' | sh ./greet.sh
```

**Đáp án:** POSIX `read` có thể trả nonzero khi gặp EOF trước newline, dù biến đã nhận `Minh`. Hàm `read_name` trong script mẫu chấp nhận giá trị có nội dung, nên kết quả vẫn là `Xin chào, Minh!` với mã 0.

### Bài F — Tại sao dùng `IFS= read -r`?

**Đáp án:** `IFS=` giúp giữ nguyên khoảng trắng đầu/cuối khi đọc một biến, `-r` tránh xử lý backslash như escape của builtin `read`. Hai điều này quan trọng khi đầu vào chứa đường dẫn, backslash hoặc chuỗi văn bản cần bảo toàn. Việc đọc vẫn tuân theo delimiters dòng và không phù hợp để lưu byte NUL trong biến.

### Bài G — Vì sao pipe có thể chờ dù không là terminal?

**Câu hỏi:** `[ -t 0 ]` trả false có chứng minh `read` không bao giờ chờ không?

**Đáp án:** Không. Pipe có thể vẫn còn writer nhưng chưa gửi newline hoặc chưa đóng, khiến `read` chờ. `-t` chỉ trả lời liệu fd có là terminal, không đo khả năng dữ liệu đã sẵn sàng. Cần timeout hoặc giao thức input rõ ràng nếu thời gian chờ quan trọng.

### Bài H — Lời nhắc làm bẩn stdout

```sh
printf 'Nhập giá trị: '
IFS= read -r value
printf '%s\n' "$value"
```

**Yêu cầu:** Sửa để stdout chỉ chứa dữ liệu; chỉ prompt nếu stdin là terminal.

**Đáp án:**

```sh
if [ -t 0 ]; then
    printf 'Nhập giá trị: ' >&2
fi

if ! IFS= read -r value; then
    printf 'ERROR: thiếu dòng đầu vào đầy đủ\n' >&2
    exit 3
fi

printf '%s\n' "$value"
```

Ở lời giải ngắn này, dòng cuối không có newline bị coi là lỗi theo hợp đồng đã chọn. Nếu muốn chấp nhận nó, dùng cách xử lý như `read_name` ở mục 7.

### Bài I — Có được phép tự đọc `/dev/tty` không?

Một ứng dụng được chạy dưới CI với stdin `/dev/null`. Nó đọc EOF rồi tự thử mở `/dev/tty` để hỏi lại.

**Đáp án:** Không nên làm mặc định. CI có thể không có controlling terminal, và hành vi này phá sự lựa chọn **non-interactive** của caller. Script nên trả mã lỗi rõ ràng nếu thiếu dữ liệu, hoặc yêu cầu cờ `--interactive` tường minh khi đúng là công cụ dành cho người dùng.

### Bài J — Vì sao SSH có lệnh nhận stdin không phải TTY?

```sh
printf 'ABC\n' | ssh -T example-host 'cat'
```

**Đáp án:** `ssh -T` không yêu cầu cấp pseudo-terminal. Stdin của lệnh remote được truyền từ pipe của client qua SSH, nên không là terminal. Lệnh `cat` có thể đọc dữ liệu mà không cần prompt. `example-host` chỉ là placeholder, không phải host thật để thử.

### Bài K — PowerShell có thể nhận object pipeline dù Console stdin không bị redirect?

```powershell
'a', 'b' | ForEach-Object { $_.ToUpperInvariant() }
```

**Đáp án:** Có. Pipeline PowerShell ở đây truyền các đối tượng chuỗi giữa cmdlet/script block; điều kiện `[Console]::IsInputRedirected` nói về standard input của process Console, **không** phản ánh đầy đủ việc một function đang nhận object pipeline hay không. Với dữ liệu PowerShell, dùng parameter binding và `process` block.

### Bài L — CMD `set /p` đọc gì khi stdin bị chuyển hướng?

```bat
@echo off
set "NAME="
set /p "NAME=" < "name.txt"
```

**Đáp án:** `set /p` cố đọc dòng từ tệp `name.txt`, không đợi bàn phím như khi chạy tương tác. Cần kiểm tra file tồn tại, encoding, EOF và giá trị rỗng. Không nhúng `%NAME%` chưa tin cậy trực tiếp vào một lệnh CMD phức tạp vì parser batch có nhiều metacharacter và quy tắc mở rộng biến.

### Bài M — `TERM=xterm` có đủ để cho phép nhập từ bàn phím?

**Đáp án:** Không. `TERM` là khai báo môi trường về khả năng terminal, có thể tồn tại dù fd 0 đã bị redirect. Trên POSIX sh/Bash, nên kiểm tra `[ -t 0 ]` nếu chính sách phụ thuộc stdin TTY, sau đó vẫn phải xử lý EOF/ngắt hoặc timeout.

### Bài N — Thiết kế CLI triển khai an toàn

Một script deployment chạy trong CI không có terminal và yêu cầu xác nhận xóa một môi trường cũ. Nên tự chọn “yes” khi `[ -t 0 ]` false không?

**Đáp án:** Không. Stdin không là TTY **không thể được hiểu là sự đồng ý**. Tốt nhất yêu cầu approval ở hệ thống CI và cờ xác nhận rõ có kiểm tra quyền. Nếu chưa có approval/cờ, script báo lỗi và dừng trước khi thay đổi tài nguyên. Đây là ràng buộc nghiệp vụ, không chỉ là kỹ thuật đọc stdin.

## 19. Tổng kết và tài liệu tham khảo

Nguyên tắc trung tâm của bài: **“Có cửa sổ terminal” khác với “fd 0 là TTY”, và “stdin không là TTY” khác với “input đã sẵn sàng”.**

Những quyết định cần ghi nhớ:

1. **POSIX sh/Bash:** dùng `[ -t 0 ]` để kiểm tra stdin, `[ -t 1 ]` cho stdout, `[ -t 2 ]` cho stderr — các kết quả có thể khác nhau.
2. **Chọn nguồn input có chủ đích:** CLI argument, file, pipe, heredoc hoặc terminal. Đừng lén chuyển sang bàn phím khi caller đã redirect stdin.
3. **Đọc văn bản cẩn thận:** `IFS= read -r` giữ backslash/khoảng trắng, nhưng vẫn phải phân biệt EOF, dòng rỗng, dòng cuối thiếu newline và byte NUL.
4. **Tách giao diện và dữ liệu:** lời nhắc/chẩn đoán dùng stderr hoặc host UI thích hợp; stdout/Success stream chỉ chứa dữ liệu theo hợp đồng.
5. **Non-interactive không có nghĩa chấp thuận:** CI, cron, service và script từ SSH phải từ chối prompt không được đáp ứng, không tự động thực hiện thao tác nguy hiểm.
6. **PTY không chứng minh có người:** `ssh -t`, Docker `-t` hoặc terminal giả lập có thể khiến stdin là TTY mà không bảo đảm người đang nhập.
7. **PowerShell/CMD khác Bash:** PowerShell có object pipeline và host `Read-Host`, CMD có `set /p` nhưng không có builtin POSIX `test -t 0`.
8. **Kiểm thử đủ ba chiều:** dữ liệu stdout, chẩn đoán stderr và mã thoát; thử cả TTY, file, pipe, EOF, input rỗng, input thiếu newline và timeout khi cần.

**Kết luận:** Script đáng tin cậy không suy đoán nguồn nhập từ cách nó được khởi chạy. Nó kiểm tra đúng descriptor, công bố rõ giao thức input, không làm bẩn output và xử lý trường hợp không có người dùng bằng mã lỗi hoặc cấu hình tường minh. Đây là nền tảng để tái sử dụng cùng một công cụ trên terminal, SSH, pipeline, CI/CD, container và hệ thống tự động hóa.

### Nguồn kỹ thuật để tra cứu

- [POSIX Shell Command Language — Redirection, Parameters, Command Execution](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [POSIX `test` — kiểm tra `-t`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/test.html).
- [POSIX `read` utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/read.html).
- [GNU Bash Manual — Bash Builtins (read)](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html).
- [GNU Bash Manual — Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html).
- [OpenSSH manual — ssh(1), tùy chọn `-t`, `-T`, `-n`](https://man.openbsd.org/ssh.1).
- [Docker CLI reference — docker container run](https://docs.docker.com/reference/cli/docker/container/run/).
- [Microsoft Learn — about_Pipelines (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines).
- [Microsoft Learn — Read-Host](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/read-host).
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters).
- [Microsoft Learn — Console.IsInputRedirected](https://learn.microsoft.com/en-us/dotnet/api/system.console.isinputredirected).
- [Microsoft Learn — Windows CMD command reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
