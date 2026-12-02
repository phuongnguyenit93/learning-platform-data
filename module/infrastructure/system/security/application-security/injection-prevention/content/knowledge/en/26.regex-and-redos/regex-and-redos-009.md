# Safe regex engine: lựa chọn bộ máy regex chống ReDoS trong ứng dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **ReDoS (Regular Expression Denial of Service)** và phân biệt regex injection, catastrophic backtracking, thời gian compile và matching.
2. Hiểu vì sao các regex engine dựa trên automata như **RE2**, Go `regexp`, Rust `regex`, **RE2/J** và `RegexOptions.NonBacktracking` của .NET giúp tránh một số kiểu tăng trưởng thời gian nguy hiểm.
3. Nhận diện những cú pháp có thể không được hỗ trợ trong safe engine, đặc biệt backreferences, lookaround, recursion, và biết cách viết lại bằng code có kiểu.
4. Phân biệt **pattern source**, **input text**, **execution capability** và **quyền trên dữ liệu**; không để literal input biến thành cú pháp regex ngoài ý định.
5. Chọn đúng `fullmatch`/`matches()`/`MatchString`, anchors, Unicode semantics và có kế hoạch migration giữa các regex engines.
6. Đặt giới hạn cho pattern, input, compile, memory, cache, kết quả, concurrency và worker timeout.
7. Kiểm thử worst-case *nonmatching suffix*, unsupported syntax, Unicode, data authorization, regression và output theo từng sink.
8. Nhận ra khi nào **literal string operations, enum, parser có cấu trúc** tốt hơn regex.

## 1. “Safe regex engine” là gì?

**Regex (regular expression)** là một ngôn ngữ mô tả mẫu ký tự. Ngoài việc kiểm tra ID, số điện thoại hoặc tên file, regex được dùng để lọc log, thực hiện truy vấn tìm kiếm, nhận diện chuỗi trong sự kiện bảo mật và trích xuất các trường dữ liệu.

Bản thân một regex có **cú pháp thực thi**: `+`, `*`, `?`, `|`, `( )`, `[ ]` và các construct riêng của từng engine. Do đó, nếu một client được quyền đưa text vào **pattern source**, dữ liệu này có thể thay ý nghĩa phép so khớp.

Mặt khác, một số regex engines tìm kết quả bằng **backtracking**. Với pattern mơ hồ và input bất lợi, số lần thử có thể tăng rất nhanh đến mức request tiêu tốn nhiều CPU: **ReDoS**.

**Safe regex engine** trong phạm vi bài này là engine được thiết kế để tránh hiện tượng **catastrophic backtracking** trên tập regex được hỗ trợ, thường nhờ kỹ thuật finite automata (NFA, DFA hoặc thuật toán lai). Ví dụ tiêu biểu là **Google RE2**, **Go `regexp`**, **Rust `regex`**, **RE2/J** và chế độ **.NET NonBacktracking**.

Từ “safe” **không** có nghĩa mọi regex chạy luôn nhanh, mọi pattern đều hợp nghiệp vụ hoặc mọi dữ liệu được trả về đã có quyền. Safe engine chỉ giảm một **lớp rủi ro thuật toán**. Vẫn phải giới hạn input, pattern size, số lần chạy, output, memory và quyền truy cập dữ liệu.

Đây là kiến thức thuộc chương **Regex và ReDoS** trong module phòng chống injection: cần giữ đúng ranh giới giữa **regex source — text được kiểm tra — tài nguyên thực thi — quyền dữ liệu**.

## 2. Ba nguồn chi phí khác nhau khi dùng regex

| Loại chi phí | Nguyên nhân | Kiểm soát cần thiết |
| --- | --- | --- |
| **Compile** | Pattern dài, nhiều nhánh/nhóm, Unicode class, repetition count, nhiều pattern duy nhất | Pattern byte limit, syntax policy, automaton/memory budget, cache có giới hạn |
| **Match/search** | Text lớn, pattern backtracking, scan nhiều record, lặp nhiều lượt | Safe engine, input limit, time/CPU/concurrency quotas |
| **Output và downstream** | Quá nhiều matches/captures, kết quả trả về lớn, query nhiều tenant | Match count limit, result bytes, pagination, authorization, redaction |

Không nên nói “độ phức tạp regex là O(n)” mà không chỉ rõ **n là gì**. Với một pattern cố định, automata-based matching thường có chi phí tăng tuyến tính theo chiều dài input; nhưng hệ số còn phụ thuộc pattern, trạng thái automaton, Unicode và triển khai engine.

Một service có thể dùng RE2 nhưng vẫn gặp DoS nếu compile hàng chục nghìn pattern mới mỗi giây hoặc scan hàng trăm GB log theo mỗi request. Safe engine không biến một endpoint thiếu quota thành dịch vụ vô hạn tài nguyên.

## 3. Ví dụ kinh điển: catastrophic backtracking

Xét pattern:

```regex
^(a+)+$
```

Phần `a+` có thể khớp nhiều chữ `a`; nhóm bên ngoài lại được lặp bằng `+`. Với một chuỗi dài gồm `a` rồi có một ký tự khác ở cuối, một backtracking engine có thể phải thử nhiều cách phân đoạn trước khi kết luận **không match**.

```text
Pattern: ^(a+)+$

Input khớp:
  aaaaaaaa

Input gần khớp nhưng thất bại:
  aaaaaaaaX
```

Ví dụ khác:

```regex
^(a|aa)+$
```

Hai nhánh `a` và `aa` chồng lấp, có thể tạo nhiều tổ hợp trên đoạn `aaaa...`. Những pattern này **không đồng nghĩa mọi regex engine đều chậm**: automata-based engine có thể dùng tập trạng thái để tránh thử lại tất cả đường backtracking.

Điểm cần kiểm thử là **worst-case nonmatch**: input có tiền tố thỏa rất nhiều điều kiện nhưng hỏng ở phần cuối. Các test chỉ dùng dữ liệu khớp hoàn toàn thường bỏ qua tình huống này.

**Không dùng input cực dài để đo pattern nguy hiểm trên production.** Nếu cần benchmark backtracking engine, chạy trong process/test worker có giới hạn thời gian và RAM, dừng khi thấy dấu hiệu phi tuyến, không tăng kích thước vô hạn.

## 4. Backtracking khác finite automata như thế nào?

Backtracking matcher thử một đường lựa chọn; nếu đường đó thất bại, nó quay lại điểm có nhiều lựa chọn và thử đường khác. Cơ chế này hỗ trợ nhiều tính năng phức tạp nhưng có thể kiểm tra lại cùng một vùng input nhiều lần.

Một automata-oriented matcher biên dịch regex được hỗ trợ thành biểu diễn trạng thái và cập nhật **tập trạng thái đang có thể khớp** khi đọc input. Nó tránh được nhiều kiểu “thử mọi cách chia đoạn” của backtracking engine.

```mermaid
flowchart TD
    A["Pattern cố định / pattern policy"] --> B["Safe regex compiler"]
    B --> C["Finite automaton / state machine"]
    D["Input text bị giới hạn kích thước"] --> E["Match/search qua các trạng thái"]
    C --> E
    E --> F["Match / no match / bounded captures"]
    F --> G["Authorization + output policy"]
```

