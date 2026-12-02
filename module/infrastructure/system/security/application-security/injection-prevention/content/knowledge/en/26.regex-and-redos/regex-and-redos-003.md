# Regex allowlist: mô tả giá trị được phép, không chỉ chặn chuỗi nguy hiểm

## 1. Regex allowlist là gì và giải quyết vấn đề nào?

**Regex allowlist** là cách dùng biểu thức chính quy (*regular expression*) để định nghĩa **tập ký tự, cấu trúc và độ dài mà một trường dữ liệu được phép nhận**. Thay vì liệt kê một số mẫu “trông nguy hiểm” để cấm, ứng dụng xác định trước **dạng dữ liệu hợp lệ theo hợp đồng nghiệp vụ** rồi từ chối giá trị không thuộc tập đó.

Ví dụ, một mã đối soát nội bộ chỉ cho phép 1–32 ký tự ASCII gồm chữ, số, gạch dưới và gạch ngang:

```text
Grammar:     [A-Za-z0-9_-]{1,32}
Hợp lệ:      ORDER_2026-17
Hợp lệ:      req_7
Không hợp lệ: "ORDER 2026"
Không hợp lệ: "ORDER/2026"
Không hợp lệ: một giá trị chứa newline thực
```

Allowlist này phù hợp cho **opaque identifier** được thiết kế theo grammar đơn giản. Nó **không phải** bộ lọc áp cho tên người dùng ở mọi quốc gia, mật khẩu, bình luận, địa chỉ email hoặc URL.

Đặt trong module *Injection Prevention*, regex allowlist có hai lợi ích chính:

1. **Giới hạn đầu vào theo contract**: độ dài, kiểu ký tự, cấu trúc của ID, slug, mã trạng thái hoặc một business key.
2. **Giảm những tình huống dữ liệu bất thường** đi tới các hệ thống phụ thuộc, đặc biệt với input có grammar được định nghĩa hẹp.

Nhưng **regex validation không thay thế việc bảo vệ sink**: dữ liệu được chấp nhận vẫn phải là **SQL parameter**, **argument có cấu trúc**, **context value của template** hoặc **text được output-encode** tùy nơi sử dụng. Regex “trông sạch” không tự biến chuỗi thành lệnh, truy vấn, HTML, URL hoặc tên tài nguyên có quyền hợp lệ.

### Kết quả học tập

Sau bài này, bạn có thể:

- Xây grammar allowlist có mục đích rõ ràng cho từng field, thay vì blacklist các ký tự “nguy hiểm”.
- Dùng **full-string matching** đúng trong JavaScript, Python, Java và Go.
- Tránh những bẫy của `^`, `$`, multiline mode, global regex state và substring matching.
- Phân biệt ASCII, Unicode code points, normalization, byte length và business semantics.
- Nhận diện **regex injection** khi pattern do người dùng điều khiển và **ReDoS** khi pattern bị backtracking quá mức.
- Viết test hợp lệ/không hợp lệ, kiểm tra tính nhất quán client–server và giữ đúng ranh giới giữa validation, encoding và authorization.

## 2. Trust boundary: input đi từ nguồn chưa tin cậy đến đâu?

Một request có thể mang `username`, `fileKey`, `sortBy` hoặc `couponCode`. Bản thân field chưa có quyền thay đổi truy vấn, chọn tài nguyên, ghi log hay xuất HTML chỉ vì regex trả `true`.

```mermaid
flowchart TD
    U["HTTP / webhook / queue / DB / AI output"] --> P["Parse + giới hạn size/type"]
    P --> N["Canonicalization có chủ đích"]
    N --> V["Regex allowlist cho field có grammar hẹp"]
    V --> D{"Hợp lệ?"}
    D -->|"Không"| R["Reject trước side effects"]
    D -->|"Có"| A["Business validation + authorization"]
    A --> S["API an toàn cho SQL/shell/template/DOM"]
    S --> O["Dữ liệu / kết quả trả về"]
    V -.-> W["Không biến regex thành security boundary duy nhất"]
```

Các câu hỏi cần tách riêng:

| Lớp | Câu hỏi phải trả lời |
| --- | --- |
| **Parse/schema** | Giá trị có đúng kiểu (string/number/object), độ dài và cấu trúc không? |
| **Regex allowlist** | Nếu đây là chuỗi có grammar hẹp, nó có **khớp toàn bộ grammar** không? |
| **Business rule** | Mã có tồn tại, còn hiệu lực, có được đặt trong hệ thống không? |
| **Authentication** | Ai thực hiện request? Danh tính đã được kiểm tra bằng cơ chế tin cậy chưa? |
| **Authorization** | Principal này có quyền đọc/sửa object/tenant cụ thể không? |
| **Interpreter boundary** | Dữ liệu có được truyền vào API giữ nguyên vai trò **value** thay vì code/query/markup không? |
| **Output context** | Chuỗi được encode/sanitize phù hợp cho HTML, URL, JSON, CSS hoặc CSV chưa? |

Một slug `report-2026` có thể khớp allowlist nhưng vẫn tham chiếu report của tenant khác. Regex không thể biết quyền sở hữu. Một bình luận `Hello` cũng khớp pattern ASCII đơn giản, nhưng nếu được nối vào một shell command thì **cách dùng sink** vẫn là điểm cần xem lại.

## 3. Allowlist khác blacklist ở đâu?

### Cách blacklist dễ thất bại

Ví dụ mã ứng dụng cố cấm một số ký tự:

```js
// Không nên dùng như kiểm soát chính cho một identifier.
function badIdentifierFilter(input) {
  return !/[;'"<>]/.test(input);
}
```

Đoạn này không nói **identifier phải có hình dạng gì**. Nó có thể nhận dấu cách, dấu xuống dòng, dấu slash, Unicode ngoài contract, chuỗi dài hoặc rỗng tùy input. Ngoài ra, việc liệt kê “kí tự injection” không bao trùm mọi parser: SQL, shell, HTML, regex và filesystem có cú pháp khác nhau.

### Cách allowlist xuất phát từ contract

```text
Tên field:  orderReference
Kiểu:      string
Độ dài:    1–32 ASCII characters
Ký tự:     A–Z, a–z, 0–9, "_" và "-"
Normalize: không tự lower-case vì mã có thể phân biệt hoa/thường
Giá trị rỗng: không cho
Nguồn:     request body
Sink:      tham số truy vấn database, không tạo SQL syntax
```

Một regex mô tả **tập hợp ký tự và độ dài** của contract; các mục còn lại thuộc chính sách xử lý của API.

### So sánh nhanh

| Cách viết | Ý nghĩa | Vấn đề |
| --- | --- | --- |
| “Cấm `<` và `>`” | Đuổi theo một số dấu hiệu HTML | Không xác định grammar, không ngăn mọi ngữ cảnh injection |
| “Cấm chữ `select`” | Đuổi theo từ khóa SQL | Có thể từ chối dữ liệu hợp lệ và không thay parameterization |
| `[A-Za-z0-9_-]{1,32}` + full match | Chỉ nhận ID theo grammar đã định | Phù hợp khi **nghiệp vụ** thực sự cần grammar này |
| Parser URL + scheme/host policy | Phân tích cấu trúc URL và kiểm tra đích | Phù hợp hơn regex tự viết cho full URL |
| Enum/mapping từ key sang identifier | Chọn trong tập literal do code quản lý | Phù hợp với tên cột, operator, template ID hoặc route |

**Allowlist không nhất thiết phải là regex.** Với một tập ít giá trị như `sortBy ∈ {newest, name, price}`, một **enum/Set/mapping** thường dễ hiểu và an toàn hơn regex dài. Regex có ích nhất khi muốn định nghĩa **mẫu ký tự ngắn, đơn giản và có giới hạn**.

## 4. Viết contract trước khi viết biểu thức

Trước khi soạn regex, xác định:

1. Field này thực sự biểu diễn **điều gì**: identifier, mã giao dịch, slug, tên file hiển thị, email, URL, văn bản tự do hay một cú pháp có cấu trúc?
2. Cho **giá trị rỗng** không? `null`, thiếu field và `""` có cùng nghĩa không?
3. Cho bao nhiêu ký tự hoặc **UTF-8 bytes**? Giới hạn nằm ở giao diện, API gateway, database hay downstream library?
4. Có phân biệt **hoa/thường**, dấu tiếng Việt, Unicode normalization hoặc whitespace không?
5. Có cần giữ **chuỗi gốc** cho audit? Bất kỳ phép normalize nào có thể thay identity không?
6. Có giá trị nào **dành riêng** như `admin`, `root` hoặc prefix đặc biệt do hệ thống quản lý không?
7. User có quyền quyết định giá trị này không, hay giá trị nên được **server tạo**?
8. Sau validation, giá trị sẽ đi qua những parser/interpreters nào?

### Ví dụ một bảng chính sách

| Field | Grammar/policy hợp lý | Không nên dùng regex làm việc gì? |
| --- | --- | --- |
| `correlationId` do gateway tạo | UUID/opaque ASCII token, độ dài hẹp | Không cho ID trở thành bằng chứng danh tính |
| `couponCode` | Chữ-số viết hoa và dấu gạch ngang nếu nghiệp vụ yêu cầu | Không tự quyết định coupon còn hiệu lực |
| `slug` | ASCII lowercase, chữ/số, dấu `-` ở giữa, giới hạn dài | Không thay kiểm tra quyền trên bài viết |
| `sortKey` | Enum `newest/name/price` | Không nhận tên SQL column từ request |
| `displayName` | Unicode text, policy độ dài; có thể hạn chế control chars | Không ép người dùng chỉ được ASCII nếu không có yêu cầu |
| `email` | Email parser/verification theo sản phẩm | Không tự viết “regex email chuẩn toàn cầu” rồi tin đã xác minh địa chỉ |
| `websiteUrl` | URL parser và scheme/host policy | Không cho regex đơn giản kiểm tra host bằng prefix |
| `price` | Numeric/decimal schema và business rules | Không coi string khớp `[0-9]+` là đã hợp lệ để thanh toán |
| `articleHtml` | Rich HTML sanitizer + output policy | Không dùng regex xóa `<script>` thay HTML parser |
| `password` | Chính sách bảo mật phù hợp, xử lý bí mật | Không ép ASCII alphanumeric chỉ để “tránh injection” |

