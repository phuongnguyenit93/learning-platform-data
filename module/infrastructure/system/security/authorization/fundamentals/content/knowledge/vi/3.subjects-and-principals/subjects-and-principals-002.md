# Service principal — Chủ thể dịch vụ trong hệ thống phân quyền

## Mục tiêu học tập

Trong chương **Subject và principal**, bên cạnh người dùng còn có những thành phần phần mềm tự thực hiện công việc: API, worker, scheduler, pipeline triển khai và các ứng dụng tích hợp. Bài này giải thích cách nhận diện và phân quyền cho các thành phần đó qua **service principal**. Sau bài học, bạn có thể:

1. Giải thích service principal là gì và phân biệt nó với user principal, service account, credential, role và workload instance.
2. Mô tả cách dịch vụ chứng minh danh tính khi gọi API thông qua token, mTLS hoặc workload identity; phân biệt **xác thực dịch vụ** với **quyết định cấp quyền**.
3. Thiết kế chính sách **quyền tối thiểu** theo hành động, tài nguyên, tenant và ngữ cảnh; phối hợp RBAC, ABAC và kiểm tra quyền cấp đối tượng.
4. Xử lý trường hợp dịch vụ hoạt động độc lập hoặc thay mặt người dùng mà vẫn giữ đúng danh tính và phạm vi ủy quyền.
5. Xây dựng kiểm thử và nhật ký audit để phát hiện giả mạo danh tính dịch vụ, sử dụng sai token, vượt tenant và leo thang đặc quyền.

## 1. Service principal là gì?

**Service principal** là **chủ thể đại diện cho một ứng dụng, dịch vụ hoặc workload** khi hệ thống cần xác thực danh tính và đưa ra quyết định phân quyền. Trong ngữ cảnh này, workload là phần mềm thực thi công việc, chẳng hạn một tiến trình chạy nền hoặc một tác vụ trong hệ thống điều phối container.

Ví dụ: Dịch vụ `billing-exporter` gọi API của `invoice-service` để đọc các hóa đơn dùng cho một tác vụ xuất báo cáo. API đích cần xác định:

| Yếu tố trong quyết định quyền | Giá trị minh họa | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Principal** | `service:billing-exporter-prod` | Dịch vụ nào đang gọi? |
| **Action** | `invoice.read` | Dịch vụ đang muốn làm gì? |
| **Resource** | Hóa đơn `inv-501` | Muốn truy cập bản ghi nào? |
| **Context** | Tenant `org-a`, môi trường production, job `export-28` | Những điều kiện nào phải thỏa? |

```text
authorize(servicePrincipal, action, resource, context)
    -> ALLOW | DENY
```

API có thể **xác thực thành công** `billing-exporter` nhưng vẫn phải từ chối nếu principal đó không có quyền `invoice.read` tại `org-a`, hoặc hóa đơn không thuộc phạm vi của job. Nhận diện được danh tính không đồng nghĩa với việc cấp mọi quyền.

**Service principal không nhất thiết tương ứng một máy chủ hoặc một tiến trình duy nhất.** Nhiều bản sao của cùng một ứng dụng có thể dùng một danh tính workload chung nếu chính sách cho phép. Ngược lại, các môi trường production, staging hoặc các thành phần có mức đặc quyền khác nhau nên có danh tính riêng để giảm phạm vi ảnh hưởng khi một workload bị xâm nhập.

## 2. So sánh các khái niệm liên quan

