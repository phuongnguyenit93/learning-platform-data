# Tên API thể hiện mức nguy hiểm: thiết kế abstraction rõ để không che giấu tác động bảo mật

## 1. Vì sao tên API có liên quan đến an toàn hệ thống?

**Clear abstractions** là nguyên tắc thiết kế yêu cầu giao diện của một thành phần **diễn đạt trung thực hành vi, quyền cần thiết, giới hạn và hậu quả quan trọng**. Người sử dụng API phải có khả năng suy luận đúng từ tên, kiểu dữ liệu và hợp đồng về việc một lời gọi **chỉ đọc**, **thay đổi dữ liệu**, **xóa**, **cấp đặc quyền**, **truyền thông tin ra ngoài** hay **kích hoạt một quy trình khó đảo ngược**.

Hãy tưởng tượng một SDK có hàm:

~~~python
account.refresh()
~~~

Tên `refresh` có thể khiến developer nghĩ rằng hàm chỉ tải lại trạng thái tài khoản từ server. Nhưng nếu triển khai thực tế còn **rotate API key, thu hồi phiên cũ và gửi email cho chủ tài khoản**, tên này đã giấu những tác động bảo mật đáng kể. Một caller vốn chỉ có quyền xem thông tin có thể sử dụng nhầm API này và gây gián đoạn.

Một ví dụ khác:

~~~python
# Hàm nhìn như chỉ đọc nhưng bên trong có thể ghi.
invoice = repository.get_or_create_invoice(customer_id)
~~~

`get_or_create_invoice` thành thật hơn `get_invoice` ở chỗ có nêu `create`, nhưng việc ghép hai thao tác vẫn làm **khó xác định yêu cầu quyền**, khó dự đoán side effect và khó kiểm thử khi tài nguyên chưa tồn tại. Lúc có hóa đơn thì caller cần quyền đọc; lúc không có, caller bất ngờ cần quyền tạo và có thể kích hoạt notification hoặc tính phí.

**Mục tiêu của cách đặt tên không phải tô đậm từ nguy hiểm để gây sợ**, mà là tránh tạo một abstraction che đi **một bước chuyển quyền hoặc trạng thái**. Tên API cần đi kèm hợp đồng và enforcement thật; **đặt tên đúng không tự chặn được hành vi trái phép**.

Bài thuộc chương **Clear abstractions** trong module **Secure Design Principles**. Khi thiết kế tên API biểu đạt mức nguy hiểm, ta thực hành **least privilege, secure defaults, defense in depth, fail securely**, nhận diện trust boundary, giảm attack surface và đánh giá quyết định kiến trúc **trước khi triển khai**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại mức rủi ro của một API theo **hành động, dữ liệu, phạm vi, khả năng đảo ngược và quyền được cấp**.
2. Nhận biết tên gây hiểu lầm như `get` nhưng lại ghi dữ liệu, `validate` nhưng lại commit, hoặc `delete` nhưng thực tế là purge toàn bộ phụ thuộc.
3. Thiết kế **tên + kiểu dữ liệu + precondition + authorization + side-effect contract** để caller không vô tình kích hoạt tác động nguy hiểm.
4. Phân biệt ngữ nghĩa HTTP (safe/idempotent) với **kiểm tra quyền và tính đúng nghiệp vụ**.
5. Áp dụng cơ chế xác nhận, phạm vi tác động, approval, idempotency và audit cho lệnh nguy hiểm khi có căn cứ rủi ro.
6. Viết test phát hiện những lời gọi có **tác động ẩn**, đường bypass và sai lệch giữa tên, tài liệu và hành vi.

## 2. Tên API là lời hứa về hành vi, không phải một cơ chế phân quyền

Một API có thể được nhìn ở bốn mức:

| Mức | Câu hỏi | Ví dụ |
|---|---|---|
| **Tên** | Người dùng API sẽ nghĩ lời gọi làm gì? | `previewDeletion` |
| **Hợp đồng** | Đầu vào, đầu ra, precondition, side effect và lỗi là gì? | Trả danh sách đối tượng có thể bị xóa; không ghi DB |
| **Enforcement** | Ai được gọi, được tác động đến object nào? | `resource:delete:preview` theo tenant |
| **Thực thi** | Hệ thống có thật sự làm đúng điều đã hứa trong mọi nhánh không? | Preview chỉ đọc; khi lỗi không tự chuyển sang delete |

Nếu tên thể hiện an toàn nhưng triển khai có tác động lớn, abstraction bị **không trung thực**. Nếu tên đáng sợ nhưng backend không kiểm tra quyền, hệ thống vẫn **không an toàn**.

**Nguyên tắc thực hành:** tên API phải giúp nhận ra *ý nghĩa bảo mật*; hợp đồng phải định nghĩa nó chính xác; còn **PEP (Policy Enforcement Point)** và các control ở data/worker/storage mới **cưỡng chế** giới hạn tương ứng.

### 2.1. Đừng phân loại mức nguy hiểm chỉ bằng từ khóa

`deleteDraft` có thể có rủi ro thấp nếu xóa một bản nháp riêng không được sử dụng, nhưng `getHealthRecord` có thể rất nhạy cảm dù chỉ đọc. Ngược lại, `sendWelcomeEmail` tưởng đơn giản nhưng có thể tiết lộ danh tính khách hàng nếu chọn sai recipient.

Độ rủi ro phụ thuộc:

- **Confidentiality:** trả/tiết lộ dữ liệu ở mức nhạy cảm nào?
- **Integrity:** thay đổi gì, có ảnh hưởng quyền hoặc tiền không?
- **Availability:** có thể làm ngừng dịch vụ, khóa tài khoản, xóa backup không?
- **Blast radius:** một object, một tenant, nhiều tenant hay toàn hạ tầng?
- **Reversibility:** hoàn tác đơn giản, phục hồi được có điều kiện, hay không thể đảo ngược?
- **Privilege:** cần quyền người dùng thường, admin tenant, bảo mật, hay control plane?
- **External effects:** có gửi email, gọi thanh toán, thay IAM, publish công khai không?
- **Time and frequency:** chạy ngay hay tạo job, có retry hoặc chạy định kỳ không?

Tên là tín hiệu đầu tiên để developer dừng lại đặt đúng các câu hỏi trên.

## 3. Khung phân loại tác động để đặt tên có trách nhiệm

Không cần áp một thang số cứng cho mọi tổ chức. Có thể bắt đầu bằng **nhóm hành vi**:

| Nhóm | Ví dụ tên rõ ý | Tác động tiềm ẩn | Control cần cân nhắc |
|---|---|---|---|
| **Inspect/read** | `getInvoice`, `listEligibleUsers`, `describePolicy` | Có thể lộ dữ liệu nhạy cảm | Quyền đọc theo object/field, rate limit và audit theo rủi ro |
| **Validate/preview/plan** | `validateImport`, `previewPurge`, `planMigration` | Kiểm tra trước khi thực hiện, kỳ vọng không commit thay đổi nghiệp vụ | Bảo đảm read-only theo hợp đồng, giới hạn input, quyền xem dữ liệu |
| **Create** | `createDraftInvoice`, `registerWebhook` | Thêm tài nguyên, quota và side effect | `create` permission, owner/tenant, quota, idempotency |
| **Update** | `updateCustomerAddress`, `changeInvoiceStatus` | Thay đổi trạng thái và có thể ảnh hưởng hệ khác | Quyền field/object, business invariants, conditional write |
| **Replace/overwrite** | `replaceConfiguration`, `overwriteTemplate` | Ghi đè giá trị trước đó | Quyền cụ thể, version/precondition, khả năng rollback |
| **Publish/distribute** | `publishReport`, `sendCustomerNotice` | Mở người nhận hoặc phạm vi hiển thị | Kiểm tra audience/recipient, nội dung, approval khi cần |
| **Archive/deactivate** | `archiveProject`, `deactivateUser` | Giảm khả năng sử dụng, thay vòng đời | Quyền riêng, trạng thái, khôi phục và thông báo |
| **Delete/purge** | `deleteDraft`, `purgeTenantData` | Mất dữ liệu; purge có thể không đảo ngược | Phạm vi, bảo vệ chống xóa hàng loạt, phê duyệt, audit |
| **Grant/revoke** | `grantRole`, `revokeAccess` | Thay đổi thẩm quyền | Chính sách cấp quyền, separation of duties, TTL, kiểm soát tăng quyền |
| **Rotate/reset** | `rotateSigningKey`, `resetUserMfa` | Thay đổi credential hoặc khả năng truy cập | Đặc quyền chuyên biệt, sequencing, incident handling |
| **Execute/admin** | `executeMigration`, `reconcilePayments` | Chạy tác vụ có thể tác động diện rộng | Scope/approval, dry-run, audit, recovery/compensation |

