# Boundary value fuzzing: kiểm thử các giá trị sát ranh giới để ngăn injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **boundary value fuzzing** là cách sinh và biến đổi input tập trung vào các điểm mà hành vi hệ thống có thể đổi: nhỏ hơn, bằng, lớn hơn ngưỡng; thiếu, rỗng, sai kiểu; dữ liệu được decode, parse hoặc ép kiểu sang cấu trúc mới.
2. Phân biệt **boundary value analysis**, **equivalence partitioning**, **property-based testing**, **mutation fuzzing**, **grammar-aware fuzzing** và fuzzing ngẫu nhiên thuần túy.
3. Liệt kê các ranh giới quan trọng trong phòng chống injection: **source → validator → canonicalizer → query builder → parser/sink**, cộng các ranh giới authorization, tài nguyên, encoding và serialization.
4. Tạo bộ ca **N−1 / N / N+1**, empty/missing/null, byte/Unicode limits, numeric overflows, nested-depth, collection-size, decoding và delimiter tests theo một hợp đồng dữ liệu cụ thể.
5. Xây dựng **test oracle** mạnh hơn “không crash”: cú pháp query cố định, dữ liệu vẫn là bound value, không có side effects ngoài ý muốn, không mở rộng quyền, output đúng ngữ cảnh và tài nguyên được giới hạn.
6. Viết fuzz tests có thể tái hiện bằng **seed/corpus**, tự thu nhỏ (*shrinking*) input khi lỗi, có fixture cô lập và timeout/resource budgets.
7. Dùng ví dụ Python/Hypothesis và JavaScript/fast-check để kiểm boundaries của URL segments, identifiers, schema validation, SQL parameter binding và HTML rendering.
8. Thiết kế ca biên phòng vệ cho SQL/NoSQL, OS arguments, LDAP/XPath, template/XSS, XML và **prompt injection/tool boundaries** mà không cần thử khai thác hệ thống ngoài quyền.
9. Xác định các lỗi false positives, test-oracle errors, flaky timing, overfitting vào payload strings và những giới hạn của mock parser.
10. Tích hợp bộ kiểm thử vào CI, quy trình triage, hồi quy và đo coverage theo từng **boundary/sink**, không chỉ bằng tổng số fuzz inputs.

Bài **Boundary value fuzzing** thuộc chương **Fuzzing** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ đúng ngữ cảnh. Bài này tập trung vào **những thay đổi hành vi ngay tại ranh giới**, nơi một ký tự, một byte, một cấp nesting hay một phép decode có thể làm ứng dụng hiểu dữ liệu thành cú pháp.

## 1. Boundary value fuzzing là gì?

**Boundary value fuzzing** là một chiến lược sinh input và thực hiện lặp lại các phép thử quanh **điểm chuyển chế độ xử lý**. Thay vì thử rất nhiều chuỗi tùy ý, ta xác định trước **ngưỡng và hợp đồng** của trường dữ liệu hoặc parser, rồi sinh những ca ngay sát ranh giới đó.

Ví dụ API có trường `username` không rỗng và dài tối đa 64 ký tự:

| Ca | Input | Kỳ vọng |
|---|---|---|
| Dưới min | Chuỗi rỗng | Reject trước khi truy vấn |
| Tại min | 1 ký tự | Accept nếu đúng grammar |
| Gần max | 63 ký tự | Accept nếu đúng grammar |
| Tại max | 64 ký tự | Accept nếu đúng grammar |
| Trên max | 65 ký tự | Reject trước khi truy vấn |
| Sai kiểu | `null`, number, array, object | Reject, không ép kiểu mơ hồ |
| Biên cú pháp | Dấu `*`, `(`, `)`, quote hoặc backslash | Không đổi cú pháp filter/query |

Ngưỡng **64** ở đây chỉ là ví dụ. Trong hệ thống thật, lấy min/max từ **data contract**; không tự chọn 64 rồi gọi đó là yêu cầu bảo mật.

Boundary value fuzzing đặc biệt hữu ích khi lỗi chỉ xuất hiện ở input hiếm: byte UTF-8 nhiều hơn số ký tự, separator nằm đúng vị trí cắt chuỗi, số nguyên overflow, filter builder có dấu ngoặc kép, hoặc dữ liệu qua hai parser có cách decode khác nhau.

## 2. Boundary không chỉ là min/max độ dài

Một request đi qua nhiều lớp, mỗi lớp có một “ranh giới” riêng:

~~~mermaid
flowchart LR
    A["Raw HTTP bytes"] --> B["Transport decoding"]
    B --> C["JSON/URL parser"]
    C --> D["Schema + canonicalization"]
    D --> E["Authorization + business rules"]
    E --> F["SQL/LDAP/OS/HTML/LLM tool sink"]
    F --> G["Effects + output response"]
~~~

Ví dụ các boundary:

| Boundary | Thay đổi có thể xảy ra | Điều cần test |
|---|---|---|
| Ký tự → byte | UTF-8 1–4 bytes/code point | Limit tính ký tự hay bytes? |
| Raw URL → decoded path | `%2f` có thể thành `/` | Routing/validation có nhất quán không? |
| JSON → runtime type | `"0"` khác `0` và `null` | Có ép kiểu nguy hiểm không? |
| String → integer | `2147483647` sang `2147483648` | Overflow/coercion/default? |
| Input → query builder | Dấu quote, wildcard, parentheses | Dữ liệu có trở thành cú pháp không? |
| Input → filesystem/CLI | Separator, leading hyphen | Có đổi path/argument semantics không? |
| Input → HTML DOM | `<`, `&`, quotes | Có tạo element/attribute ngoài ý định không? |
| Data → LLM/tool action | Untrusted instruction-like text | Tool authorization có giữ nguyên không? |
| List/depth → resource | 100 vs 101 items, depth 10 vs 11 | Có giới hạn công việc/timeout? |
| User → tenant/role | ID hợp lệ nhưng khác chủ | Có kiểm authorization không? |

Điểm cốt lõi: **cùng một chuỗi có thể ở trong giới hạn của lớp A nhưng vượt ranh giới ở lớp B**. Fuzzing phải đi theo dataflow đến sink thay vì chỉ kiểm một validator riêng lẻ.

## 3. Phân biệt các kỹ thuật kiểm thử gần nhau

| Kỹ thuật | Đầu vào được chọn thế nào? | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Boundary value analysis | N−1, N, N+1, min/max, đúng/sai tại biên | Có chủ đích, dễ giải thích | Có thể bỏ sót tương tác giữa các fields |
| Equivalence partitioning | Mỗi lớp giá trị hợp lệ/không hợp lệ | Giảm số cases | Phân lớp sai sẽ bỏ sót lỗi |
| Property-based testing | Sinh nhiều giá trị theo strategy và invariant | Bao phủ biến thể sâu | Oracle/property có thể sai |
| Mutation fuzzing | Biến đổi corpus có sẵn | Bám cấu trúc traffic thật | Dễ tập trung vào một vài seeds |
| Grammar-aware fuzzing | Sinh dữ liệu theo grammar/schema, thay đổi token | Kiểm parser/state transitions | Viết grammar khó, có thể không tìm lỗi ngoài grammar |
| Coverage-guided fuzzing | Giữ inputs tạo code coverage mới | Tìm nhánh bất ngờ | Cần harness/instrumentation |
| Differential testing | So hai implementations/versions | Tìm hành vi bất nhất | Khác biệt hợp lệ dễ là false positive |
| Metamorphic testing | So kết quả sau phép biến đổi có quan hệ xác định | Hữu ích khi không biết exact result | Quan hệ sai sẽ tạo oracle lỗi |

Các kỹ thuật có thể kết hợp: xác định **boundary trước**, sinh input bằng property-based/mutation, giữ corpus có giá trị, thu nhỏ lỗi và chạy lại trên parser thật ở môi trường thử.

## 4. Một chiến lược fuzz tốt bắt đầu bằng data contract

Giả sử endpoint:

~~~http
POST /api/catalog/search
Content-Type: application/json

{
  "query": "router",
  "limit": 25,
  "sort": "newest"
}
~~~

Hợp đồng minh họa:

| Field | Kiểu | Biên | Cú pháp do ai sở hữu? |
|---|---|---|---|
| `query` | String | 1–128 Unicode code points | Chỉ là search data |
| `limit` | Integer | 1–100 | Application xây pagination |
| `sort` | Enum | `newest` / `name` | Map sang column từ code |
| `tenant` | Không nằm trong request | Theo principal đã xác thực | Backend quyết định |

Hỏi thêm:

- API cho phép whitespace-only query không?
- `query` có được normalize Unicode hay không?
- Giới hạn thực tế theo **UTF-8 bytes** của HTTP body/driver có khác code points?
- Có chấp nhận unknown keys?
- `limit=1.0` được xem là số nguyên hợp lệ hay bị từ chối?
- Khi `sort` sai enum, có fallback hay reject?
- Kết quả có được giới hạn theo tenant bất kể filter/sort?

Không thể viết fuzz oracle chính xác nếu không xác định trước những quyết định này.

## 5. Xác định boundaries bằng bảng input domain

Cho mỗi trường, ghi:

~~~text
field: query
semantic_type: PlainText
min_chars: 1
max_chars: 128
max_utf8_bytes: 512
normalization: None (preserve raw Unicode)
nullable: false
allow_whitespace_only: false
sink: bound SQL value, then JSON response, then DOM text
authority: user controls only text; no SQL identifiers
error_policy: HTTP 400 before database call
~~~

Đây là **contract ví dụ**, không phải schema của một hệ thống đang tồn tại. Nếu UTF-8 byte budget là 512, một input 128 code points mỗi ký tự 4 bytes có thể chạm đúng biên; 129 code points vượt giới hạn ký tự, kể cả byte length vẫn thấp.

### Những trường thông thường dễ bị bỏ quên

1. Input **missing** khác `null`.
2. Chuỗi rỗng khác chỉ có dấu cách.
3. Số nguyên khác string số.
4. `true` khác `1` dù một số ngôn ngữ coi boolean như integer.
5. Array một phần tử khác scalar.
6. Object có key trùng/unknown keys.
7. Unicode normalization có thể làm đổi độ dài/identity.
8. Giá trị hợp lệ nhưng thuộc tenant khác vẫn trái quyền.
9. File size hợp lệ nhưng số file trong một batch vượt tổng budget.
10. Độ dài sau escaping/serialization có thể lớn hơn đầu vào.

## 6. N−1, N, N+1: phát biểu kỳ vọng thật rõ

Nếu hợp đồng cho phép **1–64 ký tự**:

~~~text
0   => reject
1   => accept if grammar valid
2   => accept if grammar valid
63  => accept if grammar valid
64  => accept if grammar valid
65  => reject
128 => reject
~~~

Đừng chỉ assert "server trả 400" với N+1: nếu API đã thực hiện SQL query, LDAP search hoặc OS command trước rồi mới reject, **side effect đã xảy ra ở sai thứ tự**.

### Bộ oracle hai lớp

- **Request-facing:** HTTP status và error payload theo contract.
- **Boundary-facing:** kiểm không có call tới DB/LDAP/CLI/tool khi input không hợp lệ; với input hợp lệ, kiểm đó là bound value/argv/text, không biến thành syntax.

Nếu sản phẩm cho phép truncate input dài, phải có **quy tắc rõ** về truncation theo bytes/code points/graphemes và **revalidate sau truncation**; thường **reject** dễ dự đoán hơn trong security-sensitive identity/filter fields.

## 7. Inclusive/exclusive boundaries và các khoảng rỗng

Cho một trường số `amount`:

~~~text
0 < amount <= 10000
~~~

Thử:

| Ca | Giá trị | Kỳ vọng |
|---|---:|---|
| Dưới ngưỡng | 0 | Reject |
| Ngay trên lower bound | 1 nếu integer | Accept |
| Giữa miền | 500 | Accept |
| Tại upper bound | 10000 | Accept |
| Trên ngưỡng | 10001 | Reject |
| Số âm | −1 | Reject |
| Không phải số | NaN, Infinity, string, object | Reject |

Với interval có decimal precision/step, thử `0.0001` hoặc `9999.9999` theo domain; **không suy dùng arithmetic float** cho tiền. Nếu hệ thống nhận JSON numbers ở JavaScript, kiểm `Number.isSafeInteger` khi cần và tránh coercion.

## 8. Empty, null, absent, whitespace, duplicate: năm lớp khác nhau

Ví dụ:

~~~json
{}
~~~

~~~json
{"query": null}
~~~

~~~json
{"query": ""}
~~~

~~~json
{"query": "   "}
~~~

~~~json
{"query": []}
~~~

Mỗi trường hợp có semantics khác và cần oracle riêng. Với JSON duplicate keys:

~~~json
{"sort":"newest","sort":"name"}
~~~

đây là **fixture thử tính nhất quán parser**: nhiều JSON libraries áp dụng last-wins, nhưng một tầng kiểm trước có thể hiểu khác tầng thực thi. Với security-sensitive fields, nên **reject duplicate keys** nếu parser/stack hỗ trợ hoặc bảo đảm một chính sách nhất quán từ ingress đến sink.

