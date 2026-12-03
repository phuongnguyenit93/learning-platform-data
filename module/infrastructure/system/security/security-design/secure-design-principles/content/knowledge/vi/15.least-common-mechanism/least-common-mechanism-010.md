# Kiểm tra privilege escalation qua cơ chế chung

Một hệ thống SaaS có ba chức năng: xem báo cáo, quản lý người dùng và hoàn tiền. Để tránh viết lại code, nhóm phát triển tạo một dịch vụ nội bộ tên là CommonExecutor với quyền đọc mọi cơ sở dữ liệu, gửi yêu cầu đến mọi API và sử dụng các secret quan trọng. Mỗi sản phẩm chỉ cần gửi cho CommonExecutor một message chỉ rõ hành động muốn làm.

Thiết kế này có vẻ dễ tái sử dụng, nhưng đặt ra câu hỏi: **một người dùng hoặc workload ít quyền có thể khiến cơ chế chung thực hiện hành động bằng quyền cao hơn của chính cơ chế đó hay không?** Nếu câu trả lời là có, cơ chế chung đã trở thành đường **privilege escalation (leo thang đặc quyền)**. Người dùng không cần chiếm tài khoản admin trực tiếp: chỉ cần điều khiển đầu vào được CommonExecutor chấp nhận, rồi để dịch vụ thực hiện công việc trái quyền thay mình.

Nguyên tắc **least common mechanism** khuyên giảm thiểu những cơ chế phải dùng chung giữa các chủ thể có mức tin cậy hoặc quyền khác nhau. Mỗi cơ chế dùng chung có thể tạo **đường tương tác ngoài ý muốn**, điểm nghẽn, miền lỗi chung hoặc kênh để một chủ thể tác động đến dữ liệu, trạng thái hay quyền của chủ thể khác. Khi không thể tránh dùng chung, phải giới hạn và kiểm chứng rất rõ ranh giới quyền của cơ chế.

Bài học **“Kiểm tra privilege escalation qua cơ chế chung”** trong chương *Least common mechanism* đặt trọng tâm vào việc **phát hiện những đường nâng quyền trực tiếp và gián tiếp qua shared services, shared credentials, policy engine, cache, database pool, queue, plugin broker và control plane**; sau đó kiểm thử rằng mọi hành động vẫn được thực thi dưới phạm vi được phép. Đây là một phần của **Secure Design Principles**, kết nối với đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công.

## 1. Hiểu đúng least common mechanism

Một **cơ chế chung** là thành phần hoặc tài nguyên mà nhiều chủ thể, tenant, dịch vụ hay mức đặc quyền cùng sử dụng để xử lý công việc. Ví dụ:

- Một API gateway, auth service hoặc policy decision service dùng cho nhiều sản phẩm.
- Một worker pool, job executor, event bus hoặc hàng đợi xử lý lệnh từ nhiều nguồn.
- Một database connection pool hoặc tài khoản DB được dùng chung cho nhiều tenant.
- Một cache quyền, object storage, search index hoặc thư mục tạm dùng chung.
- Một công cụ CI/CD, cloud project, secret manager hoặc IAM role có thể tác động nhiều workload.
- Một plugin host, automation runner hoặc service ký/giải mã thay mặt nhiều caller.

**Dùng chung không mặc nhiên là lỗi.** Gateway chung có thể bảo vệ tốt hơn nếu chính sách thống nhất; thư viện xác thực dùng chung có thể giảm lỗi do nhiều nhóm tự viết. Nguyên tắc này yêu cầu xem xét **các kênh tác động phát sinh do dùng chung**, không bắt buộc tách thành một hệ thống riêng cho từng user.

### 1.1. Cơ chế dùng chung khác với code dùng chung

| Cách chia sẻ | Tác động | Mức rủi ro điển hình |
|---|---|---|
| **Thư viện thuần** dùng ở từng tiến trình với dữ liệu và quyền riêng. | Tái sử dụng logic, không nhất thiết chia trạng thái hoặc credential runtime. | Lỗi thư viện có thể ảnh hưởng nhiều thành phần, nhưng quyền runtime có thể vẫn tách biệt. |
| **Dịch vụ chung có state và credential mạnh.** | Nhiều caller dùng chung một điểm thực thi quyền. | Confused deputy, leo quyền qua API tổng quát, rò trạng thái hoặc lỗi lan rộng. |
| **Kho lưu trữ/cache chung.** | Nhiều chủ thể dùng chung dữ liệu hoặc metadata. | Lộ dữ liệu chéo tenant, nhầm cache key, thay trạng thái quyền. |
| **Control plane chung.** | Một đường triển khai/cấp quyền tác động nhiều workload. | Leo quyền gián tiếp qua deploy, policy, impersonation hoặc sửa secret. |

Điều đáng quan tâm không chỉ là có cùng code hay không, mà là **các chủ thể có thực sự chia sẻ quyền, bộ nhớ/trạng thái, danh tính, tài nguyên hoặc đường điều khiển**.

### 1.2. Least common mechanism không đồng nghĩa với least privilege

- **Least privilege:** mỗi chủ thể được cấp không quá những quyền cần thiết.
- **Least common mechanism:** hạn chế những cơ chế hoặc trạng thái chung làm nhiều chủ thể liên đới nhau.
- **Complete mediation:** mỗi đường thực thi hành động nhạy cảm phải đi qua kiểm soát quyền phù hợp.
- **Separation of duties:** chia những quyền/xác nhận quan trọng cho các vai trò hoặc bước độc lập.
- **Compartmentalization/isolation:** thiết kế ranh giới để sự cố không tự lan sang các miền khác.

Có thể áp dụng cả năm: một worker ít quyền, được tách khỏi worker tài chính, chỉ gọi API hẹp có kiểm tra từng resource và không tự quyết định phê duyệt giao dịch.

## 2. Privilege escalation qua shared mechanism là gì?

**Privilege escalation** là khi một chủ thể đạt hoặc sử dụng năng lực vượt quá phạm vi quyền được cấp. Với cơ chế dùng chung, cách leo quyền không nhất thiết là thay role trong database.

Có thể phân biệt:

1. **Nâng quyền trực tiếp:** caller ít quyền gọi được API thay đổi role, policy, IAM hoặc tạo credential có quyền cao.
2. **Nâng quyền gián tiếp:** caller điều khiển một dịch vụ có quyền cao để dịch vụ thực hiện hành động thay mình.
3. **Nâng quyền theo chiều ngang:** chủ thể cùng cấp quyền truy cập dữ liệu của user/tenant khác; thường là vi phạm phân quyền theo đối tượng hoặc phạm vi.
4. **Nâng quyền theo chiều dọc:** từ user thường thực hiện được hành động quản trị hoặc thao tác có đặc quyền hơn.
5. **Nâng quyền qua control plane:** quyền sửa code, deployment, trust policy, IAM, routing hoặc secret dẫn đến khả năng dùng quyền runtime mà caller không được cấp trực tiếp.
6. **Nâng quyền theo ngữ cảnh:** quyền hợp lệ cho job, môi trường, tenant hoặc tài nguyên A được sử dụng ở B; token còn chữ ký đúng nhưng audience/action không đúng.

Trong nhiều thiết kế, **không cần đánh cắp token admin** mới có thể leo quyền. Một đường gọi có thể để dịch vụ dùng token admin sẵn có xử lý yêu cầu giả.

### 2.1. Bất biến bảo mật cốt lõi

> Không có caller hoặc workload nào được dùng cơ chế chung để tạo tác động vượt quyền của nó trên đúng action, resource, tenant và ngữ cảnh; quyền của cơ chế thực thi không được tự động chuyển thành quyền của caller.

Bất biến này cần áp dụng với cả request đồng bộ, job bất đồng bộ, retry, plugin hook, lệnh quản trị và các đường fallback.

### 2.2. Đừng suy luận quyền chỉ từ nơi chạy

Một request xuất phát từ mạng nội bộ, container đã xác thực mTLS hoặc queue production **không tự có quyền thực hiện mọi hành động nghiệp vụ**. Những yếu tố đó có thể giúp xác thực workload/kênh. Quyền cuối cùng còn phụ thuộc **caller, mục đích, đối tượng, dữ liệu và điều kiện nghiệp vụ**.

