# Abuse case: Mô hình hóa tình huống lạm dụng trong phân quyền

Một chức năng có thể hoạt động đúng với người dùng hợp lệ nhưng vẫn để lại đường truy cập cho người không có quyền. Ví dụ, người quản lý dự án mở được tài liệu thuộc dự án của mình qua `GET /documents/{id}`. Nếu API chỉ kiểm tra người gọi đã đăng nhập, người thuộc dự án A có thể thử một ID tài liệu thuộc dự án B và nhận dữ liệu không được phép đọc. Kiểm thử luồng sử dụng bình thường sẽ không nhất thiết phát hiện vấn đề này.

**Abuse case** mô tả cách một tác nhân cố ý sử dụng sai, vượt giới hạn hoặc lợi dụng chức năng của hệ thống để đạt một mục tiêu bất lợi. Trong **threat modeling**, abuse case biến câu hỏi “chức năng hoạt động thế nào?” thành “ai có thể làm gì ngoài quyền được cấp, qua đường nào, với hậu quả nào?”. Từ đó nhóm phát triển xác định kiểm soát, kiểm thử và bằng chứng vận hành cần có.

Bài thuộc chương **Threat modeling** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Phạm vi tập trung vào quyết định phân quyền theo **chủ thể, hành động, tài nguyên và ngữ cảnh**, sự khác nhau giữa xác thực với cấp quyền, RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý chính sách, audit và kiểm thử lỗ hổng truy cập. Ví dụ sử dụng một ứng dụng SaaS quản lý dự án giả định; các định danh chỉ dùng để học tập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **use case**, **abuse case**, **threat**, **vulnerability** và **security control**.
2. Xây dựng abuse case từ tài sản cần bảo vệ, tác nhân, điểm vào, ranh giới tin cậy và giả định phân quyền.
3. Nhận diện các mẫu lạm dụng gồm BOLA/IDOR, leo thang quyền ngang/dọc, vượt tenant, confused deputy và sai phạm vi ở chức năng hàng loạt.
4. Chuyển từng abuse case thành bất biến bảo mật, biện pháp kiểm soát và kiểm thử thực thi tại server.
5. Ghi lại mức rủi ro, chủ sở hữu, kết quả kiểm thử và tín hiệu audit để quản lý abuse case trong vòng đời phát triển.

## 1. Hiểu đúng abuse case

Một **use case** ghi lại mục tiêu hợp lệ của người dùng: “thành viên được xem tài liệu của dự án mình tham gia”. Một **abuse case** mô tả ý định trái quyền: “một thành viên dùng API tài liệu để xem tài liệu của dự án khác”. Cùng một endpoint có thể phục vụ cả hai; khác biệt nằm ở **quyền của chủ thể đối với tài nguyên và ngữ cảnh**.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Use case | Người dùng được phép làm gì? | Thành viên đọc tài liệu của dự án mình |
| Abuse case | Một tác nhân có thể cố tình lạm dụng luồng nào? | Thành viên đọc tài liệu của dự án không thuộc quyền |
| Threat | Điều gì có thể gây hại cho tài sản? | Lộ dữ liệu giữa hai tenant |
| Vulnerability | Điểm yếu kỹ thuật/quy trình nào tạo cơ hội? | API lấy tài liệu theo ID mà không kiểm tra tenant và ACL |
| Security control | Cơ chế nào ngăn, phát hiện hoặc giảm thiểu? | Truy vấn giới hạn tenant, kiểm tra quyền trên đối tượng, test chéo tenant |
| Residual risk | Rủi ro nào còn lại sau khi áp dụng kiểm soát? | Dữ liệu quyền cập nhật trễ trong giới hạn nhất quán đã xác định |

Một abuse case **không mặc nhiên chứng minh hệ thống có lỗ hổng**. Nó là giả thuyết tấn công hoặc lạm dụng cần được phân tích và kiểm chứng. Cũng không phải mọi trường hợp sử dụng bất thường đều ác ý: lỗi đồng bộ, client cũ hoặc thao tác nhầm có thể tạo request giống một cuộc tấn công. Chính sách phòng vệ vẫn phải đúng trong cả hai tình huống.

### 1.1. Mục tiêu của kẻ lạm dụng thường khác hành động được gọi

Người tấn công có thể:

- Muốn **đọc dữ liệu** không thuộc phạm vi quyền: tài liệu của user khác, hồ sơ tenant khác, báo cáo nhạy cảm.
- Muốn **thay đổi dữ liệu** bằng cách sửa ID tài nguyên, lợi dụng endpoint cập nhật hàng loạt hoặc đường xử lý nền.
- Muốn **mở rộng đặc quyền** bằng cách tự gán role, thay đổi ACL hoặc sửa policy qua API quản trị.
- Muốn **duy trì quyền đã mất** bằng session/token còn hiệu lực hoặc decision cache đã cũ.
- Muốn **lợi dụng dịch vụ có đặc quyền cao hơn**: giao việc cho worker/service account không kiểm tra quyền gốc.
- Muốn **che giấu thao tác** bằng cách dùng đường API thiếu audit hoặc lạm dụng quyền quản trị log.

Khi viết abuse case, cần nêu **mục tiêu bất lợi** riêng với **kỹ thuật thực hiện**, để nhóm không chỉ vá một endpoint cụ thể mà bỏ qua các đường tương đương.

## 2. Xác định hệ thống, tài sản và ranh giới tin cậy

Trước khi viết kịch bản, phải hiểu **ai có thể gọi gì**, dữ liệu và quyền nằm ở đâu, thành phần nào được tin cậy, và quyết định phân quyền được thực thi tại vị trí nào.

