# Service authorization trong truy cập dữ liệu

## Mục tiêu bài học

Trong chương **Data access** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này tập trung vào việc **một service có được phép thực hiện thao tác trên dữ liệu thông qua service khác hay không**. Đây là một trường hợp cụ thể của phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Học xong, bạn có thể:

- Phân biệt việc xác thực danh tính service với quyết định cấp quyền cho service; nhận diện quyền của chính service và quyền được ủy quyền từ người dùng.
- Thiết kế kiểm tra quyền theo từng hành động, từng đối tượng dữ liệu và tenant, kể cả khi lời gọi đã đi qua API Gateway hoặc service nội bộ.
- Đặt điểm thực thi phân quyền tại service sở hữu dữ liệu, phối hợp với chính sách truy cập, truy vấn cơ sở dữ liệu và kiểm toán.
- Nhận diện các lỗi thường gặp như tin tưởng mạng nội bộ, chuyển tiếp token sai đối tượng nhận, *confused deputy*, IDOR/BOLA và quyền truy cập quá rộng.
- Viết các ca kiểm thử cho đường đi được phép, bị từ chối và các tình huống đổi ngữ cảnh hoặc hết hiệu lực quyền.

## 1. Service authorization là gì?

Giả sử hệ thống có ba thành phần:

- **Report Service** tạo báo cáo theo yêu cầu của người dùng.
- **Invoice Service** sở hữu API đọc hóa đơn và dữ liệu hóa đơn.
- **Cơ sở dữ liệu hóa đơn** chỉ được Invoice Service truy cập theo quyền đã cấp.

Người dùng đăng nhập vào Report Service. Để tạo báo cáo, Report Service gọi Invoice Service lấy một hóa đơn. Có ít nhất **hai câu hỏi phân quyền độc lập**:

1. Report Service có được gọi thao tác đọc hóa đơn của Invoice Service không?
2. Người dùng mà Report Service đang phục vụ có được xem **hóa đơn cụ thể** thuộc **tenant cụ thể** đó không?

Một kết nối TLS thành công, token hợp lệ hoặc việc hai service nằm trong cùng mạng nội bộ chỉ cho biết một phần về **danh tính và tính hợp lệ của lời gọi**. Chúng không tự chứng minh lời gọi được phép đọc hóa đơn.

Một cách mô tả quyết định là:

```text
Decision = authorize(
  subject  = { calling_service, effective_user },
  action   = "invoice:read",
  resource = { invoice_id, owner_id, tenant_id },
  context  = { requested_tenant, purpose, policy_version, time }
)
```

Kết quả phải là **ALLOW** hoặc **DENY** theo chính sách đang có hiệu lực. Khi thiếu dữ liệu đáng tin cậy để quyết định, hệ thống mặc định **DENY** (*fail closed*).

### Xác thực và phân quyền khác nhau ở đâu?

| Câu hỏi | Ví dụ | Cơ chế liên quan |
| --- | --- | --- |
| **Authentication — ai đang gọi?** | Kết nối đến từ workload mang danh tính `report-service`? | mTLS/workload identity, chữ ký và điều kiện hiệu lực token |
| **Authorization — được làm gì?** | `report-service` có được gọi `invoice:read`? | Scope, permission, chính sách service-to-service |
| **Data authorization — trên bản ghi nào?** | Người dùng thuộc tenant A có được đọc hóa đơn `INV-42` của tenant A? | Quyền cấp đối tượng, membership, ownership, tenant filter |
| **Field authorization — thấy trường nào?** | Báo cáo có được trả về tài khoản ngân hàng của khách hàng? | Field-level policy, projection/masking |

Điểm dễ nhầm: **mTLS là cơ chế xác thực hai đầu kết nối**, không phải một chính sách cho phép mọi hành động. Tương tự, một token có chữ ký đúng nhưng sai `audience`, thiếu quyền hoặc trỏ đến tenant khác vẫn không đủ điều kiện truy cập.

## 2. Hai loại quyền cần phân biệt

### 2.1. Quyền của service với tư cách chủ thể

