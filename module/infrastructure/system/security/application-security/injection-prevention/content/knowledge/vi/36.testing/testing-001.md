# Unit validation test: kiểm thử đơn vị cho ranh giới dữ liệu trước injection

## 1. Unit validation test là gì?

**Unit validation test** là các bài kiểm thử ở phạm vi nhỏ, độc lập và lặp lại được, dùng để xác minh một **validator, schema parser, value object hoặc policy function** chấp nhận đúng dữ liệu theo hợp đồng và từ chối đúng những dữ liệu nằm ngoài hợp đồng. Khác với kiểm thử HTTP end-to-end, unit test có thể gọi trực tiếp một hàm validation, không khởi động server, không cần database thật và không phụ thuộc dịch vụ mạng.

Ví dụ một API tạo tác vụ xuất báo cáo chỉ được nhận:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "pdf",
  "include_archived": false,
  "max_rows": 100
}
~~~

Unit validation tests phải trả lời các câu hỏi cụ thể:

- `report_id` có bắt buộc, đúng kiểu string, đúng pattern và giới hạn độ dài không?
- `format` có chỉ chấp nhận enum `"pdf"` hoặc `"csv"` không?
- `include_archived` có **phải là Boolean**, không tự coi `"false"` là `false` không?
- `max_rows` có phải số nguyên trong khoảng cho phép và không nhận `NaN`/`Infinity` không?
- Object không rõ nguồn có bị từ chối nếu chứa `tenant_id`, `is_admin`, `raw_sql` hay unknown nested fields không?
- Một request bị từ chối có **không gọi business service** và không tạo side effect không?
- Dữ liệu sau validation có được chuyển tiếp dưới dạng **validated DTO**, không dùng lại bản raw không?

Unit tests chỉ là **một lớp phòng vệ**. Một `report_id` hợp lệ về format không đảm bảo actor có quyền đọc báo cáo tenant khác; một string đã qua schema vẫn phải được bind thành SQL parameter hoặc output encode đúng ngữ cảnh.

Bài **“Unit validation test”** nằm trong chương **“Testing”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, đồng thời giới thiệu parameterization, contextual output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong phạm vi bài này, trọng tâm là **kiểm chứng hợp đồng đầu vào ở mức unit** và liên hệ với các ranh giới xử lý tiếp theo; chưa phải một vòng QA chuyên môn cho toàn bộ module.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tách validator thành unit dễ kiểm thử, không cần HTTP server hoặc database thật.
2. Thiết kế ma trận **happy path, invalid type, missing/null, unknown keys, boundary values và nested objects**.
3. Viết table-driven tests với Python/Pydantic, TypeScript/Zod, Go và Java Bean Validation.
4. Kiểm thử normalization/canonicalization, Unicode, duplicate JSON keys và parser disagreement theo đúng trách nhiệm của từng hàm.
5. Kiểm tra validator **fail closed** và không tự chuyển input sai sang operation quyền rộng hơn.
6. Dùng spy/fake để xác minh validation thất bại **trước khi có side effects**.
7. Thiết kế property-based/fuzz tests và kiểm thử regression dựa trên invariant.
8. Hiểu rõ unit validation tests không thay SQL parameterization, authorization, RLS, output encoding hoặc integration tests.
9. Tránh những “test xanh” giả tạo do mock luôn trả đúng, chỉ assert status hoặc lặp lại logic production trong test.
10. Kết nối test suite với CI, mutation testing, coverage và các rủi ro injection theo từng sink.

## 2. Validation đứng ở đâu trong phòng chống injection?

~~~mermaid
flowchart TD
    A["HTTP / GraphQL / CLI / Queue / Webhook"] --> B["Untrusted bytes / object"]
    B --> C["Resource & transport limits"]
    C --> D["Parser / typed schema"]
    D --> E["Pure field validator"]
    E --> F["Cross-field constraints"]
    F --> G["Validated DTO"]
    G --> H["Trusted actor + authorization"]
    H --> I["Business logic / state invariants"]
    I --> J["Safe sink APIs"]
    J --> K["DB / OS / Template / URL"]
    K --> L["Output DTO + contextual encoding"]
    M["Unit validation tests"] -. "Check accepted/rejected inputs" .-> D
    M -. "Check constraints" .-> E
    M -. "Check resulting DTO" .-> G
    N["Integration/security tests"] -. "Check auth & sinks" .-> H
    N -. "Check side effects" .-> J
~~~

Tách biệt các trách nhiệm là điều kiện để kiểm thử chính xác:

| Trách nhiệm | Ví dụ | Mức kiểm thử trọng tâm |
| --- | --- | --- |
| Parser | Bytes → JSON object | Parser tests/contract tests |
| Structural validation | Required fields, exact types | Unit validation |
| Domain validation | Enum, range, cross-field | Unit hoặc domain unit tests |
| Canonicalization | Normalize URI/identifier theo contract | Unit property tests |
| Authorization | Actor có quyền trên resource? | Policy unit + DB/integration |
| Sink safety | SQL bind, OS argv, template autoescape | Integration/API/component tests |
| Output encoding | HTML/CSS/URL/CSV đúng context | Encoder unit + browser/consumer tests |
| Error handling | Public code, không leak raw inputs | Mapper unit + HTTP integration |
| Side effects | Không tạo DB rows khi invalid | Service unit spies + integration |

**Không có một validator “chống mọi injection”.** Nó đảm bảo dữ liệu thuộc một miền hợp đồng; thành phần thực thi tiếp theo vẫn phải giữ dữ liệu tách khỏi syntax.

### 2.1. Unit test và integration test bổ sung nhau

Unit test:

~~~text
parseExportRequest({format: "exe", ...}) -> InvalidFormat
~~~

Integration test:

~~~text
POST /exports với format="exe"
  -> 422 theo API contract
  -> không có export_jobs mới
  -> không có outbox events
  -> không có CLI process
~~~

Nếu chỉ viết test thứ nhất, controller có thể **quên gọi validator** hoặc dùng raw body sau khi validate. Nếu chỉ viết test thứ hai, khi fail sẽ khó xác định lỗi ở parser, schema hay service.

### 2.2. Test behavior, không test implementation detail vô nghĩa

Unit test nên kiểm **public result và invariants** của validator: thành công/thất bại, field errors, normalized output, không ném exceptions không được dự kiến. Không cần assert validator gọi đúng 17 helper hoặc đúng regex string bên trong trừ khi đó là một phần contract được công bố.

## 3. Thiết kế hợp đồng đầu vào trước khi viết test

Nếu chưa có contract, test suite thường phản ánh những gì implementation **tình cờ** chấp nhận, không phản ánh yêu cầu bảo mật.

Một hợp đồng minh họa:

| Field | Wire type | Bắt buộc | Chính sách |
| --- | --- | --- | --- |
| `report_id` | String | Có | `rpt_` + 1–48 ký tự chữ/số/underscore/hyphen |
| `format` | String | Có | Chính xác `pdf` hoặc `csv` |
| `include_archived` | Boolean | Không | Nếu thiếu mặc định `false`; `null` không hợp lệ |
| `max_rows` | Integer | Có | 1–10.000, không float/NaN/infinite |
| Fields khác | — | Không | Reject unknown fields |
| `tenant_id` | — | Không nhận | Lấy từ authenticated context |
| `requested_by` | — | Không nhận | Lấy từ server identity |
| `command`/`sql` | — | Không nhận | Không cho raw executable syntax |

Một test suite có cấu trúc tốt sẽ sinh ra từ contract này thay vì chỉ sao chép ba examples ở controller.

### 3.1. Khi nào cần validator theo field và theo toàn object?

- `validateReportId(x)`: type, length, pattern.
- `validateFormat(x)`: enum.
- `validateMaxRows(x)`: exact positive integer trong range.
- `parseExportRequest(raw)`: object shape, required/optional fields, unknown keys và defaults.
- `validateExportPolicy(dto, actor, resource)`: role/ownership/state (domain policy, không phải pure schema đơn giản).

### 3.2. Những quyết định phải viết rõ

- Có cho `"PDF"` và tự lowercase không?
- Có cho `"  pdf  "` và tự trim không?
- `max_rows=0` được hiểu là “lấy tất cả” hay invalid?
- `include_archived=null` có tương đương missing không?
- Duplicated JSON fields có bị reject trước khi schema chạy không?
- Trường ID dùng Unicode hay chỉ ASCII?
- Unknown fields được reject, ignore hay preserve theo versioning contract?

**Fail closed là lựa chọn mặc định hợp lý cho command APIs.** Nếu tính năng cần backward compatibility thì nên mô tả ngoại lệ tường minh trong contract và có test riêng.

## 4. Anatomy của một validation unit test

Một unit test tốt nên có:

1. **Arrange**: tạo input rõ ràng và validator cần test.
2. **Act**: gọi validator hoặc parser.
3. **Assert**: kiểm kết quả thành công/thất bại, dữ liệu đầu ra hoặc error code chính xác.
4. **Invariant**: nếu invalid, không có type coercion ngầm/side effect; nếu valid, output đúng hợp đồng.
5. **Isolation**: không đọc DB thật, không cần network, không phụ thuộc clock hoặc locale ngoài dự kiến.
6. **Determinism**: cùng input và config cho cùng kết quả; tránh ngẫu nhiên không có seed/replay.

~~~text
Given format="pdf", max_rows=100
When parseExportRequest(...)
Then accept và trả DTO {format:"pdf", max_rows:100}

Given format="shell"
When parseExportRequest(...)
Then reject INVALID_FORMAT
And không gọi business service
~~~

### 4.1. Unit test không nên dựa vào HTTP status

Một pure validator không cần biết `400` hay `422`. Nó có thể trả typed `ValidationError` hoặc `Result<DTO, Issues>`; tầng HTTP mapper quyết định status theo API contract. Viết test HTTP riêng cho mapping.

### 4.2. Đừng chỉ assert “throws”

~~~python
# Quá yếu nếu validator có thể crash vì lỗi bất kỳ.
with pytest.raises(Exception):
    validate_input(value)
~~~

Tốt hơn, assert **loại lỗi kiểm soát hoặc reason code**:

~~~python
with pytest.raises(ValueError, match="INVALID_FORMAT"):
    validate_format("exe")
~~~

Nếu thư viện schema trả một cấu trúc errors, assert field path và public-safe reason, không phụ thuộc raw stack trace.

## 5. Ma trận test cho một field

Ví dụ `format∈{"pdf","csv"}`:

| Nhóm | Input | Kỳ vọng |
| --- | --- | --- |
| Happy path | `"pdf"` | Accept |
| Happy path | `"csv"` | Accept |
| Unknown enum | `"exe"` | Reject |
| Empty | `""` | Reject |
| Wrong case | `"PDF"` | Reject nếu contract exact |
| Surrounding whitespace | `" pdf "` | Reject nếu không normalize |
| Null | `null` | Reject |
| Missing | Không có key | Reject |
| Number | `1` | Reject |
| Boolean | `true` | Reject |
| Array | `["pdf"]` | Reject |
| Object | `{"$ne":null}` | Reject |
| Long string | Hàng nghìn ký tự | Reject trong resource bounds |
| Unicode lookalike | Chữ nhìn giống Latin | Reject nếu exact ASCII enum |
| SQL-like string | Có dấu nháy/semicolon | Reject vì không thuộc enum, không phải denylist |
| OS flag-looking string | `"--version"` | Reject vì không thuộc enum |

Một tập tests an toàn **không cần liệt kê mọi payload tấn công**. Các partition types/ranges/grammar là nguồn bao phủ chính. Các chuỗi đặc biệt chỉ giúp kiểm ranh giới giữa dữ liệu và syntax.

### 5.1. Vì sao test `"exe"` quan trọng hơn chỉ test `"; DROP..."`?

Validation phải từ chối **mọi giá trị không thuộc enum**, không chỉ một danh sách keyword nguy hiểm. Nếu test chỉ dùng payload nổi tiếng, developer có thể vá bằng denylist và vẫn để những input lạ khác đi qua.

### 5.2. Một input hợp lệ không chứng minh operation được phép

`format="pdf"` là valid schema; actor vẫn có thể không được phép xuất báo cáo đó. Unit test validator không được tự nhận là test authorization.

## 6. Equivalence partitioning và boundary value analysis

Với `max_rows` là integer trong [1, 10.000]:

| Partition | Input | Kỳ vọng |
| --- | --- | --- |
| Minimum valid | `1` | Accept |
| Typical valid | `100` | Accept |
| Maximum valid | `10000` | Accept |
| Below minimum | `0` | Reject |
| Negative | `-1` | Reject |
| Above maximum | `10001` | Reject |
| Fraction | `1.5` | Reject |
| String | `"100"` | Reject nếu strict |
| Boolean | `true` | Reject dù Python bool là subclass int |
| Null | `null` | Reject |
| NaN | `NaN` | Reject nếu validator có numeric input trực tiếp |
| Infinity | `Infinity` | Reject |
| Big integer | Số vượt parser-safe range | Reject hoặc theo decimal/bigint contract |

**Lưu ý:** JSON chuẩn không cho token `NaN` hoặc `Infinity`; hai giá trị đó có thể đi từ code nội bộ, parser mở rộng, JavaScript hoặc API không dùng JSON. Test nên phân biệt **raw JSON parser rejection** với **validator nhận runtime object**.

### 6.1. Ranh giới nên được sinh từ contract

Thay vì thử 500 số ngẫu nhiên, dùng `min-1, min, min+1, max-1, max, max+1` để tìm lỗi `<`/`<=` và off-by-one. Sau đó property-based test có thể tìm những trường hợp còn thiếu.

### 6.2. “0 nghĩa là không giới hạn” thường nguy hiểm

Một số APIs gán `limit=0` thành unlimited; nếu business contract không cho, unit test phải reject `0` để tránh query/resource exhaustion.

## 7. Missing, null, empty, false và zero

Đối với một object schema:

~~~json
{
  "format": "pdf",
  "include_archived": false
}
~~~

Một field optional có nhiều trạng thái:

- **Missing**: không có key, có thể áp default tường minh.
- **Present null**: giá trị null; không mặc định tương đương missing.
- **Present false**: Boolean hợp lệ.
- **Present empty string**: string `""`, khác `false`.
- **Present numeric zero**: number `0`, không nên bị coi là missing.
- **Present empty object/array**: type khác, thường invalid.

### 7.1. Test không được biến `"false"` thành `true`

~~~javascript
Boolean("false") === true;
~~~

Do đó, test `include_archived:"false"` là negative case quan trọng. Nếu chuyển sai, hệ thống có thể xuất archived records dù user nghĩ mình yêu cầu không bao gồm.

### 7.2. Không dùng truthiness làm validation

~~~javascript
// ANTI-PATTERN: 0, false, "" bị đồng nhất.
const maxRows = req.body.max_rows || 10000;
~~~

Unit tests phải phân biệt missing với invalid zero và valid false theo từng field. Nếu default chỉ áp khi missing, dùng schema default/undefined semantics được test rõ.

## 8. Object shape và unknown fields

Client có thể gửi:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "pdf",
  "max_rows": 100,
  "include_archived": false,
  "tenant_id": "another_tenant",
  "is_admin": true
}
~~~

Một schema strict nên **reject toàn bộ request** hoặc ít nhất không cho unknown fields tác động model; với command APIs, reject giúp phát hiện sớm client drift và mass assignment.

### 8.1. Những cases cần test

- Unknown top-level key.
- Unknown nested key.
- Input object là array.
- Input object là null.
- Object có inherited properties khi validator nhận JavaScript object trực tiếp.
- Object có prototype-sensitive keys như `__proto__` nếu đi qua library có merge sâu.
- Object có getter hoặc Proxy với side effects (chỉ khi validator thực tế nhận live JS objects; JSON parsing thường tạo plain data).
- Extra fields có tên gần giống server-owned `tenantId`/`tenant_id`.
- Unknown operation discriminator `kind`.

### 8.2. Không coi schema strip unknown fields là xong nếu dùng raw body

Nếu `safeParse` đã strip unknown fields, nhưng business service vẫn dùng `req.body`, unknown fields vẫn có thể đi vào ORM. Unit test của controller/service cần assert **đúng DTO đã parse** được chuyển tiếp.

### 8.3. Vùng tin cậy sau validation không phải “object đã sạch mọi sink”

Một object có đúng shape vẫn chứa values có thể đặc biệt với HTML, SQL hoặc CSV. Điều đó có thể **được phép** ở field tự do như title. Sink-level parameterization/encoding vẫn bắt buộc.

## 9. Nested schemas và cross-field validation

Một yêu cầu phức tạp:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "csv",
  "max_rows": 100,
  "include_archived": false,
  "filters": {
    "date_from": "2026-11-01",
    "date_to": "2026-11-30",
    "tags": ["security", "testing"]
  }
}
~~~

Các tests cần kiểm:

- `filters` có phải đúng object, không array?
- `date_from` và `date_to` có parse đúng ISO date/calendar semantics?
- `date_from <= date_to`?
- `tags` là array of strings, không nested object/operator?
- Độ dài từng tag và số tags tối đa?
- Các key ngoài schema như `filters.$where` bị reject?
- Timezone/UTC policy nhất quán?
- Nếu `format="pdf"`, một số filter có được hỗ trợ không?
- Duplicate tag có được deduplicate, reject hay giữ nguyên?

### 9.1. Domain rules vẫn phải được test riêng

Một date range hợp schema có thể vượt retention window hoặc resource permission. Rule phụ thuộc current report/tenant/actor nên thường ở **domain-policy unit tests** hoặc integration tests, không bắt parser thuần biết database state.

### 9.2. Tránh lẫn normalization và validation

Nếu muốn normalize tags bằng Unicode NFC/lowercase, test **output canonical form** và việc dùng cùng form trong lookup. Đừng tự normalize title, opaque ID hoặc case-sensitive token khi contract không cho.

## 10. Chính sách kiểm thử cần dựa trên invariant

Đối với một validator, định nghĩa ít nhất ba nhóm invariant:

**Acceptance:** mọi value được hợp đồng cho phép phải được chấp nhận và giữ đúng ngữ nghĩa.

**Rejection:** mọi value nằm ngoài miền cho phép bị từ chối bằng lỗi có kiểm soát, không crash/side effect.

**Output integrity:** khi chấp nhận, kết quả là một DTO đúng schema; trường server-managed không thể xuất hiện chỉ vì input có key lạ, và những values được normalize phải theo đúng policy.

Ví dụ:

~~~text
For all accepted ExportRequest:
  format ∈ {"pdf", "csv"}
  1 <= max_rows <= 10000
  include_archived ∈ {true, false}
  report_id matches required ID grammar
  keys are exactly declared keys

For all rejected inputs:
  no domain service invocation
  no raw exception/secret in public error
  no widening of privileges or default to "all reports"
~~~

### 10.1. Invariant làm tests chống lệch implementation

Nếu implementation đổi từ regex sang parser/typed library nhưng vẫn giữ contract, unit tests nên tiếp tục đạt. Nếu behavior đổi ngoài contract, tests phải fail và yêu cầu review, không tự sửa expected values để “cho xanh”.

### 10.2. Đừng suy validation “an toàn” vì tìm thấy từ khóa đặc biệt

Một string có dấu nháy có thể hợp lệ cho title và **phải được chấp nhận**, không bị xóa. Invariant đúng cho title là type/length/content policy, không phải “không chứa ký tự SQL”.

## 11. Sơ đồ test suite theo lớp

~~~mermaid
flowchart TD
    A["Contract / threat model"] --> B["Partitions & boundaries"]
    B --> C["Pure validator unit tests"]
    B --> D["Domain policy unit tests"]
    C --> E["Property / fuzz tests"]
    D --> F["Service spies: no side effects"]
    E --> G["Integration: parser & HTTP"]
    F --> G
    G --> H["DB/OS/HTML sink safety tests"]
    H --> I["Regression + CI"]
    J["Mutation testing"] -. "Measure test sensitivity" .-> C
    J -. "Measure test sensitivity" .-> F
~~~

Unit validation suite là **lớp đầu**: nhanh, deterministic, chạy thường xuyên. Không nên bắt một test validator chạm DB thật rồi tuyên bố nó vẫn là unit test thuần; tùy kiến trúc có thể là component test hoặc integration test.

## 12. Python: viết pure validators dễ test

Ta xây một helper đơn giản để có **hợp đồng rõ** trước khi dùng schema library. Đây là mã minh họa cho unit tests, không cần database/HTTP:

~~~python
import re
from dataclasses import dataclass

REPORT_ID_PATTERN = re.compile(r"^rpt_[A-Za-z0-9_-]{1,48}$")
FORMATS = frozenset({"pdf", "csv"})

@dataclass(frozen=True)
class ExportRequest:
    report_id: str
    format: str
    include_archived: bool
    max_rows: int

