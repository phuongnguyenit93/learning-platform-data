# Grammar-based fuzzing: sinh dữ liệu theo ngữ pháp để kiểm thử phòng chống injection

Khi kiểm thử một parser, một API nhận bộ lọc tìm kiếm hoặc một dịch vụ dựng truy vấn, việc gửi chuỗi hoàn toàn ngẫu nhiên thường chỉ chạm đến các nhánh “cú pháp không hợp lệ”. Trong khi đó, nhiều lỗi bảo mật nghiêm trọng chỉ xuất hiện khi đầu vào **gần đúng cú pháp**, có cấu trúc lồng nhau, dùng tổ hợp toán tử ít gặp hoặc đi qua nhiều lớp parser và canonicalization. **Grammar-based fuzzing** (fuzzing dựa trên ngữ pháp) giải quyết khoảng trống này bằng cách mô tả hình dạng hợp lệ của dữ liệu rồi tự động sinh hoặc biến đổi các cấu trúc theo ngữ pháp ấy.

Bài thuộc chương **Fuzzing**, trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trọng tâm là dùng grammar-based fuzzing để kiểm chứng rằng dữ liệu chưa tin cậy không bị biến thành **SQL/NoSQL query syntax, OS commands, LDAP/XPath expressions, template code, HTML/JavaScript hoặc prompt instructions** ngoài chính sách. Fuzzer phải chạy trên môi trường được phép, dùng fixture vô hại và đo được **hành vi của ứng dụng**, không chỉ đếm số input bị từ chối.

Một nguyên tắc thiết kế xuyên suốt bài: **fuzzer có thể sinh cú pháp giống mã lệnh, nhưng hệ thống được kiểm thử phải giữ ranh giới giữa cấu trúc được phép và dữ liệu chưa tin cậy**. Fuzzer không làm thay nhiệm vụ của validation, parameterization, output encoding, authorization, sandbox và least privilege.

> **Điểm cần phân biệt:** Grammar-based fuzzing không chỉ sinh chuỗi hợp lệ. Nó còn có thể sinh **near-valid inputs** (chỉ sai một quy tắc), **invalid-by-design inputs**, các AST được đột biến và những trường hợp nhiều parser hiểu khác nhau. Sức mạnh nằm ở việc chọn grammar, constraints và test oracle phù hợp với trust boundary.

Các ví dụ sử dụng dữ liệu mô phỏng, bảng/tenant giả và domain **example.invalid**; không có yêu cầu tấn công hệ thống bên thứ ba hoặc đưa payload vào môi trường sản xuất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích grammar-based fuzzing và sự khác nhau với byte-level fuzzing, mutational fuzzing và property-based testing.
- Phân biệt lexical grammar, syntactic grammar, semantic constraints và authorization policy.
- Đọc và viết các production rules theo EBNF hoặc một dạng BNF đơn giản.
- Sinh các cấu trúc hợp lệ theo độ sâu, độ dài và quota đã định.
- Tạo input gần hợp lệ, sai cú pháp có chủ đích và các chuỗi bị canonicalize khác nhau.
- Dùng **AST-first generation** để sinh cấu trúc và serialize thành text/JSON.
- Giữ data fields tách khỏi operator, identifier và executable source.
- Xác định test oracle cho SQL parameterization, NoSQL typed filters, template/data boundary, output encoding và resource constraints.
- Thiết kế test harness chạy với dependencies giả, dữ liệu test và isolated network/filesystem.
- Sử dụng coverage-guided feedback, corpus seeding, shrinking và deterministic replay.
- Áp dụng differential, metamorphic và round-trip testing khi có nhiều parser/serializer.
- Giới hạn recursion, thời gian, case size, số lần thử, concurrency và tác động lên hệ thống.
- Xây dựng ma trận test, quy trình triage/crash minimization và regression cho CI.
- Nhận diện false positives, test oracle không đủ, instrumentation blind spots và các nguy cơ khi fuzzing dữ liệu nhạy cảm.

## 2. Tại sao fuzzing theo grammar hữu ích cho injection prevention?

### 2.1. Random bytes thường bị loại trước khi tới nhánh có ý nghĩa

Một endpoint nhận cú pháp filter:

~~~text
status == "active" AND quantity >= 2
~~~

Nếu bộ test chỉ sinh bytes ngẫu nhiên, phần lớn bị reject ngay tại tokenizer hoặc parser. Cấu trúc như phép so sánh hợp lệ, toán tử AND lồng nhau, group ngoặc hoặc escaped string hiếm khi xuất hiện.

Grammar-based generator có thể tạo:

~~~text
status == "active"
quantity >= 2
(status == "active" AND quantity >= 2)
(status == "active" OR (quantity >= 2 AND status == "paused"))
~~~

Những trường hợp này đi sâu vào parsing, validation và query-building. Sau đó có thể **đột biến một phần cấu trúc** để xem ứng dụng có vô tình diễn giải dữ liệu như cú pháp hoặc vượt qua restriction hay không.

### 2.2. Grammar giúp phủ các loại cấu trúc ít gặp

Một fuzzer có thể chủ động tăng tỷ lệ sinh:

- Cấu trúc lồng nhau sát giới hạn depth.
- Empty list/empty string/optional expression.
- Nhiều nhánh AND/OR.
- Parentheses cân bằng và thiếu một dấu.
- Quoted strings chứa dấu nháy hoặc dấu backslash như dữ liệu.
- Ký tự Unicode, normalization, mixed encodings.
- Tên field khác type, số ngoài range.
- JSON có object/array/null và nested filters.
- Payload qua nhiều lớp URL/JSON/HTML encoding.
- Token/AST hợp lệ nhưng **không được phép theo authorization policy**.

Random fuzzing không có model cấu trúc khó tạo được các tổ hợp đó một cách đều đặn.

### 2.3. Hợp lệ về cú pháp chưa chắc hợp lệ về bảo mật

Cần tách bốn câu hỏi:

1. **Lexically valid?** Token có đúng dạng?
2. **Syntactically valid?** Các token có tạo cây theo grammar?
3. **Semantically valid?** Kiểu dữ liệu, field, range, tham chiếu có hợp lệ?
4. **Authorized?** Caller có quyền sử dụng operation/resource đó?

Một expression có thể **parse thành công** nhưng dùng field bí mật, tốn quá nhiều tài nguyên hoặc tham chiếu tenant khác. Vì vậy test chỉ xác nhận “parser không crash” là chưa đủ.

### 2.4. Ranh giới trust quan trọng hơn chuỗi ký tự đơn lẻ

~~~mermaid
flowchart TD
  A["Input generator theo grammar"] --> B["Serialization: text / JSON / URL"]
  B --> C["Parser / schema validator"]
  C --> D["Semantic + authz checks"]
  D --> E["Typed AST / query plan"]
  E --> F["Parameterized query / safe renderer"]
  F --> G["Isolated dependency / test sink"]
  H["Fuzz feedback: status, coverage, effect"] --> I["Corpus + mutation + shrinking"]
  G --> H
  C --> H
  D --> H
  I --> A
  J["Unexpected interpretation / unauthorized effect"] --> H
~~~

Mục tiêu fuzzer là **phát hiện chỗ ranh giới dữ liệu và cú pháp bị nhầm lẫn**, không tự suy rằng một chuỗi “trông nguy hiểm” là vulnerability.

## 3. Các khái niệm và định nghĩa

| Khái niệm | Diễn giải | Tác dụng khi fuzz |
| --- | --- | --- |
| **Grammar** | Tập quy tắc mô tả cấu trúc đầu vào | Sinh cases theo syntax |
| **Terminal** | Token/ký tự cuối, ví dụ AND, dấu ngoặc | Đặt token kiểm thử |
| **Nonterminal** | Ký hiệu có thể khai triển thành production | Điều khiển cấu trúc |
| **Production rule** | Quy tắc thay thế nonterminal | Sinh hình dạng có chủ đích |
| **Start symbol** | Ký hiệu gốc để sinh một input | Đảm bảo input theo domain |
| **EBNF/BNF** | Cách ký hiệu hình thức cho grammar | Mô tả parser contract |
| **AST** | Cây cú pháp trừu tượng | Sinh và biến đổi có cấu trúc |
| **Tokenization** | Biến text thành tokens | Kiểm tra quote/escape/whitespace |
| **Parsing** | Biến tokens thành AST | Kiểm tra precedence/nesting |
| **Semantic validation** | Kiểm tra kiểu, phạm vi, biến, field | Ngăn AST được dùng ngoài policy |
| **Authorization** | Xác minh chủ thể/quyền | Ngăn cross-tenant/field access |
| **Seed corpus** | Các cases có giá trị ban đầu | Định hướng sinh/đột biến |
| **Coverage feedback** | Nhánh/path/state được thực thi | Tìm trường hợp mới |
| **Oracle** | Điều kiện xác định test pass/fail | Tránh kết luận dựa vào chuỗi |
| **Shrinking** | Thu nhỏ input vẫn tái hiện lỗi | Triage và regression |
| **Differential fuzzing** | So sánh hai implementations/parsers | Phát hiện bất đồng semantics |
| **Metamorphic testing** | Đổi input mà kỳ vọng output relation giữ nguyên | Kiểm chứng khi khó có expected output |
| **Budget** | Giới hạn time/depth/size/attempts | Tránh test gây DoS ngoài ý định |

### 3.1. Generation-based vs mutation-based

**Generation-based:** bắt đầu từ grammar và tạo input mới, ví dụ cây AND với hai biểu thức con.

**Mutation-based:** bắt đầu từ corpus input đã có, thay operator, bỏ quote, thêm group, sửa loại literal hoặc hoán đổi subtree.

Một chiến dịch hiệu quả thường dùng cả hai: grammar bảo đảm nhiều cases đi sâu vào ứng dụng; mutation tạo các boundary cases gần syntax hợp lệ.

### 3.2. Property-based testing và fuzzing liên hệ thế nào?

Một property-based test thường định nghĩa generator và một bất biến:

~~~text
For all valid filters F:
  parse(serialize(F)) == F
~~~

Grammar-based fuzzing có thể dùng cùng generator, nhưng thêm coverage guidance, runtime feedback, fault injection, invalid grammar mutations, corpus, crash triage và large-scale campaigns.

Không cần tranh luận tên gọi tuyệt đối: quan trọng là **sinh đầu vào có hệ thống, oracle rõ và tái hiện được lỗi**.

### 3.3. Valid fuzzing vs negative fuzzing

- **Valid:** Input tuân grammar và semantic policy; hệ thống nên xử lý chính xác, có giới hạn.
- **Invalid syntax:** Thiếu delimiter, token không thuộc grammar, type không đúng; hệ thống nên reject an toàn.
- **Valid syntax nhưng invalid semantics:** Ví dụ field không trong allowlist hoặc số quá range.
- **Unauthorized:** Syntax/semantics đúng nhưng caller không có quyền.
- **Cross-context:** Giá trị hợp lệ trong JSON text nhưng sai cho SQL identifier hoặc HTML source.

Các lớp này cần expected outcomes khác nhau, không map tất cả về “fuzzing thành công”.

## 4. Viết grammar: ví dụ DSL bộ lọc nhỏ

Để minh họa, ta tạo một **DSL tìm kiếm giới hạn** cho bản ghi đơn hàng. Đây là mô hình giả định, không phải SQL hoặc query language đầy đủ.

### 4.1. Quy ước token và giới hạn

Cho phép:

- Field **status** với giá trị chuỗi nằm trong enum.
- Field **quantity** với số nguyên không âm giới hạn.
- Toán tử so sánh **==**, **>=**, **<=** phù hợp field.
- Toán tử logic **AND**, **OR**.
- Ngoặc đơn để nhóm.
- Whitespace giữa các tokens.

Không cho:

- Arbitrary SQL fragments.
- Function calls.
- Database table/column names ngoài allowlist.
- Assignment, file/path access, arbitrary helper invocations.
- Infinite nesting/unknown operators.
- Tự nhúng câu lệnh SQL vào DSL.

### 4.2. Grammar EBNF

~~~ebnf
filter          = expression ;
expression      = term, { "OR", term } ;
term            = factor, { "AND", factor } ;
factor          = comparison | "(", expression, ")" ;
comparison      = status_match | quantity_match ;
status_match    = "status", "==", string_literal ;
quantity_match  = "quantity", numeric_operator, integer ;
numeric_operator = ">=" | "<=" | "==" ;
string_literal  = '"', { safe_char }, '"' ;
integer         = digit, { digit } ;
digit           = "0" | "1" | "2" | "3" | "4" |
                  "5" | "6" | "7" | "8" | "9" ;
safe_char       = letter | digit | "_" | "-" ;
letter          = "a" | ... | "z" | "A" | ... | "Z" ;
~~~

**Lưu ý:** Đây là grammar mô tả, không xác định đầy đủ lexical whitespace, Unicode và escaping cho một parser production. Có thể thêm lexer spec riêng. Khi có parser thật, grammar test phải phản ánh chính xác contract, không nhận một specification sơ lược làm parser thực.

### 4.3. Cây AST thay vì nối text tùy ý

Ví dụ một cây:

~~~json
{
  "kind": "and",
  "children": [
    {
      "kind": "comparison",
      "field": "status",
      "operator": "==",
      "value": "active"
    },
    {
      "kind": "comparison",
      "field": "quantity",
      "operator": ">=",
      "value": 2
    }
  ]
}
~~~

AST giúp:

- Tách operator/field khỏi value.
- Giới hạn độ sâu/số node.
- Validate field/operator/value bằng typed schema.
- Sinh SQL qua **parameterized query builder**.
- Kiểm tra semantic equivalence sau serialize/parse.
- Shrink các subtree khi có lỗi.
- Gắn authorization checks với mỗi field.

**Nhưng AST ở request JSON vẫn là untrusted data.** Một client tự gửi AST không có quyền đặt tùy ý field hoặc operator. Validator server phải kiểm soát cấu trúc và quyền.

### 4.4. Cấu trúc hợp lệ vs chính sách dữ liệu

Một filter:

~~~text
status == "active" AND quantity >= 2
~~~

có thể hợp lệ về grammar. Nhưng nếu người dùng không được xem orders của tenant B, dù query string hợp lệ đến đâu, backend vẫn phải áp tenant scope từ authenticated context.

Một grammar có thể hạn chế cú pháp, nhưng không tự cung cấp **authorization** hoặc **row-level isolation**.

## 5. Thiết kế input space trước khi chạy fuzzer

### 5.1. Định nghĩa chính xác đơn vị kiểm thử

Một case có thể là:

- Một chuỗi DSL.
- Một JSON filter object.
- Một HTTP request body với headers.
- Một template source đã được phân quyền để preview.
- Một tên filename/URL component.
- Một XML document được parser xử lý.
- Một tập nhiều messages theo thứ tự.
- Một record trong DB được worker đọc và đưa tới interpreter khác.

Chọn đơn vị sao cho **đúng trust boundary** được kiểm thử. Đừng chỉ fuzz một helper escape khi lỗi có thể xuất hiện ở gateway decode → validator → parser → sink.

### 5.2. Các chiều của input space

| Chiều | Giá trị cần thử | Lý do |
| --- | --- | --- |
| **Độ sâu** | 0, 1, gần max, vượt max | Recursion/stack limits |
| **Số nhánh** | 1, 2, nhiều nhưng có giới hạn | Boolean precedence, combinatorial growth |
| **Literal length** | Empty, bình thường, sát cap, vượt cap | Memory/parse limits |
| **Token type** | String/number/bool/null/object/array | Typed parser validation |
| **Unicode** | ASCII, NFC/NFD, non-BMP, combining | Normalization/policy consistency |
| **Whitespace** | Spaces, tabs, CR/LF khi contract cho phép | Lexer ambiguity |
| **Escaping** | Quote/backslash/percent/entity literal | Double-decoding/double-encoding |
| **Field reference** | Allowed, unknown, restricted | Allowlist/authz checks |
| **Operator** | Allowed, mismatched, unexpected token | Syntax grammar enforcement |
| **Transport** | JSON, URL query, multipart khi có | Serialization layers |
| **Provenance** | Bundled, trusted registry, user supplied | Template/source boundary |
| **Principal** | Viewer, editor, admin, wrong-tenant | Authorization invariants |
| **State** | First request, retry, stale cache, concurrent | Stateful vulnerabilities |

### 5.3. Kết hợp cases hợp lệ và gần hợp lệ

Với grammar có dấu ngoặc:

~~~text
Valid:    (status == "active")
Near:     (status == "active"
Near:     status == "active")
Near:     status = "active"
Near:     status == "active" AND
Near:     quantity >= 2 AND )
~~~

Các trường hợp gần hợp lệ giúp kiểm tra lỗi lexer/parser, unexpected exception, error message leakage hoặc tình huống parser “cố sửa” input mà không có policy.

**Kỳ vọng không phải parser chấp nhận được nhiều trường hợp nhất.** Kỳ vọng là **những trường hợp không hợp lệ bị từ chối có kiểm soát**, không sinh query/side effect ngoài ý định.

### 5.4. Sampling cần có trọng số

Nếu mọi production rule được chọn đều xác suất như nhau, một nhánh recursive có thể tạo dữ liệu khổng lồ hoặc fuzzer kẹt ở chuỗi ngắn. Hãy:

- Giới hạn **max_depth**.
- Giới hạn **max_nodes**.
- Giới hạn **max_bytes**.
- Tăng xác suất chọn terminal khi gần depth cap.
- Dùng trọng số để ưu tiên ít gặp.
- Cho seed corpus can thiệp distribution.
- Theo dõi coverage và tỷ lệ valid/invalid.
- Ghi random seed để replay.

Một generator không có giới hạn đệ quy có thể là nguồn gây DoS **cho chính test harness**.

## 6. Chọn oracles để tìm lỗi injection, không chỉ parser crash

### 6.1. Syntax oracle

- Input hợp lệ theo grammar được parse thành AST hoặc trả lỗi theo contract.
- Input không hợp lệ bị reject bằng typed error.
- Không có uncaught exception, 500 không cần thiết hay stack trace public.
- Không có parser hang hoặc memory runaway.

### 6.2. Data/code separation oracle

Nếu endpoint chấp nhận **data value**, value không được biến thành cấu trúc query mới. Ví dụ người dùng nhập text chứa dấu quote, semicolon hoặc dấu ngoặc thì query builder vẫn giữ **constant query shape** và bind text làm parameter.

Oracle mạnh hơn việc “response không lỗi”:

~~~text
query structure fixed by application
operator/identifier selected from allowlist
user values bound as parameters
no raw user value becomes query fragment
no unexpected statement or side effect
~~~

### 6.3. Authorization oracle

- Caller A không đọc/sửa resource tenant B.
- Field restricted không được phép dùng dù grammar hợp lệ.
- Resource ID không tự mang quyền.
- Rejected request không tạo DB mutation, cache entry hoặc export.
- Query và generated AST đều giữ tenant filter/owner constraints.
- Internal logs không chứa data B cho caller A.

### 6.4. Output-sink oracle

Một string chứa HTML-like syntax có thể được chấp nhận như **data**. Khi render:

- Plain text → textContent/framework interpolation.
- HTML source → output encoding theo đúng context.
- Rich HTML → sanitizer policy khi thật sự cho phép markup.
- JSON → JSON serializer.
- CSV → cell-specific spreadsheet policy.
- URL → URL component construction + scheme/host policy.

Một test chỉ khẳng định “không có exception” sẽ bỏ lỡ stored XSS, second-order injection hoặc data corruption.

### 6.5. Resource oracle

- Parse/render time không vượt budget.
- Không có unbounded recursion/regex catastrophe.
- Output bytes nằm trong quota.
- Memory/CPU không tăng vô hạn.
- Worker không bị giữ lock.
- Request bị từ chối không làm queue balloon.
- Rate limits và per-tenant fairness hoạt động.

### 6.6. Differential và metamorphic oracle

**Differential:** cùng semantic input qua hai implementations (ví dụ parser v1/v2, gateway/backend) phải thống nhất về meaning hoặc reject.

**Metamorphic:** thay một phần biểu diễn mà kỳ vọng business behavior không đổi. Ví dụ với filter hợp lệ, thêm whitespace được grammar cho phép không được đổi tập kết quả.

**Cẩn thận:** không giả định mọi normalized/encoded string tương đương; các framework, Unicode và URL parsers có quy tắc khác nhau. Phải dựa vào contract rõ.

## 7. Sinh AST trước rồi serialize: mẫu Python thuần thư viện chuẩn

Cách đơn giản để tạo trường hợp hợp lệ là **sinh cây AST từ cấu trúc đã định nghĩa**, sau đó serialize nó thành DSL. Điều này giúp kiểm soát chiều sâu và không phải ghép ký tự tùy ý khi muốn tạo một cấu trúc phức tạp.

### 7.1. Một generator tái hiện được

~~~python
from __future__ import annotations
from dataclasses import dataclass
from random import Random
from typing import Union

@dataclass(frozen=True)
class Compare:
    field: str
    operator: str
    value: str | int

@dataclass(frozen=True)
class Binary:
    operator: str
    left: "Expression"
    right: "Expression"

Expression = Union[Compare, Binary]

STATUSES = ("active", "paused", "archived")
NUMERIC_OPERATORS = ("==", ">=", "<=")
LOGICAL_OPERATORS = ("AND", "OR")

def generate_leaf(rng: Random) -> Compare:
    if rng.randrange(2) == 0:
        return Compare(
            field="status",
            operator="==",
            value=rng.choice(STATUSES),
        )
    return Compare(
        field="quantity",
        operator=rng.choice(NUMERIC_OPERATORS),
        value=rng.randint(0, 1000),
    )

def generate_expr(
    rng: Random,
    remaining_depth: int,
) -> Expression:
    if remaining_depth <= 0 or rng.randrange(4) == 0:
        return generate_leaf(rng)

    return Binary(
        operator=rng.choice(LOGICAL_OPERATORS),
        left=generate_expr(rng, remaining_depth - 1),
        right=generate_expr(rng, remaining_depth - 1),
    )

def serialize_expr(node: Expression) -> str:
    if isinstance(node, Compare):
        if node.field == "status":
            return 'status == "' + str(node.value) + '"'
        return "quantity " + node.operator + " " + str(node.value)

    return (
        "(" + serialize_expr(node.left) +
        " " + node.operator + " " +
        serialize_expr(node.right) + ")"
    )

def sample_cases(seed: int, count: int = 100):
    rng = Random(seed)
    for _ in range(count):
        ast = generate_expr(rng, remaining_depth=3)
        source = serialize_expr(ast)
        yield ast, source

if __name__ == "__main__":
    for ast, source in sample_cases(seed=13579, count=5):
        assert len(source.encode("utf-8")) < 1024
        print(source)
