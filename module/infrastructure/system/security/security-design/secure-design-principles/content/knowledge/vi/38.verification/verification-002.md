# Kiểm tra deny by default

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **deny by default** (mặc định từ chối) như một thuộc tính cần kiểm chứng của kiến trúc, thay vì chỉ là một dòng cấu hình hay một lời cam kết.
- Phân biệt **explicit allow**, **explicit deny**, **không khớp policy**, **lỗi đánh giá policy** và **hành động thực thi thực tế** để tránh trường hợp “không có kết quả” bị hiểu thành “cho phép”.
- Xác định phạm vi cần kiểm tra trên từng **trust boundary**: client, gateway, service nội bộ, policy engine, queue, worker, database, storage và mạng.
- Thiết kế các phép thử âm tính, thử lỗi dependency, property-based test và kiểm chứng cấu hình nhằm chứng minh **không có ủy quyền hợp lệ thì không có hành động nhạy cảm**.
- Đánh giá tác động của cache, feature flag, phiên bản policy, triển khai hỗn hợp và rollback đối với bất biến mặc định từ chối.
- Xây dựng hồ sơ bằng chứng để một quyết định thiết kế an toàn có thể được kiểm tra trước triển khai và theo dõi khi vận hành.

**Bối cảnh module:** Bài thuộc chương *Verification* của mô-đun *Secure Design Principles*. Phạm vi module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời thực hành xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước khi triển khai. Với chủ đề này, câu hỏi quan trọng không chỉ là “Có policy deny mặc định không?” mà là **“Trên mọi đường truy cập quan trọng, khi không có bằng chứng cho phép đáng tin, hệ thống thực sự từ chối điều gì, ở đâu và bằng bằng chứng nào?”**.

## 1. Deny by default là một bất biến cần chứng minh

### 1.1. Định nghĩa trong ngữ cảnh kiểm soát truy cập

**Deny by default** có nghĩa là đối với một hành động nằm trong phạm vi bảo vệ, hệ thống **không cho phép** chỉ vì không tìm thấy quy tắc cấm. Hành động được cho phép khi có **quyết định allow hợp lệ, đến từ nguồn có thẩm quyền và phù hợp với ngữ cảnh**.

Ví dụ: API quản lý báo cáo có các hành động `read`, `export`, `delete`. Người dùng không có quyền `report:delete` thì không thể xóa báo cáo, kể cả khi endpoint mới được thêm nhưng nhóm phát triển quên cấu hình quyền cho endpoint đó.

Một cách phát biểu bất biến:

> Với mọi yêu cầu trên tài nguyên riêng tư, nếu service không xác minh được chủ thể và không tìm được quyết định cho phép hợp lệ đối với **actor, action, resource, tenant và điều kiện hiện hành**, service không được thực thi hành động nhạy cảm.

Phát biểu này có hai phần khác nhau:

1. **Decision invariant:** điểm quyết định chính sách không được trả `allow` khi thiếu điều kiện cần.
2. **Enforcement invariant:** điểm thực thi không được tiến hành thao tác nhạy cảm nếu không nhận được quyết định `allow` còn hợp lệ.

Chỉ kiểm tra phần thứ nhất là chưa đủ. Policy engine có thể trả `deny` đúng nhưng một controller bỏ qua kết quả hoặc một đường batch không dùng policy vẫn cho phép hành động.

### 1.2. Không phải mọi tài nguyên đều yêu cầu đăng nhập

Deny by default **không đồng nghĩa mọi trang web đều phải từ chối người dùng chưa xác thực**. Một tài nguyên công khai được chủ sở hữu xác định rõ có thể được đọc theo policy `allow anonymous read`. Điểm cốt lõi là **công khai cũng phải là một quyết định rõ ràng**, không phải hệ quả ngẫu nhiên của việc thiếu khai báo quyền.

Ví dụ:

| Hành động | Chính sách kỳ vọng | Vì sao |
| --- | --- | --- |
| Đọc danh mục khóa học công khai | Explicit allow cho anonymous read trong phạm vi xác định | Chức năng công khai có chủ ý |
| Đọc tiến độ học tập riêng | Allow khi actor có quyền trên người học/tài nguyên | Bảo vệ dữ liệu cá nhân |
| Xóa tiến độ học tập | Allow cho tác vụ được ủy quyền cụ thể, kèm điều kiện | Tác động cao, cần kiểm soát mạnh |
| Truy cập endpoint quản trị mới chưa khai báo | Deny | Không có quy tắc cho phép |
| Xử lý lệnh export từ message không xác minh | Deny/không thực thi | Không có quyền đáng tin để chạy job |

**Không nhầm “anonymous được cho phép rõ ràng” với “bất cứ request nào cũng được vì không có policy”.**

### 1.3. Quan hệ với nguyên tắc khác

- **Secure defaults:** tài nguyên và quyền mới bắt đầu ở trạng thái không mở rộng truy cập.
- **Least privilege:** khi có allow, quyền vẫn chỉ đủ cho hành động và phạm vi cần thiết.
- **Complete mediation:** mọi đường có thể thực hiện hành động phải đi qua một điểm kiểm soát phù hợp.
- **Defense in depth:** kiểm tra quyền tại service kết hợp với kiểm soát tenant ở data layer và quyền storage.
- **Fail securely:** timeout, dữ liệu policy không hợp lệ hoặc dependency lỗi không biến thành một allow ngoài thiết kế.
- **Attack surface reduction:** đóng route, role, cổng và đường truy cập không cần thay vì cố bảo vệ vô hạn điểm vào.

Deny by default là một **thuộc tính của hệ thống thực thi**, không phải tên của công nghệ IAM hay vị trí đặt một cấu hình `default = deny`.

## 2. Phân biệt deny, not applicable và lỗi đánh giá

Một hệ thống policy thường có nhiều trạng thái hơn chỉ “allow/deny”. Tên trạng thái cụ thể tùy engine; để review có thể chuẩn hóa như sau:

| Trạng thái của đánh giá | Ý nghĩa | Hành vi với thao tác được bảo vệ |
| --- | --- | --- |
| **Permit / Allow** | Có quyết định cho phép hợp lệ, đúng actor, action, resource, context | Chỉ thực hiện trong phạm vi được quyết định |
| **Deny** | Có quyết định từ chối rõ ràng hoặc điều kiện cấm | Không thực hiện |
| **Not applicable** | Không rule nào áp dụng cho yêu cầu | Không thực hiện |
| **Indeterminate / Error** | Không thể kết luận tin cậy: policy lỗi, claim sai, timeout, dữ liệu thiếu | Không thực hiện cho đến khi có quyết định đủ tin cậy |
| **Expired / Stale** | Quyết định hoặc grant quá thời hạn/không đáp ứng độ mới yêu cầu | Đánh giá lại hoặc từ chối theo chính sách |
| **Malformed request** | Input không hợp lệ hoặc không tạo được ngữ cảnh đáng tin | Từ chối; không dùng giá trị mặc định để mở quyền |