**Nguyên tắc:** Regex allowlist đúng khi **tập dữ liệu cần được phép** thực sự nhỏ và có grammar kiểm soát được. Nếu dữ liệu là ngôn ngữ phức tạp hoặc có cú pháp lồng nhau, hãy dùng **parser chuyên dụng**.

## 5. Full match: phải kiểm tra cả chuỗi, không phải một đoạn con

Lỗi phổ biến nhất là viết regex đúng về tập ký tự nhưng dùng API tìm **substring**:

```text
Pattern: [A-Za-z0-9_-]{1,32}
Input:   "  abc  "
```

Một API tìm kiếm có thể thấy đoạn `abc` và trả rằng regex **có match**, dù toàn bộ string có khoảng trắng ngoài contract. Nếu backend dùng nguyên chuỗi sau đó, validation đã không áp dụng đúng yêu cầu.

### Sự khác nhau giữa các API

| Nền tảng | API | Ý nghĩa |
| --- | --- | --- |
| Python | `re.search(pattern, text)` | Tìm vị trí có một substring khớp |
| Python | `re.match(pattern, text)` | Khớp ở đầu chuỗi, không cần tới cuối |
| Python | `re.fullmatch(pattern, text)` | Yêu cầu **toàn chuỗi** khớp |
| Java | `matcher.find()` | Tìm substring |
| Java | `matcher.lookingAt()` | Khớp từ đầu, có thể còn dư |
| Java | `matcher.matches()` | Yêu cầu toàn input khớp |
| JavaScript | `regex.test(text)` | Thử match theo semantics của regex; không tự là full match |
| Go | `regexp.MatchString(pattern, text)` | Tìm match, **không mặc định full string** |

Regex dùng trong validation thường cần **full match**. Chọn API có ngữ nghĩa này hoặc kết hợp anchor và kiểm tra phạm vi match thực tế.

### Bẫy của `^` và `$`

Trong nhiều regex engines, `^` là bắt đầu dòng/chuỗi và `$` là cuối dòng/chuỗi, nhưng nghĩa của `$` **không luôn tương đương kết thúc tuyệt đối**. Ví dụ trong JavaScript, `$` có thể match **ngay trước một ký tự kết thúc dòng ở cuối input**. Với chế độ multiline, `^` và `$` có thể match biên của **từng dòng**, khiến một biểu thức có anchor vẫn chấp nhận đoạn nằm trong input nhiều dòng.

Do đó, đối với dữ liệu security-sensitive:

- Python: ưu tiên `re.fullmatch`; không chỉ `re.match` hay `re.search`.
- Java: ưu tiên `Matcher.matches()` trên toàn input.
- JavaScript: không dùng flag `m`; sau khi match, xác nhận **đoạn khớp dài bằng toàn bộ input**, hoặc dùng parser/logic full-match tương ứng.
- Go: dùng anchors tuyệt đối `\A` và `\z` trong regexp RE2, hoặc kiểm tra match indexes bao phủ toàn byte string.

Đừng ghi nhớ một cặp anchor rồi mặc định mọi ngôn ngữ xử lý giống nhau. **Phải test ký tự LF ở cuối string**, CRLF và input nhiều dòng, vì đây là nơi nhiều validation bugs lộ ra.

## 6. Character class và quantifier: ít hơn nhưng chặt chẽ

### Dùng character class rõ ràng

```regex
[A-Za-z0-9_-]{1,32}
```

Biểu thức trên có nghĩa: một chuỗi dài từ 1 đến 32, mỗi ký tự thuộc nhóm chữ ASCII, chữ số, gạch dưới hoặc gạch ngang. Nó **chưa có ngữ nghĩa full match** nếu API tìm substring. Nó cũng không quy định case-folding, uniqueness hoặc quyền.

Với mã chỉ gồm chữ số ASCII:

```regex
[0-9]{6}
```

Không mặc định `\d` luôn đồng nghĩa `[0-9]` ở mọi engine/chế độ Unicode. Một số ngôn ngữ hoặc flags có thể xem nhiều loại Unicode decimal digits là `\d`. Nếu contract là **sáu byte chữ số ASCII**, viết `[0-9]{6}` và full match, cùng kiểm tra kiểu/giới hạn tại server.

### Tránh lớp ký tự quá rộng

```regex
.*
```

Ký hiệu này có thể cho phép bất cứ chuỗi nào trong phạm vi mà dấu `.` match, với `*` còn cho chuỗi rỗng. “Chấp nhận mọi thứ rồi tìm ký tự xấu” không phải allowlist có ý nghĩa nếu field cần grammar hẹp.

### Cẩn thận `\w` và `\s`

`\w` và `\s` có semantics phụ thuộc engine và chế độ Unicode; `\s` đặc biệt có thể match newline, tab và các ký tự khoảng trắng khác. Nếu business key chỉ cho phép một tập ASCII, hãy liệt kê nó. Nếu cần **Unicode letters**, dùng Unicode property classes hoặc library Unicode-aware theo đúng yêu cầu, nhưng phải test normalization, locale và khả năng tương thích giữa các ngôn ngữ.

### Tránh giá trị rỗng vô ý

```regex
[A-Za-z0-9_-]*
```

Dấu `*` cho phép **0 lần xuất hiện**. Nếu ID không được rỗng, dùng `+` hoặc quantifier độ dài cụ thể như `{1,32}`. Tuy vậy, không nên dựa vào regex để phân biệt thiếu field (`undefined`/`null`) với empty string: validation/schema cần xử lý **type và presence** trước.

## 7. Độ dài: byte, code point và ký tự người dùng nhìn thấy không giống nhau

Trong các hệ thống dùng Unicode, khái niệm “độ dài” dễ gây nhầm lẫn:

| Đơn vị | Ý nghĩa | Ví dụ nơi cần xét |
| --- | --- | --- |
| Bytes UTF-8 | Số byte khi encode thành UTF-8 | HTTP body, storage, network quotas |
| UTF-16 code units | `string.length` của JavaScript | Một số frontend/backends dùng JS |
| Unicode code points | Các scalar values; có thể đếm qua `Array.from(text)` trong JS | Chính sách ký tự Unicode |
| Grapheme clusters | Ký tự người dùng cảm nhận, có thể gồm nhiều code points | Giới hạn độ dài tên hiển thị UX |

Ví dụ emoji có thể tốn nhiều UTF-16 code units và UTF-8 bytes; một ký tự nhìn như một chữ có dấu cũng có thể là **nhiều code points**. Không tuyên bố `.length` của JavaScript là số “ký tự hiển thị”.

Nếu ID chỉ ASCII, các đơn vị này có thể trùng nhau trên tập giá trị hợp lệ, giúp contract đơn giản. Với tên hiển thị Unicode, chọn cơ chế đếm phù hợp (có thể cần grapheme segmentation), đồng thời vẫn áp **byte limits ở gateway/storage** để chống input quá lớn.

### Kiểm tra kích thước trước khi chạy regex phức tạp

Một attacker có thể gửi chuỗi rất dài nhằm tăng CPU/memory tiêu thụ. Phải đặt request-size limit, field-length limit và kiểm tra type trước khi chạy những regex có khả năng backtracking. **Một regex đã được thiết kế tốt không tự thay thế quota** cho toàn request hoặc downstream operation.

## 8. JavaScript/TypeScript: full match và tránh trạng thái `g`/`y`

### Ví dụ kiểm tra mã ASCII với JavaScript

```js
const ID_PATTERN = /^[A-Za-z0-9_-]{1,32}$/u;

function isValidOpaqueId(value) {
  if (typeof value !== "string" || value.length > 32) {
    return false;
  }

  const match = ID_PATTERN.exec(value);
  // Phòng bẫy của "$" match trước final line terminator.
  return match !== null && match[0].length === value.length;
}

console.assert(isValidOpaqueId("ORDER_2026-17"));
console.assert(!isValidOpaqueId("ORDER 2026"));
console.assert(!isValidOpaqueId("ok\n"));
console.assert(!isValidOpaqueId("\nok"));
console.assert(!isValidOpaqueId(""));
console.assert(!isValidOpaqueId(null));
```

Trong biểu thức này:

- `^` và `$` thể hiện ý định full match.
- Không có cờ `m` (multiline); cờ `u` đặt regex trong chế độ Unicode-aware.
- Sau `exec`, code **so sánh độ dài đoạn match với độ dài toàn input**, nên trường hợp `$` chấp nhận trước final newline vẫn bị từ chối.
- Input chỉ chứa ASCII theo policy; `value.length` và số ký tự ASCII trùng nhau trên những input hợp lệ.

**Không thể chỉ dùng regex `.test(value)` rồi khẳng định đã full match** nếu engine/flags có edge case khác. Test cụ thể với newline cuối chuỗi là một regression test quan trọng.

### Cẩn thận cờ `g` và `y` trên RegExp dùng lại

