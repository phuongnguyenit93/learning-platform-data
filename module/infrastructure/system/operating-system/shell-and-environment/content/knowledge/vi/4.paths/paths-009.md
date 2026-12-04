# Tên bắt đầu bằng dấu gạch ngang

## 1. Vấn đề: một tên file có thể trông giống tùy chọn lệnh

Trong shell, tên file như `-report.txt`, `--config` hay `-n` là những **tên hợp lệ** trên nhiều hệ thống tệp. Nhưng khi truyền chúng cho chương trình dòng lệnh, ký tự `-` ở đầu thường được **bộ phân tích đối số của chương trình** hiểu là dấu mở đầu tùy chọn (*option* hoặc *flag*).

Ví dụ, một file trong thư mục hiện tại thực sự có tên `-notes.txt`. Lệnh sau có thể thất bại:

```bash
cat -notes.txt
```

Lý do không nhất thiết là file không tồn tại. Chương trình `cat` có thể đọc `-notes.txt` như một tập hợp tùy chọn thay vì tên file. Nếu cần mở đúng file ấy, ta có thể viết:

```bash
cat -- -notes.txt
cat ./-notes.txt
```

Ở ví dụ đầu, `--` báo cho `cat` dừng diễn giải tùy chọn (khi chương trình hỗ trợ quy ước này). Ở ví dụ thứ hai, `./-notes.txt` là **đường dẫn tương đối** bắt đầu bằng `.`, không bắt đầu bằng dấu `-`; tên thực của file vẫn là `-notes.txt`.

Đây là một bài thuộc chương **Đường dẫn** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Khi làm chủ shell, quoting, `PATH`, luồng vào/ra, pipeline và script, bạn cần phân biệt cách **shell** xử lý đối số với cách **chương trình đích** tự hiểu tên file. Kỹ năng này giúp tự động hóa an toàn và dễ chẩn đoán trên cả Bash lẫn PowerShell.

Sau bài học, bạn có thể:

- Giải thích vì sao tên bắt đầu bằng `-` dễ bị hiểu nhầm là option dù shell đã truyền đúng chuỗi.
- Dùng `--` và đường dẫn có tiền tố như `./` hoặc `.\` đúng ngữ cảnh.
- Phân biệt quoting, globbing, tham số của cmdlet PowerShell và option parser của chương trình native.
- Xử lý cả tên đặc biệt `-`, tên `--`, tên có khoảng trắng hoặc ký tự đại diện.
- Viết script và lời gọi tiến trình chịu được tên file do người dùng hoặc chương trình khác cung cấp.
- Xác định giới hạn của `--`, nhất là khi tiện ích không hỗ trợ quy ước đó.

## 2. Tách ba tầng: shell, đối số và chương trình đích

Khi bạn nhập:

```bash
cat "-notes.txt"
```

Bash thực hiện phân tích cú pháp và **bỏ dấu nháy** trong quá trình tạo đối số. Chương trình `cat` nhận một đối số là chuỗi `-notes.txt`; đối số này vẫn bắt đầu bằng dấu gạch ngang. Shell đã hoàn thành nhiệm vụ giữ nguyên một đối số, nhưng **không quyết định** chuỗi ấy là file hay tùy chọn của `cat`.

```mermaid
flowchart TD
    A["Người dùng nhập cat '-notes.txt'"] --> B["Bash phân tích cú pháp và bỏ nháy"]
    B --> C["Đối số gửi đến chương trình: -notes.txt"]
    C --> D{"Bộ phân tích đối số của cat"}
    D -->|"Thấy dấu - ở đầu"| E["Có thể xem là tùy chọn"]
    D -->|"Có -- trước đó"| F["Xem là toán hạng tên file"]
    G["cat ./-notes.txt"] --> H["Đối số bắt đầu bằng ./"]
    H --> I["Không có dấu - ở đầu đối số"]
    I --> F
