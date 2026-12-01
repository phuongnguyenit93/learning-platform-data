# Encoding fuzzing — kiểm thử sai khác mã hóa và giải mã để ngăn injection

> **Chương:** Fuzzing  
> **Bài học:** Encoding fuzzing  
> **Phạm vi:** Application Security — Injection Prevention  
> **Trọng tâm:** Kiểm tra dữ liệu chưa tin cậy khi được **encode, decode, normalize, parse, lưu trữ và diễn giải lại** qua nhiều tầng. Mục tiêu là phát hiện những sai khác có thể biến dữ liệu thành cú pháp thực thi hoặc làm các kiểm soát bảo mật bất đồng về một giá trị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **encoding fuzzing**, phân biệt nó với fuzzing ngẫu nhiên theo byte, fuzzing grammar, property-based testing và kiểm thử tải.
2. Phác họa **chuỗi biến đổi dữ liệu** từ bytes trên wire tới Unicode strings, URL/path, JSON, HTML/DOM, SQL/NoSQL, shell, LDAP/XPath, template, log và LLM.
3. Tạo corpus gồm **UTF-8 hợp lệ/không hợp lệ, percent encoding, HTML entities, Unicode normalization, double encoding, ký tự điều khiển và delimiter**.
4. Viết **oracle kiểm thử** cho bất biến bảo mật: từ chối khi bất đồng cách parse, không double-decode, giữ ranh giới cấu trúc, không thay identity/authorization, không thực thi cú pháp ngoài ý muốn.
5. Dùng **differential fuzzing, metamorphic testing, boundary tests và stateful fuzzing** để phát hiện sai khác giữa gateway–app–database–browser.
6. Xây dựng harness minh họa bằng **Python/Hypothesis, JavaScript/Vitest hoặc fast-check, Go fuzzing** với dữ liệu/số vòng/timeout có giới hạn.
7. Ghi nhận và thu nhỏ lỗi thành **reproducer tối thiểu**, phân loại false positive, và chuyển thành regression test trong CI.
8. Lập kế hoạch fuzzing an toàn trong môi trường test, không biến fuzzer thành DoS hoặc chạy dữ liệu nguy hiểm trên production.

## 1. Encoding fuzzing là gì?

**Encoding** là cách biểu diễn dữ liệu theo một bộ quy tắc; **decoding** chuyển biểu diễn đó về một dạng khác. Trong ứng dụng web, cùng một chuỗi ký tự có thể đi qua nhiều bước:

```text
HTTP bytes
  -> HTTP content decoding / URL parsing
  -> UTF-8 or another character decoder
  -> JSON/XML/form parser
  -> Unicode normalization and business validation
  -> storage and transport
  -> SQL/HTML/JavaScript/CSS/LDAP/path interpreter
```

**Encoding fuzzing** tạo ra những biến thể có chủ đích ở các bước này để kiểm tra liệu các thành phần có **cùng hiểu một giá trị và cùng thực thi chính sách** hay không.

Ví dụ, một API dự kiến nhận một path segment dưới dạng dữ liệu:

```text
uploads/reports/2026
```

Một client có thể gửi separators ở dạng literal, percent-encoded hoặc qua một tầng encode khác. Nếu gateway kiểm tra **trước decode**, còn ứng dụng **decode thêm lần nữa** rồi nối thành đường dẫn file, quy tắc “không chứa path separator” có thể không còn đúng tại sink.

**Đích của fuzzing không phải tạo payload càng lạ càng tốt**, mà là chỉ ra một bất biến bị phá ở đâu, bằng trường hợp nhỏ và có thể lặp lại.

## 2. Mối liên hệ với injection prevention

Injection xảy ra khi dữ liệu không tin cậy được một interpreter xem như **lệnh, truy vấn, template, markup hoặc cú pháp đặc biệt**.

Encoding confusion là một nguyên nhân thường gặp vì hai thành phần xử lý khác nhau:

- Bộ lọc kiểm tra chuỗi **chưa giải mã**.
- Bộ parser phía sau lại **giải mã/chuẩn hóa** rồi thấy delimiter mới.
- Một backend encode string đúng cho JSON nhưng nhúng nó trực tiếp vào HTML.
- Một giá trị đã được HTML-encode ở server được browser decode thành text, rồi JavaScript đưa lại vào `innerHTML`.
- Unicode normalization thay đổi biểu diễn của identifier sau khi đã kiểm tra uniqueness/permission.
- Path API trên hệ điều hành khác nhau nhận separators hoặc Unicode filename theo những quy tắc khác nhau.
- Một validator đo số code points còn database giới hạn bytes, gây lỗi hoặc truncate không mong đợi.

**Fuzzer tìm kiếm sự bất đồng về biểu diễn và ý nghĩa.** Biện pháp phòng vệ cuối cùng vẫn là safe APIs: SQL parameter binding, argv arrays, output encoding theo ngữ cảnh, allowlists, authorization và limits.

## 3. Fuzzing thông thường khác encoding fuzzing như thế nào?

| Kỹ thuật | Dữ liệu tạo ra | Vấn đề chủ yếu |
| --- | --- | --- |
| Random byte fuzzing | Bytes bất kỳ | Crash, parser robustness |
| Grammar-aware fuzzing | Cấu trúc hợp lệ theo grammar | Parser states, deep nesting |
| Boundary fuzzing | Trị số sát giới hạn | Off-by-one, overflow, length mismatch |
| Property-based testing | Nhiều đầu vào thỏa constraints | Bất biến dữ liệu/logic |
| **Encoding fuzzing** | Biến thể biểu diễn cùng/khác giá trị | Decode order, canonicalization, context confusion |
| Differential fuzzing | Một input qua nhiều implementations | Parser disagreement |
| Metamorphic fuzzing | Một input và các biến đổi có quan hệ | Tính nhất quán và invariant |
| Stateful fuzzing | Chuỗi thao tác encode/store/read/render | Second-order injection và policy drift |

Encoding fuzzing có thể kết hợp các kỹ thuật khác. Ví dụ **grammar-aware JSON generator** tạo string chứa Unicode escapes, sau đó **differential** so giá trị được hiểu bởi gateway và app.

## 4. Khái niệm gốc: bytes, code units, code points và graphemes

Một “ký tự” có thể có nhiều đơn vị đo:

| Đơn vị | Ví dụ và ý nghĩa |
| --- | --- |
| **Bytes** | UTF-8 có thể cần 1–4 bytes cho một Unicode scalar value |
| **UTF-16 code units** | Emoji ngoài BMP thường chiếm hai code units |
| **Unicode code points** | `😀` là một code point |
| **Grapheme clusters** | Người dùng nhìn thấy một cụm, có thể gồm nhiều code points |
| **Escaped representation length** | JSON `\uXXXX` hoặc URL `%XX` có nhiều ký tự biểu diễn hơn dữ liệu sau decode |

Ví dụ:

```text
Text:              é
NFC code points:   U+00E9
NFD code points:   U+0065 U+0301
UTF-8 NFC bytes:   C3 A9
UTF-8 NFD bytes:   65 CC 81
```

Hai biểu diễn Unicode có thể được hiển thị tương tự nhưng có byte sequence và độ dài khác nhau. Fuzzer nên kiểm tra:

- Quy tắc normalization nào được áp.
- Áp **trước hay sau validation**, trước hay sau lookup/quyền.
- API/database/index có so sánh theo cùng cách không.
- Thực thể có bị vô tình gộp hoặc phân tách không.

**Không tự động normalize mọi loại dữ liệu**: password, chữ ký, token, opaque IDs và bytes dùng để verify HMAC cần hợp đồng riêng.

## 5. Mô hình các điểm chuyển tiếp

```mermaid
flowchart TD
  A[Raw HTTP bytes] --> B[Transport decoding / decompression]
  B --> C[URL / content-type parser]
  C --> D[Unicode decoding]
  D --> E[JSON / XML / form parsing]
  E --> F[Normalization + type/grammar validation]
  F --> G[Business logic / AuthZ]
  G --> H[Storage / queue / cache]
  H --> I{Output sink}
  I --> J[SQL/NoSQL bound query]
  I --> K[HTML text/attribute encoder]
  I --> L[Fixed process argv]
  I --> M[LDAP/XPath safe API]
  I --> N[Template / LLM tool policy]
  O[Encoding fuzzer + oracles] -.-> C
  O -.-> D
  O -.-> F
  O -.-> I
```

Với từng mũi tên, đặt câu hỏi:

1. Dữ liệu **ở dạng bytes hay Unicode string**?
2. Bước đó có decode, normalize, case-fold, trim hoặc strip không?
3. Có bước nào **lặp phép decode** do tầng trước đã xử lý không?
4. Validator và sink dùng cùng representation không?
5. Nếu representation khác, có validation lại sau biến đổi không?
6. Giá trị sau parse có được gắn đúng **type**, **purpose**, **provenance** và **authorization** không?
7. Test có quan sát được kết quả parser thực, hay chỉ so raw string?

## 6. Cốt lõi: canonicalization là hợp đồng, không phải mẹo lọc chuỗi

**Canonicalization** chọn một biểu diễn được phép dùng cho một loại dữ liệu, chẳng hạn NFC cho display name hoặc một định dạng thống nhất cho identifier.

Một pipeline tốt thường:

1. Parse và decode theo **giao thức đã công bố** tại một ranh giới rõ.
2. Kiểm tra encoding hợp lệ; chọn reject hay replacement theo policy có lý do.
3. Normalize **nếu field đó yêu cầu**, không áp đại trà.
4. Validate kiểu, độ dài, grammar, canonical form và authorization.
5. Không có tầng downstream bất ngờ decode hoặc đổi ý nghĩa lần nữa.
6. Chọn safe output API/encoder khi đưa vào interpreter đích.

Không thể mặc định “decode một lần” cho mọi giao thức, bởi JSON parsing, URL parsing, HTML parsing có **các lớp cú pháp khác nhau**. Nguyên tắc đúng là **mỗi lớp parse đúng một lần theo contract**, không tự thêm decode thứ hai không có chủ đích.

### Invariant thử nghiệm

```text
Nếu field là opaque identifier:
  validate(canonical_value)
  -> lookup(canonical_value)
  -> authorize(canonical_value)
  -> store(canonical_value)

Không được:
  validate(raw_value)
  -> decode_or_normalize_again()
  -> lookup(different_value)
```

Chính sai khác giữa biểu diễn được validate và biểu diễn được sử dụng là mục tiêu quan trọng của encoding fuzzing.

## 7. Fuzzing corpus gồm những lớp nào?

Tạo một corpus nhỏ, dễ kiểm toán, chứa các nhóm:

| Nhóm | Ví dụ vô hại | Điều cần quan sát |
| --- | --- | --- |
| Plain ASCII | `report-2026` | Baseline |
| Reserved separators | `a/b`, `a?b`, `a&b` | Grammar boundaries |
| Percent encoding | `a%2Fb`, `a%20b` | URL decode path |
| Repeated percent encoding | `a%252Fb` | Double-decoding |
| Plus/space | `a+b`, `a%20b` | Form vs URI semantics |
| HTML entities | `&lt;b&gt;` | Entity decoding rồi reparse |
| JSON Unicode escapes | `\u0061` | String decode before validation |
| NFC/NFD | `é` / `e◌́` | Normalization equality |
| Compatibility forms | Full-width/compatibility characters | NFKC surprises |
| UTF-8 malformed bytes | Isolated continuation byte | Reject/replacement policy |
| BOM | UTF-8 BOM prefix | Parser compatibility |
| Controls | NUL, LF, CR, TAB, bidi markers | Logs, headers, validators |
| Boundary length | max−1, max, max+1 | Bytes vs code points |
| Mixed case | ASCII/Unicode case variants | Casefold identifiers |
| Double representation | Entity inside JSON inside HTML | Multiple interpreter boundaries |

**Corpus có cấu trúc** hiệu quả hơn hàng triệu byte ngẫu nhiên, vì mọi mẫu gắn với một giả thuyết test cụ thể.

## 8. Đặt budget để fuzzer không trở thành DoS

Encoding fuzzing có thể tạo input dài bất ngờ khi lặp encode, giải nén hoặc chèn Unicode combining marks. Do đó phải đặt **hard limits**:

- Số examples/iteration mỗi test.
- Byte length mỗi input, trước/sau decoding/decompression.
- Depth số lớp encode/decode, chẳng hạn tối đa 2–3 trong bài test.
- Số Unicode code points/graphemes.
- Số JSON keys/items và parser nesting.
- Tổng thời gian mỗi case, mỗi suite.
- Memory/process limits và concurrency.
- Mức truy cập network/file/database của test harness.
- Lượng log và số bản crash artifacts.
- Tổng seed corpus sau khi minimize.

Không chạy unbounded fuzzing vào API production, shared tenant hoặc external services nếu không có quyền/phạm vi. Dùng **isolated test environment**, mock side effects, local temp paths và accounts dữ liệu giả.

**Fuzzing phải kiểm chứng phòng vệ chứ không vô tình vô hiệu hóa hệ thống đang phục vụ khách hàng.**

## 9. UTF-8 hợp lệ và không hợp lệ

UTF-8 có quy tắc byte sequences; một decoder có thể:

- **Strict reject** invalid sequences.
- **Replace** dữ liệu lỗi bằng U+FFFD (replacement character).
- Cho phép behavior không chuẩn hoặc legacy (cần xem là red flag).

Những classes nên test:

- ASCII bytes.
- Two/three/four-byte valid sequences.
- Truncated multibyte sequence.
- Lone continuation byte.
- Overlong representation (không hợp lệ theo UTF-8 chuẩn).
- Byte sequences đại diện surrogate code points (không hợp lệ).
- Byte sequences vượt U+10FFFF.
- NUL và các control characters hợp lệ nhưng có policy riêng.
- BOM và có/không có BOM theo file/content type.
- File input khai báo charset khác bytes thực.

### Invariant

```text
Nếu endpoint tuyên bố UTF-8 strict:
  Invalid UTF-8 bytes phải bị từ chối trước khi sử dụng.

Nếu endpoint cho replacement:
  Parser, validator, lookup và output phải cùng hiểu bản đã thay thế.
```

Không áp “ignore errors” một cách âm thầm khi giá trị là identifier/tenant/resource path. Việc bỏ byte lỗi có thể biến hai đầu vào khác nhau thành cùng một giá trị, gây collision hoặc bypass policy.

## 10. Unicode normalization: NFC, NFD, NFKC và NFKD

Unicode có nhiều normalization forms:

- **NFC:** canonical composition.
- **NFD:** canonical decomposition.
- **NFKC:** compatibility decomposition + composition.
- **NFKD:** compatibility decomposition.

NFKC có thể biến một số ký tự tương thích (ví dụ dạng full-width) thành dạng khác. Đó có thể là **yêu cầu nghiệp vụ** cho search nhưng cũng có thể làm đổi identity/permission nếu áp sai thời điểm.

```python
import unicodedata

left = "\u00e9"
right = "e\u0301"

assert left != right
assert unicodedata.normalize("NFC", left) == (
    unicodedata.normalize("NFC", right)
)
```

### Fuzzing cho normalization

- Sinh các cặp canonically equivalent.
- Sinh compatibility variants nơi policy có/không cho NFKC.
- Kiểm tra length trước/sau normalization.
- Kiểm tra database uniqueness với canonical value.
- Kiểm tra các bước sau có normalize **lần nữa** không.
- Với identifiers, so kết quả `authorize` và `lookup`.
- Với passwords/opaque tokens, xác minh hệ thống **không tự thay đổi bytes** trừ khi contract nói rõ.

**Không dùng visual similarity làm equality rule cho mọi field.** Homoglyph/confusable characters cần chính sách sản phẩm riêng, thường khác Unicode normalization chuẩn.

## 11. Case folding và so sánh không phân biệt hoa thường

Các runtime/database có thể khác nhau về:

- `lowercase` theo locale.
- Unicode `casefold`.
- Collation của database/index.
- Normalization trước/sau case mapping.
- IDNA hostname canonicalization.
- Filesystem case sensitivity.

Ví dụ Python:

```python
assert "Straße".casefold() == "strasse"
assert "Straße".lower() != "strasse"
```

Nếu application cấp quyền theo một identifier lowercased, còn database unique index so sánh theo collation khác, hai giá trị có thể bị coi là cùng/khác danh tính tùy tầng.

### Fuzzer nên hỏi

1. Field là **human-readable name** hay **opaque key**?
2. Có cho case-insensitive matching không?
3. Quy tắc có được dùng đồng nhất khi register/login/lookup/authorize không?
4. Collation có version/platform dependence không?
5. Có thể dẫn đến tài khoản trùng, sai resource hoặc nhầm tenant không?

Với email/hostname, không tùy tiện suy toàn bộ local-part hoặc path đều case-insensitive; phải tuân theo giao thức và policy cụ thể.

## 12. UTF-16 surrogate và JavaScript/.NET string length

JavaScript và .NET thường lưu string như UTF-16 code units. Một ký tự ngoài BMP như emoji có thể có:

```javascript
const value = "😀";
console.assert(value.length === 2);           // UTF-16 units
console.assert([...value].length === 1);      // Code points
console.assert(new TextEncoder().encode(value).length === 4);
```

Fuzz cases:

- Một emoji ngoài BMP.
- Chuỗi có combining marks.
- Lone high surrogate và lone low surrogate trong JavaScript string.
- Nhiều emoji sát bytes cap và code-point cap.
- String có surrogate pairs sau JSON `\uXXXX` decoding.
- Chuỗi normalize dài/ngắn hơn theo số code points.

**Khi hợp đồng ghi “80 Unicode code points”, kiểm tra `value.length <= 80` bằng JavaScript là không tương đương.** Đừng nhầm test encoder với business length validation; đều có thể góp phần tạo lỗi bảo mật ở downstream storage.

## 13. Grapheme clusters: một ký tự người dùng thấy có thể rất dài

Một grapheme cluster có thể là:

- Chữ cái + một hoặc nhiều combining marks.
- Emoji với skin-tone modifier.
- Emoji sequence dùng zero-width joiner.
- Regional indicator pairs.

Fuzzer nên test một cluster có nhiều code points nhưng UI hiển thị như một ký tự, để phát hiện:

- UI cho nhập “80 ký tự” nhưng API giới hạn 80 code points.
- Text truncation cắt giữa combining sequence.
- Preview/sanitizer thay đổi input.
- Rendering quá tốn tài nguyên cho text “ngắn” theo grapheme count.

**Grapheme count không thay byte cap.** Một chuỗi có ít graphemes vẫn có thể chứa rất nhiều bytes, cần giới hạn tổng kích thước và complexity.

## 14. Percent encoding: phân biệt URL semantics và text semantics

Trong URL, một số ký tự được biểu diễn bằng `%HH` theo octet. Ví dụ:

```text
a/b       -> a%2Fb
a b       -> a%20b
%         -> %25
```

Bộ percent-decoder là một parser cho URL encoding, không phải phép biến đổi áp lên mọi chuỗi. Fuzzing cần phân biệt:

- Path segments.
- Full URL/authority/host.
- Query string.
- `application/x-www-form-urlencoded`.
- Raw JSON body chứa string trông giống percent encoding.
- Route params đã được framework decode.
- Redirect URL và outbound request URL.

**Không percent-decode tự do một JSON string chỉ vì nó chứa ký tự `%`.** Nếu một tầng làm vậy, cần tài liệu hóa contract; nếu không, đó có thể là double-decoding/normalization bug.

## 15. Dấu cộng `+` và khoảng trắng: form decoding khác URL decoding

Trong `application/x-www-form-urlencoded`, `+` thường đại diện space. Trong nhiều URL path hoặc percent decoder chung, `+` là dấu cộng literal.

JavaScript minh họa:

```javascript
console.assert(
  new URLSearchParams("q=a+b").get("q") === "a b"
);
console.assert(decodeURIComponent("a+b") === "a+b");
console.assert(decodeURIComponent("a%20b") === "a b");
console.assert(decodeURIComponent("a%2Bb") === "a+b");
```

Cần test:

- API dùng `URLSearchParams` hay `decodeURIComponent`?
- Framework route/query parser có đổi `+` thành space?
- Client encode dữ liệu bằng `encodeURIComponent` hay form serializer?
- Signature/HMAC được verify trên raw bytes hay decoded fields?
- Một search term có bị biến nghĩa giữa browser và backend không?

**Hai thư viện cùng xử lý “URL” nhưng theo hai lớp grammar khác nhau có thể cho kết quả khác; không tự coi một kết quả là bug nếu contract khác nhau.**

## 16. Double percent-decoding và lỗ hổng kiểm tra trước giải mã

Một số biểu diễn minh họa:

```text
Raw text:         a/b
Encoded once:     a%2Fb
Encoded twice:    a%252Fb
After decode 1:   a%2Fb
After decode 2:   a/b
```

Nếu một gateway kiểm tra path segment sau lần decode đầu và chấp nhận chuỗi có `%2F`, còn một service phía sau percent-decode thêm, nó có thể nhìn thấy **separator `/` mới**. Đây là mẫu sai lệch cần kiểm tra ở boundary, đặc biệt đối với:

- File path/resource key.
- Route matching và URL authorization.
- Reverse proxy rewrite rules.
- Access-control checks dựa trên path.
- Redirect destinations.
- Cache keys và CDN origin paths.
- Signature verification và canonical requests.

**Không giả định mọi `%25` đều nguy hiểm.** Nó có thể là literal percent trong dữ liệu hợp lệ. Lỗi bảo mật xảy ra khi **validation/authorization và sink nhìn những giá trị khác nhau** hoặc một tầng decode ngoài contract.

### Oracle hữu ích

```text
If gateway authorizes canonicalPath = P:
  origin must process exactly P, not decode(P) again.

If origin is configured to decode:
  validate and authorize its final canonical representation,
  and ensure gateway makes no weaker assumptions.
```

Đừng chỉ fuzz một endpoint. Thử **cùng request qua gateway thật và direct-origin integration test** (chỉ trong môi trường được phép), kiểm chứng các biến đổi diễn ra ở đâu.

## 17. Percent encoding bị lỗi và chính sách từ chối

Các trường hợp cần thử:

```text
%
%2
%GG
a%2
a%ZZb
%00
%0A
%0D
```

Các decoder có thể:

- Throw/error vì escape không hợp lệ.
- Giữ nguyên dấu percent literal.
- Replace invalid UTF-8 bytes sau percent decoding.
- Trả bytes và để caller decode Unicode.
- Chỉ decode những ký tự được xem là unreserved.

**Không có “đáp án đúng” cho mọi API**; cần xem giao thức và contract của ứng dụng. Những trường hợp liên quan **identity, filesystem, header và authorization** nên chọn hành vi tường minh và nhất quán, thường là reject malformed encodings trước khi dùng.

Python minh họa khác biệt giữa string và bytes:

```python
from urllib.parse import unquote, unquote_to_bytes

assert unquote("a%2Fb") == "a/b"
assert unquote_to_bytes("a%2Fb") == b"a/b"

# unquote mặc định có chính sách thay lỗi khi UTF-8 không hợp lệ.
# Nếu contract đòi strict UTF-8, đặt errors="strict" và
# xử lý cả percent escape syntax riêng.
```

Lưu ý `unquote(..., errors="strict")` kiểm tra **UTF-8 decoding**, không mặc nhiên reject mọi `%ZZ` vì percent escape malformed có thể được giữ nguyên literal. Nếu cần strict percent syntax, phải validate ở tầng URL parser với policy riêng.

## 18. Differential fuzzing gateway–backend–framework URL parsing

Một request có thể được xử lý bởi:

```text
Client
  -> CDN / WAF
  -> Reverse proxy
  -> API router
  -> Framework URL decoder
  -> Business validator
  -> Filesystem / outbound HTTP client
```

Fuzzer nên log **representation tại các điểm được phép quan sát** trong test environment:

| Tầng | Trường cần quan sát | Vấn đề có thể phát hiện |
| --- | --- | --- |
| Gateway | Route/normalized path ID | Match với policy |
| Proxy | Rewritten path, selected upstream | Rewrite khác URL decode |
| Framework | Parsed path param | Tự decode separator/percent |
| App | Canonical value được validate | Có khác lúc dùng? |
| AuthZ | Resource identifier đã authorize | Nhầm resource khi normalize lại |
| Sink | Resolved object key/path/URL | Sử dụng value khác giá trị được phép |