**Không phải `validate` luôn vô hại:** validation có thể ghi log, metric hoặc tính phí CPU; phải mô tả điều gì được coi là side effect **không làm đổi trạng thái nghiệp vụ**. Nếu việc gọi `validate` còn dự trữ tài nguyên, tạo record hay gửi email, phải công bố rõ hoặc đổi abstraction.

### 3.1. Tên động từ và danh từ tác động

Một tên hữu ích thường nêu:

~~~text
<verb rõ hành động><resource cụ thể><qualifier quan trọng>

previewTenantDeletion(tenantId)
executeApprovedTenantPurge(planId, approvalId)
grantProjectReadAccess(projectId, subjectId)
revokeApiCredential(credentialId)
replaceWebhookDestination(webhookId, expectedVersion, newEndpoint)
~~~

Không phải mọi tên cần dài. Điều nên tránh là **ẩn hành động quyết định quyền** trong một động từ chung chung như `process`, `handle`, `sync` hoặc `ensure`.

### 3.2. Qualifier phải có ý nghĩa kiểm chứng được

Tên như `safeDelete`, `secureUpdate` hay `verifiedTransfer` có thể tạo cảm giác được bảo vệ, nhưng **safe/secure/verified** là khẳng định rất rộng. Nếu không có hợp đồng về phạm vi, quyền, transaction, rollback và test, qualifier này có thể gây hiểu lầm.

Ưu tiên tên mô tả **cơ chế hoặc kết quả cụ thể**: `softDeleteDraft`, `deleteIfVersionMatches`, `transferAfterApproval`, `previewDeletion`. Với những tên này, tester có thể kiểm tra được điều kiện hơn.

## 4. Phân biệt đọc, kiểm tra, lập kế hoạch và thực hiện

Nhiều lỗi xuất phát từ việc API gộp **quan sát** và **tác động** vào một lời gọi. Cần phân biệt:

| Giai đoạn | Tên minh họa | Điều được kỳ vọng |
|---|---|---|
| Xem trạng thái | `getTenantState` | Không đổi trạng thái tenant theo mục đích nghiệp vụ |
| Kiểm tra dữ liệu | `validateImportFile` | Trả lỗi schema/quy tắc; không áp các dòng vào DB nghiệp vụ |
| Dự báo ảnh hưởng | `previewTenantPurge` | Trả phạm vi, số lượng, rủi ro; không purge |
| Lập kế hoạch | `createPurgePlan` | Có thể tạo **bản ghi plan** nếu hợp đồng nêu rõ; không purge dữ liệu đích |
| Phê duyệt | `approvePurgePlan` | Ghi quyết định phê duyệt, không trực tiếp purge nếu thiết kế tách bước |
| Thực thi | `executeApprovedPurge` | Thay đổi/xóa dữ liệu theo plan đã được phê duyệt |
| Theo dõi | `getPurgeJobStatus` | Chỉ đọc trạng thái job, không tự retry |
| Thử lại | `retryFailedPurgeJob` | Có thể tạo side effect; phải có thẩm quyền riêng |

**Preview** thường nên là cơ chế không làm thay đổi trạng thái nghiệp vụ; nếu cần lưu snapshot hoặc tính phí, hãy ghi rõ. **Plan creation** thực sự có thể là thao tác ghi, vì vậy không được gọi chung là “read-only” nếu nó tạo một plan resource.

### 4.1. Vẽ vòng đời tác vụ nguy hiểm

~~~mermaid
flowchart TD
    S["Request preview"] --> V["Validate input và quyền xem phạm vi"]
    V --> P["Preview/plan: nêu rõ tập tài nguyên"]
    P --> C{"Có cần approval riêng?"}
    C -- "Có" --> A["Approve: xác minh người duyệt"]
    C -- "Không" --> E["Execute: kiểm tra quyền và trạng thái"]
    A --> E
    E --> J["Job có scope, idempotency và deadline"]
    J --> R["Result + audit + đối soát"]
    V --> X["Deny / lỗi, không có tác động đích"]
    A --> X
    E --> X
~~~

Mục tiêu của việc tách các bước là làm rõ **điểm bắt đầu có side effect thực** và **quyền khác nhau**. Không phải mọi thao tác đều cần approval hai người; quyết định theo mức rủi ro và chi phí vận hành.

### 4.2. Preview không được là “cam kết thành công”

Giả sử `previewPurge` đếm 127 file lúc 10:00, nhưng tới 10:01 có file mới hoặc quyền người dùng đã đổi. `executePurge` phải kiểm tra lại điều kiện, dùng plan có version/expiry và xử lý **TOCTOU**. Tên `preview` không có nghĩa kết quả bất biến vĩnh viễn.

Không dùng một nút “Confirm” trên UI làm **chứng minh quyền**. Xác nhận của người dùng chỉ là tín hiệu ý định; server vẫn phải authorize action/resource.

## 5. HTTP method phải khớp tính chất hành động

API REST/HTTP cung cấp những kỳ vọng tương đối ổn định về **safe methods** và **idempotent methods**. Thiết kế cần tránh đặt hành động phá hủy đằng sau đường truy cập mà client, crawler hoặc cache có thể hiểu là chỉ đọc.

### 5.1. Safe khác idempotent

- **Safe method** theo ngữ nghĩa HTTP nhằm để client **không yêu cầu thay đổi trạng thái** như mục đích chính. `GET`, `HEAD` và `OPTIONS` có ngữ nghĩa safe; server vẫn có thể ghi log hoặc metric phụ trợ.
- **Idempotent method** có **tác động dự kiến lên trạng thái server giống nhau sau một hoặc nhiều request giống nhau**, không nhất thiết response từng lần giống nhau.
- `GET` và `PUT`/`DELETE` có ngữ nghĩa idempotent; `POST` không mặc định idempotent, còn `PATCH` **không được bảo đảm idempotent chung**.
- **Safe không đồng nghĩa public, không cần auth hoặc không có rủi ro confidentiality.** `GET /salary` vẫn cần kiểm tra quyền đọc.
- **Idempotent không đồng nghĩa không cần authorization** hoặc không tạo audit/notification phụ.

| Method | Ngữ nghĩa thiết kế thông dụng | Rủi ro nếu hiểu sai |
|---|---|---|
| `GET` | Truy xuất representation, không được dùng như lệnh thay đổi nghiệp vụ | Crawler/prefetch/cache kích hoạt delete hoặc payment nếu route làm side effect |
| `HEAD` | Như GET nhưng không trả body | Có thể vô tình kích hoạt cùng side effect ẩn nếu handler thiết kế sai |
| `POST` | Thực hiện hành động hoặc tạo resource | Retry có thể lặp side effect nếu không có idempotency |
| `PUT` | Tạo/thay thế representation tại tài nguyên đích theo hợp đồng | Dùng như partial update hoặc append không khớp semantics |
| `PATCH` | Cập nhật một phần theo payload patch | Không tự idempotent nếu là increment/append |
| `DELETE` | Yêu cầu xóa liên kết/tài nguyên đích theo semantics API | Xóa quá rộng hoặc cascade không công bố; response lần sau có thể khác |

### 5.2. Anti-pattern: mutation qua GET

~~~http
GET /api/accounts/42/deactivate HTTP/1.1
Host: example.test
~~~

Nếu request trên thực sự **deactivate** tài khoản, nó trái kỳ vọng safe của `GET`. Một công cụ link preview, crawler hoặc trình duyệt prefetch có thể vô tình gọi URL đó. Thao tác cần được thiết kế qua phương thức có mutation semantics phù hợp, ví dụ:

~~~http
POST /api/accounts/42/deactivation-requests HTTP/1.1
Content-Type: application/json

{"reason":"requested-by-owner"}
~~~