```

Vì thế có **hai loại vấn đề khác nhau**:

1. **Shell tách sai từ hoặc mở rộng sai ký tự đặc biệt.** Quoting đúng, truyền đối số thành mảng hoặc dùng cơ chế escape của shell có thể xử lý.
2. **Chương trình diễn giải một đối số hợp lệ thành tùy chọn.** Cần dùng dấu phân cách tùy chọn của chính chương trình hoặc biểu diễn đường dẫn không bắt đầu bằng `-`.

Quoting giải quyết tầng thứ nhất; nó **không tự giải quyết** tầng thứ hai.

## 3. Quy tắc phổ biến: dấu `--` kết thúc phần tùy chọn

Nhiều công cụ Unix/POSIX và nhiều công cụ dòng lệnh khác nhận `--` như dấu chấm dứt phần tùy chọn. Những đối số đứng **sau `--`** được coi là toán hạng/dữ liệu, dù ký tự đầu tiên của chúng là `-`.

Ví dụ, giả sử `-notes.txt` tồn tại trong thư mục hiện tại:

```bash
ls -l -- -notes.txt
cat -- -notes.txt
wc -l -- -notes.txt
mv -- -notes.txt notes.txt
```

Cách đọc lệnh `ls -l -- -notes.txt`:

| Thành phần | Vai trò |
|---|---|
| `ls` | Tên lệnh |
| `-l` | Tùy chọn hợp lệ của `ls` |
| `--` | Kết thúc phần tùy chọn của `ls` |
| `-notes.txt` | Tên file được đưa vào như một toán hạng |

Dấu `--` **không phải một thao tác “sửa tên file” của hệ điều hành**, cũng không phải lá chắn do Bash tự áp vào mọi chương trình. Nó là **quy ước phân tích đối số mà từng công cụ phải hỗ trợ**. Có chương trình không hỗ trợ, có chương trình xử lý khác hoặc có lệnh con sở hữu cú pháp option riêng.

### Đặt `--` ở đâu?

Đặt sau những tùy chọn có chủ ý, **trước giá trị đường dẫn hoặc chuỗi dữ liệu** có thể bắt đầu bằng dấu `-`:

```bash
grep -n -F -- '-TODO' ./-notes.txt
```

Trong ví dụ này, `-n` và `-F` là các tùy chọn chủ động; `--` bảo vệ chuỗi mẫu `-TODO` khỏi việc bị đọc thành tùy chọn. Đường dẫn `./-notes.txt` tự nó cũng không bắt đầu bằng `-`.

Một số công cụ hỗ trợ tùy chọn chuyên biệt để chỉ định **giá trị có dấu gạch ngang** ngay sau tùy chọn ấy. Ví dụ, `grep` hỗ trợ `-e` để nhận một pattern kể cả khi bắt đầu bằng `-`:

```bash
grep -F -e '-TODO' -- ./-notes.txt
```

`-e` giải quyết vị trí *pattern*, còn `--` hoặc tiền tố `./` giải quyết vị trí *tên file*. Khi ứng dụng có nhiều loại đối số, cần xem từng vị trí được phân tích theo quy tắc nào.

### Không mặc định mọi tiện ích đều hỗ trợ `--`

`--` là quy ước rất phổ biến nhưng **không phải cú pháp được mọi executable chấp nhận**. Một số tiện ích nhỏ, chương trình tự viết, chương trình Windows hoặc lệnh con có thể coi `--` là dữ liệu hay báo lỗi. Khi không chắc chắn, đọc trợ giúp/tài liệu của đúng chương trình, ví dụ `tool --help` nếu có.

Lệnh trong `cmd.exe` cũng không mặc nhiên hiểu `--` theo quy ước POSIX. PowerShell có cú pháp tham số và quy tắc riêng; đừng đem `--` áp cho mọi cmdlet như một giải pháp thống nhất.

## 4. Cách thứ hai: chuyển tên thành đường dẫn không bắt đầu bằng dấu `-`

Cách khác là làm cho **chuỗi đường dẫn đưa vào chương trình** bắt đầu bằng ký tự khác `-`.

Trên hệ kiểu Unix:

```bash
cat ./-notes.txt
ls -l ./-notes.txt
mv ./-notes.txt ./notes.txt
```

Các biểu diễn sau có thể trỏ tới cùng một file khi thư mục làm việc phù hợp:

| Đối số | Ý nghĩa | Ký tự đầu của đối số |
|---|---|---|
| `-notes.txt` | Tên file tương đối trong thư mục hiện tại | `-` |
| `./-notes.txt` | Cùng file, chỉ rõ thư mục hiện tại | `.` |
| `../archive/-notes.txt` | File trong thư mục con `archive` của thư mục cha | `.` |
| `/home/user/work/-notes.txt` | Đường dẫn tuyệt đối ví dụ trên Unix | `/` |

**Lưu ý:** `./-notes.txt` chỉ chỉ tới file trong **thư mục làm việc hiện tại**. Nếu script chạy trong thư mục khác, nó sẽ truy cập vị trí khác. Để chắc chắn, lấy đường dẫn từ một thư mục gốc đã xác định và không phụ thuộc vị trí gọi script.

Trong PowerShell trên Windows, biểu diễn tương đương là:

```powershell
Get-Content -LiteralPath '.\-notes.txt'
```

Trên Linux/macOS khi dùng PowerShell, đường dẫn tương đối thường viết `./-notes.txt`. Với cmdlet PowerShell có tham số `-LiteralPath`, nên dùng tham số đó khi cần xử lý tên file chính xác; chi tiết sẽ được giải thích ở phần sau.

### Vì sao cách thêm `./` hữu ích khi công cụ không hỗ trợ `--`?

Chương trình chỉ thấy chuỗi đối số bắt đầu bằng `.`, nên kiểu option parser thông thường không nhận đây là một option bắt đầu bằng `-`. Cách này hữu ích khi chương trình không có quy ước kết thúc option. Nó vẫn phụ thuộc vào cách chương trình hiểu đường dẫn: một công cụ có cú pháp riêng có thể đưa ra những quy tắc bổ sung.

Với đường dẫn tuyệt đối được tạo từ một thư mục gốc đáng tin cậy, chuỗi đường dẫn cũng thường không bắt đầu bằng `-`. Điều này hay dùng khi gọi executable bằng API mà không qua shell.

## 5. Thực hành Bash: tạo, đọc và đổi tên một file bắt đầu bằng dấu `-`

Bạn có thể thực hành an toàn trong **một thư mục tạm riêng**. Đoạn sau dùng `mktemp` và không xóa dữ liệu của các thư mục làm việc khác.

```bash
# Tạo thư mục tạm có tên ngẫu nhiên.
practice_dir="$(mktemp -d)" || exit 1
printf 'Thư mục thực hành: %s\n' "$practice_dir"

