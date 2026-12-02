# Regular expression injection: không để dữ liệu trở thành cú pháp regex

## 1. Regular expression injection là gì?

**Regular expression (regex)** là một ngôn ngữ mô tả mẫu văn bản. Ứng dụng dùng regex để xác thực định dạng đầu vào, tìm kiếm, lọc dữ liệu, tách trường và thay thế chuỗi. Các ký tự như `.`, `*`, `+`, `?`, `|`, `(`, `[`, `^` và `$` mang ý nghĩa **cú pháp regex**, không nhất thiết là ký tự dữ liệu thông thường.

**Regular expression injection** xảy ra khi giá trị từ nguồn không tin cậy được đưa vào **regex pattern source** mà không giữ ranh giới dữ liệu/cú pháp, khiến người gửi có thể thay đổi ý nghĩa biểu thức. Một ứng dụng chỉ cần so khớp tên tài khoản, mã đơn hàng hoặc cụm từ tìm kiếm có thể vô tình cho người dùng quyết định **alternation, quantifier, grouping, anchor hoặc character class**.

Ví dụ: backend muốn kiểm tra một username có trùng đúng chuỗi người gọi nhập. Code nối chuỗi đó vào `new RegExp("^" + input + "$")`. Nếu input chứa `|` hoặc `.*`, nó không còn là một tên cần so khớp mà có thể trở thành **một phần chương trình so khớp**.

Chương **Regex và ReDoS** thuộc mô-đun **Injection Prevention** nghiên cứu hai mối nguy có liên hệ nhưng không đồng nhất:

- **Regex injection:** người dùng kiểm soát cú pháp regex ngoài hợp đồng, làm mở rộng/thu hẹp điều kiện hoặc thay đổi dữ liệu được chọn.
- **Regular Expression Denial of Service (ReDoS):** quá trình so khớp tiêu tốn CPU/thời gian bất thường, thường liên quan mẫu có khả năng backtracking quá mức và input được chọn phù hợp.

Regex injection **có thể dẫn tới ReDoS** nếu người gửi tạo được pattern đắt đỏ, nhưng một regex **cố định** vẫn có thể có ReDoS khi nhận input đối kháng. Vì vậy, **escaping dữ liệu để tránh regex injection không tự sửa được mọi lỗi ReDoS**.

### Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Xác định chỗ nào input được đối xử là **literal value**, chỗ nào được biên dịch như **regex pattern**.
2. Phân biệt ảnh hưởng của alternation, grouping, quantifier, anchor, flag và các cú pháp regex khác.
3. Thay regex động bằng **so sánh chuỗi**, `includes`, `startsWith`, `endsWith` hoặc mẫu cố định khi nghiệp vụ không cần regex.
4. Nếu phải chèn một literal vào pattern, sử dụng **API escape theo đúng regex engine** như JavaScript `RegExp.escape`, Java `Pattern.quote`, Python `re.escape` và .NET `Regex.Escape`.
5. Hiểu sự khác nhau giữa escaping pattern, escaping replacement string, input validation và authorization.
6. Đánh giá rủi ro hiệu năng khi dùng regex do người dùng soạn hoặc regex cố định có backtracking xấu.
7. Thiết kế regression tests chứng minh input đặc biệt không thể đổi logic lựa chọn, đồng thời giới hạn tài nguyên.

## 2. Data và regex source khác nhau ở đâu?

Với một chức năng tìm kiếm tên sản phẩm, dữ liệu có thể là:

```text
Cụm từ người dùng muốn tìm:
    C++ (Beginner)

Ý nghĩa nghiệp vụ:
    Tìm đúng chuỗi ký tự C++ (Beginner)

Ý nghĩa nếu chuyển trực tiếp thành regex:
    +  là quantifier
    ( ) là group
    các dấu + liên tiếp có thể làm pattern không hợp lệ
```

Một số ký tự regex phổ biến:

| Ký tự / cấu trúc | Ý nghĩa thông thường trong nhiều regex engine | Rủi ro khi đến từ input |
| --- | --- | --- |
| `.` | Đại diện cho một ký tự theo chế độ so khớp | Input trở thành wildcard, không phải dấu chấm literal. |
| `*`, `+`, `?` | Quantifier hoặc thành phần cú pháp liên quan | Mở rộng số lần khớp; có thể gây lỗi cú pháp hoặc hiệu năng. |
| `|` | Alternation | Tách thành các nhánh so khớp ngoài chính sách. |
| `( )` | Group/capture và nhiều cấu trúc mở rộng | Thay đổi phạm vi, ưu tiên toán tử, capture hoặc điều kiện. |
| `[ ]` | Character class | Chuyển một tập ký tự thành grammar riêng. |
| `^`, `$` | Anchor, semantics tùy engine/flags | Tạo, loại bỏ hoặc thay đổi vị trí khớp. |
| `\` | Escape hoặc bắt đầu cú pháp đặc biệt | Ảnh hưởng cú pháp, backreference, class; có thể gây parse error. |
| `{m,n}` | Quantifier có khoảng lặp | Thay đổi độ rộng mẫu và chi phí so khớp. |
| `(?=...)`, `(?!...)` | Lookaround trong engine hỗ trợ | Thêm điều kiện mà ứng dụng không dự định. |
| `\1`, `\k<name>` | Backreference trong engine hỗ trợ | Thêm ràng buộc hoặc làm backtracking phức tạp hơn. |

**Lưu ý:** mỗi engine có grammar, flags và hành vi riêng. JavaScript, Java `java.util.regex`, Python `re`, .NET `Regex` và các hệ thống dùng RE2 không hỗ trợ hoàn toàn cùng một tập tính năng. Đừng xây một bộ “escape mọi regex” bằng vài lệnh replace rồi giả định dùng được trong mọi engine và mọi vị trí.

### Tách ba khái niệm

- **Pattern source:** chuỗi được biên dịch, ví dụ `"^a.*b$"`; ký tự đặc biệt mang nghĩa regex.
- **Input string:** chuỗi được đưa vào matcher để tìm/kiểm tra, ví dụ `"axxxb"`; nó không tự trở thành cú pháp regex.
- **Replacement:** chuỗi dùng để thay thế kết quả khớp; nhiều API có **ngôn ngữ placeholder riêng** như `$1` hoặc `\1`.

Chống pattern injection không tự giải quyết **replacement-string injection** hoặc các tác động của dữ liệu tại sink sau.

## 3. Trust boundary và những nguồn thường bị bỏ sót

```mermaid
flowchart TD
    A["HTTP / DB / API / config / LLM"] --> B{"Input dùng làm gì?"}
    B -->|"Nối vào pattern source"| C["Regex compiler / parser"]
    C --> D["Logic tìm kiếm, lọc, xác thực bị thay đổi"]
    D --> E["Bypass, lọc sai, exception, CPU overload"]
    B -->|"Literal value"| F["Validate length/type + so sánh trực tiếp"]
    B -->|"Literal trong pattern thật sự cần"| G["Escape theo engine và vị trí"]
    G --> H["Pattern do app quản lý"]
    H --> I["Matcher với quota/timeout tùy engine"]
    F --> J["Kết quả theo đúng hợp đồng"]
    I --> J
