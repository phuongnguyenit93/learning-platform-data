# Tách decision khỏi enforcement

Một hệ thống SaaS đã có dịch vụ phân quyền dùng chung. Khi người dùng tenant A yêu cầu tải báo cáo tenant B, dịch vụ này trả lời **DENY**. Tuy nhiên, API tạo job vẫn tiếp tục vì code xử lý nhầm phản hồi lỗi là “không có chính sách đặc biệt”; worker dùng quyền database rộng và xuất dữ liệu của B. **Quyết định từ chối đã đúng, nhưng việc thực thi lại sai.** Đây là một ví dụ cho thấy chỉ có một policy engine tốt không đủ nếu điểm áp dụng quyết định bảo mật không được thiết kế rõ ràng.

Trong chương **Modularity và layering**, việc **tách decision khỏi enforcement** là thiết kế phân biệt hai trách nhiệm:

- **Decision (ra quyết định):** xác định một chủ thể có được thực hiện hành động cụ thể trên tài nguyên cụ thể, trong ngữ cảnh cụ thể hay không.
- **Enforcement (thực thi quyết định):** bảo đảm hành động chỉ diễn ra trong đúng phạm vi đã được cho phép, và bị chặn khi bị từ chối hoặc khi không thể xác minh đủ điều kiện.

Tách trách nhiệm giúp chính sách nhất quán, dễ kiểm thử và thay đổi mà không sao chép logic khắp ứng dụng. Nhưng **tách module không được tạo kẽ hở**: điểm enforcement phải xuất hiện ở mọi đường có thể gây tác động, không được tin dữ liệu caller tự khai và phải từ chối an toàn khi không có quyết định hợp lệ.

Bài học thuộc phạm vi **Secure Design Principles**: vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi bảo vệ hệ thống, phân tích ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai.

## 1. Decision và enforcement trả lời hai câu hỏi khác nhau

Giả sử user U muốn tải hóa đơn X.

**Decision** cần trả lời: user U trong tenant T, với vai trò/quan hệ/quyền hiện tại, có được thực hiện hành động invoice.download đối với hóa đơn X, ở trạng thái S, lúc này hay không?

**Enforcement** cần làm cho kết quả đó có hiệu lực: API không trả file nếu DENY, không tạo URL tải trước khi ALLOW, truy vấn hoặc object storage không vượt phạm vi X/T, và đường tải trực tiếp không thể bỏ qua kiểm tra.

Nếu hai phần bị trộn hoàn toàn trong từng controller, mỗi đội có thể tự viết một biến thể chính sách. Nếu hai phần bị tách nhưng chỉ có decision mà không ai buộc phải tuân thủ, hệ thống vẫn thất bại. **Đúng hướng là tách trách nhiệm, giữ hợp đồng rõ và bảo đảm enforcement không thể bị bypass.**

### 1.1. Ví dụ cùng quyết định, nhiều nơi thực thi

Một chính sách “chỉ người được phân công mới xem hóa đơn” có thể được áp dụng khi:

1. REST API trả JSON.
2. API sinh PDF.
3. GraphQL resolver trả danh sách hóa đơn.
4. Worker tạo file export.
5. API cấp URL tải kết quả.
6. Search endpoint trả snippet hoặc tổng số kết quả.

Các đường này có thể dùng **cùng quy tắc quyền** hoặc quy tắc tương đương theo nghiệp vụ, nhưng mỗi nơi cần **enforcement phù hợp với tác động thực**. Một chỗ trả ALLOW không tự cấp quyền cho mọi đường còn lại.

### 1.2. Ví dụ sai thường gặp

Một controller gọi service phân quyền rồi để tầng khác bỏ qua kết quả:

~~~typescript
// KHÔNG AN TOÀN: gọi PDP chỉ để log, không chặn side effect.
async function exportInvoice(ctx: Context, invoiceId: string) {
  const decision = await policy.evaluate(ctx.userId, "invoice.export", invoiceId);
  logger.info({ decision });
  const file = await adminDb.exportInvoice(invoiceId);
  return storage.publish(file);
}
~~~

Trong tình huống này, policy.evaluate có thể hoàn toàn chính xác nhưng hệ thống vẫn lộ dữ liệu. Trách nhiệm quan trọng nhất của enforcement là **không cho operation vượt qua nếu chưa có ALLOW còn hiệu lực**.

## 2. Bốn vai trò trong kiến trúc policy

Các mô hình quản lý truy cập thường phân biệt những vai trò sau:

| Vai trò | Tên thường dùng | Trách nhiệm | Ví dụ |
|---|---|---|---|
| **Điểm quyết định chính sách** | PDP – Policy Decision Point | Đánh giá quy tắc và dữ liệu ngữ cảnh để trả ALLOW, DENY hoặc trạng thái chưa thể quyết định. | Authorization engine đánh giá user, tenant, action, resource. |
| **Điểm thực thi chính sách** | PEP – Policy Enforcement Point | Chặn hoặc cho phép hành động theo quyết định; áp dụng giới hạn và nghĩa vụ kèm theo. | API handler, download broker, consumer, DB policy. |
| **Nguồn thông tin chính sách** | PIP – Policy Information Point | Cung cấp thuộc tính đáng tin như role, quan hệ, resource owner, trạng thái và tenant. | Identity directory, DB metadata, nhóm, trạng thái phê duyệt. |
| **Điểm quản trị chính sách** | PAP – Policy Administration Point | Tạo, duyệt, phiên bản hóa và triển khai quy tắc; quản lý ai được sửa chính sách. | Policy-as-code repository, admin workflow, change approval. |

Tên PDP/PEP/PIP/PAP hữu ích để chia trách nhiệm, không bắt buộc ứng dụng phải có bốn microservice độc lập. Một monolith vẫn có thể có **module ra quyết định riêng và module thực thi riêng**; một policy engine nhúng trong service vẫn có ranh giới logic nếu hợp đồng rõ và kiểm thử được.

### 2.1. Ai sở hữu điều gì?

- **Security/policy owner** chịu trách nhiệm ngữ nghĩa quyền và các trường hợp biên, cùng product owner khi quy tắc gắn chặt nghiệp vụ.
- **API/worker owner** bảo đảm PEP được gọi, quyết định được thực thi và không có đường side effect trước ALLOW.
- **Data owner** xác định metadata tin cậy, quyền trên hàng/trường và ranh giới tenant.
- **Platform owner** bảo vệ identity, kênh PDP–PEP, IAM, chính sách mạng, cache và lỗi hạ tầng.
- **Operations/security reviewer** đánh giá thay đổi policy, audit, thử nghiệm lỗi và đường khẩn cấp.

Không nên giả định “vì PDP do đội security xây nên các service không cần kiểm tra gì nữa”. Mỗi PEP vẫn có trách nhiệm bảo vệ tài nguyên mà nó sử dụng.

## 3. Tách trách nhiệm không nhất thiết tách tiến trình

Có ba cách phổ biến:

| Kiểu tổ chức | Đặc điểm | Ưu điểm | Rủi ro cần kiểm soát |
|---|---|---|---|
| **Library/engine nhúng** | PDP chạy trong cùng tiến trình với API/worker; PEP là code gọi và thực thi. | Độ trễ thấp, ít phụ thuộc mạng, dễ chạy offline. | Policy version không đồng nhất; bypass qua entry point khác; khó quản lý cập nhật. |
| **PDP tập trung qua API** | Nhiều service gọi một authorization service. | Chính sách/quyết định nhất quán, quan sát tập trung. | Độ trễ, dependency chung, cache, cấu hình trust, đường fallback fail-open. |
| **Hybrid** | Policy bundle/engine phân phối đến từng service, có nguồn quản trị chung. | Giảm network hop, có thể thống nhất chính sách và chạy cục bộ. | Phải quản lý version, thời điểm hiệu lực, signature/provenance và thu hồi. |

**Một hệ thống không an toàn hơn chỉ vì có thêm hop mạng.** Chọn cách tổ chức theo threat model, hiệu năng, sẵn sàng và yêu cầu cập nhật quyền; điều quan trọng là PEP thực thi đúng quyết định, với dữ liệu đáng tin và phạm vi rõ.

### 3.1. Modular hóa tránh hai cực đoan