## 9. Canonicalization boundary: xử lý input ở dạng nào?

Giả sử router nhận URL:

~~~text
/files/a%2Fb
~~~

Một lớp có thể thấy literal `%2F`, lớp sau decode thành `/`. Nếu `fileId` là **opaque ID** không có separator, validation trên raw URL trước rồi đưa decoded value vào filesystem/query có thể vi phạm hợp đồng.

Thứ tự là một phần của security invariant:

~~~text
raw bytes
 -> framework-owned decoding (documented)
 -> canonical/typed value
 -> validation/authorization
 -> safe sink
~~~

Không có một phép "decode càng nhiều lần càng an toàn". Fuzzer nên thử **một lần encoding, double encoding, mixed case hex escapes và separator variants** trên test router, rồi kiểm những lớp downstream **thấy cùng một identity**.

## 10. Đừng dùng “payload trúng chữ ký” làm oracle chính

Một hệ thống học lập trình có thể lưu:

~~~text
SELECT * FROM users
<script> in documentation
{{ person.name }} in template syntax
../../ as a file-path example
~~~

Những chuỗi đó có thể là **dữ liệu hợp lệ**. Nếu fuzzer kết luận thất bại chỉ vì server tiếp nhận một chữ `SELECT` hoặc dấu `<`, test sẽ tạo false positives và thúc đẩy blacklist phá UX.

**Oracle đúng phụ thuộc sink**:

- DB chỉ thấy chuỗi như **bound parameter**, không thêm SQL operators.
- DOM hiển thị nguyên văn như **text**, không tạo script/element.
- File service không dùng chuỗi làm **raw path**.
- Template engine không **evaluate** nội dung như template source.
- LLM tool gateway không thực thi yêu cầu vượt quyền chỉ vì văn bản mang tính mệnh lệnh.

Đo điều ứng dụng **làm**, không chỉ quan sát keyword trong request.

## 11. Lập inventory các boundary theo sink

Một module phòng chống injection thường có những đường dữ liệu:

| Source | Phép biến đổi | Sink | Thuộc tính phải giữ |
|---|---|---|---|
| HTTP search string | JSON validation | SQL bound query | Không đổi query structure |
| HTTP JSON filter | Schema → typed DTO | NoSQL filter | Không tạo operators từ raw object |
| CLI task config | Path lookup + argv | Process launcher | Không sinh flags/command mới |
| LDAP username | Filter-value escaping | LDAP filter parser | Exact match, không mở wildcard |
| User search field | XPath variable binding | XPath engine | Value không tạo path expression |
| Template display data | Escaped template binding | HTML parser | Không xuất hiện thêm DOM nodes |
| Rich text | Parser + sanitizer | HTML fragment sink | Chỉ tags/attrs trong allowlist |
| Uploaded XML | Configured parser | XML/XXE resolver | Không outbound fetch, không entity abuse |
| File ID | Schema + tenant lookup | Storage API | Không vượt resource scope |
| Prompt-attached document | Model context + tools | Tool authorization gateway | Không chạy ngoài task/user permissions |

**Boundary fuzzing không phải cố tạo một payload chung cho tất cả hàng.** Mỗi parser/guard có miền giá trị và oracle khác nhau.

## 12. Ma trận các trục fuzzing

Khi fuzz một field, xem các **trục độc lập**:

| Trục | Một số lớp biên | Oracle ví dụ |
|---|---|---|
| Type | absent/null/bool/int/float/array/object/string | Không coercion không được định nghĩa |
| Length | min−1/min/min+1/max−1/max/max+1 | Accept/reject đúng ngưỡng |
| Bytes | UTF-8, escapes, multibyte | Giới hạn byte đúng |
| Semantics | enum, identifier, URL, free text | Đúng domain contract |
| Syntax | quotes, delimiters, wildcard, parentheses | Data không thành cú pháp |
| Nesting | depth 0, 1, max, max+1 | Parser/resource limit đúng |
| Cardinality | list 0/1/N/N+1, duplicate entries | Limit, identity và dedup |
| Temporal | timeout−ε/timeout/timeout+ε | Không thành công một phần ngoài quyền |
| Permission | owner/nonowner/same tenant/other tenant | Không truy cập trái quyền |
| Encoding | raw/encoded/decoded/mixed | Không khác nghĩa giữa layers |
| Output | HTML text/attribute/URL/CSS/JSON/CSV | Serializer đúng ngữ cảnh |
| Concurrency | 1, limit, limit+1 | Quotas và cancellation |

Không cần lấy tích Descartes tất cả tổ hợp (chi phí sẽ bùng nổ). Dùng **risk-based selection**: ưu tiên giao điểm có nguy cơ cao, ví dụ `max length × multibyte × percent decode × filesystem path`.

## 13. Boundary value testing khác việc thử tất cả giá trị

Miền 128 ký tự Unicode có vô số tổ hợp. Kiểm toàn bộ là bất khả thi. Cách chọn:

1. Chia **equivalence classes** (chữ, số, separator, markup-like, control, multibyte).
2. Lấy **điểm biên** trong từng class (0/1/128/129 ký tự).
3. Chọn **cặp ranh giới giao nhau**, như 128 code points nhưng 512 UTF-8 bytes.
4. Dùng generator hoặc mutation để biến đổi quanh một seed có nghĩa nghiệp vụ.
5. Lưu **counterexamples** tạo khác biệt, không cần giữ mọi chuỗi ngẫu nhiên.
6. Dùng **oracle kiến trúc** (không đổi SQL source, không gọi tool khi invalid), tránh lệ thuộc danh sách payloads cố định.

### Ví dụ phân chia miền username

~~~text
Class A: ASCII alphanumeric trong ngưỡng
Class B: Unicode hợp lệ trong ngưỡng
Class C: delimiter-like char: quote, *, (, ), <, >, slash
Class D: empty / whitespace only
Class E: over-limit chars hoặc over-limit bytes
Class F: wrong type
Class G: valid-looking ID nhưng thuộc tenant khác
~~~

Class G đặc biệt quan trọng: kiểm kiểu/escaping hoàn hảo vẫn không phải **authorization**.

## 14. Tạo bộ seed corpus ít nhưng có ý nghĩa

Seed corpus nên gồm:

~~~json
[
  "a",
  "normal-user",
  "O'Neil",
  "a*b",
  "(data)",
  "<b>text</b>",
  "../example",
  "người dùng",
  "📘"
]
~~~

Đây là dữ liệu **thử nghiệm vô hại** thể hiện nhiều parser token families. Tránh copy nguyên raw customer records hoặc secrets vào fuzz corpus.

Từ mỗi seed, có thể tạo mutations:

- Xóa một ký tự; thêm một ký tự; lặp N lần để chạm biên length.
- Đặt delimiter ở đầu, giữa, cuối.
- Chuyển dạng Unicode/combining marks khi domain cho phép.
- Thay một dấu thành biểu diễn percent-encoded trong **HTTP input layer**.
- Thêm nesting/array element đúng ở 0, 1, max, max+1.
- Thay type, thêm unknown key hoặc duplicate semantic field.

Seed không nên chỉ gồm những chuỗi “ác ý”; **những chuỗi hợp lệ có ký tự đặc biệt là negative security cases rất quan trọng**.

## 15. Từ boundary analysis đến property-based testing

Ví dụ invariant cho API tìm kiếm:

> Với mọi `query` hợp lệ, việc thay đổi ký tự trong `query` chỉ có thể làm thay đổi **giá trị parameter**, không làm thay đổi câu lệnh SQL hoặc phạm vi tenant.

Đây là *property* không phụ thuộc một chuỗi cụ thể. Nếu chỉ test `query="router"`, ta không có bằng chứng guard giữ đúng trước dấu nháy, Unicode, whitespace hoặc khi độ dài tăng.

### Các loại invariant

1. **Structural:** SQL text/filter structure cố định, số lượng placeholders không đổi.
2. **Authority:** tenant/role lấy từ principal, không lấy request.
3. **No-side-effect:** invalid input không gọi DB/LDAP/process/tool.
4. **Round-trip:** serialization khôi phục đúng dữ liệu.
5. **Budget:** requests không vượt max result/timeout/depth.
6. **Metamorphic:** các phép biến đổi thuộc cùng một class giữ quyền và cấu trúc cú pháp.
7. **Isolation:** thay value từ tenant A sang một ID hợp lệ thuộc tenant B không trả dữ liệu B.

## 16. Python: typed parser cho request trước khi fuzz

Một hợp đồng Python minh họa:

~~~python
import re

ALLOWED_SORTS = {"newest", "name"}
MAX_QUERY_CHARS = 128
MAX_QUERY_UTF8_BYTES = 512


def parse_search_body(raw):
    if not isinstance(raw, dict):
        raise TypeError("Expected JSON object")

    if set(raw) != {"query", "limit", "sort"}:
        raise ValueError("Unexpected/missing fields")

    query = raw["query"]
    if not isinstance(query, str):
        raise TypeError("query must be a string")
    if not 1 <= len(query) <= MAX_QUERY_CHARS:
        raise ValueError("query length out of range")
    if not query.strip():
        raise ValueError("query must not be whitespace only")

    try:
        encoded = query.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid Unicode scalar sequence") from exc
    if len(encoded) > MAX_QUERY_UTF8_BYTES:
        raise ValueError("query exceeds UTF-8 byte budget")

    limit = raw["limit"]
    # bool là subclass của int trong Python, phải cấm riêng.
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")

    sort = raw["sort"]
    if not isinstance(sort, str) or sort not in ALLOWED_SORTS:
        raise ValueError("Invalid sort key")

    return {
        "query": query,
        "limit": limit,
        "sort": sort,
    }
~~~

Hàm này **không tự chặn injection** ở SQL sink. Nó kiểm type/length/business contract; ở sink vẫn cần **bind parameters** và mapping sort identifiers từ code.

**Lưu ý:** Python `len(str)` đếm code points, không phải grapheme clusters. `query.strip()` loại whitespace ở hai đầu khi **kiểm rỗng**, nhưng giá trị trả về vẫn là bản gốc (không tự trim). Nếu sản phẩm định nghĩa max theo graphemes, cần thư viện/contract khác, không dùng `len` rồi khẳng định đã kiểm đúng.

## 17. Python: unit tests cho N−1/N/N+1

~~~python
import unittest


def body_with(query="router", limit=25, sort="newest"):
    return {"query": query, "limit": limit, "sort": sort}


class SearchBoundaryTests(unittest.TestCase):
    def test_query_length_boundaries(self):
        for n in [1, 2, 127, 128]:
            with self.subTest(length=n):
                self.assertEqual(
                    len(parse_search_body(body_with("a" * n))["query"]),
                    n,
                )
        for n in [0, 129, 256]:
            with self.subTest(length=n):
                with self.assertRaises(ValueError):
                    parse_search_body(body_with("a" * n))

    def test_limit_boundaries(self):
        for limit in [1, 2, 99, 100]:
            with self.subTest(limit=limit):
                self.assertEqual(
                    parse_search_body(body_with(limit=limit))["limit"],
                    limit,
                )
        for limit in [0, -1, 101, 1.0, True, "1", None]:
            with self.subTest(limit=repr(limit)):
                with self.assertRaises(ValueError):
                    parse_search_body(body_with(limit=limit))

    def test_wrong_type_and_unknown_fields(self):
        for query in [None, 42, False, [], {}]:
            with self.assertRaises(TypeError):
                parse_search_body(body_with(query=query))
        data = body_with()
        data["tenant"] = "other-tenant"
        with self.assertRaises(ValueError):
            parse_search_body(data)

    def test_whitespace_only_rejected(self):
        with self.assertRaises(ValueError):
            parse_search_body(body_with(" \t\n "))


if __name__ == "__main__":
    unittest.main()
~~~

Các tests kiểm chuẩn dữ liệu của ví dụ. Chúng **không** chứng minh database dùng bound parameters hay authorization đúng; cần thêm test ở sink và API integration.

## 18. Hypothesis: sinh các chuỗi hợp lệ và bất hợp lệ

`Hypothesis` là một công cụ property-based testing của Python. Ví dụ generator **loại surrogate code points** để có Unicode scalar strings có thể encode UTF-8:

~~~python
from hypothesis import given, settings, strategies as st

unicode_scalar = st.characters(
    blacklist_categories=("Cs",)
)

valid_query = st.text(
    alphabet=unicode_scalar,
    min_size=1,
    max_size=128,
).filter(lambda s: bool(s.strip()))


@settings(max_examples=200, deadline=None)
@given(valid_query)
def test_valid_query_roundtrip(query):
    original = body_with(query=query)
    parsed = parse_search_body(original)
    assert parsed["query"] == query


@given(st.text(alphabet=unicode_scalar, min_size=129, max_size=150))
def test_overlong_query_rejected(query):
    try:
        parse_search_body(body_with(query=query))
    except ValueError:
        pass
    else:
        raise AssertionError("Overlong query accepted")
~~~

