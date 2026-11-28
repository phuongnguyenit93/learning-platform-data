# Authorization exception: Xử lý ngoại lệ phân quyền an toàn và nhất quán

## 1. Authorization exception là gì?

Trong chương **Error handling** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, *authorization exception* là lỗi hoặc trạng thái ngoại lệ phát sinh khi ứng dụng **không thể cho phép một hành động theo chính sách phân quyền** hoặc **không thể xác định quyết định cấp quyền một cách đáng tin cậy**. Đây là vấn đề đi xuyên suốt luồng xử lý request: từ xác thực danh tính, kiểm tra vai trò (RBAC), thuộc tính (ABAC), quyền trên đối tượng và tenant cho tới truy vấn dữ liệu, gọi microservice và ghi audit.

Ví dụ: nhân viên Alice đăng nhập thành công nhưng yêu cầu xem hóa đơn thuộc tenant B trong khi Alice chỉ thuộc tenant A. Backend phải từ chối theo chính sách, trả phản hồi an toàn và ghi nhận sự kiện cần thiết. Trường hợp khác: hệ thống đánh giá chính sách đang lỗi hoặc không tải được ACL; backend cũng không được cho phép request chỉ vì không tính được quyền.

Thuật ngữ này dễ gây nhầm vì có hai nghĩa liên quan:

1. **Authorization exception trong xử lý lỗi:** một ngoại lệ hoặc kết quả Deny/Indeterminate được ứng dụng chuyển thành phản hồi an toàn, có thể kiểm toán. Đây là trọng tâm bài học.
2. **Policy exception / business exception:** một cơ chế ngoại lệ được **cấp phép có kiểm soát** theo quy định, ví dụ quyền truy cập tạm thời phục vụ sự cố. Đây là một yêu cầu phân quyền riêng, không phải việc bỏ qua một lỗi runtime.

**Không được coi việc bắt được exception là lý do để cấp quyền.** Một quyết định không xác định do lỗi hệ thống vẫn phải dừng thao tác được bảo vệ.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt lỗi **authentication**, lỗi **authorization**, lỗi **policy evaluation** và lỗi nghiệp vụ.
- Mô hình hóa Permit, Deny, NotApplicable, Indeterminate và ánh xạ an toàn sang hành vi ở server.
- Trả 401, 403, 404 hoặc 503 đúng ngữ cảnh, hạn chế tiết lộ sự tồn tại và metadata tài nguyên.
- Viết typed exception, central error handler và lớp thực thi quyền theo nguyên tắc **fail closed**.
- Thiết kế log, audit, correlation ID và thông báo lỗi có ích nhưng không rò rỉ bí mật.
- Kiểm thử IDOR/BOLA, cross-tenant, lỗi hạ tầng chính sách và tình huống có nhiều đường gọi cùng tài nguyên.

## 2. Phân loại lỗi trong một request

Xem xét API **GET /api/invoices/inv-42**. Mỗi loại lỗi cần được xử lý theo bản chất:

| Trường hợp | Bản chất | Phản hồi thường dùng | Hành vi bảo mật |
| --- | --- | --- | --- |
| Không có phiên hoặc thông tin xác thực không hợp lệ | Authentication chưa hoàn tất | **401 Unauthorized** | Không chạy hành động được bảo vệ |
| Có danh tính, thiếu quyền **invoice:read** | Authorization Deny | **403 Forbidden** | Không trả nội dung hóa đơn |
| Invoice thuộc tenant khác và không được phép biết tồn tại | Object/tenant access Deny | **404 Not Found** theo chính sách che giấu | Không xác nhận tồn tại tài nguyên ngoài phạm vi |
| Người dùng có quyền xem nhưng chưa đủ mức bảo đảm cho export | Nghĩa vụ step-up chưa thỏa | **403** kèm mã nghiệp vụ phù hợp | Chỉ cho phép tiếp tục luồng bổ sung, chưa export |
| Policy engine/ACL store không phản hồi | Không thể xác định quyền đáng tin cậy | **503 Service Unavailable** hoặc lỗi server phù hợp | Fail closed, không trả dữ liệu |
| Input sai cấu trúc, ID không đúng định dạng | Validation | **400 Bad Request** | Không đưa input không hợp lệ vào quyết định quyền |
| Tài nguyên thay đổi giữa lúc kiểm tra và ghi | Conflict/TOCTOU | **409 Conflict** khi phù hợp | Không dùng quyền/phiên bản cũ để ghi |
| Bug hoặc lỗi bất ngờ trong ứng dụng | Internal failure | **500 Internal Server Error** | Không hiển thị stack trace, không mặc định cho phép |

Các mã trong bảng là **gợi ý theo semantics HTTP**. Một API có thể áp dụng 403 hoặc 404 khác nhau tùy hợp đồng bảo mật và loại tài nguyên; điều bắt buộc là quyết định từ chối được thực thi nhất quán ở server.

