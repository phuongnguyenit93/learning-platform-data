# Token scope — Giới hạn quyền được mang bởi access token

> **Chương:** Session và token  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — học nền tảng phân quyền theo chủ thể, hành động, tài nguyên và ngữ cảnh; phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, kiểm tra quyền cấp đối tượng và tenant tại server, quản lý chính sách, kiểm toán và kiểm thử truy cập.

Khi một ứng dụng có access token hợp lệ, ứng dụng đó **không mặc nhiên được gọi mọi API**. Token có thể chỉ được phép đọc đơn hàng, nhưng không được xuất dữ liệu, cập nhật hoặc xóa đơn hàng. Phạm vi hoạt động được cho phép thường được biểu diễn bằng **scope**. Scope là một ranh giới quan trọng của ủy quyền, nhưng **không thay thế** chính sách kiểm tra người dùng, tài nguyên và ngữ cảnh tại server.

Ví dụ: ứng dụng báo cáo của nhân viên An nhận access token có `orders:read`. An gửi `GET /orders/42` và token được xác minh thành công. Nhưng nếu đơn hàng 42 thuộc tenant khác, An vẫn phải bị từ chối. Cũng vậy, nếu An gọi `POST /orders/export`, token chỉ có quyền đọc không đủ để cho phép hành động xuất dữ liệu.

Bài học giải thích cách thiết kế, cấp phát và kiểm tra scope an toàn trong hệ thống nhiều API, nhiều tenant và các hình thức ủy quyền cho người dùng hoặc dịch vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa của scope trong access token và phân biệt nó với xác thực, vai trò, quyền nghiệp vụ, đối tượng và tenant.
2. Thiết kế tập scope theo nguyên tắc **quyền tối thiểu** (least privilege) cho các hành động đọc, ghi, xuất, quản trị.
3. Kiểm tra token hợp lệ, audience, scope và chính sách cấp quyền tại server theo mô hình **subject–action–resource–context**.
4. Xử lý scope trong các luồng ủy quyền người dùng, machine-to-machine và service-to-service.
5. Nhận diện rủi ro từ cấp scope quá rộng, nhầm ID token với access token, token dùng sai audience và token còn hiệu lực sau khi quyền bị thu hồi.
6. Viết kiểm thử ngăn vượt scope, IDOR/BOLA, truy cập liên tenant và lỗi ủy quyền giữa các dịch vụ.

## 2. Scope là gì?

Trong OAuth 2.0, scope là cách client yêu cầu một tập phạm vi truy cập; authorization server quyết định scope nào được cấp cho access token. Một scope là chuỗi định danh có ý nghĩa **theo quy ước của hệ thống phát hành và resource server**, chẳng hạn:

```text
orders:read
orders:create
orders:update
orders:export
customers:read
reports:download
```

Khi truyền theo cú pháp OAuth thông thường, nhiều scope được biểu diễn thành một danh sách cách nhau bởi dấu cách:

```text
scope=orders:read orders:create reports:download
```

Cần nhớ:

- **Scope được yêu cầu không nhất thiết được cấp.** Authorization server có thể thu hẹp hoặc từ chối phạm vi theo chính sách, client, người dùng và sự chấp thuận phù hợp.
- **Scope được cấp không tự chứng minh quyền trên từng bản ghi.** Scope `orders:read` chỉ là một điều kiện đầu vào cho việc đọc đơn hàng; API vẫn cần kiểm tra đối tượng và tenant.
- **Tên scope không có nghĩa phổ quát** ngoài giao ước của hệ thống. `orders:read` của một API có thể có giới hạn khác `orders:read` của API khác.
- **Không phải access token nào cũng là JWT.** Scope có thể nằm trong JWT claim, được truy xuất qua introspection hoặc được quản lý trong cơ chế token riêng của nhà cung cấp.
- **Không nên tự suy diễn thứ bậc scope.** `orders:read` không tự bao hàm `orders:export`; `orders:*` chỉ có nghĩa nếu hệ thống chủ động định nghĩa và thực thi quy tắc đó.

### Ví dụ token có scope

