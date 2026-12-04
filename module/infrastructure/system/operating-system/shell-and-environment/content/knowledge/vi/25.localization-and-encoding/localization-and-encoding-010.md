# Thiết lập định dạng dữ liệu ổn định cho tự động hóa

Một script chạy thành công trên máy người viết nhưng thất bại trong CI: ngày `04/12/2026` bị hiểu theo tháng/ngày thay vì ngày/tháng; số `1,234` bị đọc thành `1.234`; CSV tiếng Việt bị lỗi dấu; hoặc một công cụ in thêm dòng `Processing...` làm chương trình đọc JSON báo lỗi. Những tình huống này thường không phải do thuật toán tính toán sai mà vì **đầu ra không có hợp đồng dữ liệu ổn định** giữa các tiến trình, shell, hệ điều hành và locale.

Trong chương **Ngôn ngữ và mã hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** (làm chủ môi trường dòng lệnh, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát giữa Bash/PowerShell), bài học này hướng dẫn cách thiết lập và kiểm chứng **định dạng trao đổi dữ liệu dành cho máy**, thay vì phụ thuộc vào cách terminal hiển thị cho con người. Phạm vi gồm ngôn ngữ/locale, encoding, Unicode, dấu phân cách, thời gian, phiên bản schema, stdout/stderr, mã thoát, và hành vi khi chạy trong SSH, CI, container hoặc Windows.

Sau bài học, bạn có thể:

- Định nghĩa một **data contract** cụ thể cho cả producer và consumer, gồm schema, kiểu dữ liệu, encoding, xuống dòng, thời gian và lỗi.
- Phân biệt **giá trị dữ liệu** với văn bản được format để hiển thị theo locale của người dùng.
- Kiểm soát `LANG`/`LC_*` trong Unix, culture trong .NET/PowerShell và các giới hạn của `chcp` trong CMD.
- Chọn JSON, JSON Lines, CSV/TSV hoặc record phân cách NUL theo khả năng xử lý dữ liệu thực tế.
- Bảo đảm UTF-8, BOM, CRLF/LF và Unicode không gây lỗi giữa những công cụ khác nền tảng.
- Truyền dữ liệu chuẩn qua **stdout**, đưa chẩn đoán ra **stderr**, và kiểm tra exit status thay vì parse lời chào.
- Kiểm chứng hợp đồng bằng các trường hợp góc cạnh: dấu phẩy, dấu nháy, xuống dòng, emoji, số thập phân, timezone, chuỗi rỗng và dữ liệu lỗi.

## 1. Định dạng ổn định không có nghĩa mọi máy cùng ngôn ngữ hiển thị

**Dữ liệu máy đọc được** cần có quy tắc thống nhất để bên nhận tái tạo đúng giá trị. **Hiển thị cho người dùng** lại có thể được bản địa hóa:

| Giá trị logic | Hiển thị cho người dùng | Trao đổi ổn định |
| --- | --- | --- |
| Số thập phân một nghìn phẩy năm | `1.000,5` hoặc `1,000.5` | JSON number `1000.5` |
| Thời điểm có timezone | `04/12/2026 09:30` | `2026-12-04T02:30:00Z` (nếu thực sự là cùng thời điểm UTC) |
| Boolean true | `Có`, `Yes`, `True` | JSON boolean `true` |
| Danh sách ba file | Bảng canh cột | JSON array hoặc JSONL records có schema |
| Lỗi thao tác | Mô tả bằng ngôn ngữ người dùng | Error code, exit status và thông báo chẩn đoán riêng |

Hai chuỗi thời gian trong ví dụ chỉ biểu diễn cùng thời điểm **khi** `09:30` là giờ ở múi giờ UTC+07:00. Nếu không biết timezone, không được tự gắn `Z` vào ngày giờ cục bộ.

Một chương trình có thể hiển thị thông báo tiếng Việt, dùng dấu phẩy thập phân trên giao diện và **vẫn** truyền JSON chuẩn cho chương trình khác. Không cần ép tất cả người dùng nói tiếng Anh; cần **tách localization ở lớp trình bày khỏi serialization ở lớp giao tiếp**.

## 2. Data contract gồm những yếu tố nào?

Hãy mô tả giao tiếp trước khi viết lệnh:

| Thành phần | Câu hỏi phải trả lời |
| --- | --- |
| Format | JSON document, JSON Lines, CSV có header, TSV hay binary frame? |
| Schema | Tên trường, kiểu dữ liệu, trường bắt buộc, null và phiên bản |
| Encoding | UTF-8? Có BOM hay không? Byte invalid được xử lý thế nào? |
| Record boundary | Một document, mỗi dòng một record, hay record dài có length-prefix? |
| Delimiter/escaping | Dấu phẩy, tab, quote, backslash và newline được biểu diễn thế nào? |
| Date/time | UTC hoặc offset; ISO 8601/RFC 3339; độ chính xác giây/millisecond |
| Number | Số nguyên hay thập phân; dấu chấm hay dấu phẩy; giới hạn độ chính xác |
| Ordering | Record có phải theo thứ tự; cần sort ổn định và khóa phụ không? |
| Streams | stdout chỉ chứa dữ liệu? stderr chứa log/lỗi? |
| Exit status | 0 nghĩa thành công? Trường hợp lỗi một phần xử lý ra sao? |
| Evolution | Thêm trường mới, thay tên trường, tương thích phiên bản nào? |

Ví dụ contract giản lược:

```text
Command: report-tool --format=jsonl
stdout: UTF-8, không BOM, mỗi dòng đúng một JSON object
fields: schema_version (integer), id (string), size_bytes (integer)
stderr: UTF-8 diagnostic text, không trộn vào stdout
exit code: 0 thành công; 2 input không hợp lệ; khác 0 là lỗi
time fields: ISO 8601 có offset rõ ràng, ưu tiên UTC
```

Đây là **hợp đồng minh họa**, không phải thông số của một công cụ có sẵn. Điều quan trọng là **hai phía phải chấp nhận cùng một hợp đồng và kiểm thử nó bằng byte thực tế**.

## 3. Lớp dữ liệu, lớp định dạng và lớp trình bày

```mermaid
flowchart LR
    A["Nguồn: object/giá trị có kiểu"] --> B["Chuẩn hóa schema và validate"]
    B --> C["Serialize: JSON/CSV/..."]
    C --> D["Encode thành bytes UTF-8"]
    D --> E["stdout / file / network"]
    E --> F["Decode UTF-8"]
    F --> G["Parse và validate schema"]
    G --> H["Consumer xử lý object"]
    H --> I["Format cho người xem theo locale"]
```

Những lỗi thường xuất hiện khi bỏ qua một lớp: lấy văn bản sau `Format-Table` làm dữ liệu CSV, parse ngày theo locale mặc định của tiến trình, hoặc dùng `split(',')` để đọc CSV có trường chứa dấu phẩy.

**Nguyên tắc:** *serializing* là biến giá trị thành biểu diễn có quy tắc; *formatting* là trình bày dễ đọc cho con người. Một bảng đẹp trên terminal **không phải** giao thức trao đổi ổn định.

## 4. Locale có thể thay đổi đầu ra của cùng một lệnh

Locale là tập quy tắc về ngôn ngữ, so sánh chuỗi, định dạng số, thời gian và xử lý ký tự. Trên nhiều Unix/Linux, các biến môi trường sau có ảnh hưởng:

| Biến/nhóm | Ảnh hưởng thường gặp |
| --- | --- |
| `LANG` | Giá trị locale mặc định khi không có override cụ thể |
| `LC_ALL` | Override các category locale trong nhiều triển khai POSIX |
| `LC_NUMERIC` | Dấu thập phân, phân nhóm chữ số |
| `LC_TIME` | Tên tháng/ngày, định dạng thời gian |
| `LC_COLLATE` | Thứ tự so sánh/sắp xếp chuỗi |
| `LC_CTYPE` | Phân loại ký tự và cách xử lý multibyte |
| `LC_MESSAGES` | Ngôn ngữ thông báo của chương trình hỗ trợ bản địa hóa |
| `TZ` | Quy tắc chọn múi giờ của process/tool hỗ trợ |

Ví dụ kiểm tra trong Bash:

```bash
printf 'LANG=%s\n' "${LANG-unset}"
printf 'LC_ALL=%s\n' "${LC_ALL-unset}"
printf 'LC_NUMERIC=%s\n' "${LC_NUMERIC-unset}"
printf 'TZ=%s\n' "${TZ-unset}"
locale
```

`locale` thuộc bộ công cụ thường có trên hệ POSIX/Linux, nhưng khả năng hiển thị và những locale được cài **khác nhau giữa hệ điều hành hoặc container**. Lệnh có thể in đường dẫn/tùy biến hệ thống; không in nguyên environment khi debug CI có secrets.

## 5. Chỉ đặt locale cho một lệnh khi cần

Nếu cần một cách sắp xếp theo thứ tự byte cố định cho **một tác vụ phù hợp**:

```bash
LC_ALL=C sort input.txt
```

Trong Bash, dạng `NAME=value command` đặt biến môi trường cho lời gọi đó (và con của nó theo quy tắc shell), thay vì buộc toàn bộ phiên terminal của người dùng đổi locale.

Đối chiếu:

```bash
export LC_ALL=C
sort input.txt
```

Cách thứ hai làm các lệnh sau trong **cùng shell process** chịu ảnh hưởng cho đến khi đổi/xóa biến, có thể ảnh hưởng thông báo, sort, regex và ký tự Unicode.

**`LC_ALL=C` không phải lựa chọn đúng cho mọi dữ liệu đa ngôn ngữ.** Nó hữu ích cho một số phép so sánh byte/ASCII và định dạng trong tool cụ thể, nhưng không cung cấp xử lý Unicode đầy đủ cho mọi API. Nếu cần UTF-8 và locale ổn định, hãy dùng locale UTF-8 **thực sự được cài**, ví dụ `C.UTF-8` trên những hệ hỗ trợ, thay vì khẳng định locale đó tồn tại ở mọi máy.

## 6. Định dạng dữ liệu ổn định cần độc lập với các câu thông báo đã dịch

Một script sai cách có thể dựa vào văn bản:

```bash
# KHÔNG bền vững: text của tool có thể đổi theo locale/phiên bản.
# if my-tool --status | grep -q 'Success'; then ...
```

Khi cài ngôn ngữ mới, ứng dụng có thể in `Thành công` hoặc `Succès` thay vì `Success`. Bất kể parser tìm đúng từ nào, output cũng có thể thay đổi theo phiên bản hay format.

Ưu tiên thứ tự sau:

1. **Exit status** khi chỉ hỏi tác vụ thành công hay thất bại.
2. **Cờ machine-readable** như `--json`/`--format=csv` khi công cụ thật sự hỗ trợ.
3. **API hoặc thư viện** trả structured values, nếu cần schema phong phú.
4. Nếu buộc parse text, xác định phiên bản, locale, escaping, phát hiện lỗi và kiểm thử kỹ; xem đây là phương án kém bền vững hơn.

Đừng suy diễn rằng `--json` hay `--quiet` tồn tại ở mọi chương trình: cần kiểm tra help và hợp đồng của **đúng executable/phiên bản** đang chạy.

## 7. `LC_ALL=C` và `C.UTF-8` giải quyết các mục tiêu khác nhau

Đây là khác biệt đáng chú ý khi xây pipeline xử lý tên file hoặc tiếng Việt:

| Mục tiêu | Lựa chọn khả dĩ | Điểm cần cẩn trọng |
| --- | --- | --- |
| Sắp xếp byte/ASCII có quy tắc | `LC_ALL=C` khi công cụ hỗ trợ | Không có đầy đủ quy tắc Unicode cho mọi thao tác |
| Chương trình dùng Unicode/UTF-8 | Locale UTF-8 đã được cài, ví dụ `C.UTF-8` | Không phải hệ Unix nào cũng có tên locale đó |
| Đọc thời gian không lệ thuộc ngôn ngữ | Truyền format rõ, UTC/offset | Đừng phụ thuộc `date` format mặc định |
| Giao tiếp JSON/CSV giữa ứng dụng | Serializer với UTF-8 và schema rõ | Locale không thay thế chuẩn dữ liệu |

Muốn biết locale có sẵn:

```bash
locale -a
```

Nếu trong container tối giản chỉ có `C` và `POSIX`, không được giả định đặt `LANG=vi_VN.UTF-8` là đủ để locale xuất hiện. Cần cài/cấu hình locale thông qua cơ chế image/OS tương ứng, hoặc dùng thư viện Unicode/serializer không phụ thuộc định dạng human-readable của locale.

**Không đặt toàn hệ thống `LC_ALL=C` để sửa tạm một câu lệnh**, vì các chương trình còn cần xử lý chữ có dấu và grapheme có thể thay đổi hành vi. Hãy xác định riêng từng vấn đề: encoding, collation, numeric culture hay timezone.

## 8. UTF-8 là lựa chọn trao đổi phổ biến, nhưng phải nói rõ bytes

Unicode mô tả ký tự và mã điểm; **UTF-8** mã hóa các code point thành các byte. Ví dụ:

| Ký tự | Unicode code point | UTF-8 bytes (hex) |
| --- | --- | --- |
| `A` | U+0041 | `41` |
| `é` | U+00E9 | `C3 A9` |
| `€` | U+20AC | `E2 82 AC` |
| `😀` | U+1F600 | `F0 9F 98 80` |

Một code point có thể chiếm **1–4 byte UTF-8**. Một grapheme người dùng thấy như “một ký tự” có thể gồm **nhiều code point** (ví dụ ký tự nền + combining mark). Vì vậy:

- **Byte length** không phải số code point.
- **Số code point** không phải số grapheme.
- **Số ký tự hiển thị** không phải độ rộng cột terminal.

Khi ghi log, cắt chuỗi, căn bảng hoặc đặt giới hạn byte cho giao thức, phải biết đang đo **đơn vị nào**. Không dùng cắt theo byte tùy ý trên UTF-8 rồi tin kết quả vẫn là văn bản hợp lệ.

## 9. Mã hóa đầu ra phải được chọn ở nơi serialize hoặc ghi file

Một tool tạo dữ liệu có thể có đường đi:

```text
object/string trong bộ nhớ
  -> serializer
  -> bytes qua encoder (UTF-8)
  -> stdout/file/socket
  -> decoder của consumer (UTF-8)
  -> parser -> object
```

Nếu producer ghi UTF-8 nhưng consumer đọc theo code page ANSI, chữ có dấu có thể thành ký tự sai. Nếu producer ghi UTF-16LE nhưng consumer đoán UTF-8, parser JSON/CSV có thể báo lỗi ngay từ byte đầu.

**Không thể sửa mọi lỗi encoding bằng cách đổi font terminal.** Font quyết định khả năng **vẽ glyph**, còn encoding quyết định cách **diễn giải bytes**. Một terminal không hiện được emoji có thể vẫn nhận UTF-8 đúng; ngược lại một font đẹp không khắc phục được việc decode sai.

Trong một data contract, ghi rõ ít nhất `encoding=UTF-8` và cách xử lý các byte không hợp lệ: **reject**, thay thế ký tự lỗi hay giải mã theo một codec khác có sự đồng ý từ cả hai phía. Với dữ liệu máy đọc được, **reject thay vì tự sửa âm thầm** thường giúp phát hiện lỗi sớm.

## 10. BOM: byte đánh dấu có thể phá giao thức máy đọc

Một số file Unicode có **byte order mark (BOM)**. Ví dụ:

| Encoding/BOM | Byte đầu thường gặp |
| --- | --- |
| UTF-8 BOM | `EF BB BF` |
| UTF-16 little-endian BOM | `FF FE` |
| UTF-16 big-endian BOM | `FE FF` |
| UTF-8 không BOM | Không có tiền tố BOM |

Với UTF-8, BOM không cần thiết để xác định byte order. Một số consumer chấp nhận UTF-8 BOM, nhưng một số parser/giao thức yêu cầu byte đầu phải là `{`, `[` hoặc ký tự hợp lệ khác. **UTF-8 không BOM** thường là lựa chọn thuận tiện cho JSON Lines, script và trao đổi đa nền tảng.

Không phải mọi file bắt đầu bằng `EF BB BF` đều được mọi phần mềm xử lý như nhau: có công cụ tự bỏ BOM, có công cụ coi BOM là ký tự U+FEFF trong dữ liệu.

Nếu bài toán cần phối hợp với ứng dụng cũ đòi BOM (ví dụ một phiên bản phần mềm nhập CSV), hãy ghi **ngoại lệ đó trong contract** và test, thay vì thay đổi chuẩn mặc định của toàn bộ pipeline.

## 11. PowerShell 5.1 và PowerShell 7+ khác mặc định encoding

Trong **Windows PowerShell 5.1**, một số cmdlet xuất file mặc định **UTF-16LE có BOM** (ví dụ `Out-File` và redirection `>` trong ngữ cảnh thông thường). `Set-Content` và `Export-Csv` có các mặc định/tuỳ chọn khác nhau, không thể suy ra mọi cmdlet đều cùng codec.

Trong **PowerShell 7+**, mặc định của nhiều cmdlet văn bản là **UTF-8 không BOM**. Vì vậy cùng lệnh:

```powershell
'Xin chào' | Out-File -LiteralPath './demo.txt'
```

có thể ghi **bytes khác nhau** giữa các phiên bản nếu không chỉ định rõ encoding. Đây là ví dụ minh họa hành vi, không cần chạy để học nếu không muốn tạo file.

Để ghi UTF-8 **không BOM** nhất quán trên Windows PowerShell 5.1 và PowerShell 7+ khi được hỗ trợ bởi .NET:

```powershell
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
$target = Join-Path (Get-Location) 'demo-output.json'
$payload = '{"message":"Xin chào","count":2}'

[System.IO.File]::WriteAllText(
    $target, $payload + "`n", $utf8NoBom
)
```

Đoạn trên **ghi một file trong CWD** và có thể ghi đè nếu đã tồn tại; khi thử hãy dùng thư mục tạm do bạn sở hữu. Trong chuỗi PowerShell nháy kép, dấu **backtick** theo sau bởi chữ `n` biểu diễn newline; trong ví dụ này đó là **LF**, không phải CRLF.

Khi dùng tham số `-Encoding utf8`, kiểm tra đúng runtime: trong Windows PowerShell 5.1 nó thường tạo **UTF-8 có BOM**, còn trong PowerShell 7+ `utf8` thường tương ứng UTF-8 không BOM. Không đồng nhất tên tham số với hành vi byte trên mọi phiên bản.

## 12. Console encoding không giống file encoding

Trên Windows, ba khái niệm dễ bị gộp:

1. **Encoding của file** do ứng dụng/file API quyết định.
2. **Encoding khi giao tiếp native process qua stdin/stdout** theo cách PowerShell hoặc runtime chuyển đổi.
3. **Console code page và khả năng hiển thị** của terminal/console host.

CMD có lệnh:

```bat
chcp
rem chcp 65001
```

`chcp 65001` yêu cầu chọn active console code page UTF-8 trong môi trường hỗ trợ, nhưng **không buộc mọi ứng dụng ghi file UTF-8**, không thay toàn bộ cấu hình Unicode của runtime, và không bảo đảm một chương trình native cũ hiểu Unicode đúng.

Trong PowerShell, các giá trị như `[Console]::InputEncoding`, `[Console]::OutputEncoding` và `$OutputEncoding` có vai trò khác nhau tùy host/runtime; `$OutputEncoding` chủ yếu liên quan cách PowerShell mã hóa text khi truyền vào **stdin của native process** trong những ngữ cảnh tương ứng.

Không sửa toàn bộ console code page hoặc biến toàn cục để giải quyết một file JSON bị decode sai. Hãy kiểm tra **bytes của file** và **decoder mà consumer thật đang dùng** trước.

## 13. LF và CRLF: thống nhất newline của giao thức

Hai kiểu kết thúc dòng phổ biến:

| Tên | Bytes hex | Nơi thường gặp |
| --- | --- | --- |
| LF | `0A` | Unix/Linux, nhiều giao thức trao đổi |
| CRLF | `0D 0A` | Tệp văn bản Windows truyền thống, một số chuẩn giao thức |

Trong text file, newline là **cách phân tách dòng**. Trong JSON Lines, newline còn là **ranh giới giữa các record**. Nếu consumer chỉ loại LF mà để sót CR cuối dòng, việc so sánh khóa hoặc validate có thể sai.

Chọn chính sách cụ thể: chẳng hạn `line_ending=LF` cho JSONL trong repo/CI, `encoding=UTF-8`, **một JSON object hoàn chỉnh mỗi dòng**, và mỗi record kết thúc bằng LF. Với CSV, parser phải xử lý các quy tắc quoted fields, vì **newline có thể xuất hiện bên trong trường được quote**.

Đừng sửa CRLF thành LF bằng thay thế byte tùy tiện đối với binary file, văn bản ở encoding khác UTF-8 hoặc file có chữ ký/kiểm tra hash không cho phép thay đổi. Nếu yêu cầu chuẩn hóa, thực hiện ở **lớp parse và serialize đúng định dạng**.

## 14. JSON: kiểu dữ liệu và cú pháp độc lập locale

JSON phân biệt rõ string, number, boolean, null, array và object:

```json
{
  "schema_version": 1,
  "id": "vn-001",
  "name": "Cà phê sữa",
  "size_bytes": 1234,
  "ratio": 0.75,
  "active": true,
  "deleted_at": null,
  "tags": ["bán hàng", "quý 4"]
}
```

Trong JSON:

- Giá trị số `0.75` dùng **dấu chấm thập phân**, không dùng `0,75`.
- Giá trị Boolean là `true`/`false`, không phải chuỗi `"true"`.
- `null` khác chuỗi rỗng `""`, số `0` và property bị thiếu.
- Chuỗi được đặt trong dấu nháy kép và có các quy tắc escape `\"`, `\\`, `\n`...
- Dữ liệu Unicode có thể được biểu diễn trực tiếp bằng UTF-8 hoặc escape theo chuẩn JSON; hai biểu diễn có thể tương đương về giá trị sau parse.

