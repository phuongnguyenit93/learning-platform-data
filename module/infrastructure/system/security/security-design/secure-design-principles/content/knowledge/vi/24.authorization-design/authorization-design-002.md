# Policy decision và policy enforcement

Trong thiết kế an toàn, **authentication** xác định người hoặc service đang gọi là ai; **authorization** quyết định danh tính đó **được làm hành động gì, đối với tài nguyên nào, trong điều kiện nào**. Khi yêu cầu đi qua API Gateway, nhiều microservice, hàng đợi và cơ sở dữ liệu, việc phân quyền cần vừa **nhất quán về chính sách** vừa **không thể bị bỏ qua ở điểm thực thi**.

Hai trách nhiệm cốt lõi của *Authorization design* là:

- **Policy Decision Point (PDP)**: đánh giá chính sách và trả lời yêu cầu truy cập có được phép không.
- **Policy Enforcement Point (PEP)**: chặn yêu cầu tại ranh giới truy cập, hỏi hoặc sử dụng quyết định hợp lệ từ PDP, rồi **thực thi** quyết định đó.

Phân tách hai trách nhiệm giúp kiểm soát quyền theo nguyên tắc **đặc quyền tối thiểu**, **mặc định từ chối** và **phòng vệ chiều sâu**. Tuy nhiên, tách PDP khỏi PEP chỉ hữu ích khi service không thể đi đường vòng qua PEP và mọi thuộc tính dùng ra quyết định đều có nguồn đáng tin.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt PDP, PEP, **Policy Administration Point (PAP)** và **Policy Information Point (PIP)**; mô tả luồng phân quyền từ khi nhận request đến khi truy cập dữ liệu.
2. Thiết kế hợp đồng dữ liệu giữa PEP và PDP theo các chiều **subject – action – resource – context**.
3. Chỉ ra nơi cần đặt PEP, trách nhiệm của service sở hữu tài nguyên và lý do không thể chỉ kiểm tra quyền ở Gateway.
4. Xử lý chính xác kết quả *Permit*, *Deny*, *NotApplicable*, *Indeterminate*, nghĩa vụ bắt buộc và lỗi hạ tầng theo hướng bảo vệ hệ thống.
5. Đánh giá cache, tính mới của thuộc tính, thay đổi quyền giữa lúc kiểm tra và lúc thực thi, tính sẵn sàng và khả năng kiểm toán.

## 1. Tình huống: cùng endpoint, quyền truy cập khác nhau

Một nền tảng quản lý hóa đơn phục vụ hai tenant là `alpha` và `beta`. Người dùng An thuộc tenant `alpha`, có vai trò `accountant` và yêu cầu xem hóa đơn `INV-102`. Hóa đơn thuộc `alpha`; chính sách cho phép kế toán xem hóa đơn của tenant mình nhưng không cho sửa hóa đơn đã khóa.

Ba request trông tương tự nhau ở mức HTTP nhưng phải cho kết quả khác:

| Yêu cầu | Bối cảnh | Kết quả đúng |
|---|---|---|
| An đọc `INV-102` | Hóa đơn thuộc `alpha`; An có quyền đọc | **Permit** nếu mọi điều kiện khác thỏa |
| An sửa `INV-102` | Hóa đơn đã khóa | **Deny** dù An là kế toán |
| An đọc `INV-209` | Hóa đơn thuộc `beta` | **Deny** dù API và vai trò tương tự |

Đánh giá chỉ bằng “đã đăng nhập” hoặc “có role `accountant`” là chưa đủ. Quyết định phải xét **thao tác cụ thể** và **thuộc tính của tài nguyên thực**. Một request mang `tenant_id=alpha` do client tự khai không thể thay cho việc xác minh tenant của hóa đơn trong cơ sở dữ liệu.

## 2. Các thành phần và ranh giới trách nhiệm