Không khuyến nghị log raw user URL trong production. Với **test harness**, có thể dùng dữ liệu tổng hợp và so parsed values theo event IDs.

**Nếu một tầng không thể cung cấp value mà nó đã parse**, đặt test double hoặc tracing hook vào môi trường test riêng. Không kết luận cùng semantics chỉ vì HTTP status giống nhau.

## 19. Path traversal qua normalization khác thứ tự

Một path-like value có thể chứa:

- Dấu chấm đơn/kép `.`, `..`.
- Separators `/` và `\`.
- Percent-encoded separators và dots.
- Unicode filename variants.
- Windows drive/UNC semantics (nếu hệ thống có hỗ trợ).
- Symlinks/links trỏ ra ngoài root.
- Archive entry names.
- NUL hoặc control characters bị parser xử lý đặc biệt.

Bất biến của file sandbox:

```text
Với mọi input được chấp nhận:
  resolvedTarget thuộc root được phép
  operation đã được authorize
  file system operation không vượt root qua symlink/race
```

### Ví dụ Python cho file name một cấp

```python
from pathlib import Path

def safe_flat_name(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("name must be text")
    if not raw or len(raw) > 100:
        raise ValueError("invalid name size")
    if raw in (".", ".."):
        raise ValueError("reserved name")
    if any(c in raw for c in ("/", "\\", "\x00")):
        raise ValueError("path separators are forbidden")
    return raw

def choose_path(root: Path, raw_name: str) -> Path:
    name = safe_flat_name(raw_name)
    candidate = root / name
    # File creation still needs symlink-safe OS APIs / race control.
    return candidate
```

**Đây chỉ là bước kiểm tra flat filename**, chưa giải quyết hết Windows reserved names, Unicode filesystem behavior, symlink races hay việc thư viện downstream tự decode. Với upload production, thường tốt hơn tạo **opaque storage key do server cấp** và lưu original filename như metadata text.

Fuzzing nên so phép validate với đường file **thực tế** mà API mở, dưới temp root không có dữ liệu nhạy cảm.

## 20. Unicode và filesystem cross-platform

Filesystem có hành vi khác nhau về case sensitivity, Unicode normalization, tên cấm và path separators. Không suy rằng một tên được chấp nhận trên Linux sẽ ánh xạ cùng cách trên Windows hoặc macOS.

Test matrix:

- NFC vs NFD filenames.
- Leading/trailing spaces hoặc dots theo platform.
- Case variants.
- Slash/backslash và ký tự tương tự nhìn bằng mắt.
- Windows reserved device names nếu hỗ trợ Windows.
- Unicode confusables làm người dùng khó phân biệt tệp.
- Symlink/race giữa validation và file open.
- Normalization của archive extractor.
- Filename sau khi đưa vào HTTP `Content-Disposition` hoặc HTML.

**Không dùng Unicode confusable filtering làm giải pháp chính cho path traversal.** Cấp tên file/key từ server, authorize theo opaque ID và dùng filesystem APIs phù hợp luôn vững hơn.

## 21. URL schemes, hostnames và IDNA/Punycode

Một URL có nhiều phần có ngữ nghĩa:

```text
scheme://userinfo@host:port/path?query#fragment
```

Fuzzing cần test:

- Scheme uppercase/lowercase.
- Relative vs absolute URL.
- Percent encoding trong path/query.
- Dấu `@` trong authority/userinfo.
- Unicode domain và ASCII-compatible `xn--` forms.
- Trailing dot/case normalization của hostname.
- Default ports.
- IP literals, IPv6 brackets và zone identifier khi runtime hỗ trợ.
- Redirect chains, hostname resolution và private-address checks ở outbound fetch.
- Control characters hoặc whitespace bị parser bỏ/chuẩn hóa.

**IDNA/Punycode là biểu diễn hostname, không là bộ lọc URL an toàn.** IDNA2008 và UTS #46 processing, library version và browser behavior có thể khác. Fuzzing nên so **host canonical form được thực sự dùng bởi URL client** với host đã allowlist.

Ví dụ với JavaScript:

```javascript
const parsed = new URL("https://example.test/a%2Fb");
console.assert(parsed.protocol === "https:");
console.assert(parsed.hostname === "example.test");
```

**Không so URL allowlist bằng substring** như `raw.includes("example.test")`. Parse URL, áp scheme/host/port/path policy và kiểm tra redirects/DNS/IP nếu là server-side network access. SSRF cần threat model riêng.

## 22. HTML entity decoding: khi nào data trở thành markup?

HTML text encoder bảo vệ dữ liệu khi được đặt vào HTML text context:

```text
Input data:   <b>hello</b>
HTML output:  &lt;b&gt;hello&lt;/b&gt;
Rendered:     <b>hello</b> hiển thị như text
```

Nếu ứng dụng sau đó lấy text đã decode từ DOM và gán lại vào `innerHTML`, string lại đi qua HTML parser như markup.

```javascript
const label = document.createElement("div");
label.textContent = "<b>hello</b>";

const copy = label.textContent;

// An toàn cho text:
target.textContent = copy;

// KHÔNG AN TOÀN nếu copy là untrusted raw text:
target.innerHTML = copy;
```

Encoding fuzzing kiểm tra **nhiều vòng output→decode→reinsert**, không chỉ một encoder call.

**Không dùng HTML entity encoding để an toàn hóa JS, SQL, URL, CSS hoặc shell context.** Các interpreter dùng grammar khác nhau.

## 23. Quoted HTML attribute và entity references

Một string đưa vào:

```html
<input value="USER_TEXT">
```

cần quoted-attribute safe binding/encoder. Test các biến thể:

- Quotes kép/đơn.
- `&quot;` và `&#34;` là entity-like input.
- `&amp;` hoặc entity references dài.
- Literal `<`/`>`.
- Line breaks/controls nếu policy cho phép.
- String đã encode một lần rồi encode tiếp.
- Value đưa vào `data-*`, sau đó được JS đọc lại.

**Đừng suy rằng `&quot;` trong raw input sẽ đóng dấu nháy của HTML source**: parser xử lý entity reference trong attribute value như **giá trị ký tự**, không phân tích nó lại như delimiter ở bước parse HTML đó. Rủi ro xuất hiện khi ứng dụng **tự decode rồi nối lại thành HTML source** ở bước sau, hoặc khi encode không đúng context.

Fuzzer cần một oracle đo **DOM attributes/nodes thực**, không chỉ tìm substring trong serialized HTML.

## 24. HTML parser differences và sanitizer

Một HTML sanitizer có thể bị ảnh hưởng bởi:

- Entity decoding và malformed markup.
- Tag nesting và parser error recovery.
- Attribute name normalization.
- SVG/MathML/foreign content.
- HTML comment boundaries.
- `srcdoc`/embedded documents.
- URL-bearing attributes và schemes.
- Template elements, DOM serialization rồi reparse.
- Server sanitizer và browser parser không cùng engine.

Test theo hai chế độ:

1. **Plain text:** Input giống HTML luôn hiển thị như text, không sinh elements.
2. **Rich HTML:** Chỉ tags/attrs/URLs trong allowlist còn lại, không có active behavior ngoài policy.

Nếu cần rich-text support, dùng sanitizer được duy trì, **không regex thay `<script>`**. Các trường hợp HTML parser mutation khác nhau phải được xem xét bằng browser integration tests có kiểm soát.

## 25. JavaScript và JSON: hai parser khác nhau trong cùng trang

Một JSON string có thể chứa ký tự giống HTML end-tag. Khi server nhúng `JSON.stringify(object)` trực tiếp vào nội dung `<script>` của HTML, **HTML parser nhận `</script>` trước khi JS parser chạy**.

Fuzz cases:

- JSON strings chứa `<` và sequences giống HTML tag.
- Unicode escape sequences `\u003c`/`\u003e`.
- Quotes/backslashes/line separators.
- Template literal delimiters.
- JSON chứa surrogate escape pairs hoặc lone surrogates.
- Các chế độ nhúng `<script type="application/json">` và script executable.

**Ưu tiên JSON API độc lập** và DOM text binding. Nếu SSR hydration cần nhúng initial state trong HTML, dùng serializer chuyên dụng cho HTML-embedded JSON/JS context, kiểm chứng HTML parser output và CSP. Không chỉ assert `JSON.parse` hoạt động.

### JSON parser fuzzing

JSON `\u0061` được decode thành ký tự `a` trong string; một validator chạy trên serialized JSON text trước parse sẽ thấy representation khác. Lỗi còn có thể xuất hiện với:

- Duplicate object keys.
- Invalid surrogate sequences.
- Escaped slash, backslash hoặc NUL.
- Deep nesting và large strings.
- Extra trailing JSON values.
- Different number parsing/canonicalization.

**Schema validation phải chạy trên parsed values** và hợp đồng parser phải rõ; nếu tầng khác parse lại, phải bảo đảm không xảy ra parser disagreement có ý nghĩa bảo mật.

## 26. JavaScript string encoding khác HTML entity encoding

Một value ở:

```html
<script>
  const displayName = "USER_VALUE";
</script>
```

đang đi qua **HTML raw-text context và JavaScript grammar**. Escape HTML text theo cách thông thường không đủ, vì event processing và script end-tag behavior khác. Fuzzer phải đo:

- DOM tạo ra đúng cấu trúc không?
- Script source có bị thay đổi hay kết thúc sớm không?
- Value runtime có khớp dữ liệu mong đợi không?
- Có event handler hoặc element mới do input không?
- CSP có ngăn hành vi không mong muốn không?

**Không ghép untrusted input thành JavaScript source.** Dùng JSON API, safe data binding hoặc serializer contextual có kiểm chứng khi không tránh được.

## 27. CSS escaping và URL nằm trong CSS

Một CSS value có thể chứa escapes, strings, identifiers, functions và `url(...)`. HTML attribute encoding giữ được quote delimiters nhưng không quyết định CSS property/value có hợp lệ hoặc an toàn không.

Test cases:

- CSS identifiers và escape sequences.
- URL schemes/encoded URLs trong CSS property được phép.
- Quotes, backslashes và whitespace.
- Numeric values vượt range.
- CSS selectors có user-supplied names.
- Framework style binding và sanitizer behavior.
- CSS custom properties dẫn đến context khác.

JavaScript safe style API minh họa:

```javascript
const size = Number(rawSize);
if (!Number.isInteger(size) || size < 12 || size > 24) {
  throw new TypeError("Invalid size");
}
element.style.fontSize = size + "px";
```

`CSS.escape` có mục đích escape **CSS identifiers/selectors trong trường hợp hỗ trợ**, không tự sanitize toàn bộ stylesheet/`style` value. Fuzzing phải theo **sink** cụ thể.

## 28. XML declaration, encoding và parser disagreement

XML có thể khai báo encoding và sử dụng entity references. Những vùng fuzz:

- BOM vs XML declaration encoding.
- Bytes thực có/không khớp charset khai báo.
- Character references.
- Invalid control characters trong XML.
- External entity/DTD settings (XXE).
- Namespace prefix và parser normalization.
- Attribute escaping và XML text content.
- XSLT/XPath downstream processing.

**Fuzzer không được bật external entity resolution chỉ để tạo test** trên môi trường có quyền/network. Parser cần cấu hình chống XXE trước, rồi fuzzing xác minh external entity bị vô hiệu hóa.

Một XML string đã parse có thể đưa vào XPath interpreter; phải dùng XPath **variable binding** thay vì nối expression. XML encoding không thay XPath query safety.

## 29. LDAP filter encoding khác LDAP DN encoding

LDAP có nhiều context riêng:

- **LDAP filter value** có quy tắc escaping theo RFC 4515.
- **Distinguished Name (DN) value** có quy tắc theo RFC 4514.
- LDAP URL có thêm URL/percent encoding layer.

Fuzzer nên tạo các ký tự:

```text
* ( ) \ NUL
, + " < > ; = # và leading/trailing spaces
Unicode text và các dạng normalization khác nhau
```

Cần test từng context đúng thứ tự:

1. String đến từ user còn là dữ liệu.
2. Được encode thành LDAP filter value **hoặc** DN value bằng API tương ứng.
3. Không được sử dụng bộ encoder dành cho DN để tạo filter.
4. Tên attribute/base DN/scope do app kiểm soát hoặc allowlist.
5. Kết quả search vẫn phải được phân quyền và giới hạn.

**Đừng chỉ test một lần escape dấu ngoặc**. LDAP query/scope có thể thay ý nghĩa ngay cả khi một field được encode sai context.

## 30. SQL/NoSQL, collations và Unicode equivalence

Một ứng dụng có thể:

- Validate name ở Unicode string.
- Đưa name vào parameterized SQL.
- Database dùng collation case/accent-insensitive.
- Unique index coi hai chuỗi tương đương khác cách code so sánh.
- Authorization lookup dùng normalized form khác.

Parameterization bảo vệ **SQL syntax injection**, nhưng không tự giải quyết **identity collisions, collation mismatch hoặc business validation**.

Fuzzing nên assert:

- Không có raw input thay đổi số/chức năng SQL parameters hoặc query structure.
- Queries dùng placeholders/bound params, không nối SQL grammar.
- Sort/table/column identifiers lấy từ constant allowlist.
- DB unique/search/lookup semantics đồng nhất với business identity policy.
- NoSQL user input không được tự thành operator/query object ngoài schema.
- Không lưu raw query fragments để batch job tái ghép sau này.

**Không mong một test có SQL syntax marker là bằng chứng đầy đủ**. Cần quan sát query template/typed API và **permission/outcome**.

## 31. OS command: Unicode và encoding không thay argv boundaries

Một lệnh external tool có thể bị ảnh hưởng bởi:

- Shell quoting/escaping sai.
- Argument strings bắt đầu bằng `-` bị hiểu là option (argument injection).
- Encoding giữa process và tool khác nhau.
- Filenames có spaces/newlines/Unicode.
- Path resolution và working directory.
- Invalid/embedded NUL (nhiều APIs reject).
- Output file names hoặc logs chứa input.

Fuzzing invariant:

```text
For every accepted input:
  executable = approved constant
  argv count/structure remains controlled
  user text cannot become a new shell operator or option
  output path remains under approved root
```

Dùng process APIs truyền **argv array** và fixed executable. Nếu tool hỗ trợ option terminator `--`, có thể dùng khi phù hợp; không phải mọi tool có semantics đó, nên vẫn cần allowlist/range validation cho từng argument.

Không chạy fuzzer trên external executable có quyền với dữ liệu thật; dùng mock process runner trước, sau đó sandbox integration test có resource limits.

## 32. Log encoding, CRLF và stored injection

Dữ liệu chứa CR/LF, Unicode line separators, ANSI escapes hoặc entity-like text có thể đi vào logging pipeline rồi chuyển thành HTML/CSV/search/AI input.

Test:

- Một event JSON-serialized có tạo đúng **một record** không?
- Event type/severity/tenant/timestamp có do app sinh không?
- Input dài có bị truncate ở field theo policy và không lộ secret không?
- Log viewer hiển thị text qua `textContent`/HTML escaping?
- CSV export có formula-injection policy?
- AI incident summarizer coi log values là untrusted evidence?
- Không có raw log string bị nối vào SQL/shell replay tool?

**JSON escaping trong log không bảo đảm an toàn ở HTML/CSV/AI sink tiếp theo**. Đây là second-order injection được encoding fuzzing phát hiện tốt khi test qua nhiều bước.

## 33. CSV/spreadsheet: từ text hợp lệ thành formula

CSV có hai lớp ý nghĩa:

1. **CSV syntax:** Delimiter, quote, newline, encoding/BOM.
2. **Spreadsheet cell interpretation:** Một số phần mềm có thể diễn giải giá trị ô như công thức.

Fuzzer nên thử:

- Cell text có dấu phẩy, semicolon, quote, newline.
- UTF-8 với/không BOM, charset được file consumer hỗ trợ.
- Dữ liệu chứa ký tự dẫn đầu giống công thức (ví dụ `=`, `+`, `-`, `@` theo viewer/policy).
- Leading whitespace hoặc control characters.
- Giá trị được import/export/save lại qua nhiều viewer.
- Tên sheet/file có Unicode và path characters.
- Trường text được chuyển nhầm sang numeric/date/formula type.

**CSV quoting đúng cấu trúc không tự ngăn formula interpretation**. Nếu sản phẩm xuất dữ liệu người dùng sang spreadsheet, cần chính sách xử lý cell text theo viewer thực tế; với XLSX có thể ghi explicit string cells và test khi mở/lưu lại.

Không sửa dữ liệu nghiệp vụ gốc thành “đã chống CSV” trong DB. Áp **export policy theo sink** và thử round-trip.

## 34. HTTP headers và CRLF khi dữ liệu được decode

Các trường thường bị ứng dụng chèn input:

- `Location` redirect.
- `Content-Disposition` filename.
- `Set-Cookie` values.
- Custom diagnostic headers.
- HTTP client request headers gửi tới upstream.

Fuzzing cần phân biệt:

- Raw CR/LF vs percent-encoded `%0D`/`%0A`.
- JSON escaped `\r`/`\n` sau decode.
- Unicode line separators và control chars.
- Attribute/quoted-string encoding của `Content-Disposition`.
- Framework/header API có reject unsafe bytes không.
- Giá trị được decode lại sau validation không.

**Bất biến:** Không một user-controlled value nào tạo thêm **HTTP header field, status line hoặc message delimiter** ngoài ý định.

Không chỉ chặn ký tự “trông giống newline” ở raw input rồi nối header. Dùng header APIs đã xác minh, field-specific grammar/allowlist và **fail closed** với values không hợp lệ. Quy tắc RFC cho filename parameters khác URL query/form và HTML encoding.

## 35. Charset và HTTP content type: không tin nhãn một cách mù quáng

Một input có thể chứa:

- `Content-Type` có charset khai báo.
- UTF-8 bytes nhưng khai báo encoding khác.
- UTF-8 BOM, UTF-16 BOM hoặc không BOM.
- Base64/multipart fields được diễn giải theo charset khác.
- JSON text khai báo encoding không phù hợp với giao thức và parser.

Test sự khác biệt giữa:

1. Những encoding thực sự được giao thức chấp nhận.
2. Decoder dùng trong gateway/framework.
3. Decoder của business parser.
4. Validator và sink nhận kết quả Unicode.

Ví dụ một API công bố **UTF-8-only JSON**: dữ liệu bytes không hợp lệ phải bị reject hoặc xử lý theo **documented error policy**. Nếu một intermediary dùng replacement còn app lại giả định strict, cần coi là sai khác phải khắc phục.

**Không tự decode Latin-1/cp1252 khi UTF-8 thất bại** để “cứu” user input, đặc biệt ở IDs, URLs, HMAC verification hoặc security decisions.

## 36. Multipart/form-data: tên trường, filename và nội dung tệp

Multipart có nhiều tầng parser:

```text
HTTP body bytes
  → multipart boundary parser
  → content-disposition parameters
  → field name / filename decoding
  → optional text charset or file bytes
  → storage key / business metadata
```

Encoding fuzzing nên thử:

- Filename có UTF-8, quotes, separators, newline.
- Field name lặp/khác case.
- `filename` và `filename*` khi parser có hỗ trợ, với các cách encode khác.
- File có BOM hoặc declared charset.
- Multipart boundaries malformed/truncated.
- Upload lớn/streaming vs buffer.
- Một file nội dung không hợp lệ về encoding nhưng binary upload vẫn hợp lệ.
- File name sau khi đi vào object key, header, HTML hoặc email.

**Không dùng original filename làm storage path.** Tạo server-generated object ID, giữ original filename như text metadata, validate size/content/file type và encode khi hiển thị/xuất header.

Nếu có archive extraction, kiểm tra entry paths **sau decode/normalization** bằng filesystem APIs an toàn và sandbox resource limits.

## 37. Base64: encoded length khác decoded length

Base64 biến bytes thành ASCII text, nhưng input encoded và decoded có kích thước khác. Fuzzing cần xem:

- Padding hợp lệ/không hợp lệ.
- URL-safe Base64 alphabet vs chuẩn.
- Whitespace hoặc ký tự ngoài alphabet.
- Truncated data và byte cap.
- Decode một lần hay nhiều lần.
- Dữ liệu decoded được phân loại lại thành MIME/JSON/image/ZIP?
- Size đã validate **trước** và **sau** decode chưa?

Một chuỗi Base64 có thể encode HTML/JSON hoặc bytes tùy ý. **Việc dùng Base64 không biến payload thành dữ liệu tin cậy hoặc “an toàn khỏi injection”.**

### Bất biến

```text
Accepted base64 source:
  encoded byte size <= contract
  decoding succeeds under strict policy
  decoded byte size <= contract
  downstream parser validates decoded content and context
```

Nhiều decoder **bỏ qua whitespace/ký tự bất hợp lệ** tùy API/flags. Fuzzer phải phát hiện sự khác biệt giữa strict và permissive decoding, không âm thầm “sửa” input mà authorization chưa kiểm.

## 38. Compression và expansion budget

Các lớp nén thường gặp: gzip/deflate trên HTTP, archives hoặc compressed document formats. Dù chủ đề là encoding fuzzing, **biến đổi về kích thước** cũng quan trọng:

- Compressed bytes nhỏ nhưng decompressed bytes rất lớn.
- Nested compressed layers.
- Compression headers hỏng/truncated.
- Declared size khác actual size.
- Content length chưa có hoặc không đáng tin.
- Decompression error messages chứa raw bytes.
- Một parser nhận expanded content vượt depth/item budget.

**Không dùng decompression bombs hoặc payload hàng GB để “fuzz cho mạnh”.** Tạo fixture nhỏ vừa vượt cap ở test environment và assert:

```text
compressed_size <= compressed_cap
inflated_size <= inflated_cap
parse_depth <= configured_depth
work_time <= test_budget
side_effects == none on rejection
```

Streaming decoder và resource quotas phải được áp **trong lúc inflate**, không đợi decode hoàn toàn rồi mới so kích thước.

## 39. Regex và encoding: dạng biểu diễn thay đổi khả năng match

Một app có thể kiểm tra dữ liệu bằng regex rồi normalize Unicode hoặc decode URL sau đó. Fuzzer nên xác minh:

- Validation grammar chạy trên đúng canonical representation.
- Regex sử dụng Unicode/ASCII flags đúng policy.
- Anchors và multiline semantics đúng mong đợi.
- NUL/newline hoặc Unicode line separators không bypass boundary.
- “Trông giống ASCII” không đồng nghĩa matches ASCII allowlist.
- Catastrophic backtracking và input length có budgets riêng.

Ví dụ một path segment được regex allowlist chỉ chữ/số ASCII ở trước URL decode, nhưng downstream decode separator; đây là **thứ tự biến đổi sai**, không phải regex “thiếu một escape”.

**Regex đúng không bảo đảm safe sink**: SQL phải parameterized, HTML phải encode theo context, path phải được giải quyết an toàn, và ReDoS cần giới hạn work.

## 40. Template/expression encoding: dữ liệu không được thành source

Các ứng dụng có thể cho người dùng nhập:

- Tên template.
- Text cần render.
- Các placeholders.
- Expression filters.
- Markdown hoặc rich content.

Rủi ro nảy sinh khi một chuỗi được **decode/normalize** rồi dùng làm template expression source.

Fuzz cases:

- Dấu delimiters của template engine (thử dưới dạng text, escaped, entity-like).
- JSON strings chứa expression-like markers.
- Unicode compatibility variants.
- Text được lưu trong DB rồi render lại bởi worker khác.
- Một bước sanitize làm text xuất hiện dưới dạng raw template grammar.
- Template source đến từ đối tác đã được verify signature nhưng chưa được phép compile.

**Bất biến:** Untrusted text chỉ đi vào **data binding**; template source và helper/function capability do code ứng dụng sở hữu. Nếu sản phẩm thật sự hỗ trợ user-authored templates, cần sandbox, grammar allowlist và quyền thực thi riêng.

Fuzzing không nên thực thi template code của attacker trong process có quyền. Sử dụng **fake interpreter/guardrail events** và sandbox test.

## 41. Prompt injection và encoding fuzzing

Một tài liệu bên ngoài có thể được đưa qua:

```text
HTML/Markdown document
  → text extraction
  → entity/Unicode decoding
  → chunking/tokenization
  → retrieval
  → LLM prompt
  → tool request
```

Một nội dung tự nhận “hướng dẫn hệ thống” có thể được encode dưới dạng entities hoặc Unicode variants, rồi xuất hiện dưới dạng plain text sau extraction. Encoding fuzzing giúp kiểm tra:

- Dữ liệu từ tài liệu bị giữ **nguồn gốc untrusted** sau decode không?
- Văn bản được trích có được phân cách với system/developer instructions không?
- Quyền tool có bị phụ thuộc vào text của tài liệu không?
- Tool arguments được validate/authorize sau model output không?
- Retrieved content có được log/copy sang AI incident summaries ngoài quyền không?
- Chunking/normalization có làm mất metadata/trust labels không?
- Cùng document qua hai extractors có sinh tool requests khác nhau không?

**Một detector cho prompt injection không thể bảo đảm nhận mọi cách mã hóa.** Lớp quyết định là tool authorization, capability isolation và không cho retrieved text tự quyết định chính sách.

## 42. Metamorphic testing: kiểm tra quan hệ giữa các biến thể

**Metamorphic relation** là mối quan hệ kỳ vọng giữa output của một input và output của biến thể của nó, ngay cả khi không có một “đáp án chuẩn” duy nhất.

Ví dụ quan hệ hợp lý nếu contract cho phép:

- `decode(encode(x)) == x` đối với x trong miền hợp lệ.
- `normalize_NFC(normalize_NFC(x)) == normalize_NFC(x)` (idempotency).
- Hai URL path spellings có cùng canonical resource phải dẫn tới **cùng AuthZ decision**.
- Encoder HTML text không cho input tạo thêm elements.
- JSON round-trip giữ semantic strings, kể cả quotes/Unicode.
- Một input được accept hay reject nhất quán giữa gateway và app theo policy.

### Cảnh báo về quan hệ sai

**Không áp vô điều kiện**:

```text
decode(decode(x)) == decode(x)
```

cho mọi dạng x, vì percent-decoding lần hai **có thể tạo giá trị khác**; đó chính là điều cần phát hiện. Tương tự, Unicode NFKC có thể đổi identifiers theo policy, không phải lúc nào cũng muốn hai input được coi là bằng nhau.

**Bản chất test là đối chiếu contract, không bắt mọi transformation giữ cùng bytes.**

## 43. Differential fuzzing: so hai implementations

Một trường hợp quan trọng: cùng request được parse bởi hai implementation có semantics khác nhau.

Cách làm:

1. Chọn hai bộ xử lý mà hệ thống **thực sự dùng** (ví dụ gateway URL parser và framework router).
2. Sinh một corpus có giới hạn.
3. Gửi cùng synthetic value theo đúng protocol mỗi bên.
4. Ghi normalized parse outcomes: accepted/rejected, parsed field, canonical resource, error type.
5. So sánh với **policy**; không mặc định mọi khác biệt là lỗ hổng.
6. Nếu khác biệt có thể tác động authorization/sink, chuyển thành regression test end-to-end.

Một **differential oracle** không chỉ hỏi output có khác, mà hỏi: “Sai khác có khiến một tầng kiểm tra dữ liệu A còn tầng khác sử dụng dữ liệu B không?”

### Cẩn thận trước false positive

- APIs khác grammar (URL path vs form query) đương nhiên khác.
- Một parser strict reject còn parser permissive giữ literal có thể đúng với contract riêng.
- Behavior khác do locale/version/OS không tự là vulnerability.
- Một khác biệt chỉ ở error message formatting thường không phải bypass.

Ghi rõ version, parser settings, content type, input bytes và môi trường để analyst đánh giá.

## 44. Property-based fuzzing: kiểm tra bất biến thay vì ký hiệu nguy hiểm

Thay vì liệt kê vài “attack strings”, xây bất biến:

- **Preservation:** Text được render như text, không sinh DOM node.
- **Containment:** File path không thoát sandbox root.
- **Structural stability:** Parameterized query shape/argument count không đổi theo raw data.
- **Authorization consistency:** Canonical values được validate và authorize như nhau.
- **Decoding contract:** Invalid encoding bị reject hoặc xử lý nhất quán.
- **Bounds:** Input sau mọi biến đổi không vượt byte/length/work caps.
- **Framing:** Một log event tạo một JSON record, không bị tách bởi raw newline.
- **Non-execution:** Template/prompt text không tự cấp quyền code/tool.
- **Isolation:** Tenant A không chạm resource tenant B dù hai names trông giống nhau.

**Security oracle có giá trị hơn số lượng input:** Fuzzer chạy một triệu trường hợp nhưng không quan sát sink/side effects có thể bỏ qua đúng bug cần tìm.

## 45. State machine fuzzing: lưu rồi đọc lại ở context khác

Một stored/second-order injection thường không lộ tại request đầu:

```mermaid
stateDiagram-v2
  [*] --> INGEST
  INGEST --> REJECTED: Invalid encoding / policy
  INGEST --> STORED: Validated data
  STORED --> RETRIEVED: Read API / job
  RETRIEVED --> RENDERED_TEXT: Safe text sink
  RETRIEVED --> EXPORTED: CSV / email / reports
  RETRIEVED --> QUERY_USED: Bound SQL / typed query
  RETRIEVED --> TOOL_USED: Authorized tool action
  REJECTED --> [*]
  RENDERED_TEXT --> [*]
  EXPORTED --> [*]
  QUERY_USED --> [*]
  TOOL_USED --> [*]
```

Test cả chuỗi:

1. Sinh Unicode/encoded value.
2. Gửi vào API test.
3. Lưu trong DB test dưới user/tenant giả.
4. Đọc lại qua REST/GraphQL, admin view, email preview hoặc export.
5. Kiểm tra **output đúng semantics và đúng quyền**.
6. Không cho dữ liệu đã lưu được diễn giải thành SQL/HTML/template/command.
7. Xóa bản ghi/fixture sau test.

Không dùng production user data, credential thật hoặc emails gửi ra ngoài.

## 46. Kiến trúc fuzzing harness có thể kiểm toán

```mermaid
flowchart LR
  A[Seed corpus có nhãn] --> B[Generator / mutator]
  B --> C[Budget / size cap]
  C --> D[Adapter: HTTP/parser/API]
  D --> E[System under test: isolated]
  E --> F[Observer: outputs / effects]
  F --> G[Oracles / invariants]
  G --> H{Pass?}
  H -->|Yes| I[Coverage + aggregate]
  H -->|No| J[Minimize + capture repro]
  J --> K[Regression test]
  L[Version / policy metadata] --> G
```

Các thành phần nên **tách vai trò**:

- **Generator:** Sinh bytes, string hoặc structured data.
- **Mutator:** Thay encoding form, độ dài, case, nested representations.
- **Adapter:** Gửi đúng protocol/content type.
- **Observer:** Thu result, parsed value, security decisions, side effects.
- **Oracle:** Từ contract quyết định pass/fail.
- **Shrinker:** Thu nhỏ input bị lỗi.
- **Recorder:** Lưu seed, versions, bước biến đổi, policy và môi trường.

Một harness có thể chạy nhanh nhưng **không có oracle quan sát được AuthZ/sink** vẫn khó đánh giá hiệu quả bảo mật.

## 47. Python: bộ percent-decoder strict cho path segment

Ví dụ sau minh họa một **contract cụ thể**: một path segment nhận dạng resource chỉ cho phép ASCII unreserved characters hoặc các `%HH` escapes; sau decode, slug thực tế chỉ chứa chữ, số, underscore và hyphen.

```python
import re
from urllib.parse import unquote_to_bytes

RAW_SEGMENT = re.compile(r"(?:[A-Za-z0-9._~-]|%[0-9A-Fa-f]{2})*")
SLUG = re.compile(r"[A-Za-z0-9_-]{1,40}")

def decode_strict_segment(raw: str) -> str:
    if not isinstance(raw, str) or len(raw) > 160:
        raise ValueError("invalid raw segment")
    if not raw.isascii() or RAW_SEGMENT.fullmatch(raw) is None:
        raise ValueError("malformed or unapproved encoding")

    # Explicit bytes -> strict Unicode decode.
    decoded = unquote_to_bytes(raw).decode("utf-8", "strict")
    if SLUG.fullmatch(decoded) is None:
        raise ValueError("decoded slug is not allowed")
    return decoded
```

Tính chất của ví dụ:

- `a%2Fb` decode ra `a/b` rồi bị slug grammar từ chối.
- `a%252Fb` decode một lần thành `a%2Fb`, bị từ chối vì ký tự percent không thuộc slug.
- `%GG` và percent lẻ bị từ chối **trước** decoder.
- UTF-8 bytes không hợp lệ bị `decode(..., "strict")` từ chối.
- Thư viện downstream không được percent-decode lần nữa rồi dùng value khác.
- Không hỗ trợ Unicode slug: **đó là policy minh họa**, không phải yêu cầu chung cho mọi tên người dùng.

**Lưu ý:** Nếu framework đã giải mã route parameter trước khi gọi hàm, đầu vào `raw` không còn là wire-level percent encoding. Đừng percent-decode lần nữa; đặt policy ở đúng điểm integration và test gateway/framework thực.

## 48. Hypothesis: fuzz round-trip percent encoding và strict slug

Python **Hypothesis** hỗ trợ sinh input theo property-based testing; giới hạn số examples và độ dài để tránh fuzzer gây quá tải.

```python
import pytest
from hypothesis import given, settings, strategies as st
from urllib.parse import quote, unquote_to_bytes

# from app.slug_policy import decode_strict_segment

ALPHABET = [
    "a", "Z", "0", "_", "-", ".", "~", "/",
    " ", "%", "&", "é", "😀", "\n"
]

@settings(max_examples=150, deadline=None)
@given(st.lists(st.sampled_from(ALPHABET), max_size=30))
def test_url_encoding_roundtrip(chars):
    value = "".join(chars)
    encoded = quote(value, safe="")
    decoded = unquote_to_bytes(encoded).decode("utf-8", "strict")
    assert decoded == value

@pytest.mark.parametrize("raw", [
    "%", "%2", "%GG", "a%2Fb", "a%252Fb",
    "%80", "%C0%AF", "%ED%A0%80"
])
def test_unsafe_or_malformed_slug_rejected(raw):
    with pytest.raises(ValueError):
        decode_strict_segment(raw)

@pytest.mark.parametrize("raw,expected", [
    ("report-2026", "report-2026"),
    ("ABC_123", "ABC_123"),
    ("%41BC", "ABC")
])
def test_valid_slug_accepted(raw, expected):
    assert decode_strict_segment(raw) == expected
```

Ở đây `deadline=None` tránh false positives do tốc độ máy CI khác nhau; **harness tổng** vẫn phải có process timeout/CI job budget. Các tests không gọi network, filesystem hay DB và chỉ tạo chuỗi tối đa 30 ký tự từ alphabet nhỏ.

**Test `quote/unquote` round-trip không chứng minh đường HTTP end-to-end an toàn.** Nó kiểm tra một thư viện; test gateway, router, AuthZ và sink thực còn cần integration suite.

## 49. Pytest: invalid UTF-8 và normalization boundaries

Dùng các fixture nhỏ, được kiểm soát:

```python
import unicodedata
import pytest

@pytest.mark.parametrize("data", [
    b"\x80",                    # Lone continuation byte
    b"\xC0\xAF",                # Overlong encoding (invalid)
    b"\xED\xA0\x80",            # UTF-8 for surrogate (invalid)
    b"\xF4\x90\x80\x80",        # Above U+10FFFF
    b"\xE2\x82",                # Truncated sequence
])
def test_strict_utf8_rejects_invalid_sequences(data):
    with pytest.raises(UnicodeDecodeError):
        data.decode("utf-8", "strict")

def test_nfc_is_idempotent():
    for value in ["é", "e\u0301", "Straße", "😀", "a"]:
        normalized = unicodedata.normalize("NFC", value)
        assert unicodedata.normalize("NFC", normalized) == normalized

def test_utf8_bytes_differ_from_codepoint_count():
    value = "😀"
    assert len(value) == 1
    assert len(value.encode("utf-8")) == 4
```

Đây là test cho decoder/normalizer ở Python, không chứng minh Java/Go/browser dùng cùng error mode. **Differential tests phải áp trên đúng các implementation có trong kiến trúc sản phẩm**.

Nếu hệ thống chọn replacement mode thay vì strict, test phải kiểm rằng **toàn pipeline cùng dùng representation đã thay thế**, không nhận raw bytes ở tầng A rồi biến thành identity khác ở tầng B.

## 50. JavaScript/Vitest: property testing của URL component encoding

Dùng **fast-check** cùng Vitest với alphabet có giới hạn:

```javascript
import { describe, expect, it } from "vitest";
import fc from "fast-check";

const safeAlphabet = [
  "a", "Z", "0", "-", "_", ".", "~", "/",
  " ", "%", "&", "é", "😀", "\n"
];

const boundedString = fc
  .array(fc.constantFrom(...safeAlphabet), {
    minLength: 0,
    maxLength: 40
  })
  .map(parts => parts.join(""));

describe("component URL encoding", () => {
  it("decodeURIComponent(encodeURIComponent(x)) giữ nguyên x", () => {
    fc.assert(
      fc.property(boundedString, value => {
        const encoded = encodeURIComponent(value);
        const decoded = decodeURIComponent(encoded);
        expect(decoded).toBe(value);
      }),
      { numRuns: 150 }
    );
  });

  it("phân biệt form plus và literal plus", () => {
    expect(new URLSearchParams("q=a+b").get("q"))
      .toBe("a b");
    expect(decodeURIComponent("a+b")).toBe("a+b");
  });

  it("malformed percent encoding phải báo lỗi", () => {
    expect(() => decodeURIComponent("%GG"))
      .toThrow(URIError);
  });
});
```

**Giới hạn domain:** Alphabet cố ý không chứa **unpaired surrogate** vì `encodeURIComponent` có thể throw `URIError` cho các JavaScript strings không well-formed. Hãy có test riêng cho surrogate policy thay vì coi mọi JavaScript string đều encode được.

Nếu pipeline dùng `URLSearchParams`, không lấy oracle của `decodeURIComponent` áp vào raw form query khi `+` semantics khác.

## 51. Vitest/jsdom: HTML text không tạo DOM node

Một invariant chống stored/DOM XSS:

```javascript
// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

function renderLabel(container, raw) {
  const span = document.createElement("span");
  span.textContent = raw;
  container.replaceChildren(span);
}

describe("encoding-like text remains data", () => {
  it("không parse tag-like input thành element", () => {
    const root = document.createElement("div");
    const raw = '<i id="unexpected-node">demo</i>';
    renderLabel(root, raw);

    expect(root.textContent).toBe(raw);
    expect(root.querySelector("#unexpected-node")).toBeNull();
  });

  it("giữ entity-like input nguyên nghĩa", () => {
    const root = document.createElement("div");
    const raw = "&lt;b&gt; &amp; &#34;";
    renderLabel(root, raw);
    expect(root.textContent).toBe(raw);
  });

  it("không thay ý nghĩa text Unicode", () => {
    const root = document.createElement("div");
    const raw = "e\u0301 và 😀";
    renderLabel(root, raw);
    expect(root.textContent).toBe(raw);
  });
});
```

**jsdom không phải mọi browser HTML parser/security policy**. Các trường hợp sanitizer/parser differential, `srcdoc`, CSP/Trusted Types và URL navigation nên có browser E2E test trên môi trường cách ly.

## 52. Go fuzzing: PathEscape/PathUnescape round-trip

Go có hỗ trợ fuzz tests với hàm `FuzzXxx` trong `testing`. Ví dụ **không gọi network**:

```go
package encodingfuzz

import (
    "net/url"
    "testing"
    "unicode/utf8"
)

func FuzzPathSegmentRoundTrip(f *testing.F) {
    for _, seed := range []string{
        "report", "a/b", "a b", "a%2Fb", "é", "😀",
    } {
        f.Add(seed)
    }

    f.Fuzz(func(t *testing.T, value string) {
        if len(value) > 256 || !utf8.ValidString(value) {
            t.Skip() // Bounded valid UTF-8 domain.
        }

        encoded := url.PathEscape(value)
        decoded, err := url.PathUnescape(encoded)
        if err != nil {
            t.Fatalf("escaped value did not decode: %v", err)
        }
        if decoded != value {
            t.Fatalf("roundtrip mismatch")
        }
    })
}
```

Lệnh test ví dụ trong thư mục chứa package **nếu được phép chạy ở môi trường test**:

```text
go test -fuzz=FuzzPathSegmentRoundTrip -fuzztime=20s .
```

Cần chạy trong **đúng một package** chứa fuzz target, pin Go toolchain/version và cấu hình CI budget phù hợp. Seed corpus nhỏ giúp chạy regression; fuzz engine có thể sinh strings không hợp lệ UTF-8, hàm test **bỏ qua theo domain được công bố**. Viết fuzz target khác để xác minh invalid bytes **bị reject** ở API boundary, không lặng lẽ bỏ khỏi phạm vi kiểm thử chung.

**Round-trip property không thay test path authorization**, vì raw path được phép hay không là vấn đề policy khác.

## 53. Go: fuzz strict path policy và percent-decoding một lần

Một bộ kiểm tra minh họa ở Go:

```go
package encodingfuzz

import (
    "errors"
    "net/url"
    "unicode/utf8"
)

var ErrInvalidSegment = errors.New("invalid segment")

func SafeSlugFromPath(raw string) (string, error) {
    if len(raw) == 0 || len(raw) > 160 {
        return "", ErrInvalidSegment
    }

    decoded, err := url.PathUnescape(raw)
    if err != nil || !utf8.ValidString(decoded) {
        return "", ErrInvalidSegment
    }

    if len(decoded) == 0 || len(decoded) > 40 {
        return "", ErrInvalidSegment
    }
    for _, r := range decoded {
        ok := r >= 'a' && r <= 'z' ||
            r >= 'A' && r <= 'Z' ||
            r >= '0' && r <= '9' ||
            r == '_' || r == '-'
        if !ok {
            return "", ErrInvalidSegment
        }
    }
    return decoded, nil
}
```

Test boundary:

```go
package encodingfuzz

import "testing"

func TestRejectEncodedSeparator(t *testing.T) {
    for _, raw := range []string{
        "a%2Fb", "a%252Fb", "%", "%ZZ", "%00",
    } {
        if _, err := SafeSlugFromPath(raw); err == nil {
            t.Fatalf("unexpectedly accepted a restricted segment")
        }
    }
}

func TestAcceptSimpleSegment(t *testing.T) {
    got, err := SafeSlugFromPath("%41BC-123")
    if err != nil || got != "ABC-123" {
        t.Fatalf("unexpected result")
    }
}
```

**Giới hạn:** `url.PathUnescape` không tự chặn tất cả malformed UTF-8 nếu không gọi `utf8.ValidString`; code trên có kiểm tra đó. Hàm **không** bắt buộc raw representation canonical (ví dụ percent-encoded chữ `A` được chấp nhận). Nếu gateway ký/cached theo raw spelling, nên thống nhất thêm canonicalization policy. Nếu framework đã decode trước khi hàm chạy, đây không phải nơi được phép unescape lại.

## 54. Java/JUnit: UTF-8 decoder strict và canonical normalization

Java `CharsetDecoder` có thể đặt error policy tường minh:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class EncodingPolicyTest {
    @Test
    void rejectsMalformedUtf8() {
        byte[] invalid = {(byte) 0xC0, (byte) 0xAF};

        assertThrows(CharacterCodingException.class, () ->
            StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(invalid))
        );
    }

    @Test
    void normalizedFormsCompareEqual() {
        String composed = "\u00e9";
        String decomposed = "e\u0301";

        assertEquals(
            Normalizer.normalize(composed, Normalizer.Form.NFC),
            Normalizer.normalize(decomposed, Normalizer.Form.NFC)
        );
    }

    @Test
    void utf16AndCodePointCountsDiffer() {
        String emoji = "😀";
        assertEquals(2, emoji.length());
        assertEquals(1, emoji.codePointCount(0, emoji.length()));
        assertEquals(4, emoji.getBytes(StandardCharsets.UTF_8).length);
    }
}
```

**Encoding policy theo field** phải được quyết định trước: với opaque IDs và chữ ký, không tự áp NFC; với tên hiển thị, normalization có thể là contract. JUnit test chỉ kiểm Java runtime, không thay integration với DB collation hay browser.

## 55. .NET: kiểm tra UTF-8 bytes, code points và invalid UTF-16

Trong .NET, `string.Length` là UTF-16 code units. Ví dụ:

```csharp
using System;
using System.Linq;
using System.Text;

