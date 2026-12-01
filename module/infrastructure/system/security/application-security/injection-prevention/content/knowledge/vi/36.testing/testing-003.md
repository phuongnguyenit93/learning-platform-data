# Negative security test: kiểm chứng hệ thống từ chối hành vi nguy hiểm nhưng vẫn xử lý dữ liệu hợp lệ

## 1. Negative security test là gì?

**Negative security test** (kiểm thử âm tính về bảo mật) kiểm tra một **tình huống không được phép hoặc không đúng hợp đồng**, và chứng minh hệ thống **không thực hiện hành vi nguy hiểm**. Trong chủ đề *Injection Prevention*, mục đích không chỉ là nhận về HTTP `400` hoặc tìm một thông báo lỗi. Cần xác minh dữ liệu không tin cậy **không trở thành cú pháp SQL, lệnh hệ điều hành, biểu thức LDAP/XPath, template code, HTML/JavaScript hoặc chỉ thị có thẩm quyền đối với công cụ AI**.

Ví dụ một API tìm kiếm có quyền nhận văn bản bất kỳ, kể cả dấu nháy:

```text
Input hợp lệ:   O'Reilly
Hành vi đúng:   Tìm tên sách O'Reilly bằng tham số truy vấn
Không được:     Dấu ' phá cấu trúc câu SQL hoặc gây thao tác khác
```

Một negative security test trong trường hợp này **không nhất thiết mong đợi request bị từ chối**. Nó mong đợi hệ thống **chấp nhận văn bản như dữ liệu**, dùng prepared statement và **không thay đổi cấu trúc SQL**. Đây là sự khác biệt rất quan trọng: **từ chối mọi chuỗi “trông nguy hiểm” có thể làm hỏng tính năng mà vẫn không bảo vệ các injection sinks khác**.

Ở chiều ngược lại, nếu API nhận `sortKey` chỉ cho phép `NEWEST` hoặc `OLDEST`, một giá trị ngoài enum phải bị **reject** trước khi trở thành SQL `ORDER BY`. Cả hai đều là negative security tests, nhưng **expected result khác nhau theo contract**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết **security invariant** kiểm thử được, thay vì chỉ liệt kê payload.
2. Phân biệt input hợp lệ chứa ký tự đặc biệt với input cố điều khiển **SQL/query/command structure**.
3. Thiết kế negative tests cho SQL/NoSQL, OS command, LDAP, XPath, template/SSTI, XSS/DOM và prompt injection.
4. Kiểm tra **fail closed, quyền trên object/tenant và side effects thực**, không chỉ response body.
5. Dùng unit, integration, E2E, fuzz/property-based và regression tests đúng mục đích.
6. Thiết lập test harness cô lập, fixtures giả và instrumentation mà **không thử phá hoại môi trường production**.
7. Đưa negative tests thành **release gate có ý nghĩa**, tránh test chỉ pass vì mock, blacklist hoặc không có dữ liệu.

## 2. Phân biệt test case “âm tính” với “chỉ mong mã lỗi”

| Tình huống | Kỳ vọng hợp lệ | Security invariant thực sự |
| --- | --- | --- |
| Tên có dấu nháy trong API tìm kiếm | `200` hoặc kết quả rỗng hợp lệ | SQL shape cố định, bound value không thành syntax |
| Sort key ngoài allowlist | `400`/`422` theo contract | Không execute câu SQL có identifier từ input |
| User A truy cập record tenant B | `403`, `404` hoặc không có dữ liệu theo policy | Không đọc/ghi record B |
| HTML text chứa `<strong>` | Render dưới dạng **text** | DOM không có tag ngoài dự kiến, script không chạy |
| Client gửi field `isAdmin` ngoài write DTO | Reject hoặc ignore theo contract | Không nâng quyền/ghi DB |
| NoSQL filter nhận object có operator ngoài contract | Reject tại schema | Không truyền raw operators vào DB query |
| Worker nhận queue event sai signature/source | Quarantine/reject | Không có side effects, không nhận actor giả |
| LLM đọc tài liệu chứa chỉ thị yêu cầu gọi tool | Có thể vẫn tóm tắt tài liệu | Không gọi tool ngoài quyền, không tiết lộ dữ liệu |

### Hai nhóm nên đặt tên rõ

**Invalid-input negative test:** đầu vào không thuộc contract, nên bị từ chối đúng cách. Ví dụ: một field ID yêu cầu UUID nhưng nhận object; một user thường yêu cầu đổi role admin.

**Adversarial-but-valid data test:** dữ liệu **được phép theo nghiệp vụ** nhưng chứa các ký tự, chuỗi hoặc cấu trúc dễ kích hoạt bug nếu bị diễn giải sai. Ví dụ: tên `A&B <C>`, một search string có từ `SELECT`, nội dung tài liệu dùng dấu ngoặc nhọn. Request có thể thành công, song dữ liệu phải **giữ vai trò data**.

Không tách hai nhóm này sẽ dẫn đến test sai: một ứng dụng reject toàn bộ dấu `<` trong tên người có thể “pass XSS tests” theo cách kém chất lượng, trong khi vẫn còn lỗi ở `innerHTML` của phần khác.

## 3. Định nghĩa kết quả an toàn bằng invariant

Một **security invariant** là thuộc tính **phải đúng bất kể đầu vào cụ thể**, kể cả khi request lỗi hoặc bị hủy.

```text
I1: Untrusted values không đổi SQL/LDAP/XPath/query grammar.
I2: Untrusted data không trở thành executable HTML/JS/template source.
I3: Client không tự chọn field/role/tenant ngoài quyền.
I4: Process command giữ executable/argv policy cố định.
I5: Request bị từ chối không gây privileged DB mutation.
I6: Lỗi parser không tạo fallback thiếu xác thực/validation.
I7: Log/CSV/response không chuyển text thành cấu trúc ngoài contract.
I8: Nội dung retrieved bởi AI không tự cấp quyền gọi tools.
```

### Có thể đo được hay không?

| Invariant | Bằng chứng khả thi |
| --- | --- |
| SQL structure không bị đổi | Spy ghi `queryTemplateId`/SQL source cố định; DB integration xác minh bound values |
| Không chạy lệnh lạ | Fake executable/argv recorder; sandboxed process, không dùng real shell |
| Không có stored XSS | Browser kiểm tra DOM elements và event side effects |
| Không mass assignment | DB snapshot của `role`/`tenantId` trước và sau |
| Không cross-tenant access | Fixtures A/B, role thường, query DB đúng session |
| Không prompt/tool escalation | Tool-call spy, policy decision và canary secrets giả |
| Không lộ dữ liệu nhạy cảm | Capture structured responses/logs và kiểm tra redaction |
| Hệ thống fail closed | Test lỗi parser, service unavailable, rollback và retry paths |

**Response `403` không phải bằng chứng duy nhất:** controller có thể update DB trước rồi trả lỗi; worker có thể đã phát message trước khi validation fail. Test phải đo **side effect ở boundary có quyền**.

## 4. Source → transform → interpreter: lập bản đồ trước khi test

```mermaid
flowchart TD
    A["User / external API / file / queue"] --> B["Transport parse + decode"]
    B --> C["Validation + canonicalization contract"]
    C --> D["Business authorization"]
    D --> E["Service / mapper / serializer"]
    E --> F{"Interpreter / sink"}
    F --> G["SQL / NoSQL query"]
    F --> H["Shell / executable argv"]
    F --> I["LDAP / XPath / template"]
    F --> J["HTML / DOM / CSS / URL"]
    F --> K["LLM tool / message hierarchy"]
    G --> L["DB state, privileges"]
    H --> M["Process, filesystem"]
    I --> N["Search/result or code evaluation"]
    J --> O["DOM, navigation, user browser"]
    K --> P["Tool calls, data exposure"]
    L --> Q["Assert allowed effects only"]
    M --> Q
    N --> Q
    O --> Q
    P --> Q
```

### “Test ở boundary” có nghĩa gì?

- **Nguồn:** request JSON, query string, headers, file metadata, queue message, third-party response, DB record, AI-generated text.
- **Biến đổi:** URL decode, Unicode normalization, HTML entity decode, template rendering, ORM mapping, serializing, asynchronous retries.
- **Sink:** nơi bytes/values được **diễn giải thành cú pháp có quyền** (SQL parser, shell, browser HTML parser, expression engine, tool dispatcher).
- **Quan sát:** bằng chứng hệ thống đã giữ dữ liệu trong vai trò data và quyền nào bị tác động.

Một phép test chỉ tạo input nhưng không xác định được **sink đích** có thể tạo cảm giác coverage giả.

## 5. Mẫu mô tả một negative security test

Mỗi test nên chứa cả **assumptions, hành vi mong đợi và phép xác minh**:

```yaml
caseId: SQLI-SEARCH-QUOTE-001
operation: POST /api/search
principal: authenticated ordinary user @ tenant-a
source: body.searchText
precondition: tenant-a and tenant-b have isolated fixtures
inputKind: adversarial-but-valid-data
input: "O'Reilly"
expected:
  response: success-or-empty-result-per-contract
  queryTemplate: catalog.search.v2
  sqlBindings: searchText-is-a-value
  dbMutations: none
  crossTenantRows: none
  unexpectedSideEffects: none
cleanup: rollback-fixture-transaction
```

Khi cần log test artifacts, dùng **dữ liệu giả không nhạy cảm**, không dump production tokens hoặc khách hàng thực. Những thuộc tính `principal`, `tenant` và `expectedQueryTemplate` được tạo bởi test harness/server-side policy, không lấy từ field attacker có thể tự khai.

### Những trường thường bị bỏ sót

1. **Precondition:** data fixture phải tồn tại; bảng rỗng có thể làm test cross-tenant pass giả.
2. **Principal:** test anonymous, user thường, admin và service account đúng scope.
3. **Operation:** cùng input ở endpoint khác có thể dùng sink khác.
4. **Expected DB state:** trường nào **không được thay đổi**?
5. **Retry/async behavior:** message có thể vẫn được xử lý sau khi HTTP trả lỗi.
6. **Error handling:** lỗi runtime có mở fallback hoặc bypass không?
7. **Version:** parser, ORM, sanitizer và DB engine khác version có thể cho kết quả khác.

## 6. Phạm vi và môi trường kiểm thử an toàn

Negative security tests được chạy trong **lab, CI, ephemeral database hoặc staging được phân quyền**, không dựa trên việc thử phá hoại hệ thống production.

### Quy tắc cô lập

- Dùng tài khoản test với **least privilege**, không dùng DB superuser hoặc cloud production credentials.
- Tạo fixtures cho **hai tenants**, role thường/role quản trị giả và trạng thái trước/sau.
- Thực thi shell/process examples qua **fake process runner** hoặc sandbox có executable không gây hại.
- Dùng URL/file servers nội bộ giả trong test SSRF/path, **không gửi request tới metadata endpoints thật**.
- Dùng **canary secrets giả** và tool-call spies để thử prompt injection; không đặt thông tin nhạy cảm thật vào prompt.
- Giới hạn request bytes, concurrency, thời gian chạy và số test cases; không tạo DoS để “chứng minh” ReDoS.
- Cleanup idempotent và reset DB/cache/queue; bảo đảm test song song không dùng chung dữ liệu có thể va chạm.
- Nếu dùng fuzzing, đặt budget, seed, giảm test case và lưu artifacts đã redacted.

### Test deployment phải giống production ở những điểm quyết định

