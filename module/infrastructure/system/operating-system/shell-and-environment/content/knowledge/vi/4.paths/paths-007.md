# Đường dẫn có khoảng trắng hoặc ký tự đặc biệt

Một đường dẫn có thể hoàn toàn hợp lệ nhưng lệnh vẫn báo **không tìm thấy tệp**, **sai đối số** hoặc **lỗi cú pháp**. Nguyên nhân thường là shell diễn giải khoảng trắng, dấu nháy và ký tự như `*`, `?`, `[`, `]`, `$`, `&`, `|` trước khi chương trình nhận đường dẫn.

Trong chương **Đường dẫn** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, việc xử lý đường dẫn đúng là nền tảng cho quoting, biến môi trường, luồng vào ra, pipeline, mã thoát và script. Đặc biệt, Bash và PowerShell có quy tắc diễn giải khác nhau: cùng một chuỗi có thể hoạt động ở shell này và thất bại ở shell khác.

Sau bài học, bạn sẽ biết cách:

- Giữ nguyên đường dẫn chứa khoảng trắng hoặc ký tự đặc biệt thành **một đối số**.
- Chọn nháy đơn, nháy kép và cách escape phù hợp trong Bash, PowerShell.
- Phân biệt ký tự đại diện với tên tệp nguyên văn, nhất là tham số `-Path` và `-LiteralPath`.
- Tránh nhầm tên tệp bắt đầu bằng dấu trừ với tùy chọn chương trình.
- Kiểm tra đường dẫn, thư mục làm việc và kết quả trước khi xử lý hàng loạt.

## 1. Vì sao tên tệp đúng nhưng lệnh vẫn sai?

Giả sử thư mục hiện tại có tệp `bao cao.txt`. Trong Bash:

```bash
# Sai với tên tệp có khoảng trắng
cat bao cao.txt

# Đúng: một đối số duy nhất
cat "bao cao.txt"
```

Lệnh đầu khiến Bash truyền hai đối số `bao` và `cao.txt` cho `cat`. Lệnh thứ hai truyền nguyên vẹn `bao cao.txt`. Dấu nháy hướng dẫn shell về ranh giới đối số; thông thường dấu nháy **không nằm trong giá trị cuối cùng** mà chương trình nhận.

Quá trình có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Dòng lệnh được gõ] --> B[Shell phân tích cú pháp và quoting]
    B --> C[Mở rộng biến và ký tự đại diện]
    C --> D[Phân giải chương trình và truyền đối số]
    D --> E[Chương trình mở tệp hoặc thư mục]