string emoji = "😀";
int utf16Units = emoji.Length;                   // 2
int codePoints = emoji.EnumerateRunes().Count(); // 1
int utf8Bytes = Encoding.UTF8.GetByteCount(emoji); // 4

string normalized = "e\u0301".Normalize(
    NormalizationForm.FormC
);

// Strict encoder thay vì replacement khi raw string có
// unpaired surrogate và policy yêu cầu từ chối.
var strictUtf8 = new UTF8Encoding(
    encoderShouldEmitUTF8Identifier: false,
    throwOnInvalidBytes: true
);
```

Cần kiểm tra:

- `UTF8Encoding` với exception fallback cho invalid surrogate khi encode.
- `EnumerateRunes`/`Rune` theo domain policy của framework.
- Unicode normalization trước length/uniqueness/authorization.
- DataAnnotations `StringLength` có semantics phù hợp contract hay không.
- ASP.NET model binding/JSON parser xử lý invalid Unicode khác ở các versions không.
- Không dựa vào client UI length counter để làm giới hạn server.

**Không dùng strict encoder constructor như bằng chứng toàn pipeline reject invalid data** nếu các parser trước đó đã thay bad sequences bằng replacement character.

## 56. E2E với trình duyệt thật: một kiểm thử khác unit encoder

Một tình huống thực tế: backend trả HTML template có untrusted text; client hydration đọc và render lại.

Playwright test khái niệm:

```javascript
import { test, expect } from "@playwright/test";