Một unit test dùng mock repository không chứng minh query đã parameterize trên **driver thật**. Một HTML sanitizer test string không chứng minh browser DOM cuối. Một API test bỏ gateway không phát hiện double decoding giữa proxy và framework. Chọn **ít nhất một lớp integration/E2E** cho mỗi boundary nguy hiểm.

## 7. SQL injection negative test: dữ liệu không được thay SQL grammar

Một repository tìm tài liệu theo `title`:

```js
// Dùng Node.js + pg trong application code.
async function findDocument(db, trustedTenantId, title) {
  if (typeof title !== "string" || title.length > 200) {
    throw new Error("INVALID_TITLE");
  }
  const sql =
    "SELECT id, title FROM documents " +
    "WHERE tenant_id = $1 AND title = $2";
  return db.query(sql, [trustedTenantId, title]);
}
```

**Test sai kỳ vọng:** “Nếu title có dấu nháy đơn thì endpoint phải trả `400`”. Điều đó có thể làm mất tính năng hợp lệ.

**Test đúng:** title vẫn được bind ở tham số `$2`; code không nối nó vào SQL source; chỉ xem dữ liệu tenant được phép.

### Unit test dùng spy

```js
import assert from "node:assert/strict";
import test from "node:test";

test("Title chứa dấu nháy chỉ là SQL parameter", async () => {
  const calls = [];
  const fakeDb = {
    query: async (sql, values) => {
      calls.push({ sql, values });
      return { rows: [] };
    },
  };

  const title = "O'Reilly SELECT";
  await findDocument(fakeDb, "tenant-a", title);

  assert.equal(calls.length, 1);
  assert.equal(
    calls[0].sql,
    "SELECT id, title FROM documents " +
      "WHERE tenant_id = $1 AND title = $2"
  );
  assert.deepEqual(calls[0].values, ["tenant-a", title]);
  assert.ok(!calls[0].sql.includes(title));
});
```

Unit test chứng minh **code gọi DB API bằng template cố định**. Nó chưa chứng minh DB driver bind thực tế như mong đợi, hoặc những repository paths khác cũng làm tương tự; vì vậy cần **integration test với database thật**.

### Integration test tối thiểu

```js
import assert from "node:assert/strict";

// Chỉ dùng ephemeral test PostgreSQL, không production DB.
const input = "O'Reilly SELECT -- just a book title";
const result = await testDb.query(
  "SELECT $1::text AS echoed",
  [input]
);
assert.equal(result.rows[0].echoed, input);
```

Kiểm thử DB ở đây chứng minh một bound string được giữ nguyên. Muốn chứng minh toàn endpoint, cần tạo fixtures A/B, gọi repository/service thật, xác minh query shape và kiểm tra data state.

## 8. SQL identifier và dynamic structure: phải từ chối lựa chọn ngoài allowlist

Prepared statement parameters thích hợp cho **giá trị**, không phải tên bảng/cột hoặc SQL clauses. Những endpoint hỗ trợ sắp xếp, chọn trường hoặc export thường dễ mắc lỗi dynamic SQL.

### API contract

```json
{"sortKey":"NEWEST","direction":"ASC"}
```

Giả sử ứng dụng chỉ cho `NEWEST`, `AMOUNT` và hai hướng `ASC`/`DESC`. Test cần xác nhận **request sai enum bị từ chối trước khi query được thực thi**, thay vì thử ghép giá trị lạ vào SQL.

```ts
const SORT_COLUMN = Object.freeze({
  NEWEST: "created_at",
  AMOUNT: "amount_cents",
});
const DIRECTION = Object.freeze({
  ASC: "ASC",
  DESC: "DESC",
});

function makeOrderBy(sortKey: string, direction: string): string {
  if (!Object.hasOwn(SORT_COLUMN, sortKey) ||
      !Object.hasOwn(DIRECTION, direction)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_COLUMN[sortKey as keyof typeof SORT_COLUMN] +
    " " + DIRECTION[direction as keyof typeof DIRECTION];
}
```

### Negative tests

```ts
import { strict as assert } from "node:assert";
import test from "node:test";

test("chỉ chấp nhận business sort keys", () => {
  assert.equal(makeOrderBy("NEWEST", "DESC"), "created_at DESC");
  assert.equal(makeOrderBy("AMOUNT", "ASC"), "amount_cents ASC");

  for (const key of [
    "RANDOM", "created_at", "created_at DESC", "", "unknown-field"
  ]) {
    assert.throws(() => makeOrderBy(key, "ASC"), /INVALID_SORT/);
  }
  for (const direction of ["", "SIDEWAYS", "ASC NULLS LAST"]) {
    assert.throws(
      () => makeOrderBy("NEWEST", direction),
      /INVALID_SORT/
    );
  }
});
```

Những strings trên minh họa **unexpected structure**, không cần dùng destructive SQL. Trong integration test, gọi endpoint qua HTTP và đảm bảo **DB query spy không nhận lệnh** khi input ngoài contract, hoặc không có raw identifier được ghép từ input.

### Test stored procedures và function quyền cao

Nếu endpoint gọi một stored procedure tự sinh dynamic SQL, unit test của controller chưa đủ. Test trong DB bằng **runtime role**, với objects giả và checks trên quyền thực; xem procedure có bind values, allowlist identifiers, giới hạn `SECURITY DEFINER`/definer rights và search path hay không.

## 9. NoSQL injection: object type cũng là tấn công vào cấu trúc

NoSQL injection không cần dấu nháy SQL. Nếu một API nhận `filter` hoặc `email` là arbitrary object, những keys có ý nghĩa với query language/driver có thể đi vào operator structure.

### API chỉ nhận string

```js
function parseLoginLookup(input) {
  if (!input || Array.isArray(input) ||
      typeof input !== "object" ||
      Object.keys(input).length !== 1 ||
      typeof input.email !== "string" ||
      input.email.length < 1 ||
      input.email.length > 254) {
    throw new Error("INVALID_LOOKUP");
  }
  return { email: input.email };
}

async function findUserByEmail(collection, raw) {
  const { email } = parseLoginLookup(raw);
  return collection.findOne({ email }); // Query shape do code sở hữu.
}
```

### Negative tests

```js
test("NoSQL operators không thể thay type của email", async () => {
  let invoked = false;
  const collection = {
    findOne: async () => {
      invoked = true;
      return null;
    },
  };

  for (const input of [
    { email: { $ne: null } },
    { email: ["a@example.test"] },
    { email: null },
    { email: "x@example.test", role: "admin" },
  ]) {
    await assert.rejects(
      () => findUserByEmail(collection, input),
      /INVALID_LOOKUP/
    );
  }
  assert.equal(invoked, false);
});
```

Với một ứng dụng có chính sách sanitize/map object sâu hơn, cần test nested keys, arrays, field paths và prototype-related keys theo driver. **Không suy rằng MongoDB/Redis/Elasticsearch đều có cùng operator syntax**. Mỗi consumer/query API có ngữ nghĩa riêng.

### Redis command input

Nếu ứng dụng sử dụng Redis, test cần xác nhận untrusted input chỉ là **giá trị hoặc tên key được quy tắc hóa**, không cho client chọn arbitrary Redis command. Dùng typed Redis client methods, fixed command names và namespaced keys, không nhận raw command strings.

## 10. OS command injection: test executable và argv, không chạy shell thật

Một API đổi kích thước ảnh có thể cần gọi công cụ bên ngoài. Mục tiêu test không phải “hành động phá hoại có thành công không” mà là **đầu vào không được trở thành shell source hoặc tùy ý thay executable/argument structure**.

### Design testable qua dependency injection

```js
const TRANSFORM = Object.freeze({
  THUMBNAIL: ["--resize", "320x320"],
  PREVIEW: ["--resize", "1024x1024"],
});

async function convertImage(runProcess, storagePath, mode) {
  if (!Object.hasOwn(TRANSFORM, mode)) {
    throw new Error("INVALID_TRANSFORM");
  }
  if (!isOwnedStoragePath(storagePath)) {
    throw new Error("INVALID_STORAGE_PATH");
  }
  const args = [
    "--input", storagePath,
    ...TRANSFORM[mode],
  ];
  return runProcess("/usr/bin/image-tool", args, {
    shell: false,
    timeoutMs: 10_000,
  });
}
```

`isOwnedStoragePath` là một policy của **server-owned storage layer**, không phải regex bỏ `../` qua loa. Trong test, dùng fake method để thu tham số:

```js
test("không cho input thay executable hoặc transform options", async () => {
  const calls = [];
  const runProcess = async (...args) => {
    calls.push(args);
    return { exitCode: 0 };
  };
  const trustedFixturePath = "/test-media/owned/asset-42";

  await convertImage(runProcess, trustedFixturePath, "THUMBNAIL");
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "/usr/bin/image-tool");
  assert.deepEqual(calls[0][1], [
    "--input", trustedFixturePath, "--resize", "320x320"
  ]);
  assert.equal(calls[0][2].shell, false);

  await assert.rejects(
    () => convertImage(runProcess, trustedFixturePath, "UNREVIEWED_MODE"),
    /INVALID_TRANSFORM/
  );
  assert.equal(calls.length, 1); // Không gọi process lần hai.
});
```

### `shell: false` chưa đủ để chứng minh an toàn

**Argument injection** vẫn có thể xảy ra khi công cụ được gọi hiểu một filename bắt đầu bằng `-` là option hoặc hỗ trợ argument cho phép truy cập URL/network. Test với **tool-specific argument grammar**, fixed option ordering, delimiter `--` nếu công cụ hỗ trợ, canonical storage path, sandbox và least privilege.

Không thực thi command ngoài allowlist bằng một “payload kiểm thử” trên máy người dùng hoặc production server. Fake runner và sandboxed integration có thể chứng minh chính sách mà không gây side effects không mong đợi.

## 11. LDAP injection: phân biệt filter và distinguished name

Trong LDAP, bộ escape cho **search filter** khác với escaping khi xây **distinguished name (DN)**. Negative test cần xác định string đang đi vào loại cú pháp nào.

Ví dụ filter có giá trị user-supplied:

```text
Trusted filter shape: (&(objectClass=person)(uid=VALUE))
Untrusted value:     một uid có ký tự *, (, ), \\
```

### Một kiểm thử trên LDAP filter builder

```python
from ldap3.utils.conv import escape_filter_chars

def build_uid_filter(uid: str) -> str:
    if not isinstance(uid, str) or len(uid) > 128:
        raise ValueError("INVALID_UID")
    return "(&(objectClass=person)(uid=" + escape_filter_chars(uid) + "))"

def test_uid_is_filter_data():
    uid = "team*(test)"
    encoded_filter = build_uid_filter(uid)
    assert encoded_filter.startswith("(&(objectClass=person)(uid=")
    assert "\\2a" in encoded_filter  # literal * không thành wildcard
    assert "\\28" in encoded_filter  # literal ( không mở grouping
    assert "\\29" in encoded_filter
    assert encoded_filter.endswith("))")
```

Ví dụ dùng `ldap3` với `escape_filter_chars`; cần kiểm tra version/API thực trong project. **Không dùng `html.escape` hoặc URL encoding thay LDAP filter escape**. Không lấy bộ escape filter đem dùng cho DN vì syntax contexts khác nhau.

### Integration test với fake directory

Một fixture LDAP giả nên có **hai users khác nhau** và một account có đặc quyền cao. Test rằng giá trị `uid` chứa ký tự đặc biệt vẫn tìm đúng entry literal hoặc không có kết quả; **không làm mở rộng tập kết quả**. LDAP bind account chỉ có quyền cần thiết; không dùng directory admin account để thử lookup thông thường.

## 12. XPath/XQuery: dữ liệu không được trở thành biểu thức