JavaScript RegExp có cờ `g` (*global*) hoặc `y` (*sticky*) có thuộc tính `lastIndex` có thể thay đổi qua `test`/`exec`. Nếu cùng một object regex được tái sử dụng, kết quả kiểm tra có thể phụ thuộc vào lần gọi trước.

```js
const stateful = /[A-Za-z0-9_-]+/g;

console.log(stateful.test("alpha")); // true; lastIndex thay đổi.
console.log(stateful.test("alpha")); // có thể false ở lần kế tiếp.
```

**Không dùng cờ `g` hoặc `y`** trên regex validation dùng chung trừ khi bạn quản lý vị trí match một cách có chủ đích. Với allowlist thông thường, regex literal không có cờ trạng thái sẽ đơn giản và dễ kiểm thử hơn.

### TypeScript type không phải runtime validator

```ts
type UserProfile = { userId: string };

// Type assertion không kiểm tra dữ liệu JSON thực tế.
const raw: unknown = JSON.parse('{"userId":"abc\\n"}');
const profile = raw as UserProfile;

if (!isValidOpaqueId(profile.userId)) {
  throw new Error("INVALID_USER_ID");
}
```

`as UserProfile` chỉ phục vụ compile-time. Khi nhận JSON từ HTTP, queue hoặc file, phải chạy **schema validation tại runtime**. Nếu dùng Zod, Valibot, Joi hoặc thư viện tương đương, phải xác định regex API, ràng buộc length và cách schema xử lý unknown fields, null và coercion.

### Dùng enum cho giá trị cấu hình thay vì regex quá rộng

```ts
const SORT_COLUMNS = {
  newest: "created_at",
  name: "display_name",
  price: "unit_price",
} as const;

function selectSortColumn(key: unknown): string {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, key)) {
    throw new Error("INVALID_SORT_KEY");
  }
  return SORT_COLUMNS[key as keyof typeof SORT_COLUMNS];
}
```

Regex `[a-z]+` có thể chấp nhận `internal` hoặc `password` nếu field thật sự đòi **một trong ba business keys**. Mapping từ key sang literal do code quản lý tốt hơn: user không được tạo SQL identifier động chỉ vì tên cột gồm chữ thường.

## 9. Python: dùng `re.fullmatch` và kiểm tra type rõ ràng

Python cung cấp `re.fullmatch`, giúp tránh phải suy luận riêng về `^`, `$` và newline cuối:

```python
import re

ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,32}")

def is_valid_id(value: object) -> bool:
    if not isinstance(value, str):
        return False
    return ID_PATTERN.fullmatch(value) is not None

assert is_valid_id("ORDER_2026-17")
assert not is_valid_id(" ORDER_2026-17")
assert not is_valid_id("abc\n")
assert not is_valid_id("abc\nDEF")
assert not is_valid_id("")
assert not is_valid_id(None)
```

`re.fullmatch` yêu cầu regex tiêu thụ **toàn bộ string**, và `re.compile` giúp biên dịch pattern một lần khi dùng lại. Với ID ASCII có giới hạn 32, việc match thường không phải vấn đề hiệu năng đáng kể; song không vì thế mà có thể bỏ giới hạn HTTP body hoặc quota.

### Đừng dùng `re.match` làm full-match check

```python
import re

pattern = r"[A-Za-z0-9_-]{1,32}"

assert re.match(pattern, "alice\nforged") is not None
assert re.fullmatch(pattern, "alice\nforged") is None
```

Đây là khác biệt **API semantics**, không phải một bypass phức tạp. Khi review Python code, tìm các call sites `re.search`, `re.match` hoặc biểu thức có `^`/`$` được viết với giả định chúng bảo vệ toàn chuỗi.

### Sử dụng ASCII class khi contract yêu cầu

Trong Python mặc định Unicode, `\w` có thể match nhiều loại ký tự chữ/số Unicode. Còn `[A-Za-z0-9_]` là tập ASCII được liệt kê rõ. Nếu business muốn tên người dùng quốc tế, không nên tự giảm về ASCII để “an toàn”; hãy thiết kế policy Unicode có chủ đích như phần sau.

### Kiểm tra canonicalization riêng

```python
import unicodedata

raw = "e\u0301"
normalized = unicodedata.normalize("NFC", raw)

assert raw != normalized
assert len(raw) != len(normalized)
```

Hai string có thể nhìn giống nhau với người dùng nhưng là các chuỗi code points khác nhau. Cần quyết định **normalize ở đâu** và liệu normalized value mới có phải đối tượng được lưu/so sánh/authorize hay không; **không normalize một lần cho validation nhưng lại dùng raw string cho identity lookup**.

## 10. Java: dùng `Matcher.matches()` cho toàn input

```java
import java.util.regex.Pattern;

public final class IdentifierPolicy {
    private static final Pattern OPAQUE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,32}");

    public static boolean isValid(String input) {
        return input != null && OPAQUE_ID.matcher(input).matches();
    }

    public static void main(String[] args) {
        assert isValid("order_123");
        assert !isValid("order 123");
        assert !isValid("order\n123");
        assert !isValid("order\n");
        assert !isValid("");
    }
}
```

`Matcher.matches()` yêu cầu toàn vùng input được match, khác `find()` (tìm đoạn con) và `lookingAt()` (match từ đầu). Dùng `Pattern` đã compile thường phù hợp hơn việc compile lại regex mỗi request.

### Unicode và độ dài trong Java

`String.length()` đếm **UTF-16 code units**, không phải Unicode grapheme clusters. Với field ASCII, vấn đề ít phức tạp hơn; với tên Unicode, hãy chọn phương pháp đếm và normalization cụ thể. `Pattern.UNICODE_CHARACTER_CLASS` và một số shorthand classes có thể ảnh hưởng semantics; đừng thay đổi flags mà không cập nhật test.

### Không đặt regex vào code phân quyền

```java
// Một tài nguyên có ID đúng format vẫn có thể thuộc tenant khác.
if (!IdentifierPolicy.isValid(requestId)) {
    throw new IllegalArgumentException("INVALID_ID");
}
// Sau bước này vẫn cần authorization trên object thực tế.
```

Validation ở đây chỉ xác nhận **dạng ID**. Không được suy từ đó người dùng có quyền đọc, xóa hoặc sửa tài nguyên.

## 11. Go: RE2 và việc match substring

Thư viện chuẩn `regexp` của Go dùng một engine theo họ **RE2**, được thiết kế với bảo đảm về thời gian tuyến tính đối với kích thước input trong mô hình regex được hỗ trợ. Tuy nhiên, API `MatchString` mặc định **tìm match ở đâu đó trong chuỗi**, không phải full match.

```go
package main

import (
    "fmt"
    "regexp"
)

var opaqueID = regexp.MustCompile(`[A-Za-z0-9_-]{1,32}`)

func isValidID(value string) bool {
    match := opaqueID.FindStringIndex(value)
    return match != nil && match[0] == 0 && match[1] == len(value)
}

func main() {
    fmt.Println(isValidID("ORDER_2026-17")) // true
    fmt.Println(isValidID("a b"))           // false
    fmt.Println(isValidID("a\nb"))          // false
    fmt.Println(isValidID("ok\n"))          // false
}
```

`FindStringIndex` trả **byte offsets**. Vì tập hợp hợp lệ chỉ gồm ASCII, độ dài bytes tương đương số ký tự được phép. Với Unicode, hãy xác định rõ điều kiện length và có thể sử dụng `\A...\z` với một regex RE2 phù hợp hoặc kiểm tra match range theo bytes.

### Chú ý khác biệt engine

Go `regexp` **không hỗ trợ mọi tính năng** thường có ở các regex engines backtracking, như backreferences/lookaround. Không copy một regex dùng trên Java/PCRE/JavaScript sang Go rồi mặc định syntax, khả năng match hoặc chi phí xử lý giống nhau.

### RE2 không thay input policy

Bảo đảm về thuật toán matching không có nghĩa:

- Có thể cho untrusted input dài vô hạn vào server.
- Regex tự xác định business authorization.
- Một field kiểu URL/SQL identifier/HTML template có thể được kiểm tra bằng bất kỳ regex nào.
- Toàn bộ pipeline sau match không thể gây injection.

Một pattern nhanh nhưng **quá rộng hoặc sai ngữ nghĩa** vẫn là lỗi validation; một parser/regex có hiệu năng tốt không giúp ngăn quyền truy cập trái phép.

## 12. Unicode, normalization, case folding và tên hiển thị

### ASCII là lựa chọn hợp lệ cho mã máy, không phải mọi dữ liệu của con người

Mã kỹ thuật như `correlationId` hoặc `couponCode` thường có thể dùng ASCII grammar đơn giản. Ngược lại, tên người dùng, tên người, thành phố và nội dung học tập bằng tiếng Việt có thể hợp lệ với **dấu và nhiều hệ chữ viết**.

Ép tất cả giá trị text qua regex `[A-Za-z]+` để “chống injection” sẽ **làm mất dữ liệu hợp lệ**, không sửa gốc XSS/SQL/shell injection. Phải tách **chính sách dữ liệu** khỏi **ngữ cảnh interpreter**.

### NFC, NFKC và identity

- **NFC** thường kết hợp các dạng Unicode có quan hệ chuẩn tắc (*canonical equivalence*) khi có thể.
- **NFKC** còn thực hiện tương đương tương thích (*compatibility*), có thể thay đổi hình thức hoặc hợp nhất những ký tự mà người dùng nhìn nhận là khác nhau.
- **Case folding** không đơn giản luôn tương đương `toLowerCase` theo locale.

Nếu business cần canonicalized usernames, cần quyết định rõ:

1. Có normalize trước validation hay không?
2. Normalize theo dạng nào và ảnh hưởng tới display/identity ra sao?
3. Validation được thực hiện trên **giá trị cuối cùng sẽ lưu và truy vấn** hay không?
4. Unique index và case-insensitive search trong database có cùng semantics với app không?
5. Migration từ usernames cũ có cần xử lý collisions không?

**Không tự áp NFKC cho mọi loại dữ liệu.** Một tên hiển thị có thể được giữ nguyên để phản ánh đúng tên người dùng; còn mã kỹ thuật có thể chọn policy canonicalization riêng. Sau khi normalize, phải kiểm tra lại grammar/length và dùng **cùng canonical representation** ở nơi so sánh/authorization.

### Confusables: regex khớp vẫn có thể gây nhầm lẫn

Một username Unicode có thể chứa những ký tự nhìn giống chữ Latin nhưng thuộc hệ chữ khác (*homoglyphs/confusables*). Regex cho phép Unicode letters không tự giải quyết **name spoofing**. Các sản phẩm yêu cầu unique identity có thể cần thêm chính sách về scripts, confusables, reserved names và hiển thị phân biệt, theo chuẩn và nhu cầu thực tế.

**Không coi mọi Unicode là nguy hiểm.** Mục tiêu là xây identity policy có thể giải thích và ít loại nhầm, chứ không dùng ASCII-only như một biện pháp bảo mật chung.

## 13. Regex injection: khi dữ liệu được ghép thành chính biểu thức

Đến đây, regex được dùng để **kiểm tra dữ liệu**. Một rủi ro khác xuất hiện khi ứng dụng cho dữ liệu chưa tin cậy trở thành **regex pattern source**. Nếu input được nối vào pattern, người dùng có thể thay đổi **cú pháp và ý nghĩa của phép match**.

Ví dụ tìm mã bắt đầu bằng một prefix:

```js
// KHÔNG AN TOÀN nếu prefix do user kiểm soát:
function makeFilterUnsafe(prefix) {
  return new RegExp("^" + prefix + "[A-Za-z0-9_-]*$");
}
```

Nếu `prefix` chứa các ký hiệu regex như `.`, `*`, `|`, `(`, `)` hoặc `[`, ứng dụng không còn kiểm tra một **prefix literal** như dự kiến. Có thể xuất hiện regex injection, parsing errors hoặc ReDoS khi pattern động quá phức tạp.

### Giải pháp ưu tiên: không dựng pattern từ input

Nếu chức năng chỉ kiểm tra **một mã hợp lệ thuộc grammar cố định**, dùng regex cố định rồi thao tác với dữ liệu bằng string APIs:

```js
function hasApprovedPrefix(id, prefix) {
  if (!isValidOpaqueId(id) || !isValidOpaqueId(prefix)) {
    return false;
  }
  return id.startsWith(prefix);
}
```

Cách này không cần tạo regex runtime. Nếu nghiệp vụ thật sự yêu cầu một công cụ search pattern cho user, cần thiết kế **DSL/engine, quota và quyền** tương ứng; không trao toàn bộ quyền biên dịch pattern backtracking tùy ý.

### Khi bắt buộc xây regex từ literal input

Cần **escape ký tự meta của regex** bằng API phù hợp với engine. Ví dụ chức năng tìm **một đoạn literal** trong văn bản:

```js
function escapeRegexLiteral(value) {
  // Escape các ký tự có vai trò cú pháp khi đặt vào pattern JS.
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function makeLiteralContainsPattern(literal) {
  if (typeof literal !== "string" || literal.length > 100) {
    throw new Error("INVALID_LITERAL");
  }
  return new RegExp(escapeRegexLiteral(literal), "u");
}

const pattern = makeLiteralContainsPattern("a.b");
console.assert(pattern.test("find a.b here"));
console.assert(!pattern.test("find axb here"));
```

Đây là ví dụ **escape literal pattern input trong JavaScript**; escaping không phải giải pháp tổng quát cho mọi regex dialect, character-class context hoặc flags khác. Runtime JS hiện đại còn có `RegExp.escape` trong những môi trường hỗ trợ; nếu dùng API đó, cần kiểm tra runtime/version và fallback. **Không dùng hàm escape regex literal như HTML/SQL/shell escaping.**

### Phân biệt ba trường hợp

| Trường hợp | Chính sách nên dùng |
| --- | --- |
| Client gửi **giá trị cần kiểm tra** | Regex allowlist do code sở hữu + full match |
| Client gửi **literal cần tìm** | String operation hoặc regex-escape literal rồi giới hạn length |
| Client được phép gửi **regex pattern** | Quyền/tính năng rõ ràng, engine phù hợp, resource quotas, kiểm soát complexity |

Một field có tên `pattern` hoặc `filter` không tự chứng minh nó là code; cần xem hợp đồng API và các lệnh gọi `new RegExp(...)`, `Pattern.compile(...)`, `re.compile(...)`, `regexp.Compile(...)`, rule engines hoặc framework validation DSL.

## 14. ReDoS: regex validation có thể trở thành điểm tiêu tốn CPU

**Regular Expression Denial of Service (ReDoS)** là tình huống regex engine phải thử quá nhiều khả năng match đối với một input nhất định, khiến thời gian xử lý tăng mạnh. Nó thường liên quan đến **backtracking regex engines** và các pattern có nhiều cách chia cùng một đoạn dữ liệu, đặc biệt khi cuối chuỗi khiến match thất bại.

Ví dụ pattern dùng cho mục đích học thuật:

```regex
^(a+)+$
```

Biểu thức có **quantifier lồng nhau**: một hoặc nhiều chữ `a`, rồi lặp lại nhóm đó một hoặc nhiều lần. Với một số backtracking engines, chuỗi gồm nhiều `a` theo sau bởi một ký tự không khớp có thể kích hoạt nhiều cách phân chia trước khi xác định thất bại.

**Không dùng chuỗi dài để “thử xem server có treo không”**. Chỉ cần phân tích pattern, dùng test ngắn trong môi trường cô lập và kiểm tra thuật toán/engine. Không chạy benchmark tấn công trên production hoặc CI dùng chung mà không có resource budget.

### So sánh một pattern có ambiguity với grammar hẹp

```regex
# Minh họa rủi ro trên một số backtracking engines:
^(a+)+$

# Mã chỉ có chữ a, độ dài tối đa 32:
^a{1,32}$
```

Pattern thứ hai có giới hạn chặt và không có sự lồng ghép quantifier tương tự. Nhưng `^...$` vẫn cần hiểu semantics của engine/full match. **Không nhầm “ít backtracking hơn” với “đã validate toàn chuỗi đúng”**.

### Những dấu hiệu dễ tạo ReDoS

- Quantifier lồng: `(x+)+`, `(x*)*` hoặc các biến thể tương tự.
- Nhiều lựa chọn chồng lấp, ví dụ các nhánh có thể match cùng tiền tố rồi bị lặp.
- Wildcard và lookaround/backreference phức tạp, nhất là khi đầu vào dài.
- Regex pattern **do user điều khiển** được compile trên server.
- Áp regex lên raw request body rất lớn hoặc dữ liệu chưa giới hạn.
- Chạy hàng trăm regex patterns cho mỗi request, ngay cả khi mỗi pattern riêng không nghiêm trọng.

Không phải mọi regex có `+`, `*` hay alternative đều gây ReDoS; rủi ro phụ thuộc **cấu trúc pattern, engine, input và độ dài**. Đừng áp quy tắc máy móc “thấy quantifier là xấu”.

## 15. Thiết kế allowlist giảm cả lỗi cú pháp lẫn nguy cơ ReDoS

Một allowlist cho opaque ID thường có đặc tính:

1. **Character class đơn giản**, chẳng hạn `[A-Za-z0-9_-]`.
2. **Quantifier có giới hạn**, chẳng hạn `{1,32}`.
3. **Full match**, không phải substring.
4. **Không có backreference, nested quantifier hoặc alternative chồng lấp** khi không cần thiết.
5. **Input type/length limits** trước regex.
6. **Không biên dịch pattern từ raw user data**.
7. **Regression tests** cho newline, Unicode, độ dài và input không hợp lệ.

### Ví dụ slug có cấu trúc rõ hơn

Một slug ASCII lowercase với dấu gạch ngang **chỉ nằm giữa các nhóm chữ/số**:

```regex
[a-z0-9]+(?:-[a-z0-9]+)*
```

Pattern này thể hiện grammar:

```text
slug := group ("-" group)*
group := one-or-more lowercase ASCII letters or digits
```

Nó chấp nhận `report-2026` nhưng không chấp nhận `-report`, `report-` hoặc `report--2026`. Tuy nhiên nếu không giới hạn tổng chiều dài, giá trị rất dài vẫn có thể tiêu thụ tài nguyên. Không nên chỉ thêm `{1,64}` cho nhóm con rồi nghĩ tổng string đã được giới hạn.

Trong code, nên **kiểm tra total length riêng** và dùng full match:

```python
import re

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

def valid_slug(value: object) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and SLUG.fullmatch(value) is not None
    )

assert valid_slug("report-2026")
assert not valid_slug("--report")
assert not valid_slug("report--2026")
assert not valid_slug("report-")
assert not valid_slug("r" * 65)
```

Trong JavaScript, `$` có bẫy newline cuối đã nêu; với Python `fullmatch` ở trên tránh vấn đề đó.

### Phân biệt giới hạn thuật toán và timeout

