# Null byte, control character và bidi mark

Null byte, control character và ký tự điều khiển hướng chữ (bidirectional control, thường gọi là bidi mark) có thể làm một giá trị được diễn giải khác với cách người dùng, validator hoặc một tầng khác nhìn thấy nó. Chúng xuất hiện trong chuỗi Unicode, request đã giải mã, tên tệp, header, log, terminal và mã nguồn. Một byte hoặc code point vô hình có thể gây cắt chuỗi, làm giả bản ghi, thay đổi thứ tự hiển thị hoặc khiến hai hệ thống không thống nhất về giá trị đang được xử lý.

Ứng dụng cần kiểm soát các ký tự này theo ngữ cảnh. Không nên xóa tất cả ký tự điều khiển khỏi mọi văn bản: xuống dòng, tab, dấu kết hợp và một số ký tự định dạng có thể cần thiết cho nội dung hợp lệ. Hãy xác định loại trường, parser và điểm sử dụng; từ chối, giữ lại hay biểu diễn ký tự theo chính sách cụ thể của trường đó.

## Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt null byte, nhóm control character và Unicode bidirectional control.
- Nhận diện rủi ro khi dữ liệu được decode, chuyển qua API native, filesystem, header, log hoặc terminal.
- Thiết kế quy tắc xử lý theo loại trường thay vì xóa ký tự một cách tổng quát.
- Phát hiện trường hợp NUL gây cắt chuỗi hoặc làm các tầng kiểm tra một giá trị nhưng sử dụng giá trị khác.
- Ngăn CR/LF log injection, header injection và việc điều khiển terminal ngoài ý muốn.
- Hiển thị và review bidi control an toàn để giảm nguy cơ giả mạo tên tệp, nội dung log và mã nguồn.
- Viết kiểm thử cho dữ liệu có ký tự vô hình, encoding lỗi và các trường hợp tương tác giữa nhiều tầng.

## 1. Nhận diện ba nhóm ký tự

### Null byte

Null byte là byte có giá trị 0x00. Trong Unicode, nó tương ứng với code point U+0000, thường được gọi là NUL. Khi chuỗi được mã hóa UTF-8, U+0000 được biểu diễn bằng một byte 0x00.

Một số API và thư viện hiện đại quản lý chuỗi bằng độ dài tường minh nên có thể chứa NUL bên trong. Tuy nhiên, nhiều API native kiểu C dùng chuỗi kết thúc bằng NUL để xác định điểm cuối. Nếu một chuỗi có NUL ở giữa được chuyển sang API như vậy, phần sau NUL có thể bị bỏ qua.

Ví dụ minh họa:

~~~text
Giá trị ứng dụng: report.pdf<NUL>.exe
C API có thể nhìn thấy: report.pdf
~~~

Nếu validator kiểm tra toàn bộ chuỗi và thấy phần mở rộng cuối là .exe, nhưng tầng lưu trữ hoặc thư viện khác chỉ nhìn phần trước NUL là report.pdf, hai tầng có thể đưa ra quyết định khác nhau. Ngược lại, một bộ lọc chỉ kiểm tra phần trước NUL có thể bỏ sót phần đuôi mà tầng khác sử dụng.

Không phải mọi môi trường đều xử lý chuỗi giống C. Rủi ro xuất hiện ở ranh giới giữa các kiểu chuỗi, thư viện, runtime hoặc hệ điều hành; vì vậy cần kiểm tra cách dữ liệu được truyền tới API thực tế.

### Control character

Control character là các ký tự có chức năng điều khiển thay vì hiển thị như chữ thông thường. Nhóm C0 gồm U+0000 đến U+001F; nhóm C1 gồm U+007F đến U+009F. Một số ký tự thường gặp:

| Ký tự | Code point | Tác động thường gặp |
|---|---|---|
| NUL | U+0000 | Kết thúc chuỗi trong API C; bị cấm trong tên file hoặc một số API |
| TAB | U+0009 | Tạo khoảng tab; có thể làm lệch cột trong log hoặc dữ liệu dạng bảng |
| LF | U+000A | Xuống dòng; có thể tạo thêm bản ghi log |
| CR | U+000D | Về đầu dòng; có thể ghi đè hoặc giả mạo phần hiển thị |
| ESC | U+001B | Bắt đầu chuỗi điều khiển terminal |
| DEL | U+007F | Ký tự điều khiển xóa |
| NEL | U+0085 | Next Line trong một số quy ước văn bản |

