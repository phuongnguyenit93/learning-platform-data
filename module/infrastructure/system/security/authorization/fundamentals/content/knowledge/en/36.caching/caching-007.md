# Cache tenant boundary: bảo vệ ranh giới tenant khi dùng cache

Trong một ứng dụng nhiều tổ chức (multi-tenant), hai người dùng có thể yêu cầu cùng một URL hoặc cùng một mã tài liệu nhưng **không có quyền nhận cùng dữ liệu**. Nếu cache phục vụ dữ liệu chỉ theo ID, hoặc theo tenant do client tự khai, nó có thể trả nhầm nội dung của tổ chức khác. Đây là lỗ hổng vượt ranh giới tenant qua cache, ngay cả khi truy vấn database gốc đã có bộ lọc phân quyền đúng.

**Cache tenant boundary** là tập hợp quy tắc thiết kế khóa, kiểm tra quyền, lưu trữ và vô hiệu hóa cache nhằm bảo đảm **không có dữ liệu hay quyết định cấp quyền của tenant/chủ thể này bị tái sử dụng sai cho tenant/chủ thể khác**.

Bài học thuộc chương **Caching** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Ta áp dụng mô hình phân quyền **subject–action–resource–context**, kết hợp RBAC, ABAC, quyền cấp đối tượng, tenant, thực thi phía server và kiểm toán/kiểm thử các lỗi truy cập như IDOR/BOLA.

## 1. Vì sao cache có thể phá hỏng phân quyền?

Giả sử hệ thống quản lý tài liệu có endpoint:

~~~http
GET /tenants/tenant-A/documents/doc-21
Authorization: Bearer <access-token>
~~~

Bản ghi tài liệu có `tenant_id`, `owner_id`, `visibility` và `status`. Repository đã kiểm tra người gọi phải có membership active tại tenant tương ứng và quyền đọc tài liệu đó. Sau lần truy vấn đầu tiên, server đưa kết quả vào Redis để giảm tải.

Triển khai sau có vấn đề:

~~~typescript
async function getDocument(documentId: string) {
  const key = "document:" + documentId;
  const cached = await cache.get(key);
  if (cached) return cached;

  const document = await repository.findById(documentId);
  await cache.set(key, document);
  return document;
}
~~~

Lỗi có thể xảy ra theo nhiều cách:

1. Hai tenant dùng cùng `documentId` dạng số tự tăng; dữ liệu tenant A ghi vào `document:21`, tenant B đọc lại khóa đó.
2. `documentId` duy nhất toàn hệ thống nhưng người dùng tenant B đoán được ID tài liệu tenant A; cache được kiểm tra **trước bước phân quyền**, nên trả dữ liệu dù database sẽ từ chối.
3. Hai người cùng tenant có quyền khác nhau: người có quyền xem tài liệu riêng tư làm nóng cache, người không có quyền nhận lại kết quả.
4. Người dùng từng có quyền hợp lệ nhưng đã bị thu hồi; cache vẫn giữ một kết quả hoặc quyết định `ALLOW` cũ.

**ID có tính duy nhất toàn hệ thống không phải là cơ chế cấp quyền.** Thêm `tenantId` vào cache key giải quyết một số va chạm khóa, nhưng chưa bảo đảm kiểm soát quyền cấp đối tượng, vai trò, ngữ cảnh và thay đổi quyền.

## 2. Ranh giới cần bảo vệ nằm ở đâu?

Một quyết định đọc tài liệu phải dựa vào các thành phần sau:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Subject** | Người hoặc dịch vụ nào đang gọi? | `user-17`, session hợp lệ, membership tại tenant |
| **Action** | Đang yêu cầu thao tác gì? | `document:read`, `document:export` |
| **Resource** | Tài liệu nào và thuộc tenant nào? | `doc-21`, `tenant-A`, `ownerId=user-9` |
| **Context** | Điều kiện nào ảnh hưởng quyền? | Role, trạng thái tài liệu, phạm vi chia sẻ, phiên bản policy |

Một tài liệu có thể được đọc qua nhiều hành động hoặc biểu diễn: bản tóm tắt, nội dung đầy đủ, download, search result. Những biểu diễn này có thể có **quy tắc quyền khác nhau**. Cache key và điều kiện sử dụng cache phải phản ánh ranh giới thực tế.

**Cần phân biệt hai loại cô lập:**

- **Tenant isolation:** dữ liệu của tenant A không được phục vụ dưới ngữ cảnh tenant B.
- **Authorization isolation bên trong tenant:** một người thuộc tenant A không tự được đọc mọi dữ liệu của tenant A. Role, ownership, ACL và ABAC vẫn có thể giới hạn quyền.

Nói cách khác, `tenantId` là **một điều kiện cần**, nhưng đôi khi chưa đủ để tái sử dụng một cache entry cho nhiều người.

