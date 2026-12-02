# Regex length limit: giới hạn độ dài biểu thức chính quy để giảm rủi ro injection và ReDoS

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **regex length limit** là gì, phân biệt giới hạn **độ dài mẫu regex** (*pattern/source length*) với độ dài **chuỗi đầu vào** (*input/haystack length*), số pattern, số lần match và thời gian chạy.
2. Nêu được tại sao một pattern rất ngắn vẫn có thể gây **Regular Expression Denial of Service (ReDoS)**, còn pattern rất dài có thể gây chi phí parse/compile, bộ nhớ và làm phức tạp chính sách.
3. Xác định ranh giới tin cậy khi client, database, webhook hoặc cấu hình tenant có khả năng cung cấp regex source cho một regex engine.
4. Thiết kế và thực hiện giới hạn rõ đơn vị đo (UTF-8 bytes, Unicode code points, JavaScript UTF-16 code units), kiểm trên dữ liệu **sau parse/decoding**, reject giá trị quá dài thay vì truncate.
5. Kết hợp **pattern length**, **input length**, **pattern count**, **compile/match budgets**, giới hạn số kết quả, quota và một engine có đặc tính phức tạp thích hợp.
6. Chọn một phương án ít rủi ro hơn khi nghiệp vụ chỉ cần literal search, exact match, prefix/suffix, enum hoặc những filter có cấu trúc.
7. Hiểu giới hạn của các regex engines trong JavaScript, Python, Java và Go; phân biệt backtracking engine với RE2/linear-time engine và những tính năng không được hỗ trợ.
8. Viết unit/integration tests cho boundary values, Unicode, escaped input, nested quantifiers và timeout/resource isolation mà **không phải chạy payload gây tiêu tốn tài nguyên lớn**.

Bài thuộc chương **Regex và ReDoS** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu các lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Chủ đề trực tiếp là **Regex length limit**: ngăn nguồn không tin cậy cung cấp mẫu regex vượt phạm vi và tài nguyên mà ứng dụng cho phép, đồng thời không nhầm **giới hạn chiều dài** với **chứng minh độ phức tạp an toàn**.

## 1. Một regex là dữ liệu hay là ngôn ngữ lập trình nhỏ?

Regex là một ngôn ngữ mô tả tập chuỗi, với cú pháp như:

~~~regex
^invoice-[0-9]{1,8}$
~~~

Nếu ứng dụng viết mẫu trên như **hằng số trong source code**, nó là một cấu hình do developer kiểm soát. Nếu ứng dụng tạo regex từ input:

~~~javascript
// Nguy hiểm nếu rawPattern đến từ user mà không có policy.
const pattern = new RegExp(rawPattern);
const matches = pattern.test(documentText);
~~~

thì user không chỉ nhập một chuỗi cần tìm. User đang tác động tới **cú pháp của một ngôn ngữ có các operators** như `*`, `+`, `|`, `()`, lookarounds hoặc backreferences, tùy engine.

Không phải regex injection nào cũng dẫn tới ReDoS. Một pattern có thể thay đổi **kết quả tìm kiếm**, làm rộng tập bản ghi, làm lộ dữ liệu ngoài điều kiện dự kiến, tạo lỗi cú pháp hoặc tiêu thụ tài nguyên. **ReDoS** là một nhánh tác động tập trung vào độ phức tạp hoặc tài nguyên xử lý của regex.

### Hai loại đầu vào cần phân biệt

| Đầu vào | Ví dụ | Vai trò |
|---|---|---|
| **Pattern source** | `^invoice-[0-9]{1,8}$` | Ngôn ngữ được regex engine biên dịch/diễn giải |
| **Match input** | `invoice-20261130` | Dữ liệu mà regex engine so khớp |

Một ứng dụng có thể kiểm soát pattern nhưng nhận input từ người dùng; hoặc ngược lại, user chọn pattern còn server cung cấp một corpus rất lớn. Trong cả hai trường hợp, **độ phức tạp match phụ thuộc cả mẫu và dữ liệu**.

## 2. Regex length limit là gì?

**Regex length limit** là quy tắc từ chối một pattern source khi kích thước vượt một ngưỡng do ứng dụng quy định.

Ví dụ chính sách minh họa:

~~~text
Chức năng: search rule dành cho quản trị nội bộ
maxPatternUtf8Bytes = 256
minPatternLength     = 1
allowedFlags         = ["i"] hoặc không flag
maxInputUtf8Bytes    = 8 KiB / record
maxPatternsPerJob    = 10
maxResultsPerQuery   = 100
~~~

Các con số này là **ví dụ để học**, không phải chuẩn an toàn phổ quát. Một chương trình dùng literal search có thể không nên nhận regex source nào; một bộ phân tích log do quản trị viên vận hành có thể cần mẫu dài hơn nhưng chạy dưới một engine và execution budget được thiết kế khác.

Giới hạn có ý nghĩa khi:

1. Được đo bằng **đơn vị cụ thể**, không phải một chữ “length” mơ hồ.
2. Được kiểm **trước khi compile hoặc match**.
3. Được thực thi ở **backend**, không chỉ HTML form hoặc frontend.
4. Áp dụng lại khi đọc pattern từ database, cache, queue hoặc file import.
5. Được kiểm cùng các ràng buộc khác của regex language, input và quyền thực thi.

### Không được nhầm với giới hạn nhập liệu UI

~~~html
<input name="regex" maxlength="256">
~~~

`maxlength` có thể cải thiện trải nghiệm người dùng, nhưng không chặn client gửi HTTP request trực tiếp, upload file hoặc sử dụng API khác. Với hệ thống nhiều service, mọi service **thực thi regex** phải có chính sách rõ về input nó tin cậy.

## 3. Pattern length, input length và execution cost là ba đại lượng khác nhau

| Đại lượng | Cần giới hạn vì | Không chứng minh được |
|---|---|---|
| Pattern length | Chi phí parse/compile, cache, bộ nhớ; giảm bề mặt regex tự do | Pattern ngắn không thể ReDoS |
| Input length | Số ký tự mà engine quét/thử so khớp | Pattern ngắn trên input ngắn luôn đủ nhanh |
| Số pattern/job | Tổng chi phí compile/match lặp lại | Mỗi pattern đều có độ phức tạp thấp |
| Số lần áp dụng | Pattern có thể chạy trên hàng triệu bản ghi | Giới hạn một lần match tự đủ |
| Regex complexity | Lượng backtracking/nondeterminism có thể phát sinh | Chỉ tính bằng số ký tự trong pattern |
| Deadline/CPU budget | Giới hạn tài nguyên của tác vụ | Bất kỳ engine nào cũng có thể bị dừng từ cùng một thread |
| Số kết quả và output size | Chi phí materialize/serialize/transfer matches | Chi phí tìm match luôn nhỏ |

Một phép đo trực quan:

~~~text
Pattern:   ngắn (ví dụ chỉ 8 ký tự)
Input:     vài chục ký tự
Engine:    backtracking
Kết quả:   có thể phải thử rất nhiều nhánh trước khi kết luận fail
~~~

Do đó câu “giới hạn pattern không quá 256 ký tự là đủ chống ReDoS” là **sai về bản chất**. Giới hạn kích thước regex vẫn có giá trị, nhưng phải phối hợp **kiểm pattern/engine** và giới hạn input/tác vụ.

## 4. ReDoS xuất hiện như thế nào trong backtracking engine?

Một regex engine kiểu backtracking có thể thử nhiều cách phân chia cùng một đoạn input giữa các nhóm và quantifiers. Nếu một pattern có **nhiều cách phân tích gần tương đương**, cuối cùng lại thất bại gần cuối chuỗi, số bước thử có thể tăng mạnh theo input length.

Ví dụ kinh điển để phân tích (không chạy trên input lớn):

~~~regex
^(a+)+$
~~~

Mẫu này chỉ có vài ký tự nhưng gồm `a+` nằm trong nhóm lại được lặp bằng `+`. Với input dạng nhiều chữ `a` rồi kết thúc bởi ký tự **không khớp**, engine backtracking có thể phải thử rất nhiều cách phân đoạn các chữ `a`.

~~~text
Input hợp lệ: "aaaa"
Input gần khớp nhưng thất bại: "aaaa!"
Pattern: ^(a+)+$
~~~

Tùy engine và tối ưu hóa, thời gian tăng có thể mang đặc tính **exponential backtracking** đối với một họ input nhất định. Không nên suy ra thời gian chính xác từ độ dài source.

### Cách suy luận

~~~mermaid
flowchart TD
  A["Regex pattern + input"] --> B["Regex engine"]
  B --> C{"Có nhiều cách phân chia/retry?"}
  C -->|Ít/giới hạn rõ| D["Chi phí có thể dự đoán hơn"]
  C -->|Nhiều đường backtrack| E["Thử các phân đoạn khác nhau"]
  E --> F{"Thành công?"}
  F -->|Có| G["Kết quả"]
  F -->|Không| H["Lui lại, chọn nhánh khác"]
  H --> E
~~~

Đây là minh họa khái niệm, không phải thuật toán của mọi regex engine. Go `regexp` với thiết kế RE2-style chẳng hạn có cách xử lý khác các engine backtracking truyền thống. Một số engine còn có tối ưu hóa đặc biệt khiến một mẫu lý thuyết xấu chạy nhanh ở một phiên bản cụ thể; không dựa vào điều đó làm **chính sách an toàn tổng quát**.

## 5. Hai kiểu rủi ro: pattern dài và pattern ngắn nhưng xấu

### Pattern rất dài

~~~text
User gửi một regex source dài hàng trăm nghìn ký tự
  -> API nhận và serialize
  -> parser/tokenizer xử lý
  -> regex engine compile
  -> lưu cache
  -> worker đánh giá trên tập dữ liệu
~~~

Rủi ro gồm dung lượng request, thời gian compile, cấu trúc AST/program lớn, memory pressure, cache churn và số lượng pattern được giữ đồng thời. Giới hạn source length **trực tiếp giảm** các khả năng này.

### Pattern rất ngắn nhưng có nhiều nhánh

~~~regex
^(a+)+$
~~~

Như mục trước, một mẫu ngắn có thể gây thời gian match tăng mạnh trên input phù hợp với dạng thất bại gần cuối. Giới hạn 128 hoặc 256 ký tự không loại mẫu này.

### Kết luận kỹ thuật

**Giới hạn độ dài là một thành phần của resource budget**, không phải một regex safety classifier. Nếu ứng dụng cho phép các tính năng backtracking phức tạp, cần thêm phân tích regex syntax/AST, engine có bảo đảm thời gian phù hợp, input cap hoặc process isolation/deadline.

## 6. Kẻ tấn công kiểm soát gì?

| Trường hợp | Pattern ai kiểm soát? | Match input ai kiểm soát? | Điểm có thể bị lạm dụng |
|---|---|---|---|
| Public search hỗ trợ regex | Người dùng truy cập API | Dữ liệu hệ thống | Query làm chậm service |
| Log viewer | Quản trị/user có quyền tìm kiếm | Log từ request/third party | Pattern hoặc log input gây chậm |
| Validation của username | Developer hardcode regex | User kiểm soát username | ReDoS trên regex cố định có độ phức tạp xấu |
| Tenant-defined alert rules | Chủ tenant cấu hình regex | Event từ webhook/queue | Một rule làm nghẽn job cho nhiều tenant |
| WAF/custom filters | Quản trị cấu hình pattern | Request do attacker gửi | Attacker điều khiển input để tối đa hóa cost |
| Database regex query | Client truyền pattern/operands | DB records | Query chậm, excessive scan hoặc injection vào query logic |
| Text editor highlight | User chọn pattern | File/document | Block browser main thread |
| Batch import/CSV | Pattern trong file import | Nhiều dòng nội dung | Compile/match lặp lại và resource exhaustion |

Ngay cả khi regex do **người dùng được xác thực** tạo, họ vẫn không nên mặc nhiên có quyền dùng bất kỳ tính năng regex hay tiêu tốn CPU không giới hạn. **Authentication không phải resource authorization.**

### Source-to-sink

~~~text
HTTP/JSON/form/query/file
  -> parse + decode
  -> pattern policy: type, length, flags, engine
  -> compile
  -> execute on bounded inputs
  -> collect bounded results
  -> response/caching/logging
~~~

Nếu pattern được lưu rồi chạy bởi background worker, mọi bước từ **compile trở đi** phải áp dụng chính sách nhất quán kể cả khi input đến từ database.

## 7. Thiết kế chính sách theo nhu cầu nghiệp vụ

Không cần regex nếu chức năng chỉ là:

- **Exact match:** so sánh `value === key` hoặc index lookup.
- **Contains:** tìm literal substring như `text.includes(query)`.
- **Prefix/suffix:** `startsWith`/`endsWith`.
- **Enum:** tra từ một danh sách giá trị hợp lệ.
- **Structured query:** field, operator và value trong một AST do server cho phép.

Regex nên là **khả năng được cấp phép có chủ đích**, không phải phương án mặc định cho mọi ô tìm kiếm.

### Ví dụ public search: literal thay vì new RegExp