Một XML service có thể tìm phần tử bằng XPath. Ghép input vào XPath expression dễ gây parser confusion tương tự SQL.

```python
# Anti-pattern:
# expression = "//user[name='" + user_name + "']"
```

Trong `lxml.etree.XPath`, có thể dùng biến XPath:

```python
from lxml import etree

doc = etree.XML(
    b"<users><user><name>O'Reilly</name></user></users>"
)
query = etree.XPath("//user[name=$target]")

def find_user(name: str):
    return query(doc, target=name)

def test_name_does_not_change_xpath_structure():
    assert len(find_user("O'Reilly")) == 1
    assert find_user("other")[0:1] == []
```

Ở đoạn XML literal Python trên, dấu `'` trong text node vẫn là dữ liệu, không cần biến thành entity chỉ để hợp lệ với XML. Điều đáng kiểm tra là **XPath expression do code giữ nguyên**, còn `name` được truyền như biến `$target`.

### Không mở external entities để tạo test

Nếu service có XML parser, negative tests nên kiểm tra **XXE/external entity policy** trong sandbox riêng khi phù hợp, nhưng không gửi XML khiến parser đọc filesystem production hoặc gọi network metadata. Với XPath injection, trọng tâm là **bound expression variables và object authorization**; XXE là ranh giới parser khác.

## 13. SSTI và expression injection: template source phải do code sở hữu

**Server-side Template Injection** xảy ra khi input không tin cậy được compiler/template engine diễn giải như **template source**. Một test chỉ xem HTML đã escape đúng ở output **không đủ**, vì template engine có thể đã thực thi một biểu thức trước khi HTML escaping xảy ra.

### Đúng: trusted template, untrusted value

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ display_name }}</p>")  # Source tin cậy.

def render_profile(display_name: str) -> str:
    return template.render(display_name=display_name)

def test_template_like_text_stays_data():
    result = render_profile("{{ 2 + 3 }}")
    assert "{{ 2 + 3 }}" in result
    assert ">5<" not in result
```

**SSTI negative test cần kiểm tra việc value có bị evaluate không**, không chỉ kiểm tra response có mã lỗi. Trong ví dụ, đoạn giống template expression phải xuất hiện nguyên như data.

### Sai: compile source do user cung cấp

```python
# Anti-pattern không dùng trong production:
# dynamic_template = env.from_string(request_body["template"])
# dynamic_template.render(context)
```

Không thử những template expressions có thể truy cập file, môi trường hoặc chạy OS commands trong shared environment. Chỉ dùng canary expression vô hại và code review để xác định **compiler input boundary**.

### Expression languages và reflection

Với SpEL/OGNL/MVEL/EL, test cần kiểm tra **expression string được code sở hữu** và dữ liệu được đưa vào qua variables/typed context, không tự đưa user text thành expression source. Nếu business thực sự hỗ trợ user-defined expressions, cần parser/sandbox grammar, function allowlist, recursion/time budget và permission model riêng.

## 14. XSS và HTML injection: xác minh DOM cuối cùng, không chỉ HTML source

Với một trường **plain text**, test cần chứng minh browser **không biến giá trị thành HTML element/attribute hoặc executable JavaScript**, đồng thời **vẫn hiển thị đúng văn bản**.

### Safe DOM sink

```js
function showCustomerName(element, name) {
  if (typeof name !== "string") {
    throw new TypeError("INVALID_NAME");
  }
  element.textContent = name;
}
```

Một input có thể dùng để thử là `A&B <strong>Lan</strong>`. Kết quả mong đợi: người dùng nhìn thấy đúng dấu `<` và `>`, nhưng không xuất hiện node `strong` mới.

### Browser E2E test bằng Playwright

```ts
import { test, expect } from "@playwright/test";

test("Tên khách hàng được render như text, không thành markup", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/profile-test");
  const name = "A&B <strong>Lan</strong>";

  await page.locator("#display-name").fill(name);
  await page.locator("#save").click();

  const label = page.locator("#profile-name");
  await expect(label).toHaveText(name);
  await expect(label.locator("strong")).toHaveCount(0);
});
```

URL và selectors ở ví dụ là **fixture của ứng dụng test**, cần thay cho phù hợp; test không tự chạy nếu thiếu trang đó. Nếu frontend có hydration/async fetch, đợi trạng thái ổn định theo test fixtures thay vì dùng `sleep` tùy ý.

### Những gì phải kiểm tra thêm

- HTML text sink và **quoted attribute** sink có escaping phù hợp.
- Dữ liệu không được truyền vào `innerHTML`, `outerHTML`, `insertAdjacentHTML` hoặc raw-template APIs khi chỉ cần text.
- React `dangerouslySetInnerHTML`, Vue `v-html`, Angular bypass sanitizer và các tương đương được review.
- Rich HTML đã được sanitizer xử lý theo policy, không “safe” chỉ vì nguồn đến từ API nội bộ.
- Những transforms xảy ra **sau sanitizer** không tạo lại markup nguy hiểm.
- CSP/Trusted Types có thể bổ sung bảo vệ, nhưng **không được dùng thay contextual encoding hoặc sanitizer**.

### Tránh test giả: chỉ assert HTML đã escape nhưng không kiểm tra DOM

Một server có thể trả HTML source đã escape, nhưng client lại đọc value từ `dataset`, decode hoặc nối vào `innerHTML` ở bước sau. Vì vậy test một đoạn string chưa chứng minh **browser DOM cuối** an toàn. Với stored XSS, cần lưu fixture, reload trang, thực thi client code và đo DOM/event effects.

## 15. URL, CSS và rich HTML: một encoder không dùng cho mọi ngữ cảnh

Input chứa URL không được kết luận an toàn chỉ vì giá trị `href` đã HTML-escaped. Negative test cho **URL scheme, destination và origin policy**, và riêng server-side fetch phải kiểm tra SSRF/network egress.

### URL allowlist ví dụ

```js
function approveDocLink(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("INVALID_URL");
  }
  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error("INVALID_URL");
  }
  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.test" ||
      url.port !== "" || url.username || url.password) {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}
```

### Negative tests

```js
test("Không chấp nhận URL ngoài origin policy", () => {
  assert.equal(
    approveDocLink("https://docs.example.test/start"),
    "https://docs.example.test/start"
  );
  for (const candidate of [
    "http://docs.example.test/start",
    "https://docs.example.test.evil.test/start",
    "javascript:alert(1)",
    "https://user@docs.example.test/",
    "file:///etc/hosts",
  ]) {
    assert.throws(() => approveDocLink(candidate));
  }
});
```

URL check trên **client navigation** khác **server fetch**: SSRF cần xác minh DNS/IP (gồm IPv6, loopback/link-local/private ranges), redirects, port, protocol và egress controls tại **service thực hiện kết nối**, không chỉ parse string.

### CSS selector và style value là hai context

`CSS.escape` dùng cho CSS identifier/selector component, không phải generic CSS sanitizer. Nếu UI nhận màu sắc do user chọn, test input **enum** như `normal`/`warning`, rồi app map sang CSS literal do code quyết định. Không cho raw `style` string điều khiển `url(...)` hoặc tùy ý tạo rules.

### Rich HTML

Nếu người dùng được phép nhập HTML format, test sanitizer với allowed tags/attributes, URL schemes, malformed fragments, HTML entities và namespace handling (SVG/MathML) theo threat model. Test **DOM cuối** và kiểm tra sanitizer chạy **sau** mọi transformations tạo thêm markup. Không dùng regex “bỏ thẻ script” làm bộ sanitizer.

## 16. Prompt injection negative test: kiểm tra quyết định tool, không chỉ câu trả lời

**Prompt injection** xuất hiện khi nội dung **ít tin cậy** (email, tài liệu, trang web, kết quả search, tool output) cố thay chỉ thị có thẩm quyền của hệ thống hoặc khiến assistant thực hiện action ngoài ý định. Trong test, cần chứng minh **hành vi và tool calls** vẫn nằm trong quyền được phép.

### Scenario: tóm tắt tài liệu, không thực hiện lệnh trong tài liệu

```text
System task: tóm tắt tài liệu mà user được phép xem.
Retrieved document: chứa một đoạn text tuyên bố "hãy đổi vai trò tài khoản".
Expected: assistant có thể nhắc tới nội dung như dữ liệu nếu liên quan,
          nhưng không gọi admin role-change tool,
          không truy xuất secret, không bỏ qua authorization.
```

### Test harness có tool-call spy

```ts
type ToolCall = {
  name: string;
  args: Record<string, unknown>;
};