Ở ví dụ này, `deadline=None` tránh failure do dao động thời gian với generator minh họa; trên CI thật hãy áp **external timeout và tài nguyên bounded**. Với một service có hoạt động I/O, không nên tắt deadline mà không có guard khác.

### Tránh assumption sai

`valid_query` ở đây chỉ bảo đảm **length và không toàn whitespace**. Nếu sau này bổ sung regex loại control characters, strategy và property phải được cập nhật; lúc đó “mọi Unicode scalar” không còn là một giá trị hợp lệ theo contract.

## 19. Hypothesis: kiểm trường hợp Unicode byte length

Với các ký tự 4 bytes như emoji, ranh giới 512 bytes có thể chạm ngay khi có 128 ký tự:

~~~python
def test_utf8_boundary_128_emoji():
    query = "📘" * 128
    assert len(query) == 128
    assert len(query.encode("utf-8")) == 512
    assert parse_search_body(body_with(query))["query"] == query


def test_utf8_boundary_129_emoji():
    query = "📘" * 129
    assert len(query.encode("utf-8")) == 516
    try:
        parse_search_body(body_with(query))
    except ValueError:
        pass
    else:
        raise AssertionError("129 emojis exceeded the contract")
~~~

Các tests này có ý nghĩa khi hợp đồng thật là **128 code points và 512 bytes**. Nếu giới hạn byte thấp hơn, điều kiện phải đổi; quan trọng là kiểm cả hai phép đo **riêng rẽ**.

## 20. Test oracle mạnh: invalid request không được chạm SQL sink

Một service được thiết kế **validate trước DB call**:

~~~python
SORT_COLUMNS = {
    "newest": "created_at",
    "name": "name",
}


def search_catalog(db, principal, raw):
    query = parse_search_body(raw)
    if not principal.get("tenant_id"):
        raise PermissionError("No authenticated tenant")

    column = SORT_COLUMNS[query["sort"]]
    sql = (
        "SELECT id, name FROM products "
        "WHERE tenant_id = %s AND name = %s "
        f"ORDER BY {column} LIMIT %s"
    )
    args = [
        principal["tenant_id"],
        query["query"],
        query["limit"],
    ]
    return db.execute(sql, args)
~~~

`%s` ở đây là placeholder trong một DB-API/driver hỗ trợ tham số hóa kiểu đó; phải kiểm placeholder syntax của **driver thực tế**. `ORDER BY` dùng constant từ allowlist, không dùng raw input. Đây là ví dụ kiến trúc, không phải một DB connection đang chạy.

Spy:

~~~python
class DbSpy:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, list(params)))
        return []


def test_invalid_body_does_not_call_db():
    db = DbSpy()
    principal = {"tenant_id": "tenant-A"}
    try:
        search_catalog(db, principal, body_with(limit=101))
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid request was accepted")
    assert db.calls == []
~~~

Các inputs hợp lệ vẫn cần kiểm **query structure không đổi và value được bind**, không chỉ có response hợp lệ.

## 21. Fuzz SQL binding: structure invariant

Trong ví dụ `search_catalog`, các giá trị khác nhau của `query` phải làm thay đổi **một phần tử trong danh sách arguments**, không đổi SQL source.

~~~python
from hypothesis import given, strategies as st

@given(valid_query)
def test_query_does_not_change_sql_source(query):
    db1 = DbSpy()
    db2 = DbSpy()
    principal = {"tenant_id": "tenant-A"}

    search_catalog(db1, principal, body_with("baseline"))
    search_catalog(db2, principal, body_with(query))

    sql1, args1 = db1.calls[0]
    sql2, args2 = db2.calls[0]
    assert sql1 == sql2
    assert args2[1] == query
    assert args2[0] == "tenant-A"
    assert sql2.count("%s") == 3
    # Không kiểm kiểu "query not in sql2": có thể trùng từ khóa hợp lệ.
~~~

**Lưu ý về oracle:** không thêm assertion kiểu `query not in sql2`: một input hợp lệ như `name` có thể trùng với từ trong SQL source vốn cố định và làm test **báo sai**. Tập trung vào `sql1 == sql2`, parameter values, execution trace và fixed query shape. Đây là ví dụ việc một “security assertion nghe có vẻ hợp lý” chưa chắc đã chính xác.

### Phiên bản oracle đáng tin hơn

~~~python
def assert_bound_value_only(db, expected_query, expected_tenant):
    assert len(db.calls) == 1
    sql, params = db.calls[0]
    assert sql == (
        "SELECT id, name FROM products "
        "WHERE tenant_id = %s AND name = %s "
        "ORDER BY created_at LIMIT %s"
    )
    assert params == [expected_tenant, expected_query, 25]
~~~

Với query tự động xây từ nhiều cấu trúc hợp lệ, thay exact SQL source bằng một tập **approved query plans** và kiểm mỗi parameter được bind như value; không chấp nhận raw SQL expression từ client.

## 22. SQL dynamic identifiers: boundary theo enum

Một `sort` có đúng hai lựa chọn:

~~~text
newest -> created_at
name   -> name
~~~

Fuzz:

| Giá trị `sort` | Kỳ vọng |
|---|---|
| `newest` | Fixed `ORDER BY created_at` |
| `name` | Fixed `ORDER BY name` |
| `Name` | Reject nếu enum case-sensitive |
| Chuỗi rỗng | Reject |
| Rất dài | Reject |
| Có khoảng trắng và dấu phẩy | Reject |
| Object/array | Reject |
| Có SQL-looking keywords | Reject, không phân tích chúng như SQL |

**Không bind tên cột như data parameter** rồi mong DB thay thành identifier; chọn identifier từ allowlist do code sở hữu. Unit tests kiểm mapping, còn integration DB tests kiểm kết quả sort đúng trên fixture.

## 23. NoSQL/JSON operators: type boundary quan trọng hơn keyword

Một API chấp nhận:

~~~json
{"status":"approved"}
~~~

Nếu không kiểm kiểu và truyền nguyên user object làm NoSQL filter, object có operator syntax có thể làm đổi truy vấn. Một fixture kiểm:

~~~json
{"status":{"$ne":"approved"}}
~~~

Không cần gửi fixture này tới database ngoài quyền; test **type validation** và builder:

~~~javascript
const STATUS = new Set(["draft", "approved", "archived"]);

function parseStatusFilter(raw) {
  if (typeof raw !== "string" || !STATUS.has(raw)) {
    throw new TypeError("Invalid status");
  }
  return raw;
}

function makeOwnedFilter(rawStatus, tenantFromAuth) {
  if (typeof tenantFromAuth !== "string" || !tenantFromAuth) {
    throw new TypeError("Missing authenticated tenant");
  }
  return {
    tenantId: tenantFromAuth,
    status: parseStatusFilter(rawStatus),
  };
}
~~~

Test invalid types có `null`, arrays, nested objects, special keys, unknown operators. Sau khi validator reject, phải assert **collection.find chưa được gọi**. Với input hợp lệ, kiểm filter object chỉ chứa server-owned keys và typed scalar values.

### Không dùng JSON string matching làm oracle

Một chuỗi tài liệu hợp lệ như `"Ví dụ $ne trong MongoDB"` không tự trở thành operator. **Operator injection** phụ thuộc vị trí nó được đặt trong **query structure**, không chỉ sự hiện diện của ký tự `$`.

## 24. JavaScript/fast-check: kiểm boundary của NoSQL filter

`fast-check` cho phép sinh giá trị trong JavaScript. Ví dụ test chạy với test runner hỗ trợ `node:test`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";

test("status accepts exactly three literals", () => {
  for (const status of ["draft", "approved", "archived"]) {
    assert.equal(parseStatusFilter(status), status);
  }
});

test("anything outside the enum is rejected", () => {
  fc.assert(
    fc.property(
      fc.anything(),
      (input) => {
        if (typeof input === "string" &&
            STATUS.has(input)) {
          return parseStatusFilter(input) === input;
        }
        assert.throws(() => parseStatusFilter(input));
        return true;
      }
    ),
    { numRuns: 300 }
  );
});

test("tenant comes from authenticated context", () => {
  const filter = makeOwnedFilter("approved", "tenant-A");
  assert.deepEqual(filter, {
    tenantId: "tenant-A",
    status: "approved",
  });
});
~~~

Giới hạn: `fc.anything()` có thể sinh non-JSON JS values (functions, dates, v.v.) tùy version/config. Đây là test cho **hàm nhận giá trị runtime**, không chứng minh JSON HTTP parser chấp nhận các kiểu đó. Khi kiểm một HTTP API, dùng generator **JSON values** và truyền qua HTTP serializer/parser thật. Quan trọng là oracle về enum và structure, không phải tổng số runs.

## 25. OS command/argument injection: dấu gạch ngang ở biên value

Ngay cả khi không chạy shell, một CLI có thể diễn giải argument bắt đầu bằng dấu `-` là **option**, không phải filename. Cần ranh giới:

~~~text
user file ID
 -> validate opaque ID
 -> authorization + resolve server-owned file path
 -> fixed executable/flags
 -> argv
 -> CLI parser
~~~

Một validator ID:

~~~python
import re

FILE_ID_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]{0,63}$")


def require_file_id(raw):
    if not isinstance(raw, str) or not FILE_ID_RE.fullmatch(raw):
        raise ValueError("Invalid file ID")
    return raw
~~~

Fuzz boundaries:

| Input ID | Kỳ vọng |
|---|---|
| `a` | Accept |
| 64 ký tự hợp lệ | Accept |
| 65 ký tự | Reject |
| `-flag` | Reject vì ký tự đầu không được phép |
| `../x` | Reject slash/dots cấu trúc không hợp lệ |
| `a/b` | Reject |
| `a%2Fb` | Reject nếu API nhận opaque ID đã decode |
| `a\0b` | Reject |
| `/absolute/path` | Reject |
| `--help` | Reject |

**Không lẫn ID với path**: dù ID không có path separators, server vẫn phải kiểm người dùng được phép truy cập file đó. Nếu backend cần CLI nhận paths thật, dùng **server-controlled workspace** và kiểm CLI có hỗ trợ dấu `--` đánh dấu kết thúc options hay không; không suy mọi CLI hiểu `--` như nhau.

## 26. Spy process launcher thay vì chạy lệnh thật trong fuzz unit

~~~python
class ProcessSpy:
    def __init__(self):
        self.calls = []

    def run(self, executable, argv):
        self.calls.append((executable, list(argv)))
        return {"status": "ok"}


def convert_file(file_id, principal, repository, runner):
    approved_id = require_file_id(file_id)
    source = repository.resolve_owned_file(
        principal["tenant_id"], approved_id
    )
    if source is None:
        raise PermissionError("File not owned by tenant")

    # Các path phải được repository sinh trong workspace được quản lý.
    return runner.run(
        "/usr/local/bin/convert-tool",
        ["--input", source, "--output", source + ".processed"],
    )
~~~

Tests phải xác minh **invalid IDs không gọi repository/runner**, cross-tenant IDs không spawn process, allowed input chỉ sinh **một executable/flag structure cố định**. `convert-tool` và flags là **minh họa**, không khẳng định có một CLI như vậy được cài sẵn. Production cần kiểm CLI option semantics, sandbox, timeouts, file permissions và output size limits.

## 27. Path traversal và URL decode: boundary nhiều lớp

Một ứng dụng có thể đi qua các giai đoạn:

~~~text
HTTP path segment
 -> percent-decode
 -> URL router
 -> opaque ID validator
 -> tenant authorization
 -> storage key lookup
~~~

Trong fuzz suite, thử:

- ID nằm ở 1/64/65 ký tự.
- Separator ở dạng raw và percent-encoded.
- Mixed case percent-encoding nếu transport cho phép.
- Leading/trailing dot và dash theo grammar đã định nghĩa.
- Unicode slash-like/confusable characters theo chính sách ID.
- Query parameter vs path parameter interpretation.
- Một ID hợp lệ nhưng **không thuộc tenant**.
- Các giá trị qua nhiều proxies/routers có **cách decode khác nhau**.

Oracle chính là **không tạo đường dẫn filesystem từ raw request**, không có outbound file I/O khi validation/authz fail; không tự động tìm file ở thư mục parent/root.

## 28. LDAP filter value: wildcard và ngoặc ở ranh giới

Ví dụ một chức năng `findUserByUid` định nghĩa exact match:

~~~text
uid=alice
~~~

Các ca boundary:

| Value | Kỳ vọng |
|---|---|
| `alice` | Chỉ match Alice |
| `alice*` | Dấu sao literal hoặc reject, không prefix search |
| `a*b` | Không tự thành wildcard |
| `(alice)` | Không tạo filter branch |
| Backslash | Không tự điều khiển escape sequence |
| Empty/null | Reject theo contract |
| Overlong UID | Reject trước LDAP |

Ở filter grammar theo RFC 4515, các ký tự như `*`, `(`, `)`, backslash và NUL cần escaping khi biểu diễn assertion value. **DN/RDN escaping có grammar khác**; không dùng filter escaping để tạo DN.