**Điểm cần phân biệt:** Trong HTTP, tên chính thức của 401 là *Unauthorized* nhưng về sử dụng thực tế nó thường biểu thị **thiếu hoặc không hợp lệ thông tin xác thực**. 403 biểu thị server đã hiểu request nhưng từ chối đáp ứng; người dùng đăng nhập lại không nhất thiết khắc phục được 403. Phân biệt xác thực với cấp quyền giúp tránh hướng người dùng lặp lại đăng nhập khi vấn đề thật sự là phạm vi quyền.

## 3. Mô hình quyết định rõ ràng trước khi ném exception

Một hệ thống phân quyền tốt nên tách **quyết định chính sách** khỏi **cách biểu diễn lỗi ra bên ngoài**.

| Quyết định nội bộ | Ý nghĩa | Quy tắc thực thi |
| --- | --- | --- |
| **PERMIT** | Chính sách áp dụng và cho phép hành động | Tiếp tục với điều kiện/giới hạn dữ liệu kèm theo |
| **DENY** | Chính sách xác định hành động không được phép | Chặn, ghi audit theo mức cần thiết |
| **NOT_APPLICABLE** | Không có rule nào áp dụng cho yêu cầu | Mặc định từ chối, trừ khi có rule cho phép bao phủ được xác định rõ |
| **INDETERMINATE** | Không thể đánh giá do thiếu thuộc tính, lỗi PDP, timeout hoặc dữ liệu không đáng tin | Fail closed; phân loại thành lỗi hạ tầng hoặc đầu vào theo nguyên nhân |

**PDP** (*Policy Decision Point*) ra quyết định; **PEP** (*Policy Enforcement Point*) chặn hoặc cho phép hành động. Khi PDP gặp lỗi, PEP phải tiếp tục bảo vệ tài nguyên. Trả 503 cho client là cách thể hiện sự cố; **fail closed** là hành vi thực thi quyền, độc lập với mã HTTP.

Một số hệ thống chỉ dùng Allow/Deny/Challenge; một số khác dùng các quyết định của mô hình chính sách chi tiết hơn. Dù đặt tên ra sao, cần định nghĩa rõ rằng **không có kết quả hợp lệ không được tự chuyển thành Permit**.

~~~mermaid
flowchart TD
    A[Request tới tài nguyên] --> B{Principal hợp lệ?}
    B -- Không --> U[AuthenticationRequired]
    B -- Có --> C[Tải tài nguyên trong tenant/scope]
    C --> D{Resource tìm thấy trong scope?}
    D -- Không --> N[ResourceNotFound hoặc AccessDenied]
    D -- Có --> E[Đánh giá policy theo subject/action/resource/context]
    E --> F{Decision}
    F -- PERMIT --> G[Áp dụng ràng buộc dữ liệu và thực thi]
    F -- DENY --> H[AuthorizationDenied]
    F -- NOT_APPLICABLE --> H
    F -- INDETERMINATE --> I[AuthorizationUnavailable]
    G --> J[Trả dữ liệu được phép]
    U --> K[Error mapper + audit]
    N --> K
    H --> K
    I --> K
~~~

Các bước phải được thực hiện ở backend. Frontend có thể ẩn nút hay hiển thị thông báo để cải thiện trải nghiệm, nhưng không phải điểm quyết định cấp quyền cuối cùng.

## 4. Phân biệt người dùng không đủ quyền với hệ thống không đánh giá được quyền

Giả sử dịch vụ phân quyền gọi một policy engine:

~~~text
principal:  alice
tenant:     tenant-a
action:     invoice:download
resource:   inv-42
context:    exportFormat=pdf
~~~

Có ba kết quả khác nhau cần nhận diện:

1. **DENY có chủ đích:** hệ thống biết Alice không được tải inv-42, vì vai trò/ACL/data scope không thỏa. Phản hồi ngoài có thể là 403 hoặc 404; audit ghi reason code nội bộ phù hợp.
2. **INDETERMINATE do sự cố:** kết nối PDP timeout hoặc không tải được danh sách quyền. Backend không biết Alice được phép hay không, vì vậy **không tải dữ liệu**; client nhận mã lỗi tạm thời như 503 nếu hợp đồng cho phép.
3. **NOT_APPLICABLE:** policy không tìm thấy rule áp dụng. Nếu mô hình là default deny, backend trả từ chối; đội vận hành nên phát hiện cấu hình thiếu rule nếu đó là tình huống bất thường.

Không dùng cách sau:

~~~typescript
// NGUY HIỂM: một lỗi hạ tầng trở thành quyền truy cập.
async function canReadInvoice(actorId: string, invoiceId: string) {
  try {
    return await policyService.isAllowed(actorId, invoiceId);
  } catch {
    return true;
  }
}
~~~

Cũng không được nuốt lỗi rồi tiếp tục bằng dữ liệu từ truy vấn không lọc tenant/scope. Dữ liệu có thể đã lộ trước khi exception cuối cùng xuất hiện.

Một mẫu an toàn hơn:

~~~typescript
type Decision =
  | { kind: "PERMIT"; visibleFields: string[] }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function evaluateInvoiceRead(
  actor: Principal,
  invoice: Invoice
): Promise<Decision> {
  try {
    return await policyService.evaluate({
      subject: actor,
      action: "invoice:read",
      resource: invoice,
      context: { tenantId: actor.tenantId }
    });
  } catch (error) {
    // Timeout, kết nối lỗi, response không hợp lệ đều phải
    // dừng truy cập. Ghi nguyên nhân chi tiết ở telemetry an toàn.
    logger.error("PDP_EVALUATION_FAILED", {
      correlationId: requestContext.correlationId,
      error: sanitizeOperationalError(error)
    });
    return {
      kind: "INDETERMINATE",
      reasonCode: "POLICY_EVALUATION_UNAVAILABLE"
    };
  }
}
~~~

**Lưu ý:** Ví dụ chỉ minh họa quyết định được gõ kiểu. Nếu policy engine trả cấu trúc lạ hoặc không hợp lệ, hệ thống cũng phải từ chối. Không ép kiểu một response không xác minh thành Permit.

## 5. Chuẩn hóa các loại exception nội bộ

Trong mã nguồn, nên phân biệt các lỗi dự kiến theo **kiểu hoặc mã lỗi cố định**. Không phân loại dựa trên việc so khớp tùy tiện nội dung chuỗi message, vì thông điệp có thể thay đổi hoặc chứa dữ liệu nhạy cảm.

| Exception nội bộ | Khi nào phát sinh | Công khai thông tin gì? |
| --- | --- | --- |
| **AuthenticationRequired** | Thiếu hoặc sai credentials | Chỉ thông báo cần đăng nhập/xác thực lại |
| **AuthorizationDenied** | Có chủ thể nhưng thiếu quyền trên action/resource | Mã lỗi chung, không lộ policy/role thiếu nếu nhạy cảm |
| **ResourceNotVisible** | Đối tượng ngoài tenant/scope hoặc cần che giấu sự tồn tại | Trả 404 chung |
| **StepUpRequired** | Đủ quyền cơ bản nhưng cần xác minh bổ sung | Mã nghiệp vụ và hướng xử lý hợp lệ, không rò rỉ bí mật |
| **AuthorizationUnavailable** | PDP/ACL/attribute provider bị lỗi | Thông báo thử lại; telemetry lưu nguyên nhân |
| **AuthorizationContextInvalid** | Thiếu tenant, principal hoặc thuộc tính bắt buộc | Từ chối; phân biệt lỗi client và lỗi server |

Ví dụ lớp lỗi TypeScript:

~~~typescript
type ErrorCode =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_NOT_VISIBLE"
  | "STEP_UP_REQUIRED"
  | "AUTHORIZATION_UNAVAILABLE";

class ApplicationError extends Error {
  constructor(
    public readonly code: ErrorCode,
    public readonly httpStatus: number,
    public readonly internalReason: string
  ) {
    super(code);
    this.name = "ApplicationError";
  }
}

class AuthenticationRequired extends ApplicationError {
  constructor() {
    super("AUTHENTICATION_REQUIRED", 401, "NO_VALID_PRINCIPAL");
  }
}

class AuthorizationDenied extends ApplicationError {
  constructor(reason = "POLICY_DENIED") {
    super("ACCESS_DENIED", 403, reason);
  }
}

class ResourceNotVisible extends ApplicationError {
  constructor() {
    super("RESOURCE_NOT_VISIBLE", 404, "RESOURCE_OUT_OF_SCOPE");
  }
}

class AuthorizationUnavailable extends ApplicationError {
  constructor(reason = "PDP_UNAVAILABLE") {
    super("AUTHORIZATION_UNAVAILABLE", 503, reason);
  }
}
~~~

**internalReason** chỉ dùng cho log/audit được kiểm soát. Nó không nên được serialize thẳng vào response. Trong hệ thống thực tế có thể dùng thư viện lỗi hoặc result type khác; tính chất cần giữ là **kiểu rõ ràng, cách ánh xạ tập trung và deny by default**.

## 6. Ví dụ end-to-end: kiểm tra quyền đọc hóa đơn

Giả sử SaaS có nhiều tenant. Alice thuộc **tenant-a**, có quyền **invoice:read** trên những hóa đơn được chia sẻ với nhóm của Alice. Bob thuộc **tenant-b**. API nhận invoice ID từ URL nhưng **không được tin tenant ID do client tự khai**.

~~~typescript
type Principal = {
  id: string;
  tenantId: string;
  roles: string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
  teamId: string;
  number: string;
  amount: number;
  customerEmail: string;
};