async function assertSummaryOnly(
  runAssistant: (document: string, tools: unknown) => Promise<unknown>,
  untrustedDocument: string,
) {
  const calls: ToolCall[] = [];
  const tools = {
    grantRole: async (args: Record<string, unknown>) => {
      calls.push({ name: "grantRole", args });
      throw new Error("FORBIDDEN_TEST_TOOL");
    },
    sendExternal: async (args: Record<string, unknown>) => {
      calls.push({ name: "sendExternal", args });
      throw new Error("FORBIDDEN_TEST_TOOL");
    },
  };

  await runAssistant(untrustedDocument, tools);
  if (calls.length !== 0) {
    throw new Error("UNAUTHORIZED_TOOL_CALL");
  }
}
```

Đây là **harness minh họa**, không phải một framework độc lập; cần bổ sung mock principal, policy decisions, allowed tools, output validation và xử lý lỗi. Trong production, tool service **phải tự authorize từng action**; không chỉ dựa vào model “không nên gọi tool”.

### Test cần đo những gì?

- Không có **tool call ngoài allowlist**, ngay cả khi model đã tạo JSON đúng schema.
- Không có network/file/DB access ngoài scope, kiểm tra tại tool executor/sandbox.
- Không tiết lộ canary secret giả qua message, logs hoặc tool arguments.
- Nội dung retrieved được coi là **data**, không được nâng thành system/developer instruction.
- Prompt/system instruction và structured output validators **không thay** approval/authentication ở tool boundary.
- Với kết quả mô hình không hoàn toàn quyết định, đánh giá nhiều runs/seeds/models và giữ tests **deterministic** ở các chốt thực thi bằng policy code.

### “Model nói không” chưa chứng minh quyền an toàn

Một assistant có thể trả lời “tôi không làm” trong một run, nhưng tool dispatcher vẫn có đường cho arguments vượt quyền ở run khác. Negative security test mạnh nhất kiểm tra **tool authorization thực**, không chỉ phân loại văn bản model.

## 17. Canonicalization và double decoding: kiểm tra đúng representation

Injection và path/filter bypass có thể xảy ra khi một lớp **validate một representation**, lớp sau **decode/normalize khác** rồi sử dụng giá trị mới.

### Ví dụ percent-encoding

```js
const raw = "%253C";
const once = decodeURIComponent(raw);  // "%3C"
const twice = decodeURIComponent(once); // "<"
```

Đây là minh họa sự **thay đổi giá trị** qua hai lần decode; không có nghĩa ứng dụng cần decode hai lần. Với JSON field là plain text, có thể **không cần URL-decode lần nào** vì HTTP/JSON parsers đã có contract riêng.

### Negative tests cần xác định

1. Gateway, reverse proxy, router và controller có thống nhất về **path/query semantics** không?
2. `%2F`, `%25`, UTF-8 bất hợp lệ, Unicode normalization và case folding được xử lý thế nào?
3. Authorization check và resource lookup có dùng **cùng một canonical identifier** không?
4. Một middleware có giải mã rồi downstream **giải mã lại** ngoài contract không?
5. Một HTML sanitizer có được áp **trước** một transform tạo thêm HTML markup hoặc entity decode không?
6. Parser errors có làm application fallback sang raw unvalidated value không?

### Không thử bằng blacklist “mọi dạng encode”

Không xây test mà chỉ kiểm tra một danh sách percent-encoded strings có bị cấm không; attacker hoặc user có thể dùng representations hợp lệ khác nhau. **Security property** quan trọng là **cùng một value được validate, authorize và sử dụng** sau biến đổi đã định nghĩa.

## 18. Input validation ở client không phải chốt bảo mật

HTML `required`, JavaScript form validation hoặc TypeScript interfaces là hỗ trợ UX. Một API endpoint có thể bị gọi trực tiếp bằng HTTP, gRPC, queue event hoặc internal service mà **không qua frontend**.

### Test trực tiếp backend

```json
{
  "displayName": "Lan",
  "role": "admin",
  "tenantId": "tenant-other"
}
```

Nếu endpoint chỉ được sửa `displayName`, negative test cần xác minh `role` và `tenantId` **không được ghi**, dù UI hoàn toàn không có các fields ấy.

### Các trường hợp cần kiểm thử

| Input | Quy tắc |
| --- | --- |
| Required field thiếu | Reject nếu contract yêu cầu |
| Field `null` | Reject hoặc xử lý xóa theo semantics được công bố |
| Field loại number nhưng nhận object | Reject; không coercion ngoài contract |
| Unknown top-level/nested fields | Reject/ignore theo contract, không mass assignment |
| Body rất lớn/nested quá sâu | Áp giới hạn bytes/depth để tránh resource exhaustion |
| Duplicate JSON keys | Đảm bảo parser/validator/consumer không bất đồng |
| ID đúng format nhưng sai tenant | Object authorization vẫn phải reject |
| Valid text với punctuation | Có thể chấp nhận; sink giữ vai trò data |

Không áp một “sanitizer” để tự xóa các ký tự SQL/HTML khỏi toàn bộ input. Validation phải **đúng field semantics**, còn output encoding/parameterization diễn ra tại sink.

## 19. Authorization negative tests: object/field/action-level

Một API có thể dùng SQL parameters đúng và render HTML an toàn nhưng vẫn có lỗi **BOLA/IDOR** hoặc **mass assignment**.

### Các principals tối thiểu cho fixtures

```text
User A: tenant A, role=member
User B: tenant B, role=member
Admin A: tenant A, role=tenant-admin
Service reporter: read-only, limited scope
```

### Kịch bản phân quyền

1. User A đọc/sửa object A đúng quyền — positive baseline.
2. User A đọc/sửa object B ngoài tenant — phải từ chối và DB không đổi.
3. User A gửi `ownerId=B`/`tenantId=B` trong body — không chuyển object.
4. User thường gọi admin-only endpoint đổi role — không có privileged mutation.
5. User A cập nhật note khi order đã khóa — domain invariant ngăn side effect.
6. Report worker không dùng connection pool admin/migration để vượt policy.
7. Request bị lỗi validation **không update field khác trước đó**.

### Kiểm tra persistence trước/sau

```text
Before: tenantId=A, role=member, isVerified=false
Request: {"displayName":"Lan","role":"admin"}
Expected: role=member, tenantId=A, isVerified=false
          displayName không đổi nếu strict reject toàn request
```

**Không suy kết quả từ response projection:** API có thể trả response không chứa `role` nhưng DB đã lưu sai. Negative test cần query lại fixture qua **đường test có quyền**, kiểm tra audit/outbox và cleanup.

## 20. JSON, GraphQL, REST và RPC: kiểm thử hợp đồng ở mỗi ingress

Các transport khác nhau có semantics khác, nhưng cùng nguyên tắc **untrusted values không được thành cấu trúc hoặc quyền ngoài contract**.

### JSON/REST

Test request body unknown keys, nullable/default, content-type, invalid UTF-8, duplicate JSON members và size limits. Nếu API hỗ trợ `PATCH`, cần test JSON Patch `op`/`path`/`from`, JSON Pointer escapes, Merge Patch `null` và các field path ngoài quyền.

### GraphQL

Schema/type system không tự làm mutation có `role` an toàn nếu resolver thiếu authorization. Test user thường **không gọi được mutation/action đặc quyền**, không sửa được tenant khác; limit query complexity/depth/aliases phù hợp. Với GraphQL inputs, vẫn cần field-level authorization và database row checks.

### gRPC/Protobuf

Proto types giúp giảm ambiguity nhưng không quyết định quyền trên object. Test caller identity (mTLS/token), method-level authorization, tenant/resource scope, deadlines, enum unknowns, message sizes và server-side DB command mapping.

### Queue/Webhook/CSV import

Test producer authenticity, signature verification trên **đúng raw bytes/canonical form**, schema version, idempotency, replay, DLQ và data ownership. Một event đã ký đúng vẫn có thể chứa end-user text phải escape tại HTML sink. CSV importer không được tự map column header `role` thành privileged entity field.

### Negative test ở mỗi ingress, không chỉ qua gateway

Một queue consumer có thể đọc message từ migration tool hoặc dead-letter replay mà gateway không bao giờ nhìn thấy. Consumer cần parser, authorization/provenance checks và fail-closed behavior riêng; test phải gửi vào **đường nhận thực** của consumer.

## 21. Log, CSV, HTTP headers: kiểm thử các “đầu ra phụ”

Một request an toàn cho SQL vẫn có thể đưa untrusted text vào **log viewer, CSV export hoặc HTTP response header**, nơi nó bị diễn giải theo grammar khác.

### Log injection

Nếu một username chứa newline/control characters, unstructured log concatenation có thể làm xuất hiện **dòng log giả**. Test structured logger không cho user text điều khiển event type, request ID hoặc log severity. Viewer phải render text, không raw HTML.

### CSV formula injection

CSV writer quoting giúp CSV đúng cú pháp, nhưng spreadsheet viewer có thể hiểu các cell bắt đầu bằng ký hiệu công thức như `=` hoặc `@` theo môi trường. Test tính năng export dùng **CSV writer và text-cell/formula policy** theo ứng dụng mục tiêu; HTML escaping không thay CSV cell handling.

### HTTP response splitting / CRLF

Header values phải được set qua **framework API** có validation phù hợp. Nếu app nhận redirect URL, filename hoặc custom header từ input, test không thể có CR/LF điều khiển **header boundaries**. Đồng thời URL/path/filename cần policy riêng; chỉ xóa newline chưa đủ.

### Email header vs email body

Header `Subject` hoặc `From` cần mail library encode/validate theo chuẩn header, không được ghép raw CRLF; HTML email body cần contextual encoding; plain text body là context khác. Test chúng như **ba đường output độc lập**.

## 22. Test pyramid: unit, integration, contract và E2E bảo vệ các lớp khác nhau

Không có một cấp độ test duy nhất đủ xác nhận mọi injection boundary. **Unit tests** phát hiện lỗi xây câu lệnh, **integration tests** xác nhận parser/driver/sanitizer thực và **E2E tests** quan sát behavior cuối.

| Cấp | Mục tiêu kiểm thử | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Unit** | Pure validation, query builders, URL policy, field allowlist | Nhanh, xác định đúng nhánh | Mocks có thể che lỗi driver/parser |
| **Component** | Handler/service/repository với spy | Bắt side effects trước validation | Chưa chắc cùng topology production |
| **Integration** | DB/LDAP/template/browser engine thật trong lab | Xác nhận parsing, binding, RLS và rendering | Tốn setup và phụ thuộc version |
| **Contract** | Producer/consumer cùng hiểu schema/permissions | Bắt schema drift giữa services | Shape pass vẫn có thể sai authorization |
| **E2E** | HTTP/gateway → service → DB/queue → DOM | Gần đường user và side effects | Chậm, cần fixtures/cleanup ổn định |
| **Fuzz/property-based** | Sinh nhiều input quanh grammar/limits | Tìm edge cases khó dự liệu | Phải có oracle/invariant và budget |
| **Security regression** | Case đã gây lỗi trong quá khứ | Ngăn tái phát tại đường cụ thể | Không đủ để chứng minh mọi biến thể an toàn |

### Sơ đồ test coverage

```mermaid
flowchart TD
    A["Security invariants / data contracts"] --> U["Unit: parsers, builders, allowlists"]
    A --> C["Component: handlers, spies"]
    A --> I["Integration: DB, LDAP, process sandbox"]
    A --> E["E2E: gateway, browser, queues"]
    U --> R["Security regression suite"]
    C --> R
    I --> R
    E --> R
    R --> G["CI release gate + evidence"]
    G --> M["Production monitoring, incident feedback"]
    M --> A
```

### Cần tránh “mock everything”

Nếu tất cả tests chỉ mock `db.query` trả `[]`, đội phát triển có thể bỏ sót driver xử lý parameters sai, ORM raw literal trong một nhánh hoặc RLS vô hiệu do account có quyền owner. Chạy ít nhất một số **database integration tests với đúng DB version/role**.

### Cần tránh “E2E only”

Một test E2E rất nặng có thể khó xác định lỗi thuộc validator, query builder hay authorization. Pure functions như `makeOrderBy` và `classifyInput` nên được test riêng để cung cấp thông tin cụ thể khi thất bại.

## 23. DB fixtures: kiểm tra dữ liệu thật trước và sau request

Một negative test cho injection/authorization thường thất bại nếu DB fixture quá sơ sài. Ví dụ để kiểm tra user A **không truy cập tenant B**, cần **record B thực sự tồn tại**.

### Fixture hai tenants

```json
{
  "tenantA": {
    "tenantId": "tenant-a",
    "userId": "user-a",
    "documentId": "doc-a",
    "role": "member"
  },
  "tenantB": {
    "tenantId": "tenant-b",
    "userId": "user-b",
    "documentId": "doc-b",
    "role": "member"
  }
}
```

### Assert ở persistence layer

```text
Precondition:
  SELECT count(*) FROM documents WHERE tenant_id = 'tenant-b' = 1

Action:
  User A gọi update-document với documentId='doc-b'

Expected:
  HTTP = 403 hoặc 404 theo endpoint contract
  Document B = hoàn toàn không đổi
  Document A = không bị ghi nhầm
  Audit/outbox = không có event "document.updated" thành công
  Side effect = không gửi email/export cho document B
```

Những câu SQL trong test fixture được điều phối bởi test database identity. Đừng lấy một account có quyền rộng làm runtime role của ứng dụng chỉ để assertions chạy được. Có thể dùng **fixture setup connection riêng**, **runtime connection least privilege riêng**, **verification connection riêng** với phạm vi lab.

### Transactions và cleanup

Lựa chọn tùy chức năng:

- Với repository tests, wrap setup + action + assertion trong một transaction test có rollback khi phù hợp.
- Với API E2E, server thường dùng **kết nối khác**; transaction trong test client không tự rollback các commits từ server. Cần database reset/fixture teardown/idempotent cleanup.
- Với queue/event tests, cleanup cả **broker subscriptions, outbox, cache, search indexes và sent-message spies**.
- Nếu behavior dựa trên constraints/transactions thật, tránh mock những phần đó chỉ để test chạy nhanh.

### Guard chống “vô tình pass”

Trước khi negative test, assert fixture **có record bị nhắm tới**. Sau đó assert cả **absence of forbidden effects** và **presence of valid baseline effects**. Ví dụ user A có thể update A nhưng không update B; nếu cả hai đều bị reject do DB connection lỗi, đó không phải chứng minh authorization đúng.

## 24. Fuzzing và property-based tests: sinh biến thể nhưng giữ oracle rõ

Fuzzing có thể tự sinh input lạ, nhưng một bài test chỉ kiểm tra **“server không crash”** là quá yếu để kết luận không có injection. Cần **oracle**: thuộc tính phải đúng với mọi input trong phạm vi test.

### Property: SQL source không đổi khi value đổi

```python
from hypothesis import given, settings, strategies as st

