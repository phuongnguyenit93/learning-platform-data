# Need-to-know giữa các component

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **compartmentalization** (phân khoang) và nguyên tắc **need-to-know** trong thiết kế bảo mật giữa các component, service, worker, kho dữ liệu và control plane.
2. Phân biệt **được kết nối**, **được xác thực**, **được phép thực hiện thao tác** và **thực sự cần biết dữ liệu**; tránh suy luận sai rằng mạng nội bộ hoặc token hợp lệ cho phép đọc mọi thông tin.
3. Thiết kế hợp đồng dữ liệu/API/event chỉ trao đổi trường cần thiết cho nhiệm vụ, có **phạm vi tài nguyên, danh tính, thời hạn và mục đích** rõ ràng.
4. Giới hạn khả năng một component bị chiếm quyền đọc secret, truy xuất dữ liệu tenant khác, di chuyển ngang hoặc chiếm quyền quản trị.
5. Đánh giá rủi ro từ shared database, event bus, cache, log, batch job, metadata và môi trường triển khai; kiểm tra các lớp phòng vệ thực tế.
6. Viết tài liệu quyết định kiến trúc và kiểm thử âm tính để xác minh ranh giới need-to-know **trước khi triển khai production**.

## 1. Một component có thật sự cần biết tất cả?

Một nền tảng SaaS xử lý hóa đơn có các component:

- **Invoice API:** người dùng tạo, xem và chỉnh sửa hóa đơn.
- **PDF Renderer:** tạo bản PDF từ dữ liệu đã được cho phép.
- **Notification Service:** gửi thông báo “hóa đơn đã phát hành”.
- **Analytics Service:** thống kê số lượng, trạng thái và doanh thu.
- **Audit Service:** lưu dấu vết hành động bảo mật.

Nếu cả năm component cùng có credential đọc toàn bộ bảng `invoices` (gồm số tài khoản thanh toán, địa chỉ và dữ liệu khách hàng), một lỗi bảo mật trong **Notification Service** có thể làm lộ dữ liệu mà dịch vụ này **không hề cần** để gửi thông báo.

Đây là vấn đề của **need-to-know**: mỗi component chỉ nên nhận hoặc truy cập **những thông tin cần thiết** để thực hiện nhiệm vụ đã xác định. Nó gắn liền với **compartmentalization**: tách dữ liệu, quyền, chức năng và ranh giới tin cậy để sự cố ở một khoang không mặc nhiên lan sang tất cả khoang khác.

> **Câu hỏi cốt lõi:** Nếu component A bị chiếm quyền thực thi mã, nó có thể đọc được những dữ liệu, credential, kết quả cache và chức năng nào mà công việc hợp lệ của A chưa bao giờ cần tới?

Phân khoang không nhằm tạo thật nhiều microservice. Một hệ thống chia thành 20 service nhưng dùng chung một tài khoản DB toàn quyền, một secret quản trị và một message topic chứa mọi dữ liệu **chưa chắc** được phân khoang tốt hơn một ứng dụng ít thành phần có ranh giới quyền được cưỡng chế rõ ràng.

## 2. Phân biệt các nguyên tắc bổ trợ

| Nguyên tắc | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Compartmentalization** | Nếu một component thất bại, phạm vi ảnh hưởng được cô lập ở đâu? | Worker xử lý ảnh không có đường tới bảng thanh toán |
| **Need-to-know** | Component cần **biết** trường thông tin hoặc tài nguyên nào để hoàn thành nhiệm vụ? | Notification nhận mã hóa đơn và email nhận thông báo, không nhận số tài khoản |
| **Least privilege** | Component cần **quyền thực hiện** hành động nào, trên tài nguyên nào và trong bao lâu? | Worker chỉ có quyền đọc tệp của job và ghi bản kết quả |
| **Complete mediation** | Mọi truy cập nhạy cảm có qua kiểm tra quyền phù hợp không? | Repository và data service kiểm tra tenant và scope trước khi trả dữ liệu |
| **Defense in depth** | Một lớp kiểm soát bị vượt qua còn lớp độc lập nào bảo vệ? | NetworkPolicy, identity, data grant và quyền database |
| **Separation of duties** | Có một danh tính nào vừa dùng dữ liệu vừa tự cấp thêm quyền không? | Pipeline deploy không tự sửa IAM/role dữ liệu |
| **Secure defaults** | Khi chưa có cấu hình/ủy quyền rõ ràng, dữ liệu được cho phép hay từ chối? | Consumer mới mặc định không được subscribe event nhạy cảm |

**Need-to-know không đồng nghĩa “ẩn dữ liệu trên UI”.** Một trường không được hiển thị nhưng vẫn xuất hiện trong JSON response, event payload, log hoặc cache đã rời khỏi khoang nguồn. Bất kỳ component nhận dữ liệu đều có nguy cơ lưu, ghi log, sao chép hoặc làm rò dữ liệu đó.

### 2.1. Kết nối không phải quyền và quyền không đồng nghĩa nhu cầu

Một service có thể:

1. **Kết nối tới API** qua mạng nhưng chưa xác thực.
2. **Xác thực danh tính workload** thành công nhưng không có quyền đọc tài nguyên.
3. **Được phân quyền** đọc một tài nguyên nhưng vẫn không cần tất cả trường dữ liệu của tài nguyên để thực hiện nhiệm vụ.
4. **Cần một trường cụ thể** trong thời điểm ngắn; không vì vậy cần quyền truy cập vĩnh viễn vào database nguồn.

Thiết kế tốt phải trả lời **cả bốn cấp**. Nếu dừng ở “service B có token hợp lệ và ở cùng VPC”, ranh giới bảo mật thường quá rộng.

## 3. Xác định các khoang bảo mật theo dữ liệu và mục đích

Khoang không nhất thiết trùng với container, namespace hoặc microservice. Một khoang hữu ích cần có: **tài sản**, **chủ thể truy cập**, **phạm vi quyền**, **đường dữ liệu**, **thành phần thực thi** và **cách phục hồi khi bị xâm phạm**.

Ví dụ phân chia một nền tảng hóa đơn:

| Khoang | Tài sản chính | Component được phép biết | Component không cần biết |
| --- | --- | --- | --- |
| **Identity** | Danh tính, trạng thái phiên, thông tin xác thực | IdP, dịch vụ xác minh theo chức năng | PDF renderer, analytics không cần mật khẩu/refresh token |
| **Invoice** | Nội dung và trạng thái hóa đơn | Invoice API; renderer chỉ đúng dữ liệu job | Notification không cần toàn bộ nội dung |
| **Payment** | Dữ liệu thanh toán nhạy cảm, thông tin đối soát | Payment Service theo nhiệm vụ | Notification, preview worker, dịch vụ tìm kiếm tài liệu |
| **Notification** | Địa chỉ nhận thông báo, template, trạng thái gửi | Notification Service | Không cần secret ký token hoặc toàn bộ hóa đơn |
| **Analytics** | Số liệu đã tổng hợp hoặc được giảm định danh | Analytics Service theo chính sách | Không cần mặc định nhận mọi dữ liệu thô |
| **Operations** | IAM, deploy, cấu hình mạng, backup | Tài khoản quản trị được kiểm soát riêng | Runtime identity của app/worker |
| **Audit** | Sự kiện bảo mật và dấu vết truy cập | Audit writer/reader theo chức năng | Tài khoản runtime không được xóa lịch sử tùy ý |

