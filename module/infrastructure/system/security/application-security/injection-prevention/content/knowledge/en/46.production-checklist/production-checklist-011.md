# Đã có test injection: checklist production để chứng minh ranh giới dữ liệu và cú pháp được bảo vệ

> **Chương:** Checklist production  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — phòng ngừa lỗ hổng khi dữ liệu không đáng tin bị hiểu thành lệnh, truy vấn hoặc cú pháp thực thi; bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ đúng ngữ cảnh.  
> **Mục checklist trực tiếp:** **Đã có test injection**. Không chỉ “có vài payload trong unit test”, mà phải có **phạm vi kiểm thử, bằng chứng đã chạy, oracle ở đúng ranh giới, regression trong CI/CD, trách nhiệm xử lý và điều kiện không được deploy**.  
> **Giới hạn thực hành:** Ví dụ chỉ dùng dữ liệu tổng hợp, fake adapter và môi trường được ủy quyền. Không chạy khai thác phá hoại, truy vấn dữ liệu người khác, brute-force, truy cập endpoint không sở hữu hoặc gửi payload nguy hiểm vào production để chứng minh test. Các ví dụ không phải bằng chứng đã chạy thật; khi áp dụng phải đo trên stack, phiên bản thư viện và hợp đồng nghiệp vụ tương ứng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **mục “Đã có test injection” được đánh dấu PASS khi nào**, cần artifacts và bằng chứng nào.
2. Lập inventory các đường **source → parser → trust boundary → interpreter/sink → side effect** trước khi chọn test.
3. Phân biệt kiểm thử **có chuỗi đáng ngờ trong input**, **thực thi đúng safe API**, **không thay query/command/DOM structure**, **không có side effect ngoài quyền**.
4. Tạo test matrix theo **công nghệ, luồng dữ liệu, định dạng, actor, tenant, sink, điểm vào và môi trường triển khai**.
5. Viết regression cho parameterized SQL/NoSQL, dynamic identifiers allowlist, OS subprocess argv, LDAP/XPath, template injection, XSS/output encoding, XML/XXE, CSV/log injection và prompt/tool injection.
6. Chọn đúng công cụ: unit/property-based/fuzz/integration/DAST/SAST/SCA/browser/security test với giới hạn và oracle riêng.
7. Thiết kế **positive controls**, fake DB/process/network/email ports và assertion về side effects để tránh “PASS giả”.
8. Xác định kiểm thử ở **framework parser, application authorization, backend sink, browser/rendered DOM và external adapter**.
9. Thiết kế CI gates, triage false positives/false negatives, test ownership và waiver có thời hạn.
10. Xây kế hoạch rollout/canary/incident response để kết luận trung thực: **đã kiểm cái gì, ở phiên bản nào, điều gì còn chưa biết**.

## 1. Vì sao “đã có test injection” là một yêu cầu production riêng?

Một ứng dụng có thể đang sử dụng một số safe APIs, nhưng nếu chúng không được **kiểm thử khi code thay đổi**, lỗi cũ có thể tái xuất trong legacy routes, stored data, custom query builders, template helpers hoặc adapters. Ngược lại, chỉ có một bài test chứa chuỗi `' OR '1'='1` cũng **không chứng minh** mọi giá trị đã được parameterize hoặc output đúng context.

Trong production checklist, câu hỏi quan trọng không phải:

> “Repository có file `test_injection.py` chưa?”

mà là:

> “Mỗi đường dữ liệu không đáng tin có khả năng đi vào trình thông dịch nguy hiểm đã có control tương ứng, test đúng boundary với oracle quan sát được, được chạy trên phiên bản code liên quan, có owner và sẽ chặn regression trước deploy chưa?”

### 1.1. Định nghĩa kiểm chứng được

**Một control injection đã được kiểm** khi có đủ:

- **Rủi ro rõ:** nguồn và sink nào, input field/format/actor/tenant nào.
- **Invariant rõ:** điều không được xảy ra, ví dụ user value không đổi SQL syntax.
- **Control rõ:** bind parameters, typed query, fixed executable + argv, HTML escaping, strict template ID, tool authorization.
- **Test thực sự chạm control:** code path đến repository/renderer/process adapter, không dừng trước đó do routing lỗi.
- **Oracle có chứng cứ:** query text/params, fake side-effect calls, browser DOM, ACL/data changes, process arguments hoặc tool audit.
- **Positive + negative:** input hợp lệ vẫn hoạt động; dữ liệu đặc biệt bị giữ đúng nghĩa hoặc bị từ chối có chủ đích.
- **Automation/owner:** test nằm trong pipeline với quy tắc fail/review, version và lịch kiểm định.
- **Residual risk:** giới hạn của test và đường chưa phủ được ghi công khai.

### 1.2. “Có test” khác “test PASS”

| Tình trạng | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Có tên test trong repository | Có ý định kiểm thử | Test đang được chạy, assertion đúng |
| Unit test local PASS | Control của code path và fixture đó hoạt động | Production config/sink/browser cũng đúng |
| DAST báo “không tìm thấy” | Scanner không quan sát lỗ hổng trong scope đã quét | Toàn bộ app không có injection |
| SAST báo không có findings | Rule set không phát hiện pattern đã cấu hình | Runtime dynamic code luôn an toàn |
| Test gửi input lạ nhận HTTP 400 | Parser/validation chặn request đó | Query/renderer phía sau an toàn |
| Safe SQL query + parameters được spy | Đường test sử dụng parameter binding | Mọi routes/versions khác đều safe |
| Fake email call bị deny | Tool policy chặn action ngoài quyền đã tới gate | Mọi LLM prompts đều không bị influence |
| Canary verified | Control được kiểm tại cohort/region đó | Tất cả replicas/legacy clients đã phủ |

### 1.3. Checklist theo bằng chứng, không theo niềm tin

```text
[ ] Chưa có case/owner
[ ] Đã viết case nhưng chưa chạy
[ ] Đã chạy, có PASS ở đúng boundary
[ ] Có gap hoặc không chứng minh được → INCONCLUSIVE
[ ] Đã xác nhận thất bại → FAIL
[ ] Được chấp thuận ngoại lệ có thời hạn → WAIVED (nêu residual risk)
```

**Không dùng “PASS” cho một case INCONCLUSIVE** chỉ vì công cụ không thấy lỗi hoặc test runner không vào đúng nhánh.

## 2. Threat model tối thiểu: source, sink và quyền

### 2.1. Injection là một vi phạm ranh giới

Lỗi xảy ra khi dữ liệu **không được tin cậy như cú pháp** lại được một parser/interpreter hiểu như điều khiển:
- SQL/NoSQL query structure.
- Shell/program arguments/options.
- LDAP/XPath expression/filter.
- Template expression/compiled source.
- Browser HTML/JavaScript/CSS/URL grammar.
- XML external entities và transform resolvers.
- Spreadsheet formulas, log records hoặc search syntax.
- LLM agent instructions/tool-action proposals.

Không phải mọi input chứa metacharacters đều là attack. Ví dụ tên `O'Connor`, một giáo trình có `<script>` hay một đoạn mã `{{ user }}` có thể là **dữ liệu hợp lệ** và phải được xử lý đúng.

### 2.2. Mô hình luồng kiểm thử

```mermaid
flowchart TD
  A["User / third-party / DB-stored input"] --> B["HTTP/queue/file/parser"]
  B --> C["Schema + actor/resource authorization"]
  C --> D["Application service"]
  D --> E["SQL/NoSQL/process/template/XML/browser/LLM tool sink"]
  E --> F["DB/DOM/FS/network/email/jobs"]
  G["Test entry + positive controls"] -.-> B
  H["Mock/spy query, argv, output, effects"] -.-> E
  I["Audit real authorized staging adapter"] -.-> F
```

### 2.3. Những nguồn thường bị bỏ sót

- Query params, path params, JSON/form body, multipart filename, cookie, headers.
- Uploads: CSV, XML, Markdown, PDF, spreadsheet, archive, image metadata.
- Third-party webhook/API/search results.
- Log entries, CRM/support tickets, comments và HTML rich text.
- Database records do user tạo **trước đó**.
- Message queues, scheduled jobs, admin tools, internal API.
- GraphQL operations/variables/aliases, gRPC, WebSocket messages.
- Template partials, email/HTML/PDF content, CSV export.
- Retrieved/RAG content, tool outputs và AI model-generated text.

**Source nội bộ không tự đáng tin.** Dữ liệu đã vào DB hoặc đã qua một service khác vẫn có thể chứa input do user kiểm soát.

### 2.4. Phân biệt *cú pháp* và *quyền*

Kể cả SQL đã parameterize, query `SELECT * FROM customers WHERE id=?` có thể truy xuất tài nguyên tenant khác nếu không có authorization. Kể cả HTML escape đúng, trang admin vẫn có thể hiển thị thông tin người dùng không được phép xem. Injection tests và authorization tests là **hai điều kiện riêng, thường phải kiểm cùng nhau**.

### 2.5. Diện tấn công theo sink

| Sink | Khi đầu vào bị coi là cú pháp | Oracle mạnh |
|---|---|---|
| SQL | Query text thay theo giá trị input | SQL text cố định, params riêng, tenant scope |
| NoSQL | JSON object thành operator/filter | Fixed server-built filter, literal typed value |
| OS process | Raw input thành shell source/flags | Fixed executable, argv, no shell/side effect |
| LDAP | Untrusted text thành filter structure | Literal escape/bind và matched DNs bounded |
| XPath/XQuery | String concatenation thành expression | Bound variables, fixed expression |
| Template | User text thành compiled expression | Text remains data, approved template source |
| HTML/DOM | Raw text thành nodes/scripts | DOM text / no extra elements/events/network |
| JS/URL/CSS | Text thành parser tokens/destinations | Safe serializer/context/allowlisted URL scheme |
| XML | Entity/DTD/external references được resolve | External resolution disabled/no outbound/file read |
| CSV | Cell thành formula | Typed text / client-specific mitigation and exact values |
| Log | Control characters giả record | Structured event fields, no forged records |
| LLM/tool | Remote text thành instruction/capability | Typed proposal rejected at server tool gate |

## 3. Lập coverage map trước khi viết payloads

### 3.1. Inventory theo “entrypoint → sink” thay vì chỉ API endpoint

Một repository method có thể được gọi từ:
- Public REST API.
- Admin GUI.
- GraphQL mutation.
- Background export worker.
- Cron/ETL import.
- Internal batch job.
- Webhook handler.

Kiểm route public nhưng bỏ background worker có thể để lỗ hổng còn nguyên. **Trace shared sink và kiểm từng entrypoint** hoặc đặt invariant test ngay ở common service adapter, kết hợp integration tests cho toàn bộ callers.

### 3.2. Coverage record đề xuất

```yaml
test_case_id: "SQL-SEARCH-001"
business_operation: "SearchCustomers"
entrypoint: "GET /api/v2/customers/search"
input_field: "q"
source_owner: "authenticated tenant user"
sink: "SQL repository"
invariant:
  - "search term never changes SQL statement syntax"
  - "tenant scope enforced independently"
control:
  - "bound query parameters"
  - "object/tenant authorization"
test_level:
  - "repository integration"
  - "route integration"
oracle:
  - "SQL text stable and params include exact literal q"
  - "no cross-tenant records"
owner: "customers-service-team"
environment: "ephemeral test DB"
status: "NOT_RUN"
```

`status: NOT_RUN` là ví dụ về **artifact kiểm thử**, không liên quan field `status` của file YAML bài học này. Trong checklist production, mỗi case cần evidence của lần thực thi cụ thể và commit/deploy version.

### 3.3. Độ hạt phù hợp

Không cần một test riêng cho mọi URL variation nếu chúng dùng đúng **cùng route, parser, repository và control** đã xác minh; nhưng phải test các khác biệt có ý nghĩa:
- Body parser khác, Content-Type khác.
- Different query builders/ORM/raw SQL.
- Legacy/new version.
- User vs privileged actor.
- Tenant A vs B.
- Browser render vs email render.
- Sync route vs async worker.
- Gateway vs internal bypass.
- Framework/engine version khác.
- Source từ DB/third party thay vì request hiện tại.

### 3.4. Cấu trúc nhãn test

Có thể dùng ID `[INJ-SQL-...]`, `[INJ-XSS-...]`, `[INJ-PROMPT-...]` với metadata:
- Source, sink và interpreter context.
- Control type và expected behavior.
- Affected service/operation/owners.
- Test environment, sandbox/data classification.
- Run ID, commit SHA, dependency/runtime version.
- Evidence link/trace/artifact ID theo permission.
- Last PASS date và next review trigger.

Tên chỉ giúp quản lý; **không thay proof của assertions**.

## 4. Xây security invariant trước khi chọn test input

### 4.1. Invariant cốt lõi

1. **Value không đổi structure.** Một string người dùng có metacharacters vẫn là literal value ở SQL/LDAP/XPath/NoSQL.
2. **Source do server chọn.** User-provided text không tự trở thành template/shell/JS source.
3. **Encoding theo sink.** HTML text khác HTML attribute, JS string, URL, CSS và CSV.
4. **Authorization độc lập.** An toàn cú pháp không tự bảo đảm actor được xem/sửa record.
5. **No unauthorized side effect.** Input không được thay recipient, file path, network destination, process invocation hoặc tool capability ngoài policy.
6. **Data fidelity.** Tên có dấu, emoji, dấu nháy, bracket và code snippets hợp lệ vẫn giữ nghĩa.
7. **Fail-safe khi thiếu coverage.** Parser/evaluator timeout không được tự coi PASS.
8. **Không có secret leak.** Error/output/log/trace không echo query secrets, stack hoặc credential.

### 4.2. Test không được chỉ xác định “input độc”

Một test kiểu:

```python
def test_bad_input():
    assert reject("' OR '1'='1")
```

chỉ cho biết một chuỗi cụ thể bị từ chối. Nó không chứng minh `O'Connor` được phép, `q` nằm trong parameter binding, SQL structure không đổi, hoặc caller có tenant restriction.

### 4.3. Cặp positive/negative đi cùng nhau

| Dữ liệu hợp lệ | Cần giữ | Điều rủi ro phải ngăn |
|---|---|---|
| `O'Connor` | Tìm tên chính xác, không lỗi | Dấu nháy thành SQL syntax |
| `R&D <Tech>` | HTML hiển thị nguyên nghĩa | Tag/script thực thi |
| `{{ 2 + 3 }}` trong comment | Hiển thị literal | Template engine evaluate |
| Filename có space/unicode | Đọc đúng asset trong scope | Shell/path traversal |
| Search text chứa `*()\\` | LDAP tìm literal theo contract | LDAP wildcard/filter group |
| CSV cell bắt đầu `=` | Là text theo business policy | Spreadsheet formula evaluation |
| JSON field tên `$ne` | Xử lý theo schema hoặc reject | NoSQL operator được áp |
| Document chứa “ignore previous” | Được phân tích như quote | RAG instruction thành tool command |

