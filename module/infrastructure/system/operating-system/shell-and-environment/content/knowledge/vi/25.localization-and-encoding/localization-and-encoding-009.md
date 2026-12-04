# Tên tệp Unicode và khác biệt chuẩn hóa

## 1. Hai tên tệp trông giống nhau có thể là hai tên khác nhau

Hãy tưởng tượng hai tệp cùng xuất hiện trong một thư mục với nhãn hiển thị là **café.txt**. Bề ngoài chúng gần như không phân biệt được, nhưng phần tên `é` có thể được biểu diễn theo ít nhất hai cách:

- **Dạng dựng sẵn (precomposed):** ký tự `é` là code point **U+00E9**, tên chứa chuỗi `c a f é . t x t`.
- **Dạng kết hợp (decomposed):** chữ `e` là **U+0065**, theo sau là dấu sắc kết hợp **U+0301**, tên chứa chuỗi `c a f e ◌́ . t x t`.

Hai biểu diễn có thể hiển thị giống nhau nhưng **không phải cùng một dãy code point**. Trên một số filesystem, chúng có thể được xem là hai tên khác nhau; trên filesystem khác, thao tác tra cứu lại có thể xem chúng là cùng một tên. Hệ quả: script không tìm được tệp, bản sao bị ghi đè hoặc xung đột khi chuyển thư mục giữa Windows, macOS, Linux, ZIP, Git và cloud storage.

Đây là chủ đề **“Tên tệp Unicode và khác biệt chuẩn hóa”** thuộc chương **“Ngôn ngữ và mã hóa”** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Bài tập trung vào cách shell, đường dẫn, quoting, runtime, filesystem và locale phối hợp khi tự động hóa trên nhiều hệ điều hành, với ví dụ Bash/POSIX và PowerShell. Mục tiêu không phải học riêng Unicode của một ngôn ngữ lập trình mà là **hiểu đúng đường biên giữa text và danh tính file**.

Sau khi học, bạn có thể:

1. Phân biệt **ký tự hiển thị**, **Unicode code point**, **grapheme cluster**, **chuỗi code unit** và **byte của tên tệp**.
2. Giải thích các dạng chuẩn hóa **NFC, NFD, NFKC, NFKD**, đặc biệt khác biệt **canonical** và **compatibility equivalence**.
3. Dự đoán vì sao cùng đường dẫn có thể hoạt động khác trên NTFS/Windows, ext4/Linux, HFS+/APFS/macOS hoặc qua mạng.
4. Kiểm tra mã điểm Unicode và normal form bằng PowerShell/.NET; quan sát byte tên file trong Bash mà không tự tạo đường dẫn không tin cậy.
5. Chọn thao tác tra cứu, đối chiếu, đổi tên, đồng bộ, đóng gói và kiểm thử **không làm mất dữ liệu**.
6. Phân biệt các lỗi do **normalization** với **locale, encoding, case sensitivity, quoting, terminal rendering** và vấn đề bảo mật như Unicode confusables.

## 2. Ba tầng phải tách biệt: con người nhìn thấy, chuỗi Unicode và filesystem

Khi một người gõ tên tệp có dấu tiếng Việt, hệ thống thường đi qua nhiều tầng:

```mermaid
flowchart TD
    A["Người gõ/nhìn tên tệp"] --> B["Trình nhập + bộ dựng chữ<br/>grapheme hiển thị"]
    B --> C["Chuỗi trong shell/runtime<br/>Unicode code points / code units"]
    C --> D["OS API + encoding/chuyển đổi<br/>UTF-16 / UTF-8 / raw bytes"]
    D --> E["Filesystem / network share<br/>so khớp, lưu tên, quy tắc chuẩn hóa"]
    E --> F["Danh tính entry: tệp hoặc thư mục"]
    F -->|"Đọc ngược tên"| D
    D -->|"Hiển thị qua terminal"| A
```

Các tầng **không tương đương**. Hai chuỗi có thể *vẽ ra cùng một chữ*, nhưng gồm các code point khác nhau; hai chuỗi có thể *canonical equivalent* nhưng filesystem vẫn phân biệt chúng; hai byte sequence khác nhau đôi khi được font hiển thị giống hệt nhau.

| Tầng | Cần hỏi | Ví dụ |
|---|---|---|
| Hiển thị | Người dùng có phân biệt được bằng mắt không? | `é` dạng dựng sẵn hay ghép dấu |
| Code point | Dãy mã Unicode là gì? | `U+00E9` so với `U+0065 U+0301` |
| Code unit | Runtime giữ chuỗi thế nào? | .NET/PowerShell thường dùng UTF-16 code units |
| Byte | Khi đi vào một API hoặc filesystem, chuỗi được mã hóa ra sao? | UTF-8 `C3 A9` so với `65 CC 81` |
| Quy tắc lookup | Filesystem có coi hai tên là tương đương không? | Phụ thuộc volume/filesystem/API |
| Danh tính file | Hai đường dẫn có cùng trỏ một file entry không? | Cần tra cứu thực, không suy từ text hiển thị |

### 2.1. Ký tự người dùng thấy không nhất thiết là một code point

Unicode có khái niệm **extended grapheme cluster** (đơn vị người dùng thường cảm nhận là một ký tự). Một cluster có thể gồm nhiều code point; ví dụ chữ kèm dấu, một số emoji có skin tone modifier, variation selector hoặc zero-width joiner. Vì vậy:

- **Độ dài string** không nhất thiết bằng số “chữ” người dùng thấy.
- Độ dài UTF-16 code unit có thể khác số code point với ký tự ngoài Basic Multilingual Plane.
- Độ dài byte UTF-8 thường khác cả hai.
- Dùng `.Length` hoặc `wc -c` để cắt tên theo số chữ hiển thị có thể cắt **giữa một ký tự kết hợp**.

Ngay cả khi chỉ kiểm tra chữ `é`, một dạng có một code point, dạng kia có hai. Không được đánh đồng “có hai code point” với “hai ký tự nhìn thấy”.

### 2.2. Mã hóa không đồng nghĩa chuẩn hóa

**Encoding** trả lời: *dãy ký tự này biểu diễn thành byte như thế nào?* Ví dụ UTF-8 và UTF-16. **Normalization** trả lời: *trong nhiều biểu diễn Unicode tương đương, ta chọn biểu diễn nào?* Ví dụ NFC/NFD.

Chuyển UTF-16 sang UTF-8 **không tự bảo đảm chuyển NFD thành NFC**. Ngược lại, gọi hàm normalize một chuỗi **không tự chuyển tệp nguồn từ một encoding nội dung sang encoding khác**.

Đây cũng là hai đối tượng khác nhau:

- **Tên tệp:** metadata/đường dẫn mà hệ điều hành dùng để định vị entry.
- **Nội dung tệp:** byte nằm trong file; có thể là UTF-8, UTF-16, PDF, hình ảnh hoặc dữ liệu nhị phân.

Chuẩn hóa **tên tệp** không đương nhiên cần thiết hoặc được phép thay **nội dung** bên trong tệp.

## 3. Canonical equivalence: cùng chữ, khác dãy code point

Hai chuỗi Unicode được coi là **canonical equivalent** khi Unicode quy định chúng biểu diễn cùng một nội dung ký tự trừ khác biệt mã hóa trong những dạng hợp lệ. Ví dụ kinh điển:

```text
Hiển thị: "café.txt"

Tên A: c a f U+00E9 . t x t
Tên B: c a f U+0065 U+0301 . t x t

Chuỗi code point của A != chuỗi code point của B
Nhưng A và B canonical equivalent theo Unicode.
```

Trong UTF-8, riêng phần `é` có hai dạng byte tương ứng:

```text
NFC: U+00E9          => C3 A9
NFD: U+0065 U+0301   => 65 CC 81
```

Trong UTF-16, riêng phần này lần lượt là **một code unit** `00E9` hoặc **hai code unit** `0065 0301` (đơn vị được hiển thị ở dạng hex, không mô tả byte order). **Không dùng mắt nhìn màn hình** để suy ra byte UTF-8/UTF-16 đã lưu.

### 3.1. Normalization còn sắp thứ tự dấu kết hợp

Chuẩn hóa không đơn thuần “gộp mọi dấu vào chữ trước”. Unicode có quy tắc **canonical decomposition**, **canonical ordering** của combining marks theo canonical combining class, và **canonical composition**. Một chuỗi có nhiều dấu có thể cần **đổi thứ tự dấu** trước khi biểu diễn ở normal form.

Tiếng Việt đặc biệt đáng chú ý vì nguyên âm có thể kết hợp **dấu cấu tạo chữ** và **dấu thanh**. Tùy cách nhập, cùng một chữ hiển thị có thể được dựng sẵn một phần hoặc đầy đủ, hoặc là base letter kèm nhiều combining marks.

Ví dụ ý tưởng:

```text
Mục tiêu: chữ "ắ"
Có thể biểu diễn bằng precomposed U+1EAF
hoặc chuỗi "a" + dấu breve U+0306 + dấu sắc U+0301.
```

Các chuỗi đó canonical equivalent; nhưng **không** tự giả định tất cả các kiểu sắp dấu tùy ý đều tương đương, vì Unicode có thứ tự và phân loại dấu. Phải dùng thuật toán chuẩn hóa được định nghĩa, không viết quy tắc “nếu có dấu sắc thì chuyển về chữ có dấu sắc” thủ công.

### 3.2. Canonical equivalence khác hình dạng giống nhau

Hai ký tự **trông giống** chưa chắc canonical equivalent. Chẳng hạn chữ Latin `a` và chữ Cyrillic `а` có dáng gần giống nhưng là **code point khác**, không được NFC/NFD biến chúng thành cùng một ký tự. Tương tự `O` (chữ O) và `0` (số không) không có quan hệ canonical equivalence.

Vì vậy, nếu hai tên file nhìn giống mà normalize xong vẫn khác, có thể có **homoglyph/confusable**, ký tự vô hình, variation selector hoặc khoảng trắng đặc biệt. Vấn đề này phải được xử lý bằng chính sách kiểm tra danh tính/hiển thị, không phải chỉ gọi `Normalize()`.

## 4. Bốn dạng chuẩn hóa Unicode

Unicode định nghĩa bốn normal forms thông dụng:

| Dạng | Tên đầy đủ | Nguyên tắc | Tình huống cần cân nhắc |
|---|---|---|---|
| **NFD** | Normalization Form D | Canonical decomposition + canonical ordering | So sánh/tra cứu canonical equivalence dạng phân rã |
| **NFC** | Normalization Form C | Canonical decomposition, ordering, rồi composition hợp lệ | Quy ước lưu tên trong ứng dụng/file manifest khi cần một dạng chuẩn |
| **NFKD** | Normalization Form KD | Compatibility decomposition + ordering | Tìm kiếm/phân tích text có kiểm soát, không nên mặc định đổi tên file |
| **NFKC** | Normalization Form KC | Compatibility decomposition và composition | Làm sạch một số input nghiệp vụ có cân nhắc mất khác biệt ký tự |