~~~

**Đây là generator kiểm thử**, không phải endpoint nhận AST từ user. Tính hợp lệ của kết quả đến từ **values đã allowlist trong generator**. Trong ứng dụng thật, parser và backend vẫn phải validate lại AST; không coi object do client gửi là trusted chỉ vì có cùng shape.

### 7.2. Vì sao giới hạn depth quan trọng?

Với binary tree có chiều sâu d, trường hợp xấu nhất có thể có khoảng \(2^d\) leaves, dù grammar rất nhỏ. Nếu không giới hạn, cả thời gian sinh, parse và evaluate có thể tăng rất nhanh.

Mẫu trên dùng **remaining_depth=3**, số terminal tương đối nhỏ. Trong hệ thống thực tế nên thêm **max_nodes**, **max_bytes**, **max_render_time** và quota trên mỗi worker.

### 7.3. Seed giúp tái hiện

Một giá trị seed cố định giúp tạo lại cùng chuỗi pseudo-random khi **code generator, môi trường và PRNG không thay đổi**. Báo cáo bug nên ghi:

~~~json
{
  "testId": "grammar-filter-fuzz",
  "seed": 13579,
  "caseIndex": 42,
  "grammarVersion": "filter-v1",
  "generatorVersion": "gen-v3",
  "targetVersion": "api-build-example",
  "inputClassification": "valid-ast"
}
~~~

Seed **không đủ** nếu generator, dependency version hoặc corpus order thay đổi. Lưu **minimal reproducer** (đã redacted) cùng version metadata.

### 7.4. AST property là một nguồn oracle

Nếu ứng dụng có **parse_filter** trả AST cùng kiểu:

~~~python
def check_round_trip(serialize_expr, parse_filter, ast):
    source = serialize_expr(ast)
    parsed = parse_filter(source)
    assert parsed == ast
~~~

Trong thực tế parser có thể chuẩn hóa cây, ví dụ bỏ ngoặc thừa hoặc flatten AND. Khi đó không nên so AST bằng equality từng node; hãy so **canonical AST** hoặc semantics của cả hai trên một tập test records.

Không nhầm một khác biệt format vô hại với một injection vulnerability.

## 8. Biên dịch AST sang prepared SQL: kiểm chứng ranh giới dữ liệu

Grammar-based fuzzing cho một DSL cần chứng minh rằng parser không trở thành SQL string concatenation không kiểm soát. **Ví dụ dưới đây là compiler từ AST đã được validate**, không thực thi câu SQL.

### 8.1. Map field/operator qua allowlist

~~~python
ALLOWED_FIELDS = {
    "status": "status",
    "quantity": "quantity",
}

ALLOWED_LOGICAL = {"AND", "OR"}
ALLOWED_QUANTITY_OPERATORS = {"==", ">=", "<="}

def compile_filter_sql(ast, authorized_tenant_id: str):
    # trusted tenant context do authentication+authz cấp;
    # không copy tenant_id tự khai từ filter JSON.
    params: list[object] = [authorized_tenant_id]

    def visit(node):
        if isinstance(node, Compare):
            if node.field not in ALLOWED_FIELDS:
                raise ValueError("Unsupported field")

            if node.field == "status":
                if (
                    node.operator != "=="
                    or type(node.value) is not str
                    or node.value not in STATUSES
                ):
                    raise ValueError("Invalid status comparison")
                sql_op = "="
            else:
                if (
                    node.operator not in
                    ALLOWED_QUANTITY_OPERATORS
                    or type(node.value) is not int
                    or not (0 <= node.value <= 1000)
                ):
                    raise ValueError("Invalid quantity comparison")
                sql_op = {
                    "==": "=",
                    ">=": ">=",
                    "<=": "<=",
                }[node.operator]

            params.append(node.value)
            placeholder = "$" + str(len(params))
            column = ALLOWED_FIELDS[node.field]
            return column + " " + sql_op + " " + placeholder

        if isinstance(node, Binary):
            if node.operator not in ALLOWED_LOGICAL:
                raise ValueError("Invalid logical operator")

            return (
                "(" + visit(node.left) + " " +
                node.operator + " " +
                visit(node.right) + ")"
            )

        raise ValueError("Unknown AST node type")

    where_sql = visit(ast)
    query = (
        "SELECT order_id, status, quantity "
        "FROM orders "
        "WHERE tenant_id = $1 AND (" + where_sql + ")"
    )
    return query, params
~~~

Ví dụ dùng placeholders kiểu PostgreSQL (**$1, $2, ...**); các drivers/ORM khác có conventions khác. Truyền **query và params tách biệt** tới driver, không tự thay placeholder bằng chuỗi.

### 8.2. Vì sao column/operator không được bind như value?

Prepared statements thường bind **giá trị**, không bind SQL identifier hoặc toán tử tạo cấu trúc câu query. Vì vậy field và operator đi qua allowlist, values vào params, tenant ID từ trusted context, và unknown AST nodes bị reject.

### 8.3. Property cần kiểm chứng

~~~python
def assert_compiled_query_is_parameterized(ast):
    query, params = compile_filter_sql(
        ast,
        authorized_tenant_id="tenant-A-test",
    )

    assert query.startswith(
        "SELECT order_id, status, quantity "
    )
    assert "WHERE tenant_id = $1" in query
    assert len(params) >= 2
    assert params[0] == "tenant-A-test"
~~~

Đây là property hữu ích nhưng **chưa đủ** để chứng minh an toàn; phải quan sát DB call thật dùng bound params, kiểm tra tenant scope và không có statement/side effect bất ngờ.

### 8.4. Query shape không được phụ thuộc vào raw value

~~~text
For any AST shape S and legal values v1, v2:
  compile(S with v1).sql == compile(S with v2).sql
  bind params differ when v1 != v2
~~~

Cấu trúc SQL có thể thay đổi theo AST (AND/OR, số comparisons) nhưng không được đổi do text bên trong một parameter.

### 8.5. Text search parameter cần policy riêng

Một endpoint còn nhận **searchTerm** có thể kiểm tra length rồi bind vào SQL như data. Nếu dùng LIKE để tìm literal text, cần xử lý riêng hai wildcard **%** và **_** theo dialect. Việc escape LIKE patterns **không thay** prepared binding.

