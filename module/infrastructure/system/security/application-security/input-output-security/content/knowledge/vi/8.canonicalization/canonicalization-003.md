# Case folding, whitespace và newline

Hai chuỗi có thể trông giống nhau nhưng được biểu diễn bằng các ký tự khác nhau. Một tên đăng nhập có thể khác chữ hoa/chữ thường; một trường văn bản có thể có dấu cách ASCII hoặc khoảng trắng Unicode; một dòng có thể kết thúc bằng `LF`, `CRLF` hoặc `CR`. Nếu các thành phần của hệ thống so sánh, xác thực, lưu trữ và hiển thị những biểu diễn này theo các quy tắc khác nhau, ứng dụng có thể tạo tài khoản trùng, bỏ qua kiểm tra, xử lý sai nội dung hoặc bị khai thác qua log và HTTP header.

**Canonicalization** là việc chuyển dữ liệu về một biểu diễn chuẩn theo chính sách đã chọn trước khi so sánh, xác thực hoặc sử dụng. Case folding, xử lý whitespace và chuẩn hóa newline là ba nhóm thao tác thường gặp. Chúng không phải quy tắc làm sạch chung cho mọi dữ liệu: mỗi trường cần một chính sách riêng, phù hợp với ngữ nghĩa của giao thức và nghiệp vụ.

Trong bảo mật ứng dụng, phải bảo đảm mọi thành phần có liên quan dùng cùng một cách diễn giải dữ liệu. Đồng thời cần giữ ranh giới giữa canonicalization, validation, sanitization và output encoding. Chuẩn hóa một chuỗi không tự chứng minh chuỗi đó hợp lệ hoặc an toàn để đưa vào HTML, JavaScript, URL, JSON, SQL, shell hay log.

## 1. Vì sao biểu diễn không nhất quán tạo ra lỗ hổng?

Giả sử hệ thống kiểm tra một username bằng cách loại khoảng trắng đầu/cuối, nhưng khi tra cứu tài khoản lại dùng chuỗi ban đầu. Hoặc tầng kiểm tra chặn từ khóa `admin`, trong khi tầng lưu trữ chuyển chữ hoa/thường theo một quy tắc khác. Kết quả là hai tầng có thể đưa ra quyết định khác nhau cho cùng một dữ liệu.

Một số tình huống thường gặp:

- `Admin`, `ADMIN` và `admin` được coi là cùng một định danh ở hệ thống đăng nhập nhưng lại là các chuỗi khác nhau ở hệ thống đăng ký.
- `alice`, `alice ` và `alice` theo sau bởi khoảng trắng không ngắt (non-breaking space) bị các thư viện hoặc database so sánh khác nhau.
- Một chuỗi có `CRLF` được ghi vào log hoặc header và tạo thêm dòng giả hoặc header ngoài dự kiến.
- File văn bản dùng `CRLF` trên Windows và `LF` trên Linux, khiến checksum, chữ ký, kiểm tra nội dung hoặc so sánh bản ghi không thống nhất.
- Hai khóa JSON khác nhau về chữ hoa/thường bị một lớp ứng dụng gộp lại sau khi parse, gây trùng khóa hoặc ghi đè trường.

Nguyên tắc là xác định biểu diễn chuẩn ở đúng ranh giới, áp dụng một lần theo quy tắc xác định, rồi dùng cùng giá trị đã chuẩn hóa cho validation, so sánh và lưu trữ. Không để tầng sau tự decode, trim hoặc fold theo cách khác.

## 2. Case folding: so sánh không phân biệt chữ hoa/chữ thường

Case folding chuyển các dạng chữ hoa/thường về dạng dùng để so sánh không phân biệt hoa thường. Nó thường được dùng cho định danh hoặc khóa tra cứu có quy định không phân biệt hoa thường. Case folding khác với việc chuyển chuỗi để hiển thị: không nên ghi đè cách viết gốc mà người dùng đã chọn nếu ứng dụng cần giữ nguyên tên hiển thị.

### 2.1. Lowercase không phải lúc nào cũng là case folding

Với tập ký tự ASCII được giới hạn rõ, chuyển `A-Z` thành `a-z` có thể đáp ứng hợp đồng. Với Unicode, phép chuyển chữ thường đơn giản không nhất thiết thực hiện đầy đủ Unicode case folding. Một số ký tự có quy tắc đặc biệt hoặc ánh xạ thành nhiều ký tự.