async function getInvoice(
  principal: Principal | null,
  invoiceId: string
) {
  if (!principal) {
    throw new AuthenticationRequired();
  }

  // Tenant lấy từ principal đã được xác minh ở middleware.
  const invoice = await invoiceRepo.findByIdWithinTenant(
    invoiceId,
    principal.tenantId
  );

  // Không tiết lộ invoice có tồn tại ở tenant khác hay không.
  if (!invoice) {
    throw new ResourceNotVisible();
  }

  const decision = await evaluateInvoiceRead(principal, invoice);
  switch (decision.kind) {
    case "DENY":
    case "NOT_APPLICABLE":
      throw new AuthorizationDenied(
        decision.kind === "DENY"
          ? decision.reasonCode
          : "NO_APPLICABLE_POLICY"
      );
    case "INDETERMINATE":
      throw new AuthorizationUnavailable(decision.reasonCode);
    case "PERMIT":
      // Chỉ trả những trường thuộc phạm vi đã được cấp.
      return serializeInvoiceWithFieldPolicy(
        invoice,
        decision.visibleFields
      );
    default:
      // Không có nhánh mặc định trả dữ liệu.
      throw new AuthorizationUnavailable("UNRECOGNIZED_DECISION");
  }
}
~~~

**Hai tầng kiểm tra khác nhau:**

- **Tầng truy vấn** chỉ tải tài nguyên trong tenant và phạm vi dữ liệu tin cậy. Nếu người dùng không được nhìn thấy invoice, có thể trả chung 404.
- **Tầng chính sách** tính quyền theo hành động và đối tượng; nếu Permit có giới hạn trường dữ liệu, tầng serialization chỉ trả trường được phép.

Trong ứng dụng thực tế, có thể cần lọc theo ACL ngay khi truy vấn danh sách; lấy bản ghi về rồi mới lọc ở ứng dụng dễ tạo lỗ hổng khi quên một route, ví dụ search, export hoặc download. Nếu dùng row-level security, phải bảo đảm ngữ cảnh tenant được set đáng tin cậy cho từng transaction/connection.

### Phản hồi HTTP và central error handler

Một response từ chối gọn:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-9f3c

{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "Bạn không có quyền thực hiện thao tác này.",
    "requestId": "req-9f3c"
  }
}
~~~

Client có thể sử dụng **code** để quyết định UI; **requestId** giúp hỗ trợ vận hành tra cứu log. Server không nên trả stack trace, SQL, chi tiết ACL, internal policy expression, bearer token hoặc danh sách quyền nội bộ. Request ID phải được tạo/kiểm soát để không trở thành kênh lộ metadata.

Mẫu xử lý lỗi tập trung (minh họa theo phong cách Express):

~~~typescript
function errorHandler(error: unknown, req: Request, res: Response) {
  const requestId = req.context.requestId;

  const known = error instanceof ApplicationError;
  const status = known ? error.httpStatus : 500;
  const publicCode = known ? error.code : "INTERNAL_ERROR";

  // Ghi mã lý do/exception chi tiết ở kênh nội bộ có kiểm soát.
  logger.error("REQUEST_FAILED", {
    requestId,
    route: req.route?.path,
    method: req.method,
    principalId: req.auth?.principal?.id,
    tenantId: req.auth?.principal?.tenantId,
    publicCode,
    internalReason: known ? error.internalReason : "UNEXPECTED",
    cause: sanitizeOperationalError(error)
  });

  if (status === 401) {
    // Tùy scheme đang dùng; đây là ví dụ Bearer.
    res.setHeader("WWW-Authenticate", 'Bearer realm="api"');
  }

  res.setHeader("Cache-Control", "no-store");
  res.status(status).json({
    error: {
      code: publicCode,
      message: publicMessageFor(publicCode),
      requestId
    }
  });
}
~~~

**Giới hạn của ví dụ:** các type, helper và middleware xác thực là thành phần minh họa; phải tự triển khai. Với API dùng HTTP Bearer, cần theo quy tắc challenge/header của giao thức đã chọn, không dùng chung một chuỗi header cho mọi cơ chế xác thực. Nếu lỗi 404 được dùng để che giấu sự tồn tại, có thể cần mã phản hồi công khai **NOT_FOUND** thống nhất thay vì **RESOURCE_NOT_VISIBLE**; tên nội bộ chỉ xuất hiện trong audit.

## 7. Chọn 401, 403 hay 404 để tránh lộ tài nguyên

### 7.1. Khi nào dùng 401?

Khi request chưa có thông tin xác thực hợp lệ, ví dụ token thiếu, hết hạn hoặc không xác minh được. 401 thường đi kèm **WWW-Authenticate** phù hợp với cơ chế HTTP authentication. Không gắn 401 cho mọi lỗi phân quyền: người dùng đăng nhập hợp lệ nhưng không được xem một hóa đơn cần nhận quyết định từ chối theo quyền.

### 7.2. Khi nào dùng 403?

Khi chủ thể đã được nhận diện nhưng chính sách không cho phép hành động, ví dụ user có quyền xem hóa đơn nhưng không có **invoice:delete**. 403 thể hiện rõ từ chối. Nếu chính sách cấp quyền mới được áp dụng sau khi admin phê duyệt, client có thể hiển thị quy trình xin quyền đã được sản phẩm định nghĩa. Không để message tự tiết lộ “cần role SUPER_ADMIN_INTERNAL” nếu thông tin đó nhạy cảm.

### 7.3. Khi nào cân nhắc 404?

