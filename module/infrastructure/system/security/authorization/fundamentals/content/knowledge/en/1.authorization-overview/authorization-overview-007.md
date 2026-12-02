# Resource cần bảo vệ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **resource (tài nguyên)** trong authorization và phân biệt tài nguyên với URL, bản ghi cơ sở dữ liệu hoặc vai trò người dùng.
2. Liệt kê tài nguyên cần bảo vệ trong một hệ thống, kể cả dữ liệu dẫn xuất, tệp đính kèm, trường nhạy cảm và thao tác trên tập hợp.
3. Xác định ranh giới sở hữu, tổ chức/tenant, quan hệ cha–con và độ chi tiết cần kiểm soát cho từng tài nguyên.
4. Mô tả cách server dùng **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)** để quyết định cấp quyền.
5. Nhận diện và kiểm thử lỗi truy cập chéo đối tượng, chéo tenant, lộ dữ liệu qua danh sách, xuất dữ liệu và API liên quan.

## 1. Resource là gì trong authorization?

**Resource** là đối tượng, tập hợp đối tượng, dữ liệu hoặc năng lực mà hệ thống phải kiểm soát quyền truy cập. Resource trả lời câu hỏi: **“Chủ thể đang muốn tác động lên cái gì?”** Một yêu cầu được cấp quyền khi chính sách cho phép chủ thể thực hiện **hành động cụ thể** lên **resource cụ thể**, trong **ngữ cảnh cụ thể**.

Ví dụ trong ứng dụng quản lý tài liệu nhiều doanh nghiệp (multi-tenant):

- **Subject:** nhân viên Minh đã đăng nhập và là thành viên của tenant `T-A`.
- **Action:** `document.read`.
- **Resource:** tài liệu `doc-481` thuộc dự án `project-12`, tenant `T-A`.
- **Context:** phiên đăng nhập hợp lệ, tư cách thành viên còn hiệu lực, tài liệu chưa bị khóa bởi quy trình nghiệp vụ.

Minh đã **xác thực** thành công chỉ chứng tỏ hệ thống biết Minh là ai. Điều đó chưa chứng minh Minh được đọc `doc-481`. **Authorization** phải kiểm tra quan hệ giữa Minh, quyền đọc, tài liệu đích và ngữ cảnh. Đây là nền tảng xuyên suốt khi học RBAC (theo vai trò), ABAC (theo thuộc tính), quyền ở cấp đối tượng và tenant, kiểm toán và kiểm thử truy cập.

### Resource khác gì URL, ID và quyền?

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Resource** | Thứ được bảo vệ; có thể là một đối tượng, trường dữ liệu, tập hợp hoặc thao tác nghiệp vụ | Tài liệu `doc-481` và tệp đính kèm của nó |
| **Resource ID** | Khóa định danh để hệ thống tìm đối tượng | `doc-481` hoặc UUID |
| **URL/API route** | Đường tiếp cận tài nguyên; nhiều route có thể trỏ đến cùng một tài nguyên | `GET /documents/doc-481`, `GET /projects/12/documents/481` |
| **Action/permission** | Việc chủ thể muốn làm với tài nguyên | `document.read`, `document.update`, `document.share` |
| **Subject** | Người dùng, dịch vụ hoặc tiến trình thực hiện yêu cầu | `user-7`, service account đồng bộ |
| **Context** | Điều kiện tại thời điểm xét quyền | Tenant đang hoạt động, thời điểm, trạng thái bản ghi |

Một URL **không tự động** tương ứng đúng một resource: `GET /invoices` đụng tới **tập hóa đơn**, trong khi `GET /invoices/42` đụng tới **hóa đơn số 42**. Ngược lại, một tài liệu có thể xuất hiện qua API xem chi tiết, API tải tệp, API tìm kiếm và job xuất dữ liệu. Mọi đường tiếp cận đều phải giữ cùng ranh giới cấp quyền.

**Không nên coi ID khó đoán là quyền truy cập.** UUID, slug dài, link chia sẻ hoặc khóa tệp chỉ là dữ liệu định vị, trừ khi hệ thống thiết kế rõ một capability token có phạm vi, thời hạn và cơ chế xác minh riêng. Người dùng biết ID của tài liệu chưa có nghĩa là họ được xem tài liệu đó.

## 2. Những loại resource thường bị bỏ sót