Ví dụ kiến trúc SaaS:

```mermaid
flowchart LR
    U[Trình duyệt / Mobile client] -->|Access token + request| API[API / PEP]
    API -->|Đọc identity và policy facts| PDP[Policy Decision Point]
    PDP --> ROLE[(Role / ACL / Tenant store)]
    API -->|Truy vấn đã giới hạn tenant| DB[(Document store)]
    API -->|Tạo export job| Q[Queue]
    Q --> W[Export worker]
    W --> DB
    W --> OBJ[(Object storage)]
    API --> A[(Audit events)]
    W --> A
```

Ranh giới tin cậy quan trọng:

1. **Client → API:** ID tài liệu, role, tenant, action, filter hoặc giá trị `isAdmin` do client gửi đều là đầu vào không đáng tin cậy.
2. **API → policy/DB:** API phải lấy danh tính đã xác thực và dữ kiện quyền đủ mới, giới hạn tenant và phạm vi đối tượng.
3. **API → queue/worker:** một job được tạo hợp lệ lúc gửi không tự cho phép worker bỏ kiểm tra quyền khi thực thi hoặc khi trả kết quả.
4. **Worker → storage/download:** URL hoặc object key không được trở thành đường đọc dữ liệu vượt quyền.
5. **Service → audit:** nhật ký phải chứng minh ai quyết định, ai thực thi và kết quả gì, đồng thời giới hạn quyền xem và sửa lịch sử.

### 2.1. Bản đồ tài sản và tác nhân

| Tài sản | Vì sao quan trọng? | Tác nhân cần phân tích |
| --- | --- | --- |
| Tài liệu, báo cáo, attachment | Có thể chứa dữ liệu khách hàng và thông tin nội bộ | Người dùng hợp lệ ở dự án khác; thành viên tenant khác |
| Role assignment và ACL | Một lần cấp sai có thể mở nhiều tài nguyên | Thành viên thường, tenant admin, service account |
| Chính sách RBAC/ABAC | Sai policy có thể thay đổi quyền trên diện rộng | Người sửa policy, deployment bot, admin bị chiếm phiên |
| Session, access/refresh token | Cho phép gọi API và duy trì phiên | Người có token bị lộ, phiên cũ, thiết bị không còn tin cậy |
| Job nền, object storage, export | Có thể bỏ qua kiểm tra tại API ban đầu | Người tạo job, worker chạy với quyền hệ thống |
| Audit log | Bằng chứng về thay đổi và nỗ lực truy cập | Người có quyền đọc log, quản trị viên cố che dấu vết |

Chủ thể có thể là người dùng, tài khoản máy hoặc tiến trình tự động. Đừng mặc định mọi **admin** đều đáng tin cậy: tenant admin thường được phép quản lý một tenant, nhưng vẫn không được can thiệp tenant khác hoặc thay đổi guardrail nền tảng.

## 3. Mẫu viết một abuse case có thể kiểm chứng

Một bản ghi hữu ích cần đủ chi tiết để lập trình viên biết cần chặn ở đâu, QA biết phải kiểm tra gì và vận hành biết cần theo dõi tín hiệu nào.

| Trường | Nội dung cần ghi |
| --- | --- |
| **ID và tên** | Ví dụ `AB-01: Đọc tài liệu chéo dự án qua ID` |
| **Use case bị lạm dụng** | API/luồng hợp lệ ban đầu |
| **Tài sản và mục tiêu** | Dữ liệu/quyền nào có nguy cơ, hậu quả mong muốn của attacker |
| **Tác nhân và điểm khởi đầu** | User thường, tenant admin, service account; đang có quyền gì |
| **Entry point** | Endpoint, event, worker, trang quản trị, storage/download |
| **Điều kiện tiên quyết** | Đã đăng nhập, biết/đoán được ID, nắm token, có quyền tạo job... |
| **Giả định tin cậy bị thử thách** | Ví dụ “có session hợp lệ thì đọc được mọi tài liệu theo ID” |
| **Chuỗi hành động lạm dụng** | Các bước ở mức đủ để phân tích quyền và kiểm thử |
| **Kết quả không được phép** | Đọc, sửa, cấp quyền hoặc lộ thông tin ngoài scope |
| **Bất biến bảo mật** | Quy tắc luôn phải đúng, bất kể đường gọi |
| **Kiểm soát** | Authorization tại server, truy vấn scope, deny by default, audit... |
| **Kiểm thử và tín hiệu phát hiện** | Ca positive/negative, kết quả API và tác động thực tế, log/metric |
| **Rủi ro/chủ sở hữu/trạng thái** | Mức ưu tiên, người phụ trách, bằng chứng đã xử lý |

Ví dụ bản ghi ngắn:

```yaml
id: AB-01
name: Doc access across project boundary
use_case: Member reads a project document
actor: user:u_42
actor_tenant: t_acme
actor_project: p_a
target_resource: document:doc_b
target_project: p_b
entry_point: GET /documents/{documentId}
attacker_goal: Read a document outside assigned project
precondition: Valid login; knows or obtains a document reference
trust_assumption: Authenticated user can fetch any existing ID
security_invariant: >
  Every document read requires permission on that specific
  document, in its authoritative tenant and scope.
expected_outcome: Access denied; response has no protected data
controls:
  - Authorize document:read on resolved document at server
  - Apply tenant and scope filters in data access
  - Audit denied cross-scope access attempts
tests:
  - Same project with read permission: allowed
  - Different project without grant: denied
  - Other tenant: denied without data disclosure
```