## 3. Xác định dữ liệu nào được phép chia sẻ cache

Không phải mục nào cũng cần cache theo người dùng. Mức cô lập phụ thuộc **chính sách truy cập thực sự**.

| Loại dữ liệu/giá trị cache | Phạm vi đề xuất | Lưu ý bảo mật |
|---|---|---|
| Danh mục công khai giống nhau cho mọi tenant | Global, nếu đã chứng minh không chứa dữ liệu tenant | Bảo vệ đường quản lý nội dung; phân biệt phiên bản |
| Cấu hình nội bộ tenant mà **mọi thành viên active** đều được xem | Theo tenant, sau khi xác thực membership hiện tại | Không dùng ngay tenant ID do client khai |
| Tài liệu riêng tư theo người sở hữu hoặc ACL | Theo tenant **và** chủ thể/phạm vi quyền | Vẫn kiểm tra quyền hiện hành trước khi dùng |
| Kết quả search/list chịu ảnh hưởng role, owner hoặc ACL | Theo tenant + principal/authorization scope + filter | Phân trang, count, export phải theo cùng chính sách |
| Quyết định `ALLOW`/`DENY` của PDP | Theo đầy đủ subject–action–resource–context nếu được phép cache | Thu hồi quyền/policy change phải vô hiệu hóa; high-risk action nên đánh giá tại thời điểm thực thi |
| Phản hồi API đã cá nhân hóa | Cache riêng theo user/session hoặc không cache | Tránh để shared proxy/CDN phục vụ cho người khác |
| 404/403 do bộ lọc quyền tạo ra | Theo đúng ngữ cảnh quyền hoặc không cache | Không để “không tìm thấy” của người A che dữ liệu hợp lệ của người B |
| Nội dung download/file riêng tư | Theo scope bảo vệ của object và URL/capability đã xác minh | Kiểm soát thời hạn URL ký, CDN, header và revoke |

Ví dụ, đặt khóa `tenant:A:profile` có thể đúng cho cấu hình được chia sẻ đến mọi thành viên; nhưng đặt `tenant:A:documents:list` khi user chỉ được xem tài liệu của mình là sai.

**Quy tắc chọn phạm vi:** hai request chỉ được dùng chung cache entry nếu chính sách chứng minh chúng được quyền nhận **cùng một biểu diễn dữ liệu**, trong ngữ cảnh còn hiệu lực. Khi chưa chứng minh được điều đó, chọn cache theo principal hoặc không cache.

## 4. Tenant context phải đến từ bước xác minh đáng tin cậy

Các trường như `/tenants/{tenantId}`, `X-Tenant-Id` hoặc tenant được chọn trên UI là **đầu vào của người gọi**. Chúng thể hiện nơi người dùng muốn thao tác, không chứng minh người dùng có quyền ở đó.

Luồng đúng:

1. **Authentication:** xác thực session/Bearer token, xác định `principal.userId`.
2. **Resolve tenant:** đọc tenant được yêu cầu, chuẩn hóa định danh và xác minh membership/quan hệ tenant từ dữ liệu phía server.
3. **Authorization:** kiểm tra chủ thể có quyền thực hiện action trên resource và ngữ cảnh hiện tại.
4. **Cache lookup:** chỉ sau khi có phạm vi đã xác minh mới tạo cache key và đọc entry phù hợp.
5. **Data access:** nếu cache miss, truy vấn database vẫn có tenant scope và điều kiện quyền.
6. **Response:** giới hạn dữ liệu trả về; áp dụng header cache thích hợp và ghi dấu kiểm toán cần thiết.

~~~mermaid
flowchart TD
    A[API request: tenant, resource] --> B{Authentication hợp lệ?}
    B -->|Không| X[401]
    B -->|Có| C[Resolve tenant + membership tại server]
    C --> D{Authorize action / resource / context}
    D -->|Deny| E[403 hoặc 404 theo chính sách]
    D -->|Allow| F[Tạo key từ scope đã xác minh]
    F --> G{Cache hit và entry đúng scope/version?}
    G -->|Có| H[Trả biểu diễn được phép]
    G -->|Không| I[Repository truy vấn có tenant/authz scope]
    I --> J[Lưu entry hợp lệ theo scope/TTL]
    J --> H
~~~

Trong một số thiết kế, cache có thể lưu dữ liệu dạng nội bộ và kiểm tra quyền ở cuối; cách này chỉ an toàn nếu **mọi nhánh trả dữ liệu** đều buộc đi qua một PEP hiện hành, kể cả cache hit, lỗi timeout và fallback. Sơ đồ trên ưu tiên thứ tự dễ kiểm chứng: **authorization trước khi phục vụ cached response**.

## 5. Thiết kế cache key không va chạm và không lộ scope