Phần dễ thấy nhất của ứng dụng là các bản ghi chính như người dùng, dự án, đơn hàng. Tuy nhiên ranh giới cần bảo vệ còn rộng hơn.

| Resource cần bảo vệ | Hành động cần xét quyền | Rủi ro nếu chỉ kiểm tra đăng nhập |
| --- | --- | --- |
| Đối tượng riêng lẻ: tài liệu, hóa đơn, ticket | Đọc, sửa, xóa, duyệt, chuyển trạng thái | Truy cập bản ghi của người khác qua ID (IDOR/BOLA) |
| Tập hợp: danh sách hóa đơn, kết quả tìm kiếm | Liệt kê, lọc, đếm, tổng hợp | Dữ liệu tenant khác xuất hiện trong danh sách hoặc số liệu tổng |
| Quan hệ: thành viên dự án, người được chia sẻ | Thêm, loại, thay vai trò, cấp chia sẻ | Tự cấp quyền hoặc lôi người ngoài tenant vào dự án |
| Trường nhạy cảm: lương, thông tin thanh toán, token | Đọc trường, sửa trường, xuất trường | API trả về cả đối tượng dù chỉ một số trường được phép xem |
| Tệp và bản sao: ảnh, hợp đồng PDF, thumbnail, backup | Tải lên, đọc, tải xuống, xóa | URL tệp hoặc đường dẫn storage đi vòng qua API chính |
| Tài nguyên dẫn xuất: báo cáo, bản xuất CSV, bản xem trước | Tạo, lấy kết quả, tải xuống | Job/đường tải cho phép lấy dữ liệu vượt quyền ở yêu cầu gốc |
| Tác vụ nền và trạng thái: export job, import job | Tạo, xem trạng thái, hủy, nhận kết quả | Đọc kết quả job của người khác khi biết `jobId` |
| Chức năng đặc quyền: khóa tài khoản, phê duyệt, hoàn tiền | Thực thi thao tác | Một endpoint “chỉ admin” thiếu kiểm tra phạm vi đối tượng |

Ngoài dữ liệu có tính bền vững, hệ thống còn phải bảo vệ **khả năng thực hiện hành động**. Ví dụ `payment.refund` phải xét trên giao dịch cụ thể, số tiền, trạng thái và phạm vi xử lý, dù hành động này không tạo ra một resource mới được hiển thị cho người dùng.

### Tài nguyên cha, con và sự phụ thuộc

Giả sử mô hình nghiệp vụ:

~~~text
Tenant T-A
└── Project P-12
    ├── Document D-481
    │   └── Attachment F-9
    └── Export Job J-4
Tenant T-B
└── Project P-87
    └── Document D-900
~~~

Một request `GET /tenants/T-A/projects/P-12/documents/D-481/attachments/F-9` cần kiểm tra **các quan hệ thực tế trên server**, không chỉ việc các ID xuất hiện cạnh nhau trên đường dẫn:

1. Người yêu cầu có tư cách thành viên hợp lệ tại `T-A` không?
2. `P-12` có thực sự thuộc `T-A` không?
3. `D-481` có thực sự thuộc `P-12` không?
4. `F-9` có thực sự thuộc `D-481` không?
5. Chủ thể được phép **tải tệp** (khác với quyền chỉ xem metadata) không?

Nếu client đổi riêng `F-9` thành ID tệp của tenant `T-B` mà server vẫn trả nội dung, hệ thống đã mắc lỗi kiểm soát quyền ở cấp đối tượng. **Quyền trên tài nguyên cha không nên được suy rộng sang mọi tài nguyên con khi nghiệp vụ có ngoại lệ.** Chẳng hạn người được xem dự án có thể không được xem hợp đồng lương trong dự án đó.

## 3. Xác định ranh giới cấp quyền và độ chi tiết

Trước khi viết policy, hãy lập “bản đồ resource” cho từng luồng nghiệp vụ. Với mỗi resource, tối thiểu cần trả lời:

| Câu hỏi thiết kế | Thông tin cần xác định |
| --- | --- |
| Resource thực sự là gì? | `document`, `document.attachment`, `invoice`, `export_job`, tập kết quả truy vấn... |
| Định danh chuẩn ở đâu? | ID server tra từ DB; ID cha và tenant liên kết qua dữ liệu tin cậy |
| Ai sở hữu hoặc quản lý? | `owner_id`, thành viên được chia sẻ, quản trị dự án, quản trị tenant |
| Resource thuộc phạm vi nào? | Tenant, tổ chức, workspace, dự án, nhóm; có được xuyên phạm vi không? |
| Những hành động nào tách biệt? | `read`, `create`, `update`, `delete`, `approve`, `share`, `download` |
| Trường/trạng thái nào đổi quyền? | `classification`, `status`, cờ khóa, người phê duyệt |
| Resource xuất hiện qua kênh nào? | REST, GraphQL, tìm kiếm, export, WebSocket, job nền, object storage |
| Dấu vết cần lưu? | Ai làm gì với resource nào, thuộc tenant nào, policy nào quyết định |

Độ chi tiết nên bám theo nghiệp vụ. **RBAC ở cấp route** (ví dụ chỉ người có role `editor` mới gọi `PATCH /documents/:id`) có thể cần thiết nhưng **chưa đủ**: hai editor trong cùng tenant có thể chỉ được sửa tài liệu do mình sở hữu. Đây là lúc quyết định phải xét thêm `owner_id`, quan hệ chia sẻ hoặc trạng thái tài liệu (ABAC/quyền cấp đối tượng).

Ví dụ phân biệt:

| Phạm vi quyết định | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Cấp chức năng | Role `editor` được phép yêu cầu sửa tài liệu | Chặn loại hành động không thuộc chức năng |
| Cấp tenant | Người dùng phải là thành viên hoạt động của tenant chứa tài liệu | Chặn truy cập chéo doanh nghiệp |
| Cấp đối tượng | Editor chỉ sửa tài liệu mình sở hữu hoặc được giao | Chặn truy cập ngang hàng |
| Cấp trường | Chỉ bộ phận tài chính được xem `bank_account` | Chặn lộ dữ liệu nhạy cảm khi đọc cùng resource |
| Cấp trạng thái/ngữ cảnh | Tài liệu đã duyệt không được sửa, trừ quy trình mở khóa | Bảo vệ quy tắc nghiệp vụ |

**Không phải mọi quyền đều thừa kế.** Việc được đọc `project` không đương nhiên cho phép `document.delete`, `attachment.download` hoặc `membership.grant`. Cần đặt quy tắc thừa kế minh bạch và định nghĩa các ngoại lệ ở đúng cấp.

## 4. Chỉ tin resource được resolve từ dữ liệu phía server

Client có thể gửi `documentId`, `tenantId`, `ownerId`, `projectId`, nhưng các giá trị này là **đầu vào chưa đáng tin**. Server phải dùng danh tính đã xác thực và dữ liệu lưu trữ để xác định resource và quan hệ chính xác.

Ví dụ một yêu cầu:

~~~http
GET /api/tenants/T-A/documents/D-481
Authorization: Bearer <access-token>
~~~

Không thể cho phép chỉ vì token hợp lệ hoặc URL chứa `T-A`. Phải xác minh chủ thể là thành viên hợp lệ của tenant **chứa chính `D-481`** và có quyền `document.read` theo chính sách. Tenant do client chọn chỉ là tham số yêu cầu, không phải chứng cứ về quyền.

### Mẫu kiểm tra ở server

Ví dụ TypeScript minh họa một policy tối giản: thành viên tenant còn hoạt động được **đọc** tài liệu thường; chỉ `editor` là chủ tài liệu mới được **sửa**.

~~~ts
type Subject = { userId: string };
type Membership = {
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};
type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
};

function canReadDocument(
  subject: Subject,
  membership: Membership | null,
  document: Document
): boolean {
  return membership !== null
    && membership.status === "active"
    && membership.tenantId === document.tenantId
    && (document.classification === "normal"
      || document.ownerId === subject.userId);
}

function canUpdateDocument(
  subject: Subject,
  membership: Membership | null,
  document: Document
): boolean {
  return membership !== null
    && membership.status === "active"
    && membership.tenantId === document.tenantId
    && membership.role === "editor"
    && document.ownerId === subject.userId
    && document.status === "draft";
}

async function getDocument(request: Request, documentId: string) {
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  // Đọc tư cách thành viên từ server, theo tenant thực của document.
  const membership = await repository.findMembership(
    subject.userId,
    document.tenantId
  );
  if (!canReadDocument(subject, membership, document)) return notFound();

  // Chỉ trả về các trường đã được phép hiển thị.
  return ok(toAuthorizedDocumentView(document, subject, membership));
}
~~~

