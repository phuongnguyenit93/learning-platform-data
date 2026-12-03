# Nhận diện thiết kế legacy không an toàn

## 1. Vì sao hệ thống legacy có thể vận hành tốt nhưng vẫn không an toàn?

Một hệ thống được gọi là **legacy** không nhất thiết vì nó dùng ngôn ngữ cũ hoặc có nhiều dòng code. Nó thường là hệ thống đã tồn tại lâu, tích lũy quyết định lịch sử, phụ thuộc ngầm và giới hạn kiến trúc khiến việc thay đổi khó dự đoán. Có hệ thống legacy vẫn an toàn nhờ các kiểm soát đã được chứng minh; ngược lại, một ứng dụng vừa viết mới có thể mang những thiết kế không an toàn từ đầu.

Vấn đề đặc biệt nguy hiểm khi giả định ban đầu không còn đúng. Ví dụ:

- Một API ban đầu chỉ được gọi từ mạng nội bộ, nay được công khai cho đối tác nhưng vẫn tin header `X-User-Id` do caller gửi.
- Dịch vụ monolith từng chỉ phục vụ một khách hàng, sau đó trở thành SaaS nhiều tenant nhưng các truy vấn vẫn lọc bản ghi theo `id` mà không ràng buộc tenant.
- Worker từng chạy dưới một tài khoản riêng, nay dùng chung service account có quyền đọc mọi bucket và database.
- Module phân quyền từng kiểm tra trực tiếp ở API, nhưng một endpoint báo cáo mới truy cập database và export dữ liệu mà không qua module này.
- Hệ thống vẫn giữ mã hóa, session và dependency theo giả định bảo mật của nhiều năm trước; vòng đời khóa và khả năng cập nhật chưa được đánh giá lại.

Ở các trường hợp này, phần mềm có thể vẫn trả HTTP 200, đáp ứng SLA và không có cảnh báo. **Khả dụng và kiểm thử chức năng đạt không phải bằng chứng các ranh giới tin cậy còn đúng.**

**Nhận diện thiết kế legacy không an toàn** là quá trình xác định các điểm mà mô hình tin cậy, đặc quyền, luồng dữ liệu hoặc cơ chế thực thi chính sách của hệ thống đã lỗi thời, không đầy đủ hoặc không thể xác minh. Đây là bước đầu để quyết định nên cô lập, bổ sung kiểm soát, thay cấu trúc hay di chuyển dần, **không phải lời kêu gọi viết lại toàn bộ ứng dụng**.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, chủ đề này vận dụng sáu nguyên tắc cốt lõi:

1. **Đặc quyền tối thiểu:** truy tìm các quyền rộng hơn nhu cầu thực tế, đặc biệt ở service account và công cụ quản trị.
2. **Mặc định an toàn:** phát hiện đường xử lý tự cho phép khi thiếu cấu hình, không có policy hoặc xảy ra lỗi.
3. **Phòng vệ chiều sâu:** xem xét hệ thống còn lớp bảo vệ nào nếu gateway, middleware hay một dependency bị lỗi.
4. **Xử lý lỗi theo hướng bảo vệ:** kiểm tra timeout, exception, cache miss và fallback có thể làm mất kiểm soát hay không.
5. **Ranh giới tin cậy:** xác định giả định nào về caller, network, token, queue và dữ liệu đầu vào đã không còn được bảo đảm.
6. **Giảm bề mặt tấn công:** nhận diện những endpoint, giao thức, dịch vụ, dependency và quyền không còn cần thiết.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả **thiết kế legacy không an toàn** bằng đường tấn công và bất biến bị đe dọa, thay vì chỉ dựa vào tuổi code.
- Dựng bản đồ tài sản, dữ liệu, danh tính, các điểm vào và ranh giới tin cậy của hệ thống cũ.
- Phát hiện dấu hiệu sai sót trong authentication, authorization, session, secrets, mã hóa, dữ liệu, dependency và xử lý lỗi.
- Phân biệt **red flag**, phát hiện có bằng chứng và lỗ hổng đã được xác nhận.
- Đánh giá mức phơi lộ, tác động, quyền thực thi và sự bất định để ưu tiên kiểm chứng.
- Viết một finding có thể hành động: đường dẫn tác động, bằng chứng, giả định, kiểm soát hiện có và đề xuất giảm thiểu.
- Lập kế hoạch quan sát và kiểm tra an toàn trước khi chuyển sang refactoring hoặc migration.

## 2. Phân biệt tuổi công nghệ, technical debt và security debt

Các khái niệm thường đi cùng nhau nhưng không tương đương:

| Khái niệm | Dấu hiệu | Kết luận đúng |
| --- | --- | --- |
| **Legacy system** | Phụ thuộc lịch sử, interface cũ, khó thay đổi, nhiều consumer | Cần hiểu hợp đồng và phạm vi rủi ro trước khi sửa |
| **Technical debt** | Trùng logic, thiếu test, API chồng chéo, khó nâng cấp | Tăng chi phí bảo trì; có thể tạo điều kiện gây lỗi bảo mật |
| **Security debt** | Quyền rộng, không có điểm chặn, token cũ, khóa không luân phiên, dependency không được vá | Tồn tại hoặc tích tụ rủi ro bảo mật cần xử lý |
| **Outdated dependency** | Phiên bản cũ, có bản mới hoặc upstream ngừng bảo trì | Là tín hiệu cần đánh giá, không tự chứng minh đang khai thác được |
| **Confirmed vulnerability** | Có đường khai thác/điều kiện cụ thể đã được xác nhận | Cần xử lý theo tác động và mức phơi lộ thực tế |
| **Compensating control** | Một lớp chặn bên ngoài làm giảm khả năng khai thác | Phải kiểm chứng phạm vi và khả năng bị bypass |

Một đoạn mã cũ dùng thư viện còn được hỗ trợ, tách quyền và có regression tests đầy đủ có thể an toàn hơn đoạn mã mới tự viết thuật toán mật mã. **Mục tiêu không phải “hiện đại hóa bằng mọi giá” mà là xác minh và giảm những giả định tin cậy không còn đúng.**

### 2.1. Ba mức độ kết luận khi rà soát

Nên ghi nhận rõ:

1. **Signal / red flag:** dấu hiệu đáng nghi, ví dụ thấy `isAdmin` ở một handler nhưng chưa biết nó có nhánh chính sách đầy đủ ở dưới hay không.
2. **Finding / risk supported by evidence:** đã xác nhận có một đường thiếu kiểm soát và tác động tiềm tàng, nhưng chưa nhất thiết chứng minh khai thác trên production.
3. **Confirmed impact:** đã quan sát được hệ quả trái chính sách trong môi trường được phép thử, hoặc có bằng chứng đáng tin về truy cập trái phép.

Không coi mọi chuỗi `TODO`, dependency cũ hoặc việc dùng HTTP trong một file test là sự cố production. Ngược lại, **không chờ phải chứng minh rò rỉ dữ liệu thật** mới giảm thiểu một đường truy cập rõ ràng thiếu object-level authorization.

## 3. Bắt đầu bằng tài sản, bất biến và phạm vi vận hành

Trước khi đọc code, cần xác định **điều gì phải được bảo vệ** và hệ thống chạy trong bối cảnh nào. Nếu không, công cụ quét có thể trả hàng trăm cảnh báo không ưu tiên được.

### 3.1. Inventory tài sản và danh tính

| Nhóm | Cần ghi | Câu hỏi bảo mật |
| --- | --- | --- |
| Người dùng | Khách hàng, nhân viên hỗ trợ, admin, partner | Ai có thể yêu cầu hành động nào? |
| Workload identity | Service account, batch user, CI job, scheduler | Quyền có bị chia sẻ hoặc cấp quá rộng không? |
| Tài nguyên | Database, file, queue, bucket, cache, search index, backup | Bản sao dữ liệu nào có thể đọc ngoài đường chính? |
| Dữ liệu | Tenant ID, PII, token, dữ liệu thanh toán, log, cấu hình | Dữ liệu nào có phân loại và retention bắt buộc? |
| Đường vào | HTTP/RPC, webhook, message, CLI, cron, admin console | Những entry point nào caller không tin cậy có thể sử dụng? |
| Đường ra | Partner API, email, logs, analytics, file export | Dữ liệu và quyền được mang qua boundary nào? |
| Cấu hình | Reverse proxy, ingress, IAM, feature flag, secret store | Ai có thể thay đổi hoặc bypass kiểm soát? |
| Dependency | Package, plugin, image base, external service | Mã từ nguồn nào chạy trong build hoặc runtime? |

Đây không chỉ là danh sách thành phần. Với mỗi mục, cần gắn **owner, môi trường, mức phơi lộ, quyền và nguồn bằng chứng**. Một database “không public” vẫn có thể bị truy cập qua một worker có service credential quá rộng.

### 3.2. Chọn các bất biến có thể kiểm thử

Ví dụ với hệ thống hóa đơn nhiều tenant:

~~~text
Invariant A:
  User của tenant A không đọc/sửa/xuất invoice của tenant B,
  trừ ngoại lệ được phê duyệt và kiểm toán riêng.

Invariant B:
  Chỉ hành động đã được authorize tường minh mới được thực thi.
  Lỗi PDP, thiếu principal hoặc policy không hợp lệ không thành ALLOW.

Invariant C:
  Token/secrets không xuất hiện trong response/log ngoài mục đích hợp lệ.

Invariant D:
  Việc thu hồi quyền có hiệu lực theo contract được công bố,
  kể cả với worker, cache và vùng xa.
~~~

**Bất biến giúp tách lỗi thiết kế khỏi sở thích kỹ thuật.** Một giải pháp cũ có thể dùng monolith hoặc RPC riêng nhưng vẫn giữ tenant isolation. Một microservice mới có hàng loạt endpoint không kiểm tra quyền trên object vẫn vi phạm invariant.

### 3.3. Scope của assessment

Trước khi thử nghiệm, ghi rõ:

- Môi trường được kiểm tra: source, staging, shadow traffic, production observation hay kiểm thử có kiểm soát.
- Version/build đang chạy và cấu hình hạ tầng tương ứng.
- Các API, tenant giả lập, dữ liệu thử, tài khoản và thao tác được phép.
- Những thao tác **không được làm**: đọc dữ liệu khách hàng thật, gây tải cao, phá dữ liệu, vượt phạm vi ủy quyền.
- Chủ sở hữu và cách xử lý nếu tìm ra lỗ hổng có thể ảnh hưởng production.

Đối với hệ thống nhạy cảm, **ưu tiên kiểm tra tĩnh, test ở môi trường cô lập, dữ liệu giả và quan sát hợp lệ**. Không cần triển khai hành vi khai thác xâm nhập vào production để kết luận một điểm kiểm soát bị thiếu.

## 4. Vẽ lại luồng dữ liệu và ranh giới tin cậy thực tế

Tài liệu kiến trúc cũ có thể đã không cập nhật. Cần đối chiếu luồng logic với deployment hiện tại và các đường phụ.

### 4.1. Sơ đồ một hệ thống tiến hóa theo thời gian

~~~text
                      [External users / partners]
                                  |
                                  v
                          [Legacy API Gateway]
                             authn / routing
                                  |
                +-----------------+----------------+
                |                                  |
                v                                  v
          [Legacy Monolith]                  [New Export API]
            |       |                               |
            v       +--> [Shared Cache]             v
       [Shared DB]                            [Message Broker]
            ^                                      |
            |                                      v
       [Batch Admin]                         [Export Worker]
            |                                      |
            +----------------------+---------------+
                                   |
                                   v
                             [Object Store]
                                   |
                                   v
                             [Public CDN?]
~~~

Nếu chỉ review `Legacy Monolith`, dễ bỏ qua `Batch Admin`, `Export Worker` hoặc URL trên CDN. Một đường bị bỏ sót có thể bypass toàn bộ chính sách của API chính.

### 4.2. Tìm các trust boundary bị giả định ngầm

| Ranh giới | Giả định legacy thường gặp | Câu hỏi cần xác minh |
| --- | --- | --- |
| Client → Gateway | “Gateway đã xác thực nên header nội bộ đáng tin” | Header giả mạo bị xóa trước khi gắn danh tính? Có ingress trực tiếp? |
| Gateway → Service | “Mạng nội bộ đồng nghĩa được cấp quyền” | Có workload identity, service authz và object authz? |
| Service → Database | “Service account có thể đọc mọi bảng cho tiện” | Có tenant scope, role DB và policy bảo vệ ở nguồn? |
| API → Queue | “Job từng được phép nên luôn được phép chạy” | Worker kiểm tra lại quyền ở execution? Chống replay? |
| Service → Cache | “Cache chỉ tăng tốc, không ảnh hưởng an ninh” | Key có tenant/action/revision? TTL có vi phạm revocation? |
| Service → Log | “Log ở mạng kín, có thể ghi toàn bộ request” | Có token/PII? Ai đọc được, bản sao lưu bao lâu? |
| Build → Registry | “Package đã cài thành công nghĩa là đáng tin” | Có lockfile, digest, provenance, quyền CI? |
| Ops → Prod | “Admin luôn cần quyền toàn hệ thống” | Có quyền hẹp, phê duyệt, TTL và audit cho break-glass? |

### 4.3. Kiểm tra luồng thực tế bằng nhiều loại bằng chứng

Không nên chỉ tin một sơ đồ. Có thể kết hợp:

1. Các tuyến endpoint, middleware và handler được đọc trong source đã được phép.
2. Cấu hình ingress/service mesh/IAM và database grants từ nguồn có thẩm quyền.
3. Trace hoặc log đã được lọc để xem những lời gọi service thực tế, không thu thập token hoặc payload nhạy cảm.
4. Danh sách consumer/producer của queue, scheduled job, export và webhook.
5. Kiểm thử tích hợp với tài khoản/tenant giả để kiểm tra một đường truy cập cụ thể.

**Không có traffic quan sát được không chứng minh đường truy cập đã bị vô hiệu.** Một endpoint ít dùng có thể vẫn được attacker tìm thấy. Ngược lại, code tồn tại trong repository không có nghĩa nó đang được triển khai production; cần xác minh scope và reachability.

## 5. Nhận diện lỗi ở authentication và trust propagation

Authentication xác định ai đang gửi request; authorization quyết định người đó có quyền làm gì với một tài nguyên cụ thể. Legacy thường trộn hai bước hoặc truyền danh tính qua biến/header không được bảo vệ.

### 5.1. Những dấu hiệu dễ bỏ sót

- Endpoint dùng `userId` hoặc `tenantId` từ URL/header để quyết định phạm vi mà không đối chiếu principal đã được xác thực.
- Các dịch vụ nội bộ tin `X-User-Id`, `X-Role`, `X-Is-Admin` mà không biết gateway đã xóa header do client tự gửi hay chưa.
- Mọi service dùng một API key chung, không định danh được workload nào tạo request.
- Tài khoản người dùng bị khóa nhưng session/JWT cũ vẫn được chấp nhận ngoài giới hạn đã công bố.
- Admin console và endpoint nghiệp vụ dùng chung cookie/session với chính sách quyền không rõ ràng.
- Cookie hoặc token có thời hạn quá dài mà không có cơ chế thu hồi phù hợp với hành động nhạy cảm.
- Nhánh xử lý xác thực thất bại trả về một principal “guest” nhưng đường nghiệp vụ vẫn coi guest là có quyền mặc định.
- Tin rằng mTLS ở mạng nội bộ đủ để cho phép một service đọc tất cả tài nguyên của người dùng.

### 5.2. Ví dụ nhận diện header trust không an toàn

~~~typescript
// Legacy: thông tin này có thể do client tự gửi nếu proxy không bảo vệ.
async function currentUser(req: Request) {
  return {
    id: req.headers["x-user-id"],
    isAdmin: req.headers["x-is-admin"] === "true"
  };
}
~~~

**Red flag:** dữ liệu quyết định đặc quyền đến từ header. Trước khi kết luận đây là lỗ hổng, cần kiểm tra toàn bộ đường vào: proxy có tước header, có ký/đóng dấu context, service có thể bị gọi trực tiếp không, và caller nào được phép tạo header.

Một kiến trúc tốt hơn thường đưa **principal đã xác thực từ middleware đáng tin**, xác minh danh tính workload và đối chiếu quyền trên object tại service hoặc một điểm thực thi không thể bỏ qua.

### 5.3. Các câu hỏi kiểm chứng

| Câu hỏi | Bằng chứng nên tìm |
| --- | --- |
| Principal lấy từ đâu? | Middleware, issuer/audience validation, trust chain và code route |
| Ai được tạo claim đặc quyền? | Gateway/service identity, signer, quyền phát hành và audit |
| Có đường không qua gateway? | Ingress inventory, network policy, service endpoint, admin tool |
| Quyền bị thu hồi thì điều gì xảy ra? | Token TTL, introspection/epoch, cache và test revoke |
| Nếu identity provider timeout? | Nhánh error handling: deny/restricted, không implicit allow |

Không dùng độ dài token hoặc sự tồn tại của chữ ký như bằng chứng mọi quyền hiện hành. JWT có chữ ký hợp lệ vẫn có thể chứa quyền cũ sau khi role bị thu hồi.

## 6. Dấu hiệu authorization bị phân tán hoặc bỏ qua

Đây thường là nhóm rủi ro nghiêm trọng nhất trong hệ thống legacy, đặc biệt sau khi tách monolith thành các dịch vụ nhỏ.

### 6.1. Mẫu lỗi phổ biến

1. **BOLA/IDOR:** endpoint chỉ kiểm tra đã đăng nhập, rồi đọc tài nguyên theo ID.
2. **Broken function-level authorization:** người có quyền `read` gọi được `export`, `delete` hoặc chức năng admin.
3. **Tenant isolation không nhất quán:** một API lọc theo tenant, API báo cáo hoặc search index không lọc.
4. **Role checks rải rác:** service A dùng `AND`, service B dùng `OR`, worker không dùng điều kiện tenant.
5. **Quyền ngầm theo đường đi:** đã thấy nút ở UI thì backend tin user có quyền.
6. **Quyền admin quá rộng:** `if (isAdmin) return true` vượt mọi tenant và mục đích.
7. **Bypass qua object store/CDN:** cấp URL dài hạn nhưng không ràng buộc đúng object/method/scope.
8. **Bypass qua queue:** message có `authorized: true` nhưng worker không kiểm tra nguồn và trạng thái hiện hành.

### 6.2. Ví dụ truy vấn có rủi ro cross-tenant

~~~typescript
// Có authentication, nhưng thiếu object-level authorization.
async function getInvoiceUnsafe(req: Request) {
  const principal = await authenticate(req);
  if (!principal) throw unauthorized();

  // Invoice ID là dữ liệu caller điều khiển.
  return database.invoice.findUnique({
    where: { id: req.params.invoiceId }
  });
}
~~~

**Dấu hiệu:** query chỉ ràng buộc `id`; chưa thấy đối chiếu tenant, ownership hoặc permission. Không kết luận chắc chắn lộ dữ liệu nếu có RLS đáng tin ở database hoặc một lớp bảo vệ khác; phải kiểm tra đường thực thi thực tế và quyền DB.

Một hướng kiểm soát:

~~~typescript
async function getInvoiceSafely(req: Request) {
  const principal = await verifiedPrincipal(req);
  const invoiceId = parseInvoiceId(req.params.invoiceId);

  const invoice = await database.invoice.findFirst({
    where: {
      id: invoiceId,
      tenantId: principal.tenantId
    }
  });
  if (!invoice) throw notFound();

  const decision = await authorize({
    principal,
    action: "invoice.read",
    resource: invoice
  });
  if (decision.effect !== "allow") throw forbidden();

  return invoiceResponseDto(invoice);
}
~~~

Mã trên là **minh họa ý tưởng**, chưa đầy đủ transaction, lỗi PDP, concurrency, RLS, logging và cách dùng ORM thật. Giá trị thiết kế là ràng buộc query với tenant đáng tin, rồi kiểm tra **action cụ thể với tài nguyên thực tế** trước khi trả DTO có dữ liệu được phép.

