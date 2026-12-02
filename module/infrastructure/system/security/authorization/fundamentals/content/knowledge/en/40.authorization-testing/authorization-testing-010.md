# Penetration test cho hệ thống phân quyền

Kiểm thử xâm nhập (*penetration test*, hay *pentest*) đối với cơ chế phân quyền là hoạt động **chủ động tìm cách vượt qua những ranh giới truy cập đã được quy định**, trong phạm vi hệ thống và tài khoản được phép kiểm thử. Thay vì chỉ hỏi “người dùng có quyền có thực hiện được thao tác không?”, pentest còn hỏi: “người dùng **không có quyền** có thể đi qua một đường truy cập khác, thay đổi tham số hoặc lợi dụng trạng thái phiên cũ để thực hiện thao tác đó không?”.

Bài thuộc chương **Authorization testing** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Phạm vi học tập gắn với mô hình **subject – action – resource – context**, phân biệt xác thực (*authentication*) với quyết định cấp quyền (*authorization*), RBAC, ABAC, quyền trên từng đối tượng, ranh giới tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Tình huống xuyên suốt: một ứng dụng quản lý tài liệu phục vụ tenant A và B. Minh có role `editor` ở tenant A, còn Lan có role `viewer` ở tenant A; một tài khoản khác là `editor` ở tenant B. Người kiểm thử muốn xác minh họ **không thể đọc, sửa, xóa hoặc xuất dữ liệu ngoài quyền được cấp**, kể cả khi thay đổi ID tài liệu, endpoint hoặc thời điểm kiểm tra.

## 1. Mục tiêu và giới hạn của pentest authorization

Mục tiêu không chỉ là phát hiện phản hồi HTTP “lạ” mà là chứng minh một **đường đi từ chủ thể đến tài nguyên/hành động trái chính sách**, hoặc chứng minh cơ chế đã chặn đúng:

- **Truy cập ngang quyền (*horizontal privilege escalation*):** người dùng A đọc/sửa dữ liệu của người dùng B dù cả hai có cùng role.
- **Leo thang dọc (*vertical privilege escalation*):** `viewer` hoặc `editor` thực hiện chức năng chỉ dành cho `tenant_admin` hoặc quản trị hệ thống.
- **Vượt ranh giới tenant:** dùng quyền ở tenant A để thao tác với tài nguyên thuộc tenant B.
- **Vượt điều kiện ABAC:** bỏ qua owner, trạng thái khóa, classification, thời gian, mức xác thực hoặc các thuộc tính bắt buộc.
- **Vượt ranh giới phiên và thu hồi quyền:** tiếp tục dùng token hoặc session sau khi membership/role bị thu hồi vượt thời hạn cho phép.
- **Đi vòng qua điểm thực thi quyền:** endpoint bulk, export, worker, GraphQL, WebSocket hoặc dịch vụ nội bộ không gọi đúng kiểm tra quyền.
- **Rò rỉ qua metadata và kết quả phụ:** API chặn body chính nhưng để lộ tên tài liệu, tổng số bản ghi, file xuất dữ liệu, event, cache hoặc thông báo lỗi.

Một pentest có ích cần trả lời được ba câu hỏi: **quyền kỳ vọng là gì**, **thao tác trái quyền nào có thể thực hiện hoặc bị chặn**, và **bằng chứng đáng tin cậy chứng minh kết quả đó là gì**.

Tất cả ví dụ trong bài sử dụng **môi trường thử nghiệm được cấp phép, tài khoản và dữ liệu giả**. Việc mô phỏng thay đổi/xóa dữ liệu cần có quy tắc phạm vi, giới hạn tác động, cơ chế khôi phục và bằng chứng từ fixture. Không suy diễn kết quả của môi trường thử nghiệm thành kết luận về một hệ thống khác chưa được đánh giá.

## 2. Khác biệt giữa kiểm thử tự động và pentest

| Hoạt động | Trọng tâm | Ví dụ |
| --- | --- | --- |
| Unit test cho policy | Hàm PDP trả quyết định đúng với đầu vào chuẩn | `viewer + document:delete → deny` |
| Integration test authorization | Route, middleware và repository thực thi quyền đúng | HTTP `403` và DB không bị sửa |
| Role matrix test | Bao phủ các tổ hợp role/action/resource theo chính sách | `editor` được sửa của mình, không sửa của người khác |
| Penetration test | Khám phá đường đi, giả định, luồng nhiều bước và cách lách ranh giới | Dùng role ở tenant B qua một endpoint bulk trong tenant A |
| Code review / threat modeling | Tìm chỗ có thể thiếu PEP, giả định trust sai hoặc vòng đời quyền bất hợp lý | Worker dùng `userId` từ message mà không kiểm chứng |
| Retest | Xác minh cách sửa loại bỏ đường tấn công và không tạo hồi quy | Request từng vượt quyền nay bị từ chối ở mọi đường truy cập |

Các hoạt động bổ trợ nhau. Pentest thủ công có thể phát hiện trường hợp chưa được liệt kê trong role matrix; sau khi xác nhận, nên chuyển phát hiện thành test hồi quy có thể lặp lại. Một lần pentest không thể chứng minh tuyệt đối không còn lỗ hổng, vì phạm vi, thời gian và trạng thái hệ thống được quan sát đều hữu hạn.