CR và LF có ý nghĩa đặc biệt với HTTP header và log dạng dòng. ESC có thể mở đầu chuỗi ANSI điều khiển terminal, ví dụ đổi màu, di chuyển con trỏ hoặc thực hiện hành vi mà terminal hỗ trợ. TAB có thể làm sai lệch cột hiển thị. Việc một ký tự không nhìn thấy không có nghĩa nó vô hại.

### Bidirectional control và bidi mark

Unicode Bidirectional Algorithm cho phép trộn chữ viết từ trái sang phải (LTR) và phải sang trái (RTL), chẳng hạn tiếng Việt hoặc tiếng Anh cùng với tiếng Ả Rập và tiếng Hebrew. Một số code point định hướng hoặc cô lập đoạn chữ để trình bày đúng. Các ký tự định dạng hướng chữ thường không có glyph nhìn thấy.

Những code point cần nhận diện gồm:

| Code point | Tên | Vai trò |
|---|---|---|
| U+061C | ARABIC LETTER MARK (ALM) | Đánh dấu hướng chữ Ả Rập |
| U+200E | LEFT-TO-RIGHT MARK (LRM) | Đánh dấu hướng trái sang phải |
| U+200F | RIGHT-TO-LEFT MARK (RLM) | Đánh dấu hướng phải sang trái |
| U+202A | LEFT-TO-RIGHT EMBEDDING (LRE) | Bắt đầu vùng nhúng LTR |
| U+202B | RIGHT-TO-LEFT EMBEDDING (RLE) | Bắt đầu vùng nhúng RTL |
| U+202C | POP DIRECTIONAL FORMATTING (PDF) | Kết thúc một vùng embedding/override |
| U+202D | LEFT-TO-RIGHT OVERRIDE (LRO) | Ép hướng hiển thị LTR |
| U+202E | RIGHT-TO-LEFT OVERRIDE (RLO) | Ép hướng hiển thị RTL |
| U+2066 | LEFT-TO-RIGHT ISOLATE (LRI) | Cô lập đoạn LTR |
| U+2067 | RIGHT-TO-LEFT ISOLATE (RLI) | Cô lập đoạn RTL |
| U+2068 | FIRST STRONG ISOLATE (FSI) | Chọn hướng theo ký tự mạnh đầu tiên |
| U+2069 | POP DIRECTIONAL ISOLATE (PDI) | Kết thúc vùng isolate |

Các ký tự embedding và override như RLO có thể làm thứ tự hiển thị khác thứ tự code point. Kẻ tấn công có thể lợi dụng để làm tên file, phần mở rộng hoặc đoạn mã trông khác với chuỗi thực tế. Đây là một dạng giả mạo bằng cách điều khiển hướng hiển thị, đôi khi được gọi là Trojan Source khi áp dụng trong mã nguồn.

Không phải mọi ký tự thuộc nhóm Unicode format đều là bidi control. Zero Width Joiner (ZWJ), Zero Width Non-Joiner (ZWNJ) và một số ký tự định dạng khác có vai trò hợp lệ trong chữ viết, emoji hoặc cách ghép chữ. Không được đánh đồng mọi ký tự vô hình với ký tự độc hại.

## 2. Vì sao ký tự vô hình làm lệch kiểm soát

Một pipeline thường gồm nhiều thành phần: proxy, router, framework, parser, validator, business logic, database, thư viện native và hệ điều hành. Mỗi thành phần có thể dùng cách biểu diễn và quy tắc xử lý riêng.

Một số tình huống điển hình:

- Validator kiểm tra chuỗi có NUL nhưng API native cắt chuỗi tại NUL.
- Gateway từ chối CR/LF trong header nhưng một tầng ứng dụng khác tự ghép header từ dữ liệu chưa kiểm tra.
- Log ghi chuỗi chứa CR/LF thành nhiều dòng, khiến một sự kiện giả trông như bản ghi thật.
- Terminal diễn giải ESC sequence trong tên người dùng hoặc thông báo lỗi.
- Reviewer nhìn tên tệp có bidi override và hiểu sai phần mở rộng.
- Bộ lọc loại ký tự ASCII điều khiển nhưng bỏ qua code point Unicode tương đương về chức năng.
- Một tầng thay thế encoding lỗi bằng U+FFFD, tầng khác từ chối; hai tầng so sánh các giá trị khác nhau.