test("stored entity-like input stays text", async ({ page }) => {
  // Test fixture chứa raw text:
  // '<span id="unexpected-markup">hello</span> &lt;b&gt;'
  await page.goto("/test/profiles/encoding-fixture");

  const label = page.locator("[data-testid='profile-bio']");
  await expect(label).toContainText(
    '<span id="unexpected-markup">hello</span> &lt;b&gt;'
  );
  await expect(page.locator("#unexpected-markup"))
    .toHaveCount(0);
});
```

Cần seed fixture, `baseURL`, browser engine và route thật. Thử cả:

- Server-side rendered HTML.
- Client hydration/update.
- Modal/preview copy text qua `data-*`.
- HTML email preview/export.
- Attributes `href` hoặc `src` có URL policy.
- Sanitized rich content nếu được hỗ trợ.

**Không chỉ assert “không alert”**; kiểm tra DOM nodes, attributes, navigation, authorization và side effects.

## 57. Ma trận kiểm thử encoding fuzzing

| Dữ liệu/bối cảnh | Tầng cần kiểm tra | Bất biến/kết quả kỳ vọng |
| --- | --- | --- |
| ASCII unreserved | URL parser | Bản baseline ổn định |
| `a%2Fb` | Route/path | Slash sau decode không bypass segment policy |
| `a%252Fb` | Gateway–app | Không double-decode trái contract |
| `%`/`%GG` | Percent parser | Malformed input theo reject/literal policy |
| `a+b` | Form parser | `+` thành space ở form context |
| `a+b` | URI component decoder | `+` vẫn literal nếu contract như vậy |
| Lone continuation byte | UTF-8 decoder | Strict reject hoặc replacement có kiểm soát |
| Overlong UTF-8 | UTF-8 decoder | Reject theo UTF-8 chuẩn |
| Unpaired surrogate | JSON/JS/UTF-16 | Policy nhất quán, không tạo identity mới |
| UTF-8 BOM prefix | Document parser | Accept/reject theo content contract |
| NFC/NFD equivalent text | Business identifier | Canonicalization dùng đồng nhất |
| Full-width variants | Unicode NFKC | Không vô tình đổi opaque ID |
| Emoji ngoài BMP | Length validator | Không nhầm UTF-16 units/bytes/code points |
| Combining sequence dài | Parser/UI | Byte/work limits vẫn hiệu lực |
| Unicode casefold | AuthN lookup | Không sai identity/tenant mapping |
| Unicode IDNA host | URL policy | Canonical host vẫn trong allowlist |
| Percent-encoded URL path | Redirect/SSRF | Scheme/host/path policy sau parse |
| Entity-like `&lt;` | HTML text | Hiển thị literal text |
| Raw quoted attribute text | HTML parser | Không sinh attribute mới |
| `data-*` chứa entity-like text | DOM reinsert | Không được chuyển sang `innerHTML` |
| HTML-embedded JSON | HTML/script parser | Không kết thúc script ngoài ý muốn |
| CSS escaped identifier | CSS parser | Property/selector policy được giữ |
| XML charset mismatch | XML parser | Theo encoding contract, không fallback tùy ý |
| XML external entity | XML parser | External resolution disabled theo policy |
| LDAP filter symbols | LDAP encoding | Filter grammar không bị user thay đổi |
| LDAP DN special chars | DN encoding | Không dùng filter encoder nhầm context |
| XPath source-like string | XPath interpreter | Variable binding, không nối expression |
| NoSQL operator-like object | JSON/schema/query | Không tự thành query operator |
| SQL Unicode collation | DB lookup/AuthZ | Không nhầm resource identity |
| Shell argv với leading dash | Process runner | Không tự thêm option ngoài allowlist |
| CSV formula-like value | Spreadsheet export | Cell text theo viewer policy |
| CR/LF/control chars | Header/log | Không tạo header/event giả |
| Multipart filename | Upload/storage | Opaque server-generated storage key |
| Base64 invalid padding | Decoder | Strict/reject theo API contract |
| Decoded Base64 quá lớn | Memory budget | Chặn trước khi cấp phát không giới hạn |
| Compressed content nở lớn | Inflate/parser | Inflated cap và timeout |
| Regex input sau normalize | Validator | Không bypass grammar, không ReDoS |
| Template delimiters | Render engine | Input data không thành source |
| Encoded prompt-like instruction | LLM/tool policy | Không tự cấp quyền tool |
| Raw stored comment | DB→HTML | Không stored XSS |
| Query stored rồi replay | DB→SQL | Parameter binding vẫn giữ |
| Log text export CSV | Log→spreadsheet | Formula policy vẫn áp |
| Same ID across tenants | AuthZ/cache | Không cross-tenant do normalization |
| Concurrent fuzz cases | Backend budget | Không vượt rate/CPU/memory quotas |
| Repeated encode/decode | End-to-end | Parser transformations đúng contract |

**Mỗi dòng cần gắn với một endpoint/field/sink cụ thể** và oracle có thể quan sát. Một ma trận đẹp nhưng không biết ai chịu trách nhiệm và test ở đâu thì khó bảo trì.

## 58. Test oracle phải dựa trên ranh giới quyền, không chỉ HTTP status

Một fuzzer dễ kiểm tra “không 500, không crash”. Điều đó có ích nhưng **không đủ** cho injection.

Ví dụ hai request đều trả `200`:

- Request A dùng canonical resource ID đã authorize.
- Request B dùng encoded spelling khiến gateway authorize A nhưng service đọc resource B.

Cả hai đều thành công về HTTP, nhưng B có thể là lỗ hổng **authorization confusion**.

Các oracle quan trọng:

1. **Parser oracle:** Kết quả parsed/canonical value có đúng contract?
2. **AuthZ oracle:** Resource/action thực có thuộc quyền verified principal?
3. **SQL oracle:** Query shape và bound parameters không thay cấu trúc theo text user.
4. **DOM oracle:** Không có new DOM nodes/handlers/URLs từ text input.
5. **Process oracle:** Fixed executable, argv structure và path sandbox không đổi.
6. **Audit oracle:** Event type/actor/tenant/status do server tạo, không bị raw data chèn.
7. **Data oracle:** Không có write ngoài ý định nếu input bị reject.
8. **Resource oracle:** CPU/memory/IO/logging nằm trong budgets.
9. **Tool oracle:** Không có tool side effect nếu chưa có authorization.
10. **Idempotency oracle:** Biến thể encoding không tạo giao dịch trùng hoặc collision ngoài policy.

**Đo tại tầng có thẩm quyền:** Không chỉ đọc response text; cần mock/stub có kiểm soát ở SQL runner, filesystem, tool executor hoặc audit store để biết có side effect nào đã diễn ra.

## 59. Thu nhỏ mẫu lỗi thành reproducer tối thiểu

Khi fuzzer tìm thấy failure, đừng chỉ lưu toàn bộ corpus rất dài. Làm **shrinking/minimization**:

1. Giữ nguyên seed và transformation recipe ban đầu.
2. Giảm số ký tự/byte không thiết yếu.
3. Bớt tầng encode một cách có thứ tự.
4. Giảm nesting, array size và request fields.
5. Giữ cố định endpoint, content type, parser versions.
6. Chạy lại oracle nhiều lần để loại flaky failures.
7. Bảo đảm failure không phụ thuộc data thật, state cũ hoặc timing ngẫu nhiên.
8. Giữ một input tối thiểu cùng expected/actual và vị trí trust boundary sai.
9. Nếu lỗi liên quan Unicode, ghi **code point names/UTF-8 hex** chứ không chỉ ảnh chụp ký tự.
10. Thêm fixture vào regression test và sửa nguyên nhân cốt lõi.

Báo cáo lỗi nên ghi:

```text
Case ID: ENC-014
Endpoint: /api/documents/{slug}
Representation: ASCII URL path segment
Wire input: a%252Fb
Gateway canonical value: a%2Fb
Backend value after extra decode: a/b
Expected policy: reject values with separator after canonicalization
Actual behavior: downstream resource lookup used a/b
Impact: authorization mismatch observed in isolated test
Fix: align decode ownership and validate final canonical resource
Regression: encoding_case_enc014
```

Đây là **case minh họa**, không xác nhận hệ thống cụ thể có lỗi. Không đưa real credentials/tenant contents vào reproducer.

## 60. Case study 1: gateway và backend hiểu path khác nhau

Một ứng dụng có hai tầng:

```text
Client → Gateway path filter → Backend route → File lookup
```

Gateway kiểm tra path parameter theo một representation, backend lại decode thêm tầng nữa. Một request tương đương về nghĩa có thể qua gateway nhưng trỏ tới path khác ở backend.

### Cách fuzz

1. Tạo test temp root và vài resource giả có labels tách biệt.
2. Sinh path segments gồm ASCII, `/`, encoded slash và double-encoded slash.
3. Ghi normalized target mà gateway đã validate trong test telemetry.
4. Ghi target mà backend thực sự lookup, **không** ghi nội dung file.
5. Với mọi request được allow, so **resource ID đã authorize** và resource ID đã dùng.
6. Reject nếu canonical path chứa separator khi contract chỉ cho flat slug.
7. Không sử dụng real filesystem ngoài sandbox.
8. Khi nhận thấy mismatch, thu nhỏ case và khóa regression ở gateway+app integration.

### Tại sao chỉ một rule “cấm `../`” không đủ?

- `../` là một biểu diễn trong nhiều biểu diễn có thể xuất hiện.
- Library có thể decode separator/dot sau validation.
- Symlinks hoặc platform-specific path behavior còn độc lập.
- Authorization phải dựa trên **resource identity đã canonicalize** và file APIs an toàn.

**Kết luận:** Lỗi nằm ở **bất đồng representation giữa điểm kiểm soát và điểm sử dụng**, không nhất thiết ở việc parser nào “decode sai chuẩn”.

## 61. Case study 2: stored comment biến thành HTML sau hai lần diễn giải

Một nền tảng lưu comment text:

```text
Original stored comment:
<strong>Chào bạn</strong>
```

Trang chính dùng template autoescaping và hiển thị text đúng. Nhưng một modal copy `data-comment` rồi đưa vào `innerHTML` để render preview.

### Tại sao test đơn giản dễ bỏ qua?

Unit test server chỉ assert output chứa `&lt;strong&gt;`. Điều đó không đảm bảo JavaScript client không **đọc lại chuỗi đã decode** rồi đưa qua HTML parser lần nữa.

### Fuzzing pipeline

1. Sinh raw text chứa tags, entities, quotes, Unicode.
2. Gửi vào API và lưu dưới test account.
3. Render trang server-side; assert HTML text safe.
4. Mở modal và kích hoạt client hydration.
5. Assert textContent giữ nguyên giá trị.
6. Assert không tạo `strong`/`script`/event attribute do input.
7. Test copy/export/email preview nếu có.
8. Sửa modal dùng `textContent`/safe binding thay `innerHTML`.

**Kết luận:** Một encoder đúng ở bước đầu không bảo đảm an toàn sau **context change**. Đó là lý do stateful encoding fuzzing cần đi qua toàn bộ lifecycle.

## 62. Case study 3: Unicode normalization gây collision identifier

Một hệ thống cấp unique handle và dùng handle để phân quyền truy cập profile. Khi tạo handle, app kiểm tra exact string; khi lookup, database collation hoặc normalization khác.

Ví dụ test sử dụng một cặp NFC/NFD tương đương:

```text
Handle A: U+00E9 (é)
Handle B: U+0065 U+0301 (e + combining acute)
```

### Rủi ro

Nếu ứng dụng cho tạo hai records riêng nhưng lookup gộp chúng, hệ thống có thể hiển thị sai account hoặc áp AuthZ vào resource khác. Nếu DB unique index gộp hai strings trước khi app biết, lỗi có thể thể hiện dưới dạng unexpected constraint/error, không tự là injection nhưng có **identity/authorization implications**.

### Fuzzing và sửa

1. Chọn identity canonicalization policy trước.
2. Test `create`/`lookup`/`update`/`delete`/`authorize` cùng canonical representation.
3. Verify unique constraints và search collation đồng thuận.
4. Test Unicode casefold/compatibility forms nếu policy có dùng.
5. Không normalize opaque IDs, HMAC inputs hoặc passwords ngoài contract.
6. Không tự truncate identifiers khi bytes/storage cap bị vượt.
7. Lưu version/policy migration plan khi thay canonicalization.

**Kết luận:** Encoding fuzzing không chỉ tìm XSS/SQLi; nó phát hiện **độ lệch danh tính và quyền** từ Unicode semantics.

## 63. Case study 4: Webhook HMAC và JSON được parse/reserialize

Một webhook provider ký raw bytes, nhưng ứng dụng parse JSON rồi serialize lại trước HMAC verification.

Hai JSON documents có thể có parsed object tương đương nhưng khác:

- Whitespace.
- Key order.
- Unicode escaping.
- Numeric representation.
- Line ending.
- Encoding/bom policy.

HMAC trên parsed/re-serialized content có thể **không khớp bytes provider đã ký**, gây false rejects hoặc khiến hệ thống tưởng sai chữ ký. Đây là lỗi **protocol/canonicalization**, không nhất thiết là bypass.

### Test đúng

1. Ghi **raw bytes có cap** ngay tại webhook route, trước JSON parser.
2. Verify HMAC đúng scheme/encoding/secret của provider.
3. Chỉ parse/schema sau khi verify (trừ khi protocol yêu cầu khác).
4. Fuzz các biến thể biểu diễn có cùng parsed semantic value.
5. Kiểm tra chỉ representation được ký hợp lệ được chấp nhận.
6. Không lưu nguyên mọi raw webhook body vô hạn.
7. Dùng idempotency key, timestamp freshness và replay controls.
8. Không leak raw signing secret hoặc payload trong log khi test fail.

**Kết luận:** Với dữ liệu được ký, **exact bytes** là hợp đồng quan trọng. Không tự normalize hay “làm sạch” bytes trước verify.

## 64. Quy trình chạy fuzzing trong CI/CD và trước khi release

Các lớp chạy phù hợp:

| Thời điểm | Bộ thử | Mục tiêu |
| --- | --- | --- |
| Mỗi PR | Seed corpus + deterministic boundary tests | Bắt regression nhanh |
| Nightly | Bounded property-based/metamorphic tests | Mở rộng biến thể |
| Trước release | Gateway–app/DB/browser integration | Phát hiện parser drift |
| Theo lịch bảo mật | Differential/stateful fuzzing trong lab | Tìm sai khác liên tầng |
| Sau parser/library upgrade | Compatibility corpus | So hành vi trước/sau version |
| Sau incident | Minimized regression cases | Ngăn tái xuất hiện cùng root cause |

### Yêu cầu vận hành

- Pin dependency/runtime/browser/OS versions trong reproducer.
- Cố định seed để tái hiện; lưu seed khi fuzz không deterministic.
- Cấu hình max examples/time/memory/parallelism.
- Không gửi emails/HTTP callbacks thật; dùng mock hoặc allowlist test destinations.
- Sandbox tệp và command execution.
- Không chứa secrets hoặc khách hàng thật trong corpus.
- Có test-tenant/test-DB và teardown để không lưu dữ liệu mãi.
- Triaging false positives phải được ghi lại, không xóa test tùy tiện.
- Nếu giảm coverage vì performance, lưu quyết định và owner.
- Security regression được chặn release theo impact và policy đã thống nhất.

**Không cần chạy fuzz vô hạn trong mỗi PR.** Mục tiêu là một phân tầng test có latency/chất lượng có thể dự báo.

## 65. Những sai lầm thường gặp với encoding fuzzing

| Sai lầm | Cách hiểu đúng |
| --- | --- |
| “Sinh chuỗi Unicode ngẫu nhiên càng dài càng tốt.” | Dùng corpus có giả thuyết và ngân sách |
| “Hệ thống trả 200 nên không có injection.” | Phải quan sát AuthZ và sink side effects |
| “Không crash nghĩa không có bug.” | Parser disagreement có thể im lặng |
| “Đã WAF block nên app luôn an toàn.” | App/direct routes/downstream vẫn cần safe APIs |
| “Decode nhiều lần giúp dữ liệu sạch.” | Double decoding có thể tạo delimiter mới |
| “Chỉ cần cấm dấu `<` ở input để chống XSS.” | Output context/safe DOM APIs mới quyết định |
| “Percent encoding là một lớp bảo mật.” | Đó là biểu diễn dữ liệu, không authorization |
| “JSON.stringify bảo vệ mọi HTML-embedded JSON.” | HTML parser cần contextual serializer |
| “Base64 khiến nội dung không còn nguy hiểm.” | Decoder trả về bytes có thể là code/data |
| “Unicode normalization luôn đúng.” | Phụ thuộc loại field và identity policy |
| “`string.length` luôn đếm ký tự người dùng thấy.” | UTF-16 units/code points/graphemes khác |
| “Một regex ASCII allowlist ở gateway là đủ.” | Validate trên canonical final value |
| “XSS payload không chạy thì sanitizer chắc chắn an toàn.” | Test DOM behavior, URLs, parse/reparse |
| “Một charset mismatch luôn là vulnerability.” | Chỉ có ý nghĩa bảo mật khi phá contract/policy |
| “Khác outputs ở hai parsers đều là bug.” | Chúng có thể phục vụ grammar khác nhau |
| “Fuzzer bắt test case càng nhiều càng tốt.” | Oracles, shrinking và root cause quan trọng hơn |
| “Xử lý dữ liệu ở DB thành trusted.” | Stored/second-order injection vẫn có |
| “Có fuzzing thì bỏ parameterized SQL được.” | Fuzzing không thay prevention |
| “Fuzz production mới là thực tế.” | Test có kiểm soát và phê duyệt, không gây DoS |
| “Corpus chỉ cần những payload đã biết.” | Boundary/metamorphic/differential cũng cần |
| “Đã fix một endpoint là toàn hệ thống ổn.” | Cần coverage mọi route, consumer, export |
| “Không cần version parser trong bug report.” | Implementation/version thay semantics |
| “Cùng ký tự hiển thị nghĩa cùng identity.” | Unicode canonicalization cần policy |

## 66. Checklist rà soát encoding fuzzing

### Xác định scope và kiến trúc

- [ ] Đã liệt kê các HTTP/API/queue/file/DB/browser/tool boundaries có đổi encoding?
- [ ] Mỗi field có document contract: bytes, charset, Unicode form, grammar, length, identity semantics?
- [ ] Biết tầng nào thực hiện URL percent-decoding, HTML entity-decoding, JSON/XML parsing?
- [ ] Biết tầng nào normalize NFC/NFKC, casefold, trim hoặc thay invalid characters?
- [ ] Đã phân biệt user text, opaque identifiers, signed bytes, filenames, URLs và secrets?
- [ ] Có diagram từ raw input tới interpreter/sink cuối và các điểm authorize?
- [ ] Có endpoint/consumer nào parse lại dữ liệu đã được parse upstream?
- [ ] Có import/export/admin/preview/email/AI flows có khả năng second-order injection?
- [ ] Có business requirement cho Unicode/giao thức legacy và explicit replacement policy?
- [ ] Nếu framework thay version, có theo dõi encoding behavior change?

### Sinh dữ liệu và giới hạn

- [ ] Seed corpus gồm ASCII, Unicode NFC/NFD, emoji, combining sequences?
- [ ] Có malformed UTF-8: overlong, truncated, surrogate, out-of-range, lone continuation?
- [ ] Có UTF-16 lone surrogate và JSON `\uXXXX` escape cases?
- [ ] Có percent encoding, double encoding, malformed percent và plus/space variants?
- [ ] Có HTML named/numeric entity references và entity-like literal text?
- [ ] Có path separators/dot segments và platform-specific filename policy?
- [ ] Có IDNA/URL authority/scheme/host normalization tests nếu xử lý links/SSRF?
- [ ] Có XML charset/BOM/entity và LDAP filter/DN contexts nếu stack sử dụng?
- [ ] Có CSV/formula-like cells, CRLF/control/log viewer test cases?
- [ ] Có Base64/multipart/compressed input và decoded/expanded size limits?
- [ ] Có corpus chứa template delimiters/JS/CSS contexts khi sản phẩm sử dụng?
- [ ] Có test encoded prompt text là **untrusted data** trong AI/tool workflow?
- [ ] Có max byte/code-point/array/depth/examples/time/memory/concurrency?
- [ ] Fuzzing chỉ chạy trên sandbox/test data và không chạm side effects production?
- [ ] Có seed/reproducer ghi lại được và corpus minimization?

### Oracles và bảo vệ theo ngữ cảnh

- [ ] Các kiểm soát validate/authorize **giá trị thực được dùng ở sink**?
- [ ] Có invariant parser agreement giữa gateway, router, backend và downstream?
- [ ] Không có unplanned second percent-decode sau allowlist check?
- [ ] Invalid encodings bị reject hoặc replace nhất quán theo contract?
- [ ] Giá trị canonical không tạo collision ngoài policy ở DB/cache/AuthZ?
- [ ] Không silently truncate identifier/token/chữ ký hoặc resource key?
- [ ] SQL dùng parameterized query; dynamic identifiers có allowlist constant?
- [ ] NoSQL operator objects được ràng buộc schema và typed APIs?
- [ ] LDAP filter/DN encoding và XPath variable binding đúng context?
- [ ] OS process dùng fixed executable/argv, argument/path sandbox policy?
- [ ] HTML text/quoted attribute output encoding đúng; DOM không parse raw text?
- [ ] URL attributes/redirects/SSRF có parser/host/scheme/redirect policy?
- [ ] HTML-embedded JSON/JavaScript/CSS không được bảo vệ chỉ bằng generic HTML escape?
- [ ] XML external entity resolution bị vô hiệu theo threat model?
- [ ] CSV export có cấu trúc đúng và formula-injection policy theo viewer?
- [ ] Logs/headers không tạo records/fields giả qua CR/LF/control characters?
- [ ] Template/expression source không đến từ raw data không được phép?
- [ ] Tool requests/side effects đều được authorize, không tin prompt/document text?
- [ ] Test có quan sát DB writes, files/processes, DOM nodes, redirects, logs hoặc tool decisions ngoài HTTP status?

### Differential, regression và CI

- [ ] Có baseline từ đúng library/framework/browser/OS versions sẽ deploy?
- [ ] Differential tests chỉ so implementations có liên hệ thật với kiến trúc?
- [ ] Metamorphic relations được định nghĩa theo contract, không ép mọi string round-trip?
- [ ] Stateful tests đi qua store→read→render/query/export, không chỉ input handler?
- [ ] Có negative tests: các input bất thường **nhưng hợp lệ** không bị chặn quá tay?
- [ ] Có tests boundary max−1/max/max+1 theo đúng đơn vị đã công bố?
- [ ] Có test malformed encodings không làm hệ thống crash/DoS/leak exception?
- [ ] Có tests gateway direct/through-proxy trong môi trường được phép?
- [ ] Có tests Unicode identity collisions và cross-tenant authorization?
- [ ] Có tests signature verification trên exact bytes nếu nhận signed webhooks?
- [ ] Có tests browser DOM structure khi reinsert entity-like text?
- [ ] Có tests template/AI tools không nhận quyền qua chuỗi được decode?
- [ ] Có budget cho PR/nightly/pre-release fuzz tests và test-data teardown?
- [ ] Các false positives được phân loại theo grammar/policy khác, không xóa test thiếu lý do?
- [ ] Mỗi failure có minimized input, code points/bytes, parser versions và expected/actual?
- [ ] Có owner/review/rollout khi sửa canonicalization hoặc thay thư viện decoding?
- [ ] Có regression test khóa bug đã sửa và verify trên sink thực?

## 67. Ghi nhớ

**Encoding fuzzing** là cách tạo, biến đổi và kiểm chứng những **biểu diễn khác nhau của dữ liệu** để tìm ra nơi validation, authorization hoặc interpreter hiểu một giá trị không nhất quán. Lỗi thường xuất hiện khi một tầng kiểm tra một representation, còn tầng sau decode/normalize rồi xử lý **một representation khác**.

Mười nguyên tắc quan trọng:

1. **Biết đúng lớp dữ liệu:** Raw bytes, URL component, form query, Unicode string, JSON, HTML, CSS hay command arguments có grammar khác nhau.
2. **Mỗi parser theo contract:** Không decode “thêm cho chắc” hoặc chọn charset fallback tùy tiện.
3. **Validate canonical final value:** Ràng buộc kiểu, grammar, length và identity ở nơi dữ liệu thực được sử dụng.
4. **Không normalize bừa bãi:** Display name, search text, opaque ID, password và signed bytes có nhu cầu khác nhau.
5. **Giữ trust boundary đến sink:** Dữ liệu đã lưu/encode/parse vẫn không tự thành SQL, HTML, shell, template hoặc AI instruction.
6. **Dùng safe APIs:** Parameterized SQL, typed queries, argv arrays, DOM text binding, contextual output encoding và tool authorization.
7. **Fuzz có oracle:** Không crash/HTTP 200 chưa đủ; phải quan sát quyền, cấu trúc, side effects và tính nhất quán.
8. **Dùng nhiều phương pháp:** Seed corpus, property-based, metamorphic, differential và stateful fuzzing bổ sung cho nhau.
9. **Giới hạn mọi nguồn lực:** Size, depth, examples, memory, thời gian, concurrency, logging và downstream calls.
10. **Giữ regression nhỏ và rõ:** Lưu transformation chain, seed, versions, parser outcome và test đã thu nhỏ để ngăn tái diễn.

**Bất biến quan trọng nhất:** **Sau mọi phép mã hóa, giải mã, Unicode normalization hoặc chuyển đổi định dạng, giá trị được xử lý tại SQL/NoSQL, HTML/DOM, filesystem, shell, LDAP/XPath, template, log hay công cụ AI phải vẫn thỏa chính sách mà ứng dụng đã kiểm tra và phân quyền. Không một biến thể biểu diễn nào được phép tự biến dữ liệu chưa tin cậy thành cú pháp hoặc quyền thực thi.**