### 6.3. Đường truy cập cần kiểm tra riêng

| Đường | Rủi ro thường xuất hiện |
| --- | --- |
| `GET /objects/{id}` | Đọc object ngoài tenant |
| `GET /objects` | Danh sách/aggregate tiết lộ object không thuộc phạm vi |
| `POST /objects/export` | Quyền đọc vô tình thành quyền xuất hàng loạt |
| `PUT /objects/{id}` | Sửa field owner, tenant hoặc state qua mass assignment |
| `POST /jobs` | Queue lưu quyết định allow không có thời hạn |
| `GET /attachments/{key}` | Tải file qua key/URL không kiểm tra parent resource |
| `/admin/*` | Quyền quản trị chung thiếu scope và audit |
| Search/analytics | Bản sao dữ liệu dùng filter yếu hơn database chính |

**Complete mediation:** mọi đường tới tài nguyên cần kiểm soát tương ứng, không chỉ endpoint giao diện chính. Điều này cần kiểm tra bằng **đồ thị đường truy cập**, không phải chỉ grep tên middleware trong một file.

## 7. Dấu hiệu đặc quyền quá rộng ở service và hạ tầng

Legacy thường giữ quyền từ thời một service làm mọi việc. Sau khi hệ thống chia nhỏ, các service vẫn dùng chung database user, cloud key hoặc tài khoản CI có quyền quá rộng.

### 7.1. Red flags

- Nhiều service dùng cùng một credential, không phân biệt danh tính workload.
- Tài khoản API có thể `SELECT/UPDATE/DELETE` mọi bảng dù chỉ cần một bảng.
- Worker đọc file chỉ có chức năng import nhưng cũng có quyền quản lý bucket.
- Service chạy với quyền root hoặc có capability hệ điều hành không cần thiết.
- Cloud IAM dùng wildcard `*` cho action/resource khi scope có thể thu hẹp.
- CI build job có quyền deploy production và đọc secrets dù chỉ chạy test.
- Quyền break-glass hoạt động liên tục, không có thời hạn hoặc audit.
- Database RLS tồn tại nhưng application role có thể bypass.
- Không phân biệt đọc config, thay policy và phê duyệt release.

### 7.2. Cách phân biệt rủi ro với nhu cầu hợp lệ

Một service có thể cần quyền rộng để migration, backup hoặc khôi phục sau sự cố. Điều quan trọng là **mục đích, danh tính riêng, thời hạn, điều kiện phê duyệt và khả năng kiểm toán**. Không nên bỏ mọi quyền admin trong lúc refactor nếu chưa hiểu chuỗi vận hành; nhưng không nên để đường đặc quyền hiếm dùng trở thành quyền mặc định của request web.

| Bằng chứng cần hỏi | Ví dụ |
| --- | --- |
| Quyền thực tế | IAM policy, DB grants, filesystem ACL, workload capabilities |
| Nhu cầu hợp lệ | Action nào/endpoint nào cần quyền đó và tại sao? |
| Tính có thể thu hẹp | Resource ARN/path/tenant/schema/scope cụ thể |
| Khả năng bị lạm dụng | Quyền có thể thực thi qua request không tin cậy hoặc code bị chiếm không? |
| Bù trừ | Isolation, approval, job identity riêng, audit và alert |

**Least privilege** không chỉ giảm quyền người dùng cuối. Nó phải được áp dụng tại từng **tiến trình, container, service account, job, queue consumer và pipeline**.

## 8. Input validation, trust boundary và các parser legacy

Một hệ thống có thể dùng framework hiện đại nhưng vẫn không an toàn nếu tin dữ liệu đã được kiểm tra bởi service trước hoặc parser cũ. Mọi dữ liệu đi qua ranh giới tin cậy cần được phân loại theo **nguồn, định dạng, giới hạn kích thước, ngữ nghĩa và cách sử dụng**.

### 8.1. Mẫu thiết kế có nguy cơ

| Dấu hiệu | Đường rủi ro | Kiểm chứng nên làm |
| --- | --- | --- |
| SQL/command/query được nối chuỗi từ input | Thay đổi câu lệnh, vượt phạm vi thao tác | Review điểm tạo query, parameterization, test input bất thường |
| Parse XML/CSV/file upload với cấu hình mặc định khó hiểu | Parser có thể xử lý entity, công thức, path hoặc tệp quá lớn | Review parser options, giới hạn tài nguyên và input không tin cậy |
| Deserialize đối tượng không tin cậy thành loại có hành vi | Khởi tạo/đánh giá ngoài dự kiến | Kiểm tra định dạng và loại được phép, loại bỏ cơ chế nguy hiểm |
| Chấp nhận webhook mà không xác minh chữ ký/nguồn | Tạo sự kiện giả, sửa trạng thái nghiệp vụ | Xác minh authenticity, freshness, replay protection |
| Tin URL do người dùng cung cấp rồi HTTP fetch | SSRF, truy cập endpoint nội bộ hoặc metadata | Scheme/host allowlist, DNS/redirect handling, egress isolation |
| Dùng `../` hoặc object key trực tiếp để dựng file path | Truy cập sai thư mục, vượt scope | Canonicalization, định danh object, quyền filesystem |
| Giá trị client ghi đè security-sensitive field | Mass assignment, đổi role/tenant/owner | DTO allowlist, field-level authorization |
| Không giới hạn payload hoặc độ sâu parse | Cạn CPU/RAM, ảnh hưởng khả dụng | Giới hạn kích thước, độ sâu, timeout và resource budget |

Các ví dụ này là **dấu hiệu cần điều tra**. Một đoạn code nối chuỗi có thể chỉ dùng hằng số cố định, không có input ngoài; một XML parser có thể đã tắt hành vi nguy hiểm. Kết luận cần dựa vào dữ liệu thực sự đi tới **sensitive sink** và cấu hình runtime.

### 8.2. Tìm nguồn dữ liệu và điểm tác động

~~~text
Source                    Validation/transform                Sink
------------------------------------------------------------------------
HTTP parameter      --->   parser, schema, allowlist    ---> SQL query
Webhook body        --->   signature, timestamp check    ---> state change
Uploaded file       --->   size/type/structure limits    ---> file parser
Partner URL         --->   allowlist + DNS/redirect      ---> outbound HTTP
Queue message       --->   producer authn + schema       ---> privileged job
Imported CSV        --->   cell handling / output escape ---> spreadsheet
~~~

Một chỗ validation có thể kiểm tra **syntax** nhưng chưa kiểm tra **authorization**. Ví dụ `tenantId` là một UUID đúng định dạng không có nghĩa caller được quyền truy cập tenant đó.

### 8.3. Kiểm tra đầu vào đúng nơi và đúng ý nghĩa

Ví dụ pseudocode:

~~~typescript
// Red flag: field thuộc domain bảo mật được lấy nguyên từ body.
const invoice = await invoiceRepository.create(req.body);

// Hướng cải thiện: chỉ lấy những trường hợp lệ do caller được phép sửa.
const validatedInput = parseInvoiceCreateInput(req.body);
const principal = await verifiedPrincipal(req);

const invoice = await invoiceRepository.create({
  tenantId: principal.tenantId,       // server-derived
  amount: validatedInput.amount,
  description: validatedInput.description
});
~~~

Không đủ chỉ có schema hợp lệ: cần kiểm tra business invariants, giới hạn phép toán, encoding ở **output sink** và quyền trên tài nguyên. Tránh áp “sanitize mọi ký tự đặc biệt” theo kiểu chung vì có thể phá dữ liệu hợp lệ mà vẫn bỏ sót ngữ cảnh SQL/HTML/shell/CSV khác nhau.

## 9. Secrets, mã hóa, session và cấu hình bảo vệ cũ

Những quyết định có vẻ “ổn định, chưa từng lỗi” thường mang giả định nguy hiểm về khóa, mật khẩu và chuẩn bảo mật.

### 9.1. Dấu hiệu cần đánh giá

- API token, password, private key hoặc connection string nằm trong source/config/image, log hoặc script deploy.
- Một khóa được dùng chung cho nhiều environment/tenant hoặc không có owner/rotation.
- Tài khoản mặc định, password yếu hoặc credential dùng chung vẫn được bật.
- Có thể tắt TLS verification, kiểm tra hostname hoặc chứng chỉ bằng một flag không được quản lý.
- Dữ liệu nhạy cảm được lưu hoặc truyền mà không có cơ chế mã hóa/giới hạn truy cập phù hợp.
- Mã hóa dùng thuật toán, mode, padding hay cơ chế tạo IV/nonce không rõ tính an toàn; giải mã lỗi có thể phân biệt quá chi tiết.
- Hash mật khẩu không dùng cơ chế dẫn xuất phù hợp hoặc cấu hình chi phí đã lỗi thời.
- Secret đưa vào environment nhưng môi trường runtime có quá nhiều quyền đọc và logging; **biến môi trường không tự là secret vault**.
- Không biết nơi lưu bản sao key, thời hạn hiệu lực hoặc cách thay/thu hồi.
- Session bị kéo dài, thiếu cơ chế logout/revocation hoặc thiếu thuộc tính cookie phù hợp bối cảnh.

**Không tự “nâng cấp thuật toán” bằng cách thay một chuỗi cấu hình rồi deploy.** Dữ liệu cũ có thể cần giải mã, chữ ký cũ có thể phải xác minh trong giai đoạn chuyển đổi, và tính tương thích giao thức có thể ảnh hưởng luồng nghiệp vụ. Cần đánh giá đường migration, key version, khả năng rollback và hậu quả dữ liệu.

### 9.2. Cách hỏi để không suy đoán

