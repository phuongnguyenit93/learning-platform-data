# Integration test endpoint: kiểm thử phân quyền tại ranh giới API

## 1. Mục tiêu bài học

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền dựa trên **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Kiểm thử đơn vị có thể chứng minh một hàm policy trả về `ALLOW` hoặc `DENY` đúng kỳ vọng; nhưng người dùng thực sự tương tác với hệ thống qua **endpoint**. Vì vậy, **integration test endpoint** cần chứng minh việc xác thực, xác định tài nguyên, lấy dữ liệu phân quyền, ra quyết định và thực thi quyết định đã được kết nối đúng với nhau.

Sau bài này, người học có thể:

- Xác định ranh giới một integration test phân quyền: HTTP → authentication → routing → authorization → service → repository/database → response và các tác dụng phụ.
- Xây dựng bộ dữ liệu kiểm thử cho RBAC, ABAC, quyền trên từng đối tượng và cách ly tenant.
- Kiểm tra lỗi `401`, `403`, `404` theo hợp đồng API, đồng thời chứng minh yêu cầu bị từ chối **không thực hiện thao tác nghiệp vụ**.
- Viết bài kiểm thử bằng **Vitest/Jest + Supertest** với một ứng dụng thử nghiệm và cơ sở dữ liệu riêng.
- Bao phủ các lỗ hổng BOLA/IDOR, BFLA, lọc danh sách, export, đường truy cập thay thế, dữ liệu quyền lỗi thời và xử lý lỗi an toàn.
- Thiết lập kiểm thử tái lập được trong CI và đọc kết quả thất bại để khoanh vùng lỗi.

> **Phạm vi:** Bài này tập trung vào kiểm thử **đường HTTP và sự phối hợp giữa các thành phần**. Unit test thuần của policy, kiểm thử tải và pentest vẫn cần thiết nhưng giải quyết những câu hỏi khác.

## 2. Integration test endpoint kiểm tra được điều gì?

Một request hợp lệ về mặt cú pháp vẫn có thể bị chặn nếu subject không có quyền trên resource. Ví dụ, access token của `user_A` có scope `documents:read` không đồng nghĩa `user_A` được đọc mọi `documentId`.

~~~mermaid
flowchart LR
    T[Test HTTP client] --> R[Router + auth middleware]
    R --> A[Principal đã xác minh]
    A --> S[Handler / service]
    S --> P[Authorization policy]
    P <--> D[(DB: membership + resource)]
    P -->|DENY| F[403 / 404 theo hợp đồng]
    P -->|ALLOW| B[Đọc / ghi dữ liệu]
    B --> H[HTTP response]
~~~

Trong một bài kiểm thử tích hợp có giá trị, request phải đi qua **điểm thực thi quyền (PEP)** thật của ứng dụng. Thay PEP bằng mock luôn trả `ALLOW` khiến test không còn kiểm tra được bảo mật; ngược lại, mock hệ thống gửi email hay cổng thanh toán bên ngoài thường hợp lý để giữ test độc lập và kiểm tra có/không có yêu cầu gọi ra ngoài.

| Mức kiểm thử | Chạy qua gì? | Phát hiện tốt | Giới hạn |
| --- | --- | --- | --- |
| **Unit policy** | Hàm `can(subject, action, resource, context)` | Sai điều kiện role, scope, tenant, ownership, thời gian | Không chứng minh endpoint có gọi policy |
| **Integration endpoint** | HTTP, auth middleware, handler, service, policy adapter, repository và DB thử nghiệm | Thiếu kiểm tra quyền, sai ánh xạ action, truy vấn không lọc tenant, thao tác xảy ra dù `DENY` | Phụ thuộc cấu hình test và dữ liệu mẫu |
| **End-to-end** | Nhiều dịch vụ và giao diện/luồng thật hơn | Sai luồng xuyên dịch vụ, token exchange, delegated access | Chậm, khó cô lập nguyên nhân |
| **Security review/pentest** | Luồng thăm dò với giả định đối kháng | Đường vòng chưa được đưa vào các bài test | Không thay thế hồi quy tự động |

Integration test tốt sẽ đi qua **cùng mã xử lý quyền trong production**. Có thể chạy dịch vụ xác thực hoặc validator thật với khóa thử nghiệm. Nếu fake phần cấp token, fake phải tuân thủ cùng hợp đồng (issuer, audience, signature, expiry, scope); không tự tiêm principal vào request rồi bỏ qua middleware trong mọi test.

