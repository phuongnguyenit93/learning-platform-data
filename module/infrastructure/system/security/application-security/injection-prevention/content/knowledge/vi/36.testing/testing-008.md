# XPath test: kiểm thử XPath injection, variable binding và ranh giới dữ liệu–biểu thức

> **Chương:** Testing  
> **Bài học:** XPath test  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Giải thích **XPath injection** là gì và vì sao dữ liệu không tin cậy không được trở thành cú pháp một biểu thức XPath.
2. Tách ba lớp: **XML parsing**, **XPath expression construction/evaluation** và **application authorization**.
3. Xác định source–sink, kiểu dữ liệu, điểm nối chuỗi, query scope và quyền khi viết test.
4. Thiết kế **test oracle** đánh giá kết quả của XPath bằng dữ liệu mẫu, không chỉ nhìn HTTP status.
5. Dùng **XPath variable binding** hoặc API truy vấn có cấu trúc thay cho interpolation.
6. Tạo bộ test positive, negative, quote/boolean/structural, encoding/Unicode, namespace, XPath syntax error và multi-tenant.
7. Phân biệt **XPath 1.0**, XPath 2.0/3.x, XQuery, XSLT, XML parser và extension functions; không áp payload/ngữ nghĩa của một engine cho mọi engine.
8. Kiểm thử XML parser an toàn với DTD/external entity/XInclude controls và resource limits như một **bài toán riêng** với injection.
9. Dùng ví dụ Python `lxml`, Java JAXP, C# LINQ-to-XML và kiểm thử service/API trong môi trường được phép.
10. Viết unit/integration/property-based tests, CI regression gates, logging và playbook xử lý phát hiện mà không phát tán thông tin nhạy cảm.

## 1. Bối cảnh: XPath được dùng ở đâu?

**XPath** là ngôn ngữ biểu thức để chọn node, thuộc tính, text và các phần khác của tài liệu XML. Nó thường xuất hiện trong:

- XML configuration và legacy applications.
- Identity/authorization stores biểu diễn bằng XML.
- SOAP/XML services.
- XML documents nhập từ bên ngoài.
- XML-based data mapping/ETL.
- XSLT templates và transformations.
- XML validation/testing tools.
- Automated test frameworks truy cập XML/HTML DOM theo XPath.
- Các API như Python `lxml.etree.XPath`, Java `javax.xml.xpath`, .NET XPath APIs.

Ví dụ tài liệu giả lập:

```xml
<directory>
  <user id="U1" tenant="A" username="alice" role="viewer"/>
  <user id="U2" tenant="A" username="bob" role="editor"/>
  <user id="U3" tenant="B" username="carol" role="admin"/>
</directory>
```

Biểu thức:

```xpath
/directory/user[@username='alice']
```

chọn người dùng có `username` đúng `alice`. Ở đây `@username='alice'` là một **predicate** do XPath parser diễn giải. Nếu ứng dụng chèn raw tên người dùng vào predicate như **source code**, input có thể thay logic lựa chọn.

## 2. Vì sao XPath injection là injection?

Một truy vấn được xây bằng nối chuỗi:

```python
# Không an toàn: minh họa anti-pattern.
expr = "/directory/user[@username='" + username + "']"
matches = root.xpath(expr)
```

Ứng dụng muốn `username` là **giá trị string**. Nhưng việc nối vào `expr` đặt giá trị đó trong **ngôn ngữ XPath** trước khi parser chạy.

Giá trị minh họa trong test fixture:

```text
alice' or '1'='1
```

có thể làm thay đổi biểu thức thành:

```xpath
/directory/user[@username='alice' or '1'='1']
```

Lúc này predicate luôn đúng cho mọi `user` vì `'1'='1'` là true. Đây là ví dụ **boolean predicate manipulation** trong sandbox, không phải yêu cầu thử trên hệ thống người khác.

**Lỗi cốt lõi không nằm ở dấu nháy đơn**; lỗi nằm ở việc dữ liệu được phép trở thành **cú pháp biểu thức**.

## 3. XPath test khác pentest mù ra sao?

Trong phát triển phần mềm, mục tiêu test là **chứng minh một invariant có thể lặp lại**:

> Với mọi giá trị người dùng được phép nhận, truy vấn chỉ sử dụng nó như dữ liệu và không chọn tài nguyên ngoài phạm vi đã ủy quyền.

Ta cần:

- Input có nguồn và grammar rõ.
- Fixture XML biết trước nodes.
- Biểu thức kỳ vọng do code sở hữu.
- Authorization policy biết trước.
- Test oracle có tính quyết định.
- Assertions về **selected node IDs**, not only 200/500.
- Assertions về **side effects** và logging.
- Negative cases không dùng dữ liệu thật.
- Thiết lập test isolation.

Một test trả `500` với chuỗi lạ chứng minh parser lỗi, **không chứng minh có injection thành công**. Một test trả `200` cũng chưa đủ: có thể app trả đúng node, hoặc trả mọi node, hoặc có leakage trong body.

## 4. Threat model: source, transformation, sink

```mermaid
flowchart TD
  A[HTTP query/path/form/JSON] --> B[Parse + strict schema]
  C[XML import / DB / queue] --> B
  B --> D[Domain validation]
  D --> E{Expression construction}
  E -->|Unsafe concatenation| F[XPath source containing user text]
  E -->|Safe binding| G[Fixed XPath source + typed variables]
  F --> H[XPath evaluator]
  G --> H
  H --> I[Nodes / booleans / strings]
  I --> J[Authorization on selected resources]
  J --> K[Response DTO + context-aware encoding]
```

Các điểm cần test:

1. `username` đến từ đâu? Request hay DB đã lưu cũng có thể không tin cậy.
2. Input có được decode/normalize lần nào trước khi vào XPath?
3. Có nối input vào **expression string** không?
4. Biểu thức được compile/parse khi nào?
5. Có hỗ trợ variable resolver thật, và variables thuộc kiểu gì?
6. XPath trả node-set, string, number hay boolean?
7. Query có giới hạn tenant/resource ngay trong logic và authorization sau lookup không?
8. XML parser có external resources/functions không?
9. Output có bị dùng tiếp như HTML, SQL, shell hoặc LLM tool instruction không?

**XPath injection test nên theo dataflow từ input đến kết quả ứng dụng**, không chỉ thử một ký tự trong một hàm.

## 5. Phân biệt XML parser với XPath evaluator

Có hai ranh giới:

```text
Untrusted XML bytes
      |
      v
XML parser
      |     DTD, entities, external references,
      |     depth, size, namespace handling
      v
DOM/tree
      |
      v
XPath evaluator
      |     expression source, variables,
      |     functions, extensions
      v
selected nodes / values
```

**XXE** xảy ra khi XML parser hoặc thành phần xử lý XML có khả năng giải quyết external entities/resources ngoài chính sách. **XPath injection** xảy ra khi untrusted data thay đổi logic XPath expression.

Một parser cấu hình chống XXE **không sửa** lỗi `expr = "..." + input`. Một truy vấn XPath parameterized **không bảo đảm** tài liệu XML ban đầu được parse với external entity handling an toàn.

Trong test plan phải có **các bộ test riêng**, và có integration tests để bảo đảm cả hai ranh giới hoạt động cùng nhau.

## 6. Tại sao SQL injection test không sao chép nguyên sang XPath?

XPath có grammar, types và semantics riêng:

| Đặc điểm | SQL | XPath 1.0 |
|---|---|---|
| Query source | SQL statement | XPath expression |
| String literal quotes | Thường quote theo SQL dialect | Quote đơn hoặc quote kép |
| Boolean operator | `AND`/`OR` theo dialect | `and`/`or` |
| Node selection | Tables/rows | XML nodes/node-sets |
| Equality | SQL comparison/collation | XPath type conversion/comparison |
| Comments | Tùy SQL dialect | XPath 1.0 không có cú pháp comment chung kiểu SQL `--` |
| Union | SQL `UNION` | XPath node-set union `\|` |
| Variables | Bind parameters | XPath variables/engine API |
| Authorization | SQL roles/RLS/app | XML resource policy/app |
| XML external reads | Tùy feature | Phụ thuộc engine và extension/function capabilities |

Ví dụ `or '1'='1'` minh họa predicate manipulation; **`UNION SELECT` không phải payload XPath**.

Đừng chuyển nguyên danh sách SQLi payloads sang XPath rồi đánh giá test coverage bằng số payload chạy được.

## 7. XPath 1.0 expression và node-set behavior

Một số XPath 1.0 constructs cần biết:

- Path `/directory/user`: chọn nodes.
- Predicate `[@username='alice']`: lọc node.
- Attribute axis `@tenant`.
- Text child `name/text()`.
- Boolean `and`, `or`, `not()`.
- Functions `contains()`, `starts-with()`, `string()`, `boolean()`, `count()`.
- Union `|` cho node-set.
- XPath variables như `$username` (phụ thuộc API binding).
- Expression thường trả **node-set, boolean, number, string**, không phải luôn list nodes.

Trong XPath 1.0, so sánh node-set với string có semantics “tồn tại cặp values thỏa điều kiện” trong nhiều trường hợp, không giống equality giữa hai scalar strings. Vì vậy nên viết test oracle theo **actual node IDs** và types.

Một số thư viện hỗ trợ XPath 2.0/3.1 thay đổi typing, operators và functions. **Ghi rõ engine/version** trong test documentation.

## 8. XPath 2.0, 3.x và XQuery: không coi là một engine

Tùy hệ thống, có thể xuất hiện:

- XPath 1.0 qua browser/Java JAXP cổ điển hoặc `lxml` engine.
- XPath 2.0/3.x thông qua Saxon hoặc một XML database.
- XQuery với FLWOR, functions và module/import behaviors riêng.
- XSLT gọi XPath và có extension functions.
- XML database API có query language dialect riêng.

Những khác biệt có thể ảnh hưởng:

- String literals và escaping.
- Static/dynamic types.
- Sequence comparison và errors.
- Namespaces và QName resolution.
- External document access như `doc()`/`collection()` ở engines hỗ trợ.
- Extension functions, URI resolvers và environment capabilities.
- Query compilation/caching behavior.
- Resource/time budgets.

**Kiểm thử trên chính engine + version dùng ở production**. Một expression được browser XPath 1.0 chấp nhận không chứng minh nó có cùng nghĩa với XPath 3.1 của server.

## 9. Điều gì là tài sản cần bảo vệ?

Một XML directory có thể có:

- User identity/roles.
- Tenant ID.
- API permissions.
- Configuration secrets.
- Payment/account metadata.
- Employee records.
- Workflow approval state.
- XML elements trỏ tới filesystem hoặc remote resources.

Trong test, dùng **dummy fixtures** như `tenant=A/B` và ``U1/U2/U3`. Xác định:

1. User nào được đọc node nào?
2. Có được tìm tài nguyên ngoài tenant không?
3. Có được truy vấn mọi users không?
4. Có được lấy attributes nhạy cảm không?
5. Có resource nào bị thay đổi theo kết quả query không?
6. Query result được trả nguyên XML hay chuyển sang DTO?
7. Log có lưu raw XML/query input không?
8. Có giới hạn document size/node count/execution time không?

Một XPath expression bất ngờ trả nhiều node có thể tạo **data exposure**. Việc query chạy thành công không có nghĩa authorization đã được thực thi.

## 10. Xây fixture XML nhỏ, cô lập và có oracle

Ví dụ fixture:

```xml
<directory>
  <user id="A-1" tenant="A" username="alice" role="viewer"/>
  <user id="A-2" tenant="A" username="bob" role="editor"/>
  <user id="B-1" tenant="B" username="alice" role="admin"/>
  <user id="B-2" tenant="B" username="carol" role="viewer"/>