**Không tự tạo JSON bằng nối chuỗi**:

```bash
# SAI khi name chứa dấu nháy, backslash hoặc ký tự điều khiển:
# printf '{"name":"%s"}\n' "$name"
```

Phải dùng **serializer** có xử lý escape và kiểu dữ liệu. Với Bash, có thể gọi một ngôn ngữ/thư viện hỗ trợ JSON hoặc dùng công cụ như `jq` **nếu đã được cài**; `printf` tự nó không phải JSON encoder.

## 15. JSON Lines (NDJSON): một record trên mỗi dòng

JSON Lines là lựa chọn hữu ích cho stream nhiều bản ghi:

```jsonl
{"schema_version":1,"id":"a","size_bytes":1024}
{"schema_version":1,"id":"b","size_bytes":2048}
{"schema_version":1,"id":"c","size_bytes":0}
```

Contract ví dụ:

1. Mỗi dòng không rỗng là **một giá trị JSON hoàn chỉnh**; trong ứng dụng này yêu cầu **object**.
2. Mỗi record dùng **UTF-8 không BOM**.
3. Phân tách record bằng **LF**.
4. Không in progress, banner, warning hoặc stack trace vào stdout.
5. Nếu phát hiện record sai, producer trả **exit status khác 0** và chẩn đoán stderr; cách xử lý output đã phát trước lỗi phải được quy định.

Ưu điểm: consumer có thể parse **từng dòng** mà không cần giữ toàn bộ file trong RAM. Tuy nhiên nó **không phải một JSON document duy nhất**: ghép ba object liên tiếp rồi đưa vào một parser JSON thường sẽ báo lỗi `Extra data` hoặc tương đương.

Trong trường `name` có newline, serializer JSON sẽ escape ký tự đó thành chuỗi `\n` (hai ký tự backslash và `n`) trong JSON serialized, không biến newline ấy thành **dòng vật lý mới**. Nếu producer tự chèn newline raw vào JSON string, contract JSONL bị phá.

## 16. CSV: không thể parse đáng tin bằng `split(',')`

CSV thường có một dòng header và nhiều record. Ví dụ:

```csv
id,name,amount
a,"Hà Nội, Việt Nam",12.50
b,"Tên có ""nháy kép""",0.75
c,"Dòng 1
Dòng 2",10.00
```

Tùy dialect CSV, dấu phẩy trong trường phải được quote, dấu nháy kép có thể được escape bằng cách nhân đôi `""`, và trường quote có thể chứa **newline thật**.

Vì vậy:

```text
line.split(',')
```

không phải parser CSV đúng. Nó sẽ cắt sai `"Hà Nội, Việt Nam"`, sai trường có nháy và sai record nhiều dòng.

Nếu hai phía thống nhất **RFC 4180 hoặc dialect cụ thể** thì phải xác định: dấu phân cách, quote/escape, có header, CRLF/LF, encoding, quy ước null/rỗng và cách biểu diễn số/ngày.

Một số ứng dụng spreadsheet xuất CSV dùng `;` làm dấu phân cách dưới locale có dấu phẩy thập phân. **Không suy ra file CSV luôn dùng dấu phẩy**; contract phải nói rõ.

## 17. TSV không giải quyết tự động tab và newline trong dữ liệu

TSV thường phân tách cột bằng **tab** và record bằng newline:

```text
id<TAB>name<TAB>count
a<TAB>Alpha<TAB>2
b<TAB>Beta<TAB>3
```

`<TAB>` trong ví dụ là **ký hiệu minh họa**, không phải tab thực. Khi dùng TSV, phải xác định điều gì xảy ra nếu giá trị `name` chứa tab hoặc newline:

- Cấm và **validate** để từ chối dữ liệu không hợp lệ?
- Dùng cơ chế escape cụ thể?
- Hay đổi sang JSON/CSV có parser và dialect rõ?

TSV thuận tiện khi dữ liệu thực sự đơn giản và schema chặt. Nhưng gọi nó “an toàn vì ít dấu phẩy” là chưa đủ: tab, CR, LF và null vẫn tạo vấn đề nếu không có quy tắc.

## 18. Tên file cần phân cách an toàn, không parse output của `ls`

Trên những filesystem Unix phổ biến, tên file có thể chứa **dấu cách, tab, newline và byte đặc biệt**, nhưng không chứa byte NUL; dấu `/` là separator đường dẫn. Vì vậy đầu ra:

```bash
ls -l
```

được tối ưu để người đọc, **không phải giao thức record an toàn**. Một vòng `for file in $(ls)` còn phân tách theo whitespace và globbing, dễ làm sai tên file.

Với Bash trên Unix, nếu cần duyệt **tên file** qua pipeline, có thể dùng record separator NUL:

```bash
find . -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'Found: <%s>\n' "$file" >&2
done
```

`find -print0` phát từng path kết thúc bằng NUL; `read -d ''` là khả năng riêng của Bash dùng NUL làm delimiter. Mẫu này tránh tách tên file ở dấu cách/newline.

Đoạn ví dụ in tên file kèm newline **chỉ để quan sát**, không phải phát lại giao thức NUL; nếu cần chuyển tiếp path cho chương trình khác, sử dụng `printf '%s\0' "$file"` với đúng ngữ nghĩa format của `printf` và kiểm tra byte thực tế.

`NUL` là phương án tốt trong những bài toán **path stream**, nhưng không thay thế JSON khi bạn cần kiểu dữ liệu, nested object hoặc schema phiên bản.

## 19. Chọn định dạng theo dữ liệu và nhu cầu xử lý

| Format | Ưu điểm | Rủi ro/cần quy ước |
| --- | --- | --- |
| JSON document | Kiểu cơ bản, object lồng nhau, một tài liệu hoàn chỉnh | Phải đọc document/parse đúng; JSON không có comment theo chuẩn |
| JSON Lines | Stream mỗi record độc lập, dễ nối các tool | Cần ranh giới dòng, không có banner; record lỗi xử lý ra sao |
| CSV | Phổ biến với báo cáo, bảng tính | Dialect, delimiter, quote, null, header, kiểu số, newline |
| TSV | Dễ xem khi dữ liệu không có tab/newline | Phải cấm/escape tab, newline, CR; thiếu kiểu dữ liệu |
| NUL-separated paths | Xử lý tên file Unix an toàn với whitespace/newline | Không thể nhét NUL vào tên file Unix; không phải JSON schema |
| Binary có length-prefix | Có thể giữ bytes tùy ý, không cần newline | Phải định nghĩa endian, frame size, version và giới hạn bộ nhớ |

Chọn JSON/JSONL khi có schema rõ và cần trao đổi đa nền tảng. Chọn CSV/TSV cho bảng phẳng, có parser và hợp đồng dialect cụ thể. Chọn NUL khi bài toán thực sự là **danh sách path trên Unix**. Không dùng định dạng “dễ viết `printf` nhất” nếu consumer phải đoán quá nhiều.

## 20. Số nguyên, số thực và độ chính xác không phải chuyện locale đơn thuần

Một số câu hỏi cần quyết định:

- `size_bytes` có chấp nhận số âm không? Giá trị tối đa bao nhiêu?
- `amount` cần số thập phân chính xác để tính tiền, hay floating point xấp xỉ?
- Bên nhận dùng integer 64-bit, decimal, hay JavaScript Number?
- Giá trị rất lớn có vượt **giới hạn biểu diễn an toàn** ở consumer không?

Ví dụ:

```json
{
  "size_bytes": 1234567890123,
  "ratio": 0.875,
  "currency": "VND",
  "amount_minor": 125000
}
```

Ở đây `amount_minor` được định nghĩa là **số nguyên đơn vị nhỏ nhất theo hợp đồng riêng**, không tự mặc định một loại tiền nào cũng có hai chữ số thập phân. Nếu dùng đơn vị tiền, phải khai báo đơn vị/scale.

JSON number có cú pháp độc lập locale, nhưng **không yêu cầu mọi parser giữ độ chính xác số nguyên vô hạn**. Ví dụ consumer dùng IEEE-754 double có thể mất chính xác ở những số nguyên lớn (ngoài vùng safe integer).

Khi cần decimal chính xác đa ngôn ngữ, cân nhắc **integer + scale** hoặc một **decimal string** được xác thực như `"1250.50"`, kèm schema nêu rõ dấu chấm và không có thousand separator.

## 21. Hiển thị số theo locale không phải giao thức trao đổi

