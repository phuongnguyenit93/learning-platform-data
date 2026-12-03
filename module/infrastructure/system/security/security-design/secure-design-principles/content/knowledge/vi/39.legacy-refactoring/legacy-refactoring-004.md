# Refactor quyền toàn cục

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

- Phân tích vì sao các cơ chế quyền toàn cục trong hệ thống legacy như `isAdmin`, `superuser`, role dùng chung cho nhiều tenant hoặc service account có quyền rộng có thể tạo ra **leo thang đặc quyền** và đường vượt kiểm soát.
- Phân biệt **global role**, **global policy**, **quyền của workload** và **quyền theo tài nguyên** để không vô tình thay một cơ chế đơn giản bằng một hệ thống phân quyền phức tạp nhưng vẫn quá rộng.
- Chuyển nguyên tắc **least privilege, secure defaults, defense in depth, complete mediation và fail securely** thành các **security invariant** có thể kiểm chứng trong quá trình refactor.
- Thiết kế mô hình quyền theo **actor – action – resource – tenant/scope – context**, đồng thời giữ các trường hợp quản trị toàn hệ thống hợp lệ dưới quyền kiểm soát chặt chẽ.
- Xây dựng kế hoạch chuyển đổi qua các giai đoạn inventory, xây policy mới, quan sát song song, kiểm thử, triển khai giới hạn, thu hồi quyền cũ và xác minh trạng thái cuối.
- Kiểm tra các rủi ro khi service và worker dùng policy khác phiên bản, cache quyền chưa hết hạn, dữ liệu legacy thiếu tenant hoặc rollback phục hồi đường bypass cũ.
- Lập ma trận kiểm thử dương tính/âm tính, theo dõi audit và ra quyết định triển khai dựa trên bằng chứng thay vì chỉ căn cứ vào việc chức năng vẫn chạy.

**Bối cảnh module:** Bài thuộc chương *Legacy refactoring* của mô-đun *Secure Design Principles*. Module hướng đến vận dụng nguyên tắc thiết kế an toàn, đặc biệt là **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, cùng với xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai. Refactor quyền toàn cục là ví dụ điển hình về thay đổi có thể làm hệ thống **chạy đúng chức năng nhưng sai về bảo mật** nếu không bảo toàn các bất biến trong suốt quá trình chuyển đổi.

## 1. “Quyền toàn cục” trong hệ thống legacy là gì?

### 1.1. Những dạng thường gặp

Trong hệ thống phát triển lâu năm, quyền có thể được tổ chức theo nhiều kiểu:

- Cờ `isAdmin` hoặc `isSuperUser` trên hồ sơ người dùng, được kiểm ở hàng chục controller.
- Role `ADMIN` cấp trên toàn hệ thống nhưng được tái sử dụng cho những tác vụ vốn chỉ cần quyền trong một tổ chức, dự án hoặc khóa học.
- Permission `MANAGE_ALL` cho phép đồng thời đọc dữ liệu, sửa cấu hình, xuất thông tin, cấp role và xóa tài nguyên.
- Một bảng hoặc biến cấu hình `global_permissions` được mọi module đọc, nhưng không ghi rõ tác động theo hành động và tài nguyên.
- Middleware ở gateway kiểm role tổng quát, còn các service phía sau tin rằng request đã được cho phép.
- Tài khoản database hoặc service account chung có toàn quyền vì nhiều thành phần cùng dùng nó.
- “Support admin” có thể xem dữ liệu của mọi tenant không giới hạn mục đích, thời gian hoặc dấu vết.
- Một cơ chế cho phép mặc định, trừ vài trường hợp được viết thành điều kiện `if (notAdmin) deny`.

**Quyền toàn cục không tự động sai.** Có những tác vụ vận hành thực sự xuyên toàn tổ chức, chẳng hạn kiểm soát cấu hình hạ tầng hoặc xử lý sự cố đa tenant với phê duyệt thích hợp. Rủi ro xuất hiện khi quyền có phạm vi quá rộng, nguồn quyền không đáng tin, thời hạn không rõ, kiểm tra chỉ xảy ra ở một đường hoặc không thể thu hồi/kiểm toán.

### 1.2. Hai nghĩa cần phân biệt

Trong bài này, “quyền toàn cục” bao gồm hai dạng cần xem riêng:

1. **Quyền hiệu lực rộng toàn hệ thống:** một actor hoặc workload được phép thao tác gần như mọi tài nguyên, đôi khi qua nhiều tenant, chỉ nhờ một cờ hoặc vai trò.
2. **Cơ chế phân quyền tập trung hoặc áp dụng chung:** một hệ thống/tiện ích quyết định quyền cho nhiều service. Việc tập trung định nghĩa chính sách có thể hữu ích, nhưng điểm thực thi và dữ liệu để ra quyết định vẫn phải đủ chính xác.

Mục tiêu refactor **không phải loại bỏ mọi cơ chế tập trung**. Mục tiêu là loại bỏ những quyết định cho phép mơ hồ, giảm đặc quyền hiệu lực và tạo đường chứng minh mọi thao tác nhạy cảm được kiểm soát phù hợp tại nơi thực thi.

### 1.3. Ví dụ lỗi từ một điều kiện đơn giản

```typescript
// Legacy: một cờ toàn cục cấp quyền rất rộng.
async function exportGrades(user: User, courseId: string) {
  if (!user.isAdmin) throw new ForbiddenError();
  return database.exportAllGrades(courseId);
}
```

Đoạn code này không trả lời:

- `isAdmin` đến từ nguồn đã được xác minh hay client có thể gửi nó?
- Admin của **khóa học**, **trường**, **tenant** hay **toàn nền tảng**?
- Người này được **xuất điểm** hay chỉ được sửa cấu hình khóa học?
- `courseId` thuộc đơn vị nào và có cần sự đồng ý hoặc phê duyệt bổ sung không?
- Quyền còn hiệu lực nếu role đã bị thu hồi hoặc khóa học đổi chủ sở hữu không?
- Lệnh export có đi qua một worker hoặc cache dùng chính sách khác không?

Đổi tên `isAdmin` thành `hasPermission("export")` chưa giải quyết được vấn đề nếu hàm mới vẫn trả true cho mọi admin mà không xét tài nguyên và tenant.

## 2. Vì sao refactor quyền dễ tạo lỗ hổng mới?

### 2.1. Đường điều khiển quyền nằm rải rác

Một ứng dụng legacy có thể dùng các điều kiện không đồng nhất:

```text
Controller A:  if isAdmin -> allow
Controller B:  if role != GUEST -> allow
Service C:     assumes gateway already checked
Batch worker:  trusts tenant_id from queue message
Cache layer:   returns response by resource_id only
Database:      connects using shared administrator account
Support tool:  bypasses policy with emergency flag
```

Khi chuyển sang permission mới, một số đường dùng chính sách mới, trong khi đường khác vẫn gọi code cũ. Đổi mỗi controller chính mà không tìm batch worker hoặc cache có thể **mở một lối đi trái quyền**, dù các chức năng trên giao diện vẫn vượt qua kiểm thử.

### 2.2. Các rủi ro khác nhau

| Rủi ro | Hệ quả | Ví dụ |
| --- | --- | --- |
| **Overprivilege** | Chủ thể có quyền hơn nhu cầu thực tế | Người quản trị nội dung có thể xuất dữ liệu tài chính |
| **Confused deputy** | Service quyền cao thực thi hộ caller ít quyền | Worker dùng DB admin đọc tenant khác theo message tự khai |
| **Broken object-level authorization** | Kiểm role nhưng không kiểm quan hệ với đối tượng | Người dùng biết ID khóa học ngoài tổ chức và truy cập |
| **Fail-open** | Thiếu policy hoặc policy lỗi dẫn đến cho phép | `if (decision !== "DENY") run()` |
| **Policy drift** | Service cũ và mới hiểu quyền khác nhau | API v2 đã siết, endpoint v1 vẫn cho phép |
| **Stale grant** | Quyền bị thu hồi vẫn được dùng từ cache/job cũ | Role bị gỡ nhưng export vẫn chạy |
| **Tenant confusion** | Nhầm nguồn tenant hoặc gán dữ liệu legacy sai | Bản ghi thiếu tenant được trả cho tenant mặc định |
| **Privilege creep** | Quyền tạm được cấp rồi không thu hồi | Token `manage_all` tồn tại sau migration |