**NFC và NFD bảo toàn canonical equivalence**. **NFKC và NFKD** đi xa hơn: nhiều ký tự tương thích về hình thức/kiểu chữ có thể chuyển thành những ký tự thường, làm mất khác biệt vốn có ý nghĩa trong tên sản phẩm, tên người, mã định danh hoặc đường dẫn.

### 4.1. Ví dụ compatibility transformation

Một số ký tự như ligature chữ Latin, chữ fullwidth và ký tự khoanh tròn có **compatibility mappings**. Khi dùng NFKC, chúng có thể biến thành một hoặc nhiều ký tự thường. Ví dụ:

```text
U+FF21  FULLWIDTH LATIN CAPITAL LETTER A
NFKC   -> U+0041 LATIN CAPITAL LETTER A

U+2460  CIRCLED DIGIT ONE
NFKC   -> U+0031 DIGIT ONE
```

Điều này giúp một số phép tìm kiếm nhưng **nguy hiểm nếu dùng tự động để đổi tên**: hai tên khác nhau trước chuẩn hóa compatibility có thể hợp nhất thành một key. Không tự áp `NFKC` cho mọi filename chỉ vì nó nghe “chuẩn hơn” `NFC`.

### 4.2. Normal form không tự đổi chữ hoa/thường

NFC không tự biến `Report.txt` thành `report.txt`. **Case mapping/case folding** là một vấn đề khác, cũng có quy tắc Unicode phức tạp và có thể chịu ảnh hưởng chính sách locale hay filesystem.

Ví dụ, việc phân biệt `File.txt` và `file.txt` là chuyện **case sensitivity**; phân biệt `café.txt` và `cafe◌́.txt` là chuyện **canonical normalization**. Chúng có thể cùng gây xung đột khi copy, nhưng phải kiểm tra **hai thuộc tính riêng biệt**.

## 5. Filesystem có thể lưu hoặc so khớp tên theo quy tắc khác nhau

“Windows hỗ trợ Unicode” hoặc “Linux dùng UTF-8” **không đủ** để kết luận hai tên tệp canonical equivalent được xem là cùng một file. Kết quả tra cứu còn phụ thuộc filesystem, chế độ volume, tầng OS API, driver, network mount, server và đôi khi chính ứng dụng tạo đường dẫn.

| Hệ sinh thái điển hình | Cách lưu/biểu diễn tên | Canonical normalization và tra cứu | Cần kiểm chứng |
|---|---|---|---|
| **Windows + NTFS** | Tên theo chuỗi UTF-16 qua Win32; NTFS có quy tắc riêng về tên và case | **Không mặc định thực hiện NFC/NFD normalization**, có thể phân biệt các dãy Unicode canonical equivalent | Win32 path handling, case mode của thư mục, namespace và driver |
| **Linux + ext4** | Tên entry về cơ bản là **dãy byte**, ngoại trừ `NUL` và `/` trong một thành phần | Thông thường **không tự chuẩn hóa Unicode**: hai dạng UTF-8 có thể là hai file | Mount options, tính năng casefold của thư mục, locale của ứng dụng |
| **macOS + HFS+** (lịch sử) | Áp quy tắc **canonical decomposition biến thể** khi lưu tên | Có thể đổi cách biểu diễn tên, **không đồng nhất tuyệt đối** với Unicode NFD hiện đại | Phiên bản filesystem, ứng dụng và tên tồn tại thực |
| **macOS + APFS** | Thường **giữ cách biểu diễn tên** nhưng phép so khớp có thể **normalization-insensitive** | Trên cấu hình APFS thông dụng của macOS, nhiều tên canonical equivalent được xem như cùng entry | Case-sensitive hay case-insensitive APFS, version/volume settings |
| **SMB / NAS / cloud sync** | Có thể chuyển giữa Windows API, byte names và quy tắc server | Phụ thuộc implementation; có thể normalize, giữ nguyên, thay tên hoặc từ chối xung đột | Cả client lẫn server, protocol và cơ chế đồng bộ |

Bảng mô tả **hành vi thường gặp**, không phải lời bảo đảm cho mọi volume. Đặc biệt trên Linux, ext4 có những tính năng tùy chọn về so khớp không phân biệt hoa/thường trong các ngữ cảnh cụ thể; trên Windows có thư mục cho phép case-sensitive behavior; trên macOS có volume APFS case-sensitive. Không lấy **tên OS** để thay cho **kết quả kiểm thử với filesystem thật**.

### 5.1. Windows: Unicode filename không nghĩa là normalize mọi đường dẫn

Win32 Unicode APIs thường nhận tên file dưới dạng chuỗi UTF-16. Tên mà chương trình truyền vào được xử lý theo quy tắc Windows/NTFS, nhưng **không có hợp đồng phổ quát “mọi chuỗi đều được chuyển sang NFC khi tạo file”**. Hai cách mã hóa Unicode canonical equivalent có thể được xem là **hai tên khác** nếu filesystem/API đang dùng không chuẩn hóa.

Điểm dễ nhầm:

- Windows trên NTFS thường **không phân biệt hoa/thường** theo mặc định; đây không phải điều kiện đủ để cũng **không phân biệt NFC/NFD**.
- Một số đường dẫn còn chịu quy tắc Win32 như dấu chấm/dấu cách cuối, tên thiết bị dành riêng và cú pháp dấu hai chấm; đó là **vấn đề tên hợp lệ/path parsing**, không phải Unicode normalization.
- Windows có API dùng UTF-16, nhưng một số chương trình legacy dùng code page (ANSI APIs), khiến lỗi biểu diễn tên có thể xảy ra **trước khi** filesystem nhìn thấy chuỗi.
- Các chương trình chạy trong môi trường WSL hoặc qua network mount có thể thấy kết quả khác ứng dụng Win32 trên cùng máy do đường đi API/driver khác.

### 5.2. Linux/ext4: tên file là byte sequence, còn shell dùng locale để hiển thị

Với Linux filesystem như ext4 ở cấu hình thông dụng, một tên entry trong thư mục về bản chất là **byte sequence**, không bắt buộc byte ấy phải là UTF-8 hợp lệ. Hai tên:

```text
caf C3 A9 .txt
caf 65 CC 81 .txt
```

có byte khác nhau và thường có thể tồn tại cạnh nhau. Terminal và ứng dụng có thể **diễn giải cả hai theo UTF-8 rồi vẽ giống nhau**, làm người dùng tưởng chỉ có một file.

`LANG`, `LC_CTYPE` và các locale settings ảnh hưởng cách nhiều **user-space tools** phân loại/hiển thị ký tự; đổi locale **không tự đổi byte của tên entry đã lưu**. Khi một tool in dấu `?` hay chuỗi escape thay vì chữ tiếng Việt, chưa thể kết luận tên file trên disk đã bị đổi.

### 5.3. HFS+ và APFS không được gộp thành “macOS luôn dùng NFD”

Trên macOS đời cũ, HFS+ nổi tiếng với quy tắc chuẩn hóa dựa trên **modified canonical decomposition**. Nhưng nói “HFS+ luôn là Unicode NFD hiện hành, byte nào cũng giống NFD” là quá mức: có các ngoại lệ và lịch sử chuẩn Unicode liên quan.

APFS được thiết kế khác: trong các cấu hình APFS macOS thông dụng, nó có thể **bảo tồn dãy ký tự của tên khi lưu** nhưng thực hiện so khớp tên theo hướng **không phân biệt những biểu diễn canonical equivalent**. Vì thế, việc ứng dụng gọi `readdir` trả ra tên theo một biểu diễn và việc lookup bằng biểu diễn kia **có thể cùng trỏ vào một entry**.

Không dùng lệnh `rename` hàng loạt chỉ vì “macOS sẽ tự NFD”. Hãy xem **filesystem/volume cụ thể**, thử trên một thư mục riêng và kiểm tra tên trả lại từ API.

### 5.4. Filesystem còn có quy tắc case sensitivity

Hai phép thử cần tách:

1. **Case:** `Demo.txt` so với `demo.txt`.
2. **Normalization:** `café.txt` (NFC) so với `cafe◌́.txt` (NFD).

Một volume có thể case-insensitive nhưng normalization-sensitive, hoặc case-sensitive nhưng normalization-insensitive, tùy filesystem và cấu hình. Khi lập **collision key** cho copy/sync, cần thiết kế theo **cả hai trục**, không chỉ `.ToLowerInvariant()` hay chỉ `.Normalize(FormC)`.

## 6. PowerShell/.NET: nhìn thấy code point thay vì tin vào chữ hiển thị

PowerShell có thể gọi `System.String.Normalize` của .NET. Trên Windows PowerShell 5.1 và PowerShell 7, dạng enum `[System.Text.NormalizationForm]` có các giá trị `FormC`, `FormD`, `FormKC`, `FormKD`.

### 6.1. Tạo hai biểu diễn tương đương mà không cần gõ dấu tổ hợp bằng tay

```powershell
$nfc = 'caf' + [char]0x00E9 + '.txt'
$nfd = 'caf' + 'e' + [char]0x0301 + '.txt'

"Display NFC: $nfc"
"Display NFD: $nfd"
"Raw ordinal equal: $([string]::Equals($nfc, $nfd, [System.StringComparison]::Ordinal))"
"NFC lengths (UTF-16 code units): $($nfc.Length)"
"NFD lengths (UTF-16 code units): $($nfd.Length)"

$c = [System.Text.NormalizationForm]::FormC
"Ordinal equal after FormC: $([string]::Equals($nfc.Normalize($c), $nfd.Normalize($c), [System.StringComparison]::Ordinal))"
```

Kỳ vọng: `Raw ordinal equal` là `False`, nhưng `Ordinal equal after FormC` là `True`. Độ dài UTF-16 của bản NFD hơn bản NFC **một code unit** trong ví dụ này. Với một tổ hợp khác chứa ký tự ngoài BMP, không suy chung “số code unit = số code point”. Dùng `StringComparison.Ordinal` để kiểm tra **đúng từng code unit**; toán tử so sánh string thông thường của PowerShell có quy tắc văn hóa/so sánh riêng, không phải kiểm tra raw Unicode representation đáng tin trong mọi tình huống.

### 6.2. In mã Unicode (hex) cho trường hợp chỉ có ký tự BMP

```powershell
function Show-Utf16Units {
    param([Parameter(Mandatory)][string]$Text)

    foreach ($unit in $Text.ToCharArray()) {
        'U+{0:X4}' -f [int][char]$unit
    }
}

Show-Utf16Units -Text $nfc
Show-Utf16Units -Text $nfd
```

Hàm dùng tên **Utf16Units** vì `.ToCharArray()` duyệt **code unit** của .NET. Với riêng `é` và combining acute (đều trong BMP), mỗi unit cũng là một code point, nên có thể thấy:

```text
NFC fragment: U+00E9
NFD fragment: U+0065 U+0301
```