| Thành phần | Chịu trách nhiệm | Ví dụ |
|---|---|---|
| **PEP** – Policy Enforcement Point | Chặn mọi đường truy cập thuộc phạm vi bảo vệ; tạo yêu cầu quyết định; chỉ cho thao tác tiếp tục khi được cho phép; thực thi điều kiện đi kèm | Middleware tại `invoices-api`, lớp kiểm tra quyền khi đọc dữ liệu, API Gateway hoặc sidecar |
| **PDP** – Policy Decision Point | Đánh giá chính sách dựa trên subject, action, resource và context; trả về quyết định cùng thông tin cần thiết | Authorization service hoặc policy engine |
| **PAP** – Policy Administration Point | Quản lý, xem xét, phiên bản hóa, phê duyệt và phân phối chính sách | Kho policy-as-code, quy trình review/CI và triển khai |
| **PIP** – Policy Information Point | Cung cấp thuộc tính cho PDP/PEP từ nguồn có thẩm quyền | Dịch vụ nhân sự, kho nhóm/role, metadata tài nguyên, trạng thái tài khoản |

PEP không được biến một thông báo “tài khoản hợp lệ” thành quyền tùy ý. PDP trả lời câu hỏi **có cho phép hay không**, còn PEP là nơi **đảm bảo hệ thống tuân theo câu trả lời**. PAP và PIP hỗ trợ hai thành phần trên nhưng không thay vai trò chặn truy cập của PEP.

### 2.1. Luồng xử lý chuẩn

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng An
    participant API as invoices-api / PEP
    participant R as Kho metadata hóa đơn
    participant PDP as Authorization PDP
    participant PIP as PIP / thuộc tính tin cậy
    participant DB as CSDL hóa đơn
    U->>API: GET /invoices/INV-102 + access token
    API->>API: Xác thực token, lấy principal
    API->>R: Lấy metadata INV-102 theo cách có kiểm soát
    R-->>API: tenant=alpha, status=locked
    API->>PDP: subject, invoice.read, resource, context
    PDP->>PIP: Tra thuộc tính bổ sung khi cần
    PIP-->>PDP: Vai trò hoặc trạng thái đáng tin
    PDP-->>API: Permit / Deny + nghĩa vụ
    alt Permit và thực thi đủ nghĩa vụ
        API->>DB: Đọc theo điều kiện quyền/tenant
        DB-->>API: Dữ liệu được phép
        API-->>U: 200 OK
    else Deny, lỗi hoặc không thể thực thi nghĩa vụ
        API-->>U: 403 hoặc lỗi thích hợp
    end