```

Nguồn không tin cậy có thể là:

- Query tìm kiếm, path/query parameter, JSON body, tên file, email, username.
- Dữ liệu trong database được nhập bởi khách hàng, sau đó worker đem dùng làm regex (**second-order injection**).
- Rule/filter configuration từ CMS, admin portal hoặc API đối tác.
- Log search UI, SIEM dashboard và API lọc sự kiện theo từ khóa.
- Tên trường hay expression do plugin, AI/LLM hoặc cấu hình bên ngoài sinh ra.
- Một giá trị “đã escape HTML” hoặc “đã sanitize SQL”: những thao tác đó **không chứng minh nó an toàn trong regex grammar**.

Điểm cần tìm trong code review không chỉ là `RegExp(...)`. Có thể có **regex construction gián tiếp** trong framework, bộ lọc database, công cụ chuyển đổi chuỗi, parser routes và thư viện search.

## 4. Anti-pattern: nối raw input vào biểu thức

### 4.1. JavaScript tạo regex từ tên user

```js
function unsafeExactMatch(rawUsername, candidate) {
  // KHÔNG AN TOÀN: dữ liệu raw đi vào pattern source.
  const pattern = new RegExp("^" + rawUsername + "$");
  return pattern.test(candidate);
}
```

Nếu `rawUsername` là `alice`, ứng dụng muốn khớp riêng username này. Nhưng nếu user gửi `alice|.*`, pattern trở thành:

```regex
^alice|.*$
```

Do **alternation có độ ưu tiên thấp hơn việc ghép các phần**, biểu thức trên có hai nhánh: `^alice` hoặc `.*$`. Nhánh thứ hai có thể khớp các chuỗi khác, làm thay đổi chính sách “chỉ khớp username đã nhập”.

Đây là ví dụ an toàn để **minh họa bypass logic trên dữ liệu giả**, không cần gửi payload tới dịch vụ thật. Vấn đề gốc không phải chỉ là thiếu ngoặc; nếu sửa thành `^(?:` + rawUsername + `)$` mà vẫn dùng raw source, input `|.*` vẫn mang ý nghĩa alternation/wildcard.

### 4.2. Dynamic pattern trong kiểm tra quyền

```js
// KHÔNG AN TOÀN: vai trò được lưu dạng text nhưng bị parse thành regex.
function unsafeRoleAllowed(rawExpectedRole, actualRole) {
  return new RegExp(rawExpectedRole).test(actualRole);
}
```

Nếu mục tiêu là kiểm tra role **bằng nhau**, regex làm tăng sức mạnh biểu đạt không cần thiết. Caller có thể quyết định có dùng alternation, wildcard hoặc khớp một phần hay không. Đối với **authorization**, nên dùng enum/ID từ identity layer và so sánh trực tiếp, không cho client quyết định regex.

**Cách đúng cho bài toán bằng nhau:**

```js
function isRoleAllowed(expectedRole, actualRole) {
  if (typeof expectedRole !== "string" ||
      typeof actualRole !== "string") {
    return false;
  }
  return expectedRole === actualRole;
}
```

Tuy nhiên, `expectedRole` trong một hệ thống phân quyền thật phải lấy từ **chính sách server đã xác thực**, không lấy tùy ý từ request. So sánh chuỗi có an toàn về regex injection nhưng **không tự bảo vệ authorization nếu chính sách bị user điều khiển**.

### 4.3. Pattern source từ database

```java
// KHÔNG AN TOÀN nếu keyword chứa dữ liệu do user chỉnh sửa.
String pattern = ".*" + keywordFromDatabase + ".*";
boolean matches = Pattern.compile(pattern)
                         .matcher(description)
                         .matches();
```

Dữ liệu từ database không tự thành trusted source. Nếu user có quyền sửa keyword rồi hệ thống áp nó trong batch job, lỗ hổng có thể xuất hiện **ở lần xử lý sau**. Trong Java, `String.contains(keywordFromDatabase)` thường đáp ứng đúng nhu cầu tìm literal substring hơn là regex.

## 5. Khi nào hoàn toàn không cần regex?

Lựa chọn an toàn nhất là **không dùng expression engine** nếu yêu cầu chỉ là so sánh literal.

| Nhu cầu | API nên ưu tiên | Vì sao tốt hơn regex động? |
| --- | --- | --- |
| Username/role bằng nhau | `a === b` (JS), `String.equals` (Java) | Không có grammar regex để chèn toán tử. |
| Tìm một cụm từ literal | `includes` / `contains` | Không coi `.`, `+`, `|` là metacharacters. |
| Bắt đầu bằng tiền tố | `startsWith` | Không cần dựng `^input`. |
| Kết thúc bằng hậu tố | `endsWith` | Không cần dựng `input$`. |
| Chọn một trong vài điều kiện | Enum/allowlist/rule map | Logic do code quyết định, dễ phân quyền. |
| Kiểm tra định dạng cố định | Regex **hằng số** đã review | Không compile source từ input. |
| Tìm trên dữ liệu lớn | Search API có kiểu tham số rõ ràng | Có thể tối ưu/index, không cho raw regex vượt scope. |

### Ví dụ TypeScript: tìm kiếm literal và giới hạn kích thước

```ts
export function containsLiteral(
  rawHaystack: unknown,
  rawNeedle: unknown
): boolean {
  if (typeof rawHaystack !== "string" ||
      typeof rawNeedle !== "string" ||
      rawHaystack.length > 10_000 ||
      rawNeedle.length === 0 ||
      rawNeedle.length > 128) {
    throw new Error("INVALID_SEARCH_INPUT");
  }

  return rawHaystack.includes(rawNeedle);
}
```

`containsLiteral("C++ (Beginner)", "C++")` tìm đúng ba ký tự `C++`, không diễn giải dấu `+` thành quantifier. Nếu nghiệp vụ tìm không phân biệt hoa thường, cần quyết định **locale, Unicode normalization và case folding** đúng dữ liệu của hệ thống. Việc dùng `toLowerCase()` đơn giản có giới hạn với một số ngôn ngữ; không nên lặng lẽ biến yêu cầu “so khớp tên tài khoản” thành so khớp không phân biệt chữ.

**Lưu ý:** `includes("")` trả `true` trong JavaScript; vì thế ví dụ từ chối needle rỗng theo hợp đồng, thay vì để behavior mặc định quyết định nghiệp vụ.

## 6. JavaScript: dùng RegExp.escape khi phải nội suy literal

Đôi khi giao diện thực sự cần highlight từ khóa với regex hoặc tạo một biểu thức có nhiều phần cố định. Nếu **bắt buộc** dùng regex, đoạn giá trị do user nhập phải được coi là **literal**, không phải regex fragment.

### 6.1. API chuyên dụng: RegExp.escape

JavaScript hiện đại có `RegExp.escape(string)` để tạo một chuỗi pattern biểu diễn nguyên văn input theo semantics của API. API này có thể chưa có ở một số runtime cũ, nên phải xác nhận hỗ trợ hoặc dùng **polyfill tiêu chuẩn được duy trì và kiểm thử**, không tự thay bằng một regex replace giản lược rồi mặc định tương đương.

Ví dụ minh họa có nhánh fail-closed:

```js
function makeLiteralSearchRegex(rawQuery) {
  if (typeof rawQuery !== "string" ||
      rawQuery.length < 1 ||
      rawQuery.length > 100) {
    throw new Error("INVALID_QUERY");
  }

  if (typeof RegExp.escape !== "function") {
    throw new Error("REGEXP_ESCAPE_UNAVAILABLE");
  }

  // "C++" được xử lý như ba ký tự literal, không phải syntax.
  return new RegExp(RegExp.escape(rawQuery), "gu");
}

