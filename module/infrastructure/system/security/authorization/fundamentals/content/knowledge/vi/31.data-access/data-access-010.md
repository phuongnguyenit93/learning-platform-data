# Cache data authorization — Phân quyền truy cập dữ liệu được lưu đệm

> **Chương:** Data access  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nền tảng phân quyền theo chủ thể, hành động, tài nguyên và ngữ cảnh; phân biệt xác thực với quyết định cấp quyền, thực hành RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi trên server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Cache giúp ứng dụng phản hồi nhanh bằng cách sử dụng kết quả đã tính hoặc dữ liệu đã truy vấn trước đó. Tuy nhiên, một kết quả được lưu đệm có thể được dùng lại **sau khi quyền thay đổi**, hoặc vô tình trả cho **người dùng hay tenant khác**. Vì thế, **cache phải nằm trong ranh giới thực thi phân quyền**, thay vì được xem như một đường tắt bỏ qua kiểm tra quyền.

Ví dụ, hệ thống SaaS quản lý tài liệu có hai tenant `acme` và `beta`. Nhân viên An ở tenant `acme` yêu cầu tài liệu `doc_17`. Một cache theo khóa `document:doc_17` có thể phục vụ nhanh cho An; nhưng nếu API dùng lại cùng khóa cho người dùng khác mà không kiểm tra quyền trên server, dữ liệu của An có thể bị lộ. Nguy hiểm hơn, An có thể bị thu hồi quyền nhưng vẫn đọc được bản sao còn nằm trong cache.

Bài này tập trung vào việc bảo toàn **quyết định cấp quyền** và **phạm vi dữ liệu được phép truy cập** khi sử dụng Redis, bộ nhớ ứng dụng, cache HTTP/CDN, cache của các dịch vụ và cache kết quả từ hệ thống đánh giá chính sách.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt cache dữ liệu, cache response, cache quyết định cấp quyền và cache thuộc tính dùng để đánh giá quyền.
2. Thiết kế cache key có phân vùng tenant và các thành phần phạm vi cấp quyền cần thiết.
3. Xác định khi nào phải đánh giá quyền trước khi đọc cache, khi nào có thể tái sử dụng kết quả đánh giá quyền, và điều kiện nào khiến kết quả cũ mất hiệu lực.
4. Xử lý thay đổi vai trò, quyền cấp đối tượng, chủ sở hữu tài nguyên, chính sách và trạng thái tenant khi cache còn tồn tại.
5. Tránh lộ dữ liệu qua CDN, HTTP `304 Not Modified`, cache trình duyệt, API và các worker.
6. Viết kiểm thử cho rò rỉ liên tenant, IDOR/BOLA, thu hồi quyền và race condition.

## 2. Vì sao cache có thể gây sai phân quyền?

Trong một yêu cầu thông thường, server xác định chủ thể đã xác thực, tải đối tượng, đánh giá chính sách rồi trả về dữ liệu trong phạm vi được phép. Cache có thể tạo ra ba lỗi khác nhau:

- **Trả nhầm dữ liệu:** dữ liệu tạo cho tenant hoặc user A được trả cho tenant hoặc user B.
- **Trả dữ liệu không còn hợp lệ:** kết quả được tạo lúc người dùng có quyền nhưng sau đó họ đã bị thu hồi quyền.
- **Lặp lại quyết định sai phạm vi:** quyết định `allow` cho hành động `read` trên đối tượng X được tái dùng cho hành động `download`, đối tượng Y hoặc ngữ cảnh khác.

Các lỗi này xảy ra kể cả khi **authentication** thành công. Đăng nhập hợp lệ chỉ xác nhận danh tính; **authorization** phải xác nhận hành động và phạm vi truy cập tương ứng trên mỗi luồng.

| Loại cache | Nội dung ví dụ | Sai lầm dễ gặp |
|---|---|---|
| **Data/object cache** | JSON của `invoice_57`, hồ sơ khách hàng | Khóa chỉ gồm ID, bỏ tenant và quyền xem của từng đối tượng |
| **Response cache** | Body trả về từ `GET /orders` | Cache chung một response có bộ lọc theo người dùng |
| **Authorization decision cache** | Kết quả PDP: `allow=true` | Dùng lại quyết định sau khi thay đổi role, policy, MFA hoặc ACL |
| **Identity/attribute cache** | Nhóm, role, trạng thái tài khoản, quan hệ sở hữu | Thuộc tính cũ khiến policy cấp nhầm quyền |
| **CDN/browser cache** | Response, bản tải tệp, ảnh/hồ sơ riêng tư | Tài nguyên được lưu công khai hoặc còn truy cập trên thiết bị dùng chung |
| **Computed/report cache** | Báo cáo tổng hợp, kết quả truy vấn theo dòng/cột | Bộ lọc hàng và cột được tạo cho một scope nhưng dùng lại cho scope rộng hơn |

