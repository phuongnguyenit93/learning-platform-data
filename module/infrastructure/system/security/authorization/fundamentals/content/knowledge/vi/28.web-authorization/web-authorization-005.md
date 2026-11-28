# Static resource authorization: phân quyền tài nguyên tĩnh trên Web

Một ứng dụng SaaS cho phép tải hóa đơn PDF qua API **GET /api/invoices/I-101/download**. Endpoint này kiểm tra đăng nhập, vai trò và tenant rất kỹ. Tuy nhiên, khi người dùng mở công cụ mạng của trình duyệt, họ thấy file thực sự được tải từ **/uploads/invoices/I-101.pdf**. Nếu web server đang phục vụ thư mục uploads bằng static middleware công khai, kẻ gọi chỉ cần truy cập URL thứ hai để tải PDF **mà không phải đi qua authorization của API**.

Đó là lỗi **static resource authorization**: một tài nguyên có dữ liệu riêng tư lại được phục vụ như tài sản tĩnh công khai. Tài nguyên “tĩnh” chỉ nói rằng nội dung thường được đọc từ file hoặc object storage thay vì tạo mới ở từng request; **nó không nói tài nguyên đó được phép công khai**.

**Nguyên tắc chính:** Phân quyền tài nguyên tĩnh phải được thực thi ở **mọi đường thực tế trả bytes**: HTTP route, web server, CDN/edge, object storage, signed URL, image transformer, download proxy, worker và cache. Không có Permit hợp lệ theo **subject – action – resource – context**, hệ thống không được trả nội dung, metadata nhạy cảm hoặc URL còn khả năng tải dữ liệu trái quyền.

Bài thuộc chương **Web authorization** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết hợp Authentication vs Authorization, RBAC/ABAC, quyền cấp đối tượng, tenant isolation, server-side enforcement, policy management, audit và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **public static assets** và **private/protected static resources**, không dựa vào phần mở rộng file để quyết định quyền.
2. Giải thích vì sao URL bí mật, UUID khó đoán, CORS, HTTPS, CDN hoặc login của trang Web **không tự là authorization**.
3. Thiết kế decision theo **subject – action – resource – context** cho file, attachment, thumbnail, video, export và tài nguyên dẫn xuất.
4. Nhận diện đường bypass khi API được bảo vệ nhưng **express.static**, Nginx, CDN, bucket hoặc route legacy vẫn mở.
5. Thực thi quyền tại backend trước khi cấp stream, internal redirect hoặc signed download URL; không tin tenant/path/client-provided key.
6. Xử lý đúng HTTP **GET, HEAD, Range/206, conditional request/304**, status errors và cache semantics.
7. Bảo vệ **CDN cache key, edge policy, origin access, signed cookies/URLs** và giới hạn việc thu hồi link.
8. Ngăn path traversal, symlink, alias, content-type/HTML/SVG injection, file upload nguy hiểm và lộ metadata.
9. Bảo đảm file private vẫn private trong multi-tenant, share/ACL, export job, public publishing và derived resources.
10. Thiết kế audit, negative tests, response assertions và checklist triển khai an toàn.

## 2. Static resource authorization là gì?

**Static resource** là dữ liệu được lưu như một object hoặc file được phục vụ qua Web: CSS, JavaScript bundle, logo, ảnh, font, PDF, video, document attachment, CSV export, backup hoặc file hình thu nhỏ. Khác biệt quyết định đối với phân quyền là **mức độ công khai theo chính sách**.

| Loại tài nguyên | Ví dụ | Chính sách thường thấy |
|---|---|---|
| **Public application asset** | /assets/app.ab12.js, CSS, favicon | Public GET/HEAD, cache dài nếu immutable |
| **Public published media** | Ảnh sản phẩm đã được công bố | Public read theo trạng thái publish, nội dung không chứa dữ liệu riêng |
| **User-private attachment** | Hợp đồng, giấy tờ tùy thân, hóa đơn | AuthN + quyền trên object/tenant, field/classification |
| **Tenant-private report** | sales-report.pdf của T-ALPHA | Permission report:download trong T-ALPHA |
| **Shared object** | File được chia sẻ với người cụ thể | Share grant/ACL, expiry, audience và scope |
| **Export artifact** | CSV do job tạo | Quyền tạo export và quyền tải kết quả riêng |
| **Derived resource** | Thumbnail, preview, transcoded video | Kế thừa hoặc áp chính sách riêng từ nguồn |
| **Sensitive infrastructure artifact** | Backup, logs, key/config dump | Không phục vụ từ public static root; quyền vận hành riêng |
| **Publicly signed capability** | Link xem file không cần đăng nhập, nếu chính sách cho phép | Token/capability có scope, expiry, revoke và disclosure risk |

**Hai file cùng có đuôi .pdf có thể có quyền khác nhau.** Ngược lại, một HTML file chứa bản sao dữ liệu tenant vẫn nhạy cảm dù kỹ thuật phục vụ là static HTML.

### 2.1. “Static” không có nghĩa không đổi quyền

Nội dung file có thể không đổi nhưng **owner**, **tenant**, **visibility**, **share grants**, **role assignments**, **status** và **legal hold** thay đổi. Một URL từng được phép tải có thể phải bị chặn ngay sau revoke. CDN cache và signed URL cần hợp đồng freshness phù hợp.

### 2.2. Phân biệt authentication và authorization

- **Authentication (AuthN):** Người gọi có phải U-17 không? Token/session có còn hợp lệ không?
- **Authorization (AuthZ):** U-17 có quyền **attachment:download** trên file F-101 của T-ALPHA theo policy không?
- **File delivery:** Web server/CDN/storage có thực sự chỉ trả bytes sau khi quyền đã được thực thi không?

Một session đăng nhập hợp lệ không cho phép tải mọi file có thể đoán URL.

### 2.3. Vì sao “đã có HTTPS” chưa đủ?

HTTPS bảo vệ dữ liệu trên đường truyền, không quyết định **ai** được phép xem file. CORS điều khiển một số hành vi đọc response từ JavaScript khác origin, không ngăn người dùng tải URL qua browser/curl. UUID khó đoán giảm khả năng khám phá ID nhưng không thay quyền cấp đối tượng.

## 3. Tình huống xuyên suốt: SaaS có hai tenant

Giả sử dịch vụ tài liệu có hai tenant.

| Principal | Quyền/quan hệ |
|---|---|
| **U-17 / An** | ProjectEditor của T-ALPHA/P-10 |
| **U-29 / Bình** | ProjectViewer của T-ALPHA/P-20 |
| **U-34 / Chi** | TenantAuditor của T-ALPHA, chỉ được xem audit phù hợp |
| **U-70 / Dũng** | ProjectEditor của T-BETA/P-90 |
| **export-worker** | Workload tạo export theo scope và job đã được phép |

Tài nguyên:

| File ID | Tenant | Nguồn | Visibility | Owner | Classification |
|---|---|---|---|---|---|
| **F-101** | T-ALPHA | D-101/P-10 | private | U-17 | internal |
| **F-102** | T-ALPHA | D-102/P-20 | private | U-29 | confidential |
| **F-201** | T-BETA | D-201/P-90 | private | U-70 | internal |
| **F-P01** | public | Product cover image | public | publisher | public |

Giả định rule:

- U-17 được tải F-101 nếu có **attachment:download** và object policy cho phép.
- U-17 **không được** tải F-102 chỉ vì cùng tenant nếu không có share/project permission.
- U-17 không được tải F-201 của tenant B.
- File private **không được** đặt dưới đường web root công khai.
- F-P01 có thể phục vụ từ public CDN nếu nội dung đã được kiểm tra công bố.
- Preview, thumbnail và bản export từ F-102 không tự trở thành public.
- Permission **document:read** có thể khác **attachment:download**: policy phải quy định quan hệ rõ.

### 3.1. Yêu cầu từ client và dữ liệu có thẩm quyền

Client có thể gửi:

~~~http
GET /api/tenants/T-ALPHA/attachments/F-101/download HTTP/1.1
Authorization: Bearer <TEST_ACCESS_TOKEN>
~~~

Server phải kiểm tra **verifiedTenant** theo AuthN/membership và metadata F-101 từ database đáng tin. **F-101**, **T-ALPHA** ở URL chỉ là selector. Không dùng request path để suy caller có quyền.

## 4. Threat model: nơi file có thể bị lộ

Một luồng tải file thường có nhiều đường:

~~~mermaid
flowchart TD
  U["User / Browser / Script"] --> API["Download API: AuthN / PEP"]
  U --> PUB["Public static URL"]
  U --> CDN["CDN / Edge cache"]
  API --> PDP["PDP + PIP: AuthZ object / tenant"]
  PDP --> ORIGIN["Private origin or storage"]
  PUB --> ORIGIN
  CDN --> ORIGIN
  ORIGIN --> BYTES["File bytes / metadata / Range response"]
~~~

Nếu đường **Public static URL → Origin** hoặc **CDN → Origin** không được kiểm soát, API PEP có thể bị bỏ qua hoàn toàn.

| Đường | Rủi ro chính | Hàng rào cần kiểm tra |
|---|---|---|
| Web server static root | Direct GET không AuthZ | Public root chỉ chứa asset công khai |
| Express/static middleware | Private uploads được mount | Route private có authz trước serve |
| Nginx alias/try_files | Internal path bị truy cập trực tiếp | Internal-only location + source trusted |
| CDN distribution | File private bị cache/public URL | Edge auth hoặc short-lived capability; origin locked |
| S3/object bucket | Public ACL/policy hoặc static website endpoint | Block public access, trusted service access |
| Signed URL | Link bị chia sẻ/log, tồn tại đến expiry | Narrow scope, TTL, revocation contract |
| Thumbnail/preview | Biến file private thành URL public | Derived object policy + cache isolation |
| Range/HEAD/304 | Phát bytes/metadata qua method phụ | Guard trên mọi representation |
| Search/list/manifest | Lộ key/path, filename, counts | Collection/metadata permission |
| Export job | File được tạo rồi đặt public bucket | Output access riêng, expiry, cleanup |
| Backup/logs | Vô tình ở web root | Khác domain/root; inventory secret scanning |
| SPA fallback | Route private trả asset hoặc prebuilt data | Shell public; API/data private |

### 4.1. Đường trực tiếp nguy hiểm hơn giao diện

Người dùng chỉ thấy nút Download nếu UI xét quyền, nhưng **direct URL** là một request độc lập. Hãy test với browser, curl, HTTP HEAD, Range, API khác, CDN host và object storage URL.

### 4.2. CORS/CSP/Referrer-Policy không thay permission

- **CORS:** Không ngăn một URL public bị tải trực tiếp hoặc từ máy chủ khác.
- **CSP:** Giảm một số rủi ro thực thi nội dung/script, không quyết định quyền tải file.
- **Referrer-Policy:** Giảm khả năng URL nhạy cảm bị truyền qua Referer, không thu hồi link.
- **Cookie SameSite/CSRF token:** Có vai trò chống thao tác từ browser trong bối cảnh phù hợp, không cấp quyền object.
- **Cache-Control:** Kiểm soát cache, không thay kiểm tra người gọi ở origin.