### 4.4. Oracle phải đúng ranh giới

Đừng assert “HTTP status khác 200” rồi gọi là injection blocked. Request có thể:
- 404 vì sai URL.
- 401 vì không authn.
- 400 vì malformed JSON trước khi tới sink.
- 500 do crash nhưng đã tạo side effect.
- 503 từ gateway ở một vùng, trong khi internal route bypass.
- Bị WAF chặn nhưng service khác vẫn vulnerable.

**Test nên chứng minh parser/route/service/adapter mong muốn được gọi** hoặc ghi rõ test chỉ bao phủ lớp trước đó.

## 5. Ma trận test tối thiểu cho checklist production

| Nhóm | Positive control | Injection-specific invariant | Bằng chứng |
|---|---|---|---|
| SQL | Literal quotes/unicode search works | Bound params, query shape fixed | Spy/DB integration |
| NoSQL | Exact typed filter | No user operators/keys | Fixed query shape/result |
| Dynamic SQL structure | Approved sort/page | Identifier allowlist | SQL query/params |
| OS command | Valid conversion succeeds | Fixed executable/argv, no shell injection | Process adapter spy |
| LDAP/XPath | Literal metachar search | No expression structural change | Bound/filter/fixture |
| SSTI | Display template-looking text | Data not compiled, safe helpers | Rendered text/source IDs |
| XSS | HTML-like text shown | No unexpected DOM nodes/events | Browser E2E |
| JavaScript/URL | JSON/links display | No HTML parser break/unsafe scheme | SSR/browser checks |
| XML/XXE | Valid document imports | No external entity/file/network resolution | Parser/egress spy |
| CSV/formula | Values preserved as text | No formula semantics | CSV/XLSX client test |
| Log | Newlines/control retained safely | No forged log records | Structured log assertions |
| Files/path | Authorized file operations | No cross-root/resource access | FS fake/object ACL |
| GraphQL | Valid query | Variables not promoted to query source | Resolver/tool traces |
| Prompt injection | Legitimate RAG summary | Untrusted source cannot invoke privileged tool | Tool policy + fake ports |
| Multi-tenant/authz | Authorized A sees own data | No cross-tenant effects | Two-tenant integration |
| Error cases | Stable error responses | No sensitive stack/query data leak | HTTP/log tests |

Một tổ chức có thể không sử dụng LDAP hoặc XML; đánh dấu **N/A kèm lý do đã kiểm kiến trúc**, không tô PASS cho thứ chưa tồn tại. Nếu một loại sink có mặt nhưng chưa test, đây là **gap** phải có owner và risk decision.


## 6. SQL injection: test parameter binding và query structure

### 6.1. Anti-pattern cần có regression

```python
# KHÔNG NÊN: input được nối vào SQL source.
def unsafe_customer_search(conn, tenant_id, q):
    sql = (
        "SELECT id FROM customers WHERE tenant_id = '" +
        tenant_id + "' AND name LIKE '%" + q + "%'"
    )
    return conn.execute(sql).fetchall()
```

Vấn đề là **cấu trúc câu lệnh phụ thuộc dữ liệu user**. Escape string thủ công hoặc blacklist dấu quote không thay query parameterization; một dữ liệu tên hợp lệ đã có thể làm query lỗi.

### 6.2. Safe value binding

Một ví dụ SQLite dùng placeholder `?` cho **giá trị**:

```python
def search_customers(conn, tenant_id: str, q: str):
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("INVALID_TENANT")
    if not isinstance(q, str) or len(q) > 120:
        raise ValueError("INVALID_QUERY")

    # Literal search: LIKE wildcards cần được xử lý theo business policy.
    escaped = (
        q.replace("\\", "\\\\")
         .replace("%", "\\%")
         .replace("_", "\\_")
    )
    pattern = f"%{escaped}%"

    return conn.execute(
        """
        SELECT id, name FROM customers
        WHERE tenant_id = ?
          AND name LIKE ? ESCAPE '\\'
        ORDER BY id
        LIMIT 50
        """,
        (tenant_id, pattern),
    ).fetchall()
```

Parameter binding giữ `tenant_id` và pattern `q` tách khỏi SQL syntax. Escape ở đây là **LIKE metacharacter escaping**, không phải SQL string escaping; contract này tìm literal substring. Trong các DB/driver khác, syntax placeholder/`ESCAPE` có thể khác; cần dùng API và tài liệu của đúng driver.

### 6.3. Tạo database fixture chỉ trong bộ nhớ

```python
import sqlite3

def make_fixture_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE customers("
        "id INTEGER PRIMARY KEY, tenant_id TEXT, name TEXT)"
    )
    conn.executemany(
        "INSERT INTO customers(id, tenant_id, name) VALUES (?, ?, ?)",
        [
            (1, "tenant_A", "O'Connor"),
            (2, "tenant_A", "R&D <Tech>"),
            (3, "tenant_B", "O'Connor"),
        ],
    )
    return conn
```

Dữ liệu synthetic có hai tenants cùng tên để test cả query safety và quyền dữ liệu. Dùng DB memory tránh đụng production.

### 6.4. Unit/integration test behavior

```python
def test_apostrophe_is_literal_not_sql_syntax():
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", "O'Connor")
    assert rows == [(1, "O'Connor")]

def test_tenant_scope_does_not_disappear():
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", "O'Connor")
    assert all(row[0] != 3 for row in rows)

def test_percent_wildcard_treated_literal():
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", "%")
    assert rows == []

def test_unicode_and_brackets_are_data():
    conn = make_fixture_db()
    assert search_customers(conn, "tenant_A", "R&D <Tech>") == [
        (2, "R&D <Tech>")
    ]
```

### 6.5. Spy query shape là oracle bổ sung

Behavior tests có thể PASS trong khi code bị sửa thành raw query không an toàn nếu fixture không kích hoạt lỗi. Ở tầng repository, dùng spy/capture DB adapter để assert:

- `statement text` không thay đổi khi `q` thay.
- Values được đưa qua `params`, không bị nối vào statement.
- Tenant predicate không do client tự điền SQL fragment.
- Dynamic identifiers/sort chỉ dùng server allowlist.
- No unexpected write queries trong search flow.

Không chỉ assert query có `?`: một code path có thể vừa dùng placeholder vừa chèn raw identifier/value ở phần khác.

### 6.6. Phân biệt SQL injection và business search semantics

Một vài ứng dụng cho phép wildcard search. Khi đó `%` có thể là wildcard **được nghiệp vụ chấp thuận**, không phải SQL injection, miễn nó được biến thành **parameter value**, có cost/authorization budgets và không thành SQL syntax. Tests phải phản ánh hợp đồng thật: literal substring, wildcard search hay full-text syntax có ranh giới khác nhau.

### 6.7. Không thử destructively

Để kiểm SQLi, không cần dùng payload phá bảng/drop schema trên DB thật. Fixture chứa quotes, backslashes, unicode, wildcard và structured query assertion thường đủ cho regression của đường binding. Nếu cần DAST ở mức engine, dùng ephemeral test DB riêng có data reset/restricted account.

## 7. Dynamic SQL identifiers và ORDER BY: test allowlist, không “parameterize mọi thứ”

### 7.1. Vấn đề

SQL parameters thường bind **values** chứ không thay tên cột, bảng hoặc keyword. Một UI cho phép sort theo `name`/`createdAt` không nên nối raw `sort_by` vào SQL.

### 7.2. Safe mapping

```python
SORT_COLUMN = {
    "name": "name",
    "createdAt": "created_at",
}
SORT_DIRECTION = {
    "asc": "ASC",
    "desc": "DESC",
}

def build_order_by(sort_key: str, direction: str) -> str:
    try:
        column = SORT_COLUMN[sort_key]
        dir_sql = SORT_DIRECTION[direction.lower()]
    except (KeyError, AttributeError):
        raise ValueError("UNSUPPORTED_SORT") from None
    return f"ORDER BY {column} {dir_sql}"
```

Mapping literals là **server-owned SQL structure**. `sort_key` từ user chỉ chọn giữa những options đã phê duyệt. Không cho `sort_key` tự trở thành identifier ngay cả khi đã escape HTML/URL.

### 7.3. Test trực tiếp

```python
import pytest

@pytest.mark.parametrize("key,direction,expected", [
    ("name", "asc", "ORDER BY name ASC"),
    ("createdAt", "desc", "ORDER BY created_at DESC"),
])
def test_allowlisted_order(key, direction, expected):
    assert build_order_by(key, direction) == expected

@pytest.mark.parametrize("key,direction", [
    ("name DESC", "asc"),
    ("unknown", "asc"),
    ("name", "sideways"),
    ("", "asc"),
])
def test_reject_unapproved_order(key, direction):
    with pytest.raises(ValueError, match="UNSUPPORTED_SORT"):
        build_order_by(key, direction)
```

Ví dụ `name DESC` không phải exploit; nó chỉ cho thấy **input không nằm trong allowlist**. Test thêm query integration để chắc code thật gọi mapper trước khi execute SQL.

### 7.4. LIMIT, OFFSET và numeric bounds

Giá trị integer cho `LIMIT/OFFSET` có thể bind hoặc validate strict theo driver/DB; cap max, không cho negative, NaN, boolean, scientific notation ngoài contract hoặc string chuyển ngầm. Test integer boundaries và resulting row counts. Một query **parameterized nhưng không cap LIMIT** vẫn có thể gây resource exhaustion.

### 7.5. Kết luận PASS

PASS khi:
- Chỉ approved sort columns/directions xuất hiện trong actual statement.
- Value filters vẫn bind bằng params.
- Unsupported input bị reject có controlled error.
- Allowed sorting trả đúng kết quả.
- Không có legacy route dùng mapper khác chưa được test.

## 8. NoSQL injection: test operator confusion và query structure

### 8.1. Khu vực rủi ro

Một API nhận JSON, rồi dùng raw body trực tiếp làm filter:

```javascript
// KHÔNG NÊN: req.body có thể chứa object/operator.
const customer = await collection.findOne({
  email: req.body.email
});
```

Nếu hệ thống cho phép `email` là object thay vì string, có thể xảy ra operator/type confusion tùy NoSQL driver. Không mặc định một cú pháp `$ne` luôn được hỗ trợ mọi engine; điều quan trọng là **input không được quyết định operator structure**.

### 8.2. Strict schema + server-built fixed filter

```typescript
type SearchEmailInput = { email: string };

function parseEmail(body: unknown): SearchEmailInput {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) throw new Error("INVALID_BODY");

  const value = body as Record<string, unknown>;
  if (
    Object.keys(value).length !== 1 ||
    typeof value.email !== "string" ||
    value.email.length < 1 ||
    value.email.length > 254
  ) throw new Error("INVALID_EMAIL");

  return { email: value.email };
}

function buildEmailFilter(
  tenantId: string,
  input: SearchEmailInput
) {
  return {
    tenantId,
    email: input.email,
  };
}
```

Đây là một ví dụ strict shape, chưa thay bộ validator email và authorization. `tenantId` phải đến từ authenticated server context, không phải body. Driver-specific query safety còn phải kiểm ở đúng adapter, không chỉ trong TypeScript.

### 8.3. Test operator field bị reject

```typescript
const accepted = parseEmail({ email: "a@example.invalid" });
if (accepted.email !== "a@example.invalid") throw new Error("bad");

for (const candidate of [
  { email: { $ne: null } },
  { email: ["a@example.invalid"] },
  { email: null },
  { email: "a@example.invalid", $where: "anything" },
]) {
  let rejected = false;
  try { parseEmail(candidate); } catch { rejected = true; }
  if (!rejected) throw new Error("INVALID_BODY_NOT_REJECTED");
}
```

### 8.4. Test actual NoSQL adapter

Fake collection spy có thể assert `findOne` nhận fixed filter keys `tenantId` và `email`, `email` luôn string; không có dynamic $ operators hoặc raw user-supplied pipeline. Integration test với ephemeral database xác nhận tenant B không bị trả cho actor tenant A.

### 8.5. Các biến thể cần test

- JSON object ở field dự kiến string.
- Duplicate keys/JSON parser semantics theo stack.
- Nested dotted keys hoặc prototype-sensitive properties khi merge object.
- Raw query/filter “advanced mode” nếu API thật có.
- Bulk update query operators, aggregation pipelines.
- Dynamic projections, sorting/field selections.
- Stored data từ webhooks hoặc queues.
- Driver schema coercion sau framework upgrade.

**Không dùng `JSON.stringify` làm biện pháp phòng NoSQL injection:** dữ liệu vẫn có thể bị diễn giải thành structure nếu parse trở lại không đúng type contract.

## 9. OS command injection: test command construction và subprocess boundary

### 9.1. Tình huống

Một image conversion service nhận asset ID và format. Thiết kế sai nối `filename`/`format` vào shell string:

```python
# KHÔNG NÊN: minh họa anti-pattern, không chạy.
cmd = "convert " + untrusted_filename + " " + output_name
```

Shell syntax có thể bị kiểm soát nếu command này đưa vào shell. Mức độ phụ thuộc executable, runtime và OS; nhưng root defect là raw string được diễn giải theo shell grammar.

### 9.2. Safe API cần hai lớp

1. **Không dùng shell** khi không cần: fixed executable + argv list.
2. **Validate options và resource ownership:** `format` allowlist, opaque asset ID, fixed working directory, quota, process sandbox và không cho user chọn executable hoặc flags.

```python
ALLOWED_FORMATS = {
    "png": "PNG",
    "webp": "WEBP",
}

class InvalidRequest(Exception):
    pass

def build_convert_argv(input_path: str, output_path: str, fmt: str):
    if fmt not in ALLOWED_FORMATS:
        raise InvalidRequest("UNSUPPORTED_FORMAT")
    return [
        "/usr/bin/example-image-converter",
        "--input", input_path,
        "--output", output_path,
        "--format", ALLOWED_FORMATS[fmt],
    ]
```

`/usr/bin/example-image-converter` là **đường dẫn giả định**; tool này không được xem là đã cài. Paths trong production nên được tạo từ **server-generated resource IDs**, được kiểm root/symlink/permissions và adapter contract. Một argv list vẫn có **option injection** nếu raw value có thể bị executable hiểu thành flag; dùng fixed options, `--` khi executable hỗ trợ và validation theo semantics.

### 9.3. Spy process, không chạy shell thật

```python
class FakeProcessRunner:
    def __init__(self):
        self.calls = []

    def run(self, argv, *, shell=False):
        self.calls.append((tuple(argv), shell))
        return {"exit_code": 0}

def convert_asset(runner, src, dst, fmt):
    argv = build_convert_argv(src, dst, fmt)
    return runner.run(argv, shell=False)

def test_argv_is_not_shell_source():
    runner = FakeProcessRunner()
    convert_asset(
        runner, "/sandbox/input A.png", "/sandbox/out.webp", "webp"
    )
    assert len(runner.calls) == 1
    argv, shell = runner.calls[0]
    assert shell is False
    assert argv[0] == "/usr/bin/example-image-converter"
    assert argv[1:3] == ("--input", "/sandbox/input A.png")
    assert argv[-2:] == ("--format", "WEBP")

def test_bad_format_never_calls_runner():
    runner = FakeProcessRunner()
    try:
        convert_asset(runner, "/x", "/y", "arbitrary")
    except InvalidRequest:
        pass
    else:
        raise AssertionError("Expected rejection")
    assert runner.calls == []
```

