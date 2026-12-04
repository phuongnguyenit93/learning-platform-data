# Viết thông tin trợ giúp và hợp đồng đầu ra

Một script có thể chạy đúng trên máy của tác giả nhưng vẫn khó dùng trong CI hoặc khó tích hợp với chương trình khác. Người dùng không biết cần truyền tham số nào; khi gọi sai, script chỉ báo “failed”; khi gọi `--help`, nó lại sửa tệp; còn khi dữ liệu đi qua pipeline, các dòng “Đang xử lý...” lẫn với kết quả khiến chương trình nhận không thể phân tích.

Những vấn đề đó không nhất thiết nằm ở thuật toán. Chúng nằm ở **giao diện dòng lệnh (CLI)**. Một CLI tốt cần cả **thông tin trợ giúp rõ ràng cho con người** lẫn **hợp đồng đầu ra ổn định cho chương trình**: lệnh nhận gì, in gì lên stdout, thông báo gì trên stderr, trả mã thoát nào và có tạo tác dụng phụ gì không.

Trong chương **Cấu trúc script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn viết `-h`/`--help`, dòng `Usage`, ví dụ gọi lệnh, quy tắc phân tách stdout/stderr, mã thoát và định dạng đầu ra ổn định. Những kỹ năng này kết nối với mục tiêu làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline và script Bash/PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xem **CLI như một giao diện có hợp đồng**, chứ không chỉ là một tập lệnh có thể chạy.
- Viết trang trợ giúp có **cú pháp gọi, tham số, giá trị mặc định, đối số vị trí, ví dụ và mã thoát**.
- Thiết kế `-h`/`--help` **không làm công việc chính**, trả mã `0` khi in trợ giúp thành công.
- Phân biệt **stdout để phát dữ liệu** với **stderr để báo lỗi và chẩn đoán**, nhất là khi stdout được chuyển qua pipe.
- Mô tả định dạng máy đọc được, gồm **schema, dấu phân cách, ký tự đặc biệt, encoding, newline và thứ tự bản ghi**.
- Viết một Bash script có help, parser, kiểm tra đầu vào, định dạng `text`/`tsv` và mã thoát rõ ràng.
- Kiểm thử độc lập stdout, stderr, exit status và hành vi không ghi dữ liệu ngoài ý muốn.
- Đối chiếu nguyên tắc với PowerShell và CMD, không áp dụng máy móc cú pháp giữa các shell.

## 2. CLI cũng là một API

Hãy xem một chương trình dòng lệnh như một giao diện mà các ứng dụng bên ngoài có thể gọi:

```text
                          CLI
 ┌──────────────────────────────────────────────┐
 │ Đầu vào                                      │
 │ - Tên lệnh, options, positional arguments   │
 │ - stdin, environment, config nếu hỗ trợ     │
 ├──────────────────────────────────────────────┤
 │ Đầu ra                                       │
 │ - stdout: dữ liệu, kết quả                  │
 │ - stderr: lỗi, cảnh báo, chẩn đoán          │
 │ - exit status: kết quả thực thi             │
 ├──────────────────────────────────────────────┤
 │ Tác dụng phụ nếu được công bố                │
 │ - Đọc/ghi tệp, gọi mạng, đổi trạng thái     │
 └──────────────────────────────────────────────┘
```

| Thành phần | Câu hỏi hợp đồng phải trả lời |
| --- | --- |
| Lệnh và interpreter | Tên gì, chạy bằng Bash hay PowerShell, phụ thuộc phiên bản nào? |
| Options | Nhận `-h`, `--help`, `--format`, `--output`...? Có viết tắt hoặc gộp cờ không? |
| Positional arguments | Bắt buộc bao nhiêu? Có nhận chuỗi rỗng, dấu cách, tên bắt đầu bằng `-`? |
| Stdin | Có đọc dữ liệu qua pipe hay chỉ lấy từ đối số/tệp? |
| Stdout | Dữ liệu gồm trường nào, mỗi dòng có cấu trúc gì, có header không? |
| Stderr | Khi nào phát warning, error, progress; có in bí mật không? |
| Exit status | Mã `0` nghĩa gì? Những mã khác `0` mang ý nghĩa gì? |
| Side effects | Có tạo file, sửa file, gọi API hoặc cập nhật hệ thống? |
| Tương thích | Phần nào ổn định giữa các phiên bản, phần nào chỉ để người đọc? |

**Ví dụ:** một script hứa xuất TSV mỗi dòng hai trường rồi tự thêm “Hoàn thành 10 bản ghi” vào đầu stdout. Con người vẫn đọc được, nhưng chương trình xử lý TSV có thể phân tích sai. **Hợp đồng đầu ra bị phá vỡ dù script vẫn trả mã thành công.**

### 2.1. Hai nhóm người dùng của cùng công cụ

- **Con người** cần câu lệnh mẫu, hướng dẫn lỗi, cách chọn option và ví dụ minh họa.
- **Chương trình khác** cần stdout đúng schema, mã thoát đúng, không có thông điệp bất ngờ và ít thay đổi qua các phiên bản.

Một CLI được thiết kế tốt có thể đáp ứng cả hai mà không bắt downstream dùng regex để cắt bỏ những câu giới thiệu trong kết quả.

## 3. `Usage` là bản tóm tắt cú pháp

Ví dụ:

```text
Usage: demo-report.sh [-h|--help] [-f text|tsv] [--] ITEM...
```

Theo **quy ước ký hiệu trong tài liệu**:

| Ký hiệu | Ý nghĩa thường dùng |
| --- | --- |
| `[-h]` | Phần **không bắt buộc** |
| `ITEM` | Một đối số bắt buộc |
| `ITEM...` | Một hoặc nhiều ITEM |
| `[ITEM...]` | Không hoặc nhiều ITEM |
| `text|tsv` | Chọn một trong hai giá trị |
| `<PATH>` | Chỗ cần điền một đường dẫn |
| `[--]` | Dấu kết thúc phần tùy chọn nếu parser hỗ trợ |

Dấu `[` và `]` ở đây **không phải ký tự cần gõ**; chúng mô tả cấu trúc. Dòng Usage chưa thay cho việc giải thích `-f` có nghĩa gì, `text` và `tsv` khác nhau thế nào, hay ITEM được phép chứa những ký tự nào.

### 3.1. Đừng hứa cú pháp mà parser chưa hỗ trợ

Một tài liệu có thể viết:

```text
Usage: sample [-q] [--format text|jsonl] [--] SOURCE...
```

Nhưng nếu code chỉ hỗ trợ `--format=jsonl` mà không hỗ trợ `--format jsonl`, help cần thể hiện đúng. Tương tự, cần ghi rõ có cho **option xen kẽ positional argument** hay parser dừng khi gặp positional đầu tiên.

Những điểm cần xác định:

- `--format=tsv` có được chấp nhận cùng `--format tsv` không?
- Một option xuất hiện nhiều lần sẽ bị từ chối, lấy lần cuối hay gộp giá trị?
- `--` có được tiêu thụ như dấu kết thúc option không?
- Khi không truyền tùy chọn, **default** là gì?
- Một tên đường dẫn tương đối được diễn giải từ working directory nào?
- CLI chỉ dùng Bash hay phải chạy được với POSIX `sh`?

