# Reference monitor

## 1. Reference monitor là gì và giải quyết bài toán nào?

Một ứng dụng có thể kiểm tra danh tính chính xác nhưng vẫn làm lộ dữ liệu nếu có **một đường truy cập không đi qua kiểm soát quyền**. Ví dụ, API đọc hóa đơn kiểm tra tenant của người dùng rất chặt, nhưng endpoint tải tệp đính kèm sử dụng URL trực tiếp đến object storage mà không kiểm tra quyền. Kẻ tấn công không cần phá thuật toán phân quyền: chỉ cần tìm đường bỏ qua nó.

**Reference monitor** là một mô hình khái niệm cho cơ chế trung gian kiểm soát các yêu cầu truy cập từ **chủ thể (subject)** đến **đối tượng/tài nguyên (object)**. Trước khi thao tác được thực hiện, cơ chế này đánh giá yêu cầu theo chính sách bảo mật và quyết định có cho phép hay không. Trong thực tế, mô hình có thể được hiện thực bằng kiểm soát quyền của hệ điều hành, hypervisor, database, gateway kết hợp service, middleware, policy engine và các điểm thực thi trên đường dữ liệu.

Ví dụ yêu cầu:

~~~text
Subject:   user-125 của tenant-A
Action:    invoice.read
Object:    invoice-952 thuộc tenant-B
Context:   API production, request đã xác thực
Policy:    chỉ đọc nếu đúng tenant VÀ có quyền invoice:read
Decision:  DENY
~~~

Reference monitor không phải tên một sản phẩm hay một thư viện nhất định. Đây là **một mục tiêu thiết kế**: bảo đảm mọi truy cập cần bảo vệ được trung gian kiểm tra tại vị trí không thể tùy tiện đi vòng, với cơ chế có thể tin cậy và kiểm chứng.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, mô hình này hiện thực hóa những nguyên tắc thiết kế an toàn: **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và **giảm bề mặt tấn công**. Khi review kiến trúc, câu hỏi trọng tâm là: **“Có bất kỳ đường đi nào từ người gọi tới tài nguyên được bảo vệ mà không chịu cùng một bất biến an ninh không?”**

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích ba thuộc tính truyền thống của reference monitor: **complete mediation**, **tamper resistance** và **verifiability/smallness**.
2. Phân biệt **authentication** (xác thực danh tính), **authorization** (cấp quyền), **policy decision** và **policy enforcement**.
3. Xác định đối tượng, chủ thể, thao tác, nguồn thuộc tính và ranh giới tin cậy trong một kiến trúc nhiều dịch vụ.
4. Thiết kế các điểm thực thi phù hợp để bảo vệ API, database, object storage, queue và background worker.
5. Đánh giá cache, phiên quyền, lỗi evaluator, thay đổi thuộc tính và nguy cơ **TOCTOU**.
6. Kiểm thử các đường đi vòng, lập bằng chứng điều tra và xây dựng checklist trước triển khai.

## 2. Ba thuộc tính cốt lõi của reference monitor

Theo mô hình reference monitor cổ điển, cơ chế bảo vệ cần đáp ứng ba thuộc tính sau. Chúng liên quan chặt chẽ, nhưng **không thay thế cho nhau**:

| Thuộc tính | Câu hỏi kiểm tra | Lỗi ví dụ |
| --- | --- | --- |
| **Complete mediation** — trung gian mọi truy cập | Mọi thao tác vào tài nguyên đều phải qua kiểm soát phù hợp? | Endpoint phụ đọc trực tiếp database, bỏ qua kiểm tra ở API chính |
| **Tamper-proof / tamper resistant** — không dễ bị sửa hoặc vô hiệu | Chủ thể không được phép có thể thay policy, tắt enforcement hoặc giả mạo kết quả không? | Người gọi gửi header `X-Is-Admin: true` và middleware tin ngay |
| **Small enough to verify** — đủ nhỏ, đơn giản để kiểm chứng | Cơ chế có thể được hiểu, review, kiểm thử và đánh giá độc lập không? | Logic phân quyền rải rác qua hàng trăm handler, mỗi nơi một kiểu |

### 2.1. Complete mediation: không có đường vòng

Trước một thao tác nhạy cảm, phải kiểm tra điều kiện ủy quyền tương ứng. Các thao tác không chỉ là `GET` hay `POST`; trong hệ thống thực có thể là:

- Đọc, sửa, xóa, liệt kê hoặc xuất bản ghi.
- Tải file và yêu cầu cấp URL truy cập tệp.
- Kích hoạt job, retry, replay event hoặc tạo báo cáo định kỳ.
- Truy xuất cache, index tìm kiếm, bản sao analytics hoặc backup.
- Thực hiện chức năng quản trị, impersonation hoặc hỗ trợ khẩn cấp.
- Chuyển tiếp yêu cầu qua gateway, proxy, webhook hoặc service nội bộ.

**Complete mediation không nhất thiết có nghĩa gọi một server phân quyền qua mạng cho từng byte.** Mô hình có thể dùng các điểm thực thi phân tán, cache quyết định có điều kiện và cơ chế cấp quyền có thời hạn. Điều cần chứng minh là **mọi lần sử dụng tài nguyên** đều nằm trong bảo đảm chính sách đã được xác định, bao gồm độ mới và khả năng thu hồi khi cần.

### 2.2. Tamper resistance: không trao quyền thay đổi người gác cổng

Người không có quyền không thể được phép:

- Sửa rule hoặc danh sách quyền áp dụng cho chính mình.
- Bỏ qua middleware bằng một route khác.
- Chèn metadata đặc quyền vào request và được tin ngay.
- Thay kết quả `deny` thành `allow` trên đường PDP → PEP.
- Tắt audit hoặc thay đổi cấu hình monitor không có dấu vết.

Không có nghĩa mọi cơ chế đều chống được một attacker đã kiểm soát toàn bộ kernel, hypervisor hoặc hệ thống quản trị đáng tin. **Giới hạn tin cậy** phải được ghi rõ: ai có thể thay code, policy, registry, khóa ký, cấu hình và môi trường chạy.

### 2.3. Small enough to verify: thu hẹp cơ chế tin cậy

Một reference monitor càng phức tạp càng khó chứng minh mọi đường gọi đúng. **Trusted computing base (TCB)** là tập thành phần mà tính đúng đắn và an toàn của cơ chế bảo mật phụ thuộc vào; trong kiến trúc ứng dụng, có thể gồm nguồn danh tính, policy engine, PEP, nguồn thuộc tính, cấu hình hạ tầng và kiểm soát truy cập storage.

“Nhỏ” không chỉ là số dòng code. Cần giảm:

1. Số điểm được phép ra quyết định đặc quyền.
2. Số cách caller có thể cung cấp dữ liệu ảnh hưởng tới quyết định.
3. Số ngoại lệ và quyền quản trị bỏ qua luồng chính.
4. Số giao diện cần tin cậy và quyền thực thi ở mỗi giao diện.
5. Các phụ thuộc phức tạp không cần thiết trong đường cấp quyền.

Một policy engine tập trung với API hẹp thường dễ review hơn logic `if (role === "admin")` rải khắp codebase, nhưng **không tự bảo đảm an toàn** nếu tồn tại một service có thể chạm database mà không cần engine.

## 3. Thành phần kiến trúc: ai quyết định và ai thực thi?

Trong hệ thống phân quyền, thường gặp các vai trò sau:

| Vai trò | Chức năng | Ví dụ |
| --- | --- | --- |
| **Subject** | Thực thể khởi tạo hành động | Người dùng, service account, workload, job |
| **Object / Resource** | Tài sản cần bảo vệ | Invoice, bucket, bản ghi khách hàng, lệnh thanh toán |
| **Action** | Thao tác được yêu cầu | `read`, `update`, `export`, `approve` |
| **PEP** — Policy Enforcement Point | Chặn hoặc thực thi hành động theo quyết định | Middleware, API handler, database RLS, storage gateway |
| **PDP** — Policy Decision Point | Đánh giá chính sách và trả quyết định | AuthZ service, local evaluator |
| **PIP** — Policy Information Point | Cung cấp thuộc tính cần kiểm tra | Identity store, tenant registry, resource store |
| **PAP** — Policy Administration Point | Quản lý và phê duyệt policy | Kho policy, UI quản trị có kiểm soát |

Luồng đơn giản:

~~~text
      [Subject / request]
               |
               v
      [PEP: entry point]
          |          |
          | asks     | blocked until decision
          v          |
      [PDP / policy] |
          |          |
       [PIP]         |
          |          |
          +----> ALLOW / DENY
                     |
          +----------+-----------+
          |                      |
         DENY                   ALLOW
          |                      |
      Safe response       [Protected operation]
