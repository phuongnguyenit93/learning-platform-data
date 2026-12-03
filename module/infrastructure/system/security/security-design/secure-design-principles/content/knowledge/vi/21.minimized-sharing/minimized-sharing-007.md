# Shared mutable state và rủi ro

Một hệ thống SaaS có hai khách hàng, tenant A và tenant B. Dịch vụ báo cáo muốn giảm số lần truy vấn nên dùng biến `currentTenantId` ở phạm vi module, đặt giá trị mỗi khi request bắt đầu:

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
let currentTenantId: string;

async function handleReport(req: Request) {
  currentTenantId = req.user.tenantId;
  const report = await loadReport(req.params.reportId);
  return renderReport(report, currentTenantId);
}
```

Request của tenant A bắt đầu, gán `currentTenantId = A` rồi tạm dừng tại `await`. Trong lúc đó request của tenant B gán `currentTenantId = B`. Khi request A tiếp tục, nó có thể sử dụng B làm tenant context. Nếu biến này điều khiển truy vấn, cache, audit hoặc phát hành link tải, **dữ liệu của các tenant có thể bị trộn chỉ do cách chia sẻ trạng thái**.

Không cần kẻ tấn công biết private key, phá mật mã hay truy cập database trực tiếp. Một API hợp lệ có thể tạo rò rỉ dữ liệu khi hai tác vụ xen kẽ nhau. Đây là một trong những lý do nguyên tắc **Minimized sharing (giảm chia sẻ)** quan trọng trong thiết kế bảo mật.

Bài **“Shared mutable state và rủi ro”** giải thích cách **trạng thái dùng chung có thể thay đổi** tạo ra race condition, nhầm danh tính, lộ dữ liệu, vượt quyền, phá bất biến và làm lan rộng lỗi; đồng thời trình bày phương pháp giảm trạng thái chia sẻ bằng **ownership rõ, dữ liệu bất biến, cô lập theo phạm vi, transaction, kiểm soát đồng thời và quyền tối thiểu**.

Nội dung thuộc học phần *Secure Design Principles*: vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**; xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

> **Câu hỏi trung tâm:** Nếu hai request, worker, tenant hoặc mức quyền khác nhau có thể đọc và thay cùng một trạng thái, điều gì ngăn một bên làm thay đổi **dữ liệu, quyền hoặc tác dụng phụ** mà bên kia dựa vào?

## 1. Shared mutable state là gì?

**State (trạng thái)** là thông tin hệ thống lưu giữ giữa các bước tính toán hoặc giao tiếp: biến trong bộ nhớ, object, cache, session, bản ghi database, message trạng thái, cấu hình chạy, token, counters hay dữ liệu trong một service.

**Mutable (có thể thay đổi)** nghĩa là nội dung/giá trị trạng thái có thể được cập nhật sau khi được tạo.

**Shared (dùng chung)** nghĩa là nhiều chủ thể hoặc luồng thực thi có thể tiếp cận cùng một trạng thái, trực tiếp hay gián tiếp.

Ví dụ về shared mutable state:

- Biến global `currentUser`, `currentTenant`, `lastAuthorizationResult`.
- Singleton service giữ `currentAccountId` hoặc `activeAccessToken`.
- Một object cấu hình được sửa tại runtime và dùng cho mọi request.
- Cache kết quả truy vấn chung giữa nhiều tenant và role.
- Session store hoặc authentication context được chia sẻ sai phạm vi.
- Bản ghi số dư, tồn kho, hạn mức hoặc trạng thái phê duyệt.
- Queue/job state, bộ đếm retry, trạng thái lock hoặc lease.
- File tạm cùng tên, thư mục upload chung hoặc object storage chung quyền.
- Quyền IAM, policy, feature flag hoặc mapping credential có thể được thay bởi actor khác.
- Connection pool có context tenant/session chưa được làm sạch.

Không phải mọi dữ liệu dùng chung đều nguy hiểm. **Immutable configuration**, mã nguồn thư viện thuần và bản schema chỉ đọc thường ít rủi ro hơn một object chứa token hoặc quyết định quyền đang bị nhiều caller sửa.

### Ba điều kiện làm nguy cơ tăng mạnh

Một trạng thái đáng ưu tiên đánh giá khi đồng thời có:

1. **Nhiều bên truy cập:** request, tenant, worker, process hoặc role khác nhau.
2. **Một bên có thể sửa:** trực tiếp, thông qua API, job, cache hoặc control plane.
3. **Bên khác tin giá trị đó để quyết định hành động:** ai được truy cập, trạng thái được chuyển, dữ liệu nào được trả hoặc lệnh nào được gửi.

Càng có chênh lệch **mức tin cậy/đặc quyền** giữa những người dùng chung trạng thái, rủi ro càng lớn.

## 2. Vì sao đây là vấn đề bảo mật, không chỉ thread safety?

Lỗi thread safety thường được mô tả như kết quả tính toán sai. Trong hệ thống nhiều tenant, trạng thái chia sẻ sai có thể trở thành:

| Thuộc tính bảo mật | Tình huống |
| --- | --- |
| **Confidentiality** – bí mật | Cache hoặc tenant context bị ghi đè làm user A đọc nội dung B |
| **Integrity** – toàn vẹn | Hai request ghi đè approval, số dư, ACL hoặc version |
| **Availability** – sẵn sàng | Một tenant thay cấu hình dùng chung hoặc tạo job quá tải tài nguyên |
| **Authorization** – phân quyền | Cờ `isAdmin`, role hay policy decision được lưu/chuyển nhầm request |
| **Accountability** – truy vết | Global `currentUser` đổi giữa request và audit ghi sai actor |
| **Isolation** – cô lập | Credential/token hoặc file tạm bị dùng lại giữa tenant/môi trường |

Lỗi concurrency và lỗi authorization thường **khuếch đại lẫn nhau**:

- Authorization có thể đúng ở lúc kiểm tra nhưng sai ở lúc sử dụng vì state đổi.
- Một bộ nhớ đệm thiếu key theo tenant có thể trả kết quả hợp lệ của tenant khác.
- Một worker có quyền cao có thể tin message hoặc job state đã bị bên ít quyền sửa.
- Một file export đã tạo đúng scope nhưng link kết quả bị cập nhật để trỏ sang file khác.

**Dữ liệu dùng chung không nhất thiết nằm ở bộ nhớ tiến trình.** Database, Redis, queue, cloud IAM và object storage là shared mutable state ở quy mô hệ thống phân tán.

## 3. Phân biệt minimized sharing với những nguyên tắc liên quan

| Nguyên tắc | Câu hỏi trọng tâm | Vai trò trong ví dụ nhiều tenant |
| --- | --- | --- |
| **Minimized sharing** | Có trạng thái hoặc tài nguyên dùng chung nào không thực sự cần không? | Không dùng global `currentTenantId`, không cache nhầm phạm vi |
| **Least common mechanism** | Cơ chế dùng chung có nối các mức tin cậy/đặc quyền vốn cần độc lập không? | Không cho user và admin worker dùng chung trạng thái/credential rộng |
| **Least privilege** | Ai được đọc/sửa trạng thái nào, với action gì? | Worker chỉ sửa job của mình; API không có quyền IAM admin |
| **Compartmentalization** | Bị chiếm một vùng có lan sang vùng khác không? | Tách cache/secret/data boundary theo tenant hoặc class quyền |
| **Complete mediation** | Mỗi lần dùng tài nguyên có kiểm tra quyền phù hợp không? | Không dùng kết quả cache “ALLOW” cho object khác |
| **Encapsulation** | Ai sở hữu việc thay đổi trạng thái và giữ bất biến? | Chỉ `reserveInventory` được thay tồn kho theo contract |
| **Fail securely** | Khi trạng thái sai hoặc không rõ, hệ thống làm gì? | Không suy ra `isAuthorized=true` hoặc thanh toán thành công |
| **Defense in depth** | Có lớp độc lập nào chặn khi application sai không? | DB constraints, IAM, tenant scoping, storage policies |

Minimized sharing **không phải yêu cầu cấm tất cả tài nguyên chung**. Nhiều hệ thống cần một cơ sở dữ liệu, broker hoặc cache chung vì quy mô và chi phí. Thiết kế đúng là **giảm những điểm chia sẻ không cần thiết và bảo vệ những điểm còn phải chia sẻ**.

## 4. Bốn loại chia sẻ cần phân tích riêng

### 4.1. Chia sẻ trong một request

Nhiều function trong cùng request truyền cùng object `context`. Nếu một function sửa `context.isAdmin` hoặc `context.tenantId`, những function sau có thể bị ảnh hưởng.

**Giảm rủi ro:** immutable context hoặc object chỉ đọc có nguồn xác thực rõ, tách input dự kiến sửa khỏi thông tin danh tính/quyền.

### 4.2. Chia sẻ giữa các request

Global, singleton, pool hoặc cache được tái sử dụng giữa nhiều request. Một request có thể tạo tác dụng lên request khác.

**Giảm rủi ro:** request-scoped context, key cache đủ scope, không lưu principal/token vào singleton state, kiểm thử concurrency.

### 4.3. Chia sẻ giữa worker/process/service

Các instance kết nối chung database, Redis, queue, object storage, coordinator hoặc external provider. In-memory mutex của một process **không đồng bộ các process khác**.

**Giảm rủi ro:** transaction, atomic compare-and-set, unique constraint, idempotency, lease/fencing khi cần, nguồn sự thật có thẩm quyền.

### 4.4. Chia sẻ giữa mức quyền hoặc tenant

Một state có thể được đọc/ghi bởi user thường và admin, hoặc tenant A và B. Đây thường là rủi ro cao hơn vì lỗi trở thành **đường vượt ranh giới quyền**.

**Giảm rủi ro:** role/namespace/identity riêng, phân tách store hoặc dữ liệu, kiểm tra scope trên mỗi operation, giới hạn người sửa policy và tài nguyên chung.

## 5. Race condition: kết quả phụ thuộc thứ tự xen kẽ

**Race condition** xảy ra khi kết quả phụ thuộc vào thứ tự hoặc thời điểm các thao tác có thể chạy xen kẽ, và các thứ tự đó không được kiểm soát phù hợp.

Ví dụ với bộ đếm tồn kho:

```text
Tồn kho ban đầu: 1 sản phẩm