Ví dụ minh họa:

- Chữ `ß` trong tiếng Đức có thể được case fold thành `ss`.
- Chữ sigma Hy Lạp có dạng cuối từ và dạng thường; Unicode case folding đưa các dạng tương ứng về một dạng so sánh.
- Chữ `İ` (I hoa có dấu chấm) có thể chuyển thành chuỗi gồm `i` và dấu chấm kết hợp, không phải chỉ một ký tự `i`.
- Quy tắc chữ `I`/`i` khác nhau trong một số ngôn ngữ, đặc biệt tiếng Thổ Nhĩ Kỳ. Chuyển chữ theo locale của máy chủ có thể làm cùng một định danh được hiểu khác nhau ở các môi trường.

Với định danh máy tính cần so sánh ổn định, hãy chọn quy tắc Unicode case folding không phụ thuộc locale và dùng cùng phiên bản thư viện/runtime ở các thành phần. Với văn bản hiển thị, sắp xếp hoặc tìm kiếm theo ngôn ngữ người dùng, quy tắc locale có thể phù hợp hơn, nhưng đó là một mục tiêu khác với việc tạo khóa định danh duy nhất.

### 2.2. Chọn chuẩn Unicode có chủ đích

Case folding có thể kết hợp với Unicode normalization. NFC gộp các chuỗi tương đương chuẩn tắc về dạng hợp thành khi có thể. NFKC áp dụng thêm tương đương tương thích, có thể làm nhiều ký tự hoặc dạng trình bày khác nhau trở thành cùng một biểu diễn. NFKC_Casefold là một quy trình được định nghĩa cho mục đích so sánh định danh không phân biệt hoa thường và tương thích.

Không tự động dùng NFKC cho mọi văn bản. Nó có thể làm mất khác biệt có ý nghĩa trong nội dung người dùng. Chọn NFC hay NFKC_Casefold tùy chính sách định danh, tiêu chuẩn giao thức và khả năng tương thích của hệ thống. Nếu áp dụng, dùng thư viện Unicode có hỗ trợ đúng quy trình; không giả định một lệnh lowercase cộng với một bước normalize bất kỳ tương đương hoàn toàn với NFKC_Casefold.

### 2.3. Ví dụ tạo khóa username

Nếu sản phẩm chỉ cho phép username ASCII, allowlist ký tự làm cho chính sách đơn giản và dễ đồng bộ:

```ts
function canonicalizeUsername(raw: string): string {
  // Hợp đồng: chỉ cho phép chữ ASCII, số, dấu chấm, gạch dưới và gạch ngang.
  if (!/^[A-Za-z0-9._-]{3,32}$/.test(raw)) {
    throw new Error('username has an invalid format');
  }

  return raw.toLowerCase();
}
```

Ở đây `toLowerCase()` được dùng sau khi giới hạn dữ liệu vào ASCII, nên không phụ thuộc các trường hợp Unicode đặc biệt. Nếu hệ thống cho phép username Unicode, cần một chính sách Unicode được định nghĩa riêng và một implementation case folding phù hợp:

```python
import unicodedata

def canonicalize_unicode_identifier(value: str) -> str:
    # Ví dụ dùng NFC và Unicode case folding; chính sách thực tế
    # còn phải xác định alphabet, ký tự bị cấm và quy tắc va chạm.
    normalized = unicodedata.normalize("NFC", value)
    folded = normalized.casefold()
    return unicodedata.normalize("NFC", folded)
```

Ví dụ Python minh họa Unicode case folding với NFC; nó không tự thay thế chính sách cho phép ký tự, phát hiện ký tự gây nhầm lẫn hoặc quy trình NFKC_Casefold nếu sản phẩm yêu cầu chuẩn đó. Cần kiểm tra phiên bản Unicode và thư viện giữa các dịch vụ.

### 2.4. Tránh va chạm và giả mạo định danh

Khi nhiều chuỗi được chuyển thành cùng một khóa chuẩn, hệ thống phải xử lý va chạm một cách rõ ràng. Ví dụ, nếu `Straße` và `STRASSE` cùng canonicalize thành một khóa, không thể âm thầm tạo hai tài khoản riêng rồi để tầng xác thực chọn một tài khoản khác với tầng phân quyền.