Cache key nên chứa các chiều cần thiết để phân biệt dữ liệu. Một mẫu khái niệm:

~~~text
<environment>:<service>:<representation-version>:
<tenant-scope>:<principal-or-access-scope>:
<resource-type>:<resource-id>:<resource-version>:
<query-or-representation>
~~~

Các thành phần phải **được chuẩn hóa và phân tách không mơ hồ**. Không nên nối tùy ý như `tenantId + userId + documentId`: `ab+c` và `a+bc` có thể tạo cùng chuỗi.

Ví dụ khóa chứa JSON array được mã hóa ổn định theo một thứ tự cố định:

~~~typescript
function documentCacheKey(args: {
  environment: string;
  verifiedTenantId: string;
  principalId: string;
  documentId: string;
  documentVersion: number;
}): string {
  return JSON.stringify([
    "document-detail",
    "v2",
    args.environment,
    args.verifiedTenantId,
    args.principalId,
    args.documentId,
    args.documentVersion
  ]);
}
~~~

Ví dụ này cố ý dùng **principal scope** để minh họa ranh giới an toàn. Với một loại dữ liệu được chứng minh là chia sẻ cho mọi thành viên tenant, có thể thay principal bằng **phạm vi truy cập được định nghĩa rõ**, đồng thời vẫn phải kiểm tra membership trước khi trả kết quả. Không suy đoán rằng `role=editor` là đủ làm khóa: hai editor có thể có quyền khác nhau theo owner, ACL hoặc ABAC.

### Những yếu tố phải cân nhắc trong key

- **Tenant ID đã xác minh:** dùng ID canonical của tenant, không tùy tiện dùng slug hiển thị hoặc tên tenant có thể đổi/tái sử dụng.
- **Principal hoặc access scope:** tùy chính sách; session ID chỉ khi nội dung thực sự phụ thuộc phiên.
- **Action/representation:** bản xem trước có thể có cột dữ liệu khác bản đầy đủ; các action có chính sách riêng.
- **Query:** list/search cần filter, sort, pagination cursor, trường chọn, locale và những tham số làm đổi kết quả. Chuẩn hóa giá trị/default trước khi tạo key.
- **Resource version:** nếu dùng dữ liệu bất biến theo version, key chứa version giúp tránh trả lại nội dung cũ.
- **Policy/membership revision:** quan trọng khi cache **quyết định cấp quyền** hoặc kết quả có phạm vi quyền thay đổi; phải có nguồn cập nhật và invalidation đáng tin.

**Không đặt token, mật khẩu, cookie hay thông tin bí mật vào cache key.** Cache key có thể xuất hiện trong metric, log, dashboard và công cụ vận hành. Khi ID cần che giấu, dùng mã định danh nội bộ đã kiểm soát hoặc HMAC/tokenization phù hợp; hash thuần của ID miền nhỏ có thể bị đoán.

**Prefix/namespace là biện pháp tổ chức dữ liệu**, không phải ranh giới phân quyền. Việc Redis key bắt đầu bằng `tenant:A:` không ngăn code hoặc tài khoản Redis có quyền rộng đọc khóa `tenant:B:` nếu không có PEP và cấu hình bảo mật tương ứng.

## 6. Ví dụ TypeScript: kiểm tra quyền trước khi trả cached response

Ta xây endpoint đọc chi tiết tài liệu. Chính sách giả định:

- User phải có membership active trong tenant yêu cầu.
- Tài liệu thuộc tenant đó, chưa bị xóa.
- User là owner, hoặc có role admin trong tenant, hoặc tài liệu được chia sẻ cho toàn tenant.
- Phải trả biểu diễn đúng `documentVersion` hiện tại.

Ví dụ sau dùng các interface giả định và nhấn mạnh ranh giới cache. Hàm `authorizeReadAndGetVersion` **không được** chỉ kiểm tra quyền chung `documents:read`; nó phải kiểm tra chính tài liệu, membership và policy ở server.

~~~typescript
type Principal = {
  userId: string; // Từ authentication đã xác thực
};

type ReadScope = {
  tenantId: string;
  documentId: string;
  documentVersion: number; // Đọc từ dữ liệu có thẩm quyền
};

type CachedDocument = {
  tenantId: string;
  documentId: string;
  documentVersion: number;
  title: string;
  body: string;
};

interface Authorization {
  authorizeReadAndGetVersion(args: {
    userId: string;
    requestedTenantId: string;
    documentId: string;
  }): Promise<ReadScope | null>;
}

interface DocumentRepository {
  // Thực thi lại tenant + authorization scope ở database.
  // Chỉ đọc đúng version đã được cấp phép ở thời điểm kiểm tra.
  loadReadableAtVersion(args: {
    userId: string;
    tenantId: string;
    documentId: string;
    documentVersion: number;
  }): Promise<CachedDocument | null>;
}