Request A đọc stock = 1
Request B đọc stock = 1
Request A xác định "còn hàng"
Request B xác định "còn hàng"
Request A ghi stock = 0
Request B ghi stock = 0
Cả A và B đều tạo đơn hàng được xác nhận

Kết quả: hai đơn hàng đã nhận nhưng chỉ có một sản phẩm.
```

Cả hai request riêng lẻ đều có thể vượt qua kiểm tra `stock > 0`. Lỗi nằm ở **đọc–kiểm tra–ghi không nguyên tử**.

### Race condition có thể là lỗ hổng nâng quyền

Một endpoint kiểm tra `canApprove(invoiceId)` rồi cập nhật `status=APPROVED`. Trong khoảng giữa hai bước, số tiền hoặc người được phê duyệt đổi. Bản ghi cuối có thể được duyệt trong trạng thái mà quyết định quyền ban đầu không còn đúng.

Ví dụ khác: một user bị thu hồi quyền ở request A, nhưng request B vẫn dùng role đã cache trước đó để xuất dữ liệu. Đây là vấn đề **freshness và nhất quán của quyết định quyền**.

### Những điều không nên suy ra

- JavaScript chạy trên một event loop **không có nghĩa mọi request được tuần tự hóa**. Các `await` có thể xen kẽ nhiều tác vụ.
- Một mutex trong ứng dụng **không đồng bộ những instance khác**.
- Có transaction **không tự giải quyết** mọi race; cần isolation, constraint và thứ tự thao tác phù hợp.
- Một test đơn luồng pass **không chứng minh** code an toàn khi chạy song song.

## 6. Ví dụ thực tế: request context bị trộn tenant

Một lỗi thường gặp:

```ts
// CỐ TÌNH SAI: global state dùng cho mọi request.
let activeTenant: string | null = null;
let activeUserId: string | null = null;

export async function middleware(req, next) {
  activeTenant = req.verifiedUser.tenantId;
  activeUserId = req.verifiedUser.id;
  return next();
}

export async function getInvoice(invoiceId: string) {
  const invoice = await db.invoice.findById(invoiceId);
  await audit.record({ invoiceId, actor: activeUserId });
  return filterInvoiceByTenant(invoice, activeTenant);
}
```

Nếu request A và B xen kẽ, dữ liệu hoặc audit có thể gắn sai tenant. Việc `verifiedUser` đã được xác thực **không cứu được** code khi kết quả xác thực bị lưu vào nơi dùng chung.

### Thứ tự thực thi nguy hiểm

```mermaid
sequenceDiagram
    participant A as Request tenant A
    participant G as Global mutable context
    participant B as Request tenant B
    participant D as Database
    A->>G: activeTenant = A
    A->>D: await load invoice A1
    B->>G: activeTenant = B
    B->>D: await load invoice B1
    D-->>A: invoice A1
    A->>G: read activeTenant
    G-->>A: B
    Note over A: A tiếp tục với tenant B (sai)
```

Tùy điểm sử dụng, hậu quả có thể là **rò dữ liệu**, **từ chối nhầm**, **audit sai actor**, **cache poisoning** hoặc **authorization sai**.

### Thiết kế tốt hơn: context được truyền tường minh

```ts
type VerifiedActor = Readonly<{
  id: string;
  tenantId: string;
  roles: ReadonlyArray<string>;
}>;

type RequestContext = Readonly<{
  actor: VerifiedActor;
  requestId: string;
}>;

async function getInvoice(
  context: RequestContext,
  invoiceId: string
) {
  const invoice = await invoiceRepository.findWithinTenant({
    invoiceId,
    tenantId: context.actor.tenantId
  });
  if (!invoice) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: context.actor,
    action: "invoice.read",
    resource: invoice
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  await audit.record({
    actorId: context.actor.id,
    tenantId: context.actor.tenantId,
    invoiceId
  });
  return selectAllowedFields(invoice, context.actor);
}
```

**Điều kiện quan trọng:** `RequestContext` phải được tạo từ authentication/tenant membership đã xác minh ở server. Không thể chỉ nhận một object JSON tự khai rồi coi nó là `VerifiedActor`. `Readonly` trong TypeScript giúp giảm sửa nhầm ở compile time nhưng **không đóng băng object tại runtime** và không phải ranh giới bảo mật trước mã độc.

### Có thể dùng request-local storage không?

Một số runtime có cơ chế lưu context theo chuỗi xử lý bất đồng bộ, ví dụ `AsyncLocalStorage` của Node.js. Chúng giúp tránh việc truyền `context` qua nhiều hàm, nhưng:

- Phải khởi tạo scope đúng cho từng request/job.
- Không tái sử dụng cùng một object context mutable giữa request.
- Kiểm thử propagation qua callback, worker, queue và thư viện.
- Không coi request-local storage là chứng cứ xác thực hoặc authorization.
- Không dựa vào đó cho dữ liệu đi sang process, message broker hoặc service khác.

**Truyền context tường minh** thường dễ review hơn ở những đường bảo mật quan trọng. Công cụ request-local là lựa chọn tổ chức code, không thay trust boundary.

## 7. Shared mutable cache: rò dữ liệu dù SQL đúng

Giả sử backend lấy báo cáo theo user và cache kết quả:

```ts
// SAI: key bỏ qua tenant và quyền hiển thị.
const key = "report:" + reportId;

async function getReport(actor, reportId) {
  const cached = await cache.get(key);
  if (cached) return cached;

  const result = await reporting.readForActor(actor, reportId);
  await cache.set(key, result, { ttlSeconds: 600 });
  return result;
}
```

Báo cáo cùng ID có thể có **nội dung khác nhau theo tenant, role, field visibility hoặc thời điểm cấp quyền**. Cache có thể trả bản có trường nhạy cảm được tạo khi admin truy cập trước.

### Vì sao đây là shared mutable state?

- Nhiều principal đọc/ghi cùng key.
- Giá trị phụ thuộc vào người gọi và policy.
- Lần ghi của principal này quyết định nội dung người khác đọc.
- TTL khiến lỗi tiếp tục tồn tại sau request gây ra lỗi.

### Một thiết kế cache có phạm vi

```ts
async function getReport(actor, reportId) {
  const meta = await reports.loadMetadataScoped(reportId, actor);
  if (!meta) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: actor,
    action: "report.read",
    resource: meta
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  // Cache key phải bao gồm các thuộc tính ảnh hưởng dữ liệu trả về.
  const key = makeCacheKey({
    tenantId: meta.tenantId,
    reportId: meta.id,
    projection: decision.allowedProjection,
    dataVersion: meta.version,
    policyVersion: decision.policyVersion
  });

  const cached = await cache.get(key);
  if (cached) return validateCachedProjection(cached, decision);

  const result = await reports.readAllowedProjection(meta, decision);
  await cache.set(key, result, { ttlSeconds: 60 });
  return result;
}
```

**Đây là pseudocode.** Không phải PDP nào cũng trả `allowedProjection` hay `policyVersion`. Thiết kế thực tế cần quyết định cách cache data và authorization riêng hay chung, tính nhất quán khi thu hồi grant, kiểm tra những thuộc tính ảnh hưởng nội dung và TTL.

### Ba chiến lược cô lập cache

| Chiến lược | Điểm mạnh | Rủi ro cần xét |
| --- | --- | --- |
| Cache theo user/tenant/action | Giảm trộn dữ liệu giữa principal | Tốn bộ nhớ; vẫn cần invalidation khi quyền đổi |
| Cache dữ liệu nền có scope, kiểm quyền mỗi lần đọc | Tách dữ liệu khỏi quyết định quyền | Phải bảo vệ output projection theo role |
| Cache store/namespace riêng cho class quyền | Giới hạn blast radius giữa user/admin | Tốn vận hành; nếu IAM/cache key sai vẫn có bypass |

**Cache hit không phải `ALLOW`.** Người đọc phải được cấp quyền hợp lệ theo contract, kể cả khi dữ liệu đã nằm sẵn trong cache. Đối với dữ liệu rất nhạy cảm, có thể không cache response theo user hoặc chỉ cache dữ liệu đã giảm độ nhạy.

### Cache poisoning và negative cache

Một actor có thể gây **cache poisoning** nếu được ghi dữ liệu dưới key mà actor khác tin. Ví dụ job người dùng chèn kết quả admin vào key `dashboard:global`.

Negative caching cũng có vấn đề: cache `not found` của tenant A bằng key chỉ có resource ID, rồi khiến tenant B không thể đọc resource hợp lệ có ID tương tự. Cả **tính bí mật lẫn tính sẵn sàng** đều có thể bị ảnh hưởng.

## 8. Shared configuration và policy flag

Một dạng nguy hiểm khác là trạng thái cấu hình toàn cục có thể bị thay bởi request hoặc job:

```ts
// SAI: một request có thể mở quyền cho request khác.
const securityConfig = { enforceTenantFilter: true };

async function exportReport(req) {
  if (req.body.debug === true) {
    securityConfig.enforceTenantFilter = false;
  }
  return queryReports(securityConfig);
}
```

Nếu một caller có thể tắt `enforceTenantFilter` trong cấu hình dùng chung, mọi request sau đó có thể chạy thiếu tenant scope, kể cả request không có cờ debug.

### Hướng thiết kế

- **Security defaults** là cấu hình chỉ thay đổi qua đường quản trị được cấp quyền, không từ payload user.
- Cờ thử nghiệm hoặc thao tác hỗ trợ có scope theo principal/tenant/action, không là global mutable bypass.
- Không có flag `skipAuthorization`, `ignoreTenant`, `runAsAdmin` cho API bình thường.
- Quản lý version của policy và dữ liệu phân phối policy khi các instance cập nhật không đồng thời.
- Xác định hành vi khi service chưa nhận được policy mới: không tự cấp quyền vì dùng bản fallback quá rộng.
- Audit mọi thay đổi cấu hình ảnh hưởng quyền.

Khi cần rollout feature flag, kiểm soát **ai được thay**, **phạm vi ảnh hưởng**, **hạn dùng** và **nếu flag service lỗi thì hành vi nào an toàn**. Không mặc định mọi feature flag đều là yếu tố bảo mật; nhưng flag có tác động tới policy cần được đánh giá như một bề mặt điều khiển đặc quyền.

## 9. Token, secret và credential không nên là mutable state chung giữa tenant

Một integration service có nhiều account đối tác có thể lưu token hiện tại trong một biến singleton:

```ts
// SAI: token của account sau ghi đè token account trước.
let partnerToken: string;