**Quy tắc trung tâm:** dữ liệu lấy từ cache vẫn là dữ liệu có điều kiện truy cập. Việc kết quả đến từ Redis, CDN hay database không làm thay đổi quyền của người gọi.

## 3. Gắn quyết định cấp quyền với khóa cache

Một quyết định cấp quyền đầy đủ phụ thuộc vào:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| **Subject** | Ai đang yêu cầu? User, service account, tenant, role, nhóm, quyền cấp riêng? |
| **Action** | `read`, `download`, `export`, `update`, `share` hay hành động khác? |
| **Resource** | Loại tài nguyên, ID, tenant sở hữu, chủ sở hữu/ACL, phân loại dữ liệu? |
| **Context** | Thời gian, trạng thái tài khoản, MFA, thiết bị, mục đích, chính sách hiện hành? |
| **Effective scope** | Chính xác những bản ghi, cột hoặc đối tượng nào được phép đọc? |

Không có một công thức cache key đúng cho tất cả dữ liệu. Key phải phù hợp **cách phân quyền và phạm vi dùng lại**. Nếu một key gom các request có quyền khác nhau, dữ liệu không được lưu chung dưới key đó.

### 3.1. Phân vùng theo tenant

Ví dụ sai:

```text
cache key = "invoice:57"
```

Tenant A và tenant B có thể cùng dùng ID `57`. Nếu kết quả nằm trong một cache dùng chung, tenant B có thể nhận dữ liệu tenant A.

Ví dụ tốt hơn cho **cache đối tượng nền**:

```text
cache key = "invoice:tenant_A:57:v12"
```

Nhưng **thêm tenant vào key chưa tự tạo ra phân quyền**. Một user khác trong tenant A vẫn có thể không được xem hóa đơn này. Server phải kiểm tra quyền trên đối tượng **trước khi trả nội dung**. Nếu key dùng cho response đã lọc riêng theo subject, cần tách thêm theo phạm vi phù hợp.

### 3.2. Phạm vi theo người dùng, dòng và cột

Hai analyst cùng tenant có thể được truy cập các vùng dữ liệu khác nhau; một bản báo cáo tổng hợp của khu vực Bắc không thể phục vụ nguyên vẹn cho người chỉ được xem khu vực Nam.

Các hướng thiết kế phổ biến:

1. **Cache dữ liệu chuẩn theo tenant/resource**, rồi **kiểm tra quyền tại mỗi request** và chỉ trả phần được phép. Cần tránh đưa cột nhạy cảm vào response và không để dữ liệu lấy từ cache vượt qua PEP.
2. **Cache kết quả theo phạm vi hiệu lực** đã được server chuẩn hóa: tenant + danh sách vùng/cột/điều kiện + phiên bản quyền/policy nếu phù hợp. Phạm vi phải do server tính, không tin một `scopeHash` do client gửi.
3. **Cache riêng cho từng subject** nếu quyền phụ thuộc mạnh vào user, ownership hoặc ACL, kết hợp kiểm tra hiệu lực khi quyền có thể thay đổi.

Ví dụ khóa response đã tách phạm vi:

```text
orders:list:t=tenant_A:s=user_42:scope=HMAC(canonicalScope):policy=8:page=2
```

`canonicalScope` có thể bao gồm khu vực, cột, bộ lọc, phân trang, locale và những tham số **thực sự ảnh hưởng tới response**. `HMAC` ở đây là phương án tạo định danh ổn định mà không đưa trực tiếp thông tin nhạy cảm vào key; quyền được thực thi bởi PDP/PEP, không phải bởi HMAC. Phiên bản `policy=8` chỉ có ý nghĩa nếu ứng dụng biết phiên bản đang hiệu lực từ nguồn đáng tin cậy.

Không đặt raw access token, cookie phiên, PII hoặc thông tin mật vào cache key vì các khóa này thường xuất hiện trong công cụ giám sát và log.

## 4. Đặt kiểm tra quyền đúng vị trí trong luồng cache

Sơ đồ dưới đây mô tả đường đi an toàn cho một API đọc tài nguyên riêng tư:

```mermaid
flowchart TD
    A[Request đã xác thực] --> B[Nhận subject và tenant từ server]
    B --> C[Tải metadata cần thiết về resource]
    C --> D{PDP cho phép action trên resource?}
    D -->|Không| E[Trả 403/404, audit quyết định]
    D -->|Có| F[Xác định effective scope và phiên bản]
    F --> G[Tạo cache key tin cậy theo phạm vi]
    G --> H{Cache hit?}
    H -->|Có| I[Kiểm tra bản cache còn hiệu lực]
    H -->|Không| J[Truy vấn dữ liệu theo tenant/ACL]
    I -->|Không hợp lệ| J
    I -->|Hợp lệ| K[Chỉ trả dữ liệu trong scope đã duyệt]
    J --> L[Biên soạn response và cache theo chính sách]
    L --> K
```

**Điểm kiểm tra quyền (PEP)** nằm trên server và bao phủ **cả cache hit lẫn cache miss**. Trường hợp dữ liệu đã được lưu sau khi kiểm tra quyền ở lần đầu không bảo đảm quyền lần sau vẫn đúng.

Có trường hợp cache decision cho phép bỏ qua việc gọi PDP ở mỗi request. Điều này chỉ an toàn khi chính sách định nghĩa rõ **thời hạn hợp lệ, đầy đủ key, nguồn cập nhật phiên bản và cơ chế thu hồi**. Mức bảo đảm cuối cùng phụ thuộc vào độ trễ đồng bộ quyền và cơ chế vô hiệu hóa cache; không nên tuyên bố thu hồi tức thời nếu hệ thống chỉ dựa vào TTL.

### 4.1. Trình tự với data cache

Tầng dữ liệu có thể lưu một invoice đầy đủ theo key `tenantId:invoiceId`, trong khi API quyết định người nào được xem. Luồng đúng là:

1. Xác thực người gọi, xác định tenant và hành động.
2. Tải đủ metadata quyền/ACL (từ nguồn thích hợp), đánh giá chính sách.
3. Từ chối nếu không đủ quyền; khi cho phép, nhận phạm vi dữ liệu cụ thể.
4. Đọc dữ liệu trong cache hoặc database; kiểm tra tenant và phiên bản nếu cần.
5. Áp dụng phạm vi trường/dòng đã được phê duyệt; chỉ trả dữ liệu được phép.

Nếu bước 4 tải raw object có trường nhạy cảm, cần đảm bảo nó chỉ tồn tại trong lớp server tin cậy, không bị serialization, tracing, debugging hay cache response vô tình phát tán. Trong hệ thống cần tính chặt chẽ cao, có thể truy vấn/lưu những projection riêng theo chính sách thay vì giữ raw object rộng quyền.

### 4.2. Trình tự với response cache

Response cache có thể gồm dữ liệu đã lọc theo ACL. Khi cache key được tạo chỉ từ URL (`/orders?status=open`), hai người dùng cùng URL có thể nhận body giống nhau dù scope khác biệt.

Với nội dung riêng tư, thường chọn **không dùng shared cache** hoặc phân vùng đủ chặt và áp dụng authorization ở gateway/API trước khi tra cache. Nếu dùng CDN hay reverse proxy, phải cấu hình cơ chế auth trước cache lookup theo cách nền tảng thực sự hỗ trợ; không mặc định CDN hiểu chính sách ứng dụng.

## 5. Cache quyết định phân quyền (PDP decision caching)

Một hệ thống có thể hỏi PDP rất nhiều lần cho cùng subject/action/resource, đặc biệt khi truy vấn danh sách. Caching quyết định giúp giảm độ trễ nhưng dễ trở thành nguồn cấp quyền lỗi thời.

Ví dụ **không an toàn**:

```text
key = "canRead:user_42"
value = true
```

Key này bỏ qua action, resource, tenant, phiên bản quyền và ngữ cảnh. Quyền đọc một bản ghi sẽ có nguy cơ biến thành quyền đọc toàn bộ bản ghi.

Một cấu trúc có kiểm soát hơn có thể bao gồm:

```text
decision:{tenantId}:{subjectId}:{action}:{resourceType}:{resourceId}:
         {subjectEntitlementVersion}:{resourceAclVersion}:{policyVersion}:{contextClass}
```

Dấu `contextClass` chỉ dùng nếu ngữ cảnh có thể được chuẩn hóa thành những nhóm đủ an toàn. Các điều kiện biến động liên tục (ví dụ giao dịch vừa vượt mức rủi ro, MFA vừa hết hạn, mạng/IP thay đổi) có thể làm decision cache không phù hợp.

### 5.1. Điều kiện để cache quyết định `allow`

Chỉ cân nhắc cache khi:

- Tất cả đầu vào ảnh hưởng đến chính sách được đưa vào key hoặc được bảo đảm ổn định trong thời hạn cache.
- Có cơ chế biết role/ACL/policy đã đổi và vô hiệu hóa hoặc tạo key mới.
- Thời hạn (TTL) phù hợp mức độ nhạy cảm và yêu cầu thu hồi.
- Quyết định đã gắn với action, resource, tenant và subject, tránh reuse chéo.
- Hệ thống có hành vi rõ ràng khi dịch vụ xác định quyền gặp lỗi.

Ví dụ, đối với `read` tài liệu nội bộ ít nhạy cảm, một quyết định với TTL rất ngắn và `aclVersion` có thể chấp nhận theo mô hình rủi ro tổ chức. Đối với `approve-payment`, `delete-tenant`, `download-sensitive-export` hoặc hành động đòi hỏi MFA mới, thường nên đánh giá lại tại thời điểm hành động, sử dụng trạng thái đáng tin cậy.

**Không cache `allow` vô hạn.** Caching `deny` cũng cần giới hạn: quyền mới cấp có thể chưa có hiệu lực đến khi cache hết hạn. Khi dùng default-deny, lỗi PDP/không lấy được phiên bản quyền phải dẫn tới từ chối hoặc cách xử lý fail-closed phù hợp; không phục vụ một kết quả `allow` cũ chỉ vì PDP tạm thời không sẵn sàng.

### 5.2. Caching thuộc tính xác thực khác caching quyền

Việc cache `user.roles`, `user.groups` hoặc claims từ JWT không đồng nghĩa các giá trị còn hiệu lực. Token có thể còn hạn sau khi admin đã vô hiệu hóa tài khoản. Nếu policy yêu cầu thu hồi nhanh, phải kết hợp nguồn thông tin phiên bản quyền/phiên đăng nhập, introspection, sự kiện vô hiệu hóa hoặc cơ chế khác đáp ứng thời hạn thu hồi đã xác định.

Một service account có thể được phép gọi dịch vụ cache, nhưng điều đó **không** tự cấp quyền nghiệp vụ cho user mà nó đại diện. Các service ở sau cần nhận và xác minh ngữ cảnh người dùng được ủy quyền phù hợp.

## 6. Ví dụ TypeScript: bảo vệ cache hit và cache miss

Giả định hệ thống có invoice ở nhiều tenant; mỗi invoice có ACL riêng, và policy có thể chỉ cho phép người dùng thấy một số trường. Đây là **mã giả minh họa kiến trúc**, các hàm hạ tầng phải được hiện thực trong ứng dụng thực tế.

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
};

type InvoiceMeta = {
  id: string;
  tenantId: string;
  aclVersion: number;
  dataVersion: number;
};

type Decision =
  | { allow: false; reason: string }
  | { allow: true; fields: Array<"id" | "amount" | "customerName"> };

type Invoice = {
  id: string;
  tenantId: string;
  amount: number;
  customerName: string;
  internalMemo: string;  // Không thuộc danh sách trường được API công bố
};

function projectInvoice(
  invoice: Invoice,
  allowedFields: Array<"id" | "amount" | "customerName">
): Record<string, string | number> {
  const out: Record<string, string | number> = {};
  for (const field of allowedFields) {
    out[field] = invoice[field];
  }
  return out;
}

