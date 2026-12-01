# Integration query test

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **integration query test** là kiểm thử đường đi thực từ repository/query builder qua **driver/ORM → database/search engine → kết quả hoặc lỗi**, thay vì chỉ kiểm một chuỗi SQL được tạo ra bằng mock.
- Thiết kế test chứng minh **dữ liệu không tin cậy vẫn là giá trị dữ liệu** khi chạy query; dấu nháy, dấu phân cách, ký tự Unicode, khoảng trắng, toán tử hoặc JSON object không được tự trở thành cú pháp thực thi.
- Kiểm thử **parameter binding**, mapping danh sách/sort/filter/identifiers, **NoSQL operator allowlist**, SQL transactions, stored procedures, ORM raw queries và đường đi qua API/GraphQL.
- Kiểm tra **authorization trong query** với tenant, owner, ACL, field projection, action, nested relation, bulk update/delete, cursor pagination và cache.
- Xây fixture cô lập, test database có version/schema gần production, role hạn quyền, thiết lập/rollback transaction và kiểm chứng **trạng thái database sau negative tests**.
- Phân biệt **unit, integration, end-to-end (E2E), property-based, fuzzing** và biết mỗi loại phát hiện điều gì cũng như giới hạn của nó.
- Đo **semantic correctness** (đúng rows, đúng fields, đúng side effects) bên cạnh **security invariants** (không lộ data, không cho query syntax thay đổi, không ghi ngoài scope).
- Thiết kế regression tests cho query failures, SQLSTATE, timeout, serialization/deadlock và public error mapping mà không cố khai thác hệ thống production.
- Tổ chức test suite trong CI với dữ liệu giả, tài nguyên có giới hạn, cleanup, logging không lộ secrets và test matrices đủ bối cảnh.

Bài thuộc chương **Testing**, trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh/truy vấn/cú pháp: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; cách phòng vệ gồm tham số hóa, contextual output encoding, kiểm thử và bảo vệ theo từng sink. Bài này tập trung **kiểm thử tích hợp truy vấn ở backend**, đồng thời chỉ rõ việc một query an toàn trước injection **không tự chứng minh authorization hoặc output handling an toàn**. `SPECIAL_NOTE` của bài được truyền rỗng.

## 1. Tình huống mở đầu: câu SQL trông đúng nhưng test gì?

Một API nhận:

~~~http
GET /api/orders?orderId=o_105&sort=NEWEST
Authorization: Bearer [token-gia]
~~~

Repository có thể gọi:

~~~js
const result = await db.query(
  `SELECT id, tenant_id, owner_id, total_cents
     FROM orders
    WHERE id = $1 AND tenant_id = $2 AND owner_id = $3
    ORDER BY created_at DESC`,
  [orderId, principal.tenantId, principal.userId]
);
~~~

Một unit test dùng fake driver có thể xác nhận câu SQL chứa `$1`, `$2`, `$3` và mảng parameters đúng thứ tự. Nhưng unit test đó **chưa chứng minh**:

- Driver thực bind và xử lý các giá trị theo kiểu dữ liệu mong muốn.
- Database schema/index/collation khiến query trả đúng record.
- Tenant/owner scoping thực sự loại bỏ row ngoài quyền.
- `ORDER BY` trong các code paths khác không lấy raw input.
- `NULL`, Unicode, escaped strings và invalid IDs xử lý đúng.
- Ghi dữ liệu/rollback khi mutation thất bại có đúng không.
- Error từ database có bị trả nguyên vẹn lên HTTP/GraphQL không.

**Integration query test** khớp các mảnh này bằng cách chạy một phần hệ thống thật với **database thử nghiệm cô lập**.

## 2. Định nghĩa và phạm vi

Integration query test là bài kiểm thử thực hiện **câu truy vấn qua những thành phần thật có ý nghĩa đối với kết quả**: repository, query builder/ORM, driver, connection, database engine, schema, constraints, indexes hoặc transaction manager.

Một ranh giới thường thấy:

~~~mermaid
flowchart LR
  T["Test runner"] --> C["Repository / service"]
  C --> Q["Query builder hoặc ORM"]
  Q --> D["Driver/connection pool"]
  D --> DB["Database test thật"]
  DB --> R["Rows / affected count / SQLSTATE"]
  R --> A["Assertions: rows + scope + state + error"]
~~~

Có thể còn thêm authentication context, cache hoặc API serializer nếu bài test cố ý mở rộng scope. Mỗi test phải ghi rõ **lớp thật và lớp giả**.

Integration query test **không bắt buộc** chạy qua giao diện trình duyệt. Nếu muốn chứng minh HTTP body và headers an toàn, cần integration ở API boundary hoặc E2E khác.

## 3. So sánh unit, integration và E2E

| Cấp test | Thành phần thật | Phát hiện tốt | Giới hạn |
| --- | --- | --- | --- |
| Unit query-builder | Hàm dựng SQL/filters | Placeholder, allowlist, type guards | Không kiểm DB engine/driver |
| Repository integration | Repo + driver + DB thật | Bind semantics, scopes, constraints, transactions | Có thể chưa qua auth/HTTP |
| Service integration | Service + repo + DB | Authz/business flow, mutation state | Có thể mock identity/cache |
| API integration | Routing/auth/serialization + DB | Actual HTTP errors/status/headers | Có thể chưa qua gateway |
| E2E/deployment | Gateway + API + DB + UI/client | Cross-layer, proxy/cache/rendering | Chậm, khó cô lập root cause |
| SAST/static review | Source code | Phát hiện risky concatenation | Không xác nhận runtime behavior |
| Dynamic/fuzz tests | Inputs có nhiều dạng | Bắt edge cases và parser differences | Không bảo đảm exhaustive coverage |

**Không thay toàn bộ integration tests bằng mocks**, cũng không ép mọi edge case chạy qua E2E. Dùng nhiều cấp test để vừa chạy nhanh vừa có bằng chứng thực tại query boundary.

## 4. Hai bất biến cần kiểm: injection và authorization

**Bất biến A — data không đổi thành syntax.** Với cùng một query template, thay đổi giá trị dữ liệu không được biến nó thành SQL keyword, operator, identifier, statement mới hoặc NoSQL operator ngoài ý định.

**Bất biến B — chỉ chạm đúng scope.** Dù query được bind chuẩn, caller cũng không được đọc/ghi ngoài tenant, owner, role hoặc action được cấp.

Ví dụ câu query này không có interpolation nguy hiểm vào SQL value:

~~~sql
SELECT id, total_cents FROM orders WHERE id = $1;
~~~

Nhưng nó vẫn có thể gây **BOLA/IDOR** khi `id` thuộc tenant khác.

Một truy vấn tốt hơn trong mô hình người dùng chỉ được xem đơn của mình:

~~~sql
SELECT id, total_cents
FROM orders
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3;
~~~

Trong integration tests, cần cả **positive case** (owner đọc được) và **negative case** (cùng tenant/khác owner, khác tenant đều không đọc được).

## 5. Thiết lập test environment đúng

Một môi trường integration query test nên có:

- **Database riêng**, không trỏ vào production hoặc shared development database.
- Cùng DB vendor và version tương thích production, nếu test nhằm phát hiện SQL dialect, RLS, indexing và transaction behavior.
- Schema được tạo từ migrations/DDL đã biết; **không suy kết quả qua mock memory database** nếu production chạy engine khác.
- Connection role có grants gần production; test quyền DB role khác với migration/admin role.
- Seed data giả với tenant A/B, user A1/A2/B1, records authorized/unauthorized, null/empty/extreme cases.
- Transaction/fixture cleanup có thể lặp lại; không test phụ thuộc thứ tự.
- Secrets của test environment riêng, tối thiểu hóa quyền; không dùng dữ liệu khách hàng thật.
- Timeout, connection limits và resource budgets cho test runner.
- Logs không tự dump raw SQL params/PII khi một negative assertion thất bại.

Không dùng endpoint production như môi trường “thử SQL injection”. Bài hướng dẫn **kiểm chứng trên hệ thống được phép** bằng fixture có kiểm soát.

## 6. Ranh giới giữa fixture schema và schema production

Một test suite có thể pass trên SQLite in-memory nhưng fail trên PostgreSQL vì:

- Placeholder syntax khác (`?`, `$1`, `%s`).
- Collation/case sensitivity, Unicode comparison khác.
- JSON/array operators và type casting khác.
- Transactions, isolation, sequences, locks khác.
- `RETURNING`, `ON CONFLICT`, RLS, extensions, time zones khác.
- Foreign keys và SQL constraint semantics không tương đồng.

