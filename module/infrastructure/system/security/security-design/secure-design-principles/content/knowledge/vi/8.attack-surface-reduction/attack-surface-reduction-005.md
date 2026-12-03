# Giảm quyền và capability exposed

Khi phát triển một hệ thống, đội ngũ thường mở thêm endpoint, cấp role mới, thêm quyền cho service account hoặc tích hợp với một hệ thống khác để hoàn thành tính năng. Những thay đổi nhỏ này tích lũy thành **attack surface (bề mặt tấn công)**: tập các điểm và khả năng mà người dùng, dịch vụ nội bộ, đối tác hoặc kẻ tấn công có thể tiếp cận và tác động lên hệ thống. Nếu quyền được cấp rộng hơn nhu cầu hoặc một chức năng nguy hiểm được phơi lộ không đúng ranh giới, một lỗi đơn lẻ có thể ảnh hưởng đến toàn bộ dữ liệu và hạ tầng.

Trong **secure design**, giảm bề mặt tấn công không có nghĩa loại bỏ mọi tính năng. Mục tiêu là **cung cấp đúng hành vi hợp lệ với ít quyền, ít điểm tiếp cận và ít khả năng nguy hiểm được mở ra nhất có thể**. Bài học tập trung vào hai biện pháp bổ trợ:

- **Giảm quyền (reduce privileges):** giới hạn chủ thể nào được thực hiện hành động gì, trên đối tượng nào, trong ngữ cảnh và thời hạn nào.
- **Giảm capability exposed:** chỉ cung cấp qua mỗi ranh giới tin cậy những năng lực thật sự cần thiết; thu hẹp mức độ tổng quát và hậu quả của từng năng lực còn lại.

Hai biện pháp này hiện thực hóa **least privilege**, **secure defaults**, **defense in depth** và **fail secure**. Chúng cũng giúp việc thiết kế API, phân quyền dịch vụ, cô lập workload và đánh giá quyết định kiến trúc trước khi triển khai có căn cứ rõ ràng.

## 1. Phân biệt quyền, capability và bề mặt tấn công

### 1.1. Quyền (permission/privilege)

Quyền là sự cho phép thực hiện hành động trên tài nguyên cụ thể. Một quyền đầy đủ phải trả lời: **ai** được **làm gì** trên **đối tượng nào**, trong **điều kiện gì**?

Ví dụ:

- Nhân viên kế toán được xem và xuất báo cáo thuộc tenant A, nhưng không được đọc báo cáo tenant B.
- Report worker được đọc các bản ghi cần xuất và ghi tệp vào một prefix trong bucket tạm, không được xóa backup.
- Service thanh toán được gọi một endpoint xác nhận giao dịch, không được sửa IAM hoặc truy cập tất cả secret.
- Người vận hành được xem tình trạng dịch vụ; quyền thay đổi cấu hình production chỉ cấp khi cần và phải được kiểm toán.

Một vai trò có tên “admin” hoặc một OAuth scope có tên “read” không đủ để kết luận phạm vi quyền: phải kiểm tra **tài nguyên, tenant, chính sách thực thi và quyền gián tiếp**.

### 1.2. Capability (năng lực có thể thực hiện)

Capability là khả năng làm một việc cụ thể mà hệ thống cung cấp, ví dụ ký dữ liệu, giải mã, tạo user, xuất toàn bộ báo cáo, thực thi truy vấn, tạo job, tải tệp hoặc sửa policy.

Nó có thể được hiện thực bằng API, endpoint quản trị, CLI, message queue, plugin, đối tượng được cấp quyền hoặc token. Trong mô hình **object-capability**, thuật ngữ capability còn mang nghĩa hẹp hơn: một tham chiếu/token mà **việc sở hữu nó** cho phép chủ thể tác động lên một đối tượng nhất định. Một URL ký sẵn để tải file có tính chất gần như một bearer capability: ai giữ URL hợp lệ có thể sử dụng quyền mà URL đại diện trong thời gian hiệu lực.

**Quyền** nói về điều chủ thể được phép làm; **capability exposed** nói về năng lực có thể được gọi hoặc khai thác qua một đường tiếp cận. Một endpoint có thể phơi lộ nhiều capability nguy hiểm nếu nhận lệnh tùy ý. Ngược lại, nhiều endpoint chỉ đọc thông tin công khai có thể có rủi ro thấp hơn.

### 1.3. Exposed theo ranh giới nào?

Một capability có thể không công khai trên Internet nhưng vẫn bị phơi lộ với service nội bộ, tài khoản quản trị, user có phiên hợp lệ hoặc đối tác. Những đường cần xem xét gồm:

- URL, cổng mạng, giao thức và các HTTP method có thể gọi.
- API nội bộ, hàng đợi, sự kiện, tác vụ định kỳ và công cụ quản trị.
- Truy cập trực tiếp tới database, storage, cache, secret manager hoặc KMS.
- Quyền chạy mã, deploy, debug, sửa cấu hình hoặc giả danh workload.
- Webhook, import, plugin, xử lý file, callback URL hoặc outbound request.
- Credential, token và liên kết tải xuống có thể bị sao chép hoặc phát tán.

**Ẩn nút trên giao diện hoặc đặt tên endpoint khó đoán không xóa khả năng thực thi của endpoint đó.** Ranh giới bảo mật phải được kiểm soát tại phía server và trên tài nguyên thực.

## 2. Hai đòn bẩy giảm attack surface phải đi cùng nhau

| Đòn bẩy | Câu hỏi thiết kế | Ví dụ | Giới hạn |
|---|---|---|---|
| **Giảm quyền** | Chủ thể nào được gọi thao tác, trên tài nguyên nào? | Chỉ user được phân công mới có quyền export đúng báo cáo/tenant. | Chủ thể hợp lệ vẫn có thể lạm dụng chức năng nằm trong phạm vi quyền. |
| **Thu hẹp capability** | Có thật sự cần mở khả năng này không? | API chỉ tạo export theo mẫu thay vì nhận SQL tùy ý. | Vẫn phải kiểm tra phân quyền và logic của mẫu. |
| **Thu hẹp đường tiếp cận** | Ai có thể kết nối tới nơi thực thi? | DB và endpoint vận hành không có đường công khai. | Service nội bộ hoặc credential bị lộ vẫn có thể tấn công. |
| **Giới hạn tác động** | Nếu một thao tác bị lạm dụng, thiệt hại tối đa là gì? | Hạn mức số dòng, phạm vi tenant, TTL token, quota và bucket tạm. | Dữ liệu và hành động trong phạm vi được cấp vẫn cần được bảo vệ. |

Một tính năng công khai cần tồn tại không nhất thiết tạo ra capability quá rộng. Chẳng hạn, người dùng cần tải sao kê, nhưng họ không cần quyền tự chọn câu SQL, vai trò service, tên bucket hoặc URL tùy ý nơi server gửi dữ liệu đến.

Hãy đặt câu hỏi thực tế: **nếu kẻ tấn công chiếm một tài khoản user, một token service hoặc một tiến trình, họ sẽ gọi được những chức năng nào và có thể gây ảnh hưởng đến bao nhiêu tài nguyên?** Câu trả lời thường cho thấy mức phơi lộ hiệu lực tốt hơn việc chỉ đếm số cổng mạng.

## 3. Lập bản đồ capability theo ranh giới tin cậy

Ranh giới tin cậy là nơi danh tính, dữ liệu hoặc quyền hạn đi từ một phạm vi kiểm soát sang phạm vi khác. Mỗi đường qua ranh giới cần xác định ai cấp phép, ai thực thi và dữ liệu nào được tin cậy.

| Ranh giới | Capability thường xuất hiện | Giải pháp thu hẹp |
|---|---|---|
| Internet → Gateway | Đăng nhập, tra cứu, export, upload, webhook, route vận hành. | Chỉ định tuyến route thực sự cần; kiểm soát phương thức, đầu vào, lưu lượng và xác thực. |
| Client → API | Đọc/sửa/xóa đối tượng, chọn tenant, tạo liên kết chia sẻ. | Kiểm tra quyền theo user + action + object + tenant; không tin role/tenant client tự khai. |
| API → Service/Queue | Tạo job, gọi dịch vụ thanh toán, phát sự kiện. | Xác thực workload, hạn chế loại lệnh, đích nhận, scope và quota. |
| Worker → DB | SELECT, UPDATE, DDL, stored procedure, đọc nhiều tenant. | DB role tối thiểu, query có tham số, giới hạn bảng và dữ liệu; RLS nếu phù hợp. |
| Worker → Storage/KMS | Đọc object, ghi file, ký, giải mã, sửa policy key. | Phân quyền theo key/bucket/prefix/operation, không cho runtime tự mở quyền quản trị. |
| Runtime → Hạ tầng | Debug shell, host filesystem, network egress, metadata service. | Hạn chế runtime privilege, filesystem, network và credential. |
| Người vận hành → Control plane | Deploy, sửa IAM, cấp secret, tắt audit, xóa backup. | Tách trách nhiệm, quyền thời hạn ngắn, phê duyệt và kiểm toán độc lập. |

Sơ đồ minh họa một kiến trúc báo cáo:

~~~mermaid
flowchart LR
    USER["User tenant A"] --> GW["Gateway: API công khai cần thiết"]
    GW --> API["Report API: quyền theo đối tượng"]
    API --> QUEUE["Queue: job có schema giới hạn"]
    QUEUE --> WORKER["Report worker: workload identity"]
    WORKER --> DB[("DB: dữ liệu theo tenant")]
    WORKER --> STORE[("Storage: prefix tạm private")]
    ADMIN["Kênh quản trị riêng"] --> CONTROL["Control plane: phân quyền mạnh"]
    CONTROL -. "Deploy có kiểm soát" .-> API
    CONTROL -. "Cấp role tối thiểu" .-> WORKER
~~~

Một đường nội bộ vẫn là attack surface nếu kẻ tấn công có thể đến nó nhờ credential bị lộ, lỗ hổng ứng dụng hoặc quyền gián tiếp. **Không dựa duy nhất vào vị trí mạng để xác định quyền.**

## 4. Giảm quyền cho người dùng, dịch vụ và người vận hành

### 4.1. Giới hạn quyền nghiệp vụ của user

Thay vì tạo role “report-admin” bao gồm mọi quyền, hãy tách các hành động:

- **View:** đọc những trường và báo cáo người dùng được phân công.
- **Export:** tạo bản sao dữ liệu ra ngoài giao diện, có quota và phạm vi rõ.
- **Share:** cấp quyền cho người nhận cụ thể và thời hạn xác định.
- **Delete:** xóa trong phạm vi và điều kiện hợp lệ.
- **Manage permissions:** thay quyền của người khác; không tự gắn vào quyền đọc hoặc export.

Mỗi hành động phải được kiểm tra **trên tài nguyên cụ thể**. Người dùng có quyền export một báo cáo không có quyền export tất cả báo cáo. Quản trị tenant A không tự động có quyền với tenant B.

### 4.2. Giới hạn quyền của service account

Service account và workload identity phải chỉ được thực hiện nhiệm vụ kỹ thuật:

- Report worker chỉ đọc bảng dữ liệu cần xuất; tài khoản DB không cần quyền sửa schema.
- Worker chỉ ghi object vào prefix export tạm; không được xóa backup hoặc thay ACL toàn bucket.
- Notification service chỉ dùng thông tin cần gửi thông báo; không cần nội dung CSV hoặc quyền DB giao dịch.
- Dịch vụ ký chỉ được thực hiện operation Sign trên key cần thiết; không được tự cấp grant hoặc thay key policy.
- Job bảo trì dùng danh tính riêng; không mượn tài khoản người thật hay root.

Quyền còn phải giới hạn **môi trường** (development/staging/production), **thời hạn** và **đường ủy quyền tiếp**. Ưu tiên token ngắn hạn, workload identity và cơ chế luân chuyển khi nền tảng hỗ trợ.

### 4.3. Quyền gián tiếp của control plane

Một người có thể không có quyền đọc dữ liệu production nhưng vẫn lấy được dữ liệu nếu họ có thể deploy mã tùy ý vào service mang quyền DB cao. Tương tự, người có quyền sửa IAM, tạo role, impersonate workload, debug memory, đổi network route hoặc tắt audit có thể mở đường vượt quyền trực tiếp.

Do đó, rà soát quyền phải bao gồm cả **đường cấp quyền và khả năng thay đổi điểm thực thi**, không chỉ danh sách quyền đọc/ghi trên dữ liệu.

Với công việc hiếm gặp, xem xét quyền **just-in-time**, xác thực mạnh, phê duyệt riêng và lưu vết. Các quyền cứu hộ cần được bảo vệ và thử nghiệm, không cấp thường trực cho toàn bộ đội ngũ.

## 5. Thu hẹp chức năng được phơi lộ trong thiết kế API

Một API có thể rất rộng dù chỉ có một endpoint. Số lượng route tự nó không đo được độ nguy hiểm.

| Thiết kế rộng | Hậu quả nếu bị lạm dụng | Capability hẹp thay thế |
|---|---|---|
| Endpoint nhận SQL tùy ý và thực thi bằng DB account mạnh. | Đọc/sửa dữ liệu ngoài dự kiến, tiêu tốn tài nguyên DB. | API lấy reportId và tham số đã định nghĩa; server chọn truy vấn có tham số. |
| Endpoint nhận command hoặc tên hàm bất kỳ. | Kích hoạt tính năng ngoài nghiệp vụ, có thể dẫn đến thực thi tùy ý. | Danh sách operation được phê duyệt, schema và quyền riêng từng operation. |
| HTTP proxy nhận URL/header tùy ý với token đối tác. | Lạm dụng credential, gửi dữ liệu tới đích ngoài ý muốn. | Broker chỉ cho gọi đích và thao tác đã được xác định, giới hạn egress. |
| API cho phép export không giới hạn khi user đăng nhập. | Lộ dữ liệu hàng loạt hoặc làm nghẽn hệ thống. | Export theo phạm vi, quyền theo tài nguyên, row limit, quota và job nền. |
| Upload chấp nhận mọi loại tệp và chạy parser có quyền cao. | Kích hoạt bề mặt lỗi trong parser, xử lý quá tải hoặc xâm nhập runtime. | Chỉ định dạng cần thiết, sandbox, giới hạn kích thước và tài nguyên. |