async function getInvoice(
  authenticatedUserId: string,
  requestedInvoiceId: string
) {
  const subject: Subject = await loadSubject(authenticatedUserId);
  if (!subject.active) throw new HttpError(403, "Access denied");

  // Lookup theo tenant lấy từ identity đã xác thực, không theo client input.
  const meta: InvoiceMeta | null = await loadInvoiceMetaWithinTenant(
    subject.tenantId, requestedInvoiceId
  );
  if (!meta) throw new HttpError(404, "Invoice not found");

  // Mỗi request đều quyết định quyền xem đúng object và scope hiện hành.
  const decision: Decision = await authorize({
    subject,
    action: "invoice:read",
    resource: meta,
    context: { requestTime: new Date() }
  });
  if (!decision.allow) throw new HttpError(403, "Access denied");

  // Dữ liệu dùng chung ở tầng server vẫn được phân vùng theo tenant và version.
  const cacheKey = [
    "invoice", "v1", meta.tenantId, meta.id, meta.dataVersion
  ].join(":");

  let invoice: Invoice | null = await cache.getJson<Invoice>(cacheKey);
  if (!invoice) {
    invoice = await loadInvoiceWithinTenant(meta.tenantId, meta.id);
    if (!invoice) throw new HttpError(404, "Invoice not found");
    await cache.setJson(cacheKey, invoice, { ttlSeconds: 60 });
  }

  // Bảo vệ dữ liệu ngay cả khi key cache hoặc dữ liệu có sai lệch.
  if (invoice.tenantId !== subject.tenantId || invoice.id !== meta.id) {
    throw new HttpError(403, "Access denied");
  }

  return projectInvoice(invoice, decision.fields);
}
```

Trong ví dụ này:

- `loadInvoiceMetaWithinTenant` bắt buộc gắn tenant tin cậy vào truy vấn.
- `authorize` phải dùng ACL/thuộc tính hiện hành và trả về tập trường được phép.
- Cache lưu invoice ở **tầng server riêng tư**; dữ liệu raw không được gửi trực tiếp cho client.
- Key có `dataVersion` để phân biệt bản dữ liệu sau chỉnh sửa.
- Trước khi trả về vẫn kiểm tra object thuộc tenant và chọn trường theo quyền hiện tại.
- `cache.getJson` và `cache.setJson` là giao diện giả định, không phải API chuẩn của Redis.

**Giới hạn quan trọng:** nếu invoice hoặc ACL thay đổi giữa lúc lấy metadata, đánh giá quyền và tải nội dung, một triển khai cần cơ chế nhất quán thích hợp (transaction/snapshot, phiên bản ACL, kiểm tra lại version hoặc chính sách bảo thủ). Đối với hành động có rủi ro cao, không thể chỉ dựa vào thứ tự gọi hàm để loại trừ hoàn toàn race condition.

### 6.1. Cache danh sách có phạm vi hàng

Với endpoint `GET /orders`, policy có thể trả về `allowedRegionIds` và `allowedColumns`. Truy vấn database phải áp scope ở server, kể cả cache miss:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE tenant_id = $1
  AND region_id = ANY($2::text[])
ORDER BY created_at DESC, order_id DESC
LIMIT $3;
```

Các tham số đến từ tenant đã xác thực, phạm vi khu vực do policy xác định và page size hợp lệ. Không lấy `allowedRegionIds` từ query parameter rồi coi đó là quyền người dùng. Khi cache kết quả danh sách, key phải phản ánh đủ `tenantId`, scope đã chuẩn hóa, bộ lọc, cột, sort, cursor/pagination và version cần thiết.

Với các truy vấn có điều kiện phức tạp theo từng dòng hoặc policy ở database (row-level security), cách đơn giản và an toàn nhất thường là giữ PEP/RLS trên đường đọc thực tế, hoặc không cache kết quả dùng chung nếu không chứng minh được hai request có cùng phạm vi.

## 7. Thu hồi quyền, cập nhật chính sách và invalidation

Cache tạo ra một bản sao của dữ liệu/quyết định tại thời điểm trước. Khi một thuộc tính ảnh hưởng đến quyền thay đổi, cache liên quan phải được coi là có nguy cơ lỗi thời:

| Sự kiện | Những gì có thể cần vô hiệu hóa hoặc đánh giá lại |
|---|---|
| Thu hồi role/quyền của user | Decision cache, response cache riêng của user, thuộc tính role |
| User chuyển phòng ban hoặc tenant | Scope và danh sách dữ liệu theo phòng ban/tenant, quyền tại từng object |
| Đổi chủ sở hữu, ACL hoặc chia sẻ tài liệu | Decision của object, danh sách và metadata thể hiện quyền |
| Thay đổi policy | Quyết định phụ thuộc phiên bản policy, dữ liệu được phép hiện ra |
| Đổi phân loại dữ liệu sang `restricted` | Response/projection chứa trường nhạy cảm và các decision liên quan |
| Khóa tenant hoặc tài khoản | Mọi đường đọc riêng tư cần từ chối kể cả khi cache còn dữ liệu |
| Hết hạn MFA hoặc thay đổi ngữ cảnh rủi ro | Những quyết định phụ thuộc MFA/context phải được đánh giá lại |

Các chiến lược có thể kết hợp:

1. **Versioned keys:** tăng `entitlementVersion`, `resourceAclVersion` hoặc `policyVersion` khi có thay đổi. Mọi request phải biết version mới từ nguồn đáng tin cậy; nếu version cũng bị cache quá lâu thì thay đổi sẽ chưa có tác dụng.
2. **Event-driven invalidation:** sự kiện thay đổi quyền xóa các key liên quan. Cần xử lý event đến trễ, trùng lặp, mất sự kiện và retry; TTL là lớp phòng vệ bổ sung, không bảo đảm nhất quán tức thời.
3. **TTL ngắn:** giảm khoảng thời gian dữ liệu cũ có thể phục vụ nhưng không bảo đảm thu hồi ngay. Chọn TTL theo phân loại dữ liệu và thời gian thu hồi tối đa được chấp nhận.
4. **Re-authorize on access:** quyết định lại quyền trước khi trả dữ liệu, kể cả cache hit. Đây là lựa chọn phù hợp với dữ liệu nhạy cảm và hành động quan trọng.
5. **Eviction khi thay đổi dữ liệu:** xóa hoặc tăng version của cache object, response cache và các aggregate liên quan khi ownership, nội dung hoặc phân loại dữ liệu đổi.