class InvalidInput(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

def parse_export_request(raw: object) -> ExportRequest:
    if type(raw) is not dict:
        raise InvalidInput("INVALID_OBJECT")

    required = {"report_id", "format", "max_rows"}
    allowed = required | {"include_archived"}

    if not required.issubset(raw):
        raise InvalidInput("MISSING_FIELD")
    if set(raw) - allowed:
        raise InvalidInput("UNKNOWN_FIELD")

    report_id = raw["report_id"]
    if type(report_id) is not str or not REPORT_ID_PATTERN.fullmatch(
        report_id
    ):
        raise InvalidInput("INVALID_REPORT_ID")

    output_format = raw["format"]
    if type(output_format) is not str or output_format not in FORMATS:
        raise InvalidInput("INVALID_FORMAT")

    max_rows = raw["max_rows"]
    # type(...) is int loại trừ bool trong Python.
    if type(max_rows) is not int or not (1 <= max_rows <= 10000):
        raise InvalidInput("INVALID_MAX_ROWS")

    include_archived = raw.get("include_archived", False)
    if type(include_archived) is not bool:
        raise InvalidInput("INVALID_INCLUDE_ARCHIVED")

    return ExportRequest(
        report_id=report_id,
        format=output_format,
        include_archived=include_archived,
        max_rows=max_rows,
    )
~~~

### 12.1. Lý do chọn thiết kế này

- Input type là `object`, không giả định caller đã cung cấp dict.
- `type(...) is bool` phân biệt strict Boolean với string hoặc integer.
- `type(max_rows) is int` tránh Python `True` bị coi là `1`.
- `fullmatch` kiểm **toàn bộ** `report_id`, không chỉ prefix.
- Unknown keys không được đưa vào DTO.
- `dataclass(frozen=True)` ngăn chỉnh thuộc tính thông thường sau khi parse; các fields đều là primitives bất biến trong ví dụ.
- Error code thuộc **tập do code sinh**; không dùng raw input để tạo message.

### 12.2. Giới hạn của pure validator

Hàm này kiểm **Python objects**, không quyết định raw JSON duplicate-key behavior, encoding, max bytes hoặc HTTP content type. Nó không kiểm actor permission, tenant isolation, SQL safety hay report existence. Những vấn đề này thuộc các ranh giới khác và cần test riêng.

### 12.3. Vì sao không catch mọi exception rồi trả valid default?

Nếu `raw` sai, không nên chuyển sang một `ExportRequest` với `report_id="all"` hay `max_rows=10000`. Trong một command có quyền, **invalid input phải fail closed** thay vì đổi thành yêu cầu nghiệp vụ khác.


## 13. Pytest: kiểm thử bảng dữ liệu cho validator

Table-driven tests làm rõ **các lớp equivalence** và giúp dễ thêm regression khi phát hiện bug.

~~~python
import pytest

VALID_REQUEST = {
    "report_id": "rpt_84ae",
    "format": "pdf",
    "include_archived": False,
    "max_rows": 100,
}

@pytest.mark.parametrize(
    "overrides",
    [
        {"format": "pdf"},
        {"format": "csv"},
        {"max_rows": 1},
        {"max_rows": 10000},
        {"include_archived": True},
        {"include_archived": False},
    ],
)
def test_valid_variants_are_accepted(overrides):
    raw = {**VALID_REQUEST, **overrides}
    parsed = parse_export_request(raw)

    assert parsed.report_id == raw["report_id"]
    assert parsed.format == raw["format"]
    assert parsed.max_rows == raw["max_rows"]
    assert parsed.include_archived is raw["include_archived"]


@pytest.mark.parametrize(
    ("overrides", "expected_code"),
    [
        ({"format": "exe"}, "INVALID_FORMAT"),
        ({"format": ""}, "INVALID_FORMAT"),
        ({"format": "PDF"}, "INVALID_FORMAT"),
        ({"format": " pdf "}, "INVALID_FORMAT"),
        ({"format": None}, "INVALID_FORMAT"),
        ({"format": ["pdf"]}, "INVALID_FORMAT"),
        ({"format": {"$ne": None}}, "INVALID_FORMAT"),
        ({"max_rows": 0}, "INVALID_MAX_ROWS"),
        ({"max_rows": -1}, "INVALID_MAX_ROWS"),
        ({"max_rows": 10001}, "INVALID_MAX_ROWS"),
        ({"max_rows": 1.5}, "INVALID_MAX_ROWS"),
        ({"max_rows": "100"}, "INVALID_MAX_ROWS"),
        ({"max_rows": True}, "INVALID_MAX_ROWS"),
        ({"include_archived": "false"}, "INVALID_INCLUDE_ARCHIVED"),
        ({"include_archived": 0}, "INVALID_INCLUDE_ARCHIVED"),
        ({"include_archived": None}, "INVALID_INCLUDE_ARCHIVED"),
        ({"report_id": ""}, "INVALID_REPORT_ID"),
        ({"report_id": "other_123"}, "INVALID_REPORT_ID"),
        ({"report_id": "rpt_" + "x" * 49}, "INVALID_REPORT_ID"),
    ],
)
def test_invalid_variants_are_rejected(overrides, expected_code):
    raw = {**VALID_REQUEST, **overrides}

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == expected_code


@pytest.mark.parametrize(
    "bad_raw",
    [None, [], {}, "not-an-object", 123, True],
)
def test_invalid_top_level_types_are_rejected(bad_raw):
    with pytest.raises(InvalidInput):
        parse_export_request(bad_raw)
~~~

### 13.1. Điểm khác biệt với các test copy/paste

- `VALID_REQUEST` là fixture nền.
- Từng test chỉ thay **một điều kiện**, giảm ambiguity về nguyên nhân fail.
- Expected error code là **hợp đồng**, không chỉ kiểm validator “ném gì cũng được”.
- Các trường hợp min/max/off-by-one được thể hiện rõ.
- Có test kiểu `True` cho `max_rows` để bắt lỗi `isinstance(True, int)`.

### 13.2. Kiểm missing vs null độc lập

~~~python
def test_missing_optional_boolean_defaults_to_false():
    raw = {
        "report_id": "rpt_84ae",
        "format": "pdf",
        "max_rows": 100,
    }

    parsed = parse_export_request(raw)
    assert parsed.include_archived is False


def test_present_null_boolean_is_rejected():
    raw = {
        "report_id": "rpt_84ae",
        "format": "pdf",
        "max_rows": 100,
        "include_archived": None,
    }

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == "INVALID_INCLUDE_ARCHIVED"


def test_missing_required_field_is_rejected():
    raw = {
        "format": "pdf",
        "max_rows": 100,
    }

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == "MISSING_FIELD"
~~~

### 13.3. Kiểm unknown keys và mass assignment

~~~python
@pytest.mark.parametrize(
    "extra",
    [
        {"tenant_id": "tenant_other"},
        {"is_admin": True},
        {"raw_sql": "SELECT 1"},
        {"requested_by": "another_user"},
        {"kind": "delete_all"},
    ],
)
def test_unknown_fields_are_rejected(extra):
    raw = {**VALID_REQUEST, **extra}

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == "UNKNOWN_FIELD"
~~~

Đừng cho rằng test unknown field chỉ để “làm sạch DTO”. Nó kiểm **không cho client viết những fields do server kiểm soát** nếu một developer về sau vô tình spread raw object vào ORM.

## 14. Property-based testing với Hypothesis

Table-driven tests dựa trên cases con người liệt kê. **Property-based testing** thử nhiều input bằng generator, tìm giá trị biên hoặc tổ hợp mà tác giả chưa nghĩ đến. Nó đặc biệt hữu ích với:

- Unicode, ký tự điều khiển, escape sequences.
- Số nguyên rất lớn, số âm, kiểu sai.
- Nested arrays/objects.
- Chuỗi giống SQL/NoSQL/JSON/CSS syntax.
- Dữ liệu có nhiều cách biểu diễn tương đương.
- Các validator tự viết phải giữ invariant sau normalization.

### 14.1. Invariant: accepted DTO luôn đúng contract

~~~python
from hypothesis import given, strategies as st

@given(
    report_id=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz"
                 "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                 "0123456789_-",
        min_size=1,
        max_size=48,
    ),
    fmt=st.sampled_from(["pdf", "csv"]),
    archived=st.booleans(),
    rows=st.integers(min_value=1, max_value=10000),
)
def test_valid_generated_inputs_preserve_semantics(
    report_id, fmt, archived, rows
):
    raw = {
        "report_id": "rpt_" + report_id,
        "format": fmt,
        "include_archived": archived,
        "max_rows": rows,
    }

    parsed = parse_export_request(raw)

    assert parsed.report_id == raw["report_id"]
    assert parsed.format == fmt
    assert parsed.include_archived is archived
    assert parsed.max_rows == rows
~~~

Ở ví dụ này, generator **chỉ sinh dữ liệu trong contract**. Test kiểm không có normalization bất ngờ hoặc mất thông tin.

### 14.2. Invariant: arbitrary runtime values không tạo crash không kiểm soát

~~~python
@given(
    st.one_of(
        st.none(),
        st.booleans(),
        st.integers(),
        st.floats(allow_nan=True, allow_infinity=True),
        st.text(max_size=300),
        st.lists(st.integers(), max_size=8),
        st.dictionaries(
            keys=st.text(max_size=10),
            values=st.one_of(
                st.none(), st.integers(), st.text(max_size=20)
            ),
            max_size=8,
        ),
    )
)
def test_validator_returns_dto_or_controlled_rejection(value):
    try:
        result = parse_export_request(value)
    except InvalidInput:
        return

    assert isinstance(result, ExportRequest)
    assert result.format in {"pdf", "csv"}
    assert 1 <= result.max_rows <= 10000
~~~

**Chú ý:** Test này không tự đảm bảo mọi invalid value đều bị từ chối; một implementation chấp nhận object không mong muốn nhưng trả DTO hợp lệ theo assertions vẫn có thể lọt. Kết hợp với **negative partitions, exact schema assertions và mutation testing**.

### 14.3. Hypothesis shrink giúp debug

Khi một input làm test fail, framework property-based có thể thu gọn case thành dạng nhỏ hơn dễ hiểu. Lưu ví dụ đã tìm được thành **regression unit test có tên rõ**, không dựa vào một seed ngẫu nhiên nhất thời để bảo vệ mãi mãi.

### 14.4. Bounded generation

Không sinh chuỗi gigabytes hoặc objects vô hạn khi unit test validator. Áp max sizes/depth và test resource limits ở suite riêng; fuzzing không kiểm soát có thể gây DoS cho chính CI runner.

## 15. TypeScript với Zod: khai báo strict runtime schema

TypeScript interfaces bị xóa ở runtime; không thể thay input validation bằng `as ExportRequest`.

~~~typescript
import { z } from "zod";

export const ExportRequestSchema = z.object({
  report_id: z.string().regex(/^rpt_[A-Za-z0-9_-]{1,48}$/),
  format: z.enum(["pdf", "csv"]),
  include_archived: z.boolean().default(false),
  max_rows: z.number().int().min(1).max(10000),
}).strict();