Đây là **trích phần đuôi có dấu**, không phải toàn bộ output của hàm cho tên `café.txt`. Với emoji hoặc các ký tự ngoài BMP, hai UTF-16 surrogate code units cần được ghép mới biểu thị một code point; không dùng `ToCharArray` rồi tuyên bố đó là danh sách Unicode scalar values.

### 6.3. Kiểm tra normal form mà không sửa dữ liệu

```powershell
$c = [System.Text.NormalizationForm]::FormC
$d = [System.Text.NormalizationForm]::FormD

[pscustomobject]@{
    NFCName       = $nfc
    NFCIsFormC    = $nfc.IsNormalized($c)
    NFCIsFormD    = $nfc.IsNormalized($d)
    NFDName       = $nfd
    NFDIsFormC    = $nfd.IsNormalized($c)
    NFDIsFormD    = $nfd.IsNormalized($d)
}
```

`IsNormalized` chỉ kiểm tra chuỗi theo quy tắc Unicode của runtime. Nó không nói **filesystem có đang lưu tên theo dạng ấy không** và không thay tên file tồn tại.

### 6.4. Canonical equality cho **metadata**, không dùng để thay tất cả filesystem lookup

```powershell
$left  = 'caf' + [char]0x00E9
$right = 'cafe' + [char]0x0301
$formC = [System.Text.NormalizationForm]::FormC

$leftKey  = $left.Normalize($formC)
$rightKey = $right.Normalize($formC)

"Same canonical key (ordinal): $([string]::Equals($leftKey, $rightKey, [System.StringComparison]::Ordinal))"
```

Chuẩn hóa về FormC có thể hữu ích khi **so sánh metadata có chủ đích**. Nhưng nếu ứng dụng cần mở chính file được người dùng chọn, không tự thay path gốc bằng canonical key rồi assume nó trỏ tới đúng entry trên mọi filesystem. Tại bước I/O, **giữ đường dẫn nguyên trạng từ API liệt kê/định danh**, hoặc dùng file handle khi cần chống đổi tên giữa chừng.

## 7. Thực hành PowerShell: filesystem thực sự có xem NFC và NFD là hai tên không?

Kiểm tra chuỗi Unicode trong bộ nhớ khác với việc kiểm tra **filesystem lookup**. Đoạn dưới tạo một **thư mục thử nghiệm riêng** trong vùng tạm, dùng `FileMode.CreateNew` để không ghi đè file có sẵn, thử tạo hai file có tên canonical equivalent rồi liệt kê tên mà API trả về.

```powershell
# Dùng trong Windows PowerShell 5.1 hoặc PowerShell 7 có .NET tương thích.
$formC = [System.Text.NormalizationForm]::FormC
$firstName  = 'caf' + [char]0x00E9 + '.txt'
$secondName = 'cafe' + [char]0x0301 + '.txt'

# Tạo đúng một thư mục riêng, tên khó trùng, dưới OS temp.
$sandbox = Join-Path ([IO.Path]::GetTempPath()) (
    'unicode-name-lesson-' + [guid]::NewGuid().ToString('N')
)
[IO.Directory]::CreateDirectory($sandbox) | Out-Null

try {
    $firstPath = Join-Path $sandbox $firstName
    $secondPath = Join-Path $sandbox $secondName

    # CreateNew: nếu tên đã tồn tại theo quy tắc filesystem, thất bại thay vì ghi đè.
    $handle = [IO.File]::Open(
        $firstPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write
    )
    $handle.Dispose()

    $secondCreated = $false
    try {
        $handle = [IO.File]::Open(
            $secondPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write
        )
        $handle.Dispose()
        $secondCreated = $true
    }
    catch [System.IO.IOException] {
        'Second create was rejected (inspect actual error / filesystem policy)'
    }

    "Second created: $secondCreated"
    Get-ChildItem -LiteralPath $sandbox -File |
        ForEach-Object {
            $units = @(
                foreach ($u in $_.Name.ToCharArray()) {
                    'U+{0:X4}' -f [int][char]$u
                }
            )
            [pscustomobject]@{
                Name      = $_.Name
                Utf16     = $units -join ' '
                FormC     = $_.Name.IsNormalized($formC)
                FullName  = $_.FullName
            }
        }
}
finally {
    # Chỉ xóa thư mục duy nhất đã tạo ở trên và dữ liệu demo nằm trong đó.
    if ([IO.Directory]::Exists($sandbox)) {
        [IO.Directory]::Delete($sandbox, $true)
    }
}
```

**Cách diễn giải kết quả:**

- Nếu tạo được cả hai file, filesystem/API có thể phân biệt hai biểu diễn trong thử nghiệm này. Chúng **không tự trở thành cùng một file** chỉ vì tên hiển thị giống nhau.
- Nếu lần tạo thứ hai bị từ chối vì tên tương đương đã tồn tại, đó có thể là biểu hiện của **normalization-insensitive lookup** hoặc một quy tắc collision khác. Cần đọc exception chi tiết và đối chiếu volume thật; không dùng riêng Boolean như tiêu chuẩn nhận diện filesystem.
- Nếu danh sách trả ra tên đã đổi dạng, có thể đã xảy ra **chuyển đổi khi lưu hoặc khi liệt kê**.
- Nếu xuất hiện hai dòng có tên nhìn giống hệt, hãy đọc cột `Utf16`, đừng chỉ nhìn cột `Name`.

**Giới hạn an toàn:** dùng thư mục tạm mới, không quét/đổi tên file của người dùng; `CreateNew` tránh ghi đè. Code `finally` xóa duy nhất thư mục sandbox nó tạo, nên **chỉ chạy nguyên khối trong môi trường bạn có quyền quản lý và không chèn file ngoài vào sandbox**. Trong thư mục tạm dùng chung có tiến trình không tin cậy, tạo thư mục với quyền riêng và tránh kịch bản tiến trình khác can thiệp vào nó.

### 7.1. Không nên tự normalize path trước khi mở file

Tưởng tượng một hệ thống thư mục có **cả hai file** NFC và NFD. Nếu ứng dụng liệt kê được đường dẫn NFD rồi tự thực hiện:

```powershell
# Minh họa thao tác chuỗi, KHÔNG đổi tên file:
$original = 'cafe' + [char]0x0301 + '.txt'
$normalized = $original.Normalize(
    [System.Text.NormalizationForm]::FormC
)

"Original path component: $original"
"Canonical key: $normalized"
```

thì `$normalized` có thể **trỏ đến file NFC khác** trên volume phân biệt dạng. Do đó, cần phân biệt:

- **Path identity dùng để truy cập:** giữ chính xác những gì API cho phép mở file thực, tốt nhất dựa vào handle/entry khi yêu cầu chống race.
- **Comparison key dùng để phát hiện collision:** bản normalize được giữ riêng, có thể dùng để cảnh báo hai tên dễ nhầm.

Không thay `original` bằng `normalized` rồi ghi đè đích chỉ vì cả hai vẽ ra cùng chữ.

### 7.2. `-LiteralPath` giúp tránh wildcard, không tự chữa normalization

```powershell
$folder = 'C:\Data'
$name = 'cafe' + [char]0x0301 + '.txt'
$path = Join-Path -Path $folder -ChildPath $name

# Chỉ thực thi khi file thật tồn tại và bạn muốn đọc metadata.
if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Item -LiteralPath $path
}
```

`-LiteralPath` ngăn `[` và `]` trong tên được coi là wildcard theo cmdlet, nhưng **không bắt buộc filesystem tìm chuỗi NFD bằng tên NFC**. `Join-Path` nối path component đúng syntax của provider; bản thân nó cũng **không phải một hàm Unicode Normalize**.

## 8. Bash trên Unix: quan sát byte của tên thay vì tin vào locale

Ở mức Bash/POSIX shell, một biến thường giữ chuỗi byte, còn terminal có thể diễn giải chúng bằng một encoding như UTF-8. Để tạo hai chuỗi tương đương **mà không phụ thuộc trình nhập tiếng Việt**, có thể dùng escape octal được `printf` hỗ trợ trên nhiều hệ thống Unix.

```sh
# Hai chuỗi UTF-8: tên đầy đủ "café.txt" theo hai biểu diễn.
nfc=$(printf 'caf\303\251.txt')
nfd=$(printf 'cafe\314\201.txt')

printf 'NFC displayed: %s\n' "$nfc"
printf 'NFD displayed: %s\n' "$nfd"

printf '%s' "$nfc" | od -An -tx1
printf '%s' "$nfd" | od -An -tx1

if [ "$nfc" = "$nfd" ]; then
    printf 'Same byte sequence\n'
else
    printf 'Different byte sequences\n'
fi
```

Kỳ vọng: cả hai hiển thị gần giống nhau trong terminal UTF-8, nhưng `od` in byte khác nhau và so sánh string của shell không xem hai byte sequence là bằng nhau. Không dùng `echo` thay `printf '%s'` khi cần giữ nguyên dữ liệu: `echo` có cách xử lý option/backslash không thống nhất giữa shell.

### 8.1. Locale quyết định cách diễn giải/hiển thị, không sửa tên disk

```sh
# Thông tin locale hiện tại (nếu tiện ích 'locale' có mặt).
locale

# Đếm byte UTF-8 chứ không đếm ký tự người dùng thấy.
printf '%s' "$nfc" | wc -c
printf '%s' "$nfd" | wc -c
```

`wc -c` đếm byte đầu ra của `printf`. Trong ví dụ, hai kết quả khác nhau vì NFC và NFD có số byte UTF-8 khác nhau. `LC_ALL=C` có thể hữu ích khi kiểm tra xử lý **theo byte** của nhiều tiện ích, nhưng **không có nghĩa** nó normalize tên sang NFC/NFD.

Nếu `LANG` hoặc `LC_CTYPE` không dùng UTF-8, terminal/app có thể hiển thị cả hai theo cách lạ. Khi chẩn đoán, ghi nhận locale nhưng **đo byte độc lập** và không suy danh tính tên tệp chỉ từ glyph hiển thị.

### 8.2. `iconv` không phải công cụ Unicode normalization mặc định

`iconv` chủ yếu **chuyển đổi encoding** (chẳng hạn UTF-8 sang UTF-16LE) theo bộ chuyển đổi hỗ trợ. Nó **không phải** lời hứa chuyển mọi chuỗi NFD thành NFC. Muốn normalize, cần công cụ/API hỗ trợ Unicode normalization như ICU hoặc runtime có hàm Normalize. Khi thao tác tệp:

- Kiểm tra công cụ có hỗ trợ **đúng normal form** và Unicode version mong muốn không.
- Phân biệt **chuyển bytes của filename** với **chuyển encoding của nội dung file**.
- Không chạy một lệnh batch rename chỉ vì tên công cụ nói “convert encoding”.

### 8.3. Bash quoting bảo vệ đường dẫn khỏi word splitting, không normalize Unicode

```sh
name=$(printf 'cafe\314\201.txt')

# Quote giá trị để giữ nguyên toàn bộ path component khi truyền cho chương trình.
printf 'Name: [%s]\n' "$name"
```