## 3. Định nghĩa hợp đồng API và chính sách minh họa

Xét hệ thống quản lý tài liệu có hai tenant: `tenant_A` và `tenant_B`. Các endpoint:

~~~http
GET    /v1/tenants/:tenantId/documents/:documentId
GET    /v1/tenants/:tenantId/documents?search=...
PATCH  /v1/tenants/:tenantId/documents/:documentId
DELETE /v1/tenants/:tenantId/documents/:documentId
POST   /v1/tenants/:tenantId/documents/export
~~~

Quy tắc nghiệp vụ **chỉ dùng trong ví dụ**:

1. Resource phải thuộc tenant trong URL; người dùng phải là thành viên đang hoạt động của tenant chứa resource. Quyền được kiểm tra tại server bằng membership hiện tại.
2. Access token phải được xác minh đầy đủ và có scope ứng với action. ID token, token sai issuer/audience, hết hạn hay giả mạo không được chấp nhận làm access token.
3. `viewer` được đọc; `editor` được đọc và sửa **tài liệu của mình**; `tenant_admin` được đọc, sửa, xóa tài liệu trong tenant.
4. Tài liệu `restricted` đòi hỏi clearance tương ứng, kể cả với `tenant_admin`. Tài liệu `locked` không được sửa hoặc xóa.
5. Xóa đòi hỏi MFA gần đây. Các quyền khác được xét theo trạng thái membership, trạng thái object và chính sách hiện hành.
6. Mọi trường hợp thiếu dữ liệu, sai action hoặc không khớp rule cho phép đều bị từ chối.

**Quy ước HTTP của ví dụ:** thiếu hoặc sai authentication → `401 Unauthorized`; thiếu quyền theo chức năng → `403 Forbidden`; với thao tác đọc object, tài nguyên không tồn tại hoặc không thuộc phạm vi được phép thấy → `404 Not Found` để che sự tồn tại. Đây là quyết định thiết kế cho API minh họa; không có quy tắc chung buộc mọi API trả `404` khi bị từ chối.

### 3.1. Fixture có chủ đích

| Thực thể | Thuộc tính quan trọng | Vai trò trong test |
| --- | --- | --- |
| `alice` | `editor` đang hoạt động ở `tenant_A`, clearance `internal` | Được đọc và sửa tài liệu mình sở hữu |
| `bob` | `viewer` đang hoạt động ở `tenant_A` | Đọc được; không sửa/xóa |
| `adminA` | `tenant_admin` của `tenant_A`, clearance `internal` | Quản trị tenant A, vẫn chịu điều kiện clearance/MFA |
| `mallory` | `editor` ở `tenant_B`, không thuộc `tenant_A` | Tấn công truy cập chéo tenant |
| `disabled` | Từng có membership trong `tenant_A`, hiện bị vô hiệu hóa | Kiểm tra quyền hiện hành |
| `doc_A1` | Tenant A, owner `alice`, `internal`, `active`, title `Report Q4` | Tài liệu được phép đọc/sửa, khớp tìm kiếm `report` |
| `doc_A2` | Tenant A, owner `bob`, `internal`, `active` | Kiểm tra object-level update |
| `doc_A3` | Tenant A, `restricted` | Kiểm tra ABAC/clearance |
| `doc_A4` | Tenant A, trạng thái `locked` | Kiểm tra cấm cập nhật/xóa |
| `doc_B1` | Tenant B, owner `mallory`, title `Report B` | Kiểm tra cô lập tenant kể cả khi từ khóa tìm kiếm khớp |

Tạo test DB riêng và **reset dữ liệu cho từng test**. Mặc định, token của `alice` được cấp scope `documents:read documents:write documents:delete documents:export` trong ví dụ để làm rõ rằng **scope rộng vẫn không vượt qua chính sách role/object/tenant**. `alice` chỉ được quyền theo các quy tắc trên.

> Khi một case cần thay đổi đúng một điều kiện, hãy bắt đầu từ request **vốn được phép**, rồi thay điều kiện đó. Chẳng hạn, test cross-tenant không nên đồng thời dùng token thiếu scope; nếu trả `403` vì scope, test đã không chứng minh được ranh giới tenant.

## 4. Thiết kế test harness đáng tin cậy