export type ExportRequest = z.infer<
  typeof ExportRequestSchema
>;

export function parseExportRequest(raw: unknown): ExportRequest {
  return ExportRequestSchema.parse(raw);
}
~~~

### 15.1. Policy cụ thể của schema

- `.strict()` từ chối unknown object keys ở top-level.
- `format` là exact enum; không lowercase/trim ngầm.
- `include_archived` vắng mặt được default thành Boolean `false`; present `null` không hợp lệ.
- `max_rows` là number nguyên, trong range; không nhận string.
- `report_id` phải full-match pattern.
- Cần giới hạn JSON body bytes/depth ở transport; schema không thay resource budgets.
- Nếu có nested objects, định nghĩa nested `.strict()` tương ứng.
- Với số nguyên lớn hơn JavaScript safe range, phải chọn wire semantics khác; không cố ép `number` mất độ chính xác.

### 15.2. Tên API có thể phụ thuộc phiên bản thư viện

Ví dụ mô tả hành vi cần đạt trên Zod; khi dùng production, kiểm API/strictness theo **phiên bản đã pin** và cấu hình runtime thực. Bài này không chạy test/benchmark trực tiếp với dependency phiên bản cụ thể.

## 16. Vitest: positive/negative table-driven tests

Một ví dụ giả định `ExportRequestSchema` được import từ module ở mục 15:

~~~typescript
import { describe, expect, it } from "vitest";
import { ExportRequestSchema } from "./export-schema";

const valid = {
  report_id: "rpt_84ae",
  format: "pdf",
  include_archived: false,
  max_rows: 100,
};

describe("ExportRequestSchema", () => {
  it.each([
    ["pdf", "pdf"],
    ["csv", "csv"],
  ])("accepts format %s", (_label, format) => {
    const result = ExportRequestSchema.safeParse({
      ...valid,
      format,
    });

    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.data.format).toBe(format);
    }
  });

  it.each([
    ["unknown enum", { format: "exe" }],
    ["wrong case", { format: "PDF" }],
    ["array", { format: ["pdf"] }],
    ["NoSQL-style object", { format: { $ne: null } }],
    ["boolean string", { include_archived: "false" }],
    ["negative max_rows", { max_rows: -1 }],
    ["zero max_rows", { max_rows: 0 }],
    ["fractional max_rows", { max_rows: 2.5 }],
    ["numeric string", { max_rows: "100" }],
    ["admin field", { is_admin: true }],
    ["tenant field", { tenant_id: "other" }],
    ["null Boolean", { include_archived: null }],
  ])("rejects %s", (_description, badFields) => {
    const result = ExportRequestSchema.safeParse({
      ...valid,
      ...badFields,
    });

    expect(result.success).toBe(false);
  });

  it("fills only documented optional default", () => {
    const { include_archived: _ignored, ...withoutOptional } = valid;

    const result = ExportRequestSchema.safeParse(
      withoutOptional
    );

    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.data.include_archived).toBe(false);
    }
  });

  it("does not silently normalize format", () => {
    expect(
      ExportRequestSchema.safeParse({
        ...valid,
        format: " pdf ",
      }).success
    ).toBe(false);
  });
});
~~~

### 16.1. Những điều test này **không** chứng minh

- Controller thực sự gọi validator khi nhận HTTP.
- Tenant ID không bị đưa vào DB query từ raw body ở tầng khác.
- ORM dùng binding/transaction và authorization scope.
- Input trong một title không bị XSS khi render.
- Webhook/queue consumer dùng đúng schema.
- Unit tests không thay các **integration/security tests** tương ứng.

### 16.2. Tránh test implementation với casts

Một test TypeScript có thể dùng `unknown` để đưa invalid values vào schema; không nên “lách” kiểu bằng `as ExportRequest` rồi pass raw object thẳng vào service để khẳng định service an toàn.

## 17. Go: unit test bảng cho parser/validator

Go thường khai báo struct cho input. Lưu ý `encoding/json` parse sang Go types; `DisallowUnknownFields` giúp reject những key ngoài contract, nhưng **không tự reject duplicate keys** và có behavior key matching theo phiên bản/cấu hình.

Ví dụ một pure validator không cần HTTP:

~~~go
package export

import (
    "errors"
    "regexp"
)

type Request struct {
    ReportID       string
    Format         string
    IncludeArchived bool
    MaxRows        int
}

var reportID = regexp.MustCompile(
    "^rpt_[A-Za-z0-9_-]{1,48}$",
)

func Validate(req Request) error {
    if !reportID.MatchString(req.ReportID) {
        return errors.New("INVALID_REPORT_ID")
    }

    if req.Format != "pdf" && req.Format != "csv" {
        return errors.New("INVALID_FORMAT")
    }

    if req.MaxRows < 1 || req.MaxRows > 10000 {
        return errors.New("INVALID_MAX_ROWS")
    }

    return nil
}
~~~

Test:

~~~go
package export

import "testing"

func TestValidate(t *testing.T) {
    tests := []struct {
        name    string
        format  string
        maxRows int
        wantErr bool
    }{
        {"valid minimum", "pdf", 1, false},
        {"valid maximum", "csv", 10000, false},
        {"invalid format", "exe", 100, true},
        {"uppercase rejected", "PDF", 100, true},
        {"zero rejected", "pdf", 0, true},
        {"too large", "pdf", 10001, true},
    }

    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            err := Validate(Request{
                ReportID: "rpt_84ae",
                Format: tt.format,
                MaxRows: tt.maxRows,
            })
            if (err != nil) != tt.wantErr {
                t.Fatalf(
                    "Validate() err=%v, wantErr=%v",
                    err, tt.wantErr,
                )
            }
        })
    }
}
~~~

### 17.1. Test Go struct không chứng minh wire types

Một Go field `int` không thể nhận floating-point value **sau khi đã là struct**, nhưng JSON deserializer có thể xử lý missing/null/unknown fields theo cách khác. Viết test riêng cho **Decode + Validate**: invalid numeric JSON, unknown field, multiple JSON values, duplicate keys, data limits.

### 17.2. Missing Boolean cần policy riêng

Một field `bool` trong Go khi vắng mặt mặc định `false`. Nếu contract phân biệt missing và explicit false, dùng pointer hoặc custom decoder/presence tracking; pure struct validator không thể khôi phục thông tin đã mất.

### 17.3. Tránh kiểm regex do test tự sao chép

Nếu test cũng dùng cùng regexp constant từ production để tạo expected, một bug trong regex có thể khiến cả code và test “đồng ý sai”. Dùng **contract-driven expected values** đã được review, không tính expected bằng chính logic đang test.

## 18. Java/Jakarta Bean Validation: kiểm cả annotation và invocation

Một DTO có validation annotations:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record ExportInput(
    @NotBlank
    @Pattern(regexp = "^rpt_[A-Za-z0-9_-]{1,48}$")
    String reportId,

    @NotNull
    @Pattern(regexp = "^(pdf|csv)$")
    String format,

    @NotNull
    Boolean includeArchived,

    @NotNull
    @Min(1)
    @Max(10000)
    Integer maxRows
) {}
~~~

Ví dụ JUnit 5 với một `Validator` được cấu hình từ Jakarta Validation provider:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

class ExportInputValidationTest {
    private final Validator validator =
        Validation.buildDefaultValidatorFactory()
            .getValidator();

    @Test
    void acceptsValidInput() {
        var input = new ExportInput(
            "rpt_84ae", "pdf", false, 100
        );
        assertTrue(validator.validate(input).isEmpty());
    }

    @Test
    void rejectsUnsupportedFormat() {
        var input = new ExportInput(
            "rpt_84ae", "exe", false, 100
        );
        assertFalse(validator.validate(input).isEmpty());
    }

    @Test
    void rejectsBoundaryOutsideRange() {
        var input = new ExportInput(
            "rpt_84ae", "pdf", false, 10001
        );
        assertFalse(validator.validate(input).isEmpty());
    }

    @Test
    void rejectsMissingBoolean() {
        var input = new ExportInput(
            "rpt_84ae", "pdf", null, 100
        );
        assertFalse(validator.validate(input).isEmpty());
    }
}
~~~

### 18.1. Annotation không có hiệu lực nếu không chạy validator

Một record được tạo qua constructor hoặc Jackson không tự động invoke Bean Validation trừ khi framework/handler gọi `Validator.validate` hoặc đã cấu hình integration phù hợp. Viết test ở adapter/controller layer để chứng minh validation thực sự được kích hoạt.

### 18.2. Deserialization là ranh giới khác

Các quyết định reject unknown JSON keys, duplicate properties, polymorphic type metadata, null/missing default cần được kiểm ở Jackson/ObjectMapper configuration. Bean Validation chạy **sau deserialization**, không thể sửa mọi parser risk.

### 18.3. Closed-resource cleanup trong test

Ví dụ tạo ValidatorFactory trực tiếp cho ngắn gọn. Trong suite thật, nên quản lý lifecycle/close của factory theo test framework hoặc DI container, tránh tạo factory mới cho từng test gây tốn tài nguyên.


## 19. Parser tests khác pure validation tests

Một pure validator có thể chỉ nhận Python `dict` hoặc TypeScript `object`. Nhưng dữ liệu thực tế đến từ **bytes**:

~~~text
HTTP bytes
  -> HTTP body reader
  -> Content-Type / charset
  -> JSON parser
  -> runtime object
  -> schema validator
  -> typed DTO
~~~

Nếu bytes bị giải mã sai hoặc hai parser đọc khác nhau, unit test chỉ gọi `parse_export_request({ ... })` không thấy được vấn đề.

### 19.1. Test theo từng lớp riêng biệt

| Lớp | Input | Test |
| --- | --- | --- |
| Pure validator | Runtime object | Types, range, enum, unknown keys |
| JSON decoder wrapper | Raw JSON bytes | Malformed JSON, duplicate keys, encoding |
| HTTP adapter | Headers + body stream | Content-Type, byte limits, authentication order |
| End-to-end | HTTP request thật | Handler thực sự dùng DTO, không raw body |

### 19.2. Duplicate JSON keys

~~~json
{
  "format": "pdf",
  "format": "csv"
}
~~~

Nhiều parsers thường giữ last value, nhưng đó **không phải hợp đồng nhất quán giữa mọi môi trường**. Nếu API yêu cầu một cách hiểu duy nhất, cân nhắc reject duplicate object members ở parser/adapter layer.

Pure schema unit test **không thể phát hiện duplicate keys** sau khi JSON parser đã mất thông tin. Cần test với **raw bytes**, không chỉ object fixture.