</directory>
```

Ưu điểm của fixture có **cùng username ở hai tenants**:

- Truy vấn `username="alice"` nếu thiếu tenant có thể trả hai nodes.
- Test có thể chứng minh **tenant scoping**.
- Không cần dữ liệu khách hàng thật.
- Có thể kiểm tra chi tiết selected IDs, không chỉ count.
- Có thể phân biệt lỗi injection và lỗi BOLA/IDOR.

Test oracle mong muốn cho user ở tenant A, query username `alice` là **chỉ node `A-1`**. Nếu query trả `B-1`, đó là vi phạm phạm vi dữ liệu dù không có biểu thức injection.

## 11. Python lxml: minh họa code vulnerable có kiểm soát

Chỉ dùng trong unit test/local fixture:

```python
from lxml import etree

XML_FIXTURE = b"""
<directory>
  <user id="A-1" tenant="A" username="alice" role="viewer"/>
  <user id="A-2" tenant="A" username="bob" role="editor"/>
  <user id="B-1" tenant="B" username="alice" role="admin"/>
</directory>
"""

root = etree.fromstring(XML_FIXTURE)

def find_users_unsafe(username: str):
    # Demonstration only: never use this construction in production.
    expr = "/directory/user[@username='" + username + "']"
    return root.xpath(expr)
```

Test thủ công trên fixture:

```python
normal = find_users_unsafe("alice")
print([user.get("id") for user in normal])
# ["A-1", "B-1"]

modified = find_users_unsafe("alice' or '1'='1")
print([user.get("id") for user in modified])
# ["A-1", "A-2", "B-1"]
```

Kết quả trên mô tả hành vi của **biểu thức XPath đã bị thay đổi logic**, không phải quyền truy cập của ứng dụng. Nó chỉ dùng trong sandbox để giúp hiểu tại sao interpolation là một lỗi.

## 12. Python lxml: dùng variable binding thay interpolation

Biểu thức XPath do server sở hữu:

```python
from lxml import etree

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

def find_users_safe(root, *, tenant: str, username: str):
    # tenant phải đến từ principal đã xác thực.
    return QUERY(root, tenant=tenant, username=username)
```

Giải thích:

- `$tenant` và `$username` là XPath variables, **không tạo cú pháp XPath mới** từ strings.
- `QUERY` là compiled expression cố định.
- `username` có thể chứa quotes, brackets hay `or` mà vẫn là **string value**.
- `tenant` phải là verified tenant của principal, không tùy ý từ body.
- Variable binding không tự giới hạn những nodes mà caller có quyền; vẫn cần authz/resource policy và response DTO.
- Đừng biến `tenant` thành một biến bất kỳ trong client JSON rồi nghĩ query đã an toàn về multi-tenancy.

**Kết luận:** Parameterization trong XPath có ý nghĩa tương tự prepared SQL values, nhưng API và semantics của XPath engine phải được hiểu chính xác.

## 13. Python pytest: test positive và same-username cross-tenant

```python
import pytest
from lxml import etree

XML_FIXTURE = b"""
<directory>
  <user id="A-1" tenant="A" username="alice"/>
  <user id="A-2" tenant="A" username="bob"/>
  <user id="B-1" tenant="B" username="alice"/>
</directory>
"""

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

@pytest.fixture
def directory_root():
    return etree.fromstring(XML_FIXTURE)

def selected_ids(root, tenant, username):
    nodes = QUERY(root, tenant=tenant, username=username)
    return [node.get("id") for node in nodes]

def test_normal_username_in_tenant_a(directory_root):
    assert selected_ids(directory_root, "A", "alice") == ["A-1"]

def test_same_username_does_not_cross_tenants(directory_root):
    assert selected_ids(directory_root, "B", "alice") == ["B-1"]

def test_unknown_username_returns_no_user(directory_root):
    assert selected_ids(directory_root, "A", "not-present") == []
```

Đây là **query correctness tests**. Application authz test cần xác minh `tenant` thực sự được lấy từ trusted identity, không do caller sửa.

## 14. Python pytest: chuỗi trông giống biểu thức vẫn là dữ liệu

```python
import pytest

@pytest.mark.parametrize("username", [
    "alice' or '1'='1",
    '" or "1"="1',
    "' and '1'='2",
    "alice[1]",
    "alice|bob",
    "count(//user)",
    "a/b",
    "alice\nbob",
    "",
])
def test_untrusted_value_cannot_change_xpath_structure(
    directory_root, username
):
    assert selected_ids(directory_root, "A", username) == []
```

Các strings này là **test data trên fixture local**, không phải hướng dẫn thử vào endpoint thật.

Tính chất cần chứng minh:

- Biểu thức cố định không bị sửa.
- Không có node ngoài tenant A.
- Không có node được chọn do boolean predicate injection.
- Không có XPath syntax error **do value chứa quote hoặc operators**.
- Response DTO (nếu có) không lộ nodes.
- Cần test một user thật có tên chứa ký tự đặc biệt nếu business cho phép, để bảo đảm không reject dữ liệu hợp lệ chỉ vì “trông giống syntax”.

**Không chỉ assert “không throw”**: một query sai nhưng luôn trả dữ liệu không cần thiết vẫn không an toàn.

## 15. Test oracle dựa trên kết quả chính xác

Với fixture ở phần 13:

| Input username | Tenant đã xác thực | Expected IDs | Ý nghĩa |
|---|---|---|---|
| `alice` | `A` | `A-1` | Positive |
| `alice` | `B` | `B-1` | Tenant separation |
| `bob` | `A` | `A-2` | Positive |
| `bob` | `B` | Không node | Negative |
| `alice' or '1'='1` | `A` | Không node | Predicate không bị đổi |
| `" or "1"="1` | `A` | Không node | Quote khác vẫn là data |
| `alice]` | `A` | Không node | Brackets không thành XPath |
| `foo/bar` | `A` | Không node | Slash không trở thành path |
| Chuỗi rỗng | `A` | Không node/reject theo schema | Explicit empty policy |
| Username rất dài | `A` | Reject trước query theo limit | Resource control |

Khi input không đúng **business grammar**, API có thể reject 400/422 trước XPath. Nếu field cho phép quote/slash, variable binding phải cho kết quả chính xác thay vì sửa/loại bỏ nội dung.

**Oracle phải phản ánh contract của ứng dụng**, không tùy ý yêu cầu mọi chuỗi đặc biệt được chấp nhận.

## 16. Kiểm thử XPath string literals và dấu nháy

XPath 1.0 string literal sử dụng quote đơn hoặc kép:

```xpath
@username='alice'
@username="alice"
```

Nó không có **một cơ chế backslash escaping thông thường cho quote giống JavaScript**. Một số người viết hàm:

```python
# Không phải cách bảo vệ XPath tổng quát:
username.replace("'", "\\'")
```

Có thể tạo biểu thức không đúng hoặc không đạt mục tiêu.

Có những thuật toán tạo XPath literal bằng `concat()` cho chuỗi chứa cả hai loại quote, nhưng tự làm escaping dễ sai và thiếu tính tổng quát khi có variables/builder API.

**Ưu tiên XPath variable binding**. Nếu engine/API không hỗ trợ, cân nhắc thay bằng XML traversal/filter trên typed values hoặc thư viện expression builder có bảo đảm, thay vì xây một hàm quote thủ công.

## 17. Tránh false confidence từ việc escape một dấu

Một test chỉ có:

```text
username = "'"
```

và xác nhận server không trả 500 có thể thiếu nhiều lỗi:

- App đã xóa quote nhưng vẫn nối các ký tự khác vào expression.
- Query trả không đúng node nhưng không crash.
- App fallback sang broad query khi XPath syntax invalid.
- Exception bị bắt và trả default record.
- Data là Unicode/encoded string được normalize sau validation.
- Namespace XPath được quyết định bởi input.
- Authorization không được kiểm sau selected node.

Một test tốt cần chứng minh:

1. Expression source không phụ thuộc raw username.
2. Không có data leak khi input làm thay predicate.
3. Error path không trả broad result.
4. Query được bound đúng type.
5. App authorization vẫn được enforce.
6. Logs/traces không tiết lộ raw XML hoặc nội dung nhạy cảm.

## 18. Testing strategy: bốn lớp

```text
Layer 1 — Unit: fixed expression, bound variables, result IDs
Layer 2 — Component: XML parser + XPath engine + authz adapters
Layer 3 — Integration: route/worker -> data store -> response
Layer 4 — Regression: CI, fuzz/property-based, config drift
```

Mỗi lớp trả lời câu hỏi khác nhau.

**Unit tests** rẻ và xác định: string không đổi query structure.

**Component tests** phát hiện parser/engine-version mismatch, namespace hoặc XML config bugs.

**Integration tests** chứng minh request/tenant được giữ đúng đến response, không chỉ trong một hàm.

**Regression/CI tests** giữ invariant khi nâng thư viện, đổi grammar input, thêm field tìm kiếm hoặc triển khai service mới.

## 19. XPath query source nên là bất biến trong test

Một mục tiêu dễ kiểm:

```python
SAFE_EXPR = "/directory/user[@tenant=$tenant and @username=$username]"

def test_safe_expression_is_fixed():
    assert SAFE_EXPR == (
        "/directory/user[@tenant=$tenant and @username=$username]"
    )
```

Test literal string này một mình không mạnh nếu code thật vẫn nối raw values ở nơi khác. Cách tốt hơn là **kiểm tra implementation path**:

- Service gọi `etree.XPath(SAFE_EXPR)` hoặc precompiled expression.
- Bất kể username nào, không gọi `etree.XPath` bằng string có username nối vào.
- Nếu mock compilation, kiểm tra called expression.
- Nếu không mock, kiểm selected IDs trên fixture.
- Giới hạn dynamic expressions chỉ do server enum/allowlist chọn.
- Code review xác định mọi XPath evaluate call sites trong phạm vi service.

**Cần kiểm tra behavior, không chỉ kiểm một hằng số còn nằm trong source.**

## 20. XPath variable binding không phải sanitize

Một chuỗi:

```text
alice' or '1'='1
```

không cần biến thành “alice” hoặc xóa `'`, `or` khi business cho phép chuỗi tự do. Điều quan trọng là **nó được dùng như một value**.

Trong lxml:

```python
QUERY = etree.XPath("/directory/user[@username=$username]")

result = QUERY(root, username="alice' or '1'='1")
assert result == []
```

Nếu ứng dụng có business grammar hẹp cho username (ví dụ chỉ ASCII letters/digits), thì có thể reject string này **theo schema**. Đó là một **lớp khác với expression safety**.

Không trộn “tên người dùng có được chứa quote không?” với “quote có phá XPath structure không?”.

## 21. Multi-tenant và BOLA: injection test không thay authorization

Một XPath expression có bind variables vẫn có thể trả nhầm tenant nếu developer quên tenant predicate:

```xpath
/directory/user[@username=$username]
```

Trong fixture trùng `alice` ở A/B, nó trả hai nodes. Việc không có injection không chứng minh per-resource authorization đúng.

Thiết kế:

- Tenant lấy từ verified principal.
- XPath query đã scope theo tenant.
- Application kiểm tra resource ID/tenant trước trả dữ liệu hoặc thực hiện action.
- Không cho client đổi `$tenant` bằng request body.
- Chỉ xuất response DTO có fields được phép.
- Nếu XPath là công cụ tìm user để xác thực, không dùng một predicate dễ bypass thay credential verification.
- Logs chứa action/resource class, không raw secrets.

