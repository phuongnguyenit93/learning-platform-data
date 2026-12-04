# Khác biệt chuyển hướng văn bản và byte theo phiên bản PowerShell

> **Chương:** Luồng và chuyển hướng
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi một chương trình in ra các dòng chữ, dùng `>` để lưu kết quả vào tệp thường rất thuận tiện. Nhưng điều gì xảy ra nếu chương trình đó in **byte nhị phân** của một tệp ZIP, ảnh hoặc dữ liệu nén? Trong Windows PowerShell 5.1 và nhiều phiên bản PowerShell 7 trước 7.4, luồng stdout của chương trình native khi đi qua chuyển hướng PowerShell có thể được **giải mã thành văn bản rồi mã hóa lại**, làm thay đổi byte gốc. Từ **PowerShell 7.4**, một đường đi đặc biệt bảo toàn byte đã được áp dụng cho stdout của chương trình native khi chuyển hướng trực tiếp sang tệp hoặc nối đến stdin của chương trình native khác. Tuy nhiên, **đây không phải lời hứa rằng mọi pipeline, mọi stream và mọi toán tử trong PowerShell đều trở thành kênh byte nguyên trạng**.

Bài này tập trung vào sự khác nhau giữa **đối tượng PowerShell**, **văn bản sau khi định dạng**, **chuỗi ký tự**, **mảng byte** và **luồng byte từ chương trình native**, cùng cách lựa chọn giải pháp chính xác theo phiên bản PowerShell. Ví dụ được thiết kế để tránh thay đổi cấu hình hệ thống; những bước ghi tệp đều dùng đường dẫn thực hành riêng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **PowerShell cmdlet/function** với **native command** và hiểu chúng tạo ra loại đầu ra khác nhau.
2. Xác định phiên bản PowerShell thực thi script và giải thích khác biệt giữa **Windows PowerShell 5.1**, **PowerShell 6–7.3** và **PowerShell 7.4 trở lên**.
3. Hiểu vì sao `>` và `>>` của PowerShell có thể **định dạng và mã hóa văn bản**, không phải lúc nào cũng sao chép byte.
4. Giải thích chính xác ngoại lệ **native stdout → file** và **native → native pipeline** được bảo toàn byte kể từ PowerShell 7.4.
5. Nhận diện trường hợp **gộp stderr bằng `2>&1`** làm mất đặc tính bảo toàn byte.
6. Phân biệt **UTF-16LE có BOM**, **UTF-8 không BOM**, `-Encoding`, `$OutputEncoding` và dữ liệu byte tùy ý.
7. Dùng `.NET` để ghi/đọc chính xác byte và kiểm chứng bằng độ dài, giá trị hex hoặc mã băm.
8. Chọn phương án an toàn cho tệp ZIP, PDF, ảnh, dữ liệu CSV/JSON và log, có xét mã thoát chương trình.
9. Phân biệt pipeline PowerShell truyền đối tượng với pipe byte của Bash/POSIX và tránh suy luận sai khi làm việc đa nền tảng.

## 2. Ba lớp dữ liệu cần phân biệt trước khi chuyển hướng

Không phải mọi thứ đi qua `|` hoặc `>` đều là cùng một loại dữ liệu.

| Lớp dữ liệu | Ví dụ | Rủi ro khi hiểu nhầm |
| --- | --- | --- |
| **Đối tượng PowerShell** | Kết quả `Get-Process`, `Get-Date`, `Get-Item` | `>` có thể ghi **văn bản hiển thị đã format** thay vì toàn bộ thuộc tính và kiểu dữ liệu của đối tượng. |
| **Chuỗi văn bản** | `"Xin chào"`, kết quả `Write-Output` | Khi lưu tệp cần một **encoding**, có thể thêm BOM/newline hoặc thay đổi cách biểu diễn ký tự. |
| **Byte thô** | Nội dung ZIP, GZIP, ảnh, PDF, các byte `00`, `FF` | Nếu bị giải mã thành chuỗi rồi mã hóa lại, nội dung có thể **không còn nguyên vẹn**, ngay cả khi nhìn bằng mắt không thấy lỗi. |

Một **byte** là giá trị từ `0` đến `255`. Một **ký tự** Unicode không phải lúc nào cũng tương ứng với một byte; UTF-8, UTF-16LE và các code page khác sử dụng quy tắc biểu diễn khác nhau. Vì vậy “file vẫn đọc được bằng `Get-Content`” không chứng minh byte được giữ nguyên.

### Hai ví dụ cho hai mục đích khác nhau

```powershell
# Mục đích A: lưu VĂN BẢN có thể đọc.
'Hello PowerShell' | Out-File -FilePath .\message.txt

# Mục đích B: lưu CHÍNH XÁC các byte, không qua bước định dạng.
[byte[]] $payload = 0, 10, 13, 128, 255
[System.IO.File]::WriteAllBytes('.\payload.bin', $payload)
```

Hai ví dụ có cơ chế khác nhau:

- `Out-File` biến giá trị trong pipeline thành văn bản và dùng encoding để ghi.
- `WriteAllBytes` nhận trực tiếp `byte[]` và ghi tuần tự đúng các byte đó, không thêm newline hay BOM.

**Chú ý:** Các đường dẫn chỉ là ví dụ. Thực hành trong thư mục dành riêng cho bài học để tránh ghi đè tệp quan trọng.

## 3. Pipeline PowerShell không mặc định là pipe byte

Trong Bash/POSIX, nhiều pipeline giữa các chương trình native hoạt động trực tiếp trên các kênh byte của hệ điều hành:

```bash
# Ví dụ trên một máy Unix có sẵn printf và công cụ xử lý thích hợp.
printf 'abc\n' | wc -c
```

Trong PowerShell, pipeline **giữa các cmdlet** truyền các **đối tượng .NET**. Ví dụ:

```powershell
Get-Process |
    Select-Object -First 3 -Property ProcessName, Id
```

Những thứ chuyển giữa `Get-Process` và `Select-Object` là các đối tượng có thuộc tính, không phải ba dòng text đã định dạng sẵn.

```mermaid
flowchart TD
    A["Cmdlet PowerShell"] -->|Đối tượng .NET| B["Cmdlet PowerShell khác"]
    B -->|Định dạng, encoding nếu cần lưu tệp| C["Tệp văn bản"]
    D["Native command stdout"] --> E{"Phiên bản và cấu trúc pipeline"}
    E -->|Trước 7.4 hoặc qua xử lý text| F["Giải mã thành chuỗi / đối tượng"]
    E -->|7.4+ đường đi raw native phù hợp| G["Byte giữ nguyên"]
    F --> H["Có thể đổi byte gốc"]
    G --> I["Tệp hoặc stdin native"]
```

Điểm mấu chốt là **có hay không một bước chuyển đổi dữ liệu thành text/đối tượng giữa nguồn và đích**. Chỉ nhìn thấy ký hiệu `|` hay `>` chưa đủ để kết luận về tính toàn vẹn byte.

## 4. Kiểm tra phiên bản và môi trường PowerShell