Một engine kiểu RE2 kiểm soát complexity theo model hỗ trợ; một regex backtracking có thể cần **review pattern và giới hạn input**. Timeout có thể là lớp defense in depth, nhưng một timeout ở request handler **không nhất thiết dừng được regex engine đang chạy đồng bộ**, đặc biệt với runtime event-loop. Với untrusted patterns, cân nhắc engine tuyến tính, process isolation, input/pattern limits, CPU quotas và cancellation được kiểm chứng.

**Không giải quyết ReDoS chỉ bằng “giảm timeout từ 10 giây còn 1 giây”** nếu một regex đồng bộ vẫn giữ CPU trong cùng process. Hãy sửa grammar/pattern và kiểm soát engine trước.

## 16. Allowlists theo từng sink: regex không bao giờ thay cơ chế tách code/data

| Sink | Regex có thể giúp | Biện pháp bắt buộc theo ngữ cảnh |
| --- | --- | --- |
| SQL value | Kiểu/độ dài của search term hoặc ID | Prepared statement/bind parameter |
| SQL identifier | Chọn key thuộc grammar | Map **enum sang identifier literal**, không bind identifier như value |
| NoSQL filter | Kiểu dữ liệu của search field | Query builder và kiểm soát operator/field, không truyền raw filter object |
| Shell/process | Giới hạn một opaque filename/key | Tránh shell string; fixed executable + argv; kiểm tra option injection |
| HTML text | Độ dài/kiểu của tên hiển thị | Contextual output encoding/text node |
| Rich HTML | Validation size/contract | HTML sanitizer có parser + allowlist tag/attribute/URL |
| URL | Có thể giới hạn route key | URL parser + scheme/host/port/path policy |
| Template/expression | Giới hạn business key | Trusted source + context values, hoặc DSL sandbox được duyệt |
| Regex pattern | Giới hạn literal hoặc pattern size | Không cho arbitrary pattern khi không cần; escape literal/giới hạn engine |
| CSV spreadsheet | Giới hạn loại field | CSV writer và text-cell/formula policy riêng |
| Log | Opaque ID schema | Structured logger/escaping và bảo vệ event metadata |

Ví dụ: một bình luận `hello` vượt qua pattern `[a-z]+`. Điều đó **không chứng minh** an toàn nếu server ghép nó thành shell command. Tương tự, một đoạn HTML chứa dấu `<` có thể **hợp lệ theo nghiệp vụ**; cố dùng regex cấm mọi dấu ngoặc nhọn không thay HTML sanitizer/output encoding.

### Cách ưu tiên khi sửa một lỗ hổng

Nếu phát hiện input bị ghép vào interpreter source, ưu tiên **đổi cách xây source**:

```js
// KHÔNG AN TOÀN: một giá trị đã qua allowlist vẫn không nên
// được nội suy vào SQL literal bằng nối chuỗi.
const sqlUnsafe = "SELECT * FROM orders WHERE reference='" + ref + "'";

// An toàn hơn: dữ liệu được truyền qua parameter, không thành SQL syntax.
const rows = await db.query(
  "SELECT id, status FROM orders WHERE reference = $1",
  [ref]
);
```

Regex allowlist cho `ref` có thể được giữ lại **nếu contract cần**. Nhưng bản sửa chống SQL injection là **parameterization**, không phải một regex được coi như hàng rào duy nhất.

## 17. Trường dữ liệu có cấu trúc: hãy dùng parser và schema chuyên dụng

Một biểu thức chính quy có thể là công cụ tốt cho một field ngắn, nhưng không phải parser thích hợp cho mọi cú pháp:

### URL

URL có scheme, authority, username/password, hostname, port, path, query, fragment, percent encoding, Unicode và redirect behavior. Thay vì `url.startsWith("https://docs.example.org")` hay một regex tự tách URL:

```js
function approvedDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("INVALID_URL");
  }
  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.org" ||
      url.port !== "" ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}
```

URL parser làm rõ **hostname thật**; regex ký tự đơn giản không giải quyết open redirects, DNS/IP policy nếu server fetch URL hoặc object authorization ở endpoint đích.

### Email

Email addresses có cú pháp, Unicode/IDN và hành vi delivery phức tạp. Regex email tự viết thường **quá hẹp hoặc quá rộng**. Dùng validator/parser được duy trì phù hợp contract, giới hạn length và kiểm chứng ownership bằng một luồng xác nhận nếu business yêu cầu. “Khớp regex email” không có nghĩa mailbox tồn tại hoặc người gọi sở hữu địa chỉ.

### Date/time

Một regex `[0-9]{4}-[0-9]{2}-[0-9]{2}` có thể match `2026-99-99`. Chỉ sau khi parse date và kiểm tra calendar/zone logic mới biết ngày có hợp lệ. Nếu API cần ISO date, có thể dùng regex để giới hạn shape trước parser, nhưng **parser và business policy** quyết định ý nghĩa.

### IP address, host và file paths

IP có IPv4/IPv6, vùng đặc biệt, biểu diễn canonical và subnet policy. File path có separators, symlinks, case rules, traversal và filesystem semantics. Hãy sử dụng **thư viện parser/resolver + authorization** phù hợp; một regex cho “chỉ chữ-số và slash” không thay việc kiểm tra đường dẫn có nằm trong root và người gọi có quyền.

### Dữ liệu text tự do

Tên người, thông tin hỗ trợ, tiếng Việt và bình luận thường không phù hợp regex ASCII-only. Nếu chỉ cần ngăn control characters hoặc bảo vệ output, hãy dùng **validation theo data contract và output encoding tại sink**, không triệt tiêu ký tự hợp lệ.

## 18. Canonicalization: validate và dùng cùng một biểu diễn

Một input có thể đi qua nhiều bước:

```text
Raw bytes → HTTP parsing → decoding → normalization → validation
    → storage/lookup → authorization → output serialization
```

Nếu ứng dụng validate **trước khi decode** rồi dùng chuỗi đã decode, có thể phát sinh ký tự mà allowlist chưa kiểm tra. Nhưng “decode liên tục cho đến khi không còn `%`” cũng nguy hiểm: một tầng sau có thể đổi nghĩa dữ liệu không theo contract.

**Chính sách đúng**:

1. Quy định nguồn input là query, path, JSON string, form field hay file metadata.
2. Xác định parser nào chịu trách nhiệm percent decoding, Unicode normalization hoặc case folding.
3. Áp schema/regex lên **giá trị canonical được chọn để sử dụng**.
4. Nếu service khác nhận dữ liệu đã transform, không giả định validation cũ thay validation tại sink mới.
5. Đảm bảo lookup, unique constraints và authorization dùng cùng representation đã được quyết định.

### Không “sửa” input bằng phép xóa ký tự vô điều kiện

```js
// Anti-pattern nếu dùng làm giải pháp bảo mật chung:
const cleaned = untrusted.replace(/[^a-z0-9]/gi, "");
```

Đây là **biến đổi dữ liệu**, không phải xác minh input có hợp lệ theo contract. Nó có thể biến hai giá trị khác nhau thành cùng một mã, che giấu dấu hiệu input bất thường hoặc tạo collision trong identity. Với ID/slug, thường tốt hơn là **reject** nếu sai grammar; với dữ liệu text, chỉ normalize theo yêu cầu nghiệp vụ rõ ràng và vẫn bảo vệ sink.

### Những điểm cần test

- Chuỗi có URL percent-encoding và dạng sau khi API framework decode.
- Unicode composed/decomposed; case folding và kết quả database comparison.
- Newline cuối, CRLF, tab, NUL và dấu cách vô hình.
- Giá trị có dạng hợp lệ sau normalization nhưng ban đầu không hợp lệ: policy có cho không?
- Dữ liệu đã canonicalize được chuyển tới queue/worker và được parse lần nữa.

## 19. Client-side allowlist không thay validation trên server

Một HTML form có `pattern` hoặc JavaScript code dùng cùng regex với backend giúp **phản hồi sớm**:

```html
<label for="reference">Mã đơn hàng</label>
<input
  id="reference"
  name="reference"
  required
  maxlength="32"
  pattern="[A-Za-z0-9_-]{1,32}"
/>
```

Đó là **UX validation**. Client HTTP khác, automation, mobile app, webhook hoặc request được sửa vẫn có thể gửi dữ liệu không qua form. Server cần **tự thực thi schema + regex/full-match**.

Đồng thời, HTML pattern và regex ở một số backend có thể khác nhau về syntax, Unicode hoặc anchoring. Chia sẻ một schema có thể cải thiện consistency nhưng không được suy rằng **hai regex engines có cùng semantics**. Regression tests nên có các case chung chạy qua cả frontend và server, đặc biệt về newline, Unicode và giá trị rỗng.

### Không dùng disabled button làm kiểm soát

Một nút “Submit” chỉ được bật khi regex match không thay quyền gọi API. Server cũng cần authentication, rate limiting, field size limits và object authorization nếu thao tác ảnh hưởng tài nguyên.

### Validator trả `true` chỉ xác nhận một điều kiện

`true` từ regex allowlist nghĩa là: **string thuộc một tập ký tự/shape** theo engine/config đang chạy. Nó **không có nghĩa** tên chưa trùng, object tồn tại, user có quyền, mã chưa hết hạn hay dữ liệu sẽ được sử dụng an toàn trong một interpreter.

## 20. Fail closed, lỗi validation và những giá trị “trông hợp lệ” nhưng vẫn nguy hiểm

Với một field như opaque ID, nên từ chối rõ ràng input sai kiểu, quá dài hoặc không khớp toàn bộ grammar:

```ts
type ParseResult =
  | { ok: true; value: string }
  | { ok: false; error: "INVALID_ID" };

function parseOrderRef(input: unknown): ParseResult {
  if (typeof input !== "string" || input.length > 32) {
    return { ok: false, error: "INVALID_ID" };
  }

  const match = /^[A-Za-z0-9_-]{1,32}$/u.exec(input);
  if (!match || match[0].length !== input.length) {
    return { ok: false, error: "INVALID_ID" };
  }
  return { ok: true, value: input };
}
```

### Sau validation không được mặc định “đã an toàn”

| Giá trị qua regex | Vì sao vẫn cần kiểm tra khác? |
| --- | --- |
| `admin` | Có thể là tên dành riêng hoặc quyền do hệ thống quản lý |
| `another-tenant-id` | Đúng grammar nhưng không thuộc quyền principal |
| `-version` | Hợp lệ trong `[A-Za-z0-9_-]+` nhưng có thể bị parser dòng lệnh hiểu là **option** |
| `report_2026` | Trong SQL `LIKE`, dấu `_` có ngữ nghĩa wildcard nếu được dùng như pattern |
| `docs-example-org` | Không phải URL hợp lệ; không được dùng regex identifier thay URL parser |
| `safe` | Vẫn có thể bị ghép vào template/expression source thay vì context |
| `01` | Có thể được chấp nhận về shape nhưng khác canonical ID `1` khi parse số |
| `20269999` | Trông như chuỗi chữ số nhưng không phải một ngày hợp lệ |

**Một trường hợp đặc biệt:** khi dùng SQL `LIKE`, ngay cả prepared statement cũng không “vô hiệu” ý nghĩa của wildcard `%` và `_` trong **giá trị pattern**. Đó không phải SQL syntax injection khi parameter binding đúng, nhưng có thể làm truy vấn rộng hơn ý định. Nếu tính năng cần *literal substring search*, hãy escape wildcard theo đúng SQL dialect/API hoặc dùng tìm kiếm cấu trúc phù hợp, không dùng regex allowlist làm lời giải mặc định.

### Quy tắc lỗi

- **Sai kiểu/độ dài/grammar**: trả lỗi `400`/`422` theo API contract; không thực hiện side effect.
- **Đúng grammar, sai quyền**: trả `403`/`404` theo chính sách bảo vệ tài nguyên, không coi đó là lỗi regex.
- **Đúng grammar, giá trị không tồn tại/hết hạn**: phản hồi nghiệp vụ phù hợp.
- **Regex engine lỗi hoặc timeout**: không chuyển thành `ALLOW`; đối với action bảo mật, phải xử lý theo fail-closed policy.
- **Input quá lớn**: chặn từ gateway/streaming parser nếu cần, trước khi cấp phát và chạy regex trên toàn bộ payload.

Không nên **log raw input nhạy cảm** trong thông báo lỗi chỉ vì regex không khớp. Một attacker có thể đưa newline/secret vào field sai grammar. Lỗi công khai nên dùng mã ổn định; log dùng structured fields đã giới hạn và encode đúng.

## 21. Ma trận kiểm thử regex allowlist

Một regex phải được kiểm tra **đúng với mọi biến thể input mà một client có thể gửi**, không chỉ vài mẫu ngắn do developer tự gõ.

### Ma trận cho opaque ID `[A-Za-z0-9_-]{1,32}`

| Test case | Input | Kỳ vọng |
| --- | --- | --- |
| Chuỗi chữ thường | `order_17` | Chấp nhận |
| Chữ hoa và số | `ORDER-2026` | Chấp nhận |
| Độ dài nhỏ nhất | `A` | Chấp nhận |
| Độ dài tối đa | 32 ký tự thuộc allowlist | Chấp nhận |
| Rỗng | `""` | Từ chối |
| Thiếu field | `undefined`/không có key | Từ chối nếu required |
| Null | `null` | Từ chối |
| Object/array | `{}` / `[]` | Từ chối, không ép chuỗi ngầm |
| Số thay string | `123` | Từ chối nếu contract chỉ cho JSON string |
| Quá dài | 33 ký tự hợp lệ | Từ chối |
| Khoảng trắng đầu/cuối | `" a"`, `"a "` | Từ chối, không tự trim nếu contract không cho |
| Dấu slash/backslash | `a/b` hoặc `a\b` | Từ chối |
| Dấu nháy | `a"b` hoặc `a'b` | Từ chối cho ID contract này |
| LF cuối | `"abc\n"` | Từ chối; kiểm tra bẫy `$` |
| CRLF giữa chuỗi | `"abc\r\nDEF"` | Từ chối |
| Tab/NUL | `"a\tb"`, `"a\0b"` | Từ chối |
| Emoji | `"a🙂b"` | Từ chối cho ASCII ID |
| Unicode chữ có dấu | `"đơn_hàng"` | Từ chối cho ASCII ID, **không áp cho mọi tên hiển thị** |
| Fullwidth character | Ký tự Unicode nhìn giống ASCII | Theo normalization policy, không bypass grammar |
| Multiline flag | Pattern nhầm bật `m` | Không chấp nhận một dòng con hợp lệ |
| JavaScript global flag | Regex dùng `g` lặp nhiều lần | Test cho tính ổn định, tránh lastIndex state |
| Pattern injection | User literal `a.b` | Không được biến thành wildcard nếu chỉ tìm literal |
| Giá trị hợp lệ nhưng trái quyền | ID của tenant khác | Authorization deny |
| Giá trị hợp lệ tới SQL/shell | ID nằm trong allowlist | SQL parameter / fixed argv vẫn bắt buộc |

### Ma trận cho slug có dấu gạch ngang ở giữa

| Input | Kỳ vọng | Lý do |
| --- | --- | --- |
| `report` | Chấp nhận | Một nhóm chữ hợp lệ |
| `report-2026` | Chấp nhận | Hai nhóm phân cách bằng một dấu `-` |
| `a1-b2-c3` | Chấp nhận | Nhiều nhóm hợp lệ |
| `-report` | Từ chối | Dấu `-` ở đầu |
| `report-` | Từ chối | Dấu `-` ở cuối |
| `report--2026` | Từ chối | Nhóm rỗng giữa hai dấu `-` |
| `Report` | Từ chối nếu policy lowercase | Chữ hoa ngoài contract |
| `report_2026` | Từ chối nếu policy slug không cho `_` | Không được lẫn ID grammar với slug grammar |
| `r` lặp quá giới hạn | Từ chối | Tổng độ dài vượt quota |

### Ma trận cho Regex pattern/engine

| Kiểu thử | Kỳ vọng |
| --- | --- |
| Đầu vào không có metacharacters | Kết quả theo business contract |
| Literal chứa `.`/`*`/`[` | Không vô tình thay ý nghĩa pattern |
| Pattern có nested quantifiers | Không đưa vào runtime critical path mà chưa review |
| Pattern có optional/overlapping branches | Review ambiguity và chi phí trên input thất bại |
| Input rất dài | Bị chặn theo size trước regex |
| Engine/version đổi | Test lại syntax, Unicode, anchors và performance |
| Pattern từ user | Chỉ chạy qua tính năng được phân quyền, engine và quota phù hợp |

**Không chỉ đo thời gian:** một regex sai semantics nhưng chạy rất nhanh vẫn có thể cho phép giá trị ngoài hợp đồng. Bộ test nên ưu tiên **đúng tập giá trị** và **không làm input trở thành source**, sau đó mới đánh giá độ phức tạp.

## 22. Node.js unit tests: bắt lỗi full-match và stateful regex

Ví dụ sử dụng `node:test` và `node:assert/strict`, không cần network:

```js
import assert from "node:assert/strict";
import test from "node:test";

const OPAQUE_ID = /^[A-Za-z0-9_-]{1,32}$/u;

function validId(value) {
  if (typeof value !== "string" || value.length > 32) return false;
  const match = OPAQUE_ID.exec(value);
  return match !== null && match[0].length === value.length;
}

test("chấp nhận các giá trị biên hợp lệ", () => {
  assert.equal(validId("A"), true);
  assert.equal(validId("A".repeat(32)), true);
  assert.equal(validId("Order_2026-17"), true);
});

test("từ chối chuỗi rỗng, quá dài, sai kiểu", () => {
  assert.equal(validId(""), false);
  assert.equal(validId("A".repeat(33)), false);
  assert.equal(validId(null), false);
  assert.equal(validId(123), false);
  assert.equal(validId({ id: "A" }), false);
});

test("từ chối whitespace, CR/LF và Unicode ngoài contract", () => {
  for (const value of [
    " A", "A ", "A\n", "A\r\n", "A\tB",
    "A/B", "đơn", "A🙂", "A\u0000B",
  ]) {
    assert.equal(validId(value), false, value);
  }
});

test("cùng một input, mỗi lần validation phải cho cùng kết quả", () => {
  for (let i = 0; i < 20; i++) {
    assert.equal(validId("A_B-9"), true);
    assert.equal(validId("bad value"), false);
  }
});
```

Test `"A\n"` đặc biệt hữu ích để phát hiện trường hợp `$` được hiểu “ngay trước final line terminator”. Test lặp giúp phát hiện nếu ai đó thêm cờ `g`/`y` cho regex dùng chung mà không xử lý `lastIndex`.

### Test cho literal search, không cho syntax injection

```js
function escapeRegexLiteral(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function literalContains(haystack, needle) {
  if (typeof needle !== "string" || needle.length > 100) {
    throw new Error("INVALID_NEEDLE");
  }
  // Nếu chỉ cần literal, String.includes đơn giản hơn regex.
  return haystack.includes(needle);
}

test("dấu chấm trong literal không phải wildcard", () => {
  assert.equal(literalContains("a.b", "a.b"), true);
  assert.equal(literalContains("axb", "a.b"), false);
  const re = new RegExp(escapeRegexLiteral("a.b"), "u");
  assert.equal(re.test("axb"), false);
});
```