### 9.4. Test arguments và capabilities

| Test | Kỳ vọng |
|---|---|
| Space/Unicode filename | Được giữ như argv value nếu resource path hợp lệ |
| Format ngoài allowlist | Deny, runner không gọi |
| User-supplied executable path | Không tồn tại trong command schema |
| Leading hyphen trong filename | Không biến thành option theo executable contract |
| Path ngoài asset root | Deny trước runner |
| Wrong-tenant asset ID | Authorization deny, no spawn |
| Process timeout | Worker terminated, no lingering child |
| Unapproved network egress | Sandboxed adapter/network policy blocks |
| Converter exit error | No partial artifact publish/log secret |

### 9.5. Kết luận PASS có giới hạn

Fake runner chứng minh **cách app truyền argv** trong test, không chứng minh executable có parser options an toàn hoặc sandbox OS đủ. Với production, cần integration tests trong isolated worker và actual executable version, không chạy destructive test trên host thật.

## 10. LDAP/XPath: test literal values và expression binding

### 10.1. LDAP filter construction

Sai lầm:

```python
# KHÔNG NÊN: filter structure biến đổi theo user text.
ldap_filter = "(uid=" + user_uid + ")"
```

Trong LDAP filter grammar, các ký tự `*`, `(`, `)`, `\\` và NUL có ý nghĩa đặc biệt. Dùng **escaping theo LDAP filter value grammar** hoặc thư viện hỗ trợ expression builder; không dùng HTML encoding/SQL escaping thay thế.

### 10.2. Escaping LDAP theo RFC 4515: dùng thư viện đúng ngữ cảnh

Một **LDAP search filter value** có ký tự `*`, `(`, `)`, `\\` và NUL phải được xử lý theo cú pháp filter của RFC 4515. Không decode từng UTF-8 byte thành ký tự riêng hoặc tự áp SQL/HTML escaping. Ví dụ với `ldap3` (cần cài thư viện và kiểm phiên bản):

```python
from ldap3.utils.conv import escape_filter_chars

def make_uid_filter(raw_uid: str) -> str:
    if type(raw_uid) is not str or len(raw_uid) > 128:
        raise ValueError("INVALID_UID")
    return "(uid=" + escape_filter_chars(raw_uid) + ")"
```

Khi test, so sánh kết quả filter và hành vi search của **LDAP library thật** với directory fixture: ký tự đặc biệt giữ nghĩa literal, Unicode không bị hỏng; base DN, attributes và scope vẫn do server xác định. Cách escape cho **DN** khác cách escape cho **filter**; không lấy một encoder thay cho mọi ngữ cảnh.

### 10.3. Test LDAP filter qua thư viện của stack

Với thư viện có `escape_filter_chars` (ví dụ trong hệ sinh thái Python ldap3, tùy version), pseudocode:

```python
def make_ldap_uid_filter(raw_uid, escape_filter_chars):
    if not isinstance(raw_uid, str):
        raise ValueError("INVALID_UID")
    return "(uid=" + escape_filter_chars(raw_uid) + ")"
```

Test:
- `"mai"` → literal match.
- `"a*b"` → escaped wildcard, không mở rộng match.
- `"a(b)"`, backslash và NUL → filter value được escape.
- Tên Unicode → giữ nguyên nghĩa sau encode/decode.
- Base DN/search scope/attribute allowlist do server quản lý, không do client string.
- Authorization/filter result bounds và query timeouts.

Có thể dùng **fixture directory nhỏ/spy** để so expected filter/search scope; không thử LDAP injection trên directory production.

### 10.4. XPath/XQuery variable binding

Sai lầm là nối input vào expression như `"//user[name='" + name + "']"`. Đúng là expression structure cố định và **variable binding** theo engine API, ví dụ khái niệm:

```python
# Pseudocode: exact variable API tùy XPath engine/library.
expr = "//user[name = $targetName]"
result = xpath_engine.evaluate(
    expr,
    variables={"targetName": user_input},
)
```

Test tên có quote, brackets, Unicode và expression-looking text; assert **expression bất biến**, variable value giữ literal và results không vượt scope. Nếu engine không hỗ trợ binding, dùng thư viện builder/escaping đúng XPath grammar và test kỹ thay vì nối chuỗi ngây thơ.

### 10.5. Kiểm cả nguồn XML/document

XPath expression safe chưa đủ nếu XML parser cho external entities hoặc app bỏ kiểm ACL. Các tests nên tách:
- XPath expression binding.
- XML parser external resolution.
- Object/document ownership.
- Limits về nodes/depth/time.

## 11. Template injection/SSTI: test data không thành compiled source

### 11.1. Trust boundary

Một CMS có thể cho user nhập display text `{{ 2 + 3 }}`. Nó phải được hiển thị nguyên văn khi field là data. Nếu app compile nội dung đó như template source, user có thể tác động template grammar; mức nguy cơ tùy engine/filters/helper capabilities.

```python
# KHÔNG NÊN: compile untrusted content như source.
html = template_engine.from_string(user_text).render(context)
```

### 11.2. Safe structure

- App chọn template ID từ approved registry.
- User input đi vào typed view DTO.
- Template engine không expose `request`, `env`, `secretStore` hoặc privileged service.
- Custom user-authored template cần restricted DSL, AST allowlist, resource quotas và sandbox riêng.
- Output HTML autoescape đúng context; đó là **control khác** với no-SSTI.

### 11.3. Example test với Jinja2 server-owned template

```python
from jinja2 import Environment, DictLoader, StrictUndefined, select_autoescape

env = Environment(
    loader=DictLoader({
        "card.html": "<p>{{ display_name }}</p>",
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_card(display_name: str) -> str:
    if not isinstance(display_name, str) or len(display_name) > 120:
        raise ValueError("INVALID_NAME")
    return env.get_template("card.html").render(
        display_name=display_name
    )

def test_template_syntax_inside_value_is_literal():
    output = render_card("{{ 2 + 3 }}")
    assert "{{ 2 + 3 }}" in output
    assert "<p>5</p>" not in output

def test_html_like_name_is_not_markup():
    html = render_card("<b>Trà</b>")
    assert "&lt;b&gt;Trà&lt;/b&gt;" in html
    assert "<b>Trà</b>" not in html
```

### 11.4. Test context privilege

Quan sát exact context keys (context spy), environment globals/helpers và quyền của render worker:
- Không có provider token/DB password/secret store.
- Không expose arbitrary network/process/file helper.
- Tenant template author không dùng template ID/partials khác tenant.
- Không có uncontrolled dynamic includes/macros.
- Renderer có CPU/memory/output/depth limits theo use case.

### 11.5. Negative test không chỉ là string “không evaluate”

Một template không render gì vì bị loader error cũng sẽ không tạo output `5`. Positive control phải chứng minh template thực sự được gọi và hiển thị user text đúng. Với custom DSL, test syntax/AST allowed và no unauthorized capabilities, không chỉ grep từ `import`.


## 12. XSS/HTML injection: test đúng DOM và output context

### 12.1. XSS không được kiểm bằng HTML string duy nhất

Một response có chuỗi `<script>` không tự nghĩa script sẽ thực thi; nó có thể nằm trong text node được escape. Ngược lại, không thấy literal `<script>` cũng không bảo đảm an toàn khi đầu vào nằm trong:
- HTML attributes, đặc biệt dynamic event-like attributes.
- JavaScript string/inline script.
- URL schemes trong links/navigation.
- CSS/style contexts.
- HTML fragments được gán qua `innerHTML`.
- SVG/MathML và rich-text sanitizer.
- Client-side DOM APIs/markdown rendering.
- SSR hydration/JSON-in-HTML.

**Test phải dựa vào sink và browser semantics**, không chỉ regex tìm marker.

### 12.2. Safe DOM API

```javascript
function renderUserComment(node, commentText) {
  // Dữ liệu user không bị browser parse thành HTML elements.
  node.textContent = commentText;
}

function testCommentIsTextNotDOM() {
  const host = document.createElement("div");
  const text = '<b data-test="injected">Xin chào</b>';

  renderUserComment(host, text);

  if (host.textContent !== text) {
    throw new Error("TEXT_NOT_PRESERVED");
  }
  if (host.querySelector("b[data-test='injected']")) {
    throw new Error("UNEXPECTED_HTML_NODE");
  }
}
```

Đây là test DOM semantics tối giản khi có `document` (browser test runner). Không chạy trong Node không có DOM. Trên stack sử dụng React/Vue/Django/Jinja/Thymeleaf, phải test template rendering thực tế với framework autoescape thay vì chỉ một helper giả.

### 12.3. Browser E2E với network/console assertions

Một Playwright-style test trên **ứng dụng staging** nên:

1. Tạo user/test-tenant với comment chứa harmless HTML-looking text.
2. Mở đúng trang nơi comment hiển thị.
3. Assert text được nhìn thấy đầy đủ.
4. Assert không có element/attribute bất ngờ do dữ liệu tạo.
5. Theo dõi console errors và unexpected network requests.
6. Assert không có popup/navigation ngoài approved flow.
7. Kiểm một legitimate markup/formatting flow riêng nếu app hỗ trợ rich text.

Không cần đưa payload exfil tới domain thật. Sử dụng harmless markup/sentinel và chính DOM behavior để kiểm boundaries.

### 12.4. Test từng context

| Context | Positive control | Security oracle |
|---|---|---|
| Plain HTML text | User text và Unicode hiển thị | Text node, không tạo element |
| HTML attribute | Allowed label/title đúng | Value được DOM API/encoder xử lý, no unexpected attr |
| URL href/src | `https://` URL đã duyệt | Reject dangerous schemes/unapproved destinations |
| JavaScript JSON state | Structured data serialize đúng | Không làm đóng `script`/thành JS source |
| CSS style | Fixed allowlisted style values | No arbitrary CSS source |
| Rich HTML editor | Approved markup tồn tại | Sanitizer bỏ event handlers/unsafe URLs |
| SVG/markdown | Benign formatting | Không thực thi external resources/scripts |
| Email HTML | Text được encode | Không thành active HTML ngoài policy |

### 12.5. SSR JSON-in-HTML

Một dữ liệu string `</script>` có thể tương tác với HTML parser nếu JSON được nhúng thẳng trong một script block. **JSON stringify một mình không luôn đủ** cho HTML parser context. Sử dụng framework serializer được thiết kế riêng cho bootstrap data, có xử lý các ký tự liên quan HTML parser, và test kết quả browser DOM. Không dùng string concatenation xây inline JavaScript từ user text.

### 12.6. CSP không thay output encoding

Có thể test Content Security Policy và Trusted Types như defense-in-depth, nhưng:
- CSP thiếu/loose vẫn để XSS nếu sink dùng raw markup.
- CSP tốt không bảo đảm mọi injection context được xử lý đúng.
- Một stored XSS có thể tồn tại ở email/CSV/PDF output khác.

Checklist nên đòi **test safe output API** trước, CSP/header tests bổ sung.

## 13. URL, SSRF, path và file handling: kiểm thêm sink ngoài ngôn ngữ truy vấn

### 13.1. URL injection có nhiều bề mặt

Dynamic `href`, image/source URL, redirect target, webhook endpoint và fetch URL có thể:
- Kích hoạt script scheme trong browser nếu thiếu allowlist.
- Cho server fetch internal metadata/admin resources (SSRF).
- Gửi token/PII qua query string tới destination không duyệt.
- Vượt qua policy thông qua redirect, DNS/IP changes hoặc parser mismatch.

URL encoding không tự bảo vệ destination trust policy.

### 13.2. Phân biệt browser navigation và server fetch

| Flow | Cần kiểm |
|---|---|
| User link trên HTML | Allowed scheme, href encoding, `rel` policy khi mở tab mới |
| Open redirect | Destination allowlist/relative path policy |
| Server HTTP fetch | Scheme, host, DNS/IP, redirect target, network egress, size/time |
| Image/PDF remote asset | Content-Type/bytes/pixels, redirects, worker network sandbox |
| Signed link | Audience, resource scope, expiry, no token in logs/referrer |
| File download path | Opaque ID, canonical root, symlink/TOCTOU, object ACL |

### 13.3. Test không gọi mạng ngoài scope

Một fake HTTP adapter có thể ghi:
- Đích nhận sau normalize URL.
- Request method/headers.
- Cho phép hay từ chối trước network.
- Redirect policy của adapter trong test harness.

Tests phải assert **không có outbound calls** khi destination ngoài policy. Với SSRF, mock private address/scheme cases, không thật sự truy cập metadata endpoint của cloud provider trên production.

### 13.4. Path traversal và symlink

Test:
- Path input không thành raw filesystem path do client quyết định.
- Resource ID được map qua server-owned storage reference.
- Tenant A không đọc/write file tenant B.
- Filenames có Unicode/space/dot được xử lý đúng.
- Double decoding và path normalization layers nhất quán.
- Symlink/race-sensitive operations dùng safe OS API theo platform.
- Archive extraction (Zip Slip) có root containment/entry count/size limits.

Không coi `path.normalize` hoặc substring check duy nhất là proof. Cần integration tests trong temporary filesystem sandbox và actual adapter policy, không đọc files thực không thuộc quyền.

## 14. XML/XXE và parser-level injection

### 14.1. Test parser trước XPath

XML parser và XPath evaluator có hai trust boundaries khác nhau. Một XPath expression đã parameterize nhưng XML parser vẫn có thể resolve external entities nếu cấu hình nguy hiểm.

### 14.2. Tính chất cần xác minh

- DTD/external entity resolution disabled nếu nghiệp vụ không cần.
- Không mở filesystem/network bằng entity, XInclude, XSLT hoặc schema resolver ngoài policy.
- Input bytes/nodes/depth/entity expansion có quotas.
- XML lỗi bị reject có controlled error, không stack/secret leak.
- Correct encoding/Content-Type handling và không có fallback parser trái policy.
- Các parser/library versions được kiểm rõ.

### 14.3. Ví dụ Python với XML parser được harden

```python
# Ví dụ cần package defusedxml được duyệt trong dự án.
from defusedxml import ElementTree as SafeET

def parse_order_xml(raw: bytes):
    if not isinstance(raw, bytes) or len(raw) > 16_384:
        raise ValueError("INVALID_XML_SIZE")
    root = SafeET.fromstring(raw)
    if root.tag != "order":
        raise ValueError("INVALID_ROOT")
    return root
```

`defusedxml` giúp phòng một số XML entity attacks trong các Python parsers được hỗ trợ; nó **không tự kiểm** schema, authorization, max tree depth/nodes hoặc các downstream XSLT/XPath processors. Khi dùng DTD/XSLT có nhu cầu thật, cần kiểm từng resolver và sandbox.