Trước khi áp dụng bất kỳ quy tắc phiên bản nào, hãy kiểm tra **tiến trình PowerShell hiện tại**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.OS
```

Một số trường thông tin có thể khác nhau theo phiên bản. Với Windows PowerShell 5.1, trường `PSVersion` thường bắt đầu bằng `5.1`, `PSEdition` thường là `Desktop`. Với PowerShell 7, `PSEdition` thường là `Core`.

Để kiểm tra mốc **7.4** bằng cú pháp quen thuộc:

```powershell
$v = $PSVersionTable.PSVersion

$preservesNativeBytes = (
    $v.Major -gt 7 -or
    ($v.Major -eq 7 -and $v.Minor -ge 4)
)

Write-Output "PowerShell version: $v"
Write-Output "Native byte-preserving path available: $preservesNativeBytes"
```

Kết quả `True` nghĩa là phiên bản nằm trong nhóm có **tính năng được tài liệu hóa**; nó **không** có nghĩa mọi câu lệnh trong phiên hiện tại sẽ bảo toàn byte. Cú pháp gọi lệnh, loại nguồn dữ liệu, ghép stream và các bước xử lý xen giữa vẫn phải được xem xét.

### Vì sao không chỉ nhìn hệ điều hành?

PowerShell 7 chạy được trên Windows, Linux và macOS. Trên cùng một máy Windows có thể tồn tại cả `powershell.exe` (Windows PowerShell 5.1) và `pwsh.exe`/`pwsh` (PowerShell 7+). Hai phiên đó có thể xử lý **cùng một câu lệnh `>` khác nhau** vì phiên bản PowerShell khác nhau, không phải vì ổ đĩa hay terminal khác nhau.

## 5. Bảng khác biệt theo phiên bản

Bảng sau phân biệt rõ **nguồn PowerShell** và **nguồn native**:

| Tình huống | Windows PowerShell 5.1 | PowerShell 6–7.3 | PowerShell 7.4+ |
| --- | --- | --- | --- |
| `Write-Output 'abc' > file` | Ghi **văn bản**, mặc định thường UTF-16LE kèm BOM. | Ghi **văn bản**, mặc định UTF-8 không BOM. | Vẫn ghi **văn bản**, mặc định UTF-8 không BOM. |
| `Get-Process > file` | Đối tượng được định dạng thành **văn bản**. | Vẫn định dạng đối tượng thành văn bản. | **Vẫn** định dạng đối tượng thành văn bản. |
| `native-command > file` với stdout nhị phân | Đường đi xử lý **văn bản**; có thể thay byte. | Đường đi xử lý **văn bản**; có thể thay byte. | **Bảo toàn byte stdout** khi chuyển hướng trực tiếp phù hợp. |
| `native-A | native-B` với dữ liệu byte | Có thể giải mã/mã hóa lại qua PowerShell. | Có thể giải mã/mã hóa lại qua PowerShell. | **Bảo toàn byte** trên đường đi native → native phù hợp. |
| `native-command 2>&1 > file` | Không coi là luồng binary an toàn. | Không coi là luồng binary an toàn. | **Không bảo đảm giữ byte** vì trộn stderr với stdout khiến dữ liệu thành chuỗi. |
| `Out-File -Encoding ...` | Ghi text theo encoding được chọn; giá trị `utf8` tạo BOM. | Ghi text; `utf8` thường không BOM. | Ghi text; `utf8` không BOM, có `utf8BOM` nếu muốn. |
| `[IO.File]::WriteAllBytes(...)` | Ghi đúng byte. | Ghi đúng byte. | Ghi đúng byte. |

**Không rút gọn quy tắc thành “7.4+ thì `>` luôn ghi byte”.** Câu đúng là: kể từ **7.4**, PowerShell có cơ chế giữ nguyên byte cho **stdout của chương trình native** khi chuyển hướng trực tiếp sang tệp, và cho các đường đi raw native phù hợp. **Cmdlet và object formatting** vẫn mang ngữ nghĩa văn bản/đối tượng.

## 6. `>` từ cmdlet: vẫn tương đương với ghi văn bản qua Out-File

Một câu lệnh như:

```powershell
Get-Process | Select-Object -First 3 > .\processes.txt
```

đưa các đối tượng qua hệ thống định dạng rồi tạo **văn bản trình bày**. Đối với đầu ra của **cmdlet, function hoặc script PowerShell**, `>` tương đương về chức năng với việc dùng `Out-File` không kèm tham số đặc biệt.

```powershell
Get-Process | Select-Object -First 3 |
    Out-File -FilePath .\processes.txt
```

Hai cách này hữu ích cho **báo cáo đọc bằng mắt**, nhưng không phải định dạng trao đổi đối tượng có cấu trúc hoặc lưu nguyên mọi thuộc tính.

### Vì sao đây không phải lưu đối tượng chính xác?

`Get-Process` có nhiều thuộc tính và giá trị .NET; bản hiển thị văn bản có thể chỉ chứa vài cột, bị căn lề, cắt dòng hoặc bỏ nhiều thuộc tính. Nếu cần dữ liệu máy đọc:

```powershell
Get-Process |
    Select-Object -First 3 -Property ProcessName, Id |
    Export-Csv -Path .\processes.csv -NoTypeInformation