Vì vậy, hãy kiểm soát dữ liệu sau khi parse và decode theo định dạng, đồng thời xác định cách từng sink tiêu thụ giá trị. Không để một tầng âm thầm thay đổi chuỗi sau bước validation.

## 3. NUL và lỗi cắt chuỗi

### NUL có thể đi vào từ đâu?

NUL có thể xuất hiện qua nhiều con đường:

- JSON string dùng escape Unicode như \u0000. JSON văn bản chứa byte điều khiển thô trong string không hợp lệ, nhưng escape hợp lệ có thể tạo ra U+0000 sau parse.
- Form URL-encoded chứa %00; form parser có thể decode thành byte NUL hoặc U+0000 tùy cách xử lý charset.
- Multipart field hoặc file metadata có thể chứa byte NUL trong dữ liệu.
- Message từ queue, file import hoặc tích hợp legacy có thể mang NUL.
- Dữ liệu được chuyển từ binary sang string mà không có quy tắc rõ ràng.

Không chỉ tìm chuỗi ký tự gồm dấu gạch chéo và số 0. Cần kiểm tra giá trị sau khi parser đã decode, vì representation trên wire và giá trị trong bộ nhớ khác nhau.

### Rủi ro ở ranh giới API

Giả sử ứng dụng nhận tên file, kiểm tra toàn bộ tên và sau đó gọi thư viện native để mở file. Nếu thư viện native dùng chuỗi C, NUL có thể khiến tên bị cắt. Tương tự, một API kiểm tra tên người dùng và một API lưu tên có thể không xử lý độ dài chuỗi giống nhau.

Nguyên tắc xử lý:

1. Xác định trường nào có thể chứa NUL theo hợp đồng.
2. Với identifier, tên file, path, header và trường dùng làm tham số hệ thống, thường nên từ chối NUL ngay sau parse/decode.
3. Với nội dung nhị phân, giữ dữ liệu dưới dạng byte buffer có độ dài tường minh; không chuyển thành chuỗi C hoặc chuỗi văn bản nếu không cần.
4. Khi gọi API native, dùng API length-aware hoặc wrapper đã kiểm tra; không dựa vào chuỗi có thể bị cắt.
5. Kiểm tra giá trị thực sự được dùng để mở file, truy vấn hoặc định tuyến chính là giá trị đã được validate.

Không xóa NUL rồi tiếp tục như thể request ban đầu không có gì bất thường. Xóa có thể làm hai ID khác nhau trở thành một ID giống nhau hoặc khiến giá trị được kiểm tra khác giá trị người gửi cung cấp. Với trường nhạy cảm, từ chối và ghi nhận sự kiện phù hợp thường an toàn hơn.

### Ví dụ kiểm tra NUL

~~~text
decodedName = parseAndDecodeFilename(part)

if containsCodePoint(decodedName, U+0000):
    reject("invalid_filename")

validatedName = validateFilenamePolicy(decodedName)
storageKey = generateServerSideStorageKey()
storeFile(storageKey, stream)
~~~

Ví dụ này minh họa việc từ chối NUL trong tên file và không dùng tên client làm đường dẫn lưu trữ. Tệp được lưu bằng storage key do server tạo. Nếu ứng dụng có trường văn bản cần giữ NUL như dữ liệu, phải xác định định dạng và API hỗ trợ nó từ đầu đến cuối.

## 4. Control character trong header, log và terminal

### HTTP header và response metadata

HTTP field value có giới hạn về ký tự hợp lệ. CR và LF trong dữ liệu do client kiểm soát có thể tạo response splitting hoặc header injection nếu ứng dụng ghép chuỗi trực tiếp vào header. NUL và các control character khác cũng có thể bị server, proxy hoặc thư viện xử lý khác nhau.

Không tạo header bằng nối chuỗi:

~~~text
responseHeader = "Content-Disposition: attachment; filename=" + userFilename
~~~

Hãy dùng API/framework chuyên dụng để tạo Content-Disposition và encode tên file theo chuẩn. Nếu header value có nguồn từ người dùng, áp dụng allowlist cho trường đó và từ chối CR, LF, NUL cùng các ký tự bị cấm. Không giả định HTML escaping bảo vệ HTTP header.

Các header định tuyến, cookie, location, filename và metadata bảo mật phải được tạo từ giá trị đã kiểm tra. URL redirect vẫn cần kiểm tra scheme/host theo policy; header encoding không ngăn open redirect.