async function callPartner(accountId, operation) {
  partnerToken = await credentials.getToken(accountId);
  const data = await prepareRequest(operation);
  return http.post("/partner", data, {
    Authorization: "Bearer " + partnerToken
  });
}
```

Khi hai account chạy xen kẽ, request của account A có thể được gửi bằng token B. Hậu quả: truy cập sai account, cập nhật dữ liệu sai tenant hoặc rò credential.

### Cách thiết kế

- Lấy credential từ **mapping đáng tin account/tenant → credential** theo từng thao tác.
- Truyền token trong phạm vi hàm/request, tránh một biến global `partnerToken`.
- Nếu cache token, key cache phải gắn provider, account, audience, scope, environment và vòng đời phù hợp.
- Đồng bộ refresh bằng cơ chế có scope theo key, không dùng một global lock/token khiến các account khác nhau tác động lẫn nhau.
- Mọi outbound call kiểm tra đích, audience, account mapping; response phải liên kết với request.
- Không ghi token vào log, queue hoặc error report.
- Dùng credential có quyền tối thiểu, tách production/staging và tác vụ nhạy cảm.

**Credential cache đúng key không tự thay authorization nghiệp vụ.** Một service có token đối tác hợp lệ vẫn phải kiểm tra caller được phép tạo tác vụ trên object/tenant đó.

## 10. Session và authentication state dùng chung

Session store là shared mutable state nếu nhiều request/thiết bị/worker cùng đọc và thay session hoặc các thuộc tính authorization.

Rủi ro:

- Session user thường bị nâng quyền mà không rotate/đánh dấu trạng thái thích hợp.
- Global `currentUser` hoặc `currentRoles` bị overwrite giữa request.
- Session cache giữ role đã thu hồi nhưng không có TTL/invalidation phù hợp.
- Hai account dùng chung cookie scope quá rộng.
- Một API thực hiện cả user và admin với state authn/authz mơ hồ.
- Một worker dùng lại session/token của người trước do pooling hoặc object reuse.

### Phân biệt principal identity và policy decision

**Identity**: “đây là user_17 của tenant A, xác thực trong phiên X”.

**Authorization**: “ở thời điểm này, user_17 được `invoice.approve` trên hóa đơn I với điều kiện Y”.

Một session đã xác thực không nên chứa **một boolean global `isAuthorized=true`** áp cho mọi resource/action. Đặc biệt, quyền của một principal có thể khác nhau theo object và thay đổi trong thời gian sống phiên.

### Cần xét consistency của revoke

Nếu quyền admin được thu hồi, những thành phần nào còn cache role hoặc giữ token chưa hết hạn? Không có câu trả lời chung “thu hồi ngay lập tức”. Tùy mức nhạy cảm, có thể dùng:

- Token TTL ngắn và scope hẹp.
- Session introspection hoặc revoke list.
- Policy version/epoch.
- Recheck các thao tác đặc quyền ở thời điểm thực thi.
- Thu hồi capability hoặc hạn chế thời hạn signed URL.
- Tách user/admin session khi mô hình đe dọa yêu cầu.

**Không hứa revoke tức thì** khi còn bearer token hoặc URL đã phát và không có cơ chế thu hồi tương ứng.

## 11. Shared mutable database: lost update, write skew và invariant

Database là trạng thái chung cho nhiều request và service. Không phải cứ dùng transaction là mọi bất biến tự đúng.

### 11.1. Lost update

Hai request đọc cùng version V, sửa hai thuộc tính rồi ghi cả object. Request sau có thể ghi đè thay đổi trước.

```text
Đọc invoice version=7, amount=100, description="A"

Request A sửa description="B" từ snapshot version=7
Request B sửa amount=200 từ snapshot version=7

A ghi toàn bộ row: amount=100, description="B"
B ghi toàn bộ row: amount=200, description="A"

Kết quả: thay đổi description của A bị mất.
```

Dùng **field-specific update** hoặc optimistic concurrency nếu phù hợp.

### 11.2. Check-then-act race

Hai request cùng kiểm `quotaRemaining > 0` rồi cùng ghi job mới. Nếu kiểm và trừ quota không nguyên tử, số job có thể vượt giới hạn.

### 11.3. Write skew

Hai transaction đọc một điều kiện trên nhiều hàng, sau đó sửa **những hàng khác nhau**, khiến một invariant toàn cục bị phá dù không cùng ghi một hàng. Ví dụ hệ thống yêu cầu luôn còn ít nhất một approver đang hoạt động; hai admin đồng thời vô hiệu hóa nhau sau khi đều quan sát “còn một người khác”.

Tùy isolation level, optimistic version trên **một hàng riêng lẻ** chưa chắc ngăn write skew. Có thể cần constraint được thiết kế phù hợp, lock phạm vi/invariant, transaction mức serializable hoặc thay đổi mô hình dữ liệu.

### 11.4. Phạm vi authorization có thể thay đổi giữa transaction

Một bản ghi chuyển tenant, một grant bị thu hồi hoặc số tiền được sửa sau approval. Nếu code dùng snapshot cũ để cấp quyền rồi ghi không kiểm tra version, nó có thể vi phạm policy.

**Điều cần bảo vệ là invariant ở lúc commit/side effect**, không chỉ điều kiện lúc handler bắt đầu.

## 12. Optimistic concurrency bằng version và conditional write

Một cách thường dùng để tránh lost update là kiểm tra version hiện tại trong update nguyên tử:

```sql
-- PostgreSQL minh họa. Giá trị tenant đến từ context đáng tin.
UPDATE invoices
SET description = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND version = $3
  AND status = 'DRAFT'
RETURNING id, tenant_id, version;
```

Nếu không có hàng nào được cập nhật, request phải được xử lý như **conflict, không tìm thấy hoặc không có quyền** tùy chính sách, không thử lại bằng câu UPDATE bỏ tenant/version/status.

### Tách authorization và kiểm tra đồng thời

SQL trên không tự kiểm tra actor có `invoice.edit_description` hay không. Use case cần:

1. Xác thực actor từ nguồn đáng tin.
2. Tải metadata, xác minh action/resource và chính sách.
3. Tính thay đổi hợp lệ, chỉ cho phép field được sửa.
4. Thực hiện update có điều kiện đúng tenant/status/version.
5. Nếu điều kiện không còn đúng, không mặc định áp quyết định quyền từ snapshot cũ.

### Khi nào optimistic concurrency phù hợp?

- Tranh chấp sửa cùng object tương đối hiếm.
- Caller có thể xử lý `409 Conflict` hoặc retry toàn bộ use case theo contract.
- Invariant có thể biểu diễn bằng version/condition.

Nếu thao tác có hậu quả lớn hoặc tranh chấp cao, có thể cần transaction với locking mạnh hơn. Việc retry phải **đánh giá lại quyền và trạng thái**; không chỉ lặp raw write.

## 13. Atomic update và constraint cho tài nguyên có hạn

Ví dụ tồn kho: giảm một đơn vị khi còn hàng.

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = $1
  AND available >= 1
RETURNING sku, available;
```

Trong nhiều hệ quản trị cơ sở dữ liệu hỗ trợ UPDATE nguyên tử trên hàng, điều kiện giúp ngăn hai request cùng trừ vượt dưới 0 khi được triển khai đúng. Tuy nhiên, nếu hệ thống còn tạo order, charge payment và phân phối hàng qua các hệ thống khác, cần thêm transaction/trạng thái/correlation để bảo vệ **toàn bộ workflow**.

### Constraint chống trùng

```sql
CREATE TABLE payment_attempts (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  order_id uuid NOT NULL,
  operation_key text NOT NULL,
  request_fingerprint text NOT NULL,
  status text NOT NULL,
  UNIQUE (tenant_id, operation_key)
);
```

Constraint này giúp **một key trong một tenant** không tạo nhiều payment attempt. Nhưng phải ràng buộc key với action/resource/payload và không cho request thứ hai dùng cùng key với payload khác nhận kết quả sai.

### Vì sao DB constraint quan trọng?

Ứng dụng có thể có nhiều replica hoặc gặp crash. Một bảng `Set` hoặc mutex trong memory chỉ có hiệu lực trên một process, nên không đủ để bảo vệ invariant chung của database.

**Hãy thực thi các invariant có thể biểu diễn tại nguồn trạng thái có thẩm quyền**, rồi thêm application policy để giải thích quyền và trạng thái nghiệp vụ.

## 14. Locks: hữu ích nhưng dễ hiểu sai

**Lock** hạn chế các tác vụ đồng thời truy cập phần trạng thái được bảo vệ. Nhưng hiệu lực phụ thuộc **phạm vi và nơi thực thi**.

### In-process mutex

Một `Mutex` trong Node.js process có thể tuần tự hóa code dùng chung mutex trong process đó. Nó **không chặn** request đi vào process khác, pod khác hoặc job ở máy khác.

### Database row lock

Trong một transaction, `SELECT ... FOR UPDATE` có thể khóa những hàng cần sửa để bảo vệ điều kiện ở phạm vi phù hợp. Cần thiết kế thứ tự lock, timeout, deadlock retry và phạm vi transaction.

### Distributed lock

Một Redis lease hoặc distributed lock có thể giúp điều phối worker; nhưng phải xét:

- Lock hết hạn trong lúc worker còn chạy.
- Network partition và pause dài khiến hai worker đều nghĩ mình giữ quyền.
- Client crash mà không release.
- Side effect ở database/storage không kiểm tra ai giữ lock.
- Lock key quá rộng hoặc quá hẹp.

Khi rủi ro yêu cầu, dùng **fencing token** tăng đơn điệu mà hệ thống nhận side effect kiểm tra, hoặc dùng transaction/conditional update ở nguồn dữ liệu đích. Một lock phân tán **không tự bảo đảm tính đúng** nếu tài nguyên nhận lệnh không có cách nhận biết lease cũ.