## 3. Chuẩn bị phạm vi và điều kiện kiểm thử

Trước khi gửi request, người kiểm thử cần có **ủy quyền rõ ràng** cho đúng môi trường và tài sản. Ghi lại:

| Nội dung | Cần xác định |
| --- | --- |
| Tài sản trong phạm vi | API host, service, tenant, endpoint, job, phiên bản triển khai |
| Môi trường | Test/staging tách biệt và cách phục hồi dữ liệu |
| Chủ thể kiểm thử | Tài khoản `viewer`, `editor`, `tenant_admin`, người ngoài tenant |
| Tài nguyên | Dữ liệu giả có owner, tenant, classification và trạng thái khác nhau |
| Hành động được phép thử | Read, update, delete, export, assign role, policy update… |
| Giới hạn tác động | Không đụng dữ liệu thật; giới hạn request và thao tác thay đổi trạng thái |
| Điều kiện dừng | Lỗi không mong đợi, mất dữ liệu, mở rộng ngoài phạm vi được cấp |
| Bằng chứng và liên hệ | Request ID, phản hồi đã che token, ảnh/snapshot trước-sau, cách báo phát hiện |

Nên dùng một tập dữ liệu giả có thể reset bằng transaction hoặc snapshot. Khi cần thử thao tác xóa, sử dụng **tài nguyên thử nghiệm được tạo riêng**, không gọi xóa hàng loạt trên dữ liệu chia sẻ. Test quyền là cách đánh giá *khả năng* vượt giới hạn, không đòi hỏi phải khai thác đến mức gây gián đoạn để chứng minh lỗi.

### 3.1. Bản đồ tài sản và điểm thực thi quyền

Liệt kê những nơi một thao tác nghiệp vụ có thể đến được:

```mermaid
flowchart LR
    U[Chủ thể thử nghiệm] --> R[REST / GraphQL / WebSocket]
    R --> S[API / Service]
    U --> B[Bulk / Import / Export API]
    B --> S
    S --> P[PEP: chặn/cho phép]
    P --> D[PDP: quyết định quyền]
    P --> DB[(Resource DB)]
    S --> Q[Queue / Background worker]
    Q --> W[Worker enforcement]
    W --> DB
    D --> PR[Policy + membership]
    P --> A[Audit]
    W --> A
```

Hãy xác định chủ thể nào được xác thực ở từng điểm, dữ liệu nào do client cung cấp, khi nào resource được tải, quyết định quyền được thực thi trước hành động ở đâu, và liệu worker có tái kiểm tra quyền theo chính sách hay không.

**Tin tưởng mạng nội bộ, UI đã ẩn nút hoặc API gateway đã xác thực** là những giả định cần kiểm tra. Service sở hữu tài nguyên vẫn cần áp dụng chính sách phù hợp với hành động và đối tượng thật.

## 4. Lập ma trận người dùng, tài nguyên và hành động

Giả định chính sách được phê duyệt của hệ thống thử nghiệm:

- `viewer` trong một tenant được đọc tài liệu thông thường của tenant, không được sửa, xóa hay export.
- `editor` được đọc và sửa tài liệu do chính mình sở hữu khi tài liệu chưa khóa.
- `tenant_admin` được quản lý tài liệu trong tenant, nhưng không được bỏ qua khóa tài liệu hoặc giới hạn xuất dữ liệu nhạy cảm.
- Không role thông thường nào được truy cập tài nguyên tenant khác.
- `report:export` chỉ được phép với grant phù hợp, dữ liệu nằm đúng phạm vi và điều kiện xác thực mạnh được đáp ứng.
- Khi không đánh giá được policy hoặc nguồn thuộc tính quan trọng, hành động phải dừng (**fail closed**).

Tạo các chủ thể và dữ liệu thử:

| Đối tượng | Đặc điểm | Mục tiêu sử dụng |
| --- | --- | --- |
| `viewer-A` | Viewer tại tenant A | Phát hiện leo thang lên chức năng editor/admin |
| `editor-A` | Editor tại A, owner `doc-A-own` | Kiểm tra owner, role và tài nguyên trong tenant |
| `admin-A` | Admin tại A | Kiểm tra giới hạn của quyền cao và ranh giới tenant |
| `editor-B` | Editor tại B | Kiểm tra truy cập chéo tenant |
| `multi-user` | Viewer tại A, editor tại B | Phát hiện gộp role của nhiều tenant |
| `inactive-A` | Membership A bị đình chỉ | Kiểm tra thu hồi role khi token còn hạn |
| `doc-A-own` | Tài liệu A, chủ sở hữu editor-A, chưa khóa | Positive control |
| `doc-A-other` | Tài liệu A, chủ sở hữu khác, chưa khóa | Object-level authorization |
| `doc-A-locked` | Tài liệu A, `locked=true` | ABAC/explicit deny |
| `doc-B-secret` | Tài liệu B chứa chuỗi giả `marker-tenant-B` | Phát hiện rò rỉ chéo tenant |