`requireAuthenticatedSubject`, `repository` và các hàm trả response ở đây là thành phần **minh họa**, không phải thư viện có sẵn. Chính sách thật phải được điều chỉnh theo nghiệp vụ: chẳng hạn `admin` có quyền đọc tài liệu restricted hay không, quyền chia sẻ có tồn tại hay không, và quyền sửa của người không sở hữu được xác định thế nào.

Điểm then chốt trong ví dụ là membership được tra theo `document.tenantId` **lấy từ bản ghi thật**. Server tuyệt đối không nhận một `ownerId` do client gửi rồi tin đó là chủ tài liệu.

### Kiểm soát ở truy vấn dữ liệu

Với danh sách, lọc phạm vi phải được áp dụng **trước** phân trang, đếm hoặc tổng hợp:

~~~sql
SELECT d.id, d.title, d.project_id
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
WHERE m.user_id = :authenticated_user_id
  AND m.status = 'active'
  AND d.tenant_id = :authorized_tenant_id
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

Truy vấn này chỉ minh họa lớp lọc **theo tenant**. Hệ thống vẫn phải bổ sung điều kiện theo role, chia sẻ, phân loại hoặc policy cấp đối tượng nếu có. Tránh lấy toàn bộ dữ liệu rồi lọc phía trình duyệt hoặc sau khi đã tính tổng và phân trang: kết quả có thể lộ số lượng, bản ghi hoặc bị phân trang sai.

Với lệnh cập nhật, ràng buộc đối tượng ngay trong thao tác ghi giúp giảm nguy cơ dữ liệu thay đổi giữa lúc kiểm tra và lúc thực thi:

~~~sql
UPDATE documents
SET status = 'approved'
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND owner_id = :authenticated_user_id
  AND status = 'draft'
RETURNING id;
~~~

Đây chỉ là ví dụ khi **nghiệp vụ cho phép chủ sở hữu duyệt tài liệu**. Nếu phê duyệt phải do người khác thực hiện, policy và điều kiện SQL cần phản ánh quy tắc đó. Khi một quyết định liên quan nhiều bản ghi hoặc nhiều bước, nên giữ việc kiểm tra và thay đổi trong cùng transaction hoặc áp dụng cơ chế đồng bộ tương ứng để tránh lỗi *time-of-check/time-of-use* (TOCTOU).

## 5. Các đường đi thường làm rò rỉ resource

### 5.1. Truy cập ngang đối tượng và chéo tenant

Người dùng của tenant `T-A` thử đổi ID tài liệu từ `D-481` thành `D-900` thuộc `T-B`. Nếu server chỉ xác minh “đã đăng nhập” hoặc “có role editor” rồi trả `D-900`, đây là lỗi **Broken Object Level Authorization (BOLA)**, thường được biểu hiện qua **Insecure Direct Object Reference (IDOR)**. Việc dùng UUID khó đoán chỉ làm giảm khả năng dò ID, không sửa được lỗi quyết định quyền.

Lỗi tương tự xảy ra ngay **trong cùng tenant** khi policy chỉ cho chủ tài liệu sửa nhưng editor A thay ID sang tài liệu của editor B và vẫn sửa được.

### 5.2. Danh sách, thống kê và bộ lọc

API `GET /documents?tenantId=T-B` không được tin tenant do người gọi chọn. Cần lọc theo các tenant mà chủ thể có quyền, cùng điều kiện trên từng resource. API đếm, dashboard và autocomplete cũng là bề mặt đọc dữ liệu: trả về `count=87` tài liệu bí mật vẫn có thể làm lộ thông tin ngay cả khi không trả chi tiết.

Kiểm tra thêm **tìm kiếm**, **sort/filter**, **cursor phân trang**, **GraphQL resolver** và **endpoint bulk**. Với bulk update, server cần xác minh từng đối tượng hoặc thực hiện một truy vấn ràng buộc toàn bộ phạm vi được phép, rồi quy định rõ xử lý khi một phần đối tượng không có quyền.

### 5.3. Tệp đính kèm, liên kết tải và CDN

API đọc tài liệu có thể đã kiểm tra quyền, nhưng URL trực tiếp đến object storage lại công khai. Khi cấp signed URL, server phải xác minh quyền **download** đối với tệp thật, kiểm tra tệp thuộc tài liệu/tenant nào, giới hạn thời hạn và phạm vi URL. Không ký một `storageKey` tùy ý do client gửi. Quyền truy cập ở CDN, cache và bản thumbnail cũng cần phù hợp với resource gốc.