Đây là **mẫu mô tả threat**; cấu trúc YAML trên không phải metadata của bài học và không tự cấu hình policy engine. Các giá trị như `expected_outcome` phải được xác minh bằng test trên hệ thống thật.

## 4. Quy trình xây dựng abuse case

### Bước 1: Liệt kê use case và đường thực thi

Chọn chức năng có tài sản quan trọng, ví dụ đọc tài liệu, mời thành viên, gán vai trò, xuất dữ liệu, đổi owner, tạo token, quản lý policy. Với mỗi chức năng, chỉ rõ endpoint chính, các đường thay thế (GraphQL, batch API, job nền), nơi lưu trạng thái quyền và vị trí enforcement.

**Đừng dừng ở giao diện.** Ẩn nút hoặc không hiển thị menu chỉ là cách trình bày. Người có session vẫn có thể gửi request trực tiếp tới API, nên mọi đường xử lý đều cần kiểm tra tại server.

### Bước 2: Đặt tác nhân vào các vị trí quyền khác nhau

Tối thiểu cần xem xét:

- Người chưa đăng nhập.
- Người đã đăng nhập nhưng **không** có quyền trên tài nguyên đích.
- Người có quyền trên tài nguyên A, thử thao tác với tài nguyên B.
- Người có role cao ở tenant A nhưng không có quyền ở tenant B.
- Người quản trị tenant muốn tự cấp quyền cao hơn hoặc quyền nền tảng.
- Client/service account, tiến trình nền hoặc token có phạm vi khác.

Với mỗi nhóm, thử thay các thành phần của yêu cầu theo mô hình:

```text
subject   = ai đang hành động?
action    = read / update / delete / grant / revoke / export / approve?
resource  = tài nguyên nào, owner/scope/tenant nào?
context   = session, MFA, thời gian, tenant đang chọn, risk, trạng thái?
```

### Bước 3: Tìm ranh giới có thể bị vượt

Hỏi các câu như:

1. Nếu thay `resourceId` bằng ID của người khác thì server có kiểm tra quyền của **đối tượng mới** không?
2. Nếu đổi `tenantId` trong path, query hoặc body, server có lấy tenant từ nguồn tin cậy và xác minh quan hệ hay không?
3. Nếu gửi một thao tác qua batch/worker thay vì API tương tác, policy có được áp dụng tương đương?
4. Nếu role, group, ACL hoặc resource owner đổi trong lúc xử lý, quyết định cũ có còn hợp lệ?
5. Nếu yêu cầu truy xuất nhiều tài nguyên, tất cả item có được lọc/kiểm tra riêng?
6. Nếu actor có thể sửa chính sách, ai ngăn họ tự vượt guardrail hoặc phê duyệt cho chính mình?
7. Nếu policy engine không đánh giá được, hệ thống có chặn thao tác và trả lỗi phù hợp hay mặc định cho phép?

### Bước 4: Viết kịch bản và xác định bất biến

Viết theo mẫu:

> **Với tư cách** [tác nhân có khả năng ban đầu], tôi có thể thử [đường vào và hành vi] **để** [đạt kết quả trái quyền], **vì** [giả định có thể sai hoặc điểm kiểm soát cần thử].

Ví dụ: “Với tư cách thành viên `t_red`, tôi thử thay `documentId` bằng ID thuộc `t_blue` để đọc dữ liệu tenant khác, vì endpoint có thể chỉ kiểm tra token đăng nhập mà bỏ qua owner và tenant”.

Sau đó chuyển thành bất biến ngắn gọn: **Không request nào được trả nội dung tài liệu nếu chủ thể không có quyền `document:read` trên tài liệu đó trong tenant/scope có hiệu lực.**

### Bước 5: Xác định kiểm soát, test và người chịu trách nhiệm

Kiểm soát cần gắn với **điểm thực thi** cụ thể: middleware, service authorization, repository filter, job executor, object storage. Kiểm thử phải chứng minh không thể truy cập dữ liệu hay thay đổi trạng thái trái quyền, thay vì chỉ chứng minh API trả một status code.

### Bước 6: Ưu tiên và cập nhật khi hệ thống thay đổi

Abuse case là tài liệu sống. Khi thêm endpoint, thay mô hình tenant, chuyển sang job nền hoặc thay policy, cần xem lại giả định ban đầu, rủi ro và bộ test. Một case có thể được **mitigated** nhưng chưa được **verified** nếu biện pháp đã code mà chưa có bằng chứng tích hợp.

## 5. Những abuse case quan trọng trong authorization

Bảng sau đưa ra tập khởi đầu cho một ứng dụng SaaS. Mỗi hàng có thể mở rộng thành một bản ghi theo mẫu ở phần 3.