`Usage` là **cam kết về khả năng gọi**, không phải danh sách chức năng dự kiến.

## 4. Trang `--help` hữu ích nên có gì?

Một cấu trúc được nhiều CLI sử dụng:

```text
demo-report.sh — Tạo báo cáo trạng thái từ mã mục

Usage:
  demo-report.sh [-h|--help]
  demo-report.sh [-f text|tsv] [--] ITEM...

Arguments:
  ITEM                  Một hoặc nhiều mã ASCII, không có khoảng trắng.

Options:
  -h, --help            In trợ giúp và thoát.
  -f, --format FORMAT   Chọn text hoặc tsv (mặc định: text).
      --format=FORMAT   Dạng viết liền của tùy chọn dài.
      --                Kết thúc phần tùy chọn.

Output:
  text                  Mỗi dòng: item=NAME status=ok.
  tsv                   Mỗi dòng: NAME<TAB>ok, không có header.
  stderr                Chỉ lỗi và thông tin chẩn đoán.

Exit status:
  0                     Thành công hoặc in help thành công.
  2                     Sai tùy chọn hoặc giá trị đầu vào.
  khác 0                Lỗi I/O hoặc lỗi thực thi khác.

Examples:
  demo-report.sh api worker
  demo-report.sh --format=tsv -- api worker
  demo-report.sh -f tsv -- -internal
```

Không phải mọi CLI cần đúng các nhãn tiếng Anh này, nhưng **người dùng mới phải biết cách gọi thành công mà không cần đọc code**. Với công cụ có subcommand, mỗi subcommand có thể có help riêng.

### 4.1. Mô tả hành vi cụ thể, không dùng tên mơ hồ

**Mơ hồ:** “`--quiet`: tắt output.”

**Cụ thể:** “`--quiet`: không in thông tin tiến độ lên stderr; stdout dữ liệu không thay đổi.”

Nếu CLI thực sự tắt cả stdout thì phải ghi đúng. Khi một tùy chọn tác động đến pipeline, người dùng cần biết **luồng nào thay đổi**.

### 4.2. Công bố ràng buộc và đơn vị

Ví dụ một công cụ có timeout:

```text
--timeout SECONDS    Chờ tối đa theo giây (mặc định 30).
--retries N          Số lần thử lại, 0..5 (mặc định 2).
--output PATH        Ghi kết quả ra PATH; từ chối ghi đè nếu thiếu --force.
```

Không ghi rằng script từ chối ghi đè nếu parser và logic ghi file chưa thực hiện đúng bảo vệ đó. Tài liệu cần phản ánh **hành vi thực tế và giới hạn đã được kiểm thử**.

## 5. `--help` không nên làm công việc chính

Một quy ước đáng dùng:

1. `-h`/`--help` không yêu cầu những positional argument bắt buộc cho công việc chính.
2. Trang trợ giúp được xuất **trước khi** script tạo/sửa file, gọi API, tải secrets hoặc khởi chạy tác vụ chính.
3. Nếu trợ giúp được in thành công, exit status là `0`.
4. Nếu in help thất bại do I/O, trạng thái thất bại phải được phản ánh.

Minh họa Bash:

```bash
case "${1-}" in
  -h|--help)
    print_help
    exit "$?"
    ;;
esac

# Logic xử lý nghiệp vụ bắt đầu từ đây.
```

`exit "$?"` dùng **ngay sau** `print_help` để không biến mã lỗi in help thành mã của một lệnh log khác. Đây chỉ là phác thảo; parser hoàn chỉnh sẽ được trình bày sau.

Thiết kế nên tránh:

```bash
# Không nên làm side effect trước khi kiểm tra help:
prepare_output_directory
load_credentials
parse_help_option
```

**`-h` và `--help` là quy ước ứng dụng, không phải tính năng Bash tự sinh cho mọi script.** PowerShell thường dùng `Get-Help`; nhiều lệnh CMD/Windows dùng `/?`. Chọn giao diện phù hợp với hệ sinh thái và công bố chính xác.

## 6. Tách stdout dữ liệu khỏi stderr chẩn đoán

Trong Unix/Bash, ba file descriptor chuẩn thường được mô tả:

| Luồng | FD | Hợp đồng thường gặp |
| --- | --- | --- |
| **stdin** | `0` | Đầu vào được truyền qua tệp hoặc pipe nếu CLI có hỗ trợ |
| **stdout** | `1` | Kết quả/dữ liệu dùng cho bên nhận |
| **stderr** | `2` | Lỗi, cảnh báo, chẩn đoán |

```text
                 Script hoặc CLI
 stdin (0) ──────────────►│
                          ├────────► stdout (1): DỮ LIỆU
                          └────────► stderr (2): LỖI / LOG

 exit status: một trạng thái trả về khi chương trình kết thúc
```

Ví dụ Bash:

```bash
printf 'item=api status=ok\n'              # Ghi stdout
printf 'error: dữ liệu không hợp lệ\n' >&2  # Ghi stderr
```

Nếu chạy:

```bash
bash demo-report.sh --format=tsv api | cut -f1
```

`cut` chỉ nhận **stdout** của script qua pipe. Một dòng “Đang xử lý...” in nhầm lên stdout có thể bị `cut` coi là dữ liệu và phá pipeline.

### 6.1. Progress không được lẫn vào schema máy đọc

**Output kém ổn định:**

```text
Đang quét các mục...
api	ok
worker	ok
Hoàn thành!
```

Nếu format `tsv` hứa **mỗi dòng có đúng hai trường**, hai dòng tiếng Việt ở đầu/cuối không đúng schema.

**Thiết kế tốt hơn:**

```text
stdout:
api	ok
worker	ok

stderr:
progress: đã xử lý 2 mục
```

Không phải CLI nào cũng cần progress. Nhiều chương trình chỉ hiển thị progress khi stderr nối với terminal hoặc khi có `--verbose`. Điều cần thiết là **quy tắc rõ và không làm bẩn stdout dữ liệu**.

### 6.2. Lỗi tham số đi ra stderr

Giả sử người dùng gọi:

```bash
bash demo-report.sh --format=xml api
```

Một script có thể ghi:

```text
error: định dạng không hỗ trợ: xml
Usage: demo-report.sh [-h|--help] [-f text|tsv] [--] ITEM...
Try 'demo-report.sh --help' for details.
```

lên **stderr**, không tạo dữ liệu trên stdout và thoát bằng mã khác `0`. Quy ước hay dùng: **help chủ động** ra stdout với mã `0`, còn **usage do gọi sai** ra stderr với mã lỗi.

Đây là chính sách thiết kế phổ biến, không phải luật bắt buộc do hệ điều hành áp đặt lên mọi CLI có sẵn.

## 7. Exit status cũng thuộc hợp đồng

Script không chỉ trả văn bản; chương trình gọi còn đọc được **trạng thái thoát**.

Ví dụ một hợp đồng:

| Tình huống | Stdout | Stderr | Exit status |
| --- | --- | --- | --- |
| `--help` hợp lệ | Nội dung trợ giúp | Rỗng | `0` nếu in được |
| Hai ITEM hợp lệ | Hai dòng dữ liệu | Rỗng | `0` nếu xuất thành công |
| Thiếu ITEM | Rỗng | Lỗi + Usage | `2` |
| Tùy chọn lạ | Rỗng | Lỗi + Usage | `2` |
| Format không hỗ trợ | Rỗng | Lỗi + Usage | `2` |
| Lỗi ghi stdout giữa chừng | Có thể **một phần dữ liệu** | Có thể có thông báo lỗi | Khác `0` hoặc tiến trình bị tín hiệu kết thúc |

**Mã `2` là lựa chọn của bài demo**, không phải quy ước chung cho mọi chương trình. CLI khác có thể dùng `1`, `64` hoặc các mã nghiệp vụ riêng. Hãy ghi những mã **thực sự được cài đặt**, không sao chép bảng của công cụ khác.

### 7.1. Stderr không đồng nghĩa thất bại

Một chương trình có thể in warning trên stderr nhưng trả `0`. Ngược lại, một CLI khác trả mã lỗi dù không in gì. Hãy kiểm tra cả ba tín hiệu:

```bash
if bash demo-report.sh --format=tsv api; then
  printf 'Lệnh đã thành công\n' >&2
else
  status=$?
  printf 'Lệnh đã thất bại với mã %s\n' "$status" >&2
fi
```

Với Bash, `if command; then` cho phép bắt trạng thái ngay; trong nhánh `else`, cần lấy `$?` **trước lệnh ghi log**. Tránh in `echo debug` rồi mới hỏi `$?`, vì nó sẽ phản ánh trạng thái của `echo`.

### 7.2. Tập kết quả rỗng có phải lỗi?

Ví dụ `grep` thường trả `1` khi không có dòng khớp. Một CLI báo cáo khác có thể coi dữ liệu không khớp là **thành công với stdout rỗng**.

Hãy quyết định rõ:

- **Tập rỗng là kết quả hợp lệ:** stdout rỗng, exit `0`.
- **Nghiệp vụ yêu cầu ít nhất một kết quả:** có thể chọn mã khác `0` và thông báo cụ thể.
- **Không đọc được nguồn:** lỗi I/O, không được đánh đồng với “không tìm thấy”.

Trong mỗi trường hợp, help, test và code phải có cùng cách diễn giải.

## 8. Định dạng đầu ra cho người và cho máy

Chế độ **human-readable** ưu tiên dễ đọc; chế độ **machine-readable** ưu tiên schema ổn định và phân tích được.

| Thuộc tính | Chế độ `text` | Chế độ `tsv` |
| --- | --- | --- |
| Mục đích | Người đọc trực tiếp | Consumer trong pipeline |
| Mỗi dòng | `item=api status=ok` | `api<TAB>ok` |
| Header | Không trong demo | Không trong demo |
| Thứ tự | Theo thứ tự đối số | Theo thứ tự đối số |
| Giá trị trạng thái | `ok` | `ok` |
| Dấu phân cách | Theo format text | Đúng một TAB |
| Progress stdout | Không | Không |
| Newline trong Bash/Unix demo | LF | LF |

Nếu mode `text` không được công bố là machine-readable, có thể cải tiến thông điệp theo hướng dễ hiểu hơn. Nhưng thay đổi số cột hoặc kiểu giá trị ở mode `tsv` có thể phá consumer, ngay cả khi bảng vẫn trông hợp lý đối với con người.

### 8.1. Ký tự đặc biệt và dấu phân cách

Một TSV cần chính sách cho các giá trị chứa:

- TAB.
- Newline.
- Ký tự điều khiển.
- Trường rỗng.
- Chuỗi có thể chứa dấu phân cách.

Script demo ở dưới **chỉ cho ITEM là mã ASCII** gồm chữ cái, số, `_` và `-`. Không có tab/newline nên có thể đưa trực tiếp vào cột TSV. Đây là **ràng buộc của demo**; CLI thực tế có thể cho phép Unicode và trường tự do nhưng cần escape hoặc định dạng thích hợp.

### 8.2. CSV, JSON và JSON Lines cần serializer

CSV có thể chứa:

```csv
service,message
api,"timeout, retry"
```

Dấu phẩy trong trường thứ hai là **dữ liệu**, không phải dấu phân cách trường. `awk -F,` không phải parser CSV đầy đủ.

Với JSON, câu lệnh như:

```bash
# KHÔNG AN TOÀN với chuỗi bất kỳ chưa được escape:
printf '{"name":"%s"}\n' "$name"
```

có thể tạo JSON sai hoặc thay đổi nghĩa khi tên chứa `"`/backslash/newline. Hãy dùng thư viện/serializer JSON đúng chuẩn hoặc **validation tương ứng với schema** trước khi tạo output.

### 8.3. Encoding, newline, thứ tự, locale

Hợp đồng máy đọc nên nêu:

- Encoding cụ thể, ví dụ UTF-8 không BOM.
- Ký tự phân cách bản ghi, ví dụ LF (`\n`).
- Có header không, số trường và thứ tự cột.
- Giá trị rỗng được biểu diễn ra sao.
- Số có dấu chấm hay dấu phẩy thập phân, ngày giờ/timezone theo quy tắc nào.
- Có ký tự màu ANSI, biểu tượng hoặc dòng progress không.
- Có **bảo đảm thứ tự** hay consumer phải tự sắp xếp.

Đầu ra của PowerShell 5.1, PowerShell 7, CMD và shell Unix có thể khác **encoding/line endings mặc định** khi chuyển hướng vào tệp. Nếu format dùng để giao tiếp giữa hệ thống, cần kiểm tra byte thật trên môi trường đích.

## 9. Thiết kế parser để help và output khớp nhau

Một parser có hợp đồng rõ:

```text
Nhận argv
    │
    ▼
-h hoặc --help? ──Có────► In help và thoát 0
    │ Không
    ▼
Đọc options được công bố
    │
    ├─ Unknown/missing value ──► stderr + Usage, thoát 2
    │
    ▼
Gặp --? ──────────────────────► Kết thúc đọc options
    │
    ▼
Kiểm tra positional ITEM...
    │
    ├─ Sai ───────────────────► stderr + Usage, thoát 2
    │
    ▼
Kiểm tra toàn bộ dữ liệu đầu vào
    │
    ▼
In stdout đúng schema
    │
    ▼
Trả mã theo kết quả thực tế
```

**`--` là quy ước parser của chương trình đích**, không phải cú pháp quote và không tự có ở mọi CLI. Nó cho phép giá trị bắt đầu bằng `-` trở thành positional argument.

```bash
bash demo-report.sh --format=tsv -- -internal
```

Ở ví dụ này, nếu parser hỗ trợ, `--` bị tiêu thụ và `-internal` là ITEM.

### 9.1. Có nhận option sau positional không?

Hai câu lệnh:

```text
demo-report.sh -f tsv api worker
demo-report.sh api -f tsv
```

không bắt buộc tương đương. Parser demo bên dưới **chỉ nhận options trước positional đầu tiên**; từ positional đầu trở đi, những đối số còn lại được xem là ITEM. Help cần nêu điều đó.

### 9.2. Quoting bảo toàn đối số, không tắt parser

```bash
file='-internal'
bash demo-report.sh -- "$file"
```

