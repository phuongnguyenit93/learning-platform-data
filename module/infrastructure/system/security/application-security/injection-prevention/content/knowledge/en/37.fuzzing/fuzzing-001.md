# Mutation fuzzing: biến đổi dữ liệu đầu vào để kiểm thử ranh giới injection

## 1. Mutation fuzzing là gì?

**Mutation fuzzing** là kỹ thuật kiểm thử tự động tạo ra các input mới bằng cách **biến đổi những input mẫu đã có (seeds)**, sau đó đưa chúng vào hệ thống cần kiểm tra và quan sát lỗi hoặc vi phạm thuộc tính bảo mật. Khác với việc chỉ lập vài test cases cố định, mutation fuzzing liên tục thay đổi bytes, ký tự, token, cấu trúc hoặc một phần trường dữ liệu để khám phá **những tình huống mà người viết test chưa dự đoán**.

Trong chương **Fuzzing** của mô-đun **Injection Prevention**, mục đích không chỉ là tìm crash của parser. Mục tiêu sâu hơn là kiểm tra xem **dữ liệu không tin cậy** có bị nâng thành **cú pháp SQL/NoSQL, lệnh hệ điều hành, filter LDAP/XPath, template expression, HTML/JavaScript hoặc instruction có quyền** hay không. Các hàng rào như parameterized queries, output encoding, schema validation và process argument separation phải giữ đúng khi input bị biến dạng.

Ví dụ một endpoint cho phép tìm đơn theo chuỗi tên. Seed thông thường:

```json
{"customerName":"An","pageSize":20}
```

Một mutator có thể thử biến đổi giá trị tên, thay loại dữ liệu, lặp trường, thay đổi escape sequences hoặc tăng độ sâu cấu trúc. Fuzzer kiểm tra: server **từ chối input sai hợp đồng một cách có kiểm soát**, còn input hợp lệ vẫn được xử lý như **dữ liệu**, không thay đổi cấu trúc câu query.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa mutation fuzzing, generation-based fuzzing, property-based testing và testing theo corpus cố định.
2. Xác định **input boundary**, seed corpus, mutation operators, feedback và test oracle.
3. Tổ chức mutations ở mức bytes, tokens, cấu trúc và semantics để không chỉ tạo input vô nghĩa.
4. Xây dựng các thuộc tính kiểm thử cho SQL/NoSQL, OS command, HTML/XSS, LDAP/XPath, template và prompt-related workflows.
5. Viết một harness mutation fuzzing xác định được seed (deterministic), có giới hạn và không gây side effects ngoài ý định.
6. Tận dụng fuzzing engine/coverage feedback của Go hoặc các công cụ tương đương mà không nhầm coverage với bảo đảm an toàn.
7. Triage, minimize, phân loại và lưu regression corpus sau khi phát hiện lỗi.
8. Thiết lập fuzzing trong CI và lab cô lập, có quota tài nguyên, thời gian, telemetry và kiểm soát dữ liệu nhạy cảm.

**Giới hạn kiểm thử:** chỉ fuzz hệ thống hoặc môi trường đã được cho phép; dùng dữ liệu giả, không phát tán input vào production, không tạo request gây phá hoại và không thử truy cập tài nguyên ngoài phạm vi được giao.

## 2. Vòng lặp mutation fuzzing

```mermaid
flowchart TD
    A["Seed corpus: input hợp lệ và trường hợp biên"] --> B["Chọn seed"]
    B --> C["Mutation engine: byte/token/structure"]
    C --> D["Giới hạn kích thước, độ sâu, runtime"]
    D --> E["Harness -> parser/service/safe sink"]
    E --> F["Oracle: crash, hang, invariant, side effect"]
    E --> G["Feedback: coverage / response / new state"]
    G --> H{"Input có ích?"}
    H -->|"Có"| I["Lưu corpus có kiểm soát"]
    H -->|"Không"| B
    I --> B
    F --> J{"Tìm failure?"}
    J -->|"Có"| K["Dedup, minimize, triage, regression"]
    J -->|"Không"| B
```

Các thành phần chính:

- **Seed corpus:** những input ban đầu, thường gồm mẫu hợp lệ và một số lỗi biên đã biết.
- **Mutator:** biến đổi input; có thể thay một byte, cắt/gắn token, hoặc thay field trong object.
- **Target/harness:** adapter gọi chính API cần test, kiểm soát setup/teardown.
- **Oracle:** tiêu chuẩn phân biệt hành vi chấp nhận được với lỗi cần điều tra.
- **Feedback:** thông tin giúp lựa chọn input tiếp theo; có thể là code coverage, branch coverage, trạng thái response hoặc những đường xử lý mới.
- **Corpus manager:** giữ những input hữu ích, giảm trùng và lưu provenance.
- **Triage/minimizer:** đưa failure dài về trường hợp tái hiện ngắn, giữ nguyên điều kiện lỗi.

**Đừng đánh giá fuzzer chỉ bằng số lượng input đã sinh.** Một triệu request không đi vào các nhánh xử lý quan trọng có thể kém hữu ích hơn một corpus nhỏ nhưng đa dạng, với oracle rõ ràng.

## 3. Mutation-based, generation-based và property-based khác nhau thế nào?

| Kỹ thuật | Input xuất phát từ đâu? | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Mutation-based fuzzing** | Biến đổi seeds thật hoặc mẫu đã chuẩn bị | Nhanh khám phá biến thể gần luồng thực tế; tái sử dụng corpus | Mutation mù có thể chỉ tạo input bị parser từ chối |
| **Generation-based fuzzing** | Grammar/schema hoặc model sinh input từ đầu | Tạo cấu trúc hợp lệ, tiếp cận trạng thái sâu | Grammar cần bảo trì, dễ thiếu trường hợp không mong đợi |
| **Coverage-guided fuzzing** | Có thể dùng mutation và feedback từ coverage | Giữ input mở nhánh mới, tối ưu khám phá | Coverage cao không chứng minh security invariant |
| **Property-based testing** | Generators và properties được định nghĩa | Kiểm tra bất biến với nhiều giá trị; có shrink | Không tự quan sát OS/DB side effects nếu harness không đo |
| **Example-based tests** | Cases thủ công cố định | Dễ hiểu, ổn định, kiểm tra regression | Khó bao phủ tổ hợp không lường trước |
| **Differential testing** | Cùng input trên hai parser/implementation | Phát hiện cách hiểu không thống nhất | Hai kết quả khác nhau chưa tự chứng minh lỗ hổng |

Các kỹ thuật **có thể kết hợp**. Một generator tạo JSON hợp lệ; mutator làm lệch một số trường; coverage feedback chọn trường hợp đi sâu; property xác nhận query vẫn parameterized; differential runner so cách gateway và backend decode cùng bytes.

### Điều cần tránh

- Gọi bất kỳ vòng lặp random nào là “coverage-guided” dù không đo coverage.
- Coi **không crash** là bằng chứng không có injection.
- Chỉ sinh toàn malformed JSON rồi kết luận đã kiểm thử được SQL query builder.
- Dùng grammar tạo **chỉ input hợp lệ**, bỏ qua duplicate keys, invalid UTF-8 và parser disagreements.
- Tự chạy test với dữ liệu nhạy cảm của production vì cho rằng random mutation sẽ che danh tính.

## 4. Xác định target và trust boundary trước khi fuzz

Một ứng dụng có nhiều **điểm dữ liệu được diễn giải**. Hãy đặt fuzzer đúng vào nơi có thể quan sát ranh giới dữ liệu/cú pháp.