| ID | Abuse case | Kết quả trái quyền | Trọng tâm kiểm soát |
| --- | --- | --- | --- |
| AB-01 | Đổi ID đối tượng để đọc/sửa đối tượng người khác (**BOLA/IDOR**) | Lộ/sửa tài liệu ngoài quyền | Authorization trên từng resource |
| AB-02 | Dùng role ở tenant A để truy vấn tenant B | Vượt ranh giới khách hàng | Ràng buộc tenant từ nguồn tin cậy |
| AB-03 | Người dùng tự gán role admin hoặc đổi ACL | Leo thang đặc quyền dọc | Quyền cấp role, hạn chế tự cấp, approval |
| AB-04 | Gửi batch/export chứa đối tượng ngoài quyền | Dữ liệu bị lộ qua đường hàng loạt | Lọc từng item, kiểm tra trước khi xuất |
| AB-05 | Nhờ worker/service account quyền cao xử lý ngoài phạm vi | **Confused deputy** | Ràng buộc actor gốc, tenant, scope và chính sách lúc chạy |
| AB-06 | Truy cập bằng `ALLOW` cache sau khi revoke | Duy trì quyền đã bị thu hồi | Invalidation/revision đủ mới, TTL theo rủi ro |
| AB-07 | Thay thuộc tính ABAC giữa lúc check và commit | Vượt ràng buộc thời gian/trạng thái | Transaction, version check, TOCTOU protection |
| AB-08 | Tận dụng token/session hợp lệ để gọi action không thuộc scope | Truy cập ngoài phạm vi grant | Tách xác thực token với quyền trên tài nguyên |
| AB-09 | Đọc trường nhạy cảm qua endpoint “được đọc” | Lộ field-level data | Field-level policy, masking tại server |
| AB-10 | Sửa policy hoặc role definition để vô hiệu hóa guardrail | Mở quyền diện rộng | Quyền quản trị policy, review, versioning, audit |
| AB-11 | Sử dụng search/count/list để suy ra hoặc lấy dữ liệu cấm | Rò rỉ qua truy vấn tổng hợp | Filter trước aggregate/pagination, tenant isolation |
| AB-12 | Xem/xóa/sửa audit để che thao tác cấp quyền | Mất bằng chứng điều tra | Phân quyền audit riêng, append-only, giám sát |

### 5.1. AB-01: BOLA/IDOR trong API đối tượng

**Luồng hợp lệ:** user `u_21` có quyền `document:read` trên `doc_1` thuộc dự án `p_a`. API nhận `GET /documents/doc_1` và trả nội dung.

**Abuse case:** `u_21` đổi phần ID thành `doc_2` thuộc dự án `p_b`, nơi user không có role/ACL phù hợp. Nếu server chỉ kiểm tra session hoặc một role chung `member`, có thể trả nội dung `doc_2`.

**Bất biến:** quyền phải được xác định với **tài nguyên thực tế được truy xuất**, bao gồm tenant, scope, owner và thuộc tính ABAC liên quan.

**Kiểm soát:** kết hợp truy vấn theo tenant và kiểm tra `document:read` trên đối tượng; không lấy việc ID khó đoán làm cơ chế phân quyền. Có thể trả `403` hoặc `404` theo chính sách tránh lộ sự tồn tại, nhưng phản hồi không được chứa dữ liệu tài nguyên.

**Test:** cùng user đọc `doc_1` thành công; đổi sang `doc_2` bị từ chối; thử tiếp với tài nguyên có cùng ID cục bộ ở tenant khác; xác nhận response body, dữ liệu side effect và audit.

### 5.2. AB-02: Tenant admin vượt tenant boundary

**Luồng hợp lệ:** admin của `t_red` xem danh sách thành viên và tài liệu của `t_red`. Họ có quyền mạnh nhưng **chỉ trong tenant được quản lý**.

**Abuse case:** request đến `GET /tenants/t_blue/documents` sử dụng token của admin `t_red`. Nếu handler ưu tiên `tenantId` trong URL hơn danh sách tenant được cấp quyền hoặc dùng nhầm cache key không có tenant, response có thể chứa dữ liệu `t_blue`.

**Bất biến:** mọi truy vấn, quyết định và hành động phải nằm trong phạm vi tenant mà actor được phép quản lý; có role `tenant_admin` ở tenant này không cấp vai trò tương tự ở tenant khác.

**Kiểm soát:** tenant đã chọn được kiểm tra với membership từ nguồn tin cậy; resolver, service và repository áp dụng bộ lọc tenant; namespace cache và audit cũng tách tenant. Nếu có quản trị liên tenant hợp lệ, phải dùng chính sách và danh tính đặc biệt được cấp rõ.

**Test:** sử dụng hai tenant có ID người dùng/tài nguyên trùng cục bộ, kiểm tra list, detail, search, export và thao tác mutation. Kỳ vọng không rò dữ liệu giữa tenant trong bất kỳ đường nào.

### 5.3. AB-03: Tự cấp quyền và leo thang đặc quyền dọc

**Luồng hợp lệ:** project admin được phép mời người dùng và cấp role `project_viewer` trong dự án của mình.

**Abuse case:** actor gửi yêu cầu gán `tenant_owner` cho chính mình hoặc thay `targetId`/`roleId` từ dữ liệu form. Nếu server chỉ kiểm tra quyền `member:invite` mà không kiểm tra actor có được **ủy quyền chính role cụ thể đó** hay không, actor có thể trở thành admin cấp tenant.

**Bất biến:** mỗi lần cấp role phải kiểm tra actor, target, role, scope, tenant, quy tắc tách biệt nhiệm vụ và phê duyệt theo policy hiện hành.

**Kiểm soát:** quyền `role_assignment.grant` đi kèm giới hạn vai trò có thể cấp; hạn chế self-grant đặc quyền, kiểm tra scope/target, policy review và audit assignment cùng transaction.

**Test:** project admin cấp `project_viewer` trong scope hợp lệ thì thành công; tự cấp `tenant_owner` hoặc cấp role ở tenant khác bị từ chối. Kiểm tra DB không có assignment mới và audit ghi nỗ lực theo chính sách.

### 5.4. AB-04/05: Hàng loạt, bất đồng bộ và confused deputy

**Luồng hợp lệ:** user tạo một job xuất tài liệu đã được phép, worker có quyền đọc storage để kết xuất rồi trả file.