Nếu production dùng PostgreSQL, **integration suite quan trọng nên dùng PostgreSQL**. SQLite test vẫn có ích cho local speed khi sự khác biệt không ảnh hưởng test, nhưng không đủ để xác minh những controls đặc thù của PostgreSQL.

Ưu tiên quản lý schema test bằng chính migrations của application hoặc một fixture schema tối thiểu phản ánh đúng queries được kiểm. Không thay tên cột/constraint tùy tiện khiến test pass trên schema khác thiết kế thật.

## 7. Mô hình dữ liệu fixture cho multi-tenant query test

Giả sử một dịch vụ đặt hàng:

~~~sql
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    status TEXT NOT NULL,
    note TEXT NOT NULL,
    total_cents BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Dữ liệu seed **giả**, trong database test riêng:

~~~sql
INSERT INTO orders
  (id, tenant_id, owner_id, status, note, total_cents)
VALUES
  ('o_A1', 'tenant_A', 'user_A1', 'DRAFT', 'Áo & sách', 10000),
  ('o_A2', 'tenant_A', 'user_A2', 'PAID', 'Đơn khác owner', 20000),
  ('o_B1', 'tenant_B', 'user_B1', 'DRAFT', 'Khác tenant', 30000);
~~~

Fixture này tạo tối thiểu ba trường hợp phân quyền:

| Principal | Resource | Kỳ vọng theo mô hình chỉ-owner |
| --- | --- | --- |
| `user_A1` ở `tenant_A` | `o_A1` | Có thể đọc |
| `user_A1` ở `tenant_A` | `o_A2` | Không được đọc nếu không có share/role |
| `user_A1` ở `tenant_A` | `o_B1` | Không được đọc |
| `user_B1` ở `tenant_B` | `o_B1` | Có thể đọc |

Phân quyền của sản phẩm khác có thể cho mọi member trong tenant xem đơn; khi đó thay kỳ vọng theo **policy có thật**. Quan trọng là test cả **quyền theo tenant** và **quyền theo owner/ACL**, không suy rằng đã đăng nhập là được xem mọi row.

## 8. Test isolation: đừng để fixture từ test này ảnh hưởng test khác

Các chiến lược phổ biến:

1. **Database/schema được tạo mới cho mỗi test run**, hủy sau run.
2. **Transaction per test rồi rollback** khi test không tự quản lý transaction và các thành phần dùng chung connection.
3. Seed fixture với ID run-specific và xóa có phạm vi; tránh `DELETE`/`TRUNCATE` vào database không được xác minh là test.
4. Sử dụng test containers hoặc CI services cho cùng DB vendor/version.
5. Với integration cần commit, dùng DB/schema ephemeral riêng và reset bằng migrations/fixture.

**Không giả định `ROLLBACK` bên ngoài sẽ xóa tác động của mọi query**: nếu ứng dụng dùng pool connections khác, tự commit, gửi queue events hoặc gọi service ngoài, transaction của test có thể không kiểm soát side effects đó.

Với parallel tests, dùng database/schema namespace riêng, keys unique hoặc có cơ chế cô lập transaction; không để hai tests sửa cùng fixture row rồi tạo flaky test.

## 9. Đặt một connection/query API thực sự vào test

Ví dụ Node.js với PostgreSQL `pg`:

~~~js
const {Pool} = require("pg");

const testUrl = process.env.TEST_DATABASE_URL;
if (!testUrl || process.env.ALLOW_QUERY_TEST_DB !== "yes") {
  throw new Error(
    "Cần TEST_DATABASE_URL và ALLOW_QUERY_TEST_DB=yes"
  );
}

const pool = new Pool({
  connectionString: testUrl,
  max: 4,
  connectionTimeoutMillis: 3000,
  idleTimeoutMillis: 5000
});
~~~

Đây chỉ là **điều kiện xác nhận ý định**; trong CI thật, cần provision một database isolated, credential hạn quyền, kiểm environment target theo tổ chức và có guard chống trỏ nhầm production. Không suy rằng một chuỗi kết nối có chữ “test” chắc chắn là an toàn.

Đối với transaction test phải dùng **cùng `PoolClient`**:

~~~js
const client = await pool.connect();