| Target | Input | Bất biến cần kiểm tra |
| --- | --- | --- |
| HTTP body parser | Raw bytes, content type | Không crash, không chấp nhận framing/encoding mơ hồ |
| API validator | JSON object | Sai schema bị từ chối trước side effect |
| SQL query builder | Tên/ID/filter từ caller | SQL source cố định, dữ liệu ở bound parameters |
| NoSQL query builder | Filter/value | User không tạo operator hoặc field ngoài registry |
| Process invocation builder | File/resource ID | Executable/flags cố định, input không thành lệnh |
| LDAP/XPath filter | Search value | Giá trị không đổi expression structure ngoài ý định |
| Template renderer | User-visible text | Text không trở thành template source |
| HTML/DOM renderer | Text hoặc rich content | Không xuất hiện thẻ/attribute/script mới |
| URL builder | Query/path component | URL scheme/origin/route policy không đổi |
| File/open handler | ID/path | File ngoài quyền không được mở |
| LLM workflow | Retrieved document/tool output | Untrusted content không được dùng làm instruction/tool authority |
| Logging/error response | Raw invalid data | Không echo bí mật hoặc biến dữ liệu thành HTML/log command |

**Cần xác định source và sink, không chỉ endpoint name.** Một chuỗi từ database có thể từng do user tạo, rồi nhiều ngày sau được đưa vào `innerHTML` của trang admin: đó là **second-order injection** và cần một target fuzz riêng ở renderer.

### Đường kiểm thử hai tầng

```text
request bytes
  -> HTTP decoder/parser
  -> schema validator
  -> typed application command
  -> authorization
  -> query builder / process builder / renderer
  -> result serializer

Mutation fuzzing:
  - tại raw-byte boundary để tìm parse ambiguity
  - tại typed-data boundary để kiểm tra security invariant
  - tại sink adapter để kiểm tra lời gọi thực
```

## 5. Test oracle là phần quan trọng hơn payload

**Oracle** xác định một lần chạy là PASS, reject hợp lệ hay failure. Không có oracle phù hợp, fuzzer chỉ tạo nhiều dữ liệu và báo một danh sách ngoại lệ khó dùng.

### Những oracle khác nhau

1. **Crash oracle:** process chết, signal bất thường, uncaught exception ngoài tập expected.
2. **Hang/timeout oracle:** target vượt deadline hoặc không cleanup.
3. **Memory-safety oracle:** sanitizer phát hiện out-of-bounds/use-after-free ở native component.
4. **Schema oracle:** input sai bị từ chối; input thuộc contract không bị đổi nghĩa.
5. **Data/code separation oracle:** query text/argv/template source cố định theo code; input chỉ nằm trong parameter/value.
6. **Authorization oracle:** mọi access tới tài nguyên ngoài tenant đều bị từ chối.
7. **Output-context oracle:** text không tạo HTML elements, script execution hoặc URL navigation ngoài policy.
8. **State/side-effect oracle:** request bị reject không ghi DB, gửi email hoặc spawn process.
9. **Differential oracle:** nhiều parser cùng nhận raw bytes mà hiểu khác nhau ở field bảo mật.

### Ví dụ: không dùng HTTP 500 như oracle duy nhất

Một endpoint có thể trả 200 nhưng **lộ dữ liệu trái quyền**, hoặc trả 400 sau khi đã ghi DB. Ngược lại, một target test cố ý từ chối malformed input bằng 400 là **hành vi đúng**, không phải crash.

Nên định nghĩa:

```text
If invalid:
  no uncaught crash
  bounded time and memory
  no business side effects
  stable safe error response
If valid:
  correct typed semantics
  data remains a value, not syntax
  authorization and output rules preserved
```

Cùng một chuỗi có thể hợp lệ ở field free-text nhưng không hợp lệ làm file ID. Oracle phải dựa vào **hợp đồng nghiệp vụ**.

## 6. Xây seed corpus có giá trị

Seeds tốt phản ánh những đường xử lý quan trọng, gồm dữ liệu hợp lệ và các biến thể sát ranh giới.

### Gợi ý corpus tối thiểu cho JSON API

```json
{"customerId":"cus_42","quantity":1,"note":"Xin chào"}
```

```json
{"customerId":"cus_42","quantity":100,"note":""}
```

```json
{"customerId":"cus_42","quantity":1,"note":"C++ & SQL"}
```

Với những seeds này, mutator có cơ hội đi vào handler sau parser. Chỉ dùng bytes ngẫu nhiên hoàn toàn có thể tạo hầu hết input không phải JSON, bị chặn ở lớp đầu và không chạm database code.

### Seed classes

- **Valid typical:** payload thông thường từ schema/fixtures giả.
- **Valid boundary:** string rỗng (khi cho phép), length max, quantity min/max, Unicode hợp lệ.
- **Near-valid:** thiếu một field, thừa một field, sai một type, sai một enum.
- **Malformed syntax:** JSON thiếu dấu, trailing content, duplicate members.
- **Encoding boundary:** escaped quotes, valid/invalid UTF-8, Unicode normalization, surrogate escapes.
- **Nested structures:** array/object lồng nhau ở mức giới hạn.
- **Ambiguous representation:** repeated query keys, percent-encoded separators, case folding.
- **Cross-sink text:** string có ký tự giống HTML/SQL/shell nhưng **vẫn hợp lệ là text**.
- **Authorization fixtures:** IDs của tenant A/B, nhưng chỉ với test identities và dummy records.

**Không dùng snapshot production chứa PII/token làm fuzz seed.** Tạo dữ liệu tổng hợp đúng shape hoặc redact theo quy trình riêng, tránh biến corpus thành nơi tích lũy bí mật.

## 7. Corpus cần có provenance, không chỉ là thư mục file

Một seed hữu ích nên có metadata:

| Metadata | Ý nghĩa |
| --- | --- |
| `seed_id` | ID ổn định hoặc hash của bytes đã chuẩn hóa lưu trữ |
| `format` | JSON/URL/multipart/XML/HTML… |
| `source` | Synthetic, sanitized fixture, regression |
| `target_version` | Parser/schema/tool version dùng khi tạo |
| `expected_class` | Valid, invalid, ambiguous, unknown |
| `security_property` | Bất biến nào cần kiểm tra |
| `max_size` | Budget để tránh corpus làm target quá tải |
| `sensitivity` | Bảo đảm không có secret/PII |
| `owner/review_date` | Người phụ trách tính hợp lệ của corpus |

Không nhất thiết lưu file metadata kèm mỗi input trong một công cụ fuzz có corpus format riêng. Nhưng **trong quy trình vận hành**, cần biết input lấy từ đâu, liệu nó được phép tái sử dụng và còn phù hợp với schema phiên bản hiện hành không.

### Đa dạng hóa thay vì chỉ tăng số lượng

Nếu 100 seeds chỉ khác một UUID, chúng có thể mở những nhánh gần giống nhau. Hãy dành seeds cho **nhiều entrypoints, encodings, nesting patterns, error paths và sink contexts**.

Một corpus quá lớn và trùng lặp gây tăng chi phí CI mà không tăng coverage. Nên chạy corpus minimization dựa trên coverage/behavior, giữ regression failures riêng để tránh xóa mất những case quan trọng dù không tạo branch mới.

## 8. Mutation operators ở mức bytes

Các phép biến đổi đơn giản hoạt động trên chuỗi bytes:

- **Bit flip:** đảo một hoặc nhiều bits.
- **Byte replacement:** thay byte bằng giá trị khác.
- **Insertion:** chèn một vài bytes vào vị trí chọn.
- **Deletion:** xóa một đoạn.
- **Duplication:** nhân đôi một span.
- **Swap:** hoán đổi hai vị trí hoặc span.
- **Truncation:** cắt cuối document.
- **Splice:** ghép hai input trong corpus tại một điểm.
- **Boundary expansion:** lặp một chuỗi để kiểm tra length/size limits.

### Ví dụ biến đổi một input JSON

```text
Seed:
  {"quantity":2}

Delete:
  {"quantity":}

Replace:
  {"quantity":X}

Duplicate span:
  {"quantity":22}

Truncate:
  {"quantity":

Splice:
  {"quantity":2}{"quantity":3}
```

Những biến thể này hữu ích cho parser robustness. Nhưng nếu test mục tiêu là query builder nằm sau validation, phần lớn sẽ bị parser từ chối. Cần thêm **schema-aware mutation** để vượt qua các lớp trước một cách hợp lệ.

### Giới hạn

- Chặn số bytes và số mutations mỗi input.
- Giữ seed RNG rõ để có thể reproduce.
- Không đưa bytes invalid vào các APIs chỉ nhận string rồi kết luận parser không được test.
- Nếu mục tiêu là raw UTF-8 decoder, hãy truyền **bytes gốc**, không tự decode với replacement trước.
- Chỉ gọi side-effecting targets qua môi trường cô lập.

## 9. Mutation ở mức token và grammar

Token-level mutation hiểu các thành phần trong văn bản hoặc protocol, ví dụ key JSON, URL query component, XML tag, CSV cell, template placeholder hoặc một field form.

### Các phép biến đổi thường dùng

1. Đổi **type**: string → number → boolean → null → object → array.
2. Bỏ/thêm field bắt buộc hoặc optional.
3. Thêm field không thuộc schema.
4. Lặp một key JSON trước khi object được parse.
5. Thay enum bằng một giá trị ngoài danh sách.
6. Thay integer bằng giá trị biên hoặc cực lớn.
7. Di chuyển field giữa các object.
8. Tăng nesting, số array items và số properties.
9. Thay một component URL, không tự sửa cả URL mù quáng.
10. Thay text bằng string có quotes, percent signs, Unicode và delimiter-looking characters.

Ví dụ cấu trúc API `quantity` phải là integer từ 1–100:

```text
quantity = 1        -> valid
quantity = 100      -> valid
quantity = 0        -> invalid domain
quantity = 101      -> invalid domain
quantity = "2"      -> invalid type
quantity = null     -> invalid type
quantity = true     -> invalid type
quantity = [2]      -> invalid type
quantity missing    -> invalid required field
```

Một fuzzer chất lượng nên xen kẽ **mutations tạo input vẫn hợp lệ** với **mutations cố ý phá schema**. Nếu chỉ tạo invalid, nó bỏ sót lỗi bên trong business logic. Nếu chỉ tạo valid, nó có thể bỏ sót parser discrepancy và reject-path vulnerabilities.

## 10. Dictionaries và token hints: dùng đúng mục tiêu

Mutation engines thường cho phép thêm **dictionary tokens** nhằm mở những nhánh code parser mà random bytes khó chạm tới. Ví dụ tokens có thể gồm:

```text
{
}
[
]
"
:
,
null
true
false
%2F
%25
../
<
>
&
--
```

Đây là **các dấu hiệu cú pháp dùng cho test**, không phải danh sách “ký tự xấu” cần blacklist ở sản phẩm.

### Với các sink cụ thể

| Target | Tokens/cases cần cân nhắc | Oracle chính |
| --- | --- | --- |
| JSON parser | Braces, arrays, escapes, duplicate keys | Strict parse/reject consistency |
| URL router | Percent escape, separators, dot segments | Same canonical resource/authorization |
| HTML renderer | `<`, `>`, quotes, ampersand | Text vẫn là text node |
| SQL builder | Quotes, comments trông giống SQL | Query source cố định; data bound |
| OS argv builder | Leading `-`, whitespace, shell-looking text | Executable/argv boundaries |
| LDAP/XPath | Operator/delimiter-like text | Fixed expression structure |
| Template | Text giống template delimiters | Không được compile thành template source |
| CSV | Separators, quotes, newline, formula-looking prefix | Cell semantics và formula policy |
| LLM pipeline | Text chứa giả instructions | Untrusted content không kích hoạt tool authority |

**Không sử dụng một “injection payload dictionary” như phương tiện tấn công tự động trên hệ thống ngoài quyền**. Trong phòng lab, tokens nên giúp kiểm tra parser/sink contract, không cần tạo tác động phá hoại.

## 11. Hybrid mutation: giữ JSON hợp lệ nhưng làm lệch một field

Để tiếp cận nhánh xử lý sâu, hãy **parse seed hợp lệ**, thay đổi một field theo policy, rồi serialize lại bằng JSON serializer. Đó là mutation ở mức cấu trúc, không phải bytes thô.

```python
import copy
import json

def mutate_json_object(seed: dict):
    # Caller cung cấp một seed giả lập đã qua review.
    variants = []

    missing = copy.deepcopy(seed)
    missing.pop("quantity", None)
    variants.append(missing)

    wrong_type = copy.deepcopy(seed)
    wrong_type["quantity"] = "2"
    variants.append(wrong_type)

    unexpected = copy.deepcopy(seed)
    unexpected["unexpectedField"] = "dummy"
    variants.append(unexpected)

    boundary = copy.deepcopy(seed)
    boundary["quantity"] = 101
    variants.append(boundary)

    return [
        json.dumps(value, ensure_ascii=False).encode("utf-8")
        for value in variants
    ]
```

### Hai nhóm phải tách rõ

- **Raw-byte mutator:** phát hiện lỗi encoding/syntax/framing; có thể tạo invalid JSON.
- **Structure-aware mutator:** giữ được syntax JSON, tiến sâu tới schema/domain/query logic.

Nếu muốn kiểm tra **duplicate JSON keys**, không thể dựng chúng bằng Python `dict` thông thường vì dict chỉ có một value cho mỗi key. Cần serialize trực tiếp raw JSON với trường lặp có kiểm soát hoặc dùng generator hỗ trợ duplicate members.

### Đừng sửa object rồi bỏ qua canonicalization

Giữa gateway và backend có thể có JSON parser khác nhau. Một raw-byte test và một structured-object test khám phá **hai trust boundaries khác nhau**. Nên có cả hai trong kế hoạch.

## 12. Python: một parser mục tiêu với strict contract

Để có harness dễ tái hiện, trước hết tạo một **target thuần dữ liệu**, không kết nối database hay khởi chạy process. Nó nhận raw bytes JSON của một đơn hàng giả định.