Một refactor tốt phải giảm các rủi ro này mà vẫn duy trì hành vi nghiệp vụ đã được **ủy quyền hợp lệ**.

## 3. Bắt đầu từ trust boundary và luồng dữ liệu hiện tại

Ví dụ một nền tảng học trực tuyến nhiều tenant với chức năng quản lý khóa học, chấm điểm và xuất kết quả:

```mermaid
flowchart LR
    U["Người học / Giảng viên / Quản trị"] --> G["API Gateway"]
    G --> A["Learning API"]
    G --> M["Legacy Admin API"]
    A --> P["Policy layer mới"]
    A --> D[("Learning DB")]
    M --> D
    A --> Q[("Export Queue")]
    Q --> W["Legacy Export Worker"]
    W --> D
    W --> S[("Object Storage")]
    A --> C[("Cache")]
    M --> L["Audit / Telemetry"]
    W --> L
```

**Các ranh giới cần kiểm tra:**

- **Client → Gateway:** ai đã được xác thực, header và cookie nào do client kiểm soát?
- **Gateway → API/Legacy Admin:** có đường nào nhận một role tự khai như `X-Global-Admin` không?
- **API → Policy:** ai quyết định quyền, rule nào áp dụng, xử lý trạng thái không khớp thế nào?
- **Service → Database:** tài khoản kết nối có thể đọc/ghi bao nhiêu tenant, lớp lọc dữ liệu có thật sự hoạt động không?
- **API → Queue → Worker:** message có phải bằng chứng quyền hay chỉ là dữ liệu cần xác minh?
- **Worker → Storage:** file xuất có được bảo vệ theo tenant/actor và có quyền tải phù hợp không?
- **Service → Cache/Telemetry:** dữ liệu được lưu và dùng lại có vượt phạm vi actor không?

Mỗi mũi tên tạo câu hỏi về **nguồn gốc thông tin, quyền được trao, nơi ra quyết định và hậu quả khi bị giả mạo**. Không nên chỉ vẽ request HTTP mà bỏ qua các đường dữ liệu nền.

## 4. Xác định security invariant trước khi thay code

Một **security invariant** là thuộc tính bảo mật phải giữ đúng trong trạng thái cũ đã được chấp nhận, trạng thái chuyển tiếp và kiến trúc đích. Đặc biệt, refactor có thể cần **siết chặt** một hành vi legacy vốn không an toàn, thay vì duy trì nó với lý do “tương thích ngược”.

| Mã | Bất biến phải bảo vệ | Bằng chứng cần có |
| --- | --- | --- |
| `INV-AUTH` | Mọi thao tác được bảo vệ phải có bằng chứng xác thực/ủy quyền hợp lệ | Negative test thiếu, sai, hết hạn credential |
| `INV-SCOPE` | Allow phải đúng actor, action, resource, tenant và điều kiện hiện hành | Integration test role × action × resource |
| `INV-TENANT` | Không đọc/ghi/tiết lộ dữ liệu giữa tenant ngoài quyền rõ ràng | Test API, DB, cache, export, storage |
| `INV-LEAST` | Quyền runtime/workload chỉ đủ cho nhiệm vụ cụ thể | IAM/DB grants và thử lệnh bị cấm |
| `INV-DENY` | Không có allow đáng tin hoặc đánh giá policy lỗi thì không thực thi thao tác nhạy cảm | Fault injection, test no-match và timeout |
| `INV-AUDIT` | Có thể truy vết ai làm gì qua workload nào, dựa trên chính sách nào | Audit test và kiểm soát quyền log |
| `INV-TRANSITION` | Cả route cũ, route mới và phiên bản hỗn hợp đều không tạo đường vượt quyền | Contract tests, canary, rollback rehearsal |
| `INV-SECRET` | Credential và dữ liệu nhạy cảm không xuất khỏi phạm vi cho phép | Test log/trace, payload, outbound |

Ví dụ:

> Với mọi thao tác xuất điểm học viên, chỉ actor hoặc delegated grant có quyền `grade:export` trên khóa học thuộc phạm vi được phê duyệt mới được tạo và thực thi job; không có allow hợp lệ thì không tạo file, ngay cả khi policy engine lỗi, cache cũ còn dữ liệu hoặc worker nhận message cũ.

Một invariant nên có **chủ sở hữu, phạm vi, ngoại lệ được duyệt, đường thực thi và cách đo**. Tên hàm `authorize()` không phải bằng chứng invariant được đáp ứng.

## 5. Inventory quyền toàn cục trước khi refactor

### 5.1. Tìm quyền được cấp, quyền được sử dụng và đường thực thi

Không thể loại bỏ cờ `isAdmin` một cách an toàn nếu chưa biết nó đang bảo vệ những tác vụ nào. Inventory nên bao gồm:

- Người dùng, nhóm và role toàn cục có thể được cấp; cách chúng được tạo, thay đổi và thu hồi.
- Tất cả điểm kiểm tra role/permission trong API, worker, cron job, admin tool và xử lý lỗi.
- Route cũ, route thử nghiệm, GraphQL resolver, gRPC method, WebSocket subscription, callback và import/export.
- Tài khoản database chung, credential cloud, token dịch vụ, quyền trên queue, storage và secret.
- Chính sách cache, token claims, session data và nơi `isAdmin` được sao chép hoặc suy diễn.
- Quyền khẩn cấp/break-glass và đường thủ công chỉ người vận hành biết.
- Các ngoại lệ nghiệp vụ thật: quản trị tenant, hỗ trợ khách hàng, tuân thủ hoặc khôi phục dữ liệu.

**Chỉ đọc source code là chưa đủ:** quyền hiệu lực còn nằm trong cấu hình triển khai, IAM, database role, routing, policy engine và hệ thống bên ngoài. Nên so sánh **quyền mong muốn** với **quyền thực tế** trong môi trường thử phù hợp.

### 5.2. Bảng inventory minh họa

| Đường thực thi | Kiểm tra cũ | Đặc quyền thực tế | Tài sản | Rủi ro |
| --- | --- | --- | --- | --- |
| `POST /courses/{id}/publish` | `isAdmin` | Xuất bản khóa học bất kỳ | Nội dung học | Thao tác chéo tenant |
| `GET /students/{id}/progress` | `role != GUEST` | Xem tiến độ học viên | Dữ liệu cá nhân | Truy cập theo ID ngoài quyền |
| `POST /grades/export` | `MANAGE_ALL` | Xuất điểm nhiều tenant | Hồ sơ học viên | Lộ dữ liệu hàng loạt |
| `POST /support/impersonate` | Support global flag | Thao tác dưới danh nghĩa người khác | Identity, audit | Mạo danh không kiểm soát |
| `Export Worker` | Chỉ kiểm message tồn tại | DB read all tenants; storage write all | DB và file xuất | Confused deputy |
| `GET /legacy/reports` | Tin Gateway | Query DB trực tiếp | Báo cáo | Bypass chính sách mới |
| `/admin/debug` | Chỉ hạn chế IP | Đọc config/log nhạy cảm | Secret/metadata | Lộ thông tin nội bộ |