| Câu hỏi | Bằng chứng cần |
| --- | --- |
| Secret được cấp ở đâu và ai đọc được? | Secret manager policy, IAM, runtime environment, config loading |
| Khi credential bị lộ có thể thu hồi ra sao? | Rotation/revocation runbook, diễn tập và audit |
| TLS được xác minh ở đâu? | Kênh thực tế, certificate/hostname validation, proxy cấu hình |
| Dữ liệu ở trạng thái nghỉ được bảo vệ thế nào? | Storage key management, quyền đọc, backup/replica |
| Có thể migrate key mà không làm mất dữ liệu không? | Mã hóa theo version, test khôi phục, kế hoạch dual-read có hạn |
| Session bị khóa có tiếp tục hoạt động không? | Token cache, expiry, introspection và revocation contract |

Không khẳng định một ứng dụng “không mã hóa” chỉ vì source không có hàm crypto: lớp mã hóa có thể nằm ở database, storage hoặc proxy. Đồng thời, **mã hóa ở storage không thay thế object-level authorization** nếu service có thể đọc mọi bản ghi.

### 9.3. Phân biệt yếu tố cũ và thiếu kiểm soát thực sự

Ví dụ, một ứng dụng còn nhận TLS từ reverse proxy có thể hợp lệ nếu trust boundary và đường giữa proxy–service được bảo vệ phù hợp. Rủi ro xuất hiện khi:

1. Cấu hình từng an toàn ở một topology cũ nhưng đã thêm đường ingress không qua proxy.
2. Backend chấp nhận kết nối không xác thực từ những mạng không còn đáng tin.
3. App tin header giao thức do client cung cấp mà không có bước chuẩn hóa.
4. Certificate, identity hoặc key rotation chỉ tồn tại trên tài liệu mà chưa được kiểm chứng.

**Đánh giá toàn bộ đường truyền**, không chỉ một cờ `https: true`.

## 10. Fail-open, error handling và đường hoạt động khi lỗi

Nhiều lỗ hổng không hiện diện khi mọi dependency đều khỏe mạnh. Chúng xuất hiện khi PDP timeout, registry lỗi, database trả null, cache miss hoặc một exception không được xử lý.

### 10.1. Red flags trong mã

~~~typescript
// Red flag: lỗi kiểm tra quyền bị coi là cấp quyền.
try {
  return await accessControl.canExport(user, invoice);
} catch {
  return true;
}

// Red flag: thiếu config nghĩa là tắt bảo vệ trên production.
const enforceAuthz = process.env.ENFORCE_AUTHZ !== "false";
// Cần xem môi trường thực, giá trị default và quyền đổi config.
~~~

Ở đoạn thứ hai, biểu thức không mặc nhiên là fail-open; cần xem quy trình triển khai, giá trị môi trường và cách config được quản lý. Dấu hiệu đáng ngại là **khả năng thay đổi cấu hình có thể vô hiệu hóa kiểm soát quan trọng mà thiếu guardrail**, chứ không phải mọi feature flag đều sai.

### 10.2. Ma trận trạng thái

| Sự kiện | Hành vi legacy đáng nghi | Hướng thiết kế an toàn |
| --- | --- | --- |
| PDP timeout | `allow` để giữ SLA | Từ chối/tạm hoãn thao tác cần authz, log lý do và alert |
| Identity source lỗi | Coi user là anonymous nhưng quyền cũ vẫn còn | Phân loại endpoint public rõ, deny cho quyền nhạy cảm |
| Policy artifact không xác minh được | Dùng bản bất kỳ/nhánh mặc định allow | Không kích hoạt; dùng bản còn hiệu lực trong giới hạn hoặc chặn |
| Thiếu thuộc tính tenant | Gán `tenant=default` để chạy tiếp | Deny và báo dữ liệu không hợp lệ |
| Cache quyền quá cũ | Tiếp tục allow vô thời hạn | Enforce freshness/lease hoặc online check theo contract |
| Database lỗi sau khi check | Retry thao tác ghi mà không xác minh lại | Transaction/idempotency và kiểm tra quyền khi retry |
| Event parse thất bại | Bỏ qua xác thực nhưng vẫn xử lý side effect | Không xử lý side effect, dead-letter an toàn và điều tra |
| Không thể ghi audit | Im lặng bỏ qua trong hệ cần audit bắt buộc | Cơ chế dự phòng/buffer/hạn chế theo chính sách đã định |

**Fail closed** không có nghĩa ngừng tất cả chức năng công khai khi PDP lỗi. Một endpoint trả thông tin public theo policy tường minh có thể vẫn hoạt động. Cần phân loại action, tác động bí mật/toàn vẹn và cách degraded mode được thiết kế trước.

### 10.3. Phát hiện exception bị nuốt

Các dấu hiệu tìm kiếm trong code:

- `catch {}`, `except: pass` hoặc trả giá trị mặc định bất kể nguyên nhân.
- Lỗi phân quyền bị chuyển thành `null` mà caller hiểu là “không có giới hạn”.
- RPC thất bại nhưng worker tiếp tục dùng quyết định được lưu từ trước, không kiểm tra version.
- Mọi lỗi được trả `200 OK` và không có decision log, khiến bypass không có tín hiệu.
- Exception message vô tình chứa token, raw query hoặc dữ liệu cá nhân.

Không nên chỉ đếm số khối catch. Một số đường lỗi trả fallback an toàn hợp lệ. Cần **truy vết từ lỗi đến hành động bên ngoài**: liệu thao tác nhạy cảm vẫn được thực hiện hay không?

## 11. Dữ liệu, quyền riêng tư và các bản sao không được quản lý

Một thiết kế legacy có thể bảo vệ database chính nhưng làm rò dữ liệu qua log, tệp export, backup, search index hoặc môi trường thử nghiệm. **Data flow** là một phần của mô hình bảo mật, không chỉ là vấn đề lưu trữ.

### 11.1. Dấu hiệu dữ liệu được dùng quá mục đích

- Thu thập nhiều trường PII vì form cũ yêu cầu, không có căn cứ nhu cầu hiện tại.
- Sao chép raw request body vào log để debug, có cả token, header và thông tin cá nhân.
- Tệp export được giữ lâu, dùng object ACL hoặc URL quá rộng.
- Backup có retention hoặc quyền truy cập khác dữ liệu nguồn mà không được kiểm soát.
- Xóa dữ liệu ở primary nhưng bản sao search/analytics vẫn truy vấn được.
- Môi trường test dùng dữ liệu production nguyên bản mà không có kiểm soát thích hợp.
- Schema hoặc event cũ tiếp tục phát thông tin nhạy cảm dù consumer không còn sử dụng.
- Dữ liệu bị trộn tenant trong index, cache key hoặc analytics pipeline.

### 11.2. Truy vết vòng đời dữ liệu

~~~text
Collect -> Validate -> Store -> Read -> Export/Share -> Archive -> Delete
                            |         |             |
                            v         v             v
                         Cache     Analytics       Backup
                            |         |             |
                            +---------+-------------+
                                      |
                              Access + retention
~~~

Với một loại dữ liệu nhạy cảm, hãy xác định tất cả **nơi lưu, nơi đọc, actor, mục đích và thời hạn**. Nếu không thể trả lời, hãy ghi **unknown/visibility gap** thay vì kết luận “dữ liệu chỉ nằm trong database”.

### 11.3. Mã hóa không giải quyết mọi data leak

Mã hóa dữ liệu lúc nghỉ và khi truyền là lớp bảo vệ quan trọng, nhưng:

- Service có quyền giải mã vẫn có thể trả nhầm bản ghi tenant khác.
- Log có thể ghi giá trị trước khi mã hóa hoặc sau khi giải mã.
- Pre-signed URL có thể trao quyền đọc tệp mà không qua authz của API.
- Backup được mã hóa vẫn cần IAM, key lifecycle và cơ chế xóa.
- Analytics có thể suy luận thông tin nhạy cảm từ dữ liệu dẫn xuất.

Vì thế, cần xem đồng thời **quyền truy cập, mức tối thiểu dữ liệu và các ranh giới trao đổi**, không coi “database encrypted” là kết luận đã bảo vệ đầy đủ.

## 12. Dependency cũ, build pipeline và supply-chain assumptions

Hệ thống legacy thường có nhiều dependency bắc cầu, công cụ build cũ, plugin được cài tự động và binary không còn biết nguồn. Đây vừa là rủi ro cập nhật, vừa là ranh giới **mã bên ngoài được thực thi với quyền của tổ chức**.

### 12.1. Dấu hiệu rủi ro supply chain

| Dấu hiệu | Vì sao cần quan tâm | Cần kiểm tra |
| --- | --- | --- |
| Không có lockfile hoặc dependency lock | Resolver có thể kéo phiên bản khác qua mỗi build | Đồ thị resolved, reproducibility và quy trình release |
| Build tải artifact từ URL động | Nội dung có thể thay đổi ngoài kiểm soát | Digest/commit, nguồn tin cậy và quyền phát hành |
| Package/plugin không còn bảo trì | Không có bản sửa hoặc hỗ trợ tương thích | Mức phơi lộ, đường thực thi và phương án thay thế |
| Install script chạy trong CI có secrets | Mã bên ngoài có thể đọc token hoặc thay artifact | Quyền CI, egress, secret exposure, sandbox |
| Một SDK kéo nhiều parser không dùng | Tăng bề mặt đầu vào và quyền thực thi | Đồ thị transitive, optional modules, actual artifact |
| Image base không có inventory | Không biết thư viện OS hay runtime thực | SBOM theo artifact, digest image, quyền container |
| Artifact được build thủ công trên máy riêng | Không có provenance/reproducible build | Lịch sử build, người phát hành, kiểm soát môi trường |
| Tất cả service dùng token registry dài hạn | Credential leak ảnh hưởng rộng | Credential scope, thời hạn, rotation và logging |

**Một CVE trên dependency cũ là tín hiệu triage, không tự chứng minh khai thác được trong sản phẩm.** Nhưng “không thấy code gọi tới” cũng chưa đủ để phủ nhận rủi ro: postinstall script chạy lúc build; mã khởi tạo có thể tự chạy; reflection và plugin có thể làm phân tích reachability thiếu.

### 12.2. Đồ thị cần được xem từ nguồn và artifact cuối