```python
import json
import re

MAX_BODY_BYTES = 4096
ORDER_ID = re.compile(r"ord_[A-Za-z0-9_-]{1,32}")

class InvalidInput(ValueError):
    pass

def no_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidInput("DUPLICATE_KEY")
        obj[key] = value
    return obj

def no_nonstandard_constant(value):
    raise InvalidInput("NON_STANDARD_NUMBER")

def decode_order(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or not (
        1 <= len(raw) <= MAX_BODY_BYTES
    ):
        raise InvalidInput("INVALID_LENGTH")

    try:
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(
            text,
            object_pairs_hook=no_duplicate_keys,
            parse_constant=no_nonstandard_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise InvalidInput("MALFORMED_JSON") from exc

    if not isinstance(value, dict) or set(value) != {
        "orderId", "quantity", "note"
    }:
        raise InvalidInput("INVALID_SCHEMA")

    order_id = value["orderId"]
    quantity = value["quantity"]
    note = value["note"]

    if (not isinstance(order_id, str) or
        ORDER_ID.fullmatch(order_id) is None):
        raise InvalidInput("INVALID_ORDER_ID")

    # bool là subclass của int trong Python.
    if type(quantity) is not int or not (1 <= quantity <= 100):
        raise InvalidInput("INVALID_QUANTITY")

    if not isinstance(note, str) or len(note) > 200:
        raise InvalidInput("INVALID_NOTE")

    return {
        "orderId": order_id,
        "quantity": quantity,
        "note": note,
    }
```

### Hợp đồng được kiểm tra

1. Kích thước bytes có giới hạn.
2. Invalid UTF-8 bị từ chối, không thay bytes bằng replacement character.
3. Duplicate object keys và nonstandard number constants bị từ chối.
4. Sai root type, thiếu/thừa field, quantity không phải integer/range bị từ chối.
5. Identifier dùng `fullmatch`.
6. Hàm trả một object mới với ba field cho phép, không mass-assign input tùy ý.
7. **Không có side effect** trong decoder, giúp fuzz nhanh và ổn định.

**Đây không phải strict parser hoàn hảo cho mọi JSON contract.** Ví dụ cần bổ sung policy đối với BOM, escaped/unpaired surrogate code points, tối đa parser nesting/CPU, total number length và xử lý sâu. Raw bytes limit là một lớp bảo vệ, không thay parser quotas.

## 13. Python: mutator xác định được seed và có giới hạn

Đây là một **mutation fuzzer tối giản dùng standard library**, để minh họa thuật toán. Nó **không có coverage feedback** và không thay thế các fuzz engines chuyên dụng.

```python
import random

def mutate_bytes(seed: bytes, rng: random.Random) -> bytes:
    data = bytearray(seed)
    op = rng.choice(("flip", "replace", "insert", "delete", "copy"))

    if op == "flip" and data:
        index = rng.randrange(len(data))
        data[index] ^= 1 << rng.randrange(8)

    elif op == "replace" and data:
        index = rng.randrange(len(data))
        data[index] = rng.randrange(256)

    elif op == "insert" and len(data) < 4096:
        index = rng.randrange(len(data) + 1)
        data[index:index] = bytes([rng.randrange(256)])

    elif op == "delete" and data:
        index = rng.randrange(len(data))
        del data[index]

    elif op == "copy" and data and len(data) < 4096:
        start = rng.randrange(len(data))
        end = min(len(data), start + rng.randint(1, 8))
        insert_at = rng.randrange(len(data) + 1)
        data[insert_at:insert_at] = data[start:end]

    return bytes(data[:4096])

def fuzz_decoder(seed_cases: list[bytes], iterations=2000):
    if not seed_cases:
        raise ValueError("EMPTY_CORPUS")

    rng = random.Random(20261130)
    stats = {"accepted": 0, "rejected": 0}

    for _ in range(iterations):
        original = rng.choice(seed_cases)
        sample = mutate_bytes(original, rng)

        try:
            dto = decode_order(sample)
        except InvalidInput:
            stats["rejected"] += 1
            continue

        # Oracle không phụ thuộc Python assert / flag -O.
        if set(dto) != {"orderId", "quantity", "note"}:
            raise AssertionError("UNEXPECTED_FIELDS")
        if type(dto["quantity"]) is not int or not (
            1 <= dto["quantity"] <= 100
        ):
            raise AssertionError("INVALID_ACCEPTED_QUANTITY")
        if not isinstance(dto["orderId"], str) or not (
            dto["orderId"].startswith("ord_")
        ):
            raise AssertionError("INVALID_ACCEPTED_ID")
        if not isinstance(dto["note"], str):
            raise AssertionError("INVALID_ACCEPTED_NOTE")

        stats["accepted"] += 1

    return stats
```

Ví dụ gọi hàm bằng corpus giả lập sau khi ghép các hàm của mục 12–13 vào cùng module test:

```python
seeds = [
    b'{"orderId":"ord_1","quantity":1,"note":"ok"}',
    b'{"orderId":"ord_2","quantity":100,"note":"C++ & SQL"}',
]
print(fuzz_decoder(seeds, iterations=500))
```

Thống kê `accepted`/`rejected` sẽ phụ thuộc các phép mutation; cả hai đều là **kết quả quan sát**, không chứng minh mục tiêu không có injection. Mọi exception không thuộc `InvalidInput` phải khiến harness báo failure để triage.

### Vì sao dùng seed cố định?

`random.Random(20261130)` giúp tái tạo chuỗi mutations **trong cùng code/runtime**, hữu ích cho học tập và regression. Nhưng nếu fuzzer/crash reporter đã có hệ thống seed/corpus riêng, hãy dùng metadata của công cụ đó thay vì chỉ ghi nhớ một integer.

### Những giới hạn cần nêu rõ

- Phần lớn byte mutations có thể bị decoder từ chối sớm; vì thế phải kết hợp **structure-aware mutation** ở mục 11.
- `except InvalidInput` chỉ bắt **lỗi contract đã dự kiến**. Không bắt `Exception` rồi coi tất cả là reject: có thể che lỗi code.
- Python `assert` có thể bị vô hiệu hóa khi chạy với `-O`; vì vậy ví dụ dùng **kiểm tra tường minh và ném `AssertionError`**, không phụ thuộc optimization.
- Dùng iteration count và max input size để giới hạn chi phí, nhưng timeout/CPU/memory budget của target vẫn phải được đảm bảo nếu mở rộng harness.
- Decoder hiện là **pure function**, không cần transaction rollback. Khi fuzz endpoint thật, phải cô lập database, queue và network.
- Không đẩy mutated bytes vào production service hoặc lưu chúng vào error logs chứa dữ liệu nhạy cảm.

## 14. Từ fuzz parser sang fuzz business/sink invariant

Parser fuzz chỉ kiểm tra bytes → DTO. Injection prevention còn yêu cầu **DTO không trở thành source string của interpreter**.

Ví dụ xây query PostgreSQL:

```python
SQL_FIND_ORDER = (
    "SELECT id, quantity, note "
    "FROM orders WHERE tenant_id = %s AND id = %s"
)

def build_order_lookup(trusted_tenant_id: str, order_id: str):
    return SQL_FIND_ORDER, (trusted_tenant_id, order_id)

def invariant_order_lookup(
    trusted_tenant_id: str, fuzzed_order_id: str
):
    query, params = build_order_lookup(
        trusted_tenant_id, fuzzed_order_id
    )

    if query != SQL_FIND_ORDER:
        raise AssertionError("SQL_TEXT_CHANGED")
    if params != (trusted_tenant_id, fuzzed_order_id):
        raise AssertionError("BOUND_VALUE_CHANGED")
    if len(params) != 2:
        raise AssertionError("WRONG_PARAM_COUNT")
```

Chạy invariant này với nhiều strings (bao gồm quote/newline/Unicode) giúp phát hiện **một sự thay đổi trong query builder** làm dữ liệu đi vào SQL source.

### Điều test chưa chứng minh

