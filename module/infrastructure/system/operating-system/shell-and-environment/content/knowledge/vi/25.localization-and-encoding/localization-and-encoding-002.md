# UTF-8, UTF-16 và code page theo môi trường

Một chương trình in tiếng Việt đúng trên máy phát triển nhưng thành `Tiáº¿ng Viá»‡t` khi chạy qua pipeline. File CSV đọc được trong PowerShell 7 nhưng hiển thị sai trong Windows PowerShell 5.1. Một script `.ps1` chứa ký tự có dấu hoạt động trong Windows Terminal, nhưng lỗi sau khi lưu lại bằng editor khác. Hoặc một người chạy `chcp 65001`, thấy console hiển thị tốt hơn, rồi kết luận mọi file và mọi chương trình Windows đã chuyển sang UTF-8.

Các hiện tượng trên không có cùng nguyên nhân. Để chẩn đoán đúng cần phân biệt **ký tự Unicode**, **byte được lưu/truyền**, **bảng mã dùng khi giải mã**, **cấu hình locale/code page của môi trường**, và **khả năng hiển thị của terminal**.

Bài thuộc chương **Ngôn ngữ và mã hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là hiểu UTF-8, UTF-16 và code page trong môi trường dòng lệnh; sử dụng Bash, PowerShell và CMD để quan sát byte, xử lý stream, cấu hình `LANG`/`LC_CTYPE`, `chcp`, `PATH` và tham số chương trình một cách an toàn; nhận biết lỗi *mojibake*, BOM, ký tự thay thế, lỗi truyền stdin/stdout, và thiết kế script/CI có encoding rõ ràng thay vì chỉ phụ thuộc mặc định của máy.

## 1. Mô hình tổng quát: ký tự, byte, locale và terminal là các lớp khác nhau

Giả sử dữ liệu là chuỗi:

```text
Việt
```

Bạn có thể nhìn thấy bốn ký tự trên màn hình, nhưng để ghi tệp hoặc chuyển qua pipe thì hệ thống cần **biểu diễn chúng thành byte**. Khi đọc lại, chương trình cần biết **byte đã được mã hóa theo quy tắc nào**. Sau đó terminal còn phải dựng các ký tự thành glyph hiển thị.

```mermaid
flowchart LR
    A["Chuỗi ký tự Unicode"] -->|"encode: UTF-8 / UTF-16 / legacy code page"| B["Dãy byte"]
    B -->|"file, pipe, socket, stdout"| C["Dãy byte tới chương trình nhận"]
    C -->|"decode bằng encoding đã chọn"| D["Chuỗi ký tự"]
    D -->|"font / terminal renderer"| E["Glyph trên màn hình"]
    F["locale / code page / cấu hình API"] -.->|"ảnh hưởng một số bước chuyển đổi"| B
    F -.->|"ảnh hưởng một số bước chuyển đổi"| D
```

Một lỗi có thể xuất hiện ở **bước encode**, **bước decode** hoặc **bước render**, và phương pháp sửa khác nhau:

| Lớp có vấn đề | Triệu chứng thường gặp | Cách kiểm tra |
| --- | --- | --- |
| File được ghi sai encoding | Byte thực khác định dạng dự kiến. | Xem byte và xác nhận encoder khi ghi. |
| Reader dùng sai decoder | Mojibake dù byte gốc còn nguyên. | Xác nhận encoding nguồn, giải mã thử bản sao. |
| Byte đã mất khi chuyển đổi | Ký tự thành `?` hoặc `�`; dữ liệu có thể không thể phục hồi đầy đủ. | Tìm bước chuyển đổi gây mất và đối chiếu bản gốc. |
| Terminal thiếu glyph/font | Có ô vuông/tofu nhưng file vẫn đúng. | Kiểm tra code point/byte và thử font/render khác. |
| Input code page khác output code page | Gõ từ bàn phím khác với dữ liệu app in. | Kiểm tra console input/output và chương trình đích. |
| Locale ảnh hưởng phân loại/sắp xếp | `sort`, `grep`, chữ hoa/thường thay đổi hành vi. | Xem `LC_CTYPE`, `LC_COLLATE`, `LC_ALL`; kiểm thử từng tác vụ. |

**Không sửa encoding bằng cách đổi font**, và **không kết luận file sai chỉ vì terminal hiển thị dấu ô vuông**. Phải kiểm tra đúng lớp.

## 2. Unicode không đồng nghĩa với UTF-8

**Unicode** xác định các ký tự và mã số của chúng (*code point*), thường viết `U+XXXX`. Ví dụ:

- `A`: U+0041.
- `é`: U+00E9.
- `😀`: U+1F600.

**UTF-8** và **UTF-16** là hai cơ chế biểu diễn các code point Unicode thành những đơn vị mã và byte. Cùng một chuỗi ký tự có thể được biểu diễn bằng các dãy byte khác nhau nhưng vẫn cho **cùng nội dung Unicode** sau khi giải mã chính xác.

### 2.1. Ba khái niệm cần tách riêng

| Khái niệm | Giải thích | Ví dụ |
| --- | --- | --- |
| **Code point** | Giá trị số Unicode gắn với phần tử ký tự được mã hóa. | `é` = U+00E9. |
| **Code unit** | Đơn vị của một UTF: UTF-8 dùng đơn vị 8 bit, UTF-16 dùng đơn vị 16 bit. | `😀` dùng **hai** code unit UTF-16. |
| **Byte** | Đơn vị 8 bit lưu trong file/stream. | `é` UTF-8 có hai byte `C3 A9`. |

Độ dài chuỗi không có một định nghĩa duy nhất:

- **Số byte** phụ thuộc encoding.
- **Số code unit** phụ thuộc UTF-8/UTF-16 và API.
- **Số code point** không luôn bằng số ký tự người dùng cảm nhận.
- **Số grapheme cluster** là số cụm ký tự hiển thị/người dùng coi là một ký tự.
- **Độ rộng terminal** còn phụ thuộc ký tự kết hợp, emoji, East Asian width, font và terminal.

Không dùng “một ký tự = một byte” khi xử lý tiếng Việt hoặc Unicode.

### 2.2. Chuỗi nhìn giống nhau chưa chắc có code point giống nhau

Chữ `é` có thể được biểu diễn bằng:

- Một code point **U+00E9** (dạng dựng sẵn).
- Hai code point **U+0065 U+0301** (`e` + dấu sắc kết hợp).

Hai chuỗi có thể hiển thị gần như giống nhau nhưng:

- Có số code point khác nhau.
- Cho byte UTF-8 khác nhau.
- Không nhất thiết so sánh bằng nhau theo phép so sánh ordinal/code-unit.
- Có thể có hệ quả cho tên file, key, so khớp và phân tích dữ liệu.

Các dạng chuẩn hóa Unicode như **NFC** và **NFD** giúp biểu diễn văn bản theo quy tắc nhất quán khi nghiệp vụ yêu cầu. **Không tự chuẩn hóa tên file, chữ ký số, hash hoặc dữ liệu định danh** nếu hợp đồng hệ thống yêu cầu giữ nguyên byte.

## 3. UTF-8: độ dài biến thiên theo byte

UTF-8 mã hóa code point Unicode thành **1 đến 4 byte**; phần ASCII U+0000–U+007F có cùng mã byte như ASCII. Đó là một lý do UTF-8 phổ biến cho source code, JSON, log và giao thức văn bản.

| Ký tự | Code point | Dãy byte UTF-8 (hex) | Số byte |
| --- | --- | --- | --- |
| `A` | U+0041 | `41` | 1 |
| `é` | U+00E9 | `C3 A9` | 2 |
| `😀` | U+1F600 | `F0 9F 98 80` | 4 |

UTF-8 **không có vấn đề endian** cho việc sắp xếp các byte trong một code unit như UTF-16. Dãy byte UTF-8 hợp lệ cũng có cấu trúc cho phép decoder nhận biết biên code point và phát hiện nhiều dạng byte không hợp lệ.

### 3.1. UTF-8 không bắt buộc có BOM

BOM (*Byte Order Mark*) là dấu hiệu byte đặt ở đầu một số file text. Với UTF-8:

```text
EF BB BF
```

là biểu diễn UTF-8 của U+FEFF khi dùng làm ký hiệu đầu file. UTF-8 **không cần** BOM để xác định byte order; nhiều quy trình Unix và giao thức mong đợi **UTF-8 không BOM**.

Điểm cần nhớ:

- **UTF-8 có BOM** vẫn là UTF-8, nhưng ba byte đầu có thể làm hỏng chương trình mong `#!` hoặc một header ASCII bắt đầu tại byte 0.
- **UTF-8 không BOM** không thể tự chứng minh bằng cách chỉ nhìn vài byte ASCII: một file toàn ASCII cũng hợp lệ theo nhiều encoding khác.
- Một decoder có thể tự bỏ BOM khi mở file, nhưng decoder khác có thể giữ U+FEFF trong chuỗi kết quả.

### 3.2. UTF-8 và terminal

Terminal hiện đại thường hỗ trợ UTF-8 tốt, nhưng việc nó hiển thị đúng còn phụ thuộc:

- Chương trình gửi **đúng byte UTF-8**.
- Terminal biết diễn giải output theo UTF-8.
- Font có glyph phù hợp hoặc font fallback.
- Chuỗi code point có normal form/combining marks mà renderer xử lý được.

Do đó “đã chọn font Unicode” **không xác định được encoding file**.

## 4. UTF-16: code unit 16 bit, không phải luôn hai byte mỗi ký tự

UTF-16 dùng **code unit 16 bit**. Với code point thuộc vùng BMP không phải surrogate, thường có **một** code unit; với nhiều emoji và ký tự ngoài BMP, dùng **một cặp surrogate**, tức **hai** code unit (4 byte).

| Ký tự | UTF-16 code unit(s) | UTF-16LE bytes | Số byte không tính BOM |
| --- | --- | --- | --- |
| `A` | `0041` | `41 00` | 2 |
| `é` | `00E9` | `E9 00` | 2 |
| `😀` | `D83D DE00` | `3D D8 00 DE` | 4 |

### 4.1. LE và BE khác nhau ở thứ tự byte

- **UTF-16LE**: byte thấp của mỗi code unit đứng trước. `A` → `41 00`.
- **UTF-16BE**: byte cao đứng trước. `A` → `00 41`.

BOM thường gặp:

| Encoding và BOM | Byte mở đầu (hex) |
| --- | --- |
| UTF-8 BOM | `EF BB BF` |
| UTF-16LE BOM | `FF FE` |
| UTF-16BE BOM | `FE FF` |

**BOM là một gợi ý mạnh**, nhưng không phải mọi file UTF-16 đều có BOM. Nếu file UTF-16 thiếu BOM, bên đọc cần biết **LE hay BE** từ hợp đồng định dạng. Chỉ nhìn phần mở đầu đôi khi có thể đoán, nhưng đoán không phải phương pháp dữ liệu đáng tin.

### 4.2. Vì sao UTF-16 dễ gây sự cố với công cụ dòng lệnh?

Nhiều công cụ Unix giả định file text thông thường là chuỗi byte UTF-8/locale encoding, không phải các cặp byte UTF-16LE. Một file chứa:

```text
A
```

nếu là UTF-16LE có thể có byte:

```text
41 00
```

Byte `00` (NUL) chen giữa ký tự ASCII khiến chương trình xử lý file như **binary** hoặc tách bản ghi sai. Một số công cụ hiểu BOM và tự giải mã; một số khác không.

**Không ghép UTF-16LE file vào pipeline UTF-8 chỉ bằng `cat` rồi kỳ vọng nội dung được chuyển mã**. `cat` chuyển byte; nó không tự làm encoder/decoder Unicode.

### 4.3. `.NET String.Length` thường đếm UTF-16 code units

Trong PowerShell (cả Windows PowerShell 5.1 và PowerShell 7+ theo .NET):

```powershell
$text = [char]::ConvertFromUtf32(0x1F600)

"UTF-16 code units: $($text.Length)"
"UTF-8 bytes: $([Text.Encoding]::UTF8.GetByteCount($text))"
```

Với emoji U+1F600:

```text
UTF-16 code units: 2
UTF-8 bytes: 4
```

Hai con số đều đúng theo **hai thước đo khác nhau**. Không dùng `.Length` của một chuỗi .NET làm số byte sẽ ghi vào UTF-8 file, cũng không tự suy là “hai ký tự người dùng”.

## 5. Code page: bảng ánh xạ byte của môi trường legacy

**Code page** là cách hệ thống đặt tên những bảng mã dùng cho ứng dụng legacy và các bộ chuyển đổi chữ. Trước thời Unicode phổ biến, ứng dụng thường lấy byte trong một code page rồi giải mã ra ký tự.

Trên Windows có các nhóm khái niệm:

- **ANSI code page (ACP)**: code page gắn với môi trường hệ thống dành cho nhiều API/ứng dụng “non-Unicode” lịch sử. **Không đồng nghĩa với ASCII**.
- **OEM code page**: những code page truyền thống liên quan DOS/console, có thể khác ACP.
- **Console input/output code page**: code page mà console dùng cho những API byte/legacy tương ứng; có thể xem/đổi bằng `chcp` trong ngữ cảnh CMD.
- **Code page 65001**: định danh Windows thường dùng cho **UTF-8**.

Các con số như `437`, `850`, `1252`, `1258`, `932`, `936`, `65001` xuất hiện trong những ngữ cảnh Windows cụ thể. **Không có một code page duy nhất cho mọi máy Windows**; vùng, cấu hình system locale, ứng dụng và console/terminal host làm kết quả khác nhau.

### 5.1. Một byte có thể mang nghĩa khác khi dùng code page khác

Dãy UTF-8:

```text
C3 A9
```

mã hóa `é`. Nếu một chương trình **đọc hai byte này như Windows-1252**, kết quả có thể là:

```text
Ã©
```

Đó là hiện tượng **mojibake**: byte đúng nhưng **decoder sai**. Một người có thể cố “sửa” bằng cách chuyển đổi thêm nhiều lần, khiến dữ liệu bị mã hóa chồng lớp và khó phục hồi hơn.

**Đổi code page của console sau khi file đã bị ghi sai encoding không tự sửa byte trong file.**

### 5.2. Code page không bao phủ mọi ký tự Unicode

Một code page một byte thường chỉ biểu diễn một tập ký tự hữu hạn. Nếu cố encode một ký tự không có trong bảng mã:

- Encoder có thể **thay bằng `?`**.
- Encoder có thể dùng ký tự gần giống/best-fit mapping theo API.
- Hoặc công cụ có chế độ strict sẽ **báo lỗi**.

Khi dữ liệu đã bị thay bằng `?`, thường **không thể suy lại duy nhất ký tự gốc** chỉ từ file sau biến đổi.

Vì vậy, nếu định dạng và công cụ đều hỗ trợ, **UTF-8 là lựa chọn mặc định hợp lý** cho dữ liệu văn bản mới đa nền tảng. Nhưng không chuyển mã tùy tiện khi đang làm việc với giao thức/thiết bị legacy có hợp đồng code page cụ thể.

## 6. `chcp` trên Windows: nó đổi được gì, không đổi được gì?

Trong **CMD**:

```bat
chcp
```

thường hiển thị **active console code page**. Để yêu cầu UTF-8 code page trong console tương ứng:

```bat
chcp 65001
```

Lệnh trên **thay đổi cấu hình của console** theo cơ chế `chcp`, không phải lệnh chuyển nội dung một file sang UTF-8. Nó cũng **không bảo đảm** mọi ứng dụng bên trong console sẽ lập tức chuyển sang UTF-8: một chương trình có thể tự chọn encoding, dùng API Unicode, vẫn giữ code page khi khởi động, hoặc chỉ xử lý byte theo quy tắc riêng.

### 6.1. Một bảng giới hạn quan trọng

| Bạn thay đổi | Có thể ảnh hưởng | Không tự bảo đảm |
| --- | --- | --- |
| `chcp 65001` | Console code page cho các API ứng dụng phụ thuộc code page. | Chuyển mã file đã có, đổi ACP toàn hệ thống, sửa font, sửa nguồn `.bat`. |
| Font terminal | Glyph được hiển thị. | Byte của file/pipe chính xác. |
| `[Console]::OutputEncoding` trong .NET | Các hoạt động console output tương ứng theo runtime. | Mọi native executable và file redirection được chuyển mã. |
| `$OutputEncoding` trong PowerShell | Cách PowerShell mã hóa text khi truyền **vào stdin native command** ở những ngữ cảnh phù hợp. | Encoding của mọi file `Out-File`, output của mọi native executable. |
| `Get-Content -Encoding ...` | Decoder mà cmdlet dùng để đọc file. | Thay đổi byte trong file nguồn. |
| `Set-Content -Encoding ...` | Cách ghi text vào file tương ứng. | Sửa đúng dữ liệu đã bị giải mã mất thông tin ở bước trước. |

### 6.2. Kiểm tra code page trong CMD

```bat
@echo off
chcp
echo CMD session active
```

Nếu bạn thực sự chạy `chcp 65001` trong một console đang dùng cho công việc, hãy nhận thức rằng nó **đổi trạng thái console** và có thể ảnh hưởng chương trình chạy trong console đó. Để thử có kiểm soát, dùng terminal riêng, ghi lại code page ban đầu, và kiểm tra ứng dụng cần dùng.

### 6.3. Console input và output là hai hướng riêng

Một chương trình có thể đọc input từ keyboard, stdin pipe hoặc file. Console **input code page** và **output code page** có thể là khái niệm tách biệt trong API Windows, dù `chcp` thường thay cả hai theo lệnh tương ứng.

Đặc biệt:

- Dữ liệu từ **file** không tự đi qua console code page.
- Dữ liệu qua **pipe** có thể do chính chương trình encode/decode.
- Ứng dụng dùng API Unicode có thể không phụ thuộc một cách đơn giản vào `chcp`.
- Khi redirect, cách encode có thể **khác** cách chữ được hiển thị trong console.

Không chẩn đoán chỉ bằng `chcp` nếu lỗi thực nằm ở file hoặc ở lệnh PowerShell ghi file.

