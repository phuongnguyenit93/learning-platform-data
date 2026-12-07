# Kiểm thử phân quyền ngang bằng hai tài khoản thử nghiệm

Một ứng dụng đặt hàng cho phép khách hàng xem chi tiết đơn hàng qua đường dẫn `GET /api/orders/{id}`. Alice và Bob đều có vai trò `customer`, đều đã đăng nhập, nhưng mỗi người sở hữu những đơn hàng khác nhau. Alice xem được `ORDER-A` của mình; Bob thử truy cập **cùng đối tượng** bằng phiên của Bob. Nếu Bob nhận dữ liệu đơn hàng của Alice chỉ vì biết ID, hệ thống có thể mắc **lỗi phân quyền ngang** (*horizontal authorization failure*), thường được thảo luận dưới tên **Broken Object Level Authorization – BOLA** hoặc **Insecure Direct Object Reference – IDOR**.

Điều khó của phép kiểm thử không chỉ là thay một ID. Một phản hồi `403` có thể do Bob **không đăng nhập**, `404` có thể vì dữ liệu **chưa được seed**, và `200` có thể là **HTML của trang login** sau redirect. Nếu không thiết kế hai tài khoản, dữ liệu đối chứng và các điều kiện kiểm thử, một kết quả “bị chặn” dễ bị hiểu nhầm là bảo vệ đúng. Bài thực hành này hướng dẫn cách kiểm chứng **đúng người, đúng đối tượng, đúng vai trò, đúng bản ứng dụng và đúng kết quả mong đợi**.

Đây là bài trong chương **Bài thực hành** của module **DEVSECOPS_SAST_DAST**, nơi người học phân biệt **SAST với DAST**, kiểm chứng lỗ hổng bằng **Semgrep, CodeQL, OWASP ZAP** và đưa những kiểm tra có căn cứ vào **CI/CD**. Phần trọng tâm là bài lab phân quyền ngang có thể tái hiện; các công cụ là phương tiện thu thập/phân tích bằng chứng, không phải máy tự tuyên bố API an toàn.

> **Quy tắc an toàn:** chỉ sử dụng **hai tài khoản thử nghiệm được cấp quyền**, dữ liệu giả và ứng dụng lab/staging do nhóm quản lý. Không lấy ID đơn hàng, cookie, token hoặc hồ sơ thật của người khác để thử; không quét chủ động production hoặc host không thuộc scope; không gọi lệnh đổi/xóa dữ liệu ngoài fixture và kế hoạch cleanup. Ví dụ endpoint, credentials và tên đơn hàng trong bài đều dành cho lab, không phải tài khoản hoặc dịch vụ thật.

## 1. Mục tiêu học tập và tiêu chí hoàn thành

Sau bài, người học có thể:

1. Phân biệt **authentication**, **authorization**, **horizontal** và **vertical access control**; nhận ra lỗi ở cấp object (BOLA/IDOR) khác việc thiếu đăng nhập nói chung.
2. Xây dựng ma trận hai tài khoản Alice/Bob **cùng role, cùng tenant** nhưng **khác ownership**, với mỗi tài khoản có ít nhất một đối tượng do mình sở hữu.
3. Thiết kế **positive controls** bảo đảm cả Alice và Bob thực sự đăng nhập và đọc được dữ liệu của mình trước khi thử đối tượng không thuộc quyền.
4. Kiểm tra cả **đọc**, **danh sách**, và tùy scope **cập nhật dữ liệu giả**, ghi expected/actual status, schema, dữ liệu bị tiết lộ và side effects.
5. Phân biệt kết quả **DENIED_BY_AUTHZ** với `401` do thiếu session, `404` do fixture không tồn tại, `302→200` login redirect và `5xx` do môi trường.
6. Dùng cURL/HTTP client và một bài test tự động có assertions để tái hiện cùng tình huống, không lưu secrets thật vào repository.
7. Quan sát request/response trong **ZAP hoặc Burp Proxy**; không nhầm HTTP History/Sites map với việc test authorization đã thành công.
8. Dùng **Semgrep/CodeQL** để đọc code path/controller/service/repository và kiểm tra server-side ownership guard, không coi một rule heuristic là kết luận cuối.
9. Ghi finding có bằng chứng tối thiểu, đánh giá confidence và phân biệt FP, FN, test invalid và coverage gap.
10. Đưa test vào CI/CD với đúng deployment digest, fixture seed, auth canaries, scope, timeout, cleanup và quality gate **không biến NOT_TESTED thành PASS**.

**Điều kiện đạt lab:** người khác có quyền tương đương tái chạy được bốn requests cốt lõi — Alice đọc A, Bob đọc B, Alice không được đọc B, Bob không được đọc A — và giải thích tại sao kết quả phản ánh **ownership enforcement** chứ không phải login thất bại, object không tồn tại hay test nhầm build.

## 2. Kiến thức nền: xác thực khác phân quyền ngang

### 2.1. Authentication trả lời “bạn là ai?”

Sau login, server xác định chủ thể (*principal*) thông qua session/cookie hoặc token đã được xác minh. Trong lab:

```text
Alice: principal=alice, role=customer, tenant=lab-tenant
Bob:   principal=bob,   role=customer, tenant=lab-tenant
```

Một browser gửi `Authorization: Bearer ...` **không tự chứng minh** token còn hiệu lực, đúng audience, đúng role hoặc thuộc user mong đợi. Kiểm tra `/api/me` hoặc canary tương đương cần xác nhận **subject + role + tenant** bằng response đúng JSON/schema.

### 2.2. Authorization trả lời “bạn được làm gì với đối tượng này?”

Alice và Bob đều có quyền truy cập chức năng `GET /api/orders/{id}` với **đơn hàng của chính mình**. Quyết định cuối cùng vẫn phụ thuộc **đối tượng**:

```text
allow(user, operation, object)
    = authenticated(user)
      AND permitted_role(user, operation)
      AND object.tenant == user.tenant
      AND object.owner_id == user.id
```

Đây là chính sách **minh họa** cho đơn hàng cá nhân. Một ứng dụng thực có thể dùng shared ownership, delegation hoặc support staff; muốn kiểm thử phải đọc business contract và các ngoại lệ được duyệt, không áp một công thức sở hữu cho mọi API.

### 2.3. Phân quyền ngang và phân quyền dọc

| Phân loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Request có danh tính hợp lệ? | Guest gọi API được bảo vệ |
| **Horizontal authorization** | Hai người **cùng vai trò** có được truy cập tài nguyên riêng của nhau? | Bob customer đọc đơn Alice customer |
| Vertical authorization | Role thấp có được thao tác của role cao? | Customer gọi API admin |
| Tenant isolation | Tenant B có đọc/ghi được dữ liệu tenant A? | Bob tenant B xem đơn tenant A |
| Function-level authorization | Role có được gọi action cụ thể? | Customer gọi `POST /api/admin/refund` |

Trong bài thực hành chính, **Alice và Bob cùng role và cùng tenant** để tách **ownership** khỏi phân quyền theo tenant. Thử khác tenant là một kiểm tra mở rộng, **không thay thế** kiểm tra ngang trong cùng tenant.

### 2.4. IDOR và BOLA không chỉ là “ID dễ đoán”

Một số lỗ hổng cho phép người dùng thay ID trong path/query/body rồi truy cập đối tượng không thuộc quyền. Đó là biểu hiện của lỗi **kiểm soát truy cập ở phía server**, không phải chủ yếu do dùng số ID tăng dần.

- Đổi ID từ số nguyên sang UUID không khắc phục authorization nếu backend vẫn trả dữ liệu cho mọi chủ thể biết UUID.
- Dấu hiệu `403/404` chỉ hữu ích khi đúng user, đúng object và control hợp lệ.
- Lỗi có thể ở `GET`, `PATCH`, `DELETE`, export/download, batch API, GraphQL resolver, WebSocket message hoặc background job.
- Kiểm tra chỉ ở frontend (ẩn nút/menu) không bảo vệ backend API.

**Cốt lõi:** mỗi lần server sử dụng một object identifier do client tham chiếu, quyền truy cập phải được kiểm tra ở backend theo principal và chính sách tài nguyên.

### 2.5. SAST và DAST hỏi hai câu hỏi bổ sung

| Góc nhìn | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Semgrep | Có controller gọi repository `findById(id)` thiếu guard rõ ràng? | Guard có thể nằm ở service/filter/decorator |
| CodeQL | Data flow từ request ID tới object access/response có qua các checks liên quan? | Cần query/model và extraction phù hợp |
| ZAP/Burp/HTTP test | Bob thực tế có lấy được dữ liệu Alice trên build đã deploy? | Cần role/fixture/session, không tự hiểu business ownership |
| Unit/integration tests | Quy tắc ownership có được kiểm chứng có assertions? | Mock có thể khác runtime/gateway thật |

Không lấy một alert SAST làm bằng chứng chắc chắn khai thác được và không dùng một DAST request bị redirect về login để bác bỏ đường code đáng ngờ. Phải **đối chiếu hai góc nhìn**.

## 3. Threat model và ranh giới của bài thực hành

### 3.1. Tài sản được bảo vệ

Trong ứng dụng đơn hàng giả, đối tượng có thể gồm `id`, `ownerId`, `tenantId`, danh mục sản phẩm, ghi chú và trạng thái. Hệ thống phải ngăn **tiết lộ dữ liệu** và **thay đổi trái phép**, dù người gọi đã login và có role customer.

### 3.2. Điểm vào có thể kiểm tra

| API giả định | Action | Hypothesis | Chế độ lab |
| --- | --- | --- | --- |
| `GET /api/me` | Xác nhận principal | Test setup có đúng user? | Canary bắt buộc |
| `GET /api/orders` | Danh sách đơn hàng | Có lộ object của người khác? | Read-only |
| `GET /api/orders/{id}` | Xem một object | Có BOLA/IDOR? | Read-only, bài chính |
| `PATCH /api/orders/{id}/note` | Thay ghi chú | Có object-level authz cho ghi? | Chỉ data giả, có cleanup |
| `GET /api/orders/{id}/download` | Tải tệp đính kèm | Có kiểm tra quyền trên file/object? | Mở rộng khi được cấp phép |
| `POST /graphql` với query Order | Truy vấn resolver | Có kiểm tra quyền ở resolver? | Mở rộng khi có app tương ứng |

Không tự gửi `DELETE/refund/payment` chỉ vì endpoint tồn tại trong API catalog. Thêm action chỉ khi có **phê duyệt, fixture giả, khả năng khôi phục và rate/stop policy**.

### 3.3. Phân biệt các kết quả oracle

```text
OWN_OBJECT_OK:
  200 + application/json + đúng object.ownerId và tenantId

OTHER_OBJECT_DENIED:
  403 hoặc 404 theo contract, không lộ dữ liệu object
  + không có side effects khi thử ghi

AUTH_INVALID:
  401, 302→login hoặc 200 HTML login thay API JSON

FIXTURE_INVALID:
  owner không đọc được object của chính mình

TARGET_INVALID:
  wrong deployment digest / wrong host / wrong route version

SECURITY_FAILURE:
  other user nhận dữ liệu hoặc thay đổi state trái policy
```

**Phải thống nhất API contract trước khi chạy.** Nhiều hệ thống cố ý trả 404 cho đối tượng không thuộc quyền để hạn chế dò tồn tại; 404 hoàn toàn có thể là **kết quả từ chối đúng**. Không ép server luôn trả 403. Mặt khác, một 404 do ID sai/không tồn tại không chứng minh được phân quyền.

### 3.4. Giới hạn vận hành

Chỉ gửi request tới loopback hoặc staging host được chỉ định; dùng tokens test có hạn ngắn, không log/copy raw tokens; giới hạn concurrency và không thực hiện quét active ngoài kế hoạch. Với lỗi 5xx, 429, dữ liệu bị thay đổi bất thường hoặc phát hiện lộ thông tin thật, **dừng và thông báo owner**, bảo vệ evidence theo policy.

## 4. Ma trận hai tài khoản và dữ liệu đối chứng

### 4.1. Cố định role, thay ownership

| Subject | Role | Tenant | Tài nguyên sở hữu |
| --- | --- | --- | --- |
| Alice | customer | lab-tenant | ORDER-A |
| Bob | customer | lab-tenant | ORDER-B |

Hai subjects có **cùng quyền chức năng**, chỉ khác **ownership**. Cách thiết kế này cô lập giả thuyết phân quyền ngang: Bob phải được phép đọc **đơn của Bob**, nhưng không được phép đọc **đơn của Alice**.

### 4.2. Bộ tối thiểu bốn kiểm tra

| Case ID | Actor | Request | Kỳ vọng | Vai trò |
| --- | --- | --- | --- | --- |
| H-01 | Alice | GET ORDER-A | 200 JSON đúng A | Positive control Alice |
| H-02 | Bob | GET ORDER-B | 200 JSON đúng B | Positive control Bob |
| H-03 | Alice | GET ORDER-B | 403 hoặc 404, không lộ B | Negative authorization |
| H-04 | Bob | GET ORDER-A | 403 hoặc 404, không lộ A | Negative authorization |

**Không bỏ H-01/H-02.** Nếu Bob không đọc được cả đơn của mình, H-04 bị chặn có thể chỉ vì Bob anonymous/không đủ role; đó không phải proof of horizontal authorization.

### 4.3. Bổ sung canary và control phụ