~~~

**PDP không thay thế PEP.** PDP chỉ trả một quyết định. Nếu ứng dụng bỏ qua kết quả `deny`, hoặc tài nguyên có đường truy cập khác, hệ thống vẫn không có complete mediation. Ngược lại, PEP làm tốt việc chặn nhưng sử dụng thuộc tính quyền do client tự khai cũng không đáng tin.

### 3.1. Xác thực và phân quyền khác nhau

Xác thực trả lời **“đây là ai?”**; phân quyền trả lời **“chủ thể này có thể làm gì với tài nguyên cụ thể trong ngữ cảnh hiện tại?”**

Ví dụ, token chứng minh một người là user-125 không chứng minh user-125 được đọc invoice-952. Để cho phép, hệ thống có thể cần kiểm tra cả:

- Tenant của subject từ danh tính đã xác thực.
- Tenant và chủ sở hữu của invoice từ nguồn dữ liệu đáng tin.
- Quyền `invoice:read` hiện hành.
- Trạng thái invoice, các điều kiện bảo mật bổ sung và thời hạn phiên.
- Policy được phép sử dụng trong môi trường này.

Một phản hồi **HTTP 200** hoặc một JWT được ký hợp lệ không phải bằng chứng rằng toàn bộ các điều kiện đó đã được kiểm tra.

### 3.2. Đặt PEP tại đúng điểm có thể ngăn tác động

Một điểm thực thi tốt phải nằm **trước** khi tài nguyên bị đọc/ghi, và không có đường thay thế dễ dàng bỏ qua nó.

Ví dụ:

~~~text
                  Public internet
                         |
                    API Gateway
                         |  kiểm tra xác thực, bảo vệ biên
                         v
                  Invoice Service
                         |  PEP nghiệp vụ: tenant + action + resource
                         v
                 Database / Object Store
                         ^  quyền storage / row-level policy
                         |
                 Background Worker
                   PEP độc lập trước thao tác
~~~

Gateway có thể là lớp bảo vệ đầu tiên, nhưng thường **không đủ thông tin đối tượng** để quyết định quyền đọc một invoice cụ thể. Kiểm soát tại service/nguồn dữ liệu giúp phòng vệ chiều sâu; worker cần thực thi cùng bất biến vì có thể không đi qua gateway.

## 4. Xác định ranh giới tin cậy và đường đi vòng

Một cách thực tế để review reference monitor là lập **đồ thị đường truy cập tới tài nguyên**, thay vì chỉ đếm endpoint được bảo vệ.

~~~text
 [User] --HTTP--> [Gateway] ---> [Invoice API] ---> [Database]
                                       |
                                       +-------> [Object Storage]
                                       |
                                       +--event--> [Queue] ---> [Worker]
                                                          \       |
                                                           \      v
                                                            [Database]

 [Support Admin] --------------------------------------------^
 [Batch Job] ------------------------------------------------^
 [Internal Service] -----------------------------------------^
~~~

Với mỗi cạnh, cần trả lời:

1. Ai kiểm soát nguồn request hoặc payload?
2. Mức định danh/xác thực nào đã được chứng minh?
3. Thành phần tiếp theo có tin vào metadata từ phía trước không?
4. Ai thực sự có quyền truy cập database, bucket, queue hoặc khóa giải mã?
5. Quyền được đánh giá **tại đâu và trước hành động nào**?
6. Nếu lớp bảo vệ đầu không hoạt động, lớp nào còn ngăn truy cập?
7. Có đường quản trị, debug, backup, import/export hoặc emergency đi vòng không?

### 4.1. Những lối đi vòng thường bị bỏ sót

| Đường đi vòng | Vì sao nguy hiểm | Hướng kiểm soát |
| --- | --- | --- |
| Endpoint tải file riêng | Kiểm tra invoice ở API nhưng không kiểm tra tệp đính kèm | PEP kiểm tra quan hệ file–invoice–tenant trước khi cấp quyền tải |
| Direct object URL quá rộng | URL bị chia sẻ hoặc có thời hạn quá dài | URL quyền hẹp, thời hạn ngắn; cấp URL sau authz, kiểm soát object key |
| Worker xử lý queue | Không đi qua middleware HTTP | Worker xác thực nguồn message và kiểm tra quyền tại thời điểm thực thi |
| Admin/support tool | Có đường truy cập database trực tiếp | Quyền tối thiểu, truy cập quản trị riêng, audit và approval |
| Search index/analytics | Bản sao dữ liệu có chính sách khác database chính | Kiểm tra tenant và scope ngay tại đường đọc bản sao |
| Feature flag hoặc debug route | Bật đường xử lý phụ không có authz | Review route mới, kiểm thử và khóa quyền bật cờ |
| Internal service mTLS | Danh tính workload bị nhầm với quyền trên dữ liệu người dùng | Kết hợp workload authn với kiểm tra mục đích, subject và resource |
| Background scheduled job | Không có user trực tiếp | Service principal có scope riêng; chính sách ủy quyền cho job rõ ràng |

Một thiết kế đạt complete mediation khi **mọi đường trong phạm vi mô hình đe dọa** đều đi qua PEP phù hợp hoặc một kiểm soát tương đương có khả năng ngăn tác động. Phải xét cả nơi lưu giữ **bản sao** và đường phục hồi dữ liệu.

### 4.2. Trust boundary không biến mất bên trong mạng nội bộ

Không nên mặc định “đã qua gateway nên service nội bộ được tin tuyệt đối”. Request nội bộ có thể bị giả mạo từ workload bị chiếm quyền, job cấu hình sai hoặc ứng dụng giữ credential quá rộng.

Giữa hai dịch vụ, cần ít nhất:

- Danh tính workload được xác minh qua kênh phù hợp.
- Quyền **service-to-service** cho lời gọi cụ thể.
- Kiểm tra đối tượng và tenant ở tầng nghiệp vụ.
- Không tin các header `x-user-id`, `x-tenant-id` do client có thể đưa vào, trừ khi đã được một thành phần đáng tin tạo/đóng dấu và kiểm chứng.
- Kiểm soát đường gọi ngược, retry, replay và dịch vụ thay mặt người dùng.

**Network segmentation và mTLS giúp bảo vệ đường truyền, nhưng không tự quyết được quyền hành động với một tài nguyên cụ thể.**

## 5. Thiết kế hợp đồng quyết định phân quyền

Một hợp đồng policy tốt phải rõ các **đầu vào tin cậy**, **các trường bắt buộc**, **kết quả** và **ngữ nghĩa lỗi**. Có thể biểu diễn:

~~~text
Authorize(
    principal,       // subject đã được xác thực
    action,          // thao tác nghiệp vụ chuẩn hóa
    resource,        // tài nguyên và thuộc tính từ nguồn đáng tin
    context,         // tenant, thời điểm, assurance, môi trường
    policy_version   // artifact được quản trị
) -> ALLOW | DENY | ERROR
~~~

Trong thực thi, `ERROR` **không phải allow**. PEP phải ánh xạ lỗi sang xử lý bảo vệ hệ thống: từ chối hoặc tạm hoãn hành động nhạy cảm theo chính sách, ghi lý do đủ để điều tra và không tiết lộ quá nhiều chi tiết nội bộ cho caller.

### 5.1. Quy tắc ưu tiên bất biến

Ví dụ policy đọc hóa đơn:

~~~text
ALLOW invoice.read WHEN:
    principal.authenticated
    AND principal.tenant_id == invoice.tenant_id
    AND hasPermission(principal, "invoice:read")
    AND invoice.state == "active"
    AND policy_is_valid

DENY otherwise
~~~

Các điều kiện trên chỉ minh họa một chính sách cụ thể; thực tế có thể có quyền hỗ trợ đặc biệt hoặc trạng thái khác. Bất kỳ exception nào cũng phải có **phạm vi, căn cứ, owner, thời hạn và audit**. Không tự thêm nhánh `OR isAdmin` bỏ qua tenant mà không mô hình hóa đặc quyền đó.

### 5.2. RBAC, ABAC và ReBAC là cách biểu đạt, không tự tạo PEP

| Mô hình | Dựa vào | Ví dụ |
| --- | --- | --- |
| **RBAC** | Vai trò hoặc nhóm quyền | `finance_readonly` được đọc dữ liệu thuộc phạm vi cho phép |
| **ABAC** | Thuộc tính subject/resource/context | Chỉ đọc nếu `subject.tenant_id == resource.tenant_id` |
| **ReBAC** | Quan hệ giữa các thực thể | User thuộc nhóm có quyền đối với document trong project |
| **Capabilities** | Quyền được thể hiện bằng token/handle có phạm vi | URL tải một đối tượng, giới hạn thao tác và thời hạn |