### Tình huống TOCTOU

- **10:00:** An được cấp quyền xem `invoice_57`; hệ thống lưu decision `allow`.
- **10:01:** quản trị viên thu hồi quyền của An.
- **10:02:** An gọi lại API; nếu kết quả `allow` cũ vẫn được dùng, An tiếp tục xem tài liệu.
- **10:03:** invalidation chạy muộn hoặc TTL hết hạn thì truy cập mới bị chặn.

Nếu yêu cầu nghiệp vụ là **thu hồi ngay**, cần đường kiểm tra quyền có độ nhất quán đủ mạnh để từ chối ngay sau commit thay đổi quyền, đồng thời kiểm soát các response hoặc URL/tệp đã phát ra. Chỉ tăng TTL hay gửi event theo cách bất đồng bộ không thể chứng minh cam kết thu hồi tức thời.

## 8. HTTP cache, CDN và browser

Tầng cache ngoài ứng dụng cần được xem là một thực thể có mô hình tin cậy riêng.

### 8.1. Cache-Control và dữ liệu riêng tư

Ví dụ response nhạy cảm thường chọn:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
```

`no-store` yêu cầu các cache tuân thủ HTTP không lưu request/response. Với dữ liệu cá nhân ít nhạy cảm mà yêu cầu hiệu năng cho phép, `private` có thể cho phép browser cache nhưng ngăn shared HTTP cache lưu response; cần đánh giá thiết bị dùng chung và khả năng còn dữ liệu sau đăng xuất.

Không coi `Vary: Authorization` hoặc `Vary: Cookie` là cơ chế phân quyền. Các header `Vary` chỉ ảnh hưởng cách lựa chọn biến thể cache và có thể không bao phủ hết chính sách theo object, quyền đã thu hồi hoặc cấu hình CDN tùy chỉnh. Đối với dữ liệu nhạy cảm, cấu hình cache cần được kiểm chứng trên đúng CDN/gateway thực tế.

### 8.2. HTTP 304 và ETag

Client gửi `If-None-Match` không có nghĩa là client còn quyền trên tài nguyên. Trước khi trả `304 Not Modified`, server phải áp dụng kiểm tra quyền phù hợp: nếu user bị thu hồi quyền, không được trả `304` cho bản cached private response mà họ không còn quyền sử dụng.

ETag không nên chứa thông tin nhạy cảm có thể suy ra; URL và status code cũng có thể làm lộ sự tồn tại của tài nguyên. Chính sách trả `403` hay `404` cần nhất quán với yêu cầu tránh lộ metadata.

### 8.3. Frontend, service worker và đăng xuất

Cache cục bộ, IndexedDB, storage hay service worker có thể còn dữ liệu cá nhân sau khi người dùng đăng xuất hoặc chuyển tài khoản/tenant. Cần đặt phạm vi lưu trữ theo danh tính/tenant khi thích hợp, xóa dữ liệu nhạy cảm trên sự kiện đăng xuất/đổi tài khoản và dùng chiến lược cache riêng cho public assets. Không dựa hoàn toàn vào việc xóa phía browser để bảo vệ bản sao đã tải; dữ liệu xuất ra khỏi ứng dụng cần chính sách lưu trữ và chia sẻ riêng.

### 8.4. Bảo vệ URL tải và object storage

Một signed URL là bearer capability có thời hạn; ai cầm URL còn hiệu lực có thể tải file theo phạm vi URL cho phép. URL ký tạm không tự đồng bộ việc thu hồi quyền ở ứng dụng. Với dữ liệu nhạy cảm cần TTL ngắn, object storage riêng tư, không đưa signed URL vào log/referrer và cơ chế xóa/thu hồi object khi cần. Khi phát URL, API phải xác minh lại quyền trên job/file và tenant.

## 9. Cache trong môi trường đa dịch vụ và job nền

Khi API Gateway, service dữ liệu và worker cùng dùng Redis:

- Gateway có thể xác thực token nhưng mỗi service vẫn phải kiểm tra quyền với tài nguyên mà nó cung cấp; không mặc nhiên tin một header `x-user-id` do client có thể giả mạo.
- Nếu chuyển ngữ cảnh người dùng giữa service, dùng cơ chế tin cậy đã được xác minh, kết hợp tenant, action và phạm vi, không dùng service account làm lý do bỏ qua quyền nghiệp vụ.
- Cache cần được phân vùng theo tenant và có quy tắc đặt tên/ACL riêng ở Redis hoặc backend cache. Khóa phân vùng là phòng ngừa hữu ích nhưng không thay thế kiểm tra quyền trên mỗi request.
- Worker thực thi job xuất dữ liệu, dựng báo cáo hoặc sinh thumbnail phải đánh giá quyền tại thời điểm xử lý theo chính sách công việc. Quyền được cache lúc đưa job vào hàng đợi có thể đã hết hiệu lực.
- Cache liên dịch vụ được nhân bản theo vùng có thể đồng bộ chậm. Những hành động yêu cầu thu hồi nhanh cần tránh dựa vào bản sao trạng thái quyền chưa được cập nhật.
- Lỗi cache (miss, timeout, Redis down) phải có đường xử lý rõ ràng: cache miss dữ liệu có thể quay về nguồn dữ liệu; lỗi không xác định quyền thì từ chối an toàn, không nới quyền.

Dữ liệu có thể được mã hóa khi lưu cache và kết nối cache có thể dùng TLS, nhưng mã hóa **không giải quyết** sai lầm trả dữ liệu cho subject không được phép. Bảo vệ nội dung và quyết định cấp quyền là hai lớp khác nhau.

## 10. Kiểm toán và khả năng quan sát

Mỗi lần kiểm tra quyền nên có khả năng truy vết tới quyết định, subject, action, resource và phiên bản policy. Với cache, bổ sung các thông tin giúp phát hiện dùng sai kết quả:

```json
{
  "event": "authorization.cache_lookup",
  "actorId": "user_42",
  "tenantId": "tenant_A",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "invoice_57",
  "decision": "allow",
  "cacheResult": "hit",
  "policyVersion": "p8",
  "aclVersion": 12,
  "correlationId": "req_82aa",
  "timestamp": "2026-11-28T09:00:00Z"
}
```

Đây là ví dụ dạng sự kiện logic: không phải mọi lần cache hit đều nhất thiết phải ghi toàn bộ payload log. Trong thực tế nên cân bằng yêu cầu audit, chi phí và quyền riêng tư; có thể ghi sự kiện quyết định quan trọng và metrics tổng hợp cho tần suất cache hit/miss.

Không ghi raw token, session cookie, số điện thoại/địa chỉ nhạy cảm, dữ liệu response hay khóa có chứa PII vào log. Quyền xem audit log và thời hạn lưu cũng cần được phân quyền. Khi có sự cố rò rỉ, correlation ID và phiên bản quyền giúp xác định response đã trả dưới chính sách nào.

## 11. Ma trận kiểm thử phân quyền cache

Nên chạy các kiểm thử trên **cả cache hit và cache miss**; chỉ chạy khi cache trống sẽ bỏ sót lỗi quan trọng nhất.

| Kịch bản | Thiết lập | Kết quả kỳ vọng |
|---|---|---|
| **Lộ dữ liệu liên tenant** | Tenant A gọi trước để làm nóng key, sau đó tenant B dùng cùng ID | B không nhận dữ liệu A |
| **IDOR/BOLA trong tenant** | User A cache tài liệu riêng, user B cùng tenant đoán ID | B bị từ chối nếu không có quyền |
| **Thu hồi role** | User được `allow`, cache hit, sau đó admin thu hồi role | Quyền mới được áp dụng trong thời gian nhất quán đã cam kết |
| **Đổi ownership/ACL** | Đối tượng được chuyển chủ sở hữu sau cache hit | User cũ không tiếp tục được xem nếu đã mất quyền |
| **Thay đổi phân loại dữ liệu** | Một trường được đánh dấu `restricted` | Response cached cũ không lộ trường đó |
| **Thay đổi policy** | Phiên bản policy tăng từ 8 lên 9 | Decision cũ không được dùng khi không còn hợp lệ |
| **Khác action** | Có `read` nhưng thiếu `export` hoặc `download` | Không tái sử dụng `allow` của `read` |
| **Khác scope hàng/cột** | Hai analyst cùng tenant nhưng phạm vi khu vực khác nhau | Mỗi người chỉ nhận dòng/cột được phép |
| **CDN cache chung** | Hai user gọi cùng URL với quyền khác nhau | Shared cache không phục vụ nhầm response |
| **ETag sau thu hồi** | User có ETag cũ, gửi `If-None-Match` sau thu hồi | Server từ chối phù hợp, không dùng `304` để vượt quyền |
| **TTL và event đến trễ** | Invalidation lỗi hoặc chậm | Độ trễ thu hồi không vượt cam kết, hoặc hệ thống từ chối an toàn |
| **Lỗi PDP/Redis** | PDP không xác định được quyền, cache còn `allow` | Không cấp quyền từ dữ liệu cache lỗi thời |
| **Chuyển tài khoản trên browser** | Đăng xuất A, đăng nhập B trên cùng thiết bị | Dữ liệu cục bộ của A không hiển thị cho B |

Ví dụ pseudocode kiểm thử hồi quy:

```ts
it("không trả invoice của tenant A qua cache cho tenant B", async () => {
  await seedInvoice({ id: "57", tenantId: "A", amount: 900 });
  await seedInvoice({ id: "57", tenantId: "B", amount: 100 });

  const forA = await getInvoiceAs("user_A", "57");
  expect(forA.amount).toBe(900); // Làm nóng cache cho A.

  const forB = await getInvoiceAs("user_B", "57");
  expect(forB.amount).toBe(100); // B chỉ thấy tài nguyên tenant B.
});