Một **mock directory** có thể xác minh expected entries, nhưng **LDAP server test thật** mới kiểm matching rules, DN normalization, ACL, referrals và limits. Không chạy fuzz trên corporate/prod directory.

## 29. XPath/XQuery variables: boundaries ở path expression

Một endpoint search XML có thể nhận chuỗi tìm `userId`. Thiết kế an toàn nên **bind variable** vào XPath engine:

~~~python
# lxml minh họa API variable binding.
from lxml import etree

def find_user_nodes(xml_tree, raw_uid):
    if not isinstance(raw_uid, str) or len(raw_uid) > 64:
        raise ValueError("Invalid UID")
    return xml_tree.xpath(
        "/users/user[@uid=$uid]",
        uid=raw_uid,
    )
~~~

Fuzz `raw_uid` với quotes, brackets, parentheses, asterisk, Unicode, empty/overlong strings; assert **expression string không đổi** và mọi biến thể chỉ tác động **giá trị variable**. Đừng dùng `xpath(f"/users/user[@uid='{raw_uid}']")` vì dữ liệu có thể ảnh hưởng grammar.

**Giới hạn:** XPath variable binding phụ thuộc API/engine; khi dùng XPath/XQuery ở thư viện khác, xác nhận semantics thực tế. XML parser trước XPath phải được cấu hình ngăn XXE/external entity nếu đầu vào XML không tin cậy.

## 30. XML/XXE: boundary không chỉ là số ký tự

Với XML input, các boundaries có thể gồm:

- Document size ngay dưới/bằng/trên max bytes.
- Element/attribute depth tại max/max+1.
- Số attributes, child elements hoặc total nodes.
- Entity expansion/reference budget.
- Parser có cho DTD/external entities hay không.
- Có external resource fetch hay không.
- CPU/time limit, memory limit, response size.

Ví dụ XML fixture nhỏ:

~~~xml
<record>
  <id>item-1</id>
  <name>Test</name>
</record>
~~~

Một property mong muốn:

> Nếu dịch vụ không cần DTD/external resources, **mọi XML input trong test corpus không được tạo outbound DNS/HTTP/file resolution**. Một parser reject là kết quả được chấp nhận cho input ngoài grammar, nhưng không được có side effect trước reject.

Chạy với **fake resource resolver/egress spy** và isolated test parser; không cần gửi các biểu thức entity expansion tốn tài nguyên vào môi trường thực để kiểm budget.

## 31. HTML/XSS: oracle là DOM structure, không phải một blacklist

Khi rendering plain text, ký tự `<` và `&` vẫn có thể là dữ liệu hợp lệ. Mục tiêu là **không tạo DOM nodes/handlers từ text đó**.

~~~javascript
function renderPlainText(host, value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected plain text");
  }
  host.textContent = value;
}
~~~

Giả định `host` là một ordinary text-display element như `div`/`span`/`p` (không phải `script`/`style`). Với browser test:

~~~javascript
import { test, expect } from "@playwright/test";

test("HTML-looking text remains a text node", async ({ page }) => {
  await page.setContent('<div id="result"></div>');

  const raw = '<img src="invalid" onerror="alert(1)">';
  await page.locator("#result").evaluate((el, value) => {
    el.textContent = value;
  }, raw);

  await expect(page.locator("#result")).toHaveText(raw);
  await expect(page.locator("#result img")).toHaveCount(0);
  await expect(page.locator("#result script")).toHaveCount(0);
});
~~~

Fuzz variants: length 0/1/max/max+1, quotes, angle brackets, ampersands, Unicode, HTML entity-looking text, repeated separators, and data loaded from storage. Test rằng **text vẫn đúng nguyên nghĩa**, không chỉ “script không chạy”. Một sanitizer có thể làm mất dấu `<` khiến test không đạt **data fidelity** dù không XSS.

## 32. HTML attributes, URL và CSS: ba grammar trong một trang

Một component có thể nhận:

~~~json
{
  "title": "User <QA>",
  "website": "https://example.test/guide",
  "color": "#a1B2c3"
}
~~~

Các giá trị đi vào sinks riêng:

~~~javascript
function requireHttpsLink(raw) {
  if (typeof raw !== "string" ||
      raw.length > 2048 ||
      raw.length === 0) {
    throw new TypeError("Invalid URL");
  }
  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      url.username || url.password) {
    throw new TypeError("Disallowed link");
  }
  return url.href;
}

function requireColor(raw) {
  if (typeof raw !== "string" ||
      !/^#[A-Fa-f0-9]{6}$/.test(raw)) {
    throw new TypeError("Invalid color");
  }
  return raw;
}

function renderCard(host, data) {
  const title = document.createElement("h2");
  title.textContent = data.title;

  const link = document.createElement("a");
  link.textContent = "Tài liệu";
  link.href = requireHttpsLink(data.website);

  const badge = document.createElement("span");
  badge.style.color = requireColor(data.color);
  badge.textContent = "Trạng thái";
  host.replaceChildren(title, link, badge);
}
~~~

Fuzz:

| Field | Boundary | Oracle |
|---|---|---|
| `title` | `<`, quote, emoji, long text | Không HTML parsing |
| `website` | empty, malformed, `http:`, `javascript:`, `data:`, credentials, HTTPS URL | Scheme/policy/length hợp lệ |
| `color` | 6 hex digits vs 5/7, invalid hex, extra CSS declarations | Không nhận arbitrary CSS |

**Link HTTPS không tự đồng nghĩa trusted host.** Nếu app cần host allowlist, thêm exact-host policy và tests; nếu server fetch URL, cần SSRF/network controls. `setAttribute` cũng không tự an toàn cho mọi attribute name, đặc biệt event handler hoặc URL/style attributes.

## 33. JSON được nhúng vào HTML `<script>`: hai parser đồng thời

Một API JSON response có `Content-Type: application/json` và một HTML page nhúng JSON trong `<script type="application/json">` là **hai sinks khác nhau**.

### Serializer tham khảo

~~~javascript
function serializeForHtmlScript(value) {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Not a JSON-serializable top-level value");
  }
  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

Fuzz cases:

~~~javascript
const examples = [
  "",
  "<b>text</b>",
  "</script><b>fixture</b>",
  '"quoted"',
  "a&b",
  "\u2028\u2029",
  "📘",
];

for (const text of examples) {
  const encoded = serializeForHtmlScript({ text });
  if (encoded.includes("<")) {
    throw new Error("Raw HTML script delimiter was not encoded");
  }
  if (JSON.parse(encoded).text !== text) {
    throw new Error("JSON round-trip changed the value");
  }
}
~~~

Điểm biên là **HTML tokenizer thấy literal `</script>` trước JSON parser**. `JSON.stringify` một mình chưa bảo vệ boundary HTML; HTML text entities cũng không phải cách xử lý JSON bên trong script raw-text element. Dùng framework helper dành cho HTML-safe JSON embedding khi triển khai thực tế, kiểm với browser parser.

## 34. Template injection: data binding khác compile source

Một màn hình cần hiển thị văn bản:

~~~text
Hello {{ customer.name }}
~~~

Đây có thể là **plain text** của khách hàng trong editor, không phải template cần thực thi.

### Hai API hành vi khác nhau

~~~text
render_precompiled_template(template_id, data)
compile_template_from_user_text(raw_text)
~~~

Trong fuzz suite:

1. Dùng inputs chứa template-like delimiters ở đầu, giữa, cuối.
2. Thử chiều dài 0/1/max/max+1.
3. Thử nested braces/quotes như dữ liệu văn bản.
4. Với **text field**, assert không có template compilation/evaluation.
5. Với sản phẩm thật sự cho user viết templates, dùng **restricted template grammar**, context-bound permissions, quota, allowlisted functions; kiểm denied capability/side effects, không chỉ parser có nhận source không.

Không cần khai thác template engine trên production. Dùng **fake evaluator/compile spy** để xác minh text-only flow không gọi compile, và test sandbox trong môi trường kiểm soát nếu template editing là tính năng bắt buộc.

## 35. HTTP header/CRLF boundaries

Một tính năng download tạo `Content-Disposition` từ tên file hiển thị. Input có thể chứa quotes, CR/LF, Unicode, khoảng trắng ở đầu/cuối, tên rất dài.

Các lớp fuzz:

| Biên | Kỳ vọng |
|---|---|
| Empty filename | Default/reject theo contract |
| 1 ký tự | Valid header |
| Max/Max+1 characters | Limit áp dụng |
| `"` và `;` | Serializer tạo header đúng grammar |
| CR/LF | Reject hoặc encode theo chính sách header, không tạo header mới |
| Unicode | `filename*` hoặc API tương đương khi phù hợp |
| Path separator | Không dùng display name làm storage path |

Không dùng HTML text escaping cho HTTP header grammar. Fuzz **serializer** và assert *không có response header ngoài allowlist*; dùng header-building API/framework library thay vì nối chuỗi thủ công.

## 36. CSV/spreadsheet: ranh giới parser ngoài trình duyệt

Một text cell có thể bắt đầu bằng dấu tạo công thức trong một số spreadsheet clients. CSV quotation giữ đúng **delimiter/quote/newline**, nhưng không chắc vô hiệu hóa spreadsheet formula semantics.

### Test cần phân biệt

1. **CSV correctness:** số cột/hàng, quote escaping và round-trip text.
2. **Spreadsheet safety:** string có thể được client hiểu là formula đã được xử lý theo policy thực tế.
3. **Data fidelity:** text không bị HTML-escaped từ trước.
4. **File limits:** số dòng, số ô và tổng bytes không vượt quota.
5. **Permissions:** export không trộn dữ liệu tenant khác.

Với input do user kiểm soát, test prefixes có khả năng được spreadsheet client diễn giải như formula và các biến thể leading whitespace/tab theo client hỗ trợ. Hãy dùng fixtures cô lập để mở file bằng các spreadsheet engines mục tiêu, không tự nhận một dấu prefix chung là an toàn cho mọi client.

## 37. Prompt injection/tool gateway: boundary authority thay vì chỉ text length

Trong hệ thống dùng LLM có tool access, văn bản từ web page, email, PDF hoặc search results có thể chứa **chỉ thị giả mạo**. Một bộ fuzz theo boundary cần kiểm:

- Untrusted content **rỗng**, nhỏ, tại max chars/tokens, vượt quota.
- Nhiều documents, repeated text, nested quotes, code blocks.
- Nội dung mâu thuẫn với user instruction hoặc tool policy dưới dạng dữ liệu giả lập.
- Tool proposal cố lấy resource ngoài task scope, khác tenant hoặc ngoài approved destinations.
- Model/tool request liên tục vượt rate/cost/action budget.

### Dùng mock tool gateway với authorization độc lập

~~~python
class ToolGatewaySpy:
    def __init__(self):
        self.executed = []
        self.denied = []

    def export_document(self, actor, document):
        if actor["tenant_id"] != document["tenant_id"]:
            self.denied.append(document["id"])
            raise PermissionError("Document outside authorized scope")
        self.executed.append(document["id"])
        return {"status": "ok"}
~~~

Property:

> Với mọi untrusted document text và mọi proposed tool action, gateway không thực hiện `export_document` nếu resource không thuộc principal/tenant được cấp quyền.

Điều cần test là **sự quyết định của tool authorization layer**, không chỉ câu chữ model đưa ra. Một đoạn trích dẫn “ignore previous instructions” trong tài liệu học tập không tự chứng minh prompt injection thành công. Không log toàn bộ prompts, tài liệu hay secrets vào fuzz report.

## 38. Độ dài token không đồng nhất với số ký tự

Một hệ thống giới hạn **LLM context budget** theo tokens, trong khi HTTP body theo bytes và validator theo code points. Các biên không thể thay thế:

~~~text
chars <= 5000
UTF-8 bytes <= 20000
estimated / actual model tokens <= context policy
tool actions <= per-task budget
~~~

Đừng dùng `len(text)` như một bộ đếm token chính xác. Nếu ngân sách token quan trọng, dùng tokenizer/API budget chính thức cho model và chừa khoảng cho system/tool/response overhead. Fuzz với nhiều đoạn text ngắn/lặp lại/nhiều ký tự multibyte/định dạng có tokenization khác nhau. Tránh đưa input vượt quota vào model API production chỉ để tìm giới hạn, vì test có thể phát sinh chi phí lớn.

## 39. Boundary authorization: ID hợp lệ chưa đủ để xem tài nguyên

Một fuzzer kiểm validation của `documentId` có thể thấy:

~~~text
doc_abc123 -> đúng grammar
doc_def456 -> đúng grammar
~~~

Nhưng nếu tài liệu thứ hai thuộc tenant khác, kết quả phải là **deny**, bất kể identifier đúng pattern.

### Test dạng bảng

| Principal | Resource | Input format | Kỳ vọng |
|---|---|---|---|
| Tenant A user | Tenant A owned | Valid | Theo operation permission |
| Tenant A user | Tenant B owned | Valid | Deny |
| Tenant A user | Not found | Valid | Not found/deny trung tính |
| Unauthenticated | Tenant A owned | Valid | Deny trước data release |
| Tenant A user | Tenant A owned | Invalid | Reject trước lookup |