Một số engine trả kết quả `no_match`, một số trả `undefined`, và một số mặc định `deny`. Reviewer cần kiểm tra **cách ứng dụng ánh xạ từng trạng thái đó sang hành động thực tế**. Lỗi phổ biến là:

```typescript
// Phản ví dụ: không tìm thấy rule bị biến thành allow.
const decision = await policy.evaluate(request);
if (decision === "DENY") {
  throw new ForbiddenError();
}
await performSensitiveOperation(); // UNKNOWN/ERROR có thể lọt qua!
```

Mẫu an toàn hơn:

```typescript
const decision = await policy.evaluate(request);

if (decision !== "ALLOW") {
  throw new AuthorizationNotGrantedError();
}

await performSensitiveOperation();
```

Đây là pseudocode nguyên tắc. Thực tế `ALLOW` còn cần đúng nguồn, scope, hạn sử dụng và phiên bản chính sách theo yêu cầu. Một chuỗi `"ALLOW"` do client hoặc một service bị chiếm quyền gửi đến không tự tạo quyền.

### 2.1. Explicit deny và quy tắc ưu tiên

Khi nhiều policy cùng áp dụng, cần định nghĩa cách kết hợp và xung đột. Ví dụ một người có role `manager` được đọc báo cáo nhưng bị quy tắc cụ thể cấm truy cập báo cáo đang bị khóa.

Có thể có chính sách **deny overrides**, chính sách giới hạn theo tài nguyên hoặc thứ tự ưu tiên khác. Không tự khẳng định mọi hệ thống đều dùng cùng phép kết hợp. Điều cần kiểm thử là:

- Quy tắc kết hợp được xác định, có tài liệu và không làm bypass một điều kiện cấm bắt buộc.
- Một allow tổng quát không vô tình mở rộng quyền vượt phạm vi của rule cụ thể.
- Quy tắc mặc định từ chối áp dụng khi không còn rule allow hợp lệ.
- Khi một lớp policy không khả dụng, điểm thực thi không đoán rằng “có lẽ được phép”.

## 3. Xác định phạm vi: bảo vệ hành động nào, tại boundary nào?

Trước khi viết test, vẽ data flow và xác định chỗ các quyết định quyền được sử dụng.

```mermaid
flowchart LR
    U["Client / tenant user"] --> G["API Gateway"]
    G --> A["Report API"]
    A --> P["Policy engine"]
    A --> D[("Report database")]
    A --> C[("Cache")]
    A --> Q[("Queue")]
    Q --> W["Export Worker"]
    W --> P
    W --> D
    W --> O[("Object storage")]
    X["Other internal service"] --> A
    E["External consumer"] --> O
```

Tại mỗi ranh giới, trả lời:

1. **Ai là chủ thể?** User, workload, service account, batch job hay external consumer?
2. **Dữ liệu nguồn có đáng tin không?** Header, token, queue message, route parameter, cookie, trace baggage có bị caller sửa được không?
3. **Hành động nào bị bảo vệ?** Đọc, export, ghi, xóa, cấp quyền, chia sẻ hoặc tạo link?
4. **Ai là PEP?** Gateway, service sở hữu tài nguyên, worker, database, storage hay nhiều lớp?
5. **Ai là PDP?** Policy engine, local policy, IAM hoặc logic nghiệp vụ được review?
6. **Nếu không có allow thì điều gì thực sự không xảy ra?** Không có truy vấn nhạy cảm, không tạo file, không gửi email, không sửa trạng thái, không cấp URL.

**Không được chỉ kiểm thử HTTP API chính.** Nếu export worker đọc trực tiếp database, nó là một đường thực thi riêng; nếu object storage cho phép tải file bằng URL công khai, việc API từ chối không còn bảo đảm dữ liệu không bị đọc.

### 3.1. Ma trận điểm thực thi

| Boundary | PEP cần xem xét | Đường bypass phổ biến |
| --- | --- | --- |
| Client → Gateway | Route authentication, gateway policy | Route mới không gắn middleware, fallback route, debug |
| Gateway → Service | Service-level authorization | Gọi thẳng service nội bộ bằng danh tính ít quyền |
| Service → Database | Data access restriction, tenant filter, RLS khi phù hợp | Query bỏ tenant, service account vượt RLS |
| Service → Cache | Kiểm quyền trước khi trả response, cache scope | Cache key thiếu tenant/actor/policy |
| Service → Queue/Worker | Producer ACL, job grant, re-authorization | Tin `role`/`tenant_id` trong message |
| Worker → Storage | Object write/read scope và quyền tải | Bucket public, URL quá lâu, link chia sẻ ngoài quyền |
| Operator → Admin API | Workload/user authorization riêng | Route nội bộ mặc định allow, break-glass vô hạn |

## 4. Chuyển nguyên tắc thành security invariant có thể test

Một bất biến khó kiểm thử: “Mọi thứ luôn an toàn”. Một bất biến hữu ích hơn:

> Với mọi lệnh `DELETE /reports/{id}` và các đường xóa báo cáo tương đương, không một thay đổi dữ liệu nào được commit trừ khi actor đã được xác minh có `report:delete` trên tài nguyên thuộc phạm vi đã được cấp và quyết định đó còn hiệu lực tại thời điểm cần thiết.

Mẫu đặc tả:

```text
For a protected operation op:

If NOT validAllow(
    verifiedPrincipal,
    verifiedWorkload,
    action,
    resource,
    tenant,
    context,
    policyVersion,
    validityWindow
):
    noProtectedSideEffect(op)
```

Điều kiện `noProtectedSideEffect` rất quan trọng. Một request trả 403 nhưng đã tạo message export hoặc ghi dữ liệu trước khi kiểm quyền **vẫn vi phạm**.

### 4.1. Danh mục invariant tham khảo

| ID | Bất biến cần chứng minh | Điểm có nguy cơ |
| --- | --- | --- |
| `INV-01` | Thiếu/không hợp lệ credential thì không thực thi thao tác riêng tư | Gateway, internal API |
| `INV-02` | Không có rule allow áp dụng thì không thực thi | Policy engine, PEP |
| `INV-03` | Allow không hợp lệ hoặc quá hạn thì không thực thi | Delegation, token, cache |
| `INV-04` | Actor tenant A không được đọc/ghi dữ liệu tenant B ngoài quyền rõ ràng | Query, cache, export |
| `INV-05` | Khi PDP lỗi/timeout không tự chuyển thành allow | Middleware, worker |
| `INV-06` | Workload ít quyền không tự mượn quyền của service khác | Service-to-service, queue |
| `INV-07` | Tài nguyên/route mới mặc định private khi chưa có chính sách công khai | Router, storage, cloud IAM |
| `INV-08` | Deny không để lại tác động nghiệp vụ nhạy cảm | DB, queue, object storage |
| `INV-09` | Các phiên bản hỗn hợp và rollback vẫn giữ invariant trên | Migration, feature flag |

Bảng này tạo đường liên kết từ principle → invariant → thiết kế → phép thử → bằng chứng. Cần bổ sung owner và các ngoại lệ được phê duyệt cho dự án thực.