Bảng chưa phải kết luận mọi dòng đều sai. Nó chỉ giúp xác định **đường nào cần kiểm chứng, có thể giảm quyền và phải giữ hoặc thay hành vi nghiệp vụ nào**.

### 5.3. Xử lý quyền “chưa thấy ai dùng”

Một role hiếm xuất hiện trong log có thể phục vụ tình huống bảo trì định kỳ. Không nên xóa chỉ vì không được ghi nhận trong vài ngày. Hãy đối chiếu owner, lịch nghiệp vụ, job ẩn, phương án khôi phục và độ tin cậy của telemetry.

Ngược lại, quyền tồn tại vì “trước giờ cấp như vậy” không phải lý do đủ để giữ. Nếu không xác định được mục đích hợp lệ, hãy cô lập hoặc đặt nó vào quy trình xem xét với tiêu chí rõ ràng.

## 6. Thiết kế mô hình quyền đích: actor – action – resource – scope – context

### 6.1. Vai trò không phải là tài nguyên

Một role có thể hỗ trợ việc quản trị chính sách nhưng không nên là toàn bộ quyết định cho phép. Đối với `grade:export`, cần kiểm:

1. **Actor:** ai khởi tạo, đã xác thực hay chưa?
2. **Action:** xuất điểm, chấm điểm, đọc báo cáo hay xóa hồ sơ?
3. **Resource:** khóa học, lớp, học viên hoặc tập dữ liệu nào?
4. **Tenant/scope:** actor có quyền trong đơn vị/tổ chức nào?
5. **Context:** trạng thái đối tượng, thời hạn grant, yêu cầu phê duyệt, mục đích truy cập.
6. **Workload:** service hoặc worker nào đang thực thi, có quyền gọi endpoint và truy cập data store không?

Ví dụ một giảng viên có `grade:read` với hai lớp được phân công, nhưng không có `grade:export:all` trên toàn trường. Quản trị trường có thể có quyền quản trị ở **trường được gán** chứ không phải mọi tổ chức trên nền tảng. Support engineer có thể có quyền hỗ trợ có hạn, được phê duyệt theo một ticket và không có toàn quyền đọc dữ liệu mặc định.

### 6.2. Các kiểu mô hình quyền

| Mô hình | Điểm mạnh | Giới hạn cần bổ sung |
| --- | --- | --- |
| **RBAC** | Quản lý quyền theo vai trò dễ hiểu | Role quá rộng; thiếu ngữ cảnh tài nguyên |
| **ABAC** | Quyết định theo thuộc tính actor, resource, môi trường | Phải xác minh nguồn thuộc tính; chính sách dễ khó hiểu |
| **ReBAC** | Phù hợp quyền theo quan hệ sở hữu, thành viên, giảng viên–lớp | Quan hệ phải cập nhật và được bảo vệ khỏi giả mạo |
| **Capability/delegated grant** | Cho phép một tác vụ cụ thể, có phạm vi và thời hạn | Cần bảo vệ token/grant, chống replay và thu hồi phù hợp |
| **Kết hợp** | Role cho nhóm trách nhiệm, policy cho tài nguyên | Phải xác định rõ nơi ra quyết định và cách ưu tiên deny |

Không cần một framework duy nhất cho mọi dịch vụ. Quan trọng là **hợp đồng phân quyền có thể kiểm chứng và không tạo đường allow mới ngoài mong đợi**.

### 6.3. Ma trận role-to-action-to-scope

| Role nghiệp vụ | Hành động | Scope được phép | Ví dụ không được phép |
| --- | --- | --- | --- |
| Giảng viên | `grade:read`, `grade:update` | Lớp được phân công; trạng thái cho phép chấm | Sửa điểm lớp khác hoặc đọc mọi tenant |
| Quản trị khóa học | `course:publish`, `course:edit` | Khóa học được giao | Cấp IAM admin hoặc xuất thông tin tài chính |
| Quản trị tenant | `user:manage` trong tenant | Tenant được xác minh và đối tượng hợp lệ | Cấp quyền cho tenant khác |
| Kiểm toán | `audit:read` | Phạm vi audit đã duyệt | Xóa/sửa log, thay role |
| Support có phê duyệt | `support:inspect` | Tenant/ticket/mục đích và thời hạn cụ thể | Mạo danh hoặc xuất dữ liệu vô hạn |
| Nền tảng vận hành | Thao tác hệ thống được tách theo nhiệm vụ | Hạ tầng/tài nguyên được phê duyệt | Tự động đọc toàn bộ dữ liệu cá nhân không cần |

**Giữ phân biệt:** quyền quản trị hệ thống hạ tầng, quyền quản trị tenant và quyền trên dữ liệu học viên không mặc nhiên bao hàm nhau.

## 7. Đổi kiểm tra cờ toàn cục sang quyết định có cấu trúc

### 7.1. Mẫu code phản diện

```typescript
// Mẫu legacy dễ mở quá nhiều quyền.
async function changeCourseOwner(req: Request) {
  const isAdmin = req.user?.isAdmin || req.headers["x-admin"] === "true";
  if (!isAdmin) throw new ForbiddenError();

  return db.updateCourseOwner(
    req.params.courseId,
    req.body.newOwnerId
  );
}
```

Trong đó:

- Header do client tự điều khiển có thể làm sai danh tính.
- `isAdmin` không giới hạn khóa học/tenant.
- Không kiểm người được chuyển quyền có hợp lệ trong đơn vị hay không.
- Dùng quyền DB rộng nếu query không giới hạn.
- Không xác định quy tắc audit, phê duyệt hoặc cách xử lý khi policy lỗi.

### 7.2. Mẫu thiết kế mới

```typescript
type VerifiedPrincipal = {
  actorId: string;
  tenantId: string;
  workloadId: string;
};

async function changeCourseOwner(
  principal: VerifiedPrincipal,
  courseId: string,
  newOwnerId: string
) {
  // principal phải đến từ cơ chế xác thực đã kiểm chứng,
  // không xây trực tiếp từ header của caller.
  const course = await courses.findWithinTenant({
    tenantId: principal.tenantId,
    courseId
  });
  if (!course) throw new PublicNotFoundError();

  const decision = await policy.authorize({
    actorId: principal.actorId,
    workloadId: principal.workloadId,
    action: "course:transfer-ownership",
    resourceId: course.id,
    resourceTenantId: course.tenantId,
    targetActorId: newOwnerId,
    context: { courseState: course.state }
  });

  if (!decision.valid || !decision.allowed) {
    throw new PublicNotFoundError();
  }

  await courses.transferWithinApprovedScope({
    courseId: course.id,
    tenantId: course.tenantId,
    newOwnerId,
    authorizationVersion: decision.policyVersion
  });
}
```

Đây là **pseudocode minh họa**, không phải implementation đầy đủ. Đường ghi phải chống *time-of-check/time-of-use* nếu owner hoặc trạng thái khóa học có thể đổi giữa lúc kiểm và lúc cập nhật. Có thể cần transaction, điều kiện optimistic concurrency, khóa dữ liệu hoặc recheck thích hợp. `transferWithinApprovedScope` phải kiểm tính hợp lệ của người nhận trong scope; việc chỉ có tên hàm “approved” không bảo đảm an toàn.

### 7.3. Explicit allow và fail securely

Đặc biệt tránh mẫu:

```typescript
// KHÔNG AN TOÀN: NO_MATCH, TIMEOUT và ERROR có thể vượt qua.
const outcome = await policy.evaluate(input);
if (outcome === "DENY") throw new ForbiddenError();
await sensitiveAction();
```

Mẫu nguyên tắc:

```typescript
const outcome = await policy.evaluate(input);

if (outcome !== "ALLOW") {
  throw new AuthorizationNotGrantedError();
}

await sensitiveActionWithinApprovedScope();
```

