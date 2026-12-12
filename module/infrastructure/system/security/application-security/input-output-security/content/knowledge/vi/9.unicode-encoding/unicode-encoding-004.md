# Decode một lần tại boundary

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, giải mã dữ liệu phải được thực hiện có chủ đích tại ranh giới giao thức hoặc định dạng chịu trách nhiệm cho lớp encoding đó. Khi nhiều tầng cùng giải mã một giá trị, dữ liệu có thể thay đổi ý nghĩa sau khi đã được kiểm tra. Một proxy có thể kiểm tra chuỗi còn mã hóa, framework giải mã một lần, rồi service tiếp tục giải mã lần nữa và tạo ra separator, ký tự điều khiển hoặc cú pháp mà lớp trước không nhìn thấy. Đây là nguyên nhân phổ biến của double decoding, parser differential và các lỗi validation bị vượt qua.

Nguyên tắc “decode một lần tại boundary” có nghĩa là mỗi lớp mã hóa được giải mã đúng một lần bởi thành phần sở hữu lớp đó, theo hợp đồng đã xác định. Nó không có nghĩa một payload chỉ được giải mã đúng một thao tác bất kể định dạng. Một request có thể có nhiều lớp hợp lệ như HTTP transfer/content coding, UTF-8, percent-encoding trong URL và JSON escapes; mỗi lớp cần một bước xử lý riêng, đúng thứ tự, đúng parser và có giới hạn. Ứng dụng không được giải mã lại cùng một lớp chỉ vì giá trị vẫn còn ký tự `%`, `\\u` hoặc chuỗi trông giống encoding.

## 1. Encoding và decoding nằm ở đâu trong luồng dữ liệu

Encoding biểu diễn dữ liệu theo một quy tắc để truyền hoặc nhúng vào định dạng khác. Decoding khôi phục dữ liệu theo quy tắc tương ứng. Các lớp thường gặp gồm:

| Lớp | Ví dụ định dạng | Boundary chịu trách nhiệm |
|---|---|---|
| Byte stream → ký tự | UTF-8 trong HTTP body | HTTP/framework parser theo charset được hợp đồng hỗ trợ |
| URL component | Percent-encoding trong path/query | URL/router/form parser theo quy tắc giao thức |
| Form body | `application/x-www-form-urlencoded` | Form parser; xử lý `+` theo quy tắc form |
| JSON | Escape như `\\n`, `\\uXXXX` | JSON parser/serializer |
| HTML | Character references như `&amp;` | HTML parser của trình duyệt hoặc parser HTML chuyên dụng |
| Base64 | Chuỗi biểu diễn byte | Thành phần nhận trường Base64 đã được định nghĩa |
| Compression | gzip, br hoặc định dạng nén khác | HTTP stack hoặc bộ giải nén được cấu hình |

Không phải mọi chuỗi giống encoding đều cần decode. Một trường tên người dùng có thể chứa ký tự `%`, `+`, `&` hoặc dấu gạch chéo như dữ liệu bình thường. Chỉ decode khi giao thức hoặc schema quy định trường đó đang mang encoding tương ứng.

```mermaid
flowchart TD
    A[Bytes từ network] --> B[HTTP stack: framing và content coding]
    B --> C[Decode charset theo hợp đồng]
    C --> D[Parser URL, form hoặc JSON]
    D --> E[Canonicalize theo miền dữ liệu]
    E --> F[Validate schema, miền giá trị và nghiệp vụ]
    F --> G[Domain và service]
    G --> H[Output encode theo sink]
```

Mỗi tầng phải biết dữ liệu nó nhận đã được parser trước xử lý đến đâu. Một tầng không nên đoán trạng thái encoding bằng cách tìm ký tự `%` hoặc `\\u` rồi tự decode thêm.

## 2. Vì sao double decoding nguy hiểm

Double decoding xảy ra khi cùng một lớp encoding được giải mã nhiều lần. Sau lần đầu, chuỗi kết quả có thể vẫn chứa một chuỗi biểu diễn hợp lệ của encoding đó; lần thứ hai tiếp tục thay đổi dữ liệu.

Ví dụ minh họa với percent-encoding:

| Trạng thái | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Đầu vào URL | `%252e%252e` | Các ký tự `%25` biểu diễn dấu `%` |
| Sau lần decode thứ nhất | `%2e%2e` | Vẫn là chuỗi có dạng percent-encoding |
| Sau lần decode thứ hai | `..` | Đã trở thành thành phần thư mục cha |