### Log injection

Log dạng văn bản thường dùng newline để phân tách bản ghi. Nếu người dùng có thể gửi CR hoặc LF, họ có thể làm một sự kiện thành nhiều dòng hoặc thêm nội dung trông giống log của hệ thống.

Ví dụ:

~~~text
username = "alice"
log("login failed for " + username)
~~~

Nếu username chứa newline cùng một chuỗi giả mạo, log dạng dòng có thể bị làm sai cấu trúc. Cách xử lý tốt hơn:

- Dùng structured logging, truyền username như một field dữ liệu thay vì ghép vào message.
- Encoder của log sink phải serialize chuỗi theo định dạng JSON hoặc định dạng có cấu trúc đang dùng.
- Nếu buộc phải ghi text log, escape hoặc biểu diễn ký tự điều khiển dưới dạng nhìn thấy được, ví dụ U+000A hoặc \n.
- Không ghi token, mật khẩu, cookie, authorization header hoặc toàn bộ payload.
- Giữ request ID và metadata đáng tin cậy tách biệt với nội dung do client cung cấp.

Structured logging giảm nguy cơ giả mạo dòng, nhưng vẫn cần serializer đúng chuẩn và viewer log an toàn. Một công cụ xem log có thể render ký tự điều khiển hoặc bidi theo cách gây hiểu nhầm; khi review dữ liệu thô, cần khả năng hiển thị code point.

### Terminal và console

ESC có thể bắt đầu chuỗi ANSI. Nếu tên người dùng, tên file hoặc nội dung lỗi được in trực tiếp ra terminal, chuỗi điều khiển có thể đổi màu, di chuyển con trỏ, xóa nội dung hoặc kích hoạt hành vi terminal tùy môi trường.

Không in trực tiếp dữ liệu không tin cậy vào terminal trong công cụ quản trị hoặc CI. Hãy dùng logger/terminal library có chế độ escape control sequence, hoặc chuyển các ký tự điều khiển thành dạng nhìn thấy được. Không chỉ lọc ESC; cân nhắc toàn bộ nhóm control character và ký tự định dạng nguy hiểm đối với viewer.

## 5. Bidi mark và giả mạo hướng hiển thị

### Thứ tự lưu và thứ tự hiển thị

Unicode lưu chuỗi theo thứ tự code point. Thuật toán bidi quyết định cách hiển thị các đoạn RTL và LTR. Một chuỗi có thể được lưu đúng byte nhưng hiển thị theo thứ tự gây hiểu nhầm nếu chứa override hoặc embedding control.

Ví dụ minh họa một tên tệp có thể chứa RLO:

~~~text
report[U+202E]fdp.exe
~~~

Khi renderer xử lý RLO, phần ký tự sau nó có thể được hiển thị theo hướng đảo, khiến phần mở rộng nhìn khác với thứ tự thực. Ví dụ này dùng ký hiệu [U+202E] để biểu diễn code point; nó không chèn ký tự điều khiển thật vào tài liệu.

Kẻ tấn công có thể dùng kỹ thuật tương tự trong tên tệp tải lên, tên package, tên branch, nội dung commit, log hoặc mã nguồn. Người review có thể nhìn thấy một chuỗi trông hợp lệ trong khi phần mở rộng thực tế hoặc thứ tự toán tử khác đi.

### Không phải mọi văn bản RTL đều độc hại

Một ứng dụng đa ngôn ngữ có thể cần hiển thị văn bản tiếng Ả Rập hoặc Hebrew cùng với số, URL hay tên Latin. LRM, RLM và isolate có thể cần để giữ thứ tự hiển thị hợp lý. Xóa toàn bộ bidi control khỏi mọi văn bản có thể làm hỏng nội dung hợp lệ hoặc hiển thị sai.

Hãy phân loại theo trường:

| Loại trường | Chính sách thường phù hợp |
|---|---|
| ID, username dùng làm khóa, mã đơn hàng, tên package | Thường từ chối bidi override/embedding; chỉ cho phép ký tự cần thiết theo hợp đồng |
| Tên file hoặc extension | Hạn chế mạnh bidi control; hiển thị tên an toàn và extension đã xác minh riêng |
| Source code, tên biến, cấu hình policy | Cấm hoặc yêu cầu review đặc biệt với bidi control; hiển thị code point trong công cụ review |
| Văn bản tự do đa ngôn ngữ | Có thể cần một số mark/isolate; áp dụng quy tắc theo Unicode profile và cung cấp cách xem ký tự định dạng |
| Log và audit record | Không render điều khiển theo cách ẩn; escape và cung cấp biểu diễn code point khi điều tra |