Các biện pháp cần có:

- Lưu giá trị hiển thị gốc riêng với khóa canonical dùng để tra cứu và áp dụng unique constraint trên khóa canonical.
- Kiểm tra va chạm trước khi bật chính sách mới hoặc migrate dữ liệu cũ; không tự gộp tài khoản.
- Dùng cùng hàm canonicalization khi đăng ký, đăng nhập, đổi username, tra cứu và xử lý khôi phục tài khoản.
- Phiên bản hóa chính sách Unicode nếu nâng cấp thư viện có thể làm thay đổi kết quả fold; có kế hoạch phát hiện và xử lý va chạm.
- Không xem case folding là biện pháp chống mọi ký tự giả mạo. Các chữ cái nhìn giống nhau từ nhiều hệ chữ (confusables) có thể vẫn là các code point khác nhau; cần giới hạn alphabet, phát hiện rủi ro hoặc hiển thị định danh một cách an toàn theo chính sách sản phẩm.

Không tự ý case fold password, API key, token, chữ ký mật mã hoặc dữ liệu nhị phân. Những giá trị này thường phải được xử lý chính xác theo từng byte hoặc theo hợp đồng xác thực. Email cũng cần chính sách riêng: domain không phân biệt hoa thường theo quy tắc DNS, nhưng không nên mặc định chuyển toàn bộ local-part thành chữ thường nếu hệ thống cần tuân theo ngữ nghĩa của nhà cung cấp hoặc chuẩn địa chỉ.

## 3. Whitespace: khoảng trắng không chỉ có dấu cách ASCII

Whitespace có thể gồm dấu cách, tab, line feed và nhiều ký tự Unicode thuộc thuộc tính `White_Space`. Một số ký tự có thể trông như khoảng trắng nhưng thuộc nhóm định dạng hoặc zero-width, không được mọi hàm `trim` hay biểu thức chính quy xử lý giống nhau. Ví dụ, zero-width space không nhất thiết bị loại bởi `trim()`; non-breaking space có thể trông giống dấu cách nhưng có code point khác.

Không nên coi `\s` trong mọi ngôn ngữ hoặc thư viện là cùng một tập ký tự. Hành vi phụ thuộc engine, Unicode version và chế độ regex. Nếu chính sách cần xử lý Unicode whitespace, hãy dùng thư viện hoặc property Unicode được xác định rõ và kiểm thử với bộ ký tự mục tiêu.

### 3.1. Ba chính sách whitespace khác nhau

Các thao tác phổ biến có ý nghĩa khác nhau:

1. **Trim:** loại bỏ whitespace ở đầu và cuối chuỗi. Có thể phù hợp với trường nhập liệu mà khoảng trắng biên không có ý nghĩa.
2. **Collapse:** thay một dãy whitespace liên tiếp bằng một dấu cách. Có thể phù hợp với nhãn hoặc cụm từ tìm kiếm, nhưng làm thay đổi nội dung bên trong.
3. **Preserve:** giữ nguyên whitespace, kể cả khoảng trắng đầu/cuối, tab và xuống dòng. Phù hợp với mật khẩu, nội dung văn bản cần giữ nguyên, mã nguồn, dữ liệu đã ký hoặc trường có định dạng riêng.

Không được áp dụng collapse hoặc trim chung cho mọi trường. Ví dụ, trim tên hiển thị có thể là lựa chọn sản phẩm hợp lý; collapse khoảng trắng trong tên pháp lý, địa chỉ hoặc văn bản đa ngôn ngữ có thể làm thay đổi dữ liệu. Trim mật khẩu có thể khiến hai mật khẩu khác nhau trở thành một, gây lỗi xác thực hoặc thay đổi bí mật người dùng.

### 3.2. Whitespace và bypass validation

Nếu kiểm tra allowlist trước khi canonicalize nhưng tầng lưu trữ hoặc so sánh lại trim sau đó, hai tầng có thể hiểu khác nhau. Ngược lại, nếu trim quá sớm, ứng dụng có thể biến một input không hợp lệ thành một giá trị hợp lệ mà người dùng không chủ định gửi.