Nếu gateway validate kết quả sau lần decode thứ nhất nhưng service decode lần nữa trước khi tạo filesystem path, service có thể nhìn thấy một thành phần mà gateway không kiểm tra. Cùng nguyên tắc có thể áp dụng cho `%252F` thành `%2F` rồi thành `/`, hoặc các ký tự điều khiển được biểu diễn qua nhiều lớp.

Rủi ro không chỉ là path traversal. Double decoding có thể:

- Tạo dấu phân cách, dấu chấm, ký tự NUL hoặc ký tự điều khiển sau khi validation đã chạy.
- Làm thay đổi tên tham số, key JSON, identifier hoặc ranh giới trường.
- Khiến WAF, proxy, router và ứng dụng hiểu request khác nhau.
- Làm sai cache key, chữ ký, audit log hoặc quy tắc authorization do các tầng dùng biểu diễn khác nhau.
- Biến dữ liệu vốn chỉ là văn bản thành cú pháp được parser phía sau diễn giải.

Giải pháp là xác định parser sở hữu từng lớp encoding, chỉ cho parser đó giải mã và truyền tiếp giá trị đã parse theo một kiểu/biểu diễn rõ ràng. Nếu dữ liệu sau decode vẫn chứa chuỗi giống encoding, hãy xem nó là dữ liệu literal trừ khi schema định nghĩa một lớp encoding khác.

## 3. Phân biệt các kiểu encoding thường gặp

### Percent-encoding trong URL

Percent-encoding biểu diễn byte bằng `%HH` trong một URL component. Cần phân biệt path, query, fragment và form encoding. Dấu `+` trong query theo quy tắc `application/x-www-form-urlencoded` thường biểu diễn khoảng trắng; trong URL path, `+` thông thường là ký tự cộng literal. Không dùng một hàm decode chung cho mọi phần của URL.

Hãy dùng URL parser/framework để parse URL và lấy các component. Xác định rõ framework trả về path/query ở dạng raw hay đã decode. Tránh gọi `decodeURIComponent` hoặc hàm tương đương trên giá trị mà router/query parser đã decode. Với dữ liệu chứa encoded separator như `%2F` hoặc `%5C`, cần chính sách thống nhất giữa proxy, router và ứng dụng; từ chối khi các tầng không thể bảo đảm cùng cách diễn giải.

Ví dụ Node.js: `URLSearchParams` đã parse và giải mã form-style query parameter. Giá trị trả về là giá trị đã parse, không gọi thêm `decodeURIComponent`:

```javascript
const url = new URL(request.url, "https://service.example");
const parsedQueryValue = url.searchParams.get("q");

// parsedQueryValue đã được URLSearchParams parse theo quy tắc query.
// Không decodeURIComponent(parsedQueryValue) lần nữa.
const query = validateSearchText(parsedQueryValue ?? "");
```

`parsedQueryValue` đã được parser xử lý theo quy tắc URLSearchParams; nó không còn là chuỗi query thô từ request. Đặt tên biến phản ánh trạng thái đã parse giúp các lớp sau không vô tình decode lại.

### Form URL-encoded

Với `application/x-www-form-urlencoded`, parser xử lý dấu `+` theo quy tắc form và percent-decode các giá trị. Không dùng URL path decoder để parse form body hoặc ngược lại. Kiểm tra Content-Type, charset được hỗ trợ, số trường và kích thước body trước khi xử lý. Nếu framework đã tạo map các trường, không decode từng giá trị thêm lần nữa.

### JSON escapes

JSON parser xử lý escape sequences như `\\n`, `\\t`, `\\"` và `\\uXXXX` khi tạo string. Sau `JSON.parse` hoặc parser tương đương, giá trị đã là chuỗi Unicode trong bộ nhớ. Không chạy thêm một vòng unescape JSON trên từng trường.

```javascript
const body = JSON.parse(requestBodyText);
const displayName = validateDisplayName(body.displayName);

// body.displayName đã được JSON parser giải mã escape.
// Không gọi unescapeJson(body.displayName).
```

Nếu một trường JSON được định nghĩa là chứa một tài liệu JSON khác dưới dạng string, đó là một lớp định dạng lồng nhau riêng. Chỉ parse lần thứ hai khi schema quy định trường đó là JSON text, áp dụng giới hạn kích thước/độ sâu và dùng parser JSON chuẩn. Không suy đoán điều này từ việc chuỗi có vẻ bắt đầu bằng `{` hoặc `[`.