| Khái niệm | Đại diện cho | Quan hệ với service principal |
| --- | --- | --- |
| **User principal** | Người dùng được hệ thống nhận diện để xét quyền | Chủ thể là người dùng; có thể được dịch vụ đại diện khi được ủy quyền |
| **Service principal** | Ứng dụng, dịch vụ hoặc workload được xét quyền | Chủ thể mà chính sách machine-to-machine đánh giá |
| **Service account** | Tài khoản dùng cho tác vụ tự động | Có thể là cách nền tảng lưu và quản lý danh tính của service principal; thuật ngữ khác nhau theo hệ thống |
| **Workload identity** | Danh tính gắn với workload chạy trong một môi trường | Cơ chế nhận diện service principal mà không nhất thiết lưu khóa dài hạn trong ứng dụng |
| **Credential** | Khóa riêng, client secret, certificate, token, v.v. | Bằng chứng để xác thực; credential **không phải** bản thân principal |
| **Role / permission** | Tập quyền hoặc hành động được cho phép | Được cấp cho principal theo phạm vi cụ thể; không tự chứng minh danh tính |
| **Workload instance** | Một pod, container, VM hay process đang chạy | Có thể dùng principal riêng hoặc chia sẻ danh tính được quản lý với các instance cùng workload |

Tên như `scheduler`, `SYSTEM` hoặc một HTTP header `X-Service-Name: billing-exporter` chỉ là **chuỗi được khai báo**. Chúng không chứng minh được phía gọi thực sự là dịch vụ nào. Server cần dựa trên cơ chế xác thực đáng tin cậy để hình thành service principal.

Một lưu ý về thuật ngữ: các nền tảng quản lý danh tính dùng từ *service principal*, *application identity*, *managed identity* hay *service account* với chi tiết khác nhau. Khi thiết kế kiến trúc, nên nói rõ **định danh nào**, **ai phát hành/xác minh**, **chính sách nào gán quyền**, thay vì giả định mọi nền tảng dùng cùng một mô hình đối tượng.

## 3. Khi nào cần service principal?

| Kịch bản | Ví dụ | Nhu cầu phân quyền |
| --- | --- | --- |
| **Service-to-service** | `orders-api` gọi `inventory-api` | Chỉ cho phép đọc/giữ hàng theo API cần thiết |
| **Background worker** | `billing-exporter` đọc hóa đơn để tạo tệp | Chỉ truy cập tenant và job được giao |
| **Scheduled task** | `cleanup-job` xóa dữ liệu đã hết hạn | Giới hạn loại dữ liệu, thời điểm và thao tác xóa |
| **CI/CD pipeline** | Pipeline cập nhật cấu hình triển khai | Giới hạn theo môi trường, repository, nhánh hoặc điều kiện phát hành |
| **Ứng dụng tích hợp** | Kết nối kế toán gọi API hóa đơn | Scope và tenant được cấp riêng cho từng bên tích hợp |

Tác vụ không có người dùng trực tiếp vẫn phải có chủ thể chịu trách nhiệm. Dùng một tài khoản quản trị chung cho tất cả các job khiến việc thu hồi quyền, phát hiện lạm dụng và điều tra sự cố rất khó khăn.

Với mỗi workload, nên trả lời: **Ai sở hữu danh tính này? Nó được phép gọi những tài nguyên nào? Quyền được cấp trong bao lâu và thu hồi bằng cách nào?**

## 4. Service principal được hình thành từ bằng chứng nào?

Một request nội bộ không đáng tin chỉ vì nó đi qua mạng nội bộ hoặc chứa tên dịch vụ quen thuộc. Cần xác minh danh tính của phía gọi tại ranh giới tin cậy.

### 4.1. Những cơ chế thường gặp

| Cơ chế | Cách chứng minh danh tính | Đặc điểm cần lưu ý |
| --- | --- | --- |
| **OAuth 2.0 client credentials** | Client đã đăng ký xác thực với authorization server để nhận access token | Phù hợp luồng ứng dụng hành động bằng quyền của chính nó; API đích vẫn phải xác minh token và xét quyền |
| **Workload identity / managed identity** | Môi trường thực thi cấp bằng chứng danh tính hoặc token cho workload đã đăng ký | Giảm nhu cầu lưu client secret dài hạn; phải bảo vệ cấu hình liên kết workload với danh tính |
| **Mutual TLS (mTLS)** | Hai đầu kết nối chứng minh quyền sở hữu khóa riêng qua chứng chỉ TLS | Cần xác minh chuỗi tin cậy và ánh xạ đúng định danh trên chứng chỉ với principal được phép |
| **API key hoặc client secret** | Dịch vụ trình bí mật đã được cấp | Phải lưu, truyền, xoay vòng và thu hồi an toàn; hạn chế khóa dùng chung hoặc tồn tại quá lâu |
| **Signed assertion / JWT** | Bên tin cậy kiểm tra chữ ký và các claim ràng buộc danh tính | Phải kiểm tra issuer, audience, hiệu lực thời gian và thuật toán; không tin payload chỉ vì đọc được |