`"$file"` bảo toàn một đối số, còn `--` cho parser biết từ đây không đọc option. Hai cơ chế giải quyết **hai vấn đề khác nhau**. Không tạo một chuỗi lệnh chứa dữ liệu rồi chạy bằng `eval`; khi truyền danh sách trong Bash, ưu tiên mảng và `"${array[@]}"`.

## 10. Ví dụ đầy đủ: Bash CLI có help và hợp đồng stdout

Đây là script **chỉ in dữ liệu**, không đọc/ghi tệp hoặc gọi mạng và không cần quyền quản trị. Nó minh họa giao diện CLI, **không thực hiện kiểm tra trạng thái dịch vụ thật**.

Hợp đồng được công bố:

1. Nhận `-h`, `--help`, `-f FORMAT`, `--format FORMAT`, `--format=FORMAT`, `--`.
2. FORMAT chỉ nhận `text` hoặc `tsv`, mặc định `text`.
3. Yêu cầu ít nhất một ITEM. ITEM không rỗng và chỉ có chữ ASCII, chữ số, `_`, `-`.
4. Options chỉ được đọc **trước positional đầu tiên**. Dùng `--` nếu ITEM đầu bắt đầu bằng `-`.
5. Mỗi ITEM hợp lệ tạo **một dòng** theo thứ tự nhận, không có header và progress.
6. `text`: `item=NAME status=ok`; `tsv`: `NAME<TAB>ok`.
7. Help thành công trả `0`; tham số sai trả `2`; lỗi ghi stdout trả trạng thái lỗi.

### 10.1. Toàn bộ tệp `demo-report.sh`

```bash
#!/usr/bin/env bash

# Demo giao diện, không dùng set -e để bắt lỗi có chủ đích.
set -u

print_usage() {
  printf 'Usage: demo-report.sh [-h|--help] [-f text|tsv] [--] ITEM...\n'
}

print_help() {
  cat <<'HELP'
demo-report.sh — Minh họa hợp đồng đầu ra cho CLI Bash

Usage:
  demo-report.sh -h|--help
  demo-report.sh [-f text|tsv] [--] ITEM...

Arguments:
  ITEM                   Mã không rỗng: A-Z, a-z, 0-9, _ và -.
                         Cần ít nhất một ITEM; giữ thứ tự đầu vào.

Options:
  -h, --help             In trợ giúp và thoát thành công.
  -f, --format FORMAT    Chọn text hoặc tsv (mặc định: text).
      --format=FORMAT    Dạng viết liền của tùy chọn dài.
      --                 Kết thúc phần tùy chọn.

Output:
  text                   Mỗi ITEM: item=NAME status=ok
  tsv                    Mỗi ITEM: NAME<TAB>ok
                         Không header hoặc progress trên stdout.
  stderr                 Thông báo lỗi và usage khi đối số sai.

Exit status:
  0                      Thành công hoặc in help thành công.
  2                      Sai tùy chọn/giá trị hoặc thiếu ITEM.
  khác 0                 Lỗi ghi stdout hay lỗi chạy ngoài dự kiến.

Examples:
  demo-report.sh api worker
  demo-report.sh -f tsv -- api worker
  demo-report.sh --format=tsv -- -internal

Options must precede the first positional ITEM.
HELP
}

fail_usage() {
  printf 'error: %s\n' "$1" >&2
  print_usage >&2
  printf "Try 'demo-report.sh --help' for details.\n" >&2
  exit 2
}

format=text

while (($# > 0)); do
  case "$1" in
    -h|--help)
      print_help
      exit "$?"
      ;;
    -f|--format)
      if (($# < 2)); then
        fail_usage "$1 cần giá trị text hoặc tsv"
      fi
      format=$2
      shift 2
      ;;
    --format=*)
      format=${1#--format=}
      shift
      ;;
    --)
      shift
      break
      ;;
    -*)
      fail_usage 'tùy chọn không được hỗ trợ'
      ;;
    *)
      # Option phải đứng trước positional đầu tiên.
      break
      ;;
  esac
done

case "$format" in
  text|tsv) ;;
  *) fail_usage 'FORMAT chỉ được là text hoặc tsv' ;;
esac

if (($# == 0)); then
  fail_usage 'cần ít nhất một ITEM'
fi

# Validate toàn bộ dữ liệu trước khi in để lỗi input không tạo
# những dòng output thành công nhưng chưa đủ.
for item in "$@"; do
  case "$item" in
    ''|*[!abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-]*)
      fail_usage 'ITEM chỉ được gồm chữ ASCII, số, _ hoặc -'
      ;;
  esac
done

for item in "$@"; do
  if [[ $format == tsv ]]; then
    if printf '%s\tok\n' "$item"; then
      :
    else
      status=$?
      printf 'error: không ghi được stdout\n' >&2
      exit "$status"
    fi
  else
    if printf 'item=%s status=ok\n' "$item"; then
      :
    else
      status=$?
      printf 'error: không ghi được stdout\n' >&2
      exit "$status"
    fi
  fi
done

exit 0
```

**Nền tảng:** script dùng Bash, không phải POSIX `sh` thuần; `(($# > 0))`, `[[ ... ]]` là cú pháp Bash. Chạy `bash demo-report.sh` là chọn interpreter tường minh. Khi chạy file trực tiếp trên Unix, shebang `#!/usr/bin/env bash` chỉ hoạt động nếu môi trường có `/usr/bin/env` và tìm được Bash trong PATH; file thường còn cần quyền thực thi.

### 10.2. Vì sao `print_help` dùng quoted heredoc?

```bash
cat <<'HELP'
Nội dung nguyên văn $PATH và $(some_command)
HELP
```

Dấu nháy trong `<<'HELP'` giúp Bash **không mở rộng biến và không thực hiện command substitution** bên trong nội dung help. Các chuỗi `$PATH`, `$(some_command)` được in như ví dụ văn bản, không trở thành lệnh.

Nếu dùng `printf`, cũng nên dùng format string cố định. Tránh đưa một chuỗi người dùng trực tiếp làm **format string** vì `%`, backslash và các định dạng đặc biệt có thể thay đổi cách in.

### 10.3. Vì sao kiểm tra tất cả ITEM trước khi in?

```bash
bash demo-report.sh --format=tsv api 'tên có dấu cách'
```

Script từ chối **toàn bộ lời gọi** vì ITEM cuối sai quy tắc. Nếu kiểm tra rồi in từng item trong một vòng duy nhất, nó có thể đã in `api<TAB>ok` trước khi phát hiện lỗi. Kiểm tra toàn bộ đầu vào trước giúp **tránh stdout một phần do dữ liệu tham số sai**.

Lưu ý, lỗi I/O khi đang xuất dữ liệu **vẫn có thể xảy ra sau khi in một phần**: pipe bị đóng, filesystem đầy hoặc consumer gặp lỗi. Nếu nghiệp vụ yêu cầu “toàn bộ hoặc không có gì”, cần một cơ chế buffer/commit hoặc giao thức giao dịch khác; `printf` không tạo tính nguyên tử đó.

### 10.4. Vì sao không bật `set -e` một cách máy móc?

`set -e` có các ngoại lệ theo ngữ cảnh trong Bash, đặc biệt với `if`, `&&`, `||`, function và pipeline. Demo kiểm tra kết quả `printf` rõ ràng bằng:

```bash
if printf '%s\n' 'data'; then
  :
else
  status=$?
  printf 'error: ghi thất bại\n' >&2
  exit "$status"
fi
```

Trong nhánh `else`, `status=$?` phải là lệnh đầu để giữ mã **trước** khi dòng ghi lỗi có thể thay `$?`. Nếu pipe bị đóng và tiến trình nhận SIGPIPE trên Unix, chương trình có thể kết thúc do tín hiệu **trước khi** nhánh `else` chạy; mã bên gọi nhận được còn phụ thuộc môi trường và tín hiệu.

## 11. Các lời gọi mẫu và kết quả dự kiến

Giả sử đã lưu toàn bộ script thành `demo-report.sh` tại thư mục thử nghiệm. Dưới đây dùng **Bash tường minh** để không cần quyền `+x` trên chính tệp.

### 11.1. In trợ giúp

```bash
bash demo-report.sh --help
```

Kết quả là nội dung help, **không có bản ghi `item=...`**, không tạo file và trả trạng thái `0` khi in thành công.

### 11.2. Format mặc định

```bash
bash demo-report.sh api worker
```

Stdout:

```text
item=api status=ok
item=worker status=ok
```

Stderr thông thường **rỗng**; mỗi ITEM tạo đúng một dòng.

### 11.3. Định dạng TSV

```bash
bash demo-report.sh -f tsv api worker
```

Stdout gồm hai bản ghi, giữa các trường là **ký tự TAB thực**:

```text
api	ok
worker	ok
```

Trong Unix, có thể lấy cột đầu:

```bash
bash demo-report.sh --format=tsv api worker | cut -f1
```

Kết quả:

```text
api
worker
```

Do stdout không chứa progress hoặc thông báo lỗi, `cut` chỉ nhận đúng những dòng dữ liệu hợp lệ.

### 11.4. Mã bắt đầu bằng dấu `-`

```bash
bash demo-report.sh --format=tsv -- -internal
```

Parser tiêu thụ `--`, sau đó `-internal` là ITEM và tạo bản ghi `-internal<TAB>ok`. Ngược lại:

```bash
bash demo-report.sh -internal
```

sẽ bị từ chối là tùy chọn không hỗ trợ. **Quoting `'-internal'` không thay thế `--`** vì dấu nháy bị Bash loại bỏ trước khi parser nhận chuỗi.

### 11.5. Lỗi tham số không xuất dữ liệu

```bash
bash demo-report.sh --format=xml api
bash demo-report.sh
bash demo-report.sh --unknown api
bash demo-report.sh --format=tsv api 'có dấu cách'
```

Theo hợp đồng demo, mỗi trường hợp đều tạo thông báo lỗi/Usage trên stderr, stdout **rỗng**, exit `2`. Việc script từ chối ITEM có dấu tiếng Việt ở đây là **ràng buộc giả định để giữ schema TSV đơn giản**, không phải giới hạn chung của Bash hay định dạng TSV.

## 12. Kiểm thử stdout, stderr và exit status độc lập

Chỉ quan sát màn hình terminal **không đủ** để chứng minh một CLI tuân thủ hợp đồng. Bạn cần thu riêng stdout, stderr và mã thoát.

Ví dụ Bash sử dụng **thư mục tạm riêng**, không ghi đè các file sẵn có của dự án:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  # Chỉ chạy khi ./demo-report.sh là script minh họa đã xác minh.
  bash ./demo-report.sh --format=tsv api worker \
    > "$demo_dir/stdout.txt" \
    2> "$demo_dir/stderr.txt"
  status=$?

  printf 'Exit status: %s\n' "$status"
  printf 'Số dòng stdout: '
  wc -l < "$demo_dir/stdout.txt"
  printf 'Số byte stderr: '
  wc -c < "$demo_dir/stderr.txt"
)
```

Kết quả dự kiến:

```text
Exit status: 0
Số dòng stdout: 2
Số byte stderr: 0
```

`wc -l` đếm **số ký tự newline**, không chứng minh các trường TSV đúng. Kiểm thử hợp đồng còn phải so sánh **giá trị từng cột** và nội dung byte theo yêu cầu.

### 12.1. Trường hợp sai tham số

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  bash ./demo-report.sh --format=xml api \
    > "$demo_dir/stdout.txt" \
    2> "$demo_dir/stderr.txt"
  status=$?

  printf 'Exit status: %s\n' "$status"
  printf 'Số byte stdout: '
  wc -c < "$demo_dir/stdout.txt"
  printf 'Nội dung stderr:\n'
  cat < "$demo_dir/stderr.txt"
)
```

Kỳ vọng: `status=2`, stdout không có byte, stderr có lỗi định dạng và một dòng Usage. Không nhất thiết nên khóa chặt dấu câu trong stderr như một **API máy đọc**, trừ khi công cụ cố ý công bố cấu trúc error messages ổn định.

### 12.2. Trang help không được tạo side effects

Với công cụ thật có khả năng đọc secrets hoặc gọi mạng, kiểm thử `--help` nên dùng môi trường cô lập:

1. Chạy trong thư mục tạm, không chứa file quan trọng.
2. Dùng config và biến môi trường thử nghiệm, không chứa khóa truy cập thật.
3. Kiểm tra tệp và trạng thái bên ngoài có bị thay đổi hay không.
4. Xác minh stdout chứa help và stderr rỗng trong tình huống bình thường.
5. Xác minh mã thoát `0` khi help in thành công.

Không mặc định một công cụ chưa kiểm chứng có help an toàn chỉ vì có option `--help`. Bản demo ở trên không có logic tạo file/mạng; ví dụ test chỉ tạo file **để lưu kết quả kiểm thử** trong thư mục tạm, khác với side effect của chính CLI.

### 12.3. Test matrix gợi ý

| Trường hợp | Lời gọi | Điều cần kiểm tra |
| --- | --- | --- |
| Help ngắn | `-h` | stdout help, status `0` |
| Help dài | `--help` | stdout help, status `0` |
| Default | `api` | Một dòng text |
| TSV | `--format=tsv api` | Một dòng hai trường tab |
| Dạng option tách | `--format tsv api` | Tương đương dạng `=` |
| Nhiều mục | `api worker` | Hai dòng đúng thứ tự |
| Dấu `--` | `-- -internal` | `-internal` là ITEM |
| Thiếu ITEM | Không đối số | stderr, status `2`, stdout rỗng |
| Tùy chọn không biết | `--unknown` | stderr, status `2` |
| Format thiếu giá trị | `--format` | stderr, status `2` |
| Format sai | `--format=xml api` | stderr, status `2` |
| ITEM rỗng | `''` | stderr, status `2` |
| ITEM có tab/newline | Giá trị chứa ký tự điều khiển | stderr, status `2` |
| ITEM có khoảng trắng | `'a b'` | stderr, status `2` |

Không dựa vào **thứ tự hiển thị khi gộp stdout và stderr** trong một log duy nhất; hai luồng có buffering riêng. Hãy kiểm tra chúng độc lập.

## 13. Tên script động trong trang trợ giúp

Một số công cụ muốn hiển thị tên lệnh thực tế:

```bash
script_name=${0##*/}
printf 'Usage: %s [OPTIONS] ITEM...\n' "$script_name"
```