### Charset và Unicode

Charset decoding chuyển byte thành ký tự. Với HTTP body, ứng dụng cần xác định charset được hỗ trợ theo hợp đồng; UTF-8 thường là lựa chọn mặc định phù hợp cho API hiện đại. Nếu byte sequence không hợp lệ, nên từ chối thay vì âm thầm thay byte sai bằng ký tự thay thế rồi tiếp tục kiểm tra trên dữ liệu đã bị biến đổi.

Sau khi decode UTF-8, chuỗi trong runtime đã là Unicode. Không cố decode UTF-8 lần nữa như thể chuỗi đó vẫn là byte. Nếu một trường thực sự chứa Base64 hoặc một biểu diễn byte khác, schema phải nêu rõ và decoder tương ứng chỉ được gọi một lần ở boundary của trường đó.

Unicode normalization (ví dụ NFC) là một bước canonicalization khác với charset decoding. Chỉ chuẩn hóa khi ngữ nghĩa của trường cho phép và phải làm trước validation/lookup theo cùng quy tắc ở mọi thành phần. Không dùng normalization để “sửa” byte sequence sai hoặc để thay thế việc decode nghiêm ngặt.

### HTML character references

HTML parser hiểu character references như `&amp;` trong tài liệu HTML. Ứng dụng không nên HTML-decode dữ liệu người dùng một cách tổng quát trước khi lưu hoặc validate. Nếu nội dung là văn bản thuần, lưu giá trị đã parse theo hợp đồng rồi output-encode khi render vào HTML text/attribute context. Nếu sản phẩm cho phép rich HTML, dùng sanitizer chuyên dụng với allowlist và vẫn render theo đúng ngữ cảnh.

Không dùng HTML entity decoding như một cách chuẩn hóa chung cho URL, JSON hoặc dữ liệu domain. Cùng một chuỗi có thể có ý nghĩa khác nhau trong HTML và các định dạng khác.

### Base64 và compression

Base64 chỉ là cách biểu diễn byte thành văn bản; nó không xác thực nguồn, không làm dữ liệu an toàn và không chứng minh nội dung bên trong là hợp lệ. Chỉ decode Base64 cho trường được schema định nghĩa là Base64, kiểm tra alphabet/padding, giới hạn kích thước đầu vào và đầu ra, rồi validate định dạng byte thu được.

Compression cũng là một lớp riêng. HTTP stack có thể tự giải nén content coding trước khi đưa body cho framework. Không tự giải nén lại cùng lớp gzip/br nếu framework đã cung cấp nội dung đã giải nén. Luôn giới hạn kích thước sau giải nén, tỷ lệ mở rộng, thời gian và bộ nhớ để tránh decompression bomb.

## 4. Chọn đúng boundary sở hữu việc decode

Boundary là thành phần hiểu giao thức hoặc schema đang mang encoding. Ví dụ:

| Dữ liệu | Thành phần nên sở hữu decode | Sau decode cần làm gì |
|---|---|---|
| HTTP body bytes | HTTP server/framework theo charset và Content-Encoding đã cấu hình | Giới hạn body, parse media type, từ chối byte sequence sai |
| URL path/query | URL/router parser | Kiểm tra component đã parse; tránh decode thủ công lần nữa |
| Form body | Form parser | Kiểm tra số trường, kiểu, độ dài và miền giá trị |
| JSON body | JSON parser | Schema validation trên object đã parse; giới hạn depth/size |
| Trường Base64 trong JSON | Decoder của schema field ở application boundary | Giới hạn byte output, kiểm tra định dạng và nội dung |
| Archive entry | Archive library trong worker cách ly | Canonicalize path, kiểm tra containment và giới hạn giải nén |
| HTML output | HTML serializer/template engine ở sink | Encode theo text/attribute context; sanitizer nếu cần rich HTML |

Nếu nhiều service cùng nhận một trường đã decode, hãy định nghĩa rõ hợp đồng nội bộ: service nguồn gửi giá trị đã parse theo kiểu nào, encoding nào còn tồn tại và service nhận có phải parse một lớp lồng nhau không. Tránh gửi chuỗi “có lẽ đã decode” mà không có định nghĩa.

## 5. Thứ tự xử lý an toàn

Một pipeline thực tế nên có thứ tự rõ ràng, phù hợp với từng giao thức:

1. **Nhận byte và giới hạn sớm:** giới hạn request/header/body, timeout, số trường và kích thước file trước khi cấp phát không kiểm soát.
2. **Xử lý lớp giao thức:** HTTP framing, transfer/content coding và charset theo cấu hình; từ chối dạng không hỗ trợ hoặc sai chuẩn.
3. **Parse đúng định dạng:** dùng URL, form, JSON, multipart hoặc parser file phù hợp. Không tự tách cú pháp phức tạp bằng regex/substring.
4. **Không decode lặp:** xác định những lớp đã được parser xử lý; không chạy lại decoder cho cùng lớp trên cùng giá trị.
5. **Canonicalize khi cần:** chuẩn hóa Unicode, path hoặc identifier theo quy tắc miền dữ liệu, không thay đổi ngữ nghĩa ngoài hợp đồng.
6. **Validate:** kiểm tra kiểu, schema, allowlist, độ dài, miền giá trị và bất biến nghiệp vụ trên biểu diễn mà ứng dụng sẽ sử dụng.
7. **Authorize:** xác minh actor được phép thao tác trên tài nguyên cụ thể; validation không cấp quyền.
8. **Dùng API an toàn:** prepared statement, path API, argument array, serializer và object có kiểu thay vì nối chuỗi.
9. **Encode ở sink:** khi xuất HTML, JavaScript, URL, JSON hoặc log, xử lý theo đúng ngữ cảnh cuối cùng.

Không chuyển output encoding ngược lên đầu vào để thay thế validation. HTML-encoding một input trước khi lưu có thể tạo ra dữ liệu bị double-encode khi hiển thị hoặc bị decode ở một nơi khác. Lưu dữ liệu theo ngữ nghĩa domain; encode khi đưa vào ngữ cảnh đích.

## 6. Tránh parser differential giữa proxy, framework và service

Double decoding thường xuất hiện cùng parser differential: nhiều thành phần không thống nhất request đã được parse đến mức nào. Ví dụ, proxy giữ nguyên encoded path, router decode một lần, middleware decode thêm, rồi controller nhận giá trị thứ ba. Một tầng có thể áp dụng allowlist trên chuỗi thứ nhất trong khi tầng sau dùng chuỗi khác.

Các biện pháp cần có:

- Ghi rõ trong kiến trúc thành phần nào parse HTTP, URL, form và body; tránh hai thư viện cùng parse một raw field theo cấu hình khác nhau.
- Đồng bộ quy tắc về encoded slash/backslash, duplicate query parameters, malformed percent sequences, charset và JSON duplicate keys.
- Từ chối request sai chuẩn hoặc mơ hồ thay vì để các tầng tự phục hồi theo cách khác nhau.
- Không dùng WAF/gateway validation làm lý do bỏ qua validation ở service tiêu thụ dữ liệu.
- Truyền object/typed value giữa các lớp sau parse, thay vì truyền raw request string xuyên qua nhiều service.
- Khi cần truyền raw bytes để xác minh chữ ký webhook, giữ riêng raw body cho bước signature verification; parse nội dung đúng một lần sau khi xác minh theo giao thức. Không dùng raw body như object đã validate.

Đối với chữ ký, thứ tự có thể phụ thuộc giao thức. Một số webhook yêu cầu xác minh chữ ký trên raw bytes chính xác trước khi JSON parse; không được parse rồi serialize lại và giả định byte kết quả giống nguyên bản. Sau khi chữ ký hợp lệ, payload vẫn cần schema validation, authorization và xử lý an toàn.

## 7. Ví dụ: URL path và kiểm soát file download

Giả sử API cung cấp endpoint tải tệp. Một thiết kế dễ sai là nhận chuỗi path, decode trong middleware, validate, rồi controller decode lần nữa và nối vào thư mục lưu trữ.

Thiết kế an toàn hơn:

1. Router parse URL theo một quy tắc đã cấu hình và cung cấp parameter đã parse.
2. Endpoint chỉ nhận `fileId` theo schema/allowlist, không nhận filesystem path tùy ý.
3. Service tra metadata theo `fileId`, kiểm tra tenant và quyền truy cập.
4. Storage layer lấy object key do server quản lý, resolve theo root cố định và dùng API file an toàn.
5. Response đặt Content-Type/Content-Disposition phù hợp; tên file gốc được xử lý như văn bản không tin cậy và encode theo header/UI context.