```

Sơ đồ đã đơn giản hóa một số bước. Một lệnh nội bộ có thể được shell thực hiện trực tiếp, trong khi pipeline có thể gồm nhiều chương trình. Điểm chính: **văn bản người dùng nhập có thể khác các đối số sau khi shell xử lý**.

## 2. Ký tự đặc biệt và các rủi ro thường gặp

| Ký tự hoặc dạng tên | Rủi ro thường gặp | Cách tiếp cận |
| --- | --- | --- |
| Khoảng trắng, tab | Bash có thể tách một đường dẫn thành nhiều từ | Quote toàn bộ đường dẫn hoặc biến |
| `*`, `?`, `[abc]` | Bash mở rộng glob; cmdlet PowerShell có thể xử lý wildcard | Quote trong Bash; dùng `-LiteralPath` cho tên chính xác trong PowerShell |
| `$`, `$(...)` | Bash có thể mở rộng biến hoặc thực hiện command substitution | Dùng nháy đơn nếu là tên cố định, hoặc truyền qua biến được quote |
| `;`, `&`, `|`, `<`, `>` | Có thể được hiểu là toán tử lệnh, pipeline hoặc chuyển hướng | Giữ trong chuỗi được quote |
| Dấu nháy, `\`, backtick | Cú pháp escaping khác nhau giữa shell | Chọn quy tắc đúng môi trường |
| Tên bắt đầu bằng `-` | Chương trình có thể tưởng là tùy chọn | Dùng tiền tố `./` hoặc dấu `--` nếu công cụ hỗ trợ |
| Ký tự tiếng Việt/Unicode | Có thể khác encoding hoặc cách chuẩn hóa | Quan sát tên thực tế, không suy đoán qua hình thức |

Các ký tự này không phải lúc nào cũng bị cấm trong tên tệp. Một ký tự có thể hợp lệ trên Linux nhưng không hợp lệ trên Windows; và một tên tệp hợp lệ vẫn có thể cần quoting trong shell.

## 3. Cách quote đường dẫn chứa khoảng trắng trong Bash

Giả sử tệp mang tên `Báo cáo tháng 12.txt`. Ba cách viết sau đều giữ tên thành một đối số:

```bash
cat 'Báo cáo tháng 12.txt'
cat "Báo cáo tháng 12.txt"
cat Báo\ cáo\ tháng\ 12.txt
```

Nháy đơn giữ gần như nguyên văn mọi ký tự bên trong. Nháy kép cho phép một số phép mở rộng, chẳng hạn biến:

```bash
name='report.txt'
printf '%s\n' '$name'
printf '%s\n' "$name"
```

Kết quả:

```text
$name
report.txt
```

Khi tên tệp **thực sự chứa** dấu `$`, ví dụ `cost $100.txt`, có thể dùng nháy đơn:

```bash
cat 'cost $100.txt'
```

Tên có dấu nháy đơn có thể được đặt trong nháy kép nếu nội dung phù hợp:

```bash
cat "O'Reilly report.txt"
```

Trong Bash, dấu `\` có thể che ký tự kế tiếp khi đứng ngoài dấu nháy. Tuy nhiên, tự thêm nhiều dấu `\` vào một đường dẫn dài dễ sai; đặt đường dẫn trong biến rồi quote biến thường rõ ràng và an toàn hơn.

## 4. Trong Bash, phải chú ý biến không được quote

Một ví dụ dễ lỗi:

```bash
report='reports/Báo cáo [chốt].txt'

# Có thể bị tách từ và mở rộng wildcard
cat $report

