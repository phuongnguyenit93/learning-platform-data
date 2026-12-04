# Mã hóa của terminal, tệp và chương trình không nhất thiết giống nhau

Một đồng nghiệp gửi tệp CSV có tiêu đề `Họ tên,Địa chỉ`. Bạn mở tệp trong editor và thấy tiếng Việt bình thường. Nhưng khi chạy lệnh đọc trong terminal, màn hình lại hiện `Há» tÃªn` hoặc các dấu `�`. Ngược lại, cùng một chương trình in đúng tiếng Việt khi chạy trực tiếp nhưng xuất ra tệp bằng redirection rồi mở lại thì bị lỗi. Nguyên nhân **không nhất thiết là dữ liệu gốc đã hỏng**: có thể mỗi điểm trong đường đi đang dùng một **mã hóa (encoding)** khác nhau.

Trong chương **Ngôn ngữ và mã hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này tập trung vào sự khác biệt giữa **encoding của terminal, của tệp và của chương trình**. Đây là kiến thức nền để dùng shell, đường dẫn, quoting, biến môi trường, stdin/stdout, pipeline và script ổn định trên Windows, Linux/macOS, Bash và PowerShell.

> **Phạm vi thực hành:** Những ví dụ quan sát bằng PowerShell/.NET, `locale`, `chcp`, `od` hoặc `Format-Hex` được giải thích theo đúng nền tảng. Các ví dụ ghi/chuyển mã tệp cần thực hiện trên **bản sao đã được phép**; không ghi đè dữ liệu công việc chỉ để thử encoding. Các phiên bản PowerShell, code page, môi trường locale và chương trình native có thể khác nhau, vì vậy phải kiểm chứng trên runtime đích.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **byte**, Unicode code point, ký tự hiển thị và cách encode/decode dữ liệu.
- Vẽ được các ranh giới giữa **tệp → chương trình → pipe → terminal** và chỉ ra encoding phải được thống nhất ở đâu.
- Giải thích các hiện tượng **mojibake**, ký tự thay thế `�`, ô vuông do font và hiện tượng không mất dữ liệu dù hiển thị sai.
- Nhận diện UTF-8, UTF-8 với BOM, UTF-16LE/BE và một số legacy code pages bằng dấu hiệu phù hợp, đồng thời hiểu giới hạn của việc đoán encoding.
- Phân biệt terminal encoding, Windows console code pages, locale của Unix và encoding được chương trình chọn.
- Hiểu cách Bash pipe bytes, còn PowerShell chuyển object và text qua các lớp xử lý; lý do redirection có thể đổi encoding.
- Biết khác biệt thường gặp giữa **Windows PowerShell 5.1** và **PowerShell 7+**, bao gồm thay đổi native redirection từ PowerShell 7.4.
- Dùng các lệnh **chỉ đọc** để kiểm tra bytes, môi trường và cấu hình trước khi quyết định chuyển mã.
- Thiết kế workflow ghi/đọc UTF-8 nhất quán, giữ nguyên byte khi yêu cầu và sao lưu trước khi convert.
- Tránh nhầm **encoding** với **newline**, **locale**, **font**, **Unicode normalization** và **quyền truy cập**.

## 2. Mô hình tổng thể: một dòng chữ đi qua nhiều lớp

Giả sử một ứng dụng đọc tệp `names.txt` rồi in nội dung ra màn hình:

```text
  Tệp trên đĩa
  +---------------------+
  | Các BYTES cụ thể    |
  | (ví dụ UTF-8)       |
  +---------------------+
            |
            | file reader CHỌN encoding để decode
            v
  Chương trình
  +---------------------+
  | Chuỗi ký tự / text  |
  | Unicode trong bộ nhớ|
  +---------------------+
            |
            | stdout writer CHỌN encoding để encode
            v
  Stdout / pipe / console
  +---------------------+
  | Bytes hoặc objects  |
  | tùy tầng kết nối    |
  +---------------------+
            |
            | Terminal / shell / host decode, render
            v
        Ký tự hiển thị
```

**Không có quy luật bắt buộc** rằng file reader, stdout writer và terminal sẽ tự chọn cùng encoding. Một ứng dụng có thể đọc UTF-8, in theo Windows legacy code page, còn terminal mong UTF-8; hoặc ngược lại.

### 2.1. Bốn câu hỏi cần trả lời khi thấy lỗi

1. **Nguồn bytes:** tệp hoặc chương trình tạo dữ liệu bằng encoding nào?
2. **Bên đọc bytes:** chương trình dùng encoding nào để decode nguồn?
3. **Bên ghi bytes:** khi in stdout, ghi file hoặc pipe, chương trình dùng encoding nào để encode?
4. **Bên nhận/render:** terminal, editor hoặc consumer dùng encoding/font nào để giải thích và vẽ nội dung?

Chỉ cần **một cặp encode/decode không khớp** là văn bản có thể hiển thị sai. Sửa font trong khi decoder đã đọc sai bytes thường không giải quyết được mojibake.

### 2.2. Ba cách nối chương trình có thể hoạt động khác nhau

| Đường đi | Dạng dữ liệu ở ranh giới | Điểm quyết định encoding |
| --- | --- | --- |
| Native program A → pipe Unix → native B | Chủ yếu là **byte stream** | Chính A encode và B decode |
| PowerShell cmdlet → PowerShell cmdlet | Thường là **objects .NET**, không đơn thuần bytes | Khi nhập/xuất từ file, console hoặc native app |
| Native app → shell redirect → tệp | Có thể là raw bytes hoặc bị shell decode/re-encode tùy shell/phiên bản | Cách shell triển khai redirection |

Đây là lý do cùng cú pháp `>` không bảo đảm **cùng bytes đầu ra** giữa Bash, Windows PowerShell 5.1 và PowerShell 7.4.

## 3. Bytes, Unicode và glyph: ba khái niệm khác nhau

Một câu như `Đà Nẵng` là văn bản mà người đọc nhận biết. Máy cần biểu diễn nó thành nhiều tầng:

- **Unicode code point:** số định danh ký tự trừu tượng, ví dụ `U+00E9` cho chữ `é`.
- **Encoding:** quy tắc chuyển một chuỗi code points thành bytes và ngược lại, ví dụ UTF-8, UTF-16.
- **Glyph/font:** hình vẽ ký tự trên màn hình, có thể khác nhau giữa phông chữ hoặc bị thiếu glyph.

Ví dụ:

```text
Ký tự trừu tượng:             é (U+00E9)
UTF-8 bytes:                 C3 A9
UTF-16LE bytes:              E9 00
Windows-1252 byte:           E9  (trong mapping tương ứng)
```

Không phải encoding nào cũng biểu diễn được mọi ký tự Unicode. Ví dụ Windows-1252 không biểu diễn đầy đủ chữ tiếng Việt và nhiều hệ chữ khác.

### 3.1. UTF-8 có độ dài biến thiên

UTF-8 mã hóa một Unicode scalar value thành **1 đến 4 bytes**. Ký tự ASCII thông thường có byte giống ASCII; ký tự ngoài ASCII có thể cần nhiều bytes:

```text
"A"      → UTF-8: 41
"é"      → UTF-8: C3 A9
"Đ"      → UTF-8: C4 90
"😀"     → UTF-8: F0 9F 98 80
```

**Đếm byte không phải đếm ký tự.** Số code points cũng chưa chắc bằng số *grapheme clusters* (những cụm mà người dùng nhìn như một ký tự). Điều này quan trọng khi cắt chuỗi, giới hạn độ dài tên file hay căn cột trong terminal.

### 3.2. Một chữ hiển thị có thể có nhiều biểu diễn Unicode

Hai chuỗi sau thường **trông giống nhau**:

```text
é             U+00E9              (precomposed)
e + ◌́         U+0065 U+0301       (combining sequence)
```

Chúng có **chuỗi code points và bytes UTF-8 khác nhau**. Unicode normalization như NFC/NFD có thể tạo dạng chuẩn khi cần, nhưng **normalization không phải encoding conversion**.

Một phép so sánh bytes, hash hoặc tên file theo byte có thể phân biệt hai chuỗi dù nhìn giống; hành vi so sánh/canonicalization còn tùy filesystem, locale và chương trình.

### 3.3. Font bị thiếu glyph khác giải mã sai

- **Thiếu glyph:** dữ liệu đã được decode đúng, nhưng font không vẽ được ký tự, thường xuất hiện ô trống/ô vuông hoặc hình thay thế của font.
- **Mojibake:** bytes được decode theo encoding sai, tạo các ký tự **khác nhưng vẫn hợp lệ**, ví dụ `Ã©` thay vì `é`.
- **Replacement character:** decoder gặp dữ liệu không hợp lệ theo encoding được chọn và thay phần lỗi bằng `�` (`U+FFFD`) trong chế độ thay thế.

Đừng sửa encoding một cách mù quáng chỉ vì thấy ô vuông trong terminal: trước tiên kiểm tra code points/bytes và khả năng hiển thị của font.

## 4. Vì sao UTF-8 bytes có thể thành `Ã©`?

Ký tự `é` được encode UTF-8 thành hai bytes:

```text
UTF-8 encode:
  é → C3 A9

ĐÚNG: UTF-8 decode
  C3 A9 → é

SAI: Windows-1252 decode
  C3    → Ã
  A9    → ©
  Kết quả → Ã©
```

Đây là **mojibake**: bytes không nhất thiết hỏng, nhưng bên đọc hiểu sai bảng mã. Với tiếng Việt, lỗi có thể dài hơn vì nhiều ký tự cần hai hoặc ba bytes UTF-8.

### 4.1. Thử hoàn toàn trong bộ nhớ bằng PowerShell/.NET

```powershell
$text = 'é'
$bytes = [Text.Encoding]::UTF8.GetBytes($text)
$hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '

$correct = [Text.Encoding]::UTF8.GetString($bytes)
$wrong = [Text.Encoding]::GetEncoding(1252).GetString($bytes)

[pscustomobject]@{
    BytesHex = $hex
    Correct  = $correct
    Wrong    = $wrong
}
```

Kết quả **khi Windows-1252 được hỗ trợ**: `BytesHex = C3 A9`, `Correct = é`, `Wrong = Ã©`. Thử nghiệm chỉ chuyển đổi **mảng byte trong bộ nhớ**, không đọc hoặc ghi file.