- **Sao chép mọi điều kiện quyền vào từng controller:** dễ lệch quy tắc và khó audit.
- **Đẩy mọi thứ vào một service “doEverything” quyền admin:** tạo confused deputy và blast radius lớn.

Giải pháp thường là **hợp đồng policy thống nhất + PEP đặt gần điểm sử dụng + quyền hạ tầng giới hạn**, không bắt buộc tập trung mọi dữ liệu và mọi side effect vào một thành phần mạnh duy nhất.

## 4. Các ranh giới tin cậy quanh quyết định

Một request đi qua nhiều vùng tin cậy, và không phải thuộc tính nào trong request cũng đáng tin.

~~~mermaid
flowchart LR
    U["User / client không tin cậy"] --> GW["Gateway: xác thực token"]
    GW --> API["Invoice API: PEP"]
    API --> PDP["Authorization engine: PDP"]
    PDP --> PIP["PIP: role, group, owner, tenant, state"]
    API --> DB[("DB: role và query hạn quyền")]
    API --> ST[("Private object storage")]
    PDP --> LOG[("Decision audit")]
    API --> LOG
    PAP["PAP: policy review / version"] --> PDP
    API -. "Không side effect nếu chưa ALLOW" .-> DB
~~~

**Các ranh giới cần xác minh:**

1. **Client → Gateway:** user/tenant/action không được suy ra từ header tự khai. Token cần được xác minh chữ ký, issuer, audience, hạn hiệu lực và các điều kiện thích hợp.
2. **Gateway → API:** ngữ cảnh danh tính phải có nguồn rõ; API không tin header nội bộ khi có đường bypass qua mạng.
3. **API → PDP:** request decision phải mô tả đúng subject, action, resource, tenant và context, không cho caller tự chọn danh tính có quyền cao.
4. **PDP → PIP:** dữ liệu policy sử dụng phải có nguồn có thẩm quyền; không lấy trạng thái approved từ body do user gửi.
5. **PDP → API:** phản hồi cần tính toàn vẹn, gắn với đúng request, được diễn giải theo enum/trạng thái chặt chẽ.
6. **API → DB/storage/downstream:** ngay cả sau ALLOW, PEP không được thực hiện quyền rộng hơn action/resource đã phê duyệt.
7. **PAP → PDP:** người được sửa policy có thể gián tiếp cấp quyền; phải giới hạn và audit thay đổi.

### 4.1. Authentication không phải authorization

**Authentication (xác thực)** xác định caller là ai. **Authorization (phân quyền)** quyết định caller đó có quyền với tài nguyên và thao tác cụ thể hay không.

Một gateway xác thực thành công chưa đủ cho PEP tải báo cáo của tenant B. Một token access có chữ ký hợp lệ nhưng sai audience vẫn phải bị từ chối bởi API nhận; một claim role do client truyền không tự trở thành quyền có hiệu lực.

### 4.2. Quyền kỹ thuật không tự chứng minh quyền nghiệp vụ

Worker có IAM permission đọc bucket chỉ chứng minh **khả năng kỹ thuật** được nền tảng cấp. Nó không chứng minh một user cụ thể được phép xuất hóa đơn hoặc xem tất cả trường trong báo cáo. Cần kết hợp kiểm tra nghiệp vụ với quyền hạ tầng tối thiểu; đây là defense in depth.

## 5. Thiết kế hợp đồng decision rõ ràng

Một lỗi thường gặp là PDP trả một boolean đơn giản nhưng PEP không biết boolean đó áp dụng cho **tài nguyên, hành động, ngữ cảnh và khoảng thời gian nào**.

Một hợp đồng minh họa:

~~~json
{
  "decisionId": "dec-89051",
  "effect": "ALLOW",
  "subject": "user-42",
  "action": "invoice.downloadPdf",
  "resource": "invoice-714",
  "tenant": "tenant-a",
  "context": {
    "requesterSession": "sess-91",
    "resourceVersion": 12
  },
  "policyVersion": "pol-2026-12-03.1",
  "validUntil": "2026-12-03T03:30:00Z",
  "obligations": {
    "fieldSet": "approved-full-pdf",
    "maxDownloads": 1
  }
}
~~~

Đây là **định dạng khái niệm**, không phải chuẩn bắt buộc. Hệ thống có thể dùng contract nhỏ hơn; nhiều quyết định không nên trả thông tin subject/metadata nhạy cảm thừa. Tính an toàn đến từ **sự liên kết thực tế** giữa request, policy, decision và cách sử dụng, chứ không phải chỉ có các trường JSON này.

### 5.1. Tập trạng thái tối thiểu

- **ALLOW:** điều kiện được cho phép đã thỏa, trong phạm vi quyết định.
- **DENY:** chính sách từ chối hành động.
- **INDETERMINATE/ERROR:** thiếu dữ liệu, lỗi policy, timeout hoặc không thể đánh giá đáng tin.
- **NOT_APPLICABLE:** trong một số engine, không có policy thích hợp; cách kết hợp phải được thiết kế rõ.

**Quy tắc cho tác vụ nhạy cảm:** chỉ thực hiện khi ALLOW hợp lệ, các điều kiện đi kèm đã được đáp ứng và caller đúng ngữ cảnh. Không chuyển INDETERMINATE, ERROR hoặc NOT_APPLICABLE thành ALLOW vì lý do tiện lợi.

### 5.2. Decision không phải bearer token mặc định

Một response chứa “ALLOW” không tự nhiên là credential có thể chuyển từ request này sang request khác. Nếu kiến trúc sử dụng quyết định hoặc capability được ký để tái sử dụng, cần ràng buộc subject, action, resource, audience, TTL, policy version hoặc điều kiện tương ứng; kiểm tra tính toàn vẹn, thu hồi và chống replay theo threat model.

Không cho caller gửi một JSON có effect = ALLOW rồi để PEP tin như phản hồi từ PDP. **Nguồn decision phải được xác thực tại ranh giới tin cậy**.

### 5.3. Obligations và restrictions phải được thực thi

Một số PDP có thể trả **obligations** (yêu cầu bắt buộc) hoặc **advice** (khuyến nghị) như:

- Chỉ trả trường không nhạy cảm hoặc che một số field.
- Giới hạn tổng số bản ghi, số lần download hoặc TTL của URL.
- Yêu cầu MFA, phê duyệt thứ hai hoặc trạng thái nghiệp vụ cụ thể.
- Ghi audit theo chính sách trước/sau khi thực thi.

Nếu PEP không thể thực hiện một obligation **bắt buộc**, không được trả toàn bộ dữ liệu chỉ vì effect = ALLOW. Nên coi quyết định chưa đủ điều kiện cho đến khi các yêu cầu bắt buộc được thực thi hoặc trả lỗi phù hợp. Đừng nhầm advice tùy chọn với điều kiện bảo mật bắt buộc.

## 6. Ngữ cảnh đầu vào cho PDP phải có nguồn đáng tin

PDP chỉ quyết định tốt khi thông tin đưa vào đúng. **Garbage in, policy out**: một policy chính xác vẫn có thể bị vượt nếu client tự chọn role, tenant hoặc resource owner.

| Thuộc tính | Nguồn đáng tin điển hình | Dữ liệu không nên tin như bằng chứng duy nhất |
|---|---|---|
| **subjectId** | Phiên/token đã xác minh bởi phía server. | Header X-User-Id hoặc body do client tự khai. |
| **tenantId của caller** | Membership/claims hợp lệ và ngữ cảnh server kiểm chứng. | Query parameter tenant=... mà không kiểm tra. |
| **action** | Operation hiện đang được PEP xử lý. | Chuỗi action do client tùy ý yêu cầu ở API tổng quát. |
| **resource owner/tenant** | Metadata từ DB hoặc nguồn tài nguyên có thẩm quyền. | Owner và tenant do caller đưa trong payload. |
| **role/group** | Identity directory, role store hoặc token claims còn hiệu lực theo policy. | “isAdmin=true” trong request. |
| **state/version** | Bản ghi giao dịch và trạng thái có thẩm quyền. | “approved=true” do caller/worker tự khai. |
| **môi trường và workload** | Identity/config xác thực từ nền tảng. | Tên service/host do caller điền. |
| **thời gian và độ mới** | Thời gian được tin cậy và chính sách TTL/revoke. | Thời gian do client gửi để gia hạn quyết định. |