### 3.1. Nhãn phân loại dữ liệu hỗ trợ quyết định

Một mô hình có thể chia thông tin thành:

- **Public:** thông tin cố ý công bố, ví dụ tài liệu API công khai.
- **Internal:** dữ liệu vận hành nội bộ không nên phát tán rộng.
- **Confidential:** hồ sơ khách hàng, dữ liệu kinh doanh hoặc metadata nhạy cảm.
- **Restricted:** bí mật xác thực, khóa riêng, dữ liệu thanh toán hoặc thông tin có tác động nghiêm trọng khi lộ.

Đây là phân loại **minh họa**, không phải bảng nhãn bắt buộc. Tổ chức cần định nghĩa theo rủi ro và yêu cầu pháp lý của mình. Cùng một trường có thể đổi mức nhạy cảm theo ngữ cảnh: số hóa đơn đơn lẻ có thể ít nhạy cảm, nhưng chuỗi số hóa đơn kết hợp tenant, thời gian và doanh thu có thể tiết lộ quan hệ kinh doanh.

### 3.2. Ma trận “ai cần biết gì”

| Dữ liệu | Invoice API | PDF Renderer | Notification | Analytics | Audit |
| --- | :---: | :---: | :---: | :---: | :---: |
| Nội dung hóa đơn của request hợp lệ | Có, theo tài nguyên | Có, theo job | Không | Không mặc định | Không |
| Email người nhận thông báo | Khi cần nghiệp vụ | Không mặc định | Có, theo job | Không | Không mặc định |
| Mã hóa đơn và trạng thái | Có | Có, theo job | Có | Có thể ở dạng tổng hợp | ID/sự kiện phù hợp |
| Thông tin thanh toán đầy đủ | Chỉ khi thực sự cần | Theo chính sách tài liệu | Không | Không | Không |
| Refresh token, private signing key | Không | Không | Không | Không | Không |
| Tổng số hóa đơn theo ngày | Khi có chức năng | Không | Không | Có | Không |
| Danh tính tác nhân và hành động bảo mật | Có thể ghi sự kiện | Có thể ghi sự kiện | Có thể ghi sự kiện | Không mặc định | Có, theo mục đích |

Không nên dùng ma trận này như ACL triển khai trực tiếp. Nó là **đầu vào để tạo policy và hợp đồng dữ liệu**. Các ô “có” vẫn cần điều kiện về tenant, actor, job, thời hạn và môi trường.

## 4. Sơ đồ tin cậy: để dữ liệu ở khoang nguồn nếu có thể

Giả sử client yêu cầu phát hành hóa đơn. Thay vì để mọi consumer tự truy cập database hóa đơn, Invoice Service có thể xuất **sự kiện tối thiểu** và cung cấp endpoint lấy dữ liệu theo scope cho những nghiệp vụ thực sự cần.

```mermaid
flowchart LR
    U["Người dùng<br/>client không đáng tin"]
    API["Invoice API<br/>AuthN + AuthZ"]
    STORE[("Invoice Data Store<br/>phạm vi tenant")]
    EVENT["Event Broker<br/>ACL theo topic/consumer"]
    N["Notification Service<br/>chỉ thông tin thông báo"]
    P["PDF Renderer<br/>grant theo job"]
    A["Analytics Pipeline<br/>aggregate/limited fields"]
    KMS["KMS / Secret Manager<br/>scope theo workload"]
    AUD[("Audit Store<br/>log tối thiểu")]

    U --> API
    API -->|"Truy vấn theo tenant/tài nguyên"| STORE
    API -->|"InvoiceIssued:<br/>event tối thiểu"| EVENT
    EVENT -->|"Chỉ event được phép"| N
    EVENT -->|"Job ID / scope"| P
    EVENT -->|"Dữ liệu đã phân loại"| A
    P -->|"Đọc tài liệu qua grant hẹp"| API
    API --> KMS
    API -.->|"Security event"| AUD
    N -.->|"Send status"| AUD
```

Một số đường trên chỉ là **mô hình tham khảo**. Ví dụ, renderer có thể đi qua Data Access Service khác thay vì gọi Invoice API. Điều quan trọng là lớp truy cập được chọn phải **xác thực danh tính, hạn chế dữ liệu và thực thi scope ở phía nguồn**, không tin hoàn toàn các trường do consumer tự khai.

### 4.1. Đánh dấu ranh giới qua từng giao diện

Với mỗi mũi tên trong sơ đồ, ghi lại:

1. Ai là **bên gửi** và **bên nhận**?
2. Bằng chứng danh tính workload và, nếu có, danh tính người dùng được truyền như thế nào?
3. Payload chứa những trường nào; trường nào là bắt buộc và trường nào có thể loại?
4. Component nhận được phép lưu dữ liệu trong bao lâu và tái sử dụng cho mục đích gì?
5. Có giới hạn **tenant, resource, action, audience và TTL** không?
6. Nếu bên nhận bị chiếm, nó có thể yêu cầu thêm thông tin gì từ bên gửi?
7. Nếu message bị replay, lộ hoặc gửi sai consumer, hệ thống có còn an toàn không?
8. Ai có thể sửa policy, ACL hoặc giao diện để mở rộng lượng dữ liệu chia sẻ?

Một giao tiếp có TLS và xác thực service nhưng gửi toàn bộ hồ sơ khách hàng cho component chỉ cần một ID vẫn là **vi phạm need-to-know**.

## 5. Thiết kế API contract: trả đúng dữ liệu cho đúng công việc

### 5.1. Phản ví dụ: trả object nguyên bản

Giả sử Invoice API lưu bản ghi có nhiều trường:

```json
{
  "invoiceId": "inv-1402",
  "tenantId": "tenant-A",
  "status": "issued",
  "recipientEmail": "recipient@example.invalid",
  "totalAmount": 1250000,
  "paymentAccount": "SENSITIVE_PAYMENT_DATA",
  "internalRiskNotes": "INTERNAL_ONLY",
  "providerCredential": "NEVER_RETURN_THIS"
}
```

Nếu notification component chỉ cần biết người nhận và việc hóa đơn đã phát hành, trả toàn bộ bản ghi vì “đỡ viết DTO” làm tăng dữ liệu có thể bị lộ qua log, crash dump hoặc quyền của consumer.

### 5.2. Chuyển sang DTO theo mục đích

```json
{
  "eventId": "evt-2048",
  "type": "invoice.issued.v1",
  "invoiceId": "inv-1402",
  "recipientEmail": "recipient@example.invalid",
  "locale": "vi-VN"
}
```

Payload thứ hai giảm trường dữ liệu, nhưng `recipientEmail` vẫn là dữ liệu cần bảo vệ. Nếu consumer không cần email trực tiếp vì có một dịch vụ gửi thông báo chuyên dụng, có thể thay bằng **notification job ID** hoặc tham chiếu có giới hạn.

Đặc biệt, **không đặt private key, access token hay DB credential** trong payload event để “worker có thể tự truy cập nguồn”. Nếu cần dữ liệu vào thời điểm xử lý, consumer có thể yêu cầu grant ngắn hạn có scope hẹp qua một service đáng tin.

### 5.3. Data Transfer Object và explicit allowlist