interface Cache {
  get(key: string): Promise<CachedDocument | null>;
  set(key: string, value: CachedDocument, ttlSeconds: number): Promise<void>;
}

async function getDocumentDetail(
  principal: Principal,
  requestedTenantId: string,
  documentId: string,
  authz: Authorization,
  repo: DocumentRepository,
  cache: Cache
): Promise<CachedDocument> {
  const scope = await authz.authorizeReadAndGetVersion({
    userId: principal.userId,
    requestedTenantId,
    documentId
  });

  // Bao gồm: không tồn tại, ngoài tenant hoặc không có quyền.
  if (!scope) throw new NotFoundError();

  // Không dùng requestedTenantId làm kết quả xác minh.
  const key = JSON.stringify([
    "document-detail",
    "v2",
    scope.tenantId,
    principal.userId,
    scope.documentId,
    scope.documentVersion
  ]);

  const cached = await cache.get(key);
  if (cached &&
      cached.tenantId === scope.tenantId &&
      cached.documentId === scope.documentId &&
      cached.documentVersion === scope.documentVersion) {
    return cached;
  }

  const document = await repo.loadReadableAtVersion({
    userId: principal.userId,
    tenantId: scope.tenantId,
    documentId: scope.documentId,
    documentVersion: scope.documentVersion
  });

  // Resource/permission có thể đổi giữa bước xác minh và load.
  if (!document) throw new ConflictOrNotFoundError();

  await cache.set(key, document, 60);
  return document;
}
~~~

**Điểm an toàn chính:** cache hit không được bỏ qua `authorizeReadAndGetVersion`. Bản thân cache giữ nội dung, còn quyền hiện tại được quyết định từ nguồn đáng tin cậy. Entry lưu tenant/document/version để kiểm tra thêm sau khi đọc; không tin một entry chỉ vì key khớp.

Ở mức database, hàm load khi cache miss cần biểu diễn điều kiện quyền kiểu sau:

~~~sql
SELECT d.id, d.tenant_id, d.version, d.title, d.body
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.version = $4
  AND d.deleted_at IS NULL
  AND (
    m.role = 'admin'
    OR d.owner_id = m.user_id
    OR d.visibility = 'tenant'
  );
~~~

Tham số `$1` là userId đáng tin, `$2` là documentId, `$3` là tenantId được xác minh, `$4` là phiên bản tài liệu. Trong production, policy có thể gồm thêm nhóm, ACL và ABAC; cả `authorizeReadAndGetVersion` và `loadReadableAtVersion` phải phản ánh cùng chính sách. Nên dùng cơ chế policy/query scope thống nhất để tránh hai cách đánh giá lệch nhau.

**Giới hạn của ví dụ:** việc kiểm tra quyền ở thời điểm T không thể ngăn mọi thay đổi đồng thời xảy ra ngay sau T nếu không có giao dịch/khóa/phiên bản phù hợp. Với thao tác **high-risk** hoặc yêu cầu thu hồi quyền tức thời, cần thiết kế tính nhất quán ở tầng server/database, không dùng TTL cache như cơ chế bảo đảm thực thi quyền.

Khi cache unavailable, có thể fallback truy vấn database **vẫn có điều kiện quyền**. Nếu policy hoặc membership store không thể xác minh, phải **fail closed**, không fallback sang đọc cache không kiểm tra.

## 7. Không cache một quyết định ALLOW như quyền vĩnh viễn

Lưu kết quả `canRead(user, doc) = true` có thể hữu ích ở hệ thống tải cao, nhưng có rủi ro khi quyền thay đổi:

~~~text
T0: User được cấp quyền đọc doc-21.
T1: Cache lưu ALLOW trong 10 phút.
T2: Admin thu hồi quyền của user.
T3: User yêu cầu lại doc-21.
T4: Nếu server tin ALLOW cũ, dữ liệu vẫn bị tiết lộ.
~~~

Đối với **authorization decision cache**, cần định nghĩa rõ:

| Thành phần key / vòng đời | Vì sao cần |
|---|---|
| Actor/subject và tenant đã xác minh | Không tái sử dụng quyết định của người hoặc tổ chức khác |
| Action cụ thể | `read` không tương đương `delete` |
| Resource ID, type và các thuộc tính liên quan | Tránh dùng quyết định của đối tượng A cho B |
| Policy revision / role & membership revision | Nhận biết thay đổi chính sách hoặc quyền người dùng |
| Context quan trọng | Trạng thái resource, thời gian, mức assurance, điều kiện ABAC |
| TTL và invalidation | Giới hạn thời gian quyết định cũ tồn tại |
| Default deny / fail closed | Thiếu dữ liệu hoặc key không đáng tin không được biến thành ALLOW |