**Ưu tiên `String.includes` cho literal search**. Việc giữ `escapeRegexLiteral` trong test chỉ để chứng minh nếu phải dùng regex thì các metacharacters không được giữ vai trò cú pháp. Test nên bổ sung nguồn input kiểu object/null nếu function public nhận dữ liệu trực tiếp.

## 23. Python unit tests: phân biệt search, match và fullmatch

```python
import re

ID = re.compile(r"[A-Za-z0-9_-]{1,32}")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

def valid_id(value: object) -> bool:
    return isinstance(value, str) and ID.fullmatch(value) is not None

def valid_slug(value: object) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and SLUG.fullmatch(value) is not None
    )

def test_id_boundaries() -> None:
    assert valid_id("A")
    assert valid_id("A" * 32)
    assert not valid_id("")
    assert not valid_id("A" * 33)
    assert not valid_id("a\n")
    assert not valid_id("a\r\nb")
    assert not valid_id("a b")
    assert not valid_id("đơn")
    assert not valid_id(None)

def test_slug_grammar() -> None:
    assert valid_slug("report-2026")
    assert valid_slug("a")
    for value in ["-a", "a-", "a--b", "A", "a_b", "a" * 65]:
        assert not valid_slug(value)

def test_substring_matching_is_not_validation() -> None:
    assert ID.search(" a ") is not None
    assert ID.match("a\nforged") is not None
    assert ID.fullmatch(" a ") is None
    assert ID.fullmatch("a\nforged") is None

def test_normalization_policy_is_explicit() -> None:
    import unicodedata

    raw = "e\u0301"   # e + combining accent.
    normalized = unicodedata.normalize("NFC", raw)
    assert raw != normalized
    assert not valid_id(raw)
    assert not valid_id(normalized)  # ASCII-only field này không cho é.
```

Các hàm `test_*` có thể được chạy bằng pytest trong project sử dụng pytest. Ví dụ intentionally minh họa một **ID ASCII-only**: không suy rằng `é` phải bị loại khỏi tên người, slug quốc tế hay địa danh. Với các contract khác, test phải thay đổi.

### Tại sao test boundary quan trọng hơn danh sách payload tấn công?

Nếu regex validation có lỗi ở **full-match**, chỉ cần test `"a\n"` hoặc `" a "` đã chứng minh bug — không cần payload khai thác SQL/shell/XSS. Nếu dữ liệu sau khi khớp bị ghép vào interpreter source, sửa **parser boundary** và thêm integration test tại sink; không đẩy toàn bộ trách nhiệm sang regex.

## 24. Integration tests và property-based testing: chứng minh invariant

Một regex allowlist thường nằm giữa **HTTP parser**, schema validator, business service, database và output formatter. Unit test kiểm tra pattern đúng là cần thiết, nhưng chưa chứng minh toàn bộ endpoint có bảo vệ đúng.

### Các bước integration test cho một API nhận order reference

1. Gửi request hợp lệ từ HTTP client trực tiếp, **không đi qua frontend validation**.
2. Gửi input sai kiểu như `null`, number, object/array; kiểm tra API reject, không ép kiểu âm thầm.
3. Gửi chuỗi rỗng, 33 ký tự, khoảng trắng, newline cuối, CRLF và Unicode ngoài contract.
4. Kiểm tra server **không ghi database, không publish queue, không gọi shell/renderer** khi request bị reject.
5. Gửi ID đúng grammar nhưng không thuộc user/tenant; kiểm tra authorization deny.
6. Gửi ID đúng grammar nhưng không tồn tại; xác minh lỗi nghiệp vụ chứ không phải “regex đã bảo đảm ID tồn tại”.
7. Nếu field được dùng trong SQL, xác minh prepared statement/query API nhận ID như **value**, không là SQL source.
8. Nếu field được chuyển tới worker khác, kiểm tra worker vẫn hiểu **field contract** và dùng ID đúng quyền/đúng ngữ cảnh.
9. Kiểm tra response/log không phản chiếu raw invalid input thành HTML hoặc tạo log forging.

### Sơ đồ test toàn tuyến

```mermaid
flowchart LR
    A["Test HTTP client"] --> B["API parse và schema"]
    B --> C["Regex fullmatch / enum"]
    C --> D["Authorization"]
    D --> E["DB/service với API an toàn"]
    E --> F["Response/log có encoding"]
    A -.-> N["Các ca null, CRLF, Unicode, quá dài"]
    N --> B
    E -.-> S["Spy side effects / tenant fixtures"]
```

### Property-based testing

Thay vì chỉ chọn một số input bằng tay, có thể sinh **nhiều chuỗi ngắn và có giới hạn**:

- Mọi string được tạo bằng ký tự trong allowlist, độ dài 1–32, phải được chấp nhận.
- Mọi string có ít nhất một ký tự **ngoài allowlist** phải bị từ chối, khi không có normalization policy thay đổi ngữ nghĩa.
- Empty/over-limit strings phải bị từ chối.
- Kết quả phải ổn định khi chạy cùng input nhiều lần.
- Nếu JSON input khác kiểu string thì validator không được ném lỗi xử lý không kiểm soát hoặc tự ép kiểu sai contract.

Ví dụ minh họa **kiểm tra invariant** bằng JavaScript (không phải thư viện fuzzing đầy đủ):

```js
import assert from "node:assert/strict";

const allowed = "ABCxyz019_-";
const rejectedChars = " /!<>\n\r\t";

for (let length = 1; length <= 32; length++) {
  const validValue = allowed
    .repeat(Math.ceil(length / allowed.length))
    .slice(0, length);
  assert.equal(isValidOpaqueId(validValue), true);

  for (const rejected of rejectedChars) {
    assert.equal(isValidOpaqueId(validValue + rejected), false);
  }
}

assert.equal(isValidOpaqueId("A".repeat(33)), false);
```

Ví dụ này dùng một bảng ký tự hữu hạn và số lần thử nhỏ; test production có thể sử dụng một property-based testing library được duy trì và thêm Unicode, normalization, byte limits và trường hợp boundary. Không tạo input lớn không giới hạn để “fuzz hiệu năng” trên service dùng chung.

### Rà soát hai bất biến khác nhau

**Invariant của regex:** dữ liệu chấp nhận chính xác tập giá trị/grammar đã định.

**Invariant của injection prevention:** dữ liệu đó không thể đổi cú pháp interpreter, vượt quyền, tạo side effect ngoài contract, hoặc trở thành HTML/regex/template source tùy ý. Hai điều kiện này phải có test **riêng biệt**.

## 25. Kiểm tra hiệu năng regex an toàn và phòng ReDoS trong CI

Khi một regex được sửa, cần đánh giá nguy cơ ReDoS nhưng không gây treo pipeline:

1. **Static review:** tìm nested quantifiers, alternatives chồng lấp, backreferences, unbounded wildcards và lookaround phức tạp.
2. **Giới hạn input/pattern:** chặn trường quá dài trước regex, và có quota cho các pattern được phép tự định nghĩa.
3. **Xác định engine:** Python `re`/Java/JavaScript có nhiều đặc tính backtracking; Go `regexp` theo RE2 khác về tính năng và complexity.
4. **Test có bounded inputs:** bắt đầu bằng các chuỗi rất ngắn, kiểm tra cả input khớp và gần khớp nhưng thất bại; không tự chạy “worst-case” dài để tìm ngưỡng treo trên shared runner.
5. **Isolation/timeout thực:** nếu cho user viết regex, cân nhắc process riêng và giới hạn CPU/memory, không chỉ `Promise.race` trong cùng event loop.
6. **Theo dõi production metrics:** timeout, latency tail, field sizes và số evaluations, nhưng không log raw payload nhạy cảm làm metric labels.
7. **Regression khi nâng cấp dependencies:** regex semantics và hiệu năng có thể đổi theo engine/version.

### Vì sao `Promise.race` không dừng được regex đồng bộ?

Trong Node.js, `RegExp.test` có thể chạy **đồng bộ trong JavaScript thread**. Nếu quá trình match chiếm CPU và không trả quyền điều khiển về event loop, một promise timeout lập lịch trong cùng thread **không thể can thiệp tức thời**. Đây là lý do một thiết kế hỗ trợ **pattern tùy ý từ user** cần xem xét engine giới hạn complexity hoặc cô lập công việc ở process/worker có cơ chế hủy thực sự.

### Không benchmark bằng input tấn công dài trên sản phẩm thật

Một biểu thức mang rủi ro như `^(a+)+$` chỉ cần được **nhận diện về mặt cấu trúc** và đánh giá trong môi trường nghiên cứu cô lập, dùng chuỗi ngắn có quota. Không dùng script tạo hàng trăm nghìn ký tự hoặc loops vô hạn để kiểm chứng ReDoS trên production. Mục tiêu của Step 4 là **hiểu và phòng vệ**, không phải làm nghẽn hệ thống.

## 26. Các tình huống thực tế và cách phân tích

### Tình huống A — Regex có `^` và `$` nhưng vẫn nhận LF ở cuối

Một backend JavaScript dùng `/^[A-Za-z0-9_-]{1,32}$/u.test(input)` và cho rằng đã kiểm tra toàn chuỗi.

**Phân tích:** `$` có thể match ngay trước line terminator cuối. Cần regression test `"abc\n"` và thực hiện **full-match đúng ngữ nghĩa** (kiểm tra span/length hoặc API tương đương), không bật multiline mode. Bảo vệ này độc lập với SQL/HTML context ở bước sau.