### 19.3. JSON null và parser options

Một parser có thể:

- Map JSON `null` thành `None`/`null`/`nil`.
- Cho phép key names matching case-insensitively.
- Có default/coercion cho missing fields.
- Chấp nhận non-standard values như `NaN` ở một số configs.
- Dùng polymorphic deserialization có type metadata.

Unit tests phải đặt đúng nơi **hành vi đó phát sinh**. Đừng gán false sense of security cho pure validator.

### 19.4. Content-Type và body size là adapter obligations

Schema unit test không cần giả lập một HTTP stream vô hạn. HTTP integration tests phải chứng minh request vượt bytes budget bị reject trước khi parse/allocate quá nhiều memory, với response phù hợp API contract.

## 20. Canonicalization: test cả input gốc và output chuẩn

**Canonicalization** là thay đổi biểu diễn theo chính sách để cùng một giá trị ngữ nghĩa có một dạng chuẩn. Một số fields cần NFC Unicode, lowercase mã sản phẩm hoặc URL normalization; những fields khác **không nên bị sửa**.

### 20.1. Chọn field semantics trước khi normalize

| Field | Policy minh họa | Unit tests |
| --- | --- | --- |
| Report ID | ASCII opaque, exact | Reject Unicode lookalike, không lowercase |
| Display title | Unicode text giữ nguyên | Preserve text, validate length |
| Currency code | Enum uppercase `VND`/`USD` | Reject lowercase hoặc alias nếu contract không cho |
| Email | Chính sách riêng có giải thích | Test domain/local-part case & Unicode |
| URL | Parse rồi kiểm scheme/host/path | Test canonical origin, percent encoding |
| Filename | Không dùng làm storage path | Test normalization/traversal ở adapter |
| Date/time | ISO-8601 + timezone policy | Test DST/offset và cross-field |

### 20.2. Idempotence của canonicalization

Nếu `canonicalize(x)` được định nghĩa đúng, thường mong muốn:

~~~text
canonicalize(canonicalize(x)) == canonicalize(x)
~~~

Unit test có thể sử dụng property-based inputs để xác minh **idempotence** cho fields được normalize. Nhưng không giả định mọi API normalize đều idempotent nếu contract thực tế khác; cần định nghĩa trước.

### 20.3. Test “validate một version, dùng version khác”

Anti-pattern:

~~~python
normalized = normalize_identifier(raw_id)
validate_identifier(normalized)
service.use(raw_id)  # Vẫn dùng bản cũ.
~~~

Controller/service test cần assert **chính normalized validated value** được chuyển tiếp. Nếu field là security identity, lookup và authorization phải cùng canonical representation, tránh kiểm một ID rồi thao tác ID khác.

### 20.4. Test double decoding

Giả sử một URL path chứa percent escapes. Proxy decode một lần, app decode thêm lần nữa khiến separators/traversal semantics đổi sau validation. Test raw protocol/adapter boundary với những biểu diễn cần thiết, và xác minh **một bước decode có trách nhiệm rõ**, không “thử decode cho đến khi hết escapes”.

## 21. Unicode và ký tự điều khiển

Input validation không được mặc định “ASCII-only = an toàn nhất” cho mọi field. Một title tiếng Việt hợp lệ có thể chứa dấu, emoji hoặc dấu nháy. Nhưng một opaque token có thể được quy định **ASCII grammar** để tránh ambiguity.

### 21.1. Các nhóm cần test

- Tiếng Việt có dấu và Unicode NFC/NFD.
- Emoji/multi-codepoint grapheme clusters.
- Zero-width joiners và combining marks.
- Unicode bidirectional controls nếu ứng dụng quan tâm spoofing.
- NUL, CR, LF, tab và form feed.
- Unicode code points nhìn giống ASCII.
- Invalid UTF-8/UTF-16 surrogate behavior ở parser.
- Chuỗi cực dài theo **bytes**, code points và grapheme count.

### 21.2. “Length” là gì?

Một framework `length` có thể đếm UTF-16 code units (JavaScript), code points (Python strings) hoặc bytes. Nếu business giới hạn “200 ký tự người dùng nhìn thấy”, cần định nghĩa rõ grapheme counting và test đúng library/runtime. Đối với bảo vệ tài nguyên, vẫn cần **byte-size limits** ở transport.

### 21.3. Không gộp Unicode test thành SQL injection denylist

Một title chứa `O'Brien` hoặc `</div>` có thể là business data hợp lệ. Validator có thể cho phép chúng; unit test đảm bảo dữ liệu được giữ nguyên, còn **SQL/HTML sinks** phải dùng binding/encoding đúng context. Nếu team tự xóa các ký tự đó để tests qua, có thể là sai business contract.

## 22. Cross-field validation và conditional rules

Một số input chỉ hợp lệ khi các fields kết hợp đúng.

Ví dụ:

~~~json
{
  "format": "csv",
  "include_archived": false,
  "max_rows": 100,
  "date_from": "2026-11-01",
  "date_to": "2026-11-30"
}
~~~

Các rule có thể là:

- `date_from` và `date_to` phải cùng xuất hiện.
- `date_from <= date_to` theo calendar/timezone policy.
- `format="pdf"` có thể áp `max_rows<=500` (nếu nghiệp vụ quy định).
- `include_archived=true` cần authorization, không chỉ Boolean hợp kiểu.
- `max_rows` không được vượt quota theo gói dịch vụ.
- Nếu có `cursor` thì `offset` không được đồng thời xuất hiện.

### 22.1. Test mỗi cặp biên

Nếu A yêu cầu B:

| A | B | Kỳ vọng |
| --- | --- | --- |
| Absent | Absent | Accept nếu không bắt buộc |
| Present | Absent | Reject |
| Absent | Present | Reject |
| Present valid | Present valid | Accept |
| Present invalid | Present valid | Reject |
| Present valid | Present invalid | Reject |

Đừng chỉ test happy path “cả hai fields đầy đủ”, vì lỗi thường nằm ở **tổ hợp vắng mặt/null**.

### 22.2. Test rule theo chính sách, không theo thứ tự if

Nếu validator có nhiều lỗi cùng lúc, API có thể trả first error hoặc danh sách errors tùy contract. Tests không nên phụ thuộc vào thứ tự traversal nội bộ nếu không công bố thứ tự ấy; chỉ assert tập field/reason codes được phép.

### 22.3. Domain state checks cần fake hoặc DB test

Nếu `report.status="archived"` ảnh hưởng permission, tách policy function nhận typed `Actor` và `Report` rồi unit test ma trận roles/states; đồng thời integration test query scope và race conditions. Một schema không biết trạng thái DB thì không thể đảm bảo rule này.

## 23. Validation và authorization phải test độc lập

**Đúng kiểu** không phải **được phép thực hiện**.

Ví dụ `report_id="rpt_84ae"` đúng pattern, nhưng có thể thuộc tenant B. Input validation test đạt nhưng security goal thất bại nếu service load report bằng unscoped query.

### 23.1. Phân công test rõ ràng

- Schema unit: ID chỉ là string đúng grammar.
- Authorization policy unit: actor role/tenant/action/resource cho phép hay không.
- Repository integration: query có `tenant_id`/owner predicates phù hợp.
- HTTP integration: user tenant A yêu cầu ID tenant B không lộ dữ liệu B.
- Side-effect integration: denied mutation không ghi DB/outbox.

### 23.2. Actor/tenant không nên có trong client DTO

Nếu input có `tenant_id` nhưng contract không cho, schema unit test phải reject. Business service lấy tenant từ **trusted identity context**, không từ body. Một actor có `tenant_id` hợp lệ vẫn phải có membership/role đã xác minh theo authentication architecture.

### 23.3. Validation không thay rate limiting

Một request có schema đúng vẫn có thể được gửi hàng nghìn lần. Rate/quota/abuse controls kiểm tại API/job layer, không chỉ trong field validator.

## 24. SQL injection: unit tests đúng ranh giới

Một field search text có thể hợp lệ dù chứa dấu nháy hoặc dấu chấm phẩy. Validation **không nên biến thành SQL keyword denylist** trừ khi business grammar thật sự cần giới hạn.

~~~python
# Ví dụ giá trị business hợp lệ.
title = "O'Brien's monthly report"
~~~

Để chống SQL injection:

~~~python
cursor.execute(
    """
    UPDATE reports
    SET title = %s
    WHERE id = %s AND tenant_id = %s
    """,
    (title, report_id, actor.tenant_id),
)
~~~

### 24.1. Unit validator test nên kiểm gì?

Nếu `title` cho phép Unicode và dấu nháy, test rằng validator **giữ nguyên title** và áp đúng min/max length. Không reject `'` chỉ vì SQL syntax.

Nếu `sort_key` là enum cấu trúc SQL, test chỉ chấp nhận keys như `created_desc`, `name_asc`; business sẽ map sang **trusted literal columns/directions**.

### 24.2. Parameterization test ở repository layer

Có thể dùng fake cursor để capture query và params:

~~~python
class RecordingCursor:
    def __init__(self):
        self.calls = []

    def execute(self, statement, params):
        self.calls.append((statement, params))


def update_report_title(cursor, *, actor, report_id, title):
    cursor.execute(
        """
        UPDATE reports SET title = %s
        WHERE id = %s AND tenant_id = %s
        """,
        (title, report_id, actor.tenant_id),
    )
~~~

Test:

~~~python
from types import SimpleNamespace

def test_sql_uses_parameters_not_value_interpolation():
    cursor = RecordingCursor()
    actor = SimpleNamespace(tenant_id="tenant_a")
    title = "O'Brien; still just a title"

    update_report_title(
        cursor,
        actor=actor,
        report_id="rpt_84ae",
        title=title,
    )

    sql, params = cursor.calls[0]
    assert title not in sql
    assert params == (title, "rpt_84ae", "tenant_a")
    assert "tenant_id = %s" in sql
~~~

**Cảnh báo:** Fake-cursor test kiểm structure ở mức code, **không bảo đảm driver/DB thực thi an toàn** hoặc đúng authZ/RLS. Cần database-backed integration tests trên engine/version/role thật.

### 24.3. Sai lầm: validator “test chống injection” chỉ bằng lỗi SQL

Nếu attacker input làm query trả dữ liệu trái quyền mà không ném SQL error, error-response test vẫn xanh. Cần assert actual selected rows/affected rows và tenant isolation ở integration level.

## 25. NoSQL operator injection: kiểm exact scalar type

Một MongoDB-like query nhận:

~~~javascript
db.collection("users").findOne({
  username: request.username
});
~~~

Nếu `request.username` không được kiểm type, object có cấu trúc query operator có thể làm query semantics khác với ý định.