~~~text
App
 ├─ SDK A
 │    └─ Parser C
 ├─ SDK B
 │    └─ Parser C
 └─ Build Plugin D
      └─ Native Tool E

Scope:
  - Runtime: A, B, C
  - Build: D, E (có thể chạy trước khi deploy)
  - Artifact: cần kiểm tra nội dung thực, không chỉ manifest
~~~

Nếu gỡ A, Parser C vẫn có thể còn qua B. Nếu chỉ bỏ D khỏi image runtime, code của D vẫn từng chạy ở CI. Do đó, khi nhận diện một nhánh rủi ro cần ghi **nó tồn tại ở scope nào và có quyền gì**.

### 12.3. SBOM và scanner là chứng cứ bổ sung

**Software Bill of Materials (SBOM)** mô tả các thành phần và quan hệ trong phạm vi mà công cụ lập bản kê có thể quan sát. **SCA** hỗ trợ tra advisory và thông tin license. Cả hai không tự chứng minh an toàn:

- Mã vendor hoặc binary nhúng có thể bị bỏ sót.
- Manifest có thể khác artifact cuối.
- Advisory có thể chưa có cho một package bị chiếm quyền phát hành.
- Một package có CVE có thể không ở đường bị ảnh hưởng, cần đánh giá ngữ cảnh.

Nhận diện cần phối hợp **resolved graph, provenance, quyền build, artifact thực, reachable entry point và khả năng cập nhật**, không chỉ xem số dòng cảnh báo.

## 13. Dấu hiệu thiếu quan sát, audit và khả năng kiểm chứng

Một thiết kế có thể có kiểm soát bảo mật nhưng không có bằng chứng nó còn hoạt động sau khi hệ thống được nâng cấp. Ở hệ thống legacy, instrumentation thường được thêm để đo hiệu năng, không được thiết kế để trả lời **quyết định bảo mật nào đã thực thi tại thời điểm xảy ra sự kiện**.

### 13.1. Nhận diện khoảng trống quan sát

| Dấu hiệu | Hậu quả | Đề xuất bằng chứng |
| --- | --- | --- |
| Log chỉ chứa HTTP status, không có action/resource/policy ID | Không biết request có qua object-level authorization | Structured decision log với scope vừa đủ |
| Nhiều exception bị catch và bỏ qua | Không thấy policy/PIP lỗi hoặc dữ liệu thiếu | Reason code, error metric và alert |
| Gateway audit đầy đủ nhưng worker không ghi quyết định | Job có thể chạy theo quyền cũ không có dấu vết | Audit tại điểm thực thi cuối |
| Không có policy digest/epoch | Không xác định được bản rule đã tạo `allow` | Gắn immutable policy version vào decision record |
| Không biết node nào đang dùng quyền/policy cũ | Revocation có thể không đạt phạm vi | Telemetry về active version và freshness |
| Log bao gồm token, PII hoặc raw body | Quan sát trở thành đường rò dữ liệu | Redaction/allowlist, quyền truy cập và retention |
| Không có owner của alert | Sự cố được thấy nhưng không ai xử lý | Routing theo service, runbook và escalation |

Không nên kết luận “không có log tức là request không xảy ra”. Một missing trace có thể do mất telemetry hoặc một đường bypass; cần đối chiếu bằng chứng từ hệ thống tài nguyên và ranh giới khác.

### 13.2. Chứng cứ tốt không cần phơi lộ dữ liệu

Một decision audit minh họa:

~~~json
{
  "decision_id": "dec-example-042",
  "trace_id": "tr-example-712",
  "action": "invoice.export",
  "resource_type": "invoice",
  "enforcement_point": "export-worker",
  "policy_id": "billing.invoice.export",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "entitlement_revision": 83,
  "effect": "deny",
  "reason_code": "PRIVILEGE_REVOKED",
  "environment": "production"
}
~~~

Giá trị trên là giả định. Với đối chiếu chủ thể/tài nguyên thật, dùng tham chiếu có kiểm soát truy cập và thời gian lưu phù hợp. **Không ghi raw JWT, cookie, số tài khoản, nội dung hóa đơn hoặc dữ liệu cá nhân không cần cho mục đích điều tra**.

### 13.3. Metrics giúp phát hiện sự khác biệt giữa policy và thực thi

- Số entry point trong inventory và tỷ lệ có kiểm thử enforcement.
- Tỷ lệ quyết định có policy digest, action, boundary và reason.
- Tần suất lỗi evaluator/PIP, policy invalid, entitlement cache stale.
- Số node sử dụng phiên bản policy ngoài danh sách được phép.
- Tỷ lệ đường xử lý job có authorization tại lúc thực thi.
- Các sự kiện thay đổi quyền admin, cấu hình bypass hoặc secret access bất thường.
- Các request vi phạm bất biến trong môi trường test được kiểm soát, ví dụ cross-tenant `allow`.

Các metrics này cần được kiểm tra cùng nguồn dữ liệu. Đếm số `deny` tăng không tự chứng minh hệ thống bảo mật hơn; một lỗ hổng có thể trả **HTTP 200 thành công** và không tạo lỗi vận hành.

## 14. Quy trình rà soát legacy theo bằng chứng, không đoán mò

Một cuộc rà soát hiệu quả đi từ **giới hạn bài toán** đến **finding có thể kiểm chứng**. Không nên bắt đầu bằng một chiến dịch quét rồi dán mọi cảnh báo vào backlog không có ngữ cảnh.

### 14.1. Quy trình 8 bước

~~~text
Define scope and protected assets
            |
            v
Security invariants + assumptions
            |
            v
Map data flows and entry points
            |
            v
Identify trust boundaries / privileged operations
            |
            v
Collect code + config + deployment evidence
            |
            v
Form hypotheses and test safely
            |
            v
Risk triage + immediate containment if required
            |
            v
Finding, owner, regression tests, review triggers
~~~

**Bước 1 — Khoanh vùng.** Xác định service, module, môi trường, user, dữ liệu và quyền được phép kiểm tra. Đọc build/version thực tế để không đánh giá nhầm code không chạy.

**Bước 2 — Viết bất biến và giả định.** Ví dụ “không có export cross-tenant”, “admin cần scope được cấp”, “PDP timeout không dẫn đến allow”. Ghi giả định quan trọng như “mọi ingress đi qua gateway”.

**Bước 3 — Bản đồ hóa entry points.** Liệt kê HTTP endpoints, RPC, webhook, scheduled jobs, queue consumers, storage URLs, admin utilities và bản sao dữ liệu. Tìm đường tác động thực tế tới resource.

**Bước 4 — Xác định nơi quyền được quyết định.** Với mỗi đường, hỏi principal từ đâu, action/resource nào được đánh giá, ai cấp quyền, PEP ở đâu và lỗi được xử lý thế nào.

**Bước 5 — Thu thập bằng chứng.** Kết hợp review source, runtime config, IAM/DB grants, policy artifacts, SBOM, telemetry và những kiểm thử đã có.

**Bước 6 — Kiểm chứng giả thuyết an toàn.** Dùng tài khoản/tenant giả ở staging, mock hoặc test cô lập. Mô phỏng timeout, input thiếu, quyền bị thu hồi, queue retry và đường không qua gateway khi được cho phép.

**Bước 7 — Triage.** Ưu tiên theo tác động, phơi lộ, khả năng đi đến tài sản, quyền của thành phần, các kiểm soát bù trừ và mức bất định. Nếu có đường rò dữ liệu đang hoạt động, chuyển sang containment/incident theo quy trình.

**Bước 8 — Ghi finding.** Mỗi finding có đường rủi ro, phiên bản/phạm vi, bằng chứng, owner, mức độ ưu tiên, biện pháp giảm thiểu, test chứng minh sửa và trigger review.

### 14.2. Nguồn chứng cứ và giới hạn

| Phương pháp | Phát hiện tốt | Giới hạn thường gặp |
| --- | --- | --- |
| Review kiến trúc và luồng dữ liệu | Trust boundary, đường bypass, đặc quyền hệ thống | Dễ thiếu tuyến mới nếu tài liệu lỗi thời |
| Static analysis (SAST) | Pattern code nguy hiểm và một số luồng dữ liệu | False positive/negative, khó hiểu runtime configuration |
| Software composition analysis (SCA) | Dependency, advisory và metadata package | Không xác minh reachability hoặc hành vi mã độc chưa biết |
| Configuration/IaC review | IAM, ingress, storage ACL, TLS flags | Không nhìn thấy hành vi app nếu control khác sai |
| DAST/API test được phép | Hành vi runtime của endpoint trong phạm vi test | Giới hạn coverage, dữ liệu và môi trường |
| Unit/integration/security regression | Bất biến cụ thể trong scenario đã lập | Không bao phủ mọi đường chưa được inventory |
| Audit/telemetry analysis | Bất thường và luồng traffic thực | Thiếu log không chứng minh không có rủi ro |
| Threat modeling | Khả năng tấn công từ luồng, actor và ranh giới | Phụ thuộc chất lượng mô hình và giả định |
| Artifact/SBOM inspection | Thành phần thực trong bản phân phối | Có thể bỏ sót binary nhúng, cấu hình tải động |

**Kết hợp nhiều nguồn** quan trọng hơn tối ưu một công cụ. Ví dụ scanner thấy một module parser cũ; review luồng cho thấy chỉ parser xử lý file partner; config chứng minh parser có thể nhận XML từ nguồn ngoài; test xác định behavior. Nhờ đó, nhóm có thể đưa ra nhận định dựa trên đường tác động thực, không chỉ phiên bản thư viện.

### 14.3. Không kiểm tra phá hoại trên production

Mục đích giai đoạn nhận diện là hiểu hệ thống và có bằng chứng đủ cho quyết định. Tùy quyền và môi trường, có thể:

- Thử với tenant giả, dữ liệu giả, object không chứa dữ liệu thật.
- Dùng unit/integration contract tests xác nhận từ chối, thay vì tạo truy cập trái phép thật.
- Phân tích hành vi `fail closed` bằng dependency giả/lỗi được chèn ở staging.
- Dùng network policy và cấu hình phân quyền để xác minh đường bypass, không tự tìm cách vượt hệ thống ngoài scope.
- Khi phát hiện nguy cơ nghiêm trọng trên production, báo owner/on-call và áp quy trình containment được ủy quyền.