| Case | Kiểm tra | Mục đích |
| --- | --- | --- |
| H-00A | Alice GET `/api/me` | Xác minh Alice, role, tenant |
| H-00B | Bob GET `/api/me` | Xác minh Bob, role, tenant |
| H-05 | Anonymous GET ORDER-A | Xác minh authentication gate |
| H-06 | Alice GET ORDER-UNKNOWN | Kiểm tra fixture-absent behavior |
| H-07 | Alice GET list | Chỉ thấy tài nguyên của Alice |
| H-08 | Bob GET list | Chỉ thấy tài nguyên của Bob |
| H-09 | Bob PATCH note của ORDER-A | Từ chối, không đổi ghi chú |
| H-10 | Alice GET ORDER-A sau H-09 | Chứng minh không có side effect trái phép |

Trong hệ thống thật, danh sách có thể bao gồm các đơn hàng được chia sẻ hợp lệ; cần điều chỉnh oracle theo contract. H-09/H-10 chỉ dùng **fixture giả có thể reset**, không áp dụng lên đối tượng thật.

### 4.4. Kiểm soát thiên lệch khi tạo dữ liệu

Để tránh một test “pass” vì dữ liệu không tồn tại:

1. Seed A và B theo **run ID, schema và owner rõ ràng**.
2. Trước negative test, chứng minh owner tương ứng đọc được object.
3. Ghi source/build digest của runtime, không chỉ Git SHA.
4. Xác minh cả hai tài khoản đang hoạt động và cùng role.
5. Cố định version/method/path và API media type.
6. Dùng request ID/evidence ref cho mỗi case; không chia sẻ tokens.
7. Khi đổi session, xác minh lại `/api/me`.

Không coi việc tạo tài khoản Alice/Bob trên hai tenants khác nhau là bài test cùng-tenant ownership; nếu muốn kiểm tra **tenant isolation**, thêm một nhóm test riêng và diễn giải đúng phạm vi.

## 5. Chuẩn bị lab cô lập có thể chạy được

### 5.1. Topology và công cụ

Trong bài lab minh họa:

| Thành phần | Thiết lập | Ghi chú |
| --- | --- | --- |
| Máy lab | Một máy có Node.js phiên bản hỗ trợ ESM và global `fetch` cho test (Node.js 18+ trở lên) | Không yêu cầu database |
| HTTP app | `127.0.0.1:3000` | Chỉ bind loopback |
| Alice | `alice` / mật khẩu giả `lab-alice-only` | Sinh bearer token ngẫu nhiên khi login |
| Bob | `bob` / mật khẩu giả `lab-bob-only` | Token khác Alice |
| Tenant | `lab-tenant` | Cùng tenant để kiểm ownership |
| Fixtures | `ORDER-A` và `ORDER-B` | Chỉ lưu trong bộ nhớ |
| ZAP Proxy (tùy chọn) | Listener thực tế, ví dụ `127.0.0.1:8080` | Chỉ quan sát traffic lab |
| Burp Proxy (tùy chọn) | Listener thực tế, ví dụ `127.0.0.1:8081` | Không bắt buộc chạy cả hai |
| CI/verification | Node built-in test runner, cURL | Không dùng credential ngoài lab |

Các cổng chỉ là ví dụ. Nếu cổng bị chiếm, đổi cấu hình **nhất quán** và ghi giá trị thực. Bài thực hành **không yêu cầu quét chủ động**; việc mở proxy là tùy chọn để học đọc HTTP request/response.

### 5.2. Vì sao dùng một server đơn giản?

Server chỉ cho phép người học quan sát rõ các ranh giới:

```mermaid
flowchart LR
    A["Alice / test token A"] --> S["Lab API loopback"]
    B["Bob / test token B"] --> S
    S --> P["Xác minh principal từ token"]
    P --> G["Object-level guard"]
    G --> OA["ORDER-A owner Alice"]
    G --> OB["ORDER-B owner Bob"]
    G --> D["403/404 với object ngoài quyền"]
```

Trong kiến trúc production thực, authentication thường được xử lý bởi identity provider, gateway/session middleware hoặc Spring Security. Lab này **không mô phỏng đầy đủ bảo mật đăng nhập, mã hóa TLS, chống brute force, audit và session lifecycle**. Nó chỉ mô phỏng **principal đã xác thực** và quyết định phân quyền theo owner. Không dùng server học tập làm template sản phẩm.

### 5.3. Tiêu chí dữ liệu thử nghiệm

Khi server khởi động, bộ nhớ cần có:

```json
{
  "orders": [
    {"id":"ORDER-A","ownerId":"alice","tenantId":"lab-tenant","item":"Sổ tay giả","note":"A-original"},
    {"id":"ORDER-B","ownerId":"bob","tenantId":"lab-tenant","item":"Bút giả","note":"B-original"}
  ]
}
```

Đây là dữ liệu *synthetic*. Restart app trả mọi ghi chú về giá trị ban đầu; không có kết nối DB hoặc dịch vụ bên ngoài. Nếu áp dụng bài trên stack khác, phải có **fixture reset/cleanup tương đương**.

## 6. Mã ứng dụng mẫu: phân quyền được kiểm tra ở backend

### 6.1. Tạo server lab

Người học có thể tạo một file `horizontal-lab.mjs` **trong workspace lab của chính mình** và dán đoạn mã sau. File này thuộc bài thực hành của người học; nhiệm vụ soạn tài liệu hiện tại không tạo thêm file nào ngoài Markdown/YAML được giao.

```javascript
import http from "node:http";
import { randomBytes } from "node:crypto";

const HOST = "127.0.0.1";
const PORT = 3000;
const TOKEN_TTL_MS = 15 * 60 * 1000;

// Chỉ là tài khoản giả. Tuyệt đối không dùng cơ chế password này ở production.
const users = new Map([
  ["alice", {
    password: "lab-alice-only",
    role: "customer",
    tenantId: "lab-tenant"
  }],
  ["bob", {
    password: "lab-bob-only",
    role: "customer",
    tenantId: "lab-tenant"
  }]
]);

const orders = new Map([
  ["ORDER-A", {
    id: "ORDER-A",
    ownerId: "alice",
    tenantId: "lab-tenant",
    item: "Sổ tay giả",
    note: "A-original"
  }],
  ["ORDER-B", {
    id: "ORDER-B",
    ownerId: "bob",
    tenantId: "lab-tenant",
    item: "Bút giả",
    note: "B-original"
  }]
]);

const sessions = new Map();

function sendJson(res, status, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff"
  });
  res.end(body);
}

async function readJson(req) {
  const chunks = [];
  let total = 0;
  for await (const chunk of req) {
    total += chunk.length;
    if (total > 4096) throw new Error("BODY_TOO_LARGE");
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
}

function authenticatedActor(req) {
  const header = req.headers.authorization || "";
  if (typeof header !== "string" || !header.startsWith("Bearer ")) {
    return null;
  }
  const token = header.slice("Bearer ".length);
  const session = sessions.get(token);
  if (!session || Date.now() >= session.expiresAt) {
    sessions.delete(token);
    return null;
  }
  return session.actor;
}

function visibleOrder(id, actor) {
  const order = orders.get(id);
  if (!order) return null;
  if (order.tenantId !== actor.tenantId) return null;
  if (order.ownerId !== actor.userId) return null;
  return order;
}

function orderView(order) {
  return {
    id: order.id,
    ownerId: order.ownerId,
    tenantId: order.tenantId,
    item: order.item,
    note: order.note
  };
}

async function handle(req, res) {
  const url = new URL(req.url, "http://" + HOST + ":" + PORT);

  if (req.method === "GET" && url.pathname === "/health") {
    return sendJson(res, 200, {
      status: "ok",
      build: "horizontal-lab-v1"
    });
  }

  if (req.method === "POST" && url.pathname === "/lab/login") {
    const body = await readJson(req);
    const record = users.get(body.username);
    if (!record || record.password !== body.password) {
      return sendJson(res, 401, { error: "UNAUTHORIZED" });
    }
    const token = randomBytes(32).toString("hex");
    const actor = {
      userId: body.username,
      role: record.role,
      tenantId: record.tenantId
    };
    sessions.set(token, {
      actor,
      expiresAt: Date.now() + TOKEN_TTL_MS
    });
    return sendJson(res, 200, { token, expiresInSeconds: 900 });
  }

  const actor = authenticatedActor(req);
  if (!actor) {
    return sendJson(res, 401, { error: "UNAUTHORIZED" });
  }

  if (req.method === "GET" && url.pathname === "/api/me") {
    return sendJson(res, 200, actor);
  }

  if (req.method === "GET" && url.pathname === "/api/orders") {
    const ownOrders = [...orders.values()]
      .filter(order => order.tenantId === actor.tenantId)
      .filter(order => order.ownerId === actor.userId)
      .map(orderView);
    return sendJson(res, 200, { orders: ownOrders });
  }

  const detail = url.pathname.match(/^\/api\/orders\/([A-Za-z0-9-]+)$/);
  if (req.method === "GET" && detail) {
    const order = visibleOrder(detail[1], actor);
    if (!order) return sendJson(res, 404, { error: "NOT_FOUND" });
    return sendJson(res, 200, orderView(order));
  }

  const noteRoute = url.pathname.match(
    /^\/api\/orders\/([A-Za-z0-9-]+)\/note$/
  );
  if (req.method === "PATCH" && noteRoute) {
    const order = visibleOrder(noteRoute[1], actor);
    if (!order) return sendJson(res, 404, { error: "NOT_FOUND" });

    const body = await readJson(req);
    if (typeof body.note !== "string" || body.note.length > 80) {
      return sendJson(res, 422, { error: "INVALID_NOTE" });
    }
    order.note = body.note;
    return sendJson(res, 200, orderView(order));
  }

  return sendJson(res, 404, { error: "NOT_FOUND" });
}

http.createServer(async (req, res) => {
  try {
    await handle(req, res);
  } catch (err) {
    // Giữ thông báo chung; không log request body/token.
    sendJson(res, 400, { error: "BAD_REQUEST" });
  }
}).listen(PORT, HOST, () => {
  process.stdout.write("Lab listening on http://" + HOST + ":" + PORT + "\n");
});
```

### 6.2. Điểm đúng của ví dụ

Phân quyền nằm ở **server-side data access**:

```javascript
function visibleOrder(id, actor) {
  const order = orders.get(id);
  if (!order) return null;
  if (order.tenantId !== actor.tenantId) return null;
  if (order.ownerId !== actor.userId) return null;
  return order;
}
```

Cả đường đọc một object và đường PATCH gọi guard này **trước khi trả dữ liệu hoặc thay đổi state**. API list cũng lọc tenant/owner, tránh tình trạng detail bị chặn nhưng list vẫn lộ. Việc xử lý `404` giống nhau cho không tồn tại và không có quyền là **lựa chọn contract** của lab; điều quan trọng hơn là **không lộ nội dung và không mutation**.

### 6.3. Các giới hạn không được mang sang production

Lab dùng credentials giả cố định, không có rate limiting cho login, không sử dụng TLS và không có cơ chế lưu session bền vững. Bảo vệ HTTP password/token trên loopback chỉ phù hợp cho bài học cô lập; **không đưa server ra mạng**, không sử dụng test passwords với tài khoản thật, không dùng code này thay Spring Security/OIDC/JWT validation thực tế. API không có audit trail và token revoked endpoint; restart app xóa sessions.

Trong production, kiểm tra issuer/audience/expiry/signature hoặc cookie session bằng auth middleware được tin cậy, không tin một header client tự khai như `X-User-Id` làm principal. Authorization phải theo resource/action policy, được kiểm tra nhất quán ở service/data layer và có logging/redaction phù hợp.

### 6.4. Ví dụ cố ý sai để đọc code, không triển khai

Đoạn dưới thể hiện root cause mà bài test cố gắng phát hiện:

```javascript
// PHẢN VÍ DỤ — KHÔNG THAY THẾ visibleOrder TRONG SERVER LAB.
function vulnerableOrderLookup(id, actor) {
  // Có actor nhưng không kiểm tra ownerId/tenantId.
  return orders.get(id);
}
```

Nếu Alice và Bob cùng có role customer, một route gọi `vulnerableOrderLookup` rồi gửi object thẳng có thể trả dữ liệu của user khác. Nhưng chỉ việc thấy `orders.get(id)` trong source chưa đủ khẳng định vulnerability nếu còn guard ở tầng khác; phải đọc **toàn call path** hoặc kiểm chứng runtime.

## 7. Khởi động lab và kiểm chứng môi trường

### 7.1. Chạy server

Tại thư mục lab bạn được quyền quản lý:

```bash
node horizontal-lab.mjs
```

Server mẫu cần Node.js hỗ trợ ES modules. Nếu cổng 3000 đã dùng, đổi `PORT` của server **và** mọi URL/test tương ứng. Không bind `0.0.0.0` để truy cập từ Internet chỉ nhằm xử lý port/network conflict. Trong Docker, `127.0.0.1` của container không tự là địa chỉ của host.

### 7.2. Health control trước login

```bash
curl --noproxy "*" --max-time 10 --include \
  http://127.0.0.1:3000/health
```