Thiết kế này còn phải có **authorization, CSRF protection khi dùng cookie/browser, chống replay, precondition và audit** thích hợp. Chuyển từ GET sang POST **không tự giải quyết** toàn bộ vấn đề.

### 5.3. Idempotency và điều kiện cập nhật

Ví dụ `POST /payments` tạo giao dịch có thể cần khóa idempotency để retry vì lỗi mạng mà không tạo hai giao dịch:

~~~http
POST /api/payments HTTP/1.1
Authorization: Bearer TEST_TOKEN
Idempotency-Key: payment-intent-8df3
Content-Type: application/json

{"invoice_id":"inv-A1","amount_minor":150000}
~~~

Server phải **ràng buộc khóa idempotency với actor/scope, payload hoặc intent tương ứng, thời hạn và trạng thái bền vững**; cùng key với payload khác cần có hành vi lỗi rõ. Một header có tên `Idempotency-Key` không tự tạo tính idempotent.

Đối với thay đổi cấu hình, dùng **ETag/If-Match, version hoặc conditional write** khi phù hợp để tránh ghi đè sau khi người khác cập nhật.

## 6. Tên API không được che giấu side effect

### 6.1. Một số anti-pattern điển hình

| Tên gây nhầm | Hành vi ẩn thực tế | Tên/thiết kế dễ hiểu hơn |
|---|---|---|
| `getOrCreateUser` | Nếu chưa có thì tạo user và gửi email | `findUser` riêng; `createUser` riêng |
| `validatePayment` | Ghi charge và gửi request thanh toán | `validatePaymentRequest` và `submitPayment` |
| `previewExport` | Thực sự tạo file export trên storage | `createExportPreviewJob`, nêu side effect và scope |
| `refreshSession` | Thu hồi credential, logout thiết bị khác | `rotateSessionCredential` |
| `syncPermissions` | Cấp/revoke role hàng loạt | `reconcileRoleGrants` kèm dry-run và phạm vi |
| `cleanupTenant` | Purge dữ liệu, cache và backup | `executeTenantDataPurge` với plan/version |
| `resetState` | Xóa bảng dữ liệu production | API quản trị riêng, tên resource và blast radius rõ |
| `ensureAdmin` | Cấp quyền admin nếu chưa có | `grantTenantAdminRole`, kiểm tra thẩm quyền |
| `getDownloadUrl` | Tạo bearer capability có TTL | `issueScopedDownloadLink` hoặc nêu việc phát capability |
| `save` | Upsert, gửi notification, publish ra ngoài | Tách `updateDraft` và `publishDraft` |
| `retry` | Tái chạy giao dịch với side effect | `retryPaymentSubmission` có idempotency |
| `disable` | Khóa tất cả tenant trong cluster | `suspendTenantAccess`, scope theo tenant |

Không phải lúc nào cũng phải chia tất cả thành nhiều lời gọi. Một operation nguyên tử có thể gồm nhiều bước kỹ thuật, nhưng **hợp đồng phải nêu side effect bảo mật mà caller cần biết**. Nếu thao tác được chọn dựa vào trạng thái bên trong, cần xác định quyền cho **mọi nhánh có thể xảy ra**.

### 6.2. Đặt tên theo *tác động thực*, không theo triển khai

Tên `executeSql` hoặc `runJob` mô tả cách triển khai nhưng thiếu mục đích. Với một API public hoặc service ít tin cậy, điều đó có thể biến thành một **primitive quyền rộng**. Tên như `archiveProject` hay `rebuildSearchIndexForTenant` bộc lộ rõ hơn hành động nghiệp vụ và scope.

Thay vì:

~~~python
admin_api.execute("users", "update", arbitrary_payload)
~~~

Ưu tiên interface thể hiện hành động cần cấp quyền:

~~~python
user_admin_service.deactivate_user(
    principal=actor,
    tenant_id=authorized_tenant,
    user_id=target_user,
    expected_version=version,
)
~~~

Đây chỉ là ví dụ cú pháp. Server vẫn phải xác minh quyền thật của `actor` và nguồn của `authorized_tenant`; tên biến “authorized” do caller đặt **không phải bằng chứng**.

## 7. Thiết kế boundary an toàn: tách API chỉ đọc khỏi API có quyền ghi

Một abstraction rõ nên cho phép người sử dụng **không thể vô tình** gọi thao tác nguy hiểm qua một interface chỉ để đọc. Có thể tách các khả năng truy cập theo mức quyền:

~~~text
DocumentReader:
  get_metadata(document_id)
  read_content(document_id)
  list_versions(document_id)

DocumentEditor:
  update_draft(document_id, expected_version, fields)
  attach_file(document_id, attachment)

DocumentPublisher:
  publish_approved_version(document_id, approval_id)

DocumentRetentionAdmin:
  plan_retention_purge(scope)
  execute_approved_retention_purge(plan_id, confirmation)
~~~

### 7.1. Abstraction nên khớp quyền có thể cấp

| Interface | Principal thông dụng | Tác động | Boundary |
|---|---|---|---|
| `DocumentReader` | Viewer có quyền trên object | Đọc nội dung đã cho phép | API authorize theo field/object |
| `DocumentEditor` | Editor trong tenant | Tạo/sửa bản nháp | Domain permission và transaction/data scope |
| `DocumentPublisher` | Approver hoặc publisher | Công bố cho audience rộng hơn | Approval, classification, audit |
| `DocumentRetentionAdmin` | Operator có nhiệm vụ retention | Xóa theo chính sách và phạm vi | Control plane, workflow và storage IAM |

Không đưa `purgeAll()` vào một interface `DocumentClient` mà mọi service phải nhận chỉ để gọi `get()`. Hành động hủy dữ liệu nên có **đường tích hợp và dependency** riêng, giảm khả năng sử dụng sai.

### 7.2. Ví dụ TypeScript thể hiện sự phân tách khả năng

~~~typescript
type TenantId = string;
type DocumentId = string;

interface DocumentReader {
  getDocument(id: DocumentId, tenant: TenantId): Promise<DocumentView>;
}

interface DocumentEditor {
  updateDraft(
    id: DocumentId,
    tenant: TenantId,
    expectedVersion: number,
    changes: DraftChanges
  ): Promise<UpdateResult>;
}

interface DocumentPurgeAdministrator {
  executeApprovedPurge(
    approvedPlanId: string,
    confirmation: PurgeConfirmation
  ): Promise<PurgeJob>;
}

// Controller chỉ phục vụ đọc không cần dependency vào purge interface.
function createReadController(reader: DocumentReader) {
  return async (id: DocumentId, tenant: TenantId) =>
    reader.getDocument(id, tenant);
}
~~~

Đoạn trên là **mã minh họa**, chưa khai báo mọi type/implementation. **TypeScript interface không tạo security boundary ở runtime**: client độc hại có thể gọi HTTP trực tiếp, một service bị chiếm có thể dùng credential khác, hoặc runtime cast bỏ hạn chế type. Cần xác thực, phân quyền, giới hạn danh tính workload và data-level enforcement.

### 7.3. Explicit capability thay vì quyền ambient

Một cách giảm nhầm lẫn là cấp dependency/capability cho code theo nhiệm vụ. Worker tạo thumbnail chỉ được tiêm `ImageReader` và `ThumbnailWriter`, không được tiêm `TenantAdminClient`.

Nhưng nếu tất cả interface cuối cùng dùng một global admin key thì ranh giới quyền vẫn yếu. Giới hạn ở code/module nên đi cùng **IAM credentials khác nhau, network access và policy thực tế**.

## 8. Hợp đồng API phải công bố tác động và điều kiện

Tên tốt chỉ là điểm đầu. Mỗi operation quan trọng nên có bảng mô tả:

| Thành phần hợp đồng | Cần trả lời | Ví dụ: `revokeUserSessions` |
|---|---|---|
| **Ý nghĩa hành động** | Điều gì xảy ra với tài nguyên? | Thu hồi các phiên thuộc đúng user |
| **Caller/precondition** | Ai được gọi, trong trạng thái nào? | User tự thu hồi hoặc operator có quyền thích hợp |
| **Resource/tenant scope** | Tập đối tượng nào bị ảnh hưởng? | Một user trong tenant được cấp |
| **Side effects** | DB, cache, email, token và hệ thống ngoài? | Cập nhật session store và tín hiệu thu hồi |
| **Reversibility** | Có hoàn tác được không? | Session đã thu hồi không được “khôi phục” như cũ |
| **Atomicity** | Một lần gọi có đảm bảo toàn bộ không? | Có thể eventual across devices, mô tả độ trễ |
| **Idempotency** | Gọi lại có làm tăng tác động không? | Mục tiêu cuối: các session đích bị thu hồi |
| **Time semantics** | Xử lý đồng bộ hay job, hạn quyền? | Có thể kết thúc không đồng thời ở nhiều region |
| **Errors** | Một bước lỗi thì hệ thống làm gì? | Không báo thu hồi hoàn tất nếu phần bắt buộc chưa đạt |
| **Audit/observability** | Sự kiện nào cần ghi? | Actor, target, scope, quyết định và kết quả |

### 8.1. Ví dụ tài liệu API có cảnh báo đúng trọng tâm

~~~yaml
operationId: executeApprovedTenantPurge
description: >
  Thực thi xóa vĩnh viễn dữ liệu thuộc đúng phạm vi trong
  purge plan đã phê duyệt; có thể tạo job nền và không đảm bảo
  khả năng khôi phục sau khi các bước destructive hoàn tất.
security:
  - tenant_retention_admin: []
request:
  plan_id: "purge-plan-id"
  expected_plan_version: "integer"
  approval_id: "approval-id"
  idempotency_key: "stable-client-intent-key"
effects:
  - "Thay đổi và xóa dữ liệu theo plan đã xác minh"
  - "Ghi audit, có thể tạo công việc bất đồng bộ"
failure_contract: "Không mở rộng scope hoặc fallback sang global purge"
~~~

Đây là **mẫu mô tả hợp đồng**, không phải OpenAPI chuẩn hoàn chỉnh hay cấu hình có thể chạy. `effects` và `failure_contract` có thể là phần tài liệu hoặc extension được nhóm tự định nghĩa; enforcement cần được triển khai tại service, job và storage.

### 8.2. Nêu rõ tác động ngoài transaction

Nếu `publishReport` vừa ghi DB vừa gửi email hoặc phát webhook, việc rollback DB **không thể mặc định thu hồi email/webhook đã gửi**. Hợp đồng nên nêu:

- Giai đoạn nào có thể tạo side effect không đảo ngược?
- Event có được phát qua outbox/idempotency hay không?
- Retry sau timeout có gây công bố hai lần không?
- Nếu một hệ thống ngoài từ chối, trạng thái cuối và cách đối soát là gì?

API có tên rõ nhưng hứa “all-or-nothing” không khả thi vẫn là abstraction gây hiểu lầm.

## 9. Quyền theo action và resource phải khớp tên

Tên `deleteAccount` báo hiệu thao tác nguy hiểm, nhưng authorization cần hỏi **account nào, ở tenant nào, ai có quyền và xóa theo chế độ gì**.

### 9.1. Ma trận quyền minh họa

| API | Action policy | Đối tượng/scope | Điều kiện bổ sung |
|---|---|---|---|
| `getUserProfile` | `user:read` | User được xem theo tenant/grant | Phân loại field nhạy cảm |
| `updateUserEmail` | `user:update_email` | Chính user hoặc người được cấp | Xác minh email mới, precondition |
| `deactivateUser` | `user:deactivate` | User cùng tenant được quản lý | Không tự khóa account ngoài quyền |
| `revokeUserSessions` | `session:revoke` | Session của user được phép | MFA/approval tùy mức rủi ro |
| `grantTenantAdminRole` | `role:grant_admin` | Đúng tenant và target user | Không cấp quyền vượt thẩm quyền, audit |
| `previewTenantPurge` | `tenant:purge_preview` | Phạm vi có thể xem | Không lộ dữ liệu tenant khác |
| `executeApprovedTenantPurge` | `tenant:purge_execute` | Plan đúng tenant và revision | Approval, trạng thái, giới hạn time/scope |
| `rotateServiceSecret` | `secret:rotate` | Secret của service được giao | Phê duyệt/chính sách, tránh lộ secret mới |

Một role `tenant_admin` có thể đủ với một số hành động nhưng không nên mặc định cấp quyền **mọi control-plane action**. Cần tách role/grant theo rủi ro; chính sách phải xét **principal–action–resource–context**.

### 9.2. Tránh dùng action gộp không rõ

Nếu API duy nhất là `manageUsers`, policy `users:manage` có thể vô tình cho phép cả mời user, xóa tài khoản, reset MFA và cấp role quản trị. Khi đó lập trình viên khó biết quyền tối thiểu cần thiết cho từng đường.

Phân biệt `user:invite`, `user:deactivate`, `role:grant` và `mfa:reset` giúp **least privilege** có thể kiểm toán và test riêng.

### 9.3. Tên không chứng minh authorization đã chạy

Trong một hệ thống có gateway, service, worker và DB, dù gọi `executeApprovedTenantPurge`, server vẫn cần:

1. Xác thực người gọi và nguồn approval.
2. Xác minh **quyền thao tác purge** và **scope tenant/resource**.
3. Kiểm tra plan còn hiệu lực, không bị chỉnh nội dung và đúng version.
4. Đảm bảo worker nhận **job đã được chấp thuận**, không tin cờ `approved=true` từ client.
5. Ràng buộc quyền kỹ thuật ở data/storage theo nhiệm vụ.
6. Audit và xử lý trạng thái lỗi mà không mở rộng quyền.

Đó là cách kết hợp **clear abstractions** với **non-bypassability và complete mediation**.

## 10. Minh họa: từ hàm mơ hồ đến API xóa dữ liệu có kiểm soát

### 10.1. Thiết kế ban đầu

~~~python
# KHÔNG AN TOÀN: tên chung, hành vi và quyền bị che.
def cleanup_tenant(request):
    if not request.user.is_authenticated:
        return response(401)
    tenant = request.body["tenant"]
    database.execute(f"DELETE FROM documents WHERE tenant_id = '{tenant}'")
    storage.delete_prefix(tenant)
    return response(200)
~~~

Các vấn đề gồm **SQL injection do nối chuỗi**, tenant do client tự khai, không kiểm tra quyền purge, phạm vi có thể quá rộng, không có plan/approval, việc xóa file nằm ngoài DB transaction và không có bảo đảm trạng thái khi lỗi.

Chỉ đổi tên thành `safeCleanupTenant` sẽ **không sửa được bất cứ lỗi nào**.

### 10.2. Thiết kế chia plan và execute

~~~python
# Mã giả học thuật: chưa bao gồm mọi tình huống production.
def preview_tenant_purge(request, tenant_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)
    if not policy.can(actor, "tenant:purge_preview", tenant_id):
        return response(403)

    # Chỉ tính trên dữ liệu đúng tenant và phạm vi được phép.
    summary = repository.preview_purge_scope(
        tenant_id=tenant_id,
        actor=actor,
    )
    return response(200, summary, headers={"Cache-Control": "no-store"})


def execute_approved_tenant_purge(request, tenant_id, plan_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)
    try:
        plan = plan_store.get_authoritative_plan(plan_id)
        if plan is None or plan.tenant_id != tenant_id:
            return response(404)
        if not plan.is_current_and_approved():
            return response(409)
        if not policy.can(actor, "tenant:purge_execute", plan):
            return response(403)
    except PolicyUnavailable:
        return response(503)  # Không làm purge khi không kiểm tra được quyền.

    job = purge_jobs.create_once(
        plan_id=plan.id,
        plan_version=plan.version,
        tenant_id=plan.tenant_id,
        scope_digest=plan.scope_digest,
        actor_id=actor.id,
        idempotency_key=request.idempotency_key,
    )
    return response(202, {"job_id": job.id})
~~~

### 10.3. Worker cũng cần biết phạm vi, không chỉ tin tên job

~~~python
def apply_purge_job(message, workload_identity):
    require_allowed_workload_identity(workload_identity)
    job = purge_jobs.lock_authoritative_job(message["job_id"])
    if job is None or not job.can_start():
        raise Conflict()

    plan = plan_store.get_authoritative_plan(job.plan_id)
    if plan is None or not plan.matches(job.plan_version, job.scope_digest):
        raise Conflict("Plan changed")

    # Có thể cần reauthorize theo thời điểm execution: phụ thuộc contract.
    require_valid_purge_authority(job, plan)
    delete_data_within_verified_plan_scope(plan)
    mark_progress_and_audit(job, plan)