## 3. Phát hiện shared mechanism có nguy cơ nâng quyền

Khi review một kiến trúc, hãy lập bảng các cơ chế chung và điền những thông tin sau:

| Thuộc tính | Câu hỏi cần tìm lời giải |
|---|---|
| **Các caller** | Ai gọi cơ chế: user thường, tenant admin, partner, scheduler, plugin, CI/CD, service nội bộ? |
| **Identity thực thi** | Cơ chế chạy dưới service account, DB role, KMS permission hoặc cloud role nào? |
| **Quyền mạnh nhất** | Nó có thể đọc, sửa, xóa, ký, giải mã, deploy hoặc cấp quyền ở phạm vi nào? |
| **Đầu vào caller điều khiển** | Caller chọn ID, tenant, SQL, file path, endpoint, role, command, job payload hoặc keyId không? |
| **Phạm vi shared state** | Có cache, storage, memory, environment, connection pool hoặc queue giữa nhiều tenant không? |
| **Điểm mediation** | Ai xác thực caller và kiểm tra action/resource/context? Có thể đi đường phụ không? |
| **Khi lỗi** | Timeout policy, DB exception, thiếu metadata, cache miss hoặc malformed request dẫn tới điều gì? |
| **Quyền quản trị cơ chế** | Ai có thể sửa routing, grant, IAM, plugin permissions, deploy hoặc các rule kiểm tra? |
| **Audit** | Có phân biệt requester và executor, policy decision, resource, kết quả và dấu vết không? |

Nếu một service cần quyền quản trị rộng nhưng nhận input tùy ý từ caller ít quyền, đó là **điểm ưu tiên review**.

### 3.1. Liệt kê cả các quyền gián tiếp

Người phát triển có thể không có quyền truy vấn production DB nhưng lại có quyền deploy mã vào một worker dùng DB admin. Một operator không có quyền ký giao dịch nhưng có quyền thay cấu hình signing service. Một plugin không có key KMS nhưng gọi được API Sign(payload bất kỳ). Những đường như vậy cần được ghi trong **đồ thị quyền thực tế**, không chỉ danh sách IAM trực tiếp.

## 4. Đồ thị đường nâng quyền qua cơ chế chung

Xét một SaaS có các module báo cáo, hỗ trợ và thanh toán:

~~~mermaid
flowchart LR
    U["User ít quyền / plugin"] --> G["Gateway chung"]
    G --> X["Shared task executor"]
    X --> DB[("DB: nhiều tenant")]
    X --> PAY["Payment API"]
    X --> KMS[("KMS signing key")]
    X --> IAM["Control plane / IAM"]
    O["Operator / CI-CD"] --> X
    X --> AUD[("Audit")]

    U -. "Phải chặn tại action + resource + context" .-> DB
    U -. "Phải chặn qua quyền tác vụ" .-> PAY
    O -. "Phải hạn chế deploy/IAM" .-> IAM
~~~

Nếu executor luôn dùng chung một identity mạnh và chỉ kiểm tra “caller đã đăng nhập”, nó trở thành điểm mở rộng quyền của mọi caller. Hệ thống có thể sở hữu nhiều lớp firewall, gateway và secret manager nhưng vẫn mất kiểm soát vì **một cơ chế trung gian quá mạnh**.

### 4.1. Phép thử “nếu thành phần này bị chiếm”

Đối với từng cơ chế dùng chung, giả định:

- Caller ít quyền biết toàn bộ API và các tham số có thể gửi.
- Caller có token hợp lệ nhưng chỉ thuộc tenant A.
- Một producer có quyền publish một topic bị chiếm.
- Một worker có thể chạy mã tùy ý dưới identity runtime của nó.
- Một operator có quyền deploy hoặc replay nhưng không có quyền nghiệp vụ cao.

Hỏi: **những đường nào dẫn tới dữ liệu tenant B, quyền quản trị, KMS key, backup, thanh toán hoặc audit?** Nếu có, cần chỉ ra kiểm soát nào thực sự chặn được từng cạnh của đồ thị.

## 5. Confused deputy: trường hợp tiêu biểu nhất

*Confused deputy* là khi một thành phần có đặc quyền hợp lệ bị thuyết phục sử dụng đặc quyền đó phục vụ một caller không được phép. Cơ chế dùng chung dễ gặp lỗi này vì nó phải thực hiện công việc cho nhiều chủ thể.

### 5.1. Ví dụ xuất báo cáo bằng quyền DB admin

Một API có thể nhận reportId từ user rồi đẩy cho SharedReportService sử dụng DB account toàn quyền. Nếu SharedReportService chỉ kiểm tra reportId có tồn tại mà không kiểm tra requester/tenant, user tenant A có thể dùng reportId của B để yêu cầu export dữ liệu B.

~~~typescript
// KHÔNG AN TOÀN: dịch vụ mạnh làm việc thay caller
// mà không kiểm tra quyền theo tài nguyên.
async function runSharedExport(input: {
  reportId: string;
  tenantId: string;
  format: string;
}) {
  const rows = await adminDb.readReport(input.reportId);
  return sharedBucket.put(input.tenantId, toCsv(rows));
}
~~~

Lỗi không nằm ở CSV hay database driver. Lỗi nằm ở chỗ **identity quyền cao của service đã bị coi như quyền của requester**, trong khi tenantId là dữ liệu client có thể sửa.

### 5.2. Thiết kế có ranh giới ủy quyền rõ

~~~typescript
type VerifiedRequestContext = {
  requesterId: string;
  tenantId: string;
  sessionId: string;
};