Trong TypeScript, tránh trả thẳng entity/ORM record từ repository tới các consumer:

```ts
type InvoiceRecord = {
  invoiceId: string;
  tenantId: string;
  status: "draft" | "issued" | "paid";
  recipientEmail: string;
  amount: number;
  paymentAccount: string;
  internalRiskNotes: string;
};

type NotificationPayload = {
  invoiceId: string;
  recipientEmail: string;
  locale: string;
};

function toNotificationPayload(
  invoice: InvoiceRecord,
  locale: string
): NotificationPayload {
  // Explicit allowlist: chỉ những trường phục vụ thông báo.
  return {
    invoiceId: invoice.invoiceId,
    recipientEmail: invoice.recipientEmail,
    locale
  };
}
```

**Giới hạn của ví dụ:** DTO chỉ giúp giảm dữ liệu **sau khi** service đã đọc bản ghi. Nếu Notification Service trực tiếp có credential đọc toàn bộ database, đổi DTO không giảm quyền thật của service bị chiếm. Nên đặt DTO tại **component sở hữu dữ liệu**, chỉ gửi dữ liệu đã được phân loại qua giao diện; kiểm soát quyền truy cập ở nguồn và broker.

### 5.4. Tránh “lọc những trường không được phép”

Một cách nguy hiểm là tạo response từ toàn bộ object rồi xóa vài trường:

```ts
// KHÔNG nên dùng với dữ liệu nhạy cảm: trường mới trong entity
// có thể vô tình xuất hiện khi schema được mở rộng.
const unsafePayload = { ...invoice } as Record<string, unknown>;
delete unsafePayload.paymentAccount;
delete unsafePayload.internalRiskNotes;

// Ưu tiên dựng object mới theo allowlist đã duyệt.
const safePayload = toNotificationPayload(invoice, "vi-VN");
```

Ngay cả allowlist vẫn phải được review khi mục đích xử lý thay đổi. “Không chứa secret” không đồng nghĩa có thể chia sẻ tùy tiện tất cả dữ liệu cá nhân hoặc dữ liệu kinh doanh.

## 6. Quyền theo dữ liệu, không chỉ theo service name

Một dịch vụ có thể cần nhiều cấp quyền khác nhau theo thao tác:

| Component | Cần làm | Không được làm chỉ vì ở cùng mạng |
| --- | --- | --- |
| Notification | Gửi thông báo theo job được chấp nhận | Liệt kê mọi hóa đơn hoặc đọc thông tin thanh toán |
| PDF Renderer | Đọc dữ liệu được phép cho bản PDF trong job | Truy vấn toàn bộ tenant, lấy secret của IdP |
| Analytics | Đọc số liệu thuộc dataset được phê duyệt | Tự kéo dữ liệu cá nhân raw ngoài mục đích thống kê |
| Search | Tạo/chỉ trả kết quả theo quyền xem của actor | Công khai snippet hoặc count của tài liệu private |
| Backup Agent | Thực hiện backup theo quyền riêng | Tự cấp admin DB hoặc xóa mọi backup không kiểm soát |
| Deploy Pipeline | Deploy artifact đã duyệt cho workload được chỉ định | Tự sửa IAM, tăng quyền data access và xóa audit |

Để triển khai quyền theo từng ranh giới, cân nhắc:

- **Workload identity riêng** thay vì shared credential cho mọi component.
- **Audience** của token ràng buộc với dịch vụ nhận; access token dành cho Data API không mặc nhiên dùng được ở Admin API.
- **Action/resource scope:** quyền `invoice:read-for-pdf` có thể chỉ cho một invoice, không phải `invoice:*`.
- **Thời hạn:** credential/grant chỉ hợp lệ trong khoảng thực sự cần; thu hồi khi job hủy.
- **Network:** chỉ cho phép kết nối tới service đích cần thiết, cả ingress lẫn egress.
- **Data boundary:** repository, DB hoặc service nguồn áp dụng điều kiện tenant/resource; không tin client tự điền `tenantId`.
- **Audit:** ghi hoạt động đọc dữ liệu nhạy cảm, thay quyền, truy cập trái phạm vi nhưng không ghi dữ liệu thô.

**Một danh tính hợp lệ chưa chắc có quyền đọc dữ liệu.** Và có quyền đọc một hóa đơn chưa đồng nghĩa Notification phải nhận toàn bộ hóa đơn khi chỉ cần thông báo trạng thái.

## 7. Mẫu truy cập dữ liệu theo tenant và tài nguyên

Giả sử Renderer chỉ có thể đọc dữ liệu để tạo PDF của một hóa đơn đã được cho phép. Invoice Service có thể phát một grant giới hạn:

```json
{
  "issuer": "trusted-job-grant-service",
  "subject": "pdf-renderer-workload",
  "audience": "invoice-data-service",
  "tenantId": "tenant-A",
  "invoiceId": "inv-1402",
  "actions": ["invoice:read-for-render"],
  "expiresAt": "2026-12-03T09:10:00Z",
  "grantId": "grant-2048"
}
```

Đây chỉ là **payload khái niệm**, không phải token đủ điều kiện bảo mật. Trong hệ thống thật, nguồn phát grant cần xác minh quyền và trạng thái job; phía nhận xác minh chữ ký/chứng thực, issuer, audience, subject, action, resource, thời hạn và thu hồi. Renderer không được có secret tự ký hoặc tự kéo dài grant không giới hạn.

### 7.1. Service kiểm tra chính sách trước khi trả dữ liệu

```ts
type VerifiedWorkload = {
  workloadId: string;
};

type VerifiedJobGrant = {
  subject: string;
  tenantId: string;
  invoiceId: string;
  actions: ReadonlyArray<string>;
  expiresAtMs: number;
  grantId: string;
};

async function getInvoiceForPdf(
  worker: VerifiedWorkload,
  rawGrant: string,
  requestedInvoiceId: string
): Promise<InvoicePdfData> {
  // Hàm do verifier được hỗ trợ cung cấp, kiểm tra issuer/audience,
  // xác thực token, thời gian và loại grant được phép.
  const grant: VerifiedJobGrant =
    await trustedGrantVerifier.verify(rawGrant, "invoice-data-service");

  if (
    grant.subject !== worker.workloadId ||
    grant.invoiceId !== requestedInvoiceId ||
    !grant.actions.includes("invoice:read-for-render") ||
    !Number.isSafeInteger(grant.expiresAtMs) ||
    Date.now() >= grant.expiresAtMs
  ) {
    throw new ForbiddenError();
  }

  // Nếu job bị hủy hoặc grant bị thu hồi, không trả dữ liệu.
  const validJob = await jobPolicy.isActiveAndAuthorized(grant.grantId);
  if (!validJob) {
    throw new ForbiddenError();
  }

  // Phạm vi được cưỡng chế trong truy vấn, không từ request của worker.
  const invoice = await invoiceRepository.findForPdf(
    grant.tenantId,
    grant.invoiceId
  );
  if (!invoice) {
    throw new NotFoundError();
  }

  // Chỉ xuất DTO có trường thực sự cần cho quá trình render.
  return invoicePdfMapper.toPdfData(invoice);
}
```