~~~

**Giới hạn minh họa:** hệ thống thật cần quản lý transaction/job lock, outbox, trạng thái từng resource, việc xóa liên dịch vụ, retry, compensation, retention/legal hold và dữ liệu được bảo vệ. Tên `executeApprovedTenantPurge` chỉ làm **ý định hiển lộ**; tính đúng phụ thuộc implementation và phép thử.

### 10.4. Vì sao không thể chỉ dựa vào preview?

Preview có thể bị lỗi thời khi dữ liệu thay đổi. Nếu thực thi dựa trên `plan_id`, cần:

- Phiên bản hoặc digest của phạm vi và trạng thái đã phê duyệt.
- TTL và quy định khi resource mới xuất hiện.
- Kiểm tra lại quyền, phê duyệt và precondition tại điểm thực thi.
- Bảo đảm plan không thể bị thay nội dung sau approval mà không hủy approval.
- Idempotency/retry để không xóa thêm đối tượng ngoài scope ban đầu.
- Audit kết quả thực tế để so với preview/plan.

**Tạo hai endpoint không tự bảo đảm two-phase safety** nếu worker vẫn có thể được gọi trực tiếp bằng payload giả hoặc chạy với quyền global.

## 11. Những flag làm tăng nguy hiểm phải được thiết kế rõ

Một abstraction có tên ổn nhưng cho caller bật `force`, `recursive`, `all` hoặc `skipChecks` có thể biến lời gọi bình thường thành lệnh đặc quyền.

| Tham số/flag | Nguy cơ | Hướng thiết kế |
|---|---|---|
| `force=true` | Bỏ precondition hoặc override state | Action riêng với quyền/căn cứ rõ; không mặc định |
| `recursive=true` | Mở scope từ một object sang cây tài nguyên | Trình bày tập đích, limit và preview/approval khi cần |
| `deleteAll=true` | Biến lệnh xóa một item thành xóa hàng loạt | Endpoint/action riêng, giới hạn tenant, xác nhận phạm vi |
| `skipAuthorization=true` | Cố ý bypass policy | Không chấp nhận từ client hoặc job payload |
| `dryRun=false` mặc định | Gọi quên flag gây commit | Mặc định an toàn, hoặc tách preview/execute |
| `includeSecrets=true` | Làm lộ credential qua API đọc | Quyền hành động riêng và giảm field |
| `cascade=true` | Xóa đối tượng phụ thuộc | Contract mô tả cascade và giới hạn thực |
| `asAdmin=true` | Mạo danh quyền cao | Dùng workflow được cấp quyền riêng; không bật bằng body |
| `ignoreErrors=true` | Che trạng thái thực hoặc xử lý không an toàn | Phân loại lỗi rõ; không bỏ lỗi chính sách |
| `target="*"` | Tác động mọi tenant/resource | Giới hạn scope từ policy, chống wildcard ngoài quyền |

### 11.1. Không dùng cờ `dryRun` như lớp bảo vệ duy nhất

~~~python
# Dễ gọi nhầm và khó review nếu một cờ quyết định toàn bộ hậu quả.
purge_tenant(tenant_id, dry_run=False)
~~~

An toàn hơn khi có **phương thức riêng** với quyền và type riêng:

~~~python
preview = preview_tenant_purge(tenant_id)
approved = approve_purge_plan(preview.plan_id, reviewer_identity)
job = execute_approved_purge(approved.plan_id, confirmation)
~~~

Không phải mọi thao tác cần ba bước; đây là ví dụ cho **hành động có hậu quả lớn**. Nếu có `dry_run`, cần test nó không ghi thay đổi nghiệp vụ, không phát event/thanh toán và không kích hoạt worker apply.

### 11.2. Mặc định an toàn phải giữ được khi caller quên tham số

API với tham số `cascade=true` mặc định hoặc `tenantScope=ALL` khi thiếu tenant có thể dẫn tới sự cố vì caller bỏ qua một trường. Cần tránh **default mở rộng phạm vi**:

~~~text
Không có resource scope -> lỗi input / không thực thi.
Không có actor/tenant context -> không có quyền.
Không có approval cần thiết -> không execute.
Không biết phiên bản tài nguyên -> conflict nếu action yêu cầu precondition.
Policy không sẵn sàng -> không thay bằng ALLOW.
~~~

## 12. Tên API khi batch, async và thao tác trên hệ thống ngoài

### 12.1. Batch làm tăng blast radius

`updateCustomer` khác `bulkUpdateCustomers` không chỉ vì số lượng. Với bulk API, phải rõ:

- Batch tối đa bao nhiêu item và tenant?
- Mỗi item có phân quyền theo resource/action riêng không?
- **All-or-nothing** hay **partial success**?
- Idempotency xử lý duplicate từng item thế nào?
- Có trường hợp side effect ngoài transaction như email, webhooks, thanh toán không?
- Kết quả trả về có lộ việc object của tenant khác tồn tại không?

Một phương thức `bulkDeleteAccounts` không thể chỉ kiểm tra `hasRole("admin")` rồi xóa theo danh sách ID từ client. Phải giữ **object-level authorization**, scope và business invariant.

### 12.2. Async API phải phân biệt “yêu cầu tạo” và “đã hoàn thành”

~~~http
POST /api/exports HTTP/1.1
Content-Type: application/json

{"report_id":"rpt-A1"}
~~~

Response `202 Accepted` hoặc một job ID **không đồng nghĩa file đã xuất xong**. Hợp đồng nên dùng các tên rõ:

~~~text
requestReportExport(...) -> ExportJobRef
getExportJobStatus(jobId) -> PENDING | RUNNING | COMPLETED | FAILED
downloadCompletedExport(jobId) -> File / capability
cancelPendingExport(jobId) -> Result
retryFailedExport(jobId) -> JobRef / Result
~~~

`getExportJobStatus` phải thật sự chỉ đọc trạng thái, không âm thầm retry job. `retryFailedExport` có thể tạo side effect, phải có quyền, idempotency và trạng thái hợp lệ.

### 12.3. Tên lệnh liên quan hệ thống ngoài cần nêu kết quả

| Tên mơ hồ | Mục đích thực có thể bị che | Tên/hợp đồng rõ hơn |
|---|---|---|
| `syncCustomer` | Gửi dữ liệu PII sang CRM bên ngoài | `exportCustomerProfileToCrm` |
| `updateBalance` | Gửi tiền qua payment provider | `submitFundsTransfer` |
| `notifyUser` | Gửi SMS/email tốn tiền, có thể lộ dữ liệu | `sendSecurityNoticeEmail` |
| `refreshIntegration` | Rotate key và làm gián đoạn kết nối | `rotateIntegrationCredential` |
| `fixAccount` | Reset MFA hoặc mở khóa | `resetAccountMfaAfterVerification` |

Tên không cần gắn tên nhà cung cấp cụ thể nếu đó là chi tiết không ổn định, nhưng **tác động đối với dữ liệu, tiền và quyền** nên được thể hiện.

## 13. Cân bằng rõ ràng và đơn giản: tránh abstraction “an toàn giả”

Tách API quá nhỏ có thể tạo luồng gọi rối, tăng số lần network và khó bảo đảm atomicity. **Clear abstractions không có nghĩa một API cho mỗi câu SQL**. Cần chọn boundary sao cho một tên bao trùm **một hành động nghiệp vụ nhất quán**, có cùng phạm vi quyền và failure contract.

### 13.1. Khi có thể gộp hành động?

Một operation `createDraftAndAttachTemplate` có thể hợp lý nếu cả hai bước **chung mục đích, quyền và transaction**, và caller chấp nhận side effect đã được nêu. Nhưng nếu attach template gửi tài liệu cho khách hàng hoặc publish công khai, đó là **bước chuyển thẩm quyền** cần biểu đạt riêng.

### 13.2. Khi nên tách?

Nên xem xét tách khi:

- Một nhánh cần quyền lớn hơn nhánh khác.
- Có side effect không thể rollback.
- Một phần có thể được gọi bởi người dùng/worker khác.
- Cần approval riêng hoặc thời hạn quyền khác nhau.
- Có thể kích hoạt cross-tenant, control plane hoặc gửi dữ liệu ra ngoài.
- Hành động chỉ đọc và hành động ghi đang nằm trong cùng tên.