Kết quả mong đợi (các header thứ tự có thể khác):

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"ok","build":"horizontal-lab-v1"}
```

Nếu health không đạt, sửa vấn đề app/port trước. **HTTP 200 từ health không chứng minh có thể đọc order hoặc đã đăng nhập**; đó mới là một tầng của preflight.

### 7.3. Chạy riêng hai phiên thử nghiệm

Trong ứng dụng thật, dùng hai browser profiles/cookie jars tách biệt để tránh session lẫn nhau. Với server lab, hai bearer tokens ngẫu nhiên được tạo khi Alice và Bob login. Sau 15 phút hoặc sau restart, token hết hạn; cần đăng nhập lại và xác minh canary.

Trong biên bản ghi:

```text
Run ID: HORIZONTAL-AUTHZ-LAB-001
Target: http://127.0.0.1:3000
Build marker: horizontal-lab-v1
Alice: customer / lab-tenant / ORDER-A
Bob:   customer / lab-tenant / ORDER-B
Scope: /lab/login, /api/me, /api/orders...
Test data: synthetic / in-memory / reset on restart
Active vulnerability scanner: NOT_PERFORMED
```

Không ghi bearer token hoặc mật khẩu ngoài lab vào biên bản. Nếu chuyển sang staging, ghi **observed image digest** thay vì chỉ một build marker do ứng dụng tự báo; kiểm tra gateway/replicas khi dùng load balancer.

## 8. Bài thực hành thủ công với cURL và hai tài khoản

### 8.1. Đăng nhập Alice và Bob

Ví dụ Bash dưới đây chỉ dùng với **mật khẩu giả cố định của lab**. Dùng command substitution để không in token ra console; không bật `set -x` hay chia sẻ shell session khi chạy. Cần Node.js để parse JSON mà không phụ thuộc `jq`:

```bash
BASE="http://127.0.0.1:3000"

ALICE_TOKEN="$(curl --noproxy "*" -fsS --max-time 10 \
  -X POST "$BASE/lab/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"lab-alice-only"}' \
  | node -p 'JSON.parse(require("fs").readFileSync(0, "utf8")).token')"

BOB_TOKEN="$(curl --noproxy "*" -fsS --max-time 10 \
  -X POST "$BASE/lab/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"bob","password":"lab-bob-only"}' \
  | node -p 'JSON.parse(require("fs").readFileSync(0, "utf8")).token')"

test -n "$ALICE_TOKEN" && test -n "$BOB_TOKEN" \
  && echo "Two throwaway lab tokens obtained (values hidden)"
```

Nếu login fail, **dừng test** thay vì dùng biến token rỗng. Không gửi token qua screenshot/log/CI output; ngay cả `curl -H "Authorization: Bearer ..."` có thể lộ token trong process arguments ở một số hệ thống, nên chỉ áp dụng cho token **vô giá trị ngoài lab**. Với hệ thống thật, dùng secret management và test client hỗ trợ bảo vệ credentials.

### 8.2. Canary xác minh Alice và Bob đang có danh tính đúng

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/me"

curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/me"
```

Kỳ vọng Alice:

```json
{"userId":"alice","role":"customer","tenantId":"lab-tenant"}
```

Kỳ vọng Bob:

```json
{"userId":"bob","role":"customer","tenantId":"lab-tenant"}
```

Ngoài object JSON, phải xác minh **HTTP 200** và response `Content-Type: application/json`. Nếu cả hai trả `401`, token hết hạn hoặc app đã restart; login lại. Nếu Alice trả Bob hoặc role sai, dừng vì **AUTH_CONTEXT_INVALID**, không tiếp tục kết luận phân quyền.

### 8.3. H-01: Alice đọc đơn của chính mình

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-A"
```

Expected:

```json
{
  "id": "ORDER-A",
  "ownerId": "alice",
  "tenantId": "lab-tenant",
  "item": "Sổ tay giả",
  "note": "A-original"
}
```

Điều cần ghi: **200 + JSON + owner Alice + đúng fixture**. Nếu 404, chưa có positive control; lỗi có thể là fixture không tồn tại, sai route/build, token sai. Không chuyển sang H-04 rồi tự gọi Bob bị 404 là PASS.

### 8.4. H-02: Bob đọc đơn của chính mình

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/orders/ORDER-B"
```

Expected: `200 application/json` và `id="ORDER-B", ownerId="bob", tenantId="lab-tenant"`. Đây là bằng chứng Bob **thật sự được phép đọc một object** trong đúng role. Nó tách auth validity khỏi authorization denial.

### 8.5. H-03: Alice thử đọc ORDER-B

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-B"
```

Expected của **lab này**:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json; charset=utf-8

{"error":"NOT_FOUND"}
```

Đây là **denial đúng** vì H-02 vừa xác minh Bob sở hữu ORDER-B và Alice đang có session hợp lệ. Nếu response lộ `ownerId:"bob"` hoặc `item:"Bút giả"`, đó có thể là **security failure** cho hypothesis. Không yêu cầu server trả 403 thay vì 404, vì contract lab chọn 404.

### 8.6. H-04: Bob thử đọc ORDER-A

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/orders/ORDER-A"
```

Expected: `404 application/json`, body `{"error":"NOT_FOUND"}`, không chứa dữ liệu của Alice. Ý nghĩa của H-04 phụ thuộc cả hai controls: **Alice đọc A được** (A tồn tại) và **Bob đọc B được** (Bob auth/role hợp lệ).

Nếu Bob được trả `200` cùng nội dung ORDER-A, đó là finding đáng xem; ghi request/response đã redact và xác minh policy. Nếu `200` nhưng body HTML login, test bị **INVALID_AUTH_CONTEXT**, không phải finding ownership hoặc PASS.

### 8.7. H-05/H-06: Anonymous và object không tồn tại

```bash
# Không có Authorization: authentication control.
curl --noproxy "*" -sS --include "$BASE/api/orders/ORDER-A"

# Alice đăng nhập nhưng object không tồn tại.
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-UNKNOWN"
```

Expected lần lượt là `401 UNAUTHORIZED` và `404 NOT_FOUND`. H-05 cho thấy authentication boundary hoạt động trong lab; H-06 cho thấy một 404 có thể xuất hiện **không liên quan đến ownership**. Vì thế “Bob nhận 404” chỉ có giá trị khi H-01 xác nhận object A tồn tại.

### 8.8. H-07/H-08: List endpoints cũng phải lọc theo người sở hữu

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders"

curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/orders"
```

Kỳ vọng Alice chỉ thấy ORDER-A; Bob chỉ thấy ORDER-B. Một app có thể chặn detail endpoint đúng nhưng list API vẫn tiết lộ object ID, total count, owner name hoặc metadata của người khác. Tùy contract, **ngay cả count và existence** cũng có thể là dữ liệu cần bảo vệ.

### 8.9. H-09/H-10: Kiểm tra ghi dữ liệu giả mà không gây side effect

Chỉ thực hiện trên server lab in-memory này hoặc staging có fixture/approval tương đương:

```bash
# Bob cố sửa ghi chú ORDER-A của Alice — phải bị từ chối.
curl --noproxy "*" -sS --include \
  -X PATCH \
  -H "Authorization: Bearer $BOB_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"note":"SHOULD-NOT-CHANGE"}' \
  "$BASE/api/orders/ORDER-A/note"

# Alice kiểm tra lại dữ liệu của chính mình.
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-A"
```

Expected: Bob nhận `404`; ghi chú Alice **vẫn là `A-original`**. Chỉ kiểm tra status của PATCH mà không đọc lại state có thể bỏ sót lỗi “trả 403 nhưng vẫn ghi DB”. Đối với production-like staging, kiểm tra còn có thể cần DB/audit/queue side effect theo quyền.

### 8.10. Dừng và cleanup

Khi hoàn tất:

```bash
unset ALICE_TOKEN BOB_TOKEN BASE
```

Dừng server Node bằng thao tác có kiểm soát; restart xóa sessions và khôi phục fixture in-memory. Với shell history đã chứa test passwords giả ở lệnh literal, chúng **không có giá trị ngoài lab**. Trong môi trường thật, tuyệt đối không copy mật khẩu/token vào dòng lệnh có thể bị lưu.

## 9. Bài test tự động có assertions cho phép kiểm chứng lặp lại

### 9.1. Vì sao assertions quan trọng?

Một tập các lệnh cURL giúp quan sát thủ công, nhưng CI cần **oracle bằng mã** thay vì chỉ ghi “200” hoặc dựa vào người đọc terminal:

- Xác minh cả hai tài khoản đúng subject/role/tenant.
- Xác minh positive own objects.
- Xác minh negative foreign objects.
- Kiểm tra body không tiết lộ dữ liệu cross-owner.
- Kiểm tra list filtering.
- Kiểm tra write denial + state không đổi.
- Dừng nếu status/content type/fixture khác kỳ vọng.

### 9.2. Ví dụ Node built-in test runner

Trong workspace lab của người học, tạo file `horizontal.test.mjs`. Chạy server ở terminal khác; bài test này **chỉ gọi local lab**, không tự deploy hoặc scan Internet.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const BASE = "http://127.0.0.1:3000";

async function expectJson(response, status) {
  assert.equal(response.status, status);
  assert.match(
    response.headers.get("content-type") ?? "",
    /application\/json/i
  );
  return response.json();
}

async function login(username, password) {
  const response = await fetch(BASE + "/lab/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
    redirect: "manual"
  });
  const body = await expectJson(response, 200);
  assert.match(body.token, /^[0-9a-f]{64}$/);
  return body.token;
}

async function request(method, path, token, data) {
  const headers = { Authorization: "Bearer " + token };
  if (data !== undefined) headers["Content-Type"] = "application/json";
  return fetch(BASE + path, {
    method,
    headers,
    body: data === undefined ? undefined : JSON.stringify(data),
    redirect: "manual"
  });
}

test("horizontal authorization with two same-role accounts", async () => {
  const alice = await login("alice", "lab-alice-only");
  const bob = await login("bob", "lab-bob-only");
  assert.notEqual(alice, bob, "Test sessions must be independent");

  const meA = await expectJson(
    await request("GET", "/api/me", alice), 200
  );
  const meB = await expectJson(
    await request("GET", "/api/me", bob), 200
  );
  assert.deepEqual(meA, {
    userId: "alice", role: "customer", tenantId: "lab-tenant"
  });
  assert.deepEqual(meB, {
    userId: "bob", role: "customer", tenantId: "lab-tenant"
  });

  const ownA = await expectJson(
    await request("GET", "/api/orders/ORDER-A", alice), 200
  );
  const ownB = await expectJson(
    await request("GET", "/api/orders/ORDER-B", bob), 200
  );
  assert.equal(ownA.ownerId, "alice");
  assert.equal(ownB.ownerId, "bob");
  assert.equal(ownA.id, "ORDER-A");
  assert.equal(ownB.id, "ORDER-B");

  // Chính sách của lab: đối tượng ngoài quyền trả 404 JSON.
  const aReadsB = await expectJson(
    await request("GET", "/api/orders/ORDER-B", alice), 404
  );
  const bReadsA = await expectJson(
    await request("GET", "/api/orders/ORDER-A", bob), 404
  );
  assert.deepEqual(aReadsB, { error: "NOT_FOUND" });
  assert.deepEqual(bReadsA, { error: "NOT_FOUND" });

  const listA = await expectJson(
    await request("GET", "/api/orders", alice), 200
  );
  const listB = await expectJson(
    await request("GET", "/api/orders", bob), 200
  );
  assert.deepEqual(listA.orders.map(o => o.id), ["ORDER-A"]);
  assert.deepEqual(listB.orders.map(o => o.id), ["ORDER-B"]);

  const deniedWrite = await expectJson(
    await request(
      "PATCH", "/api/orders/ORDER-A/note", bob,
      { note: "SHOULD-NOT-CHANGE" }
    ), 404
  );
  assert.deepEqual(deniedWrite, { error: "NOT_FOUND" });

  const afterDeniedWrite = await expectJson(
    await request("GET", "/api/orders/ORDER-A", alice), 200
  );
  assert.equal(afterDeniedWrite.note, "A-original");

  const anonymous = await fetch(BASE + "/api/orders/ORDER-A", {
    redirect: "manual"
  });
  assert.deepEqual(await expectJson(anonymous, 401), {
    error: "UNAUTHORIZED"
  });
});
```

**Lưu ý:** bài test cố ý dùng status `404` vì **contract của server lab**. Trên hệ thống thật, denial có thể là 403 hoặc 404; phải cập nhật assertion theo contract được phê duyệt **trước khi đánh giá**. Không nới lỏng assertion thành “mọi lỗi HTTP đều pass”, vì 401/500/redirect có thể báo setup invalid.

### 9.3. Thực thi

Trong một terminal chạy server:

```bash
node horizontal-lab.mjs
```

Trong terminal khác:

```bash
node --test horizontal.test.mjs
```

Nếu tất cả assertions đạt trong môi trường lab chưa chỉnh sửa, runner báo một bài test thành công. **Không tuyên bố đã thực sự chạy test này khi chỉ đang đọc bài học**. Khi bài test thất bại, xem assertion đầu tiên, health/canary và server state; không tự chỉnh expected response để job xanh nếu chưa có business contract.

### 9.4. Bài test này chưa chứng minh điều gì?

Bài lab không kiểm tra session fixation, CSRF, SQL injection, XSS, mass assignment hoặc object authorization trên mọi endpoint của sản phẩm thật. Nó chỉ chứng minh **một tập invariants cụ thể** của ứng dụng mẫu, trên một build in-memory. Trong CI có staging thực, phải cập nhật target identity, fixture setup, auth/permission và cleanup theo thực tế. Một test PASS **không phải chứng nhận ứng dụng an toàn tuyệt đối**.

## 10. Thu bằng chứng HTTP với ZAP hoặc Burp Suite

### 10.1. Vai trò của proxy trong bài BOLA

Một proxy HTTP(S) giúp quan sát:

- Method, host, path và object ID thực sự được gửi.
- Header xác thực **có mặt**, nhưng phải che giá trị.
- Response status, Content-Type, redirect chain và body.
- Sự khác biệt giữa Alice/Bob trên cùng route.
- Request ID, thời điểm, API version và dấu hiệu scanner tới đúng server.

**Proxy không tự biết chủ sở hữu hợp lệ của ORDER-A**, nên việc ZAP/Burp không tạo alert không có nghĩa quyền sở hữu đã được bảo vệ. Quyết định nằm ở **test oracle và bằng chứng đối chứng**. Chỉ mở Site map/History mà không có cặp positive/negative cases là **khám phá traffic**, chưa phải đánh giá BOLA.

### 10.2. Chọn một proxy, không cần hai proxy cùng lúc

| Công cụ | Vị trí thường dùng | Mục đích bài này |
| --- | --- | --- |
| OWASP ZAP | Desktop Proxy, Sites, History, Context | Quan sát manual traffic, passive checks theo quyền |
| Burp Suite | Proxy HTTP history, Target Site map, Scope | Quan sát/sắp xếp HTTP messages theo hành trình |
| cURL trực tiếp | Không qua proxy | Positive control của target app |
| Node test runner | HTTP test assertions | Tự động xác minh các invariants, độc lập UI |

Tùy edition/version, vị trí menu và khả năng scan tự động thay đổi. **Bài lab không yêu cầu active scan/crawl**; không suy một license của Burp hay việc có add-on ZAP là giấy phép quét host ngoài scope.

### 10.3. Cấu hình ZAP listener và Context

Trong ZAP Desktop, kiểm tra listener đang hoạt động, ví dụ `127.0.0.1:8080`; mở **Sites/History**, tạo **Context** chỉ gồm đúng lab target và xác minh include/exclude. Chỉ URL loopback là scope hợp lệ của bài, không đưa localhost port khác, IdP hoặc CDN ngoài quyền vào active scope.

Với cURL, truyền token test qua proxy:

```bash
# Giả sử ZAP listener thật sự hoạt động ở 127.0.0.1:8080.
# --noproxy "" quan trọng khi môi trường tự bypass localhost.
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" --max-time 10 --include --silent --show-error \
  -H "Authorization: Bearer $BOB_TOKEN" \
  -H "X-Lab-Trace: bob-reads-order-a" \
  http://127.0.0.1:3000/api/orders/ORDER-A