it("không dùng quyền cũ sau khi ACL bị thu hồi", async () => {
  await grantRead("user_A", "invoice_57");
  await getInvoiceAs("user_A", "invoice_57"); // Cache hit ở lần sau.
  await revokeRead("user_A", "invoice_57");

  // Dùng điều kiện nhất quán đã cam kết của hệ thống để kiểm tra.
  await expect(getInvoiceAs("user_A", "invoice_57"))
    .rejects.toMatchObject({ status: 403 });
});
```

Hai test này giả định fixture khởi tạo user, tenant, quyền và hàm `getInvoiceAs` tương thích với ứng dụng cụ thể. Nên bổ sung concurrency test thay đổi ACL ngay giữa lúc đang nạp cache, và test với nhiều instance server dùng chung Redis.

## 12. Bài thực hành

Bạn phát triển API `GET /v1/reports/{reportId}` cho nền tảng SaaS. Một report thuộc tenant, có quyền đọc theo nhóm và có hai loại cột: `public` (trong tenant) và `restricted`. Hệ thống hiện cache response theo `report:{reportId}` trong 10 phút. Quản trị viên có thể thu hồi quyền nhóm ngay khi báo cáo vẫn nằm trong cache.

Hãy thiết kế lại:

1. Xác định subject, action, report, tenant, group/ACL và phân loại cột cần đánh giá.
2. Chọn giữa cache dữ liệu nền, cache response theo effective scope hoặc không dùng shared cache; giải thích các điều kiện áp dụng.
3. Thiết kế key và cơ chế invalidation khi ACL, role, policy, nội dung report hoặc tenant thay đổi.
4. Xác định chính xác chỗ PEP chạy trên luồng cache hit, cache miss và HTTP conditional request.
5. Chọn `Cache-Control` phù hợp, mô tả đường thu hồi quyền và các tình huống cache mất kết nối.
6. Viết test làm nóng cache bằng user A rồi thử user B, thử tenant khác, thử mất quyền khi cache còn sống và thử khác phạm vi cột.

**Tiêu chí hoàn thành:** không một request nào được nhận thêm dòng/cột hoặc tài nguyên do cache đã từng phục vụ cho một subject có quyền rộng hơn. Thời gian hiệu lực của quyền đã thu hồi phải phù hợp với cam kết nhất quán được xác định trong thiết kế và được kiểm chứng bằng test.

## 13. Ghi nhớ

- Cache không phải nơi đưa ra quyền; nó chỉ lưu dữ liệu hoặc kết quả đã có **điều kiện hiệu lực**.
- Tenant isolation, quyền trên object và giới hạn dòng/cột vẫn phải được thực thi khi có cache hit.
- Key phải phản ánh đúng phạm vi dùng lại; chỉ có ID tài nguyên hoặc URL thường chưa đủ.
- Caching quyết định `allow` cần tính đến subject, action, resource, context, phiên bản policy/ACL và thu hồi quyền.
- TTL giới hạn tuổi cache nhưng **không tự bảo đảm thu hồi tức thời**.
- CDN, browser, API Gateway, service khác và worker đều là các điểm cần xét trong mô hình truy cập dữ liệu.
- Kiểm thử phải chủ động làm nóng cache, đổi quyền rồi gọi lại để phát hiện lỗi vốn không xuất hiện khi cache trống.