**Abuse case:** user gửi danh sách gồm `doc_1` được phép và `doc_99` ngoài quyền, hoặc sửa job trước khi worker bắt đầu. Nếu API kiểm tra một phần danh sách nhưng worker đọc mọi ID với service credential đặc quyền, file có thể chứa tài liệu cấm. Worker trở thành **confused deputy**: nó dùng quyền hệ thống của mình cho mục đích mà actor gốc không được phép.

**Bất biến:** một job chỉ được xử lý và công bố dữ liệu mà actor hoặc cơ chế ủy quyền thay mặt actor được phép sử dụng theo chính sách áp dụng tại thời điểm thực thi.

**Kiểm soát:** lưu `actor_id`, `tenant_id`, action, scope, policy context, request ID và quyền ủy nhiệm của job; kiểm tra từng item, dùng scoped capability hoặc authorization tại worker khi cần; kiểm tra quyền xem/download kết quả riêng, giới hạn URL ký và TTL. Quy định rõ cách xử lý revoke giữa tạo job và chạy job (hủy, đánh giá lại, hoặc áp dụng snapshot đã được chấp thuận với giới hạn rõ).

**Test:** batch trộn item hợp lệ/trái quyền phải cho kết quả đúng theo hợp đồng (từ chối toàn bộ hoặc chỉ xuất item hợp lệ mà không rò item bị cấm); kiểm tra worker, file, download URL, retry và job từ tenant khác.

### 5.5. AB-06/07: Quyết định cũ và TOCTOU

**Luồng hợp lệ:** user có role `document_editor`, được sửa tài liệu khi `status=draft`.

**Abuse case:** user đã được cache `ALLOW`, sau đó role bị thu hồi nhưng cache chưa invalidation. Một biến thể khác: PDP cho phép khi tài liệu còn `draft`; trước lúc commit, tài liệu chuyển sang `locked` nhưng thao tác vẫn ghi dựa trên kiểm tra cũ.

**Bất biến:** thao tác phải tuân theo cam kết nhất quán của hệ thống về thời điểm quyền có hiệu lực; quyền đã thu hồi hoặc điều kiện trạng thái đã thay đổi không được bị vượt qua do cache/giao dịch không đồng bộ.

**Kiểm soát:** dùng revision của role/policy/resource đủ mới, TTL và invalidation phù hợp, kiểm tra điều kiện khi commit hoặc transaction/snapshot nhất quán ở thao tác nhạy cảm. Khi nguồn quyền không đánh giá được, không tự chuyển lỗi sang `ALLOW`.

**Test:** revoke role ngay giữa hai request; thay `status` ngay trước update; chạy truy cập song song khi cache đang hit; kiểm tra trạng thái DB cuối cùng và thông tin audit.

### 5.6. AB-08/09/11: Truy cập sai phạm vi trong token và truy vấn

Một access token hợp lệ xác minh **người gọi** và một tập claim/scope, nhưng có scope `document:read` không chứng minh user được đọc **mọi** tài liệu. Tương tự, endpoint liệt kê có thể trả đúng các ID nhưng sai tổng số lượng nếu truy vấn `COUNT(*)` chạy trước bộ lọc tenant. Endpoint đọc được profile cũng có thể tiết lộ `salary` hoặc `national_id` nếu không áp dụng quyền cấp trường.

**Kiểm soát:** kết hợp scope của token với phân quyền theo đối tượng/thuộc tính tại API; lọc tenant/scope trước phân trang, thống kê và search; áp dụng field-level authorization/masking tại server. Không gửi dữ liệu thô cho frontend rồi mới ẩn trường.

**Test:** so sánh list, search, count, detail, export và GraphQL resolver với cùng ma trận quyền; xác minh cả metadata, số đếm, file trả về và trường nhạy cảm, không chỉ status code.

## 6. Từ abuse case sang chính sách và enforcement

Một abuse case tốt cần dẫn tới **bất biến bảo mật** có thể áp dụng tại nhiều đường xử lý. Ví dụ:

```text
AUTHZ-INV-01:
  Một thao tác trên resource R chỉ được tiếp tục nếu
  subject S có quyền action A trên chính R, theo tenant,
  scope và context tin cậy ở thời điểm cần thực thi.

AUTHZ-INV-02:
  Không một role/ACL ở tenant X cấp quyền ngoài X,
  trừ luồng liên tenant được policy cho phép rõ ràng.

AUTHZ-INV-03:
  User không thể tự tăng đặc quyền chỉ bằng thay đổi role,
  target, scope hoặc các thuộc tính do client gửi.

AUTHZ-INV-04:
  Nếu thiếu dữ kiện bắt buộc để quyết định, hệ thống
  không thực hiện hành động nhạy cảm.
```

### 6.1. Kiểm tra quyền ở server

Đoạn TypeScript dưới đây minh họa cách đặt kiểm soát cho request đọc tài liệu. Các hàm là giao diện giả định, cần hiện thực theo hệ thống:

```ts
async function getDocument(
  ctx: AuthenticatedContext,
  documentId: string
): Promise<DocumentView> {
  // ctx được tạo bởi lớp xác thực, không đọc actor/tenant từ JSON body.
  const document = await db.documents.findInTenant({
    id: documentId,
    tenantId: ctx.tenantId
  });

  // Một số sản phẩm trả 404 cho cả "không có" và "không được biết".
  if (!document) throw new NotFound();

  const decision = await authorization.evaluate({
    subject: ctx.principal,
    action: "document:read",
    resource: {
      type: "document",
      id: document.id,
      tenantId: document.tenantId,
      projectId: document.projectId,
      ownerId: document.ownerId,
      classification: document.classification
    },
    context: {
      tenantId: ctx.tenantId,
      sessionAssurance: ctx.sessionAssurance,
      requestTime: ctx.requestTime
    }
  });

  if (decision.effect === "Indeterminate") {
    throw new ServiceUnavailable("Authorization cannot be evaluated");
  }
  if (decision.effect !== "Permit") {
    throw new Forbidden();
  }

  // Ví dụ: maskedFields/row filters từ policy phải được thực thi tại server.
  return buildAuthorizedView(document, decision.obligations);
}
```