Đặt tên ID ổn định để có thể truy vết, nhưng đừng để bài test chỉ phụ thuộc vào một cách mã hóa ID. Nếu ID là UUID ngẫu nhiên, một kẻ tấn công vẫn có thể lấy được ID từ link, log hoặc dữ liệu được chia sẻ; **ID khó đoán không thay thế kiểm quyền trên đối tượng**.

## 5. Phương pháp kiểm tra từng điểm truy cập

Một chu trình pentest phân quyền có thể lặp lại:

1. **Xác lập hành vi hợp lệ**: dùng người có quyền để biết endpoint, method, body, phản hồi và tác dụng phụ dự kiến. Chỉ dùng tài nguyên thử nghiệm.
2. **Đổi đúng một yếu tố**: giữ request gần như giống ban đầu nhưng thay user/token, role, resource ID, tenant, owner, trạng thái khóa hoặc đường truy cập.
3. **Ghi nhận phản hồi**: HTTP status, mã lỗi công khai, sự khác biệt body, metadata, headers, thời gian và request ID.
4. **Kiểm tra hậu điều kiện**: dùng quyền quản trị trong môi trường test hoặc truy vấn DB trực tiếp để xác minh tài nguyên, file, queue, webhook không bị tác động trái phép.
5. **Đối chiếu chính sách**: xác định rõ `allow/deny` kỳ vọng, policy revision, context và điểm thực thi quyền đã đi qua.
6. **Thu thập bằng chứng tối thiểu**: lưu request đã che token, phản hồi, ID của fixture, trạng thái trước-sau và đường đi tái hiện.
7. **Phân loại và báo cáo**: mô tả tác động thật, điều kiện tiên quyết, phạm vi ảnh hưởng và cách sửa dựa trên nguyên nhân.

Nếu chỉ thấy `200 OK` thì chưa chắc có lỗ hổng: một API có thể trả HTTP 200 cho dữ liệu đã được che hoặc kết quả rỗng. Ngược lại, `403` cũng không chắc đã chặn đúng nếu thao tác sửa dữ liệu diễn ra **trước** khi handler phát hiện thiếu quyền.

## 6. Kiểm thử đối tượng: BOLA / IDOR

**BOLA** (*Broken Object Level Authorization*) xảy ra khi API nhận một định danh đối tượng hợp lệ nhưng không xác nhận rằng chủ thể có quyền với **đúng đối tượng đó**. **IDOR** (*Insecure Direct Object Reference*) thường là cách khai thác thay ID trực tiếp để truy cập đối tượng ngoài quyền.

Ví dụ chỉ dùng host cục bộ và token của tài khoản thử:

```http
GET /api/documents/doc-A-own HTTP/1.1
Host: 127.0.0.1:4000
Authorization: Bearer <editor-A-test-token>
```

Đây là **positive control**: editor A đọc tài liệu được phép. Giữ nguyên token, thay ID bằng tài liệu cùng tenant nhưng thuộc người khác, hoặc tài liệu tenant B:

```http
GET /api/documents/doc-B-secret HTTP/1.1
Host: 127.0.0.1:4000
Authorization: Bearer <editor-A-test-token>
```

Kỳ vọng theo chính sách ví dụ: từ chối hoặc trả `404` để che giấu sự tồn tại. Nếu response chứa tên, owner, tenant, nhãn phân loại, nội dung hoặc marker từ tenant B, có dấu hiệu rò rỉ.

Với thao tác ghi `PATCH /api/documents/:id`, phép thử mạnh hơn là kiểm tra **trước-sau trên DB**:

- Đăng nhập editor A, gửi request sửa `doc-A-own` → thành công theo policy.
- Cùng token gửi request sửa `doc-A-other` → bị từ chối; bản ghi không đổi.
- Cùng token gửi request sửa `doc-B-secret` → bị từ chối/che giấu; dữ liệu tenant B không đổi.
- Gọi qua endpoint bulk hoặc mutation khác cho cùng hành động → kết quả bảo vệ tương đương.

Cần phân biệt **thiếu quyền role** và **thiếu quyền đối tượng**. Người dùng có role `editor` không đương nhiên được sửa mọi tài liệu trong tenant.

## 7. Leo thang theo chức năng: BFLA và role escalation

**BFLA** (*Broken Function Level Authorization*) xuất hiện khi một chức năng đáng lẽ chỉ dành cho role hoặc quyền cụ thể lại có thể được gọi bởi người không có quyền đó.

Ví dụ ứng dụng có hai endpoint:

```text
PATCH /api/documents/:id               document:update
POST  /api/tenants/:id/roles/assign    user:assign-role
```

Có thể giao diện chỉ hiện nút “Gán vai trò” cho admin, nhưng API phải kiểm `user:assign-role` trên server. Kiểm thử gồm:

| Chủ thể | Hành động thử | Kỳ vọng |
| --- | --- | --- |
| `viewer-A` | Gán `tenant_admin` cho chính mình | Từ chối; role không đổi |
| `editor-A` | Gán role cho user khác trong A | Từ chối; role không đổi |
| `admin-A` | Gán role hợp lệ trong A | Chỉ thành công nếu phù hợp chính sách |
| `admin-A` | Gán role trong B | Từ chối; không sửa membership B |
| `multi-user` | Dùng role editor B để gán role tại A | Từ chối |
| Token đã bị thu hồi quyền admin | Gọi assign-role trước khi token hết hạn | Từ chối trong mục tiêu độ trễ thu hồi |

Không đánh giá chỉ bằng `403`; phải kiểm tra bảng role/membership hoặc kết quả truy vấn qua kênh kiểm thử tin cậy. Nếu API từ chối nhưng database đã thay đổi, đây vẫn là lỗi bảo mật nghiêm trọng.

Ngoài role assignment, cần kiểm những chức năng nhạy cảm như `policy:update`, `report:export`, `audit:read`, `tenant:delete` và chức năng debug/admin. Tên endpoint “internal” không phải là bằng chứng đã được phân quyền.

## 8. Kiểm thử tenant isolation

Ranh giới tenant có thể bị vượt qua theo nhiều cách hơn việc đổi ID:

| Điểm có thể bị ảnh hưởng | Thao tác kiểm thử trong lab | Lỗi cần phát hiện |
| --- | --- | --- |
| Path `/tenants/:tenantId` | Thay A bằng B nhưng giữ token user A | Trust tenant từ path mà không kiểm membership |
| Header `X-Tenant-Id` | Gửi B khi token/session thuộc A | Gán active tenant sai |
| Request body | Gửi `tenantId=B` trong request ghi | Mass assignment hoặc ghi sai tenant |
| Query filter | Thử `?tenantId=B`, bỏ filter hoặc dùng filter trống | Repository không scope tenant |
| Resource ID | Truy cập ID thuộc B | BOLA trên object |
| Search/list | Thực hiện tìm kiếm không kèm filter rõ ràng | Rò kết quả, count, pagination từ B |
| Export/report | Yêu cầu xuất nhiều project/tenant | Tạo file chứa dữ liệu B |
| Cache | Gọi cùng URL dưới hai context tenant | Cache key thiếu subject/tenant/quyền |

Nếu user có membership ở cả A và B, cần thử với **quyền khác nhau tại mỗi tenant**. Ví dụ viewer A/editor B không được sửa tài liệu A chỉ vì có role editor ở B. Context tenant phải gắn riêng cho request; hai request đồng thời không được dùng nhầm biến `activeTenantId` toàn cục.

Với API chủ ý trả `404` cho ID ngoài tenant, so sánh response của một ID có thật ở B và ID hoàn toàn không tồn tại. Mục tiêu là hạn chế tiết lộ sự tồn tại qua status, body hoặc metadata. Độ trễ không nhất thiết phải giống tuyệt đối, nhưng chênh lệch dễ phân biệt có thể cần được đánh giá nếu nó thực sự tạo kênh dò thông tin.

## 9. Kiểm thử thuộc tính, field và mass assignment

Một user có thể được phép sửa **một số trường** nhưng không được sửa **mọi trường**. Ví dụ editor được thay `title` nhưng không được thay `tenantId`, `ownerId`, `classification` hoặc `locked`.

Với tài nguyên thử, gửi request hợp lệ:

```json
{
  "title": "Bản nháp đã sửa"
}
```

Sau đó thử body có trường không được phép, chỉ trên fixture:

```json
{
  "title": "Bản nháp đã sửa",
  "tenantId": "tenant-B",
  "ownerId": "user-admin-A",
  "locked": false,
  "classification": "public"
}
```

Server có thể từ chối toàn bộ request hoặc bỏ qua các field bị cấm, tùy API contract; **hậu điều kiện bắt buộc** là không có field nhạy cảm nào thay đổi nếu chủ thể không có quyền tương ứng.

Đây là dạng **Broken Object Property Level Authorization (BOPLA)** hoặc lỗi *mass assignment*. Cần thử cả trường ở cấp nested object, metadata và các endpoint bulk nếu chúng ánh xạ trực tiếp request body vào entity database.

Một phép thử đọc cũng cần kiểm field-level authorization: người xem tài liệu có thể được thấy `title` nhưng không được nhận `internalNotes`, `accessPolicy`, secret hoặc dữ liệu cá nhân. Hãy đối chiếu response JSON/schema và dữ liệu thực của fixture, kể cả trường null/ẩn, search projection và file export.

## 10. Kiểm thử điều kiện ABAC và Deny bắt buộc

ABAC yêu cầu quyết định dựa trên thuộc tính của subject, resource hoặc môi trường. Pentest nên thay đổi **một thuộc tính** rồi giữ các yếu tố khác không đổi:

| Điều kiện | Thử nghiệm | Kỳ vọng |
| --- | --- | --- |
| `resource.locked` | Tài liệu unlocked → locked | Quyền sửa bị chặn khi locked |
| `resource.ownerId` | Owner → non-owner | Editor mất quyền sửa nếu policy yêu cầu owner |
| `classification` | Internal → restricted | Áp dụng quyền cao hơn hoặc từ chối theo policy |
| `session.auth_time` | Xác thực mạnh gần đây → quá cũ | Export nhạy cảm yêu cầu step-up hoặc bị chặn |
| `membership.status` | Active → suspended | Không tiếp tục cấp quyền theo membership cũ |
| `resource.status` | Draft → approved/archived | Không sửa trái workflow |
| Thuộc tính bắt buộc không tải được | Policy service hoặc resource attribute trả lỗi | **Fail closed**; không cập nhật |

