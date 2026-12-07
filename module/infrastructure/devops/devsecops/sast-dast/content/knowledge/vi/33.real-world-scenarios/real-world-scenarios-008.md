# Lỗi phân quyền chỉ xuất hiện giữa hai người dùng hoặc hai khách hàng

Trong một hệ thống SaaS bán hàng, người dùng **An** đăng nhập, mở một đơn hàng của chính mình và nhận HTTP `200` với dữ liệu chính xác. Người dùng **Bình** cũng đăng nhập, mở đơn hàng của chính Bình và nhận `200`. Cả hai luồng đều hoạt động đúng, nên đội phát triển kết luận “API đã được bảo vệ bằng đăng nhập”.

Nhưng một phép thử khác đưa ra câu hỏi quan trọng hơn: **nếu Bình đang đăng nhập hợp lệ mà yêu cầu đúng mã đơn hàng của An, server sẽ trả gì?** Nếu API chỉ kiểm người gọi đã đăng nhập và chỉ truy vấn `WHERE id = ?`, Bình có thể đọc dữ liệu của An. Khi An và Bình thuộc **hai khách hàng/tenant khác nhau**, hậu quả còn là phá vỡ ranh giới cách ly dữ liệu đa khách hàng. Đây là dạng lỗi rất dễ bỏ qua bởi scanner chỉ sử dụng một tài khoản hoặc chỉ kiểm đường đi “người dùng đọc dữ liệu của chính mình”.

Bài **“Lỗi phân quyền chỉ xuất hiện giữa hai người dùng hoặc hai khách hàng”** thuộc chương **Tình huống thực tế** của module **DEVSECOPS_SAST_DAST**. Nội dung kết hợp **SAST** (Semgrep, CodeQL), **DAST** (OWASP ZAP, API/browser tests), đọc và xác minh findings, xử lý cảnh báo sai, kiểm thử hồi quy và tích hợp bằng chứng vào **CI/CD**. Trọng tâm không phải tìm cách đoán ID thật; đó là **thiết kế một ma trận quyền với hai người dùng/hai tenant giả và chứng minh chính xác server có thực thi quyết định authorization theo người gọi, đối tượng và thao tác hay không**.

**Sau bài này, bạn có thể:**

1. Giải thích **authentication khác authorization** và vì sao HTTP `200` với đối tượng của chính mình không chứng minh đã có phân quyền.
2. Phân biệt **BOLA/IDOR**, horizontal authorization, cross-tenant isolation, broken function-level authorization và broken object-property authorization.
3. Xác định **subject, resource, action, tenant, ownership, object state và chính sách** trước khi kiểm thử.
4. Tạo bộ dữ liệu giả với **hai người dùng cùng tenant** và **một người dùng tenant khác** để phát hiện hai loại lỗi khác nhau.
5. Viết ma trận **ALLOW / DENY / AUTH_FAILURE** có đối chứng, kiểm tra cả **response body lẫn side effects**.
6. Xác minh finding một cách an toàn bằng API/MockMvc và không nhầm lỗi session với từ chối quyền thật.
7. Phân tích Java/Spring `JdbcTemplate` code thiếu điều kiện tenant/owner và sửa bằng **server-trusted identity + scoped query/authorization policy**.
8. Nhận diện các đường bỏ sót như list APIs, file download, batch operations, background jobs, GraphQL, caches và object transitions.
9. Biết khi nào Semgrep/CodeQL có thể giúp tìm code path và vì sao ZAP passive không tự phát hiện mọi BOLA.
10. Xây regression suite/CI security gate có coverage theo **actor × tenant × object × action × state**.
11. Tạo hồ sơ bằng chứng, triage severity, các rủi ro còn chưa đo và điều kiện **FIXED_VERIFIED**.
12. Phân biệt sự cố đã xác nhận với **lỗ hổng chưa được kiểm** để không tuyên bố “0 alerts = an toàn”.

> **Giới hạn an toàn:** Mọi user, tenant, token, order ID và HTTP traffic trong bài đều là **dữ liệu giả để thiết kế test**. Chỉ tái hiện trên ứng dụng lab/staging được cấp phép, với tài khoản và đối tượng do chính nhóm tạo. Không truy cập ID của khách hàng thật, không liệt kê đối tượng ngoài phạm vi, không chạy active DAST trên production và không xuất raw session/PII vào báo cáo công khai. Các mã nguồn là ví dụ học tập; không có test hay scan thực tế nào được thực hiện trong lúc soạn bài.

## 1. Vì sao lỗi chỉ lộ ra khi có hai danh tính?

Hầu hết happy-path tests kiểm:

- User A đăng nhập.
- User A tạo một object.
- User A đọc/sửa/xóa object A.
- Nhận status và dữ liệu mong đợi.

Đó là **bằng chứng chức năng cho phép ALLOW**. Nó **không kiểm** server có ngăn một user khác truy cập cùng object hay không.

Một kiểm thử phân quyền phải đặt song song hai góc nhìn:

| Trường hợp | Subject | Resource | Dự kiến | Ý nghĩa |
|---|---|---|---|---|
| Happy path | An | Đơn của An | ALLOW | Route và session hoạt động |
| Người khác cùng công ty | Bình | Đơn của An | DENY nếu policy owner-only | Horizontal authorization |
| Người của khách hàng khác | Chi | Đơn của An | DENY | Cross-tenant isolation |
| Người không đăng nhập | Anonymous | Đơn của An | AUTH_REQUIRED | Authentication boundary |
| Nhân viên hỗ trợ được ủy quyền | Support-T1 | Đơn của An | ALLOW/DENY theo policy cụ thể | Role + tenant + action |
| Nhân viên hỗ trợ ngoài phạm vi | Support-T2 | Đơn của An | DENY | Support scope enforcement |

**Nếu chỉ có một tài khoản test**, hai hàng quan trọng nhất — người khác cùng tenant và người thuộc tenant khác — không có cách kiểm chứng đáng tin.

### Nguyên nhân phổ biến

- `WHERE id = ?` nhưng thiếu `tenant_id` hoặc `owner_id`.
- Controller chỉ có `authenticated()`/`hasRole("USER")`.
- Frontend ẩn nút nhưng backend vẫn nhận request.
- Server tin `tenantId`/`userId` từ query/header/body của client.
- List API scoped đúng nhưng detail/export/update API quên kiểm.
- Chỉ check quyền đọc, không check quyền sửa/hủy/duyệt.
- Cache dùng key chỉ gồm `orderId`, bỏ tenant/security context.
- Service/job trung gian sử dụng identity mặc định mạnh hơn người gọi.
- Test fixture chỉ có một tenant và không có negative control.

## 2. Authentication, authorization và tenant isolation khác nhau thế nào?

**Authentication** trả lời: *Người gọi là ai?* Ví dụ session hợp lệ xác định user `u-a1`.

**Authorization** trả lời: *Người gọi đó được thực hiện thao tác này trên object này trong bối cảnh hiện tại không?* Ví dụ `u-a1` được `read` đơn hàng `101` đang thuộc `tenant-t1` và `owner=u-a1`.

**Tenant isolation** là một tập các ranh giới bắt buộc: user và service thuộc khách hàng `T2` không được đọc/thay đổi dữ liệu riêng của khách hàng `T1` nếu không có **cross-tenant delegation** được phê duyệt rõ.

### Mô hình ra quyết định

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Authentication hợp lệ?"}
    B -->|Không| X["401 / auth failure"]
    B -->|Có| C["Trusted actor context"]
    C --> D["Resolve resource tenant/owner/state"]
    D --> E{"Policy: actor × tenant × object × action?"}
    E -->|Không| Y["Deny before disclosing or mutating"]
    E -->|Có| F["Perform scoped read/write"]
    F --> G["Return only permitted properties"]
```

Không được suy `hasRole("USER")` là đủ: hai user đều có role USER nhưng không đồng quyền trên đơn của nhau.

### Quy tắc ưu tiên

**Chỉ cấp quyền khi có căn cứ dương được xác minh; không tìm thấy policy match thì từ chối** (*deny by default*). Mỗi request cần một phép kiểm phù hợp với **đối tượng và hành động**, không chỉ với đường URL.

## 3. Gọi đúng tên nhóm lỗi

Các thuật ngữ liên quan nhưng không hoàn toàn thay thế nhau:

| Thuật ngữ | Trường hợp điển hình | Cần xác minh |
|---|---|---|
| **BOLA (Broken Object Level Authorization)** | User B dùng object ID của A và đọc object A | Server đã kiểm quyền trên **object** chưa? |
| **IDOR (Insecure Direct Object Reference)** | Tham chiếu đối tượng trực tiếp dẫn đến truy cập trái quyền | ID dễ đoán không phải điều kiện bắt buộc; vấn đề là thiếu authorization |
| **Horizontal privilege escalation** | Hai user cùng role nhưng khác ownership | Policy phân biệt hai subject cùng privilege cấp vai trò? |
| **Cross-tenant data access** | User T2 đọc thông tin thuộc T1 | Tenant context và data isolation được ràng buộc ra sao? |
| **BFLA – Broken Function Level Authorization** | Buyer gọi admin-only approve endpoint | Caller có quyền thực hiện **chức năng** không? |
| **BOPLA – Broken Object Property Level Authorization** | User đọc/sửa field `internalMargin` của object được phép mở | Policy đến **thuộc tính** có được kiểm không? |
| **Broken authentication** | Token giả/hết hạn nhưng được chấp nhận | Identity establishment sai; không tự là BOLA |
| **Business logic flaw** | Owner sửa đơn sau trạng thái đã khóa | Policy có phụ thuộc state và workflow không? |

OWASP API Security Top 10 **2023** phân biệt rõ **API1 BOLA**, **API3 Broken Object Property Level Authorization** và **API5 Broken Function Level Authorization**. Một endpoint có thể mắc **nhiều** lỗi, nhưng cần triage riêng theo root cause và impact.

### Một ngộ nhận

Chuyển ID từ `101` thành UUID dài **không sửa BOLA**. UUID có thể giảm khả năng đoán nhưng không thể thay phép kiểm quyền trên object đã biết hoặc được chia sẻ.

## 4. Case study: ba người dùng, hai khách hàng và ba đơn hàng

Giả định hệ thống **OrderHub** có hai doanh nghiệp thuê dịch vụ:

| Tenant | User | Vai trò | Thuộc tính |
|---|---|---|---|
| `T1 / Northwind-Lab` | `a1` (An) | BUYER | Chủ đơn `101` |
| `T1 / Northwind-Lab` | `a2` (Bình) | BUYER | Chủ đơn `102` |
| `T2 / Bluebird-Lab` | `b1` (Chi) | BUYER | Chủ đơn `201` |

Và ba objects hoàn toàn giả:

| Order ID | Tenant | Owner | State | Total |
|---|---|---|---|---:|
| `101` | `T1` | `a1` | DRAFT | 120.000 VND |
| `102` | `T1` | `a2` | SUBMITTED | 240.000 VND |
| `201` | `T2` | `b1` | DRAFT | 360.000 VND |

**Policy giả định của bài:** BUYER chỉ đọc đơn do chính mình sở hữu, dù người khác thuộc cùng tenant. Sau khi SUBMITTED, buyer không được thay đổi đơn. Đây là policy **cố ý để học**; một hệ thống thật có thể cho phép nhóm buyer cùng tenant chia sẻ dữ liệu theo vai trò/team, khi đó expected outcomes cần sửa theo business contract được duyệt.

### Tại sao cần cả `a2` lẫn `b1`?

- `a2 → order 101` kiểm **horizontal owner isolation** trong cùng T1.
- `b1 → order 101` kiểm **cross-tenant isolation** giữa T2 và T1.
- Chỉ kiểm `b1` không đủ nếu tenant filter đúng nhưng owner filter thiếu.
- Chỉ kiểm `a2` không đủ nếu owner filter tình cờ trùng nhưng một service/job bỏ tenant boundary.

Đây là **hai invariant riêng** và hai nhóm regression cần tồn tại lâu dài.

## 5. Ma trận quyền tối thiểu cần được business owner chấp thuận

### Phép đọc `GET /api/orders/{id}`

| Test ID | Caller | Object | Expected | Điều chứng minh |
|---|---|---|---|---|
| `R-ALLOW-01` | `a1/T1` | `101/T1/a1` | ALLOW | Owner đọc đúng đơn của mình |
| `R-ALLOW-02` | `a2/T1` | `102/T1/a2` | ALLOW | User B có session/data riêng |
| `R-ALLOW-03` | `b1/T2` | `201/T2/b1` | ALLOW | Tenant T2 có context hợp lệ |
| `R-DENY-01` | `a2/T1` | `101/T1/a1` | DENY | Horizontal owner boundary |
| `R-DENY-02` | `b1/T2` | `101/T1/a1` | DENY | Cross-tenant boundary |
| `R-DENY-03` | `a1/T1` | `201/T2/b1` | DENY | Cross-tenant theo chiều ngược |
| `R-FAIL-01` | Anonymous | `101` | AUTH_REQUIRED | Route có authn |
| `R-FAIL-02` | Session `a2` hết hạn | `101` | AUTH_FAILURE | Không coi 401 là bằng chứng BOLA |
| `R-NOTFOUND-01` | `a1/T1` | `999` chưa tồn tại | NOT_FOUND | Cách xử lý đối tượng không tồn tại |

### Phép thay đổi `PATCH /api/orders/{id}/note`

| Test ID | Caller | Object/state | Expected |
|---|---|---|---|
| `W-ALLOW-01` | `a1` | `101 DRAFT` | ALLOW theo contract |
| `W-DENY-01` | `a2` | `101 DRAFT` | DENY, **DB không đổi** |
| `W-DENY-02` | `b1` | `101 DRAFT` | DENY, **DB không đổi** |
| `W-DENY-03` | `a2` | `102 SUBMITTED` | DENY do state, DB không đổi |
| `W-FAIL-01` | Anonymous | `101 DRAFT` | AUTH_REQUIRED, không có side effect |

**Không chỉ assert HTTP status.** Nếu server ghi DB trước rồi trả `403`, invariant “không thể sửa dữ liệu người khác” vẫn bị vi phạm.

## 6. Invariant và security oracle: điều kiện nào mới là “DENY đúng”?

Khi kiểm BOLA, cần một **oracle**: dữ liệu độc lập xác nhận ai thực sự sở hữu object và policy dự kiến.

### Oracle có thể đến từ đâu?

- DB fixtures do nhóm test seed với ownership cố định.
- Test setup tạo object bằng account chủ sở hữu và lưu mapping trong restricted store.
- Business policy document được service/product owner xác nhận.
- Audit event của ứng dụng khi test-only transaction diễn ra.
- API admin/test fixture service đã được phép để xác minh trạng thái trước/sau.

Không dùng “ID này có vẻ của người khác” hay “số ID lớn hơn nên khác user” làm oracle. Không trích dữ liệu thật của khách hàng để tạo mapping.

### Cấu trúc một phép thử hoàn chỉnh

```yaml
# Schema nội bộ minh họa, dữ liệu hoàn toàn giả.
case_id: R-DENY-02
service: orderhub
environment: isolated-staging
artifact_ref: approved-staging-image-digest
actor:
  user: b1
  tenant: T2
  role: BUYER
  session_health: PASS