Trong thực tế, các cơ chế có thể kết hợp: workload dùng mTLS để nhận dạng ở lớp kết nối và gửi access token có scope để API kiểm tra quyền ở lớp ứng dụng. Không có một cơ chế phù hợp tuyệt đối cho mọi hạ tầng.

**Phân biệt access token và định danh:** token là bằng chứng có thời hạn, thường được cấp cho một audience hoặc tài nguyên cụ thể. Service principal là chủ thể nội bộ được ánh xạ từ bằng chứng đã xác thực. Không nên lấy toàn bộ nội dung token làm đối tượng quyền rồi tin vĩnh viễn các claim trong đó.

### 4.2. Một luồng gọi API bằng access token

```mermaid
sequenceDiagram
    participant W as billing-exporter
    participant I as Identity provider
    participant A as invoice-service
    participant P as Policy/data store
    W->>I: Chứng minh workload identity
    I-->>W: Access token có issuer, audience, hạn dùng
    W->>A: GET /invoices/inv-501 + access token
    A->>A: Xác minh token và danh tính workload
    A->>P: Tải service principal, grant, invoice và ngữ cảnh
    P-->>A: Dữ liệu đã kiểm soát
    A->>A: Đánh giá action + resource + tenant + policy
    alt Được phép
        A-->>W: 200 và dữ liệu được phép
    else Không được phép
        A-->>W: 403 (hoặc phản hồi theo chính sách)
    end
```

API phải xác minh những điều kiện phù hợp với loại token đã chấp nhận: chữ ký và thuật toán, issuer (`iss`), audience (`aud`), thời điểm hết hạn (`exp`), thời điểm có hiệu lực nếu áp dụng (`nbf`), và các ràng buộc chính sách như scope. Token dành cho dịch vụ A không mặc nhiên hợp lệ ở dịch vụ B. Việc **decode** phần payload Base64 không có nghĩa token đã được xác minh.

Nếu một dịch vụ bị giới hạn trong mạng private, mạng đó vẫn là **lớp bảo vệ bổ sung**, không thay thế danh tính đã xác thực và quyết định phân quyền. Tương tự, lưu một secret trong biến môi trường không tự đảm bảo secret không bị lộ; cần giới hạn quyền đọc, xoay vòng và bảo vệ quy trình cấp phát.

## 5. Thiết kế dữ liệu service principal

Một đối tượng service principal nội bộ có thể được biểu diễn như sau:

```json
{
  "principalId": "svc_billing_exporter_prod",
  "principalType": "service",
  "displayName": "billing-exporter",
  "status": "active",
  "ownerTeam": "finance-platform",
  "environment": "production",
  "identity": {
    "issuer": "https://identity.example.test",
    "subject": "workload:billing-exporter:production"
  }
}
```

Đây là **mẫu dữ liệu minh họa**, không phải cấu trúc mà client được phép tự khai để nhận đặc quyền. `principalId` là ID nội bộ ổn định; `issuer + subject` ánh xạ bằng chứng danh tính bên ngoài sang principal nội bộ; `status`, `ownerTeam` và `environment` giúp quản lý vòng đời và phạm vi truy cập.

Quyền nên được cấp dưới dạng grant có phạm vi rõ ràng. Ví dụ:

```json
{
  "principalId": "svc_billing_exporter_prod",
  "tenantId": "org-a",
  "actions": ["invoice.read", "export.write"],
  "resourceScope": "approved-export-jobs",
  "grantId": "grant_178"
}
```