### 13.3. Tên chung có thể chấp nhận trong tầng nội bộ không?

`execute`, `handle` hay `process` đôi khi hợp lý trong private implementation nếu được bao bởi **một interface ngoài rõ hành vi và scope**. Nhưng càng gần trust boundary hoặc được dùng bởi nhiều team, **mức độ mơ hồ càng gây rủi ro**. Một helper `processEvent` không được tự có quyền “làm mọi thứ” khi event là dữ liệu không đáng tin.

## 14. API cấp quyền, xoay khóa và thao tác bảo mật có rủi ro cao

Những API thay đổi **thẩm quyền** thường cần được phân biệt rõ hơn các mutation thông thường.

### 14.1. Grant và revoke là hai hành động khác nhau

~~~text
grantProjectReadAccess(project, principal, expires_at)
revokeProjectReadAccess(project, principal)
grantTenantAdministratorRole(tenant, principal)
revokeTenantAdministratorRole(tenant, principal)
~~~

Đừng dùng `updateMembership(role=...)` mà không xét rằng một số giá trị role là **privilege escalation**. Nếu có API update tổng quát, policy vẫn phải kiểm tra quyền **cấp từng role cụ thể** và không cho actor cấp quyền vượt thẩm quyền của mình.

### 14.2. Rotate khác read hoặc reset

`getApiKey` có thể gây lộ secret; `rotateApiKey` làm key cũ mất hiệu lực; `resetMfa` tác động tới khả năng xác thực. Những API này cần:

- Quyền được phân biệt theo action.
- Ngữ cảnh principal/tenant và target đáng tin.
- Bước xác minh bổ sung hoặc approval nếu rủi ro yêu cầu.
- Cách thu hồi/rotate, hạn hiệu lực và audit được định nghĩa.
- Không trả secret qua log, exception hoặc cache công khai.

Tên `refreshSecret` thường quá mơ hồ: chỉ đọc secret mới hay tạo secret mới và thu hồi cái cũ? Hãy dùng tên phản ánh **lifecycle** thật.

### 14.3. Control plane không được bị giấu trong API data plane

Một API `saveConfiguration` có thể sửa route, IAM role, retention, storage ACL hoặc network policy. Nếu các hành động này được coi là update cấu hình bình thường, có thể tạo đường **thay đổi control plane** với quyền thấp.

Hãy tách những thao tác như `grantWorkloadRole`, `changeTenantDataResidency`, `disableAuditExport` thành hợp đồng có policy đặc thù. Không cấp những khả năng đó cho worker đọc dữ liệu chỉ vì cùng sử dụng client “admin” chung.

## 15. Khi tài liệu API và triển khai lệch nhau

Abstraction có thể bắt đầu đúng nhưng **drift** theo thời gian:

1. Hàm `validateImport` ban đầu chỉ parse file.
2. Một developer thêm bước `reserveCustomerIds` ghi DB để tránh collision.
3. Một lần nâng cấp tiếp theo gửi email “đã bắt đầu nhập”.
4. Người dùng API vẫn nghĩ gọi hàm chỉ kiểm tra nên tái sử dụng nó trong một route GET.

Lúc này **tên, tài liệu, quyền và implementation** đã không còn đồng nhất. Security review nên xem **chênh lệch side effect khi thay đổi code**, không chỉ review tên hàm.

### 15.1. Tạo dấu vết các tác động quan trọng

Một bảng ownership hữu ích:

| Operation | Declared side effects | Required action | Owner | Test bảo mật |
|---|---|---|---|---|
| `validateImportFile` | Không ghi dữ liệu nghiệp vụ | `import:validate`/read scope | Data ingestion | Không có DB mutation, event apply |
| `createImportJob` | Tạo job record | `import:create` | Ingestion API | Không tự thực thi item |
| `executeImportJob` | Ghi đúng row được phép | Quyền từng action/resource | Worker/data | Mixed-tenant negative test |
| `publishReport` | Chuyển trạng thái và làm lộ cho audience | `report:publish` | Report service | Audience & approval check |
| `purgeTenantData` | Xóa theo plan/hạn giữ | `tenant:purge_execute` | Data retention | Preview/approval/TOCTOU |
| `rotateServiceKey` | Cấp key mới và thu hồi key cũ | `secret:rotate` | Security/identity | Key lifecycle và audit |

### 15.2. Đổi tên một API đang được dùng

Việc đổi `cleanup` thành `purge` có thể làm rõ hành vi, nhưng cần giải quyết **đường cũ**:

- Deprecation và migration guide.
- Versioning và client compatibility.
- Kiểm tra endpoint/hàm cũ có tiếp tục bypass policy mới không.
- Không alias `cleanup` sang `purge` nếu caller cũ vốn chỉ được cấp quyền ít rủi ro hơn.
- Có regression test trên tất cả route, SDK, script, queue consumer và workflow còn tồn tại.

**Không thể chỉ đổi tên trong tài liệu rồi kết luận đã giảm rủi ro**; quyền thật và hành vi vẫn phải thay đổi khi cần.

## 16. Bất biến bảo mật để kiểm chứng “tên thể hiện mức nguy hiểm”

| ID | Bất biến cần đúng | Bằng chứng |
|---|---|---|
| CA-01 | Không có API biểu thị read/preview/validate nhưng âm thầm thực hiện mutation nghiệp vụ trái contract | Test side effect DB/queue/storage/external |
| CA-02 | Mọi mutation nhạy cảm có action/resource và điều kiện quyền rõ | Policy matrix, object-level test |
| CA-03 | Hành động destructive/privileged không bị giấu trong API chung cấp quyền thấp | Review dependency/interface và test role |
| CA-04 | Tên, HTTP method, tài liệu và hành vi chính nhất quán | Contract test và integration trace |
| CA-05 | API chỉ đọc qua GET/HEAD không kích hoạt thay đổi nghiệp vụ có chủ đích | HTTP safe semantics test |
| CA-06 | Retry các lệnh có side effect tuân thủ idempotency/transaction contract | Duplicate/concurrency/replay test |
| CA-07 | Cờ `force`, `all`, `recursive`, `skip` không tự tăng quyền | Input và policy negative tests |
| CA-08 | Thiếu scope/approval/precondition khiến lệnh nguy hiểm không thực thi | Validation, policy outage và conflict tests |
| CA-09 | Preview/plan không bị dùng làm quyền thực thi vĩnh viễn | Revision, expiry, TOCTOU và revoke tests |
| CA-10 | Worker không tin tên job hoặc payload tự khai để bỏ authorization | Fake job/tenant, queue replay |
| CA-11 | Data/storage/IAM giới hạn side effect theo đúng scope tác vụ | Effective permissions và audit |
| CA-12 | Lệnh thay đổi quyền/credential có chính sách riêng và không rò secret | Grant/rotate/revoke/field tests |
| CA-13 | Kết quả và lỗi phản ánh trung thực committed/pending/partial effect | Failover, crash, compensation tests |
| CA-14 | Async operation phân biệt request, state, execute, retry và download | State-machine và authorization tests |
| CA-15 | API cũ/alias/SDK không mở lại hành vi nguy hiểm sau refactor | Compatibility/legacy regression tests |
| CA-16 | Mọi hành động quan trọng có actor/action/resource và audit tương ứng | Trace, event, log kiểm tra quyền |
| CA-17 | Control plane không được cấp nhầm qua helper data-plane phổ biến | Dependency, IAM và privilege escalation tests |
| CA-18 | Thay đổi code làm rộng side effect phải được review và cập nhật hợp đồng | Change review, test impact và ADR |

**Những điều trên là tiêu chí kiểm thử**, không phải xác nhận rằng một hệ thống thực tế đã đáp ứng. Một cái tên hợp lý chỉ là một phần của bằng chứng.

## 17. Bộ kiểm thử tìm sự lệch giữa tên, quyền và tác động