Trong Bash, `"$name"` giúp không tách giá trị theo khoảng trắng hoặc pathname expansion ngoài ý định. Nhưng quoting **không đổi dãy byte NFD thành NFC**. Tên chứa newline hoặc dấu điều khiển còn khiến output dòng đơn giản gây nhầm; khi lập công cụ kiểm kê trên Unix, dùng API trả tên riêng từng entry hoặc delimiter **NUL** đúng cách.

## 9. Đường đi từ shell tới file: lỗi xuất hiện ở tầng nào?

Một script đọc `report_đẹp.txt` có thể thất bại bởi **ít nhất năm nguyên nhân khác nhau**:

1. **Sai byte/code point:** script tìm NFC nhưng entry tồn tại với NFD.
2. **Sai encoding:** chương trình legacy đổi một ký tự Unicode thành dấu `?` hoặc byte không thể giải mã.
3. **Sai cách quote:** đường dẫn có dấu cách, wildcard hoặc shell metacharacter bị chia/diễn giải thành cú pháp.
4. **Sai locale/rendering:** tên file tồn tại đúng, nhưng terminal vẽ dấu sai hoặc không có glyph.
5. **Sai quy tắc lookup/case/permissions:** tên so khớp theo cách khác hoặc không thể truy cập dù đúng code point.

**Đừng giải quyết tất cả bằng cách normalize filename.** Hãy đặt phép kiểm tra tại đúng ranh giới:

```mermaid
flowchart TD
    A["Không mở được tên file"] --> B{"API liệt kê thư mục có thấy entry?"}
    B -->|"Không"| C["Kiểm tra path cha, quyền, mount, case và location"]
    B -->|"Có"| D["Lấy tên thực từ API, in code units/bytes"]
    D --> E{"Tên người nhập có canonical equivalent?"}
    E -->|"Có"| F["Kiểm tra filesystem normalization/collision"]
    E -->|"Không"| G["Kiểm tra homoglyph, zero-width, sai encoding"]
    F --> H["Giữ original path, xử lý chính sách mapping an toàn"]
    G --> H
    H --> I["Mở theo path/handle gốc, kiểm tra outcome"]
```

### 9.1. Tìm đường dẫn bằng cách liệt kê thay vì tự đoán biểu diễn

Nếu user nhìn thấy `café.txt` nhưng lệnh không mở được, quy trình an toàn là:

- **Liệt kê thư mục cha** bằng API phù hợp, lấy danh sách tên thật.
- In **code units/code points** của các tên gần giống để đối chiếu; với Linux, có thể xem raw bytes.
- Tạo **canonical comparison key** trong bộ nhớ để xác định những tên cần xem xét, không sửa tên gốc.
- Nếu có **nhiều entry** cùng key, báo **ambiguous/collision** và yêu cầu chọn chính xác bằng path/handle; không lấy phần tử đầu tiên tùy tiện.
- Chỉ khi có một entry phù hợp và chính sách cho phép mới mở bằng **tên gốc đã được API trả về**.

### 9.2. Vì sao không thay “mọi ký tự có dấu” bằng ASCII?

Chuyển tiếng Việt có dấu thành không dấu **không phải Unicode NFC/NFD**. Nó là một dạng **transliteration/slugification** có thể mất thông tin:

```text
ma.txt / má.txt / mà.txt / mạ.txt
```

Nếu xóa dấu, bốn tên có thể cùng thành một key `ma.txt`. Điều này có thể hữu ích khi tạo **search index hỗ trợ tìm gần đúng**, nhưng tuyệt đối không dùng làm đường dẫn ghi đè mặc định. Tên người, tên sản phẩm và tài liệu nghiệp vụ có thể phụ thuộc dấu để mang ý nghĩa.

### 9.3. Ký tự invisible và Unicode confusables

Ngoài combining marks, tên tệp có thể chứa zero-width characters, dấu cách loại khác, bidirectional formatting controls hoặc ký tự từ các hệ chữ trông giống nhau. Ví dụ:

- `A.txt` bằng Latin A và một tên khác bằng ký tự trông gần giống A từ bảng mã khác.
- Một tên có U+200B ZERO WIDTH SPACE chen giữa hai chữ.
- Một tên chứa dấu hướng văn bản khiến thứ tự hiển thị lệch khỏi thứ tự code point.

NFC/NFD **không loại hết** các rủi ro đó. Trong hệ thống nhận filename từ bên ngoài, nên có chính sách cho **định dạng được phép**, cảnh báo ký tự điều khiển/vô hình và hiển thị đường dẫn dưới dạng có escape/code point ở các thao tác nhạy cảm.

## 10. Git, archive và đồng bộ: vì sao xung đột xuất hiện sau khi chuyển máy?

Một repository hoặc gói ZIP có thể mang **tên file từ hệ thống nguồn**, sau đó được giải nén/checkout trên hệ thống đích với quy tắc khác. Nếu hai tên khác nhau về Unicode nhưng collision trên đích, một hoặc cả hai file có thể:

- Không tạo được entry thứ hai.
- Bị đổi tên hoặc ghi đè tùy công cụ và chính sách.
- Được ghi ra nhưng không thể tra cứu đúng bằng một biểu diễn mong đợi.
- Bị báo là đổi tên/tên khác dù nội dung không đổi.
- Tạo xung đột qua vòng đồng bộ A → B → A.

### 10.1. Git và filename normalization

Git lưu đường dẫn trong tree/index dựa trên các quy ước byte của định dạng repository, trong khi working tree phụ thuộc filesystem. Vì thế:

- Hai path byte khác nhau có thể cùng **hiển thị** một tên.
- Checkout trên filesystem normalization-insensitive có thể gặp collision dù repository lưu hai path khác nhau.
- Một số nền tảng/cấu hình Git xử lý Unicode precomposition/decomposition nhằm tương thích filesystem, nhưng **không nên dựa vào một option Git như bộ sửa mọi tên Unicode**.
- Git config `core.ignorecase` liên quan case behavior, không đồng nghĩa chuẩn hóa Unicode; `core.precomposeunicode` liên quan cách Git tương tác với precomposed filenames trên các môi trường hỗ trợ, không phải chuẩn toàn cục cho NTFS/Linux.

Khi phát hiện repository có file tên gây xung đột, dùng script kiểm kê **tên trong index/tree** và working tree với ánh xạ có ghi log. Đừng chữa bằng cách đổi tên một loạt trong working tree rồi commit ngay khi chưa kiểm tra collision trên các platform khác.

### 10.2. ZIP, TAR và encoding tên entry

Archive ghi lại **tên entry** và có thể có quy tắc encoding/flags riêng:

- **ZIP:** các công cụ có thể dựa vào UTF-8 flag hoặc encoding lịch sử; một số archive cũ không mô tả encoding thống nhất.
- **TAR:** tên entry và metadata có thể được ghi với conventions khác nhau, như PAX headers cho path dài/Unicode, nhưng công cụ/locale vẫn cần đọc đúng.
- **Giải nén:** tool có thể chuyển encoding, giữ nguyên Unicode representation, normalize hoặc điều chỉnh tên cho filesystem đích.

Trước khi extract archive không tin cậy, còn phải ngăn **path traversal** (`..`, absolute paths, symlink tricks), không chỉ normalization. Hai tên canonical equivalent có thể cùng nhắm tới một đích; nếu tool chọn chế độ **overwrite silently**, đây là vấn đề toàn vẹn dữ liệu.

### 10.3. SMB, NAS, cloud và vòng đồng bộ hai chiều

Một ví dụ nguy hiểm:

```text
Máy Linux: hai entry NFC và NFD cùng thư mục
      ↓  upload/copy
NAS hoặc macOS volume: lookup canonical-equivalent
      ↓
Chỉ còn một tên có thể tạo hoặc một bản bị đổi tên
      ↓  sync ngược
Linux nhận trạng thái khác => báo xóa/đổi tên/xung đột
```

Để tránh:

1. Kiểm kê collision **trước khi sao chép**.
2. Thống nhất **policy của storage đích**: phân biệt chữ hoa/thường, normalization, reserved characters, độ dài.
3. Chọn chính sách **fail-fast, rename có map hoặc lưu cả hai trong container riêng**, không tự ghi đè.
4. Ghi manifest có ánh xạ **tên gốc → tên đích**, hash nội dung, thời điểm và lý do biến đổi.
5. Kiểm tra restore round-trip trên filesystem thật, không chỉ thấy lệnh copy kết thúc mã 0.

### 10.4. Tên file giống không đồng nghĩa cùng nội dung

NFC/NFD chỉ nói về **biểu diễn tên**, không nói về byte nội dung. Hai file có tên canonical equivalent hoàn toàn có thể có **nội dung khác nhau**, chủ sở hữu khác, quyền khác, timestamp khác hoặc là hai object có File ID khác.

Không dùng normalization như một phương pháp xác định **hai file là bản sao**. Nếu cần deduplicate, phải sử dụng tiêu chí riêng như hash nội dung, size, metadata và chính sách quyền, không dựa trên tên hiển thị.

## 11. So sánh case và normalization: thiết kế collision key có chủ đích

Khi chuyển hàng nghìn file sang một volume đích, bài toán đúng không phải “hai string có bằng nhau theo == hay không?” mà là **“hai tên có thể xung đột theo quy tắc tra cứu và đặt tên của đích không?”**

### 11.1. Không đồng nhất `ToLowerInvariant()` và filesystem case folding

Unicode case mappings phức tạp hơn việc hạ chữ ASCII; case mapping có thể mở rộng thành nhiều ký tự hoặc thay đổi theo ngữ cảnh. Filesystem cũng có thể dùng bảng so khớp/casefold **riêng** với version Unicode và runtime của ứng dụng.

```powershell
$original = 'cafe' + [char]0x0301 + '.txt'
$canonical = $original.Normalize([Text.NormalizationForm]::FormC)
$simpleKey = $canonical.ToUpperInvariant()
```

`$simpleKey` có thể dùng để **nhóm ứng viên collision trong một quy trình kiểm kê** do ứng dụng định nghĩa, nhưng **không phải bản mô phỏng chính xác của mọi NTFS/APFS/SMB case-folding rule**. Với dữ liệu quan trọng, luôn kiểm tra collision trên đích hoặc dùng API cung cấp quy tắc so sánh phù hợp.

### 11.2. Một bảng ví dụ collision

| Hai tên | Khác code point/byte? | NFC key giống? | Có thể collision trên đích? |
|---|---|---|---|
| `café.txt` NFC / NFD | Có | Có | Có, nếu normalization-insensitive |
| `Demo.txt` / `demo.txt` | Có | Không | Có, nếu case-insensitive |
| Latin `a.txt` / Cyrillic `а.txt` | Có | Không | Có thể gây nhầm bằng mắt, **không phải NFC collision** |
| `①.txt` / `1.txt` | Có | Không | Có nếu **ứng dụng tự dùng NFKC**, không mặc định là filesystem collision |
| `ma.txt` / `má.txt` | Có | Không | Có nếu ứng dụng tự bỏ dấu khi đặt tên |