Ví dụ, chính sách username cấm khoảng trắng nhưng code chỉ kiểm tra sau khi `trim()`. Khi đó `admin ` được biến thành `admin` và có thể trùng một định danh đã tồn tại. Đây không nhất thiết là lỗ hổng nếu chính sách công bố rõ trim và kiểm tra trùng trên khóa chuẩn, nhưng sẽ nguy hiểm nếu các tầng khác nhau xử lý khác nhau hoặc hệ thống không phát hiện va chạm.

Với các trường định danh, hãy quyết định rõ: khoảng trắng có bị cấm hoàn toàn, chỉ được phép ở giữa, hay được trim ở biên? Sau khi áp dụng chính sách, validate trên giá trị canonical và lưu/tra cứu bằng cùng giá trị. Nếu người dùng cần giữ nguyên cách viết, lưu thêm giá trị hiển thị đã được kiểm soát.

### 3.3. Ví dụ trim và collapse có chủ đích

```ts
function normalizeDisplayLabel(raw: string): string {
  // Chính sách của trường này: NFC, trim biên, giữ khoảng trắng bên trong.
  const value = raw.normalize('NFC').trim();
  // Nhãn này là một dòng: từ chối control characters và line separators.
  if (/[\u0000-\u001F\u007F-\u009F\u2028\u2029]/u.test(value)) {
    throw new Error('display label contains a control character');
  }
  if (value.length === 0 || value.length > 80) {
    throw new Error('display label is invalid');
  }
  return value;
}

function normalizeSearchPhrase(raw: string): string {
  // Chỉ dùng cho cụm tìm kiếm, không dùng cho nội dung cần giữ nguyên.
  return raw.normalize('NFC').trim().replace(/\s+/gu, ' ');
}
```

Ví dụ dùng `trim()` và `\s` theo semantics của JavaScript. Nếu yêu cầu là bao phủ chính xác tập Unicode `White_Space`, hãy chọn property escape `\p{White_Space}` hoặc thư viện Unicode phù hợp, xác định phiên bản runtime và kiểm thử. `\s` không phải lời hứa chung cho mọi nền tảng.

Không dùng hàm normalize tìm kiếm để tạo password hash, chữ ký, mã định danh nhạy cảm hoặc dữ liệu gốc dùng trong audit. Giá trị canonical của tìm kiếm chỉ phục vụ mục đích tìm kiếm đã định.

## 4. Newline: chuẩn hóa dòng và ngăn chèn dòng giả

Các hệ thống và giao thức dùng nhiều cách biểu diễn kết thúc dòng:

| Biểu diễn | Code point | Nơi thường gặp |
|---|---|---|
| LF | `U+000A` (`\n`) | Unix/Linux và nhiều giao thức văn bản hiện đại |
| CRLF | `U+000D U+000A` (`\r\n`) | Windows và các giao thức yêu cầu cặp CRLF |
| CR | `U+000D` (`\r`) | Một số định dạng cũ hoặc dữ liệu nhập từ hệ thống cũ |
| NEL | `U+0085` | Một số văn bản Unicode và dữ liệu chuyển đổi |
| Line Separator | `U+2028` | Unicode text |
| Paragraph Separator | `U+2029` | Unicode text |

Một file có thể dùng CRLF và file khác dùng LF nhưng biểu diễn cùng nội dung văn bản. Với văn bản thuần, ứng dụng có thể chọn chuẩn nội bộ, thường là LF, nếu hợp đồng cho phép. Khi so sánh hash, xác minh chữ ký hoặc xử lý định dạng có yêu cầu byte chính xác, thay newline sẽ làm thay đổi dữ liệu và có thể làm chữ ký không còn hợp lệ.

### 4.1. Chuẩn hóa newline cho văn bản thuần

Nếu trường là nội dung văn bản nhiều dòng và sản phẩm cho phép các dạng xuống dòng tương đương, có thể chuyển CRLF và CR về LF. Nếu hệ thống cũng cần xử lý NEL, LS và PS, phải bổ sung rõ vào chính sách:

```ts
function normalizePlainTextNewlines(raw: string): string {
  return raw
    .replace(/\r\n?/g, '\n')
    .replace(/[\u0085\u2028\u2029]/g, '\n');
}
```