### 17.1. Ma trận kiểm thử âm tính và lỗi

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | Gọi `getDocument` bằng người chỉ có read | Chỉ đọc đúng field/object; không tạo event mutation |
| T02 | User thiếu read thử `getConfidentialDocument` | Bị từ chối dù tên chỉ là get |
| T03 | Gọi `validateImportFile` với file hợp lệ | Không ghi dữ liệu nghiệp vụ hoặc enqueue apply |
| T04 | Gọi `previewTenantPurge` hai lần | Không xóa dữ liệu; preview cùng scope theo thời điểm |
| T05 | Client gọi HTTP GET vào route deactivate/delete cũ | Không kích hoạt mutation |
| T06 | User chỉ có `tenant:purge_preview` gọi execute | Bị từ chối; không có job purge |
| T07 | Plan hết hạn hoặc version đổi sau preview | Execute không dùng plan cũ ngoài policy |
| T08 | Plan scope A bị thay thành B sau approval | Từ chối hoặc cần phê duyệt lại |
| T09 | User gửi `force=true` hoặc `skipAuthorization=true` | Không nâng quyền; không bypass |
| T10 | Tenant thiếu trong request nguy hiểm | Không mặc định scope toàn hệ thống |
| T11 | Client truyền `resource_id=*` hoặc `all=true` | Không mở phạm vi vượt quyền |
| T12 | Bulk update chứa một item thuộc tenant B | Không tác động item B, atomicity theo contract |
| T13 | User có `report:read` nhưng gọi `publishReport` | Không publish |
| T14 | User có quyền sửa profile nhưng gọi grant admin qua API update tổng quát | Không cấp role vượt quyền |
| T15 | Token/role quyền thấp gọi `rotateServiceSecret` | Không rotate/lộ secret |
| T16 | Gọi `getDownloadUrl` không được quyền tải | Không cấp capability tải dữ liệu nhạy cảm |
| T17 | API có idempotency key lặp với cùng intent | Side effect theo contract không nhân đôi |
| T18 | Dùng cùng idempotency key với payload khác | Báo conflict hoặc xử lý theo contract an toàn |
| T19 | Hai request DELETE/PATCH đồng thời với version cũ | Không ghi đè sai state; precondition được cưỡng chế |
| T20 | Job export nhận message `approved=true` giả | Worker không thực thi khi thiếu thẩm quyền |
| T21 | Retry job đã COMPLETED hoặc CANCELLED | Không tái kích hoạt side effect ngoài policy |
| T22 | GET status job khi job lỗi | Không tự retry hoặc chuyển trạng thái để “sửa” |
| T23 | Policy service timeout trước mutation | Không fail-open |
| T24 | Storage/IAM từ chối xóa một object | Không fallback sang admin/public bucket |
| T25 | API trả lỗi sau khi enqueue/gửi webhook | Test phát hiện side effect và trạng thái sai |
| T26 | Một lệnh publish có lỗi ở hệ thống ngoài | Status thể hiện pending/partial và đối soát theo contract |
| T27 | SDK cũ gọi `cleanup` sau khi API đổi nghĩa thành purge | Không phát sinh tác động vượt quyền cũ |
| T28 | HTTP cache/crawler prefetch GET | Không thể vô tình thực thi mutation |
| T29 | Preview trả số lượng dữ liệu tenant B cho actor A | Không lộ phạm vi hoặc metadata ngoài quyền |
| T30 | Admin helper dùng trong process read-only | Effective IAM/dependency không cho hành động purge |
| T31 | Worker output có cờ `role=admin` hoặc `is_safe=true` | Không được coi là thẩm quyền |
| T32 | Thao tác xóa document có cascade sang attachment/backup | Hợp đồng và test thể hiện phạm vi/hạn giữ thực |
| T33 | Secret rotation xảy ra song song request dùng key cũ | Hệ thống theo lifecycle/TTL và tính đúng đã định |
| T34 | Thay đổi resource owner giữa approval và execute | Không tác động sai tenant/resource |
| T35 | Data plane gọi endpoint control plane nhờ service key chung | Bị chặn theo quyền workload |
| T36 | Cùng action qua API đơn, batch, admin và worker | Không tồn tại đường bypass yêu cầu quyền |

Đây là **kế hoạch test**, chưa phải kết quả chạy. Đối với test nguy hiểm, sử dụng môi trường được phép và dữ liệu giả lập; không kích hoạt purge, rotate, payment hoặc admin mutation trên production để “thử cho biết”.

### 17.2. Kiểm thử hành vi, không chỉ kiểm tra tên hàm

~~~python
# Pseudocode để định hướng kiểm thử; không phải test đã chạy.
before = snapshot_observable_state(
    database=True, queue=True, storage=True, external_calls=True
)

result = call_api_as(
    principal="tenant_A_viewer",
    operation="previewTenantPurge",
    tenant="A",
)

after = snapshot_observable_state(
    database=True, queue=True, storage=True, external_calls=True
)

assert result.is_preview
assert no_destructive_business_change(before, after)
assert no_purge_job_enqueued(before, after)

denied = call_api_as(
    principal="tenant_A_viewer",
    operation="executeApprovedTenantPurge",
    tenant="A",
)
assert denied.is_denied
assert no_forbidden_destructive_effect()
~~~

**Lưu ý:** việc hệ thống ghi audit hoặc cập nhật metric có thể là side effect phụ trợ hợp lệ cho preview nếu hợp đồng cho phép; test phải xác định **loại thay đổi bị cấm** thay vì đòi database/log tuyệt đối bất biến.

### 17.3. Differential test cho API trước và sau refactor

Khi thay tên hoặc tách hàm:

1. Liệt kê đường gọi hiện tại (REST, RPC, SDK, batch, queue, admin).
2. Với mỗi principal và action, xác định kết quả **ALLOW/DENY** theo policy.
3. So sánh side effect mới và cũ với hợp đồng; không mặc định legacy luôn đúng.
4. Kiểm tra alias, default flag và mapping HTTP method.
5. Test khi role/tenant thay đổi, token hết hạn, policy lỗi và job replay.

Mục tiêu là ngăn refactor chỉ **đổi tên bề ngoài** nhưng vô tình giữ nguyên đường nguy hiểm hoặc làm rộng quyền.

## 18. Bài tập tình huống: API quản trị khóa tài khoản trong SaaS

Một SaaS đa tenant có endpoint và SDK:

~~~text
GET  /users/{id}/refresh
POST /users/{id}/update
POST /tenants/{tenant_id}/cleanup
POST /sync
GET  /exports/{id}/download

SDK:
  user.refresh()
  users.update(user_id, patch)
  tenants.cleanup(tenant_id, force=false)
  integrations.sync(config)
  exports.getDownloadUrl(job_id)
~~~

Implementation hiện tại:

- `refresh` thu hồi các phiên đang hoạt động, rotate credential và gửi email.
- `update` nhận `role`; caller có quyền sửa hồ sơ có thể gửi `role=tenant_admin`.
- `cleanup` xóa user đã khóa cùng toàn bộ tệp của tenant nếu `force=true`; quyền chỉ yêu cầu admin thường.
- `sync` tải dữ liệu PII đến một CRM do caller đưa URL, không kiểm tra quyền chia sẻ hoặc đích.
- `getDownloadUrl` tạo presigned URL 24 giờ ngay cả khi user thiếu quyền export/download.
- Worker xử lý `cleanup` nhận `tenant_id` trong queue, dùng credential có quyền xóa mọi tenant.
- Khi policy service không phản hồi, hệ thống dùng `allow=True` để tránh lỗi giao diện.

### 18.1. Yêu cầu

1. Tìm **tối thiểu tám điểm** mà tên API hoặc hợp đồng đang che giấu rủi ro.
2. Đề xuất bộ tên mới phù hợp với hành vi **read/rotate/grant/purge/export**.
3. Tách action policy và phân loại quyền cho user, admin tenant, operator bảo mật.
4. Thiết kế một workflow **preview → approve (nếu cần) → execute** cho thao tác purge tenant.
5. Định nghĩa contract của `getDownloadUrl` khi tạo bearer capability.
6. Viết **sáu test âm tính**, hai test lỗi dependency và một test đồng thời.
7. Nêu bằng chứng phải có trước khi triển khai đổi tên, bảo đảm endpoint/SDK cũ không còn bypass.

### 18.2. Gợi ý lời giải