~~~javascript
function searchLiteral(records, rawQuery) {
  if (
    typeof rawQuery !== "string" ||
    rawQuery.length === 0 ||
    rawQuery.length > 100
  ) {
    throw new TypeError("Invalid search query");
  }

  const query = rawQuery.toLocaleLowerCase();

  // records đã phải được giới hạn phạm vi, quyền và tổng số bản ghi.
  return records
    .filter((record) =>
      record.title.toLocaleLowerCase().includes(query)
    )
    .slice(0, 100);
}
~~~

Đoạn mã này không cho query tác động tới regex grammar. Nó vẫn cần giới hạn tập dữ liệu và CPU/DB query cost khi có nhiều records. `toLocaleLowerCase` có đặc tính Unicode/locale; ứng dụng production phải chọn collation/case matching nhất quán với tìm kiếm thực tế.

### Nếu UI cần “wildcard” nhẹ

Ví dụ sản phẩm chỉ hỗ trợ `*` trong một bộ lọc, đừng lập tức chuyển user string thành regex tùy ý. Có thể định nghĩa một **DSL nhỏ với grammar rõ**, giới hạn số wildcard rồi chuyển thành AST hoặc thuật toán có kiểm soát; nếu biên dịch sang regex, phải escape literal phần còn lại và giới hạn độ phức tạp.

## 8. Chọn đơn vị đo độ dài chính xác

“256 ký tự” có thể có nhiều nghĩa:

| Đơn vị | Ví dụ API | Ý nghĩa |
|---|---|---|
| UTF-8 bytes | `Buffer.byteLength(s, "utf8")` | Chi phí bytes khi truyền/lưu dạng UTF-8 |
| UTF-16 code units | `s.length` trong JavaScript | Phần tử code unit; supplementary characters thường chiếm 2 |
| Unicode code points | `Array.from(s).length` trong JS, `len(s)` trong Python 3 thường biểu diễn số code points | Đếm scalar/code points, không đồng nghĩa số grapheme |
| Grapheme clusters | Unicode grapheme segmentation | Đơn vị mà người dùng thường cảm nhận là “một ký tự” |
| Regex tokens/AST nodes | Bộ parser regex chuyên dụng | Gần cú pháp hơn, nhưng cần giới hạn tài nguyên khi parse |

Ví dụ:

~~~javascript
const pattern = "a🧩";
console.log(pattern.length);             // 3 UTF-16 code units
console.log(Array.from(pattern).length); // 2 code points
console.log(Buffer.byteLength(pattern, "utf8")); // 5 bytes
~~~

Đối với một API gửi JSON qua UTF-8 và cần quản lý tài nguyên, **giới hạn UTF-8 bytes** là một lựa chọn dễ đo và ghi rõ. Có thể kết hợp **code-unit limit** khi regex engine dùng JavaScript strings. Dù chọn đơn vị nào, hãy dùng một định nghĩa nhất quán tại nơi kiểm, nơi lưu và nơi thực thi.

### Không dùng “số ký tự người nhìn thấy” để suy chi phí compiler

Một grapheme có thể gồm base code point và nhiều combining marks. Cũng có emoji sequence gồm nhiều code points. Kích thước text được nhìn như một ký tự **không đại diện** cho số bytes hay tokens mà regex engine phải xử lý.

## 9. Parse/decoding trước rồi mới kiểm pattern source

Input có thể đi qua:

~~~text
Raw HTTP bytes
  -> JSON parser / URL form parser
  -> string giá trị
  -> optional normalization theo contract
  -> regex source length + grammar policy
  -> compile
~~~

Ví dụ cùng một ký tự có nhiều dạng biểu diễn:

| Trên đường truyền | Sau tầng xử lý tương ứng |
|---|---|
| JSON `"a\\u002b"` | Chuỗi `a+` nếu JSON parser đọc escape |
| URL `pattern=a%2B` | `a+` nếu URL-decoded |
| URL `pattern=a%252B` | `a%2B` sau một lần decode |
| Literal `a\\+` | Có thể chứa backslash và dấu `+`, tùy nguồn đã parse |
| Raw text `a+` | Có regex quantifier nếu compile trực tiếp |

Không kiểm length trên **raw URL-encoded text** rồi decode nhiều lần ngoài ý định sau validation. Cũng không mặc định chuỗi `%2B` là toán tử regex nếu nó vẫn là ba ký tự printable và chưa decode.

**Quy tắc:** xác định rõ điểm sau cùng mà dữ liệu còn bị chuyển đổi thành regex source, và áp dụng **cùng schema/length checks tại điểm đó trước khi compile**. Không tự decode lần thứ hai hoặc áp dụng transform sau validation mà không validate lại.

## 10. Reject, không truncate một regex quá dài

Giả sử policy giới hạn tối đa 256 UTF-8 bytes:

~~~javascript
// Không nên: cắt mất phần cuối một biểu thức regex.
const partialPattern = rawPattern.slice(0, 256);
const regex = new RegExp(partialPattern);
~~~

Các lý do không nên truncate:

1. Có thể cắt giữa `(`, `[`, escape sequence hoặc quantifier khiến regex **không còn hợp lệ**.
2. Có thể bỏ anchors `$` hoặc các điều kiện cuối, **làm rộng** tập dữ liệu được match.
3. Có thể thay đổi logic quyền lọc dữ liệu hoặc cho kết quả sai nghiệp vụ.
4. Có thể cắt giữa UTF-16 surrogate pairs hoặc Unicode grapheme.
5. Gây khác biệt giữa pattern được người dùng ký/xác nhận, pattern lưu và pattern thực thi.
6. Không bảo đảm phần prefix sau truncate không chứa một cấu trúc regex có độ phức tạp xấu.

Hướng đúng:

~~~text
patternBytes > configuredLimit
  -> validation error
  -> không compile
  -> không lưu như rule hợp lệ
  -> không chạy trên dữ liệu thật
~~~

Với API, lỗi có thể là `400 Bad Request` hoặc `422 Unprocessable Content` tùy hợp đồng. Không trả lại nguyên pattern chứa dữ liệu nhạy cảm trong lỗi và không biến lỗi thành bước ép kiểu/truncate ngầm.

## 11. Không xem length limit là “safe regex detector”

Một hệ thống có thể đặt hai giới hạn:

~~~text
patternUtf8Bytes <= 256
inputUtf8Bytes   <= 8192
~~~

Đây là **hai giới hạn tài nguyên**, không chứng minh backtracking engine luôn hoàn thành trong thời gian có thể dự đoán. Trên một số backtracking patterns, một input dài tương đối ngắn vẫn gây chi phí đáng kể; việc tăng giới hạn từ 8 KiB lên nhiều MiB có thể làm vấn đề trầm trọng hơn rất nhanh.

Không thể suy ra độ phức tạp chỉ bằng quy tắc:

~~~text
Pattern càng ngắn => càng an toàn
Input càng ngắn   => luôn chạy nhanh
Pattern không có 2 quantifiers liền nhau => an toàn
~~~

Những heuristic này không thay được **hiểu engine, phân tích cấu trúc, thử nghiệm giới hạn và isolation**.

## 12. Node.js: validator giới hạn pattern trước khi compile

Ví dụ backend Node.js nhận pattern source do user cấu hình. **Hàm này chỉ bảo vệ type/length và một số flags**, không tự chứng minh pattern có độ phức tạp an toàn:

~~~javascript
import { Buffer } from "node:buffer";

const MAX_PATTERN_UTF8_BYTES = 256;
const MAX_PATTERN_CODE_UNITS = 256;

function parseRegexDefinition(raw) {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new TypeError("Expected regex definition object");
  }

  const keys = Object.keys(raw);
  if (
    keys.length !== 2 ||
    !keys.includes("source") ||
    !keys.includes("flags")
  ) {
    throw new TypeError("Unexpected regex definition fields");
  }

  if (typeof raw.source !== "string") {
    throw new TypeError("Regex source must be a string");
  }
  if (typeof raw.flags !== "string") {
    throw new TypeError("Regex flags must be a string");
  }

  // Contract: chỉ cho phép không flag hoặc ignore-case.
  if (raw.flags !== "" && raw.flags !== "i") {
    throw new TypeError("Unsupported regex flags");
  }

  if (
    raw.source.length === 0 ||
    raw.source.length > MAX_PATTERN_CODE_UNITS ||
    Buffer.byteLength(raw.source, "utf8") >
      MAX_PATTERN_UTF8_BYTES
  ) {
    throw new RangeError("Regex source length outside policy");
  }

  return {
    source: raw.source,
    flags: raw.flags
  };
}
~~~

Điểm quan trọng:

1. `source` phải là string thực, không âm thầm `String(raw.source)` với object hoặc array.
2. `flags` là **exact enum**, không cho `g`, `y` hay flags khác khi business không cần.
3. Kiểm cả `length` (UTF-16 code units) và UTF-8 bytes để tránh nhầm lẫn giữa string size và wire/storage budget.
4. Không `slice` hoặc truncate source.
5. Không có lệnh `new RegExp(raw.source)` trong validator; compile chỉ diễn ra **sau** khi qua các bước policy khác.
6. Với một production API, cần bổ sung **request body limit**, authentication, rate limit, pattern count limit và field-specific authorization.

### Tại sao kiểm cả hai đơn vị?

Giới hạn bytes có thể ràng buộc một mẫu chứa nhiều Unicode characters; giới hạn code units ràng buộc trực tiếp số đơn vị chuỗi mà JavaScript regex engine nhận. Một triển khai chỉ cần một đơn vị cũng có thể hợp lý nếu đã thống nhất, nhưng **đừng gọi cả hai là “256 ký tự” mà không định nghĩa**.

## 13. Node.js: không dùng backtracking engine tùy tiện cho regex user-controlled

Một code path rủi ro:

~~~javascript
// SAI nếu source do user quyết định và không có chính sách.
function applyUntrustedPattern(source, input) {
  const regex = new RegExp(source);
  return regex.test(input);
}
~~~

Ngay cả sau khi thêm `parseRegexDefinition`, pattern ngắn kiểu `^(a+)+$` vẫn được phép về chiều dài. Nếu ứng dụng sử dụng **JavaScript RegExp engine** có backtracking, việc đặt pattern/input length caps giúp giảm tài nguyên nhưng **chưa loại ReDoS**.

Nếu bài toán cho phép một **subset regex với đặc tính thời gian thực thi được kiểm soát**, có thể lựa chọn một engine kiểu **RE2**. RE2 tránh backtracking theo kiểu bùng nổ thời gian và không hỗ trợ một số tính năng như backreferences/lookarounds theo cách regex engines khác làm.

Ví dụ Node.js khi dự án đã cài một thư viện `re2` phù hợp:

~~~javascript
import RE2 from "re2";

function compileRuleWithRe2(rawDefinition) {
  const definition = parseRegexDefinition(rawDefinition);

  try {
    // Library cung cấp constructor tương tự RegExp.
    return new RE2(definition.source, definition.flags);
  } catch {
    throw new TypeError("Invalid or unsupported regex");
  }
}

function matchesApprovedRule(rule, rawText) {
  if (typeof rawText !== "string") {
    throw new TypeError("Text must be a string");
  }
  if (Buffer.byteLength(rawText, "utf8") > 8192) {
    throw new RangeError("Match input too long");
  }

  return rule.test(rawText);
}
~~~

`re2` ở đây là **thư viện phụ thuộc được cài và version-pinned**, không phải module tích hợp sẵn của Node.js. Việc chọn RE2 thay đổi tập regex features và có thể thay đổi semantics so với JavaScript `RegExp`. Cần kiểm tài liệu/phiên bản thư viện, syntax được hỗ trợ và dữ liệu Unicode trong sản phẩm.

**Linear-time style guarantee không có nghĩa “chi phí bằng 0”.** Với mẫu và input đủ lớn, vẫn cần giới hạn bytes, bộ nhớ, số lần match, tổng records, concurrency và deadline của request/job.

### Không âm thầm fallback sang RegExp

~~~javascript
// SAI về bảo mật khi RE2 từ chối một pattern.
try {
  return new RE2(source);
} catch {
  return new RegExp(source);
}
~~~

Nhánh fallback có thể đưa **chính pattern bị engine an toàn hơn từ chối** vào backtracking engine, làm vô hiệu hóa mục tiêu. Khi pattern không thuộc subset hỗ trợ, hãy **trả lỗi rõ ràng**, không tự mở quyền sử dụng engine mạnh hơn.

## 14. Giới hạn flags và state của regex cũng quan trọng

Trong JavaScript, các flags ảnh hưởng matching semantics:

| Flag | Tác dụng chính | Điều cần cân nhắc |
|---|---|---|
| `i` | Case-insensitive | Case-folding/Unicode behavior, kết quả lọc |
| `g` | Global matching | Có `lastIndex` state khi tái sử dụng `RegExp` với `test`/`exec` |
| `y` | Sticky matching | Cũng thay đổi cách `lastIndex` được sử dụng |
| `m` | Multiline anchors | `^`/`$` có thể match nhiều vị trí dòng |
| `s` | Dot matches newline | Làm tăng vùng mà `.` có thể match |
| `u`/`v` | Unicode-aware modes và cú pháp Unicode sets | Compatibility/syntax thay đổi theo engine |
| `d` | Match indices | Tăng dữ liệu kết quả được tạo |