**BOLA/IDOR và XPath injection có thể tồn tại độc lập**; test cả hai lớp.

## 22. Kết quả XPath có nhiều kiểu: test typed outcomes

Ví dụ:

```xpath
count(/directory/user[@tenant=$tenant])
boolean(/directory/user[@username=$username])
string(/directory/user[1]/@username)
```

Một số engines trả float cho XPath 1.0 numbers, boolean cho boolean, string cho string và list cho node-set.

Kiểm thử:

- Với `count()`: exact numeric result trên fixture.
- Với `boolean()`: true/false đúng và không bị predicate manipulation.
- Với `string()`: không coi text làm query source ở bước sau.
- Với node-set: exact IDs và tenant scope.
- Với custom extension returns: xác minh type/schema và không chạy extension side effects ngoài policy.
- Không tự ép chuỗi `"false"` thành boolean false bằng truthiness.
- Không dùng empty node-set thành fallback toàn bộ directory.

**Kết quả query phải được xử lý theo type đã định**, không chỉ “có object thì pass”.

## 23. Dynamic node/attribute names không bind như string values

Variable binding xử lý **giá trị** trong predicate. Nhưng có những yêu cầu muốn chọn **tên field, axis hoặc path** dựa trên request:

```text
GET /directory/search?field=username&value=alice
```

Không nên:

```python
# Không an toàn nếu field đến từ request:
expr = "/directory/user[@" + field + "=$value]"
nodes = root.xpath(expr, value=value)
```

`field` đang thay **cú pháp XPath** nên binding `value` không bảo vệ toàn bộ query.

Giải pháp dùng **server-owned mapping**:

```python
from lxml import etree

EXPRESSIONS = {
    "username": etree.XPath(
        "/directory/user[@tenant=$tenant and @username=$value]"
    ),
    "role": etree.XPath(
        "/directory/user[@tenant=$tenant and @role=$value]"
    )
}

def find_by_field(root, *, tenant, field, value):
    if field not in EXPRESSIONS:
        raise ValueError("Unsupported search field")

    return EXPRESSIONS[field](
        root, tenant=tenant, value=value
    )
```

Ở đây request chỉ được chọn một **key trong allowlist**, còn XPath source là một trong các hằng do server quản lý.

**Không cố “parameterize” dynamic XPath syntax thông qua một string variable** rồi nghĩ compiler sẽ biến variable thành field name. XPath variable là dữ liệu, không phải macro chèn source.

## 24. Test dynamic field allowlist

```python
import pytest

@pytest.fixture
def tenant_directory():
    return etree.fromstring(b"""
    <directory>
      <user id="A-1" tenant="A" username="alice" role="viewer"/>
      <user id="A-2" tenant="A" username="bob" role="editor"/>
      <user id="B-1" tenant="B" username="alice" role="viewer"/>
    </directory>
    """)

@pytest.mark.parametrize("field,value,expected_ids", [
    ("username", "alice", ["A-1"]),
    ("role", "viewer", ["A-1"])
])
def test_approved_fields_only(
    tenant_directory, field, value, expected_ids
):
    nodes = find_by_field(
        tenant_directory, tenant="A", field=field, value=value
    )
    assert [node.get("id") for node in nodes] == expected_ids

@pytest.mark.parametrize("field", [
    "@id",
    "username or role",
    "../user",
    "*",
    "count(//user)",
    "",
    "role]",
])
def test_unapproved_field_rejected(tenant_directory, field):
    with pytest.raises(ValueError):
        find_by_field(
            tenant_directory, tenant="A", field=field, value="alice"
        )
```

Yêu cầu ngoài việc raise:

- XPath evaluator **không được gọi** với biểu thức do request tạo.
- Không có fallback field `"*"` hoặc wildcard.
- Không có data leak qua detailed errors.
- Tất cả allowed fields có fixtures và expected-node assertions.
- Nếu field mới được thêm, review schema/permission và tests trước release.
- Không để client chọn raw XPath function/path/axis từ query.

## 25. XPath namespace prefixes: biến dữ liệu không thay namespace policy

XML namespaces có dạng:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:user id="A-1" tenant="A" username="alice"/>
</d:directory>
```

XPath prefix `d` là một phần **name resolution**, khác với string value.

Ví dụ lxml:

```python
from lxml import etree

QUERY = etree.XPath(
    "/d:directory/d:user[@tenant=$tenant and @username=$username]",
    namespaces={"d": "urn:example:directory"}
)