```

Nếu cần lưu đối tượng PowerShell để sử dụng lại trong hệ PowerShell, có thể xem xét `Export-Clixml` và `Import-Clixml` với giới hạn kiểu dữ liệu, bảo mật và khả năng tương thích phù hợp.

**Kết luận:** Cách xuất dữ liệu có cấu trúc nên lựa chọn dựa trên **kiểu dữ liệu đích**, không chỉ dựa trên toán tử redirection.

## 7. Encoding: điểm khác biệt lớn giữa Windows PowerShell 5.1 và PowerShell 7

Khi ghi **văn bản**, PowerShell phải chọn cách mã hóa ký tự thành byte.

### Windows PowerShell 5.1

Với `Out-File`, `>` và `>>` trong ngữ cảnh ghi text thông thường, encoding mặc định là **UTF-16LE**, thường có **BOM** ở đầu tệp. Điều này giải thích vì sao một tệp chữ đơn giản xuất bởi Windows PowerShell 5.1 có thể lớn hơn dự kiến hoặc được các công cụ Unix đọc không như ý.

```powershell
# Chỉ là minh họa về văn bản, không bảo toàn một byte stream native.
'ABC' > .\example.txt
```

Tệp này trên Windows PowerShell 5.1 thường có BOM UTF-16LE (`FF FE`) và nội dung ký tự ở dạng UTF-16LE, chứ không chỉ gồm ba byte ASCII `41 42 43`.

### PowerShell 6 trở lên

PowerShell hiện đại mặc định dùng **UTF-8 không BOM** cho đầu ra văn bản của các cmdlet thông dụng, trong đó có `Out-File` và `>` khi áp dụng cho output PowerShell.

```powershell
'ABC' | Out-File -FilePath .\example.txt -Encoding utf8
```

Ở PowerShell 7+, `-Encoding utf8` thường có nghĩa UTF-8 **không BOM**. Ở Windows PowerShell 5.1, `-Encoding utf8` trên `Out-File` lại tạo **UTF-8 với BOM**. Vì vậy, cùng tên giá trị `utf8` không nhất thiết cho cùng byte trên mọi phiên bản.

### BOM là gì?

*Byte Order Mark* (BOM) là dấu nhận diện có thể đứng ở đầu một tệp văn bản:

| Encoding | BOM thường gặp ở đầu tệp |
| --- | --- |
| UTF-8 với BOM | `EF BB BF` |
| UTF-16 little-endian | `FF FE` |
| UTF-16 big-endian | `FE FF` |
| UTF-8 không BOM | **Không có** các byte BOM |

BOM giúp một số chương trình nhận diện encoding nhưng có thể gây bất tiện cho công cụ kỳ vọng byte đầu tiên là ký tự dữ liệu. Nó **không** biến một tệp văn bản thành tệp nhị phân nguyên trạng.

## 8. Tại sao PowerShell trước 7.4 có thể làm hỏng dữ liệu nhị phân?

Hình dung một chương trình native xuất các byte:

```text
00 0A 0D 80 FF
```

Đây không nhất thiết là một chuỗi văn bản hợp lệ theo encoding mà PowerShell dùng để diễn giải stdout. Khi nội dung bị đưa qua tầng **giải mã byte → chuỗi ký tự → mã hóa chuỗi ra tệp**, một số điều có thể xảy ra:

1. Byte không hợp lệ trong encoding nguồn có thể bị thay bằng ký tự thay thế.
2. Ký tự xuống dòng có thể được xử lý như text thay vì bảo toàn byte gốc.
3. Encoding đích có thể khác encoding nguồn, làm số byte thay đổi.
4. BOM hoặc ký tự xuống dòng bổ sung có thể xuất hiện do cơ chế ghi văn bản.
5. Dữ liệu như ZIP hoặc ảnh trở nên không còn khớp với bản gốc.

Sơ đồ:

```mermaid
flowchart LR
    A["Native stdout: byte gốc"] --> B["Giải mã theo encoding"]
    B --> C["Chuỗi / các giá trị text"]
    C --> D["Định dạng hoặc xử lý ký tự"]
    D --> E["Mã hóa theo encoding của file"]
    E --> F["Byte có thể khác nguồn"]
```

Điều đáng lưu ý là **tệp có thể vẫn được tạo thành công**, dù nội dung sai. Exit status `0` của quá trình chuyển hướng cũng không phải bằng chứng byte-for-byte giống bản gốc. Với dữ liệu cần toàn vẹn, phải kiểm tra độ dài, byte hoặc hash.

## 9. Mốc PowerShell 7.4: giữ nguyên native stdout khi dùng `>`

Từ PowerShell 7.4, tính năng giữ nguyên byte native trở thành khả năng được hỗ trợ chính thức. Với một native command xuất byte qua stdout, PowerShell có thể ghi chúng **trực tiếp** khi dùng toán tử chuyển hướng stdout thích hợp:

```powershell
# CÚ PHÁP MINH HỌA — native-tool phải tồn tại và thực sự xuất byte.
& native-tool --emit-binary > .\output.bin
```

Trong ngữ cảnh PowerShell 7.4+, đầu ra của `native-tool` không phải bị biến thành chuỗi để rồi qua `Out-File` như ở phiên bản cũ. Đây là điều cho phép thao tác với các dữ liệu như archive hoặc media được phát trên stdout.

### Tên native command phải được xác định rõ

Trên **Windows PowerShell 5.1**, `curl` có thể là alias của `Invoke-WebRequest`, không phải chương trình `curl.exe`. Nếu muốn một **native executable** trên Windows, hãy gọi tường minh:

```powershell
# Ví dụ cú pháp native, chỉ dùng khi thực sự có URL và công cụ hợp lệ.
& curl.exe --fail --location --silent --show-error --output .\archive.zip $uri
```

Cách dùng tùy chọn `--output` của chính `curl.exe` giúp chương trình ghi trực tiếp vào tệp và **không phụ thuộc** đường đi PowerShell `>` để bảo toàn dữ liệu. Đây là lựa chọn tốt nếu script phải chạy trên cả Windows PowerShell 5.1 lẫn PowerShell 7.

Trên Linux/macOS, tên chương trình thường là `curl` thay vì `curl.exe`; hãy kiểm tra bằng `Get-Command curl` trước khi dùng. Tên lệnh trong ví dụ minh họa không có nghĩa công cụ đó đã được cài trên mọi máy.

## 10. Native → native pipeline từ PowerShell 7.4

Một thay đổi liên quan là PowerShell 7.4 hỗ trợ bảo toàn byte trong những pipeline phù hợp **khi stdout native được đưa sang stdin của một chương trình native khác**.

```powershell
# Minh họa cấu trúc, không phải lệnh để chạy khi thiếu dữ liệu thực tế.
& native-producer --write-binary |
    & native-consumer --read-stdin
```

Khi đường đi thỏa điều kiện bảo toàn byte của PowerShell 7.4+, chương trình thứ hai có thể nhận các byte mà chương trình thứ nhất phát ra, thay vì chuỗi đã giải mã/mã hóa lại.

Ví dụ ứng dụng thường gặp là **native curl → native tar** để giải nén luồng dữ liệu, theo hướng dẫn của Microsoft cho PowerShell 7.4+. Tuy nhiên, thao tác giải nén chỉ nên thực hiện với tệp/nguồn đáng tin cậy và thư mục đích riêng, vì nội dung archive có thể chứa đường dẫn bất ngờ hoặc tệp nguy hiểm.

### Điều gì có thể phá đường đi byte?

Nếu giữa hai native commands có một bước **xử lý đối tượng hoặc text**, không nên mặc định byte vẫn nguyên vẹn:

```powershell
# KHÔNG NÊN DÙNG để chuyển một archive nhị phân nguyên vẹn:
& native-producer --binary |
    ForEach-Object { $_ } |
    & native-consumer --stdin
```

Dù `ForEach-Object { $_ }` trông như không đổi dữ liệu, nó nhận và trả giá trị trong **pipeline PowerShell**. Chỉ cần làm cho dữ liệu được hiểu dưới dạng chuỗi/đối tượng, bạn đã thay đổi điều kiện mà tính năng native byte-pipe dựa vào.

**Hãy nhớ điều kiện**, không chỉ cú pháp có dấu `|`: mục tiêu là một đường đi byte giữa nguồn và đích phù hợp, không phải một pipeline text thông thường.

## 11. Ngoại lệ rất quan trọng: `2>&1` có thể làm mất tính nguyên vẹn byte

PowerShell 7.4 **không** bảo đảm byte-stream preservation khi bạn **gộp stderr vào stdout**. Tài liệu Microsoft nêu rõ trường hợp ghép hai luồng này được xử lý như **dữ liệu chuỗi**.

So sánh ý định:

```powershell
# Trong PowerShell 7.4+:
& native-tool --binary > .\raw.bin