Trong các locale khác nhau, cùng một số có thể được hiển thị:

```text
vi-VN (minh họa): 1.234,50
en-US (minh họa): 1,234.50
canonical decimal: 1234.50
```

Không được viết parser:

```text
remove all commas, then parse as decimal
```

vì với `1.234,50` dấu phẩy có thể là dấu thập phân, còn với `1,234.50` dấu phẩy có thể là dấu nhóm.

Thay vào đó, **producer** xuất format chuẩn đã thống nhất, ví dụ JSON number `1234.5` hoặc chuỗi decimal canonical, và **consumer** parse theo contract. Chỉ tại bước hiển thị ra người dùng mới dùng locale của giao diện.

Ví dụ .NET/PowerShell parse một chuỗi **theo invariant culture**:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$number = [decimal]::Parse(
    '1234.50',
    [System.Globalization.NumberStyles]::Number,
    $culture
)

$number.ToString(
    '0.00', [System.Globalization.CultureInfo]::InvariantCulture
)
```

Đây là thao tác **parse/format số thập phân đã xác định rõ**; nếu cần cấm dấu nhóm hoặc hạn chế định dạng đầu vào, hãy dùng NumberStyles phù hợp và validation schema thay vì mặc định `Number` chấp nhận mọi chuỗi bạn mong muốn.

## 22. Thời gian ổn định: UTC hoặc offset tường minh

Văn bản `04/12/2026 09:30` thiếu nhiều thông tin: locale quyết định thứ tự ngày/tháng; timezone chưa xác định; trong các múi giờ có đổi giờ mùa, một số giờ local có thể lặp hoặc không tồn tại.

Giao thức nên chọn:

```text
2026-12-04T02:30:00Z
2026-12-04T09:30:00+07:00
```

Hai giá trị **diễn tả cùng một thời điểm** (ví dụ rõ ràng với UTC+07:00), không phải mọi thời điểm ở địa điểm bất kỳ đều luôn lệch đúng 7 giờ.

Quy tắc:

- Dùng **ISO 8601/RFC 3339** với offset hoặc `Z` (UTC) cho timestamp trao đổi.
- Thống nhất độ chính xác fractional seconds, ví dụ 3 hoặc 6 chữ số, và cách làm tròn.
- Chỉ dùng `Z` khi thời điểm đã được chuyển **sang UTC**.
- Nếu cần **ngày lịch** không có thời gian, dùng dạng `YYYY-MM-DD` và giải thích đó là ngày, không phải mốc UTC.
- Nếu nghiệp vụ cần lịch theo một vùng địa lý, cân nhắc giữ **timezone ID** phù hợp ngoài offset, vì offset không tự mô tả quy tắc DST trong tương lai.

Đừng dùng tên tháng `Dec`/`Tháng 12` hay múi giờ viết tắt `CST` trong dữ liệu máy đọc, vì có thể mơ hồ hoặc bị bản địa hóa.

## 23. Bash: in timestamp có dạng xác định

Trong môi trường có tiện ích `date` hỗ trợ các tùy chọn thông dụng:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

`-u` yêu cầu UTC; format chủ động chọn năm-tháng-ngày giờ:phút:giây, không dựa vào dòng `date` mặc định của locale. Dạng cơ bản này khá phổ biến trên Unix, nhưng phiên bản `date` có thể khác ở những format mở rộng.

Khi muốn giữ offset, định dạng như `%z` có thể cho `+0700` **không có dấu hai chấm**, không đúng chính xác hình thức offset `+07:00` của RFC 3339. Nếu cần giao thức chặt, hãy dùng API datetime có hỗ trợ RFC 3339 hoặc định dạng/validate phù hợp, không chỉ nối `%z` vào một chuỗi rồi gọi đó là chuẩn mọi nơi.

Nếu script nhận một ngày giờ từ người dùng, cần biết nó thuộc timezone nào trước khi đổi sang UTC. Không “sửa” bằng cách gắn đuôi `Z` lên một chuỗi thời gian local.

## 24. PowerShell: format timestamp bằng InvariantCulture

Trong Windows PowerShell 5.1 và PowerShell 7+ có .NET `DateTimeOffset`:

```powershell
$nowUtc = [System.DateTimeOffset]::UtcNow
$nowUtc.ToString(
    'o', [System.Globalization.CultureInfo]::InvariantCulture
)
```

Format round-trip `'o'` cho `DateTimeOffset` biểu diễn ngày giờ và offset tường minh (khi là UTC thường hiển thị `+00:00`). Đây là một chuỗi ISO 8601 phù hợp để giữ thông tin offset theo hợp đồng đã định.

Nếu phía nhận muốn ký hiệu `Z` thay `+00:00`, cần định nghĩa rõ **hình thức canonical** và serializer/parser, không thay một chuỗi `+00:00` tùy tiện trong mọi input.

Trong PowerShell:

```powershell
$nowUtc.ToString('d')
```

có thể cho **ngày hiển thị theo culture hiện hành**, không phải ngày máy đọc theo hợp đồng `YYYY-MM-DD`. Dùng format/culture tường minh ở lớp trao đổi; chỉ bản địa hóa ở lớp trình bày cho con người.

## 25. Sorting và collation: “thứ tự đúng” phải được định nghĩa

Một tập chuỗi:

```text
a
A
á
b
10
2
```

có thể được sắp xếp khác nhau khi dùng thứ tự byte, collation theo ngôn ngữ, so sánh không phân biệt hoa/thường hoặc “natural sort” theo thành phần số.

Trong Bash, khi dữ liệu thật sự chỉ cần **thứ tự byte cố định**:

```bash
LC_ALL=C sort input.txt
```

Nhưng thứ tự byte UTF-8 **không đồng nghĩa** thứ tự từ điển tiếng Việt cho người đọc. Trong PowerShell, `Sort-Object` có ngữ nghĩa so sánh/culture liên quan runtime; đừng giả định nó khớp với `sort` của GNU coreutils hoặc một database collation khác.

Để một pipeline tái hiện kết quả:

1. Định nghĩa **khóa sort** và kiểu dữ liệu của khóa.
2. Chọn **comparer/collation**: ordinal/byte, culture-specific hay numeric.
3. Xác định thứ tự **ascending/descending**, quy tắc null và chữ hoa/thường.
4. Có **khóa phụ** để phá hòa nếu cần kết quả deterministic.
5. Không dựa vào thứ tự trả về của filesystem/API nếu giao thức không bảo đảm.

Ví dụ: báo cáo tài chính dùng `id` ổn định để sort, không dùng tiêu đề đã dịch; giao diện có thể tiếp tục sort theo ngôn ngữ người dùng nếu cần.

## 26. Unicode normalization: hai chuỗi nhìn giống nhau có thể khác bytes

Chữ `é` có thể được biểu diễn bằng:

- **NFC**: một code point `U+00E9`.
- **NFD**: `U+0065` cộng combining acute accent `U+0301`.

Hai dạng có thể hiển thị giống hệt, nhưng **bytes UTF-8 và độ dài chuỗi có thể khác**. Đây là vấn đề khi so sánh ID, tên file, checksum, chữ ký dữ liệu hoặc khóa tìm kiếm.

Trong PowerShell/.NET:

```powershell
$composed = [string][char]0x00E9
$decomposed = "e$([char]0x0301)"

$composed.Length
$decomposed.Length
$composed.Normalize(
    [System.Text.NormalizationForm]::FormC
) -ceq $decomposed.Normalize(
    [System.Text.NormalizationForm]::FormC
)
```

Đoạn này chỉ kiểm tra, không ghi file. Trên .NET, `String.Length` đếm **UTF-16 code units**, không phải grapheme; với code point ngoài Basic Multilingual Plane có thể có hai code units.

Khi định nghĩa giao thức, có thể yêu cầu **NFC** cho những trường text nhất định nếu hợp đồng hai phía cho phép. Tuy nhiên, **không chuẩn hóa mù quáng các byte định danh, hash, chữ ký số, đường dẫn hoặc token**; normalize có thể thay đổi giá trị mà hệ thống nguồn coi là phân biệt. Tên file trên các hệ điều hành còn có quy tắc normalization, case folding và so sánh khác nhau.

## 27. Case folding khác đổi hết sang chữ thường

Không thể giả định `ToLower()`, `-tolower` hoặc `tr '[:upper:]' '[:lower:]'` mang cùng ngữ nghĩa với **Unicode case folding**. Các quy tắc về chữ hoa/thường có thể phụ thuộc locale, phiên bản thư viện hoặc ký tự đặc biệt.

Ví dụ một hệ thống muốn so sánh **ID kỹ thuật** không phân biệt ASCII case thì nên định nghĩa giới hạn `[A-Za-z0-9_-]` và so sánh bằng quy tắc ASCII/ordinal cụ thể. Không dùng “lowercase theo locale hệ thống” để chuẩn hóa ID tùy ý nếu người dùng từ nhiều ngôn ngữ có thể cung cấp Unicode.

Trong PowerShell, nhiều toán tử so sánh chuỗi mặc định không phân biệt hoa/thường, trong khi nhóm `-c...` có thể phân biệt hoa/thường, chẳng hạn `-ceq`. Tính phân biệt hoa/thường **không đủ** để định nghĩa một giao thức so sánh byte; còn cần biết culture, Unicode normalization và runtime.

Nếu cần sắp xếp/chứng thực tên người, nơi chốn hoặc từ vựng, hãy dùng thư viện globalization phù hợp và lưu dữ liệu gốc để người dùng nhìn thấy đúng dấu.

## 28. stdout phải sạch: dữ liệu là dữ liệu, log là log

Một chương trình được gọi bởi script nên có những kênh khác nhau:

```text
stdout (1): JSONL/CSV đã cam kết cho consumer
stderr (2): thông báo debug/progress/error
exit status: thành công hay thất bại
```

Lỗi thiết kế:

```text
Processing 3 records...
{"id":"a","count":2}
{"id":"b","count":3}
Done.
```

Nếu consumer mong JSONL, hai dòng `Processing...` và `Done.` **không phải JSON record**, phá hỏng hợp đồng.

Thiết kế đúng:

```text
stdout:
{"id":"a","count":2}
{"id":"b","count":3}