Một harness là bộ tiện ích giúp khởi tạo ứng dụng, tài khoản thử nghiệm, token, dữ liệu và phương tiện kiểm chứng:

~~~text
Tạo database schema thử nghiệm
    → seed tenant, user, membership và document
    → khởi động app với middleware/policy/repository thật
    → tạo access token hợp lệ bằng khóa thử nghiệm
    → gửi request HTTP qua in-process server
    → assert status + body + DB + domain events
    → teardown hoặc rollback fixture
~~~

Các nguyên tắc quan trọng:

- **Cùng đường code với production:** dùng app factory/middleware thật, policy adapter thật, repository thật. Chỉ thay các phụ thuộc không phù hợp cho test, ví dụ email/S3, bằng fake có thể quan sát lời gọi.
- **Cơ sở dữ liệu cách ly:** ưu tiên DB/test container tương thích production (đặc biệt khi dùng row-level security hoặc SQL filter). SQLite in-memory không thay thế hoàn toàn PostgreSQL nếu ứng dụng dựa trên tính năng/semantics riêng của PostgreSQL.
- **Token hợp lệ và token lỗi có kiểm soát:** dùng issuer/keys riêng trong môi trường test; validator vẫn kiểm tra signature, `aud`, `iss`, `exp`. Có thể truyền đồng hồ giả vào bộ cấp token/validator khi cần test thời gian; không đặt token bí mật thật vào mã test.
- **Dữ liệu xác định:** mọi tài liệu có tenant, owner, trạng thái rõ ràng; mỗi test tự tạo hoặc reset fixture, tránh chia sẻ state gây phụ thuộc thứ tự chạy.
- **Tách domain side effects với audit:** yêu cầu bị từ chối có thể **vẫn phải ghi audit DENY**; chỉ khẳng định không có thao tác nghiệp vụ như ghi document, tạo job export, gửi event cập nhật.
- **Không bypass auth:** chỉ việc dùng helper như `setUser(req, alice)` có thể hợp lý với unit test handler; nó không đủ cho test endpoint đã hứa kiểm tra đường bảo vệ HTTP.
- **Không dùng test với quyền admin của database làm bằng chứng cô lập dữ liệu:** nếu DB dùng RLS, kết nối test phải áp cùng chính sách quyền/role thực tế, hoặc có một bộ test riêng kiểm chứng RLS.

### 4.1. Dữ liệu test cần được xác nhận

Trước khi gọi API, verify fixture chứa đúng quan hệ: `alice` là editor tenant A, `doc_A1` thuộc tenant A và do Alice sở hữu, `doc_B1` thuộc tenant B. Một test không phát hiện được việc seed sai là test có khả năng đưa ra kết luận sai. Cần giữ khóa ngoại, unique constraint và chính sách xóa mềm giống môi trường triển khai.

## 5. Ma trận kiểm thử endpoint

Giả sử hợp đồng `401/403/404` ở mục 3. Các tình huống cần tối thiểu:

| Request / thay đổi | Kết quả | Điều xác minh |
| --- | --- | --- |
| `GET doc_A1` với token Alice | `200`; trả đúng `doc_A1` | Luồng cho phép |
| `GET doc_A1` không có token | `401` | Middleware xác thực |
| `GET doc_A1` với chữ ký/token sai | `401` | Không tin payload tự sửa |
| `GET doc_A1` với token hết hạn | `401` | Thời hạn token |
| `GET doc_A1` với token có `aud` khác API | `401` | Ràng buộc audience |
| `GET doc_A1` với token của Alice thiếu `documents:read` | `403` | Scope theo action |
| `GET doc_B1` với token Alice | `404` | BOLA / cô lập tenant |
| `GET /tenants/tenant_A/documents/doc_B1` với token Alice | `404` | Server đối chiếu tenant thật của object |
| `GET doc_A1` với token `disabled` còn hạn | `404`/`403` theo hợp đồng | Membership hiện tại |
| `PATCH doc_A1` với token Alice, body hợp lệ | `200`; DB đổi đúng | Editor sửa object của mình |
| `PATCH doc_A2` với token Alice | `403`; DB không đổi | Editor không được sửa object người khác |
| `PATCH doc_A1` với token Bob | `403`; DB không đổi | Role viewer không được cập nhật |
| `PATCH doc_A4` với adminA | `403`; DB không đổi | ABAC với trạng thái locked |
| `GET doc_A3` với adminA clearance thấp | `403` hoặc `404` theo hợp đồng | Admin không bypass clearance |
| `DELETE doc_A1` với adminA chưa có MFA gần đây | `403`; object vẫn tồn tại | Step-up cho hành động nhạy cảm |
| `DELETE doc_A1` với adminA MFA hợp lệ | Thành công theo hợp đồng (`200`/`204`); object bị xóa | Luồng xóa hợp lệ |
| `GET /documents` với Alice ở tenant A | `200`; chỉ object được phép, count đúng | Danh sách không rò rỉ dữ liệu B |
| `POST /documents/export` với Alice | `403` nếu role không cho export | Không tạo job/file xuất |

