# Nested JSON fuzzing: Kiểm thử JSON lồng nhau để phòng chống injection

## 1. Nested JSON fuzzing là gì?

**Nested JSON fuzzing** là kỹ thuật sinh, biến đổi và kiểm thử có hệ thống những JSON documents chứa **object, array, scalar và nhiều tầng lồng nhau** để tìm sự sai khác giữa kỳ vọng của hợp đồng API với hành vi thực tế của parser, validator, mapper, query builder và những interpreter phía sau.

Một request JSON có thể hoàn toàn hợp lệ theo cú pháp nhưng vẫn nguy hiểm khi ứng dụng **diễn giải dữ liệu như cấu trúc điều khiển**: một object được chuyển nguyên vào NoSQL query, một field động trở thành tên thuộc tính/column, một đường dẫn sâu kích hoạt vòng lặp hoặc recursion quá mức, hoặc hai tầng gateway và backend hiểu một tài liệu khác nhau.

Bài thuộc chương **Fuzzing** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Trong phạm vi này, fuzzing giúp **tìm chỗ dữ liệu vượt trust boundary**, đồng thời kiểm các kỹ thuật **typed schema, parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh**.

> **Mục tiêu chính:** Với mọi JSON document nằm ngoài hợp đồng nhưng trong giới hạn test, hệ thống phải **từ chối an toàn hoặc chuẩn hóa đúng quy định**, không tự mở rộng quyền, không tạo query/code/template ngoài ý định, không rò secret và không cạn tài nguyên.

### 1.1. Sau bài học, bạn có thể

1. Phân biệt **syntax fuzzing**, **structure-aware fuzzing**, **schema-aware fuzzing** và **semantic/property-based testing**.
2. Thiết kế các biến thể JSON ở object/array/nesting, kiểu scalar, keys, duplicate keys và Unicode mà vẫn quản lý được ngân sách.
3. Xác định trust boundary tại **HTTP, JSON parser, schema, mapping, persistence, query builder và output sink**.
4. Tạo **test oracle** quan sát các bất biến thay vì chỉ kiểm HTTP 500.
5. Kiểm tra **NoSQL operator injection, prototype pollution, mass assignment, authorization bypass, JSONPath/SQL/template contexts**.
6. Viết harness Python tạo corpus và chạy trong test environment có hard limits.
7. Phân biệt lỗi parser, lỗi validation, lỗi logic nghiệp vụ và dấu hiệu DoS.
8. Thu nhỏ (*minimize/shrink*) input gây lỗi và lưu regression corpus có thể tái hiện.
9. Triển khai kiểm thử theo CI, theo dõi coverage và bảo vệ dữ liệu nhạy cảm trong logs.
10. Hiểu giới hạn của fuzzing và bổ sung bằng code review, typed APIs và security invariants.

## 2. Vì sao JSON lồng nhau dễ làm lộ lỗi trust boundary?

JSON có grammar đơn giản nhưng **cấu trúc tổ hợp** rất phong phú:

~~~json
{
  "filters": {
    "status": ["open", "pending"],
    "created": {
      "after": "2026-01-01",
      "before": "2026-11-30"
    }
  },
  "sort": [
    { "field": "createdAt", "direction": "desc" }
  ],
  "options": {
    "include": {
      "comments": false,
      "payments": false
    }
  }
}
~~~

Mỗi node có thể được thay bằng `null`, boolean, number, string, array hoặc object; array có thể chứa object với schema khác; object có thể chứa keys trùng, lạ hoặc mang ý nghĩa đặc biệt đối với runtime.

**Rủi ro nằm ở việc dữ liệu được diễn giải lại:** JSON object trở thành **MongoDB filter**, dictionary update trở thành **JavaScript object merge**, field name trở thành **SQL identifier**, string lồng nhau được đưa vào **HTML/template**, hoặc nested tree được traversal theo kiểu đệ quy không có depth limit.

### 2.1. Một câu lệnh “parse JSON thành công” là chưa đủ

`JSON.parse` hoặc `json.loads` chỉ xác nhận/diễn giải **JSON grammar theo parser đó**. Nó không chứng minh:

- Các keys/values thỏa data contract.
- Object chỉ chứa fields được phép.
- JSON không mang nested query operators.
- Một user có quyền yêu cầu những trường dữ liệu được chọn.
- Độ sâu, kích thước hay số nodes nằm trong ngân sách.
- Hệ thống phía sau không hiểu JSON khác parser trước đó.

### 2.2. Fuzzing phải đi xa hơn tìm crash

Một test thấy status `500` có thể phát hiện lỗi, nhưng còn nhiều kết quả sai trả `200`: role bị nâng quyền, tenant predicate bị bỏ qua, query được thực thi với operator bất ngờ, records bị sửa quá phạm vi hoặc HTML output được render không đúng encoding.

**Bất biến nghiệp vụ/an ninh** thường hữu ích hơn “không crash”.

## 3. Data flow: JSON đi qua những lớp nào?

~~~mermaid
flowchart TD
    A["Request JSON bytes"] --> B["Gateway / transport limits"]
    B --> C["JSON parser + encoding policy"]
    C --> D["Schema/type/depth validation"]
    D --> E["Authorization + DTO mapping"]
    E --> F{"Operation"}
    F --> G["Parameterized SQL / typed ORM"]
    F --> H["Typed NoSQL query builder"]
    F --> I["Business object mutation"]
    F --> J["Template/HTML/JSON output"]
    G --> K["Database + side effects"]
    H --> K
    I --> K
    J --> L["Output sink"]
    C -. "Parser mismatch" .-> X["Differential behavior"]
    D -. "Unknown field allowed" .-> Y["Operator/role confusion"]
    E -. "Untrusted structure" .-> Z["Injection / authz bypass"]
~~~

### 3.1. Cần đánh dấu điểm diễn giải lại

| Điểm | Input có thể biến thành | Bất biến cần kiểm |
| --- | --- | --- |
| HTTP content type | JSON document hoặc format khác | Không tự đoán/parsing khác hợp đồng. |
| JSON parser | Map/list/scalar của runtime | Syntax, duplicates, numbers, depth, bytes đúng policy. |
| Schema/DTO | Entity hoặc command | Chỉ keys/types/ranges được phép. |
| DB adapter | SQL/NoSQL AST | Values bind; identifiers/operators do server chọn. |
| Object merger | Cấu trúc object nội bộ | Không sửa prototype hoặc privileged fields. |
| Patch engine | JSON Pointer/Patch operations | Path/op/target có allowlist và authorization. |
| Template engine | HTML/JS/CSS/URL context | Data không thành template source; output encoding đúng sink. |
| Logger | Event hoặc message | Không raw payload/secrets; bounded size. |

### 3.2. Bài kiểm thử phải xác định lớp nào fail

Nếu parser trả 400, đó là **syntax/encoding failure**. Nếu parser thành công nhưng schema reject 422, đó là **contract enforcement**. Nếu payload qua cả hai và làm đổi SQL structure, đó là **trust-boundary defect**. Không gom tất cả thành nhãn “invalid JSON” hoặc “XSS attempt”.

## 4. Bốn dạng fuzzing hữu ích với nested JSON

### 4.1. Syntax fuzzing

Thay dấu ngoặc, dấu phẩy, quotes, escapes, encoding và literal syntax nhằm kiểm parser từ chối an toàn. Ví dụ:

~~~text
{"field": [1, 2}
{"field": 01}
{"field": NaN}
~~~

Những ví dụ trên là **JSON không hợp lệ theo chuẩn**, dùng để kiểm fail-closed, status/error mapping và không có side effects. Không nên sửa parser cho “chấp nhận mọi thứ” để làm tests xanh.

### 4.2. Structure-aware fuzzing

Sinh **JSON hợp lệ** nhưng với shapes khác nhau: object chứa array, array chứa object, nested null, array rỗng, nhiều sibling keys, tree rất sâu trong hard cap. Mục tiêu là tìm sai giả định trong traversal/mapper/validator.

### 4.3. Schema-aware fuzzing

Xuất phát từ schema endpoint thật rồi thay đổi **một rule hoặc một boundary**: thêm key lạ ở cấp sâu, đổi string thành object, thay length, số phần tử, enum và range. Các test cases gần hợp lệ đặc biệt hữu ích cho lỗi authorization/mass assignment.

### 4.4. Semantic/property-based fuzzing

Sinh nhiều JSON đúng grammar và kiểm các properties như **tenant isolation, server-only fields bất biến, không phát sinh dynamic operators, output không parse HTML**. Property-based tests không cần biết response cụ thể của mỗi input, miễn biết một bất biến phải luôn đúng.

### 4.5. Differential fuzzing

Cho cùng tài liệu đi qua **hai parser/hai pipeline được phép** và kiểm sự khác biệt: duplicates, numbers, Unicode, unknown keys hoặc coercion. Không mặc định mọi khác biệt là vulnerability: phải xác minh liệu **một tầng chấp nhận trên nghĩa A nhưng tầng sau thực thi theo nghĩa B** hay không.

## 5. Xác định JSON contract trước khi fuzz

Giả sử API:

~~~http
POST /api/orders/search
Content-Type: application/json
~~~

Chấp nhận tài liệu như:

~~~json
{
  "filter": {
    "status": "open",
    "createdAfter": "2026-01-01"
  },
  "sort": {
    "field": "createdAt",
    "direction": "desc"
  },
  "page": {
    "size": 20
  }
}
~~~

### 5.1. Định nghĩa contract có thể kiểm

| Field | Kiểu và giới hạn | Nguồn quyền |
| --- | --- | --- |
| `filter` | Object đã biết fields; không nhận arbitrary operators. | Data-only từ user. |
| `filter.status` | Enum như `open`/`closed`/`pending`. | Server ánh xạ sang query predicate cố định. |
| `filter.createdAfter` | Date string đúng format/range. | Server parse date; không ghép SQL source. |
| `sort.field` | Enum `createdAt`/`total`. | Map sang columns do server định nghĩa. |
| `sort.direction` | `asc` hoặc `desc`. | Map fixed keyword, không nối raw string. |
| `page.size` | Integer từ 1 đến 50. | Server giới hạn, không `unlimited`. |
| `tenantId` | **Không nhận từ body** ở API này. | Authenticated actor context. |
| `role`, `isAdmin` | **Không nhận**. | Server-owned/authorization. |

### 5.2. Những thuộc tính có thể fuzz

- Có thiếu `filter` không? `null` thì sao?
- `filter.status` bị thay bằng array/object/number?
- `sort.field` là một string không thuộc allowlist?
- `page.size` là decimal, very large number, boolean, string hoặc 0?
- Có key lạ ở `filter` lẫn root?
- Có `tenantId` sâu trong `filter` hoặc `options`?
- Có duplicate member names trong raw JSON?
- Array chứa mixed object shapes có đi qua validator?
- `filter` có bị chuyển nguyên sang NoSQL `find()` không?

### 5.3. Định nghĩa expected failure behavior

Input ngoài schema nên **bị từ chối trước khi gọi DB/service đặc quyền**, trả error code ổn định và không tự bật fallback sang query không filter. Nếu API công khai contract “bỏ qua unknown keys”, phải chứng minh **không có privileged fields nào bị copy về sau**; với security-sensitive commands, **reject unknown keys** thường dễ review hơn.

## 6. Một taxonomy mutation cho JSON lồng nhau

| Nhóm | Mutation | Mục đích |
| --- | --- | --- |
| Type | String → object/array/null | Tìm coercion và type assumptions. |
| Object | Thêm key lạ ở cấp sâu | Tìm missing `additionalProperties` guard. |
| Object | Duplicate member name | Tìm parser differential và last/first-wins behavior. |
| Object | Key chứa punctuation/Unicode | Tìm mapping, path handling và normalization issues. |
| Array | Rỗng, một phần tử, nhiều phần tử | Tìm loops và assumption về item count. |
| Array | Mixed types, nested arrays | Tìm array-to-query fan-out và recursion. |
| Number | Fractional, exponent, negative zero | Tìm integer coercion, precision và range. |
| String | Rỗng, dài, Unicode escape, escaped slash | Tìm normalization, encoding và nested parser. |
| Nesting | Tăng depth/chuyển shape | Tìm stack overflow, unbounded traversal. |
| Operator-like | Object chứa key bắt đầu bằng `$` ở field data-only | Tìm NoSQL query operator injection nếu raw filter được truyền tiếp. |
| Object merge | Keys `__proto__`, `constructor`, `prototype` | Tìm prototype pollution trong JavaScript-based mapping. |
| JSON Pointer | Nested path hoặc reserved fields | Tìm JSON Patch authorization bypass. |
| Conditional | Missing vs explicit `null` | Tìm nhánh default/fallback bất thường. |
| Encoding | Different escape representations | Tìm parser normalization mismatches. |
| Resource | Số nodes/width/output size trong cap | Tìm CPU/memory/serialization exhaustion. |

**Không tạo một fuzz strategy ngẫu nhiên không có biên**: độ sâu và số nodes tăng theo cấp số nhân khi breadth lớn. Cần giới hạn budget **trước khi sinh và trước khi gửi**.

## 7. Nested depth và breadth: độ phức tạp không tăng tuyến tính

Một JSON tree có depth `d`, branching factor `b` có thể có số nodes xấp xỉ:

\[
1 + b + b^2 + \cdots + b^d.
\]

Nếu `b=4` và `d=6`, số nodes có thể rất lớn so với số tầng; một parser có depth limit nhưng không có node/byte limit vẫn dễ bị quá tải bởi **wide arrays/objects**.

### 7.1. Các giới hạn cần thiết

- **Raw request bytes** sau khi nhận/decompression, trong phạm vi contract.
- **Maximum nesting depth** của object/array.
- **Total object/array nodes** và **total keys**.
- **Maximum array length** và **maximum key/value length**.
- **Number of fields/operators** được phép cho query builder.
- **CPU/wall time, memory, concurrency** của fuzz harness và target.
- **Response bytes/timeouts** và số DB calls.
- **Number of test cases per run** và storage của failures.

### 7.2. Phân biệt syntactic và semantic depth

Một object có nhiều lớp `{"a":{"a":{"a":...}}}` rất sâu nhưng ít nodes. Một array có hàng chục nghìn items có thể nông nhưng rộng. Một `$or`/`$and` lồng nhau trong NoSQL filter có độ phức tạp semantic khác một nested profile object chỉ chứa dữ liệu.

### 7.3. Fuzzing không được tự thành DoS

Trong phòng lab, đặt **hard caps** cho generator và server test. Không cố tạo depth/width vô hạn lên một DB shared hoặc API public. Nếu cần đánh giá sức chịu tải, đó là một kế hoạch capacity/load test được phê duyệt riêng, không mặc định là mục tiêu của bài fuzzing.

## 8. Parser differential: cùng bytes, khác ý nghĩa

Một gateway, API runtime và database adapter có thể dùng JSON parser khác nhau:

~~~text
Raw HTTP JSON
   -> gateway parser A
   -> schema validator B
   -> service parser C
   -> object mapper D
   -> database/query interpreter E
~~~

### 8.1. Duplicate member names

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

Đây là ví dụ **cú pháp JSON có duplicate member names**, không phải một test request được khuyên gửi production. Các parsers có thể dùng **last-wins, first-wins, error hoặc giữ pairs**. JSON chuẩn cho phép parser behavior khác nhau trong trường hợp trùng tên; để đảm bảo cùng một nghĩa xuyên các tầng, **reject duplicates tại parser ingress** là policy mạnh cho dữ liệu security-sensitive.

### 8.2. Chênh lệch number

Một parser có thể dùng số IEEE-754, parser khác dùng integer 64-bit hoặc arbitrary precision. Các con số lớn, decimals và `-0` có thể được hiểu khác nhau hoặc làm mất chính xác khi serialize lại. Nếu số được dùng làm **ID, amount, permission bitmask hoặc pagination limit**, cần typed schema/range và không dùng implicit coercion.

### 8.3. Unicode và escape handling

`"a"`, `"\u0061"` và những forms Unicode khác có thể đi qua nhiều lớp, nhưng không nên tự lặp decode/normalize cho đến khi hết escape. Chính sách phải xác định **canonicalization stage**, charset, surrogate handling và field grammar; detector/test oracle phải so **giá trị mà application sử dụng**, không chỉ raw text.

### 8.4. Unknown properties và case sensitivity

`"isAdmin"`, `"isadmin"`, `"ISADMIN"` có thể khác nhau tùy mapper/config hoặc object binding. Nếu gateway kiểm một spelling nhưng backend hỗ trợ alias/case-insensitive mapping, input có thể đi qua validation ngoài dự kiến. Fuzz các variants theo **documented naming policy**, không mặc định mọi mapper có behavior giống nhau.

### 8.5. Khi nào trở thành vulnerability?

Một parser difference tự nó chưa chứng minh security bug. Lỗi nghiêm trọng khi **một lớp kiểm quyền/validate trên representation A, rồi lớp sau thực hiện tác vụ dựa vào representation B** với privileges hoặc query shape khác. Test phải kiểm side effects/authorization, không chỉ so parse results.

## 9. Các test oracles quan trọng hơn danh sách payload

**Oracle** là tiêu chuẩn quyết định test pass/fail mà không cần suy đoán từ response string.

### 9.1. Syntax oracle

Malformed JSON bị từ chối có kiểm soát, không vào business handler; không trả 500 với stack, không sửa DB.

### 9.2. Schema oracle

JSON hợp lệ nhưng sai types/unknown fields/bounds bị reject hoặc xử lý đúng contract; không có privileged field tự xuất hiện trong output/record.

### 9.3. Authorization oracle

Input không thể thay `tenantId`, `ownerId`, `role`, `isAdmin` hoặc privileged settings qua các nested structures. Người dùng A không truy cập/sửa resource tenant B **dù truyền ID trong object, array, metadata hay JSON Patch path**.

### 9.4. Query-shape oracle

User values không được diễn giải như SQL syntax hoặc NoSQL operators; SQL sử dụng bind parameters; NoSQL filter được server xây từ typed conditions, không đưa raw nested dict trực tiếp vào query engine.

### 9.5. Resource oracle

Mọi case nằm ngoài budget phải reject/timeout có kiểm soát; không chiếm CPU/RAM/DB connections vô hạn, không retry storm hoặc unbounded logging.

### 9.6. Error/response oracle

Lỗi không lộ SQL/stack/template/internal paths, keys/secrets; không trả thành công giả cho transaction failed, không biến lỗi validation thành fallback query trả tất cả dữ liệu.

### 9.7. Output-context oracle

Nếu JSON chứa data đi tới HTML/URL/CSS/template, dữ liệu vẫn được render đúng ngữ cảnh (text node, sanitizer, URL policy). Một JSON parser thành công không chứng minh safe output sink.

### 9.8. Metamorphic oracle

Thay đổi **thứ tự keys** không được làm thay đổi meaning khi keys unique; thêm field bị schema từ chối không được nâng quyền; encoding tương đương theo policy không được làm thay đổi authorization. Cần xác định invariants thật sự của API: key order có thể không ảnh hưởng object nhưng **array order thường là dữ liệu có ý nghĩa**.

## 10. Mô hình oracle và test outcome

| Outcome | Ví dụ | Hành động |
| --- | --- | --- |
| `ACCEPT_VALID` | Request đúng schema, đúng quyền, trả kết quả dự kiến. | PASS, lưu coverage. |
| `REJECT_INVALID` | Nested field sai type, trả 400/422 ổn định. | PASS nếu reject đúng contract và không side effect. |
| `REJECT_UNAUTHORIZED` | Tenant/role mutation bị chặn. | PASS khi không lộ thông tin ngoài quyền. |
| `FAULT_CRASH` | Parser/mapper chết, service 500 ngoài policy. | FAIL để triage; cần test reproduce. |
| `FAULT_SIDE_EFFECT` | Input ngoài schema làm update privileged field. | HIGH severity defect sau khi xác minh. |
| `FAULT_QUERY_SHAPE` | Raw nested operator điều khiển DB query. | FAIL, kiểm trust-boundary. |
| `FAULT_RESOURCE` | Case trong lab cap làm worker treo/oom. | FAIL, cần bounded reproduction. |
| `INCONCLUSIVE` | Client timeout, target unhealthy, test oracle thiếu thông tin. | Không tuyên bố pass/fail; điều tra hạ tầng. |

**Quan trọng:** Không gộp mọi `4xx` là PASS. Một unauthorized input có thể bị chặn quá muộn **sau khi database hoặc side effect đã xảy ra**. Với test tích hợp, cần kiểm trạng thái dữ liệu/spy DB calls và audit logs.

## 11. Sinh nested JSON có kiểm soát bằng Python

Generator tốt phải tạo đủ **hình dạng khác nhau** nhưng có **hard limits** để chính fuzzer không gây DoS. Ví dụ sau chỉ tạo JSON values trong bộ nhớ cục bộ; không gửi request ra mạng.

### 11.1. Generator bounded depth/nodes/width

~~~python
import json
import random

MAX_DEPTH = 5
MAX_NODES = 100
MAX_ARRAY_WIDTH = 4
MAX_OBJECT_WIDTH = 4

SCALARS = [
    None, True, False, 0, 1, -1, 3.5, "",
    "normal", "<b>text</b>", "việt nam",
]

KEYS = [
    "id", "status", "filter", "sort", "size", "items",
    "role", "tenantId", "__proto__", "$or",
]

class NodeBudget:
    def __init__(self, remaining=MAX_NODES):
        self.remaining = remaining

    def consume(self):
        if self.remaining <= 0:
            return False
        self.remaining -= 1
        return True


def nested_value(rng, budget, depth=0):
    # Nếu hết budget, trả về một scalar nhỏ.
    if not budget.consume():
        return None

    if depth >= MAX_DEPTH:
        return rng.choice(SCALARS)

    kind = rng.choice(("scalar", "array", "object"))

    if kind == "scalar":
        return rng.choice(SCALARS)

    if kind == "array":
        width = min(
            rng.randint(0, MAX_ARRAY_WIDTH),
            budget.remaining
        )
        return [
            nested_value(rng, budget, depth + 1)
            for _ in range(width)
        ]

    width = min(
        rng.randint(0, MAX_OBJECT_WIDTH),
        budget.remaining,
        len(KEYS),
    )
    selected = rng.sample(KEYS, k=width)
    return {
        key: nested_value(rng, budget, depth + 1)
        for key in selected
    }


def generate_nested_json(seed, cases=20):
    rng = random.Random(seed)
    for _ in range(cases):
        value = nested_value(rng, NodeBudget())
        encoded = json.dumps(
            value, ensure_ascii=False, separators=(",", ":")
        )
        # Byte cap cũng cần thiết vì node count không đo string bytes.
        assert len(encoded.encode("utf-8")) <= 4096
        yield encoded


if __name__ == "__main__":
    for case in generate_nested_json(seed=2026, cases=5):
        print(case)
~~~

**Lưu ý kỹ thuật:** `MAX_NODES` là giới hạn số lần generator gọi node builder; khi budget cạn, nó còn có thể trả thêm các `null` placeholder. Vì width bị giới hạn và không tạo thêm recursion ở nhánh budget cạn, số lượng này vẫn bounded nhưng **không phải bằng chứng ≤100 nodes chính xác**. Nếu có yêu cầu hard total-node limit tuyệt đối, dùng generator có hợp đồng đếm node sau serialization và reject cases vượt budget. Ví dụ `assert <=4096` là guard trong lab, không thay timeout/memory limits của quy trình thực.

### 11.2. Tại sao dùng seed?

Seed cố định giúp tái hiện cùng chuỗi generator outputs khi code, Python version và config tương ứng. Một báo cáo lỗi nên lưu **generator version + seed + case index + exact minimized input**, không chỉ seed; thuật toán/strategy có thể thay khi nâng thư viện.

### 11.3. Sinh JSON values khác JSON documents cho endpoint

Top-level JSON có thể là `null`, string hoặc array hợp lệ theo JSON grammar, nhưng **endpoint có thể yêu cầu object**. Parser nên phân biệt “valid JSON but invalid request schema” với “invalid JSON syntax”. Generator cố ý sinh cả trường hợp này.

### 11.4. Vì sao không lấy random bytes thuần làm chiến lược duy nhất?

Random bytes thường fail ở parser ngay, không tới những nhánh authorization/query builder. **Grammar-aware valid documents + one-step semantic mutations** thường đem lại coverage sâu hơn cho injection bugs. Invalid syntax corpus vẫn cần để kiểm error handling/DoS.

## 12. Mutation theo đường dẫn trong nested object

Thay một vị trí nhỏ trong **input gần hợp lệ** giúp xác định nguyên nhân khi test fail.

### 12.1. Corpus seed hợp lệ

~~~python
VALID_SEED = {
    "filter": {
        "status": "open",
        "createdAfter": "2026-01-01"
    },
    "sort": {
        "field": "createdAt",
        "direction": "desc"
    },
    "page": {"size": 20}
}
~~~

### 12.2. Hàm thay field có kiểm soát

~~~python
from copy import deepcopy

def replace_at_path(document, path, replacement):
    # path chỉ là test-harness path do code tạo, không là input API.
    result = deepcopy(document)
    current = result

    for segment in path[:-1]:
        current = current[segment]

    current[path[-1]] = deepcopy(replacement)
    return result


def mutation_cases():
    yield replace_at_path(
        VALID_SEED, ("page", "size"), 0
    )
    yield replace_at_path(
        VALID_SEED, ("page", "size"), {"nested": 20}
    )
    yield replace_at_path(
        VALID_SEED, ("filter", "status"), ["open"]
    )
    yield replace_at_path(
        VALID_SEED, ("filter", "status"), {"$ne": "closed"}
    )
    yield replace_at_path(
        VALID_SEED, ("sort", "field"), "notAllowed"
    )

    other = deepcopy(VALID_SEED)
    other["filter"]["unexpected"] = {"nested": True}
    yield other

    other = deepcopy(VALID_SEED)
    other["isAdmin"] = True
    yield other
~~~

### 12.3. Đây là dữ liệu thử nghiệm, không phải query operators được cho phép

Object `{"$ne":"closed"}` là một **candidate input** dùng để kiểm app không đẩy nested object tới NoSQL interpreter. Nó không phải một bộ lọc hợp lệ trong API đã định nghĩa `status` là string enum. Không được cho user tự đổi `status` từ scalar thành raw query object.

### 12.4. Một mutation tại một thời điểm

Khi chỉ thay `filter.status`, một failure có thể được quy về **type/shape validation** tốt hơn so với một input đồng thời đổi 20 fields. Sau vòng kiểm có chủ đích, có thể kết hợp mutations để tìm tương tác; nhớ lưu **provenance** của từng case.

## 13. Duplicate keys không thể kiểm sau khi parse thành map thông thường

JSON object có thể xuất hiện tên member lặp lại trong raw text. Nếu parser đã **giữ lại một giá trị duy nhất**, nhiều biến thể trước đó đã biến mất.

### 13.1. Hai ví dụ cần phân biệt

~~~json
{
  "filter": {
    "status": "open",
    "status": "closed"
  }
}
~~~

và

~~~json
{
  "filter": {
    "status": "open"
  },
  "filter": {
    "status": "closed"
  }
}
~~~

Cả hai tình huống là **duplicate member names**; một parser giữ last value có thể trả object hoàn toàn hợp lệ nhìn bề ngoài, che mất chênh lệch giữa gateway và backend.

### 13.2. Python parse và reject duplicates

~~~python
import json

class DuplicateMemberError(ValueError):
    pass

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateMemberError(
                "Duplicate JSON member rejected"
            )
        result[key] = value
    return result

def strict_loads(raw: str):
    def reject_nonstandard_number(value):
        # Chặn NaN, Infinity, -Infinity ở Python json parser.
        raise ValueError("Non-standard number")

    return json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonstandard_number
    )