Minh họa **payload đã giải mã** của một access token định dạng JWT; đây không phải token thật hay bằng chứng token đã được xác thực:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user_42",
  "aud": "https://api.example.test/orders",
  "client_id": "reporting_web",
  "scope": "orders:read reports:download",
  "tenant_id": "tenant_A",
  "iat": 1795668000,
  "exp": 1795671600
}
```

Một số hệ thống dùng claim `scp`, có thể là chuỗi hoặc mảng tùy nhà cung cấp. Các claim khác như `permissions` hay `roles` cũng có thể xuất hiện nhưng **không đồng nghĩa** với OAuth scope nếu chưa có hợp đồng rõ ràng. Resource server phải áp dụng đúng định dạng của issuer đáng tin cậy và chỉ sử dụng claim **sau khi xác minh token**.

`iss` xác định bên phát hành, `aud` xác định API dự kiến tiếp nhận, `sub` biểu diễn subject theo ngữ nghĩa của issuer và `exp` là thời điểm hết hạn. `tenant_id` chỉ nên được dùng như thuộc tính tin cậy nếu issuer đã được xác minh và nguồn quyền/quan hệ tenant được kiểm soát đúng; claim này không thay việc kiểm tra quyền trên tài nguyên.

## 3. Scope khác authentication, role, permission và ACL ra sao?

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Authentication** | Chủ thể có danh tính nào? | Token được phát hành cho `user_42` hoặc client `worker_service` |
| **Scope** | Token/client được phép yêu cầu những dạng thao tác nào với API? | `orders:read`, `orders:export` |
| **Role (RBAC)** | Subject có vai trò gì trong hệ thống? | `viewer`, `analyst`, `tenant_admin` |
| **Permission** | Chính sách nghiệp vụ cho phép hành động nào? | `canExportOrderData` khi thỏa điều kiện |
| **ACL/quyền đối tượng** | Subject có được truy cập đối tượng cụ thể? | An đọc `order_42` nhưng không đọc `order_99` |
| **ABAC/context** | Thuộc tính và hoàn cảnh có cho phép hành động? | Chỉ dữ liệu nội bộ, có MFA mới, tenant hoạt động |
| **Audience** | Token dành dành cho API nào? | Token cho `orders-api` không được API thanh toán chấp nhận |

Trong một hệ thống phân quyền đúng, các thành phần này **phối hợp** với nhau. Ví dụ `analyst` có quyền nghiệp vụ đọc báo cáo, nhưng token chỉ có `reports:read`; API vẫn phải bảo đảm báo cáo thuộc tenant và phạm vi phòng ban được giao.

**Không lưu toàn bộ logic phân quyền vào tên scope.** Việc tạo scope như `orders:read:tenant_A:region_south:order_42` cho mọi bản ghi có thể khiến danh sách scope quá lớn và khó thu hồi. Thông thường, scope diễn tả nhóm hành động ở ranh giới API, còn chính sách RBAC/ABAC và quyền cấp đối tượng xử lý phạm vi dữ liệu chi tiết.

## 4. Quyết định cấp quyền: scope là điều kiện cần, chưa đủ

Một request được cho phép khi đồng thời thỏa các kiểm tra liên quan:

```text
allow(request) =
    access_token_hop_le
AND audience_phu_hop
AND action_nam_trong_scope_duoc_cap
AND subject_duoc_phep_thuc_hien_action
AND resource_thuoc_pham_vi_duoc_phep
AND tenant_duoc_xac_minh
AND context_thoa_chinh_sach
AND khong_co_dieu_kien_tu_choi
```

Đây là công thức khái niệm; các hệ thống có thể thêm quota, purpose, device trust, approval hoặc bước xác nhận lại. Điểm cốt lõi: **token hợp lệ về mật mã và có scope phù hợp vẫn có thể bị từ chối ở tầng nghiệp vụ**.

Giả sử API có endpoint sau:

| Endpoint | Scope tối thiểu từ token | Kiểm tra phân quyền khác tại server |
|---|---|---|
| `GET /orders/{id}` | `orders:read` | Tenant, quyền xem đúng đơn hàng, trường dữ liệu |
| `GET /orders` | `orders:read` | Giới hạn kết quả theo tenant, owner, phòng ban/khu vực |
| `POST /orders` | `orders:create` | Vai trò, tenant đích, giới hạn dữ liệu tạo |
| `PATCH /orders/{id}` | `orders:update` | Quyền sửa object và các trường được phép sửa |
| `POST /orders/export` | `orders:export` | Quyền xuất, phạm vi hàng/cột, hạn mức, mục đích |
| `POST /users/{id}/roles` | `roles:assign` | Quyền quản trị tenant, chống tự nâng quyền, phê duyệt |

Nếu An có `orders:read` nhưng không có `orders:export`, API xuất phải từ chối, ngay cả khi An đã có thể đọc từng đơn hàng. Nếu An có cả hai scope nhưng chỉ được đọc đơn hàng khu vực Nam, scope không cho phép xuất dữ liệu khu vực Bắc.

### Ví dụ ma trận kết hợp

| Tình huống | Scope đủ? | Quyền nghiệp vụ/object đủ? | Kết quả |
|---|---|---|---|
| Analyst xem đơn hàng thuộc tenant và khu vực được cấp | Có | Có | Cho phép |
| Analyst xem đơn hàng của tenant khác | Có | Không | Từ chối |
| Viewer cố xuất đơn hàng với token `orders:read` | Không | Không | Từ chối |
| Service có `orders:export` nhưng thiếu quyền trên tenant mục tiêu | Có | Không | Từ chối |
| Admin có quyền nghiệp vụ xuất nhưng access token thiếu `orders:export` | Không | Có | Từ chối |
| Token đã hết hạn nhưng subject vẫn có role `analyst` | Token không hợp lệ | Không cần đánh giá thêm | Từ chối |

## 5. Scope được cấp ở đâu và được kiểm tra ở đâu?

```mermaid
flowchart TD
    C[Client xin scope] --> AS[Authorization Server]
    AS --> P{Client, user và policy có cho cấp?}
    P -->|Không| X[Từ chối hoặc giảm scope]
    P -->|Có| T[Phát access token với phạm vi được cấp]
    X --> T
    T --> R[Client gửi token tới Resource Server]
    R --> V{Token, issuer, audience, thời hạn hợp lệ?}
    V -->|Không| U[401 Unauthorized]
    V -->|Có| S{Scope đủ cho action?}
    S -->|Không| F[403 Forbidden]
    S -->|Có| A{RBAC/ABAC, tenant, object, context hợp lệ?}
    A -->|Không| F
    A -->|Có| D[Truy vấn và trả dữ liệu theo scope hiệu lực]