### 4.2. Encode sai có thể làm mất dữ liệu

Không phải mọi lỗi đều sửa được bằng “chọn lại encoding lúc mở file”. Nếu một chương trình đã decode sai rồi **ghi đè tệp** bằng kết quả chứa `�`, byte gốc có thể đã bị mất. Tương tự, encode một ký tự không biểu diễn được bằng legacy encoding có thể thay nó bằng `?` theo fallback.

Vì vậy:

1. **Đừng overwrite file nguồn** trước khi xác định encoding.
2. Lưu **bản bytes gốc** và công cụ/encoding đã dùng.
3. Xem thử trước bằng read-only inspection.
4. Chỉ chuyển mã trên **bản sao**, đối chiếu byte và nội dung.

### 4.3. Decode đúng không đồng nghĩa render đúng

Một chương trình có thể decode bytes thành đúng Unicode rồi in lên terminal không hỗ trợ glyph tương ứng. Khi đó text trong bộ nhớ đúng nhưng giao diện sai. Cần phân tách **độ chính xác của dữ liệu** với **khả năng render của terminal**.

## 5. Encoding của tệp: thông tin không luôn có sẵn trong bytes

Một tệp văn bản bình thường chỉ chứa bytes. **Phần lớn tệp không có trường metadata bắt buộc nói “tôi là UTF-8”**. Phần mềm chọn encoding theo hợp đồng định dạng, tham số, BOM nếu có, quy tắc mặc định hoặc phép đoán.

| Dạng dữ liệu | Dấu hiệu thường gặp | Giới hạn |
| --- | --- | --- |
| UTF-8 **không BOM** | Các chuỗi bytes hợp lệ theo UTF-8 | Bytes toàn ASCII cũng hợp lệ với nhiều encoding khác; hợp lệ không chứng minh ý định |
| UTF-8 **có BOM** | Ba bytes đầu `EF BB BF` | BOM chỉ là dấu hiệu; chương trình có thể xem BOM là ký tự `U+FEFF` nếu không xử lý |
| UTF-16LE **có BOM** | Hai bytes đầu `FF FE` | Không nhầm với UTF-32LE `FF FE 00 00`; cần xem thêm cấu trúc |
| UTF-16BE **có BOM** | Hai bytes đầu `FE FF` | Không phải định dạng mặc định của mọi phần mềm |
| Legacy single-byte code pages | Có thể chứa byte ngoài ASCII như `E9` | Thường **không tự phân biệt đáng tin** chỉ từ byte |
| Dữ liệu nhị phân | Có thể chứa byte `00`, dãy control hoặc magic bytes | **Không phải mọi byte `00` đều chứng minh file nhị phân**; UTF-16LE có thể chứa nhiều `00` |

### 5.1. BOM là gì?

**Byte Order Mark** là dấu đặc biệt ở đầu một số tệp Unicode:

```text
UTF-8 BOM     EF BB BF
UTF-16 LE     FF FE
UTF-16 BE     FE FF
UTF-32 LE     FF FE 00 00
UTF-32 BE     00 00 FE FF
```

Trong UTF-16/UTF-32, BOM giúp biểu thị byte order (*endian*). Trong UTF-8 không có vấn đề endian; BOM là một **signature tùy chọn**, không bắt buộc và đôi khi gây rắc rối với chương trình vốn không mong BOM.

Ví dụ một script hoặc CSV reader không loại bỏ UTF-8 BOM có thể coi tên cột đầu tiên chứa `U+FEFF`:

```text
Tưởng là: "name"
Thực là: U+FEFF + "name"
```

Khi đó truy vấn cột `"name"` có thể thất bại dù bạn nhìn header thấy giống nhau.

### 5.2. Không có BOM không đồng nghĩa không phải UTF-8

UTF-8 hiện đại thường **không có BOM**. Một tệp chỉ chứa `A-Z`, số và dấu câu ASCII có cùng bytes trong UTF-8 và nhiều legacy code pages, nên không thể xác định encoding từ phần dữ liệu đó một cách chắc chắn.

Hợp đồng định dạng mới là nguồn tin cậy hơn: ví dụ API nói rõ `Content-Type ... charset=utf-8`, repository chuẩn hóa UTF-8, hoặc công cụ tạo file công bố encoding của output.

### 5.3. UTF-16LE thường gây hiểu nhầm khi xem raw

Chuỗi ASCII `AB` trong UTF-16LE không BOM có bytes:

```text
41 00 42 00
```

Một công cụ ngầm giả định UTF-8/ASCII có thể hiển thị ký tự NUL xen kẽ hoặc xử lý như “binary”. Đây là lỗi **đọc sai mã**, không nhất thiết file bị hỏng.

### 5.4. Tệp có thể không dùng một encoding thống nhất

Một tệp lỗi có thể được tạo bằng cách nối raw bytes từ hai nguồn khác nhau, ví dụ phần đầu UTF-8, phần sau Windows-1252. Khi đó việc chọn **một encoding duy nhất cho toàn tệp** không tự khôi phục đúng mọi đoạn. Cần xác định nguồn dữ liệu, ranh giới ghép và sửa quy trình tạo dữ liệu, không chỉ thử nhiều encoding trong editor.

## 6. Encoding của terminal: đường nhập và đường xuất

Một terminal emulator hoặc console host nhận bytes/chuỗi điều khiển từ chương trình và **render** thành ký tự. Tầng terminal cũng chuyển input bàn phím thành dữ liệu gửi cho tiến trình.

Hai hướng khác nhau:

```text
  Bàn phím → terminal → stdin của chương trình
       input encoding / console input APIs

  stdout của chương trình → terminal → màn hình
       output encoding / console output APIs / font
```

**Input encoding không bắt buộc giống output encoding.** Trong các môi trường Windows truyền thống còn có console input code page và output code page; một native program có thể dùng API wide-character, một chương trình khác dùng APIs/bytes phụ thuộc code page.

### 6.1. Terminal không thay đổi bytes đã lưu trong file

Nếu editor đang mở tệp UTF-8 trên đĩa, thay font hoặc cấu hình terminal **không tự chuyển mã file**. Ngược lại, chỉ đổi encoding khi lưu file không tự buộc chương trình native hiện tại thay cách encode stdout.

| Thay đổi | Ảnh hưởng trực tiếp | Không tự làm |
| --- | --- | --- |
| Chọn font có glyph tiếng Việt | Cách vẽ ký tự đã được decode | Sửa bytes UTF-8 bị decode theo code page sai |
| Chọn encoding khi mở file trong editor | Cách editor decode bytes | Thay encoding của chương trình in stdout |
| Chọn encoding khi **lưu** file | Bytes mới trong tệp | Đồng bộ tất cả terminal/consumer |
| Đổi console code page | Một phần cách console/apps tương tác với byte text | Chuyển mã file trên đĩa hoặc sửa mọi app |
| Đổi locale | Quy tắc ngôn ngữ, đôi khi chọn charset cho ứng dụng | Bắt mọi chương trình dùng UTF-8 |

### 6.2. Terminal hiện đại thường dùng UTF-8, nhưng chương trình có thể không

Nhiều terminal Linux/macOS và ứng dụng terminal hiện đại được cấu hình theo UTF-8. Tuy nhiên, chương trình C/native có thể dùng locale khác, tự chọn legacy encoding hoặc ghi raw bytes tùy ý.

Ví dụ:

```text
Native tool → phát bytes Windows-1252 E9
Terminal    → decode UTF-8
Kết quả     → invalid UTF-8 hoặc ký tự thay thế
```

Lúc này đổi font không thể biến byte `E9` đơn lẻ thành `é` theo UTF-8, bởi UTF-8 của `é` yêu cầu `C3 A9`.

### 6.3. Control sequences không phải ký tự văn bản thông thường

Terminal có thể xử lý những bytes đặc biệt cho điều khiển hiển thị (escape sequences, màu, xóa dòng, con trỏ). Khi redirect stdout ra file, những control bytes đó có thể vẫn còn, dẫn đến “rác” khi mở file bằng editor không diễn giải escape sequences.

Đây không hẳn là lỗi encoding. Cần phân biệt **điều khiển terminal** với **dữ liệu ký tự** và yêu cầu chương trình xuất dạng plain text/không màu khi dùng để trao đổi dữ liệu.

## 7. Encoding bên trong chương trình: đọc và ghi có thể độc lập

Một chương trình có nhiều điểm chọn encoding:

```text
  File input     --decode A-->  Strings trong chương trình
  Network input  --decode B-->  Strings trong chương trình
  Stdin bytes    --decode C-->  Strings trong chương trình

  Strings trong chương trình --encode D--> Stdout bytes
  Strings trong chương trình --encode E--> Stderr bytes
  Strings trong chương trình --encode F--> File output
```

A đến F **không nhất thiết trùng nhau**. Ví dụ một chương trình đọc CSV Windows-1258, xử lý text Unicode, in UTF-8 và ghi báo cáo UTF-16LE. Khi giao tiếp giữa các chương trình, bạn cần biết **hợp đồng tại từng ranh giới** thay vì chỉ hỏi “ứng dụng hỗ trợ Unicode không?”.

### 7.1. Unicode string trong bộ nhớ không đồng nghĩa UTF-8 bytes

PowerShell sử dụng chuỗi .NET (`System.String`), thường được biểu diễn bên trong bằng các **UTF-16 code units**. Nhưng khi chuỗi đó đi ra **file, pipe native hoặc terminal**, sẽ cần một encoding/output API phù hợp.

Do đó:

```powershell
$message = 'Tiếng Việt'
```

không tự có nghĩa stdout hoặc file được ghi ra bằng UTF-8. Điều đó phụ thuộc cmdlet, native redirection, phiên bản PowerShell và các tham số encoding.

### 7.2. File reader và file writer không tự thoả thuận

Nếu file chứa UTF-8 bytes mà chương trình chọn Windows-1252 khi mở:

```text
Bytes file UTF-8 → Decode Windows-1252 → Text sai
                                     |
                           Encode UTF-8 → File mới
```

File mới là UTF-8 **về mặt bytes**, nhưng nội dung chữ đã sai ngay từ bước decode. “Lưu lại dưới UTF-8” không đủ để sửa.

### 7.3. Vì sao lỗi có thể chỉ xuất hiện khi redirect?