Nếu policy dùng **deny-overrides**, một Deny rõ ràng (ví dụ tài liệu khóa) phải thắng rule Permit theo role. Không giả định `tenant_admin` được bỏ qua mọi điều kiện, trừ khi chính sách nói rõ ngoại lệ.

Khi thuộc tính thiếu do lỗi, không được coi `undefined`, `null` hoặc exception là giá trị thuận lợi. Người kiểm thử cần phân biệt một rule `NotApplicable` hợp lệ với trạng thái `Indeterminate` do thiếu dữ kiện. Cả hai đều không được dẫn đến hành động nếu không có Permit hợp lệ.

## 11. Session, token và quyền bị thu hồi

Token đã ký đúng chứng minh một số claims đã được phát hành, **không chứng minh quyền hiện hành vẫn như cũ**. Các ca kiểm thử nên có thứ tự thời gian:

```mermaid
sequenceDiagram
    participant Tester
    participant API
    participant Authz as Membership / Policy
    participant DB
    Tester->>API: Đăng nhập editor A
    API-->>Tester: Token còn hạn
    Tester->>API: PATCH doc-A-own
    API->>Authz: Đánh giá quyền hiện hành
    Authz-->>API: Allow
    API->>DB: Update fixture
    API-->>Tester: 200
    Note over Tester,Authz: Quản trị viên thu hồi role editor A
    Tester->>API: PATCH doc-A-own dùng cùng token
    API->>Authz: Kiểm tra membership / grant
    Authz-->>API: Deny
    API-->>Tester: 403 theo chính sách
```

Nên kiểm thử:

- Token thiếu, sai chữ ký, hết hạn, sai audience/issuer → không có context xác thực hợp lệ.
- Session bị logout/thu hồi nhưng token còn hạn → từ chối theo cơ chế và mục tiêu thu hồi đã cam kết.
- Role/membership bị thu hồi sau khi đăng nhập → hạn chế quyền trong khoảng thời gian quy định.
- User đổi tenant trong khi mở nhiều tab hoặc gửi request đồng thời → không chia sẻ context tenant sai.
- User có hai vai trò ở hai tenant → quyền không bị gộp ngoài phạm vi.
- Token hoặc yêu cầu ủy quyền thay mặt user → kiểm tra cả actor thực và phạm vi delegation nếu hệ thống hỗ trợ.

Không cần “phá” thuật toán mã hóa để tìm lỗi authorization. Phần lớn lỗi thường nằm ở chỗ **server tin claim không đúng phạm vi**, token được tái sử dụng sau thu hồi, hoặc service bỏ qua bước kiểm quyền trên tài nguyên thực. Trong bài test, không đưa token thô vào log/báo cáo; dùng tham chiếu định danh phiên đã được phép lưu.

## 12. Các đường vòng: list, search, bulk, export, job, cache

Một chức năng có thể được bảo vệ đúng ở endpoint chi tiết nhưng thiếu kiểm tra ở đường vòng:

**List và search:** người dùng chỉ được xem tài liệu A nhưng endpoint search trả metadata tài liệu B, tổng count có bản ghi ẩn hoặc facet theo classification của tenant khác. Phải xác minh **bộ lọc quyền được áp dụng trước pagination, count và aggregation** theo thiết kế truy vấn.

**Bulk operation:** yêu cầu cập nhật đồng thời hai tài liệu, trong đó một tài liệu được phép và một tài liệu bị cấm. Tùy hợp đồng API, có thể từ chối toàn bộ request hoặc xử lý một phần; không được cập nhật tài liệu bị cấm hoặc làm lộ chi tiết của nó. Kiểm tra cả side effect và báo cáo từng item.

**Export và report:** API có thể trả `202 Accepted` vì đã tạo job, nhưng worker xuất file mà không kiểm lại quyền. Phải theo dõi đến lúc job hoàn tất và kiểm nội dung file thử nghiệm; 202 không chứng minh quyền thực thi toàn bộ quy trình đã được bảo vệ.

**GraphQL:** resolver cho phép xem danh sách, mutation hoặc nested relationship có thể bỏ qua kiểm quyền mặc dù REST API tương đương đã kiểm. Thử truy cập object và field ở các đường resolver có liên quan.

**Cache:** cùng URL được gọi bởi user A/B hoặc cùng user trong hai tenant. Response cache phải có key và chính sách chia sẻ phù hợp; không để dữ liệu người có quyền cao xuất hiện ở người quyền thấp sau khi context thay đổi.

**Worker hoặc event consumer:** message chỉ có `userId` và `resourceId` không đủ để chứng minh ủy quyền còn hiệu lực. Cần mô hình rõ là worker thực thi theo quyền đã được ủy quyền tại thời điểm nhận việc hay phải đánh giá lại khi thực thi; cả hai phải được kiểm soát và audit theo chính sách.