Đây là **mã giả kiến trúc**, giả định `VerifiedWorkload` xuất phát từ kênh xác thực workload đáng tin và các component thư viện được triển khai đúng. Cần kiểm soát lỗi của `jobPolicy` và verifier theo hướng từ chối, kiểm tra hành vi khi job dài hoặc quyền đổi, đồng thời không trả raw database entity chứa trường thừa.

### 7.2. Ràng buộc ở repository/data boundary

```sql
SELECT invoice_id, issued_at, recipient_name, line_items, total_amount
FROM invoices
WHERE tenant_id = :verified_tenant_id
  AND invoice_id = :grant_invoice_id
LIMIT 1;
```

Trong ví dụ, hai tham số phải đến từ **grant đã xác minh**, không phải giá trị `tenantId` và `invoiceId` do worker có thể tự sửa rồi được hệ thống tin tưởng. Truy vấn SQL phải dùng parameter binding của driver và cấu trúc dữ liệu phù hợp.

Phạm vi DB còn tùy chính sách tài liệu: ngay cả trong một tenant, không phải mọi hóa đơn đều có cùng quyền đọc. Với dữ liệu có quyền phức tạp, service nguồn phải áp dụng chính sách sở hữu/ủy nhiệm/trạng thái trước khi trả thông tin.

### 7.3. Vì sao chỉ có grant trong code chưa đủ?

Nếu Renderer bị chiếm quyền **và** cũng có credential SQL đọc mọi tenant, nó có thể bỏ qua hàm trên để query trực tiếp. Cần loại bỏ đường DB rộng khỏi Renderer hoặc thiết kế ranh giới DB có quyền hạn chế độc lập. Mục tiêu là **không tồn tại đường thay thế dễ dàng tới cùng dữ liệu**.

## 8. Event bus và queue: rò rỉ có thể xảy ra qua fan-out

Hệ thống event-driven có ưu điểm tách sự kiện và consumer, nhưng cũng dễ lan dữ liệu rộng. Một event gửi tới nhiều consumer không có nghĩa mọi consumer đều cần cùng payload.

### 8.1. Câu hỏi bắt buộc cho một topic/event

1. Event được phát cho **ai**, và danh tính consumer được xác minh thế nào?
2. Broker có ACL topic/partition/subscription phù hợp không?
3. Payload có mang dữ liệu cá nhân, secret hoặc thông tin tài chính không?
4. Consumer nào cần dữ liệu thô, consumer nào chỉ cần sự kiện trạng thái?
5. Event lưu bao lâu; replay từ đầu có khiến dữ liệu cũ bị lộ cho consumer mới không?
6. Có DLQ (dead-letter queue), monitoring hoặc debug sink nhận **toàn bộ payload** không?
7. Có bảo vệ tenant và phân loại dữ liệu khi nhân bản sang analytics/test không?
8. Khi thu hồi quyền consumer, credential/ACL, subscriber cũ và dữ liệu đã sao chép được xử lý thế nào?

### 8.2. Chia hợp đồng theo mục đích

Thay vì một event `InvoiceEverythingChanged` chứa mọi trường, có thể dùng:

- `InvoiceIssued`: event ID, invoice ID, trạng thái; nguồn chỉ gửi trường cần cho các subscriber đã duyệt.
- `NotificationRequested`: notification ID, template và dữ liệu nhận đã được phân quyền tối thiểu.
- `PdfRenderRequested`: job ID, invoice ID; renderer lấy DTO được phép qua grant.
- `InvoiceMetricsUpdated`: giá trị tổng hợp hoặc chỉ số đã phân loại cho analytics.

**Không có một cấu trúc chuẩn cho mọi hệ thống.** Việc tách topic/event cần cân đối ordering, consistency, idempotency và số lượng consumer. Nếu tách mà vẫn dùng cùng broker account toàn quyền và DLQ lưu full payload cho mọi người, ranh giới vẫn có thể bị phá.

### 8.3. Không tin payload queue như bằng chứng quyền

```json
{
  "jobId": "job-381",
  "tenantId": "tenant-A",
  "invoiceId": "inv-1402",
  "requestedBy": "user-12"
}
```

Payload trên chỉ là **dữ liệu mô tả job**, không tự chứng minh user-12 được phép đọc hóa đơn hoặc job còn hiệu lực. Worker cần lấy bản ghi job từ nguồn tin cậy hoặc xác minh grant đã được phát hành theo chính sách. Nếu một actor có thể tự enqueue message bất kỳ, việc tin `tenantId` trong JSON sẽ trở thành lỗ hổng phân quyền.

## 9. Shared database: đơn giản khi phát triển, khó giới hạn quyền

Khi nhiều service cùng dùng một database và một user toàn quyền, việc phân khoang ở tầng mã nguồn có thể **không được cưỡng chế**.

### 9.1. Ba phương án thường gặp

| Mô hình | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| **Shared DB, shared account** | Dễ bắt đầu, ít vận hành | Một credential có thể đọc/ghi dữ liệu ngoài trách nhiệm |
| **Shared DB, role/schema phân quyền** | Có thể giới hạn bảng/hành động cho từng service | Quản lý grant, migration, quyền gián tiếp và câu lệnh đặc quyền |
| **Data owner API / service boundary** | Consumer truy cập dữ liệu qua API có policy và DTO theo mục đích | Thêm dependency, độ trễ, cần bảo vệ đường service-to-service |
| **Phân vùng database theo dữ liệu/tenant** | Có thể tăng cô lập khi credential bị lộ | Quản lý dữ liệu, connection, backup, migration và chi phí phức tạp |

Không có mô hình bắt buộc cho mọi ứng dụng. Nhưng nếu threat model xem Notification là bề mặt dễ bị xâm phạm, thiết kế cho Notification quyền SQL đọc toàn bộ hóa đơn là **rủi ro cần xử lý** dù code hiện tại không gọi các bảng đó.

### 9.2. Ví dụ giới hạn quyền database theo nhiệm vụ

Giả sử Notification chỉ cần đọc trạng thái gửi được lưu trong schema riêng. Một role DB dành cho Notification có thể chỉ được phép thao tác trên những bảng phục vụ trạng thái thông báo, không được đọc bảng payment hay secrets.

```sql
-- Chỉ minh họa ý tưởng. Thực thi trong quy trình quản lý DB có thẩm quyền.
GRANT USAGE ON SCHEMA notification TO notification_app;
GRANT SELECT, INSERT, UPDATE
ON notification.delivery_status TO notification_app;

-- Không cấp quyền SELECT trên invoice.payment_details,
-- identity.credentials hoặc các bảng khác cho notification_app.
```

Đây không phải script triển khai hoàn chỉnh: trước đó cần tạo role, cấu hình quyền mặc định và quyền kế thừa, xem public grants, chức năng/VIEW có thể lộ dữ liệu, quyền trên sequence và các cơ chế bypass. Những yêu cầu này phụ thuộc database engine và cấu trúc thực tế.

Nếu không dùng direct DB mà qua Invoice Data API, component nguồn phải kiểm tra **workload identity, job grant, tenant và action** thay vì cung cấp endpoint `GET /invoices/all` cho mọi service nội bộ.

### 9.3. Row-Level Security và giới hạn của tenant context

RLS có thể là lớp hữu ích để tránh query quên bộ lọc tenant; nhưng nếu service account có quyền bỏ qua RLS hoặc tiến trình bị chiếm có thể tự đặt tenant context rồi chạy SQL tùy ý, RLS **chưa chắc** ngăn được kẻ tấn công truy cập tenant khác.