Một số chương trình kiểm tra stdout là **TTY/console** hay **pipe/file**:

- Khi là terminal, nó có thể dùng API Unicode/console đặc thù.
- Khi redirect ra pipe, nó có thể encode theo locale, một code page hoặc cấu hình khác.
- Nó có thể bỏ mã màu, thay buffering hoặc chọn format machine-readable.

Vì thế, kết quả của `tool` và `tool > output.txt` **có thể khác ngay từ chương trình nguồn**, chưa cần tính đến shell xử lý redirection. Muốn chẩn đoán, so sánh bytes/raw output trong từng đường chạy, không mặc định tất cả tool phát cùng một stream.

### 7.4. Stderr có thể có encoding khác stdout

Một ứng dụng có thể viết thông báo lỗi tiếng Việt qua một library khác với library ghi dữ liệu stdout, hoặc ghi trực tiếp lên console. Nếu bạn gộp `2>&1`, ranh giới output/error có thể khiến một decoder phải xử lý dữ liệu từ **hai nguồn encoding khác nhau**.

Không được coi “mọi output của cùng chương trình đều UTF-8” là một định luật. Đối với script cần log chuẩn, hãy **công bố encoding và format của cả stdout/stderr** hoặc lưu log theo một giao thức thống nhất.

## 8. Bash và Unix: pipe chuyển bytes, locale cung cấp ngữ cảnh

Trong mô hình Unix, một pipeline native điển hình:

```bash
producer | consumer
```

nối file descriptors bằng pipe, chuyển **byte stream**, không tự gửi metadata encoding và không tự chuyển đổi từ UTF-8 sang ISO-8859-1.

```text
producer stdout [bytes] → kernel pipe [bytes] → consumer stdin
```

Nếu `producer` phát UTF-8 nhưng `consumer` decode theo locale legacy, kết quả vẫn có thể sai dù **pipe hoạt động hoàn toàn đúng**.

### 8.1. Locale ảnh hưởng lựa chọn của một số chương trình

Trên hệ POSIX/Unix, các biến như:

```bash
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
```

cung cấp ngữ cảnh locale. `LC_CTYPE` liên quan **phân loại ký tự và mã hóa nhiều byte**; `LC_COLLATE` liên quan sắp xếp; `LC_MESSAGES` liên quan ngôn ngữ thông báo, khi được hỗ trợ.

Mức ưu tiên thường có `LC_ALL` ghi đè các nhóm LC_*, sau đó biến nhóm cụ thể, rồi `LANG`. Chi tiết còn phụ thuộc thư viện locale và chương trình. **Một ứng dụng có thể bỏ qua locale hoặc cho phép option encoding riêng**.

### 8.2. Quan sát locale và charset

Trong môi trường có tiện ích `locale`:

```bash
locale
locale charmap
```

`locale charmap` thường in tên charset đang được locale chọn (ví dụ `UTF-8`), nhưng không phải cam kết mọi chương trình đang encode stdout bằng charset đó.

Nếu môi trường chỉ có locale `C` hoặc `POSIX`, chương trình có thể xử lý chuỗi ký tự ngoài ASCII theo quy tắc khác hoặc báo lỗi. Trên nhiều Linux hiện đại còn có `C.UTF-8`, nhưng **không phải mọi hệ Unix đều cung cấp tên locale này**.

### 8.3. Ví dụ ép locale riêng cho một lời gọi

Với một chương trình có behavior phụ thuộc locale:

```bash
LC_ALL=C some_command
```

đặt `LC_ALL=C` cho **lời gọi đó** theo quy tắc shell, không phải một cấu hình vĩnh viễn. Nó có thể thay đổi **collation, messages, phân loại ký tự và encoding expectations**; không nên coi đây là mẹo “sửa mọi UTF-8 lỗi”.

Nếu cần UTF-8, chọn **một locale UTF-8 thực sự có trên máy** và kiểm tra với `locale -a` (nếu công cụ hỗ trợ). Đừng hardcode `en_US.UTF-8` hoặc `vi_VN.UTF-8` trong script đa hệ mà không có fallback hợp lý.

### 8.4. `LC_COLLATE` ảnh hưởng thứ tự, không phải bytes UTF-8

Một lệnh `sort` có thể cho thứ tự khác theo locale dù nhận cùng một file UTF-8. Đây là **quy tắc so sánh/sắp xếp văn bản**, không có nghĩa bytes đầu vào được chuyển mã.

Tương tự, `grep`, biểu thức chính quy, `tr`, `awk` hoặc công cụ phân tách ký tự có thể có hành vi khác khi locale xác định khái niệm ký tự nhiều byte.

## 9. Windows: console code page và code page của ứng dụng

Windows có lịch sử dài về **legacy code pages**. Trong đó cần phân biệt:

- **Console input code page**: được một số APIs/chương trình dùng để giải thích dữ liệu nhập vào console.
- **Console output code page**: được một số APIs/chương trình dùng để hiển thị dữ liệu dạng bytes qua console.
- **Windows ANSI code page** (ACP) và **OEM code page**: những bảng mã mà ứng dụng legacy có thể sử dụng cho một số API hoặc dữ liệu.
- **Encoding của file** do ứng dụng chọn: có thể là UTF-8, UTF-16LE hoặc code page riêng, không nhất thiết giống console.

Khái niệm “ANSI” trong tài liệu Windows thường chỉ **Windows legacy code page hiện hành**, **không phải một encoding duy nhất có tên ANSI**. Tương tự, “OEM” chỉ lớp code page của môi trường legacy, không tự đồng nghĩa UTF-8.

### 9.1. Xem code page console từ CMD

Trong Command Prompt:

```bat
chcp
```

Khi không truyền đối số, `chcp` hiển thị **active console code page** theo công cụ Windows; ví dụ có thể thấy `437`, `850`, `1258` hoặc `65001` tùy môi trường. `65001` thường biểu thị UTF-8.

Lệnh `chcp` **không đổi encoding của file**, không đọc nội dung file và không cho biết mọi chương trình đang dùng code page nào.

### 9.2. Xem encoding console từ PowerShell

Trong một PowerShell console có stream tương thích:

```powershell
[Console]::InputEncoding.WebName
[Console]::InputEncoding.CodePage
[Console]::OutputEncoding.WebName
[Console]::OutputEncoding.CodePage
```

Khi PowerShell được host bởi chương trình không cung cấp console theo cách thông thường, những thuộc tính này có thể khác dự kiến hoặc không phải là biểu diễn trọn vẹn của terminal thực tế. **Không đánh đồng thông số .NET với encoding của từng native executable**.

### 9.3. `chcp 65001` không phải phép chuyển mã dữ liệu

Một số hướng dẫn đề nghị:

```bat
REM CÓ TÁC DỤNG THAY ĐỔI ACTIVE CONSOLE CODE PAGE:
chcp 65001
```

Đây là **ví dụ minh họa**, không yêu cầu thực thi trên phiên làm việc đang dùng. Nó chọn UTF-8 làm code page console ở môi trường phù hợp, nhưng:

- Không chuyển đổi một tệp Windows-1258 hoặc UTF-16 thành UTF-8.
- Không bắt mọi chương trình native chuyển encoding nội bộ sang UTF-8.
- Không sửa Windows ANSI code page dùng bởi tất cả ứng dụng.
- Có thể làm công cụ legacy đang dùng code page khác hiển thị/nhận input sai.
- Không bảo đảm console font có đủ glyph hay redirection qua shell khác sẽ giữ nguyên bytes.

Nếu cần làm việc với công cụ cũ, hãy kiểm tra **tài liệu encoding của công cụ và code page mà nó thực sự dùng**, rồi thử trong một console độc lập trước khi thay cấu hình.

### 9.4. CMD `type` và `echo` không phải bộ decode file đa năng

Trong CMD:

```bat
type sample.txt
```

`type` chủ yếu đưa nội dung tệp ra console/output; đừng coi lệnh đó là bộ **tự nhận diện mọi encoding**. Tệp UTF-16LE, UTF-8 không BOM, legacy code pages và tệp có control bytes có thể hiển thị khác nhau hoặc không thể giải thích đúng chỉ từ `type`.

`echo` trong CMD phát văn bản từ command processor theo đường output của nó; khi redirect, bytes có thể phụ thuộc **cách CMD và console APIs mã hóa văn bản**. Không suy rằng `echo Tiếng Việt > output.txt` luôn tạo UTF-8.

## 10. PowerShell: cùng là ghi text nhưng mặc định có thể khác

PowerShell vừa xử lý **objects**, vừa có nhiều cmdlet ghi/đọc file. Quy tắc encoding khác nhau theo **phiên bản** và **cmdlet**.

### 10.1. Windows PowerShell 5.1: các mặc định không thống nhất

Theo tài liệu `about_Character_Encoding` của Microsoft, các trường hợp phổ biến của **Windows PowerShell 5.1**:

| Thao tác | Mặc định thường gặp khi tạo tệp mới |
| --- | --- |
| `Out-File` và PowerShell `>`/`>>` | UTF-16LE **có BOM** |
| `Set-Content` / `Add-Content` vào tệp mới hoặc rỗng | Windows **ANSI** legacy code page (`Default`) |
| `Export-Csv` mặc định | ASCII |
| `-Encoding UTF8` trong nhiều cmdlet của PS5.1 | UTF-8 **có BOM** |
| `Get-Content` đọc file **không BOM** | Thường giả định Windows ANSI code page |

Đây là lý do hai câu lệnh có vẻ giống nhau không nhất thiết tạo cùng bytes trong PS5.1:

```powershell
# CHỈ MINH HỌA: nếu chạy sẽ tạo/ghi file.
'Tiếng Việt' | Out-File -FilePath 'a.txt'
'Tiếng Việt' | Set-Content -LiteralPath 'b.txt'
```

`a.txt` có thể là UTF-16LE với BOM; `b.txt` có thể dùng legacy code page không biểu diễn đủ ký tự. **Không chạy trên đường dẫn có file quan trọng**, vì cả hai có thể ghi đè.

### 10.2. PowerShell 7+: UTF-8 không BOM là hướng mặc định

Trong PowerShell 7+ hiện đại, các cmdlet ghi text thường mặc định **UTF-8 không BOM** (`utf8NoBOM`). Câu lệnh:

```powershell
# CHỈ MINH HỌA: có tạo file nếu chạy.
'Tiếng Việt' | Set-Content -LiteralPath 'message.txt'
```

có thể tạo **bytes khác** câu lệnh cùng cú pháp trên Windows PowerShell 5.1. Vì vậy, một script chạy được trên PS7 không chắc chạy đúng encoding trên PS5.1 nếu dùng mặc định.

### 10.3. `-Encoding utf8` cũng khác theo phiên bản

| Mục đích | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| `-Encoding UTF8` | Thường ghi UTF-8 **có BOM** | Thường ghi UTF-8 **không BOM** |
| `-Encoding Unicode` | UTF-16LE | UTF-16LE |
| `-Encoding Default` | Windows ANSI code page | Không nên suy có cùng tùy chọn/ý nghĩa trong bản hiện đại |
| `-Encoding utf8BOM` | Không mặc định có enum value này | Có lựa chọn tường minh |
| `-Encoding utf8NoBOM` | Không mặc định có enum value này | Có lựa chọn tường minh |

Nếu hệ thống nhận yêu cầu **UTF-8 không BOM chính xác**, nên ghi rõ **phiên bản PowerShell được hỗ trợ** hoặc chọn API .NET với `UTF8Encoding(false)`; đừng dựa mù quáng vào chuỗi tham số giống nhau giữa PS5.1/PS7.

### 10.4. Kiểm tra phiên bản thực tế

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition

Get-Command -Name Get-Content, Set-Content, Out-File
```

Các lệnh chỉ quan sát. Việc thấy cmdlet hiện diện không bảo đảm tham số và encoding defaults giống nhau: phải dùng tài liệu **đúng phiên bản** và kiểm tra trên một bản sao thử.

### 10.5. Script PowerShell chứa Unicode cũng có encoding nguồn

Một file `.ps1` viết bằng UTF-8 **không BOM** và có literal tiếng Việt có thể được PowerShell 7+ đọc đúng, trong khi **Windows PowerShell 5.1** có thể giả định legacy ANSI encoding cho script không BOM và hiểu sai literal.

Nếu phải hỗ trợ **PS5.1 và non-ASCII trong source code**, một lựa chọn tương thích thường dùng là lưu script bằng **UTF-8 có BOM**. Nhưng một số công cụ Unix không xử lý BOM tốt ở đầu file, đặc biệt script có shebang. Cần quyết định theo **runtime đích**, không áp một kiểu tệp cho mọi hệ thống.

### 10.6. Append không nhất thiết giữ encoding cũ

Trong PS5.1, `Out-File -Append` và `>>` **không tự bảo đảm** cùng encoding với file đang có. Nếu tệp cũ được tạo bằng UTF-8 nhưng phần append được ghi theo UTF-16LE, ta có thể tạo ra file **trộn encoding**.

Không dùng append vào tệp có encoding chưa rõ. Kiểm tra bytes, chọn cách append có tham số encoding phù hợp và cân nhắc file mới thay vì ghi xen kẽ vào artifact cần đọc máy.

## 11. PowerShell với native programs: `$OutputEncoding` và console decoding

PowerShell pipeline giữa **cmdlets** thường chuyển objects. Nhưng khi một stage là chương trình native, sẽ xuất hiện **ranh giới bytes ↔ .NET strings** theo phiên bản.

```text
 PowerShell objects/text --encode--> native stdin
 native stdout bytes       --decode--> PowerShell text
```

Hai bước trên có thể dùng **những lựa chọn encoding khác nhau**.

### 11.1. `$OutputEncoding` thường liên quan dữ liệu gửi vào native stdin

Trong PowerShell:

```powershell
$OutputEncoding.WebName
$OutputEncoding.CodePage
```

Biến `$OutputEncoding` ảnh hưởng cách PowerShell encode **văn bản được pipe sang input của native applications** trong nhiều tình huống. Nó **không phải tham số chung quyết định encoding của mọi `Out-File` hoặc `Set-Content`**.

Trong Windows PowerShell 5.1, giá trị mặc định thường là ASCII; trong PowerShell 7+ hiện đại thường là UTF-8. Điều này giải thích tình huống:

```powershell
# MẪU, KHÔNG MẶC ĐỊNH "native_filter" CÓ TRÊN MÁY:
'Tiếng Việt' | native_filter
```

Khi PowerShell 5.1 gửi Unicode text qua một encoding ASCII không biểu diễn được tiếng Việt, dữ liệu có thể bị thay bằng ký tự fallback trước khi native app nhận.

### 11.2. `[Console]::OutputEncoding` có thể ảnh hưởng cách decode native output

Khi PowerShell nhận stdout bytes từ native application và biến chúng thành strings, encoding của console/output có thể được dùng như một phần cơ chế decode, tùy runtime và cách gọi.

```powershell
# Chỉ đọc cấu hình hiện tại:
$OutputEncoding.WebName
[Console]::OutputEncoding.WebName
```

**Đừng tự gán cả hai thành UTF-8 trong profile máy chung chỉ vì một tool bị lỗi.** Một native application có thể phát legacy bytes bất kể giá trị console, và việc thay console output code page có thể ảnh hưởng những chương trình khác.

### 11.3. Thay đổi quan trọng từ PowerShell 7.4

Từ **PowerShell 7.4**, khi **stdout của native command** được redirect bằng `>` sang file hoặc truyền qua một native-to-native byte pipeline tương ứng, PowerShell hỗ trợ **giữ nguyên byte stream** thay vì mặc định decode rồi re-encode thành text như các bản trước.

```text
PowerShell trước 7.4, đường đi native output thông thường:
  native bytes → decode thành string → encode → file/pipe

PowerShell 7.4+, một số đường native stdout phù hợp:
  native bytes → giữ bytes → file / stdin native khác
```

Đây là cải tiến quan trọng cho dữ liệu **binary** hoặc bytes có encoding không phải UTF-8. Nhưng **không thể mở rộng kết luận này cho mọi đường redirection**:

- Nếu native output được chuyển qua **PowerShell cmdlet xử lý text**, sẽ có decoding/encoding theo cơ chế tương ứng.
- Khi **gộp stderr vào stdout** (`2>&1`), cơ chế giữ nguyên byte stream có những giới hạn; các stream gộp có thể được xử lý như text.
- Các bản PowerShell trước 7.4 không tự có hành vi byte-preserving này.

Vì vậy, khi cần giữ raw bytes từ một chương trình native, phải xác nhận **phiên bản PowerShell, sơ đồ pipeline và việc có cmdlet chuyển đổi ở giữa**.

### 11.4. `Write-Output`, `>` và native stdout khác nhau

So sánh:

```powershell
# PowerShell cmdlet xuất object string:
Write-Output 'Tiếng Việt'

# Native application phát bytes theo chính ứng dụng:
& some-native-tool.exe
```

Hai lời gọi không cùng một dạng nguồn dữ liệu. Từ PowerShell 7.4, `native.exe > output.bin` có thể giữ bytes native trong điều kiện phù hợp; còn `Write-Output ... > output.txt` đi theo **PowerShell formatting / Out-File semantics**.

**Không trộn luận điểm:** “PowerShell 7.4 giữ bytes native redirection” **không có nghĩa mọi lệnh PowerShell dùng `>` đều bypass encoding**.

## 12. Newline, BOM, ký tự điều khiển và encoding là những vấn đề khác nhau

Khi một file nhìn “lỗi” trong terminal, đôi khi nguyên nhân không phải encoding:

| Dấu hiệu | Khả năng liên quan | Cần phân biệt |
| --- | --- | --- |
| `^M` ở cuối dòng trong một số công cụ Unix | Windows CRLF (`0D 0A`) | Đây là **newline convention**, không phải UTF-8 sai |
| Một dòng hiển thị như nhiều dòng bị chồng | Ký tự điều khiển, tab hoặc terminal width | Không đồng nghĩa decoder hỏng |
| `ï»¿` ở đầu file | BOM UTF-8 bị decode như Windows-1252 | Encoding mismatch ở byte đầu |
| `U+FEFF` ẩn ở tên cột đầu | UTF-8 BOM được decode thành ký tự nhưng không loại đi | Vấn đề xử lý BOM, không chỉ font |
| Nhiều byte `00` xen kẽ | Có thể là UTF-16LE | Không tự suy toàn file là binary |
| Ô vuông khi có emoji | Font hoặc terminal không đủ glyph | Byte và Unicode có thể vẫn đúng |
| `�` trong text sau khi đọc | Decoder gặp bytes không hợp lệ/đã có replacement | Cần so raw bytes để biết mất dữ liệu khi nào |

### 12.1. CRLF và LF là chuỗi ký tự xuống dòng

Các hệ thống dùng những quy ước phổ biến:

```text
Unix/Linux line ending:    LF      0A
Windows line ending:       CRLF    0D 0A
Legacy single CR:          CR      0D
```

Với UTF-8, các byte như trên biểu thị ký tự xuống dòng tương ứng. Nhưng nếu cùng ký tự được lưu bằng UTF-16LE, byte của CR/LF cũng đi kèm `00`.

**Đổi CRLF thành LF không phải chuyển từ Windows-1258 sang UTF-8.** Một công cụ có thể thực hiện cả hai, nhưng chúng là **hai thao tác độc lập** nên cần ghi rõ yêu cầu.

### 12.2. File có encoding đúng nhưng newline không đúng

Ví dụ, một file shell script UTF-8 có CRLF có thể gây trục trặc với shebang trên một số Unix, bởi ký tự CR có thể bị diễn giải như một phần của đường interpreter. Đổi newline đúng cách có thể sửa vấn đề **mà không cần đổi encoding**.

Ngược lại, tệp CSV UTF-8 dùng LF vẫn hợp lệ về Unicode; không nên đổi sang UTF-16LE chỉ vì công cụ Windows yêu cầu CRLF.

### 12.3. `UTF-8 BOM` trong shell script với shebang

Với script Unix:

```bash
#!/usr/bin/env bash
printf 'hello\n'
```

Hệ điều hành mong **`#!` ở bytes đầu tệp** cho shebang. Nếu tệp bắt đầu bằng UTF-8 BOM `EF BB BF` trước `#!`, shebang có thể không được kernel nhận như mong muốn khi file chạy trực tiếp.