`${0##*/}` lấy phần sau dấu `/` cuối của `$0` bằng **parameter expansion của Bash/POSIX sh**, không cần gọi `basename` chỉ để tạo dòng Usage.

Tuy nhiên:

- Khi chạy qua wrapper hoặc symlink, `$0` có thể chứa tên được dùng để gọi, không nhất thiết đường dẫn file gốc.
- Khi **source** script, `$0` thường là tên shell/script cha, không phải đường dẫn của tệp đang được source.
- Với một lệnh cài đặt ổn định như `mytool`, việc dùng **tên giao diện chính thức** có thể dễ đọc hơn những đường dẫn dài hoặc tên nội bộ.
- Dùng `printf 'Usage: %s ...\n' "$script_name"` để giá trị động không bị diễn giải như **format string**.

Demo trong bài giữ tên cố định `demo-report.sh` cho dễ test. Trong sản phẩm thực tế, chọn cách hiển thị tên gọi theo cơ chế cài đặt và tài liệu.

## 14. Tách chế độ dành cho con người khỏi chế độ máy

Một CLI ngoài đời có thể cung cấp:

```text
mytool --help
mytool --version
mytool --format=jsonl ...
mytool --verbose ...
mytool --quiet ...
```

Không bắt buộc mọi CLI đều có tất cả tên trên. **Chỉ công bố option đã được triển khai**, và định nghĩa rõ chúng tác động tới stream hoặc mã thoát nào.

### 14.1. `--verbose` và progress

Khi thêm `--verbose`, cần quyết định:

- Log ghi vào **stderr**, stdout hay file riêng?
- Có chứa đường dẫn nhạy cảm, token, environment variables, tên người dùng không?
- Có timestamp và timezone không, schema log có cần cố định không?
- Có giới hạn số dòng khi xử lý hàng triệu mục không?
- Nếu đang được gọi qua pipe, có in mã màu ANSI vào dữ liệu không?

Progress có thể gây chi phí, lộ thông tin và thay đổi kết quả nếu trộn nhầm stdout. Không nên dựa vào việc terminal đang hiển thị đẹp để khẳng định dữ liệu máy nhận cũng đúng.

### 14.2. `--quiet` không nên che lỗi thật

Một thiết kế phù hợp có thể cho `--quiet` tắt progress và thông báo thành công không cần thiết trên stderr, **vẫn giữ dữ liệu stdout và lỗi nghiêm trọng**. Nếu muốn im lặng tuyệt đối cả stderr, cần một tùy chọn hoặc hợp đồng riêng: điều đó có hậu quả lớn với khả năng chẩn đoán.

Không dùng `2>/dev/null` hoặc `|| true` một cách bừa bãi để làm mọi tác vụ trông như thành công. Mã thoát, dữ liệu và chẩn đoán cần được xử lý theo mục đích.

### 14.3. `--version` cũng là một giao diện

Ví dụ:

```text
mytool 1.2.0
```

Quyết định nó được in trên stream nào, có thêm build metadata không và trạng thái khi thành công là gì. Nếu việc in version được dùng trong script kiểm tra phụ thuộc, **đừng âm thầm thay định dạng** khiến phần mềm kiểm thử bị sai.

### 14.4. Help có thể được dịch; schema không được đổi tùy ý

Có thể dịch “Examples” thành “Ví dụ” hoặc cải thiện văn phong giúp người đọc. Nhưng consumer phải sử dụng định dạng `tsv`, `jsonl` hoặc API đối tượng đã công bố, **không parse trang `--help` như một nguồn dữ liệu**.

## 15. Hợp đồng và khả năng tương thích giữa các phiên bản

Khi có hệ thống phụ thuộc một CLI, những thay đổi dưới đây có thể là **breaking change**:

| Thay đổi | Hậu quả có thể xảy ra |
| --- | --- |
| Thêm dòng progress vào stdout TSV | Consumer tưởng đó là một bản ghi |
| Đổi `ok` thành `OK` | Bộ lọc phân biệt hoa/thường sai |
| Thêm cột thứ ba không thông báo | Consumer đếm cột hoặc parse schema lỗi |
| Đổi thứ tự mặc định | Diff/test và downstream dựa thứ tự không còn đúng |
| Đổi trạng thái tập rỗng từ `0` sang `1` | Nhánh `&&`, `||`, retry thay đổi |
| Cho ITEM chứa tab/newline nhưng không escape | Phá phân cách trường và bản ghi |
| Đổi LF/UTF-8 sang CRLF/UTF-16LE | Consumer nhận byte không tương thích |
| Đổi `--format` thành `--output-format` | Các script gọi option cũ thất bại |

### 15.1. Cách phát triển an toàn

1. Coi help, output schema và exit status là **tài liệu công khai của công cụ**.
2. Cập nhật code, help và test **cùng một thay đổi**.
3. Khi schema phải đổi, cân nhắc **version hóa format** hoặc thêm lựa chọn mới thay vì thay âm thầm.
4. Giữ backward compatibility trong thời gian chuyển đổi nếu consumer đang phụ thuộc.
5. Kiểm thử trên đúng interpreter, shell options, locale, encoding và CI runner.

Một script nội bộ nhỏ có thể ít ràng buộc hơn dịch vụ công cộng. Nhưng ngay cả nội bộ, một dòng stdout bất ngờ cũng có thể làm hỏng job tự động hóa của đồng nghiệp.

## 16. PowerShell: trợ giúp và hợp đồng pipeline đối tượng

PowerShell có hệ thống trợ giúp riêng cho cmdlet và function. Thay vì tự parse `--help` như Bash, bạn có thể dùng **comment-based help** và `Get-Help` cho function.

Ví dụ:

```powershell
function Get-DemoReport {
    <#
    .SYNOPSIS
    Trả thông tin trạng thái minh họa cho từng mục.

    .DESCRIPTION
    Tạo các đối tượng có thuộc tính Item và Status.
    Không đọc hoặc sửa tệp.

    .PARAMETER Item
    Một hoặc nhiều mã mục cần xuất kết quả.

    .EXAMPLE
    Get-DemoReport -Item 'api', 'worker'
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Item
    )

    foreach ($name in $Item) {
        [pscustomobject]@{
            Item   = $name
            Status = 'ok'
        }
    }
}

Get-Help Get-DemoReport -Full
Get-DemoReport -Item 'api', 'worker'
```

Function trên xuất **đối tượng PowerShell**, không phải mỗi dòng TSV. Một pipeline PowerShell nên đọc **thuộc tính** thay vì parse văn bản căn cột:

```powershell
Get-DemoReport -Item 'api', 'worker' |
    Where-Object { $_.Status -eq 'ok' } |
    Select-Object -ExpandProperty Item
```

Kết quả là hai chuỗi `api`, `worker`. Việc hiển thị các đối tượng thành bảng trên terminal là bước **format của host**, không phải schema byte bất biến.

### 16.1. Kênh success, error và verbose

| Nhu cầu | Cơ chế PowerShell thường dùng |
| --- | --- |
| Xuất đối tượng vào success pipeline | Đưa đối tượng trực tiếp ra pipeline hoặc `Write-Output` |
| Báo lỗi không kết thúc | `Write-Error` theo hợp đồng lỗi |
| Tạo terminating error | `throw`, hoặc `-ErrorAction Stop` ở cmdlet phù hợp |
| Log khi người dùng bật verbose | `Write-Verbose` |
| Xem trợ giúp function/cmdlet | `Get-Help Command-Name -Full` |

