# Quyền của user và quyền của service

Trong một ứng dụng hiện đại, một thao tác hiếm khi chỉ do một người dùng thực hiện trực tiếp. Khi nhân viên bấm **“Xuất báo cáo”**, trình duyệt gửi yêu cầu đến API; API tạo job; worker chạy nền truy vấn cơ sở dữ liệu, ghi tệp vào kho lưu trữ và gửi thông báo. Trên đường đi có ít nhất **hai nhóm chủ thể mang quyền**: người dùng (*user*) và các dịch vụ, tiến trình hoặc tài khoản máy (*service/workload*).

Một sai lầm phổ biến là nghĩ rằng “người dùng đã đăng nhập thì service có thể dùng toàn bộ quyền của mình để đáp ứng yêu cầu” hoặc “lời gọi đến từ mạng nội bộ thì đương nhiên đáng tin”. Điều đó có thể tạo lỗi **confused deputy**: một service có quyền cao bị người gọi dẫn dắt để thực hiện hành động mà người gọi vốn không được phép.

Trong chủ đề **Least privilege (đặc quyền tối thiểu)** của secure design, chúng ta phải xác định rõ **ai yêu cầu, ai thực thi, hành động nào được phép, trên tài nguyên nào và dưới điều kiện nào**. Quyền user và quyền service có mục đích và vòng đời khác nhau; khi yêu cầu đi qua ranh giới tin cậy, cả hai nhóm quyền đều phải được kiểm soát.

## 1. Danh tính, xác thực và phân quyền

Ba khái niệm cần tách biệt:

- **Identity (danh tính):** chủ thể cụ thể, ví dụ user U142, workload report-worker-prod hoặc job đồng bộ chạy định kỳ. Danh tính có thể thuộc người hay máy.
- **Authentication (xác thực):** cách chứng minh chủ thể đó là ai, chẳng hạn phiên người dùng đã xác minh, token có chữ ký hợp lệ, danh tính workload do nền tảng cấp hoặc chứng chỉ mTLS.
- **Authorization (phân quyền):** quyết định chủ thể được **làm hành động gì trên tài nguyên nào** theo chính sách, thời gian và bối cảnh.

Một quyết định quyền thường xem xét:

~~~text
subject  = ai đang yêu cầu hoặc thực thi?
action   = read, export, write, approve, delete...?
resource = invoice nào, report nào, bucket nào?
context  = tenant, môi trường, thời điểm, trạng thái, policy hiện hành?
decision = ALLOW, DENY hoặc INDETERMINATE?
~~~

**Xác thực thành công không đồng nghĩa được phép thực hiện mọi thao tác.** Tương tự, một service có khả năng kỹ thuật truy cập DB không mặc nhiên được phép trả toàn bộ dữ liệu DB cho bất kỳ user nào. Quy tắc nghiệp vụ và giới hạn hạ tầng phải được thực thi ở các ranh giới phù hợp.

## 2. So sánh quyền user và quyền service

| Tiêu chí | Quyền của user | Quyền của service |
|---|---|---|
| **Chủ thể** | Người dùng cụ thể, nhóm hoặc vai trò nghiệp vụ. | API, worker, scheduler, dịch vụ hệ thống hoặc workload. |
| **Mục tiêu** | Quy định thao tác nghiệp vụ và dữ liệu user được phép sử dụng. | Quy định tài nguyên kỹ thuật và API mà service có thể truy cập để thực hiện nhiệm vụ. |
| **Ví dụ** | Xem hóa đơn tenant A; xuất báo cáo phòng kế toán; duyệt thanh toán đến hạn mức. | Đọc bảng báo cáo; nhận message từ queue; ghi object vào bucket tạm; gọi API thanh toán. |
| **Nguồn chính sách** | RBAC, ABAC, quan hệ sở hữu, tenant, trạng thái đối tượng, hạn mức. | IAM, service account, policy mạng, quyền DB, OAuth scope, tài nguyên được cấp. |
| **Vòng đời** | Tuyển dụng, đổi nhóm, cấp/thu hồi vai trò, kết thúc phiên. | Triển khai, thay đổi workload, luân chuyển credential, ngừng service. |
| **Kiểm toán** | Ai yêu cầu, hành động, dữ liệu, kết quả và lý do. | Service nào thực thi, dùng danh tính/role nào, gọi tài nguyên nào, thay mặt ai nếu có. |
| **Rủi ro quá quyền** | Tài khoản bị chiếm lạm dụng hành vi nghiệp vụ. | Workload bị chiếm có thể đọc/sửa hàng loạt dữ liệu hoặc xâm nhập hạ tầng. |