Những biện pháp này bổ sung cho authorization, không phải vật thay thế.

## 5. Subject – action – resource – context cho file

Một policy phù hợp với module:

| Thành phần | Thuộc tính | Nguồn đáng tin |
|---|---|---|
| Subject | userId/workloadId, role, membership, enabled | AuthN + IAM/PIP |
| Action | attachment:read_metadata, attachment:download, preview:read, export:download | Action catalog |
| Resource | fileId, tenantId, documentId, owner, project, classification, status | Metadata DB/storage registry |
| Context | verifiedTenant, share grants, expiry, purpose, policyVersion, device assurance | PIP/verified request |
| Decision | Permit/Deny/NotApplicable/Indeterminate, obligations | PDP |
| Enforcement | File stream, signed URL, internal redirect, response headers | PEP |
| Outcome | DataReleased, Blocked, Failed, Partial | Domain/network/audit evidence |

Một policy minh họa:

~~~text
PERMIT attachment:download IF
  authenticated subject is enabled
  AND resource exists in verified tenant
  AND resource.status == available
  AND resource.visibility == private
  AND subject has scoped download permission
  AND (
      subject is authorized project member
      OR subject has a valid resource-specific share grant
      OR a separately approved administrative access policy applies
  )
  AND file classification and field/redaction rules permit full bytes
  AND no explicit Deny or tenant suspension applies
  AND policy and attributes satisfy freshness requirements
ELSE DO NOT PERMIT
~~~

Với resource public, **chính sách publication** xác nhận object có trạng thái public và đủ điều kiện phục vụ public. Không dùng rule “mọi .jpg đều public”.

### 5.1. Permission theo chức năng và theo đối tượng

Permission **attachment:download** không tự cho phép tải tất cả attachments. Phải đánh giá tenant, project, owner, share ACL và classification. Ngược lại, quyền **document:read** không tự suy ra quyền xem original attachment nếu sản phẩm tách preview và download.

### 5.2. Metadata cũng là tài nguyên cần phân quyền

Ngay cả khi không trả bytes, **filename, MIME, size, checksum, owner, upload timestamp, folder path, thumbnail** có thể chứa thông tin riêng tư. HEAD và listing thường lộ một phần metadata. Bảo vệ **metadata:read** theo policy; không mặc định HEAD luôn public vì response không có body.

### 5.3. Obligations và biến thể

Một decision có thể Permit preview nhưng yêu cầu **redacted PDF**, watermark hoặc giới hạn độ phân giải. PEP không được trả file gốc rồi dựa vào frontend để che. Nếu variant/transform bắt buộc không sẵn sàng, **không fallback về original**.

## 6. Kiến trúc PEP, PDP, PIP và PAP

| Thành phần | Vai trò khi tải file |
|---|---|
| **PEP** | API, edge authorization layer, download proxy, storage broker chặn request |
| **PDP** | Đánh giá permission theo subject/action/resource/context |
| **PIP** | IAM roles, tenant membership, file owner, ACL, share status, classification |
| **PAP** | Quản trị policy, publication rules, expiry, admin exceptions, version |
| **Origin/storage** | Lưu bytes private, chỉ nhận truy cập theo luồng đáng tin |
| **Audit pipeline** | Ghi decision và outcome có correlation, không làm thay authorization |

~~~mermaid
sequenceDiagram
  participant C as Browser
  participant A as Download API PEP
  participant P as PDP / PIP
  participant M as File metadata DB
  participant S as Private object storage
  participant X as Audit
  C->>A: GET /attachments/F-101/download
  A->>A: Verify AuthN, resolve tenant
  A->>M: Load metadata by tenant + file ID
  M-->>A: File owner/project/status/storage ref
  A->>P: Decide attachment:download
  P-->>A: Permit with context/obligations or Deny
  alt Permit and obligations enforceable
    A->>S: Read trusted storage key / version
    S-->>A: File stream
    A-->>C: Authorized bytes
    A->>X: Release outcome / decision audit
  else Deny or unavailable
    A-->>C: 403/404/503, no bytes
    A->>X: Blocked decision audit
  end
~~~

**Lưu ý:** Khi stream gặp lỗi sau khi headers đã gửi, không được ghi thành “download hoàn tất” chỉ vì PDP Permit. Audit outcome cần semantic **start/bytes_sent/complete/client_aborted** thích hợp.

### 6.1. Gateway có cần biết owner không?

Gateway hữu ích để xác thực token, rate limit, lọc route và đôi khi gọi coarse PDP. Nhưng object owner/tenant/classification thường nằm tại domain data service. Chỉ dựa vào gateway để authorize file private thường không đủ, trừ khi chính edge có truy cập context/policy đáng tin với freshness được bảo đảm.

### 6.2. Nhiều PEP, một rule có ngữ nghĩa chung

API có thể kiểm quyền rồi proxy stream; CDN edge có thể xác minh signed cookie; origin buộc chỉ nhận request từ edge hoặc service. Đây không phải ba bộ rule tùy ý. Phải có **contract chung** bảo đảm mọi đường đến bytes có authorization tương đương hoặc hẹp hơn.

## 7. Phân loại public và private trước khi triển khai

Không nên dùng một thư mục uploads duy nhất cho cả public và private.

### 7.1. Public build assets

CSS, JS bundle, icon và font được build để ai cũng tải thường có thể dùng:

~~~text
/public/assets/app.4f8a2.js
/public/assets/theme.8d2f0.css
/public/favicon.ico
~~~

Các tên có content hash hỗ trợ caching lâu vì đổi nội dung sẽ đổi URL. Chúng **không được chứa tenant secrets, API keys, dữ liệu cấu hình riêng tư hoặc build-time customer data**. API key công khai chỉ nên là loại được thiết kế công khai; secret không nằm trong client bundle.

### 7.2. Private uploads và exports

Private attachments nên ở storage root/bucket **không thể tải trực tiếp bằng public URL**:

~~~text
private://tenant/T-ALPHA/objects/random-key-101
private://tenant/T-BETA/objects/random-key-201
~~~

Các chuỗi này là **storage locator minh họa**, không phải link client được dùng. Khi triển khai, tenant/key phải do server tạo/verify; không đặt niềm tin vào prefix theo tên folder. Public bucket và private bucket có chính sách riêng, IAM credentials tách biệt khi phù hợp.

### 7.3. Published media là một trạng thái có policy

Một file private có thể được xuất bản công khai sau approval. Điều kiện **publish** cần permission riêng, kiểm tra classification/owner/tenant và đối tượng được công bố. Việc chuyển trạng thái public là hành động cấp quyền có tác động rộng, cần audit và khả năng unpublish/cache invalidation.

### 7.4. Không tự động suy public từ định dạng

SVG có thể là ảnh nhưng chứa nội dung/script nguy hiểm tùy cách phục vụ; PDF/HTML có thể chứa dữ liệu bí mật. **Content type dùng để phục vụ an toàn, không phải authorization source**.

## 8. Những đường static serving thường gây bypass

### 8.1. Express static mount không phù hợp cho private files

~~~ts
// SAI nếu uploads chứa file tenant/private.
app.use("/uploads", express.static("/srv/app/uploads"));
~~~

Route này có thể trả bytes mà **không** qua kiểm tra RBAC/ABAC trên object. Đặt middleware auth ở route download khác không bảo vệ mount trên. Việc middleware chạy trước/sau và path alias cũng ảnh hưởng: cần test request thực.

### 8.2. Cấu hình Nginx location công khai

~~~nginx
# SAI nếu đường này trỏ đến file private.
location /attachments/ {
    alias /srv/private-attachments/;
}
~~~

Một request **GET /attachments/F-201.pdf** có thể tải trực tiếp. Để dùng Nginx an toàn, cần thiết kế internal-only location hoặc edge check tương đương; chỉ gắn header không làm location private.

### 8.3. Public object storage URL

Một bucket/file có ACL public-read hoặc static website hosting có thể bỏ qua mọi AuthZ của backend. Nên chặn public access cho private objects, cấu hình bucket policy/service identity và không phát URL static origin công khai.

### 8.4. “API trả 302 đến một URL private” có thể không private

Nếu URL đích là object public hoặc signed link sống quá lâu, authorization ban đầu có thể bị chuyển thành bearer capability có thể chia sẻ. Phải thiết kế cụ thể **thời hạn, audience, path/method binding, revocation và leakage**.

### 8.5. SPA fallback và dữ liệu dựng sẵn

SPA có thể trả **index.html** công khai cho mọi route; điều đó có thể bình thường nếu shell chỉ chứa mã client. Tuy nhiên, **pre-rendered JSON/HTML chứa dữ liệu người dùng** không được nằm trong public asset tree. Route client-side không thể bảo vệ static file mà server trả trực tiếp.

## 9. Quy tắc thiết kế API tải file riêng tư

Một API backend nên đi qua các bước:

1. AuthN subject/workload bằng credential đáng tin.
2. Resolve tenant từ membership/session/delegation; đường URL chỉ là lựa chọn.
3. Query metadata file trong tenant; không trả metadata chưa được phép.
4. Đánh giá **attachment:download** theo subject/action/resource/context.
5. Xác minh Permit còn hiệu lực và các obligations (variant, watermark, field).
6. Dùng **server-side storageKey** để mở bytes; không nhận raw file system path từ client.
7. Đặt response headers an toàn, cache policy phù hợp, chỉ trả bytes được phép.
8. Xử lý stream error/abort, Range/HEAD/conditional request qua cùng authorization.
9. Audit decision/outcome và điều phối retry/idempotency khi cần.
10. Đảm bảo origin **không có đường trực tiếp công khai**.

### 9.1. API không phải thư mục file

Thay vì **/private-files/T-ALPHA/contracts/2026.pdf**, nên dùng resource ID logic:

~~~http
GET /api/tenants/T-ALPHA/attachments/F-101/content HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
~~~

Backend tự ánh xạ F-101 sang key vật lý đã lưu và kiểm tra tenant/object. ID có thể là UUID, nhưng **UUID không phải permission**.

### 9.2. Không trả file gốc nếu chỉ được preview

Nếu policy cho preview ở chất lượng thấp/redacted, hãy phục vụ variant đã kiểm chứng và lưu audit variant ID. Nếu không tạo được preview, Deny/blocked theo contract; không tự trả original.

### 9.3. Tránh rò rỉ qua lỗi

Đối với caller ngoài tenant, có thể trả 404 nhất quán để tránh tiết lộ tồn tại file. Với caller có scope nhưng bị cấm action, 403 có thể hữu ích. Phải thống nhất error contract và không lộ filename/owner/size trong error.

## 10. TypeScript/Express: một PEP tải file tại server

Giả sử ứng dụng có dịch vụ sau:

- **requireAuthentication:** xác thực actor, không đọc actorId từ body.
- **resolveVerifiedTenant:** đối chiếu tenant path với membership/delegation và chính sách.
- **fileRepository.findMetadataWithinTenant:** đọc metadata dưới tenant thực, bao gồm owner, parent document, project, classification, status, version và storage locator.
- **authorization.decide:** PDP đánh giá attachment:download theo object.
- **privateFileResponder.respond:** chỉ mở file trong private storage bằng locator do server quản lý, hỗ trợ GET/HEAD/Range/conditional request **sau khi được Permit**.
- **audit:** ghi decision và kết quả đọc với contract durability.