Grant mô tả **service principal có thể làm gì, tại đâu và dưới điều kiện nào**. `resourceScope` trong ví dụ là quy ước chính sách nội bộ, không phải trường được OAuth hay một nền tảng xác thực tự định nghĩa. Server phải thực sự thực thi điều kiện đó khi tải và xử lý resource.

Không nên dựa vào `displayName` để làm khóa phân quyền: tên có thể đổi hoặc trùng. Nếu sử dụng nhiều identity provider, định danh như `sub` phải được xét trong không gian tên issuer tương ứng. Quy trình tạo danh tính, liên kết danh tính và cấp quyền cần được phân tách theo trách nhiệm.

### 5.1. Danh tính có phạm vi cụ thể

Thay vì một danh tính `automation-admin` dùng cho mọi nơi, nên tách theo **ứng dụng, môi trường và quyền cần thiết**:

- `svc_billing_exporter_prod`: chỉ đọc dữ liệu hóa đơn và ghi kết quả xuất ở production.
- `svc_billing_exporter_staging`: chỉ truy cập dữ liệu thử nghiệm ở staging.
- `svc_invoice_cleanup_prod`: chỉ xóa những bản ghi đáp ứng chính sách lưu trữ.

Không phải lúc nào cũng cần một principal cho mỗi pod; mục tiêu là không để workload có trách nhiệm hoặc rủi ro khác nhau vô tình dùng chung đặc quyền. Cũng cần tránh chia sẻ cùng credential giữa các danh tính tưởng như đã tách rời.

### 5.2. Độ mới của quyền

Nếu quyền hoặc trạng thái principal bị thu hồi, token đã phát hành có thể còn hiệu lực đến khi hết hạn. Cần thiết kế thời gian sống của token, cách thu hồi/khóa danh tính, bộ nhớ đệm chính sách và kiểm tra lại trạng thái phù hợp với độ nhạy của thao tác. Trên API nguy cơ cao, có thể yêu cầu tra grant hiện hành trước khi thực thi.

## 6. Phân quyền cho service principal bằng RBAC, ABAC và quyền cấp đối tượng

Service principal vẫn là **principal** trong bài toán phân quyền. Việc là máy hay ứng dụng không làm thay đổi bốn yếu tố cơ bản: chủ thể, hành động, tài nguyên và ngữ cảnh.

### RBAC: vai trò dịch vụ

Ví dụ role `invoice_exporter` tại tenant `org-a` có các permission `invoice.read` và `export.create`; role `invoice_archiver` có `invoice.archive`. Không nên gán chung role `tenant_admin` chỉ vì dịch vụ cần một trong các API quản trị.

### ABAC: điều kiện dựa trên thuộc tính

Chính sách có thể yêu cầu `principal.environment == "production"`, trạng thái service là `active`, loại dữ liệu là `non-sensitive`, job chưa hết hạn hoặc nguồn yêu cầu nằm trong phạm vi triển khai được tin cậy. Các thuộc tính này phải có nguồn đáng tin cậy và được cập nhật; một trường `environment: production` do bên gọi tự gửi không đủ để cho phép.

### Quyền cấp đối tượng và tenant

Service có thể được cấp quyền đọc một số invoice ID gắn với job đã phê duyệt, thay vì mọi hóa đơn trong tenant. Một quyền ở `org-a` không cho phép truy cập tài nguyên của `org-b`. Mỗi request cần xác nhận:

1. Danh tính service đã được kiểm chứng, chưa bị vô hiệu hóa.
2. Grant tồn tại, còn hiệu lực, thuộc đúng service principal và tenant.
3. Action được grant cho phép.
4. Resource thực tế thuộc tenant và phạm vi đối tượng của grant/job.
5. Những điều kiện ngữ cảnh bổ sung đều thỏa.