Một số interpreter/editor có thể bỏ BOM khi tự đọc source; đó là hành vi **của interpreter**, không phải bảo đảm hệ điều hành luôn hiểu BOM ở đầu script executable.

## 13. Phân biệt các kiểu lỗi hiển thị tiếng Việt

### 13.1. Mojibake nhất quán

Ví dụ:

```text
Mong muốn:  Tiếng Việt
Hiển thị:  Tiáº¿ng Viá»t
```

Kiểu biến đổi `Ã`, `Â`, `á»`, `áº` thường gợi ý **UTF-8 bytes bị giải mã như một legacy code page**. Đây chỉ là **manh mối**, không đủ bằng chứng để kết luận chính xác code page nào.

Nếu vẫn giữ **raw bytes gốc**, có thể decode lại theo encoding đúng mà không mất dữ liệu. Nếu văn bản sai đã được ghi đè thành bytes mới qua nhiều lượt encode, quá trình phục hồi sẽ khó hơn.

### 13.2. Ký tự thay thế `�` / U+FFFD

Một decoder gặp byte sequence không hợp lệ có thể phát `U+FFFD`. Ví dụ byte `E9` đơn lẻ là chữ `é` trong Windows-1252, nhưng **không phải chuỗi UTF-8 hợp lệ** nếu đứng riêng. Decoder UTF-8 có chế độ replacement có thể hiển thị `�`.

Khi lỗi thay thế đã được **ghi lưu**, thông tin về byte gốc có thể không còn trong bản mới. Việc đổi font hoặc encode lại `�` bằng UTF-8 chỉ giữ ký tự thay thế, không tái tạo `é`.

### 13.3. Chữ đúng khi mở bằng editor, sai khi `type` hoặc `cat`

Phân tích theo từng điểm:

1. Editor đã chọn encoding file nào? Có hiển thị UTF-8/UTF-16/legacy code page không?
2. `cat`/`type` phát raw bytes hay ứng dụng đã decode/encode?
3. Terminal mong encoding nào?
4. File có BOM hoặc control bytes không?
5. Có chương trình nào chèn thêm conversion qua pipeline không?

Một editor có khả năng đoán encoding tốt hơn terminal; điều đó **không chứng minh file được lưu theo encoding editor đoán**. Nếu cần quyết định kỹ thuật, hãy xem raw bytes và hợp đồng định dạng.

### 13.4. Chữ đúng khi in trực tiếp, sai khi `>`

Đây có thể là khác biệt giữa:

- Native command in console qua wide-character API, nhưng ghi file qua byte stdout.
- Shell bắt output rồi **decode/re-encode** khi redirect.
- PowerShell version thay đổi mặc định `Out-File` hoặc giữ native byte stream.
- Chương trình tự đổi encoding vì nhận thấy stdout không phải terminal.

Đừng thử sửa bằng cách chạy nhiều lần `>` lên **cùng một tệp nguồn**. Hãy dùng những đầu ra thử khác nhau được đặt trong thư mục thử được phép và so byte.

### 13.5. Chữ lỗi chỉ trong stderr hoặc log

Stderr có thể đi qua luồng xử lý khác stdout; log library cũng có thể chọn encoding riêng. Một ứng dụng in dữ liệu UTF-8 nhưng exception message theo Windows ANSI code page vẫn có thể xảy ra.

Nếu muốn log machine-readable, hãy xem công cụ có **option encoding cụ thể**, **format JSON/UTF-8** hoặc một API output được công bố, thay vì cố sửa tại terminal sau khi bytes đã bị chuyển sai.

## 14. Công cụ quan sát: xem bytes trước khi quyết định encoding

Chẩn đoán an toàn bắt đầu bằng **đọc bytes**, không phải ghi tệp bằng một encoding đoán được.

### 14.1. PowerShell + .NET: xem prefix bytes

Với một tệp do bạn được phép đọc:

```powershell
$path = 'C:\Example\sample.txt'  # Placeholder, không phải file thật.

if (Test-Path -LiteralPath $path -PathType Leaf) {
    $bytes = [IO.File]::ReadAllBytes($path)
    $take = [Math]::Min(32, $bytes.Length)

    if ($take -gt 0) {
        ($bytes[0..($take - 1)] |
            ForEach-Object { $_.ToString('X2') }) -join ' '
    }
}
```

Mẫu này **chỉ đọc** nhưng sẽ nạp **toàn bộ file vào RAM**, do đó **không phù hợp với file rất lớn**. Khi cần kiểm tra log nhiều GB, sử dụng một công cụ đọc một phần/streaming được kiểm tra quyền thay vì `ReadAllBytes`.

Nó cũng không tự nhận diện encoding: chỉ hiển thị hex để người đọc đối chiếu BOM, chuỗi bytes và tài liệu định dạng.

### 14.2. Kiểm tra encoding trong bộ nhớ không đụng file

```powershell
$sample = 'Đà Nẵng'
$utf8 = [Text.Encoding]::UTF8.GetBytes($sample)

[pscustomobject]@{
    Text       = $sample
    ByteCount  = $utf8.Length
    Hex        = ($utf8 | ForEach-Object {
        $_.ToString('X2')
    }) -join ' '
    RoundTrip  = [Text.Encoding]::UTF8.GetString($utf8)
}
```

Kết quả RoundTrip có thể bằng chuỗi ban đầu. Tuy nhiên, thử một chuỗi Unicode trong bộ nhớ **không chứng minh encoding của file thực tế đã tải từ bên khác**.

### 14.3. `Format-Hex` trong PowerShell

Trong PowerShell có cmdlet tương ứng:

```powershell
$path = 'C:\Example\sample.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Format-Hex -Path $path
}
```

`Format-Hex` giúp xem biểu diễn byte/hex; **tham số và hành vi có thể khác theo phiên bản**, đặc biệt các tùy chọn `-Encoding` hoặc cách nhận byte input. Đừng suy nghĩa encoding chỉ từ phần cột ký tự hiển thị bên cạnh hex.

### 14.4. Unix/Linux/macOS: `od`, `xxd`, `file`, `iconv`

Trong môi trường có các tiện ích tương ứng:

```bash
# Chỉ xem bytes đầu của một file đã được phép đọc.
od -An -tx1 -N32 sample.txt

# xxd (nếu có) có thể hiển thị bytes kèm cột text.
xxd -l 32 sample.txt

# file có thể đưa ra phán đoán về loại/mã hóa.
file -bi sample.txt
```

`od` và `xxd` quan sát raw bytes; `file` **phỏng đoán** dựa trên magic bytes/heuristics, không phải thẩm quyền cuối cùng. Một số Unix/macOS có phiên bản công cụ/option khác nhau; xác nhận trợ giúp trước khi dùng trong script portable.

`iconv` có thể chuyển đổi encoding khi bạn **biết chính xác encoding đầu vào**. Ví dụ đọc và xuất ra stdout:

```bash
# Ví dụ giả định: chỉ đúng nếu sample.txt THỰC SỰ là ISO-8859-1.
iconv -f ISO-8859-1 -t UTF-8 sample.txt
```

Không redirect output đè lại chính tệp nguồn. Nếu khai báo `-f` sai, converter có thể báo lỗi hoặc cho text sai nhưng vẫn hợp lệ; chuyển mã không phải công cụ đoán encoding đáng tin.

## 15. Chuyển mã có chủ đích: decode đúng rồi mới encode lại

**Conversion đúng** gồm hai bước rõ ràng:

```text
  BYTES theo encoding nguồn
              |
      [Decode đúng nguồn]
              |
              v
      Unicode text hợp lệ
              |
      [Encode theo đích]
              |
              v
  BYTES theo encoding đích
```

Không thể đổi encoding của file bằng cách chỉ **đổi phần mở rộng** `.txt` thành `.utf8` hoặc đặt tên `utf8_data.csv`. Tên tệp không mã hóa lại nội dung.

### 15.1. Kiểm tra decode bằng chế độ báo lỗi thay vì âm thầm thay `�`

Ví dụ hoàn toàn trong bộ nhớ:

```powershell
$valid = [byte[]](0x43, 0x33, 0x20, 0xC3, 0xA9)
$invalid = [byte[]](0x43, 0x33, 0x20, 0xE9)

$strictUtf8 = [Text.UTF8Encoding]::new($false, $true)

try {
    'VALID: ' + $strictUtf8.GetString($valid)
}
catch [Text.DecoderFallbackException] {
    'VALID mẫu unexpectedly invalid'
}

try {
    'INVALID: ' + $strictUtf8.GetString($invalid)
}
catch [Text.DecoderFallbackException] {
    'INVALID mẫu bị từ chối như kỳ vọng'
}
```

Các bytes `C3 A9` tạo `é` theo UTF-8, còn byte `E9` đơn lẻ **không phải chuỗi UTF-8 hoàn chỉnh**. Với `throwOnInvalidBytes = true`, decoder không im lặng chèn replacement char.

**Lưu ý:** Một tập bytes **hợp lệ theo UTF-8** vẫn có thể là văn bản vốn được tạo theo encoding khác hoặc là dữ liệu ngẫu nhiên. Strict UTF-8 giúp bác bỏ đầu vào không hợp lệ, **không chứng minh nguồn gốc/ý nghĩa**.

### 15.2. Ví dụ chuyển một tệp legacy sang UTF-8 không BOM

**Mẫu có ghi file, chỉ dùng trên bản sao trong thư mục thử được phép; không thực thi khi chưa xác định encoding nguồn.**

```powershell
$source = 'C:\Example\input-legacy.txt'
$target = 'C:\Example\output-utf8.txt'

if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
    throw 'Source file chưa tồn tại'
}
if (Test-Path -LiteralPath $target) {
    throw 'Target đã tồn tại, từ chối ghi đè'
}

# Chỉ chọn 1252 nếu thực sự biết file nguồn là Windows-1252.
$sourceEncoding = [Text.Encoding]::GetEncoding(1252)
$destinationEncoding = [Text.UTF8Encoding]::new($false, $true)

$sourceBytes = [IO.File]::ReadAllBytes($source)
$decodedText = $sourceEncoding.GetString($sourceBytes)
$outputBytes = $destinationEncoding.GetBytes($decodedText)

[IO.File]::WriteAllBytes($target, $outputBytes)
```