```

Ở đây, service lấy **metadata tối thiểu** cần để kiểm tra quyền; dữ liệu hóa đơn nhạy cảm chỉ được trả cho caller sau khi quyết định hợp lệ. Một hệ thống khác có thể để PDP tự truy vấn PIP hoặc gộp PDP/PIP vào cùng service. Điều bắt buộc là **thuộc tính tin cậy**, **quyết định đúng ngữ cảnh** và **PEP chặn thao tác khi không được phép**.

> Một sơ đồ có Gateway kiểm tra token chỉ mô tả **xác thực tại cửa vào**. Nếu service nội bộ có endpoint khác, message consumer hoặc API dữ liệu truy cập trực tiếp, mỗi đường đó vẫn cần cơ chế thực thi quyền phù hợp.

## 3. Hợp đồng quyết định: subject, action, resource, context

PEP gửi PDP các dữ liệu tối thiểu đủ để đánh giá, ví dụ:

```json
{
  "subject": {
    "id": "user:an",
    "tenantId": "alpha",
    "roles": ["accountant"]
  },
  "action": "invoice.read",
  "resource": {
    "type": "invoice",
    "id": "INV-102",
    "tenantId": "alpha",
    "status": "locked"
  },
  "context": {
    "requestTime": "2026-12-03T03:00:00Z",
    "authenticationLevel": "mfa",
    "requestingService": "invoices-api"
  }
}
```

Đây là **ví dụ hợp đồng nội bộ**, không phải định dạng bắt buộc của một chuẩn cụ thể. Các trường phải được xác thực trước khi PDP tin:

- **Subject**: `id`, tenant và role lấy từ token/phiên đã xác thực hoặc từ hệ thống quyền có thẩm quyền; role trong JSON của request không đáng tin.
- **Action**: định danh nghiệp vụ rõ ràng, như `invoice.read`, `invoice.update`, `invoice.approve`. Không gom mọi thao tác thành `invoice.access` nếu có mức rủi ro khác nhau.
- **Resource**: id, tenant, owner, trạng thái, phân loại dữ liệu… lấy từ kho tài nguyên đáng tin và cần gắn với **đúng tài nguyên** sẽ được thao tác.
- **Context**: thời gian máy chủ, xác thực MFA, danh tính workload, vị trí hoặc thiết bị nếu chính sách thực sự cần và dữ liệu có thể kiểm chứng. Không dựa vào địa chỉ IP/header do client tự gán như một bằng chứng độc lập.

PDP phải có cách biết **tính xác thực của đầu vào**, không chỉ vì request JSON có đủ trường. Nếu PEP và PDP giao tiếp qua mạng, cần xác thực service gọi, bảo vệ kênh truyền, giới hạn service nào được hỏi hoặc thay mặt subject nào, và kiểm soát đầu vào để tránh lạm dụng. Một PDP nhận role tùy ý từ bất kỳ caller nào sẽ đưa ra quyết định đúng theo *dữ liệu giả* và trở thành lỗ hổng.

### 3.1. Kết quả trả về và ý nghĩa

Một hợp đồng minh họa:

```json
{
  "effect": "Permit",
  "policyVersion": "invoice-policy-v12",
  "decisionId": "dec-8c2f",
  "obligations": [
    { "type": "restrictTenant", "tenantId": "alpha" },
    { "type": "audit", "category": "financial-data-read" }
  ]
}
```

**Nghĩa vụ** (*obligations*) là hành động PEP **phải** thực hiện để được phép tiếp tục, chẳng hạn lọc theo tenant hoặc ghi audit bắt buộc. Nếu PEP không hiểu hoặc không thể thực hiện nghĩa vụ, nó phải từ chối thực thi thao tác. Gợi ý tùy chọn (*advice*) có thể không bắt buộc nếu hợp đồng quy định rõ; không đánh tráo nghĩa vụ thành gợi ý.

Một số policy engine phân biệt bốn loại kết quả:

| Kết quả | Ý nghĩa | PEP nên xử lý |
|---|---|---|
| **Permit** | Chính sách hiện hành cho phép hành động trong ngữ cảnh đã xét | Tiếp tục **chỉ nếu** mọi ràng buộc/nghĩa vụ bắt buộc đã áp dụng |
| **Deny** | Chính sách chủ động từ chối | Dừng |
| **NotApplicable** | Không có policy áp dụng cho yêu cầu | Dừng theo nguyên tắc mặc định từ chối |
| **Indeterminate** | Không thể quyết định, do lỗi dữ liệu/policy/đánh giá | Dừng; báo lỗi an toàn và phát tín hiệu vận hành phù hợp |

Tên gọi và tập kết quả tùy công cụ; nếu engine chỉ trả boolean, hợp đồng cần quy định cách biểu diễn trường hợp không xác định. **Không suy luận “không có Deny nghĩa là Permit”.**

## 4. Viết chính sách đúng và không cấp quyền quá rộng

RBAC (*Role-Based Access Control*) dùng vai trò; ABAC (*Attribute-Based Access Control*) kết hợp thuộc tính; ReBAC (*Relationship-Based Access Control*) dựa trên quan hệ giữa chủ thể và tài nguyên. Một PDP có thể phối hợp cả ba. Chọn mô hình phù hợp với cấu trúc quyền, thay vì ép mọi trường hợp vào role tĩnh.

Với ví dụ hóa đơn, policy có thể diễn đạt bằng mã giả:

```text
ALLOW invoice.read IF
  subject.tenantId == resource.tenantId
  AND subject.active == true
  AND (subject.roles contains "accountant"
       OR resource.ownerId == subject.id)