(
  cd "$practice_dir" || exit 1

  # Tạo tên file bắt đầu bằng dấu -.
  printf 'Dong dau\nDong hai\n' > ./-notes.txt

  # Cùng một file, hai cách đọc an toàn.
  ls -l -- -notes.txt
  cat -- -notes.txt
  cat ./-notes.txt

  # Thay đổi tên với dấu phân cách tùy chọn.
  mv -- -notes.txt notes.txt
  cat ./notes.txt
)

# Nếu muốn dọn đúng dữ liệu thực hành, thực hiện có chủ đích:
# rm -- "$practice_dir/notes.txt"
# rmdir -- "$practice_dir"
```

Đường dẫn đích khi redirect `> ./-notes.txt` do **Bash** mở như một file; đó không phải đối số tùy chọn của `printf`. Dùng `./` ở đây làm ý định dễ đọc. Hai dòng `cat` thể hiện hai cách khác nhau bảo đảm tên file không bị diễn giải như option.

Các lệnh dọn dẹp được để ở dạng chú thích để người học chủ động kiểm tra thư mục tạm trước. Nếu một bước thất bại giữa chừng, không nên vội chạy một lệnh xóa đệ quy đối với đường dẫn chưa kiểm tra.

### Vì sao viết `"$filename"` vẫn chưa đủ?

```bash
filename='-notes.txt'
cat "$filename"        # có thể bị nhận nhầm thành tùy chọn
cat -- "$filename"     # an toàn khi cat hỗ trợ --
cat "./$filename"      # đối số bắt đầu bằng ./, vẫn giữ dấu cách
```

Dấu nháy bảo đảm **một đối số duy nhất**, kể cả khi có khoảng trắng, nhưng không thay đổi ký tự đầu `-`. Ghép `./` ở *ngoài* biến chỉ phù hợp khi biến là **tên file tương đối thuộc thư mục hiện tại**; không ghép bừa `./` vào đường dẫn tuyệt đối hoặc URL.

## 6. Những trường hợp khó hơn: tên `-`, `--` và tên giống option thật

Một tên file có thể là chính dấu gạch ngang `-`, hai dấu gạch ngang `--` hoặc một chuỗi giống hệt tùy chọn như `-n`.

| Tên file thực | Rủi ro khi truyền nguyên văn | Biểu diễn đường dẫn dễ xử lý |
|---|---|---|
| `-` | Nhiều chương trình dùng `-` như ký hiệu **stdin/stdout** chứ không phải file | `./-` |
| `--` | Nhiều parser xem `--` như dấu kết thúc option | `./--` |
| `-n` | Có thể bị hiểu là option ngắn `-n` | `./-n` |
| `--help` | Có thể khiến chương trình hiển thị trợ giúp | `./--help` |
| `-report 2026.txt` | Vừa giống option vừa có khoảng trắng | `'./-report 2026.txt'` (Bash), `'.\-report 2026.txt'` (PowerShell Windows) |

Ví dụ đặc biệt với file có tên đúng một ký tự `-`:

```bash
printf 'Noi dung\n' > ./-
# cat -           # nhiều bản cat sẽ đọc stdin; không chạy để mở file tên -
cat -- ./-        # đọc file tên - trong thư mục hiện tại
```

Ngay cả khi viết `cat -- -`, một số chương trình vẫn coi toán hạng `-` là **ký hiệu dữ liệu chuẩn**, vì `--` chỉ dừng phần option; nó **không vô hiệu hóa quy ước đặc biệt của toán hạng `-`**. Tiền tố đường dẫn `./-` khắc phục nhầm lẫn này trong các công cụ xử lý đường dẫn thông thường.

Đối với tên file `--`, nếu dùng `cat -- --` ở chương trình hỗ trợ `--`, đối số thứ hai `--` có thể là tên file sau dấu phân cách. Tuy vậy, `cat ./--` thường trực quan hơn và tránh dựa vào cách parser xử lý nhiều token `--`.

## 7. Khi glob sinh ra tên bắt đầu bằng `-`

Ký tự đại diện (*glob*) có thể khiến những tên file bắt đầu `-` xuất hiện **sau khi shell mở rộng**. Ví dụ, trong thư mục có file `-a.txt`:

```bash
ls *.txt
```

Sau mở rộng glob, chương trình có thể nhận danh sách tên như `-a.txt` và `report.txt`. Quoting toàn bộ mẫu `"*.txt"` lại khiến Bash **không mở rộng glob**; đây không phải cách xử lý mong muốn nếu mục tiêu là chọn nhiều file.

Hai cách rõ ràng hơn trong Bash:

```bash
ls -l -- *.txt
ls -l ./*.txt
```

- `ls -l -- *.txt` bảo vệ các tên được glob mở rộng khỏi option parser của `ls`, nếu `ls` hỗ trợ `--`.
- `ls -l ./*.txt` làm từng kết quả glob bắt đầu bằng `./`, không bắt đầu bằng `-`.

Khi không có file nào khớp, Bash mặc định thường giữ nguyên mẫu `*.txt`; bật `nullglob` hoặc `failglob` lại cho hành vi khác. Vì vậy, script xử lý nhiều file nên xét cả **trường hợp không có kết quả**.

Một vòng lặp Bash có thể liệt kê các tên bắt đầu bằng dấu `-`:

```bash
for path in ./-*; do
  # Bỏ qua mẫu chưa khớp; -L vẫn tính symbolic link bị hỏng.
  if [[ ! -e "$path" && ! -L "$path" ]]; then
    continue
  fi

  printf 'Đường dẫn: <%s>\n' "$path"
done
```

Ở đây `./-*` được mở rộng thành các đường dẫn bắt đầu `./`; `"$path"` bảo toàn khoảng trắng và ký tự đặc biệt. Không cần dùng `ls` rồi tách kết quả theo dòng, vì tên file hợp lệ có thể chứa cả ký tự xuống dòng.

## 8. Dấu `-` trong pattern không nhất thiết là tên file

Một lỗi gần giống xuất hiện khi **chuỗi tìm kiếm** bắt đầu bằng dấu gạch ngang.

Giả sử bạn muốn tìm nguyên văn `-TODO` trong file `-notes.txt`:

```bash
grep -F -e '-TODO' -- ./-notes.txt
```

Ba chi tiết thực hiện ba nhiệm vụ:

- `-F`: coi pattern là chuỗi cố định thay vì biểu thức chính quy.
- `-e '-TODO'`: chỉ rõ `-TODO` là **pattern**, không phải một option của `grep`.
- `-- ./-notes.txt`: dừng phần option, rồi truyền đường dẫn file.

Với `grep`, có thể dùng:

```bash
grep -F -- '-TODO' ./-notes.txt
```

Vì `grep` nhận pattern làm toán hạng đầu tiên sau `--`. Tuy nhiên, **cú pháp nhận pattern/đường dẫn thuộc về từng tiện ích**; đừng giả định một công cụ khác có đúng thứ tự tham số của `grep`.

Các lệnh xử lý danh sách đối tượng, hệ thống quản lý mã nguồn, công cụ nén hay giải nén thường có cú pháp riêng cho lệnh con và tùy chọn. Chẳng hạn, với `git` trong repository hợp lệ, có thể chỉ rõ ranh giới đường dẫn:

```bash
git add -- ./-notes.txt
```

Trong ví dụ này, `git add` hỗ trợ `--` để kết thúc phần tùy chọn. Không tự giả định mọi lệnh con của mọi chương trình có cùng cú pháp này.

## 9. Bash: biến, script và đường dẫn có dấu `-`

Khi tên file được lưu trong biến, cách dùng phải giữ được **ranh giới đối số** và **ranh giới tùy chọn**.

```bash
filename='-report 2026.txt'

printf 'Noi dung bao cao\n' > "./$filename"

# Cả hai cách đều truyền chính xác một đường dẫn:
cat -- "$filename"
cat "./$filename"

# Đọc file bằng chương trình ở đường dẫn tuyệt đối (nếu có).
# Ví dụ tên công cụ chỉ nhằm minh họa:
# /usr/bin/cat -- "$filename"
```

Nếu shell script nhận tên file từ tham số vị trí:

```bash
# Trong script, file được truyền qua đối số thứ nhất:
input_file=$1

# Với công cụ chấp nhận --:
wc -c -- "$input_file"
```

Nếu tên file có thể là `-` và công cụ coi `-` là stdin, `--` chưa chắc đủ. Trong chương trình thực tế, có thể **chuẩn hóa đường dẫn thành đường dẫn tuyệt đối** từ một thư mục gốc xác định, hoặc chuyển tên tương đối đơn giản thành `./<tên>` sau khi xác minh rằng đầu vào là tên file chứ không phải đường dẫn tùy ý. Tuyệt đối không ghép đường dẫn bằng cách loại bỏ tùy tiện các ký tự `-`; làm vậy sẽ thay đổi tên thực của file.

Một cách khác là mở file bằng tính năng redirect của shell, nếu tiện ích hỗ trợ đọc từ stdin:

```bash
wc -c < ./-report.txt
```

Khi đó **Bash** mở file `./-report.txt` và chuyển nội dung thành stdin cho `wc`; tên file không trở thành một đối số bắt đầu bằng dấu `-` của `wc`. Đây là cách hữu ích với những công cụ có thể đọc dữ liệu từ stdin, nhưng không áp dụng được cho chương trình nhất thiết cần một **đường dẫn file** để thao tác.

## 10. PowerShell: ưu tiên `-LiteralPath` khi cần đúng tên file

PowerShell khác Bash về cách phân tích cú pháp và truyền đối số. Với cmdlet thao tác file, hai tham số thường gặp là:

| Tham số PowerShell | Ý nghĩa | Gợi ý |
|---|---|---|
| `-Path` | Có thể hỗ trợ wildcard theo quy tắc của cmdlet | Phù hợp khi muốn chọn nhiều file theo mẫu |
| `-LiteralPath` | Dùng đường dẫn **nguyên văn**, không mở rộng ký tự đại diện | Phù hợp khi tên file chứa ký tự đặc biệt như `[`, `]`, `*` hoặc `?` |

Với file tên `-notes.txt` trong thư mục hiện tại:

```powershell
Set-Content -LiteralPath '.\-notes.txt' -Value 'Dòng ghi chú'
Get-Content -LiteralPath '.\-notes.txt'
Get-Item -LiteralPath '.\-notes.txt'
Rename-Item -LiteralPath '.\-notes.txt' -NewName 'notes.txt'
```

Ở đây, `-LiteralPath` là **tên tham số** của cmdlet, còn `'.\-notes.txt'` là **giá trị**. Việc dùng tham số có tên làm rõ đâu là đường dẫn, tránh nhầm giữa chuỗi dữ liệu với tùy chọn của câu lệnh. `-LiteralPath` chủ yếu liên quan cách **PowerShell provider/cmdlet** xử lý wildcard; nó không phải lựa chọn tương đương hoàn toàn với `--` của một executable POSIX.

Có thể sử dụng `-LiteralPath` với những cmdlet hỗ trợ nó như `Test-Path` và `Remove-Item`:

```powershell
Test-Path -LiteralPath '.\-notes.txt'
# Chỉ xóa khi đã xác minh đúng file cần xóa:
# Remove-Item -LiteralPath '.\-notes.txt'
```

**Không phải mọi cmdlet đều có `-LiteralPath`.** Hãy kiểm tra cú pháp của chính cmdlet:

```powershell
Get-Command Get-Content -Syntax
Get-Help Get-Content -Parameter LiteralPath
```

### PowerShell còn có chương trình native

Khi PowerShell gọi `git`, `python`, `ffmpeg` hoặc một executable khác, **chương trình đích** vẫn áp dụng quy tắc option parser riêng của nó. Với công cụ hỗ trợ `--`:

```powershell
git add -- '.\-notes.txt'
```

Giả sử bạn đang trong repository và file thực sự tồn tại, cách này chỉ rõ một đường dẫn không bắt đầu bằng `-`. Trên Linux/macOS dùng PowerShell 7+, tên đường dẫn có thể dùng `./-notes.txt`.

Tránh coi token `--%` (stop-parsing token của PowerShell dành cho một số tình huống gọi native trên Windows) là lời giải chung cho file bắt đầu bằng dấu `-`. Nó có giới hạn nền tảng, cách nội suy và không thay thế được việc hiểu option parser của chương trình. Với thao tác file bằng cmdlet, `-LiteralPath` và đường dẫn được xác định rõ thường dễ kiểm soát hơn.

## 11. Thực hành PowerShell trong thư mục tạm

Ví dụ này hoạt động theo cơ chế PowerShell, tạo **thư mục mới có tên ngẫu nhiên** trong vùng tạm để không đụng vào file đang làm việc. Các lệnh cuối xóa đúng file và thư mục thực hành vừa tạo; nếu không muốn dọn, bạn có thể bỏ hai dòng đó.

```powershell
$practiceDir = Join-Path ([System.IO.Path]::GetTempPath()) (
    'dash-paths-' + [guid]::NewGuid().ToString('N')
)
New-Item -ItemType Directory -Path $practiceDir | Out-Null

$source = Join-Path $practiceDir '-notes 2026.txt'
$dest = Join-Path $practiceDir 'notes-renamed.txt'

Set-Content -LiteralPath $source -Value 'Đây là file tên bắt đầu bằng dấu gạch ngang'
Get-Content -LiteralPath $source
Test-Path -LiteralPath $source
Rename-Item -LiteralPath $source -NewName 'notes-renamed.txt'
Get-Content -LiteralPath $dest

# Chỉ dọn file và thư mục vừa tạo:
Remove-Item -LiteralPath $dest
Remove-Item -LiteralPath $practiceDir
```

Trong ví dụ này, `$source` là đường dẫn đầy đủ bắt đầu từ thư mục tạm, nên không gây nhập nhằng với tên option. `-LiteralPath` yêu cầu cmdlet giữ nguyên tên file, kể cả khi nó chứa dấu cách hoặc các ký tự được xem là wildcard trong PowerShell.

Nếu bước tạo hoặc đổi tên thất bại, không nên chạy lệnh dọn dẹp trên một đường dẫn chưa xác minh. Trong script sản xuất, nên thêm xử lý lỗi và khối `try/finally` phù hợp để dọn file tạm an toàn.

## 12. Gọi chương trình từ Python: không có shell vẫn có nguy cơ chèn tùy chọn

Trong Python, `subprocess.run([...], shell=False)` truyền các đối số cho tiến trình mà không nhờ shell phân tích chuỗi. Điều này giảm nguy cơ **shell injection**, nhưng chương trình đích **vẫn có thể hiểu một đối số bắt đầu bằng `-` như tùy chọn**. Đây là vấn đề *argument injection* hoặc *option injection*.

Ví dụ không nên làm khi tên file đến từ bên ngoài:

```python
import subprocess

filename = "-notes.txt"  # giả sử giá trị từ đầu vào
subprocess.run(["cat", filename], check=True)  # có thể bị hiểu như option
```

Khi chạy trên Unix với công cụ `cat` hỗ trợ `--`:

```python
import subprocess

filename = "-notes.txt"
subprocess.run(["cat", "--", filename], check=True)
```

Hoặc đưa một đường dẫn **tuyệt đối đã xác định**:

```python
from pathlib import Path
import subprocess

filename = "-notes.txt"
path = Path.cwd() / filename
subprocess.run(["cat", str(path)], check=True)
```

Đường dẫn tuyệt đối trên Unix bắt đầu bằng `/` nên thông thường không bị nhận thành tùy chọn của chương trình kiểu POSIX. Nếu xử lý dữ liệu người dùng, còn cần xác minh **vị trí file được phép truy cập**, tránh traversal và đường dẫn ngoài phạm vi mong muốn.

Một chi tiết ít được để ý: một số thư viện đường dẫn có thể **chuẩn hóa mất tiền tố `./`**. Ví dụ, `str(Path("./-notes.txt"))` có thể trở thành `-notes.txt` vì `pathlib` loại bỏ thành phần `.` dư thừa khi xây đối tượng đường dẫn. Vì vậy, nếu đang dựa vào tiền tố `./` để tránh option parser, hãy kiểm tra **chuỗi đối số cuối cùng** được gửi cho chương trình. Dùng `--` của chương trình hoặc đường dẫn tuyệt đối được kiểm tra thường rõ ràng hơn.

Nếu ứng dụng có thể đọc file mà không gọi executable, dùng API file của ngôn ngữ là lựa chọn đơn giản:

```python
from pathlib import Path

path = Path.cwd() / "-notes.txt"
print(path.read_text(encoding="utf-8"))
```

Đoạn Python này đọc file trực tiếp, không có shell hoặc option parser của chương trình ngoài. Kỹ thuật nào phù hợp phụ thuộc mục tiêu: xử lý file bằng thư viện, chạy executable hay thực thi một workflow qua shell.

## 13. Dấu `--` không giải quyết mọi loại nhầm lẫn đường dẫn

Một số giới hạn phải phân biệt rõ:

1. **Công cụ không hỗ trợ `--`.** Khi đó tham số `--` có thể gây lỗi hoặc được hiểu như tên file. Ưu tiên đường dẫn không bắt đầu `-` và kiểm tra tài liệu của tiện ích.
2. **Đối số `-` có ý nghĩa riêng như stdin/stdout.** Một công cụ có thể vẫn hiểu `-` là stdin sau `--`. Dùng `./-` để chỉ file tên `-` nếu tiện ích cho phép.
3. **Giá trị bắt đầu `-` không phải file.** Có thể đó là pattern, nhãn hoặc tham số của tùy chọn khác; phải dùng cú pháp riêng để chỉ rõ loại dữ liệu, ví dụ `grep -e`.
4. **Tên có ký tự đặc biệt với shell.** Ngay cả khi có `--`, vẫn cần quoting/escape đúng hoặc truyền đối số theo mảng để giữ khoảng trắng, wildcard và ký tự xuống dòng.
5. **Đường dẫn không tồn tại hoặc quyền không đủ.** `--` không tạo file, không sửa thư mục làm việc, không thay quyền truy cập.
6. **Ứng dụng có cú pháp option riêng.** Dấu `--` của một lệnh con có thể không áp dụng cho phần lệnh con khác; có công cụ nhận tên file qua tham số có tên, file cấu hình hoặc stdin.
7. **Đường dẫn đã được phần mềm chuẩn hóa.** Tiền tố `./` có thể bị loại bỏ trước khi tới executable; cần kiểm tra chuỗi cuối.
8. **Shell và công cụ có các lớp phân tích khác nhau.** Một đoạn lệnh gửi qua `bash -c` hoặc `cmd.exe /c` còn phải qua quoting của shell trước khi đến parser của chương trình đích.

Đặc biệt, đừng giải quyết bằng cách **xóa dấu `-` ở đầu tên file**. Tên mới là một đường dẫn khác. Thay đổi cách **biểu diễn hoặc truyền đối số** mới giữ nguyên ý nghĩa.

## 14. Bảng quyết định nhanh và cách chẩn đoán

| Tình huống | Cách tiếp cận | Vì sao |
|---|---|---|
| Lệnh Unix xử lý tên `-report.txt` và hỗ trợ `--` | `tool -- -report.txt` | Tách option khỏi toán hạng |
| Lệnh Unix không hỗ trợ `--` nhưng nhận đường dẫn | `tool ./-report.txt` | Đối số không bắt đầu `-` |
| Chương trình nhận nhiều file từ glob | `tool -- ./*` hoặc glob có tiền tố `./` | Không để tên file được mở rộng thành option |
| Tên file đúng một ký tự `-` | `tool ./-` nếu công cụ đọc path | Tránh ký hiệu stdin/stdout |
| Pattern tìm kiếm bắt đầu `-` | Dùng cơ chế pattern như `grep -e` | Làm rõ đây là nội dung tìm kiếm |
| Cmdlet PowerShell đọc file chính xác | `Get-Content -LiteralPath '.\-report.txt'` | Không mở rộng wildcard của provider |
| PowerShell gọi native tool | Theo parser của tool: `--` nếu hỗ trợ, hoặc dùng path đầy đủ | Parser của native tool vẫn quyết định |
| Python gọi executable với file bên ngoài | Danh sách đối số + `--` hoặc đường dẫn đầy đủ | Tránh cả shell parser và nhầm option |
| Script chạy ở nhiều thư mục | Tính đường dẫn từ một thư mục gốc ổn định | Tránh phụ thuộc current working directory |
| Tự động hóa thao tác xóa/đổi tên | Hiển thị/kiểm tra chính xác đường dẫn và dùng cách kết thúc option | Tránh xử lý nhầm đối tượng |

Khi gặp lỗi, chẩn đoán theo thứ tự:

- **Tên file có tồn tại tại working directory đang dùng không?** Với Bash dùng `pwd`, PowerShell dùng `Get-Location`.
- **Shell truyền một đối số hay nhiều đối số?** Xem dấu nháy, glob và phép mở rộng biến.
- **Đối số cuối cùng có bắt đầu bằng dấu `-` không?** Một tên file sau khi chuẩn hóa có thể thay đổi cách biểu diễn.
- **Chương trình có hỗ trợ `--` không?** Nếu không, thử biểu diễn path như `./-name` hoặc đường dẫn tuyệt đối.
- **Đối số `-` có được chương trình dành riêng cho stdin không?** Nếu có, dùng `./-` cho file có tên đó.
- **Đây là tên file hay loại dữ liệu khác như pattern?** Áp dụng cú pháp cho đúng vị trí đối số.
- **Có nhiều tầng shell hay không?** Nếu gọi `bash -c`, PowerShell con hoặc `cmd.exe /c`, xác định parser nào đang xử lý dấu nháy và các ký tự đặc biệt.

## 15. Lưu ý khi viết script an toàn, có thể kiểm tra

Đối với script nhận đường dẫn do người khác cung cấp, cách làm ổn định là **phân biệt dữ liệu với tùy chọn ngay từ thiết kế**. Hãy cố gắng:

- Giữ đường dẫn thành **một đối số** bằng quoting phù hợp trong Bash hoặc bằng danh sách đối số/API trong ngôn ngữ lập trình.
- Dùng `--` **khi chính công cụ hỗ trợ**, hoặc dùng biểu diễn đường dẫn không mở đầu bằng `-`.
- Với PowerShell, ưu tiên `-LiteralPath` khi cmdlet hỗ trợ và cần tên file nguyên văn.
- Xác định rõ thư mục gốc; tránh tin rằng mọi lần chạy script đều có working directory giống nhau.
- Trước thao tác phá hủy dữ liệu (`rm`, `Remove-Item`, di chuyển hàng loạt), kiểm tra đường dẫn cuối cùng và tập file sẽ tác động. Thực hành trên bản sao hoặc thư mục tạm.
- Không tạo chuỗi shell từ dữ liệu người dùng rồi gọi `eval` hoặc `Invoke-Expression` chỉ để giải quyết tên có dấu `-`. Việc ghép chuỗi như vậy tạo thêm lớp phân tích và nguy cơ chèn lệnh.
- Xử lý lỗi: công cụ có thể trả mã thoát khác 0 dù tên file vẫn tồn tại; phân biệt “không tìm thấy file”, “tham số không hợp lệ” và “không có quyền”.

Quy tắc xử lý tên bắt đầu bằng dấu gạch ngang là một phần của khả năng làm chủ shell và môi trường thực thi: bạn hiểu ai phân tích tên lệnh, ai mở rộng biến, ai nhận option và ai thực sự truy cập file.

## 16. Câu hỏi tự kiểm tra

1. Vì sao lệnh `cat "-notes.txt"` có thể thất bại dù Bash đã giữ tên file thành một đối số?
2. `--` do Bash tự áp dụng hay do chương trình đích hiểu? Hệ quả khi chương trình không hỗ trợ là gì?
3. `cat -- -notes.txt` và `cat ./-notes.txt` khác nhau ở bước nào, trong trường hợp file tên `-notes.txt`?
4. Nếu tên file thực là dấu `-`, tại sao `cat -- -` vẫn có thể đọc stdin? Cần biểu diễn đường dẫn nào?
5. Trong Bash, tại sao `ls ./*.txt` có thể an toàn hơn `ls *.txt` khi có file `-n.txt`?
6. Vì sao `"$filename"` vẫn không đảm bảo rằng một đối số bắt đầu `-` được hiểu là đường dẫn?
7. Với PowerShell, `-LiteralPath` giải quyết vấn đề gì? Có nên coi đây là cú pháp kết thúc option của mọi executable native không?
8. Khi dùng `subprocess.run(["cat", filename], shell=False)`, còn khả năng option injection hay không?
9. Nếu thư viện biến `./-notes.txt` thành `-notes.txt` trước khi gọi chương trình, điều gì cần thay đổi?
10. Khi tên file là `-TODO` và chuỗi mẫu tìm kiếm cũng là `-TODO`, bạn sẽ tổ chức đối số của `grep` như thế nào?

**Gợi ý đáp án:** (1) parser của `cat` vẫn có thể coi chuỗi bắt đầu bằng `-` là option; (2) chương trình hiểu, nên không được mặc định hỗ trợ; (3) `--` thay đổi cách parse option, còn `./` thay đổi biểu diễn đường dẫn; (4) `-` có thể là sentinel stdin, dùng `./-`; (5) glob có tiền tố `./` tạo đường dẫn không bắt đầu bằng `-`; (6) dấu nháy chỉ giữ ranh giới đối số; (7) cmdlet xử lý đường dẫn nguyên văn, không thay thế parser của mọi native tool; (8) có; (9) dùng `--` nếu công cụ hỗ trợ hoặc truyền đường dẫn tuyệt đối; (10) có thể dùng `grep -F -e '-TODO' -- ./-TODO`.

**Ghi nhớ:** file `-report.txt` không phải file “sai tên”. Lỗi xuất hiện khi cách **truyền đối số** khiến tên file bị hiểu như **tùy chọn**. Dấu `--` bảo vệ ranh giới option khi được hỗ trợ; `./`, `.\` hoặc đường dẫn tuyệt đối giúp tên không mở đầu bằng dấu `-`; quoting giữ tên thành một đối số. Kết hợp đúng ba kỹ thuật ấy giúp Bash, PowerShell và ứng dụng tự động hóa xử lý tên file nhất quán.