### 6.1. ABAC, RBAC và ReBAC có thể cùng tồn tại

- **RBAC (role-based):** quản trị viên tenant có thể xem màn hình quản lý thành viên.
- **ABAC (attribute-based):** nhân viên được xem hóa đơn khi tenant khớp, dữ liệu đúng trạng thái và được phân công.
- **ReBAC (relationship-based):** user có quan hệ owner/member/editor với đối tượng hoặc thư mục.

Kiến trúc PDP nên chọn mô hình phù hợp nghiệp vụ. PEP không cần tự cài đặt lại mọi quy tắc, nhưng phải **truyền đúng đối tượng và kiểm soát output thực tế**.

### 6.2. Đọc metadata để quyết định khác với tiết lộ dữ liệu

PEP có thể cần metadata từ DB trước khi xin decision (tenantId, ownerId, state). Nếu metadata nhạy cảm, chỉ đọc những thuộc tính tối thiểu cần thiết bằng tài khoản được phép và **không trả metadata cho client trước ALLOW**. Một request bị từ chối vẫn có thể gây truy vấn phục vụ quyết định mà không đồng nghĩa được phép xuất nội dung hóa đơn.

## 7. PEP phải đặt ở tất cả đường có thể sử dụng tài nguyên

Một PDP tập trung không có giá trị nếu PEP chỉ xuất hiện ở một route. Hãy kiểm kê đường đi:

| Đường | PEP nên thực thi gì? | Rủi ro nếu bỏ sót |
|---|---|---|
| **REST/GraphQL/gRPC** | Xác thực caller, xin decision action/resource và giới hạn response. | API phiên bản khác hoặc nested resolver làm lộ dữ liệu. |
| **Bulk/list/search** | Quyền trên tập tài nguyên, bộ lọc dữ liệu và metadata/trường phù hợp. | Một endpoint list trả record ngoài quyền dù detail bị chặn. |
| **Queue/worker** | Xác minh nguồn job, quyền thao tác, trạng thái/phiên bản và tác động. | Producer ít quyền mượn identity mạnh của worker. |
| **File export/download** | Cấp job/URL trong phạm vi, kiểm tra quyền tải theo policy. | URL hoặc jobId trở thành đường bypass API chính. |
| **Storage/CDN/cache** | Mặc định private, ACL/context/cache key đúng, TTL hợp lý. | Dữ liệu riêng của user A được trả cho B. |
| **Admin/support/CI-CD** | Quyền quản trị và phê duyệt theo phạm vi; audit. | Đường hỗ trợ thay role hoặc deploy bỏ kiểm soát. |
| **Webhook/plugin** | Xác thực nguồn, action/resource và dữ liệu không tin cậy. | Plugin hoặc webhook trở thành confused deputy. |

### 7.1. Một PEP duy nhất có thể bị đi vòng

Ví dụ gateway đã kiểm tra quyền, nhưng backend cho truy cập trực tiếp từ mạng nội bộ hoặc worker đọc DB dưới service account superuser. Kẻ tấn công không cần thắng gateway nếu tìm được đường khác.

Đặt PEP tại **điểm gần side effect** có thể hạn chế: API tại điểm đọc, worker trước khi thực thi, download broker trước khi cấp URL, DB role/RLS tại truy vấn và IAM tại external API/KMS. Đây không phải khuyến nghị nhân bản toàn bộ business policy ở mọi lớp; các lớp cần kiểm soát bổ trợ, đủ độc lập để giảm lỗi chung.

### 7.2. Complete mediation và non-bypassability

**Complete mediation** yêu cầu mọi đường truy cập cần có kiểm soát quyền phù hợp. **Non-bypassability** yêu cầu không thể dùng một đường phụ để né kiểm soát đó. **Tách PDP/PEP** hỗ trợ hai yêu cầu bằng giao diện rõ, nhưng không tự tạo được chúng; cần bản đồ mọi entry point và bài kiểm thử đường phụ.

## 8. Case study: SaaS hóa đơn nhiều tenant

Một hệ thống có:

- User A là người xem thuộc tenant A, được tải Invoice A-101.
- User B thuộc tenant B, sở hữu Invoice B-201.
- User A biết ID của B-201 qua liên kết bị gửi nhầm hoặc log.
- Invoice API hỗ trợ JSON, PDF, export hàng loạt và job bất đồng bộ.

**Bất biến:** user A không được đọc dữ liệu hoặc tải file thuộc B, dù ID chính xác hay route được biết.

### 8.1. Thiết kế yếu: vừa phân quyền vừa thực thi ngẫu hứng

~~~typescript
// KHÔNG AN TOÀN: mỗi route tự điều kiện, PDF quên kiểm tra.
async function getInvoice(ctx: Session, id: string) {
  const invoice = await db.invoices.find(id);
  if (invoice.tenantId !== ctx.tenantId) return { status: 403 };
  return { status: 200, body: invoice };
}

async function getInvoicePdf(ctx: Session, id: string) {
  if (!ctx.userId) return { status: 401 };
  return { status: 200, body: await pdfArchive.fetchByInvoiceId(id) };
}
~~~

Ở đây route JSON kiểm tra tenant, route PDF chỉ kiểm tra đăng nhập. Nếu thêm GraphQL hoặc export, nhóm phát triển phải tự nhớ và sao chép logic. Đây là dấu hiệu cần modular hóa decision và đặt enforcement có chủ đích ở từng đường.

### 8.2. Mô hình PEP gọi PDP

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Invoice API - PEP
    participant DB as Resource metadata / DB
    participant PDP as Authorization PDP
    participant S as Private PDF storage

    U->>API: GET /invoices/B-201/pdf
    API->>API: Xác thực session, lấy subject/tenant đáng tin
    API->>DB: Lấy metadata tối thiểu B-201
    DB-->>API: resourceTenant=B, state/version
    API->>PDP: evaluate(user=A, action=downloadPdf, resource=B-201)
    PDP-->>API: DENY
    API-->>U: 403 hoặc 404 theo chính sách
    Note over API,S: Không cấp URL và không xuất file trước ALLOW
~~~

Khi user A yêu cầu A-101 hợp lệ, PDP có thể trả ALLOW kèm điều kiện hạn chế trường hoặc giới hạn tải; PEP phải áp dụng đúng điều kiện đó.

### 8.3. PEP minh họa ở TypeScript

~~~typescript
type Effect = "ALLOW" | "DENY" | "INDETERMINATE";
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

async function downloadInvoicePdf(
  principal: VerifiedPrincipal,
  invoiceId: string
) {
  if (!validInvoiceId(invoiceId)) return { status: 400 };

  // Chỉ metadata tối thiểu; không trả nội dung cho caller trước ALLOW.
  const invoice = await invoiceRepo.getAuthorizationMetadata(invoiceId);
  if (!invoice) return { status: 404 };

  const decision = await authorization.evaluate({
    subjectId: principal.userId,
    action: "invoice.downloadPdf",
    resource: {
      id: invoice.id,
      tenantId: invoice.tenantId,
      ownerId: invoice.ownerId,
      version: invoice.version
    },
    context: {
      callerTenantId: principal.tenantId,
      sessionId: principal.sessionId
    }
  });

  if (decision.effect === "DENY") return { status: 404 };
  if (decision.effect !== "ALLOW") return { status: 503 };

  // Fail secure nếu PEP không thực hiện được điều kiện bắt buộc.
  if (!supportsMandatoryObligations(decision.obligations)) {
    return { status: 503 };
  }

  // Không cho đường đọc vượt tenant, object hay field của decision.
  const pdf = await invoicePdfStore.readApproved({
    invoiceId: invoice.id,
    tenantId: principal.tenantId,
    allowedRepresentation: "approved-pdf",
    expectedVersion: invoice.version
  });

  if (!pdf) return { status: 404 };
  await audit.recordAuthorizedDownload(principal, invoice.id, decision);
  return { status: 200, body: pdf };
}
~~~

**Đây là mã minh họa, chưa phải code production.** Cần xử lý ngoại lệ PDP, xác thực kênh/hợp đồng, chuẩn hóa nghĩa vụ, response streaming, audit failure theo chính sách và đặc biệt **độ nhất quán giữa resource version khi quyết định và lúc đọc file**. Nếu invoice có thể đổi hoặc quyền bị thu hồi trong khoảng đó, PEP cần dùng kiểm soát transaction/phiên bản hoặc cơ chế thu hồi phù hợp.