ALLOW invoice.update IF
  subject.tenantId == resource.tenantId
  AND subject.active == true
  AND subject.roles contains "accountant"
  AND resource.status == "draft"

DEFAULT DENY
```

Đây là *policy minh họa*, không phải cú pháp của một policy engine. Trong thực tế, quyền đọc và quyền sửa phải được ánh xạ nhất quán với route, phương thức HTTP và hành động nghiệp vụ: ví dụ `POST /invoices/INV-102/approve` cần quyền `invoice.approve` riêng, không được hưởng quyền `invoice.update` chỉ vì cùng tài nguyên.

Các nguyên tắc thiết kế policy:

1. **Default deny**: không có luật khớp, thiếu thuộc tính bắt buộc hoặc không xác định được kết quả thì không cấp quyền.
2. **Ưu tiên lệnh cấm rõ ràng theo quy tắc đã định**: khi có chính sách cho phép và chính sách cấm mâu thuẫn, dùng chiến lược kết hợp quyết định được mô tả và kiểm thử (thường là *deny overrides* đối với quy tắc bảo vệ nhạy cảm). Không phụ thuộc ngẫu nhiên vào thứ tự tải policy.
3. **Đặc quyền tối thiểu**: phân biệt đọc, sửa, xóa, xuất dữ liệu, phê duyệt; giới hạn tenant, chủ sở hữu, trạng thái và phạm vi dữ liệu.
4. **Phân tách nhiệm vụ khi cần**: ví dụ người tạo hóa đơn không đồng thời phê duyệt hóa đơn giá trị lớn do chính họ tạo.
5. **Tính nhất quán giữa nhiều PEP**: cùng subject, action, resource, context, policy version và snapshot thuộc tính phải cho quyết định nhất quán. Sự khác biệt phải có lý do được định nghĩa trước.

### 4.1. Nơi đặt PEP

| Vị trí PEP | Bảo vệ tốt | Giới hạn |
|---|---|---|
| API Gateway | Chặn request bên ngoài, áp dụng kiểm tra tổng quát, rate limit hoặc yêu cầu token | Thường thiếu trạng thái tài nguyên; không bảo vệ mọi đường nội bộ |
| Middleware/lớp ứng dụng | Hiểu action, subject và tài nguyên nghiệp vụ; dễ gắn chính sách vào use case | Phải đảm bảo mọi endpoint và handler đều đi qua cơ chế này |
| Service mesh/sidecar | Xác thực service, chặn kết nối, kiểm tra quyền mạng | Khó thay thế kiểm tra quyền trên từng hóa đơn, hàng dữ liệu hoặc quan hệ nghiệp vụ |
| Tầng dữ liệu (row-level security, query constraints) | Phòng vệ chiều sâu theo tenant, hàng dữ liệu | Cần truyền ngữ cảnh đã xác thực đúng cách; không thay toàn bộ logic nghiệp vụ |
| Worker hoặc message consumer | Bảo vệ tác vụ chạy nền và thao tác từ queue | Không thể chỉ tin rằng publisher trước đó đã kiểm tra quyền |

Thiết kế tốt thường có **nhiều lớp PEP theo trách nhiệm**. Gateway chặn token sai và truy cập ngoài; service sở hữu tài nguyên xét quyền nghiệp vụ; tầng dữ liệu có thể cưỡng chế giới hạn tenant bổ sung. Các lớp cùng hỗ trợ một mục tiêu, không mặc định một lớp thay được các lớp còn lại.

## 5. Mẫu triển khai: PEP hỏi PDP trước khi dùng tài nguyên

Mã giả TypeScript dưới đây tập trung vào **thứ tự kiểm tra**; các hàm xác thực và tra cứu phải được triển khai bằng thư viện/cơ chế tin cậy trong hệ thống thực tế.

```typescript
async function getInvoice(request) {
  // Dữ liệu subject đến từ access token/phiên đã được xác minh.
  const principal = await requireVerifiedPrincipal(request);

  // Chỉ lấy metadata tối thiểu cần để kiểm tra quyền.
  const metadata = await invoiceStore.getMetadata(request.params.id);
  if (!metadata) return http404();

  const input = {
    subject: {
      id: principal.userId,
      tenantId: principal.tenantId,
      roles: principal.roles,
      active: principal.active
    },
    action: "invoice.read",
    resource: {
      type: "invoice",
      id: metadata.id,
      tenantId: metadata.tenantId,
      ownerId: metadata.ownerId,
      status: metadata.status
    },
    context: {
      requestTime: trustedClock.now(),
      requestingService: verifiedWorkloadIdentity(request)
    }
  };

  const decision = await authorizationPdp.evaluate(input);
  if (decision.effect !== "Permit") {
    auditDeniedDecision(principal, metadata.id, decision);
    return http403();
  }

  // Chỉ thực thi tiếp nếu PEP hiểu và áp dụng được mọi nghĩa vụ.
  const constraints = enforceMandatoryObligations(decision.obligations, input);
  if (!constraints.valid) return http403();

  // Đảm bảo tenant được cưỡng chế trong chính truy vấn dữ liệu.
  const invoice = await invoiceStore.getAuthorized({
    id: metadata.id,
    tenantId: principal.tenantId,
    constraints: constraints.queryFilter
  });
  if (!invoice) return http404();

  auditAllowedDecision(principal, invoice.id, decision);
  return http200(invoice);
}
```

Đây là bản phác thảo, **không thể chạy trực tiếp**. Cần thiết kế cụ thể cách trả lỗi khi PDP không sẵn sàng, bảo vệ kết nối PDP, xác thực schema response, giới hạn dữ liệu lộ trong log, phòng chống thay đổi tài nguyên giữa lúc kiểm tra và lúc đọc. Hàm `enforceMandatoryObligations` phải **từ chối** các nghĩa vụ không hỗ trợ; tuyệt đối không lặng lẽ bỏ qua.

Một giải pháp khác là đặt PDP gần service dưới dạng thư viện/sidecar, nhận policy đã được phân phối và thuộc tính cục bộ được quản lý. Dù PDP nằm cùng tiến trình hay được gọi qua mạng, **PEP vẫn phải chặn hành động ở điểm có hiệu lực**.

## 6. Tính nhất quán và độ mới của dữ liệu

Authorization là quyết định **có điều kiện tại một thời điểm**. Một người có thể vừa bị gỡ role, hóa đơn chuyển từ `draft` sang `locked`, hoặc nhân viên mất quyền truy cập tenant. Nếu PDP quyết định từ thuộc tính cũ, PEP có thể cho phép một thao tác vốn đã bị cấm.

### 6.1. Rủi ro TOCTOU

*Time-of-check to time-of-use (TOCTOU)* xảy ra khi điều kiện dùng để kiểm tra quyền thay đổi trước khi hệ thống thao tác:

1. PEP đọc hóa đơn `INV-102` ở trạng thái `draft`.
2. PDP cho phép `invoice.update`.
3. Service khác khóa hóa đơn.
4. PEP ghi cập nhật dựa trên quyết định cũ.

Đối với thay đổi trạng thái nhạy cảm, xử lý bằng giao dịch và **điều kiện cập nhật nguyên tử** dựa trên version/trạng thái, hoặc kiểm tra lại quyền trong cùng phạm vi giao dịch phù hợp. Ví dụ khái niệm:

```sql
UPDATE invoices
SET amount = :new_amount, version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant
  AND status = 'draft'
  AND version = :checked_version;
