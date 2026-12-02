# User-controlled regex: kiểm soát biểu thức chính quy do người dùng quyết định

## 1. Vì sao “cho người dùng nhập regex” là một quyết định bảo mật?

**Regular expression (regex)** là một ngôn ngữ mô tả mẫu ký tự. Nó hữu ích để kiểm tra định dạng, tìm kiếm và biến đổi văn bản. Tuy nhiên, regex không chỉ là một chuỗi text: khi chương trình đưa một pattern vào **regex compiler** và **matching engine**, những ký tự như `.`, `*`, `+`, `|`, `(`, `)`, `[`, `]` và `\` được diễn giải theo **ngữ pháp**.

Khi một ứng dụng cho phép người dùng ảnh hưởng đến regex pattern, cần phân biệt hai mục đích rất khác nhau:

1. **Người dùng chỉ muốn tìm một chuỗi literal**, ví dụ tìm tên file `report(2026).csv`. Trong trường hợp này, các dấu ngoặc và dấu chấm là **dữ liệu**; không có lý do để người dùng điều khiển regex syntax.
2. **Người dùng thật sự được phép viết regex**, ví dụ một tính năng tìm kiếm nâng cao dành cho nhân viên được cấp quyền. Khi đó pattern là **một chương trình nhỏ do người dùng soạn**, phải được đánh giá cả về quyền, tài nguyên và độ phức tạp.

Một anti-pattern:

~~~python
import re

def find_records_unsafe(records, user_query):
    pattern = re.compile(user_query)  # User quyết định regex syntax.
    return [item for item in records if pattern.search(item["name"])]
~~~

Khi client nhập `report.*`, chương trình không còn tìm literal `report.*`; nó tìm một chuỗi bắt đầu bằng `report` rồi theo sau là bất kỳ ký tự nào. Đây là **semantic injection**: người dùng được quyền thay đổi cách chương trình hiểu biểu thức tìm kiếm.

Ngoài việc thay đổi kết quả, một pattern có cấu trúc gây **catastrophic backtracking** trong những regex engines nhất định có thể khiến CPU tiêu thụ rất lớn. Nhóm nguy cơ này gọi là **Regular Expression Denial of Service (ReDoS)**. Điều quan trọng: **ReDoS cũng có thể xảy ra khi pattern do developer cố định nhưng attacker điều khiển text đầu vào**.

Trong bài **“User-controlled regex”**, thuộc chương **“Regex và ReDoS”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, chúng ta xét cả ranh giới **data → regex source** và chi phí **regex matching/compilation**. Module còn bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; nguyên tắc chung luôn là **không vô tình nâng dữ liệu không tin cậy thành cú pháp điều khiển**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **regex source**, **literal user text**, **flags/options**, **text được so khớp** và **regex engine**.
2. Nhận diện regex injection khi nối giá trị bên ngoài vào pattern hoặc nhận raw pattern.
3. Giải thích vì sao ReDoS có thể đến từ **attacker-controlled pattern**, **attacker-controlled input**, hoặc cả hai.
4. Thiết kế API dùng `contains`, `starts_with`, `equals`, typed filters hoặc literal escaping thay vì raw regex.
5. Hiểu các giới hạn của escaping, input-length cap, regex timeout, backtracking engines và linear-time engines.
6. Tạo **quyền cho regex authoring**, kiểm soát tenant scope, resource quotas, observability và test an toàn.
7. Phân biệt regex injection với các sink khác như SQL, HTML, shell, template và CSV.

## 2. Regex là một ngôn ngữ cú pháp, không phải chỉ một string

Một regex pattern gồm **các ký tự literal** và **các ký hiệu điều khiển**. Ví dụ khái niệm:

~~~text
^invoice-[0-9]{4}\.pdf$
~~~

Trong nhiều regex flavors thông dụng:

- `^`: neo ở đầu chuỗi hoặc đầu dòng theo mode.
- `invoice-`: ký tự literal.
- `[0-9]`: character class gồm chữ số ASCII.
- `{4}`: lặp bốn lần.
- `\.`: dấu chấm literal; khác với `.` có thể khớp nhiều ký tự.
- `$`: neo ở cuối chuỗi hoặc cuối dòng theo mode.

Một dấu `.` trong text người dùng **không có quyền tự trở thành wildcard** nếu yêu cầu nghiệp vụ chỉ là “tìm đúng tên file”.

### 2.1. Thành phần phải tách rõ

| Thành phần | Ví dụ | Ai nên kiểm soát? |
| --- | --- | --- |
| **Regex source/pattern** | `^invoice-[0-9]{4}\.pdf$` | Developer hoặc author được cấp quyền |
| **User literal** | `report(2026).csv` | Người dùng cung cấp, giữ là data |
| **Flags** | Case-insensitive, multiline, unicode, global | API/server policy hoặc allowlist |
| **Haystack/input text** | Dòng log, nội dung email, tiêu đề | Có thể không tin cậy; cần giới hạn |
| **Engine** | Python `re`, Java `Pattern`, JS `RegExp`, RE2 | Do deployment/code lựa chọn |
| **Operation** | Search, full match, replace, split, filter | Contract rõ ràng |
| **Output/cost** | Matches, groups, duration, số records | Giới hạn tài nguyên và quyền |

**Lỗi thiết kế phổ biến** là cho client gửi một field `query` nhưng backend ngầm gọi `re.compile(query)`. Nếu UI quảng cáo chức năng **“tìm chữ”**, API không được âm thầm hiểu như **“chạy một chương trình regex do người dùng viết”**.

## 3. Hai con đường tới ReDoS

### 3.1. Pattern do attacker điều khiển

~~~text
Request:
  {"pattern": "(a+)+$"}
Backend:
  compile(pattern)
  match trên tài liệu dài
~~~

Pattern `(a+)+$` là ví dụ kinh điển của **nested quantifiers**. Với một số backtracking engines và chuỗi gần khớp nhưng bị sai ở cuối, engine có thể phải xem xét rất nhiều cách chia chuỗi thành các nhóm, làm thời gian tăng mạnh.

Pattern ví dụ này chỉ dùng để **minh họa cấu trúc**. Không cần chạy với chuỗi cực dài để học cơ chế; không thử stress trên dịch vụ hoặc dữ liệu thật.

### 3.2. Pattern cố định nhưng text do attacker điều khiển

~~~python
# Pattern là literal của developer, nhưng có thể có độ phức tạp xấu.
PATTERN = r"^(a+)+$"

# text đến từ HTTP request.
# ReDoS vẫn có thể xảy ra nếu regex engine backtracking
# và text kích hoạt nhiều nhánh thất bại.
~~~

Vì vậy **chỉ cấm user nhập regex không đủ để phòng ReDoS**. Developer cần review pattern cố định và input bounds.

### 3.3. Pattern và text đều có thể không đáng tin

Một dịch vụ tìm kiếm trên logs có thể cho user đưa cả regex và chọn tập records rất rộng. Nếu backend compile regex này rồi chạy trên hàng triệu log lines, mức tải có thể trở thành:

~~~text
Số bản ghi × thời gian match của mỗi bản ghi
 + chi phí compile pattern
 + chi phí tạo groups/results/serialization
~~~

Độ dài pattern nhỏ không tự bảo đảm thời gian match nhỏ, và một pattern tưởng đơn giản có thể được chạy lặp quá nhiều lần. **Tài nguyên toàn bộ operation** mới là yếu tố cần kiểm soát.

## 4. Mô hình trust boundary

~~~mermaid
flowchart TD
    A["HTTP / DB / webhook / AI text"] --> B["Parse request và định nghĩa intent"]
    B --> C{"Người dùng muốn gì?"}
    C -->|Tìm literal| D["contains / startsWith<br/>hoặc escape literal"]
    C -->|Chọn điều kiện| E["Enum / typed DSL / safe query builder"]
    C -->|Regex authoring| F["Permission + syntax policy<br/>engine + quotas"]
    D --> G["Input scope đã authorize"]
    E --> G
    F --> G
    G --> H["Bounded matching / evaluation"]
    H --> I["Giới hạn matches, result size,<br/>time, CPU và concurrency"]
    I --> J["Serialize output theo sink"]
    K["Raw untrusted string"] -. "Không nâng thành syntax" .-> L["Regex compiler tự do"]
~~~

**Authorization, parsing và hiệu năng phải được kiểm soát cùng lúc:**

- Người dùng được phép truy vấn **những records nào**?
- Người dùng được phép đưa **loại điều kiện nào**?
- Với điều kiện đó, engine có thể tiêu thụ **bao nhiêu tài nguyên**?
- Kết quả được dùng tiếp ở SQL/HTML/CSV/script sink hay không?

Một regex đúng về cú pháp vẫn có thể là yêu cầu **không được phép** hoặc có chi phí quá lớn.

## 5. Regex injection khác với ReDoS

| Khái niệm | Ranh giới bị ảnh hưởng | Tác động minh họa |
| --- | --- | --- |
| Regex injection | Literal data bị đưa thành regex grammar | Tìm sai phạm vi, bỏ qua điều kiện mong muốn |
| Attacker-authored regex | Client được quyền gửi pattern hoàn chỉnh | Truy cập chức năng matching ngoài chủ ý, chi phí tính toán |
| ReDoS | Complexity của compilation/matching | CPU saturation, timeout, queue backlog |
| Query injection | Dữ liệu bị đưa thành SQL/NoSQL/search expression | Thay đổi cấu trúc truy vấn hoặc quyền dữ liệu |
| Regex-based filter bypass | Regex thay vì exact ID/allowlist | Một giá trị đáng lẽ so khớp chính xác trở thành broad match |
| Regex replacement injection | User thay đổi replacement template | Kết quả thay thế sai do cú pháp backreference |
| Regex in template/code | Regex source bị đưa tiếp vào engine khác | Injection mới theo context downstream |

**Không phải tất cả user-controlled regex đều là lỗ hổng.** Một công cụ dành cho người dùng chuyên nghiệp có thể chủ động cho phép regex. Khi đó regex là **một ngôn ngữ được sản phẩm hỗ trợ**, cần permission/engine/limits/test rõ ràng. Lỗ hổng xuất hiện khi năng lực đó **vượt ngoài hợp đồng hoặc thiếu giới hạn bảo mật**.

## 6. Anti-pattern: nối user text vào regex

Một ví dụ xác minh extension file bằng tên do người dùng nhập:

~~~python
import re

def matches_filename_unsafe(filename: str, extension: str) -> bool:
    # KHÔNG AN TOÀN khi extension là dữ liệu tùy ý.
    pattern = r"^report\." + extension + r"$"
    return re.fullmatch(pattern, filename) is not None
~~~

Nếu `extension` chỉ là `csv` thì có vẻ đúng. Nhưng nếu user có thể đưa các ký hiệu regex, họ có thể làm biểu thức mở rộng phạm vi, thay đổi semantics hoặc gây lỗi compile.

### 6.1. Hướng tốt nhất: enum thay regex

Nếu sản phẩm chỉ nhận định dạng CSV và PDF:

~~~python
ALLOWED_EXTENSIONS = {"csv", "pdf"}

def matches_report_filename(filename: str, ext: str) -> bool:
    if type(filename) is not str or len(filename) > 256:
        return False
    if ext not in ALLOWED_EXTENSIONS:
        return False

    return filename == "report." + ext
~~~

Không có nhu cầu regex, vì đây chỉ là **so sánh tên file literal**. Dùng string equality loại bỏ hẳn parser regex khỏi đường đi.

### 6.2. Khi cần regex cho một phần khác của pattern

Nếu nghiệp vụ cần giữ cấu trúc regex do developer định nghĩa và chỉ thay một đoạn literal:

~~~python
import re

def matches_named_report(filename: str, user_label: str) -> bool:
    if type(user_label) is not str or not (1 <= len(user_label) <= 60):
        return False
    if type(filename) is not str or len(filename) > 256:
        return False

    # user_label là data literal, không trở thành regex source tùy ý.
    pattern = r"report-" + re.escape(user_label) + r"\.csv"
    return re.fullmatch(pattern, filename) is not None
~~~

`re.escape` biến những ký tự đặc biệt của Python regex thành **literal matching syntax** cho vị trí đang xây dựng. Pattern có nguồn gốc chính từ code, đoạn user chỉ được phép khớp đúng ký tự gốc.

**Chú ý:** `re.escape` là escaping **cho regex pattern của Python**, không phải cho replacement string, SQL, JavaScript regex literal, HTML hoặc shell. Nó cũng không chứng minh pattern tổng thể không có ReDoS nếu phần fixed regex xung quanh đã có cấu trúc nguy hiểm.

## 7. Tránh regex khi chỉ cần contains, equals, starts_with

Trong các API thông thường, có thể dùng các phép toán typed đơn giản hơn:

| Nhu cầu nghiệp vụ | Giải pháp | Có cần regex? |
| --- | --- | --- |
| Tìm chuỗi con | `needle in haystack` | Không |
| Bắt đầu bằng tiền tố | `startswith(prefix)` | Không |
| Kết thúc bằng hậu tố | `endswith(suffix)` | Không |
| So sánh mã tài nguyên | Exact equality | Không |
| Kiểm tra enum | Membership trong allowlist | Không |
| Kiểm tra một cấu trúc nhỏ cố định | Parser/validator hoặc regex cố định đã review | Có thể |
| Tìm pattern phức tạp do analyst viết | Restricted regex feature | Có thể, với giới hạn rõ |

Ví dụ Python, không dùng regex cho tìm kiếm literal:

~~~python
def search_literal(title: str, needle: str) -> bool:
    if type(title) is not str or len(title) > 2000:
        raise ValueError("Invalid title")
    if type(needle) is not str or not (1 <= len(needle) <= 80):
        raise ValueError("Invalid search term")

    # Cân nhắc semantics Unicode/casefold theo sản phẩm.
    return needle.casefold() in title.casefold()
~~~

`casefold()` phù hợp cho một số so sánh Unicode không phân biệt hoa thường, nhưng không phải quy tắc search của mọi ngôn ngữ. Trong những ứng dụng tìm kiếm tiếng Việt có yêu cầu bỏ dấu, tokenization hoặc stemming, cần quy định riêng. **Không tự biến một phép tìm kiếm literal thành regex** chỉ vì muốn hỗ trợ case-insensitive.

### 7.1. API nên nói rõ intent

Không nên:

~~~json
{"query": "report.*"}
~~~

nếu không rõ `query` nghĩa là text hay regex. Hướng rõ ràng:

~~~json
{"mode": "literal", "value": "report.*"}
~~~

hoặc một DSL:

~~~json
{
  "field": "filename",
  "operator": "contains",
  "value": "report.*"
}
~~~

Khi đó người dùng biết chuỗi dấu chấm và dấu sao được tìm **theo literal**, không bị xem là các toán tử regex.

## 8. Python: re.escape đúng vị trí, không dùng bừa

Python `re.escape` thích hợp khi **chèn một chuỗi literal vào regex pattern source**:

~~~python
import re

literal = "a+b(c).txt"
safe_pattern = re.compile(re.escape(literal))

assert safe_pattern.search("found a+b(c).txt here")
assert not safe_pattern.search("found aaabcXtxt here")
~~~

Regex được tạo từ `re.escape` có ý nghĩa tìm **ký tự tương ứng**. Nếu chỉ dùng để tìm chuỗi con, `literal in text` đơn giản hơn và tránh compiler regex.

### 8.1. Escaping phải gắn với engine và nơi đặt

Nếu developer tạo:

~~~python
pattern = "[" + re.escape(user_characters) + "]"
~~~

thì vẫn phải hiểu **character-class syntax**, ký tự nối xung quanh và cách xử lý input trống. Escaping là công cụ, không thay việc thiết kế regex có cấu trúc. Nếu sản phẩm cho người dùng định nghĩa toàn bộ character class hoặc quantifier, đó không còn là **literal escaping**.

Một số regex flavors có cú pháp mở rộng, option mode và escapes khác nhau. Không copy `re.escape` output thành SQL regex hoặc JS `RegExp` rồi mặc định semantics giống nhau.

### 8.2. re.escape không dùng cho replacement

Trong Python:

~~~python
import re

result = re.sub(r"invoice-[0-9]+", lambda match: user_replacement, text)
~~~

`lambda` trả về một replacement **literal** do user cung cấp. Ngược lại, truyền raw replacement string có thể khiến backslash sequences hoặc group references được `re.sub` diễn giải theo cú pháp replacement. **Pattern escaping và replacement escaping khác nhau**.

Khi chỉ cần thay một chuỗi literal:

~~~python
output = text.replace(needle, replacement)
~~~

có thể là thiết kế đơn giản hơn rất nhiều. Vẫn giới hạn input/output sizes và quyền dữ liệu.

## 9. JavaScript: RegExp.escape và literal search

Trong JavaScript hiện đại, `RegExp.escape` được thiết kế để escape text sẽ được dùng làm literal trong regex pattern. Cần kiểm tra khả năng hỗ trợ của môi trường triển khai hoặc sử dụng một polyfill đáng tin cậy phù hợp phiên bản.

Ví dụ với API hỗ trợ:

~~~javascript
function exactRegexForLiteral(userValue) {
  if (typeof userValue !== "string" ||
      userValue.length < 1 ||
      userValue.length > 80) {
    throw new Error("Invalid value");
  }
  if (typeof RegExp.escape !== "function") {
    throw new Error("RegExp.escape is required in this runtime");
  }

  const pattern = "^" + RegExp.escape(userValue) + "$";
  return new RegExp(pattern, "u");
}

const regex = exactRegexForLiteral("report(2026).csv");
console.assert(regex.test("report(2026).csv"));
console.assert(!regex.test("reportA2026Bcsv"));
~~~

`RegExp.escape` xử lý nhiều chi tiết về regex literal escaping, kể cả một số trường hợp vị trí ghép vào pattern. Không giả định một hàm `replace` ngắn tùy ý là tương đương trong tất cả các regex contexts/flags.

**Nếu nhu cầu chỉ là exact match**, dùng `candidate === userValue` thay vì tạo regex.

### 9.1. Flags là một phần policy

~~~javascript
// Không để client tự quyết định toàn bộ flags string nếu không cần.
new RegExp(pattern, userSuppliedFlags);
~~~

Flags có thể thay đổi **case matching, multiline behavior, Unicode modes, dotAll, global/sticky state** hoặc hành vi khác tùy runtime. Không chỉ giới hạn pattern rồi cho phép mọi flag.

Đối với chức năng lọc records, dùng flags literal được duyệt như `"u"` hoặc `"iu"` tùy semantics. **Không dùng `g` hoặc `y` mặc định** nếu chỉ cần Boolean testing; chúng ảnh hưởng `lastIndex` khi tái sử dụng một `RegExp` object.

### 9.2. Bẫy RegExp.test và lastIndex

~~~javascript
// Ví dụ trạng thái g làm test qua nhiều item dễ nhầm.
const regex = /a/g;

console.log(regex.test("a")); // true
console.log(regex.test("a")); // có thể false do lastIndex
~~~

Nếu chức năng chỉ kiểm tra mỗi record có khớp hay không, dùng regex **không có `g`/`y`** hoặc kiểm soát state đúng cách. Đây là **semantic correctness**, không phải ReDoS trực tiếp, nhưng có thể làm kết quả lọc/audit sai.

### 9.3. Không nhầm HTML escaping với regex escaping

`&lt;`, `&quot;` và URL percent-encoding là cách biểu diễn cho các sink khác. Chúng không biến text user thành regex literal an toàn. Cần dùng cách phù hợp với **regex engine đang xử lý pattern**, hoặc bỏ hẳn regex.

## 10. Java: Pattern.quote và Matcher.quoteReplacement

Trong Java, `Pattern.quote(...)` biến một input thành phần literal trong regex pattern:

~~~java
import java.util.regex.Pattern;

public final class ExactNameMatch {
    public static boolean matches(String candidate, String name) {
        if (candidate == null || name == null ||
            candidate.length() > 256 || name.length() > 80) {
            return false;
        }

        Pattern pattern = Pattern.compile(
            "^" + Pattern.quote(name) + "$"
        );
        return pattern.matcher(candidate).matches();
    }
}
~~~

`Pattern.quote` dùng cho **pattern source**, không giải quyết việc tên file hoặc object có hợp quyền không.

Ở replacement side:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

String safeReplacement = Matcher.quoteReplacement(userReplacement);
String output = Pattern.compile("item-[0-9]+")
    .matcher(input)
    .replaceAll(safeReplacement);
~~~

`Matcher.quoteReplacement` xử lý cú pháp replacement như `$1` và backslash. Không dùng `Pattern.quote` cho replacement string; hai API xử lý **hai grammar khác nhau**.

### 10.1. Java Pattern và ReDoS

Java `java.util.regex.Pattern` thường sử dụng backtracking cho nhiều biểu thức. Không mặc định **mọi regex của Java đều chạy tuyến tính**. Giới hạn pattern/text, review cấu trúc, kiểm soát số lần match và cân nhắc engine/architecture khác nếu cho người dùng viết pattern.

## 11. Regex engine khác nhau về độ phức tạp và tính năng

Không phải tất cả regex engines cùng dùng thuật toán hoặc hỗ trợ cùng cú pháp.

| Nhóm engine/công nghệ | Tính chất khái quát | Điều cần đánh giá |
| --- | --- | --- |
| Python `re` | Backtracking trên nhiều pattern | Nested/ambiguous quantifiers, thời gian match |
| JavaScript `RegExp` | Độ phức tạp phụ thuộc engine và pattern | Backtracking, flags, runtime behavior |
| Java `Pattern` | Backtracking cho nhiều cấu trúc | Pattern cost, concurrency và timeout |
| PCRE/PCRE2 | Nhiều tính năng mạnh, thường backtracking | Limits cho match/depth/heap tùy engine/API |
| RE2 | Thiết kế tránh catastrophic backtracking với tập tính năng giới hạn | Không hỗ trợ mọi PCRE features; cần limits compile/memory |
| Rust `regex` crate | Thiết kế bounded/linear-time matching cho tập cú pháp được hỗ trợ | Pattern size, compile memory/time, output |
| Engine tích hợp DB/search | Phụ thuộc DB/index/parser | Query cost, index use, tenant scope |

Bảng là định hướng, không thay tài liệu phiên bản cụ thể. Một engine có bảo đảm tránh **exponential backtracking** không làm mọi regex query trở nên “miễn phí”: compile, memory, số patterns, số records, capture groups và dữ liệu lớn vẫn tốn tài nguyên.

### 11.1. Khi cần xử lý regex không tin cậy

Ưu tiên **một engine có đặc tính độ phức tạp được kiểm soát**, ví dụ RE2 hoặc các engine tương tự có giới hạn cú pháp, nếu tính năng cần thiết phù hợp. Những engine này có thể **không hỗ trợ backreferences/lookarounds** hoặc một số semantics mà người dùng PCRE quen thuộc.

Không âm thầm chuyển engine rồi báo pattern vẫn tương đương. Hợp đồng API phải thông báo **regex flavor** và các tính năng được hỗ trợ; test syntax, Unicode/case behavior và matching semantics.

### 11.2. “Linear time” có các điều kiện

Ngay cả engine tránh exponential backtracking thường có chi phí phụ thuộc **kích thước pattern, kích thước input và số kết quả**. Một API nhận hàng nghìn patterns hoặc quét cả kho dữ liệu vẫn có thể hết RAM/CPU. **Bảo đảm thuật toán phải đi kèm quotas vận hành**.

## 12. Catastrophic backtracking: vì sao một input gần đúng có thể rất chậm?

Một số pattern cho phép nhiều cách chia cùng một đoạn ký tự:

~~~text
(a+)+$
~~~

Quan sát cấu trúc:

1. `a+` khớp một hoặc nhiều chữ `a`.
2. Toàn bộ nhóm `(a+)` lại bị lượng từ `+` lặp một hoặc nhiều lần.
3. Với chuỗi dài gồm nhiều chữ `a`, engine backtracking có thể thử nhiều cách chia chúng giữa các nhóm.
4. Nếu cuối chuỗi chứa ký tự làm điều kiện neo `$` thất bại, engine có thể quay lui rất nhiều lần trước khi kết luận không khớp.

Ví dụ dữ liệu **rất ngắn** để phân tích bằng mắt:

~~~text
aaaa!
~~~

Đây không phải hướng dẫn tạo tải lớn; không cần thử hàng nghìn hoặc hàng triệu ký tự. Điểm cần hiểu là **độ phức tạp có thể tăng rất nhanh khi n tăng**, dù pattern không dài.

### 12.1. Các kiểu rủi ro thường gặp

- Nested quantifiers như `(x+)+`.
- Alternation có nhánh chồng lấn như `(a|aa)+` trong một số điều kiện.
- Quantified optional subexpressions tạo nhiều phương án tương đương.
- Pattern nhiều nhóm không neo thích hợp dẫn tới nhiều lần thử lại.
- Backreferences hoặc lookarounds phức tạp với khả năng xử lý tùy engine.
- Repeated global matching trên nhiều vị trí/records làm tăng tổng cost.

**Không phải mọi pattern chứa lượng từ lồng nhau đều chắc chắn gây exponential complexity trên mọi engine.** Cần đánh giá **regex engine, anchors, cú pháp cụ thể và input class**.

### 12.2. Một cấu trúc đơn giản hơn

Nếu yêu cầu chỉ là “toàn chuỗi gồm một hoặc nhiều chữ `a`”:

~~~text
^a+$
~~~

Pattern đơn giản này không có nested ambiguous repetitions kiểu trên. Nhưng trong production cần chọn **full-match semantics đúng engine**, giới hạn input length và review mọi nhánh khác của pattern.

### 12.3. Anchors không phải thuốc chữa tổng quát

Thêm `^`/`$` có thể giảm việc thử match ở nhiều vị trí và làm rõ semantics, nhưng **không nhất thiết giải quyết catastrophic backtracking bên trong một pattern**. Anchors là công cụ cấu trúc, không thay phân tích độ phức tạp.

## 13. Regex authoring có cần thiết không?

Trước khi thêm một field `regex` vào API, hãy hỏi:

1. Người dùng muốn **tìm literal** hay thực sự cần toán tử regex?
2. Có thể diễn đạt bằng **typed predicates**: equals, contains, prefix, suffix, numeric range, enum?
3. Có cần hỗ trợ tất cả regex syntax hay một subset nhỏ?
4. Có bao nhiêu records/text bytes được quét mỗi request?
5. User nào được phép chạy biểu thức trên dữ liệu nào?
6. Có thể chạy trên index/search engine đã giới hạn cost không?
7. Regex matching có thể bị sử dụng như một phần của **policy cấp quyền** hay không?
8. Có yêu cầu timeout, cancellation, audit và rate limits?

Nếu câu trả lời là “người dùng chỉ lọc theo trạng thái, email domain hoặc tên file”, thì **không cần regex DSL mạnh**.

### 13.1. Mẫu API an toàn hơn

~~~json
{
  "filter": {
    "field": "filename",
    "operator": "contains",
    "value": "report(2026).csv"
  }
}
~~~

Server định nghĩa trường, operator, data type và quyền. Giá trị dấu ngoặc/dấu chấm vẫn chỉ là text.

### 13.2. Tránh regex trong authorization rule do client viết

Nếu API cho phép user gửi một regex để quyết định có được xem một record hay không, user đang được quyền **định nghĩa policy**. Họ có thể gửi một pattern rất rộng để khớp mọi record. Đây là lỗi **authorization** ngay cả khi engine không bị ReDoS.

Chính sách tenant/ACL phải do backend áp **trước và độc lập** với filter tự chọn.

## 14. DSL lọc dữ liệu: giới hạn ngữ nghĩa và chi phí

Ví dụ một typed filter contract:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "reference", "op": "starts_with", "value": "INV-"}
  ],
  "limit": 50
}
~~~

Backend cần kiểm tra:

- `field` thuộc danh sách được phép lọc và phù hợp quyền actor.
- `op` là enum được phép cho **kiểu field ấy**.
- `value` đúng kiểu/miền/độ dài.
- `all`, `any` và logic nesting bị giới hạn **độ sâu và số node**.
- `limit` là số có giới hạn, pagination được xác định.
- Tenant/owner/ACL predicates do server bắt buộc, không bị client OR-overwrite.
- Dùng query builder phù hợp; không nối raw field/operator/value vào SQL hoặc regex source.

### 14.1. Ví dụ evaluator Python không dùng eval hay regex

~~~python
ALLOWED_STATUSES = {"pending", "paid", "cancelled"}

def evaluate_public_filter(rule: dict, record: dict) -> bool:
    if type(rule) is not dict or set(rule) != {"field", "op", "value"}:
        raise ValueError("Invalid filter schema")

    field = rule["field"]
    op = rule["op"]
    value = rule["value"]

    if field == "status" and op == "eq":
        if type(value) is not str or value not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        return record["status"] == value

    if field == "reference" and op == "starts_with":
        if type(value) is not str or not (1 <= len(value) <= 32):
            raise ValueError("Invalid prefix")
        return record["reference"].startswith(value)

    raise ValueError("Unsupported field/operator")
~~~

Đây là hàm minh họa **một predicate**. Nó không nhận source regex, không tạo pattern động và không truy cập object graph tùy ý. Trong production phải lấy `record` từ tập dữ liệu **đã kiểm tra quyền**, không dùng evaluator để thay authorization.

### 14.2. Tránh filter dữ liệu sai thứ tự

Không nên:

~~~text
Load tất cả đơn hàng toàn hệ thống
  -> áp user regex trong memory
  -> chọn 50 kết quả
  -> cố kiểm tra tenant ở cuối
~~~

Đúng hơn:

~~~text
Authenticate actor
  -> scope query theo tenant/ACL
  -> áp typed filters và giới hạn
  -> paginate/return data đã authorize
~~~

Ngăn ReDoS không sửa được lỗi lộ dữ liệu giữa tenant.

## 15. Khi thật sự cần nhận raw regex: mô hình sản phẩm có kiểm soát

Có những công cụ hợp lệ: SIEM log search, code search, data-quality rules, text analytics hoặc những bộ lọc do admin quản trị. Với chúng, hỗ trợ regex phải được xem như **một tính năng có quyền và ngân sách tài nguyên**.

### 15.1. Cấp quyền theo operation và data scope

- **Ai được soạn regex?** End user, analyst hay admin?
- **Ai được chạy?** Có cần approval cho saved regex rules không?
- **Dữ liệu nào được quét?** Chỉ logs/records trong tenant/role của actor.
- **Regex dùng làm gì?** Search thông thường khác policy/alerting/automation.
- **Kết quả có side effects?** Một rule có thể kích hoạt job, thông báo hoặc xuất dữ liệu.
- **Ai có quyền sửa/duyệt rule đang chạy theo lịch?** Lưu revision/audit.

Một user có quyền *xem text* không tự có quyền *viết một regex tốn tài nguyên chạy trên cả hệ thống*.

### 15.2. Hợp đồng pattern cụ thể

Ví dụ nếu có một trường `regex_pattern`, cần công bố:

- Regex flavor/engine được hỗ trợ.
- Pattern length tối đa (bytes/code points).
- Allowed flags.
- Unsupported constructs (nếu dùng restricted engine).
- Max haystack bytes per item.
- Max items per query và max matches/result bytes.
- Timeout/budget và cách trả mã lỗi khi vượt limits.
- Tần suất gọi, concurrency và saved-rule schedule.
- Semantics của Unicode, case-insensitive, anchors và multiline.

**Không nên cố làm một “regex sanitizer” chung chỉ bằng cách xóa vài ký tự.** Cú pháp regex có nhiều cách biểu diễn; nếu cần subset, hãy **parse/validate AST hoặc dùng engine vốn chỉ hỗ trợ tập cú pháp giới hạn**.

## 16. Flags và mode có thể thay đổi kết quả lẫn tài nguyên

Flags không phải trang trí. Tùy engine, chúng có thể:

- Bật case-insensitive matching.
- Thay đổi `^`/`$` trong multiline mode.
- Cho `.` khớp newline (dotAll/singleline).
- Thay đổi Unicode-aware matching.
- Bật verbose/comments mode.
- Bật global/sticky state trong JavaScript.
- Tác động đến cách match, group hoặc xử lý input.

### 16.1. Đừng nhận raw flags tùy ý

~~~json
{"pattern": "some text", "flags": "anything"}
~~~

Tốt hơn:

~~~json
{
  "mode": "advanced_regex",
  "pattern": "^[A-Z0-9_-]{1,20}$",
  "case_insensitive": false
}
~~~

Server chuyển Boolean/enum sang một tập flags đã duyệt. Nếu regex engine không hỗ trợ một flag, trả lỗi rõ ràng thay vì âm thầm đổi semantics.

### 16.2. Sự khác biệt giữa match và search

- **Full match:** cả chuỗi phải khớp pattern.
- **Search:** tìm một đoạn con ở vị trí bất kỳ.
- **Prefix match:** khớp từ đầu.
- **Global iteration:** tìm nhiều matches và có thể tạo rất nhiều kết quả.

Một regex `[0-9]+` có thể hợp lệ cho “tìm chữ số trong text”, nhưng không hợp lệ để xác minh rằng **toàn bộ ID chỉ chứa chữ số** nếu API dùng `search` thay `fullmatch`.

**Không dùng regex search như một chứng minh kiểm tra toàn chuỗi nếu nghiệp vụ cần full validation.**

## 17. Chỉ escape input không thay việc review pattern tổng thể

Một đoạn text đã được `re.escape` hoặc `RegExp.escape` có thể không tự mang regex syntax, nhưng pattern bao quanh nó vẫn có thể phức tạp.

Ví dụ developer có một cấu trúc vốn dễ backtracking, rồi ghép một literal đã escape vào một nhánh khác. **Escaping chỉ đảm bảo đoạn user không trở thành meta-syntax**, không tạo ra bảo đảm chạy tuyến tính cho toàn pattern.

### 17.1. Escaping không phải sanitizer cho regex authoring

Nếu sản phẩm cho người dùng **viết regex có chủ đích**, escape toàn bộ pattern sẽ phá chức năng: các ký hiệu `[]`, `+`, `|`... sẽ bị xem là literal. Thay vì “sanitize raw pattern”, cần áp **permission + restricted syntax/engine + quotas**.

### 17.2. Đừng double-escape

Một string có dấu backslash có thể qua JSON decoding trước khi tới regex compiler. Nếu ứng dụng vừa escape ở frontend vừa escape lần nữa ở backend, pattern thực tế có thể tìm dấu backslash literal thay vì ký tự dự định.

Nên xác định rõ **input contract**: client gửi text data; server chỉ escape tại sink regex khi cần. Tránh lưu “chuỗi đã escape sẵn cho mọi regex engine” trong database.

## 18. Timeout: cần hiểu giới hạn của từng runtime

“Đặt timeout cho regex” nghe đơn giản nhưng không phải API nào cũng cung cấp **cancellation đáng tin cậy** cho một lần match đang bị backtracking trong cùng thread.

### 18.1. Python re

`re` của Python không cung cấp một timeout per-search tiêu chuẩn trong API phổ biến. Giới hạn thời gian của HTTP request ở một lớp ngoài có thể không dừng ngay một regex match chạy CPU trong process/thread đó.

Khi cần xử lý pattern không tin cậy bằng một engine có thể backtracking:

- Ưu tiên chuyển sang engine có đặc tính độ phức tạp phù hợp.
- Nếu phải dùng backtracking regex, cân nhắc **worker process cô lập** có wall-clock deadline và cơ chế kill process.
- Giới hạn CPU/memory, số matches, pattern/text sizes và concurrency.
- Tránh tiếp tục chạy regex ở process chính sau khi request timeout.

Một số thư viện ngoài stdlib có API timeout nhưng cần kiểm tra semantics và phiên bản; **không giả định `re.search` mặc định có timeout**.

### 18.2. JavaScript / Node.js

`RegExp.test` hoặc `String.match` thường là thao tác đồng bộ; `Promise.race` với một timer **không nhất thiết ngắt được một regex evaluation đang chiếm event loop**.

Đối với user-authored regex có rủi ro, dùng engine có time bounds phù hợp hoặc **isolate sang Worker Thread / process** có thể bị terminate bởi một cơ chế giám sát không phụ thuộc vào thread bị block. Tùy workload và mức độ cô lập cần thiết, **process isolation** giúp đặt CPU/memory limits rõ hơn worker thread cùng process.

### 18.3. Java

Chỉ chạy `Pattern.matcher(...).matches()` trong `Future` rồi gọi `cancel(true)` **không đảm bảo** matcher sẽ dừng tức thì nếu nó không quan sát interrupt theo cách mong đợi. Một thread bị kẹt có thể tiếp tục tiêu CPU sau khi caller trả timeout.

Cần engine phù hợp hoặc một **process/job boundary có thể hủy chắc chắn**. Trong hệ thống nhiều request, tránh tạo threads vô hạn chỉ để bọc timeout.

### 18.4. Timeout là defense in depth

Ngay cả khi timeout thật sự dừng công việc, nhiều requests cùng timeout có thể gây nghẽn pool. Phải áp **rate limit, queue cap, concurrency cap, resource limits và monitoring**.

## 19. Giới hạn pattern, input và output cùng lúc

Một policy hiệu quả cần nhiều mức hạn chế:

| Giới hạn | Bảo vệ gì? | Ghi chú |
| --- | --- | --- |
| Pattern bytes | Compile/memory explosion, pattern abuse | Không bảo đảm match time tốt |
| Number of groups | Capture allocation/output | Tùy khả năng engine |
| Repetition/AST depth | Những cấu trúc không mong muốn | Cần parser/engine phù hợp |
| Input/haystack bytes | Giới hạn mỗi lần match | Không đủ nếu pattern exponential |
| Records scanned | Tổng số match calls | Tenant/ACL trước khi scan |
| Max matches | Kết quả quá lớn | Với global search, chống empty-match loop |
| Output bytes | Serialization/storage/network | Truncate có contract |
| Wall-clock deadline | Chặn tác vụ chạy lâu | Cần cancellation thật |
| CPU/memory | Bảo vệ worker node | Process/container quotas |
| Concurrency/rate | Chặn nhiều job đồng thời | Theo actor/tenant/IP nếu phù hợp |
| Saved rules | Giảm việc chạy tự động vô hạn | Duyệt và giới hạn schedule |

Không có một ngưỡng “50 ký tự regex là an toàn” cho mọi engine. Nên chọn giới hạn theo chức năng, benchmark thật và ngân sách tài nguyên; **đánh giá complexity của pattern và kiểm soát operation scope** là điều kiện quan trọng.

### 19.1. Cẩn trọng với capture groups

Nếu pattern có nhiều groups và ứng dụng trả tất cả captures trên nhiều matches, response có thể lớn dù match nhanh. Giới hạn số groups, số matches, kích thước mỗi capture và output. Nếu chỉ cần Boolean filter, **không thu thập captures không cần thiết**.

### 19.2. Empty matches và global iteration

Một pattern có thể khớp **chuỗi rỗng**. Một vòng lặp tự viết để tìm nhiều matches nhưng không bảo đảm cursor tiến lên có thể bị lặp vô hạn. Sử dụng API iteration được duy trì và test zero-length matches; giới hạn số kết quả.

## 20. Regex ở database và search engine

Một API lọc records có thể đẩy regex xuống database:

~~~json
{"field": "name", "regex": "^invoice.*"}
~~~

Rủi ro có thể gồm:

- Matcher bên database có complexity khác backend.
- Pattern cho phép bypass business filter semantics.
- Index không được dùng hoặc query quét quá nhiều records.
- Query từ một tenant làm ảnh hưởng hiệu năng tenant khác.
- Regex flags/options không được áp policy.
- Database query layer có ngữ pháp riêng ngoài regex.

### 20.1. SQL parameters không tự “escape regex”

Ví dụ giả định backend truyền user pattern làm **bound SQL parameter** cho một toán tử regex của database. Điều đó có thể chống **SQL injection**, nhưng **regex engine vẫn xem parameter là regex source** nếu API gọi regex semantics.

**SQL parameterization bảo vệ SQL syntax; regex pattern policy bảo vệ regex syntax và ReDoS.** Hai lớp khác nhau.

### 20.2. Không cho user thay query operator

Đối với document databases, nhận raw filter objects có thể tạo NoSQL injection **ngoài** chuyện regex. Tạo typed filters theo field/operator allowlist và bind values theo API tương ứng. Không giao trực tiếp object với operator tùy ý cho database driver.

### 20.3. Query timeout không thay resource policy

Database statement timeout, query budget và scan limit hữu ích, nhưng không thay **index selection, pattern complexity, tenant scope** và concurrency controls. Đánh giá các features regex được server database hỗ trợ thay vì giả định giống Python hoặc JavaScript.

## 21. Regex trong security validation và access control

Regex đôi khi được dùng để validate email, username, filename, route hoặc policy.

### 21.1. “Match được” không có nghĩa đã validate đúng

Một pattern chỉ tìm substring có thể chấp nhận một input dài chứa đoạn hợp lệ ở giữa. Khi cần validate toàn chuỗi, dùng **full-match API** hoặc anchors đúng semantics.

Python:

~~~python
import re

USERNAME = re.compile(r"[A-Za-z0-9_]{3,24}")

def valid_username(value: object) -> bool:
    return (
        type(value) is str
        and USERNAME.fullmatch(value) is not None
    )
~~~

Pattern được code kiểm soát, input length có giới hạn bởi fullmatch pattern. Trong production vẫn cần thống nhất Unicode normalization, uniqueness, reserved names và authorization theo nghiệp vụ.

### 21.2. Đừng trao cho client quyền thay validation rule

Nếu client gửi pattern “xác minh mã giảm giá của chính mình”, họ có thể chọn một regex nhận mọi mã. Một regex engine tuyến tính cũng không ngăn lỗi logic này.

Cần phân biệt **user-configured presentation/search filters** với **server-enforced validation/authorization policy**.

### 21.3. Regex trong WAF và routing

Một pattern được dùng ở security gateway, API routing hoặc firewall rule có ảnh hưởng lớn. Chỉ admin được cấp quyền mới được chỉnh, phải có review/versioning, rollback, staged rollout và test chi phí. Không cho dữ liệu request quyết định policy source.

## 22. Unicode, normalization và regex semantics

Regex có thể tương tác với Unicode theo nhiều cách:

- `\w`, `\d` và `\s` có định nghĩa thay đổi theo regex flavor, flags hoặc locale.
- Case-insensitive matching không đồng nhất trên mọi ngôn ngữ.
- Một ký tự nhìn như một glyph có thể được tạo bởi nhiều code points.
- NFC/NFKC normalization có thể thay đổi chuỗi được so khớp.
- Một số engine xử lý grapheme clusters/Unicode properties khác nhau.
- `.`, anchors và newline definitions thay đổi theo flags và flavor.

### 22.1. Đừng copy cùng regex giữa mọi engine

Một regex của JavaScript chưa chắc có cú pháp/semantics giống Python `re`, Java `Pattern`, PostgreSQL regex hoặc RE2. Nếu sản phẩm có frontend và backend cùng validate, **backend phải là nơi quyết định cuối cùng**, sử dụng contract và test theo engine thực.

### 22.2. Normalize trước khi kiểm tra nếu nghiệp vụ yêu cầu

Nếu ứng dụng xác định mã người dùng phải ở NFC, hãy normalize dữ liệu **theo chính sách được công bố**, rồi validate/match chính giá trị sẽ được lưu/sử dụng. Không validate một phiên bản rồi xử lý phiên bản khác sau đó.

Normalization không phải “bản vá ReDoS”: một pattern xấu vẫn có thể xấu trên chuỗi đã normalize.

### 22.3. Casefold và substring là một lựa chọn khác regex

Khi nhu cầu là tìm literal không phân biệt case, `casefold` hoặc một search index theo ngôn ngữ có thể phù hợp. Nhưng việc casefold có thể thay đổi độ dài chuỗi, nên không dùng vị trí trả về trên transformed text làm offset của raw text mà không tính toán đúng.

## 23. Second-order regex injection từ database hoặc cấu hình

Một data flow có thể:

~~~text
User tạo saved search rule
   -> API lưu "pattern" bằng prepared SQL
   -> Background job đọc DB
   -> re.compile(pattern)
   -> scan toàn bộ logs theo lịch
   -> alert / export
~~~

Dù prepared SQL bảo vệ **câu truy vấn lúc lưu**, `pattern` vẫn là **untrusted regex source** ở job sau. Đây là **second-order injection**: dữ liệu đã lưu được đánh giá như cú pháp ở thời điểm khác.

### 23.1. Khi lưu rule do user viết

- Có trường `mode` phân biệt literal/regex.
- Xác minh **ai được quyền tạo và chạy** rule.
- Ghi version/owner/tenant, không dùng rule của tenant khác.
- Validate pattern length/syntax/flags theo engine được hỗ trợ.
- Giới hạn scheduler frequency, data scope, execution budget.
- Có cơ chế pause/rollback/delete.
- Revalidate nếu engine/runtime/permission thay đổi.
- Ghi audit metadata và lỗi compile an toàn, không log raw secrets.

### 23.2. Nội dung từ AI cũng là input không tin cậy

Nếu LLM được yêu cầu sinh một regex để lọc email/logs, pattern trả về **không tự đáng tin**. Dù có vẻ “do hệ thống sinh ra”, nó phải qua cùng **restricted pattern policy, giới hạn tài nguyên, authorization và approval** trước khi chạy. Prompt instruction không thay được các ràng buộc kỹ thuật.

## 24. Kiểm thử an toàn: không cần payload làm treo máy

Mục tiêu của test là chứng minh đúng trust boundary và kiểm soát tài nguyên, **không cần chạy những input khiến engine tiêu CPU quá mức**.

### 24.1. Ma trận test quan trọng

| Tình huống | Input minh họa | Kỳ vọng |
| --- | --- | --- |
| Literal chứa dấu chấm | `report.csv` | Dấu chấm không là wildcard |
| Literal chứa ngoặc | `report(2026)` | Ngoặc không là nhóm regex |
| Literal chứa dấu sao | `price*` | Không trở thành quantifier |
| Literal chứa dấu gạch chéo ngược | `a\b` | Round-trip đúng theo hợp đồng |
| Raw regex ở API literal | `.*` | Được coi là text hoặc reject mode mismatch |
| Regex flag ngoài allowlist | `g`/`y` không phù hợp | Reject |
| Pattern sai cú pháp | `([` | Trả lỗi controlled |
| Pattern quá dài | Vượt cap | Reject trước compile |
| Text quá dài | Vượt cap | Reject/bounded scan |
| Pattern nested quantifiers | `(a+)+$` | Không chạy trong unrestricted backtracking path |
| Fullmatch vs search | `abc` trong `xabcx` | Validate toàn chuỗi phải reject |
| Empty match | Pattern khớp `""` | Iterator tiến lên/bounded |
| Unicode | Tiếng Việt, emoji, combining marks | Semantics theo contract |
| User-authored regex | Actor không có quyền | Reject trước compile/run |
| Tenant scope | Actor A truy vấn data tenant B | Không scan/trả dữ liệu B |
| Database regex | User source qua parameter | Vẫn phải enforce regex policy |
| Saved regex rule | DB/queue job | Revalidate quyền/budget khi chạy |
| Timeout | Job vượt deadline giả lập | Cancellation thật/worker cleanup |
| Output limits | Nhiều matches/captures | Bounded output |
| Observability | Pattern bị từ chối | Ghi code/metadata, không làm log injection |
| Engine upgrade | Regex parser version đổi | Regression tests/flavor contract |

### 24.2. Tránh benchmark ReDoS trực tiếp trong CI chung

Một test như “pattern xấu phải bị timeout” mà chạy matcher backtracking trực tiếp trên input lớn có thể **treo CI**, nhất là nếu timeout wrapper không ngắt được matcher.

Thay vì vậy:

1. Test syntax/allowlist **trước khi compile**.
2. Test pattern size/text size quotas.
3. Test rejection của những constructs bị policy cấm.
4. Test với **chuỗi rất ngắn** để chứng minh semantics.
5. Dùng **fake worker/mock job** để kiểm tra timeout/cancellation control flow.
6. Nếu cần benchmark complexity, chạy trong **môi trường cô lập, resource capped**, có cơ chế kill rõ ràng và nguồn test được phê duyệt.

## 25. Unit test Python: literal không trở thành regex

Ví dụ pytest:

~~~python
import pytest
import re

def exact_literal_match(value: str, literal: str) -> bool:
    if type(value) is not str or len(value) > 256:
        raise ValueError("Invalid candidate")
    if type(literal) is not str or not (1 <= len(literal) <= 80):
        raise ValueError("Invalid literal")

    # Nếu chỉ cần equality, không cần regex.
    return value == literal

def regex_literal_match(value: str, literal: str) -> bool:
    if type(value) is not str or len(value) > 256:
        raise ValueError("Invalid candidate")
    if type(literal) is not str or not (1 <= len(literal) <= 80):
        raise ValueError("Invalid literal")

    pattern = re.compile(re.escape(literal))
    return pattern.fullmatch(value) is not None

@pytest.mark.parametrize("literal", [
    "report(2026).csv",
    "price*",
    "a+b",
    "name[1]",
    "x|y",
    r"path\item",
])
def test_metacharacters_are_literal(literal):
    assert exact_literal_match(literal, literal)
    assert regex_literal_match(literal, literal)

def test_wildcard_does_not_match_other_text():
    assert not regex_literal_match("anything", ".*")

def test_candidate_must_match_fully():
    assert not regex_literal_match("prefix-abc-suffix", "abc")

def test_limits_are_enforced():
    with pytest.raises(ValueError):
        regex_literal_match("ok", "x" * 81)
    with pytest.raises(ValueError):
        regex_literal_match("x" * 257, "x")
~~~

**Tác dụng:** test kiểm tra **literal semantics** và input lengths. Nó không chứng minh một API khác cho phép raw regex an toàn; cần kiểm tra **tất cả call sites của `re.compile`/`re.search`** nơi source có thể đến từ user.

### 25.1. Đừng dùng `re.escape` để “hợp thức hóa” regex do user viết

Nếu tính năng yêu cầu user-authored regex, test trên chỉ phù hợp cho **literal mode**, không cho advanced regex mode. Hai modes phải có **API contracts và tests riêng**.

## 26. JavaScript test: giữ đúng semantics và flags

Một test đơn giản cho `RegExp.escape` trên runtime hỗ trợ:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function matchesLiteral(candidate, literal) {
  if (typeof candidate !== "string" || candidate.length > 256 ||
      typeof literal !== "string" ||
      literal.length < 1 || literal.length > 80) {
    throw new Error("Invalid arguments");
  }

  // Không cần regex nếu chỉ kiểm tra equality.
  return candidate === literal;
}

test("regex-like input is treated as data", () => {
  assert.equal(matchesLiteral("report.*", "report.*"), true);
  assert.equal(matchesLiteral("report123", "report.*"), false);
  assert.equal(matchesLiteral("a+b", "a+b"), true);
});

test("search term bounds are enforced", () => {
  assert.throws(() => matchesLiteral("abc", "x".repeat(81)));
});

test("global flag has stateful test semantics", () => {
  const re = /a/g;
  assert.equal(re.test("a"), true);
  assert.equal(re.test("a"), false);
});
~~~

Test thứ ba nhắc rằng một `RegExp` có `g` có thể cho kết quả khác giữa các calls do `lastIndex`. Không nên mặc định tái sử dụng regex global để test Boolean filter qua mọi record.

### 26.1. Khi cần integration test search API

- Gửi text `"report.*"` trong **literal mode**; kiểm tra nó không match `report123`.
- Gửi invalid `mode`/`flags`; endpoint trả lỗi 4xx có kiểm soát.
- Gửi raw regex vào endpoint chỉ hỗ trợ literal; nó phải được coi là literal hoặc bị từ chối theo contract, không được đánh giá âm thầm.
- Actor không có quyền regex authoring không compile được pattern.
- Cross-tenant records không xuất hiện trong matching dataset hoặc output.
- Đo query duration, scanned count, matches count và worker cancellation trong test environment.

## 27. Case study: tìm kiếm nhật ký nhiều tenant

Một nền tảng giám sát cho phép mỗi tenant tìm theo `user_agent`, `message` và `request_id`.

### 27.1. Thiết kế ban đầu

API:

~~~json
{
  "pattern": "ERROR.*",
  "scope": "all_logs"
}
~~~

Backend:

~~~python
# ANTI-PATTERN: user pattern không giới hạn và phạm vi quá rộng.
pattern = re.compile(request_body["pattern"])
for event in all_system_logs:
    if pattern.search(event["message"]):
        results.append(event)
~~~

Các vấn đề:

1. User không được tách khỏi **regex syntax**.
2. Pattern nguy hiểm có thể chiếm CPU trên log messages dài.
3. Quét `all_system_logs` trước quyền tenant/role là lỗi nghiêm trọng.
4. Kết quả không có cap có thể tiêu tốn RAM/response bytes.
5. Một saved search job có thể chạy lại pattern tốn tài nguyên nhiều lần.
6. Nếu log message đưa tiếp vào HTML/CSV, còn rủi ro XSS/CSV injection ở downstream sink.

### 27.2. Thiết kế lại: literal search là mặc định

Client:

~~~json
{
  "mode": "literal",
  "field": "message",
  "value": "ERROR.*",
  "limit": 50
}
~~~

Backend:

1. Authenticate actor và xác định tenant/roles.
2. Chọn tập log records đã scoped theo ACL/tenant.
3. Validate `field` trong allowlist.
4. Validate `value` type/length; hiểu là **literal text**.
5. Dùng search/index API phù hợp thay regex, có query/time/scan budgets.
6. Giới hạn result count và paginate.
7. Log audit metadata, không ghi toàn bộ pattern hay secrets nếu không cần.
8. Trả output JSON; UI render message bằng safe text binding.

### 27.3. Advanced regex dành cho analyst

Nếu product vẫn cần advanced regex:

~~~json
{
  "mode": "advanced_regex",
  "field": "message",
  "pattern": "ERROR[0-9]{2}",
  "flags": ["case_insensitive"],
  "limit": 50
}
~~~

Bổ sung:

- Kiểm tra role `LOG_REGEX_SEARCH` do backend quản lý.
- Giới hạn fields và dataset scope.
- Công bố regex flavor, reject pattern unsupported.
- Dùng engine tránh exponential backtracking nếu phù hợp.
- Bounded pattern size, text size, records scanned, matches và concurrency.
- Deadline có cơ chế terminate task, không chỉ trả HTTP timeout.
- Saved rules có owner, version, review và scheduler quota.
- Quan sát CPU, duration, rejection reason và queue pressure.
- Retest sau nâng engine, DB hoặc thay đổi proxy/collector.

### 27.4. Tiêu chí chấp nhận

- Literal text chứa `.` hoặc `*` không thành wildcard.
- Invalid regex mode/flags bị từ chối.
- User không có quyền advanced mode không biên dịch raw regex.
- Tenant A không scan được dữ liệu tenant B.
- Input dài/pattern dài không vào matcher ngoài budget.
- Worker vượt deadline được dừng thực tế.
- Results và output size có giới hạn.
- Không log raw search string thành event metadata tin cậy.
- HTML/CSV exports xử lý dữ liệu log theo sink của chúng.

## 28. Những ngộ nhận phổ biến

**“Regex không phải ngôn ngữ lập trình nên không có injection.”** Không. Regex có cú pháp điều khiển; khi user literal biến thành pattern source, semantics bị thay đổi.

**“Chỉ cần dùng `re.escape` là hết ReDoS.”** Không. `re.escape` giữ một đoạn literal, nhưng pattern cố định xung quanh, input size và tổng số matches vẫn có thể gây cost lớn.

**“Pattern do code viết thì không có ReDoS.”** Sai. Backtracking pattern của developer có thể bị attacker-controlled input làm chậm.

**“Chỉ chặn `(a+)+`.”** Không đủ. Có nhiều cấu trúc mơ hồ và phụ thuộc engine; denylist một vài fragment không tạo bảo đảm complexity.

**“Regex dài dưới 100 ký tự thì an toàn.”** Không đúng. Một pattern ngắn vẫn có cấu trúc gây exponential backtracking; pattern size cap chỉ là một lớp.

**“Có HTTP timeout thì matcher chắc chắn dừng.”** Không. Timeout response không luôn gián đoạn regex đang chạy đồng bộ.

**“Promise.race sẽ hủy được `RegExp.test`.”** Không nhất thiết. Nếu regex block event loop, timer/Promise không ngắt được thao tác đồng bộ.

**“Java Future.cancel(true) luôn ngắt Pattern.matcher.”** Không bảo đảm. Cần đánh giá interrupt/cancellation thực tế hoặc process boundary.

**“Dùng RE2 thì không cần giới hạn.”** Không. RE2 hạn chế catastrophic backtracking với syntax hỗ trợ, nhưng vẫn có chi phí compile/memory, quét dữ liệu và output.

**“SQL parameter binding khiến regex query an toàn.”** Nó bảo vệ SQL grammar, không tự bảo vệ regex engine được DB gọi để match parameter.

**“Có anchors thì mọi regex tuyến tính.”** Không. Anchors có thể giảm số vị trí thử nhưng không loại nested ambiguous backtracking bên trong.

**“Cấm raw regex ở UI là đủ.”** Không. API có thể bị gọi trực tiếp hoặc saved pattern từ DB/queue/AI có thể đi vào matcher sau đó.

**“User có quyền đọc log nghĩa là được chạy mọi regex trên tất cả log.”** Không. Pattern authoring, scan cost và tenant scope là quyền riêng.

**“Regex escape và replacement escape là một.”** Không. Python `re.escape`/Java `Pattern.quote` dành cho pattern; replacement strings có grammar riêng.

**“Regex chạy nhanh trên một test nhỏ thì chắc chắn an toàn.”** Không. Complexity có thể tăng rất mạnh ở input dài hoặc gần-match.

**“Regex engine của frontend và backend giống nhau.”** Không nhất thiết. Syntax, Unicode, flags và matching algorithm khác theo runtime.

## 29. Checklist code review user-controlled regex

1. Input user là **literal text** hay chủ động là regex authoring?
2. API có nêu rõ `mode` và contract không, hay gọi regex âm thầm?
3. Có nơi nào đưa request/DB/webhook/AI output trực tiếp vào `re.compile`, `RegExp`, `Pattern.compile`, PCRE hoặc DB regex API?
4. Có nối user text vào pattern mà **không escape theo engine** không?
5. Có thể bỏ regex và dùng exact/contains/prefix/enum/typed DSL không?
6. Khi cần literal escaping, đã dùng đúng API như `re.escape`, `RegExp.escape`, `Pattern.quote`?
7. Pattern cố định quanh input đã được review ReDoS và semantics chưa?
8. Có nhầm pattern escaping với replacement escaping (`Matcher.quoteReplacement`, callable replacement) không?
9. Có cho user điều khiển flags, match/search/global mode mà không allowlist không?
10. Có dùng `fullmatch` khi validate toàn chuỗi, không dùng search vô tình?
11. Engine nào thực sự compile/match? Có dùng RE2/linear-time engine nếu hỗ trợ tính năng?
12. Nếu engine backtracking, có đánh giá nested quantifiers/overlapping alternatives/lookarounds/backrefs?
13. Có giới hạn pattern bytes, input bytes, nhóm, số matches, records scanned và output?
14. Timeout có **thực sự dừng** matcher/job hay chỉ dừng request/Promise?
15. Có isolation/process quotas/rate/concurrency controls cho user-authored patterns?
16. Tenant/ACL scope có được áp **trước matching**, không để regex quyết định authorization?
17. Saved rules từ DB có owner/version/approval và revalidation lúc chạy?
18. Regex trong SQL/NoSQL/search engine có policy riêng ngoài parameter binding?
19. Unicode/case/normalization và backend/frontend flavor có nhất quán?
20. Có test invalid syntax, metacharacter literals, empty matches, flags, huge output và cross-tenant?
21. Có kiểm thử resource behavior trong môi trường cô lập, không stress CI production?
22. Log lỗi pattern có chứa secrets hay tạo log injection không?
23. Result được đưa sang HTML/CSV/template/shell/AI có được bảo vệ ở sink mới?
24. Sau nâng runtime/regex library/DB, có regression tests đúng environment?

## 30. Bài tập thực hành

### Bài 1 — Tách literal khỏi regex

Một endpoint nhận `"report(2026).csv"` và gọi `re.compile(user_query)`.

**Yêu cầu:** xác định ranh giới data-to-pattern; sửa bằng substring/equality hoặc `re.escape` nếu bắt buộc dùng regex. Viết test với dấu `.`, `(`, `)` và `*`.

### Bài 2 — ReDoS không cần user pattern

Developer dùng `^(a+)+$` để validate một trường, còn user chỉ gửi giá trị của trường đó.

**Yêu cầu:** giải thích tại sao vẫn có ReDoS với một backtracking engine, phân tích nguyên nhân nested quantifiers, đề xuất pattern đơn giản hơn và input limits. Không chạy stress test.

### Bài 3 — Regex timeout không phải hủy công việc

Một Node.js endpoint dùng `Promise.race([doRegexSync(), timeoutPromise])` với regex đồng bộ.

**Yêu cầu:** giải thích vì sao event loop có thể vẫn bị block; đề xuất engine có time bounds phù hợp hoặc worker/process với watchdog và resource quotas.

### Bài 4 — Saved search rule

Một user tạo regex và lưu vào DB bằng prepared SQL. Cron job đọc pattern để quét logs mỗi phút.

**Yêu cầu:** phân tích second-order regex injection, quyền author/run, scheduler quotas, runtime revalidation, tenant scope và cancellation.

### Bài 5 — SQL regex operator

Một SQL query có parameter chứa regex do user đưa. SQL injection đã bị chặn nhờ bound parameter.

**Yêu cầu:** giải thích tại sao regex injection hoặc ReDoS vẫn có thể tồn tại; đề xuất policy cho syntax/cost và index/query planning.

### Bài 6 — Replacement string

Một tính năng thay thế text nhận cả `pattern` và `replacement`.

**Yêu cầu:** phân biệt grammar của regex pattern và replacement template. Dùng `Matcher.quoteReplacement` trong Java hoặc callable replacement của Python khi replacement chỉ là dữ liệu.

### Bài 7 — API multi-tenant

Một log-search API cho user viết raw regex và quét mọi log trước khi lọc theo tenant.

**Yêu cầu:** thiết kế lại flow authenticate → tenant/ACL scope → typed filter/regex permission → bounded match → pagination; nêu test đảm bảo không scan dữ liệu ngoài phạm vi.

## 31. Tổng kết

**User-controlled regex** là một ranh giới bảo mật quan trọng bởi một pattern không phải text thông thường: nó là **source của một ngôn ngữ** có cú pháp điều khiển và chi phí thực thi phụ thuộc vào engine/input. Nếu chức năng chỉ cần tìm **literal**, ưu tiên string operations hoặc escape input theo **đúng regex engine và vị trí sử dụng**. Nếu sản phẩm chủ động cho phép regex authoring, phải coi đó là một khả năng có **quyền, flavor được công bố, giới hạn cú pháp và ngân sách tài nguyên**.

**ReDoS** có thể xảy ra từ pattern do người dùng nhập hoặc pattern do developer viết nhưng input do attacker điều khiển. Phòng vệ cần kết hợp: review độ phức tạp, engine tránh catastrophic backtracking khi phù hợp, giới hạn pattern/text/output, giới hạn records/concurrency, deadline **có cancellation thực sự**, isolation và quan sát vận hành. Regex escaping **không** thay complexity review; HTTP timeout **không** thay process cancellation; regex engine tuyến tính **không** thay quotas và authorization.

Nguyên tắc xuyên suốt module phòng chống injection là **tách dữ liệu khỏi cú pháp và giữ quyền theo từng sink**. Một string đã lưu an toàn bằng SQL parameter binding vẫn không tự đáng tin khi được compile thành regex; một kết quả tìm kiếm đã được regex-filter an toàn vẫn cần bảo vệ khi đi sang HTML, CSV, log, template, shell hoặc hệ thống AI.