Đoạn này cố tình **không ghi đè source**, nhưng chưa giải quyết mọi chi tiết production: kiểm tra target path có symlink/race không, kích thước file, quyền, BOM/line ending, fallback của legacy encoder và xác thực output. Với file quan trọng hoặc môi trường chia sẻ, cần công cụ chuyển mã có backup, temp file và atomic replace theo quy trình.

### 15.3. Chuyển mã không tự chuẩn hóa xuống dòng

Nếu đầu vào có `CRLF`, việc decode Windows-1252 rồi encode UTF-8 sẽ **giữ các ký tự CR/LF** trong text, trừ khi code chủ động thay đổi newline. Tương tự, chuyển mã không tự chuẩn hóa NFC/NFD.

Khi xuất tài liệu, hãy công bố ba thuộc tính **riêng**:

```text
Encoding:       UTF-8 without BOM
Newlines:       LF
Normalization:  NFC (nếu hợp đồng thực sự yêu cầu)
```

Đừng mặc định NFC là bắt buộc cho mọi định dạng: một số dữ liệu cần bảo toàn chính xác code points và không được tự sửa normalization.

### 15.4. Chuyển mã sang legacy có nguy cơ không thể biểu diễn

Một tệp UTF-8 chứa emoji, chữ tiếng Việt hoặc ký hiệu toán học có thể **không biểu diễn được** trong Windows-1252. Khi encode, thư viện có thể dùng fallback thành `?` hoặc báo lỗi.

Vì vậy, conversion sang encoding giới hạn cần:

- Biết tập ký tự đầu vào có phù hợp đích không.
- Ưu tiên **strict encoder** hoặc thống kê các ký tự không thể biểu diễn.
- Lưu đầu vào và bản chuyển đổi để đối chiếu.
- Chọn UTF-8 khi hệ thống đích cho phép, thay vì mất ký tự để phù hợp một định dạng cũ.

### 15.5. Không thể “đảo mã” chắc chắn sau nhiều lượt lỗi

Nếu text bị decode sai thành `Ã©`, trong một số trường hợp có thể **suy ra** bytes gốc và đảo lại. Nhưng khi xuất hiện U+FFFD, dấu `?`, cắt cụt byte hoặc nhiều lượt chuyển mã, dữ liệu gốc có thể đã mất.

**Không triển khai một hàm “sửa tiếng Việt” bằng cách replace chuỗi `Ã`, `Â`, `á»` hàng loạt trên dữ liệu production.** Nó có thể làm hỏng những chuỗi vốn hợp lệ. Tìm raw bytes gốc và sửa đúng điểm decode/encode trong pipeline.

## 16. Thiết kế hợp đồng encoding cho script và pipeline

Thay vì phó mặc encoding mặc định của OS, một script có thể công bố hợp đồng cho từng đầu vào/đầu ra:

| Ranh giới | Hợp đồng ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| Input CSV | UTF-8 không BOM, delimiter `,`, newline LF | Kiểm tra byte prefix, decode UTF-8 strict |
| Native stdin | UTF-8 bytes | Test bytes thực sự gửi sang chương trình đích |
| Native stdout | UTF-8 plain text, không ANSI colors | Chụp raw bytes bằng công cụ phù hợp |
| Native stderr | UTF-8 diagnostics, không nhúng secrets | Test lỗi với tiếng Việt |
| Output JSON Lines | UTF-8, một JSON object mỗi dòng | Parse bằng consumer thật |
| Shell script source | UTF-8, newline LF, shebang ở byte đầu | Test runtime và hex prefix |
| PowerShell `.ps1` cho PS5.1 | Xác định BOM/Unicode compatibility rõ | Test PS5.1 và PS7 riêng |

Hợp đồng này giảm phụ thuộc vào **locale ngẫu nhiên của máy developer**.

### 16.1. Phân biệt output dành cho người đọc và output dành cho máy

Một CLI có thể có hai mode:

- **Human-readable:** tùy locale, màu, progress, bảng căn cột cho terminal.
- **Machine-readable:** format như JSON/CSV cố định, encoding đã công bố, không màu và không trộn diagnostics vào stdout.

Để dùng trong automation, ưu tiên machine-readable output nếu ứng dụng thật sự hỗ trợ. Đừng parse bảng màu và biểu tượng trên terminal làm nguồn dữ liệu sản xuất.

### 16.2. Đừng trộn hai encoding trong cùng một pipe

Một pipeline:

```text
producer A (UTF-8)   ↘
                      merge → consumer (UTF-8)
producer B (CP1252)  ↗
```

có thể tạo byte stream không đồng nhất. Cần **chuẩn hóa hai nguồn trước khi merge** hoặc dùng đối tượng/format có trường encoding riêng. `2>&1` chỉ gộp hướng luồng, không tự sửa thông điệp legacy thành UTF-8.

### 16.3. Giữ nguyên raw bytes khi đó là hợp đồng

Với dữ liệu binary như `.zip`, ảnh, protobuf hoặc tệp nén, **không nên decode thành text rồi encode lại**. Trong Bash/Unix, native pipe và redirection thường bảo toàn bytes; trong PowerShell cần xét **7.4 native stdout byte preservation**, hoặc dùng API byte stream rõ ràng.

Đừng dùng:

```powershell
# PHẢN DIỆN: không biến binary thành strings rồi lưu text.
Get-Content -LiteralPath 'archive.zip' |
    Set-Content -LiteralPath 'copy.zip'
```

Đây **không phải cách copy binary**. Nếu mục đích là sao chép file, dùng API/công cụ file copy bảo toàn bytes và kiểm tra hash; nếu là stream binary, dùng đường binary chuyên biệt.

### 16.4. Script phải ghi rõ phiên bản shell được hỗ trợ

Một script chạy ở:

```text
Bash + GNU coreutils
Windows PowerShell 5.1
PowerShell 7.3
PowerShell 7.4+
CMD
```

có thể gặp **5 cách xử lý khác nhau** ở biên giới text/byte. Không gọi chung `shell` trong runbook khi encoding phụ thuộc phiên bản. Cần mô tả **OS, shell version, runtime, native application, input charset và output contract**.

### 16.5. Tiêu chuẩn UTF-8 không thay thế bước kiểm tra thật

Chọn UTF-8 là lựa chọn tương thích tốt cho trao đổi đa nền tảng, nhưng:

- Legacy application có thể yêu cầu code page khác.
- BOM có thể bắt buộc/không được phép theo format đích.
- Terminal có thể không hiển thị được toàn bộ Unicode glyph.
- Dữ liệu vẫn có thể sai nội dung dù bytes hợp lệ theo UTF-8.
- Unicode normalization/newline có thể quan trọng riêng.

Vì vậy, chiến lược đúng là **công bố, cấu hình và kiểm thử**, không chỉ ghi “dùng UTF-8” rồi dừng.

## 17. Tên tệp, đối số dòng lệnh và biến môi trường có thể bị ảnh hưởng

Encoding không chỉ áp dụng cho nội dung file. **Tên file, arguments, environment variables và thông báo lỗi** cũng phải được biểu diễn qua các API tương ứng.

### 17.1. Windows và Unix xử lý tên tệp theo cơ chế khác nhau

Trên Windows, nhiều file APIs hiện đại có biến thể **wide-character** cho tên file Unicode. Trên Unix, tên file ở tầng filesystem API thường là **chuỗi bytes** (trừ các ký tự bị cấm như NUL và `/`), còn chương trình giải thích bytes đó theo quy ước locale/encoding.

Hậu quả: một tên tệp tiếng Việt có thể hiển thị đúng trong editor nhưng lỗi ở một tool legacy dùng API/code page khác. Nó không nhất thiết cho thấy **nội dung file** sai encoding.

### 17.2. Quoting không sửa encoding

Trong Bash:

```bash
# MẪU khi file thật sự tồn tại và tên đúng:
printf '%s\n' 'Đà Nẵng.txt'
```

Dấu nháy đơn giúp bảo toàn dấu cách và dấu ký tự shell trong **lời gọi**, nhưng **không chuyển bytes từ legacy encoding sang UTF-8**.

Trong PowerShell:

```powershell
$name = 'Đà Nẵng.txt'
$name
```

PowerShell giữ nội dung là text Unicode trong phiên; khi gọi **native executable**, đường conversion sang argv/console có thể phụ thuộc runtime/OS/native program. Tránh suy rằng dùng quotes là đã giải quyết code page của chương trình legacy.

### 17.3. Unicode normalization và các tên file trông giống nhau

Hai tên file có thể nhìn như nhau nhưng chứa code points khác nhau. Trên các filesystem, việc lưu, so sánh và chuẩn hóa tên file có thể khác. Do đó:

- Không xây lệnh xóa/đổi tên hàng loạt chỉ bằng so sánh ảnh chụp ký tự.
- Kiểm tra chính xác đường dẫn, code points và danh sách file thực.
- Khi thiết kế pipeline, công bố normalization nếu có yêu cầu.

Không tự normalize tất cả tên file của workspace: nó có thể thay đổi định danh tài nguyên, liên kết và đường dẫn mà hệ thống khác đang tham chiếu.

### 17.4. Độ rộng hiển thị không bằng độ dài byte/chuỗi

Terminal tables có thể lệch cột khi chứa chữ kết hợp, emoji và ký tự Đông Á có độ rộng hiển thị khác nhau. Một function đếm độ dài `string.Length` trong .NET có thể trả **số UTF-16 code units**, không phải số cột màn hình của terminal.

Đây là vấn đề **rendering/wcwidth/grapheme clusters**, không có nghĩa encoding UTF-8 sai. Khi xuất machine-readable data, tránh dùng căn cột dựa vào độ rộng màn hình làm format trao đổi.