# KHÔNG dùng cách này khi cần giữ chính xác byte nhị phân:
& native-tool --binary 2>&1 > .\mixed-output.bin
```

Lệnh đầu là đường đi raw stdout vào tệp nếu `native-tool` thực sự là chương trình native và không có bước biến đổi text khác.

Lệnh thứ hai gộp **stderr** vào **Success stream**, làm thay đổi tính chất dữ liệu; **không nên kỳ vọng kết quả trong tệp là bản sao byte** của stdout native.

Các dạng có ý định gộp mọi stream như `*>` cũng không phải sự thay thế an toàn cho việc sao chép tệp nhị phân. Khi cần dữ liệu nhị phân chuẩn xác, không trộn log vào cùng kênh dữ liệu.

### Giải pháp: tách dữ liệu và lỗi

Khi chương trình hỗ trợ gửi byte trên stdout và log trên stderr, nên để:

- **stdout** đi sang tệp dữ liệu;
- **stderr** được ghi riêng, quan sát riêng hoặc xử lý theo cơ chế log;
- **exit code** được kiểm tra riêng.

```powershell
# Minh họa ý định, không phụ thuộc một chương trình cụ thể:
& native-tool --binary > .\payload.bin

if ($LASTEXITCODE -ne 0) {
    throw "Native command failed with exit code $LASTEXITCODE"
}
```

Trong bài toán thực tế, cần bảo đảm thông báo lỗi đã được giữ lại qua kênh riêng trước khi ném exception. Mục đích của ví dụ là **không làm bẩn tệp byte** bằng dòng chẩn đoán. Việc redirect stderr thành văn bản không có cùng bảo đảm bảo toàn byte như stdout-native từ 7.4.

## 12. `Out-File` luôn là công cụ ghi văn bản

`Out-File` phục vụ **đầu ra đã được định dạng thành text**. Dù dùng PowerShell 7.4+, câu lệnh sau vẫn không tương đương với “chép byte native sang tệp”:

```powershell
# Đây là thao tác text, KHÔNG dùng để sao chép file ZIP/ảnh.
& native-tool --binary |
    Out-File -FilePath .\output.bin
```

`Out-File` có những tham số hữu ích cho văn bản:

```powershell
Get-Process |
    Select-Object -First 5 |
    Out-File -FilePath .\process-report.txt -Encoding utf8
```

Nhưng nó có thể áp dụng hệ thống định dạng, xuống dòng, độ rộng cột và encoding. Điều này **hợp lý cho một báo cáo văn bản**, song **sai mục đích** khi cần byte-for-byte.

### Trường hợp phải kiểm soát độ rộng

Khi in bảng văn bản rộng, `Out-File` có thể dùng độ rộng trình bày dẫn đến xuống dòng hoặc cắt bớt biểu diễn dữ liệu:

```powershell
Get-Process |
    Select-Object -First 5 |
    Out-File -FilePath .\process-report.txt -Width 200
```

Tham số `-Width` ảnh hưởng việc trình bày text, **không** khiến kết quả thành định dạng lưu trữ đối tượng có cấu trúc hoặc định dạng byte nguyên trạng.

## 13. `>>` và `-Append`: append không đồng nghĩa giữ encoding

Toán tử `>>` dùng để **nối thêm** đầu ra vào cuối tệp. Nhưng khi nối **văn bản**, encoding của đoạn thêm vào vẫn quan trọng.

```powershell
'first'  > .\notes.txt
'second' >> .\notes.txt
```

Nếu một công cụ khác tạo `notes.txt` bằng encoding A, rồi PowerShell append theo encoding B, tệp có thể chứa **các đoạn byte không nhất quán**. Điều này đặc biệt dễ gặp khi script chạy lần lượt bằng Windows PowerShell 5.1 và PowerShell 7, hoặc khi tệp ban đầu do chương trình khác tạo.

Trong Windows PowerShell 5.1, `Out-File -Append` và `>>` không tự suy đúng encoding từ nội dung hiện có; chúng dùng encoding được quy định theo cơ chế mặc định/cấu hình, có thể không khớp encoding gốc. PowerShell 7 cũng cần được sử dụng có chủ đích khi append vào tệp do môi trường khác tạo.

**Giải pháp:** Xác định encoding của tệp, chọn encoding **tường minh** bằng công cụ phù hợp, và kiểm tra dữ liệu có BOM/newline mong muốn. Đối với tệp binary, không dùng `Out-File -Append` làm cách nối byte.

### PowerShell 7.4 và append native byte

Tính năng byte-preserving redirection của 7.4 áp dụng cho việc chuyển hướng stdout native phù hợp. Tuy vậy, việc nối hai phần **byte raw** bằng `>>` chỉ đúng khi **định dạng tệp** cho phép nối như vậy. Hai tệp ZIP hoàn chỉnh được nối byte với nhau không tự trở thành một archive hợp lệ theo mọi công cụ. Bảo toàn byte của luồng là một vấn đề; tính hợp lệ của định dạng dữ liệu là vấn đề khác.

## 14. `$OutputEncoding` không quyết định encoding của `>` theo cách mọi người tưởng

PowerShell có biến tự động `$OutputEncoding`, nhưng nó chủ yếu điều khiển **cách PowerShell mã hóa dữ liệu gửi cho stdin của chương trình native**. Nó **không** là một công tắc chung để chọn encoding cho mọi tệp được tạo bởi `>` hoặc `Out-File`.

```powershell
# Quan sát, không thay đổi cấu hình.
$OutputEncoding
[Console]::OutputEncoding
```

Hai giá trị này cũng không nên được xem là đồng nhất trong mọi phiên bản và môi trường.

Nếu muốn ảnh hưởng đến **encoding mặc định của Out-File** đối với văn bản, có thể đặt preference phù hợp trong phạm vi script:

```powershell
$PSDefaultParameterValues['Out-File:Encoding'] = 'utf8'
```

Tuy nhiên:

- Trong **Windows PowerShell 5.1**, `utf8` có thể có BOM.
- Trong **PowerShell 7+**, `utf8` thường là không BOM.
- Thiết lập preference cho text **không thay thế** tính năng giữ nguyên stdout byte của native command ở PowerShell 7.4+.
- Thiết lập trong profile có thể ảnh hưởng đến các script khác; với tự động hóa nên chỉ định encoding rõ ngay tại nơi ghi khi có thể.

**Phân biệt ba khái niệm:** encoding khi gửi text cho chương trình native, encoding khi ghi văn bản ra file, và cơ chế bypass text để giữ byte raw là ba câu hỏi khác nhau.

## 15. Ghi UTF-8 không BOM ổn định giữa PowerShell 5.1 và PowerShell 7

Nếu mục tiêu là tạo **tệp văn bản UTF-8 không BOM** có nội dung xác định trên nhiều phiên bản, có thể dùng API .NET thay vì dựa vào khác biệt của `-Encoding utf8`.

Ví dụ sau minh họa trên một tệp thực hành:

```powershell
$text = "Xin chào`n"
$utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)

