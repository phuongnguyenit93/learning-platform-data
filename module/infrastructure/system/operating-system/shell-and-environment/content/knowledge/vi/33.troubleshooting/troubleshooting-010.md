# Chẩn đoán lỗi mã hóa, xuống dòng hoặc dấu nháy

Một script Bash chạy được trên Linux nhưng sau khi checkout trên Windows rồi đưa lại vào container thì báo `/usr/bin/env: 'bash\r': No such file or directory`. Một file CSV tiếng Việt mở trong editor bình thường nhưng PowerShell xuất ra ký tự `Tiáº¿ng Viá»‡t`. Một đối số là đường dẫn `"Báo cáo Q4.csv"` hoạt động khi chạy tay nhưng bị tách làm hai trong CI. Ba lỗi nhìn giống “shell bị hỏng”, nhưng có ba nguyên nhân khác nhau: **byte xuống dòng**, **chuỗi byte bị giải mã sai** và **dữ liệu bị parser hiểu thành cú pháp**.

Không nên sửa các lỗi ấy chỉ bằng cách thử thêm dấu nháy, gọi `chcp 65001`, dùng `dos2unix` cho cả thư mục hoặc chuyển tất cả file sang UTF-8. Nếu chưa biết dữ liệu thay đổi ở tầng nào, việc sửa có thể làm mất byte, che nguyên nhân hoặc tạo lỗi mới ở chương trình khác.

Bài thuộc chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Bài áp dụng kiến thức về shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, exit code, script và khác biệt giữa Bash, POSIX `sh`, PowerShell và CMD để xây quy trình phân loại, tái hiện, đo và sửa **lỗi mã hóa, xuống dòng hoặc dấu nháy** trên Linux, Windows, macOS, SSH, CI và containers.

> **Phạm vi an toàn:** các lệnh kiểm tra trong bài chỉ đọc hoặc thao tác với dữ liệu thử nghiệm do bạn sở hữu, trừ khi được ghi rõ là bước chuyển đổi tạo file mới. Không chuyển mã hàng loạt, không chạy `sed -i` trên file production, không thay code page/locale toàn máy và không bật logging argv/environment chứa bí mật. Trước khi chuyển đổi file gốc, phải có bản sao và hiểu format/encoding được yêu cầu.

## 1. Tách sáu tầng thay vì gọi tất cả là “lỗi ký tự”

```mermaid
flowchart TD
    A["Byte của file / stdin"] --> B["Decoder: bytes → text"]
    B --> C["Shell parser: quoting / expansion"]
    C --> D["argv, environment và process API"]
    D --> E["Native tool / ứng dụng"]
    E --> F["Encoder: stdout, stderr, file"]
    F --> G["Terminal/editor/consumer giải mã và hiển thị"]
```

Các lỗi có thể được đưa vào những nhóm khác nhau:

| Tầng | Dấu hiệu thường thấy | Bằng chứng cần lấy |
| --- | --- | --- |
| **File bytes** | BOM, CRLF, byte `00`, file sai định dạng. | Hex dump nhỏ, checksum, độ dài. |
| **Decoding** | `�`, mojibake, lỗi invalid UTF-8. | Encoding nguồn/decoder, strict decode. |
| **Shell parsing** | Dấu nháy không đóng, variable bị mở rộng, quá nhiều arguments. | Shell thực, script bytes, trường hợp tối giản. |
| **Process invocation** | Đối số rỗng mất, đường dẫn có dấu cách bị tách, Windows quoting khác POSIX. | Child ghi nhận argv theo cách an toàn. |
| **Serialization/output** | CSV/JSON bị thêm BOM, newline hoặc re-encode. | Byte file xuất, exit code, contract consumer. |
| **Display** | Ký tự trên terminal sai nhưng dữ liệu byte đúng. | Đọc lại file bằng decoder độc lập, font/code page. |

**Nguyên tắc cốt lõi:** một chuỗi nhìn đúng trên màn hình không chứng minh bytes đúng; bytes đúng không chứng minh shell đã truyền đúng argv; argv đúng không chứng minh chương trình đích hiểu option hay file format đúng.

## 2. Trước khi sửa, ghi lại mẫu tái hiện

Thu thập tối thiểu:

1. File hoặc chuỗi lỗi xuất phát ở đâu: checkout Git, upload, file Windows, log, SSH, pipe hay clipboard?
2. Shell/interpreter nào chạy: Bash, POSIX `sh`, PowerShell 5.1/7+, CMD, Python hay một tool native?
3. Cách gọi thực: trực tiếp, qua `sh -c`, `bash -c`, `pwsh -Command`, `cmd /c`, SSH hay scheduler?
4. OS, phiên bản shell, working directory, locale/code page.
5. **Triệu chứng nguyên văn và exit code**, không chỉ ảnh chụp terminal.
6. Ba ký tự/byte xung quanh điểm lỗi, gồm BOM, `0D`, `0A`, `00` khi liên quan.
7. Đường đi của text qua những decoder/encoder trung gian.
8. Một input nhỏ **không chứa secrets** có thể tái hiện lỗi.

Khi báo cáo, ghi **phần tử của môi trường có tác động**, không dump toàn bộ `env`, `$env:*`, argv hay file chứa token.

## 3. Ba khái niệm phải phân biệt: ký tự, code point và byte

Unicode mô tả các ký tự/code points và những quy tắc liên quan; UTF-8, UTF-16 là **cách mã hóa** chúng thành bytes.

Ví dụ tiếng Việt:

```text
Text:             Tiếng Việt
UTF-8:            một chuỗi byte có độ dài lớn hơn số ký tự hiển thị
UTF-16LE:         chuỗi byte khác, nhiều chữ cái thường có 2 byte/code unit
```

Số lượng *ký tự hiển thị*, Unicode code points, UTF-16 code units và bytes **không nhất thiết bằng nhau**. Dấu thanh có thể nằm trong một code point có dấu hoặc thành base letter + combining mark.

### 3.1. Mojibake là gì?

*Mojibake* là text sai do **đọc đúng bytes bằng sai encoding**, hoặc do chuỗi đã bị chuyển mã không đúng ở một bước.

Một ví dụ quen thuộc:

```text
Mong đợi: Tiếng Việt
Nhìn thấy: Tiáº¿ng Viá»‡t
```

Dạng sai cụ thể tùy bảng mã, decoder và số lần chuyển đổi. Không thể kết luận chỉ từ một chuỗi hiển thị rằng nguồn chắc chắn dùng Windows-1252 hay ISO-8859-1.

### 3.2. Ký tự thay thế `�`

Dấu `�` (U+FFFD) có thể cho biết decoder đã gặp byte sequence không hợp lệ và chọn thay thế. **Sau khi thay bằng U+FFFD, bytes gốc có thể đã mất** nếu không còn file/stream nguồn.

Đừng cố “sửa” chuỗi đã bị thay ký tự bằng thao tác replace mù quáng. Quay lại **nguồn byte ban đầu** nếu có.

### 3.3. Font khác encoding

Nếu editor và byte inspector xác minh dữ liệu Unicode đúng nhưng terminal hiển thị ô vuông/tofu, có thể font không có glyph hoặc terminal render không hỗ trợ. Chỉnh terminal/font có thể giải quyết **display layer**, trong khi đổi encoding của file lại làm hỏng dữ liệu.

## 4. Những encoding thường gặp

| Encoding | Đặc tính | Điều dễ nhầm |
| --- | --- | --- |
| UTF-8 | Độ dài biến thiên, tương thích ASCII cho ký tự ASCII. | Không phải mọi file không BOM đều là UTF-8. |
| UTF-8 with BOM | Thường bắt đầu `EF BB BF`. | BOM có thể phá Unix shebang và header protocol. |
| UTF-16LE | Thường dùng 2 byte/code unit cho BMP; có thể có BOM `FF FE`. | Nhiều bytes `00`, không phù hợp nhiều Unix text tools. |
| UTF-16BE | Thứ tự byte ngược với LE, BOM có thể là `FE FF`. | Nhầm endian tạo text rác. |
| Windows legacy code pages | CP1252, CP1258 và nhiều code pages khác. | Phụ thuộc locale/hệ; không dùng UTF-8 decoder bừa. |
| OEM console code pages | Quy tắc Windows console/app cũ. | Không đồng nhất với ANSI code page hay PowerShell file encoding. |
| ASCII | 7-bit cơ bản. | Không biểu diễn trực tiếp nhiều chữ tiếng Việt. |
| Binary | Bytes không nhất thiết là text. | Không được chuyển mã tự động như file text. |

**BOM là dấu hiệu mạnh khi có mặt**, nhưng BOM vắng mặt không chỉ rõ encoding. Nội dung thuần ASCII có thể trông giống nhau dưới nhiều encoding.

## 5. Dùng hex để xem byte chứ không đoán bằng mắt

Các ký tự control quan trọng:

```text
LF       0A
CR       0D
CRLF     0D 0A
NUL      00
TAB      09
UTF-8 BOM EF BB BF
UTF-16LE BOM FF FE
UTF-16BE BOM FE FF
```

Khi báo lỗi, một đoạn hex vài chục byte đầu và quanh vị trí hỏng thường giúp hơn ảnh màn hình.

### 5.1. Linux/macOS: đọc byte với `od`

Trong Unix-like environment có `od`:

```sh
# Chỉ đọc tối đa 64 byte đầu của file bạn sở hữu.
od -An -tx1 -N 64 -- "./sample.txt"
```

`--` được nhiều bản `od` hỗ trợ nhưng **không phải mọi implementation**. Nếu BSD/macOS hoặc BusyBox báo option không hợp lệ, dùng đường dẫn bắt đầu `./` và kiểm tra help của `od` trên hệ đó:

```sh
od -An -tx1 -N 64 ./sample.txt
```

### 5.2. `xxd`, `hexdump` và `file` là công cụ tùy môi trường

```sh
# Nếu có các utility này:
xxd -l 64 ./sample.txt
file ./sample.txt
```

`xxd` có thể chưa được cài. `file` **suy đoán** type/encoding từ signatures và heuristics, không phải bằng chứng tuyệt đối.

### 5.3. PowerShell 7: xem file bằng bytes

```powershell
# Chỉ đọc file cụ thể, không thay nội dung.
$path = './sample.txt'
$bytes = [System.IO.File]::ReadAllBytes(
    (Resolve-Path -LiteralPath $path -ErrorAction Stop).ProviderPath
)
$prefix = $bytes | Select-Object -First 64
($prefix | ForEach-Object { $_.ToString('X2') }) -join ' '
```

Đây là cách **đọc byte** qua .NET, không qua `Get-Content` text decoder. Với file rất lớn, `ReadAllBytes` nạp toàn file vào memory; trong production nên dùng `FileStream` đọc **một lượng giới hạn**.

### 5.4. `Format-Hex` và compatibility

Trên nhiều bản PowerShell:

```powershell
Format-Hex -Path './sample.txt'
```