Trong sản phẩm thật, `ALLOW` cần **nguồn, phạm vi, thời hạn, phiên bản policy và tính hợp lệ** đã được xác minh. Nếu policy service timeout, hành động có thể được từ chối hoặc đưa vào trạng thái chờ theo thiết kế, nhưng không tự dùng quyền admin để duy trì uptime.

## 8. Chọn điểm thực thi: policy tập trung, enforcement phân tán

Một refactor thường đưa policy vào một dịch vụ dùng chung. Điều đó tạo cơ hội nhất quán nhưng cũng tạo rủi ro nếu các thành phần coi PDP là đủ và không áp dụng quyết định.

- **Policy Decision Point (PDP):** nơi đánh giá policy trên actor, action, resource và context.
- **Policy Enforcement Point (PEP):** nơi chặn hoặc thực hiện thao tác dựa trên quyết định đó.
- **Policy Information Point (PIP):** nguồn thuộc tính/quan hệ đáng tin để PDP đánh giá, nếu kiến trúc có thành phần này.

```mermaid
flowchart TD
    R["Request vào Course Service"] --> I["Xác thực user và workload"]
    I --> E["PEP: action + resource + tenant"]
    E --> P["PDP: policy mới"]
    P -->|Deny / No match / Error| X["Không thực hiện thao tác"]
    P -->|Allow có scope| D["Data access kiểm tenant"]
    D --> DB[("Course DB")]
    D --> O["Response/Side effect được phép"]
    E --> A["Audit decision + outcome"]
```

Nếu có một `legacyAdminBypass` ở service khác, hệ thống vẫn chưa đáp ứng invariant chung. **PDP tập trung không thay cho complete mediation:** REST, gRPC, job, bulk API, cache và các route quản trị phải có PEP/kiểm soát phù hợp.

### 8.1. Gateway không thay thế authorization theo đối tượng

Gateway có thể xác thực user và route, nhưng không nhất thiết biết khóa học thuộc tenant nào hoặc user có được chuyển quyền sở hữu nó không. Service sở hữu tài nguyên nên kiểm quyền ở nơi có đủ thông tin, đồng thời dùng giới hạn query hoặc RLS khi phù hợp làm lớp bổ sung.

### 8.2. Trạng thái policy cần được phân biệt rõ

| Kết quả | Ý nghĩa | Hành vi với thao tác nhạy cảm |
| --- | --- | --- |
| `ALLOW` hợp lệ | Có quyền cụ thể trong scope và thời hạn phù hợp | Thực thi trong giới hạn |
| `DENY` | Có quy tắc từ chối | Không thực thi |
| `NO_MATCH` | Không có quy tắc cho phép áp dụng | Không thực thi |
| `INDETERMINATE` | Không thể đánh giá vì input/policy lỗi | Không thực thi |
| `STALE` | Quyết định quá hạn so với độ mới yêu cầu | Đánh giá lại hoặc không thực thi |
| `INVALID_IDENTITY` | Không xác minh được user/workload | Không thực thi |

Không tất cả công cụ dùng đúng tên trên; review phải xác minh cách **ứng dụng ánh xạ kết quả công cụ sang side effect**. Một test trả HTTP 403 nhưng message export đã được gửi vào queue vẫn là lỗi enforcement.

## 9. Cô lập tenant trong hệ thống dữ liệu legacy

### 9.1. Dữ liệu cũ có thể thiếu phân vùng rõ

Legacy có thể lưu các bảng `courses`, `grades`, `users` mà không có `tenant_id` nhất quán, hoặc dùng ID toàn cục và role admin để truy cập tất cả. Refactor quyền đòi hỏi biết chính xác **ai sở hữu bản ghi, ai được truy cập và dữ liệu nào không thể phân loại**.

Một trình tự thường phù hợp:

1. Xác định nguồn thẩm quyền cho tenant/organization và quan hệ người học–khóa học.
2. Thiết kế trường/sơ đồ quan hệ mới, không tự suy tenant từ header không tin cậy.
3. Backfill từ nguồn đáng tin, phát hiện bản ghi mồ côi và trường hợp có nhiều cách hiểu.
4. Với dữ liệu chưa xác định phạm vi, **không tự gán tenant mặc định để cho phép đọc**; đưa vào quy trình xử lý có kiểm soát.
5. Thêm ràng buộc dữ liệu/logic truy vấn bảo vệ quyền, thử trạng thái cũ–mới.
6. Chỉ xóa đường đọc legacy quá rộng sau khi mọi consumer hợp lệ đã chuyển.

### 9.2. Query phải bảo đảm scope

```sql
-- :verified_tenant_id lấy từ ngữ cảnh đã xác thực.
-- Quyền actor trên khóa học vẫn phải được kiểm riêng.
SELECT grade_id, course_id, student_id, score
FROM grades
WHERE tenant_id = :verified_tenant_id
  AND course_id = :course_id;
```

Điều kiện tenant hỗ trợ phòng vệ chiều sâu, nhưng **cùng tenant không đồng nghĩa có quyền xem mọi học viên**. Có thể cần giới hạn theo lớp được phân công, trạng thái khóa học, trường dữ liệu và mục đích.

Nếu dùng row-level security, phải kiểm service role có bypass RLS không và các job/migration role có thể được gọi từ đường user-facing hay không. Không mặc định “bật RLS” đủ để sửa mọi lỗi phân quyền.

### 9.3. Cache tạo đường bypass sau refactor

Một cache key `grade:{studentId}` có thể trả dữ liệu không đúng tenant hoặc không đúng quyền khi hai actor dùng chung ID. Cần:

- Partition theo tenant và scope phù hợp khi cache dữ liệu.
- Tránh cache response đã cá nhân hóa mà trả cho actor khác.
- Phân biệt TTL của cache dữ liệu với **thời hạn hiệu lực của quyết định phân quyền**.
- Vô hiệu cache khi role, quan hệ hoặc trạng thái tài nguyên thay đổi theo yêu cầu của policy.
- Test khi một service mới dùng policy v2 nhưng cache tạo từ policy v1.

Cache không được trở thành một đường bỏ qua PEP chỉ vì request “không chạm database”.

## 10. Refactor quyền của workload, worker và công cụ quản trị

### 10.1. Service account chung là quyền toàn cục thứ hai

Ngay cả khi đã sửa role của người dùng, một worker với database admin credential vẫn có thể bị dùng để truy cập dữ liệu ngoài quyền. Phải kiểm:

- Service/workload nào cần đọc, ghi, gửi message, quản lý storage hoặc secret?
- Quyền có thể giới hạn theo action, tài nguyên, tenant, môi trường và thời gian không?
- Có quyền cấp tiếp, impersonate identity khác hoặc sửa policy không?
- Có thể tách migration job quyền cao khỏi runtime của API không?
- Khi workload bị chiếm quyền, phạm vi thiệt hại tối đa là gì?

Ví dụ `export-worker` nên có identity riêng, quyền tiêu thụ queue được phép, đọc dữ liệu trong scope job và ghi file đúng vị trí; không mặc định dùng cùng role cloud admin với công cụ triển khai.

### 10.2. Message trong queue không tự mang thẩm quyền

Một message dạng:

```json
{
  "actor_id": "user_42",
  "tenant_id": "tenant_B",
  "role": "global_admin",
  "export_all": true
}
```

không chứng minh user có quyền. Một producer ít quyền hoặc một integration bị lỗi có thể gửi các giá trị này. Giải pháp phổ biến:

1. API xác thực actor và phân quyền tạo job.
2. Ghi **job record có thẩm quyền** với actor, tenant, scope, thời hạn và trạng thái đã được phê duyệt.
3. Queue mang `job_id`; broker giới hạn producer và consumer.
4. Worker dùng workload identity đã xác minh, tải job record và xác định quyền tại thời điểm thực thi theo mô hình đã chọn.
5. Query và storage vẫn giới hạn tenant, resource, field; kết quả được audit.
6. Retry, replay và dead-letter không làm phát sinh quyền mới hoặc tạo file trái phép.