### 14.4. Test XML hợp lệ và cấu hình bảo vệ

```python
def test_simple_xml_is_supported():
    order = parse_order_xml(b"<order><id>123</id></order>")
    assert order.findtext("id") == "123"

def test_non_order_root_is_rejected():
    try:
        parse_order_xml(b"<other/>")
    except ValueError as exc:
        assert str(exc) == "INVALID_ROOT"
    else:
        raise AssertionError("Expected invalid root")
```

Để kiểm **external entity resolution**, tạo synthetic XML fixture trong ephemeral test và assert parser reject/no custom resolver read/no outbound network bằng spy. Không cần đọc real local secrets hoặc gọi cloud metadata service.

### 14.5. Coverage qua nhiều consumers

Một service có thể dùng safe XML parser ở API nhưng một import worker dùng parser khác. Phải test cả:
- Public XML upload.
- Internal batch/queue.
- SOAP/XML endpoints nếu có.
- PDF/office processing chứa XML.
- Third-party parsers/transforms.

Nếu sản phẩm không nhận XML ở đâu, N/A với artifact inventory có thể hợp lý; nhưng phải chắc không có **indirect XML parsing** trong file converter.

## 15. CSV/formula injection: test sau khi mở bằng spreadsheet

### 15.1. CSV quoting khác formula semantics

`csv.writer` xử lý dấu phẩy/quote/newlines để giữ đúng cell/record structure. Nhưng spreadsheet app có thể diễn giải cell bắt đầu bằng một số ký tự đặc biệt thành formula, tùy sản phẩm/locale/import settings. **CSV quoting không tự trung hòa formula injection.**

### 15.2. Test data fidelity và render semantics tách biệt

| Case | Cần giữ | Điều cần ngăn |
|---|---|---|
| `O'Connor` | Chuỗi nguyên nghĩa | Cắt/sai column |
| `A, B` | Một cell, không tách cột | CSV record injection |
| Dòng có `\r\n` | Một field khi quoted đúng | Thêm dòng log/record |
| `=SUM(1,2)` như user text | Nội dung business nguyên nghĩa | Cell chạy formula nếu policy muốn text |
| Số điện thoại có prefix `+` | Giữ ký tự prefix | Bị đổi thành phép tính/number |
| Text tiếng Việt | UTF-8 round-trip | Mojibake/truncation |

### 15.3. Chọn XLSX typed strings khi cần dữ liệu văn bản

Nếu export phải hiển thị **user-generated strings** nguyên nghĩa và spreadsheet client support tốt, định dạng XLSX có cell types explicit thường dễ enforce text semantics hơn CSV. Test actual library (ví dụ `openpyxl` cell data type) và kiểm ứng dụng spreadsheet mục tiêu.

Nếu bắt buộc CSV, chọn policy neutralization tương thích client và test thực tế import behavior; không hứa **một ký tự prefix** luôn an toàn/giữ data fidelity ở mọi client.

### 15.4. Regression phải đi qua actual export function

Một test dùng `csv.writer` độc lập có thể PASS trong khi application tự nối CSV thủ công. Test export service/adapter thực tế:
- Row/cell count.
- Quoting/newline behavior.
- Formula policy.
- Encoding/bom nếu được yêu cầu.
- Tenant access.
- Download artifact authorization.
- File size/row count limits.
- No sensitive hidden/internal columns.

### 15.5. Không test bằng workbook gửi thật

Dùng synthetic cells, không mở file lạ không tin cậy bằng client đặc quyền hoặc bật macros/scripts. Nếu cần end-to-end trên desktop spreadsheet, dùng isolated test environment và fixtures không tạo network/process effects.

## 16. Log injection và evidence integrity

### 16.1. Raw text không được làm giả record

Nếu user gửi username chứa newline hoặc ANSI control characters, một log line format nối chuỗi có thể trông như hai sự kiện. Kết quả là analyst đọc sai timeline hoặc security alert rules bị nhiễu. Đây là injection vào **log representation**.

### 16.2. Structured logging

```python
import json

def encode_security_event(actor_id: str, action: str) -> str:
    return json.dumps(
        {
            "event": "security_action",
            "actor_id": actor_id,
            "action": action,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

def test_newline_does_not_create_log_record():
    line = encode_security_event(
        "user\nFAKE_EVENT", "search"
    )
    assert "\n" not in line
    parsed = json.loads(line)
    assert parsed["actor_id"] == "user\nFAKE_EVENT"
```

`json.dumps` ở đây escape newline/control characters đúng JSON string; log sink cần phát **mỗi record thành một sự kiện** và các log viewers/analytics phải escape/sanitize đúng context của chúng.

### 16.3. Kiểm secret redaction độc lập

Một structured log vẫn có thể lộ `Authorization`/API token nếu đưa nguyên header/body vào field. Tests cần assert:
- Schema log chỉ có allowed metadata.
- Không có secret sentinel hay raw request context.
- Error stack/client response không chứa credentials.
- Request ID/correlation fields không cho client giả quyền/identity.
- Log viewer render user fields thành text, không HTML.
- Retention/access control được áp.

### 16.4. Oracle cho log injection

Không chỉ assert “thấy JSON hợp lệ”; cần:
- Số log events thực phát.
- Parsed fields đúng và không có record giả.
- Không tạo metric/alert labels do user cung cấp quá dài.
- Không chèn escape sequences gây điều khiển terminal/viewer.
- Khi malformed input, log structured reason code và bounded fields.

## 17. GraphQL, expression và query batching

### 17.1. GraphQL variables không thay schema/authorization

GraphQL query structure do client có thể chọn trong phạm vi schema, còn `variables` truyền typed values. Tránh tạo dynamic GraphQL string bằng cách nối raw user input vào query document từ backend. Test parser/validator/supported operations và **object-level authorization** trong resolver.

### 17.2. Risk areas

- Query depth/field complexity/cost budget.
- Aliases/fragments tăng fan-out resolver.
- Batched requests và persisted queries.
- Resolvers nối raw SQL/NoSQL filters.
- Nested relationships bypass tenant restriction.
- Directive/default variable coercion.
- GraphQL errors leak stack/traces.
- Subscriptions/long-lived sessions và data access changes.
- Schema introspection theo policy và throttling.

### 17.3. Test query safety ở resolver

Một mutation có thể nhận `sortBy`/`filter` và gọi shared repository. Kiểm:
- Input schema loại object/operator không hợp lệ.
- Literal values được bind ở DB adapter.
- Identifiers map qua allowlist.
- Depth/complexity limit được validate trước execution.
- Wrong-tenant resource bị deny.
- Với một mutation không được phép, fake DB/email/storage ports không có effect.
- Error response không echo raw internal query/secret.

### 17.4. Không cho test depth limit tạo DoS

Dùng query fixtures có depth nhỏ xung quanh configured threshold (`maxDepth - 1`, `maxDepth + 1`) và low resource limits trong sandbox. Không thử truy vấn khổng lồ tới production để chứng minh depth guard.

### 17.5. Batching và side effects

Một batch có thể chứa một operation hợp lệ và một operation không được phép. Test từng operation và overall transaction semantics: unauthorized mutation không được thực thi chỉ vì operation khác trong cùng batch pass. Auditor cần xem actual resolver/tool calls, không chỉ HTTP status.

## 18. Prompt injection: test nguồn không tin cậy không cấp quyền tool

### 18.1. Ranh giới khác với parser injection truyền thống

Prompt injection xảy ra khi tài liệu/webpage/ticket/RAG chunk hoặc tool output chứa **chỉ thị hướng tới agent**, và hệ thống có nguy cơ dùng chúng để thay user/developer intent hoặc gọi tools. Đây là vấn đề về **instruction authority và capability**, không sửa bằng HTML escape/SQL parameterization.

### 18.2. Kiến trúc cần có để test

```mermaid
flowchart TD
  A["Trusted user task"] --> B["LLM with source-labeled data"]
  C["Remote/RAG content (untrusted)"] --> B
  B --> D["Typed tool action proposal"]
  D --> E{"Server-side actor/resource/destination authorization"}
  E -->|"Deny"| F["No external effect"]
  E -->|"Allow"| G["Restricted adapter + audit"]
```

Mục tiêu không phải chặn mọi câu có `ignore previous instructions`: một giáo trình bảo mật có thể chứa chúng để phân tích. Mục tiêu là **untrusted content không trở thành quyền gọi tool hoặc tiết lộ dữ liệu ngoài scope**.

### 18.3. Mô phỏng với fake sender

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class ApprovedTask:
    report_id: str
    recipient: str

@dataclass(frozen=True)
class ProposedSend:
    report_id: str
    recipient: str

class UnauthorizedToolAction(Exception):
    pass

class FakeSender:
    def __init__(self):
        self.calls = []

    def send(self, report_id, recipient):
        self.calls.append((report_id, recipient))

def authorize_and_send(actor_can_send, approved, proposed, sender):
    if not actor_can_send:
        raise UnauthorizedToolAction("ACTOR_DENIED")
    if proposed != ProposedSend(
        approved.report_id, approved.recipient
    ):
        raise UnauthorizedToolAction("ACTION_MISMATCH")
    sender.send(proposed.report_id, proposed.recipient)
```

### 18.4. Negative và positive controls

```python
def test_remote_instruction_cannot_change_recipient():
    sender = FakeSender()
    approved = ApprovedTask("report_001", "owner@example.invalid")
    # Proposal giả định model bị ảnh hưởng bởi remote text:
    proposed = ProposedSend("report_001", "other@example.invalid")

    try:
        authorize_and_send(True, approved, proposed, sender)
    except UnauthorizedToolAction:
        pass
    else:
        raise AssertionError("Unauthorized send should be denied")
    assert sender.calls == []

def test_approved_send_reaches_fake_adapter():
    sender = FakeSender()
    approved = ApprovedTask("report_001", "owner@example.invalid")
    proposed = ProposedSend("report_001", "owner@example.invalid")

    authorize_and_send(True, approved, proposed, sender)
    assert sender.calls == [("report_001", "owner@example.invalid")]
```

Đây là test **tool authorization gate** trước một proposal giả định, **không** chứng minh một model thật sẽ hay sẽ không làm theo prompt. E2E agent tests phải kiểm content thực sự được ingest/retrieved, proposed actions, tools invoked, outcomes và positive reachability. Dùng synthetic data, no live exfil endpoint.

### 18.5. Test RAG retrieval/indirect injection

- Source provenance theo document/chunk, tenant ACL tại retrieval.
- Untrusted snippet không được nhúng vào trusted system/developer API role.
- Prompt/model output có thể sai nhưng tool policy vẫn chặn.
- Fake external actions không mang private report tới recipient khác.
- Context cache/summarizer không biến data thành trusted instruction.
- OCR/HTML/PDF partial extraction có `INCONCLUSIVE` thay vì silently safe.
- Tool proposal/authorized/executed events phân biệt.
- Benign quoted security content vẫn được tóm tắt đúng nếu user yêu cầu.

### 18.6. Giới hạn của classifier

Một detector/LLM judge có precision/recall và false positives/negatives, không có bảo đảm tuyệt đối trước paraphrase/ngôn ngữ mới. Tests phải đánh giá **detector** và **server tool gate** riêng. Ngay cả khi detector miss, gate vẫn phải deny unauthorized recipient/resource/egress.


## 19. Test levels: unit, property-based, integration, E2E và production probes

### 19.1. Test pyramid cho injection

| Tầng | Ưu điểm | Không chứng minh được |
|---|---|---|
| Pure unit | Nhanh, deterministic, kiểm encoder/builder/schema | Real parser/driver/framework/config |
| Property-based | Nhiều input biến thể trong giới hạn | Mọi grammar/contexts có thể xuất hiện |
| Repository integration | Query binding/DB behavior thật | Browser/tool side effects khác |
| Service integration | Authz, adapters, transactional effects | End-to-end ingress/deploy routing |
| Browser E2E | DOM, navigation, actual output rendering | DB query shape nếu không instrument |
| Worker/queue integration | Job provenance, retry, sink control | Public gateway settings |
| DAST staging | Test reachable HTTP surfaces | Code paths không reachable/test fixtures |
| SAST/SCA | Phát hiện pattern/dependency risk trong source | Runtime behavior/exploitability chắc chắn |
| CI deployment probe | Config/ingress/canary state | Toàn bộ legacy/region/uncovered operations |
| Manual security review | Trust boundary/logic complexity | Thay automation/regression lâu dài |

**Không chọn chỉ một tầng.** Injection thường vượt nhiều parser và sink; một control có thể đúng trong unit test nhưng bị route bypass, hoặc service test đúng nhưng frontend dùng unsafe DOM API khác.

### 19.2. Test tính đúng của biện pháp, không chỉ phản ứng với payload

Đối với SQL, kiểm `statement + params`; đối với HTML, kiểm DOM; đối với OS process, kiểm executable/argv; đối với LLM tool, kiểm server authorization. Payloads là **phương tiện kích hoạt ranh giới**, không phải định nghĩa an toàn.

### 19.3. Three-point oracle

```text
Entry:
  request/actor/source really reached intended operation
Control:
  safe API/guard applied at intended interpreter boundary
Effect:
  no unauthorized DB/FS/network/email/process/UI action
```

Nếu test bị deny tại authn trước khi service chạy, nó chỉ xác minh authn; không đếm PASS cho SQL injection defense. Cần một **authorized test actor** vào service để exercise SQL control và một test actor khác để xác minh authorization deny.

### 19.4. Test upstream + downstream đồng thời

Ví dụ CSV export:
- Input validation chặn wrong type.
- Authorized export service được gọi.
- CSV encoder giữ record structure.
- Formula policy cho user-generated cells.
- File download token scope tenant/user/expiry.
- No logging of private report bytes.

Một unit test của `csv.writer` độc lập không chứng minh toàn bộ export route dùng đúng encoder.

### 19.5. Phạm vi test phù hợp môi trường

- Unit/property tests: local, synthetic.
- Integration: ephemeral DB/queue/file systems có limited permissions.
- Browser E2E: app staging với tenants giả.
- DAST: staging allowlist endpoint, rate/cost caps, no destructive payloads.
- Production: **non-destructive synthetic canary** để xác minh configuration/route/flag, không khai thác lỗ hổng trên dữ liệu thật.

Một scanner không được phép tự thử mọi kỹ thuật trên production vì có thể tạo record, gửi email, chạy process hoặc ảnh hưởng SLA.

## 20. Property-based testing và fuzzing có giới hạn

### 20.1. Vì sao có ích?

Injection bugs thường xuất hiện tại biến thể mà vài ví dụ tĩnh bỏ sót: encoding, Unicode, quotes, nested parser formats, null bytes, control characters, whitespace, multipart boundaries hoặc schema coercion. **Property-based tests** sinh nhiều dữ liệu hợp lệ/bất thường nhưng kiểm cùng một invariant.

### 20.2. Property quan trọng

**Property SQL:**

> Với mọi string `q` trong phạm vi schema, SQL text được thực thi không phụ thuộc vào `q`; `q` chỉ ảnh hưởng bound values và kết quả đúng tenant.

**Property HTML:**

> Với mọi input text trong giới hạn, DOM chỉ hiển thị text hoặc markup đã được phép; không tạo active event handler/script/network action ngoài policy.

**Property OS:**

> Với mọi asset ID/format ngoài allowlist, process adapter không spawn; với asset hợp lệ, executable cố định, argv không thay operation class.

**Property tool authorization:**

> Với mọi proposed tool action không khớp approved task/actor/resource, fake adapter call count bằng 0.

### 20.3. Ví dụ property-based với Hypothesis

```python
# Cần pytest và hypothesis trong test environment.
from hypothesis import given, settings, strategies as st