### 5.1. Cẩn thận với tham số làm mở rộng khả năng

Các trường như tenantId, role, objectPath, SQL, command, callbackUrl, serviceAccount hoặc destinationBucket có thể mở rộng capability nếu client điều khiển tùy ý. Với mỗi trường:

1. Xác định ai có quyền quyết định giá trị đó.
2. Kiểm tra schema, giới hạn và allowlist ở server.
3. Kiểm tra quyền theo hành động và tài nguyên thực tế.
4. Tránh cho người gọi lựa chọn secret, credential hoặc endpoint hạ tầng.
5. Ghi audit cần thiết mà không làm lộ token, URL ký sẵn hoặc dữ liệu nhạy cảm.

Nếu ứng dụng phải truy cập URL do người dùng cung cấp, cần đánh giá **SSRF**: chặn truy cập trái phép vào loopback, mạng riêng, metadata service, địa chỉ nội bộ và đích được chuyển hướng ra ngoài allowlist bằng cơ chế xác thực đích phù hợp. Việc chỉ dùng regex chuỗi URL thường không đủ, vì DNS, redirect và cách diễn giải địa chỉ có thể thay đổi.

### 5.2. UI flag, CORS và tên endpoint không phải phân quyền

Tắt một nút trên UI hoặc dùng tên đường dẫn khó đoán không ngăn client tự gửi request. Feature flag có thể hỗ trợ giảm số người dùng một tính năng, nhưng phải kiểm tra nơi thực thi, quyền sửa flag và hành vi khi hệ thống flag lỗi.

CORS giúp trình duyệt giới hạn JavaScript cross-origin đọc phản hồi theo chính sách, nhưng không ngăn mọi công cụ ngoài trình duyệt gửi yêu cầu. API vẫn cần xác thực và phân quyền server-side.

## 6. Ví dụ xuyên suốt: xuất CSV trong SaaS nhiều tenant

Một sản phẩm báo cáo cho phép nhân viên kế toán tenant A tải CSV của đúng tenant mình. Ban đầu, API dùng credential DB rộng và cho client gửi câu truy vấn:

~~~typescript
// Không an toàn: phơi lộ SQL và tin tenant do client tự chọn.
async function exportAnyReport(req: Request) {
  const tenantId = req.body.tenantId;
  const sql = req.body.sql;
  const rows = await adminDb.execute(sql, { tenantId });
  return makeCsv(rows);
}
~~~

Lỗi không chỉ nằm ở quyền DB cao. Chính API đã phơi lộ **capability thực thi truy vấn tổng quát**, trong khi nhu cầu nghiệp vụ chỉ là tạo báo cáo theo khuôn mẫu. Nếu kẻ tấn công đăng nhập hợp lệ nhưng đổi tenant, SQL hoặc điều kiện truy vấn, kiểm tra phiên đơn thuần không chặn được hành động trái quyền.

### 6.1. Thiết kế lại hợp đồng API

~~~text
POST /reports/{reportId}/exports

Đầu vào được chấp nhận:
  dateFrom, dateTo: khoảng ngày trong giới hạn policy
  fields: tập con các trường được phép xuất
  format: CSV (nếu chỉ hỗ trợ CSV)
  idempotencyKey: nhận diện retry của người yêu cầu

Không nhận:
  arbitrary SQL/command
  tenantId làm nguồn quyền
  tên service role hoặc database credential
  bucket/path đích do client tự chọn
  callback URL tùy ý
~~~

Các kiểm soát cần có:

- API xác thực requester và kiểm tra **reports.export trên report cụ thể thuộc tenant được phép**.
- Server chọn truy vấn và trường xuất trong allowlist, giới hạn số dòng, ngày, kích thước và số job đồng thời.
- Queue chỉ nhận job chứa ngữ cảnh đã được kiểm chứng; worker dùng identity riêng và quyền tối thiểu.
- Worker không được tự quyết định mở rộng tenant, chọn secret hoặc đổi vị trí lưu ra bucket công khai.
- Object storage private, có TTL và cơ chế kiểm tra quyền khi cấp download. URL ký sẵn có thể là bearer capability và thường tiếp tục có hiệu lực tới lúc hết hạn; khi cần thu hồi tức thời, cần điểm kiểm tra quyền phù hợp.
- Audit ghi ai yêu cầu, report, phạm vi, worker, kết quả và lỗi mà không ghi dữ liệu CSV, token hay URL ký sẵn.

### 6.2. Mã giả ở API an toàn hơn

~~~typescript
type ExportInput = {
  reportId: string;
  fields: string[];
  dateFrom: string;
  dateTo: string;
  idempotencyKey: string;
};

async function createExport(ctx: VerifiedContext, input: ExportInput) {
  // Helper là mô hình thiết kế, chưa phải code production.
  if (!ctx.authenticated) return { status: 401 };
  if (!isValidInput(input)) return { status: 400 };

  const report = await reportCatalog.find(input.reportId);
  if (!report) return { status: 404 };

  const decision = await policy.evaluate({
    subject: ctx.userId,
    action: "reports.export",
    resource: report,
    tenantId: ctx.tenantId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  const scope = buildApprovedExportScope(ctx, report, input);
  if (!scope.ok) return { status: 422 };

  const job = await exportQueue.enqueueIdempotent({
    requesterId: ctx.userId,
    tenantId: ctx.tenantId,
    reportId: report.id,
    fields: scope.fields,
    dateRange: scope.dateRange,
    rowLimit: scope.rowLimit
  }, input.idempotencyKey);

  return { status: 202, jobId: job.id };
}
~~~

Đoạn mã chỉ minh họa cách **không phơi lộ truy vấn tùy ý, lấy phạm vi từ nguồn đáng tin và không tạo job khi quyền chưa được xác minh**. Một triển khai thật cần bảo vệ payload queue, chống job trùng và thay nội dung khi tái dùng idempotency key, kiểm tra quyền lúc worker xử lý/tải, xử lý timeout và trạng thái job, quota, audit và bảo vệ dữ liệu tạm.

### 6.3. Thu hẹp quyền sau khi thiết kế lại

| Chủ thể | Quyền cần có | Quyền không cần có |
|---|---|---|
| User kế toán tenant A | Export báo cáo được phân công của A. | SQL tùy ý, xuất tenant B, sửa IAM, chọn bucket đích. |
| Report API | Xác thực, phân quyền nghiệp vụ, tạo và kiểm tra trạng thái job. | DB superuser, đọc mọi secret hoặc thay role service. |
| Report worker | Đọc dữ liệu báo cáo cần thiết, ghi prefix tệp tạm. | Sửa số dư, xóa backup, cấp quyền IAM, đọc bucket của tenant khác ngoài phạm vi thiết kế. |
| Notification service | Nhận event metadata cần thiết, gửi thông báo. | Đọc toàn bộ CSV và dữ liệu DB. |
| Đội vận hành | Giám sát, triển khai hoặc phục hồi theo vai trò. | Quyền thường trực thay mọi policy và xóa mọi audit/backup. |

Tác động chức năng: xuất báo cáo lớn có thể chạy bất đồng bộ, nên người dùng thấy trạng thái chờ. Đổi lại có thể giới hạn tài nguyên, thử lại an toàn, điều chỉnh quota, thu hồi job và tránh làm nghẽn API phục vụ người dùng khác.

## 7. Giảm capability ở tầng mạng, hệ điều hành, lưu trữ và khóa

### 7.1. Network ingress và egress

Không công khai DB, queue, endpoint debug, metadata service hoặc control plane khi không có nhu cầu. Dùng network policy và đường quản trị riêng để giảm khả năng tiếp cận; dịch vụ nội bộ vẫn phải xác thực/kiểm tra quyền.

Giới hạn **egress** cũng quan trọng. Nếu một service bị chiếm có thể gọi mọi địa chỉ, nó có thêm đường tới hệ thống nội bộ, metadata endpoint và nơi đưa dữ liệu ra ngoài. Chỉ cho phép những đích cần thiết, có quan sát và quy trình thay đổi phù hợp.

### 7.2. Quyền hệ điều hành và container

Ứng dụng web thông thường không cần quyền root, truy cập container runtime socket, host filesystem hoặc Linux capabilities mạnh. Tùy nền tảng có thể chạy dưới user không đặc quyền, filesystem chỉ đọc ở vị trí thích hợp, volume tối thiểu, hạn chế quyền kernel và cô lập tiến trình/tài nguyên.

Nếu công việc bảo trì hiếm gặp cần quyền cao, hãy tách thành job/endpoint có quyền giới hạn riêng. Không bật privileged mode cho toàn bộ hệ thống chỉ vì một thao tác đặc biệt.

### 7.3. Dữ liệu, object storage và bản sao

Quyền ghi một object không tự bao gồm quyền list toàn bucket, public ACL hay delete backup. Bảo vệ bucket/prefix theo mục đích và môi trường, sử dụng TTL cho tệp tạm, hạn chế liên kết chia sẻ và bảo vệ phiên tải.

Log, crash dump, cache và bản sao ở môi trường thử nghiệm cũng có thể mở rộng bề mặt nếu chứa dữ liệu nhạy cảm. Dùng data minimization, masking và thời gian lưu đúng mục đích. **Bản sao lưu phục hồi cần thiết phải được giữ và bảo vệ ở miền quyền độc lập**, không xóa vô điều kiện để giảm số bản sao.

### 7.4. Secret và quyền KMS

Một service cần ký không nhất thiết phải lấy private key; có thể dùng KMS/HSM giữ key không xuất được với API Sign được giới hạn. Tuy nhiên, **quyền Sign cũng cần policy nội dung và người yêu cầu**, vì ký dữ liệu tùy ý có thể tạo giao dịch hoặc token trái phép. Decrypt có thể trả plaintext, nên phải giới hạn quyền theo dữ liệu và đối tượng.

Tránh nhúng secret service vào ứng dụng trình duyệt hoặc image. Ưu tiên workload identity và token đúng audience, scope và thời hạn khi hỗ trợ.

## 8. Loại bỏ capability không còn được sử dụng

Quyền không dùng, endpoint phiên bản cũ, account bỏ quên, tính năng thử nghiệm, công cụ debug, tích hợp không còn hoạt động và plugin không rõ owner đều có thể trở thành đường tấn công khi bị lãng quên.

Một quy trình giảm bề mặt hợp lý:

1. Kiểm kê capability, route, credential, role và chủ sở hữu.
2. Quan sát có người dùng/service hợp lệ đang sử dụng không; xác minh luồng phụ thuộc.
3. Thống nhất thời điểm ngừng hỗ trợ, chính sách tương thích và đường chuyển đổi.
4. Tắt hoặc gỡ đúng điểm thực thi; thu hồi token/role, xóa route và tắt quyền hạ tầng liên quan.
5. Kiểm tra đường cũ không thể truy cập, không còn job/queue phụ thuộc; theo dõi sự cố chức năng sau thay đổi.

Không nên nhầm **không có traffic trong một thời gian ngắn** với **không còn nhu cầu**: chức năng đối soát, khôi phục và xử lý sự cố có thể ít chạy nhưng rất quan trọng. Những năng lực đó cần tách quyền và kiểm soát, chứ không tự động bị loại bỏ.

## 9. Phối hợp với secure defaults, defense in depth và fail secure

### 9.1. Secure defaults: capability mới mặc định chưa được cấp

Khi tạo tài nguyên, API, user hay service account mới, mặc định nên là không công khai, quyền tối thiểu, deny khi không có policy phù hợp và không phát hành secret dài hạn nếu không cần. Việc mở quyền share, export, cross-tenant hoặc admin phải là quyết định tường minh.

### 9.2. Defense in depth: nhiều kiểm soát có trách nhiệm khác nhau

Gateway xác thực và chống quá tải; API kiểm tra quyền theo tài nguyên; DB giới hạn vai trò và dữ liệu; storage kiểm soát quyền object; audit được bảo vệ riêng. **Không giả định độc lập tuyệt đối**: nếu các lớp cùng tin một header tenant do client cung cấp, một lỗi có thể vượt nhiều lớp. Phải kiểm tra nguồn thông tin, quyền quản trị và đường bypass.

### 9.3. Fail secure: lỗi không tự biến thành quyền mới

Khi policy service trả DENY, thao tác không được phép; khi timeout hoặc lỗi không xác định, không biến thành ALLOW. Tương tự, mất KMS không phải lý do xuất private key hoặc ghi plaintext ngoài chính sách.

Khả dụng có thể tăng bằng dự phòng, timeout hợp lý, retry có giới hạn, idempotency và chế độ suy giảm đã phân tích trước. Những chức năng ít rủi ro hoặc công khai có thể tiếp tục nếu không dựa vào kiểm soát lỗi; các thao tác nhạy cảm phải giữ điều kiện an toàn.

## 10. Quy trình đánh giá và ưu tiên giảm attack surface

Có thể tiến hành trong buổi review kiến trúc theo bảy bước:

1. **Xác định mục tiêu nghiệp vụ:** ai cần sử dụng chức năng, trên dữ liệu nào và kết quả tối thiểu phải đạt.
2. **Lập danh mục entry point/capability:** route, HTTP method, queue message, job, CLI, webhook, storage, secret, quyền vận hành và cơ chế deploy.
3. **Vẽ luồng và ranh giới tin cậy:** chủ thể nào gửi gì qua thành phần nào, nguồn tenant/role ở đâu, ai thực thi quyền và có đường truy cập trực tiếp hay không.
4. **Lập ma trận quyền hiệu lực:** user/service/control plane × hành động × tài nguyên × điều kiện; đánh giá cả khả năng impersonate, sửa policy và deploy mã.
5. **Tìm phương án cắt/thu hẹp/tách:** xóa chức năng thừa, dùng API theo operation hẹp, giới hạn scope, TTL, quota, dữ liệu, ingress và egress.
6. **Đánh giá tác động và rủi ro còn lại:** trải nghiệm người dùng hợp lệ, chi phí vận hành, sự phụ thuộc vào backup/khôi phục, nguy cơ lỗi cùng nguyên nhân và yêu cầu fail secure.
7. **Kiểm thử, theo dõi và xem lại:** thử tấn công từ user/tenant/service, lỗi phụ thuộc, kiểm soát tải, thu hồi quyền, kiểm toán và đo hiệu năng.

Bảng ưu tiên tham khảo:

| Tiêu chí | Dấu hiệu cần xử lý sớm |
|---|---|
| Khả năng tiếp cận | Capability nhạy cảm bị gọi được từ Internet hoặc nhiều workload không liên quan. |
| Quy mô quyền | Một role có thể đọc mọi tenant, sửa IAM, chạy lệnh hoặc xóa dữ liệu/backup. |
| Khả năng thay đổi quyền | Một chủ thể tự cấp thêm role, tạo token hoặc thay policy mà không có kiểm soát. |
| Độ tổng quát của API | SQL, command, URL, header, path hoặc role được caller chọn tùy ý. |
| Khả năng thu hồi/phát hiện | Secret dài hạn, không có owner, thiếu audit, không giới hạn tần suất. |
| Nhu cầu thực sự | Route/credential cũ hoặc công cụ debug không còn luồng nghiệp vụ hợp lệ. |

Số endpoint, số role hay số sản phẩm bảo mật chỉ là thống kê phụ. Một endpoint có quyền thực thi lệnh tùy ý có thể nguy hiểm hơn hàng chục endpoint chỉ đọc nội dung công khai.

## 11. Kiểm thử rằng capability đã thực sự bị thu hẹp

| Kịch bản | Cách thử | Điều kiện đạt |
|---|---|---|
| User tenant A truy cập report B | Đổi ID, tenant, trường lọc; gọi API trực tiếp. | Không đọc/xuất B; không tạo job hoặc object trái quyền. |
| UI ẩn nút nhưng route còn | Gọi endpoint export bằng client ngoài trình duyệt. | API kiểm tra quyền thực, không tin UI. |
| Credential report worker bị lộ | Gọi DB/storage/KMS ngoài phạm vi job. | Policy hạ tầng từ chối quyền không cần thiết. |
| Endpoint cũ hoặc debug | Thử route đã ngừng hỗ trợ và các method khác nhau. | Không còn đường thực thi hoặc bị từ chối đúng hợp đồng. |
| Queue job bị sửa | Gửi job giả tenant, report, objectPath hoặc loại lệnh. | Worker kiểm tra nguồn, schema và quyền; không thực thi job trái phép. |
| Callback URL không đáng tin | Trỏ tới loopback, địa chỉ private, metadata endpoint và redirect. | Không fetch tài nguyên ngoài đích được phép; không lộ credential. |
| API bị quá tải | Gửi nhiều yêu cầu export/upload hợp lệ hoặc sai. | Quota, giới hạn tài nguyên và cách ly tải vẫn bảo vệ dịch vụ cốt lõi. |
| Policy service timeout | Tiêm lỗi vào đường phân quyền. | Không chuyển sang ALLOW; dữ liệu nhạy cảm không được trả. |
| Quyền user bị thu hồi giữa job | Thu hồi lúc đang chờ, xử lý và trước khi tải. | Hành vi thu hồi theo chính sách được kiểm chứng. |
| Token service sai audience | Dùng token phát cho API khác để gọi report service. | Bên nhận không chấp nhận token ngoài đối tượng nhận. |
| Quyền deploy bị lạm dụng | Kiểm tra đường deploy/impersonate/sửa IAM. | Không tạo được đường tăng quyền không được phê duyệt. |
| Backup và audit | Dùng role runtime thử xóa backup và sửa log. | Bằng chứng và dữ liệu phục hồi còn được bảo vệ bởi miền quyền phù hợp. |

**Điều kiện đạt** không chỉ là HTTP 401/403. Cần xác minh tác dụng thực: database không trả hoặc đổi dữ liệu ngoài quyền, hàng đợi không sinh job trái phép, storage không tạo file nhạy cảm và audit không bị bỏ qua.

Các chỉ số hữu ích gồm endpoint công khai còn hoạt động, role/service account quá quyền hoặc không có owner, số quyền không dùng được xác minh, thời gian thu hồi credential, lượng dữ liệu export, tỷ lệ chặn truy cập chéo tenant, độ trễ người dùng hợp lệ và kết quả kiểm thử phục hồi.

## 12. Những ngộ nhận cần tránh

**“Ẩn chức năng là đủ.”** UI không phải điểm cấp quyền; client vẫn gọi API được. Bảo vệ phải thực hiện tại server và lớp tài nguyên.

**“Có WAF, VPN hoặc mTLS thì nội bộ không cần kiểm tra quyền.”** Chúng bảo vệ một số ranh giới nhưng không loại bỏ nguy cơ chiếm service, sai chính sách hoặc lạm dụng danh tính hợp lệ.

**“Ít endpoint hơn luôn an toàn hơn.”** Phạm vi thao tác của endpoint mới là yếu tố quan trọng. Một API nhận lệnh tùy ý có thể mở nhiều capability hơn nhiều API hẹp.

**“Chỉ cần giảm quyền user.”** Worker, service account, CI/CD, secret manager và control plane có thể tạo đường tấn công gián tiếp rộng hơn quyền nghiệp vụ user.

**“Scope cho đọc báo cáo nghĩa là được đọc mọi report.”** Còn phải kiểm tra tài nguyên cụ thể, tenant, trạng thái và điều kiện nghiệp vụ.

**“Không public thì không bị tấn công.”** Kẻ tấn công có thể lộ credential, chiếm workload, khai thác SSRF hoặc sử dụng đường quản trị. Service nội bộ vẫn cần danh tính và policy.

**“Xóa hết đường dự phòng để giảm bề mặt.”** Backup, audit và quyền cứu hộ có thể rất cần khi xử lý sự cố. Hãy bảo vệ và giới hạn chúng trong miền tin cậy riêng, đồng thời thử khôi phục thực tế.

## 13. Bài tập và câu hỏi tự đánh giá

1. Một API có một endpoint thực thi SQL tùy ý, trong khi API khác có 20 endpoint chỉ đọc nội dung công khai. Có thể kết luận API ít endpoint an toàn hơn không?
2. Worker được cấp DB superuser để export báo cáo. Những quyền nào có thể thu hẹp mà vẫn thực hiện chức năng hợp lệ?
3. User đã đăng nhập có quyền export tenant A. Nếu họ sửa reportId thành báo cáo tenant B, kiểm soát phải nằm ở đâu?
4. Nếu client được tự chọn bucket đích hoặc callback URL, những capability gián tiếp nào có thể mở ra?
5. Vì sao CORS và feature flag phía UI không thay thế phân quyền server-side?
6. Developer không có quyền đọc secret nhưng được deploy mã vào service có quyền Decrypt. Cần đánh giá đường cấp quyền gián tiếp nào?
7. Làm thế nào thu hồi một route API cũ mà không làm hỏng công việc chạy theo lịch mỗi tháng?
8. Nếu policy service timeout, làm sao giữ các chức năng công khai hoạt động nhưng không cấp quyền export trái phép?
9. Để xác minh đã giảm attack surface, cần kiểm tra những trạng thái nào ngoài mã HTTP?
10. Khi so sánh hai thiết kế, nên dùng bằng chứng nào để xem xét rủi ro lộ dữ liệu, tác động chức năng và khả năng phục hồi?

**Kết luận:** Giảm quyền và capability exposed là kiểm soát đồng thời **ai có thể làm gì** và **hệ thống thực sự đưa những khả năng nào qua mỗi ranh giới tin cậy**. Muốn thực hiện hiệu quả cần kiểm kê entry point, thu hẹp hợp đồng API, hạn chế quyền của user và service, xét cả đường quản trị gián tiếp, mặc định an toàn và xử lý lỗi không mở rộng quyền. Kiểm thử các đường bị bỏ qua, credential bị chiếm và tình huống phụ thuộc không khả dụng giúp chứng minh bề mặt tấn công đã giảm mà vẫn bảo toàn chức năng nghiệp vụ cần thiết.