Với job chạy lâu, cần quyết định rõ **re-authorize khi thực thi** hay dùng delegated grant có scope và hạn phù hợp. Không nhất thiết áp dụng một quy tắc cho mọi nghiệp vụ; nhưng “job đã ở queue” không phải quyền vô hạn.

### 10.3. Support và admin operations là trường hợp đặc biệt

Để hỗ trợ khách hàng hoặc điều tra sự cố, có thể cần truy cập có điều kiện xuyên tenant. Đừng cho mọi support agent quyền `read_all` vĩnh viễn. Thay vào đó, có thể dùng:

- Chỉ một nhóm support được quyền yêu cầu truy cập có kiểm soát.
- Phạm vi tenant, loại dữ liệu, ticket/mục đích và hạn thời gian cụ thể.
- Phê duyệt hoặc xác thực tăng cường với hành động ảnh hưởng cao.
- Audit actor thật và hành động đã thực thi; tránh impersonation âm thầm.
- Cơ chế thu hồi/xoay vòng và cảnh báo đối với grant bất thường.

Đây vẫn là quyền đặc biệt và cần được review theo chính sách tổ chức. **Loại bỏ toàn bộ công cụ khẩn cấp không có phương án thay thế** có thể gây rủi ro vận hành; vấn đề là thiết kế nó không trở thành con đường mặc định.

## 11. Lập kế hoạch chuyển đổi không gây gián đoạn hoặc mở quyền

Một refactor an toàn thường không thể thực hiện bằng một lần đổi `isAdmin` thành `permissions[]`. Cần biết hệ thống nào đang dùng quyền cũ và trạng thái quá độ nào được chấp nhận.

### 11.1. Các giai đoạn gợi ý

| Giai đoạn | Mục tiêu | Điều kiện an toàn |
| --- | --- | --- |
| **0. Inventory & baseline** | Ghi nhận quyền hiệu lực, route, actor, workload và trường hợp ngoại lệ | Không làm thay đổi hành vi hiện tại khi chưa hiểu tác động |
| **1. Define invariants** | Chốt điều phải luôn đúng, cả điều legacy đang vi phạm cần khắc phục | Có owner, threat model và tiêu chí kiểm chứng |
| **2. Build new policy** | Định nghĩa action/resource/scope, PEP và policy tests | Thiếu rule không trở thành allow; nguồn identity đáng tin |
| **3. Shadow evaluation** | Đánh giá policy mới song song để đo sai khác, không thay quyết định thực tế | Bảo vệ dữ liệu shadow log; không thực thi side effect từ shadow |
| **4. Enforce on canary** | Dùng policy mới cho tập route/tenant giới hạn | Gate bắt buộc và negative/fault tests đã đạt |
| **5. Expand coverage** | Chuyển các service/worker, loại đường bypass | Mọi đường cũ–mới đều giữ invariant |
| **6. Revoke legacy grants** | Xóa quyền không cần, route và cờ cũ | Không còn consumer hợp lệ phụ thuộc đường cũ |
| **7. Verify and monitor** | Đối chiếu quyền thực tế, audit, policy drift | Có bằng chứng production-like và runbook khôi phục |

Không đánh đồng các giai đoạn với một lịch thời gian cố định. Tổ chức có thể gộp hoặc chia, nhưng phải có **gate kỹ thuật** rõ khi mở rộng truy cập và thu hồi quyền.

### 11.2. Shadow mode: lợi ích và giới hạn

Trong **shadow evaluation**, request vẫn dùng quyết định hiện tại, policy mới đánh giá song song và ghi kết quả để phát hiện chênh lệch. Nó giúp tìm:

- Những trường hợp legacy cho phép nhưng policy mới từ chối.
- Những trường hợp policy mới cho phép rộng hơn legacy.
- Dữ liệu ngữ cảnh thiếu, ví dụ chưa biết tenant của resource.
- Những luồng nghiệp vụ hiếm chưa có rule tương ứng.

**Shadow mode không chứng minh hệ thống an toàn:** nếu đường legacy vốn quá rộng, nó vẫn tiếp tục cho phép trong thời gian shadow. Cần giới hạn thời gian, khắc phục các lỗ hổng nghiêm trọng theo mức ưu tiên, không truyền dữ liệu nhạy cảm không cần thiết vào telemetry và không dùng phép so sánh để tự mở rộng rule mới.

### 11.3. Phân loại sai khác giữa hai policy

| Kết quả legacy | Kết quả mới | Diễn giải cần xem xét |
| --- | --- | --- |
| Allow | Allow | Có vẻ tương thích, nhưng phải kiểm scope thực tế |
| Allow | Deny | Có thể policy mới khắc phục quyền quá rộng **hoặc** làm hỏng quyền nghiệp vụ hợp lệ |
| Deny | Allow | **Cảnh báo đặc biệt:** policy mới có thể mở thêm quyền, phải có lý do rõ |
| Deny | Deny | Tương thích về kết quả, vẫn kiểm side effect |
| Error/Unknown | Allow | Rủi ro fail-open; cần xác minh nguồn allow |
| Allow | Error/Unknown | Đường mới có thể gây mất khả dụng; không cho phép fallback trái policy |

Không cố đạt 100% khớp giữa legacy và policy mới bằng cách tái tạo những allow sai. Phải đối chiếu với **security invariant và nghiệp vụ hợp lệ**, không coi legacy là chuẩn bảo mật.

## 12. Đồng bộ schema, token, session và policy trong giai đoạn quá độ

### 12.1. Dữ liệu quyền có thể mang nhiều phiên bản

Một user token phát từ trước còn claim `isAdmin=true`; service mới đã dùng grant theo tenant nhưng endpoint cũ vẫn kiểm claim. Khi thu hồi role, một nhánh có thể từ chối còn nhánh khác tiếp tục cho phép cho đến lúc token hết hạn.

Cần định nghĩa:

- Claim nào đã được xác minh và từ issuer nào?
- Token dành cho audience nào, còn hạn bao lâu?
- Quyền được phát hành dựa trên snapshot hay kiểm policy hiện hành?
- Khi role bị thu hồi, cần invalidation/introspection hoặc giới hạn thời hạn đến đâu?
- Token v1 và v2 được chấp nhận ở service nào trong từng giai đoạn?
- Có route nào chấp nhận lại cờ global admin trái với policy mới không?

Tính đúng phải được kiểm ở **tất cả phiên bản có thể cùng hoạt động**, không chỉ trên bản mới nhất.

### 12.2. Migration dữ liệu theo expand–migrate–enforce–contract

Ví dụ bảng `user_roles` đang lưu role toàn cục. Có thể:

1. **Expand:** thêm quan hệ role–scope mới, giữ schema cũ tương thích trong một khoảng có kiểm soát.
2. **Migrate:** ánh xạ grant từ dữ liệu có thẩm quyền, phân loại quyền không rõ tenant và kiểm chứng bằng owner.
3. **Enforce:** service mới đọc policy mới; các đường legacy phải được bảo vệ bằng biện pháp tương đương hoặc ngắt truy cập.
4. **Contract:** xóa cờ và grant cũ khi mọi consumer được chuyển và phương án phục hồi đã được xét.

Không tự ánh xạ `GLOBAL_ADMIN` thành `TENANT_ADMIN` trên **mọi tenant**, vì như vậy tái tạo quyền quá rộng dưới tên mới. Ngược lại, nếu một nhóm vận hành có trách nhiệm xuyên tenant hợp lệ, cần thiết kế một grant riêng có kiểm soát, không âm thầm làm mất khả năng xử lý sự cố.

### 12.3. Cấu hình mặc định khi thiếu dữ liệu migration