### Tình huống B — Regex cho phép tên cột bất kỳ miễn là chỉ có chữ

API lấy `sortBy` từ request, kiểm tra `^[a-z]+$` rồi nối vào `ORDER BY`.

**Phân tích:** Regex có thể loại dấu chấm phẩy nhưng vẫn cho user chọn **một cột nội bộ** hoặc một key không thuộc chức năng. Phải dùng **enum key → SQL identifier literal**, và nếu có cột hạn chế theo role, kiểm tra authorization. Regex ký tự không thay business allowlist.

### Tình huống C — Tên đơn hàng được dùng làm argument shell

Một mã `-help` khớp allowlist `[A-Za-z0-9_-]+` rồi được đưa như argument đầu tiên vào một tool có command-line options.

**Phân tích:** Dù không có shell metacharacters, dấu `-` ở đầu có thể được chương trình hiểu là option. Dùng executable/argv cố định, kiểm tra argument semantics, dùng `--` khi chương trình hỗ trợ đúng ngữ cảnh hoặc ánh xạ mã sang file/ID server-generated; tránh để dữ liệu chọn flags.

### Tình huống D — Regex email tự viết từ chối địa chỉ hợp lệ

Một hệ thống chỉ cho email gồm `[a-z]+@[a-z]+.com` và kết luận đây là “regex bảo mật”.

**Phân tích:** Policy có thể từ chối nhiều địa chỉ hợp lệ, không chứng minh mailbox có thật hoặc người dùng sở hữu nó. Dùng parser/validator phù hợp sản phẩm, domain/length rules và email verification khi cần. Bảo vệ injection ở SQL/mail header phải xử lý tại sink riêng.

### Tình huống E — User được chọn regex lọc log

Một dashboard nhận raw `pattern` từ browser và chạy regex backtracking trên hàng triệu log messages.

**Phân tích:** Đây là tính năng **chấp nhận regex source** và có thể có ReDoS. Không giải quyết bằng regex allowlist trên dữ liệu message. Nên xem xét literal search, DSL nhỏ, engine tuyến tính, pattern size/complexity limits, quota và isolation. Dashboard cũng phải có authorization và data scoping trước khi search.

### Tình huống F — Tên tiếng Việt bị loại bởi allowlist ASCII

Form nhập tên người dùng yêu cầu `[A-Za-z ]+`, nên từ chối `Nguyễn` và nhiều tên hợp lệ khác.

**Phân tích:** Đây có thể là lỗi **thiết kế contract**, không phải phòng vệ injection thành công. Sử dụng Unicode policy phù hợp, giới hạn size và control characters theo nhu cầu; khi hiển thị, dùng HTML escaping/text node, khi truy vấn DB dùng parameters. Không hi sinh dữ liệu hợp lệ để tránh sửa interpreter boundary.

### Tình huống G — Validation chạy trước khi URL decode lần hai

Một service kiểm tra chuỗi raw chỉ gồm ký tự được phép; downstream helper lại decode thêm một lớp rồi dùng kết quả khác.

**Phân tích:** Validation không còn gắn với giá trị thực sự sử dụng. Cần xác định parse/normalization contract, **validate canonical value** và tránh double decoding ngoài ý định. Với URL hoặc file paths, dùng parser/resolver chuyên dụng thay regex identifier.

### Tình huống H — Regex nhanh nhưng tài nguyên khác vẫn bị lộ

User A gửi ID của document thuộc tenant B; ID có định dạng hoàn toàn hợp lệ và regex chỉ mất rất ít CPU.

**Phân tích:** Vấn đề là **object-level authorization**, không phải ReDoS hay allowlist. Phải xác minh principal/action/resource/tenant trước khi trả dữ liệu. Regex không thể xác minh quyền sở hữu.

### Tình huống I — Một dấu chấm trong từ khóa tìm kiếm bị hiểu là wildcard

API hỗ trợ tìm chuỗi literal `a.b` nhưng dựng `new RegExp(userQuery)`.

**Phân tích:** User input đã trở thành **regex syntax**; dấu chấm được hiểu theo ngữ nghĩa regex chứ không còn là ký tự literal. Dùng `String.includes` hoặc escape metacharacters với API phù hợp. Nếu search có khả năng regex chủ đích, cần policy/quota riêng.

### Tình huống J — Dùng regex trên client, backend tin request

React form chặn username có khoảng trắng, nhưng endpoint backend lấy username trực tiếp vào DB và chỉ dựa vào code frontend.

**Phân tích:** Client không phải security boundary. Backend phải thực hiện runtime schema/full-match, kiểm tra uniqueness/authorization và parameterization. Test HTTP request trực tiếp không qua UI để xác minh.

## 27. Checklist review regex allowlist

### Đúng contract

1. Trường dữ liệu có **grammar thật sự rõ ràng** không, hay cần parser/enum thay regex?
2. Regex xuất phát từ yêu cầu về kiểu/độ dài/ký tự, không phải blacklist payload cụ thể?
3. Có định nghĩa rõ empty/missing/null và type coercion?
4. Có kiểm tra **full-string match** đúng API/engine, gồm newline cuối chuỗi?
5. Có loại bỏ cờ `m` không phù hợp và tránh `g`/`y` stateful cho validation?
6. Có kiểm tra toàn bộ **độ dài** theo đúng đơn vị cần thiết (bytes, code points, graphemes)?
7. Có tránh `*` vô ý chấp nhận chuỗi rỗng hoặc `\w`/`\d`/`\s` mở rộng ngoài policy?
8. Pattern có đơn giản, có giới hạn và giải thích được cho người review?
9. Unicode normalization, case folding, confusables và uniqueness có chính sách rõ nếu business cần?
10. Sau normalization, dữ liệu được validate/lưu/so sánh/authorize theo **cùng representation**?

### Chống injection và ReDoS

11. Regex pattern có **do code sở hữu**, không ghép raw data thành regex source?
12. Nếu user gửi literal search, có dùng string operation hoặc regex-escape literal theo engine không?
13. Nếu user được viết regex tùy ý, có identity/authorization, engine choice, pattern/input quotas và isolation?
14. Pattern có tránh nested quantifiers, ambiguous alternatives và những cấu trúc backtracking đáng ngờ khi không cần?
15. Có giới hạn kích thước request/field trước khi chạy regex và trước các xử lý tốn tài nguyên?
16. Timeout/cancellation có **thực sự dừng** regex engine trong runtime đang chạy không?
17. Giá trị đã qua regex có vẫn được dùng như **data** trong SQL, NoSQL, shell argv, template và output DOM?
18. Field `sortBy`/`operator`/`templateKey` có dùng enum/mapping sang literal của code thay vì cho raw string quyết định cấu trúc?
19. Authorization có kiểm tra principal, action, object và tenant **sau khi xác minh format** không?

### Test và vận hành

20. Unit tests có đủ valid/invalid/boundary/type/newline/Unicode cases?
21. Regression tests có bắt được khác biệt giữa `search`, `match` và `fullmatch` trong ngôn ngữ đang dùng?
22. Có test input có dấu regex metacharacters khi tính năng chỉ cần literal search?
23. Có test repeated calls để phát hiện stateful regex và concurrency issues?
24. Integration tests có gửi request **không qua frontend**, kiểm tra không có side effects khi reject?
25. Có test authorization khi ID đúng format nhưng sai tenant hoặc không được phép?
26. Có kiểm thử sự nhất quán frontend/backend khi dùng regex engines khác nhau?
27. Có bảo vệ logging/error response khỏi raw secrets, newline injection và payload quá dài không?
28. Khi update runtime/regex engine/schema, có chạy regression tests và review lại performance?
29. Báo cáo QA có ghi rõ engine, version, regex flags, input bounds và phạm vi test thay vì chỉ nói “regex pass”?

## 28. Tổng kết

**Regex allowlist là công cụ mô tả dữ liệu hợp lệ theo grammar**, hiệu quả nhất khi field ngắn, đơn giản, được định nghĩa rõ như opaque ID, slug hoặc mã nghiệp vụ. Nó không phải một bộ lọc “mọi ký tự nguy hiểm” cho mọi ngôn ngữ và mọi interpreter.

Một thiết kế đúng nên kết hợp:

- **Hợp đồng rõ:** kiểu, tập ký tự, độ dài, Unicode/normalization và chính sách giá trị rỗng.
- **Full match đúng engine:** Python `re.fullmatch`, Java `Matcher.matches()`, JavaScript kiểm tra toàn span hoặc API tương đương, Go regexp với full-span/anchors.
- **Regex an toàn về hiệu năng:** pattern đơn giản, bounded input, tránh backtracking mơ hồ, không nhận arbitrary regex pattern nếu không cần.
- **Phân biệt literal và pattern source:** khi user chỉ cung cấp từ khóa tìm kiếm, không cho họ điều khiển regex syntax.
- **Parser chuyên dụng khi cần:** URL, email, file path, date, HTML và structured formats không nên bị ép vào một regex đơn giản.
- **Phòng vệ tại sink:** SQL parameterization, fixed executable + argv, trusted template source, contextual output encoding và authorization.
- **Test nhiều tầng:** valid/invalid edge cases, multiline/newline, Unicode, client bypass, ReDoS review và side effects.

**Ghi nhớ:** *Regex allowlist trả lời câu hỏi “chuỗi này có đúng hình dạng được phép không?” — không trả lời “chuỗi này có quyền gì và liệu parser tiếp theo sẽ hiểu nó như dữ liệu hay lệnh?”.* Một regex tốt phải được đặt trong một thiết kế dữ liệu có hợp đồng, parser boundary an toàn và kiểm thử hồi quy theo ngữ cảnh.