**Không dùng `Write-Host` như API dữ liệu để downstream parse.** Nó hướng tới thông báo trên host và có tương tác với information stream trên PowerShell hiện đại, khác với việc trả đối tượng thành công qua pipeline.

Với cmdlet, một lỗi **non-terminating** có thể không bị bắt bởi `try/catch` thông thường nếu không chuyển thành terminating error. Việc thiết kế error contract phải phù hợp với **cơ chế lỗi của PowerShell**, không suy từ exit code Unix.

### 16.2. Khi cần dữ liệu truyền ra ngoài PowerShell

PowerShell có `ConvertTo-Json`, `ConvertTo-Csv`, `Export-Csv`, `Set-Content`, `Out-File`... Ví dụ:

```powershell
Get-DemoReport -Item 'api', 'worker' |
    ConvertTo-Json
```

`ConvertTo-Json` serialize đối tượng thành văn bản JSON. Nếu đưa JSON sang hệ thống khác, cần công bố **độ sâu serialize, cách biểu diễn array, encoding, newline** và kiểm tra ở phiên bản PowerShell thực tế.

**Windows PowerShell 5.1 và PowerShell 7+ có mặc định encoding khác nhau** khi redirect hoặc ghi tệp. Một CLI cần output byte ổn định phải chọn encoding có chủ đích, không chỉ tin vào cách text hiển thị trên terminal.

### 16.3. Mã lỗi PowerShell không chỉ là `$LASTEXITCODE`

- `$?` là Boolean cho biết lệnh/pipeline PowerShell gần nhất thành công theo quy tắc của PowerShell.
- `$LASTEXITCODE` lưu mã thoát của chương trình native gần nhất hoặc một số lời gọi script phù hợp.
- Một function xuất đối tượng `{ Status = 'failed' }` **không tự động làm `$LASTEXITCODE` khác `0`**.
- Với một script chạy dưới `pwsh -File`, tác giả có thể dùng `exit N` để công bố mã tiến trình theo chính sách. `Get-Help` hoặc một function thường không có cùng hợp đồng exit code của native executable.

Khi tích hợp PowerShell với Bash/CMD, phân biệt **đối tượng trong PowerShell pipeline**, **văn bản serialize**, **error records** và **mã thoát của tiến trình**.

## 17. CMD/batch: tự triển khai trợ giúp theo cơ chế batch

Nhiều lệnh CMD/Windows dùng `/?` để hiển thị trợ giúp; một file `.cmd` có thể tự triển khai `/?`, `--help` hoặc cú pháp khác.

Ví dụ tối giản trong file `.cmd`:

```bat
@echo off

if /I "%~1"=="/?" goto help
if /I "%~1"=="--help" goto help
if "%~1"=="" goto missing

echo item=%~1 status=ok
exit /b 0

:help
echo Usage: demo-report.cmd [/?] NAME
echo   NAME   Ten mot muc.
exit /b 0

:missing
echo error: missing NAME 1>&2
echo Usage: demo-report.cmd [/?] NAME 1>&2
exit /b 2
```

Đây chỉ là ví dụ **cú pháp branch và mã thoát**, không phải parser an toàn cho đầu vào tùy ý hoặc đầy đủ mọi trường hợp quote/ký tự đặc biệt. Nó xử lý một đối số, không có schema TSV và không tự bảo vệ dữ liệu chứa các metacharacter như `&`, `|`, `>`, `<`, `%`, `!`.

**Khác biệt quan trọng với Bash:**

- `%1`, `%~1` và `%*` thuộc cơ chế tham số batch, không phải `"$@"`.
- `1>&2` trong CMD chuyển thông báo sang stderr.
- `exit /b N` trả mã từ batch/ngữ cảnh gọi.
- Trong khối `(...)`, `%VAR%` có thể được **mở rộng lúc phân tích cả khối**; delayed expansion `!VAR!` có quy tắc khác và có thể làm biến dạng dữ liệu chứa `!`.
- CMD không tự sinh help cho mọi `.cmd`. Các tùy chọn như `/?` do lệnh hoặc script đích định nghĩa.

Nếu cần phân tích nhiều tham số không tin cậy và xuất JSON/CSV chuẩn trên Windows, một chương trình chuyên dụng hoặc PowerShell thường dễ kiểm thử hơn batch thuần.

## 18. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `--help` yêu cầu kết nối database | Kiểm tra help quá muộn | Nhận help trước logic nghiệp vụ |
| `--help` tạo file output rỗng | Mở file/redirect trước khi quyết định mode | Tránh side effects khi chỉ in help |
| Lỗi tham số xuất hiện trên stdout | Dùng chung kênh dữ liệu với chẩn đoán | In lỗi và Usage lên stderr, trả mã khác `0` |
| TSV chứa “Đang xử lý...” | Progress được in trên stdout | Đưa sang stderr hoặc tắt trong mode máy |
| Parser không hiểu `--format=tsv` | Chỉ cài một dạng truyền giá trị | Đồng bộ help với parser; test cả hai dạng |
| ITEM `-demo` bị coi là option | Không hỗ trợ/không dùng `--` | Thiết kế và công bố end-of-options |
| TSV bị lệch cột khi có tab | Không validate/escape nội dung | Cấm ký tự đó hoặc chọn format có escaping |
| JSON có chuỗi chứa dấu `"` bị lỗi | Tự nối string thành JSON | Dùng serializer chuẩn hoặc validation đầy đủ |
| Exit `0` dù thao tác chính thất bại | `printf`/cleanup ghi đè `$?` | Lưu trạng thái ngay rồi trả mã đã lưu |
| Không tìm thấy dữ liệu bị coi là lỗi I/O | Không tách no-match khỏi I/O failure | Định nghĩa chính sách cho tập rỗng |
| Đổi cột khiến consumer cũ lỗi | Format máy đọc thay đổi bất ngờ | Giữ schema hoặc version hóa |
| Help mô tả option không có trong code | Tài liệu viết riêng, không regression test | Kiểm tra tương thích help và parser |
| Secrets xuất hiện trong stderr | In nguyên token, argument hoặc biến môi trường | Giới hạn thông tin lỗi, che giá trị nhạy cảm |
| Output PowerShell sai encoding | Mặc định khác giữa PS 5.1/7+ | Chọn encoding và kiểm tra byte trên môi trường đích |
| Batch xử lý sai `!` hoặc `%` | Delayed expansion và quoting của CMD | Kiểm tra dữ liệu biên, tránh batch khi parser phức tạp |
| CI thấy help thành công nhưng runtime thất bại | Không test đường chạy nghiệp vụ | Test help, success, error và phụ thuộc riêng |

### 18.1. Checklist review sáu bước

1. **Đọc help như người mới:** có thể gọi đúng mà không cần xem source code không?
2. **So help với parser:** option, default, positional, dấu `--`, ràng buộc có khớp không?
3. **Tách stdout/stderr:** pipeline chỉ nhận dữ liệu đúng schema chứ?
4. **Bắt trạng thái ngay:** thành công, thiếu tham số, không có dữ liệu, lỗi I/O trả mã nào?
5. **Thử dữ liệu biên:** chuỗi rỗng, dấu cách, dấu `-`, Unicode, ký tự điều khiển, pipe đóng sớm.
6. **Kiểm tra side effects và môi trường:** `--help` không sửa dữ liệu; các đường dẫn/file/network có được phép không?