Regex theo nghĩa lý thuyết có những thuật toán match với thời gian tuyến tính theo input khi pattern/automaton cố định. Trong engine thực tế, **compile cost, bộ nhớ automaton, capture handling và Unicode** vẫn cần quản lý.

Một số tính năng regex không thuộc lớp regular expression thuần, nổi bật là **backreferences**. Nhiều safe engines từ chối chúng có chủ đích để giữ mô hình và bảo đảm hiệu năng. Đừng “sửa lỗi không tương thích” bằng cách âm thầm chạy lại pattern trong một backtracking engine.

## 5. Ba ranh giới tin cậy trong một lời gọi regex

| Thành phần | Ví dụ | Điều phải kiểm soát |
| --- | --- | --- |
| **Pattern source** | `\Aord_[A-Za-z0-9_-]{1,40}\z` | Có phải hằng/registry đã review? Nếu user-authored thì grammar và compile quota nào? |
| **Input text** | `ord_A123` hoặc log line | Kiểu, bytes/length, nguồn, tenant, số lần scan |
| **Execution/resource budget** | Engine type, cache, timeout, match count | CPU, RAM, worker, cache eviction, output |

```mermaid
flowchart TD
    A["Client/API/queue/database"] --> B{"Đầu vào là gì?"}
    B -- "Value cần kiểm tra" --> C["Parse kiểu + giới hạn size"]
    B -- "Regex pattern được phép soạn" --> D["Pattern policy + syntax + quota"]
    E["Pattern hằng ứng dụng"] --> F["Safe engine"]
    D --> F
    C --> G["Bounded matcher"]
    F --> G
    G --> H["Bounded output + quyền dataset/field"]
```

**Regex injection** là lỗi để dữ liệu dự định là *literal* đi vào **cú pháp regex**. **ReDoS** là lỗi hiệu năng: có thể xuất hiện **ngay cả khi pattern là hằng do developer viết**. **Broken authorization** là lỗi độc lập: user có thể chạy một pattern hợp lệ trên dữ liệu của người khác.

Không đánh đồng ba vấn đề.

## 6. So sánh các engine và lựa chọn theo nền tảng

| Hệ sinh thái | Engine/phương án | Đặc tính đáng chú ý | Giới hạn |
| --- | --- | --- | --- |
| Go | `regexp` chuẩn | RE2-style syntax; thiết kế với giới hạn matching tuyến tính theo input | Không hỗ trợ nhiều PCRE constructs |
| C/C++ | Google **RE2** | Tránh catastrophic backtracking cho tập cú pháp hỗ trợ | Pattern/compile/memory vẫn tốn tài nguyên |
| Rust | Crate `regex` | Thiết kế hiệu năng theo automata; có builder size limits | Syntax và Unicode behavior khác PCRE |
| JVM | **RE2/J** | Phương án theo RE2 cho Java | Không phải drop-in thay hoàn toàn `java.util.regex` |
| .NET | `RegexOptions.NonBacktracking` | Chế độ thuật toán không backtracking trong runtime hỗ trợ | Một số constructs/semantics không tương thích |
| Java/JVM | `java.util.regex.Pattern` | Tính năng rộng, backtracking | Không có bảo đảm tuyến tính tổng quát |
| Python | `re` chuẩn | Dễ dùng, backtracking | Không tự giới hạn worst-case cho mọi pattern |
| JavaScript | `RegExp` thông dụng | Hành vi tối ưu phụ thuộc engine/browser | Không mặc định có portable safe-engine switch |

Đây không phải bảng “engine nào nhanh nhất”. Một engine tối ưu cho search hàng triệu bản ghi có thể khác lựa chọn tối ưu cho kiểm tra 40 ký tự ID. Hãy đánh giá **worst-case guarantee, syntax, memory, Unicode, API, license, build/deployment và integration tests**.

Không suy luận từ tên “regex”, “DFA”, “fast” hoặc một benchmark average-case rằng một thư viện có cùng bảo đảm ReDoS như RE2. Nếu chọn thư viện chuyên dụng khác, cần đọc chính sách feature và performance của phiên bản thực tế.

## 7. RE2 và những tính năng không được hỗ trợ

RE2 hỗ trợ nhiều construct thông thường: literal, character class, alternation, quantifier, group/captures và anchors. Tuy vậy, nó từ chối những tính năng đòi mô hình thực thi khác hoặc không phù hợp thiết kế, ví dụ:

- **Backreferences**, chẳng hạn `(a)\1`.
- **Lookahead/lookbehind**, chẳng hạn `(?=admin)` hoặc `(?<=x)`.
- Một số PCRE-only constructs như recursion, conditional subpatterns, atomic/backtracking control verbs.

Cú pháp cụ thể giữa RE2, Go `regexp`, RE2/J và các wrapper **không nhất thiết giống tuyệt đối**. Hãy kiểm tra với engine đã chọn thay vì chỉ dựa vào một cheat sheet chung.

Ví dụ biểu thức ID cố định:

```regex
\Aord_[A-Za-z0-9_-]{1,40}\z
```

Giá trị được yêu cầu là *toàn bộ chuỗi* bắt đầu bằng `ord_` và theo sau là 1–40 ký tự ASCII trong tập cho phép. Nếu business chỉ cần ID có quy tắc đó, không có lý do cho người dùng tự gửi cả một regex.

**Unsupported syntax là tín hiệu phải sửa thiết kế**: dùng code tường minh, tách điều kiện hoặc một parser phù hợp. Không tự động fallback sang PCRE/Java Pattern/JavaScript RegExp chỉ để “pattern chạy được”.

## 8. Go regexp: pattern hằng, input có giới hạn

Go `regexp` là lựa chọn hợp lý khi chỉ cần syntax nó hỗ trợ.

```go
package validation

import (
    "errors"
    "regexp"
)

var orderID = regexp.MustCompile(
    `\Aord_[A-Za-z0-9_-]{1,40}\z`,
)

func ValidateOrderID(value string) error {
    // Với ID ASCII, len(value) đếm đúng số byte được phép.
    if len(value) < 5 || len(value) > 44 {
        return errors.New("ID ngoài phạm vi")
    }
    if !orderID.MatchString(value) {
        return errors.New("ID không hợp lệ")
    }
    return nil
}
```

Tính chất:

1. Pattern là **source hằng** của ứng dụng, không ghép từ request.
2. `MustCompile` phù hợp với literal do developer kiểm soát; lỗi cú pháp được phát hiện lúc khởi tạo. Pattern từ config/user không nên dùng `MustCompile` mà cần `Compile` và xử lý lỗi.
3. Input bị giới hạn byte trước khi match.
4. `\A`/`\z` chỉ rõ ranh giới toàn bộ text theo syntax engine.
5. `MatchString` không tạo hàng nghìn kết quả/captures.

**Quan trọng:** Một order ID đúng format vẫn có thể thuộc tenant khác. Sau validation, database truy vấn phải có **parameter binding và object authorization**.

## 9. Rust regex: kiểm soát compile/memory budget

Crate `regex` của Rust phù hợp cho nhiều use case cần tránh catastrophic backtracking đối với cú pháp hỗ trợ. Có thể cấu hình một phần budget ở builder:

```rust
use regex::{Regex, RegexBuilder};

fn build_order_id_regex() -> Result<Regex, regex::Error> {
    RegexBuilder::new(r"\Aord_[A-Za-z0-9_-]{1,40}\z")
        .size_limit(1 << 20)
        .build()
}

fn valid_order_id(re: &Regex, value: &str) -> bool {
    value.len() <= 44 && re.is_match(value)
}
```

`size_limit` giới hạn kích thước compiled representation theo cơ chế của crate; nó **không phải hard cap cho toàn bộ RAM process**. Khi pattern và input đều rất lớn, cần thêm giới hạn byte, concurrency và worker resource budget.

Trong Rust, `str::len()` đo số **byte UTF-8**. Điều này hợp với ID ASCII; nhưng với tên người dùng Unicode cần tách byte count, code point và grapheme length.

**Đừng coi “compiles successfully” là “safe business operation”**: một regex có thể được compile hợp lệ nhưng vẫn scan dữ liệu quá lớn, trả quá nhiều kết quả hoặc dùng trên tenant ngoài quyền.

## 10. Java RE2/J: thực sự thay engine

`java.util.regex.Pattern` là engine phổ biến nhưng có mô hình backtracking. Khi cần bảo đảm tốt hơn cho input không tin cậy, ứng dụng JVM có thể sử dụng **RE2/J**.

```java
import com.google.re2j.Pattern;

public final class OrderIds {
    private static final Pattern ORDER_ID =
        Pattern.compile("ord_[A-Za-z0-9_-]{1,40}");

    public static boolean valid(String value) {
        if (value == null || value.length() < 5 || value.length() > 44) {
            return false;
        }
        // matches() yêu cầu khớp toàn bộ input.
        return ORDER_ID.matcher(value).matches();
    }
}
```

Điểm bảo vệ:

- Import `com.google.re2j.Pattern` là **thay đổi engine thật**, không phải chỉ đặt flag cho Java regex.
- `matches()` khác `find()`: một bên khớp toàn chuỗi, bên kia có thể tìm substring.
- Pattern không chứa lookaround/backreference.
- Pattern hằng được compile một lần.

Cần pin và kiểm tra dependency. Pattern Java cũ có thể sử dụng construct RE2/J không hỗ trợ; không bắt lỗi rồi **đánh giá lại chính pattern user-authored bằng `java.util.regex.Pattern`**.

Java `String.length()` đếm UTF-16 code units; với alphabet ASCII như ví dụ, kiểm tra độ dài phù hợp. Với Unicode, không suy luận `length()` bằng số ký tự người dùng nhìn thấy.

## 11. .NET: chế độ RegexOptions.NonBacktracking

Trong các runtime .NET có hỗ trợ chế độ này, có thể chọn **non-backtracking matching**:

```csharp
using System;
using System.Text.RegularExpressions;

public static class OrderIds
{
    private const string Pattern =
        @"\Aord_[A-Za-z0-9_-]{1,40}\z";

    public static bool Valid(string? value)
    {
        if (value is null || value.Length < 5 || value.Length > 44)
            return false;

        return Regex.IsMatch(
            value,
            Pattern,
            RegexOptions.NonBacktracking | RegexOptions.CultureInvariant,
            TimeSpan.FromMilliseconds(100)
        );
    }
}
```

`RegexOptions.NonBacktracking` thay đổi chế độ thuật toán đối với tập regex tương thích. `CultureInvariant` giúp ổn định một số semantics phụ thuộc culture; timeout là lớp phòng vệ thêm chứ **không phải cách chứng minh regex tuyến tính**.

**Giới hạn:** Một số lookaround, backreferences và constructs khác không được hỗ trợ. Nếu pattern không compile, hãy tách thành business logic hoặc thay pattern; không fallback sang mặc định backtracking chỉ vì ứng dụng cần “chạy bằng mọi giá”.

Một timeout matcher cũng không giới hạn tổng CPU từ **hàng nghìn request đồng thời**. Resource quotas cần áp ở cấp service và worker.

## 12. JavaScript RegExp: đừng giả định được bảo đảm tuyến tính

Trong JavaScript/Node.js, `RegExp` thường có nhiều tính năng và các tối ưu phụ thuộc runtime, nhưng không nên xem `new RegExp(input)` là một safe regex sandbox.

```javascript
// KHÔNG AN TOÀN nếu client được tùy ý chọn pattern:
app.get("/search", (req, res) => {
  const pattern = new RegExp(req.query.pattern);
  const results = largeDataset.filter(row => pattern.test(row.message));
  res.json(results);
});
```

Lỗi độc lập:

- User kiểm soát **pattern source**.
- Pattern mơ hồ có thể làm backtracking tăng cao.
- `largeDataset` chưa được giới hạn theo tenant/authorization.
- Search không có scan budget, result count/size limit.
- Khi thêm flag `g`/`y`, `RegExp.lastIndex` là state mutable cần kiểm soát.

Nếu business chỉ cần tìm literal text, tránh regex:

```javascript
function containsLiteral(text, needle) {
  if (typeof text !== "string" || typeof needle !== "string") {
    throw new TypeError("Input sai kiểu");
  }
  if (text.length > 10_000 || needle.length > 64) {
    throw new RangeError("Input vượt hạn mức");
  }
  return text.includes(needle);
}
```

Nếu cần user-authored patterns trên Node, chọn binding/service dùng safe engine được duy trì hoặc thiết kế worker có isolation và quotas. Không mặc định một tính năng engine thử nghiệm/flag đặc biệt luôn tồn tại trên **mọi** version Node/browser.

## 13. Python re: compile không phải sanitizer

Python `re` là backtracking-oriented; không có bảo đảm tuyến tính tổng quát cho pattern tùy ý.

```python
import re

ORDER_ID = re.compile(r"ord_[A-Za-z0-9_-]{1,40}")

def valid_order_id(value: object) -> bool:
    if not isinstance(value, str):
        return False
    if len(value) < 5 or len(value) > 44:
        return False
    return ORDER_ID.fullmatch(value) is not None
```

Pattern này đơn giản, hằng và input nhỏ, nên thực tế dễ kiểm soát. Tuy nhiên:

- `re.compile` chỉ kiểm tra/biên dịch pattern, không bảo đảm nó tránh ReDoS.
- `re.fullmatch` yêu cầu toàn chuỗi, **không sửa độ phức tạp** của một pattern mơ hồ.
- `re.escape` thích hợp cho **literal text** chứ không phải bộ sanitizer user-authored regex.
- Regex bindings đến RE2 trên Python có thể có API/flags/Unicode khác chuẩn `re`; kiểm tra version và test compatibility.
- HTTP timeout không chắc ngừng được một synchronous regex call đang chiếm CPU.

Nếu một hệ thống cần chạy regex do tenant nhập, cân nhắc safe engine binding hoặc execution service chuyên biệt. Đừng coi `re.compile(user_pattern)` là phương án an toàn chỉ vì đã kiểm tra `len(user_pattern)`.

## 14. Unsupported constructs: viết lại bằng logic tường minh

Ví dụ một regex dùng lookaheads:

```regex
^(?=.*[A-Z])(?=.*[0-9]).{8,64}$
```