### 25.1. Unit validation negative case

~~~javascript
const candidates = [
  { $ne: null },
  { $gt: "" },
  ["alice"],
  null,
  123,
];

for (const candidate of candidates) {
  const result = UsernameSchema.safeParse(candidate);
  if (result.success) {
    throw new Error("Validator accepted non-string username");
  }
}
~~~

`UsernameSchema` là schema giả định kiểm string/length/grammar, không được định nghĩa trong đoạn này. Ví dụ minh họa **expected rejection**, không phải test harness hoàn chỉnh.

### 25.2. Repository query vẫn phải do code tạo

~~~javascript
const username = UsernameSchema.parse(rawUsername);

const user = await db.collection("users").findOne({
  username: { $eq: username },
  tenantId: trustedActor.tenantId,
});
~~~

`$eq` là literal operator do code chọn; `username` là scalar. Nhưng filter còn cần tenant/role scope và quyền DB phù hợp.

### 25.3. Không dùng một NoSQL object validator chung cho arbitrary filters

Nếu sản phẩm chỉ tìm username, reject raw `filter` objects. Nếu hỗ trợ lọc động thật, hãy tạo typed DSL với allowlisted fields/operators và depth/cost caps; unit test cả expression grammar thay vì chỉ field type.

## 26. OS command và argument injection: enum test phải bảo vệ interface

Một API cho chọn export format không nên dùng string do client gửi làm shell syntax:

~~~python
# ANTI-PATTERN:
os.system("export-tool --format " + raw_format)
~~~

Bên cạnh `format∈{"pdf","csv"}`, adapter thực thi phải **không dùng shell** và cố định executable/argv:

~~~python
import subprocess

FLAGS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def run_export_tool(fmt: str, source_path: str):
    flag = FLAGS[fmt]  # fmt đã validate ở boundary.
    subprocess.run(
        ["/usr/local/bin/export-tool", flag, "--", source_path],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

Executable và flags trên là **minh họa**; công cụ thực tế phải hỗ trợ `--` và cách biểu diễn options được xác minh theo documentation.

### 26.1. Validator unit tests

- Accept `pdf` và `csv`.
- Reject `--help`, empty string, whitespace, unknown format.
- Reject object/array/number thay string.
- Nếu code có `source_path` input, không nhận arbitrary raw path khi business chỉ cần asset ID.
- Không cố sửa `"--help"` thành một format valid.

### 26.2. Adapter unit test bằng mock subprocess

Test rằng helper nhận đúng **argv array**, `shell=False`, fixed executable, timeout. Fake tool không chạy process thật; integration test riêng có thể chạy trong sandbox với binary thật.

### 26.3. Validation không ngăn mọi argument injection

Ngay cả khi `shell=False`, một chương trình có thể hiểu argument bắt đầu `-` là option. Dùng fixed flag mapping, position-independent options hoặc `--` khi tool hỗ trợ; kiểm contract của binary.

## 27. LDAP, XPath và template contexts

### 27.1. LDAP filter

Một username có thể chứa `*`, `(`, `)` hoặc backslash. Nếu hợp đồng username chỉ cho ASCII letters/digits/underscore, validator unit test reject ký tự ngoài grammar. Nếu business cho phép Unicode/tên đặc biệt, ứng dụng vẫn phải escape **LDAP filter value** theo đúng grammar, khác escaping của LDAP DN.

### 27.2. XPath

Nếu một field đi vào XPath literal, cần variable binding hoặc literal serializer phù hợp; test unit literal serializer bảo vệ quotes. Unit validator không nên xóa mọi dấu nháy trong một tên người dùng chỉ vì XPath parser có cú pháp dùng quotes.

### 27.3. Template injection

Nếu API nhận `template_key` trong registry:

~~~text
template_key ∈ {"invoice_standard", "invoice_compact"}
~~~

Unit test reject arbitrary template source, path hoặc class name. Domain code chọn template **cố định đã được deploy**, truyền user text làm variables. Test template/output layer riêng đảm bảo autoescape đúng HTML context.

### 27.4. Input có thể hợp lệ nhưng template sink vẫn lỗi

Một display name chứa `{{ ... }}` hoặc `<...>` có thể là plain text hợp lệ. Nếu code đưa nó vào template **source** thay vì variable, có nguy cơ template injection/XSS. Unit validation test không chứng minh template compiler an toàn.

## 28. HTML, JavaScript, CSS, URL và CSV: không “chữa” injection bằng denylist

Ví dụ một mô tả hợp lệ:

~~~text
A < B, O'Brien, a:b, "quoted text"
~~~

Không nhất thiết phải reject tất cả dấu `<`, `>`, `'`, dấu hai chấm hay quotes. Hướng đúng là:

| Output sink | Phòng vệ tại sink |
| --- | --- |
| HTML text | Template context encoding hoặc DOM `textContent` |
| HTML attribute | Quoted attribute + encoding đúng context |
| JavaScript source | Không sinh source động; dùng JSON/data binding |
| CSS identifier | `CSS.escape` cho selector identifier |
| CSS property | Typed allowlist, CSSOM property APIs |
| URL component | URLSearchParams/percent encoding đúng phần |
| Redirect URL | Scheme/origin/route allowlist |
| CSV/spreadsheet | Formula injection mitigation theo consumer |
| Log | Structured serialization + length/redaction |
| PDF/HTML renderer | Content sanitization, resource/network policy |

### 28.1. Unit tests cho output encoder khác validation tests

Một unit test `validateTitle` có thể chứng minh text nằm trong limit; unit test `escapeHtmlText` chứng minh đúng escaping khi dùng HTML text. Một browser integration test mới kiểm DOM thực tế, CSP hoặc sanitizer behavior. Đừng gộp mọi thứ thành một “safeString” generic.

### 28.2. CSV formula injection không phải SQL injection

Một input bắt đầu `=`, `+`, `-` hoặc `@` có thể bị spreadsheet software diễn giải thành công thức, tùy sản phẩm/consumer. Nếu hệ thống xuất CSV cho spreadsheet, cần test riêng **cell serialization/formula mitigation**, không chỉ schema cho trường text.

### 28.3. URL allowlist không chỉ là escaping

Một URL được encode đúng vẫn có thể trỏ tới origin không được phép. Test URL policy cho scheme, origin, credentials, redirect và resource ownership theo tính năng. Với backend fetch, thêm SSRF/network egress tests ở adapter/integration level.


## 29. Prompt injection: kiểm thử schema của tool actions

LLM có thể đề xuất action sau khi đọc văn bản từ email, tài liệu hoặc web:

~~~json
{
  "kind": "export_report",
  "arguments": {
    "report_id": "rpt_84ae",
    "format": "pdf",
    "max_rows": 100
  }
}
~~~

**Model output không phải quyền thực thi.** Unit validation tests cần kiểm:

- `kind` thuộc registry mà server triển khai.
- `arguments` có schema riêng cho từng `kind`.
- Unknown kind, field, nested operator object, raw shell/SQL commands bị reject.
- ID/enum/range đúng contract; object rỗng hoặc thiếu field phải fail.
- Validation thành công **chưa xác nhận ý định hợp lệ hay actor có quyền**.
- Authorization, approval và quotas thuộc tầng tool executor/policy tiếp theo.

Một schema minh họa với Zod:

~~~typescript
import { z } from "zod";

const ToolActionSchema = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("export_report"),
    arguments: z.object({
      report_id: z.string().regex(
        /^rpt_[A-Za-z0-9_-]{1,48}$/
      ),
      format: z.enum(["pdf", "csv"]),
      max_rows: z.number().int().min(1).max(10000),
    }).strict(),
  }).strict(),
]);

const invalidActions = [
  { kind: "delete_everything", arguments: {} },
  {
    kind: "export_report",
    arguments: {
      report_id: "rpt_84ae",
      format: "pdf",
      max_rows: 100,
      tenant_id: "other",
    },
  },
  {
    kind: "export_report",
    arguments: {
      report_id: { $ne: null },
      format: "pdf",
      max_rows: 100,
    },
  },
];

for (const action of invalidActions) {
  if (ToolActionSchema.safeParse(action).success) {
    throw new Error("Malformed action accepted");
  }
}
~~~

Đoạn ví dụ chỉ validate dữ liệu, **không gọi tool**. Tool executor phải xác minh actor/tenant/resource, không dynamic import arbitrary class từ `kind` hoặc tin instructions do nguồn ngoài chèn vào prompt.

## 30. Validation trước side effects: fake và spy

Một pure validator đúng vẫn vô ích nếu controller tạo job/ghi DB **trước khi gọi validator**. Cần test tầng service với fake side-effecting collaborator.

~~~python
class RecordingExportService:
    def __init__(self):
        self.calls = []

    def submit(self, request, actor):
        self.calls.append((request, actor))
        return {"job_id": "job_test_123"}


def handle_export(raw_body, actor, service):
    dto = parse_export_request(raw_body)
    return service.submit(dto, actor)
~~~

Unit tests:

~~~python
def test_invalid_request_does_not_call_service():
    service = RecordingExportService()
    actor = object()
    bad = {
        "report_id": "rpt_84ae",
        "format": "unknown",
        "max_rows": 100,
    }

    with pytest.raises(InvalidInput):
        handle_export(bad, actor, service)

    assert service.calls == []


def test_success_passes_validated_dto_not_raw_body():
    service = RecordingExportService()
    actor = object()
    raw = {
        "report_id": "rpt_84ae",
        "format": "pdf",
        "max_rows": 100,
    }

    result = handle_export(raw, actor, service)

    assert result == {"job_id": "job_test_123"}
    assert len(service.calls) == 1

    dto, actual_actor = service.calls[0]
    assert isinstance(dto, ExportRequest)
    assert dto.include_archived is False
    assert actual_actor is actor
    assert dto is not raw
~~~

### 30.1. Phải test fail-closed fallback

Nếu validator ném lỗi, không được catch rồi chọn `report_id="all"` hoặc `include_archived=true` để tiếp tục. Unit test nên assert cả **không có calls** lẫn **error classification**; không chỉ assert có exception.

### 30.2. Spy không thay database integration

Fake chứng minh một code path không gọi một dependency, nhưng middleware/hook khác vẫn có thể tạo side effect. Integration tests kiểm DB rows, outbox, file artifacts, external HTTP, queue deliveries và rollback.

### 30.3. Validation staging khác business effect

Upload có thể cần temporary/quarantine file để parse. Hợp đồng nên phân biệt **staging có giới hạn và cleanup** với publish hoặc import nghiệp vụ. Test cả cleanup trên error paths.

## 31. Unit test public-safe validation errors