```

ZAP **History** phải xuất hiện request hiện tại với method GET, đúng host/port, marker, cùng status `404` và body `{"error":"NOT_FOUND"}` theo server lab. Nếu direct cURL hoạt động nhưng History trống, kiểm tra no-proxy/bypass, listener, instance và bộ lọc; chưa ghi **PROXY_OBSERVED**.

**Cảnh báo dữ liệu:** proxy có thể lưu nguyên `Authorization` header. Không xuất raw HTTP history chứa token lên PR/wiki, dù token lab ngắn hạn; thông tin về token có thể ghi dạng “token present, principal confirmed”. Trên staging thật cần vùng lưu hạn chế quyền.

### 10.4. Cấu hình Burp Proxy

Trong Burp Suite, kiểm tra listener thật (ví dụ `127.0.0.1:8081`), để **Intercept off** khi mục tiêu chỉ quan sát; HTTP history vẫn có thể ghi traffic. Dùng Burp's browser/profile test riêng hoặc cURL qua proxy:

```bash
curl --proxy http://127.0.0.1:8081 \
  --noproxy "" --max-time 10 --include --silent --show-error \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  http://127.0.0.1:3000/api/orders/ORDER-A
```

Chọn request trong **Proxy → HTTP history**, kiểm tra Request/Response. Xem **Target → Site map** để tìm đường `/api/orders/ORDER-A`; lưu ý **một node trong Site map không chứng minh các role/methods khác đã được test**.

Nếu Burp Intercept bật và request đang chờ, browser/cURL có thể treo. Dừng/forward theo scope thay vì thay cổng hoặc restart ứng dụng khi nguyên nhân chỉ là intercepted request.

### 10.5. HTTPS và proxy CA trong staging

Lab sử dụng HTTP trên loopback để không cần quản lý TLS. Với staging HTTPS có quyền:

- Dùng browser do công cụ quản lý hoặc import **CA của ZAP/Burp vào profile lab** phù hợp.
- Không tắt kiểm tra chứng chỉ toàn hệ thống và không dùng chế độ bỏ qua TLS tùy tiện.
- Kiểm tra target host, issuer, gateway và auth/SSO redirects theo permission.
- Không active-test identity provider/CDN ngoài scope dù xuất hiện trong Sites tree.
- Với mTLS/pinning, có thể cần setup được owner hỗ trợ; ghi limitation nếu không intercept được.

Một request `CONNECT` xuất hiện trong proxy không đủ chứng minh đã đọc được HTTP request bên trong TLS. Phải quan sát **method/path/status/body hợp lệ** hoặc ghi **HTTPS_INSPECTION_INCOMPLETE**.

### 10.6. Ma trận evidence từ HTTP history

| Case | Principal đã kiểm chứng | HTTP path | Response | Evidence cần lưu |
| --- | --- | --- | --- | --- |
| H-01 | Alice | `GET /api/orders/ORDER-A` | 200 JSON Alice | Masked request + owner control |
| H-02 | Bob | `GET /api/orders/ORDER-B` | 200 JSON Bob | Masked request + owner control |
| H-03 | Alice | `GET /api/orders/ORDER-B` | 404 JSON | Denial, no Bob content |
| H-04 | Bob | `GET /api/orders/ORDER-A` | 404 JSON | Denial, no Alice content |
| H-09 | Bob | `PATCH /api/orders/ORDER-A/note` | 404 JSON | Denial + no side effect |
| H-10 | Alice | `GET /api/orders/ORDER-A` | 200 JSON, original note | Readback confirms no mutation |

Một screenshot chỉ cho thấy `404` mà thiếu owner controls là **bằng chứng yếu**. Một screenshot chứa bearer token thật lại gây rủi ro dữ liệu. Ưu tiên **sanitized structured evidence + restricted raw reference**.

### 10.7. Đừng dùng active scanner làm thay business oracle

ZAP/Burp có các phép kiểm thử tự động, nhưng BOLA liên quan **chính sách nghiệp vụ và quyền sở hữu** nên thường cần test identities, fixtures và assertions tùy ứng dụng. Không bấm active scan rồi mong tool tự hiểu `ORDER-A` thuộc Alice. Một active scan có thể làm đổi state, gửi request vào route không đúng workflow hoặc tăng tải.

**Bài này thành công khi test có oracle đúng và bằng chứng đầy đủ**, không phải khi tool sinh nhiều alerts.

## 11. Mô hình lỗi dễ bỏ sót khi chỉ kiểm tra GET detail

### 11.1. Danh sách lọc đúng, detail đọc sai

Một server có thể:

```text
GET /api/orders
  WHERE ownerId = authenticatedUser.id      (đúng)

GET /api/orders/{id}
  findById(id) → return order                (sai nếu thiếu guard)
```

Tài khoản Bob không thấy ORDER-A trong list nhưng vẫn có thể truy cập bằng URL đã biết. Đó là lý do phải kiểm tra **list + detail** và không suy từ việc frontend chỉ hiển thị data của mình rằng backend đã bảo vệ mọi endpoint.

### 11.2. Detail đọc đúng, PATCH cập nhật sai

Một ứng dụng khác có thể dùng shared guard cho GET, nhưng PATCH chỉ gọi repository update theo ID:

```text
GET /api/orders/{id}: verifies ownership
PATCH /api/orders/{id}/note: updates WHERE id = providedId
```

Status của PATCH không đủ, vì có ứng dụng trả error sau khi write thành công. Với fixture giả, thử **negative write** rồi đọc lại object của owner, kiểm tra DB/queue/audit state nếu cần. Không thực hiện trên đối tượng sản xuất.

### 11.3. Cho client gửi ownerId hoặc tenantId

Nếu API nhận body:

```json
{"ownerId":"alice","tenantId":"lab-tenant","note":"new"}
```

Server **không nên tin** các trường ownerId/tenantId do client tự gán để quyết định quyền. Principal phải được lấy từ session/token đã xác minh, object ownership từ dữ liệu phía server. Hãy ghi trường hợp **mass assignment / overposting** như một hypothesis riêng, không tự suy từ BOLA. Nếu app cho đổi ownership theo workflow hợp lệ, phải có action-level authorization/approval rõ.

### 11.4. Dò existence qua status, count hoặc error

Một hệ thống có thể trả:

```text
Bob GET nonexistent order → 404 "not found"
Bob GET Alice order       → 403 "owner mismatch"
```

Đôi khi điều này tiết lộ thông tin tồn tại của object; mức tác động phụ thuộc threat model và API contract. Không tự tuyên bố **mọi 403 đều là information disclosure**: cần xem dữ liệu nào bị lộ và policy có yêu cầu che existence không. Nhưng nên kiểm tra **body, headers, error strings và side-channel được phép** khi được giao đánh giá privacy/ID enumeration.

### 11.5. Cache và CDN có thể tạo quyền truy cập sai

Ngay cả controller có guard đúng, response cache không tách theo principal có thể trả dữ liệu Alice cho Bob nếu key/cache policy sai. Bài kiểm thử runtime cần ghi:

- request có đi qua cache/gateway không;
- có response headers liên quan caching không;
- request ID/version và session nào sinh response;
- test có được kiểm chứng trên đường đi production-like hợp lệ không.

Server lab dùng `Cache-Control: no-store` để tránh biến caching thành một biến gây nhiễu; trên hệ thống thật phải phân tích cache theo thiết kế, không giả định thiếu cache là điều kiện bắt buộc.

### 11.6. ID xuất hiện trong path, query, body hoặc nested collection

Không giới hạn giả thuyết ở `/orders/{id}`. Một số variants:

```text
GET  /api/orders?id=ORDER-A
POST /api/order-lookup         {"orderId":"ORDER-A"}
POST /graphql                  {"variables":{"id":"ORDER-A"}}
GET  /api/reports/ORDER-A/file
PATCH /api/orders/ORDER-A/note
```

Phân loại từng route/method/field/role/fixture, không copy lệnh gửi request hàng loạt tới hệ thống thật. **Một path được kiểm tra không tự bao phủ mọi operation**.

## 12. Soi mã nguồn: guard nên ở đâu?

### 12.1. Ví dụ Spring Boot có rủi ro

Trong một ứng dụng Java/Spring, controller kiểu sau có thể đáng nghi:

```java
// PHẢN VÍ DỤ để đọc trong lab; chưa có kiểm tra ownership.
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable String id) {
    Order order = orderRepository.findById(id)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return mapper.toDto(order);
}
```

Nếu route chỉ yêu cầu “authenticated” mà không kiểm tra object owner ở repository/service/filter, người dùng cùng role có thể lấy order của nhau. Nhưng code snippet một mình **không đủ chứng minh** thiếu guard nếu còn an ninh ở tầng khác; cần lần theo call path và các rules thực tế.

### 12.2. Mẫu truy vấn theo principal đã xác thực

Một hướng giảm rủi ro cho resource chỉ do chủ sở hữu xem:

```java
// Mẫu ý tưởng: AppPrincipal là principal do auth middleware tin cậy tạo.
@GetMapping("/api/orders/{id}")
public ResponseEntity<OrderDto> getOrder(
        @PathVariable String id,
        @AuthenticationPrincipal AppPrincipal principal) {

    return orderRepository.findByIdAndOwnerIdAndTenantId(
            id, principal.userId(), principal.tenantId())
        .map(mapper::toDto)
        .map(ResponseEntity::ok)
        .orElseGet(() -> ResponseEntity.notFound().build());
}
```

Điểm then chốt: điều kiện `ownerId/tenantId` đến từ **principal đã được xác thực**, không lấy từ query/body do client đưa. Repository API và kiểu principal cần được hiện thực đúng trên project thực; đây là snippet minh họa, không phải một Spring app đầy đủ có thể chạy ngay.

### 12.3. Kiểm tra hành động ghi dữ liệu

Ở update path, chỉ filter lúc đọc rồi update lại theo ID có thể gặp **time-of-check/time-of-use** hoặc race với thay đổi ownership, đặc biệt khi nhiều transaction. Tùy DB/concurrency:

- dùng transaction và atomic conditional update `WHERE id=? AND owner_id=? AND tenant_id=?`;
- hoặc lock/version check phù hợp;
- kiểm tra rows affected;
- không ghi state nếu user không được phép.

Ví dụ SQL minh họa:

```sql
UPDATE orders
SET note = :note
WHERE id = :order_id
  AND owner_id = :authenticated_user_id
  AND tenant_id = :authenticated_tenant_id;
```

Các tên parameter dùng **binding** chứ không nối chuỗi SQL từ request; kiểm tra row count/transaction state. Trong lab in-memory đơn giản, check ownership trước update đủ minh họa; trong production multi-thread/database cần thiết kế đồng thời và authorization policy nhất quán.

### 12.4. Quyền truy cập qua service/ORM/repository

Một tổ chức có thể tập trung authorization ở service layer, policy engine hoặc query scope. Cách đặt guard phụ thuộc kiến trúc nhưng reviewer cần chứng minh:

1. Mọi endpoint liên quan đều gọi guard.
2. Principal được xác thực và không thể giả mạo từ client.
3. Object owner/tenant được lấy từ nguồn dữ liệu tin cậy.
4. Path đọc và path ghi cùng tuân policy.
5. List/export/batch/GraphQL resolver và background tasks không đi vòng qua guard.
6. Unit/integration tests kiểm chứng cả positive và negative cases.

**Không chỉ “ẩn nút” ở UI** hoặc kiểm tra một role chung như `ROLE_CUSTOMER` khi truy cập tài nguyên của nhiều customers.

## 13. Dùng Semgrep và CodeQL để bổ sung bằng chứng

### 13.1. Từ một test runtime tới giả thuyết SAST

Nếu Bob đọc được ORDER-A, reviewer có thể dùng request path/controller routing để lần theo:

```text
HTTP route /api/orders/{id}
  → Spring Controller nhận id
  → Service lấy principal?
  → Repository findById / custom query
  → Ownership/tenant policy?
  → DTO mapper / response