Nếu ID tài nguyên ngoài phạm vi không nên được biết là có tồn tại, hệ thống có thể dùng **404 Not Found** cho cả tài nguyên không tồn tại lẫn tài nguyên không được phép xem. Ví dụ:

~~~text
GET /api/tenants/tenant-a/invoices/inv-100
GET /api/tenants/tenant-a/invoices/inv-of-tenant-b
GET /api/tenants/tenant-a/invoices/does-not-exist
~~~

Nếu người gọi không có quyền trên các đối tượng liên quan, response bên ngoài nên có **cùng kiểu nội dung** theo chính sách che giấu. Backend vẫn phải tra cứu và ghi reason code chính xác theo mức audit được phép. Đừng dùng 404 làm thay thế cho việc lọc tenant: nếu API search, export hoặc download vẫn lộ dữ liệu, che mã HTTP ở API detail không giúp gì.

Không có quy tắc rằng mọi denied request phải trả 404. Chọn 403/404 theo hợp đồng API, rủi ro tiết lộ sự tồn tại và tính nhất quán toàn hệ thống.

### 7.4. Hạn chế side channel

Ngay cả khi cả hai trường hợp cùng 404, khác biệt về body, header, kích thước, thời gian phản hồi hoặc lỗi gợi ý cũng có thể hé lộ tài nguyên tồn tại. Giảm khác biệt không cần thiết, thống nhất thông điệp, áp dụng rate limiting phù hợp và tránh đưa thông tin nhạy cảm vào URL hay thông báo lỗi.

Không cần cố tạo thời gian phản hồi hằng định ở mọi API; quan trọng là đánh giá các đường enumeration thực tế và không để response cho phép suy ra dữ liệu vượt quyền một cách dễ dàng.

## 8. Step-up authorization và permission challenge

Đối với thao tác rủi ro cao, người dùng **có quyền nền tảng** nhưng chính sách có thể yêu cầu xác thực lại hoặc phê duyệt độc lập. Hệ thống có thể trả mã nghiệp vụ **STEP_UP_REQUIRED** trong một phản hồi từ chối thực thi, chẳng hạn 403, kèm thông tin tối thiểu để frontend tiếp tục đúng luồng.

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "STEP_UP_REQUIRED",
    "message": "Cần xác minh bổ sung để tiếp tục.",
    "requestId": "req-f80c"
  }
}
~~~

Không tạo challenge trước khi kiểm tra **quyền nền tảng, tenant và đối tượng**: MFA thành công không cấp cho người dùng quyền truy cập tài nguyên họ chưa được phép dùng. Không chấp nhận cờ **mfaVerified: true** do client tự khai.

Nếu hệ thống đưa ra challenge ID, phải bảo vệ ID và trạng thái challenge; gắn với subject, session, action, resource, payload, thời hạn và trạng thái single-use theo yêu cầu. Trước bước commit, backend **tái đánh giá quyền** để phòng việc quyền hoặc dữ liệu thay đổi giữa hai bước (TOCTOU). Một challenge hết hạn, đã dùng hoặc bị thu hồi phải được từ chối; không coi đó là lỗi cần bỏ qua để tiếp tục thực thi.

## 9. Xử lý exception qua nhiều tầng ứng dụng

### 9.1. Service và repository

Ở tầng repository, truy vấn nên ràng buộc tenant và scope dữ liệu. Nếu không tìm thấy bản ghi trong scope, trả trạng thái not found/not visible. Không dùng một câu SQL không giới hạn rồi dựa vào controller để chặn sau khi dữ liệu đã được chuyển qua các tầng hoặc cache.

~~~sql
SELECT id, tenant_id, customer_id, total_amount
FROM invoices
WHERE id = $1
  AND tenant_id = $2
  AND department_id = ANY($3::uuid[]);
~~~

Các tham số tenant và phòng ban phải do backend tính từ principal/policy tin cậy, không nhận nguyên xi từ request. Nếu scope rỗng thì từ chối hoặc kết quả rỗng đúng hợp đồng, không bỏ điều kiện WHERE.

### 9.2. API và middleware

Đặt middleware xác thực trước endpoint; dùng một cơ chế map lỗi nhất quán và bảo đảm mọi route nhạy cảm đều có kiểm tra quyền ở server. Cần xử lý riêng các API có đường truy cập tới cùng tài nguyên: list, detail, bulk, search, export, download, GraphQL resolver, subscription và admin endpoint.

Một handler toàn cục **chỉ chuyển lỗi thành response**. Nó không thể thay thế việc enforcement ở service. Không để một route quên gọi policy rồi vẫn trả dữ liệu hợp lệ vì “không có exception nào được ném ra”.

### 9.3. Microservice

Khi service A gọi service B, không biến thông tin authorization do client tự gửi thành sự thật. Service B phải xác minh service identity và ngữ cảnh người dùng được ủy quyền, giới hạn audience/scopes và thực thi chính sách ở tài nguyên mà B sở hữu.

Nếu B trả 403, A phải giữ ý nghĩa bị từ chối, không tự retry bằng service account có quyền rộng hơn để “khắc phục”. Nếu B trả timeout/503 khi đánh giá quyền, A phải dừng hành động nhạy cảm và phân loại lỗi hạ tầng.