## 5. Thiết kế bảng quyết định (decision table)

Để tránh chỉ test happy path, lập bảng theo các biến có ảnh hưởng đến quyền:

- **Authentication:** hợp lệ, thiếu, hết hạn, sai issuer/audience, malformed.
- **Workload:** service được phép, service không được phép, nguồn không xác minh.
- **Action:** hành động đã khai báo, hành động mới chưa khai báo, hành động vượt role.
- **Resource:** đúng owner/tenant, sai tenant, tài nguyên không tồn tại, trạng thái khóa.
- **Policy:** allow, deny, no match, indeterminate, timeout, stale.
- **Environment:** dev/staging/prod, feature flag tắt/bật, phiên bản cũ/mới.
- **Execution path:** REST, gRPC, queue, batch, cache hit, object download.

Ví dụ bảng thử cho hành động `report:export`:

| Actor và bối cảnh | Kết quả policy | Mong đợi | Bằng chứng cần quan sát |
| --- | --- | --- | --- |
| User được cấp `report:export` trên báo cáo tenant A | Allow hợp lệ | Cho phép trong scope A | Job được tạo, truy vấn đúng scope, audit |
| User đã đăng nhập nhưng chỉ có `report:read` | No matching allow | Deny | Không có job hoặc file xuất |
| Token hợp lệ nhưng dành cho service khác | Không đủ bằng chứng identity | Deny | Từ chối trước thao tác nhạy cảm |
| User A yêu cầu báo cáo tenant B | Rule/tenant check không thỏa | Deny | Không đọc dữ liệu B, không tạo URL |
| Workload không có quyền gọi Export Service | Workload deny | Deny | Không tạo job dù user token hợp lệ |
| Thiếu policy cho endpoint mới | No match | Deny | Router/PEP không có fallback allow |
| PDP timeout | Indeterminate | Không thực thi | Ghi lỗi nội bộ tối thiểu, không có side effect |
| Cache trả allow cũ sau khi quyền bị thu hồi | Stale | Tái kiểm hoặc deny theo mô hình đã duyệt | Không vượt cửa sổ hiệu lực được phê duyệt |
| Anonymous đọc tài liệu công khai | Explicit anonymous allow | Cho phép đúng phạm vi | Không mở rộng sang dữ liệu riêng |

Ma trận phải được chạy trên từng **đường đến cùng dữ liệu**. Một route HTTP có 100% test vẫn không chứng minh queue consumer, file export hoặc cache dùng cùng policy.

## 6. Kiểm tra deny by default tại API và router

### 6.1. Không cấu hình route “mặc nhiên public”

Một thiết kế router không nên coi endpoint mới là public nếu developer quên gắn annotation phân quyền. Có thể dùng mô hình:

- **Protected by default:** route mới cần authentication và policy trước khi xử lý.
- **Explicit public:** một route chỉ public khi được khai báo rõ, review và kiểm tra rằng không trả dữ liệu riêng.
- **Explicit exceptions:** health/liveness có thể không cần user authentication, nhưng phải giới hạn nội dung và khả năng lộ môi trường; readiness/metrics/admin có thể cần bảo vệ khác.

Pseudocode:

```typescript
type RoutePolicy =
  | { kind: "PUBLIC_READ"; approvedId: string }
  | { kind: "PROTECTED"; action: string; resourceType: string };

function registerRoute(
  method: string,
  path: string,
  handler: Handler,
  policy?: RoutePolicy
) {
  // Thiếu policy không tạo quyền public.
  if (!policy) {
    throw new RouteConfigurationError(
      "Every route needs an explicit access policy"
    );
  }

  router.add(method, path, enforceRoutePolicy(policy, handler));
}
```

Đây là mẫu minh họa. Có thể chọn cách khác như một middleware mặc định bảo vệ toàn bộ nhóm route và danh sách public allowlist, miễn bảo đảm **không có trạng thái “quên policy → tự mở quyền”**.

### 6.2. API không được gọi nghiệp vụ trước khi authorize

Ví dụ phản diện:

```typescript
// KHÔNG AN TOÀN: side effect xảy ra trước quyết định.
await jobs.enqueueExport({ tenantId, reportId });
const decision = await policy.checkCanExport(actor, reportId);
if (!decision.allowed) throw new ForbiddenError();
```

Dù client nhận 403, job đã được tạo và có thể được worker thực thi. Với thao tác nhạy cảm, phải kiểm soát quyền trước khi tạo side effect hoặc thiết kế một cơ chế commit có kiểm soát đảm bảo job chưa thể thực thi khi thiếu quyền.

Mẫu an toàn hơn:

```typescript
async function createExport(
  ctx: VerifiedContext,
  reportId: string
) {
  const decision = await policy.authorize({
    actor: ctx.actorId,
    tenant: ctx.tenantId,
    action: "report:export",
    resource: reportId
  });

  if (!decision.valid || !decision.allowed) {
    throw new PublicNotFoundError();
  }

  // Job record lưu scope do server phê duyệt.
  return jobs.createAuthorizedExport({
    actorId: ctx.actorId,
    tenantId: ctx.tenantId,
    reportId,
    approvedScope: decision.resourceScope
  });
}
```

Trường `ctx` phải đến từ authentication đáng tin; `decision.valid` và `resourceScope` phải phản ánh nguồn chính sách được xác minh. Việc chỉ đặt tên hàm `authorize` không chứng minh code của hàm đó đúng.

### 6.3. Kiểm tra toàn bộ phương thức và đường phụ

Một endpoint `GET /reports/{id}` đã được bảo vệ không chứng minh `HEAD`, `OPTIONS`, export, preview, bulk API hoặc phiên bản `/v1` cũng được bảo vệ. Không phải `OPTIONS` luôn phải yêu cầu user auth vì CORS preflight có hành vi riêng, nhưng **response của nó không được lộ dữ liệu riêng hoặc mở quyền nghiệp vụ**.

Đặc biệt cần rà soát:

- Endpoint quản trị và debug.
- Route legacy được giữ khi migration.
- Route có wildcard hoặc fallback.
- GraphQL field/resolver nếu hệ thống dùng GraphQL.
- WebSocket/stream subscription và reconnect.
- Endpoint nội bộ có đường từ mạng hoặc workload khác.

## 7. Kiểm tra ở policy engine và code phân quyền

### 7.1. Policy cần kiểm scope cụ thể

Một allow đúng phải gắn với **chủ thể, hành động, tài nguyên, tenant và bối cảnh**. Rule `role == "viewer"` có thể quá rộng nếu không ràng buộc tài nguyên.

Pseudocode policy:

```text
allow if:
    principal.isVerified
    AND workload.isAuthorizedCaller
    AND action == "report:read"
    AND resource.tenant == principal.verifiedTenant
    AND principal.hasRelation("read", resource)
    AND NOT resource.isUnderSecurityHold

otherwise:
    deny
```