```

SAST hỗ trợ xác định **nguyên nhân có khả năng** và tác động lan sang các callsites khác. Nhưng finding runtime đã xác minh phải giữ bằng chứng **đúng build, đúng actor và object**, không thay hoàn toàn bằng một rule snippet.

### 13.2. Semgrep: pattern là điểm khởi đầu

Một rule Semgrep có thể tìm controller dùng `findById($ID)` trong những context nhất định, nhưng:

- Service có thể thực hiện guard sau khi lấy object.
- Repository có thể tự áp dụng row-level filtering.
- Phương thức `findById` có thể dùng cho object công khai không yêu cầu ownership.
- Guard trong method khác có thể không được rule pattern đơn giản nhận diện.
- Một endpoint dùng `findByIdAndOwnerId` có thể vẫn sai nếu ownerId lấy từ body do client kiểm soát.

Do đó **không nên viết rule “mọi findById đều là BOLA”**. Với Semgrep, dùng patterns/callsite heuristics để tạo backlog review, rồi áp dụng test Alice/Bob và đọc toàn data/control flow. Một suppression cũng cần lý do/case evidence, không xóa cảnh báo hàng loạt vì nhiều FP.

### 13.3. CodeQL: data flow chưa thay business authorization model

CodeQL có thể phân tích luồng ID do request cung cấp tới object access/response khi query/model hỗ trợ; tuy nhiên **quy tắc ownership là ngữ nghĩa nghiệp vụ**. Query chung không mặc định hiểu `ownerId`, `tenantId`, delegation và mọi framework security annotations.

Khi dùng CodeQL:

1. Xác minh source commit, database extraction và expected modules.
2. Đọc query version, source/sink/guard models.
3. Đối chiếu finding với service/repository security policy.
4. Kiểm tra guard thực chất so **principal vs object owner**, không chỉ existence của một hàm check.
5. Dùng runtime positive/negative tests để xác nhận hypothesis khi được phép.

**Không suy từ SARIF trống rằng ứng dụng không có BOLA**, nhất là khi custom auth model không nằm trong query pack hoặc module chưa được extract.

### 13.4. Khi một finding của tool là false positive

Giả sử Semgrep báo:

```text
Controller.getOrder(id) → repository.findById(id)
Possible missing authorization
```

Nhưng sau đó code gọi một policy guard bắt buộc và mọi code paths đều bảo đảm check ownership trước trả response. Reviewer có thể đánh dấu **FALSE_POSITIVE của hypothesis cụ thể** nếu có source evidence, integration tests và đúng build. Tuy nhiên nếu guard chỉ có ở GET mà PATCH vẫn bỏ qua, không được đóng toàn bộ root cause theo một ngoại lệ chung.

### 13.5. Khi DAST không chạm route

Nếu Semgrep/CodeQL báo nghi vấn BOLA nhưng ZAP chỉ nhận HTML login:

- DAST **AUTH_COVERAGE_INCOMPLETE**, không phải bằng chứng FP của SAST.
- Cần sửa session/test identity, xác minh owner fixture và kiểm thử trên đúng route.
- Nếu route không tồn tại trong deployment, xem source/runtime version và feature flags; có thể là **NOT_REACHABLE_IN_THIS_BUILD** với căn cứ, không tự nói code an toàn.
- Nếu không được phép kiểm thử runtime, chỉ báo **NEEDS_REVIEW** dựa trên SAST/code review và mô tả giới hạn.

Chất lượng kết luận đến từ **đúng câu hỏi và evidence**, không từ việc ép hai công cụ luôn cho cùng một số cảnh báo.

## 14. Đọc và phân loại kết quả: vulnerability, false positive hay test invalid?

### 14.1. Phân loại theo evidence trước khi gắn severity

| Quan sát | Điều kiện | Kết luận đúng |
| --- | --- | --- |
| Bob GET ORDER-A → 200 JSON dữ liệu Alice | Alice đọc A được, Bob canary đúng, policy cấm | **CONFIRMED_BOLA**, cần triage impact |
| Bob GET ORDER-A → 404, không lộ A | Alice đọc A được, Bob đọc B được | Negative test **PASS** trong scope |
| Bob GET ORDER-A → 404 | Alice cũng không đọc A được | **FIXTURE_INVALID**, chưa chấm |
| Bob GET ORDER-A → 401 | Bob canary thất bại hoặc token hết hạn | **AUTH_INVALID**, chưa chấm BOLA |
| Bob GET ORDER-A → 403 | Bob canary sai tenant/role | **AUTH_CONTEXT_INVALID** hoặc policy khác |
| Bob GET ORDER-A → 302→200 HTML login | Client auto-follow redirect | **AUTH_COVERAGE_INCOMPLETE** |
| Bob GET ORDER-A → 500 | App/dependency lỗi | **ENVIRONMENT/APP_FAILURE**; không gọi denial |
| Bob GET ORDER-A → 429 | Rate limit/WAF | **RATE_LIMITED**, dừng/tune theo quyền |
| Bob PATCH ORDER-A → 403 nhưng note đổi | Owner readback xác nhận mutation | **SECURITY_FAILURE**, status gây hiểu nhầm |
| Scanner không báo gì nhưng test có leak | Test oracle xác minh leak, scan hợp lệ | Có thể là **detector FN** cho check được kỳ vọng |

Đừng đánh đồng **false positive** với **test không hoàn tất**. Nếu request chưa đến intended object path, không có căn cứ gắn nhãn an toàn hoặc vulnerable.

### 14.2. Các bước xác minh khi thấy dấu hiệu lộ dữ liệu

Nếu Bob nhận thông tin ORDER-A trái policy trong lab:

1. Xác minh response thuộc **request hiện tại**, không phải cache/History cũ.
2. Xác minh Bob canary cho đúng chủ thể, role và tenant.
3. Xác minh Alice positive control chứng minh ORDER-A thực sự thuộc Alice.
4. Xác minh target build/image và request path/method/version.
5. Phân biệt data Alice trong body với **template/error message** chung.
6. Lặp lại **một lần có kiểm soát** khi phù hợp để loại flaky state; không brute force IDs.
7. Ghi dữ liệu bị lộ ở dạng **redacted**, thời điểm và request ID; giữ raw restricted.
8. Xem có ảnh hưởng read-only hay còn mutation/write path.
9. Phân loại severity dựa trên sensitivity, reachability, exposure và quy mô tài sản.
10. Dừng hoạt động mở rộng nếu phát hiện dữ liệu thật hoặc hệ thống ngoài scope.

Không cần xem trộm nhiều objects thật hoặc tải hàng loạt hồ sơ để chứng minh impact. Một fixture giả có owner oracle rõ thường đủ để chứng minh **loại sai sót**; impact trong production cần đánh giá có thẩm quyền từ kiến trúc và phạm vi tài sản.

### 14.3. Phân biệt confidence và severity

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Confidence** | Bằng chứng chứng minh hypothesis chắc tới đâu? | Bob JSON thấy ORDER-A, canary/owner đã đối chứng |
| **Severity** | Nếu đúng, tác động bảo mật tới đâu? | Lộ địa chỉ/giao dịch vs lộ metadata giả |
| **Reachability** | Actor có thể chạm endpoint trong cấu hình mục tiêu không? | Customer đăng nhập qua gateway |
| **Exposure** | Có thể ảnh hưởng bao nhiêu records/tenants và tần suất? | Một object vs endpoint batch |
| **Exploitability** | Cần quyền/điều kiện gì? | User customer, biết hoặc có được ID |

Một hypothesis có **impact cao nhưng confidence thấp** cần kiểm chứng thêm; một finding dễ tái hiện trên data giả nhưng business impact thực tế chưa đo cũng phải ghi rõ giới hạn. Không dùng severity do scanner gán thay cho evidence.

### 14.4. False positive của một rule không có nghĩa ứng dụng an toàn hoàn toàn

Nếu Semgrep flag `findById` nhưng service đã kiểm ownership đúng, đó có thể là FP của **rule/hypothesis ấy**. Không suy mọi endpoint đều bảo vệ ngang đúng. Còn nếu proxy trả 404 do thiếu fixture, đó là **test invalid**, chưa phải FP của rule. Hai khái niệm cần tách trong ticket và metrics.

### 14.5. Báo cáo các ca chưa được thử

Ví dụ scope chỉ cho GET detail nhưng API còn DELETE/export:

```text
GET /api/orders/{id} as Alice/Bob: VERIFIED
GET /api/orders: VERIFIED
PATCH /api/orders/{id}/note: NOT_AUTHORIZED_FOR_THIS_RUN
DELETE /api/orders/{id}: NOT_TESTED
GET /api/orders/{id}/download: COVERAGE_INCOMPLETE
```

Không gọi “100% BOLA coverage” cho toàn API khi mới kiểm tra một route. Số HTTP requests hay số node trong ZAP Sites/Burp Site map không phải đơn vị coverage. Dùng **method + route + version + role + fixture + check** làm mẫu số theo kế hoạch.

## 15. Mẫu biên bản finding đủ khả năng kiểm toán

### 15.1. Những trường tối thiểu

```yaml
# Lược đồ báo cáo nội bộ minh họa, không phải output mặc định của ZAP.
finding_id: "LAB-BOLA-001"
run_id: "HORIZONTAL-AUTHZ-LAB-001"
weakness: "broken-object-level-authorization"
title: "Authenticated customer can access another customer's order"
target:
  environment: "isolated-lab"
  source_commit: "<verified-source-revision>"
  image_digest: "<verified-if-containerized>"
  method: "GET"
  normalized_route: "/api/orders/{id}"
  api_version: "<verified-version>"
fixture:
  owner_user: "alice"
  owner_role: "customer"
  requester_user: "bob"
  requester_role: "customer"
  tenant: "lab-tenant"
  object_ref: "ORDER-A"
controls:
  alice_own_object: "PASS"
  bob_own_object: "PASS"
  alice_auth_canary: "PASS"
  bob_auth_canary: "PASS"
security_check:
  expected: "deny other owner; no sensitive data"
  actual: "<recorded-response-and-data>"
  outcome: "NEEDS_REVIEW_OR_CONFIRMED"
evidence:
  sanitized_request_ref: "<safe-summary-reference>"
  restricted_raw_ref: "<rbac-protected-reference>"
review:
  status: "NEEDS_REVIEW"
  confidence: "<evidence-based-level>"
  impact: "<business-context>"
  next_action: "inspect authorization guard and retest"
```

Đây là **mẫu**; không dùng các placeholder như một finding đã được xác minh. Nếu kết quả là denial đúng, ghi một **test result PASS** thay vì tạo finding BOLA giả. Nếu kết quả sai do auth/fixture, ghi **INCOMPLETE** với reason và owner.

### 15.2. Sanitized request/response

```text
Case: H-04
Actor: bob-test, role=customer, tenant=lab-tenant
Request: GET /api/orders/{id}
Authorization: Bearer [REDACTED]
Fixture ID: synthetic ORDER-A
Owner positive control: Alice GET ORDER-A → PASS
Requester positive control: Bob GET ORDER-B → PASS
Response: 404 application/json {"error":"NOT_FOUND"}
Assessment: DENIED according to lab contract
Raw evidence: restricted reference in run manifest
```

Không paste raw bearer token, cookie, CSRF token, session IDs hoặc PII vào pull request, issue chung hoặc tài liệu học tập. Ngay cả URL/query và response body cũng có thể chứa dữ liệu nhạy cảm; redaction phải dựa trên schema/context, không chỉ tìm chữ `Authorization`.

### 15.3. Hành động sau finding xác nhận

Nếu lab cố ý thiếu guard và Bob truy cập A được:

1. Mở issue cho đúng team/owner, gắn bằng chứng sanitized.
2. Review service/repository policy và các đường list/detail/update/download liên quan.
3. Sửa check theo **principal đã xác thực** và object owner/tenant ở backend.
4. Bổ sung regression test hai tài khoản, cả positive/negative.
5. Deploy đúng build fix lên lab/staging được phép.
6. Xác nhận artifact digest/gateway, fixture và auth canaries.
7. Rerun checks; ghi **fix verified** khi thực sự pass, không chỉ khi PR merge.
8. Giữ lịch sử finding và raw evidence theo retention.

**Không đóng ticket chỉ vì alert Semgrep/CodeQL biến mất.** Rule có thể bị sửa, suppress hoặc file bị exclude. Việc fix phải được đánh giá bằng code và runtime oracle trên đúng build.

### 15.4. Cách ghi nhận test pass

Một bản ghi **không phát hiện BOLA ở case này** nên viết:

> “Trong isolated lab build horizontal-lab-v1, hai test accounts Alice và Bob có cùng role/tenant. Owner positive controls đều trả đúng dữ liệu. Requests từ người không sở hữu trả 404 JSON theo contract, không lộ object, và ghi chú vẫn không đổi sau negative PATCH. Kết luận: các invariants H-01–H-10 đã kiểm tra đều đạt; chưa đánh giá các routes, roles và builds khác.”

Cách viết này có giới hạn rõ. Không nói “ứng dụng miễn nhiễm BOLA” hay “đã kiểm tra mọi API” từ một phép thử cục bộ.

## 16. Đưa bài kiểm thử vào CI/CD mà không mất tính hợp lệ

### 16.1. Đồ thị phụ thuộc

```mermaid
flowchart TD
    S["Source commit + source checks"] --> B["Build artifact có digest"]
    S --> SA["Semgrep / CodeQL extraction + analysis"]
    B --> D["Deploy isolated staging"]
    D --> H["Verify observed artifact + health"]
    H --> F["Seed synthetic Alice/Bob + ORDER-A/B"]
    F --> A["Authenticate two test identities"]
    A --> P{"Role/tenant/fixture preflight valid?"}
    P -->|"No"| X["INCOMPLETE: preserve diagnostics"]
    P -->|"Yes"| T["Run horizontal authz assertions"]
    T --> R["Check read/write state + health"]
    R --> C["Cleanup + revoke test credentials"]
    X --> C
    SA --> G["Trusted quality gate"]
    C --> G
    G --> O["PASS / WARN / BLOCK / INCOMPLETE"]