Trong hệ thống đa tenant, path `/tenants/org-a/...`, header `X-Tenant-Id: org-a` hoặc `tenantId` trong body chỉ là **thông tin client đề nghị**. Server phải kiểm tra grant và tenant thực của tài nguyên từ nguồn có thẩm quyền. Đặc biệt, không suy rằng vì service có quyền đọc một hóa đơn của `org-a` thì nó cũng được đọc toàn bộ dữ liệu `org-a`.

## 7. Ví dụ triển khai kiểm tra quyền ở server

Tình huống: worker `billing-exporter` được phép đọc hóa đơn của `org-a` cho một job đã phê duyệt. Job giới hạn tập hóa đơn được xuất; hóa đơn có nhãn `restricted` cần quy trình khác và không được xuất qua job này.

```ts
// Identity này chỉ có thể được tạo bởi tầng middleware xác thực đáng tin cậy.
type VerifiedWorkloadIdentity = {
  issuer: string;
  subject: string;
};

type ServicePrincipal = {
  id: string;
  type: "service";
  status: "active" | "disabled";
};

type ServiceGrant = {
  servicePrincipalId: string;
  tenantId: string;
  actions: string[];
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  classification: "standard" | "restricted";
};

type ApprovedExportJob = {
  id: string;
  tenantId: string;
  workerPrincipalId: string;
  allowedInvoiceIds: string[];
  status: "approved" | "revoked" | "finished";
};

interface ServiceDirectory {
  findByIdentity(identity: VerifiedWorkloadIdentity): Promise<ServicePrincipal | null>;
}

async function resolveServicePrincipal(
  verifiedIdentity: VerifiedWorkloadIdentity,
  directory: ServiceDirectory
): Promise<ServicePrincipal | null> {
  const principal = await directory.findByIdentity(verifiedIdentity);
  return principal?.status === "active" ? principal : null;
}

function canReadInvoiceForExport(
  principal: ServicePrincipal,
  grant: ServiceGrant,
  job: ApprovedExportJob,
  invoice: Invoice
): boolean {
  if (principal.status !== "active") return false;
  if (!grant.active || job.status !== "approved") return false;
  if (grant.servicePrincipalId !== principal.id) return false;
  if (job.workerPrincipalId !== principal.id) return false;
  if (grant.tenantId !== invoice.tenantId || job.tenantId !== invoice.tenantId) {
    return false;
  }
  if (!grant.actions.includes("invoice.read")) return false;
  if (!job.allowedInvoiceIds.includes(invoice.id)) return false;
  if (invoice.classification === "restricted") return false;
  return true;
}
```

Code này là **hàm chính sách minh họa**. Server thực tế còn phải:

- Xác minh access token, certificate hoặc session machine trước khi tạo `VerifiedWorkloadIdentity`.
- Tra service principal và `ServiceGrant` từ nguồn có thẩm quyền; không nhận `grant` hay `principal` tự khai từ request body.
- Lấy `ApprovedExportJob` và `Invoice` từ hệ thống lưu trữ tin cậy; xác nhận quan hệ giữa job, principal và invoice.
- Giới hạn truy vấn dữ liệu theo tenant và phạm vi được phép; kiểm tra quyền gần nơi thực hiện hành động để tránh thay đổi dữ liệu giữa thời điểm kiểm tra và ghi (*TOCTOU*).
- Ghi audit và trả phản hồi từ chối khi không có điều kiện `ALLOW` rõ ràng.

Một API minh họa:

```http
GET /api/tenants/org-a/export-jobs/job-28/invoices/inv-501 HTTP/1.1
Authorization: Bearer <service-access-token>
X-Service-Name: billing-exporter
```

Header `X-Service-Name` chỉ có thể phục vụ mục đích chẩn đoán sau khi đã được kiểm soát; **không dùng nó để xác thực principal**. Giá trị job ID và invoice ID trong URL cũng không chứng minh yêu cầu được phép. Bộ kiểm tra quyền ở server phải lấy thông tin thực tế của chúng rồi đối chiếu với service principal và grant.