Các flags được hỗ trợ và chi tiết ngữ nghĩa tùy runtime/engine. Nếu UI chỉ cần “không phân biệt hoa thường”, **allow `i` hoặc empty** sẽ dễ kiểm soát hơn nhận bất kỳ chuỗi flags.

### Lưu ý về `g` và tái sử dụng object

~~~javascript
const regex = /a/g;

console.log(regex.test("a")); // true; lastIndex thay đổi
console.log(regex.test("a")); // false trên cùng object
~~~

Đây là **stateful behavior**, không phải ReDoS trực tiếp, nhưng có thể làm bộ lọc/rules chạy không nhất quán nếu object regex được share giữa requests. Nếu không cần global state, không bật `g`. Với global matching, quản lý `lastIndex` hoặc tạo instance/iteration phù hợp và giới hạn số match.

## 15. Giới hạn input length tại match boundary

Giới hạn regex source **không** thay giới hạn văn bản mà nó chạy trên. Một job có thể lấy input từ database, log hay tài liệu rất lớn dù pattern chỉ dài 20 bytes.

~~~javascript
const MAX_MATCH_INPUT_UTF8_BYTES = 8192;

function validateMatchInput(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Expected match input string");
  }
  if (
    Buffer.byteLength(raw, "utf8") >
    MAX_MATCH_INPUT_UTF8_BYTES
  ) {
    throw new RangeError("Match input too long");
  }
  return raw;
}
~~~

### Tại sao không chỉ cắt input?

Trong một số nghiệp vụ, cắt input làm sai kết quả match:

- Mẫu được anchor bằng `$` sẽ nhận **điểm cuối mới** không phải cuối văn bản gốc.
- Một cảnh báo log có thể bỏ lỡ dấu hiệu quan trọng nằm ở cuối message.
- Một filter phân quyền nếu áp dụng trên dữ liệu bị cắt có thể cho kết quả khác toàn bộ record.

Với dữ liệu vượt giới hạn, cần lựa chọn rõ:

1. **Reject** nếu contract yêu cầu match trên toàn bộ nội dung.
2. **Không chạy rule và báo “không thể đánh giá”** nếu hệ thống cho phép trạng thái riêng, không đồng nhất với “rule không khớp”.
3. **Streaming/chunking** chỉ nếu ngữ nghĩa pattern cho phép và thuật toán được thiết kế cho trạng thái xuyên chunk; không tự chia một regex có anchors/lookarounds thành nhiều đoạn rồi giả định kết quả tương đương.
4. **Xử lý offline/quota riêng** cho dữ liệu lớn với engine và execution budget phù hợp.

Đặc biệt trong rule-based authorization hoặc fraud detection, lỗi vì vượt budget **không nên bị âm thầm diễn giải là allow**.

## 16. Giới hạn count: một pattern nhỏ có thể chạy hàng triệu lần

Một alert rule có thể được áp dụng cho 500.000 events. Kể cả mỗi lần match tốn ít CPU, tổng chi phí:

~~~text
TotalCost ≈ NumPatterns × NumInputs × AverageMatchCost
          + CompilationCost + MaterializationCost
~~~

Công thức này là **mô hình ngân sách gần đúng**, không phải đo chính xác cho mọi engine.

Các giới hạn cần xem xét:

- `maxPatternsPerTenant` hoặc `maxPatternsPerJob`.
- `maxRulesEvaluatedPerEvent`.
- `maxInputBytesPerEvent`.
- `maxTotalInputBytesPerJob`.
- `maxMatchResultsPerRule`.
- `maxRecordsScannedPerRequest`.
- `maxCompilesPerMinute`.
- `maxConcurrentRegexJobs`.
- CPU budget và deadline toàn tác vụ.

### Một pattern dài không phải rủi ro duy nhất

100 patterns dài 20 bytes có thể gây tải lớn hơn một pattern dài 200 bytes nếu mỗi pattern được chạy hàng triệu lần. Tập giới hạn cần được đo bằng **tổng công việc**, không chỉ size của một chuỗi.

## 17. Giới hạn số match và output size

Với regex có global matching, user có thể yêu cầu nhiều kết quả trên một tài liệu:

~~~javascript
// Không nên nếu rawText rất lớn hoặc số matches không giới hạn.
const allMatches = [...rawText.matchAll(regex)];
~~~

Các nguy cơ:

1. Dùng bộ nhớ để materialize toàn bộ matches.
2. Tạo quá nhiều indices/groups/capture strings.
3. Serialize JSON response khổng lồ.
4. Tạo quá nhiều DOM highlights hoặc log lines.

Hướng thực thi:

~~~javascript
function collectAtMost(iterator, limit) {
  if (
    !Number.isSafeInteger(limit) ||
    limit < 1 ||
    limit > 100
  ) {
    throw new RangeError("Invalid result limit");
  }

  const collected = [];
  for (const match of iterator) {
    collected.push(match);
    if (collected.length >= limit) break;
  }
  return collected;
}
~~~

Hàm này giới hạn **số kết quả lưu lại**, không giới hạn thời gian engine tìm **một match tiếp theo**. Nếu engine mắc kẹt trong một lần match, iterator vẫn có thể giữ CPU. Cần bổ sung **match execution budget hoặc engine phù hợp**.

Ngoài ra, pattern match chuỗi rỗng có thể tạo nhiều vị trí kết quả. Các API `matchAll` chuẩn thường có logic tiến vị trí đối với zero-length matches; nếu tự viết vòng lặp `exec`, cần xử lý zero-length/Unicode position đúng, tránh loop không tiến.

## 18. Chọn engine: backtracking và RE2-style

| Engine/môi trường | Đặc điểm khái quát | Hệ quả đối với regex length limit |
|---|---|---|
| JavaScript `RegExp` (các engines thông thường) | Có khả năng backtracking với một số constructs | Pattern limit không loại ReDoS; cần input limits và phân tích/engine khác |
| Python `re` | Backtracking NFA với nhiều tính năng | Pattern rất ngắn vẫn có thể chi phí lớn |
| Java `java.util.regex.Pattern` | Backtracking; nhiều constructs biểu đạt | Không có một built-in universal match timeout an toàn cho mọi pattern |
| Go `regexp` | Dựa trên thiết kế RE2 với đặc tính thời gian tuyến tính theo input length cho fixed regex trong giới hạn thuật toán | Vẫn cần pattern size, memory, compile và total-work limits |
| Google RE2 hoặc binding RE2 | Tránh exponential backtracking, tập cú pháp hạn chế | Cần xem limits, tính năng bị loại và semantic compatibility |
| Database regex engine | Phụ thuộc sản phẩm/version và thực thi query | Cần query planning, index, input/regex policy và resource quotas riêng |

“Tuyến tính theo input length” ở đây là một nhận định **có điều kiện với engine, mẫu và thuật toán**. Chi phí có thể phụ thuộc pattern size và trạng thái cần duy trì; không nói rằng một regex dài tùy ý trên input dài tùy ý luôn rẻ.

### Trade-off thực tế

- Chọn engine có giới hạn complexity rõ giúp giảm nguy cơ worst-case match.
- Một số expressions của backtracking regex như backreferences/lookarounds có thể **không tương thích** với RE2.
- Không nên giữ một “compatibility fallback” sang engine backtracking chỉ vì người dùng muốn một tính năng không hỗ trợ.
- Nếu business thật sự yêu cầu regex nâng cao, cần vùng xử lý **isolated worker/process** với quota và deadline, không chạy trên event loop điều khiển API chính.

## 19. Không tự coi timeout bằng Promise.race là bảo vệ CPU

Trong JavaScript:

~~~javascript
// SAI về đảm bảo preemption đối với regex sync trên main thread.
await Promise.race([
  Promise.resolve().then(() => regex.test(rawText)),
  timeoutPromise
]);
~~~

`RegExp.prototype.test` là thao tác **đồng bộ** khi chạy trong JavaScript thread. Nếu nó chiếm CPU lâu, event loop có thể không có cơ hội chạy callback của timer đúng hạn. `Promise.race` **không thể ép dừng** một phép regex đồng bộ đang chạy trong cùng thread.

Giải pháp hợp lý hơn:

1. Tránh regex không tin cậy, ưu tiên literal search/DSL/RE2.
2. Đặt input length và total-work budget trước khi gọi engine.
3. Nếu buộc dùng engine backtracking trên pattern do người dùng ảnh hưởng, **isolate ở worker hoặc process** có thể bị terminate từ bên ngoài, với memory/CPU constraints và deadline ở cấp điều phối.
4. Kiểm rằng cơ chế terminate hoạt động trong runtime thực; JavaScript worker threads cũng chia sẻ process resources ở một số khía cạnh, nên process isolation hoặc container/cgroup có thể cần thiết cho mức bảo đảm cao hơn.
5. Fail closed khi task vượt budget, không mặc định trả `false` hoặc `allow`.

### Python và Java cũng có giới hạn của timeout tại cùng thread

Trong Python `re` chuẩn không có tham số timeout phổ quát cho `re.search`. Trong Java `java.util.regex` không cung cấp một cơ chế hard timeout tích hợp cho mọi lần match. Một `Future.get(timeout)` hoặc `Thread.interrupt()` không tự đảm bảo mọi regex computation dừng ngay. Khi cần **preemption thật sự**, ưu tiên engine phù hợp hoặc worker/process có thể hủy từ bên ngoài.

## 20. Phân tích cấu trúc pattern trước khi compile

Đối với regex do user cung cấp, pattern size cap có thể kết hợp **regex parser/AST analysis** để hạn chế các constructs:

- Các quantifiers lồng nhau hoặc các đường lặp có chồng lấn.
- Alternations có các tiền tố chồng lấn với repeated paths.
- Backreferences hoặc lookarounds phức tạp nếu engine/policy không cho phép.
- Quantifier bounds rất lớn, ví dụ `{1,1000000}` dù source ngắn.
- Capture groups quá nhiều, dễ tăng allocations/processing cost.
- Unicode character classes/properties nếu chúng làm policy quá rộng.
- Các constructs bị engine subset từ chối.

**Không nên tự viết một vài regex khác để “nhận diện regex nguy hiểm” rồi coi là chứng minh an toàn.** Việc phân tích regex grammar có thể phức tạp, khác engine/version, và một pattern trông đơn giản vẫn có hành vi bất ngờ khi ghép với input, flags hoặc bước tiền xử lý.

Một **regex safety linter** có thể là tín hiệu và lớp kiểm tra hữu ích, nhưng **không thay cho giới hạn tài nguyên và engine phù hợp**.

### AST parser cũng cần giới hạn

Không parse một regex source nhiều megabytes chỉ để phân tích xem nó có dài quá không. Hãy kiểm **byte/code-unit caps trước**, rồi mới gọi regex parser/AST analyzer. Phần phân tích cũng cần ngân sách time/memory.

## 21. Quantifier bounds và chiều dài pattern có quan hệ ngược trực giác

Hai regex:

~~~regex
a{2}
a{2000000}
~~~

có source length chênh lệch rất nhỏ, nhưng semantic repetition bound rất khác. Cách engine xử lý có thể biên dịch ra states/operations khác nhau; tùy implementation, bound lớn có thể làm compile tốn tài nguyên, bị từ chối, hoặc gây tác động lúc match.

Vì vậy, nếu nghiệp vụ chỉ cho phép một số lần lặp, nên kiểm:

~~~text
maxQuantifierUpperBound
maxNestingDepth
maxCaptureGroups
maxAlternatives
maxProgramSize
~~~

**Chính sách chuẩn:** nếu UI chỉ muốn lọc mã số có 1–8 chữ số, pattern phải được **server hardcode** hoặc xây từ schema, thay vì cho user chọn `{1,100000000}`.

## 22. Giới hạn query riêng khi regex chạy trong database

Một API có thể dùng một database hỗ trợ truy vấn regex:

~~~javascript
// Mẫu minh họa rủi ro: raw input điều khiển regex query.
const docs = await collection
  .find({ title: { $regex: userPattern } })
  .toArray();
~~~

Rủi ro ở đây gồm:

1. Regex source do client điều khiển.
2. DB engine/version và regex grammar có thể khác JavaScript.
3. Query có thể không dùng index hiệu quả hoặc phải quét nhiều records.
4. API materialize toàn bộ kết quả qua `toArray()` không có limit.
5. Một rule của một tenant có thể tiêu tốn database resources dùng chung.
6. Nếu truyền nguyên request object vào query, còn có thể phát sinh **NoSQL operator injection** ngoài vấn đề regex complexity.

Nếu chỉ cần exact title hoặc prefix search, sử dụng query/index phù hợp thay vì raw `$regex`. Nếu nghiệp vụ hỗ trợ regex search, cần:

- Schema/length/regex grammar validation **đúng với database engine**.
- Authorization và tenant scope bắt buộc trước khi query.
- Query limit/pagination, maxTimeMS hoặc cơ chế deadline do DB hỗ trợ.
- Resource planning, index strategy và query instrumentation.
- Giới hạn concurrency, rows scanned, response size và tổng cost.