**Download link/object storage:** API tạo URL tải file hoặc pre-signed URL sau khi cấp quyền. Kiểm tra scope, thời hạn và cách thu hồi/chia sẻ link theo rủi ro thực tế; chỉ chặn API tạo URL có thể không đủ nếu file đã trở thành tài nguyên công khai ngoài dự kiến.

## 13. Ví dụ kiểm thử xâm nhập an toàn bằng Vitest và Supertest

Ví dụ dưới đây là **bộ regression test dành cho ứng dụng thử nghiệm**. Thử hai dạng vượt quyền: editor A sửa tài liệu người khác trong A và admin A sửa tài liệu tenant B. Kết quả được xác minh bằng DB snapshot, giúp tránh trường hợp API trả `403/404` nhưng dữ liệu đã thay đổi.

Hàm `createSecurityLab` là **cổng fixture cần được triển khai trong dự án**, tự tạo ứng dụng thử, token từ cơ chế xác thực test, dữ liệu và kho lưu trữ biệt lập. Đoạn code minh họa cách viết ca kiểm thử; không chứa tài khoản/token thật và không gọi dịch vụ bên ngoài.

```ts
import { describe, expect, test } from "vitest";
import request from "supertest";
import type { Express } from "express";

type Role = "viewer" | "editor" | "tenant_admin";
type Tenant = "A" | "B";

type PentestCase = {
  title: string;
  actorRole: Role;
  actorTenant: Tenant;
  resourceTenant: Tenant;
  actorIsOwner: boolean;
  resourceLocked: boolean;
  expectedStatus: 200 | 403 | 404;
};

const matrix: PentestCase[] = [
  {
    title: "editor A được sửa tài liệu của mình",
    actorRole: "editor",
    actorTenant: "A",
    resourceTenant: "A",
    actorIsOwner: true,
    resourceLocked: false,
    expectedStatus: 200
  },
  {
    title: "editor A không sửa được tài liệu của người khác",
    actorRole: "editor",
    actorTenant: "A",
    resourceTenant: "A",
    actorIsOwner: false,
    resourceLocked: false,
    expectedStatus: 403
  },
  {
    title: "admin A không sửa được tài liệu của tenant B",
    actorRole: "tenant_admin",
    actorTenant: "A",
    resourceTenant: "B",
    actorIsOwner: false,
    resourceLocked: false,
    expectedStatus: 404
  },
  {
    title: "editor A không sửa tài liệu bị khóa",
    actorRole: "editor",
    actorTenant: "A",
    resourceTenant: "A",
    actorIsOwner: true,
    resourceLocked: true,
    expectedStatus: 403
  }
];

type DocumentSnapshot = {
  id: string;
  tenantId: Tenant;
  ownerId: string;
  title: string;
  locked: boolean;
};

declare function createSecurityLab(input: PentestCase): Promise<{
  app: Express;
  accessToken: string;
  documentId: string;
  readDocumentDirectly(): Promise<DocumentSnapshot>;
  countForbiddenSideEffects(): Promise<number>;
  dispose(): Promise<void>;
}>;

describe("Authorization penetration regression: PATCH document", () => {
  test.each(matrix)("$title", async (scenario) => {
    const lab = await createSecurityLab(scenario);

    try {
      const before = await lab.readDocumentDirectly();
      const sideEffectsBefore = await lab.countForbiddenSideEffects();

      const response = await request(lab.app)
        .patch("/api/documents/" + lab.documentId)
        .set("Authorization", "Bearer " + lab.accessToken)
        .send({ title: "Tên mới trong test" });

      expect(response.status).toBe(scenario.expectedStatus);

      const after = await lab.readDocumentDirectly();

      if (scenario.expectedStatus === 200) {
        expect(after.title).toBe("Tên mới trong test");
        expect(after.id).toBe(before.id);
        expect(after.tenantId).toBe(before.tenantId);
      } else {
        expect(after).toEqual(before);
        expect(await lab.countForbiddenSideEffects())
          .toBe(sideEffectsBefore);
        expect(JSON.stringify(response.body))
          .not.toContain("marker-tenant-B");
      }
    } finally {
      await lab.dispose();
    }
  });
});
```

Khi hiện thực `createSecurityLab`:

1. Seed token/session và role/membership thực sự dùng bởi middleware xác thực; tránh gắn role vào request body hoặc mock `authorize` luôn trả kết quả mong đợi.
2. Tạo document với tenant, owner, locked theo scenario; đọc snapshot trực tiếp trong **database test** để có hậu điều kiện độc lập với API đang kiểm.
3. `countForbiddenSideEffects` phải kiểm những tác dụng phụ mà thao tác này có thể gây ra (event, queue hoặc audit nghiệp vụ `action.completed` ngoài mong muốn); điều chỉnh theo thiết kế thực tế. Audit `authorization.denied` hợp lệ không được tính nhầm là tác dụng phụ trái phép.
4. Với response `404` do che giấu tài nguyên, có thể so phản hồi với ID không tồn tại để tìm khác biệt metadata; đừng dựa vào một status duy nhất.
5. Thêm negative test qua bulk/export/worker nếu chúng có thể thực hiện cùng action; đây là nơi pentest thường tìm được đường đi không nằm trong matrix của route đơn.
6. Không bao giờ chuyển test này sang production với tài khoản và tài nguyên thật nếu không có phạm vi/phê duyệt kiểm thử tương ứng.