### Đừng dùng lock làm authorization

Giữ lock không chứng minh user có quyền xem báo cáo hoặc hoàn tiền. Lock giải quyết **thứ tự/tranh chấp**, còn authorization giải quyết **thẩm quyền**. Cả hai đều cần nếu mutation nhạy cảm có concurrency.

## 15. Queue và worker: shared state ở thời điểm khác

Một queue chứa message đến từ nhiều producer và được nhiều consumer xử lý. Khi có retry/replay, cùng job có thể được xử lý nhiều lần.

```mermaid
flowchart LR
    U[User/Producer A] --> API[API: authorize job]
    API --> J[(Trusted Job Store)]
    API --> Q[Queue chứa jobId]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    W1 -->|Atomic claim| J
    W2 -->|Atomic claim| J
    J --> P[Policy + current state / scoped grant]
    P --> D[(DB / Private output)]
```

Worker không nên coi message tự khai là authorization, nhất là khi worker dùng credential có quyền kỹ thuật rộng.

### Job state machine

```text
PENDING → CLAIMED → RUNNING → COMPLETED
              \           \
               \           → RETRYABLE / FAILED
                → EXPIRED / CANCELLED

Mọi transition phải có điều kiện và quyền phù hợp;
worker không tự đổi jobType, tenant hoặc scope.
```

### Atomic claim minh họa

```sql
-- Ví dụ đơn giản cho job chưa có lease; thực tế cần xử lý
-- lease expiry, owner, attempt count, cancellation và audit.
UPDATE export_jobs
SET state = 'CLAIMED',
    worker_id = $2,
    version = version + 1
WHERE id = $1
  AND state = 'PENDING'
RETURNING id, tenant_id, job_type, version;
```

Chỉ worker claim thành công mới xử lý. **Atomic claim không thay authorization**: worker vẫn cần xác minh nguồn job, scope, quyền tại execution theo mô hình được chọn và không cho phép nâng quyền qua `jobType`.

### Replay và idempotency

- Message có thể được redeliver sau crash dù side effect đã thành công.
- Outbox publisher có thể publish trùng event.
- User có thể gửi lại HTTP request vì timeout.
- Admin có thể replay DLQ sau khi grant hết hạn.

Dùng operation ID ổn định, unique constraint, inbox/dedup và **idempotency của side effect**. Không dùng retry bằng credential admin khi job thường thiếu quyền.

## 16. Shared mutable state và TOCTOU trong authorization

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi trạng thái dùng để cấp quyền thay đổi trước lúc action được thực hiện.

Ví dụ:

```text
t0: User U được cấp document.read(D1)
t1: API kiểm tra quyền và enqueue export(D1)
t2: Owner thu hồi quyền của U
t3: Worker chạy export, dùng quyết định ALLOW ở t1
t4: File xuất được tạo và gửi link cho U
```

Bảo mật của t3 phụ thuộc mô hình được định nghĩa:

- **Recheck at execution:** worker kiểm tra quyền hiện tại ở t3.
- **Durable scoped grant:** tại t1 tạo một grant có phạm vi, thời hạn và điều kiện thu hồi rõ; worker xác minh grant ở t3.
- **System-owned job:** scheduler có identity và phạm vi hệ thống riêng, không giả là user.

Không có quy tắc tuyệt đối rằng mọi job phải hủy ngay khi user mất role: một số tác vụ đã cam kết là system-owned. Nhưng **cách xử lý phải có chủ đích, được ghi trong hợp đồng và không trở thành đường bypass**.

### Trạng thái approval có thể bị sửa sau khi phê duyệt

Giả sử duyệt thanh toán dựa trên `amount=100`, rồi request khác đổi amount thành 1.000 trước khi gửi lệnh. Nếu approval chỉ là `approved=true`, worker có thể chi số tiền chưa được phê duyệt.

Giải pháp: gắn approval với **phiên bản và fingerprint của nội dung được duyệt**; transaction/conditional transition hoặc kiểm tra lại trước side effect. Không cho một caller ít quyền sửa số tiền sau approval rồi giữ nguyên quyền phê duyệt.

## 17. Data snapshots: bất biến giúp gì và giới hạn ở đâu?

**Immutable data** giúp tránh một bên thay object mà bên khác đang sử dụng. Ví dụ, thay vì cùng sửa `currentReportFilters`, tạo một filter object mới riêng cho mỗi request.

```ts
function makeReportQuery(input: ReportInput, verifiedTenantId: string) {
  const fields = [...input.fields]; // sao chép, không giữ mảng mutable caller
  return {
    tenantId: verifiedTenantId,
    fields: Object.freeze(fields),
    reportId: input.reportId
  } as const;
}

const queryA = makeReportQuery(requestA, "tenant_A");
const queryB = makeReportQuery(requestB, "tenant_B");
```

Trong JavaScript, `Object.freeze` mặc định **chỉ đóng băng nông**, không tự đóng băng mọi object lồng nhau. Kiểu `as const` là công cụ type-level, không phải bằng chứng runtime. Sao chép shallow cũng không đủ nếu chứa cấu trúc mutable lồng sâu.

### Tách dữ liệu yêu cầu và dữ liệu có thẩm quyền

Để tạo snapshot đáng tin, không đủ chỉ copy một payload do client gửi. `tenantId`, permission, owner và status phải lấy từ nguồn xác minh phù hợp.

### Snapshot có thể trở nên cũ

Immutable object giúp tránh bị thay đổi bất ngờ trong bộ nhớ, nhưng **không ngăn database hoặc policy ở nơi khác thay đổi**. Snapshot tại t1 không tự cấp quyền ở t2. Với thao tác nhạy cảm cần recheck hoặc conditional write dựa trên version.

**Bất biến về dữ liệu** và **tính cập nhật của quyết định quyền** là hai yêu cầu khác nhau.

## 18. Ownership: mỗi trạng thái nên có người/điểm chịu trách nhiệm cập nhật

Một mô hình giảm chia sẻ là **single writer hoặc ownership rõ**, trong đó một module/service chịu trách nhiệm thay đổi một tập trạng thái; các bên khác tương tác qua operation có hợp đồng.

Ví dụ `InventoryService` sở hữu số lượng có thể bán:

- API khác gọi `reserveStock(orderId, sku, qty)`.
- Chỉ inventory module cập nhật số lượng và reservation.
- Các module khác có thể đọc projection/cached view theo quyền, không ghi trực tiếp bảng.
- Mỗi reservation gắn với order, idempotency key, trạng thái và TTL khi cần.
- Các đường admin/migration có policy và audit riêng.

### Đồ thị quyền ghi

```mermaid
flowchart TD
    C[Checkout API] -->|ReserveStock command| I[Inventory ownership boundary]
    R[Reporting] -->|Read authorized projection| Q[(Inventory read model)]
    I -->|Atomic update| D[(Inventory source of truth)]
    I -->|Event| Q
    C -. Không raw UPDATE .-> D
    R -. Không ghi inventory .-> D
```

Đây là mục tiêu logic. Nếu mọi service cùng sở hữu credential DB `UPDATE inventory`, ownership ở sơ đồ code chưa được bảo vệ kỹ thuật.

### Khi nào single writer là lựa chọn tốt?

- Có invariant mạnh cần phối hợp cập nhật.
- Nhiều producer gây lost update hoặc phân tán logic kiểm soát.
- Mỗi mutation có side effect nhạy cảm cần audit và quyền.
- Việc nhận trạng thái trễ ở bên đọc có thể chấp nhận.

Single writer không phải giải pháp vạn năng: nó có thể tạo bottleneck hoặc điểm lỗi, cần thiết kế availability/scale, idempotency và đối soát. **Single writer logic** vẫn có thể triển khai nhiều replica nếu nguồn dữ liệu xử lý concurrency đúng.

## 19. Phân khoang shared mutable state theo tenant và mức quyền

Không phải mọi chia sẻ giữa tenant đều bị cấm. Một SaaS thường dùng chung database cluster, cache cluster và broker. Điều quan trọng là **ranh giới logic và quyền được thực thi thật**.

| Tài nguyên chung | Biện pháp giới hạn | Kiểm tra bổ sung |
| --- | --- | --- |
| Database | Role, schema, tenant query scope, RLS khi phù hợp | Kết nối có bypass role? pooling có rò context? |
| Redis/cache | Key namespace, ACL, TTL, policy-aware cache | Có dùng response admin cho user? |
| Queue | Topic/queue ACL, job type, trusted job record | Có thể publish/admin replay ngoài quyền? |
| Object storage | Bucket/prefix, IAM, private object, TTL capability | Signed URL lộ hoặc quá hạn dài? |
| Session store | Session ID scope, chống fixation, TTL/revoke | Có mutable role global hoặc cross-account leak? |
| Secret manager | Secret policy theo workload/account | Actor thấp quyền có đọc secret privileged không? |
| Worker pool | Queue/class quyền, quota, credential riêng | Worker quyền cao có xử lý message user tùy ý không? |
| CI/CD runner | Cô lập mã untrusted khỏi credential deploy | Cache/workspace có chứa secret phiên trước? |
| Control plane | RBAC/IAM, review thay đổi, audit | Có thể thay identity/policy để vượt phân khoang? |

**Namespace không tự tạo isolation tuyệt đối.** Hai topic có tên khác nhau vẫn không phân quyền nếu cùng credential có quyền publish cả hai; hai schema vẫn có thể cùng bị đọc bởi một database superuser.

### Khi nào cần tách vật lý mạnh hơn?

Khi dữ liệu rất nhạy cảm, yêu cầu tuân thủ, blast radius lớn hoặc bên ít tin cậy có khả năng chạy code tùy ý, có thể cần:

- Workload/process tách khỏi secret và credential đặc quyền.
- Database/account/project cloud riêng.
- Broker/queue hoặc cache cluster riêng.
- Khóa mã hóa và quyền KMS riêng.
- Tách user plane và privileged plane.

Tách vật lý tăng chi phí và độ phức tạp; quyết định nên dựa trên **threat model và khả năng vận hành**, không chỉ “càng nhiều cụm càng an toàn”.

## 20. Connection pool: trạng thái sống lâu hơn một request