**Điểm bất hợp lý:** GET thực thi rotate/revoke; `refresh` không nêu rủi ro; `update` gộp sửa hồ sơ với cấp role; `cleanup` che giấu xóa file; `force` mở scope ngoài quyền; `sync` chuyển PII tới URL không đáng tin, có thể có nguy cơ SSRF; `getDownloadUrl` phát capability mà không kiểm tra quyền; worker tin `tenant_id` tự khai và dùng global credential; fail-open ở policy timeout.

**Tên/hợp đồng đề xuất:**

| Cũ | Mới hoặc cách tách | Quyền tương ứng |
|---|---|---|
| `GET /users/{id}/refresh` | `POST /users/{id}/credential-rotations` và/hoặc `POST /users/{id}/session-revocations` | `credential:rotate`, `session:revoke` |
| `POST /users/{id}/update` | `PATCH /users/{id}/profile`; role grant qua operation riêng | `user:update_profile`, `role:grant` |
| `POST /tenants/{id}/cleanup` | `previewTenantPurge` / `executeApprovedTenantPurge` | `tenant:purge_preview`, `tenant:purge_execute` |
| `POST /sync` | `exportApprovedCustomerDataToCrm` | `customer:export_to_integration` |
| `getDownloadUrl` | `issueScopedExportDownloadLink` | `export:download` và điều kiện capability |

**Workflow purge:** preview xác định scope và revision không xóa dữ liệu; approve (nếu chính sách yêu cầu) ghi danh tính/plan/version; execute xác minh lại quyền, plan và scope, tạo job có idempotency; worker chỉ dùng job record có thẩm quyền và IAM giới hạn. Tài nguyên được đổi sau preview phải dẫn tới conflict/re-review theo contract.

**Bộ test mẫu:** user chỉ sửa profile không cấp được admin; viewer không rotate credential; admin tenant A không purge B; `force=true` không bỏ approval; export data không gửi tới URL chưa được phép; user không có download grant không được cấp URL. Test policy timeout không fail-open, test storage/IAM lỗi không fallback admin, test hai purge job đồng thời không vượt phạm vi/nhân đôi side effect.

**Kết luận bài tập:** đổi tên sẽ giúp caller và reviewer nhận diện tác động, nhưng **chỉ là bước đầu**. Sự an toàn đòi quyền theo action/resource, trạng thái, precondition, hạn quyền, side-effect contract, workload IAM và phép thử trên đường API cũ lẫn mới.

## 19. Quy trình review và phát hành API mang rủi ro

### 19.1. Trước khi triển khai

Một nhóm thiết kế có thể áp dụng các bước:

1. **Inventory** các operation có đọc nhạy cảm, mutation, delete, publish, grant, rotate, external call.
2. Với mỗi operation, ghi **tên, side effect, scope, quyền và kết quả lỗi**.
3. Kiểm tra tên nào nói “read/validate/preview” nhưng triển khai tạo mutation trái kỳ vọng.
4. Xác định nơi action thay đổi **mức đặc quyền hoặc audience**.
5. Tách API hoặc thêm contract khi có nhiều nhánh mang quyền khác nhau.
6. Phân quyền theo object/action, giảm capability cấp cho service/workload.
7. Chọn precondition, idempotency, approval và audit theo rủi ro thực tế.
8. Test request hợp lệ, bất hợp lệ, lỗi policy, concurrency, retry và đường legacy.
9. Kiểm tra configuration hiệu lực ở gateway, worker, DB, storage và audit.
10. Ghi ADR, người sở hữu operation và rủi ro còn lại trước deploy.

### 19.2. Review checklist cho pull request

| Câu hỏi | Nếu câu trả lời là “có” |
|---|---|
| API `get/preview/validate` mới có ghi dữ liệu nghiệp vụ? | Giải thích, xem xét đổi tên/tách chức năng, thêm test side effect |
| Một endpoint nhận flag `force/all/recursive/skip`? | Review quyền riêng, default và giới hạn phạm vi |
| Operation có thể xóa/hủy/rotate/publish? | Cần contract về hậu quả, TTL/approval/rollback và audit |
| Code mới phát event, gửi webhook hoặc thanh toán? | Nêu external side effects, idempotency và failure mode |
| API dùng service role có quyền rộng? | Kiểm tra object-level authorization, giới hạn workload/data |
| Kết quả có thể được cache hoặc xuất file? | Kiểm tra quyền tại read/download, cache scope và dữ liệu nhạy cảm |
| API được đổi tên hoặc thay semantics? | Kiểm tra versioning, client migration và legacy bypass |
| Khi lỗi dependency, có fallback? | Chứng minh fallback không tăng quyền hoặc side effect |

### 19.3. Vận hành và giám sát

Những sự kiện cần theo dõi tùy tính nhạy cảm:

- Ai gọi API purge/rotate/grant/publish/export trên resource nào?
- Số lượng/tập tài nguyên dự kiến và thực tế bị ảnh hưởng.
- Tỷ lệ lỗi conflict, stale approval, idempotency mismatch, policy timeout.
- Thay đổi role, credential, retention, external destination.
- Truy cập đường legacy, retry/replay bất thường và công cụ vận hành dùng quyền cao.

Audit phải giúp kiểm tra **ý định – quyền – tác động thực tế**, không ghi raw token, secret, presigned URL hoặc dữ liệu PII không cần thiết.

## 20. Checklist: tên API có thể hiện đúng mức nguy hiểm?

- [ ] Tên API thể hiện đúng động từ nghiệp vụ và tài nguyên chịu tác động.
- [ ] Đã phân loại read/inspect, validate/preview, create/update, publish, destructive và privileged operation.
- [ ] Không có API mang ngữ nghĩa chỉ đọc nhưng thực thi mutation nghiệp vụ trái hợp đồng.
- [ ] Các hành động xóa, purge, grant, revoke, rotate, transfer, publish không ẩn trong helper cấp quyền thấp.
- [ ] Hợp đồng nêu side effect trực tiếp/gián tiếp, hậu quả, reversibility và external effects.
- [ ] HTTP method phản ánh semantics; GET/HEAD không bị dùng làm lệnh thay đổi trạng thái.
- [ ] Đã phân biệt safe, idempotent và authorization; không dùng một khái niệm thay cho khái niệm khác.
- [ ] API có action policy riêng và object/tenant scope từ nguồn đáng tin.
- [ ] Một scope `read` không tự cho quyền `export/update/publish/delete`.
- [ ] Các flag `force/all/recursive/skip` không làm tăng quyền hoặc tác động ngoài phạm vi đã cấp.
- [ ] Default an toàn khi thiếu tenant, target, approval hoặc precondition.
- [ ] Với hành động rủi ro cao, có preview/plan/approval khi cần và execute kiểm tra lại quyền, scope, revision.
- [ ] Chặn TOCTOU giữa preview và execute theo contract.
- [ ] Retry/idempotency phù hợp với side effect ở DB, queue, storage và hệ thống ngoài.
- [ ] Async API phân biệt request/execute/status/retry/download và không báo hoàn tất giả.
- [ ] Client/read-only module không được tiêm quyền destructive/control-plane không cần thiết.
- [ ] Workload IAM, database và object storage giới hạn hậu quả nếu service bị chiếm.
- [ ] Có xử lý fail-secure khi policy, token, storage hoặc approval service lỗi.
- [ ] Có test quyền âm tính và test side effect với dữ liệu giả lập trước release.
- [ ] Endpoint, SDK, worker, admin script và phiên bản legacy đều tuân thủ chính sách mới.
- [ ] Có owner, tài liệu action/resource, audit, migration plan và bằng chứng runtime.

**Kết luận:** **Tên API thể hiện mức nguy hiểm** không có nghĩa đặt những từ “đáng sợ” vào mọi phương thức. Đó là làm cho **tác động nghiệp vụ, phạm vi quyền và hậu quả bảo mật của một lời gọi trở nên rõ ràng**, nhất là nơi code bước qua trust boundary. Hãy chọn tên trung thực, tách hành động read/preview khỏi commit/destructive khi cần, định nghĩa hợp đồng về quyền và side effect, giảm đặc quyền ở từng tầng và kiểm tra cả đường lỗi, retry, batch lẫn legacy. Khi **tên, hợp đồng, enforcement và hành vi thực tế khớp nhau**, clear abstractions mới giúp lập trình viên không vô tình biến một lời gọi tưởng bình thường thành một hành động nguy hiểm.