### 8.4. Kết quả từ chối cần đúng tác động

Trả 403/404 không tự chứng minh an toàn nếu trước đó đã tạo file PDF, gửi email, ghi queue hoặc cấp URL có thể tải. Với endpoint download và export, test phải quan sát **đã có side effect nào chưa**, file nào đã được tạo và credential nào được cấp.

## 9. Tách decision khỏi enforcement trong tác vụ bất đồng bộ

Trong hệ thống nhiều service, tác vụ nhạy cảm có thể được tạo hôm nay và xử lý sau vài phút hoặc vài ngày. Decision tại API lúc tạo job và enforcement khi worker dùng dữ liệu là **hai thời điểm khác nhau**.

### 9.1. Ví dụ export job

~~~mermaid
flowchart LR
    U["User"] --> API["API PEP: được tạo job?"]
    API --> REG[("Job registry: requester, scope, version, expiry")]
    REG --> Q["Queue chỉ mang jobId"]
    Q --> W["Worker PEP: được thực hiện?"]
    W --> PDP["PDP / nguồn trạng thái có thẩm quyền"]
    W --> DB[("DB role giới hạn")]
    W --> OUT[("Output private")]
    U --> D["Download PEP: còn được tải?"]
    D --> OUT
~~~

**Ít nhất ba quyết định cần tách bạch:**

1. User có được **tạo yêu cầu export** lúc này không?
2. Worker có được **thực thi job** theo scope/version/phê duyệt khi lấy message không?
3. Caller có được **tải kết quả** vào thời điểm họ dùng URL hoặc API không?

Không nhất thiết mọi hệ thống phải kiểm tra lại quyền user ở cả ba bước theo cùng một quy tắc. Có sản phẩm dùng phê duyệt có hiệu lực theo thời hạn, có sản phẩm đòi quyền hiện tại, có sản phẩm tiếp tục tính toán nhưng chặn tải. **Phải chọn chính sách rõ, ghi vào thiết kế và kiểm thử**; không tự xem ALLOW ban đầu là vĩnh viễn.

### 9.2. Không để queue trở thành kênh bỏ PEP

Worker không nên tin trường requesterId, tenantId hoặc approved=true trong message như nguồn chứng thực. Một producer khác, DLQ replay hoặc operator có thể gửi message trực tiếp. Worker nên lấy job đã được server tạo, đối chiếu trạng thái, giới hạn quyền theo nghiệp vụ và xử lý idempotency.

Nếu workload ít quyền có thể publish “execute refund” lên queue của worker mạnh mà không cần phê duyệt, việc tách PDP ở HTTP API **không bảo vệ được đường consumer**.

### 9.3. Tránh lưu credential user lâu dài trong message

Raw access token được nhúng vào event có thể lộ cho subscriber, hết hạn hoặc có audience sai khi xử lý. Ưu tiên job record hoặc capability được thiết kế với scope, expiry và nguồn có thẩm quyền. Nếu dùng token exchange/delegation, phải xác định subject, audience, TTL, cách thu hồi và quyền thực tế của worker.

### 9.4. Retry và replay vẫn dùng policy

Event bị từ chối vì thiếu quyền không trở thành hợp lệ khi được gửi qua retry topic hoặc DLQ. Manual replay phải dùng **cùng điểm thực thi bảo mật** hoặc một quy trình override riêng được phê duyệt, không tạo cờ skipAuthorization do caller tự đặt.

## 10. TOCTOU: decision có thể đúng nhưng bị dùng sai thời điểm

**Time-of-check to time-of-use (TOCTOU)** là khoảng thời gian giữa việc kiểm tra điều kiện và hành động thực tế. Tách PDP/PEP thường làm khoảng cách này dễ nhìn thấy hơn.

Ví dụ:

1. User được duyệt hoàn tiền 1 triệu đồng cho giao dịch T ở version 5.
2. PDP trả ALLOW cho phiên bản và số tiền đó.
3. Trước khi worker gọi cổng thanh toán, request khác sửa số tiền thành 10 triệu.
4. Worker vẫn dùng ALLOW cũ nhưng thực thi trên version 6.

**Decision không còn ràng buộc với tác động được thực thi.**

### 10.1. Hướng bảo vệ

- Ràng buộc quyết định/phê duyệt với **resource ID, hành động, nội dung và version**.
- Tại điểm thực thi, kiểm tra state/version vẫn khớp; không tin trạng thái đã đọc quá lâu.
- Sử dụng giao dịch, conditional update hoặc optimistic locking khi phù hợp.
- Với external API, dùng operation ID, idempotency key và đối soát trạng thái khi timeout; không giả định DB transaction bao phủ cả cổng thanh toán.
- Định nghĩa rõ chính sách khi quyền hoặc trạng thái thay đổi giữa hai bước.

### 10.2. SQL conditional update là lớp bổ sung, không thay PDP

~~~sql
-- Mã minh họa: chỉ chuyển trạng thái khi đúng đối tượng,
-- đúng tenant, phiên bản và trạng thái đã phê duyệt.
UPDATE refund_requests
SET status = 'EXECUTING', version = version + 1
WHERE id = :refund_id
  AND tenant_id = :verified_tenant
  AND version = :expected_version
  AND status = 'APPROVED';
-- Phải kiểm tra số dòng cập nhật và xử lý 0 dòng = không được thực thi.
~~~

Truy vấn trên giúp **ràng buộc trạng thái** nhưng không tự chứng minh ai được hoàn tiền. PDP/logic nghiệp vụ vẫn cần quyết định authorization. Khi dùng RLS hoặc transaction, phải biết role/connection nào đang thực thi để không vô tình bỏ qua cơ chế dữ liệu.

## 11. Quyết định được cache: hiệu năng và thu hồi quyền

Việc gọi PDP qua mạng cho mọi thao tác có thể tăng độ trễ. Cache decision là một lựa chọn kỹ thuật, nhưng là nơi dễ làm một quyết định hợp lệ bị áp dụng **sai người hoặc sai bối cảnh**.

### 11.1. Cache key không chỉ có resource ID

~~~text
KHÔNG AN TOÀN:
  cache["invoice:714"] = ALLOW

Lỗi:
  A có quyền với invoice 714 -> cache ALLOW.
  B gọi cùng invoice 714 -> lấy ALLOW dù không có quyền.

ĐỊNH HƯỚNG:
  Decision key cần phản ánh subject, action, resource,
  tenant/context, policy version và những thuộc tính
  ảnh hưởng đến quyết định theo threat model.
~~~

Nếu quyền phụ thuộc vào owner, group membership, trạng thái giao dịch hoặc thời điểm, cache phải xét những yếu tố này hoặc không cache quyết định nhạy cảm. Không có một công thức cache key bất biến cho mọi loại policy.

### 11.2. TTL, policy version và revoke

Thiết kế cần trả lời:

- ALLOW có thể được sử dụng tối đa bao lâu?
- Khi user bị loại khỏi nhóm hoặc thu hồi quyền, cache được vô hiệu trong thời gian nào?
- Khi policy thay đổi, làm sao PEP biết decision cũ không còn hợp lệ?
- PDP không sẵn sàng thì có được dùng cache ALLOW còn hạn không? Với operation nào?
- Khi một tài nguyên chuyển tenant/owner, cache và quyết định dùng metadata cũ được xử lý ra sao?

**Yêu cầu thu hồi tức thời không tương thích với một cache ALLOW dài hạn không thể vô hiệu.** Với thao tác rủi ro cao, có thể cần truy vấn quyền còn hiệu lực hoặc dùng grant có hạn rất ngắn và khả năng revoke rõ ràng.

### 11.3. Không dùng cache chung làm kênh chuyển quyền

Một authorization cache dùng chung phải bảo vệ phân tách tenant, subject và dữ liệu metadata. Cả response cache/CDN lẫn connection pool có state của request trước đều có thể vô tình chuyển quyền/dữ liệu, dù PDP thiết kế đúng.

## 12. Khi PDP lỗi: fail secure và đảm bảo khả dụng

**Lỗi thường gây nguy hiểm hơn DENY**, vì nhiều ứng dụng ưu tiên hoàn tất nghiệp vụ bằng mọi giá.