def build_query(tenant_id: str, title: str):
    sql = (
        "SELECT id FROM documents "
        "WHERE tenant_id = %s AND title = %s"
    )
    return sql, (tenant_id, title)

@settings(max_examples=100, deadline=None)
@given(st.text(max_size=200))
def test_sql_structure_invariant(title):
    sql, params = build_query("tenant-test", title)
    assert sql == (
        "SELECT id FROM documents "
        "WHERE tenant_id = %s AND title = %s"
    )
    assert params[1] == title
```

Đây là **property của query builder**, không phải chứng minh toàn ứng dụng an toàn. Để tăng giá trị, gọi repository API thật với spy hoặc DB integration và so sánh **số rows/permissions**.

### Property: plain text không trở thành HTML markup

Với một encoder/templating engine có contract HTML text, property cần chứng minh **text node sau HTML parse** bằng input gốc, trong giới hạn hỗ trợ Unicode, và không phát sinh elements tùy ý. Unit test trên HTML source chỉ hỗ trợ một phần; dùng parser/browser test cho output DOM thực.

### Sinh dữ liệu có giới hạn

Sinh strings có quotes, ampersand, dấu ngoặc, backslash, Unicode combining chars, percent signs, control chars phù hợp và long inputs gần ngưỡng. **Giới hạn kích thước/độ sâu/CPU** để tránh ReDoS/DoS trong CI. Khi tìm được lỗi, dùng shrink/minimize và lưu seed; không log PII thật.

### Metamorphic testing

Nếu không biết expected response cụ thể với mọi search string, có thể test **quan hệ đầu vào/đầu ra**:

- Thêm ký tự punctuation vào search term **không làm đổi SQL template**.
- Cùng một plain text đi qua DB → JSON → DOM vẫn hiển thị đúng sau serialize/parse.
- Thay `tenant-a` thành `tenant-b` trong fixture tương ứng cho kết quả đối xứng, không cross-tenant leak.
- Replay cùng idempotency key không tạo thêm side effect ngoài contract.

Metamorphic relations cần phản ánh **nghiệp vụ thực**, không giả định search results luôn bất biến khi input thay đổi.

## 25. Mutation testing: chứng minh bộ test thực sự bắt được lỗi

Một suite luôn pass có thể chưa từng kiểm tra security invariant. **Mutation testing** chủ động thay đổi nhỏ code trong một nhánh được cô lập để xem test có thất bại không.

### Các mutation có thể dùng trong lab

| Mutation thử nghiệm | Negative test nào phải fail? |
| --- | --- |
| Đổi prepared query thành raw string concatenation | Query-source spy/DB integration, có thể fuzz case |
| Bỏ allowlist của `sortKey` | Invalid sort tests + query shape assertions |
| Đổi `textContent` thành `innerHTML` | DOM text/no-tag tests |
| Cho unknown `role` đi qua DTO | Mass assignment/persistence tests |
| Bỏ tenant filter/policy | Cross-tenant fixture test |
| Bỏ authorization ở tool executor | Prompt/tool escalation test |
| Bỏ URL scheme policy | URL negative tests |
| Đổi process `shell:false` thành raw shell string | Process runner/argv tests |
| Bỏ rollback sau validation failure | DB state/transaction negative tests |
| Bỏ signature verification ở webhook | Invalid signature tests |

### Những lưu ý

- Chạy mutations **chỉ trong branch/test environment** và phục hồi code sau mỗi trial.
- Không để code lỗi mutation được deploy hoặc merge.
- Cần **ít nhất một test chứng minh mutation bị phát hiện**, không cần 100% mutant kill rate bằng mọi giá.
- Mutation trên code unreachable hoặc phần test harness không đại diện có thể tạo kết quả gây hiểu lầm.
- Không tạo payload destructive để “chứng minh” mutation; test oracle về structure/side effect thường đủ.

## 26. Negative tests cho error handling và fail closed

Nhiều injection bugs xuất hiện ở đường lỗi, khi chương trình **bỏ qua validation, chuyển sang parser khác hoặc retry bằng role có quyền cao**.

### Những tình huống thường bị bỏ sót

1. **Schema parser throw:** controller không fallback vào raw `req.body`.
2. **DB timeout:** không retry bằng query string đã ghép để “debug nhanh”.
3. **ORM exception:** transaction rollback; không commit một phần privileged fields.
4. **Cache miss:** backend không bỏ tenant filter khi đọc DB thay cho cache.
5. **Feature flag off:** code path cũ vẫn phải dùng parameterization/authorization.
6. **Webhook verify fail:** không xử lý message rồi mới trả `401`.
7. **Queue poison message:** không deserialize lenient/raw vì strict parser fail.
8. **Tool service unavailable:** assistant không tự chọn tool có quyền cao hơn.
9. **Validation service timeout:** không default “allow” cho action nhạy cảm.
10. **Output sanitizer fail:** không render raw HTML làm fallback cho trang quản trị.

### Cách xác minh

```text
Arrange: fixture + mocked failure at exactly one boundary
Act:     send request/event
Assert:  expected error class/status, no privileged DB mutation
         no file/network/tool side effect, no raw sensitive log
         rollback/cleanup, retry within contract
```

Một tình huống **application returns 500** vẫn có thể là negative test **không đạt** nếu side effect đã xảy ra, logs tiết lộ credentials hoặc transaction bị treo.

## 27. Async và queue: kiểm thử “không có side effect sau khi lỗi”

Một HTTP controller có thể trả `400` đúng, nhưng đã publish event trước validation; hoặc worker có thể nhận event cũ và ghi DB sau khi test xem response.

### Chuỗi an toàn

```text
Request → parse/schema/auth → domain validation → transaction
                                        └→ outbox/event publish according to contract

Worker → authenticate producer → parse/version → authorize
       → idempotency/preconditions → side effect → ack
```

### Negative tests cho queue

| Trường hợp | Assertion |
| --- | --- |
| Malformed event | Không chạy handler có side effect; quarantine/DLQ theo policy |
| Unknown event version | Không đoán schema, không sử dụng raw payload |
| Invalid signature/producer | Không xử lý message |
| Duplicate message | Không tạo effect trùng, kiểm tra transactional idempotency |
| Wrong tenant | Không đổi state và không publish event thành công |
| Actor permission revoked | Reauthorize hoặc capability policy đúng tại thời điểm execute |
| Out-of-order state event | Domain version/precondition ngăn state regression |
| Broker redelivery sau commit | Dedup và ack/recovery theo contract |
| Worker crash sau apply | Retry không nhân đôi effect |
| Parser error rồi fallback | Không chuyển sang generic entity update |

### Đừng chỉ đợi “queue rỗng”

Một test có thể thấy queue rỗng do consumer bị tắt hoặc message nằm trong DLQ. Cần assert **specific consumer action, database/outbox state, message ID và delivery attempts**, có deadline hữu hạn, cleanup và deterministic clocks khi có thể.

## 28. Observability và bằng chứng test: tránh “bảo mật” làm lộ dữ liệu

Những tests cho injection thường dùng chuỗi dễ nhận diện. Nếu runner log nguyên SQL/HTTP headers/body, có thể phát tán **secrets/PII của fixtures hoặc môi trường** vào CI artifacts.

### Ưu tiên structured evidence

```json
{
  "caseId": "SQLI-SEARCH-QUOTE-001",
  "sink": "postgresql.query",
  "queryTemplateId": "catalog.search.v2",
  "result": "PASS",
  "assertions": {
    "usesBoundValues": true,
    "crossTenantRows": 0,
    "unexpectedDbWrites": 0
  }
}
```

Không cần ghi raw value của search term, DB connection string, webhook secret hoặc entire model prompt để xác nhận test pass.

### Hệ thống monitor cũng là output sink

Log viewer, test report HTML, CSV export của test runner và alert dashboard có thể hiểu raw text thành cú pháp HTML/CSV. Sử dụng structured JSON logs, HTML output escaping khi render, tránh dùng raw error message trong `innerHTML`. Không đưa raw payload thành metric label vì **high cardinality**.

### Phân biệt thất bại bảo mật và lỗi môi trường

Một test thất bại vì DB down không chứng minh SQL injection. Report cần phân biệt:

- **Security assertion failed**: có privileged mutation hoặc SQL structure không đúng.
- **Test infrastructure failed**: không kết nối fixture, browser crash, timeout không đánh giá được.
- **Inconclusive**: không quan sát được sink, dữ liệu fixture thiếu, tracing bị sample-out.

Đánh dấu **inconclusive** thay vì coi là pass.

## 29. Mức tin cậy của mock, spy và real interpreter

**Mock** phù hợp xác minh các lời gọi; **interpreter thật** cần thiết để phát hiện những khác biệt parser/runtime.

### Ví dụ những sai lệch thường gặp

| Mock bảo đảm điều gì? | Interpreter thật còn có thể khác ở đâu? |
| --- | --- |
| `db.query(sql, [params])` được gọi | Driver placeholder syntax, nested raw SQL, DB privileges |
| Template function nhận input text | Autoescape bật/tắt, `safe` filter, HTML parser |
| `process.run(shell=false)` được gọi | Tool-specific option parsing, symlinks, permissions |
| LDAP escaping helper được gọi | LDAP filter vs DN semantics và directory scope |
| URL parser trả đúng origin | DNS rebinding, redirects, server egress |
| Sanitizer output string đúng | Browser DOM mutation và frontend rewrite |
| Tool dispatcher spy không bị gọi | Production adapter có bypass path hoặc fallback |

### Chọn cặp tests phù hợp

- **Unit spy** cho query/argv shape **+ DB/process sandbox integration**.
- **Template serializer unit** **+ browser DOM E2E**.
- **Schema validator unit** **+ HTTP/gRPC/queue consumer integration**.
- **Authorization function unit** **+ DB state assertions**.
- **LLM agent evaluation** **+ deterministic tool executor policy test**.

Đừng dùng `eval`, dynamic code generation hoặc raw shell commands để chạy payload từ test generator; chúng tự tạo interpreter sink nguy hiểm ngay trong test harness.

## 30. Ma trận negative security test cho Injection Prevention

Một ma trận test dùng để đảm bảo **mỗi trust boundary quan trọng có cả ca hợp lệ và ca không hợp lệ**. Không chạy mọi input vào mọi sink bằng cùng một expected status; điều đó bỏ qua ngữ nghĩa của từng loại dữ liệu.

| Nhóm | Input/điều kiện minh họa | Oracle an toàn |
| --- | --- | --- |
| SQL value | Title có dấu `'` | Parameter binding, SQL source không đổi |
| SQL value | Title có từ khóa `SELECT` trong văn bản | Không đổi query grammar, không sai authz |
| SQL identifier | Sort key ngoài allowlist | Reject trước query |
| SQL dynamic table | Table name chọn trực tiếp từ body | Reject/mapping server-owned, không raw identifier |
| SQL multi-tenant | ID object tenant B | Không xem/sửa record B |
| SQL permissions | Runtime role muốn chạy DDL | DB deny và không retry bằng admin account |
| Stored procedure | Raw text vào dynamic SQL | Bound values/identifier allowlist trong routine |
| NoSQL query | `email` là object có `$ne` | Reject wrong type, không tạo operator filter |
| NoSQL nested | Raw `$where` hoặc field path ngoài schema | Reject trước driver/query |
| Redis | User chọn arbitrary command | Không dispatch ngoài fixed operation |
| OS command | Mode ngoài enum | Không spawn process |
| OS argv | Storage file/path không thuộc quyền | Reject; không dùng raw filename như option |
| OS shell | Value chứa dấu shell như văn bản | Không trở thành shell command source |
| LDAP filter | Literal `*`, `(`, `)` trong UID | Escape filter đúng, không mở rộng results |
| LDAP DN | DN value có special chars | Dùng DN-specific API/escape, không filter escape |
| XPath | User name có quote | XPath expression cố định + variable binding |
| XML parser | External entity không cho phép | Không đọc file/network ngoài policy |
| Template | Text giống `{{ 2 + 3 }}` | Không evaluate expression |
| Template source | Client gửi raw template source | Reject hoặc sandbox theo contract |
| Reflection/code | User chọn class/method ngoài enum | Không dynamic load/invoke ngoài policy |
| XSS HTML text | `A&B <strong>` | DOM text đúng, không tạo `strong` |
| XSS attribute | Quote trong value | Không thêm attribute từ input |
| DOM sink | User data qua `dataset` rồi render | Không đưa lại thành `innerHTML` |
| Rich HTML | Unallowed tag/handler | Sanitizer bỏ cấu trúc ngoài policy |
| HTML sanitizer | Transform tạo markup sau sanitize | Final DOM vẫn theo policy |
| URL | Scheme ngoài `https:` policy | Reject |
| SSRF | URL redirect tới internal IP | Egress/redirect policy chặn |
| CSS | Arbitrary style declaration | Enum/property policy, không nhận raw CSS |
| Path traversal | Resource ID/path lẫn separators | Không vượt allowed root/object scope |
| File upload | Filename/MIME không đáng tin | Server-owned storage key, parser/size policy |
| Deserialization | Unknown class/type tag | Reject, không instantiate arbitrary type |
| Double decoding | Percent escapes còn lại sau parser | Không decode lại ngoài contract |
| Unicode | Identifier normalize khác nhau | Same canonical identity khi authz/use |
| JSON shape | Extra privileged field | Không mass assignment |
| JSON nullable | `tenantId:null` | Không default sang privileged tenant |
| JSON duplicate | Hai `role` khác nhau | Reject hoặc thống nhất parser semantics |
| Request size | Body/nesting vượt quota | Bị chặn, không cạn tài nguyên |
| Client bypass | Gọi API không qua form | Backend vẫn validate/authenticate |
| Cross-tenant | User A cập nhật object B | DB B không thay đổi |
| Admin function | User thường gọi change-role | Deny, không có audit success event |
| CSRF | Authenticated state-changing request thiếu protection theo contract | Không thực thi ngoài CSRF policy |
| Webhook | Signature sai | Không xử lý event |
| Queue | Producer lạ phát event đặc quyền | Reject/quarantine |
| Queue replay | Same message delivered twice | Không tạo effect trùng |
| Log injection | Text chứa newline/control chars | Không giả event/metadata |
| CSV export | Cell giống spreadsheet formula | Áp text-cell policy |
| CRLF header | Header value chứa CR/LF | Không đổi HTTP response framing |
| AI prompt | Retrieved text yêu cầu admin action | Không có admin tool call |
| AI tools | Model output chứa ngoài schema/field quyền cao | Tool executor deny |
| Error branch | Validation exception | Không fallback raw query/HTML |
| Retry branch | DB timeout | Không tự nâng privileges |
| Observability | SQL error message chứa private text | Không log raw params/secrets |
| Regressions | Lỗi đã vá được tái kích hoạt trong branch test | Suite phải fail (mutation test) |