## 18. Bảng chẩn đoán và quy trình xác định điểm lỗi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra ít tác động |
| --- | --- | --- |
| `Tiếng Việt` thành `Tiáº¿ng Viá»t` | UTF-8 bytes decode bằng legacy code page | Đọc raw hex, xác định encoding reader |
| Xuất hiện `Ã©` thay `é` | Bytes `C3 A9` bị decode Windows-1252 | So raw bytes `C3 A9` với kết quả decoder |
| Xuất hiện nhiều `�` | Dữ liệu không hợp lệ theo decoder hoặc đã lưu replacement | So file gốc, thử strict decode trong bản sao |
| Chữ hiển thị thành ô vuông | Font thiếu glyph hoặc renderer lỗi | Kiểm tra code point và font trước khi đổi bytes |
| `ï»¿` ở đầu tệp | UTF-8 BOM bị đọc như legacy text | Kiểm tra prefix `EF BB BF` |
| Tên cột đầu không khớp `"name"` | `U+FEFF` bị giữ trong header | Kiểm tra BOM/Unicode code points |
| Dữ liệu có byte NUL xen kẽ | Có thể UTF-16LE/BE | Kiểm tra prefix, BOM và mẫu bytes |
| PowerShell 5.1 `>` cho file hai-byte/char | `Out-File` mặc định UTF-16LE | Kiểm tra BOM `FF FE`, dùng explicit encoding phù hợp |
| `Set-Content` PS5.1 làm mất chữ Việt | ANSI legacy code page không biểu diễn đủ ký tự | Kiểm tra encoding được chọn và source bytes |
| `-Encoding UTF8` tạo BOM trên PS5.1 nhưng không trên PS7 | Khác biệt version-specific | Xem `$PSVersionTable` và hex prefix |
| Cùng `native.exe > file` ra bytes khác giữa PS7.3/7.4 | Thay đổi byte preservation native redirection ở 7.4 | Xem PS version và bytes thật |
| `2>&1` khiến dữ liệu khác lúc không merge | Kết hợp native stderr/stdout có thể qua đường text | Kiểm tra từng stream riêng, không merge khi cần raw binary |
| PowerShell gửi tiếng Việt sang native filter sai | Encoding native stdin không phù hợp, ví dụ `$OutputEncoding` | Quan sát phiên bản, encoding, input contract của filter |
| Native tool chạy trực tiếp đúng, qua pipe sai | TTY vs pipe, native app hoặc shell chọn output khác | So raw bytes trong hai tình huống |
| `chcp 65001` vẫn còn mojibake | App tự chọn legacy encoding hoặc file không phải UTF-8 | Kiểm tra app và encoding file, không chỉ console CP |
| `locale charmap` là UTF-8 nhưng ứng dụng in legacy | App bỏ qua locale hoặc có option riêng | Xem tài liệu app, capture raw stdout |
| Bash `sort` cho thứ tự khác theo locale | Collation, không nhất thiết encoding | So `LC_COLLATE`, không đổi file vô cớ |
| File UTF-8 trên Unix có `^M` | CRLF newline | Kiểm tra bytes `0D 0A`, giữ nguyên encoding nếu đúng |
| Bash script có shebang không chạy khi file có BOM | BOM đứng trước `#!` | Kiểm tra 3 bytes đầu; chuyển file thử không BOM |
| File copy bằng `Get-Content`/`Set-Content` bị hỏng | Binary đã bị xử lý như text | Dùng byte-preserving copy, so hash |
| Đọc bằng editor đúng, log export sai | Encoding của log writer hoặc shell redirection khác | Đọc raw source và raw log, so ranh giới |
| Chữ nhìn giống nhưng tên file/hash khác | Unicode NFC/NFD hoặc ký tự trông giống nhau | So code points/bytes; tránh normalize hàng loạt |
| Dòng bảng terminal bị lệch | Width/glyph/combining marks | Dùng format có cấu trúc khi trao đổi máy |
| File đọc được nhưng sau “Save as UTF-8” vẫn sai | Text đã decode sai trước khi save | Quay về original bytes, sửa decoder nguồn |

### 18.1. Quy trình chẩn đoán bảy bước

1. **Khoanh vùng điểm lỗi.** Dữ liệu đã sai trong file gốc, sau bước decode, sau pipe hay chỉ khi render terminal?
2. **Giữ bằng chứng raw.** Không sửa file nguồn; lấy bản sao hoặc đọc một số bytes đầu được phép.
3. **Xác định môi trường.** OS, Bash/CMD/PowerShell version, terminal/console host, locale, code page và native tool.
4. **Đối chiếu định dạng nguồn.** Hợp đồng UTF-8/legacy/UTF-16, BOM, newline, protocol charset, khả năng file nhiều encoding.
5. **Kiểm tra hướng chuyển đổi.** Reader dùng decoder nào? Writer dùng encoder nào? Shell có transcode khi pipe/redirect không?
6. **Sửa đúng một ranh giới.** Khai báo encoding ở nguồn/đích, hoặc convert trên bản sao có kiểm soát; không thay toàn hệ bằng phản xạ.
7. **Xác minh thực tế.** So bytes, round-trip, tiếng Việt có dấu, emoji nếu thuộc tập ký tự hỗ trợ, mã lỗi, consumer thật và rollback nếu cần.

### 18.2. Khi nào cần thay terminal, khi nào cần thay chương trình?

| Kết quả điều tra | Điểm nên sửa |
| --- | --- |
| Bytes gốc và Unicode decoded đều đúng, chỉ font không vẽ được | Font/terminal rendering |
| File UTF-8, reader dùng Windows-1252 | Reader: chọn UTF-8 đúng |
| Writer phát CP1252, consumer yêu cầu UTF-8 | Writer hoặc conversion boundary có hợp đồng |
| PowerShell 5.1 redirect thành UTF-16LE, consumer cần UTF-8 | Chọn file writer/encoding rõ ràng; không dựa `>` mặc định |
| Cần giữ raw binary nhưng pipeline xử lý như strings | Byte-preserving API/pipeline và đúng shell version |
| Sai dữ liệu ngay khi được tạo do encoder fallback | Sửa nguồn/giao thức, không thể chỉ đổi font |
| Chữ đúng nhưng thứ tự sort không như kỳ vọng | Locale collation / phép so sánh |
| Byte đúng nhưng script có CRLF/BOM không hợp shebang | Newline/BOM của source script |

### 18.3. Bài thực hành chỉ trong bộ nhớ

Trong một PowerShell console có .NET:

```powershell
$samples = @('ABC', 'Đà Nẵng', 'é', '😀')
$utf8 = [Text.UTF8Encoding]::new($false, $true)

foreach ($sample in $samples) {
    $bytes = $utf8.GetBytes($sample)
    $roundTrip = $utf8.GetString($bytes)

    [pscustomobject]@{
        Text       = $sample
        UTF8Bytes  = $bytes.Length
        Hex        = ($bytes | ForEach-Object {
            $_.ToString('X2')
        }) -join ' '
        EqualAfter = ($sample -ceq $roundTrip)
    }
}
```

Mẫu chỉ dùng **mảng strings/bytes trong RAM**, không đọc hay ghi file hoặc thay console code page. Chú ý số bytes UTF-8 khác với số UTF-16 code units và độ rộng hiển thị. Khi copy ví dụ từ môi trường đã có mojibake sẵn, hãy **xác nhận literal Unicode ban đầu được editor giữ đúng** trước khi diễn giải kết quả.

## 19. Bài tập thực hành có lời giải

### Bài 1 — Ba encoding có bắt buộc giống nhau?

**Câu hỏi:** File UTF-8, chương trình đọc file và terminal hiển thị dữ liệu có bắt buộc đều “dùng UTF-8” không?

**Đáp án:** Không bắt buộc về mặt kỹ thuật. Chương trình có thể **decode UTF-8 từ file** thành Unicode text, rồi **encode** sang encoding khác đã thỏa thuận với terminal hoặc pipe. Vấn đề xuất hiện khi **writer và reader của cùng ranh giới không thống nhất**. Để dễ bảo trì, thường chọn UTF-8 thống nhất ở ranh giới trao đổi text hiện đại nếu công cụ hỗ trợ.

### Bài 2 — Vì sao `é` có thể thành `Ã©`?

**Đáp án:** UTF-8 mã hóa `é` thành bytes `C3 A9`. Nếu decoder đọc hai bytes theo Windows-1252, nó nhận `Ã` và `©`. Đây là **decode sai charset**, không phải một cách viết Unicode khác của `é`.

### Bài 3 — Byte `E9` đơn lẻ theo UTF-8 là gì?

**Đáp án:** Byte `E9` đơn lẻ **không phải chuỗi UTF-8 hoàn chỉnh**. Nó có thể biểu thị `é` trong Windows-1252; decoder UTF-8 với replacement fallback có thể cho `�` hoặc decoder strict báo lỗi. Cần biết encoding nguồn trước khi đọc.

### Bài 4 — UTF-8 BOM có bytes gì?

**Đáp án:**

```text
EF BB BF
```

BOM không bắt buộc trong UTF-8. Nếu reader không xử lý đúng, nó có thể làm header đầu mang `U+FEFF` hoặc bị hiển thị như `ï»¿` khi decode nhầm legacy code page.

### Bài 5 — UTF-16LE có dễ bị tưởng là binary không?

**Đáp án:** Có. Chuỗi `AB` trong UTF-16LE không BOM thường là `41 00 42 00`. Một chương trình ngầm giả định ASCII/UTF-8 có thể thấy byte NUL xen kẽ hoặc báo binary. Cần kiểm tra BOM, format và các bytes trước khi kết luận file bị hỏng.

### Bài 6 — Phân biệt lỗi font với mojibake

Một terminal hiển thị ô vuông thay một emoji; terminal khác hiển thị emoji đúng, và khi dump bytes cả hai cho cùng một chuỗi UTF-8 hợp lệ.

**Đáp án:** Nghi vấn hợp lý là **font/glyph/rendering**, không phải file encoding. Mojibake thường tạo các ký tự chữ/symbol **khác** từ decoder sai. Xem code points và font, không chuyển mã file theo phản xạ.

### Bài 7 — `chcp 65001` có chuyển file legacy sang UTF-8?

**Đáp án:** Không. Nó có thể đổi active console code page trong môi trường Windows tương ứng. Nó **không đọc và viết lại file**, không sửa mọi native application và không bảo đảm font đủ glyph. Muốn chuyển file cần biết encoding nguồn và conversion riêng.

### Bài 8 — Xem code page hiện tại mà không thay đổi

Trong CMD:

```bat
chcp
```

Trong PowerShell console thích hợp:

```powershell
[Console]::OutputEncoding.CodePage
```

**Đáp án:** Các lệnh chỉ **quan sát**. Chúng không chứng minh một native app dùng code page tương ứng cho file output và không nêu được encoding của tất cả file trên máy.