Lệnh có thể hiển thị bytes, nhưng tham số/behavior và volume output phụ thuộc version. Khi cần kiểm tra chính xác 64 byte đầu, dùng `FileStream` có giới hạn hoặc API byte phù hợp thay vì dump toàn file chứa secrets.

## 6. Phân biệt BOM với các byte đầu hợp lệ

Một script Unix có shebang chuẩn bắt đầu bằng:

```text
23 21
 #  !
```

Một script UTF-8 BOM bắt đầu:

```text
EF BB BF 23 21
         #  !
```

Trong nhiều Unix kernel/shebang implementations, dấu `#!` cần nằm **ở ngay hai byte đầu**. BOM khiến kernel không nhận shebang như mong đợi.

### 6.1. Vì sao PowerShell file có BOM lại từng phổ biến?

Windows PowerShell 5.1 có các khác biệt so với PowerShell 7 về cách nhận diện file source encoding khi không có BOM. File script chứa Unicode non-ASCII từng thường được lưu UTF-8 BOM để legacy engine đọc đúng.

PowerShell 7+ thường dùng UTF-8 không BOM làm mặc định cho nhiều text operations. Một `.ps1` vừa muốn shebang Unix vừa muốn legacy PowerShell 5.1 có thể gặp **xung đột yêu cầu encoding**; cần chọn baseline/runtime hoặc build format riêng.

### 6.2. BOM ở đầu CSV/JSON

Một consumer đọc file CSV có thể coi BOM là metadata hoặc vô tình đưa U+FEFF vào tên cột đầu tiên; JSON/protocol có những quy tắc khác. Không xóa BOM hàng loạt khi chưa biết consumer contract.

## 7. CR, LF, CRLF và cách nhìn bằng hex

Một dòng text:

```text
name=value
```

có thể có terminator:

```text
Unix style:    6E 61 6D 65 3D 76 61 6C 75 65 0A
Windows style: 6E 61 6D 65 3D 76 61 6C 75 65 0D 0A
Legacy CR:     6E 61 6D 65 3D 76 61 6C 75 65 0D
```

Nhiều editor hiển thị ba loại giống nhau. Shell, interpreter, parser và protocol lại có thể xử lý khác.

### 7.1. Text line endings không là “ký tự hiển thị bình thường”

CR thường đưa cursor về đầu dòng trong terminal semantics, LF xuống dòng. Chuỗi có CR đơn lẻ có thể làm output **trông như bị ghi đè**, đặc biệt progress updates.

Không suy có lỗi file chỉ vì terminal output chứa CR; các chương trình progress bar có thể cố ý dùng `\r`.

### 7.2. Newline cuối file

Một file text có thể kết thúc bằng `0A`, `0D 0A` hoặc không có newline cuối. Điều này ảnh hưởng `read`, CSV line readers, diff/Git warnings và shell scripts.

Ví dụ POSIX shell đọc file dòng cuối không có newline:

```sh
# Ví dụ pattern đọc dòng: giữ cả dòng cuối khi EOF đến giữa dòng.
while IFS= read -r line || [ -n "$line" ]; do
    printf 'line=%s\n' "$line"
done < ./sample.txt
```

Pattern này dùng với file text hợp lệ; NUL bytes hoặc record format đặc biệt cần cách xử lý khác.

## 8. Lỗi `/usr/bin/env: 'bash\r'` hoặc `bad interpreter`

Một script có dòng:

```sh
#!/usr/bin/env bash
```

nhưng file được lưu CRLF. Byte cuối dòng shebang là:

```text
... 62 61 73 68 0D 0A
             b  a  s  h CR LF
```

Trên nhiều Linux systems, kernel đưa `bash\r` làm tên interpreter argument cho `/usr/bin/env`, dẫn tới lỗi kiểu:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

### 8.1. Chẩn đoán đúng trình tự

1. Kiểm tra **bytes dòng đầu** với hex, không chỉ xem ký tự trong editor.
2. Xác minh có BOM trước `#!` không.
3. Kiểm tra interpreter path thật tồn tại trên OS/container.
4. Xác minh file có execute permission nếu gọi `./script.sh`.
5. Phân biệt `./script.sh` với `bash script.sh`: cách sau đã chọn Bash tường minh và **không dùng shebang để chọn interpreter**.
6. Sau khi xác định đúng nguyên nhân, chuyển file text script sang LF theo policy repository.

### 8.2. `bash script.sh` có thể chạy dù `./script.sh` lỗi

Điều này là bằng chứng có ích: Bash được gọi trực tiếp sẽ đọc nội dung file, bỏ qua dòng bắt đầu `#!` như comment syntax của Bash, nên một lỗi chỉ thuộc **shebang interpreter lookup** có thể không xảy ra.

Nhưng **CRLF ở các dòng khác vẫn có thể phá shell syntax**, vì Bash không tự strip mọi `\r` theo cách một text editor làm. Đừng kết luận file đã an toàn chỉ vì `bash script.sh` chạy được một phần.

### 8.3. Không sửa bằng `chmod 777`

Nếu lỗi là `bash\r`, cấp quyền rộng thêm không thay đổi bytes. Phải sửa **line endings**, không cấp quyền root hay tắt security controls.

## 9. CRLF có thể làm hỏng lệnh Bash/POSIX shell

Trong POSIX-like shell, CR có thể là ký tự thật của token nếu không được xử lý bởi interpreter. Vì vậy:

```text
echo ok<CR><LF>
```

không hoàn toàn đồng nghĩa `echo ok<LF>` trong mọi parser.

Các triệu chứng:

- `$'\r': command not found` trong Bash.
- `syntax error near unexpected token` ở vị trí nhìn như bình thường.
- Biến chứa `\r`, làm so sánh sai.
- Tên file có `\r` ở cuối khiến `open()` báo không tồn tại.
- Here-document terminator không khớp.

### 9.1. `cat -v` có giới hạn

```sh
# Nếu utility có:
cat -v ./sample.sh
```

Một số tools hiển thị CR như `^M`, nhưng `cat -v` không là Unicode/encoding validator; nó có thể làm non-ASCII trông sai. **Hex bytes và test parser** mới giúp xác định vị trí CR.

### 9.2. Here-document và CRLF

Shell yêu cầu delimiter kết thúc khớp chính xác theo rules của nó. Dấu `\r`, khoảng trắng hoặc tab thừa ở delimiter có thể làm shell đọc hết file rồi báo here-document chưa kết thúc.

```sh
cat <<'END'
Dòng dữ liệu không mở rộng $HOME
END
```

Ở ví dụ, chữ `END` đóng phải đúng token được parser mong đợi. Không đặt khoảng trắng ở cuối dòng đóng. `<<'END'` giúp **không mở rộng biến/command substitution trong phần thân**, nhưng không “tẩy” CR hoặc sửa byte của delimiter.

## 10. CRLF không luôn là lỗi

- Nhiều Windows tools dùng CRLF chuẩn.
- HTTP/SMTP có các yêu cầu riêng về CRLF trong protocol.
- Một file CSV thuộc hệ legacy có thể cần CRLF.
- Một Unix script có shebang thường nên dùng LF.
- Một binary protocol có thể chứa `0D 0A` như dữ liệu.

**Không chạy `dos2unix` lên toàn bộ repository** khi chưa biết loại file. Chuyển newline của dữ liệu/protocol hoặc binary có thể làm checksum sai hay hỏng file.

### 10.1. Định nghĩa chính sách theo loại file

Ví dụ một repository có thể chọn:

```text
*.sh       UTF-8 no BOM + LF
*.ps1      UTF-8 no BOM + LF khi baseline PowerShell 7+
*.cmd      theo encoding/newline đã test cho Windows CLI
*.csv      theo hợp đồng consumer
*.bin      byte preserving
```

Các quy tắc này nên được thể hiện qua `.gitattributes`, editor configuration, lint và CI khi tổ chức yêu cầu; **không tự sửa policy repository** ngoài phạm vi được cấp.

## 11. PowerShell: `Get-Content` đã giải mã dữ liệu

```powershell
Get-Content -LiteralPath './sample.txt'
```

Lệnh thường trả về **các object string theo dòng**, sau khi file bytes được decoder xử lý. Khi ấy bạn không còn đang nhìn raw bytes; newline separators có thể đã bị tách khỏi strings.

```powershell
Get-Content -LiteralPath './sample.txt' -Raw -Encoding UTF8
```

`-Raw` lấy nội dung thành một string (có thể giữ các newline text theo behavior), nhưng vẫn phải **giải mã theo encoding**. Nếu file sai encoding, đọc Raw vẫn có thể thành mojibake.

### 11.1. PowerShell 7 và Windows PowerShell 5.1 khác defaults

- PowerShell 7+ thường dùng UTF-8 không BOM cho nhiều file text operations.
- Windows PowerShell 5.1 có các mặc định khác nhau giữa `Out-File`, redirect `>`, `Set-Content`, `Add-Content` và các cmdlets.
- `-Encoding UTF8` khi **ghi** bằng Windows PowerShell 5.1 có thể tạo BOM, trong khi PowerShell 7 có options không BOM.
- `-AsByteStream` của nhiều cmdlets có trong PowerShell 7, không mặc định cùng syntax trong 5.1.

Không dùng một lời khuyên kiểu “thêm `-Encoding UTF8` ở mọi chỗ” mà không biết engine/version và hợp đồng file.

### 11.2. `Out-File` vs `Set-Content` vs redirection

Trong Windows PowerShell 5.1, `>` thường tạo UTF-16LE do liên quan `Out-File` semantics; từ PowerShell 7 có mặc định khác. PowerShell 7.4+ còn có những thay đổi liên quan redirection của native stdout để bảo toàn bytes trong các tình huống hỗ trợ.

Vì vậy **một câu lệnh `native-tool > output.bin` không được giả định byte-preserving trên mọi phiên bản PowerShell**.

## 12. PowerShell: đọc/ghi text với encoding tường minh

Khi nguồn **đã được xác minh** là UTF-8, có thể dùng decoder strict để không âm thầm thay bytes hỏng:

```powershell
$path = (Resolve-Path -LiteralPath './sample.txt' -ErrorAction Stop).ProviderPath
$bytes = [System.IO.File]::ReadAllBytes($path)
$utf8Strict = [System.Text.UTF8Encoding]::new($false, $true)

try {
    $text = $utf8Strict.GetString($bytes)
    "Valid UTF-8; decoded UTF-16 code units: $($text.Length)"
}
catch [System.Text.DecoderFallbackException] {
    "Invalid UTF-8 input; inspect source bytes before converting."
}
```

Ví dụ **chỉ đọc** file và không ghi nội dung ra log.

### 12.1. Strict UTF-8 không chứng minh định dạng file

Một file ASCII-only hoặc binary có bytes hợp lệ tình cờ có thể decode dưới UTF-8 mà không lỗi. Strict decode chỉ cho biết **byte sequence hợp lệ**, không cho biết dữ liệu có đúng JSON/CSV/source text hay không.

### 12.2. BOM sau decoding