Nếu chức năng buộc phải nhận path tương đối, parse và canonicalize đúng một lần theo hợp đồng, từ chối absolute/drive/UNC/device path, kiểm tra containment theo path component, xử lý symlink/TOCTOU và mở đúng đối tượng đã kiểm tra. Không decode percent-encoding thêm sau khi router đã cung cấp component đã parse.

## 8. Ví dụ: JSON có trường chứa dữ liệu lồng nhau

Giả sử API nhận một JSON event có trường `payloadText`. Hợp đồng có thể quy định đây là văn bản thuần; khi đó JSON parser đã xử lý JSON escapes và ứng dụng giữ `payloadText` như string. Không parse hoặc unescape nó thêm.

Nếu một phiên bản API định nghĩa `payloadText` là JSON document được nhúng dưới dạng string, đây là một định dạng lồng nhau có chủ ý. Ứng dụng cần:

- Giới hạn độ dài `payloadText` trước khi parse lần thứ hai.
- Chỉ parse bằng JSON parser chuẩn vì schema field đã định nghĩa nó là JSON text.
- Giới hạn độ sâu, số phần tử và thời gian parse.
- Validate schema/version của tài liệu lồng nhau.
- Không dùng một decoder chung để tự nhận diện xem string nào “trông giống JSON”.

Điểm phân biệt là mỗi lần parse phải tương ứng với một lớp định dạng được hợp đồng khai báo, không phải một nỗ lực làm cho chuỗi trở nên “sạch” hơn.

## 9. Lỗi thường gặp

- Gọi `decodeURIComponent` trên query parameter mà framework đã parse/decode.
- Giải mã URL path bằng form decoder, khiến dấu `+` hoặc separator bị hiểu sai.
- Decode `%25` nhiều lần và làm xuất hiện `%2F`, `%2E` hoặc ký tự cấu trúc sau validation.
- Parse JSON rồi tiếp tục unescape `\\uXXXX` hoặc `\\n` trên từng trường.
- Decode HTML entities ở input dù dữ liệu chỉ là văn bản thuần.
- Dùng một hàm decode tổng quát cho URL, HTML, JSON, Unicode, Base64 và form body.
- Tự động đoán charset hoặc âm thầm thay byte không hợp lệ bằng ký tự thay thế.
- Decode Base64 hoặc giải nén không giới hạn kích thước output, CPU và memory.
- Kiểm tra raw input trước decode nhưng sử dụng decoded value sau đó.
- Dùng WAF hoặc gateway làm nguồn validation duy nhất, trong khi worker/service khác tiếp tục xử lý dữ liệu.
- Ghi log chỉ một dạng đã decode khiến khó điều tra, hoặc ghi raw payload chứa secret và dữ liệu nhạy cảm.

## 10. Logging và khả năng quan sát

Trong điều tra, có thể cần biết request gốc và giá trị sau parse, nhưng log phải được thiết kế để không tạo thêm rủi ro. Không ghi toàn bộ raw body, cookie, token hoặc file chỉ để lưu dấu encoding.

- Ghi request ID, parser/route, media type, charset, kết quả parse và loại lỗi.
- Khi cần phân tích encoding, ghi độ dài, hash hoặc một biểu diễn đã redact; chỉ giữ mẫu dữ liệu tối thiểu khi chính sách cho phép.
- Không log cùng một nội dung ở nhiều tầng với các cách decode khác nhau mà không gắn nhãn rõ; điều đó có thể gây nhầm lẫn trong điều tra.
- Escape CR/LF và ký tự điều khiển theo định dạng log để ngăn log injection.
- Đặt quyền truy cập và thời gian lưu phù hợp; không đưa raw input nhạy cảm sang dashboard hoặc hệ thống bên thứ ba nếu không cần.
- Theo dõi tỷ lệ malformed encoding, decode error, request bị từ chối và khác biệt giữa parser/gateway.

Nếu phát hiện một request có biểu diễn bất thường, hãy giữ bằng chứng theo quy trình incident response đã định nghĩa, với quyền truy cập hạn chế. Không tạo một pipeline tự động decode lặp để “giải mã hết” nội dung đáng ngờ.

## 11. Kiểm thử decode một lần

Kiểm thử cần chứng minh parser xử lý đúng một lớp encoding, các tầng sau không decode lại và mọi quyết định validation sử dụng cùng giá trị cuối cùng.