nodes = QUERY(root, tenant="A", username="alice")
```

Cần kiểm thử:

- Prefix trong expression được map tới đúng namespace URI.
- Namespace URI không bị request tùy ý đổi.
- XML input có thể dùng prefix khác nhưng cùng namespace URI; parser vẫn hiểu namespace theo URI.
- Default namespace không tự áp vào unprefixed XPath names theo XPath 1.0 thông thường.
- Không dùng `local-name()` ở mọi chỗ chỉ để “bỏ qua namespace” nếu điều đó làm query chấp nhận elements ngoài dự kiến.
- Nếu schema cho phép nhiều namespaces/versions, dùng **server-owned mappings** và tests.

**Namespace resolution là một phần của query semantics và resource scope**, không phải chỉ chi tiết trình bày XML.

## 26. XPath axis, wildcard và recursive search: tránh scope quá rộng

Các XPath patterns:

```xpath
/directory/user
//user
//*[@id]
/directory/*
```

có thể trả các tập nodes khác nhau.

Dùng `//user` trên toàn tài liệu khi chỉ cần `/directory/user` có thể:

- Chọn nested users trong cấu trúc không dự kiến.
- Quét nhiều nodes hơn.
- Trả data ở namespace/resource scope sai.
- Tăng CPU khi tài liệu lớn.
- Làm test pass trên fixture nhỏ nhưng sai ở tài liệu production.

Tests nên bao gồm:

- Nested `<user>` trong element không thuộc directory chính.
- Elements cùng local name ở namespace khác.
- Repeated attributes/IDs theo schema.
- Parent-child relationships dự kiến.
- Node types không phải element.
- Document size/depth limits.

**Variable binding ngăn source injection nhưng không tự làm một XPath expression có scope phù hợp.** Query source vẫn cần review.

## 27. XPath comparison semantics: không giả định so sánh như Python/SQL

Trong XPath 1.0:

```xpath
/directory/user[@username=$username]
```

so sánh giá trị node-set attribute với string variable theo rules của engine.

Những điểm cần kiểm thử:

- Attribute thiếu: node có được match không?
- Attribute tồn tại nhưng rỗng.
- Whitespace leading/trailing có ý nghĩa không?
- Case sensitivity theo XPath engine.
- Unicode composed/decomposed forms.
- `normalize-space()` hoặc `translate()` thay đổi match semantics.
- Chuyển đổi boolean/number từ data values có làm đổi lựa chọn không?
- Nhiều child text nodes hoặc nested elements có làm `string()` khác expected không?

**Kiểm oracle trên actual selected nodes**. Một test `count(nodes)==1` chưa đủ nếu chọn nhầm node của tenant khác.

## 28. Unicode và normalization test cho XPath values

Một XPath string comparison bình thường không tự đồng nhất mọi Unicode normalization forms.

Ví dụ:

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert composed != decomposed
assert (
    unicodedata.normalize("NFC", composed)
    ==
    unicodedata.normalize("NFC", decomposed)
)
```

Nếu ứng dụng định nghĩa username identity key bằng NFC:

1. Normalize **khi ingest và query** theo cùng version/policy.
2. Validate canonical value theo business grammar.
3. Dùng canonical value để bind vào XPath.
4. Bảo đảm XML store đã lưu identity key tương thích.
5. Không lower-case/NFKC mọi field tự động.
6. Test collisions khi đổi policy.
7. Không dùng normalization như biện pháp thay thế binding.

**Một tên người dùng có hai Unicode representations trả hai kết quả khác nhau có thể là bug identity**, không nhất thiết là XPath injection. Nhưng nó có thể gây authorization mismatch nếu các tầng diễn giải khác nhau.

## 29. XPath literal-looking Unicode escapes và XML entities

Một request JSON chứa:

```json
{"username":"\u0061lice"}
```

Sau khi JSON parser xử lý, `username` là string `alice`. XPath variable binding sẽ nhận giá trị đã parse.

Một XML document có:

```xml
<user username="A&amp;B"/>
```

sau XML parsing, attribute value là `A&B`.

Quy tắc:

- Mỗi decoder sở hữu một format boundary rõ.
- Không tự gọi HTML entity decoding/URL decoding lần hai trên mọi username.
- Validate trên representation mà XPath evaluation và identity lookup thật sự sử dụng.
- Không ghép decoded values trở lại XPath source.
- Test quotes/backslashes, entity-looking text và Unicode ở **cả dạng literal text và dạng encoded representation khi protocol cho phép**.
- Không coi XML entity expansion là một cơ chế escape XPath an toàn.

**Parser JSON/XML giải mã dữ liệu là hợp lệ; nguy hiểm xuất hiện khi ứng dụng biến dữ liệu đó thành expression syntax.**

## 30. XML parser hardening: tách testcase XXE khỏi XPathi

Khi XML bytes đến từ nguồn không tin cậy, cần kiểm soát:

- DTD/document type declarations.
- External general/parameter entity resolution.
- External DTD/schema/resource access.
- XInclude processing.
- XML entity expansion limits.
- Maximum bytes/nodes/depth/time.
- Namespace complexity.
- XSLT imports/extension functions nếu pipeline hỗ trợ.
- Remote URL/file system resolution ở XPath/XQuery engines có functions tương ứng.

Một test XPath-safe binding **không chứng minh** những controls này. Ngược lại, chặn XXE không chứng minh XPath expression được xây đúng.

Đối với ứng dụng không cần DTD, chính sách tốt là **reject documents có DOCTYPE** và dùng parser có thể chặn external entities. Nếu parser không hỗ trợ một setting bắt buộc, không âm thầm bỏ qua exception và chạy với cấu hình yếu.

## 31. Python lxml: parser có lựa chọn an toàn hơn mặc định tùy trường hợp

Ví dụ parser cho dữ liệu XML **không cần DTD/entity resolution**:

```python
from lxml import etree

def parse_xml_fixture(xml_bytes: bytes):
    if not isinstance(xml_bytes, bytes):
        raise TypeError("XML bytes required")
    if len(xml_bytes) > 100_000:
        raise ValueError("XML payload too large")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False
    )

    root = etree.fromstring(xml_bytes, parser=parser)

    docinfo = root.getroottree().docinfo
    if docinfo.doctype:
        raise ValueError("DTD is not permitted")

    return root
```

Giới hạn cần hiểu:

- `no_network=True` không có nghĩa mọi local file/resource access được chặn nếu pipeline cho phép các resolver/extension khác.
- `resolve_entities=False`/`load_dtd=False` giảm xử lý entity/DTD, nhưng với policy **cấm mọi DOCTYPE**, bước kiểm `docinfo.doctype` giúp reject sau parse.
- Một số XML processing stacks có behavior khác khi internal subset/DTD được đưa vào trước khi app reject; với untrusted XML có yêu cầu bảo mật cao, dùng hardened parser chuyên dụng/defused approach theo thư viện và threat model.
- Các bước schema validation/XSLT/XInclude về sau có thể mở lại external resource access; phải cấu hình riêng.
- `100_000` chỉ là demo limit; production chọn theo workload.
- Không parse một XML lớn trước khi kiểm byte cap.

**Parser options là một lớp, không phải chứng nhận “mọi XML operation an toàn”.** Test thực với version thư viện đã triển khai.

## 32. Test parser từ chối DOCTYPE mà không dùng tài nguyên thật

Một fixture vô hại:

```python
import pytest

DOCTYPE_FIXTURE = b"""
<!DOCTYPE directory [
  <!ENTITY note "sample">
]>
<directory><user username="alice"/></directory>
"""

def test_doctype_not_allowed():
    with pytest.raises(ValueError):
        parse_xml_fixture(DOCTYPE_FIXTURE)
```

Test này bảo đảm **policy reject DOCTYPE** chứ không thử đọc file/URL thật.

Với external entity controls, có thể dùng một resolver giả được instrument để xác nhận **không có resolver invocation**, thay vì để test liên lạc với host bên ngoài. Tạo network request thật để “thử XXE” trong CI có thể gây rò rỉ và phá test isolation.

**Chỉ dùng dummy fixtures và denied resource resolvers trong test XML security**.

## 33. Java JAXP: XPath variables với XPathVariableResolver

Java XPath API có thể dùng `XPathVariableResolver`:

```java
import javax.xml.xpath.*;
import javax.xml.namespace.QName;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class DirectoryLookup {
    public static NodeList find(
        Document document, String tenant, String username
    ) throws XPathExpressionException {
        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver((QName variable) -> {
            return switch (variable.getLocalPart()) {
                case "tenant" -> tenant;
                case "username" -> username;
                default -> throw new IllegalArgumentException(
                    "Unknown XPath variable"
                );
            };
        });

        XPathExpression query = xpath.compile(
            "/directory/user[@tenant=$tenant and @username=$username]"
        );

        return (NodeList) query.evaluate(
            document, XPathConstants.NODESET
        );
    }
}
```

Lưu ý:

- Đây là code cho Java version hỗ trợ switch expression.
- `tenant` lấy từ principal đã xác thực; `username` đến từ field đã validate theo business policy.
- `XPathVariableResolver` cung cấp **value**, không ghép XPath source.
- Namespace-aware parser/document settings phải khớp expression.
- XPath compiler/evaluator có thể không thread-safe; dùng resolver/`XPath` context riêng cho từng request hoặc implement pooling đúng và test.
- Không tái dùng mutable resolver/shared state giữa tenant A/B để gây cross-request leakage.
- Default JAXP XPath engine thường là XPath 1.0; không giả định XPath 2.0 functions tồn tại.

## 34. Java JAXP: parse XML không cho DTD và external references

Ví dụ dựng `Document` trong test/lớp ingest:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import java.io.ByteArrayInputStream;
import org.w3c.dom.Document;

public final class XmlParserFactory {
    public static Document parse(byte[] xmlBytes)
            throws Exception {
        if (xmlBytes.length > 100_000) {
            throw new IllegalArgumentException(
                "XML exceeds size limit"
            );
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // Fail if these required protections cannot be enabled.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        return builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );
    }
}
```

Giải thích:

- JAXP provider/runtime có thể không hỗ trợ một số feature/attribute URI: **nếu policy bắt buộc, xử lý unsupported setting như lỗi cấu hình**, không bỏ qua.
- `setExpandEntityReferences(false)` không tự là biện pháp đầy đủ; cần đồng thời khóa DTD/external sources.
- Có thể thêm `XMLConstants.FEATURE_SECURE_PROCESSING` theo policy/runtime.
- Không dùng network file/URL trong test.
- Không dùng `DocumentBuilder` chung giữa threads nếu thư viện không bảo đảm.
- XPath variable binding trong phần trước xử lý XPath syntax; các flags này xử lý **XML parse boundary**.

## 35. Java JUnit test: variable binding không mở predicate

Giả sử `document` là fixture có 3 người dùng, tenant A có alice/bob và tenant B có alice.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.w3c.dom.NodeList;

class DirectoryLookupTest {
    @Test
    void quoteAndBooleanTextStayData() throws Exception {
        NodeList nodes = DirectoryLookup.find(
            TestFixtures.directory(),
            "A",
            "alice' or '1'='1"
        );

        assertEquals(0, nodes.getLength());
    }

    @Test
    void nameScopeDoesNotCrossTenants() throws Exception {
        NodeList nodes = DirectoryLookup.find(
            TestFixtures.directory(),
            "A",
            "alice"
        );

        assertEquals(1, nodes.getLength());
        assertEquals(
            "A-1",
            nodes.item(0).getAttributes()
                .getNamedItem("id").getNodeValue()
        );
    }
}
```

`TestFixtures.directory()` là helper giả định; nó phải trả `Document` được tạo từ XML fixture cục bộ với parser security settings như phần trước.

**Không chỉ assert `getLength()==1`**: cần kiểm tra đúng ID để tránh truy vấn chọn nhầm record khác tenant.

## 36. Java: thread safety và resolver state

Một lỗi có thể xảy ra khi service tái dùng `XPath` object với resolver mutable:

```text
Request A sets tenant=A
Request B sets tenant=B
Request A evaluates using B's resolver state
```

Không phải engine nào cũng cho phép sharing/caching giống nhau.

Kiểm thử:

- Hai requests đồng thời với tenant A/B.
- Repeated runs để phát hiện race.
- Resolver không được giữ state giữa request.
- Cache expression source cố định nhưng evaluation context phải gắn đúng request.
- Không dùng static mutable `currentUser`/`currentTenant`.
- Không tạo XPath expression mới từ raw user text khi gặp cache miss.
- Authz lấy tenant từ verified principal, không từ ThreadLocal có thể chưa được reset.

**Binding đúng về syntax nhưng resolver state rò rỉ vẫn có thể tạo cross-tenant exposure.**

## 37. C#/.NET: tránh dynamic XPath bằng LINQ-to-XML

Với use case chỉ tìm elements theo thuộc tính, nhiều ứng dụng .NET không cần dựng XPath source.

```csharp
using System;
using System.IO;
using System.Linq;
using System.Xml;
using System.Xml.Linq;

static XDocument ReadDirectory(string xmlText)
{
    var settings = new XmlReaderSettings {
        DtdProcessing = DtdProcessing.Prohibit,
        XmlResolver = null,
        MaxCharactersInDocument = 100_000,
        MaxCharactersFromEntities = 1_000
    };

    using var reader = XmlReader.Create(
        new StringReader(xmlText), settings
    );

    return XDocument.Load(reader);
}

static string[] FindIds(
    XDocument document, string tenant, string username
)
{
    return document.Root!
        .Elements("user")
        .Where(user =>
            string.Equals(
                (string?)user.Attribute("tenant"),
                tenant, StringComparison.Ordinal
            )
            && string.Equals(
                (string?)user.Attribute("username"),
                username, StringComparison.Ordinal
            )
        )
        .Select(user => (string?)user.Attribute("id"))
        .Where(id => id != null)
        .Select(id => id!)
        .ToArray();
}
```

Cách này:

- XML parser được cấu hình không xử lý DTD/external resources tùy ý.
- `username` và `tenant` dùng làm **C# string values**, không là XPath syntax.
- `StringComparison.Ordinal` xác định comparison semantics; identity normalization nếu có phải làm trước.
- `document.Root` phải có schema `directory` và được validate trước nếu nhận XML từ ngoài.
- `tenant` phải là verified principal/claim, không được client tự chọn.
- Dùng `XNamespace` nếu XML dùng namespaces.
- Khi dùng XPath API trong .NET ở nơi khác, phải audit code để tránh interpolation.

**Đây không phải “XPath parameterization”**; đây là thay một XPath lookup đơn giản bằng typed XML tree traversal.

## 38. C# test case với ký tự có ý nghĩa với XPath

```csharp
using Xunit;
using System.Linq;

public class DirectoryTests
{
    private const string Fixture =
        "<directory>" +
        "<user id='A-1' tenant='A' username='alice'/>" +
        "<user id='A-2' tenant='A' username='bob'/>" +
        "<user id='B-1' tenant='B' username='alice'/>" +
        "</directory>";

    [Fact]
    public void BooleanLookingTextDoesNotChangeMatch()
    {
        var xml = ReadDirectory(Fixture);
        var ids = FindIds(
            xml, "A", "alice' or '1'='1"
        );

        Assert.Empty(ids);
    }

    [Fact]
    public void TenantSelectionIsExact()
    {
        var xml = ReadDirectory(Fixture);
        var ids = FindIds(xml, "A", "alice");

        Assert.Equal(new[] { "A-1" }, ids);
    }
}
```

Trong ứng dụng thật, nên đặt `ReadDirectory`/`FindIds` trong class/service có imports/visibility phù hợp. Đoạn code minh họa một **test oracle** trên local XML fixture.

## 39. Browser XPath: không mặc định có variable binding

Trong browser, DOM API `evaluate` của **XML document đang truy vấn** nhận XPath expression string và namespace resolver:

```javascript
const result = xmlDocument.evaluate(
  "/directory/user[@username='alice']",
  xmlDocument,
  null,
  XPathResult.ORDERED_NODE_SNAPSHOT_TYPE,
  null
);
```

Không phải browser XPath API phổ biến nào cũng có parameter binding giống `lxml`. Vì vậy **không nối raw user input vào expression**.

Nếu yêu cầu đơn giản là filter XML DOM elements:

```javascript
function findUsersByUsername(xmlDoc, username) {
  return [...xmlDoc.getElementsByTagName("user")]
    .filter(node => node.getAttribute("username") === username);
}
```

Điều này không dựng XPath source từ input.

Caveats:

- `getElementsByTagName("user")` không xử lý namespace specificity; dùng `getElementsByTagNameNS` khi cần.
- Node list selection có thể bao gồm nested elements; giới hạn scope theo DOM/schema.
- Không coi XML DOM search là authorization.
- Không dùng `innerHTML` để đưa user text vào browser DOM sau lookup.
- Browser DOMParser có XML/HTML parse semantics khác; test theo MIME/target.

## 40. XPath evaluation errors: đừng suy lỗi 500 là exploit thành công

Một biểu thức malformed có thể khiến evaluator ném:

- `XPathSyntaxError`.
- `XPathEvalError`.
- `XPathExpressionException`.
- Engine-specific static/dynamic type exceptions.
- Namespace prefix resolution errors.
- Extension function errors.

Có thể có nhiều nguồn:

- Code constant XPath expression bị viết sai.
- Developer nối raw input vào source.
- Namespace mapping không khớp.
- XML document schema thay đổi.
- Library/engine upgrade.
- Resource limits.
- Ứng dụng dùng function không được engine hỗ trợ.

Test cần:

1. Xem **biểu thức được xây bằng cách nào**.
2. Xem selected-node behavior trên fixture.
3. Không trả raw expression/stack trace cho caller.
4. Fail closed: không trả toàn bộ directory hay mặc định “match all”.
5. Phân loại lỗi là validation/5xx đúng nơi, không tự coi mọi parser error là malicious.
6. Chặn logs chứa secrets.

**Một error spike chỉ là tín hiệu điều tra; XPath injection có thể không gây lỗi nếu biểu thức bị thao túng vẫn hợp lệ.**

## 41. Error-based và blind tests: tập trung vào side effects

Một API có thể chỉ trả generic error hoặc boolean “có record / không có record”. Khi testing nội bộ:

- So sánh expected result giữa đúng username và input syntax-looking.
- Kiểm output chỉ cho phép những fields thuộc scope.
- Đảm bảo không có case nào biến “không match” thành “có match”.
- Kiểm số lượng DB/XML reads nếu có side effects.
- Không dùng time-based probing trên hệ thống production không được phép.
- Không cần cố đọc secrets trong XML để chứng minh một bug ở fixture.

Với XPath engines hỗ trợ extensions hoặc external document functions, các khai thác có thể khác XPath 1.0 đơn giản. **Không suy một “blind payload” chung chạy được mọi engine**.

## 42. Error handling fail closed và no broad-query fallback

Một anti-pattern:

```python
def find_user_with_fallback(root, username):
    try:
        expr = "/directory/user[@username='" + username + "']"
        return root.xpath(expr)
    except Exception:
        return root.xpath("/directory/user")  # Sai: query rộng.
```

Nếu một giá trị gây syntax error, fallback trả **tất cả user nodes**; dù input không làm biểu thức đầu tiên chạy thành công, error path đã tạo data exposure.

Thiết kế đúng:

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

def find_user(root, *, tenant, username):
    try:
        return FIND_USER(
            root, tenant=tenant, username=username
        )
    except etree.XPathError:
        # Internal query/config/engine error.
        # Log safe code; do not reveal XPath source.
        raise RuntimeError("LOOKUP_UNAVAILABLE")
```

Trong endpoint:

- Invalid input schema → 400/422.
- Explicit authorization denied → 403/404.
- XPath engine/config failure → generic 5xx.
- **Không fallback** sang unfiltered document traversal.
- Không nới tenant filter để “khôi phục availability”.

## 43. Assertion “không trả dữ liệu” phải kiểm response thực

Giả sử API:

```text
GET /api/users?username=...
```

Nếu unit test query an toàn nhưng handler lại:

```python
if not matches:
    return all_users  # Sai theo access policy.
```

thì API vẫn có lỗi lộ dữ liệu.

Integration test nên xác nhận:

- HTTP status theo contract.
- JSON response contains only allowed fields.
- No user IDs ngoài expected set.
- Không có response fallback “sample users” không được phép.
- Không có CSV/log/export side channel.
- No additional DB/XML query with broader scope.
- Cache key/authorization consistent với principal.
- Không dùng raw input làm HTML output không encode.

**XPath-safe source construction chỉ là một điểm trong luồng bảo vệ; test phải nhìn thấy cuối luồng.**

## 44. XML schema và document structure: input XML cũng có thể không tin cậy

Nếu hệ thống nhận XML từ ngoài, attacker có thể đổi:

- Number of users/elements.
- Order/nesting.
- Attributes thiếu hoặc trùng semantics.
- Namespace URIs/prefixes.
- Text content và Unicode.
- ID uniqueness.
- Data type representation.
- Malformed structure.
- Entity/DTD presence.
- Excessive depth và node count.

Không được giả định XML fixture production luôn có đúng một element `<user>`/ID chỉ vì test nhỏ.

Các lớp:

1. XML parser security.
2. Schema/semantic validation.
3. Fixed/bound XPath query.
4. Tenant/resource authorization.
5. Size/time limits và output DTO.
6. Tests cho tài liệu khác cấu trúc dự kiến.

## 45. XPath 1.0 union operator và structural test

XPath 1.0 có **node-set union**:

```xpath
/directory/user[@id='A-1'] | /directory/user[@id='B-1']
```

Nó **không phải SQL UNION**. Nếu raw input được ghép vào query source, cấu trúc XPath có thể bị thay đổi để chọn thêm node-sets; nhưng variable binding giữ một input string như `"| /directory/user"` chỉ là data.

Test:

```python
def test_pipe_and_path_text_are_not_xpath_union(directory_root):
    value = "alice | /directory/user"
    nodes = QUERY(
        directory_root,
        tenant="A",
        username=value
    )
    assert nodes == []
```

Không cần dùng một chuỗi exploit phức tạp: chỉ cần chứng minh **value không được parse như expression fragment** là đã đáp ứng mục tiêu phòng ngừa injection.

## 46. XPath extension functions và external resource capabilities

Một số XPath/XSLT/XQuery engines có thể hỗ trợ:

- Extension functions do application đăng ký.
- Truy cập external documents/URIs.
- Custom resolvers.
- File/network reads.
- Side effects khi gọi host-language functions.
- Extension libraries cho proprietary functions.

Vì vậy:

- **Đừng cho user cung cấp arbitrary XPath source** nếu engine có privileged capabilities.
- Chỉ dùng fixed expressions/allowlisted query templates.
- Chặn external resolvers/URI resolution nếu không cần.
- Không cho resolver trả nội dung file/network theo string do client kiểm soát.
- Test function availability theo engine/version, không đoán từ XPath 1.0.
- Nếu thực sự cho power users viết query, cần một **isolated query service** với restricted functions, resource budgets, authorization và explicit risk assessment; string escaping không đủ.

**XPath injection phòng vệ ở cả expression construction và capabilities của evaluator**. Một biến value không nguy hiểm tự thân, nhưng một evaluator được cấp quá nhiều quyền có thể khiến query source sai trở thành đường truy cập dữ liệu nhạy cảm.

## 47. Input validation cho kiểu string trước XPath

Variable binding giúp bảo vệ XPath syntax, nhưng không giải quyết tất cả input cases:

- `username` không phải string mà là JSON object/array.
- Null/undefined và giá trị rỗng.
- Control characters/NUL.
- Strings quá dài.
- Unicode normalization không nhất quán.
- Trường được dùng như number/boolean nhưng caller gửi string.
- Path hoặc tenant ID không thuộc business grammar.

Một adapter có thể định nghĩa:

```python
def validate_username(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Username must be text")
    if not (1 <= len(value) <= 80):
        raise ValueError("Username length invalid")
    if "\x00" in value:
        raise ValueError("NUL is not supported")

    return value
```

Đây chỉ là **validation tối thiểu** minh họa. Nếu business grammar có Unicode, quote hoặc hyphen, cần policy thật và tests tương ứng.

**Bind variable với type đã được xác minh**. Đừng cho raw JSON array/object đến một API XPath rồi mặc định nó sẽ là string theo nghĩa business mong muốn.

## 48. Type confusion: strings, numbers và booleans trong XPath

XPath 1.0 có các quy tắc implicit conversion. Một lỗi có thể đến từ:

```xpath
/directory/user[@id=$requested_id]
```

nếu `$requested_id` được bind như số thay vì string, trong khi ID thực là textual identifier có leading zeros.

Ví dụ ID `"007"` và `7` có thể mang ý nghĩa business khác nhau; nếu engine ép kiểu numeric, các giá trị có thể bị trộn.

Test:

- `"007"` khác `"7"` nếu ID string.
- String `"false"` không tự là boolean false.
- Empty string vs missing parameter.
- Invalid numeric formats và number ranges.
- NaN/infinity nếu engine/runtime biểu diễn được, nhưng không thuộc business ID policy.
- Locale-specific numeric formatting.
- Leading/trailing spaces theo field semantics.

**Kiểu dữ liệu của XPath variable nên khớp domain type**, không phải chọn kiểu ngẫu nhiên vì evaluator có thể ép kiểu.

## 49. Bounded XPath query execution và resource limits

Một input không nhất thiết sửa XPath source vẫn có thể gây tốn tài nguyên nếu:

- XML document cực lớn/sâu.
- Query source dùng `//` trên nhiều nodes.
- Nhiều nested predicates hoặc union expressions.
- Extension function quá tốn CPU.
- Expression được compile lặp cho mọi request.
- Service tạo hàng nghìn query tasks đồng thời.
- Query result quá lớn rồi serialize XML/JSON.
- Parser sử dụng nhiều memory do namespaces/entities.

Phòng vệ:

1. Giới hạn XML bytes trước parse.
2. Giới hạn nodes/depth theo parser/library hoặc trusted preprocessing.
3. Chỉ cho fixed/allowlisted expressions.
4. Cache compiled queries nếu engine/thread model cho phép.
5. Giới hạn concurrent evaluations và output results.
6. Bounded request deadlines/cancellation khi engine hỗ trợ.
7. Process isolation/resource quotas nếu dữ liệu lớn hoặc engine extensible.
8. Không chạy XPath trên raw documents có DTD/external URI permissions ngoài policy.
9. Benchmarks theo representative XML sizes.
10. Performance regression tests cho worst-case fixtures.

**Không giả định một `timeout` ở HTTP layer sẽ hủy ngay XPath evaluation CPU-bound**, nhất là khi engine không hỗ trợ cooperative cancellation.

## 50. Test chi phí xử lý theo độ lớn XML

Một bộ hiệu năng có thể sử dụng fixtures:

| Dung lượng | Số nodes | Mục tiêu |
|---|---:|---|
| Nhỏ | 10 | Tính đúng node IDs |
| Trung bình | 1.000 | Baseline latency |
| Lớn được phép | 10.000 | Bounded latency/memory |
| Vượt giới hạn | Nhiều hơn policy | Reject trước query |
| Sâu bất thường | Depth vượt policy | Parser/validation reject |
| Namespace-heavy | Nhiều prefixes/namespaces | Không runaway resource |
| Input string dài | Vượt limit | 400/422, không query |
| Nhiều requests song song | Bounded concurrency | Không queue vô hạn |

Lưu ý:

- Không dùng một ngưỡng thời gian tính bằng mili giây quá chặt trên shared CI runners.
- Dùng trend/baseline budgets, resource quotas và stress tests cô lập.
- Khi benchmark, đo cả parse và XPath separately.
- Không log toàn bộ XML để debug latency.
- Nếu input có size limit, test đảm bảo reject **trước khi allocation lớn**.

**ReDoS là rủi ro regex engine; XPath resource exhaustion là rủi ro evaluation/parser của một grammar khác**. Có thể cùng xuất hiện, nhưng không gộp nguyên nhân.

## 51. Hypothesis/property-based tests cho variable binding

Với Python `hypothesis`, có thể sinh chuỗi ngẫu nhiên **có giới hạn** từ một alphabet đã kiểm soát:

```python
from hypothesis import given, settings, strategies as st
from lxml import etree

XML_FIXTURE = b"""
<directory>
  <user id="A-1" tenant="A" username="alice"/>
  <user id="A-2" tenant="A" username="bob"/>
  <user id="B-1" tenant="B" username="alice"/>
</directory>
"""

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

ALPHABET = list("abcXYZ0123'\" /[]|()=:_-")

@settings(max_examples=150, deadline=None)
@given(st.text(alphabet=ALPHABET, min_size=0, max_size=80))
def test_bound_value_never_changes_tenant_scope(username):
    root = etree.fromstring(XML_FIXTURE)
    nodes = QUERY(root, tenant="A", username=username)

    assert all(node.get("tenant") == "A" for node in nodes)
    assert all(node.get("username") == username for node in nodes)
```

Điểm quan trọng:

- Input sinh ra chỉ chứa ký tự được XPath string variables nhận mà không kích hoạt vấn đề XML character invalid.
- Test không cần tìm “payload thần kỳ”; invariant là **mọi node được trả phải khớp value/tenant**.
- `deadline=None` tránh flakiness cho test correctness; có performance suite riêng có giới hạn.
- Fixture nhỏ và max_size 80 giúp CI ổn định.
- Test không thay authorization gate thật; API integration test vẫn bắt buộc.
- Có thể thêm oracle đối chiếu kết quả với Python filter trên fixture.

## 52. Property: kết quả XPath bằng một bộ lọc dữ liệu độc lập

Một oracle mạnh hơn việc chỉ kiểm các thuộc tính của nodes trả về:

```python
def expected_ids(root, tenant, username):
    return [
        node.get("id")
        for node in root.findall("./user")
        if node.get("tenant") == tenant
        and node.get("username") == username
    ]

def actual_ids(root, tenant, username):
    return [
        node.get("id")
        for node in QUERY(
            root, tenant=tenant, username=username
        )
    ]

def test_specific_oracle():
    root = etree.fromstring(XML_FIXTURE)

    for username in [
        "alice", "bob", "not-present",
        "alice' or '1'='1"
    ]:
        assert actual_ids(root, "A", username) == \
               expected_ids(root, "A", username)
```

Điều này phát hiện cả:

- Query trả **thiếu nodes**.
- Query trả **thừa nodes**.
- Query trả nodes ngoài tenant.
- XPath expression có scope khác schema.
- Boolean-like input bị interpret sai.

Lưu ý: oracle độc lập phải dùng **cùng domain semantics** với sản phẩm. Nếu app định nghĩa Unicode NFC/casefold matching nhưng oracle dùng raw Python equality, test có thể báo lỗi do policy mismatch chứ không phải injection.

## 53. Mutation testing: cố tình làm hỏng guard để đánh giá test

Một bộ test mạnh phải phát hiện những thay đổi xấu giả định:

1. Đổi bound `$username` thành string interpolation.
2. Bỏ `@tenant=$tenant`.
3. Đổi `and` thành `or`.
4. Thay strict field allowlist bằng wildcard.
5. Khi XPath error, fallback toàn bộ users.
6. Bỏ authorization sau node lookup.
7. Dùng raw tenant từ request body.
8. Cho XML parser resolve external entities.
9. Bỏ XML byte/depth limit.
10. Trả raw node XML thay vì response DTO.

Mỗi thay đổi nên làm ít nhất một **relevant test fail**.

Không cần deploy mutant tới production. Dùng mutation testing tool/các biến thể cục bộ trong môi trường kiểm thử hoặc review bằng code changes được cô lập.

**Test không thể phát hiện việc bỏ tenant predicate thì chưa chứng minh đủ chống cross-tenant exposure**, dù có hàng chục strings trông giống payload.

## 54. Positive test với tên thật chứa dấu nháy

Không nên test toàn những input bị reject. Nếu business cho phép tên hiển thị tự do, một user có thể có tên:

```text
O'Reilly
```

Với XPath variable binding:

```python
root = etree.fromstring(b"""
<directory>
  <user id="A-4" tenant="A" username="O'Reilly"/>
</directory>
""")

nodes = QUERY(
    root, tenant="A", username="O'Reilly"
)

assert [node.get("id") for node in nodes] == ["A-4"]
```

Nếu ứng dụng “bảo mật” bằng cách xóa `'` hoặc reject mọi tên có quote, có thể phá business data hợp lệ mà không thực sự giải quyết source injection ở nơi khác.

**Correctness và security nên được test cùng lúc: quote là dữ liệu hợp lệ khi domain cho phép, không tự là một dấu hiệu tấn công.**

## 55. Negative test: malformed expression là lỗi của code, không phải input

Với variable binding, người dùng nhập quote không làm XPath syntax error. Nếu vẫn có XPathSyntaxError, nhiều khả năng:

- Fixed query template do developer viết sai.
- Biến chưa được bind hoặc prefix sai.
- Một code path còn string interpolation.
- XML namespace mapping không đúng.
- Engine version hoặc enabled extensions thay đổi.
- Program build/syntax transformation sai.

Test kiến trúc:

```text
Given any permitted username string:
    compile fixed query once
    evaluation uses only bound variable
    no user-dependent XPath source compilation
    result IDs equal expected oracle
```

Nếu test thấy syntax error khi input có quote, đừng “vá” bằng một regex xóa quote rồi thôi. Hãy tìm điểm input bị nối vào XPath expression.

## 56. Automated DAST scanners: kết quả cần xác minh

Một DAST scanner có thể gửi inputs trông như XPath operators, so sánh HTTP statuses hoặc timing rồi báo “possible XPath injection”.

Hạn chế:

- Một 500 có thể do validator/parser khác.
- Một response dài hơn có thể do paging/caching.
- WAF/proxy có thể chặn trước application.
- Endpoint có thể không dùng XPath.
- A/B test/client state có thể thay output.
- Một lỗi authz có thể bị nhầm là XPathi.
- Blind/time anomalies bị nhiễu bởi network/CPU.

Cách xác minh hợp lệ:

1. Scope kiểm thử được cấp phép, staging/local trước.
2. Xác định source–sink code path.
3. Dùng fixture và server-owned test accounts.
4. So selected IDs và tenant scope.
5. Correlate query expression construction, logs và DB/XML operations.
6. Không dùng payload phá hoại, ngoại kết nối hoặc đọc secrets thật.
7. Chỉ kết luận sau khi có bằng chứng thay đổi query semantics hoặc data exposure.

**Automated scanner là nguồn gợi ý**, không thay unit/integration tests với oracle và code review.

## 57. XPath test trong Selenium/Playwright khác XPathi server-side

Selenium, Playwright và các UI test frameworks có thể dùng XPath để **tìm phần tử giao diện**:

```text
//button[@data-test='submit']
//div[@role='dialog']
```

Một script test tự nối untrusted text thành XPath selector có thể:

- Chọn nhầm element.
- Tạo selector syntax error.
- Làm automation click sai.
- Gây flaky test.
- Trong workflows có quyền cao, khiến automation thao tác nhầm target.

Thực hành:

- Ưu tiên semantic locators như role/test ID/label khi framework hỗ trợ.
- Nếu cần XPath, dùng fixed selectors hoặc mapping hằng số.
- Không ghép raw user content vào XPath source.
- Không coi selector matching là authorization.
- Tránh cho untrusted webpage content hướng dẫn automation click/action ngoài policy.

**XPath trong UI automation là một sink XPath thực**, nhưng threat model khác với XPath được dùng để truy vấn dữ liệu XML nhạy cảm ở backend.

## 58. Boundary giữa XPath test và output encoding

Một XPath evaluator có thể trả text:

```xml
<user username="&lt;sample&gt;"/>
```

Sau XML parsing, attribute value là string `<sample>`.

Khi API trả JSON:

```json
{"username":"<sample>"}
```

JSON encoder giữ nó như data. Nhưng khi render HTML:

```javascript
nameElement.textContent = userDto.username;
```

phù hợp hơn:

```javascript
// Sai nếu đây là plain text từ dữ liệu chưa tin cậy:
nameElement.innerHTML = userDto.username;
```

**XPath variable binding không tự làm HTML safe**. XML text đã chọn có thể trở thành XSS nếu downstream output context không encode đúng.

Một end-to-end test nên kiểm cả **đúng selected node** và **safe rendering** của dữ liệu được trả.

## 59. Second-order XPath injection từ dữ liệu đã lưu

Đôi khi input vào hệ thống không xuất hiện ngay trong query. Ví dụ:

```text
Partner import stores displayName in DB
             |
             v
Later scheduled XML lookup
             |
             v
Application concatenates saved displayName into XPath source
             |
             v
Unexpected predicate
```

Cần kiểm thử:

- Input đến từ DB/queue/file import vẫn là **untrusted data**.
- Path query construction ở background job có dùng variables không?
- Không chỉ test HTTP handler trước khi lưu.
- Một tên lưu từ lâu có quotes/operator-like text vẫn không đổi expression.
- Authorization/tenant scope được xác minh lại khi job thực thi.
- Versioned job schema và source trust không bị tự tăng cấp.
- Logs không tiết lộ saved raw values.

**Nguồn “đã có trong database” không làm string trở thành XPath expression source đáng tin.**

## 60. Test strategy cho SOAP/XML endpoints

Một SOAP service có thể dùng XML body, XPath để tìm elements, rồi kiểm tra policy.

Test theo layers:

1. HTTP method, Content-Type, size limit.
2. XML strict parse: DTD/external entities disabled.
3. SOAP envelope/schema và namespaces hợp lệ.
4. XPath query source cố định hoặc variables.
5. Field/operation IDs đã được validate.
6. Verified principal, tenant/resource authorization.
7. Output serializer/WS-* policy theo contract.
8. Error response không trả XML stack trace hoặc query text.
9. Resource/timeouts/number of SOAP attachments.
10. Logging/audit đúng provenance.

Dùng local SOAP fixtures vô hại. Một input có dấu quote trong `<Username>` **phải được coi như text node**, không biến thành XPath source.

## 61. XML configuration và authorization files: trust boundary

Một số ứng dụng dùng XML để lưu quyền:

```xml
<permissions>
  <grant subject="svc-A" action="read" resource="R1"/>
</permissions>
```

Nếu service dùng XPath để tìm grant:

```xpath
/permissions/grant[@subject=$subject and @action=$action and @resource=$resource]
```

Cần kiểm tra:

- Tất cả attributes được bind typed values.
- Deny by default khi không có matching grant.
- Không có broad fallback nếu XPath trả empty hoặc ném error.
- XML permissions store được bảo vệ integrity/ownership.
- Nếu policy bundle bị lỗi, không tự nhận mọi request là Permit.
- Cache permission decisions có TTL/version/provenance.
- Không dùng user-controlled XML document thay policy source.
- Không suy rằng `count(grant)>0` đủ nếu grant có deny/expiry/conditions cần áp.

**XPath expression an toàn chưa đủ nếu bản thân policy XML bị sửa trái phép hoặc authorization logic sai.**

## 62. Logging, metrics và privacy trong XPath tests

Một security event có thể dùng bounded fields:

```json
{
  "eventType": "xpath.lookup.rejected",
  "service": "directory-api",
  "routeId": "directory.search",
  "reasonCode": "INVALID_USERNAME_TYPE",
  "requestId": "server-generated-id",
  "enforcement": "blocked",
  "source": "application-validator"
}
```

Không đưa vào metric labels:

- Raw XPath expression chứa user input.
- Raw username/email/token.
- XML document contents.
- XPath parser exception message.
- Session ID/request ID.
- Arbitrary file names/URLs.
- XML attributes có PII.

Monitoring có thể đếm:

- Validation rejects.
- XPath evaluation failures.
- Query result count distribution theo bounded buckets.
- Authz deny/indeterminate.
- XML parser/DTD rejects.
- Timeouts/resource-limit hits.
- Query-family ID.

**Lỗi XPath tăng là một tín hiệu, không phải chứng cứ exploit**, và một exploit thành công có thể không tạo lỗi. Nếu cần incident investigation, lưu evidence theo quyền/retention riêng.

## 63. Failure modes và HTTP status: test đúng semantics

| Trường hợp | Gợi ý response | Side effect |
|---|---|---|
| Invalid JSON/XML syntax | 400 | Không query |
| Unsupported Content-Type | 415 | Không query |
| Input không đúng business schema | 400/422 | Không query |
| Chưa xác thực | 401 | Không đọc private data |
| Không có quyền resource | 403/404 | Không tiết lộ dữ liệu |
| XPath expression nội bộ lỗi | 500 | Không fallback broad query |
| XPath evaluation resource timeout | 503/5xx tùy service | Không bypass authorization |
| XML quá lớn | 413 hoặc policy-specific | Reject sớm |
| Query không match | 200 empty/404 theo contract | Không tự trả all users |
| Query match một node đúng quyền | 200 | Trả fields đã allowlist |
| Multi-tenant mismatch | 403/404/empty theo policy | Không trả node ngoài tenant |

**4xx/5xx không đủ để kết luận fail closed**. Cần assert số nodes/query calls, side effects và response data.

## 64. CI pipeline: XPath test suite như security gate

Một CI plan:

```text
Static checks
  -> XPath query construction review/lint
      |
      v
Unit tests with local XML fixture
  -> positive/negative/typed/quote/tenant tests
      |
      v
Component tests
  -> XML parser options + namespaces + engine version
      |
      v
Integration tests
  -> HTTP authz + response DTO + logs
      |
      v
Property tests + performance budgets
      |
      v
Release gate / security owner review
```

Phải:

- Pin/record parser/evaluator library versions trong test reports.
- Chạy test không cần network/file secrets.
- Giới hạn bytes/depth/CPU/iterations.
- Không bỏ qua security tests khi unstable; sửa flaky assumptions.
- Có test cho source injection **và** BOLA/XXE riêng.
- Không tự nhận “full coverage” vì đạt line coverage cao.
- Tạo regression test khi phát hiện bug thực.
- Lưu results/metrics không chứa PII.
- Re-run sau XPath engine, XML parser hoặc namespace policy upgrades.

## 65. Test matrix theo nguồn, context và expected behavior

| Nguồn input | Cách dùng dự kiến | Rủi ro | Test chính |
|---|---|---|---|
| HTTP username | XPath value | Predicate injection | Bind variable, exact IDs |
| HTTP field name | Select attribute | Dynamic syntax | Server-owned expression allowlist |
| XML body | XML document | XXE/oversize/schema | Strict parser, DTD reject, limits |
| DB saved username | XPath value trong job | Second-order injection | Same bind + scope tests |
| SOAP user element | XPath query value | Namespace/syntax mismatch | Fixed source/variables |
| Tenant claim | Resource scope | Cross-tenant leak | Trusted principal, exact node tenant |
| Browser XML node | DOM text render | XSS downstream | textContent/HTML encoding |
| Policy XML | Authorization source | Privilege escalation | Store integrity + deny default |
| UI automation selector | XPath expression | Wrong element/action | Fixed selector/semantic locators |
| XPath extension function | External resource | File/network access | Disable/limit capabilities |
| Metrics error label | Log/telemetry sink | Log injection/cardinality | Bounded reason codes |
| Large XML archive | Parser/evaluator | Memory/CPU exhaustion | Resource quotas |

**Test data phải có nguồn và target rõ**. Nếu endpoint chỉ nhận raw JSON, đừng thử HTML entity decoding rồi tự suy rằng nó là bước hợp lệ của giao thức.

## 66. Checklist kiểm thử nhanh trước merge

- [ ] Đã xác định mọi XPath evaluation sites trong luồng được review.
- [ ] Không nối raw request/DB/queue text vào XPath source.
- [ ] Values dùng XPath variable binding hoặc typed traversal.
- [ ] Dynamic field/path names dùng allowlist constant expressions.
- [ ] Tenant/resource scope đến từ verified principal.
- [ ] Có exact-ID assertions với fixture gồm hai tenants.
- [ ] Có test tên hợp lệ chứa quote nếu domain cho phép.
- [ ] Có test boolean-looking string, brackets, slash, pipe, function-looking text.
- [ ] Có test malformed input type, null, empty, long strings.
- [ ] XML parser cấm DTD/external resources nếu policy không cần.
- [ ] Có parser size/depth/entity/timeout budgets.
- [ ] Query source/prefixes/namespaces khớp engine thực.
- [ ] XPath error không fallback query rộng.
- [ ] Không trả raw XML nodes/attributes nhạy cảm.
- [ ] Output JSON/HTML encoding theo context.
- [ ] 4xx/5xx không được dùng thay assertion no side effects.
- [ ] Logs/traces/metrics không chứa secrets/raw input hoặc high-cardinality labels.
- [ ] Tests không truy cập mạng/file dữ liệu thật.
- [ ] CI bảo vệ kết quả và chạy khi nâng thư viện.
- [ ] Có review riêng cho XXE, BOLA và performance; không đánh đồng với XPath injection.

## 67. Case study: tìm người dùng theo XML directory

### 67.1. Bối cảnh

Một legacy service lưu thông tin người dùng dưới dạng XML:

```xml
<directory>
  <user id="A-1" tenant="A" username="alice" role="viewer"/>
  <user id="A-2" tenant="A" username="bob" role="editor"/>
  <user id="B-1" tenant="B" username="carol" role="admin"/>
</directory>
```

API:

```text
GET /api/directory/search?username=...
```

Code cũ xây XPath bằng nối string:

```python
expr = "/directory/user[@username='" + username + "']"
nodes = root.xpath(expr)
```

### 67.2. Rủi ro

Nếu username là dữ liệu do người gọi quyết định, phép nối có thể đổi predicate, làm truy vấn trả thêm users. Dù service chỉ trả số lượng kết quả, đó có thể là **information disclosure**. Nếu kết quả được dùng để cấp quyền hoặc lấy role, hậu quả có thể nghiêm trọng hơn.

Một số lỗi bổ sung:

- Không có tenant predicate.
- Result count lớn hơn một nhưng app chọn node đầu tiên.
- Query error fallback trả tất cả nodes.
- Response serialize nguyên XML node có attributes không cần thiết.
- Error message tiết lộ XPath source.
- Identity từ HTTP body thay verified principal.

### 67.3. Cách sửa

```python
from lxml import etree

USER_QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

def search_users(root, principal, username):
    if not principal.is_authenticated:
        raise PermissionError("Authentication required")

    if not isinstance(username, str):
        raise ValueError("Invalid username type")

    nodes = USER_QUERY(
        root,
        tenant=principal.tenant_id,
        username=username
    )

    return [
        {
            "id": node.get("id"),
            "username": node.get("username")
        }
        for node in nodes
        if node.get("tenant") == principal.tenant_id
    ]
```

Đây là **sketch**: `principal` là object đáng tin và ứng dụng phải còn áp per-resource authorization/field filtering khi API contract yêu cầu. Không dùng post-filter bằng Python làm lý do cho phép XPath query rộng ngoài policy.

### 67.4. Regression tests

- User ở tenant A tìm `alice` → chỉ trả `A-1`.
- User ở tenant A tìm `carol` → không trả `B-1`.
- Input chứa quote/boolean-like syntax → empty result hoặc reject theo schema.
- Input làm XPath engine lỗi → generic 5xx, không broad fallback.
- Non-string/huge input → reject trước evaluation.
- XML có namespace khác → xử lý theo schema, không wildcard quá rộng.
- XML chứa DOCTYPE → reject theo parser policy.
- Response không chứa `role` hoặc field nội bộ nếu API không cho.
- Logs không chứa raw XML/user token.

**Bài học:** test hiệu quả phải phát hiện cả **expression injection** và **tenant authorization failures** — hai lỗi có thể xuất hiện đồng thời.

## 68. Case study: background job xử lý XML import

### 68.1. Bối cảnh

Một scheduled job đọc XML từ đối tác, tìm element `<item>` theo SKU và cập nhật database.

Nguồn dữ liệu:

```text
Partner upload -> object storage -> worker -> XML parser
         -> XPath expression -> product update
```

Worker vốn nhận SKU từ file metadata và tự nối nó vào XPath:

```python
expr = "//item[@sku='" + stored_sku + "']"
```

Mặc dù SKU đã lưu trong database, nó vẫn có thể đến từ upload/partner webhook và phải coi là **untrusted**.

### 68.2. Phòng vệ

- Validate upload source, size và schema.
- Không cho DTD/external entities theo policy.
- Dùng fixed XPath expression + `$sku` binding.
- Validate SKU type/range và tenant scoping.
- Khi không match, không cập nhật “item đầu tiên”.
- Khi nhiều match trái kỳ vọng, fail closed hoặc xử lý theo nghiệp vụ rõ.
- Database update dùng parameter binding và authorization.
- Outbox/idempotency bảo vệ khỏi worker retries.
- Không log toàn file import.
- Có parser/XPath timeout/resource quotas.

### 68.3. Các test then chốt

| Case | Kỳ vọng |
|---|---|
| SKU chuẩn có một node | Cập nhật đúng record |
| SKU chứa quote | Chỉ match literal nếu tồn tại, không đổi XPath |
| SKU không tồn tại | Không ghi DB |
| Hai SKU trùng trong XML | Reject/xử lý theo uniqueness policy |
| XML có DTD | Reject trước business update |
| XML quá lớn | Reject theo byte/node limit |
| XPath evaluator lỗi | Không fallback bulk update |
| Worker retry | Không duplicate side effects |
| SKU từ tenant khác | Không update ngoài quyền |
| Database unavailable | Không tuyên bố job đã hoàn tất |

**Bài học:** XPath test nên bao phủ **second-order dataflow** và side effects, không chỉ đồng bộ HTTP controller.

## 69. Bài tập thực hành: thiết kế test matrix cho một API

Giả sử bạn được giao một endpoint nội bộ:

```text
POST /api/directory/lookup
Content-Type: application/json

{
  "field": "username",
  "value": "alice"
}
```

Các điều kiện:

- Allowed fields: `username` và `role`.
- Tenant đến từ authenticated principal.
- Backend dùng XML directory theo schema `/directory/user`.
- Output chỉ gồm `id` và `username`.
- Parser từ chối DTD, dữ liệu XML do admin import.
- Endpoint phải reject nếu field không thuộc allowlist.

Câu hỏi:

1. Những values nào cần **bind**?
2. Những thành phần nào phải chọn từ **server-owned expressions**?
3. Cách tạo fixture để phát hiện cross-tenant bug?
4. Test nào phát hiện boolean-looking input được parse như expression?
5. Test nào phát hiện missing namespace mapping?
6. Test nào chứng minh status 500 không đồng nghĩa leak?
7. Giới hạn size nào cần kiểm trước XML parse và sau parse?
8. Kết quả expected khi worker nhận `value` không phải string?
9. Nếu field `role` trả nhiều nodes, cần hạn chế số lượng/fields theo policy không?
10. Khi nâng engine, những tests nào phải chạy lại?

Đáp án định hướng:

- `value` bind qua XPath variable.
- `field` chỉ được chọn `username`/`role` trong map compiled expressions.
- Tenant lấy từ verified principal, bind và enforce resource scope.
- Fixture có username giống nhau ở tenant A/B.
- Assert exact selected IDs và response field allowlist.
- XML parser DTD/size, namespaces và error fallback có tests riêng.
- Khi lỗi phải **không có unauthorized side effects**; response status chỉ là một assertion.
- Sau upgrade chạy unit, component, integration, property và security regression suites.

## 70. Incident triage: nghi XPath injection từ high error rate

Một on-call nhận cảnh báo:

```text
directory.search 500 rate increased
XPath evaluation exceptions increased
Some requests had unexpected result counts
```

Quy trình:

1. Xác nhận telemetry source, service version, route và time window.
2. Kiểm tra có release/XML schema/namespace change không.
3. Phân biệt malformed input reject trước XPath với XPath compile/evaluate errors.
4. Xác định expression source có nối input không.
5. Tái hiện **chỉ trong staging/sandbox** bằng fixture giả lập.
6. So selected nodes/tenant scope với oracle.
7. Kiểm tra responses có lộ fields/resources ngoài quyền không.
8. Bảo toàn logs/audit theo policy, tránh raw PII/secrets.
9. Nếu có bug, containment bằng disable route có kiểm soát hoặc patch fixed-query binding; không bỏ authorization.
10. Thêm negative/regression tests và review các XPath call sites khác.
11. Kiểm tra XPath engine/DTD/extension capabilities và application role.
12. Viết postmortem mô tả evidence, root cause, scope, limitations và prevention.

Không đưa một query string đáng ngờ vào production test để “xác minh” nếu không có quyền và kiểm soát an toàn. **Đừng suy kết luận từ error rate hoặc một stack trace đơn lẻ**.

## 71. Báo cáo phát hiện XPath injection: bằng chứng cần có

Một finding hữu ích cho team phát triển cần:

- **Vị trí:** service/module/file/function hoặc route trong phạm vi được phép.
- **Dataflow:** source → transformations → XPath source construction → evaluator.
- **Trust boundary:** trường nào do caller/DB/partner kiểm soát.
- **Expected invariant:** user value phải là literal và query được scope.
- **Observed behavior:** node IDs/boolean/result count khác oracle trên fixture.
- **Affected capability:** read/lookup/export/admin decision.
- **Authentication/authorization:** principal/tenant trong bài test.
- **Reproduction:** local sanitized fixture, không dùng secret thật.
- **Root cause:** expression interpolation, broad fallback, missing tenant hoặc config issue.
- **Remediation:** variables, allowlist query templates, authz, parser limits.
- **Regression tests:** nơi thêm test và expected outcomes.
- **Severity rationale:** loại dữ liệu, phạm vi quyền, có thực sự thấy disclosure hay chỉ có indicator.
- **Confidence/limits:** engine version, fixture scope và những điều chưa xác minh.

Không mô tả “chắc chắn compromise” nếu bằng chứng chỉ là một XPathSyntaxError. Tách rõ **potential injection point**, **confirmed structure manipulation** và **confirmed unauthorized data exposure**.

## 72. Những hiểu nhầm phổ biến

### “XPath 1.0 cũng có UNION SELECT như SQL”

Không. XPath có node-set union `|`, còn `UNION SELECT` thuộc SQL grammar.

### “Chặn dấu nháy đơn là chống được XPath injection”

Không. Dùng variable binding; grammar/normalization/input routes khác có thể khiến blacklist thiếu.

### “Đã tắt XXE thì không thể XPath injection”

Không. XML parser security và XPath expression construction là hai ranh giới khác.

### “Đã bind username thì chắc chắn không lộ dữ liệu tenant khác”

Không. Query scope và application authorization vẫn cần test.

### “Có XPathSyntaxError nghĩa là đã bị khai thác”

Không. Có thể do code/schema/version; cần bằng chứng expression semantics và result oracle.

### “Không có XPath errors nghĩa là an toàn”

Không. Expression bị thao túng hợp lệ có thể chọn thêm nodes và trả 200.

### “Chỉ cần test input chứa apostrophe”

Không. Cần positive/negative, exact-node IDs, scope, error fallback, types, namespaces, resource limits.

### “Dữ liệu lấy từ DB hoặc queue là tin cậy”

Không. Data có thể đến từ untrusted source trước đó, dẫn đến second-order injection.

### “XPath variable cũng áp dụng cho tên attribute/path như macro”

Không. Values và dynamic query syntax có contract khác; dùng allowlisted templates.

### “Một test count=1 đủ chứng minh đúng user”

Không. Phải kiểm tra **identity và tenant của node được chọn**.

### “Một HTTP 403 chứng minh backend chưa đọc dữ liệu”

Không mặc nhiên. Cần kiểm side effects và nơi gate chạy.

### “UI automation XPath chỉ là selector nên không liên quan an toàn”

Nó có threat model khác, nhưng một selector bị biến đổi có thể thao tác sai UI, nhất là với workflows có quyền cao.

### “Test DTD bằng đọc file nhạy cảm thật mới đáng tin”

Không. Chặn DOCTYPE, test resolver bị từ chối và fixture cục bộ đủ để kiểm soát parser boundary; không cần chạm file/network thật.

### “XPath parameterization thay cả output encoding”

Không. XML text được truy xuất vẫn cần JSON/HTML/URL encoding theo sink tiếp theo.

## 73. Quy trình code review XPath test

1. **Xác định engine/dialect:** XPath 1.0/2.0/3.x, XQuery, XSLT, browser hoặc API library.
2. **Inventory sources:** HTTP, XML import, DB stored text, queue, config, external services.
3. **Inventory XPath sinks:** `xpath()`/`XPath`/`evaluate`/expression compiler.
4. **Tìm raw interpolation:** string concatenation, formatting, template literals, XML attribute names.
5. **Phân loại dynamic parts:** value vs field/path/namespace/function/axis.
6. **Kiểm fixed queries:** compile source do server quản lý, bind values.
7. **Kiểm field allowlist:** không cho arbitrary path fragment.
8. **Kiểm binding types:** string/number/boolean và missing/null semantics.
9. **Kiểm XML parser:** DTD/external entity/XInclude/resource settings.
10. **Kiểm namespace/schema:** prefix URIs, default namespace, nested node scope.
11. **Kiểm authz:** principal/tenant/resource match, deny by default.
12. **Kiểm outcomes:** node-set/boolean/count/string, actual IDs.
13. **Kiểm error paths:** không broad fallback, không lộ XPath source/stack.
14. **Kiểm downstream:** DTO field allowlist, HTML/JSON output encoding.
15. **Kiểm concurrency:** XPath resolver state không rò giữa requests.
16. **Kiểm second order:** import/DB/worker flows có dùng cùng guards không.
17. **Kiểm limits:** XML bytes/nodes/depth, query latency, result size.
18. **Kiểm tests:** positive/negative/property/integration và fixtures hai tenants.
19. **Kiểm observability:** bounded event codes, privacy, no raw input labels.
20. **Kiểm CI/upgrade:** lock engine versions, re-run regression after changes.

## 74. Checklist triển khai XPath test

- [ ] Có ít nhất một XPath source được thực thi trong fixture cục bộ.
- [ ] Test oracle xác định exact result IDs/attributes.
- [ ] Có positive test cho tên hợp lệ bình thường.
- [ ] Có negative test cho unknown username/resource.
- [ ] Có test string chứa quote và boolean-looking text.
- [ ] Có test slash/brackets/pipe/function-looking text.
- [ ] Không dữ liệu test nào phải đọc secrets của người dùng thật.
- [ ] XPath values được bind, không được nối vào source.
- [ ] Dynamic field/path/axis/functions chỉ đến từ allowlist.
- [ ] Query tên của tenant/resource có scope đúng.
- [ ] Authenticated tenant do server xác nhận, không lấy từ request body.
- [ ] Có fixture trùng username ở hai tenants.
- [ ] Có test phát hiện bỏ tenant predicate.
- [ ] Có test XML namespace prefix/URI đúng.
- [ ] Có test XML with/without optional attributes.
- [ ] Có test missing, null, array, object và wrong types.
- [ ] Có Unicode normalization tests theo identity policy.
- [ ] Không decode HTML/URL escapes ngoài protocol đã định.
- [ ] XML parser reject DTD/external resource nếu policy yêu cầu.
- [ ] Có max XML bytes/depth/nodes và XPath/result quotas.
- [ ] Có test errors không fallback broad query.
- [ ] Có test XPath evaluator errors trả generic response.
- [ ] Không log raw XPath/user/XML secrets.
- [ ] Query source không bị thay đổi theo untrusted value.
- [ ] App trả DTO fields đúng quyền, không raw XML nhạy cảm.
- [ ] Downstream HTML render dùng output encoding/context-safe APIs.
- [ ] Background workers cũng dùng variables/authorization.
- [ ] Concurrent resolver không lẫn tenant state.
- [ ] XPath extension/network/file capabilities được hạn chế.
- [ ] Có CI unit/component/integration/property-based test suite.
- [ ] Có release gate khi thêm dynamic XPath query.
- [ ] Có regression sau engine/parser/schema upgrades.
- [ ] Findings ghi rõ bằng chứng và giới hạn, không phóng đại.

## 75. Liên hệ với các nhóm injection khác

| Nhóm | Test oracle tương ứng | Phòng vệ chính |
|---|---|---|
| **XPath injection** | Exact XML nodes/values, fixed query source | XPath variable binding, query-template allowlist |
| **XQuery injection** | Typed sequences/document access | Typed variables, restricted functions/URI resolvers |
| **SQL injection** | Records và query structure không đổi | Prepared statements, identifier allowlist |
| **NoSQL injection** | Query operators không do caller quyết định | Strict typed DSL, server-owned keys |
| **LDAP injection** | Directory filter trả đúng entries | LDAP filter escaping/builder, authz |
| **OS command/argument injection** | Executable/argv không đổi | Fixed executable, argv arrays, operands |
| **SSTI/template injection** | User text không được compile như source | Trusted templates + data binding |
| **XSS/HTML injection** | Browser DOM không tạo active markup | Contextual output encoding, safe DOM APIs |
| **XML/XXE** | Parser không resolve external resources | Disable DTD/external entities, quotas |
| **URL/SSRF** | Remote connection chỉ tới approved destination | URL/IP/redirect allowlist, egress control |
| **Deserialization/DoS** | Bounded parser/evaluation resources | Safe formats, size/depth/time quotas |
| **Prompt injection** | Untrusted text không đổi tool authorization | Instruction/data separation, tool guard |
| **BOLA/IDOR** | Không trả ID ngoài principal/tenant | Per-resource authorization |

**Điểm chung của injection tests là xác minh rằng dữ liệu không tin cậy không bị nâng thành cú pháp thực thi**. Tuy vậy, mỗi interpreter có grammar và API binding riêng; không tái sử dụng bộ escaping hay payload của XPath cho SQL, shell hoặc HTML.

## 76. Tổng kết

**XPath test** giúp chứng minh ứng dụng dùng XPath như **công cụ chọn dữ liệu**, thay vì cho input từ request, database hoặc tài liệu ngoài điều khiển **cú pháp biểu thức**.

Sáu nguyên tắc cần ghi nhớ:

1. **Xác định source–sink rõ ràng.** Giá trị nào có thể đến từ nguồn ít tin cậy, đi qua những decoder/validator nào và cuối cùng được đưa vào XPath evaluator ra sao?
2. **Giữ XPath source cố định, bind values.** Dùng `lxml` variables, JAXP `XPathVariableResolver` hoặc typed XML traversal; dynamic fields/path segments phải là hằng được allowlist.
3. **Kiểm actual results và quyền.** Một fixture có nhiều tenants, cùng username và exact expected IDs tốt hơn test chỉ dựa HTTP status hoặc parser error.
4. **Không nhầm XPathi với XXE hoặc BOLA.** XML parser hardening, XPath expression safety và resource authorization là các lớp riêng, cần tests riêng và integration tests chung.
5. **Bao phủ error/edge cases.** Quote, boolean-like text, Unicode, namespaces, wrong type, empty values, malformed XML, large data, engine errors và no broad fallback.
6. **Đưa tests vào CI và vận hành an toàn.** Dùng dummy fixtures, giới hạn tài nguyên, không scan mục tiêu ngoài quyền, logs redacted và regression khi thư viện/schema thay đổi.

Một flow có thể kiểm thử là:

```text
Bounded XML/request input
     -> strict parsing + schema validation
     -> fixed XPath + typed variable binding
     -> exact-node oracle
     -> authorization on selected resource
     -> approved DTO
     -> context-aware output encoding
     -> automated regression tests
```

Mục tiêu cuối cùng không phải tích lũy nhiều chuỗi “payload XPath” nhất, mà là **chứng minh bằng test có oracle rằng thay đổi giá trị người dùng không thay đổi cấu trúc XPath, không vượt phạm vi quyền và không mở đường lỗi dẫn tới truy cập dữ liệu ngoài ý muốn**.