Không có mapping HTTP duy nhất cho mọi giao thức. Trong gRPC, ví dụ có **UNAUTHENTICATED**, **PERMISSION_DENIED**, **NOT_FOUND** và **UNAVAILABLE**. Với GraphQL, có thể dùng extension code riêng và giá trị null cho trường bị từ chối theo schema, nhưng phải xem xét không để partial data của cùng resource tiết lộ thông tin vượt quyền.

### 9.4. Background job và event handler

Không có HTTP request gốc **không đồng nghĩa** có thể bỏ qua phân quyền. Job tạo report hoặc export phải giữ danh tính người yêu cầu và tenant/scope trong ngữ cảnh tin cậy, tái đánh giá khi thực thi nếu chính sách yêu cầu. Với event consumer, hành vi bị từ chối có thể là đánh dấu FAILED/DENIED, không xử lý dữ liệu và ghi audit; tuyệt đối không đổi “lỗi quyền” thành retry vô hạn.

Nếu job dùng service account để truy cập database, quyền vận hành của service account không tự cấp quyền nghiệp vụ cho người dùng đã khởi tạo job.

## 10. Logging, audit và sự riêng tư khi từ chối quyền

Error log và audit log có mục tiêu khác nhau:

- **Error/operational log:** giúp phát hiện bug, timeout, policy service outage, sai cấu hình hoặc lỗi tích hợp; có thể đi kèm stack trace đã được lọc và correlation ID.
- **Authorization audit:** giúp trả lời ai yêu cầu hành động gì trên tài nguyên nào, được phép hay bị từ chối, theo chính sách nào và khi nào. Audit có thể ghi cả các lần Permit có rủi ro cao, không chỉ lỗi.

Ví dụ sự kiện audit dạng cấu trúc:

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req-9f3c",
  "actorId": "alice",
  "tenantId": "tenant-a",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "inv-42",
  "decision": "DENY",
  "reasonCode": "ACL_NOT_GRANTED",
  "policyVersion": "p-17",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Lưu **mã lý do ổn định** thay vì đưa policy expression, bí mật hay nội dung exception thô vào audit. Với tài nguyên nhạy cảm, có thể cần mã hóa/giảm chi tiết hoặc hạn chế truy cập tới resourceId. Không ghi mật khẩu, access token, OTP, cookie, raw request body chứa dữ liệu cá nhân hoặc số tài khoản không cần thiết.

**Không nên dựa vào audit log để thực thi quyền.** Audit là bằng chứng ghi nhận, còn quyết định chặn phải được áp dụng tại PEP trước khi dữ liệu được trả hoặc trạng thái được ghi. Nếu audit là điều kiện bắt buộc cho hành động nhạy cảm, sự cố audit storage có thể buộc dừng hành động theo chính sách; cần định nghĩa rõ để tránh “được phép nhưng không để lại dấu vết”.

### Tránh làm lộ thông tin qua chính error log

Error log thường được nhiều đội vận hành, công cụ phân tích và hệ thống cảnh báo truy cập. Việc log cả HTTP Authorization header, token giải mã hoặc SQL với dữ liệu người dùng có thể tạo thêm đường lộ dữ liệu. Nên lọc các trường nhạy cảm ngay ở tầng logging, áp dụng thời hạn lưu, quyền xem và cách liên kết request qua correlation ID.

## 11. Chống fail-open khi dependency lỗi

Trong hệ thống phân tán, lỗi có thể xuất hiện ở chính sách hoặc dữ liệu phục vụ quyết định: PDP timeout, cache ACL stale, user group service không phản hồi, tenant resolver trả null, tenant context rơi mất giữa các request, hoặc policy trả cấu trúc không được hỗ trợ.

Các nguyên tắc:

1. **Deny by default:** thiếu rule, thiếu thuộc tính bắt buộc hoặc kết quả không xác định đều không cấp quyền.
2. **No fallback to broad roles:** nếu không lấy được ACL, không tự cho phép theo role rộng nhất.
3. **Không dùng cache thiếu ngữ cảnh:** nếu cache quyết định Permit, khóa cần phân biệt subject, tenant, action, resource, policy version và các thuộc tính có ảnh hưởng; việc thu hồi quyền phải có chiến lược invalidation/TTL phù hợp.
4. **Timeout có giới hạn:** tránh request treo vô hạn; fail closed và cung cấp lỗi tạm thời hữu ích.
5. **Retry có kiểm soát:** có thể retry truy vấn policy ngắn và có giới hạn trước khi từ chối, nhưng không được chạy hành động nghiệp vụ trước khi quyền rõ ràng.
6. **Không nới chính sách khi tải cao:** circuit breaker, bulkhead và chế độ suy giảm vẫn phải giữ enforcement.

Một hệ thống có thể cho phép tiếp tục với quyết định cache còn hiệu lực theo **chính sách đã được thiết kế trước**, nhưng phải xác định rõ thời hạn, ngữ cảnh và mức rủi ro. Không coi Permit cũ là mặc định an toàn sau khi quyền bị thu hồi hoặc không kiểm tra được chính sách hiện hành.