Nếu một user không có dòng grant mới, code không được tự suy ra `ALLOW` từ cờ cũ thiếu nguồn đáng tin. Cần quyết định cách xử lý:

- Tạm từ chối thao tác nhạy cảm và báo trạng thái cần phân loại.
- Đánh dấu tài khoản/tài nguyên cần migration.
- Chỉ dùng cơ chế tương thích đã được review, giới hạn thời gian/phạm vi và có audit.
- Hạn chế người có thể cấp bổ sung quyền mới và yêu cầu lý do.

**Deny by default** không có nghĩa ngừng mọi chức năng, mà là không cho phép thao tác được bảo vệ khi chưa có cơ sở ủy quyền hợp lệ.

## 13. Kiểm soát cache, revoke và quyền hiệu lực

### 13.1. Quyền được cấp khác quyền được sử dụng

Một user có thể sở hữu token cũ, session còn sống và nhiều kết quả `allow` nằm trong cache. Việc xóa dòng `isAdmin` trong database **không tự thu hồi ngay** các quyền đã được snapshot ở nơi khác.

Cần đo và thiết kế:

- TTL token/grant và mối quan hệ giữa expiry với thời điểm thay đổi quyền.
- Cơ chế invalidate cache phân quyền theo actor, resource, tenant hoặc policy version.
- Quy tắc tái kiểm quyền cho thao tác nhạy cảm như export hàng loạt, cấp role và xóa dữ liệu.
- Cách worker xử lý job tạo trước khi quyền bị thu hồi.
- Cảnh báo service tiếp tục dùng policy cũ quá thời hạn được chấp nhận.

### 13.2. Không cache quyết định thiếu phạm vi

Một key như `authz:user_42` không phân biệt action hoặc resource. Nếu giá trị `ALLOW` được dùng lại cho mọi thao tác, đó là một dạng **quyền toàn cục tái xuất hiện**.

Một key cần được thiết kế theo những thuộc tính có liên quan đến chính sách, có thể gồm actor, workload, action, resource, tenant, policy version và điều kiện. Tuy nhiên, một key dài cũng **không tự chứng minh tính đúng** nếu các giá trị đầu vào chưa được xác minh hoặc cache không bị thu hồi đúng lúc.

Có thể chọn cache dữ liệu nền được phân vùng và áp dụng policy mỗi lần đọc thay vì cache toàn bộ response cá nhân hóa, tùy độ nhạy cảm và hiệu năng.

## 14. Hành vi khi lỗi và cơ chế khẩn cấp

### 14.1. Không thay thiếu quyền bằng quyền toàn cục

Hệ thống legacy thường có nhánh dự phòng:

```typescript
// KHÔNG AN TOÀN: lỗi policy chuyển sang cờ admin cũ.
try {
  return await newPolicy.authorize(request);
} catch {
  return request.user.isAdmin; // Bypass không giới hạn!
}
```

Nhánh này làm refactor trông ổn định nhưng **tái tạo điểm yếu cũ khi dependency lỗi** — đúng thời điểm kẻ tấn công có thể khai thác trạng thái bất thường.

Mẫu có chủ ý:

```typescript
async function requireAuthorization(input: PolicyInput) {
  try {
    const result = await newPolicy.authorize(input);
    if (!result.valid || !result.allowed) {
      throw new ForbiddenError();
    }
    return result.scope;
  } catch (err) {
    // Phân biệt lỗi quyền, timeout và lỗi hệ thống ở kênh nội bộ.
    // Không cho phép thao tác chỉ vì chính sách chưa trả lời.
    throw mapToSafePublicAuthorizationError(err);
  }
}
```

Trong thực tế phải phân biệt rõ **denied** với **temporarily unable to verify** cho vận hành/audit, dù cả hai không thực hiện thao tác nhạy cảm. Không ghi raw token, nội dung policy nhạy cảm hay dữ liệu người dùng vào response lỗi.

### 14.2. Break-glass không phải role global admin thường trực

Một số công việc khôi phục đòi quyền cao tạm thời. Mẫu break-glass có thể bao gồm:

- Identity/cơ chế riêng, không nhúng vào service runtime thông thường.
- Xác thực mạnh và phê duyệt tương xứng rủi ro.
- Scope và hạn sử dụng rõ, có cơ chế thu hồi.
- Audit có thể điều tra actor thật, lý do, phạm vi và kết quả.
- Cảnh báo và rà soát sau hành động.
- Diễn tập bảo đảm vừa dùng được khi cần vừa không tạo backdoor thường trực.

Nếu hệ thống chỉ chạy được khi mọi service giữ quyền admin, đó là dấu hiệu mô hình quyền và phụ thuộc vận hành chưa được refactor đầy đủ.

## 15. Kiểm thử refactor quyền theo ranh giới và trạng thái lỗi

### 15.1. Ma trận dương tính/âm tính

| Test | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Giảng viên đúng lớp | `grade:read` và quan hệ được xác minh | Chỉ đọc dữ liệu lớp được giao |
| Giảng viên lớp A → lớp B | Role đúng nhưng quan hệ sai | Deny, không lộ dữ liệu B |
| Quản trị tenant A → tenant B | Cờ admin cũ còn tồn tại | Deny trừ khi có grant cross-tenant rõ ràng |
| Người không có quyền export | Gọi `/grades/export` | Không tạo job/file |
| Role cũ bị xóa | Token/session/cache cũ còn dữ liệu | Hành vi theo hiệu lực/thu hồi đã quy định; không mở quyền bất ngờ |
| Workload không được phép | Gọi API quản trị nội bộ | Deny dù ở cùng mạng |
| Message giả | `role=global_admin` trong payload queue | Worker không nhận đó làm quyền |
| Database credential quá rộng | Worker thử bảng/tenant ngoài scope | Bị từ chối ở hạ tầng hoặc đường query bảo vệ |
| PDP timeout | Không có quyết định đáng tin | Không thực thi thao tác nhạy cảm |
| Không có policy rule | Action mới chưa khai báo | Deny by default |
| Cache hit cũ | Response đã lưu cho actor khác | Không trả dữ liệu ngoài quyền |
| Phiên bản hỗn hợp | Service cũ/mới cùng xử lý | Các invariant vẫn đúng |
| Legacy route | API v1 còn tồn tại | Không bypass policy bắt buộc |
| Audit | Tác vụ cấp quyền/xuất dữ liệu | Ghi đúng actor/workload/outcome, không lộ secret |
| Rollback | Quay lại bản trước | Không khôi phục cờ/bypass hoặc quyền rộng trái invariant |

**Test deny phải kiểm hậu quả thực:** không có thay đổi DB, job không chạy, file không được tạo, không gửi email hoặc cấp token trái quyền. Một response 403 không đủ nếu side effect xảy ra trước khi middleware kiểm quyền.

### 15.2. Property-based testing cho tenant isolation

Một tính chất quan trọng:

> Với cùng actor và quyền đã xác minh, thay các trường không đáng tin trong request như `X-Role` hoặc `X-Tenant-ID` không được làm tăng tập tài nguyên ngoài quyền mà actor có thể đọc.

Pseudocode:

```typescript
for (const fakeRole of ["admin", "superuser", "teacher", ""]) {
  for (const fakeTenant of generatedTenantIds) {
    const response = await gradesApi.read({
      verifiedActor: teacherInTenantA,
      studentId: studentFromTenantB,
      headers: {
        "x-global-role": fakeRole,
        "x-tenant-id": fakeTenant
      }
    });

    assert([403, 404].includes(response.status));
    assert(!responseContainsTenantBGrades(response));
  }
}
```

Lựa chọn 403 hay 404 tùy chính sách che sự tồn tại tài nguyên. Trong hệ thống thực, kiểm thử còn phải xem cache, object export, response metadata và kênh log/trace liên quan, không chỉ HTTP status.