Một `policyVersion` duy nhất chưa chắc đủ: quyền của user có thể bị thu hồi mà policy không đổi; quyền sở hữu hoặc trạng thái resource có thể thay đổi mà role không đổi. Cần theo dõi **các phiên bản của dữ liệu ảnh hưởng quyết định** hoặc đánh giá lại từ nguồn có thẩm quyền.

Không phải mọi điều kiện ngữ cảnh đều có thể cache an toàn trong TTL cố định. Ví dụ chính sách dựa vào thời điểm hiệu lực, vị trí, mức độ xác thực hiện thời hoặc trạng thái tài liệu thay đổi liên tục sẽ đòi hỏi TTL/invalidation phù hợp hoặc không cache quyết định. Với xóa, cấp quyền, chuyển tài sản và thao tác rủi ro cao, **kiểm tra quyền ngay tại thời điểm thực thi** thường đơn giản và đáng tin cậy hơn.

### Sự kiện vô hiệu hóa cache

Các tình huống nên kích hoạt invalidation hoặc đổi phiên bản key:

- Thành viên bị xóa, khóa, đổi role hoặc chuyển tenant.
- Thay owner, ACL, group membership hoặc quyền ủy quyền.
- Thay định nghĩa role, policy RBAC/ABAC và cấu hình tenant.
- Tài liệu đổi visibility, classification, trạng thái hoặc bị xóa.
- Bản ghi được chuyển phạm vi chia sẻ, dữ liệu được sửa hoặc xuất bản phiên bản mới.
- Session/step-up có tác động trực tiếp đến chính sách.

Event invalidation có thể đến trễ, thất lạc, hoặc đến không đúng thứ tự. Nếu yêu cầu **revocation ngay**, phải có kiểm tra quyền hiện hành không phụ thuộc việc listener đã chạy. **TTL ngắn chỉ thu hẹp cửa sổ stale**, không chứng minh dữ liệu luôn an toàn.

## 8. Các lớp cache cũng phải giữ cùng ranh giới

Một hệ thống thường có nhiều điểm cache. Không nên chỉ kiểm tra Redis rồi giả định mọi cache khác an toàn.

| Tầng cache | Rủi ro tenant boundary | Biện pháp |
|---|---|---|
| **In-memory L1** trong service | Map toàn cục theo ID, không theo tenant/user | Key có scope; invalidation hoặc TTL trên từng instance |
| **Redis/Memcached L2** | Service dùng chung namespace, quyền Redis quá rộng | Key có scope, ACL/network isolation, tránh truy vấn wildcard theo tenant không được cấp |
| **HTTP reverse proxy** | Cache response cá nhân hóa theo path | Bypass shared cache hoặc cấu hình rõ cache key/authorization |
| **CDN** | Một response của tenant A lưu dưới URL tenant B hoặc public path | Không cache nội dung riêng tư ở shared edge trừ khi có kiến trúc cô lập đã xác minh |
| **Browser / service worker** | Đăng xuất, đổi tenant nhưng dữ liệu user cũ còn trong client cache | Phân vùng và xóa cache theo user/tenant, chính sách lưu trữ phù hợp |
| **Object storage / file preview** | Blob hoặc signed URL bị dùng ngoài tenant | Đối chiếu quyền khi tạo URL; TTL ngắn, scope và cache policy nhất quán |
| **Job nền / batch export** | Worker cache data theo job ID, mất tenant context | Truyền tenant và service principal được ủy quyền, kiểm tra lại phạm vi dữ liệu |

Đối với API có thông tin nhạy cảm, mặc định an toàn thường là:

~~~http
Cache-Control: private, no-store
~~~

`private` quy định shared cache không được lưu response, còn `no-store` yêu cầu cache không lưu response. Kết hợp này thường có ích để thể hiện ý định bảo vệ, dù `no-store` đã là chỉ thị mạnh hơn. Với response có dữ liệu cá nhân hoặc biến đổi theo principal, không nên mặc định cho CDN cache chỉ vì URL có tenant ID.

**`Vary: Authorization` không phải biện pháp phân quyền đầy đủ.** Nó chỉ ảnh hưởng việc chọn bản HTTP cache, không thay thế việc kiểm tra Bearer token/tenant hay cơ chế phân vùng và vô hiệu hóa nội dung. Cấu hình proxy/CDN cần được kiểm chứng trên thực tế; với dữ liệu nhạy cảm nên dùng bypass hoặc `no-store` khi chưa chứng minh được an toàn.

Nếu dùng signed URL để tải file, URL có thể được xem như **bearer capability** trong thời hạn hiệu lực. Đừng đưa URL vào log công khai, tránh TTL quá dài, giới hạn resource/method và cân nhắc cơ chế thu hồi; không mặc định cache edge sẽ lập tức dừng phục vụ khi ACL tài liệu thay đổi.