~~~python
def add_text_search(sql: str, params: list, search_term: str):
    if len(search_term) > 128:
        raise ValueError("Search term too long")

    escaped = (
        search_term.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    params = params + ["%" + escaped + "%"]
    slot = "$" + str(len(params))
    sql += (
        " AND display_name ILIKE " +
        slot + " ESCAPE '\\'"
    )
    return sql, params
~~~

Kiểm tra cú pháp **ESCAPE** và placeholder convention theo database driver thực tế. Không dùng query compiler làm lý do để gửi raw text trực tiếp vào SQL source.

### 8.6. Không coi fuzzer là authorization framework

Ngay cả khi AST nào cũng qua compiler an toàn, query **tenant_id = $1** vẫn có thể sai nếu $1 do client tự cung cấp. Trong integration tests, seed tenant A/B, tạo authorized context A và assert không có rows hoặc side effects B.

## 9. Đột biến grammar: near-valid và invalid cases

### 9.1. Các mutation operators hữu ích

| Operator | Từ valid case | Biến thể | Điều cần quan sát |
| --- | --- | --- | --- |
| **Drop token** | Có đóng ngoặc | Thiếu đóng ngoặc | Parser reject, no crash |
| **Duplicate token** | Một AND | AND AND | Không silently bỏ token |
| **Swap token** | AND | OR hoặc token lạ | Precedence/allowlist |
| **Replace literal type** | quantity >= 2 | quantity >= "two" | Typed validation |
| **Increase depth** | (A AND B) | ((((A AND B)))) | Depth budget |
| **Move subtree** | (A OR (B AND C)) | ((A OR B) AND C) | Semantics khác có kiểm soát |
| **Change field** | status == ... | restrictedField == ... | Field authorization |
| **Change operator** | quantity >= 2 | quantity ? 2 | Invalid grammar reject |
| **Change quoting** | "active" | Thiếu quote kết thúc | Lexer error handling |
| **Whitespace changes** | A AND B | Spaces/tabs/newlines | Contract-defined handling |
| **Encoding mutation** | Literal percent | Percent-encoded representation | Parser-layer consistency |
| **Unicode mutation** | ASCII value | NFC/NFD or combining | Canonicalization policy |
| **Truncate** | JSON/DSL | Bỏ phần cuối | Safe parser error |
| **Extend** | JSON/DSL | Thêm phần tử/node | Complexity quota |

### 9.2. Mutation vẫn giữ valid grammar

~~~text
(status == "active" AND quantity >= 2)
  -> (status == "paused" AND quantity >= 2)
  -> (status == "paused" OR quantity >= 2)
  -> ((status == "paused") OR (quantity >= 2))
~~~

Loại mutation này giúp chạm query builder và boolean logic. Nó không thay thế invalid cases vì error paths parser cũng cần test.

### 9.3. Mutation phá grammar có kiểm soát

~~~text
Valid:     (quantity >= 2 AND status == "active")
Invalid:   (quantity >= AND status == "active")
Invalid:   quantity >= 2 AND status === "active"
Invalid:   (quantity >= 2 AND status == "active"
~~~

Kỳ vọng: parser từ chối bằng lỗi công khai có giới hạn, không trả stack trace, raw SQL, source paths hoặc biến request thành query khác.

### 9.4. Error recovery là security boundary

Một số parsers phục vụ IDE/editor có thể tự sửa lỗi. Đối với API query, silent recovery có thể gây bất đồng:

~~~text
Input:
    status == "active" AND

Parser recovery:
    bỏ AND và dùng status == "active"
~~~

Nếu server cho phép recovery, behavior phải được ghi rõ trong contract và không làm mất validation/authorization. API nhạy cảm thường ưu tiên **reject malformed expression**.

### 9.5. Mutation ở AST và bytes

AST mutations có thể thay child, operator, field theo type, tăng độ sâu hoặc tạo unknown node để test validation. Byte-level mutations có thể thay UTF-8, percent/HTML entities, whitespace và JSON serialization sau khi AST được serialize.

~~~text
Typed AST
 -> DSL/JSON serialization
 -> UTF-8/URL encoding
 -> gateway/router decoder
 -> application parser
 -> policy + sink
~~~

Không coi mọi biểu diễn encoded là tương đương. Đặt expected outcomes theo protocol contract.

### 9.6. An toàn khi fuzzing

Ưu tiên tokens giả, IDs test-only, file paths trong temporary sandbox và callbacks đếm lần gọi. Deep recursion hoặc query quá lớn có thể gây DoS cho chính harness; chỉ chạy trên môi trường cách ly có giới hạn.

## 10. Property-based grammars với Hypothesis và shrinking

Các framework property-based có thể sinh cấu trúc recursive và thu nhỏ counterexample. Đoạn sau là **khung test tích hợp**: phải cung cấp parser/canonicalizer thật của ứng dụng, không phải chương trình độc lập chạy ngay được.

### 10.1. Strategies sinh expression

~~~python
from hypothesis import given, settings, strategies as st

# Reuse Compare, Binary, serialize_expr từ mục 7.
status_leaf = st.builds(
    Compare,
    field=st.just("status"),
    operator=st.just("=="),
    value=st.sampled_from(STATUSES),
)

quantity_leaf = st.builds(
    Compare,
    field=st.just("quantity"),
    operator=st.sampled_from(NUMERIC_OPERATORS),
    value=st.integers(min_value=0, max_value=1000),
)

valid_expr = st.recursive(
    st.one_of(status_leaf, quantity_leaf),
    lambda children: st.builds(
        Binary,
        operator=st.sampled_from(LOGICAL_OPERATORS),
        left=children,
        right=children,
    ),
    max_leaves=12,
)

@settings(max_examples=200, deadline=None)
@given(valid_expr)
def test_valid_filter_round_trip(ast):
    source = serialize_expr(ast)

    # Hàm của ứng dụng dưới test, không nằm trong snippet.
    parsed = parse_filter(source)

    assert canonical_ast(parsed) == canonical_ast(ast)
~~~

Ở ví dụ **deadline=None** chỉ nhằm tránh flakiness cho integration calls; CI thực tế phải có tổng thời gian, timeout cho mỗi request/process, memory/output caps. Với pure parser nhanh, có thể giữ deadline mặc định.

### 10.2. Shrinking tìm counterexample tối thiểu

Giả sử một AST lớn gây exception:

~~~text
(((status == "active" OR quantity >= 2)
  AND (quantity <= 10 OR status == "paused"))
  AND (quantity >= 0 OR status == "archived"))
~~~

Nếu shrinker giảm thành:

~~~text
(status == "active" OR quantity >= 2)
~~~

và vẫn tái hiện **cùng lỗi**, root cause dễ tìm hơn. Không shrink bằng cách biến một lỗi authorization thành lỗi syntax khác: oracle và phân loại bug phải ổn định.

### 10.3. Differential tests sau shrinking

Một valid AST có thể được đánh giá bởi:

- Reference interpreter trên test records.
- Production parser + query builder + isolated test DB.
- Parser v1 và v2 sau upgrade.

Nếu kết quả khác nhau, lưu minimal AST/source và version. Reference implementation cũng có thể lỗi; kiểm tra semantics độc lập với query results và ACL.

### 10.4. Stateful property-based testing

Nhiều lỗi nằm ở sequence:

~~~text
create fixture record
 -> send valid filter
 -> update a record
 -> send same filter
 -> revoke role
 -> retry filter
 -> compare result and side effects
~~~

Dùng state machine với authenticated principal/tenant riêng, cleanup giữa runs và assertions trước/sau. Random independent requests không chạm mọi stateful issues.

### 10.5. Coverage, shrinking và corpus

- Coverage guidance tìm inputs kích hoạt paths hiếm.
- Shrinking tạo minimal reproducer.
- Corpus minimization giữ case đại diện cho coverage/state.
- Deduplication nhóm root causes, không chỉ exception text.
- Regression cases được thêm sau bugfix.

Một triệu inputs gần giống nhau chưa chắc tốt hơn vài trăm cases đa dạng có oracles rõ.

## 11. Grammar-based fuzzing theo từng bề mặt injection

### 11.1. SQL injection: fuzz DSL của ứng dụng

Nếu endpoint nhận filter DSL, generator mô hình hóa **constructs mà API chủ đích cho phép**, không tự mở arbitrary SQL.

Các bất biến:

- Parser chỉ nhận field/operator allowlist.
- Query builder tạo parameterized query/typed SQL AST.
- Values là bound parameters.
- Unknown identifiers không thành SQL columns.
- Sort/table names do server mapping.
- Tenant ID từ trusted context.
- Invalid syntax không tạo query execution.

Kiểm tra riêng **value chứa punctuation** và **grammar AST** để phát hiện app parse đúng nhưng lại nối search text vào SQL fragment.

### 11.2. NoSQL: typed filter grammar

Một JSON request có thể có cấu trúc:

~~~json
{
  "field": "status",
  "operator": "eq",
  "value": "active"
}
~~~

Tạo grammar cho **Comparison**, **AllOf(Filter[])**, **AnyOf(Filter[])**; giới hạn fields/operators per type. Negative cases bao gồm unknown field, operator object, array thay scalar, duplicate keys, number ngoài range và nesting quá sâu.

Oracle: server **không** truyền raw JSON object thẳng làm query của DB; chỉ typed validated structure được map thành query objects do server sở hữu. Tenant scope và query complexity luôn được kiểm tra.

### 11.3. OS command injection: fuzz argument grammar

Một conversion API nhận:

~~~json
{
  "format": "pdf",
  "quality": "medium"
}
~~~

Sinh enums, length limits và logical file IDs; không cần tạo lệnh shell thực sự. Kiểm tra process API dùng executable cố định và arguments array, không dùng shell source nối raw user value; validation, file containment, least privilege, timeout và stderr limits phải tồn tại.

### 11.4. LDAP và XPath/XQuery

LDAP cần server-owned filter structure, bind/escape values theo LDAP context, allowlist attribute/base DN, giới hạn wildcards và complexity. XPath/XQuery cần variable binding khi được hỗ trợ, allowlist namespaces/expressions, không cho raw user text thành query evaluator source. Oracle phải xét node count và authorized scope, không chỉ parser success.

### 11.5. Template injection: phân biệt data và template source

Một email service có trusted template:

~~~text
Trusted source:
  "Chào {{ customer_name }}"

User value:
  "Ký hiệu {{ customer_name }} dùng trong ví dụ"
~~~

User value phải được bind như text, không tự compile lại. Nếu sản phẩm cho tenant editor tạo template, fuzz subset tags/helpers/partials được phép, sandbox/capability allowlist, tenant scope, render depth/time/output và publisher permissions.

Sự hiện diện của dấu ngoặc trong user text không chứng minh SSTI; oracle là **engine có evaluate source chưa tin hay không, và được quyền gì**.

### 11.6. HTML/DOM/XSS: grammar của output context

Fuzz:

- Text nodes và quoted attribute values.
- URL components/schemes.
- JSON embedded in HTML script data.
- Rich HTML sanitizer allowlist.
- DOM textContent vs innerHTML paths.
- HTML entity/percent decoding boundaries.

Kỳ vọng text vẫn là text, không tạo unexpected DOM nodes/handlers. Nếu cho rich HTML, sanitizer phải giữ đúng subset và không bị bước decode/transform sau đó phá policy.

### 11.7. Prompt injection: structured messages và tool boundary

Prompt template có thể có variables/roles. Fuzz structured messages để xác minh retrieved/user content giữ trust tier thấp, không trở thành system instructions do serialization lỗi; tool calls phải được kiểm tra schema và authorization độc lập. Không coi mọi text yêu cầu “bỏ qua hướng dẫn” là exploit; phải quan sát **quyết định và side effects**.

Đây là threat model khác SSTI, dù cùng module phòng injection.

### 11.8. JSON, YAML, XML, deserialization

- **JSON:** nested arrays/objects, duplicate keys, null/absent, escapes, number types.
- **YAML:** anchors/aliases/tags theo safe-loader policy, alias expansion limits.
- **XML:** namespaces, elements/attributes, DTD/entity restrictions, depth/size.
- **Deserialization:** known-type allowlist, unknown hints, object graph limits.

Parser hiểu đúng grammar chưa đủ nếu downstream dùng parsed value như NoSQL operator, command argument hay raw HTML. Fuzz cả **lần sử dụng sau parse**.

## 12. Grammar từ specification và implementation: chọn nguồn sự thật

### 12.1. Ba cách xây grammar

| Cách | Điểm mạnh | Hạn chế |
| --- | --- | --- |
| **Viết EBNF thủ công** | Dễ review, chủ động kiểm tra policy | Có thể lệch implementation |
| **Trích từ parser grammar** | Valid cases sát parser thực tế | Có nguy cơ cùng bug với parser, thiếu authz |
| **Sinh từ OpenAPI/JSON Schema/Protobuf** | Tận dụng type/range/required fields | Không chứa mọi cross-field/tenant constraints |

Nếu grammar sao chép hoàn toàn từ implementation, fuzzer có thể **bỏ sót lỗi đồng thời có trong spec và code**. Đối chiếu contract nghiệp vụ và reference model độc lập khi cần.

### 12.2. Semantic constraints không thể suy hết từ syntax

Ví dụ JSON filter:

~~~json
{
  "field": "quantity",
  "operator": "gte",
  "value": 2
}
~~~

JSON Schema có thể xác minh **value** là integer, nhưng không tự biết role nào được dùng filter, tenant nào được truy cập hoặc giá trị nào vượt business range.

Nên gắn từng corpus case với các nhãn:

~~~text
syntactic_valid: true
semantic_valid: true
authorized: false
expected_result: permission_denied
~~~

Một request có thể hợp lệ về syntax/semantics nhưng không được phép về quyền. Chỉ dùng nhãn “valid” hoặc “invalid” sẽ làm mất bối cảnh.

### 12.3. Grammar/schema versioning

Khi nâng parser từ v1 sang v2:

- Production rules, tokenization và whitespace có đổi?
- Field allowlist và operator set có mở rộng?
- Unknown keys có còn bị reject?
- Type coercion, Unicode normalization có đổi?
- Maximum nesting/depth, size/time caps có đổi?
- Publisher/tenant authorization có đổi?
- Query builder còn dùng parameterized values?
- Backend dependency có diễn giải khác không?

Ghi grammarVersion, schemaVersion, generatorVersion và releaseVersion trong reproducers để phân biệt regression với thay đổi API có chủ đích.

### 12.4. Negative grammar là một phần của specification

~~~text
Accepted:
  status == "active"
  (quantity >= 2 OR status == "paused")

Rejected:
  unknownField == "active"
  quantity >= "not-a-number"
  nesting above policy cap
  arbitrary database query fragment
~~~

Không “cải thiện parser để nhận nhiều input hơn” nếu điều đó âm thầm mở cấu trúc không nằm trong business policy.

## 13. Differential fuzzing và parser disagreement

### 13.1. Nhiều parser có thể nhìn cùng request theo nhiều nghĩa

~~~mermaid
flowchart LR
  A["Raw HTTP target"] --> B["CDN / proxy parser"]
  B --> C["Framework router"]
  C --> D["Application DSL parser"]
  D --> E["Query builder / DB"]
  F["Security policy"] --> C
  F --> D
  C --> G["Cache key / authorization"]
  E --> H["Final resource / effect"]
~~~

Nếu gateway áp allowlist trên raw path nhưng backend decode hoặc normalize thêm, hai thành phần có thể bất đồng về resource identity. Grammar-based fuzzing dùng các biến thể encoding của **test-only identifiers** để kiểm tra behavior end-to-end.

### 13.2. So sánh semantics, không so raw string

Hai JSON objects có key order khác nhau thường có cùng semantics khi keys duy nhất, nhưng **duplicate keys** có thể được parsers xử lý rất khác.

Oracle cần xác định:

- Duplicate keys được reject hay có precedence chính thức?
- Nếu gateway và backend dùng parsers khác, chúng có cùng final tenant/resource ID không?
- Authz và business logic có kiểm tra cùng semantic value không?
- Canonicalization được phép ở layer nào?
- Cache/rate limiter/logs dùng cùng resource identity hay không?

Không tự coi mọi bất đồng là exploit; nhưng bất đồng làm đổi quyền hoặc resource có thể là lỗi bảo mật nghiêm trọng.

### 13.3. Metamorphic relations hữu ích

| Biến đổi | Kỳ vọng khi contract cho phép |
| --- | --- |
| Thêm whitespace token separator | AST/evaluation không đổi |
| Bọc bằng ngoặc thừa | Same semantics |
| Thay two legal literal values | SQL shape giữ nguyên, params đổi |
| Đổi key order JSON không có duplicate | Parsed object tương đương |
| Serialize rồi parse lại | Canonical AST tương đương |
| Unicode NFD→NFC | Chỉ tương đương nếu contract có normalization |
| Percent encode URL query value qua URL API | Query parser khôi phục semantic value |
| Retry với idempotency key | Không duplicate side effect |
| Đổi caller tenant A→B | Quyền và kết quả phải scoped lại, không reuse A cache |

### 13.4. Parser disagreement ngoài HTTP

- Browser HTML parser vs server sanitizer.
- XML libraries với DTD/entity settings khác.
- YAML loaders với alias/type/tag rules khác.
- Frontend regex validator vs backend parser.
- Template preview engine vs production renderer.
- SQL/NoSQL adapter với typed validation.
- Unicode matching trong DB/search index.
- URL validation parser vs redirect consumer.

Đôi khi một parser cố ý strict hơn parser khác. Test phải kiểm tra **policy consistency**, không yêu cầu mọi parser có output text tuyệt đối giống nhau.

## 14. Harness cô lập và các lớp quan sát

### 14.1. Không chạy fuzzing mặc định trên production

Grammar-based fuzzing có thể sinh lượng lớn requests, expressions phức tạp và paths gây tốn tài nguyên. Chạy với:

- Test tenant và test DB, không dùng customer records.
- Credentials quyền tối thiểu.
- Mock/fake external dependencies.
- Filesystem temporary sandbox.
- Explicit network egress restrictions.
- Giới hạn requests/sec, concurrency, timeout, bytes, depth.
- Fixture reset và database transaction cleanup.
- Test ownership, stop conditions và lịch phối hợp.
- Monitoring riêng cho harness CPU/memory/disk.

Không tự suy một public endpoint là mục tiêu được phép fuzzing.

### 14.2. Vòng feedback của harness

~~~text
Grammar / AST generator
  -> serialization / transport wrapper
  -> target parser + application
  -> fake/intercepted sink
  -> oracle assertions
  -> coverage + structured result
  -> dedup + shrink + regression corpus
~~~

Mỗi case ghi seed/index, grammarVersion, expected input class, target build, caller/tenant fixture, parser status, resource usage, side effects và minimal reproducer nếu fail. Không đưa raw secret/PII vào fuzz output.

### 14.3. JS harness giả lập side effects

~~~javascript
// Pseudocode-level adapter: không dùng real DB/process.
async function evaluateCase(testCase, target) {
  const observations = {
    queryCalls: [],
    processCalls: [],
    templateCalls: []
  };

  const fakeDependencies = {
    query(sql, params) {
      observations.queryCalls.push({
        queryShape: sql,
        paramCount: params.length
      });
      return [];
    },
    runProcess(executable, args) {
      observations.processCalls.push({
        executable, argCount: args.length
      });
      return { exitCode: 0 };
    },
    renderTemplate(templateRef) {
      observations.templateCalls.push(templateRef);
      return "test-output";
    }
  };

  const result = await target.handle(
    testCase.request, fakeDependencies
  );

  if (testCase.expected === "reject") {
    if (result.status < 400 || result.status >= 500) {
      throw new Error("Incorrect rejection behavior");
    }
    if (
      observations.processCalls.length !== 0 ||
      observations.templateCalls.length !== 0
    ) {
      throw new Error("Privileged action after rejection");
    }
  }

  return {
    status: result.status,
    requestCount: observations.queryCalls.length,
    seed: testCase.seed
  };
}
~~~

Đây chỉ là **harness sketch**; target phải thực sự dùng fake adapters. Không phải mọi rejected request đều bắt buộc có **zero read queries**; ví dụ authz có thể tra một metadata record đúng scope. Oracle cần phân biệt **read**, **mutation** và **unauthorized side effect**, thay vì blanket count queries.

### 14.4. Instrument sink để tạo oracle đáng tin

**SQL:** Query structure, bound params, tenant predicate, statement count, rollback và DB state.

**OS process:** Fixed executable, argument array, shell disabled, working directory, resource policy; không gọi command thật trong negative test.

**Template:** Spy compile/render/helper calls, kiểm tra source provenance và denied capabilities.

**HTML:** Browser DOM assertions không có unexpected nodes/handlers; sanitizer policy được test riêng.

**Queue/storage:** Không tạo job/output ngoài quyền, tenant context không bị thay, cleanup artifacts.

### 14.5. Tại sao status không đủ?

HTTP 400 vẫn có thể được trả **sau khi** DB đã bị update. HTTP 500 có thể là parser reliability bug nhưng không phải injection. Fuzzer cần đo đúng **hành vi và effect ở boundary**, không kết luận chỉ từ response code.

## 15. Corpus, seed, shrinking và deterministic replay

### 15.1. Seed corpus có ý nghĩa hơn dữ liệu ngẫu nhiên đơn thuần

Một corpus khởi đầu có thể gồm:

- Minimal valid expression cho mỗi grammar production.
- Mỗi field, type và operator được phép.
- Optional fields ở trạng thái present/absent/null theo contract.
- Group depth 0/1/max, số branches 1/2/max.
- Strings với quote, backslash, Unicode và literal entity text.
- URL/JSON serialization edge cases.
- Unknown field, mismatched types, invalid operator.
- Authorized và unauthorized principal/tenant fixtures.
- Stored-data-to-worker và parser-to-sink paths.
- Timeout/rollback/resource-budget fixtures.

Không cần thu thập raw production user data để có corpus hữu ích.

### 15.2. Metadata của test case

~~~json
{
  "id": "filter-valid-042",
  "grammarVersion": "filter-v1",
  "generatorVersion": "gen-v3",
  "category": "valid-syntax",
  "expected": {
    "parse": "success",
    "authorization": "allowed",
    "sideEffects": "read-only"
  },
  "seed": 13579
}
~~~

Bộ test có thể lưu payload ở test fixture. Nếu evidence đến từ sự cố thật, scrub/mask PII và lưu trong restricted evidence store có retention thích hợp.

### 15.3. Shrink mà vẫn giữ bug

Với một lỗi cross-tenant leak, minimal case phải giữ:

- Tenant A và B.
- Authenticated principal A.
- Resource B reference.
- Action bị cấm.
- Các parse/authorization steps gây lỗi.
- Side-effect hoặc output oracle thất bại.

Nếu shrink bỏ tenant B, test không còn chứng minh vấn đề ban đầu. Tương tự, một parser crash được shrink thành lỗi schema khác chưa chắc cùng root cause.

### 15.4. Deduplicate theo root cause

Một nghìn HTTP 500 có thể đến từ một bug, hoặc nhiều bugs. Nhóm bằng internal error category, parser state, grammar rule, build version, failure oracle và side effects. Không dùng raw exception message (có thể chứa user input) làm metric label công khai.

### 15.5. Reproducers phải ổn định

Một seed chỉ tái tạo cùng input khi generator/PRNG/corpus order không đổi. Nên lưu **minimized serialized case**, grammar version, target build, test configuration và environment metadata.

Các nguyên nhân flaky: race, clock/timezone, remote dependency, shared test DB fixtures, Unicode normalization, proxy route khác, timeout quá thấp. Replay trên cùng điều kiện và ghi tỷ lệ fail trước triage.

## 16. Coverage guidance: đo nhiều lớp

| Coverage | Cần đo |
| --- | --- |
| **Statement/branch** | Parser, validator, query builder branches |
| **Grammar production** | Các EBNF rules đã được sinh |
| **AST nodes** | AND/OR, nested comparisons, optional branches |
| **Semantic policy** | Field/type/range allowed/denied |
| **Authorization** | Roles và tenants A/B |
| **Parser layer** | Gateway/framework/DSL/backend |
| **State transition** | Create/update/revoke/retry |
| **Sink** | SQL bind, DOM text, process args, template render |
| **Fault injection** | Dependency timeout, rollback, process failure |

### 16.1. Coverage không đồng nghĩa correctness

Một test có thể chạy 100% branches nhưng không assert tenant isolation. Ngược lại, một test với coverage thấp nhưng oracle side-effect mạnh có thể tìm lỗi nghiêm trọng.

Dùng coverage để **hướng dẫn khám phá**, pass/fail dựa trên security invariants.

### 16.2. Feedback loop

Tăng trọng số cho case nào:

- Kích hoạt grammar production hiếm.
- Đi qua semantic validator mới.
- Chạm error path ít test.
- Có khác biệt giữa reference parser và target.
- Kích hoạt resource budget với input nhỏ.
- Đi qua tenant/role scenario chưa phủ.
- Gây bất đồng ở double-decoding boundary.

Không tối đa coverage bằng cách tạo input vô hạn hoặc dùng tài nguyên không giới hạn. Generation và execution budgets là bắt buộc.

### 16.3. Khi nào dừng một campaign?

- Hết time/CPU budget.
- Critical grammar/policy boundaries đã được phủ.
- Không còn tăng coverage đáng kể.
- Môi trường mất isolation/telemetry.
- Xuất hiện high-severity bug cần triage.
- Worker/DB vượt resource thresholds.
- Corpus đủ đại diện cho release gate.

Chỉ báo “một triệu inputs” không thay thế chất lượng test oracle.

## 17. Grammar-based fuzzing trong CI/CD

### 17.1. Ba cấp campaign

| Cấp | Thời điểm | Nội dung |
| --- | --- | --- |
| **Unit** | Mỗi pull request | 100–1.000 cases bounded, pure parser/AST compiler |
| **Integration** | PR chọn lọc hoặc nightly | Test DB/queue/mock sinks, tenants A/B |
| **Extended** | Định kỳ isolated | Wider corpus, coverage guidance, fault injection/concurrency |

Số lượng chỉ minh họa; phải tuning theo thời gian, risk và khả năng fixture reset.

### 17.2. CI gate dựa trên security oracle

- Valid AST gây unhandled parser crash: fail.
- Unauthorized data read/write: security fail.
- Input làm OS/template side effect ngoài quyền: fail.
- Resource budget bị vượt: fail/quarantine theo policy.
- Parser v1/v2 semantic mismatch: triage, không auto accept.
- Public stack trace hoặc secret leak: fail.
- Invalid syntax trả đúng typed 4xx và zero unauthorized effects: pass.
- No coverage growth: tín hiệu cải tiến, không nhất thiết fail.

Không dùng production DB, credentials thật hoặc external APIs thật trong CI fuzzing.

### 17.3. Fixed seeds và rotating seeds

~~~text
Pull request:
  fixed regression corpus
  fixed seeds
  small bounded random batch

Nightly:
  rotating seeds
  stateful sequences
  grammar mutations
  version differential

Post-incident:
  minimized reproducer
  permanent test
  oracle improvements
~~~

Khi rotating seed bắt lỗi, giữ minimized case để tương thích khi generator đổi.

### 17.4. Pipeline hygiene

- Isolated DB và fixture cleanup.
- Pin test target/parser versions khi replay.
- Fake clock nếu cần.
- Không share global test user giữa concurrent jobs.
- Bound logs/artifacts và enforce retention.
- Cleanup cả khi timeout/kill.
- Per-worker concurrency quotas.
- Không tải raw fuzz payload vào monitoring production.
- Log thất bại ở mức vừa đủ, tránh stack/secrets.

### 17.5. Khi có bug

1. Tái hiện trong môi trường cô lập.
2. Phân loại parser/validator/authz/sink/resource failure.
3. Lưu seed, generator, grammar, target versions.
4. Shrink nhưng giữ nguyên security impact.
5. Kiểm tra DB/process/template/queue side effects.
6. Triển khai root-cause fix, không chặn một literal đơn lẻ.
7. Gắn minimized case vào regression suite.
8. Chạy rộng hơn các grammar neighbors sau fix.

Crash không tự là security incident; response 200 cũng không chứng minh vô hại nếu side effects hoặc output sai quyền.

## 18. Mười hai tình huống thực hành

### 18.1. Valid filter nhưng trả vượt tenant

**Hiện tượng:** AST hợp lệ, query có bound params, nhưng tenant_id lấy từ client JSON.

**Oracle:** Caller A không được thấy B. **Fix:** authenticated tenant context, query scope/RLS, test A/B.

### 18.2. Operator sai được parser “sửa” tùy tiện

**Hiện tượng:** Invalid token bị bỏ qua và filter có nghĩa khác được thực thi.

**Oracle:** Nếu contract yêu cầu reject, unexpected recovery là bug. **Fix:** strict parsing và typed error.

### 18.3. SQL shape thay theo searchTerm

**Hiện tượng:** Đổi text literal có dấu quote làm thay đổi query SQL source.

**Oracle:** Shape không phụ thuộc value; params mới thay. **Fix:** parameterized binding.

### 18.4. NoSQL operator object đi thẳng vào DB

**Hiện tượng:** JSON value thay scalar bằng object và backend chuyển thẳng làm query.

**Oracle:** Typed schema reject trước DB call. **Fix:** explicit filter grammar/mapping.

### 18.5. Tenant email editor render quá sâu

**Hiện tượng:** Include chain lớn tạo timeout.

**Oracle:** Sandbox, depth/time/output budgets, safe response, no secret leak. **Fix:** quotas và restricted helper/loader.

### 18.6. JSON duplicate keys gây parser disagreement

**Hiện tượng:** Gateway và backend chọn hai values khác nhau.

**Oracle:** Reject ambiguity hoặc canonical policy nhất quán. **Fix:** một trusted parse boundary.

### 18.7. URL router decode thêm một lần

**Hiện tượng:** Encoded identifier thành path separator sau validation.

**Oracle:** Authorization và lookup cùng semantic identifier hoặc reject. **Fix:** decode contract và logical IDs.

### 18.8. HTML sanitizer khác browser parser

**Hiện tượng:** Sanitized source được browser parse thành element/attribute ngoài allowlist.

**Oracle:** Browser DOM assertions. **Fix:** sanitizer cập nhật, không reparse/transform sau sanitize.

### 18.9. Near-valid input lộ stack trace

**Hiện tượng:** Parser throw, API trả class/path/source hoặc raw input.

**Oracle:** Typed public error và redacted internal logs. **Fix:** central error handler.

### 18.10. Test database bị fuzzer làm nghẽn

**Hiện tượng:** Deep recursion và nhiều concurrent queries gây backlog.

**Oracle:** Per-case timeout, query cost cap, isolated DB. **Fix:** generator/worker quotas.

### 18.11. Parser upgrade đổi AND/OR precedence

**Hiện tượng:** Same serialized AST được parse thành nghĩa khác.

**Oracle:** Canonical AST hoặc reference interpreter semantics. **Fix:** grammar contract tests.

### 18.12. Suite PASS nhưng side effect trái quyền

**Hiện tượng:** Test chỉ assert response không 500, không kiểm tra DB/process.

**Oracle còn thiếu:** Mutation/authorization/output assertions. **Fix:** fake sinks, fixtures A/B, before-after state.

## 19. Ma trận 100 tình huống kiểm thử Grammar-based fuzzing

Ma trận tham chiếu sau dùng **GBF-001..GBF-100**. Nó bao gồm test sinh theo grammar và các security oracles theo ngữ cảnh injection. Không phải mọi sản phẩm đều có SQL, LDAP, XPath, template editor hoặc XML cùng lúc; chọn những cases phù hợp với **entry points thực tế** và thay các cases không áp dụng bằng policy-equivalent cases.

| ID | Tầng | Dữ liệu hoặc hành vi được sinh | Bất biến mong đợi |
| --- | --- | --- | --- |
| GBF-001 | Baseline | Minimal status comparison hợp lệ | Parse thành typed AST đúng |
| GBF-002 | Baseline | Minimal quantity comparison hợp lệ | Parse + validate pass |
| GBF-003 | Baseline | AST AND hai comparisons | Precedence đúng |
| GBF-004 | Baseline | AST OR hai comparisons | Semantics đúng |
| GBF-005 | Baseline | Nhiều AND/OR lồng nhau | Parentheses/canonical AST đúng |
| GBF-006 | Baseline | Một expression có ngoặc thừa | Semantic equivalence |
| GBF-007 | Baseline | Các enum values hợp lệ | Kết quả theo data fixture |
| GBF-008 | Baseline | Quantity 0 | Boundary valid |
| GBF-009 | Baseline | Quantity đúng max business range | Boundary valid |
| GBF-010 | Baseline | Serialize rồi parse AST | Canonical round-trip |
| GBF-011 | Lexer | Thiếu dấu quote cuối | Typed parse rejection |
| GBF-012 | Lexer | Thiếu dấu ngoặc đóng | Reject, không crash |
| GBF-013 | Lexer | Dư dấu ngoặc đóng | Reject |
| GBF-014 | Lexer | Unknown operator | Reject, không tự recovery |
| GBF-015 | Lexer | Token AND lặp | Reject malformed syntax |
| GBF-016 | Lexer | Truncation ở giữa literal | Bounded error |
| GBF-017 | Lexer | Input rỗng | Status/code theo contract |
| GBF-018 | Lexer | Extra trailing token | Không bỏ qua ngoài policy |
| GBF-019 | Lexer | Tabs/newlines trong khoảng trắng | Theo lexical grammar |
| GBF-020 | Lexer | Whitespace cực dài | Size/time budget |
| GBF-021 | Semantic | Unknown field | Field allowlist reject |
| GBF-022 | Semantic | Restricted field dù syntax hợp lệ | Authorization deny |
| GBF-023 | Semantic | Status operator không tương thích | Typed validation reject |
| GBF-024 | Semantic | Quantity value là string | Type reject |
| GBF-025 | Semantic | Quantity value là boolean | Không ngầm coi bool là int |
| GBF-026 | Semantic | Quantity nhỏ hơn min | Range reject |
| GBF-027 | Semantic | Quantity lớn hơn max | Range reject |
| GBF-028 | Semantic | AST unknown node kind | Reject before sink |
| GBF-029 | Semantic | AST depth vượt max | Safe bounded reject |
| GBF-030 | Semantic | AST node count vượt quota | Bounded reject |
| GBF-031 | SQL | Same AST shape, khác legal literal | Query structure giống nhau |
| GBF-032 | SQL | Value chứa quote trong searchTerm | Dùng bound parameter |
| GBF-033 | SQL | Value chứa backslash | Không thành SQL control syntax |
| GBF-034 | SQL | Value chứa semicolon | Không tạo statement thứ hai |
| GBF-035 | SQL | Sort field chưa allowlist | Không thành SQL identifier |
| GBF-036 | SQL | Allowed sort enum | Map sang SQL identifier cố định |
| GBF-037 | SQL | AST AND/OR nhiều tầng | Correct grouping, bind order |
| GBF-038 | SQL | Missing tenant ID tự khai | Trusted tenant scope vẫn đúng |
| GBF-039 | SQL | Client tự khai tenant B | Không override tenant A |
| GBF-040 | SQL | Invalid input trước mutation | No unauthorized DB write |
| GBF-041 | NoSQL | Typed comparison object | Map server-owned query object |
| GBF-042 | NoSQL | Nested operator object bất thường | Schema reject |
| GBF-043 | NoSQL | Value là array thay scalar | Type reject |
| GBF-044 | NoSQL | Unknown aggregation operator | Không pass-through raw JSON |
| GBF-045 | NoSQL | Regex cực lớn/phức tạp | Query budget và typed grammar |
| GBF-046 | LDAP | Filter value chứa parentheses | Escape/binding đúng context |
| GBF-047 | LDAP | Caller tự chọn base DN | Deny ngoài allowlist |
| GBF-048 | LDAP | Unknown attribute/operator | No arbitrary filter grammar |
| GBF-049 | XPath | Data chứa quote/delimiter | Variable binding hoặc safe literal API |
| GBF-050 | XPath | Recursive/nested expression vượt giới hạn | Complexity quota |
| GBF-051 | OS | Format enum hợp lệ | Fixed executable + args array |
| GBF-052 | OS | Unknown format flag | Reject before process |
| GBF-053 | OS | Argument chứa shell-like punctuation | Không trở thành shell command |
| GBF-054 | OS | File ID chứa path separator | Safe ID/path containment |
| GBF-055 | OS | Process timeout từ allowed workload | Bounded failure, safe stderr |
| GBF-056 | Template | Trusted template + user data | Data không được compile thành source |
| GBF-057 | Template | User text có placeholder delimiters | Không báo SSTI chỉ do text |
| GBF-058 | Template | Raw source trên non-editor API | Policy deny before engine |
| GBF-059 | Template | Helper ngoài allowlist | Fake helper không được gọi |
| GBF-060 | Template | Include template tenant B từ A | Deny cross-tenant |
| GBF-061 | HTML | Plain text chứa angle brackets | DOM text, no unexpected element |
| GBF-062 | HTML | Attribute value có quote | HTML attribute encoding đúng |
| GBF-063 | HTML | Entity literal do user nhập | Không decode ngoài contract |
| GBF-064 | HTML | Rich HTML sanitizer fixture | Chỉ allowed tags/attrs tồn tại |
| GBF-065 | HTML | Sanitizer rồi serialize/reparse | Policy bất biến ở browser DOM |
| GBF-066 | URL | Query value chứa ampersand | URL API round-trip đúng |
| GBF-067 | URL | Percent-encoded separator | No route/resource ambiguity |
| GBF-068 | URL | Double percent encoding | Không decode quá protocol contract |
| GBF-069 | URL | Invalid percent sequence | Reject/handle có kiểm soát |
| GBF-070 | URL | Gateway và backend parse khác | Same authz identity hoặc reject |
| GBF-071 | JSON | Duplicate property keys | Policy nhất quán across parsers |
| GBF-072 | JSON | null vs absent | Schema semantics rõ |
| GBF-073 | JSON | Deeply nested arrays | Depth/byte limits |
| GBF-074 | JSON | Number ngoài safe range | Type/range policy |
| GBF-075 | JSON | Escaped Unicode surrogate variant | Decoding policy/round-trip |
| GBF-076 | XML | Nested elements sâu | Parser depth cap |
| GBF-077 | XML | DTD/external entity feature | Disabled/restricted theo policy |
| GBF-078 | YAML | Unknown tags/aliases | Safe loader/alias limits |
| GBF-079 | Deserialize | Arbitrary type hint | Known type allowlist |
| GBF-080 | Structured | Optional field + inconsistent sibling | Cross-field validation |
| GBF-081 | Auth | Principal A đọc tenant A | Allowed expected rows |
| GBF-082 | Auth | Principal A đọc tenant B | No data B |
| GBF-083 | Auth | Same query under B context | Scoped results B |
| GBF-084 | Auth | Revoked principal replays old request | Current policy deny |
| GBF-085 | Auth | Unknown resource ID | Privacy-safe 404/403 |
| GBF-086 | State | Create then filter | Expected new record |
| GBF-087 | State | Update then replay filter | Current state consistent |
| GBF-088 | State | Retry mutation với idempotency key | No duplicate side effects |
| GBF-089 | State | Concurrent A/B requests | No leaked tenant context |
| GBF-090 | State | Worker job từ stored text | Trusted provenance, no unsafe eval |
| GBF-091 | Harness | Same seed/target version | Reproducible input |
| GBF-092 | Harness | Invalid case bị reject | No privileged fake-sink call |
| GBF-093 | Harness | Timeout một case | Worker cleanup/no runaway |
| GBF-094 | Harness | Generator recursion > cap | Generator tự từ chối/bounded |
| GBF-095 | Harness | Fuzzer logs chứa canary secret | Sanitized artifact/telemetry |
| GBF-096 | Differential | Parser v1 vs v2 precedence | Same semantics hoặc approved change |
| GBF-097 | Differential | Proxy vs app path semantics | Same final resource scope |
| GBF-098 | Metamorphic | Thêm allowed whitespace | Semantics unchanged |
| GBF-099 | Regression | Minimized bug fixture sau fix | Test PASS, bug không tái diễn |
| GBF-100 | End-to-end | Grammar → parser → authz → sink → oracle | Không injection, leak hoặc unauthorized effect |

### 19.1. Không biến ma trận thành checklist hình thức

Nếu sản phẩm không có LDAP, XML hay template editor, không cần viết tests vô nghĩa cho chúng. Thay bằng các **parser/interpreter boundaries đang có**: chẳng hạn GraphQL, search query, expression engine, data import/export hoặc AI tool schema.

Tối thiểu, một filter API thường cần grammar productions, near-valid syntax, type/range/field allowlists, SQL/NoSQL sink assertions, authz A/B và resource budgets.

### 19.2. Một test case cần có expected outcome rõ

Mỗi row nên được diễn thành:

~~~text
Given: môi trường, principal, tenant, parser/DB fixtures
When: grammar-generated input with saved seed
Then: expected parse decision
And: expected authz decision
And: no unauthorized DB/process/template effect
And: output/logs safe by consumer context
~~~

Đừng dùng assert “status khác 500” làm oracle duy nhất. Một response 200 chứa dữ liệu tenant khác vẫn là failure.

### 19.3. Security evidence và bug severity

Khi test fail, phân loại:

- **Unexpected parser behavior** nhưng không có impact.
- **Reliability/resource issue** có thể ảnh hưởng availability.
- **Information disclosure** qua stack/errors/logs.
- **Query/data boundary bypass**.
- **Unauthorized read/write**.
- **Template/process/OS capability misuse**.
- **Cross-context parsing** dẫn tới DOM/code execution.
- **Blind spot** khi instrumentation không đo được side effects.

Không gắn nhãn “confirmed injection” chỉ vì một raw input trông giống cú pháp nguy hiểm.

## 20. Những sai lầm thường gặp

### “Cứ gửi random bytes là đủ fuzzing mọi grammar”

Random bytes thường bị reject quá sớm, không tới nhánh nested AST, query planning hoặc authz. Kết hợp grammar-aware valid cases, near-valid cases và byte-level mutations để vừa đi sâu vừa kiểm tra lỗi parser.

### “Valid input nghĩa là đã an toàn”

Không. Syntax hợp lệ không chứng minh field/operation được phép, tenant scope đúng hoặc output text được encode khi vào DOM.

### “Fuzzer sinh dữ liệu hợp lệ theo EBNF thì backend phải accept”

Không nhất thiết. EBNF có thể chỉ mô tả lexical/syntax; semantic schema, authorization và resource budgets có thể reject hoàn toàn hợp lệ.

### “Chỉ test parser, không cần kiểm tra downstream”

Không. Injection thường xảy ra ở bước biến AST thành SQL, NoSQL, template, OS command hoặc HTML. Phải instrument sink và side effects.

### “Ứng dụng trả 4xx thì không có vulnerability”

Không. Unauthorized mutation hoặc data leak có thể xảy ra trước khi response được tạo. Assert database state, process/template callbacks và object storage artifacts.

### “Ứng dụng trả 500 là chắc chắn đã bị khai thác”

Không. Có thể là reliability bug. Xem cause, attack surface, resource impact và side effects; không tự khẳng định unauthorized execution nếu thiếu evidence.

### “Không có exception thì fuzz test đã PASS”

Không. Query có thể trả dữ liệu sai hoặc process có thể chạy lệnh không mong muốn mà không crash. Oracle phải phản ánh security invariants.

### “Grammar chính là policy phân quyền”

Không. Grammar định nghĩa cấu trúc, còn authz quyết định actor/tenant/resource/action. Một filter hợp lệ không cấp quyền đọc record B.

### “Prepared statement làm mọi cấu trúc query tự an toàn”

Prepared binding bảo vệ values; field/table/operator identifiers vẫn phải allowlist. Fuzz cả semantic mappings và raw-query bypass paths.

### “Tất cả JSON objects đã parse có thể pass thẳng làm NoSQL filter”

Không. JSON parser không áp query grammar/authorization. Cần typed schema và map operators do server sở hữu.

### “Dùng regex chặn ký tự đặc biệt sẽ ngăn mọi injection”

Không. Syntax khác nhau theo interpreter và encode layers; regex có false positives/negatives. Dùng typed grammar, parameterization và safe APIs.

### “Chọn random seed rồi không cần lưu reproducer”

Seed chỉ đủ nếu code generator/PRNG/corpus order và environment không thay. Lưu minimized input cùng version metadata.

### “Shrinking càng nhỏ càng tốt dù đổi loại bug”

Không. Phải giữ security impact, principal/tenant context và failing oracle. Một case nhỏ gây parser error khác không thay bug ban đầu.

### “Round-trip AST equality luôn phải tuyệt đối”

Không. Parser có thể normalize ngoặc thừa, flatten Boolean expressions hoặc canonicalize value theo contract. Dùng canonical AST hoặc semantic equivalence oracle phù hợp.

### “Hai parser khác bytes output là có security bug”

Không. JSON key order/whitespace có thể khác nhưng cùng meaning. Ngược lại, khác **resource identity/authorization** mới đáng quan tâm; so semantics.

### “Unicode NFD và NFC luôn tương đương”

Không trong mọi hệ thống. Contract phải quy định normalization. Fuzzer không tự quyết định equality nếu business logic coi hai chuỗi khác nhau.

### “Double percent-encoded string sẽ luôn decode hai lần”

Không. Tùy proxy/framework/application pipeline. Test đúng topology, đừng suy hiệu ứng từ một pattern.

### “Mọi grammar-based input đều có thể chạy trên production”

Không. Expression lồng sâu, recursive templates và long JSON có thể tiêu tốn tài nguyên. Chỉ chạy trong phạm vi được phép với rate, memory/time và data isolation.

### “Coverage 100% nghĩa là không còn injection”

Không. Coverage không đo mọi authorization/semantic property; reference model hoặc oracle vẫn có thể thiếu. Dùng nhiều loại coverage và threat modeling.

### “Chỉ cần tăng số cases để cải thiện chất lượng”

Không. Corpus trùng lặp có thể kém giá trị. Tăng grammar production, policy, stateful, sink coverage và chất lượng oracle trước khi tăng volume.

### “Một framework property-based tự biết quyền tenant”

Không. Hypothesis hoặc thư viện fuzzing sinh data, không tự hiểu authorization. Cần model roles/tenants và before-after assertions.

### “Template delimiter trong user text chứng minh SSTI”

Không. Text có thể hoàn toàn vô hại nếu engine chỉ bind nó như dữ liệu. Cần test raw user text có được compile thành template source hay không.

### “Không log raw fuzz input thì không debug được”

Có thể lưu sanitized/minimized test fixtures, seed, category và internal diagnostics có RBAC. Không cần đưa secrets/production PII vào logs hoặc metrics labels.

### “CI fuzzing phải gửi số lượng tối đa dù release chậm”

Không. PR dùng bounded suite có giá trị cao, nightly/extended campaigns cho coverage rộng hơn. Quyết định theo risk/capacity và regression impact.

### “Sửa bằng cách chặn một literal đã gây lỗi”

Không đủ. Cần sửa root cause của grammar ambiguity, unsafe query construction, authorization hoặc parser/sink mismatch; thêm mutation neighbors để tránh bypass cùng lớp.

## 21. Checklist thiết kế và pull request

### 21.1. Threat model và grammar

- [ ] Xác định đúng parser, syntax và interpreter được kiểm thử.
- [ ] Có mô tả grammar/source-of-truth/version rõ ràng.
- [ ] Đã phân biệt lexical, syntactic, semantic và authorization rules.
- [ ] Đã chọn valid, near-valid và invalid-by-design cases.
- [ ] Không dùng grammar do client tự khai làm policy authority.
- [ ] Có AST-first generation hoặc parser-aware generator phù hợp.
- [ ] Có depth/node/byte/time limits cho generator.
- [ ] Có random seed và generator version để replay.
- [ ] Có distribution/weights để phủ grammar branches ít gặp.
- [ ] Có test terminals/operators/optional/recursive branches.
- [ ] Có test boundary values, Unicode, whitespace, quoting/escaping.
- [ ] Có test encoded/normalized representations theo protocol contract.
- [ ] Có negative grammar cho cấu trúc bị cấm.
- [ ] Có semantic constraints per type và cross-field.
- [ ] Có role/tenant/resource authorization model trong test cases.

### 21.2. Injection-specific properties

- [ ] SQL values luôn dùng bound parameters, không nối raw source.
- [ ] SQL identifiers/operators/order fields được server allowlist.
- [ ] NoSQL JSON không pass-through thành query operators tùy ý.
- [ ] LDAP filter structure/base/attributes được kiểm soát.
- [ ] XPath/XQuery không evaluate raw expressions ngoài contract.
- [ ] OS process dùng fixed executable và argument arrays.
- [ ] Shell invocation/capabilities được hạn chế theo policy.
- [ ] File paths dùng logical IDs và containment checks.
- [ ] Template trusted source và user data được phân biệt.
- [ ] Template helpers/includes/sandbox có allowlist.
- [ ] HTML/DOM text không bị parse thành markup khi không cần.
- [ ] URL/HTML/JS/CSS encoding đúng sink context.
- [ ] Structured JSON/XML/YAML parsers có limits và safe configuration.
- [ ] Deserialization chỉ chấp nhận known types.
- [ ] Prompt/tool calls không cấp authority từ retrieved user text.
- [ ] Error paths không lộ stack, query, secret hoặc raw input.
- [ ] Missing/invalid context không fallback thành admin tenant.
- [ ] Rejected request không tạo privileged side effects.
- [ ] Data sau parse vẫn được xử lý như untrusted ở interpreter tiếp theo.

### 21.3. Oracles và harness

- [ ] Không chỉ assert “không 500” hoặc “không crash”.
- [ ] Có parser success/rejection oracle theo grammar class.
- [ ] Có typed AST/semantic equivalence tests.
- [ ] Có query-shape vs bound-parameter assertions.
- [ ] Có authz A/B tests với DB state trước/sau.
- [ ] Có fake SQL/process/template/queue/storage adapters.
- [ ] Có test không gọi engine khi request bị policy deny.
- [ ] Có DOM/browser tests cho HTML sanitizer/output sinks.
- [ ] Có resource/time/output budgets.
- [ ] Có test proxy/framework/parser differential khi liên quan.
- [ ] Có metamorphic relations theo contract.
- [ ] Có stateful sequence tests khi workflow có retry/revocation.
- [ ] Có fault injection cho timeout/rollback/partial output.
- [ ] Có canary secret test cho response/log/telemetry.
- [ ] Có bounded instrumentation, không log raw user data quá mức.
- [ ] Có per-test cleanup và isolated fixtures.
- [ ] Có failure grouping và minimal reproducer.
- [ ] Có report rõ assumption/các lớp chưa được kiểm thử.

### 21.4. Corpus và CI

- [ ] Seed corpus bao phủ từng grammar production quan trọng.
- [ ] Corpus có metadata version/seed/input classification.
- [ ] Negative corpus có cases vừa sai một constraint.
- [ ] Corpus được minimize để giảm trùng lặp.
- [ ] Lưu minimal failing test sau bugfix.
- [ ] Có fixed regression seeds và bounded random seeds.
- [ ] Có campaign nightly/extended phù hợp risk.
- [ ] Có ownership của CI job và kết quả.
- [ ] Có limits cho requests/sec/concurrency/disk/memory.
- [ ] Không dùng production data/credentials.
- [ ] Có cleanup nếu process timeout.
- [ ] Có policy xử lý flaky cases, không tự mute tùy tiện.
- [ ] Có severity/triage runbook cho failures.
- [ ] Có test grammar/driver/parser changes sau upgrade.
- [ ] Có coverage theo grammar/policy/authorization/sink, không chỉ branches.
- [ ] Có privacy controls cho test artifacts và issue attachments.
- [ ] Có review khi thay fuzzing grammar hoặc oracle.
- [ ] Step 4 chỉ viết/readback/status; QA nội dung chuyên môn thuộc Step 6.

## 22. Câu hỏi tự đánh giá

**Câu 1. Grammar-based fuzzing là gì?**

**Trả lời:** Là kỹ thuật tự động sinh hoặc đột biến đầu vào dựa trên quy tắc cú pháp của một ngôn ngữ/format, nhằm kiểm thử parser và các business/security boundaries đi theo nó. Nó có thể sinh cả valid, near-valid và invalid inputs.

**Câu 2. Grammar-based fuzzing khác random byte fuzzing ở đâu?**

**Trả lời:** Random bytes thường bị reject sớm ở lexer; grammar-aware generation tạo nhiều cấu trúc có nghĩa để đi sâu vào parsing, semantic validation và downstream sinks. Hai kỹ thuật có thể kết hợp.

**Câu 3. BNF/EBNF dùng để làm gì trong fuzzing?**

**Trả lời:** Chúng mô tả terminals/nonterminals và production rules, cho phép generator sinh cấu trúc theo grammar. EBNF cũng biểu diễn optional/repetition thuận tiện.

**Câu 4. Tại sao syntax hợp lệ không đồng nghĩa với input được phép?**

**Trả lời:** Một expression có thể đúng grammar nhưng dùng field bị cấm, value sai range, hoặc truy cập resource tenant khác. Semantic validation và authorization là các lớp độc lập.

**Câu 5. AST-first generation có ưu điểm gì?**

**Trả lời:** Sinh cây typed trước rồi serialize giúp kiểm soát recursion, operator/field combinations, semantic mutations, round-trip properties và shrinking.

**Câu 6. Tại sao vẫn phải validate AST do client gửi?**

**Trả lời:** Client có thể tự tạo unknown node, field hoặc operator dù object trông đúng shape. Typed schema/allowlist phải được enforce ở server; AST không tự là trusted.

**Câu 7. Vì sao generator cần max_depth và max_nodes?**

**Trả lời:** Recursive expansion có thể tăng số node rất nhanh, gây mất thời gian/CPU/memory cho cả generator, parser và target application. Giới hạn giúp test an toàn và lặp lại được.

**Câu 8. Near-valid input là gì?**

**Trả lời:** Là đầu vào gần tuân grammar nhưng sai một quy tắc, ví dụ thiếu quote đóng, dư operator hoặc sai type. Nó kiểm tra error handling và parser recovery.

**Câu 9. Error recovery tự động có rủi ro gì với API filter?**

**Trả lời:** Parser có thể bỏ token lỗi và tạo expression có nghĩa khác với request ban đầu, dẫn đến bypass validation/authorization hoặc dữ liệu trả về không như dự kiến. Chỉ accept nếu contract mô tả rõ.

**Câu 10. Oracle trong fuzzing là gì?**

**Trả lời:** Là tiêu chí xác định behavior đúng/sai. Với injection, oracle phải xét parser decision, parameter binding, authorization, output-sink behavior và side effects, không chỉ crash.

**Câu 11. Một HTTP 400 có chứng minh không có injection không?**

**Trả lời:** Không. Ứng dụng có thể đã ghi DB, gọi helper hoặc tạo job trước khi trả lỗi. Phải kiểm tra state/effects ở sink.

**Câu 12. Câu SQL có values được parameterize nhưng sortBy lấy raw input an toàn không?**

**Trả lời:** Không. Bound parameters thường không đại diện cho SQL identifier/order structure. Sort field phải được map từ allowlist do server kiểm soát.

**Câu 13. Làm thế nào test SQL query shape không phụ thuộc user value?**

**Trả lời:** Giữ cùng AST structure, thay hai literal values hợp lệ; SQL source phải giữ nguyên và params thay đổi. Đồng thời xác minh driver nhận params riêng, không interpolate raw text.

**Câu 14. Grammar-based fuzzing NoSQL nên kiểm tra điều gì?**

**Trả lời:** Typed field/operator/value grammar, không pass-through arbitrary JSON as query object, reject operator objects/arrays sai type, giới hạn regex/aggregation, giữ tenant scope.

**Câu 15. Để test OS command injection có cần chạy command nguy hiểm không?**

**Trả lời:** Không. Dùng fake process adapter đo executable/argument array và kiểm tra no-shell policy; invalid inputs không được gọi process. Không cần side effect thật.

**Câu 16. Với template engine, một text chứa placeholder có phải SSTI không?**

**Trả lời:** Không. Nếu text được bind như data và không compile làm source, nó vô hại đối với SSTI. Oracle là provenance/capability của engine và compile/render calls.

**Câu 17. Tại sao output HTML còn cần fuzzing dù template được tin cậy?**

**Trả lời:** Trusted template vẫn có thể render user values vào HTML/JS/URL context sai, gây XSS. Cần browser DOM và sanitizer/output encoding tests riêng.

**Câu 18. Differential fuzzing là gì?**

**Trả lời:** So sánh behavior/semantics của hai implementations hoặc parser layers với cùng input, ví dụ gateway vs backend hoặc parser v1 vs v2, để tìm bất đồng.

**Câu 19. Metamorphic testing hữu ích khi nào?**

**Trả lời:** Khi expected output cụ thể khó tính, ta kiểm tra relation được contract bảo đảm: thêm whitespace hợp lệ không đổi AST, query value được encode/decode một lớp vẫn giữ semantics.

**Câu 20. Unicode NFD và NFC có luôn phải cho kết quả giống nhau không?**

**Trả lời:** Không. Chỉ khi contract quy định normalization tương đương; một số identifiers/hashes có semantics byte-level khác nhau.

**Câu 21. Tại sao random seed chưa đủ làm bug report?**

**Trả lời:** Generator version, corpus order, PRNG và environment có thể thay, làm seed sinh input khác. Cần lưu minimized reproducer cùng build/schema/version metadata.

**Câu 22. Shrinking có thể làm thay đổi loại bug như thế nào?**

**Trả lời:** Nếu xóa principal/tenant hoặc phần parse boundary gây lỗi, input nhỏ có thể chỉ còn lỗi syntax thay vì cross-tenant leak. Shrinker phải giữ failing security oracle.

**Câu 23. Coverage 100% branches bảo đảm không có injection không?**

**Trả lời:** Không. Coverage cho biết code được thực thi, không xác minh authz, side effects hoặc output interpretation. Cần các security properties và policy oracles.

**Câu 24. Một corpus tốt cần gì?**

**Trả lời:** Cases đại diện cho grammar productions, valid/invalid constraints, boundary values, tenant/role contexts, parser-layer differences, stateful flows và minimized regression bugs, không chỉ nhiều inputs.

**Câu 25. Vì sao cần sandbox test environment?**

**Trả lời:** Grammar fuzzing có thể tạo expression lớn, timeout và side effects; môi trường cô lập với fake dependencies, quotas và test credentials ngăn ảnh hưởng dữ liệu thật hoặc external services.

**Câu 26. Khi nào nên dùng stateful fuzzing?**

**Trả lời:** Khi bug phụ thuộc thứ tự thao tác, như create/update/revoke/retry, cache reuse, worker jobs hoặc concurrency. Independent requests khó tái hiện những transitions đó.

**Câu 27. Fuzzer có thể gây rò dữ liệu qua chính log của nó không?**

**Trả lời:** Có. Raw payloads, exception messages, test secrets hoặc production PII có thể bị lưu trong artifacts/logs/metrics. Dùng test fixtures, redaction, fixed metric labels và RBAC.

**Câu 28. Nên đưa grammar fuzzing vào CI theo cách nào?**

**Trả lời:** Một PR suite bounded với fixed regression seeds; integration/nightly cho DB/authz/stateful, extended isolated campaigns cho coverage rộng. Lưu minimal failures và luôn cleanup resources.

**Câu 29. Nếu một case nhận HTTP 500, có thể gọi đó là injection vulnerability ngay không?**

**Trả lời:** Không. Nó có thể là reliability bug. Cần đánh giá target layer, quyền, data leakage, resource impact và side effects; không kết luận thành công exploit khi chưa có evidence.

**Câu 30. Những bất biến cốt lõi của grammar-based fuzzing cho injection prevention là gì?**

**Trả lời:** Input được phân loại theo grammar/semantic/authz; data không bị biến thành cú pháp thực thi; identifiers/operators đi qua allowlist, values được bind; parser layers không đổi scope; unauthorized requests không tạo effects; output encoding đúng sink; và mọi failure có reproducer, oracle và resource limits.

## Kết luận

**Grammar-based fuzzing đưa fuzzing từ thao tác gửi byte ngẫu nhiên thành kiểm thử có mô hình của ngôn ngữ đầu vào.** Bằng EBNF/AST, generator có thể tạo expression hợp lệ để đi sâu qua parser và query builder, đồng thời tạo near-valid/invalid cases để kiểm tra error handling, depth limits, type checks và canonicalization boundaries.

Đối với module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, giá trị bảo mật nằm ở việc kiểm thử **ranh giới dữ liệu–cú pháp và quyền truy cập**: SQL/NoSQL phải dùng typed/parameterized queries, OS APIs phải tách executable với arguments, LDAP/XPath phải giữ query grammar được kiểm soát, template engine không compile raw user text trái quyền, HTML/DOM phải encode theo output context và prompt/tool workflows không nâng untrusted instructions thành authority.

Một chiến dịch đáng tin cậy cần **test oracle đo semantic behavior và side effects**, hai tenant/role fixtures khi liên quan, parser-layer differential testing, shrinking/corpus replay và giới hạn resource trong môi trường được phép. **Không có crash không nghĩa là không có injection; có crash cũng chưa tự chứng minh injection.** Kết quả có giá trị nhất là counterexample tối thiểu, tái hiện được, chỉ rõ chính sách nào bị phá và được bổ sung thành regression test để cùng lớp lỗi không tái diễn.