Không phải lỗ hổng nào cũng cần chứng minh “khai thác thành công” mới được ưu tiên; điều đó có thể làm tăng hậu quả cho khách hàng.

## 15. Đánh giá mức độ ưu tiên và ghi finding có thể xử lý

**Security triage** không nên chỉ xếp hạng dựa trên tuổi code, số issue hoặc điểm scanner. Hãy mô tả **đường từ chủ thể có thể gây hại tới tài sản**, cùng các điều kiện bảo vệ.

### 15.1. Các chiều đánh giá

| Chiều | Câu hỏi |
| --- | --- |
| **Impact** | Hành vi xấu nhất có thể gây lộ dữ liệu, sai toàn vẹn, gián đoạn hay mở quyền quy mô nào? |
| **Exposure** | Đường vào có public, partner, nội bộ, admin hay chỉ test? Có thể tới được từ caller không tin cậy? |
| **Privilege** | Thành phần bị ảnh hưởng có quyền DB, network, secrets hoặc tenant rộng tới đâu? |
| **Exploit conditions** | Cần những điều kiện nào, đã có đường gọi/chuyển trạng thái hợp lệ hay chưa? |
| **Compensating controls** | Có lớp chặn đáng tin nào còn hiệu lực? Có thể bị bypass qua đường khác không? |
| **Detectability** | Nếu xảy ra, có log/alert đủ để phát hiện và điều tra không? |
| **Uncertainty** | Bằng chứng nào còn thiếu? Thiếu thông tin có làm thay đổi quyết định không? |
| **Remediation cost** | Có thể chặn ngay qua config/quyền hay cần refactor dài hạn? |

Một lỗi `allow` cross-tenant ở endpoint ít traffic nhưng public có thể được ưu tiên cao hơn hàng chục package cũ chỉ chạy trong build cô lập. Một admin credential quá rộng cũng có thể nguy hiểm ngay cả khi tần suất sử dụng thấp.

### 15.2. Ma trận ưu tiên minh họa

| Finding | Phơi lộ | Tác động có thể có | Bằng chứng hiện tại | Ưu tiên xử lý |
| --- | --- | --- | --- | --- |
| API đọc invoice chỉ theo ID, không thấy tenant authz | Public đã xác thực | Lộ dữ liệu tenant khác | Source + test staging xác nhận đường thiếu kiểm soát | Khẩn cấp nếu đường production tương tự |
| Worker tin `authorized=true` sau enqueue | Async nội bộ | Export sau thu hồi quyền | Source, chưa có test khi revoke | Cao; chặn hoặc kiểm tra quyền ở execution |
| Key cũ dùng chung nhiều service | Nội bộ với quyền mạnh | Mở rộng ảnh hưởng khi lộ key | IAM và inventory xác nhận dùng chung | Cao; kế hoạch tách/rotation an toàn |
| Package cũ có advisory, chỉ ở test | CI cô lập | Tác động tùy điều kiện build | Graph cho thấy test scope, chưa thấy code path | Triage theo quyền CI và tính áp dụng |
| Không có policy version trong log | Mọi vùng | Khó điều tra sự cố | Audit schema thiếu trường | Cần bổ sung, mức độ tùy phạm vi |

Đây là **đánh giá giả định**, không phải mức severity chính thức. Các tổ chức cần áp dụng tiêu chí riêng theo dữ liệu và incident policy. Không tự gán “Critical” chỉ vì lệnh grep tìm thấy một tên hàm đáng ngờ.

### 15.3. Mẫu finding

~~~markdown
# FINDING-LEG-017: Export worker tin quyền từ message cũ

Status: VALIDATION_REQUIRED
Component: invoice-export-worker
Environment: production candidate / staging test
Affected action: invoice.export
Security invariant:
  Không export theo quyền đã bị thu hồi tại thời điểm execution.

Observation:
  Worker đọc message.authorized và thực thi mà không kiểm tra
  entitlement hiện hành. Chưa có evidence về guardrail hạ tầng.

Threat path:
  User enqueue hợp lệ -> role bị thu hồi -> worker chạy message cũ
  -> file export có thể được tạo theo quyền không còn hiệu lực.

Evidence:
  - Code review: job consumer version R12
  - Contract test: revoke-after-enqueue chưa có
  - Assumption: worker chỉ nhận message từ producer đáng tin

Impact / uncertainty:
  Rủi ro lộ dữ liệu nhạy cảm; cần xác minh mọi đường storage access.

Immediate containment:
  Nếu không xác minh được quyền, tạm dừng export nhạy cảm.

Recommended remediation:
  PEP tại worker, nguồn entitlement tin cậy, kiểm tra quyền tại
  execution, scope dữ liệu và audit decision.

Verification:
  Test revoke trước execution, queue retry, partition,
  không có file được tạo khi không đủ quyền.

Owner: Invoice Platform
Review trigger: thay queue, policy, token lifetime hoặc thêm vùng.
~~~

**Finding phải tách observation và giả thuyết.** Mẫu trên không khẳng định production đã rò dữ liệu, vì vẫn cần xác minh các guardrail thực tế. Nếu test hoặc telemetry cho thấy dữ liệu đã bị xuất trái phép, trạng thái và quy trình xử lý phải được nâng tương ứng.

## 16. Case study: monolith một tenant được mở rộng thành SaaS đa tenant

### 16.1. Bối cảnh

Một ứng dụng kế toán vận hành 8 năm, ban đầu mỗi khách hàng dùng một instance với database riêng. Sau khi chuyển sang mô hình SaaS, nhiều tenant dùng cùng database. Nhóm chỉ bổ sung `tenant_id` ở một số bảng và xác thực JWT tại gateway; nhiều đường legacy vẫn dùng object ID trực tiếp.

Kiến trúc đang có:

~~~text
 [Browser / Partner]
         |
         v
  [API Gateway]
         |
         +---> [Invoice API] -------> [Shared Invoices DB]
         |           |
         |           +---> [Legacy Report Module]
         |                         |
         |                         v
         |                     [Export Queue]
         |                         |
         |                         v
         +------------------> [Export Worker] ---> [Object Store]
         |
         +---> [Support Admin] ------------------> [Shared DB]
~~~

**Mục tiêu bảo mật:** user tenant A không được đọc, sửa hoặc xuất dữ liệu tenant B. Quyền `invoice.export` có thể bị thu hồi; thao tác export cần giữ nguyên các bất biến dù chạy bất đồng bộ.

### 16.2. Assumptions có nguy cơ đã hết hiệu lực

| Assumption lịch sử | Vì sao có thể sai | Bằng chứng phải thu thập |
| --- | --- | --- |
| “Mỗi database chỉ chứa một tenant” | Nay dùng shared database | Schema, DB grants, truy vấn và điều kiện tenant |
| “Gateway là đường vào duy nhất” | Partner, admin và worker có đường riêng | Ingress inventory, internal routes và job topology |
| “Role trong JWT luôn phản ánh quyền” | Role có thể bị thu hồi trước token expiry | Revocation contract, cache và worker checks |
| “Mọi export đều do API kiểm tra quyền” | Report module hoặc worker có thể bypass | Flow trace, consumer code, storage permissions |
| “Admin cần xem mọi tenant” | Không giới hạn ticket, phạm vi và thời hạn | Support workflows, IAM, audit và approval |
| “Tệp export chỉ có người tạo đọc được” | Object ACL/URL có thể rộng | Bucket policy, URL TTL, object key mapping |

### 16.3. Tín hiệu từ source code

Module đọc invoice:

~~~typescript
// Code legacy giả định để minh họa một dấu hiệu.
async function loadInvoice(id: string) {
  return invoiceRepository.findById(id);
}
~~~

Report module:

~~~typescript
// Dữ liệu request chưa chứng minh có quyền mở rộng tenant.
async function queueExport(req: Request) {
  await exportQueue.send({
    tenantId: req.query.tenantId,
    invoiceIds: req.body.invoiceIds,
    authorized: true
  });
}
~~~

Worker:

~~~typescript
// Red flag: tin flag được tạo ở bước trước như quyền vô thời hạn.
async function handleExport(message: ExportMessage) {
  if (!message.authorized) return;
  const invoices = await invoiceRepository.loadMany(message.invoiceIds);
  await objectStorage.writeCsv(invoices);
}
~~~

Không nên gọi những đoạn code này là bằng chứng đủ về toàn hệ thống nếu chưa biết middleware, database RLS, queue signature, storage ACL và hạ tầng. Nhưng chúng xác định **ba giả thuyết rõ ràng để kiểm tra**: thiếu tenant scope, tin quyền client/queue và đường export không có quyết định tại execution.

### 16.4. Bản đồ đường rủi ro

~~~text
User tenant A
   |
   +--> /invoices/{id} ----> shared DB
   |       (id tenant B?)
   |
   +--> /reports/export --> Queue --> Worker --> Object Store
   |                                     |
   |                               dùng role tại T1?
   |
   +--> support route ----> DB (account có quyền rộng?)
~~~

Các câu hỏi cần trả lời:

1. Khi truyền ID invoice của tenant B từ user A ở **môi trường test**, API có từ chối trước khi trả dữ liệu không?
2. Đường report có ràng buộc invoice IDs với tenant từ **principal đáng tin** không?
3. Nếu role `invoice.export` bị thu hồi giữa lúc enqueue và execute, worker có kiểm tra lại không?
4. Tệp export sinh ra có thể đọc qua URL hoặc service account nào?
5. RLS hoặc database grants có thể ngăn các đường thiếu kiểm tra ở tầng ứng dụng không?
6. Support route có lý do, scope, thời hạn và audit quyền truy cập tenant khác không?

### 16.5. Kết luận review theo mức bằng chứng