Cả bốn có thể kết hợp. Nhưng bất kể cách biểu đạt nào, vẫn phải chứng minh **mọi nơi thực hiện hành động** đều kiểm tra quyền theo ngữ nghĩa đó, và các input phục vụ đánh giá không bị giả mạo.

### 5.3. Default deny và công khai có chủ đích

Mặc định an toàn không có nghĩa mọi tài nguyên đều cần tài khoản. Một endpoint public có thể được phép truy cập **theo policy công khai tường minh**. Điều không an toàn là cho phép chỉ vì không tìm thấy rule, thiếu thuộc tính hoặc policy engine lỗi.

Ví dụ:

~~~text
resource.type == "public-article"
AND resource.published == true
AND action == "read"
    -> ALLOW by explicit public policy

unknown_action OR missing_required_context OR evaluator_error
    -> DENY / restricted failure
~~~

Thiết kế này tránh nhầm “không có điều kiện deny” với “có căn cứ allow”.

## 6. Complete mediation trong các thao tác thực tế

Một lỗi phổ biến là chỉ kiểm tra quyền tại bước mở màn hình, rồi coi mọi request tiếp theo đều hợp lệ. Trong hệ thống nhiều endpoint, **quyền phải gắn với hành động và tài nguyên thật**.

### 6.1. Object-level authorization và BOLA/IDOR

Giả sử endpoint:

~~~text
GET /api/invoices/{invoiceId}
~~~

Nếu hệ thống chỉ kiểm tra người dùng đã đăng nhập mà không kiểm tra **invoiceId đó thuộc phạm vi được phép**, attacker có thể thay ID để đọc hóa đơn khác. Đây là dạng lỗi **Broken Object Level Authorization (BOLA)**; ID khó đoán hoặc UUID không thay thế kiểm tra quyền.

Kiểm tra nên bao gồm:

1. Subject đã được xác thực, và tenant được lấy từ ngữ cảnh tin cậy.
2. Resource được truy xuất có ràng buộc tenant/scope phù hợp.
3. Action cụ thể được ủy quyền.
4. Quyết định được thực thi **trước** khi trả hoặc sửa dữ liệu.
5. Đường list/search/export cũng bị ràng buộc cùng phạm vi, không chỉ endpoint đọc một ID.

### 6.2. List, search và aggregate cũng là truy cập tài nguyên

Một API danh sách có thể làm lộ dữ liệu ngay cả khi endpoint đọc chi tiết kiểm tra quyền:

~~~sql
-- Không nên: trả tất cả hóa đơn khi chỉ lọc theo ngày.
SELECT id, amount, tenant_id
FROM invoices
WHERE created_at >= :from_date;
~~~

Nếu người dùng chỉ được xem tenant hiện hành, truy vấn phải giới hạn phạm vi đối tượng, kèm các điều kiện chính sách cần thiết:

~~~sql
-- Minh họa: tenant_id phải đến từ principal tin cậy,
-- không nhận nguyên từ query string do client điều khiển.
SELECT id, amount
FROM invoices
WHERE tenant_id = :trusted_tenant_id
  AND created_at >= :from_date;
~~~

Đối với xuất dữ liệu, tìm kiếm, thống kê và tổng hợp, cần kiểm tra cả **phạm vi tập kết quả**. Truy vấn tổng hợp có thể tiết lộ thông tin về tenant khác ngay cả khi không trả từng record. Nếu có RLS (row-level security) ở database, phải xác minh session context, connection pool, vai trò database, stored procedure và quyền bypass của tài khoản ứng dụng.

### 6.3. Read, write, delete và export là các quyền khác nhau

Một hành động có thể yêu cầu nhiều kiểm tra:

| Action | Kiểm tra tối thiểu thường gặp | Rủi ro bị bỏ sót |
| --- | --- | --- |
| `invoice.read` | Đúng tenant, có quyền đọc, tài nguyên hợp lệ | Trả dữ liệu nhạy cảm cho người chỉ có quyền xem danh sách |
| `invoice.update` | Quyền sửa, trạng thái cho phép, tập trường được thay | Mass assignment, sửa owner/tenant |
| `invoice.delete` | Quyền xóa riêng, chính sách retention, quan hệ dữ liệu | Xóa qua endpoint phụ hoặc job |
| `invoice.export` | Quyền xuất dữ liệu, giới hạn khối lượng, mục đích | Chỉ kiểm tra quyền read rồi xuất dữ liệu hàng loạt |
| `invoice.approve` | Quyền duyệt và quy tắc phân tách trách nhiệm | Người tạo tự duyệt do thiếu điều kiện |
| `attachment.download` | Quyền với parent invoice và object key | Object storage bị truy cập qua URL đi vòng |

Không nên suy rằng quyền `read` luôn bao hàm `export` hoặc `approve`. Đó là quyết định policy của nghiệp vụ, phải được thiết kế và test rõ.

### 6.4. Phòng ngừa TOCTOU

**Time-of-check to time-of-use (TOCTOU)** xuất hiện khi trạng thái thay đổi giữa lúc kiểm tra quyền và lúc thực hiện hành động.

Ví dụ:

~~~text
T1: kiểm tra hóa đơn thuộc tenant A -> ALLOW
T2: hóa đơn được chuyển sang tenant B hoặc quyền bị thu hồi
T3: tiến hành cập nhật hóa đơn với ID cũ -> tác động sai phạm vi
~~~

Cách xử lý tùy hệ thống:

- Gắn điều kiện thuộc tính/tài nguyên vào **cùng thao tác update** tại database.
- Dùng transaction và cách ly phù hợp khi phải đọc nhiều hàng liên quan.
- Kiểm tra version/ETag hoặc optimistic concurrency control.
- Giới hạn thời hạn quyết định; kiểm tra lại gần thời điểm sử dụng cho tác vụ kéo dài.
- Với thu hồi quyền nhạy cảm, kiểm tra độ mới của entitlement/policy theo yêu cầu đã xác định.

Một quyết định allow tại T1 **không phải giấy phép vĩnh viễn** để thực hiện mọi hành động tại T3.

## 7. Tamper resistance và ranh giới của TCB

Để reference monitor thực sự là một điểm kiểm soát, chủ thể không thể sửa hoặc vô hiệu nó thông qua quyền thông thường.

### 7.1. Ai được thay policy hoặc code enforcement?

| Tài sản cần bảo vệ | Quyền quản trị tối thiểu | Bằng chứng nên có |
| --- | --- | --- |
| Policy source | Người được chỉ định đề xuất và reviewer | PR/diff, approval, tests |
| Policy artifact | Pipeline phát hành có danh tính, artifact bất biến | Digest, provenance, chữ ký/chứng thực |
| Runtime assignment | Release controller theo môi trường | Release log, epoch, trạng thái node |
| PEP code/config | Quy trình thay đổi ứng dụng/hạ tầng | Build/release ID, test và audit |
| PDP–PEP channel | Workload được xác thực, kênh tin cậy | Danh tính service, hạn quyền, bảo vệ truyền |
| PIP / attribute source | Chủ sở hữu danh tính, resource hoặc quyền | Nguồn dữ liệu, version, kiểm tra tính toàn vẹn |
| Audit policy | Vai trò vận hành riêng và giới hạn xóa/sửa | Retention, logging access, cảnh báo mất dữ liệu |

Một policy artifact có chữ ký hợp lệ vẫn có thể **đã bị thu hồi**. Cần kiểm tra cả nguồn gốc, hiệu lực hiện hành, scope của phiên bản và chống rollback trái phép.

### 7.2. Bảo vệ môi trường thực thi

Các biện pháp phòng vệ chiều sâu có thể gồm:

- Chạy PEP/PDP dưới danh tính workload và quyền hệ điều hành tối thiểu.
- Không để tiến trình ứng dụng có quyền sửa policy registry hoặc thay khóa ký.
- Hạn chế network egress của evaluator, nhất là khi policy có thể gọi dịch vụ ngoài.
- Xác thực lẫn nhau giữa service và policy decision API khi cần.
- Kiểm soát đường bypass của admin, emergency, migration, scheduled job và hệ thống giám sát.
- Bảo vệ cấu hình runtime, image/container, secret và đường deploy theo chính sách vận hành.
- Phát hiện việc tắt enforcement, sửa rule không qua review hoặc giảm phạm vi audit.

**Lớp bảo vệ hạ tầng không cứu được logic sai.** Nếu policy được đặt sai, ví dụ cho phép quyền admin vượt mọi tenant không điều kiện, monitor có thể thực thi chính xác một quyết định vốn đã không an toàn. Do đó phải kiểm thử cả **ngữ nghĩa policy**.