Raw validation exceptions có thể chứa input mà caller đã gửi, PII, URL secrets hoặc text gây XSS ở frontend. Tạo **error codes** và field identifiers đã allowlist:

~~~python
class ValidationIssue(Exception):
    def __init__(self, field: str, reason: str):
        super().__init__("INVALID_REQUEST")
        self.field = field
        self.reason = reason

PUBLIC_FIELDS = frozenset({
    "report_id", "format", "include_archived", "max_rows",
})
PUBLIC_REASONS = frozenset({
    "REQUIRED", "WRONG_TYPE", "OUT_OF_RANGE",
    "UNSUPPORTED_VALUE", "INVALID_FORMAT",
})

def public_issue(issue: ValidationIssue):
    if issue.field not in PUBLIC_FIELDS:
        return {"code": "INVALID_REQUEST"}
    if issue.reason not in PUBLIC_REASONS:
        return {"code": "INVALID_REQUEST"}
    return {
        "code": "INVALID_REQUEST",
        "field": issue.field,
        "reason": issue.reason,
    }


def test_unknown_field_error_does_not_leak():
    issue = ValidationIssue(
        "TEST_INTERNAL_SECRET_FIELD",
        "TEST_INTERNAL_EXCEPTION",
    )
    result = public_issue(issue)
    assert result == {"code": "INVALID_REQUEST"}
    assert "TEST_INTERNAL_SECRET_FIELD" not in str(result)
~~~

- Tests chỉ dùng **synthetic sentinels**, không đưa real secrets/PII vào fixtures.
- Public `message` nên từ mapping cố định theo error code, không raw `str(exc)`.
- API/GraphQL error response tests còn phải kiểm HTTP status/content type/headers, `extensions`, encoding và proxy/middleware errors — không thuộc một pure validator.
- Structured logging và correlation IDs phải được kiểm riêng, kể cả khi public body an toàn.

## 32. Mutation testing đo độ nhạy của suite

Mutation testing tạo những biến thể **cố ý sai** của validator để xem tests có phát hiện được không:

1. `max_rows <= 10000` đổi thành `< 10000`.
2. `max_rows >= 1` đổi thành `>= 0`.
3. Bỏ exact type check, để `true` làm `1` trong Python.
4. Chấp nhận mọi `format` không thuộc enum.
5. Thay `fullmatch` bằng `match`.
6. Bỏ reject unknown fields.
7. Lowercase/trim `format` ngoài contract.
8. Đổi default optional từ false thành true.
9. Bỏ nested field constraints.
10. Pass raw body thay validated DTO.
11. Catch validation failure rồi dùng default quyền rộng.
12. Cho unknown LLM tool `kind` chạy arbitrary handler.

Một mutation còn sống cho biết test suite có thể **thiếu assertion có ý nghĩa**, không nhất thiết toàn hệ thống đã bị lỗ hổng. Ưu tiên security-relevant mutations và kiểm theo contract, không buộc test phụ thuộc từng dòng implementation.

### 32.1. Test yếu có thể “xanh” vô nghĩa

~~~python
# Không chứng minh validation đúng.
def test_validator_exists():
    assert callable(parse_export_request)
~~~

Tốt hơn là test min/max, types, DTO output, error codes và no side effect — những tests này sẽ fail khi logic bị nới.

### 32.2. Mutation testing không thay code review

Những vulnerabilities do query construction, storage role hoặc race conditions có thể không được tool mutation mô phỏng. Vẫn cần threat modeling, sink-level tests và integration testing.

## 33. Test smells và false confidence

| Dấu hiệu | Vì sao nguy hiểm | Hướng cải thiện |
| --- | --- | --- |
| Chỉ test happy path | Bỏ type/unknown/boundary errors | Table-driven negative matrix |
| Test dùng lại regex production để tính expected | Code và test có thể cùng sai | Expected dựa trên contract |
| Chỉ assert `throws Exception` | Có thể fail vì thiếu field khác | Giữ rest valid, assert reason |
| Mock cả validator | Không kiểm code mục tiêu | Dùng actual validator, fake side effects |
| Dùng HTTP/database thật trong mọi unit test | Suite chậm, flaky | Tách unit/integration |
| Test phụ thuộc order/global state | Không deterministic | Per-test fixtures/cleanup |
| Dùng real production secrets | Rò vào CI artifacts | Synthetic tokens |
| Chỉ reject payload nổi tiếng | Khuyến khích denylist | Equivalence partitions/allowlist |
| Chỉ assert response 422 | Có thể đã ghi DB | Verify side effects |
| Validate xong vẫn dùng raw body | Unknown fields vẫn đi qua | Test exact passed DTO |
| Snapshot tự động chấp nhận | Có thể hợp thức hóa leak | Review schema/field diff |
| Fuzz input vô hạn | Làm treo CI | Bounded generation/budget |

### 33.1. Giữ unit test deterministic

Một unit validator không nên phụ thuộc local clock, timezone, host filesystem hoặc environment secrets trừ khi dependency được inject rõ. Với time-based rules, inject clock và có boundary tests cho exact cut-off.

### 33.2. Không dùng test thay cho threat model

Một field được ghi vào SQL, shell, template, CSV hay prompt cần security test **tại sink đó**. Pure validator không thể bảo đảm mọi downstream parser sẽ hiểu dữ liệu như intended.

## 34. Unit fuzzing, resource bounds và ReDoS

Validator cũng là code chạy trên untrusted input. Regex backtracking phức tạp, recursion sâu hoặc Unicode normalization tốn CPU có thể tạo **denial-of-service**.

### 34.1. Regex rủi ro

~~~javascript
// Ví dụ anti-pattern về cấu trúc regex có nested repetition.
const matches = /^(a+)+$/.test(rawValue);
~~~

Với một số engines và strings, pattern kiểu này có thể gây catastrophic backtracking. Ưu tiên **length bound trước regex**, patterns đơn giản hoặc parser/engine phù hợp. Test những giá trị `max-1`, `max`, `max+1`; không đưa input khổng lồ vào shared CI để “thử xem có treo không”.

### 34.2. Nested data và parser budgets

Một array với nhiều items đúng kiểu vẫn có thể vượt CPU/memory quota. Test max collection size, nesting depth, total string bytes, file expansion limits và deadlines ở parser/adapter. Unit pure schema test không thay resource protections trước khi parse.

### 34.3. Performance tests cần sandbox

Nếu cần benchmark regex, đặt hard timeout, memory cap, dedicated runner và controlled fixtures. Một phép đo `Date.now()` đơn lẻ trên CI nhiễu không chứng minh validator đã chống ReDoS.

## 35. Case study: tạo báo cáo đa tenant

Một nền tảng học tập có endpoint xuất báo cáo. Thiết kế ban đầu:

~~~javascript
// ANTI-PATTERN: raw body được ghi và gửi queue ngay.
async function requestExport(req, res) {
  const job = await db.exportJobs.create({
    data: {
      ...req.body,
      tenantId: req.body.tenant_id,
    },
  });
  await queue.publish({
    kind: req.body.kind,
    payload: req.body,
  });
  res.json(job);
}
~~~

### 35.1. Rủi ro

- Unknown fields có thể đổi `tenantId`, `requestedBy` hoặc handler.
- `include_archived="false"` có thể bị truthy coercion.
- `max_rows=0` có thể bị coi là unlimited.
- Nested filter object có thể thành NoSQL operator.
- Tenant A có thể biết report ID tenant B.
- Queue event có raw `kind` nên consumer có thể dispatch sai.
- Validation lỗi sau DB write không rollback side effects.
- Error page có thể echo raw query/stack/input.

### 35.2. Thiết kế và test layers

~~~mermaid
flowchart TD
    A["Bounded HTTP/JSON"] --> B["Strict ExportRequest"]
    B --> C["Validated DTO"]
    C --> D["Actor, tenant, role"]
    D --> E["Domain policy + quota"]
    E --> F["Transaction: job + outbox"]
    F --> G["Worker validates kind/version"]
    G --> H["Fixed handler + artifact ID"]
    I["Unit tests"] -. "Types, enum, unknown fields, boundaries" .-> B
    J["Spy tests"] -. "No calls on invalid" .-> E
    K["Integration tests"] -. "Tenant isolation, writes, retries" .-> F
~~~

| Scenario | Unit schema expected | Other test expected |
| --- | --- | --- |
| `format="pdf"` | Accept | Được submit nếu authorized |
| `format="exe"` | Reject | Không tạo job |
| `include_archived="false"` | Reject | Không service calls |
| `include_archived=true` | Accept shape | Authorization quyết định |
| `max_rows=1`/`10000` | Accept | Quota/domain policy tiếp |
| `max_rows=0`/`10001` | Reject | Không side effects |
| `max_rows=true` | Reject | Không side effects |
| `report_id` thiếu/quá dài | Reject | Không side effects |
| Unknown `tenant_id`/`kind` | Reject | Không raw payload forwarding |
| Valid ID thuộc tenant khác | Accept schema | AuthZ deny và không leak |
| Worker unknown event version | Consumer reject | DLQ/quarantine, no handler |

### 35.3. Tiêu chí chấp nhận

Một mutation bỏ range check hoặc cho unknown `tenant_id` đi qua phải làm unit tests fail. Một controller dùng raw `req.body` sau parse phải làm spy test fail. Một repository bỏ tenant predicate phải làm **database integration test** fail. Mỗi lớp chịu trách nhiệm phát hiện lỗi ở đúng ranh giới.


## 36. Ma trận test tổng hợp theo ranh giới

Để tránh ngộ nhận một unit test kiểm được toàn hệ thống, chia các assertions theo đúng nơi thực hiện.

| Tình huống | Unit validation | Test tiếp theo |
| --- | --- | --- |
| `format="pdf"` | Accept đúng DTO | Service permission, export result |
| `format="exe"` | Reject | Không tạo process/job |
| `include_archived="false"` | Reject wrong type | Không mở archived scope |
| Optional Boolean vắng mặt | Default false | DTO được dùng nhất quán |
| `max_rows=0`/`10001` | Reject | Không unlimited DB query |
| `max_rows=true` | Reject strict int | Không type confusion |
| Unknown `tenant_id`/`is_admin` | Reject | Không copy client field vào DB |
| Nested NoSQL operator | Reject khi chỉ cho scalar | Query builder giữ operator fixed |
| Duplicate JSON keys | Ngoài pure object scope | Raw parser policy |
| Malformed JSON | Ngoài pure validator | HTTP adapter rejects |
| Title `O'Brien` | Accept nếu contract cho | SQL parameter binding |
| Title chứa markup | Accept nếu contract cho | HTML text encoding |
| Valid ID thuộc tenant B | Accept schema | Authorization denies |
| User role viewer | Accept schema | No export job |
| Unknown queue/LLM action | Reject enum/discriminator | No handler dispatch |
| Path/URL ngoài quyền | Validate typed input | File/SSRF policy |
| Concurrent state change | Accept schema | DB guarded write/version |
| Internal exception | Controlled failure | Safe public error and cleanup |