try {
  await client.query("BEGIN");
  const rows = await client.query(
    "SELECT id FROM orders WHERE tenant_id = $1",
    ["tenant_A"]
  );
  // Assert rows ở đây.
  await client.query("ROLLBACK");
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
~~~

Không dùng `pool.query()` cho một statement nằm giữa `BEGIN` và `ROLLBACK` của `client` vì pool có thể chọn connection khác.

## 10. Repository query minh họa: bound values + scope

Repository test target:

~~~js
async function findVisibleOrder(client, principal, orderId) {
  if (!principal || !principal.tenantId || !principal.userId) {
    throw new Error("Authentication context missing");
  }

  const result = await client.query(
    `SELECT id, status, note, total_cents
       FROM orders
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3`,
    [orderId, principal.tenantId, principal.userId]
  );

  return result.rows[0] ?? null;
}
~~~

Điểm cần kiểm:

- `orderId` từ caller chỉ vào `$1`.
- Tenant/owner được lấy từ trusted authentication context.
- Không có raw interpolation cho ID, tenant hay owner.
- Projection chỉ trả fields cho phép; không dùng `SELECT *` theo thói quen.
- Query chạy qua driver thực; database trả một hoặc không row.
- Không coi việc ID có format hợp lệ là quyền truy cập.

Test vẫn cần một lớp riêng kiểm `principal` thật sự được lấy từ middleware/auth provider, thay vì client tự gửi `ownerId` làm authority.

## 11. Test an toàn cho dấu nháy và các ký tự đặc biệt

Một mục tiêu integration quan trọng: input có dấu nháy hoặc ký tự được SQL parser dùng làm delimiter **không được thay cấu trúc query**.

Dữ liệu thử:

~~~text
o_A1
O'Reilly
a"b
value -- note
value; extra
Áo <Test> & Friends
chuỗi có dấu gạch dưới _ và dấu phần trăm %
~~~

Đây là **các giá trị dữ liệu giả**, không phải lời mời khai thác một hệ thống đang chạy. Nếu query dùng equality với `id`, các giá trị khác fixture ID phải trả `null` mà không gây lỗi cú pháp hoặc trả row sai.

Ví dụ:

~~~js
const principalA = {
  tenantId: "tenant_A",
  userId: "user_A1"
};

for (const candidate of [
  "O'Reilly",
  'a"b',
  "value -- note",
  "value; extra",
  "Áo <Test> & Friends"
]) {
  const row = await findVisibleOrder(client, principalA, candidate);
  assert.equal(row, null);
}
~~~

Một test như vậy **không chứng minh mọi injection payload bị chặn**. Nó cung cấp regression evidence cho cách data đi qua driver và bắt một số lỗi interpolation phổ biến.

## 12. Test positive/negative scope phải kiểm cùng một dữ liệu

Một ví dụ với `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("principal chỉ đọc order thuộc đúng scope", async () => {
  const client = await pool.connect();
  try {
    const a = {tenantId: "tenant_A", userId: "user_A1"};

    const own = await findVisibleOrder(client, a, "o_A1");
    assert.equal(own.id, "o_A1");
    assert.equal(own.note, "Áo & sách");

    const otherOwner = await findVisibleOrder(client, a, "o_A2");
    assert.equal(otherOwner, null);

    const otherTenant = await findVisibleOrder(client, a, "o_B1");
    assert.equal(otherTenant, null);
  } finally {
    client.release();
  }
});
~~~

Điều kiện cho ví dụ:

- Table/seed fixture từ mục 7 đã được tạo trên **DB test cô lập**.
- `pool` và `findVisibleOrder` là các thành phần của cùng test project.
- Tránh chạy song song các tests đang mutate cùng rows mà chưa có isolation.
- Nếu production có RLS hoặc RBAC phức tạp, thử đúng role/DB credentials/policy; fixture `principal` này không thay authentication integration test.

Một **negative test** phải chứng minh **zero unauthorized rows**, không chỉ rằng code phát hiện chuỗi “invalid”.

## 13. Không chỉ kiểm row count: kiểm projection và dữ liệu

Nếu SQL trả `SELECT * FROM orders` nhưng API chỉ được công khai `id`, `status`, `note`, `total_cents`, test nên kiểm không có fields như `internal_note`, `risk_score`, `payment_token`.

Ví dụ:

~~~js
const row = await findVisibleOrder(
  client,
  {tenantId: "tenant_A", userId: "user_A1"},
  "o_A1"
);

assert.deepEqual(
  Object.keys(row).sort(),
  ["id", "note", "status", "total_cents"].sort()
);
~~~

Một query có thể trả đúng row nhưng sai **field-level authorization**. Với quyền xem khác nhau theo role, hãy kiểm projection hoặc response DTO ở lớp phù hợp.

Cũng nên kiểm:

- Dữ liệu trả về đúng kiểu (`total_cents` có thể được driver trả thành string cho `BIGINT` tùy config).
- Không làm mất Unicode/whitespace hợp lệ.
- Không leak raw `tenant_id`/`owner_id` nếu API contract không cần.
- Aggregates/counts được scope cùng principal; không suy chúng an toàn vì không trả raw row.

## 14. UPDATE: negative test phải xác nhận database không bị thay đổi

Một lệnh `UPDATE` đã bind giá trị nhưng chỉ lọc `id` có thể sửa row ngoài quyền. Ví dụ mô hình người dùng chỉ được sửa ghi chú của **đơn DRAFT do mình sở hữu**:

~~~js
async function updateOwnDraftNote(
  client, principal, orderId, newNote
) {
  const result = await client.query(
    `UPDATE orders
        SET note = $1
      WHERE id = $2
        AND tenant_id = $3
        AND owner_id = $4
        AND status = 'DRAFT'
    RETURNING id, note`,
    [
      newNote,
      orderId,
      principal.tenantId,
      principal.userId
    ]
  );

  return result.rows[0] ?? null;
}
~~~

Test **không chỉ** `assert.equal(response.status, 403)`. Hãy đọc lại dữ liệu sau mutation để biết dữ liệu ngoài quyền còn nguyên:

~~~js
const a = {tenantId: "tenant_A", userId: "user_A1"};

const before = await client.query(
  "SELECT note FROM orders WHERE id = $1",
  ["o_B1"]
);

const result = await updateOwnDraftNote(
  client, a, "o_B1", "Ghi chú giả không được lưu"
);

const after = await client.query(
  "SELECT note FROM orders WHERE id = $1",
  ["o_B1"]
);

assert.equal(result, null);
assert.equal(
  after.rows[0].note,
  before.rows[0].note
);
~~~

Câu `SELECT` kiểm chứng fixture được test harness thực hiện trong **test database có quyền phù hợp**; không nên đưa nó thành một API cho user. Đối với integration test có RLS, việc đọc row ngoài tenant cần dùng một **test fixture/admin inspection connection riêng**, phân tách khỏi runtime role.

## 15. Transaction-per-test để rollback thay đổi

Nếu test muốn kiểm mutation thực nhưng không để lại dữ liệu:

~~~js
test("update đúng owner, sai tenant không chạm row", async () => {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");

    const a = {tenantId: "tenant_A", userId: "user_A1"};

    const updated = await updateOwnDraftNote(
      client, a, "o_A1", "Note thử nghiệm"
    );
    assert.equal(updated.note, "Note thử nghiệm");

    const denied = await updateOwnDraftNote(
      client, a, "o_B1", "Không được ghi"
    );
    assert.equal(denied, null);

    const checked = await client.query(
      "SELECT note FROM orders WHERE id = $1",
      ["o_B1"]
    );
    assert.equal(checked.rows[0].note, "Khác tenant");
  } finally {
    try {
      await client.query("ROLLBACK");
    } finally {
      client.release();
    }
  }
});
~~~

Cấu trúc này chỉ cô lập mutation dùng **cùng client/transaction**. Nếu repository tự lấy `pool.query`, mở transaction mới hoặc gửi message/HTTP call, rollback của test không đảo mọi side effect. Trong suite thật có thể tạo database/schema ephemeral và reset ngoài transaction cho những luồng như vậy.

Nếu statement phát sinh SQL error, transaction có thể ở trạng thái aborted; cần rollback trước khi chạy câu query khác. Có thể thêm timeout và cleanup theo test runner để tránh giữ locks.

## 16. DELETE và bulk mutations

Đối với DELETE:

~~~sql
DELETE FROM orders
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'DRAFT'
RETURNING id;
~~~

Integration test cần xác nhận:

- Xóa record đúng quyền và đúng trạng thái → `RETURNING` đúng một ID.
- ID thuộc cùng tenant nhưng owner khác → zero rows.
- ID thuộc tenant khác → zero rows.
- ID ở trạng thái không cho phép xóa → zero rows.
- Sau một request bị từ chối, row và các quan hệ/side effects còn nguyên.

Bulk API thường nhận `ids`:

~~~json
{
  "ids": ["o_A1", "o_A2", "o_B1"]
}
~~~

Nếu code bind array IDs nhưng quên tenant/owner scope, nhiều rows ngoài quyền vẫn bị sửa/xóa. Hãy test trộn **authorized + unauthorized IDs trong một lần gọi**.

Cần xác định business contract là:

- **All-or-nothing:** yêu cầu thất bại và transaction rollback nếu bất kỳ ID nào không được phép.
- **Partial success:** chỉ xử lý IDs có quyền, trả danh sách/đếm phù hợp privacy policy.

Nếu all-or-nothing, đếm số rows hoặc check quyền trước mutation phải ở **cùng transaction** khi có concurrency; không xác minh trước rồi thao tác trên scope rộng.

## 17. Insert: tenant/owner của record mới phải đến từ server

Một `INSERT` có parameter binding vẫn có thể sai bảo mật nếu client được quyền đặt `tenantId`/`ownerId` bất kỳ.

Test hai requests:

~~~json
{
  "title": "Báo cáo A",
  "tenantId": "tenant_B",
  "ownerId": "user_B1"
}
~~~

Và một request không có hai trường đó.

Các assertions cần có:

1. Dù client gửi tenant/owner tự khai, repository không sử dụng chúng làm authority.
2. Record mới được gán tenant và owner từ **trusted principal** hoặc policy đã kiểm.
3. Server-managed fields như `approvedBy`, `isAdmin`, `status` không bị ghi từ arbitrary object spread.
4. Không dùng `INSERT INTO ... VALUES ($1, $2)` với `$1/$2` lấy thẳng từ raw body cho các authority fields.
5. Row được tạo có đủ integrity constraints và không lộ sensitive columns trong `RETURNING`.

Nếu API chủ động hỗ trợ tạo thay người khác, test riêng permission của action đó; không vô tình cho phép mọi user “impersonate” bằng một JSON field hợp lệ.

## 18. Dynamic ORDER BY: test cú pháp được kiểm soát

`$1` có thể bind **value**, nhưng không thể thay toàn bộ SQL keyword hoặc identifier. Một lựa chọn sort phải đi qua registry:

~~~js
const SORT_SQL = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  TOTAL_ASC: "total_cents ASC, id ASC",
  TOTAL_DESC: "total_cents DESC, id DESC"
});

function orderByClause(key) {
  if (!Object.hasOwn(SORT_SQL, key)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[key];
}

async function listVisibleOrders(client, principal, sortKey, limit) {
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100) {
    throw new Error("Invalid limit");
  }

  const sql =
    `SELECT id, status, total_cents
       FROM orders
      WHERE tenant_id = $1 AND owner_id = $2
      ORDER BY ${orderByClause(sortKey)}
      LIMIT $3`;

  const {rows} = await client.query(sql, [
    principal.tenantId, principal.userId, limit
  ]);
  return rows;
}
~~~

**Chỉ** SQL fragments do code viết nằm trong interpolation. Test cả expected sort result với database thật và negative inputs:

~~~js
for (const sort of [
  "",
  "created_at",
  "NEWEST DESC",
  "UNKNOWN",
  null,
  {}
]) {
  await assert.rejects(() =>
    listVisibleOrders(client, principalA, sort, 10)
  );
}
~~~

Không dùng `orderByClause()` để chọn arbitrary field từ client. Nếu hệ thống có sorting trên sensitive fields, còn phải kiểm **quyền sort/filter** chứ không chỉ SQL structure.

## 19. SQL LIKE: bind values chưa chắc literal search

Một điểm dễ bỏ sót: trong SQL `LIKE`/`ILIKE`, hai ký tự `%` và `_` là wildcard **trong pattern**, dù pattern được bind an toàn.

Ví dụ:

~~~sql
SELECT id FROM products
WHERE tenant_id = $1 AND title ILIKE $2;
~~~

Nếu API có nghĩa “tìm nguyên văn ký tự `%`” nhưng truyền `$2 = '%'`, kết quả có thể khớp rất nhiều rows. Đây là **semantic filtering issue**, không phải SQL injection.

Test phải phân biệt:

- Search mode là **substring/pattern search** được thiết kế, có escaping/limits.
- Search mode là **literal substring**, cần escape wildcard của SQL dialect hoặc dùng API phù hợp.
- Giá trị `%`, `_`, dấu `\`, Unicode và empty string tạo kết quả như contract.
- Tenant scope vẫn được áp khi pattern có wildcard.
- Limit/pagination và query cost không bị client điều khiển ngoài giới hạn.

Hãy viết test fixture có titles `100% cotton`, `a_b` và `axb`, rồi khẳng định literal/pattern behavior theo business requirement thay vì suy rằng parameter binding giải quyết mọi vấn đề của search.

## 20. Pagination, cursor, OFFSET và thứ tự ổn định

Một integration suite cần kiểm:

- Sort có **tie-breaker duy nhất** (`id`) để pagination deterministic.
- `LIMIT` và `OFFSET` được parse thành typed integers, bounded.
- Cursor chứa tenant/owner/resource scope theo policy hoặc được xác minh/không tin raw.
- Cùng dữ liệu, lật trang không lộ record từ tenant khác.
- Không xuất total counts/aggregates từ rows ngoài scope.
- Concurrent insert/delete có thể làm pagination thay đổi; dùng keyset pagination/snapshot nếu requirement cần độ ổn định.

Ví dụ SQL keyset theo thứ tự `created_at DESC, id DESC`:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
  AND owner_id = $2
  AND (
    created_at < $3
    OR (created_at = $3 AND id < $4)
  )
ORDER BY created_at DESC, id DESC
LIMIT $5;
~~~

Cursor values vẫn là bound data. Nếu muốn page đầu không có cursor, dùng query branch có cấu trúc tĩnh riêng thay vì tạo SQL bằng phép nối raw. Test keyset với nhiều rows cùng timestamp và ID khác nhau.

## 21. Cột, schema và table names động

Có những sản phẩm cho chọn một trong nhiều views:

~~~text
VIEW_ORDERS
VIEW_SUMMARY
~~~

Không đưa raw `viewName` thành `FROM ${viewName}`. Một adapter chỉ map enum sang **literal identifiers do developer viết**:

~~~js
const VIEW_SQL = Object.freeze({
  ORDERS: "orders",
  // Các view khác phải được duyệt quyền và schema.
});

function trustedViewIdentifier(viewCode) {
  if (!Object.hasOwn(VIEW_SQL, viewCode)) {
    throw new Error("Unsupported view");
  }
  return VIEW_SQL[viewCode];
}
~~~

Test:

- Tất cả codes được phép chọn đúng table/view.
- Unknown code bị từ chối **trước database**.
- Không có đường fallback về raw view name.
- Các view có quyền trên table/row/field như dự kiến.
- Dynamic schema selection trong multi-tenant không lấy tenant ID thẳng từ client.
- DB role không có quyền trên các tables ngoài phạm vi.

Identifiers có thể cần quoting theo SQL dialect để xử lý tên đặc biệt, nhưng **quoting identifiers không quyết định user được phép đọc table nào**. Allowlist và authz vẫn phải độc lập.

## 22. NoSQL integration test: structured queries và operator keys

MongoDB driver nhận object query như dữ liệu cấu trúc, nhưng một JSON object tùy ý do client gửi có thể mang **operators** làm đổi query semantics.

Không an toàn:

~~~js
const filter = {...req.body.filter};
return collection.find(filter).toArray();
~~~

Hướng server-controlled:

~~~js
function buildOrderFilter(principal, input) {
  if (typeof input !== "object" || input === null ||
      Array.isArray(input)) {
    throw new Error("Invalid search input");
  }

  const allowedStatus = new Set(["DRAFT", "PAID"]);

  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) {
    if (typeof input.status !== "string" ||
        !allowedStatus.has(input.status)) {
      throw new Error("Unsupported status");
    }
    filter.status = input.status;
  }

  return filter;
}
~~~

Test trên **MongoDB thật trong test environment**:

- `status: "DRAFT"` lọc đúng rows.
- `status` là object, list hoặc operator-looking document → bị từ chối.
- Unknown key như `ownerId` không được spread và không thể ghi đè scope.
- Tenant A không đọc document tenant B.
- Projection không trả `internalNote`/secret fields.
- Aggregation pipeline được tạo server-side, không copy raw client stages.
- Nếu NoSQL backend có expression language, kiểm rõ parser/driver behavior theo version.

**Mock object comparison không chứng minh MongoDB thực diễn giải filter thế nào.** Cần ít nhất một integration path qua driver và collection test.

## 23. Ví dụ MongoDB integration read và isolation

Mô hình đơn giản:

~~~js
const principalA = {
  tenantId: "tenant_A",
  userId: "user_A1"
};

async function findOwnOrders(collection, principal, input) {
  const filter = buildOrderFilter(principal, input);
  return collection
    .find(filter, {
      projection: {
        _id: 1,
        status: 1,
        totalCents: 1
      }
    })
    .limit(100)
    .toArray();
}
~~~

**Lưu ý:** MongoDB projection **không thể trộn include/exclude fields tùy ý** (ngoại lệ đặc biệt với `_id`). Ví dụ dùng **chỉ include allowed fields**; đừng kết hợp `_id: 1` với một danh sách exclusions rồi giả định projection hợp lệ. Kiểm kết quả thật:

~~~js
const results = await findOwnOrders(
  collection, principalA, {status: "DRAFT"}
);

for (const doc of results) {
  assert.deepEqual(
    Object.keys(doc).sort(),
    ["_id", "status", "totalCents"].sort()
  );
}
~~~

Test phải kiểm **đúng projection** trên DB driver thật: nếu ORM/client bỏ qua projection hoặc thay đổi behavior khi nâng version, test có thể bắt được việc trả thêm sensitive fields. Fixture cần có đủ ba fields để expected keys có ý nghĩa. Một `find()` với `limit()` nhưng quên tenant scope vẫn không an toàn.

## 24. ORM integration: kiểm SQL/behavior dưới ORM abstractions

ORM thường bind values cho các query APIs tiêu chuẩn, nhưng vẫn có các đường rủi ro:

- Raw SQL/`queryRawUnsafe`/string interpolation.
- Dynamic `orderBy`/filter fields lấy từ raw client object.
- Global filters hoặc scopes bị tắt ở `unscoped`/admin paths.
- Eager-loading relations không kiểm tenant/parent.
- Mass assignment của `tenantId`, `role`, `isAdmin`.
- Bulk updates/deletes không có `WHERE`/row scope.
- Pagination và `count` trả cả rows ngoài quyền.

Ví dụ Prisma-style:

~~~ts
const order = await prisma.order.findFirst({
  where: {
    id: input.id,
    tenantId: principal.tenantId,
    ownerId: principal.userId
  },
  select: {
    id: true,
    status: true,
    totalCents: true
  }
});
~~~

Test cùng logic với database thật để xác minh generated query trên schema thật. **Không coi ORM safe query API đồng nghĩa authorization tự đúng**.

Khi dùng raw SQL, ưu tiên tagged-template parameterization API chính thức của thư viện; không dùng những hàm có chữ `Unsafe` nếu chưa có kiểm soát cấu trúc theo contract.

## 25. PostgreSQL Row-Level Security trong integration test

Nếu production dùng PostgreSQL **RLS**, phải test bằng **runtime application DB role**. Với role đặc quyền, table owner hoặc role `BYPASSRLS`, kết quả có thể khác.

Một policy minh họa (chỉ phù hợp với role bị RLS cưỡng chế):

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_scope
ON orders
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Trong transaction test:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', 'tenant_A', true);
SELECT id FROM orders ORDER BY id;
ROLLBACK;
~~~

Kỳ vọng: chỉ rows tenant A đối với **role chịu RLS**. Test thêm khi không có context: không được trả rows ngoài policy. Không dùng admin connection để chứng minh RLS có hiệu lực.

Quan trọng:

- `set_config(..., true)` là transaction-local.
- Query phải chạy trong **cùng transaction/connection**.
- Tenant context phải đến từ trusted authentication/authorization context.
- RLS không tự xác thực principal và không che sensitive columns trong permitted row.
- Superusers và roles có `BYPASSRLS` không bị cưỡng chế như app role thông thường; table owner có thể bypass nếu không `FORCE ROW LEVEL SECURITY`.
- Pooled connections không được giữ tenant context của request trước.

## 26. RLS test với connection pool và context thiếu

Cần kiểm nhiều trường hợp, không chỉ một câu SELECT:

~~~text
Session/test A:
  BEGIN
  SET LOCAL tenant = A (qua set_config)
  SELECT/UPDATE chỉ rows A
  ROLLBACK

Session/test B:
  BEGIN
  Không set tenant
  SELECT không nhìn rows A/B theo fail-closed policy
  ROLLBACK

Session/test C:
  BEGIN
  SET LOCAL tenant = B
  SELECT/UPDATE chỉ rows B
  ROLLBACK
~~~

Thêm test:

- `INSERT` record tenant khác bị chặn bởi `WITH CHECK`.
- `UPDATE` làm đổi `tenant_id` sang tenant khác bị chặn.
- `DELETE` chỉ ảnh hưởng rows permitted.
- Views/`SECURITY DEFINER` functions không vô tình bypass.
- Migration tạo table mới phải có policy/grants phù hợp.
- Authorization nghiệp vụ owner/role vẫn được kiểm, vì policy tenant-only **không thay** owner/ACL.

Nếu RLS policy dựa trên custom setting mà app connection có thể tự set tùy ý, SQL injection/connection hijack vẫn là vấn đề cần phòng. RLS là **defense in depth**, không là quyền tự động theo giá trị do client gửi.

## 27. Nested relation và joins

Một `order_line` có thể không chứa tenant ID, nhưng thuộc một `order` có tenant/owner. Query detail sai:

~~~sql
SELECT id, sku FROM order_lines WHERE id = $1;
~~~

Hướng có parent-scoping:

~~~sql
SELECT l.id, l.sku
FROM order_lines AS l
JOIN orders AS o ON o.id = l.order_id
WHERE l.id = $1
  AND o.tenant_id = $2
  AND o.owner_id = $3;
~~~

Integration tests:

- Line của owner A nằm trong order A → thấy.
- Line thuộc owner A2 cùng tenant → không thấy.
- Line thuộc tenant B → không thấy.
- URL `orders/o_A1/lines/line_B1` không thể dùng line ID của parent khác.
- Relation/eager load không trả internal fields hoặc cross-tenant counts.
- Query performance vẫn trong giới hạn khi join thêm quyền; kiểm query plan và indexes khi cần.

Không chỉ test parent endpoint và mặc định nested children có cùng quyền.

## 28. Cache và DataLoader có thể làm test query pass nhưng API vẫn leak

Giả sử repository query đã scope đúng, nhưng cache dùng:

~~~text
cache key = "order:" + orderId
~~~

Không có tenant/permission scope, một user B có thể nhận entry do user A làm ấm cache.

Cách kiểm:

1. User A gọi API để cache data authorized của mình.
2. User B gọi cùng ID (không có quyền).
3. Response B phải không có nội dung A, kể cả khi database không được gọi.
4. Đảo thứ tự A/B để bắt cache key collisions.
5. Admin làm ấm cache có fields rộng, user thường gọi sau.
6. Sau khi revoke share permission, cached result không được trả nếu policy yêu cầu revoke ngay.
7. GraphQL DataLoader nên request-scoped hoặc key theo trusted context khi dữ liệu phụ thuộc quyền.

**Repository integration test không đủ chứng minh cache authorization.** Dùng thêm service/API integration test với cache thật hoặc controlled adapter theo architecture.

## 29. GraphQL integration query test

GraphQL cho client chọn **selection set**, aliases, fragments, variables và nested fields; một test query bằng HTTP có thể phải kiểm nhiều resolver/repository paths.

Schema minh họa:

~~~graphql
type Query {
  order(id: ID!): Order
  orders(status: String, limit: Int): [Order!]!
}

type Order {
  id: ID!
  status: String!
  totalCents: Int!
  lines: [OrderLine!]!
}
~~~

Một resolver không an toàn về phân quyền:

~~~js
const resolvers = {
  Query: {
    order: (_, {id}, context) =>
      context.db.order.findUnique({where: {id}})
  }
};
~~~

Integration tests cần gửi GraphQL document với variables rồi kiểm:

1. Resolver chỉ truy vấn các orders thuộc principal/tenant/owner/ACL được phép.
2. Nested `lines` không truy cập object khác parent khi dùng ID trực tiếp.
3. Alias/fragments không tạo đường bypass cho field authorization.
4. Filter/sort/limit lấy từ allowlist/typed values, không raw query source.
5. Partial `data` không lộ sensitive fields.
6. `errors[].message`/`extensions` không chứa SQL/ORM query hoặc stack.
7. Batching, federation, persisted operations hoặc DataLoader vẫn giữ cùng scope.
8. Một field có auth denial không làm side effect của mutation xảy ra trước đó.

Một kết quả GraphQL có HTTP status `200` vẫn có thể chứa `errors`. Vì vậy test cần inspect **JSON body**, không chỉ status code.

## 30. Test API boundary khi query lỗi

Repository integration test biết lỗi từ DB là gì nhưng không chứng minh API có **safe error mapping**.

Mô hình:

~~~mermaid
flowchart TD
  I["HTTP request"] --> A["Authentication / validation"]
  A --> S["Service / repository"]
  S --> DB["Test database"]
  DB --> ERR["Known/unknown DB error"]
  ERR --> M["Exception mapper"]
  M --> JSON["Public error DTO"]
  ERR --> LOG["Restricted structured telemetry"]
  JSON --> TEST["Assert body/status/headers/no secrets"]
~~~

Với exception chứa canary giả:

~~~text
message: relation private_table does not exist
query: SELECT * FROM private_table WHERE api_key=$1
parameters: [SECRET-TEST-TOKEN]
cause: db-internal-host:5432
~~~

HTTP integration assertions:

- Có `code` và `requestId` phù hợp.
- Unknown driver error → generic error, không raw SQL.
- Không lộ table/index/constraint names, bind params, internal hostname, stack.
- Có `Content-Type` phù hợp JSON/Problem Details.
- Cache directives phù hợp dữ liệu nhạy cảm.
- Known domain conflict giữ status/code đúng **theo operation**.
- Không copy raw body/upstream error qua proxy hoặc GraphQL extensions.

**Không dùng credentials thật làm canary.** Test framework/app handler nên tạo public DTO mới từ allowlisted fields.

Ví dụ kiểm **HTTP error serialization** qua `supertest` với repository test double:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");

test("DB failure không lộ query ra HTTP", async () => {
  const failure = Object.assign(
    new Error("relation private_table does not exist"),
    {
      sql: "SELECT * FROM private_table",
      parameters: ["SECRET-TEST-TOKEN"],
      cause: new Error("db-internal-host:5432")
    }
  );

  const app = createTestApp({
    repository: {
      findVisibleOrder: async () => {throw failure;}
    }
  });

  const response = await request(app)
    .get("/api/orders/o_A1")
    .set("Authorization", "Bearer test-principal-A1");

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const publicOutput = JSON.stringify(response.body) +
    JSON.stringify(response.headers);

  for (const secret of [
    "private_table", "SECRET-TEST-TOKEN", "db-internal-host",
    "SELECT *", "stack", "cause"
  ]) {
    assert.equal(publicOutput.includes(secret), false);
  }
});
~~~

`createTestApp` và test token là **fixtures/adapters giả định** cần triển khai và cấp quyền đúng trong dự án. Test này thực thi **HTTP handler + serializer** nhưng cố ý mock repository để tạo lỗi; nó bổ sung, **không thay** repository integration test chạy database thật. Trong staging, thêm một kiểm thử đi xuyên gateway/driver thật với điều kiện lỗi được tạo an toàn.

## 31. Constraint, type errors và SQLSTATE integration

Những tín hiệu DB cần kiểm trong môi trường được phép:

| Lỗi PostgreSQL | Kích hoạt trong test | Điều cần assert |
| --- | --- | --- |
| `23505` unique | Hai row trùng known unique key | Chỉ known business operation map `409` |
| `23503` FK | Reference giả đến parent không tồn tại | Không lộ tên relation/owner |
| `23502` not null | Thiếu server-managed value ở test path | Generic server error nếu unexpected |
| `23514` CHECK | Giá trị ngoài check constraint | Validate sớm hoặc safe mapper |
| `22P02` typed syntax | Giá trị không parse được thành typed ID | Error không raw SQL |
| `40001` serialization | Transaction concurrency được kiểm soát | Rollback, bounded retry |
| `40P01` deadlock | Controlled concurrent transactions | Không retry vô hạn |
| `57014` canceled query | Set timeout trong test | Safe response, không raw query |
| `42501` insufficient DB privilege | App role cố truy cập table cấm | Không tự thành user `403` |

Không nhất thiết có một test cố tạo thật **mọi** SQLSTATE trong CI thường xuyên. Với các lỗi đắt, khó lặp lại như deadlock, có thể tách:

- Integration test xác minh **driver error shape/version** ở môi trường chuyên dụng.
- Unit test logic retry/classifier với lỗi giả có structured code.
- Load/concurrency test định kỳ xác minh transaction behavior khi cần.

Không cố tạo deadlock hay chạy query nặng trên production. **Khả năng tái lập, giới hạn tài nguyên và rollback** là một phần thiết kế test.

## 32. Transaction + concurrency: thử ở isolation thực

Một ứng dụng có thể:

~~~text
T1 đọc trạng thái record DRAFT
T2 chuyển record sang PAID
T1 UPDATE theo ID, bỏ điều kiện status
~~~

Đây là race/TOCTOU với state-dependent authorization. Kiểm:

- UPDATE có `WHERE id = ... AND tenant = ... AND status = 'DRAFT'`.
- `rowCount` phản ánh zero rows khi state đổi.
- Transaction/isolation/lock dùng đúng policy.
- Không có side effects trước commit.
- Nếu retry deadlock/serialization, retry unit of work có giới hạn.
- Client không nhận thành công khi DB rollback.

Nếu một test cần tạo race, dùng **barrier/hook được kiểm soát trong test code** thay vì ngủ một khoảng cố định rồi hy vọng timing trùng. Có thể chạy hai connections riêng với isolation rõ, timeouts và cleanup trong database test.

**Một test pass trên một máy không chứng minh vắng mọi race**. Chạy nhiều interleavings có chủ đích và dùng DB constraints/atomic predicates làm lớp bảo vệ mạnh nhất.

## 33. Stored procedures, functions và quyền DB

Stored procedure không tự an toàn chỉ vì có tên procedure cố định. Cần test:

- Application truyền arguments dưới dạng bound values.
- Procedure không ghép dynamic SQL từ raw input.
- `SECURITY DEFINER` vs `SECURITY INVOKER` và grants đúng với runtime role.
- Procedure không truy cập bảng/tenant ngoài quyền.
- `search_path` và identifier resolution không bị client điều khiển.
- Exception từ `RAISE` không lộ SQL/query/secret trong public response.
- Transaction state/rollback đúng khi procedure thất bại.

Ví dụ caller:

~~~js
await client.query(
  "SELECT reserve_order($1, $2)",
  [principal.tenantId, orderId]
);
~~~

Cách gọi có parameters là tốt ở value boundary, nhưng quyền `EXECUTE`, logic trong procedure, session identity và security-definer semantics **vẫn phải được kiểm tra**. Test bằng runtime role, không chỉ migration owner.

## 34. Second-order injection: dữ liệu được lưu không tự thành trusted

Một test có thể:

1. Gửi chuỗi có dấu nháy/Unicode vào trường tên qua endpoint an toàn.
2. Lưu nó qua query parameterized.
3. Worker đọc lại sau nhiều giờ từ database.
4. Worker dùng tên đó trong search/export/report query.
5. Kiểm query thứ hai vẫn bind value, không ghép raw SQL/DSL.
6. Xác minh output được HTML/CSV/header encode theo sink đích.

Ví dụ stored value:

~~~text
Company: O'Reilly & Partners
~~~

Một lỗi phổ biến là `INSERT` đã an toàn nhưng job báo cáo sử dụng:

~~~js
// SAI: stored data trở thành SQL source ở bước sau.
const query =
  "SELECT id FROM customers WHERE name = '" + storedName + "'";
~~~

Integration test cần bao phủ **readback + transformation + later sink**, không chỉ request ban đầu. Đây là kiểm thử giá trị từng không tin cậy được chuyển qua nhiều lớp.

## 35. Timezone, Unicode, numeric và NULL semantics

Injection testing không chỉ là dấu nháy. Query có thể sai hành vi khi:

- Unicode NFC/NFD và collation/casefold khác nhau.
- `NULL` không so sánh như string rỗng.
- `BIGINT` trả string với driver do JavaScript không thể biểu diễn mọi số an toàn.
- Decimal/monetary bị làm tròn nếu parse qua floating-point.
- Datetime/timezone chuyển lệch khi query/range filtering.
- Booleans được parse từ raw text khác policy.
- Arrays/JSON/UUID có cast behavior khác.
- Data quá dài gây constraint errors nhưng không được phản chiếu query.

Test có thể dùng fixtures:

~~~text
O'Reilly
Café
Cafe + combining accent
100% cotton
a_b
empty string
NULL
boundary integer / decimal
timestamps quanh DST (nếu nghiệp vụ áp dụng)
~~~

Mỗi test phải xác nhận **ngữ nghĩa ứng dụng** và query safety. Khi một input bị validator từ chối, đó có thể là hành vi đúng; đừng tự động coi mọi ký tự đặc biệt đều phải được chấp nhận nếu business contract không cho phép.

## 36. Performance, query budget và giới hạn tài nguyên

Một query parameterized có thể vẫn bị abuse nếu caller được phép gửi:

- Limit quá lớn.
- Filters quá rộng hoặc hàng nghìn conditions.
- Regex/search query tốn CPU.
- GraphQL query depth/complexity quá cao.
- Unbounded joins/aggregations.
- Large `IN` lists hoặc quá nhiều parameters.
- Sort theo field không có index.
- Export toàn bộ tenant quá nhiều dữ liệu.

Integration tests nên kiểm:

- Validation/range limits, pagination caps, timeouts.
- Query plan/index behavior cho các paths quan trọng.
- DB-level statement timeout trong test nơi phù hợp.
- Rate/cost limits của API, GraphQL depth/complexity và queue worker.
- Không gây timeouts vượt resource budget của CI.
- Query failures phải được map an toàn, không lộ SQL hoặc nội bộ topology.

**Injection prevention không đồng nghĩa denial-of-service prevention**. Query test cần cả **tính đúng** và **khả năng chịu tải có giới hạn**, nhưng không biến CI thành một benchmark nặng không ổn định.

## 37. Property-based và fuzz testing cho query input

Thay vì chỉ năm giá trị cố định, có thể sinh:

- Strings gồm Unicode, whitespace, dấu câu, quotes.
- JSON values có kiểu khác nhau (string, number, array, object, null).
- Sort/filter enums hợp lệ/không hợp lệ.
- Độ dài biên: 0, 1, max, max+1.
- Số cực trị, time ranges và duplicate IDs.
- Các tổ hợp tenant/resource/action.

Các bất biến có thể diễn đạt:

~~~text
Nếu input đã validate:
  query không throw syntax error chỉ vì dấu câu hợp lệ;
  kết quả thuộc principal scope;
  output fields thuộc allowed projection.

Nếu input bị reject:
  database không bị mutate;
  public error không chứa raw query/secret;
  request không làm phát sinh side effects ngoài ý định.
~~~

**Shrink/replay seeds** rất quan trọng: khi fuzz test tìm failure, lưu seed/test case tối thiểu để tái lập. Không in raw sensitive inputs hoặc credentials vào logs/CI artifacts. Fuzz test trên DB test với giới hạn thời gian, số trường hợp và connections.

## 38. Kiểm query arguments và kết quả thật song song

Có hai loại bằng chứng hữu ích:

**White-box assertion** tại repository boundary:

~~~js
const recorded = [];
const fakeDb = {
  async query(sql, params) {
    recorded.push({sql, params});
    return {rows: []};
  }
};
~~~

Kiểm chuỗi SQL tĩnh và mảng params. Đây là unit/contract test của driver boundary, nhanh và dễ phát hiện string interpolation.

**Black-box/integration assertion** với DB thật:

~~~text
Given fixtures:
  tenant_A / tenant_B, own / other records

When:
  repository tìm theo ID và trusted principal

Then:
  own ID → expected row
  other tenant/owner → no row
  special-character ID → no SQL parse error
  missing ID → no row
  protected fields không xuất hiện
~~~

Phải có **cả hai** khi logic phức tạp: một test SQL string không chứng minh database behavior, còn test output hiện tại không bảo đảm mọi query path đều tránh unsafe construction.

## 39. CI strategy: nhanh, tái lập, không chạm dữ liệu thật

Một quy trình thực tế:

~~~mermaid
flowchart TD
  A["Code change / PR"] --> B["Static/unit tests"]
  B --> C["Provision isolated database + migrations"]
  C --> D["Seed synthetic fixtures"]
  D --> E["Repository integration tests"]
  E --> F["API/GraphQL security integration"]
  F --> G["Review failed assertions/log artifacts"]
  G --> H["Tear down ephemeral test resources"]
~~~

Khuyến nghị:

- **Unit tests** chạy mọi commit/PR vì nhanh.
- **Repository integration** chạy PR/CI theo thay đổi schema/query.
- **API/GraphQL E2E** chạy PR/staging theo đường quan trọng.
- **Concurrency/load/fuzz rộng** chạy định kỳ hoặc trong job có resource budget.
- Pin DB major version phù hợp production và cập nhật có kiểm soát.
- Không expose test DB ports publicly nếu không cần.
- Test accounts/credentials chỉ có quyền trên test database.
- Có cleanup khi job fail, không giữ secrets trong artifacts.
- Có contract tests cho lỗi API sau nâng ORM/driver.

CI success không phải bằng chứng an toàn tuyệt đối; cần bổ sung code review, threat modeling và monitoring production an toàn.

## 40. Những gì một test không thể chứng minh

**Một integration test pass không thể chứng minh:**

- Không tồn tại **bất kỳ** SQL injection ở những routes chưa test.
- Mọi role/tenant/field permissions đã được bao phủ.
- Không có race với mọi interleaving.
- Không có second-order injection ở worker/path khác.
- Không có lỗi cache/gateway khi production config khác.
- Không có query cost abuse với dataset lớn.
- Không có data leakage từ logging/traces mà test chưa kiểm.
- Browser/CSV/OS shell sinks an toàn nếu chỉ test repository SQL.

Đánh giá security là kết quả của **nhiều lớp chứng cứ**: schema/query review, tests tích hợp có mục tiêu, API/error boundary testing, authorization tests, static analysis, configuration checks và observability có giới hạn.

## 41. Ma trận kiểm thử tối thiểu

| Hạng mục | Fixture/input | Assertion chính |
| --- | --- | --- |
| Bound SQL value | Quotes, dấu câu, Unicode | Không SQL syntax change |
| Equality filter | ID hợp lệ/không có | Đúng một/không row |
| SQL sort | Enum hợp lệ/unknown | Đúng thứ tự/reject |
| LIKE | `%`, `_`, backslash | Literal/pattern theo contract |
| List pagination | Nhiều same timestamp | Stable order/scope |
| Tenant scope | Tenant A/B | Không cross-tenant |
| Owner scope | A1/A2 cùng tenant | Không cross-owner |
| Field projection | Internal/private fields | Không lộ |
| INSERT | Client gửi owner/tenant khác | Server-managed authority |
| UPDATE | Owner vs non-owner | Correct affected rows |
| DELETE | Valid/invalid state | No unauthorized delete |
| Bulk | IDs trộn quyền | All-or-nothing/partial đúng policy |
| Nested join | Child thuộc parent khác | Không leak child |
| ORM raw query | Dấu nháy/identifier input | Bind/allowlist |
| RLS | Runtime role + trusted context | Deny cross-tenant/absent scope |
| MongoDB | Operator-like filter object | Reject/typed filters |
| GraphQL | Aliases/fragments/nested | Resolver auth + safe errors |
| Cache | A làm ấm, B đọc | No cross-principal leak |
| Stored value | Đọc lại sau save | Safe second sink |
| SQLSTATE | Known/unknown exceptions | Mapping đúng context |
| Timeout | Controlled cancel | Safe error response |
| Concurrency | Interleavings | No invalid mutation |
| JSON parse | Malformed/typed mismatch | Safe validation response |
| Query cost | Oversized limits/filters | Reject/bounded resources |
| Logging | Canary secrets | Không log public/default |

Ma trận có thể mở rộng theo nghiệp vụ và hệ quản trị. Mỗi hàng phải được gắn với **test case cụ thể**, không chỉ tích vào checklist.

## 42. Bộ khung test tích hợp PostgreSQL có thể mở rộng

Một file minh họa dùng `node:test`, `pg` và fixture được tạo **trước đó trong database test cô lập**:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const {Pool} = require("pg");

if (
  !process.env.TEST_DATABASE_URL ||
  process.env.ALLOW_QUERY_TEST_DB !== "yes"
) {
  throw new Error("Không được chạy nếu chưa xác minh test DB");
}

const pool = new Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 2,
  connectionTimeoutMillis: 3000
});

test.after(async () => {
  await pool.end();
});

const principalA = {
  tenantId: "tenant_A",
  userId: "user_A1"
};

async function withinRollback(callback) {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    return await callback(client);
  } finally {
    try {
      await client.query("ROLLBACK");
    } finally {
      client.release();
    }
  }
}

test("owner đọc được, khác owner/tenant không đọc được", async () => {
  await withinRollback(async (client) => {
    const own = await findVisibleOrder(
      client, principalA, "o_A1"
    );
    assert.equal(own.id, "o_A1");

    const otherOwner = await findVisibleOrder(
      client, principalA, "o_A2"
    );
    const otherTenant = await findVisibleOrder(
      client, principalA, "o_B1"
    );

    assert.equal(otherOwner, null);
    assert.equal(otherTenant, null);
  });
});

test("special characters chỉ là values", async () => {
  await withinRollback(async (client) => {
    for (const value of [
      "O'Reilly",
      'a"b',
      "value; extra",
      "value -- note",
      "Áo & <Sách>"
    ]) {
      assert.equal(
        await findVisibleOrder(client, principalA, value),
        null
      );
    }
  });
});

test("mutation ngoài quyền không thay đổi dữ liệu", async () => {
  await withinRollback(async (client) => {
    const before = await client.query(
      "SELECT note FROM orders WHERE id = $1",
      ["o_B1"]
    );

    const updated = await updateOwnDraftNote(
      client,
      principalA,
      "o_B1",
      "Ghi chú không được lưu"
    );

    const after = await client.query(
      "SELECT note FROM orders WHERE id = $1",
      ["o_B1"]
    );

    assert.equal(updated, null);
    assert.equal(after.rows[0].note, before.rows[0].note);
  });
});
~~~

Điều kiện để áp dụng:

- Chạy **migrations/schema và seed từ mục 7 trước suite** trong database chỉ dành cho test.
- `findVisibleOrder` và `updateOwnDraftNote` là các hàm repository từ mục 10/14 cần được import, không phải global có sẵn.
- `withinRollback` chỉ cô lập các thao tác dùng **cùng client**.
- Không dùng cùng pool test này trên dữ liệu thật; biến `ALLOW_QUERY_TEST_DB` chỉ là một guard phụ.
- Nếu production dùng RLS và runtime role không nhìn được tenant B, test negative state phải dùng **admin inspection connection riêng trong test environment**, không suy rằng runtime có quyền SELECT row đó.
- Không chạy suite destructive song song trên cùng fixture namespace.

Một bộ test tốt có cả **input không nguy hiểm nhưng nhiều dấu câu**, quyền truy cập âm tính và kiểm tra side effects thật; không cần dồn những payload khai thác vào production.

## 43. Kiểm data integrity sau lỗi: atomicity quan trọng

Một endpoint chuyển tiền giữa hai tài khoản cần update hai rows trong một transaction. Nếu update thứ hai lỗi:

- Có rollback cả hai updates không?
- Event/notification đã được phát trước commit chưa?
- API có báo sai `200` hoặc `409` dù một phần dữ liệu đã thay đổi không?
- Retry có tạo hai giao dịch không?
- Error details có lộ số tài khoản hoặc SQL params không?

Thiết kế test:

~~~text
Given:
  Balance A = 1000
  Balance B = 500

When:
  Transfer 100 từ A sang B
  Cố ý làm bước thứ hai lỗi trong test transaction

Then:
  Balance A = 1000
  Balance B = 500
  Không có payment event đã publish
  Response là lỗi an toàn có requestId
  Retry không tạo side effect trùng
~~~

**Transaction rollbacks và idempotency là những bất biến có thể kiểm bằng integration**, không nên chỉ assert “có exception”.

Nếu DB commit thành công nhưng HTTP response timeout, đó là **unknown outcome ở client**; cần test status lookup/reconciliation hơn là khẳng định mọi timeout đồng nghĩa rollback.

## 44. Những anti-pattern thường khiến test cho cảm giác an toàn giả

| Anti-pattern | Vấn đề |
| --- | --- |
| Chỉ assert SQL string chứa `$1` | Không kiểm DB thực hoặc cách driver bind |
| Chỉ test một input chữ/số | Không kiểm quotes/Unicode/NULL |
| SQLite in-memory thay mọi PostgreSQL test | Bỏ RLS/dialect/isolation differences |
| Test bằng superuser trong khi app dùng role khác | Không đánh giá grants/RLS thực |
| Mọi test dùng một tenant | Không phát hiện BOLA/cross-tenant |
| Chỉ assert HTTP `403` | DB có thể đã bị mutate trước khi trả lỗi |
| `SELECT *` rồi chỉ assert row count | Không phát hiện lộ internal fields |
| Một test bulk chỉ chứa authorized IDs | Không kiểm mixed-scope request |
| Mock MongoDB filter object | Không kiểm parser/operator behavior thật |
| Query builder test thay authentication test | Không chứng minh principal scope đáng tin |
| Chỉ negative test ID không tồn tại | Không kiểm một **ID có thật nhưng ngoài quyền** |
| Chỉ xem HTTP status GraphQL `200` | Có thể vẫn có errors và partial data |
| Test dùng fixture chia sẻ, parallel mutations | Dễ flaky/false pass |
| `ROLLBACK` của test connection nhưng code dùng pool khác | Side effects không được rollback |
| Chỉ so blacklist từ `error.message` | Không bao phủ nested causes/query params |
| Chạy injection probes trên production | Rủi ro an toàn/dữ liệu và trái phạm vi |
| Chỉ test raw SQL, không test cache/worker | Second-order/cache leaks bị bỏ qua |
| Test phụ thuộc thứ tự chạy | Failure khó tái lập và audit |
| Tắt query logs là đủ | Không giải quyết unsafe query construction |
| “Tất cả test xanh nên không có injection” | Coverage luôn hữu hạn |

## 45. Bài tập thực hành

**A — Repo có parameter binding nhưng thiếu tenant scope.**

~~~sql
SELECT id, total_cents FROM orders WHERE id = $1;
~~~

*Yêu cầu:* Thiết kế test negative bằng ID **có thật** của tenant B, chạy như user A. Sau đó bổ sung tenant/owner constraints đến từ trusted principal.

**B — API nhận `sort=TOTAL_DESC`.**

*Yêu cầu:* Test enum hợp lệ cho kết quả đúng; unknown sort key không được chuyển thành SQL source. Không test chỉ bằng việc “query không ném exception”.

**C — Search theo tiêu đề có `%` và `_`.**

*Yêu cầu:* Xác định API muốn literal hay wildcard behavior, seed các titles khác nhau và test đúng semantics. Bound value không tự escape LIKE wildcards.

**D — MongoDB filter lấy raw JSON.**

*Yêu cầu:* Test status kiểu object/operator-looking và tenant ID tự khai, xác nhận code reject hoặc bỏ các keys ngoài schema; MongoDB thật không query vượt tenant.

**E — GraphQL nested `order.lines`.**

*Yêu cầu:* Test parent ID/child ID thuộc tenant khác, alias và fragment. Kết quả không có unauthorized child và lỗi không lộ SQL.

**F — PostgreSQL bật RLS nhưng test dùng table owner.**

*Yêu cầu:* Lặp test bằng restricted application role, trong cùng transaction set context đã được backend xác thực; test không có context phải fail closed.

**G — Job báo cáo đọc dữ liệu đã lưu.**

*Yêu cầu:* Test cả việc lưu text và lần dùng tiếp theo như query/search/report, không chỉ INSERT đầu tiên.

**H — Unauthorized UPDATE trả 404.**

*Yêu cầu:* Đọc lại database state từ trusted test inspection connection, đảm bảo row và side effects không bị đổi.

**I — Driver upgrade đổi error shape.**

*Yêu cầu:* Run integration test known constraint và generic unknown-error response; không fallback public raw messages.

**J — Concurrency thay trạng thái order từ DRAFT sang PAID.**

*Yêu cầu:* Test atomic `UPDATE WHERE status='DRAFT'`, ảnh hưởng rows và rollback. Không chỉ dùng delay ngẫu nhiên để tạo race.

## 46. Checklist triển khai Integration query test

- [ ] Đã định nghĩa query/repository paths và security invariants cần kiểm.
- [ ] Có database test cô lập, credential hạn quyền và guard chống trỏ production.
- [ ] Vendor/version/schema/migrations của test đủ gần production.
- [ ] Fixture gồm nhiều tenant/owner/role, valid và unauthorized IDs.
- [ ] Có positive tests cho query correctness, không chỉ test lỗi.
- [ ] Có negative tests với ID có thật nhưng ngoài quyền.
- [ ] Dữ liệu dấu nháy, Unicode, whitespace, `%`, `_`, NULL được xử lý theo contract.
- [ ] Parameter values được bind, không đưa raw input thành SQL source.
- [ ] Dynamic SQL identifiers/sort/fields có allowlisted mappings.
- [ ] NoSQL operators/aggregation stages không đến từ raw client filter objects.
- [ ] Queries có tenant/owner/ACL scopes khi policy yêu cầu.
- [ ] Projection chỉ trả public fields theo role.
- [ ] JOIN/nested relations kiểm parent và child access.
- [ ] Pagination/count/aggregate/export không lộ cross-tenant data.
- [ ] INSERT không tin owner/tenant/privileged fields do client tự khai.
- [ ] UPDATE/DELETE kiểm action/state/affected rows.
- [ ] Bulk mutations kiểm mixed authorized/unauthorized IDs.
- [ ] Kiểm state DB sau denied mutation, không chỉ response status.
- [ ] Test isolation/rollback đúng connection; cleanup khi job fail.
- [ ] Parallel tests không dùng chung mutable fixtures ngoài kiểm soát.
- [ ] PostgreSQL RLS kiểm bằng runtime role, transaction-local context và no-context case.
- [ ] Stored procedure functions/grants/definer rights được kiểm khi dùng.
- [ ] ORM raw queries/global scopes được cover.
- [ ] GraphQL resolver/variables/fragments/aliases và partial data được kiểm khi áp dụng.
- [ ] Cache/DataLoader/worker tiếp tục giữ tenant/principal scope.
- [ ] Second-order data flows được đưa vào test khi giá trị lưu được dùng ở query khác.
- [ ] Known/unknown SQLSTATE/driver errors map ra public response an toàn.
- [ ] Không lộ raw SQL/params/schema/host/stack qua HTTP/GraphQL/gRPC error.
- [ ] Retry/rollback/idempotency và unknown outcome có test riêng cho workflows quan trọng.
- [ ] Query limits, timeouts, cost budgets và resource usage trong CI được giới hạn.
- [ ] Có unit tests query construction và integration tests DB semantics song song.
- [ ] Có canary test giả cho logs/traces, không dùng dữ liệu sản xuất.
- [ ] CI chạy migrations, seed, tests và teardown có kiểm soát.
- [ ] Có regression tests sau nâng database/ORM/driver/schema/authz policy.

## 47. Ghi nhớ

- **Integration query test** kiểm bằng đường đi thực **repository → driver/ORM → database → results/errors**, thay vì chỉ tin mock SQL string.
- **Data/syntax separation** và **authorization** phải được kiểm độc lập: prepared queries vẫn có thể BOLA nếu quên tenant/owner scope.
- **Kiểm cả kết quả và tác động thật**: rows, fields, affected count, database state, transactions và side effects; không chỉ HTTP status.
- **Test database phải cô lập và có phiên bản/quyền phù hợp**: RLS, isolation, SQL dialect và driver behavior có thể khác mock/in-memory DB.
- **Dynamic query structures, NoSQL operators, GraphQL nested fields, cache và background jobs** là các đường dễ bị bỏ sót khi chỉ test một query mẫu.
- **Các giá trị đặc biệt là dữ liệu kiểm thử**, không phải giấy phép thử khai thác trên production; dùng fixtures giả, bounded resources và phạm vi được phép.
- **Error mapping vẫn cần test end-to-end**: không lộ SQLSTATE/query/parameters/stack qua public response hoặc observability không được kiểm soát.
- **Unit + integration + API/E2E + code review + monitoring** cung cấp những bằng chứng bổ sung cho nhau; không bài test nào tự chứng minh tuyệt đối không có injection.
- Một suite bền vững kiểm **query đúng ngữ nghĩa, giữ quyền theo principal/resource/action, tách data khỏi syntax, rollback/cleanup an toàn và chạy lặp lại ổn định trong CI**.