UTF-8 BOM có thể xuất hiện thành U+FEFF nếu bạn giải mã raw bytes trực tiếp với UTF8Encoding như trên; API đọc text cấp cao có thể có xử lý BOM riêng. Đừng so sánh text mà quên kiểm tra first bytes.

### 12.3. Ví dụ tạo output mới (không ghi đè nguồn)

Sau khi xác nhận nguồn hợp lệ, một workflow thử nghiệm có thể ghi **file đích mới** bằng .NET encoding explicit, trong thư mục do bạn sở hữu:

```powershell
# Chỉ dùng trong workspace thử của bạn, không chạy mặc định.
# $dest = Join-Path $HOME 'utf8-demo-output.txt'
# $utf8NoBom = [System.Text.UTF8Encoding]::new($false, $true)
# [System.IO.File]::WriteAllText($dest, $text, $utf8NoBom)
```

`WriteAllText` **ghi đè file đích nếu đã tồn tại**. Trong bài toán thật, chọn tên file mới, backup, kiểm tra quyền và thao tác atomic replace khi cần.

## 13. Windows code page và terminal: ba chuyện không đồng nhất

Trong môi trường Windows cổ điển, có thể gặp:

- Windows ANSI code page trong các APIs/tools legacy.
- Console input/output code pages.
- Text file encoding.
- Encoding mà PowerShell dùng để nhận hoặc gửi bytes tới native processes.
- Font/terminal rendering.

### 13.1. `chcp` nói gì?

Trong CMD hoặc console Windows phù hợp:

```bat
chcp
```

Nó báo active console code page trong ngữ cảnh hỗ trợ. `chcp 65001` có thể thay console code page **cho phiên phù hợp**, nhưng không làm file CP1258/UTF-16 trên đĩa trở thành UTF-8 và không ép mọi ứng dụng native xuất UTF-8.

**Không tự chạy `chcp 65001` như biện pháp chữa bách bệnh**, nhất là script production có tool legacy.

### 13.2. `[Console]::OutputEncoding` trong PowerShell

```powershell
[Console]::InputEncoding
[Console]::OutputEncoding
$OutputEncoding
```

- `[Console]::OutputEncoding` mô tả encoding liên quan console output theo .NET/runtime context.
- `$OutputEncoding` ảnh hưởng cách PowerShell gửi text tới native commands qua pipeline trong các phiên bản/điều kiện tương ứng.
- Hai giá trị không nhất thiết là cùng một thứ, và không quyết định **encoding của file nguồn**.

Trong Windows PowerShell 5.1, `$OutputEncoding` mặc định có lịch sử gây mất non-ASCII khi pipe text sang native program; PowerShell 7 có defaults khác. Xác minh version và test exact pipe thay vì chỉ thay cả hai biến.

### 13.3. Terminal đúng nhưng file sai

Một ứng dụng có thể in Unicode đúng ra terminal nhưng ghi file theo legacy encoding, hoặc ngược lại. So sánh bytes **file xuất** với stdout bytes và consumer decoder, không chỉ xem ảnh terminal.

## 14. Locale trên Linux/macOS ảnh hưởng decoding và native tools

Các biến thường liên quan:

```sh
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
```

Trong môi trường phù hợp:

```sh
locale
```

`locale` có thể cho biết locale categories hiện có, nhưng output có thể chứa môi trường tùy máy. Cần hạn chế log nếu path/locale values nhạy cảm.

### 14.1. Không đồng nhất locale với file encoding

Nếu một file bytes UTF-8, thay `LANG` của process không đổi bytes file. Nhưng native utility có thể chọn decoder, collation, character classification hoặc output encoding theo locale.

### 14.2. `LC_ALL=C` không có nghĩa UTF-8

`C` locale lịch sử có đặc điểm ASCII/byte-oriented. Một số runtime cung cấp `C.UTF-8`, nhưng không nên giả định hệ nào cũng có. Trong container tối giản, locales có thể không được cài.

Khi gặp lỗi Unicode trên Linux CI, kiểm tra **locale thực và tool contract**, không chỉ copy `export LC_ALL=en_US.UTF-8` từ laptop khi locale ấy chưa tồn tại.

## 15. Đọc stderr/pipe không có nghĩa đang đọc cùng encoding

Một process native có thể ghi stdout và stderr bằng những cơ chế khác nhau:

```text
Native tool
    stdout: file text/data stream
    stderr: diagnostics, có thể theo locale/code page
```

Chương trình khác thu hai streams, dùng decoder tùy version/runtime, rồi hiển thị trong log web.

### 15.1. Dùng exit status cùng với bytes

Có trường hợp log chứa ký tự sai chỉ ở stderr nhưng artifact stdout vẫn đúng, hoặc tool xuất JSON đúng nhưng hiển thị warnings sai.

Luôn ghi nhận **exit code** và kiểm tra **đúng stream** gây lỗi. Đừng ghép `2>&1` ngay từ đầu rồi mất khả năng phân biệt nguồn dữ liệu nếu chẩn đoán cần tách.

### 15.2. Pipe có thể làm mất ranh giới record

Một utility in nhiều dòng không tự tạo JSON records hay CSV rows đã được escape. Newline trong dữ liệu có thể là một phần field hợp lệ của CSV/JSON string, không phải dấu kết thúc record.

### 15.3. Không dùng `Format-Table` như serializer

Trong PowerShell:

```powershell
Get-ChildItem | Select-Object Name, Length
```

trả objects; còn `Format-Table` tạo formatting output cho con người. Truyền text hiển thị ấy sang một parser tự viết thường dễ lỗi do width, wrapping, locale và newline.

## 16. Quoting không phải encoding

Dấu nháy điều khiển **parser xử lý chuỗi lệnh**, không quy định chuỗi này phải được mã hóa thành UTF-8 hay UTF-16.

Ví dụ:

```bash
printf '%s\n' "Báo cáo Q4.csv"
```

Dấu `"` giữ khoảng trắng trong một argument của Bash, nhưng bytes/encoding gửi ra stdout còn phụ thuộc executable, môi trường và terminal.

Ngược lại, nếu input đã bị giải mã sai thành `Bá»‹`, thêm dấu nháy không khôi phục chữ gốc.

### 16.1. Hai nhóm lỗi biểu hiện gần nhau

| Dấu hiệu | Khả năng cần thử |
| --- | --- |
| Tên file có dấu cách bị xem thành hai arguments. | Word splitting/quoting hoặc native argument passing. |
| Tên file nguyên một argument nhưng ký tự Việt sai. | Encoding/decoder/normalization. |
| Báo `unexpected EOF while looking for matching quote`. | Quote bị mở mà không đóng hoặc bị parse qua nhiều shell. |
| File tên đúng nhưng có CR ở cuối. | Line ending/record parsing. |
| Command có `&` bị chạy thêm lệnh. | Meta-character chưa escape trong parser shell tương ứng. |
| Text chứa backslash bị thay. | Escape interpretation và JSON/PowerShell/CMD rules khác nhau. |

Không sửa theo triệu chứng bằng một thay đổi tổng hợp; trước tiên xác định **dữ liệu đổi ở tầng nào**.

## 17. POSIX/Bash: dấu nháy đơn, dấu nháy kép, không quote

Với shell kiểu POSIX:

| Biểu thức | Quy tắc quan trọng |
| --- | --- |
| `'literal $HOME *'` | Hầu hết ký tự được giữ literal; không thể chèn trực tiếp dấu `'` vào cặp single quotes. |
| `"$HOME"` | Có expansion biến, nhưng kết quả được giữ trong một argument khi phù hợp. |
| `$HOME` không quote | Có thể xảy ra word splitting và pathname expansion theo shell rules. |
| `\ ` | Escape một dấu cách trong parsing context tương ứng. |
| `"$@"` | Mở rộng mỗi positional parameter thành **một argument riêng**, kể cả khoảng trắng/chuỗi rỗng. |
| `"$*"` | Gộp positional parameters thành một chuỗi theo semantics của shell và `IFS`. |

### 17.1. Quote một tên file có khoảng trắng

```bash
file='Báo cáo Q4.csv'
printf 'one argument: <%s>\n' "$file"
```

Nếu bỏ quote:

```bash
# KHÔNG dùng làm pattern an toàn:
# some-tool $file
```

Bash có thể chia theo `IFS` và tiếp tục glob. File path có dấu cách trở thành nhiều arguments.

### 17.2. Giữ dấu `$` literal

```bash
printf '%s\n' 'price=$5'
printf '%s\n' "HOME is $HOME"
```

Single quotes giữ `$5` như text. Double quotes cho phép variable expansion. Dấu quote **không nằm trong argv** sau khi shell bỏ phần cú pháp quotes, trừ khi bạn chủ động truyền ký tự quote dưới dạng dữ liệu.

### 17.3. Dấu nháy đơn bên trong single-quoted string

Một kỹ thuật trong POSIX shell:

```sh
printf '%s\n' 'It'"'"'s a file'
```

Ba đoạn quoted được **nối thành một argument** sau parsing. Đoạn thứ hai `"'"` tạo một ký tự apostrophe literal.

Điều này dùng để hiểu quoting, không phải yêu cầu tự nối hàng nghìn string khi nhận input: tốt nhất giữ input trong biến và truyền `"$value"`.

## 18. Bash: argument array và `"$@"` để tránh ghép command text

Khi muốn truyền nhiều arguments tới một executable:

```bash
#!/usr/bin/env bash

args=(
    --input
    'Báo cáo Q4.csv'
    --label
    'giá trị chứa & và $'
)

printf 'argument count=%s\n' "${#args[@]}"
printf 'arg=<%s>\n' "${args[@]}"
```

Mẫu chỉ **in các giá trị thử**, không gọi executable khác.

### 18.1. Gọi executable bằng một mảng

```bash
# Chỉ khi command path đã đáng tin và tồn tại:
# "/trusted/bin/report-tool" "${args[@]}"
```

Mỗi phần tử array tương ứng một argument (với Bash), không cần ghép thành string rồi `eval`.

### 18.2. `"$@"` dùng cho wrapper

```sh
#!/bin/sh
# Wrapper minh họa: thay shell bằng command do caller đã chọn.
# CHỈ dùng nếu executable và arguments được caller đáng tin kiểm soát.
# exec "$@"
```

`"$@"` giữ ranh giới arguments; `"$*"` hoặc `$@` không quote có thể làm mất ranh giới. Nhưng `exec "$@"` **không xác minh executable**; không dùng với lệnh do user không tin cậy tùy ý chọn.

### 18.3. Thứ tự expansions quan trọng