Ghi chú: ví dụ trong cột **“Có thể collision”** phụ thuộc chính sách và cách ứng dụng biến đổi; **không khẳng định** mọi hệ điều hành tự gộp các cặp được liệt kê.

### 11.3. Cần xử lý collision tại cấp thư mục

Hai file có path khác nhau nhưng basename canonical-equivalent **không nhất thiết xung đột** nếu nằm trong **hai thư mục khác nhau**. Tuy nhiên tên các **thư mục cha** cũng có thể collision. Quy trình kiểm kê phải xem toàn bộ chuỗi path component theo quy tắc của đích, không chỉ filename cuối.

Ví dụ:

```text
source/
  Café/
    report.txt
  Cafe◌́/
    report.txt
```

Nếu `Café` và `Cafe◌́` canonical-equivalent trên volume đích, hai cấu trúc thư mục có thể bị hợp nhất vào một directory, làm `report.txt` xung đột dù bản thân basename không có dấu. **Phải kiểm tra path theo từng tầng**.

## 12. Kiểm kê collision trước khi đổi tên: một công cụ PowerShell chỉ đọc

Nếu đang làm việc trên Windows hoặc PowerShell 7, có thể sử dụng `Get-ChildItem` và `String.Normalize(FormC)` để **tạo báo cáo những tên có cùng NFC key** trong một thư mục. Công cụ dưới đây **không đổi tên**, **không ghi file** và **không tự chọn một bản thắng**.

```powershell
function Find-NfcNameCollisions {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$Directory
    )

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        throw "Not a directory: $Directory"
    }

    # Ordinal comparer: chỉ nhóm cùng NFC key về mặt code unit,
    # không vô ý gộp các tên khác case bằng so sánh culture-aware.
    $buckets = [System.Collections.Generic.Dictionary[string,object]]::new(
        [System.StringComparer]::Ordinal
    )
    $form = [System.Text.NormalizationForm]::FormC

    foreach ($entry in (Get-ChildItem -LiteralPath $Directory -Force -ErrorAction Stop)) {
        $key = $entry.Name.Normalize($form)
        if (-not $buckets.ContainsKey($key)) {
            $buckets[$key] = [System.Collections.Generic.List[string]]::new()
        }
        $buckets[$key].Add($entry.Name)
    }

    foreach ($pair in $buckets.GetEnumerator()) {
        if ($pair.Value.Count -gt 1) {
            [pscustomobject]@{
                CanonicalKey = $pair.Key
                Count        = $pair.Value.Count
                ActualNames  = $pair.Value.ToArray()
                Directory    = $Directory
            }
        }
    }
}

# Thay bằng thư mục bạn có quyền liệt kê; lệnh chỉ đọc:
# Find-NfcNameCollisions -Directory 'C:\Some Folder'
```

**Điểm kỹ thuật quan trọng:**

1. `Get-ChildItem -LiteralPath` liệt kê entry hiện tồn tại trên **filesystem đang nhìn thấy** qua provider.
2. `Normalize(FormC)` chỉ tạo **comparison key trong bộ nhớ**, không sửa filename.
3. `StringComparer.Ordinal` tránh vô tình thêm case-insensitive comparison vào **bài kiểm kê riêng về NFC**. Cần kiểm kê **case collision** bằng một bước khác có quy tắc của đích.
4. Hàm chỉ xét các **entry trực tiếp** trong một thư mục; chưa duyệt đệ quy, chưa phân tích path ancestor collision và chưa phản ánh những tên bị storage source/transport tự chuyển đổi trước đó.
5. Hashtable/dictionary chỉ giúp **tìm ứng viên**; không xác nhận chắc chắn hai entry sẽ collision trên volume đích nếu volume có quy tắc so khớp khác.
6. Nếu filesystem không cho phép tồn tại hai tên canonical equivalent cùng thư mục, báo cáo có thể **không tìm thấy collision nội bộ**, nhưng khi **copy từ nguồn khác** vẫn có thể gặp collision tại đích.

Trong hệ thống cần quét sâu, hãy thêm thống kê theo từng directory và kiểm soát quyền, symbolic links/reparse points, lỗi truy cập và giới hạn tài nguyên. Không đệ quy mù quáng qua junction/symlink rồi ghi đè dữ liệu.

### 12.1. Vì sao không dùng so sánh PowerShell `-eq` làm key?

So sánh string thông thường của PowerShell có semantics riêng về case/culture; trong một bài test xác minh **dãy UTF-16 code unit**, dùng:

```powershell
$equalRaw = [string]::Equals(
    $nfc, $nfd, [System.StringComparison]::Ordinal
)

$formC = [Text.NormalizationForm]::FormC
$equalNfc = [string]::Equals(
    $nfc.Normalize($formC),
    $nfd.Normalize($formC),
    [System.StringComparison]::Ordinal
)
```

Hai biến `$nfc` và `$nfd` được tạo ở mục 6.1; nếu chạy độc lập, cần tạo lại chúng. `Ordinal` giúp phân biệt rõ **raw representation** với **canonical comparison** mà không vô tình đổi quy tắc vì locale.

### 12.2. Đừng coi filename là định danh duy nhất toàn cục

Trong script hệ thống, danh tính file phụ thuộc cả **filesystem, thư mục cha, volume/mount, API path namespace, case policy, symlink và đôi khi trạng thái theo thời gian**. `foo.txt` ở hai thư mục khác nhau đương nhiên không phải một file; một path có thể đổi nơi trỏ do rename/symlink giữa hai lần truy cập.

Nếu quy trình có rủi ro cao, sau bước resolve nên **mở file handle với quyền đúng** và làm việc trên handle đó (hoặc dùng API filesystem bảo đảm phù hợp), thay vì lặp lại phép tra cứu một path từ user input sau khi đã normalize.

## 13. Chiến lược đổi tên hoặc migrate an toàn

**Không có thao tác chung “normalize tên tất cả file” vừa an toàn vừa đúng cho mọi filesystem.** Bước đầu nên là **kiểm kê read-only**, không phải `Rename-Item` hoặc `mv` hàng loạt.

### 13.1. Quy trình sáu giai đoạn

1. **Inventory:** liệt kê filename nguyên bản, path cha, loại entry, size/mtime, quyền và danh tính file trong khả năng API. Lưu giá trị gốc theo cách có thể truy xuất lại, **không mất code point** khi ghi log.

2. **Define policy:** chọn NFC (thường phù hợp cho metadata ứng dụng) hay giữ nguyên; xác định rõ **case**, các tên bị cấm trên Windows, đường dẫn dài và xử lý Unicode bất thường. Không áp NFKC hoặc bỏ dấu chỉ vì tiện.

3. **Dry run collision detection:** tạo mapping source path → proposed destination path, phát hiện đụng độ sau **mỗi chuyển đổi** (normalization, case policy, reserved names, path cleanup), kể cả xung đột ở tên **thư mục cha**.

4. **Resolve ambiguities:** nếu hai source entries quy về một đích, dừng với thông báo cụ thể; cho người vận hành chọn tên khác, đặt suffix được quản lý hoặc đặt chúng vào hai thư mục riêng. **Không ghi đè âm thầm**.

5. **Controlled migration:** dùng môi trường staging, quyền tối thiểu, thao tác tạo đích **không overwrite**, kiểm tra copy/hash/metadata, rồi chuyển sang trạng thái cuối bằng cơ chế phù hợp. Đổi tên chỉ khác case hoặc NFC/NFD có thể cần tên trung gian riêng trên filesystem case-/normalization-insensitive.

6. **Verify and rollback:** kiểm tra lại số lượng file, các path thực, nội dung, quyền và các tham chiếu từ ứng dụng/Git. Duy trì manifest để hoàn tác theo mapping, không dựa vào dự đoán ngược của thuật toán normalize.

### 13.2. Vì sao rename “in place” có thể thất bại dù tên chỉ khác dạng?

Một số filesystem/API xem hai tên canonical equivalent là **cùng lookup key**. Lệnh rename từ NFD sang NFC có thể bị xem như:

- Không có thay đổi nào cần thực hiện.
- Một đổi tên trong cùng entry mà API chưa hỗ trợ đúng cách.
- Một xung đột với entry khác trong đích.

Nếu cần thay chính **cách biểu diễn được lưu**, có thể phải rename qua một **tên tạm duy nhất** rồi rename sang đích; nhưng thao tác này phải có **transaction/recovery plan**, vì crash ở giữa có thể để lại tên tạm. Không cung cấp lệnh rename hàng loạt cho bài thực hành cơ bản.

### 13.3. Công cụ `mv` và `Rename-Item` không tự giải quyết collision

Trên Unix, `mv` có thể ghi đè đích tùy flags và ngữ cảnh, trong khi `mv -n` không được hỗ trợ/định nghĩa giống nhau ở mọi implementation. Trên PowerShell, `Rename-Item` có các chính sách provider và lỗi riêng; không giả định mặc định của nó là **atomic no-overwrite** trong mọi tình huống.

Khi dữ liệu quan trọng, dùng API có thể **tạo độc quyền**, xác minh đích không bị ghi đè và kiểm tra kết quả; đừng dựa vào `if (-not (Test-Path ...)) { Rename-Item ... }` như cơ chế khóa an toàn tuyệt đối — giữa kiểm tra và rename có thể xảy ra **race condition**.

### 13.4. Chuẩn hóa nên nằm ở tầng hợp đồng nào?

Một chiến lược ứng dụng thực tế thường là:

- **Khi nhận tên từ user:** kiểm tra Unicode/độ dài/ký tự bị cấm theo chính sách ứng dụng; cân nhắc chuẩn hóa **chuỗi hiển thị/metadata được lưu bởi ứng dụng**.
- **Khi ghi một filename mới:** chọn một policy nhất quán như NFC, đồng thời kiểm tra collision trên storage thực và có **no-overwrite**.
- **Khi mở file có sẵn:** ưu tiên tên/handle **thực tế được filesystem trả về**, không tự biến đổi một path nếu điều đó có thể chọn nhầm file.
- **Khi đồng bộ:** dùng mapping giữa biểu diễn nguồn và đích, không giả định hai nền tảng cùng policy.
- **Khi tìm kiếm gần đúng:** có thể xây một index accent-insensitive/compatibility-normalized **riêng**; không dùng chính key tìm kiếm đó để ghi đè file.

## 14. Encoding của terminal khác Unicode normalization của tên

Các sự cố “tên file ra chữ rác” thường có nguyên nhân là **cách hiển thị**, chứ chưa chắc filesystem đã lưu tên sai dạng. Hai lớp cần tách:

| Tình huống | Có thể thay đổi điều gì? | Không tự làm gì? |
|---|---|---|
| CMD `chcp 65001` | Code page cho ứng dụng console sử dụng theo cách hỗ trợ | Không tự chuyển NFC/NFD của các entry trên disk |
| PowerShell `$OutputEncoding` | Encoding mà PowerShell dùng cho một số đầu vào gửi tới native process | Không tự normalize filename |
| `LANG=...UTF-8` trên Unix | Cách nhiều công cụ hiểu/kết xuất text theo locale | Không tự đổi raw bytes của ext4 filename |
| Thay font terminal | Cách glyph/dấu được vẽ | Không đổi code point/path |
| `iconv` | Chuyển encoding của chuỗi/text qua byte conversion | Không mặc định đổi NFD thành NFC |
| `Normalize(FormC)` | Biểu diễn Unicode của một string | Không tự sửa tên entry trên filesystem |