function hasLiteralSubstring(text, rawQuery) {
  if (typeof text !== "string" || text.length > 10_000 ||
      typeof rawQuery !== "string" ||
      rawQuery.length < 1 || rawQuery.length > 100) {
    throw new Error("INVALID_SEARCH_INPUT");
  }

  // Không cần regex ở use case này; includes là đủ.
  return text.includes(rawQuery);
}
```

Trong code trên, `makeLiteralSearchRegex` hữu ích nếu tính năng sau đó cần iterator tìm vị trí khớp bằng `matchAll` hoặc `exec`. Với so khớp literal đơn thuần, `includes` vẫn là lựa chọn rõ ràng hơn.

### 6.2. Lưu ý khi dùng regex có flag `g`

Regex có `g` hoặc `y` có trạng thái `lastIndex`. Gọi `test` nhiều lần trên **cùng một instance** mà không quản lý `lastIndex` có thể cho kết quả khác nhau giữa các lần gọi, dù input không đổi.

```js
const pattern = /a/g;

pattern.test("a"); // true
pattern.test("a"); // lần tiếp theo có thể là false vì lastIndex
```

Khi chỉ cần kiểm tra boolean cho một string, tránh `g` và `y` hoặc dùng API/instance phù hợp. Không gán một regex `g` vào singleton validator rồi cho rằng nó luôn stateless.

### 6.3. Không dùng escape để biện minh cho kiểm tra quyền

Đây là hai câu hỏi khác nhau:

1. **Regex có được dựng an toàn từ literal không?** `RegExp.escape` hỗ trợ ranh giới pattern source.
2. **Caller có quyền chọn giá trị/field/loại kiểm tra đó không?** Authorization, schema và enum phải kiểm tra riêng.

Ngay cả khi một input đã được escape đúng, ứng dụng vẫn có thể trả thông tin trái quyền nếu cho người dùng tùy chọn trường dữ liệu bí mật để tìm kiếm.

## 7. Java: Pattern.quote để giữ nguyên ký tự literal

Java `java.util.regex.Pattern` có `Pattern.quote` để chuyển một chuỗi thành literal pattern. API này xử lý các ký tự đặc biệt theo semantics của Java regex, bao gồm cả những trường hợp literal chứa ký tự giống delimiter của cơ chế quote.

### 7.1. Search literal

```java
import java.util.regex.Pattern;

public final class SafeRegexSearch {
    public static boolean containsLiteral(
            String text,
            String rawTerm
    ) {
        if (text == null || rawTerm == null
                || text.length() > 10_000
                || rawTerm.isEmpty()
                || rawTerm.length() > 128) {
            throw new IllegalArgumentException("Invalid input");
        }

        // Tìm substring literal; không cần pattern động:
        return text.contains(rawTerm);
    }

    public static boolean matchesLiteralRegex(
            String candidate,
            String rawExpected
    ) {
        if (candidate == null || rawExpected == null
                || candidate.length() > 256
                || rawExpected.length() > 256) {
            throw new IllegalArgumentException("Invalid input");
        }

        Pattern pattern = Pattern.compile(
            "\\A" + Pattern.quote(rawExpected) + "\\z"
        );
        return pattern.matcher(candidate).matches();
    }
}
```

Ở đây `Pattern.quote(rawExpected)` giữ input là literal. `\\A` và `\\z` là anchor trong **chuỗi source Java** biểu diễn `\A` và `\z` ở **Java regex**, phục vụ minh họa khớp toàn bộ.

Với bài toán thật sự chỉ là hai chuỗi bằng nhau, `candidate.equals(rawExpected)` đơn giản, nhanh và rõ hơn regex. Ví dụ `Pattern.quote` nhằm minh họa cách **compose** một literal vào pattern khi tính năng yêu cầu regex.

### 7.2. Đừng nhầm Pattern.quote với escaping cho HTML hoặc SQL

`Pattern.quote` chỉ phục vụ **regex pattern** trong Java. Nó không thay thế parameterized SQL query, output encoding HTML, URL validation, shell argument separation hoặc escaping ở JavaScript/PCRE. Không mang kết quả `Pattern.quote` sang một regex engine khác mà không kiểm tra semantics.

### 7.3. Pattern.quote không làm regex xung quanh tự an toàn

Nếu code ghép input đã quote vào **một phần pattern trusted vốn rất phức tạp**, vẫn cần review cấu trúc và hiệu năng của pattern bao ngoài. Escaping ngăn user sửa syntax, nhưng nó không chứng minh engine có độ phức tạp tuyến tính.

## 8. Python: re.escape và fullmatch

Python `re.escape` tạo pattern có thể tìm literal string bằng Python regex engine.

```python
import re

def find_literal(text: str, raw_term: str) -> bool:
    if not isinstance(text, str) or not isinstance(raw_term, str):
        raise TypeError("Text and term must be strings")
    if not raw_term or len(raw_term) > 128 or len(text) > 10_000:
        raise ValueError("Invalid search input")

    # Cách đơn giản hơn cả regex nếu chỉ tìm substring:
    return raw_term in text