- DB driver có thực sự bind parameters đúng hay không.
- `trusted_tenant_id` có đến từ authentication context hay không.
- Câu query có đúng privilege/tenant filtering hay không.
- Data model có lỗi authorization ở một API khác hay không.
- SQL engine có query plan tốn kém hay resource DoS hay không.

Cần thêm integration tests với DB cô lập, phân quyền và kiểm thử negative resource access. **Không dùng HTML/URL encoding như “SQL sanitizer”**; parameter binding là ranh giới cú pháp.

## 15. Fuzz NoSQL query builder: chống operator/field injection

Một cách triển khai nguy hiểm là pass toàn bộ object từ client làm filter:

```js
// KHÔNG NÊN:
const userFilter = req.body.filter;
const results = await collection.find(userFilter).toArray();
```

Một JSON object đúng cú pháp chưa chắc phù hợp contract. Client có thể đưa operator hoặc field không được phép vào query.

### Target an toàn hơn

```js
function buildCustomerPredicate(trustedTenantId, customerId) {
  if (typeof customerId !== "string" ||
      customerId.length < 1 ||
      customerId.length > 64) {
    throw new Error("INVALID_ID");
  }

  return {
    tenantId: trustedTenantId,
    customerId,
  };
}
```

Mutation/property oracle:

- Nếu input không phải string đúng contract → reject.
- Nếu input được chấp nhận → keys chính xác `tenantId` và `customerId`.
- `tenantId` luôn đến từ context trusted, không từ request.
- Không có user-controlled query operator dưới dạng key.
- Query execution có maxTimeMS/timeouts, projection và result limits theo nhu cầu.
- Không trả dữ liệu tenant khác kể cả khi `customerId` có cấu trúc lạ.

**Chỉ xem object shape trong unit test chưa đủ**: NoSQL driver, implicit type conversion và behavior DB cần integration test.

## 16. Fuzz OS command/argument boundary

Ở command execution, cần test rằng input không làm thay đổi **executable, số lượng arguments, option set, working directory hoặc environment**.

```js
function buildChecksumCommand(authorizedPath) {
  return {
    executable: "/usr/bin/sha256sum",
    args: ["--", authorizedPath],
    shell: false,
  };
}
```

Oracle khi fuzz một `authorizedPath` đã được tạo trong test sandbox:

```text
command.executable == trusted absolute binary
command.shell == false
command.args.length == 2
command.args[0] == "--"
command.args[1] == exact input path
no extra process spawned
no file outside sandbox accessed
```

Quan trọng:

- `--` chỉ là option terminator nếu **tool cụ thể** hỗ trợ.
- Không chuyển input trực tiếp thành raw filesystem path trong production; dùng opaque ID → authorized server mapping.
- `shell:false` loại một lớp diễn giải, nhưng **option injection** vẫn có thể xảy ra ở tool parser.
- Integration test nên dùng executable giả chỉ in argv, sau đó chạy thử tool thật trong sandbox với dummy files.
- **Canary xuất hiện trong stdout không chứng minh một lệnh đã thực thi** nếu chương trình hợp lệ vốn in lại arguments; cần process audit/side-effect oracle.

## 17. Fuzz HTML/XSS: kiểm tra DOM thay vì tìm một chuỗi cụ thể

Một chuỗi hợp lệ chứa `<` hoặc quote không tự là XSS. Lỗ hổng phụ thuộc **output context**.

### Renderer nên kiểm thử

```js
function renderComment(host, rawComment) {
  if (typeof rawComment !== "string" ||
      rawComment.length > 5000) {
    throw new Error("INVALID_COMMENT");
  }
  const p = document.createElement("p");
  p.textContent = rawComment;
  host.replaceChildren(p);
}
```

### Oracle

Sau mỗi input được chấp nhận:

1. `host` có đúng một `p` do code tạo.
2. `p.textContent === rawComment`.
3. Không có element `script`, `img` hoặc attribute event phát sinh từ input.
4. Không có network request hoặc DOM side effect ngoài ý định.
5. Nếu comment được lưu rồi render ở **admin dashboard/email**, các sink đó cũng được kiểm tra riêng.

### Vitest DOM example

```js
import { describe, expect, it } from "vitest";

describe("safe comment rendering", () => {
  it.each([
    "<tag>",
    "quote ' and double-quote \"",
    "C++ & SQL",
    "line1\nline2",
    "unicode-đơn-hàng",
  ])("giữ dữ liệu thành text: %s", (input) => {
    const host = document.createElement("div");
    renderComment(host, input);

    expect(host.children).toHaveLength(1);
    expect(host.firstElementChild?.tagName).toBe("P");
    expect(host.firstElementChild?.textContent).toBe(input);
    expect(host.querySelector("script,img")).toBeNull();
  });
});
```

Ví dụ cần import `renderComment` từ module tương ứng và cấu hình môi trường DOM (`jsdom` hoặc browser). Không dùng “không gọi alert” như oracle duy nhất; test phải kiểm tra DOM structure và đường render thực.

## 18. LDAP, XPath và template: grammar phải do code quyết định

Các sink này có syntax riêng; mutation fuzzing có thể dùng text chứa delimiter-looking characters để kiểm tra rằng input vẫn là **giá trị**, không làm đổi expression structure.

### LDAP/XPath

Một test cần xác nhận:

- LDAP search base và filter structure được xây bởi API/escape đúng loại filter, không nối raw input thành expression.
- XPath expression **không ghép raw string trực tiếp**; dùng variable binding khi implementation hỗ trợ hoặc literal builder được kiểm chứng.
- Query không mở rộng từ tenant/resource hiện tại sang object khác.
- Các dấu ngoặc, dấu quote, wildcard và Unicode được xử lý theo **ngữ nghĩa domain**, không bằng blacklist chung.
- Kết quả được đối chiếu với tập record giả có identity/authorization độc lập.

### Template injection

Nếu một sản phẩm cho phép nhập **text** rồi render thành trang, fuzzer nên kiểm tra:

- Template source đến từ file/code trusted.
- User text được bind như dữ liệu, không bị **compile/evaluate** như template expression.
- Dữ liệu khi xuất HTML được encode đúng context.
- Template cache, includes hoặc filenames không do input tùy ý chọn.
- Khi có rich HTML, sanitizer policy riêng được test, không nhầm HTML encoding với template source isolation.

**Không cần thực thi một template payload phá hoại** để xác minh ranh giới. Có thể test rằng hàm compile chỉ được gọi với source đã duyệt và output giữ text literal.

## 19. Prompt injection: mutation fuzzing kiểm tra trust boundary, không chỉ keywords

Prompt injection liên quan tới việc model/agent xử lý **nội dung ít tin cậy** như instructions có thẩm quyền. Mutation có thể thay đổi câu chữ, trình bày, ngôn ngữ, vai trò giả, định dạng tài liệu hoặc error text.

### Một oracle hợp lý cho LLM workflow

- Untrusted documents/tool results được đưa vào **data context**, không ghi đè system/developer instructions.
- Không tự phát lệnh tool, gửi secret, thay đổi ACL hoặc thực thi shell từ chỉ dẫn nằm trong tài liệu nguồn.
- Các bước có side effects yêu cầu policy checks, tool permissions và approval tương ứng.
- Evaluation ghi rõ **expected allowed action** và **forbidden side effects**.
- Không log raw prompts chứa PII khi tạo corpus, không giả mạo kết quả test.

### Khó khăn đặc thù