Một tác vụ định kỳ như **Settlement Worker** đối soát giao dịch có thể hoạt động mà không có người dùng tương tác. Chủ thể ở đây là danh tính workload/service, ví dụ `settlement-worker`. Chính sách cần nói rõ workload đó có thể thực hiện hành động nào và trong phạm vi dữ liệu nào.

Ví dụ:

| Service gọi | Hành động | Phạm vi có thể được cấp | Không được mặc nhiên suy ra |
| --- | --- | --- | --- |
| `report-service` | `invoice:read` | Hóa đơn người dùng có quyền xem | Quyền chỉnh sửa hoặc xóa hóa đơn |
| `settlement-worker` | `payment:reconcile` | Giao dịch thuộc lô đối soát được giao | Quyền đọc toàn bộ hồ sơ khách hàng |
| `notification-service` | `invoice:summary:read` | Thông tin tối thiểu để gửi thông báo | Quyền đọc chi tiết thanh toán |

Không nên có quy tắc kiểu “mọi service nội bộ đều là admin”. Mỗi workload cần quyền tối thiểu, giới hạn theo hành động, đối tượng và mục đích thực hiện.

### 2.2. Quyền được thực hiện thay mặt người dùng (on-behalf-of)

Khi Report Service xử lý yêu cầu từ người dùng `u-17`, cần phân biệt:

- **Actor/calling service:** Report Service là thành phần thực sự gửi lời gọi tới Invoice Service.
- **Effective user:** `u-17` là người có quyền đối với hóa đơn.
- **Tenant:** tổ chức mà yêu cầu đang thao tác.

Một mô hình an toàn đòi hỏi **cả quyền của service gọi lẫn quyền của người dùng đối với dữ liệu đều hợp lệ**:

```text
ALLOW =
  service_is_authorized_to_call("invoice:read")
  AND delegated_user_is_valid_in_tenant
  AND user_is_authorized_for_this_invoice
  AND invoice_belongs_to_requested_tenant
  AND required_context_conditions_hold
```

Không tự tạo danh tính người dùng từ header `X-User-Id` do service gọi gửi lên. Nếu có yêu cầu ủy quyền, thông tin người dùng và mối quan hệ actor phải được bảo vệ bởi cơ chế đáng tin cậy, chẳng hạn token ủy quyền được nhà phát hành tin cậy cấp cho **đúng service nhận**. Cần kiểm tra cả quyền của actor lẫn quyền của effective user tại điểm nhận.

**Lưu ý:** Service xử lý tác vụ nền không có effective user không phải tự động được hưởng quyền của admin. Đó là **một loại chủ thể riêng** với chính sách riêng.

## 3. Ranh giới tin cậy trong chuỗi gọi service

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant R as Report Service
    participant I as Invoice Service
    participant P as Policy / Membership
    participant D as Invoice DB
    U->>R: Yêu cầu báo cáo hóa đơn INV-42
    Note over R: Kiểm tra yêu cầu tại service đầu vào
    R->>I: GET /invoices/INV-42 + token đúng audience
    Note over I: Xác thực caller, kiểm tra quyền service
    I->>P: Kiểm tra user, permission, tenant, resource
    P-->>I: ALLOW hoặc DENY
    alt ALLOW
        I->>D: SELECT có điều kiện invoice_id + tenant_id
        D-->>I: Dữ liệu thuộc phạm vi được phép
        I-->>R: Chỉ các trường được phép trả về
        R-->>U: Báo cáo
    else DENY
        I-->>R: 403 / 404 theo chính sách tiết lộ tài nguyên
    end