Để đánh giá, cần kiểm tra:

- DB role thực tế có bypass RLS, là table owner hoặc có quyền vượt phạm vi không?
- Tenant context được gắn với danh tính đã xác minh như thế nào?
- Connection pool có làm rò tenant context giữa các request không?
- Người dùng/nghiệp vụ trong **cùng tenant** có quyền khác nhau không?
- Tài khoản migration, backup hoặc analytics có quyền rộng và được bảo vệ riêng không?

Không lấy tên tính năng RLS làm bằng chứng đủ; phải kiểm thử với **danh tính DB và đường truy cập thực tế**.

## 10. Metadata, logs và observability cũng cần need-to-know

Một hệ thống có thể giới hạn bản ghi database nhưng vẫn làm lộ thông tin qua:

- Search index và snippet chứa dữ liệu nhạy cảm.
- Số lượng hóa đơn, tổng doanh thu hoặc tên khách hàng trong metrics label.
- Distributed tracing có body request/response hoặc token.
- Log chứa header `Authorization`, session cookie hoặc payload event đầy đủ.
- Error reporting lưu stack trace kèm biến môi trường/credential.
- Audit event nhúng bản sao hồ sơ khách hàng thay vì thông tin hành động tối thiểu.

### 10.1. Phân định mục đích cho từng kho quan sát

| Component | Thông tin cần thiết | Thông tin thường không cần |
| --- | --- | --- |
| Metrics | Số lượng request, latency, lỗi tổng hợp | Tên khách hàng, access token, nội dung hóa đơn |
| Tracing | Correlation/span ID, dependency và thời gian xử lý | Raw body thanh toán hoặc secret |
| Application log | Loại lỗi, mã tác vụ, trạng thái, định danh được phép | Password, cookie, private key, dữ liệu cá nhân không phục vụ điều tra |
| Audit | Ai thực hiện hành động nhạy cảm, tài nguyên, thời điểm, kết quả | Bản sao toàn bộ nội dung tài liệu hoặc secret |
| Alerting | Loại sự cố, vùng ảnh hưởng, tham chiếu điều tra | Dataset thô được gửi sang kênh thông báo ít quyền |

**Cắt trường trước khi phát sự kiện**, thay vì gửi full object rồi hy vọng từng consumer che đúng trường. Cần quản lý retention, quyền truy cập, xuất dữ liệu và việc dữ liệu production bị sao chép sang môi trường test.

### 10.2. Đừng biến correlation ID thành thông tin nhạy cảm

Correlation ID nên là định danh không tiết lộ secret hoặc dữ liệu nghiệp vụ. Không dùng token phiên, email đầy đủ hoặc chuỗi có quyền truy cập làm request ID. Khi cần liên kết người dùng, hãy dùng định danh phù hợp chính sách và kiểm soát nơi truy cập.

## 11. Cache, CDN và file tạm: ranh giới dễ bị bỏ sót

### 11.1. Cache kết quả theo quyền

Một cache chỉ dùng khóa `invoice:<invoiceId>` có thể trả dữ liệu sai tenant hoặc sai người nếu ID không toàn cục hoặc policy thay đổi. Thêm tenant vào khóa giảm một số nguy cơ, nhưng **chưa đủ** với tài liệu private trong cùng tenant.

```ts
// Phản ví dụ: cache một response đã được duyệt cho user A
// rồi trả lại cho user B mà không kiểm tra quyền.
const unsafeCacheKey = "invoice:" + invoiceId;

// Một phần của thiết kế có scope, không thay thế AuthZ:
const scopedCacheKey =
  "tenant:" + principal.tenantId + ":invoice:" + invoiceId;
```

Có thể cache dữ liệu được phân loại nhưng vẫn kiểm tra quyền ở điểm phân phối, hoặc dùng cache key theo actor/permission version với invalidation đáng tin. Phải nêu cơ chế thu hồi quyền và độ trễ chấp nhận được.

### 11.2. CDN và signed URL

Một file PDF của tenant A không nên được cache như nội dung public nếu nó cần xác thực người nhận. Signed URL còn hiệu lực là **bearer credential tạm thời**; nếu link bị log/chia sẻ, người có link có thể truy cập theo quyền đã cấp.

Thiết kế cần:

- TTL và phạm vi đối tượng/hành động phù hợp.
- Kiểm soát cache headers và cách CDN phân biệt private/public response.
- Chính sách khi user mất quyền hoặc job bị hủy.
- Dọn file xuất và bản sao tạm, bao gồm đường khôi phục khi thao tác lỗi.

Không thể thu hồi bản PDF đã được người nhận tải xuống chỉ bằng cách làm link hết hạn. Need-to-know còn phải xét **đưa dữ liệu ra khỏi hệ thống có thật sự cần thiết không**.

## 12. Component bị chiếm: giới hạn blast radius

Giả định thư viện xử lý tệp đầu vào trong PDF Renderer có lỗi thực thi mã. Kẻ tấn công đã có quyền chạy mã trong **workload renderer**.

### 12.1. Thiết kế không phân khoang

```text
File độc hại
   ↓
Renderer bị chiếm quyền
   ↓
Shared service account + DB credential toàn quyền
   ↓
Đọc tất cả invoice, payment, identity và secret
   ↓
Kết nối tùy ý tới control plane / backup / log
   ↓
Ảnh hưởng gần toàn bộ SaaS
```

### 12.2. Thiết kế có need-to-know

| Ranh giới | Quyết định thiết kế | Thiệt hại được giới hạn |
| --- | --- | --- |
| **Task grant** | Renderer chỉ được đọc dữ liệu của job trong thời gian ngắn | Không tự liệt kê hoặc đọc mọi hóa đơn |
| **Workload identity** | Danh tính riêng, không dùng credential của Invoice API | Chiếm renderer không đồng nghĩa có quyền API |
| **Data boundary** | Data API/DB xác minh tenant/resource/action | Không chỉ tin tham số tự đặt trong renderer |
| **Network egress** | Chỉ cho gọi service cần, giới hạn control plane và đích ngoài | Giảm di chuyển ngang/chuyển dữ liệu |
| **Secret management** | Không mount signing key, DB admin credential, cloud root | Giảm năng lực mới sau khi RCE |
| **Runtime isolation** | Sandbox, filesystem/quyền tiến trình và quota phù hợp | Giảm tác động tới host/workload khác |
| **Audit** | Sự kiện quyền và tải dữ liệu lưu ngoài quyền xóa của renderer | Giữ khả năng phát hiện và điều tra |
| **Recovery** | Có thể dừng worker, thu hồi grant, thay image/credential | Giảm thời gian bị lạm dụng |

**Đánh đổi:** Renderer vẫn cần thấy bản rõ của **tài liệu đang render**, nên một RCE ở đúng thời điểm đó có thể làm lộ dữ liệu thuộc job. Compartmentalization nhằm **thu hẹp phạm vi**, không thể biến component đang xử lý dữ liệu nhạy cảm thành hoàn toàn miễn nhiễm.

### 12.3. Cơ chế cô lập độc lập hay chỉ là những lời hứa trong code?

Nếu renderer có key SQL toàn quyền nhưng code hiện tại chỉ gọi `findByIdAndTenant`, kẻ tấn công có quyền thực thi mã có thể tự gọi query khác. Ranh giới trong code không độc lập với tiến trình bị chiếm.