Một chuỗi có `$`, `*`, `?`, khoảng trắng và backslashes có thể đi qua expansions khác nhau nếu không quote. Không tự "escape" bằng cách prepend `\` vào mọi ký tự sau khi đã có dữ liệu trong biến; dùng các arguments tách phần tử.

## 19. Bash `printf` và `echo`: dùng đúng khi muốn biết byte

`echo` không được thống nhất hoàn toàn giữa shells về các trường hợp như `-n` và escape `\c`/`\n`.

Để tạo output thử và kiểm soát newline:

```sh
printf '%s\n' 'a\b' 'c d'
printf '%s' 'no trailing newline'
```

`printf` vẫn có **format string**, nên format cố định như `'%s\n'` là an toàn hơn khi input tùy ý.

### 19.1. Không dùng user data làm format string

Sai:

```sh
# Không áp dụng với input chưa tin cậy:
# printf "$user_input"
```

Trong đó `%` hoặc `\` có thể được diễn giải như format/escape tùy implementation. Đúng:

```sh
printf '%s\n' "$user_input"
```

### 19.2. `%q` của Bash là phép hiển thị escape, không phải dữ liệu gốc

Bash có:

```bash
printf '%q\n' 'a b'
```

Nó tạo chuỗi có thể dùng để nhìn escape theo Bash semantics trong nhiều trường hợp; **không phải byte dump**, không phải escape format portable cho CMD/PowerShell/JSON và có thể đưa dạng đặc thù Bash.

## 20. Here-document: delimiter, expansion và indentation

Một here-document có parser riêng:

```sh
cat <<'DATA'
Path: $HOME
Literal: `cmd`
DATA
```

Quote delimiter `DATA` làm phần thân không bị shell mở rộng biến và command substitution theo quy tắc POSIX shells. Không quote delimiter thì expansion có thể xảy ra.

### 20.1. Hai dạng dễ nhầm

```sh
cat <<EOF
The home is $HOME
EOF
```

và:

```sh
cat <<'EOF'
The home is $HOME
EOF
```

Đầu tiên mở rộng `$HOME` (khi shell chạy); thứ hai giữ literal. **Không thử với nội dung chứa mã không tin cậy** nếu expansion có thể thực thi command substitution.

### 20.2. Delimiter phải khớp

Lỗi thường gặp:

- Thiếu marker đóng.
- Có khoảng trắng/CR ở cuối marker đóng.
- Dùng `<<-` nhưng indent bằng spaces thay vì tabs.
- Copy/paste làm thay dấu quote kiểu Unicode `‘ ’` thay vì ASCII `'`.
- File CRLF nhưng shell không xử lý CR theo mong muốn.

Khi nghi here-doc lỗi, so sánh **byte của dòng mở và đóng**.

## 21. PowerShell: single quotes, double quotes và backtick

PowerShell có parser riêng, không được dùng nguyên luật Bash:

| PowerShell | Ý nghĩa |
| --- | --- |
| `'literal $HOME'` | String literal không mở rộng `$HOME`. |
| `"home=$HOME"` | Expand PowerShell variable `$HOME`. |
| `"$($obj.Name)"` | Subexpression expansion trong double quotes. |
| `'it''s okay'` | Hai dấu `'` liên tiếp biểu diễn một dấu apostrophe trong single-quoted string. |
| ``"`n"`` | Newline escape của PowerShell trong expandable string. |
| ``"a`"b"`` | Dấu quote literal trong expandable string theo escape PowerShell. |

Trong PowerShell, **backtick** là escape character quan trọng ở những context phù hợp; trong Bash backtick thường liên quan command substitution cũ. **Backslash không phải escape dấu quote chung của PowerShell**.

### 21.1. Ví dụ không dùng native executable

```powershell
$filename = 'Báo cáo Q4.csv'
"Name: $filename"
'Literal: $filename'
'it''s a file'
```

Các ví dụ này sinh PowerShell strings; không kiểm thử Win32 native argument passing.

### 21.2. `.ps1` lưu UTF-8 không đồng nghĩa PowerShell 5.1 đọc đúng

Nếu script chứa chữ Việt literal, PowerShell 5.1 có thể cần BOM hoặc encoding strategy phù hợp; PowerShell 7+ có những defaults khác. Do đó khi chẩn đoán **PowerShell syntax error ở chữ có dấu**, phải kiểm tra cả **source bytes/encoding** và grammar.

### 21.3. Backtick nối dòng dễ hỏng

PowerShell có thể dùng backtick cuối dòng để tiếp nối câu lệnh. Một space sau backtick, CRLF handling hoặc copy/paste sai có thể làm continuation không còn như mong đợi.

Ưu tiên:

- Line break tại **vị trí PowerShell grammar cho phép**, như sau pipeline.
- Splatting arrays/hashtables hoặc dấu ngoặc.
- Hạn chế backtick line continuation trong script cần portable.

## 22. PowerShell here-strings

PowerShell có literal here-string và expandable here-string:

```powershell
$literal = @'
$HOME is not expanded here.
A "quote" and a 'quote' are data.
'@

$expanded = @"
HOME=$HOME
"@
```

**Khác Bash here-doc**: đây là cú pháp tạo **string trong PowerShell**, không tự tạo file, không tự chạy command substitution ngoài rules của PowerShell và không tự gửi tới stdin của một executable.

### 22.1. Marker phải đúng cú pháp

Một lỗi phổ biến là quên ký tự `@` hoặc đổi `@'` thành ký tự quote Unicode tương tự. Nếu parser báo thiếu terminator, xem **bytes và whitespace quanh markers**, không tự suy là encoding output.

### 22.2. Double-quoted here-string có expansion

Trong `@" ... "@`, `$name` và `$()` có thể được đánh giá. Nếu nội dung cần giữ nguyên ký tự `$` và subexpression text, dùng literal `@' ... '@` theo grammar PowerShell.

### 22.3. Here-string có newline semantics cần kiểm tra

PowerShell parser có các quy tắc về newline sau opening marker và ngay trước closing marker. Khi tạo file exact-bytes/protocol, đừng suy từ source formatting rằng string có đúng các byte newline; đo string length và bytes encoder trước khi ghi.

## 23. PowerShell: `&`, splatting và native argument passing

Trong PowerShell, call operator `&` gọi command được chỉ định; splatting truyền các phần tử argument riêng thay vì ghép string.

```powershell
$arguments = @(
    '--input',
    'Báo cáo Q4.csv',
    '--tag',
    'dữ liệu & $ dấu nháy "'
)

"Count=$($arguments.Count)"
for ($i = 0; $i -lt $arguments.Count; $i++) {
    "arg[$i]=<$($arguments[$i])>"
}
```

Đây là **kiểm tra array nội bộ**. Không chứng minh native program nhận đúng argv.

### 23.1. Phiên bản PowerShell ảnh hưởng quoting sang native executable

PowerShell 7.3+ có cơ chế native argument passing cải tiến, với các chế độ như `Standard`, `Windows`, `Legacy` theo OS/version. Windows PowerShell 5.1 dùng behavior legacy khác.

```powershell
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

Khi cần truyền **chuỗi rỗng, dấu nháy literal, backslash trước quote** tới native tool, phải test trên engine/OS mục tiêu.

### 23.2. `Start-Process -ArgumentList` cần xem lại

`Start-Process -ArgumentList` là một PowerShell parameter, **không mặc định chứng minh** mỗi phần tử giữ nguyên như `.NET ProcessStartInfo.ArgumentList` trong mọi phiên bản. Một số execution paths ghép thành command line string.

Nếu child parser yêu cầu exact arguments, dùng test argv và API phù hợp với phiên bản/OS đích.

### 23.3. Không `Invoke-Expression` với dữ liệu

Sai:

```powershell
# Không chạy với file do user đưa:
# Invoke-Expression ('tool --input ' + $filename)
```

Đoạn này biến dữ liệu thành code PowerShell, dẫn tới nguy cơ command injection. Dùng path executable đáng tin và argument array; CLI option injection vẫn cần xử lý bằng `--` **nếu CLI hỗ trợ**.

## 24. Windows: `CreateProcessW` và parser argv của child

Unix-like APIs truyền một vector arguments tới process mới theo cơ chế như `execve`. Windows `CreateProcessW` lại nhận một **command line string**; runtime/child library có thể tự phân tích command line này.

Vì vậy:

```text
Parent truyền ý định: ["--name", "a b", "a\"b"]
Windows child nhận gì? Phụ thuộc quoting policy và parser đích.
```

PowerShell cố gắng chuyển arguments, nhưng `.exe`, `.bat`, `.cmd` và các chương trình có parser riêng **không giống nhau hoàn toàn**.

### 24.1. Khi nào cần argv inspector?

Nếu bug chỉ xảy ra trên Windows, cần kiểm tra:

1. Chính xác process launcher là PowerShell 5.1, 7+, CMD hay API riêng?
2. Child có phải `.exe` hay `.cmd`/`.bat`?
3. Các args đặc biệt: empty, `"`, `\`, trailing backslash, `&`, `%`, `!`.
4. Child nhận count/order/value nào?
5. Có thêm `cmd /c` hoặc `sh -c` ở giữa không?

Không chỉ in command line parent rồi mặc định child đã thấy cùng dữ liệu.

## 25. CMD: `%`, `!`, `^`, `&`, `|`, `<`, `>` có parser riêng

CMD dùng rules khác Bash/PowerShell. Những ký tự:

```text
%VAR%     environment expansion
!VAR!     delayed expansion khi enabled
^         escape trong một số CMD parsing contexts
&         command separator
|         pipeline separator
< >       redirection
( )       grouping với parsing rules phức tạp
```

### 25.1. Single quotes không quote trong CMD như Bash

```bat
rem KHONG giả định single quote bảo vệ dấu cách:
rem mytool 'Báo cáo Q4.csv'
```

Đây không phải cách quote operand phổ quát cho CMD. Double quotes và cả grammar của executable đích thường cần được xét.

### 25.2. Delayed expansion làm dấu `!` có ý nghĩa đặc biệt

Trong batch file khi delayed expansion được bật, input chứa `!` có thể biến đổi do expansion rules. Dấu `%` cũng có những quy tắc theo context batch/interactive và cách escape riêng.

**Không tự chế một hàm quote CMD bằng cách thay mọi `"` bằng `\"` như Bash/C/JSON**. Cần xác minh exact parser boundary, sử dụng arguments arrays/API khi có thể và test path/value thực.

### 25.3. Caret không phải escape universal

`^` có thể escape metacharacters ở một lượt parse, nhưng khi command đi qua `cmd /c` nhiều lần hoặc batch blocks, chúng có thể bị phân tích lại. Một string an toàn cho một parser chưa chắc an toàn sau parser thứ hai.

### 25.4. `PATHEXT` và executable identity

Khi CMD tìm command không extension, biến `PATHEXT` và CWD/PATH có thể chọn một `.cmd` thay vì `.exe`. Một lỗi quoting có thể đến từ **đã gọi nhầm loại file**. Trước khi thử escape thêm, xác minh executable thực được chạy.

## 26. Quoting nhiều lớp: shell địa phương, SSH, shell từ xa

Một lệnh có thể được phân tích nhiều lần:

```mermaid
flowchart LR
    A["Bash local"] --> B["ssh argument(s)"]
    B --> C["SSH server / remote command"]
    C --> D["Remote shell parser"]
    D --> E["Ứng dụng nhận argv"]
```

Ví dụ mô tả:

```text
local Bash -> ssh host "some command" -> remote shell -> program
```