## 7. CMD `/a` và `/u` không phải tùy chọn “đổi mọi encoding”

`cmd.exe` có các tùy chọn liên quan output của lệnh nội bộ khi chuyển vào file hoặc pipe:

```bat
cmd /?
```

Trong nhiều phiên bản Windows, tài liệu CMD mô tả:

- `/A`: định dạng output nội bộ ra **ANSI** cho pipe/file.
- `/U`: định dạng output nội bộ ra **Unicode**, thường là UTF-16LE, cho pipe/file.

Ví dụ cú pháp minh họa:

```bat
rem Vi du chi dung trong thu muc thu nghiem.
rem cmd /d /u /c "echo Hello" > "test-utf16.txt"
```

**Lưu ý rất quan trọng:** tùy chọn này áp dụng theo các điều kiện của **output nội bộ CMD**, không phải bộ chuyển đổi chung cho mọi executable bên ngoài. Nếu gọi một native CLI vốn tự in UTF-8, `/u` không tự đảm bảo STDOUT của CLI được chuyển sang UTF-16.

Khi kiểm thử byte redirection, cần chỉ rõ **dấu `>` được xử lý ở process CMD nào**, thay vì cho rằng cách đặt quote hoặc parser lồng nhau luôn giống nhau.

## 8. Locale trên Linux/macOS: `LANG`, `LC_CTYPE`, `LC_ALL`

Ở môi trường Unix-like, nhiều chương trình dùng **locale** để quyết định hành vi ngôn ngữ, ký tự và định dạng văn bản. Một locale thường có **mã ngôn ngữ/vùng** và **tên character encoding** (charmap), ví dụ dạng `en_US.UTF-8`, `vi_VN.UTF-8` khi được cài.

Các biến môi trường quan trọng:

| Biến | Ý nghĩa chính |
| --- | --- |
| `LANG` | Giá trị locale mặc định cho các category chưa được ghi đè. |
| `LC_CTYPE` | Phân loại ký tự, xử lý ký tự đa byte và các hành vi liên quan trong chương trình phụ thuộc locale. |
| `LC_COLLATE` | Quy tắc so sánh/sắp xếp chuỗi theo locale. |
| `LC_MESSAGES` | Ngôn ngữ thông báo trong ứng dụng có hỗ trợ. |
| `LC_NUMERIC` | Quy ước dấu phân cách số. |
| `LC_TIME` | Cách biểu diễn thời gian/ngày tháng theo locale. |
| `LC_ALL` | **Ưu tiên cao** khi được thiết lập; ghi đè giá trị category và `LANG` khi ứng dụng dùng locale. |
| `LANGUAGE` | Một số hệ gettext dùng để chọn ngôn ngữ thông báo; **không thay thế** quy tắc charmap của `LC_CTYPE`. |

Thứ tự khái quát cho một category cụ thể: **`LC_ALL`** (nếu có giá trị hợp lệ) → **`LC_<CATEGORY>`** → **`LANG`** → mặc định của chương trình/hệ thống. Các chương trình có thể không tuân locale, hoặc có policy riêng, nên đây là mô hình để kiểm tra, không phải lời hứa cho mọi executable.

### 8.1. Kiểm tra locale hiện hành

Trong Bash hoặc shell Unix-like:

```bash
locale
locale charmap
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
```

Nếu hệ thống có tiện ích `locale`, `locale charmap` có thể in `UTF-8` hoặc tên charset khác. Kết quả phụ thuộc locale đã được cài; một biến đặt thành `vi_VN.UTF-8` **không chứng minh locale đó khả dụng** trên host.

Trên nhiều môi trường Unix-like có thể kiểm tra:

```bash
locale -a
```

Danh sách locale sẵn có có thể khác rõ giữa glibc Linux, musl, BSD, macOS và image container tối giản.

### 8.2. `LC_ALL=C` không phải cấu hình UTF-8 đa nền tảng

Một số script cố định hành vi byte/sắp xếp bằng:

```bash
LC_ALL=C sort input.txt
```

Theo nhiều triển khai, locale `C` dùng quy tắc phân loại byte/ASCII theo thiết kế truyền thống. Nó có thể hữu ích khi cần **thứ tự ổn định theo byte**, nhưng **không nên dùng như cách bật xử lý Unicode/UTF-8**.

Một số hệ cung cấp `C.UTF-8` hoặc `C.utf8` để có locale dạng C nhưng charmap UTF-8. **Tên này không có trên mọi hệ**; phải kiểm tra `locale -a` thay vì hardcode vô điều kiện vào CI.

### 8.3. Dùng locale riêng cho một lời gọi

Trong Bash:

```bash
LC_ALL=C sort -- input.txt
```

Đây là ví dụ minh họa cho hệ có `sort` hỗ trợ cú pháp tương ứng. Cách viết `NAME=value command` thiết lập biến **chỉ cho lời gọi command theo cơ chế shell**, không cần thay toàn bộ profile của người dùng.

Muốn xử lý dữ liệu Unicode, hãy chọn **locale UTF-8 thật có sẵn** và ghi rõ điều kiện, thay vì mặc định mọi môi trường hiện đại đều đã có cùng locale.

## 9. Bash và Unix tools: phân biệt byte stream với ký tự

Shell và pipeline Unix thường nối **file descriptor và byte stream**. Một pipe không mang metadata “UTF-8” hay “UTF-16”. Chương trình nhận phải biết cách diễn giải byte nếu muốn xử lý nội dung như text.

### 9.1. Kiểm tra byte, không chỉ nhìn text

Trong môi trường có `od`:

```bash
printf 'A' | od -An -tx1
```

Đầu ra thường hiển thị:

```text
41
```

Với Bash hỗ trợ `printf` escape dạng hex:

```bash
printf '\xC3\xA9' | od -An -tx1
```

Bạn sẽ thấy hai byte `c3 a9`, **không cần giả định terminal có font chữ `é`**.

### 9.2. UTF-16LE có NUL ngay ở chữ ASCII

Nếu bạn muốn thấy biểu diễn UTF-16LE của `A`:

```bash
printf '\x41\x00' | od -An -tx1
```

Byte là `41 00`. Một số công cụ text truyền thống hoặc chương trình C dùng chuỗi NUL-terminated có thể xử lý byte `00` theo cách không giống văn bản UTF-8.

**Không dùng `echo` để tạo dữ liệu byte chính xác**, vì xử lý `-n`, backslash và newline khác nhau giữa shell. Trong ví dụ byte, ưu tiên `printf` của Bash hoặc API binary rõ ràng.

### 9.3. Đếm byte khác đếm ký tự

Ví dụ khi terminal và shell script đã mã hóa literal đúng UTF-8:

```bash
printf 'é' | wc -c
printf 'é' | wc -m
```

- `wc -c` đếm **byte** (thường 2 với UTF-8 của `é`).
- `wc -m` đếm **ký tự** theo locale/charmap mà công cụ sử dụng.

Với locale không phải UTF-8 hoặc bản công cụ khác nhau, `wc -m` có thể không cho con số người học kỳ vọng. Muốn kiểm tra một ca UTF-8, cần xác nhận **charmap** và nguồn input.

Ngay cả khi `wc -m` cho 1 với `é`, đây là **một code point dựng sẵn**; với `e` + combining accent, số code point có thể là 2 trong khi người dùng nhìn một grapheme.

## 10. Chuyển mã trên Unix bằng `iconv`

Nếu file gốc đã được xác nhận là code page hoặc UTF-16, công cụ như `iconv` (khi được cài) có thể chuyển byte từ encoding nguồn sang encoding đích.

Cú pháp thường gặp:

```bash
iconv -f SOURCE_ENCODING -t TARGET_ENCODING input.txt > output.txt
```

Ví dụ **chỉ chạy nếu file nguồn thực sự là UTF-16LE**:

```bash
iconv -f UTF-16LE -t UTF-8 original-utf16le.txt > converted-utf8.txt
```

Không chạy lệnh trên nếu `original-utf16le.txt` thực tế là UTF-8 hoặc Windows-1258. **Chọn sai encoding nguồn có thể làm dữ liệu hỏng** mà output vẫn nhìn có vẻ hợp lệ ở một số vị trí.

### 10.1. Quy trình chuyển mã có kiểm soát

1. **Giữ nguyên bản gốc** (không redirect output vào chính input).
2. Xác định encoding từ **hợp đồng dữ liệu**, metadata hoặc nguồn tạo file, không chỉ đoán theo font.
3. Xem BOM/byte mẫu; dùng công cụ báo encoding **chỉ như gợi ý**.
4. Chạy decoder với chế độ **báo lỗi** nếu input có chuỗi byte không hợp lệ.
5. Ghi output vào **file riêng**, không truncate nguồn.
6. Kiểm tra dòng, độ dài, ký tự tiếng Việt, dấu kết hợp và sentinel Unicode.
7. Chạy vòng đối chiếu/round-trip khi phù hợp và kiểm tra nghiệp vụ.
8. Chỉ thay thế file sản xuất sau khi có backup và quyền thay đổi.

### 10.2. Tránh chế độ bỏ ký tự lỗi không báo