[System.IO.File]::WriteAllText(
    '.\utf8-demo.txt',
    $text,
    $utf8WithoutBom
)
```

Vì đối tượng `UTF8Encoding($false)` được tạo để **không thêm BOM**, tệp có định dạng UTF-8 không BOM ở các PowerShell hỗ trợ API này. Đây là **văn bản được mã hóa có chủ đích**, khác việc sao chép byte của một chương trình native.

**Lưu ý đường xuống dòng:** Trong ví dụ dùng escape PowerShell `` `n `` để đặt LF cụ thể. Nếu bạn dùng `[Environment]::NewLine` hoặc lệnh ghi text tự thêm dòng mới, byte xuống dòng có thể khác giữa Windows và Unix. Để có tệp byte-for-byte giống nhau, cần quy định rõ cả **encoding, BOM, newline và nội dung**.

## 16. Đọc và ghi byte chính xác bằng .NET

API .NET sau có sẵn trong Windows PowerShell 5.1 và PowerShell 7:

```powershell
[byte[]] $bytes = 0, 10, 13, 128, 255

[System.IO.File]::WriteAllBytes('.\sample.bin', $bytes)

[byte[]] $readBack = [System.IO.File]::ReadAllBytes('.\sample.bin')

Write-Output "Length: $($readBack.Length)"
Write-Output ([System.BitConverter]::ToString($readBack))
```

Đầu ra mong đợi:

```text
Length: 5
00-0A-0D-80-FF
```

Đây là cách kiểm tra dữ liệu **byte** mà không phụ thuộc PowerShell hiển thị ký tự có dấu ra sao. `BitConverter.ToString(...)` trả chuỗi hex phù hợp cho bài thực hành và có mặt ở cả .NET Framework thường dùng bởi Windows PowerShell 5.1 lẫn .NET hiện đại.

### So sánh byte bằng nội dung, không chỉ độ dài

Hai tệp có thể cùng độ dài nhưng khác byte. Với dữ liệu nhỏ, có thể so sánh lần lượt:

```powershell
$expected = [byte[]](0, 10, 13, 128, 255)
$actual = [System.IO.File]::ReadAllBytes('.\sample.bin')

$same = (
    [System.BitConverter]::ToString($expected) -eq
    [System.BitConverter]::ToString($actual)
)

Write-Output "Exact match: $same"
```

Với tệp lớn, so sánh hash thích hợp hơn và tránh nạp toàn bộ vào bộ nhớ một cách không cần thiết. `Get-FileHash` giúp tính hash tệp trong PowerShell:

```powershell
Get-FileHash -LiteralPath .\sample.bin -Algorithm SHA256
```

Hash là công cụ so sánh tính toàn vẹn, không thay thế việc biết **bản gốc đáng tin cậy** hoặc kiểm tra chữ ký số khi cần xác thực nguồn.

## 17. Thí nghiệm so sánh phiên bản: native stdout phát 5 byte tùy ý

Thí nghiệm này có giá trị vì nó **không cần tải tệp qua Internet hoặc có sẵn Python/curl**. Nó dùng chính một **tiến trình PowerShell con** như một *native process* so với phiên PowerShell cha và yêu cầu tiến trình con viết 5 byte trực tiếp xuống **standard output** bằng .NET.

> **Chỉ chạy trong môi trường thử nghiệm.** Đoạn mã tạo một thư mục tên ngẫu nhiên dưới thư mục tạm và in đường dẫn để bạn tự kiểm tra/dọn sau đó. Không tác động đến tệp của dự án.

```powershell
# 1. Chọn executable cho tiến trình PowerShell con.
if ($PSVersionTable.PSVersion.Major -le 5) {
    $childShell = 'powershell.exe'
} else {
    $childShell = 'pwsh'
}

# 2. Tạo thư mục thử nghiệm duy nhất.
$lab = Join-Path ([System.IO.Path]::GetTempPath()) (
    'ps-native-byte-' + [Guid]::NewGuid().ToString('N')
)
[System.IO.Directory]::CreateDirectory($lab) | Out-Null

$outputFile = Join-Path $lab 'native-output.bin'

# 3. Tiến trình con phát đúng 5 byte lên stdout, không dùng Write-Output.
$childCode = '[Console]::OpenStandardOutput().Write([byte[]](0,10,13,128,255),0,5)'

# 4. Đây là chương trình native đối với shell cha, dùng redirection.
& $childShell -NoProfile -NonInteractive -Command $childCode > $outputFile
$exitCode = $LASTEXITCODE

# 5. Kiểm tra byte trên đĩa.
$actual = [System.IO.File]::ReadAllBytes($outputFile)
$expectedHex = '00-0A-0D-80-FF'
$actualHex = [System.BitConverter]::ToString($actual)

Write-Output "PowerShell version: $($PSVersionTable.PSVersion)"
Write-Output "Child exit code: $exitCode"
Write-Output "File bytes: $actualHex"
Write-Output "Exact bytes preserved: $($actualHex -eq $expectedHex)"
Write-Output "Lab directory: $lab"
```

### Cách đọc kết quả

- **PowerShell 7.4+**, với đường chuyển hướng native stdout phù hợp: kỳ vọng `File bytes: 00-0A-0D-80-FF` và `Exact bytes preserved: True`.
- **Windows PowerShell 5.1 hoặc PowerShell 6–7.3**: có thể thấy byte khác, số byte nhiều hơn hoặc ký tự bị thay đổi do quá trình xử lý văn bản. Điều này minh họa vì sao **không nên dùng `>` để sao chép dữ liệu nhị phân** trên các phiên bản đó.
- Nếu `Child exit code` khác `0`, hoặc chương trình `pwsh`/`powershell.exe` không được tìm thấy, **không kết luận về byte-preservation** từ phép thử thất bại. Kiểm tra lệnh con, phiên bản và thông báo lỗi trước.

Thí nghiệm sử dụng `-NoProfile` để tránh nội dung profile làm nhiễu stdout. Tuy vậy, ứng dụng hoặc host cụ thể vẫn có thể có các yếu tố môi trường riêng; kiểm tra mã thoát và toàn vẹn byte là hai phép kiểm tra bổ sung cho nhau.

## 18. Khi nào native `--output` an toàn hơn chuyển hướng shell?

Nhiều công cụ native có tùy chọn để **tự ghi tệp**, ví dụ `curl` với `-o`/`--output`, hoặc công cụ nén/giải nén nhận tên tệp đích. Khi muốn script chạy trên nhiều phiên bản PowerShell, đây thường là lựa chọn đáng ưu tiên:

```powershell
# Ví dụ cấu trúc: yêu cầu công cụ native tự ghi dữ liệu ra tệp.
& curl.exe --fail --show-error --silent --location `
    --output .\download.bin $uri