Ngoài status, hãy assert **schema trả về**: ví dụ không trả `ownerEmail`, `internalNotes` hay `permissions` nếu đây là thuộc tính ngoài quyền nhìn thấy. Kiểm tra trường hợp phân quyền mức field (BOPLA) nếu ứng dụng cấp quyền khác nhau với từng thuộc tính.

### 5.1. Đừng chỉ kiểm tra một đường truy cập

Hai URL cùng tác động vào một tài liệu phải dùng cùng chính sách: URL phiên bản v1/v2, route alias, GraphQL resolver, batch endpoint, tìm kiếm, tải file hoặc link download. Một chỗ kiểm tra quyền đúng không chứng minh những đường khác đã được bảo vệ.

## 6. Mẫu integration test bằng TypeScript, Vitest và Supertest

Ví dụ sau giả định dự án có `startIntegrationHarness()` trong thư mục hỗ trợ test. Đây là **mã minh họa cách tổ chức test**, cần nối vào app factory, DB và token issuer thật của dự án. Harness chịu trách nhiệm tạo **DB riêng**, seed fixture mục 3, khởi tạo ứng dụng với auth middleware và policy thật, cung cấp `httpServer` cho Supertest và dọn dẹp sau test. Các phương thức `tokenFor()`, `issueInvalidAudienceToken()`, `db.*` và `events.*` là giao diện hỗ trợ test đã được mô tả, chưa phải API của một thư viện có sẵn.

~~~ts
import request from "supertest";
import { beforeEach, afterEach, describe, expect, it } from "vitest";
import {
  startIntegrationHarness,
  type IntegrationHarness,
} from "./support/integrationHarness";