Một số triển khai `iconv` có cờ như `-c` làm bỏ ký tự không chuyển được hoặc byte không hợp lệ. Dùng nó chỉ để làm lệnh trả `0` có thể **làm mất dữ liệu** mà người vận hành không nhận ra.

Khi chuyển dữ liệu quan trọng, cần biết **số lượng lỗi**, vị trí và cách xử lý, không chỉ loại bỏ byte khó hiểu cho tới khi phần còn lại trông đẹp.

### 10.3. Bài thử chỉ làm việc trong thư mục tạm

Ví dụ trên Unix-like có `mktemp`, `iconv`, `od`, `rm`, `rmdir`:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/utf16le.txt" "$demo_dir/utf8.txt"; rmdir -- "$demo_dir"' EXIT

  # Tao 2 byte UTF-16LE cua chu A trong thu muc do chinh bai thu so huu.
  printf '\x41\x00' > "$demo_dir/utf16le.txt"

  if ! iconv -f UTF-16LE -t UTF-8 \
      "$demo_dir/utf16le.txt" > "$demo_dir/utf8.txt"; then
    printf 'Conversion failed\n' >&2
    exit 1
  fi

  printf 'Source bytes: '
  od -An -tx1 "$demo_dir/utf16le.txt"

  printf 'Output bytes: '
  od -An -tx1 "$demo_dir/utf8.txt"
)
```

Kết quả byte kỳ vọng:

```text
Source: 41 00
Output: 41
```

Script làm việc trong subshell `( ... )` và file trong thư mục tạm riêng. Lệnh `trap EXIT` không bảo đảm cleanup nếu bị `SIGKILL`/mất điện; ví dụ chỉ dành cho môi trường thử nghiệm có các công cụ nêu trên.

## 11. File có BOM: nhận biết, nhưng không xử lý mù quáng

**BOM** có thể giúp chọn decoder khi file format cho phép. Tuy nhiên, nó cũng là một code point nếu decoder không tự loại bỏ.

Có thể nhận biết qua byte đầu:

| Byte đầu | Khả năng |
| --- | --- |
| `EF BB BF` | UTF-8 với BOM. |
| `FF FE` | UTF-16 little-endian với BOM, hoặc định dạng Unicode khác trong những trường hợp nhất định cần thêm ngữ cảnh. |
| `FE FF` | UTF-16 big-endian với BOM. |
| Không có các dãy trên | Có thể là UTF-8 không BOM, legacy code page, UTF-16 không BOM hoặc dữ liệu khác. |

Nếu cần phân tích tệp chính xác, không chỉ nhìn chữ đã được decode. Một reader **có thể tự ẩn BOM**, nên kiểm tra lại bằng công cụ byte nếu nghi đầu file có byte đặc biệt.

### 11.1. Shebang của script Unix cần nằm ngay đầu byte stream

Một script chạy trực tiếp trên Unix thường bắt đầu với:

```text
#!/usr/bin/env bash
```

Nếu file được lưu dưới dạng UTF-8 có BOM, ba byte `EF BB BF` sẽ đứng **trước** `#!`; một số cơ chế thực thi script Unix không nhận diện shebang trong trường hợp đó.

Đối với script Bash/Python được chạy trực tiếp qua shebang, thường chọn **UTF-8 không BOM**, thêm executable permission phù hợp và kiểm tra shebang. Đây không phải yêu cầu tự động của mọi file `.txt`, `.csv` hay `.ps1`.

### 11.2. PowerShell 5.1 đặt ra một yêu cầu khác cho source Unicode

**Windows PowerShell 5.1** có hành vi lịch sử khi đọc script `.ps1` **không BOM**: những byte non-ASCII có thể được diễn giải theo ANSI code page của Windows thay vì UTF-8. Vì vậy, khi cần chạy **script PowerShell 5.1 chứa ký tự Unicode literal**, lưu `.ps1` dưới **UTF-8 có BOM** thường là cách được nhận diện đáng tin hơn.

Với **PowerShell 7+**, UTF-8 không BOM thường là lựa chọn thuận tiện, nhất là cho dự án đa nền tảng. Nếu cùng một file `.ps1` cần được chạy trên cả hai dòng, phải kiểm thử encoding/source và cách **khởi chạy** của nó, đặc biệt khi file cũng chứa Unix shebang. Không có một mẹo “bật chcp” giải quyết mọi tổ hợp.

## 12. Windows PowerShell 5.1: mặc định encoding thay đổi theo từng cmdlet

Một sai lầm phổ biến là nói “Windows PowerShell 5.1 luôn ghi UTF-16” hoặc “PowerShell 5.1 luôn dùng ANSI”. Thực tế **cmdlet và hướng ghi** khác nhau có mặc định khác nhau.

| Hoạt động thường gặp trong Windows PowerShell 5.1 | Hành vi mặc định lịch sử cần lưu ý |
| --- | --- |
| `Out-File` / `>` đối với output PowerShell | Thường ghi **UTF-16LE có BOM**. |
| `Set-Content` khi tạo text mới | Có thể dùng **ANSI code page** mặc định theo môi trường nếu không chỉ rõ encoding. |
| `Add-Content` | Có cơ chế dò BOM/encoding file có sẵn; file không BOM có thể rơi về ANSI. |
| `Export-Csv` mặc định | Có hành vi encoding lịch sử riêng, thường ASCII khi không chỉ định ở 5.1. |
| `Get-Content` đọc file không BOM | Có thể suy theo ANSI code page thay vì mặc định UTF-8 như 7+. |
| `-Encoding UTF8` của nhiều file cmdlet | Có thể tạo **UTF-8 có BOM**, không giống mặc định mới của 7+. |

Đây là các **hành vi tiêu biểu của Windows PowerShell 5.1**, không phải tuyên bố mọi cmdlet do bên thứ ba triển khai đều tuân cùng bảng.

### 12.1. Tại sao output nhìn đúng nhưng file lại khác?

Trong console PowerShell 5.1, chuỗi Unicode có thể hiển thị đúng nhờ .NET string và terminal renderer. Nhưng nếu làm:

```powershell
# Chi minh hoa: tao/ghi de file neu chay.
# 'Xin chào' | Out-File -FilePath '.\report.txt'
```

`Out-File` ở Windows PowerShell 5.1 có thể ghi **UTF-16LE có BOM**. Một ứng dụng chỉ đọc UTF-8 sẽ gặp lỗi khi dùng file ấy.

Vì vậy, **console output** và **file output** phải được kiểm thử riêng.

### 12.2. Khi cần output UTF-8, chọn cụ thể

Trên Windows PowerShell 5.1:

```powershell
# Vi du ghi vao file test rieng; KHONG ghi de file that.
# 'Xin chào' | Set-Content -LiteralPath '.\test.txt' -Encoding UTF8
```

Ở 5.1, `UTF8` có thể có BOM. Nếu hợp đồng đích yêu cầu **UTF-8 không BOM**, sử dụng API .NET với encoding tường minh (xem phần 15) hoặc công cụ phù hợp, thay vì mặc định `-Encoding UTF8` có cùng nghĩa ở tất cả PowerShell versions.

### 12.3. Lưu source `.ps1` khác với encoding output file

Có hai câu hỏi tách biệt:

1. **Engine giải mã chính source `.ps1` bằng gì?**
2. **Lệnh bên trong `.ps1` ghi dữ liệu file bằng gì?**

Một script có BOM để Windows PowerShell 5.1 đọc đúng **vẫn có thể** ghi data bằng UTF-8 không BOM qua API .NET. Ngược lại, một script được lưu UTF-8 không BOM đúng cho PowerShell 7 vẫn có thể gọi native tool ghi file Windows-1252.

Không cố đồng nhất source encoding, stdout encoding và data file encoding thành một tùy chọn duy nhất.

## 13. PowerShell 7+: UTF-8 là mặc định ở nhiều đường text

PowerShell 7+ hiện đại thường dùng **UTF-8 không BOM** làm mặc định cho nhiều file cmdlet và redirection văn bản, giúp thuận tiện hơn trong workflow đa nền tảng.

| Hoạt động | Kỳ vọng phổ biến ở PowerShell 7+ hiện đại |
| --- | --- |
| `Set-Content` text mới | Thường UTF-8 không BOM nếu không chỉ định khác. |
| `Out-File` / PowerShell redirection text | Thường UTF-8 không BOM. |
| `Get-Content` file không BOM | Thường giải mã UTF-8. |
| `Export-Csv` | Thường UTF-8 không BOM, với các tùy chọn encoding rõ nếu cần. |
| Gọi native process | Có cơ chế riêng cho **argument passing, stdin/stdout/stderr**; không suy là luôn byte-transparent. |

### 13.1. Điểm cần chú ý với PowerShell 7.4+

Ở một số dạng redirection **trực tiếp native stdout ra file**, PowerShell 7.4+ có cơ chế **giữ nguyên byte** thay vì chuyển text qua encoder của PowerShell. Điều này **không áp dụng một cách đơn giản cho mọi pipeline, mọi phiên bản hoặc mọi stream**.

Ví dụ:

```powershell
# Khong chay neu chua kiem tra executable va duong dan output.
# & $nativeExe @arguments > '.\output.bin'
```