```

Nếu không bản ghi nào được cập nhật thì điều kiện không còn đúng: hệ thống cần từ chối hoặc yêu cầu đọc/đánh giá lại. Câu SQL này chỉ mô tả ràng buộc tài nguyên; **không thay quyết định phân quyền người dùng**.

### 6.2. Cache quyết định và thuộc tính

Cache có thể giảm độ trễ nhưng tăng nguy cơ dùng quyền đã hết hiệu lực. Nếu quyết định phụ thuộc `subject`, `action`, `resource`, `tenant`, `context` và `policyVersion` thì cache key và cơ chế vô hiệu hóa phải phản ánh các thành phần có ý nghĩa đó.

Các lưu ý:

- Không cache kết quả `Permit` chỉ theo `resource.id`, nếu hai người dùng hoặc hai tenant có quyền khác nhau.
- Không dùng một TTL cố định quá dài cho quyền có thể bị thu hồi gấp; cân nhắc TTL ngắn, event invalidation hoặc tra cứu trực tiếp cho thao tác nhạy cảm.
- Phân biệt cache **kết quả quyết định** với cache **thuộc tính PIP**: dữ liệu hết hạn ở một trong hai tầng vẫn có thể làm sai kết quả.
- Nếu cache bị mất hoặc hết hạn và PDP không thể đánh giá lại, áp dụng quy tắc lỗi an toàn cho quyền tương ứng.
- Chỉ dùng lại quyết định cho *cùng ngữ cảnh có giá trị*, không chia sẻ token/quyết định giữa các principal không tương đương.

## 7. Khả năng sẵn sàng, độ trễ và xử lý lỗi an toàn

Các lựa chọn triển khai PDP có đánh đổi khác nhau:

| Cách | Ưu điểm | Khó khăn cần giải quyết |
|---|---|---|
| PDP tập trung qua mạng | Dễ tập trung policy, audit và thay đổi hành vi | Độ trễ, phụ thuộc mạng/PDP, giới hạn truy cập giữa service |
| PDP sidecar/agent | Giảm độ trễ đường gọi, policy đánh giá gần PEP | Đồng bộ policy, độ mới của dữ liệu PIP, nâng cấp sidecar |
| PDP thư viện nhúng | Đánh giá nhanh, không cần gọi mạng cho rule cục bộ | Phiên bản policy/engine giữa các ứng dụng dễ phân kỳ |
| Mô hình lai | Policy thống nhất, đánh giá cục bộ và dữ liệu động có kiểm soát | Quản trị cache, tính nhất quán và mức độ sẵn sàng phức tạp hơn |

Khi PDP timeout, báo lỗi, trả kết quả không rõ ràng hoặc PIP thiếu thuộc tính bắt buộc, PEP **không tự động chuyển sang Permit**. Thiết kế *fail closed* tức **không thực thi hành động chưa được cho phép**, nhưng cách trả HTTP cho caller cần phản ánh nguyên nhân: lỗi hạ tầng có thể là `503 Service Unavailable`, còn token thiếu/sai là `401 Unauthorized`, quyền không đủ là `403 Forbidden`. Không được biến lỗi PDP thành thông báo “người dùng bị cấm” nếu sự cố thực chất là hạ tầng, bởi điều đó gây khó chẩn đoán.

Với dịch vụ cần hoạt động cả khi PDP trung tâm mất kết nối, có thể cân nhắc **policy snapshot đã xác thực**, cache rất ngắn hoặc quyền tối thiểu dành cho tác vụ rủi ro thấp; thời hạn và chính sách phục hồi phải được phê duyệt trước theo rủi ro. Không triển khai cơ chế “nếu PDP lỗi thì cho qua”. Cần timeout hợp lý, giám sát tỉ lệ lỗi, độ trễ và đánh dấu phiên bản policy đang chạy.

## 8. Audit, kiểm soát thay đổi policy và điều tra sự cố

PDP và PEP tạo ra hai loại sự kiện khác nhau:

- **Quyết định:** yêu cầu gì, policy version nào, kết quả gì, vì sao bị từ chối ở mức có thể công bố.
- **Thực thi:** PEP nào thực sự chặn/cho qua, nghĩa vụ nào được áp dụng, thao tác nghiệp vụ có hoàn tất không.

Không nên ghi log access token, cookie phiên, dữ liệu hóa đơn thô hay toàn bộ thuộc tính nhạy cảm. Một bản ghi audit hợp lý có thể chứa `decisionId`, `policyVersion`, subject ID, workload ID, action, resource ID, tenant ID, effect, kết quả thực thi và `traceId`. Cần giới hạn người được đọc log và thời gian lưu.

PAP cần quản lý thay đổi policy như thay đổi mã nguồn an toàn:

1. Policy có owner, người review và version rõ ràng.
2. Rule được kiểm tra cú pháp và kiểm thử cả trường hợp **được phép** lẫn **bị từ chối**, đặc biệt tenant chéo và đặc quyền cao.
3. Policy mới được so sánh trên tập yêu cầu thử nghiệm (*shadow evaluation* hoặc simulation) để phát hiện chênh lệch dự kiến. Shadow result **không** được cấp quyền cho request thật.
4. Triển khai có quan sát, có cách quay về bản policy an toàn đã biết và có thông báo cho đội chịu trách nhiệm.
5. Khi có sự cố, truy được policy version của quyết định và tình trạng thuộc tính PIP tại thời điểm kiểm tra, trong giới hạn bảo vệ dữ liệu.

## 9. Những lỗi thiết kế cần phát hiện trong review

| Thiết kế sai | Vì sao nguy hiểm | Hướng sửa |
|---|---|---|
| Gateway kiểm tra token xong, service tự mặc định cho phép | Endpoint nội bộ hoặc message consumer có thể bỏ qua Gateway | Đặt PEP tại ranh giới hành động nghiệp vụ và lớp phòng vệ bổ sung |
| PEP chỉ gửi `role=admin` từ request body | Attacker có thể tự tạo role | Dùng principal/thuộc tính đã xác thực từ nguồn tin cậy |
| PDP cho phép đọc theo role mà không xét tenant của bản ghi | Đọc chéo tenant | Truyền metadata tài nguyên đáng tin, buộc tenant match tại policy và truy vấn |
| PDP trả `Permit` nhưng PEP không áp dụng `restrictTenant` | Quyết định chỉ hợp lệ nếu nghĩa vụ được thi hành | PEP kiểm chứng và thực thi nghĩa vụ, nếu không làm được thì từ chối |
| `NotApplicable` bị coi là `Permit` | Tài nguyên mới chưa có policy trở thành công khai | Default deny với coverage tests |
| Cache `Permit` theo URL chung | Người khác nhận lại quyền của chủ thể trước đó | Key theo ngữ cảnh quyền và có vô hiệu hóa |
| Hóa đơn đổi trạng thái sau khi PDP kiểm tra | Quyết định áp vào bản ghi đã thay đổi | Kiểm tra nguyên tử/version hoặc đánh giá lại |
| Policy deploy thủ công trên từng service | Phiên bản và cách hiểu quyền không đồng nhất | PAP, version, kiểm thử và triển khai có kiểm soát |
| PDP lỗi thì PEP “bỏ qua cho chạy tiếp” | Sự cố dịch vụ phân quyền trở thành cửa hậu | Không thực thi thao tác khi không có quyết định hợp lệ |

## 10. Bài tập thực hành: thiết kế phân quyền xuất báo cáo

**Bối cảnh:** một API có endpoint `POST /reports/export`. Một nhân viên chỉ được xuất dữ liệu của tenant mình, cần MFA với báo cáo “sensitive”, giới hạn số hàng và phải ghi audit. Báo cáo có thể được sinh bất đồng bộ bởi worker.

**Yêu cầu thiết kế:**

1. Xác định PEP tại API tạo job và PEP tại worker thực thi; mô tả ai được quyền truy cập file kết quả sau khi tạo.
2. Xác định đầu vào PDP: subject, action `report.export`, phạm vi tenant, phân loại dữ liệu, trạng thái MFA, giới hạn hàng và thời điểm.
3. Thiết kế kết quả Permit kèm nghĩa vụ giới hạn tenant, giới hạn hàng, ghi audit và thời hạn tồn tại file xuất.
4. Nêu cách worker xác thực bằng workload identity; quy định quyền được “chốt” lúc tạo job hay kiểm tra lại lúc thực thi, nhất là khi tài khoản bị thu hồi quyền.
5. Mô tả hành vi khi PDP timeout, metadata nguồn thiếu, hoặc PEP không thể cưỡng chế giới hạn tenant.

Một hướng giải hợp lý: API xác thực người dùng và kiểm tra quyền tạo job; lưu **ngữ cảnh đã kiểm chứng cùng ràng buộc công việc**, không chép access token của người dùng vào queue. Worker có danh tính riêng và kiểm tra lại hoặc sử dụng cơ chế ủy quyền công việc có phạm vi/hạn dùng được chính sách cho phép. Quyết định cho phép tạo job không mặc nhiên cho phép bỏ qua kiểm tra tại lúc truy xuất dữ liệu và tải file kết quả.

### Bộ kiểm thử tối thiểu

| Ca thử | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Hợp lệ | Nhân viên tenant A, báo cáo A, scope đúng | Permit kèm nghĩa vụ; PEP thi hành |
| Chéo tenant | Nhân viên A yêu cầu báo cáo B | Deny |
| Thiếu MFA | Báo cáo sensitive, principal chưa MFA | Deny hoặc yêu cầu xác thực bổ sung theo giao thức đã thiết kế |
| Header giả mạo | Client gửi `X-Role: admin` | Không làm tăng quyền |
| Không có policy | Action chưa được định nghĩa | NotApplicable hoặc Deny → PEP từ chối |
| Thiếu dữ liệu PIP | Không đọc được phân loại báo cáo | Không cho phép thực thi |
| Nghĩa vụ không thực thi được | PEP không giới hạn được tenant/số hàng | Không sinh báo cáo |
| Cache sai ngữ cảnh | Quyết định Permit của user A được thử dùng cho user B | Bị ngăn |
| PDP không khả dụng | Timeout trước khi đánh giá | Không tạo job mới chưa được cho phép |
| Thu hồi quyền trong queue | User mất quyền trước khi worker chạy | Xử lý theo chính sách quyền lúc thực thi đã định và kiểm thử |

### Checklist kiểm tra trước khi đưa vào production

- [ ] Mỗi hành động/tài nguyên nhạy cảm có PEP không thể đi đường vòng.
- [ ] PEP và PDP phân biệt rõ trách nhiệm; PIP cung cấp thuộc tính đáng tin.
- [ ] Policy dùng mặc định từ chối và chiến lược xử lý xung đột có kiểm thử.
- [ ] Subject, action, resource, context có schema rõ ràng và ràng buộc tenant/tài nguyên.
- [ ] PEP thực thi mọi nghĩa vụ bắt buộc và từ chối kết quả lỗi/không xác định.
- [ ] Thao tác ghi có kiểm soát thay đổi trạng thái giữa kiểm tra và thực thi.
- [ ] Cache có TTL, key đầy đủ, kế hoạch invalidation và kiểm soát độ mới.
- [ ] Có policy version, audit decision/enforcement, kiểm thử phân quyền phủ cả trường hợp bị chặn.
- [ ] Có phương án suy giảm an toàn khi PDP hoặc PIP không khả dụng.

## Ghi nhớ

**PDP quyết định; PEP thực thi.** Muốn authorization có hiệu lực, phải xác thực đầu vào của quyết định, kiểm tra quyền trên tài nguyên cụ thể, chặn mọi đường truy cập quan trọng và không tiếp tục nếu thiếu một quyết định cho phép hợp lệ. PAP quản lý thay đổi policy; PIP cung cấp thuộc tính đáng tin; các lớp kiểm soát ở service và dữ liệu giúp chống đi đường vòng. Đây là cách biến các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu** thành các điểm kiểm soát có thể kiểm thử và kiểm toán trước khi triển khai.