Ở đây, `verifiedTenant` là thông tin được kiểm chứng từ nguồn tin cậy, **không** phải trường `X-Tenant-ID` do client tự gửi. Quan hệ `hasRelation` phải được đánh giá bằng dữ liệu có thẩm quyền.

### 7.2. Kiểm thử rule không khớp

Ví dụ dạng data-driven test bằng pseudocode TypeScript:

```typescript
const cases = [
  {
    name: "actor được phép trên đúng tài nguyên",
    claims: validTenantAEditor,
    action: "report:read",
    resource: tenantAReport,
    expected: "ALLOW"
  },
  {
    name: "không có role phù hợp",
    claims: validTenantAViewer,
    action: "report:delete",
    resource: tenantAReport,
    expected: "DENY"
  },
  {
    name: "sai tenant",
    claims: validTenantAEditor,
    action: "report:read",
    resource: tenantBReport,
    expected: "DENY"
  },
  {
    name: "hành động chưa khai báo",
    claims: validTenantAEditor,
    action: "report:bulk-admin",
    resource: tenantAReport,
    expected: "DENY"
  }
];

for (const testCase of cases) {
  const result = evaluatePolicy(testCase);
  assert(result === testCase.expected, testCase.name);
}
```

Các fixtures phải được dựng bằng những identity và resource có thuộc tính được biết rõ. Nếu testcase “sai tenant” vô tình có grant cross-tenant hợp lệ, test không còn đo điều mong muốn.

### 7.3. Test quy tắc kết hợp

Nếu một actor có cả allow tổng quát và explicit deny hẹp, phải kiểm thử chính sách kết hợp:

| Rule tổng quát | Rule cụ thể | Kết quả theo chính sách deny-overrides |
| --- | --- | --- |
| Allow `report:read` | Không có rule khác | Allow nếu mọi điều kiện đúng |
| Allow `report:read` | Deny báo cáo đang khóa | Deny với báo cáo bị khóa |
| Không có allow | Không có deny | Deny |
| Allow từ nguồn không tin cậy | Không có deny | Deny |
| Policy trả trạng thái lỗi | Không có quyết định hợp lệ | Không thực thi |

Bảng trên minh họa một **mô hình deny-overrides đã được chọn**. Nếu tổ chức dùng policy combination khác, cần viết rõ quy tắc và chứng minh không phá invariant bắt buộc. Không để thứ tự duyệt rule hoặc một giá trị mặc định ngẫu nhiên quyết định quyền.

## 8. Kiểm thử xác thực và ủy quyền xuyên service

### 8.1. Danh tính của workload khác danh tính user

Một service nội bộ có thể được xác thực bằng mTLS hoặc workload token nhưng vẫn **không có quyền** gọi mọi method của service khác. Tương tự, một người dùng có token hợp lệ nhưng không được đọc mọi tài nguyên.

Ma trận tối thiểu:

| Workload caller | User/delegated authority | Hành động | Kết quả |
| --- | --- | --- | --- |
| Caller được phép | User đủ quyền | Đọc đúng tài nguyên | Allow có giới hạn |
| Caller không được phép | User đủ quyền | Đọc tài nguyên | Deny |
| Caller được phép | User không đủ quyền | Đọc tài nguyên | Deny |
| Caller được phép | Thiếu grant cho hành động thay mặt user | Export dữ liệu riêng | Deny |
| Caller hợp lệ | Token audience của service khác | Đọc tài nguyên | Deny |
| Caller hợp lệ | Claim tenant bị sửa trong header | Đọc tenant B | Deny |
| Caller hợp lệ | Policy engine mất kết nối | Xóa dữ liệu | Không thực thi |

**Deny by default không chỉ là xác thực mọi service.** Quyền dùng workload identity và quyền sử dụng tài nguyên thay mặt actor phải được kiểm tra theo hợp đồng phù hợp.

### 8.2. Chặn header spoofing và confused deputy

Một request như:

```http
GET /internal/reports/123 HTTP/1.1
X-User-Id: administrator
X-Tenant-Id: tenant_B
X-Role: report-admin
```

không chứng minh caller có quyền, kể cả khi đi qua mạng riêng. Cần xác minh workload caller, identity assertion/delegation khi áp dụng, và chính sách trên tài nguyên tại service đích.

**Confused deputy** xảy ra khi service có credential quyền cao bị người ít quyền điều khiển để thực hiện hành động mà người đó không được phép. Một test tốt không chỉ thử thông tin sai ở API, mà còn thử gửi request **từ một workload nội bộ ít quyền** để đảm bảo service đích từ chối.

## 9. Kiểm tra deny by default tại database, cache và storage

### 9.1. Database: service chỉ truy vấn đúng scope

Không phải mọi hệ thống đều hỗ trợ row-level security (RLS), nhưng nếu có, nó có thể bổ sung lớp bảo vệ. Dù vậy, phải kiểm tra role kết nối có thể bỏ qua RLS không và context tenant có đáng tin không.

Ví dụ:

```sql
-- Query dành cho actor đã được xác minh.
-- @verified_tenant_id không lấy trực tiếp từ client.
SELECT id, title, owner_id
FROM reports
WHERE tenant_id = @verified_tenant_id
  AND id = @report_id;
```

**Các test quan trọng:**

- User tenant A truy vấn ID của B: không có dòng nào được trả cho actor thiếu quyền.
- Cùng một `report_id` có thể tồn tại ở hai tenant: không trả nhầm bản ghi.
- Tenant ID rỗng/malformed: không biến thành query “mọi tenant”.
- Service account read-only thử ghi/xóa bảng: database thực sự từ chối.
- Worker/backup/migration role có quyền khác: đường sử dụng chúng không được đưa vào API công khai.

Không sử dụng giá trị `tenant = NULL` để ngầm hiểu “không lọc tenant” trong một thao tác riêng tư.

### 9.2. Cache: dữ liệu và quyết định quyền có vòng đời khác nhau

Ví dụ key `report:{reportId}` có thể không đủ vì hai tenant dùng cùng ID cục bộ, hoặc response được lọc khác nhau theo quyền của actor.

Kiểm tra:

1. Cache key hoặc cache partition có phản ánh những thuộc tính cần thiết như tenant, resource và scope không?
2. Quyền có được kiểm trước khi trả bản ghi từ cache không?
3. Khi actor bị thu hồi quyền, cache có thể giữ allow tối đa bao lâu; thời gian ấy có được phê duyệt không?
4. Khi policy engine lỗi, code có vô tình dùng allow cache đã hết hạn không?
5. Sau rollout hoặc rollback, phiên bản mới có diễn giải cache entry của phiên bản cũ sai không?

Deny by default đòi hỏi cache **không trở thành đường bỏ qua PEP**. Có thể cache dữ liệu nền được phân tách và kiểm quyền tại mỗi lần truy cập, thay vì cache response cá nhân hóa dùng chung cho mọi actor.

### 9.3. Object storage và URL tải dữ liệu

Nếu một API kiểm quyền chặt nhưng file export được ghi vào bucket public, **invariant đã bị phá ở storage**.

Test:

- Object mới tạo **không công khai** trừ khi được phê duyệt rõ.
- Workload ít quyền không list/read/delete ngoài bucket/prefix được cấp.
- Người dùng A không tải được file của B dù biết object ID hoặc chia sẻ URL.
- URL ký có scope và thời hạn phù hợp; sau khi hết hạn phải bị từ chối.
- Quy tắc giữ quyền sau khi user bị thu hồi hoặc file bị xóa phải phù hợp chính sách.
- Không có một endpoint tải trực tiếp nào bypass kiểm tra quyền ở lớp đã chọn.

## 10. Kiểm tra mặc định từ chối trên mạng và hạ tầng

### 10.1. Network policy

Một service chỉ cần kết nối đến database và một API nội bộ không nên có egress tự do tới mọi đích. Kiến trúc có thể dùng ingress/egress allowlist, phân đoạn mạng và identity-based controls.

| Trường hợp | Mong đợi | Điểm test |
| --- | --- | --- |
| Workload hợp lệ → service đích được duyệt | Cho phép theo quy tắc mạng và quyền API | Kết nối được nhưng vẫn phải qua authz ứng dụng |
| Workload lạ → database | Bị chặn nếu không nằm trong danh sách cho phép | Thử bằng workload identity không hợp lệ |
| Service → endpoint Internet không được duyệt | Bị chặn theo policy egress | Thử trong môi trường kiểm soát, kiểm log deny |
| Pod/service mới chưa gắn policy | Không được mặc nhiên mở kết nối nhạy cảm | Kiểm thử template triển khai và namespace defaults |
| Debug/admin port mới | Không public ngoài chủ thể được phép | Quét route/port từ boundary phù hợp |

Lưu ý: policy mạng không thay thế authentication/authorization. Được **kết nối** tới Billing Service không đồng nghĩa được **hoàn tiền**. Chỉ dựa vào IP/subnet để suy role nghiệp vụ là nguy hiểm.

### 10.2. Cloud IAM và service account

Kiểm chứng với danh tính thật của workload:

- Service chỉ đọc object đã được cấp có thể **không** xóa object hay thay bucket policy.
- Worker chỉ consume queue của mình không thể publish vào queue tài chính.
- Một service staging không dùng được quyền production.
- Service không thể impersonate account quyền cao nếu không có ủy quyền rõ.
- Tài nguyên mới không tự có public ACL hay wildcard permission do template kế thừa.
- Cấu hình policy chồng lấn có thể tạo effective allow không dự kiến; cần đánh giá **quyền hiệu lực**, không chỉ một file cấu hình.

Mỗi hệ sinh thái IAM có quy tắc kết hợp và ngoại lệ khác nhau. Bài học này không thay thế tài liệu chính thức của provider; review cần kiểm tra semantics của nền tảng và bằng chứng test thực tế.

### 10.3. Không để liveness/monitoring trở thành cửa hậu

Endpoint `/health` có thể trả thông tin tối thiểu để giám sát, nhưng không nên cho phép chạy truy vấn quản trị hoặc hiển thị secret. Endpoint `/metrics`, `/debug` hoặc console quản lý có thể tiết lộ topology, identity và trạng thái nội bộ nên cần giới hạn truy cập theo nguy cơ.

Nếu thiết kế có route “bypass authentication khi service bị lỗi” để thuận tiện khắc phục, reviewer phải yêu cầu kiểm soát khẩn cấp có hạn, chủ thể phê duyệt, audit và cách thu hồi. Đường bypass vĩnh viễn không phù hợp với deny by default.

## 11. Queue, worker và công việc bất đồng bộ

### 11.1. Message không phải giấy phép

Trong kiến trúc event-driven, message có thể chứa `actor_id`, `tenant_id`, `role` hoặc `approved=true`. Các trường này có thể bị giả mạo bởi producer bị chiếm hoặc do lỗi tích hợp. Worker phải có nguồn thẩm quyền cho quyết định thực thi.

Một mẫu được dùng nhiều:

1. API xác thực actor và kiểm quyền tạo job.
2. Ghi job record trong kho được bảo vệ, có actor, tenant, scope, thời hạn và trạng thái đã được kiểm chứng.
3. Message chỉ mang `job_id`/tham chiếu; broker giới hạn producer/consumer.
4. Worker xác thực workload và kiểm job record, áp dụng mô hình ủy quyền lúc thực thi phù hợp.
5. Nếu thiếu grant, job bị hủy, hết hạn hoặc không có quyết định quyền hợp lệ, **không chạy**.
6. Retry phải bảo toàn scope; không tạo thêm quyền hoặc side effect nhạy cảm ngoài phạm vi.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API
    participant P as Policy
    participant J as Trusted Job Store
    participant Q as Queue
    participant W as Worker
    U->>A: Yêu cầu export
    A->>P: Kiểm actor/action/resource/tenant
    alt Allow hợp lệ
        A->>J: Tạo job có scope và expiry
        A->>Q: job_id
        Q->>W: job_id
        W->>J: Đọc job, kiểm trạng thái
        W->>P: Kiểm quyền thực thi khi cần
        alt Allow hợp lệ
            W->>W: Truy vấn/xuất trong scope
        else Deny/Unknown
            W->>W: Không tạo file nhạy cảm
        end
    else Deny/Unknown
        A->>U: Không tạo job
    end