~~~ts
type Subject = {
  id: string;
  kind: "user" | "workload";
  enabled: boolean;
};

type FileMetadata = {
  id: string;
  tenantId: string;
  documentId: string;
  projectId: string;
  ownerUserId: string;
  classification: string;
  status: "available" | "quarantined" | "deleted";
  version: number;
  storageObjectKey: string; // Được server tạo và giữ private.
  storageObjectVersion: string;
  mimeType: string;
};

type AuthzDecision = {
  effect: "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
  decisionId: string;
  policyVersion: string;
  reasonCode: string;
  requiredVariant?: "original" | "redacted-preview";
};

app.get(
  "/api/tenants/:tenantKey/attachments/:id/content",
  requireAuthentication,
  async (req, res) => {
    const actor = req.principal as Subject;
    if (!actor.enabled) return res.sendStatus(403);

    let tenant: { id: string } | null;
    try {
      tenant = await resolveVerifiedTenant(actor, req.params.tenantKey);
    } catch {
      return res.status(503).json({ code: "TENANT_RESOLUTION_UNAVAILABLE" });
    }
    if (!tenant) return res.sendStatus(404);

    let file: FileMetadata | null;
    try {
      file = await fileRepository.findMetadataWithinTenant({
        tenantId: tenant.id, fileId: req.params.id
      });
    } catch {
      return res.status(503).json({ code: "FILE_METADATA_UNAVAILABLE" });
    }
    if (!file) return res.sendStatus(404);

    let decision: AuthzDecision;
    try {
      decision = await authorization.decide({
        subject: actor,
        action: "attachment:download",
        resource: file,
        context: { verifiedTenantId: tenant.id, requestId: req.requestId }
      });
    } catch {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (decision.effect !== "Permit") {
      await audit.recordBlockedBestEffort({
        actorId: actor.id, fileId: file.id,
        tenantId: tenant.id, decisionId: decision.decisionId,
        reasonCode: decision.reasonCode
      });
      return decision.effect === "Indeterminate"
        ? res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" })
        : res.sendStatus(403);
    }

    if (!deliveryPolicy.canEnforce(decision, file)) {
      return res.status(503).json({ code: "DELIVERY_OBLIGATION_UNAVAILABLE" });
    }

    // Helper bắt buộc kiểm storage key/version, private origin,
    // variant, MIME, no-store và response semantics an toàn.
    // Không cho client truyền storageObjectKey hay absolute path.
    return privateFileResponder.respond({
      req, res, actor,
      tenantId: tenant.id,
      file,
      requiredVariant: decision.requiredVariant ?? "original",
      decisionId: decision.decisionId
    });
  }
);
~~~

**Đây là code kiến trúc minh họa, không chạy độc lập.** Đoạn route chỉ khai báo GET; muốn hỗ trợ HEAD và Range cần thiết kế rõ trong **privateFileResponder** và cấu hình router để **không có một HEAD route khác bypass**. Helper phải dùng storage service credential giới hạn, ràng object version/tenant và áp cache policy. Nếu policy thay đổi trong quá trình mở stream, phải tuân theo revocation/freshness contract; route check một lần trước stream không tự bảo đảm quyền nhất quán mãi.

### 10.1. Điều cần kiểm trong privateFileResponder

| Điều kiện | Cách xử lý |
|---|---|
| Storage locator | Chỉ từ metadata server, không từ path/body |
| Object version | Đối chiếu metadata/version nếu yêu cầu, không phát bản thay thế trái policy |
| Variant | Original/preview/redacted đúng obligations |
| Method | GET/HEAD/Range/304 đều đi qua AuthZ |
| Headers | Content-Type allowlist, nosniff, Content-Disposition an toàn |
| Cache | no-store hoặc contract riêng của edge |
| Stream error | Không ghi success khi stream failed/aborted |
| Access log | actor, file ID, action, tenant, decision ID; không log token |
| Deny | Không mở object stream hoặc trả byte nào |
| Origin | Không có đường public đi thẳng vào private object |

### 10.2. Vì sao không nên dùng raw path?

Đoạn mã dạng sau rất nguy hiểm:

~~~ts
// SAI: User điều khiển đường dẫn file vật lý.
app.get("/download", (req, res) => {
  res.sendFile(String(req.query.path));
});
~~~

Client có thể thử path traversal hoặc lộ file ngoài intended root. Dù thư viện có option giới hạn root, việc cho client chọn đường file vẫn khó gắn policy tenant/owner/document. Hãy dùng **fileId logic → metadata từ DB → storageObjectKey nội bộ**.

### 10.3. Helper phải xử lý lỗi trước và sau headers

Nếu storage trả 404 sau Permit do object mất, response phải là lỗi phù hợp và audit phân biệt **AUTHORIZED_BUT_NOT_FOUND** với **DELIVERED**. Nếu stream fail sau khi đã gửi một phần response, không thể chuyển nó thành 403 chuẩn; đóng kết nối, ghi partial outcome/bytes count và có logic retry riêng, không nhận là tải thành công.

### 10.4. Không mở quyền từ exception

~~~ts
// SAI: Lỗi PDP cho phép tải.
let allowed = false;
try {
  allowed = await checkFileAccess(actor, file);
} catch {
  allowed = true;
}
if (allowed) streamFile(file);
~~~

Khi PIP/PDP không đủ căn cứ, PEP phải **fail closed**. Trả 503 hoặc trạng thái tương ứng, không tự chuyển timeout thành Permit.

## 11. SQL: metadata, tenant, owner và file version

Một schema PostgreSQL có thể dùng composite key để buộc file thuộc đúng tenant/document.

~~~sql
CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  status text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE file_objects (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  document_id uuid NOT NULL,
  uploaded_by uuid NOT NULL,
  storage_object_key text NOT NULL,
  storage_object_version text NOT NULL,
  classification text NOT NULL,
  visibility text NOT NULL
    CHECK (visibility IN ('private', 'shared', 'public')),
  state text NOT NULL
    CHECK (state IN ('quarantined', 'available', 'deleted')),
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents(tenant_id, id)
);

CREATE UNIQUE INDEX file_object_locator
  ON file_objects(storage_object_key, storage_object_version);
~~~

Việc giữ **storage_object_key** ở bảng nội bộ không có nghĩa nó được dùng làm permission. Nếu key biết được mà bucket public thì ranh giới quyền đã thất bại. Nên dùng locator không chứa PII, có quy trình xóa và không tái sử dụng bất cẩn.

### 11.1. Tenant-scoped metadata lookup

~~~sql
SELECT
  f.tenant_id, f.id, f.document_id, f.storage_object_key,
  f.storage_object_version, f.classification, f.visibility,
  f.state, f.version,
  d.owner_user_id, d.project_id, d.status AS document_status
FROM file_objects AS f
JOIN documents AS d
  ON d.tenant_id = f.tenant_id
 AND d.id = f.document_id
WHERE f.tenant_id = :verified_tenant_id
  AND f.id = :file_id;
~~~

Đây là **metadata lookup để PDP đánh giá**, không phải authorization tự đủ. Không trả storage_object_key về client. Để tránh lộ dữ liệu nếu query logging/trace, giới hạn người được xem raw SQL parameters và metadata nhạy cảm.

### 11.2. Object-level và share permission

Một user có permission trong tenant nhưng không nằm trong project có thể không được xem file. Quan hệ **document owner**, **project membership** hoặc **file share grant** là đầu vào PIP. Cách phối hợp permission cần tránh lẫn **document:read** với **file:download**. Với public/share, có rule riêng và explicit Deny khi tenant suspended hoặc resource quarantined.

### 11.3. Visibility change là thay đổi quyền

Chuyển file từ private sang public là hành động nhạy cảm: cần action **file:publish**, actor được quyền, audit và invalidate CDN/cache. Chỉ UPDATE visibility bằng API update metadata chung có thể tạo đường leo thang quyền. File bị chuyển sang private có thể vẫn tồn tại trong public CDN đến khi bị purge/expiry; phải thiết kế contract.

### 11.4. RLS là defense in depth

PostgreSQL RLS với **tenant_id** có thể giảm lỗi query cross-tenant, nhưng không bảo vệ object storage URL, CDN hay file gốc. DB role app cần least privilege, không dùng superuser/BYPASSRLS cho request thường; RLS không tự kiểm tra share/field/action. Nếu dùng transaction-local tenant setting, phải kiểm connection pooling, worker và migration.

## 12. Nginx internal redirect: phục vụ bytes mà không mở URL công khai

Với file local lớn, backend có thể kiểm AuthZ rồi nhờ Nginx phục vụ bytes qua **X-Accel-Redirect**. Cấu hình ví dụ:

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.invalid;

    # Location này KHÔNG được truy cập trực tiếp bởi client.
    location /_private_media/ {
        internal;
        alias /srv/private-media/;
    }

    location /api/attachments/ {
        proxy_pass http://app-backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Sau khi backend xác minh actor/action/fileId/tenant/object/obligations, nó có thể trả internal redirect:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_private_media/opaque-verified-storage-name
Content-Type: application/pdf
Content-Disposition: attachment; filename="download.pdf"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
~~~

**Điểm bắt buộc:**

1. **internal** trên Nginx chặn request trực tiếp đến /_private_media/.
2. Backend chỉ tạo đường redirect từ **storage locator đã xác minh**, không nối filename/tenant path từ client.
3. Đường internal không được có path traversal, decoded dot segments, symlink thoát root hoặc path alias không kiểm soát.
4. Nginx phải được cấu hình đọc đúng file private; không có static location thứ hai công khai cùng root.
5. Header/content type/filename/variant được xác minh bởi backend, không lấy thô từ tên file do user upload.
6. Cấu hình CDN/proxy bên ngoài không được bypass bước API.
7. Worker và service credentials không được tùy ý gửi internal redirect đến file ngoài scope.
8. Audit gắn với decision và việc Nginx phục vụ response; nếu chỉ biết redirect đã được cấp, không tự coi download hoàn tất.

**Giới hạn:** Ví dụ Nginx chưa bao gồm TLS certificate, trusted proxy chain, upload protection hoặc hardened filesystem. Cần thiết kế ingress và storage permissions theo môi trường thật.

### 12.1. X-Accel-Redirect khác redirect HTTP 302

**X-Accel-Redirect** là header backend gửi để web server thực hiện **internal redirect**. Client không nhận một public URL storage có thể mở lại tự do. HTTP **302 Location** đưa browser đến URL khác; nếu đích public hoặc bearer signed URL, cần tính riêng thời hạn, chia sẻ và cache.

### 12.2. File thực không nằm cùng server

Nếu object storage ở cloud, backend có thể stream qua proxy, dùng private origin proxy hoặc cấp presigned URL ngắn hạn theo policy. Không buộc phải copy toàn bộ file về đĩa web server để phân quyền; chọn kiến trúc phù hợp độ lớn file và yêu cầu revoke.

## 13. HTTP GET, HEAD, Range, 206, 304 và cache validators

Một file được download bằng nhiều dạng HTTP request. **Authorization phải áp dụng trước khi phục vụ bất kỳ representation hoặc metadata nào**.

| Request/response | Ý nghĩa | Điểm cần bảo vệ |
|---|---|---|
| **GET** | Trả toàn bộ bytes | Quyền download trên object |
| **HEAD** | Trả header không body | Quyền đọc metadata; không tiết lộ size/ETag trái scope |
| **Range GET** | Trả một hoặc nhiều đoạn bytes, thường 206 | Cùng quyền trên file gốc và version |
| **If-Range** | Chỉ Range nếu validator phù hợp | Không bypass guard khi validator match |
| **If-None-Match** | Có thể trả 304 | AuthZ phải chạy trước 304 |
| **If-Modified-Since** | Conditional cache request | Không biến cached response thành quyền |
| **ETag/Last-Modified** | Validator cho version/representation | Có thể tiết lộ tồn tại/version |
| **Content-Disposition** | Attachment/inline và filename | Filename phải được xử lý an toàn |
| **Content-Range** | Phạm vi byte được trả | Không lộ size ngoài quyền |
| **Accept-Ranges** | Chỉ báo hỗ trợ range | Không tự mở quyền |

### 13.1. HEAD không phải cách “xem trước miễn phí”

Kẻ không được phép tải F-201 có thể chỉ gửi HEAD để đo size và ETag, suy file tồn tại. Nếu metadata có giá trị bảo mật, HEAD phải qua authorization tương ứng. Việc Express hoặc web server tự sinh HEAD từ GET handler cần test thực tế để không có route khác bypass.

### 13.2. Range/206 vẫn trả dữ liệu thật

Một request **Range: bytes=0-1023** vẫn trả 1024 byte đầu file; nếu thiếu guard có thể bị lặp nhiều Range để tải toàn bộ. File video hoặc PDF viewer thường dùng Range, nên cần hỗ trợ đúng mà không nới quyền. Multi-range và multipart responses cũng thuộc scope.

### 13.3. 304 chưa chắc vô hại

**HTTP 304 Not Modified** có thể cho browser dùng cached body từ lần trước. Server phải authorize trước khi quyết định 304, và private cache phải partition/invalidated theo policy. Nếu grant bị revoke, không trả 304 chỉ vì ETag chưa đổi. Browser cache có thể đã giữ file cũ; quyền bị revoke không thể xóa mọi bản sao user từng nhận.

### 13.4. Cách xây dựng response cho private file

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="statement.pdf"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Vary: Authorization, Cookie
~~~

Header ở đây là **gợi ý cấu hình**, không phải công thức áp cho mọi response. Khi **no-store**, không nên mặc định Vary làm cache lưu được; Vary chỉ diễn tả sự khác biệt representation trong các cache có thể lưu. Nếu có CDN edge auth và cache nội bộ được chấp thuận, phải thiết kế riêng thay vì copy no-store và hy vọng CDN vẫn cache.

### 13.5. ETag và đối tượng dẫn xuất

Cùng một file có nhiều variant (original, redacted, watermarked) nên có validator tách biệt. Một ETag của original không áp cho redacted preview. Nếu watermark chứa actor ID, caching phải có binding actor hoặc tắt cache shared để không trả watermark của người khác.

### 13.6. Compression và byte ranges

Một số proxy xử lý gzip/br, Range và ETag khác nhau theo representation. Không cho cách chọn Accept-Encoding hoặc Range bypass authorization; test 200/206/304 và headers thực trên toàn chain, không chỉ test controller unit.

## 14. CDN: public assets khác private responses

CDN tối ưu cache content, nhưng nếu cache private file dưới một khóa quá rộng, người B có thể nhận response của A.

### 14.1. Public immutable assets

Public CSS/JS fingerprinted có thể dùng:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Chỉ khi nội dung thực sự **công khai và bất biến theo URL**. Một URL hash dài hạn không nên được dùng cho file private chỉ vì nó khó đoán.

### 14.2. Private downloads: an toàn mặc định

Với file private, lựa chọn đơn giản nhất là **không cache tại shared CDN** và kiểm quyền tại backend mỗi lần tải. Có thể dùng **Cache-Control: private, no-store** nếu yêu cầu không lưu trên browser/proxy; đồng thời cấu hình CDN tương ứng. Không dựa duy nhất vào Cache-Control do origin trả nếu CDN có rule override.

### 14.3. Cache key không được loại bỏ identity/context quan trọng

Một cache key chỉ theo:

~~~text
/path/attachments/F-101.pdf
~~~

có nguy cơ serve kết quả đã được authorize cho actor A sang B. Tùy kiến trúc có thể partition theo identity/scope hoặc thiết kế **edge auth chạy cho mọi request trước cache hit**, sau đó cache bytes chung ở tầng không bị truy cập trực tiếp. Cần đánh giá kỹ:

- CDN có xác thực **trước** tra cache và serve cache hit không?
- Origin có chặn bypass từ domain/hostname khác không?
- Cache key có gắn đúng object version/variant/tenant không?
- Có cache error 200/403/404 không và có lộ private metadata không?
- Có thể revoke signed cookie, account hoặc link trong cửa sổ phù hợp không?
- Query parameters/token được xử lý thế nào và có bị bỏ khỏi cache key bất cẩn không?

### 14.4. Edge authorization vẫn cần origin protection

Nếu CDN xác thực nhưng object storage cho public anonymous GET, kẻ gọi có thể bỏ qua CDN và truy cập origin. Origin phải chỉ cho trusted edge/service identity, hoặc object là private và CDN dùng origin access mechanism phù hợp. Không coi domain khó đoán hoặc IP allowlist đơn lẻ là chính sách object authorization.

### 14.5. Cache invalidation sau unpublish/revoke

Khi public file được chuyển thành private, cần vô hiệu hóa URL/cached bytes ở tất cả bề mặt trong scope: CDN, app cache, image transformer, thumbnails và signed URLs theo contract. **Purge không bảo đảm xóa bản sao đã tải xuống máy client**; chính sách truyền thông và dữ liệu nên tính đến giới hạn đó.

## 15. Signed URLs, signed cookies và capability-based access

Một presigned URL cấp quyền tải object trong khoảng thời gian và phạm vi nhất định. Nó có thể hữu ích vì backend không phải stream file lớn, nhưng **URL là bearer capability**: ai có URL thường có thể dùng nó cho đến khi không còn hợp lệ theo cơ chế ký/expiry/revocation.

### 15.1. Flow cấp signed download

~~~mermaid
sequenceDiagram
  participant U as Browser
  participant A as Download broker API
  participant P as PDP
  participant S as Private storage/CDN
  U->>A: Request signed download for F-101
  A->>P: Check actor, tenant, object, action, share
  P-->>A: Permit with obligations
  A->>A: Generate narrow, short-lived capability
  A-->>U: Signed URL or controlled cookie
  U->>S: GET signed object/version
  S->>S: Validate signature, expiry and scope
  S-->>U: Authorized bytes if valid
~~~

**Hai lần kiểm tra có mục đích khác nhau:** broker kiểm tra quyền **tại thời điểm cấp capability**; storage/CDN xác minh **capability ở thời điểm sử dụng**. Nếu policy đòi revoke gần tức thời, signed URL offline TTL dài có thể không phù hợp.

### 15.2. Những thuộc tính nên ràng buộc

| Thuộc tính | Vì sao cần |
|---|---|
| Object ID/key và version | Không áp chữ ký cho file khác/phiên bản khác |
| Operation/HTTP method | GET không biến thành PUT/DELETE |
| Expiry ngắn | Giới hạn thời gian link bị lộ |
| Audience/host, khi hệ thống hỗ trợ | Không tái dùng trên endpoint khác |
| Tenant/scope/variant, khi capability scheme hỗ trợ | Không mở rộng quyền ngoài quyết định |
| Content type/disposition, khi cần và được ký | Không thay representation ngoài policy |
| Revocation/nonce/state, nếu thiết kế yêu cầu | Hạn chế replay và thu hồi |
| Key ID và rotation | Quản lý khóa ký an toàn, tránh key cố định |
| Audit issuance/use | Phân biệt link được cấp với bytes đã nhận |

Không phải hệ thống presigning nào hỗ trợ tất cả trường như claims độc lập. **Không tự tuyên bố có audience/user binding** nếu hệ thống chỉ ký method/path/expiry. Hợp đồng phải dựa trên khả năng provider thực tế.

### 15.3. Signed URL không mặc nhiên dùng một lần

Một URL ký hợp lệ thường có thể tải nhiều lần trong thời hạn. Để dùng một lần hoặc revoke từng URL ngay, cần stateful gateway/nonce store hoặc capability format có kiểm tra server-side phù hợp; không thể mặc định chỉ dùng chữ ký + expiry đã chống replay.

### 15.4. Signed URL có thể bị lộ

- Browser history, clipboard, log reverse proxy/CDN.
- Referer khi nhúng/link tới domain khác.
- Analytics/crash reports hoặc URL instrumentation.
- Ticket hỗ trợ, screenshot, chat/email chuyển tiếp.
- Proxy/cache logs hoặc link preview bot.
- Người nhận tự chia sẻ cho người thứ ba.

Dùng HTTPS, TTL ngắn, policy referrer/no-referrer phù hợp, hạn chế log query signature, và không đặt token dài hạn trong URL. Với dữ liệu cực nhạy cảm, **download broker xác thực theo phiên** thường phù hợp hơn bearer link dễ chuyển tiếp.

### 15.5. Revoke một link đã được cấp

Có những cách: object/key version thay đổi, xóa object, thay key ký, revoke token trong stateful broker, chặn policy tại edge hoặc chờ hết TTL. Mỗi cách có tác động khác nhau. **Không khẳng định có thể revoke tức thì mọi presigned URL** nếu storage tự xác thực chữ ký mà không kiểm trạng thái grant sau khi cấp.

### 15.6. Signed cookies

CDN signed cookies có thể cho truy cập một nhóm paths trong phiên ngắn. Cần path/audience policy chặt, cookie Secure/HttpOnly/SameSite thích hợp, origin protection và kiểm tra scope. Một wildcard path như **/tenant/*/** nếu không bind tenant đúng có thể mở quá nhiều files.

## 16. Path traversal, canonicalization và symlink

Path traversal không chỉ xảy ra với URL **../** rõ ràng. Hệ thống có thể có:

- Encoded dot segments và double decoding.
- Khác biệt chuẩn hóa giữa CDN, proxy, web server và ứng dụng.
- Backslash/forward slash trên hệ điều hành khác nhau.
- Unicode normalization và filename collision.
- Symlink hoặc mount đi ra ngoài private root.
- Relative path lấy từ query parameter.
- Path alias hoặc legacy route trỏ tới cùng thư mục khác chính sách.

### 16.1. Đừng cố “sanitization” string là hàng rào duy nhất

Cách phòng ngừa mạnh hơn: **client chỉ cung cấp opaque logical fileId**, metadata DB lưu key đã được server tạo, private root tách public root, IAM/storage policy ngăn truy cập ngoài scope. Nếu có dùng local filesystem, phải resolve/canonicalize trên root, kiểm path containment phù hợp hệ điều hành và **không theo symlink thoát root**; xét race giữa path check và file open.

### 16.2. Không tin Content-Type/filename upload

Nếu user upload **report.pdf** nhưng nội dung là HTML/script, file phục vụ inline từ cùng origin ứng dụng có thể tạo rủi ro XSS/content sniffing. Nên kiểm tra MIME/magic bytes, dùng allowlist, **X-Content-Type-Options: nosniff**, sandbox riêng/domain tải file, Content-Disposition attachment với filename an toàn khi phù hợp.

### 16.3. Filename dùng cho header cần escape đúng

Raw filename chứa newline hoặc ký tự đặc biệt có thể gây lỗi header injection nếu xử lý sai. Dùng thư viện tạo **Content-Disposition** chuẩn, chuẩn hóa Unicode, giới hạn chiều dài và lọc ký tự điều khiển. Tên gốc có thể là dữ liệu PII; audit tránh log tràn lan.

### 16.4. Không có đường lùi sang public root

Nếu private storage timeout hoặc không tìm thấy file, không fallback **/uploads/** public directory chỉ để giữ chức năng tải. Khi không bảo đảm quyền và nguồn file, **fail closed**.

## 17. File dẫn xuất: thumbnail, preview, video và biến thể

Một PDF private có thể được chuyển thành:

- Ảnh thumbnail trang đầu.
- HTML preview có nội dung OCR/search snippets.
- Ảnh JPEG/PNG đã redacted.
- Video transcoding nhiều resolution.
- ZIP hoặc document bundle.
- Watermarked PDF theo từng actor.
- Text extraction phục vụ search.

**Derived asset là tài nguyên mới mang thông tin từ tài nguyên gốc.** Phải có policy bảo vệ tương đương hoặc cụ thể hơn nếu chứa nội dung nhạy cảm.

### 17.1. Inherit hay policy độc lập?

Một thumbnail hiển thị một phần nội dung có thể phải thừa kế quyền **file:preview** từ file gốc. Một bản redacted đã duyệt public có thể có policy publication độc lập. Phải định nghĩa rõ, không suy “đã resize nên công khai”.

### 17.2. Transformer là entry point riêng

Endpoint **/image?url=...&width=...** có nguy cơ proxy tới URL/host tùy ý, lộ private object hoặc gây SSRF. Chỉ xử lý storage keys/asset IDs từ registry được tin cậy, kiểm action/object/variant và giới hạn host/source. Không cho client dùng source URL tùy ý để lấy file trong private bucket.

### 17.3. Cache watermark per-user

Nếu preview gắn watermark userId, hai actor không được dùng chung cached byte representation trừ khi watermark giống nhau và có quy tắc hợp lệ. Cache key phải phân biệt variant, policy/actor hoặc tắt shared cache cho personalization.

### 17.4. Phân quyền file mới sau transform

Khi tạo derivative, lưu association với nguồn (tenant, sourceId/version, classification, transform policy). Nếu source bị revoke/unpublish, derivative phải được xem xét invalidate theo contract; không chỉ chặn URL gốc.

## 18. Share link, public link và publishing workflow

Một người có quyền xem file private có thể muốn chia sẻ cho người khác. **Khả năng đọc** không tự đồng nghĩa với **khả năng chia sẻ công khai**. Cần action và workflow riêng.

### 18.1. Resource share cho một principal cụ thể

Một record chia sẻ có thể gồm:

~~~json
{
  "shareId": "SH-101",
  "fileId": "F-101",
  "tenantId": "T-ALPHA",
  "granteeUserId": "U-29",
  "allowedActions": ["attachment:preview"],
  "expiresAt": "2026-12-01T12:00:00Z",
  "status": "active",
  "grantedByUserId": "U-17"
}
~~~

Khi U-29 tải file, PEP vẫn đánh giá grantee, action, resource, expiry, revoke và object version. Nếu chỉ được preview, không trả original. Tài khoản khác không được dùng grant vì biết shareId.

### 18.2. Anyone-with-link là chính sách khác

Một anonymous share link có thể mang bearer capability. Điều đó nghĩa là người giữ link được xem trong scope đã cấp, **không có nghĩa kiểm tra quyền đã biến mất**; quyền được thể hiện bằng capability có expiry/revocation/allowed operation. Vì link dễ chia sẻ nên policy cần hỏi người dùng xác nhận rủi ro, giới hạn TTL và có thể cấm với classification cao.

### 18.3. Public publishing cần hành động được kiểm soát

Thay **visibility=private** thành **public** mở quyền cho toàn Internet. Nên yêu cầu **attachment:publish** hoặc **content:publish**, có reviewer nếu cần, kiểm tra classification, content safety và audit. Để gỡ công khai, cần purge CDN/cache, thay public locator và hiểu giới hạn đối với bản sao người dùng đã tải.

### 18.4. Không dùng redirect không kiểm soát để “chia sẻ”

Một API cho phép caller nhập targetUrl rồi server 302 thẳng tới signed link có thể mở redirect/phishing hoặc lộ token. Redirect target do server sinh phải gắn object đã được authorize, domain đã kiểm chứng và thời hạn phù hợp.

## 19. Upload và serving: hai quyết định khác nhau

Một file upload chưa được kiểm tra nội dung không nên được phục vụ công khai. Upload authorization và download authorization cần tách:

| Giai đoạn | Permission/guard |
|---|---|
| Bắt đầu upload | upload:create trong tenant/project, quota/type limits |
| Ghi object tạm | Signed PUT scope và expiry hoặc broker; không tùy ý key |
| Quarantine | Object chưa đủ điều kiện đọc/public |
| Scan/validate | Malware, MIME, file policy, content classification |
| Attach vào document | document:attach và đúng tenant/owner/scope |
| Publish/chia sẻ | share/publish permission và approval nếu cần |
| Preview/download | attachment:preview/download trên object hiện hành |
| Delete/archive | attachment:delete và retention/legal hold |

### 19.1. Signed PUT khác signed GET

Một presigned upload URL chỉ được phép PUT vào key/operation phù hợp; không nên dùng nó như bằng chứng người dùng được GET file khác hoặc hoàn tất việc attach tài liệu. Tương tự, khi object đã upload, backend phải xác nhận expected object/key/version/checksum/size rồi mới chuyển khỏi quarantine theo policy.

### 19.2. MIME và nội dung thực

Tên file **invoice.pdf** có thể chứa HTML hoặc JavaScript tùy cách render; file image có thể chứa metadata nhạy cảm. Trước khi phục vụ inline, kiểm content type/active-content risk, sandbox/domain tách biệt, Content-Disposition, Content-Security-Policy thích hợp và **nosniff**.

### 19.3. Upload không được tạo public URL ngầm

Đường upload success trả objectId; **không** tạo public CDN URL trừ khi user đã được cấp publish/share theo policy. Nếu UI cần xem preview sau upload, dùng guarded preview API.

### 19.4. Race giữa scan và download

Khi status đang **quarantined**, không cho tải dù object đã tồn tại trong bucket. DB state và storage object version phải khớp, tránh attacker ghi đè nội dung sau khi scan hoặc dùng stale signed GET cho file chưa được duyệt. Versioned immutable storage giúp ràng buộc scan kết quả với bytes được phục vụ.

## 20. Tenant isolation trong object storage và delivery

Multi-tenant authorization có thể hỏng ngay cả khi database query đúng:

- API xét F-101 của tenant A, nhưng storageKey lại trỏ tới object tenant B.
- Bucket policy cho mọi người tải private objects.
- CDN cache key chỉ gồm filename **invoice.pdf**, không tenant/object version.
- Thumbnail service dùng key từ request thay vì registry.
- Shared URL vẫn hoạt động sau khi resource chuyển tenant.
- Worker export tài liệu A và B vào cùng một file mà chỉ authorize tenant A.

### 20.1. Metadata là source of truth của mapping

Storage key là locator phải được liên kết với **fileId + tenantId + content version** trong registry tin cậy. Một **prefix tenant/** giúp tổ chức dữ liệu và có thể hỗ trợ IAM policy, nhưng **không tự chứng minh quyền trên object**. Chỉ dùng verified tenant context, không tin tenant ID được nhúng tùy ý trong path.

### 20.2. IAM/storage permissions

Application download service có quyền GET private object trong phạm vi cần thiết; upload service chỉ PUT vào quarantine scope; public CDN identity chỉ đọc public objects. Có thể dùng bucket/per-tenant keys/service roles khi hợp lý. Không dùng credential có quyền quản trị bucket làm credential cho request handler nếu có thể tách.

### 20.3. Server-side encryption không thay authorization

Mã hóa at rest hoặc dùng KMS key theo tenant có thể giúp giảm thiệt hại khi truy cập storage trái phép, nhưng một service với quyền decrypt rộng vẫn có thể làm lộ bytes nếu PEP bypass. IAM/KMS policies và application AuthZ nên hỗ trợ lẫn nhau.

### 20.4. Tenant migration hoặc owner transfer

Khi file chuyển owner/project/tenant, policy có thể thay đổi. Cần cập nhật metadata và quyền storage/derived object/signed link tương ứng, không chỉ sửa một row owner_id. **Cross-tenant transfer** khác owner transfer thông thường; có thể cần workflow nhập/xuất dữ liệu, approval và re-encryption.

### 20.5. Không lấy tenant từ user input trong storage policy

Khi phát presigned URL, broker phải tạo key từ resource lookup theo verified tenant và permission. Nếu nhận **?tenant=T-BETA&key=...** rồi sign thẳng, caller có thể “mượn” service credentials để tải bất kỳ file nào.

## 21. Collection, directory listing, ZIP và export jobs

Static resource authorization không chỉ xử lý một file ID.

### 21.1. List file và thư mục

Một API list attachments phải lọc **theo quyền nhìn thấy từng file trước pagination/count**. Một user được đọc F-101 không nên thấy tên/size F-102 qua directory listing, autocomplete hoặc summary count. Không bật autoindex cho private root.

### 21.2. ZIP từ nhiều tài nguyên

Nếu user yêu cầu tải 100 files trong ZIP, một Permit cho file đầu không áp cho 99 file còn lại. Cần kiểm item scope, variant/classification và chọn semantics:

- **Atomic:** Thiếu quyền một item → không tạo ZIP.
- **Partial:** Chỉ gồm các files được phép, trả manifest rõ và không tiết lộ filenames của files bị chặn.
- **Snapshot:** Khóa tập file IDs/versions đã được chấp thuận, reauthorize trước khi stream theo policy.

### 21.3. Background export job

~~~json
{
  "jobId": "JOB-901",
  "type": "tenant-report-export",
  "requestedByActorId": "U-17",
  "verifiedTenantId": "T-ALPHA",
  "requestedAction": "report:export",
  "resourceScope": {"projectId": "P-10"},
  "status": "queued"
}
~~~

Worker phải xác minh job source, workload identity, actor/delegation scope, membership/role, job expiry/revoke và row/field authorization. **202 Accepted** chỉ nghĩa job đã được nhận, không phải file đã được phép tải.

### 21.4. Quyền trên export result

Khi export hoàn tất, nó là file mới với **owner/tenant/classification/expiry**. API **GET /exports/:id/download** phải kiểm tra **export:download** hoặc chính sách tương đương; không tự xuất private report ra public bucket. Nếu requester bị revoke, hợp đồng cần xác định có được tải output cũ không.

### 21.5. Cleanup và retention

File export tạm nên có TTL/retention, chính sách xóa, audit download và cleanup. Storage object bị xóa nhưng CDN cache còn sống là trạng thái cần quản lý. Không dùng dữ liệu nhạy cảm trong tên file/tên key không cần thiết.

## 22. Browser, service worker, cache và client-side behavior

Một trình duyệt có thể tiếp tục hiển thị file đã tải sau khi user bị revoke, dù server đã từ chối request mới. Đây là **giới hạn của dữ liệu đã được phát hành**, không thể chỉ sửa bằng API AuthZ.

### 22.1. Service worker và Cache Storage

Một service worker của ứng dụng có thể cache response kể cả khi network response mang private data. Cần quy định không lưu private downloads hoặc partition/invalidate theo login/logout/tenant/subject. **Cache-Control** có tác dụng với HTTP cache nhưng không tự bảo đảm service worker tùy biến không lưu data; code service worker cần audit riêng.

### 22.2. Logout không xóa mọi bản sao

Logout có thể xóa cookie/token và cache do ứng dụng kiểm soát; không thể thu hồi file đã được người dùng lưu xuống disk/screenshot. Với dữ liệu cực nhạy cảm, dùng preview hạn chế, watermark, audit và policy khác; không hứa revoke xóa dữ liệu khỏi người đã nhận.

### 22.3. File name và response headers

- Dùng **Content-Disposition: attachment** cho nội dung do user upload nếu cần giảm inline execution.
- **X-Content-Type-Options: nosniff** giảm MIME sniffing.
- Host riêng cho untrusted files nếu threat model cần cách ly khỏi app origin.
- CSP/sandbox có thể giúp khi phục vụ HTML/PDF/SVG inline, nhưng không thay kiểm quyền.
- **Cache-Control: no-store** hoặc policy private cache rõ với dữ liệu cá nhân.

### 22.4. Chuyển tenant trên cùng browser

Khi user chuyển từ tenant A sang B, app không được tái sử dụng object URLs, download links, cached previews hay ETags của A mà không kiểm quyền. Response cache và service worker phải bind đủ actor, tenant, file/version, variant/policy.

### 22.5. Video/audio streaming

Media player thường gửi nhiều Range requests, prefetch và tải đoạn song song. Cần authorization cho từng request hoặc dùng capability có TTL/audience phù hợp; không cấp URL HLS/DASH manifest private nhưng lại để segment URLs public ngoài policy. Manifest có thể chứa đường segment và token nhạy cảm, cần bảo vệ riêng.

## 23. Fail closed, lỗi và semantic của response

| Trường hợp | Hành vi phù hợp | Không được |
|---|---|---|
| Chưa AuthN cho private file | 401/challenge | Trả bytes |
| Không có quyền file | 403 hoặc 404 theo hợp đồng | Trả filename/size trái scope |
| File không thuộc tenant | 404/403 nhất quán | Đọc bucket khác tenant |
| Metadata/PIP unavailable | 503 và chặn | Fallback public URL |
| PDP Deny/NotApplicable | Chặn | Stream vì file tồn tại |
| PDP Indeterminate | Chặn, phân loại lỗi vận hành | Tự Permit |
| File quarantined | Chặn theo scan policy | Cho xem vì storage có bytes |
| File missing sau Permit | 404/409/503 tùy contract | Ghi audit DELIVERED |
| Storage stream error | Abort/partial outcome | Khẳng định tải thành công |
| Range không hợp lệ | 416 sau AuthZ khi phù hợp | Bỏ AuthZ chỉ vì Range |
| Conditional request | AuthZ trước validator/304 | 304 để reuse body trái quyền |
| CDN cache stale | Purge/deny/revalidate theo policy | Serve cache hit trước edge check |
| Signed link expired | Chặn tại storage/CDN | Tự gia hạn theo token cũ |
| Grant revoked | Chặn tại PEP theo latency contract | Dùng Permit vô hạn |

**Fail closed không bắt buộc mọi lỗi trả 403.** Phân biệt Deny do policy với Indeterminate do phụ thuộc lỗi. Khi không thể xác minh quyền hoặc áp obligation, không trả dữ liệu.

### 23.1. Cẩn trọng với response 404

404 có thể che sự tồn tại tài nguyên ngoài quyền nhưng không nên thay thế audit reason nội bộ. Không để thời gian phản hồi hoặc header khác biệt quá rõ tiết lộ resource ngoài tenant nếu threat model yêu cầu chống enumeration.

### 23.2. Circuit breaker không được bỏ qua AuthZ

Nếu PDP offline, có thể dùng policy bundle local đã được phê duyệt, đủ version/expiry và đầy đủ context. Không bật **allowAnonymous** cho private attachments để “chữa” outage.

### 23.3. Hạn mức stream và DoS

Authorization Permit không có nghĩa client được mở vô hạn concurrent downloads hoặc Range requests. Có thể áp quota/rate/size/bandwidth phù hợp. Rate limiting là kiểm soát vận hành, bổ sung cho permission.

## 24. Audit, monitoring và khả năng điều tra

Audit cần phân biệt **quyết định quyền** với **việc phát dữ liệu thực tế**.

~~~json
{
  "eventId": "AUD-901",
  "requestId": "req-901",
  "decisionId": "dec-901",
  "actorId": "U-17",
  "verifiedTenantId": "T-ALPHA",
  "action": "attachment:download",
  "fileId": "F-101",
  "objectVersion": "v7",
  "policyVersion": "v13",
  "authorizationEffect": "Permit",
  "deliveryMode": "private-stream",
  "enforcementOutcome": "STREAM_COMPLETED",
  "bytesSent": 1048576
}
~~~

### 24.1. Những sự kiện nên phân biệt

| Event | Nghĩa |
|---|---|
| DownloadRequested | Caller yêu cầu download |
| DownloadAuthorizationEvaluated | PDP quyết định |
| SignedUrlIssued | Broker đã cấp capability, chưa chắc đã tải |
| StreamStarted | Server bắt đầu phát bytes |
| StreamCompleted | Stream gửi xong theo semantics đo lường |
| StreamClientAborted | Client dừng khi chưa hoàn tất |
| DownloadBlocked | PEP từ chối |
| OriginStorageFailed | Storage/backend lỗi |
| PublicAssetPublished | Asset được công bố |
| PublicAssetUnpublished | Ngừng công bố, cần purge các cache |
| PrivateFileAccessAnomaly | Monitor phát hiện bất thường, chưa phải kết luận |

**StreamCompleted tại server không chứng minh người dùng đã đọc nội dung**. Nếu dùng signed URL CDN trực tiếp, backend có thể chỉ biết **SignedUrlIssued**; muốn biết download sử dụng cần CDN/object access logs có giới hạn độ chính xác và latency rõ.

### 24.2. Những trường audit hữu ích

Actor và effective subject nếu có impersonation, workload identity, verifiedTenant, action, fileId, parent document/project, object version, policy/attribute version, decisionId, delivery mode, HTTP method/status, Range, bytes sent, stream completion, shareId/capability reference, requestId/traceId và timestamp.

Không log raw signed URL, full bearer token, credentials, session cookie, content bytes hoặc tên file chứa PII không cần. Một capability reference có thể giúp đối soát mà không công bố chữ ký.

### 24.3. Bảo vệ audit API

Audit là tài nguyên nhạy cảm. **audit:read** và **audit:export** cần quyền riêng, tenant/object/field scope, retention, least-privilege writer và tamper-evidence theo threat model. Không để một user đoán eventId rồi biết khách hàng khác đã tải file gì.

### 24.4. Monitor và cảnh báo

- Số lần Deny đối với file khác tenant/project.
- HEAD/Range requests tăng đột biến trên private files.
- Truy cập trực tiếp public origin/private storage path.
- Private file response có **Cache-Control: public** ngoài cấu hình.
- CDN trả 200 không có decision/capability hợp lệ.
- Signed link cấp TTL quá dài hoặc dùng sau revoke contract.
- Presigned URL bị log nguyên query credentials.
- SignedUrlIssued nhưng download activity bất thường.
- Resource unpublish nhưng CDN cache còn serve bytes.
- File quarantined được tải hoặc thumbnail từ nguồn private trở thành public.
- Tỷ lệ PIP/PDP timeout, metadata/ACL stale và audit gaps.

Metric nên có cardinality kiểm soát; fileId/userId và signed token thường phải nằm trong audit truy vấn có phân quyền, không làm label đại trà.

## 25. Các lỗi thường gặp trong Static resource authorization

### Lỗi 1: Đặt private files trong public static directory

Backend có route protected, nhưng Express/Nginx vẫn phục vụ **/uploads/file.pdf** công khai. **Sửa:** Tách private storage root/bucket, không có direct public GET, PEP trước download.

### Lỗi 2: Dùng URL khó đoán thay permission

File có UUID dài nên đội phát triển cho rằng không ai truy cập được nếu không có link. **Sửa:** Server kiểm RBAC/ABAC/object/tenant; UUID chỉ là định danh.

### Lỗi 3: CORS bị hiểu là access control

API bật CORS restriction nhưng object URL vẫn được tải bằng curl. **Sửa:** AuthZ tại delivery path, CORS chỉ bổ sung cho browser.

### Lỗi 4: Chỉ GET được bảo vệ, HEAD thì không

HEAD trả size/ETag private file khi caller không có quyền. **Sửa:** AuthZ metadata/HEAD và HTTP conditional requests.

### Lỗi 5: Range GET bypass authz

Một CDN/video endpoint trả 206 mà không gọi PEP; client ghép các byte ranges thành toàn bộ file. **Sửa:** Guard GET/Range nhất quán trên representation.

### Lỗi 6: 304 trả stale cached private body

User bị revoke nhưng API trả 304 theo ETag cũ. **Sửa:** Authorize trước conditional response, private cache partition và invalidation.

### Lỗi 7: CDN cache theo path duy nhất

U-17 tải F-101, U-29 nhận cache hit dù không được phép. **Sửa:** Không shared cache, hoặc edge authorize **trước mỗi cache hit** với đúng context và origin protected.

### Lỗi 8: Origin public dù CDN protected

CDN kiểm signed cookie nhưng direct object storage URL vẫn public. **Sửa:** Chặn anonymous GET ở origin và mọi bypass hostname.

### Lỗi 9: Signed URL quá lâu

Link được cấp sau một lần Permit rồi vẫn dùng được nhiều ngày khi role bị revoke. **Sửa:** TTL/revoke contract tương xứng dữ liệu, broker/gateway nếu cần stateful revoke.

### Lỗi 10: Coi presigned URL là one-time

Một link được tải nhiều lần trong TTL vì chỉ được kiểm chữ ký/expiry. **Sửa:** Stateful nonce/lease khi yêu cầu one-time, không giả định provider hỗ trợ.

### Lỗi 11: Signed URL xuất hiện trong logs

Query chứa signature được ghi nguyên văn ở reverse proxy/analytics. **Sửa:** Redaction, không log credential, Referrer-Policy và TTL ngắn.

### Lỗi 12: Dùng file path query parameter

Handler lấy **?path=../../config** rồi gọi sendFile. **Sửa:** Opaque fileId → metadata DB → server storage locator, path containment/symlink controls.

### Lỗi 13: Chỉ filter tenant mà quên object

User cùng tenant tải file project khác, dù không có share. **Sửa:** Object-level, owner/project/ACL/classification policy.

### Lỗi 14: Tải file private qua image resizer public

Transformer nhận storageKey tùy ý và tạo URL thumbnail công khai. **Sửa:** Transformer nhận fileId, policy riêng, protected output/cache và source association.

### Lỗi 15: Tự tin tên file/MIME do upload gửi

HTML giả PDF được serve inline trong app origin. **Sửa:** Quarantine/scan, MIME validation, nosniff, Content-Disposition và origin cách ly.

### Lỗi 16: Upload xong được GET ngay trước khi scan

File chưa được duyệt có thể truy cập vì object đã tồn tại trong bucket. **Sửa:** Status quarantined, version binding, PEP chặn đến khi allowed.

### Lỗi 17: Export result được đặt ở public bucket

Job xuất file private thành CSV rồi trả public URL dài hạn. **Sửa:** Export file là private object mới, permission download riêng, expiry và cleanup.

### Lỗi 18: Ủy quyền xem trước bị dùng để tải bản gốc

PDP Permit preview nhưng backend trả original PDF. **Sửa:** Bind decision với variant, watermark/redaction và fail closed nếu variant không có.

### Lỗi 19: File đã unpublish nhưng CDN còn bản cũ

Một private/public transition chỉ sửa DB, CDN vẫn trả bytes cũ. **Sửa:** Purge/invalidation, phiên bản URL, hiểu giới hạn bản đã tải.

### Lỗi 20: Audit nhầm SignedUrlIssued là DownloadCompleted

Broker cấp link nhưng client không dùng. **Sửa:** Phân biệt issuance, origin/CDN access, stream outcome và evidence lag.

### Lỗi 21: Service worker cache file riêng tư

Một user khác trên cùng browser xem dữ liệu từ Cache Storage sau logout. **Sửa:** Không cache private hoặc partition/invalidate đầy đủ; review service worker code.

### Lỗi 22: Error trả metadata ngoài tenant

API 403 kèm filename, owner, kích thước của F-201. **Sửa:** Không lộ resource details trước authorization; 403/404 nhất quán.

### Lỗi 23: KMS/encryption được coi là authorization

Service được quyền giải mã rộng nhưng API không kiểm owner. **Sửa:** IAM/KMS, PEP và application policy cùng áp.

### Lỗi 24: Một credential storage có thể lấy mọi file không audit

Workload bị chiếm có thể đọc bucket dù không có job hợp lệ. **Sửa:** Least privilege, broker scopes, monitored access và origin policies.

## 26. Ma trận kiểm thử Static resource authorization

Fixture: U-17 là ProjectEditor của T-ALPHA/P-10, U-29 là ProjectViewer T-ALPHA/P-20, U-70 là ProjectEditor T-BETA/P-90. F-101 của T-ALPHA/P-10, F-102 của T-ALPHA/P-20, F-201 của T-BETA/P-90, và F-P01 đã công khai. File private phải qua PEP và origin không được public.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | Không đăng nhập GET F-101 private | 401/403/404 theo contract, không trả bytes |
| 2 | U-17 GET F-101 với quyền download | Có thể 200 với đúng variant/header |
| 3 | U-17 GET F-102 khác project | Deny, không bytes |
| 4 | U-17 GET F-201 tenant B | Deny/404, không metadata |
| 5 | U-70 GET F-201 đúng tenant/project | Permit nếu policy thỏa |
| 6 | Anonymous GET F-P01 public | 200 nếu asset published |
| 7 | Anonymous GET CSS build public | 200, cache policy phù hợp |
| 8 | CSS build vô tình chứa secret | Build/security scan FAIL |
| 9 | U-17 gọi direct /uploads/F-102.pdf | Không bypass qua static root |
| 10 | U-17 gọi direct origin storage URL F-102 | Origin không public |
| 11 | U-17 gọi direct CDN URL F-102 không capability | Deny |
| 12 | Dùng signed URL F-101 để tải F-201 | Không đổi object |
| 13 | Dùng presigned GET để PUT/DELETE | Signature/scope không hợp lệ |
| 14 | Signed URL hết hạn | Không trả bytes |
| 15 | Signed URL chưa hết hạn nhưng grant revoked | Hành vi theo revoke contract; không tuyên bố revoke tức thì |
| 16 | Presigned URL bị dùng nhiều lần trong TTL | Test đúng capability semantics, không giả one-time |
| 17 | U-29 dùng share link dành riêng U-17 | Deny nếu share bound principal |
| 18 | Anonymous share link không có expiry | Policy/review chặn khi bắt buộc TTL |
| 19 | U-17 chỉ có preview, gọi download original | Deny |
| 20 | Original confidential, thumbnail được gọi public | Derived policy chặn |
| 21 | Redacted variant không tạo được | Không fallback original |
| 22 | Watermarked PDF của U-17 được cache cho U-29 | Không reuse personalized bytes |
| 23 | GET với Range bytes=0-1023 khi không quyền | Không trả 206 bytes |
| 24 | GET với Range hợp lệ khi được quyền | 206 đúng object/version |
| 25 | Multi-range request thiếu quyền | Không trả bất kỳ part |
| 26 | HEAD F-201 khi không quyền | Không lộ size/ETag |
| 27 | HEAD F-101 khi có quyền | Metadata trong policy scope |
| 28 | If-None-Match đúng ETag nhưng caller revoked | Không trả 304 để tái sử dụng cache trái quyền |
| 29 | If-Modified-Since với file ngoài tenant | Deny trước validators |
| 30 | If-Range với version cũ | Không bỏ authorization |
| 31 | Cache response private có Cache-Control: public ngoài policy | Test FAIL |
| 32 | CDN cache key chỉ fileId, identity thiếu | Test phát hiện cross-user leak |
| 33 | CDN chạy authz chỉ on cache MISS | Test FAIL khi HIT không authorize |
| 34 | Private origin có public read ACL | Configuration test FAIL |
| 35 | CDN signed cookie có wildcard vượt tenant | Scope test FAIL |
| 36 | CDN bypass qua hostname object storage | Deny |
| 37 | Unpublish F-P01 nhưng CDN vẫn serve public | Purge/version contract kiểm tra |
| 38 | HTML file chứa dữ liệu tenant nằm trong public assets | Artifact scan FAIL |
| 39 | SPA fallback gửi kèm private pre-render JSON | Không được publish |
| 40 | Path query traversal tìm config file | Không đi qua server storage locator |
| 41 | Double-encoded traversal | Bị chặn sau canonicalization |
| 42 | Symlink thoát private root | Không mở file ngoài root |
| 43 | Filename chứa CR/LF trong Content-Disposition | Escaped/rejected, không header injection |
| 44 | File HTML giả PDF từ upload | Không execute inline nguy hiểm |
| 45 | SVG có script được phục vụ app origin | Bị sandbox/download/isolated theo policy |
| 46 | Upload quarantined gọi GET | Chặn cho đến khi safe/available |
| 47 | Upload PUT vào key tenant khác | Signed upload scope chặn |
| 48 | Scan object version v1, attacker thay content v2 | Không xem v2 đã được scan |
| 49 | Client gửi storageObjectKey=F-201 | Server không sign/open raw key |
| 50 | Client gửi tenantId=T-BETA trong body | Không đổi verified tenant |
| 51 | User cùng tenant nhưng không có attachment:download | Deny |
| 52 | User có document:read nhưng policy cấm original download | Deny original |
| 53 | Resource deleted/quarantined | Chặn download |
| 54 | Tenant suspended | Chặn theo policy |
| 55 | PDP trả Deny/NotApplicable | Không bytes |
| 56 | PDP/PIP unavailable | Fail closed, không fallback public URL |
| 57 | Policy version cũ sau classification đổi | Revalidate/freshness chặn |
| 58 | File metadata version đổi giữa check và stream | Version binding/fence theo contract |
| 59 | Signed link có raw signature trong server logs | Redaction test FAIL |
| 60 | Download response có raw storage key | Không lộ locator |
| 61 | File list API trả F-102 ngoài object scope | Deny/filtered |
| 62 | COUNT/list filenames tính cả file ngoài quyền | Không lộ metadata |
| 63 | ZIP atomic có một file Deny | Không tạo ZIP chứa dữ liệu cấm |
| 64 | ZIP partial có một file Deny | Chỉ include allowed files, không lộ denied names |
| 65 | Export job queued, actor role revoked trước execution | Worker reauthorize/lease đúng contract |
| 66 | Export complete nhưng download result không còn quyền | Không tải file |
| 67 | Export file được lưu vào public bucket | Configuration test FAIL |
| 68 | Signed URL được cấp nhưng không dùng | Audit chỉ SignedUrlIssued |
| 69 | Stream storage failed sau một phần bytes | Audit PARTIAL/ABORTED, không ghi completed |
| 70 | HEAD trả ETag ngoài quyền, GET đã được chặn | Test FAIL |
| 71 | Service worker giữ file sau switch tenant | Không serve trái scope |
| 72 | HLS manifest protected, segments public ngoài policy | Test FAIL |
| 73 | Image transformer nhận arbitrary source URL | Reject/SSRF prevention và asset policy |
| 74 | Viewer download signed URL rồi chia sẻ cho người khác | Đánh giá bearer capability, TTL/audience đúng contract |
| 75 | Support impersonation xem original file privileged target | Composite actor+subject+session policy |
| 76 | Audit reader tenant A truy vấn download event B | Deny |
| 77 | Audit chứa raw session cookie/password | Test FAIL |
| 78 | Storage service có global admin credential trong request handler | Least-privilege review FAIL |
| 79 | Private file GET có Content-Type không khớp nội dung | Safe serving policy, nosniff |
| 80 | Public file được đổi sang private và direct old URL | Chặn requests mới theo purge/revoke contract |

### 26.1. Kiểm tra byte content, không chỉ status

Một kiểm thử tốt phải xác nhận:

- Response bị Deny **không trả byte file**; header không tiết lộ filename/size/ETag nếu ngoài scope.
- Storage request logs không cho thấy origin bị gọi trái phép.
- Không tạo signed URL còn hiệu lực khi authorization Deny.
- CDN/cache hit cũng thực thi đúng policy.
- Derived file/thumbnail/preview không lộ dữ liệu gốc.
- DB/file state, share ACL, publication status và version nhất quán.
- Audit có decisionId/effect/policyVersion và delivery outcome đúng.

**HTTP 403 từ API không chứng minh tài nguyên đã được bảo vệ** nếu direct static URL hoặc CDN vẫn trả 200.

### 26.2. Positive tests cũng bắt buộc

Nếu chỉ test Deny, có thể khóa nhầm người được cấp quyền. Positive tests phải kiểm GET/HEAD/Range, viewer preview đúng, signed capability trong TTL, và public asset không chứa dữ liệu riêng. Thực hiện trên fixtures được phép, không thử đoán dữ liệu người thật hoặc tenant khác ngoài môi trường kiểm thử.

## 27. Ví dụ integration tests

Dưới đây là test minh họa với supertest và các fixture/test adapters giả định; không phải code chạy độc lập.

~~~ts
describe("Static resource authorization", () => {
  it("denies unauthorized private file content", async () => {
    const res = await request(app)
      .get("/api/tenants/T-ALPHA/attachments/F-102/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_F102_BYTES");
    expect(await testStorage.issuedSignedGetCount("F-102")).toBe(0);
  });

  it("does not expose the same private object through static route", async () => {
    const res = await request(app).get("/uploads/F-102.pdf");

    expect([401, 403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_F102_BYTES");
  });

  it("requires authorization even for HEAD and conditional requests", async () => {
    const a = await request(app)
      .head("/api/tenants/T-ALPHA/attachments/F-201/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    const b = await request(app)
      .get("/api/tenants/T-ALPHA/attachments/F-201/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .set("If-None-Match", "KNOWN_ETAG_OF_F201");

    expect([403, 404]).toContain(a.status);
    expect([403, 404]).toContain(b.status);
    expect(a.headers.etag).toBeUndefined();
  });

  it("denies unauthorized range requests", async () => {
    const res = await request(app)
      .get("/api/tenants/T-ALPHA/attachments/F-201/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .set("Range", "bytes=0-99");

    expect([403, 404]).toContain(res.status);
    expect(res.status).not.toBe(206);
  });

  it("does not issue a signed URL after a policy Deny", async () => {
    const res = await request(app)
      .post("/api/attachments/F-201/signed-download")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(await testStorage.issuedSignedGetCount("F-201")).toBe(0);
  });

  it("does not leak another tenant via audit endpoint", async () => {
    const res = await request(app)
      .get("/api/download-audit/AUD-T-BETA-1")
      .set("Authorization", "Bearer TEST_TOKEN_AUDITOR_ALPHA");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("BETA_PRIVATE_DOWNLOAD");
  });
});
~~~

### 27.1. Phải test đúng CDN và origin, không chỉ Express

Test supertest thường không đi qua Nginx, CDN hoặc object storage thật. Cần một bộ kiểm thử tích hợp/triển khai trên môi trường được phép để xác minh public origin, private bucket ACL, edge auth **trước cache hit**, signed link expiry, Range/HEAD/304 và purge sau unpublish. Không nhận “Express tests PASS” là bằng chứng bucket không public.

### 27.2. Test DataLoader/image transformer/preview

Một file private F-102 có thể đi qua **/image/F-102/thumbnail** hoặc **/preview/F-102**. Assert các đường ấy cũng Deny và không có cache/content leak khi caller không đủ quyền. Với transform có input URL, test URL tùy ý bị reject mà không tạo server-side request đến host ngoài allowlist.

### 27.3. Test streaming errors và outcome

Giả lập storage stream lỗi sau 4 KB: client có thể nhận partial bytes nhưng không được audit **STREAM_COMPLETED**; collector/outbox nhận outcome **PARTIAL/ABORTED** theo contract. Nếu stream chứa dữ liệu nhạy cảm, mọi byte đã gửi đều phải thuộc phạm vi một decision Permit tại thời điểm phát được định nghĩa.

## 28. Bài tập: API tải hóa đơn đã bảo vệ nhưng bucket public

Một đội phát triển có route:

~~~ts
app.get("/api/invoices/:id/download", requireAuthentication, async (req, res) => {
  const invoice = await db.invoices.findById(req.params.id);
  if (!invoice || !canReadInvoice(req.user, invoice)) {
    return res.sendStatus(403);
  }
  return res.redirect(invoice.publicPdfUrl);
});
~~~

Dữ liệu thử:

~~~text
Invoice I-101  tenant T-ALPHA  owner U-17  file F-101
Invoice I-201  tenant T-BETA   owner U-70  file F-201
publicPdfUrl(I-201) = https://static.example.invalid/invoices/I-201.pdf

GET /api/invoices/I-201/download -> 403 (U-17)
GET https://static.example.invalid/invoices/I-201.pdf -> 200
~~~

**Yêu cầu:**

1. Phân tích vì sao API 403 nhưng kiểm soát quyền vẫn thất bại.
2. Chỉ ra ít nhất **8 thiếu sót** ở route/backend/storage/CDN.
3. Thiết kế phân loại public CSS/JS khác hóa đơn private.
4. Đề xuất một phương án download proxy và một phương án signed URL an toàn hơn.
5. Nêu cách kiểm tra HEAD/Range/304 và CDN cache hit.
6. Thiết kế metadata file với tenant, invoiceId, owner, classification, version, objectKey.
7. Trả lời vì sao CORS, UUID và HTTPS không giải quyết đường public trực tiếp.
8. Đề xuất revoke/unpublish và giới hạn không thu hồi được bản client đã tải.
9. Viết 10 negative tests, bao gồm direct origin, signed URL, cache, preview, export.
10. Thiết kế audit phân biệt redirect/signed URL issuance với bytes delivered.

### 28.1. Gợi ý đáp án

**1.** Redirect tới public bucket URL làm mất bảo vệ. Truy cập API chỉ là một trong nhiều đường tới file; người khác có direct URL không cần Permit.

**2.** Route findById không tenant-scoped; canReadInvoice có thể thiếu action download; redirect tới publicPdfUrl; bucket policy public; CDN không auth; không revocation/TTL; không policy HEAD/Range; không field/privacy; không audit delivery; thiếu resource version; không kiểm content safety.

**3.** CSS/JS build được phép public nếu không chứa data bí mật; hóa đơn phải ở private storage và serve theo object/tenant policy.

**4.** Proxy: AuthN + verified tenant + metadata + PDP + stream từ private origin. Signed link: broker authorize rồi ký method/key/version/TTL hẹp, storage private và hiểu revoke limitation.

**5.** HEAD/Range/304 phải authorize; CDN edge auth trước hit hoặc không cache shared private; kiểm direct origin inaccessible.

**6.** File registry tenantId + fileId + invoiceId + owner/project + objectVersion + classification + state + storageKey private.

**7.** CORS giới hạn browser JS, UUID chỉ giảm đoán ID, HTTPS chỉ bảo vệ truyền tải. None grants permission.

**8.** Revoke grant, purge CDN, disable link/key/version theo contract; không hứa xóa bản đã tải.

**9.** REST/HEAD/Range, static path, storage URL, cache hit, signed expiry/revoke, thumbnail, preview, export file, bucket ACL và client switch tenant.

**10.** SignedUrlIssued/RedirectIssued khác StreamStarted/StreamCompleted/StorageGet; dùng requestId, actor, tenant, fileId/version, decisionId và outcome. Log không lưu raw signature.

## 29. Checklist triển khai Static resource authorization

- [ ] Phân loại public build assets, published media, tenant-private files và highly restricted artifacts.
- [ ] Không dựa vào filename/extension/UUID/path secrecy làm permission.
- [ ] AuthN và verified tenant độc lập với client-supplied tenantId.
- [ ] File metadata có tenant, parent resource, owner, project, classification, state, version và storage locator.
- [ ] Download action riêng, không tự suy từ generic read nếu domain policy tách.
- [ ] Object-level, field/variant-level, tenant và share ACL được PDP/PEP kiểm tra.
- [ ] Không có public static route trỏ vào private root/bucket.
- [ ] Express, Nginx, CDN và object storage origin không có đường bypass.
- [ ] Nginx internal-only location thực sự internal, storage locator được backend xác minh.
- [ ] Storage bucket private, credentials least privilege, không có anonymous GET.
- [ ] CDN edge authorize trước cache hit nếu dùng private edge cache.
- [ ] Cache key/variant partition theo context hoặc tắt shared cache cho private.
- [ ] GET, HEAD, Range/206, If-Range, 304 và validators qua cùng authorization.
- [ ] Private response có cache/security headers thích hợp, filename sanitized.
- [ ] HTML/SVG/active uploads được phục vụ an toàn và cách ly origin khi cần.
- [ ] Không cho client điều khiển absolute path/storageKey hoặc URL source tùy ý.
- [ ] Path canonicalization, symlink, alias và traversal được kiểm thử.
- [ ] Presigned URL/cookie bind đúng object/method/version/expiry theo khả năng provider.
- [ ] Signed capability có TTL/risk/revocation contract, không mặc định one-time.
- [ ] Không log raw signed URLs, bearer tokens, secrets hoặc PII không cần.
- [ ] Share/public publishing là action riêng, có approval nếu classification yêu cầu.
- [ ] Unpublish/revoke có kế hoạch purge CDN/thumbnail/cache và biết giới hạn client copy.
- [ ] Preview/thumbnail/transcode kế thừa hoặc có policy phù hợp nguồn.
- [ ] Upload có tenant/size/type/quota, quarantine/scan và content version binding.
- [ ] File list/count/search/manifest không tiết lộ metadata ngoài scope.
- [ ] Batch ZIP/export có item-scoped policy và atomic/partial semantics rõ.
- [ ] Export result là private object mới, download permission và expiry riêng.
- [ ] Worker xác minh job origin, actor, tenant, action, revoke và idempotency.
- [ ] Service worker/Cache Storage không tái sử dụng private data sai user/tenant.
- [ ] Fail closed với PDP/PIP/storage policy unavailable, không fallback sang public URL.
- [ ] Audit decision, capability issuance, stream started/complete/aborted đúng ngữ nghĩa.
- [ ] Audit API/exports có object/tenant/field authorization và retention.
- [ ] Integration test đi qua Nginx/CDN/origin thực, không chỉ unit test API.
- [ ] Negative tests xác nhận **không trả bytes và metadata nhạy cảm sau Deny**.
- [ ] Monitoring tìm public origins, private cache leaks, signed URL leaks, stale policy và scan bypass.

## Ghi nhớ

**Tài nguyên tĩnh không mặc nhiên là tài nguyên công khai.** Một hóa đơn PDF, ảnh đính kèm, thumbnail, video, bản export hay backup dù được đọc từ file/bucket vẫn phải đi qua authorization phù hợp với **subject – action – resource – context**. Browser login, UUID, CORS, HTTPS, path khó đoán và middleware của API khác **không bảo vệ được một static URL mà client có thể gọi trực tiếp**.

Hãy phân loại public/private ngay từ thiết kế, giữ private origin không public, kiểm quyền trước khi stream hoặc cấp signed capability, ràng object/tenant/version/variant, bảo vệ GET/HEAD/Range/304, tránh cache và derived asset leak, và audit đúng phần đã cấp với bytes thực tế. **Tiêu chí kiểm chứng cuối cùng: khi caller không có Permit, không có đường Web, CDN, worker hay storage nào phát được bytes hoặc metadata nhạy cảm của tài nguyên đó.**