Nó mô tả một chuỗi có ít nhất một ký tự uppercase ASCII, một digit và độ dài nhất định. Một số safe engines không hỗ trợ lookahead. **Không nên** thử safe engine, gặp lỗi rồi tự động fallback sang backtracking engine.

Thay vào đó:

```python
def meets_demo_rule(value: object) -> bool:
    if not isinstance(value, str):
        return False
    if not (8 <= len(value) <= 64):
        return False
    return (
        any("A" <= c <= "Z" for c in value)
        and any("0" <= c <= "9" for c in value)
    )
```

Đây là ví dụ cách tách **biểu thức phức tạp thành các điều kiện có kiểu**, không phải khuyến nghị xây password policy production chỉ dựa vào chữ hoa/chữ số.

Với backreference để yêu cầu hai phần giống nhau, hãy parse/tách rồi **so sánh string**. Với grammar lồng nhau phức tạp (JSON, HTML, URL), ưu tiên parser chuyên dụng. Safe regex engine không thay được một parser cho ngôn ngữ có cấu trúc.

## 15. Regex injection khác ReDoS

**Regex injection** xảy ra khi dữ liệu dự định là một literal bị chèn vào regex pattern:

```javascript
// KHÔNG AN TOÀN nếu username phải được so sánh literal:
const pattern = new RegExp("^" + request.username + "$");
```

Một username chứa `.`, `*`, `|` hoặc ngoặc có thể đổi ngữ nghĩa. Trên backtracking engine, một số input còn có thể tạo pattern rất tốn CPU.

**ReDoS** có thể xảy ra ngay cả khi pattern **hằng** và attacker chỉ điều khiển **text cần kiểm tra**.

| Tình huống | Regex injection? | ReDoS? |
| --- | --- | --- |
| Pattern hằng `(a+)+$`, input từ client | Không nhất thiết | Có thể trên backtracking engine |
| Client điền literal vào pattern qua nối chuỗi | Có thể | Có thể |
| API chuyên cho user tự soạn regex, dùng safe engine | Không tự là injection nếu đúng quyền | Giảm nguy cơ bùng nổ nhưng vẫn cần quotas |
| Pattern hằng trên RE2, input bounded | Không nếu source được giữ riêng | Giảm đáng kể nguy cơ catastrophic backtracking |
| Pattern an toàn dùng trên dataset tenant khác | Không cần có injection | Có lỗi authorization/data leakage |

Nếu muốn so sánh **literal**, dùng phép so sánh hoặc API literal text. Nếu muốn user có quyền soạn **expression**, phải thiết kế tính năng riêng với syntax, quota, quyền và logging phù hợp.

## 16. Escaping literal text đúng vai trò

Ví dụ Python `re.escape`:

```python
import re

def contains_literal(haystack: str, literal: str) -> bool:
    if not isinstance(haystack, str) or not isinstance(literal, str):
        return False
    if len(haystack) > 10_000 or len(literal) > 64:
        return False
    return re.search(re.escape(literal), haystack) is not None
```

Trong trường hợp này, `literal` **không được phép thành regex source**; nó được escape rồi tìm như text. Thực tế `literal in haystack` thường đơn giản hơn.

**Không gọi regex escaping là sanitizer cho regex do user viết.** Sau `re.escape`, ý nghĩa regex do user soạn mất đi; đó là thiết kế đúng **nếu input vốn chỉ là literal**. Nếu user được quyền soạn pattern, cần policy cho một ngôn ngữ biểu thức, không phải escape toàn bộ.

Regex escaping khác **HTML escaping**, **URL encoding**, **SQL parameter binding**. Một input được escape đúng theo regex vẫn phải được xử lý riêng ở sink tiếp theo.

## 17. Full match, search, anchors và multiline

Cùng pattern nhưng API khác có thể tạo kết quả khác:

| API | Ý nghĩa | Hệ quả bảo mật |
| --- | --- | --- |
| `search`/`find` | Tìm một substring khớp | Có thể chấp nhận chuỗi chứa prefix/suffix không hợp lệ |
| `match` tại đầu | Khớp ở đầu text | Chưa chắc toàn bộ text |
| `fullmatch`/`matches()` | Cả text phải khớp | Phù hợp validator ID |
| `MatchString` | Xác định có match theo pattern | Phải dùng anchors khi muốn full match |
| `^...$` | Anchor theo engine/flags | Semantics với newline/multiline có thể khác |
| `\A...\z` | Anchors tuyệt đối ở engines hỗ trợ | Xác minh syntax/version |

Ví dụ API chỉ cho order ID mà dùng `search("ord_123")` trên `"prefix ord_123 suffix"` thì **false acceptance**. Engine tuyến tính không tự chữa sai logic validator.

Cần test:

- Input có newline ở cuối.
- Input có nhiều dòng và flags multiline.
- Empty string, Unicode separators và NUL.
- Prefix/suffix ngoài contract.
- Regex global/mutable state ở JavaScript.
- Trường hợp capture vs whole-string match.

Khi có API whole-match thực sự, ưu tiên nó thay vì chỉ tin `^/$` trên một engine chưa kiểm tra.

## 18. Unicode, alphabet và độ dài

“Độ dài” không phải một khái niệm đồng nhất:

- Go/Rust `len` trên string thường phản ánh **UTF-8 bytes**.
- JavaScript/Java `String.length` đếm **UTF-16 code units**.
- Python `len(str)` thường đếm Unicode code points.
- Ký tự người dùng nhìn thấy có thể gồm nhiều code points (grapheme clusters).

Ngoài ra, `\w`, `\d`, `\s`, Unicode categories, case folding và normalization có thể khác nhau giữa engine và flags.

Một ID theo chuẩn **ASCII-only** nên dùng alphabet tường minh `[A-Za-z0-9_-]`. Với tên người dùng đa ngôn ngữ, cần một policy Unicode riêng, không “nới” bằng `\w+` mà không có test.

Ví dụ một chữ có dấu có thể được biểu diễn bằng code point dựng sẵn hoặc tổ hợp ký tự base + combining mark. Nếu có bước **normalize sau validation**, kết quả có thể thay đổi so với regex đã kiểm tra.

**Safe regex engine không quyết định Unicode policy hoặc uniqueness.** Các quyết định này thuộc domain schema và cần được kiểm chứng ở API, database và frontend.

## 19. Input và pattern budgets

Ngay cả safe engine vẫn có các dạng resource exhaustion:

- User gửi pattern với rất nhiều nhánh hoặc count lớn.
- Mỗi request compile pattern mới thay vì reuse.
- Hàng nghìn tenants tạo compiled-regex cache không giới hạn.
- Search trên log corpus rất lớn.
- Trả về quá nhiều matches/captures.
- Regex scan lặp lại trong vòng lặp qua nhiều bản ghi.
- Nhiều request chạy đồng thời vượt CPU/RAM budget.
- Unicode character classes làm tăng compile/memory cost.

Nên đặt chính sách:

| Tài nguyên | Giới hạn |
| --- | --- |
| Input bytes | Max body/haystack trước matcher |
| Pattern bytes | Max pattern source và syntax whitelist |
| Compile size | Engine-specific automaton/program memory budget |
| Compile frequency | Rate limit và caching có eviction |
| Match iterations | Giới hạn số lần match mỗi request/job |
| Dataset scan | Time range, tenant scope, số record/bytes |
| Captures/output | Max match count, output bytes, pagination |
| Concurrency | Per-principal/tenant/service quotas |
| Runtime | Timeout/cancellation/worker CPU budget |
| Storage/cache | TTL/LRU, pattern version, max entries |

**Giá trị số phải theo use case.** ID 44 bytes có thể được validate trong một lời gọi rất nhỏ. Bộ lọc log theo ngày cần scan budget, pagination và authorization; không thể dùng cùng một limit máy móc.

## 20. Compile cache và mutable matching state

Compile regex thường tốn công hơn việc tái sử dụng pattern đã compile. Tuy nhiên, cache cũng có rủi ro:

- Cache vô hạn gây RAM growth.
- Cache key thiếu engine flags/version khiến behavior thay đổi không được kiểm soát.
- Cache **result** của tenant B bị dùng cho tenant A.
- Mutable matcher state bị tái sử dụng giữa request.
- `RegExp` JavaScript với flags `g`/`y` có `lastIndex`, có thể làm test tiếp theo trả kết quả khác.

Gợi ý:

```text
pattern registry:
  pattern_id, owner, approved_version, syntax, flags

compiled pattern cache:
  bounded entries + TTL/LRU
  key = pattern ID/version + engine version + flags

match result:
  tenant/principal/document ACL scope
  không reuse nếu quyền hoặc dữ liệu đã thay đổi
```

**Compiled automaton và match result khác nhau.** Có thể chia sẻ automaton bất biến theo khả năng thread-safe của engine; không chia sẻ nhầm result hay mutable context.

## 21. Timeout: có ích nhưng không thay safe engine

Timeout của regex matcher (khi runtime hỗ trợ) là defense in depth:

1. Một timeout có thể chỉ giới hạn **một lần match**.
2. HTTP timeout không chắc ngừng thread đang chạy sync regex.
3. Hàng nghìn request mỗi request mất một khoảng timeout vẫn có thể làm cạn CPU.
4. Timeout quá rộng cho phép attacker giữ worker lâu.
5. Timeout quá chặt có thể chặn input hợp lệ.
6. Khi timeout, app không được **fail open** bằng cách bỏ validation hoặc trả mọi records.

Nếu cần xử lý pattern backtracking do user soạn, dùng **isolated worker process** với CPU/RAM/time limits thực sự, quyền tối thiểu và khả năng kill, hoặc chuyển sang safe engine với grammar giới hạn.

**Thứ tự ưu tiên:** đổi thiết kế nếu không cần regex động → safe engine → size/quota → worker/isolation/timeout. Đừng dùng timeout như lời biện hộ để giữ nguyên một pattern catastrophic backtracking trong API nhạy cảm.

## 22. Pattern source và quyền trên dữ liệu

Một API tìm log có thể nhận:

```json
{
  "datasetId": "logs-a-01",
  "pattern": "timeout|retry",
  "limit": 50
}
```

Ngay cả khi pattern được compile bằng RE2, user A vẫn **không** được xem log tenant B. Cần:

- Authenticate principal, kiểm tra `logs.read` với dataset và field.
- Giới hạn time range, số log files/records, bytes và query concurrency.
- Redact secrets/PII theo policy trước khi trả/snippet.
- Không cho user tùy ý chọn field nhạy cảm qua raw text.
- Rate limit compile/match per tenant.
- Giới hạn output rows, capture bytes, total response size.
- Không log toàn bộ query text/log record nhạy cảm.
- Áp structured error khi pattern unsupported, không lộ stack traces.

```text
principal
  -> authorize dataset/field/time range
  -> load tenant-scoped bounded corpus
  -> safe regex compile/match
  -> redact + bounded output
  -> response và audit
```

Một regex tuyến tính chạy trên **toàn bộ dữ liệu của mọi tenant** vẫn là lỗ hổng bảo mật nghiêm trọng, chỉ khác ReDoS.

## 23. Khi nào không nên dùng regex?

Có nhiều bài toán giải được tốt hơn bằng API có kiểu:

| Nhu cầu | Thay thế |
| --- | --- |
| Tìm một chuỗi literal | `strings.Contains`, `String.includes`, `in` |
| So sánh ID hoặc trạng thái | Exact equality + schema validation |
| Chọn một trong vài role | Enum/allowlist |
| Phân tích JSON/XML | JSON/XML parser an toàn và schema |
| Phân tích URL | URL parser + origin/path policy |
| Phân tích SQL | Query builder/parameter binding |
| Chọn HTML content | DOM/text API + sanitizer theo context |
| Kiểm tra permission | Authentication/authorization service |
| Lọc dữ liệu phức tạp | Structured DSL/AST allowlist |
| So khớp địa chỉ email SMTP | Address parser/mail library |

Một regex “siêu phức tạp” để blacklist XSS, SQL injection hoặc command injection vừa có nguy cơ ReDoS, vừa không bảo vệ đúng grammar của sink. Dùng **parameterization, output encoding và parser của đúng ngôn ngữ**, không ép mọi injection problem vào một regex.

## 24. Migration engine: tránh thay đổi semantics ngoài ý muốn

Chuyển từ backtracking engine sang RE2/NonBacktracking là **thay đổi behavior**, không chỉ thay import.

Cần kiểm tra:

1. Những pattern nào dùng lookaround/backreference và sẽ bị từ chối?
2. `match`/`find`/`fullmatch` có tương đương giữa hai APIs không?
3. Anchors, multiline, dotall, case-insensitive flags có giống không?
4. Unicode character classes và string length có khác không?
5. Captures, named groups và replacement syntax có khác không?
6. Greedy/lazy matching có tạo kết quả được chọn khác trong một số tình huống không?
7. Compile error phải báo rõ hay dùng fallback cố định?
8. Có telemetry theo engine version/pattern version không?

Quy trình:

```text
Inventory regex sinks
  -> phân loại trusted vs user-authored patterns
  -> chọn safe engine hoặc API không-regex
  -> xác định syntax compatibility
  -> xây differential tests (valid/invalid/Unicode/edge cases)
  -> resource budgets + cache
  -> shadow/canary deployment có giám sát
  -> enforcement: reject unsupported patterns, no fallback
```

Nếu một rule cũ dùng backreference để xác minh hai phần giống nhau, tách phần đó rồi so sánh string thay vì chạy lén trong backtracking engine.