def find_literal_with_regex(text: str, raw_term: str) -> bool:
    if not isinstance(text, str) or not isinstance(raw_term, str):
        raise TypeError("Text and term must be strings")
    if not raw_term or len(raw_term) > 128 or len(text) > 10_000:
        raise ValueError("Invalid search input")

    compiled = re.compile(re.escape(raw_term))
    return compiled.search(text) is not None
```

Khi muốn kiểm tra **toàn bộ input** theo một regex fixed, nên dùng `re.fullmatch` thay vì `re.match` nếu nghiệp vụ không chấp nhận khớp tiền tố:

```python
import re

# Mẫu cố định do ứng dụng quản lý:
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_]{3,32}")

def is_valid_username(raw: str) -> bool:
    if not isinstance(raw, str):
        return False
    return USERNAME_PATTERN.fullmatch(raw) is not None
```

Ví dụ tránh lỗi phổ biến: `re.match` chỉ tìm từ đầu chuỗi và có thể chấp nhận phần dư phía sau; dùng `fullmatch` khi policy là toàn chuỗi phải hợp lệ. Nếu muốn Unicode username, cần thiết kế grammar, normalization và luật canonicalization riêng, không đơn giản đổi regex mà bỏ qua yêu cầu account uniqueness.

**Không dùng `re.escape` để escape replacement string** cho `re.sub`. Ngôn ngữ replacement có quy tắc khác; xem phần riêng về replacement injection.

## 9. .NET: Regex.Escape, timeout và giới hạn engine

.NET cung cấp `Regex.Escape` để quote một chuỗi literal theo grammar của `System.Text.RegularExpressions`. Nếu chỉ cần so sánh literal, `String.Equals` hoặc `String.Contains` thường thích hợp hơn.

```csharp
using System;
using System.Text.RegularExpressions;

public static class SafeRegexQuery
{
    public static bool ContainsLiteral(
        string text,
        string term
    )
    {
        if (text is null || term is null ||
            term.Length is < 1 or > 128 ||
            text.Length > 10_000)
        {
            throw new ArgumentException("Invalid search input");
        }

        string escaped = Regex.Escape(term);

        // Timeout là phòng vệ bổ sung chống xử lý quá lâu.
        return Regex.IsMatch(
            text,
            escaped,
            RegexOptions.CultureInvariant,
            TimeSpan.FromMilliseconds(100)
        );
    }
}
```

**Timeout** giới hạn ngân sách mỗi lần match trong API này, nhưng không thay thế việc giữ cấu trúc pattern an toàn, giới hạn chiều dài, giới hạn concurrency hoặc kiểm tra quyền nghiệp vụ. Giá trị 100 ms chỉ là **minh họa**, cần chọn theo workload/SLI và kiểm thử môi trường thực.

Với .NET phù hợp phiên bản, `RegexOptions.NonBacktracking` hỗ trợ một tập construct nhất định bằng cơ chế tránh backtracking cổ điển. Không giả định nó xử lý mọi feature như backreference/lookaround theo cùng cách và không dùng nó như “bật là an toàn” cho user-authored regex. Nếu pattern cần feature không được engine hỗ trợ, cần thay thiết kế/grammar hoặc engine phù hợp.

## 10. Những lỗi khi dựng pattern từ nhiều thành phần

### 10.1. Prefix/suffix do server định nghĩa

Giả sử nghiệp vụ cần tìm token dạng `prefix:ID`, với `prefix` do user chọn nhưng `ID` và dấu phân tách cố định.

Thay vì:

```js
// KHÔNG AN TOÀN: rawPrefix thay đổi syntax regex.
const pattern = new RegExp("^" + rawPrefix + ":[0-9]+$");
```

Hãy chọn một trong hai hướng:

**Hướng A — không dùng regex động:**

```js
function matchesToken(rawToken, rawPrefix) {
  if (typeof rawToken !== "string" ||
      rawToken.length > 256 ||
      typeof rawPrefix !== "string" ||
      rawPrefix.length < 1 || rawPrefix.length > 20 ||
      !/[A-Za-z]/.test(rawPrefix[0]) ||
      /[^A-Za-z0-9_-]/.test(rawPrefix)) {
    return false;
  }

  const colon = rawToken.indexOf(":");
  if (colon < 0 ||
      rawToken.slice(0, colon) !== rawPrefix) {
    return false;
  }

  const digits = rawToken.slice(colon + 1);
  return digits.length > 0 && !/[^0-9]/.test(digits);
}
```

**Hướng B — giữ input là literal khi compose:**

```js
function matchesTokenWithRegex(rawToken, rawPrefix) {
  if (typeof rawToken !== "string" ||
      rawToken.length > 256 ||
      typeof rawPrefix !== "string" ||
      rawPrefix.length < 1 || rawPrefix.length > 20) {
    return false;
  }
  if (typeof RegExp.escape !== "function") {
    throw new Error("REGEXP_ESCAPE_UNAVAILABLE");
  }

  const pattern = new RegExp(
    "^(?:" + RegExp.escape(rawPrefix) + "):[0-9]+$"
  );
  const match = pattern.exec(rawToken);
  return match !== null && match[0] === rawToken;
}
```

Hai ví dụ đều giới hạn `rawToken` và kiểm tra toàn bộ giá trị. **Đừng vô thức dựa vào `$` ở mọi flag/engine**: trong JavaScript, `$` còn có thể khớp trước một line terminator cuối ở một số trường hợp. Vì vậy hướng A không dùng anchor để kiểm tra chuỗi số, còn hướng B xác nhận `match[0] === rawToken` sau khi dùng `exec`. Hướng A cũng giới hạn grammar của prefix; hướng B chỉ giữ prefix làm literal nên cần bổ sung policy cho tập ký tự nếu nghiệp vụ yêu cầu cùng định dạng prefix như hướng A.

### 10.2. Tên field và toán tử không phải literal

Nếu caller được chọn `field` hoặc `operator`, **escaping giá trị** không hạn chế được những lựa chọn cấu trúc này.

```text
Yêu cầu từ client:
    field: "email"
    op: "contains"
    value: "a+b"

Thiết kế server:
    allowedFields: ["email", "displayName"]
    allowedOps: ["equals", "contains"]
    value: string đã validate
    execution: so sánh literal hoặc hàm cố định

Không nhận:
    field: bất kỳ property path
    op: raw regex fragment
    value: regex source tùy ý