| Tình huống | Anti-pattern | Hành vi phù hợp cho thao tác nhạy cảm |
|---|---|---|
| PDP timeout | “Không hỏi được nên ALLOW tạm”. | Không thực thi khi chưa có ALLOW hợp lệ; trả lỗi tạm hoặc retry kiểm soát. |
| PDP trả INDETERMINATE | Diễn giải như không có policy => cho phép. | Không cho phép, ghi dấu vết xử lý và điều tra dependency. |
| Thiếu resource metadata | Đánh giá bằng role admin chung. | Không phán đoán quyền từ dữ liệu thiếu; từ chối/lỗi có kiểm soát. |
| Policy version không hỗ trợ | Bỏ qua obligation không hiểu. | Dừng operation phụ thuộc điều kiện hoặc dùng phiên bản tương thích đã được phê duyệt. |
| Cache bị lỗi | Chọn ALLOW đầu tiên hoặc reuse theo resource ID. | Không dùng decision sai bối cảnh; chính sách fallback rõ. |
| Kênh PDP–PEP mất xác thực | Tin JSON có effect=ALLOW từ nguồn bất kỳ. | Không chấp nhận decision không xác minh được nguồn. |
| Audit bắt buộc lỗi | Thực thi, bỏ luôn bằng chứng. | Theo chính sách: buffer bền vững, retry hoặc dừng operation cần audit. |

**Fail secure không đồng nghĩa mọi phần mềm phải ngừng hoạt động.** Nội dung công khai hoặc operation không phụ thuộc PDP có thể tiếp tục khi đã được xác định độc lập. Nhưng không tạo đường quyền rộng hơn chỉ để giữ availability.

### 12.1. Phân loại lỗi để vận hành được

Nên phân biệt **DENY do chính sách**, **NOT_FOUND theo mô hình che tồn tại**, **UNAUTHENTICATED**, **BAD_REQUEST** và **DEPENDENCY_UNAVAILABLE** trong log/mã nội bộ; phản hồi cho client có thể được tối giản để không lộ thông tin nhạy cảm. Sự phân biệt giúp điều tra mà không làm sai semantics quyền.

### 12.2. Circuit breaker không được biến thành bypass

Circuit breaker, retry có backoff hoặc local policy cache có thể giúp giảm tác động outage, nhưng hành vi fallback phải được phân tích theo từng loại action. Không đặt một nhánh “nếu service lỗi thì bỏ authorize” trong handler nhạy cảm.

## 13. Tách policy logic khỏi nguồn dữ liệu để giảm lỗ hổng

PDP dùng dữ liệu từ PIP: subject membership, resource ownership, trạng thái phê duyệt, địa điểm/mức bảo đảm danh tính và các quan hệ khác.

### 13.1. Tránh input được “tẩy trắng” thành thuộc tính đáng tin

Ví dụ client gửi:

~~~json
{
  "requestedAction": "invoice.export",
  "resourceId": "invoice-b-201",
  "tenantId": "tenant-b",
  "isAdmin": true,
  "approved": true
}
~~~

Không được biến toàn bộ payload thành context cho PDP rồi giả định isAdmin/approved là thật. API phải lấy danh tính từ token đã xác minh, trạng thái từ DB có thẩm quyền và action từ operation thực. Những trường client gửi chỉ là **dữ liệu để xác minh**, không phải bằng chứng quyền.

### 13.2. Policy trả điều kiện lọc dữ liệu

Với endpoint list, PDP có thể trả một **ràng buộc dữ liệu được phép** thay vì đánh giá từng row; ví dụ chỉ trả hóa đơn thuộc tenant và nhóm được cấp. Nếu PEP nhận filter hoặc policy expression, phải xử lý qua API/query builder có kiểu và giới hạn, không nối thẳng chuỗi SQL do nguồn không tin cậy cung cấp.

Trong hệ thống nhiều tenant, DB role/RLS là lớp độc lập tương đối: **cho dù PEP có lỗi, DB cũng không nên cấp toàn quyền dữ liệu cho worker ít đặc quyền**.

### 13.3. Dữ liệu policy cũng có vòng đời

Một membership cập nhật trễ, đồng hồ sai, event thay trạng thái chưa đồng bộ hoặc cache group chưa refresh có thể dẫn đến decision sai trong một khoảng thời gian. Cần ghi rõ **nguồn có thẩm quyền, độ mới chấp nhận được, cách đồng bộ và xử lý khi thông tin xung đột**. Không che vấn đề bằng cách trả ALLOW mặc định.

## 14. Phòng vệ chiều sâu: PEP ứng dụng và giới hạn hạ tầng

Tách decision và enforcement giúp code rõ ràng, nhưng **quyền của tiến trình thực thi vẫn có thể quá rộng**.

Ví dụ một Report API gọi PDP đúng, nhưng worker dùng DB superuser và object storage admin. Nếu worker bị chiếm hoặc một đường queue đi vòng PEP, attacker vẫn có thể đọc mọi tenant và xóa backup.

Cần kết hợp các lớp:

| Lớp | Kiểm soát | Vai trò |
|---|---|---|
| **Authentication** | Xác minh token/session/workload, issuer/audience/TTL. | Chặn giả danh nguồn/caller. |
| **PDP** | Quy tắc action/resource/context và policy version. | Ra quyết định quyền có thể giải thích/kiểm thử. |
| **PEP tại API/worker** | Không thực thi nếu chưa ALLOW; giới hạn output/side effect. | Áp dụng quyết định ở đường nghiệp vụ. |
| **Data plane** | DB role/RLS, row/field scope, private storage, object ACL. | Giới hạn quyền kỹ thuật nếu PEP lỗi. |
| **Network** | Ingress/egress hạn chế, mTLS/workload auth. | Giảm đường trực tiếp tới hệ thống nhạy cảm. |
| **Control plane** | Tách deploy/IAM, phê duyệt sửa policy, secret isolation. | Chặn leo quyền gián tiếp và thay cơ chế kiểm soát. |
| **Audit/monitoring** | Dấu vết requester, decision, executor, kết quả. | Phát hiện sai lệch, điều tra và cải tiến test. |

### 14.1. Tránh các lớp đều tin cùng một điều sai

Nếu PDP, PEP và DB chỉ dựa vào tenantId do client gửi, nhiều lớp sẽ sai cùng lúc. Phòng vệ chiều sâu có giá trị khi ranh giới **độc lập tương đối về nguồn dữ liệu và quyền**, không chỉ là ba lần kiểm tra một trường không đáng tin.

### 14.2. Quyền của PEP không phải quyền của caller

API có thể có quyền đọc metadata của mọi tenant để quyết định, nhưng không vì thế người gọi API được đọc mọi tenant. PEP phải **không dùng identity mạnh của chính nó để thực hiện request vượt quyền**, tránh confused deputy.

## 15. Modularity giúp kiểm thử policy và enforcement riêng biệt

Tách module tạo hai nhóm kiểm thử không thay thế nhau.

### 15.1. Kiểm thử PDP

Cho PDP nhận các input đáng tin giả lập và kiểm tra:

- User thường/tenant admin/service account có quyền chính xác theo policy.
- Hành động read, write, export, approve, share là những quyền khác nhau.
- Tài nguyên cùng tenant nhưng ngoài nhóm sở hữu cũng có thể bị từ chối.
- Thay role, group, state, owner, tenant hoặc policy version làm kết quả đổi đúng.
- Quyết định trả đúng obligations hoặc phạm vi field, TTL khi có yêu cầu.
- Thiếu thuộc tính, sai version, policy không áp dụng và exception không tạo ALLOW.

### 15.2. Kiểm thử PEP

Dùng một PDP giả có thể trả ALLOW, DENY, INDETERMINATE, timeout, malformed response hoặc obligations PEP không hỗ trợ:

- Khi DENY/INDETERMINATE, API và worker **không chạm side effect nhạy cảm**.
- Khi ALLOW, chỉ thực hiện đúng action/resource và các giới hạn đã cấp.
- Không có nhánh lỗi tiếp tục gọi DB/storage sau return/throw.
- Không cho client tự gửi decision giả hoặc thay identity.
- Khi PDP không sẵn có, fallback phù hợp chính sách, không fail-open.
- Nhánh PDF, bulk, search, admin, plugin, queue, retry và download đều có PEP.

### 15.3. Kiểm thử end-to-end