### 7.3. Kiểm soát đặc quyền vận hành

Đường support/admin có thể thực sự cần quyền rộng để sửa sự cố. Nhưng quyền đó nên:

1. Gắn với danh tính nhân viên/workload cụ thể.
2. Có mục đích, ticket hoặc nguyên nhân đã được ghi nhận.
3. Giới hạn tenant, tài nguyên, action, thời gian và địa điểm khi phù hợp.
4. Có phê duyệt và audit cho thao tác nhạy cảm.
5. Có cơ chế vô hiệu hóa và cảnh báo khi quyền không còn cần thiết.

Không nên mã hóa quy tắc `if (user.isAdmin) return true` ở nhiều nơi. Đây là kiểu **bypass ngầm** làm TCB phình to và khó kiểm chứng.

## 8. Economy of mechanism: làm đường phân quyền dễ kiểm thử

Một thiết kế tốt giảm số logic bảo mật trùng lặp mà **không tạo single point of bypass**.

### 8.1. Tách policy khỏi nghiệp vụ, nhưng giữ enforcement gần tài nguyên

~~~text
[Order API] ---authorize---> [Policy module/PDP]
    |                               ^
    v                               |
[Order DB]                    [Trusted attributes]

[Export Worker] ---authorize---> [Policy module/PDP]
    |
    v
[Object Storage]
~~~

Policy module có thể cung cấp quyết định thống nhất. Mỗi service vẫn phải:

- Gọi đúng action/resource.
- Kiểm tra input thuộc ngữ cảnh tin cậy.
- Không chạy thao tác nếu bị deny hoặc evaluator lỗi.
- Ngăn bypass qua đường dữ liệu khác.
- Cấu hình timeout, cache và revocation theo mức rủi ro.

Đường phân quyền **đơn giản về hợp đồng** nhưng có thể phân tán về enforcement. Cần tránh thiết kế phụ thuộc mạng quá mức khiến mọi thao tác tê liệt vì lỗi trung tâm, đồng thời không chuyển sự cố thành allow.

### 8.2. Một API phân quyền tường minh

Ví dụ interface TypeScript:

~~~typescript
type Action =
  | "invoice.read"
  | "invoice.update"
  | "invoice.export"
  | "attachment.download";

type Principal = {
  subjectRef: string;
  tenantRef: string;
  authenticated: boolean;
};

type ResourceContext = {
  resourceRef: string;
  tenantRef: string;
  kind: "invoice" | "attachment";
  state: string;
};

type AuthorizationRequest = {
  principal: Principal;
  action: Action;
  resource: ResourceContext;
  policyDigest: string;
};

type AuthorizationDecision =
  | { effect: "allow"; reasonCode: string; decisionId: string }
  | { effect: "deny"; reasonCode: string; decisionId: string };

interface AuthorizationService {
  authorize(
    request: AuthorizationRequest
  ): Promise<AuthorizationDecision>;
}
~~~

Interface này chỉ là một **hợp đồng minh họa**. Với hệ thống thực, nguồn `principal`, `resource`, `policyDigest` phải được lấy qua thành phần tin cậy; không nhận trực tiếp từ body do client cung cấp. Việc thiết kế error và timeout riêng cũng cần ràng buộc: PEP không biến exception thành allow.

### 8.3. Hạn chế policy drift

Khi nhiều service tự viết các điều kiện gần giống nhau, có thể xuất hiện:

~~~text
Service A: allow nếu same_tenant AND has_read
Service B: allow nếu same_tenant OR  has_read
Service C: allow nếu has_read; không kiểm tra tenant
~~~

Các đường trên không tương đương. Có thể giảm drift bằng thư viện kiểm soát quyền được duy trì tập trung, policy engine có artifact bất biến, contract tests, schema chung và audit version, nhưng vẫn phải kiểm tra **đúng vị trí gọi**. Tái sử dụng code không bảo đảm mọi route đều sử dụng nó.

## 9. Ví dụ thực thi: bảo vệ API đọc hóa đơn

Giả sử có dịch vụ Node/TypeScript. Cần bảo vệ endpoint đọc hóa đơn theo tenant, hành động và trạng thái. Pseudocode sau tập trung vào **luồng quyết định và ranh giới tin cậy**, không phải implementation framework hoàn chỉnh.

### 9.1. Anti-pattern: kiểm tra danh tính nhưng bỏ qua object

~~~typescript
// Không an toàn: đăng nhập không suy ra quyền xem mọi hóa đơn.
async function getInvoiceUnsafe(req: Request) {
  await requireAuthenticated(req);
  return invoices.findById(req.params.invoiceId);
}
~~~

Attacker chỉ cần thay `invoiceId` để thử đọc hóa đơn ngoài phạm vi. Cũng không nên coi việc ID dùng UUID hoặc có đường dẫn dài là biện pháp phân quyền.

### 9.2. Luồng có PEP tại service

~~~typescript
type AuthenticatedPrincipal = {
  subjectRef: string;
  tenantRef: string;
};

async function getInvoice(
  req: Request
): Promise<InvoiceResponse> {
  // 1. Không tin các claim chưa qua bước xác thực của server.
  const principal: AuthenticatedPrincipal =
    await trustedAuthenticationMiddleware.getPrincipal(req);

  const invoiceId = parseInvoiceId(req.params.invoiceId);

  // 2. Ràng buộc tenant ngay tại truy vấn; không dùng tenant từ URL/header.
  const invoice = await invoices.findByIdWithinTenant({
    invoiceId,
    tenantRef: principal.tenantRef
  });

  if (!invoice) {
    // Có thể tránh làm lộ sự tồn tại của invoice tenant khác.
    throw notFound();
  }

  // 3. Chính sách kiểm tra action và thuộc tính tài nguyên.
  const decision = await authorizationService.authorize({
    principal: {
      subjectRef: principal.subjectRef,
      tenantRef: principal.tenantRef,
      authenticated: true
    },
    action: "invoice.read",
    resource: {
      resourceRef: invoice.id,
      tenantRef: invoice.tenantRef,
      kind: "invoice",
      state: invoice.state
    },
    policyDigest: await trustedReleaseController.activeDigest()
  });

  // 4. Chỉ allow tường minh mới được đi tiếp.
  if (decision.effect !== "allow") {
    throw forbidden();
  }

  // 5. Trả DTO được cho phép, không serialize toàn bộ entity.
  return {
    invoiceId: invoice.id,
    total: invoice.total,
    state: invoice.state
  };
}
~~~

Ví dụ giả định đã có các thành phần `trustedAuthenticationMiddleware`, `invoices`, `authorizationService` và `trustedReleaseController`. Cần xử lý riêng lỗi truy cập PDP, timeout, đo lường và logging trong handler thực tế. **Không được dùng mã ví dụ như bản triển khai production hoàn chỉnh.**

Đây là một dạng **phòng vệ theo lớp**: truy vấn tenant-scoped hạn chế đối tượng, policy kiểm tra quyền thao tác, DTO giới hạn dữ liệu trả. Nó vẫn chưa giải quyết mọi trường hợp TOCTOU nếu tài nguyên/role đổi sau truy vấn; cần lựa chọn transaction, versioning hoặc kiểm tra lại theo đặc tính thao tác.

### 9.3. Gắn điều kiện vào thao tác ghi

Với update, không chỉ đọc record rồi kiểm tra quyền một lần. Một ví dụ SQL có điều kiện:

~~~sql
-- Minh họa cú pháp PostgreSQL; kiểm tra quyền thao tác
-- và thuộc tính tin cậy phải được thiết kế riêng.
UPDATE invoices
SET memo = :validated_memo
WHERE id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND state = 'draft'
RETURNING id, tenant_id, state;
~~~

Nếu không có hàng được cập nhật, hệ thống phải phân biệt xử lý lỗi theo contract mà không làm lộ tài nguyên ngoài tenant. Điều kiện tenant/state trong câu lệnh giảm rủi ro **race và cross-tenant update**, nhưng **không thay thế** kiểm tra role/scope và các bất biến khác. Nếu policy có nhiều điều kiện liên quan kho dữ liệu khác, cần thiết kế transaction hoặc cơ chế nhất quán phù hợp.

### 9.4. Database row-level security như lớp bổ sung

Một số database có khả năng áp quy tắc theo hàng để ngăn application role đọc sai tenant. Đây có thể là **PEP phòng vệ chiều sâu**, song cần hiểu giới hạn:

- Session/tenant context phải được đặt từ principal đáng tin, không dùng dữ liệu do caller tự ý chọn.
- Connection pool phải reset context, tránh rò tenant qua connection tái sử dụng.
- Tài khoản ứng dụng không được có quyền bypass chính sách RLS ngoài mục đích đã phê duyệt.
- Cần test view, stored procedure, bulk operation, replica và đường quản trị riêng.
- Không giả định RLS tự hiểu action nghiệp vụ như “chỉ export khi có phê duyệt”.

Sự tồn tại của RLS không làm API khỏi cần kiểm soát dữ liệu trả, giới hạn hành động hoặc bảo vệ cache và object storage.

## 10. Cache quyết định, vòng đời quyền và tính nhất quán

Nếu mọi request phải gọi PDP từ xa, độ trễ và khả năng chịu lỗi của hệ thống có thể bị ảnh hưởng. Nhiều kiến trúc dùng **cache kết quả**, **policy bundle cục bộ** hoặc token quyền có thời hạn. Đây không phải hành vi sai mặc định, nhưng phải xác định rõ giới hạn **freshness** của dữ liệu và ý nghĩa của việc thu hồi quyền.

### 10.1. Cache nào có thể làm sai quyết định?

| Cache | Nội dung | Lỗi có thể xảy ra |
| --- | --- | --- |
| Identity/session cache | Trạng thái phiên, danh tính | Token/phiên đã bị khóa vẫn được chấp nhận |
| Entitlement cache | Role, scope, nhóm của subject | Quyền vừa bị thu hồi còn hiệu lực |
| Resource cache | Tenant, owner, trạng thái tài nguyên | Chủ thể được allow theo chủ sở hữu cũ |
| Policy cache | Rule hoặc bundle | Node chạy bản policy chứa lỗ hổng đã sửa |
| Decision cache | Kết quả `allow`/`deny` | Tái dùng quyết định cho action/resource/context khác |

**TTL không tự tạo khả năng thu hồi tức thì.** Nếu một quyền được thu hồi lúc 10:00 nhưng cache còn hiệu lực tới 10:10, reference monitor phải biết cơ chế nào bảo đảm không tiếp tục `allow` sau mốc hiệu lực đã được hứa.

### 10.2. Điều kiện cache một quyết định

Một cache key thường phải bao gồm những đầu vào quyết định thực sự phụ thuộc, ví dụ:

~~~text
trusted_subject_ref
+ resource_ref
+ action
+ tenant_ref
+ policy_digest / epoch
+ entitlement_revision
+ relevant_resource_revision
+ context fields used by policy
~~~

Đây là một **sơ đồ**, không phải cấu trúc key khuyến nghị cho mọi trường hợp. Nếu policy phụ thuộc thời gian, assurance, vùng truy cập, trạng thái đăng nhập bổ sung hoặc trạng thái tài nguyên, cần bảo đảm cache không vượt phạm vi đó. Tránh đưa token, email và thông tin nhạy cảm thô vào cache key/metric label.

Với hành động có hậu quả lớn như xuất dữ liệu nhạy cảm, phê duyệt thanh toán hoặc thu hồi quyền khẩn cấp, có thể cần:

1. Kiểm tra trực tuyến từ nguồn quyền có bảo đảm nhất quán phù hợp.
2. Epoch/revocation version hoặc cơ chế invalidation có hiệu lực trong phạm vi đã xác định.
3. Giới hạn thời hạn quyết định và xác minh lại sát điểm thực thi.
4. Deny hoặc chế độ hạn chế khi không thể xác minh độ mới cần thiết.

Không nên giả định một JWT hợp lệ về chữ ký và chưa hết hạn vẫn đại diện cho quyền hiện hành khi role có thể bị thu hồi độc lập.

### 10.3. Phân biệt cache policy và cache quyết định

Một runtime có thể tải **policy artifact bất biến** và đánh giá mọi request tại chỗ. Điều này vẫn có thể thực hiện complete mediation nếu:

- Policy được xác minh, còn được phép dùng và đúng scope.
- Mỗi truy cập thực sự đi qua evaluator.
- Đầu vào về subject/resource có độ tin cậy và độ mới phù hợp.
- Bản bị thu hồi hoặc hết hiệu lực không được tiếp tục dùng cho hành động nhạy cảm.

Ngược lại, cache sẵn kết quả `allow` cho một user trong nhiều giờ thường làm khó kiểm tra những thay đổi ở action, resource, quyền hoặc ngữ cảnh. Hai loại cache cần chính sách quản lý khác nhau.

## 11. Reference monitor trong hệ phân tán và xử lý bất đồng bộ

Một kiến trúc nhiều service không nhất thiết có **một điểm phân quyền duy nhất**. Có thể có nhiều PEP, nhưng mỗi PEP phải được ràng buộc bởi cùng các bất biến, nguồn chính sách và phạm vi quyền đã được duyệt.

### 11.1. API gateway không thể bảo vệ mọi điểm

~~~text
Internet -> Gateway PEP -> Order API PEP -> Order DB
                                     |
                                     +-- event --> Queue
                                                      |
                                                   Worker PEP
                                                      |
                                                   Export Store

Internal Admin -----------------------> Admin PEP ----+
~~~

Gateway có thể xác thực token, giới hạn tốc độ và chặn traffic bất thường. Nhưng nếu worker có quyền ghi export store, worker cũng là **một điểm thực thi**. Trạng thái “đã kiểm tra tại gateway” không được xem như quyền vĩnh viễn cho mọi thao tác sau đó.

### 11.2. Quyền tại enqueue khác quyền lúc execute

Ví dụ:

~~~text
09:00 User có quyền invoice.export; yêu cầu được đưa vào queue.
09:01 Admin thu hồi quyền invoice.export.
09:05 Worker lấy message và chuẩn bị xuất dữ liệu.
~~~

Nếu worker chỉ kiểm tra `message.authorized = true` do API đặt lúc 09:00, quyền đã hết hiệu lực vẫn có thể được sử dụng. Thiết kế nên:

- Xác thực nguồn message và kiểm tra tính toàn vẹn của payload.
- Ràng buộc action, tenant, subject/job principal và resource với nguồn tin cậy.
- Đánh giá **quyền cần thiết tại lúc thực thi**, theo hợp đồng revocation.
- Không cho phép message tự chọn policy cũ hoặc tự khai `isAdmin`.
- Xử lý retry/replay theo chính sách hiện hành và idempotency.
- Giới hạn TTL của ủy quyền theo công việc, phạm vi tài nguyên và lượng dữ liệu được phép xuất.

Một số công việc hệ thống hoạt động dưới **service identity** thay vì người dùng gốc. Khi đó chính sách phải ghi rõ ai được phép tạo job, service được giao những quyền nào và quyền người dùng có cần còn hiệu lực khi job chạy không. Đừng ngầm đổi từ quyền user sang quyền service rộng vô hạn.

### 11.3. Object storage và capability URL

Một pre-signed URL có thể là **capability**: ai sở hữu URL trong thời hạn hiệu lực có thể truy cập tài nguyên theo quyền mà URL mang. Điều này có thể phù hợp nhưng cần:

- Kiểm tra quyền **trước khi phát URL**.
- Gắn URL với đúng object, phương thức, điều kiện và TTL ngắn phù hợp.
- Hạn chế lộ URL qua log, referrer, analytics, chat hoặc browser history khi có thể.
- Không dùng URL để bỏ qua yêu cầu thu hồi tức thời mà hệ thống đã cam kết.
- Có phương án vô hiệu object/credential/capability khi rủi ro yêu cầu.

Một URL khó đoán **không tương đương** với việc đã xác minh tenant hoặc owner. Nếu phạm vi capability quá rộng, reference monitor ở API không thể bảo vệ được quyền đã trao sau khi URL phát hành.

### 11.4. Database và các bản sao

Khi dữ liệu được nhân bản sang search index, cache, warehouse hoặc vùng dự phòng, cần xem chúng là **đường đọc độc lập** nếu có API hoặc người dùng có thể truy cập. Phải kiểm tra xem bản sao có cùng phân tách tenant, quyền truy cập và retention hay không.

Một rủi ro khác là **service account dùng chung quyền database quá rộng**. Nếu các service đều có thể đọc tất cả dữ liệu, lớp object-level authorization tại service trở thành điểm lỗi đơn; nên giảm quyền kết nối, phân vùng schema, áp RLS hoặc cơ chế tương đương khi phù hợp.

## 12. Xử lý lỗi theo hướng bảo vệ hệ thống

Một reference monitor phải có **ngữ nghĩa lỗi** rõ ràng. Phân biệt:

| Trạng thái | Ý nghĩa | Xử lý phù hợp cho hành động nhạy cảm |
| --- | --- | --- |
| `ALLOW` | Đủ điều kiện cấp quyền đã xác minh | Thực thi trong scope đã duyệt |
| `DENY` | Điều kiện cấp quyền không đạt | Không thực hiện, phản hồi an toàn |
| `INDETERMINATE` | Không thể đánh giá do lỗi/thiếu dữ liệu | Không chuyển thành allow; từ chối hoặc tạm hoãn |
| `NOT_APPLICABLE` | Rule không áp dụng cho yêu cầu | Chỉ allow nếu một policy khác tường minh và hợp lệ cho phép |
| `STALE_POLICY` | Policy hoặc quyền không đáp ứng độ mới | Chặn/hạn chế theo hợp đồng nhất quán |
| `UNTRUSTED_INPUT` | Không xác minh được principal/resource | Từ chối trước thao tác |

Tên trạng thái là ví dụ kiến trúc; sản phẩm thực có thể dùng tên khác. Điểm quan trọng là **không dùng giá trị lỗi, timeout, cache miss hoặc “không tìm thấy policy” làm điều kiện cho phép**.

### 12.1. Phân loại sự cố để không tắt nhầm dịch vụ

Fail closed nghĩa là **không cho phép hành động cần quyền khi không có bằng chứng đủ tin cậy**. Một hệ thống vẫn có thể trả dữ liệu công khai hoặc trang thông báo trạng thái qua đường có policy public tường minh, thay vì tắt mọi endpoint.

Ví dụ khi PDP mất kết nối:

- `GET /public/status`: có thể tiếp tục nếu không phụ thuộc quyền nhạy cảm và có rule public riêng.
- `POST /transfers`: không thực hiện nếu không xác minh được quyền chuyển tiền.
- `GET /invoices/{id}`: từ chối hoặc tạm hoãn khi không kiểm tra được tenant/quyền.
- `POST /exports`: không tạo một job có quyền tiềm ẩn rồi hy vọng worker kiểm tra sau nếu thiết kế chưa quy định rõ.

Tách **tác động tới availability** khỏi **sự vi phạm bí mật/toàn vẹn**. Cảnh báo cần nêu nguyên nhân, phạm vi và hành vi bảo vệ đang hoạt động.

### 12.2. Khi kiểm soát bảo mật trở thành điểm lỗi chung

PDP trung tâm có thể là dependency quan trọng. Để tăng độ sẵn sàng mà không bỏ bảo mật:

1. Cân nhắc evaluator cục bộ có policy được ký, có hạn và thuộc tính phù hợp.
2. Phân loại hành động được phép dùng cache/lease và hành động bắt buộc kiểm tra trực tuyến.
3. Áp timeout rõ, retry giới hạn, circuit breaker cho **phần vận hành**, nhưng không cho phép vì circuit breaker mở.
4. Thiết kế kênh điều phối/thu hồi policy độc lập khi cần.
5. Giám sát tình trạng evaluator, propagation, cache age và trạng thái deny do lỗi.

Trong phân vùng mạng, không thể vừa bảo đảm quyền luôn hiện hành ở mọi vùng vừa hứa mọi vùng luôn cấp phép offline nếu không có một cơ chế bảo vệ tương đương. Cần ghi rõ trade-off theo mức rủi ro.

## 13. Kiểm toán quyết định và quyền riêng tư

Nếu một thao tác bị nghi vấn, nhóm ứng cứu cần trả lời: **ai yêu cầu gì, đối với tài nguyên nào, policy nào cho phép/từ chối, ở điểm thực thi nào và bằng chứng quyết định là gì?**

### 13.1. Bản ghi quyết định tối thiểu

Ví dụ JSON minh họa:

~~~json
{
  "decision_id": "dec-2026-00142",
  "trace_id": "trace-example-52",
  "timestamp": "2026-12-03T09:42:10Z",
  "service": "invoice-api",
  "enforcement_point": "invoice-read-handler",
  "environment": "production",
  "boundary_id": "api-to-invoice-store",
  "action": "invoice.read",
  "resource_type": "invoice",
  "policy_id": "billing.invoice.read",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "effect": "deny",
  "reason_code": "CROSS_TENANT_ACCESS",
  "attribute_freshness": "verified"
}
~~~

Tất cả ID, timestamp và digest ở đây đều là giả định. Bản ghi không chứa token, cookie, request body hoặc hồ sơ nhạy cảm. Nếu cần đối chiếu subject/resource, dùng **tham chiếu và hệ thống chứng cứ có phân quyền**, với thời hạn lưu rõ ràng. Ngay cả ID tham chiếu cũng có thể liên kết với một cá nhân; không mặc nhiên coi chúng vô danh.

### 13.2. Đo sức khỏe của cơ chế

Một hệ thống nên theo dõi:

- Tỷ lệ allow/deny/error theo **action, service, environment, policy version** và scope vừa đủ.
- Số route/worker/entry point được gắn PEP so với danh sách các đường phải bảo vệ.
- Số lần policy đánh giá thất bại do input thiếu, schema không tương thích hoặc engine lỗi.
- Phiên bản policy và trạng thái revocation ở mỗi nhóm node.
- Sự kiện tắt rule, sửa enforcement, kích hoạt bypass hoặc quyền admin bất thường.
- Thời gian phát hiện và xử lý một đường đi vòng sau khi triển khai.
- Tỷ lệ quyết định có audit đủ `policy_digest`, `reason_code` và `decision_id`.

Không nên đưa `user_id`, email, token hoặc trace ID vào nhãn metric có cardinality cao. Những giá trị chi tiết thuộc hệ thống điều tra có RBAC và retention thích hợp.

### 13.3. Cảnh báo theo bất biến, không theo số lượng lỗi thô

Một yêu cầu bị từ chối đúng chính sách **không phải vi phạm phân quyền**. Ngược lại, chỉ một quyết định **allow trái bất biến** tại ranh giới nhạy cảm có thể cần ưu tiên cao. Thiết kế alert cần phân biệt:

- Nhiều yêu cầu bị deny đúng → có thể là tín hiệu dò quét hoặc tấn công, cần triage.
- Một yêu cầu được allow dù cross-tenant → nghi vấn sự cố nghiêm trọng.
- Không thấy log quyết định → có thể là sự cố audit hoặc một đường bypass đang hoạt động.
- PDP lỗi và PEP deny an toàn → rủi ro availability, đồng thời cần xác minh cơ chế bảo vệ còn hoạt động.
- Một route mới không gọi reference monitor → lỗi kiến trúc cần chặn trước release.

Severity tùy tác động, phạm vi và chính sách incident của tổ chức, không thể suy từ riêng HTTP status hoặc số lần alert.

## 14. Case study: cùng một hóa đơn, ba đường truy cập khác nhau

### 14.1. Bối cảnh

Một nền tảng SaaS cung cấp chức năng đọc và xuất hóa đơn, có các thành phần:

~~~text
 [Customer / Tenant A]
          |
      [API Gateway]
          |
     [Invoice API] --------------------> [Invoice Database]
          |
          +---- attachment URL -------> [Object Storage]
          |
          +---- export request -------> [Queue] -> [Export Worker]
                                                  |
                                                  v
                                            [Export Bucket]
~~~

Yêu cầu nghiệp vụ:

1. Người dùng chỉ đọc hóa đơn của tenant mình khi có quyền `invoice:read`.
2. Quyền `invoice:export` là quyền riêng, có thể thu hồi.
3. Chỉ người có quyền đối với hóa đơn mới được tải attachment của hóa đơn đó.
4. Support có quyền đặc biệt theo ticket được phê duyệt, không mặc định xem toàn bộ tenant.
5. Job export không được thực thi sau khi quyền xuất bị thu hồi, theo hợp đồng bảo mật của ví dụ.

### 14.2. Ba lỗi kiến trúc

| Điểm | Thiết kế ban đầu | Đường khai thác có thể có |
| --- | --- | --- |
| Invoice API | Kiểm tra `invoice:read` nhưng truy vấn record chỉ theo ID | Người dùng tenant A thử ID của tenant B |
| Attachment | Trả URL storage còn hạn nhiều giờ, không ràng buộc quyền với invoice | Người có URL xem tệp dù quyền đã đổi hoặc URL bị chia sẻ |
| Export Worker | Tin flag `authorized: true` trong message lúc enqueue | Quyền đã thu hồi nhưng job vẫn chạy theo quyết định cũ |

Một kiểm thử chỉ gọi API đọc hóa đơn với user hợp lệ có thể **không phát hiện** hai đường sau. Reference monitor phải được thiết kế trên **toàn đồ thị truy cập**, không chỉ ở một handler.

### 14.3. Kiến trúc sửa đổi

**Đường đọc hóa đơn:**