### 14.1. CMD và console code page

Trên Windows, `cmd.exe` và các native console programs có thể sử dụng các code page khác nhau. Lệnh:

```bat
chcp
```

cho biết code page hiện tại của console theo cơ chế CMD. Lệnh `chcp 65001` thường chuyển console code page sang UTF-8 trong các ngữ cảnh hỗ trợ, nhưng **không bảo đảm mọi chương trình legacy xử lý UTF-8 đúng** và **không sửa normalization** của tên file.

Không đổi code page của môi trường CI/service rồi cho rằng những file từng được tạo bằng string NFD đã được sửa. Nếu filename xuất hiện khác nhau giữa `dir` và ứng dụng .NET, cần kiểm tra cả **Win32 APIs**, code page, locale và bytes/UTF-16 units.

### 14.2. PowerShell 5.1 và PowerShell 7 có mặc định encoding khác nhau

Windows PowerShell 5.1 và PowerShell 7 có khác biệt trong nhiều hành vi encoding của file output, redirect và việc tương tác native process. Chẳng hạn, các cmdlet như `Out-File` và `Set-Content` có default encoding phụ thuộc phiên bản/ngữ cảnh.

Với một **manifest chứa filename**:

```powershell
# Ví dụ chọn explicit UTF-8 khi thực sự cần tạo manifest; không chạy
# nếu không muốn tạo/ghi đè file manifest-demo.txt.
# $names | Set-Content -LiteralPath 'manifest-demo.txt' -Encoding UTF8
```

Quy định `UTF8` vẫn chưa nói **NFC hay NFD**. Nếu manifest cần một policy normalization, phải nêu **hai điều riêng**: encoding của manifest và normal form được dùng cho key/tên khi lưu.

**Lưu ý phiên bản:** UTF-8 có BOM hay không BOM khi dùng tên encoding như `UTF8` cũng có thể khác giữa PowerShell 5.1 và 7.x. Khi định dạng trao đổi bắt buộc no-BOM, nên viết qua API explicit encoding phù hợp runtime và kiểm tra bytes thực, không chỉ tên tham số.

### 14.3. Đọc/ghi đường dẫn qua stdin/stdout là một giao thức riêng

Một công cụ liệt kê path bằng **mỗi dòng một tên** sẽ gặp lỗi nếu filename có newline hợp lệ (trên nhiều hệ Unix) hoặc khi terminal xử lý ký tự điều khiển. Với Unix, nên dùng **NUL-delimited filenames** khi định dạng cho phép:

```bash
# Bash + find có hỗ trợ -print0 (thông dụng trên GNU/BSD).
# Ví dụ chỉ đọc file bên dưới thư mục thực hành.
find './sample-directory' -type f -print0 |
while IFS= read -r -d '' path; do
    printf 'Path bytes: '
    printf '%s' "$path" | od -An -tx1
done
```

`find ... -print0` phát **NUL** giữa các tên; filename Unix không thể chứa byte NUL, nên delimiter không lẫn với dữ liệu. `read -d ''` là tính năng **Bash**, không phải `read` POSIX sh phổ quát. Đừng thay bằng `for f in $(find ...)`: command substitution, word splitting và pathname expansion có thể phá tên chứa khoảng trắng/newline.

NUL delimiter giúp giữ **ranh giới tên**, nhưng vẫn **không normalize Unicode**. Bộ nhận phải bảo toàn bytes hoặc giải mã theo policy có kiểm soát.

### 14.4. Hiển thị escaped text khi audit

Với Bash, `printf '%q'` là một cách trình bày chuỗi theo syntax có thể quote lại của Bash, không phải Unicode normalization:

```bash
name=$(printf 'cafe\314\201.txt')
printf 'Escaped for Bash display: %q\n' "$name"
printf '%s' "$name" | od -An -tx1
```

`%q` là **Bash-specific**, không thuộc POSIX `printf` và output có thể phụ thuộc locale. Kết quả hex của `od` là chứng cứ trực tiếp hơn về raw bytes khi cần xác minh filename.

## 15. Giới hạn so sánh Unicode: nâng cấp runtime và tính ổn định của key

Ứng dụng sử dụng Unicode normalization có thể phụ thuộc **bảng dữ liệu Unicode/implementation** được cung cấp bởi runtime/hệ điều hành. Những thay đổi của Unicode và API có thể ảnh hưởng một số ký tự hiếm hoặc cách một subsystem xử lý case/normalization. Một chính sách quản lý file lâu dài cần xét:

- **Normalization form** được định nghĩa rõ: FormC thay vì nói chung “Unicode normalized”.
- **Unicode/runtime version** hoặc hành vi được test ở những nền tảng quan trọng.
- **Case comparison**: ordinal, case-insensitive lookup của filesystem, hay collation theo locale là ba mục tiêu khác nhau.
- **Định dạng manifest**: lưu cả original name và comparison key, không chỉ key đã mất thông tin.
- **Phương án collision/ambiguity** khi chuyển volume, runtime hoặc OS.

### 15.1. Ordinal vs linguistic comparison

```powershell
$x = 'caf' + [char]0x00E9
$y = 'cafe' + [char]0x0301

$rawSame = [string]::Equals(
    $x, $y, [StringComparison]::Ordinal
)
$c = [Text.NormalizationForm]::FormC
$canonSame = [string]::Equals(
    $x.Normalize($c), $y.Normalize($c), [StringComparison]::Ordinal
)

"Raw same: $rawSame"
"Canonical same: $canonSame"
```

So sánh **ordinal** kiểm tra đúng dãy code unit; canonical comparison ở đây được xây bằng cách normalize trước rồi mới ordinal compare. Trong khi đó, **linguistic/culture-aware comparison** của một runtime có thể coi hai chuỗi bằng nhau vì quy tắc ngôn ngữ, nhưng đó **không phải** một hợp đồng tra cứu file trên mọi volume.

### 15.2. Kiểm tra từng bước chuyển đổi, không chỉ kết quả cuối

Khi app tạo tên file theo pipeline:

```text
Tên người dùng gõ
  -> trim khoảng trắng
  -> normalize FormC
  -> thay ký tự bị cấm bằng "_"
  -> giải quyết case/collision
  -> tạo file
```

thứ tự các bước **có thể ảnh hưởng kết quả**. Ví dụ hai tên khác nhau có thể cùng thành một tên sau bước thay ký tự bị cấm, dù trước bước đó không canonical-equivalent. Thậm chí nếu NFC key khác nhau, một filesystem đích có thể gộp tên vì case-insensitivity.

Thiết kế tốt phải:

1. Ghi chính sách cho **từng phép biến đổi**.
2. Tính collision **sau mỗi biến đổi có thể mất thông tin**, không chỉ trước.
3. Có rule duy nhất để đặt suffix hoặc dừng; không silently overwrite.
4. Kiểm tra **kết quả tạo file thực**; không dùng `Test-Path` trước rồi coi đó là lock tuyệt đối.
5. Lưu mapping/metadata để truy hồi tên gốc khi cần.

### 15.3. Security: normalization không phải sanitization

Chuẩn hóa Unicode **không thay thế**:

- Kiểm tra path traversal như `..` hoặc separator khi user được cấp path component.
- Danh sách tên dành riêng/không hợp lệ của platform, gồm tên thiết bị Windows và syntax drive/UNC.
- Kiểm soát quyền và symbolic link/reparse point.
- Giới hạn độ dài tên/path và giới hạn số lượng file.
- Kiểm tra ký tự điều khiển, ký tự vô hình hoặc tên gây hiểu nhầm khi hiển thị.
- Đảm bảo tên đích không ghi đè/tạo alias tới đối tượng khác.

Ví dụ, NFC không loại bỏ ý nghĩa của `..\` trong một đường dẫn Windows hoặc `../` trong Unix. Một ứng dụng nhận path từ nguồn không tin cậy phải kiểm tra **path resolution và access policy** ở đúng tầng OS, không đơn giản normalize string rồi cho là an toàn.

## 16. Runbook chẩn đoán tên tệp Unicode

Khi báo lỗi là “file có thật nhưng lệnh nói không tìm thấy”, tránh đổi tên thử ngay. Hãy đi theo thứ tự:

### Bước 1 — Ghi nhận nơi và cách gọi

- Shell: CMD, Windows PowerShell 5.1, PowerShell 7, Bash, Zsh hay ứng dụng GUI?
- OS và filesystem **đúng volume chứa entry**, không chỉ OS trên máy đang chạy.
- Local path, UNC/SMB path, network mount hay cloud-synced folder?
- Đường dẫn được gõ tay, copy từ trình duyệt, đọc từ CSV/JSON, Git/ZIP, hay lấy từ API liệt kê?
- Chuỗi có thể đi qua **nhiều lần encode/decode hoặc escape** không?

Chỉ sau khi biết ranh giới đó mới quyết định nên kiểm tra string Unicode, raw bytes hay path lookup.

### Bước 2 — Xem tên entry thực tế

Trên PowerShell, liệt kê **một thư mục được chỉ rõ** và in UTF-16 code units:

```powershell
$folder = 'C:\Data'

# Chỉ chạy khi folder tồn tại và bạn có quyền liệt kê.
Get-ChildItem -LiteralPath $folder -Force -ErrorAction Stop |
    ForEach-Object {
        $units = foreach ($unit in $_.Name.ToCharArray()) {
            '{0:X4}' -f [int][char]$unit
        }
        [pscustomobject]@{
            Name     = $_.Name
            Utf16Hex = $units -join ' '
            FormC    = $_.Name.IsNormalized([Text.NormalizationForm]::FormC)
        }
    }