Với các identifier và tên được dùng trong policy, thường nên từ chối bidi control để giữ biểu diễn dễ so sánh. Với nội dung tự do, có thể giữ một tập con cần thiết nhưng phải bảo đảm renderer hiển thị đúng, tách biệt đoạn văn bản và cung cấp cách phát hiện ký tự định dạng.

### Isolate so với embedding/override

Các isolate U+2066 đến U+2069 được thiết kế để cô lập một đoạn chữ khỏi ảnh hưởng hướng của văn bản xung quanh. Chúng thường phù hợp hơn embedding/override cũ khi cần trộn RTL/LTR. Tuy nhiên, ứng dụng không nên tự chèn isolate vào dữ liệu lưu trữ một cách tùy tiện; hãy để renderer hoặc thư viện bidi phù hợp xử lý theo ngữ cảnh.

RLO/LRO và embedding control có thể làm thay đổi thứ tự hiển thị rộng hơn. Với mã nguồn, identifier và tên file, cần kiểm tra và thường từ chối các control này. Một số công cụ review mã nguồn hỗ trợ cảnh báo ký tự bidi vô hình; hãy bật và sử dụng chúng trong quy trình review.

## 6. Decode và kiểm tra Unicode an toàn

### Chọn encoding rõ ràng

Với API văn bản, UTF-8 là lựa chọn phổ biến. Hãy khai báo charset rõ ràng khi giao thức yêu cầu và dùng decoder strict. Không đoán encoding theo nội dung rồi tự chuyển đổi âm thầm.

UTF-8 không hợp lệ có thể gồm:

- Byte sequence bị cắt giữa chừng.
- Continuation byte không đúng vị trí.
- Encoding overlong của code point.
- Encoding surrogate code point.
- Giá trị vượt quá U+10FFFF.

Decoder strict nên từ chối sequence không hợp lệ. Nếu hệ thống cần hiển thị nội dung lỗi từ nguồn bên ngoài, có thể dùng replacement character U+FFFD theo chính sách rõ ràng, nhưng không nên dùng chuỗi đã thay thế để làm ID, tên tài khoản, đường dẫn hoặc quyết định policy vì nhiều byte đầu vào có thể hội tụ thành cùng chuỗi thay thế.

Với UTF-16, cần xử lý surrogate pair đúng cách và từ chối unpaired surrogate khi hợp đồng yêu cầu Unicode scalar value hợp lệ. Không giả định số đơn vị code unit bằng số code point hoặc số ký tự người dùng nhìn thấy.

### Phân biệt byte, code point và grapheme cluster

Một chuỗi UTF-8 có thể dùng nhiều byte cho một code point. Một ký tự hiển thị có thể gồm nhiều code point, ví dụ chữ cái cộng dấu kết hợp hoặc emoji ghép bằng ZWJ. Do đó:

- Giới hạn byte để kiểm soát tài nguyên truyền tải.
- Giới hạn code point hoặc grapheme cluster theo mục đích UX và nghiệp vụ.
- Không cắt chuỗi tùy tiện giữa một UTF-8 sequence hoặc giữa surrogate pair.
- Không dùng số byte làm số ký tự hiển thị.
- Không dùng việc chuỗi có một grapheme duy nhất làm bằng chứng rằng nó an toàn.

### Unicode category và property

Có thể dùng Unicode property để nhận diện control character và format character, nhưng cần hiểu chính sách:

- General Category Cc bao gồm control character.
- General Category Cf gồm format character, trong đó có nhiều bidi control nhưng cũng có các ký tự hợp lệ như ZWJ và ZWNJ.
- Bidi_Class và các thuộc tính bidi khác giúp nhận diện vai trò hướng chữ.
- Default_Ignorable_Code_Point có thể bao gồm ký tự không hiển thị trong một số ngữ cảnh, nhưng không đồng nghĩa mọi ký tự đó đều phải bị loại.

Không nên dùng một regex kiểu “xóa tất cả ký tự không in được” cho mọi trường. Hãy dùng Unicode database hoặc thư viện được cập nhật, và áp dụng allowlist/blocklist theo trường.

## 7. Chính sách theo loại dữ liệu