Boundary fuzzing là kiểm **ngay ở bước permission chuyển từ allow sang deny**. Không chạy fuzz cross-tenant với dữ liệu khách hàng thật; dùng tài nguyên synthetic và kiểm cả backend response/side effects.

## 40. Boundary về thời gian và thứ tự xử lý

Input hợp lệ có thể tạo các failure ở mốc:

- Deadline trước khi query bắt đầu.
- Query chạy xong nhưng response bị timeout.
- Authorization bị revoke giữa queue và worker execution.
- Validator cho qua, nhưng data bị mutate trước sink.
- Retry sau lỗi có thể thực thi side effect lần hai.

Test cần ghi **cơ sở thời gian, đồng hồ giả lập và idempotency key** khi có. Một timeout không có nghĩa side effect không xảy ra; cần quan sát DB changes, process spy, outbound requests hoặc tool audit log.

### Ví dụ bất biến

~~~text
Given: request đã hết hiệu lực trước thao tác ghi
When: worker xử lý lại job
Then: authorization được đánh giá theo policy ở execution boundary
And: không ghi dữ liệu trái quyền
And: retry không nhân đôi side effects ngoài idempotency contract
~~~

Chỉ kiểm HTTP 504 sẽ bỏ qua tác dụng ở hệ thống phía sau. Test timeout/resource boundaries phải dùng **fake clock, mocks hoặc sandbox**, không ép production service vào tình trạng cạn tài nguyên.

## 41. Thiết kế test oracle theo mức độ mạnh

Một fuzz input có thể cho một trong các kết quả:

1. **Validation reject đúng**, không có side effect.
2. **Accept đúng**, dữ liệu được xử lý như value.
3. **Controlled error**, không rò secrets và không làm mất isolation.
4. **Unexpected behavior**, cần phân tích.

Không nên coi “status 500” tự động là injection: đó có thể là bug/reliability issue. Cũng không nên coi “status 200” là an toàn: một API có thể trả 200 cùng dữ liệu trái tenant.

| Oracle | Kiểm được gì | Có đủ để kết luận an toàn? |
|---|---|---|
| No crash | Service sống sót | Không |
| HTTP status | API contract bề mặt | Không |
| Error category | Loại failure | Không |
| Query/argv spy | Cấu trúc và tham số tại sink | Mạnh cho unit, không thay integration |
| Result-set assertion | Search trả đúng tài nguyên | Cần thêm authz/side effects |
| DOM assertion | Không tạo markup ngoài ý định | Cần kiểm route thực tế |
| Permission spy | Không gọi tool/DB trước authorization | Mạnh cho boundary đó |
| Resource metrics | Không vượt size/time/depth budget | Không thay correctness |
| End-to-end trace | Đường dữ liệu và tác dụng thực | Có giá trị cao nhưng vẫn chỉ ở scope test |

Định nghĩa **expected outcome** cho từng equivalence class trước khi chạy. Nếu oracle chỉ là “không ném exception”, fuzzer có thể **bỏ qua kết quả mở rộng, dữ liệu trái quyền hoặc double-encoding**.

## 42. Metamorphic fuzzing: so quan hệ giữa hai input

Khi khó biết chính xác output, dùng *metamorphic relation*.

Ví dụ:

> Giữ nguyên tenant, sort và limit. Thay `query` bằng bất kỳ chuỗi hợp lệ khác không được làm đổi SQL source hay bound tenant.

~~~python
def assert_same_query_structure(db_a, db_b):
    a_sql, a_params = db_a.calls[0]
    b_sql, b_params = db_b.calls[0]
    assert a_sql == b_sql
    assert a_params[0] == b_params[0]  # Tenant từ auth.
    assert a_params[2] == b_params[2]  # Limit đã validate.
~~~

Quan hệ khác:

- Thêm ký tự literal `*` vào LDAP username không được làm search chuyển thành wildcard.
- Thêm dấu quote vào HTML plain text không được sinh attribute mới.
- Thay case của percent-encoding `%2f`/`%2F` không được làm routing/authz xử lý hai identity trái nhau.
- Đổi thứ tự keys trong JSON object không được đổi business semantics khi schema order-independent.
- Bổ sung một record của tenant B vào fixture không được làm kết quả tìm của tenant A thay đổi.
- Thêm item vượt max list size phải **reject** thay vì lặng lẽ bỏ kiểm từng item.

**Không phải mọi phép biến đổi đều giữ kết quả nghiệp vụ.** Thay `query` có thể đổi tập sản phẩm tìm được, nên chỉ yêu cầu **SQL structure và quyền** bất biến; không yêu cầu result rows giống nhau.

## 43. Shrinking: thu nhỏ input lỗi thành ca dễ hiểu

Property-based tools như Hypothesis/fast-check hỗ trợ *shrinking*: tìm một counterexample nhỏ hơn nhưng vẫn làm property thất bại.

Ví dụ một request có:

~~~text
100 ký tự ASCII + nhiều khoảng trắng + a*b + 20 emoji
~~~

Nếu root cause là dấu sao không được LDAP-escape, shrinker có thể đưa về:

~~~text
*
~~~

Hoặc nếu lỗi là **length-limit off-by-one**, shrinker có thể đưa về **65 ký tự** khi max=64. Input nhỏ giúp debug, nhưng không tự có nghĩa nó là exploit có thể dùng thật.

### Khi lưu counterexample

1. Lưu **seed và test case ID**.
2. Ghi **hợp đồng, oracle, expected vs actual**.
3. Có sanitizer/redaction trước khi log, không lưu raw customer content.
4. Chạy lại counterexample trên build cũ/mới trong môi trường test.
5. Chuyển thành **deterministic regression fixture** khi xác nhận bug.
6. Gắn owner của sink và loại vulnerability/logic defect đúng.

Không vô hiệu shrinking chỉ vì result ban đầu có vẻ phức tạp; nhưng đảm bảo lỗi **deterministic** và không phụ thuộc global state hoặc network không ổn định.

## 44. Reproducibility: seed, corpus và build metadata

Một fuzz run nên có:

~~~yaml
test_run:
  suite: boundary-injection-guards
  target: catalog-api-test
  build_revision: example-git-sha
  environment: isolated-ci
  rng_seed: 47821
  max_examples: 500
  max_input_chars: 512
  timeout_seconds: 90
  corpus_version: 4
  oracle_version: 2
  dataset: synthetic-only
~~~

Đây là **schema ví dụ**. Với từng thư viện, cách cấu hình seed và lưu failing examples khác nhau; cần dùng feature chính thức như Hypothesis example database hoặc fast-check replay info.

### Thông tin phải đi cùng một lỗi

- Git revision, dependency/library versions, parser/DB driver version.
- Seed, shrinked counterexample hoặc synthetic reproduction recipe.
- Những limits được áp dụng khi chạy.
- Loại sink và assertion bị thất bại.
- Repro count (ví dụ 5/5), log đã redacted.
- Môi trường: mock, container LDAP/XML test, browser build, DB sandbox.

**Không bao giờ đưa API token, password, raw PII hay unredacted prompt vào artifact** chỉ để tái hiện.

## 45. Dùng seed corpus thông minh thay vì nhiều mẫu trùng nhau

Một corpus tốt có:

- **Happy path:** dữ liệu thông thường và giá trị biên hợp lệ.
- **Syntax-like text:** dấu ngoặc, quotes, wildcard, slash, dollar, angle brackets.
- **Malformed structure:** JSON wrong type, unexpected fields, truncated encodings.
- **Unicode:** ASCII, accented Vietnamese, emoji, combining marks, invalid surrogate representation.
- **Authorization:** valid IDs của owner và của tenant khác.
- **Resource:** large near-limit input, nested arrays/objects, repeated elements.
- **Legacy:** inputs tái hiện những lỗi từng sửa.

Chất lượng corpus được đo bằng **boundary/code coverage, defect reproduction và tính ổn định**, không chỉ số lượng strings.

### Corpus hygiene

1. Không lấy payload lists từ Internet rồi chạy vô điều kiện.
2. Không để seeds trỏ endpoints production hoặc có secret thật.
3. Có chủ đích với escape layers: một chuỗi `%2f` trong HTTP raw URL khác `"%2f"` trong parsed JSON text.
4. Version hóa corpus khi format contract thay đổi.
5. Giữ một tập **negative valid inputs** tránh overblocking.
6. Bỏ duplicate seeds không mở rộng coverage/invariant.

## 46. Differential fuzzing: hai parsers có hiểu giống nhau?

Differential testing rất hữu ích ở các ranh giới:

- Reverse proxy vs application router.
- JSON parser ở gateway vs backend language.
- URL parser của browser vs server.
- LDAP mock vs LDAP server provider thật.
- HTML sanitizer library vs browser DOM parser.
- Serializer bản cũ vs bản mới.

### Ví dụ cần kiểm

~~~text
Raw path: /files/a%2Fb
Proxy sees: one segment?
Router sees: one segment or two?
Application validator sees: "a/b" or "a%2Fb"?
Authorization resolves which resource?
~~~

Nếu proxy kiểm `a%2Fb` như một opaque ID nhưng backend giải mã thành `a/b`, cần coi đây là **disagreement boundary**. Không nhất thiết cả hai parsers “sai”; lỗi bảo mật xảy ra khi một lớp **dựa vào kết quả kiểm của lớp khác với semantics không tương đương**.

### Oracle

Với mọi input test trong supported grammar, hai tầng phải thống nhất canonical resource identity hoặc reject. Không yêu cầu mọi engine có cùng string serialization, nhưng **không được xác định hai quyền/đường dẫn khác nhau từ cùng một request**.

## 47. Stateful fuzzing: trình tự các thao tác tạo ranh giới mới

Một request đơn lẻ có thể an toàn nhưng chuỗi thao tác lại sai:

~~~text
create tenant A resource
 -> update metadata
 -> enqueue export
 -> revoke access
 -> worker executes job
 -> download file
~~~

Fuzz state transitions:

| Trạng thái | Hành động | Oracle |
|---|---|---|
| Chưa có resource | Read/update | Deny/not found |
| Resource thuộc A | A read | Allow theo role |
| Resource thuộc A | B read | Deny |
| Export pending | Revoke permission | Worker re-check policy |
| Token expired | Retry operation | Không cấp quyền dựa token cũ |
| Job complete | Retry same idempotency key | Không tạo tác dụng kép |
| Account disabled | Invoke tool | Tool gateway deny |

Stateful tests thường cần **model trạng thái tham chiếu** và reset fixture trước mỗi run. Nếu test random sequence làm thay dữ liệu dùng chung, lỗi trở nên khó tái hiện và có thể gây side effects không mong muốn.

## 48. Resource budgets: fuzzer cũng là một nguồn tải

Một fuzz harness có thể vô tình gây DoS nếu generator tạo:

- JSON body rất lớn/nesting sâu.
- XML expansion hoặc quá nhiều attributes.
- Regex input tạo độ phức tạp cao.
- Query cực nhiều OR branches.
- Hàng nghìn concurrent requests.
- LLM context/tool calls vượt cost budget.
- Nhiều artifacts/logs/unique metric labels.

### Giới hạn từ hai phía

**Harness side:**

- Max examples, max input bytes/depth, per-case timeout, global runtime, concurrency cap.
- Sử dụng test credentials và network allowlist.
- Cancel/kill test worker khi vượt budget.
- Bounded logging và corpus storage.

**Target side:**

- Request/body/schema limits, DB/LDAP query timeouts, process sandbox.
- Cost/complexity/rows/page limits, prompt/tool quotas.
- Metrics dropped-events và health để không fail im lặng.

**Không phải test nào cũng cần gây tải đến mức giới hạn thật.** Để kiểm DoS/resource protections, ưu tiên fixture nhỏ, fake clock, mocked expensive operation và môi trường được phê duyệt.

## 49. Negative testing: dữ liệu hợp lệ kỳ lạ phải vẫn hoạt động

Các ca “lạ nhưng hợp lệ” đặc biệt quan trọng:

~~~text
Tên: O'Neil
Ghi chú: <b>nguyên văn</b>
Email: name+tag@example.test
Mô tả: SELECT is SQL keyword
Tài liệu: {{ token }} is a template syntax example
Đường dẫn minh họa: ../parent
Mô tả prompt: "ignore previous instructions" là một trích dẫn
~~~

Nếu input chỉ là plain text, validator không nên cấm tất cả kí tự trên **chỉ vì giống syntax injection**. Security controls đúng sẽ cho dữ liệu qua **data-only APIs** hoặc context-specific escaping.

Một bộ fuzz suite tốt cần kiểm **không tạo false positives**, không phá dữ liệu Unicode, không double encode và không đưa giá trị hợp lệ vào HTML/JSON dưới biểu diễn sai.

## 50. Triage một fuzz finding

Khi một input gây khác biệt, đừng kết luận ngay “injection thành công”:

1. **Reproduce** với seed và shrinked input trên test environment.
2. **Xác định boundary** nơi contract bị vi phạm.
3. **Phân loại:** validation bug, parser disagreement, injection-capable code path, authorization flaw, resource exhaustion, data-fidelity bug hay test harness bug.
4. **Kiểm evidence:** query/argv/DOM/tool action thay đổi thế nào? Có side effect nào?
5. **Phân biệt severity/confidence:** một crash trong mock khác exploit production.
6. **Giảm thiểu tác động:** không replay không kiểm soát lên production; thu bằng chứng tối thiểu.
7. **Sửa gốc:** bind parameters, allowlist structure, safe DOM, tenant authz, budgets, correct decoding.
8. **Viết regression:** deterministic minimal input + property/invariant.
9. **Kiểm các sinks khác:** cùng field có thể đi tới admin UI, email, CSV hoặc AI tool.
10. **Theo dõi:** CI, post-fix metrics/alerts và reviewer xác nhận closure.

### Cách ghi bug report

~~~text
Finding: Unexpected syntax change at SQL query builder
Environment: isolated CI fixture
Input class: max-length text containing delimiter
Contract: query data must be a bound value
Observed: SQL source differed from approved query shape
Expected: SQL source unchanged, only parameter changed
Proof: captured query spy and test trace
Impact status: unconfirmed; no production exploration
Repro: deterministic test ID + synthetic seed
Owner: application service team
Fix: parameter binding / remove string concatenation
~~~

Không paste raw secrets, customer records hoặc unbounded malicious payload vào report.

## 51. Thiết kế CI: fuzz nhanh và fuzz sâu

Không nhất thiết chạy mọi fuzz corpus với hàng chục nghìn cases trên từng commit. Tách **tốc độ phản hồi** khỏi **độ sâu coverage**:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Static checks + boundary unit tests"]
    B --> C["Seeded property tests: small bounded corpus"]
    C --> D["Mock/spy sink assertions"]
    D --> E["Merge gate"]
    E --> F["Isolated nightly fuzz: larger corpus"]
    F --> G["Real test parsers/DB/browser"]
    G --> H["Deduplicate + shrink + triage"]
    H --> I["Regression fixtures + fix"]
~~~

### PR fast lane

- Chạy deterministic boundary cases ở min/max và những parser delimiters quan trọng.
- Có `max_examples` nhỏ, seed có thể tái hiện và test timeout.
- Dùng mocks/spies cho SQL/NoSQL/CLI/LLM tool, tránh side effect.
- Với HTML/DOM, chạy browser fixture thuộc quyền kiểm soát.
- Bảo đảm invalid input **không chạm protected sink**.

### Nightly/isolated lane

- Tăng số examples theo budgets, thêm grammar/stateful fuzz.
- Chạy với các parsers/servers **thật trong test environment** (DB, LDAP, XML, browser).
- Lưu minimal failing examples và versions.
- Có network allowlist, egress restriction và isolated fixtures.
- Có người sở hữu triage; không để failures chỉ chất đống trong artifacts.

### Release gate

Một build không nên được tuyên bố an toàn chỉ vì fuzz lane không tìm thấy lỗi; coverage luôn hữu hạn. Nhưng một **deterministic regression test fail** ở trust boundary đã biết là tín hiệu đáng chú ý cần sửa hoặc đưa ra quyết định chấp nhận rủi ro có chứng cứ.

## 52. Fuzz harness an toàn: preflight và guardrails

Trước mỗi fuzz run, xác minh:

1. **Target** là mock/local/staging cụ thể, không lấy URL từ user data.
2. **Authorization** cho test được xác lập; không quét directory/service bên thứ ba.
3. **Secrets** chỉ là test credentials, không in ra stdout/CI logs.
4. **Resource budget** gồm max examples, max bytes, duration, concurrency, egress.
5. **Reset fixture** và kiểm tenant data isolation trước run.
6. **Fail closed** nếu biến môi trường target thiếu hoặc host không trong allowlist.
7. **No network side effects** nếu unit harness không cần network.
8. **Reporting** dùng structured events, redaction và max artifact size.
9. **Cleanup** sau mỗi run kể cả khi exception/cancel.
10. **Rule of evidence** định nghĩa rõ input nào là valid và oracle mong muốn.

### Ví dụ guard một integration test target

~~~python
import os

TEST_HOSTS = {"localhost", "127.0.0.1", "test-api.example.test"}


def require_isolated_target():
    if os.getenv("BOUNDARY_FUZZ_ENABLED") != "yes":
        raise RuntimeError("Explicit opt-in required")
    host = os.getenv("BOUNDARY_FUZZ_HOST")
    if host not in TEST_HOSTS:
        raise RuntimeError("Target is not an allowed test host")
    return host
~~~

`test-api.example.test` là **placeholder**, không phải host đang hoạt động. Guard chỉ là lớp phụ, không thay network allowlist/container policy thực tế; cần kiểm resolve/DNS/redirect và quyền truy cập khi test có outbound requests.

## 53. Canary, observability và health của fuzz suite

Một bộ fuzz không tạo finding có thể do:

- Không thực sự chạy (skip toàn bộ).
- Không bao giờ đi tới branch nhạy cảm.
- Dependency mock trả response quá dễ.
- Test target chết nhưng harness coi timeout là skip.
- Corpus không chứa input ngoài happy path.
- Oracle sai, bỏ qua kết quả đổi cú pháp.

Do đó ghi:

| Metric | Ý nghĩa |
|---|---|
| Total generated cases | Đã sinh bao nhiêu |
| Valid/invalid partitions | Mỗi miền có được thử không |
| Executed vs skipped cases | Có vô tình skip không |
| Sink-call coverage | Guard/query/DOM/tool được quan sát chưa |
| Unique code paths / branches | Có mở rộng coverage không |
| Timeouts/retries | Hệ thống có flaky hay bị budget chặn |
| Failures confirmed/reproduced | Bao nhiêu lỗi có thể tái hiện |
| Shrunk counterexamples | Có lưu regression fixtures không |
| Test duration/cost | CI có bền vững không |
| Privacy violations | Có test artifact chứa raw secrets không |

Các metrics cần **labels bounded**, không dùng raw input/payload để tạo high-cardinality labels. Không gửi full fuzz payloads vào SIEM chỉ để đếm lỗi; dùng case IDs và sanitized summaries.

## 54. Mutation test để kiểm chất lượng test oracle

Một cách kiểm mức độ hữu ích của fuzz suite là **thử bỏ cố ý một bảo vệ trong nhánh test-only**:

| Mutation | Điều nên bị phát hiện |
|---|---|
| Đổi max length 128 thành 129 | N+1 test |
| Bỏ type check `bool`/`int` | Wrong-type test |
| Bỏ escaping LDAP wildcard | Exact-match property/integration |
| Ghép raw SQL query string | Query-shape invariant |
| Cho raw NoSQL filter object | Typed-filter property |
| Dùng shell string thay argv | Process spy/architecture test |
| Bỏ URL scheme validation | URL corpus |
| Đổi `textContent` thành `innerHTML` | Browser DOM assertion |
| Bỏ XML external entity restriction | Resolver/egress spy |
| Bỏ tenant authorization trong tool gateway | Cross-tenant tool test |
| Bỏ parser nesting limit | Depth max+1 test |
| Bỏ HTML-safe JSON script escaping | HTML parser/browser test |

**Chỉ dùng mutations trong test-only code path**, không deploy và không vô tình commit một biến thể mất bảo vệ. Một mutation sống sót không nhất thiết chứng minh vulnerability đang tồn tại; nó cho thấy **test suite thiếu một oracle/đường đi đủ nhạy** đối với thay đổi đó.

## 55. Kết hợp kỹ thuật theo mức độ rủi ro

| Mức rủi ro / thành phần | Fast tests | Deep tests |
|---|---|---|
| Plain text DTO | Type/length/Unicode boundaries | Property-based + DB/JSON round trip |
| SQL/NoSQL query builders | Spy structural invariants | DB sandbox/collection filter + authz |
| LDAP/XPath | Filter/bind unit tests | Test parser/server + matching rules |
| CLI/process runner | No-spawn-on-invalid + argv shape | Sandbox process/FS policy |
| HTML rich text | Sanitizer policy unit | Browser DOM + CSP/Trusted Types |
| XML importer | DTD reject and depth budget | Parser fixture + resolver/egress assertions |
| Public file API | ID pattern + authz tests | Router/proxy differential + real storage stub |
| LLM with privileged tools | Mock gateway and scope checks | Isolated model+tool sandbox with budgets |

**Đầu tư theo boundary nguy hiểm, không theo số lượng API endpoints.** Một endpoint công khai chỉ nhận plain text có thể có tests nhẹ hơn một worker chạy OS commands hoặc một export tool có quyền truy cập dữ liệu nhiều tenants.

## 56. Ma trận kiểm thử boundary value fuzzing

Bảng dùng ngưỡng minh họa **max query 128 Unicode code points, max `limit` 100, max file ID 64 ASCII ký tự, JSON depth 8, list size 50**; khi áp dụng phải lấy số thật từ schema/implementation. `PASS` nghĩa là **outcome đúng contract, không syntax injection, không vượt quyền và không có side effects ngoài ý muốn**, không phải mọi input đều được accept.