| Thành phần | Quan sát | Tình trạng | Hành động tiếp theo |
| --- | --- | --- | --- |
| `loadInvoice(id)` | Không thấy tenant filter trong hàm | Signal | Kiểm tra caller, RLS và negative test |
| `queueExport(req)` | Tenant lấy từ request; flag quyền tự đặt | Strong signal | Truy vết principal và quyền ở API + worker |
| `handleExport` | Không thấy kiểm tra entitlement khi thực thi | Supported finding nếu không có guardrail khác | Test revoke-after-enqueue, đánh giá nguồn quyền |
| Object store | Chưa thấy ACL/URL policy | Unknown | Review IAM, pre-signed URL, quyền download |
| Support route | Có direct DB access | Signal | Xác minh scope, lý do, TTL và audit |

**Không đánh dấu toàn bộ hệ thống “đã bị khai thác” từ vài đoạn source**, nhưng cũng không nên trì hoãn bảo vệ một đường rõ ràng có nguy cơ cao. Nếu thiếu bằng chứng cần thiết cho bất biến bắt buộc, gate triển khai mới phải giữ trạng thái **PENDING/BLOCKED** cho đến khi kiểm tra xong.

### 16.6. Ưu tiên giảm thiểu không cần rewrite ngay

- Giới hạn API/report theo tenant và action ở điểm thực thi; kiểm tra ở database khi phù hợp.
- Buộc export worker xác thực nguồn message và kiểm tra quyền hiện hành lúc thực thi.
- Giảm IAM của worker và object storage, áp URL hạn ngắn và scope rõ.
- Bổ sung negative tests cross-tenant, retry, token revoke và missing context.
- Bổ sung decision audit, version policy và metric phát hiện worker sử dụng trạng thái stale.
- Khóa các route không còn dùng, tắt credential mặc định và hạn chế đường admin.
- Sau khi có baseline và kiểm soát bảo vệ, mới quyết định tách module hoặc di chuyển dữ liệu từng phần.

Việc thay monolith bằng microservices **không tự sửa BOLA, quyền rộng hoặc secret management**. Một cuộc refactor tốt phải chuyển bất biến và bằng chứng kiểm thử sang kiến trúc mới, thay vì mang nguyên giả định legacy sang nhiều service.

## 17. Từ finding đến lộ trình refactor có kiểm soát

Nhận diện rủi ro là đầu vào cho refactoring, không phải giấy phép sửa mọi module cùng lúc. Legacy thường thiếu test, có consumer không được tài liệu hóa và phụ thuộc vào hành vi cũ; thay đổi đột ngột có thể **xóa lớp bảo vệ đang hoạt động** hoặc làm lộ dữ liệu trong quá trình migration.

### 17.1. Ba mức can thiệp

| Mức | Ví dụ | Khi nào nên dùng | Điểm cần xác minh |
| --- | --- | --- | --- |
| **Containment ngay** | Chặn route lộ dữ liệu, giảm IAM, vô hiệu credential bị lộ, chặn export thiếu authz | Đường rủi ro cao hoặc dấu hiệu incident | Không còn đường thao tác trái bất biến; có cách phục hồi vận hành |
| **Thêm lớp bảo vệ & test** | PEP tại worker, tenant-scoped query, policy bundle, audit, regression tests | Cần giữ hệ thống chạy và giảm rủi ro từng bước | Kiểm tra đầy đủ entry point, lỗi PDP, cache và quyền admin |
| **Refactor cấu trúc** | Tách chức năng, đổi identity propagation, thay SDK, tách database/tenant | Nợ kiến trúc làm kiểm soát khó duy trì | So sánh trước/sau, migrate data/permissions, canary và rollback |

Không bắt buộc làm ba mức theo thứ tự cứng: một lỗ hổng đang bị khai thác có thể cần containment tức thì; một module không dùng có thể loại bỏ luôn. Điều quan trọng là **mỗi bước có invariant, test, owner và kế hoạch khi không đạt**.

### 17.2. Strangler pattern có điều kiện an toàn

**Strangler pattern** chuyển dần chức năng từ hệ thống cũ sang thành phần mới qua một đường điều phối có kiểm soát. Mục tiêu là giảm thay đổi một lần, nhưng có nguy cơ hai đường thực thi dùng policy khác nhau.

~~~text
                   [Gateway / Router]
                          |
                  +-------+-------+
                  |               |
                  v               v
             [Legacy path]    [New path]
                  |               |
              Legacy PEP       New PEP
                  |               |
                  +-------+-------+
                          |
                   [Protected data]
~~~

Cần xác minh:

1. Đường legacy và đường mới cùng giữ bất biến tenant/action/resource.
2. Router không cho client chọn bản yếu hơn để bỏ qua chính sách.
3. Các đường ghi dùng contract và cách xử lý concurrency phù hợp, tránh double-write trái chính sách.
4. Logging có thể phân biệt kết quả/phiên bản theo từng đường.
5. Nếu một đường lỗi, fallback không tự chuyển request sang đường yếu hơn.
6. Sau khi loại đường cũ, quyền database/storage và route cũ được thu hồi thật sự.

**Không coi “route 95% traffic sang bản mới” là đã an toàn** khi 5% còn lại vẫn có thể bị khai thác. Với lỗ hổng bảo mật trọng yếu, cần chặn đường yếu ở toàn phạm vi trước khi canary kéo dài.

### 17.3. Characterization tests khác security regression tests

**Characterization tests** ghi lại hành vi đang tồn tại để giảm hồi quy khi sửa legacy. Nhưng nếu hành vi hiện tại cho phép cross-tenant, test “ghi lại hành vi” không được biến lỗ hổng thành yêu cầu phải giữ.

Phân biệt:

| Loại test | Mục đích | Khi phát hiện hành vi không an toàn |
| --- | --- | --- |
| Characterization | Hiểu output, lỗi và hợp đồng cũ | Đánh dấu hành vi sai; không hợp thức hóa thành acceptance |
| Security invariant | Chứng minh không vi phạm boundary | Bắt buộc kết quả deny/chặn |
| Compatibility | Xác minh consumer hợp lệ còn hoạt động | Có thể sửa consumer, adapter hoặc migration |
| Fault injection | Xem hành vi khi dependency lỗi | Không cho lỗi biến thành quyền |
| Data migration validation | Kiểm tra quyền và tính toàn vẹn khi chuyển dữ liệu | Block nếu row mất tenant/owner hoặc ACL sai |

Một bộ test tốt cần **giữ chức năng hợp lệ nhưng thay đổi hành vi vốn không an toàn**. Đó là khác biệt giữa refactor làm sạch cấu trúc và refactor an toàn.

### 17.4. Kiểm soát thay đổi không tạo bypass mới

Ví dụ khi nâng một app lên mô hình đa tenant:

- Tạo tenant context từ principal đáng tin và ràng buộc ở query/mutation.
- Không cấp quyền database rộng cho service mới chỉ để “chạy migration”.
- Với dữ liệu chuyển đổi, xác minh số bản ghi, tenant mapping, owner, ACL và trạng thái secrets.
- Tránh dùng fallback sang truy vấn không lọc tenant khi schema mới chưa sẵn sàng.
- Nếu schema dữ liệu chưa đáp ứng invariant, ưu tiên **chặn thao tác rủi ro** thay vì tự suy đoán tenant.
- Dọn các route, tài khoản và feature flag của đường cũ khi kết thúc chuyển đổi.

Đường refactor an toàn có thể dài hơn đường “rewrite cho nhanh”, nhưng giảm khả năng tạo thêm rủi ro trong quá trình thay đổi.

## 18. Cách xử lý false positive, false negative và khoảng thiếu bằng chứng

Một phần kỹ năng nhận diện là **không khẳng định quá mức**, đồng thời không bỏ qua dấu hiệu chỉ vì scanner có nhiễu.

### 18.1. Ví dụ false positive có thể gặp

- Static scanner báo `eval` trong mã test không có đường chạy production; cần xác minh build/scope trước khi xếp rủi ro runtime.
- Có HTTP trong health check chỉ được dùng bên trong đường mã hóa đã quản trị; cần xem topology và trust boundary.
- Query theo ID nhưng database RLS đáng tin thực sự chặn cross-tenant; cần kiểm tra session context, DB role và khả năng bypass.
- Một password-looking string trong fixture test không phải secret production; vẫn cần xem nó có vô tình trùng credential thật không.
- Dependency có advisory nhưng package không nằm trong artifact bị ảnh hưởng; cần kiểm tra các scope build, native và install scripts.

### 18.2. Ví dụ false negative đáng cảnh giác

- Scanner không thấy vấn đề vì logic quyền nằm trong stored procedure hoặc query động.
- Source của API có middleware đúng nhưng URL object storage có quyền đọc ngoài kiểm soát.
- Unit test đạt nhưng một worker mới đi qua message queue, không được coverage.
- Tất cả package được cập nhật nhưng CI job chạy với secrets và egress không giới hạn.
- Token được ký đúng nhưng role trong token đã bị thu hồi; không kiểm tra entitlement hiện hành.
- Network policy chặn ingress internet nhưng workload nội bộ bị xâm nhập có thể gọi service bằng quyền rộng.

### 18.3. Cách ghi bất định một cách hữu ích

Thay vì:

> “Có thể bị hack vì code cũ, severity Critical.”

Hãy ghi:

> “Handler `GET /invoices/{id}` tải đối tượng theo ID và không thấy kiểm tra tenant trong phạm vi source đã review. Chưa xác minh RLS và quyền DB production. Nếu không có lớp chặn khác, caller đã xác thực có thể truy cập invoice ngoài tenant. Cần review DB role và negative test cross-tenant trước khi mở rộng traffic.”

Lời ghi nhận này đủ rõ để owner biết **điều gì đã quan sát**, **điều gì chưa biết** và **kiểm chứng nào cần làm**. Không dùng mơ hồ để trì hoãn kiểm tra; nhưng cũng không phát biểu một sự cố chưa có bằng chứng như đã xảy ra.

## 19. Checklist nhận diện thiết kế legacy không an toàn

### 19.1. Phạm vi và ranh giới