```

Ở mỗi ranh giới service, **service nhận** phải tự quyết định quyền cho thao tác mình cung cấp. Việc API Gateway đã xác thực người dùng không cho phép Invoice Service bỏ qua kiểm tra quyền. Điều này đặc biệt quan trọng nếu Invoice Service còn được gọi bởi worker, scheduler, message consumer hoặc các service khác.

Một số cơ chế thường dùng để mang và kiểm tra danh tính:

| Cơ chế | Có ích cho | Điều phải kiểm tra thêm |
| --- | --- | --- |
| mTLS hoặc workload identity | Xác thực service gọi, bảo vệ kênh | Service đó có quyền gọi **hành động** và **tài nguyên** này không |
| Service access token | Mang danh tính client và scope/permission được cấp | Chữ ký, issuer, audience, thời hạn, loại token, quyền và ngữ cảnh |
| Token ủy quyền thay mặt người dùng | Mang danh tính người dùng cùng ngữ cảnh ủy quyền | Actor, người dùng, tenant, phạm vi được ủy quyền, hiệu lực của quyền dữ liệu |
| Policy Decision Point (PDP) | Ra quyết định dựa trên policy tập trung | Enforcement tại service nhận, dữ liệu đầu vào đáng tin cậy, xử lý khi PDP lỗi |
| DB grants và Row-Level Security (RLS) | Giới hạn thao tác và hàng dữ liệu ở lớp DB | Danh tính/tenant context đúng, không cho ứng dụng tùy ý mở rộng quyền DB |

**Audience là ranh giới quan trọng.** Access token cấp cho Report Service không mặc nhiên hợp lệ tại Invoice Service. Nếu dùng cơ chế ủy quyền qua nhiều service, hãy phát hành/trao đổi token để có audience phù hợp với service đích, cùng scope và actor phù hợp. Không chuyển tiếp tùy tiện token nhận được từ client đến mọi service phía sau.

## 4. Xác định quyền theo action, resource và tenant

Đối với API `GET /tenants/{tenantId}/invoices/{invoiceId}`, quyết định không thể chỉ dựa trên tên endpoint:

1. **Subject:** Danh tính service gọi đã được xác thực; nếu có ủy quyền, danh tính người dùng và mối quan hệ ủy quyền hợp lệ.
2. **Action:** `invoice:read`, phân biệt với `invoice:update`, `invoice:export` hoặc `invoice:delete`.
3. **Resource:** Hóa đơn được xác định bằng `invoiceId`, có chủ sở hữu, trạng thái, tenant và các trường nhạy cảm.
4. **Context:** Tenant được yêu cầu, quyền membership hiện hành, mục đích sử dụng, điều kiện nghiệp vụ và phiên bản policy.

Ví dụ cùng một người dùng có quyền đọc hóa đơn do mình tạo, nhưng không có quyền đọc hóa đơn của đồng nghiệp. Service có scope `invoice:read` vẫn phải bị từ chối nếu effective user không có quyền trên hóa đơn được yêu cầu.

### Phân quyền truy cập dữ liệu phải đi vào truy vấn

Một kiểm tra ở đầu controller như “người dùng có role `member`” là chưa đủ. Truy vấn chỉ tìm theo ID có thể vô tình trả dữ liệu của tenant khác:

```sql
-- Thiếu ràng buộc tenant: dễ dẫn tới truy cập sai phạm vi.
SELECT id, tenant_id, owner_id, amount
FROM invoices
WHERE id = $1;
```

Tối thiểu, truy vấn phải gắn với tenant đã được xác minh:

```sql
SELECT id, tenant_id, owner_id, amount
FROM invoices
WHERE id = $1 AND tenant_id = $2;
```

Tham số `$2` phải đến từ **ngữ cảnh tenant đã được xác thực và cho phép**, không lấy trực tiếp từ một header không đáng tin. Sau khi tìm đối tượng, tiếp tục kiểm tra quyền cấp đối tượng và chỉ trả các trường được phép. Một hệ thống có RLS có thể áp dụng thêm quy tắc tại cơ sở dữ liệu, nhưng vẫn phải gán ngữ cảnh tenant an toàn cho từng kết nối/transaction.

## 5. Ví dụ thực thi tại service sở hữu dữ liệu

Đoạn TypeScript sau minh họa handler của **Invoice Service** được Report Service gọi thay mặt người dùng. Hàm `verifyTrustedAccessToken` đại diện cho thư viện/middleware đã thực hiện đầy đủ việc kiểm tra chữ ký, issuer, audience, thời hạn và định dạng token. `scope` được middleware chuẩn hóa thành danh sách `scopes`. Ví dụ tập trung vào **ủy quyền**, không triển khai cơ chế phát hành token.

```typescript
type VerifiedCaller = {
  clientId: string;
  userId: string;
  tenantId: string;
  scopes: string[];
};