## 25. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
| --- | --- |
| “Pattern do developer viết nên không thể ReDoS” | Input từ client vẫn có thể kích hoạt worst-case |
| “Pattern compile được nên an toàn” | Compile chỉ chứng minh syntax trong engine |
| “Regex linear-time thì không còn DoS” | Input/corpus/concurrency/compile/output vẫn tốn tài nguyên |
| “RE2 hiểu mọi cú pháp PCRE” | Backreferences/lookaround và nhiều construct không hỗ trợ |
| “Không có backreference nên pattern trên `re` sẽ tuyến tính” | Ambiguous nested repetition vẫn có thể gây ReDoS |
| “Chỉ cần escape SQL/HTML là regex an toàn” | Escaping phải theo đúng regex literal context |
| “Timeout HTTP sẽ ngừng regex đang chạy” | Có runtime không dừng synchronous matcher |
| “`search` và `fullmatch` giống nhau” | Substring match khác whole-string validation |
| “`\w` là ASCII letters/digits” | Có engine/flags hỗ trợ Unicode rộng hơn |
| “Fallback từ RE2 sang PCRE là vô hại” | Mất bảo đảm chống backtracking bùng nổ |
| “Pattern từ database là trusted” | Có thể do user viết trước đó — second-order source |
| “Safe engine bảo đảm user có quyền xem log” | Authorization là kiểm soát độc lập |
| “Regex phù hợp để sanitize HTML/SQL” | Mỗi ngôn ngữ cần parser/encoding/parameterization riêng |
| “Test một chuỗi hợp lệ chứng minh không ReDoS” | Phải test nonmatching suffix và tăng trưởng |
| “Mọi thư viện mang nhãn ‘fast’ đều safe” | Cần đọc algorithm/version/feature guarantees |

## 26. Checklist code review cho safe regex engine

Khi review code có regex, kiểm tra theo thứ tự:

1. **Pattern source** đến từ literal của code, file config, database, request hay rule do khách hàng tự viết?
2. Đầu vào thực tế được phép là **literal text** hay một biểu thức regex đầy đủ?
3. Engine đang chạy là `re`, `RegExp`, Java `Pattern` hay một safe engine được xác minh?
4. Với safe engine, tên dependency và **version** có phù hợp tài liệu bảo đảm worst-case không?
5. Có chỗ nào bắt compile error rồi **fallback sang engine backtracking** không?
6. Pattern có nested quantifiers, overlapping alternation, backreferences, lookaround, recursion hoặc nhiều captures không?
7. Có dùng `fullmatch`/`matches()` khi yêu cầu validation **toàn bộ chuỗi** không?
8. Anchors, global/multiline flags và Unicode semantics có được test trên engine triển khai không?
9. Có giới hạn input length trước khi regex chạy không? Độ dài đang đo byte, code point hay UTF-16 units?
10. Pattern có size/compile cost/memory budget khi client được phép soạn không?
11. Có compile lại pattern theo từng request/record một cách không cần thiết không?
12. Cache compiled patterns có bounded size/TTL và key gồm flags/version không?
13. Có mutable matcher state được chia sẻ giữa request hay tenant không?
14. Search corpus có được **phân quyền và giới hạn theo tenant** trước scan không?
15. Có giới hạn số lần match, số captures, kích thước output và concurrency không?
16. Khi pattern sai cú pháp hoặc hết quota, service **fail closed** hay bỏ qua điều kiện lọc?
17. Có timeout/cancellation/resource isolation phù hợp cho công việc regex nặng không?
18. Regex được dùng để thay parser của SQL, HTML, URL hoặc một ngôn ngữ phức tạp khác không?
19. Kết quả match có được encode/bind đúng sink tiếp theo như HTML, log, CSV hoặc SQL không?
20. Test có bao gồm nonmatching suffix, unsupported syntax, input dài và Unicode variations không?
21. Có regression test sau đổi engine/runtime/flags không?
22. Có audit và metrics về compile errors, timeouts, resource usage và reject counts mà không log dữ liệu nhạy cảm không?
23. Một regex safe về CPU có đang cấp quyền đọc tài liệu, log hoặc object ngoài quyền không?
24. Có phương án đơn giản hơn bằng **enum/typed predicate/literal search** không?

**Điểm trọng tâm:** grep tìm `new RegExp` hoặc `Pattern.compile` chỉ phát hiện một số sinks. Hàm tên `validateId`, `searchRecords` hoặc `matchRule` có thể bọc regex, và một thư viện query/filter có thể sinh regex gián tiếp. Cần truy vết nguồn input đến **matcher thực tế**.

## 27. Ma trận kiểm thử hiệu năng, cú pháp và phân quyền

Tất cả thử nghiệm được chạy trong môi trường được cấp phép với fixture không chứa dữ liệu bí mật, nhất là test input worst-case trên backtracking engine.

| Ca kiểm thử | Input/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| ID ASCII hợp lệ | `ord_A123` | Whole-string match đúng |
| Thiếu prefix | `A123` | Từ chối |
| Có suffix | `ord_A123 extra` | Từ chối, không chấp nhận substring |
| Có tiền tố thừa | `prefix ord_A123` | Từ chối |
| Độ dài tối đa | 40 ký tự phần sau `ord_` | Chấp nhận theo contract |
| Vượt một byte | 41 ký tự sau `ord_` | Từ chối trước matcher |
| Chuỗi rỗng | `""` | Từ chối |
| Newline cuối | `ord_A123\n` | Từ chối |
| CR/LF/NUL | Giá trị chứa control characters | Từ chối nếu ngoài alphabet |
| Unicode confusable | Ký tự giống Latin nhưng không phải ASCII | Từ chối theo policy ASCII |
| Regex metachar literal | `ord_a|.*` | Dữ liệu không thể thành pattern source |
| Regex source từ request | Pattern do user gửi cho endpoint không hỗ trợ | Từ chối |
| Unsupported lookahead | `(?=a)a` | Safe engine từ chối nếu không hỗ trợ |
| Unsupported backreference | `(a)\1` | Safe engine từ chối nếu không hỗ trợ |
| Nested repetition | `^(a+)+$`, text nhỏ gần khớp | Không catastrophic backtracking trong safe engine |
| Overlapping alternation | `^(a|aa)+$`, text nhỏ gần khớp | Chi phí bounded theo thiết kế engine |
| Pattern quá dài | Source vượt limit | Từ chối trước/ở compiler |
| Large repetition count | Quantifier quá lớn | Compiler/policy giới hạn, không chiếm RAM vô hạn |
| Unicode class | `\w`, case folding khác engine | Kết quả đúng semantics đã ghi nhận |
| Multiline flag | Input có nhiều dòng | Không bypass full-string validation |
| Global JS regex | Matcher có state `lastIndex` | Không gây kết quả không ổn định |
| Nhiều pattern khác nhau | Tenant liên tục tạo nguồn mới | Compile/cache quotas hoạt động |
| Nhiều lần match | Cùng pattern chạy trên hàng triệu records | Có scan/work budget |
| Nhiều kết quả | Pattern khớp hầu hết dataset | Result/match bytes bị giới hạn |
| Matcher timeout | Workload vượt hạn mức | Fail closed, worker bị dừng phù hợp |
| Fail-open regression | Syntax error/timeout | Không trả toàn bộ records |
| Tenant B | Principal A tìm dataset B | Bị chặn trước scan |
| Field nhạy cảm | User chọn field ngoài allowlist | Không được đọc |
| Cache khác tenant | Cùng regex, hai datasets | Không lẫn result/ACL/matcher state |
| HTML output | Match text chứa ký tự markup | Output encoding đúng |
| SQL downstream | Match dùng làm search parameter | Parameterization thay nối query text |
| Log/CSV export | Match chứa control/formula-like text | Structured logging, spreadsheet-safe export |
| Engine upgrade | Thay version/flags | Functional + latency regression pass |

### 27.1. Kiểm thử worst-case đúng cách