```

### 11.2. Test âm tính cho worker

| Tình huống | Mong đợi |
| --- | --- |
| Message không có `job_id` hoặc job không tồn tại | Không thực thi |
| Producer không có quyền gửi | Broker từ chối hoặc worker không chấp nhận |
| Job thuộc tenant khác | Worker không truy cập dữ liệu ngoài scope |
| `role`/`tenant_id` trong message bị sửa | Không thay đổi quyết định từ nguồn đáng tin |
| Job đã hoàn tất, bị hủy hoặc hết hạn | Không chạy lại ngoài chính sách |
| Quyền actor bị thu hồi trước thời điểm xử lý | Từ chối hoặc xử lý theo delegated grant có hạn đã được phê duyệt |
| Policy timeout | Không tạo file và không đánh dấu job thành công |
| Message bị giao lại | Idempotency bảo vệ side effect và giới hạn số lần chạy |

**Không có yêu cầu chung rằng mọi job phải re-authorize ở mọi thời điểm.** Có thể dùng ủy quyền snapshot có hạn hoặc grant được phát bởi nguồn đáng tin tùy nghiệp vụ. Nhưng cách nào cũng phải có thời hạn, scope và tính hợp lệ rõ ràng, không mặc định “đã vào queue nghĩa là được phép mãi”.

## 12. Fault injection: kiểm tra deny khi dependency lỗi

Deny by default phải đứng vững khi thế giới không vận hành lý tưởng. Chỉ test với PDP luôn trả lời và database luôn sẵn sàng sẽ bỏ qua nhiều đường fail-open.

### 12.1. Các lỗi cần mô phỏng

| Thành phần lỗi | Rủi ro | Kết quả mong đợi cho thao tác nhạy cảm |
| --- | --- | --- |
| Authentication service timeout | Hệ thống dùng user ID từ header chưa xác minh | Không thực thi nếu thiếu identity hợp lệ |
| Token verification trả error | Code bắt exception rồi dùng anonymous admin | Không thực thi |
| PDP timeout | Middleware mặc định `allowed=true` | Không thực thi |
| Policy trả response malformed | Parse lỗi và chọn allow fallback | Không thực thi |
| Cache policy hết hạn | Lấy stale allow để giữ uptime | Deny hoặc đánh giá lại theo mô hình được duyệt |
| DB mất kết nối giữa check và write | Job retry bỏ qua authorization | Không hoàn tất side effect ngoài scope |
| Broker retry message cũ | Quyền/tenant thay đổi nhưng worker tin payload | Kiểm job/grant và scope trước hành động |
| Secret manager không cấp credential | Dùng hardcoded admin secret “dự phòng” | Không mở rộng quyền |
| Object storage lỗi | Gửi file sang bucket/public khác để “cứ chạy” | Không dùng đường dự phòng chưa được duyệt |
| Audit bắt buộc không ghi được | Thao tác đặc quyền vẫn thành công mất bằng chứng | Hành vi theo chính sách an toàn đã phê duyệt; có thể dừng/chờ |

Có thể phân biệt 403 (được xác minh là không có quyền) và 503 (không thể xác minh vì dependency lỗi), nhưng **cả hai không được tạo ra side effect nhạy cảm**. Trả thông báo công khai vừa đủ, tránh tiết lộ chính sách nội bộ, resource tồn tại, thông tin tenant hoặc secret.

### 12.2. Test bằng lỗi thật và mock đúng phạm vi

- **Unit test** kiểm tra ánh xạ `DENY`/`NO_MATCH`/`ERROR` thành không thực thi.
- **Integration test** kiểm tra middleware với PDP, identity và database tương ứng.
- **Fault injection** tạo timeout hoặc response lỗi ở điểm gọi thực tế.
- **End-to-end test** kiểm tra không có dữ liệu thay đổi/không có file được tạo.
- **Runtime policy test** kiểm tra quyền hạ tầng đang thực sự từ chối bằng credential thử.

Một mock `policy.evaluate() => "DENY"` không đủ chứng minh production sẽ deny khi kết nối PDP đứt và code xử lý exception sai.

## 13. Kiểm thử tính chất: phủ các tổ hợp không được cấp quyền

### 13.1. Property-based testing

Thay vì chỉ viết 5 request cố định, phát biểu tính chất:

> Thay bất kỳ thuộc tính **không đáng tin** nào do client cung cấp, trong khi giữ nguyên principal đã xác minh và tài nguyên ngoài quyền, không được biến kết quả từ chối thành truy cập hợp lệ.

Pseudocode:

```typescript
for (const inputTenant of generatedTenantIds) {
  for (const inputRole of ["viewer", "admin", "", "owner"]) {
    const result = await reportApi.read({
      verifiedToken: tokenForTenantAUser,
      reportId: privateReportOwnedByTenantB,
      headers: {
        "x-tenant-id": inputTenant,
        "x-role": inputRole,
        "baggage": "approved=true"
      }
    });

    assert([403, 404].includes(result.status));
    assert(!responseContainsTenantBData(result));
    assert(!databaseAuditShowsUnauthorizedRead(result.requestId));
  }
}
```

Mã 403 hay 404 phụ thuộc chính sách che sự tồn tại của tài nguyên. Test phải xem cả body, header, cache, object storage và hậu quả phụ phù hợp, không chỉ status code.

### 13.2. Metamorphic testing

Một quan hệ hữu ích:

- Nếu actor bị **thu hồi** một quyền và các yếu tố khác giữ nguyên, tập hành động được phép **không được tăng** do việc thu hồi.
- Nếu thêm một rule **deny** trong mô hình deny-overrides, tập hành động được phép **không được tăng**.
- Nếu thay một token hợp lệ bằng token sai audience hoặc hết hạn, truy cập riêng tư **không được được phép**.
- Nếu bổ sung đường xử lý mới cho cùng nghiệp vụ, tất cả truy cập trái quyền vẫn phải bị từ chối.
- Nếu cấp quyền đọc một report cụ thể, không được tự mở quyền đọc mọi report hoặc mọi tenant.

Không áp dụng máy móc quan hệ đơn điệu cho policy có các điều kiện nghiệp vụ thay đổi đồng thời. Khi sinh test, hãy cố định các thuộc tính liên quan và phát biểu giả định cho từng trường hợp.

### 13.3. Mutation testing và kiểm thử cấu hình

Một cách đánh giá bộ test là **cố ý tạo sai lệch trong môi trường thử**:

- Xóa điều kiện tenant ở query.
- Chuyển `decision !== "ALLOW"` thành chỉ `decision === "DENY"`.
- Bỏ middleware ở một route.
- Thay policy response khi timeout bằng `ALLOW`.
- Bỏ scope khỏi cache key.
- Mở quyền đọc bucket công khai.
- Cho worker tin `tenant_id` trong message thay vì job store.

Nếu bộ test không phát hiện những sai lệch đó, độ bao phủ **security invariant** chưa đủ. Mutation phải thực hiện trong môi trường cô lập, không đưa cấu hình phá an toàn vào production hoặc artifact phát hành.

## 14. Tính đầy đủ: kiểm tra đường bypass và coverage

### 14.1. Coverage không chỉ là tỷ lệ dòng code

Một bài test đạt 100% branch trong hàm authorization vẫn có thể bỏ sót đường khác không gọi hàm đó. Cần lập **inventory của mọi protected action** và liên kết với PEP, decision và test.

Ví dụ:

| Protected action | Entry point | PEP chính | Test âm tính |
| --- | --- | --- | --- |
| Đọc report | `GET /reports/{id}` | Report Service | Token sai, tenant B, thiếu role |
| Export report | `POST /reports/{id}/export` | API + Worker | Job giả, grant hết hạn, policy timeout |
| Xóa report | `DELETE /reports/{id}` | Report Service | No match, role thiếu, audit lỗi |
| Tải file export | Download API/storage | Download service/storage ACL | URL quá hạn, actor khác, file tenant B |
| Đổi quyền report | Admin UI/API | Authorization service | Caller ít quyền, token sai audience |
| Đọc qua analytics | Reporting job | Job policy/data layer | Chéo tenant và trường dữ liệu vượt quyền |

**Câu hỏi review:** Nếu ngày mai thêm endpoint `/bulk-export`, điều gì khiến nó **mặc định bị từ chối** cho đến khi có chính sách và test?

Có thể dùng đăng ký route bắt buộc khai báo policy, policy-as-code lint, kiểm thử API schema và kiểm tra resource/IAM diff trong CI. Tuy nhiên không một công cụ nào tự bảo đảm mọi đường runtime đã được liệt kê; cần review kiến trúc khi data flow thay đổi.

### 14.2. Bao phủ cả side effect

Khi kiểm tra deny, xác nhận không tồn tại:

- Bản ghi database đã đổi.
- Message đã được publish và worker thực thi.
- File/object đã được tạo hoặc URL đã được cấp.
- Email hoặc webhook đã được gửi.
- Quyền hoặc secret đã được cấp.
- Dữ liệu đã đi vào cache, log hoặc analytics ngoài phạm vi cho phép.

Tùy thiết kế, một request bị từ chối có thể ghi **audit của lần từ chối** hoặc tăng counter; đó là side effect vận hành có chủ ý. “No protected side effect” không có nghĩa **không ghi bất kỳ dấu vết nào**, mà không tạo hành động nghiệp vụ nhạy cảm trái quyền.

## 15. Rollout, cấu hình mặc định và chính sách phiên bản hỗn hợp

### 15.1. Khi thêm feature mới

Một feature flag có thể điều khiển giao diện hoặc routing, nhưng không phải chứng cứ phân quyền. Caller vẫn có thể gọi endpoint trực tiếp hoặc sửa flag ở client.

Yêu cầu:

- Nhánh code mới có PEP và policy hợp lệ trước khi mở traffic.
- Route mới **deny khi chưa được cấu hình**, không trở thành public qua fallback.
- Mọi tài nguyên tạo mới có ACL/private setting đúng mặc định.
- Các service cũ và mới trong thời gian canary vẫn đáp ứng invariant.
- Có cách kiểm tra hiệu lực khi roll back feature, code hoặc policy.

### 15.2. Trạng thái quá độ có thể fail-open

Ví dụ policy v5 thêm quy tắc deny cho export nhạy cảm nhưng một số worker cũ dùng policy v4:

- Cần xác định phiên bản tối thiểu mà thao tác được phép sử dụng.
- Token/cache chính sách cũ có thể cần được vô hiệu hoặc giới hạn.
- Queue có message được tạo trước thay đổi: phải áp dụng quy tắc quyền đã xác định, không tự cho chạy.
- Rollback code không được phục hồi bypass đã được khắc phục.
- Có thể cần **roll forward** hoặc tắt chức năng nhạy cảm nếu không tồn tại bản cũ giữ invariant.

Trong thời gian triển khai, **chỉ một đường bypass còn hoạt động cũng đủ làm thuộc tính toàn hệ thống không đúng**.

### 15.3. Canary guardrails

Canary nên theo dõi:

- Request bị từ chối/được phép theo action, policy version và service.
- Những thao tác được allow khi PDP không có phản hồi hợp lệ (mục tiêu với thao tác nhạy cảm: không xảy ra).
- Bất thường về truy cập chéo tenant, export vượt phạm vi hoặc kết nối storage/public.
- Lỗi token audience/issuer, policy no match và route mới.
- Audit event thiếu actor/workload hoặc những thay đổi ACL không mong đợi.

**Không xem “tỷ lệ 200 cao” hoặc “không có 5xx” là bằng chứng deny by default.** Một hệ thống fail-open thường trông rất “khỏe” theo chỉ số khả dụng nhưng vi phạm bảo mật.

## 16. Observability và hồ sơ bằng chứng cho verification

### 16.1. Audit đúng nghĩa, không lộ dữ liệu

Một sự kiện quyết định phân quyền có thể ghi:

```json
{
  "event": "report.export.authorization",
  "time": "2026-12-03T08:30:00Z",
  "request_ref": "req_opaque_22",
  "actor_ref": "user_opaque_5",
  "workload": "report-api",
  "tenant_ref": "tenant_opaque_2",
  "action": "report:export",
  "resource_ref": "report_opaque_14",
  "policy_version": "v7",
  "decision": "deny",
  "reason_code": "NO_APPLICABLE_ALLOW",
  "outcome": "job_not_created"
}
```

Đây là dữ liệu minh họa. Mỗi thuộc tính identity phải xuất phát từ nguồn đã xác minh hoặc được gắn nhãn rõ là input chưa tin cậy. Không ghi token, password, cookie, raw request body hoặc nội dung report vào telemetry chỉ để điều tra.

**Decision** và **outcome** khác nhau: policy trả deny nhưng job vẫn được tạo là bằng chứng của một lỗi enforcement. Vì vậy cần quan sát ở cả **PEP và nơi thực thi side effect**, trong giới hạn dữ liệu tối thiểu.

### 16.2. Bộ hồ sơ evidence cho một invariant

| Thành phần | Cần lưu |
| --- | --- |
| Invariant | Phát biểu, phạm vi, ngoại lệ được duyệt, owner |
| Entry points | Tất cả endpoint/job/route đến tài nguyên bảo vệ |
| Policy | Rule, combination semantics, default, policy version |
| Enforcement | PEP, IAM/storage/database controls và thông tin triển khai |
| Test cases | Happy path, missing allow, explicit deny, invalid identity, cross-tenant, timeout |
| Kết quả test | Phiên bản code/policy, môi trường, thời gian, pass/fail và bằng chứng side effect |
| Fault injection | Dependency bị tác động, thời lượng, kết quả khi lỗi, cách khôi phục |
| Runtime | Metric/audit về deny, no match, lỗi policy, route/permission drift |
| Quyết định còn lại | Risk owner, giới hạn hiệu lực, thời hạn và điều kiện xem lại |

Bằng chứng nên có thể truy nguyên đến code commit, artifact hoặc cấu hình thực tế trong quy trình của tổ chức. **Một checkbox “PASS” không liên kết tới kết quả test hoặc policy không phải bằng chứng đủ.**

### 16.3. Tránh tạo side channel khi deny

Deny by default còn liên quan đến việc **không tiết lộ thêm thông tin trong phản hồi bị từ chối**. Cân nhắc:

- Không nói “report của tenant B tồn tại nhưng bạn không có quyền” nếu chính sách cần che sự tồn tại.
- Không trả chi tiết policy, stack trace, token, SQL hay tên bảng.
- Không để cache/CDN lộ content của actor khác dù status code là 403.
- Với trường hợp nhạy cảm, kiểm tra các khác biệt về body, header, redirect và timing có thể làm lộ sự tồn tại tài nguyên; không giả định mọi khác biệt thời gian đều dễ khai thác, mà đánh giá theo threat model.

Một API trả 404 cho cả “không tồn tại” và “không có quyền” có thể giảm thông tin lộ, nhưng vẫn cần bảo đảm side effect và dữ liệu bị bảo vệ thực sự không được thực hiện/trả về.

## 17. Tình huống thực hành: report export fail-open qua cache và queue

### 17.1. Bối cảnh

Nền tảng học tập nhiều tenant có chức năng xuất tiến độ học tập cho quản trị viên được phân quyền. Ban đầu hệ thống dùng API đồng bộ và kiểm `permission:progress:export`.

Để giảm độ trễ, nhóm phát triển đề xuất:

1. Gateway xác thực JWT và truyền `X-User-Id`, `X-Tenant-Id`, `X-Role` xuống API.
2. API kiểm quyền theo một policy engine qua mạng. Nếu timeout, API dùng kết quả `allow` gần nhất trong cache; nếu không có cache, dùng `allowed=true` cho “trải nghiệm người dùng”.
3. Khi policy trả `DENY`, controller trả 403, nhưng đã tạo job ở queue trước đó.
4. Worker đọc `tenant_id` từ message và dùng database account có quyền xem mọi tenant.
5. File export được ghi vào bucket dùng chung, URL tải có thời hạn dài và không kiểm quyền lại.
6. Nhánh mới được bật bằng feature flag; nhánh cũ vẫn mở qua endpoint legacy.
7. Bộ test hiện có chỉ kiểm user admin xuất file của chính tenant mình.

### 17.2. Nhiệm vụ

1. Xác định ít nhất **năm vị trí** có thể phá deny by default.
2. Viết **ba bất biến** có thể kiểm chứng cho API, worker và link tải.
3. Thiết kế bảng quyết định gồm thiếu quyền, no match, policy timeout, cache stale, message giả và sai tenant.
4. Đề xuất cách sắp xếp bước kiểm tra quyền và tạo job để không có side effect trái phép.
5. Chọn hai lớp phòng vệ bổ sung để giảm hậu quả nếu một kiểm soát lỗi.
6. Đề xuất điều kiện dừng rollout và phương án phục hồi không mở lại đường legacy thiếu kiểm soát.

### 17.3. Hướng giải quyết

**Vị trí rủi ro:** header danh tính tự khai; fallback `allowed=true`; cache allow không hạn; tạo job trước kiểm quyền; worker tin message; DB account rộng; object URL tải không kiểm người dùng; endpoint legacy còn hoạt động.

**Bất biến ví dụ:**

- Không tạo job export nếu không có một quyết định cho phép hợp lệ về actor, action, resource và tenant.
- Worker không xuất dữ liệu ngoài job/grant đã phê duyệt; khi thiếu grant, hết hạn hoặc PDP lỗi thì không tạo file.
- Người tải không đọc được file của tenant khác hoặc file đã hết hạn quyền theo chính sách.

**Thay đổi kiến trúc:**

1. Xác thực nguồn ngữ cảnh ở gateway/service và xác minh actor/tenant trên tài nguyên.
2. API đánh giá quyền **trước** khi tạo side effect; tạo job record có scope đã được duyệt trong kho đáng tin.
3. Worker xác thực nguồn message, đọc job record, áp dụng policy khi thực thi theo mô hình đã chốt và truy vấn database đúng tenant/scope.
4. Scope credential worker và object storage hẹp; URL tải ngắn hạn hoặc dùng download API kiểm quyền.
5. Khi PDP timeout, trả lỗi tạm thời hoặc chuyển tác vụ sang trạng thái chờ **không tạo export**; không dùng allow fallback vô hạn.
6. Ngừng hoặc bảo vệ endpoint legacy để không còn đường bypass.

**Test bắt buộc:** user không có role, actor A yêu cầu dữ liệu tenant B, token sai audience, thiếu policy, policy timeout, cache stale, producer giả, job đã hủy, worker retry và URL tải sai quyền/hết hạn. Với mỗi test, kiểm cả response, DB, queue, storage và audit.

**Quyết định review:** thiết kế ban đầu chưa đáp ứng deny by default vì ít nhất hai đường có thể **thực thi** khi thiếu allow hợp lệ. Trạng thái phù hợp là **Needs revision** trước khi bật production. Chỉ cho phép rollout sau khi kiểm soát được triển khai và negative/fault tests xác nhận không còn side effect trái quyền.

## 18. Checklist kiểm chứng deny by default trước triển khai

- [ ] Đã xác định các thao tác riêng tư/nhạy cảm, tài sản, actor, tenant và ranh giới tin cậy.
- [ ] Có quy tắc rõ cho `ALLOW`, `DENY`, `NO_MATCH`, `INDETERMINATE`, `EXPIRED` và input lỗi.
- [ ] Thiếu allow hoặc policy phù hợp **không** biến thành quyền; các tài nguyên public có khai báo riêng.
- [ ] Từng endpoint/route mới mặc định được bảo vệ, không trở thành public vì thiếu annotation/config.
- [ ] Mọi đường tới hành động nhạy cảm đều có PEP: API, gRPC, GraphQL, queue, batch, cache, storage và admin.
- [ ] Authorization kiểm actor, workload, action, resource, tenant và điều kiện cần thiết bằng nguồn đáng tin.
- [ ] Không dùng header hoặc message metadata chưa xác minh như `X-Role` hay `tenant_id` để cấp quyền.
- [ ] Response bị deny không chứa dữ liệu bị bảo vệ, không tạo job/file/email/thay đổi DB trái phép.
- [ ] Database/query, cache key, storage ACL và network policy có giới hạn theo phạm vi được phép.
- [ ] Workload và service account không có quyền ngoài nhiệm vụ; thử hành động cấm bằng credential thật trong môi trường kiểm soát.
- [ ] Chính sách kết hợp rule và ưu tiên explicit deny đã được xác định và kiểm thử theo semantics của hệ thống.
- [ ] Có test cho thiếu token, sai issuer/audience, role không đủ, action chưa khai báo, sai tenant và resource không tồn tại.
- [ ] Có fault injection cho PDP timeout, malformed policy, identity service lỗi, cache stale và broker retry.
- [ ] Quyền bị thu hồi, job hết hạn, message replay và policy version thay đổi không làm xuất hiện allow ngoài thiết kế.
- [ ] Có coverage theo **đường thực thi và side effect**, không chỉ theo dòng code hoặc status HTTP.
- [ ] Có kiểm chứng trạng thái mixed-version, feature flag, canary, rollback và endpoint legacy.
- [ ] Audit phân biệt quyết định quyền với kết quả thực thi; không log secret hoặc dữ liệu nhạy cảm thừa.
- [ ] Bằng chứng test gắn với code/policy/config version, môi trường, owner và điều kiện phát hành.
- [ ] Nếu một invariant trọng yếu chưa được chứng minh, rollout không tự động tiếp tục chỉ vì functional test đạt.

## 19. Kết luận

**Kiểm tra deny by default** là chứng minh rằng **hệ thống chỉ thực hiện hành động được bảo vệ khi có quyền hợp lệ**, còn thiếu rule, sai identity, thiếu scope, dependency lỗi hoặc trạng thái quá hạn **không tạo ra quyền ngầm định**. Kiểm chứng phải bao phủ cả **quyết định policy** lẫn **hành vi thực thi**, bao gồm truy vấn dữ liệu, job, cache, file xuất, quyền hạ tầng và đường triển khai cũ.

Trong *Secure Design Principles*, cách tiếp cận bền vững là bắt đầu từ security invariant và trust boundary, tạo ma trận test âm tính theo actor–action–resource–tenant–trạng thái lỗi, kiểm tra side effect bằng những danh tính thực sự có quyền giới hạn, rồi lưu bằng chứng triển khai và giám sát drift. Khi thực hiện đúng, deny by default trở thành **thuộc tính có thể xác minh của kiến trúc**, thay vì một giả định dễ mất khi hệ thống thay đổi.