Ví dụ: nhân viên được quyền **xem hóa đơn tenant A** nhưng không có quyền **xóa bucket lưu hóa đơn**. Worker xuất báo cáo được quyền **ghi tệp vào prefix tạm** nhưng không cần quyền quản trị cloud, xóa backup hay đọc dữ liệu tenant khác.

Đặc quyền tối thiểu áp dụng **độc lập cho từng loại chủ thể**: user được cấp sát nhu cầu nghiệp vụ, service được cấp sát nhiệm vụ kỹ thuật. Để bảo vệ dữ liệu, quyền hạ tầng rộng của service không được thay thế kiểm tra quyền nghiệp vụ đối với user.

### 2.1. User role không phải DB role

Vai trò “kế toán” trong ứng dụng có thể cho phép xem và xuất báo cáo, nhưng tài khoản đăng nhập vào DB là tài khoản của service; user không nhất thiết có tài khoản DB. Service phải chuyển yêu cầu nghiệp vụ thành thao tác DB trong phạm vi an toàn. Không thể chỉ nói “DB account có quyền SELECT” để kết luận user được đọc mọi bản ghi được SELECT.

### 2.2. Service account không phải nhân viên ảo

Service account có thể chạy độc lập ngoài giờ hành chính, không có người dùng trực tiếp. Nó vẫn cần **chủ sở hữu, mục đích, chính sách được cấp, môi trường, vòng đời và dấu vết hoạt động**. Dùng tài khoản người thật với mật khẩu dài hạn cho job tự động làm việc thu hồi quyền và truy nguyên trở nên khó khăn.

## 3. Phân biệt requester và executor

Một yêu cầu qua nhiều service cần xác định hai chủ thể khác nhau:

1. **Requester:** người hoặc hệ thống khởi tạo yêu cầu; phải có quyền với kết quả nghiệp vụ.
2. **Executor:** service thực hiện thao tác bằng danh tính workload của nó; chỉ được dùng tài nguyên kỹ thuật trong phạm vi nhiệm vụ.

Sơ đồ xử lý báo cáo:

~~~mermaid
flowchart LR
    U["User tenant A"] -->|"Phiên đã xác thực"| A["Report API: kiểm tra quyền"]
    A -->|"Job đã ràng buộc phạm vi"| Q["Queue"]
    Q --> W["Worker: workload identity riêng"]
    W -->|"DB role tối thiểu"| DB[("DB: dữ liệu tenant")]
    W -->|"Ghi tệp tạm"| OBJ[("Object storage riêng tư")]
    A --> LOG["Audit: requester và executor"]
    W --> LOG
~~~

Điểm kiểm soát theo luồng:

- **Gateway/API:** xác minh danh tính user, kiểm tra action + resource + tenant, phân tách quyền xem và quyền xuất.
- **Queue:** job được tạo từ ngữ cảnh đã xác thực ở phía server; các trường tenant, user, report và phạm vi dữ liệu không được tin nguyên vẹn từ client.
- **Worker:** dùng credential service riêng để đọc dữ liệu và ghi tệp theo quyền tối thiểu; xác minh job hợp lệ và kiểm tra lại quyền khi chính sách yêu cầu.
- **Kho tệp:** private theo mặc định, quyền theo bucket/prefix, thời hạn xóa và luồng tải phải có phân quyền.
- **Audit:** ghi cả người yêu cầu và service thực thi để điều tra đúng nguyên nhân nếu xảy ra bất thường.