Đối với pattern hằng có rủi ro backtracking, dùng một họ input nhỏ tăng dần:

```text
Pattern: ^(a+)+$

a...aX với số lượng a tăng dần trong test worker
```

Đặt giới hạn **time/CPU/RAM cứng**, bắt đầu với kích thước nhỏ và **dừng ngay khi xuất hiện dấu hiệu tăng phi tuyến**. Không dùng vòng lặp tăng vô hạn hoặc production endpoint để tìm điểm crash.

Đo độc lập:

- Compile latency và allocation.
- Match latency cho input khớp.
- Match latency cho input **gần khớp nhưng thất bại**.
- Max RSS/memory và automata/cache behavior.
- Throughput khi có nhiều request đồng thời.
- Tính đúng đắn của match và captures.

Một kết quả “chạy 1 ms trên máy tôi” không chứng minh worst-case guarantee. Cần xem tăng trưởng, engine version, flags, độ lớn pattern/input và behavior dưới load.

### 27.2. Kiểm thử sự khác biệt giữa engine cũ và mới

Với mỗi regex được migration, tạo fixture cho:

- Matching/không matching, prefix/suffix, empty string.
- Newline/multiline/anchors.
- Case insensitive, Unicode category, normalization.
- Capture groups và replace behavior.
- Lookarounds/backrefs không tương thích.
- Syntax error và fail-closed behavior.
- Input length limits và resource budgets.

So sánh kết quả có ý nghĩa nghiệp vụ, không chỉ so xem hai engine đều compile.

## 28. Unit test Go: kiểm tra whole-string validation

Ví dụ sử dụng `ValidateOrderID` ở mục 8:

```go
package validation

import "testing"

func TestValidateOrderID(t *testing.T) {
    valid := []string{
        "ord_A",
        "ord_ABC123",
        "ord_1-2_3",
    }
    invalid := []string{
        "",
        "ord_",
        "ord_A!",
        "ord_A\n",
        "ord_A/B",
        "prefix ord_A suffix",
        "ord_全角",
    }

    for _, v := range valid {
        if err := ValidateOrderID(v); err != nil {
            t.Errorf("valid %q rejected: %v", v, err)
        }
    }
    for _, v := range invalid {
        if err := ValidateOrderID(v); err == nil {
            t.Errorf("invalid %q accepted", v)
        }
    }
}
```

Test này xác minh **format contract** của một validator nhỏ; nó không chứng minh mọi regex đều chống ReDoS. Cần các test khác cho **engine selection, unsupported syntax, quotas, concurrency và authorized data access**.

Ví dụ giả định test service:

```text
Given:
  principal tenant=A
  dataset_B thuộc tenant=B

When:
  searchWithApprovedPattern(principal A, dataset_B, "error-or-warning")

Then:
  authorization denied
  regex worker not invoked
  zero snippets/data from B returned
  no background scan of B enqueued
```

Cần quan sát cả side effects. Một API trả 403 nhưng vẫn quét toàn bộ log hoặc enqueue job search là chưa đạt yêu cầu.

## 29. Thiết kế API search bằng pattern registry

Nhiều sản phẩm không cần user tự viết regex, chỉ cần lựa chọn các mẫu tìm kiếm được review.

Request:

```json
{
  "datasetId": "logs-a-01",
  "patternId": "error-or-warning",
  "limit": 50
}
```

Registry trên server:

```text
error-or-warning  → (?:error|warning)
http-5xx          → HTTP/[0-9.]+ 5[0-9]{2}
request-id        → req_[A-Za-z0-9_-]{1,40}
```

Luồng:

```mermaid
flowchart LR
    A["Request + principal"] --> B["Authenticate/authorize dataset"]
    B --> C["Pattern ID from registry"]
    C --> D["Safe regex compile/cache"]
    D --> E["Bounded tenant-scoped scan"]
    E --> F["Redact + limit matches"]
    F --> G["Response + audit"]
```

**Vì sao thiết kế này tốt?**

1. Client chỉ chọn một **pattern ID**, không tự chọn cú pháp regex.
2. Mỗi pattern được review/kiểm thử theo use case.
3. Engine safe và compiled cache có thể được cấu hình một lần.
4. Có thể quản lý version, ownership, deprecation và rollback pattern.
5. Data authorization xảy ra **trước** regex scan.
6. Input corpus và output có quota rõ.
7. Kết quả được redact và encode theo output sink.

Nếu yêu cầu thật sự là một trình xây rule chuyên nghiệp, có thể hỗ trợ **user-authored patterns qua API riêng**, với syntax restrictions, pattern limits, ownership, compile quotas và worker isolation. **Không** thêm một field `rawRegex` vào search API đơn giản rồi kỳ vọng safe engine xử lý mọi rủi ro.

## 30. Second-order regex injection: pattern được lưu từ trước

Dữ liệu có thể được lưu như text trong database:

```text
Lúc tạo rule:
  INSERT INTO regex_rules(pattern_text) VALUES (?)
  -> SQL dùng parameter binding, không có SQL injection.

Lúc chạy job:
  pattern_text = database.row.pattern_text
  new RegExp(pattern_text)
  -> nội dung đã lưu trở thành regex source.
```

Đây là đường **second-order**: một input từng là data, sau đó được diễn giải thành source của regex engine trong job có quyền lớn hơn.

Nguồn gián tiếp cần audit:

- Pattern trong database hoặc distributed cache.
- Rule import từ CSV/JSON/YAML.
- Cấu hình workflow do tenant admin sửa.
- Pattern từ plugin, dashboard hoặc API đối tác.
- Nội dung do LLM/automation sinh ra rồi được xem là “regex an toàn”.
- Queue/retry job được lưu trước khi policy thay đổi.
- Regex cũ vốn dựa trên PCRE nhưng về sau được chạy trong engine khác.

Cần lưu **owner, tenant, pattern version, policy/engine version**, trạng thái được duyệt và áp kiểm tra lại trước khi chạy. Không coi “đến từ database” là một bằng chứng tin cậy.

## 31. Kết quả regex đi sang HTML, SQL, log và CSV

Regex matcher chỉ xác định một vùng text phù hợp với pattern. Nó **không tự làm sạch** nội dung được chọn:

- Nếu kết quả đi vào **HTML**, dùng text/DOM API hoặc output encoding đúng HTML context.
- Nếu kết quả đi vào **SQL**, dùng parameter binding; không nối `WHERE` từ captured text.
- Nếu kết quả đi vào **CLI**, truyền argv có cấu trúc, option/path allowlist; không ghép vào shell.
- Nếu kết quả đi vào **log**, dùng structured logging và bảo vệ control characters.
- Nếu xuất ra **CSV/spreadsheet**, phải xử lý công thức theo spreadsheet context; CSV quoting không bảo đảm mọi cell là text.
- Nếu đưa vào **template engine**, truyền dữ liệu qua context, không dùng như template source.
- Nếu output tạo tên file, query URL hoặc email header, áp chính sách cho đúng ngôn ngữ đích.

Một regex **an toàn về thời gian chạy** vẫn có thể match được một string nguy hiểm với sink tiếp theo. Do đó phòng chống injection phải theo **toàn bộ đường dataflow**, không dừng ở nơi có hàm `regex.match`.