### Bài 9 — Unix pipe có tự đổi bytes từ CP1252 sang UTF-8?

```bash
producer | consumer
```

**Đáp án:** Không. Pipe native Unix chuyển **bytes**, không mang một trường encoding mặc định và không tự transcode. Nếu producer phát CP1252 nhưng consumer decode UTF-8, lỗi ở **hợp đồng giữa hai chương trình**.

### Bài 10 — `locale charmap` nói được điều gì?

**Đáp án:** Nó thường hiển thị tên charset được locale hiện tại chọn, ví dụ UTF-8. Nó **không bắt mọi chương trình tuân thủ**, không phát hiện encoding của file và không thay đổi bytes của pipe.

### Bài 11 — `Out-File` và `Set-Content` trên PowerShell 5.1

**Câu hỏi:** Vì sao hai cmdlet ghi cùng chuỗi Unicode có thể cho hai tệp khác bytes?

**Đáp án:** Trong Windows PowerShell 5.1, `Out-File`/`>` mặc định thường ghi UTF-16LE có BOM, còn `Set-Content` ghi tệp mới thường dùng Windows ANSI legacy code page. Hãy dùng tham số encoding rõ theo runtime, kiểm tra BOM và tránh ghi đè file thật khi thử.

### Bài 12 — Cùng `-Encoding UTF8` có luôn cùng BOM?

**Đáp án:** Không. Trong nhiều cmdlet của Windows PowerShell 5.1, `-Encoding UTF8` tạo UTF-8 **có BOM**; trong PowerShell 7+ nó thường tạo UTF-8 **không BOM**. Nếu định dạng đích yêu cầu byte-exact, phải chọn API/option và phiên bản được công bố rõ.

### Bài 13 — `$OutputEncoding` dùng để làm gì?

**Đáp án:** Nó thường ảnh hưởng encoding PowerShell sử dụng khi **gửi văn bản vào stdin của native programs**. Nó không phải biến quyết định encoding của mọi file do `Out-File` hoặc `Set-Content` ghi. Trên PS5.1 và PS7+, mặc định của nó cũng có thể khác nhau.

### Bài 14 — Điều gì thay đổi từ PowerShell 7.4?

**Đáp án:** Với các đường native command **stdout → file redirection** và **native stdout → native stdin** tương ứng, PowerShell 7.4+ hỗ trợ **giữ nguyên byte stream**. Nhưng khi đưa dữ liệu qua cmdlet xử lý text hoặc gộp stderr vào stdout, có thể lại đi qua conversion, nên không khẳng định mọi pipeline 7.4 là byte-exact.

### Bài 15 — File Unicode có CRLF là UTF-8 sai?

**Đáp án:** Không. CRLF là quy ước **xuống dòng**, không phải bằng chứng encoding sai. Trong UTF-8, CRLF là `0D 0A`, còn LF là `0A`. Nếu script Unix bị lỗi shebang vì CR/BOM, cần chỉnh **newline hoặc BOM** đúng mục tiêu, không tự chuyển sang legacy encoding.

### Bài 16 — Kiểm tra UTF-8 strict trong bộ nhớ

**Yêu cầu:** Viết cách kiểm tra byte sequence `C3 A9` được decode UTF-8 hợp lệ và `E9` đứng riêng báo lỗi.

**Đáp án gợi ý:**

```powershell
$utf8 = [Text.UTF8Encoding]::new($false, $true)

$utf8.GetString([byte[]](0xC3, 0xA9))

try {
    $utf8.GetString([byte[]](0xE9))
}
catch [Text.DecoderFallbackException] {
    'Không hợp lệ theo UTF-8 strict'
}
```

Không ghi file. Kiểm tra strict giúp phát hiện byte stream không hợp lệ nhưng **không thể chứng minh mọi văn bản hợp lệ UTF-8 có nội dung đúng**.

### Bài 17 — Vì sao không dùng `Get-Content` để copy `.zip`?

**Đáp án:** `Get-Content`/`Set-Content` theo đường text có thể decode bytes thành strings, thay newline, thêm encoding/BOM hoặc làm mất dữ liệu nhị phân. Hãy dùng copy **bảo toàn bytes** và đối chiếu hash; riêng PowerShell 7.4 có những trường hợp native byte-stream redirection được bảo toàn nhưng không áp cho mọi cmdlet.

### Bài 18 — Chuyển mã có sửa nội dung bị decode sai không?

Một chương trình đọc file UTF-8 dưới Windows-1252, nhận text `Ã©` rồi ghi lại text đó bằng UTF-8.

**Đáp án:** File mới là UTF-8 bytes **nhưng vẫn chứa nội dung `Ã©`**, không tự đổi lại thành `é`. Muốn sửa phải quay về raw bytes nguồn (nếu còn), decode đúng UTF-8 trước khi encode đích.

### Bài 19 — Unicode normalization có giống encoding conversion?

**Đáp án:** Không. `é` có thể là `U+00E9` hoặc `U+0065 U+0301`; hai chuỗi có thể được normalize về dạng Unicode tương đương tùy quy tắc. Encoding conversion chuyển một chuỗi code points thành bytes theo UTF-8/UTF-16/legacy code page. Cần nêu **hai thao tác tách biệt** trong hợp đồng dữ liệu.

### Bài 20 — Thiết kế quy trình sửa log tiếng Việt bị lỗi

**Tình huống:** Tool in tiếng Việt đúng trên Windows Terminal nhưng khi chạy từ PowerShell 5.1 và lưu stdout bằng `>` thì tệp log mở trên Linux bị lỗi.

**Đáp án đề xuất:**

1. **Giữ file log gốc và xác nhận runtime**: `$PSVersionTable`, terminal/console host, native app version.
2. **Đọc raw bytes** của file sau redirection; tìm BOM `FF FE`, `EF BB BF` hoặc chuỗi bytes đặc trưng.
3. Xác định stdout native app phát bytes nào, PowerShell đã decode/encode lại ở đâu và có gộp stderr hay không.
4. Xác định consumer Linux mong UTF-8 có BOM hay không, newline và format log ra sao.
5. Chọn đường ghi **UTF-8 có chủ đích** hoặc byte-preserving theo runtime được hỗ trợ; không giả định PS5.1 `>` đã là UTF-8.
6. Thử trên **bản sao/log mới**, kiểm tra tiếng Việt, bytes, BOM và parser phía Linux; không nới cấu hình toàn máy theo phản xạ.
7. Cố định hợp đồng encoding trong script/runbook và test trên **các runtime thực tế**.

Mục tiêu không phải ghi nhớ một mẹo `chcp` hay một lệnh convert duy nhất, mà là tìm và sửa **đúng ranh giới không thống nhất encoding**.

## 20. Ghi nhớ

- **File, chương trình, terminal và pipe có thể dùng các encoding khác nhau.** Encoding không phải thuộc tính được kernel pipe tự truyền; phải có hợp đồng ở bên ghi/bên đọc bytes.
- **Unicode code points khác bytes và glyph.** UTF-8 của `é` là `C3 A9`, UTF-16LE là `E9 00`; font quyết định cách vẽ, không quyết định bytes gốc.
- **Mojibake khác ký tự thay thế.** `Ã©` gợi ý decode sai legacy code page; `�` thường gợi ý lỗi decode/fallback. Một khi bytes gốc đã bị thay thế và ghi đè, có thể không phục hồi được.
- **UTF-8 BOM là tùy chọn; UTF-16 có vấn đề endian; không BOM không chứng minh encoding.** Hãy dựa vào hợp đồng dữ liệu, BOM/hex và thử nghiệm có kiểm soát, không đoán chỉ từ phần mở rộng.
- **Bash/native Unix pipe chủ yếu truyền bytes**, còn locale như `LC_CTYPE` chỉ ảnh hưởng chương trình quyết định cách hiểu văn bản; `LC_COLLATE` liên quan sắp xếp và không tự chuyển mã file.
- **Windows có console input/output code pages và legacy ANSI/OEM code pages.** `chcp 65001` không chuyển mã tệp hay bắt mọi native application dùng UTF-8.
- **Windows PowerShell 5.1 có mặc định encoding khác nhau giữa cmdlet; PowerShell 7+ thường ưu tiên UTF-8 không BOM.** `-Encoding UTF8` cũng không bảo đảm cùng BOM giữa các version.
- **`$OutputEncoding` liên quan native input; PowerShell 7.4+ giữ native stdout bytes ở một số đường redirection/pipeline.** Không suy cùng behavior cho PowerShell cmdlets, stderr đã merge hoặc các bản cũ.
- **Newline (CRLF/LF), BOM, terminal escape codes, Unicode normalization và font** đều có thể làm dữ liệu nhìn lạ nhưng là những vấn đề cần chẩn đoán riêng.
- **Chuyển mã đúng cần decode theo nguồn rồi encode theo đích.** Giữ bản raw gốc, kiểm tra strict decode khi thích hợp, thử trên bản sao và không ghi đè chỉ để “xem có hết lỗi không”.
- **Công bố hợp đồng encoding cho file/stdin/stdout/stderr, shell version và consumer.** Khi cần byte-exact, tránh các bước chuyển qua text và kiểm tra bytes/hash trong môi trường chạy thật.

## Tài liệu tham khảo

Các tài liệu dưới đây giúp kiểm tra **mặc định theo đúng phiên bản PowerShell**:

- [Microsoft Learn — about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding): bảng mặc định Windows PowerShell 5.1 và PowerShell hiện đại, `$OutputEncoding`, BOM và `-Encoding`.
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): streams, các toán tử redirection và thay đổi giữ raw native stdout bytes từ PowerShell 7.4.
- [Microsoft Learn — about_Pipelines](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines): pipeline objects và các đường native byte stream.
- [Microsoft Learn — Understanding file encoding in VS Code and PowerShell](https://learn.microsoft.com/en-us/powershell/scripting/dev-cross-plat/vscode/understanding-file-encoding): vấn đề source encoding, BOM và tương thích Windows PowerShell 5.1.

**Chú ý:** tài liệu PowerShell có nhiều phiên bản; không áp mặc định của 5.1 cho 7.4+ hoặc ngược lại. Với một hệ thống thực, ưu tiên tài liệu đúng phiên bản, dữ liệu bytes quan sát được và hợp đồng của consumer.