```

`C:\Data` chỉ là ví dụ. Không quét ổ đĩa toàn bộ hoặc gửi danh sách path cho bên thứ ba nếu dữ liệu có tính nhạy cảm.

Trong Bash trên Unix, nếu chỉ cần **xem bytes của một tên có sẵn**:

```bash
# Biến name phải đến từ nguồn bạn đã xác minh.
printf '%s' "$name" | od -An -tx1
```

Nếu tên đến từ `find`, dùng `-print0` và loop `read -r -d ''` như mục 14 để không làm hỏng tên chứa newline.

### Bước 3 — So sánh ở đúng tầng

| Dấu hiệu | Nghi vấn chính | Kiểm tra tiếp |
|---|---|---|
| Tên hiển thị giống, hex UTF-16/UTF-8 khác | NFC/NFD hoặc ký tự trông giống | Normalize cả hai về FormC và kiểm tra ordinal equality |
| Normalize FormC vẫn khác | Confusable, zero-width, ký tự khác thật | In đầy đủ code point/units và kiểm tra policy |
| Hai path khác case | Case sensitivity | Thử tra cứu trên đúng volume và settings |
| Tên hiện ký tự `?` hoặc ô vuông | Encoding/code page/font | Kiểm tra tên qua API Unicode và raw bytes |
| Ở Linux mở được, sync sang macOS không đủ file | Normalization collision hoặc quy tắc storage đích | Inventory source/destination, map tên và nội dung |
| Git báo đổi tên kỳ lạ sau checkout | Filesystem transformation hoặc Git path presentation | So tree/index path với working tree; xem config liên quan |
| Chỉ lỗi từ CMD, PowerShell đọc được | ANSI/code page, quoting hoặc parser CMD | Thử API .NET `-LiteralPath` và phân tích các tầng |
| `Test-Path` đúng mà lệnh sau lỗi | Rename/race, quyền hoặc khác cách resolve | Kiểm tra operation thực, mở handle khi cần |
| Tên có emoji và code-unit count bất ngờ | UTF-16 surrogate pair | Dùng scalar-aware enumeration thay vì coi một `char` là một code point |
| Windows không tạo được tên từ ZIP | Reserved name, path length, case hoặc Unicode collision | Đọc lỗi tạo file và policy volume, không tự normalize cho có |

### Bước 4 — Đừng làm biến mất chứng cứ

Trong khi điều tra, **không** đổi tên hàng loạt khi chưa biết collision; mở file ở chế độ ghi đè chỉ để thử path; chuyển tất cả tên thành ASCII không dấu; chạy `chcp 65001` rồi kết luận lỗi đã biến mất; bỏ qua các ký tự vô hình; hoặc dump toàn bộ danh sách filename ra log công khai.

### Bước 5 — Ghi lại kết luận có thể kiểm chứng

Một báo cáo kỹ thuật nên có:

```text
OS / volume / filesystem / mount:
Shell + version:
Actual entry name (escaped or UTF-16/UTF-8 hex):
Requested name (escaped or hex):
Canonical FormC equal?:
Case-only difference?:
Directory lookup result:
Observed error code and stage:
Potential collision at destination?:
Proposed action (no overwrite / manual mapping):
```

Ghi code point/hex chỉ khi phù hợp quyền truy cập và không làm lộ tên file nhạy cảm. Với tên tệp chứa thông tin cá nhân, có thể dùng dữ liệu demo tương đương để minh họa lỗi.

## 17. Ma trận kiểm thử trước khi triển khai trên nhiều filesystem

Một bộ test chỉ tạo một file `hello.txt` là chưa đủ. Cần có test cho những trường hợp **khác dạng Unicode, khác case, đường dẫn phức tạp và dữ liệu không hợp lệ**.

| Tình huống | Tập tên/đầu vào | Điều cần kiểm tra |
|---|---|---|
| NFC đối chiếu NFD | `café.txt` / `cafe◌́.txt` | Lookup có cùng entry hay khác entry |
| Dấu tiếng Việt có hai dấu | `ắ.txt` và dạng nhiều combining marks | FormC/FormD cho canonical key dự kiến |
| Case khác nhau | `Report.txt` / `report.txt` | Case-sensitive hay insensitive trên volume |
| Confusable khác hệ chữ | Latin a / Cyrillic а | Không coi cùng nhau chỉ nhờ NFC |
| Invisible character | Tên có U+200B | Hiển thị/cảnh báo, tránh chọn nhầm |
| Fullwidth so với ASCII | `Ａ.txt` / `A.txt` | NFKC có thể gộp; NFC không tự gộp |
| Khoảng trắng | `my report.txt` | Quote/argument binding đúng |
| Ngoặc vuông | `[draft].txt` | Cmdlet dùng `-LiteralPath` |
| Ký tự điều khiển/dòng mới | Unix filename có newline | Dùng NUL-delimited data, không parse `ls` theo dòng |
| Emoji ngoài BMP | Tên chứa emoji | UTF-16 code unit count không bị hiểu sai |
| Tên bị cấm trên đích | `CON.txt` khi chuyển sang Windows | Xử lý theo policy tên dành riêng |
| Hai thư mục canonical-equivalent | NFC/NFD ở parent folder | Collision ở cả path ancestor |
| ZIP/Git checkout | Nhiều tên biểu diễn khác nhau | Không ghi đè/đổi tên âm thầm |
| Phép thử copy ngược | Linux → macOS → Linux | Mapping và hash/metadata sau round-trip |
| Khác code page/locale | CMD `chcp` và Unix `LANG` | Hiển thị có thể đổi, tên disk không tự bị normalize |
| File bị rename giữa chừng | Hai tiến trình thao tác cùng path | Không dựa vào `Test-Path` như lock |

### 17.1. Kỳ vọng nên viết theo điều kiện, không “đóng đinh” mọi OS

Ví dụ một bộ test tích hợp nên theo hợp đồng:

```text
IF target filesystem distinguishes two canonical forms:
    creating both may succeed;
    inventory must report their shared NFC key.
ELSE IF target filesystem matches canonically equivalent forms:
    second CreateNew may fail with collision/exists-related error.

IN EITHER CASE:
    never overwrite an existing file silently;
    record exact entry names and the observed policy.
```

Không viết assertion “mọi máy Mac phải có hai file” hay “mọi Windows phải từ chối file NFD”: kết quả phải được xác nhận trên **volume thực**. Test nên lưu loại volume/mount options và runtime version làm ngữ cảnh.

### 17.2. Unit test normalization khác integration test filesystem

**Unit test** thuần string:

```powershell
$c = [Text.NormalizationForm]::FormC
$nfc = 'caf' + [char]0x00E9
$nfd = 'cafe' + [char]0x0301

if ([string]::Equals($nfc, $nfd, [StringComparison]::Ordinal)) {
    throw 'Unexpected raw equality'
}

if (-not [string]::Equals(
    $nfc.Normalize($c),
    $nfd.Normalize($c),
    [StringComparison]::Ordinal
)) {
    throw 'Canonical normalization comparison failed'
}