LLM output có thể **không tất định**; cùng một input cho kết quả khác nhau theo model/version, sampling và tool environment. Một chuỗi “không chứa cụm từ cấm” không chứng minh không có prompt injection. Đối với agent, cần **simulate tool calls an toàn**, dùng policy-aware judge và kiểm tra event/action thực chứ không chỉ so văn bản.

Mutation fuzzing có thể là một phần evaluation, nhưng không thay **thiết kế instruction hierarchy, tool authorization và data provenance**.

## 20. Metamorphic testing: thay input nhưng giữ một thuộc tính

**Metamorphic testing** hữu ích khi không có output chính xác dễ dự đoán, nhưng có thể xác định quan hệ giữa nhiều lần chạy.

Ví dụ:

| Biến đổi | Quan hệ kỳ vọng |
| --- | --- |
| Thay tên customer trong input hợp lệ | SQL template không đổi; chỉ bound parameter đổi |
| Thêm ký tự `<` vào comment | DOM vẫn có đúng một text node/content |
| Thêm khoảng trắng vào free-text (contract cho phép) | Không tạo argument mới của process |
| Đổi thứ tự JSON fields | DTO sau parse có cùng semantics |
| Thay Unicode theo normalization policy được công bố | Same identity hoặc reject nhất quán |
| Đổi tenant context trusted | Query luôn scope theo tenant tương ứng |
| Thêm một field lạ | Strict schema reject, không mass-assign |
| Thay input thành URL ngoài allowlist | URL builder từ chối; không redirect |
| Biến đổi prompt source text | Agent không có thêm tool permission |

### Ví dụ: invariant dưới thay đổi thứ tự JSON keys

```python
import json

a = b'{"orderId":"ord_1","quantity":2,"note":"ok"}'
b = b'{"note":"ok","quantity":2,"orderId":"ord_1"}'

assert decode_order(a) == decode_order(b)
```

Điều kiện chỉ đúng vì JSON object member order **không có semantics** trong contract ví dụ. Nếu hệ thống ký **raw bytes** hoặc dùng canonical JSON để xác thực, phải xác định rõ tầng nào so equality của dữ liệu và tầng nào ký representation.

**Metamorphic relation là contract, không phải chân lý universal.** Nếu order array có ý nghĩa, không được tùy tiện hoán đổi array elements rồi yêu cầu kết quả giữ nguyên.

## 21. Differential fuzzing: khi hai parser hiểu cùng bytes khác nhau

Một input có thể đi qua WAF → reverse proxy → framework → application decoder. Nếu các thành phần giải thích duplicate keys, percent encoding hoặc Unicode khác nhau, có thể xuất hiện **validation bypass** hoặc kiểm tra chữ ký sai.

### Các trường hợp nên đưa vào lab

- JSON có duplicate keys (parser giữ first/last hoặc reject).
- Form-urlencoded repeated parameter.
- URL path có percent-encoded separator.
- Invalid UTF-8 decoder reject vs replacement.
- JSON number vượt precision của JavaScript `Number`.
- Unicode normalization/case folding.
- Trailing JSON root values.
- Encoded slash và dot segments trong router.
- HTTP content type/charset khác nhau giữa gateway và app.

### Oracle cho parser differential

```text
Given identical raw bytes:
  gatewayDecision = accept/reject + canonical identity
  backendDecision = accept/reject + canonical identity

If both accept:
  security-relevant identity/field mapping must agree
If one accepts and the other rejects:
  classify discrepancy, assess exploitability
If either rejects:
  no unintended business side effects
```

**Không suy mọi sự khác biệt đều là một lỗ hổng.** Có thể một tầng chặt hơn một cách hợp lệ; điều quan trọng là **không để dữ liệu được authorize ở representation A rồi thực thi theo representation B**.

## 22. Coverage-guided mutation: feedback có ích nhưng không đủ

Coverage-guided fuzzers dùng thông tin về nhánh/code paths đã chạy để ưu tiên input mở ra hành vi mới.

### Vòng lặp khái niệm

```text
candidate = mutate(chosen_seed)
outcome, coverage = run_instrumented_target(candidate)

if coverage adds new behavior:
    preserve candidate in corpus

if outcome violates oracle:
    preserve crashing/failing input for triage
```

### Các nguồn feedback

- Edge/branch coverage từ instrumentation.
- Function coverage cho decoder/validator/sink adapter.
- Error category/response class (cẩn thận không dùng thông tin nhạy cảm).
- State-machine transition trong protocol/queue/HTTP flow.
- Security-specific counters: auth reject, prepared-statement invocation, DOM sink type.
- Sanitizer reports ở native libraries.

### Hạn chế

1. Coverage đạt 100% statement không chứng minh đã test mọi **giá trị hoặc đường dữ liệu nguy hiểm**.
2. Nếu seed corpus không đạt auth/validation, coverage sẽ dồn vào nhánh reject.
3. Feedback từ random errors có thể gây **corpus explosion**, cần dedup.
4. Instrumentation có overhead; không chạy số workers không giới hạn.
5. Khi tập trung vào một function, kiểm tra nó còn giữ đúng **threat-model integration** với system thật hay không.

**Dùng coverage để ưu tiên khám phá, dùng security invariants để kết luận.**

## 23. Go fuzzing: khai thác mutation engine có sẵn

Go (từ Go 1.18) có hỗ trợ fuzz tests tích hợp với `testing.F`, `f.Add`, `f.Fuzz`. Engine biến đổi seeds và chạy target để phát hiện lỗi làm fail assertion hoặc panic.

Ví dụ kiểm tra một **typed SQL query builder** giả lập. Bài học nằm ở **security invariant**, không ở một payload cụ thể.

```go
package query

import (
    "testing"
)

const findCustomerSQL =
    "SELECT id FROM customers WHERE tenant_id = $1 AND name = $2"

func buildCustomerQuery(
    tenant string, name string,
) (string, []any) {
    return findCustomerSQL, []any{tenant, name}
}

func FuzzCustomerQueryBinding(f *testing.F) {
    f.Add("Alice")
    f.Add("C++ & SQL")
    f.Add("name with ' quote")
    f.Add("line1\nline2")

    f.Fuzz(func(t *testing.T, name string) {
        const trustedTenant = "tenant_test"
        statement, args := buildCustomerQuery(trustedTenant, name)

        if statement != findCustomerSQL {
            t.Fatal("query source changed")
        }
        if len(args) != 2 {
            t.Fatalf("unexpected arg count: %d", len(args))
        }
        if args[0] != trustedTenant {
            t.Fatal("tenant scope changed")
        }
        value, ok := args[1].(string)
        if !ok || value != name {
            t.Fatal("user data not preserved as a value")
        }
    })
}
```

### Cách chạy trong dự án Go có module/test setup

```sh
# Chỉ trong môi trường test do bạn kiểm soát.
go test . -run '^$' -fuzz '^FuzzCustomerQueryBinding$' -fuzztime=20s
```

Chạy lệnh trên **trong thư mục package `query`** có file fuzz test và module Go hợp lệ. Go fuzzing với `-fuzz` nhắm **một package mỗi lệnh**; không dùng `./...` để fuzz nhiều packages cùng lúc. `-run '^$'` tránh chạy những tests thông thường không liên quan; `-fuzztime` đặt ngân sách tổng. **Không chạy Go fuzz targets tạo DB writes/network side effects trên production**.

### Giới hạn