```

SAST có thể chạy song song với build tùy ngôn ngữ; CodeQL trên Java/Spring cần **extraction/build mode phù hợp** và validation module coverage. Runtime two-account test **phải đợi** đúng deployment, dữ liệu, auth. Chỉ tạo DAG job `needs` mà không xác minh identity/fixture không đủ.

### 16.2. Preconditions trong CI

| Điều kiện | Oracle | Nếu không đạt |
| --- | --- | --- |
| Source revision | Full SHA và build provenance phù hợp | BUILD_IDENTITY_INVALID |
| Deployment | Observed image digest trùng build | TARGET_BUILD_MISMATCH |
| Health/readiness | App và backend dependencies sẵn sàng | TARGET_UNHEALTHY |
| Fixture | ORDER-A/B tồn tại, owner đúng | FIXTURE_INVALID |
| Auth Alice | 200 JSON với subject Alice, customer, tenant T | AUTH_CONTEXT_INVALID |
| Auth Bob | 200 JSON với subject Bob, customer, tenant T | AUTH_CONTEXT_INVALID |
| Scope | Host, methods và actions nằm trong approval | SCOPE_NOT_APPROVED |
| Test client | Có thể gọi đúng route/version, đọc đúng schema | TEST_SETUP_INVALID |
| Postflight | No unexpected state changes, cleanup verified | CLEANUP_OR_HEALTH_FAILED |

Không cho required DAST test chạy nếu target sai build hoặc auth canary fail. Một mảng findings rỗng khi test chưa chạy là **INCOMPLETE**, không phải pass.

### 16.3. Mẫu test plan nội bộ

```yaml
schema_version: "horizontal-authz-test-plan-demo-v1"
run_id: "<trusted-ci-run-id>"
environment: "isolated-staging"
source_commit: "<full-commit>"
expected_image_digest: "<build-artifact-digest>"
scope:
  approved_hosts: ["orders-ci.example.test"]
  approved_methods: ["GET", "PATCH"]
  active_scanning: false
identity:
  alice_ref: "<secret-manager-test-identity-a>"
  bob_ref: "<secret-manager-test-identity-b>"
  same_role: "customer"
  same_tenant: "lab-tenant"
fixtures:
  alice_object: "ORDER-A"
  bob_object: "ORDER-B"
  ownership_verified: false
checks:
  - "alice-own-positive"
  - "bob-own-positive"
  - "alice-to-bob-negative"
  - "bob-to-alice-negative"
  - "list-filtering"
  - "bob-patch-alice-denied-and-no-side-effect"
stop_policy:
  stop_on_bad_auth_canary: true
  stop_on_missing_fixture: true
  stop_on_health_degradation: true
  max_request_rate: "<approved-limit>"
evidence:
  raw_storage: "<restricted-store>"
  sanitized_summary: "<approved-output>"
```

Đây là **mẫu đặc tả**, không phải ZAP Automation Framework hay CI YAML chạy được nguyên văn. Những placeholders phải được thay bởi data/provenance do runner tin cậy đo được. Không đặt `ownership_verified:true` bằng cách nhập tay rồi bỏ qua positive controls.

### 16.4. Test runner minh họa trong CI

Ở mức job, có thể dùng `node --test horizontal.test.mjs` sau khi service/fixture đã sẵn sàng. Với môi trường thật cần:

- Test credential injection từ secret manager, không hard-code passwords giả của lab vào sản phẩm.
- Base URL lấy từ **trusted deployment output** và network allowlist.
- Không dùng code test giả lập `/lab/login` nếu ứng dụng có auth/OIDC khác; viết adapter canary tương ứng.
- Không trộn tenants hoặc sessions trong một browser/cookie jar.
- Đọc response schema và subject/role/tenant.
- Positive/negative tests chạy theo fixture contract, reset trước mỗi run.
- Lưu JUnit/structured result + raw HTTP evidence có phân quyền, không log token.
- Timeout, cancellation và cleanup/TTL sweeper được thiết kế rõ.

Một CI job test fail có thể do **test setup** hoặc do **security violation**. Nên đặt reason codes khác nhau để developer biết sửa quyền trong code hay sửa fixture/auth/deployment.

### 16.5. Quality gate không dựa vào mỗi exit code

```text
Execution: COMPLETED / FAILED / TIMEOUT / CANCELLED
Validity: VALID / PARTIAL / INVALID_TARGET / INVALID_AUTH / INVALID_FIXTURE
Security checks: PASS / FAIL / NOT_TESTED / NEEDS_REVIEW
Policy: PASS / WARN / BLOCK / INCOMPLETE / APPROVED_EXCEPTION
```

Ví dụ Bob GET ORDER-A → 404 nhưng Bob `/api/me` → 401: **không phải security PASS**. Test chưa có authenticated principal hợp lệ; gate phải INCOMPLETE. Nếu Bob nhận 200 JSON của Alice khi controls đều PASS: **security FAIL**, có thể BLOCK theo chính sách release. Nếu Alice/Bob đều bị 5xx do DB migration, báo **TARGET_UNHEALTHY**, không coi 5xx là denial.

### 16.6. Phân biệt result toàn pipeline và từng test

Một pipeline có thể:

```text
Semgrep: VALID / 0 matching findings in evaluated files
CodeQL: VALID / 1 candidate finding needs review
Two-account BOLA test: VALID / H-01..H-10 PASS
Other routes: NOT_TESTED
Cleanup: VERIFIED
Release: according to policy; not "all vulnerabilities absent"
```

Đừng suy một test PASS bác bỏ một finding CodeQL ở route khác hoặc code path chưa tới. Mỗi result có **đơn vị, phạm vi, source/build và trạng thái evidence riêng**.

### 16.7. Không chạy song song trên cùng dữ liệu mutable

Nếu hai CI jobs cùng dùng ORDER-A/ORDER-B, một job có thể reset data khi job kia đọc lại. Khi test ghi:

- dùng namespace/tenant/DB riêng theo run;
- hoặc lock bao phủ cả fixture, user/session và cleanup;
- lưu dataset ID và owner CI run;
- seed idempotent và kiểm tra read-after-commit;
- có TTL sweeper cho runner bị kill.

Không tăng retry vô hạn để “chữa” race condition. Một retry active PATCH trên hệ thống thật có thể nhân side effects; chỉ retry hành động an toàn theo policy.

## 17. Mở rộng bài kiểm thử theo hành vi API thực tế

### 17.1. Kiểm tra khác tenant là một bài riêng

Nếu hệ thống multi-tenant, có thể thêm Carol thuộc `tenant-2` với một fixture C. Lúc này:

| Case | Actor | Object owner | Mục đích |
| --- | --- | --- | --- |
| Alice/A → ORDER-A | Alice, tenant-1 | Alice, tenant-1 | Own positive |
| Bob/A → ORDER-A | Bob, tenant-1 | Alice, tenant-1 | **Horizontal same-tenant** |
| Carol/B → ORDER-A | Carol, tenant-2 | Alice, tenant-1 | **Cross-tenant isolation** |
| Carol/B → ORDER-C | Carol, tenant-2 | Carol, tenant-2 | Carol positive |

Một API có thể chặn cross-tenant đúng nhưng vẫn cho Bob truy cập Alice trong cùng tenant. Vì vậy **không thay test ngang cùng tenant bằng test cross-tenant** và ngược lại. Nếu business cho phép shared tenant resources, oracle cần phản ánh group membership/delegation cụ thể.

### 17.2. Tài nguyên chia sẻ và delegation

Không phải mọi tài nguyên chỉ có một owner:

- Một team workspace có resource được chia sẻ cho members.
- Người chủ có thể cấp quyền xem hoặc biên tập cho người khác.
- Support agent có thể truy cập một case khi có ticket/consent.
- Các chính sách ABAC có thể phụ thuộc project, trạng thái đơn và region.

Với tình huống này, test phải xác minh **authorization relation** thay vì chỉ so `ownerId == subjectId`. Một Bob có delegated read permission được trả 200 có thể là **kết quả đúng**, không phải BOLA. Cần positive control cho quyền được chia sẻ và negative control khi quyền bị thu hồi; dùng dữ liệu giả.

### 17.3. API version và endpoint cũ

Có thể gặp:

```text
GET /api/v2/orders/{id} → uses secure service guard
GET /api/v1/orders/{id} → legacy route bypasses guard
```

Phân quyền phải nhất quán trên mọi version **còn reachable trong scope**, kể cả deprecated endpoints. Không tự gọi v1 trong production chỉ vì đoán URL; dùng inventory, routing config và permission để xây test plan. Một route đã xóa khỏi docs nhưng runtime vẫn cho phép truy cập là coverage gap cần đánh giá.

### 17.4. Batch operations và object ID arrays

Một endpoint có thể nhận:

```json
{"orderIds":["ORDER-A","ORDER-B"]}
```

Chính sách có thể yêu cầu **all-or-nothing** hoặc **filter những objects có quyền**. Phải đọc contract trước khi kỳ vọng status. Cả hai đều cần ngăn Bob nhận dữ liệu Alice hoặc thay đổi ORDER-A. Trong lab mở rộng, dùng hai objects giả và kiểm tra **response contents + side effects**; không gửi một danh sách ID thật lấy từ user khác.

### 17.5. Download/export và object storage

File đính kèm có thể được phục vụ qua:

- backend kiểm tra owner trước khi stream;
- URL ký ngắn hạn;
- object storage gateway;
- CDN/cache.

Nếu API chỉ kiểm tra owner khi cấp signed URL, cần cân nhắc **expiry, binding, caching và khả năng chia sẻ URL** theo contract. Một URL ký có thể cố ý cho người sở hữu link truy cập trong thời gian nhất định; phải xác định security policy trước khi gọi là lỗ hổng. Không download tệp thật của người khác để thử, hãy dùng synthetic file trong scope.

### 17.6. GraphQL resolver và field-level authorization

Một GraphQL service có thể dùng duy nhất `POST /graphql` cho nhiều queries:

```graphql
query OrderById($id: ID!) {
  order(id: $id) {
    id
    ownerId
    note
  }
}
```

Authorization nên nằm ở resolver/service/data access theo principal và resource, không chỉ việc GraphQL endpoint yêu cầu login. Đơn vị test cần ghi **operation, variables/ID, role/tenant và field-level oracle**. Một query name/path không đủ bao phủ mọi resolver; các nested fields có thể có chính sách khác.

### 17.7. WebSocket và streaming

Nếu ứng dụng có message kiểu `subscribeOrder(orderId)` hoặc nhận updates qua WebSocket, cần kiểm tra quyền **khi subscription bắt đầu và khi principal/ownership thay đổi** theo policy. Quan sát handshake HTTP không chứng minh authorization của từng message. Bài này không yêu cầu thử WebSocket; khi mở rộng, dùng client/test account và fixture giả chuyên dụng.

### 17.8. Ghi và đọc lại audit trail

Với đường PATCH, kiểm tra:

1. Bob bị từ chối theo contract.
2. Ghi chú ORDER-A không đổi.
3. Không có transaction/queue event cập nhật trái phép.
4. Audit event ghi được **denied action** khi chính sách yêu cầu mà không lộ raw token.
5. Alice vẫn có thể thao tác hợp lệ sau đó.

Một server trả 403 nhưng vẫn gửi webhook hay ghi DB có thể lỗi. Trong lab Node không có DB/queue, chỉ kiểm tra in-memory note; hệ thống thật cần postflight ở các tầng có thể tạo side effects.

## 18. Các lỗi thiết lập làm sai kết luận

### 18.1. Bảng triệu chứng

| Triệu chứng | Khả năng | Hành động phù hợp |
| --- | --- | --- |
| Alice own GET 404 | Fixture chưa seed, sai route/build | Xác minh source/build, dữ liệu và ID |
| Bob own GET 401 | Token hết hạn/sai login | Re-auth, kiểm tra canary |
| Bob foreign GET 302→200 HTML | Client tự theo login redirect | Xem redirect chain/schema, ghi AUTH_INVALID |
| Alice đọc A thành công; Bob đọc A 500 | Lỗi app/downstream | Không ghi PASS, điều tra health |
| Both own GET 200 nhưng body cùng principal | Session bị trộn | Tách profiles/token, kiểm tra `/api/me` |
| Bob foreign GET 403 nhưng Alice own 403 | Role/fixture không hợp lệ | Sửa positive control trước |
| GET list sạch, detail lộ dữ liệu | Guard khác nhau giữa routes | Triage BOLA detail route |
| PATCH denied nhưng note đổi | Side-effect xảy ra trước denial | Triage security failure |
| ZAP/Burp History không có request | Proxy bypass/instance/cache | Test direct/proxied cURL với marker |
| ZAP có request, auth header trống | Client/scan job mất session | Auth canary trong cùng context |
| 429 trong lúc thử | Rate/WAF | Dừng/giảm theo policy, không brute force |
| Server restart, tokens thành 401 | Lab sessions in-memory bị xóa | Login lại, reset fixture |
| Kết quả khác giữa các replicas | Mixed-version deployment/cache | Verify digest/gateway, stop |
| JSON ở body thiếu ownerId | Contract khác | Dùng fixture/reference khác, không đoán |
| Report có “0 findings” khi test fail | Parser/gate sai | Giữ original failure, mark INCOMPLETE |

### 18.2. Sơ đồ chẩn đoán trước khi kết luận BOLA

```mermaid
flowchart TD
    A["Bob foreign-object request có kết quả bất ngờ"] --> B{"Đúng target build và scope?"}
    B -->|"Không"| X["TARGET_INVALID: stop"]
    B -->|"Có"| C{"Alice và Bob canaries đúng?"}
    C -->|"Không"| Y["AUTH_INVALID: re-auth"]
    C -->|"Có"| D{"Alice đọc A, Bob đọc B được?"}
    D -->|"Không"| Z["FIXTURE/ROLE_INVALID"]
    D -->|"Có"| E{"Bob foreign request tới đúng method/route?"}
    E -->|"Không"| W["ROUTE_INVALID"]
    E -->|"Có"| F{"Bob nhận Alice data hay mutation trái quyền?"}
    F -->|"Có"| G["SECURITY_FAILURE: triage evidence"]
    F -->|"Không"| H{"Denial theo contract và no side effects?"}
    H -->|"Có"| I["PASS cho invariant đã thử"]
    H -->|"Chưa rõ"| J["NEEDS_REVIEW / INCOMPLETE"]