Phép thay thế CRLF trước CR giúp cặp `\r\n` trở thành một LF, không phải hai LF. Chỉ dùng quy tắc này cho trường văn bản mà việc quy về một kiểu xuống dòng là đúng ngữ nghĩa. Không tự động áp dụng cho password, token, file nhị phân, mã nguồn có yêu cầu byte chính xác hoặc nội dung được ký.

### 4.2. CRLF injection và log forging

CR và LF có thể làm thay đổi cấu trúc của một số giao thức. Nếu ứng dụng nối input không tin cậy vào HTTP header, log dạng dòng hoặc định dạng văn bản phân tách bằng newline, kẻ tấn công có thể chèn dòng hoặc trường ngoài dự kiến.

Ví dụ, nếu một giá trị `X-User` chứa CRLF và ứng dụng ghép trực tiếp vào header, nội dung có thể tạo thêm header hoặc làm hỏng ranh giới giữa header và body. Với HTTP header, không nên “làm sạch” bằng cách âm thầm xóa CR/LF rồi tiếp tục. Hãy từ chối giá trị có ký tự điều khiển không được phép và dùng API header của framework; framework cũng cần được cập nhật để thực thi quy tắc giao thức.

Với log, input có newline có thể giả mạo một sự kiện log mới nếu logger ghi chuỗi tự do. Ưu tiên structured logging để mỗi giá trị là một field riêng được serializer xử lý. Nếu phải ghi log dạng text, escape hoặc mã hóa ký tự điều khiển theo định dạng log, giới hạn độ dài và không nối input vào dòng log thô.

### 4.3. Newline trong các điểm đích khác

- **HTTP header:** từ chối CR, LF và ký tự điều khiển không được phép; không nhận giá trị header tùy ý từ người dùng.
- **Log:** dùng structured logging; escape newline khi buộc phải xuất ra định dạng một dòng.
- **CSV:** newline trong một field cần được quote và serialize đúng chuẩn CSV; không nối chuỗi thủ công. Nếu dữ liệu có thể được mở trong spreadsheet, còn phải xử lý rủi ro formula injection riêng.
- **JSON:** dùng serializer chuẩn để escape ký tự theo cú pháp JSON; không tự ghép chuỗi JSON.
- **HTML/JavaScript:** dùng template/serializer phù hợp và output encoding đúng ngữ cảnh. Newline không phải cách bảo vệ XSS.
- **Shell:** truyền dữ liệu dưới dạng argument riêng và không ghép thành command string; loại bỏ newline không thay thế được parameterization.

## 5. Chính sách chuẩn hóa theo từng loại trường

Một chính sách hữu ích phải mô tả dữ liệu nào được chuẩn hóa, thứ tự thao tác, dữ liệu nào bị từ chối và dạng nào được lưu. Bảng dưới đây là ví dụ định hướng; hợp đồng thật cần theo sản phẩm và giao thức.

| Loại trường | Case folding | Whitespace | Newline |
|---|---|---|---|
| Username ASCII | Chuyển ASCII về chữ thường nếu định danh không phân biệt hoa thường | Cấm hoặc trim biên theo hợp đồng; kiểm tra và lưu khóa chuẩn | Từ chối |
| Username Unicode | Unicode case folding đã chọn; kiểm soát alphabet và va chạm | Chính sách Unicode rõ ràng; không tự collapse | Từ chối ký tự điều khiển và line separator |
| Tên hiển thị | Giữ cách viết gốc | Có thể trim biên; giữ nội dung bên trong nếu có ý nghĩa | Cho phép theo giới hạn nếu trường hỗ trợ nhiều dòng |
| Cụm tìm kiếm | Có thể fold theo quy tắc tìm kiếm | Có thể trim/collapse theo chính sách tìm kiếm | Có thể chuyển thành dấu cách nếu nghiệp vụ cho phép |
| Password / token / API key | Không fold | Không trim/collapse; giữ đúng giá trị theo giao thức | Từ chối nếu định dạng bí mật không cho phép; không tự sửa bí mật |
| Domain hostname | Theo quy tắc DNS/IDNA và chuẩn domain | Không cho whitespace trong hostname | Từ chối |
| File path | Không lowercase toàn bộ; theo semantics hệ thống tệp | Không trim tùy tiện; xác minh đường dẫn chuẩn | Từ chối ký tự điều khiển và newline |
| HTTP header value | Theo quy tắc riêng của header | Theo grammar của header | Từ chối CR/LF không hợp lệ |
| Log field | Không thay đổi định danh nếu không có mục đích | Giới hạn và biểu diễn rõ | Structured logging hoặc escape |