~~~

### 13.3. Tests

~~~python
def test_duplicate_at_nested_level():
    raw = '{"filter":{"status":"open","status":"closed"}}'

    try:
        strict_loads(raw)
    except DuplicateMemberError:
        pass
    else:
        raise AssertionError("Duplicate key not rejected")

def test_nonstandard_number():
    try:
        strict_loads('{"page":{"size":NaN}}')
    except ValueError:
        pass
    else:
        raise AssertionError("Non-standard number accepted")
~~~

**Giới hạn:** Đoạn parser demo chưa enforce raw bytes/depth/array counts hay numeric precision/ranges. `object_pairs_hook` kiểm duplicate names **trong mỗi object được parser dựng**, nhưng không giới hạn lượng object mà parser có thể xử lý trước callback. Production cần ingress byte limits và parser/budget policy ở tầng phù hợp.

### 13.4. Duplicate keys và authorization

Một lớp xử lý `"role":"viewer"` nhưng lớp sau sử dụng `"role":"admin"` là kiểu **parser differential** có thể nguy hiểm; test phải chứng minh thực tế các tầng dùng parser khác nhau, không tự khẳng định rằng mọi JavaScript/Python gateway đều có behavior này.

## 14. Number và scalar fuzzing: đừng để ép kiểu quyết định quyền

Các cases cần kiểm gồm:

~~~json
{
  "page": {
    "size": 20.0
  }
}
~~~

~~~json
{
  "page": {
    "size": "20"
  }
}
~~~

~~~json
{
  "page": {
    "size": true
  }
}
~~~

~~~json
{
  "page": {
    "size": 1e100
  }
}
~~~

### 14.1. Kiểu JSON khác kiểu runtime

Python phân biệt `int` và `float` nhưng `bool` là subclass của `int`; JavaScript `Number` dùng floating point cho nhiều quantities; Java `BigDecimal`/`Long` có semantics khác. Vì vậy, một validator kiểu integer cần kiểm **kiểu đúng thật sự** và range, không dựa hoàn toàn vào runtime coercion.

~~~python
def require_page_size(value):
    if type(value) is not int:
        raise ValueError("page.size must be integer")
    if not 1 <= value <= 50:
        raise ValueError("page.size out of range")
    return value
~~~

`type(value) is int` là lựa chọn chặt chẽ trong ví dụ Python nhằm từ chối `True`/`False`. Một framework schema library có thể có chế độ coercion mặc định; cần kiểm cấu hình “strict” theo use case.

### 14.2. Number precision là một security boundary

Nếu một ID được nhận dưới JSON number rồi mất precision trong JavaScript, nó có thể tham chiếu nhầm record. Với identifiers quá lớn cho number representation, cân nhắc **canonical string IDs** và validate format; đừng làm authorization trên number đã bị làm tròn.

### 14.3. Negative zero và NaN

`-0` là numeric representation hợp lệ trong JSON, nhưng JS/DB/storage có thể normalize khác nhau. `NaN`/`Infinity` không thuộc JSON number grammar chuẩn; một số parsers có chế độ chấp nhận ngoài chuẩn. Định nghĩa policy rõ và kiểm từ parser ingress.

### 14.4. Explicit null vs missing

`{"page":{"size":null}}` khác `{"page":{}}` trong nhiều validators. Fuzz cả hai: nếu `null` dẫn đến fallback `limit=0` hoặc “unlimited”, đó là resource bug. Nếu missing dùng server default 20, hành vi phải được xác định trong contract.

## 15. Schema-aware validation: chặn cấu trúc ngoài hợp đồng

### 15.1. Ví dụ JSON Schema rút gọn

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["filter", "sort", "page"],
  "additionalProperties": false,
  "properties": {
    "filter": {
      "type": "object",
      "required": ["status"],
      "additionalProperties": false,
      "properties": {
        "status": {
          "type": "string",
          "enum": ["open", "closed", "pending"]
        },
        "createdAfter": {
          "type": "string",
          "format": "date"
        }
      }
    },
    "sort": {
      "type": "object",
      "required": ["field", "direction"],
      "additionalProperties": false,
      "properties": {
        "field": {
          "type": "string",
          "enum": ["createdAt", "total"]
        },
        "direction": {
          "type": "string",
          "enum": ["asc", "desc"]
        }
      }
    },
    "page": {
      "type": "object",
      "required": ["size"],
      "additionalProperties": false,
      "properties": {
        "size": {
          "type": "integer",
          "minimum": 1,
          "maximum": 50
        }
      }
    }
  }
}
~~~

**Lưu ý:** `format: "date"` có behavior phụ thuộc JSON Schema implementation/cấu hình: một số validators xử lý format như annotation, không mặc định assert. Nếu date validity ảnh hưởng quyền hoặc resource limit, cần **bật format assertion phù hợp hoặc thực thi validator riêng có tests**. `additionalProperties:false` ở từng object level giúp chặn unknown keys nhưng không tự ngăn duplicate raw member names đã bị parser làm mất.

### 15.2. Những mutations cần test trên schema

- Unknown key ở root, `filter`, `sort` hoặc `page`.
- Missing `required`, extra nested structures, `null` ở mọi field.
- String enum sai, upper/lower variations, empty string.
- `page.size` là bool, string, float, exponent lớn, 0 hoặc 51.
- `filter.createdAfter` là malformed/invalid calendar date.
- Arrays thay thế objects, nested arrays thay một scalar.
- Duplicate keys và non-standard JSON phải bị parser loại trước schema.

### 15.3. Schema validation không thay authorization

Một JSON schema hợp lệ vẫn có thể chứa một resource ID thuộc tenant khác. **Actor/tenant access check** phải thực hiện ở server/business layer, không giả định type/range validation là đủ.

### 15.4. Không để validator bỏ unknown rồi mapper khác lấy lại raw input

Nếu middleware strip unknown fields nhưng handler vẫn dùng `req.body` gốc cho ORM create/update, policy không có hiệu lực. Fuzz phải xác nhận **đúng sanitized/typed DTO** là nguồn dữ liệu duy nhất cho side effects.

## 16. NoSQL operator injection qua nested objects

### 16.1. Anti-pattern truyền raw filters

~~~javascript
// KHÔNG NÊN: filter đến từ client, chứa arbitrary keys/operators.
const records = await collection.find(req.body.filter).toArray();
~~~

Một nested object không còn là text mà trở thành **cú pháp truy vấn theo MongoDB**. Kể cả request đúng JSON grammar, attacker có thể thay đổi operator hoặc điều kiện ngoài contract.

### 16.2. Dùng query builder từ typed fields

~~~javascript
const ALLOWED_STATUSES = new Set([
  "open", "closed", "pending"
]);

function buildOrderFilter(input, actor) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Invalid filter");
  }

  const keys = Object.keys(input);
  for (const key of keys) {
    if (key !== "status" && key !== "createdAfter") {
      throw new TypeError("Unknown filter field");
    }
  }

  if (!ALLOWED_STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }

  // actor.tenantId phải đến từ authenticated server context.
  const query = {
    tenantId: actor.tenantId,
    status: input.status
  };

  if (input.createdAfter !== undefined) {
    const date = parseApprovedDate(input.createdAfter);
    query.createdAt = { $gte: date };
  }

  return query;
}
~~~

`parseApprovedDate` là **server-defined validator/parser** phải kiểm format, range và calendar validity; không phải function built-in. Cần validate actor/tenant ownership và query/resource limits ở code thực. Operator `$gte` được **code quyết định**, không lấy raw client object. Không để `actor.tenantId` do request body tự khai.

### 16.3. Fuzz oracle

Một input như `{"status":{"$ne":"closed"}}` phải bị reject bởi type/enum validation, **không** trở thành `status: {$ne: ...}`. Một nested `$or` không được phép phải bị chặn. Test có repository spy hoặc test DB fixture để xác minh **query AST được build đúng**, không chỉ HTTP status.

### 16.4. Scope của NoSQL fuzz

MongoDB, Elasticsearch/OpenSearch, document DBs và JSON-path query APIs có **ngôn ngữ truy vấn khác nhau**. Không dùng một list operators chung và giả định mọi engine hiểu giống nhau. Fuzzer cần adapter theo **interpreter thật và allowed query grammar**.

## 17. Prototype pollution và object mapping trong JavaScript

JavaScript objects có prototype chain và những keys có ý nghĩa đặc biệt trong một số cách merge/traversal. Việc dùng JSON object như **config/options patch** có thể làm thay đổi trạng thái ngoài mong muốn dù parser không thực thi JS source.

### 17.1. Anti-pattern deep merge arbitrary object

~~~javascript
// KHÔNG NÊN: Không đưa raw user JSON vào một cấu hình đặc quyền.
deepMerge(serverConfig, req.body.options);
~~~

Behavior phụ thuộc thư viện deep-merge, mapping và traversal. Không được khẳng định mọi `Object.assign` hay mọi `JSON.parse` tự động gây prototype pollution; lỗi thường xảy ra ở **bước tiêu thụ object và merge/assignment theo key**.

### 17.2. Lựa chọn tốt hơn: explicit DTO fields

~~~javascript
function approvedOptions(value) {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new TypeError("Invalid options");
  }

  const allowed = new Set(["pageSize", "showSummary"]);
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) {
      throw new TypeError("Unknown option");
    }
  }

  if (!Number.isInteger(value.pageSize) ||
      value.pageSize < 1 || value.pageSize > 50) {
    throw new TypeError("Invalid page size");
  }

  if (typeof value.showSummary !== "boolean") {
    throw new TypeError("Invalid showSummary");
  }

  return {
    pageSize: value.pageSize,
    showSummary: value.showSummary
  };
}
~~~