describe("Authorization at documents endpoints", () => {
  let h: IntegrationHarness;

  beforeEach(async () => {
    // Mỗi test có fixture mới: tenant_A, tenant_B, user và tài liệu.
    h = await startIntegrationHarness({ seed: "documents-authz-v1" });
  });

  afterEach(async () => {
    await h?.close(); // đóng app, connection, xóa dữ liệu test
  });

  const pathA1 = "/v1/tenants/tenant_A/documents/doc_A1";

  it("cho editor đọc tài liệu của tenant và trả đúng dữ liệu", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:read"],
    });
    const res = await request(h.httpServer)
      .get(pathA1)
      .set("Authorization", `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(res.body.id).toBe("doc_A1");
    expect(res.body.tenantId).toBe("tenant_A");
    expect(res.body).not.toHaveProperty("internalNotes");
  });

  it("từ chối khi thiếu authentication", async () => {
    const res = await request(h.httpServer).get(pathA1);
    expect(res.status).toBe(401);
  });

  it("từ chối access token đúng chữ ký nhưng sai audience", async () => {
    const wrongAudience = await h.issueInvalidAudienceToken("alice");
    const res = await request(h.httpServer)
      .get(pathA1)
      .set("Authorization", `Bearer ${wrongAudience}`);

    expect(res.status).toBe(401);
  });

  it("chặn truy cập chéo tenant dù token có scope đọc", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:read"],
    });
    const res = await request(h.httpServer)
      .get("/v1/tenants/tenant_B/documents/doc_B1")
      .set("Authorization", `Bearer ${token}`);

    expect(res.status).toBe(404); // Hợp đồng che tồn tại của ví dụ
    expect(res.body).not.toHaveProperty("ownerEmail");
  });

  it("không sửa object của người khác dù editor có write scope", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:write"],
    });
    const before = await h.db.documents.get("doc_A2");
    const eventsBefore = await h.events.count("DocumentUpdated");
    const res = await request(h.httpServer)
      .patch("/v1/tenants/tenant_A/documents/doc_A2")
      .set("Authorization", `Bearer ${token}`)
      .send({ title: "unauthorized update" });

    expect(res.status).toBe(403);
    expect(await h.db.documents.get("doc_A2")).toEqual(before);
    expect(await h.events.count("DocumentUpdated")).toBe(eventsBefore);
    // Audit DENY có thể vẫn được ghi; đó là một hành vi hợp lệ.
  });

  it("sửa tài liệu mình sở hữu và chỉ ghi đúng bản ghi đó", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:write"],
    });
    const unrelatedBefore = await h.db.documents.get("doc_B1");
    const res = await request(h.httpServer)
      .patch(pathA1)
      .set("Authorization", `Bearer ${token}`)
      .send({ title: "Revised title" });

    expect(res.status).toBe(200);
    expect((await h.db.documents.get("doc_A1")).title)
      .toBe("Revised title");
    expect(await h.db.documents.get("doc_B1")).toEqual(unrelatedBefore);
  });
});
~~~

Trong chuỗi `Bearer ${token}`, giá trị được nối bằng template literal của TypeScript. Server phải đọc header và xác minh token như khi vận hành thật. Tạo token ở test helper bằng **khóa phát hành thử nghiệm**; tuyệt đối không đặt private key production vào fixture.

### 6.1. Test lọc danh sách và truy vấn

Endpoint trả danh sách rất dễ kiểm tra thiếu tenant/ownership filter dù endpoint đọc theo ID đã an toàn. Test cần seed ít nhất hai tenant, gửi một request của Alice và kiểm tra **tập ID được phép**, pagination và total count sau khi lọc quyền.

~~~ts
it("chỉ trả tài liệu được phép xem trong list/search", async () => {
  const token = await h.tokenFor("alice", {
    scopes: ["documents:read"],
  });
  const res = await request(h.httpServer)
    .get("/v1/tenants/tenant_A/documents")
    .query({ search: "report", page: 1, pageSize: 20 })
    .set("Authorization", `Bearer ${token}`);

  expect(res.status).toBe(200);
  const ids = res.body.items.map((x: { id: string }) => x.id);
  expect(ids).toContain("doc_A1"); // Chống test xanh giả khi API trả []
  expect(ids).not.toContain("doc_B1");
  expect(res.body.items.every(
    (x: { tenantId: string }) => x.tenantId === "tenant_A"
  )).toBe(true);
  expect(res.body.total).toBe(ids.length); // Fixture <= một trang
});
~~~

Lưu ý: kiểm tra **chỉ** `not.toContain("doc_B1")` dễ cho kết quả xanh nếu API trả danh sách rỗng. Assertion `toContain("doc_A1")` kiểm tra phía **cho phép** của policy; fixture được thiết kế để `doc_A1` khớp `search=report`. Nếu hệ thống hỗ trợ nhiều trang, kiểm tra tổng số, cursor, thứ tự và các page đều không để lộ thông tin của tenant khác.

### 6.2. Thử thay đổi quyền trong khi token còn hiệu lực

Nếu đặc tả yêu cầu membership bị vô hiệu có hiệu lực ngay khi request mới bắt đầu, integration test cần tác động lên nguồn quyền **sau khi token đã được cấp**:

~~~ts
it("không dùng role cũ trong token để cấp quyền sau khi thu hồi", async () => {
  const token = await h.tokenFor("alice", {
    scopes: ["documents:read"],
  });
  await h.db.memberships.deactivate("alice", "tenant_A");

  const res = await request(h.httpServer)
    .get(pathA1)
    .set("Authorization", `Bearer ${token}`);
  // Đọc object bị ẩn với người không còn membership.
  expect(res.status).toBe(404);
});
~~~

Nếu hệ thống có cache membership, test phải xác định **cam kết độ trễ thu hồi**. Với mô hình nhất quán cuối cùng, không thể khẳng định mọi hệ thống thu hồi tức thời. Kiểm tra TTL, cơ chế vô hiệu cache hoặc thông điệp event theo SLA đã định; dùng đồng hồ giả và điểm đồng bộ có kiểm soát thay vì `sleep(10000)` làm test không ổn định.

### 6.3. Test export và tác dụng phụ

Một export bất đồng bộ có thể trả `202 Accepted` kèm `jobId`. Nếu caller không có quyền export, assert không chỉ `403` mà còn **không có job mới**, không có file được tạo, không phát event gửi link tải; nếu caller được phép, kiểm tra scope dữ liệu trong file output hoặc manifest. Phân biệt **audit event cho request bị chặn** (có thể bắt buộc) với **domain event cho export thành công** (không được có khi request bị chặn).

## 7. Các lỗi phổ biến mà test endpoint phải phát hiện

### 7.1. BOLA / IDOR: đổi định danh tài nguyên

Kẻ tấn công thay `documentId=doc_A1` thành `documentId=doc_B1` hoặc một tài liệu của người khác trong tenant A. Test cả **cross-tenant** và **same-tenant cross-owner** vì hai ràng buộc khác nhau. Rủi ro thường xuất hiện ở query như `findById(id)` rồi trả luôn đối tượng mà không kiểm tra subject–action–resource; bộ test cần đảm bảo cả response lẫn trường hợp update/delete đều bị chặn.

### 7.2. BFLA: gọi chức năng ngoài role

Viewer thử `PATCH` hoặc `DELETE`; editor thử thao tác quản trị; token có scope rộng vẫn không được vượt qua role/membership hiện tại. Test phải xác nhận từng HTTP method và route được ánh xạ đúng sang action. Việc UI ẩn nút xóa không bảo vệ endpoint.

### 7.3. Tenant do client tự khai

Nếu request body gửi `{ "tenantId": "tenant_B", "role": "tenant_admin" }`, server không được dùng các trường này làm nguồn quyền. Test đưa giá trị giả vào URL/query/body/header; backend phải đối chiếu tenant của resource và membership **từ nguồn server đáng tin**. Với endpoint tạo mới không có resource tồn tại, tenant đích phải được xác định và kiểm tra membership trước khi insert; assert DB không chứa bản ghi “lạc tenant”.

### 7.4. Lọc sai ở list, search, count và aggregate

Một endpoint tìm kiếm có thể lọc object sau khi phân trang, dẫn đến total count hoặc metadata chứa dữ liệu cấm. Test nên có document tên giống nhau ở hai tenant và xác nhận kết quả trên mọi trường: `items`, `total`, `facets`, `suggestions`, preview, export. Nếu DB hỗ trợ row-level security, kết hợp test sử dụng role DB thực tế và test tại API.

### 7.5. Dùng dữ liệu quyền cũ

Test role hoặc membership thay đổi trong DB nhưng token/session chưa hết hạn. Tùy kiến trúc, API có thể tra quyền trực tiếp hoặc dùng cache có TTL; mỗi cách cần ngưỡng thu hồi rõ ràng. Riêng hành động nhạy cảm như xóa, export hoặc thay role, xem xét yêu cầu nguồn quyền mới hơn, step-up authentication hoặc cơ chế thu hồi chủ động.

### 7.6. Lỗi trạng thái và xử lý thiếu dữ liệu

Khi PDP/PIP, DB hoặc cache lỗi, không được mặc định `ALLOW`. Test ngắt phụ thuộc qua điểm tiêm lỗi **có kiểm soát**, assert API trả lỗi phù hợp (ví dụ `503`) hoặc từ chối theo hợp đồng và **không tạo tác dụng phụ**. Không dùng mock trả `ALLOW` để giả lập thất bại của PDP; như vậy test vô tình xác nhận đường bỏ qua phân quyền.

## 8. Những khẳng định quan trọng ngoài mã HTTP

| Mục kiểm tra | Ví dụ assertion | Vì sao cần |
| --- | --- | --- |
| **Response body** | Không có dữ liệu tenant khác, secret field, metadata nhạy cảm | Trạng thái thành công vẫn có thể trả thừa dữ liệu |
| **Database state** | Bản ghi bị cấm không thay đổi; tạo mới đúng tenant | Phát hiện write xảy ra trước check quyền |
| **Domain events / job queue** | Không có `DocumentUpdated` hay job export khi request DENY | Phát hiện side effect xảy ra dù response là `403` |
| **Audit** | Có bản ghi DENY/ALLOW với requestId, policy version, tenant phù hợp | Chứng minh giám sát hoạt động, tránh lộ token |
| **Tenant-scoped queries** | List/count/aggregate không chứa dữ liệu B | Chống rò rỉ qua các truy vấn phụ |
| **Error semantics** | `401` cho authn, `403` cho thiếu quyền, `404` khi che resource | Client và monitoring xử lý đúng |
| **Idempotency/concurrency** | Retry không bypass auth; quyền thay đổi trước write được tôn trọng | Bảo vệ thao tác ở điều kiện tranh chấp |

**Audit không đồng nghĩa cấp quyền:** hệ thống có thể ghi sự kiện bị từ chối để phục vụ điều tra. Không test “không có log nào” sau `DENY`; hãy test không có **tác dụng nghiệp vụ không được phép** và log không chứa token thô hoặc dữ liệu bí mật.

Với thao tác ghi có khoảng thời gian giữa “check” và “write”, phải đánh giá TOCTOU: nếu quyền hoặc trạng thái tài liệu đổi giữa hai thời điểm, server có thể cần transaction, optimistic lock hoặc điều kiện cập nhật ở DB. Integration test có thể tạo hai request đồng thời bằng barrier và assert bất biến nghiệp vụ; không nên dựa vào thứ tự chạy ngẫu nhiên.

## 9. Phát triển bộ test có hệ thống

### 9.1. Một phương pháp triển khai

1. **Chốt policy như đặc tả:** lập bảng subject × action × resource × context, cùng HTTP status dự kiến cho trường hợp cấm; phân biệt authn và authz.
2. **Tạo fixture tối thiểu nhưng có đối chứng:** ít nhất hai tenant, hai role, tài liệu của hai owner, một trạng thái khóa, một clearance đặc biệt; đảm bảo một request hợp lệ thật sự được phép.
3. **Chạy luồng dương trước:** xác nhận request hợp lệ trả đúng dữ liệu và side effect. Nếu không, các test DENY có thể xanh vì lỗi cấu hình chung.
4. **Thay đổi một yếu tố mỗi case:** thiếu token, sai scope, sai role, khác owner, khác tenant, khóa tài liệu, thiếu MFA; assert nguyên nhân và side effect.
5. **Thử đường vòng:** GET by ID, list, search, export, batch, link tải, API version khác, route nội bộ; bảo đảm không bỏ qua PEP.
6. **Kiểm tra trạng thái động:** revoke membership, change role, invalidate cache, thay phiên bản policy và sự cố phụ thuộc.
7. **Đưa vào CI:** chạy với DB cách ly, fixture tái lập, khóa thử nghiệm, môi trường được định nghĩa rõ; theo dõi test thất bại thay vì chỉ dùng coverage.

### 9.2. Cách đọc một test thất bại

| Triệu chứng | Đường chẩn đoán |
| --- | --- |
| Test dương nhận `401` | Kiểm tra test issuer, token audience, khóa xác minh, đồng hồ, cookie/header |
| Test dương nhận `403` | Kiểm tra membership/role/scope, ánh xạ action, owner, thuộc tính ABAC |
| Test cross-tenant nhận `200` | Kiểm tra resource lookup và tenant filter; xác định PEP có chạy không |
| Test update bị từ chối nhưng DB vẫn đổi | Kiểm tra thứ tự authorization trước write, transaction/outbox, job enqueue |
| Test list không chứa B nhưng `total` sai | Kiểm tra count/query filter trước paging và aggregation |
| Test chỉ thất bại khi chạy cả suite | Kiểm tra fixture rò rỉ, cache dùng chung, đồng hồ thật, thứ tự test |
| Test quyền cũ khác nhau theo thời gian | Kiểm tra TTL, invalidation, event lag, token lifetime, SLA nhất quán |

Để chẩn đoán, có thể ghi **requestId, subject ID đã chuẩn hóa, action, resource ID, policy version, decision và reason code** với mức dữ liệu an toàn; không log nguyên bearer token, refresh token, mật khẩu hay nội dung tài liệu nhạy cảm.

## 10. Bài tập thực hành

**Bối cảnh:** triển khai 5 endpoint ở mục 3. Có các fixture ở mục 3.1 và chính sách role/tenant/clearance/MFA đã mô tả. Giả sử API dùng hợp đồng `401/403/404` của ví dụ.

**Nhiệm vụ:**

1. Tạo harness có DB riêng và token issuer dùng khóa thử nghiệm. Kiểm tra một request được phép có response và DB đúng.
2. Viết ít nhất **12 integration tests**: 3 test authentication (token thiếu/hết hạn/sai audience), 3 test object/tenant, 2 test role/scope, 2 test ABAC/context và 2 test list/export hoặc side effect.
3. Test `PATCH doc_A2` bằng Alice, assert `403` và cả DB lẫn event cập nhật không thay đổi. Test `PATCH doc_A1` thành công để đối chứng.
4. Test Alice truy cập `doc_B1` qua URL tenant B và qua URL khai sai tenant A; cả hai không tiết lộ nội dung tài liệu.
5. Seed tài liệu chứa chữ “report” ở cả hai tenant; test list/search/count và một trang tiếp theo nếu hỗ trợ paging.
6. Thu hồi membership của Alice sau khi cấp token. Xác minh API tuân thủ thời gian thu hồi theo thiết kế (ngay lập tức hoặc sau SLA nhất quán đã công bố).
7. Cố ý bỏ một kiểm tra quyền trên bản sao mã ở môi trường test (ví dụ bỏ tenant filter), chạy lại suite và xác nhận có test thất bại; sau đó khôi phục mã.

**Tiêu chí hoàn thành:** kết quả dương có đối chứng rõ; các yêu cầu bị cấm không lộ dữ liệu và không có tác dụng phụ nghiệp vụ; test phát hiện khi vô hiệu kiểm tra tenant hoặc ownership; kết quả chạy lặp lại ổn định; không có token production hay dữ liệu khách hàng thật trong fixture.

### Câu hỏi tự kiểm tra

**1. Một unit test cho policy `DENY` khi user đọc tài liệu tenant khác. Có cần integration test không?** Có. Cần xác minh request thực qua middleware/handler có gọi và thực thi policy, repository có lấy/giới hạn đúng tài nguyên và response không rò rỉ thông tin.

**2. Test `PATCH` nhận `403` đã đủ chưa?** Chưa. Phải kiểm tra database, queue/domain event và các tác dụng phụ; ứng dụng có thể ghi dữ liệu trước khi trả lỗi.

**3. Dùng token role editor nhưng scope read rộng có đủ quyền update object của người khác không?** Không. Scope là giới hạn token; còn role, owner, tenant, classification và context phải được xét theo resource thật.

**4. Vì sao test list vừa phải kiểm tra dữ liệu tenant B không xuất hiện, vừa phải đảm bảo có dữ liệu tenant A được phép?** Nếu kết quả rỗng do lỗi truy vấn chung, test chỉ kiểm tra `not.toContain` vẫn có thể xanh giả. Cần cả đối chứng PERMIT và DENY.

**5. Khi nhận `404` ở một object cấm, làm sao biết test đã kiểm tra tenant?** Dùng fixture đã chứng minh object thực sự tồn tại, access token đủ scope, subject có quyền với một object khác, rồi chỉ thay tenant/object; kết hợp reason code/audit hoặc assert ở tầng tích hợp theo hợp đồng để xác nhận nguyên nhân.

## 11. Tổng kết

**Integration test endpoint** nối các yêu cầu phân quyền vào bằng chứng có thể chạy lại: **ai** gọi, **làm gì**, **trên tài nguyên nào**, **trong ngữ cảnh gì**, qua **đường API nào** và hệ thống thực sự đã làm gì. Bắt đầu từ request có quyền, bổ sung các tổ hợp bị cấm, gửi HTTP qua middleware và policy thật, kiểm tra cả status, nội dung, dữ liệu và tác dụng phụ. Đặc biệt phải bao phủ BOLA/IDOR, BFLA, ranh giới tenant, danh sách/export, quyền thay đổi và tình huống dependency lỗi. Khi các test đó được chạy tự động trong CI, thay đổi mã hoặc chính sách cấp quyền có cơ hội bị phát hiện trước khi gây lộ dữ liệu.

### Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền server-side và deny-by-default.
- [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — rủi ro truy cập sai đối tượng.
- [OWASP API5:2023 — Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/) — vượt quyền chức năng.
- [OWASP Web Security Testing Guide — Authorization Testing](https://owasp.org/www-project-web-security-testing-guide/) — chiến lược kiểm thử phân quyền.
- [Supertest](https://github.com/forwardemail/supertest) và [Vitest](https://vitest.dev/guide/) — công cụ minh họa test HTTP và chạy test TypeScript.