```

Sử dụng enum và handler registry giúp giới hạn **cả lựa chọn field lẫn hành vi so khớp**, không chỉ ký tự trong `value`.

### 10.3. Anchoring và precedence

Mẫu như `^a|b$` không tương đương với `^(a|b)$`. Một lựa chọn thiếu group có thể vô tình biến kiểm tra “toàn chuỗi phải là a hoặc b” thành “bắt đầu bằng a hoặc kết thúc bằng b”.

Với JavaScript `m` flag, `^` và `$` có thể làm việc theo ranh giới dòng. Khi xác thực định dạng trong security boundary, tránh bật flag `m` theo yêu cầu client; dùng parser/validation API đảm bảo **toàn bộ giá trị** đúng grammar theo chính sách.

## 11. Regex injection qua API ngầm và engine không giống nhau

Một số API nhận string nhưng có thể đối xử với nó như regex source hoặc biến đổi nó thành regex theo behavior của ngôn ngữ.

### JavaScript String.match

```js
const input = "a.b";

// KHÔNG NÊN dùng khi muốn literal match:
const found = "aXb".match(input);

// Trực tiếp, dễ hiểu hơn cho literal:
const literalFound = "aXb".includes(input);
```

`String.prototype.match` nhận `RegExp`, nhưng một argument không phải regex có thể được chuyển thành regex theo quy tắc của API; nếu string chứa metacharacters, semantics khác với `includes`. Không dùng `match(rawUserString)` như thể nó luôn tìm nguyên văn ký tự.

### Java Pattern, Python re, .NET Regex

| Runtime | API pattern | API quote literal | Lưu ý |
| --- | --- | --- | --- |
| JavaScript | `new RegExp(pattern)`, `match(pattern)` | `RegExp.escape` trên runtime hỗ trợ | `g`/`y` có state `lastIndex`; version support cần kiểm tra. |
| Java | `Pattern.compile(pattern)`, `String.matches(regex)` | `Pattern.quote` | `String.matches` nhận regex, không phải chuỗi literal. |
| Python | `re.compile(pattern)`, `re.search(pattern, s)` | `re.escape` | `re.fullmatch` khác `match` hoặc `search`. |
| .NET | `new Regex(pattern)`, `Regex.IsMatch` | `Regex.Escape` | Có match timeout; khả năng NonBacktracking tùy runtime/pattern. |
| Search/database | Regex filter/query operator | Tùy API và engine | Parameterized SQL chỉ tách **SQL syntax**, không tự làm regex parameter thành literal. |

**Ví dụ với SQL/database:** một ứng dụng dùng parameterized query để truyền pattern vào một toán tử regex của database có thể an toàn về **SQL injection**, nhưng nếu ý định là tìm **literal substring**, giá trị pattern vẫn có thể mang nghĩa regex. Cần kiểm tra grammar của toán tử và dùng chức năng phù hợp cho literal search hoặc quote theo đúng database regex engine. Đừng mang `Pattern.quote` của Java vào PostgreSQL hoặc engine khác như một giải pháp mặc định.

## 12. Regex injection khác ReDoS nhưng có thể kết hợp

### 12.1. Một regex cố định vẫn có thể bị ReDoS

Ví dụ dạng học thuật:

```regex
^(a+)+$
```

Pattern chứa quantifier lồng nhau. Trong những engine backtracking, một chuỗi gồm nhiều `a` rồi kết thúc bằng ký tự **không khớp** có thể khiến engine thử nhiều cách chia nhóm trước khi thất bại, làm tăng thời gian xử lý rất nhanh.

Không dùng input rất dài để chạy thử trực tiếp trong server production. Nếu muốn nghiên cứu trên lab, dùng **input ngắn, hạn mức thời gian, worker cô lập và quan sát độ tăng theo độ dài**.

Khi nghiệp vụ chỉ kiểm tra “một hoặc nhiều chữ a”, biểu thức đơn giản hơn là:

```regex
^a+$
```

Tuy nhiên, công việc review không dừng ở việc bỏ một quantifier. Cần đánh giá toàn bộ pattern, engine/flags, các nhóm alternation chồng lấn, lookaround, backreferences, độ dài input và việc có lặp regex trong một vòng xử lý lớn hay không.

### 12.2. Escaping và ReDoS giải quyết hai vấn đề khác nhau

| Biện pháp | Chặn input làm thay đổi regex syntax? | Chặn mọi ReDoS? |
| --- | --- | --- |
| `RegExp.escape` / `Pattern.quote` | Có, đối với literal ở vị trí phù hợp trong engine được hỗ trợ | Không. Pattern bao ngoài vẫn có thể phức tạp. |
| Dùng `includes`/`equals` | Không tạo regex từ input | Giảm mạnh bề mặt ReDoS của chức năng ấy. |
| Input length limit | Hạn chế kích thước dữ liệu | Không đủ nếu pattern backtracking xấu hoặc bị gọi lặp nhiều lần. |
| Regex match timeout | Không ngăn user đổi cú pháp | Hạn chế thời gian theo API/engine hỗ trợ; vẫn cần quota. |
| Engine bảo đảm tuyến tính cho subset | Thường tránh backtracking bùng nổ trong subset được hỗ trợ | Không tự kiểm soát quyền field, memory, số lượng pattern hay kết quả. |
| Allowlist rule/AST | Giới hạn cú pháp theo chính sách | Cần thêm giới hạn tài nguyên và kiểm chứng evaluator. |

**Không dùng “đã escape input” như chứng cứ duy nhất rằng matcher chịu tải tốt.** Một pattern trusted quá phức tạp và một input dài vẫn có thể khiến dịch vụ không đáp ứng.

## 13. Nếu sản phẩm cố ý cho người dùng tự viết regex

Một hệ thống tìm kiếm nâng cao có thể **chủ ý** cung cấp tính năng “regex search”. Lúc này raw regex từ user không còn là “injection ngoài ý định” nếu hợp đồng thật sự cho phép, nhưng nó là **một ngôn ngữ thực thi do user kiểm soát** và cần giới hạn quyền/năng lực.

Các quyết định thiết kế:

1. **Phân quyền tính năng:** ai được dùng regex search, phạm vi dữ liệu/tenant/field nào có thể bị truy vấn?
2. **Schema rõ ràng:** nhận một `pattern` cùng tập flags cho phép; giới hạn bytes, độ dài pattern, kích thước dữ liệu đích và số lượng match.
3. **Chọn engine thích hợp:** với user-authored regex, ưu tiên engine có bảo đảm hiệu năng phù hợp cho subset được hỗ trợ, như RE2 hoặc Rust `regex`, sau khi kiểm tra feature requirements. Một số construct (backreferences/lookaround) có thể bị từ chối.
4. **Giới hạn tài nguyên:** timeout/deadline, CPU/memory, concurrency, tổng số record và output cap. Chỉ giới hạn regex length không chặn được mọi pattern đắt.
5. **Không chạy cùng luồng quyền cao nếu có thể bị treo:** JavaScript `RegExp` chuẩn không có per-match timeout phổ quát; cần worker/process phù hợp và khả năng terminate/cleanup nếu ứng dụng chấp nhận pattern tùy ý.
6. **Tránh compile per request không giới hạn:** cache có giới hạn kích thước và TTL theo tenant/role, chống cache exhaustion.
7. **Kiểm thử grammar và flags:** case-insensitive, multiline, dotall, Unicode, global, sticky... tác động đến behavior; không để user bật flag không nằm trong hợp đồng.
8. **Không coi regex kết quả là authorization:** quyền đọc dữ liệu phải kiểm tra độc lập trước/sau search, theo API.
9. **Audit và theo dõi:** ghi thời gian compile/match, tỷ lệ timeout, số record scan, pattern ID; không log raw secret.
10. **Cập nhật runtime/library:** fuzz/regression khi engine thay đổi.

**Chế độ “cho nhập regex tùy ý” không nên là đường tắt của một API chỉ cần chọn tên hoặc mã định danh.** Với bộ lọc cố định, enum/DSL có kiểu phù hợp và dễ review hơn.

## 14. Replacement-string injection: vấn đề khác nhưng dễ gặp cùng regex

Nhiều API thay thế dùng **replacement text** có metasyntax riêng. Ngay cả khi pattern cố định, nếu người dùng điều khiển replacement có thể xảy ra thay thế ngoài ý định.

### 14.1. JavaScript replacement string

Với `String.replace`, replacement string có thể hiểu các chuỗi như `$&` (toàn bộ match), `$1` (nhóm capture) hoặc `$'` (phần sau match), tùy API và pattern.