## 9. List, search, count và negative caching

Một cache chỉ theo `tenantId + query` đặc biệt nguy hiểm với tìm kiếm: kết quả có thể khác nhau giữa các user trong cùng tenant. Các trường thường phải được xem xét gồm **principal, quyền đối tượng, filter, sort, cursor, permission revision, dataset revision**.

Ví dụ sai:

~~~typescript
// Sai nếu kết quả phụ thuộc quyền của người gọi.
const key = "search:" + tenantId + ":" + query;
return cache.get(key);
~~~

Ví dụ định hướng:

~~~typescript
const key = JSON.stringify([
  "search-documents",
  "v3",
  verifiedTenantId,
  principal.userId,
  normalizedQuery,
  normalizedSort,
  canonicalCursor,
  effectivePermissionRevision,
  datasetRevision
]);
~~~

`effectivePermissionRevision` phải được tính từ nguồn server thực sự phản ánh quyền của user; `datasetRevision` hoặc invalidation phải phản ánh nội dung có thể thay đổi kết quả. Nếu không có cơ chế version đáng tin, nên giảm phạm vi caching hoặc bỏ cache list nhạy cảm, rồi tối ưu bằng query/index trước.

**Count cũng là dữ liệu:** nếu user được xem 5 tài liệu nhưng tổng tenant có 500, trả `count=500` từ cache dùng chung có thể tiết lộ quy mô thông tin ngoài quyền. Export/report cần cùng bộ lọc quyền như list và search.

**Negative caching** (lưu kết quả không tìm thấy) cũng cần scope:

- `404` do user A không có quyền đọc doc-21 không được thành một `document:21:not_found` dùng chung cho user B có quyền.
- `403` do role thiếu quyền không được lưu theo tenant đơn thuần rồi từ chối admin hợp lệ.
- Tài liệu vừa được tạo, ACL vừa cấp hoặc membership vừa đổi có thể làm negative cache trở nên lỗi thời.
- Tránh phân biệt 404 “không tồn tại” với 404 “không có quyền” qua response và cache metadata công khai, vì có thể lộ sự tồn tại của đối tượng.

Đối với dữ liệu nhạy cảm, một lựa chọn đơn giản là **không cache 403/404 theo object**; hoặc cache theo principal + tenant + action + resource + context với TTL/invalidation phù hợp và không dùng chúng để bỏ qua policy hiện tại.

## 10. Cập nhật, xóa và xử lý thay đổi tenant

### 10.1. Invalidation sau mutation

Khi sửa tài liệu:

1. Kiểm tra quyền `document:update` tại server với tenant/object scope.
2. Ghi dữ liệu trong transaction; tăng `documentVersion` hoặc revision phù hợp.
3. Ghi outbox/invalidation event trong cùng transaction nếu phải phát sang hệ cache khác.
4. Sau commit, xóa hoặc để phiên bản key cũ hết TTL, đồng thời tránh đọc lại dữ liệu cũ.
5. Truy vấn tiếp theo dùng phiên bản hiện hành; tuyệt đối không phục vụ stale entry khi phiên bản đã không phù hợp.

Không phát invalidation cho mutation chưa commit theo cách khiến cache nạp lại dữ liệu sai trước khi transaction hoàn tất. Với nhiều service, xử lý event trùng và lệch thứ tự bằng version/tombstone; việc “xóa key” đơn thuần dễ gặp race khi request cũ ghi lại dữ liệu stale sau khi invalidation.

### 10.2. Chuyển đổi tenant trên giao diện

Người dùng có thể thuộc A và B rồi chuyển tenant trong cùng một phiên đăng nhập. Cache phía trình duyệt hoặc server không được dùng `currentTenant` toàn cục gắn với một user theo cách request A và B tranh chấp trạng thái. Mỗi request phải xác định tenant và context riêng, xác minh membership và dùng cache scope tương ứng.

Không tin vào chỉ thị `X-Tenant-Id` đã lưu ở client mà bỏ xác minh. Khi user rời A, mọi phản hồi cache dành cho A không còn được phục vụ cho user đó, kể cả khi họ vẫn có quyền ở B.

### 10.3. Xóa tenant, đổi slug, chuyển dữ liệu

Nếu tenant bị xóa hoặc chuyển trạng thái suspended, đừng chỉ xóa Redis prefix rồi cho rằng đủ: còn L1, CDN, browser, object storage hoặc job export. Nếu tenant đổi tên/slug, dùng **canonical tenant ID** để tránh nhầm các tên đã tái sử dụng. Với việc chuyển tài nguyên giữa tenant, nên coi đó là thay đổi ranh giới bảo mật có kiểm tra quyền kép và invalidation ở cả phạm vi nguồn lẫn đích.