Một regex “an toàn” đối với JavaScript hay RE2 không tự chứng minh **query plan của database** an toàn; semantics và tài nguyên cần đánh giá ở từng hệ thống.

## 23. Python: regex source length limit và compile policy

Trong Python, `re` cung cấp cú pháp regex phong phú và có thể xảy ra backtracking tốn thời gian. Một code path dùng `re.compile` với raw pattern từ user cần kiểm:

~~~python
import re

MAX_PATTERN_UTF8_BYTES = 256
MAX_INPUT_UTF8_BYTES = 8192


def parse_pattern_source(raw):
    if not isinstance(raw, str):
        raise TypeError("Pattern must be a string")

    if len(raw) == 0:
        raise ValueError("Pattern must not be empty")

    try:
        size = len(raw.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("Pattern contains invalid Unicode data") from None

    if size > MAX_PATTERN_UTF8_BYTES:
        raise ValueError("Pattern exceeds UTF-8 byte budget")

    return raw


def check_match_input(raw):
    if not isinstance(raw, str):
        raise TypeError("Match input must be a string")

    try:
        size = len(raw.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("Invalid Unicode input") from None

    if size > MAX_INPUT_UTF8_BYTES:
        raise ValueError("Match input exceeds byte budget")

    return raw
~~~

Ở Python 3, `len(str)` thường phản ánh số Unicode code points trong chuỗi, trong khi `len(str.encode("utf-8"))` tính byte length. Dữ liệu chứa **unpaired surrogate** có thể gây lỗi UTF-8 encoding; ví dụ xử lý rõ thay vì để exception bất ngờ.

**Lưu ý:** `parse_pattern_source` chưa được phép compile arbitrary pattern trên một service public chỉ vì nó dưới 256 bytes. Nó mới giải quyết **length policy**. Phần cần thêm có thể là một RE2-compatible engine, một regex grammar subset và execution isolation/quota.

### Python `re` cho trusted patterns

Nếu pattern do code quyết định, ta vẫn có thể sử dụng `re`:

~~~python
REPORT_ID_RE = re.compile(r"\A[A-Za-z0-9_-]{1,48}\Z")


def valid_report_id(raw):
    if not isinstance(raw, str):
        return False
    if len(raw) > 48:
        return False

    # Regex ở đây là hằng số do ứng dụng kiểm soát.
    return REPORT_ID_RE.fullmatch(raw) is not None
~~~

Pattern cố định có scope hẹp; input bị giới hạn 48 ký tự và grammar không có nested quantifiers gây vấn đề rõ ràng. Nhưng ngay cả pattern hardcoded khác cũng có thể bị ReDoS nếu viết kém và match trên dữ liệu tùy ý. **Tính trusted của source không chứng minh tự động complexity thấp.**

## 24. Python: literal search và re.escape

Nếu người dùng chỉ nhập một cụm từ cần tìm, dùng:

~~~python
def contains_literal(text, query):
    if not isinstance(text, str) or not isinstance(query, str):
        raise TypeError("Both values must be strings")

    if not 1 <= len(query.encode("utf-8")) <= 256:
        raise ValueError("Query length outside policy")

    if len(text.encode("utf-8")) > 8192:
        raise ValueError("Text length outside policy")

    return query in text
~~~

Nếu hệ thống có một lý do cụ thể để sử dụng regex cho literal search, `re.escape(query)` giúp biểu diễn các ký tự đặc biệt như dữ liệu:

~~~python
def regex_contains_literal(text, query):
    if not isinstance(query, str) or not query:
        raise ValueError("Invalid literal query")

    if len(query.encode("utf-8")) > 256:
        raise ValueError("Literal query exceeds policy")

    if not isinstance(text, str) or len(text.encode("utf-8")) > 8192:
        raise ValueError("Text outside policy")

    pattern = re.compile(re.escape(query))
    return pattern.search(text) is not None
~~~

Ví dụ:

~~~text
User nhập: a+b
Literal intent: tìm đúng chuỗi "a+b"
Nếu không escape: a+b là regex và có ý nghĩa lặp a
Nếu dùng re.escape: các ký tự đặc biệt của regex được xem là literal
~~~

`re.escape` chỉ có mục tiêu **escape literal string cho regex grammar của Python**. Nó không thay cho HTML encoding, SQL parameterization, shell quoting hoặc URL validation. Nếu literal substring search đã đáp ứng nghiệp vụ, `query in text` còn ít bề mặt và dễ hiểu hơn.

## 25. Java: giới hạn độ dài cho Pattern.compile và tránh phụ thuộc thread timeout

Trong Java, `Pattern.compile` nhận string regex. Ví dụ policy kiểm độ dài bytes/UTF-16 và áp dụng cho **patterns do ứng dụng cấp quyền**, không mặc nhiên cho mọi người dùng public:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

public final class RegexInputPolicy {
    public static final int MAX_PATTERN_UTF8_BYTES = 256;
    public static final int MAX_PATTERN_UTF16_UNITS = 256;
    public static final int MAX_INPUT_UTF8_BYTES = 8192;

    private RegexInputPolicy() {}

    public static String checkedPatternSource(String raw) {
        if (raw == null || raw.isEmpty()) {
            throw new IllegalArgumentException("Empty pattern");
        }
        if (raw.length() > MAX_PATTERN_UTF16_UNITS) {
            throw new IllegalArgumentException("Pattern too long");
        }
        if (raw.getBytes(StandardCharsets.UTF_8).length >
                MAX_PATTERN_UTF8_BYTES) {
            throw new IllegalArgumentException("Pattern too long");
        }

        // Đây chỉ là size guard, KHÔNG phải ReDoS detector.
        return raw;
    }

    public static String checkedMatchInput(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing input");
        }
        if (raw.getBytes(StandardCharsets.UTF_8).length >
                MAX_INPUT_UTF8_BYTES) {
            throw new IllegalArgumentException("Input too long");
        }
        return raw;
    }

    public static boolean matchesTrustedPattern(
            String input, Pattern approvedPattern) {
        return approvedPattern.matcher(
            checkedMatchInput(input)
        ).find();
    }
}
~~~

Trong Java, `String.length()` đếm UTF-16 code units. `getBytes(StandardCharsets.UTF_8)` có thể **thay thế Unicode malformed sequences** tùy encoder configuration; nếu ứng dụng đòi tính toàn vẹn Unicode nghiêm ngặt, phải validate hoặc dùng `CharsetEncoder` với `CodingErrorAction.REPORT` để từ chối malformed surrogate pairs. Điều này là một chính sách encoding riêng, không phải bằng chứng về ReDoS.

`matchesTrustedPattern` nhận **Pattern đã được phê duyệt/compile từ code hoặc registry tin cậy**, không gọi `Pattern.compile(rawUserPattern)`. Như vậy, public input chỉ ảnh hưởng text, không ảnh hưởng regex grammar.

### Với pattern do tenant tự cấu hình

Đừng giải quyết bằng:

~~~java
// SAI nếu cho public user regex tùy ý mà không có kiểm soát.
Pattern.compile(RegexInputPolicy.checkedPatternSource(rawUserPattern));
~~~

Hàm `checkedPatternSource` chỉ có length guard. Nếu cần tenant-defined regex, hãy phân tích khả năng dùng **RE2/J binding tương thích** hoặc một worker/process có resource budget riêng. Khác biệt về syntax như backreferences và lookarounds phải được giải quyết ở product contract, không fallback sang `java.util.regex` một cách âm thầm.

## 26. Go: regexp là lựa chọn có đặc tính thời gian khác

Go standard library `regexp` sử dụng một cú pháp và thuật toán được thiết kế để tránh kiểu exponential backtracking truyền thống; regex match có đặc tính thời gian tuyến tính theo input length cho một fixed expression trong mô hình mà thư viện hỗ trợ.

Điều đó không làm việc **giới hạn pattern source** trở nên thừa:

~~~go
package regexpolicy

import (
    "errors"
    "regexp"
    "unicode/utf8"
)

const maxPatternBytes = 256
const maxInputBytes = 8192

func CompileUserPattern(raw string) (*regexp.Regexp, error) {
    if raw == "" ||
        !utf8.ValidString(raw) ||
        len([]byte(raw)) > maxPatternBytes {
        return nil, errors.New("invalid regex source size or encoding")
    }

    // regexp.Compile có thể trả lỗi syntax unsupported.
    // Không fallback sang engine có semantics rộng hơn.
    return regexp.Compile(raw)
}

func MatchBounded(re *regexp.Regexp, input string) (bool, error) {
    if re == nil || !utf8.ValidString(input) ||
        len([]byte(input)) > maxInputBytes {
        return false, errors.New("invalid match input")
    }
    return re.MatchString(input), nil
}
~~~

Trong Go, `len(raw)` đã là số bytes của UTF-8 string representation; `len([]byte(raw))` trong ví dụ chỉ làm đơn vị rõ ràng. Ứng dụng production cần kiểm tiếp **pattern count, compile frequency, memory/program size, data scan budget, authorization và result count**. Không cho rằng tuyến tính theo input length đồng nghĩa mọi pattern đều có cùng chi phí.

### Compatibility phải được mô tả cho người dùng

Go `regexp`/RE2-style không hỗ trợ mọi cú pháp của PCRE/JavaScript/Python backtracking regex; ví dụ các backreferences và một số lookarounds. User nên nhận lỗi **unsupported pattern feature**, không thấy pattern silently behave differently hoặc tự được thực thi bởi một fallback engine khác.

## 27. Regex source length không thay auth, rate limit và quota

Một public endpoint cho phép chạy regex:

~~~text
POST /api/search/regex
{
  "pattern": "invoice",
  "flags": "i"
}
~~~

ngay cả với pattern dài dưới 256 bytes, vẫn có thể bị lạm dụng qua số lượng request hoặc tập dữ liệu:

- Một tài khoản gửi hàng nghìn patterns mới mỗi phút khiến compile/cache churn.
- Nhiều tenants thực thi cùng lúc làm cạn CPU workers.
- Pattern hợp lệ nhưng quét một tập document không được index.
- Một regex search trả hàng triệu matches và server serialize output lớn.
- Kẻ tấn công gửi nhiều requests song song để khuếch đại tổng cost.

Các lớp cần phối hợp:

~~~text
Authentication/authorization
  -> per-user/tenant quotas
  -> request body limit
  -> pattern source limit
  -> syntax/engine policy
  -> input/record scope limit
  -> execution deadline / resource isolation
  -> output count/bytes limit
  -> monitoring
~~~

Thay vì coi regex limit là một regex validation helper đơn lẻ, hãy xem nó là một phần của **hợp đồng tiêu thụ tài nguyên**.

## 28. Đặt ngưỡng dài bao nhiêu là hợp lý?

Không tồn tại con số chung như “128 là an toàn, 1.024 là nguy hiểm”. Chọn ngưỡng dựa trên:

1. **Use case:** rule lọc mã đơn giản hay DSL alert có nhiều nhánh?
2. **Engine:** backtracking hay RE2-style; compile/match characteristics.
3. **Kích thước dữ liệu:** text vài trăm bytes hay log event nhiều kilobytes?
4. **Tần suất:** chạy một lần khi save rule hay hàng triệu lần trên stream?
5. **Tài nguyên:** RAM/CPU của API server, worker và database.
6. **Khả năng độc lập:** có process/container riêng và terminate/deadline không?
7. **Tenant impact:** một rule có thể chặn hàng đợi dùng chung cho nhiều người không?
8. **Khả năng audit:** nhóm kỹ thuật có review được pattern 256 bytes nhưng không thể review 20 KiB hay không?
9. **Tính hợp lệ nghiệp vụ:** patterns thực tế dài bao nhiêu, có thể chuyển thành nhiều rules có cấu trúc không?

### Phương pháp chọn ngưỡng

~~~text
Thu thập các patterns hợp lệ trong môi trường thử nghiệm
  -> đo kích thước UTF-8/code units
  -> đo compile time/memory và match cost với data fixtures
  -> xác định maximum hợp lý cho sản phẩm
  -> cấu hình hard cap + soft warning (nếu cần)
  -> thêm quota/timeout/monitoring
  -> review khi engine, schema hoặc data volume thay đổi
~~~

**Không tăng length limit chỉ để một payload bị chặn có thể chạy.** Nếu pattern hợp lệ nhưng quá dài, hãy xem liệu có thể biểu diễn bằng một **typed query**, tách thành các rule được phê duyệt hoặc chạy offline trong sandbox.

## 29. Fail closed và thông điệp lỗi có kiểm soát

Khi pattern vượt giới hạn:

~~~json
{
  "error": "REGEX_PATTERN_TOO_LONG",
  "maxPatternUtf8Bytes": 256
}
~~~

Response có thể dùng status `422` hoặc `400` theo API contract. Điều quan trọng:

- **Không compile** pattern bị từ chối.
- **Không lưu** nó như rule đang hoạt động.
- **Không tự bỏ qua phần cuối** rồi tiếp tục match.
- Không cho phép caller **tự tăng giới hạn** qua query `maxLength=...` nếu không được authorization.
- Không tiết lộ source đầy đủ trong error response hoặc log, nhất là patterns có thể chứa thông tin riêng.
- Ghi nhận `userId`, `tenantId`, `correlationId`, policy version và error category theo structured logging.
- Khi async job vượt budget, trạng thái phải là **failed/not evaluated**, không tự thay bằng `no match` nếu hệ thống dùng rule cho security decisions.

### Mẫu response nhất quán

~~~text
InvalidType                -> 400/422
EmptyPattern               -> 400/422
PatternTooLong             -> 400/422
UnsupportedFlag            -> 400/422
RegexSyntaxError           -> 400/422
UnsupportedRegexConstruct  -> 400/422
ExecutionBudgetExceeded    -> 429/503/504 hoặc lỗi job theo contract
UnauthorizedPattern        -> 403/404 theo chính sách tài nguyên
~~~

Status codes là **gợi ý thiết kế API**, không phải ánh xạ bắt buộc cho mọi hệ thống. Quan trọng là phân biệt lỗi input, lỗi quyền, lỗi syntax và lỗi tài nguyên, tránh bỏ qua execution failure.

## 30. Lưu pattern: canonical schema và version của engine

Với regex rules được lưu lâu dài, schema nên có nguồn gốc rõ:

~~~json
{
  "ruleId": "rule-2048",
  "source": "^order-[0-9]{1,6}$",
  "flags": "i",
  "engine": "re2",
  "schemaVersion": 1,
  "enabled": true
}
~~~

Không khuyến nghị lưu một chuỗi mơ hồ:

~~~text
regex = "/^order-[0-9]{1,6}$/i"
~~~

rồi mỗi component tự parse các dấu slash/flags theo quy tắc khác nhau.

### Lý do cần schema rõ

- `source` được tách khỏi `flags`, dễ kiểm kiểu/byte budget.
- `engine` cho phép ghi nhận tập syntax mà rule được phê duyệt; không tự đổi engine khi chạy.
- `schemaVersion` hỗ trợ migration policy.
- `enabled` tránh tự kích hoạt rule chưa được review.
- `ruleId`, `tenantId`, `ownerId` được kiểm quyền theo nghiệp vụ.

Khi đọc từ database để chạy, **không mặc định đáng tin** chỉ vì dữ liệu từng qua validation cũ. Nếu rule thuộc engine/version không còn được hỗ trợ, hãy đánh dấu cần migration/review thay vì compile trong engine permissive hơn.

## 31. Compiler cache: giới hạn số object và kích thước lưu

Regex compilation đôi khi tốn hơn matching một lần, nên một ứng dụng có thể cache compiled patterns. Nếu key do client tùy ý chọn và cache không có giới hạn, user có thể tạo nhiều patterns khác nhau để gây **memory pressure**.

Nguyên tắc:

1. Chỉ cache **pattern đã qua policy**.
2. Key bao gồm **engine, source, flags và policy version**, không chỉ source.
3. Giới hạn số entries/bytes bằng LRU hoặc cơ chế tương đương.
4. Kiểm auth/tenant isolation đối với metadata và rule ownership.
5. Giới hạn compile frequency riêng với match frequency.
6. Không cache lỗi syntax hoặc payload tùy ý vô hạn.
7. Có TTL/invalidation khi chính sách thay đổi hoặc rule bị thu hồi.

Một pattern dài 20 bytes nhưng được user biến đổi thành hàng chục nghìn phiên bản vẫn có thể gây tải lớn. **Pattern length limit** là cần nhưng không thay cache cardinality limit.

## 32. Chiến lược xử lý failures khi regex dùng cho kiểm soát bảo mật

Đối với regex search thông thường, vượt budget có thể trả lỗi cho người dùng và yêu cầu query đơn giản hơn. Nhưng regex cũng được dùng trong:

- Kiểm tra URL/domain allowlist.
- Bộ lọc dữ liệu nhạy cảm.
- Fraud/anomaly detection.
- Policy rule hoặc content moderation.
- WAF/request filter.

Nếu một rule không thể đánh giá vì timeout, trả về `false` hoặc bỏ qua rule có thể **vô tình cấp quyền** hoặc làm mất khả năng phát hiện.

Hãy định nghĩa kết quả ba trạng thái:

~~~text
MATCH
NO_MATCH
INDETERMINATE (invalid pattern / timeout / resource exceeded)
~~~

Trong **security enforcement path**, `INDETERMINATE` thường phải **fail closed** theo chính sách được review. Trong UI search, có thể báo “không thể hoàn thành tìm kiếm” mà không tạo kết quả sai.

Không dùng cùng một error handling mặc định cho mọi nghiệp vụ. Fail closed cần được cân đối với availability/threat model, nhưng tuyệt đối không biến “rule bị treo” thành “đã kiểm và an toàn”.

## 33. Side channel và dữ liệu nhạy cảm qua regex search

Một regex search endpoint có thể cho user tự cấu hình pattern để thử sự tồn tại của các chuỗi trong records mà họ không được đọc trực tiếp.

Ví dụ:

~~~text
User không có quyền xem nội dung tài liệu riêng tư
  -> API regex endpoint vẫn quét toàn database
  -> API trả số match hoặc response time
  -> Có thể rò rỉ thông tin dù regex nhanh và ngắn
~~~

Giới hạn pattern size **không phải authorization**. Cần:

- Áp dụng tenant/user/resource scope **trước khi quét**.
- Chỉ trả matches/counts trong tập dữ liệu caller được phép đọc.
- Không cho search trên hidden fields ngoài quyền.
- Giới hạn số requests, độ chi tiết kết quả và output.
- Tránh để timing/error semantics trở thành oracle không cần thiết.

**Regex injection** và **ReDoS** có liên quan nhưng khác nhau: một pattern có độ phức tạp tuyến tính vẫn có thể vi phạm **quyền xem dữ liệu** nếu query scope không đúng.

## 34. Second-order ReDoS: regex cũ được chạy trong job mới

Một tenant lưu một alert rule khi hệ thống còn dùng engine A:

~~~text
2025: API nhận pattern và lưu vào DB
2026: background worker mới đọc pattern từ DB
2026: worker chuyển sang engine B có cú pháp/complexity khác
2026: worker áp dụng rule vào stream dữ liệu lớn
~~~

Nếu worker tin rằng “trong database nên đã được duyệt”, có thể bỏ qua length checks và engine compatibility. Một pattern trước đây ít tác động có thể trở thành gánh nặng khi:

- Data volume tăng mạnh.
- Input text dài hơn hoặc distribution thay đổi.
- Engine version thay đổi.
- Regex flags default đổi.
- Cache compilation thay đổi.
- Worker chạy nhiều rules song song hơn.

### Quy trình khuyến nghị

1. Ghi provenance của rule và schema/engine version.
2. Validate lại pattern source length và syntax theo **policy hiện hành** lúc kích hoạt/chạy.
3. Nếu rule không đạt, chuyển về trạng thái **quarantined/needs review**, không âm thầm cắt hoặc fallback.
4. Chỉ chuyển engine sau khi có migration và regression tests.
5. Áp dụng execution budget ở job runtime dù rule đã được duyệt.
6. Audit những service tiêu thụ cùng rule từ database/cache/queue.

Đây là **second-order regex injection/ReDoS risk**: dữ liệu ban đầu được lưu như text, nhưng sau đó bị diễn giải thành ngôn ngữ regex trong một bối cảnh mới.

## 35. Kiểm thử regex length limit không đồng nghĩa tạo payload gây DoS

Khi kiểm thử bảo mật, không cần tạo chuỗi dài hàng triệu ký tự hoặc chạy các regex gây bùng nổ backtracking trên máy production. Có thể tách kiểm thử thành các lớp:

| Lớp | Mục đích | Cách test an toàn |
|---|---|---|
| Type/length unit tests | Kiểm reject trước compile | Strings ngắn ở ranh giới 0, 255, 256, 257 bytes |
| Unicode/encoding tests | Kiểm đơn vị đo | Emoji/multibyte, JSON/URL decoding |
| Syntax/flag tests | Kiểm grammar/engine contract | Pattern không được hỗ trợ, flags sai |
| Complexity screening | Kiểm policy ngăn constructs rủi ro | AST/linter trên source, không match input dài |
| Engine compatibility | Bảo đảm RE2/Go behavior | Bộ fixture nhỏ, có deadline |
| Execution isolation | Chứng minh worker có thể bị dừng | Simulated slow task, không cần regex bùng nổ |
| Integration | Kiểm request → rule save → worker | Test environment với dataset rất nhỏ |
| Authorization | Kiểm tenant/user/resource | Rule hợp lệ nhưng user sai quyền |
| Load/resource budget | Kiểm quota và concurrency | Trên test fixture/traffic giới hạn, không gây tải lên production |

**Không nên biến bài kiểm thử ReDoS thành một cuộc tấn công DoS trên hệ thống thật.** Nếu cần benchmark regex có worst-case behavior, chỉ thực hiện trong một **isolated, resource-capped test runner** với phép đo và giới hạn đầu vào thấp; dừng trước khi CPU/memory vượt ngân sách.

## 36. Ma trận kiểm thử Regex length limit

Trong bảng sau, giới hạn minh họa:

~~~text
maxPatternUtf8Bytes = 256
maxPatternUtf16Units = 256 (Node/Java examples)
maxInputUtf8Bytes = 8192
flags = "" hoặc "i"
~~~

| Mã | Case | Kỳ vọng |
|---|---|---|
| RL-01 | Pattern rỗng `""` | Từ chối nếu rule bắt buộc có source |
| RL-02 | Pattern ASCII 1 byte | Chấp nhận length, tiếp tục grammar policy |
| RL-03 | ASCII source 255 bytes | Qua length guard |
| RL-04 | ASCII source đúng 256 bytes | Qua length guard |
| RL-05 | ASCII source 257 bytes | Từ chối trước compile |
| RL-06 | Emoji 63 lần, mỗi emoji 4 UTF-8 bytes | 252 bytes, qua byte guard nếu code units cũng hợp lệ |
| RL-07 | Emoji 65 lần, 260 UTF-8 bytes | Từ chối dù chỉ 130 UTF-16 units |
| RL-08 | Dữ liệu Unicode tổ hợp dài | Đếm bytes/code units, không chỉ graphemes |
| RL-09 | Object/array/null/number làm `source` | Từ chối kiểu, không ép string |
| RL-10 | Source chỉ có whitespace | Theo grammar/product contract; không mặc định hợp lệ |
| RL-11 | Source dài nhưng không hợp lệ regex syntax | Từ chối length trước compile |
| RL-12 | Source dưới giới hạn nhưng syntax sai | Từ chối syntax, không chạy |
| RL-13 | Nested quantifiers với source ngắn | **Length guard có thể cho qua**; engine/complexity policy phải xử lý |
| RL-14 | Quantifier bound quá lớn trong source ngắn | Kiểm structural/quantifier policy |
| RL-15 | Backreference unsupported trong RE2 | Từ chối, không fallback sang backtracking engine |
| RL-16 | Flags `""` và `"i"` | Qua exact allowlist |
| RL-17 | Flags `"g"`, `"m"`, `"ii"`, số hoặc array | Từ chối |
| RL-18 | Pattern từ JSON Unicode escapes | Kiểm giá trị sau JSON parse |
| RL-19 | Pattern từ URL `%2B` | Kiểm source sau URL parse |
| RL-20 | Double-encoded `%252B` | Không decode lần hai sau guard |
| RL-21 | Pattern được normalise/transform sau validation | Revalidate hoặc bỏ transform |
| RL-22 | Input text vượt 8192 UTF-8 bytes | Không chạy matcher |
| RL-23 | Input sai kiểu | Từ chối |
| RL-24 | Input vượt limit ở worker nhưng rule hợp lệ | Worker trả trạng thái không thể đánh giá |
| RL-25 | Rule tồn tại nhưng sai tenant | Từ chối trước compile/query |
| RL-26 | Hơn max rules/job | Từ chối hoặc chia job theo policy |
| RL-27 | Một rule chạy trên quá nhiều records | Chặn theo total-work budget |
| RL-28 | Global matching trả quá nhiều results | Cắt **số kết quả được phép** và báo truncation rõ, không cắt regex source |
| RL-29 | Pattern mới mỗi request làm churn cache | Compile-rate limit, bounded cache |
| RL-30 | Saved rule vi phạm policy mới | Quarantine/review, không tự dùng |
| RL-31 | Worker bị deadline | Terminate thực tế, release resources, không fail open |
| RL-32 | User gửi lỗi syntax liên tục | Rate limits và error logging không có raw secrets |
| RL-33 | Database regex query quét nhiều records | Query time/resource limits + authorization |
| RL-34 | Một source chỉ dùng literal search | Không compile thành regex nếu không cần |
| RL-35 | Client chọn engine hoặc tăng limit | Không được tự nâng quyền |
| RL-36 | Regex engine khác nhau giữa API và worker | Reject hoặc migration rõ, không âm thầm đổi syntax |
| RL-37 | Error/timeout khi security rule | Không mặc định `NO_MATCH` hoặc `ALLOW` |
| RL-38 | Import batch chứa 1000 patterns ngắn | Giới hạn count/total bytes, không chỉ per-pattern |
| RL-39 | Query trả nhiều captures | Giới hạn result count/bytes |
| RL-40 | Regex dùng trong frontend browser | Không block UI main thread khi dữ liệu/rule chưa tin cậy |

**Lưu ý về case RL-13:** việc một pattern ngắn không bị **length guard** từ chối là hành vi đúng của length guard. Bài test phải chứng minh **policy tổng thể** có cơ chế khác xử lý rủi ro, không buộc một hàm kiểm chiều dài giả vờ hiểu độ phức tạp.

## 37. Unit test Node.js: boundary và Unicode

Ví dụ `node:test` và `node:assert/strict`; các hàm `parseRegexDefinition`, `validateMatchInput` từ mục 12 và 15 phải được import từ module đã triển khai:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import {
//   parseRegexDefinition,
//   validateMatchInput
// } from "./regex-policy.js";

function definition(source, flags = "") {
  return { source, flags };
}

test("accepts ASCII length at the configured boundary", () => {
  const source = "a".repeat(256);
  const parsed = parseRegexDefinition(definition(source));
  assert.equal(parsed.source.length, 256);
  assert.equal(parsed.flags, "");
});

test("rejects source one byte beyond the boundary", () => {
  assert.throws(
    () => parseRegexDefinition(definition("a".repeat(257))),
    /length/
  );
});

test("uses UTF-8 bytes, not only UTF-16 code units", () => {
  const within = "🧩".repeat(63); // 252 UTF-8 bytes.
  const beyond = "🧩".repeat(65); // 260 UTF-8 bytes.

  assert.equal(
    parseRegexDefinition(definition(within)).source,
    within
  );
  assert.throws(
    () => parseRegexDefinition(definition(beyond)),
    /length/
  );
});

test("rejects empty, non-strings and unknown object fields", () => {
  for (const source of ["", null, [], {}, 17]) {
    assert.throws(
      () => parseRegexDefinition(definition(source))
    );
  }

  assert.throws(
    () => parseRegexDefinition({
      source: "abc",
      flags: "",
      arbitraryOption: true
    })
  );
});

test("enforces an exact flag policy", () => {
  assert.equal(
    parseRegexDefinition(definition("abc", "i")).flags,
    "i"
  );

  for (const flags of ["g", "m", "ii", "u", "gi", null]) {
    assert.throws(
      () => parseRegexDefinition(definition("abc", flags))
    );
  }
});

test("limits match input independently", () => {
  assert.equal(validateMatchInput("a".repeat(8192)).length, 8192);
  assert.throws(
    () => validateMatchInput("a".repeat(8193)),
    /too long/
  );
});

test("short source is not automatically safe from ReDoS", () => {
  const nestedPattern = "^(a+)+$";
  const parsed = parseRegexDefinition(definition(nestedPattern));

  // Hàm size guard nhận source ngắn; KHÔNG match pattern này
  // trên chuỗi dài bằng backtracking engine trong unit test.
  assert.equal(parsed.source, nestedPattern);
});
~~~

Tất cả assertions trong nhóm này chỉ kiểm **length/type/flag contract**. Với RE2-based compiler, thêm test unsupported syntax nhưng **không fallback** sang `RegExp`. Với pattern guard đơn thuần, không hợp lý nếu test đòi từ chối mọi cấu trúc có nested quantifier; việc đó thuộc lớp complexity/engine policy riêng.

### Kiểm thử không bị “silent truncate”

~~~javascript
test("never truncates source that is too long", () => {
  const raw = "x".repeat(257);

  assert.throws(
    () => parseRegexDefinition(definition(raw))
  );
  assert.equal(raw.length, 257);
});
~~~

Không thể chỉ test input bị cắt rồi vẫn compile, bởi **truncate làm thay đổi nghĩa regex**.

## 38. Kiểm thử Node.js cho parsing và compilation boundary

Một API nhận `source` trong JSON/URL query có thể gặp vấn đề nếu kiểm raw bytes ở một tầng rồi decode lại:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("URL decoding precedes regex policy", () => {
  const decoded = new URLSearchParams(
    "source=a%2Bb&flags=i"
  );

  const rule = parseRegexDefinition({
    source: decoded.get("source"),
    flags: decoded.get("flags")
  });

  assert.equal(rule.source, "a+b");
  assert.equal(rule.flags, "i");
});

test("JSON unicode escape yields the actual regex source", () => {
  const payload = JSON.parse(
    '{"source":"a\\u002Bb","flags":""}'
  );

  const rule = parseRegexDefinition(payload);
  assert.equal(rule.source, "a+b");
});

test("do not decode a previously validated value again", () => {
  const firstPass = new URLSearchParams(
    "source=a%252Bb"
  ).get("source");
  assert.equal(firstPass, "a%2Bb");

  const checked = parseRegexDefinition({
    source: firstPass,
    flags: ""
  });
  assert.equal(checked.source, firstPass);

  // Một lần decode tiếp theo sẽ đổi nghĩa regex:
  assert.equal(decodeURIComponent(firstPass), "a+b");
  // Policy: không có bước decode thứ hai sau validation.
});
~~~

Trong JavaScript code block trên, **chuỗi JSON literal** được viết với các backslashes cần thiết để `JSON.parse` nhận escape sequence trong JSON, thay vì để JavaScript parser tự biến đổi trước. Khi chuyển test vào codebase, nên xác minh actual raw payload qua HTTP test client.

### Test RE2 compilation có kiểm soát

~~~javascript
// Với package re2 đã được cài trong test environment.
test("RE2 compiler does not fall back on unsupported syntax", () => {
  const valid = compileRuleWithRe2({
    source: "^a{1,4}$",
    flags: ""
  });
  assert.equal(valid.test("aaa"), true);

  // Backreference không thuộc tập cú pháp mà RE2 hỗ trợ.
  assert.throws(
    () => compileRuleWithRe2({
      source: "(a)\\1",
      flags: ""
    }),
    /Invalid or unsupported regex/
  );
});
~~~

Đây là test theo **engine-specific policy**; `compileRuleWithRe2` phải được import và package `re2` phải có sẵn trong môi trường đó. Không dùng test này để suy kết luận về mọi regex engines hoặc mọi phiên bản.

## 39. Unit tests Python: giới hạn source và input

Ví dụ với `unittest` cho các hàm ở mục 23:

~~~python
import unittest

# from app.regex_policy import (
#     parse_pattern_source,
#     check_match_input,
# )


class RegexLengthPolicyTests(unittest.TestCase):
    def test_accepts_boundary(self):
        source = "a" * 256
        self.assertEqual(parse_pattern_source(source), source)

    def test_rejects_too_long(self):
        with self.assertRaises(ValueError):
            parse_pattern_source("a" * 257)

    def test_counts_utf8_bytes(self):
        self.assertEqual(
            parse_pattern_source("🧩" * 63),
            "🧩" * 63
        )
        with self.assertRaises(ValueError):
            parse_pattern_source("🧩" * 65)

    def test_rejects_empty_and_wrong_type(self):
        for bad in (None, 1, [], {}):
            with self.assertRaises(TypeError):
                parse_pattern_source(bad)
        with self.assertRaises(ValueError):
            parse_pattern_source("")

    def test_rejects_unpaired_surrogate(self):
        with self.assertRaises(ValueError):
            parse_pattern_source("\ud800")

    def test_input_has_separate_limit(self):
        self.assertEqual(
            check_match_input("a" * 8192),
            "a" * 8192
        )
        with self.assertRaises(ValueError):
            check_match_input("a" * 8193)

    def test_short_pattern_does_not_prove_safety(self):
        source = "^(a+)+$"
        self.assertEqual(
            parse_pattern_source(source),
            source
        )
        # Không match source này với input dài trong unit test.


if __name__ == "__main__":
    unittest.main()
~~~

Test chỉ kiểm **UTF-8 byte budget** và kiểu. Nếu hệ thống còn giới hạn Unicode code points hay số AST nodes, thêm test độc lập theo đơn vị đó. Một test với `"🧩" * 63` minh họa Unicode multibyte nhưng không thể đại diện mọi chuỗi grapheme có combining characters.

## 40. Test Java và Go theo đúng engine contract

### Java JUnit: pattern length guard

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RegexInputPolicyTest {
    @Test
    void acceptsPatternAtAsciiByteBoundary() {
        String source = "a".repeat(256);
        assertEquals(
            source,
            RegexInputPolicy.checkedPatternSource(source)
        );
    }

    @Test
    void rejectsPatternOverByteBoundary() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RegexInputPolicy.checkedPatternSource(
                "a".repeat(257)
            )
        );
    }

    @Test
    void checksInputLimitIndependently() {
        assertEquals(
            "a".repeat(8192),
            RegexInputPolicy.checkedMatchInput(
                "a".repeat(8192)
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> RegexInputPolicy.checkedMatchInput(
                "a".repeat(8193)
            )
        );
    }
}
~~~

**Lưu ý:** Trong Java, `String.repeat` có sẵn từ Java 11. Bộ test minh họa chạy trên Java 17 như ở mục 25. Không dùng JUnit test này như một tuyên bố rằng `java.util.regex` đã chống được exponential backtracking.

### Go: test size, syntax và exact error

~~~go
package regexpolicy

import (
    "strings"
    "testing"
)

func TestCompileSourceBounds(t *testing.T) {
    if _, err := CompileUserPattern(
        strings.Repeat("a", 256),
    ); err != nil {
        t.Fatalf("boundary pattern rejected: %v", err)
    }

    if _, err := CompileUserPattern(
        strings.Repeat("a", 257),
    ); err == nil {
        t.Fatal("overlength pattern was accepted")
    }
}

func TestRejectsUnsupportedRegexSyntax(t *testing.T) {
    // Go regexp không cho backreference.
    if _, err := CompileUserPattern("(a)\\1"); err == nil {
        t.Fatal("unsupported backreference was accepted")
    }
}

func TestInputHasIndependentBudget(t *testing.T) {
    re, err := CompileUserPattern("^a+$")
    if err != nil {
        t.Fatal(err)
    }

    if _, err := MatchBounded(
        re, strings.Repeat("a", 8193),
    ); err == nil {
        t.Fatal("oversized input was not rejected")
    }
}
~~~

Go test này kiểm một tập **ngữ nghĩa do engine hỗ trợ** và các giới hạn; nó không có nhiệm vụ benchmark CPU tại mức làm nghẽn service. Với Unicode, bổ sung case byte cap và `utf8.ValidString` theo schema.

## 41. Ví dụ API Node.js: regex search có giới hạn đa lớp

Giả sử sản phẩm có một tính năng **nâng cao**, chỉ dành cho tài khoản có quyền search bằng regex trên một tập tài liệu mà họ được phép đọc. Ví dụ kiến trúc Express + RE2:

~~~javascript
import express from "express";
import RE2 from "re2";
import { Buffer } from "node:buffer";

const app = express();
app.use(express.json({ limit: "4kb" }));

const MAX_SCANNED_RECORDS = 500;
const MAX_RESULTS = 50;
const MAX_RECORD_UTF8_BYTES = 8192;

app.post("/api/advanced-search/regex", async (req, res) => {
  if (!req.auth?.canUseRegexSearch) {
    return res.status(403).json({ error: "Not allowed" });
  }

  let regex;
  try {
    const definition = parseRegexDefinition(req.body);
    regex = new RE2(definition.source, definition.flags);
  } catch {
    return res.status(422).json({
      error: "Invalid or unsupported regex"
    });
  }

  // Cần rate limit, quota và user/tenant scope ở tầng service.
  // Bắt buộc truy vấn có limit TẠI nguồn dữ liệu, không load tất cả rồi slice.
  const records = await listAuthorizedDocumentsBounded({
    user: req.auth,
    maxRows: MAX_SCANNED_RECORDS
  });

  const matches = [];
  let skippedOversized = 0;

  for (const record of records) {
    if (typeof record.title !== "string" ||
        Buffer.byteLength(record.title, "utf8") >
          MAX_RECORD_UTF8_BYTES) {
      skippedOversized++;
      continue;
    }

    if (regex.test(record.title)) {
      matches.push({
        id: record.id,
        title: record.title
      });
      if (matches.length >= MAX_RESULTS) break;
    }
  }

  return res.json({
    results: matches,
    scannedAtMost: MAX_SCANNED_RECORDS,
    truncated: matches.length >= MAX_RESULTS,
    skippedOversized
  });
});
~~~

Đây là **kiến trúc minh họa**, không phải endpoint production hoàn chỉnh. `req.auth`, `listAuthorizedDocumentsBounded` và quota middleware là các thành phần giả định cần triển khai thật. Dữ liệu bị bỏ qua vì quá dài phải được thông báo hoặc xử lý theo contract; **đừng xem “bỏ qua” là kết quả no-match** trong security enforcement.

### Điều gì được bảo vệ?

1. **Quyền sử dụng regex** được kiểm riêng với quyền xem dữ liệu.
2. **Body size** được giới hạn trước khi parse JSON.
3. **Pattern byte/code-unit length** và flags được kiểm bởi policy.
4. **Engine RE2-style** giới hạn khả năng catastrophic backtracking, với compatibility được công bố.
5. **Record scope** bị ràng buộc bởi user/tenant và có upper bound ngay ở data source.
6. **Per-record input bytes** được kiểm trước khi match.
7. **Số kết quả trả về** bị giới hạn.
8. **Rate limit/concurrency/deadline** vẫn phải bổ sung, đặc biệt nếu request tạo nhiều compile operations.

### Các vấn đề còn cần hoàn thiện

- Nếu `records` chứa nhiều hơn `MAX_SCANNED_RECORDS` nhưng service trả trang đầu tiên, response phải chỉ rõ **đây là kết quả một phần**; tránh để UI hiểu đó là search toàn dataset.
- Nếu muốn phân trang, cần thiết kế cursor và **budget tổng** giữa các trang.
- Nếu pattern do user tạo được dùng trong authorization, cách bỏ qua records quá dài là **không thích hợp**.
- Nếu cần tìm kiếm hàng triệu documents, nên chuyển sang indexing/query language được quản lý thay vì lấy từng record rồi chạy regex trong API worker.
- Nếu `listAuthorizedDocumentsBounded` chưa thực sự apply scope, regex engine an toàn vẫn có thể trở thành **data exposure oracle**.

## 42. Integration tests: ngăn compile pattern quá dài ở mọi đường đi

Một unit test cho `parseRegexDefinition` có thể đậu, nhưng API vẫn còn đường khác compile raw source. Kiểm thử tích hợp nên quan sát đường đi:

~~~text
POST /api/rules
  -> JSON parse
  -> auth + pattern policy
  -> không compile khi quá dài
  -> không lưu rule enabled
  -> response lỗi ổn định

GET /api/rules/{id}/run
  -> auth + đọc DB
  -> revalidate stored rule + engine version
  -> bounded worker
  -> bounded result output
~~~

### Hai loại tests nên có

**Contract test cho API:**

- Gửi pattern 257 ASCII bytes khi max là 256.
- Khẳng định API trả validation error, không tạo rule mới và không gọi compile/worker.
- Gửi pattern 256 ASCII bytes hợp lệ về kích thước; xác nhận nó đi tới **grammar/engine policy** thay vì bị cắt im lặng.
- Gửi các fields sai kiểu hoặc flags không cho phép.
- Gửi một pattern hợp lệ nhưng user không có quyền tạo rule; backend từ chối trước khi sử dụng regex.

**Integration test cho background worker:**

- Seed một rule từ phiên bản cũ vượt giới hạn hiện hành (fixture test, không phải production record).
- Worker phải phát hiện policy mismatch, đặt trạng thái cần review và **không chạy matcher**.
- Một rule đúng policy nhưng input vượt budget phải trả `INDETERMINATE` hoặc trạng thái được định nghĩa, không tự chuyển thành `NO_MATCH`.
- Nhiều jobs cùng tenant vượt quota phải bị giới hạn concurrency.
- Khi worker được yêu cầu terminate, tài nguyên được thu hồi và job có trạng thái cuối rõ ràng.

### Kiểm chứng deadline mà không chạy regex độc hại

Để test cơ chế terminate, có thể cung cấp **test-only worker task chậm có chủ đích** (ví dụ một mô phỏng chờ được điều phối hoặc một phép tính có giới hạn) rồi kiểm scheduler hủy tiến trình đúng deadline. Không nhất thiết chạy mẫu catastrophic backtracking đến khi CPU bão hòa. Test timeout phải kiểm **thao tác thật sự dừng**, không chỉ Promise ở phía HTTP đã trả lỗi.

## 43. Observability: đo chi phí thay vì chỉ đếm request

Các chỉ số vận hành có ích:

| Metric | Ý nghĩa |
|---|---|
| `regex_pattern_bytes` | Phân bố kích thước pattern đã được chấp nhận |
| `regex_input_bytes` | Phân bố kích thước văn bản được match |
| `regex_compile_duration_ms` | Chi phí compile theo engine/version |
| `regex_match_duration_ms` | Chi phí match; p50/p95/p99 |
| `regex_matches_per_job` | Khối lượng kết quả |
| `regex_patterns_per_job` | Mức fan-out |
| `regex_records_scanned` | Workload của search |
| `regex_budget_exceeded_total` | Số tác vụ vượt budget |
| `regex_invalid_pattern_total` | Pattern sai syntax/grammar |
| `regex_rejected_length_total` | Pattern bị chặn bởi byte/code-unit limit |
| `regex_worker_terminated_total` | Số lần hard deadline/process termination |
| `regex_active_jobs` | Concurrency hiện tại |
| `regex_cache_entries` | Cache cardinality/memory pressure |

Không nên dùng pattern raw làm **metric label**, vì cardinality gần như vô hạn và có thể làm lộ dữ liệu. Chỉ nên dùng labels có tập giá trị nhỏ như `engine`, `tenantTier`, `errorType`, `policyVersion`; cần cân nhắc quyền riêng tư khi ghi tenant identifiers.

### Logging an toàn

Khi từ chối pattern quá dài:

~~~json
{
  "event": "regex_pattern_rejected",
  "reason": "length_limit",
  "patternUtf8Bytes": 257,
  "configuredMaxBytes": 256,
  "policyVersion": 1
}
~~~

Thông thường không cần lưu nguyên regex source vào log. Nếu việc điều tra đòi một nhận dạng, có thể dùng opaque rule ID hoặc keyed fingerprint theo quy trình bảo mật; không biến mọi user input thành log field nguyên văn.

### Những dấu hiệu cảnh báo

- p99 compile/match duration tăng sau một thay đổi engine hoặc rule set.
- Số pattern bị từ chối tăng đột biến ở một endpoint.
- Một tenant phát sinh nhiều rules mới, compile-rate hoặc repeated failures.
- Cache entries tăng nhanh dù traffic không tăng tương ứng.
- Worker deadline terminations xảy ra với cùng loại data.
- DB regex query scan volume tăng sau thay đổi index/query planner.

**Đặt ngưỡng cảnh báo phải dựa trên baseline thực tế**, không gán một con số universal cho mọi hệ thống.

## 44. Sửa một lỗi regex length limit còn tồn tại

Giả sử một API `/search?pattern=...` đang gọi:

~~~javascript
const regex = new RegExp(req.query.pattern);
const matched = logs.filter((line) => regex.test(line));
~~~

Một kế hoạch khắc phục có thứ tự:

1. **Xác định contract:** người dùng có thật sự cần regex hay chỉ cần literal search?
2. **Thu hẹp surface:** nếu literal, chuyển sang `includes` hoặc indexed search.
3. Nếu cần regex, **xác định engine policy** và loại pattern features được phép; cân nhắc RE2-style.
4. **Giới hạn request body/query parsing**, type, pattern UTF-8 bytes và flags trước compile.
5. **Giới hạn input bytes** của từng log entry và tổng records/job.
6. **Ràng buộc quyền đọc log** theo user/tenant trước khi match.
7. **Giới hạn số patterns, compile frequency và concurrency**.
8. **Giới hạn output count/bytes**, tránh `toArray()` hoặc materialize toàn bộ matches.
9. Khi cần regex nâng cao, dùng **isolated execution** với khả năng dừng thật và quota rõ.
10. **Revalidate saved patterns**, quy định cách xử lý rules cũ không còn phù hợp.
11. **Thêm unit/integration tests** và instrumentation.
12. Triển khai theo stages, theo dõi p95/p99 latency, error rate và resource cost.

### Không coi regex linter là bản vá độc lập

Một linter chỉ đánh dấu patterns “có vẻ catastrophic” có thể có false positives và false negatives, đặc biệt với engine khác nhau. Nếu chỉ thêm linter mà vẫn cho bất kỳ regex source nào chạy trên input vô hạn trong API main thread, **cốt lõi resource exhaustion vẫn còn**.

### Không coi input cap là bản vá độc lập

Giảm input từ vài MB xuống 8 KiB có ích, nhưng có patterns backtracking gây thời gian lớn trên chuỗi ngắn hơn nhiều. Nếu hệ thống cần bảo đảm latency, phải kiểm cả engine/cú pháp và execution budget.

## 45. Những hiểu lầm và phản mẫu thường gặp

| Hiểu lầm | Vì sao sai | Hướng đúng |
|---|---|---|
| “Pattern tối đa 256 ký tự là chống ReDoS” | Pattern ngắn vẫn có thể exponential backtracking | Engine/complexity policy + input/work budgets |
| “Chỉ giới hạn input là đủ” | Pattern rất ngắn và input vừa phải vẫn có thể tốn CPU | Thêm engine/structural controls |
| “Regex càng dài càng chậm, càng ngắn càng nhanh” | Match complexity không chỉ phụ thuộc source length | Đo compile và match cost |
| “Cắt pattern quá dài thì an toàn” | Có thể đổi anchors/grammar, gây kết quả sai | Reject, không truncate |
| “UI maxlength bảo vệ API” | Client có thể gọi HTTP trực tiếp | Server-side validation |
| “Regex đã lưu trong DB là trusted” | Dữ liệu cũ/third-party/tenant vẫn có thể chưa đáng tin | Revalidate lúc thực thi |
| “String.length là UTF-8 bytes” | JS dùng UTF-16 code units | `Buffer.byteLength` và định nghĩa rõ |
| “Đếm grapheme bằng mắt đủ” | Một grapheme có thể nhiều code points/bytes | Đo theo tài nguyên thực |
| “%2B đã là toán tử regex ở mọi tầng” | Chỉ khi URL parser decode thành `+` | Kiểm sau decode |
| “Chỉ cần regex tìm nested quantifiers” | Không bao phủ mọi đường backtracking/engine | AST/linter + engine/quotas |
| “Promise.race timeout ngắt sync regex” | Main thread bị chiếm có thể không chạy timer | Worker/process isolation/engine phù hợp |
| “Java Future timeout dừng mọi regex” | Regex computation có thể tiếp tục | Khả năng terminate thực + process budget |
| “RE2 xử lý được mọi PCRE regex” | Tập cú pháp khác, không hỗ trợ một số constructs | Công bố subset, reject unsupported |
| “Nếu RE2 lỗi, dùng RegExp fallback” | Mở lại rủi ro backtracking | Fail closed |
| “Pattern có syntax hợp lệ là được” | Vẫn có lỗi complexity, scope và authorization | Nhiều lớp policy |
| “Regex literal search phải dùng new RegExp” | Không cần grammar regex cho substring | `includes` hoặc `re.escape` đúng context |
| “Chỉ kiểm mỗi match một lần” | Pattern × record × request gây tổng cost | Quota, fan-out, rate, concurrency |
| “matchAll trả mảng nên tiện” | Có thể materialize khối lượng lớn | Iteration có result limit |
| “DB query regex đã có index” | Index usage tùy pattern/query plan | Verify planner, budgets và limits |
| “Regex an toàn thì không lộ dữ liệu” | Search scope có thể vượt quyền | Enforce tenant authorization |
| “Timeout = no match” | Có thể fail open trong security controls | INDETERMINATE/error |
| “Chặn lỗi syntax là đủ” | Cú pháp hợp lệ vẫn có thể đắt | Complexity/resource policy |
| “Log nguyên pattern để debug” | Có thể lộ dữ liệu và cardinality bùng nổ | Structured bounded logging |

## 46. Checklist code review Regex length limit

1. Tính năng **thực sự cần regex** hay chỉ cần literal search, prefix, suffix, enum hoặc typed filter?
2. Regex source được hardcode, do admin cấu hình, do tenant gửi, từ file import hay lấy từ database?
3. Có nơi nào tạo regex bằng `new RegExp(raw)`, `re.compile(raw)`, `Pattern.compile(raw)` hoặc `regexp.Compile(raw)` mà chưa qua policy không?
4. Có endpoint nào phản chiếu raw input thành NoSQL/database regex query không?
5. **Đơn vị pattern limit** là UTF-8 bytes, UTF-16 code units, code points hay AST nodes?
6. Giới hạn được thực thi **trước parse/compile** và ở backend/worker thực không?
7. Có kiểm trên giá trị sau JSON/URL decoding không?
8. Có bước decode/normalization nào sau validation khiến source đổi nghĩa không?
9. Có **reject** pattern quá dài thay vì truncate hoặc silently strip không?
10. Có kiểm input type string, empty source, length lower/upper bounds không?
11. Có exact flags allowlist và reject unsupported flags không?
12. Có phân biệt **length guard** với **ReDoS safety/complexity analysis** không?
13. Engine hỗ trợ loại constructs nào, có thể exponential backtracking không?
14. Có cho phép nested quantifiers, overlapping alternations, backreferences hoặc quantifier bounds lớn ngoài yêu cầu không?
15. Có kiểm syntax bằng engine được chọn và **không fallback** sang engine rộng hơn không?
16. Input/haystack length có budget riêng tại match boundary không?
17. Có xử lý đúng input vượt budget theo **security vs search semantics**, không fail open không?
18. Có max patterns/job, max scans, max compile frequency và max results không?
19. Có CPU deadline và cơ chế dừng thực khi dùng engine backtracking do user ảnh hưởng không?
20. Nếu chạy trong browser, có tránh block main thread khi xử lý regex chưa tin cậy không?
21. Regex rule có được scope theo tenant/user/resource trước khi quét dữ liệu không?
22. DB regex query có limit/timeout/query planner controls không?
23. Có bounded compiled-regex cache, invalidation và cache key bao gồm engine/flags không?
24. Rules lưu từ database/queue có được revalidate khi worker đọc không?
25. Có schema version, engine version, owner và trạng thái enabled/disabled không?
26. Khi thay engine, có migration/regression test thay vì đổi âm thầm không?
27. Có test ranh giới `max-1/max/max+1`, Unicode multibyte và wrong types không?
28. Có test rằng short dangerous-looking pattern **không bị hiểu lầm là safe do length**, nhưng không chạy DoS stress trên production không?
29. Có test timeout/worker termination bằng fixture cô lập, không cần tải gây hại không?
30. Có đo compile/match latency, memory pressure và budget exceeded theo engine/policy không?
31. Logging có tránh raw patterns, uncontrolled metric labels và dữ liệu nhạy cảm không?
32. Có contract rõ khi gặp invalid pattern, engine unsupported hoặc execution timeout không?
33. Nếu một security rule không đánh giá được, có xử lý trạng thái **INDETERMINATE** đúng chính sách không?
34. UI có thông báo rằng regex grammar là một subset được hỗ trợ, không hứa tương thích PCRE đầy đủ không?
35. Có kiểm quotas/rate limits/concurrency cho cả anonymous và authenticated users không?

Checklist này cần dùng **ở cả nơi tạo pattern lẫn nơi thực thi pattern đã lưu**. Một nơi có thể có length guard nhưng nơi khác vẫn compile raw source trực tiếp.

## 47. Bài tập tình huống: alert rules trên log đa tenant

Một nền tảng quản trị log có chức năng:

- Mỗi tenant được tạo regex-based alert rules.
- Mỗi event có trường `message` lấy từ ứng dụng/HTTP logs của nhiều nguồn.
- Alert rule được lưu trong database và một background worker đánh giá trên stream.
- Người dùng có thể test rule trên một mẫu log trong trang quản trị.
- Một rule có thể được dùng lại trong batch export hoặc báo cáo.

Phiên bản hiện tại triển khai:

~~~javascript
// SAI: không giới hạn pattern, input, flags hoặc total work.
function evaluateEvent(rule, event) {
  const re = new RegExp(rule.pattern);
  return re.test(event.message);
}
~~~

Một kẻ có quyền tạo rule có thể gửi pattern rất dài để tốn compile/memory, hoặc một pattern ngắn nhưng tốn nhiều backtracking trên những messages do client khác điều khiển. Worker chạy nhiều rules trên nhiều events có thể làm ảnh hưởng các tenants khác.

### Yêu cầu nghiệp vụ

1. **Tạo rule:** chỉ users có `canManageAlertRules` trong tenant mới được tạo/sửa rules.
2. **Pattern source:** tối đa 256 UTF-8 bytes và 256 UTF-16 code units nếu worker Node.js.
3. **Flags:** chỉ empty hoặc `i`.
4. **Engine:** dùng một RE2-compatible engine; unsupported constructs phải trả lỗi, không fallback.
5. **Message length:** tối đa 8 KiB UTF-8 per event được xử lý bằng regex.
6. **Rule count:** tối đa 20 active rules/tenant trong giai đoạn thử nghiệm.
7. **Fan-out:** mỗi event không được chạy hơn số rules đã được phê duyệt cho tenant; worker có concurrency/time budget rõ.
8. **Result:** trả `MATCH`, `NO_MATCH`, hoặc `INDETERMINATE` khi chưa thể đánh giá.
9. **Event authorization:** event thuộc tenant nào chỉ được rule của tenant đó đánh giá, trừ các system rules được ủy quyền rõ.
10. **Migrations:** rules cũ phải qua validation với engine version mới trước khi enabled.
11. **Preview:** UI không được chạy regex chưa tin cậy trên browser main thread nếu có nguy cơ treo giao diện.
12. **Observability:** theo dõi compile/match duration, budget exceeded và request rate, không ghi raw patterns vào metric labels.

### API tạo rule đề xuất

~~~json
{
  "tenantId": "tenant-42",
  "source": "^ERROR:[ ]+",
  "flags": "i",
  "enabled": true
}
~~~

**Lưu ý:** `tenantId` trong request **không chứng minh caller có quyền** đối với tenant. Backend phải ràng buộc theo principal/session và resource scope. `enabled` cũng cần policy: có thể yêu cầu rule validation/approval trước khi bật.

### Thiết kế xử lý gợi ý

~~~mermaid
flowchart TD
    A["POST rule: source + flags"] --> B["Auth + tenant quota"]
    B --> C["Parse JSON + schema"]
    C --> D{"Pattern UTF-8/code units trong giới hạn?"}
    D -->|Không| X["Reject 400/422; không compile"]
    D -->|Có| E["RE2-compatible compile + syntax policy"]
    E --> F["Lưu rule cùng engine/policy version"]
    F --> G["Worker đọc rule và revalidate"]
    G --> H["Nhận event theo tenant"]
    H --> I{"Event input bytes trong giới hạn?"}
    I -->|Không| Y["INDETERMINATE hoặc workflow policy"]
    I -->|Có| J["Bounded match execution"]
    J --> K["MATCH / NO_MATCH"]
    K --> L["Notification + rate limit + audit"]
~~~

### Những đầu vào cần thử

~~~text
source=""                  -> Từ chối.
source="a" x 256           -> Qua byte limit, kiểm syntax.
source="a" x 257           -> Từ chối trước compile.
source="🧩" x 65           -> Từ chối vì >256 UTF-8 bytes.
source="^(a+)+$"           -> Dưới length cap nhưng vẫn phải đánh giá engine/complexity policy.
source="(a)\\1"            -> RE2-compatible engine có thể từ chối unsupported backreference.
flags="g"                  -> Từ chối do ngoài allowlist.
flags="i"                  -> Hợp lệ về flags.
message bytes=8192         -> Qua input cap, nếu schema hợp lệ.
message bytes=8193         -> Không thực thi matcher.
active rule count=21       -> Từ chối hoặc yêu cầu nâng quota được cấp quyền.
tenantId khác principal    -> Từ chối authorization.
stored rule vượt policy    -> Quarantine/needs review khi worker đọc.
~~~

Đây là **test plan**, không phải hướng dẫn chạy một payload gây CPU starvation. Với case `^(a+)+$`, chỉ cần kiểm policy/engine contract và sử dụng fixture input nhỏ để minh họa semantics; không stress một backtracking engine trên log production.

### Câu hỏi thực hành

1. Viết một schema validator cho request, từ chối unknown fields nếu business contract chỉ cho `source`, `flags`, `enabled`.
2. Thiết kế `tenantRuleQuota` và xác định logic cập nhật khi nhiều requests đồng thời muốn tạo rule thứ 21.
3. Chứng minh regex pattern limit đang đo UTF-8 bytes, không chỉ JavaScript `length`.
4. Giải thích vì sao `Promise.race` với một timer không đủ ngăn backtracking trên Node main thread.
5. Chọn một engine và mô tả những features không hỗ trợ; xác định cách báo lỗi cho user.
6. Thiết kế trạng thái `INDETERMINATE` và cách ứng dụng gửi cảnh báo khi rule không thể đánh giá.
7. Viết ít nhất 5 tests cho pattern bound, 5 tests cho input/work budgets và 3 tests cho tenant authorization.
8. Thiết kế cách migration các rules cũ và chính sách xử lý rule không tương thích.
9. Chọn metrics hữu ích mà không làm lộ regex source hoặc tạo cardinality cao.
10. Nêu rõ khi nào có thể thay toàn bộ feature bằng literal/structured search.

### Tiêu chí đánh giá

Một lời giải đạt yêu cầu khi chỉ ra **source nào là dữ liệu, source nào trở thành regex grammar**, đặt giới hạn **trước compile**, tách budget cho **pattern/input/total work**, có **engine và cú pháp được duyệt**, xử lý **quyền và tenant scope**, và có kiểm thử cho **saved rules và worker execution**. Chỉ thêm `if (pattern.length > 256)` là **chưa đạt**.

## 48. Câu hỏi tự kiểm tra

1. Regex length limit có mục đích gì?
2. Vì sao giới hạn 256 ký tự không tự ngăn mọi ReDoS?
3. Pattern length và match input length khác nhau ở điểm nào?
4. Vì sao một regex rất ngắn như `^(a+)+$` có thể nguy hiểm với backtracking engine?
5. Pattern dài có thể tiêu tốn những loại tài nguyên nào ngay cả trước khi match?
6. UTF-8 bytes, UTF-16 code units và Unicode code points khác nhau thế nào?
7. JavaScript `length` đo đơn vị nào? `Buffer.byteLength` đo đơn vị nào?
8. Với pattern chứa emoji, vì sao 100 ký tự “nhìn thấy” có thể vượt byte limit 256?
9. Vì sao nên kiểm length sau JSON/URL decoding?
10. Double decoding sau validation có thể thay đổi regex grammar bằng cách nào?
11. Tại sao không nên truncate một pattern dài thay vì reject?
12. Pattern source là dữ liệu hay code-like grammar khi truyền vào `new RegExp`?
13. Khi sản phẩm chỉ cần `contains`, vì sao dùng `includes` thường tốt hơn `RegExp`?
14. `re.escape` trong Python giúp gì và không giúp gì?
15. Có cần giới hạn flags không? Vì sao `g`/`y` có thể làm test stateful?
16. Một regex safety linter có thể thay engine phù hợp và execution budgets không?
17. RE2-style engine khác backtracking engine ở những điểm lớn nào?
18. Tại sao không nên fallback từ RE2 sang `RegExp` nếu gặp unsupported syntax?
19. `Promise.race` có dừng một lần `RegExp.test` sync bị treo trong cùng thread không?
20. Một `Future.get(timeout)` trong Java có bảo đảm dừng mọi regex computation không?
21. Khi xử lý input vượt budget trong security rule, vì sao không nên tự xem như `NO_MATCH`?
22. Tại sao pattern count và compile frequency cần giới hạn riêng?
23. `matchAll` hoặc `toArray()` có thể tạo vấn đề memory nào?
24. Vì sao `maxResults` không tự chặn chi phí tìm match đầu tiên?
25. Nếu một pattern hợp lệ nhưng user không có quyền đọc documents, risk là gì?
26. Regex query của database có thể đắt dù regex grammar được chấp nhận không?
27. Tại sao SQL/NoSQL parameterization không tự xác minh regex complexity?
28. Vì sao saved rule trong database cần revalidate khi worker chạy?
29. Cần những fields nào trong một persisted regex rule schema?
30. Compiled regex cache có thể bị lợi dụng thế nào khi không giới hạn entries?
31. Những metrics nào giúp phát hiện ReDoS/resource abuse mà không log raw patterns?
32. Unit test boundary `max-1/max/max+1` chứng minh điều gì và chưa chứng minh điều gì?
33. Có cần benchmark catastrophic pattern trên production để biết ReDoS có xảy ra không?
34. Tại sao test termination nên dùng isolated worker/task và deadline thật?
35. Với public search và security enforcement, cách xử lý timeout có thể khác nhau ra sao?
36. Khi thay regex engine version, phải kiểm compatibility và dữ liệu cũ như thế nào?
37. Một rule dài 20 bytes nhưng chạy trên một triệu messages có thể gây chi phí lớn không?
38. Giá trị ngưỡng pattern 128/256/1024 có được coi là chuẩn an toàn cho mọi sản phẩm không?
39. Khi pattern vượt giới hạn, API nên làm gì trước khi compile và lưu?
40. Một thiết kế bảo mật đầy đủ hơn `pattern.length <= N` cần những lớp nào?

## Kết luận

**Regex length limit** là biện pháp quan trọng để giảm chi phí parse/compile, memory usage và bề mặt cho phép người dùng điều khiển regex grammar. Nhưng **độ dài pattern không đồng nghĩa độ phức tạp so khớp**: một biểu thức chỉ vài ký tự có thể tạo ReDoS trong backtracking engine, và một pattern hợp lệ vẫn có thể gây tải rất lớn khi chạy trên nhiều dữ liệu hoặc requests. Thiết kế vững chắc bắt đầu bằng việc **không cho dùng regex nếu chỉ cần literal/structured search**. Nếu thực sự cần regex, hãy **reject pattern quá dài trước compile**, định nghĩa rõ đơn vị UTF-8 bytes/code units, kiểm dữ liệu sau decoding, giới hạn flags và cú pháp, chọn engine có đặc tính chi phí phù hợp, và đặt ngân sách riêng cho input size, số rules, số lần thực thi, CPU deadline, memory, concurrency và số kết quả. Không silently truncate, không fallback sang engine nguy hiểm hơn, không dùng timeout hình thức trong cùng thread, và không xem một rule đã lưu là trusted khi worker đọc lại. Kết hợp authorization, tenant isolation, kiểm thử boundary/integration và monitoring để giữ regex là **một khả năng được cấp quyền, có giới hạn tài nguyên và có thể kiểm soát**, thay vì một bộ thông dịch tự do cho dữ liệu chưa tin cậy.