```js
const source = "user=alice";
const fixedPattern = /alice/;

// Không nên dùng nếu rawReplacement phải là literal bất kỳ:
const changed = source.replace(fixedPattern, rawReplacement);

// Khi muốn replacement chỉ là dữ liệu literal:
const safe = source.replace(
  fixedPattern,
  () => rawReplacement
);
```

Hàm callback trả về chuỗi replacement như dữ liệu, không áp replacement-token grammar lên kết quả trả về. Vẫn phải validate kiểu, kích thước và sink tiếp theo.

### 14.2. Java Matcher.quoteReplacement

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class SafeReplacement {
    public static String replaceLiteral(
            String source,
            String needle,
            String replacement
    ) {
        if (source == null || needle == null ||
            replacement == null || needle.isEmpty() ||
            needle.length() > 128 ||
            replacement.length() > 256 ||
            source.length() > 10_000) {
            throw new IllegalArgumentException("Invalid input");
        }

        Pattern pattern = Pattern.compile(
            Pattern.quote(needle)
        );

        return pattern.matcher(source).replaceAll(
            Matcher.quoteReplacement(replacement)
        );
    }
}
```

- `Pattern.quote` bảo vệ literal **ở pattern**.
- `Matcher.quoteReplacement` bảo vệ literal **ở replacement**.
- Không dùng hai hàm thay thế lẫn nhau.

### 14.3. Python re.sub với callback

```python
import re

def replace_literal(source: str, needle: str, replacement: str) -> str:
    if not all(isinstance(v, str) for v in
               (source, needle, replacement)):
        raise TypeError("Expected strings")
    if not needle or len(needle) > 128 or len(source) > 10_000:
        raise ValueError("Invalid size")
    if len(replacement) > 256:
        raise ValueError("Replacement too long")

    return re.sub(
        re.escape(needle),
        lambda match: replacement,
        source,
    )