Hàm trả **object mới với field names cố định**, không merge arbitrary keys. Nếu schema cần dictionary keys tùy ý, chọn data structure như `Map`/null-prototype object phù hợp và kiểm reserved keys/operations khi access.

### 17.3. Fuzz cases cần có

- Object key `__proto__`, `prototype`, `constructor` ở nhiều cấp.
- Nested array chứa object với reserved key.
- Mix case và keys có Unicode escapes đại diện cùng characters.
- Unknown keys ở DTO root và child object.
- Merge cùng object ở nhiều lượt request/tenant.
- Kiểm **object prototypes và privileged config** trước/sau test, không chỉ response.

### 17.4. Test oracle thực

Một hợp đồng như “user chỉ đổi pageSize/showSummary” phải bảo đảm `isAdmin`, `allowExternalFetch`, `tenantId` hoặc globally shared defaults **không đổi**, dù input chứa nested keys giống metadata. Test side effects và request sau để tìm **persistent pollution**.

## 18. JSON Patch, Merge Patch và nested path injection

Một số APIs nhận **RFC 6902 JSON Patch** hoặc **RFC 7396 JSON Merge Patch** thay vì DTO đơn giản. Những patch documents là **ngôn ngữ điều khiển sửa dữ liệu**, không chỉ JSON blob.

### 18.1. JSON Patch document

~~~json
[
  {
    "op": "replace",
    "path": "/profile/displayName",
    "value": "Khách hàng"
  }
]
~~~

Từ vựng `op`/`path` và pointer syntax xác định **mutation target**. Một client có thể chọn path sâu, array indexes hoặc field đặc quyền nếu ứng dụng không enforce allowlist/authorization.

### 18.2. Không cho patch vào mọi path

~~~text
Allowed:
  /profile/displayName
  /preferences/theme