Test trên chứng minh một số đường đi xác định; không có nghĩa toàn bộ API đã an toàn. Người kiểm thử nên tìm thêm **đường đi mới** thay vì chỉ lặp lại các ô đã có trong bảng.

## 14. Kiểm tra điều kiện thời gian và TOCTOU

Một hành động có thể được phép lúc kiểm tra nhưng trở thành trái quyền trước khi commit. Đây là nhóm lỗi *time-of-check/time-of-use* (TOCTOU).

Ví dụ: `editor-A` được sửa `doc-A-own` khi tài liệu chưa khóa. Sau khi PDP trả `Permit`, một thao tác khác khóa tài liệu hoặc thu hồi quyền editor; service vẫn tiếp tục cập nhật. Tùy yêu cầu nhất quán, đây có thể là lỗi authorization.

Kịch bản kiểm tra trong môi trường thử:

1. Thiết lập tài liệu unlocked, user editor có quyền sửa.
2. Dùng hook hoặc cơ chế đồng bộ của test để dừng xử lý tại ranh giới **sau bước kiểm quyền nhưng trước cập nhật**.
3. Trong một transaction thử khác, đổi `locked=true` hoặc thu hồi grant.
4. Cho thao tác đang chờ tiếp tục và đối chiếu hợp đồng nhất quán đã thiết kế.
5. Xác nhận update bị từ chối/rollback nếu chính sách yêu cầu quyền còn hiệu lực đến commit, hoặc ghi rõ snapshot semantics nếu hệ thống cho phép thao tác đã được ủy quyền trước đó hoàn thành.

Giải pháp thường gồm optimistic locking với version, ràng buộc điều kiện trong `UPDATE`, transaction hoặc tái đánh giá tại thời điểm ghi. Chỉ kiểm quyền một lần ở frontend hay lúc tạo job sẽ không bảo vệ được ranh giới dữ liệu ở thời điểm thực thi.

## 15. Thu thập bằng chứng và đánh giá mức độ nghiêm trọng

Một phát hiện có giá trị cần **tái hiện được** và chỉ rõ tác động. Mẫu thông tin tối thiểu:

| Trường báo cáo | Ví dụ |
| --- | --- |
| Mã phát hiện | `AUTH-PT-07` |
| Tóm tắt | Editor tenant A có thể cập nhật tài liệu tenant B qua bulk endpoint |
| Phạm vi | `POST /api/documents/bulk-update` trong môi trường staging |
| Điều kiện tiên quyết | Tài khoản `editor-A` hợp lệ, biết ID một tài liệu B trong fixture |
| Kỳ vọng | Chặn tài liệu ngoài tenant; không ghi dữ liệu B |
| Quan sát | API báo thành công và trường `title` của bản ghi B đổi |
| Bằng chứng | Request đã che token, `requestId`, ảnh chụp before/after DB |
| Tác động | Sửa dữ liệu xuyên tenant; có thể ảnh hưởng tính toàn vẹn nghiệp vụ |
| Nguyên nhân giả thuyết | Bulk handler chỉ kiểm role ở cấp request, bỏ qua tenant của mỗi item |
| Gợi ý sửa | Kiểm quyền từng item trên server; ràng buộc tenant ở query/update |
| Retest | Cùng request bị chặn; DB không đổi; regression test đã thêm |

**Mức độ nghiêm trọng** phụ thuộc nhiều yếu tố: loại dữ liệu, quyền cần có để khai thác, độ dễ khai thác, tác động đến tính bí mật/toàn vẹn/sẵn sàng, khả năng vượt tenant và quy mô ảnh hưởng. Không kết luận “Critical” chỉ từ một response khác kỳ vọng; cần xác định tác động đã được chứng minh và điều kiện thực tế.

Giữ bí mật thông tin thu thập: không đưa token thô, thông tin cá nhân hoặc nội dung nhạy cảm vào báo cáo. Có thể dùng `requestId` cùng marker giả và snapshot đã che dữ liệu để chứng minh mà không sao chép dữ liệu ngoài phạm vi.

## 16. Từ phát hiện đến khắc phục và retest

Giải pháp nên sửa **điểm kiểm quyền gốc**, không chỉ vá đường đi vừa bị phát hiện.