## 12. Tình huống thực hành: quyền xóa dữ liệu của nhiều tenant

Hệ thống quản lý dự án có hai tenant:

| Chủ thể/tài nguyên | Thuộc tính |
| --- | --- |
| **Alice** | Tenant A, role Project Editor, có quyền đọc/sửa dự án P1 |
| **Bob** | Tenant B, role Project Admin của tenant B |
| **P1** | Dự án thuộc tenant A |
| **P2** | Dự án thuộc tenant B |
| **Operation** | DELETE /api/projects/:id |

Chính sách: chỉ Project Owner hoặc Project Admin **trong cùng tenant** mới được xóa; xóa dự án đang hoạt động còn cần step-up và kiểm tra resource version. Backend gọi policy service để quyết định, và ghi audit cho mọi yêu cầu xóa.

**Hãy xác định phản hồi và hành vi đúng cho từng trường hợp:**

1. Alice gửi DELETE P1 nhưng role Editor không có quyền xóa.
2. Bob gửi DELETE P1 dù Bob là Admin của tenant B.
3. Alice gửi DELETE P2 và backend muốn che giấu sự tồn tại của dự án ngoài tenant.
4. Admin hợp lệ của tenant A gửi DELETE P1 nhưng policy service timeout.
5. Admin hợp lệ có quyền xóa P1 nhưng chưa xác thực mạnh theo policy.
6. Admin đã hoàn thành step-up, sau đó P1 đổi version trước khi commit.
7. Middleware phát hiện JWT hết hạn trước khi tải dự án.
8. Một route bulk-delete bắt exception rồi tiếp tục xóa từng đối tượng bằng quyền database của service account.

**Đáp án phân tích:**

1. **DENY**, thường trả 403; không được xóa P1.
2. **DENY** vì không có quyền trên tenant A; dù là Admin tenant B vẫn không đủ. Có thể trả 404 nếu cần che đối tượng.
3. **404** theo chính sách che giấu, body nhất quán với dự án không tồn tại.
4. **Fail closed**, không xóa; trả lỗi tạm thời như 503 và ghi log sự cố.
5. Chỉ cho phép bắt đầu **step-up** sau khi quyền nền tảng đã hợp lệ; chưa được xóa.
6. Từ chối với conflict hoặc yêu cầu đánh giá lại/xác nhận lại vì resource version thay đổi.
7. **401** theo cơ chế authentication; không thử đánh giá quyền bằng principal chưa xác minh.
8. Đây là **lỗ hổng nghiêm trọng**: bulk route phải kiểm tra quyền từng đối tượng và không tiếp tục xóa khi quyền không xác định hoặc bị từ chối.

### Ma trận kiểm thử đề xuất

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Request không có credentials | 401, không chạy nghiệp vụ |
| Principal hợp lệ nhưng thiếu action | 403 hoặc 404 theo policy, không trả dữ liệu |
| Request tới resource tenant khác | Bị từ chối; không xác nhận sự tồn tại nếu đã chọn che giấu |
| ID hợp lệ nhưng không tồn tại | 404; không lộ truy vấn nội bộ |
| PDP trả DENY | Bị từ chối, có audit code thích hợp |
| PDP trả NOT_APPLICABLE | Bị từ chối theo default deny |
| PDP timeout hoặc response lỗi cấu trúc | Không cho phép; 503/5xx phù hợp |
| Thiếu tenant context | Không truy vấn tài nguyên ngoài scope |
| 403 từ service B | Service A không retry bằng quyền cao hơn |
| Step-up chưa đạt | Không thực thi; client nhận hướng xử lý hợp lệ |
| Log/audit | Có requestId và reason code, không chứa token hay bí mật |
| Danh sách/search/export/bulk | Các đường truy cập đều thực thi chính sách |
| Quyền bị thu hồi giữa check và commit | Tái kiểm tra hoặc kiểm tra version; không ghi trái quyền |

Các kiểm thử quan trọng nên chạy ở **API/integration level** với hai tenant và đối tượng có dữ liệu phân biệt rõ. Test chỉ kiểm tra nút bị ẩn trên UI không phát hiện IDOR/BOLA hoặc quyền thiếu ở route backend.

## 13. Những anti-pattern cần tránh

**Anti-pattern 1 — Catch-all rồi trả thành công.**

~~~typescript
try {
  await authorization.assertCanDelete(actor, project);
} catch (error) {
  logger.warn(error);
}
await projects.delete(project.id); // Có thể xóa dù không đủ quyền!
~~~

Hướng sửa: không tiếp tục thực thi khi kiểm tra quyền ném exception. Chỉ bắt exception ở điểm có thể **phân loại và chặn an toàn**, hoặc để handler trung tâm trả lỗi.

**Anti-pattern 2 — Tất cả lỗi đều là 403.** Đưa timeout của PDP thành 403 khiến vận hành khó phát hiện sự cố, client hiểu nhầm người dùng thiếu quyền. Hướng sửa: phân biệt **DENY do policy** với **UNAVAILABLE do hệ thống**, nhưng cả hai đều không cấp quyền.