## 19. Bài tập thực hành có lời giải

### Bài 1 — CLI cần công bố gì?

Một script đã xử lý tham số nhưng không có hướng dẫn.

**Câu hỏi:** Để bên khác tích hợp an toàn, phải mô tả ít nhất các nhóm nào?

**Đáp án:** Cú pháp đầu vào (option, positional, stdin), stdout/schema, stderr/chẩn đoán, exit status, và side effects nếu có. Với format máy đọc, thêm encoding, newline, ranh giới trường và thứ tự.

### Bài 2 — Đọc hiểu Usage

```text
Usage: tool [-v] [--format text|tsv] [--] ITEM...
```

**Đáp án:** `-v` không bắt buộc; `--format` có thể nhận `text` hoặc `tsv`; `[--]` là dấu kết thúc option tùy chọn; `ITEM...` yêu cầu ít nhất một ITEM. Dấu `[` và `]` chỉ là ký hiệu tài liệu, không phải ký tự phải gõ.

### Bài 3 — Help thành công trả mã gì?

Người dùng gọi `tool --help`; trang hướng dẫn đã in đầy đủ.

**Đáp án:** Một hợp đồng CLI thông dụng in help ra **stdout** và trả `0`, không gọi nghiệp vụ chính. Nếu lỗi I/O khiến không in được help, không được mặc định báo thành công.

### Bài 4 — Vì sao progress làm hỏng dữ liệu?

```text
Starting...
api	ok
worker	ok
Done.
```

**Đáp án:** Nếu hợp đồng TSV đòi mỗi dòng có đúng hai trường, dòng `Starting...` và `Done.` không đúng schema. Chuyển progress sang stderr hoặc không in khi output dành cho máy.

### Bài 5 — Đầu vào sai ở ITEM cuối

```bash
bash demo-report.sh --format=tsv api worker 'có dấu cách'
```

**Câu hỏi:** Vì sao parser kiểm tra toàn bộ ITEM trước khi in?

**Đáp án:** Để không in các bản ghi `api`/`worker` rồi mới báo ITEM thứ ba không hợp lệ. Theo hợp đồng demo, lỗi tham số phải để stdout rỗng và trả `2`. Lỗi ghi stdout trong khi stream vẫn có thể để lại output một phần.

### Bài 6 — ITEM bắt đầu bằng dấu trừ

```bash
bash demo-report.sh --format=tsv -- -internal
```

**Đáp án:** Parser tiêu thụ `--` để kết thúc options; `-internal` trở thành ITEM và được in thành một bản ghi. Không có bản ghi cho chính dấu `--`.

### Bài 7 — Thiết kế lỗi tham số

`tool --format=xml api` không được hỗ trợ. Chọn ba tín hiệu phản hồi.

**Đáp án gợi ý:** Stdout rỗng; stderr có thông báo format không được hỗ trợ kèm Usage; exit `2` theo quy ước của công cụ minh họa. Lệnh `printf` ghi lỗi thành công không biến lỗi dùng sai thành exit `0`.

### Bài 8 — Vì sao không tự tạo JSON từ chuỗi tùy ý?

```bash
printf '{"name":"%s"}\n' "$name"
```

**Đáp án:** Dấu `"`/backslash/ký tự điều khiển trong `$name` cần escape đúng; nếu không, JSON có thể sai cú pháp hoặc đổi nghĩa dữ liệu. Dùng serializer đúng chuẩn hoặc validation nghiêm ngặt theo schema.

### Bài 9 — Kiểm tra ba đầu ra độc lập

**Yêu cầu:** Gọi script, giữ stdout, stderr và exit status mà không ghi đè tệp dự án.

**Đáp án gợi ý:**

```bash
(
  tmp="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$tmp"' EXIT

  bash ./demo-report.sh --format=tsv api \
    > "$tmp/out" 2> "$tmp/err"
  status=$?

  printf 'Exit status: %s\n' "$status"
  printf 'Số byte stdout: '
  wc -c < "$tmp/out"
  printf 'Số byte stderr: '
  wc -c < "$tmp/err"
)
```

Chỉ chạy khi `demo-report.sh` đã được xem và xác minh là đúng script mẫu. Biến `status` được gán ngay trước các lệnh log/đếm.

### Bài 10 — Đối tượng PowerShell khác bảng text ra sao?

**Câu hỏi:** Vì sao function xuất `[pscustomobject]` thường dễ tích hợp hơn in bảng căn cột?

**Đáp án:** PowerShell downstream có thể truy cập thuộc tính `.Item` và `.Status` mà không cần đo khoảng trắng trong bảng. Khi dữ liệu phải ra ngoài PowerShell, cần serialize thành định dạng được công bố.

### Bài 11 — Tập rỗng có phải thất bại?

Một công cụ lọc log nhận mẫu hợp lệ nhưng không có dòng khớp.

**Đáp án:** Tùy nghiệp vụ. Nếu kết quả rỗng là bình thường, có thể stdout rỗng và exit `0`. Nếu cần ít nhất một bản ghi, có thể dùng mã khác `0`. Phải phân biệt **không tìm thấy** với **không đọc được nguồn**.

### Bài 12 — Breaking change là gì?

Phiên bản mới thêm `Report completed!` vào cuối stdout của `--format=tsv`.

**Đáp án:** Đây là breaking change vì stdout được công bố **chỉ có các bản ghi TSV hai trường**. Thông báo mới không đúng schema. Dùng stderr theo hợp đồng hoặc chỉ đặt ở mode hiển thị dành cho người.

## 20. Ghi nhớ

- **CLI là một API:** help, tham số, stdin, stdout, stderr, mã thoát và side effects đều là các cam kết.
- **Trợ giúp phải tự đủ:** có Usage, option, default, positional, ví dụ, schema và mã thoát. `--help` nên không tạo tác dụng phụ và trả `0` khi in thành công.
- **Stdout dành cho dữ liệu; stderr dành cho lỗi/chẩn đoán.** Không trộn progress vào CSV, TSV, JSONL nếu hợp đồng không cho phép.
- **Schema máy đọc phải rõ:** số trường, delimiter, escaping, header, newline, encoding, thứ tự và cách biểu diễn dữ liệu rỗng. Không tự nối chuỗi tùy ý thay cho parser/serializer CSV hoặc JSON.
- **Exit status là một tín hiệu riêng.** Mã thoát không đồng nghĩa có/không có stderr; phải kiểm tra và lưu đúng lúc.
- **Help và parser phải khớp nhau:** option dài/ngắn, dấu `--`, giá trị, thứ tự positional và ràng buộc đều cần test.
- **PowerShell có help và pipeline đối tượng; CMD có batch parser riêng.** Khi chuyển nền tảng phải xét luồng, mã lỗi và encoding.
- **Kiểm thử hợp đồng như người tích hợp:** success, usage error, help, dữ liệu biên, pipe đóng sớm, phiên bản shell và CI runner trước khi phát hành.