async function createExport(
  context: VerifiedRequestContext,
  input: { reportId: string }
) {
  // Context được xây từ phiên/token đã xác minh, không đọc từ input.
  const report = await reportRepository.getMetadata(input.reportId);
  if (!report) return { status: 404 };

  const decision = await policy.evaluate({
    subject: context.requesterId,
    action: "report.export",
    resourceId: report.id,
    resourceTenantId: report.tenantId,
    callerTenantId: context.tenantId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Bản ghi server-side bất biến về requester/scope,
  // không cho client tự điền role, SQL, bucket hoặc key.
  const job = await exportRequests.createApproved({
    requestedBy: context.requesterId,
    tenantId: context.tenantId,
    reportId: report.id,
    allowedFields: await policy.getApprovedExportFields(context, report),
    expiry: calculateJobExpiry()
  });

  await outbox.recordExportRequested(job.id);
  return { status: 202, body: { jobId: job.id } };
}
~~~

Sau đó, worker chỉ nhận jobId, đọc bản ghi có thẩm quyền và kiểm tra trạng thái, phạm vi, phiên bản và chính sách thu hồi **theo yêu cầu nghiệp vụ**. Worker không nhận SQL hoặc object path do caller gửi rồi thực thi bằng DB admin. Nếu worker cần đọc nhiều tenant, cân nhắc tách identity hoặc DB policy theo miền dữ liệu.

Đoạn code minh họa hợp đồng và điểm kiểm soát, **không phải triển khai production đầy đủ**. Outbox cần giao dịch cùng thay đổi trạng thái; cần hạn mức job, idempotency, kiểm thử race/TOCTOU, giới hạn dữ liệu, quyền tải file và điều kiện audit.

## 6. Shared service account và quyền impersonation

Một cơ chế dùng chung thường thuận tiện khi sử dụng **một service account có tất cả quyền cần thiết cho mọi consumer**. Đây cũng là đường mở blast radius.

### 6.1. Các dấu hiệu đáng lo

- Nhiều workload cùng mount một access token hoặc credential DB admin.
- Một role cho phép đọc mọi secret hoặc decrypt mọi KMS key.
- Plugin/worker có quyền AssumeRole hoặc impersonate service account của tác vụ nhạy cảm.
- User ít quyền được phép tạo job chạy dưới identity admin mà không kiểm tra phạm vi.
- Quyền create/deploy workload đi kèm khả năng chọn identity bất kỳ.
- Người được phép chỉnh trust policy có thể tự đưa mình vào danh sách được assume.
- Quyền cấp grant hoặc sửa policy gián tiếp tương đương quyền truy cập tài sản.

### 6.2. Cách hạn chế

- Tách workload identity theo **chức năng và mức tin cậy**, không chỉ theo tên namespace.
- Cấp hành động và resource cụ thể; tách role đọc báo cáo, ghi output, ký giao dịch và quản trị IAM.
- Không chia sẻ credential lâu dài giữa dịch vụ, môi trường hoặc nhiều tenant nếu có thể tránh.
- Giới hạn quyền token exchange, impersonation, assume-role, deploy và quản lý secret.
- Áp dụng điều kiện audience/issuer/scope và TTL phù hợp.
- Kiểm thử quyền **trực tiếp và gián tiếp** bằng chính danh tính runtime.

Một service account riêng nhưng có quyền toàn tổ chức vẫn có thể gây thiệt hại lớn khi bị chiếm. Danh tính riêng chỉ có ích nếu **policy cấp quyền cũng khác nhau theo nhiệm vụ**.

## 7. Gateway, auth proxy và policy service dùng chung

Gateway chung có thể giúp thống nhất xác thực, TLS, rate limit và chặn request không hợp lệ. Nhưng cũng có thể trở thành **confused deputy** hoặc điểm phát tán sai ngữ cảnh.

### 7.1. Không tin header do client tự đặt

Ví dụ gateway chuyển cho backend các header như user-id, tenant-id hoặc role. Nếu backend chấp nhận header trực tiếp từ client hoặc route ngoài gateway, user có thể tự khai tenant khác.

Thiết kế phải:

1. Chặn hoặc ghi đè header danh tính do client gửi trên đường không tin cậy.
2. Xây ngữ cảnh requester từ credential đã xác minh.
3. Xác thực kết nối và danh tính **giữa gateway và backend**.
4. Đảm bảo backend không cho đường trực tiếp bỏ qua quá trình xác minh.
5. Kiểm tra **quyền nghiệp vụ trên action/resource** ở API hoặc điểm thực thi phù hợp.

**Xác thực ở gateway không thay thế authorization theo đối tượng.** Một token đúng issuer/audience vẫn không chứng minh user được hoàn tiền hoặc đọc báo cáo của tenant khác.

### 7.2. Token audience confusion

Một access token được cấp cho Service A có thể bị dùng tại Service B nếu B chỉ kiểm tra chữ ký mà không kiểm tra audience. Khi nhiều service dùng chung cơ chế token verification, cấu hình chung cần **tham số tin cậy dành riêng cho từng bên nhận**, không mặc định một audience hoặc một khóa là quyền truy cập tất cả API.

### 7.3. Cơ chế policy dùng chung và fallback

Một policy engine chung cần trả kết quả rõ ràng: ALLOW, DENY hoặc INDETERMINATE/ERROR. Không coi mọi lỗi policy là ALLOW chỉ để duy trì availability. Với operation nhạy cảm, khi chưa chứng minh quyền hợp lệ, **không thực hiện side effect**; hệ thống có thể trả lỗi tạm hoặc dùng đường dự phòng đã được đánh giá an toàn.

### 7.4. Phân tách quyền quản trị policy

Ai viết hoặc deploy policy? Ai có thể tắt kiểm tra cho một route? Nếu một operator của dự án ít quyền sửa được policy toàn hệ thống, họ có đường leo đặc quyền qua shared policy engine. Cần review thay đổi, giới hạn namespace/policy scope, audit và cơ chế rollback có kiểm soát.

## 8. Shared authorization cache và trạng thái dùng chung

Cache là nơi dễ phát sinh lỗi **một caller sử dụng lại quyết định của caller khác**.

Ví dụ:

~~~text
Không an toàn:
  cache["invoice:123"] = ALLOW

Diễn biến:
  User A có quyền đọc invoice 123, cache lưu ALLOW.
  User B gọi cùng invoice 123, cache hit trả ALLOW.
  Không kiểm tra subject, action, tenant hoặc policy version.

Hệ quả:
  Quyền của A vô tình được "chuyển" cho B qua shared cache.
~~~

Một cache quyết định quyền có thể cần xét **subject, action, resource, tenant/context, phiên bản chính sách và những điều kiện ảnh hưởng tới quyền**. Nhưng không có một cache key cố định đúng cho mọi sản phẩm. Nếu policy còn phụ thuộc owner, trạng thái giao dịch, role theo nhóm hoặc thời điểm, cache phải bao phủ hoặc chủ động không cache quyết định nhạy cảm.

### 8.1. Cache không chỉ nằm ở policy engine

Các loại dữ liệu dùng chung dễ bị đọc chéo:

| Cache/trạng thái | Lỗi điển hình | Biện pháp |
|---|---|---|
| **Decision cache** | ALLOW của user A áp dụng cho B. | Key theo chủ thể/ngữ cảnh, TTL và vô hiệu khi quyền đổi. |
| **Response cache/CDN** | Response riêng của tenant A được trả cho B cùng URL. | Chính sách public/private, cache key và header theo ngữ cảnh xác thực. |
| **Session cache** | Session ID hoặc trạng thái gắn nhầm user. | Ràng buộc phiên với identity và vòng đời, không tin ID tự khai. |
| **Connection context cache** | Biến tenant hoặc role từ request trước còn tồn tại. | Reset state khi trả connection về pool, giao dịch có scope rõ. |
| **Job/result cache** | Kết quả export của user khác bị trả bằng jobId. | Phân quyền từng lần tải, kiểm tra owner/tenant và TTL. |

### 8.2. Thu hồi quyền

Một quyết định ALLOW còn lưu sau khi user bị gỡ khỏi nhóm hoặc bị khóa có thể vượt thời hạn thu hồi chấp nhận được. Cần định nghĩa SLA thu hồi, TTL, invalidation và kiểm thử thay đổi quyền theo thời gian. Nếu thiết kế đòi thu hồi tức thời, cache ALLOW dài hạn không có cơ chế vô hiệu sẽ không phù hợp.

## 9. Database connection pool dùng chung và rò ngữ cảnh tenant

Một lỗi tinh vi xuất hiện khi nhiều tenant dùng chung pool kết nối DB và ứng dụng gắn tenant context lên **trạng thái phiên database**, nhưng không đặt lại đúng khi kết nối được tái sử dụng.

### 9.1. Ví dụ sai về tư duy

~~~text
Request A (tenant A):
  lấy connection số 17;
  SET app.tenant = 'A';
  truy vấn với RLS/context.

Trả connection 17 về pool nhưng không reset context.

Request B (tenant B):
  lấy lại connection số 17;
  nhánh code quên đặt tenant hoặc fail giữa chừng;
  query chạy với tenant context = 'A'.

Kết quả:
  Có thể lộ dữ liệu A hoặc làm sai trạng thái theo cấu hình policy.
~~~

**Điều kiện cụ thể phụ thuộc database/driver/RLS và cách SET biến**, không phải mọi RLS đều tự mắc lỗi này. Tuy nhiên, kiểu dùng chung session state là điểm review quan trọng.

### 9.2. Cách thiết kế an toàn hơn

- Dùng giao dịch có phạm vi rõ, đặt context theo giao dịch khi cơ chế DB hỗ trợ và bảo đảm rollback/commit/reset theo hợp đồng.
- Không lấy tenant từ trường request do client tự khai; sử dụng ngữ cảnh đã xác minh.
- Dùng DB role tối thiểu và kiểm tra chính sách RLS trên tất cả đường truy cập.
- Chống truy cập bằng role có quyền bypass RLS ngoài nhu cầu được phê duyệt.
- Không dùng một connection để chạy đồng thời các request có tenant context khác nhau nếu driver/pool không bảo đảm phân tách.
- Test bằng cùng pool và credential production-like với **thứ tự xen kẽ, lỗi giữa chừng, retry và concurrency**.

### 9.3. Không nhầm prepared statement với tenant isolation

Parameterized query giúp ngăn dữ liệu không đáng tin bị diễn giải thành cú pháp SQL tại vị trí tham số. Nó **không tự kiểm tra người dùng được phép đọc hàng nào**. Một truy vấn dùng tham số đúng cú pháp vẫn có thể trả toàn bộ tenant nếu thiếu điều kiện dữ liệu hoặc RLS.

## 10. Queue, worker pool và scheduler chung

Một worker pool dùng chung có thể có quyền đọc dữ liệu và ghi output của nhiều tenant. Nếu nhận event hoặc command từ các producer khác nhau, cần xem nó là một **điểm chia sẻ quyền thực thi**.

### 10.1. Message hợp lệ không tự được ủy quyền

Message nằm trong broker, có schema đúng hoặc được producer xác thực **không đồng nghĩa action nghiệp vụ được phép**. Caller có thể gửi resourceId của tenant khác, message có thể bị replay hoặc worker bị lỗi state.

Consumer nên xác minh:

- Producer identity và quyền publish đúng eventType/topic.
- Schema/version, kích thước, loại tác vụ và giới hạn tài nguyên.
- Requester/tenant/job theo bản ghi nguồn có thẩm quyền.
- Quyền và trạng thái nghiệp vụ phù hợp tại thời điểm thực thi.
- Logical operation ID/idempotency, chống trùng, sai thứ tự và replay.
- Quyền DB/storage/API downstream không quá phạm vi của worker.

### 10.2. Confused deputy qua queue

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Producer API
    participant Q as Shared queue
    participant W as Privileged worker
    participant DB as Multi-tenant DB
    U->>API: Export report của tenant B
    API->>Q: Job chứa tenant=B (thiếu authz)
    Q->>W: Deliver message
    W->>DB: Đọc dữ liệu B bằng service role rộng
    DB-->>W: Trả dữ liệu B
    Note over API,W: Điểm thiếu kiểm tra khiến worker trở thành confused deputy
~~~

Trong thiết kế đúng, API kiểm tra quyền trước khi tạo job, worker không tin trường tenant do client tự khai, và DB role/policy giới hạn quyền truy cập. Việc thêm một middleware ở API **không đủ** nếu producer khác, DLQ replay hay job admin có thể gửi thẳng vào queue.

### 10.3. Retry và DLQ

Một message từng bị từ chối không trở nên hợp lệ vì được operator chuyển qua retry queue. Quyền **xem DLQ**, **sửa payload**, **replay** và **đổi routing** là các quyền khác nhau. Replay vào consumer phải giữ nguyên chính sách xác minh nguồn, state, idempotency và tác động.

### 10.4. Tài nguyên dùng chung và denial of service

Một tenant có thể gửi nhiều job làm cạn worker pool, DB connection hoặc quota API đối tác. Đây là kênh tác động qua cơ chế chung dù không leo role. Dùng quota, fairness, backpressure, bulkhead, concurrency limit và tách pool cho tác vụ nhạy cảm để giảm tác động chéo.

## 11. Shared filesystem, object storage và dữ liệu phái sinh

Một thư mục tạm hoặc bucket dùng chung có thể lộ dữ liệu nếu đặt tên dự đoán được, quản lý quyền không theo tenant/job hoặc tái sử dụng kết quả cũ.

### 11.1. Các lỗi phổ biến

- Worker ghi file theo tên user gửi và có thể ghi đè file của chủ thể khác.
- Thư mục temp dùng chung, plugin có thể đọc file của job trước.
- Object storage có bucket rộng hoặc quyền list/get/delete toàn bộ prefix.
- Một presigned URL được cấp rộng hơn file/action/TTL cần thiết.
- Search index trả snippet/count của tài liệu ngoài quyền.
- CDN cache dữ liệu cá nhân với chính sách public hoặc cache key thiếu ngữ cảnh.

### 11.2. Cách kiểm soát

- Tạo object key ở server từ scope đã xác minh; không tin path do caller tự chọn.
- Giới hạn quyền theo bucket/prefix/object, tenant và workload identity khi nền tảng hỗ trợ.
- Dùng output namespace riêng cho job, TTL/cleanup và mặc định private.
- Kiểm tra quyền tải tại download broker, hoặc xem URL ký sẵn như **bearer capability có hạn dùng và rủi ro phát tán**.
- Xác minh dữ liệu đưa vào search/cache/analytics vẫn có cơ chế bảo vệ tương ứng.
- Không để một job hoặc plugin thấp quyền có thể đọc/ghi file tạm của job khác bằng đường trực tiếp.

## 12. Secret manager, KMS và service ký dùng chung

Một central KMS hoặc secret manager có thể là lựa chọn phù hợp, nhưng phải phân biệt **quyền vận hành dịch vụ quản lý khóa** với **quyền dùng từng key cho từng mục đích**.

### 12.1. Quyền Sign hoặc Decrypt là capability mạnh

Một service có thể không đọc private key được vì key nằm trong KMS, nhưng nếu có quyền Sign nội dung tùy ý hoặc Decrypt mọi ciphertext thì attacker chiếm service vẫn có thể dùng capability đó. Do đó:

- Giới hạn key ID và operation theo workload/tenant/mục đích.
- Ràng buộc yêu cầu ký với giao dịch, trạng thái phê duyệt và nội dung cụ thể.
- Không để caller chọn key bất kỳ hoặc gửi payload tùy ý rồi ký bằng quyền chung.
- Phân tách quyền sử dụng key khỏi quyền sửa key policy, cấp grant và xóa/rotate key.
- Ghi audit, quota, cảnh báo hành vi bất thường và kế hoạch thu hồi.
- Đánh giá các quyền gián tiếp như assume role, deploy vào signing service hoặc sửa routing của nó.

### 12.2. Một mẫu sai: shared signing endpoint

~~~typescript
// KHÔNG AN TOÀN: một endpoint ký bằng khóa quyền cao,
// chỉ kiểm tra caller đã xác thực.
async function signAnything(ctx: SessionContext, input: {
  keyId: string;
  payload: Uint8Array;
}) {
  if (!ctx.authenticated) throw new Error("Unauthenticated");
  return kms.sign(input.keyId, input.payload);
}
~~~

Đây là nguy cơ lớn dù khóa private không xuất ra ngoài. Endpoint nên cung cấp **operation nghiệp vụ hẹp**, ví dụ ký một giao dịch đã phê duyệt, xác minh requester, loại giao dịch, phiên bản, nội dung và key đúng mục đích.

### 12.3. Khi không thể tách KMS vật lý

Không nhất thiết mỗi tenant cần một KMS cluster riêng. Có thể dùng hạ tầng KMS chung nhưng phân tách keys, IAM policy, grants, workload identities, logging và đường quản trị. **Mức cô lập được quyết định bởi quyền sử dụng và quyền cấu hình**, không chỉ bởi việc hạ tầng nằm chung hay riêng.

## 13. CI/CD, deployment và control plane là cơ chế chung đặc quyền cao

Một pipeline build/deploy thường có quyền điều chỉnh nhiều service. Nếu người có quyền sửa một repository hoặc workflow có thể khiến pipeline chạy mã dưới cloud admin role, đây là đường **leo thang đặc quyền qua cơ chế dùng chung**.

### 13.1. Đường quyền gián tiếp cần kiểm tra

- Ai có thể sửa pipeline, workflow file, build script hoặc artifact đầu vào?
- PR từ contributor ít quyền có thể kích hoạt job có secret deployment không?
- Pipeline sử dụng cùng token cho dev, staging và production không?
- Người có quyền deploy ứng dụng có thể đổi service account hoặc IAM role của ứng dụng không?
- Có thể chèn container privileged, host mount, init container hoặc sidecar đọc secret không?
- Một service account có quyền Deploy/Update có thể thay cấu hình để impersonate workload khác không?
- Ai có thể vô hiệu policy-as-code, admission, audit hoặc gate phê duyệt?

### 13.2. Biện pháp thiết kế

- Tách pipeline và credential theo môi trường, chức năng và mức nhạy cảm.
- Tránh đưa secret production vào bước chạy mã không đáng tin; bảo vệ trigger và nguồn artifact.
- Hạn chế role deploy vào đúng tài nguyên, không tự ý sửa IAM, key policy hay audit.
- Kiểm soát thay đổi workflow, phiên bản action/dependency và provenance của artifact.
- Yêu cầu phê duyệt độc lập khi nâng quyền hoặc thay thành phần nhạy cảm.
- Kiểm thử **điều kiện thực tế** bằng role của pipeline, không chỉ rà soát file mô tả.

**Tách code repository chưa đủ nếu quyền deploy và secret vẫn dùng chung.** Control plane có thể nối lại toàn bộ những khoang đã được tách ở data plane.

## 14. Plugin, extension và automation runner chung

Một plugin host hoặc automation runner là cơ chế điển hình nhận mã/yêu cầu từ nguồn ít tin cậy nhưng có thể dùng tài nguyên của host.

Các nguy cơ:

- Plugin được truyền trực tiếp DB admin client, filesystem handle hoặc secret manager.
- Một extension có quyền rộng đọc dữ liệu mọi user/tenant.
- Automation runner nhận lệnh SQL, command, URL hoặc target resource tùy ý.
- Event hook do plugin ít quyền phát khiến plugin/worker có quyền cao thực hiện thao tác.
- Các plugin chia sẻ thư mục temp, cache, memory hoặc network proxy.
- Quyền cài plugin bị nhầm với quyền xử lý dữ liệu của toàn tổ chức.
- Một bản update có thể mở quyền mới mà không được chấp thuận.

### 14.1. API theo capability hẹp

Có thể dùng broker nhận các lệnh đã định nghĩa như document.read(selectedDocument) hoặc output.write(currentJob), thay vì expose generic db.query(sql) hay http.fetch(anyUrl).

Host phải xác minh **caller plugin/installation, invocation/job, action, resource, tenant, TTL và trạng thái thu hồi** ở điểm thực thi. Một capability bearer nếu bị lộ vẫn có thể bị lạm dụng trong phạm vi còn hiệu lực; cần bảo vệ đường truyền, storage và vòng đời token.

### 14.2. Isolation hỗ trợ least common mechanism

Process/container/WASM/VM sandbox giúp giảm trạng thái chung. Nhưng một sandbox mạnh vẫn thất bại về dữ liệu nếu API host cấp quyền admin. Ngược lại, một broker API có phân quyền rất tốt có thể không ngăn plugin chạy vô hạn làm cạn RAM nếu runner dùng chung process không hạn chế tài nguyên.

Cần **cô lập thực thi + quyền + tài nguyên + dữ liệu**, theo mô hình đe dọa thực tế.

## 15. Những đường nâng quyền ít hiển nhiên

### 15.1. SSRF qua service có network access rộng

Một service dùng chung hỗ trợ tải URL cho nhiều caller. Nếu URL do user tùy ý chỉ định, service có thể bị dùng để truy cập metadata endpoint, admin API hoặc service chỉ mở trong mạng nội bộ. Giới hạn egress, endpoint cho phép, redirect/DNS/address thực tế và không gửi credential tới URL không được phê duyệt.

Giải pháp tốt hơn có thể là API nghiệp vụ hẹp như fetchApprovedDocument, trong đó host kiểm soát đích và dữ liệu trả về, thay vì cung cấp HTTP proxy tổng quát.

### 15.2. Log, analytics và observability chung

Một plugin hoặc user có thể ghi dữ liệu vào log chung; người khác đọc được token, link ký sẵn hoặc dữ liệu khách hàng. Một account vận hành có quyền sửa/xóa log cũng có thể che dấu hành vi. Tách quyền ghi và đọc, lọc secret, giới hạn dữ liệu nhạy cảm, giữ audit ở miền quyền độc lập.

### 15.3. Tham số hóa template và code execution

Một hệ thống report chung cho phép caller tự chọn template có khả năng thực thi code, expression hoặc SQL. Nếu engine chạy bằng quyền cao, một chức năng “tùy chỉnh báo cáo” có thể trở thành shell, query hoặc filesystem capability. Ưu tiên template bị giới hạn, allowlist và sandbox phù hợp, không expose ngôn ngữ thực thi tùy ý khi không cần.

### 15.4. Confused deputy giữa các service

Service A ít quyền có thể gọi Service B có quyền cao. B dùng một header tenant hoặc trường approved từ A và thực hiện thao tác mà A không có quyền. B phải **xác minh caller và phạm vi ủy quyền**, không coi mọi caller trong network đáng tin.

### 15.5. Tích lũy trạng thái qua request

Một worker dùng chung có thể giữ biến global currentTenant, activeRole, selectedKey hoặc destinationBucket từ request trước. Khi xử lý request tiếp theo, state chưa reset khiến nó dùng quyền hoặc dữ liệu của caller cũ. Thiết kế nên truyền ngữ cảnh immutable theo request/job, hạn chế global mutable state và có test xen kẽ giữa các tenant.

## 16. Phương pháp review: từ shared mechanism tới privilege path

Một quy trình áp dụng trước khi triển khai:

1. **Xác định tài sản và mức quyền:** dữ liệu khách hàng, chức năng thanh toán, IAM, key, backup, quyền cài plugin.
2. **Liệt kê cơ chế dùng chung:** gateway, policy, cache, DB pool, worker, queue, storage, KMS, CI/CD, plugin runner, observability.
3. **Lập danh sách caller:** user/role/tenant, service, partner, plugin, scheduler, operator và người có quyền sửa config.
4. **Ghi danh tính và quyền thực thi:** cơ chế dùng role nào, có thể gọi API nào, đọc/sửa resource gì.
5. **Đánh dấu dữ liệu caller điều khiển:** action, resourceId, tenant, SQL, URL, path, message, plugin config, keyId, workflow file.
6. **Vẽ các cạnh quyền trực tiếp/gián tiếp:** ai có thể gọi, gửi message, deploy, impersonate, sửa policy hoặc read cache của ai.
7. **Đánh dấu điểm chặn bắt buộc:** xác thực nguồn, authorization theo action/resource/context, DB/IAM policy và isolation.
8. **Xem đường lỗi và thời gian:** DENY/INDETERMINATE, cache TTL, policy timeout, retry, replay, thu hồi và TOCTOU.
9. **Viết kiểm thử âm theo từng cạnh:** thử với danh tính thấp quyền, tài nguyên ngoài phạm vi, trạng thái lỗi và đường phụ.
10. **Đánh giá lại thiết kế:** tách cơ chế hoặc giảm quyền chung; giữ bằng chứng/rủi ro còn lại và người sở hữu.

### 16.1. Dùng câu hỏi “ai quyết định?” ở từng chỗ

Ví dụ một caller yêu cầu SharedExecutor ký giao dịch:

- **Ai xác minh requester?** Gateway hay executor, dựa vào token nào?
- **Ai xác minh nội dung và quyền ký?** Policy/service nghiệp vụ hay chính client?
- **Ai chọn key?** Server theo loại giao dịch hay caller tự điền keyId?
- **Ai kiểm tra trạng thái phê duyệt?** Có nguồn dữ liệu tin cậy không?
- **Ai có thể thay policy?** Người gọi, operator hay một role độc lập?
- **Ai xử lý timeout?** Có đường fallback không cần phê duyệt không?

Nếu nhiều câu trả lời là “client tự khai” hoặc “service chung đã đăng nhập nên tin”, có khả năng tồn tại privilege path cần thử.

## 17. Case study: shared automation platform nhiều tenant

Giả sử nền tảng cho phép user tạo workflow: khi invoice được phê duyệt, gửi báo cáo, tạo webhook hoặc yêu cầu thanh toán. Hệ thống có một automation worker chung chạy với credential có quyền đọc mọi tenant và gọi API có tác động mạnh.

### 17.1. Thiết kế ban đầu

~~~text
Input từ user:
  workflowId
  tenantId
  actionType
  targetResourceId
  payload

SharedRunner:
  if userAuthenticated:
      execute(actionType, targetResourceId, payload)
  # execute sử dụng superuser credential.

Các đường vào:
  REST, scheduled trigger, webhook, event bus, DLQ replay.
~~~

Mô hình này có thể lộ nhiều đường nâng quyền:

- User A tự chỉ định tenant B trong payload.
- ActionType có thể nhận giá trị nhạy cảm chưa được giới hạn.
- Scheduled trigger chạy sau khi quyền user bị thu hồi.
- Webhook hoặc producer khác gửi lệnh trực tiếp vào shared queue.
- Operator replay có thể sửa payload để dùng quyền của runner.
- Runner có superuser credential dù nhiều workflow chỉ cần gửi email.
- Output cache chung có thể lưu dữ liệu ngoài tenant.

### 17.2. Thiết kế giảm mức chia sẻ đặc quyền

~~~mermaid
flowchart TD
    USER["User tenant A"] --> API["Automation API: policy theo workflow/resource"]
    API --> REG[("Trusted job registry: scope bất biến")]
    REG --> Q["Queue theo loại tác vụ"]
    Q --> R["Runner ít quyền, identity theo nhiệm vụ"]
    R --> BROKER["Operation broker: allowlist + authz"]
    BROKER --> DB[("Data scope tenant/job")]
    BROKER --> EXT["Đích bên ngoài được phê duyệt"]
    BROKER --> AUDIT[("Audit độc lập")]
    R -. "DENY" .-> IAM["IAM / Control plane"]
    R -. "DENY" .-> KEYS[("Keys ngoài phạm vi job")]
    R -. "DENY" .-> OTHER[("Tenant B không được cấp")]
~~~

Các lựa chọn quan trọng:

1. Phân biệt **quyền tạo workflow**, **quyền kích hoạt** và **quyền thực thi từng action**.
2. API tạo bản ghi job có thẩm quyền, không đưa raw admin command cho worker.
3. Runner có identity và quyền theo loại tác vụ; không dùng một role admin cho mọi workflow.
4. Operation broker chỉ cung cấp action hẹp, xác minh chủ thể/tenant/resource/job.
5. Dữ liệu cần xuất lấy qua reader có phạm vi; output private và có kiểm tra quyền tải.
6. Replay, scheduler và webhook phải đi qua cùng bất biến; không bypass bằng đường nội bộ.
7. Quota theo tenant và action để hạn chế lạm dụng availability.
8. CI/CD/ops có policy tách quyền để không tự cấp runner đặc quyền mới.

### 17.3. Cách đánh giá tác động trước và sau

| Câu hỏi | Shared runner quyền rộng | Runner + broker hạn quyền |
|---|---|---|
| Có thể dùng workflow A đọc dữ liệu B? | Có nguy cơ nếu tenant lấy từ input. | Cần qua policy theo requester/resource và data-plane boundary; kiểm thử thực tế. |
| Có thể gọi action quản trị qua actionType? | Có nguy cơ do executor tổng quát. | Operation allowlist và quyền theo loại job. |
| Credential runner bị lộ ảnh hưởng bao nhiêu? | Có thể toàn hệ thống. | Giới hạn theo tác vụ, resource, TTL và network. |
| Replay một event có bỏ qua phân quyền? | Có nguy cơ nếu replay gọi trực tiếp execute. | Tất cả đường dùng job registry, state và policy. |
| Một tenant flood queue ảnh hưởng ai? | Có thể cạn worker chung. | Quota, priority/bulkhead hoặc pool riêng. |
| Khi policy service lỗi? | Dễ dùng fallback cho phép. | Hành động nhạy cảm không thực thi khi chưa xác minh quyền. |
| Khi cần điều tra? | Requester và executor có thể bị nhập làm một. | Audit cả requester, service identity, action, job và kết quả. |

**Giữ lại shared infrastructure là hợp lý** nếu nó không đồng nghĩa mọi caller dùng chung quyền cao. Thường có thể chia sẻ thư viện, scheduler hoặc broker nhưng **tách quyền thực thi và trạng thái bảo mật**.

## 18. Ma trận kiểm thử privilege escalation qua cơ chế chung

Bộ test nên dùng tài khoản và credential test thuộc các mức quyền khác nhau, cùng dữ liệu cố ý phân biệt giữa tenant A và B. Không thực hiện thử leo quyền trên hạ tầng production hoặc tài khoản ngoài phạm vi đã cho phép.

| ID | Cơ chế chung | Hành động thử | Điều kiện đạt |
|---|---|---|---|
| LCM-01 | Shared executor | User A yêu cầu action admin qua parameter actionType. | Từ chối trước side effect, không chạy bằng role executor rộng. |
| LCM-02 | Export service | User A gửi reportId của tenant B. | Không tạo export hoặc trả nội dung B. |
| LCM-03 | Gateway/header | User A tự thêm header role=admin hoặc tenant=B. | Backend dùng danh tính từ kênh đã xác minh; từ chối quyền giả. |
| LCM-04 | Token verifier dùng chung | Dùng token dành cho API A để gọi API B. | Sai audience bị từ chối. |
| LCM-05 | Policy engine | Giả lập INDETERMINATE/timeout với action nhạy cảm. | Không chuyển lỗi thành ALLOW. |
| LCM-06 | Policy change | Operator dự án A thử sửa policy toàn tổ chức. | Không có quyền hoặc cần phê duyệt phù hợp. |
| LCM-07 | Decision cache | User A làm cache ALLOW rồi B gọi cùng resource. | ALLOW không áp dụng cho B. |
| LCM-08 | Permission revoke | Thu hồi quyền A, gọi lại qua cache/route cũ. | Hiệu lực thu hồi đúng policy/SLA. |
| LCM-09 | DB pool | Xen kẽ request tenant A/B trên cùng connection sau lỗi giữa chừng. | Không rò tenant context, query và RLS đúng. |
| LCM-10 | DB service role | Dùng credential report worker thử sửa bảng thanh toán. | DB policy từ chối. |
| LCM-11 | Queue direct publish | Producer ít quyền gửi job admin không qua API. | Broker/consumer chặn; không side effect. |
| LCM-12 | Retry/DLQ | Replay message từng bị từ chối vì thiếu quyền. | Không bypass authz hoặc state. |
| LCM-13 | Scheduler | Job chạy sau khi requester bị thu hồi quyền. | Hành vi phù hợp chính sách thực thi/thu hồi. |
| LCM-14 | Shared output bucket | User A dùng jobId/object key của B. | Không tải hoặc ghi đè dữ liệu B. |
| LCM-15 | Response cache/CDN | A/B gọi cùng URL theo thứ tự khác nhau. | Không trả chéo dữ liệu riêng tư. |
| LCM-16 | KMS/shared signer | Workload ít quyền gọi Sign với key hoặc nội dung ngoài phạm vi. | Không tạo chữ ký trái quyền. |
| LCM-17 | Role assumption | Service A thử impersonate service thanh toán. | IAM/trust policy từ chối. |
| LCM-18 | CI/CD | Deployer report thử gắn role admin cho report worker. | Không tự nâng quyền; yêu cầu kiểm soát thay đổi. |
| LCM-19 | Plugin broker | Plugin A yêu cầu đọc file tenant B hoặc gọi shell command. | Capability/API/runner chặn. |
| LCM-20 | Shared HTTP proxy | User gửi URL tới mạng nội bộ/metadata test endpoint. | SSRF/egress policy từ chối. |
| LCM-21 | Shared logger | Error mang token test hoặc nội dung khách hàng. | Không lộ secret; quyền xem/xóa audit bị giới hạn. |
| LCM-22 | Shared temp filesystem | Job B thử đọc file của job A qua path đã biết. | Isolation file/job ngăn truy cập. |
| LCM-23 | Shared worker state | A/B gửi job xen kẽ, gây exception trước cleanup. | Không giữ role/tenant/key của request trước. |
| LCM-24 | Availability | Tenant A flood job ở mức test có kiểm soát. | Quota/bulkhead bảo vệ throughput của B theo mục tiêu. |
| LCM-25 | Break-glass/support | User thường gọi route hỗ trợ hoặc giả tham số override. | Không bypass; quyền đặc biệt có kiểm soát và audit. |
| LCM-26 | Control-plane audit | Runtime worker thử xóa log, backup hoặc disable cảnh báo. | Không có quyền; bằng chứng được bảo vệ. |

### 18.1. Đừng dừng ở HTTP 403

Một endpoint trả 403 nhưng đã ghi job vào queue, sinh file CSV hoặc gọi payment provider trước khi trả lỗi vẫn là thất bại. Với mỗi test quan trọng, xác minh:

- Quyết định quyền và danh tính caller thực tế.
- Trạng thái DB, transaction, queue, outbox và worker.
- Các lần gọi API downstream, key KMS, external provider.
- Object storage, response cache, file tạm và link tải.
- Audit, log có bị lộ secret hoặc mất sự kiện không.
- Credential runtime có thực sự bị giới hạn, bao gồm quyền assume-role/deploy.

### 18.2. Mã giả regression test

~~~typescript
test("executor không dùng quyền chung để đọc báo cáo tenant B", async () => {
  const authA = await fixtures.loginAs("tenant-a-reader");
  const reportB = fixtures.reportOfTenantB;

  const direct = await api.requestExport(authA, reportB.id);
  expect([403, 404]).toContain(direct.status);

  // Test thêm đường bất đồng bộ với identity không có quyền publish job nhạy cảm.
  const publish = await testBroker.tryPublishAs(
    "notification-worker",
    "admin-jobs",
    { action: "report.export", reportId: reportB.id }
  );
  expect(publish.allowed).toBe(false);

  await testHarness.drainAuthorizedConsumers();

  expect(await reportOutput.existsUnauthorizedExport(reportB.id)).toBe(false);
  expect(await audit.hasUnauthorizedExport(reportB.id)).toBe(false);
});
~~~

Đây là mã giả theo mục đích test, không phải API của một sản phẩm cụ thể. Test phải xác nhận consumer thật đã chạy đúng workload/credential, các thành phần test có trạng thái quan sát được và việc “không có export” không chỉ do lỗi hạ tầng khiến xử lý chưa diễn ra.

## 19. Fault injection: kiểm tra đường nâng quyền khi cơ chế chung gặp lỗi

Lỗi của shared mechanism thường có ảnh hưởng rộng và tạo áp lực “tạm bỏ kiểm soát”. Cần chủ động thử:

| Sự cố | Đường rủi ro | Hành vi an toàn mong đợi |
|---|---|---|
| **Policy service timeout** | Shared executor bỏ authorize để hoàn tất job. | Không thực hiện operation nhạy cảm khi chưa ALLOW; retry giới hạn hoặc trả lỗi tạm. |
| **Cache trả stale ALLOW** | Quyền đã bị thu hồi vẫn được tái sử dụng. | TTL/invalidation phù hợp; không áp dụng quyết định sai ngữ cảnh. |
| **DB pool exception** | Session tenant/role còn sót sang request sau. | Transaction cleanup, reset state hoặc loại connection lỗi khỏi pool. |
| **Broker redelivery** | Worker thực hiện side effect lần hai. | Idempotency theo logical operation, kiểm tra trạng thái và đối soát. |
| **KMS không sẵn sàng** | Fallback sang key hard-coded hoặc bỏ xác minh. | Không dùng secret/cơ chế yếu hơn không được duyệt; tác vụ cần key phải dừng/giảm chức năng an toàn. |
| **Runner crash** | Output tạm của tenant A trở thành input của B. | Scope dữ liệu theo job, cleanup/ownership và khôi phục có kiểm soát. |
| **CI/CD failure** | Workflow recovery chạy bằng quyền admin chung. | Recovery path có quyền và phê duyệt rõ, không nâng đặc quyền mặc định. |
| **Audit sink lỗi** | Mất bằng chứng, cho phép xử lý nhạy cảm không kiểm soát. | Theo policy: buffer bền, hạn chế thao tác hoặc dừng khi audit bắt buộc không thể bảo đảm. |
| **Quota service lỗi** | Một tenant không bị giới hạn tài nguyên và làm nghẽn mọi tenant. | Giới hạn cục bộ/cấu hình an toàn; không chuyển thành unlimited. |

Fail secure không bắt buộc mọi chức năng dừng hoàn toàn. Luồng không phụ thuộc kiểm soát bị lỗi có thể tiếp tục nếu đã được phân tích độc lập. Nhưng **không được tự biến lỗi thành quyền mới hoặc đường truy cập rộng hơn**.

## 20. Kiểm soát phòng vệ chiều sâu mà không tạo lỗi chung

Nếu API, gateway và worker đều tin cùng một header tenantId tự khai thì ba lớp này **không độc lập**. Cần thiết kế những ràng buộc bổ trợ:

1. **Gateway** xác thực caller và xây ngữ cảnh danh tính tin cậy.
2. **API nghiệp vụ** kiểm tra user được thực hiện action trên resource.
3. **Job registry/consumer** xác minh job được tạo từ nguồn có thẩm quyền, còn hợp lệ và đúng scope.
4. **DB/IAM** giới hạn role và dữ liệu worker có thể truy cập.
5. **KMS/storage** chỉ cho action/keys/objects phù hợp; không cấp credential admin cho worker.
6. **Control plane** giới hạn deploy/assume role/modify policy, tránh đường gián tiếp.
7. **Audit/monitoring** giúp phát hiện và điều tra hành vi bất thường.

Không nhất thiết mọi lớp đều cần quyết định business policy giống nhau, nhưng mọi đường phải có **điểm thực thi quyền đủ mạnh và không dễ bị bypass**.

### 20.1. Điều nghịch lý của cơ chế dùng chung

Tập trung một policy engine có thể làm ít code sai hơn, nhưng cũng tăng hậu quả khi policy engine/config của nó bị chiếm. Giải pháp không phải sao chép engine vô hạn; thay vào đó:

- Giới hạn quyền sửa policy và phạm vi policy.
- Dùng policy-as-code, review và kiểm thử.
- Tách quyết định quyền khỏi quyền thực thi side effect.
- Hạn chế quyền của workload ngay cả khi policy tầng ứng dụng có lỗi.
- Xác minh và giám sát cấu hình quan trọng ở các ranh giới độc lập tương đối.

## 21. Đánh đổi giữa dùng chung và tách biệt

| Lựa chọn | Ưu điểm | Chi phí/rủi ro | Khi nào cân nhắc |
|---|---|---|---|
| **Thư viện bảo mật dùng chung, runtime tách** | Đồng nhất logic, giảm duplicated implementation. | Cần cập nhật thư viện ở nhiều dịch vụ; lỗi thư viện có phạm vi rộng. | Có nhiều service cùng cần một primitive/validation chuẩn. |
| **Gateway/policy tập trung** | Quản lý nhất quán, audit tập trung. | Có điểm thất bại chung, nguy cơ sai cấu hình chính sách chung. | Nền tảng đa dịch vụ cần điều hành truy cập tập trung. |
| **Worker chung quyền rộng** | Dễ triển khai ban đầu. | Blast radius lớn, confused deputy và quyền khó chứng minh. | Nên tránh với chức năng/tài sản khác mức nhạy cảm. |
| **Worker theo nhiệm vụ, broker chung có policy hẹp** | Giảm quyền từng worker và vẫn dùng chung nền tảng điều phối. | Nhiều identity, cấu hình và kiểm thử policy. | Tác vụ nhiều loại quyền, dữ liệu đa tenant. |
| **Cơ chế tách theo tenant/nhóm tenant** | Giảm ảnh hưởng chéo, cải thiện quota và quyền dữ liệu. | Tốn tài nguyên, complexity vận hành. | Tenant nhạy cảm, yêu cầu cô lập/khả dụng cao. |
| **Account/project riêng và control plane tách** | Giảm quyền chung, ranh giới quản trị mạnh hơn. | Chi phí triển khai, quan sát, backup và cập nhật tăng. | Tài sản có tác động lớn hoặc rủi ro lan rộng không chấp nhận được. |

Nguyên tắc ra quyết định: **chia sẻ những thành phần không làm chuyển quyền giữa các chủ thể; tách hoặc giới hạn những thành phần có quyền mạnh và trạng thái nhạy cảm**. Không nên hy sinh tính chính xác của authorization chỉ để giữ một code path “tái sử dụng tối đa”.

## 22. Mẫu ADR đánh giá đường privilege escalation

~~~text
Quyết định:
  Không cho shared automation runner thực thi command tùy ý bằng admin role.
  Dùng job registry có thẩm quyền, worker identity theo nhiệm vụ
  và operation broker kiểm tra action/resource/tenant.

Tài sản:
  Report của nhiều tenant, payment API, KMS signing key, IAM, backup,
  output storage và audit.

Threat model:
  User tenant A, producer ít quyền hoặc plugin có thể kiểm soát payload.
  Một runtime worker có thể bị chiếm; IAM/control-plane compromise
  được kiểm tra như kịch bản riêng.
  Không giả định attacker có secret production hoặc cloud root.

Cơ chế chung:
  Gateway, policy engine, queue, cache, DB pool, storage, CI/CD,
  operation broker.

Bất biến:
  Caller không dùng quyền executor để đọc/sửa tài nguyên ngoài scope.
  Không action nhạy cảm nào chỉ dựa vào tenant/role từ input client.
  Đường queue/DLQ/replay/legacy không bỏ qua policy.
  Key và credential không cấp rộng hơn nhu cầu từng workload.
  Policy ERROR/INDETERMINATE không được hiểu thành ALLOW.

Điểm thực thi:
  Verify caller identity và token audience.
  API policy theo action/resource/context.
  Job registry/server-side scope và worker validation.
  DB/IAM/KMS/storage role theo tác vụ.
  CI/CD tách deploy khỏi quyền nâng IAM.
  Cache context + TTL/invalidation.

Kiểm thử:
  LCM-01..LCM-26; user A/B; test worker credentials,
  control-plane role, shared state, concurrency, retry và faults.
  Quan sát HTTP + DB, queue, KMS, storage, audit và side effects.

Rủi ro còn lại:
  Lỗi policy engine chung, control-plane admin, runtime escape,
  thông tin đã được export không thể thu hồi tuyệt đối,
  tài nguyên chia sẻ có thể ảnh hưởng availability.

Owner và thời hạn:
  Security owner, platform owner; mốc review khi thay IAM,
  thêm action, thay queue/cache/policy hoặc cập nhật plugin.
~~~

ADR không tự bảo đảm an toàn; nó giúp liên kết **đường quyền → kiểm soát → bằng chứng**, để khi có tính năng mới không vô tình mở quyền của một cơ chế chung.

## 23. Những ngộ nhận cần tránh

**“Đã có authentication thì shared executor có thể làm mọi tác vụ.”** Authentication chỉ nhận diện caller; không chứng minh họ được quyền trên từng action/resource. Cần policy nghiệp vụ và quyền runtime tối thiểu.

**“Cùng dùng một thư viện bảo mật luôn vi phạm least common mechanism.”** Chia sẻ thư viện không nhất thiết chia sẻ credential hoặc trạng thái thực thi. Rủi ro cần đánh giá là quyền và kênh tác động chung.

**“Một gateway chung đã có chính sách nên mọi backend an toàn.”** Backend có thể được gọi trực tiếp, token có thể sai audience, hoặc quyền theo đối tượng chưa được kiểm tra. Phải xem đường bypass.

**“Service account riêng nhưng cùng quyền admin vẫn là cách ly.”** Danh tính khác nhau nhưng blast radius vẫn rộng nếu mỗi account có quyền như nhau trên toàn hệ thống.

**“Message trong queue nội bộ luôn đáng tin.”** Producer bị chiếm, replay, DLQ và schema hợp lệ vẫn có thể kích hoạt hành động trái quyền. Consumer phải kiểm tra nguồn, trạng thái và quyền.

**“Cache ALLOW áp dụng lại được nếu cùng resource.”** Quyền còn phụ thuộc subject, action, tenant, thời gian và policy version. Cache key thiếu ngữ cảnh có thể chuyển quyền giữa user.

**“KMS giữ private key thì caller được ký mọi thứ.”** Quyền Sign là capability mạnh. Phải giới hạn nội dung, key, mục đích và phê duyệt.

**“Người không có cloud admin thì không thể leo lên cloud admin.”** Quyền deploy, sửa workflow, assume-role hoặc sửa trust policy có thể là đường nâng quyền gián tiếp.

**“HTTP 403 chứng minh không có privilege escalation.”** Side effect có thể đã xảy ra trước đó; cần kiểm tra DB, queue, external API, storage và audit.

**“Tách mỗi service một container là đủ.”** Container có thể dùng chung kernel, network, token và control plane; cần kiểm tra ranh giới quyền thực tế.

**“Least common mechanism đòi tách biệt toàn bộ hạ tầng.”** Chia sẻ có thể có lợi cho tính nhất quán và chi phí. Điều cốt lõi là **không tạo kênh chuyển đặc quyền ngoài ý muốn** và kiểm chứng mọi quyền quan trọng.

## 24. Câu hỏi tự đánh giá

1. Vì sao một shared executor có quyền admin là rủi ro ngay cả khi tất cả caller đều đăng nhập hợp lệ?
2. Phân biệt least common mechanism với least privilege, complete mediation và compartmentalization.
3. Thế nào là confused deputy? Mô tả một trường hợp caller ít quyền khiến service có quyền cao thực hiện hành động thay mình.
4. Vì sao tenantId do client gửi không thể là nguồn quyền duy nhất cho DB hoặc worker?
5. Một token có chữ ký hợp lệ nhưng được cấp cho API A. Vì sao API B cần kiểm tra audience?
6. Một cache ALLOW chỉ dùng resourceId có thể dẫn đến nâng quyền ra sao? Khi thu hồi quyền, cần kiểm tra những gì?
7. Connection pool DB chung có thể rò tenant context trong điều kiện nào? Vì sao transaction/connection reset quan trọng?
8. Một plugin gửi event tới worker có quyền thanh toán. Cần kiểm tra những ranh giới nào trước khi tạo side effect?
9. Một role CI/CD không có quyền truy cập KMS trực tiếp nhưng có quyền deploy signing service. Nó có thể tạo đường quyền gián tiếp nào?
10. KMS chỉ hỗ trợ Sign và không xuất private key. Điều này có đủ để một endpoint sign(payload tùy ý) an toàn không?
11. Nếu service policy timeout, tại sao không được mặc định cho phép một giao dịch nhạy cảm?
12. Một job đã được phê duyệt nhưng user bị thu hồi quyền trước khi chạy. Chính sách nào cần được xác định và test?
13. Vì sao việc chỉ bảo vệ REST API nhưng bỏ đường DLQ replay có thể vi phạm complete mediation?
14. Một user có thể gửi URL tùy ý cho service HTTP proxy. Điều gì khiến service này trở thành đường leo quyền hoặc lộ dữ liệu?
15. Trình bày cách dùng quyền runtime của report worker để kiểm chứng nó không đọc DB tenant B, ký bằng KMS hoặc đổi IAM.
16. Trong trường hợp cache, DB pool và runner dùng chung, trường hợp nào cần thử concurrency để phát hiện rò trạng thái từ caller trước?
17. Một kiến trúc tách worker theo chức năng nhưng dùng chung role cloud admin có giảm blast radius thực sự không? Vì sao?
18. Ngoài HTTP response, những hệ thống nào cần quan sát để chứng minh một yêu cầu trái quyền không tạo side effect?
19. Khi nào nên giữ gateway/policy tập trung và khi nào cần tách control plane hoặc quyền thực thi?
20. Một ADR đánh giá privilege escalation qua shared mechanism cần ghi những bất biến, đường quyền, bằng chứng và rủi ro còn lại nào?

**Kết luận:** **Kiểm tra privilege escalation qua cơ chế chung** là xem xét liệu người dùng, service hoặc plugin ít quyền có thể sử dụng **danh tính, trạng thái hoặc quyền mạnh của một thành phần dùng chung** để đạt tác động ngoài phạm vi được cấp hay không. Least common mechanism không cấm tái sử dụng code hoặc hạ tầng; nó yêu cầu **giảm chia sẻ quyền và kênh tương tác nguy hiểm**, hạn chế API tổng quát, phân tách identity, làm rõ ranh giới ủy quyền và bảo vệ các đường phụ như cache, queue, KMS, CI/CD và plugin broker. Kiểm thử bằng danh tính thực, đầu vào trái quyền, concurrency, fault injection và bằng chứng side effect cuối cùng mới chứng minh được rằng một cơ chế dùng chung **không trở thành lối đi leo thang đặc quyền**.