Connection pool tái sử dụng DB connection giữa các request. Những giá trị session-level được đặt từ request trước có thể tồn tại sang request sau nếu không được quản lý.

Ví dụ rủi ro:

```sql
-- CỐ TÌNH RỦI RO NẾU context tồn tại trên pooled connection:
SET app.tenant_id = 'tenant_A';
SELECT * FROM invoices;
-- Connection trả về pool mà session setting chưa được reset.
```

Request B mượn lại connection có `app.tenant_id = tenant_A`. Nếu RLS/query phụ thuộc session variable đó, có thể xảy ra **cross-tenant data access**.

### Thiết kế cần xét

- Dùng tenant context **có nguồn xác thực** và đặt cho đúng transaction/request.
- Với PostgreSQL, `SET LOCAL` hoặc `set_config(..., true)` trong transaction có thể giới hạn vòng đời giá trị; cần hiểu pool mode và transaction boundary thực tế.
- Không dùng một DB role có `BYPASSRLS`/superuser cho request thông thường.
- Có cơ chế reset hoặc bảo đảm trạng thái session phù hợp khi trả connection về pool.
- Kiểm thử xen kẽ request A/B qua **cùng pool dưới concurrency thực**.
- Không dựa chỉ vào RLS nếu application bị chiếm có quyền đặt bất kỳ tenant context nào; có thể cần DB role/identity có scope hoặc phân tách dữ liệu mạnh hơn.

### Minh họa transaction-local context

```sql
BEGIN;
SET LOCAL app.tenant_id = 'tenant_A';
SELECT id, total_amount FROM invoices;
COMMIT;
```

Đây là ví dụ phạm vi session variable, **không phải mẫu an toàn hoàn chỉnh**: giá trị `tenant_A` phải được lấy từ principal có thẩm quyền; DB role và RLS policy phải áp dụng đúng; query thay đổi theo driver/pool mode.

## 21. Shared mutable state trong workflow phê duyệt

Quy trình phê duyệt nhạy cảm thường có:

- Người tạo đề xuất.
- Nội dung cần phê duyệt.
- Người phê duyệt, hạn mức và quyền.
- Trạng thái phê duyệt hiện tại.
- Bước thực thi side effect như chuyển tiền/cấp role.

### Nguy cơ mutable approval

Một bản ghi có `approved=true` nhưng không gắn với **phiên bản nội dung**. Người tạo sửa amount hoặc recipient sau khi duyệt, còn worker chỉ kiểm cờ approved.

**Thiết kế tốt hơn:**

- Approval gắn action/resource, version/hash nội dung, approver và thời hạn.
- Nội dung đã duyệt không thể thay tùy ý mà giữ nguyên approval; thay đổi nhạy cảm yêu cầu duyệt lại.
- Separation of duties: actor tạo không tự duyệt khi chính sách yêu cầu.
- Transaction/conditional transition kiểm tra version và status trước khi kích hoạt tác vụ.
- Worker chỉ thực thi **bản nội dung được phê duyệt**, không đọc một object mutable bất kỳ rồi dùng quyền mạnh.
- Audit cả người đề xuất, người duyệt và executor.

### Sơ đồ trạng thái minh họa

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Submit version V
    Submitted --> Approved: Approve V + policy
    Submitted --> Draft: Revision invalidates request
    Approved --> Executing: Claim if version V unchanged
    Approved --> Draft: Material change invalidates approval
    Executing --> Completed: Side effect confirmed
    Executing --> Reconcile: External result unknown
    Reconcile --> Completed: Confirmed
    Reconcile --> Failed: Confirmed failed
```

Trong thực tế, chuyển tiếp có thể khác. Cần nêu điều kiện quyền và tính nguyên tử đối với từng cạnh, không chỉ ghi nhãn state.

## 22. Shared counter, quota và giới hạn chi phí

Một bộ đếm rate limit hoặc quota thường được dùng chung. Nếu hai request đều đọc `remaining=1` rồi cùng tạo job trước khi trừ, quota có thể bị vượt.

### Anti-pattern

```ts
// SAI trong môi trường nhiều request/instance.
const remaining = await quotaStore.get(tenantId);
if (remaining > 0) {
  await quotaStore.set(tenantId, remaining - 1);
  await scheduleExpensiveJob();
}
```

### Một số chiến lược đúng hơn

- Atomic increment/decrement hoặc compare-and-set ở store phù hợp.
- Reservation có trạng thái và transaction/unique key.
- Giới hạn concurrency riêng với giới hạn tổng số request.
- Timeout/retry budget cho các side effect bên ngoài.
- Quota theo principal/tenant/action; không để một tenant chiếm toàn bộ tài nguyên chung.
- Khi quota store lỗi, xác định chính sách không vô tình mở quyền hoặc gây sự cố toàn hệ thống.

**Quota không phải authorization.** Request có số lượng item trong hạn mức vẫn có thể truy cập tài nguyên ngoài tenant nếu thiếu object-level policy.

## 23. File tạm và object key là trạng thái chung

Một worker tạo file tạm với tên cố định:

```text
/tmp/current-export.csv
```

Nếu hai job chạy song song, job B có thể ghi đè file của job A hoặc đọc file còn sót. Nếu worker có quyền đọc mọi tenant, việc dùng tên file chung còn tạo đường rò dữ liệu.

### Giảm rủi ro

- Tạo workspace riêng cho mỗi job, quyền filesystem phù hợp.
- Không dùng filename/path do caller tự khai để truy cập dữ liệu nhạy cảm.
- Dọn dẹp theo vòng đời; tránh symbolic link/path traversal theo mô hình đe dọa.
- Object key và bucket/prefix gắn với resource/job/tenant đáng tin, không cho client tùy ý ghi đè key của người khác.
- Cấu hình storage private và kiểm tra quyền tải kết quả riêng; không chỉ dựa vào tên khó đoán.
- Giới hạn kích thước, số file và retention.
- Audit mỗi tác vụ có quyền xuất dữ liệu nhạy cảm.

Khi triển khai nhiều container trên cùng host/volume, cần phân tích các mount và quyền thực tế: **tách tên thư mục không đủ nếu mọi process cùng có quyền đọc/ghi toàn bộ volume**.

## 24. Shared mutable state tại control plane

Control plane quản lý IAM role, policy, deployment, service account, secret và cấu hình mạng. Nó cũng là một dạng shared mutable state — nhưng **thay đổi ở đây có thể sửa chính các ranh giới bảo mật**.

Ví dụ một service ít quyền có khả năng sửa:

- `NetworkPolicy` của privileged worker.
- IAM role của service thanh toán.
- Mapping secret sang Pod.
- Feature flag `disableAuthz`.
- CI workflow dùng để ký artefact hoặc deploy production.
- ACL trên admin queue hoặc job store.

Khi đó một actor bị chiếm có thể **thay hệ thống bảo vệ trước khi tấn công data plane**. Dù API thường đã kiểm tra quyền, control-plane state bị thay có thể tạo bypass mới.

### Hướng thiết kế

1. Tách quyền **sử dụng** tính năng khỏi quyền **thay chính sách** của tính năng.
2. Dùng IAM/RBAC giới hạn chính xác resource, action, môi trường.
3. Phân tách nhiệm vụ hoặc phê duyệt với thay đổi rủi ro cao.
4. Audit thay đổi identity, secret, network và policy; có khả năng phát hiện drift.
5. Tránh credential admin dùng chung lâu dài giữa nhiều dịch vụ.
6. Kiểm tra những đường gián tiếp như `PassRole`, `AssumeRole`, tạo workload dùng service account khác.
7. Không để một “debug switch” từ user plane thay cấu hình privileged plane.

**Minimized sharing áp dụng cả quyền sửa cấu hình**, không chỉ object trong bộ nhớ.

## 25. Xác định ranh giới tin cậy cho trạng thái dùng chung

Khi lập threat model, cần vẽ **ai có quyền đọc, ai có quyền ghi, ai dựa vào trạng thái**.

```mermaid
flowchart LR
    UA[User/tenant A] --> PA[API A]
    UB[User/tenant B] --> PB[API B]
    PA --> S[(Shared mutable state)]
    PB --> S
    AD[Admin worker] --> S
    S --> D{Quyết định quyền/side effect}
    D --> DB[(DB / Storage)]
    PA -. Nguy cơ sửa state được Admin tin .-> S
```

Đánh dấu những cạnh:

- **Write** từ actor ít quyền vào state mà privileged worker đọc.
- **Read** từ actor ít quyền đối với state chứa dữ liệu privileged.
- **Update policy** có thể làm thay scope.
- **Reuse** của context/cache/session qua các request khác tenant.
- **Concurrent writes** có thể phá bất biến.
- **Replay** của state cũ sau revoke hoặc chuyển trạng thái.

### Câu hỏi cho từng state

| Câu hỏi | Ví dụ cần trả lời |
| --- | --- |
| Ai sở hữu? | Inventory service hay nhiều microservice cùng ghi? |
| Ai đọc/ghi? | User API, admin worker, batch, support tool? |
| Gắn scope nào? | Tenant, principal, action, object, version, môi trường? |
| Vòng đời? | Per request, transaction, job, session, process hay vĩnh viễn? |
| Độ tin cậy? | Dữ liệu verified, user-supplied, partner-supplied, cached? |
| Phương thức đồng bộ? | Transaction, compare-and-set, lock, lease, event? |
| Điều kiện thay đổi? | Có approval/role/version/TTL? |
| Điểm thực thi quyền? | PEP ở API, worker, DB, storage? |
| Lỗi và hồi phục? | Có thể rollback, retry, reconcile, revoke? |
| Bằng chứng? | Test âm tính, fault injection, audit, policy effective? |

Đừng dừng ở “Redis có password” hay “DB ở private subnet”. Điều đó không trả lời ai **được sửa trạng thái nào cho mục đích gì**.

## 26. Một thiết kế tham khảo: export báo cáo nhiều tenant

Bài toán: nhiều user có thể yêu cầu export, nhưng **mỗi job chỉ được phép truy cập dữ liệu trong scope đã cấp**.

### Những điều không nên dùng chung

- `currentUser` hoặc `currentTenant` global trong worker.
- `currentReportQuery` mutable chung cho mọi job.
- `isAdmin` flag lấy từ message.
- Một credential database superuser cho mọi job.
- File output có key đoán được hoặc path chung.
- Quyết định `ALLOW` cache theo user ID nhưng không có action/resource.
- Một bảng job mà mọi producer đều có quyền sửa tenant/scope.

### Mô hình có ownership và scope

```text
HTTP request:
  actor đã xác minh
  -> authorize export trên tập report IDs
  -> ghi trusted job {owner, tenant, scope, expiry, version}
  -> outbox publish jobId