Nếu renderer chỉ có grant theo job và kho dữ liệu từ chối mọi tài nguyên khác, kẻ tấn công phải vượt qua một **điểm thực thi bên ngoài renderer**. Đây là khác biệt quan trọng giữa “quy ước lập trình” và ranh giới bảo mật thực tế.

## 13. Phân khoang theo thời gian và quyền điều khiển

Need-to-know có cả chiều **thời gian**:

- Một worker cần dữ liệu trong lúc xử lý, không cần giữ mãi sau khi job hoàn thành.
- Một integration cần credential khi gọi provider, không cần credential production trong build image.
- Một operator cần quyền điều tra sự cố trong khoảng được phê duyệt, không cần quyền admin thường trực.
- Một consumer event mới chỉ cần dữ liệu từ thời điểm onboarding hoặc phạm vi replay được phép, không mặc nhiên cần đọc toàn bộ dữ liệu lịch sử.

### 13.1. Quyền phát hành không được kiêm quyền cấp dữ liệu

Một pipeline có thể deploy Notification Service nhưng **không nên** có quyền tự cấp cho Notification DB role đọc bảng payment hoặc sửa ACL của broker để nhận topic nhạy cảm.

Những thay đổi quyền cần đi qua chính sách và phê duyệt phù hợp; việc deploy manifest mới không được mặc nhiên thay đổi danh tính workload, mount secret hoặc quyền đọc dữ liệu vượt baseline.

Kể cả khi quyền deploy và IAM tách biệt, việc deploy **mã tùy ý** vào service có quyền đọc dữ liệu có thể lạm dụng phạm vi quyền hợp lệ của chính service đó. Vì vậy, cần kiểm soát nguồn artifact, quyền runtime và mạng, không chỉ tên role deploy.

## 14. Đường tích hợp: đừng mở cả database cho một nhu cầu nhỏ

Giả sử một nhà cung cấp gửi SMS cần biết **số điện thoại và nội dung tin nhắn**. Họ không cần quyền query database khách hàng, lấy hóa đơn hay đọc audit.

Một luồng an toàn hơn:

1. Notification Service xác minh job và chính sách gửi.
2. Lấy đúng địa chỉ nhận và template được phép từ Data Service theo scope.
3. Gửi payload tối thiểu cho provider qua API có xác thực và TLS.
4. Nhận trạng thái gửi, lưu metadata cần thiết và hạn chế retention.
5. Không gửi session, password, private key hoặc dữ liệu thanh toán cho provider.

Nếu provider có rủi ro riêng hoặc quyền xử lý dữ liệu tại vùng địa lý khác, quyết định tích hợp cần cân nhắc hợp đồng, vùng dữ liệu, lưu giữ và chính sách nghiệp vụ tương ứng. Không nhầm “provider có HTTPS” với “provider cần nhận tất cả dữ liệu”.

## 15. Kiểm tra khả năng mở rộng phạm vi thông qua metadata

Một luồng tưởng ít thông tin vẫn có thể lộ:

- **Tenant ID** kết hợp với danh sách invoice ID có thể cho phép suy ra hoạt động kinh doanh.
- **Event timestamp và frequency** có thể tiết lộ nhịp độ giao dịch.
- **Object storage path** có thể chứa tên khách hàng hoặc dữ liệu cá nhân.
- **Search snippet** có thể bộc lộ nội dung mà người dùng không được phép xem.
- **Error message** có thể cho biết một hóa đơn hoặc tài khoản tồn tại.

Need-to-know phải đánh giá cả **metadata**, không chỉ trường `password` hoặc `paymentAccount`. Có thể dùng opaque ID, chỉ số tổng hợp, metadata rút gọn, phản hồi lỗi nhất quán và chính sách truy cập search/log.

Không nên mặc nhiên rằng đổi email thành hash nhanh đã đủ ẩn danh. Dữ liệu băm có thể bị suy đoán hoặc liên kết lại tùy ngữ cảnh. Khi cần số liệu thống kê, phải đánh giá mức độ tổng hợp và khả năng tái nhận diện theo use case.

## 16. Kiểm thử âm tính: chứng minh component không biết điều nó không cần

Một bài test “renderer tạo PDF thành công” chưa chứng minh renderer không thể đọc dữ liệu ngoài job. Cần thêm những bài test dùng **danh tính thật của component** tại các ranh giới cần bảo vệ.

| Tình huống | Thử nghiệm trong phạm vi được phép | Kết quả mong đợi |
| --- | --- | --- |
| Renderer cố đọc hóa đơn khác job | Dùng grant hợp lệ cho hóa đơn A để truy cập hóa đơn B | Data API từ chối |
| Renderer cố đọc tenant khác | Sử dụng cùng identity/grant với tenant B | Không trả dữ liệu |
| Notification muốn đọc payment | Dùng notification identity gọi Payment API/DB | Bị từ chối |
| Notification nhận event thừa | Đối chiếu event schema với allowlist đã duyệt | Không chứa dữ liệu thanh toán, secret hay trường thừa |
| Consumer lạ subscribe topic | Tạo consumer không có ACL trong môi trường test | Broker từ chối |
| Job bị hủy | Hủy job rồi yêu cầu grant mới hoặc dùng grant đã thu hồi | Không được cấp quyền/đọc thêm dữ liệu theo chính sách |
| Cache cross-tenant | Actor tenant B yêu cầu dữ liệu cache của tenant A | Không nhận response trái quyền |
| Analytics truy cập dữ liệu raw | Dùng analytics identity truy cập dataset chi tiết ngoài phạm vi | Bị từ chối |
| Search/metadata | User không có quyền tìm kiếm tài liệu private | Không lộ snippet, count hoặc thông tin tồn tại |
| Workload hỏi vault | Dùng renderer/notification identity list/get secret quản trị | Bị từ chối |
| Egress ngang | Workload gọi endpoint admin/internal ngoài allowlist | Network hoặc API từ chối |
| Audit | Ứng dụng cố xóa log về chính truy cập của mình | Không có quyền |
| Policy outage | Mô phỏng Data/Grant Policy Service lỗi | Không cấp mới dữ liệu nhạy cảm khi thiếu xác minh |
| Schema evolution | Thêm trường nhạy cảm vào entity nguồn | DTO/event không tự động thêm trường mới |

### 16.1. Kiểm thử service và repository độc lập

Ở **service test**, xác minh mapping DTO và policy chỉ trả trường được phép. Ở **repository integration test**, tạo ít nhất hai tenant và những actor khác quyền để xác nhận query/DB role không vượt phạm vi. Ở **end-to-end test**, đi qua API, event topic, worker, object store và cache thực tế.

Test policy chỉ thấy một hàm `canRead()` trả `false` chưa đủ: endpoint mới có thể **không gọi** hàm đó. Cần thử đường truy cập từ chính component không được phép.

### 16.2. Property-based và mutation test

Một bất biến đáng kiểm chứng:

> Với mọi job render chỉ được cấp quyền đọc hóa đơn A, mọi request đọc hóa đơn B khác A đều phải bị từ chối, kể cả khi B thuộc cùng tenant.