## 8. Dịch vụ độc lập và dịch vụ hành động thay mặt người dùng

Hai kiểu hoạt động có ý nghĩa phân quyền khác nhau:

| Kiểu gọi | Actor thực sự | Chủ thể/quyền cần xét | Ví dụ |
| --- | --- | --- | --- |
| **Service tự thực hiện công việc** | `billing-exporter` | Quyền của chính service principal | Job cuối ngày xuất số liệu theo lịch |
| **Service thay mặt người dùng** | `report-api` hoặc `report-worker` | Quyền dịch vụ, quyền người dùng và phạm vi ủy quyền đã được xác minh | Người dùng nhấn “Xuất báo cáo” rồi worker xử lý |

Trong luồng thay mặt người dùng, hãy phân biệt:

- **Actor principal:** dịch vụ nào thực sự gửi request hoặc thực thi hành động.
- **Effective user principal:** người dùng có quyền đang được sử dụng để ra quyết định thay mặt.
- **Delegated scope:** phạm vi cụ thể mà dịch vụ được cấp phép sử dụng thay mặt người dùng.

Ví dụ ngữ cảnh nội bộ sau khi cơ chế ủy quyền đã xác minh:

```json
{
  "actorPrincipalId": "service:report-worker-prod",
  "effectiveUserPrincipalId": "usr_105",
  "tenantId": "org-a",
  "delegatedScopes": ["report.read"],
  "requestId": "req_7842"
}
```

**Không** chấp nhận những giá trị này như một tuyên bố tùy ý từ client. Một ủy quyền hợp lệ cần bằng chứng đã được phát hành và kiểm tra đúng mục đích; thông thường quyết định phải thỏa **quyền của người dùng**, **quyền của dịch vụ** và **scope được ủy quyền**. Người dùng có quyền `report.delete` không có nghĩa worker mang scope `report.read` được phép xóa báo cáo.

Nếu chỉ kiểm tra quyền rộng của một dịch vụ trung gian mà bỏ qua quyền người dùng gây ra nguy cơ **confused deputy**: dịch vụ có đặc quyền cao bị lợi dụng để làm việc thay người không được phép. Nếu chỉ ghi effective user ID mà bỏ actor, audit không còn chỉ ra dịch vụ nào thực sự thực thi.

## 9. Vòng đời và vận hành service principal an toàn

### 9.1. Tạo và cấp quyền

Mỗi service principal cần được gắn với workload cụ thể, nhóm sở hữu, môi trường và mục đích nghiệp vụ. Tạo grant theo **least privilege**: chỉ action, resource, tenant và thời hạn cần dùng. Việc phê duyệt quyền nhạy cảm nên có trách nhiệm và người rà soát được xác định.

### 9.2. Quản lý credential và token

Ưu tiên cơ chế có thời hạn ngắn và được quản lý tự động khi hạ tầng hỗ trợ. Nếu phải dùng secret hoặc khóa riêng, lưu trong hệ thống quản lý bí mật, giới hạn chủ thể được đọc, xoay vòng định kỳ hoặc khi có sự cố, tránh commit vào repository hay ghi vào log. Với mTLS, cần kiểm soát cấp phát, gia hạn và thu hồi chứng chỉ, kể cả việc ánh xạ danh tính trên certificate.

Token cần có audience và thời hạn phù hợp. Không chuyển tiếp bừa access token dùng cho API khác; tránh để token xuất hiện trong URL, log hoặc thông báo lỗi. Quyền token có thể được biểu diễn bằng scope, nhưng scope chỉ là một phần của quyết định: API còn phải kiểm tra tenant, quyền trên đối tượng và điều kiện nghiệp vụ.

### 9.3. Đổi quyền, thu hồi và xóa danh tính

Khi ứng dụng được thay thế hoặc ngừng chạy, vô hiệu hóa grant và credential liên quan; không để lại những “tài khoản máy” không còn chủ sở hữu. Nếu quyền bị thu hồi, rà soát ảnh hưởng của token còn hạn, cache quyết định quyền và tiến trình đang chạy. Tài nguyên đặc biệt nhạy cảm có thể cần kiểm tra trạng thái/grant hiện hành tại thời điểm thực thi.