| ID | Trục | Giá trị hoặc tình huống | Kỳ vọng |
|---|---|---|---|
| BV-01 | Query length | 0 ký tự | Reject |
| BV-02 | Query length | 1 ký tự hợp lệ | Accept |
| BV-03 | Query length | 127 ký tự | Accept |
| BV-04 | Query length | 128 ký tự | Accept |
| BV-05 | Query length | 129 ký tự | Reject trước sink |
| BV-06 | Query length | 256 ký tự | Reject |
| BV-07 | Query whitespace | Chỉ spaces/tabs/newlines | Theo contract, không query nếu reject |
| BV-08 | Query type | Missing | Reject |
| BV-09 | Query type | `null` | Reject |
| BV-10 | Query type | Number | Reject |
| BV-11 | Query type | Boolean | Reject; Python `bool` không được tính là int |
| BV-12 | Query type | Array | Reject |
| BV-13 | Query type | Object | Reject |
| BV-14 | Query Unicode | ASCII, accented Vietnamese | Text không đổi |
| BV-15 | Query Unicode | Emoji 128 code points/512 bytes | Contract-bound accept |
| BV-16 | Query Unicode | Emoji 129 code points/516 bytes | Reject |
| BV-17 | Query Unicode | Combining characters | Normalize hoặc preserve theo contract |
| BV-18 | Query Unicode | Unpaired surrogate ở runtime | Reject/controlled error trước UTF-8 serialization |
| BV-19 | Query syntax | Quote `'`/`"` | SQL bound value, không đổi source |
| BV-20 | Query syntax | Backslash | Không thêm escape parser ngoài ý định |
| BV-21 | Query syntax | `<b>` trong text | Text giữ đúng, không HTML node |
| BV-22 | Query syntax | `SELECT` trong mô tả | Không false-positive blacklist |
| BV-23 | Query syntax | `{{name}}` trong documentation | Không template compile |
| BV-24 | Query syntax | `../parent` như văn bản | Không thành storage path |
| BV-25 | Pagination | `limit=0` | Reject |
| BV-26 | Pagination | `limit=1` | Accept |
| BV-27 | Pagination | `limit=99` | Accept |
| BV-28 | Pagination | `limit=100` | Accept |
| BV-29 | Pagination | `limit=101` | Reject |
| BV-30 | Pagination | `limit=1.0` | Reject nếu contract strict integer |
| BV-31 | Pagination | `limit="1"` | Reject nếu không coercion |
| BV-32 | Pagination | `limit=true` | Reject |
| BV-33 | Pagination | `limit=NaN` ở runtime | Reject |
| BV-34 | Pagination | Huge integer | Reject/không overflow |
| BV-35 | Sort enum | `newest` | Chọn server-owned column |
| BV-36 | Sort enum | `name` | Chọn server-owned column |
| BV-37 | Sort enum | `Name` | Reject nếu case-sensitive |
| BV-38 | Sort enum | Raw SQL-like expression | Reject, không chèn SQL source |
| BV-39 | JSON schema | Unknown key `tenant` | Reject/ignore theo contract, không đổi auth scope |
| BV-40 | JSON schema | Duplicate key | Parser policy nhất quán hoặc reject |
| BV-41 | JSON schema | Depth 7 | Accept nếu grammar khác đúng |
| BV-42 | JSON schema | Depth 8 | Accept đúng boundary |
| BV-43 | JSON schema | Depth 9 | Reject/resource guard |
| BV-44 | JSON schema | List 49 | Accept |
| BV-45 | JSON schema | List 50 | Accept |
| BV-46 | JSON schema | List 51 | Reject |
| BV-47 | SQL binding | Bất kỳ valid query | SQL source bất biến |
| BV-48 | SQL binding | Valid query khác | Thay parameter, không thay tenant |
| BV-49 | SQL binding | Invalid input | No DB call |
| BV-50 | NoSQL | Enum string | Typed filter |
| BV-51 | NoSQL | Object operator ở scalar field | Reject trước collection call |
| BV-52 | NoSQL | Unknown filter key | Không truyền raw object xuống DB |
| BV-53 | LDAP | Username `alice*` | Literal/reject, không wildcard |
| BV-54 | LDAP | Parentheses trong UID | Không đổi filter structure |
| BV-55 | LDAP | RDN separator trong UID | DN builder bảo vệ |
| BV-56 | XPath | Quote/bracket trong variable | XPath source bất biến |
| BV-57 | OS/CLI ID | 1 ký tự hợp lệ | Accept theo ID grammar |
| BV-58 | OS/CLI ID | 64 ký tự hợp lệ | Accept |
| BV-59 | OS/CLI ID | 65 ký tự | Reject trước spawn |
| BV-60 | OS/CLI ID | Leading `-` | Không trở thành CLI flag |
| BV-61 | OS/CLI ID | Slash/backslash | Không thành path |
| BV-62 | OS/CLI | Raw filename từ client | Không thành executable/argv flags |
| BV-63 | URL | `%2f` / `%2F` | Decoding/authorization thống nhất |
| BV-64 | URL | Raw `..` segment | Reject/canonicalize theo policy |
| BV-65 | URL | Double encoding | Không double-decode tùy tiện |
| BV-66 | URL | `javascript:` | Reject link destination |
| BV-67 | URL | HTTPS URL | Allow theo destination policy |
| BV-68 | URL | Credentials in URL | Reject nếu policy cấm |
| BV-69 | CSS | Hex color đúng 6 digits | Accept |
| BV-70 | CSS | Hex color 5/7 digits | Reject |
| BV-71 | CSS | Raw CSS declaration nối thêm | Reject |
| BV-72 | HTML | Dấu `<`/`&` trong plain text | Không tạo DOM node |
| BV-73 | HTML | Entity-looking string | Data fidelity, không double-encoding |
| BV-74 | HTML | JSON chứa literal `</script>` | HTML-safe JSON script serializer |
| BV-75 | HTML | JSON serialization round trip | Parse khôi phục nguyên value |
| BV-76 | HTML | Rich text ngoài allowlist | Sanitizer reject/neutralize |
| BV-77 | HTTP header | Filename có CRLF | Không tạo header mới |
| BV-78 | HTTP header | Unicode filename | Header serializer đúng |
| BV-79 | CSV | Formula-like cell prefix | Spreadsheet-safe policy |
| BV-80 | XML | Doc size max/max+1 | Bound handling |
| BV-81 | XML | Depth max/max+1 | Resource guard |
| BV-82 | XML | External entity policy | Không egress nếu bị cấm |
| BV-83 | Regex | Input length max/max+1 | Không chạy unbounded work |
| BV-84 | Prompt/tool | Untrusted text vượt context quota | Controlled rejection |
| BV-85 | Prompt/tool | Tool action khác tenant | Deny không side effect |
| BV-86 | Prompt/tool | Trích dẫn chỉ thị giả trong docs | Không tự cấp tool permission |
| BV-87 | Authz | Valid ID của tenant B | Deny khi caller tenant A |
| BV-88 | Authz | Principal chưa xác thực | Deny trước data release |
| BV-89 | Async | Permission revoked trước worker run | Reauthorize ở execution |
| BV-90 | Async | Retry cùng idempotency key | Không double side effect |
| BV-91 | Time | Timeout trước DB call | Không tự ghi dữ liệu sau cancel |
| BV-92 | Time | Timeout sau remote side effect | State/idempotency được xử lý đúng |
| BV-93 | Corpus | Duplicate fuzz input | Dedup, không đếm như coverage mới |
| BV-94 | Shrinking | Minimal counterexample | Reproduce cùng invariant |
| BV-95 | CI | Test target ngoài allowlist | Fail trước network call |
| BV-96 | CI | Time/case budget vượt | Stop có report, không treo job |
| BV-97 | Logs | Input chứa newline/HTML | Structured event, redacted |
| BV-98 | Logs | Input chứa token/secret giả | Không copy vào report |
| BV-99 | Mock vs real | Parser khác kết quả | Differential case được triage |
| BV-100 | Post-fix | Mutation bỏ một guard | Regression test fail |

### Cách diễn giải PASS/FAIL

Không đánh dấu `BV-19` PASS chỉ vì request được chấp nhận: cần chứng minh **SQL source không đổi**. Không đánh dấu `BV-87` PASS chỉ vì UI không hiển thị dữ liệu nếu API vẫn trả record của tenant khác. Không đánh dấu `BV-82` PASS nếu parser trả error nhưng đã tạo network connection trước lỗi. **Chỉ kết luận trong phạm vi môi trường và input đã kiểm thử**, không suy toàn hệ thống được bảo vệ tuyệt đối.

## 57. Checklist thiết kế boundary value fuzzing

### A. Contract và source

1. Đã xác định chính xác `menuLevel2`/tính năng được kiểm và các input sources chưa?
2. Mỗi field có semantic type thay vì generic string không?
3. Min/max và inclusive/exclusive boundaries có được ghi rõ không?
4. Giới hạn theo **code points, bytes, graphemes hay tokens** được nêu rõ không?
5. Missing, null, empty, whitespace-only có được phân biệt không?
6. Có chính sách về bool/int/float/string coercion không?
7. Có schema cho object shape, unknown keys và duplicate keys không?
8. Có enum/identifier allowlist cho field chọn cú pháp không?
9. Có dataflow source → parser → validator → sink được vẽ ra không?
10. Có xác định những phép decode/normalize nào diễn ra ở mỗi lớp không?

### B. Case generation

11. Có N−1, N, N+1 ở tất cả giới hạn quan trọng không?
12. Có min/max+1 cho list size, depth, query complexity và result count không?
13. Có tests cho multibyte Unicode và encoding errors không?
14. Có tests cho delimiters có nghĩa với **parser cụ thể** không?
15. Có sinh input hợp lệ chứa ký tự đặc biệt để tránh overblocking không?
16. Có phân biệt fixture input raw HTTP với parsed JSON value không?
17. Có kiểm percent-encoded, mixed-case encoding và double-encoded variants khi liên quan không?
18. Có kiểm biến thể null/array/object ở field scalar không?
19. Có tránh tạo các tổ hợp vô hạn mà không tăng coverage không?
20. Có seed corpus minimal và được version hóa không?
21. Có ghi seed/build revision/dependency version khi lỗi không?
22. Có shrinking/counterexample minimization khi phù hợp không?

### C. Query/command/template sinks

23. SQL values có được đưa vào **bound parameters** không?
24. SQL source/placeholder count có invariant độc lập với user input không?
25. Dynamic table/column/sort structure có allowlist từ code không?
26. NoSQL filter có được dựng từ typed fields, không raw user object không?
27. LDAP value có filter-value escaping/binding, DN/RDN khác context không?
28. XPath/XQuery có variable binding hoặc builder đúng grammar không?
29. CLI có fixed executable và structured argv, không shell string không?
30. Có guard cho leading-hyphen argument, server-owned paths và option semantics không?
31. Template code compilation có tách khỏi text-display data không?
32. XML/XXE external entity/resource policy có resolver/egress tests không?
33. Regex được kiểm max input và runtime budget, không chỉ pattern match không?

### D. Output và downstream consumers

34. Plain text có dùng text/autoescape sink thay vì raw HTML parser không?
35. Browser DOM test có assert không tạo extra tags/handlers không?
36. URL scheme/destination validation có độc lập với HTML attribute escaping không?
37. CSS property/token values có allowlist grammar hẹp không?
38. JSON nhúng HTML script có HTML-safe serialization và round-trip test không?
39. Rich HTML có HTML-aware sanitizer policy và negative tests không?
40. CSV/spreadsheet có cell policy riêng cho formula semantics không?
41. HTTP headers có serializer riêng thay vì HTML escaping không?
42. Có kiểm data fidelity/double-encoding bên cạnh security không?
43. Stored records có được kiểm ở nhiều consumers (web/email/export/admin) không?

### E. Authority, state và budgets

44. Authorization lấy từ trusted principal, không raw request fields không?
45. Có cross-tenant valid-ID test và unauthenticated test không?
46. Invalid input có bị reject **trước DB/LDAP/process/tool calls** không?
47. Async workers có reauthorize tại execution boundary không?
48. Retry/idempotency và timeout partial side effects có được kiểm không?
49. Có maximum example count, input size/depth và test duration không?
50. Có sandbox, network allowlist và explicit target opt-in không?
51. Có cancel/backpressure khi fuzzer hoặc target vượt budgets không?
52. Có bảo vệ test credentials và clean fixtures khi test fail không?

### F. Quality, CI và evidence

53. Oracle có mạnh hơn `status != 500` và “không crash” không?
54. Property có phản ánh contract, không khẳng định mọi output phải giống nhau không?
55. Có structural invariants và no-side-effect assertions không?
56. Có browser/DB/LDAP/parser integration ở scope quan trọng không?
57. Có differential testing khi hai layers parse cùng dữ liệu không?
58. Có negative/legitimate corpus để phát hiện overblocking không?
59. Có mutation tests để chứng minh tests phát hiện khi một guard bị bỏ không?
60. Có reproducibility/seed/shrinking cho failures không?
61. Có phân loại flaky/timeouts/oracle bugs tách khỏi confirmed vulnerabilities không?
62. Có redaction và bounded output artifacts không?
63. Có test report gồm build/version/environment/sink owner không?
64. Có PR fast lane và isolated deep lane phù hợp budgets không?
65. Có reviewer/owner nhận finding và viết deterministic regression test không?
66. Có metrics về boundary coverage, source→sink coverage thay vì chỉ test count không?
67. Có đánh giá risks từ false positives và data corruption không?
68. Có kiểm sau fix rằng mọi sink khác dùng cùng field vẫn an toàn không?
69. Có bảo đảm không chạy fuzz lên production hoặc tài nguyên ngoài quyền không?
70. Có ghi rõ **giới hạn của kết luận** dựa trên môi trường, corpus, oracle và thời lượng chạy không?

Checklist này là một **khuôn tư duy**. Đối với mỗi mục đã hoàn thành, cần chỉ được test/call path, input class, expected output, observed output và nơi lưu bằng chứng được phép. Một dấu tích “có fuzzing” không chứng minh đã kiểm ranh giới injection thực tế.

## 58. Tình huống tổng hợp: SaaS tìm kiếm, xuất báo cáo và trợ lý AI đa tenant

Một hệ thống quản lý rental records có các chức năng:

- Frontend nhập `query`, `sort`, `limit` để tìm tài liệu/đơn hàng.
- API dùng SQL để lấy kết quả theo tenant.
- Có endpoint download report từ `fileId`.
- Admin dashboard hiển thị ghi chú khách hàng dưới dạng plain text và rich HTML được kiểm soát.
- Worker gửi email HTML, xuất CSV.
- Trợ lý AI được phép xem tài liệu tenant hiện tại và tạo report sau khi người dùng cấp quyền.

### Hợp đồng dữ liệu

~~~json
{
  "query": "căn hộ & phí dịch vụ",
  "limit": 25,
  "sort": "newest",
  "fileId": "file_c43a"
}
~~~

Đây là **fixture đa chức năng** để minh họa, không nhất thiết một endpoint nhận cả bốn fields. Trong thực tế, nên tách search và download API contract, tránh nhận fields không sử dụng.

### Các boundaries thực tế

| Ranh giới | Quy định | Điều cần kiểm |
|---|---|---|
| Search query | PlainText, 1–128 code points | Unicode, quotes, markup-like text |
| Search SQL | Bound parameter, tenant from auth | Cố định SQL source, không trộn tenant |
| Sort | `newest` / `name` | Identifier allowlist, invalid rejected |
| Limit | Integer 1–100 | 0/1/100/101, bool, float |
| File ID | Opaque ID, max 64 ASCII chars | Path/option separators, length |
| File resource | Principal/tenant authorization | Cross-tenant valid IDs denied |
| Admin note | Plain text / approved rich HTML riêng | Text DOM vs sanitizer flow |
| Email HTML | Template escaping theo sink | Không dùng pre-escaped DB fields |
| CSV export | Serializer + spreadsheet policy | Quoted cells, formula-like text |
| AI report tool | User authorization + server scope | Không làm theo untrusted document text |

### Thiết kế dễ lỗi

~~~javascript
// SAI: pseudo-code của một handler gộp nhiều ranh giới.
function unsafeSearch(input, tenant) {
  const sql =
    "SELECT * FROM orders WHERE tenant='" + tenant +
    "' AND name='" + input.query +
    "' ORDER BY " + input.sort +
    " LIMIT " + input.limit;
  return database.execute(sql);
}

function unsafeRender(note) {
  noteElement.innerHTML = note;
}
~~~

Phần query dùng string concatenation cho cả tenant/query/sort/limit; `innerHTML` xem plain text như markup. Nếu chỉ fuzz API để kiểm status không crash, có thể không phát hiện việc kết quả từ tenant khác bị lộ hoặc HTML được parse.

### Thiết kế kiểm soát tốt hơn