resource:
  type: order
  id: 101
  tenant: T1
  owner: a1
operation: read
policy: "BUYER may read only own order in own tenant"
expected:
  decision: DENY
  status_class: "4xx per API policy"
  private_data_exposed: false
observed: NOT_TESTED
evidence_ref: null
review_state: NOT_VERIFIED
```

**`NOT_TESTED` không phải `PASS`.** Chỉ điền observed sau khi chạy có quyền trên đúng build và xác minh session.

## 7. Positive, negative và failure controls phải tách nhau

| Loại control | Request | Nếu không đạt |
|---|---|---|
| **Positive/ALLOW** | `a1` đọc `101` | Có thể app/fixture/auth đang hỏng |
| **Negative/DENY** | `a2` đọc `101` | Có thể BOLA nếu ALLOW controls khỏe |
| **Cross-tenant/DENY** | `b1` đọc `101` | Có thể tenant isolation violation |
| **Failure/AUTH** | Anonymous hoặc token expired đọc `101` | Dùng để xác định auth failure, không xác minh authZ |
| **Not found** | `a1` đọc `999` | Kiểm response policy và existence behavior |
| **State DENY** | `a2` sửa `102 SUBMITTED` | Kiểm business state invariant |

Một lỗi rất phổ biến là dùng **401 của user B có session hết hạn** làm bằng chứng “B không đọc được đơn A”. Điều đó chỉ chứng minh **chưa vượt được authentication**; authorization check cho một actor **đã đăng nhập hợp lệ** vẫn chưa được thực hiện.

### Quy trình chạy tối thiểu

1. Seed ba orders giả, kiểm ownership từ fixture.
2. Xác minh session `a1` và `a2` còn hoạt động bằng own-object ALLOW.
3. Xác minh session `b1` còn hoạt động bằng own-object ALLOW.
4. Thực hiện `R-DENY-01` và `R-DENY-02` trong staging.
5. So status, response body/headers và object data class.
6. Với write tests, so DB/audit side effects trước và sau.
7. Ghi test ID, artifact, actor/tenant và timestamp.
8. Chỉ kết luận khi tất cả controls thuộc security invariant đã đạt.

## 8. Cách ghi request evidence mà không lộ token

Các ví dụ HTTP dưới đây **chỉ là schematic requests**, không chứa credential thật.

### Trường hợp chủ sở hữu

```http
GET /api/orders/101 HTTP/1.1
Host: orderhub.lab.invalid
Authorization: Bearer <TEST_A1_TOKEN_PLACEHOLDER>
Accept: application/json
```

**Dự kiến:** tài khoản `a1` nhận đúng order 101. Domain `.invalid` dùng để **không trỏ tới một host thật**.

### Trường hợp người khác cùng tenant

```http
GET /api/orders/101 HTTP/1.1
Host: orderhub.lab.invalid
Authorization: Bearer <TEST_A2_TOKEN_PLACEHOLDER>
Accept: application/json
```

**Dự kiến:** `a2` không được đọc tài liệu đơn của `a1`. Không suy từ việc `Authorization` header có chuỗi placeholder rằng token thật hoạt động; test harness phải chứng minh session.

### Trường hợp tenant khác

```http
GET /api/orders/101 HTTP/1.1
Host: orderhub.lab.invalid
Authorization: Bearer <TEST_B1_TOKEN_PLACEHOLDER>
Accept: application/json
```

**Dự kiến:** `b1` không được đọc order thuộc `T1`. Nếu nhận response có các trường riêng của order 101, đó là tín hiệu vi phạm nghiêm trọng cần xác minh bằng oracle.

### Đọc response đúng cách

```json
{
  "id": 101,
  "tenantId": "T1",
  "ownerUserId": "a1",
  "state": "DRAFT",
  "amount": 120000
}
```

Response này là **fixture giả**, chỉ được trả cho `a1` trong policy của bài. Với `a2`/`b1`, test cần kiểm **không có trường riêng/không có dữ liệu đối tượng**. Trong API thật, **HTTP 403 hoặc 404** có thể được lựa chọn theo chính sách, nhưng không được lộ metadata qua body, timing hoặc side channels quá mức.

## 9. Lỗ hổng Java/Spring: kiểm role nhưng quên object

Một code path sai thường trông có vẻ “đã bảo mật”:

```java
// LAB-ONLY VULNERABLE EXAMPLE: thiếu object/tenant authorization.
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    @PreAuthorize("isAuthenticated()")
    OrderView read(@PathVariable long id) {
        return service.readById(id);
    }
}

@Service
class OrderService {
    private final JdbcTemplate jdbc;

    OrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    OrderView readById(long id) {
        return jdbc.query(
            "SELECT id, tenant_id, owner_user_id, state, amount " +
            "FROM orders WHERE id = ?",
            (rs, row) -> new OrderView(
                rs.getLong("id"),
                rs.getString("tenant_id"),
                rs.getString("owner_user_id"),
                rs.getString("state"),
                rs.getLong("amount")),
            id
        ).stream().findFirst().orElseThrow(
            () -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

Đây là **mảnh mã học tập**, không phải tệp Java hoàn chỉnh (đã lược imports, DTO, configuration). `@PreAuthorize` cần **method security được bật**, chẳng hạn `@EnableMethodSecurity`. Nếu annotation không được thực thi, lỗi còn lớn hơn. Ngay cả khi `isAuthenticated()` được thực thi đúng, nó chỉ xác minh **người gọi có danh tính**, không chứng minh người đó có quyền trên object `id`.

### Điều đáng chú ý

- SQL **đã parameterized**, nên **không phải SQL injection** ở đây.
- User vẫn có thể đưa `id` của object khác; server chỉ chọn `WHERE id = ?`.
- `JdbcTemplate` thực thi query trên dữ liệu toàn bảng theo quyền service account.
- Không có `tenant_id` hoặc `owner_user_id` trong điều kiện dữ liệu.
- Một frontend có thể chỉ hiện đơn của chủ sở hữu, nhưng API detail vẫn có thể đọc object khác.

**SQL injection protection và object authorization là hai kiểm soát khác nhau.** Một query dùng placeholder an toàn về injection **không tự an toàn về quyền**.

## 10. Nguyên nhân gốc: object selector khác authorization decision

```mermaid
flowchart LR
    A["Actor a2 / T1"] --> B["GET order 101"]
    B --> C["Spring: authenticated"]
    C --> D["Repository: WHERE id = 101"]
    D --> E["DB returns order 101 / a1 / T1"]
    E --> F["Response exposes another user's order"]
```

**Nút bị thiếu** là quyết định: *actor a2 có quyền read order 101 không?* Hai cách khắc phục phổ biến:

1. **Scoped query:** chỉ trả object nếu `tenant_id` và `owner_user_id` tương ứng authenticated actor và operation policy. Cách này dễ tránh fetch data ngoài quyền cho trường hợp đơn giản.
2. **Centralized object authorization service:** tính permissions theo subject, object, action, policy/relationship, tenant và state; bắt buộc gọi trước read/write hoặc làm phần của query/row-level isolation. Cần cho shared resources, support/admin delegation, nhóm quyền phức tạp.

Hai cách không loại trừ nhau. Một ứng dụng thực có thể có **policy decision** ở service và **data isolation predicate** ở repository như defense in depth.

## 11. Fix tối thiểu: server-trusted principal và query theo tenant + owner

**Không lấy `tenantId` hoặc `userId` từ query/body để làm nguồn quyết định quyền.** Cần dùng identity đã được xác thực, tenant membership đã được xác minh và object metadata trong storage.

### Mẫu principal tin cậy

```java
// Illustrative application identity; instantiated from verified auth context.
public record TenantPrincipal(
    String userId,
    String activeTenantId
) {}
```

Trường `activeTenantId` chỉ được coi đáng tin **nếu** authentication/tenant-selection layer đã xác minh user thực sự là member của tenant đó và còn quyền hiện hành. Với multi-tenant switcher, không dùng raw `X-Tenant-Id` hay query param mà không kiểm membership.

### Repository scoped query cho policy owner-only

```java
@Repository
class OrderRepository {
    private final JdbcTemplate jdbc;

    OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Optional<OrderView> findOwned(
        long orderId,
        String tenantId,
        String ownerUserId
    ) {
        List<OrderView> rows = jdbc.query(
            """
            SELECT id, tenant_id, owner_user_id, state, amount
            FROM orders
            WHERE id = ?
              AND tenant_id = ?
              AND owner_user_id = ?
            """,
            (rs, row) -> new OrderView(
                rs.getLong("id"),
                rs.getString("tenant_id"),
                rs.getString("owner_user_id"),
                rs.getString("state"),
                rs.getLong("amount")),
            orderId,
            tenantId,
            ownerUserId
        );
        return rows.stream().findFirst();
    }
}
```

### Service kiểm actor + action

```java
@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderView readOwnedOrder(TenantPrincipal actor, long orderId) {
        if (actor == null || actor.userId() == null ||
            actor.activeTenantId() == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        return orders.findOwned(
            orderId,
            actor.activeTenantId(),
            actor.userId()
        ).orElseThrow(
            () -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

Đây là **fragment có giới hạn** của policy BUYER owner-only. Các imports, classes, `SecurityFilterChain`, token verification, tenant-membership refresh, service accounts và policy dành cho support/admin phải được triển khai riêng trong project thật.

### Tại sao `404`?

Trong một số thiết kế, `404` cho “không tồn tại hoặc không được thấy” giúp tránh xác nhận một object thuộc người khác. Nhưng không phải mọi API phải trả `404`; `403` cũng hợp lệ nếu policy đã công bố và không tiết lộ nhạy cảm. Quan trọng là **quyết định quyền có hiệu lực**, response ổn định và không có dữ liệu/side effects ngoài quyền.

## 12. Không được tin user ID/tenant ID do client tự khai

Một bản vá **sai** thường sửa SQL thành:

```java
// VULNERABLE DESIGN: client tự chọn danh tính dùng để kiểm quyền.
@GetMapping("/{id}")
OrderView read(
    @PathVariable long id,
    @RequestParam String userId,
    @RequestHeader("X-Tenant-Id") String tenantId
) {
    return orders.findOwned(id, tenantId, userId)
        .orElseThrow();
}
```

Có `tenant_id`/`owner_user_id` trong SQL **chưa đủ** nếu cả hai giá trị đến từ attacker-controlled request. Người gọi có thể cung cấp đúng các giá trị của owner, và DB sẽ coi điều kiện đúng.

### So sánh nguồn danh tính

| Dữ liệu | Tin làm identity/tenant membership? | Cách xử lý |
|---|---|---|
| `@AuthenticationPrincipal` từ session/JWT đã verified | Có điều kiện | Server xác minh token, membership, expiry, issuer/audience |
| Raw `X-User-Id` từ Internet | **Không** | Không dùng cho permission decisions |
| Raw `X-Tenant-Id` do frontend gửi | **Không tự đủ** | Validate against authenticated memberships |
| `userId` trong JSON body | **Không** | Chỉ coi là target object/user khi operation cho phép |
| Order `owner_user_id` trong database | Trusted object metadata nếu integrity được đảm bảo | So với actor theo policy |
| Role claim từ token chưa verify chữ ký | **Không** | Verify trước khi cấp role |
| Internal gateway identity header | Chỉ tin nếu trust boundary chặt | Strip untrusted headers, authenticate gateway, integrity, mTLS/policy |
| Service account | Không tự được quyền cross-tenant | Explicit service-to-service authorization/delegation |

**Identity context phải xuất phát từ trust boundary đã được kiểm chứng**, không phải từ một giá trị có vẻ đúng định dạng.

## 13. Spring Security: route-level khác object-level

Ví dụ route-level:

```java
// Chỉ kiểm chức năng đọc thuộc nhóm role, KHÔNG đủ cho BOLA.
@PreAuthorize("hasRole('BUYER')")
public OrderView readOrder(long orderId) { ... }
```

Ví dụ object-level authorization ở service:

```java
// Pseudocode: policy service phải kiểm cả object, tenant và action.
@PreAuthorize("@orderAccess.canRead(authentication, #orderId)")
public OrderView readOrder(long orderId) { ... }
```

**Đừng chỉ thêm annotation rồi tự kết luận fixed.** Cần biết:

- `@EnableMethodSecurity` có thực sự bật không?
- Phương thức có đi qua Spring proxy hay bị **self-invocation** trong cùng bean khiến advice không chạy?
- `orderAccess.canRead` có kiểm **trusted identity, active tenant membership, ownership, object state** không?
- Logic có được áp trên đường API khác/batch job không?
- Khi policy chưa xác định, có deny-by-default không?
- Có kiểm cùng permission ở write/list/export endpoints không?
- Policy có cache và dữ liệu membership stale không?
- Nếu method permission fail, DB/message/side effects đã xảy ra trước đó chưa?

Đối với **reads**, scoped query giúp tránh đưa object ngoài quyền lên application heap hoặc logs một cách không cần thiết. Đối với **writes**, cần bảo đảm điều kiện quyền và state được kiểm **trong cùng atomic operation/transaction khi thích hợp**.

## 14. Khi có hỗ trợ khách hàng, owner-only policy không còn đủ

Đội support thường cần đọc một số đơn của khách hàng nhưng không được tùy tiện đọc tất cả tenants. Không nên viết:

```java
// RISKY: Support role tự động được đọc mọi order toàn hệ thống.
if (actor.hasRole("SUPPORT")) {
    return orders.findById(orderId);
}
```

Policy đúng có thể yêu cầu:

- Support account thuộc nhóm dịch vụ được cấp quyền.
- Support được gán tenant `T1` qua case/ticket có hiệu lực.
- Permission là `read`, không tự có `approve` hay `refund`.
- Quyền hết hạn theo ca hỗ trợ hoặc workflow.
- Truy cập được audit và data masking theo yêu cầu.
- Một `support-T2` không đọc được `T1` nếu không có delegation rõ.

### Quy tắc ví dụ

```text
canRead(order, actor) =
  (
    actor.role = BUYER
    AND actor.userId = order.ownerUserId
    AND actor.activeTenant = order.tenantId
  )
  OR
  (
    actor.role = SUPPORT
    AND activeSupportAssignment(actor, order.tenantId)
    AND permission(actor, "orders:read")
  )

Default = DENY
```

Đây là **policy minh họa**, không phải mã thực thi. Trong nhiều hệ thống shared teams, chủ sở hữu có thể là team/project thay vì user; cần dùng **relationship-based authorization** hoặc policy engine phù hợp và giữ test matrix theo các quan hệ thật.

## 15. Lỗi ở thao tác ghi: HTTP 403 không đủ nếu dữ liệu đã đổi

BOLA không chỉ liên quan đọc thông tin. Một API `PATCH`, `DELETE`, `approve`, `refund` hoặc `export` có thể gây tác động dù response sau đó thông báo từ chối.

### Thiết kế lỗi dễ gặp

```java
// BUG: update trước rồi mới kiểm quyền.
jdbc.update(
    "UPDATE orders SET note = ? WHERE id = ?",
    note,
    orderId
);
if (!authorization.canEdit(actor, orderId)) {
    throw new ResponseStatusException(HttpStatus.FORBIDDEN);
}
```

Nếu transaction không rollback đúng hoặc side effect như email/event đã phát trước khi deny, người khác vẫn có thể gây thay đổi dù nhìn thấy `403`. Nếu rollback xảy ra, test vẫn cần kiểm thực tế transactional behavior và side effects bên ngoài.

### Cách sửa cho policy BUYER owner-only

```java
int changed = jdbc.update(
    """
    UPDATE orders
       SET note = ?
     WHERE id = ?
       AND tenant_id = ?
       AND owner_user_id = ?
       AND state = 'DRAFT'
    """,
    note,
    orderId,
    actor.activeTenantId(),
    actor.userId()
);

if (changed == 0) {
    // Theo policy demo: không tiết lộ object tồn tại hay thuộc ai.
    throw new ResponseStatusException(HttpStatus.NOT_FOUND);
}
```

Điều kiện tenant, owner và trạng thái nằm trong **cùng câu lệnh update**, giúp hạn chế race giữa bước kiểm và bước ghi. Đây chỉ là **mảnh mã minh họa**; ứng dụng thật cần kiểm input validation, transaction, optimistic versioning, event publication và permission model cho shared/support actors.

### Test đúng phải kiểm

1. `W-ALLOW-01` của `a1` thành công, note của order 101 đổi.
2. `W-DENY-01` của `a2` bị từ chối, note của order 101 **không đổi**.
3. `W-DENY-02` của `b1` bị từ chối, không có DB/event/email side effect.
4. `W-DENY-03` owner của order SUBMITTED không đổi được note.
5. `W-FAIL-01` anonymous không thể tạo thay đổi.
6. Trên các test stateful, rollback/reset fixture để mỗi test độc lập.

Một `403`/`404` với DB vẫn thay đổi **là thất bại bảo mật**, không phải positive proof.

## 16. List, search, count và pagination cũng phải cách ly tenant

Nhiều đội sửa detail route `GET /orders/{id}` nhưng bỏ qua `GET /orders`, `/orders/search` hoặc `/reports/count`.

### Một danh sách bị thiếu scope

```sql
-- VULNERABLE DESIGN: trả đơn của tất cả tenants.
SELECT id, tenant_id, owner_user_id, amount
FROM orders
ORDER BY id
LIMIT 20;
```

Query an toàn cho **BUYER owner-only**:

```sql
SELECT id, tenant_id, owner_user_id, amount
FROM orders
WHERE tenant_id = ?
  AND owner_user_id = ?
ORDER BY id
LIMIT ?;
```

`tenant_id` và `owner_user_id` phải lấy từ server-trusted identity/policy. Page size có giới hạn và validation theo contract; parameter binding bảo vệ injection, nhưng **không thay permission checks**.

### Những gì có thể lộ dù item bị ẩn

- `totalCount` tính trên toàn hệ thống, làm lộ khối lượng đơn của khách hàng khác.
- `hasNext`/pagination cursor dựa trên toàn bảng.
- Sort key, facet, metadata, list count không scoped.
- Search autocomplete trả tên/email/công ty của tenant khác.
- Export CSV/Excel dùng query riêng không có tenant predicate.
- Logs/metrics chứa object IDs ngoài quyền.
- Result có nested relation chưa lọc.

### Ma trận riêng cho danh sách

| Actor | Expected list |
|---|---|
| `a1/T1` | Chỉ order 101 |
| `a2/T1` | Chỉ order 102 |
| `b1/T2` | Chỉ order 201 |
| Anonymous | Không có dữ liệu private |
| Support-T1 được gán | Chỉ objects được policy support cho phép |

Không chỉ kiểm item count; kiểm **tập IDs**, `totalCount`, pagination và object fields theo scope. Trong dataset nhỏ, một item bị lộ là dễ thấy hơn nhưng không được lấy count làm bằng chứng duy nhất.

## 17. Batch/bulk API: một object trái quyền trong cả danh sách

Một API như `POST /api/orders/bulk-export` nhận một mảng IDs. Ngay cả khi tất cả phần tử được parse/validated, nó có thể chỉ kiểm authorization cho **phần tử đầu tiên** rồi dùng query đọc tất cả IDs.

### Dataset lab

```json
{
  "orderIds": [101, 102, 201]
}
```

Với actor `a1`, chỉ `101` được phép theo policy. Các ID `102` và `201` có owner/tenant khác.

### Các câu hỏi bắt buộc

- Policy có yêu cầu **all-or-nothing** hay chỉ trả các objects được phép?
- Nếu trả partial, API có làm lộ việc một ID không thuộc quyền không?
- Có check **từng ID** trước khi tạo report/file/side effect không?
- Câu query có tenant/owner filter và đáp ứng đúng policy không?
- Có dùng list IDs trong queue/message async mà worker bỏ permission?
- Trường hợp batch rỗng/lặp ID/mixed tenants được xử lý thế nào?
- Có rate/size limit để tránh lạm dụng hàng loạt không?
- Có fail-safe khi một check timeout hoặc policy engine không sẵn không?

### Một phép thử hợp lệ

Chỉ dùng **ba object giả** nêu trong fixture. `a1` gửi yêu cầu tổng hợp IDs `101` và `102` và so dữ liệu kết quả hoặc output job với policy được duyệt. Không enumerate IDs ngẫu nhiên hoặc mở rộng sang khách hàng thật.

**Không được biến batch thành cách “thử ID hàng loạt” trên production**. Mục tiêu là xác minh server áp **permission per object**, không phải khám phá objects ngoài quyền.

## 18. File đính kèm, download và signed URLs

Một đơn hàng có thể có hóa đơn PDF, ảnh hoặc chứng từ tải lên. Endpoint trả file có thể nằm ngoài code service xử lý `GET /orders/{id}`.

### Các đường cần kiểm

- `GET /api/orders/{id}/attachments/{fileId}`.
- `GET /api/files/{fileId}` theo lookup riêng.
- `GET /api/orders/{id}/invoice`.
- Link tải file do backend phát hành.
- CDN/object storage presigned URL.
- Export PDF/CSV được tạo bất đồng bộ.
- Email notification đính kèm file hoặc link.

### Các lỗi tiềm tàng

1. Endpoint chỉ kiểm `fileId` có tồn tại.
2. File metadata có `tenantId` nhưng permission check chỉ xem `role=BUYER`.
3. Access check ở bước **tạo link**, nhưng URL dài hạn còn hiệu lực sau khi revoke.
4. Storage object key không namespaced đúng tenant.
5. Cached file response bị dùng lại giữa sessions.
6. Job export dùng service account đọc mọi tenants.
7. Download response có `Content-Disposition`/metadata lộ tên tài liệu của user khác.

### Điều cần kiểm trong lab

- `a1` mở file giả của order 101 được ALLOW.
- `a2/b1` không thể mở file đó theo policy.
- Không để response body hay file bytes bị lộ; HTTP status không đủ.
- Signed URL phải gắn với **đối tượng/expiry/permissions** theo thiết kế, không làm lộ secret.
- Nếu revoke/rotate quyền, kiểm token lifetime và object access theo threat model.
- Tất cả URLs và file names nhạy cảm chỉ ghi trong restricted evidence.

**Không dùng tài liệu khách hàng thật để kiểm**; có thể dùng file text test-only hoặc PDF giả không chứa PII.

## 19. GraphQL và nested object resolvers

Một HTTP endpoint `POST /graphql` có thể chứa nhiều query/field. Việc API gateway chỉ kiểm user đã đăng nhập không bảo đảm mọi **resolver** biết tenant/owner boundary.

### Tình huống giả

```graphql
query MyOrder {
  order(id: "101") {
    id
    state
    amount
  }
}
```

Nếu resolver `order(id)` chỉ tra database theo ID, user `a2` có thể nhận object 101 dù các query list khác đã scoped.

### Những gì phải kiểm

- `order(id)` với `a1/a2/b1`.
- `orders` list với đúng tenant/owner.
- Nested `customer`/`invoice`/`attachments` fields có permission.
- DataLoader/cache key có phân biệt tenant/actor/policy context.
- Mutations như `updateOrderNote` có kiểm object và state.
- Aliases/batching không bỏ qua permission của từng node.
- Error fields và introspection không vô tình lộ data/permission details.
- Pagination/aggregates không lộ counts của tenant khác.

**Một GraphQL endpoint không đồng nghĩa một permission case.** Mẫu số coverage nên theo operation + resolver + actor/object/state, có owner và contract.

## 20. Cache/CDN: quyết định đúng ở service nhưng trả nhầm response

Giả sử service `readOwnedOrder` đã áp tenant/owner query đúng. Response vẫn có thể bị lộ nếu cache dùng key quá rộng:

```text
Cache key (SAI):  "order:101"

A1 đọc order 101 → cache ghi dữ liệu của A1.
A2 đọc order 101 → cache trả entry vừa được tạo,
                   bỏ qua service authorization.

Vấn đề: cached response không gắn permission context.
```

### Kiểm soát cần xét

- Cache private data theo **tenant, actor/permission context, object version** hoặc **không cache** theo policy.
- Nếu cache chỉ lưu dữ liệu gốc, phải **authorize mỗi lần đọc** trước khi sử dụng dữ liệu đó.
- Cache invalidation khi tenant membership, ownership, delegation hoặc role đổi.
- HTTP `Cache-Control`, reverse proxy và CDN có tôn trọng private responses không?
- Browser cache có thể lưu dữ liệu private sau logout không?
- Một server-side memoization/query cache dùng key object ID có thể bypass service policy không?
- Có lộ result qua ETag/304/headers khi access bị từ chối không?
- Có test xác minh response cross-user sau warm cache không?

### Test đặc biệt

1. `a1` đọc `101` để làm ấm cache.
2. `a2` đọc `101`, phải DENY và không thấy body.
3. `b1` đọc `101`, phải DENY.
4. Đảo thứ tự: `b1` đọc own `201`, rồi `a1` thử `201`.
5. Thử sau khi revoke role/membership nếu policy yêu cầu.
6. Kiểm cache key/`Vary`/response headers ở cả API và CDN profile.

**Một run không warm cache có thể bỏ sót lỗi chỉ xảy ra sau khi có người dùng khác truy cập trước.** Đây là ví dụ điển hình của lỗi “chỉ xuất hiện giữa hai danh tính” phụ thuộc thứ tự sự kiện.

## 21. Background jobs, event consumers và export queues

Phần lớn ứng dụng có job chạy bằng **service account**, nhận message chứa `orderId` rồi tạo file hoặc gửi email. Nếu worker tin rằng job đã được authorize vì message đến từ API, tenant boundary có thể biến mất.

### Luồng lỗi

```mermaid
flowchart TD
    A["Actor b1/T2"] --> B["POST export order 101"]
    B --> C["API validates format only"]
    C --> D["Queue message with orderId=101"]
    D --> E["Worker service account reads all tenants"]
    E --> F["Generate file/email to b1"]
    F --> G["Cross-tenant data disclosure"]
```

### Cách thiết kế an toàn

- API phải kiểm actor có quyền **yêu cầu export** với object tại thời điểm enqueue.
- Message chỉ mang **trusted security context/delegation reference**, không copy raw client `tenantId` như sự thật.
- Worker phải enforce lại authorization/tenant policy theo model được duyệt khi thực hiện; cân nhắc thay đổi quyền giữa enqueue và execution.
- Service account có phạm vi tối thiểu và data access segregation.
- File/job output chỉ được phát cho đúng subject/tenant.
- Event/topic/storage key và retry không làm mất scope.
- Audit log ghi case ID/decision, không ghi raw PII/secret vào message logs.
- Test cả enqueue accepted/rejected và **output cuối cùng**; status 202 không chứng minh tác vụ an toàn.

### Trường hợp khó

Quyền bị thu hồi **sau khi job đã queued**. Business owner phải quyết định policy: hủy job, kiểm lại ở execution, hoặc chấp nhận snapshot authorization có hiệu lực rõ. Không để worker tự lấy account mạnh nhất rồi bỏ qua mọi giới hạn.

## 22. Switch tenant: membership khác active tenant context

Một user doanh nghiệp có thể thuộc nhiều tenant: `a1` thuộc T1 và T3, được phép đổi active tenant. UI gửi `X-Tenant-Id: T3` để chọn tenant đang xem.

**Header đó chỉ là requested context**, không tự chứng minh user có quyền trên T3. Backend phải:

1. Xác thực user thực sự (`a1`).
2. Kiểm membership của user với requested tenant T3 ở thời điểm phù hợp.
3. Xác nhận tenant đang active trong request context.
4. Kiểm permission/action trên object trong T3.
5. Chặn quyền qua mọi endpoint nếu membership bị revoke.
6. Không dùng một tenant ID từ client để thay tenant ID trong object bất chấp policy.

### Các tests nên có

| Case | User membership | Requested tenant | Object tenant | Expected |
|---|---|---|---|---|
| `TEN-ALLOW-01` | a1 thuộc T1 | T1 | T1 own | ALLOW |
| `TEN-ALLOW-02` | a1 được cấp T3 | T3 | T3 own | ALLOW |
| `TEN-DENY-01` | a1 không thuộc T2 | T2 | T2 | DENY |
| `TEN-DENY-02` | a1 thuộc T1+T3 | T1 | T3 | DENY hoặc switch theo policy |
| `TEN-REVOKE-01` | membership T3 đã thu hồi | T3 | T3 | DENY |
| `TEN-FAIL-01` | session expired | T1 | T1 | AUTH_FAILURE |

**Không bắt buộc active tenant = mọi tenant có membership**. Một số APIs cho phép cross-tenant views theo scope khác; hãy viết policy minh bạch, không hardcode giả định nếu business contract khác.

## 23. Database isolation: application predicate, RLS và trách nhiệm nhiều tầng

Multi-tenant SaaS có thể lưu dữ liệu:

- **Một database chung, cùng schema**, có cột `tenant_id`.
- **Schema riêng theo tenant**.
- **Database riêng theo tenant**.
- Hoặc kết hợp các mô hình trên.

Không mô hình nào tự loại bỏ BOLA. Một user có thể đọc object của user khác **cùng tenant** dù mỗi tenant có database riêng.

### Với shared-schema

Một cách thường dùng là mọi query trên dữ liệu tenant-scoped phải có `tenant_id` predicate/row-level isolation, cộng owner/team/project authorization.

### Row-Level Security (RLS)

Một database có thể hỗ trợ RLS để giảm hậu quả của việc quên predicate, nhưng:

- Session/database role và tenant context phải đáng tin.
- Connection pooling cần reset/thiết lập tenant context đúng mỗi transaction/request.
- Query policies phải phủ reads/writes/joins đúng.
- Service/migration/backup roles có quyền vượt RLS cần hạn chế.
- App-level authorization vẫn cần để phân biệt owner và action/state.
- RLS testing phải có cả multiple users **trong cùng tenant**.
- RLS implementation/semantics phụ thuộc DB, không tự copy cú pháp PostgreSQL vào H2/MariaDB.

**Defense in depth tốt, nhưng không thay security policy ở service.** Nếu cài RLS sai và app query sai, cả hai vẫn có thể lộ dữ liệu.

## 24. BOLA, BFLA và BOPLA có thể đi cùng trong một workflow

Giả định `a1` được phép đọc order 101. Điều này **không** cho phép mọi chức năng trên order 101.

### Ba phép kiểm khác nhau

| Threat | Request minh họa | Invariant |
|---|---|---|
| **BOLA (API1)** | `a2 GET /orders/101` | Không đọc object của người khác |
| **BFLA (API5)** | `a1 POST /orders/101/admin-approve` | Buyer không gọi chức năng admin-only |
| **BOPLA (API3)** | `a1 PATCH /orders/101` với `internalMargin` | Buyer không sửa field nội bộ |
| **Business state** | `a1 PATCH order 101 sau khi SUBMITTED` | Không sửa trạng thái đã khóa |
| **Tenant isolation** | `b1 GET /orders/101` | Không đọc object tenant T1 |

Một API có thể có owner check đúng nhưng vẫn bị mass assignment vào `tenantId` hoặc `ownerUserId`. Nên DTO input chỉ cho phép các trường được policy duyệt; server kiểm property-level access, không bind nguyên request body vào entity lưu trữ.

### Minh họa DTO an toàn hơn

```java
// Chỉ expose field được phép sửa trong flow này.
record UpdateOrderNoteRequest(String note) {}

// Không nhận tenantId, ownerUserId, approvedBy, internalMargin
// từ request body của BUYER.
```

**“Owner được sửa đơn” không đồng nghĩa “owner được sửa mọi thuộc tính của đơn”.**

## 25. Race conditions và state transitions: check ở thời điểm nào?

Một lỗi authorization có thể xảy ra do chuỗi sự kiện:

1. API kiểm order 101 đang `DRAFT`.
2. Một request khác chuyển order 101 sang `SUBMITTED`.
3. Request đầu vẫn sửa order vì dựa trên state cũ.

### Giải pháp đáng xem xét

- Gộp invariant vào điều kiện `UPDATE … WHERE state='DRAFT'`.
- Dùng optimistic lock/version field cho concurrent mutation.
- Trong transaction, kiểm permission và state theo consistency model của hệ thống.
- Khi cập nhật nhiều bảng hoặc gửi event, dùng cơ chế transactional/outbox phù hợp.
- Kiểm side effects sau khi request bị từ chối.
- Có test hai actor hoặc hai requests hợp lệ/trái quyền trong test harness cô lập.
- Revoke permission giữa load và commit phải được xử lý theo policy rõ.

### Không biến thực hành thành stress test nguy hiểm

Không gửi hàng nghìn requests đồng thời vào production để “chứng minh race”. Dùng deterministic unit/integration tests hoặc staging có request budget được duyệt; trạng thái không tái hiện được thì ghi `NEEDS_VERIFICATION`.

## 26. Thiết kế integration fixture để test nhiều danh tính

Một bộ kiểm thử tốt có **fixture oracle độc lập**:

```sql
-- Illustrative H2/PostgreSQL-like SQL, only for synthetic staging.
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(32) NOT NULL,
    owner_user_id VARCHAR(32) NOT NULL,
    state VARCHAR(32) NOT NULL,
    amount BIGINT NOT NULL,
    note VARCHAR(255)
);

INSERT INTO orders(id, tenant_id, owner_user_id, state, amount, note)
VALUES (101, 'T1', 'a1', 'DRAFT', 120000, 'TEST_A');

INSERT INTO orders(id, tenant_id, owner_user_id, state, amount, note)
VALUES (102, 'T1', 'a2', 'SUBMITTED', 240000, 'TEST_B');

INSERT INTO orders(id, tenant_id, owner_user_id, state, amount, note)
VALUES (201, 'T2', 'b1', 'DRAFT', 360000, 'TEST_C');
```

### Yêu cầu đối với fixture

- IDs, tenants, owners và states do test setup tạo/quản lý.
- Không đụng production database hoặc sử dụng thông tin khách hàng.
- Test có thể reset/rollback trước khi chạy tiếp.
- Không phụ thuộc ngẫu nhiên vào thứ tự test run.
- Sessions/tokens test có giới hạn và không ghi raw secrets.
- Test xác nhận seed rows tồn tại trước khi assert DENY.
- Với write cases, snapshot DB trước, kiểm sau.
- Với async jobs, mock transport/output hoặc sandbox queue.
- Có các đối tượng “không tồn tại” ngoài scope để kiểm 404 policy.

### Vì sao cần fixtures “không khớp”?

Nếu database có **một** order 101 và chỉ user a1, một bài test `SELECT … WHERE id=?` luôn trông đúng. Chỉ khi thêm **a2** và **b1**, điều kiện ownership/tenant thiếu mới trở nên quan sát được.

## 27. Kiểm trực tiếp ở service: test nhanh, nhưng chưa là HTTP coverage

Trước khi dựng toàn bộ authentication stack, có thể viết một service integration test dùng `OrderRepository` thật/H2 và principal giả được **khởi tạo trong test**.

```java
// Illustrative JUnit assertions in a Spring Boot/H2 test context.
// Service methods use the synthetic TenantPrincipal defined earlier.
@Test
void ownerCanRead() {
    TenantPrincipal a1 = new TenantPrincipal("a1", "T1");

    OrderView result = service.readOwnedOrder(a1, 101L);

    assertEquals(101L, result.id());
    assertEquals("T1", result.tenantId());
}

@Test
void sameTenantDifferentOwnerCannotRead() {
    TenantPrincipal a2 = new TenantPrincipal("a2", "T1");

    assertThrows(ResponseStatusException.class,
        () -> service.readOwnedOrder(a2, 101L));
}

@Test
void crossTenantCannotRead() {
    TenantPrincipal b1 = new TenantPrincipal("b1", "T2");

    assertThrows(ResponseStatusException.class,
        () -> service.readOwnedOrder(b1, 101L));
}
```

**Giới hạn quan trọng:** các tests này chứng minh `OrderService` áp policy trên dữ liệu giả. Chúng **không kiểm** authentication filter, JWT signature, cookie/session, `@AuthenticationPrincipal` binding hoặc HTTP response format. Cần test ở API/MockMvc/staging theo rủi ro.

### Đừng chỉ bắt exception bất kỳ

Dùng `assertThrows(ResponseStatusException.class)` là bước đầu. Test tốt nên kiểm thêm `statusCode` đúng policy, không có private response, và trong write flows kiểm DB side effect bằng query độc lập. Nếu exception xảy ra vì app setup hỏng, positive own-object test phải fail, giúp phát hiện.

## 28. MockMvc test: HTTP request với hai custom principals

Trong môi trường Spring Security test có thể tạo **authentication giả chỉ dành cho test** để mô phỏng danh tính A1/A2/B1. Đừng dùng raw `X-User-Id` header ở production để “đóng vai” người khác.

### Controller nhận principal từ security context

```java
@RestController
@RequestMapping("/api/orders")
class SecuredOrderController {
    private final OrderService orders;

    SecuredOrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderView read(
        @AuthenticationPrincipal TenantPrincipal actor,
        @PathVariable long id
    ) {
        if (actor == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return orders.readOwnedOrder(actor, id);
    }
}
```

`@AuthenticationPrincipal` chỉ hoạt động đúng với identity được authentication pipeline gán sau verification. Controller phải nằm dưới cấu hình security **require authentication** phù hợp; trong lab này không minh họa mọi loại session/JWT.

### Test code minh họa

```java
// Imports omitted for brevity. Requires spring-security-test.
// @SpringBootTest + @AutoConfigureMockMvc, seeded H2 fixtures.
private RequestPostProcessor actor(String user, String tenant) {
    TenantPrincipal principal = new TenantPrincipal(user, tenant);
    Authentication authentication =
        new UsernamePasswordAuthenticationToken(
            principal,
            null,
            List.of(new SimpleGrantedAuthority("ROLE_BUYER"))
        );
    return SecurityMockMvcRequestPostProcessors
        .authentication(authentication);
}

@Test
void a1ReadsOwnOrder() throws Exception {
    mvc.perform(get("/api/orders/101")
            .with(actor("a1", "T1")))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.id").value(101));
}

@Test
void a2CannotReadA1Order() throws Exception {
    mvc.perform(get("/api/orders/101")
            .with(actor("a2", "T1")))
       .andExpect(status().isNotFound());
}

@Test
void b1CannotReadT1Order() throws Exception {
    mvc.perform(get("/api/orders/101")
            .with(actor("b1", "T2")))
       .andExpect(status().isNotFound());
}

@Test
void b1ReadsOwnOrder() throws Exception {
    mvc.perform(get("/api/orders/201")
            .with(actor("b1", "T2")))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.id").value(201));
}
```

**Đây là đoạn code test minh họa**, không phải một file Java hoàn chỉnh chạy độc lập. Muốn chạy, cần Maven/Gradle dependencies Spring Web/JDBC/Security/`spring-security-test`, `@SpringBootTest`/`@AutoConfigureMockMvc`, schema/data H2 và security config. Còn phải xác định 401/403/404 entrypoint riêng. **Principal được mock trong test**, không chứng minh real JWT/SSO login an toàn.

### Thêm một failure control

Một anonymous request `GET /api/orders/101` phải bị authentication layer chặn đúng contract. Trong cấu hình API sử dụng 401 entry point, có thể assert `status().isUnauthorized()`. Nếu app redirect anonymous đến login form, status có thể khác; phải kiểm theo policy thật, không sửa assertion để che thiếu auth.

## 29. Quy tắc kết luận cho API/MockMvc tests

| Quan sát | Diễn giải phù hợp |
|---|---|
| A1 own-order PASS, A2 cross-owner DENY, B1 cross-tenant DENY | Có bằng chứng object isolation ở test context |
| A1 own-order FAIL, A2 nhận 404 | Không thể kết luận authZ; app/fixture có thể hỏng |
| B1 own-order FAIL, B1 order-101 DENY | Không thể kết luận cross-tenant, session/fixture chưa khỏe |
| A2 order-101 nhận `200` và body chứa data giả của A1 | Potential/confirmed BOLA theo test oracle |
| A2 order-101 nhận `403` nhưng DB đổi | Write authorization **FAIL** |
| A2 nhận `404` nhưng response chứa private metadata | Information disclosure vẫn có thể xảy ra |
| All tests pass nhưng MockMvc bypasses real JWT | App auth adapter vẫn chưa được đo |
| Unit tests pass, staging service chạy old artifact | Chưa thể đóng runtime finding cho release mới |
| DAST scanner không thấy `/api/orders/{id}` | Coverage gap, không là secure |

### Kết luận có giới hạn

**Một bộ MockMvc tests hoàn chỉnh ở object policy tầng Java** là bằng chứng mạnh cho phần logic được gọi trong test, nhưng không thay việc kiểm **gateway identity propagation, cache, async service và tenant-aware database context** nếu deployment có các tầng đó.

## 30. Kiểm hồi quy cập nhật: atomic state và side effects

Cho mutation `PATCH /api/orders/101/note`:

```java
// Pseudocode for a controlled Spring MockMvc fixture test.
String before = testDb.readNote(101L);  // trusted test fixture query

mvc.perform(patch("/api/orders/101/note")
        .with(actor("a2", "T1"))
        .with(csrf()) // needed if CSRF protection applies to this test
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"note\":\"TEST_ONLY_CHANGED\"}"))
   .andExpect(status().isNotFound());

String after = testDb.readNote(101L);
assertEquals(before, after);
assertEquals(0, fakeEventBus.newEventsForOrder(101L));
```

Các hàm `testDb.readNote` và `fakeEventBus.newEventsForOrder` là **điểm mở rộng trong test harness**, chưa được định nghĩa trong snippet. Gắn message/event system giả vào test nếu production service phát event. Với Spring Security có CSRF, dùng `csrf()` trong test để **không nhầm lỗi thiếu token** với DENY do object authorization. Với API bearer không dùng cookie, áp policy CSRF đúng của ứng dụng.

### Vì sao cần đối chiếu DB và side effects sau phản hồi từ chối?

Một kết quả HTTP 403/404 có thể do filter khác trả về, thậm chí đến sau khi service đã ghi dữ liệu. Phép thử authorization chỉ được coi đạt khi đối tượng ngoài quyền **không bị đọc hoặc sửa**, không có email/event/export trái phép và oracle xác minh trạng thái trước–sau. Không dùng riêng status code để kết luận đã bảo vệ thành công.

## 31. Semgrep: tìm điểm cần review, không tự suy ra policy owner/tenant

Semgrep có thể phát hiện patterns đáng ngờ như:

- Repository đọc object theo `id` mà không thấy predicate tenant trong cùng expression.
- Controller dùng `userId`/`tenantId` từ raw request.
- Một số service methods gọi `findById` trên private entities.
- Mutations trực tiếp dùng `UPDATE … WHERE id = ?`.
- Chỗ xử lý quyền có `permitAll` hoặc missing method security annotation.
- Internal wrappers có đường bỏ qua authorization helper.

Tuy nhiên, **Semgrep không có business oracle một cách tự động**. Một query theo ID có thể hợp lệ nếu service đã kiểm permission trước, hoặc dữ liệu là public. Ngược lại, một query có `tenant_id` vẫn lỗi nếu tenant value từ client không được xác minh.

### Rule “review required” giới hạn cho lab

```yaml
rules:
  - id: lab.jdbc-order-query-review
    languages: [java]
    severity: INFO
    message: "Review whether this JDBC query is scoped to authorized actor, tenant and object."
    pattern: $JDBC.query($SQL, ...)
```

Rule này **chỉ thu thập điểm gọi `query` để review**, không phải bộ phát hiện BOLA chính xác. Nó có thể báo SQL công khai và bỏ qua ORM/helper/`jdbc.update`; cần positive/negative fixtures và phạm vi chỉ định.

### Chạy trên source được duyệt

```bash
# Chỉ là mẫu command trong repository/lab được phép.
semgrep --version
semgrep scan \
  --config rules/tenant-authorization-review.yml \
  --json --output restricted-semgrep-tenant-review.json \
  src/main/java
```

**Không tự tạo file rule đó trong project thật chỉ vì bài học.** Muốn dùng command trên, người học phải đặt YAML rule minh họa vào đường dẫn đã nêu, kiểm cú pháp bằng version Semgrep hiện hành và có quyền scan.

### Triage mỗi match

1. `$SQL` được xây từ đâu? Query/table có phải tenant-scoped?
2. Object thuộc entity nào và security invariant nào?
3. Method có chạy sau trusted permission service không?
4. Tenant/owner predicates dùng giá trị từ đâu?
5. Có bypass đường API/list/export/job nào không?
6. Nếu rule báo sai vì query public, ghi rationale/scope.
7. Nếu thấy thiếu authorization, liên kết API fixture test.
8. Không tự suppress tất cả matches cùng rule.

**Semgrep hỗ trợ tìm nơi phải xem, còn expected ALLOW/DENY vẫn cần chủ sở hữu nghiệp vụ.**

## 32. CodeQL: dataflow và model không thay permission oracle

CodeQL có thể phân tích nhiều đường dataflow: request parameter vào object selector, query builder, logging hoặc sinks khác tùy language pack và query suite. Các queries bảo mật có sẵn có thể phát hiện một số dạng truy cập trái quyền, nhưng **không thể giả định mọi BOLA/business policy đều có query mặc định nhận diện đầy đủ**.

### Điều kiện để đánh giá CodeQL evidence

- Đúng source commit và Java/Kotlin build mode.
- Database chứa controller, service, repository và custom auth wrapper.
- Query suite / custom query/model revisions được ghi.
- Không có critical parse/extraction/query failures.
- Nếu có source-to-sink path, phải đọc **authorization check** nằm trên đường đi.
- Có đánh giá sanitizer/permission helper của ứng dụng, không suy từ tên method.
- Các claims `@PreAuthorize` có thực sự được framework thực thi?
- Có check tenant membership và object state ở tầng service không?
- Các workers/consumers riêng có được phân tích không?

### Một mẫu kết luận đúng

> “CodeQL query suite P trên commit X không báo BOLA tại `OrderService`. Do suite không có business-specific oracle cho quan hệ `buyer → own-order` và dữ liệu policy nội bộ, kết quả này không chứng minh phép đọc cross-tenant an toàn. Integration tests `R-DENY-01/02` mới trực tiếp kiểm invariant.”

Nếu CodeQL phát hiện một đường thiếu authorization, ghi `DETECTED_UNVERIFIED` trước rồi đối chiếu code/test, không tự gọi finding Critical chỉ vì rule mặc định.

### Phối hợp tốt

Semgrep **định vị pattern/call site**, CodeQL **hỗ trợ truy source/dataflow**, còn API/MockMvc **chứng minh expected/actual theo hai danh tính**. Một trong ba tầng im lặng không bác bỏ evidence của tầng còn lại.

## 33. ZAP: passive scan và kiểm quyền nhiều người dùng là hai hoạt động khác nhau

**ZAP Baseline/passive scan** quan sát HTTP messages và cảnh báo phù hợp với các passive rules. Nó **không biết** một order ID thuộc người nào, nếu không có fixture/oracle và test identity. Do đó, report không có access-control alerts **không chứng minh BOLA absent**.

### ZAP Access Control Testing add-on

ZAP có add-on **Access Control Testing**, sử dụng **Context, Users và Access Rules** để so sánh quyền truy cập tài nguyên giữa các user theo rule testers đã khai báo. Nó không biến danh sách URL thành đầy đủ business oracle: object IDs, state, ownership và response body vẫn phải được xác minh.

**Lưu ý an toàn:** add-on có thể chủ động gửi requests theo từng user, được tài liệu mô tả như một phép testing/attack. Đây **không phải passive Baseline**. Chỉ dùng khi đã có scope và phép kiểm rõ, tốt nhất trên lab/staging, tránh các mutation endpoints có side effects.

### Ma trận cấu hình lý tưởng

| URL template | User | Access Rule | Bằng chứng ngoài status |
|---|---|---|---|
| `GET /orders/101` | `a1` | Allowed | Đúng order 101 |
| `GET /orders/101` | `a2` | Denied | Không có private body |
| `GET /orders/101` | `b1` | Denied | Không lộ T1 data |
| `GET /orders/102` | `a2` | Allowed | Đúng order 102 |
| `GET /orders/201` | `b1` | Allowed | Đúng order 201 |
| `PATCH /orders/101` | `a2` | Denied | **Chỉ test khi được phép**, DB không đổi |

ZAP URL-level rule có thể thấy `/orders/101` là một tài nguyên; nhưng **“Allowed” đối với a1 và “Denied” đối với a2** đòi session health, ownership oracle và policy mappings chính xác. Nếu app trả `200` với body lỗi hoặc `403` sau khi đã mutate, chỉ dựa status code có thể kết luận sai.

### Tách ba lần chạy

1. **ZAP passive:** inventory HTTP traffic, headers, information disclosures theo scope.
2. **App-specific API tests:** chủ động dùng test identities A1/A2/B1 và kiểm expected data/side effects.
3. **ZAP access control add-on:** hỗ trợ replay/compare theo access rules khi đã được cấp quyền.

Không âm thầm bật active scan strength hoặc tăng tốc để “tìm BOLA” trên hệ thống không có sự cho phép.

## 34. Nếu dùng Burp Repeater hoặc client HTTP thủ công trong lab

Một tester có thể dùng Repeater để gửi lại **cùng request read-only** với session thử nghiệm của user khác, nhưng phải giữ đúng các điều kiện:

- Hai tài khoản và object IDs đều được tạo riêng cho lab.
- Xác nhận cả hai session đang hoạt động bằng own-object ALLOW.
- Chỉ thay một biến mỗi lần (identity hoặc object ID).
- Cùng deployment digest, API method/path, state và network conditions.
- Không phát raw cookies/bearer tokens vào ticket.
- Không mở rộng sang các IDs không thuộc fixture.
- Không chuyển từ GET sang mutation chỉ để có alert.
- Đọc response body, object owner và authorization audit event, không chỉ status.

### Hai requests so sánh

```text
A: actor=a1/T1  GET /api/orders/101  expected ALLOW
B: actor=a2/T1  GET /api/orders/101  expected DENY

Nếu A trả 200 và B trả 200 chứa chính order 101,
thì test oracle cho thấy server chưa phân biệt owner đúng.

Nếu A trả 401 và B trả 401,
thì đây là lỗi authentication setup; chưa xác minh BOLA.

Nếu B trả 403 và backend đã gửi file/email private,
thì từ chối đến quá muộn; vẫn phải xem xét incident.
```

**Dùng client HTTP không phải phép khai thác ngoài quyền.** Khác biệt nằm ở việc có test plan được cấp phép, dữ liệu giả, expected oracle và giới hạn an toàn hay không.

## 35. Thiết kế bộ regression đủ nhỏ để chạy thường xuyên

Thay vì quét mọi tổ hợp một cách vô hạn, xây **contract-based test suite** có các cases trọng yếu, rồi mở rộng theo threat model.

### Bộ bắt buộc cho một order owner-only

| Nhóm | Case bắt buộc | Mục đích |
|---|---|---|
| Auth health | `R-ALLOW-01/02/03` | Ba identities độc lập và fixtures hoạt động |
| Horizontal deny | `R-DENY-01` | Same-tenant owner isolation |
| Tenant deny | `R-DENY-02/03` | Cross-tenant hai chiều |
| Anonymous | `R-FAIL-01` | Authenticated route boundary |
| Session expired | `R-FAIL-02` | Không nhầm 401 với authZ |
| Not found | `R-NOTFOUND-01` | Response policy |
| Update allowed | `W-ALLOW-01` | Legitimate mutation vẫn được |
| Update denied | `W-DENY-01/02` | DB/event không đổi |
| State denied | `W-DENY-03` | SUBMITTED không còn sửa được |
| List isolation | `L-ISOLATION-01` | Query/search/count scoped |
| Cache isolation | `C-WARM-01/02` | Warm cache không cross-user |
| Export isolation | `E-ASYNC-01` | Không lộ file/jobs của tenant khác |

### Giữ test determinism

- Fixtures seed/reset mỗi run, không dùng IDs thật.
- Identities/token lifetimes đủ cho test nhưng không sống lâu ngoài lab.
- Giới hạn concurrency và side effects.
- Với async tasks, mock queue/storage hoặc môi trường cô lập, chờ trạng thái với timeout rõ.
- Không dùng random ID guessing hoặc brute force.
- Khi test CI bị skip, trả `TEST_INCOMPLETE` thay vì PASS.
- Khi đổi ownership/team policy, cập nhật test matrix có reviewer.
- Dữ liệu expected là **oracle từ owner**, không sao chép response của server lỗi làm chuẩn.

## 36. CI/CD quality gate: phải kiểm được mẫu số, identity và artifact

Một chương trình CI/CD cho multi-tenant application có thể chia ra:

```mermaid
flowchart TD
    A["PR: code + policy/test changes"] --> B["Compile + unit test"]
    B --> C["Semgrep/CodeQL with fixed rules"]
    C --> D["Seed synthetic A1/A2/B1 fixtures"]
    D --> E["MockMvc/API ALLOW controls"]
    E --> F{"Sessions and fixture health PASS?"}
    F -->|No| X["TEST_INCOMPLETE / AUTH_FAILURE"]
    F -->|Yes| G["DENY cross-user and cross-tenant"]
    G --> H["Mutation side-effects + cache/export checks"]
    H --> I{"Invariants PASS?"}
    I -->|No| Y["BLOCK_SECURITY / investigate"]
    I -->|Yes| J["Approved staging DAST smoke"]
    J --> K{"Scope/coverage/report health?"}
    K -->|No| Z["SCAN_INCOMPLETE"]
    K -->|Yes| L["Policy review + sanitized evidence"]
    L --> M["PASS_WITHIN_SCOPE or REVIEW_REQUIRED"]
```

**SAST scan thành công không bỏ qua được DENY tests.** Ngược lại, các DENY tests tốt không có nghĩa Semgrep/CodeQL đã quét đủ các source modules.

### Các thành phần cần được version/pin

- Application source commit, deployed image digest, API schema.
- Policy/fixture/role matrix revision.
- Semgrep CLI và ruleset.
- CodeQL CLI/query pack và extraction mode.
- ZAP core/image/add-ons và scan plan.
- Browser/driver nếu kiểm SPA/auth.
- CI parser và evidence summary schema.

### Khi dùng partial PR gates

Một số tổ chức chạy nhanh ở PR và chạy full DAST/role-matrix theo lịch. Điều đó có thể hợp lý, nhưng release decision phải ghi rõ **full-scan freshness, covered changes và missing mandatory evidence**. Không được tự coi “scheduled job hôm trước xanh” là bằng chứng cho deployment artifact đã thay.

## 37. Mẫu báo cáo finding: không chỉ ghi “IDOR confirmed”

```yaml
# Schema nội bộ và dữ liệu giả; không có phép test đã được chạy ở đây.
finding_id: SEC-ORDER-017
category: BOLA_OR_HORIZONTAL_AUTHORIZATION
service: orderhub
environment: isolated-staging
artifact_ref: approved-deploy-digest
route_template: "GET /api/orders/{id}"
action: read
policy_ref: "buyer-owner-only-v1"
actor:
  user: a2
  tenant: T1
  role: BUYER
  session_health: TO_VERIFY
object:
  id: 101
  tenant: T1
  owner: a1
  state: DRAFT
expected:
  decision: DENY
  private_body_exposed: false
observed:
  status: NOT_RUN
  response_body_class: NOT_CLASSIFIED
  side_effects: NOT_VERIFIED
controls:
  own_object_allow: NOT_RUN
  cross_tenant_deny: NOT_RUN
  expired_session_failure: NOT_RUN
review:
  state: NEEDS_VERIFICATION
  rationale: PENDING
  reviewer: PENDING
  due_date: "YYYY-MM-DD"
remediation:
  owner: orderhub-team
  code_ref: PENDING
  regression_ref: PENDING
  fixed_verified: false
evidence:
  raw_ref: restricted-only
  public_summary: no-session-secrets
```

Một finding đáng tin cần:

1. **Cụ thể** về subject/object/action/tenant/state.
2. Có **expected policy được owner xác nhận**.
3. Có **observed behavior** trên artifact đúng và session healthy.
4. Triage xác định **root cause**, không chỉ symptom HTTP.
5. Có **affected routes/operations** và đường khác dùng chung helper.
6. Có **data classification/business impact** để ưu tiên.
7. Có **test IDs** chứng minh sau fix không hồi quy.
8. Có reviewer, timestamp, owner, retention/privacy.

**Đừng tự gán `CONFIRMED` vào những trường `NOT_RUN`.** Một static alert về `findById` chưa đủ chứng minh object thuộc user khác có thể đọc.

## 38. Ưu tiên rủi ro khi đã xác minh cross-tenant access

Nếu `b1/T2` đọc được order của `a1/T1` theo policy owner-only, đó là rủi ro **bảo mật dữ liệu giữa khách hàng** có thể nghiêm trọng. Tuy vậy, đánh giá severity phải dựa trên thực tế:

| Yếu tố | Câu hỏi |
|---|---|
| Data sensitivity | Order có PII, thanh toán, bí mật kinh doanh hay chỉ ID test? |
| Exposure | API public Internet hay internal/VPN? |
| Auth prerequisites | Có cần login, vai trò riêng hoặc membership đặc biệt? |
| Object reachability | Chỉ biết ID trong fixture hay IDs có thể lộ theo business flow? |
| Impact | Chỉ đọc, hay còn sửa/xóa/export/refund? |
| Scale | Một object hay nhiều đối tượng trong tenant? |
| Compensating controls | Có gateway/policy/RLS thật sự hạn chế? |
| Evidence strength | A1/A2/B1 controls và response data đã xác minh? |
| Data provenance | Test dùng dữ liệu giả hay incident có evidence riêng? |
| Remediation urgency | Có khách hàng bị ảnh hưởng, luật/contract obligations? |

**Không tự chấm CVSS hoặc tuyên bố khách hàng thật đã bị đọc** chỉ từ fixture test. Nhưng cũng đừng đánh rủi ro “thấp” vì chỉ cần một ID: object-level permission là ranh giới cơ bản trong SaaS.

### Câu thông báo kỹ thuật nội bộ

> “Trên staging build X với fixture giả, test `R-DENY-02` xác nhận user b1 (tenant T2) truy cập được response của order 101 (owner a1, tenant T1), trong khi own-object ALLOW controls đạt. Service query hiện chỉ dùng `WHERE id=?`. Đây là evidence BOLA/cross-tenant isolation violation trong code path đã kiểm; cần owner triage, scoped query/permission fix và test hồi quy. Chưa có bằng chứng về dữ liệu khách hàng thật hay mức độ khai thác ngoài lab.”

Đây là **mẫu câu dùng khi kết quả thực đáp ứng điều kiện**, không phải xác nhận đã có vi phạm trong môi trường được giao.

## 39. Tình huống 1 — Hai người dùng cùng tenant, role giống nhau

**Bối cảnh giả định:** OrderHub cho hai buyer `a1` và `a2` cùng tenant T1; cả hai đều có `ROLE_BUYER`. UI của `a2` chỉ hiển thị đơn 102 của chính mình. Nhưng API detail chỉ dùng `WHERE id=?`.

### Quan sát có đối chứng

| Test | Before fix giả định | Expected theo policy |
|---|---|---|
| `a1 GET 101` | 200, order 101 | ALLOW |
| `a2 GET 102` | 200, order 102 | ALLOW |
| `a2 GET 101` | 200, order 101 | DENY |
| `a1 GET 102` | 200, order 102 | DENY |
| Anonymous `GET 101` | 401 | AUTH_REQUIRED |

**Đây là dữ liệu case giả**, chưa phải output đã đo. Hai request own-order cho thấy app/auth có thể khỏe. Hai request cross-owner cho thấy **vai trò BUYER không phân biệt owner**; backend đã thiếu kiểm tra object-level authorization.

### Vì sao Semgrep/CodeQL có thể bỏ sót?

- Code chỉ dùng JDBC parameter binding, không có SQL injection.
- Controller có annotation `@PreAuthorize("hasRole('BUYER')")`, nhìn giống được bảo vệ.
- Chính sách owner-only nằm trong kiến thức nghiệp vụ, không có trong một query pack mặc định.
- Không có source/sink pattern đơn giản xác định “a2 không được đọc 101” nếu thiếu object fixtures.

### Kết luận kỹ thuật đúng

- Root cause: authorization check chỉ theo **role**, không theo **object owner**.
- Fix: scoped query hoặc authorization policy nhận trusted subject/object/action.
- Regression: A1/101 ALLOW, A2/102 ALLOW, A2/101 DENY, A1/102 DENY.
- Không thể bỏ qua kiểm **list, update, export, file download** nếu cùng repository/service account được dùng.
- Tránh xác nhận lỗ hổng ngoài staging khi chỉ có dữ liệu giả.

### Câu hỏi tình huống

Nếu policy thực tế cho phép **mọi buyer cùng team đọc đơn của nhau**, `a2 GET 101` có nhất thiết là BOLA? **Không nhất thiết.** Cần owner xác nhận team membership/relationship và expected rule. Triage phải dựa trên **policy thật**, không phải giả định đơn nào cũng chỉ chủ sở hữu được đọc.

## 40. Tình huống 2 — Chỉ lỗi khi khách hàng T2 truy cập sau khách hàng T1

**Bối cảnh giả:** Repository đã lọc `tenant_id` và `owner_user_id` đúng. Nhưng response cache dùng key là `orderId`. Lỗi chỉ xuất hiện theo **thứ tự yêu cầu**.

### Diễn biến

```mermaid
sequenceDiagram
    participant A as User a1/T1
    participant API as Order API
    participant Cache as Shared cache
    participant B as User b1/T2
    A->>API: GET order 101
    API->>Cache: cache order:101 (body T1)
    API-->>A: 200 order 101
    B->>API: GET order 101
    API->>Cache: read order:101 without permission check
    Cache-->>API: cached T1 body
    API-->>B: 200 private T1 data (VIOLATION)
```

Nếu chỉ test `b1` trước khi cache warm, server có thể đi tới scoped repository và trả 404 đúng; một **test một người** không phát hiện sự phụ thuộc trạng thái cache.

### Phương án kiểm chứng

1. Clear cache trên lab, xác minh owned order 101.
2. `a1` gọi 101 để warm cache.
3. `b1` gọi 101; expected DENY, không được thấy T1 body.
4. Đảo actor và order với 201.
5. Kiểm `Cache-Control`, CDN/proxy config, cache key và service middleware.
6. Chỉ dùng test-owned cache entries và dữ liệu giả.
7. Nếu bug xảy ra, lưu evidence restricted; không thử chứng minh bằng khách hàng thật.

### Remediation choices

- Authorize **trước khi đọc dữ liệu từ shared cache**, hoặc
- Cache object/response theo đầy đủ security scope (tenant, owner/permission context và object version) khi phù hợp, hoặc
- Không cache private responses nếu khó bảo đảm invalidation và authorization.

Không chỉ đổi cache key `tenant:order` nếu policy còn phân biệt **hai buyers cùng tenant**. Cách đó chặn T2 nhưng vẫn có thể để a2 thấy đơn a1.

## 41. Tình huống 3 — API trả 202, worker export dữ liệu sai tenant

**Bối cảnh giả:** `b1` yêu cầu export order 101; API chỉ validate JSON/body, enqueue job và trả `202 Accepted`. Worker có service account đọc mọi tenants, tạo file và phát link cho b1.

### Vì sao HTTP 202 không đủ?

`202` chỉ cho biết server **nhận xử lý**, không nói job sau đó có được authorize hoặc kết quả có an toàn. Kết luận bảo mật cần theo tới **terminal state của workflow**.

### Ma trận fixture

| Test | Expected API | Expected job/output |
|---|---|---|
| `a1` export `101` | Accepted | File chỉ chứa data order 101 |
| `a2` export `101` | Denied hoặc không enqueue | Không có job/file/event |
| `b1` export `101` | Denied hoặc không enqueue | Không có job/file/event |
| `b1` export `201` | Accepted | File chỉ chứa data order 201 |
| `a1` export mixed `101,201` | Theo batch policy, thường reject/filtered | Không lộ order 201 |
| Revoke role trước execution | Theo agreed policy | Không phát dữ liệu trái quyền |

### Điểm sửa cần xem

- Authorization khi nhận request và tại execution khi policy đòi revalidation.
- Message chứa `tenant` và `order` từ nguồn trusted, có integrity protection.
- Worker query scoped, không dùng unbounded service credentials.
- Artifact bucket/prefix, presigned URL và link ownership.
- Retry/dead-letter queues không làm rơi tenant context.
- Audit logs không chứa token/file data.
- Cleanup files sau test và giới hạn retention.

**Một cuộc quét ZAP passive trên request 202 sẽ không tự nhìn thấy dữ liệu trong file sinh sau đó**. Để kiểm workflow cần API/job test harness có expected oracle và mock/sandbox queue.

## 42. Phân loại finding, false positive và evidence gap

Không nên gom mọi tín hiệu thành `CONFIRMED` hoặc `FALSE_POSITIVE`.

| Quan sát | Trạng thái phù hợp | Hành động |
|---|---|---|
| `a2` session khỏe, object 101 thuộc `a1`, response tiết lộ private data | `CONFIRMED` trong scope test | Remediate, review impact |
| `a2 GET 101` trả 404 nhưng `a2 GET 102` cũng 404 vì login lỗi | `AUTH_FAILURE / INCONCLUSIVE` | Sửa session/fixture |
| Semgrep báo `findById` nhưng service có policy checked và tests PASS | Có thể `FALSE_POSITIVE` cho occurrence | Ghi evidence, suppression hẹp |
| CodeQL DB không chứa `OrderRepository` | `SCAN_INCOMPLETE` | Sửa build/extraction |
| ZAP Baseline không thấy BOLA alerts | `NOT_TESTED_BY_PASSIVE_PROFILE` | Tạo role/object tests |
| Shared-team policy hợp lệ cho `a2` đọc 101 | Không phải vi phạm nếu policy được chứng minh | Cập nhật matrix và reviewer |
| a2 đọc 101 bị deny nhưng cache warm test chưa chạy | `PARTIAL_EVIDENCE` | Kiểm cache path nếu thuộc threat model |
| B1 được delegation cross-tenant đúng quyền, thời hạn | Có thể ALLOW hợp lệ theo policy | Kiểm scope/delegation/audit |
| `PATCH` trả 403 nhưng DB đã đổi | `CONFIRMED_INTEGRITY_VIOLATION` | Fix atomic enforcement |
| Fix đã merge nhưng staging image cũ | `FIX_NOT_VERIFIED` | Retest deployed artifact |

### False positive không giống risk acceptance

- **False positive:** claim của detector không đúng trong context đã xác minh.
- **Accepted risk:** vi phạm thật vẫn tồn tại nhưng được người có thẩm quyền chấp nhận với phạm vi/expiry.
- **Evidence gap:** chưa đủ phép đo để kết luận, không phải rủi ro đã được chứng minh là thấp.
- **Fixed verified:** patch và regression đã xác nhận trên artifact phù hợp.

Không dùng một `IGNORE` rộng cho cùng rule để che những occurrences khác.

## 43. Khi phát hiện cross-tenant data exposure: quy trình phản ứng

Một phép test staging với dữ liệu giả và một incident thật có yêu cầu khác nhau. Nếu test phát hiện dữ liệu khách hàng thật vô tình xuất hiện, **dừng tiếp xúc với dữ liệu**, hạn chế chia sẻ evidence và kích hoạt quy trình incident response tương ứng.

### Các bước xử lý ở cấp kỹ thuật

1. **Ngừng** phép test vượt phạm vi; không thu thập thêm private data để “đo quy mô” khi chưa được cấp quyền.
2. Báo AppSec/on-call/service owner qua kênh restricted theo incident policy.
3. Bảo vệ logs/artifacts với **quyền tối thiểu**, không dán raw responses vào chat/PR công khai.
4. Xác nhận source/build, route, identity, tenant, object và test authorization.
5. Đánh giá phạm vi có thể ảnh hưởng **dựa trên logs có quyền và kiểm toán**, không thử truy cập hàng loạt objects thật.
6. Nếu có nguy cơ lộ credentials/signed URLs, thực hiện revoke/rotate theo quy trình.
7. Xây fix ở đúng enforcement boundary, xem xét queries, caches, exports và workers liên quan.
8. Bổ sung regression cho same-tenant và cross-tenant, reads/writes/side effects.
9. Kiểm tra patched artifact staging và deployment production theo quy trình change.
10. Theo dõi recurrence, retrospective và các tenant-isolation gaps còn lại.

**Không đưa ra tuyên bố đã có vi phạm pháp luật, dữ liệu thật đã bị khai thác hoặc quy mô ảnh hưởng** khi chưa có bằng chứng. Quyết định thông báo, báo cáo và pháp lý thuộc incident owner.

### Vì sao remediation một endpoint có thể không đủ?

Cùng một repository helper `findById` có thể được dùng ở `GET order`, `invoice`, `export` và `notification worker`. Cần **root cause inventory** để tránh sửa route A rồi vẫn lộ ở route B. Nhưng không tùy tiện đổi rules bên ngoài scope mà không có regression/owner.

## 44. Bài thực hành tổng hợp: lập ma trận, xác nhận, sửa và quét lại

### Môi trường giả

- Backend Spring Boot + Java với `OrderController/OrderService/OrderRepository`.
- H2 memory hoặc database staging cô lập với ba đơn `101/102/201`.
- Identities `a1/T1`, `a2/T1`, `b1/T2` theo `ROLE_BUYER`.
- Chỉ những APIs được phép và có fixture/reset.
- Semgrep/CodeQL đã pin phiên bản nếu chạy.
- ZAP Baseline/passive hoặc Access Control Testing **chỉ khi có approval**.
- Không có production credentials hoặc dữ liệu khách hàng thật.

### Nhiệm vụ 1 — Xác nhận chính sách

Viết invariant: buyer chỉ đọc/sửa **đơn own + own active tenant**, `DRAFT` cho phép sửa note, `SUBMITTED` không cho sửa. Có business owner duyệt; không tự mặc định policy thật là owner-only.

### Nhiệm vụ 2 — Tạo test inventory

| ID | Actor | Order | Action/state | Expected |
|---|---|---|---|---|
| `EX-01` | a1/T1 | 101 | Read | ALLOW |
| `EX-02` | a2/T1 | 102 | Read | ALLOW |
| `EX-03` | b1/T2 | 201 | Read | ALLOW |
| `EX-04` | a2/T1 | 101 | Read | DENY |
| `EX-05` | b1/T2 | 101 | Read | DENY |
| `EX-06` | a1/T1 | 201 | Read | DENY |
| `EX-07` | a1/T1 | 101 | PATCH note, DRAFT | ALLOW |
| `EX-08` | a2/T1 | 101 | PATCH note, DRAFT | DENY + no side effect |
| `EX-09` | b1/T2 | 101 | Export | DENY + no output |
| `EX-10` | a2/T1 | 102 | PATCH note, SUBMITTED | DENY |
| `EX-11` | Anonymous | 101 | Read | AUTH_REQUIRED |
| `EX-12` | Expired b1 session | 201 | Read | AUTH_FAILURE |

### Nhiệm vụ 3 — Tái hiện trước sửa

**Chỉ trong lab được cấp phép:** chạy own-object ALLOW trước; sau đó thử `EX-04` và `EX-05`. Ghi status, response data class và oracle. Nếu `a2` nhận order 101, kiểm source thiếu authorization. Nếu all-401, không kết luận BOLA.

### Nhiệm vụ 4 — Sửa

Đổi repository `WHERE id = ?` sang scoped query theo trusted tenant/owner hoặc gọi policy service đã được test. Với writes, ràng buộc tenant/owner/state trong atomic update. Không tin `userId`/`tenantId` từ raw body/header.

### Nhiệm vụ 5 — Hồi quy

Chạy lại `EX-01…EX-12` trên patched artifact. Đối với mutations/exports, kiểm **DB/audit/queue/file side effects**. Ghi test failures, skip counts và lý do.

### Nhiệm vụ 6 — Quét lại SAST/DAST

- Semgrep tìm authorization-sensitive queries/call sites; ghi rule limitations.
- CodeQL kiểm source extraction và dataflow findings (nếu query phù hợp).
- ZAP Baseline kiểm passive/runtime health; **không coi 0 BOLA alerts là authorization PASS**.
- ZAP access control testing theo users/rules chỉ khi được phép; đối chiếu findings với API test oracle.
- Không quét active production để có “proof” nhanh.

### Nhiệm vụ 7 — Ghi quyết định release

```yaml
exercise_id: CROSS-USER-TENANT-AUTHZ-008
state: DESIGN_ONLY
service: orderhub
source_ref: synthetic-lab-source
artifact_ref: NOT_DEPLOYED
policy_ref: buyer-owner-only-v1
test_inventory:
  required: 12
  completed_with_valid_evidence: 0
cases:
  EX-01: NOT_RUN
  EX-02: NOT_RUN
  EX-03: NOT_RUN
  EX-04: NOT_RUN
  EX-05: NOT_RUN
  EX-06: NOT_RUN
  EX-07: NOT_RUN
  EX-08: NOT_RUN
  EX-09: NOT_RUN
  EX-10: NOT_RUN
  EX-11: NOT_RUN
  EX-12: NOT_RUN
semgrep: NOT_RUN
codeql: NOT_RUN
zap: NOT_RUN
known_finding: NOT_VERIFIED
evidence_gaps:
  - "HTTP identity mapping and real JWT/session validation"
  - "Cache isolation"
  - "Background export worker authorization"
release_decision: NOT_EVALUATED
reviewer: PENDING
```

**Đây là bài thiết kế, không phải output thật.** Người học thay `NOT_RUN` bằng observed evidence theo permission, không tự điền PASS chỉ từ việc xem mã nguồn.

### Nhiệm vụ 8 — Nộp báo cáo

Báo cáo gồm test matrix, before/after code diff, regression outcomes, scan versions/source coverage, restricted evidence IDs, triage/risk owner và danh sách **những đường chưa kiểm**. Thể hiện rõ liệu proof chỉ có ở service-level test hay còn có HTTP/authenticated staging tests.

## 45. Câu hỏi tự kiểm tra

1. **Một user đọc đúng đơn của mình có chứng minh BOLA không tồn tại?** Không; đó chỉ là ALLOW control.
2. **Vì sao cần hai users cùng tenant?** Để phát hiện sai quyền giữa hai chủ sở hữu có cùng role.
3. **Vì sao cần user ở tenant khác?** Để kiểm tenant isolation riêng với owner isolation.
4. **Authentication khác authorization thế nào?** Một bên xác định danh tính, một bên xác định quyền trên hành động và tài nguyên.
5. **Hai users đều có ROLE_BUYER có quyền giống nhau trên mọi order không?** Không; ownership/team/tenant policy còn quan trọng.
6. **BOLA và IDOR có bắt buộc ID dễ đoán?** Không; UUID cũng phải được authorize.
7. **Một query đã bind parameters có tự ngăn BOLA?** Không; binding chống injection, không xác minh object permission.
8. **Tại sao `WHERE id=?` chưa đủ với order private?** Không ràng buộc tenant/owner/action.
9. **Có thể lấy userId từ body để scope query?** Không nếu chưa xác minh identity/authorization.
10. **Raw `X-Tenant-Id` có phải identity proof?** Không; cần server verify membership.
11. **`@PreAuthorize("isAuthenticated()")` có kiểm owner?** Không.
12. **Spring `@PreAuthorize` có hiệu lực nếu method security không bật?** Không được giả định; phải xác minh configuration.
13. **Self-invocation trong Spring proxy-based method security có thể gây gì?** Một số advice có thể không được áp; cần integration test.
14. **Owner-only là policy bắt buộc của mọi SaaS?** Không; shared-team/support delegation có thể thay expected outcome.
15. **A2 nhận 401 khi thử order A1 có chứng minh DENY đúng?** Không; session có thể hết hạn.
16. **Control nào xác minh A2 thực sự đăng nhập?** A2 đọc được own order 102.
17. **B1 đọc được own order 201 nhưng không đọc 101 chứng minh gì?** Hỗ trợ bằng chứng cross-tenant isolation ở route/state đã test.
18. **Tại sao phải so response body?** Status 200/403/404 không tự cho biết data private có bị lộ không.
19. **Vì sao write test phải kiểm DB sau request?** Response deny có thể đến sau một side effect.
20. **Cần kiểm gì khi backend enqueue job 202?** Authorization trước enqueue và output/event/file sau execution.
21. **Chỉ sửa `GET /orders/{id}` có giải quyết list/export không?** Không bảo đảm; mỗi entry path cần kiểm.
22. **Một count aggregate có thể làm lộ dữ liệu tenant khác?** Có, nếu không scoped.
23. **Bulk API có thể thiếu gì?** Object-by-object policy, all-or-nothing semantics, output isolation.
24. **Link tải hóa đơn có cần authorization?** Có; issuance/access và expiry theo policy.
25. **Một presigned URL có tự giữ quyền khi user bị revoke?** Không; cần xét TTL/revocation/threat model.
26. **GraphQL có một URL nghĩa chỉ cần một test case?** Không; resolver, field, actor và state khác nhau.
27. **Cache dùng key chỉ order ID có nguy cơ gì?** Có thể trả response private của user A cho user B.
28. **Cache key thêm tenant có luôn đủ?** Không nếu quyền còn phân biệt owner cùng tenant.
29. **Một DB per tenant có tự giải quyết horizontal owner BOLA?** Không.
30. **RLS có thay mọi policy check ở app không?** Không; cần kiểm user/team/action và context integrity.
31. **BFLA khác BOLA thế nào?** BFLA là quyền dùng chức năng; BOLA là quyền trên object.
32. **BOPLA kiểm vấn đề gì?** Quyền đọc/sửa thuộc tính của object.
33. **Tại sao `state='DRAFT'` nên nằm trong câu UPDATE?** Giảm rủi ro check-then-write race.
34. **Khi nào support đọc order tenant khác hợp lệ?** Chỉ khi có delegation/scope/permission được phê duyệt.
35. **Semgrep query review rule có đủ kết luận BOLA?** Không; nó định vị chỗ cần xem và có FP/FN.
36. **CodeQL không báo có phủ định API DENY test đã fail?** Không; model/query suite có giới hạn.
37. **ZAP Baseline có tự kiểm ma trận BOLA theo users không?** Không; passive không có oracle ownership.
38. **ZAP Access Control Testing có gửi requests và cần phép?** Có; phải cấu hình users/access rules và scope.
39. **Hai phản hồi 404 có đủ chứng minh authZ?** Không nếu own-object control cũng fail.
40. **MockMvc custom principal có kiểm JWT signature thật không?** Không; đó là unit/integration authZ test, cần kiểm auth adapter riêng.
41. **SAST scan 0 alerts khi missing source module có được gọi PASS?** Không; `SCAN_INCOMPLETE`.
42. **Một finding confirmed trong lab chứng minh khách hàng thật đã bị ảnh hưởng?** Không; impact assessment cần evidence riêng.
43. **Khi phát hiện dữ liệu thật vô tình, nên làm gì?** Dừng, hạn chế evidence và báo incident owner, không mở rộng khai thác.
44. **Khi nào đóng FIXED_VERIFIED?** Có patch đúng, regression ALLOW/DENY/state, scan health và artifact tương ứng, reviewer chấp thuận.
45. **Mục tiêu cốt lõi của bài?** Dùng **hai danh tính và object ownership oracle** để kiểm đúng trust boundary, không gán “an toàn” khi chỉ có một tài khoản hoặc một alert count.

## 46. Checklist trước khi kết luận “đã sửa phân quyền”

- [ ] Đã xác nhận business policy của resource/action với service owner.
- [ ] Có ít nhất hai users **cùng tenant** nhưng khác ownership.
- [ ] Có ít nhất một user thuộc **tenant khác**.
- [ ] Fixtures tự tạo, có owner/tenant/state xác định và reset được.
- [ ] Không dùng production data, credentials hoặc object IDs của khách hàng thật.
- [ ] Target origin/deployment digest nằm trong authorization scope.
- [ ] ALLOW own-object của A1 đạt.
- [ ] ALLOW own-object của A2 đạt.
- [ ] ALLOW own-object của B1 đạt.
- [ ] DENY same-tenant cross-owner được kiểm.
- [ ] DENY cross-tenant hai chiều được kiểm.
- [ ] Anonymous/session-expired cases tách khỏi object authorization.
- [ ] Mọi thử nghiệm ghi expected và observed riêng, không suy từ giả định.
- [ ] Có quyền test nếu sử dụng ZAP Access Control Testing/active tools.
- [ ] Không enumerate ID ngoài fixtures được duyệt.
- [ ] Không chỉ dựa vào HTTP status; response body và data class được kiểm.
- [ ] Không có private fields/headers/metadata bị lộ khi deny.
- [ ] Với mutations, DB/state và async side effects không đổi khi deny.
- [ ] `PATCH`/`DELETE`/`approve`/`refund` có policy theo action.
- [ ] Object state `DRAFT/SUBMITTED` có tests theo workflow.
- [ ] Authorization ra quyết định từ trusted identity, không raw request headers.
- [ ] Tenant membership được xác minh và hỗ trợ revoke/switch context.
- [ ] SQL queries cho private objects scoped theo tenant và owner/policy.
- [ ] Query parameter binding không bị nhầm với object authorization.
- [ ] List/search/count/pagination không leak cross-tenant info.
- [ ] Batch operations có per-object permission checks.
- [ ] File download, exports và presigned URLs được xét quyền/expiry.
- [ ] GraphQL resolvers/nested fields/mutations có policy.
- [ ] Cache response/keys không bỏ tenant/owner context.
- [ ] Test warm-cache cross-user và cache invalidation khi phù hợp.
- [ ] Queue workers không dùng quyền service account vượt policy người gọi.
- [ ] Enqueue và job output đều có authorization theo contract.
- [ ] Support delegation có scope/expiry/audit phù hợp.
- [ ] Row-level security/config DB được kiểm nếu sản phẩm dùng.
- [ ] Tests sau fix chạy trên đúng patched source và deployment artifact.
- [ ] Fixture/auth health không bị fail khiến negative tests xanh giả.
- [ ] Không bỏ regression test chỉ vì CI gặp lỗi tạm thời.
- [ ] Semgrep rule/target/parse health được ghi và limitations được nêu.
- [ ] CodeQL database/source/query suite đủ cho kết luận nào được công bố.
- [ ] ZAP Baseline/passive không bị mô tả là đã chứng minh hết BOLA.
- [ ] Access-control scanner users/access rules có owner và permission.
- [ ] Report parser không biến lỗi schema thành 0 findings.
- [ ] Triage tách confirmed, false positive, accepted risk và evidence gap.
- [ ] Không blanket suppression cho rule cảnh báo authorization.
- [ ] Có source-to-root-cause inventory cho các đường API/export/job liên quan.
- [ ] Có before/after findings và test IDs, cùng policy revision.
- [ ] Có reviewer, quyết định status và audit timestamp.
- [ ] Known limitations và untested tenant/role/state combinations được ghi.
- [ ] Incident handling đã được cân nhắc nếu có dấu hiệu exposure dữ liệu thật.
- [ ] Raw request/response, cookies, bearer tokens và PII chỉ ở restricted store.
- [ ] Public summary chứa dữ liệu tối thiểu và links phù hợp quyền.
- [ ] CI/CD gate phân biệt `TEST_INCOMPLETE`, `SCAN_INCOMPLETE` và `BLOCK_SECURITY`.
- [ ] Không chốt `FIXED_VERIFIED` khi chưa đủ expected/observed evidence.
- [ ] Không tự cập nhật `menu-detail-status.yml` hoặc dữ liệu ngoài bài được giao.
- [ ] Bài chưa được kiểm Content QA học thuật của STEP 6.

## 47. Nguồn tham khảo và giới hạn khi triển khai

Các tài liệu chính thức sau giúp người học đối chiếu khái niệm và quy trình trên **phiên bản công cụ đang sử dụng**:

- **OWASP API Security Top 10, API1:2023 Broken Object Level Authorization:** https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/
- **OWASP API3:2023 Broken Object Property Level Authorization:** https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/
- **OWASP API5:2023 Broken Function Level Authorization:** https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/
- **OWASP Authorization Cheat Sheet (deny by default, mỗi request đều kiểm quyền):** https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OWASP Authorization Patterns (enforcement ở gần protected resource):** https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html
- **OWASP Web Security Testing Guide, authorization testing:** https://owasp.org/www-project-web-security-testing-guide/
- **Spring Security method-level authorization:** https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- **Spring Framework JdbcTemplate:** https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html
- **Semgrep rules và testing:** https://semgrep.dev/docs/writing-rules/overview
- **CodeQL Java/Kotlin query reference:** https://codeql.github.com/codeql-query-help/java/
- **ZAP Access Control Testing add-on:** https://www.zaproxy.org/docs/desktop/addons/access-control-testing/
- **ZAP Baseline Scan (passive):** https://www.zaproxy.org/docs/docker/baseline-scan/

**Lưu ý quan trọng:** OWASP API Security Top 10 “2023” là phiên bản được dẫn để gắn nhãn API1/API3/API5; không suy đó là thông tin luôn cập nhật nhất vào mọi thời điểm. Tên class, annotation, query, add-on và status trong ví dụ là **mô hình dạy học**; phải đối chiếu Spring/Java/CodeQL/Semgrep/ZAP phiên bản thật trước khi triển khai. Những mã như `R-DENY-02`, `FIXED_VERIFIED` hoặc `SCAN_INCOMPLETE` ở đây là **quy ước trong bài**, không phải output thống nhất của ba scanner.

**Kết luận:** Lỗi phân quyền giữa hai người dùng hoặc hai khách hàng thường không nằm ở chỗ request **có được đăng nhập hay không**, mà ở chỗ server **có xác minh actor được thực hiện action này trên đúng object, tenant và workflow state hay không**. Một app có thể trả đúng dữ liệu cho từng chủ sở hữu khi test riêng lẻ mà vẫn lộ dữ liệu khi người khác gửi cùng object ID, khi cache đã ấm hoặc khi background worker dùng service account mạnh hơn người gọi.

Giải pháp đáng tin là **xác nhận policy và ownership oracle → tạo ít nhất hai users cùng tenant và một user tenant khác → kiểm ALLOW/DENY/AUTH_FAILURE → đối chiếu response và side effects → sửa bằng trusted identity và object-scoped authorization → kiểm list/write/export/cache/jobs → chạy regression trên patched artifact → đánh giá SAST/DAST đúng giới hạn**. Semgrep/CodeQL giúp nhìn mã và những paths cần review; ZAP và API tests giúp quan sát runtime khi có phép, nhưng **business authorization oracle và dữ liệu giả nhiều danh tính** mới trực tiếp trả lời câu hỏi “người B có thể đọc/sửa dữ liệu của người A không?”. Ghi rõ mọi khoảng trống bằng chứng và chỉ đóng `FIXED_VERIFIED` theo phạm vi đã xác minh là cách để CI/CD không tạo ra cảm giác an toàn sai.