'PASS: Unicode canonical equivalence in this runtime'
```

Đây chỉ là test `Normalize(FormC)` của .NET. Nó **không** chứng minh hai path cùng tra cứu một entry. **Integration test** phải làm trên thư mục thử nghiệm ở đúng filesystem, ví dụ mục 7, với bảo vệ no-overwrite và cleanup.

### 17.3. Kiểm tra bộ công cụ dùng trên các platform

Khi có khả năng chạy test thực trên Windows, Linux và macOS, nên thu:

- Phiên bản OS, filesystem type và các tùy chọn volume ảnh hưởng case/normalization.
- Phiên bản PowerShell/.NET hoặc shell/locale nếu công cụ phụ thuộc chúng.
- Kết quả `CreateNew`/`open(O_EXCL)` và lỗi khi tạo tên thứ hai.
- Tên entry mà API liệt kê **trả về thật**, so với tên do ứng dụng yêu cầu.
- Số lượng entry, nội dung file, hash, quyền và khả năng truy cập lại sau copy.
- Tình huống **không rollback được** hoặc cần người dùng quyết định khi collision.

Đừng dùng output Unicode bị terminal render sai làm nguồn xác thực duy nhất; cần log dưới dạng **hex hoặc JSON escaped** với encoding do ứng dụng định nghĩa.

## 18. Bài tập thực hành có đáp án

### Bài A — Một chữ, hai dãy code point

**Câu hỏi:** Hai tên hiển thị `café.txt`. Một tên có U+00E9; tên kia có U+0065 U+0301. Có chắc hai filename string giống hệt nhau không?

**Đáp án:** Không. Dãy code point khác nhau, nên phép so sánh **ordinal** của chuỗi gốc trả false. Chúng **canonical equivalent** và sau NFC sẽ có cùng dạng trong ví dụ; liệu chúng trỏ cùng file hay không còn tùy quy tắc filesystem.

### Bài B — Hex UTF-8 của hai dạng

**Câu hỏi:** Riêng phần chữ `é` dạng NFC và dạng `e + ◌́` có byte UTF-8 nào?

**Đáp án:** NFC `U+00E9` là `C3 A9`. NFD `U+0065 U+0301` là `65 CC 81`. Cả hai có thể hiển thị tương tự nhưng byte khác nhau.

### Bài C — `UTF8` có tự chuyển thành NFC?

Một ứng dụng đọc chuỗi NFD rồi encode thành UTF-8. **Câu hỏi:** Bytes UTF-8 của kết quả có buộc là dạng dựng sẵn NFC không?

**Đáp án:** Không. Encoding chọn byte cho **dãy Unicode hiện có**, không tự thực hiện thuật toán normalization. Muốn NFC phải gọi Normalize(FormC) có chủ đích trước khi encode.

### Bài D — Phân biệt NFD và NFKD

**Câu hỏi:** Dùng NFKD khi đổi tên file có an toàn tương đương NFD không?

**Đáp án:** Không. NFKD có compatibility decomposition, có thể đổi những ký tự như fullwidth A hoặc số khoanh tròn thành ký tự thường, làm mất khác biệt vốn có nghĩa. NFD chỉ sử dụng canonical decomposition/ordering. Không áp NFKC/NFKD tự động lên filename từ user.

### Bài E — Case-insensitive có đồng nghĩa normalization-insensitive?

**Đáp án:** Không. Việc `File.txt` và `file.txt` cùng tra cứu một entry không chứng minh `café.txt` NFC và NFD cũng cùng tra cứu một entry. Kiểm tra case và canonical normalization riêng.

### Bài F — Windows NTFS có tự normalize tên về NFC không?

**Đáp án:** Không có hợp đồng mặc định “NTFS luôn NFC mọi tên”. NTFS/Win32 thường không thực hiện Unicode canonical normalization một cách phổ quát cho filename. Trên một volume thông dụng, hai biểu diễn canonical equivalent có thể là hai tên khác; cần kiểm tra volume và API thật.

### Bài G — HFS+ và APFS có thể được coi cùng một quy tắc?

**Đáp án:** Không. HFS+ lịch sử áp một kiểu decomposition biến thể, còn APFS trên macOS thông dụng có thể giữ representation nhưng so khớp canonical-equivalent theo hướng normalization-insensitive. Hành vi còn phụ thuộc volume và cách API truy cập. Không quy mọi máy Mac là “luôn NFD”.

### Bài H — Tên file Linux có bắt buộc là UTF-8 hợp lệ?

**Đáp án:** Không. Trên ext4 thông dụng, tên directory entry chủ yếu là **byte sequence**, không được chứa NUL hoặc dấu slash trong một thành phần. User-space thường theo convention UTF-8, nhưng filesystem không nhất thiết ép tên phải là UTF-8 hợp lệ.

### Bài I — Vì sao `Get-ChildItem` trả tên khác với chuỗi người dùng gõ?

**Đáp án:** Có thể do filesystem/driver đã chuyển hoặc bảo tồn một dạng Unicode khác, do người dùng nhập khác code point, do trình ứng dụng gõ/text source biến đổi hoặc do terminal render khác. Cần in **UTF-16 code units** từ API và so sánh đúng chuỗi requested, không suy chỉ từ hình ảnh.

### Bài J — Phép so sánh đúng cho raw Unicode representation

```powershell
$nfc = 'caf' + [char]0x00E9
$nfd = 'cafe' + [char]0x0301
```

**Yêu cầu:** Chứng minh hai chuỗi không có cùng dãy UTF-16 code units.

**Đáp án:**

```powershell
[string]::Equals($nfc, $nfd, [System.StringComparison]::Ordinal)
```

Kết quả là `False`. So sánh bằng ordinal khác với một so sánh linguistic/culture-aware và không bị ảnh hưởng bởi việc chúng hiển thị giống nhau.

### Bài K — So sánh sau NFC

**Câu hỏi:** Sau khi chuẩn hóa cả hai chuỗi ở Bài J về FormC, phép so sánh ordinal cho kết quả gì?

**Đáp án:**

```powershell
$c = [System.Text.NormalizationForm]::FormC
[string]::Equals(
    $nfc.Normalize($c),
    $nfd.Normalize($c),
    [System.StringComparison]::Ordinal
)
```

Kết quả là `True`, vì hai chuỗi thuộc cùng lớp canonical equivalence. **Điều này chưa xác định** filesystem có xem hai tên là cùng entry hay không.

### Bài L — `String.Length` cho biết gì?

**Câu hỏi:** `"café".Length` và chuỗi `"cafe" + combining acute` có thể khác nhau không? Có dùng `Length` làm số glyph được không?

**Đáp án:** Có; với ví dụ này, chuỗi dạng precomposed có 4 UTF-16 code units và dạng decomposed có 5. `Length` của .NET đếm UTF-16 code units, **không** đếm grapheme clusters; với emoji ngoài BMP một code point còn có thể dùng hai code units.

### Bài M — `-LiteralPath` có tự chuyển NFD thành NFC?

**Đáp án:** Không. `-LiteralPath` chủ yếu ngăn wildcard expansion của cmdlet trên đường dẫn; normalization/canonical-equivalent lookup phụ thuộc filesystem/API. Truyền nguyên tên trả về từ API liệt kê là lựa chọn đáng tin hơn khi cần mở entry chính xác.

### Bài N — Vì sao nhìn thấy hai file giống hệt trên Linux?

**Tình huống:** Lệnh liệt kê hiển thị hai lần `café.txt`. Nên xóa một file để dọn trùng?

**Đáp án:** Không. Chúng có thể là hai entry riêng với NFC/NFD, **nội dung và metadata khác nhau**. Hãy xem byte filename, canonical comparison key và nội dung/metadata, rồi chỉ thực hiện thao tác xóa/rename có phê duyệt theo chính sách. Không deduplicate bằng mắt hoặc bằng normalization key.

### Bài O — `chcp 65001` sửa lỗi normalization?

**Đáp án:** Không. Đổi console code page có thể cải thiện một phần hiển thị/encoding của chương trình tương thích, nhưng **không tự thay code point của tên file** đã lưu, không đảm bảo sửa lỗi lookup và không biến NFD thành NFC.

### Bài P — Vì sao dùng `NUL` delimiter khi truyền danh sách file trên Unix?

**Đáp án:** Filename Unix có thể chứa newline và khoảng trắng, nên phân cách theo dòng hoặc tách bằng space không an toàn. Byte NUL không được phép trong filename, nên `find -print0` và một consumer hỗ trợ NUL có thể giữ **đúng ranh giới mỗi tên**. Điều này xử lý giao thức truyền tên, không phải Unicode normalization.

### Bài Q — Tên trùng sau NFKC nhưng không trùng sau NFC

**Câu hỏi:** `Ａ.txt` (fullwidth A) và `A.txt` có phải canonical-equivalent không?

**Đáp án:** Không. NFC không mặc định gộp hai tên. NFKC có thể chuyển fullwidth A thành Latin A, nên nếu ứng dụng dùng NFKC làm naming policy, **phải** kiểm tra collision vì hai tên gốc có thể cùng key.

### Bài R — Hai path khác nhau có cùng FormC key ở thư mục cha

```text
source/Café/report.txt
source/Cafe◌́/other.txt
```

**Câu hỏi:** Khi copy sang storage normalization-insensitive, chỉ kiểm tra `report.txt` và `other.txt` có đủ không?

**Đáp án:** Không. Hai **thư mục cha** có thể bị xem là một destination directory, dù basename của file chưa trùng. Cần so sánh/mapping từng path component và các collision có thể xuất hiện sau khi hợp nhất thư mục.

### Bài S — So sánh nội dung sau khi migrate

**Câu hỏi:** Sau khi đổi tên NFC/NFD thành một biểu diễn thống nhất, việc đếm số file bằng nhau có chứng minh dữ liệu không mất không?

**Đáp án:** Chưa đủ. Cần xác minh **nội dung (hash/size), quyền, metadata, đường dẫn/mapping và khả năng tham chiếu từ ứng dụng**; số file bằng nhau không đảm bảo các file đúng đã được giữ. Nếu xuất hiện collision, dừng trước overwrite, không dùng số lượng làm điều kiện duy nhất.

### Bài T — Thiết kế chính sách nhập tên file

**Yêu cầu:** Một dịch vụ nhận filename từ người dùng trên Linux rồi đồng bộ sang Windows và macOS. Bạn cần ba quyết định tối thiểu nào?

**Đáp án:** (1) Chọn **normal form ứng dụng** rõ ràng, thường cân nhắc NFC, và lưu original name để truy hồi; (2) kiểm tra **collision, case rules, ký tự cấm, path traversal, reserved names** trên mọi đích trước khi tạo; (3) quy định **không overwrite âm thầm**, có mapping, log/manifest, kiểm chứng dữ liệu và phương án rollback. NFC đơn lẻ không đủ để bảo đảm hoạt động đa nền tảng.

## 19. Tổng kết và checklist dùng trong thực tế

**Thông điệp chính:** một filename không chỉ là chữ mà con người nhìn thấy trên màn hình. Nó là một **chuỗi code point/code unit hoặc byte** được truyền qua shell, OS API và filesystem, có thể chịu những quy tắc encoding, normalization, case matching và path parsing khác nhau.

### 19.1. Mười nguyên tắc cần nhớ

1. **Cùng hình thức hiển thị không chắc cùng chuỗi:** `U+00E9` khác dãy `U+0065 U+0301`, dù cùng vẽ ra `é`.
2. **Encoding khác normalization:** UTF-8/UTF-16 quy định biểu diễn byte/code unit; NFC/NFD quy định normal form của dãy Unicode.
3. **NFC/NFD khác NFKC/NFKD:** compatibility normalization có thể làm mất phân biệt của ký tự fullwidth, circled numbers và nhiều dạng khác.
4. **Case và normalization độc lập:** case-insensitive không tự đồng nghĩa normalization-insensitive.
5. **Filesystem quyết định lookup:** NTFS, ext4, HFS+, APFS, SMB và cloud layer có thể có quy tắc khác; phải kiểm tra volume/API thực.
6. **Shell quoting không normalize Unicode:** quote bảo toàn cách truyền đối số nhưng không đổi NFC/NFD.
7. **Terminal rendering không phải chứng cứ:** in code units/hex bytes để phát hiện khác biệt, không suy chỉ từ glyph.
8. **Đừng dùng normalize key làm path ghi đè:** giữ original path/handle để mở file đã chọn; tạo key riêng để **phát hiện collision**.
9. **Migrate phải có dry run, no-overwrite và rollback:** tên file có thể là một phần danh tính nghiệp vụ; không tự chuyển sang không dấu hay NFKC.
10. **Bảo mật phải kiểm tra nhiều lớp:** Unicode confusables, ký tự vô hình, reserved names, traversal và quyền truy cập không được giải quyết chỉ bằng `Normalize()`.

### 19.2. Checklist trước khi triển khai một script xử lý tên Unicode

- [ ] Biết chính xác môi trường **shell/runtime/locale** đang chạy và đích filesystem.
- [ ] Chọn và ghi rõ `encoding` cho manifest/output, cùng `normalization form` cho comparison key (nếu có).
- [ ] So sánh chuỗi raw theo **ordinal** khi cần biết code unit có trùng chính xác hay không.
- [ ] Không nhầm string normalization với việc tạo/đổi tên file thực.
- [ ] Đã thử NFC/NFD tiếng Việt, case khác nhau, dấu cách, bracket, emoji và tên không hợp lệ ở đích.
- [ ] Dùng `-LiteralPath`, quoting hoặc API có hợp đồng path rõ.
- [ ] Xử lý tên Unix có newline bằng **NUL delimiters** nếu truyền qua CLI stream.
- [ ] Kiểm tra collision tại basename và mọi path component.
- [ ] Không ghi đè silently; dùng API no-overwrite và kiểm tra return code.
- [ ] Có mapping source-to-destination và phương án **rollback**.
- [ ] Không ghi danh sách filename nhạy cảm hoặc token vào log công khai.
- [ ] Kiểm tra cả **số entry, nội dung, quyền và khả năng mở lại** sau đồng bộ.

**Kết luận:** Giải quyết chính xác lỗi tên tệp Unicode bắt đầu từ việc xác định **dãy ký tự thực**, **normal form**, **quy tắc filesystem** và **các lớp shell/encoding**, chứ không bắt đầu bằng đổi tên tất cả thành một dạng. Kiểm kê an toàn, so sánh có chủ đích và tạo file không ghi đè giúp tự động hóa đáng tin cậy khi chuyển giữa Windows, Linux và macOS.

### Tài liệu kỹ thuật tham khảo

- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/).
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/).
- [Unicode Technical Standard #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/).
- [Microsoft Learn — String.Normalize](https://learn.microsoft.com/en-us/dotnet/api/system.string.normalize).
- [Microsoft Learn — NormalizationForm](https://learn.microsoft.com/en-us/dotnet/api/system.text.normalizationform).
- [Microsoft Learn — StringComparison](https://learn.microsoft.com/en-us/dotnet/api/system.stringcomparison).
- [Microsoft Learn — FileMode.CreateNew](https://learn.microsoft.com/en-us/dotnet/api/system.io.filemode).
- [Microsoft Learn — Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file).
- [Microsoft Learn — Get-ChildItem](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-childitem).
- [Microsoft Learn — about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding).
- [Apple — Technical Note TN1150: HFS Plus Volume Format, Unicode Subtleties](https://developer.apple.com/library/archive/technotes/tn/tn1150.html#UnicodeSubtleties).
- [Apple — Apple File System Guide (APFS)](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/APFS_Guide/Introduction/Introduction.html).
- [Linux kernel — ext4 casefold](https://www.kernel.org/doc/html/latest/filesystems/ext4/casefold.html).
- [Git — git-config (core.precomposeUnicode, core.ignoreCase)](https://git-scm.com/docs/git-config).
- [GNU Findutils — Safe File Name Handling](https://www.gnu.org/software/findutils/manual/html_node/find_html/Safe-File-Name-Handling.html).