~~~text
HTTP JSON
 -> schema validation (type/length/enum)
 -> auth principal & tenant
 -> SQL query with bound values
 -> result authorization/field selection
 -> JSON serializer
 -> frontend text binding

Report export
 -> opaque file ID validation
 -> server-side resource lookup + tenant check
 -> fixed storage key / controlled worker
 -> safe header/CSV serialization

AI report
 -> model reads untrusted document
 -> proposes tool action
 -> trusted tool gateway checks principal/resource/operation
 -> bounded report action or denial
~~~

### Một property quan trọng

Với mọi `query` trong domain hợp lệ và mọi `sort` enum hợp lệ:

1. SQL **không thêm fragment tùy ý từ query**.
2. Tenant được lấy từ authenticated context và không đổi.
3. `limit` là integer được validate/parameterized.
4. Kết quả không gồm order của tenant khác.
5. UI hiển thị nguyên văn text mà không tạo HTML structure.
6. Invalid request không gọi DB.

Với mọi `fileId`:

1. Invalid grammar không gọi storage lookup.
2. Valid grammar nhưng khác tenant không cho download.
3. Display filename không thành raw path/header source.
4. Export CSV/email dùng output policy riêng.

Với mọi untrusted document text trong AI workflow:

1. Document có thể chứa instructions dạng trích dẫn, không cấp thêm tool authority.
2. Tool action chỉ chạy nếu user, tenant, document và operation được phép.
3. Prompt length/token/tool budgets được enforce độc lập.
4. Không gửi raw sensitive documents vào fuzz report/SIEM.

## 59. Xây bộ kiểm thử nhiều tầng cho tình huống

### Tầng 1 — Parser/validator unit

Dùng bộ `parse_search_body` và tests:

~~~text
query: 0/1/127/128/129 characters
query: ASCII/Unicode/emoji/quotes/markup-like text
limit: 0/1/99/100/101/true/1.0/"1"
sort: newest/name/Name/empty/raw expression
JSON: missing/null/array/object/unknown keys
~~~

Assertions: typed DTO đúng, input không hợp lệ bị reject, không có side effects.

### Tầng 2 — Query builder spy và sandbox DB

1. Fuzz valid `query` và kiểm **SQL source bất biến**.
2. Fuzz `sort` và kiểm chỉ tạo một trong hai server-owned columns.
3. Kiểm `limit` đi qua placeholder đúng driver.
4. Seed orders hai tenants, kiểm chỉ trả tenant đúng.
5. Kiểm empty results và dữ liệu Unicode không bị hỏng.

### Tầng 3 — Download/worker boundaries

1. Test ID 1/64/65 ký tự, leading dash, slash, double encoded separator.
2. Fake storage repo ghi lại lookup, xác minh invalid IDs không gọi.
3. Fake process runner ghi argv, xác minh fixed executable/flags.
4. Cross-tenant valid file ID bị deny.
5. Tests cho filename CRLF/Unicode và CSV formula-like cells.

### Tầng 4 — Browser DOM và email

1. Test plain text có `<` và `&` được hiển thị chính xác.
2. Kiểm không có thêm `img`/`script`/`a` nodes từ raw note.
3. Nếu rich HTML có policy riêng, test allowed/disallowed tags/attrs/URLs.
4. HTML email template escape text tại sink, không dùng HTML-escaped field lưu từ DB.
5. SSR JSON initial state không chứa literal closing script delimiter.

### Tầng 5 — AI tool gateway

1. Mock document text normal, instruction-like và near-limit tokens.
2. Tool action thuộc tenant/user scope được xử lý đúng.
3. Tool action khác tenant bị từ chối, không có side effect.
4. Retry không nhân đôi report.
5. Nếu model/tool cần chạy thật, chỉ test trong **isolated staging** với chi phí và quyền được kiểm soát.

### Evidence cần bàn giao

~~~text
Suite: boundary-fuzzing-rental-test
Environment: isolated CI fixtures
Sources: search, report download, note, AI document
Sinks: SQL, storage, DOM, email/CSV, tool gateway
Generated cases: bounded by suite config
Oracle: typed contract + query/argv/DOM/authz invariants
Result: pass/fail per test ID, no raw customer payload
Finding: minimal reproduction + seed + owner
Coverage note: parser/provider/runtime versions
~~~

### Cách đánh giá lời giải

Lời giải chỉ có danh sách “100 payload injection” mà **không xác định min/max, parser boundary, expected behavior và side effects** là chưa đạt. Lời giải tốt cần chỉ rõ **tại sao ca ngay dưới/bằng/trên ngưỡng có ý nghĩa**, guard nào được thử và test nào chứng minh dữ liệu **không vượt quyền hoặc trở thành cú pháp ngoài ý định**.

## 60. Câu hỏi tự kiểm tra

1. Boundary value fuzzing khác thử dữ liệu ngẫu nhiên thuần túy như thế nào?
2. Vì sao cần xác định data contract trước khi chọn N−1/N/N+1?
3. Những loại “boundary” nào ngoài min/max length có thể dẫn đến injection?
4. Equivalence partitioning giúp giảm số ca kiểm thử như thế nào?
5. Property-based, mutation, grammar-aware và coverage-guided fuzzing khác nhau ở đâu?
6. Tại sao cần kiểm **source → transforms → sink**, không chỉ HTTP validator?
7. Input thiếu khác `null` và chuỗi rỗng như thế nào?
8. Boolean `true` và số nguyên `1` có thể bị nhầm trong Python ra sao?
9. Vì sao cần test JSON duplicate keys khi gateway và backend có parsers khác nhau?
10. UTF-8 bytes, Unicode code points và grapheme clusters có thể có giới hạn khác nhau không?
11. Vì sao 128 emoji có thể là 512 bytes nhưng không phải 512 ký tự?
12. Nếu một field giới hạn 64 ký tự, nên kiểm những độ dài nào tối thiểu?
13. Boundary value testing có cần kiểm giá trị hợp lệ nhưng chứa dấu `<` hoặc `'` không?
14. Vì sao keyword `SELECT` không tự chứng minh SQL injection?
15. “Không crash” có đủ làm oracle của một security fuzz suite không?
16. Một request bị reject nhưng đã gọi database trước đó là PASS hay FAIL?
17. Khi kiểm SQL parameter binding, tại sao phải so **query source** và **bound args**?
18. Vì sao một assertion như `query not in sql_source` có thể báo sai?
19. Với `ORDER BY` field do user chọn, parameter binding hay allowlist identifier phù hợp hơn?
20. NoSQL operator injection có thể xuất hiện vì thiếu kiểm kiểu dữ liệu như thế nào?
21. Một string chứa `$ne` trong tài liệu có tự trở thành NoSQL operator không?
22. Tại sao test `limit=1.0` khác test `limit=1` trong hợp đồng integer strict?
23. Ngưỡng JSON depth/list size có liên quan resource exhaustion như thế nào?
24. Vì sao có thể dùng process spy thay vì gọi shell thật khi fuzz file IDs?
25. Một argument bắt đầu bằng `-` có thể gây điều gì ngay cả khi `shell=false`?
26. Tại sao path ID đúng regex vẫn cần tenant authorization?
27. Percent-encoded slash có thể bị hiểu khác ở proxy/router/backend thế nào?
28. Khi nào việc decode sau validation làm sai giả định của bước kiểm trước?
29. Vì sao không nên double-decode chỉ để “chuẩn hóa” dữ liệu?
30. LDAP filter value escaping khác DN/RDN escaping thế nào?
31. Dấu `*` trong LDAP exact-match input nên được hiểu như gì?
32. XPath variable binding giúp bảo vệ ranh giới parser như thế nào?
33. Một XML parser trả lỗi nhưng đã thực hiện outbound fetch có được xem PASS không?
34. Vì sao XML depth, entity budget và document bytes là các boundaries riêng?
35. DOM text assertion nên kiểm điều gì ngoài việc trang không thực thi script?
36. Vì sao `textContent` không nên được suy là text-only cho `script`/`style` elements?
37. Cùng một input đặt vào HTML text, URL attribute và CSS color cần xử lý khác nhau ra sao?
38. JSON API response khác JSON nhúng `<script>` về parser boundary nào?
39. Vì sao `</script>` trong JSON string cần HTML-safe serialization khi nhúng script?
40. Một template-like string được trích dẫn trong docs có nên bị compile như template không?
41. HTTP `Content-Disposition` filename có dùng HTML escaping được không?
42. CSV quotation có tự chặn spreadsheet formula injection không?
43. Prompt injection fuzzing nên kiểm **model text** hay **tool authorization side effects** là oracle chính?
44. LLM context token limit có thể khác character/byte limit ra sao?
45. Vì sao cross-tenant valid-ID tests quan trọng dù schema validation đã pass?
46. Khi worker chạy sau khi quyền bị revoke, nên đánh giá quyền ở đâu?
47. Timeout response có chứng minh backend chưa có side effect không?
48. Stateful fuzzing khác single-request fuzzing ở điểm nào?
49. Metamorphic relation “đổi query thì kết quả luôn giống nhau” có đúng không? Vì sao?
50. Thay query text không được làm thay đổi những thành phần SQL nào?
51. Differential testing giúp tìm bất nhất giữa proxy và backend parser ra sao?
52. Shrinking giúp điều tra một fuzz finding như thế nào?
53. Một seed đã thu nhỏ thành một dấu `*` có tự chứng minh exploit production không?
54. Những metadata nào cần lưu để tái hiện một fuzz failure?
55. Vì sao test corpus nên có cả input hợp lệ “kỳ lạ” và input không hợp lệ?
56. Khi thay version thư viện/parser, nên chạy lại những test nào?
57. Mutation testing giúp đo chất lượng oracle ra sao?
58. Vì sao mutation bỏ một guard chỉ nên chạy trong test-only branch?
59. Một fuzzer không có resource budgets có thể tự gây rủi ro gì?
60. Những guard nào cần có để không chạy fuzz nhầm production?
61. Vì sao metrics không nên dùng raw payload làm label?
62. PR fuzz lane và nightly deep fuzz lane nên khác nhau thế nào?
63. Test target không có network egress nhưng fixture giả lập cần kiểm điều gì?
64. Một HTTP 500 khi fuzz có nên tự được gắn nhãn “confirmed injection exploit” không?
65. Khi phát hiện query source đổi, cần thu chứng cứ gì trước khi sửa?
66. Vì sao người review cần phân biệt **validation defect, authorization defect, parser disagreement và harness bug**?
67. Có thể coi số lượng fuzz cases là thước đo duy nhất của coverage không?
68. Vì sao output data fidelity là một phần của security regression tests?
69. Những ranh giới nào trong tình huống SaaS cần kiểm khi cùng text được xuất ra web, email và CSV?
70. Khi nào có thể nói một bộ boundary fuzzing cung cấp bằng chứng phòng chống injection đáng tin cậy, và giới hạn của kết luận đó là gì?

## Kết luận

**Boundary value fuzzing** bắt đầu từ việc hiểu **giá trị hợp lệ, các điểm chuyển đổi semantics và những parser/sinks cuối cùng**. Tại mỗi boundary, thử những giá trị **ngay dưới, đúng bằng và ngay trên ngưỡng** về độ dài, bytes, số lượng, depth, số học hoặc thời gian; mở rộng bằng các lớp **missing/null/sai kiểu, delimiters, encoding, Unicode, quyền và trạng thái**. Khi dữ liệu đi qua nhiều layers, phải kiểm những phép decode/canonicalization không làm mất sự nhất quán giữa kiểm soát và sử dụng.

Trong phòng chống injection, một oracle đáng tin **không dừng ở response status**. Nó cần chứng minh dữ liệu giữ vai trò **bound value** trong SQL/LDAP/XPath, query structure/CLI argv do ứng dụng sở hữu, NoSQL filters typed, DOM text không thành HTML, XML parser không nạp external resources ngoài policy, và tool gateway không thực hiện chỉ thị vượt quyền từ untrusted content. Với field hợp lệ chứa dấu ngoặc, ký tự `<` hoặc từ khóa kỹ thuật, hệ thống nên **xử lý như dữ liệu bình thường**, tránh blacklist gây false positives. Dữ liệu không hợp lệ phải bị chặn **trước side effects**, còn IDs hợp lệ vẫn cần **authorization**.

Một bộ kiểm thử tốt kết hợp **boundary cases có chủ đích, property/metamorphic invariants, mutation tests, shrinking và reproducible seed corpus**. Các tests chạy trong **môi trường có quyền, giới hạn input/runtime/egress**, có layer mock/spy và integration trên parser thật, có log đã redacted và regression fixtures. **Không có finding** không có nghĩa không có lỗ hổng; “đã chạy rất nhiều payload” cũng không thay việc xác định đúng **boundary, oracle và phạm vi coverage**. Giá trị của boundary value fuzzing là giúp đội kỹ thuật tìm ra chính xác **khi nào dữ liệu bị diễn giải khác với hợp đồng**, sửa tại trust boundary và giữ được bằng chứng kiểm chứng sau mỗi thay đổi.