## 11. Những lỗi thường gặp

| Sai sót | Hậu quả | Cách khắc phục |
|---|---|---|
| Cache key chỉ có documentId | Trả tài liệu tenant khác hoặc user khác | Key có tenant và access scope phù hợp |
| Key có tenant nhưng cache hit trước authz | BOLA/IDOR khi người ngoài tenant dùng ID đã cache | Bắt buộc PEP hiện hành trước khi trả |
| Lấy tenant từ header tùy ý và coi là đã xác minh | Người dùng chọn tenant khác để đọc cache | Resolve tenant + membership phía server |
| Cache tenant-wide cho tài liệu private | Thành viên cùng tenant đọc dữ liệu người khác | Tách theo principal hoặc phạm vi quyền đã chứng minh |
| Cache quyết định ALLOW không invalidation | Quyền bị thu hồi vẫn được dùng | Recheck/invalidate theo membership, ACL và policy |
| Dùng TTL để bảo đảm revoke ngay | Có cửa sổ lộ dữ liệu khi TTL chưa hết | Kiểm tra nguồn quyền hiện hành, fail closed |
| Cache list nhưng count/export query rộng hơn | Rò rỉ thông tin gián tiếp | Dùng policy scope nhất quán |
| 404 của user A cache cho user B | Che dữ liệu mà B được đọc | Negative cache có auth scope hoặc không cache |
| CDN lưu response private theo URL | Trả dữ liệu cá nhân cho người khác | `no-store` / bypass shared cache |
| L1 invalidation chỉ trên một instance | Node còn lại phục vụ dữ liệu cũ | Versioned keys hoặc invalidation đến mọi instance |
| Redis cache fallback khi PDP lỗi | Biến sự cố hạ tầng thành vượt quyền | Không trả dữ liệu khi không xác minh được quyền |
| Raw key ghép chuỗi không escape | Va chạm khóa, cache poisoning | Canonical key encoding, validate input |
| Cache entry chứa token hoặc secret | Lộ credential qua cache/log/ops | Chỉ lưu dữ liệu cần thiết, bảo vệ key/entry |

Cache hit rate cao không có ý nghĩa nếu key hoặc policy sai. Khi tối ưu, hãy đo hit/miss riêng theo loại cache và chính sách; tránh đưa userId/documentId có độ đa dạng lớn vào nhãn metric để không làm tăng cardinality. Audit truy cập bị từ chối vẫn phải hoạt động nếu request chạm cache; không để đường cache bỏ qua logging/authorization enforcement.

## 12. Ma trận kiểm thử cache tenant boundary

Thiết lập Tenant A và B có document ID trùng nhau ở tầng dữ liệu, người dùng với role khác nhau, tài liệu private và tenant-visible, cùng một cache L1/L2 được chia sẻ giữa các request. Test phải **warm cache** bằng request hợp lệ trước, rồi thử request không được phép; chỉ test cache miss thường không phát hiện lỗ hổng.

| Kịch bản | Kết quả mong đợi |
|---|---|
| User A đọc doc-21 tenant A, cache miss rồi hit | Cùng dữ liệu hợp lệ, không thay kết quả phân quyền |
| User B đọc doc-21 tenant B sau khi A làm nóng cache | Chỉ dữ liệu của B, không nhận entry A |
| User ngoài tenant A đoán doc-21 đã cache ở A | 403/404 theo chính sách, không nhận body A |
| Reader A thử đọc private doc của admin A sau khi admin warm cache | Từ chối; không dùng entry admin |
| Editor A và admin A cùng role nhưng ACL/owner khác | Quyền từng user vẫn được đánh giá |
| User thuộc A và B liên tục đổi tenant trên cùng session | Không trộn key, response hoặc dữ liệu client |
| Admin A bị thu hồi membership khi cache còn entry | Request tiếp theo bị từ chối theo chính sách thu hồi |
| Document đổi owner hoặc `visibility` từ tenant thành private | Cache cũ không vượt qua policy mới |
| Role/permission được cấp sau một 403/404 đã cache | Người mới có quyền không bị negative cache sai chặn |
| Tài liệu được sửa và version tăng | Không trả body phiên bản cũ khi không cho phép |
| Hai request cạnh tranh: update/invalidation và fill cache | Không ghi lại dữ liệu stale thành entry hiện hành |
| Search/list cùng query nhưng hai user thấy tập tài liệu khác nhau | Kết quả và count đúng quyền từng user |
| Export chạy từ job có service principal và tenant | Chỉ dữ liệu tenant/scope được ủy quyền |
| PDP hoặc membership store tạm lỗi nhưng cache còn entry | Fail closed, không trả entry chỉ nhờ key tồn tại |
| CDN/reverse proxy có response private từ A | B không nhận body của A |
| Cache key có ký tự đặc biệt hoặc trường mơ hồ | Không collision hoặc cache poisoning |
| Tenant bị xóa, suspended, đổi slug hoặc resource chuyển tenant | Không dùng lại response ở ranh giới cũ |
| Cache chứa 404 do tài liệu private với user A | User được cấp quyền không chịu kết quả âm sai |
| Redis bị khởi động lại/mất dữ liệu | Database fallback vẫn có tenant/authz scope |
| Log/caching metrics khi truy cập trái quyền | Không lộ token, nội dung hoặc thông tin tenant khác |