stderr:
INFO processing 2 records
INFO done
```

Không có quy tắc bắt buộc mọi lời nhắn stderr đều là lỗi. `stderr` là kênh chẩn đoán, có thể chứa progress hoặc warning; sự thất bại nên được truyền bằng **exit status** và/hoặc error record theo giao thức đã định.

Nếu consumer bắt buộc stdout không có **bất cứ byte nào** khi thất bại, producer nên serialize vào bộ đệm/tệp tạm, validate rồi xuất atomically theo khả năng runtime; stream record trực tiếp không thể tự rút lại những bytes đã gửi trước lúc phát hiện lỗi.

## 29. Bash: redirect stderr và kiểm tra exit status

Ví dụ một pipeline xử lý JSON có công cụ `jq` được cài:

```bash
# Dữ liệu ví dụ từ stdin; jq là công cụ tùy chọn phải có sẵn.
printf '%s\n' '{"id":"a","count":2}' |
    jq -e '.count >= 0'
```

`-e` của `jq` có quy tắc exit status riêng; hãy tham khảo tài liệu đúng phiên bản khi dùng trong CI. Để kiểm tra lỗi **cả upstream và downstream** trong Bash:

```bash
set -o pipefail
producer_command | consumer_command
rc=$?
printf 'Pipeline status=%s\n' "$rc" >&2
```

Hai tên `producer_command` và `consumer_command` là placeholder, **không phải lệnh có sẵn**. `pipefail` là khả năng của Bash và một số shell khác, **không thuộc mọi POSIX `sh`**; cách chọn exit code khi nhiều stage thất bại cần hiểu theo quy tắc shell.

**Không dùng `2>&1` vô điều kiện** để gom log vào stream JSONL, vì nó có thể thêm thông báo text vào dữ liệu và làm consumer không parse được:

```bash
# Chỉ minh họa bẫy:
# producer_command 2>&1 | json_consumer
```

Hãy giữ stderr riêng hoặc redirect stderr sang log do bạn quản lý, và kiểm tra mã lỗi của pipeline.

## 30. PowerShell: object pipeline nội bộ khác native stdout

Trong PowerShell:

```powershell
[pscustomobject]@{ Id = 'a'; Count = 2 } |
    Select-Object Id, Count |
    ConvertTo-Json -Compress
```

Các bước trước `ConvertTo-Json` trao **đối tượng .NET**; `ConvertTo-Json` biến object thành **chuỗi JSON** để phát trên success output stream.

Nếu đang tạo dữ liệu cho file/ứng dụng ngoài, **đừng đặt `Format-Table` trước serializer**:

```powershell
# SAI mục tiêu:
# Get-Process | Format-Table Name, Id | ConvertTo-Json
```

`Format-Table` tạo object dành cho **hệ thống format hiển thị**, không phải record tiến trình với schema `Name`/`Id` như bạn kỳ vọng.

Tương tự, `Write-Host` thường dùng host/information stream chứ không nên là cơ chế xuất dữ liệu chính. `Write-Output`/biểu thức giá trị phát vào success stream; `Write-Error` và `Write-Warning` ở những stream chẩn đoán khác. Lúc kết hợp native command, cần cân nhắc encoding/argv và exit code riêng.

## 31. Producer Python phát JSONL UTF-8 ổn định

Một producer cần tránh mặc định encoding và newline của môi trường. Ví dụ tệp `emit_records.py` (người học tự tạo **trong thư mục thử**, không có sẵn trong module):

```python
#!/usr/bin/env python3
import json
import sys
from datetime import datetime, timezone