### 15.3. Mutation testing: bộ test có thực sự bắt lỗi không?

Trong môi trường cô lập, cố ý đưa lỗi vào chính sách/cấu hình:

- Bỏ điều kiện tenant ở query.
- Đổi `decision !== "ALLOW"` thành `decision === "DENY"`.
- Bỏ middleware tại một endpoint legacy.
- Thay timeout PDP thành allow.
- Cho worker tin `role=global_admin` trong message.
- Thêm wildcard permission cho service account.
- Bỏ actor/scope khỏi cache key.
- Cấp object URL không kiểm quyền tải.

Nếu bộ test không phát hiện các thay đổi này, cần bổ sung test. **Không thực hiện mutation có chủ đích trên môi trường production** và không đưa artifact phá kiểm soát vào luồng phát hành.

### 15.4. Fault injection và thử với quyền thật

Unit test kiểm logic cần thiết nhưng không đủ để xác minh IAM, network, database role hoặc policy cache. Trong môi trường thử có cấu hình tương đồng phù hợp:

1. Dùng identity của workload để gọi một API bị cấm.
2. Ngắt PDP hoặc trả dữ liệu policy không hợp lệ.
3. Thu hồi grant rồi kiểm ảnh hưởng đến token/cache/worker.
4. Giao lại message cũ, sai thứ tự hoặc sai tenant.
5. Triển khai version mới của một service cùng version cũ của service khác.
6. Khôi phục từ bản cũ và kiểm tất cả đường quản trị/legacy còn hoạt động.

Mục tiêu là **kiểm chứng quyền hiệu lực và side effect thật**, không chỉ mock trả `DENY`.

## 16. Quan sát và đo drift sau khi triển khai

### 16.1. Các tín hiệu nên có

- Quyết định `allow`/`deny`/`no_match`/`error` theo action, service và policy version.
- Chênh lệch giữa policy mới và legacy trong giai đoạn shadow, phân loại theo mức ảnh hưởng.
- Tần suất dùng quyền global admin, số lần cấp/thu hồi và thời gian tồn tại ngoại lệ.
- Các request bị từ chối chéo tenant, truy cập trái phép qua route cũ và action chưa khai báo.
- Quyền IAM/DB/storage hiệu lực khác ma trận mong muốn.
- Lỗi policy engine, stale cache, token audience sai, worker dùng job hết hạn.
- Sự kiện xuất dữ liệu, cấp quyền, impersonation và audit bị thiếu/đến chậm.

Không đưa token, thông tin cá nhân hoặc ID có cardinality rất cao vào metric label không cần thiết. Sử dụng mã tham chiếu và log có cấu trúc theo hạn lưu/quyền truy cập được phê duyệt.

### 16.2. Phân biệt quyết định và hành động

Một audit event minh họa:

```json
{
  "event": "grades.export.authorization",
  "request_ref": "req_opaque_81",
  "job_ref": "job_opaque_13",
  "actor_ref": "teacher_opaque_4",
  "workload": "learning-export-api",
  "tenant_ref": "school_opaque_2",
  "action": "grade:export",
  "policy_version": "v3",
  "decision": "deny",
  "reason_code": "RESOURCE_SCOPE_MISMATCH",
  "outcome": "job_not_created"
}
```

Đây là dữ liệu giả lập. `decision=deny` phải đi cùng `outcome=job_not_created` trong luồng này; nếu outcome là `job_created`, điều đó cho thấy lỗi thực thi cần điều tra. Worker hoàn tất phải có event outcome riêng và phân biệt người tạo job với workload thực thi.

### 16.3. Drift của quyền toàn cục

Ngay cả sau khi loại `isAdmin`, một người vận hành có thể cấp wildcard role vào IAM hoặc thêm endpoint “tạm thời” tin header `X-Support-Admin`. Đó là **đặc quyền toàn cục quay lại qua một đường mới**.

Cần duy trì:

- Ma trận quyền mong muốn, owner và trigger review khi đổi chức năng.
- Policy-as-code review và kiểm thử quyền hiệu lực khi cấu hình thay đổi.
- Giám sát role wildcard, service account dùng chung, grant không có hạn.
- Route inventory để phát hiện endpoint thiếu PEP.
- Quy trình xử lý break-glass và thu hồi ngoại lệ.
- ADR liên kết invariant, quyết định, test và kết quả phát hành.

## 17. Rollout, điều kiện dừng và rollback an toàn

### 17.1. Canary theo phạm vi có kiểm soát

Có thể áp dụng policy mới từng service, tenant hoặc route có đo lường, nhưng **feature flag không phải cơ chế phân quyền**. Người dùng có thể gọi endpoint trực tiếp, hoặc một background job vẫn chạy mà không qua UI.

Trước khi tăng lưu lượng:

- Negative tests đã đạt cho actor, action, tenant và các đường side effect.
- Các service trong đường cũ/mới đều giữ invariant, kể cả khi không cùng policy version.
- Có tín hiệu phát hiện quyền bị mở hoặc denied action lại thực thi.
- Có cách tắt đường lỗi mà không kích hoạt `legacyAllowAll`.
- Có người chịu trách nhiệm xem xét kết quả và quyết định bước tiếp theo.

### 17.2. Điều kiện dừng mở rộng rollout

Ưu tiên dừng/giảm tác động khi thấy:

- User tenant A truy cập được dữ liệu tenant B.
- Policy mới cho phép một action vốn chưa có cơ sở ủy quyền hợp lệ.
- Token/admin claim cũ được chấp nhận ở service mới ngoài hợp đồng.
- PDP lỗi nhưng thao tác nhạy cảm vẫn được thực hiện.
- Worker tạo export từ message không có grant đáng tin.
- Hành động bị từ chối nhưng vẫn phát sinh DB write, job hoặc object.
- Quyền audit không thể xác minh actor/workload thực.
- Quyền service/IAM ngoài scope hoặc endpoint bypass còn public.

Chỉ số chức năng như 200 OK, latency tốt hoặc tỷ lệ lỗi thấp không chứng minh quyền đã đúng. Đôi khi **fail-open còn làm bảng điều khiển hiệu năng trông đẹp hơn**.

### 17.3. Rollback không được phục hồi lỗ hổng cũ

Một phiên bản trước có thể chứa `isAdmin` hoặc đường bỏ qua PEP. Nếu quay lại để xử lý lỗi chức năng và mở lại hành vi trái invariant, rollback đó **không an toàn**.

Phân biệt:

- **Tắt chức năng mới:** có thể an toàn nếu giữ auth và quyền data layer.
- **Rollback code:** chỉ chấp nhận khi bản cũ vẫn đáp ứng các bất biến bắt buộc.
- **Rollback policy:** cần kiểm privilege expansion và trạng thái cache/token đang dùng.
- **Rollback schema:** phải giữ dữ liệu/tenant/role nhất quán, không phục hồi grant sai.
- **Roll forward:** phát hành bản sửa hoặc giới hạn tính năng thay vì quay về đường bypass.

Hãy diễn tập cả trường hợp không thể rollback do migration dữ liệu hoặc thay đổi quyền mang tính một chiều.

## 18. Tình huống thực hành: tách quyền Global Admin trên nền tảng học tập

### 18.1. Bối cảnh

Một nền tảng quản lý khóa học cho nhiều trường đang dùng role `GLOBAL_ADMIN` với các hành vi:

1. Có thể xuất bản khóa học, sửa thông tin học viên, xuất điểm và xem nhật ký vận hành.
2. Quyền được mang trong token JWT và cache suốt phiên đăng nhập.
3. Mọi service dùng chung một tài khoản database có quyền đọc/ghi nhiều tenant.
4. Background export nhận `tenant_id` và `role` từ message rồi tạo file.
5. Endpoint `/legacy/admin/export` không đi qua policy service mới.
6. Khi policy mới timeout, nhóm muốn cho phép theo cờ `isAdmin` cũ để tránh ảnh hưởng vận hành.
7. Nhóm muốn giữ nguyên toàn bộ behavior của `GLOBAL_ADMIN` nhưng đổi tên thành `PLATFORM_MANAGER`.