```

### 5.1. Tại authorization server

Server phát token phải định nghĩa:

1. Scope nào tồn tại, ý nghĩa từng scope và những API chấp nhận scope đó.
2. Client nào được phép yêu cầu scope nào; có cần consent/phê duyệt hoặc cấu hình quản trị không.
3. Phạm vi nào subject thực sự được ủy quyền cho client thực hiện.
4. Audience/resource server dự kiến tiếp nhận token.
5. Thời hạn sống, khả năng thu hồi, quy trình refresh và cơ chế kiểm toán khi cấp token.

**Không cấp toàn bộ scope client yêu cầu chỉ vì chuỗi request hợp lệ.** Ví dụ ứng dụng chỉ đọc báo cáo không nên được cấp `users:admin` hay `orders:export` nếu chưa có ủy quyền tương ứng.

Khi client yêu cầu nhiều scope, kết quả được cấp có thể là một tập con được chấp thuận tùy luồng và nhà cung cấp. Client phải kiểm tra phạm vi thực tế đã được cấp thay vì mặc định nó trùng scope được yêu cầu.

### 5.2. Tại resource server/API

API phải thực thi:

1. Xác nhận access token được gửi theo cơ chế được hỗ trợ, thường là `Authorization: Bearer ...`.
2. **Xác minh** chữ ký/thuật toán và khóa đáng tin cậy đối với JWT; hoặc introspect token với bên phát hành đáng tin cậy đối với opaque token.
3. Kiểm tra issuer, audience, thời hạn `exp` và `nbf` nếu có, trạng thái token/phiên cần thiết, cùng các ràng buộc của issuer.
4. Lấy scope theo định dạng được cấu hình cho issuer, chuẩn hóa thành một tập giá trị riêng biệt và so khớp **chính xác** scope cần thiết.
5. Áp dụng chính sách RBAC/ABAC, tenant, ownership, ACL và điều kiện nghiệp vụ ngay trên server.
6. Chỉ đọc/trả những tài nguyên, dòng và cột đã được cấp quyền, ghi audit phù hợp.

**Không tự viết hàm xác minh JWT từ đầu**, không tin kết quả `JSON.parse` trên payload được giải mã nhưng chưa xác minh, và không lựa chọn thuật toán chấp nhận hoàn toàn theo header do token tự khai. Thư viện xác minh token phải được cấu hình issuer, audience, thuật toán và khóa tin cậy theo đúng nhà cung cấp.

## 6. Ví dụ API: kiểm tra scope và quyền object/tenant

Giả sử API đọc đơn hàng bằng TypeScript. Đây là **mã giả có kiểu** để minh họa vị trí các kiểm tra; các hàm `verifyAccessToken`, `loadOrderWithinTenant`, `authorizeOrderRead` và `sendJson` phải được triển khai theo framework thực tế.

```ts
type VerifiedAccessToken = {
  subjectId: string;
  clientId: string;
  tenantId: string;
  issuer: string;
  audience: string[];
  scopes: Set<string>;
  expiresAt: number;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  regionId: string;
  amount: number;
  customerPhone: string;
};

type ReadDecision = {
  allow: boolean;
  allowedFields: Array<"id" | "amount">;
};

function hasScope(token: VerifiedAccessToken, needed: string): boolean {
  return token.scopes.has(needed); // So khớp chính xác, không dùng startsWith.
}