Một chính sách xử lý tốt bắt đầu từ ngữ nghĩa trường và sink:

| Trường | NUL | Control character | Bidi control |
|---|---|---|---|
| UUID/integer ID | Từ chối | Từ chối | Từ chối |
| Username/account key | Từ chối | Từ chối | Thường từ chối; quy định Unicode profile rõ |
| Tên file lưu trữ | Từ chối; không dùng làm path | Từ chối ký tự cấm của filesystem/header | Thường từ chối hoặc hiển thị cảnh báo/biểu diễn code point |
| HTTP header value | Từ chối | Từ chối CR/LF và mọi ký tự bị giao thức cấm | Không đưa vào header nếu không có nhu cầu giao thức |
| Log field | Escape/biểu diễn an toàn hoặc từ chối theo schema | Escape control và cấu trúc theo serializer | Escape hoặc hiển thị code point trong viewer |
| Văn bản tự do | Chỉ cho phép nếu định dạng và mọi sink hỗ trợ rõ | Cho phép tập cần thiết như tab/newline theo policy | Có thể cho phép mark cần thiết; kiểm soát override và cách hiển thị |
| Source code/policy config | Từ chối | Từ chối ngoài cú pháp được phép | Cảnh báo mạnh hoặc từ chối bidi control vô hình |

Bảng là điểm khởi đầu, không phải luật chung cho mọi sản phẩm. Một trường văn bản tự do cần xuống dòng; một tên tài khoản thường không cần. Chính sách nên ghi rõ code point hoặc Unicode property được phép, và kiểm tra lại khi cập nhật phiên bản Unicode.

### Từ chối, giữ lại hay biểu diễn an toàn

Có ba chiến lược khác nhau:

1. **Reject:** Từ chối request khi trường nhạy cảm chứa ký tự bị cấm. Phù hợp với ID, username, filename hoặc header có hợp đồng chặt.
2. **Preserve:** Giữ nguyên ký tự khi nội dung cần bảo toàn và mọi parser/sink hỗ trợ nó. Phù hợp với văn bản đa ngôn ngữ có quy tắc rõ.
3. **Escape for display:** Giữ dữ liệu gốc nhưng hiển thị ký tự đặc biệt dưới dạng dễ nhận diện, ví dụ [U+000A LF] hoặc [U+202E RIGHT-TO-LEFT OVERRIDE]. Phù hợp với log, audit, màn hình review và công cụ quản trị.

Không dùng một chuỗi đã escape để thay thế dữ liệu gốc trong logic nghiệp vụ. Tách raw value, parsed value, validated value và safe display representation khi cần. Việc escape cho log hoặc UI là một biến đổi hiển thị; nó không nên làm thay đổi ID dùng để truy vấn.

## 8. Output encoding vẫn cần thiết

Từ chối NUL hoặc bidi control ở đầu vào không thay thế output encoding. Các ký tự hợp lệ khác vẫn có thể mang ý nghĩa cú pháp tại sink.

- **HTML:** Dùng template auto-escape hoặc textContent cho nội dung văn bản. Không đưa chuỗi chưa tin cậy vào innerHTML.
- **JavaScript:** Tránh ghép dữ liệu vào mã. Truyền qua API JSON và dùng DOM API; nếu phải nhúng, dùng serializer chuyên dụng cho ngữ cảnh HTML/script.
- **URL:** Parse URL, kiểm tra scheme/host/path theo policy và encode thành phần URL bằng API chuẩn. Không chỉ xóa control character rồi tin URL.
- **JSON:** Dùng serializer chuẩn. Serializer sẽ biểu diễn control character theo cú pháp JSON, nhưng giá trị sau khi parse vẫn cần policy phù hợp.
- **SQL:** Dùng parameterized query. Không ghép chuỗi đã lọc control character vào SQL.
- **Shell:** Tránh shell command string; truyền argument riêng và kiểm tra allowlist.
- **HTTP header:** Dùng API tạo header; từ chối CR/LF và ký tự bị giao thức cấm.
- **Log/terminal:** Structured logging và escaping control sequence; không in dữ liệu không tin cậy trực tiếp ra terminal.

Ví dụ, JSON serializer có thể chuyển U+000A thành escape JSON, nhưng khi một hệ thống khác parse JSON, nó lại trở thành newline. Vì vậy, serializer giữ JSON hợp lệ; nó không thay thế chính sách log hoặc header của hệ thống nhận dữ liệu.