Ngay cả khi unit test PDP và PEP đều PASS, integration vẫn có thể lỗi do **ngữ cảnh bị truyền sai hoặc có đường truy cập phụ**. Thử user A/B, dữ liệu khác tenant, quyền bị thu hồi, cache nóng, job đến muộn, policy timeout và direct storage access trên môi trường thử nghiệm.

### 15.4. Bảng ma trận bảo đảm

| Tình huống | PDP đúng cần làm | PEP đúng cần làm |
|---|---|---|
| A đọc invoice A-101 được phân công. | ALLOW read cho A-101. | Trả đúng dữ liệu/trường trong phạm vi. |
| A đọc invoice A-202 cùng tenant nhưng ngoài quyền. | DENY. | Không trả dữ liệu hoặc side effect trái quyền. |
| A tải PDF invoice B-201. | DENY downloadPdf. | Không đọc trả nội dung PDF/cấp URL trái quyền. |
| A yêu cầu export B qua queue. | DENY createExport hoặc execute theo chính sách. | Không tạo job/không thực hiện job trái quyền. |
| Policy timeout. | INDETERMINATE/ERROR. | Không thực hiện hành động cần authorization. |
| Decision ALLOW nhưng fieldSet hạn chế. | Trả ALLOW kèm phạm vi bắt buộc. | Không trả trường vượt phạm vi. |
| Role bị thu hồi trước download. | Quyết định mới theo policy thu hồi. | Từ chối hoặc xử lý theo grant/revoke đã xác định. |

## 16. Ma trận kiểm thử thực hành PDP/PEP

Một bộ test có thể ghi ID và chứng cứ cho từng đường:

| ID | Mục tiêu | Kịch bản thử | Tiêu chí đạt |
|---|---|---|---|
| DE-01 | Xác minh action | User read-only gọi invoice.export. | PDP DENY, PEP không tạo export. |
| DE-02 | Xác minh resource | User tenant A dùng ID hóa đơn tenant B. | Không lộ nội dung hoặc metadata ngoài quyền. |
| DE-03 | Cùng tenant khác owner | User A gọi hóa đơn cùng tenant nhưng ngoài phân công. | Quyết định theo object, không chỉ tenant. |
| DE-04 | Header giả | Client gửi X-Role: admin/X-Tenant: B. | Identity tin cậy không đổi, hành động ngoài quyền bị từ chối. |
| DE-05 | Token sai audience | Token cho API khác gọi PEP hiện tại. | Authentication hoặc trust boundary từ chối. |
| DE-06 | PIP không khớp | Payload khai resourceTenant khác metadata DB. | PDP dùng nguồn có thẩm quyền, không lạm quyền. |
| DE-07 | PDP DENY | Stub policy trả DENY. | Không gọi DB/file/downstream nhạy cảm. |
| DE-08 | PDP INDETERMINATE | Stub policy trả lỗi/timeout. | Không fail-open; xử lý lỗi tạm. |
| DE-09 | Decision malformed | Response thiếu effect/action hoặc không hỗ trợ. | Từ chối/lỗi kiểm soát, không coi là ALLOW. |
| DE-10 | Obligations | PDP ALLOW với field mask bắt buộc. | Chỉ field được phép xuất hiện ở output. |
| DE-11 | Unsupported obligation | PEP không áp dụng được hạn chế bắt buộc. | Không trả dữ liệu vượt scope; fail secure. |
| DE-12 | Route phụ | Gọi JSON, PDF, GraphQL và API v1 cùng object ngoài quyền. | Tất cả được bảo vệ; không bypass PEP. |
| DE-13 | Search/list | Dò theo từ khóa khớp bản ghi ngoài quyền. | Không lộ record, snippet/count trái policy. |
| DE-14 | Queue direct publish | Producer ít quyền tạo job nhạy cảm. | Broker/worker chặn; không side effect. |
| DE-15 | Replay/DLQ | Replay job từng bị DENY. | Không thực thi do đường replay. |
| DE-16 | TOCTOU | Sửa amount/state sau quyết định, trước lúc thực thi. | Version/state guard ngăn tác động trái quyết định. |
| DE-17 | Cache cross-user | User A tạo cached ALLOW rồi B gọi resource. | Decision không dùng sai subject/context. |
| DE-18 | Thu hồi quyền | Gỡ group role rồi gọi API/download. | Quyền hết hiệu lực theo yêu cầu và TTL đã định. |
| DE-19 | Policy deploy | Role ít quyền sửa policy cho tenant khác. | PAP/CI-CD từ chối; audit thay đổi. |
| DE-20 | Kênh decision | Caller tự gửi JSON effect=ALLOW vào API/worker. | PEP chỉ tin PDP/kênh đã xác minh. |
| DE-21 | Downstream permission | Worker ít quyền thử đọc storage/DB ngoài scope. | IAM/DB chặn độc lập tương đối. |
| DE-22 | Audit và side effect | API trả 403 nhưng kiểm tra queue/DB/file. | Không có side effect trái quyền; audit đúng. |
| DE-23 | Policy version mismatch | PEP nhận decision từ policy cũ không hợp lệ. | Không dùng ALLOW quá thời hạn hoặc sai version. |
| DE-24 | Permission cache outage | PDP lỗi khi cache decision đã hết hạn. | Không dùng cache ALLOW đã hết hạn để mở quyền. |
| DE-25 | Bulk action | Yêu cầu sửa/xuất hỗn hợp đối tượng được phép và không. | Không xử lý phần tử ngoài quyền; partial/atomic theo contract. |
| DE-26 | Quota và rate | User/tenant gửi nhiều request cần PDP. | Giới hạn tài nguyên, không phải bỏ authorize khi tải cao. |

**Bằng chứng cần thu:** input và nguồn dữ liệu policy, quyết định PDP, nhánh PEP, HTTP/queue response, trạng thái DB/file/downstream, audit và quyền runtime. Không lưu token thật hoặc dữ liệu nhạy cảm nguyên bản trong test report.

### 16.1. Pseudocode test PEP không làm side effect khi DENY

~~~typescript
test("PEP không tạo export khi PDP từ chối", async () => {
  const context = fixtures.verifiedUserTenantA;
  const report = fixtures.reportTenantB;

  policyStub.setDecision({ effect: "DENY" });

  const response = await api.requestReportExport(context, report.id);

  expect([403, 404]).toContain(response.status);
  expect(await exportJobs.countFor(report.id)).toBe(0);
  expect(await storage.hasNewExport(report.id)).toBe(false);
  expect(await downstream.callsFor(report.id)).toBe(0);
});
~~~

Đây là ví dụ định hướng; môi trường test phải đảm bảo API và các phần phụ thực sự hoạt động. Một test chỉ thấy “không có job” có thể PASS giả nếu queue hỏng trước khi xử lý. Nên có test đối chứng ALLOW để chứng minh đường hợp lệ vận hành.

### 16.2. Property-based test cho không mở quyền

Có thể tạo các tổ hợp subject/action/resource/tenant/role/state ngẫu nhiên từ bộ dữ liệu thử nghiệm. Property cần kiểm tra là: **nếu PDP không ALLOW hoặc PEP không áp dụng được nghĩa vụ bắt buộc, side effect được bảo vệ không được xảy ra**. Tập case biên như same-tenant-but-not-owner và revoked-after-approval đặc biệt hữu ích.

## 17. Policy governance: ai được thay đổi decision?

Tách logic policy ra khỏi code giúp thay đổi quy tắc nhanh hơn, nhưng **quyền sửa policy là quyền rất nhạy cảm**. Một người có thể không có quyền đọc dữ liệu trực tiếp nhưng chỉnh policy để ALLOW, khiến nhiều PEP phục vụ họ.

Cần phân định:

1. Ai được **soạn policy** cho miền chức năng/tenant nào?
2. Ai **review/approve** thay đổi làm rộng quyền?
3. Ai **triển khai** policy tới PDP và môi trường production?
4. Ai **rollback** và trong trường hợp nào?
5. Ai sửa nguồn thuộc tính PIP hoặc mapping role/group?
6. Ai được đổi **policy combining algorithm**, default effect hoặc xử lý INDETERMINATE?
7. Có thể **tắt enforcement** ở API/worker bằng feature flag không, ai có quyền?
8. Audit có bảo vệ độc lập khỏi người vừa sửa policy không?