Một dấu `$` có thể bị **local shell** mở rộng trước khi remote command được truyền, hoặc còn nguyên để remote shell mở rộng tùy quoting. Nếu trong remote command có `pwsh -Command`, lại thêm parser PowerShell.

### 26.1. Tại sao escape thêm một backslash không chắc đúng?

Vì chưa biết dấu quote/backslash bị diễn giải ở **tầng nào**. Một backslash có thể:

- Được local Bash tiêu thụ.
- Trở thành dữ liệu trên SSH transport.
- Bị remote POSIX shell tiêu thụ.
- Được PowerShell xem là literal.
- Được Windows child parser nhìn khác.

Phải vẽ từng ranh giới, ghi lại **argv sau mỗi ranh giới** trong môi trường thử.

### 26.2. Tránh remote command string từ dữ liệu không tin cậy

Khi cần xử lý tên file do user gửi, ưu tiên protocol/channel truyền dữ liệu rõ, hoặc một remote script được tin cậy nhận arguments qua interface có contract, thay vì nối input vào `ssh host "..."`.

SSH không tự biến remote command string thành safe argv protocol cho mọi shell.

## 27. Quoting trong YAML, JSON và Dockerfile

Một job có thể chứa cùng chuỗi qua nhiều format:

```text
YAML workflow -> CI runner -> shell -c -> native CLI
Dockerfile -> JSON array/shell form -> process
JSON config -> app decoder -> child process
```

### 27.1. Dấu nháy của YAML không phải dấu nháy Bash

```yaml
# Chỉ là minh họa cấu trúc YAML.
args:
  - "--name"
  - "Báo cáo Q4.csv"
```

YAML parser sẽ tạo các strings; khi ứng dụng dùng chúng làm `argv` có thể giữ ranh giới. Ngược lại, nếu một runner ghép tất cả thành `sh -c '...'`, shell lại phân tích lần nữa.

### 27.2. Docker exec form khác shell form

```dockerfile
ENTRYPOINT ["/usr/local/bin/mytool", "--name", "Báo cáo Q4.csv"]
```

Exec form truyền arguments theo format Docker, không tự thêm `/bin/sh -c` trong Linux container thường gặp.

```dockerfile
ENTRYPOINT mytool --name "Báo cáo Q4.csv"
```

Shell form thường đi qua `/bin/sh -c` theo Dockerfile semantics trên Linux, nên có parser/expansion mới.

### 27.3. JSON escaping khác shell escaping

Trong JSON, `\"` dùng để biểu diễn quote trong JSON string. Nó **không** có cùng ý nghĩa nếu chuỗi đã parse được đưa nguyên sang CMD, Bash hay PowerShell. Đừng coi “hợp lệ JSON” là “đã escape an toàn cho shell”.

## 28. Nhận diện smart quotes và ký tự trông giống dấu nháy

Copy từ email/word processor có thể thay ASCII quotes:

```text
ASCII apostrophe: '
ASCII double quote: "
Curly single:     ‘ ’
Curly double:     “ ”
```

Shell parser thường cần dấu quote **theo grammar cụ thể**; một ký tự `“` không được mặc định là delimiter tương đương `"` trong Bash/CMD.

### 28.1. Không suy chỉ bằng hình dạng

Một font làm quotes cong và thẳng trông gần nhau; kiểm tra **Unicode code point/bytes** khi nghi parser mismatch.

Ví dụ PowerShell trong memory:

```powershell
$sample = '“hello”'
$sample.ToCharArray() |
    ForEach-Object { 'U+{0:X4}' -f [int][char]$_ }
```

Ví dụ chỉ đọc string, không thay file.

### 28.2. Chữ Unicode có thể chứa ký tự ẩn

- Non-breaking space U+00A0.
- Zero-width space U+200B.
- BOM/U+FEFF giữa file.
- Combining marks.
- Carriage return U+000D.
- Tabs vs spaces.

Các ký tự ấy có thể phá tên lệnh, file path hoặc delimiter. Trong tài liệu chẩn đoán, hiển thị code points/hex thay vì chỉ yêu cầu “nhìn kỹ dấu cách”.

## 29. Unicode normalization và tên file: một lỗi khác encoding

Hai tên có thể **trông giống nhau** nhưng có code points khác:

```text
é             U+00E9
e + ◌́        U+0065 U+0301
```

Unicode normalization (NFC/NFD và các forms khác) có thể ảnh hưởng so sánh chuỗi và filesystem behavior, nhất là khi trao đổi file giữa OS/filesystems/tools.

### 29.1. Không tự rename mọi file theo NFC

Trên một số filesystems, tên có thể được normalized hoặc so sánh theo quy tắc riêng. Một chương trình tự normalize strings có thể làm thay khóa định danh, gây collision hoặc đổi metadata nghiệp vụ.

Với bug tên file:

1. Lấy **code points** của tên file từ API.
2. Kiểm tra filesystem và OS.
3. Kiểm tra tên kỳ vọng từ input có normalization form nào.
4. Dùng canonical strategy đã định trong hệ.
5. Không dùng `ToLower()` mặc định làm identity cho filename.

### 29.2. Quoting không giải quyết normalization

Một đường dẫn được quote đúng vẫn không tìm thấy file nếu **tên string khác code points** hoặc path được decode sai.

## 30. Đọc từng dòng: `read`, `IFS`, backslash và CR

Trong POSIX shell:

```sh
IFS= read -r line
```

`IFS=` tránh trimming/splitting bởi `read` trong ngữ cảnh tương ứng; `-r` yêu cầu giữ backslashes thay vì xử lý escape theo cơ chế `read`.

### 30.1. Ví dụ đọc dòng cuối không có LF

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '%s\n' "$line"
done < ./sample.txt
```

Nếu file CRLF, chuỗi `$line` có thể còn **ký tự CR ở cuối**, vì `read` thường bỏ delimiter LF nhưng không tự bỏ CR trong những shells/contexts phổ biến.

### 30.2. Bỏ CR ở cuối có điều kiện

Đừng viết logic xóa **mọi** ký tự CR trong dữ liệu; đó có thể là ký tự hợp lệ trong protocol. Nếu contract nói file là CRLF text, parser có thể strip **một CR cuối record** sau khi đọc LF, với kiểm tra rõ.

Trong Bash có thể dùng parameter expansion để xử lý khi được phép, nhưng nếu mục tiêu portable POSIX sh, cần thiết kế theo features có thật.

### 30.3. NUL là trường hợp khác text lines

Shell variables và line-based utilities không phù hợp xử lý NUL tùy ý. Với file chứa `00` như delimiter hoặc binary data, dùng byte-aware tool/API và record protocol đúng; không chuyển nó qua `read` text rồi kỳ vọng bảo toàn mọi byte.

## 31. `xargs`, spaces, newline và NUL

Một pattern dễ sai:

```sh
# KHÔNG dùng với filename tùy ý:
# find . -type f | xargs some-tool
```

Filenames trên Unix có thể chứa spaces, tabs, newlines và nhiều ký tự khác. `xargs` mặc định parse input theo whitespace/quotes của nó, không tự biết mỗi dòng là một filename an toàn.

### 31.1. Pattern phù hợp trên GNU/BSD tools hỗ trợ NUL

```sh
# Chỉ minh họa cho cây file bạn có quyền đọc và tool đã được xác minh.
# find ./data -type f -print0 | xargs -0 -r some-tool
```

- `-print0` phát NUL delimiters thay vì newline.
- `xargs -0` đọc NUL-delimited records.
- `-r` (không chạy khi input rỗng) phổ biến trên GNU `xargs`, nhưng có portability khác trên BSD/macOS; kiểm tra tool trước khi dùng.
- `some-tool` phải hỗ trợ operands bắt đầu `-` hoặc dùng `--` nếu có contract.
- NUL bảo toàn **ranh giới filename**, không bảo đảm executable trust hay bảo vệ mọi CLI options.

### 31.2. `find -exec` là lựa chọn khác

```sh
# Chỉ minh họa, không thực thi thao tác thay đổi file:
# find ./data -type f -exec some-tool -- {} +
```

Pattern tránh nhiều trường hợp cần parse filename qua text stream, nếu `find` implementation và target CLI hỗ trợ. Vẫn phải hiểu file race, permission và options.

## 32. CSV: newline trong field và encoding của header

CSV có thể cho phép field chứa newline nếu được quote theo format tương ứng. Một file:

```text
name,notes
Alice,"dòng một
dòng hai"
```

không nhất thiết có ba records dù có ba physical lines. Parser theo `read` line sẽ sai nếu không hiểu CSV quoting.

### 32.1. Báo lỗi CSV bằng byte và schema

Cần ghi:

- File encoding và BOM.
- CRLF/LF policy.
- CSV dialect/quote/delimiter/escape rules.
- Header text/code points.
- Data type/schema, không chỉ nhìn dòng.
- Consumer runtime/locale.

### 32.2. PowerShell CSV cmdlets

`Import-Csv`/`Export-Csv` có các behavior về encoding/delimiter/quote theo version và culture. Trong Windows PowerShell 5.1 và PowerShell 7 có khác biệt defaults, nên đặt hợp đồng CSV rõ và chạy round-trip test.

### 32.3. Không tự thay dấu phẩy bằng dấu chấm phẩy

Một số locale dùng `;` làm list separator; nhưng CSV input có thể chứa dấu phẩy bên trong quotes. Thay toàn file bằng string replace sẽ làm hỏng dữ liệu. Dùng CSV parser thực.

## 33. JSON/YAML: parser errors có thể do encoding và quote lẫn nhau

JSON dùng dấu quote kép ASCII để bao strings và có grammar escape riêng. YAML có single/double quoted scalars, block scalars, indentation và escaping khác.

Ví dụ JSON:

```json
{"path":"C:\\Reports\\Q4.csv","note":"Báo cáo quý 4"}
```

Hai backslashes trong JSON biểu diễn một backslash trong string sau khi JSON parser đọc. Nếu bạn đưa **source JSON text** trực tiếp vào Bash hoặc CMD command string, một parser khác sẽ nhìn các dấu `\`/`"` theo luật riêng.

### 33.1. Kiểm tra đúng tầng

1. Raw file bytes hợp lệ theo encoding mà format yêu cầu?
2. JSON/YAML parser có parse thành object/string đúng?
3. Ứng dụng có vô tình nối string đó vào shell command không?
4. Child nhận argv đúng không?
5. Native tool có coi path hoặc backslash theo OS khác không?

### 33.2. Đừng xử lý JSON bằng `grep` và `sed` tùy tiện

JSON strings có thể chứa escaped quotes, backslashes, newlines và Unicode. Dùng JSON parser/serializer theo schema thay vì xóa thêm dấu backslash bằng regex mù quáng.

## 34. Code page output không thể phục hồi bytes đã mất

Giả sử tool legacy không hỗ trợ chữ `ắ` và ghi dấu hỏi ASCII `?` ra stdout. Sau đó PowerShell đọc đúng UTF-8 byte `3F` thì vẫn chỉ thấy `?`.