async function getOrder(request: Request, orderId: string) {
  const accessToken = extractBearerToken(request);

  // Hàm này phải xác minh chữ ký hoặc introspection, issuer, audience,
  // exp/nbf và token status theo cấu hình đáng tin cậy.
  const token = await verifyAccessToken(accessToken, {
    expectedIssuer: "https://auth.example.test",
    expectedAudience: "https://api.example.test/orders"
  });

  if (!token) {
    throw new HttpError(401, "Invalid or expired access token");
  }

  if (!hasScope(token, "orders:read")) {
    throw new HttpError(403, "Insufficient scope");
  }

  // Tenant được lấy từ token đã xác minh và kiểm tra qua domain policy;
  // không đọc tenantId tùy ý từ query/body để cấp quyền.
  const subject = await loadActiveSubjectInTenant(
    token.subjectId, token.tenantId
  );
  if (!subject) throw new HttpError(403, "Access denied");

  // Bắt buộc lọc tenant ở tầng dữ liệu để tránh IDOR/BOLA liên tenant.
  const order: Order | null = await loadOrderWithinTenant(
    token.tenantId, orderId
  );
  if (!order) throw new HttpError(404, "Order not found");

  const decision: ReadDecision = await authorizeOrderRead({
    subject,
    action: "orders:read",
    order,
    context: { clientId: token.clientId }
  });
  if (!decision.allow) {
    throw new HttpError(403, "Access denied");
  }

  // Chỉ trả những trường mà chính sách dữ liệu cho phép.
  return projectFields(order, decision.allowedFields);
}
```

**Điểm đáng chú ý:**

- `verifyAccessToken` là ranh giới xác thực token, **không phải toàn bộ phân quyền**.
- `scopes.has("orders:read")` chỉ kiểm tra một điều kiện; không cho phép đọc mọi order.
- `loadOrderWithinTenant` áp ràng buộc tenant tại tầng truy vấn, không phụ thuộc việc client có thể đoán ID.
- `authorizeOrderRead` thực thi RBAC/ABAC, ownership, chính sách theo resource và context.
- `projectFields` tránh vô tình gửi `customerPhone` khi policy chỉ cho phép `id` và `amount`.
- Resource server có thể cố tình trả `404` thay vì `403` để tránh lộ sự tồn tại của đối tượng, theo chính sách nhất quán.

Cơ chế tách hai lớp `scope` và `policy` còn giúp bảo vệ endpoint khác: `orders:update` không được thay bằng `orders:read`, còn `orders:export` phải có kiểm tra dòng, cột và hạn mức riêng.

### 6.1. Chuyển scope claim thành tập giá trị an toàn

Trong OAuth, `scope` được biểu diễn thông thường là chuỗi các giá trị cách nhau bởi dấu cách. Một issuer khác có thể dùng `scp` là mảng. Khi chuyển thành tập scope, chỉ chấp nhận định dạng được **cấu hình rõ cho issuer đã xác minh**.

```ts
function parseOAuthScopeString(value: unknown): Set<string> {
  if (typeof value !== "string") return new Set();

  return new Set(
    value.split(" ").filter(Boolean)
  );
}

const scopes = parseOAuthScopeString(
  "orders:read reports:download"
);

scopes.has("orders:read");   // true
scopes.has("orders:export"); // false
scopes.has("orders");        // false
```

Đoạn này chỉ phân tách chuỗi **sau khi token đã được xác minh**; không phải bộ xác minh access token hoàn chỉnh. Nếu provider cho phép mảng `scp`, hãy dùng bộ chuyển đổi riêng với kiểm tra kiểu dữ liệu. Tránh dùng `includes("read")`, `startsWith("orders:")` hoặc regex lỏng để suy ra quyền; những cách đó dễ nhầm `read` với `read_all` hoặc quyền admin với quyền thường.

## 7. Scope và phân quyền nhiều tenant

Trong hệ thống SaaS, mỗi request thường mang ít nhất hai lớp phạm vi:

- **Phạm vi hành động của token:** token cho phép API nhận request `orders:read` hoặc `orders:export`?
- **Phạm vi dữ liệu nghiệp vụ:** subject được đọc order của tenant nào, khu vực nào và với quyền trên từng object nào?

Ví dụ:

```text
user = An
tenant = tenant_A
role = sales_analyst
token scopes = [orders:read, orders:export]
allowed regions = [VN-SOUTH]
request = export orders where region=VN-NORTH
decision = DENY (vượt phạm vi dữ liệu)
```

Mặc dù token có `orders:export`, An vẫn không có quyền xuất khu vực Bắc. Người gọi không được tự chỉ định `tenant_id=tenant_B` để né ranh giới tenant. Khi ứng dụng có khả năng chuyển tenant, API phải xác minh subject thực sự thuộc tenant đang hoạt động và token có phạm vi tenant phù hợp; không tin tenant ID chỉ do client truyền.

Một phương án an toàn là xác định `effectiveScope` trên server rồi dùng nó trong truy vấn database:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE tenant_id = $1
  AND region_id = ANY($2::text[])
  AND status = $3
ORDER BY created_at DESC, order_id DESC
LIMIT $4;
```

Các tham số đến từ tenant được xác minh, danh sách khu vực theo chính sách và các điều kiện đã được kiểm tra. Không chạy truy vấn toàn tenant rồi lọc quyền chỉ ở giao diện, vì các nhánh export, cache, log hoặc pagination có thể làm lộ dữ liệu.

Ngay cả token được phát với một claim tenant đáng tin cậy cũng chỉ mô tả một phần ngữ cảnh; khi quan hệ tenant hoặc quyền được thu hồi, resource server phải áp dụng cơ chế kiểm tra/thu hồi phù hợp với yêu cầu nhất quán của hệ thống.