### 5.4. Export, job nền và thông báo bất đồng bộ

Xét cả hai thời điểm: **tạo** báo cáo và **tải** kết quả. Chủ thể tạo job `J-4` chưa có nghĩa người khác biết `J-4` được tải kết quả. Worker chạy bằng service account có quyền dữ liệu rộng phải mang theo hoặc tái dựng **phạm vi được phép** của người yêu cầu; tránh xuất toàn bộ dữ liệu tenant chỉ vì worker có quyền kỹ thuật. Khi quyền bị thu hồi, thiết kế phải quy định rõ quyền tải kết quả cũ còn hiệu lực hay không.

Các luồng WebSocket/subscription, event, webhook và notification cũng có thể chứa dữ liệu của resource; quyền đăng ký kênh và nội dung được phát cần kiểm tra theo phạm vi được phép.

### 5.5. Metadata, lỗi và cache

Response HTTP có thể vô tình xác nhận “tài liệu `D-900` tồn tại” qua thông báo lỗi khác nhau. Tùy yêu cầu sản phẩm, server có thể trả **404** cho đối tượng không tồn tại hoặc người gọi không được biết sự tồn tại của nó, và **403** khi người gọi biết tài nguyên nhưng bị từ chối. Chọn quy ước nhất quán, tránh đưa tên/owner/tenant nhạy cảm vào lỗi.

Cache cũng cần khóa theo phạm vi phù hợp (ví dụ resource, tenant, người dùng, quyền hoặc phiên bản policy) và được vô hiệu hóa khi quyền thay đổi. Một response đã kiểm tra quyền của A không được tái sử dụng cho B chỉ vì cùng URL.

## 6. Quy trình xác định và thực thi quyền cho resource

~~~mermaid
flowchart TD
    A["Yêu cầu: subject + action + resourceId"] --> B["Xác thực chủ thể"]
    B --> C["Resolve resource thật từ server"]
    C --> D["Nạp tenant, owner, quan hệ, trạng thái"]
    D --> E["Đánh giá policy với subject/action/context"]
    E --> F{"Được phép?"}
    F -->|Không| G["Từ chối, không lộ dữ liệu"]
    F -->|Có| H["Thao tác trong đúng phạm vi"]
    H --> I["Giới hạn trường/kết quả & ghi audit"]
    G --> J["Ghi audit kết quả từ chối phù hợp"]
~~~

Khi triển khai, có thể gom việc đánh giá policy trong một hàm dùng chung hoặc policy engine, nhưng **điểm thực thi** vẫn phải nằm ở server trên mọi đường truy cập. Middleware kiểm tra role toàn cục chỉ giải quyết một lớp; handler, service hoặc tầng dữ liệu còn phải ràng buộc resource thật.

Các nguyên tắc thiết kế:

1. **Deny by default:** không tìm thấy policy cho một cặp subject–action–resource thì từ chối.
2. **Ràng buộc theo dữ liệu chuẩn:** tra owner, tenant, quan hệ cha–con từ dữ liệu đáng tin cậy; không lấy lời khai của client làm bằng chứng quyền.
3. **Tối thiểu quyền:** định nghĩa riêng `read`, `download`, `share`, `approve`, `delete` khi rủi ro khác nhau.
4. **Áp dụng trước truy cập hoặc ghi:** policy cần được thực thi trước khi tiết lộ nội dung và gắn vào truy vấn cập nhật để giảm race condition.
5. **Không bỏ qua đường phụ:** áp dụng cùng ranh giới cho list, search, export, job, tệp, cache và sự kiện.
6. **Audit có ích:** ghi chủ thể, hành động, loại/ID resource, tenant, thời điểm, kết quả allow/deny, lý do/mã policy ở mức phù hợp; hạn chế ghi nội dung nhạy cảm hoặc token vào log.

### Phân biệt policy với việc gán nhãn dữ liệu

Lưu `owner_id`, `tenant_id`, `classification` hoặc `role` trong database **chưa phải** là kiểm soát quyền. Các thuộc tính này chỉ trở thành ranh giới bảo vệ khi có policy đúng và **mọi truy cập** đều được thực thi qua policy đó. Một bảng có cột `tenant_id` nhưng truy vấn bỏ điều kiện tenant vẫn có thể làm rò rỉ toàn bộ dữ liệu.