# Giữ nguyên giá trị biến thành một đối số
cat "$report"
```

Khi mở rộng biến không được quote, Bash thường tiếp tục **word splitting** theo `IFS` và **pathname expansion** (globbing). Dấu cách có thể chia giá trị thành nhiều đối số; `[chốt]` có thể trở thành mẫu khớp các tệp hiện có. Với `"$report"`, giá trị được giữ thành một đối số kể cả khi rỗng.

Với thao tác sao chép:

```bash
source_file='./Tài liệu [v1].txt'
destination_file='./Bản sao.txt'
cp -- "$source_file" "$destination_file"
```

Quoting giúp truyền đúng tên. `--` là quy ước được nhiều chương trình như `cp` hỗ trợ để kết thúc phần tùy chọn. Hai cơ chế giải quyết hai vấn đề khác nhau.

Nếu cần truyền nhiều tên tệp, hãy giữ chúng thành **nhiều phần tử mảng** trong Bash, thay vì ghép thành một chuỗi phân tách bằng dấu cách. Một chuỗi như `file1.txt file two.txt` không cho biết ranh giới đối số một cách chắc chắn.

## 5. Wildcard trong Bash: tên tệp `report[1].txt`

Trong Bash, `*`, `?` và `[...]` không quote thường được shell dùng để đối chiếu tên tệp:

```bash
# Có thể mở rộng thành nhiều tên tệp
printf '<%s>\n' ./*.txt

# In nguyên văn mẫu ký tự
printf '<%s>\n' './*.txt'
```

Nếu không có tệp khớp, Bash mặc định thường giữ nguyên mẫu. Các tùy chọn shell như `nullglob` hoặc `failglob` có thể thay đổi hành vi này.

Giả sử có tệp đúng tên `report[1].txt`:

```bash
cat './report[1].txt'
```

Nếu bỏ dấu nháy, `report[1].txt` có thể được Bash hiểu là mẫu khớp `report1.txt`. Điều này nguy hiểm hơn lỗi “không tìm thấy tệp”, vì chương trình có thể **tác động nhầm tệp**. Nếu muốn gửi ký tự `*` hoặc `[` nguyên văn đến một chương trình, cần quote phù hợp.

Hãy phân biệt **shell mở rộng wildcard** với **chương trình tự diễn giải mẫu**. Quoting chỉ kiểm soát bước ở shell; một ứng dụng nhận chuỗi `*.txt` vẫn có thể có quy tắc mở rộng riêng.

## 6. Tên tệp bắt đầu bằng dấu trừ

Trên Unix, một tệp có thể được đặt tên `-backup.txt`. Nhiều công cụ lại xem giá trị bắt đầu bằng `-` là tùy chọn:

```bash
# Có thể bị hiểu thành tùy chọn
cat -backup.txt

# Đường dẫn tương đối không bắt đầu bằng -
cat ./-backup.txt
```

Với công cụ có hỗ trợ `--`, có thể dùng:

```bash
cat -- '-backup.txt'
cp -- '-backup.txt' 'saved-backup.txt'
```

**Quoting không tự giải quyết vấn đề này.** Tên `'-backup.txt'` vẫn được truyền tới chương trình với ký tự đầu là `-`, nên chương trình có thể hiểu là tùy chọn. Tiền tố `./` hoặc `--` (nếu được hỗ trợ) mới xử lý vấn đề phân tích tham số.

## 7. Không xây dựng lệnh bằng cách ghép chuỗi dữ liệu

Một tên tệp có thể chứa ký tự như `;` hoặc `$`. Nếu script ghép tên tệp từ dữ liệu vào một chuỗi lệnh rồi dùng `eval`, shell có thể diễn giải lại các ký tự này như cú pháp:

```bash
file='report;draft.txt'

# Không nên biến dữ liệu thành chuỗi lệnh để eval
command_text="cat $file"
```

Khi cần mở tệp, truyền đường dẫn trực tiếp như dữ liệu:

```bash
file='report;draft.txt'
cat -- "$file"
```

Đây là nguyên tắc quan trọng khi đường dẫn xuất phát từ tham số script, tệp cấu hình, biến môi trường hoặc người dùng. Truyền từng đối số riêng giúp tránh lỗi quoting và hạn chế khả năng shell diễn giải nội dung không đáng tin cậy thành lệnh.

## 8. Quoting trong PowerShell khác Bash thế nào?

PowerShell có chuỗi nháy đơn và nháy kép:

```powershell
$name = 'Báo cáo tháng 12.txt'
Write-Output '$name'
Write-Output "$name"
```

Dòng đầu in `$name` nguyên văn, dòng sau in `Báo cáo tháng 12.txt`. Khi cần dấu nháy đơn ở bên trong chuỗi nháy đơn, dùng hai dấu nháy đơn liên tiếp:

```powershell
$name = 'O''Reilly report.txt'
```

Trong PowerShell, dấu `\` là dấu phân tách thường gặp trong đường dẫn Windows và **không phải escape chung** như Bash. Ký tự escape của PowerShell là backtick. Vì vậy, đường dẫn sau hợp lệ dưới dạng chuỗi:

```powershell
$file = 'C:\Work Files\Báo cáo [chốt].txt'
```

Biến chuỗi đường dẫn trong PowerShell thường được truyền thành một giá trị, kể cả khi có dấu cách:

```powershell
$file = '.\Báo cáo tháng 12.txt'
Get-Content -LiteralPath $file
```

Khi đường dẫn **chương trình thực thi** chứa khoảng trắng, sử dụng toán tử gọi lệnh `&`:

```powershell
$tool = 'C:\Tools Folder\tool.exe'
$inputFile = 'C:\Work Files\report.txt'
& $tool $inputFile
```

Đây là đường dẫn ví dụ; hãy thay bằng chương trình thực sự đã cài. Chỉ viết một chuỗi đường dẫn trong dấu nháy không làm PowerShell tự chạy chương trình.

## 9. Điểm cần nhớ trong PowerShell: `-Path` và `-LiteralPath`

**Quoting trong PowerShell không luôn vô hiệu hóa wildcard.** Một số cmdlet nhận `-Path` và tự diễn giải ký tự đại diện trong chuỗi đã nhận.

Giả sử tệp có tên `report[1].txt`:

```powershell
# [1] có thể được xem là mẫu ký tự
Get-Item -Path '.\report[1].txt'

# Giữ nguyên dấu ngoặc vuông trong tên tệp
Get-Item -LiteralPath '.\report[1].txt'
```

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `-Path` | Có thể hỗ trợ mẫu wildcard | `Get-ChildItem -Path '.\*.txt'` |
| `-LiteralPath` | Xử lý chuỗi đường dẫn chính xác, không mở rộng wildcard tại tham số đó | `Get-Content -LiteralPath '.\report[1].txt'` |

Khi sao chép tệp có tên phức tạp:

```powershell
$source = '.\Dữ liệu [v1].txt'
$destination = '.\Dữ liệu sao chép.txt'
Copy-Item -LiteralPath $source -Destination $destination
```

Không phải cmdlet nào cũng hỗ trợ `-LiteralPath`. Hãy kiểm tra cú pháp trợ giúp của đúng cmdlet:

```powershell
Get-Help Get-Content -Parameter LiteralPath
```

Với chương trình bên ngoài như `git` hoặc `python`, `-LiteralPath` không phải một tùy chọn áp dụng chung: chương trình tự xác định cách hiểu các chuỗi nó nhận được.

## 10. Ký tự đặc biệt và truyền đối số native trong PowerShell

Các ký tự `;`, `&`, `|`, `>` hoặc dấu ngoặc có thể mang ý nghĩa cú pháp khi nằm ngoài chuỗi trong PowerShell. Với một tên tệp Windows hợp lệ có dấu `&`:

```powershell
$file = '.\R&D report.txt'
Get-Content -LiteralPath $file
```

Khi gọi chương trình native, PowerShell có khác biệt giữa các phiên bản. PowerShell 7.3 trở lên có cơ chế truyền đối số được điều chỉnh bởi `$PSNativeCommandArgumentPassing`; Windows PowerShell 5.1 và chế độ cũ có thể xử lý dấu nháy lồng nhau, đối số rỗng khác. Nếu công cụ ngoài nhận sai đối số, hãy kiểm tra giá trị thực tế nó nhận và phiên bản PowerShell.

Trên Windows, toán tử `--%` của PowerShell hỗ trợ một số trường hợp dừng phân tích khi gọi chương trình native, nhưng có giới hạn và không thay thế được `-LiteralPath` hoặc quoting phù hợp. Không dùng nó như giải pháp mặc định cho mọi đường dẫn có khoảng trắng.

## 11. Bảng đối chiếu Bash và PowerShell

| Nhu cầu | Bash | PowerShell |
| --- | --- | --- |
| Tên tệp có dấu cách | `cat "bao cao.txt"` | `Get-Content -LiteralPath '.\bao cao.txt'` |
| Đường dẫn là giá trị biến | `cat "$file"` | `Get-Content -LiteralPath $file` |
| Tên chứa `[1]` | `cat './report[1].txt'` | `Get-Content -LiteralPath '.\report[1].txt'` |
| Tên bắt đầu bằng `-` | `cat ./-report.txt` | `Get-Content -LiteralPath '.\-report.txt'` |
| Liệt kê theo wildcard | `printf '%s\n' ./*.txt` | `Get-ChildItem -Path '.\*.txt'` |
| Chạy chương trình chứa dấu cách trong đường dẫn | `"/opt/My Tools/tool" "$file"` | `& 'C:\My Tools\tool.exe' $file` |
| Xem thư mục làm việc | `pwd` | `Get-Location` |

Các dòng là ví dụ tương đương về mục tiêu, không có nghĩa đường dẫn Windows `C:\...` và đường dẫn Unix `/opt/...` có thể dùng thay nhau. Với WSL, container hoặc SSH, nơi terminal thực sự chạy chương trình mới quyết định hệ thống đường dẫn.

## 12. Hệ điều hành có thể cấm một số ký tự trong tên tệp

Quoting không thay đổi giới hạn của hệ thống tệp:

- Trên nhiều hệ thống tệp Unix, một thành phần tên tệp không thể chứa dấu `/` hoặc byte NUL. Nhiều ký tự khác, kể cả dấu nháy, `*`, `?`, `:` hoặc xuống dòng, có thể xuất hiện.
- Trong đường dẫn Windows thông thường, một thành phần tên tệp không được chứa `< > : " / \ | ? *`. Dấu `\` là ký tự phân tách thư mục; dấu `:` có vai trò trong ký hiệu ổ đĩa như `C:`.
- Windows còn có tên thiết bị dành riêng như `CON`, `PRN`, `NUL` và các hạn chế về dấu cách hoặc dấu chấm ở cuối tên trong cơ chế truy cập thông thường.
- Ổ mạng, đồng bộ tệp và môi trường container có thể có giới hạn bổ sung. Một tệp tạo được trên Linux không chắc tạo được cùng tên trên Windows.

Tên Unicode có dấu có thể được biểu diễn bằng những chuỗi mã khác nhau mà nhìn tương tự nhau. Nếu đường dẫn trông giống nhau nhưng vẫn không khớp, hãy xác minh giá trị tên tệp thực tế và cách hệ thống tệp chuẩn hóa Unicode.

## 13. Đường dẫn tương đối, CWD và `PATH`

**Đường dẫn tương đối** được tính từ thư mục làm việc hiện tại (CWD). Trên Bash:

```bash
pwd
cat './reports/Báo cáo tháng 12.txt'
```

Trên PowerShell:

```powershell
Get-Location
Get-Content -LiteralPath '.\reports\Báo cáo tháng 12.txt'
```

Terminal tích hợp trong IDE, terminal ngoài và cấu hình Run/Debug có thể sử dụng CWD khác nhau. Nếu quoting đã đúng mà lệnh vẫn báo không tìm thấy, hãy kiểm tra CWD trước.

Biến môi trường `PATH` thường dùng để tìm **chương trình thực thi** như `git` hoặc `python`. Nó không khiến `./reports/Báo cáo.txt` tự tìm đúng tệp khi chương trình đang chạy ở thư mục khác.

Khi cần ghép đường dẫn trong PowerShell, `Join-Path` rõ ràng hơn việc nối chuỗi thủ công:

```powershell
$folder = 'C:\Work Files'
$file = Join-Path -Path $folder -ChildPath 'report [final].txt'
Get-Item -LiteralPath $file
```

Trong Bash:

```bash
folder='./Work Files'
name='report [final].txt'
file="$folder/$name"
printf 'Đường dẫn: <%s>\n' "$file"
```

Khi làm việc trên WSL, ổ Windows có thể được ánh xạ sang dạng `/mnt/c/...` tùy cấu hình. Đừng coi đường dẫn Linux và Windows là cùng một chuỗi ký tự.

## 14. Tên tệp có xuống dòng và xử lý danh sách hàng loạt

Trên Unix, tên tệp có thể chứa dấu xuống dòng. Vì vậy, cách lấy danh sách tên tệp từ output dòng văn bản rồi tách bằng khoảng trắng có thể sai:

```bash
# Không nên: mất ranh giới tên tệp khi có dấu cách hoặc xuống dòng
for file in $(ls); do
    printf 'Tệp: %s\n' "$file"
done
```

Hãy duyệt trực tiếp glob khi phù hợp:

```bash
for file in ./*; do
    [[ -e "$file" || -L "$file" ]] || continue
    printf 'Tệp: <%q>\n' "$file"
done
```

`%q` là định dạng của Bash `printf` giúp hiển thị chuỗi với escape cho ký tự khó nhìn. Mẫu `./*` mặc định không liệt kê tệp ẩn bắt đầu bằng dấu chấm.

Với công cụ hỗ trợ ranh giới NUL:

```bash
find . -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'Tệp: <%q>\n' "$file"
done
```

`find -print0` phân tách tên bằng byte NUL; `read -r -d ''` trong Bash đọc theo ranh giới đó. NUL không thể nằm trong tên tệp Unix thông thường nên xử lý được cả tên có dấu xuống dòng.

Trong PowerShell, có thể giữ đối tượng và thuộc tính `FullName` thay vì tự tách văn bản:

```powershell
Get-ChildItem -LiteralPath . -File |
    ForEach-Object { Write-Output $_.FullName }
```

PowerShell truyền đối tượng giữa các cmdlet, giúp giữ thông tin tên, đường dẫn và thuộc tính mà không cần phân tích ngược từ một dòng hiển thị.

## 15. Ví dụ thực hành: tạo, kiểm tra và sao chép

Các lệnh sau làm việc trong thư mục thử nghiệm, không cần quyền quản trị.

### Bash trên Linux hoặc macOS

```bash
mkdir -p -- './Thư mục thử'
printf 'Nội dung kiểm tra\n' > './Thư mục thử/Báo cáo [v1].txt'

file='./Thư mục thử/Báo cáo [v1].txt'
if [[ -f "$file" ]]; then
    printf 'Tìm thấy: <%q>\n' "$file"
fi

cp -- "$file" './Thư mục thử/Bản sao.txt'
cat './Thư mục thử/Bản sao.txt'
```

Toán tử `>` chuyển stdout vào tệp; đường dẫn sau nó được quote để giữ nguyên dấu cách và `[v1]`.

### PowerShell trên Windows

```powershell
New-Item -ItemType Directory -Path '.\Thư mục thử' -Force | Out-Null
$file = '.\Thư mục thử\Báo cáo [v1].txt'
Set-Content -LiteralPath $file -Value 'Nội dung kiểm tra'

Get-Item -LiteralPath $file
Copy-Item -LiteralPath $file -Destination '.\Thư mục thử\Bản sao.txt'
Get-Content -LiteralPath '.\Thư mục thử\Bản sao.txt'
```

Hai ví dụ đều tạo tệp có khoảng trắng và dấu ngoặc, kiểm tra tệp tồn tại, sao chép rồi đọc kết quả. Đầu ra dự kiến ở bước cuối là `Nội dung kiểm tra`.

## 16. Quy trình chẩn đoán khi đường dẫn “trông đúng” nhưng lệnh sai

1. **Xác định shell thực tế:** Bash, PowerShell hay một môi trường khác? Các quy tắc escaping không giống nhau.
2. **Kiểm tra CWD:** dùng `pwd` hoặc `Get-Location`, nhất là khi chạy qua IDE, task hay debugger.
3. **Xem tên thực tế:** dùng `ls -la` hoặc `Get-ChildItem -Force`; với ký tự khó nhìn, dùng cách hiển thị có escape.
4. **Quan sát số đối số:** nếu có thể, dùng công cụ in từng đối số hoặc chế độ debug của ứng dụng.
5. **Phân biệt wildcard:** quote mẫu trong Bash khi muốn tên nguyên văn; dùng `-LiteralPath` trong PowerShell nếu cmdlet hỗ trợ.
6. **Xử lý tên bắt đầu bằng dấu `-`:** dùng tiền tố `./` hoặc `--` khi công cụ hỗ trợ.
7. **Kiểm tra giới hạn hệ điều hành:** tên hợp lệ trên Unix có thể không hợp lệ trên Windows.
8. **Đọc thông báo lỗi và mã thoát:** xác định lỗi cú pháp, không tồn tại, quyền truy cập hay xử lý đối số.

Trong Bash có thể kiểm tra giá trị:

```bash
file='./Thư mục thử/Báo cáo [v1].txt'
printf 'Giá trị: <%s>\n' "$file"
printf 'Dạng escape: <%q>\n' "$file"
[[ -f "$file" ]] && printf 'Tệp tồn tại\n'
```

Trong PowerShell:

```powershell
$file = '.\Thư mục thử\Báo cáo [v1].txt'
Write-Output "Đường dẫn: <$file>"
Test-Path -LiteralPath $file
```

## 17. Bài tập tự kiểm tra

**Bài 1 — Khoảng trắng.** Tạo tệp `báo cáo cuối kỳ.txt`. Trong Bash, thử cách gọi không quote và có quote. Phân tích số đối số thực tế và nguyên nhân.

**Bài 2 — Dấu ngoặc vuông.** Tạo `report1.txt` và `report[1].txt` trên hệ thống cho phép. So sánh `Get-Item -Path` và `Get-Item -LiteralPath` trong PowerShell hoặc tên có và không quote trong Bash. Giải thích khả năng tác động nhầm tệp.

**Bài 3 — Biến đường dẫn.** Gán `./Dự án A/file test.txt` vào biến. Viết cách gọi lệnh đọc tệp trong Bash và PowerShell. Nêu ý nghĩa của `"$file"` và `-LiteralPath`.

**Bài 4 — Dấu trừ đầu tên.** Trên Unix, tạo `-memo.txt`. Đọc tệp bằng tiền tố `./`. Giải thích vì sao chỉ quote `'-memo.txt'` đôi khi chưa đủ.

**Bài 5 — Xử lý hàng loạt.** Trong thư mục có tên tệp chứa dấu cách, so sánh duyệt bằng glob với cách tách kết quả `ls`. Giải thích giá trị của `find -print0`.

**Bài 6 — Tình huống thực tế.** Script cần đọc `C:\Work Files\R&D [final].txt` trên Windows. Viết cách lưu chuỗi vào biến PowerShell và sử dụng `Get-Content -LiteralPath`. Giải thích vì sao chỉ thêm dấu nháy vào tham số `-Path` chưa chắc đủ.

## 18. Những điều cần ghi nhớ

- **Giữ đường dẫn thành một đối số:** trong Bash ưu tiên `"$path"`; trong PowerShell hiểu ý nghĩa tham số của cmdlet.
- **Quoting không tương đương với tắt wildcard:** Bash mở rộng glob ở shell, PowerShell có cmdlet tự mở rộng tại `-Path`.
- **Tên bắt đầu bằng dấu trừ là vấn đề của chương trình nhận tham số:** ưu tiên `./-name` hoặc `--` khi có hỗ trợ.
- **Tránh `eval` với chuỗi ghép từ đường dẫn:** truyền dữ liệu trực tiếp qua biến hoặc từng đối số.
- **Luôn kiểm tra CWD và hệ thống tệp đích:** một chuỗi được truyền chính xác vẫn có thể trỏ sai chỗ hoặc chứa ký tự không hợp lệ.

Nắm vững những quy tắc này giúp bạn viết script ổn định cho dự án có tên tiếng Việt, thư mục chứa dấu cách và tệp chứa ký tự đặc biệt, đồng thời tăng khả năng kiểm tra và tự động hóa an toàn trong Bash lẫn PowerShell.