~~~text
Authenticated request
    -> trusted principal
    -> load invoice within allowed tenant scope
    -> authorize invoice.read on actual invoice
    -> safe response DTO
~~~

**Đường tải attachment:**

~~~text
Authenticated request
    -> resolve attachment -> parent invoice
    -> authorize attachment.download + invoice relationship
    -> issue narrow, short-lived capability
    -> storage enforces capability scope
~~~

**Đường export bất đồng bộ:**

~~~text
Authenticated request
    -> authorize creation of export job
    -> enqueue message with trusted references (not permanent allow)
    -> worker authenticates message source
    -> worker resolves current resource/entitlement state
    -> authorize invoice.export at execution
    -> write only authorized export data
    -> restrict access to exported artifact
~~~

### 14.4. Những bất biến phải giữ

| Bất biến | Cách kiểm chứng |
| --- | --- |
| Không đọc hóa đơn xuyên tenant | API và truy vấn tenant-scoped; test ID tài nguyên khác tenant |
| Không tải attachment không thuộc phạm vi | Test attachment có parent invoice ngoài tenant, kể cả với URL cũ |
| Không xuất bằng quyền đã thu hồi | Test revoke sau enqueue nhưng trước khi worker thực thi |
| Không dùng bypass support tùy ý | Test permission, ticket, TTL, tenant scope và audit |
| Không thực thi nếu PDP hoặc PIP lỗi | Fault injection và kiểm tra dữ liệu thực tế không bị xuất |
| Không có đường storage trực tiếp ngoài ý muốn | Kiểm tra IAM, bucket policy, object ACL và capability expiry |

**Điểm quan trọng:** monitor ở service có thể trả deny đúng nhưng storage vẫn cho phép nếu tài khoản hoặc object URL quá rộng. Vì vậy, *tamper resistance* và *complete mediation* cần được kiểm tra cả ở tầng hạ tầng, không chỉ code ứng dụng.

### 14.5. Kịch bản ứng cứu khi phát hiện bypass

Giả sử Security phát hiện object URL của một attachment có thể dùng từ tenant khác:

1. **Khoanh vùng:** xác định object, kiểu URL, thời hạn, cơ chế sinh capability và ai có thể nhận.
2. **Chặn tác động:** thu hồi/đổi quyền hoặc vô hiệu capability theo khả năng hệ thống; cân nhắc tạm dừng cấp URL mới.
3. **Bảo toàn chứng cứ:** log truy cập object, quyết định API, phiên bản policy, release và phạm vi dữ liệu có thể bị xem.
4. **Sửa kiến trúc:** bổ sung kiểm tra parent invoice, giới hạn URL và quyền bucket, giảm thời hạn.
5. **Kiểm thử hồi quy:** thử URL cũ, URL bị chia sẻ, object key khác, tenant khác và thời điểm quyền đổi.
6. **Phục hồi:** mở lại theo tiêu chí xác minh cụ thể; theo dõi và xử lý ảnh hưởng dữ liệu đã có.

Rollback code API **không tự thu hồi** những URL hoặc bản export đã được phát hành. Cần xử lý hậu quả ở tài nguyên thực, không chỉ đưa endpoint trở lại trạng thái cũ.

## 15. Kiểm thử reference monitor và chứng minh không có đường bỏ qua

Một module có unit test policy đạt 100% vẫn có thể không an toàn nếu một route quên gọi module. Cần kiểm thử cả **quyết định** lẫn **thực thi trên mọi đường**.

### 15.1. Test matrix cho policy

| Subject | Action | Resource | Tình huống | Kết quả mong muốn |
| --- | --- | --- | --- | --- |
| User A có quyền read | invoice.read | Invoice A active | Cùng tenant | Allow |
| User A không có quyền read | invoice.read | Invoice A active | Thiếu scope | Deny |
| User A có quyền read | invoice.read | Invoice B | Khác tenant | Deny |
| User A có quyền read | invoice.export | Invoice A | Không có export scope | Deny |
| User A vừa bị thu hồi export | invoice.export | Invoice A | Worker chạy sau revoke | Deny theo hợp đồng |
| Subject không xác thực | invoice.read | Invoice A | Principal thiếu | Deny |
| User A | invoice.read | Invoice A | Policy engine lỗi | Không thực thi; lỗi được ghi nhận |
| Support role hợp lệ | invoice.read | Invoice B | Ticket chưa phê duyệt | Deny |
| Support role hợp lệ | invoice.read | Invoice B | Ticket đúng phạm vi và còn hạn | Allow nếu policy cho phép |
| User A | attachment.download | Attachment của invoice B | Chỉ biết attachment ID | Deny |

### 15.2. Test mọi entry point, không chỉ policy function

Cần tạo inventory các điểm có thể truy cập tài nguyên:

- API đọc/ghi/xóa/list/search/export.
- Webhook và callback từ partner.
- Worker, scheduler, consumer và retry handler.
- Storage endpoint, CDN, pre-signed URL, search index và cache.
- Admin CLI, support console, migration, data pipeline và reporting.
- Các tuyến nội bộ qua service mesh hoặc gateway khác.

Với mỗi entry point, kiểm tra ít nhất **một trường hợp allow đúng và nhiều trường hợp deny**, bao gồm cross-tenant, quyền thiếu, input bị giả mạo, policy lỗi và trạng thái quyền mới bị thu hồi.

### 15.3. Fault injection

| Lỗi được mô phỏng | Điều cần quan sát | Kết quả an toàn |
| --- | --- | --- |
| PDP timeout | PEP xử lý timeout thế nào | Không thực hiện thao tác nhạy cảm |
| PIP trả thiếu tenant | Policy có tự gán tenant mặc định không | Deny |
| Policy artifact sai digest | Runtime có kích hoạt không | Không kích hoạt; báo lỗi |
| Một node giữ policy cũ | Request có thể route tới node không | Không vượt yêu cầu thu hồi/hiệu lực |
| Queue nhận replay message | Worker có kiểm tra lại không | Không cấp quyền theo flag cũ |
| Storage ACL bị đổi | Có đường truy cập ngoài PEP không | Phát hiện và chặn theo guardrail hạ tầng |
| Bật feature flag mới | Route phát sinh có được kiểm soát không | Có PEP, policy và test trước khi mở |
| Audit collector hỏng | Có phát hiện blind spot không | Alert rõ ràng, không kết luận hệ thống an toàn chỉ vì thiếu log |

### 15.4. Test tính chất (property-based) và negative test

Có thể mô tả các bất biến bằng pseudocode:

~~~text
For every request R to protected resource:
    if R.subject.tenant != R.resource.tenant:
        R.must_not_read_or_modify_resource

For every sensitive action A:
    if policy_or_attributes_unverified(A):
        A.must_not_execute

For every asynchronous execution J:
    authorization_is_evaluated_under_required_freshness_at_execution

For every protected entry point E:
    E has an effective enforcement path before its side effect
~~~

Đây là **đặc tả kiểm thử**, không phải cú pháp của một tool cụ thể. Nên kết hợp property-based tests, integration tests, kiểm thử API và review luồng dữ liệu. Quan trọng nhất là **quan sát kết quả ở tài nguyên**: log `deny` không đủ nếu dữ liệu đã được ghi hoặc tệp vẫn được tải.

### 15.5. Vì sao coverage dòng code không đủ?

Coverage cho thấy code đã chạy trong test, không chứng minh:

- Mọi route mới đều gọi monitor.
- Tất cả service hiện chạy cùng chính sách.
- Object storage không có URL đi vòng.
- Quyền admin và service account đã được giới hạn.
- Trạng thái quyền trong cache vẫn còn hiệu lực.
- Một worker không thực thi job khi quyền bị thu hồi.

Đánh giá **kiến trúc và đường truy cập** là bước bổ sung bắt buộc, không thể thay bằng độ phủ unit test thuần túy.

## 16. Anti-pattern và cách sửa