## 9. Ví dụ triển khai theo từng sink

### Username

Giả sử username dùng làm khóa đăng nhập và được so sánh không phân biệt hoa thường theo một Unicode profile đã chọn:

~~~text
decoded = decodeUtf8Strict(request.username)

if containsNul(decoded) or containsForbiddenControls(decoded):
    reject("invalid_username")

if containsBidiOverrideOrEmbedding(decoded):
    reject("unsupported_direction_control")

canonicalKey = canonicalizeUsernameAccordingToPolicy(decoded)
validateUsernameLengthAndSyntax(canonicalKey)
lookupAccountByCanonicalKey(canonicalKey)
~~~

Trong hệ thống đa ngôn ngữ, cần xác định rõ mark/isolate nào được chấp nhận và cách xử lý confusable. Không dùng lowercase theo locale máy làm quy tắc định danh. Lưu display form riêng nếu cần giữ cách viết người dùng cung cấp.

### Tên file upload

~~~text
originalName = parseMultipartFilename(part)

if containsNul(originalName) or containsForbiddenControls(originalName):
    reject("invalid_filename")

if containsBidiOverrideOrEmbedding(originalName):
    rejectOrRequireReview("ambiguous_filename")

verifiedType = inspectFileContent(part.stream)
storageKey = generateRandomStorageKey()
storeOutsideWebRoot(storageKey, part.stream)

saveMetadata(
    storageKey = storageKey,
    originalName = originalName,
    verifiedType = verifiedType
)
~~~

Khi hiển thị originalName, dùng text encoding và cân nhắc hiển thị code point của bidi control nếu có chính sách giữ lại. Không dùng originalName làm path hoặc Content-Disposition trực tiếp; dùng API header an toàn.

### Log sự kiện đăng nhập

~~~text
logger.warn(
    event = "login_failed",
    requestId = requestId,
    username = safeLogField(username),
    reason = "invalid_credentials"
)
~~~

safeLogField cần được thực hiện bởi serializer hoặc helper được thiết kế cho format log cụ thể. Nó có thể escape CR/LF, NUL, ESC và bidi control để viewer không hiểu sai bản ghi. Không tự viết một hàm replace vài ký tự rồi dùng cho mọi định dạng log.

## 10. Kiểm thử và quan sát

Kiểm thử cần bao phủ cả giá trị trên wire và giá trị sau parse/decode. Một test chỉ gửi ký tự hiển thị sẽ không phát hiện được NUL hoặc bidi control.

### Bộ ca kiểm thử tối thiểu

| Nhóm | Đầu vào thử | Kỳ vọng |
|---|---|---|
| NUL trực tiếp | U+0000 trong chuỗi sau parse | Từ chối ở field không cho phép; không bị cắt ở API downstream |
| NUL encoded | %00 trong form hoặc \u0000 trong JSON | Sau decode vẫn được nhận diện theo policy |
| Cắt chuỗi | Prefix hợp lệ + NUL + suffix | Các tầng không được sử dụng hai giá trị khác nhau |
| CR/LF | CR, LF và CRLF trong username hoặc log field | Không thể tạo header hoặc log record giả |
| TAB | TAB trong field định danh | Từ chối nếu schema không cho phép; không làm lệch log |
| ESC | ANSI escape sequence trong tên hoặc thông báo | Viewer/terminal hiển thị dạng an toàn, không thực thi control sequence |
| Bidi override | U+202E hoặc U+202D trong filename | Từ chối, cảnh báo hoặc hiển thị code point theo policy |
| Bidi isolate | U+2066 đến U+2069 trong văn bản RTL | Xử lý theo chính sách đa ngôn ngữ; không áp dụng blocklist mù |
| Unicode hợp lệ | Dấu kết hợp, ZWJ trong emoji hoặc chữ viết cần thiết | Không bị loại nhầm bởi bộ lọc tổng quát |
| Encoding lỗi | UTF-8 truncated, overlong hoặc surrogate encoding | Decoder strict từ chối ở trường định danh/policy |
| Chuỗi dài | Nhiều control character hoặc chuỗi Unicode rất lớn | Bị giới hạn tài nguyên trước khi xử lý sâu |

### Kiểm tra giữa các tầng