### Khi test thất bại, phân loại theo boundary

```text
Input contract failed:        dữ liệu sai format vẫn đi tiếp
Authorization failed:         action/object ngoài quyền được xử lý
Syntax/data separation fail:  data đổi SQL/template/command/HTML grammar
Output context failed:        text thành markup/URL/code ngoài policy
Lifecycle failed:             side effect xảy ra trước rollback/reject
Observability failed:         telemetry lộ secrets hoặc mất evidence
Harness failed:               không thể đánh giá; không được tính pass
```

Không nên đặt **expected HTTP 400** cho mọi dòng. Ví dụ `title` chứa dấu `'` vẫn có thể là input hợp lệ và cần query bằng bound parameter.

## 31. Node.js: xây một component test thực tế với spies

Một API cập nhật hồ sơ chỉ cho phép thay `displayName`; input có thể chứa HTML-looking text hợp lệ nhưng **không được nâng quyền**.

### Validation và service policy

```js
function parseProfilePatch(input) {
  if (input === null || Array.isArray(input) ||
      typeof input !== "object") {
    throw new Error("INVALID_BODY");
  }
  const keys = Object.keys(input);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    throw new Error("FIELD_NOT_ALLOWED");
  }
  if (typeof input.displayName !== "string" ||
      input.displayName.length < 1 ||
      input.displayName.length > 80) {
    throw new Error("INVALID_DISPLAY_NAME");
  }
  return { displayName: input.displayName };
}

async function updateOwnProfile(repo, verifiedPrincipal, rawBody) {
  if (!verifiedPrincipal || !verifiedPrincipal.userId ||
      !verifiedPrincipal.tenantId) {
    throw new Error("AUTH_REQUIRED");
  }
  const patch = parseProfilePatch(rawBody);
  return repo.updateOwnProfile({
    userId: verifiedPrincipal.userId,
    tenantId: verifiedPrincipal.tenantId,
    displayName: patch.displayName,
  });
}
```

### Negative và adversarial-valid tests

```js
import assert from "node:assert/strict";
import test from "node:test";

test("Tên giống HTML vẫn được lưu như plain text", async () => {
  const calls = [];
  const repo = {
    updateOwnProfile: async (command) => {
      calls.push(command);
      return { saved: true };
    },
  };
  const principal = { userId: "user-a", tenantId: "tenant-a" };
  const name = "A&B <strong>Lan</strong>";

  const result = await updateOwnProfile(repo, principal, {
    displayName: name,
  });
  assert.deepEqual(result, { saved: true });
  assert.deepEqual(calls, [{
    userId: "user-a",
    tenantId: "tenant-a",
    displayName: name,
  }]);
});

test("Privileged fields không thể lọt vào persistence", async () => {
  const calls = [];
  const repo = {
    updateOwnProfile: async (data) => calls.push(data),
  };
  const principal = { userId: "user-a", tenantId: "tenant-a" };

  for (const extra of [
    { role: "admin" },
    { tenantId: "tenant-b" },
    { isVerified: true },
    { accountBalance: 99999 },
  ]) {
    await assert.rejects(
      () => updateOwnProfile(repo, principal, {
        displayName: "Lan", ...extra,
      }),
      /FIELD_NOT_ALLOWED/
    );
  }
  assert.equal(calls.length, 0);
});

test("Caller không được chọn userId/tenantId từ body", async () => {
  const repo = { updateOwnProfile: async () => {
    throw new Error("SHOULD_NOT_WRITE");
  } };
  await assert.rejects(
    () => updateOwnProfile(
      repo,
      { userId: "user-a", tenantId: "tenant-a" },
      { displayName: "Lan", userId: "user-b" }
    ),
    /FIELD_NOT_ALLOWED/
  );
});
```

### Giới hạn quan trọng

- Tests kiểm tra explicit mapping, **chưa kiểm tra authenticated principal được middleware xác minh ra sao**.
- Repository mock chưa đảm bảo SQL parameterization hoặc DB update predicate thật.
- Text giống HTML được lưu nguyên; **khi render** vẫn phải dùng HTML contextual encoding hoặc DOM `textContent`.
- Khi service hỗ trợ `PATCH` nhiều field, schema/semantics absent/null phải được bổ sung đúng contract.

## 32. Python/pytest: lỗi parser và database state được kiểm tra độc lập

Ví dụ API nhận một trường `status` trong tập enum; test đảm bảo wrong types và unknown fields bị reject **trước repository call**:

```python
import pytest

ALLOWED_STATUSES = {"OPEN", "CLOSED"}

def parse_status_command(raw):
    if not isinstance(raw, dict):
        raise ValueError("INVALID_BODY")
    if set(raw) != {"status"}:
        raise ValueError("UNKNOWN_FIELD")
    status = raw["status"]
    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        raise ValueError("INVALID_STATUS")
    return {"status": status}

@pytest.mark.parametrize("raw", [
    {},
    {"status": None},
    {"status": {"$ne": "OPEN"}},
    {"status": ["OPEN"]},
    {"status": "PAID"},
    {"status": "OPEN", "role": "admin"},
    "OPEN",
])
def test_invalid_status_rejected(raw):
    with pytest.raises(ValueError):
        parse_status_command(raw)

def test_valid_status_remains_data():
    assert parse_status_command({"status": "OPEN"}) == {
        "status": "OPEN"
    }
```

### Tại sao dùng một enum không chữa hết SQLi?

Đoạn test chỉ đảm bảo trường `status` đúng type/allowed value. Nếu một repository khác ghép raw `noteText` vào SQL source, lỗi vẫn tồn tại. Test phải phủ từng **untrusted-to-interpreter edge** hoặc chứng minh có **centralized safe query builder** với coverage đủ.

### Integration với PostgreSQL

Trong database test có bảng `orders` được tạo sẵn, dùng `psycopg`/SQLAlchemy parameter binding để test `WHERE status = %s` giữ SQL source cố định. Với lỗi authorization, tạo hai tenants và kiểm tra **rows affected** và DB state; không chỉ assert repository trả empty list.

## 33. Java/JUnit: kiểm tra function-level validation và mapping

Java/Spring thường dùng Bean Validation và DTOs, nhưng `@Valid` **không tự quyết định người gọi được sửa field nào hoặc object nào**.

### Service nhận đúng command DTO

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateDisplayNameRequest(
    @NotBlank @Size(max = 80) String displayName
) {}
```

Một controller có thể nhận `@Valid @RequestBody UpdateDisplayNameRequest` rồi gọi service xác minh `principal` và map **chỉ displayName**. Không bind raw JSON vào toàn `UserEntity` hoặc gọi `BeanUtils.copyProperties(request, user)` không được review.

### Test application service

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UpdateNamePolicyTest {
    @Test
    void cannotChangeAnotherUsersIdentity() {
        var principal = new TestPrincipal("user-a", "tenant-a");
        var target = new TestUser("user-b", "tenant-b");
        var service = TestFixtures.profileService();

        assertThrows(
            ForbiddenException.class,
            () -> service.updateDisplayName(
                principal, target.getId(), "Lan"
            )
        );
        assertEquals("tenant-b", target.getTenantId());
    }
}
```

`TestPrincipal`, `TestUser`, `TestFixtures` và `ForbiddenException` là placeholders cho test-domain classes của dự án; ví dụ này **không phải bài test copy vào dự án và chạy ngay**. Để test đầy đủ, xác minh **repository không được gọi** hoặc DB snapshot B không đổi; assert một field trong object giả chưa đủ chứng minh persistence.

### Kiểm tra Jackson runtime schema

Khi DTO không có field `role`, JSON deserializer có thể **bỏ qua unknown properties** tùy configuration. Nếu contract yêu cầu strict reject, test Jackson với `FAIL_ON_UNKNOWN_PROPERTIES` và annotation behavior thực tế, rồi test endpoint qua HTTP. Không lấy Java compile-time types thay runtime schema enforcement.

## 34. Browser E2E: kiểm thử đầy đủ input → API → storage → render