## 32. Tình huống thực hành: tenant tự cấu hình regex cảnh báo log

Một hệ thống SaaS cho khách hàng định nghĩa regex tìm sự kiện bất thường. API cũ:

```json
{
  "tenantId": "tenant-b",
  "pattern": "^(a+)+$",
  "field": "rawMessage",
  "maxMatches": 100000,
  "notifyEmail": "outside@example.test"
}
```

Backend Node.js:

```javascript
// KHÔNG AN TOÀN: cùng lúc có ReDoS, BOLA và data exfiltration.
async function runRule(request, allEvents) {
  const matcher = new RegExp(request.pattern);
  const matches = allEvents.filter(
    event => matcher.test(event.rawMessage)
  );

  await queueEmail(
    request.notifyEmail,
    JSON.stringify(matches)
  );
  return matches;
}
```

### 32.1. Các lỗi độc lập

1. **ReDoS:** JavaScript RegExp có thể backtracking bất lợi với pattern do client chọn.
2. **Pattern source thiếu giới hạn:** user được compile regex bất kỳ, không có syntax/size/compile quota.
3. **Scan quá rộng:** `allEvents` có thể chứa hàng triệu record và nhiều tenant.
4. **Thiếu authorization:** `tenantId` tự khai không chứng minh quyền trên dataset.
5. **Field access:** nếu `field` về sau được đưa vào query, có nguy cơ người dùng đọc field nhạy cảm.
6. **Output amplification:** `maxMatches` được client tự chọn, thiếu hard cap ở server.
7. **Exfiltration:** `notifyEmail` cho phép gửi log/PII sang đích ngoài quyền.
8. **Mail abuse:** thông báo không có sender/recipient policy và quotas.
9. **Concurrency:** nhiều tenants có thể đồng thời chiếm CPU/RAM.
10. **Second-order:** pattern lưu DB và chạy lại không tự trở thành trusted.
11. **Mutable matcher state:** nếu bổ sung flag global trong tương lai, `lastIndex` có thể tạo kết quả bất ổn.
12. **Fail-open:** lỗi pattern/timeout không được làm code bỏ qua filter hoặc trả toàn bộ log.

### 32.2. Hợp đồng API đã sửa

Với trường hợp chỉ cần mẫu cảnh báo định trước:

```json
{
  "datasetId": "logs-a-01",
  "patternId": "error-or-warning",
  "limit": 50,
  "notificationContactId": "contact-104"
}
```

Service phải:

1. Lấy principal/tenant từ authentication context đã xác minh.
2. Kiểm tra `logs.read` với dataset và `notifications.send` với contact.
3. Chọn pattern từ **server registry** đã review.
4. Dùng **safe regex engine**; không fallback sang JS RegExp.
5. Áp scan, compile, match count, output và concurrency limits.
6. Redact log/snippets theo quyền.
7. Gửi thông báo qua mail adapter chỉ tới verified contact.
8. Audit kết quả, xử lý idempotency và chống queue replay.
9. Không cho client tự điều khiển raw email recipient hoặc quyền của mail worker.

Nếu cho phép user-authored patterns, đó phải là **capability tách biệt** với đăng ký/validation/approval/versioning/quota riêng; không “nới” API này thành chạy regex tùy ý.

### 32.3. Những test bắt buộc

- Pattern `^(a+)+$` không gây catastrophic backtracking trong safe engine đã chọn, trên test fixture được giới hạn.
- Backreference/lookaround không hỗ trợ phải bị reject, không chạy bằng fallback.
- User A không đọc được dataset B.
- Contact B hoặc email bất kỳ ngoài quyền không nhận thông báo.
- Pattern quá dài, compile quá nhiều và result vượt limit đều bị chặn.
- Input thuộc text ngoài policy không trở thành regex source.
- Search chỉ chạy trên tenant-scoped records và bounded date range.
- Matcher error/timeout không trả toàn bộ dữ liệu.
- Cache không lẫn match results hoặc mutable state.
- Log output/CSV export được encode theo sink.
- Worker có thể hủy/giới hạn jobs quá tài nguyên mà không làm ảnh hưởng toàn bộ service.

## 33. Khi nào safe engine vẫn chưa đủ?

Safe engine **giảm mạnh** một nhóm lỗi ReDoS nhưng vẫn cần nhiều lớp phòng vệ:

| Bài toán | Safe engine có giải quyết hoàn toàn không? | Lớp cần bổ sung |
| --- | --- | --- |
| Catastrophic backtracking | Giảm theo thiết kế engine/cú pháp | Pin version, test worst-case |
| Pattern khổng lồ | Không | Compile/automaton memory limits |
| Dữ liệu quá dài | Không | Input bytes/scan quotas |
| Nhiều match/capture | Không | Output count/size budgets |
| Hàng nghìn jobs đồng thời | Không | Concurrency/rate/worker limits |
| Pattern từ user đổi logic | Không | Pattern policy/registry/permissions |
| Không tương thích backreference | Không tự chạy được | Rewrite code, reject, no fallback |
| Unicode/canonicalization mismatch | Không | Schema/normalization/compatibility tests |
| Regex match sai scope tài liệu | Không | Tenant/object authorization |
| Dữ liệu match chứa XSS | Không | HTML output encoding/DOM APIs |
| Kết quả sang SQL/CLI | Không | Parameterization/argv & allowlist |
| Log/CSV injection | Không | Structured logging/spreadsheet-aware export |
| Lỗi parser/regex khác trong pipeline | Không | Hardening từng sink |

**Một hệ thống an toàn phải giới hạn cả bề mặt tính toán và bề mặt dữ liệu.** Thay đổi regex engine là cải tiến kỹ thuật quan trọng, không phải giấy phép cho request tùy ý viết rule và đọc mọi dữ liệu.

## 34. Ghi nhớ

**Safe regex engine** là lựa chọn có giá trị khi cần tránh **catastrophic backtracking/ReDoS**: RE2-family, Go `regexp`, Rust `regex` và .NET `RegexOptions.NonBacktracking` là các ví dụ thực tế trong đúng phiên bản và tập cú pháp được hỗ trợ.

Nhưng **engine an toàn không đồng nghĩa pattern, input hay output đều an toàn**. Hãy ưu tiên **pattern hằng/registry**, giữ literal text khỏi regex source, dùng **whole-string validation** cho định danh, xác định Unicode semantics, giới hạn **pattern/input/compile/memory/match count/concurrency/output**, và **không fallback** sang backtracking engine khi regex không tương thích.

Nếu sản phẩm chỉ cần so sánh literal, enum hoặc phân tích dữ liệu có cấu trúc, hãy bỏ regex động. Nếu user thực sự được viết regex, đó là một capability riêng cần quyền, policy, versioning, quotas và test. Cuối cùng, vẫn phải kiểm tra **authorization trên dữ liệu được quét** và encode/bind đúng tại sink sau regex như HTML, SQL, log, CSV hoặc email.

Giữ bốn ranh giới rõ ràng: **pattern source — input data — execution budget — data authorization**. Đó là cách ngăn regex trở thành điểm khuếch đại CPU, đường đưa input thành cú pháp hoặc công cụ truy cập dữ liệu ngoài quyền.