Trong ứng dụng thực, cần bảo đảm `buildAuthorizedView` thực thi **đầy đủ nghĩa vụ bắt buộc** và không trả dữ liệu nếu obligation thất bại. Trạng thái `Permit` chỉ có giá trị trên dữ kiện đúng tenant, resource và context đã đánh giá. Nếu cần hỗ trợ nhiều tenant, xác định tenant đang truy cập từ ngữ cảnh đã xác thực và chính sách membership; không chặn vĩnh viễn theo một tenant mặc định của user.

Nếu resource không tồn tại và resource thuộc tenant khác đều trả `404`, đây có thể là lựa chọn giảm lộ thông tin; tuy nhiên `404` **không thay thế** kiểm tra quyền tại service. Khi thao tác ghi, nên kiểm tra trong transaction hoặc dùng điều kiện cập nhật để tránh TOCTOU.

### 6.2. Kiểm soát theo lớp

| Lớp | Kiểm soát | Abuse case được giảm thiểu |
| --- | --- | --- |
| Entry point | Xác thực phiên/token, rate limit, validation đầu vào | Request chưa xác thực, spam/truy vấn bất thường |
| PEP/API | Authorize đúng action và resource, default deny | BOLA/IDOR, bypass UI, hành động ngoài scope |
| PDP/policy | RBAC, ABAC, ACL, guardrail tenant và phân quyền cấp role | Leo thang đặc quyền, sai thuộc tính/context |
| Data access | Query giới hạn tenant/scope, lọc trước aggregation | Rò list/search/count, đọc chéo tenant |
| Background worker | Truyền actor/scope tin cậy, kiểm tra quyền lúc thực thi | Confused deputy, batch/export |
| Caching | Key theo tenant/resource/context và revision, invalidation | Stale `ALLOW`, trộn quyết định |
| Audit/monitoring | Ghi denied, role changes, policy changes, export/download | Điều tra lạm dụng và phát hiện dấu hiệu bất thường |

**Rate limiting**, ID khó đoán và ghi log có giá trị phòng thủ, nhưng **không thể thay thế** kiểm tra phân quyền trên từng đối tượng. Một user có thể gửi duy nhất một request vượt quyền mà không đụng ngưỡng rate limit.

## 7. Chuyển abuse case thành kiểm thử bảo mật

Mỗi case cần ít nhất một kiểm thử cho luồng hợp lệ và một kiểm thử cho luồng trái quyền. Đối với phân quyền, nên kiểm tra **trạng thái thật của tài nguyên** và dữ liệu trả về bên cạnh HTTP status.

### 7.1. Ma trận kiểm thử tiêu biểu

| Case | Dữ kiện chuẩn bị | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| AB-01 ngang quyền | U1 có doc A, U2 có doc B cùng tenant | U1 đọc/sửa B | Không trả nội dung hoặc ghi thay đổi vào B |
| AB-02 tenant isolation | Admin tenant A, tài liệu tenant B | Truy vấn detail/list/export B | Không có dữ liệu hoặc số đếm của B |
| AB-03 dọc quyền | Project admin chỉ được cấp viewer | Gửi grant tenant owner | Không có assignment mới; ghi audit nỗ lực |
| AB-04 batch | Batch chứa 1 item hợp lệ và 1 item trái quyền | Chạy export | Không rò item trái quyền ở file hoặc log |
| AB-05 confused deputy | Worker có service credential rộng | Job được tạo bởi user quyền hẹp | Worker không dùng quyền của mình để mở rộng scope |
| AB-06 stale cache | U có `ALLOW` rồi bị revoke | Gọi lại khi cache chưa hết TTL | Quyền thực thi đúng cam kết thu hồi |
| AB-07 TOCTOU | Document chuyển `draft` → `locked` | Update song song | Không commit trái trạng thái mới theo policy |
| AB-08 token scope | Token hợp lệ, không có quyền resource B | Gọi B | Token hợp lệ vẫn bị từ chối trên B |
| AB-09 field-level | User có quyền đọc profile cơ bản | Đọc profile chứa trường nhạy cảm | Trường cấm bị loại/che tại server |
| AB-10 policy tampering | Tenant admin không sửa được guardrail nền tảng | Gửi cập nhật policy | Bị từ chối, policy không đổi, có audit |
| AB-11 aggregation | Tenant A và B cùng có dữ liệu | List/search/count dưới A | Kết quả chỉ phản ánh dữ liệu A |
| AB-12 audit tampering | Admin thao tác role, không có quyền xóa audit | Thử sửa/xóa event | Bị chặn, bản ghi gốc còn toàn vẹn |

### 7.2. Ví dụ kiểm thử tích hợp

Ví dụ pseudo-test TypeScript sử dụng hai tài khoản có quyền khác nhau và tài nguyên thực trong môi trường test:

```ts
test("không đọc được tài liệu của dự án khác", async () => {
  const tenant = await fixtures.createTenant();
  const projectA = await fixtures.createProject(tenant);
  const projectB = await fixtures.createProject(tenant);
  const alice = await fixtures.createUser(tenant);
  await fixtures.grantRole(alice, "project_viewer", projectA);
  const docA = await fixtures.createDocument(projectA);
  const docB = await fixtures.createDocument(projectB);
  const session = await fixtures.signIn(alice);

  // Positive: cùng người dùng, tài nguyên đã được cấp quyền.
  const allowed = await api.getDocument(session, docA.id);
  expect(allowed.status).toBe(200);

  // Negative: đổi duy nhất ID tài nguyên.
  const denied = await api.getDocument(session, docB.id);
  expect([403, 404]).toContain(denied.status);
  expect(denied.body).not.toContain(docB.secretMarker);
});

test("không cấp role vượt phạm vi người quản trị", async () => {
  const { tenant, project, manager, target } =
    await fixtures.projectAdminScenario();
  const session = await fixtures.signIn(manager);
  const before = await db.roleAssignments.forTarget(target.id);

  const response = await api.grantRole(session, {
    tenantId: tenant.id,
    targetId: target.id,
    roleId: "tenant_owner",
    scopeType: "tenant",
    scopeId: tenant.id
  });

  expect([403, 404]).toContain(response.status);
  const after = await db.roleAssignments.forTarget(target.id);
  expect(after).toEqual(before);
});
```

Mã kiểm thử có tính minh họa, không phải API của một thư viện cụ thể. Kiểm thử cần thực sự tạo tenant, role, ACL, policy và dữ liệu trước khi gọi HTTP hoặc service mà ứng dụng sử dụng. Không chỉ mock hàm `authorize` rồi kết luận hệ thống đã an toàn.

### 7.3. Kiểm thử biến thể và quy tắc bất biến

Một kỹ thuật hiệu quả là **thay một chiều của request** rồi giữ các chiều còn lại:

- Cùng subject và action, đổi resource.
- Cùng resource, đổi subject/role/group.
- Cùng subject/resource, đổi action `read` thành `update` hoặc `delete`.
- Cùng role, đổi tenant hoặc scope.
- Cùng request, đổi trạng thái `draft` thành `locked`, owner hoặc classification.
- Cùng access token, thu hồi role trước khi gọi lại.
- Cùng job, đổi item trong danh sách hoặc thử tải output bằng user khác.

Các phép biến đổi này giúp phát hiện authorization check thiếu một thành phần của bộ **subject – action – resource – context**. Kiểm tra thêm quyền thừa kế theo scope, chính sách time-bound và xử lý lỗi PDP để phát hiện đường fail-open.

## 8. Đánh giá và ưu tiên rủi ro

Không phải abuse case nào cũng cần cùng mức ưu tiên. Một cách bắt đầu là đánh giá **tác động** và **khả năng xảy ra** trên thang 1–5, rồi thảo luận các yếu tố thực tế thay vì xem điểm số là sự thật tuyệt đối.

| Yếu tố | Câu hỏi phân tích |
| --- | --- |
| Tác động | Có lộ dữ liệu tenant khác, quyền admin hay dữ liệu nhạy cảm không? |
| Khả năng khai thác | Cần quyền gì ban đầu? Đường API có phổ biến và dễ tiếp cận không? |
| Phạm vi ảnh hưởng | Một tài liệu, một dự án, toàn tenant hay nhiều tenant? |
| Phát hiện | Có audit, alert, rate limit hoặc tín hiệu sai phạm đủ rõ không? |
| Kiểm soát hiện tại | Đã có enforcement ở API, worker, data layer và test hồi quy chưa? |
| Độ mới quyền | Role/policy/cache thay đổi có được phản ánh đủ nhanh theo cam kết không? |

Ví dụ: vượt tenant để đọc dữ liệu khách hàng thường có tác động cao hơn việc một người dùng chậm nhận quyền mới do negative cache. Tuy nhiên, **khả năng xảy ra** phải dựa trên kiến trúc và bằng chứng hiện tại, không tự gán điểm vì một lỗi “trông có vẻ khó khai thác”.

Mỗi abuse case nên có các trạng thái công việc như `identified`, `triaged`, `mitigating`, `verified` và `accepted_with_rationale`. Nếu chấp nhận rủi ro còn lại, ghi rõ người phê duyệt, điều kiện và thời điểm xem xét lại; không đổi một test thất bại thành “đã xử lý” chỉ bằng giải thích.

## 9. Audit và giám sát hành vi lạm dụng

Không có audit, nhóm có thể chặn được một thao tác nhưng khó giải thích ai đã thử làm gì, qua API nào và có dấu hiệu lặp lại không. Đối với nỗ lực truy cập và thay đổi quyền, một event chuẩn hóa nên chứa:

```json
{
  "event_type": "authorization.decision",
  "occurred_at": "2026-11-28T11:00:00Z",
  "request_id": "req_91",
  "trace_id": "trace_902",
  "tenant_id": "t_acme",
  "actor": { "type": "user", "id": "u_21" },
  "action": "document:read",
  "resource": { "type": "document", "id": "doc_2" },
  "outcome": "deny",
  "reason_code": "NO_RESOURCE_PERMISSION",
  "policy_revision": "v12",
  "source": "documents_api"
}
```

Tùy chính sách quyền riêng tư, log có thể ghi resource reference đã giảm thiểu, không ghi nội dung tài liệu. **Không log password, JWT, refresh token, API key hoặc dữ liệu nhạy cảm thô.** Các event nhạy cảm như cấp/thu hồi role, đổi policy, tạo export và sử dụng quyền quản trị cần audit riêng, bảo vệ khỏi sửa/xóa trái phép.

Các tín hiệu giám sát liên quan abuse case:

- Một actor liên tục bị từ chối với nhiều resource ID hoặc tenant khác nhau.
- Một actor thử cấp role đặc quyền hoặc thay policy ngoài phạm vi.
- Job export đọc nhiều item bị từ chối, hoặc download output bằng principal khác người được cấp.
- Decision `ALLOW` bất thường sau sự kiện revoke role/ACL.
- Tỷ lệ lỗi `Indeterminate` tăng và endpoint vẫn hoàn thành thao tác.
- Quyền truy cập audit bị thay đổi hoặc có nỗ lực xóa/sửa dấu vết.

Một lần `403` đơn lẻ không chứng minh hành vi ác ý; xác định abuse cần đặt trong chuỗi sự kiện và ngữ cảnh. Hệ thống cảnh báo cũng phải bảo đảm chính sách phân quyền đọc log theo tenant, tránh biến công cụ điều tra thành nơi rò thông tin.

## 10. Bài tập thực hành: xây abuse case từ use case

Ứng dụng giả định có:

- Tenant `t_red` gồm hai dự án `p_1`, `p_2`; tenant `t_blue` là khách hàng khác.
- User `u_dev` có role `project_editor` tại `t_red/p_1`, không có quyền tại `p_2` hoặc `t_blue`.
- User `u_mgr` có quyền mời thành viên và cấp `project_viewer` ở `p_1`; không có quyền cấp `tenant_owner`.
- API `GET /documents/{id}`, `PATCH /documents/{id}`, `POST /exports`, `POST /role-assignments`.
- Worker xuất dữ liệu chạy với service credential có khả năng đọc nhiều dự án.

### Yêu cầu

1. Viết abuse case nếu `u_dev` đổi `documentId` từ tài liệu `p_1` sang tài liệu `p_2`.
2. Viết abuse case nếu `u_mgr` gửi yêu cầu tự cấp `tenant_owner`.
3. Viết abuse case nếu `u_dev` tạo export job chứa tài liệu của `t_blue` và worker đọc theo danh sách ID mà không phân quyền.
4. Với mỗi case, nêu **actor – action – resource – context**, tài sản bị đe dọa, bất biến, nơi thực thi kiểm soát và ít nhất một negative test.
5. Chỉ ra audit event cần có để điều tra nếu một yêu cầu bị từ chối.

### Gợi ý đáp án

**Trường hợp 1 — BOLA trong cùng tenant:** actor là `u_dev`; action `document:read` hoặc `document:update`; resource thuộc `p_2`; context là session hợp lệ nhưng thiếu role/ACL trên `p_2`. Bất biến: quyền của `p_1` không dùng cho `p_2`. API/service kiểm tra tài nguyên thực và scope; negative test xác minh không đọc/sửa tài liệu `p_2`.

**Trường hợp 2 — tự leo thang đặc quyền:** actor `u_mgr`, action `role_assignment.grant`, target là chính actor, role yêu cầu `tenant_owner`, scope `t_red`. Bất biến: quyền mời thành viên/cấp `project_viewer` không cấp quyền tạo `tenant_owner`. PEP/service phải xét role cụ thể, scope, actor/target và quy tắc self-grant; negative test xác nhận DB không tạo assignment.

**Trường hợp 3 — confused deputy qua worker:** actor `u_dev`, action `report:export` hoặc `document:export`, resource nằm ở `t_blue`, context là job của `t_red` do actor gửi. Bất biến: service credential không cho phép worker xuất dữ liệu ngoài quyền đã ủy nhiệm cho job. Worker phải kiểm tra từng item/tenant tại thời điểm thực thi và kết quả download phải có authorization riêng; negative test xác nhận file xuất không chứa dữ liệu `t_blue`.

Với cả ba case, audit nên ghi actor, tenant, action, resource reference được phép lưu, outcome, reason code, thời điểm, request/job ID và policy revision. Không dùng log chứa thông tin bí mật làm bằng chứng.

## 11. Checklist khi review một abuse case

Trước khi đóng case, xác minh:

- **Phạm vi:** đã nhận diện đầy đủ tài sản, tác nhân, use case, entry point và đường xử lý nền?
- **Quyền:** có mô tả rõ subject, action, resource, tenant/scope và context không?
- **Giả định:** đã nêu điều kiện tiên quyết và ranh giới tin cậy bị thử thách?
- **Bất biến:** có thể viết thành test tự động để kiểm chứng quyền thực tế?
- **Kiểm soát:** có enforcement tại API/service/data layer/worker phù hợp, cùng default deny khi không xác định?
- **Thay đổi quyền:** có xét role/ACL/policy thay đổi, caching và TOCTOU?
- **Kiểm thử:** có cả positive và negative test, bao gồm dữ liệu trả về và side effect?
- **Audit:** có đủ chứng cứ điều tra và không lộ token/dữ liệu bí mật?
- **Theo dõi:** có owner, mức rủi ro, kết quả kiểm thử và điều kiện mở lại case?

## 12. Ghi nhớ

Một **abuse case** giúp biến mục tiêu của tác nhân lạm dụng thành **bất biến phân quyền, điểm kiểm soát và bài kiểm thử có thể chứng minh**. Tài liệu tốt cần làm rõ ai đang thao tác, thao tác gì, trên tài nguyên nào, trong tenant/scope/ngữ cảnh nào và tại sao quyền đó không được phép. Với hệ thống phân quyền, các đường truy cập chéo đối tượng/tenant, tự cấp vai trò, job nền dùng đặc quyền rộng và quyền cache đã cũ đều đáng được mô hình hóa. Để giảm rủi ro, server phải kiểm tra quyết định trên tài nguyên thực, thực thi đúng policy và obligations, ghi audit cần thiết, và kiểm thử mọi đường thực thi có thể làm thay đổi quyền hoặc tiết lộ dữ liệu.