**Một khi producer đã thay dữ liệu**, đổi terminal font hoặc decoder downstream không thể tự dựng lại ký tự gốc.

Cách sửa phải ở producer: chọn API Unicode, encoding hỗ trợ hoặc protocol bytes phù hợp, sau đó mới bảo đảm consumer decode đúng.

### 34.1. Vì sao thao tác “encode lại mojibake” dễ gây mất dữ liệu?

Mojibake đã đi qua một hoặc nhiều phép decode/encode; đôi khi có thể đảo ngược nếu biết chính xác chuỗi transformations và chưa bị replacement/truncation. Nhưng đảo bừa theo heuristic có thể làm hỏng các đoạn vốn đúng.

Nếu bắt buộc khôi phục, làm trên bản sao, giữ bytes gốc và so sánh với nguồn/truth, không ghi đè trực tiếp.

## 35. CI: checkout line endings có thể khác workstation

Git có các cơ chế như `core.autocrlf` và `.gitattributes` để quyết định normalization/checkouts theo repo và environment. Một script được commit với nội dung logic giống nhau có thể có line endings khác ở working tree.

### 35.1. Một lỗi chỉ xuất hiện trong container

```text
Windows checkout: script.sh trở thành CRLF
Volume mount vào Linux container
ENTRYPOINT ["./script.sh"]
Kernel đọc shebang chứa CR
```

Một builder stage khác có thể copy script đã được chuẩn hóa LF, nên bug chỉ xuất hiện trong một pipeline. Cần kiểm tra **bytes của file thực tại điểm chạy**, không chỉ bytes trên Git hosting UI.

### 35.2. Khắc phục theo policy file type

Với shell script cần Unix shebang, quy định LF và UTF-8 no BOM bằng policy repo/CI. Khi chuyển đổi:

- Lưu bản sao của file.
- Không tác động binary và files do tool khác quản lý.
- Test executable bit và shebang path.
- So git diff để xác minh chỉ thay newline/encoding dự kiến.
- Xác nhận trên Linux runner thật, không chỉ editor.

### 35.3. Tránh lệnh thay đổi toàn repo ngoài ý muốn

Không chạy lệnh chuyển line endings đệ quy hay `git add --renormalize .` trên nhánh chung khi chỉ cần sửa một script. Những thao tác đó có thể tạo diff khổng lồ và thay dữ liệu không liên quan.

## 36. Windows PowerShell 5.1, PowerShell 7 và CRLF

PowerShell 7+ chạy đa nền tảng, nhưng script được lưu bằng encoding nào vẫn quan trọng:

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| `.ps1` UTF-8 không BOM trên PowerShell 7 | Thường được đọc đúng theo default hiện đại. |
| `.ps1` UTF-8 không BOM trên Windows PowerShell 5.1 | Có thể sai nếu chứa non-ASCII và engine dùng legacy default. |
| `.ps1` UTF-8 BOM trên Unix có shebang | BOM có thể phá việc OS nhận `#!`. |
| `.ps1` được gọi qua `pwsh -File` | Engine đọc file trực tiếp; không giống chạy `./file.ps1` qua shebang. |
| Native stdout được `>` redirect | Phụ thuộc PowerShell version và native/text behavior. |
| CRLF file source | Parser thường xử lý text newline trong ngữ cảnh hỗ trợ, nhưng byte-level shebang và một số data/protocol khác có thể lỗi. |

Không khuyên tất cả scripts PowerShell đều có BOM hoặc đều không BOM **mà không nói rõ phiên bản/hình thức gọi**.

## 37. SSH, terminal, proxy và nhiều lớp decoding

Một pipeline remote có thể:

```text
file bytes -> remote tool -> SSH byte stream -> local terminal decoder
```

Hoặc có thêm:

```text
remote PowerShell -> Windows console/native tool -> SSH -> local log web
```

### 37.1. Lỗi chỉ xảy ra khi SSH

Hỏi:

- Remote process xuất encoding nào?
- Locale/code page trên remote là gì?
- SSH subsystem dùng shell nào và có TTY không?
- Có chương trình logging/proxy/chuyển mã text ở giữa không?
- Terminal local giải mã stream theo encoding nào?
- Có newline transformations ở PTY hay tool không?
- Output chứa control sequences, progress CR hay ANSI colors không?

SSH là transport; không tự giải quyết mọi decoding của ứng dụng đầu/cuối.

### 37.2. `ssh host "command"` còn có quoting boundary

Remote command có thể đi qua local shell parsing rồi remote shell parsing. Nếu filename có quotes hoặc `$`, lỗi có thể do **arg parsing** chứ không phải encoding.

Nên tách thử nghiệm:

1. Truyền một payload ASCII với dấu cách/quotes qua argv được thiết kế rõ.
2. Truyền Unicode không có metacharacters.
3. Kiểm tra bytes stdout.
4. Kết hợp hai bộ input và so sánh.

Từng bước giúp phân biệt hai nguyên nhân.

## 38. Docker, Compose, Kubernetes: byte file và parser khác nhau

Trong container Linux:

- Image filesystem có thể mang script LF, nhưng bind mount từ host có thể mang CRLF.
- Dockerfile shell form tạo thêm `/bin/sh -c` parser so với exec form JSON array.
- Kubernetes `command`/`args` là arrays trong API, nhưng ứng dụng có thể vẫn gọi `/bin/sh -c`.
- Environment variables/ConfigMap/Secret được ứng dụng đọc theo encoding/format của consumer.
- Container runtime thu stdout/stderr và UI logs có thể render khác terminal.

### 38.1. Dockerfile minh họa

```dockerfile
# Minh họa cấu trúc, executable và image không được cung cấp.
ENTRYPOINT ["/usr/local/bin/report-tool", "--input", "/data/Báo cáo Q4.csv"]
```

Dạng exec giữ arguments ở tầng Docker API. Nếu thay bằng `ENTRYPOINT report-tool ...`, shell parser có thể được thêm vào (Linux image thông dụng).

### 38.2. Lỗi “file exists but not found”

Một script có thể tồn tại nhưng OS báo `not found` vì **interpreter trong shebang không tồn tại** hoặc có ký tự CR, hoặc executable loader thiếu dependency. Không mặc định rằng volume mount mất file.

### 38.3. Không debug bằng cách đổi quyền mọi file

Tách:

- Permission denied.
- Bad interpreter/shebang.
- Missing executable/native loader.
- Wrong architecture.
- Quote/argv error.
- Invalid encoding.

Chỉ sửa tầng được chứng minh lỗi.

## 39. Cách xây bộ thử nhỏ cho encoding và quoting

Một test tốt nên có inputs tách biệt:

| Nhóm | Mẫu | Mục tiêu |
| --- | --- | --- |
| ASCII | `hello` | Baseline parser/transport. |
| Khoảng trắng | `a b` | Ranh giới argv. |
| Argument rỗng | `''` | Bảo toàn count và empty argument. |
| Quote | `a"b` và `it's` | Literal quote vs syntax. |
| Metacharacters | `x&y`, `$HOME`, `a|b` | Parser expansion/injection. |
| Backslash | `C:\a\b\` | Windows quoting và JSON escaping. |
| Unicode | `Tiếng Việt`, `😀` | Encoding và console. |
| Newline | LF, CRLF, CR | Line readers và shebang. |
| Unicode normalization | `é` vs `e` + combining acute | Identity/filename. |
| BOM | UTF-8 BOM, UTF-16LE BOM | Source decoding và protocol. |
| Binary | Có `00`, `FF` | Phát hiện text pipeline không phù hợp. |

### 39.1. Đặt tiêu chuẩn PASS cụ thể

- So exact **bytes** khi contract là byte stream.
- So exact **Unicode code points** khi contract là text normalized theo quy tắc xác định.
- So **argc, argv order và value** khi contract là process arguments.
- So **record count/schema** khi contract là CSV/JSON.
- So **exit code** và side effects khi contract là automation.
- So cả stdout/stderr khi hai streams có ý nghĩa khác nhau.

Không cho test PASS chỉ vì output trông đọc được bằng mắt.

## 40. POSIX shell: thử nghiệm argv không gọi tool lạ

Trong shell POSIX tương thích:

```sh
set -- 'a b' '' 'a"b' 'Tiếng Việt' 'alpha&beta'
printf 'argc=%s\n' "$#"

index=1
for value do
    printf 'arg%d len=%d value=<%s>\n' \
        "$index" "${#value}" "$value"
    index=$((index + 1))