Không áp dụng một hàm canonicalization duy nhất cho mọi cột hoặc mọi request. Cùng một chuỗi có thể cần quy tắc khác nhau khi được dùng làm username, nội dung hiển thị, mật khẩu, đường dẫn hoặc giá trị header.

## 6. Quy trình triển khai nhất quán

Một quy trình có thể áp dụng ở biên tiếp nhận dữ liệu:

```mermaid
flowchart TD
    A[Input không tin cậy] --> B[Parse theo giao thức và giới hạn kích thước]
    B --> C[Chọn chính sách theo loại trường]
    C --> D[Canonicalize case, whitespace, newline nếu được phép]
    D --> E[Validate trên biểu diễn canonical]
    E --> F[Kiểm tra va chạm và quyền]
    F --> G[Lưu giá trị canonical và dữ liệu hiển thị nếu cần]
    G --> H[Encode theo context tại output sink]
```

Thực hiện theo các bước sau:

1. **Xác định ngữ nghĩa trường:** định danh có phân biệt hoa thường không; khoảng trắng biên hoặc bên trong có ý nghĩa không; newline có được phép không; có yêu cầu byte chính xác không.
2. **Parse đúng một lần:** giải mã transport theo giao thức trước khi áp dụng chính sách. Không tự decode URL, HTML entity hoặc escape sequence nhiều lần.
3. **Canonicalize theo thứ tự đã định:** ví dụ Unicode normalization, case folding và whitespace policy. Thứ tự cần được cố định và dùng giống nhau ở mọi dịch vụ.
4. **Validate:** kiểm tra độ dài, alphabet, ký tự điều khiển, miền giá trị và quy tắc nghiệp vụ trên giá trị canonical. Không dùng canonicalization để biến input bất kỳ thành hợp lệ.
5. **Kiểm tra va chạm và phân quyền:** kiểm tra unique constraint trên khóa chuẩn; xác minh quyền và danh tính từ nguồn có thẩm quyền.
6. **Lưu có chủ đích:** lưu khóa canonical để so sánh và giá trị gốc/hiển thị khi cần. Ghi nhận phiên bản chính sách nếu kết quả có thể thay đổi theo thư viện Unicode.
7. **Bảo vệ output:** encode hoặc serialize theo HTML, JavaScript, URL, JSON, SQL, shell hay log context. Canonicalization không thay thế output encoding.

Canonicalization nên có tính xác định và ổn định. Kiểm thử tính idempotent khi phù hợp: áp dụng cùng phép chuẩn hóa lần thứ hai không làm thay đổi kết quả. Nếu kết quả tiếp tục thay đổi qua nhiều lần xử lý, có thể các tầng đang dùng quy tắc khác nhau hoặc có bước decode lặp.

## 7. Chữ ký, hash và dữ liệu cần giữ nguyên byte

Không phải mọi dữ liệu đều nên canonicalize trước khi xác minh. Với chữ ký số, MAC, checksum, token hoặc định dạng có chữ ký, byte đầu vào có thể là một phần của bằng chứng toàn vẹn. Thay đổi chữ hoa/thường, khoảng trắng hoặc newline trước khi xác minh có thể làm thay đổi thông điệp và phá vỡ xác minh.

Hãy làm theo thứ tự và quy tắc mà giao thức quy định:

- Nếu chữ ký được tính trên raw bytes, giữ nguyên byte và xác minh theo đúng byte đó.
- Nếu giao thức định nghĩa canonical serialization trước khi ký, triển khai chính xác cùng thuật toán canonicalization ở bên ký và bên xác minh.
- Không tự trim, đổi newline hoặc case fold một token hay chuỗi đã ký vì nghĩ rằng các biểu diễn “trông tương đương”.
- Khi lưu nội dung để audit, giữ bản gốc bất biến nếu yêu cầu điều tra hoặc xác minh toàn vẹn cần đến nó; có thể lưu thêm bản chuẩn hóa phục vụ tìm kiếm.