## 8. Scope trong các loại token và luồng ủy quyền

### 8.1. Access token và ID token

- **Access token:** được cấp để client gọi một resource server; API kiểm tra token này, scope và các chính sách liên quan.
- **ID token (OpenID Connect):** dùng để client biết sự kiện xác thực và một số thông tin danh tính; **không được mặc định dùng làm access token cho API**.
- **Refresh token:** dùng để yêu cầu access token mới theo chính sách của authorization server; không phải credential đem gửi trực tiếp cho resource server để đọc dữ liệu.

Scope `openid`, `profile`, `email` thường gặp trong OpenID Connect để yêu cầu thông tin danh tính/claims theo quy định của nhà cung cấp. Chúng không mặc nhiên cho phép `orders:read` hay `users:admin` tại API nghiệp vụ.

### 8.2. Delegated access: client thay mặt người dùng

Ví dụ ứng dụng báo cáo được An đồng ý truy cập dữ liệu đơn hàng. Scope được cấp cho client nằm trong giới hạn cho phép; **An chỉ có thể ủy quyền những gì chính sách thực sự cho phép**.

```text
An: được xem đơn hàng trong tenant A, khu vực Nam
Client: được cấp orders:read
API: chỉ trả đơn hàng tenant A, khu vực Nam
```

Nếu role của An thay đổi, API không nên coi token cũ là bằng chứng bất biến cho quyền nghiệp vụ đến hết `exp`. Phải xác định mô hình cập nhật quyền và cách từ chối quyền đã thu hồi.

### 8.3. Client credentials: dịch vụ gọi API bằng danh tính của mình

Trong giao tiếp máy với máy, client có thể nhận access token mang các scope được cấp cho **ứng dụng/dịch vụ** mà không có người dùng tương tác. Resource server phải xác định đúng subject trong ngữ cảnh này: `client_id` hoặc danh tính service được xác thực, thay vì giả định luôn có `sub` là user.

Ví dụ service tổng hợp báo cáo có `reports:generate` nhưng chỉ được truy vấn những tenant đã được phân công qua chính sách service. Scope cấp cho service **không có nghĩa nó được đọc mọi tenant**.

### 8.4. Service-to-service và token exchange

Khi `frontend → orders-service → billing-service`, không nên tự động chuyển nguyên access token của Orders API sang Billing API. Token có thể có `aud=orders-api`; Billing API phải từ chối token sai audience, dù scope string trông giống hợp lệ.

Một mô hình phù hợp là dùng token được phát riêng cho `billing-service`, có phạm vi tối thiểu cần thiết và được cấp theo một cơ chế ủy quyền được hỗ trợ (ví dụ token exchange/on-behalf-of khi nền tảng hỗ trợ). Không tự “nâng scope” ở service trung gian.

Phân biệt:
- **Audience:** token hướng đến API nào.
- **Scope:** hành động API đó cho phép từ token.
- **Subject/actor:** ai là người dùng và/hoặc dịch vụ đang thực hiện thao tác.
- **Domain authorization:** subject/actor được phép trên tài nguyên cụ thể nào.

Cả bốn đều cần được hiểu đúng khi chuyển lời gọi qua nhiều service.

## 9. Thiết kế hệ thống scope theo quyền tối thiểu

Một tập scope hữu dụng thường có tên dễ đọc, hành động rõ và không gắn quá nhiều thông tin biến động:

| Thiết kế | Đánh giá | Lý do |
|---|---|---|
| `orders:read` | Phù hợp cho ranh giới đọc | Dễ phân biệt với sửa và xuất |
| `orders:update` | Phù hợp cho ranh giới sửa | Vẫn cần quyền theo object/field |
| `orders:export` | Nên tách riêng | Xuất hàng loạt có rủi ro khác đọc đơn lẻ |
| `users:role:assign` | Scope hành động nhạy cảm riêng | Cần thêm RBAC, tenant và chống nâng quyền |
| `admin` cho mọi API | Quá rộng trong nhiều hệ thống | Khó giới hạn, audit và cô lập hậu quả token bị lộ |
| `orders:*` | Chỉ dùng nếu quy ước rõ và thật sự cần | Không mặc định là cú pháp wildcard trong OAuth |
| Một scope cho mỗi order ID | Thường khó quản lý | Quyền cấp đối tượng nên thực thi bằng ACL/policy, hoặc dùng cơ chế token ràng buộc tài nguyên được thiết kế riêng |

Một số nguyên tắc:

1. **Chọn scope theo năng lực API** và tách các hành động khác biệt về rủi ro: đọc, viết, xuất, xóa, phê duyệt, quản trị.
2. **Không cấp scope thừa** cho client. Một tích hợp chỉ thống kê không cần quyền sửa hay xuất dữ liệu gốc.
3. **Không xem role là scope bằng cách đổi tên.** Role thuộc chính sách của subject, scope thuộc phạm vi được ủy quyền cho token/client.
4. **Ưu tiên token riêng cho từng resource server**, có `aud` rõ ràng; hạn chế token dùng được trên nhiều API nếu không có yêu cầu đã được đánh giá.
5. **Xem xét thời hạn và khả năng thu hồi** theo độ nhạy của hành động; scope quản trị cần kiểm soát mạnh hơn scope đọc dữ liệu công khai.
6. **Định nghĩa chính xác hợp đồng scope** giữa authorization server, client và resource server; ghi rõ mỗi endpoint cần scope gì và cần thêm những policy nào.

Scope là một dạng nhãn năng lực được phát hành theo thỏa thuận. Đừng dựa trên việc chuỗi có chứa từ `admin` để mặc nhiên cho qua quyền quản trị; luôn dùng mapping được duy trì trên server.

## 10. Token hết hạn, refresh và thu hồi quyền

Access token có thời hạn sử dụng, nhưng `exp` chỉ cho biết token còn hợp lệ về mặt thời gian; nó không khẳng định role/ACL của subject chưa đổi.

Giả sử:

```text
09:00  Token cấp orders:read cho user_42, exp=10:00
09:05  Admin thu hồi quyền xem đơn hàng nhạy cảm
09:06  User tiếp tục gửi token cũ
```

Nếu API dựa **duy nhất** vào scope trong JWT, quyền cũ có thể còn tác dụng đến khi token hết hạn. Đối với yêu cầu thu hồi nhanh, resource server cần cơ chế phù hợp: đánh giá quyền nghiệp vụ theo nguồn hiện hành, kiểm tra trạng thái phiên/subject, dùng phiên bản quyền, danh sách thu hồi hay introspection được cấu hình; mỗi phương án có độ trễ và chi phí riêng.

Các điểm quan trọng:

- **Refresh không được dùng để nâng scope tùy ý.** Token mới phải tuân theo scope vốn được phép và chính sách hiện hành của authorization server; yêu cầu mở rộng phạm vi phải đi qua quy trình cấp quyền phù hợp.
- **Downscoping** có thể hữu ích khi một dịch vụ chỉ cần tập quyền hẹp hơn tập quyền nguồn. Cơ chế thực tế tùy authorization server; client không thể tự sửa JWT để tạo token hợp lệ.
- **Scope trong token cũ có thể lỗi thời** khi vai trò thay đổi. Tầng API vẫn phải kiểm tra những điều kiện nghiệp vụ cần được áp dụng ngay.
- **Decision cache/introspection cache phải có giới hạn tuổi** phù hợp với `exp`, chính sách thu hồi và các điều kiện ngữ cảnh. Cache `allow` không được sống vô thời hạn.
- **Tính nhất quán cần được định nghĩa rõ.** TTL ngắn giảm khoảng sai lệch, nhưng không tự bảo đảm quyền bị thu hồi ngay lập tức.

Với các thao tác có hậu quả cao như phân quyền quản trị, thanh toán, xóa tenant hoặc tải dữ liệu nhạy cảm, thường nên kiểm tra quyền hiện hành gần thời điểm hành động và áp dụng biện pháp bảo vệ bổ sung nếu chính sách yêu cầu (ví dụ MFA mới hoặc phê duyệt).

## 11. Token scope và kiểm toán, log, xử lý lỗi

### 11.1. Phản hồi khi token sai hoặc thiếu quyền

Hai tình huống cần phân biệt:

- **Không có access token hợp lệ hoặc token hết hạn/sai audience:** thường dùng HTTP `401 Unauthorized` với challenge `WWW-Authenticate` phù hợp.
- **Token hợp lệ nhưng thiếu scope hoặc không được cấp quyền nghiệp vụ:** thường dùng `403 Forbidden`. Theo mô hình OAuth bearer, trường hợp thiếu scope có thể dùng `error="insufficient_scope"` trong `WWW-Authenticate` theo giao thức.