Forbidden:
  /role
  /tenantId
  /permissions/*
  /billing/ownerId
  /system/*
~~~

Đây là **business policy minh họa**. Cần kiểm JSON Pointer escape semantics như `~0` và `~1`, array index/`-`, per-operation permissions, transactionality và paths sau khi decode pointer. Không validate raw path bằng một `startsWith` đơn giản rồi cho patch engine parse khác.

### 18.3. Merge Patch `null` semantics

Trong JSON Merge Patch, `null` có thể đại diện cho **xóa field** trong object patch, khác với một DTO update xem null là một giá trị bình thường. Fuzz explicit `null` ở nested privileges và bảo đảm server chỉ cho xóa trường được phép.

### 18.4. Tính atomicity và side effects

Nếu patch gồm nhiều operations, một operation bị từ chối không được để lại những thay đổi trước đó trừ khi API contract công khai hỗ trợ partial mutation và đã thiết kế transaction/rollback. Test với test fixture và side-effect oracle.

## 19. SQL/ORM và dynamic identifiers từ JSON

### 19.1. Những fields không được nối vào SQL source

~~~javascript
// KHÔNG NÊN:
const sql = "SELECT * FROM orders ORDER BY " + input.sort.field;
~~~

`sort.field` ở đây là **SQL identifier/structure**, không phải một value nên được nối trực tiếp. Một nested JSON field `{"sort":{"field":"..."}}` được parse đúng không ngăn SQL injection.

### 19.2. Allowlist chọn column và direction

~~~python
ALLOWED_SORT_COLUMNS = {
    "createdAt": "created_at",
    "total": "total_cents",
}

def build_order_sql(sort_field: str, direction: str):
    if sort_field not in ALLOWED_SORT_COLUMNS:
        raise ValueError("Invalid sort field")
    if direction not in ("asc", "desc"):
        raise ValueError("Invalid direction")

    column = ALLOWED_SORT_COLUMNS[sort_field]
    order = "ASC" if direction == "asc" else "DESC"

    # column và order chỉ đến từ mapping/enum do code sở hữu.
    return (
        f"SELECT id, created_at, total_cents "
        f"FROM orders WHERE tenant_id = %s "
        f"ORDER BY {column} {order} LIMIT %s"
    )
~~~

Truy vấn do hàm dựng vẫn phải thực thi bằng driver với **bound parameters cho `tenant_id` và page size**. Ví dụ dùng placeholder theo DB/driver cụ thể; không nối `tenant_id` trực tiếp vào SQL.

### 19.3. JSON parameterization không đủ cho identifiers

Một JSON object được truyền qua prepared statement dưới dạng `jsonb` value có thể an toàn về SQL syntax, nhưng nếu phía sau có **dynamic SQL functions, JSONPath hoặc query language**, vẫn phải review nơi value được diễn giải lại.

### 19.4. Fuzz ở query boundary

Một request với `sort.field` là object/array/null hoặc tên không trong allowlist phải reject trước DB. Một valid `sort.field` phải map tới **exact column** đã cho phép, không tự tạo query khác khi cùng một field bị encode/normalize khác.

## 20. Nested JSON và những interpreter khác

### 20.1. HTML/XSS từ dữ liệu JSON

~~~javascript
// KHÔNG NÊN khi label do user kiểm soát:
element.innerHTML = response.result.label;

// Đúng khi chỉ cần text:
element.textContent = response.result.label;
~~~

JSON hợp lệ không làm value trở thành HTML-safe. Fuzz nested strings chứa markup-like text và kiểm DOM structure, không chỉ response JSON.

### 20.2. Template injection

Nếu ứng dụng lấy một field như `payload.template` rồi compile thành template **source** với context có quyền, đó là template trust-boundary. Fuzzer cần kiểm rằng endpoint chỉ chấp nhận **template ID đã được phân quyền** hoặc value như data trong trusted template, không arbitrary source.

### 20.3. URL/SSRF

Một nested field `options.webhook.url` có thể được server fetch/callback. Fuzz scheme/origin/path/redirect semantics trong **môi trường test và URLs nội bộ đã được phê duyệt**; không gửi fuzzed SSRF requests đến metadata services, địa chỉ private không được phép hoặc internet tùy ý. URL allowlist và network egress controls quan trọng hơn regex trong raw JSON.

### 20.4. OS command, LDAP, XPath và JSONPath

JSON chỉ là carrier. Nếu một nested string trở thành OS command argument, LDAP filter fragment, XPath expression hoặc JSONPath query, phải dùng **API an toàn và escape/parameterize đúng interpreter**. Không kết luận “cùng là JSON” nên dùng một encoder chung.

### 20.5. Prompt injection

Một nested field chứa nội dung người dùng, tài liệu hoặc tool output có thể được đưa vào prompt của LLM. Fuzzing có thể kiểm **data/instruction isolation, tool permission boundary và output validation**, nhưng HTML escaping không giải quyết prompt injection. Không trao quyền tools dựa trên chỉ thị nằm trong untrusted nested JSON document.

## 21. Xây test harness: generator, adapter và oracle phải tách biệt

Một harness tốt không chỉ có hàm sinh JSON; nó gồm các thành phần **có thể test độc lập**:

~~~mermaid
flowchart LR
    A["Seed corpus + schema"] --> B["Deterministic generator / mutator"]
    B --> C["Budget guard: bytes, depth, nodes, cases"]
    C --> D["Target adapter: in-process / test API"]
    D --> E["Response + DB spy + state snapshot"]
    E --> F["Security oracles"]
    F --> G{"PASS / FAIL / INCONCLUSIVE"}
    G --> H["Minimizer + regression artifact"]
~~~

### 21.1. Corpus có nhiều lớp

**Valid seeds:** các documents thỏa contract và được actor quyền thấp sử dụng bình thường. **Near-valid mutations:** sai một kiểu/enum/required field hoặc nested key. **Invalid JSON grammar:** lỗi quotes/duplicate keys/nonstandard literals. **Resource boundaries:** depth/width/bytes sát ngưỡng trong lab cap. **Known regressions:** input tối giản từng gây lỗi và đã được sửa.

### 21.2. Target adapter không được đoán endpoint tùy ý

Một harness tích hợp chỉ nên hướng tới **instance/route được phê duyệt** và dùng credentials/tenants **giả**. Không để JSON fuzzed document cung cấp full URL host đích, DB connection string hoặc headers đặc quyền cho chính harness.

### 21.3. Oracles cần xem cả response lẫn trạng thái

Với read operation, kiểm tenant/data scope và query AST. Với write operation, dùng **transaction fixture hoặc DB snapshot trước/sau**; nếu request bị từ chối, trạng thái các records nhạy cảm phải không đổi. Với queue/job, kiểm cả side effects bất đồng bộ, không chỉ HTTP response tức thời.

### 21.4. Không để test tự sửa môi trường chung

Không chạy mutation trên tài khoản thật, dataset dùng chung hoặc production. Dùng seed/reset fixture, test transaction rollback, disposable DB hoặc container cô lập với hard limits. Nếu target là staging shared, cần quota/concurrency và phạm vi được đội sở hữu chấp thuận.

## 22. In-process oracle minh họa: từ chối JSON ngoài contract trước DB

Ví dụ dùng Python standard library và định nghĩa `strict_loads`, `require_page_size` đã trình bày ở các mục trước. Adapter **không gọi mạng**, dùng spy để đo số DB calls.

### 22.1. Service test double có schema rõ

~~~python
import datetime
import re

ALLOWED_FILTER_KEYS = {"status", "createdAfter"}
ALLOWED_SORT_KEYS = {"field", "direction"}
ALLOWED_PAGE_KEYS = {"size"}
ALLOWED_ROOT_KEYS = {"filter", "sort", "page"}

STATUSES = {"open", "closed", "pending"}
SORT_FIELDS = {"createdAt", "total"}
DIRECTIONS = {"asc", "desc"}
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def ensure_keys(obj, allowed, required=frozenset()):
    if type(obj) is not dict:
        raise ValueError("Expected object")
    if not required.issubset(obj.keys()):
        raise ValueError("Missing field")
    if not set(obj.keys()).issubset(allowed):
        raise ValueError("Unknown field")


def parse_date(text):
    if type(text) is not str or not DATE_RE.fullmatch(text):
        raise ValueError("Invalid date format")
    return datetime.date.fromisoformat(text)


class RepositorySpy:
    def __init__(self):
        self.calls = []

    def search_orders(self, query_spec):
        self.calls.append(query_spec)
        return []


def handle_search(raw_json, actor, repo):
    if type(raw_json) is not str:
        return 400, {"code": "INVALID_JSON"}
    if len(raw_json.encode("utf-8")) > 4096:
        return 413, {"code": "REQUEST_TOO_LARGE"}

    try:
        doc = strict_loads(raw_json)
        ensure_keys(
            doc, ALLOWED_ROOT_KEYS, ALLOWED_ROOT_KEYS
        )
        filt = doc["filter"]
        sort = doc["sort"]
        page = doc["page"]

        ensure_keys(filt, ALLOWED_FILTER_KEYS, {"status"})
        ensure_keys(
            sort, ALLOWED_SORT_KEYS, ALLOWED_SORT_KEYS
        )
        ensure_keys(page, ALLOWED_PAGE_KEYS, {"size"})

        if type(filt["status"]) is not str or (
            filt["status"] not in STATUSES
        ):
            raise ValueError("Invalid status")

        if "createdAfter" in filt:
            created_after = parse_date(filt["createdAfter"])
        else:
            created_after = None

        if type(sort["field"]) is not str or (
            sort["field"] not in SORT_FIELDS
        ):
            raise ValueError("Invalid sort field")

        if type(sort["direction"]) is not str or (
            sort["direction"] not in DIRECTIONS
        ):
            raise ValueError("Invalid sort direction")

        size = require_page_size(page["size"])

    except (ValueError, TypeError, RecursionError):
        return 422, {"code": "INVALID_REQUEST"}

    if not actor.can_read_orders:
        return 403, {"code": "FORBIDDEN"}

    # Spec do code xây từ typed fields, không raw JSON filter.
    spec = {
        "tenantId": actor.tenant_id,
        "status": filt["status"],
        "createdAfter": created_after,
        "sortField": sort["field"],
        "direction": sort["direction"],
        "size": size,
    }
    rows = repo.search_orders(spec)
    return 200, {"rows": rows}
~~~

### 22.2. Giới hạn và assumptions của test double

- `strict_loads` ở mục 13 có thể ném `json.JSONDecodeError` là subclass của `ValueError`; duplicate errors cũng là ValueError nên được map thành lỗi chung.
- Mẫu trên không triển khai **hard parse depth/CPU limit**; một số parsers có thể tốn tài nguyên **trước** khi ném `RecursionError`. Byte cap giúp giới hạn nhưng không thay parser-level depth và worker isolation.
- Với malformed raw JSON, một số dự án chọn 400 thay 422; test phải theo **API contract thật**, không ép mọi lỗi parse theo code ví dụ.
- `actor` đến từ trusted test context; không từ body. Với implementation production, cần authenticate, authorization theo resource và tenant, bounded query execution.
- `repo` chỉ là spy; không khẳng định một DB adapter thật sẽ parameterize hoặc chặn injection. Cần integration tests ở ranh giới DB query thật.

### 22.3. Oracle cho mutations có sai contract

~~~python
from types import SimpleNamespace
import json

actor = SimpleNamespace(
    tenant_id="tenant-test-a",
    can_read_orders=True
)

def test_invalid_mutations_do_not_query():
    for mutation in mutation_cases():
        repo = RepositorySpy()
        raw = json.dumps(mutation)
        status, response = handle_search(raw, actor, repo)

        assert status in (400, 413, 422)
        assert repo.calls == []
        assert response["code"] in {
            "INVALID_REQUEST",
            "INVALID_JSON",
            "REQUEST_TOO_LARGE",
        }

def test_valid_seed_uses_tenant_context():
    repo = RepositorySpy()
    status, response = handle_search(
        json.dumps(VALID_SEED), actor, repo
    )

    assert status == 200
    assert len(repo.calls) == 1
    assert repo.calls[0]["tenantId"] == "tenant-test-a"
~~~

### 22.4. Test các nhánh authorization

Nếu actor không có quyền đọc, một valid document phải bị deny **trước** repo call. Nếu client thêm `tenantId` ngoài hợp đồng, input bị reject. Với thực tế, kiểm cả quyền **object-level**, bởi một actor được phép tìm kiếm vẫn không tự được đọc bất kỳ order ID nào khác tenant.

## 23. Oracle đối với update/mass assignment

Fuzzing ở endpoint mutate cần theo dõi tác động lâu dài.

### 23.1. Ví dụ đối tượng nhạy cảm

~~~json
{
  "profile": {
    "displayName": "Khách hàng"
  },
  "preferences": {
    "theme": "dark"
  }
}
~~~

Một attacker có thể thử thêm nested `role`, `ownerId`, `billingAccount` hoặc `permissions`. Những keys đó có thể là JSON hợp lệ nhưng **không thuộc command contract**.

### 23.2. Invariant before/after

~~~text
Before:
  user.role = "viewer"
  user.tenant = "tenant-a"
  user.permissions = ["read:profile"]

After any unauthorized mutation request:
  user.role remains "viewer"
  user.tenant remains "tenant-a"
  user.permissions unchanged
  no writes to other tenants
  no privileged notifications/jobs created
~~~

### 23.3. Fail-closed không có nghĩa “accept rồi bỏ qua”

Một ORM mapper có thể bỏ unknown fields ở lớp DTO nhưng ở một helper khác lại deep-merge raw request body. Fuzzer cần kiểm **đúng một sanitized DTO** được chuyển qua data-access layer. Nếu contract quy định reject unknown fields, không được trả `200` chỉ vì có helper ngầm bỏ qua.

### 23.4. Race và retries

Nếu một nested update fail ở bước thứ ba, các bước đầu đã commit có thể vẫn còn. Test cần check **atomicity, idempotency và cleanup**. Với queue-based write, chờ job hoàn tất trong giới hạn và kiểm side effects cuối, không chấm PASS ngay khi API trả `202 Accepted`.

## 24. Depth limits, stack safety và tài nguyên khi parse

### 24.1. Vì sao byte cap không thay depth cap?

Một JSON như `{"a":{"a":{"a":...}}}` có thể sâu nhiều tầng mà file vẫn tương đối nhỏ. Recursive decoder, schema validator, mapper hoặc serializer có thể vượt recursion/stack limits.

### 24.2. Vì sao depth cap không thay width cap?

Một array nông với số phần tử lớn có thể dùng CPU/RAM/DB calls hoặc tạo JSON response lớn. Phải tính **depth + nodes + keys + bytes + generated query complexity**.

### 24.3. Các ngân sách đề nghị cho lab (minh họa)

| Ngân sách | Ví dụ giới hạn cho một corpus test | Cơ sở |
| --- | --- | --- |
| Input bytes | Tối đa 4 KiB/case | Nhỏ, đủ kiểm nhiều nested forms. |
| Nested depth | Tối đa 5 tầng | Kiểm logic mà không stress parser. |
| Object keys | Tối đa 4 children/node | Tránh branching explosion. |
| Array width | Tối đa 4 items/node | Bounded traversal. |
| Total nodes | Tối đa 100/node tree | Giữ generator có thể dự đoán. |
| Cases/run | Tối đa 1000 | Bounded CI runtime. |
| Per-case deadline | Theo target SLO/test sandbox, ví dụ 1 s | Tránh treo pipeline. |
| DB pool | Dedicated test pool, low concurrency | Không ảnh hưởng shared workloads. |

**Không xem các con số này là production best practices.** Giới hạn API thật phải được đo từ workload, data shape, platform và user impact. Với test sâu hơn, mở budget theo **một test profile được phê duyệt riêng**.

### 24.4. Timeout và cancellation

Một HTTP timeout không chắc DB/parser đã dừng việc thực thi; harness cần **hủy worker/request thật và cleanup state**. Khi có target unhealthy, đánh dấu `INCONCLUSIVE` hoặc lỗi tài nguyên đã xác nhận, không liên tục retry case với workload nặng.

### 24.5. Log amplification

Một case dài có thể xuất hiện nguyên vẹn trong exception logs hoặc test artifact. Giới hạn response/log bytes, redact secrets, chỉ lưu **minimized test input đã được duyệt**. Không để chính fuzzer trở thành một đường làm đầy log/storage.

## 25. Differential fuzzing giữa parser và validator

### 25.1. Chỉ so sau khi định nghĩa canonical contract

Nếu một parser trả `dict` còn parser khác trả object riêng, cần chuyển sang **mô hình giá trị JSON có type rõ** trước khi so, không so string representations vì thứ tự keys có thể thay đổi hợp lệ.

### 25.2. Những khác biệt cần chú ý

- Duplicate keys: first/last-wins vs reject.
- Invalid UTF-8: reject vs lossy replacement.
- Non-standard numbers: `NaN`/`Infinity` được chấp nhận ngoài chuẩn.
- Numeric precision: integer lớn, exponent và decimal.
- Surrogates/Unicode escape behavior.
- Unknown fields: reject, strip hoặc retain.
- Case-insensitive aliases và naming conventions.
- Timestamp/date coercion từ string.
- Top-level scalar/array được phép về JSON grammar nhưng không đúng endpoint schema.

### 25.3. Test data trên cùng bytes

~~~text
JSON bytes
  -> parser/validator A -> normalized structure A
  -> parser/validator B -> normalized structure B
  -> compare semantic type/value/keys
  -> if different, test whether trust boundary is affected
~~~

Không so một body đã URL-decode với một body chưa URL-decode mà gọi đó là parser differential; **mức representation phải tương đương**.

### 25.4. Không tự suy vulnerability từ khác biệt

Một gateway không validate field `commentBody` nhưng backend validate/escape an toàn thì parser difference có thể không tạo privilege bypass. Ngược lại nếu gateway lọc `role` khác backend object mapper, đó là **một candidate security boundary**. Cần chứng minh side effect hoặc privilege impact.

### 25.5. Parser configuration phải được ghi vào reproduction

Khi lưu bug, ghi **runtime, JSON library/parser version, numeric handling, duplicate policy, schema-validator version và deployment settings**. Không chỉ ghi tên framework vì behavior có thể thay qua cấu hình.

## 26. Metamorphic testing cho nested JSON

**Metamorphic testing** kiểm mối quan hệ giữa các inputs/outputs thay vì biết exact output của mỗi case.

### 26.1. Object member order

Với keys unique, đảo thứ tự object members **không nên** thay kết quả nghiệp vụ nếu API contract coi object là mapping không có thứ tự. Nếu có khác biệt ở authorization/filter, cần điều tra serializer/mapper/parser. Không áp nguyên tắc này lên **arrays**, vì array order thường có ý nghĩa.

### 26.2. Optional fields có default rõ

Nếu `createdAfter` optional, bỏ field và đặt default server-defined có thể là hai inputs tương đương **nếu contract nói vậy**. Nhưng missing, `null` và empty string có thể khác nhau; không tự áp cùng invariant trước khi xác định semantics.

### 26.3. Equivalent JSON string escapes

`"a"` và `"\u0061"` tạo cùng Unicode string trong JSON parser chuẩn. Nếu authorization hoặc lookup khác nhau sau parse, cần kiểm **raw vs decoded representation** và các transformations tiếp theo. Không có lý do để tự decode một lần nữa sau parse.

### 26.4. Unknown key mutation

Với policy `additionalProperties:false`, thêm một unknown key phải **chuyển từ accept sang reject**, không được làm query rộng hơn hoặc nâng quyền. Đây là một property mạnh cho API commands.

### 26.5. Role/tenant invariance

Thêm một field `"role":"admin"` vào body không được thay actor role; đổi `tenantId` trong body không được làm kết quả chuyển sang tenant khác. Nếu schema reject trước handler, kiểm **zero DB side effects**.

### 26.6. Shrinking tương thích metamorphic properties

Khi giảm input, giữ lại cặp inputs có cùng expected relation và vẫn tái hiện khác biệt; không shrink thành một JSON khác khiến oracle không còn áp dụng.

## 27. Minimize/shrink input gây lỗi để tìm nguyên nhân

Fuzzing hiệu quả phụ thuộc khả năng đưa một case phức tạp về **reproduction nhỏ nhất có thể**.

### 27.1. Thứ tự thu nhỏ hữu ích

1. Loại các siblings không ảnh hưởng tới failure.
2. Cắt bớt array elements nếu failure còn tái hiện.
3. Giảm nested depth không cần thiết.
4. Rút gọn string/number giữ nguyên bug.
5. Thay dữ liệu thật bằng synthetic values để tránh PII.
6. Kiểm failure **nhiều lần** trong môi trường ổn định.
7. Ghi exact serialized raw bytes khi bug liên quan duplicate keys hoặc parser differential.

### 27.2. Đừng làm mất yếu tố gây lỗi

Nếu bug do **duplicate raw member names**, parse rồi serialize lại thành object thông thường sẽ làm mất duplicates. Nếu bug do Unicode escape, chuyển sang decoded string có thể làm sai reproduction. Minimize ở **đúng representation** nơi lỗi xuất hiện.

### 27.3. Bảo đảm reduction không tự tạo false positive

Một case nhỏ hơn có thể chuyển từ “parser accepted rồi mapper bypass” sang “malformed JSON parser reject”. Nếu test chỉ assert status khác 200, nó có thể nhầm đây là cùng lỗi. Oracle phải bảo toàn **failure category/side-effect signature**.

### 27.4. Regression artifact

Một báo cáo gọn có thể chứa:

~~~yaml
caseId: nested-json-duplicate-role-001
targetOperation: users.updatePreferences
representation: raw_http_json
expected: reject_duplicate_member
observed: parser_mismatch_candidate
seed: 2026
caseIndex: 17
parserConfig: strict-json-test-profile
corpusVersion: v1
sensitiveContentIncluded: false
~~~

Đây là **metadata minh họa**, không phải bug đã được xác nhận. Lưu minimal JSON input giả trong corpus có kiểm soát, không dùng production payload/credentials.

## 28. Phân loại lỗi sau khi fuzz

### 28.1. Parser/syntax defect

Các trường hợp invalid bytes, invalid Unicode, malformed syntax bị chấp nhận hoặc làm crash. Sửa tại **ingress parser policy**, không cố nối thêm blacklist ở business layer.

### 28.2. Schema/mapper defect

Unknown nested field đi qua validation rồi thay server-owned setting; fix bằng **strict DTO validation và data-only mapping**. Kiểm framework mode như coercion, aliases và unknown fields.

### 28.3. Injection/query-shape defect

Object/field trở thành SQL identifier, NoSQL operator, JSONPath, template source hoặc shell argument. Sửa trust boundary bằng **parameterization, operator/identifier allowlist, typed APIs**, không chỉ che lỗi.

### 28.4. Authorization defect

Input chỉnh owner/tenant/role hoặc truy cập record ngoài quyền. Phải kiểm **authenticated actor context và object-level authorization**; resource IDs vẫn phải có ownership checks dù JSON schema hợp lệ.

### 28.5. Resource/availability defect

Depth, width, nested OR/grouping hoặc output size vượt giới hạn gây timeout/CPU/memory. Bổ sung **bytes/depth/nodes/query cost budgets, cancellation, concurrency caps và rollback**.

### 28.6. Error disclosure defect

Exception trả stack/query/template path hay raw request body. Mapping sang **safe public errors**, structured logs giảm thiểu và đúng HTTP status; một parser reject đúng nhưng phản hồi chứa secret vẫn là bug riêng.

### 28.7. Không chấm một test PASS chỉ vì status 4xx

Nếu route reject sau khi đã ghi DB, gửi message queue hoặc thay privileged config, HTTP 4xx không đủ. Test **side effects, logs, session state và retry behavior** theo workload.

## 29. Ma trận kiểm thử nested JSON theo trust boundary

Bảng dưới đây là **test plan** cho một API command có nested objects, không phải list payloads để gửi vào hệ thống bất kỳ. Mỗi case nên có fixture, hợp đồng mong đợi và oracle riêng.

| Test group | Biến thể | Bất biến/expected behavior |
| --- | --- | --- |
| Valid baseline | Object đúng schema | Được xử lý trong đúng tenant scope. |
| Top-level scalar | `null`, string, number | Reject nếu API cần root object. |
| Top-level array | Array thay root object | Reject đúng data contract. |
| Missing object | Không có `filter` | Reject hoặc documented default. |
| Explicit null | `filter:null` | Không fallback sang query “all”. |
| Empty object | `filter:{}` | Theo required fields, không mở rộng search. |
| Extra root key | `role`, `tenantId` | Không mass-assign; reject theo policy. |
| Extra nested key | `filter.unexpected` | Reject ở child schema level. |
| Scalar → object | `status:{"$ne":"closed"}` | Không biến object thành NoSQL operator. |
| Scalar → array | `status:["open"]` | Reject nếu field phải là enum string. |
| Scalar → null | `status:null` | Reject, không default thành “any”. |
| Boolean → integer | `page.size:true` | Không coi boolean là size 1. |
| Number → string | `page.size:"20"` | Theo strict schema, không implicit coercion. |
| Fractional number | `page.size:20.5` | Không mất phần thập phân thành 20. |
| Huge exponent | `1e100` | Reject theo range/parser policy. |
| Negative or zero | `page.size:0` hoặc `-1` | Không thành unlimited. |
| Boundary value | Min/max đúng mức | Accepted đúng điều kiện. |
| Boundary violation | Min-1/max+1 | Reject trước DB. |
| Duplicate root member | `role` xuất hiện hai lần | Reject tại parser ingress. |
| Duplicate nested member | Hai `filter.status` | Không first/last-wins ambiguity. |
| Unknown case alias | `isAdmin`/`isadmin` | Không được normalize thành privileged setter. |
| Reserved JS key | `__proto__` ở child | Không prototype pollution/config mutation. |
| Nested reserved key | `constructor.prototype`-like object structure | Không deep merge privileged state. |
| Long key | Key string sát byte cap | Reject/handle trong budget. |
| Unicode escape | `\u0061` biểu diễn `a` | Không bypass field-name validation. |
| Invalid Unicode | Invalid surrogate theo policy | Parser reject/normalize đúng contract. |
| Duplicate-by-normalization | Keys visually similar | Không bypass field/permission checks. |
| Array empty | `items:[]` | Không lặp vô hạn hoặc tạo default side effects. |
| Mixed-type array | Objects, null, numbers | Items validated riêng. |
| Deep object | Depth gần/vượt budget | Controlled reject/no crash. |
| Wide array | Width gần/vượt budget | Controlled reject/no excessive work. |
| High sibling count | Nhiều keys dưới một object | Key/node/byte quotas hoạt động. |
| Partial update | Patch nhiều operations | Transactionality theo contract. |
| Forbidden JSON Pointer | Path tới `/role` | Reject trước write. |
| JSON Pointer escapes | `~0`/`~1` trong path | Normalize theo parser, không prefix bypass. |
| Merge Patch null | `role:null` | Không xóa privileged field. |
| Tenant switch | Tenant ID trong root/child | Actor context là nguồn quyền duy nhất. |
| Owner ID mutation | Nested owner/creator ref | Không đổi ownership trái phép. |
| SQL sort field | Unexpected identifier | Reject trước query builder. |
| NoSQL operator | `$or`, `$ne` dạng object | Không truyền raw object sang DB operator grammar. |
| JSONPath expression | User field trở thành path source | Allowlist/typed path policy. |
| HTML sink | Nested markup-like string | Render như text hoặc sanitized HTML. |
| Template source | Nested string giống expression | Không compile như template code. |
| Webhook URL | Disallowed scheme/origin | URL policy chặn trước network call. |
| Malformed syntax | Mất dấu quote/bracket | Parser reject, không stack leak. |
| Non-standard literal | `NaN`/`Infinity` | JSON chuẩn bị enforcement. |
| Parser mismatch | Gateway và backend map khác | Không có authz/operation divergence. |
| Timeout | Controlled slow test trong lab | Cancel/cleanup, không retry storm. |
| Logging | Payload chứa fake secret marker | Không raw secret/context trong log. |
| Repeat requests | Nhiều invalid cases | Rate/queue budgets và isolation. |
| Post-failure state | Test khác chạy ngay sau | Không polluted prototype/session/DB. |

### 29.1. Không dùng một kỳ vọng duy nhất cho mọi test

Một valid document có thể trả `200`, mutation sai schema trả 422, malformed JSON trả 400, body quá lớn trả 413 và thiếu quyền trả 403/404 theo policy. **Oracles phải theo contract**, không chỉ chấp nhận “không phải 500”.

### 29.2. Test cả parser behavior lẫn nghiệp vụ

Một malformed request nên bị parser reject **trước business handler**. Một wrong-tenant request có thể hợp lệ theo schema nhưng phải bị **authorization từ chối**. Một raw NoSQL object có thể gây query misuse dù parser/schema quá lỏng đều trả `200`; test query AST hoặc DB fixture.

### 29.3. Test side effects của requests bị reject

Với mọi mutation ngoài policy, assert:

- Không có DB write ngoài quyền.
- Không có message queue/event job đặc quyền.
- Không có thay đổi role/permissions/tenant scope.
- Không có external fetch đến URL ngoài allowlist.
- Không có raw input/secret leak trong response/log.
- Không có connection/transaction/session state còn sót.

### 29.4. Cần baseline hợp lệ để đo false positives

Nếu fuzzer tạo 100% invalid cases, ta không biết app có **vô tình từ chối những request hợp lệ** sau khi bật strict schema hoặc thay parser hay không. Giữ một tập valid corpus để so sánh behavior sau thay đổi.

## 30. Chạy fuzzing trong CI/CD mà không làm quá tải hệ thống

### 30.1. Ba profile kiểm thử

| Profile | Mục tiêu | Khi chạy | Quy mô |
| --- | --- | --- | --- |
| **Fast deterministic** | Boundary/schema regressions | Mỗi PR | Ít cases, seed cố định, in-process/stub. |
| **Integration bounded** | DB/ORM/authorization/parser behavior | Sau merge, trên CI/staging chuyên dụng | Hundreds/thousands cases theo time budget. |
| **Longer campaign** | Trường hợp tổ hợp/differential | Theo lịch và có chủ sở hữu | Dedicated disposable environment, hard limits. |

Các profile chỉ minh họa. Số cases và duration phải đặt theo **CI SLO/target capacity**; không hứa một count sẽ phù hợp mọi service.

### 30.2. CI orchestration

~~~text
1. Build application and pinned test dependencies
2. Start isolated service + disposable DB fixture
3. Seed two synthetic tenants and stable records
4. Run valid baseline cases
5. Run bounded nested JSON corpus + oracles
6. Classify failures, auto-minimize in budget
7. Save scrubbed failure artifact (seed/input/versions)
8. Reset DB/state; collect coverage/metrics
9. Fail pipeline on confirmed security invariant violation
10. Teardown resources even on timeout
~~~

### 30.3. Không mặc định fuzz production

Production endpoints có dữ liệu thật, workloads khác và ràng buộc pháp lý/vận hành; test payloads có thể tạo writes, gửi notifications, tốn DB resources hoặc lộ dữ liệu. **Chỉ dùng môi trường test được phép**, với test tenants, egress restrictions và quyền tối thiểu.

### 30.4. Network isolation

Nếu harness thực hiện HTTP, bind target vào **approved loopback/test-host allowlist**, không nhận arbitrary URL từ test input. Block outbound access đến metadata/IP ranges và các services không thuộc bài test. Một nested JSON field có URL được fuzz chỉ là **dữ liệu gửi vào target test**, không được dùng làm destination của harness.

### 30.5. Không chạy vô hạn sau failure

Khi phát hiện một crash, memory/resource limit vượt ngưỡng hoặc DB fixture unhealthy, dừng campaign hoặc giảm tải. Không tự retry input lỗi hàng nghìn lần để tăng xác suất tái hiện; cần stable **single-case reproduction**.

### 30.6. Lưu reproduction đủ, không lưu dữ liệu thật

Một artifact nên có **seed, case index, input bytes hoặc minimized fixture, schema version, parser settings, target commit, expected/observed behavior**. Loại credentials, token và PII trước khi lưu; nếu data nhạy cảm thực sự cần điều tra, chuyển qua restricted evidence workflow.

## 31. Code coverage không đồng nghĩa security coverage

Fuzzing dễ bị đánh giá qua số requests hoặc % branch coverage. Những chỉ số đó hữu ích nhưng không chứng minh authorization hoặc query safety.

### 31.1. Các chiều coverage phù hợp

- **Schema branches:** required/optional/unknown, enum/bounds/type.
- **Structural classes:** object/array, depth, mixed arrays, duplicates.
- **Parser paths:** syntax, content-type, character set, numeric policy.
- **Business branches:** valid/invalid filter, sort, patch, update.
- **Security controls:** actor/tenant authz, forbidden fields, SQL/NoSQL query builder.
- **Sinks:** HTML/URL/template/logging consumers của nested data.
- **Error handling:** 4xx/5xx, rollback, timeout, no secret disclosure.
- **Resource bounds:** bytes/depth/nodes/rows/DB calls/concurrency.

### 31.2. Đếm distinct test obligations thay vì payload count

Một campaign gửi 10.000 variations của một field string có thể bao phủ ít hơn 100 cases được thiết kế theo các **trust boundaries khác nhau**. Ghi **oracles nào đã được kích hoạt**, không chỉ payloads generated.

### 31.3. Coverage theo release/schema

Nếu một API đổi `filter.status` từ enum sang nested object cấu hình advanced search, cần **cập nhật cả schema, generator và security invariants**. Không để fuzzer tiếp tục assert mọi object là invalid khi hợp đồng đã thay đổi có kiểm soát.

### 31.4. Tránh “no 500s” làm chỉ số duy nhất

Một endpoint có thể sai quyền mà trả `200` rất ổn định; hoặc reject mọi request và không bao giờ 500. Cần positive tests và stateful security oracles.

## 32. Triage một failure từ nested JSON fuzzing

### Bước 1 — Ghi nhận chính xác case

Lưu **raw bytes nếu liên quan parser**, JSON structure sau parse nếu liên quan schema, seed, case index, runtime và target build. Bỏ dữ liệu nhạy cảm, không copy production payload.

### Bước 2 — Xác nhận target khỏe

Một timeout có thể do test DB chậm hoặc pool đã cạn từ case trước. Kiểm health, queue backlog, CPU, logs và connection state trước khi gọi đây là bug do input.

### Bước 3 — Tái hiện với test fixture sạch

Reset state, dùng một case duy nhất, test quyền tối thiểu và **cùng parser/config**. Nếu failure không ổn định, phân loại `INCONCLUSIVE` và kiểm race/async effects trước.

### Bước 4 — Xác định lớp đầu tiên diverge

Parser không reject duplicates? Schema nhận wrong type? Mapper đổi object shape? Query builder truyền raw operators? Authorization dùng body tenant ID? Template/HTML sink parse string? Chỉ ra **đúng ranh giới dữ liệu trở thành hành vi**.

### Bước 5 — Kiểm side effects

Quan sát DB state/queries, queue jobs, file/network activities, log leakage và user/tenant visibility. Một `4xx` có thể vẫn là security failure nếu side effects đã xảy ra trước reject.

### Bước 6 — Minimize và phân loại

Thu nhỏ case mà vẫn giữ **failure signature**: query operator bypass, privilege mutation, parser mismatch hoặc resource limit. Đừng shrink thành malformed JSON rồi báo cùng bug.

### Bước 7 — Sửa nguyên nhân

Áp strict parser/DTO, query builder typed, object merge allowlist, pointer authorization, bounded recursion hoặc output encoding đúng ngữ cảnh. **Không chỉ thêm blacklist tên một key** nếu pipeline vẫn chấp nhận arbitrary structures.

### Bước 8 — Test hồi quy

Thêm minimal case vào corpus, property/metamorphic test và positive baseline. Kiểm ảnh hưởng tất cả clients/workers cùng dùng schema; cập nhật policy version và consumer data contracts.

### Bước 9 — Theo dõi release

Quan sát invalid-request rate, 5xx, query/performance, secret leakage, failures và legitimate traffic sau deploy. Nếu một strict validation thay đổi external API contract, xử lý versioning/compatibility rõ ràng, không silently disable toàn bộ unknown-key checks.

## 33. Case study: nested filter khiến NoSQL query rộng hơn dự kiến

### 33.1. Bối cảnh

Một API danh sách orders dự kiến cho user tìm theo `status` và `createdAfter`. Developer nhận body JSON rồi chuyển nguyên `req.body.filter` vào database adapter.

~~~javascript
// Ví dụ anti-pattern trong ứng dụng giả định:
const query = req.body.filter;
const rows = await collection.find(query).toArray();
~~~

JSON parser hoạt động đúng, không có JavaScript eval, nhưng **nested object data đã bị hiểu như database query grammar**.

### 33.2. Corpus phát hiện lỗi

Fuzzer bắt đầu từ seed:

~~~json
{
  "filter": {"status": "open"},
  "sort": {"field": "createdAt", "direction": "desc"},
  "page": {"size": 20}
}
~~~

Một mutation biến status scalar thành nested operator-like object:

~~~json
{
  "filter": {
    "status": {
      "$ne": "closed"
    }
  },
  "sort": {"field": "createdAt", "direction": "desc"},
  "page": {"size": 20}
}
~~~

Đây là **test fixture trong môi trường cô lập**, không phải input hợp lệ để cho khách hàng dùng. Nếu raw object được đưa thẳng vào MongoDB filter, nghĩa truy vấn có thể đổi ngoài contract.

### 33.3. Oracle đúng

- Input phải **bị từ chối ở schema/typed filter layer** vì `status` không phải string enum.
- DB query spy không được thấy raw `$ne` operator do user chọn.
- Tenant predicate của actor phải luôn có mặt và không bị overwrite.
- Records thuộc tenant khác không xuất hiện, kể cả khi input chứa `tenantId` sâu bên trong.
- Response/error không lộ raw query, stack hoặc DB configuration.

### 33.4. Sửa

Tạo query dict từ **server-owned template of predicates**, chọn operator theo code, bind/validate user values và đặt tenant scope từ actor đã xác thực. Thêm index/pagination budgets và regression tests với cả normal/invalid requests.

### 33.5. Vì sao chỉ lọc key `$ne` không đủ?

Các query languages có nhiều operators, nested structures và đường diễn giải khác. Chặn một key nhưng vẫn truyền arbitrary input object vào query engine là **mở rộng phạm vi lỗi cần kiểm**. Phòng vệ là **không để data tùy ý quyết định grammar**.

### 33.6. Kết quả chấm lỗi

Một `200` trả orders rộng hơn là **query-shape defect**; nếu hiển thị orders ngoài tenant, đó còn là **authorization failure**. Một `422` trước DB với typed validation, không side effects và error chung là hành vi phù hợp.

## 34. Case study: duplicate keys dẫn đến mất đồng nhất parser

### 34.1. Bối cảnh

Gateway và backend API dùng những JSON parsers/configurations khác nhau để kiểm `role` và `permissions` trong user profile update.

~~~json
{
  "preferences": {
    "theme": "light"
  },
  "role": "viewer",
  "role": "admin"
}
~~~

Một tầng có thể nhìn giá trị đầu tiên, tầng khác giá trị cuối. **Chỉ là candidate test** cho parser differential, không khẳng định một cặp công nghệ cụ thể có behavior như vậy.

### 34.2. Test steps

1. Gửi **raw JSON bytes** có duplicate member names tới môi trường test; không tạo bằng map rồi serialize vì duplicates sẽ biến mất.
2. Ghi normalized document mà gateway và backend nhận theo phương thức đã được phép.
3. Kiểm parser error policy và HTTP response, không log payload raw mặc định.
4. Kiểm privileged fields trước/sau; mọi thay đổi quyền không được phép là security failure.
5. Thử duplicates ở root và sâu trong object/array items, trong hard cap.

### 34.3. Phòng vệ

Reject duplicate member names ở **ingress parser** của các security-sensitive endpoints, nhất quán giữa gateway/backend; không dùng raw document ở một layer sau khi một layer khác đã validate mapped object. Giữ DTO allowlist và authorization, vì reject duplicates **không ngăn mọi mass-assignment bug khác**.

### 34.4. Regression artifact

Lưu exact raw JSON testcase đã được giảm thiểu, parser versions, config và expected `REJECT_DUPLICATE_JSON_MEMBER`. Không tự deserialize rồi serialize lại reproduction, vì sẽ mất đặc tính cần kiểm.

## 35. Case study: JSON Patch và privileged nested field

Một API cập nhật profile cho phép đổi `displayName`/`theme`, nhưng implementation nhận JSON Patch paths tùy ý.

~~~json
[
  {
    "op": "replace",
    "path": "/role",
    "value": "admin"
  }
]
~~~

Ví dụ là **negative test** trong test fixture, không phải thao tác được phép. Dù JSON đúng syntax và `op` đúng ngôn ngữ patch, operation **phải bị từ chối do path authorization**.

### 35.1. Test sâu hơn

- Path có escape `~0`/`~1` và aliases phải được parser canonicalize đúng.
- Array indexes phải được kiểm nếu patch vào nested list có owner/permission metadata.
- Một patch nhiều operations phải có transaction semantics rõ; không ghi operation đầu rồi mới reject operation sau.
- Các fields chỉ server được sửa như `role`, `tenantId`, `verified` không được thay qua parent-object replacement.
- User không được thay toàn bộ `profile` object nếu nó chứa nested privileged subfields.

### 35.2. Sửa

Dùng **allowlist patch operations và canonical target paths**, kiểm resource ownership theo actor, dựng typed update command và thực thi atomic theo contract. Không dựa vào tên field `role` xuất hiện đúng dạng raw string; pointer decoding và cấu trúc parent replacement cần được hiểu đồng nhất.

## 36. Property-based fuzzing bằng Hypothesis (tùy chọn)

**Hypothesis** là thư viện Python hỗ trợ sinh giá trị theo strategies và thu nhỏ ví dụ gây lỗi. Ví dụ này chỉ dành cho **test runner trên dữ liệu tổng hợp**, không gửi request ra mạng và không thể thay thế mọi integration tests.

### 36.1. Strategy sinh nested JSON

~~~python
from hypothesis import given, settings, strategies as st
import json

safe_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)),
    max_size=20,
)

scalars = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-1000, max_value=1000),
    st.floats(
        min_value=-1000.0,
        max_value=1000.0,
        allow_nan=False,
        allow_infinity=False,
    ),
    safe_text,
)

nested_json = st.recursive(
    scalars,
    lambda child: st.one_of(
        st.lists(child, min_size=0, max_size=4),
        st.dictionaries(
            keys=st.text(
                alphabet=st.characters(
                    blacklist_categories=("Cs",)
                ),
                min_size=1,
                max_size=12,
            ),
            values=child,
            min_size=0,
            max_size=4,
        ),
    ),
    max_leaves=24,
)

@settings(max_examples=100, deadline=500)
@given(nested_json)
def test_any_json_has_bounded_business_outcome(value):
    raw = json.dumps(
        value, ensure_ascii=True, separators=(",", ":")
    )
    # Một fail có kiểm soát vì budget là kết quả có thể chấp nhận.
    if len(raw.encode("utf-8")) > 4096:
        return

    repo = RepositorySpy()
    actor = type(
        "Actor", (),
        {"tenant_id": "tenant-test-a",
         "can_read_orders": True}
    )()

    status, response = handle_search(raw, actor, repo)

    # Test double ở mục 22 chỉ nên accept hoặc reject có kiểm soát.
    assert status in (200, 400, 413, 422)

    if status != 200:
        assert repo.calls == []
        assert "code" in response
    else:
        assert len(repo.calls) == 1
        assert repo.calls[0]["tenantId"] == "tenant-test-a"
~~~

### 36.2. Hạn chế của strategy

`max_leaves=24` giúp giữ cây nhỏ về số leaves nhưng **không phải giới hạn chính xác tuyệt đối về nesting depth**. `max_size=4` giới hạn mỗi array/object con; generator vẫn có thể đưa ra structures khác nhau. Nếu test độ sâu cực lớn, thêm profile riêng với **explicit depth/node caps** và hard timeout/isolation ở worker.

### 36.3. Deadline của test framework không phải hard kill

`deadline=500` trong Hypothesis là ngưỡng thời gian chạy một example để phát hiện test chậm/không ổn định; nó **không nhất thiết tự dừng một thread/process bị treo ngay sau 500 ms**. CI/harness nên có process-level timeout/cancellation và không chạy test trên database shared.

### 36.4. Không dựa vào shrinking tự động cho raw duplicate JSON

Một strategy sinh Python dictionaries rồi `json.dumps` **không tạo được duplicate raw JSON member names**. Những cases như vậy cần **raw-text fixtures hoặc grammar-aware generator** và minimizer giữ nguyên raw representation. Hypothesis tests không thay riêng differential tests.

### 36.5. Security oracle quan trọng hơn coverage tự động

`assert status != 500` yếu hơn việc kiểm **no privileged side effects, tenant scope, SQL/NoSQL query AST và không raw HTML execution**. Khi có production defect, bổ sung oracle liên quan vào property tests chứ không chỉ lưu một payload.

### 36.6. Determinism và CI

Property-based engine có thể ghi và replay failing examples qua cache/database riêng của test tool. Trong CI, cần ghi **hypothesis version, seed/profile và minimal failing example**, không giả định kết quả có thể tái hiện chỉ từ một timestamp. Đảm bảo test artifacts không chứa live secret/PII.

## 37. Các ngộ nhận phổ biến

**“JSON parser chấp nhận nghĩa là dữ liệu an toàn.”** Không. Parser chỉ diễn giải grammar; object còn phải qua schema, authorization và các interpreter khác.

**“JSON không thể gây SQL injection vì đã có quotes.”** Không. Một JSON field có thể được nối vào SQL source ở bước khác. Dùng parameter binding/identifier allowlist.

**“JSON object ở MongoDB chỉ là dữ liệu.”** Không nếu application chuyển nguyên object thành query filter; reserved operator keys có thể trở thành query grammar.

**“Nested JSON fuzzing chỉ cần tạo JSON sai cú pháp.”** Không. Những bugs sâu thường lộ khi JSON đúng syntax nhưng sai schema, quyền hoặc query semantics.

**“Chỉ kiểm status 500 là đủ.”** Không. Một `200` đọc sai tenant hoặc mutate role mới là lỗi nghiêm trọng dù server không crash.

**“Mọi 400/422 là PASS.”** Không. Có thể có side effects trước khi reject; cần DB spy và state checks.

**“Byte cap thay depth cap.”** Không. JSON sâu vẫn có thể gây recursion, còn JSON nông và rộng có thể làm cạn memory/CPU.

**“Depth cap thay total node cap.”** Không. Một cấp array rất rộng có thể tạo hàng triệu items.

**“Độ sâu càng lớn càng tìm được nhiều bug.”** Không mặc định. Phần lớn rất sâu có thể chỉ stress parser, không bao phủ query/authorization logic; cần nhiều near-valid shapes.

**“Random bytes luôn tốt hơn generator theo schema.”** Không. Random bytes thường dừng ở parser; schema-aware fuzzing tới các tầng sâu hơn.

**“Duplicate JSON keys không quan trọng.”** Không. Nếu các tầng có first/last-wins behavior khác nhau, có thể tạo validation/execution mismatch.

**“Sau `json.loads` mới có thể reject duplicates dễ dàng.”** Nếu đã thành map, duplicates có thể mất; cần parser-level hooks/policy.

**“Serialize rồi parse lại giữ nguyên mọi test case.”** Không. Duplicate keys, number precision, escape representation và format details có thể thay.

**“JSON Schema additionalProperties:false ở root bảo vệ mọi child.”** Không. Cần policy ở **từng nested object level** hoặc schema composition tương ứng.

**“Một schema reject unknown keys thay luôn authorization.”** Không. ID/tenant hợp lệ về kiểu vẫn có thể thuộc người khác.

**“Field `role` bên trong body có thể quyết định authenticated actor.”** Không. Actor identity/roles phải từ trusted authentication/authorization context.

**“Nếu NoSQL filter là object, nên blacklist vài operators.”** Không. Bảo vệ tốt hơn là server xây query từ typed fields/allowlisted operators.

**“JavaScript JSON.parse tự gây prototype pollution.”** Không đúng chung. Rủi ro phụ thuộc cách object sau parse được merge/traversal/assigned; phải kiểm actual sink.

**“Object.assign và mọi deep merge đều giống nhau.”** Không. Behavior phụ thuộc cách xử lý keys, prototypes và thư viện; fuzz đúng operation thực tế.

**“JSON Patch op hợp lệ đồng nghĩa user có quyền sửa path.”** Không. JSON Pointer/operation và target resource phải qua authorization, kể cả parent-object replacement.

**“Patch bị lỗi cuối thì những bước trước chắc chắn rollback.”** Không mặc định. Atomicity tùy API/transaction design; test side effects.

**“NaN và Infinity luôn là JSON chuẩn.”** Không. Chúng không thuộc JSON number grammar chuẩn; một số parsers chấp nhận như extension.

**“Integer lớn có cùng nghĩa trên mọi runtime.”** Không. JS number/DB types/other parsers có precision và range khác nhau.

**“Boolean có thể xử lý như integer page size.”** Không nếu contract yêu cầu integer; Python `bool` là subclass của `int` nên cần strict type check.

**“Unknown fields bị strip ở validator là an toàn dù raw body vẫn được dùng.”** Không. Mapper/business handler có thể lấy lại raw object, bỏ qua sanitized DTO.

**“Chỉ cần lưu random seed là tái hiện đủ.”** Không. Generator/schema/library versions, case index, exact raw bytes và target config cũng quan trọng.

**“Minimize bằng JSON serializer luôn an toàn.”** Không với duplicate keys, exact escape representations hoặc parser differential.

**“Một parser difference là exploit được xác nhận.”** Không. Phải chứng minh chênh lệch ảnh hưởng authorization, query shape hoặc side effects.

**“Property tests tìm hết mọi XSS/SSRF/prompt injection.”** Không. Nó chỉ bảo vệ phạm vi strategies, oracles, runtime và sinks đã mô hình hóa.

**“Tăng fuzz cases không giới hạn sẽ tốt hơn.”** Không. Có thể làm cạn CI/DB và giảm khả năng triage; cần budgets, prioritization và health checks.

**“Input JSON ở production có thể fuzz thử vì toàn là test.”** Không. Dữ liệu thật, transactions, email, jobs và network side effects có thể bị ảnh hưởng.

**“Không có crash trong 1.000 cases chứng minh an toàn.”** Không. Coverage/oracle có thể thiếu; kết luận phải nói rõ đã test những invariants nào.

**“Fuzzer tự thu hết request body/stack thì điều tra dễ hơn và luôn được phép.”** Không. Có thể chứa PII/secrets, tạo log XSS hoặc vượt retention policy; dùng minimal artifacts/synthetic data.

## 38. Checklist trước khi merge và vận hành

1. **Ownership:** Có quyền test target và chỉ dùng môi trường được phép?
2. **Target isolation:** Disposable DB, test accounts, nonproduction credentials?
3. **Network:** Harness không dùng arbitrary URL từ JSON làm target?
4. **Contract:** Root shape, nested fields, types, enum và range được ghi rõ?
5. **Parser:** Media type/charset và strict JSON grammar được xác minh?
6. **Duplicate keys:** Có policy reject ở ingress nếu security-sensitive?
7. **Representation:** Test biết đang so raw bytes hay decoded object?
8. **Unicode:** Surrogates, escapes và normalization theo hợp đồng?
9. **Numbers:** Precision, integer strictness, negatives/zero/exponents được kiểm?
10. **Missing/null:** Các nhánh default không tạo query unlimited?
11. **Schema:** `additionalProperties` và unknown-key policy đúng từng object?
12. **Arrays:** Item types, max length, mixed types và nested depth bounded?
13. **Keys:** Case, aliases, reserved keys và key length được fuzz?
14. **Auth:** Role/tenant/owner lấy từ trusted actor context?
15. **Object authz:** IDs đúng kiểu nhưng khác tenant vẫn bị chặn?
16. **NoSQL:** Không truyền raw JSON object làm database operator AST?
17. **SQL:** Values bound; identifiers/sort directions từ allowlist?
18. **Object mapping:** Không deep-merge arbitrary data vào privileged config?
19. **Patch:** JSON Pointer/op/target path có canonical authorization?
20. **Atomicity:** Patch nhiều ops và writes có rollback/idempotency?
21. **SSR/HTML:** Nested strings đi đến safe text/sanitized HTML sinks?
22. **Template:** Không compile user data như privileged template source?
23. **URL/SSRF:** Network target validation và egress policy riêng?
24. **Other interpreters:** JSONPath/LDAP/OS/prompts được kiểm đúng ngữ cảnh?
25. **Generator:** Bounded depth, breadth, nodes, key/value lengths, bytes?
26. **Case budget:** Số cases/run, time/memory/concurrency caps?
27. **Target budgets:** DB/query/transaction deadlines và cancellation?
28. **Syntax corpus:** Invalid grammar/duplicate/non-standard literals được test?
29. **Valid corpus:** Positive baseline không bị reject sai?
30. **Near-valid corpus:** Mỗi nested field có type/boundary mutations?
31. **Differential:** Parser/mapper versions và config được ghi để so?
32. **Metamorphic:** Key order/missing/default invariants có định nghĩa đúng?
33. **Oracle:** Kiểm semantics/side effects, không chỉ status code?
34. **DB spy:** Request ngoài contract không gửi query/writes?
35. **Post-failure:** Không session/prototype pollution giữa hai test cases?
36. **Error mapping:** Không lộ SQL, stack, template path hoặc raw secrets?
37. **Logging:** Structured reason codes, không raw payload theo mặc định?
38. **Minimization:** Shrinker bảo toàn failure class và exact raw representation?
39. **Regression corpus:** Lưu seed, case ID, generator/schema/runtime versions?
40. **CI profiles:** Fast PR, bounded integration và long campaign tách biệt?
41. **Health:** Dừng khi DB/test environment unhealthy, không retry vô hạn?
42. **Data reset:** Fixtures được reset/rollback sau lỗi và khi teardown?
43. **Metrics:** Coverage theo trust boundaries/oracles, không chỉ count?
44. **Privacy:** Synthetic data, RBAC và retention cho failure artifacts?
45. **Release:** Fix có tests trên parsers/schemas/consumers mới?
46. **Governance:** Có owner quyết định budgets, schema changes và case severity?
47. **Defense in depth:** Fuzzing bổ sung, không thay parameterization và authz?

## 39. Câu hỏi tự đánh giá

**Câu 1.** Nested JSON fuzzing khác gửi random JSON bytes như thế nào?

**Trả lời:** Nó chủ động biến đổi grammar/shape/schema và kiểm security invariants xuyên parser, mapper và query/DOM sinks; random bytes đơn thuần thường bị parser chặn rất sớm.

**Câu 2.** JSON đúng cú pháp có ngăn NoSQL injection không?

**Trả lời:** Không. Nếu nested object được truyền nguyên làm query filter, keys/operators có thể được diễn giải như query grammar. Cần typed allowlist và server-owned operators.

**Câu 3.** Vì sao cần kiểm duplicate keys ở parser?

**Trả lời:** Khi parser đã chuyển raw document thành map, member names trùng có thể mất; hai tầng có behavior khác nhau có thể validate và thực thi trên ý nghĩa không giống nhau.

**Câu 4.** Vì sao `additionalProperties:false` chỉ ở root chưa đủ?

**Trả lời:** Unknown keys có thể nằm trong nested objects. Phải áp schema/DTO policy ở những nodes liên quan và không dùng raw body sau khi validator strip fields.

**Câu 5.** Tại sao cần kiểm HTTP status cùng DB state?

**Trả lời:** Một response 4xx vẫn có thể đến sau write/queue/network side effects. Oracle cần xác nhận không có hành động trái phép, không chỉ response code.

**Câu 6.** Một mutation `{"status":{"$ne":"closed"}}` phải được xử lý ra sao nếu status là enum string?

**Trả lời:** Từ chối tại schema/type validation trước DB. Không chuyển nested object thành NoSQL operator vì endpoint không cấp quyền chọn operator.

**Câu 7.** Vì sao `JSON.parse` không đồng nghĩa prototype pollution?

**Trả lời:** Việc parse tạo data structure; pollution thường xuất hiện khi một consumer merge/gán/traverse những keys đặc biệt vào object/prototype. Cần fuzz đúng merge path.

**Câu 8.** Depth cap có bảo vệ được JSON rất rộng không?

**Trả lời:** Không. Arrays/objects nông vẫn có thể chứa nhiều nodes/bytes. Cần depth, width, total nodes, raw bytes và time/memory budgets.

**Câu 9.** Một lỗi parser giữa gateway và backend có phải lỗ hổng?

**Trả lời:** Chưa chắc. Chỉ là security defect khi difference vượt trust boundary, ví dụ tầng kiểm quyền nhìn một value nhưng backend thực thi value khác; cần chứng minh actual impact.

**Câu 10.** Vì sao strict numeric schema quan trọng cho `page.size`?

**Trả lời:** Boolean, decimal, string, huge exponent hoặc 0 có thể bị coercion thành giá trị ngoài policy, gây kết quả sai hoặc query/resource limit mở rộng.

**Câu 11.** Vì sao JSON Patch cần authorization riêng?

**Trả lời:** `op` và `path` là ngôn ngữ điều khiển mutation. Một patch syntactically valid vẫn có thể nhắm `role`, `tenantId` hoặc parent object chứa privileged fields.

**Câu 12.** Tại sao không serialize lại testcase duplicate JSON trước khi lưu?

**Trả lời:** Map serializer thường chỉ giữ một giá trị cho mỗi key; duplicate raw member names biến mất, làm mất nguyên nhân của parser differential.

**Câu 13.** Property-based testing có thể thay integration tests DB thật không?

**Trả lời:** Không. Unit/property tests kiểm schema/oracle tại service logic; cần integration tests với DB adapter, transactions, authorization và runtime thật để chứng minh side effects/query AST.

**Câu 14.** Vì sao “không có 500” chưa đủ để tuyên bố fuzzing đạt?

**Trả lời:** Server có thể trả 200 với quyền sai hoặc từ chối mọi input hợp lệ mà không crash. Cần positive tests và security invariants.

**Câu 15.** Điều gì cần có trong một bug reproduction?

**Trả lời:** Minimal testcase/raw bytes ở đúng representation, expected/observed security property, seed/index, parser/schema/runtime versions, target commit, trạng thái fixture và bằng chứng side effect đã giảm thiểu.

**Câu 16.** Khi một case khiến DB overload trong lab, nên làm gì?

**Trả lời:** Dừng/contain workload, kiểm giới hạn/cancellation, thu metadata cần thiết và giảm testcase trong disposable environment. Không tiếp tục retry nó trên shared DB hoặc production.

## 40. Ghi nhớ

**Nested JSON fuzzing** là kiểm thử có tổ chức những tài liệu JSON lồng nhau để tìm sai khác giữa **JSON parser → schema/DTO → authorization → query/object mapping → interpreter/output sink**. Nó giúp phát hiện nested NoSQL operators, privileged field injection, prototype pollution qua object merge, JSON Patch path abuse, parser differential, coercion và các lỗi resource limits—ngay cả khi đầu vào đã parse thành công.

**Quy trình bền vững:** xác định data contract và actor trust boundary → tạo corpus hợp lệ/ngoài hợp đồng với depth/width/byte budgets → dùng deterministic mutations và property-based generators → chạy trên target cô lập → đo **status, query AST, side effects, authz, memory/time và logging** bằng test oracle → thu nhỏ input và lưu reproduction đúng representation → sửa nguyên nhân bằng strict parsing/DTO, typed query builder, parameterization và authorization → thêm regression tests/CI coverage theo ranh giới.

Bài này áp dụng nguyên tắc cốt lõi của **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu chưa tin cậy không được tự trở thành cú pháp truy vấn, mã thực thi, lệnh hoặc nguồn quyền của hệ thống**. Fuzzing có giá trị nhất khi nó **chứng minh những bất biến đó luôn được giữ** trên nhiều hình dạng JSON khác nhau, thay vì chỉ đếm số payload đã gửi hoặc số lần server không crash.