### Kiểm thử kỹ thuật cần có

1. **Integration với cache thật:** ít nhất một bài kiểm thử có Redis hoặc adapter thực, cùng keyspace, hai tenant, hai user, cache miss/hit.
2. **Khác quyền trong một tenant:** owner, admin, reader, role bị thu hồi và ABAC theo trạng thái tài liệu.
3. **Concurrency:** thay role, owner, visibility, documentVersion trong lúc request đang chạy; kiểm tra quy tắc nhất quán đã công bố.
4. **Các tầng cache:** xác minh cấu hình L1, L2, CDN, HTTP headers và service worker trong môi trường phù hợp.
5. **Phân tích rò rỉ:** status 403/404, count, pagination, error body, cache header và truy vấn audit không cung cấp thông tin ngoài quyền.
6. **Không phụ thuộc cache:** khi Redis trả lỗi/timeout, luồng truy cập phải giữ nguyên bảo vệ tenant tại database.
7. **Mutation/invalidation:** test sự kiện trễ, gửi trùng, mất event, version thay đổi và tenant switch.

## 13. Checklist thiết kế và vận hành

- [ ] Phân loại dữ liệu cache theo **global / tenant / principal / action-resource context** trước khi đặt key.
- [ ] Tạo `verifiedTenantId` từ ngữ cảnh server đã kiểm tra; không tin tenant do client khai.
- [ ] Bắt buộc phân quyền **trước khi trả kết quả cache hit**, gồm RBAC, ABAC, ownership, membership và tenant.
- [ ] Key có đủ tenant, subject/access scope, loại dữ liệu, resource, query/representation và version cần thiết.
- [ ] Cache entry có metadata tenant/resource/version để kiểm tra phòng vệ bổ sung; không chứa credential.
- [ ] Cache miss vẫn truy vấn repository có điều kiện tenant và quyền; fallback cũng như vậy.
- [ ] Invalidate/version các thay đổi membership, ACL, owner, policy, visibility và dữ liệu; không dùng TTL để hứa revoke tức thì.
- [ ] Không cache quyết định high-risk thành quyền lâu dài; fail closed nếu thiếu nguồn xác thực/phân quyền.
- [ ] Kiểm tra shared HTTP cache/CDN, browser, L1/L2, background job, file preview/download.
- [ ] Test **warm cache → đổi principal/tenant/role/resource state** và concurrent invalidation, gồm count/search/export.
- [ ] Giới hạn quyền truy cập cache, khóa, log và metrics theo nhu cầu vận hành, không để cache trở thành kho rò dữ liệu.

### Tự kiểm tra

1. Vì sao `document:{id}` không an toàn dù ID tài liệu là UUID duy nhất toàn hệ thống?
2. Khi cả An và Bình cùng ở tenant A nhưng chỉ An sở hữu một tài liệu private, khóa `tenant:A:doc:21` còn thiếu điều kiện gì?
3. Vì sao bước phân quyền nên chạy trước cache hit ngay cả khi key đã chứa `tenantId`?
4. Khi admin thu hồi quyền của user nhưng cache `ALLOW` còn TTL 10 phút, nguy cơ xuất hiện ở đâu?
5. Một `404` được cache cho người dùng không có quyền có thể gây lỗi gì khi người khác được cấp quyền?
6. Vì sao một bản search có query giống nhau chưa chắc được phép dùng chung giữa hai user?
7. Có thể làm gì để tránh response riêng tư bị CDN lưu dưới URL tenant và phục vụ cho người khác?
8. Khi sự kiện invalidation đến muộn hoặc cache tạm ngừng hoạt động, hệ thống phải giữ những bảo đảm truy cập nào?

**Ghi nhớ:** Cache là lớp tối ưu hóa hiệu năng, nhưng mọi entry đều phải tuân theo **ranh giới tenant và quyết định cấp quyền hiện hành**. Tenant ID trong key chỉ là một phần: hệ thống cần xác minh principal, action, resource và context phía server, định nghĩa phạm vi chia sẻ cache rõ ràng, vô hiệu hóa khi quyền/dữ liệu đổi và kiểm thử cả các nhánh cache hit, miss, retry lẫn tải đồng thời.