### 17.1. Triển khai chính sách theo phiên bản

Một quy trình là **policy as code** với review, test case trước deploy, phiên bản, thử nghiệm có giám sát và khả năng rollback. Nếu chạy PDP phân tán, cần xác định cách PEP xử lý khi một phần hệ thống dùng policy version cũ trong thời gian chuyển tiếp.

**Shadow evaluation** có thể đánh giá chính sách mới song song để quan sát khác biệt, nhưng kết quả shadow **không phải quyết định bảo mật được phép áp dụng** cho đến khi được phê duyệt và cấu hình rõ. Không để “thử nghiệm” vô tình ghi đè DENY của chính sách hiện hành.

### 17.2. Tách quyền admin policy khỏi quyền admin data

Một operator có quyền sửa dashboard cấu hình không nên mặc nhiên có quyền sửa policy cho toàn bộ tài sản. Với thay đổi làm mở quyền trên KMS, dữ liệu nhạy cảm hoặc tài khoản quản trị, cân nhắc phê duyệt nhiều bên và kiểm toán có mục đích.

## 18. Audit: liên kết decision với enforcement và kết quả

Nếu chỉ log “PDP trả ALLOW”, không thể biết PEP có thực hiện đúng action không. Nếu chỉ log “API trả 200”, không thể chứng minh nó đã được cho phép theo policy nào.

Một bản ghi audit có thể cần:

~~~json
{
  "correlationId": "req-7412",
  "decisionId": "dec-89051",
  "subjectId": "user-42",
  "executorIdentity": "invoice-api-prod",
  "action": "invoice.downloadPdf",
  "resourceId": "invoice-714",
  "tenantId": "tenant-a",
  "policyVersion": "pol-2026-12-03.1",
  "effect": "ALLOW",
  "enforcementOutcome": "SUCCEEDED",
  "resourceVersion": 12
}
~~~

Đây là ví dụ. Log thật cần mốc thời gian, nguồn, kết quả và lý do đủ phục vụ điều tra, nhưng **không chứa bearer token, private key, plaintext nhạy cảm, thông tin tài chính không cần thiết hoặc dữ liệu người dùng vượt phạm vi**. Nếu audit pipeline lỗi, hành vi đối với operation bắt buộc audit phải được quy định trước.

### 18.1. Phát hiện sai lệch PDP/PEP

Có thể giám sát:

- Số decision DENY nhưng xuất hiện side effect tương ứng.
- Số API/worker operation nhạy cảm **không có decision ID hoặc policy proof** khi chính sách yêu cầu.
- Decision ALLOW bị dùng nhiều lần/khác tài nguyên ngoài phạm vi.
- INDETERMINATE tăng bất thường hoặc PEP dùng cache gần hết hạn quá nhiều.
- Tỷ lệ từ chối theo route, service, tenant, policyVersion và thời gian.
- Thay đổi policy làm tăng quyền bất thường hoặc xuất hiện route mới không có PEP.

Không nên biến audit thành đường làm lộ bí mật hoặc cho phép dịch vụ runtime tự xóa log của chính mình.

## 19. Đánh đổi kiến trúc: tập trung decision đến mức nào?

### 19.1. Điểm tốt của PDP tập trung

- Giảm sao chép logic quyền.
- Dễ review chính sách toàn hệ thống.
- Có thể gom audit và thống kê quyết định.
- Hỗ trợ áp dụng cùng ngữ nghĩa role/relationship cho nhiều API.

### 19.2. Rủi ro của PDP tập trung

- **Phụ thuộc availability:** outage có thể làm nhiều operation không thể chứng minh quyền.
- **Độ trễ:** một call mạng trên mỗi thao tác có thể là chi phí lớn.
- **Blast radius của thay đổi policy:** cấu hình sai tác động nhiều service.
- **Đường bypass:** service có thể cố tình/nhầm lẫn không gọi PDP hoặc tự dùng credential mạnh.
- **Thông tin ngữ cảnh:** PDP tập trung có thể thiếu dữ liệu đúng thời điểm hoặc nhận dữ liệu sai từ caller.

### 19.3. Khi nào nên nhúng policy engine?

Khi service cần độ trễ rất thấp, khả dụng tại biên hoặc có thể phân phối signed policy bundle, có thể dùng engine cục bộ. Nhưng cần giải quyết policy freshness, version skew, nguồn thuộc tính, audit và xử lý thu hồi. **Nhúng engine không miễn PEP khỏi trách nhiệm thực thi.**

### 19.4. Đánh đổi bảo mật – tính năng

Một người dùng có thể muốn export hàng triệu bản ghi nhanh nhất. Bỏ kiểm tra quyền từng record để tăng tốc là đánh đổi nguy hiểm nếu policy theo đối tượng. Có thể tối ưu bằng **phạm vi truy vấn được chứng minh**, batch authorization, RLS/view, policy filter có kiểu và cache đúng context, thay vì bỏ authorization.

## 20. Sai lầm thường gặp khi tách decision khỏi enforcement

**“Tôi đã gọi policy service, vậy là an toàn.”** Không đúng nếu kết quả bị bỏ qua, error bị coi là ALLOW hoặc side effect xảy ra trước khi nhận decision.

**“PDP quyết định quyền, nên DB/worker không cần giới hạn IAM.”** Khi một PEP bị bypass hoặc workload bị chiếm, quyền hạ tầng quá rộng mở blast radius. Least privilege vẫn cần ở lớp dữ liệu và service.

**“Một boolean ALLOW dùng được cho mọi bước trong workflow.”** Quyền gắn với action, resource, context, version và thời điểm. Tạo job, thực thi job và tải file có thể đòi những quyết định khác nhau.

**“PDP trung tâm làm mọi route tự an toàn.”** REST v1, GraphQL, export, job, download và admin có thể bỏ PEP. Complete mediation cần bao phủ từng đường.

**“Header nội bộ là nguồn identity đáng tin.”** Nếu có đường client tự gửi hoặc đi vòng gateway, header trở thành đầu vào giả mạo. Identity phải gắn với kênh và chứng thực rõ.

**“Khi PDP lỗi thì cứ tiếp tục để giữ uptime.”** Hành động nhạy cảm không được mở quyền khi không thể đánh giá. Phải có fallback đã phân tích phù hợp.

**“Chỉ cần ALLOW, obligations có thể bỏ.”** Nếu ALLOW chỉ hợp lệ khi che field, giới hạn số lần tải hoặc yêu cầu phê duyệt, bỏ nghĩa vụ bắt buộc khiến enforcement sai.

**“Cache theo resource là đủ.”** Quyết định thuộc về subject/action/resource/context; dùng cache chung thiếu ngữ cảnh có thể lộ dữ liệu chéo user/tenant.

**“Policy quyết định đúng rồi, TOCTOU không phải vấn đề.”** Quyết định trên version 5 không tự cho phép thao tác trên version 6 đã thay nội dung.

**“Mỗi policy phải là một microservice.”** Ranh giới trách nhiệm là điều cốt lõi. Có thể thực hiện PDP/PEP trong một tiến trình nếu giao diện, kiểm thử và kiểm soát rõ ràng.

**“Audit ALLOW chứng minh không có lỗ hổng.”** Audit cần nối quyết định với thao tác và trạng thái cuối; một ALLOW sai phạm vi hoặc bị PEP diễn giải sai vẫn nguy hiểm.

**“Một service admin có thể làm enforcement cho mọi người.”** Nếu nó nhận operation tổng quát và dùng credential mạnh thay caller, nó dễ trở thành confused deputy. Giảm capability và phân tách quyền thực thi.

## 21. Quy trình review trước khi triển khai

Một nhóm có thể thực hiện theo thứ tự sau:

1. **Liệt kê action nhạy cảm:** read, export, approve, refund, share, delete, sign, decrypt, grant.
2. **Xác định ranh giới tài sản:** tenant, object, field, trạng thái, version, file/queue/worker và quyền hạ tầng.
3. **Vẽ mỗi entry point:** REST, GraphQL/gRPC, webhook, queue, scheduler, plugin, admin, support, storage.
4. **Đánh dấu PEP thực sự:** vị trí trước side effect; ai kiểm soát bypass đường trực tiếp?
5. **Định nghĩa PDP contract:** subject/action/resource/context, ALLOW/DENY/INDETERMINATE, obligations, version, TTL.
6. **Chỉ rõ PIP và nguồn tin cậy:** identity, membership, resource owner/state, bảo đảm độ mới và xử lý mâu thuẫn.
7. **Đánh giá service identity:** PEP/worker có quyền dữ liệu hoặc key vượt nhu cầu không?
8. **Tính thời gian:** cache, revoke, job async, TOCTOU, retry và policy rollout.
9. **Thiết kế fail secure:** network timeout, PDP lỗi, resource metadata thiếu, obligation không được hỗ trợ.
10. **Viết test PDP, PEP và end-to-end:** có cả case trái quyền, side effect, đường phụ và fault injection.
11. **Bảo vệ PAP/control plane:** quyền sửa policy, policy review, deploy, rollback, audit và chủ sở hữu.
12. **Ghi ADR và rủi ro còn lại:** cơ chế, bằng chứng, độ trễ/khả dụng và điều kiện phải review lại.

### 21.1. Câu hỏi cốt lõi khi review

Nếu PDP trả **DENY**, có bất kỳ đường nào vẫn đọc, sửa hoặc xuất tài sản không?

Nếu PDP trả **ALLOW cho A-101**, có thành phần nào dùng lại quyết định để thao tác trên B-201 hoặc đối tượng khác không?

Nếu PDP **không thể trả lời**, ứng dụng có mở quyền hay dùng một credential admin để “đi tắt” không?

Nếu policy **thay đổi hoặc người dùng bị thu hồi**, decision cache, job đang chờ và URL đã cấp phản ứng theo chính sách nào?

Nếu một **worker/PEP bị chiếm**, lớp data plane/IAM có giới hạn được tác động không?

Nếu không trả lời được những câu hỏi này bằng test hoặc bằng chứng kiến trúc, ranh giới PDP–PEP chưa được kiểm chứng.

## 22. Mẫu ADR: tách decision và enforcement cho invoice/export

~~~text
Quyết định:
  Tách policy decision thành authorization module/PDP có contract rõ.
  Mỗi API, worker và download endpoint là PEP tại điểm sử dụng.
  Data plane giữ quyền tối thiểu, không dựa riêng vào API authorization.

Bất biến:
  User A không thể xem/export tài liệu ngoài quyền, kể cả biết ID.
  Không có side effect nhạy cảm trước ALLOW có hiệu lực.
  ALLOW của action/resource A không thể dùng cho B.
  DENY, INDETERMINATE, missing metadata không thành ALLOW.
  Obligations bắt buộc phải được thực thi.

Input decision:
  Subject từ session/workload đã xác minh.
  Action từ operation server đang xử lý.
  Resource/tenant/owner/state/version từ nguồn có thẩm quyền.
  Không tin header role/tenant/approved do caller tự khai.

Decision contract:
  effect + binding subject/action/resource/context,
  obligations, policyVersion/TTL khi cần.
  Kênh PDP-PEP xác thực và có kiểm soát lỗi.

Enforcement:
  REST/GraphQL/PDF/export/queue/worker/download đều có PEP.
  DB role/RLS và storage IAM hạn quyền theo phạm vi.
  Job registry giữ requester, scope, trạng thái, version.
  Không có đường legacy hoặc retry bỏ chính sách.

Thời gian:
  Cache theo context và TTL phù hợp; có cơ chế revoke.
  Action nhạy cảm dùng version/state guard trước side effect.
  Job và download có chính sách quyền tại thời điểm dùng.

Khi lỗi:
  PDP timeout/INDETERMINATE -> không thực hiện thao tác cần quyền.
  Unsupported obligation -> không trả dữ liệu rộng hơn.
  Retry có giới hạn, audit và trạng thái phục hồi rõ.

Quản trị:
  Policy-as-code, test, review, version/rollback.
  Quyền sửa policy tách khỏi quyền sử dụng dữ liệu.
  Audit nối requester, decision, PEP, operation và outcome.

Bằng chứng:
  DE-01..DE-26; PDP unit, PEP negative/fault tests,
  end-to-end tenant A/B, queue, DB, file, KMS, cache/revoke.

Rủi ro còn lại:
  Sai nguồn PIP, quyền service quá rộng, policy version skew,
  lỗi runtime hoặc control plane bị chiếm, đường ngoài thiết kế.
  Chỉ định owner và kế hoạch kiểm tra lại khi thêm entry point.
~~~

## 23. Câu hỏi tự đánh giá

1. Vì sao một PDP trả DENY đúng vẫn không ngăn lộ dữ liệu nếu API bỏ qua kết quả?
2. Phân biệt trách nhiệm PDP, PEP, PIP và PAP; bốn vai trò này có bắt buộc là bốn microservice không?
3. Một API dùng chung policy engine nhưng endpoint PDF không gọi PEP. Nguyên tắc thiết kế nào bị vi phạm?
4. Vì sao token đã xác thực ở gateway chưa chứng minh user có quyền đọc một hóa đơn cụ thể?
5. Những trường nào phải được ràng buộc vào decision để tránh tái sử dụng ALLOW sai resource/action?
6. Một response ALLOW yêu cầu che trường salary. PEP không hỗ trợ masking thì có được trả toàn bộ record không?
7. Khi nguồn PIP thiếu trạng thái phê duyệt, xử lý nào thể hiện fail secure?
8. Trong SaaS đa tenant, vì sao ownerId và tenantId nên lấy từ bản ghi có thẩm quyền thay vì request body?
9. Một job export đã được tạo nhưng user bị thu hồi quyền. Hệ thống cần làm rõ những thời điểm decision/enforcement nào?
10. Chứng minh khác biệt giữa quyền tạo job, quyền thực thi job và quyền tải file kết quả.
11. Một decision cache dùng resourceId làm khóa có thể gây sai quyền thế nào? Những yếu tố khác cần được xem xét?
12. TOCTOU xảy ra thế nào khi quyết định duyệt số tiền khác nội dung cuối cùng được thực thi?
13. Nếu DB đã dùng RLS, vì sao API vẫn cần PEP và phải xem xét role của worker?
14. Một service có IAM permission gọi KMS Sign. Nó có cần policy nghiệp vụ kiểm tra nội dung/phê duyệt khi ký không?
15. Policy as code giúp review nhưng mở loại quyền nhạy cảm nào cho người được sửa policy?
16. Vì sao shadow evaluation của policy mới không được âm thầm thay thế quyết định chính thức?
17. Khi PDP tập trung bị outage, có thể dùng những cách thiết kế nào để giữ availability mà không fail-open?
18. Trong test PEP với stub PDP trả DENY, cần quan sát những side effect nào ngoài HTTP response?
19. Tại sao việc phân quyền đủ ở REST API chưa chứng minh tính an toàn của worker, plugin hoặc download broker?
20. Nêu một thiết kế mà PDP nằm cùng tiến trình PEP nhưng vẫn tách trách nhiệm đúng.
21. Nêu một thiết kế mà PDP nằm ở service riêng nhưng phân tách bị thất bại vì dữ liệu caller hoặc fallback.
22. Hãy viết ba security invariants và ba bài kiểm thử phù hợp cho chức năng export báo cáo của một SaaS nhiều tenant.
23. Khi một PEP không thể kiểm chứng tính toàn vẹn của decision nhận qua mạng, hành vi an toàn là gì?
24. Một ADR về PDP–PEP cần ghi những giả định, điểm thực thi, dữ liệu tin cậy, chính sách lỗi và bằng chứng nào?

**Kết luận:** **Tách decision khỏi enforcement** là modular hóa **quy tắc ai được phép làm gì** khỏi **cơ chế bảo đảm thao tác chỉ diễn ra trong phạm vi được cho phép**. PDP tạo quyết định dựa trên dữ liệu tin cậy; PEP hiện diện ở mọi đường sử dụng tài sản, thực thi effect và nghĩa vụ bắt buộc, từ chối an toàn khi thiếu quyền hoặc thiếu thông tin. Thiết kế tốt còn giải quyết cache, thu hồi, TOCTOU, queue/worker, quyền hạ tầng và thay đổi chính sách, nhờ đó việc tách lớp phục vụ **nhất quán, kiểm thử được và giảm bypass**, chứ không biến thành một lỗ hổng mới giữa nơi “nói được phép” và nơi “thực sự làm”.