if ($LASTEXITCODE -ne 0) {
    throw "Download failed: $LASTEXITCODE"
}
```

Ví dụ dùng `curl.exe` cho Windows và giả định `$uri` đã được đặt bằng URL đáng tin cậy. Khi chạy PowerShell trên Unix-like, dùng `curl` native nếu cài đặt. **Đừng chạy ví dụ mà chưa xác minh nguồn tải, đường dẫn đích và quy tắc xử lý file**.

Ưu điểm của native `--output`:

- Công cụ biết nó đang làm việc với byte và có thể ghi đúng định dạng.
- Giảm phụ thuộc vào hành vi `>` của các phiên bản PowerShell cũ.
- Có thể hỗ trợ tùy chọn kiểm tra TLS, lỗi HTTP, resume hoặc ghi tạm tùy chương trình.
- Stderr hoặc logging có thể giữ riêng khỏi dữ liệu tệp.

Nhưng vẫn cần kiểm tra **mã thoát, độ dài tệp, checksum và nguồn dữ liệu**. Việc công cụ ghi trực tiếp ra tệp không bảo đảm tệp tải về là đúng thứ người dùng mong đợi nếu URL trỏ tới trang lỗi hoặc nội dung thay đổi.

## 19. Các stream PowerShell không đồng nhất với file descriptor Unix

Trong POSIX shell, các số FD `0`, `1`, `2` thường tượng trưng stdin/stdout/stderr. PowerShell có **hệ stream của ngôn ngữ** với nhiều kênh hơn:

| Số stream PowerShell | Tên | Lệnh tiêu biểu |
| --- | --- | --- |
| `1` | Success | `Write-Output` |
| `2` | Error | `Write-Error` |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` |
| `5` | Debug | `Write-Debug` |
| `6` | Information | `Write-Information`, một phần hành vi của `Write-Host` |
| `*` | Tất cả các stream có thể chuyển hướng | `*>` |

PowerShell còn có Progress stream nhưng không chuyển hướng trực tiếp giống các stream nói trên.

```powershell
Write-Warning 'This is a warning' 3> .\warnings.txt
Write-Error 'This is an error' 2> .\errors.txt
Write-Output 'This is success' > .\success.txt
```

Các ví dụ trên là **chuyển hướng của PowerShell**, không nên suy rằng `3>` ở đây tương đương việc mở OS file descriptor `3` như `exec 3>file` trong Bash.

**Lưu ý quan trọng về stdin:** Pipeline PowerShell giữa cmdlet là pipeline **đối tượng**. Nó không gắn stdin của cmdlet theo cách đơn giản như POSIX pipe nối FD `1` sang FD `0`. Khi có chương trình native, PowerShell cung cấp lớp chuyển đổi/điều phối phù hợp với ngữ cảnh.

## 20. Gộp stream để ghi log text: hợp lý nhưng không dành cho binary

Nếu mục tiêu là lưu **báo cáo văn bản gồm kết quả và lỗi**, việc gộp stream có thể phù hợp:

```powershell
& {
    Write-Output 'Processed 10 items'
    Write-Warning 'One item was skipped'
    Write-Error 'Demo error'
} *>&1 | Out-File -FilePath .\combined-log.txt
```

Đây là **log text**, được cố ý gộp, định dạng và mã hóa. Nó không dùng để lưu dữ liệu nhị phân gốc.

Với chương trình native có thể tạo archive trên stdout, hãy tách stderr riêng. Nếu lỗi và dữ liệu bị trộn trước khi ghi, việc kiểm tra một chuỗi “có thấy thông báo lỗi” không cho phép bạn phục hồi byte đã mất.

### Lỗi có thể tồn tại dù có tệp đầu ra

Trong PowerShell, mã thoát chương trình native có thể được đọc qua `$LASTEXITCODE` sau lời gọi phù hợp:

```powershell
& native-tool --some-operation > .\result.txt

$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Error "Native tool failed: exit code $code"
}
```

`$LASTEXITCODE` liên quan tới chương trình native gần nhất; khi code chứa nhiều lệnh native, nên lưu lại **ngay sau lệnh cần kiểm tra**. Lỗi của cmdlet PowerShell theo cơ chế khác, ví dụ error record hoặc exception; không dùng `$LASTEXITCODE` để suy kết quả của mọi cmdlet.

## 21. Đọc byte: đừng dùng đọc text khi cần dữ liệu nhị phân

`Get-Content` mặc định đọc theo quy tắc **văn bản**, có thể trả về các dòng và loại bỏ chi tiết biểu diễn byte. Nếu cần nguyên bản:

```powershell
# Có trên Windows PowerShell 5.1 và PowerShell 7:
$bytes = [System.IO.File]::ReadAllBytes('.\sample.bin')
```

Trong PowerShell hiện đại còn có tham số `-AsByteStream` của `Get-Content`:

```powershell
# PowerShell 7+; kiểm tra phiên bản trước khi dùng.
$bytes = Get-Content -LiteralPath .\sample.bin -AsByteStream -Raw
```

Trên **Windows PowerShell 5.1**, có thể gặp tùy chọn `Get-Content -Encoding Byte` với ngữ nghĩa khác giao diện hiện đại. Vì vậy dùng `.NET ReadAllBytes` là lựa chọn đơn giản hơn khi cần code chung cho 5.1 và 7.

**Đừng nhầm:** `Get-Content -Raw` **không kèm `-AsByteStream`** vẫn là đọc **văn bản** thành một chuỗi lớn; `-Raw` tự nó không bảo đảm các byte được giữ nguyên.

### Tệp lớn cần lưu ý bộ nhớ

`ReadAllBytes` nạp toàn bộ nội dung tệp vào RAM. Với file lớn, có thể dùng `FileStream` để đọc/ghi thành từng khối, hoặc dùng công cụ native hỗ trợ đường byte trực tiếp. Bài này tập trung vào cơ chế chuyển hướng nên dùng file nhỏ để minh họa, không khuyến khích đọc nhiều GB vào một mảng byte chỉ để kiểm tra.

## 22. Kiểm tra byte và encoding bằng hex, hash, kích thước

Khi cần xác nhận một phép chuyển hướng không làm đổi nội dung, hãy dùng **bằng chứng từ tệp**, không chỉ xem file có mở được hay không.

```powershell
# Xem thông tin tệp và mã băm.
Get-Item -LiteralPath .\sample.bin |
    Select-Object Name, Length

Get-FileHash -LiteralPath .\sample.bin -Algorithm SHA256
```

Với tệp nhỏ, có thể dùng hex:

```powershell
$bytes = [System.IO.File]::ReadAllBytes('.\sample.bin')
Write-Output ([System.BitConverter]::ToString($bytes))
```

Nếu cần so sánh hai tệp:

```powershell
$hash1 = (Get-FileHash -LiteralPath .\source.bin -Algorithm SHA256).Hash
$hash2 = (Get-FileHash -LiteralPath .\copy.bin -Algorithm SHA256).Hash

Write-Output "Same SHA-256: $($hash1 -eq $hash2)"
```

Một hash giống nhau là bằng chứng mạnh về tính toàn vẹn của nội dung trong bối cảnh kiểm tra thực tế; với trường hợp an ninh hoặc phân phối phần mềm, còn cần xác định nguồn hash đáng tin cậy và có thể kiểm tra chữ ký số khi phù hợp.

### Nhận biết BOM từ các byte đầu

```powershell
$bytes = [System.IO.File]::ReadAllBytes('.\example.txt')

$first = $bytes | Select-Object -First 4
Write-Output ([System.BitConverter]::ToString([byte[]]$first))
```