done
```

Đây là phép kiểm tra **arguments bên trong chính shell**, không cần executable thứ ba và không tạo file.

### 40.1. Giới hạn phép đo

`${#value}` đếm theo shell/locale semantics, không nhất thiết là **số byte UTF-8**. Nếu cần xác minh bytes, dùng `printf '%s' "$value" | od ...` trong môi trường test và giữ ý thức về locale.

### 40.2. Dữ liệu chứa newline không phải một argument mới

Nếu một argument chứa newline thực, `printf` có thể trải ra nhiều dòng khi hiển thị. Việc có nhiều **dòng output** không chứng minh argc tăng. Luôn kiểm tra count và khi cần dùng escape/hex cho từng argument.

## 41. PowerShell: thử nghiệm string trong process trước native boundary

```powershell
$items = @(
    'a b',
    '',
    'a"b',
    'Tiếng Việt',
    'alpha&beta',
    'C:\a\b\'
)

"Count=$($items.Count)"

for ($i = 0; $i -lt $items.Count; $i++) {
    $value = [string]$items[$i]
    [pscustomobject]@{
        Index       = $i
        Utf16Units  = $value.Length
        Utf8Bytes   = [Text.Encoding]::UTF8.GetByteCount($value)
        Value       = $value
    }
}
```

### 41.1. Kiểm tra byte và text cùng một chỗ

Một string PowerShell/.NET lưu thông tin theo UTF-16 code units; `Length` không là số graphemes, và Unicode emoji có thể chiếm hai UTF-16 code units. `UTF8.GetByteCount` trả số bytes khi encode thành UTF-8.

### 41.2. Thử native child riêng

Để kiểm tra boundary PowerShell → native program, dùng một chương trình argv inspector do bạn kiểm soát, trả JSON array của arguments và một exit code rõ. Phải test với:

- PowerShell 5.1 (nếu hỗ trợ).
- PowerShell 7.3+ với chế độ argument passing thực.
- Windows `.exe` và `.cmd` nếu sản phẩm dùng cả hai.
- Linux/macOS executable đích.
- Chuỗi rỗng, literal quotes, trailing backslash và Unicode.

Không lấy kết quả test array **nội bộ PowerShell** làm bằng chứng child đã nhận đúng.

## 42. Test shell code an toàn: syntax trước khi chạy

Trong Bash:

```bash
# Chỉ kiểm tra cú pháp, không thực thi body script:
bash -n ./script.sh
```

Với POSIX shell implementation xác định:

```sh
# Ví dụ nếu /bin/sh có thật trên môi trường:
# /bin/sh -n ./script.sh
```

`-n` giúp phát hiện một số parse errors, nhưng không kiểm tra mọi lỗi runtime, quoting sau variable expansion, permission, encoding hoặc native argv.

### 42.1. Đừng parse code không tin cậy trong privileged context

Một số shells có hành vi startup và extensions riêng; dùng interpreter trusted và environment sạch trong sandbox khi phân tích repo chưa tin cậy. `bash -n` không phải chứng nhận code an toàn để chạy thật.

### 42.2. PowerShell parser API

PowerShell có parser APIs trong `System.Management.Automation.Language` để lấy parse errors mà không chủ động gọi script, nhưng thao tác khởi tạo engine/module/environment và phiên bản parser vẫn là yếu tố cần xem xét. Khi chỉ muốn xem cú pháp, dùng phương thức parse chuyên dụng chứ không `Invoke-Expression` để “test”.

## 43. Đọc lỗi parser theo vị trí byte và dòng

Báo lỗi như:

```text
unexpected EOF while looking for matching quote
The string is missing the terminator
syntax error near unexpected token
```

thường chỉ ra **parser nhận một chuỗi khác với ý định**.

### 43.1. Nguyên nhân khả dĩ

- Quote mở nhưng không đóng.
- Quote Unicode giống ASCII.
- Dòng nối có CR/space sai.
- Here-doc delimiter bị lệch.
- Câu lệnh đã qua shell parser hai lần.
- Escape theo Bash được áp vào PowerShell/CMD.
- Ký tự `\` bị JSON/YAML parser tiêu thụ trước.
- File source đã bị giải mã sai.

### 43.2. Giảm về input nhỏ nhất

Tạo một bản sao script trong workspace thử, giảm dần đến một command và một argument. Quan sát raw bytes của **đúng đoạn gây lỗi** trước khi thêm escapes.

### 43.3. Log command text có thể gây lộ secret

Không in nguyên `ssh remote "$cmd"` hoặc `pwsh -Command "$cmd"` khi `$cmd` có token. Chỉ ghi parser count, masked arguments hoặc một dữ liệu tái hiện không chứa bí mật.

## 44. Quy trình khắc phục encoding không phá dữ liệu

```mermaid
flowchart TD
    A["Có lỗi hiển thị/parse"] --> B["Giữ bản gốc byte và hash"]
    B --> C["Xác định format + source encoding"]
    C --> D{"Bytes hợp lệ theo encoding đã xác nhận?"}
    D -->|"Không"| E["Quay về nguồn/cập nhật decoder đúng"]
    D -->|"Có"| F["Decode strict → xử lý text"]
    F --> G["Encode đích tường minh vào file mới"]
    G --> H["So schema/bytes/records theo contract"]
    H --> I["Review diff, rollout theo policy"]
```

### 44.1. Không convert dựa trên phỏng đoán

`iconv` hoặc thư viện .NET có thể chuyển **đúng** khi bạn biết source và target encoding. Nếu chọn sai source, output sẽ hợp lệ về mặt byte nhưng **sai nội dung**.

### 44.2. Giữ bản gốc nguyên vẹn

- Không overwrite khi chưa có backup.
- Không chuyển đổi binary như text.
- Với CSV/JSON, parse và xác minh schema sau chuyển.
- Với script, kiểm tra shebang, encoding source, LF policy và syntax.
- Với logs, kiểm tra timestamps/records sau convert.
- Dùng hash/checksum trước và sau để hỗ trợ audit.
- Không xóa byte `00` hoặc CR bằng regex toàn file khi format chưa cho phép.

### 44.3. Ghi output mới trước khi thay nguồn

Với tools hỗ trợ, ghi vào file đích mới, đọc lại strict, so sánh nội dung logic, rồi thay file theo một quy trình versioned/atomic khi cần. Không làm bước thay file production ngay trong bài thực hành.

## 45. Chuyển đổi với `iconv`: biết rõ hai encoding

Một ví dụ **chỉ mô tả** khi input thuộc code page đã được xác minh và tool `iconv` có cài:

```sh
# KHÔNG chạy trên file gốc production.
# iconv -f WINDOWS-1258 -t UTF-8 ./source-legacy.txt > ./converted-utf8.txt
```

`WINDOWS-1258` là một ví dụ code page liên quan tiếng Việt; không suy mọi file tiếng Việt legacy đều là CP1258. Tên encoding được tool hỗ trợ tùy implementation.

### 45.1. Sau chuyển cần kiểm tra gì?

- Exit code của `iconv`.
- Có ký tự bị thay/mất không.
- Byte output có BOM hay không.
- Newline policy có được bảo toàn hay chuyển đổi riêng.
- Có combining characters hoặc normalization differences không.
- Consumer parse được đúng data format không.

**Encoding conversion khác newline normalization**: không mặc định một lệnh iconv cũng loại CRLF.

### 45.2. `//IGNORE` và transliteration có thể mất dữ liệu

Một số implementations hỗ trợ flags/suffixes bỏ qua bytes invalid hoặc transliterate Unicode. Những lựa chọn đó có thể làm mất thông tin. Không dùng để “ép lệnh thành công” với dữ liệu nghiệp vụ có yêu cầu toàn vẹn.

## 46. Tình huống A: Bash script chạy trên Windows editor, lỗi trong CI Linux

**Triệu chứng:**

```text
/usr/bin/env: bash\r: No such file or directory
```

Runbook:

1. Xác nhận CI gọi `./script.sh` hay `bash script.sh`.
2. Đọc vài byte đầu: có `EF BB BF` không?
3. Xem dòng shebang có `0D 0A` không.
4. Xác minh `/usr/bin/env` và Bash có trong image đúng phiên bản.
5. Nếu script cần Unix shebang, chọn UTF-8 không BOM và LF theo policy.
6. Xác minh executable permission và Git checkout behavior.
7. Kiểm tra syntax `bash -n` trên bản đã chuẩn hóa.
8. Chạy thử trong sandbox cùng image/launcher.
9. Ghi regression test về BOM/CRLF.
10. Không thay đổi toàn repository ngoài file cần sửa.

**Phân biệt:** `bash\r` ở đây là lỗi shebang byte, không phải bug trong Bash version hay quoting `$HOME`.

## 47. Tình huống B: PowerShell 5.1 xuất CSV lỗi tiếng Việt

**Triệu chứng:** CSV có header/values hiển thị khác giữa một job Windows PowerShell 5.1 và PowerShell 7.

Runbook:

1. Xác nhận engine/edition bằng `$PSVersionTable` **trong job**.
2. Đọc bytes file nguồn và file output (BOM, UTF-16, legacy).
3. Xác định `Import-Csv`/`Export-Csv`/`Out-File`/`>` nào đang tham gia.
4. Định nghĩa encoding đích theo consumer.
5. Test với tiếng Việt có dấu, dấu phẩy và newline trong field.
6. Không chuyển CSV bằng `-replace ',' , ';'` theo trực giác.
7. Dùng schema/row count và strict byte check để so kết quả.
8. Nếu cần hỗ trợ cả 5.1 và 7, viết nhánh tương thích hoặc pin PowerShell 7.
9. Chỉ triển khai sau khi xác minh consumer đọc đúng.

**Phân biệt:** output `Tiáº¿ng` là dấu hiệu decoder/encoder, không tự là lỗi quote CSV.

## 48. Tình huống C: đường dẫn có dấu cách bị tách trên Bash

Một command fail với:

```text
cannot open Báo
cannot open cáo
```

Script gán:

```bash
file='Báo cáo Q4.csv'
```

nhưng gọi tool với `$file` không quote.

Khắc phục:

1. Kiểm tra count argv bằng test đơn giản.
2. Đổi sang `"$file"` khi muốn **một argument**.
3. Dùng array cho nhiều arguments trong Bash.
4. Đảm bảo tên file được giải mã đúng nếu có Unicode.
5. Kiểm tra option injection nếu filename bắt đầu `-`.
6. Không đổi `IFS` toàn job để chữa một unquoted variable.

Đây chủ yếu là **word splitting/quoting** chứ không phải encoding.

## 49. Tình huống D: PowerShell gọi `.cmd` và mất dấu nháy

Một script PowerShell gửi một argument chứa dấu `"` và `&` tới `.cmd`. Code chạy ở PowerShell 7 trên Linux với native `.exe` tương tự nhưng hỏng khi gọi `.cmd` trên Windows.

Điều tra:

- PowerShell version và `$PSNativeCommandArgumentPassing` nếu có.
- Target `.cmd` có đi qua CMD parser không.
- Command string có được ghép thêm qua `cmd /c` không.
- Chữ `&` còn là dữ liệu hay thành separator.
- `%` và `!` có bị CMD expansion không.
- Child thực nhận argv/value nào.
- Có thể tránh `.cmd` wrapper bằng executable/API khác đáng tin không.

**Không áp dụng cùng một công thức escaping cho mọi native targets.**

## 50. Tình huống E: SSH làm biến `$HOME` mở rộng ở máy sai

Một shell local tạo remote command text có `$HOME`; kết quả lại là home directory **local** thay vì remote.

Nguyên nhân có thể: shell local mở rộng `$HOME` trong **double-quoted command string** trước khi SSH gửi sang remote.

Điều tra:

1. Xác định local shell và remote shell.
2. Đánh dấu ở mỗi tầng khi nào `$` được parser xử lý.
3. Dùng một payload thử không chứa secrets.
4. Tránh nested command strings nếu có thể.
5. Dùng remote script/interface rõ và tài liệu hóa ai thực hiện expansion.
6. Test input chứa quote, slash, spaces và Unicode.

**Không sửa bằng cách thêm backslash ngẫu nhiên** khi chưa biết parser boundaries.

## 51. Tình huống F: `Get-Content` hiển thị ký tự đúng nhưng hash file thay đổi

Một tool đọc text rồi ghi lại file, khiến checksum đổi dù editor hiển thị gần như không đổi.

Khả năng:

- UTF-8 BOM bị thêm/bỏ.
- CRLF đổi thành LF hoặc ngược lại.
- UTF-16LE thành UTF-8.
- Unicode normalization thay đổi.
- Newline cuối file bị thêm/bỏ.
- Tool text reader tách và ghép lại records.
- Serializers đổi escape sequences hoặc thứ tự fields.

**Khi cần toàn vẹn bytes, dùng byte streams và hash**, không đọc/ghi bằng text API để sao chép binary/protocol.

## 52. Bảng quyết định theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Không nên làm ngay |
| --- | --- | --- |
| `bash\r` / bad interpreter | Hex shebang và CRLF/BOM. | `chmod -R 777`. |
| `Unexpected EOF` / quote terminator | Parser thật, raw quote bytes, here-doc. | Thay mọi quote bằng escape. |
| Tên file bị tách | Argc/argv và quoting context. | Đổi file encoding. |
| `Tiáº¿ng` / mojibake | File bytes, decoder/producer encoding. | `chcp 65001` toàn job. |
| `�` trong output | Nguồn bytes, replacement đã xảy ra ở đâu. | Replace U+FFFD để đoán chữ. |
| File UTF-8 có BOM không parse | Consumer BOM contract, bytes đầu. | Xóa BOM ở mọi file. |
| Hash đổi sau đọc/ghi | BOM/newline/normalization/serializer. | So nội dung bằng mắt. |
| Native args sai trên Windows | Launcher/target parser, PS version, argv test. | Dùng `Invoke-Expression`. |
| Script PowerShell lỗi Unicode trên 5.1 | Script source encoding và engine version. | Kết luận mọi PS đều dùng UTF-8 giống nhau. |
| CSV sai row count | CSV dialect và quoted newlines. | Split file theo `\n` rồi thay dấu phẩy. |
| Chỉ lỗi trên SSH/CI | Shell mode, locale, PTY, parser boundaries. | Source mọi profile hoặc đổi PATH toàn máy. |
| File có `00` / `FF` | Có phải binary, UTF-16 hay dữ liệu hỗn hợp? | Chuyển mọi bytes sang UTF-8. |

## 53. Checklist chẩn đoán có thể lặp lại

- [ ] Biết nguồn byte thật và có giữ bản gốc?
- [ ] Biết file là text theo encoding nào hay là binary?
- [ ] Đã xem BOM, CR, LF, NUL bằng hex chưa?
- [ ] Đã xác định shell/interpreter **thực sự** đang parse?
- [ ] Đã phân biệt PowerShell 5.1 với PowerShell 7+?
- [ ] Đã xác định `cmd /c`, `sh -c`, `pwsh -Command` hoặc SSH nested parsers?
- [ ] Có dấu nháy Unicode (smart quote) thay ASCII không?
- [ ] Có whitespace/control characters ẩn trong delimiter không?
- [ ] Đã thử một input ASCII không lỗi làm baseline?
- [ ] Đã test Unicode riêng khỏi whitespace/quotes?
- [ ] Đã test argc/argv order/value, bao gồm argument rỗng?
- [ ] Có dùng `"$@"`/array đúng thay vì ghép command text?
- [ ] Có phân biệt Bash quotes, PowerShell quotes, CMD escapes?
- [ ] Có tránh `eval`, `Invoke-Expression` và parser dư thừa?
- [ ] Có kiểm tra CLI option injection cho filename đầu `-`?
- [ ] Có xác minh encoding của native stdout **và stderr**?
- [ ] Có biết locale/code page hiện tại và giới hạn của chúng?
- [ ] Có biết `Get-Content` đã decode text, không phải bytes?
- [ ] Có biết `Format-Hex`/`od` chỉ đang đọc đúng file?
- [ ] Có kiểm tra BOM/source encoding của Unix shebang?
- [ ] Có kiểm tra CRLF và newline cuối file?
- [ ] Có kiểm tra CSV/JSON/YAML bằng parser đúng format?
- [ ] Có tránh conversion trên binary hoặc file chưa biết encoding?
- [ ] Có backup và chuyển vào file mới trước khi thay nguồn?
- [ ] Có so bytes/hash/schema/row count sau thay đổi?
- [ ] Có regression test Windows/Linux/macOS hoặc CI/container liên quan?
- [ ] Không log secrets, raw env hay command line nhạy cảm?
- [ ] Đã chẩn đoán đúng tầng trước khi sửa config toàn máy?

## 54. Bài thực hành

### Bài A — Phân lớp lỗi

Một file tiếng Việt hiển thị sai trong terminal nhưng parser CSV nhận đúng row count. Hãy nêu hai giả thuyết về bytes/decoder/font và một kiểm tra giúp phân biệt.

### Bài B — Byte và ký tự

Vì sao cùng chữ `Tiếng Việt` có thể có số bytes UTF-8 lớn hơn số Unicode code points? Phân biệt UTF-16 code units và grapheme clusters.

### Bài C — UTF-8 BOM

Một `.sh` có byte đầu `EF BB BF 23 21`. Vì sao `./script.sh` trên Unix có thể lỗi nhưng `bash script.sh` có thể parse phần thân? Cần xác minh gì trước khi chuyển?

### Bài D — CRLF trên shebang

Một script có `#!/usr/bin/env bash` nhưng bytes `0D 0A` cuối dòng. Diễn giải vì sao `/usr/bin/env` có thể tìm `bash\r` thay vì `bash`.

### Bài E — CR trong dữ liệu

Một shell dùng `read -r` đọc file CRLF. Vì sao `$line` có thể còn `\r`? Nếu protocol chỉ cho CRLF làm line terminator, cần normalize ở đâu?

### Bài F — EOF không có LF

Viết vòng `while IFS= read -r line || [ -n "$line" ]; do ...` để giữ dòng cuối không có newline. Nó có dùng đúng cho arbitrary binary không?

### Bài G — Here-document

So sánh `<<EOF` và `<<'EOF'` khi phần thân có `$HOME` và command substitution. Điều gì xảy ra nếu marker đóng chứa CR hoặc khoảng trắng?

### Bài H — UTF-8 decoder strict

Dùng `.NET UTF8Encoding(false,true)` để kiểm tra một file test đã được xác nhận là text UTF-8. Vì sao “valid UTF-8” vẫn chưa chứng minh file là JSON hợp lệ?

### Bài I — Code page Windows

Phân biệt `chcp`, `[Console]::OutputEncoding`, `$OutputEncoding` và encoding file. Vì sao đổi code page không sửa được file đã ghi sai bytes?

### Bài J — Mojibake và replacement

Nếu nguồn `Tiếng` thành `Tiáº¿ng`, cần kiểm tra điều gì? Nếu đã thành `Ti�ng`, vì sao có thể không phục hồi chính xác từ output ấy?

### Bài K — Terminal font

Một file byte UTF-8 hợp lệ nhưng terminal hiển thị ô vuông. Vì sao đổi file encoding có thể làm tình hình xấu hơn? Cần kiểm tra font/render layer như thế nào?

### Bài L — Bash quotes

So sánh `'literal $HOME'`, `"$HOME"` và `$HOME` không quote. Phân biệt variable expansion, word splitting và pathname globbing.

### Bài M — Dấu apostrophe literal

Giải thích vì sao `'It'"'"'s'` tạo một argument trên POSIX shell. Khi truyền một biến `$value` chứa apostrophe, vì sao `"$value"` tốt hơn tự nối chuỗi quote?

### Bài N — Bash arrays

Một CLI cần arguments `--name`, `a b`, `--tag`, `x&y`. Viết Bash array và gọi executable đã xác minh bằng `"${args[@]}"`. Vì sao không dùng `eval`?

### Bài O — `printf` vs `echo`

`echo -e` khác nhau giữa shells như thế nào? Vì sao `printf '%s\n' "$value"` tốt hơn `printf "$value"` với dữ liệu không tin cậy?

### Bài P — PowerShell quotes

So sánh `'it''s okay'`, `"Hello $name"` và PowerShell backtick. Vì sao `\"` không phải giải pháp phổ quát cho dấu quote trong PowerShell?

### Bài Q — PowerShell here-strings

Phân biệt `@' ... '@` với `@" ... "@`. Với nội dung chứa `$()` literal, dùng kiểu nào? Vì sao phải kiểm tra newline khi serializing exact bytes?

### Bài R — Native argv trên Windows

Tại sao PowerShell argument array đúng vẫn có thể bị một `.cmd` nhận sai quote hoặc `!`? Phân biệt `CreateProcessW`, PowerShell 7.3+ argument passing và CMD parser.

### Bài S — Windows CMD metacharacters

Một filename chứa `&`, `%`, `!` và spaces. Vì sao không dùng escape Bash cho CMD? Khi nào delayed expansion trở thành một vấn đề?

### Bài T — SSH nhiều tầng

Local Bash gọi SSH remote shell với `$HOME`. Dựa vào quote local/remote, biến được expand ở máy nào? Vẽ parser boundary trước khi đề xuất sửa.

### Bài U — JSON với Windows path

Tại sao một JSON string `"C:\\Reports\\Q4.csv"` chứa hai backslash trong source? Sau JSON parse, nó còn bao nhiêu? Chuyện gì xảy ra nếu source text đi vào shell string?

### Bài V — CSV multiline

Một quoted CSV field chứa newline. Vì sao một parser `for line in file` có thể đếm sai record? Cần test dialect, encoding và row count thế nào?

### Bài W — Unicode normalization

Hai filename trông như `é.txt` nhưng một dùng U+00E9, một dùng U+0065 U+0301. Quoting đúng có giải quyết việc không tìm thấy file không? Cần so code points/normalization ra sao?

### Bài X — Git checkout sang Windows

Một repo Linux có script LF, nhưng checkout/volume mount thành CRLF trong container. Nêu cách kiểm tra bytes và đặt policy line endings **chỉ cho shell scripts**, tránh thay binary files.

### Bài Y — Artifact hash đổi

Một PowerShell job dùng `Get-Content -Raw` rồi `Set-Content` để copy file. Hash thay đổi. Hãy nêu BOM, encoding, newline cuối, normalization và decoder/encoder là những yếu tố cần kiểm tra.

### Bài Z — Runbook tổng hợp

Một hệ có Bash Linux CI, PowerShell trên Windows, CMD wrapper và job SSH remote. Tên file có dấu cách và tiếng Việt; artifact JSON/CSV có newline; một số file được checkout CRLF.

Hãy xây kế hoạch:

1. Thu lệnh lỗi và exit status trong đúng context, không log secrets.
2. Giữ bytes gốc, xem hex BOM/CR/LF/NUL.
3. Xác minh file format, expected encoding và newline policy.
4. Xác định interpreter/engine version thực.
5. Vẽ các parser boundaries Bash → CMD/PowerShell → native/SSH.
6. Thử ASCII, Unicode, spaces và quotes **tách từng nhóm**.
7. Đo argc/argv count/order/value bằng inspector an toàn.
8. Kiểm tra native output encoding, stderr và terminal renderer.
9. Dùng strict decode và parser JSON/CSV theo contract.
10. Chuyển file text vào **file đích mới**, không sửa binary/production.
11. So schema/record count/hash và code points sau sửa.
12. Thêm regression tests cho Windows/Linux, CI/container và SSH.

Giải thích vì sao **chỉ thêm dấu nháy**, **chỉ đổi code page** hoặc **chỉ chuyển cả repository sang LF** đều có thể sửa sai tầng và làm lỗi nặng hơn.

**Kết quả cần đạt:** người học biết nhận diện và tách biệt lỗi **encoding/decoding, newline và quoting**, quan sát bytes bằng hex thay vì chỉ nhìn terminal, hiểu BOM/UTF-8/UTF-16/legacy code page, CRLF/LF/CR và Unix shebang, phân biệt Bash/PowerShell/CMD syntax cùng ranh giới parser khi đi qua SSH/CI/Docker, kiểm tra argv và output bytes, xử lý file CSV/JSON đúng format, chọn cách chuyển đổi có backup, và xây runbook khắc phục có bằng chứng, ít tác động, dễ kiểm thử.