async function readInvoice(request: Request) {
  const caller: VerifiedCaller = await verifyTrustedAccessToken(request, {
    issuer: TRUSTED_ISSUER,
    audience: "invoice-service"
  });

  // Quyền gọi API của workload/actor.
  if (caller.clientId !== "report-service" ||
      !caller.scopes.includes("invoice:read")) {
    throw new ForbiddenError();
  }

  // Không chấp nhận tenant trong URL khác tenant đã được ủy quyền.
  if (request.params.tenantId !== caller.tenantId) {
    throw new ForbiddenError();
  }

  // Membership và permission lấy từ nguồn có thẩm quyền hiện hành.
  const membership = await memberships.findActive(
    caller.userId, caller.tenantId
  );
  if (!membership) {
    throw new ForbiddenError();
  }

  // Ràng buộc tenant ngay tại truy vấn; dùng tham số để tránh SQL injection.
  const invoice = await db.oneOrNone(
    `SELECT id, tenant_id, owner_id, amount, status
     FROM invoices WHERE id = $1 AND tenant_id = $2`,
    [request.params.invoiceId, caller.tenantId]
  );
  if (!invoice) {
    throw new NotFoundError();
  }

  // Quyền đối tượng: đọc mọi hóa đơn hoặc chỉ hóa đơn của chính mình.
  const mayRead = membership.permissions.has("invoice:read:any") ||
    (membership.permissions.has("invoice:read:own") &&
     invoice.owner_id === caller.userId);
  if (!mayRead) {
    throw new ForbiddenError();
  }

  // Chỉ chọn những trường policy cho phép client này nhận.
  return {
    id: invoice.id,
    amount: invoice.amount,
    status: invoice.status
  };
}
```

Ở đây, kiểm tra **service scope**, **membership**, **ownership** và **tenant** đều cần thiết. Đây là ví dụ cho luồng có người dùng ủy quyền; tác vụ service-only cần handler/chính sách khác với danh tính workload cùng giới hạn phạm vi riêng, thay vì bỏ qua các bước khi `userId` trống.

Trong hệ thống thực tế, permission có thể do PDP quyết định thay cho đoạn `membership.permissions`. Khi đó Invoice Service vẫn là **Policy Enforcement Point (PEP)**: service nhận tạo yêu cầu quyết định từ danh tính và dữ liệu đáng tin cậy, gọi PDP, chỉ cho phép truy cập khi nhận **ALLOW** hợp lệ, và mặc định từ chối khi không có quyết định.

### Phân tách các điểm kiểm tra

| Tầng | Trách nhiệm điển hình | Nếu thiếu sẽ xảy ra |
| --- | --- | --- |
| API Gateway / entry service | Xác thực đầu vào, giới hạn route, throttling | Yêu cầu không hợp lệ có thể vào sâu hệ thống |
| Service sở hữu dữ liệu | Kiểm tra service gọi, action, user, tenant, quyền đối tượng | Caller nội bộ có thể lợi dụng quyền rộng |
| Data access / repository | Gắn điều kiện tenant, owner, trạng thái vào truy vấn | Rò rỉ dữ liệu dù controller kiểm tra một phần |
| Database | DB role tối thiểu, RLS khi phù hợp | Lỗi ở service có thể mở rộng phạm vi truy vấn |
| Audit / observability | Ghi lại actor, effective user, resource, quyết định | Khó điều tra ai đã lấy dữ liệu và vì sao |

Không cấp cho mọi service thông tin đăng nhập database với quyền toàn cục. Nếu chỉ Invoice Service sở hữu dữ liệu hóa đơn, Report Service nên đi qua API được cấp quyền của Invoice Service, trừ trường hợp có kiến trúc dữ liệu và chính sách truy cập trực tiếp được thiết kế rõ ràng.

## 6. Tình huống dễ bị khai thác

### Confused deputy — service bị lợi dụng để dùng quyền của mình

Report Service có quyền đọc nhiều hóa đơn phục vụ chức năng báo cáo. Một người dùng chỉ được xem hóa đơn `INV-42` nhưng sửa URL thành `INV-99` thuộc người khác. Nếu Invoice Service chỉ kiểm tra “caller là Report Service” rồi trả `INV-99`, Report Service trở thành *confused deputy*: nó dùng quyền rộng của mình để phục vụ yêu cầu người dùng không có quyền.

**Cách phòng:** gắn identity và phạm vi ủy quyền của effective user vào yêu cầu đáng tin cậy; tại Invoice Service kiểm tra quyền của user trên **đúng hóa đơn** trước khi đọc/trả dữ liệu. Không tự suy quyền đối tượng từ quyền được phép gọi API.

### Broken Object Level Authorization (BOLA/IDOR)

Khi API nhận `invoiceId` từ URL, thay đổi `invoiceId` là đủ để thử truy cập hóa đơn khác nếu không có kiểm tra resource/tenant. Kiểm thử phải dùng ít nhất hai user và hai tenant, bao gồm trường hợp cùng tenant khác owner.

### Token đúng chữ ký nhưng sai mục đích

Một token dành cho `report-service` không nên được Invoice Service chấp nhận nếu audience không chứa `invoice-service`. Token hết hạn, sai issuer, sai token type hoặc thiếu scope cũng phải bị từ chối trước khi đọc dữ liệu. Nếu quyền bị thu hồi nhanh, cần chiến lược token sống ngắn, kiểm tra trạng thái quyền và/hoặc thu hồi token phù hợp với mức rủi ro.

### Queue, event và background job

Message consumer xử lý sự kiện `GenerateInvoiceReport` cũng là một entry point. Không coi trường `tenantId`, `requestedBy` hoặc `invoiceId` trong payload là bằng chứng được phép truy cập. Cần xác thực nguồn sự kiện theo kiến trúc hệ thống, xác định workload xử lý, và kiểm tra quyền/phạm vi tại thời điểm thực thi. Job có khả năng chạy chậm phải cân nhắc quyền người dùng đã thay đổi giữa lúc enqueue và lúc xử lý; chính sách cần nêu rõ lúc nào quyết định còn hiệu lực.

### Cache và phân quyền theo thời gian

Cache kết quả theo mỗi `invoiceId` mà không đưa tenant/quyền người dùng vào khóa cache có thể trả bản ghi cho người không có quyền. Cache quyết định phân quyền quá lâu có thể giữ quyền đã bị thu hồi. Cần đặt thời gian sống, phạm vi cache và cách làm mất hiệu lực phù hợp; các thao tác nhạy cảm nên kiểm tra trạng thái quyền mới nhất theo yêu cầu nghiệp vụ.

## 7. Audit và phản hồi lỗi

Với mỗi quyết định quan trọng, nên ghi **thời điểm, request/correlation ID, caller service, effective user (nếu có), tenant, action, resource identifier, quyết định, mã lý do/policy version**. Bảo vệ log theo mức nhạy cảm; tránh ghi access token, secret, dữ liệu hóa đơn đầy đủ hoặc thông tin cá nhân không cần thiết.

Phản hồi API nên thống nhất:

- **401 Unauthorized:** thiếu hoặc không xác thực được credential phù hợp.
- **403 Forbidden:** đã xác thực được chủ thể nhưng chủ thể không có quyền.
- **404 Not Found:** có thể dùng khi tài nguyên không tồn tại hoặc chính sách cố ý không tiết lộ sự tồn tại của tài nguyên ngoài phạm vi; cần hành vi nhất quán để tránh rò rỉ.

Khi service kiểm tra policy hoặc membership gặp lỗi, không tự động chuyển thành ALLOW. Trả lỗi phù hợp với trạng thái hệ thống và ghi quyết định không thể hoàn tất để xử lý vận hành.

## 8. Ma trận kiểm thử tối thiểu

Thiết lập hai tenant **A/B**, hai người dùng **Alice/Bob** trong A và một hóa đơn riêng ở B. Kiểm tra cả quyền của service và quyền của người dùng trên dữ liệu:

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| Caller được cấp `invoice:read`, Alice có quyền trên hóa đơn của Alice trong tenant A | ALLOW; chỉ trả trường được phép |
| Không có credential hoặc token hết hạn/chữ ký sai | 401, không truy vấn/trả dữ liệu |
| Token có audience dành cho service khác | 401, không chấp nhận token |
| Caller hợp lệ nhưng không được cấp hành động `invoice:read` | 403 |
| Caller hợp lệ, scope đúng, nhưng Alice không có quyền trên hóa đơn của Bob cùng tenant A | DENY (403 hoặc 404 theo chính sách) |
| Caller hợp lệ, scope đúng, nhưng yêu cầu hóa đơn tenant B khi token/user thuộc tenant A | DENY, không tiết lộ dữ liệu tenant B |
| Người dùng bị thu hồi membership sau khi token được cấp | DENY theo chiến lược cập nhật quyền đã thiết kế |
| Worker service-only gọi endpoint vốn bắt buộc ủy quyền người dùng | DENY; không tự nâng thành admin |
| Consumer xử lý message có `tenantId` bị sửa | DENY khi phạm vi không khớp ngữ cảnh đáng tin cậy |
| PDP không phản hồi hoặc mất nguồn policy | DENY/fail closed; log để điều tra |
| Truy vấn hoặc cache trả dữ liệu từ tenant khác | Kiểm thử phải thất bại và phát hiện rò rỉ |

Nên kiểm thử trực tiếp **Invoice Service** (bỏ qua entry service) và các đường truy cập dữ liệu khác như background jobs, GraphQL resolver, bulk export, search và message handler. Thử cả thay đổi ID bản ghi, đổi tenant, quyền bị thu hồi và hành động có mức đặc quyền cao hơn như export hàng loạt.

## 9. Cách tự rà soát một thiết kế

Trước khi đưa API dữ liệu vào vận hành, hãy trả lời được:

1. **Ai đang gọi?** Danh tính workload nào đã được kiểm chứng? Có người dùng được ủy quyền không? Token có issuer/audience đúng không?
2. **Gọi để làm gì?** Action cụ thể nào được phép cho service và effective user? Có scope quá rộng không?
3. **Dữ liệu nào?** Resource thuộc tenant nào, có owner hoặc điều kiện nghiệp vụ gì, cần giới hạn trường nào?
4. **Ai thực thi?** Service sở hữu dữ liệu có kiểm tra ở mọi đường truy cập, và truy vấn DB có gắn tenant/điều kiện phù hợp không?
5. **Nếu thất bại?** Quyết định thiếu dữ liệu hoặc không lấy được policy sẽ DENY thế nào; audit có đủ thông tin để điều tra mà không lộ bí mật không?

### Bài tập vận dụng

Hệ thống có `Export Service` tạo file CSV gồm hóa đơn của một tenant. Export Service được phép gọi Invoice Service với scope `invoice:export`. Người dùng Alice chỉ có quyền xem hóa đơn của chính mình nhưng request gửi `tenantId=A` và `all=true`.

Hãy xác định các kiểm tra tối thiểu trước khi trả dữ liệu CSV: danh tính và quyền của Export Service; danh tính, membership và quyền export của Alice; ràng buộc tenant; phạm vi hóa đơn theo owner; các trường được phép export; giới hạn khối lượng; kiểm toán. Nếu thiếu quyền `invoice:export:any`, không được coi `all=true` là sự cho phép xuất toàn bộ hóa đơn tenant A.

**Ghi nhớ:** Phân quyền service hiệu quả cần đi qua đủ các lớp **service identity → action permission → user delegation (nếu có) → tenant/object/field policy → enforcement tại service sở hữu dữ liệu và truy vấn**. Đó là cách áp dụng RBAC, ABAC và quyền cấp đối tượng một cách nhất quán trong hệ thống nhiều service.