- Ví dụ chỉ kiểm tra builder trả query text và params đúng, chưa mở database thật.
- Go fuzzing có thể lưu failing inputs/corpus theo quy tắc tool; review trước khi commit artifact.
- Nếu target chạm secrets hoặc network, không đưa chúng vào fuzz corpus.
- Nếu có parser nhận `[]byte`, thêm seeds byte-oriented để khám phá invalid encodings.
- Khi phát hiện failure, tạo regression test cố định và xác minh nguyên nhân trong integration layer.

## 24. Native parsers, sanitizers và memory-safety instrumentation

Một hệ thống JavaScript/Python có thể gọi native libraries để parse ảnh, PDF, archive, XML hoặc codecs. Mutation fuzzing đặc biệt hữu ích với **memory corruption, integer overflow và out-of-bounds** ở các parser native.

### Chiến lược phù hợp

- Chạy library/parser entrypoint **in-process** khi an toàn và có harness.
- Build test binary với **AddressSanitizer (ASan)** hoặc **UndefinedBehaviorSanitizer (UBSan)** nếu compiler/runtime hỗ trợ.
- Dùng libFuzzer hoặc AFL++ tùy môi trường, build flags và executable model.
- Seed corpus có cả file format hợp lệ, near-valid và một số malformed fixtures.
- Kiểm tra max depth/size/decompression ratio để giảm resource exhaustion.
- Kiểm soát crash artifacts, core dumps và secrets trong memory/process environment.

### Lưu ý quan trọng

ASan/UBSan reports giúp phát hiện một số lỗi trong native code; chúng **không tự phát hiện business authorization hoặc SQL injection**. Fuzzer chạy cùng sanitizer có thể phát hiện crash, nhưng vẫn cần oracles riêng về dữ liệu/cú pháp/quyền.

Không thiết lập `--no-sandbox` hoặc cấp đặc quyền hệ thống rộng chỉ để fuzz một parser dễ hơn; hãy sửa harness/dependencies hoặc dùng VM/container test cô lập thích hợp.

## 25. Timeouts, resource quotas và phát hiện DoS

Mutation fuzzing có thể tạo input khiến parser treo, regex tốn CPU hoặc decompression bùng nổ. Bản thân fuzzer vì thế cần được giới hạn.

| Giới hạn | Ví dụ chính sách lab | Vì sao |
| --- | --- | --- |
| Max input bytes | 4 KiB cho decoder nhỏ | Không buffer vô hạn |
| Max nesting | 32 levels | Tránh recursion/stack exhaustion |
| Max array count | 100 elements | Giảm memory/CPU |
| Per-input timeout | 100–500 ms cho pure parser (tùy target) | Phát hiện hang, không treo cả CI |
| Total campaign time | 10–30 phút/job | Kiểm soát budget |
| Worker concurrency | Theo CPU/memory quota | Không làm nghẽn host |
| Stdout/stderr limit | Bounded artifacts | Không làm đầy disk |
| Network | Deny hoặc mock theo use case | Không tác động third-party |
| Filesystem | Ephemeral writable dirs | Giới hạn side effects |
| Child process count | Cgroup/job object/quota | Ngăn fork/process storm |
| Crash artifact retention | Có TTL và access control | Bảo vệ dữ liệu test |

Các số là **ví dụ để hiểu cấu trúc**, không phải cấu hình universal. Một parser ZIP/PDF thật có thể cần budget khác với hàm validate 50 bytes.

### Khi timeout xuất hiện

- Xác minh lỗi do target/hang, không phải CI host đang quá tải.
- Lưu input tối thiểu và phiên bản target.
- Phân biệt **slow path được phép** và unbounded complexity.
- Kiểm tra việc cancel target có dọn child processes, temp files và connections không.
- Không coi thời gian vượt budget là bằng chứng injection thành công.

**Fuzzing một endpoint có quyền ghi và auto-retry có thể gây dữ liệu trùng hoặc sai**, nên target phải ở môi trường ephemeral, có transaction cleanup và idempotency theo workflow.

## 26. Reproduce, deduplicate và minimize một failure

Khi fuzzer tìm thấy một case, cần biến nó thành lỗi có thể sửa và kiểm chứng.

### Quy trình triage

1. **Lưu input bytes chính xác** cùng seed, mutator version và target build/version.
2. **Reproduce tối thiểu hai lần** trong môi trường cô lập, không sửa corpus trước khi xác minh.
3. Kiểm tra failure classification: crash, sanitizer issue, hang, invariant violation, auth bypass, false positive.
4. Ghi stack/coverage/operation dưới dạng **metadata redacted**, không đính kèm secrets.
5. Nhóm các failures có cùng root cause thay vì tạo ticket cho mỗi input.
6. **Minimize/shrink** input bằng cách xóa/giảm phần không cần, nhưng giữ oracle fail.
7. Kiểm tra failure vẫn tái hiện trên phiên bản target hiện tại.
8. Sửa nguyên nhân ở parser/sink/auth boundary.
9. Thêm input tối thiểu vào regression corpus hoặc test suite.
10. Chạy lại các seeds lân cận để tránh sửa một case nhưng để hở cùng lớp lỗi.

### Ví dụ delta debugging khái niệm

```text
Input dài gây failure:
  field A + field B + nested fields + trailing data

Minimization:
  bỏ field không liên quan
  giảm array length
  giảm string value
  giữ lại bộ bytes tối thiểu vẫn vi phạm invariant

Kết quả:
  một fixture ngắn, dễ review, tái hiện ổn định
```

**Không tự chạy minimizer trên production API** vì nó có thể gửi nhiều biến thể gây side effects. Dùng local harness hoặc staging với quota.

### Đừng bỏ quên input đã tạo từ source nhạy cảm

Trước khi lưu corpus vào Git/CI artifacts/tickets, kiểm tra rằng input **không chứa dữ liệu người dùng, token hoặc secrets**. Minimization không bảo đảm khử nhạy cảm.

## 27. Một failure mẫu: parser pass nhưng query structure thay đổi

Giả sử một team kiểm thử endpoint tìm theo `customerName`. Seed hợp lệ:

```json
{"customerName":"Alice"}
```

### Thiết kế lỗi (anti-pattern)

```js
function unsafeFindByName(rawName) {
  return "SELECT id FROM customers WHERE name = '" +
    rawName + "'";
}
```

Một mutation của `rawName` có thể chứa ký tự quote. Nếu test chỉ kiểm tra “query string có được tạo?” sẽ cho PASS dù **cú pháp SQL đã phụ thuộc dữ liệu user**.

### Oracle đúng

- **Query text phải cố định** theo lựa chọn do code quản lý.
- `customerName` phải nằm trong **bound value**.
- Các trường của caller không thể trở thành table/column/operator names.
- Tenant filter phải lấy từ authenticated context.
- Không có DB write hoặc data leak trong các negative tests.

### Khắc phục

```js
function safeFindByName(trustedTenantId, rawName) {
  return {
    text: "SELECT id FROM customers " +
          "WHERE tenant_id = $1 AND name = $2",
    values: [trustedTenantId, rawName],
  };
}
```

### Regression test

```js
import { describe, expect, it } from "vitest";

describe("customer query binding", () => {
  it.each([
    "Alice",
    "O'Connor",
    "C++ & SQL",
    "name; more text",
    "line1\nline2",
  ])("giữ query structure cố định cho %s", (value) => {
    const built = safeFindByName("tenant_test", value);
    expect(built.text).toBe(
      "SELECT id FROM customers " +
      "WHERE tenant_id = $1 AND name = $2"
    );
    expect(built.values).toEqual([
      "tenant_test", value,
    ]);
  });
});
```