## 7. Bài tập tình huống và kiểm thử

Giả sử sản phẩm có chính sách:

- Mọi **thành viên active** của tenant được đọc tài liệu `normal` trong tenant đó.
- Tài liệu `restricted` chỉ được chủ tài liệu đọc.
- Chỉ **editor active** được sửa **tài liệu do chính mình sở hữu**, và chỉ khi tài liệu ở trạng thái `draft`.
- Không ai được truy cập tài liệu tenant khác nếu không có tư cách thành viên hợp lệ tại tenant chứa tài liệu.

Dữ liệu ví dụ:

| Đối tượng | Tenant | Chủ sở hữu | Phân loại | Trạng thái |
| --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | `normal` | `draft` |
| `D-2` | `T-A` | Lan | `restricted` | `draft` |
| `D-3` | `T-B` | Hoa | `normal` | `draft` |
| `D-4` | `T-A` | Minh | `normal` | `approved` |

Minh có role `editor` tại `T-A`; Lan có role `viewer` tại `T-A`; Hoa có role `editor` tại `T-B`. Cả ba membership đều `active`.

| Yêu cầu | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| Minh đọc `D-1` | Cho phép | Cùng tenant, tài liệu normal |
| Minh đọc `D-2` | Từ chối | Restricted, không phải chủ |
| Lan đọc `D-1` | Cho phép | Viewer active trong cùng tenant, tài liệu normal |
| Minh sửa `D-1` | Cho phép | Editor, chủ sở hữu, draft |
| Minh sửa `D-2` | Từ chối | Không phải chủ |
| Lan sửa `D-2` | Từ chối | Viewer không có quyền sửa dù là chủ |
| Minh sửa `D-4` | Từ chối | Tài liệu đã approved |
| Hoa đọc `D-1` | Từ chối | Không có membership tại `T-A` |

**Bài tập thực hành:** Thiết kế `GET /documents`, `GET /documents/:id`, `PATCH /documents/:id` và `GET /documents/:id/attachments/:fileId` theo chính sách trên. Cần nêu rõ:

1. Với endpoint danh sách, lọc resource theo tenant, classification và membership ở đâu để không lộ bản ghi, tổng số và dữ liệu phân trang?
2. Nếu người dùng thay `fileId` bằng tệp thuộc tài liệu khác, server phải xác minh những quan hệ nào?
3. Nếu đổi membership của Minh thành `suspended` trong lúc phiên đăng nhập còn hạn, kết quả các request sẽ thay đổi ra sao?
4. Nếu có API xuất CSV, quyền tạo job và tải tệp kết quả cần kiểm tra ở những thời điểm nào?

**Gợi ý đối chiếu:** danh sách phải trả đúng phần tập hợp mà chủ thể được đọc và áp điều kiện quyền trước khi phân trang/đếm; tệp phải thực sự thuộc tài liệu và chủ thể có quyền download; membership `suspended` khiến mọi thao tác đã mô tả bị từ chối dù phiên còn hợp lệ; cả lúc tạo export và lúc nhận kết quả cần áp chính sách phù hợp, kể cả trường hợp quyền đã thay đổi.

Khi viết test tự động, hãy kết hợp kiểm tra **truy cập ngang** (cùng tenant, khác owner), **truy cập dọc** (viewer gọi hành động của editor/admin), **chéo tenant**, **sai quan hệ cha–con**, **thay đổi trạng thái**, **thu hồi quyền**, **trường nhạy cảm**, **list/aggregate/bulk** và **đường tải tệp**. Luôn có cả ca được phép lẫn bị từ chối; test chỉ kiểm tra “có token thì thành công” không chứng minh authorization đúng.

## Ghi nhớ

Một resource cần bảo vệ được xác định bằng **bản chất đối tượng, phạm vi sở hữu/tenant, các quan hệ, hành động và dữ liệu có thể lộ ra**, không chỉ bằng route hoặc ID. Xác thực cho biết **ai gọi**; authorization phải quyết định **người đó có thể làm gì với resource cụ thể này, trong ngữ cảnh hiện tại**. Muốn tránh BOLA/IDOR và lộ dữ liệu tenant, hãy resolve tài nguyên từ server, thực thi policy ở đúng độ chi tiết trên mọi đường truy cập, và kiểm thử cả trường hợp quyền bị từ chối.