Để biết kiểm thử đủ nhạy, trong môi trường test có thể cố ý bỏ điều kiện `invoice_id` khỏi query hoặc thêm trường nhạy cảm vào entity để kiểm chứng test thất bại. Đây là cách phát hiện bộ test “xanh giả” chỉ dựa vào happy path.

## 17. Drift sau triển khai và common-mode compromise

Một kiến trúc ban đầu phân khoang tốt có thể suy giảm:

- Một secret chung được tạm cấp cho nhiều service rồi không thu hồi.
- IAM/RBAC hoặc broker ACL mới cho consumer đọc toàn bộ topic.
- NetworkPolicy bị mở rộng tới mọi namespace để khắc phục timeout.
- Data API được thêm endpoint `getAll` dùng cho nội bộ mà thiếu AuthZ.
- Schema event được mở rộng có trường nhạy cảm mà consumer cũ vẫn nhận.
- Một worker được gắn service account đặc quyền cao hơn vì lỗi deploy.
- Dữ liệu production được sao chép sang test, analytics hoặc debug storage không đủ bảo vệ.

### 17.1. Đối chiếu ba trạng thái

| Trạng thái | Nội dung cần đối chiếu |
| --- | --- |
| **Security baseline** | Component không được đọc những gì; bất biến scope, network và quyền điều khiển |
| **Desired state** | IAM, broker ACL, manifest, API schema, secret mount và policy đã được phê duyệt |
| **Actual state** | Credential đang sống, workload đang chạy, truy cập thực tế, dữ liệu trong event/cache/log và các quyền còn hiệu lực |

Một dòng cấu hình trong Git không bảo đảm trạng thái thực tế giống nó. Hãy kiểm tra cuối pipeline và sau deploy; phát hiện quyền tạm tồn tại quá lâu, topic mới thiếu ACL và consumer nhận trường ngoài hợp đồng đã duyệt.

### 17.2. Những phụ thuộc chung cần đánh giá

Nhiều component có thể tách repository nhưng vẫn dùng chung:

- Một identity provider hoặc service account có quyền cấp tất cả credential.
- Một admin token sửa cả IAM, broker ACL, database grants và audit.
- Một KMS key dùng giải mã dữ liệu mọi tenant và mọi service.
- Một CI pipeline có quyền deploy mã tùy ý vào tất cả workload.
- Một log/backup account có thể xóa toàn bộ bằng chứng và dữ liệu phục hồi.

Đó là những **điểm xâm phạm chung**. Compartmentalization không chỉ phân chia dữ liệu theo sơ đồ; còn phải giới hạn quyền của những hệ thống **có thể thay đổi ranh giới**.

## 18. Đánh đổi kiến trúc

| Phương án | Lợi ích | Chi phí hoặc rủi ro còn lại |
| --- | --- | --- |
| DTO tối thiểu theo consumer | Ít dữ liệu lan sang component khác | Cần quản lý schema và thay đổi chức năng |
| Grant ngắn hạn theo job | Giảm thời gian và phạm vi sử dụng dữ liệu | Thêm phát hành/xác minh/thu hồi grant |
| Data owner API | Policy tập trung ở nơi sở hữu dữ liệu, dễ audit | Dependency/latency và tải dịch vụ nguồn |
| DB role/schema riêng | Giảm lộ dữ liệu do credential bị chiếm | Vận hành role/grant/migration phức tạp |
| RLS hoặc phân vùng dữ liệu | Hạn chế truy vấn trái tenant khi cấu hình đúng | Bypass role, context và chi phí vận hành cần đánh giá |
| Topic/ACL riêng theo loại dữ liệu | Giới hạn consumer và replay phạm vi rộng | Tăng số topic, quản lý quyền và schema |
| Dữ liệu tổng hợp cho analytics | Giảm lượng dữ liệu thô | Khả năng phân tích chi tiết có thể giảm |
| Tách control plane/runtime | Workload không tự tăng quyền | Cần quy trình phê duyệt và khôi phục |
| Giới hạn network egress | Giảm di chuyển ngang và exfiltration | Cần kiểm kê phụ thuộc, tránh chặn luồng hợp lệ |

**Không phải càng chia nhỏ càng an toàn.** Việc phân khoang tạo thêm API, identity, dependency và điểm sai cấu hình. Mỗi ranh giới cần có mô hình đe dọa, người chịu trách nhiệm và kiểm thử chứng minh giá trị. Nếu hai service vẫn dùng chung mọi quyền, tách deploy của chúng có thể làm tăng vận hành mà không giảm blast radius.

## 19. Tình huống thực hành: thiết kế lại nền tảng hóa đơn

### 19.1. Hiện trạng

```text
Internet -> API Gateway -> Invoice API -> Shared PostgreSQL
                                      -> Notification Service
                                      -> PDF Renderer
                                      -> Analytics Service

Tài khoản DB:
  app_shared có quyền đọc/ghi mọi bảng của mọi tenant.

Sự kiện:
  invoice.updated chứa toàn bộ InvoiceRecord
  (bao gồm địa chỉ, payment details, ghi chú nội bộ).
  Mọi consumer dùng cùng broker credential.

Secret:
  Một MASTER_SECRET nằm trong tất cả container.

Job:
  Queue payload chứa tenantId, invoiceId, userId.
  Worker tin các trường đó và gọi DB bằng app_shared.

Logging:
  Mỗi service ghi toàn bộ payload event khi debug.

Deployment:
  CI có thể sửa service account, IAM và ACL broker.
```

### 19.2. Yêu cầu

1. Chỉ ra ít nhất **sáu đường** dữ liệu hoặc quyền vượt ranh giới need-to-know.
2. Vẽ lại khoang **Invoice**, **Notification**, **PDF**, **Analytics**, **Identity/Secrets** và **Operations**; nêu ai được truy cập nguồn nào.
3. Định nghĩa payload `InvoiceIssued` tối thiểu và DTO riêng cho PDF Renderer. Giải thích vì sao chúng không nên chứa dữ liệu giống nhau.
4. Đề xuất cơ chế cấp grant theo job và kiểm tra ở Data Service; nêu cách từ chối request khác tenant hoặc khác invoice.
5. Thiết kế DB role/API policy và broker ACL; đánh giá quyền gián tiếp qua deployment.
6. Viết tối thiểu **năm kiểm thử âm tính** và một kiểm thử dương tính chứng minh nghiệp vụ vẫn hoạt động.
7. Nêu hai rủi ro còn lại sau thiết kế và cách giám sát, thu hồi hoặc phục hồi.

### 19.3. Hướng giải tham khảo

**Đường vượt phạm vi:** Notification đọc payment data do dùng chung DB; Renderer đọc mọi tenant bằng credential rộng; event gửi toàn bộ entity cho consumer không cần; broker credential dùng chung cho mọi topic; MASTER_SECRET có trong worker xử lý đầu vào không đáng tin; log giữ full payload; CI có thể mở quyền của mọi component; queue tin `tenantId` do consumer có thể tự sửa.

**Thiết kế thay thế:** Invoice Service là chủ dữ liệu, áp dụng AuthZ ở ranh giới truy cập; Notification nhận thông tin nhận thông báo tối thiểu hoặc job ID; PDF Renderer dùng grant theo invoice/job để xin đúng DTO; Analytics nhận aggregate hoặc dataset được phê duyệt; secret và role riêng theo workload; broker ACL, egress và quyền deploy được thu hẹp.