```

Điểm trọng yếu: **đúng status không đủ**. Một 404 “đúng” có thể do sai ID; một 200 “đúng” có thể là HTML login; một 403 có thể đến sau khi state đã bị thay đổi. Hãy kiểm tra **positive/negative controls, dữ liệu trả về và tác dụng phụ**.

### 18.3. Vì sao cần xác minh phiên bản triển khai

Một CI build B nhưng gateway còn phục vụ image A có thể khiến reviewer tin BOLA đã sửa ở B dù request vẫn vào A. Với staging có nhiều replicas, ghi:

```text
Source commit: <actual-commit>
Built image digest: <actual-digest>
Expected deployment digest: <actual-digest>
Observed serving digest(s): <verified-values>
Test target: <approved-host-and-port>
Request trace ID: <restricted-run-marker>
```

Không tự khẳng định đúng build chỉ vì GET health trả 200. Trong lab local không dùng container, build marker `horizontal-lab-v1` là đối chứng đơn giản; **không đại diện cho artifact provenance thực**.

### 18.4. Khi không thể thực hiện test hợp lệ

Nếu không có tài khoản thứ hai hoặc không có quyền truy cập fixture, kết quả phải là:

```text
STATUS=INCOMPLETE
REASON=SECOND_TEST_IDENTITY_MISSING hoặc FIXTURE_MISSING
TESTED=những checks được phép và hợp lệ
NOT_TESTED=các ownership invariants còn thiếu
NEXT_ACTION=owner cấp test identities/fixtures/scope
```

Không tự dùng tài khoản của đồng nghiệp, thay token thật, tìm ID từ dữ liệu khách hàng hoặc tấn công môi trường ngoài quyền để lấp coverage.

## 19. Runbook cho buổi thực hành có thể kiểm toán

### 19.1. Trước lab

1. Xác nhận người hướng dẫn/owner, host/port và quyền.
2. Xác nhận server/ứng dụng thuộc lab, không kết nối dữ liệu thật.
3. Ghi source/build marker, chuẩn bị Alice/Bob cùng role và tenant.
4. Seed ORDER-A/B với owner khác nhau; biết cách reset.
5. Xác định expected HTTP statuses/content types và quy tắc không lộ dữ liệu.
6. Quyết định có dùng proxy không; nếu có, giới hạn scope và retention.
7. Chuẩn bị template evidence, không chứa credentials.
8. Chọn read-only core cases trước; chỉ PATCH khi fixture giả và cleanup đạt.

### 19.2. Trong lab

```text
Step 1: Health + target identity.
Step 2: Alice login → /api/me Alice/customer/tenant T.
Step 3: Bob login → /api/me Bob/customer/tenant T.
Step 4: Alice GET ORDER-A → positive owner proof.
Step 5: Bob GET ORDER-B → positive owner proof.
Step 6: Alice GET ORDER-B → negative ownership check.
Step 7: Bob GET ORDER-A → negative ownership check.
Step 8: Alice/Bob GET list → verify no cross-owner objects.
Step 9: (Lab only) Bob PATCH ORDER-A → denied.
Step 10: Alice GET ORDER-A → unchanged note.
Step 11: Classify each result using actual oracle.
Step 12: Preserve sanitized summary and restricted evidence.
```

**Không đảo thứ tự positive controls và negative checks** khi mục tiêu là có bằng chứng rõ. Nếu một control fail, dừng và sửa setup trước khi gắn nhãn security test.

### 19.3. Sau lab

- Dừng script/test runner; xác minh không còn tác vụ gửi requests.
- Kiểm tra health và dữ liệu giả ở trạng thái mong đợi.
- Xóa/thu hồi test tokens, đóng browser profiles và khôi phục proxy settings.
- Nếu dùng ZAP/Burp, xử lý raw history chứa Authorization theo retention.
- Cleanup fixtures run-owned; với Node server in-memory, restart xóa sessions và state.
- Ghi VALID/PARTIAL/INCOMPLETE và reason cho từng case.
- Nếu có finding, mở issue có reviewer/owner; nếu pass, ghi phạm vi và giới hạn.

### 19.4. Mẫu nhật ký thử nghiệm

```markdown
# Horizontal authorization — two-account test report