Worker:
  -> claim job atomically
  -> đọc job record đáng tin
  -> xác minh job type, scope, quyền execution
  -> đọc dữ liệu bằng DB role/query scope đúng
  -> ghi private output theo job ID
  -> commit trạng thái kết quả và audit

Download:
  -> xác minh quyền của user trên job/output
  -> trả stream hoặc capability ngắn hạn phù hợp
```

### Pseudocode TypeScript

```ts
async function runTenantExport(
  message: { jobId: string },
  worker: VerifiedWorkloadIdentity
) {
  assertCanConsume(worker, "TENANT_EXPORT");

  const claim = await jobs.claimAtomically(message.jobId, worker.id);
  if (!claim) return;

  const job = await jobs.loadTrusted(claim.jobId);
  if (!job ||
      job.kind !== "TENANT_EXPORT" ||
      job.state !== "CLAIMED" ||
      job.expiresAt <= nowUtc()) {
    throw new InvalidJob();
  }

  const decision = await exportPolicy.evaluateExecution({
    requestedBy: job.requestedBy,
    tenantId: job.tenantId,
    reportIds: job.reportIds,
    fields: job.allowedFields,
    authorizationRef: job.authorizationRef
  });
  if (decision !== "ALLOW") {
    await jobs.reject(claim, "NOT_AUTHORIZED");
    return;
  }

  const rows = await reportingRepository.readScoped({
    tenantId: job.tenantId,
    reportIds: job.reportIds,
    fields: job.allowedFields
  });
  const outputKey = serverGeneratedPrivateKey(job.id, job.tenantId);
  await privateExportStorage.writeIfAuthorized(outputKey, rows);
  await jobs.finishWithVersion(claim, outputKey);
}
```

Đây là **pseudocode**, chưa đủ cho production: cần chống side effect trùng, xác minh lease/version trong lúc ghi, cancellation, giới hạn dữ liệu, crash giữa storage và commit, cleanup, audit và idempotency.

Quan trọng là **mỗi job có bản ghi trạng thái riêng**, không dùng một biến mutable global cho scope/identity, và worker không chấp nhận scope do message tự khai.

## 27. Fail securely khi trạng thái không xác định hoặc bị tranh chấp

Một hệ thống có shared mutable state sẽ có lúc trạng thái:

- Chưa được đồng bộ đến replica/cache.
- Đã đổi trong khi request đang xử lý.
- Bị hai writer tranh chấp.
- Không đọc được do mất kết nối.
- Đang được một worker khác xử lý.
- Bị revoke nhưng token còn trong thời hạn.
- Chưa rõ kết quả ở external provider.

### Quy tắc xử lý

| Tình huống | Hành vi an toàn | Anti-pattern |
| --- | --- | --- |
| Không xác minh được tenant/identity | Không truy cập dữ liệu nhạy cảm | Dùng `lastTenantId` toàn cục |
| Policy timeout | Không thực hiện action cần quyền | `catch { return true }` |
| Version conflict | Trả conflict hoặc làm lại use case với state mới | Bỏ version để UPDATE bằng mọi giá |
| Job đã được worker khác claim | Không thực thi trùng trái hợp đồng | Bỏ qua job lease |
| Credential cache sai account | Không gửi request bằng token khác | Fallback sang token admin |
| User role vừa bị revoke | Theo model quyền đã định; không mở rộng scope | Cache ALLOW vô thời hạn |
| External payment timeout | Lưu trạng thái chưa rõ và đối soát | Retry bằng key mới gây thanh toán đôi |
| Quota store không khả dụng | Theo chính sách giảm chức năng an toàn | Tạm bỏ mọi quota/quyền |
| Cache chứa dữ liệu sai scope | Từ chối sử dụng, xóa/điều tra | Trả raw object để tránh latency |
| Distributed lock hết hạn | Xác minh quyền sở hữu claim/fencing mới | Writer cũ tiếp tục ghi tùy ý |

**Fail securely không bắt buộc mọi chức năng đều dừng.** Một trang đọc thông tin công khai có thể tiếp tục hoạt động theo hợp đồng. Nhưng không được suy ra quyền, trạng thái thanh toán thành công hoặc scope dữ liệu rộng khi điều kiện bắt buộc không xác minh được.

## 28. Quan sát shared mutable state để phát hiện lỗi

Một lỗi race thường khó tái hiện bằng test đơn lẻ. Cần audit và telemetry cho những đường quan trọng.

| Tín hiệu | Có thể gợi ý điều gì |
| --- | --- |
| User A nhận resource/tenant B | Context/cache/data isolation lỗi |
| Nhiều version conflict bất thường | Race thực tế hoặc retry quá mức |
| Hai job cùng xử lý một operation ID | Claim/idempotency chưa đúng |
| Cùng payment attempt tạo nhiều provider requests khác key | Retry khuếch đại side effect |
| Thay đổi policy/role không qua review | Control-plane shared state bị thao túng |
| Audit actor khác principal xác thực | Global context/tracing bị trộn |
| Cache entry admin trả cho user role thường | Cache key/projection hoặc authz sai |
| Tốc độ đổi config tăng sau request user | Có đường cập nhật shared config không hợp lệ |
| Một tenant làm worker queue nghẽn | Resource contention/thiếu quota |
| Session DB chưa reset tenant giữa request | Pooled context leak |

Nên ghi `requestId`, `traceId`, principal/workload đã xác minh, tenant/resource scope, action, state version, operation/job ID, decision và outcome. **Không log raw token, secret, plaintext hoặc dữ liệu nhạy cảm không cần thiết**. Log cũng là shared state và cần quyền truy cập/retention phù hợp.

### Có thể dùng invariant monitoring

Ví dụ những kiểm tra định kỳ:

- Không tồn tại grant dẫn tới resource ngoài tenant khi policy không cho phép.
- Một `paymentAttemptId` không có hai capture thành công cùng nghiệp vụ.
- Không có job `COMPLETED` với output nằm ngoài prefix đã định.
- Không có approval còn hiệu lực nhưng version nội dung khác version đã duyệt.
- Không có active session privileged sau thời điểm revoke theo SLA/chính sách áp dụng.

Monitoring giúp phát hiện lỗi còn sót, **không thay enforcement tại mutation**.

## 29. Ma trận kiểm thử âm tính và concurrency

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Request tenant A/B chạy xen kẽ qua cùng instance | Không dùng nhầm `tenantId`, actor hoặc audit context |
| Hai request sửa cùng invoice từ version V | Chỉ một kết quả phù hợp; bên còn lại conflict/retry an toàn |
| Hai request mua sản phẩm stock=1 | Không xác nhận hai reservation vượt tồn kho |
| Hai approver đồng thời vô hiệu hóa nhau | Invariant tối thiểu một approver không bị phá |
| User A đọc report sau khi admin cache bản mở rộng | Không lộ trường privileged |
| User A và B dùng cùng report ID trong cache | Nội dung không trộn tenant/scope |
| Một request user bật `debugDisableAuth` | Không thay global security config |
| Worker A/B đồng thời claim một job | Không tạo side effect trùng ngoài hợp đồng |
| Message job bị phát lại sau khi grant hết hạn | Không thực thi ngoài phạm vi quyền |
| Hai tenant đồng thời refresh partner token | Request account A không dùng token account B |
| DB pool tái sử dụng connection sau tenant A | Tenant B không kế thừa context A |
| User role bị thu hồi giữa check và use | Hành vi theo policy, không mở quyền ngoài scope |
| Approval được cấp cho amount=100 rồi amount đổi | Không thực thi amount mới bằng approval cũ |
| Quota còn 1 và hai request song song tạo job | Không vượt quota ngoài chính sách |
| File export hai job cùng chạy | Không ghi đè/đọc nhầm file khác tenant |
| Redis lock hết hạn khi worker cũ còn chạy | Worker cũ không được ghi trái phiên bản/claim |
| Policy engine timeout | Không thực thi action cần ALLOW |
| Worker thấp quyền thử sửa NetworkPolicy/IAM | Control plane từ chối |
| Cache chứa trạng thái cũ sau revoke | Không cấp quyền vượt hợp đồng |
| Outbox publish lại cùng event | Consumer idempotent hoặc xử lý trùng an toàn |
| External payment timeout sau request thành công | Đối soát và retry đúng attempt/key |
| Một tenant gửi lượng request lớn | Quota/capacity tránh ảnh hưởng vượt phạm vi |
| Luồng hợp lệ dưới tải song song | Vẫn hoạt động, không mất dữ liệu hoặc quyền |

### Kiểm thử với giả lập interleaving

Có thể dùng một **barrier trong test** để ép hai request dừng ở điểm nguy hiểm:

```ts
// Mẫu khái niệm test, không phải test runner hoàn chỉnh.
it("không lẫn tenant khi hai request xen kẽ", async () => {
  const pauseA = createControlledBarrier();
  const api = makeTestApi({ pauseAfterLoad: pauseA });

  const a = api.getReport(verifiedActorA, "report_A1");
  await pauseA.waitUntilReached();

  const b = api.getReport(verifiedActorB, "report_B1");
  await b;

  pauseA.release();
  const resultA = await a;

  expect(resultA.tenantId).toBe("tenant_A");
  expect(resultA.rows.every(r => r.tenantId === "tenant_A")).toBe(true);
});
```

Test cần mô phỏng runtime thật: một process, nhiều process/replica, transaction isolation và cache/pool đang dùng. **Chỉ tăng số lần lặp mà không điều khiển interleaving chưa chắc phát hiện được race**.

### Gherkin

```gherkin
Scenario: Hai request không dùng chung tenant context mutable
  Given user A thuộc tenant A và user B thuộc tenant B
  And service xử lý hai request có bước bất đồng bộ xen kẽ
  When A và B yêu cầu báo cáo gần như đồng thời
  Then A chỉ nhận dữ liệu và audit của tenant A
  And B chỉ nhận dữ liệu và audit của tenant B