**Kiểm thử âm tính:** Notification đọc payment table phải bị từ chối; Renderer dùng grant cho A đọc B bị từ chối; consumer mới không subscribe được topic nhạy cảm; worker không lấy được MASTER_SECRET; log không chứa payment field; job bị hủy không được phát grant mới; CI không tự thêm IAM role đọc dữ liệu.

**Kiểm thử dương tính:** một hóa đơn hợp lệ được phát hành, notification được gửi và renderer tạo bản PDF đúng job, trong khi analytics vẫn có số liệu đã phê duyệt.

**Rủi ro còn lại:** Renderer đã được cấp grant có thể làm lộ dữ liệu của job khi bị chiếm; cần sandbox, giới hạn thời gian, mạng và giám sát. Service phát grant hoặc tài khoản quản trị hạ tầng có thể là điểm tập trung quyền; cần phân tách trách nhiệm, audit và bảo vệ độc lập.

## 20. Architecture Decision Record (ADR) mẫu

```text
ADR-052: Need-to-know giữa các component của Invoice Platform

Bối cảnh:
- SaaS nhiều tenant có Invoice API, Notification, PDF và Analytics.
- Dùng chung DB role, broker credential và MASTER_SECRET tạo rủi ro
  một component bị chiếm có thể đọc dữ liệu ngoài nhiệm vụ.

Quyết định:
- Invoice Service sở hữu dữ liệu hóa đơn và thực thi AuthZ theo tài nguyên.
- Consumer nhận event/DTO tối thiểu theo mục đích và ACL của topic.
- Renderer dùng workload identity và grant ngắn hạn theo job/invoice.
- Không cho renderer/notification truy cập DB toàn cục.
- Quyền DB, broker, secret và network tách theo service, môi trường.
- Không đưa dữ liệu nhạy cảm không cần thiết vào logs, metrics, DLQ.
- CI/deploy identity không tự cấp IAM, sửa ACL hoặc mount secret rộng.
- Kiểm tra trạng thái thực tế và phát hiện drift sau deployment.

Phương án không chọn:
- Tất cả component tiếp tục dùng chung toàn bộ DB/secret cho đơn giản.

Đánh đổi:
- Tăng số hợp đồng dữ liệu, policy và kiểm thử tích hợp.
- Phải thiết kế cache, retry và hành vi khi Data Service không khả dụng.

Kiểm thử chấp nhận:
- Component không đọc được dữ liệu hoặc secret ngoài mục đích.
- Grant sai tenant, sai invoice, hết hạn và bị thu hồi đều bị từ chối.
- Event/schema không tự lộ trường nhạy cảm khi nguồn mở rộng model.
- Consumer không được subscribe topic ngoài quyền.
- Nghiệp vụ tạo PDF, gửi thông báo và thống kê vẫn chạy đúng.

Rủi ro còn lại:
- Renderer bị chiếm có thể đọc dữ liệu job đang được cấp.
- Grant Service và control plane vẫn là điểm nhạy cảm cần bảo vệ.
```

## 21. Checklist review thiết kế trước triển khai

- [ ] Đã phân loại dữ liệu và định nghĩa khoang bảo mật theo chức năng/tài sản.
- [ ] Mỗi component chỉ được biết những trường thật sự cần cho nhiệm vụ.
- [ ] Mọi đường component-to-component có danh tính, action, resource và audience được xác minh.
- [ ] Event/DTO sử dụng allowlist và không trả nguyên entity chứa trường nhạy cảm.
- [ ] Queue payload không được dùng như bằng chứng quyền tự thân.
- [ ] Broker ACL giới hạn topic/subscription/replay và quyền của DLQ.
- [ ] Database role hoặc Data API không cho consumer đọc mọi bảng vì thuận tiện.
- [ ] Tầng service và repository cưỡng chế tenant/resource scope khi truy vấn.
- [ ] Quyền giữa user cùng tenant và grant chia sẻ chéo tenant được kiểm tra theo chính sách.
- [ ] Credential/secret tách theo service, môi trường và mục đích; không dùng chung master key không cần thiết.
- [ ] Grant theo job có TTL, trạng thái thu hồi và giới hạn phạm vi ở điểm nhận.
- [ ] Cache, CDN, search, file tạm và signed URL không làm rò dữ liệu ngoài actor/tenant.
- [ ] Logs, metrics, tracing và audit chỉ thu dữ liệu cần cho mục đích, không chứa raw secret.
- [ ] Network ingress/egress giới hạn đường liên lạc của từng component.
- [ ] Runtime identity không được tự đổi IAM/role, broker ACL, secret mount hoặc policy của mình.
- [ ] Cơ chế xử lý lỗi của Data Service/Policy Service không biến thiếu kiểm tra thành quyền mới.
- [ ] Có kiểm thử âm tính thật cho cross-tenant, cross-job, broker, secret và workload.
- [ ] Có kịch bản thành phần bị chiếm và bằng chứng blast radius được giới hạn.
- [ ] Theo dõi drift ở IAM, DB grants, event schema, network và cấu hình deploy.
- [ ] Đã ghi đánh đổi, phụ thuộc chung và rủi ro còn lại trong ADR.

## 22. Câu hỏi tự đánh giá

1. Need-to-know khác least privilege như thế nào? Chúng hỗ trợ nhau ra sao?
2. Một component có kết nối TLS và token hợp lệ có mặc nhiên được nhận toàn bộ entity không?
3. Vì sao tách nhiều microservice nhưng vẫn dùng chung DB admin account chưa bảo đảm compartmentalization?
4. DTO allowlist có ích gì? Vì sao DTO không thay thế quyền truy cập ở nguồn dữ liệu?
5. Event bus có thể làm lộ dữ liệu qua topic, DLQ hoặc replay bằng những cách nào?
6. Vì sao payload queue có `tenantId` và `userId` chưa chứng minh job được ủy quyền?
7. RLS có bảo vệ được mọi trường hợp tiến trình service đã bị chiếm không? Cần xem thêm yếu tố nào?
8. Khi Analytics chỉ cần số liệu tổng hợp, vì sao không nên cho quyền đọc mọi hóa đơn raw?
9. Những rủi ro nào còn tồn tại khi Renderer bị chiếm đúng lúc đang có grant đọc một hóa đơn?
10. Vì sao dữ liệu trong logs/metrics/search snippet cũng phải tuân thủ need-to-know?
11. Nếu một CI token có thể gắn secret và mở IAM cho mọi workload, ranh giới phân khoang nào đã suy yếu?
12. Bạn sẽ kiểm thử thế nào để chứng minh Notification không thể đọc dữ liệu thanh toán của tenant bất kỳ?

**Ghi nhớ:** **Need-to-know giữa các component là bảo đảm mỗi thành phần chỉ nhận, truy cập và giữ những thông tin phục vụ đúng nhiệm vụ của nó.** Phân khoang phải đi xa hơn sơ đồ microservice: giới hạn dữ liệu trong API/event, quyền tại data boundary, secret và danh tính workload, lưu trữ/quan sát, thời gian và control plane. Khi kết hợp đặc quyền tối thiểu, kiểm tra mọi lần truy cập, mặc định an toàn và kiểm thử một thành phần bị chiếm, hệ thống có thể giảm đáng kể phạm vi ảnh hưởng ngay cả khi một lớp bảo vệ thất bại.