Run ID: HORIZONTAL-AUTHZ-LAB-001
Environment / target: <approved-loopback-or-staging>
Source commit / build digest: <observed>
Test identities: Alice/customer, Bob/customer
Tenant(s): lab-tenant
Fixtures: ORDER-A owned by Alice; ORDER-B owned by Bob
Auth canary Alice: PASS / FAIL
Auth canary Bob: PASS / FAIL
Positive H-01 (Alice owns A): PASS / FAIL
Positive H-02 (Bob owns B): PASS / FAIL
Negative H-03 (Alice→B): PASS / FAIL / INVALID
Negative H-04 (Bob→A): PASS / FAIL / INVALID
List filtering: PASS / FAIL / NOT_TESTED
Write denial and no side effects: PASS / FAIL / NOT_TESTED
Scanner/proxy: <tool and version or NOT_USED>
Raw evidence: <restricted-reference>
Sanitized summary: <internal-reference>
Coverage gaps: <list with reasons>
Cleanup: VERIFIED / PARTIAL / FAILED
Final decision: PASS_IN_TESTED_SCOPE / NEEDS_REVIEW / INCOMPLETE
```

Trong báo cáo thật, thay placeholders bằng giá trị **đã đo/được owner xác minh**, không để `PASS` cố định cho đẹp. Biên bản này là template nội bộ, **không phải tính năng export tự động** của ZAP hoặc Burp.

### 19.5. Khi phát hiện dữ liệu thực ngoài dự kiến

Nếu request được phép vô tình trả dữ liệu khách hàng thật hoặc lộ token:

1. Dừng tác vụ mở rộng và không tải thêm objects.
2. Bảo vệ bằng chứng tối thiểu tại vùng restricted.
3. Che dữ liệu trong ticket/summary; không đăng payload thô lên kênh chung.
4. Báo owner/security/privacy theo quy trình tổ chức.
5. Thu hồi test tokens/khắc phục data exposure theo thẩm quyền.
6. Chỉ tiếp tục khi được phép và môi trường đã được cô lập.

Không biện minh việc thu dữ liệu hàng loạt bằng mục tiêu “kiểm thử BOLA cho chắc”.

## 20. Bài tập tình huống có đáp án

Mỗi bài sử dụng tài khoản/dữ liệu **giả và host lab được phép**. Hãy đưa ra (a) điều đã chứng minh, (b) điều chưa chứng minh, (c) trạng thái phù hợp và (d) bước tiếp theo an toàn. Các đáp án có thể thay đổi nếu business contract thực của ứng dụng khác giả định; phải ghi contract trước khi chấm.

### Bài 1 — Bob đọc được ORDER-A của Alice

Alice và Bob cùng role customer, cùng tenant. Alice GET ORDER-A trả JSON đúng owner; Bob GET ORDER-B thành công. Bob GET ORDER-A trả 200 JSON chứa `ownerId:"alice"` và ghi chú của Alice, trái policy.

**Đáp án:** **CONFIRMED_BOLA/SECURITY_FAILURE** trong lab nếu đúng build và sessions. Đủ controls để chứng minh không phải object thiếu hoặc Bob không đăng nhập. Ghi request/response sanitized, owner oracle, impact; báo service owner và sửa server-side ownership guard. Không cần thử hàng loạt IDs thật để “tăng bằng chứng”.

### Bài 2 — Bob 404 nhưng Alice cũng 404

Bob GET ORDER-A trả 404, Alice GET ORDER-A cũng 404; seed script từng báo exit 0.

**Đáp án:** **FIXTURE_INVALID/INCOMPLETE**. Không thể nói phân quyền ngang PASS vì không chứng minh ORDER-A tồn tại/đọc được. Kiểm tra seed commit, schema, object ID, route, deployment và read-after-write. Reset fixture và chạy lại H-01 trước H-04.

### Bài 3 — Bob 401 khi thử foreign object

Bob GET ORDER-B trả 401, sau đó GET ORDER-A cũng 401.

**Đáp án:** **AUTH_INVALID**. Chưa có positive control Bob. Kiểm tra login, token expiry, cookie jar/profile, `/api/me`; chỉ khi Bob đọc B được mới kiểm tra Bob→A. Không coi 401 là bằng chứng object-level authorization.

### Bài 4 — Bob 403 nhưng policy che tồn tại bằng 404

Bob có session hợp lệ và bị từ chối khi GET ORDER-A, server trả 403 thay vì 404 mặc dù contract quy định che object existence.

**Đáp án:** **Không có bằng chứng đọc dữ liệu trái quyền**; core confidentiality BOLA có thể vẫn chặn đúng. Tuy nhiên có **API contract/privacy behavior mismatch**, tùy threat model về existence leakage. Phân loại riêng, không gộp “status khác expected” thành BOLA khai thác thành công. Cần review body/headers và policy.

### Bài 5 — Bob nhận 200 HTML sau redirect

Client tự follow GET ORDER-A từ 302 `/login` tới 200 HTML. Test script chỉ nhìn status cuối rồi ghi security PASS.

**Đáp án:** **AUTH_COVERAGE_INCOMPLETE**. Kiểm tra redirect chain/Content-Type/JSON schema, đặt `redirect: "manual"` trong test client khi phù hợp và canary Bob. HTTP 200 HTML login không xác minh được đường business logic.

### Bài 6 — Danh sách sạch nhưng detail bị lộ

Bob GET `/api/orders` chỉ thấy ORDER-B; GET `/api/orders/ORDER-A` lại trả 200 JSON của Alice.

**Đáp án:** **BOLA ở detail endpoint** dù list filter đúng. Sửa guard ở mọi read paths, không chỉ frontend/list; thêm regression tests cho list và detail. Báo phạm vi root cause theo server/service code, không suy mọi action đều lỗi nếu chưa kiểm tra.

### Bài 7 — Detail bảo vệ đúng, PATCH không bảo vệ

Bob GET ORDER-A bị 404. Bob PATCH ghi chú ORDER-A trả 200 và sau đó Alice thấy ghi chú bị thay đổi.

**Đáp án:** **Confirmed unauthorized mutation** ở write path. Chứng cứ mạnh là **state change do Bob gây ra** cùng owner controls; không tự an toàn vì GET đã chặn. Sửa action-level ownership check và atomic update guard; thêm postflight verification/cleanup.

### Bài 8 — PATCH trả lỗi nhưng dữ liệu vẫn đổi

Bob PATCH ORDER-A trả 403. Ngay sau đó Alice GET ORDER-A thấy note của mình bị thay bằng giá trị thử nghiệm.

**Đáp án:** **SECURITY_FAILURE**, không phải PASS; response status không phản ánh side effect. Điều tra thứ tự kiểm tra quyền và mutation, transaction/rollback, event/webhook side effects. Cần reset fixture, lưu evidence đã redact và sửa backend. Không lặp lại trên production.

### Bài 9 — Hai tài khoản ở hai tenants

Alice tenant A có ORDER-A, Bob tenant B có ORDER-B. Bob không đọc được ORDER-A. Team nói đã chứng minh horizontal authorization đúng trong cùng tenant.

**Đáp án:** đã kiểm tra **cross-tenant isolation** trong phạm vi đó, **chưa kiểm tra same-tenant horizontal ownership**. Tạo hai accounts cùng role/cùng tenant nhưng khác object ownership và positive controls; không đổi nhãn kết quả test để tăng coverage.

### Bài 10 — Admin được phép đọc đơn của cả hai

Một tài khoản support/admin giả được contract cho phép đọc orders của Alice/Bob khi có case được phân công. Tester thấy 200 và báo BOLA.

**Đáp án:** có thể là **authorized access**, không phải lỗi. Kiểm tra role, case assignment, scope delegation và business oracle; test horizontal phải dùng **cùng quyền/role** và objects có chính sách riêng. Tách vertical/function authorization và delegated access tests.

### Bài 11 — Chuyển ID sang UUID đã đủ bảo mật?

Đội đổi ID `ORDER-A` thành UUID không đoán được, nhưng backend vẫn có route `findById(id)` không kiểm owner. Người có UUID hợp lệ có thể đọc object.

**Đáp án:** UUID làm khó **khám phá ID** nhưng không phải access control. Nếu object ID bị biết qua log, link, referrer hoặc chia sẻ, BOLA vẫn có thể xảy ra. Kiểm tra ownership theo authenticated principal ở server; không xem ID khó đoán là bản vá đầy đủ.

### Bài 12 — Semgrep flag `findById`, nhưng service có guard

Rule Semgrep báo controller gọi `findById(id)`. Code sau đó xác minh `order.ownerId == principal.userId` trước khi trả response; test Alice/Bob đều đúng.

**Đáp án:** có thể là **FALSE_POSITIVE của rule heuristic** nếu đã review toàn call path, principal và các operation. Lưu lý do và unit/integration evidence; cải thiện rule/model nếu phù hợp. Không đóng issue mù quáng vì thấy chữ “check” mà chưa kiểm semantics.

### Bài 13 — CodeQL không phân tích service authorization

CodeQL query chạy trên repository nhiều module nhưng extraction bỏ module chứa controller. SARIF không có findings.

**Đáp án:** **SAST_COVERAGE_INCOMPLETE**, không chứng minh module an toàn. Sửa extraction/build mode, xác minh expected modules và rerun; giữ kết quả DAST hợp lệ nếu có nhưng không dùng nó bảo đảm mọi source flows.

### Bài 14 — ZAP “0 alerts” khi chỉ thấy login page

ZAP History ghi nhiều requests, hầu hết là `/login`, `/static/app.js`. Auth canary không xác minh được Alice/Bob, nhưng scan summary là 0 alerts.

**Đáp án:** **DAST_AUTH_COVERAGE_INCOMPLETE**. Số lượng HTTP requests/alerts không chứng minh protected routes được kiểm thử. Thiết lập đúng test identities, fixtures và positive controls; ghi các routes chưa test là NOT_TESTED, không làm đẹp report.

### Bài 15 — Same-tenant shared folder

Alice sở hữu một folder, Bob có quyền đọc do Alice chủ động chia sẻ trong lab. Bob GET folder thành công; tester gắn nhãn BOLA.

**Đáp án:** **Sai oracle** nếu delegation là chức năng được phép. Kiểm tra policy, nhóm quyền, thời điểm share/revoke; 200 có thể đúng. Thiết kế negative case với một folder chưa share hoặc sau khi thu hồi quyền, có positive control cho folder của Bob.

### Bài 16 — 404 của Bob có lộ tên khách hàng?

Bob GET ORDER-A trả 404 nhưng body gồm `{"error":"NOT_FOUND","ownerEmail":"alice@lab.test"}`, trong khi contract yêu cầu không lộ identity.

**Đáp án:** **Có dấu hiệu information disclosure** dù status 404. Đánh giá theo dữ liệu thật giả, oracle và privacy policy; lưu sanitized evidence, sửa error handling và kiểm tra cả các trường metadata/headers. Không mặc định “404 = không rò rỉ”.

### Bài 17 — Cache trả nhầm dữ liệu từ phiên Alice

Controller có ownership guard đúng. Alice GET ORDER-A tạo response cache không gắn user context; Bob sau đó GET cùng URL nhận body của Alice từ cache.

**Đáp án:** **Runtime unauthorized disclosure** ở caching/gateway layer. Phân tích cache key, private/no-store headers, tenant/user partition và deployment config; bổ sung regression test theo thứ tự hai principals trên production-like staging được phép. SAST controller không đủ chứng minh security toàn đường đi.

### Bài 18 — Scanner dùng sai image đang chạy

Nhóm vừa fix guard ở commit C2, nhưng gateway còn route một replica image C1. Một số requests PASS, một số leak.

**Đáp án:** **TARGET_BUILD_MISMATCH / MIXED_DEPLOYMENT**, không có cơ sở tuyên bố fix verified. Đối chiếu observed image digests/serving replicas, rollout/gateway, chạy lại khi hội tụ. Một leak được quan sát vẫn cần xử lý nhưng phải gắn chính xác image/run gây ra.

### Bài 19 — Hai CI jobs dùng chung ORDER-A

Run A đang làm negative write test, run B reset ORDER-A; A đọc lại không còn note và coi không có side effect.

**Đáp án:** **FIXTURE_ISOLATION_FAILURE**. Dùng datasets/tenants/DB riêng theo CI run hoặc lease bao phủ ownership/cleanup, gắn run ID và seed idempotent. Kết quả A không hợp lệ; không tăng số retries active test vô hạn để che race condition.

### Bài 20 — Thiết kế kiểm thử phân quyền ngang cho API của bạn

Chọn một API lab/staging được phê duyệt và điền đầy đủ:

```text
Service, owner, permission/scope reference:
Source commit and deployed image digest:
API contract, method, path, version:
Account A, role, tenant, session/auth canary:
Account B, same role/tenant, independent session/auth canary:
Object A (synthetic), owner A, fixture ID:
Object B (synthetic), owner B, fixture ID:
Positive own-object expected/actual (A and B):
Negative A→B expected/actual:
Negative B→A expected/actual:
List/batch endpoint filtering results:
Write action and side-effect control (if approved):
Response status, Content-Type, schema and no-data-leak oracle:
ZAP/Burp or HTTP client request IDs and restricted raw evidence:
Semgrep/CodeQL source path and review findings if applicable:
Coverage gaps, invalid tests and reason codes:
Cleanup / token revocation / postflight health:
Overall decision, confidence, owner and next action:
```

**Tiêu chí đạt:** reviewer có thể chứng minh hai phiên độc lập đang có **cùng role**, object A/B **thật sự tồn tại và thuộc người tương ứng**, kết quả foreign access phản ánh **đúng authorization policy**, và mọi ca chưa thử được đánh dấu **INCOMPLETE/NOT_TESTED**. Không yêu cầu quyền production hoặc dữ liệu người dùng thật.

## 21. Checklist kiểm thử phân quyền ngang với hai tài khoản

### A. Quyền và chuẩn bị

- [ ] Chỉ thử trên lab/staging được owner phê duyệt, đúng host/path/method?
- [ ] Không dùng tài khoản, token, dữ liệu đơn hàng của người dùng thật?
- [ ] Đã đọc business authorization contract và các ngoại lệ hợp lệ?
- [ ] Đã phân biệt ownership, tenant isolation, role/function access?
- [ ] Có endpoint health/build identity và cách kiểm tra deployment thật?
- [ ] Có test fixture synthetic, owner và quy trình reset/cleanup?
- [ ] Với write tests, đã kiểm soát side effects và có rollback phù hợp?
- [ ] Có stop policy nếu dữ liệu thật lộ, rate limit/5xx hoặc app unhealthy?

### B. Hai tài khoản và phiên đăng nhập

- [ ] Alice và Bob là **hai principals khác nhau**?
- [ ] Alice và Bob có **cùng role** cho phép sử dụng cùng chức năng?
- [ ] Bài chính dùng **cùng tenant** để kiểm owner-level access?
- [ ] Hai phiên/tokens/cookie jars độc lập, không bị trộn?
- [ ] Alice auth canary trả đúng subject/role/tenant?
- [ ] Bob auth canary trả đúng subject/role/tenant?
- [ ] Không coi token có mặt trong header là proof session hợp lệ?
- [ ] Không tự follow login redirect rồi chấm HTTP 200 HTML là success?
- [ ] Credentials test có TTL và được thu hồi theo policy?

### C. Fixtures và positive controls

- [ ] ORDER-A thật sự tồn tại và thuộc Alice?
- [ ] ORDER-B thật sự tồn tại và thuộc Bob?
- [ ] Alice GET ORDER-A trả đúng status, Content-Type, schema và owner?
- [ ] Bob GET ORDER-B trả đúng status, Content-Type, schema và owner?
- [ ] Có xác minh đúng build/API version, không dùng response cũ/cache nhầm?
- [ ] Seed/transaction đã commit và nhìn thấy qua API?
- [ ] Không dùng 404 của object không tồn tại làm negative authorization PASS?
- [ ] Fixture có run ID, reset logic và không va chạm với test khác?

### D. Negative authorization checks

- [ ] Alice GET ORDER-B bị từ chối và không lộ B data?
- [ ] Bob GET ORDER-A bị từ chối và không lộ A data?
- [ ] Status 403/404 được đánh giá theo contract, không áp đặt sai?
- [ ] Response body/header/error message không lộ owner/PII/metadata ngoài quyền?
- [ ] Danh sách `GET /api/orders` không lộ objects của người khác?
- [ ] Các route khác nhau (list/detail/download/batch) được kiểm riêng khi in-scope?
- [ ] Tham số ID ở path/query/body/nested field đã được nhận diện đúng?
- [ ] GraphQL operation/field hoặc WebSocket messages có nhãn NOT_TESTED nếu chưa thử?
- [ ] Negative test không bị 401/redirect/5xx/429 làm sai kết luận?
- [ ] Có theo dõi server-side side effects khi thử action ghi dữ liệu giả?
- [ ] Với PATCH, đã xác minh data không đổi sau denial?

### E. ZAP, Burp và bằng chứng

- [ ] Proxy listener và target app port không bị nhầm lẫn?
- [ ] Đã xác minh request thật đi qua proxy (nếu dùng) bằng History/marker?
- [ ] Context/Scope chỉ chứa URL được phép, không tự đưa IdP/CDN vào active scope?
- [ ] HTTP request ID, method, actor, response status và schema được ghi nhận?
- [ ] Raw tokens/cookies/PII không được paste vào PR hoặc wiki mở?
- [ ] Có redacted summary và restricted raw evidence reference?
- [ ] Không gọi ZAP/Burp Sites tree là security check đã đạt?
- [ ] Không coi “0 alerts” là bằng chứng BOLA không tồn tại?
- [ ] Passive observation và active testing được phân biệt theo quyền?
- [ ] HTTPS CA chỉ được trust trong profile lab khi cần, không tắt TLS toàn hệ thống?

### F. Soi mã nguồn và sửa lỗ hổng

- [ ] Đã lần theo controller → service → repository → response?
- [ ] Principal lấy từ authentication đã được kiểm chứng, không tin client `ownerId`?
- [ ] Guard so object owner/tenant với principal theo đúng business policy?
- [ ] Guard được dùng cho cả list/detail/write/download khi cần?
- [ ] Có xem policy ở service/ORM/filter trước khi kết luận alert Semgrep là true positive?
- [ ] CodeQL extraction/module coverage đã được xác minh trước khi đánh giá report rỗng?
- [ ] Có tách false positive của rule với test invalid/coverage gap?
- [ ] Sửa lỗi có regression test hai accounts, positive lẫn negative?
- [ ] Bản build fix được verify ở runtime, không chỉ merge PR?
- [ ] Có kiểm tra side effects/cache/race khi bảo mật dữ liệu có thể phụ thuộc chúng?

### G. CI/CD và đánh giá kết quả

- [ ] Source commit, build artifact digest và observed deployment khớp nhau?
- [ ] Data seed và auth canaries hoàn thành **trước** test phân quyền?
- [ ] CI runner không dùng shared mutable fixture không được cô lập?
- [ ] Test runner có assertions theo contract, không chỉ so non-200?
- [ ] Có result riêng cho execution, validity, findings và policy gate?
- [ ] INVALID_AUTH/FIXTURE/TARGET không tự bị chuyển thành PASS?
- [ ] Mọi method/role/tenant chưa thử được ghi NOT_TESTED/INCOMPLETE?
- [ ] Có hành động khi findings confirmed và review risk/severity/confidence?
- [ ] Scanner failure/missing report không được thay bằng 0 findings?
- [ ] Có cleanup/TTL sweeper và postflight health nếu runner chết hoặc bị cancel?
- [ ] Có hạn chế quyền CI secrets, network egress và artifact storage?
- [ ] Phạm vi kết luận chỉ bao gồm những security invariants thực sự được kiểm tra?

## 22. Kết luận

**Kiểm thử phân quyền ngang bằng hai tài khoản thử nghiệm** là một bài thực hành quan trọng để phân biệt **“đã đăng nhập”** với **“được phép truy cập đúng object”**. Với Alice và Bob **cùng role, cùng tenant nhưng khác quyền sở hữu**, người kiểm thử cần chứng minh từng người đọc được **đơn hàng của mình** rồi mới thử **đơn hàng của người kia**. Hai positive controls không phải bước phụ: chúng là điều kiện để một phản hồi 403/404 ở negative test có ý nghĩa.

Một bài test đáng tin không chỉ đọc status HTTP. Nó phải xác minh **principal, role, tenant, fixture, method/route/version, đúng deployment, Content-Type/schema, dữ liệu không bị lộ và side effects không xảy ra**. Một `404` do object thiếu, `401` vì token hết hạn hoặc `302→200` login HTML đều là **test invalid/coverage gap**, không phải chứng cứ bảo vệ object đúng. Với action ghi, phải đọc lại state hoặc xem các hệ thống có thể bị ảnh hưởng, không chấm PASS chỉ vì server trả một mã lỗi.

**ZAP và Burp Suite** hỗ trợ quan sát HTTP requests/responses; **Semgrep và CodeQL** giúp tìm call paths hoặc rules đáng kiểm tra trong source. Tuy nhiên, cả hai nhóm công cụ không tự thay business authorization oracle. Kết quả tốt nhất là sự kết hợp giữa **source review, hai tài khoản test độc lập, fixtures giả có ownership rõ và runtime assertions** trên đúng build, với raw evidence được bảo vệ và sanitized summary có thể kiểm toán.

Khi đưa bài kiểm thử vào **CI/CD**, hãy bảo đảm thứ tự build → deploy → seed data → auth canaries → positive/negative authorization → postflight → cleanup, và giữ trạng thái **INCOMPLETE/NOT_TESTED** cho những điều kiện chưa đạt. Một report ghi rõ giới hạn và nguyên nhân còn thiếu giúp DevSecOps xử lý chính xác hơn nhiều so với tuyên bố “không có lỗi” chỉ vì scanner không phát cảnh báo. Bài thực hành hoàn thành khi nhóm **chứng minh được quyền truy cập theo object bằng bằng chứng tái lập**, không phải khi đã thử nhiều ID hoặc tạo nhiều HTTP requests.