Minh họa:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:export"
Cache-Control: no-store
```

Không nhất thiết phơi bày toàn bộ role, ACL, resource ID hoặc chính sách nội bộ cho client. Endpoint tài nguyên riêng tư có thể dùng `404` để che giấu sự tồn tại của object theo chính sách thống nhất, nhưng vẫn cần ghi nhận nguyên nhân từ chối ở audit nội bộ.

### 11.2. Audit điều gì?

Audit nên trả lời **ai đã yêu cầu hành động nào, trên tài nguyên và tenant nào, token đại diện cho client nào, hệ thống đã cho phép hay từ chối vì lý do gì**. Thông tin hữu ích có thể gồm:

```json
{
  "event": "authorization.decision",
  "actorId": "user_42",
  "clientId": "reporting_web",
  "tenantId": "tenant_A",
  "action": "orders:export",
  "resource": "orders",
  "decision": "deny",
  "reasonCode": "missing_token_scope",
  "requiredScope": "orders:export",
  "issuer": "https://auth.example.test",
  "policyVersion": "orders-policy-v7",
  "correlationId": "req_82e1"
}
```

**Không ghi nguyên access token, refresh token, session cookie hoặc thông tin nhạy cảm vào log**. Ngay cả payload/claims có thể chứa PII hoặc metadata nhạy cảm; chỉ giữ các trường cần thiết và đặt chính sách truy cập, thời gian lưu audit log phù hợp.

Khi điều tra truy cập trái phép, cần phân biệt các lỗi: token giả/không hợp lệ, sai `aud`, thiếu scope, role thiếu quyền, ACL không cho phép, sai tenant, hoặc ngữ cảnh chưa đạt điều kiện. Các loại lỗi có cách khắc phục khác nhau.

## 12. Sai lầm bảo mật thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Giải mã JWT rồi tin `scope` ngay | Payload có thể bị giả mạo | Xác minh token bằng cấu hình issuer/audience/khóa/thuật toán đáng tin |
| Dùng ID token làm token gọi API | Nhầm mục đích token và audience | Resource server chỉ chấp nhận access token phù hợp |
| So khớp scope bằng `includes` hoặc prefix | Quyền tương tự tên có thể bị nhầm | So khớp chính xác từng scope theo hợp đồng |
| Scope `read` tự động cho phép `export` | Xuất hàng loạt vượt mức quyền đọc | Tách `orders:export` và chính sách xuất |
| Scope hợp lệ là bỏ qua ACL | IDOR/BOLA: đọc object của người khác | Kiểm tra object, ownership, role, tenant, context |
| Tin `tenantId` do client gửi | Bỏ qua ranh giới đa tenant | Dùng danh tính đã xác minh và kiểm tra tenant ở DB |
| API B nhận token có `aud=API A` | Token bị dùng sai đối tượng nhận | Xác minh audience trên từng resource server |
| Chuyển token rộng quyền qua mọi service | Lan rộng hậu quả khi token lộ | Token hẹp scope theo audience và cơ chế ủy quyền hợp lệ |
| Ghi access token vào log | Ai lấy được token có thể sử dụng như bearer | Redact token, log metadata tối thiểu |
| Token còn hạn là không kiểm tra quyền nữa | Role/ACL đã thu hồi vẫn được sử dụng | Re-authorize và cơ chế thu hồi phù hợp |
| Chỉ ẩn nút thao tác không đủ scope | API vẫn có thể bị gọi trực tiếp | Thực thi kiểm tra scope và policy ở server |
| Client credentials được coi như user admin | Cấp quyền tenant quá rộng cho service | Xây chính sách riêng cho service principal |

## 13. Ma trận kiểm thử Token scope

Việc kiểm thử cần xác nhận **đồng thời** ba nhóm: token hợp lệ, scope phù hợp và quyền nghiệp vụ trên tài nguyên. Bao gồm cả request trực tiếp không đi qua giao diện.

| Ca thử | Input/tình huống | Kết quả kỳ vọng |
|---|---|---|
| Token hợp lệ, scope đủ, ACL đủ | `orders:read` trên order thuộc phạm vi | Cho phép và chỉ trả trường được cấp |
| Thiếu token | Gọi API riêng tư không có `Authorization` | `401` |
| Chữ ký/token không hợp lệ | Token bị sửa payload | `401`; không tin claims |
| Token hết hạn | `exp` ở quá khứ | `401` |
| Sai issuer | Token từ bên phát hành không được tin | `401` |
| Sai audience | Token cho API A dùng ở API B | `401` hoặc từ chối tương đương theo giao thức |
| Thiếu scope | Token chỉ có `orders:read` gọi `orders:export` | `403`, không xuất dữ liệu |
| Scope tên gần giống | `orders:reader` thay cho `orders:read` | Từ chối; không khớp prefix |
| Cùng scope, sai tenant | User A cố đọc order tenant B | `403/404`, không rò rỉ dữ liệu B |
| Cùng scope, sai đối tượng | User A đoán ID order riêng của B trong cùng tenant | Từ chối (IDOR/BOLA) |
| Cùng scope, thiếu role | Token có `orders:export` nhưng user không được xuất | `403` |
| Context không hợp lệ | Yêu cầu cần MFA mới nhưng phiên đã quá hạn | Từ chối hoặc yêu cầu xác minh lại |
| JWT có `scope` nhưng chưa verify | Payload giải mã trông hợp lệ | Từ chối trước khi xác minh |
| `scope` sai định dạng | Claim không tuân hợp đồng issuer | Từ chối/không cấp scope không xác định |
| Token service gọi nhầm API | Service token có `aud=orders` gửi `billing` | Billing từ chối |
| Client credentials sai tenant | Service có `orders:read` nhưng không được đọc tenant B | Từ chối |
| Role bị thu hồi khi token còn hạn | Token cũ vẫn có `orders:read` | Quyền hiện hành được thực thi theo cam kết thu hồi |
| Cache quyết định cũ | Cache `allow` trước khi policy đổi | Không dùng quyền cũ vượt thời gian cho phép |
| Client tự thay tenant ID | Đổi `tenantId` trong body/query | Không mở rộng phạm vi |
| ID token gọi resource server | Token có `openid profile` | Không được chấp nhận như access token |

### Kiểm thử tự động minh họa

```ts
describe("GET /orders/:id", () => {
  it("từ chối token hợp lệ nhưng thiếu orders:read", async () => {
    const token = await issueTestAccessToken({
      subject: "user_A",
      audience: "orders-api",
      scopes: ["orders:export"]
    });
    const response = await api.get("/orders/42", { token });
    expect(response.status).toBe(403);
  });

  it("từ chối đọc object tenant khác dù scope đủ", async () => {
    await seedOrder({ id: "42", tenantId: "tenant_B" });
    const token = await issueTestAccessToken({
      subject: "user_A",
      audience: "orders-api",
      tenantId: "tenant_A",
      scopes: ["orders:read"]
    });
    const response = await api.get("/orders/42", { token });
    expect([403, 404]).toContain(response.status);
  });

  it("từ chối token có audience sai", async () => {
    const token = await issueTestAccessToken({
      subject: "user_A",
      audience: "billing-api",
      scopes: ["orders:read"]
    });
    const response = await api.get("/orders/42", { token });
    expect(response.status).toBe(401);
  });
});
```

Đây là pseudocode cần fixture và test token issuer tương thích ứng dụng. Test nên kiểm tra không chỉ mã trạng thái mà cả **không có dữ liệu bị tiết lộ**, không có side effect trái phép và audit chứa decision đúng.

## 14. Bài thực hành: thiết kế scope cho hệ thống đơn hàng đa tenant

Một nền tảng có ba ứng dụng:

- **Sales Dashboard:** nhân viên được xem đơn hàng thuộc khu vực phụ trách.
- **Reporting App:** analyst được tạo báo cáo, một số người được xuất dữ liệu.
- **Background Worker:** dịch vụ tự động tổng hợp báo cáo cho những tenant được giao.

Tài nguyên là `orders` và `reports`. Mỗi record có `tenantId`, `ownerId`, `regionId` và `classification`. Một số báo cáo có thông tin nhạy cảm và yêu cầu MFA mới khi tải.

Yêu cầu thiết kế:

1. Định nghĩa các scope `orders:read`, `reports:read`, `reports:generate`, `reports:export`, `reports:download`. Nêu client nào được xin các scope này và tại sao.
2. Với `GET /orders/{id}`, lập mô hình **subject–action–resource–context**; chỉ ra chỗ kiểm tra access token và chỗ áp RBAC/ABAC/ACL.
3. Thiết kế query chỉ trả dữ liệu đúng tenant, khu vực và trường được phép. Không chấp nhận `tenantId` tự khai để mở rộng quyền.
4. Mô tả token dành cho Dashboard, token dành cho Worker và audience của từng API. Giải thích vì sao Worker có `reports:generate` không được xuất mọi báo cáo.
5. Xây cơ chế đánh giá lại quyền khi role/ACL bị thu hồi trong lúc access token còn hạn và khi job chạy nền.
6. Viết tối thiểu sáu ca kiểm thử âm tính: thiếu scope, sai audience, sai tenant, sai ACL, MFA hết hiệu lực và quyền bị thu hồi khi token còn sống.

**Tiêu chí đánh giá:** một request chỉ được cho phép khi token hợp lệ và có scope phù hợp **đồng thời** chính sách nghiệp vụ cho phép subject thao tác trên đúng resource trong ngữ cảnh hiện tại. Người dùng không thể đổi ID hoặc tham số, dùng token sai API hay tái sử dụng scope của hành động khác để lấy thêm quyền.

## 15. Những nguyên tắc cần nhớ

1. **Scope giới hạn khả năng mà access token được cấp**, không tự cấp quyền trên tất cả tài nguyên của API.
2. **Xác thực token và quyết định phân quyền là hai bước khác nhau**: kiểm tra issuer, audience, thời hạn và chữ ký/token status, rồi đánh giá scope, RBAC/ABAC, ACL, tenant và context.
3. **So khớp scope theo giá trị chính xác** và theo hợp đồng của issuer/resource server; không suy diễn wildcard hoặc quyền theo prefix nếu chưa định nghĩa.
4. **Phân biệt access token với ID token và refresh token**; không dùng sai loại token hoặc audience.
5. **Phạm vi được cấp cần tối thiểu và gắn với từng client/API**, đặc biệt trong giao tiếp giữa các dịch vụ.
6. **Quyền nghiệp vụ thay đổi ngay cả khi token còn hạn**; thiết kế kiểm tra lại, thu hồi và cache phù hợp với yêu cầu bảo mật.
7. **Thực thi ở server và kiểm thử âm tính** là điều kiện để scope thực sự giúp ngăn vượt quyền, truy cập đối tượng trái phép và rò rỉ giữa tenant.