### 36.1. Unit vs integration

Pure schema test kiểm cấu trúc, kiểu, range và DTO. Service unit test với spy kiểm validation trước calls. Repository integration test xác minh SQL parameters và tenant scope. HTTP test chứng minh controller thật sự dùng validated DTO. Browser/output test xác minh data không bị diễn giải như HTML/CSS/URL syntax.

### 36.2. Cần positive và negative assertions

Một negative test nên dùng fixture **hoàn toàn hợp lệ ngoài trường đang kiểm**, sau đó assert lỗi chính xác. Ở adapter/service level, assert thêm **không có side effects**. Chỉ “có exception” không chứng minh validator từ chối đúng nguyên nhân.

## 37. Tổ chức suite và CI/CD

Cấu trúc gợi ý:

~~~text
tests/
  unit/
    test_export_validation.py
    test_export_policy.py
    test_export_service_no_calls.py
  property/
    test_input_invariants.py
  integration/
    test_http_validation.py
    test_database_tenant_scope.py
    test_queue_contract.py
  security/
    test_output_encoding.py
    test_resource_limits.py
~~~

**Pull request suite** chạy unit/table-driven và bounded property tests nhanh. **Pre-release suite** chạy DB/HTTP/queue/browser integration dưới cấu hình gần production. **Scheduled suite** chạy fuzz, mutation và performance tests có timeout trong sandbox.

### 37.1. Coverage không đồng nghĩa chất lượng

100% line coverage có thể chỉ test happy path. Security review cần boundary partitions, unknown fields, parser mismatch, no-side-effects, mutations sống sót và downstream integration. Không tự cập nhật snapshots/expected chỉ để tests xanh khi schema mới làm rộng quyền.

### 37.2. Regression sau thay dependency

Nâng schema validator, JSON parser, web framework, ORM hoặc TypeScript compiler có thể đổi defaults/coercion behavior. Pin versions, cập nhật contract tests và xác minh middleware/consumer thực sự gọi đúng validator.

### 37.3. An toàn của dữ liệu test

Không đưa production tokens, PII hoặc raw customer payloads vào CI. Dùng fake identities, test tenant IDs, synthetic sentinel strings; giới hạn quyền truy cập CI artifacts, logs, snapshots và thời gian lưu.

## 38. Những ngộ nhận thường gặp

**“Một SQL injection payload bị reject là an toàn.”** Không. Cần allowlist/contract, không denylist vài keyword.

**“Mọi ký tự đặc biệt trong title phải bị xóa.”** Không. Text hợp lệ vẫn cần SQL bind và contextual output encoding.

**“ID hợp regex là actor được quyền truy cập.”** Sai. Validation khác authorization.

**“TypeScript interface validate JSON runtime.”** Sai. Chỉ runtime schema/parser làm được.

**“Boolean string 'false' tương đương false.”** Sai với strict contract; coercion có thể tạo true.

**“Unknown fields không thể gây lỗi.”** Sai khi raw object bị spread vào ORM/command.

**“JSON parser nào cũng xử lý duplicate keys giống nhau.”** Không nên giả định; test ở raw parser layer.

**“Test validator throws là đủ.”** Không. Có thể ném do thiếu field khác; dùng fixture hợp lệ và exact code.

**“Property-based testing thay boundary tests.”** Không. Hai cách bổ sung nhau và counterexample cần lưu thành deterministic regression.

**“Mock toàn bộ là unit test tốt.”** Không khi chính validator under test bị mock.

**“100% coverage chứng minh không có injection.”** Không. Sink behavior còn cần repository/browser/integration tests.

**“Test fake cursor pass chứng minh database an toàn.”** Không. DB driver, role, RLS và concurrency cần kiểm thật.

**“422 chứng minh không có side effects.”** Không. Handler có thể đã ghi trước khi reject.

**“Schema validator giải quyết prompt injection.”** Không. Model output còn cần authorization, intent policy, approval và bounded tool execution.

**“Webhook đã ký thì payload luôn hợp nghiệp vụ.”** Không. Cần schema, internal mapping, state và idempotency.

**“Càng fuzz thật lớn càng bảo mật.”** Không. Unit fuzz cần bounded, resource budget và sandbox.

**“Update test expectations sau refactor là đủ.”** Không. Thay expected phải được review như thay API/security contract.

## 39. Checklist code review — Unit validation test

1. Mỗi operation có input contract và test cases riêng?
2. Actual validator được gọi, không mock nó?
3. Có happy path, min/max và off-by-one?
4. Có wrong-type tests cho string/number/Boolean/object/array?
5. Có `True` vs int, NaN/Infinity nếu runtime áp dụng?
6. Có missing/null/empty/false/zero semantics?
7. Có enum exact case và whitespace?
8. Có fullmatch ID/pattern/length?
9. Có unknown top-level và nested field rejection?
10. Có client-provided `tenant_id`/`is_admin` fields bị reject?
11. Có array size/nesting/depth budgets?
12. Có canonicalization và Unicode tests theo contract?
13. Có kiểm double decoding/parser disagreement?
14. Có duplicate JSON key tests ở raw decoder?
15. Có malformed JSON/Content-Type/body bounds ở adapter?
16. Có cross-field required-if/mutual-exclusion tests?
17. Có test đúng normalized DTO được truyền cho service?
18. Có no-side-effect spy tests khi invalid?
19. Có fail-closed test khi validator ném unknown exception?
20. Có stable/public-safe validation error codes?
21. Có actor/tenant authorization tests riêng?
22. Có repository SQL parameterization tests?
23. Có NoSQL operator object rejection và fixed query operators?
24. Có OS argv/flag/path validation tests?
25. Có template source/LDAP/XPath boundary tests?
26. Có HTML/CSS/URL/CSV sink tests riêng?
27. Có GraphQL, queue, webhook, LLM tool argument schema tests?
28. Có race/version/transaction integration tests?
29. Có regression tests sau schema/framework upgrade?
30. Có property-based invariants và bounded generators?
31. Có mutation testing cho min/max/default/unknown fields?
32. Có deterministic fixture và isolation giữa tests?
33. Có kiểm DB/outbox/file/queue state sau rejection?
34. Có test resource limits/ReDoS ở môi trường kiểm soát?
35. Có phân biệt unit vs integration trách nhiệm rõ?
36. Có review contract changes thay vì auto-update expected?
37. Có synthetic fixtures, không tokens/PII thật?
38. Có CI gate các security-sensitive negative tests?
39. Có test input hợp lệ giữ nguyên data semantics?
40. Có test authorization/output encoding dù validation pass?

## 40. Bài tập thực hành

### Bài 1 — Boundary values

Một API nhận `limit` là integer 1–500. Viết bảng 12 trường hợp gồm min/max/off-by-one, float, string, Boolean, null/missing; giải thích expected outcomes.

### Bài 2 — Exact enum

`format` chỉ cho `pdf` và `csv`. Viết table-driven tests từ chối `"PDF"`, `" pdf "`, object, array và unknown format; không dùng denylist.

### Bài 3 — Type confusion

Python code dùng `isinstance(value, int)`. Chứng minh `True` lọt, sửa strict type và tạo regression test.

### Bài 4 — Missing khác null

`include_archived` optional default false. Test missing/false/true/null/string `"false"`, xác định khi nào phép gán default hợp lệ.

### Bài 5 — Mass assignment

Client gửi thêm `tenant_id` và `is_admin`. Xây strict schema và spy khẳng định service chỉ nhận validated DTO và trusted actor.

### Bài 6 — Parser disagreement

Raw JSON có hai `format` khác nhau. Viết parser-level test; giải thích vì sao pure dict/object unit test không đủ.

### Bài 7 — Canonicalization

Gateway lowercase resource ID, DB lookup case-sensitive. Thiết kế canonical identity contract, unit tests và authorization integration.

### Bài 8 — SQL và free text

Title có `O'Brien` hoặc markup. Test validator giữ text hợp lệ, SQL query dùng parameter binding và HTML dùng text binding.

### Bài 9 — NoSQL operator

Username chỉ là scalar string nhưng caller gửi `{"$ne":null}`. Viết negative test và query builder dùng operator do code chọn.

### Bài 10 — OS command

Test enum export format, fake subprocess khẳng định `shell=False`/argv/timeouts và path authorization.

### Bài 11 — Prompt tool call

LLM trả JSON action hợp schema nhưng nhắm report tenant khác. Phân biệt schema unit pass và domain authorization fail.

### Bài 12 — No side effects

Controller tạo job trước validation rồi trả 422. Dùng spy bắt lỗi và integration test DB/outbox state trước/sau.

### Bài 13 — Property-based

Dùng Hypothesis hoặc fast-check sinh Unicode, wrong types và boundary values, xác định accepted/rejected invariants và lưu counterexamples.

### Bài 14 — Mutation testing

Tạo mutations: bỏ max guard, đổi optional false thành true, bỏ unknown fields, pass raw body. Những tests nào phải fail?

### Bài 15 — Test pyramid

Một export command được gọi từ HTTP, queue và GraphQL. Phân công validator unit, domain policy, repository integration, transport contract và browser output tests.

## 41. Tổng kết

**Unit validation test** là lớp kiểm chứng nhanh cho **hợp đồng dữ liệu tại trust boundary**. Một suite có chất lượng không chỉ thử vài payload injection mà dựa trên **equivalence partitions, boundary value analysis, table-driven tests, property-based tests và mutation testing**. Nó kiểm strict types, enum/range, required/optional, null/missing, nested schemas, unknown fields, canonicalization và resource bounds.

**Khi input invalid, phải fail closed và không gọi thao tác nghiệp vụ có quyền.** Khi input hợp lệ, kết quả phải là **validated DTO** được chuyển tiếp đúng, không phải bản raw. Tuy nhiên, shape hợp lệ **chưa phải authorization**; SQL binding, OS argv, template isolation, output encoding, tenant scope, transactions và prompt/tool policies vẫn phải được kiểm ở đúng sink.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, unit validation tests là **nền móng** của phòng vệ chống injection đa lớp, không thay integration/DB/browser/queue tests. Dùng fixtures giả, regression trong CI và review những thay đổi hợp đồng. Nguyên tắc cốt lõi: **dữ liệu chưa tin cậy cần được xác minh trước nghiệp vụ, nhưng không được quyền trở thành cú pháp thực thi hoặc mở rộng quyền ở bất cứ sink nào về sau**.