Scenario: Cache dùng chung không làm lộ kết quả privileged
  Given admin đã xem báo cáo R có trường nhạy cảm
  And user U chỉ được xem projection hạn chế của R
  When U yêu cầu R sau khi cache admin đã được tạo
  Then response của U không chứa trường privileged
  And quyết định quyền được đánh giá đúng action/resource

Scenario: Concurrent update không phá trạng thái
  Given invoice I ở version 7 và trạng thái DRAFT
  When hai request sửa I đồng thời dựa trên version 7
  Then không có lost update trái contract
  And request xung đột phải được thông báo hoặc thử lại hợp lệ

Scenario: Worker không xử lý job bằng quyền cũ ngoài contract
  Given job J thuộc tenant A có phạm vi export cụ thể
  And grant của J không còn hiệu lực lúc worker chạy
  When worker nhận J từ queue
  Then worker không xuất dữ liệu ngoài quyền
  And không tự chuyển sang credential quản trị

Scenario: Approval gắn với phiên bản nội dung
  Given payment P đã được approve cho phiên bản V
  And amount của P được thay đổi tạo phiên bản V2
  When worker cố thực hiện P dựa trên approval của V
  Then hệ thống không gửi lệnh thanh toán cho V2
  And cần kiểm tra hoặc phê duyệt lại theo policy

Scenario: Idempotency ngăn side effect trùng qua retry
  Given một payment attempt đã gửi lệnh tới provider
  And provider timeout sau khi có thể đã xử lý
  When client retry cùng operation
  Then hệ thống không tạo attempt mới ngoài contract
  And trạng thái chưa rõ được đối soát an toàn
```

## 30. Fault injection: kiểm thử cả khi trạng thái đứt đoạn

Race condition và trạng thái chia sẻ sai thường xuất hiện đúng lúc service lỗi. Một kế hoạch thử nghiệm có thể tiêm lỗi tại:

```text
A. Trước khi ghi DB.
B. Sau DB commit nhưng trước HTTP response.
C. Sau khi publish event, trước khi mark published.
D. Khi lease worker hết hạn nhưng worker vẫn xử lý.
E. Khi Redis/cache tạm mất kết nối.
F. Khi request A giữ connection pool, request B đến.
G. Khi user bị revoke lúc job đang ở queue.
H. Khi provider thực hiện side effect nhưng response timeout.
I. Khi two writers cùng đọc điều kiện invariant.
J. Khi policy change đang propagate tới nhiều replica.
```

Mỗi tình huống cần mô tả:

- Tài sản/trạng thái nào có thể đã thay đổi?
- Việc retry có tạo side effect thứ hai không?
- Quyền có bị mở rộng hoặc dữ liệu tenant có bị trộn không?
- Có trạng thái `UNKNOWN/RECONCILE` khi chưa xác minh được kết quả không?
- Có thể audit và phục hồi không?
- Khi một dependency lỗi, service có vô tình dùng giá trị “cuối cùng từng thành công” để cấp quyền mới không?

Không nên chỉ kiểm tra HTTP status. Hãy quan sát **DB, cache, queue, storage và external sandbox**.

## 31. ADR mẫu: loại bỏ tenant context global và giới hạn trạng thái chung

```text
Decision:
  Không dùng mutable process-global tenant/auth context.
  Cô lập request, job và quyền dữ liệu theo phạm vi xác minh.

Context:
  SaaS nhiều tenant; API xử lý concurrent requests;
  report cache và worker pool dùng chung giữa tenant.
  Một số module giữ currentTenantId, currentUser hoặc isAdmin global.

Security invariants:
  - Một request không dùng actor/tenant của request khác.
  - Không có cache hit nào vượt object-level authorization.
  - Worker chỉ xử lý job có owner/scope/grant hợp lệ.
  - Mutation không phá version, quota hoặc approval invariant.
  - Mất policy/cache không làm mở quyền.

Options:
  A. Giữ global state và thêm in-process mutex.
  B. Request-scoped immutable context + policy-aware cache,
     DB conditional update, scoped worker identity/job store.
  C. Tách mọi tenant thành cluster vật lý riêng.

Decision:
  Chọn B làm mặc định.
  - Không lưu principal/tenant/token vào singleton mutable state.
  - Chỉ tạo context từ identity/membership đã xác minh.
  - Truyền context tường minh hoặc dùng request-local mechanism
    có vòng đời đúng; không coi TypeScript readonly là isolation.
  - Cache key phản ánh tenant, action, data projection/version.
  - Mọi cache hit nhạy cảm vẫn chịu authorization contract.
  - DB transaction/unique/version bảo vệ invariant.
  - Queue mang jobId, worker claim/truy xuất trusted job.
  - Credential IAM/DB và control plane giới hạn theo nhiệm vụ.
  - Audit cạnh tranh/truy cập trái scope; negative tests có interleaving.

Alternatives:
  A không bảo vệ giữa nhiều replica hoặc nhiều state khác nhau.
  C có chi phí vận hành lớn; có thể áp riêng cho dữ liệu rủi ro cao.

Tradeoffs:
  Cần refactor dependency/context, cache invalidation, thêm
  version/transaction, test concurrency và xử lý conflict.
  Đổi lại giảm cross-tenant leak và lỗi quyền khó tái hiện.

Acceptance:
  Stress/interleaving A/B không lẫn tenant;
  cache không trả privileged fields;
  concurrent mutations không phá invariant;
  replay/revoke không mở quyền;
  chức năng hợp lệ vẫn hoạt động.