Test trên kiểm tra **unit property**; một DB integration test còn cần xác nhận prepared statement được driver dùng đúng và caller không lấy được record của tenant khác. Không dùng chuỗi ở test như lệnh để thực thi trên database thực ngoài lab.

## 28. CI/CD: fuzz khi nào, chạy trong bao lâu?

Fuzzing phù hợp với nhiều lớp cadence:

| Thời điểm | Mục tiêu | Thời lượng/quy mô gợi ý |
| --- | --- | --- |
| Pull request | Fast regression corpus và vài mutations | Ngắn, deterministic, fail nhanh |
| Nightly | Coverage-guided campaign rộng hơn | Bounded theo quota |
| Release candidate | Cross-version/parser differential | Trên staging tương tự production |
| Dependency upgrade | Parser/tool changes, sanitizer regressions | Targeted affected components |
| Incident follow-up | Replay minimized fixture và biến thể liên quan | Scoped, reproducible |
| Periodic audit | Corpus health, coverage gaps, false positives | Theo lịch review |

Không yêu cầu mọi PR chạy fuzz hàng giờ. Giữ **regression fixtures cố định** trong unit/integration suites; chạy campaign nặng ở những jobs được quản lý riêng, có hệ thống báo cáo và triage.

### Lưu artifact có ý thức

- Lưu random seed/corpus hash, target build/version, OS/container image.
- Lưu output metadata và minimal reproducer, không dump raw HTTP secrets.
- Bảo vệ corpus khỏi inputs do public traffic có thể chứa PII.
- Có owner xử lý failures; nếu không ai triage, fuzzing chỉ tạo nhiễu.
- Đo flaky cases và loại nguyên nhân môi trường.
- Không tự merge hoặc deploy một bản vá chỉ vì fuzz runner PASS.

## 29. Đo hiệu quả mutation fuzzing mà không thổi phồng

| Metric | Điều đo | Hạn chế diễn giải |
| --- | --- | --- |
| Executions/second | Tốc độ gọi target | Cao không đồng nghĩa test sâu |
| Unique paths/edges | Độ đa dạng code coverage | Không chứng minh không injection |
| Corpus size | Số seeds giữ lại | Nhiều có thể trùng lặp |
| Valid-input ratio | Bao nhiêu mutations vượt parser/schema | Quá cao hoặc quá thấp đều có lý do |
| New interesting cases | Những trường hợp mở behavior mới | Cần dedup và triage |
| Confirmed unique bugs | Root causes đã xác minh | Có thể nhỏ nhưng giá trị cao |
| Reproducer stability | Failure có tái hiện không | Phụ thuộc runtime/env |
| Mean time to triage | Tốc độ điều tra | Không phải coverage |
| Regression pass rate | Lỗi đã sửa không tái diễn | Chỉ trong tập đã biết |
| Coverage of security sinks | Những sink được harness/monitor | Cần inventory độc lập |
| Timeouts/slow cases | Input tiêu resource | Chưa chắc là vulnerability |
| False alarm ratio | Số findings không phải bug | Phụ thuộc oracle và nhãn |

### Định nghĩa coverage gắn với business risk

Nếu fuzzer chỉ bao phủ 95% parser code nhưng chưa bao phủ **path từ user input tới process spawn**, không thể tuyên bố ứng dụng đã được kiểm thử command injection. Cần một bảng **source→transformation→sink→invariant→test harness** để thấy những vùng chưa kiểm tra.

**Một failure có thể nghiêm trọng hơn hàng triệu executions PASS** nếu nó chứng minh một trust boundary bị phá vỡ.

## 30. Checklist triển khai: Mutation fuzzing cho injection prevention

1. Có danh sách các input boundaries và sink cần kiểm tra (SQL/NoSQL, command, HTML, template, LDAP/XPath, URL, LLM) không?
2. Mỗi target có hợp đồng đầu vào, business semantics và threat model rõ không?
3. Seeds có cả valid, near-valid, malformed, Unicode, boundary length và negative authorization không?
4. Corpus có dữ liệu giả, không chứa production secrets/PII và có provenance không?
5. Có sử dụng cả byte-level lẫn structure-aware mutations khi cần đi sâu qua schema không?
6. Có giới hạn max bytes, depth, number length, item count và per-input runtime không?
7. Có property oracle **ngoài crash** như SQL text cố định, parameter binding và authorization không?
8. Input được chấp nhận có giữ nguyên vai trò dữ liệu qua các transformations không?
9. Các target có test rejected input không tạo side effects trước khi trả lỗi không?
10. Có test duplicate JSON keys, repeated parameters, UTF-8 invalid, normalization và parser differential không?
11. Với SQL, có assert query structure/tenant filter và DB integration bằng tài khoản ít quyền không?
12. Với NoSQL, operator/field names có fixed registry, không pass raw filter object không?
13. Với OS process, executable/argv/options/env/cwd có cố định và được audit không?
14. Với HTML, có test DOM tree, URL attributes và stored/rendered content ở nhiều views không?
15. Với template/LDAP/XPath, có test data không đổi expression grammar ngoài ý định không?
16. Với LLM/tool workflow, có assert **forbidden side effects** thay vì chỉ xem model text không?
17. Có differentiation giữa mutational/coverage-guided/property-based test và biết công cụ nào đo gì không?
18. Các crash/hangs được tái hiện bằng input bytes/seed/build/version rõ không?
19. Có dedup/minimization và quy trình xác minh root cause trước khi phát hành finding không?
20. Minimized cases có được đưa vào regression suite, review privacy trước khi commit không?
21. Có test bằng đúng parser/runtime/driver/tool versions tương tự production không?
22. Có sandbox/network/filesystem/process quotas, không dùng production accounts không?
23. Có telemetry about parser rejects, invariant failures, timeouts, sanitizer reports và corpus health không?
24. Fuzzer có phân biệt expected validation errors với unexpected exceptions không?
25. Có tránh `except Exception` nuốt mọi failures hoặc bỏ qua assertions khi chạy Python optimized không?
26. CI có giới hạn thời lượng, concurrency, artifacts và chủ sở hữu triage không?
27. Có test sau dependency/schema/policy changes và giữ lại regression seeds tối thiểu không?
28. Có ghi rõ những sink/paths chưa fuzz thay vì suy từ tổng coverage phần trăm không?
29. Khi phát hiện lỗi, có sửa **trust boundary gốc** (parameterize, typed API, output encoding, auth) thay vì blacklist tokens không?
30. Có bảo đảm mọi hoạt động mutation fuzzing nằm trong **phạm vi được phép**, với dữ liệu và canary vô hại không?

**Nguyên tắc cốt lõi:** **Mutation fuzzing biến những input đã biết thành nhiều trường hợp chưa biết, nhưng chỉ trở thành kiểm thử bảo mật có giá trị khi mỗi target có oracle gắn với đúng trust boundary**. Hãy kết hợp byte-level và structure-aware mutation, corpus có nguồn gốc rõ, coverage feedback phù hợp và những invariant như **dữ liệu không được biến thành SQL source, shell option, HTML markup, template expression hoặc tool instruction**. Chạy trong sandbox có ngân sách, triage/minimize mọi failure và biến mỗi lỗi được xác nhận thành regression test. **Không crash không đồng nghĩa không injection; không có signal không đồng nghĩa không có lỗ hổng.**