| Nhóm kiểm thử | Trường hợp cần thử | Kết quả mong đợi |
|---|---|---|
| Percent-encoding | Giá trị thường, encoded character, encoded separator và chuỗi còn `%HH` sau một lần decode | Parser xử lý đúng component; không có decode vòng hai |
| Malformed URL encoding | `%` không đủ byte hex, chuỗi byte không hợp lệ | Từ chối theo chính sách parser; không tự sửa mơ hồ |
| Form semantics | `+`, `%2B`, duplicate key, nhiều field | `+` được hiểu theo form parser; duplicate policy rõ ràng |
| JSON escapes | `\\n`, `\\uXXXX`, dấu nháy và chuỗi còn ký tự backslash | JSON parser xử lý escape đúng một lần; không unescape thủ công |
| Charset | UTF-8 hợp lệ, byte sequence sai, charset không hỗ trợ | Chấp nhận dữ liệu hợp lệ; từ chối encoding sai/không hỗ trợ |
| Unicode normalization | NFC/NFD và ký tự tương đương theo chính sách | Canonicalization nhất quán; không đổi định danh ngoài hợp đồng |
| Nested format | JSON string chứa JSON khi schema có khai báo | Chỉ parse lớp lồng nhau được định nghĩa và có giới hạn |
| Proxy/router/service | Cùng request qua mọi tầng | Mọi tầng nhìn cùng một giá trị đã parse hoặc từ chối nhất quán |
| Output | Giá trị có ký tự đặc biệt được đưa vào HTML/URL/JSON/log | Encode/serialize đúng tại sink; không decode đầu vào để thay thế |
| Resource limit | Body lớn, nhiều trường, nested JSON, Base64/compression expansion | Dừng theo ngân sách trước khi cạn tài nguyên |

Nên có regression test cho các lỗi đã phát hiện. Với URL, kiểm tra cả raw request, giá trị parser trả về và giá trị service thực sự sử dụng. Với webhook có chữ ký, test xác minh chữ ký trên raw bytes theo giao thức rồi mới parse payload. Với các tầng proxy và framework, chạy integration test qua cùng đường truyền production-like thay vì chỉ test hàm decoder độc lập.

## 12. Checklist thiết kế

- [ ] Đã liệt kê mọi lớp encoding trong giao thức và schema của trường.
- [ ] Mỗi lớp encoding có một parser/decoder sở hữu và một boundary rõ ràng.
- [ ] Charset và Content-Encoding được cấu hình rõ; byte sequence sai hoặc không hỗ trợ bị xử lý nhất quán.
- [ ] URL path, query và form body dùng đúng parser/ngữ nghĩa; không dùng chung decoder tùy tiện.
- [ ] JSON parser xử lý JSON escapes; không unescape lại chuỗi sau parse.
- [ ] Trường Base64 hoặc định dạng lồng nhau chỉ được decode/parse khi schema quy định, với giới hạn kích thước và độ sâu.
- [ ] Canonicalization được phân biệt với decoding và chỉ áp dụng theo quy tắc miền dữ liệu.
- [ ] Validation chạy trên đúng biểu diễn mà service sẽ sử dụng; không kiểm tra raw rồi dùng decoded value khác.
- [ ] Proxy, router, framework và worker thống nhất cách xử lý malformed encoding, duplicate field và encoded separator.
- [ ] Dữ liệu nội bộ được truyền dưới dạng typed value/object sau parse, tránh decode lại raw string.
- [ ] Output encoding diễn ra ở sink; không HTML/URL/JSON encode hoặc decode đầu vào để thay thế validation.
- [ ] Có giới hạn body, số trường, độ sâu, kích thước sau decode/giải nén và thời gian xử lý.
- [ ] Log ghi đủ metadata để điều tra nhưng không làm lộ raw payload hoặc secret.
- [ ] Có regression/integration tests xác minh decode đúng một lần qua toàn bộ boundary.

Decode một lần tại boundary giúp mọi lớp trong ứng dụng làm việc với cùng một cách diễn giải dữ liệu. Hãy để parser sở hữu giao thức xử lý đúng lớp encoding, từ chối biểu diễn sai hoặc mơ hồ, canonicalize theo ngữ nghĩa của trường rồi validate trước khi sử dụng. Mỗi lớp định dạng lồng nhau chỉ được parse khi hợp đồng khai báo rõ; output được encode riêng tại sink. Cách phân chia này giảm double decoding, parser differential, path traversal và lỗi injection phát sinh từ việc các thành phần hiểu dữ liệu khác nhau.