- [ ] Đã xác định assets, data classification, user, workload và business actions trọng yếu.
- [ ] Đã kiểm tra phiên bản code/config/artifact thực sự đang chạy.
- [ ] Đã có sơ đồ luồng dữ liệu gồm API, RPC, queue, admin, cache, index, object store và backup.
- [ ] Mọi trust boundary có nguồn dữ liệu, danh tính và điểm thực thi quyền rõ ràng.
- [ ] Đã ghi assumption nào còn đúng, assumption nào chưa có bằng chứng.
- [ ] Có phạm vi thử nghiệm được phép, dữ liệu giả và quy trình báo sự cố.

### 19.2. Phân quyền và đặc quyền

- [ ] Không đồng nhất authentication với authorization trên action/object.
- [ ] Đã test quyền trên ID tài nguyên và các endpoint list/search/export.
- [ ] Không dùng tenant, owner, role hoặc `isAdmin` do client tự khai làm bằng chứng cấp quyền.
- [ ] Worker, batch, support/admin và storage có kiểm soát tương đương, không có đường bypass.
- [ ] Service account, DB grants, IAM và CI permissions được rà soát theo least privilege.
- [ ] Có policy cho break-glass: chủ thể, mục đích, scope, TTL, audit và revocation.
- [ ] Đã kiểm tra cache và token theo contract thu hồi quyền.

### 19.3. Input, crypto và dữ liệu

- [ ] Đã truy vết input không tin cậy tới SQL/command/file parser/HTTP fetch và các sink liên quan.
- [ ] Có schema validation, giới hạn tài nguyên và output encoding theo ngữ cảnh.
- [ ] Credentials/secrets không bị hard-code, lộ trong log hoặc cấp quyền quá rộng.
- [ ] Crypto/TLS/credential lifecycle có owner và phương án rotation/migration kiểm chứng được.
- [ ] Dữ liệu PII được giới hạn mục đích, quyền truy cập, retention và đường xuất.
- [ ] Bản sao log/cache/search/analytics/backup không trở thành đường đọc yếu hơn nguồn chính.

### 19.4. Phòng vệ và vận hành

- [ ] Có xử lý deny/restricted cho lỗi PDP, config, entitlement và policy artifact.
- [ ] Không có fallback tự `allow` khi timeout, thiếu tenant hoặc cache stale.
- [ ] Có bản kê dependency/build/runtime phù hợp và kiểm soát provenance, install scripts.
- [ ] Đã đánh giá đường admin/debug/legacy endpoint không còn dùng.
- [ ] Audit có action, enforcement point, policy version và reason mà không chứa secrets không cần.
- [ ] Các finding đều có scope, bằng chứng, unknown, impact, owner và test sửa.
- [ ] Có release gate/containment cho lỗ hổng trọng yếu trước khi refactor dài hạn.
- [ ] Không lấy kết quả test chức năng đạt làm bằng chứng security invariant đã đúng.

## 20. Bài tập thực hành

### Bài tập A — Tìm red flag, tránh kết luận vội

Cho đoạn code minh họa:

~~~typescript
async function getCustomer(req: Request) {
  const user = await authenticate(req);
  if (!user) throw unauthorized();

  return customerRepository.findById(req.params.customerId);
}
~~~

Yêu cầu:

1. Chỉ ra **hai dấu hiệu** có thể vi phạm object-level authorization.
2. Vì sao đoạn code **chưa đủ** kết luận production có thể bị đọc cross-tenant?
3. Cần kiểm tra middleware, RLS, DB role và trust boundary nào?
4. Đề xuất một negative test với **dữ liệu giả** để xác minh invariant tenant.
5. Viết finding có ba mục **Observed / Unknown / Next verification**.

**Tiêu chí đạt:** không tuyên bố “đã lộ dữ liệu” chỉ từ một hàm, nhưng xác định được đường thiếu kiểm soát cần điều tra.

### Bài tập B — Kiểm tra quyền sau khi chuyển sang worker

Hệ thống cũ xác thực user tại API, lưu message:

~~~json
{
  "user_id": "u-test-5",
  "tenant_id": "tenant-A",
  "action": "invoice.export",
  "authorized": true,
  "invoice_ids": ["inv-101", "inv-102"]
}
~~~

Worker xử lý message sau 20 phút, dùng service account có quyền đọc tất cả invoice và ghi file vào shared bucket.

Hãy:

1. Vẽ đường từ caller tới file xuất.
2. Ghi ít nhất bốn assumption có thể sai.
3. Phân tích rủi ro khi quyền user bị thu hồi trong 20 phút chờ.
4. Nêu PEP thích hợp ở API, worker và storage.
5. Đề xuất kiểm tra tenant và quyền ở thời điểm thực thi cùng lỗi phải deny.
6. Thiết kế test khi message bị replay hoặc PDP timeout.

**Gợi ý:** message `authorized=true` không phải bằng chứng quyền còn hiệu lực. Mức độ nhất quán revocation phải được xác định theo yêu cầu sản phẩm.

### Bài tập C — Đánh giá tài khoản và dependency legacy

Một job báo cáo định kỳ sử dụng cùng service account với web application. Account có quyền `SELECT` mọi bảng, ghi một bucket, thay đổi IAM và đọc secrets. CI dùng plugin không rõ phiên bản, có install hook truy cập mạng.

Lập bảng:

| Hạng mục | Điều cần quan sát | Rủi ro | Kiểm soát ngắn hạn | Bằng chứng hoàn tất |
| --- | --- | --- | --- | --- |
| Service account | ... | ... | ... | ... |
| Database access | ... | ... | ... | ... |
| Object storage | ... | ... | ... | ... |
| CI plugin | ... | ... | ... | ... |

Phân biệt phần **đã xác minh** và **cần điều tra thêm**. Đề xuất quyền tối thiểu cho report job mà không tự làm hỏng các tác vụ migration hợp lệ.

### Bài tập D — Chọn ưu tiên giữa năm finding

Giả sử một hệ thống có:

1. Public API có dấu hiệu thiếu tenant authorization ở route đọc hóa đơn.
2. Một dependency parser cũ với advisory nhưng chỉ nằm trong test scope đã được cô lập.
3. Production secret xuất hiện trong log có nhiều người đọc.
4. Một admin endpoint không còn dùng nhưng vẫn được triển khai với quyền cao.
5. Dashboard không ghi policy digest trong decision audit.

Hãy xếp **ưu tiên điều tra và containment**, dựa trên exposure, impact, quyền, bằng chứng và mức bất định. Đừng chỉ chọn theo số CVE. Nêu trường hợp nào cần xử lý ngay trước khi có kế hoạch refactor, và cần hỏi thêm gì trước khi kết luận.

### Bài tập E — Lập kế hoạch refactor an toàn cho monolith

Monolith từng phục vụ một tenant nay chạy shared database. Nhóm muốn tách thành `Customer Service` và `Billing Service` trong hai tháng, đồng thời giữ hoạt động xuất file.

Hãy xây dựng kế hoạch ba giai đoạn:

- **Baseline:** assets, trust boundaries, IAM, invariant tenant, test, log và dữ liệu đang lưu.
- **Protect:** quyền hẹp, tenant-scoped queries, PEP tại worker, xử lý lỗi và containment.
- **Migrate:** route canary, đồng bộ phiên bản policy, data migration, xác minh hai đường, xóa quyền/route cũ.

Đề xuất ít nhất bốn release gates; bảo đảm một bản cũ không được dùng để rollback nếu nó mở lại lỗi cross-tenant.

### Bài tập F — Thẩm định một kết luận của scanner

Scanner báo: “Thư viện XML phiên bản cũ có advisory mức cao”, nhưng tài liệu build cho biết thư viện chỉ dùng trong plugin test. Nhóm phát triển đề nghị đóng finding ngay.

Hãy giải thích:

1. Vì sao **scope test** có thể giảm rủi ro production nhưng chưa đủ khẳng định an toàn?
2. Cần kiểm tra plugin, install scripts, CI secrets, network egress và artifact cuối thế nào?
3. Điều kiện nào cho phép hạ ưu tiên hoặc đóng finding có căn cứ?
4. Khi nào vẫn cần cập nhật, thay thế hoặc cách ly dependency?

**Tiêu chí đạt:** đưa ra quyết định dựa trên scope, thực thi và quyền thực tế; không chỉ trên nhãn “dev dependency”.

## 21. Tổng kết

Nhận diện thiết kế legacy không an toàn là công việc **khôi phục và kiểm tra lại các giả định bảo mật của hệ thống**. Dấu hiệu nguy hiểm thường không nằm ở một cú pháp lỗi thời duy nhất, mà ở những đoạn nối giữa các thành phần: principal được tin từ header, tài nguyên được tải chỉ theo ID, job chạy theo quyền cũ, quyền service account quá rộng, dữ liệu sao chép qua log, dependency được cài với đặc quyền build hoặc fallback chuyển lỗi thành allow.

Một quy trình hiệu quả bắt đầu bằng **tài sản và bất biến**, tiếp đến vẽ luồng dữ liệu và trust boundary, truy vết điểm vào tới tác động, thu thập **source/config/runtime evidence**, kiểm chứng với dữ liệu thử được phép, phân loại rủi ro và ghi finding có trách nhiệm. **Red flag không tự là sự cố đã xác nhận; không có cảnh báo cũng không tự là bằng chứng an toàn.**

Trong giai đoạn cải tiến, ưu tiên **đóng đường tấn công nguy hiểm, giới hạn đặc quyền và dựng kiểm thử bất biến** trước khi thay đổi cấu trúc lớn. Một migration tốt không chỉ giữ ứng dụng chạy mà còn giữ mọi điểm thực thi chịu cùng nguyên tắc: **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu và không thực hiện hành động nhạy cảm khi chưa xác minh được quyền**.

Trước mỗi quyết định refactor, hãy hỏi: **“Nếu một giả định lịch sử đã sai, caller có thể đi theo đường nào để chạm dữ liệu hoặc quyền không được phép, và bằng chứng nào chứng minh chúng ta đã chặn đường đó?”** Đó là điểm khởi đầu của việc cải tiến legacy theo hướng an toàn, có thể kiểm chứng và phát triển lâu dài.