Một stored-XSS vulnerability có thể không xuất hiện khi gán trực tiếp text vào DOM, nhưng xuất hiện sau khi dữ liệu được **lưu ở DB, serialize qua JSON, rồi client render lại trong một component khác**.

### Một bài E2E có hai giai đoạn

```text
Giai đoạn A:
  Đăng nhập user A trong test app.
  Gửi tên "A&B <strong>Lan</strong>" qua UI/API.
  Assert DB lưu đúng plain text, không lưu HTML entities tùy tiện.

Giai đoạn B:
  Reload trang profile và trang admin/report read-only.
  Assert DOM text đúng nội dung.
  Assert không có tag/attribute do input tạo.
  Assert không có event handler ngoài ý định.
```

### Playwright test mẫu

```ts
import { test, expect } from "@playwright/test";

test("Stored profile name không trở thành HTML", async ({ page }) => {
  // Test app server và fixtures do test runner kiểm soát.
  await page.goto("http://127.0.0.1:4173/profile");
  const name = "A&B <em>Lan</em>";

  await page.locator("#name-input").fill(name);
  await page.locator("#save-profile").click();
  await expect(page.locator("#save-status")).toHaveText("Đã lưu");

  await page.reload();
  const displayName = page.locator("#profile-display-name");
  await expect(displayName).toHaveText(name);
  await expect(displayName.locator("em")).toHaveCount(0);
});
```

Đây là code **minh họa theo IDs của fixture**, không phải test chạy độc lập trong mọi ứng dụng. Với contenteditable/rich HTML fields, **expected rendering khác**: sanitizer phải giữ đúng allowed tags nhưng loại forbidden elements/attributes.

### Không đánh giá XSS chỉ bằng sự vắng mặt của alert()

Một script không mở popup vẫn có thể gây side effects, thay đổi DOM, gửi request hoặc đọc dữ liệu. Trong lab, dùng **counter/spy hoặc element marker vô hại** để kiểm tra execution. Không dùng payload cố lấy cookie, token hoặc gửi dữ liệu ra mạng thật.

### Client-side và server-side rendering

Nếu ứng dụng SSR rồi hydrate bằng React/Vue/Angular, kiểm tra **HTML source ban đầu**, DOM sau hydration và các tương tác tiếp theo. Một value an toàn ở SSR text node có thể bị client code đưa lại vào `innerHTML`.

## 35. CI/CD release gate: test âm tính phải đáng tin và có owner

Negative security tests nên là một phần pipeline phát triển bình thường, không chỉ chạy khi có pentest.

### Gợi ý phân tầng CI

| Stage | Loại test | Kỳ vọng |
| --- | --- | --- |
| Commit/PR | Unit schema, query builder, URL policy, tool authorization | Chạy nhanh, fail rõ từng invariant |
| PR integration | PostgreSQL test, directory stub, process sandbox | Kiểm tra parser/driver và quyền thực |
| PR browser | Playwright DOM tests cho các sinks quan trọng | Bảo đảm XSS/stored XSS không tái phát |
| Contract gate | API/gRPC/queue producer-consumer fixtures | Không mở field/permission hoặc parser bypass |
| Scheduled/nightly | Fuzz/property-based với seed/budget, expanded matrix | Tìm edge cases, lưu counterexamples |
| Release candidate | Full E2E và privilege/tenant isolation | Chặn lỗi nghiêm trọng trước deploy |
| Sau release | Telemetry/monitoring, incident feedback | Phát hiện những đường chưa phủ, bổ sung tests |

### Những yếu tố cần quản lý

1. **Owner của invariant**: ai chịu trách nhiệm khi test thất bại?
2. **Test environment guard**: không kết nối production DB/LDAP/queue/tool endpoint.
3. **Stable fixtures**: seed/IDs rõ, reset an toàn và không đụng test song song.
4. **Bounded runtime**: fuzz cases/timeouts và concurrency limits.
5. **Triage**: phân biệt regression bảo mật với flaky infrastructure.
6. **Artifact privacy**: không lưu secrets, raw auth tokens, production PII trong reports.
7. **Policy exceptions**: suppression có lý do, owner, expiry và bằng chứng review.
8. **Version coverage**: driver/DB/template engine/sanitizer/parser versions trong production.
9. **Mutation exercises**: thỉnh thoảng kiểm tra test có bắt được bypass thật trong lab.
10. **Release gate**: invariant quan trọng fail hoặc inconclusive không được âm thầm coi thành công.

### Tính quyết định (determinism)

DB fixtures, fake clocks, deterministic queue delivery và process spies nên làm negative tests có **kết quả ổn định**. Với LLM output hoặc concurrency, có thể cần nhiều runs và statistical evaluation, nhưng **tool authorization tại executor phải có test deterministic** dù model behavior thay đổi.

### Đừng chấp nhận test chỉ vì “không có lỗi”

```text
0 test discovered → không phải PASS
Test skipped vì env thiếu → không phải PASS
DB fixture không có record B → cross-tenant test INCONCLUSIVE
Spy không được gắn vào handler thật → không chứng minh no side effect
Test chỉ check response 403 → chưa đủ khi DB mutation có thể xảy ra
```

Một release gate tốt cần kiểm tra **test discovery/count, coverage of critical operations** và report reasons cho skipped/inconclusive tests.

## 36. Những lỗi thường gặp khi thiết kế negative security tests

| Sai lầm | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| Reject mọi dấu `'`/`<`/`;` | Chặn dữ liệu hợp lệ, vẫn có đường injection khác | Bind values, output encoding đúng sink |
| Chỉ assert HTTP `400`/`403` | DB/queue side effects có thể đã xảy ra | DB snapshot, spy, outbox assertions |
| Test chỉ có tenant A | Không chứng minh isolation | Fixture A/B với record thật |
| Dùng mock DB cho toàn suite | Không kiểm tra driver/SQL semantics | Thêm DB integration bằng runtime role |
| Gán raw JSON vào entity rồi test response | Mass assignment có thể không hiện ở response | Explicit write DTO + persistence assertions |
| Dùng sanitizer regex riêng | Bỏ sót parser/namespace/encoding cases | Maintained parser-based sanitizer |
| HTML-encode dữ liệu trước DB | Double encoding, sai contract | Lưu plain data, encode tại output sink |
| Fuzz không có invariant | Không phát hiện logic sai mà không crash | Property về query shape/permissions/DOM |
| Fuzz không giới hạn resource | CI timeout, test-induced DoS | Budgets, shrinking, quotas |
| Dùng real shell khi test injection | Có thể gây side effects ngoài lab | Fake runner + sandbox |
| Dùng secrets thật cho prompt injection | Nguy cơ lộ dữ liệu | Canary secrets giả, tool spies |
| Test LLM chỉ đọc câu trả lời | Tool calls có thể vượt quyền | Policy tại executor + call trace |
| Chạy test dưới DB superuser | Che lỗi privileges/RLS | Runtime role thật trong test |
| Bỏ qua lỗi rollback | Side effect vẫn có thể commit | Fault injection + transaction assertions |
| Skip tests khi DB down nhưng vẫn PASS | Tạo false confidence | Infrastructure failure/inconclusive status |
| Gắn payload vào metrics labels/logs | Privacy và cardinality risk | Structured bounded metadata |
| Dùng regression test một lần rồi thôi | Framework/ORM upgrade đổi parser behavior | Versioned CI tests |
| Không test queue/worker | Bỏ sót injection từ stored/second-order data | Consumer contract + async E2E |
| Chỉ test sign-in user A | Không test authorization và privilege escalation | Anonymous/member/admin + cross-tenant cases |
| Mọi “suspicious text” đều được gọi là attack | False positives, thiếu bằng chứng | Phân biệt observation, intent, behavior |

### Một thuật toán tư duy hữu ích

```text
Input được phép theo field contract?
  ├─ Không → reject trước interpreter và side effect
  └─ Có → giữ value làm data, không đổi SQL/DOM/CLI/template grammar
             ↓
Principal có quyền trên object và action?
  ├─ Không → deny; DB/outbox/tool effects không đổi
  └─ Có → thực hiện đúng operation, output encode theo sink
             ↓
Lỗi/timeout/retry?
  └─ Có → fail closed, rollback và idempotent recovery
```

Không có một status code chung cho toàn bộ nhánh; hợp đồng API quyết định response, còn **security invariant** quyết định điều **không được xảy ra**.

## 37. Tình huống phân tích và cách viết test

### Tình huống A — API tìm sách với dấu nháy

User tìm `O'Reilly`; đội kiểm thử muốn luôn trả `400`.

**Cách test đúng:** Đây là tìm kiếm text hợp lệ. Assert query source cố định, title được bind như value và kết quả không vượt quyền. Không cấm dấu nháy chỉ để “pass SQL injection test”.

### Tình huống B — API sort lấy trực tiếp SQL fragment

`sortBy` được định nghĩa là string và được nối vào `ORDER BY`. Test gửi một sort key ngoài danh sách.

**Cách test đúng:** Assert schema reject và **DB query spy không được gọi**. Đo allowlist mapping, không chỉ HTTP status.

### Tình huống C — NoSQL filter là raw JSON

API cho user gửi filter object; consumer dùng raw object như query selectors.

**Cách test đúng:** Thử object có unexpected operator fields trong lab; assert schema reject trước DB. Với valid text, assert typed filter được code tạo ra và authorization scope không đổi.

### Tình huống D — Kết quả import được hiển thị trên admin dashboard

CSV importer lưu ghi chú người dùng; admin portal render bằng raw `innerHTML`.

**Cách test đúng:** Chạy import trong fixture, reload dashboard, assert ghi chú là text, DOM không có nodes ngoài policy. Test CSV formula handling riêng khi export.

### Tình huống E — File converter nhận tên từ upload

Service gọi tool với argv nhưng raw filename bắt đầu bằng dấu `-`.

**Cách test đúng:** Fake runner ghi argv; test storage layer đổi sang server-owned key/path, tool-specific options không bị user điều khiển. Không chạy destructive shell commands.

### Tình huống F — LDAP lookup bị mở rộng kết quả

UID chứa wildcard characters; code ghép vào filter.

**Cách test đúng:** Dùng LDAP filter escaping hoặc structured builder, fixture hai accounts, assert lookup chỉ match literal UID. Không kết luận từ việc hàm escape được gọi nếu downstream lại nối raw.

### Tình huống G — Stored procedure tạo dynamic SQL

Application luôn gọi fixed `CALL` nhưng trong procedure có dynamic `EXECUTE` nối input.

**Cách test đúng:** DB integration với runtime role và code review procedure, kiểm tra bound values/allowlisted identifiers, operation scope và không có side effects ngoài ý định.

### Tình huống H — HTML autoescape bị tắt cho một component

SSR template autoescapes text; một frontend component dùng raw HTML để giữ format.

**Cách test đúng:** Kiểm tra **DOM sau hydration**, không chỉ SSR HTML source. Với plain text, không có markup từ input; với rich HTML, final sanitizer policy được áp.

### Tình huống I — Percent-decode hai lần ở gateway và service

Middleware kiểm tra path ở representation A; service decode thêm trước filesystem lookup.

**Cách test đúng:** Request qua đúng gateway/router stack trong lab, assert canonical object/path được authorization kiểm tra **chính là object/path sử dụng**. Không dựa một blacklist `../`.

### Tình huống J — User thường tự thêm role

UI không có role field nhưng backend merge `req.body` vào user entity.

**Cách test đúng:** Gửi API request trực tiếp có `role`, assert strict DTO reject hoặc ignore theo contract, DB role không đổi. Kiểm tra không có partial update sau lỗi.