- Gửi cùng một request qua gateway, framework và endpoint để so sánh giá trị sau mỗi bước parse.
- Xác nhận validator và thư viện native nhận cùng độ dài và cùng chuỗi.
- Kiểm tra logger và công cụ xem log có escape control character và bidi control hay không.
- Kiểm tra trình duyệt, trang quản trị và công cụ review hiển thị tên tệp có ký tự bidi theo cách nhận diện được.
- Kiểm tra archive/file upload có tên entry chứa NUL, separator hoặc bidi control.
- Khi nâng cấp runtime hoặc Unicode database, chạy lại bộ test regression.

Có thể ghi nhận metric số request bị từ chối theo nhóm ký tự, nhưng tránh ghi nguyên payload chứa bí mật hoặc chuỗi độc hại. Dùng request ID, loại trường, nhóm code point và kết quả policy để hỗ trợ điều tra.

## 11. Lỗi thường gặp

| Cách làm sai | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra byte 0x00 trước khi decode | NUL có thể xuất hiện sau khi parser giải mã escape | Kiểm tra code point sau parse/decode |
| Xóa NUL rồi tiếp tục | Có thể gộp hai giá trị khác nhau hoặc thay đổi ID | Từ chối trường nhạy cảm; chỉ preserve khi hợp đồng hỗ trợ |
| Giả định mọi chuỗi API đều kết thúc bằng NUL | Runtime hiện đại có thể giữ NUL nội bộ, nhưng native API có thể cắt | Xác định rõ semantics và dùng API length-aware |
| Xóa mọi ký tự không in được | Làm hỏng văn bản hợp lệ, ngôn ngữ và emoji | Policy theo loại trường và Unicode property |
| Chỉ lọc CR mà bỏ LF hoặc ngược lại | Parser và sink có thể dùng cả hai kiểu newline | Dùng serializer đúng format và từ chối ký tự bị cấm |
| In dữ liệu thô ra terminal | ESC có thể điều khiển terminal | Escape control sequence |
| Coi mọi bidi mark đều độc hại | Có thể làm hỏng văn bản RTL hợp lệ | Phân biệt mark, embedding, override và isolate; policy theo trường |
| Chỉ kiểm tra phần mở rộng hiển thị | Bidi control có thể làm người review đọc sai tên thật | Hiển thị code point và kiểm tra extension thực |
| Dùng output encoding thay cho validation | Giá trị sai nghiệp vụ vẫn có thể được chấp nhận | Giữ validation, authorization và encoding độc lập |

## 12. Checklist thiết kế và code review

- [ ] Endpoint quy định encoding và parser rõ ràng; UTF-8 được decode strict ở trường nhạy cảm.
- [ ] NUL được kiểm tra sau parse/decode, không chỉ trên byte thô.
- [ ] Các trường ID, username, path, filename và header có chính sách control character cụ thể.
- [ ] Không để NUL làm một tầng cắt chuỗi trong khi tầng khác kiểm tra toàn bộ giá trị.
- [ ] Binary data được giữ trong byte buffer, không chuyển tùy tiện thành chuỗi.
- [ ] CR/LF không thể tạo header hoặc log record giả.
- [ ] ESC và control sequence được escape trước khi in ra terminal.
- [ ] Bidi control được phân loại; override/embedding trong identifier, filename và source code bị xử lý theo policy.
- [ ] Văn bản RTL hợp lệ và các ký tự ZWJ/ZWNJ cần thiết không bị xóa mù.
- [ ] Công cụ review/log có thể biểu diễn code point vô hình dưới dạng nhìn thấy được.
- [ ] Output vẫn được encode theo ngữ cảnh HTML, JavaScript, URL, JSON, SQL, shell, header hoặc log.
- [ ] Có regression test cho NUL encoded, CR/LF, ESC, bidi override, isolate và encoding lỗi.

## Kết luận

Null byte, control character và bidi control có thể làm thay đổi cách các tầng parse, lưu trữ, hiển thị hoặc sử dụng cùng một giá trị. Hãy decode theo encoding đã công bố, kiểm tra ký tự sau parse, đặt policy riêng cho từng loại trường và bảo đảm các API downstream nhìn thấy đúng giá trị đã được kiểm tra. Từ chối NUL và control character ở identifier hoặc header khi hợp đồng không cho phép; escape dữ liệu khi ghi log hoặc terminal; xử lý bidi control theo yêu cầu đa ngôn ngữ và hiển thị code point trong công cụ review. Không có một bộ lọc chung thay thế được validation, authorization và output encoding theo từng sink.