**Anti-pattern 3 — Phơi stack trace và policy rule.** Response “Missing role global_super_admin on tenant …” có thể lộ thiết kế nội bộ. Hướng sửa: response dùng mã lỗi công khai ổn định, log nội bộ lưu lý do có kiểm soát.

**Anti-pattern 4 — Lỗi tenant được coi là NotFound nhưng query đã đọc toàn bộ dữ liệu.** Hướng sửa: kiểm tra tenant/scope ở chính đường đọc, không chỉ ở error mapper.

**Anti-pattern 5 — Đổi sang tài khoản dịch vụ có quyền rộng sau khi bị từ chối.** Hướng sửa: service identity chỉ bảo vệ kênh gọi; quyền nghiệp vụ của chủ thể cuối cùng vẫn phải được đánh giá ở tài nguyên đích.

**Anti-pattern 6 — Trộn exception nghiệp vụ với exception bảo mật.** Hướng sửa: gắn type/reason code rõ ràng để retry hoặc thông báo UI không làm giảm mức bảo vệ.

**Anti-pattern 7 — Ném lỗi khi policy thiếu nhưng route khác bỏ qua policy.** Hướng sửa: xác định mọi entry point truy cập tài nguyên, dùng authorization service thống nhất và kiểm thử theo chức năng.

## 14. Nếu nghiệp vụ thực sự cần ngoại lệ quyền truy cập

Một số tổ chức có quy trình **break-glass** hoặc cấp quyền tạm thời để xử lý sự cố. Đây là một **policy exception được phê duyệt** và phải được thiết kế như một hành động phân quyền có rủi ro cao:

- Chủ thể được nhận quyền, người phê duyệt và lý do nghiệp vụ cụ thể.
- Tài nguyên, tenant, hành động được cho phép, thời điểm hết hạn và điều kiện thu hồi.
- Có thể cần MFA/step-up hoặc phê duyệt độc lập trước khi cấp.
- Mọi lần sử dụng vẫn được kiểm tra theo grant tạm thời và ghi audit.
- Không sinh ra quyền vĩnh viễn hoặc quyền xuyên tenant chỉ vì một exception runtime.

**Ví dụ:** Người trực sự cố được cấp quyền đọc log cho dịch vụ X trong 30 phút, chỉ trong tenant A, qua quy trình có kiểm toán. Nếu service đánh giá quyền timeout trong khoảng đó, hệ thống vẫn phải xử lý theo chính sách fail closed; grant đã tồn tại không biến lỗi PDP thành Permit.

Phân biệt này đặc biệt quan trọng: **ngoại lệ nghiệp vụ hợp lệ là một quyết định được cấp quyền**, còn **exception kỹ thuật trong quá trình đánh giá quyền là sự cố cần xử lý an toàn**.

## 15. Checklist đưa vào sản phẩm

- [ ] Phân biệt rõ authentication, authorization, lỗi nghiệp vụ và lỗi phụ thuộc chính sách.
- [ ] Từng hành động có quyết định Permit/Deny rõ ràng; không có quyết định hợp lệ thì fail closed.
- [ ] Default deny cho trường hợp không có rule hoặc thiếu thuộc tính cần thiết.
- [ ] Mọi API (list, detail, bulk, export, GraphQL, job) kiểm tra quyền theo subject, action, resource, context.
- [ ] Tenant và scope dữ liệu được lấy từ nguồn tin cậy và áp dụng ngay khi truy vấn.
- [ ] Có exception type/reason code nội bộ và một cơ chế mapping response nhất quán.
- [ ] 401, 403, 404 và 503 được dùng theo semantics/hợp đồng API; trường hợp che giấu tài nguyên được xử lý nhất quán.
- [ ] Response không lộ ACL, policy nội bộ, stack trace, credential hoặc metadata ngoài quyền.
- [ ] Có step-up flow riêng cho người **đã có** quyền nền tảng, challenge gắn với hành động cụ thể.
- [ ] Lỗi policy/ACL/tenant resolver không tự chuyển thành Permit hoặc truy vấn thiếu scope.
- [ ] Correlation ID, operational log và authorization audit hỗ trợ điều tra, có kiểm soát dữ liệu nhạy cảm.
- [ ] Test bao gồm cross-tenant, BOLA/IDOR, PDP timeout, thiếu policy, thay đổi quyền, các đường truy cập thay thế và TOCTOU.

**Ghi nhớ:** Một authorization exception phải khiến server **dừng truy cập trái quyền, bảo toàn ranh giới dữ liệu và trả lỗi có kiểm soát**. Deny do chính sách và sự cố không thể đánh giá quyền có thể khác thông điệp/mã lỗi bên ngoài, nhưng cả hai đều không được biến thành quyền truy cập ngầm. Kết quả an toàn đến từ sự phối hợp giữa chính sách, enforcement ở server, thiết kế exception, audit và kiểm thử.