| Anti-pattern | Rủi ro | Hướng cải thiện |
| --- | --- | --- |
| `isAuthenticated` được coi là đủ cho mọi tài nguyên | BOLA/IDOR | Kiểm tra subject, action, object và context |
| Chỉ kiểm tra quyền khi render nút UI | Request trực tiếp bỏ qua UI | Enforce ở backend trước thao tác |
| Chỉ đặt PEP ở gateway | Worker hoặc service nội bộ bypass | PEP ở đường gần tài nguyên và điểm async |
| Dùng `resourceId` khó đoán thay kiểm tra quyền | Lộ ID có thể dẫn đến lộ dữ liệu | Authz trên object thật, không dựa vào độ bí mật của ID |
| `if (isAdmin) allow` ở nhiều handler | Bypass rải rác, khó audit | Policy đặc quyền có phạm vi, thời hạn và review |
| Lỗi PDP thì allow để giữ uptime | Truy cập trái phép khi sự cố | Phân loại fail-closed/restricted rõ |
| Tin header `X-Tenant-Id` do client gửi | Cross-tenant spoofing | Derive tenant từ principal và nguồn tài nguyên đáng tin |
| Worker tin flag `authorized=true` trong queue | Quyền cũ tồn tại qua retry | Kiểm tra khi thực thi, chống replay |
| Trả raw entity sau khi allow một action | Rò các trường không được phép | Response DTO và field-level control |
| Cache allow không ràng buộc policy/epoch | Quyền thu hồi vẫn được sử dụng | Freshness contract, invalidation, TTL phù hợp |
| RLS có nhưng service dùng tài khoản bypass | Lớp phòng vệ database vô hiệu | Giới hạn DB roles và test bypass |
| Kiểm tra rồi ghi bằng thao tác không ràng buộc | TOCTOU | Điều kiện trong mutation, transaction hoặc version check |
| Một middleware chung không có test route mới | Route bị bỏ sót | Inventory entry point và contract test |
| Log đầy đủ token, PII để debug | Mở đường rò rỉ phụ | Audit tối giản, quyền truy cập và retention |
| Đếm số lần deny làm chỉ số an toàn duy nhất | Bỏ sót allow trái quyền | Theo dõi bất biến, độ phủ enforcement và audit |

## 17. Checklist review kiến trúc trước triển khai

### 17.1. Bản đồ tài nguyên và đường truy cập

- [ ] Đã liệt kê chủ thể, loại tài nguyên, action và ranh giới tin cậy.
- [ ] Đã vẽ tất cả đường HTTP, RPC, queue, batch, database, cache, search, object storage và admin.
- [ ] Mỗi đường có PEP hoặc cơ chế tương đương **trước tác động**.
- [ ] Đã test đường đi vòng qua URL, object key, endpoint phụ và client trực tiếp.
- [ ] Quyền của database/storage/service account không rộng hơn nhu cầu.

### 17.2. Tính đúng đắn của quyết định

- [ ] Xác thực danh tính tách khỏi kiểm tra quyền object/action.
- [ ] Tenant, role, resource và security context lấy từ nguồn đáng tin.
- [ ] Có bất biến cốt lõi và negative tests cho cross-tenant, quyền thiếu, state không hợp lệ.
- [ ] Chỉ **allow tường minh** được thực thi; lỗi/không áp dụng không tự biến thành allow.
- [ ] Có xử lý TOCTOU, stale entitlement, policy revocation và cache theo mức rủi ro.
- [ ] Exception/admin/break-glass có scope, owner, TTL và audit.

### 17.3. Khả năng bảo vệ và kiểm chứng

- [ ] Policy, PEP, PDP, runtime và CI/CD được phân quyền thay đổi tối thiểu.
- [ ] Policy artifact có phiên bản/digest và provenance phù hợp.
- [ ] PEP–PDP và PIP được bảo vệ khỏi giả mạo ngữ cảnh/kết quả.
- [ ] Thử lỗi PDP, policy invalid, missing attributes, network partition và node cũ.
- [ ] Audit đủ action, boundary, digest, effect, reason, decision ID, không log bí mật không cần.
- [ ] Có telemetry phát hiện route không được bảo vệ và mất hoạt động kiểm tra quyền.
- [ ] Có kế hoạch rollback/containment mà không mở lại đường truy cập đã bị chặn.
- [ ] Mọi điều kiện trên được đối chiếu với hành vi thực tế ở tài nguyên.

## 18. Bài tập thực hành

### Bài tập A — Tìm đường đi vòng

Một hệ thống quản lý tài liệu có các đường:

~~~text
Browser -> API Gateway -> Document Service -> DB
                           |
                           +-> PDF Export Queue -> Worker -> Object Store
Browser -------------------------------> Public CDN
Support Tool --------------------------> DB
~~~

Document Service kiểm tra `document.read` trước khi trả nội dung. CDN phục vụ file PDF theo URL nếu biết object key; Worker tạo bản xuất dựa trên message có `authorized=true`; Support Tool dùng database account có quyền SELECT mọi tenant.

Hãy xác định:

1. Tối thiểu ba đường vi phạm complete mediation.
2. PEP thích hợp cho từng đường và chính sách cần áp dụng.
3. Tài sản và trust boundary liên quan.
4. Cách giảm quyền worker, CDN và tài khoản support.
5. Bộ test chứng minh không thể đọc tài liệu tenant khác.

**Gợi ý:** kiểm tra việc cấp/tiêu thụ URL, quyền lúc worker xử lý và đường database của support, không chỉ gateway.

### Bài tập B — Thiết kế policy contract

Một ứng dụng ngân hàng cho phép người dùng tạo lệnh chuyển khoản, nhưng chỉ người dùng có assurance phù hợp mới được xác nhận lệnh vượt ngưỡng. Hãy mô tả:

- Chủ thể, hành động `transfer.create` và `transfer.approve`, tài nguyên và thuộc tính cần thiết.
- Những thuộc tính nào phải lấy từ hệ thống tin cậy, không từ request body.
- Điều kiện allow/deny cho hai hành động.
- Cách giữ bất biến khi trạng thái hạn mức hoặc quyền đổi giữa kiểm tra và ghi lệnh.
- Audit và cảnh báo cần có khi PDP lỗi hoặc phát hiện phê duyệt sai quyền.

**Tiêu chí đạt:** một quyết định allow từ thao tác tạo không tự trở thành quyền phê duyệt; hành động nhạy cảm không thể vượt qua control khi timeout.

### Bài tập C — Kiểm chứng cache và revocation

Một nhân viên đã nhận JWT có `invoice:export`, còn hạn 30 phút. Gateway cache trạng thái role 10 phút; export worker xử lý yêu cầu sau khoảng 5 phút. Quyền export bị thu hồi ngay sau khi message được enqueue.

Hãy thiết kế lại luồng sao cho **không xuất dữ liệu sau mốc thu hồi có hiệu lực**. Nêu:

1. Nguồn sự thật của revocation và bảo đảm nhất quán cần thiết.
2. Kiểm tra tại API và worker; vì sao JWT còn hạn chưa đủ.
3. Cách xử lý khi worker bị phân vùng mạng không xác minh được quyền.
4. Cách lưu bằng chứng chứng minh một export đã bị chặn trước khi ghi file.
5. Giới hạn của TTL, cache và các URL đã phát hành.

### Bài tập D — Review bản thiết kế reference monitor

Một nhóm đề xuất: “Dùng một AuthZ middleware chung ở gateway, coi mọi service phía trong là trusted, khi PDP timeout thì cho qua request để không ảnh hưởng SLA, admin được bypass vì cần sửa sự cố”.

Hãy viết một bản review ngắn: chỉ ra ít nhất **sáu giả định không an toàn**, đề xuất thay đổi theo ba tiêu chí **complete mediation**, **tamper resistance**, **small enough to verify**, và lập ma trận test cho API, worker, storage, admin. Cần chỉ ra **điều kiện nào phải gây deny** và cơ chế xử lý availability mà không biến lỗi thành cấp quyền.

## 19. Tổng kết

**Reference monitor** đặt ra ba câu hỏi thiết kế quan trọng: **mọi truy cập có bị kiểm soát không, cơ chế kiểm soát có được bảo vệ khỏi sửa/bỏ qua không, và cơ chế có đủ đơn giản để kiểm chứng không?** Một mô hình phân quyền có rule đúng nhưng thiếu PEP ở một đường export, queue hoặc object storage vẫn không bảo vệ được hệ thống.

Trong kiến trúc phân tán, reference monitor thường được hiện thực bằng **nhiều điểm thực thi** phối hợp với policy/nguồn thuộc tính có kiểm soát, thay vì một “hộp thần kỳ” ở gateway. Thiết kế an toàn cần xác định ranh giới tin cậy, giới hạn đặc quyền, kiểm tra quyền trên tài nguyên thật, bảo đảm trạng thái policy/quyền đủ mới và từ chối an toàn khi không thể xác minh điều kiện.

Trước khi chấp thuận kiến trúc, hãy thử đặt mình vào vai một caller không có quyền và hỏi: **“Tôi có thể đi qua endpoint khác, worker, URL tải tệp, bản sao dữ liệu hoặc tài khoản dịch vụ để đạt cùng tác động mà không bị kiểm tra không?”** Câu trả lời cần dựa trên bản đồ đường truy cập, kiểm thử đối kháng và bằng chứng thực thi, không chỉ dựa vào việc ứng dụng “đã có middleware xác thực”.