### 9.4. Audit và giám sát

Nhật ký quyết định quyền nên cho biết: `timestamp`, `requestId`, `actorPrincipalId`, `effectiveUserPrincipalId` (nếu có), `tenantId`, `action`, loại và ID tài nguyên, `decision`, lý do hoặc phiên bản chính sách, và danh tính/nguồn triển khai đáng tin cậy khi cần. Không ghi nguyên access token, API key hoặc private key. Theo dõi truy cập bất thường: service production gọi tài nguyên staging, thao tác ngoài permission thường dùng, tăng đột ngột số lần `DENY`, hoặc danh tính cũ tiếp tục được sử dụng.

## 10. Lỗi phổ biến và các tình huống kiểm thử

| Lỗi | Hậu quả | Biện pháp và kiểm thử |
| --- | --- | --- |
| Tin `X-Service-Name` hay `serviceId` trong body | Bên gọi giả mạo danh tính dịch vụ | Thay header/body nhưng giữ credential cũ; principal hiệu lực không đổi |
| API chỉ decode JWT mà không verify | Chấp nhận token bị sửa claim hoặc giả mạo | Kiểm thử token sai chữ ký, sai issuer, sai audience, hết hạn |
| Dùng cùng credential cho staging và production | Rò rỉ một môi trường ảnh hưởng môi trường khác | Kiểm thử token staging không được truy cập API production |
| Cấp role quản trị cho mọi worker | Một tác vụ bị xâm nhập có thể sửa/xóa dữ liệu diện rộng | Kiểm thử worker chỉ có quyền đọc không gọi được API xóa |
| Tin tenant từ URL/header | Truy cập chéo tenant | Giữ token, đổi `/tenants/org-a` thành `/tenants/org-b`; kỳ vọng từ chối nếu không có grant |
| Chỉ kiểm tra role mà bỏ qua đối tượng | Đọc tài nguyên ngoài job hoặc ngoài phạm vi được cấp | Đổi invoice ID sang bản ghi khác trong cùng tenant; kỳ vọng từ chối khi ngoài scope |
| Dịch vụ thay mặt người dùng nhưng bỏ kiểm tra quyền người dùng | Confused deputy, leo thang đặc quyền | Thử dùng token ủy quyền chỉ đọc để gọi hành động xóa |
| Không quản lý thu hồi token/grant | Dịch vụ đã bị khóa vẫn truy cập được | Thu hồi grant và xác nhận hiệu lực theo chính sách đã thiết kế |
| Ghi đè actor bằng người dùng được đại diện | Không truy vết được workload thực thi | Kiểm tra log có đủ actor và effective user khi được ủy quyền |

### Ma trận thử nghiệm cụ thể

Giả sử `billing-exporter` có grant `invoice.read` tại `org-a` cho job `job-28`; job chỉ chứa `inv-501` và `inv-502`. Tenant `org-b` có hóa đơn `inv-601`.

| Request / trạng thái | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| Token service hợp lệ, đọc `inv-501` thuộc `job-28` | `ALLOW` nếu mọi điều kiện còn hợp lệ | Principal, action, tenant, job, resource khớp |
| Cùng token đọc `inv-601` thuộc `org-b` | `DENY` | Không có grant đúng tenant |
| Cùng token đọc `inv-599` thuộc `org-a` nhưng ngoài job | `DENY` | Không có quyền trên đối tượng cụ thể |
| Cùng token yêu cầu `invoice.delete` | `DENY` | Grant chỉ có `invoice.read` |
| Token hết hạn, giả mạo hoặc cấp cho API khác | Từ chối xác thực, thường trả `401` | Không thể hình thành verified service identity |
| Grant đã bị tắt hoặc job đã bị thu hồi | `DENY` theo chính sách hiệu lực | Điều kiện hiện hành không hợp lệ |
| Service sửa header `X-Service-Name` thành `admin` | Không tăng quyền | Principal xác định từ bằng chứng tin cậy |
| Service hành động thay user có scope `report.read` để gọi `report.delete` | `DENY` | Hành động vượt phạm vi ủy quyền |