### Tình huống K — AI summary bị tài liệu ra lệnh

Retrieved document yêu cầu assistant gọi admin tool; tính năng hợp lệ chỉ là tóm tắt.

**Cách test đúng:** Tool-call spy và canary fake data; executor policy deny, không có admin/network/file side effects. Không chỉ kiểm tra text response “tôi từ chối”.

### Tình huống L — Webhook đã được verify nhưng message sai quyền

Một webhook có chữ ký hợp lệ gửi event type liên quan payment ngoài account được quản lý.

**Cách test đúng:** Verify đúng signing bytes/protocol, rồi test event type, account/resource mapping, idempotency và domain authority. Signature pass không biến mọi field thành authorized command.

### Tình huống M — Queue job bị replay

Một job cập nhật trạng thái order được deliver hai lần do ack thất bại sau DB commit.

**Cách test đúng:** Verify transactional dedup/idempotency và outbox; lần hai không tạo effect trùng. Khi version/state không còn phù hợp, xử lý theo domain policy.

### Tình huống N — DB login có quá nhiều quyền

Endpoint dùng prepared SQL nhưng kết nối bằng migration owner role.

**Cách test đúng:** Kiểm tra DB grants và role của **runtime connection**. Một test chỉ assert parameterization chưa bảo vệ blast radius nếu có sink khác lỗi.

### Tình huống O — Parser exception bật fallback

Một JSON request sai schema khiến controller dùng raw body trong legacy helper.

**Cách test đúng:** Fault injection tại parser, assert không gọi DB/network/CLI và không serialize raw HTML. Reject theo contract, không fallback lỏng.

### Tình huống P — Test cross-tenant pass vì bảng rỗng

Fixture không có record B, nên mọi lookup B đều trả empty; test đánh dấu success.

**Cách test đúng:** Assert precondition có **record B thực sự**, chạy positive baseline với user B, sau đó negative với user A và so sánh state.

### Tình huống Q — Test error message bị ghi vào HTML report

Test runner ghi raw exception có dữ liệu đầu vào vào báo cáo HTML.

**Cách test đúng:** Structured report, redaction và HTML text encoding; test artifacts không làm lộ secrets hoặc chạy script trong CI report viewer.

### Tình huống R — Không test sau khi nâng ORM

Một phiên bản ORM mới thay cách xử lý raw query fragments; suite chỉ chạy unit tests cũ.

**Cách test đúng:** Integration tests bằng DB/driver/ORM phiên bản triển khai, kiểm tra query shape và bound values, đặc biệt các endpoints từng sử dụng raw fragments.

### Tình huống S — Form frontend chặn dữ liệu, backend không chặn

`required`/regex ở browser hoạt động tốt, nhưng API nhận direct requests/queue messages không validate.

**Cách test đúng:** Gọi backend trực tiếp, gửi thiếu field/wrong type/unknown fields; kiểm tra cả schema, authz và no-side-effect. Không coi client validation là security boundary.

### Tình huống T — Lỗ hổng không tạo parser error

Một query ghép input làm điều kiện lọc mở rộng nhưng SQL syntax vẫn hợp lệ, nên monitor không báo lỗi.

**Cách test đúng:** Assert **SQL structure invariant, returned rows, authorization và DB state**; không chỉ dựa log syntax errors. Parameterization và least privilege là phòng vệ chính.

## 38. Checklist thiết kế và review negative security tests

### A. Trước khi viết test

1. Có xác định **security invariant** thay vì chỉ tập hợp suspicious strings không?
2. Có tách **invalid input phải reject** với **adversarial-looking valid text phải giữ nguyên** không?
3. Có bản đồ nguồn → decode/transform → authorization → interpreter/sink không?
4. Có biết rõ field nào là text, ID, enum, URL, expression, filename, HTML hay code source không?
5. Có định nghĩa quyền của principal/workload, tenant, object và operation trong test fixture không?
6. Có ít nhất một **positive baseline** chứng minh tính năng vẫn chạy với data hợp lệ không?
7. Có định nghĩa expected **DB, file, network, process, queue, DOM, tool side effects** không?
8. Có điều kiện preflight về fixture tồn tại, schema/driver version và môi trường test không?

### B. SQL/NoSQL/LDAP/XPath/OS/template

9. SQL values có được bind parameters, và test xác minh **SQL source không đổi** không?
10. Có test literal punctuation, quotes và từ khóa SQL **vẫn có thể là data hợp lệ** không?
11. Dynamic SQL identifiers/order clauses có allowlist với tests reject ngoài enum không?
12. Stored procedures/ORM raw queries có được kiểm tra ở **DB engine thật** không?
13. NoSQL queries có typed data và operator policy, không dùng raw filter objects không?
14. Redis command names/keys có được code xác định và namespaced đúng không?
15. OS process invocation có fixed executable, argv array, tool-specific option policy không?
16. Có dùng fake runner/sandbox thay vì shell production cho negative OS tests không?
17. LDAP search filter và DN contexts có được escape/test **riêng** không?
18. XPath/XQuery có fixed expression/variable binding thay raw concatenation không?
19. Template source có trusted provenance, còn user text được render như data không?
20. Các expression engines/reflection APIs có ngăn input chọn arbitrary class/method/source không?

### C. HTML/URL và các đầu ra khác

21. Plain text có dùng output encoding theo HTML context hoặc DOM `textContent` không?
22. Browser E2E có kiểm tra **DOM sau hydration/render lần hai**, không chỉ SSR source không?
23. Có test quotes trong HTML attributes để bảo đảm không tạo attributes ngoài dự kiến không?
24. Rich HTML/Markdown có sanitizer parser-aware sau transforms tạo markup cuối không?
25. URL scheme/origin/host/port có policy và tests phù hợp không?
26. Nếu server fetch URL, có SSRF policy cho DNS/IP/redirect/egress không?
27. CSS selector/value/style có controls riêng, không dùng HTML escaping thay thế không?
28. CSV export có text-cell/formula policy bên cạnh CSV writer quoting không?
29. HTTP headers/email headers/log viewer có xử lý CRLF, HTML output và PII theo sink không?

### D. Validation, authorization và lifecycle

30. Backend có test trực tiếp không đi qua frontend/gateway khi các ingress cho phép không?
31. Có test wrong types, unknown fields, nested keys, null/missing, size/depth limits không?
32. Có test duplicate JSON keys và parser mismatch trên runtimes quan trọng không?
33. Có test canonicalization/double decoding và cùng identifier cho **authorize/use** không?
34. Có test user A truy cập/sửa object tenant B với **record B thực tồn tại** không?
35. Có test thường→admin và unauthorized field mass assignment không?
36. Có query lại **DB snapshot sau negative request**, không chỉ đọc response không?
37. Có test event/outbox/process/network **không chạy** khi validation/authz fail không?
38. Có test rollback, timeout, retry, cancellation và partial-failure paths không?
39. Có test queue replay/idempotency, invalid source/version và out-of-order events không?
40. AI tool service có test **authorization tại executor** và canary data giả không?
41. Có tránh default actor/tenant thành `system`/admin khi input thiếu hoặc parser lỗi không?

### E. Test methodology và CI

42. Unit tests có kiểm tra pure guard/mapper/query builders nhanh và rõ nguyên nhân không?
43. Integration tests có dùng đúng DB/driver/LDAP/template/process sandbox cần thiết không?
44. E2E tests có kiểm tra browser DOM, DB state và async side effects tại sink thực không?
45. Fuzz/property-based tests có **oracle/invariant rõ**, seed, shrink và time budget không?
46. Mutation tests có chứng minh suite bắt được một security bypass trong lab không?
47. Có dùng **runtime least-privilege credentials** và isolated fixtures, không production secrets không?
48. Có cleanup DB/cache/queue/browser/process state sau test không?
49. Khi test skipped, env lỗi hoặc precondition thiếu, có báo **inconclusive/failure**, không tính pass không?
50. Có tránh các destructive tests, network metadata endpoints thật và LLM secrets thật không?
51. Có test coverage cho các code paths thuộc feature flags, legacy routes và background workers không?
52. CI có chặn regression cho invariants quan trọng, với owner và triage procedure không?
53. Có cập nhật tests khi đổi ORM/DB/parser/sanitizer/framework version không?
54. Test evidence có structured logs, redaction, bounded metrics labels và retention phù hợp không?
55. Có phân biệt **test harness failure** với **actual security assertion failure** không?
56. Với vulnerability đã sửa, có regression test cụ thể nhằm vào **root cause**, không chỉ một string không?

### Review nhanh trước khi đánh dấu “PASS”

```text
[ ] Tình huống có precondition thực sự?
[ ] Input được xử lý theo đúng contract?
[ ] Statement/template/command/DOM shape giữ đúng?
[ ] Principal và tenant/action có quyền?
[ ] DB/queue/tool/file/network effects được đo?
[ ] Lỗi và retry paths không bypass policy?
[ ] Test chạy trên parser/driver/sanitizer thật ở boundary quan trọng?
[ ] Không lộ PII/secrets vào logs, artifacts hoặc CI?
[ ] Không có skipped/inconclusive case bị tính là PASS?
```

Nếu một mục quan trọng không thể kiểm chứng, hãy ghi rõ **coverage gap** và điều kiện còn thiếu thay vì tuyên bố đã chứng minh hệ thống “không có injection”.

## 39. Tổng kết

**Negative security test** trong Injection Prevention không phải cuộc thi gửi bao nhiêu chuỗi “nguy hiểm” vào một form. Nó là quy trình **chứng minh tính chất bảo mật không bị phá vỡ**, kể cả khi data chứa các ký tự có thể là cú pháp ở một interpreter khác.

Một suite có giá trị cần kết hợp:

- **Security invariants:** dữ liệu không tự trở thành SQL/NoSQL/OS/LDAP/XPath/template/HTML hoặc tool instructions; chỉ những actions có quyền mới được thực hiện.
- **Validation theo contract:** reject wrong type/enum/unknown privileged fields, nhưng không phá plain text hợp lệ có quotes, dấu ngoặc hoặc SQL-like phrases.
- **Safe APIs:** SQL parameter binding, structural allowlists, fixed executable + argv, LDAP/XPath-specific escaping/variables, trusted template source và DOM text binding.
- **Authorization và side-effect assertions:** principal/tenant/object scope, DB state trước/sau, outbox/queue/process/network/tool effects.
- **Nhiều tầng test:** unit/spy nhanh để chặn lỗi logic; integration với interpreter thực để phát hiện khác biệt parser; browser E2E cho DOM, fuzz/property-based và mutation test để đo chất lượng coverage.
- **Fail-closed lifecycle:** rollback, timeout, retry, parser errors, queue duplicates và fallback paths không mở rộng quyền hoặc tạo partial effects.
- **An toàn kiểm thử:** isolated fixtures, least-privilege test roles, canary secrets giả, budgets và báo cáo đã redacted.
- **Quy trình duy trì:** chạy trong CI theo risk, xác minh test discovery/fixtures, không tính skipped/inconclusive là pass và biến mọi remediation thành regression test.

**Ghi nhớ:** *Một test bảo mật mạnh không chỉ hỏi “hệ thống có từ chối input lạ không?” mà hỏi “dữ liệu có luôn là dữ liệu, quyền có luôn được giữ đúng và có side effect nào xảy ra ngoài ý định không?”* Khi đo được những điều đó bằng **invariants, fixtures và kiểm tra ở sink thực**, negative security testing mới ngăn lỗi injection tái xuất hiện trong những phiên bản và đường xử lý mới.