```

Callback trả về replacement literal; không diễn giải chuỗi `\1` của user như backreference trong replacement template. Cần kiểm tra các thao tác normalize/encode của pipeline tiếp theo như HTML, CSV hoặc SQL nếu output được đưa tới sink khác.

Trong .NET có overload `Regex.Replace` sử dụng `MatchEvaluator`; nếu muốn literal replacement từ người dùng, sử dụng delegate trả về chuỗi sau khi validate, không dựa vào replacement-template semantics.

## 15. Input validation, flags, Unicode và logic nghiệp vụ

### 15.1. Input validation không thay escaping

Nếu một mã đơn hàng chỉ gồm `[A-Za-z0-9_-]`, hãy validate bằng **regex cố định** rồi dùng literal value để tra cứu. Nhưng không nên cố xây một blacklist gồm vài ký tự `*`, `+`, `?` rồi cho những ký tự khác qua raw regex: grammar rộng và khác nhau giữa engine.

Một input có thể **đúng schema** mà vẫn trái quyền. Ví dụ `userId = "user_42"` hợp lệ về định dạng nhưng thuộc tenant khác; cần kiểm tra authorization ở database/service layer.

### 15.2. Flags là một phần của chương trình

`i`, `m`, `s`, `u`, `g`, `y` (trong JavaScript) có thể thay đổi ý nghĩa so khớp, anchor, Unicode hoặc trạng thái iteration. Không nhận `rawFlags` rồi đưa thẳng vào `new RegExp(pattern, rawFlags)` nếu hợp đồng chỉ cho phép một tập nhỏ.

```js
function compileTrustedEmailFormat() {
  // Cố định cả regex source và flags theo yêu cầu nghiệp vụ.
  return /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+$/;
}
```

**Chú ý:** regex email trên chỉ là ví dụ format đơn giản, **không phải email validator đầy đủ theo mọi RFC** và không kiểm soát domain deliverability. Với nghiệp vụ cần email chính xác, dùng library/verification flow phù hợp.

### 15.3. Unicode normalization và identity

Hai chuỗi có thể trông giống nhau nhưng khác code points hoặc normalization forms. Quyết định có chuẩn hóa NFC/NFKC, case folding và locale phải thuộc **hợp đồng dữ liệu**, không phải một phép “sanitize regex” tổng quát. Đặc biệt, với username/identifier, normalization có thể ảnh hưởng uniqueness và authorization.

### 15.4. Không dùng regex như parser cho mọi ngôn ngữ

URL, HTML, JSON, XML, SQL và shell đều có cấu trúc ngữ pháp riêng. Nếu mục tiêu xác minh origin URL, dùng `URL` parser rồi so sánh scheme/host; nếu mục tiêu kiểm tra JSON, dùng JSON parser/schema; nếu mục tiêu tìm text trong HTML, dùng DOM/text APIs. Regex cố định đôi khi hữu ích, nhưng không thay thế parser/validation theo đúng ngôn ngữ đích.

## 16. Thiết kế kiểm thử regular expression injection

Kiểm thử bằng input mô phỏng, không cố tạo regex cực tốn tài nguyên trên production. Mục tiêu là xác minh **dữ liệu không đổi cấu trúc pattern**, kết quả match đúng hợp đồng, và các đường regex tùy ý không thể vượt ngân sách.

### 16.1. Ma trận kiểm thử

| Ca kiểm thử | Input/kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| Literal bình thường | `alice` | Khớp theo đúng hợp đồng. |
| Dấu chấm | `a.b` | Khi tìm literal, `aXb` không được coi là khớp. |
| Dấu cộng | `C++` | Tìm literal, không gây parse error hoặc quantifier. |
| Dấu sao | `a*b` | Không biến thành wildcard/repetition khi yêu cầu literal. |
| Dấu hỏi | `what?` | Dấu `?` giữ vai trò ký tự text. |
| Dấu pipe | `alice|admin` | Không tạo alternation vượt điều kiện. |
| Group | `(admin)` | Không trở thành capture/regex group. |
| Character class | `[abc]` | Không so khớp một ký tự bất kỳ trong tập. |
| Regex anchor | `^admin$` | Chỉ là text khi input được định nghĩa literal. |
| Slash/backslash | `a/b`, `a\b` | Không phá regex source hoặc diễn giải escape. |
| Braces | `a{2,5}` | Không thành repetition. |
| Lookaround-like text | `(?=admin)` | Không điều khiển matcher. |
| Backreference-like text | `\1` | Không thay đổi pattern grammar. |
| Ký tự Unicode | `Đà Nẵng`, emoji, combining marks | Hợp đồng normalization/Unicode rõ ràng. |
| Input rỗng | `""` | Xử lý theo schema; không vô tình match mọi chuỗi. |
| Input quá dài | Vượt length limit | Bị từ chối hoặc giới hạn trước compile/match. |
| Input khác kiểu | Object/array/null | Bị schema từ chối; không tự `toString()` tạo pattern. |
| Role giả | Caller đưa `admin|user` như expected role | Không nới quyền, chính sách server quyết định. |
| Tham số flags | `m`/`g` raw từ client | Từ chối ngoài tập flags do app định nghĩa. |
| Regex `g` lưu trạng thái | Gọi `test` nhiều lần cùng instance | Không gây false positive/negative do `lastIndex`. |
| Khớp toàn chuỗi | Input có suffix newline hoặc text sau prefix | Không chấp nhận nếu nghiệp vụ yêu cầu exact match. |
| Pattern compile error | Chuỗi chứa ngoặc lẻ | Không thành lỗi 500 lộ stack; literal search vẫn hoạt động. |
| ReDoS input gần-khớp | Chuỗi ngắn cạnh biên regex trusted phức tạp | Không vượt budget kiểm thử. |
| User-authored regex | Pattern có feature không hỗ trợ | Bị reject bởi engine/schema thay vì chạy raw. |
| Regex match timeout | Match vượt thời gian cấu hình | Bị hủy/thu hồi theo policy, không để job orphan. |
| Replacement `$1` / `$&` | User muốn chuỗi literal | Không bị thay bằng group/match. |
| Replacement `\1` | Python/Java replacement-like text | Giữ nguyên literal theo contract. |
| Giá trị lưu DB | Được nhập từ ngày trước | Vẫn chỉ là dữ liệu khi dùng tại sink regex mới. |
| Search field trái quyền | Tên field không được phép | Bị enum/authorization từ chối. |
| Query DB regex | Input ở regex operator nhưng SQL parameterized | Kiểm tra thêm regex semantics; không cho raw pattern khi không cần. |
| Fuzz nhỏ | Tập ký tự metacharacter giới hạn | Kết quả literal không đổi; không exception/DoS. |
| Upgrade engine | Đổi JDK/JS/.NET/Python version | Chạy lại regression tests grammar, flags, perf. |

### 16.2. Unit test JavaScript không cần regex động

```js
import { describe, expect, it } from "vitest";

describe("literal search contract", () => {
  it("không biến metacharacters thành wildcard", () => {
    expect(containsLiteral("aXb", "a.b")).toBe(false);
    expect(containsLiteral("C++", "C++")).toBe(true);
    expect(containsLiteral("admin", "alice|admin")).toBe(false);
  });

  it("từ chối needle rỗng và giá trị quá lớn", () => {
    expect(() => containsLiteral("alice", ""))
      .toThrow("INVALID_SEARCH_INPUT");
    expect(() => containsLiteral("a", "x".repeat(129)))
      .toThrow("INVALID_SEARCH_INPUT");
  });
});
```

Trong bài test này, `containsLiteral` là helper TypeScript ở mục 5; trong dự án thật cần import đúng module/export. Test có thể mở rộng bằng property-based testing với input gồm metacharacters, nhưng phải giới hạn độ dài và không sinh workload vô hạn.

### 16.3. Unit test Java cho Pattern.quote

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class SafeRegexSearchTest {
    @Test
    void metacharactersStayLiteral() {
        assertTrue(
            SafeRegexSearch.matchesLiteralRegex(
                "C++ (Beginner)", "C++ (Beginner)"
            )
        );
        assertFalse(
            SafeRegexSearch.matchesLiteralRegex(
                "admin", "alice|admin"
            )
        );
        assertFalse(
            SafeRegexSearch.matchesLiteralRegex(
                "aXb", "a.b"
            )
        );
    }
}
```

### 16.4. Unit test Python cho re.escape

```python
import re

def test_regex_literal_vs_source():
    raw = "alice|admin"
    safe = re.compile(re.escape(raw))

    assert safe.search("alice|admin") is not None
    assert safe.search("admin") is None

def test_fixed_format_requires_fullmatch():
    fixed = re.compile(r"[A-Za-z0-9_]{3,32}")
    assert fixed.fullmatch("alice") is not None
    assert fixed.fullmatch("alice!") is None
```

Những test này tập trung vào **cú pháp literal**. Một integration test vẫn cần xác nhận search API thật không gọi một engine khác hoặc đem giá trị search thành query DSL/SQL/HTML source ở bước sau.

## 17. Hiệu năng và vận hành: phòng vệ chiều sâu trước ReDoS

Nếu hệ thống dùng regex ở các request path quan trọng:

- **Giới hạn kích thước input:** trước khi compile/match; giới hạn cả số bản ghi cần quét.
- **Giảm số lần match:** tránh compile một pattern mới cho mỗi record hoặc lặp lại cùng matcher trên hàng triệu object không giới hạn.
- **Chọn engine/grammar phù hợp:** ưu tiên mẫu có cấu trúc đơn giản; với user regex có thể chọn non-backtracking engine hỗ trợ subset.
- **Timeout/cancellation thực sự:** nếu engine không hỗ trợ timeout, dùng worker/process cô lập và terminate; không coi HTTP timeout là đủ để dừng CPU đang chạy.
- **Concurrency quotas:** số yêu cầu search, số pattern compiled/cached và tổng CPU budget theo tenant.
- **Metrics:** thời gian compile/match, timeout, rejected patterns, số record scan, error count; ghi log không lộ secret pattern/data.
- **Regression:** đo các chuỗi gần khớp, chuỗi dài đến giới hạn, Unicode, multiline và các đầu vào có nhiều metacharacters.
- **Fallback:** khi pattern bị từ chối do quá phức tạp, trả thông báo an toàn/loại lỗi phù hợp, không tự chuyển sang regex engine ít hạn chế hơn.

Đừng chạy stress test không giới hạn trên production. Dùng môi trường cô lập với input ngắn, quota CPU/RAM/time và tăng độ dài có kiểm soát để phát hiện xu hướng chi phí.

## 18. Những hiểu lầm thường gặp

- **“Chỉ có ReDoS mới làm regex nguy hiểm.”** Regex injection có thể thay logic authorization/search mà không gây timeout.
- **“Dữ liệu đi vào `RegExp` chỉ là một string.”** Tại regex compiler, string là **pattern source**, có grammar riêng.
- **“Thêm dấu `^` và `$` là đủ.”** Alternation/flags/anchor semantics vẫn có thể làm thay đổi phạm vi khớp.
- **“Dùng ngoặc quanh input là an toàn.”** Raw `|`, `.*`, lookaround vẫn là regex syntax bên trong group.
- **“Regex escaping là kiểm tra phân quyền.”** Literal encoding không xác minh field, role, tenant hoặc ID được phép.
- **“`RegExp.escape` chạy trên mọi JavaScript runtime.”** Cần kiểm tra hỗ trợ hoặc polyfill chuẩn đã kiểm định.
- **“`Pattern.quote` dùng được cho mọi regex engine.”** API thuộc Java regex; không mang nguyên kết quả sang engine khác.
- **“`re.escape` dùng được cho replacement.”** Python replacement grammar khác pattern grammar.
- **“`String.match(rawString)` luôn tìm substring literal.”** Nó có regex semantics.
- **“SQL parameterized query đảm bảo regex parameter cũng literal.”** SQL parameterization tách SQL grammar, không thay syntax của regex operator.
- **“Escaping input ngăn mọi ReDoS.”** Regex fixed bao ngoài có thể vẫn backtracking quá mức.
- **“Giới hạn pattern length loại bỏ ReDoS.”** Pattern ngắn có thể tốn CPU rất nhiều với input thích hợp.
- **“Timeout HTTP dừng luôn regex.”** Matcher đang dùng CPU có thể không dừng nếu không có cancellation/worker termination.
- **“Một regex do admin nhập luôn trusted.”** Phải xem quyền admin, review/publish và cách pattern chạy trên data/tenant.
- **“Regex hợp lệ cú pháp nghĩa là an toàn.”** Parser không kiểm tra quyền hoặc complexity budget.
- **“Có thể dùng regex để parse mọi URL/HTML/JSON.”** Mỗi ngôn ngữ có parser/validation API phù hợp hơn.
- **“Một test tìm kiếm PASS chứng minh cả ứng dụng an toàn.”** Cần kiểm tra đúng engine/callsite, flags, replacement, downstream và hiệu năng.

## 19. Checklist code review: Regular expression injection

1. Dữ liệu từ request, database, file, API hoặc plugin có được nối vào `RegExp`, `Pattern.compile`, `re.compile`, `Regex` hay regex filter của database không?
2. Use case có thật sự cần regex, hay chỉ cần `equals`, `contains`, `includes`, `startsWith`, `endsWith`?
3. Nếu phải compose regex, input đã được quote như **literal theo engine và vị trí cụ thể** chưa?
4. JavaScript runtime có hỗ trợ `RegExp.escape` hoặc polyfill chính thống được kiểm thử chưa?
5. Java có dùng `Pattern.quote`; Python dùng `re.escape`; .NET dùng `Regex.Escape` đúng ở **pattern context** không?
6. Tên field, operator, flags và template pattern có được server chọn từ enum/registry thay vì nhận raw fragment không?
7. Regex kiểm tra định dạng có đảm bảo đúng **toàn bộ string**, không bị bypass bởi alternation, multiline flag hoặc anchor semantics không?
8. Regex có trạng thái `lastIndex` khi dùng `g`/`y` và việc tái sử dụng matcher đã được review chưa?
9. Các replacement string có được xử lý theo replacement grammar riêng (callback, `Matcher.quoteReplacement`, `MatchEvaluator`) không?
10. Nếu user được phép viết regex, có RBAC, phạm vi dữ liệu, giới hạn syntax/features và engine phù hợp không?
11. Có giới hạn độ dài pattern, input, số records, số lần match, compile/cache size, timeout và concurrency không?
12. Với JavaScript hoặc engine không có per-match timeout phù hợp, có worker/process isolation và cleanup thực sự không?
13. Có đánh giá ReDoS cho **regex cố định** với near-miss input, không chỉ cho input pattern động không?
14. Database regex operator/search DSL có chính sách riêng ngoài SQL parameterization không?
15. Dữ liệu được normalize/decoded ở bước nào; validation có áp trên biểu diễn dùng tại matcher không?
16. Quyền user/role/tenant và phạm vi field/record có được kiểm tra độc lập với kết quả regex không?
17. Test có bao phủ `.`, `*`, `+`, `?`, `|`, group, class, backslash, Unicode, empty input, flags và malformed pattern không?
18. Test có xác nhận escaped literal **không mở rộng** kết quả so khớp, và replacement giữ đúng chuỗi user nhập không?
19. Có regression benchmark/match budget khi thay engine, phiên bản runtime hoặc thư viện parser không?
20. Output/diagnostic từ regex có được xử lý như dữ liệu ở sink tiếp theo (HTML, log, SQL, CSV) và không lộ secret không?

**Nguyên tắc cốt lõi:** **regex pattern là một chương trình so khớp, còn giá trị tìm kiếm của người dùng phải tiếp tục là dữ liệu**. Ưu tiên so sánh literal hoặc mẫu cố định. Nếu cần compose pattern, escape bằng API đúng engine; không cho input quyết định flags, operator hay field ngoài hợp đồng. Đồng thời đánh giá riêng **ReDoS**, dùng giới hạn tài nguyên và kiểm thử trên chính engine/callsite của ứng dụng, vì chống injection về cú pháp không tự bảo đảm matcher luôn chạy nhanh hoặc kết quả luôn được phân quyền.