Muốn đảm bảo output **binary byte-for-byte**, phải xác nhận đúng PowerShell version, kiểu redirection và chương trình native thực sự tạo byte gì. Không nên dùng `Out-File` ở cuối pipeline để ghi binary.

### 13.2. Vì sao không chọn engine theo một câu “7 là UTF-8”?

Cho dù PowerShell 7 mặc định UTF-8 ở nhiều chỗ:

- Một native CLI có thể dùng encoding khác.
- Một file legacy có thể là UTF-16LE hoặc ANSI.
- Một module có thể tạo/đọc file theo API riêng.
- Terminal host và font có thể gây vấn đề hiển thị.
- Input PowerShell từ file khác với input từ keyboard hoặc pipeline.

**Mặc định thuận tiện không thay thế hợp đồng encoding rõ ràng cho I/O sản xuất.**

## 14. PowerShell: phân biệt `$OutputEncoding` và console encoding

Hai biến/trạng thái thường được dùng để chẩn đoán native command:

```powershell
$OutputEncoding
[Console]::InputEncoding
[Console]::OutputEncoding
```

Ý nghĩa thường gặp:

- **`$OutputEncoding`**: encoding mà PowerShell dùng khi **chuyển đối tượng/chuỗi thành text gửi vào stdin của native executable** qua pipeline trong những ngữ cảnh phù hợp.
- **`[Console]::InputEncoding`**: encoding liên quan giao tiếp input của console theo API .NET.
- **`[Console]::OutputEncoding`**: encoding liên quan console output của API .NET và native integration theo ngữ cảnh.

Trong Windows PowerShell 5.1, `$OutputEncoding` có thể mặc định là ASCII theo lịch sử, dẫn tới mất dấu khi đưa PowerShell string qua stdin của chương trình ngoài. Ở PowerShell 7+, mặc định và cách tích hợp thường theo UTF-8 hơn, nhưng cần kiểm tra phiên bản.

### 14.1. Một pipeline có hai phía encoding độc lập

```mermaid
flowchart LR
    P["PowerShell string"] -->|"serialize/encode bằng $OutputEncoding khi áp dụng"| N["stdin byte của native.exe"]
    N -->|"native tự xử lý"| X["native stdout/stderr byte"]
    X -->|"PowerShell decode / host render theo quy tắc phiên bản"| R["Kết quả trong PowerShell"]
```

**Không gộp hai bước**. Đổi encoding khi gửi stdin không có nghĩa reader stdout sẽ tự hiểu cùng encoding. Một công cụ có thể nhận UTF-8 nhưng vẫn in text theo code page khác.

### 14.2. Đừng sửa biến toàn phiên khi chỉ cần một file

Ví dụ nhiều blog đề xuất gán:

```powershell
# Vi du can kiem soat, khong tu dong thuc hien cho moi session.
# $OutputEncoding = [Console]::OutputEncoding
```

Đó có thể là lựa chọn phù hợp trong **một số** hoàn cảnh cũ, nhưng không phải bản sửa chung:

- Console OutputEncoding chưa chắc là encoding native tool mong đợi ở stdin.
- Các API console có thể không áp dụng như nhau cho redirected streams.
- Các native tools khác có thể cần mã hóa khác.
- Thay đổi trong session có thể ảnh hưởng các pipeline sau.

Tốt hơn, xác định hợp đồng của từng tool, test trong **process riêng**, và dùng API I/O tường minh khi phải truyền byte chính xác.

## 15. PowerShell/.NET: encode và decode tường minh, kiểm tra byte

API .NET có sẵn trong PowerShell cho phép kiểm tra các encoding mà không cần phụ thuộc `chcp` hay font.

### 15.1. So byte UTF-8 và UTF-16LE trong bộ nhớ

```powershell
$text = 'é'

$utf8Bytes = [Text.Encoding]::UTF8.GetBytes($text)
$utf16Bytes = [Text.Encoding]::Unicode.GetBytes($text)

'UTF-8:    ' + [BitConverter]::ToString($utf8Bytes)
'UTF-16LE: ' + [BitConverter]::ToString($utf16Bytes)
```

Kết quả kỳ vọng:

```text
UTF-8:    C3-A9
UTF-16LE: E9-00
```

`[Text.Encoding]::Unicode` trong .NET là encoding **UTF-16 little-endian**, không phải một encoding “Unicode chung” không xác định byte order.

### 15.2. Lấy UTF-8 không BOM khi ghi file

Khi muốn dùng UTF-8 không BOM một cách tường minh:

```powershell
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)

# KHONG chay den file quan trong: WriteAllText tao/ghi de path.
# [System.IO.File]::WriteAllText(
#     'C:\Demo\output.txt',
#     'Xin chào',
#     $utf8NoBom
# )
```

`$false` chỉ định encoder **không phát BOM** khi ghi file qua API được dùng phù hợp. Mẫu này có thể áp dụng trên Windows PowerShell 5.1 và PowerShell 7+ khi runtime hỗ trợ constructor tương ứng.

**Quy trình đúng vẫn cần chọn output path riêng**, kiểm tra quyền, log và backup nếu thay file thật.

### 15.3. UTF-8 strict decoder thay vì thay thế ký tự âm thầm

Ví dụ đọc byte **trong bộ nhớ**:

```powershell
$utf8Strict = [System.Text.UTF8Encoding]::new($false, $true)

[byte[]]$bytes = @(0x56, 0x69, 0xE1, 0xBB, 0x87, 0x74)
$text = $utf8Strict.GetString($bytes)

"Decoded: $text"
```

Dãy byte là UTF-8 của `Việt`. Tham số thứ hai `$true` yêu cầu decoder **ném lỗi khi gặp byte sequence UTF-8 không hợp lệ**, thay vì lặng lẽ thay bằng U+FFFD trong nhiều cấu hình lenient.

Nếu nguồn có UTF-8 BOM, bạn cần **nhận biết và xử lý BOM theo hợp đồng** trước khi giải mã thành nội dung nghiệp vụ; `GetString` không phải API tự động xóa BOM trong mọi trường hợp. Không dùng strict UTF-8 decoder cho byte đã biết là UTF-16LE.

### 15.4. Viết/đọc file test trong thư mục tạm của riêng bài

Ví dụ PowerShell tương thích về mặt ý tưởng với Windows PowerShell 5.1 và PowerShell 7+, không sửa cấu hình User/Machine:

```powershell
$demoDir = Join-Path ([IO.Path]::GetTempPath()) `
    ([Guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $demoDir -ErrorAction Stop |
    Out-Null

try {
    $source = Join-Path $demoDir 'sample.txt'

    $encoding = [Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText($source, 'Xin chào', $encoding)

    [byte[]]$raw = [IO.File]::ReadAllBytes($source)
    'First bytes: ' + [BitConverter]::ToString($raw)

    $strictDecoder = [Text.UTF8Encoding]::new($false, $true)
    $decoded = $strictDecoder.GetString($raw)
    "Decoded again: $decoded"
}
finally {
    Remove-Item -LiteralPath $demoDir -Recurse -Force `
        -ErrorAction SilentlyContinue
}
```

Khi chạy trong môi trường test có quyền ghi thư mục tạm, code tạo **một thư mục mới với tên ngẫu nhiên** rồi xóa đúng thư mục ấy ở `finally`. Nếu process bị `SIGKILL`/buộc kết thúc, không có bảo đảm cleanup sẽ chạy.

**Không thay `$demoDir` bằng đường dẫn có dữ liệu quan trọng**: `Remove-Item -Recurse` là thao tác xóa và ví dụ chỉ an toàn trong phạm vi thư mục do chính code tạo.

## 16. Kiểm tra encoding của file trước khi parse

Một công cụ báo “file UTF-8” có thể chỉ đang **đoán theo byte mẫu**. Nhiều file toàn ASCII hợp lệ trong UTF-8 lẫn nhiều code page khác. UTF-16LE thiếu BOM cũng có thể bị phán đoán sai nếu phần mềm chỉ nhìn vài byte.

### 16.1. Các cấp độ bằng chứng

Từ mạnh tới yếu hơn tùy trường hợp:

1. **Đặc tả định dạng/protocol** quy định encoding bắt buộc.
2. **Metadata/header có hợp đồng rõ**, được xác minh phù hợp payload.
3. **Nguồn tạo file** và cấu hình encoder được kiểm tra.
4. **BOM** nếu định dạng cho phép và byte thực phù hợp.
5. **Kiểm tra tính hợp lệ** của byte theo encoder/decoder strict.
6. **Heuristic** dựa vào tần suất ký tự, locale, xác suất; chỉ là gợi ý.
7. **Nhìn terminal rồi đoán**; bằng chứng yếu nhất.

Một file có byte UTF-8 hợp lệ **không nhất thiết được tác giả định nghĩa là UTF-8** nếu nó chỉ gồm ASCII hoặc byte hợp lệ trùng nhau với encoding khác.

### 16.2. Kiểm tra BOM bằng PowerShell, chỉ đọc

```powershell
# Chi chay neu file la nguon duoc phep doc va co that.
$path = '.\input.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    $stream = [IO.File]::OpenRead(
        (Resolve-Path -LiteralPath $path).ProviderPath
    )

    try {
        [byte[]]$prefix = New-Object byte[] 4
        $read = $stream.Read($prefix, 0, $prefix.Length)

        if ($read -gt 0) {
            [BitConverter]::ToString($prefix, 0, $read)
        }
        else {
            'File is empty'
        }
    }
    finally {
        $stream.Dispose()
    }
}
```

Mẫu chỉ đọc tối đa bốn byte đầu, không chuyển mã hoặc ghi đè file nguồn. Nếu có `EF-BB-BF` ở đầu, đó là dấu hiệu UTF-8 BOM; `FF-FE` thường gợi ý UTF-16LE BOM. **Vắng BOM không chứng minh file không phải Unicode.**

## 17. Lỗi mojibake, ký tự thay thế và dấu hỏi

Khi văn bản bị hỏng, hãy quan sát **dạng lỗi** để chọn hướng điều tra.

| Dạng nhìn thấy | Giải thích có thể | Việc cần kiểm tra |
| --- | --- | --- |
| `Ã©`, `Tiáº¿ng` | UTF-8 bytes bị decode như Windows-1252 hoặc một encoding legacy tương tự. | Byte gốc, decoder đầu nhận, có lưu lại dữ liệu sai không? |
| `�` (U+FFFD) | Decoder thay một chuỗi byte không hợp lệ bằng replacement character. | Chế độ decoder strict/lenient; bước chuyển đổi đã mất byte gốc? |
| `?` thay ký tự có dấu | Encoder legacy không biểu diễn được code point và thay bằng `?`. | Encoding đầu ra, có còn bản Unicode nguồn không? |
| Ô vuông/trống glyph | Font/renderer không hiển thị ký tự dù chuỗi có thể đúng. | Code point/byte thật và font fallback. |
| Chữ xen NUL hoặc dấu lạ | UTF-16 bị đọc như byte text 8-bit hoặc sai endian. | BOM và byte `00` xen kẽ. |
| Dấu tiếng Việt kết hợp hiển thị lạ | Normalization/font shaping/width hoặc chuyển đổi không phù hợp. | Chuỗi code point và chuẩn hóa NFC/NFD. |
| File đầu dòng lạ/command không tìm thấy | BOM ở trước header/shebang hoặc metadata bị đọc sai. | Hex byte đầu file. |

### 17.1. Hai lỗi liên tiếp có thể che nhau

Ví dụ:

1. Chuỗi Unicode `é` được mã hóa UTF-8 thành `C3 A9`.
2. Một reader dùng Windows-1252, tạo mojibake `Ã©`.
3. Reader lại ghi chuỗi mojibake này ra UTF-8.

Lúc này file mới là **UTF-8 hợp lệ về byte**, nhưng **nội dung ký tự sai**. Chạy một “UTF-8 validator” sẽ không phát hiện sai nghĩa. Muốn sửa cần biết chuỗi encoding/decoding lịch sử và có bản gốc để đối chiếu.

### 17.2. U+FFFD không tự là bằng chứng file gốc sai

Nếu decoder sai đang được dùng, nó có thể tạo `�` cho byte không hợp lệ **dù nguồn vốn hợp lệ trong code page khác**. Giải pháp không phải “xóa tất cả `�`”; cần xác định **encoding thật của nguồn** và decode lại **từ byte gốc**.

Nếu đã ghi đè file nguồn bằng một bản chứa U+FFFD thay thế, phần thông tin gốc bị thay thường **không thể phục hồi chắc chắn**.

## 18. Encoding của stdin, stdout, stderr và file là các hợp đồng riêng

Một tiến trình có thể có bốn con đường text:

1. **Input file** đọc từ filesystem.
2. **stdin** từ terminal hoặc pipe.
3. **stdout** đi tới terminal, pipe hoặc file.
4. **stderr** đi tới terminal, pipe hoặc file.

Mỗi đường có thể có encoder/decoder riêng hoặc raw bytes. Khi nối hai chương trình:

```text
Producer stdout bytes ---> Consumer stdin bytes
```

**Không có metadata encoding bắt buộc đi theo pipe**. Nếu producer in UTF-8 và consumer nghĩ Windows-1252, đầu nhận có thể tạo mojibake dù terminal của từng chương trình hiển thị đẹp khi chạy riêng.

### 18.1. `2>&1` gộp kênh, không gộp encoding

Trong CMD và Bash có cú pháp redirect FD, `2>&1` thường yêu cầu nối stderr vào stdout ở mức descriptor theo ngữ cảnh. Điều đó **không tự chuyển mã** stderr sang encoding của stdout.

Một CLI có thể ghi thông báo lỗi theo encoding khác với stdout. Gộp hai kênh có thể còn làm mất khả năng phân biệt error với data. Cần có policy log và parsing rõ.

PowerShell có **logical streams** như success/error/warning/verbose; khi tương tác native streams, quy tắc redirection khác nhau theo phiên bản. Không suy rằng `2>&1` trong PowerShell giữ nguyên toàn bộ byte hoặc object semantics như trên Bash.

### 18.2. Kiểm tra lỗi thay vì chỉ xem output đẹp

Một chương trình chuyển mã có thể ghi **output chưa hoàn chỉnh** rồi trả nonzero. Một pipeline có thể lọc được một số dòng hợp lệ rồi chương trình đầu thất bại.

Trong Bash, cần kiểm tra exit status nguồn/pipe theo chiến lược phù hợp (`PIPESTATUS`, `pipefail` khi dùng Bash). Trong PowerShell, dùng `$LASTEXITCODE` cho native command và mô hình `-ErrorAction Stop`/`try/catch` cho cmdlet. Trong CMD, kiểm tra `ERRORLEVEL` ngay sau lệnh theo hợp đồng chương trình.

**Text hiển thị đúng không đồng nghĩa thao tác I/O hoàn thành thành công.**

## 19. Tên file Unicode: không phải mọi shell đối xử như nhau

Một filename có thể chứa ký tự tiếng Việt hoặc emoji. Nhưng:

- **Windows NT filesystems và API Unicode** thường dùng biểu diễn ký tự liên quan UTF-16 cho đường dẫn, không phải mặc định UTF-8 byte path.
- **Unix-like filenames** thường được biểu diễn dưới dạng chuỗi byte theo quy tắc filesystem/API; nhiều công cụ giả định UTF-8 theo locale, nhưng không phải mọi dãy byte tên file đều bắt buộc UTF-8 hợp lệ.
- Case sensitivity khác nhau giữa Windows/Linux/macOS, và macOS có những chi tiết normalization lịch sử theo filesystem.
- CMD, PowerShell và Bash có **cách parse quoting, wildcard và escape khác nhau**.

### 19.1. Không chia pathname bằng dòng

Trên Unix-like, tên file có thể chứa newline. Nếu dùng:

```bash
find . -type f | while read line; do ...
```

làm giao thức tên file tùy ý, ranh giới dòng có thể bị nhầm. Với các công cụ hỗ trợ, dùng cơ chế **NUL-delimited** như `find -print0`, `read -d ''` của Bash hoặc API filesystem.

Trên Windows CMD, `for /F` cũng có giới hạn riêng về dòng, `eol`, encoding và ký tự đặc biệt. Không dùng nó như parser file-name tổng quát.

### 19.2. Không dùng `chcp` để sửa lỗi Unicode path mọi ứng dụng

Một executable legacy dùng byte-oriented Windows API có thể phụ thuộc code page, trong khi PowerShell dùng .NET Unicode APIs có thể xử lý path tốt hơn. Chuyển console code page có thể không sửa chương trình thứ ba vẫn dùng một API/encoding khác.

Với thao tác file, **ưu tiên API Unicode rõ**, quote theo đúng shell và xác minh path tại lúc thao tác.

## 20. Source code, dữ liệu và log nên có chính sách encoding riêng

Ba loại tệp có nhu cầu khác nhau:

| Loại | Khuyến nghị mặc định thường hợp lý | Phải kiểm tra thêm |
| --- | --- | --- |
| Script Bash chạy trực tiếp trên Unix | UTF-8 không BOM; shebang ở byte đầu. | LF, quyền executable, locale, version. |
| Script PowerShell 7+ | UTF-8 không BOM thường thuận tiện. | Nền tảng, version, source có Unicode, shebang. |
| Script `.ps1` cần Windows PowerShell 5.1 | UTF-8 có BOM thường giúp nhận diện Unicode source. | Editor/CI, cách launch, BOM nếu chạy trực tiếp trên Unix. |
| File dữ liệu JSON/CSV | Theo **đặc tả/contract**; UTF-8 thường tốt nếu format cho phép. | BOM, delimiter, newline, escape, schema, charset header. |
| Log máy đọc được | Encoding/line ending/version được định nghĩa rõ; thường UTF-8. | stdout/stderr, rotation, redaction, parser và exit code. |
| Dữ liệu legacy bên thứ ba | **Giữ đúng encoding được bên thứ ba yêu cầu** cho tới khi chuyển mã có kiểm chứng. | Code page thực, lỗi encode/decode, backup. |

Không áp dụng “UTF-8 luôn đúng” cho một giao thức bắt buộc UTF-16LE hoặc ứng dụng legacy chỉ chấp nhận code page nhất định. Ngược lại, đừng duy trì code page legacy cho dữ liệu mới nếu mọi thành phần đều hỗ trợ UTF-8.

## 21. Thiết kế CI/CD ít phụ thuộc mặc định host

Một job CI đáng tin có các đặc điểm:

1. **Chỉ định engine**: Bash hay PowerShell 7+ hay Windows PowerShell 5.1/CMD.
2. **Công bố encoding của tệp đầu vào/đầu ra** bằng contract và test.
3. **Chọn locale hợp lệ** trên Unix nếu chương trình phụ thuộc `LC_CTYPE`/`LC_COLLATE`.
4. **Chọn code page chỉ khi chương trình Windows thật sự cần**, không chỉnh `chcp` toàn cục cho mọi bước.
5. **Kiểm tra BOM và newline** tại nơi định dạng yêu cầu.
6. **Dùng codec strict** để fail sớm nếu dữ liệu byte không hợp lệ.
7. **Giữ output riêng với input** khi convert, tránh truncate source.
8. **Kiểm tra exit code** của các công cụ chuyển mã hoặc native CLI.
9. **Test ký tự đại diện**: ASCII, tiếng Việt có dấu, combining marks, emoji ngoài BMP.
10. **Không dump environment/locale/đường dẫn chứa secret** ra log công khai.
11. **Pin version** của runtime/native tool nếu hành vi encoder khác nhau giữa release.
12. **Có rollback** nếu việc migrate file encoding làm dữ liệu sai nghĩa.

### 21.1. Ma trận kiểm thử tối thiểu

| Môi trường | Cần kiểm tra |
| --- | --- |
| Linux Bash locale UTF-8 có sẵn | stdin/stdout UTF-8, `wc -m`, `sort`, byte, BOM. |
| Linux Bash locale `C` | Khác biệt phân loại/sắp xếp ký tự; tránh giả định Unicode-aware. |
| Windows PowerShell 5.1 | Source `.ps1` Unicode, `Out-File` UTF-16LE, `Set-Content -Encoding UTF8` BOM. |
| Windows PowerShell 7+ | UTF-8 mặc định, native argv/stream, redirection theo version. |
| CMD với console code page ban đầu | Output legacy, batch encoding, `for /F`. |
| CMD với `chcp 65001` trong môi trường thử | Kiểm tra ứng dụng cụ thể thay vì tin mọi chương trình đổi encoding. |
| macOS PowerShell/Bash khi có | Locale, filesystem, newline, native executable. |

Chỉ chạy những ô phù hợp **nền tảng chính thức được hỗ trợ**; không đổi code page/service/registry trên máy dùng chung chỉ để điền bảng test.

## 22. Quy trình chẩn đoán lỗi tiếng Việt có thể lặp lại

Một quy trình tốt tránh “thử 10 encoding cho tới khi nhìn giống tiếng Việt”.

### Bước 1 — Ghi nhận nguồn và nơi lỗi xuất hiện

- Văn bản gốc được nhập bằng keyboard, đọc từ file, API hay database?
- Bị lỗi lúc ghi file, lúc pipe, lúc đọc lại hay chỉ lúc hiển thị?
- Lỗi chỉ trên một host hay mọi host?
- Runtime là Windows PowerShell 5.1, PowerShell 7+, CMD, Bash hay native tool nào?
- Có thay `chcp`, `LANG`, `LC_ALL`, `$OutputEncoding` trước khi lỗi không?

### Bước 2 — Giữ nguyên byte gốc

Không mở file bằng editor rồi bấm Save với encoding đoán. Sao lưu file gốc theo chính sách; lấy **byte-level sample** và BOM có kiểm soát. Nếu dữ liệu đến từ pipe, có thể cần một bài thử thu raw bytes do công cụ phù hợp tạo.

### Bước 3 — Xác nhận hợp đồng encoding

Dựa vào đặc tả, nguồn tạo, HTTP charset, header file, manifest hoặc cấu hình application. Nếu chỉ có heuristic, nói rõ đó là **giả thuyết**.

### Bước 4 — Decode thử một bản sao bằng codec strict

Nếu xác nhận UTF-8, dùng strict UTF-8 decoder. Nếu xác nhận UTF-16LE, dùng decoder UTF-16LE đúng endian. Nếu nguồn legacy, chọn code page đúng và kiểm tra các ký tự sentinel.

**Không chạy nhiều lượt encode/decode trên cùng file nguồn.**

### Bước 5 — Kiểm tra terminal và font riêng

Nếu byte/chuỗi đã đúng mà màn hình vẫn sai, kiểm tra terminal app, code page/locale tại thời điểm hiển thị, font và Unicode shaping.

### Bước 6 — Kiểm tra status, rollback và kết quả nghiệp vụ

Một file đọc được không đảm bảo record count, JSON schema, CSV quoting hoặc hash theo yêu cầu còn đúng. Kiểm tra số bản ghi, giá trị, file size, checksum/round-trip khi phù hợp; chỉ sau đó mới triển khai chuyển đổi thật với backup và khả năng rollback.

## 23. Các bẫy hay gặp

| Triệu chứng | Nhầm lẫn | Cách khắc phục |
| --- | --- | --- |
| Đổi font nhưng CSV vẫn hỏng. | Font không phải decoder. | Xem byte/encoding đầu đọc CSV. |
| Chạy `chcp 65001` rồi file UTF-16 vẫn lỗi. | `chcp` không chuyển byte file. | Dùng decoder UTF-16 đúng endian. |
| `Ã©` xuất hiện sau chuyển file UTF-8. | UTF-8 bị đọc như legacy code page. | Decode lại từ byte gốc với UTF-8. |
| `�` xuất hiện trong bản đã lưu. | Replacement đã xóa thông tin. | Tìm bản byte gốc, bật strict decode. |
| PowerShell 5.1 xuất file có nhiều NUL. | `Out-File` có thể là UTF-16LE. | Xác nhận BOM/byte, dùng encoder rõ theo contract. |
| PowerShell 7 ghi file không có BOM. | Mặc định UTF-8 không BOM ở nhiều cmdlet. | Thêm BOM chỉ khi consumer yêu cầu. |
| `.ps1` UTF-8 không BOM lỗi dấu trong 5.1. | Engine cũ có thể dùng ANSI để đọc source. | Dùng UTF-8 BOM cho source 5.1 khi cần Unicode. |
| Bash shebang không được nhận diện. | BOM đứng trước `#!`. | Giữ `#!` ở byte đầu trong script Unix. |
| `wc -c` và `wc -m` khác nhau. | Byte count khác character count. | Kiểm tra locale và encoding. |
| `sort` khác giữa CI và máy dev. | `LC_COLLATE`/locale khác. | Pin locale có sẵn cho tác vụ. |
| Tên file Unicode đi qua `for /F` bị biến đổi. | CMD parser/encoding/delayed expansion. | Dùng API file mạnh kiểu hoặc cơ chế tên file an toàn. |
| Emoji có `.Length` bằng 2. | .NET string dùng UTF-16 code units. | Phân biệt code unit, code point và grapheme. |
| `$OutputEncoding` đổi mà native stdout vẫn sai. | Nó thường chi phối hướng stdin text sang native. | Kiểm tra decoder stdout/console/API của đích. |
| Pipe hiển thị đúng nhưng chương trình nhận sai. | Producer/consumer khác decoder. | Thu raw bytes ở ranh giới pipe. |
| `iconv` trả file trông đẹp nhưng mất dấu. | Có thể chọn sai source charset hoặc dùng bỏ lỗi. | Strict conversion, kiểm tra record/sentinel. |
| File không BOM bị đoán nhầm. | Không BOM không quyết định charset. | Hợp đồng nguồn và strict validation. |
| `LC_ALL=C` làm regex Unicode sai. | Locale C không tự là UTF-8. | Dùng locale UTF-8 thật có sẵn nếu cần ký tự đa byte. |
| Redirect stdout đúng nhưng stderr sai. | Hai kênh có thể dùng cách encode khác. | Kiểm tra riêng từng stream và chương trình. |

## 24. Bảo mật và độ tin cậy khi chuyển mã

Encoding còn có tác động an toàn ngoài vấn đề hiển thị:

- **Unicode confusables/homoglyphs:** hai tên nhìn gần giống nhau nhưng code point khác, dễ gây nhầm user/file/host.
- **Normalization:** một chữ có nhiều biểu diễn Unicode; so sánh khác nhau có thể ảnh hưởng phân quyền, định danh và hash.
- **Decoder lenient:** byte sai bị thay bằng `�` hoặc `?`, làm mất dữ liệu phân biệt.
- **Byte order và BOM:** trình xử lý tin đầu file bắt đầu bằng header có thể bị đánh lừa hoặc từ chối.
- **NUL trong UTF-16:** chương trình byte-oriented có thể cắt/truncation sai ở những ranh giới xử lý chuỗi.
- **Input injection:** không ghép tên file hoặc dữ liệu chưa tin cậy vào lệnh `cmd /c`, `call`, `eval` hoặc `Invoke-Expression`, dù bạn tin chuỗi đã “được mã hóa đúng”.
- **Log và secret:** byte dump có thể chứa token, đường dẫn riêng tư hoặc dữ liệu khách hàng; chỉ lưu mẫu tối thiểu theo quyền được phép.
- **Chuyển mã không nguyên tử:** ghi đè nguồn bằng output của lệnh chuyển mã có thể truncate dữ liệu trước khi lỗi xuất hiện.
- **Charset không được xác thực:** client và server hiểu khác nhau về phần trăm escape, normalization hoặc line ending có thể gây lỗ hổng khi validation một cách và sử dụng một cách khác.

Nguyên tắc: **xác định contract → decode tường minh → validate ở dạng canonical phù hợp → xử lý → encode tường minh → kiểm tra status**. Mã hóa Unicode **không tự thay thế** kiểm soát quyền, xác thực dữ liệu, escaping theo parser hoặc bảo vệ filesystem.

## 25. Bài thực hành

### Bài A — Phân biệt code point và byte

Cho ba ký tự `A`, `é`, `😀`. Điền bảng số byte UTF-8, số code unit UTF-16 và số byte UTF-16LE không BOM. Tại sao `.Length` của `😀` trong .NET string là 2 nhưng người dùng thấy một emoji?

### Bài B — So byte qua PowerShell

Dùng `[Text.Encoding]::UTF8.GetBytes('é')` và `[Text.Encoding]::Unicode.GetBytes('é')`, in kết quả bằng `[BitConverter]::ToString`. So sánh `C3-A9` với `E9-00`. Vì sao `[Text.Encoding]::Unicode` cụ thể là UTF-16LE, không phải tên encoding tùy ý?

### Bài C — Nhận diện BOM

Cho ba file có byte đầu:

```text
EF BB BF 41
FF FE 41 00
41
```

Đối với mỗi file, nêu những encoding có thể suy ra và những điều **chưa thể kết luận**. Tại sao file chỉ có byte `41` không đủ để xác định encoding nguồn?

### Bài D — `chcp` thay đổi được gì?

Trong CMD trên máy test, dùng `chcp` để ghi lại console code page. Giả sử một file là UTF-16LE, việc đổi sang `chcp 65001` có biến file đó thành UTF-8 không? Trình bày ít nhất ba lớp riêng: console, file, native application.

Không tự thay cấu hình máy dùng chung chỉ để làm bài.

### Bài E — `LANG`, `LC_CTYPE`, `LC_ALL`

Trong Bash có tiện ích `locale`, xem `locale charmap` và `locale -a`. Giải thích thứ tự ưu tiên cho `LC_CTYPE`. Nếu đặt `LC_ALL=C`, có thể mặc định `wc -m` xử lý tiếng Việt UTF-8 như locale UTF-8 không? Vì sao?

### Bài F — Byte count và character count

Trong locale UTF-8 thật có sẵn, dự đoán kết quả:

```bash
printf 'é' | wc -c
printf 'é' | wc -m
```

Lặp với `e` + dấu sắc kết hợp theo cách tạo input có kiểm soát. Giải thích sự khác nhau giữa **byte**, **code point** và **grapheme cluster**.

### Bài G — Chuyển UTF-16LE sang UTF-8

Dùng ví dụ `mktemp` + `iconv` ở phần 10.3 (nếu công cụ có sẵn). So byte `41 00` nguồn và `41` output. Tại sao `cat` một file UTF-16 không tự chuyển mã? Vì sao phải dùng **file output riêng**?

### Bài H — PowerShell 5.1 và 7+

Lập bảng cho `Out-File`, `Set-Content`, `Get-Content` và `-Encoding UTF8` ở Windows PowerShell 5.1 so với PowerShell 7+. Chỉ ra trường hợp UTF-8 **có BOM** và **không BOM** khác nhau. Vì sao không thể suy source encoding của `.ps1` từ encoding file mà script ghi ra?

### Bài I — BOM và Unix shebang

Một script Bash bắt đầu với byte `EF BB BF 23 21`. Dãy `23 21` là `#!`. Tại sao một số hệ Unix không thực thi trực tiếp script qua shebang? Nếu script `.ps1` cần chạy bằng Windows PowerShell 5.1 và chứa chữ tiếng Việt, nhu cầu BOM có thể khác thế nào?

### Bài J — Strict decoder và dữ liệu mất dấu

Dùng `[Text.UTF8Encoding]::new($false, $true)` để decode một dãy byte UTF-8 hợp lệ. Thử một dãy byte UTF-8 không hợp lệ **trong bộ nhớ** và bắt exception. Vì sao không nên dùng chế độ tự thay byte lỗi bằng `�` khi đang chuyển hồ sơ quan trọng?

### Bài K — Mojibake nhiều lớp

Giả sử byte `C3 A9` đúng là UTF-8 của `é`, nhưng một reader giải mã thành `Ã©`, rồi ghi lại chuỗi sai dưới UTF-8. Tại sao file mới vẫn là UTF-8 hợp lệ? Muốn phục hồi đáng tin, bạn cần những bằng chứng nào và vì sao không nên đổi encoding liên tục trên file ấy?

### Bài L — Native stdin/stdout

Trong PowerShell, so sánh mục đích của `$OutputEncoding` và `[Console]::OutputEncoding`. Nếu chương trình ngoài đọc UTF-8 stdin nhưng ghi Windows code page ở stdout, thay `$OutputEncoding` có đủ để sửa đầu ra không? Phải đo kiểm ở ranh giới nào?

### Bài M — CMD `/u` và redirection

Đọc `cmd /?` để xác nhận `/a` và `/u` trên Windows đang dùng. Vì sao `cmd /u` ảnh hưởng **output của internal commands tới file/pipe** chứ không bảo đảm mọi executable bên ngoài in UTF-16?

### Bài N — CI tạo log tiếng Việt

Thiết kế một job chạy trên Linux UTF-8 và Windows PowerShell 7:

1. Xác nhận đúng shell/runtime.
2. Định nghĩa log UTF-8, newline policy và error handling.
3. Tạo một dòng có tiếng Việt, combining mark và emoji trong thư mục test.
4. Kiểm tra raw bytes, decode strict và BOM theo contract.
5. Thu exit code của chương trình ghi/chuyển mã.
6. Không log biến môi trường chứa secret.
7. Giữ backup và rollback nếu chuyển đổi output của sản xuất.

Giải thích vì sao một screenshot terminal hiển thị đẹp không đủ làm test encoding.

### Bài O — Tên file Unicode trong Bash/CMD/PowerShell

Một thư mục có tên file chứa tiếng Việt, dấu cách và dấu `!`. So sánh:

- `for /F` của CMD với delayed expansion.
- Vòng đọc dòng output `find` không có NUL delimiter trong Bash.
- API `Get-ChildItem -LiteralPath` hoặc .NET filesystem trong PowerShell.

Phân tích điểm nào có thể nhầm ranh giới tên, mất dấu hoặc tái diễn giải ký tự đặc biệt. Không dùng ví dụ có xóa file.

### Bài P — Chẩn đoán lỗi `???` hoặc `�`

Một hệ thống nhận log có đoạn `"L?i"` hoặc `"L�i"`. Hãy nêu hai đường điều tra khác nhau: encoder legacy thay ký tự lúc ghi và decoder sai lúc đọc. Khi nào cần bản gốc để phục hồi? Vì sao `chcp 65001` ở máy đọc log không tự tái tạo chữ đã mất?

### Bài Q — Normalization và định danh

Hai chuỗi `é` (U+00E9) và `e` + U+0301 nhìn gần giống nhau. Hãy so sánh số code point và byte UTF-8. Với một ứng dụng dùng chuỗi làm khóa dữ liệu hoặc tên file, khi nào nên chuẩn hóa NFC/NFD và khi nào phải giữ nguyên byte vì chữ ký số/hash hoặc hợp đồng giao thức?

### Bài R — Chọn encoding theo hợp đồng

Cho ba yêu cầu:

1. Dữ liệu JSON mới trao đổi giữa Linux và Windows.
2. File nguồn `.ps1` tiếng Việt phải chạy bằng Windows PowerShell 5.1.
3. Một thiết bị legacy chỉ hỗ trợ một code page được nhà sản xuất chỉ định.

Chọn encoding cho từng trường hợp, liệt kê BOM/decoder/encoding của output cần kiểm tra, và giải thích vì sao không thể dùng một giá trị `chcp` hoặc một quy tắc “UTF-8 mọi nơi” thay mọi hợp đồng.

**Kết quả cần đạt:** người học phân biệt được **Unicode code point, UTF-8 byte và UTF-16 code units**, hiểu BOM/LE/BE và sự khác nhau của code page, locale với terminal font; biết tra `chcp`, `LANG`/`LC_CTYPE`/`LC_ALL`, kiểm tra raw bytes bằng `od` và API .NET, nhận biết khác biệt encoding giữa Windows PowerShell 5.1 và PowerShell 7+, chuyển mã với nguồn/đích rõ, tránh mojibake hoặc mất dữ liệu, đồng thời thiết kế pipeline và script Bash/PowerShell/CMD có I/O văn bản an toàn, kiểm chứng được.