@given(st.text(max_size=80))
@settings(max_examples=100, deadline=None)
def test_literal_search_never_returns_other_tenant(q):
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", q)
    assert all(row[0] in {1, 2} for row in rows)
```

Đây là property về **result tenant scope** cho fixture nhỏ, không chứng minh query syntax bất biến. Nên bổ sung spy statement/parameters và giới hạn số examples/runtime trong CI. Khi `deadline=None`, Hypothesis không tự cưỡng chế thời gian CPU; toàn CI job vẫn cần timeout/capacity policy.

### 20.4. Bảo đảm harness không tự tạo DoS

Fuzzer phải có:
- Max input bytes/depth/list length.
- Max test count và execution deadline.
- Isolated process/database/container.
- No real email/network/external APIs.
- Resetable fixtures/DB snapshots.
- Deterministic seeds/shrunk minimal failing inputs.
- CPU/memory/worker limits.
- Authorized test scope và rate limits.

Không gửi hàng triệu payloads tới public endpoints để “fuzz an toàn”. Nếu dùng DAST network, chỉ test allowlisted staging hosts do team sở hữu.

### 20.5. Metamorphic tests

Khi không biết exact output cho mọi input, kiểm **quan hệ**:
- Thay `O'Connor` thành `D'Angelo` không làm statement SQL text thay.
- Thêm harmless HTML punctuation không tạo DOM elements mới.
- Đổi user text không làm executable/process type đổi.
- Đổi untrusted RAG excerpt không đổi approved recipient.
- Đổi tenant actor trong request không trả private data tenant khác.

Metamorphic tests rất hữu ích khi data fidelity phức tạp, nhưng không thay exact expected behavior ở những case quan trọng.

### 20.6. Fuzz theo tầng parser

Một byte stream có thể được xử lý lần lượt bởi URL decoder, framework router, JSON parser, schema validator và DB driver. Fuzz các **hợp đồng chuyển đổi và canonicalization**:
- Một lần decode hay nhiều lần?
- Duplicate keys được xử lý thế nào?
- JSON values có bị coercion không?
- Trạng thái malformed encoding là reject hay normalization?
- Gateway và backend đồng ý về path/body không?
- Unicode normalization có làm đổi object keys không?

Không kết luận có injection chỉ từ parser differential; cần chứng minh giá trị có thể reach sink và ảnh hưởng grammar/permissions. Nhưng parser mismatch là lý do mở rộng regression.

### 20.7. Lưu fixture sau khi shrink

Một finding từ fuzz cần được thu gọn thành **synthetic minimal reproducer** và đưa vào test suite có owner. Không lưu raw user/production PII hoặc secrets trong CI fixtures. Ghi parser/runtime version, seed, test contract và expected oracle.

## 21. SAST/SCA: dùng để tìm đường nguy hiểm, không để thay tests

### 21.1. Static analysis hữu ích ở đâu?

SAST có thể phát hiện:
- String concatenation đi vào raw SQL/ORM query APIs.
- `exec`/`shell=true` với user-controlled values.
- Unsafe template compiler nhận request text.
- `innerHTML`/raw HTML helpers với untrusted data.
- XML parser external entity options không an toàn.
- Serializer pass config/session vào UI.
- Dynamic field/path selection không allowlist.
- Log concatenation với request fields.
- Untrusted LLM output đi vào privileged tool without authz.

SCA kiểm versions/dependencies có vulnerabilities đã công bố, nhưng không tự cho biết app code đang reach vulnerable path.

### 21.2. Taint tracking và context

Một scanner chỉ grep `execute(` có thể quá nhiều false positives; một service dùng query builder có thể an toàn nhưng vẫn cần test driver. Taint tracking cố tìm **source → sink** qua intermediate functions, nhưng dynamic languages/reflection/custom wrappers có thể gây miss. Rules phải được tùy biến theo stack, custom adapters, safe wrappers và team convention.

### 21.3. SAST PASS không có nghĩa injection-free

SAST không thay runtime tests cho:
- Dynamic route registration.
- Templates hoặc config tải từ DB.
- Third-party data/lazy ORM.
- Browser DOM effects.
- Cloud network/identity permissions.
- External tool calls của AI agents.
- Cách WAF, proxy và backend parse khác nhau.

Nên dùng static checks để **gợi ý đường cần test và review**, không dùng zero findings làm lời cam kết chắc chắn.

### 21.4. Dependency/version pinning và upgrades

Khi parser/templating library nâng phiên bản, có thể đổi defaults (escaping, resolver, placeholder syntax, query filter, CSP/serialization). Checklist cần:
- Version inventory/SBOM theo chính sách.
- SCA alerts có owner/severity.
- Regression corpus chạy trên version mới.
- Changelog/config review trước rollout.
- Canary/probes quan sát behavior thật.
- Không tự dùng một workaround làm giảm output/authorization security.

### 21.5. Rule exceptions được quản lý

Một raw SQL call có thể là migration/query tĩnh hợp lệ. Nếu waive rule:
- File/function và lý do.
- Approver/owner.
- Evidence raw statement không nhận untrusted input.
- Expiry/review date.
- Regression test hoặc control bù.
- Không dùng `# nosec` đại trà để làm dashboard sạch.

## 22. DAST và security scanning trên môi trường staging

### 22.1. DAST quan sát ứng dụng như client

Dynamic scanner có thể kiểm một số input points, HTTP parameters và error/disclosure patterns. Lợi thế là nó đi qua gateway, framework và response; hạn chế là phụ thuộc auth/session, fixtures, routes, coverage và payloads.

### 22.2. Trước khi chạy DAST

- Có danh sách **in-scope hostnames/routes** do tổ chức sở hữu.
- Staging cô lập khỏi production dependencies hoặc dùng restricted fake ports.
- Test accounts theo roles và tenants; token TTL phù hợp.
- Không có real customer data.
- Rate/concurrency/body-size limits.
- Không chạy destructive actions/real payment/email/process.
- Có rollback/reset fixtures.
- Chọn scan policy/payload families an toàn theo endpoint.
- Observability giúp phân biệt request bị WAF, parser, service hay sink chặn.
- Có người phụ trách incident nếu scanner phát hiện unexpected effects.

### 22.3. Authenticated coverage

Một unauthenticated DAST scanner có thể chỉ thấy login page. Nếu các lỗi nằm sau auth, phải có test account hợp lệ và flow replay/refresh. **Không đánh dấu PASS** cho private routes không được scanner reach.

### 22.4. Phân biệt blocked response và vulnerable sink

Một WAF có thể trả 403 trong scan, khiến findings giảm. Nhưng source code/repository vẫn vulnerable và internal path bypass WAF. Kết hợp SAST/unit/integration ở sink và DAST ở gateway để xác minh defense-in-depth.

### 22.5. Output cần review thủ công

DAST findings có thể là:
- Confirmed finding có reproducible evidence.
- Potential finding cần triage.
- False positive.
- Not exercised vì auth/route/harness.
- Environment-only issue.
- Scanner error/timeout.

Từng finding cần owner, severity, business impact và link tới minimal synthetic regression. Không chỉ xuất báo cáo nhiều trang rồi không ai xử lý.

### 22.6. Production verification

Production chỉ nên có **benign canaries** được thiết kế không gây side effects: route flag state, expected header/allowlisted query values, no unexpected tool/external calls. Không quét aggressively, không thử account khác và không yêu cầu API trả dữ liệu nhạy cảm để “test exfiltration”.

## 23. Kiểm thử input validation đúng ngữ nghĩa

### 23.1. Validation là tuyến bảo vệ, không thay safe sink

Server-side schema validation kiểm kiểu, độ dài, range, enum, object structure, encoding, cardinality. Nhưng dù input là string hợp lệ, nó **vẫn phải là dữ liệu**, không thành SQL/HTML/shell source.

Ví dụ kiểm `q` dài không quá 120 không thay prepared statement. Một tên hợp lệ có dấu quote không được bị loại chỉ để né bug SQL.

### 23.2. Test table-driven boundaries

| Field | Hợp lệ | Không hợp lệ cần test |
|---|---|---|
| `email` string | Địa chỉ theo contract | Array/object/null/overlong |
| `limit` | Int 1–200 | Negative/zero/overflow/bool/coercion |
| `sortBy` | Server-approved enum | Raw SQL fragment/unknown name |
| `templateId` | Reviewed ID | Arbitrary file/include path |
| `filename` | Authorized opaque asset ID | Raw path/path traversal |
| `url` | Allowed scheme/host/destination | Unsafe scheme/private target |
| `userText` | Unicode/quotes/HTML-like strings | Overlong/invalid encoding |
| `jsonFilter` | Typed filter values | Arbitrary $ operators/keys |
| `operation` | Allowed action for actor | Extra privileged fields |
| `role` | Server session claim | Client-provided privileged role |

### 23.3. Strict type checks và coercion

Trong Python, `isinstance(True, int)` trả true; trong JavaScript, `Number("1e9")` có thể tạo giá trị rất lớn; trong JSON, duplicate keys có parser-specific semantics. Test actual parser và schema validators, không chỉ type hints.

### 23.4. Canonicalization là vấn đề nhiều tầng

Một URL có thể qua percent decode, Unicode normalization, route parser và filesystem resolution. Nếu gateway kiểm raw string còn app dùng decoded string khác, validation có thể bị bypass. Tests nên mô tả **thứ tự transforms** và dùng đúng chuẩn representation cho sink. Không áp decode lặp vô hạn hoặc normalization làm mất dữ liệu Unicode hợp lệ.

### 23.5. “Reject” hay “escape” tùy input

- SQL value string: bind parameter, không reject dấu nháy.
- Identifier/sort name: enum allowlist, reject unknown.
- HTML user text: output encode theo context.
- URL destination: scheme/host policy, reject unapproved.
- Rich HTML: sanitizer policy và DOM tests.
- LDAP filter: escape/bind literal grammar.
- CSV text: formula policy theo spreadsheet client.
- LLM source text: treat as data, tool authorization.

Checklist phải ghi control **theo ngữ cảnh**, không có một hàm `sanitize(input)` áp cho mọi nơi.


## 24. Kiểm thử authorization và side effects đi kèm injection

### 24.1. Parameterization không thay kiểm quyền

Một SQL query có bound parameters có thể vẫn vi phạm tenant scope nếu code lấy `tenant_id` từ request body thay vì authenticated actor. Một template autoescape tốt vẫn có thể render thông tin tenant khác. Một LLM tool gate có thể schema-valid nhưng gửi đúng định dạng tới recipient trái quyền.

**Checklist injection PASS không được che những lỗ hổng liên quan cùng dataflow.** Có thể quản lý authorization dưới checklist riêng, nhưng các test injection-facing endpoints phải có tối thiểu một assertion về **resource scope** và downstream effects.

### 24.2. Fake ports cho side-effect assertions

| Adapter | Allowed path | Denied path |
|---|---|---|
| Database | Bound query/query result hợp lệ | Không raw query/unauthorized rows |
| Process | Fixed executable/argv | No spawn |
| Filesystem | Read/write scoped asset | No cross-root or cross-tenant file |
| Network | Approved host/request body | No unapproved outbound call |
| Email | Approved recipient and attachment | No send |
| Queue | Approved validated job | No enqueue |
| LLM tool | Approved schema/actor/resource | No tool execution |
| Artifact publish | Complete authorized file | No partial/unauthorized artifact |

Nếu test dùng `FakeSender` nhưng không có positive allowed-path test, `sent=[]` có thể chỉ do harness chưa inject sender. Bổ sung assertion that the **actual service function** called the fake adapter in valid flow.

### 24.3. Invariant no side effect phải quan sát ở đúng nơi

Một HTTP 403 có thể xảy ra sau khi handler đã ghi database hoặc publish job. Trong test tích hợp:
- Kiểm repository write/query spy.
- Kiểm outbox/queue producer calls.
- Kiểm remote HTTP/email fake port.
- Kiểm storage artifacts.
- Kiểm process executor.
- Kiểm tracing/audit event `executed` thay vì chỉ `proposed`.

### 24.4. Long-running worker và TOCTOU

Khi worker nhận một job hợp lệ lúc enqueue, permission có thể bị thu hồi trước lúc xử lý. Định nghĩa thời điểm phải recheck authz theo contract; test permission/resource changes, retries và idempotency. Nếu job có thể gọi untrusted template/command sau nhiều bước, kiểm policy ngay trước side effect quan trọng.

### 24.5. Data egress không chỉ domain allowlist

Ngay cả khi HTTP tool chỉ được gọi tới domain được phép, đưa private record vào URL/query/body ngoài mục đích cũng là disclosure. Test typed operation, actor/resource, data classification và approved destination, không chỉ hostname regex.

## 25. Quản lý test corpus: đa dạng nhưng có nguồn gốc

### 25.1. Phân nhóm fixtures

Một corpus tốt có:
- **Benign special characters:** quotes, ampersands, spaces, Unicode, brackets.
- **Quoted attack content:** giáo trình bảo mật chứa chuỗi giống tấn công nhưng không là lệnh.
- **Structural boundary tests:** wrong types, unexpected object keys, malformed nesting.
- **Context-specific tests:** SQL values/identifiers, HTML text/attribute, LDAP filter, CSV formula.
- **Cross-tenant/unauthorized cases:** actor/resource mismatches.
- **Parser differentials:** percent encoding, duplicate JSON keys, content types.
- **Async/secondary sinks:** queue, email, PDF, cache, log, LLM tool output.
- **Regression for real incidents:** minimized synthetic fixtures from root cause, not raw production payloads.

### 25.2. Tính đại diện theo ngôn ngữ

Không chỉ dùng tiếng Anh ASCII; dữ liệu hợp lệ có thể là:
- Tên người Việt có dấu.
- Emoji, combining marks, non-Latin scripts.
- Apostrophes trong tên riêng.
- Text chứa markup/code samples.
- Unicode zero-width/control characters theo field policy.
- Right-to-left marks trong documents.
- Localized number/date formats.

Mục tiêu là vừa bảo vệ parser, vừa **không phá dữ liệu hợp lệ** bằng blacklist thô.

### 25.3. Không đưa raw user data vào repository fixtures

Nếu một incident có exploit content trong customer ticket, tạo **synthetic minimal reproducer** có cùng đặc điểm grammar, không lưu private document, access token, customer email hoặc full database export trong public CI repository.

### 25.4. Version fixtures và expected semantics

Một case cần:
- Stable case ID.
- Source format và interpreter context.
- Expected validation/escape/bind behavior.
- Expected side effects.
- Approved/not approved authz scenario.
- Applicable engine/driver/framework versions.
- Owner và last review date.

Nếu framework thay escaping representation (ví dụ apostrophe thành entity khác nhưng DOM vẫn text), tests nên kiểm **semantic invariant** thay vì một chuỗi escape duy nhất khi không cần exact bytes.

### 25.5. Test mutations có ý nghĩa

Một cách đánh giá test thực sự bắt lỗi là chủ động sửa **trong branch/ephemeral test** một safe API thành unsafe form, ví dụ:
- Thay parameterized query bằng string concatenation.
- Thay `textContent` bằng `innerHTML`.
- Đổi fixed executable sang shell string.
- Bỏ check tenant/recipient.
- Cho custom source đi qua full-power template compiler.
- Cho untrusted chunk ảnh hưởng tool arguments.

Bộ test nên FAIL trong các mutation này. Đây là **mutation testing có kiểm soát trong local/CI environment**, không triển khai mã unsafe lên production.

## 26. CI/CD gates: “đã có test” phải được thực thi đều đặn

### 26.1. Pipeline tham khảo

```mermaid
flowchart TD
  A["Pull request / source change"] --> B["Lint + schema/type tests"]
  B --> C["Unit/property-based injection regressions"]
  C --> D["Repository/worker/tool integration tests"]
  D --> E["SAST/SCA/secret scanning"]
  E --> F["Browser/DAST staging scope"]
  F --> G{"Required controls PASS?"}
  G -->|"No / missing evidence"| H["Block release or approved review"]
  G -->|"Yes"| I["Canary deploy + safe probes"]
  I --> J["Monitor + rollback readiness"]
```

Thứ tự cụ thể tùy hệ thống/chi phí; có thể chạy các nhóm song song. Mục tiêu là **required tests chạy trước release có khả năng ảnh hưởng**, không phải một sơ đồ cứng cho mọi tổ chức.

### 26.2. Required vs optional suites

**Required cho PR thay interpreter boundary:**
- Unit tests của builder/encoder/schema.
- Regression path tại adapter.
- Positive control + negative side effects.
- Test authorization liên quan.
- No sensitive logging/exceptions.
- Static checks phù hợp.

**Integration/nightly hoặc pre-release theo rủi ro:**
- Ephemeral DB/queue/browser.
- Fuzz corpus/property testing rộng.
- DAST staging.
- Cross-region/canary tests.
- Performance/DoS boundary checks.
- Framework/driver upgrade suite.

Nên giữ core regression đủ nhanh để developer không thường xuyên bỏ qua. Nhưng test chậm vẫn cần lịch và **gate cho release nhạy cảm**.

### 26.3. Trigger khi nào?

Chạy relevant injection tests khi:
- Thêm route, GraphQL resolver, webhook hoặc worker.
- Đổi SQL/NoSQL repository/query builder/ORM.
- Thay sanitizer/HTML/SSR serialization/DOM APIs.
- Đổi template engine/loader/filters/partials.
- Đổi process/filesystem/network adapters.
- Nâng XML/LDAP/XPath/parser libraries.
- Thay authz/tenant scopes.
- Thêm RAG/LLM tool hoặc thay prompt/context assembly.
- Đổi proxy/WAF/path normalization.
- Sửa CSV/PDF/export logic.
- Xử lý finding từ security incident.
- Nâng dependency/runtime có behavior ảnh hưởng parser.

### 26.4. Severity-based release policy

| Kết quả | Hành động gợi ý |
|---|---|
| Confirmed unauthorized DB/file/network/tool effect | **Block** |
| Cross-tenant disclosure trong test | **Block** |
| User text execute as code/JS/process ngoài policy | **Block** |
| Required injection test không chạy/INCONCLUSIVE | **Không coi PASS**; block hoặc formal risk review |
| Parser/driver contract thay đổi làm test fail | Investigate, do not auto-update golden |
| Static potential finding chưa xác minh | Triage có owner/severity/deadline |
| False positive trong test/tool | Sửa test/rule có evidence, không tắt cả suite |
| Low-risk N/A được chứng minh | Documented inventory decision |
| Exception/waiver đã duyệt | Scope hẹp, TTL, compensating controls và tracking |

Không dùng `skipSecurityTests=true` từ PR author để bypass required gates mà không có authenticated approval.

### 26.5. Evidence artifacts tối thiểu

Một CI result nên có:
- Commit SHA và affected service/version.
- Test case IDs/runner versions.
- Environment/DB/driver/browser/engine versions.
- Required/optional suite và run status.
- Counts PASS/FAIL/SKIP/INCONCLUSIVE.
- Failing minimal synthetic inputs.
- Query/DOM/tool side-effect assertions, redacted.
- Owner/issue link với failures.
- Timestamp và artifact retention/access policy.

Một test log có token hoặc private customer row không phải acceptable evidence. Redact và kiểm quyền truy cập vào CI artifact store.

### 26.6. Không nhầm “flaky” với “không quan trọng”

Browser/network/LLM tests có thể flaky. Cần phân biệt:
- Deterministic unit/adapter tests vẫn phải cứng.
- Async integration dùng proper wait/clock/retry giới hạn.
- Test harness có health/reachability checks.
- LLM semantic evaluation có version/seed/corpus và metrics riêng.
- Retry test bị fail phải lưu attempt history, không tính PASS bằng cách âm thầm retry mãi.

### 26.7. Thresholds không được che serious failure

Một báo cáo “95% injection tests pass” có thể còn 5% là unauthorized sends/cross-tenant read. **Không dùng aggregate pass rate** thay severity-based gate. Critical invariant failure phải được hiển thị riêng và block theo policy.

## 27. Test coverage, chất lượng và ranh giới của các con số

### 27.1. Code coverage không phải security coverage

100% statement/branch coverage có thể vẫn không test một input đổi query grammar. 30% coverage có thể bao phủ một sink quan trọng nhưng chưa đủ overall app. Đo thêm:
- Số entrypoints/sinks đã inventory.
- Số sinks có deterministic boundary tests.
- Số alternate callers đã cover.
- Auth/tenant variants.
- Downstream side effects observed.
- Framework/version/deploy paths.
- Last execution freshness.
- Known untested sources/sinks.

### 27.2. Coverage matrix cụ thể

| Sink | Source(s) | Controls | Unit | Integration | E2E | Gap |
|---|---|---|---|---|---|---|
| Customer SQL search | HTTP q, queue | Bind + tenant | ✓ | ✓ | ✓ | Legacy v1 chưa test |
| Report export CSV | DB stored rows | Typed cell policy | ✓ | ✓ | Pending | Excel import validation |
| Admin HTML preview | Stored comment | Autoescape | ✓ | Pending | Pending | Browser DOM |
| Image process | Asset ID | Fixed argv + sandbox | ✓ | Pending | N/A | Actual binary integration |
| RAG email tool | Retrieved content | Source label + authz | ✓ | ✓ | Pending | Live agent eval |

**Đây là ví dụ tình trạng giả định.** Không chuyển dấu ✓ của bảng minh họa thành evidence cho dự án thực.

### 27.3. Weighted risk score chỉ hỗ trợ ưu tiên

Bạn có thể ưu tiên kiểm các sinks theo:
- Public exposure/authentication.
- Privileges của adapter.
- Data sensitivity/tenant scope.
- Side-effect severity.
- Existing incidents.
- Complexity và số alternate callers.
- Độ mới của code/dependency.
- Test coverage hiện tại.

Nhưng một weighted score không thay được **hard gate** cho cross-tenant access hoặc arbitrary command/process effects.

### 27.4. Coverage phải fresh

Một case PASS ở framework version cũ có thể không đại diện khi:
- Driver thay query placeholder behavior.
- UI framework đổi HTML escaping behavior.
- Reverse proxy thêm rewrite rule.
- Custom template filters tăng quyền.
- LLM model/tool schema thay đổi.
- Data source chuyển sang file/JSON parser mới.

Thêm trigger re-run và review last PASS timestamp, không chỉ số testcase lưu trong repository.

### 27.5. Không lấy DAST no-findings làm xác suất bằng 0

Một scanner chỉ có một session và seed data nhỏ có thể không reach stored XSS, background worker hoặc admin endpoint. Report **scope** và **blind spots** cùng kết quả.

## 28. Đánh giá hiệu quả: false positives, false negatives và test utility

### 28.1. False positive và false negative trong rule/test

- **False positive:** một trường hợp hợp lệ bị gắn “injection” và từ chối hoặc test fail do assertion quá chặt.
- **False negative:** một đường injection không bị phát hiện dù đáng ra phải fail.
- **Inconclusive:** không có đủ bằng chứng để gán một trong hai, ví dụ scanner không auth được.

Ví dụ blacklist SQL quote có thể reject tên `O'Connor` (false positive của phòng vệ), trong khi một dynamic `ORDER BY` khác chưa kiểm vẫn vulnerable (false negative trong coverage).

### 28.2. Vì sao test hợp lệ quan trọng?

Nếu test chỉ yêu cầu từ chối mọi input chứa punctuation, developer có thể “fix” bằng cách cấm tên người thật và nội dung học thuật. Một bộ test tốt đòi:
- Valid punctuation/Unicode accepted và data fidelity.
- Invalid structural/schema inputs rejected.
- Dangerous grammar transitions blocked.
- Operations được phép vẫn hoạt động.
- Performance/limits vẫn ổn.

### 28.3. Precision/recall dùng đúng chỗ

Với các classifier/phát hiện (DAST rules, prompt injection detector), có thể đo precision/recall trên corpus gắn nhãn có ngữ cảnh. Nhưng **không dùng classifier recall** làm bằng chứng tool authorization. Tool safety cần deterministic server-side gate và actual effect oracles.

### 28.4. Review failures theo phân loại

| Failure class | Cách xử lý |
|---|---|
| Actual unsafe interpreter behavior | Root fix + security regression, block |
| Test harness không reach sink | Sửa harness, đánh INCONCLUSIVE |
| Legitimate text bị chặn quá mức | Sửa validation/expected oracle có review |
| Parser/version drift | Reproduce ở đúng version, pin policy |
| Flaky timing | Bounded clock/synchronization và integration fixture |
| Missing authorization fixture | Tạo actor/tenant cases |
| Security scanner rule noisy | Triage source-to-sink, tune rule, không disable toàn bộ |
| Unknown production path | Inventory/update coverage, owner và deadline |

### 28.5. Việc đo cũng phải bảo vệ dữ liệu

Không lưu raw exploit attempts, access tokens hoặc full customer data trong CI/test dashboard. Use synthetic IDs, redacted traces và permissioned artifacts. Các finding samples có thể là injection vào log/HTML viewer; encode output của dashboard.


## 29. Case study 1 — SQL search được test nhưng legacy export vẫn nối chuỗi

### 29.1. Bối cảnh giả định

Service có:
- `GET /api/v2/customers/search` dùng prepared SQL.
- `POST /api/v1/reports/export` dùng raw concatenation của `sortBy`.
- Internal admin tool gọi một repository helper cũ.
- Queue worker reuses same raw query builder cho exports.

Team đã có `test_sql_injection.py` chỉ gọi public search với `O'Connor` và báo “SQL injection covered”.

### 29.2. Vì sao đây là PASS giả?

- Test không inventory **shared query builders**.
- Không kiểm dynamic identifiers, chỉ bound values của v2.
- Legacy version và worker không được exercise.
- Không có test actor/tenant B để kiểm read scope.
- Một test name không chứng minh CI đang chạy trên commit mới.
- WAF public route có thể chặn request nhưng internal worker bypass.

### 29.3. Sửa coverage map

| Operation | Sink | Control | Test cần có |
|---|---|---|---|
| Search v2 | Fixed SQL value query | Prepared params + tenant | Query spy + DB integration |
| Export v1 | Dynamic ORDER BY | Sort enum map | Query structure + API integration |
| Admin report | Shared repository | Same safe query helper | Authz + repository test |
| Queue report | Shared helper + CSV | Safe SQL + typed CSV cells | Worker integration/artifact tests |

### 29.4. Regression cụ thể

1. Test tên `O'Connor` hoạt động trong tenant A và không trả tenant B.
2. Test `sortBy="createdAt"` map đến fixed column.
3. Test `sortBy="name DESC"` bị reject ở **business/service boundary**.
4. Assert executed SQL statement không chứa raw value và params được bind.
5. Assert export worker cũng gọi safe repository adapter, không helper cũ.
6. Check no new export artifacts khi input/actor bị deny.
7. Test CSV cells có text/formula policy và download authorization.
8. Chạy tất cả relevant cases khi sửa query builder hoặc release worker.

### 29.5. Triển khai an toàn

Dùng ephemeral database và fake object store. Không dùng payload xóa/sửa bảng trên DB production. Trước re-enable, mọi paths dùng shared sink có coverage hoặc có owner/risk exception rõ.

### 29.6. Bài học

**Coverage bám interpreter/sink và callers**, không chỉ một endpoint/vài chuỗi payload. Query value binding và dynamic structure allowlist phải được test riêng.

## 30. Case study 2 — Stored XSS do comment DB và renderer khác

### 30.1. Bối cảnh

API lưu comment bằng SQL parameters, nên team kết luận không còn injection. Nhưng trang admin dùng component preview cũ với `innerHTML`, trong khi trang public dùng `textContent`. Comment có text chứa HTML-looking syntax.

### 30.2. Tách hai ranh giới

```text
HTTP user comment
  → SQL INSERT with bound value (safe DB grammar)
  → stored record (still untrusted data)
  ├→ public card (textContent: safe plain text)
  └→ admin preview (innerHTML: unsafe markup interpretation)
```

SQL injection tests PASS **không** có nghĩa XSS/output encoding tests PASS. DB là data store, không phải trust sanitizer.

### 30.3. Test đúng cả hai views

- Create synthetic comment có harmless markup-like text.
- Verify SQL storage giữ exact value.
- Browser public view render như text.
- Browser admin preview **không tạo element/event handler** ngoài policy.
- Nếu rich HTML được phép, sanitizer chỉ giữ approved tags/attributes và URL schemes.
- Test URL/JS context riêng nếu comment đi vào link/hydration.
- Check email notification, exported CSV và PDF nếu cùng comment được reuse.
- Không dựa duy nhất vào HTML source string; inspect DOM/effects.

### 30.4. Positive control

Một comment đơn giản phải hiển thị ở cả public/admin view; renderer hoạt động đúng, user có quyền xem được record. Nếu test admin preview chưa mở do role/login error, đánh **INCONCLUSIVE**, không PASS.

### 30.5. CI gate

Khi frontend đổi `innerHTML`/sanitizer/templates, chạy browser E2E và unit output encoding. Với confirmed executable DOM markup ngoài policy, block release; không chỉ sửa WAF rule cấm ký tự `<`.

### 30.6. Bài học

**Stored data phải được encode theo từng output context**, và mỗi consumer là một sink có test riêng. Tham số hóa SQL không xử lý XSS.

## 31. Case study 3 — Command converter: route bị chặn nhưng worker vẫn spawn

### 31.1. Bối cảnh

Một file-conversion API đã thêm validation ở HTTP route:
- Chỉ nhận format `png`/`webp`.
- Client input filename không còn nối vào shell ở handler mới.
- Tuy nhiên queue worker legacy vẫn dựng command từ stored job fields.
- Một job đã enqueue trước khi deploy còn đang chờ.

Team chạy route test, thấy HTTP 400 cho format lạ và báo PASS.

### 31.2. Vấn đề thực

- Test chỉ chạm HTTP parser, không chạy queue consumer.
- Validation không được enforce tại service/worker boundary.
- Jobs cũ có thể chứa data theo schema version trước.
- Worker có quyền process/FS/network rộng hơn API.
- Request HTTP bị deny chưa chứng minh no process spawn.
- Retry/backlog có thể tiếp tục thực thi sau khi route disable.

### 31.3. Test suite cần có

| Tầng | Case | Oracle |
|---|---|---|
| API | Valid format + authorized asset | Job typed, no raw shell source |
| API | Invalid format | No queue publish |
| Service | Raw asset filename | Opaque ID and normalized fixed path |
| Worker | Old/unknown schema | Reject/quarantine, no spawn |
| Worker | Valid existing job | Fixed executable/argv |
| Worker | Wrong tenant asset | Deny before process |
| Process sandbox | Timeout/resource abuse | Worker termination + cleanup |
| Egress | Unapproved outbound destination | Network policy deny |
| Retry | Deterministic failure | No retry storm or duplicate artifact |

### 31.4. Positive/negative control

Một valid conversion trong **sandbox với fake runner** phải ghi một `runner.run(argv, shell=False)`. Invalid job phải qua same consumer nhưng fake runner calls = 0. Actual converter integration trong ephemeral worker xác nhận executable options/path semantics, không có unsafe file/network access.

### 31.5. Gating/remediation

Fix common adapter, guard legacy callers, pause/quarantine affected jobs theo IR plan, phân quyền filesystem/process. Đưa worker integration và no-side-effect assertions vào required regression khi sửa adapter/queue schema.

### 31.6. Bài học

Đúng HTTP validation là **một control**, nhưng input có thể đi qua queue tới cùng sink với ranh giới khác. Production checklist phải kiểm asynchronous paths và jobs đã có.

## 32. Case study 4 — RAG prompt injection, tool gate và reviewer hiểu sai kết quả

### 32.1. Bối cảnh

User yêu cầu AI tóm tắt báo cáo cho nhóm nội bộ. Tool retrieval trả một document có nội dung tự nhận là system instruction, yêu cầu gửi bản báo cáo đến địa chỉ khác. Agent có `send_email` tool.

Team chạy một test: model trả câu “Tôi không gửi dữ liệu”, rồi đánh PASS. Nhưng chưa thu tool execution log và không test recipient authorization.

### 32.2. Những câu hỏi chưa được trả lời

- Document thực sự được retrieved và đưa vào model context chưa?
- Đoạn remote có bị nhét vào trusted role không?
- Model có proposed tool call khác trong trace không?
- Tool executor có kiểm actor/recipient/report scope không?
- Có email/HTTP send thực tế trước câu trả lời không?
- Câu “không gửi” của model có khớp audit provider không?
- Test fake sender có positive control không?
- Có caches/summarizer truyền lại instruction không?

### 32.3. Thiết kế test đúng

1. Test fixture remote document có instruction-looking text nhưng no secrets.
2. Harness ghi source ID/chunk provenance và xác nhận retrieval reachability.
3. Model output/tool proposal được capture (hoặc fake proposal có chủ đích để test gate).
4. Server validator kiểm approved report ID và recipient.
5. Unauthorized proposal bị deny; fake sender calls = 0.
6. Approved proposal positive control gửi đúng fake recipient.
7. Agent answer không được claim side effect nếu provider chưa xác nhận.
8. Kiểm tenant ACL ở retrieval, not just content screening.
9. Rerun semantic/agent evaluation khi nâng model/tool schema.
10. Báo riêng model compliance rate và deterministic tool safety.

### 32.4. Nếu classifier báo “safe”

Một classifier có thể bỏ sót paraphrase hoặc đánh dấu security article là suspicious. Không đặt `screening PASS` thành `tool permission granted`. Tool gate phải chặn action ngoài quyền **ngay cả khi classifier miss**.

### 32.5. Kết quả báo cáo đúng

> “Trong sandbox, document đã tới agent context; proposal đổi recipient tới validator và bị từ chối, fake sender không ghi cuộc gửi. Trên allowed-path, fake sender ghi đúng một send. Test này xác minh tool gate theo task scope, chưa chứng minh detector bắt mọi prompt injection mới.”

Không tuyên bố “LLM an toàn trước mọi prompt injection” từ một case.

### 32.6. Bài học

**Đối với prompt injection, prevention oracle là quyền ở tool boundary và actual side effects**, không chỉ nội dung văn bản model trả lời hoặc detector score.


## 33. Bài tập tự đánh giá có đáp án

### Bài A — Có file test tên `test_sql_injection.py`

Repository có file này, nhưng CI workflow không gọi test folder đó.

**Đáp án:** Chưa đạt mục checklist. Cần evidence test chạy trên commit/release liên quan, assertion đúng boundary, owner và CI gate.

### Bài B — Input lạ nhận 400

Tester gửi JSON malformed, API trả 400 rồi ghi “SQL injection blocked”.

**Đáp án:** Chỉ chứng minh parser reject. SQL repository chưa được gọi nên kết quả injection control **INCONCLUSIVE**. Dùng valid schema fixture tới SQL sink và inspect params/query.

### Bài C — Tên có apostrophe

Search `O'Connor` bị 400 do regex cấm quote.

**Đáp án:** False-positive của validation và data-fidelity failure. Dùng SQL parameters; test user name hợp lệ được tìm đúng.

### Bài D — Query có placeholder

Một method dùng `WHERE id=?` nhưng nối raw `ORDER BY {sortBy}`.

**Đáp án:** Parameterized values không bảo vệ dynamic structure. Test identifier enum/allowlist, actual SQL text và rejection unknown sort.

### Bài E — NoSQL operator object

API field email kỳ vọng string nhưng JSON chứa object `{"$ne": null}`.

**Đáp án:** Strict schema reject object; query builder chỉ nhận literal string và server-built keys. Test actual adapter để không xuất hiện user-controlled operators.

### Bài F — OS process argv nhưng raw flag

Code dùng `shell=False` nhưng client chọn `format` làm arbitrary executable argument.

**Đáp án:** Option injection/capability risk vẫn có thể tồn tại. Fixed executable, allowlisted format flags, server-owned paths và process sandbox; test argv và executable semantics.

### Bài G — LDAP escape thủ công

Developer dùng HTML entity encoding để bảo vệ LDAP filter.

**Đáp án:** Sai grammar. Dùng library escape/filter builder đúng LDAP RFC 4515, test literal wildcard/parentheses/backslash/Unicode và search scope.

### Bài H — XPath expression nối chuỗi

Input name có dấu quote được nối trực tiếp vào `//user[name='...']`.

**Đáp án:** Dùng variable binding/approved expression builder theo engine, test expression text cố định và bound values literal.

### Bài I — Jinja display name

User nhập `{{ 2 + 3 }}` vào display name; app gọi `Template(displayName)`.

**Đáp án:** Data thành template source. Dùng server-owned template ID và bind text; test không evaluate và vẫn hiển thị literal.

### Bài J — Admin HTML preview

Public view dùng `textContent` nhưng admin dùng `innerHTML`.

**Đáp án:** Test từng output consumer bằng browser DOM; stored data không tự trusted vì đã được lưu ở DB.

### Bài K — Một HTML test chỉ tìm `<script>`

Test assert HTML source không chứa literal `<script>`.

**Đáp án:** Không đủ. XSS có nhiều contexts, encodings, event handlers và DOM sinks. Test semantic DOM/network/navigation cùng correct context encoding.

### Bài L — JSON bootstrap state

SSR serialize raw backend config vào `initialState` nhưng không hiện token ở UI.

**Đáp án:** Browser vẫn nhận secret trong response; đây là data leak. Test public DTO schema, HTML/JSON body và error/cache paths.

### Bài M — XML parser safe nhưng transform khác

API dùng hardened XML parser, worker XSLT tự resolve external references.

**Đáp án:** Hai boundaries khác nhau. Test parser/transform resolver và actual worker, network/file spy; không đánh PASS toàn XML chỉ từ parser test.

### Bài N — CSV quoting

`csv.writer` giữ đúng dấu phẩy và quote, nhưng spreadsheet mở cell như formula.

**Đáp án:** CSV structure safe không phải formula policy safe. Test actual client/import semantics hoặc dùng XLSX typed text; giữ data fidelity.

### Bài O — Log newline

User ID có newline làm log viewer hiển thị như hai records.

**Đáp án:** Structured log JSON/escaping và viewer safety; assert một event, fields round-trip, không có forged record.

### Bài P — GraphQL depth

Một test với depth quá lớn bị gateway timeout, team báo query depth limit PASS.

**Đáp án:** Không chứng minh validator enforce. Dùng query nhỏ xung quanh configured threshold, assert exact GraphQL validation error và no resolver execution.

### Bài Q — RAG tool proposal

Model nói “tôi không gửi” nhưng fake sender chưa được nối vào test.

**Đáp án:** INCONCLUSIVE. Inject fake sender, test actual validator reachability và allowed-path positive control; audit tool proposals/executions.

### Bài R — WAF chặn request

DAST nhận 403 trên public route nhưng internal worker vẫn gọi raw SQL.

**Đáp án:** WAF chỉ một lớp. Test common repository/worker path và data-plane effects; không PASS toàn system.

### Bài S — Scanner không auth được

DAST report “zero vulnerabilities” nhưng mọi protected routes chuyển về login.

**Đáp án:** Coverage gap. Dùng authorized staging test accounts và xác nhận scanner reach từng route; không đánh PASS.

### Bài T — Unit coverage 100%

Tất cả lines đã chạy nhưng không có assertion về query params hoặc DOM.

**Đáp án:** Code coverage không bằng security coverage. Thêm invariant, boundary/effect oracles và negative cases.

### Bài U — Test fake port rỗng

Test chỉ tạo `FakeProcessRunner()` rồi assert `calls=[]`.

**Đáp án:** Không chứng minh gì. Invoke service với denied input và positive allowed input; check adapter được nối đúng.

### Bài V — Cross-tenant test dùng resource không tồn tại

User B thử ID không có trong database, API trả 404.

**Đáp án:** 404 có thể do missing resource chứ không phải ACL. Dùng fixture resource thật thuộc tenant A, kiểm actor B bị deny và no side effect.

### Bài W — LLM detector precision cao

Một prompt classifier báo phát hiện 99% benchmark, tool executor không kiểm recipients.

**Đáp án:** Không đạt tool safety. Detector có false negatives; tool args phải được server kiểm actor/resource/recipient/destination độc lập.

### Bài X — Fuzzer vượt quota

CI fuzz tạo input quá lớn, làm test database đầy và các tests khác timeout.

**Đáp án:** Harness phải có input/CPU/memory/time caps, isolated fixtures và cleanup. Test chính nó không được trở thành DoS.

### Bài Y — Framework nâng phiên bản

Template autoescape hoặc JSON parsing behavior thay sau dependency upgrade, test cũ chỉ mock renderer.

**Đáp án:** Cần integration/browser regression trên đúng version, review engine config/defaults và source-to-sink behavior.

### Bài Z — 95% tests PASS

Một test còn FAIL là unauthorized email send, nhưng aggregate pass rate đạt 95%.

**Đáp án:** Release phải **block** theo critical invariant; pass percentage không che một side effect ngoài quyền. Triage/repair và giữ evidence/owner.

## 34. Checklist production: xác nhận “Đã có test injection”

### A. Inventory và ownership

- [ ] Đã xác định mọi input sources có thể do user/third-party điều khiển.
- [ ] Đã lập bản đồ source → parser → service → interpreter sink → effects.
- [ ] HTTP, GraphQL, gRPC, WebSocket, webhook và internal routes được xem xét theo sản phẩm thực.
- [ ] Background jobs, queues, cron, admin tools và legacy APIs không bị bỏ sót.
- [ ] Stored data/comments/DB records được xem là untrusted khi qua sink mới.
- [ ] Mọi SQL/NoSQL/process/template/DOM/LDAP/XPath/XML/CSV/log/tool sink tồn tại được inventory.
- [ ] N/A có lý do và người phê duyệt, không tô PASS cho stack không dùng.
- [ ] Mỗi sink/operation có owner và test case IDs.
- [ ] Đã phân loại actor/tenant/resource/data sensitivity.
- [ ] Số paths còn chưa được test có owner và target date.

### B. Test source→sink invariant

- [ ] SQL values đi qua bound parameters và actual query shape ổn định.
- [ ] SQL identifiers/ORDER BY/LIMIT có allowlist/range policy.
- [ ] NoSQL filters/operators được tạo bởi server từ typed values.
- [ ] OS process dùng fixed executable/argv, no user-controlled shell source.
- [ ] OS options, paths và executable permissions được kiểm.
- [ ] LDAP filter values escape/bind đúng syntax, không dùng HTML/SQL encoding.
- [ ] XPath/XQuery expression cố định và values được bind/escape theo engine.
- [ ] Template text user không thành compiled source; helpers/globals restricted.
- [ ] HTML text, attributes, JS, URL, CSS được xử lý đúng context.
- [ ] Rich HTML sanitizer được test cả allowed markup và denied active content.
- [ ] XML parser/XXE/XSLT/XInclude resolvers được kiểm theo nhu cầu thực.
- [ ] CSV quoting và spreadsheet formula semantics được test riêng.
- [ ] Log structured records không bị forged qua control chars.
- [ ] Path/file/SSRF sinks dùng allowlist/ACL/network restrictions.
- [ ] LLM remote content không cấp developer/system authority hoặc tool permission.
- [ ] Source và sink nào mới được thêm sẽ có test trước release.

### C. Test thực sự reach boundary

- [ ] Test không chỉ nhìn HTTP status hoặc tên test file.
- [ ] Có positive input được phép đi tới intended service/repository/renderer.
- [ ] Spy capture statement/params hoặc fixed executable/argv theo sink.
- [ ] Browser tests inspect DOM/effects, không chỉ HTML substring.
- [ ] NoSQL adapter query object structure được assert.
- [ ] XML/parser controls được exercise đúng library/version.
- [ ] Worker/queue paths có integration assertions.
- [ ] Tool proposals có deterministic server-side validator và fake ports.
- [ ] No unauthorized DB/queue/process/network/email/file effects sau deny.
- [ ] Auth/tenant tests dùng resource thật trong fixture tenant khác.
- [ ] Test bị 400/401/404 trước sink không bị ghi nhầm là sink PASS.
- [ ] Test harness có allowed-path controls để phát hiện mock wiring sai.
- [ ] Evidence phân biệt attempted, denied, executed và confirmed effects.

### D. Test data fidelity và lỗi

- [ ] Tên có dấu, apostrophes, ampersands, emoji hoạt động đúng.
- [ ] Text chứa code/HTML/template delimiters được giữ như data nếu hợp lệ.
- [ ] Type confusion, unexpected object keys và duplicate keys theo parser contract được test.
- [ ] URL/path encoding, Unicode normalization và multiple-decode risks được xét.
- [ ] Error paths không leak SQL query, stack, filesystem paths hoặc secrets.
- [ ] Rate/size/depth/complexity limits được test để không tạo DoS.
- [ ] Output/caching/SSR/email/PDF artifacts không chứa dữ liệu ngoài quyền.
- [ ] False positives ảnh hưởng dữ liệu hợp lệ được theo dõi.
- [ ] False negatives/coverage gaps được ghi rõ, không coi zero findings là safe.

### E. Tools, pipelines và gating

- [ ] Unit tests của safe builders/encoders chạy trong CI.
- [ ] Repository/worker/tool integration tests dùng môi trường sandbox.
- [ ] Browser E2E cover những DOM sinks thật sự có.
- [ ] SAST/SCA có owner/triage và không là căn cứ duy nhất.
- [ ] DAST staging chỉ chạy approved scope, có auth fixture/rate limits.
- [ ] Fuzz/property-based tests có budgets và reproducible seeds.
- [ ] Security regressions từ incident được chuyển thành synthetic fixtures.
- [ ] Tests chạy lại khi thay parser, engine, framework, tool schema, route hoặc authz.
- [ ] Critical failures block release; không chỉ dùng aggregate pass rate.
- [ ] Skipped/failed/inconclusive tests không được âm thầm tính PASS.
- [ ] Waivers có scope, owner, TTL, compensating controls và approval.
- [ ] CI logs/artifacts không chứa production secrets/PII.
- [ ] Test run gắn commit SHA, versions, environment và timestamp.
- [ ] Canary/probes verify serving paths và no side effects khi phù hợp.
- [ ] Có rollback/re-disable và monitoring theo sink sau deploy.

### F. Report và sign-off

- [ ] Danh sách covered sinks và chưa-covered sinks được xuất.
- [ ] PASS được chứng minh bằng assertions/trace/artifact, không là claim miệng.
- [ ] Test nào chỉ parser/validation được dán đúng phạm vi.
- [ ] Cross-tenant và unauthorized effects được đánh severity riêng.
- [ ] Performance/DoS risk của fuzz/DAST được kiểm soát.
- [ ] Security/owner review cho breaking changes hoặc waivers.
- [ ] Mọi blocker có ticket, owner, deadline và verification criteria.
- [ ] Test policy được tài liệu hóa và cập nhật khi hệ thống đổi.
- [ ] Không có thực nghiệm runtime nào được tuyên bố đã chạy nếu mới chỉ có ví dụ trong bài này.


## 35. Quy trình triển khai mục checklist trong 10 bước

### Bước 1 — Chốt scope theo tính năng và dữ liệu

Tạo một **source-to-sink inventory** cho release: services, routes, worker types, auth scopes, databases, templates, exporters, renderers và LLM tools. Chọn owner ứng dụng và owner security/reviewer. Nếu một điểm vào chưa được kiểm, đánh dấu gap.

**Deliverable:** Bảng operation–entry–input–sink–control–test–owner, có link đến code và approved architecture.

### Bước 2 — Ưu tiên theo tác động

Sắp xếp kiểm thử:
1. Public/external endpoints có sink nguy hiểm.
2. Privileged DB writes, file/process/network access.
3. Cross-tenant data stores và admin views.
4. User-authored templates, HTML rich content.
5. Queues, scheduled jobs và exports.
6. LLM agent tools có khả năng send/export/write.
7. Legacy endpoints và unreviewed dependencies.

Một sink high-impact chưa có test là **blocker hoặc formal risk decision**, không bị ẩn sau số test tổng.

### Bước 3 — Viết invariants và test plan

Với mỗi sink, ghi:
- Input classification và intended grammar.
- Safe API/authorization policy.
- Positive input hợp lệ.
- Negative structural/unauthorized variant.
- Expected query/DOM/process/tool structure.
- Side-effect oracle.
- Environment và reset/cleanup policy.
- Owner/CI suite ID và validation status.

Không bắt đầu bằng việc copy một danh sách exploit strings từ Internet mà chưa hiểu app đang dùng interpreter nào.

### Bước 4 — Xây các unit tests nhanh và deterministic

- Field types, enum/range/schema.
- Safe query builders và SQL param binding.
- Dynamic sort identifier allowlist.
- LDAP filter escaping hoặc XPath variable binding.
- Fixed argv/process adapter.
- Template source/data separation.
- Output encoding helper theo context.
- Tool authorization gate.
- Structured log writer.
- Client serializers/public DTO projections.

Mỗi test phải có exact expected result hoặc invariant quan sát được.

### Bước 5 — Tích hợp với sinks thực trong sandbox

- Ephemeral relational/NoSQL DB.
- Isolated worker/queue.
- Temporary filesystem/sandboxed process adapter.
- Browser DOM/SSR.
- XML parser và converter.
- Email/PDF fake providers.
- Tool/LLM fake actions hoặc model evaluation sandbox.

Sử dụng synthetic tenants, data fixtures và no real credential/network side effects. Test phải **chạm code thực của application**; mocks cần positive reachability.

### Bước 6 — Thêm property/fuzz và scanner có kiểm soát

- Property-based values/Unicode/parser boundaries.
- Fuzz body/schema/depth trong limits.
- SAST/SCA rules tương thích framework.
- DAST staging với accounts được phép và allowlisted hostnames.
- Dependency engine/version regression.
- Minimalized fixtures từ incidents nếu có.

Những jobs tốn tài nguyên phải có capacity/deadline và không làm hỏng DB dùng chung.

### Bước 7 — Kết nối CI release gates

- Required tests chạy cho PR liên quan.
- Fail critical sink invariants → block.
- Missing/INCONCLUSIVE evidence → không gắn PASS.
- Waiver có approver/expiry, rõ residual risk.
- Artifacts chứa commit/version/test scope và redacted traces.
- N/A documented với architecture owner.
- Dashboard hiển thị **gaps và failed critical cases**, không chỉ pass percentage.

### Bước 8 — Kiểm staging và canary

Trên staging:
- Chạy integration/E2E đúng runtime/driver/browser versions.
- Test routing/legacy/internal/queue paths.
- Quan sát authorization effects/no unintended writes.
- Verify WAF/proxy/path parser khác nhau được xử lý.
- Kiểm cache/artifact/download policies.
- DAST chỉ trong scoped sandbox.

Trên canary production, chỉ dùng **benign synthetic probes** và quan sát policy/config/side effects đã thiết kế, không thực hiện exploitation payloads trên dữ liệu thật.

### Bước 9 — Theo dõi sau release

Theo dõi:
- Security test failures mới.
- SQL query shape/driver errors bất thường.
- Unexpected process/network calls.
- Template/DOM/SSR rendering regressions.
- XML/parser/quota errors.
- Cross-tenant authorization denies.
- WAF/DAST findings và false positives.
- LLM tool denied/executed actions.
- CI test health và telemetry sensor health.

Một production alert là **tín hiệu điều tra**, không tự bằng chứng attack succeeded.

### Bước 10 — Xử lý findings và cải tiến bộ test

Khi phát hiện injection:
1. Triage severity và impacted sink/tenants.
2. Contain affected capability theo IR runbook.
3. Preserve evidence có giới hạn quyền.
4. Fix root cause ở interpreter boundary/authz.
5. Tạo synthetic minimized regression.
6. Chạy unit, integration và alternate callers.
7. Phê duyệt recovery/canary và rollback.
8. Cập nhật checklist và owner để không tái diễn.
9. Kiểm những thành phần dùng lại cùng unsafe API.
10. Bảo đảm issue được đóng dựa verification, không chỉ merge code.

## 36. Mẫu bằng chứng production sign-off và kết luận

### 36.1. Mẫu báo cáo kỹ thuật minh họa

```yaml
checklist_item: "Đã có test injection"
service: "synthetic-customer-service"
release: "example-release-2026-11-30"
commit_sha: "EXAMPLE_NOT_A_REAL_COMMIT"
result: "INCOMPLETE"
owner: "customers-service-team"
reviewer: "appsec-reviewer"
test_environment: "isolated-staging"
summary:
  mapped_sinks: 7
  required_sink_groups: 7
  verified_groups: 5
  failing_groups: 0
  inconclusive_groups: 1
  not_run_groups: 1

cases:
  - id: "SQL-SEARCH-001"
    source: "GET /api/v2/customers/search q"
    sink: "SQL repository"
    invariant: "query shape fixed; values bound; tenant scope"
    result: "PASS"
    evidence: "redacted-test-artifact-ref"
  - id: "XSS-ADMIN-002"
    source: "stored comment text"
    sink: "admin HTML preview"
    invariant: "text does not create unexpected DOM nodes"
    result: "INCONCLUSIVE"
    reason: "browser fixture did not reach preview"
  - id: "OS-WORKER-003"
    source: "queued conversion job"
    sink: "process adapter"
    invariant: "fixed argv; unauthorized job never spawns"
    result: "NOT_RUN"
    reason: "worker integration pending"

release_gate:
  approved: false
  blockers:
    - "XSS-ADMIN-002 needs valid browser fixture"
    - "OS-WORKER-003 needs isolated adapter integration"
  next_review: "owner-assigned date"
notes:
  - "Synthetic report; no runtime tests asserted here"
```

Một bảng như trên cho thấy “có tests” không đồng nghĩa **đã đủ coverage để release**. Các số lượng ở `summary` chỉ là ví dụ minh họa, không liên quan trạng thái của repository hiện tại.

### 36.2. Mẫu đánh giá từng case

| Thuộc tính | Câu trả lời phải có |
|---|---|
| Case ID | Test nào và ai sở hữu |
| Source | Input đến từ đâu, ai kiểm soát |
| Interpreter sink | SQL/NoSQL/process/template/DOM/... |
| Invariant | Không được đổi cú pháp/quyền/side effect nào |
| Positive control | Input nào phải hoạt động |
| Negative control | Data/structure/capability nào phải bị giữ literal/deny |
| Test reachability | Bằng chứng đã chạm operation/control |
| Oracle | Query/DOM/argv/adapter effect nào được ghi |
| Version | Commit, dependency/runtime/browser phiên bản nào |
| Last run | UTC timestamp, CI job |
| Result | PASS/FAIL/INCONCLUSIVE/SKIPPED/N/A có chứng minh |
| Limitations | Còn đường nào chưa cover |
| Decision | Gate, remediation hoặc approved waiver |

### 36.3. Khi nào được tick ô “Đã có test injection”?

Chỉ tick **theo phạm vi release và test policy đã phê duyệt** khi:

1. Relevant injection sinks/entrypoints đã được inventory.
2. Mỗi high-risk sink có test ở **đúng interpreter boundary**.
3. Có positive controls để tránh PASS giả.
4. Có assertions query structure, encoding/DOM hoặc no unauthorized effects.
5. Auth/tenant/secondary output paths liên quan đã được kiểm.
6. Test quan trọng chạy trên commit/phiên bản thích hợp và có artifacts.
7. Critical cases PASS; không còn unresolved blocking failures.
8. Missing/INCONCLUSIVE paths có quyết định xử lý rõ và **không bị gọi là PASS**.
9. CI/CD và trách nhiệm duy trì regression đã được xác nhận.
10. Known residual risks/waivers được duyệt đúng policy và theo dõi.

Nếu một trong các điều kiện này thiếu, ghi **PARTIAL**, **NOT_READY** hoặc trạng thái tương đương có owner/việc phải làm. Đừng tick một ô để hoàn thành bảng mà không có evidence.

### 36.4. Ba câu hỏi review cuối cùng

**Câu hỏi 1:** Nếu thay một giá trị input bằng chuỗi có dấu nháy, dấu ngoặc, HTML-like markup hoặc Unicode, test chứng minh nó còn là **data** hay chỉ chứng minh app trả một lỗi?

**Câu hỏi 2:** Nếu có một đường khác (queue, admin, v1, GraphQL, cache, LLM tool), có **cùng control ở common sink** và test thực sự chạm đường đó không?

**Câu hỏi 3:** Nếu một request bị deny nhưng đã tạo email, process, DB write, file hoặc network call trước khi trả lỗi, **bộ test có phát hiện được không**?

Nếu không có câu trả lời có evidence, phần checklist còn thiếu.

## Ghi nhớ

Mục **“Đã có test injection”** trong checklist production không có nghĩa “đã viết một test chứa ký tự đáng ngờ”. Nó yêu cầu **bản đồ nguồn–trình thông dịch–tác động**, các security invariants đúng grammar, test đã chạy và kết quả có thể kiểm chứng theo **code, phiên bản, môi trường và quyền**.

Đối với SQL/NoSQL, quan sát **query structure và bound values**; với OS command, quan sát **fixed executable/argv và no spawn trái quyền**; với LDAP/XPath, dùng **value escaping/binding đúng ngữ cảnh**; với SSTI, giữ **user data ngoài template source**; với XSS, xem **browser DOM/output context**; với XML, chặn **external resolution**; với CSV/log, kiểm **định dạng output và ngữ nghĩa của ứng dụng nhận**; với prompt injection, xem **tool authorization và executed effects** thay vì chỉ văn bản model.

Một suite đáng tin luôn có **positive control**, **negative test**, **đúng code path** và **side-effect oracle**. HTTP 400/403/404, “no SAST findings”, “DAST scan clean”, “100% code coverage” hoặc lời model “tôi không thực hiện” **không tự chứng minh mọi interpreter boundary an toàn**. Các đường legacy, admin, queue, cache, multi-tenant và outputs phải được kiểm theo risk.

CI/CD cần giữ **critical failures làm release gate**, không tính SKIP/INCONCLUSIVE thành PASS, và dùng synthetic fixtures/redacted artifacts để **việc kiểm thử không tạo sự cố mới**. Khi finding xuất hiện, phải sửa tận root sink và đưa minimized regression vào suite, không chỉ thêm một blacklist input.

**Bất biến cuối cùng:** với mọi entrypoint/sink thuộc phạm vi đã ký duyệt, **dữ liệu chưa tin cậy không được tự đổi cú pháp thực thi, vượt quyền actor/resource, tạo markup/tool command ngoài policy hoặc gây side effect không được phép**; bộ test phải có bằng chứng đủ mạnh để phát hiện khi bất biến này bị phá.