### Ba kiểu thực thi phổ biến

| Kiểu | Nguồn quyền | Ví dụ |
|---|---|---|
| **User-initiated** | Quyền user trên tài nguyên kết hợp quyền kỹ thuật của service. | User A xuất báo cáo tenant A. |
| **Delegated/on-behalf-of** | Quyền ủy nhiệm hợp lệ, giới hạn đối tượng nhận và phạm vi, kết hợp policy của dịch vụ đích. | API gọi dịch vụ tài liệu thay mặt user đang đăng nhập. |
| **Service-initiated** | Quyền service/job và các điều kiện nhiệm vụ được phê duyệt; không có user phiên hiện tại. | Scheduler xóa file tạm hết hạn; worker chạy đối soát định kỳ. |

**Không ép mọi lời gọi nội bộ phải mang token user.** Một job bảo trì không có user tương tác vẫn hợp lệ nếu có danh tính workload và policy riêng. Ngược lại, **có token service không chứng minh user đã được ủy quyền**.

## 4. Quyền hiệu lực khi một service hành động thay mặt user

Với luồng user yêu cầu hành động nghiệp vụ, một mô hình an toàn là:

~~~text
CHO PHÉP HÀNH ĐỘNG KHI:
    requester được phép thực hiện action trên resource trong context
AND executor được phép dùng operation kỹ thuật trên destination
AND các ràng buộc tài nguyên / tenant / trạng thái vẫn hợp lệ

Nếu một điều kiện bắt buộc không xác minh được:
    không thực hiện thao tác nhạy cảm.
~~~

Đây là **nguyên tắc thiết kế**, không phải thuật toán có thể copy cho mọi sản phẩm IAM. Chính sách thực tế có thể dùng RBAC, ABAC, ReBAC, OAuth hoặc các luật nghiệp vụ riêng. Quan trọng là không làm mất các điều kiện cần thiết khi request chuyển từ service A sang service B.

### 4.1. Nếu service có quyền dữ liệu rộng hơn một user?

Một API dùng chung có thể kết nối DB bằng role đọc nhiều tenant, trong khi user riêng chỉ được xem tenant mình. Điều đó có thể là một lựa chọn triển khai, nhưng tạo **rủi ro ảnh hưởng lớn** khi ứng dụng thiếu kiểm tra quyền hoặc bị chiếm.

Các biện pháp hạn chế: tách workload khi cần, dùng DB role riêng, ràng buộc tenant tại query, Row-Level Security (RLS) phù hợp, kiểm tra quyền theo đối tượng ở API và kiểm tra log. Nếu DB RLS dựa hoàn toàn vào tenant context do ứng dụng đặt, cần đánh giá khả năng ứng dụng bị chiếm hoặc gán nhầm context; RLS không tự động độc lập hoàn toàn với API.

### 4.2. Confused deputy

Giả sử report worker có quyền đọc hóa đơn cả tenant A và B, còn user A chỉ được đọc A. User gửi tenant B trong payload. Nếu worker tin tham số đó và sử dụng quyền DB của nó để xuất B, user đã **mượn đặc quyền của worker** để vượt quyền.

Để tránh lỗi này: API kiểm tra quyền nghiệp vụ **theo tài nguyên cụ thể**, không tin tenant client tự khai; worker chỉ sử dụng ngữ cảnh đã kiểm chứng; DB và storage hạn chế quyền; log phục vụ phát hiện và đối soát.

## 5. Ví dụ chi tiết: xuất CSV trong SaaS nhiều tenant

Giả sử nền tảng có hai nhóm user và ba service:

- **Kế toán tenant A:** xem và xuất giao dịch của tenant A.
- **Quản trị tenant A:** cấp quyền cho thành viên tenant A, nhưng không có quyền quản trị toàn bộ nền tảng.
- **Report API:** tiếp nhận request, xác thực user, kiểm tra policy và tạo job.
- **Report worker:** truy vấn dữ liệu, tạo CSV và ghi tệp tạm.
- **Notification service:** gửi sự kiện hoàn tất, không cần đọc nội dung CSV.

### 5.1. Ma trận quyền

| Chủ thể | Quyền thực sự cần | Quyền nên tránh |
|---|---|---|
| Kế toán tenant A | Xem/xuất báo cáo được phân công thuộc A. | Xem tenant B; thay IAM; đọc secret. |
| Quản trị tenant A | Quản lý thành viên và role trong A theo quy tắc. | Cấp vai trò quản trị nền tảng hoặc quyền tenant B. |
| Report API | Kiểm tra quyền, tạo job, đọc trạng thái, yêu cầu tải an toàn. | Xóa backup, quản trị cluster, tự thay policy IAM. |
| Report worker | Đọc tập dữ liệu đủ điều kiện; ghi object vào prefix export tạm. | Sửa dữ liệu nguồn, đọc mọi secret, xóa bucket production. |
| Notification service | Nhận event metadata và gửi thông báo. | Đọc bảng giao dịch hoặc tải CSV. |

### 5.2. Ví dụ không an toàn

~~~typescript
// SAI: service có quyền DB rộng và tin tenantId do client tự gửi.
async function exportReport(request: Request) {
  const tenantId = request.body.tenantId;
  const rows = await adminDb.queryAllTransactions({ tenantId });
  return createCsv(rows);
}
~~~

Người đã đăng nhập tenant A chỉ cần đổi tenantId thành B để khai thác nếu API không kiểm tra quyền theo tài nguyên. Việc gateway xác thực đúng token **không giải quyết** quyền đọc dữ liệu của B.

### 5.3. Thiết kế có kiểm tra hai phía