Nếu đầu tệp có `FF-FE`, đó thường là dấu hiệu UTF-16LE với BOM; nếu có `EF-BB-BF`, đó thường là UTF-8 BOM. Không có BOM **không chứng minh** chắc chắn encoding là UTF-8; nhiều encoding có thể không dùng BOM.

## 23. Sơ đồ chọn cách ghi file đúng mục đích

```mermaid
flowchart TD
    A["Cần lưu dữ liệu gì?"] --> B{"Có cần byte-for-byte không?"}
    B -->|Không, chỉ text để đọc| C["Chọn encoding, newline, Out-File / Set-Content"]
    B -->|Có| D{"Nguồn dữ liệu là gì?"}
    D -->|Đã có byte[]| E["WriteAllBytes hoặc FileStream"]
    D -->|Native stdout| F{"PowerShell >= 7.4?"}
    F -->|Có| G["Redirect native stdout trực tiếp; tránh 2>&1 / xử lý text"]
    F -->|Không| H["Ưu tiên native --output hoặc API byte trực tiếp"]
    G --> I["Kiểm tra exit code + hash/kích thước"]
    H --> I
    E --> I
    C --> J["Kiểm tra BOM / encoding / newline nếu cần"]
```

Sơ đồ nhấn mạnh hai yếu tố: **nguồn dữ liệu** và **yêu cầu về byte**, thay vì chỉ hỏi đang chạy trên Windows hay Linux.

## 24. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tệp ZIP ghi bởi `native > file.zip` không giải nén được ở PowerShell cũ. | Stdout native bị xử lý thành văn bản, không giữ byte nguyên bản. | Dùng native `--output`/`-o`, API byte hoặc PowerShell 7.4+ với đường raw trực tiếp. |
| `Get-Process > file` tạo bảng text chứ không phải dữ liệu có cấu trúc. | `>` từ cmdlet được định dạng tương tự `Out-File`. | Dùng `Export-Csv`, `Export-Clixml` hoặc serializer thích hợp. |
| Cùng `'text' > file` nhưng file 5.1 và 7 có byte khác. | Encoding mặc định khác (UTF-16LE BOM vs UTF-8 no BOM). | Chọn encoding tường minh, kiểm tra BOM và newline. |
| `Out-File -Encoding utf8` cho BOM ở 5.1 nhưng không ở 7. | Giá trị `utf8` có ngữ nghĩa BOM khác theo phiên bản. | Dùng .NET `UTF8Encoding($false)` nếu yêu cầu UTF-8 no BOM nhất quán. |
| PowerShell 7.4 nhưng archive vẫn hỏng khi dùng `2>&1`. | Gộp stderr làm đường đi được xử lý như chuỗi. | Giữ stdout native riêng, ghi stderr riêng. |
| Chèn `ForEach-Object` vào native pipeline làm dữ liệu binary đổi. | Pipeline đi qua tầng xử lý đối tượng/text. | Giữ native→native byte pipeline phù hợp hoặc dùng công cụ copy byte. |
| Đổi `$OutputEncoding` nhưng tệp `Out-File` vẫn có encoding khác. | `$OutputEncoding` không quyết định encoding ghi file của `Out-File`. | Dùng `-Encoding` hoặc API ghi text/byte phù hợp. |
| Append vào tệp cũ khiến tiếng Việt bị lỗi. | Encoding của đoạn append khác encoding gốc. | Xác định encoding tệp và sử dụng nhất quán; tránh trộn nhiều kiểu. |
| `Get-Content -Raw` được hiểu là đọc byte. | `-Raw` thường chỉ gom dữ liệu **text** thành một chuỗi. | Dùng `ReadAllBytes` hoặc `-AsByteStream -Raw` trên bản hỗ trợ. |
| Native command trả mã lỗi nhưng vẫn có file đầu ra. | Tệp có thể đã được ghi một phần trước khi chương trình thất bại. | Kiểm tra `$LASTEXITCODE`, độ dài/hash, sử dụng file tạm nếu cần. |
| Log lỗi bị lẫn trong output CSV/JSON. | Gộp `2>&1` hoặc `*>` vào luồng dữ liệu. | Tách stdout dữ liệu, stderr log; quản lý exit status. |
| Script chạy tốt trong `pwsh` nhưng lỗi trong `powershell.exe`. | Hai tiến trình dùng phiên bản và quy tắc encoding khác nhau. | Kiểm tra `$PSVersionTable` và xác định engine yêu cầu. |

## 25. Tình huống ứng dụng: tải archive và lưu log đúng cách

Giả sử một hệ thống cần tải một archive nhị phân từ nguồn đáng tin cậy, giữ được thông báo lỗi và không làm thay đổi nội dung trong quá trình lưu.

### Phương án tương thích nhiều phiên bản

Để giảm phụ thuộc vào cơ chế redirection của PowerShell, chọn native tool **tự ghi tệp** nếu có:

```powershell
# Biến minh họa; chỉ chạy khi nguồn và đích đã được xác minh.
$uri = 'https://example.invalid/archive.zip'
$destination = Join-Path ([IO.Path]::GetTempPath()) 'example-archive.zip'

# Trên Windows, gọi rõ curl.exe để tránh alias ở Windows PowerShell 5.1.
& curl.exe --fail --show-error --silent --location `
    --output $destination $uri

$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Download failed with native exit code $code"
}
```

URL `example.invalid` là **địa chỉ không có tác dụng tải thật**, chỉ minh họa cách truyền tham số. Trong hệ thống thực tế, xác định URL hợp lệ, chống ghi đè, kiểm tra checksum/chữ ký và dọn file tạm theo quy trình có kiểm soát. Không nên chạy `Expand-Archive` trên nội dung chưa được xác minh.

### Phương án PowerShell 7.4+ khi công cụ phát byte trên stdout

```powershell
# MÔ HÌNH MINH HỌA — giả sử native tool phát byte trên stdout.
& native-producer --archive > .\archive.bin

$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Producer failed: $code"
}