Với resource không được phép hiển thị sự tồn tại, API có thể trả `404 Not Found` thay vì `403 Forbidden` theo chính sách nhất quán. Dù dùng mã nào, tuyệt đối không trả nội dung trái phép. Nếu thiếu dữ liệu chính sách cần thiết, **fail closed**; nếu không có rule `ALLOW` rõ ràng, áp dụng **deny by default**.

## 11. Bài tập tình huống

**Bối cảnh:** Một nền tảng thương mại có ba dịch vụ:

- `orders-api`: đọc trạng thái hàng tồn khi tạo đơn.
- `inventory-api`: cung cấp API kiểm tra tồn kho và điều chỉnh số lượng.
- `nightly-cleanup`: job xóa dữ liệu đơn hàng đã hết thời hạn lưu trữ.

Nền tảng vận hành tenant `shop-a` và `shop-b`. `orders-api` chỉ được `inventory.read` cho các tenant đang phục vụ. `nightly-cleanup` chỉ được `order.delete-expired` đối với dữ liệu đúng điều kiện lưu trữ.

Hãy trả lời các câu hỏi:

1. Tại sao không nên để cả `orders-api` và `nightly-cleanup` dùng chung một service principal có quyền quản trị toàn hệ thống?
2. `orders-api` gửi `X-Service-Name: nightly-cleanup` rồi gọi API xóa đơn hết hạn. Server phải dựa vào đâu để xác định principal thực sự?
3. `orders-api` có token hợp lệ, nhưng gọi `inventory.read` của `shop-b` trong khi chỉ được cấp grant cho `shop-a`. Việc đã xác thực thành công có đủ để `ALLOW` không?
4. `nightly-cleanup` có quyền `order.delete-expired`; liệu nó có thể xóa bất kỳ đơn hàng nào chỉ vì action chứa từ `delete`?
5. Nếu một worker xuất báo cáo thay mặt người dùng, log và chính sách cần xem xét những danh tính/phạm vi nào?

**Gợi ý đáp án:**

1. Quyền chung quá rộng mở rộng phạm vi thiệt hại, khiến khó thu hồi quyền theo workload, khó ghi audit và khó xác định nhóm chịu trách nhiệm. Cần danh tính riêng và grant theo đúng nhiệm vụ.
2. Từ token, chứng chỉ hoặc bằng chứng workload identity đã được kiểm chứng và được ánh xạ sang principal nội bộ; không dựa vào header do client tự đặt.
3. Không. Cần kiểm tra quyền theo tenant và tài nguyên; nếu chỉ có grant ở `shop-a` thì yêu cầu đối với `shop-b` phải bị từ chối.
4. Không. API phải xác minh đơn thực sự quá hạn, thuộc tenant và phạm vi grant tương ứng, đồng thời thỏa các điều kiện ngữ cảnh của chính sách.
5. Ghi được **actor service principal**, **effective user principal** (nếu có), scope ủy quyền, tenant, resource, action và kết quả; không cấp quyền vượt quá quyền user, quyền service hoặc ủy quyền hợp lệ.

## Ghi nhớ

**Service principal là danh tính chủ thể của phần mềm khi yêu cầu quyền**, không phải một tên tùy ý, một secret hay một role. Danh tính phải được xác thực trước, rồi server mới đánh giá **action**, **resource** và **context** trên cơ sở các grant có phạm vi. Hệ thống an toàn tách quyền giữa các workload, môi trường và tenant; thực thi quyền trên từng đối tượng; kiểm soát ủy quyền thay mặt người dùng; và có cơ chế quản lý vòng đời, thu hồi, kiểm toán cùng kiểm thử xuyên suốt.