~~~typescript
// Mã minh họa, helper chỉ đại diện các chính sách cần triển khai.
async function createExport(ctx: AuthenticatedContext, input: ExportInput) {
  // ctx được tạo từ xác thực phía server, không tin body/header tự khai.
  if (!ctx.authenticated) return { status: 401 };
  if (!isValidInput(input)) return { status: 400 };

  const report = await reports.getMetadata(input.reportId);
  const decision = await policy.evaluate({
    actorId: ctx.userId,
    tenantId: ctx.tenantId,
    action: "reports.export",
    resource: report
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Tenant và các trường được phép lấy từ dữ liệu đã xác minh.
  const job = await reportQueue.enqueue({
    requesterId: ctx.userId,
    tenantId: ctx.tenantId,
    reportId: report.id,
    allowedFields: getAllowedFields(ctx, report)
  });
  return { status: 202, jobId: job.id };
}

// Worker dùng workload identity riêng với quyền đọc/ghi tối thiểu.
// Cần bảo vệ ngữ cảnh job, ràng buộc query và tái kiểm tra khi cần.
// API tải phải kiểm tra lại quyền người tải trên job/object.
~~~

Ở đoạn trên, **ALLOW** phải được kiểm tra trên đối tượng và tenant thực; việc tìm thấy báo cáo trong DB không đủ để cấp quyền. Worker không dùng một tài khoản DB superuser chỉ vì điều đó dễ triển khai. Các bước còn phải bổ sung: kiểm soát queue, quota, validation, chống job trùng, giới hạn tài nguyên, thu hồi quyền, quản lý vòng đời tệp, audit và xử lý lỗi mạng.

### 5.4. User bị thu hồi quyền trong lúc job chạy

User A được quyền lúc 10:00, tạo job; đến 10:05 quyền bị thu hồi; 10:30 worker mới xử lý. Cần có quy tắc rõ về:

1. **Thời điểm quyền có hiệu lực:** tại lúc tạo job, trước khi chạy, trước khi cấp tải hay cả ba?
2. **Phạm vi đã chốt:** chính sách nào cho phép dùng snapshot quyền, giới hạn đến khi nào, dữ liệu nhạy cảm thuộc nhóm nào?
3. **Đường thu hồi:** hủy job, chặn tải và xóa object tạm ra sao?
4. **Tệp và URL đã cấp:** URL ký sẵn thường hoạt động như *bearer credential* đến khi hết hạn; nếu cần thu hồi tức thời có thể phải tải qua điểm xác thực có kiểm tra lại quyền.

Với dữ liệu nhạy cảm, **kiểm tra lại quyền trước lúc chạy và tải** thường là lựa chọn phù hợp khi chính sách yêu cầu thu hồi kịp thời. Phải kiểm thử trạng thái job đang chờ, đang chạy và đã hoàn tất, cũng như tình huống service không thể xác định quyền.

## 6. Phân quyền giữa các service

“Lời gọi nội bộ” không mặc định an toàn. Khi service A gọi service B, cần phân tách:

- **Service authentication:** B xác minh danh tính workload A bằng token hợp lệ, workload identity hoặc mTLS được quản lý đúng.
- **Service authorization:** B kiểm tra A có quyền gọi endpoint và hành động được yêu cầu, trên tài nguyên tương ứng không.
- **User delegation:** nếu B thực hiện tác vụ thay mặt user, B phải bảo toàn phạm vi ủy nhiệm và áp dụng policy của mình. Token service đơn lẻ không chứng minh quyền của user gốc.
- **Data authorization:** ngay cả lời gọi service đã hợp lệ vẫn cần giới hạn dữ liệu và tenant được xử lý.

### 6.1. Scope, audience và token

Một token cần được xác minh đầy đủ theo cơ chế sử dụng: chữ ký, issuer, audience, thời hạn hiệu lực, chủ thể và phạm vi quyền. Scope như **reports.read** chỉ là quyền gọi một nhóm API; **không tự động** chứng minh được quyền xem từng báo cáo hoặc tenant.

Trong luồng *on-behalf-of*, nên dùng cơ chế ủy quyền/token exchange do nền tảng danh tính hỗ trợ, cấp token đúng đối tượng nhận và quyền cần dùng. Không tái sử dụng tùy tiện access token được phát hành cho API khác, và **không đặt service credential trong mã JavaScript phía trình duyệt hoặc ứng dụng mobile**.

### 6.2. Cấp credential service

| Phương án | Cách giới hạn quyền | Rủi ro cần quản lý |
|---|---|---|
| **Workload identity từ nền tảng** | Liên kết workload cụ thể với role IAM tối thiểu, trust relationship đúng issuer/subject/audience. | Cấu hình trust quá rộng cho phép workload khác giả mạo. |
| **Token được cấp động, ngắn hạn** | Scope và audience hẹp, TTL ngắn, quy trình cấp/thu hồi rõ. | Token bị lộ qua log hoặc được cấp sai phạm vi. |
| **mTLS** | Xác minh danh tính peer và bảo vệ kết nối, quản lý chứng chỉ. | Nhầm lẫn việc có chứng chỉ với có quyền mọi API. |
| **API key/secret dài hạn** | Dùng secret manager, giới hạn phạm vi, luân chuyển, giám sát. | Lộ secret bị khai thác lâu, khó truy vết nếu nhiều service dùng chung. |

Nên ưu tiên danh tính workload và credential ngắn hạn khi hạ tầng hỗ trợ. Nếu một service bị xâm nhập, mục tiêu là credential của nó **không đủ** để thay đổi IAM toàn cục, truy cập mọi tenant hay xóa backup.

## 7. Least privilege tại từng ranh giới tin cậy

| Lớp | Quyền nên có | Sai lầm thường gặp |
|---|---|---|
| **Client/UI** | Chỉ thấy dữ liệu và chức năng theo phiên; không giữ service secret. | Ẩn nút thay cho phân quyền API; nhúng admin key vào ứng dụng. |
| **Gateway** | Xác thực, kiểm soát đường đi và giới hạn tải; chỉ tin header danh tính do điểm tin cậy xác lập. | Cho phép client giả header user/tenant rồi chuyển cho backend. |
| **API nghiệp vụ** | Phân quyền action + resource + tenant + trạng thái; quyền hạ tầng riêng. | Chỉ kiểm tra “đã đăng nhập”, không kiểm tra ID tài nguyên. |
| **Worker/job** | Chỉ nhận loại job hợp lệ, giới hạn DB và kho tệp được ghi. | Dùng chung quyền DB admin cho mọi worker. |
| **Database** | Role theo bảng/thao tác, giới hạn dữ liệu, RLS khi thích hợp. | Service runtime dùng superuser hoặc quyền bypass RLS. |
| **Object storage** | Bucket/prefix đúng nhiệm vụ, private by default, TTL. | Service export được xóa backup hoặc cấp URL công khai. |
| **CI/CD** | Chỉ deploy môi trường cần thiết; tách quản lý secret, IAM, production. | Một token pipeline có thể sửa tất cả policy và tắt audit. |
| **Audit/backup** | Quyền ghi sự kiện, lưu giữ/khôi phục do miền quyền khác kiểm soát. | Service có thể xóa dấu vết và backup của chính nó. |

Các lớp phải bổ trợ nhau: kiểm tra nghiệp vụ ở API, giới hạn kỹ thuật ở DB/storage và kiểm toán riêng. **Độc lập chỉ tương đối**: nếu RLS tin hoàn toàn tenant context do API tự đặt, một API bị chiếm có thể làm thay đổi giả định bảo vệ của DB. Vì vậy, cần kiểm tra các đường bỏ qua và nguyên nhân lỗi chung.

## 8. Vòng đời cấp quyền và thu hồi

### 8.1. Với user

Quyền user gắn nhiệm vụ, tổ chức, dự án và thời hạn; việc cấp quyền quan trọng cần người phê duyệt có trách nhiệm. Khi user đổi vai trò hoặc rời tổ chức, phải thu hồi quyền, phiên đăng nhập và token liên quan theo chính sách. Định kỳ rà soát quyền tồn dư, quyền admin không dùng và trường hợp một người có thể tự cấp hoặc tự duyệt đặc quyền.

Vai trò quản trị tenant A không đồng nghĩa quản trị hệ thống, tenant B, hoặc hạ tầng cloud. Cần phân tách quyền theo phạm vi thực tế.

### 8.2. Với service

Mỗi service account cần owner, mục đích, môi trường, giới hạn tài nguyên và cách nhận credential. Khi chức năng thay đổi, rà soát lại role; khi ngừng service, vô hiệu danh tính và thu hồi credential. Tránh dùng chung một key giữa development, staging và production.

Quyền service không nên **tích lũy vô hạn** sau mỗi lần deploy. Có thể dùng quan sát quyền thực sự đã dùng và test luồng hợp lệ trước khi thu hẹp, để tránh ngắt dịch vụ sản xuất.

### 8.3. Quyền tạm thời và sự cố

Hoạt động hiếm gặp như sửa dữ liệu production hoặc khôi phục backup có thể dùng quyền **just-in-time**: chỉ cấp khi cần, thời hạn ngắn, xác thực mạnh, có lý do và audit. Quy trình *break-glass* cần được thiết kế trước với người chịu trách nhiệm và giám sát; không dùng credential root đại trà khi gặp lỗi.

Nếu policy service không thể trả kết quả tin cậy, hệ thống không tự cho phép thao tác nhạy cảm. Để tăng tính sẵn sàng, thiết kế dự phòng, timeout, retry có giới hạn và cache quyết định có TTL/quy tắc thu hồi phù hợp, thay vì tắt phân quyền.

## 9. Các lỗi điển hình khi trộn quyền user và service

### 9.1. Confused deputy

Service có quyền đọc mọi tenant tin một tham số do user cung cấp. Người dùng mượn quyền service để đọc dữ liệu tenant khác. **Kiểm soát:** xác thực tài nguyên và tenant ở API, dữ liệu job đáng tin, DB role hạn chế và test cross-tenant.

### 9.2. Service impersonation

Tất cả service dùng cùng API key; service ít nhạy cảm bị chiếm có thể gọi endpoint của service tài chính. **Kiểm soát:** mỗi workload một danh tính, audience/scope hẹp, service B xác thực cả danh tính lẫn quyền A, luân chuyển credential.

### 9.3. Privilege escalation

API thay role chỉ kiểm tra user đăng nhập; tenant admin tự gán quyền quản trị hệ thống. **Kiểm soát:** kiểm tra quyền của người thực hiện, người bị sửa, vai trò đích và phạm vi tenant; tách phê duyệt và ghi audit khi cần.

### 9.4. Stale authorization

Job được tạo khi có quyền nhưng thực thi sau khi user bị thu hồi. **Kiểm soát:** xác định thời điểm kiểm tra lại, TTL, hủy job, giới hạn URL tải, xóa tệp tạm.

### 9.5. Credential và role dùng chung

Nhiều worker dùng chung DB superuser, có quyền quá rộng và không truy nguyên được. **Kiểm soát:** ma trận service × resource × action; tách role, quyền theo môi trường; kiểm chứng chức năng và thu hồi credential cũ.

## 10. Kiểm thử quyền ở cả user và service

Một số bài kiểm thử cần có khi đánh giá kiến trúc:

| Kịch bản | Kết quả cần chứng minh |
|---|---|
| User A sửa invoiceId/reportId thành đối tượng tenant B. | API không cho truy cập dù user A đã đăng nhập hợp lệ. |
| User chỉ có quyền xem gọi endpoint export trực tiếp. | Service không tạo job export trái quyền. |
| Worker dùng credential riêng truy cập DB ngoài bảng/phạm vi cần thiết. | DB từ chối thao tác không được cấp. |
| Service A gửi token đến API có audience dành cho service khác. | API đích không chấp nhận token sai đối tượng nhận. |
| Client giả mạo header user/tenant hoặc scope. | Backend không tin thông tin chưa được xác thực từ client. |
| User bị thu hồi quyền giữa lúc job chờ, chạy và chuẩn bị tải. | Chính sách thu hồi có hiệu lực tại những điểm đã thiết kế. |
| Policy service timeout hoặc trả INDETERMINATE. | Thao tác nhạy cảm không được thực hiện với quyền mặc định rộng hơn. |
| Credential của notification service bị lộ. | Không thể đọc giao dịch, CSV, thay IAM hoặc xóa backup. |
| Đường quản trị và audit bị tấn công. | Quyền quản trị bị giới hạn; log quan trọng được bảo vệ trước việc xóa/sửa cùng nguyên nhân. |

Khi kiểm thử, cần quan sát không chỉ HTTP status mà cả **DB state, object được tạo, message queue, quyền thực tế và sự kiện audit**. Một API trả 403 nhưng worker vẫn tạo tệp chứa dữ liệu nhạy cảm có thể chưa đáp ứng yêu cầu.

Các chỉ số vận hành hữu ích: số quyền admin/service không sử dụng, credential quá hạn luân chuyển, tần suất truy cập chéo tenant bị chặn, lỗi phân quyền không xác định, job bị hủy do thu hồi quyền và thao tác hạ tầng ngoài mô hình dự kiến. Cần phân biệt lỗi cấu hình với truy cập trái phép thực sự khi điều tra.

## 11. Checklist trước khi quyết định kiến trúc

1. **User nào** được làm hành động gì trên đối tượng và tenant nào? Quyền có phụ thuộc trạng thái/hạn mức không?
2. **Service nào** sử dụng DB, queue, storage, network, secret và IAM? Quyền có đủ hẹp không?
3. **Ai yêu cầu, ai thực thi** và ai cấp quyền? Audit có lưu được cả hai danh tính?
4. **Ranh giới tin cậy ở đâu?** Token, role, tenant và resource có được xác minh tại điểm sử dụng?
5. **Đường gọi trực tiếp nào bỏ qua API?** Worker, DB, object storage và endpoint nội bộ có được bảo vệ?
6. **Job không có user** có danh tính, chính sách và phạm vi riêng không?
7. **Quyền thay đổi giữa luồng** được xử lý ra sao? Có thu hồi job, cache và URL tải phù hợp không?
8. **Khi phân quyền không khả dụng**, hệ thống có fail secure và hỗ trợ phục hồi không?
9. **Một credential bị chiếm** ảnh hưởng được bao nhiêu hệ thống, tenant, dữ liệu và bản sao lưu?
10. **Bằng chứng kiểm thử** có chứng minh quyền user và service đều bị giới hạn, cả khi xảy ra lỗi không?

Mẫu quyết định đơn giản:

~~~text
Chức năng: User tenant A xuất báo cáo.
Requester: user đã xác thực; có quyền reports.export trên report thuộc A.
Executor: report-worker-prod, workload identity riêng.
Quyền worker: đọc bảng dữ liệu cần thiết; ghi object tạm;
              không sửa dữ liệu nguồn hoặc xóa backup.
Ranh giới: client -> API -> queue -> worker -> DB/object storage.
Invariant: không xuất chéo tenant; không tin header tenant chưa kiểm chứng.
Khi lỗi policy: INDETERMINATE -> không tạo job, báo lỗi tạm thời.
Khi thu hồi quyền: kiểm tra lại theo chính sách trước khi chạy/tải.
Bằng chứng: test IDOR/BOLA, token service, DB role, timeout, audit.
Rủi ro còn lại: credential DB dùng chung; phát tán tệp đã tải.
Chủ sở hữu: product owner và security owner; rà soát khi dữ liệu đổi.
~~~

## 12. Câu hỏi tự đánh giá

1. User A chỉ được đọc tenant A, nhưng API có credential DB đọc mọi tenant. Vì sao không thể kết luận A được xem tenant B?
2. Worker chạy lúc nửa đêm không có user đăng nhập. Cần cấp danh tính và quyền gì?
3. Vì sao mTLS chứng minh service A là ai nhưng chưa chứng minh user được xem báo cáo?
4. Khi user bị thu hồi quyền giữa lúc job chạy, ở những thời điểm nào cần kiểm tra lại?
5. Nếu worker dùng DB admin dù chỉ cần SELECT báo cáo, nên thay đổi quyền và test ra sao?
6. Nếu gateway và API cùng tin một header tenant do client tự gửi, có thực sự bảo vệ theo chiều sâu không?
7. Khi policy service timeout, có được sử dụng quyền hạ tầng của worker để hoàn tất yêu cầu nhạy cảm không?
8. Audit cần ghi thông tin nào để phân biệt user lạm dụng quyền với service bị chiếm?

**Kết luận:** **Quyền user** quyết định hành vi nghiệp vụ mà một người được phép yêu cầu trên tài nguyên cụ thể. **Quyền service** quyết định thao tác kỹ thuật mà một workload được thực hiện trên hạ tầng, API và dữ liệu. Hai loại quyền phải được thiết kế, cấp phát và kiểm chứng riêng, đồng thời giữ rõ ngữ cảnh ủy quyền khi request đi qua nhiều dịch vụ. Kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, ranh giới tin cậy rõ ràng và xử lý lỗi theo hướng bảo vệ giúp giảm nguy cơ một user hoặc service bị chiếm quyền kéo theo truy cập trái phép trên toàn hệ thống.