def main():
    if not hasattr(sys.stdout, "reconfigure"):
        raise RuntimeError("Cần Python 3.7+ với stdout hỗ trợ reconfigure")

    sys.stdout.reconfigure(
        encoding="utf-8", errors="strict", newline="\n"
    )

    timestamp = (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )
    records = [
        {"schema_version": 1, "id": "a", "name": "Cà phê", "size_bytes": 12},
        {"schema_version": 1, "id": "b", "name": "Đường, sữa", "size_bytes": 34},
    ]

    for record in records:
        record["created_at"] = timestamp
        serialized = json.dumps(
            record, ensure_ascii=False, separators=(",", ":"),
            allow_nan=False,
        )
        sys.stdout.write(serialized + "\n")

    print(f"INFO emitted {len(records)} records", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

Giải thích:

- `json.dumps` là **serializer**: tự escape dấu nháy, backslash, newline và ký tự điều khiển.
- `ensure_ascii=False` giữ ký tự tiếng Việt khi encode UTF-8 thay vì bắt buộc escape thành `\\u...`; cả hai cách biểu diễn vẫn có thể mang cùng giá trị sau parse.
- `separators=(",", ":")` giảm whitespace; `allow_nan=False` từ chối NaN/Infinity không thuộc JSON number chuẩn.
- `stdout.reconfigure` yêu cầu UTF-8 nghiêm ngặt với **LF**; timestamp chỉ gắn `Z` sau khi được tạo ở UTC.
- Progress đi vào **stderr**, không phá JSONL ở stdout.

Ví dụ giả định **Python 3.7+** và stdout là `TextIOWrapper` hỗ trợ `reconfigure`. Runtime nhúng hoặc notebook có thể thay stdio; khi cần bytes đúng tuyệt đối, cân nhắc ghi trực tiếp vào stream nhị phân với `encode('utf-8', 'strict')` và quản lý flush/exception rõ ràng.

## 32. Consumer Python xác thực từng JSONL record trước khi tính toán

Tệp thử `consume_records.py`:

```python
#!/usr/bin/env python3
import json
import sys

def main():
    if not hasattr(sys.stdin, "reconfigure"):
        raise RuntimeError("Cần Python 3.7+ với stdin reconfigure")
    sys.stdin.reconfigure(
        encoding="utf-8", errors="strict", newline="\n"
    )

    total_bytes = 0
    count = 0
    try:
        for line_number, raw_line in enumerate(sys.stdin, start=1):
            if not raw_line.endswith("\n"):
                raise ValueError(f"line {line_number}: thiếu LF cuối record")
            if raw_line.endswith("\r\n"):
                raise ValueError(f"line {line_number}: contract yêu cầu LF, không dùng CRLF")
            if len(raw_line) > 1_000_000:
                raise ValueError(f"line {line_number}: record quá dài")

            record = json.loads(raw_line)
            if not isinstance(record, dict):
                raise ValueError(f"line {line_number}: cần JSON object")
            version = record.get("schema_version")
            if type(version) is not int or version != 1:
                raise ValueError(f"line {line_number}: version không hỗ trợ")

            record_id = record.get("id")
            size = record.get("size_bytes")
            if not isinstance(record_id, str) or not record_id:
                raise ValueError(f"line {line_number}: id không hợp lệ")
            if type(size) is not int or size < 0:
                raise ValueError(f"line {line_number}: size_bytes không hợp lệ")

            total_bytes += size
            count += 1
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(
        {"schema_version": 1, "count": count, "total_bytes": total_bytes},
        separators=(",", ":"), allow_nan=False,
    ))
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

Consumer chỉ phát báo cáo khi **tất cả record đã đọc đều hợp lệ**, tránh báo cáo thành công một phần mà không công bố. `type(size) is int` cố ý **từ chối Boolean** vì trong Python `bool` là subclass của `int`; chỉ `isinstance(size, int)` sẽ chấp nhận `true` không đúng schema.

**Giới hạn của mẫu học tập:** `len(raw_line)` đo độ dài **sau khi giải mã**, không giới hạn số byte đã cấp phát trước đó. Với input không tin cậy có thể rất lớn, cần reader nhị phân giới hạn frame, giới hạn tổng số record và xử lý lỗi cấp phát/IO. Đoạn trên cũng chỉ validate các trường cần cho phép tính, chưa kiểm tra timestamp hoặc mọi property khác.

## 33. Chạy producer–consumer mà không làm bẩn stdout

Khi đã tự tạo hai tệp Python trong thư mục thử:

```bash
set -o pipefail

python3 emit_records.py | python3 consume_records.py
rc=$?
printf 'Pipeline status=%s\n' "$rc" >&2
```

Kết quả dữ liệu từ consumer:

```json
{"schema_version":1,"count":2,"total_bytes":46}
```

Producer gửi hai JSON objects qua stdout; consumer đọc/validate và xuất tổng. Dòng `INFO` trên stderr có thể xuất hiện ở terminal nhưng **không được parse như bản ghi**.

Đừng gộp chẩn đoán vào input JSON:

```bash
# SAI contract: stderr producer cũng vào consumer.
# python3 emit_records.py 2>&1 | python3 consume_records.py
```

Nếu producer và consumer chạy thành công, `pipefail` giúp bắt lỗi stage upstream trong Bash thay vì chỉ nhận mã lỗi của command cuối. Với POSIX `sh` không hỗ trợ `pipefail`, cần cơ chế khác hoặc chạy đúng Bash theo hợp đồng.

## 34. PowerShell: ghi JSONL UTF-8 không BOM và LF tường minh

PowerShell có `ConvertTo-Json` để serialize từng object, sau đó có thể dùng .NET ghi bytes với encoding xác định:

```powershell
$records = @(
    [pscustomobject]@{
        schema_version = 1
        id = 'a'
        name = 'Cà phê'
        size_bytes = 12
    },
    [pscustomobject]@{
        schema_version = 1
        id = 'b'
        name = 'Đường, sữa'
        size_bytes = 34
    }
)

$lines = foreach ($record in $records) {
    ConvertTo-Json -InputObject $record -Compress -Depth 5
}

$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
$payload = ($lines -join "`n") + "`n"
$target = Join-Path (Get-Location) 'records.jsonl'
[System.IO.File]::WriteAllText($target, $payload, $utf8NoBom)
```

`ConvertTo-Json -InputObject` ở đây serialize **từng record riêng**, thay vì biến toàn bộ collection thành JSON array. `-Compress` loại whitespace không cần thiết; **không quyết định encoding của file**.

`"`n"` trong mã PowerShell biểu diễn LF. Code **thực sự tạo/ghi đè `records.jsonl` trong CWD**; chỉ thử trong thư mục riêng được phép. Với dữ liệu lớn, không gom toàn bộ chuỗi trong RAM mà sử dụng writer/encoder và ghi từng record.

Các kiểu đặc biệt như `DateTime`, NaN, `PSCustomObject` lồng nhau và kiểu số ngoài phạm vi có quy tắc serialize cần xác minh trên phiên bản PowerShell đích. `-Depth` quá thấp có thể khiến cấu trúc nested không đúng mong muốn; cần validate output và chạy parser tiêu thụ thật.

## 35. PowerShell: đọc JSONL, không dùng `ConvertFrom-Json` với cả file ghép nhiều object

Nếu file là **JSON Lines**, mỗi dòng là một JSON object hoàn chỉnh; không parse **toàn bộ nhiều dòng ghép lại** như một JSON document duy nhất:

```powershell
$records = Get-Content -LiteralPath './records.jsonl' -Encoding UTF8 |
    ForEach-Object {
        if ([string]::IsNullOrWhiteSpace($_)) {
            throw 'JSONL không được có dòng rỗng'
        }
        $_ | ConvertFrom-Json -ErrorAction Stop
    }

$records | Select-Object id, size_bytes
```

Đoạn trên đọc theo dòng và parse riêng từng record. Nó **không kiểm tra** BOM, byte invalid, newline LF hay giới hạn kích thước trước khi `Get-Content` giải mã. Nếu cần contract byte-level nghiêm ngặt, dùng `StreamReader` với `UTF8Encoding` cấu hình strict, hoặc kiểm chứng bytes trước khi parse.

Giá trị `size_bytes` từ JSON có thể thuộc một trong các kiểu số .NET mà parser chọn; nếu downstream yêu cầu `Int64` hoặc giới hạn integer rõ, cần kiểm tra kiểu và khoảng.

`Get-Content -Encoding UTF8` có hành vi BOM/decoder khác tùy runtime; việc chỉ nhìn code không chứng minh file đầu vào tuân thủ policy **UTF-8 không BOM**. Dùng kiểm thử byte nếu BOM bị cấm.

## 36. CMD batch: ưu tiên điều phối công cụ, không tự parse Unicode phức tạp

Trong Windows CMD, `set`, `for /f`, `type` và redirection mang những quy tắc parsing/code page riêng. Một batch xử lý dòng CSV bằng `for /f "tokens=1,2 delims=,"` sẽ hỏng nếu trường chứa dấu phẩy được quote hoặc xuống dòng.

```bat
@echo off
setlocal

rem Chỉ minh họa ranh giới, không phải parser CSV đúng.
rem for /f "tokens=1,2 delims=," %%A in (records.csv) do ...

python emit_records.py
set "RC=%ERRORLEVEL%"

endlocal & exit /b %RC%
```

Mẫu này minh họa **CMD điều phối** một chương trình có serializer chuyên dụng, rồi **bảo toàn mã thoát**. Nó không tạo file mới trừ khi chính chương trình được gọi thực hiện; người học phải có đúng script và interpreter.

Nếu stdout cần được chuyển cho consumer, đảm bảo `echo` của batch, banner AutoRun và log của công cụ không lẫn với JSONL. Khi gọi qua `cmd /c`, không ghép những chuỗi đầu vào chưa tin cậy trực tiếp thành lệnh: ký tự `&`, `|`, `%`, `^` và dấu nháy có ngữ nghĩa riêng.

## 37. Biến môi trường giúp chọn định dạng nhưng không thay thế serializer

Một số runtime cung cấp biến để kiểm soát IO/locale, ví dụ Python:

```bash
PYTHONIOENCODING=utf-8 python3 emit_records.py
```

hoặc Bash đặt locale cho một command:

```bash
LC_ALL=C sort input.txt
```

Các biến trên chỉ có tác dụng trong **những phần của runtime/thư viện có hỗ trợ**; không thể đảm bảo một công cụ C++/Java/PowerShell/native bất kỳ thay encoding hay schema chỉ vì bạn đặt một biến môi trường tên gần giống.

Với Python hiện đại, `PYTHONUTF8=1` hoặc `-X utf8` có thể bật UTF-8 mode (tùy phiên bản), nhưng **không phải lý do bỏ việc quy định encoding rõ khi ghi file hoặc serialize**. Nếu muốn tương thích hệ thống khác, kiểm tra version, biến môi trường và command-line options của đúng interpreter.

Mặt khác, **đừng dùng environment User/Machine bền vững để ép định dạng của mọi tiến trình** nếu chỉ một job cần tính ổn định. Ưu tiên cờ CLI, code serializer, cấu hình job và environment **chỉ cho process cần dùng**.

## 38. Case study: số thập phân trong CSV đổi nghĩa giữa hai máy

**Bối cảnh:** máy A tạo file:

```csv
item,amount
coffee,"1,25"
milk,"2,50"
```

Trên một máy dùng dấu phẩy thập phân, `"1,25"` có thể được hiểu là một phẩy hai lăm nếu ứng dụng nhập hỗ trợ locale đó. Trên máy khác, parser đọc string và có thể diễn giải khác hoặc từ chối. **CSV không có kiểu số tự thân**: nó chỉ chứa text và dialect.

Hướng thiết kế:

1. Quy định rõ `amount` là **decimal string canonical** dùng dấu chấm, không có thousand separator, hoặc chuyển sang `amount_minor` là số nguyên theo scale đã định.
2. Dùng CSV writer với delimiter/quote cụ thể; **không tự nối** `item,amount` bằng chuỗi nếu dữ liệu có dấu phẩy/quote.
3. Consumer parse theo invariant schema, không dựa vào locale của máy nhận.
4. Test các giá trị `0`, số âm (nếu cho phép), số lớn, trailing zero, dấu cộng và field rỗng.

Ví dụ dạng JSON ổn định hơn về kiểu:

```json
{"item":"coffee","amount_minor":125,"currency":"TEST","scale":2}
```

`TEST` ở đây là mã đơn vị giả định để làm rõ **scale=2**; không đại diện quy ước của một đồng tiền thực. Bài toán thật phải có quy tắc về đơn vị, độ chính xác và làm tròn.

## 39. Case study: log bị trộn vào JSONL và CI báo parse error

**Bối cảnh:** producer viết:

```text
INFO Starting...
{"id":"a","size_bytes":12}
INFO Done.
```

đều lên stdout. Consumer mong **mỗi dòng stdout là JSON** nên thất bại tại dòng đầu.

Sửa thiết kế:

- Dùng serializer cho từng JSON record.
- Chuyển `INFO` và cảnh báo sang stderr.
- Ghi rõ khi input lỗi, producer có phát record nào không và mã thoát là bao nhiêu.
- Kiểm tra producer chỉ trả `0` nếu toàn bộ thao tác đã hoàn tất theo contract.
- Chạy consumer trực tiếp với input giả bao gồm quote, Unicode, newline escaped và record không hợp lệ.

Không xử lý tạm bằng cách `grep -v '^INFO'`: một message hợp lệ hoặc record JSON có thể trùng pattern, và một lỗi mới không bắt đầu bằng `INFO` sẽ lại làm hỏng dữ liệu.

## 40. Case study: script PowerShell tạo UTF-16LE nhưng consumer đòi UTF-8

**Bối cảnh:** trên Windows PowerShell 5.1, một script:

```powershell
'{"ok":true}' | Out-File -LiteralPath './result.json'
```

có thể tạo file với **UTF-16LE và BOM**. Một consumer chỉ chấp nhận JSON UTF-8 không BOM sẽ báo lỗi, dù terminal vẫn hiển thị nội dung trông đúng.

Quy trình sửa:

1. Xem phiên bản PowerShell thực tế.
2. Kiểm tra **byte đầu file**, không chỉ dùng editor xem text.
3. Serialize object bằng JSON serializer, không tạo JSON từ bảng format.
4. Ghi file bằng **UTF8Encoding(false)** hoặc API tương thích được kiểm chứng.
5. Dùng consumer thật parse/validate file và kiểm tra schema.

Không chỉ đổi đuôi file từ `.txt` sang `.json`: phần mở rộng không thay bytes hoặc nội dung. Không nên thêm BOM để “đánh dấu UTF-8” nếu contract của downstream cấm BOM.

## 41. Case study: timezone gây sai ngày ở báo cáo định kỳ

**Bối cảnh:** job gửi thời điểm:

```text
2026-12-04 00:30:00
```

Không có offset. Một consumer trên máy khác có thể đọc như giờ UTC, người dùng địa phương khác lại đọc như giờ local. Báo cáo đếm theo ngày dễ chệch khi thời điểm gần nửa đêm.

Sửa:

- Với **thời điểm xảy ra sự kiện**, phát timestamp có `Z` hoặc offset, ví dụ `2026-12-04T00:30:00Z`.
- Với **ngày kinh doanh**, truyền một trường ngày lịch `business_date` cùng **timezone nghiệp vụ/định nghĩa lịch**, không lấy ngày UTC làm ngày kinh doanh một cách vô điều kiện.
- Với interval, xác định ranh giới đầu/cuối là inclusive hay exclusive, xử lý DST và dữ liệu muộn.
- Dùng clock và timezone ID nhất quán để test; không giả định lịch của mọi khu vực luôn dùng offset cố định.

Ví dụ một sự kiện có `occurred_at` UTC và `business_date` theo lịch riêng là **hai giá trị có ý nghĩa khác nhau**, không nên cố gộp vào một field.

## 42. Case study: Unicode normalization làm lệch chữ ký hoặc khóa so sánh

**Bối cảnh:** hai file hiển thị tên `Café` giống nhau nhưng một file dùng `é` dạng NFC, file kia dùng `e` + combining mark NFD. Nếu hash dựa vào byte thực tế thì checksum khác.

Quy tắc:

1. Không sửa dữ liệu đã ký số hoặc hash sau khi tạo chữ ký; consumer phải xác minh **đúng bytes gốc** theo giao thức.
2. Nếu contract yêu cầu text normalized, thực hiện chuẩn hóa **trước serialize và trước ký** ở những field được phép.
3. Không normalize tùy ý path, token, identifier có ngữ nghĩa byte hoặc chữ ký số.
4. Test cả NFC/NFD, emoji ghép bằng zero-width joiner, ký tự có dấu và chữ ngoài ASCII.
5. Ghi rõ so sánh ID là ordinal/byte hay theo quy tắc ngôn ngữ.

Locale sorting, Unicode normalization và encoding là **ba bước khác nhau**: thay locale không đồng nghĩa tự chuẩn hóa chuỗi; chuyển sang UTF-8 không đồng nghĩa hai chuỗi nhìn giống nhau có cùng bytes.

## 43. Debug bytes, không chỉ nhìn văn bản sau khi decode

Khi nghi ngờ BOM/CRLF/encoding, có thể xem byte đầu của **tệp thử không nhạy cảm** bằng PowerShell:

```powershell
$path = Join-Path (Get-Location) 'records.jsonl'
$stream = [System.IO.File]::OpenRead($path)
try {
    $buffer = New-Object byte[] 16
    $read = $stream.Read($buffer, 0, $buffer.Length)
    $bytes = if ($read -gt 0) {
        $buffer[0..($read - 1)]
    } else {
        @()
    }
    [BitConverter]::ToString([byte[]]$bytes)
}
finally {
    $stream.Dispose()
}
```

Đoạn này chỉ **đọc tối đa 16 byte**, in hex; nếu file không tồn tại, nó sẽ báo lỗi — hãy tạo file thử trong phạm vi được phép. Dấu `EF-BB-BF` ở đầu gợi ý UTF-8 BOM; `FF-FE` gợi ý UTF-16LE BOM; `0D-0A` là CRLF.

Trên Unix, công cụ `od` có thể xem byte:

```bash
od -An -tx1 -N 32 records.jsonl
```

**Không dump toàn bộ bytes của log/token/secret** để debug encoding, vì hex cũng có thể tiết lộ nguyên dữ liệu. Hãy thử với một record giả cố định, giới hạn số byte và kiểm soát nơi lưu thông tin chẩn đoán.

## 44. Một format ổn định chưa đủ để tạo output tái lập hoàn toàn

Giả sử hai máy đều serialize JSON bằng UTF-8 không BOM. Kết quả **vẫn có thể khác bytes** vì:

- Producer gắn timestamp dựa trên **thời gian chạy thật**, khác nhau giữa hai lần.
- Thứ tự duyệt file/danh sách bản ghi không được quy định.
- Thứ tự key JSON khác nhau nếu serializer/data structure không cam kết.
- Số thập phân được làm tròn theo quy tắc khác.
- Dữ liệu Unicode có NFC/NFD khác nhau.
- File sinh ra có LF/CRLF khác nhau.
- Một process nhận environment `TZ`/locale hoặc config khác.
- Tên phiên bản tool/module hoặc giá trị ngẫu nhiên khác.

Nếu mục tiêu là **reproducible build/deterministic output**, cần đóng băng hoặc truyền tường minh mọi input liên quan:

```text
schema_version = 1
encoding = utf-8
bom = none
newline = LF
sort_key = id (ordinal ascending)
timestamp = giá trị được truyền vào, không lấy clock ngẫu nhiên
decimal = số nguyên + scale hoặc decimal canonical
Unicode text = NFC cho những field được quy định
runtime version = được quản lý và kiểm thử
```

Đó là **contract minh họa**. Nếu hash/chữ ký dựa trên JSON bytes, cần một cơ chế **canonical JSON** đã được định nghĩa cụ thể (quy tắc key order, escape, number serialization…) thay vì chỉ tin `json.dumps(sort_keys=True)` hoặc `ConvertTo-Json` tự nhiên luôn cho bytes giống nhau ở mọi runtime.

## 45. Schema versioning và tương thích tiến hóa

Một luồng JSONL hợp lệ hôm nay có thể được bổ sung field ngày mai. Không thay đổi ngầm ý nghĩa field cũ:

```json
{"schema_version":1,"id":"a","size_bytes":1024}
```

Giả sử phiên bản 2 muốn thêm `created_at` và chuyển `size_bytes` thành chuỗi `"1 KB"`. Việc đổi **kiểu và đơn vị** trong field hiện có sẽ khiến consumer cũ tính toán sai.

Hướng phát triển:

- Giữ `size_bytes` là **integer bytes** nếu hợp đồng cũ đã cam kết như thế.
- Thêm `display_size` nếu muốn văn bản trình bày, không dùng nó cho phép tính.
- Thêm `created_at` ở format timestamp có offset rõ.
- Dùng `schema_version` để consumer nhận biết trường hợp không tương thích.
- Kiểm tra quy tắc **unknown fields**: consumer có bỏ qua field mới, cảnh báo hay từ chối?
- Xác định trường bắt buộc, optional, nullable, default và quy tắc migration.

**Đừng dùng text hiển thị đã dịch làm tên field**: chọn tên kỹ thuật ổn định như `size_bytes`, còn bản dịch “Dung lượng” là việc của UI.

## 46. Ma trận kiểm thử dữ liệu ổn định trong CI

| Thử nghiệm | Input | Tiêu chí PASS |
| --- | --- | --- |
| UTF-8 tiếng Việt | `"Cà phê sữa"` | Decode strict, giữ đúng Unicode |
| Emoji | `"😀"` | Không bị cắt giữa code point |
| Dấu nháy trong JSON | `a"b` | Serializer escape và parser khôi phục |
| Backslash | `C:\\data\\file` dưới dạng JSON string | Giá trị sau parse không mất dấu phân cách |
| Newline trong field | `"dòng 1\\ndòng 2"` | Không tạo record JSONL thứ hai |
| UTF-8 BOM | Bytes `EF BB BF` trước JSONL | Từ chối nếu contract cấm BOM |
| CRLF | Record kết thúc `0D 0A` | Chuẩn hóa hợp đồng hoặc từ chối rõ |
| Decimal locale | `1234.50` | Parse như canonical decimal, không phụ thuộc vi-VN/en-US |
| Thousand separator | `1,234.50` dưới dạng string | Từ chối nếu schema cấm dấu nhóm |
| Time offset | `2026-12-04T09:30:00+07:00` | Cùng instant với `2026-12-04T02:30:00Z` |
| Date thiếu timezone | `2026-12-04 09:30` | Từ chối nếu trường đòi timestamp tuyệt đối |
| NFC/NFD | Hai biểu diễn `é` | Xử lý theo chính sách field |
| Tên file có newline | Path chứa LF trên Unix | NUL-based traversal không cắt record sai |
| stdout/stderr | Log INFO trên stderr | JSONL consumer chỉ nhận records |
| Producer lỗi giữa chừng | Record 1 hợp lệ, record 2 sai | Mã lỗi khác 0; output partial theo contract |
| Schema version mới | `schema_version=99` | Từ chối hoặc xử lý theo chính sách tương thích |
| Sort order | Dữ liệu input đến theo thứ tự khác | Output deterministic nếu contract yêu cầu |
| PowerShell 5.1 vs 7+ | Ghi cùng JSONL | Kiểm byte UTF-8, BOM, newline thực |
| CI vs terminal | Khác `LANG`/`TZ` | Dữ liệu canonical không đổi khi input logic tương đương |

Kết hợp **kiểm kiểu sau parse**, **kiểm bytes thô** và **kiểm mã thoát**. Chỉ so sánh ảnh chụp terminal chưa thể chứng minh những điều như UTF-8 không BOM hoặc delimiter LF đúng.

## 47. Quy trình triển khai một công cụ xuất dữ liệu ổn định

1. **Liệt kê consumer:** hệ nào đọc stdout, file hoặc API; có giới hạn encoding/format nào?
2. **Chốt schema:** key, type, null, units, version, timestamp, integer limits.
3. **Chọn serialization:** JSON document hay JSONL; CSV dialect nếu buộc dùng bảng phẳng.
4. **Chốt byte-level:** UTF-8 không BOM, newline, delimiter, escape và chính sách invalid bytes.
5. **Tách locale:** chỉ dùng locale của người xem cho UI, không cho dữ liệu canonical.
6. **Định nghĩa sorting:** nếu cần output reproducible, chọn comparer và khóa phụ cụ thể.
7. **Định nghĩa streams:** stdout machine-readable, stderr chẩn đoán, exit status theo contract.
8. **Chọn runtime:** Bash, PowerShell 5.1/7+, Python và native tool cần được kiểm tra ở nền tảng đích.
9. **Thử trên môi trường khác nhau:** Windows/Unix, SSH, container, CI, CWD khác, locale khác, stdin redirect.
10. **Thử dữ liệu cực trị:** Unicode, quote, newline, tab, dấu phẩy, null, số lớn, timezone, record lỗi.
11. **Kiểm bảo mật:** không ghi secret vào log, không parse text/argv chưa tin cậy như lệnh shell.
12. **Đóng gói contract:** tài liệu hóa định dạng, ví dụ fixture, negative tests và thay đổi schema theo phiên bản.

Nguyên tắc cuối: **đầu ra đáng tin cậy cần được kiểm thử theo giá trị sau parse lẫn bytes khi cần**, không chỉ theo biểu diễn nhìn thấy trong terminal.

## 48. Bài tập thực hành

Các bài tập ưu tiên **dữ liệu giả**, công cụ chỉ đọc hoặc một thư mục thử bạn sở hữu. Không sửa locale toàn hệ thống, không xuất environment có secrets và không ghi đè file production.

**Bài 1 — Data contract.** Thiết kế một lệnh `report --format=jsonl` cho bản ghi tên file và kích thước. Xác định ít nhất 10 trường của contract: schema, encoding, newline, error policy, timestamp và exit status.

**Bài 2 — Dữ liệu với hiển thị.** Nêu sự khác nhau giữa `1.000,5` ở giao diện người dùng và `1000.5` là JSON number. Vì sao đổi culture người dùng không nên tự làm đổi số trao đổi?

**Bài 3 — Locale environment.** Trong một môi trường Unix thử nghiệm, quan sát `LANG`, `LC_ALL`, `LC_NUMERIC`, `LC_COLLATE` và `TZ`. Nêu nhóm hành vi mà mỗi biến có thể tác động.

**Bài 4 — Scoped locale.** So sánh `LC_ALL=C sort input.txt` với `export LC_ALL=C; sort input.txt`. Cách nào ít làm thay đổi phiên gọi hơn?

**Bài 5 — UTF-8 locale.** Dùng `locale -a` tìm locale UTF-8 thực sự có trên máy. Nếu không có `C.UTF-8`, vì sao không nên mặc định đặt biến rồi tin mọi công cụ sẽ xử lý Unicode đúng?

**Bài 6 — UTF-8 bytes.** Viết chuỗi gồm `A`, `é`, `€` và emoji `😀`. Dùng một serializer/encoder UTF-8 rồi đếm byte và code point. Tại sao hai số không nhất thiết bằng nhau?

**Bài 7 — Font hay encoding?** Một terminal không hiển thị được emoji nhưng file đọc lại đúng UTF-8. Đó có nhất thiết là lỗi encoding không? Đưa ra quy trình phân biệt.

**Bài 8 — BOM.** Phân biệt `EF BB BF`, `FF FE` và file UTF-8 không BOM. Dùng byte viewer trên file thử; giải thích tại sao file vẫn có thể trông đúng trong editor nhưng parser không chấp nhận.

**Bài 9 — PowerShell 5.1/7+.** Tạo file thử bằng `Out-File` và ghi cùng nội dung bằng `UTF8Encoding(false)`. Kiểm byte thực tế, không chỉ nhìn `Get-Content`. Ghi lại phiên bản PowerShell.

**Bài 10 — `chcp`.** Giải thích vì sao `chcp 65001` không bảo đảm mọi chương trình native, file text và JSON serializer tự dùng UTF-8.

**Bài 11 — Newlines.** So sánh bytes `0A` và `0D 0A`. Với JSONL, làm sao chứng minh mỗi record kết thúc LF theo contract?

**Bài 12 — JSON types.** Viết object có Boolean, số, chuỗi, null và array. Giải thích `true`, `"true"`, `0`, `""` và null là những giá trị khác nhau.

**Bài 13 — Escaping JSON.** Dùng JSON serializer với tên `A "quoted" path \\demo` và nội dung có newline. Tại sao `printf '{"name":"%s"}'` không phải serializer an toàn?

**Bài 14 — JSONL.** Tạo ba JSON objects trên ba dòng LF và đọc từng dòng bằng JSON parser. Điều gì xảy ra nếu đưa toàn bộ ba dòng vào parser kỳ vọng **một JSON document**?

**Bài 15 — CSV quoting.** Parse `"Hà Nội, Việt Nam"` và `"Tên có ""nháy"""` bằng parser CSV đúng. Chỉ ra lỗi của `split(',')`.

**Bài 16 — CSV nhiều dòng.** Tạo record CSV có trường chứa newline thật. Tại sao một lần `readline` không nhất thiết tương ứng một CSV record?

**Bài 17 — TSV.** Một field chứa tab. Hãy chọn chính sách reject, escape hoặc chuyển format; nêu lý do dựa vào hợp đồng dữ liệu.

**Bài 18 — Tên file có newline.** Trong một thư mục thử trên Unix, tạo tên file chứa khoảng trắng và newline, rồi duyệt bằng `find -print0` cùng Bash `read -d ''`. Tại sao không parse output `ls -l`?

**Bài 19 — Chọn format.** Chọn JSON, JSONL, CSV, TSV hoặc NUL cho ba bài toán: giao tiếp API với object lồng nhau; stream triệu bản ghi; truyền danh sách path có newline trên Unix.

**Bài 20 — Integer limits.** Một JSON `size_bytes` vượt vùng safe integer của JavaScript Number. Đề xuất schema và kiểm thử để không mất chính xác ở consumer.

**Bài 21 — Decimal.** Chuyển một số tiền giả định từ `"1250.50"` sang `amount_minor` với scale đã định, xử lý làm tròn rõ ràng. Không dùng binary float như nguồn tính tiền khi cần giá trị thập phân chính xác.

**Bài 22 — Timestamp.** Chứng minh `2026-12-04T09:30:00+07:00` và `2026-12-04T02:30:00Z` cùng thời điểm. Vì sao `2026-12-04 09:30` không đủ thông tin?

**Bài 23 — Bash date.** Dùng `date -u '+%Y-%m-%dT%H:%M:%SZ'` để in UTC. Nêu điều kiện để có thể sử dụng cùng format ở môi trường Unix đích.

**Bài 24 — PowerShell datetime.** Dùng `DateTimeOffset.UtcNow.ToString('o', InvariantCulture)` rồi parse lại. Kết quả có offset như thế nào và vì sao không nên ép mọi timestamp có `Z` bằng cách nối chuỗi?

**Bài 25 — Sorting.** Tạo danh sách `a`, `A`, `á`, `b`. So sánh `LC_ALL=C sort` với collation hiện hành (nếu có). Xác định sort key, comparer và khóa phụ cho báo cáo deterministic.

**Bài 26 — Unicode normalization.** Tạo `é` dạng NFC và `e` + combining acute NFD. So sánh length, UTF-8 bytes và kết quả sau normalize FormC; phân biệt trường text được phép normalize với token đã ký số.

**Bài 27 — stdout/stderr.** Viết producer phát JSONL lên stdout và log `INFO` lên stderr. Sau đó thử gộp `2>&1` trong môi trường thử để quan sát lỗi parse; khôi phục thiết kế tách stream.

**Bài 28 — Producer Python.** Dùng ví dụ `emit_records.py`, kiểm tra UTF-8, LF, timestamp và tên tiếng Việt. Thêm một tên chứa dấu nháy và newline rồi xác nhận mỗi record vẫn chỉ chiếm một dòng vật lý JSONL.

**Bài 29 — Consumer Python.** Chạy ví dụ `consume_records.py` với record hợp lệ, thiếu `size_bytes`, `size_bytes=true`, số âm và JSON sai cú pháp. Ghi nhận exit code và thông báo stderr.

**Bài 30 — PowerShell JSONL.** Dùng `ConvertTo-Json -Compress` và `WriteAllText` UTF8Encoding(false) để tạo file trong thư mục thử. Xác minh file không có BOM và các record phân cách LF.

**Bài 31 — CMD và process.** Giải thích vì sao batch nên gọi một tool có serializer JSON thay vì tự dùng `for /f` để parse CSV có quote/newline. Nêu cách bảo toàn `%ERRORLEVEL%` qua `endlocal`.

**Bài 32 — Schema evolution.** Thêm `created_at` vào record v1 mà không thay ý nghĩa `size_bytes`. Đề xuất chính sách cho consumer gặp unknown fields và version chưa được hỗ trợ.

**Bài 33 — Debug byte an toàn.** Dùng `od` hoặc PowerShell đọc 16/32 byte đầu file thử. Nhận diện BOM và LF/CRLF; vì sao không dump dữ liệu nhạy cảm thành hex trong log?

**Bài 34 — Reproducible output.** Liệt kê những nguồn nondeterminism còn tồn tại dù đã dùng UTF-8 không BOM: timestamp, thứ tự record/key, float formatting, Unicode normalization và runtime version.

**Bài 35 — Thiết kế tổng hợp.** Xây một CLI demo xuất JSONL UTF-8 không BOM, mỗi record có `schema_version`, `id`, `size_bytes` và `occurred_at` UTC; cảnh báo ghi stderr; exit code khác 0 khi input sai. Viết ma trận kiểm thử cho hai locale, Windows/Unix, Unicode, CSV text, newline, BOM, số lớn, invalid JSON, stdout/stderr và kết quả khi upstream lỗi.

## 49. Ghi nhớ

- **Data contract phải định nghĩa schema, format, encoding, newline, delimiter/escaping, timezone, number type, exit status và error policy**, không chỉ ghi “xuất file văn bản”.
- **Dữ liệu canonical khác giao diện bản địa hóa.** Ngày, tháng, dấu phân cách số, nhãn được dịch và thứ tự sort cho người dùng không nên tự trở thành chuẩn trao đổi.
- **`LANG`/`LC_*` và `TZ` có thể ảnh hưởng công cụ Unix**, nhưng locale không thay thế serializer; `LC_ALL=C` hữu ích với byte/ASCII, không bảo đảm xử lý Unicode phù hợp mọi mục tiêu.
- **Ưu tiên UTF-8 không BOM cho giao tiếp hiện đại** khi hai phía chấp nhận; cần kiểm tra bytes thực, vì PowerShell 5.1 và 7+ có các mặc định file encoding khác.
- **CRLF khác LF**, và JSONL yêu cầu ranh giới dòng rõ. Với CSV, newline trong trường quoted không nhất thiết kết thúc record.
- **JSON giữ các kiểu cơ bản**, còn JSONL phù hợp streaming; CSV/TSV cần dialect/escaping và parse kiểu dữ liệu; NUL hữu ích khi chuyển danh sách path Unix.
- **Không parse text hiển thị** như output `ls -l`, `Format-Table`, câu báo thành công đã dịch hoặc dòng có kích thước `1.2K` làm nguồn machine-readable.
- **Số, ngày và timestamp phải có hình thức canonical:** dấu chấm thập phân/scale rõ, ISO 8601 có offset hoặc UTC, và kiểm soát giới hạn integer/precision.
- **UTF-8 bytes, Unicode code points và graphemes khác nhau**; NFC/NFD có thể nhìn giống nhau nhưng có bytes khác. Chỉ normalize những field mà contract cho phép.
- **stdout dành cho dữ liệu, stderr dành cho chẩn đoán, exit status dành cho trạng thái**. Gộp `2>&1` bừa bãi có thể làm hỏng JSONL.
- **Thiết lập locale, encoding và config ở đúng process**, không ép User/Machine environment toàn hệ thống khi chỉ một job cần định dạng ổn định.
- **Tính tái lập còn phụ thuộc thứ tự bản ghi, thời gian, phiên bản runtime và canonicalization**, không chỉ chọn UTF-8.
- **Kiểm thử cả bytes và giá trị sau parse** với dữ liệu có dấu, emoji, quote, tab/newline, BOM, CRLF, timezone, số lớn và record lỗi.

Thiết lập **định dạng dữ liệu ổn định cho tự động hóa** nghĩa là loại bỏ những giả định ngầm về môi trường của người viết script và chuyển chúng thành hợp đồng rõ ràng, có thể thử được. Khi producer và consumer thống nhất schema, encoding, thời gian, ranh giới record, lỗi và mã thoát, workflow Bash–PowerShell–CMD có thể giao tiếp tin cậy qua terminal, IDE, SSH, CI và container mà không phải đoán nội dung từ màn hình.