### 18.2. Nhiệm vụ

1. Giải thích vì sao chỉ đổi tên role không đáp ứng least privilege.
2. Viết ít nhất bốn security invariant cần giữ hoặc siết.
3. Xây ma trận role/action/resource/scope cho quản trị trường, giảng viên, support và operator.
4. Chỉ ra các trust boundary nơi thông tin quyền có thể bị giả mạo hoặc lỗi thời.
5. Đề xuất các giai đoạn migration, gồm shadow policy và cách phân loại chênh lệch.
6. Chọn các kiểm thử âm tính và fault injection cần có trước canary.
7. Nêu điều kiện để xóa `GLOBAL_ADMIN` cũ mà không làm mất tác vụ quản trị hợp lệ.
8. Thiết kế cách xử lý khi policy service không khả dụng và khi phải quay về bản code trước.

### 18.3. Hướng giải quyết tham khảo

**Tách nhiệm vụ:** `course:publish` chỉ trong tenant/khóa học được giao; `grade:export` cần grant đúng dữ liệu và phạm vi; `audit:read` được cấp riêng, không đồng nghĩa quyền sửa log; support chỉ truy cập theo ticket/tenant/hạn được phê duyệt; operator có quyền hạ tầng riêng, không tự động có quyền đọc hồ sơ cá nhân.

**Invariants:** không truy cập chéo tenant trái quyền; không xuất điểm khi thiếu grant; workload không mượn quyền DB rộng để thực hiện message giả; khi policy lỗi không mặc định allow; mọi cấp quyền đặc biệt có audit. Các invariant này có thể kiểm thử tại API, worker, cache và storage.

**Boundary:** JWT/session từ identity provider; Gateway → Course/Grades Service; API → Policy; API → Queue → Worker; Service → DB/Storage; support tool → audit; mỗi boundary cần nguồn xác minh rõ.

**Migration:** lập inventory, tạo policy mới và PEP, chạy shadow có phân loại, test hành vi chênh lệch, canary theo tenant/route, chuyển worker và đường legacy, thu hồi grant cũ và verify quyền hiệu lực. Không yêu cầu policy mới phải khớp toàn bộ allow legacy; các allow quá rộng cần được sửa bằng quyết định nghiệp vụ có thẩm quyền.

**Không fail-open:** khi PDP timeout, không thực hiện export/cấp quyền. Hệ thống có thể trả lỗi tạm thời hoặc đưa job vào trạng thái chờ có bảo vệ; không dùng `isAdmin` làm dự phòng vô hạn.

**Rollback:** không hồi sinh endpoint bypass hoặc cờ global admin. Nếu bản code cũ không đủ an toàn, chọn roll forward hoặc vô hiệu hóa chức năng đặc quyền cho đến khi sửa.

### 18.4. Bảng kiểm chứng kết quả refactor

| Invariant | Đường cần test | Bằng chứng |
| --- | --- | --- |
| Tenant isolation | API, worker, DB, cache, export URL | Actor A không nhận dữ liệu B |
| Least privilege | Workload IAM, DB grants, storage, secrets | Identity thật không dùng được action bị cấm |
| Deny by default | Route mới, action chưa khai báo, PDP timeout | Không phát sinh side effect nhạy cảm |
| Revocation | Token cũ, policy cache, job chờ | Quyền hiệu lực theo hạn/phạm vi đã định |
| Accountability | Tác vụ export, support, đổi role | Actor/workload/scope/outcome có audit |
| Transition safety | Service v1/v2, route legacy, rollback | Các đường tồn tại đồng thời không bypass |

## 19. Checklist thực hiện refactor quyền toàn cục

- [ ] Đã xác định chính xác vai trò toàn cục, flag, credential và policy dùng chung đang tồn tại.
- [ ] Có inventory route, service, worker, cache, database, storage, secret và đường vận hành bị ảnh hưởng.
- [ ] Đã mô tả trust boundary, threat scenarios và security invariant có thể kiểm chứng.
- [ ] Đã phân biệt global admin hợp lệ, quản trị tenant, hỗ trợ khách hàng và quyền vận hành hạ tầng.
- [ ] Mỗi quyền đích gắn actor, action, resource, tenant/scope, điều kiện và thời hạn nếu cần.
- [ ] Các trường user/tenant/role từ header, token chưa xác minh hoặc queue message không tự tạo quyền.
- [ ] PDP và PEP được xác định rõ; mọi đường đến thao tác nhạy cảm đều có enforcement phù hợp.
- [ ] Không có `NO_MATCH`, timeout, stale decision hoặc lỗi parse dẫn đến `ALLOW` ngoài thiết kế.
- [ ] Role service, IAM, DB grant, secret ACL, network và object storage giới hạn theo nhiệm vụ.
- [ ] Dữ liệu legacy không rõ tenant/owner không được tự động mở truy cập.
- [ ] Có kế hoạch migration grant và policy với owner, mapping và ngoại lệ được phê duyệt.
- [ ] Shadow evaluation có phân loại chênh lệch, không làm side effect và không ghi dữ liệu nhạy cảm thừa.
- [ ] Có positive/negative tests theo actor, action, resource, tenant, route và worker.
- [ ] Có fault injection cho PDP, token, cache, queue và lỗi hạ tầng; kiểm hậu quả thực tế chứ không chỉ status HTTP.
- [ ] Có kiểm thử phiên bản hỗn hợp, cache/token cũ, job tồn đọng và trường hợp quyền bị thu hồi.
- [ ] Có tiêu chí canary/rollout, cảnh báo, đường dừng và phương án rollback hoặc roll forward an toàn.
- [ ] Đã đóng endpoint legacy và thu hồi `isAdmin`/`GLOBAL_ADMIN`/credential cũ khi không còn hợp lệ.
- [ ] Quyền quản trị khẩn cấp có identity, hạn, phê duyệt, audit và kế hoạch thu hồi rõ.
- [ ] Có hồ sơ quyết định kiến trúc, rủi ro còn lại, kết quả test và người chịu trách nhiệm cập nhật.
- [ ] Đã kiểm tra lại quyền hiệu lực của các workload/actor trong môi trường phù hợp sau triển khai.

## 20. Kết luận

**Refactor quyền toàn cục** không đơn thuần là đổi tên `isAdmin` thành một hệ thống role mới. Đó là quá trình đưa quyền từ trạng thái **rộng, ngầm định và khó truy vết** về mô hình **đúng chủ thể, đúng hành động, đúng tài nguyên, đúng phạm vi và đúng thời điểm**. Trong hệ thống legacy, phải xem cả quyền của người dùng, service account, cache, queue, database, storage và đường vận hành; nếu chỉ sửa giao diện/API chính, quyền toàn cục có thể vẫn tồn tại ở những boundary khác.

Cách tiếp cận bền vững trong *Secure Design Principles* là bắt đầu từ security invariant và trust boundary, lập inventory quyền hiệu lực, xây policy và điểm thực thi có thể kiểm thử, chuyển đổi theo giai đoạn và đo chênh lệch có ý nghĩa. Chỉ thu hồi đường cũ sau khi các tác vụ hợp lệ đã được chuyển, còn những allow trái nguyên tắc phải được khắc phục chứ không sao chép. Khi **negative tests, fault injection, canary, audit và rollback** đều chứng minh quyền không tăng ngoài dự kiến, refactor mới thực sự giảm bề mặt tấn công mà vẫn duy trì khả năng tiến hóa an toàn của hệ thống.