```

ADR cần ghi **giới hạn kiến trúc**. Ví dụ việc dùng chung database vẫn giữ rủi ro cấu hình role hoặc RLS sai; request-scoped context không chống được một tiến trình đã bị chiếm hoàn toàn nếu tiến trình đó giữ credential đọc mọi tenant. Tùy threat model, có thể cần cách ly mạnh hơn.

## 32. Lộ trình cải tiến hệ thống có shared mutable state

### Bước 1 — Kiểm kê các nơi chia sẻ

Rà soát:

- Global/static variable, singleton mutable object, shared map/set.
- Cache key, session context, connection pool và token cache.
- Database row/aggregate có nhiều writer.
- Job store, queue, outbox, lease, retry counters.
- File tạm, object key, bucket/prefix.
- IAM role, feature flag, policy store và CI/CD configuration.

Không cần liệt kê **mọi** local variable. Ưu tiên state có nhiều actor/mức quyền truy cập và ảnh hưởng đến quyết định bảo mật.

### Bước 2 — Gắn owner, reader, writer và trust boundary

Với mỗi state, xác định ai có thể sửa và ai đang tin vào nó. Phân biệt **khả năng kết nối** với **quyền đọc/ghi theo tài nguyên**.

### Bước 3 — Mô hình hóa threat scenario

Giả định user A gửi request hợp lệ với ID B; service user bị chiếm; worker nhận message giả; hai request chạy song song; policy bị revoke; cache/DB gặp lỗi. Vẽ đường tới tài sản/side effect.

### Bước 4 — Loại bỏ chia sẻ không cần

- Dùng local immutable value thay global mutable context.
- Không dùng singleton để lưu state của user/tenant.
- Không cache dữ liệu nhạy cảm không cần thiết.
- Tách user/admin execution plane khi chênh lệch quyền lớn.
- Dùng operation có scope thay raw update đối với dữ liệu nhạy cảm.

### Bước 5 — Đặt nguồn sự thật và cơ chế concurrency

- Chỉ định service/module sở hữu mutation.
- Dùng transaction, conditional update, constraint theo invariant.
- Chọn locking/lease/fencing khi cần, hiểu phạm vi hiệu lực.
- Chọn request/version/grant model cho async job.
- Thiết kế idempotency và đối soát external side effect.

### Bước 6 — Thu hẹp quyền kỹ thuật

Tách IAM/DB role/secret theo workload, tenant hoặc mức quyền khi hợp lý; không để một bug application biến thành khả năng đọc/xóa mọi tài nguyên.

### Bước 7 — Kiểm thử cạnh tranh và lỗi

Viết negative test, forced interleaving, concurrent transaction test, queue replay và fault injection. Xác minh side effect thật, không chỉ response.

### Bước 8 — Triển khai có kiểm soát

Đưa cache key/version mới vào rollout, kiểm tra invalidation và đường fallback. Không mở `allow all` hoặc dùng admin token tạm vô thời hạn để tránh lỗi vận hành. Có rollback an toàn và thời hạn thu hồi ngoại lệ.

### Bước 9 — Quan sát và đánh giá định kỳ

Theo dõi cross-tenant deny, version conflict, duplicate operation, stale cache, policy drift và auth context mismatch. Review các shared state mới phát sinh khi thêm service, tenant hoặc feature.

## 33. Những ngộ nhận thường gặp

**“JavaScript đơn luồng nên không có race condition.”** `await` làm nhiều request xen kẽ; nhiều replica còn tạo concurrency ở database, cache và queue.

**“Chỉ cần thêm mutex trong server.”** Mutex chỉ bảo vệ code cùng phạm vi lock và process; không thay transaction hay distributed correctness.

**“Dùng Redis là giải quyết được đồng bộ.”** Redis có primitive nguyên tử nhưng một chuỗi đọc–kiểm tra–ghi nhiều bước vẫn có thể race nếu không thiết kế atomic operation/transaction đúng.

**“Cache là dữ liệu đọc nên không liên quan bảo mật.”** Cache entry mutable có thể chứa privileged projection hoặc kết quả sai tenant.

**“Có tenantId trong cache key là chắc chắn an toàn.”** Nội dung còn có thể phụ thuộc role, action, resource ACL, field projection, policy version hoặc revoke; key phải phản ánh đúng contract.

**“Readonly TypeScript bảo đảm immutable.”** `Readonly` chỉ giúp tại compile time, không bảo vệ runtime hoặc nested object, và không là bằng chứng authorization.

**“Có transaction thì không thể race.”** Isolation level và invariant trên nhiều hàng vẫn quan trọng; external API không nằm trong transaction DB.

**“Distributed lock là bảo đảm đúng tuyệt đối.”** Lease expiry, stale worker và side effect target có thể khiến lock không bảo vệ đủ nếu thiếu fencing/conditional state.

**“Message từ queue nội bộ là đáng tin.”** Producer có thể lỗi hoặc bị chiếm, message bị replay; worker cần xác minh job scope và quyền.

**“Nếu user đã được kiểm tra quyền lúc enqueue thì worker không cần quan tâm.”** Cần chọn chính sách recheck hoặc durable grant có phạm vi; không bỏ qua trạng thái/thời hạn lúc execution.

**“Session đã xác thực thì mọi object đều đọc được.”** Principal identity khác object-level authorization; cache role global dễ tạo nhầm quyền.

**“Chia namespace hoặc tên file khác nhau là isolation.”** IAM/DB/volume policy thực tế mới quyết định quyền tiếp cận.

**“Tách từng tenant thành cluster là lựa chọn duy nhất.”** Có thể dùng cơ chế logic được thực thi phù hợp rủi ro; tách vật lý có chi phí và vẫn cần authorization.

**“Nếu API trả 403 thì không có side effect.”** Side effect có thể đã xảy ra trước khi từ chối hoặc trong một worker; cần xác minh trạng thái tại các hệ thống liên quan.

**“Mọi shared state đều phải xóa.”** Hệ thống thực tế cần shared DB/cache/queue; mục tiêu là hạn chế nơi không cần và kiểm soát quyền, đồng thời, scope ở nơi bắt buộc phải chia sẻ.

## 34. Bài tập tình huống

### Tình huống A — Global tenant variable

Hai request của tenant A và B cùng đi qua một service Node.js. Middleware đặt `currentTenant` ở global; handler đợi truy vấn DB rồi dùng lại biến đó.

*Yêu cầu:* mô tả thứ tự interleaving tạo lỗi, đề xuất context request-scoped, trusted principal và test xen kẽ. Giải thích vì sao `Readonly` không chứng minh authorization.

### Tình huống B — Cache báo cáo theo role

Admin xem báo cáo R với trường nhạy cảm; user thường truy cập R sau đó. Cache key chỉ là `report:R`.

*Yêu cầu:* xây mô hình key/scope, kiểm soát invalidation và lựa chọn cache dữ liệu nền hoặc cache response riêng theo projection; viết negative test.

### Tình huống C — Overselling

Kho còn một sản phẩm; hai request song song đều đọc số lượng 1 và xác nhận mua.

*Yêu cầu:* thiết kế atomic reservation bằng UPDATE có điều kiện, trạng thái order và idempotency. Nêu những điều cần làm nếu payment provider timeout.

### Tình huống D — Approval bị đổi nội dung

Một khoản thanh toán được duyệt ở amount 100; requester sửa amount thành 1.000 rồi worker thực hiện vì `approved=true`.

*Yêu cầu:* gắn approval với version/hash, quyền sửa, conditional transition, SoD và audit. Test thay nội dung đồng thời với execution.

### Tình huống E — Redis distributed lock

Worker A lấy lock 30 giây rồi bị pause 50 giây. Lock hết hạn và worker B lấy lock mới. A tỉnh lại và tiếp tục ghi dữ liệu.

*Yêu cầu:* giải thích vì sao lock không đủ, đề xuất DB version/lease ownership hoặc fencing token được kiểm tra tại điểm ghi.

### Tình huống F — Shared partner credential

Hai tenant tích hợp cùng nhà cung cấp. Service có global `currentPartnerToken`; hai request thực thi đồng thời và account A dùng token B.

*Yêu cầu:* thiết kế credential mapping, token cache scoped theo account/audience, request-local token và test concurrency.

### Tình huống G — Connection pooling và RLS

Service đặt `app.tenant_id` bằng `SET` trên pooled PostgreSQL connection, không reset khi trả connection về pool.

*Yêu cầu:* chỉ ra đường rò state, lựa chọn transaction-local context/reset, kiểm tra nguồn tenant và vai trò DB; viết test nhiều tenant trên cùng pool.

### Tình huống H — Tenant làm cạn queue

Một tenant gửi hàng nghìn job nặng, làm chậm job khôi phục quan trọng của tenant khác.

*Yêu cầu:* phân biệt quyền gửi job và quyền tiêu thụ tài nguyên, quota/backpressure, capacity isolation và cảnh báo vận hành.

### Tình huống I — Worker replay sau revoke

User A tạo job export, bị thu hồi quyền trong khi job chờ. Admin replay job từ DLQ sau một ngày.

*Yêu cầu:* so sánh recheck và durable grant, hạn dùng, idempotency, audit và quy trình replay không dùng admin fallback.

### Tình huống J — Global security switch

Một endpoint debug cho phép tenant admin chuyển `securityConfig.enforceTenantFilter=false`. Giá trị dùng chung cho mọi request.

*Yêu cầu:* phân tích vì sao quyền tenant admin không cho phép thay policy toàn hệ thống; đề xuất feature flag có scope hoặc loại hoàn toàn bypass.

### Tình huống K — File tạm trùng tên

Hai export worker ghi `/tmp/export.csv`, một job thuộc tenant A và một job thuộc B.

*Yêu cầu:* thiết kế workspace isolation, quyền filesystem, output key, cleanup, retention và kiểm tra không lộ file chéo tenant.

## 35. Checklist review shared mutable state trước triển khai

1. Có những biến global, singleton mutable, cache/session/pool nào chứa thông tin user, tenant hoặc quyền không?
2. Mỗi trạng thái có owner, reader, writer và vòng đời rõ chưa?
3. Có nhiều tenant hoặc role khác nhau cùng đọc/ghi một state ảnh hưởng authorization không?
4. Principal/tenant đã xác minh có bị chuyển thành global mutable state sau authentication không?
5. Những object kiểu `Readonly` có bị xem nhầm là runtime security boundary không?
6. Cache key có đủ principal/tenant/action/resource/projection/version theo hợp đồng không?
7. Cache hit nhạy cảm có tiếp tục được kiểm tra quyền đúng thời điểm không?
8. Cache, session hoặc token đã revoke có TTL/invalidation phù hợp không?
9. Token/secret có được cache theo provider/account/audience/scope, không dùng một global slot không?
10. Connection pool có giữ session variables hoặc tenant context từ request trước không?
11. Những thao tác đọc–kiểm tra–ghi có được bảo vệ bằng atomic update/transaction/constraint phù hợp không?
12. Các invariant trên nhiều hàng có nguy cơ write skew theo isolation level hiện tại không?
13. Có optimistic version/conditional transition để chặn update trên trạng thái cũ không?
14. Lock/mutex/lease có hiệu lực trên **tất cả process/replica** liên quan không?
15. Có cần fencing token hoặc xác minh lease ownership tại tài nguyên nhận lệnh không?
16. Worker có claim job atomically, kiểm tra type/scope/expiry và chống replay/idempotency không?
17. Quyền của requester và quyền kỹ thuật của worker có được phân biệt không?
18. Approval có gắn phiên bản/tập trường/số tiền được duyệt, không chỉ một cờ mutable không?
19. File tạm, object key, bucket/prefix có giới hạn owner/tenant/permission không?
20. IAM, NetworkPolicy, feature flag và CI/CD có bị actor thấp quyền thay đổi ngoài phạm vi không?
21. Shared database/cache/broker có giới hạn quyền theo nhiệm vụ, không dựa chỉ vào tên namespace không?
22. Khi policy/cache/DB lỗi, có tránh “last known allow”, admin fallback hoặc mặc định mở quyền không?
23. Có test forced interleaving hai tenant, hai writer, hai worker hoặc hai token refresh không?
24. Có test lỗi tại commit/publish/provider call, replay, revoke và timeout không?
25. Negative tests có xác minh **không lộ dữ liệu, không có file/job/giao dịch/grant trái quyền** không?
26. Audit có đủ actor, tenant, action, version, job/operation ID và outcome nhưng không lộ secret không?
27. Đã đánh giá trade-off giữa loại bỏ chia sẻ, cô lập logic và tách hạ tầng vật lý chưa?
28. ADR có ghi shared state cần giữ, cơ chế bảo vệ, rủi ro còn lại và bằng chứng chấp nhận chưa?

## Ghi nhớ

- **Shared mutable state** là trạng thái có thể bị nhiều actor/tác vụ đọc và thay; nguy cơ lớn khi state ảnh hưởng **quyền, dữ liệu, trạng thái nghiệp vụ hoặc side effect**.
- **Minimized sharing** ưu tiên loại bỏ chia sẻ không cần thiết; với những tài nguyên chung bắt buộc, áp dụng **ownership, scope, identity và concurrency control**.
- **Global tenant/user/token, cache key thiếu scope và connection pool không dọn context** có thể làm lộ dữ liệu chéo tenant ngay cả khi từng request có authentication hợp lệ.
- **Race condition/TOCTOU** không được giải quyết chỉ bằng kiểm tra trước hay mutex trong một process; cần invariant tại nguồn trạng thái có thẩm quyền.
- **Immutable context giảm lỗi lập trình nhưng không thay quyền runtime**, và snapshot cũ không tự là quyền hợp lệ cho một action mới.
- **Queue/worker, approval, token và control plane** cũng là shared mutable state; phải bảo vệ replay, scope, version, quyền sửa và side effect.
- **Fail securely và defense in depth:** khi trạng thái hoặc quyền không xác minh được, không tự mở quyền; dùng IAM/DB/storage và test âm tính để hạn chế blast radius.

Khi xem một thiết kế có nhiều request hoặc service đồng thời, hãy hỏi: **“Tôi có thể làm thay đổi một giá trị dùng chung mà request hoặc worker khác tin để quyết định quyền hay trạng thái không? Nếu hai thao tác chạy xen kẽ, bất biến nào còn được bảo vệ và ở đâu?”** Một kiến trúc an toàn cần trả lời bằng **ranh giới ownership, cơ chế cập nhật nguyên tử hoặc isolation và bằng chứng kiểm thử**, chứ không chỉ bằng giả định rằng các request sẽ chạy theo thứ tự mong muốn.