Get-FileHash -LiteralPath .\archive.bin -Algorithm SHA256
```

Đây là nơi byte-preserving redirection của 7.4+ thực sự hữu ích. **Không** tự động thêm `2>&1` hay `| Out-File` vào giữa vì chúng có thể chuyển quy trình thành xử lý chuỗi.

### Không coi “tệp có tồn tại” là thành công

Một chương trình có thể tạo tệp rồi trả lỗi, xuất dữ liệu không đầy đủ hoặc trả một thông báo lỗi dạng HTML thay vì archive. Workflow an toàn cần kết hợp:

1. Kiểm tra **mã thoát** ngay sau native command.
2. Kiểm tra **độ dài và định dạng dữ liệu**.
3. So sánh **checksum** nếu có giá trị gốc đáng tin cậy.
4. Chỉ giải nén/xử lý sau khi xác minh nguồn và tính toàn vẹn.

## 26. Bài tập tự kiểm tra

### Bài 1 — Câu hỏi phiên bản

**Hỏi:** PowerShell 7.4 thay đổi điều gì đối với `native-command > output.bin`?

**Đáp án gợi ý:** PowerShell 7.4 bổ sung đường đi bảo toàn byte của stdout **native** khi chuyển hướng trực tiếp sang tệp. Điều này không biến mọi lệnh PowerShell dùng `>` thành ghi byte raw.

### Bài 2 — Cmdlet và native command

**Hỏi:** Vì sao `Get-Process > report.txt` vẫn có kết quả text trong PowerShell 7.4+?

**Đáp án gợi ý:** Vì nguồn là **đối tượng PowerShell**; cơ chế chuyển hướng cho cmdlet được định dạng tương đương `Out-File`, không phải stdout byte của chương trình native.

### Bài 3 — `2>&1` có làm mọi thứ tiện hơn không?

**Hỏi:** Bạn muốn lưu một luồng nén từ native stdout trong PowerShell 7.4+. Có nên dùng `native-tool 2>&1 > archive.gz` để chắc chắn lưu cả lỗi không?

**Đáp án gợi ý:** Không. Khi gộp stderr vào stdout, dữ liệu được xử lý như **chuỗi**, có thể mất tính toàn vẹn nhị phân. Giữ stdout raw riêng, stderr/log riêng, rồi kiểm tra mã thoát.

### Bài 4 — Encoding 5.1 và 7

**Hỏi:** `'ABC' > example.txt` thường có encoding gì khi dùng Windows PowerShell 5.1 so với PowerShell 7+?

**Đáp án gợi ý:** Windows PowerShell 5.1 thường ghi UTF-16LE có BOM; PowerShell 7+ thường ghi UTF-8 không BOM đối với văn bản.

### Bài 5 — `$OutputEncoding`

**Hỏi:** Đổi `$OutputEncoding` có bảo đảm `Out-File` ghi UTF-8 không BOM không?

**Đáp án gợi ý:** Không. `$OutputEncoding` chủ yếu tác động tới text gửi cho **stdin native**. Để kiểm soát tệp text, chỉ định `-Encoding` đúng phiên bản hoặc dùng `.NET UTF8Encoding($false)`.

### Bài 6 — Đọc byte

**Hỏi:** Đọc binary bằng `Get-Content -Raw` có bảo đảm trả chính xác byte gốc không?

**Đáp án gợi ý:** Không. `-Raw` thông thường vẫn đọc văn bản. Dùng `[IO.File]::ReadAllBytes(...)` trên mọi phiên bản hoặc `Get-Content -AsByteStream -Raw` khi PowerShell hỗ trợ.

### Bài 7 — Kiểm tra luồng native → native

**Hỏi:** Vì sao có thể không an toàn khi thêm `ForEach-Object { $_ }` giữa hai chương trình native đang truyền file ZIP qua pipe?

**Đáp án gợi ý:** Vì đoạn giữa đi qua pipeline **đối tượng/text** PowerShell, phá điều kiện của đường đi giữ nguyên byte native→native. Với binary, giữ đường byte trực tiếp hoặc dùng API/công cụ copy byte.

### Bài 8 — Append và encoding

**Hỏi:** Vì sao `>>` vào một file ban đầu tạo bởi chương trình khác có thể gây lỗi tiếng Việt?

**Đáp án gợi ý:** Encoding dùng cho đoạn append có thể khác encoding của phần nội dung đã tồn tại. Cần xác định encoding gốc và dùng phương thức append thống nhất, không mặc định `>>` tự nhận ra mọi trường hợp.

### Bài 9 — Ghi dữ liệu có byte `FF`

Cho mảng byte `[byte[]](0,10,255)`. **Hỏi:** Phương pháp nào đúng để lưu nguyên ba byte trên cả PowerShell 5.1 và 7?

**Đáp án gợi ý:**

```powershell
[byte[]] $raw = 0, 10, 255
[IO.File]::WriteAllBytes('.\bytes.bin', $raw)
```

Đây là ghi trực tiếp `byte[]`, không thông qua định dạng văn bản.

### Bài 10 — Mã thoát và tính toàn vẹn

**Hỏi:** Một native tool tạo `result.bin` nhưng trả `$LASTEXITCODE = 7`. Có nên báo “thành công” vì file đã xuất hiện không?

**Đáp án gợi ý:** Không. Cần báo lỗi, kiểm tra nội dung có bị ghi dở, đối chiếu checksum và chỉ sử dụng file sau khi xác minh hợp lệ.

## 27. Tài liệu tham khảo chính thức

Các tài liệu sau của Microsoft Learn là nguồn đối chiếu cho những khác biệt phiên bản quan trọng:

- [about_Redirection — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection?view=powershell-7.5): stream, toán tử chuyển hướng, thay đổi native byte preservation từ 7.4, ngoại lệ khi ghép stderr và stdout.
- [about_Character_Encoding — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-7.5): mặc định encoding của Windows PowerShell và PowerShell 7, BOM, `Out-File`, `>>`, `$OutputEncoding`.
- [about_Pipelines — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines?view=powershell-7.5): mô hình pipeline đối tượng và đường đi native byte.
- [Out-File — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/out-file?view=powershell-7.5): tham số `-Encoding`, `-Width`, `-Append` và mục tiêu ghi văn bản.
- [What's New in PowerShell 7.4](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/what-s-new-in-powershell-74): tính năng native byte pipeline được đưa vào chính thức.

Nếu đang dùng một phiên bản mới hoặc môi trường có tính năng thử nghiệm, hãy kiểm tra trang tài liệu của **chính phiên bản đó** và thử nghiệm với byte mẫu thay vì suy ra kết quả từ phiên bản khác.

## 28. Ghi nhớ

- **PowerShell không luôn là một đường ống byte:** pipeline giữa cmdlet truyền đối tượng; `Out-File` và `>` từ cmdlet tạo văn bản đã được định dạng.
- **Windows PowerShell 5.1** thường ghi text bằng **UTF-16LE có BOM** với `Out-File`/`>`; **PowerShell 7+** mặc định **UTF-8 không BOM** cho text.
- **Từ PowerShell 7.4**, stdout của **chương trình native** có thể được chuyển trực tiếp sang tệp hoặc stdin native **mà vẫn giữ byte** trong những cấu trúc được hỗ trợ.
- **Không áp dụng bảo đảm raw byte** khi có bước biến dữ liệu thành text/đối tượng, đặc biệt **trộn native stderr vào stdout bằng `2>&1`**.
- **`$OutputEncoding` khác encoding của `Out-File`**, và `Get-Content -Raw` không đồng nghĩa đọc byte.
- **`ReadAllBytes`/`WriteAllBytes` là lối đi rõ ràng để thao tác byte** trên cả Windows PowerShell 5.1 và PowerShell 7; dùng `FileStream` với dữ liệu lớn.
- **Mã thoát, kích thước, checksum và encoding** là những phép kiểm tra khác nhau; không xem “đã tạo tệp” là đủ để xác nhận thành công.

Hiểu đúng ranh giới giữa **text, object và byte**, cũng như mốc thay đổi của PowerShell, giúp bạn viết các script chuyển hướng luồng và pipeline chính xác, an toàn, có thể kiểm chứng trên Windows, Linux và macOS.