Ví dụ, hai file có cùng nội dung hiển thị nhưng một file dùng CRLF và file kia dùng LF sẽ có byte sequence và hash khác nhau. Nếu muốn so sánh nội dung văn bản sau chuẩn hóa, phải xác định rõ đó là phép so sánh ngữ nghĩa riêng, không thay thế xác minh chữ ký trên dữ liệu gốc.

## 8. Kiểm thử và vận hành

Kiểm thử canonicalization bằng các cặp đầu vào tương đương và các trường hợp gần giống nhưng không được phép gộp:

1. ASCII uppercase/lowercase; Unicode case mapping đặc biệt như `ß`, sigma Hy Lạp và `İ`.
2. Ký tự Unicode dạng hợp thành và dạng dấu kết hợp; các trường hợp NFC/NFKC theo chính sách.
3. Khoảng trắng ASCII, tab, NBSP, các ký tự thuộc Unicode `White_Space` và zero-width characters.
4. Dấu cách ở đầu/cuối, nhiều dấu cách bên trong, tab và chuỗi chỉ có whitespace.
5. LF, CRLF, CR, NEL, LS và PS; kiểm tra CRLF được chuyển thành đúng một newline khi chính sách cho phép.
6. CR/LF trong HTTP header, log field, CSV và tên file; xác minh bị từ chối hoặc serialize an toàn theo ngữ cảnh.
7. Va chạm username trước/sau case folding hoặc whitespace normalization; kiểm tra unique constraint và luồng đăng nhập.
8. Password, token, chữ ký và nội dung nhị phân được giữ nguyên theo hợp đồng.
9. Cùng dữ liệu đi qua API, worker, database, cache và service khác phải tạo ra cùng khóa canonical.
10. Nâng cấp thư viện Unicode hoặc thay đổi chính sách phải có kiểm thử migration và báo cáo va chạm trước khi áp dụng.

Không ghi toàn bộ dữ liệu nhạy cảm vào log để debug lỗi chuẩn hóa. Có thể ghi mã lỗi, tên trường, phiên bản chính sách và correlation ID. Nếu cần quan sát code point để điều tra, phải giới hạn quyền truy cập, loại bỏ secret và tuân thủ chính sách lưu giữ dữ liệu.

## 9. Checklist áp dụng

- [ ] Mỗi trường có chính sách case folding, whitespace và newline riêng.
- [ ] Không dùng lowercase đơn giản thay cho Unicode case folding khi định danh cho phép Unicode.
- [ ] Chọn NFC, NFKC_Casefold hoặc chính sách khác theo ngữ nghĩa và tiêu chuẩn; không normalize mọi văn bản theo một cách.
- [ ] Lưu khóa canonical riêng nếu cần giữ cách viết gốc; kiểm tra va chạm trước khi áp dụng unique constraint hoặc migration.
- [ ] Phân biệt trim, collapse và preserve; không tự động sửa password, token, chữ ký hoặc dữ liệu byte chính xác.
- [ ] Định nghĩa tập whitespace và newline được phép; không giả định regex `\s` giống nhau ở mọi runtime.
- [ ] Từ chối CR/LF không hợp lệ trong HTTP header và bảo vệ log bằng structured logging hoặc escaping.
- [ ] Parse/decode theo giao thức một lần; không tạo khác biệt giữa tầng validation và tầng sử dụng.
- [ ] Dùng cùng chính sách canonicalization ở đăng ký, xác thực, tra cứu, lưu trữ và tích hợp.
- [ ] Vẫn output encode theo context HTML, JavaScript, URL, JSON, SQL, shell hoặc log.
- [ ] Có kiểm thử Unicode, whitespace, newline, va chạm, chữ ký và tính nhất quán liên dịch vụ.

Case folding, whitespace và newline cần được xử lý theo ngữ nghĩa của từng trường và giao thức. Khi chọn một biểu diễn chuẩn rõ ràng, kiểm tra trên chính biểu diễn đó và giữ nguyên dữ liệu cần byte chính xác, ứng dụng sẽ giảm sai lệch giữa các tầng, ngăn va chạm định danh và tránh các lỗi injection do ký tự điều khiển hoặc cách biểu diễn dòng không thống nhất.