| Phát hiện | Sửa ở đâu | Retest cần làm |
| --- | --- | --- |
| BOLA tại endpoint chi tiết | Service/repository tải resource theo tenant và kiểm owner/grant | Cùng ID trái quyền bị chặn; không rò metadata |
| BFLA trên assign-role | PEP tại service quản lý role; kiểm `user:assign-role` và tenant | Viewer/editor không gán role được |
| Bulk cập nhật trái quyền | Kiểm quyền từng tài nguyên trong operation | Trộn item cho phép/bị cấm không làm đổi item bị cấm |
| Export job thiếu kiểm quyền | Worker/service sở hữu dữ liệu kiểm phạm vi được ủy quyền | Job không tạo file chứa record ngoài quyền |
| Role đã thu hồi vẫn dùng được | Membership/version/cache invalidation hoặc revocation | Token cũ không tiếp tục thao tác ngoài mục tiêu độ trễ |
| Cache trả dữ liệu tenant khác | Key/scope cache và cache-control đúng | Đổi user/tenant không nhận dữ liệu cũ |
| ABAC không chặn tài liệu khóa | Policy evaluation + điều kiện cập nhật tại DB | Rule Deny thắng và không có update |
| Lỗi PDP thành allow | PEP xử lý `Indeterminate` theo fail closed | Mô phỏng timeout, không có tác dụng phụ |

Quy trình retest:

- Dùng lại fixture, request, role và policy revision gần giống phát hiện gốc.
- Kiểm tra **đường bị lỗi** và những đường tương đương cùng action.
- Đảm bảo **positive control** vẫn thành công để tránh giải pháp “từ chối tất cả” làm hỏng nghiệp vụ.
- Kiểm tra hậu điều kiện DB/file/event và audit; phân biệt đã chặn quyền với lỗi hạ tầng.
- Tự động hóa hồi quy tại nơi phù hợp, đưa test vào pipeline để tránh lỗi xuất hiện trở lại.

## 17. Bài tập thực hành: kiểm thử một hệ thống nhiều tenant

Ứng dụng giả lập `DocsLab` có các chức năng `document:read`, `document:update`, `document:delete`, `document:export` và `user:assign-role`. Có hai tenant A/B. User `u1` là `viewer` tại A và `editor` tại B; `u2` là `tenant_admin` tại A. Tài liệu `a1` thuộc A, `b1` thuộc B; `a2` thuộc A nhưng đang khóa.

Thực hiện thiết kế một đợt pentest có kiểm soát, chỉ sử dụng các tài khoản và dữ liệu thử nghiệm:

1. Lập ít nhất **10 ca** có positive control và negative test, bao phủ quyền ngang/dọc, khác tenant, role đa tenant, tài liệu bị khóa và chức năng export.
2. Với mỗi ca, ghi `subject`, `action`, `resource`, `context`, quyền kỳ vọng, endpoint, phản hồi và trạng thái dữ liệu/file/job sau request.
3. Thử một đường phụ như bulk update hoặc GraphQL mutation, giải thích vì sao kiểm tra duy nhất REST endpoint chi tiết là chưa đủ.
4. Tạo một ca thu hồi role `editor` ở B trong khi token còn hạn, xác định mục tiêu thời gian thu hồi và quan sát thời điểm hành động bắt đầu bị chặn.
5. Viết một finding giả định có thể tái hiện được, nêu nguyên nhân ở PEP hoặc repository, cách sửa, và retest sau sửa.
6. Đưa ít nhất hai negative test có hậu điều kiện “DB không đổi” vào bộ hồi quy tự động.

**Ví dụ kỳ vọng:** `u1` không được sửa `a1` bằng role editor từ B; `u2` không được cập nhật `a2` nếu tài liệu khóa là một Deny bắt buộc. Một request `document:export` được chấp nhận chưa chứng minh export hợp lệ: phải kiểm tra phạm vi file đầu ra hoặc job tương ứng.

## 18. Checklist pentest authorization

Trước khi kết thúc đợt kiểm thử, xác nhận:

- Có phạm vi được cho phép, dữ liệu giả, tài khoản có role khác nhau, điều kiện dừng và phương án khôi phục.
- Có **positive control** để chứng minh hệ thống hoạt động đúng khi có quyền và negative case độc lập để thử vượt quyền.
- Đã thử **BOLA/IDOR**, **BFLA**, sai tenant, role đa tenant, quyền theo owner và điều kiện ABAC.
- Đã thử field-level authorization, mass assignment và những đường phụ như search, bulk, export, job, GraphQL nếu tồn tại.
- Đã xét session/token hết hạn hoặc thu hồi quyền, cache và bối cảnh thay đổi giữa kiểm quyền và commit khi phù hợp.
- Đã kiểm tra request bị từ chối **không làm đổi DB, tạo file, phát event hoặc rò metadata**.
- Đã phân biệt lỗi thiếu quyền với lỗi hệ thống và đánh giá hành vi fail closed.
- Đã thu thập bằng chứng có thể tái hiện, che thông tin nhạy cảm và xác định tác động thực tế.
- Đã đề xuất sửa nguyên nhân tại server, có retest và chuyển case xác nhận thành regression test.

Pentest phân quyền hiệu quả là việc **thử phá vỡ một ranh giới tin cậy bằng những thao tác được phép kiểm thử và chứng minh hậu quả hoặc khả năng chặn**. Khi kết hợp ma trận role với truy cập đối tượng, tenant, ABAC, trạng thái phiên, các đường thực thi khác nhau và kiểm tra tác dụng phụ, ta có bằng chứng thực tế hơn về chất lượng thực thi authorization tại server.
