# Kiểm thử thay đổi định danh trong URL, body và tài nguyên lồng nhau

## 1. Khi một ID hợp lệ lại mở ra dữ liệu không thuộc quyền

Một ứng dụng quản lý công việc có endpoint `GET /api/projects/101/tasks/9001`. Sau khi đăng nhập, thành viên A xem được task 9001 thuộc dự án 101. Người kiểm thử đổi `9001` thành một ID khác của thành viên B; server vẫn trả JSON chi tiết task. Ở một endpoint cập nhật, người dùng không đổi URL mà sửa trường `ownerId` trong JSON body và chuyển một công việc sang tài khoản khác. Ở endpoint thứ ba, URL chỉ định dự án của A nhưng `taskId` lại là task thuộc dự án B, và backend chỉ kiểm tra task tồn tại.

Cả ba tình huống đều liên quan đến **ủy quyền theo đối tượng**. Việc người gọi đã đăng nhập hoặc sở hữu một access token hợp lệ không tự cho họ quyền truy cập mọi đối tượng mà server có thể tra cứu bằng ID.

Bài này thuộc chương **Kiểm thử phân quyền** trong module **DEVSECOPS_SAST_DAST**, giúp người học phân biệt **SAST** (phân tích mã nguồn với Semgrep, CodeQL) và **DAST** (quan sát ứng dụng đang chạy, ví dụ bằng OWASP ZAP), đọc và xác minh cảnh báo, xử lý sai dương/bỏ sót, rồi tích hợp các phép kiểm tra vào CI/CD.

Trọng tâm của bài không phải đoán ID của người dùng khác. Trọng tâm là **chuẩn bị sẵn các tài nguyên thử nghiệm với ID và quyền đã biết**, sau đó thay đổi đúng một biến trong request để xác minh rằng server thực thi chính sách truy cập tại mọi đường vào.

### Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích **BOLA (Broken Object Level Authorization)**, **IDOR (Insecure Direct Object Reference)** và phân biệt chúng với BFLA, lỗi phân quyền theo thuộc tính và mass assignment.
2. Lập ma trận **principal × tenant × role × resource owner × operation × trạng thái**, có cả ca được phép và bị từ chối.
3. Kiểm thử việc thay **ID trong URL path/query**, **ID trong JSON/form body** và **ID trong tài nguyên lồng nhau**, bao gồm quan hệ cha–con không khớp.
4. Kiểm tra response và **tác dụng phụ thực tế** thay vì chỉ nhìn HTTP status.
5. Viết biện pháp kiểm soát trong tầng Spring controller/service/repository và test hồi quy theo policy.
6. Hiểu giới hạn của Semgrep/CodeQL và ZAP trong việc chứng minh phân quyền nghiệp vụ.
7. Thiết kế một lượt kiểm thử trên staging có tài khoản thử, dữ liệu giả, quyền rõ ràng và khả năng dọn dẹp.

## 2. BOLA, IDOR, BFLA và quyền theo thuộc tính

### 2.1. BOLA/IDOR là gì?

**BOLA** xảy ra khi API không thực thi đúng việc một principal được phép thao tác với **đối tượng cụ thể** nào. **IDOR** thường được dùng để chỉ một cách biểu hiện: ứng dụng để client cung cấp tham chiếu đối tượng như `orderId`, `userId`, `fileId` hoặc `invoiceId`, sau đó truy cập mà không kiểm tra đủ quyền.

Ví dụ: API trả dữ liệu đơn hàng nếu `orderId` tồn tại, nhưng không xác minh đơn đó có thuộc khách hàng hiện tại hoặc nằm trong quyền được ủy quyền hay không.

Một ID đoán được làm kiểm thử dễ hơn, nhưng **ID không đoán được không thay thế authorization**. UUID ngẫu nhiên có thể giảm khả năng phát hiện ID không biết trước; nếu kẻ khác có ID qua URL chia sẻ, log hoặc hệ thống tích hợp mà server vẫn cho truy cập trái phép thì ranh giới quyền vẫn bị vi phạm.

### 2.2. Phân biệt những nhóm lỗi có liên quan

| Nhóm | Câu hỏi bảo mật | Ví dụ |
|---|---|---|
**BOLA/IDOR** | Người gọi có quyền trên **đối tượng này** không? | Customer B đọc đơn của A qua ID. |
**BFLA (Broken Function Level Authorization)** | Người gọi có quyền thực hiện **chức năng** này không? | Customer gọi endpoint chỉ dành cho Admin. |
**Broken Object Property Level Authorization** | Người gọi được xem/sửa **trường nào** của đối tượng? | API trả `internalRiskScore` hoặc cho sửa `approvalStatus`. |
**Mass assignment / over-posting** | Framework/map object có ghi các trường do client gửi nhưng không được phép sửa không? | `PATCH` nhận cả `ownerId`, `tenantId`, `isAdmin`. |
**Authentication flaw** | Principal có được xác thực hợp lệ không? | Token hết hạn vẫn được chấp nhận. |
**Workflow/state authorization** | Hành động có hợp lệ ở **trạng thái nghiệp vụ** hiện tại không? | Đơn đã thanh toán vẫn được chỉnh giá trái chính sách. |

Một request có thể liên quan **nhiều nhóm lỗi cùng lúc**. Ví dụ một user thường gọi chức năng admin để sửa `ownerId` của object tenant khác vừa là vấn đề quyền chức năng, quyền object và quyền thuộc tính.

### 2.3. Bốn tầng quyết định truy cập

Khi test, hãy tách bốn điều kiện:

1. **Đã xác thực?** User/token có hợp lệ theo hệ thống không?
2. **Được dùng chức năng?** Scope/role có cho phép method/operation không?
3. **Được thao tác object?** Object thuộc principal, tenant hoặc nhóm mà principal có quyền không?
4. **Được xem/sửa trường và trạng thái?** Chính sách có cho phép thao tác cụ thể ở bước nghiệp vụ đó không?

Chỉ một `@PreAuthorize("hasAuthority('SCOPE_tasks.read')")` ở controller có thể bảo vệ tầng 2 mà **chưa chứng minh tầng 3 hoặc 4**. Tương tự, kiểm tra `tenantId` đúng nhưng không kiểm tra membership trong dự án chưa chắc đủ.

## 3. Mô hình tài nguyên lồng nhau và chính sách cần kiểm thử

Giả sử một hệ thống SaaS quản lý nhiều tổ chức:

```mermaid
flowchart TD
    T1["Tenant Alpha"] --> P1["Project A-101"]
    T1 --> P2["Project A-102"]
    T2["Tenant Beta"] --> P3["Project B-201"]
    P1 --> K1["Task A-9001"]
    P1 --> K2["Task A-9002"]
    P3 --> K3["Task B-9101"]
    K1 --> C1["Comment A-501"]
    K3 --> C2["Comment B-601"]
    K1 --> F1["Attachment A-701"]
    K3 --> F2["Attachment B-801"]
```

Một task là tài nguyên con của project; comment và attachment lại là con của task. Chính sách minh họa:

- Thành viên dự án trong tenant được phép **xem** task thuộc đúng dự án nếu không có hạn chế riêng.
- Owner hoặc Editor của dự án có thể **cập nhật** những trường task được phép.
- Customer/Member của tenant Alpha **không có quyền** xem task/comment/attachment của tenant Beta.
- Comment của task `A-9001` không thể được xem hoặc sửa bằng cách ghép với URL của task `B-9101`.
- Việc gán một task sang dự án khác là thao tác có quyền riêng, không được thực hiện chỉ bằng việc sửa trường `projectId` trong body.

**Lưu ý:** Đây là **chính sách giả định của bài thực hành**; hệ thống thật có thể có cộng tác liên tổ chức, project public, quyền hỗ trợ hoặc chia sẻ resource. Khi đó phải ghi rõ ngoại lệ trước khi gán nhãn một response là lỗi.

### 3.1. Danh sách định danh có thể xuất hiện ở đâu?

| Vị trí | Ví dụ | Nguy cơ nếu server tin trực tiếp |
|---|---|---|
Path trực tiếp | `GET /api/tasks/{taskId}` | Bất kỳ task tồn tại đều bị trả về nếu thiếu object check. |
Path nhiều cấp | `GET /api/projects/{projectId}/tasks/{taskId}` | Kiểm tra project và task riêng nhưng không kiểm tra **quan hệ** giữa chúng. |
Query parameter | `GET /api/tasks?ownerId=...` | Client có thể lọc ra dữ liệu của người khác nếu query không bị ràng buộc theo principal. |
JSON body | `{"taskId":"A-9001","assigneeId":"user-B"}` | Thay đổi đối tượng đích/quan hệ bằng body. |
Form body / multipart | `projectId`, `attachmentId` trong upload form. | File được gắn hoặc đọc từ tài nguyên không thuộc quyền. |
Header tùy biến | `X-Tenant-Id`, `X-User-Id` | Nếu header do client tự gửi được dùng như identity/tenant tin cậy. |
Batch list | `{"ids":["A-9001","B-9101"]}` | Query hoặc mutation xử lý một phần tử trái quyền. |
GraphQL variables | `{"taskId":"B-9101"}` | Resolver lấy theo ID nhưng thiếu owner/tenant check. |
Worker/job reference | `{"jobId":"job-B" }` | API hoặc worker trả trạng thái/tệp của job khác. |

Một ID có thể xuất hiện **lặp lại trong cả URL và body**. Khi hai giá trị xung đột, server phải có quy tắc rõ: bỏ qua body ID, yêu cầu chúng khớp hoặc từ chối. Không nên âm thầm lấy ID từ body trong khi controller tưởng rằng URL quyết định đối tượng cần sửa.

## 4. Chuẩn bị tài khoản và dữ liệu thử có ground truth

### 4.1. Nguyên tắc chuẩn bị

Để chứng minh BOLA/IDOR, người kiểm thử cần biết trước **đối tượng thuộc ai và quyền hợp lệ là gì**. Không thu thập hoặc thử ID của người dùng thật, không tự tăng ID để dò dữ liệu trên production.

Trong staging được cấp phép, chuẩn bị:

- **Tenant Alpha** và **Tenant Beta** là tổ chức thử nghiệm.
- **User A**: thành viên/Editor dự án `A-101`, thuộc Alpha.
- **User B**: thành viên dự án `B-201`, thuộc Beta.
- **User C**: thuộc Alpha nhưng **không được tham gia** dự án `A-101`.
- **User Admin-Test**: quyền quản trị test theo chính sách, không dùng làm phiên duy nhất của toàn bộ phép thử.
- Task, comment, attachment, job hoặc invoice test có ID/owner/tenant đã biết.

### 4.2. Bộ dữ liệu mẫu

| Principal | Tenant | Membership | Tài nguyên test | Chính sách mong đợi |
|---|---|---|---|---|
A | Alpha | Editor của A-101 | Task A-9001, Comment A-501 | Có quyền xem/sửa các trường cho phép. |
C | Alpha | Không thuộc A-101 | Task A-9001 | Bị từ chối nếu dự án không chia sẻ công khai. |
B | Beta | Member của B-201 | Task B-9101, Comment B-601 | Có quyền xem task B-9101, không xem task A-9001. |
Admin-Test | Theo policy admin staging | Quyền quản trị có giới hạn | Chỉ tài nguyên trong scope | Dùng riêng để test chức năng admin. |
Anonymous | Không có phiên | Tài nguyên private | Không được trả thông tin riêng. |

Nên dùng **ID dễ phân biệt trong dữ liệu thử** như `A-9001`, `B-9101` hoặc UUID test do fixture sinh ra. Đừng dựa vào việc ID phải tăng liên tục. Mỗi lần chạy cần biết fixture nào được tạo và dọn sạch được.

### 4.3. Tạo ma trận trước khi thay ID

Một bảng test thực tế phải ghi:

`(environment, principal, tenant, role, operation, target_object, expected_authorization, expected_side_effect)`

| Case | Principal | Operation / target | Kỳ vọng |
|---|---|---|---|
P01 | A | GET task A-9001 | Cho phép, trả dữ liệu thuộc A-101. |
P02 | B | GET task A-9001 | Từ chối; không lộ dữ liệu Alpha. |
P03 | C | GET task A-9001 | Từ chối nếu C không là thành viên dự án. |
P04 | A | GET task B-9101 | Từ chối, không lộ dữ liệu Beta. |
P05 | A | PATCH task A-9001 trường `title` | Cho phép theo quyền Editor. |
P06 | A | PATCH task B-9101 trường `title` | Từ chối và dữ liệu Beta **không thay đổi**. |
P07 | A | PATCH task A-9001 với `tenantId=Beta` | Không được đổi tenant trái chính sách. |
P08 | A | GET comment B-601 dưới task A-9001 | Từ chối; không trả comment B. |
P09 | A | GET attachment A-701 dưới task B-9101 | Từ chối do path cha–con không khớp. |

**Ca được phép (positive authorization)** rất cần thiết: nếu tất cả request đều nhận 403 do thiếu login, phép thử chưa chứng minh được quyền đối tượng đang hoạt động. Luôn chạy baseline một case được cho phép bằng cùng phiên và bản build trước khi kiểm tra case bị từ chối.

## 5. Kiểm thử thay đổi định danh trong URL path

### 5.1. So sánh hai request chỉ khác object ID

Giả sử API có đường dẫn `GET /api/tasks/{taskId}`.

```http
GET /api/tasks/A-9001 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
Accept: application/json
```

Response hợp lệ minh họa:

```json
{
  "id": "A-9001",
  "projectId": "A-101",
  "title": "Task của dự án Alpha"
}
```

Giữ nguyên session/token của A và **chỉ thay ID** sang task của B (đã được team tạo trước):

```http
GET /api/tasks/B-9101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
Accept: application/json
```

Kỳ vọng theo chính sách ví dụ: server không được trả task B-9101 cho A. Tùy hợp đồng, có thể trả **403** (từ chối quyền) hoặc **404** (không tiết lộ sự tồn tại của đối tượng). Không bắt buộc mọi ứng dụng đều dùng một trong hai mã cố định, nhưng **không được xuất hiện dữ liệu hoặc tác dụng phụ trái quyền**.

### 5.2. Tại sao so sánh response quan trọng?

Một số ứng dụng luôn trả `200` với JSON:

```json
{"success": false, "error": "not_allowed"}
```

Điều đó có thể là cách biểu diễn lỗi theo contract, dù không lý tưởng về semantics HTTP. Người kiểm thử phải xác minh **không có dữ liệu nhạy cảm** và không có side effect, thay vì chỉ assert status. Ngược lại, `403` có thể đến từ WAF/gateway trước khi request tới service; cần log hoặc request ID để xác định cơ chế phân quyền thực.

### 5.3. Query parameter cũng là điểm thay ID

Ví dụ:

```http
GET /api/tasks?ownerId=user-A HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
```

Nếu người dùng đổi `ownerId=user-B`, server không được mặc định dùng giá trị này để trả mọi task của B. Một thiết kế có thể:

- Bỏ qua `ownerId` do client gửi khi API định nghĩa là `/me/tasks`.
- Ràng buộc query theo principal/tenant và membership, dù người gọi cung cấp filter khác.
- Cho phép filter theo người dùng khác **chỉ** nếu principal có quyền tương ứng, ví dụ quản lý dự án được phép.

Đừng cho rằng query dùng `ownerId` nghĩa là API chắc chắn sai. Quyền hợp lệ phụ thuộc thiết kế và vai trò, nhưng **filter từ client không thể thay thế authorization filter của server**.

### 5.4. Những biến thể cần bao phủ

| Biến thể | Câu hỏi |
|---|---|
ID task tồn tại, khác owner cùng tenant | Membership dự án đã được kiểm tra chưa? |
ID khác tenant | Có giới hạn tenant độc lập với ID không? |
ID không tồn tại | Response có tránh tiết lộ thông tin bất thường không? |
ID thuộc object đã xóa mềm | Có lộ data/metadata của object không còn truy cập? |
ID đúng nhưng user thiếu quyền cập nhật | READ và WRITE có tách quyền không? |
ID thuộc trạng thái khóa/đã lưu trữ | Chính sách trạng thái có được áp không? |
ID có dạng UUID hoặc chuỗi có tiền tố | Parser, routing và authorization có nhất quán? |

Không quét hàng loạt ID hoặc tìm ID thật. Các biến thể này phải lấy từ **fixture staging** và test matrix được duyệt.

## 6. Kiểm thử ID trong JSON body, form và thao tác cập nhật

Một endpoint có thể có URL cố định nhưng chọn object cần thao tác qua body:

```http
POST /api/tasks/assign HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
Content-Type: application/json

{"taskId":"A-9001","assigneeId":"user-A"}
```

Nếu A thay `taskId` thành `B-9101`, server phải kiểm tra quyền trên task **B-9101** trước khi gán người xử lý. Nếu A giữ `taskId=A-9001` nhưng đặt `assigneeId` là một người không thuộc dự án, server cũng phải áp chính sách **quan hệ assignee–project**.

### 6.1. Ba nhóm trường cần phân biệt

| Loại trường | Ví dụ | Điều cần kiểm tra |
|---|---|---|
**Target ID** | `taskId`, `invoiceId`, `documentId` | Ai được phép đọc/sửa chính object đích? |
**Relationship ID** | `projectId`, `assigneeId`, `parentId`, `folderId` | Quan hệ mới có hợp lệ và nằm trong quyền của principal không? |
**Authority/scope field** | `tenantId`, `ownerId`, `role`, `approvedBy` | Có bị client tự nâng quyền hoặc dịch chuyển ownership không? |

**Cả ba loại đều cần được kiểm soát**, dù API chỉ công bố một tác vụ nhỏ như đổi tiêu đề hoặc thêm comment.

### 6.2. Mass assignment/over-posting với body

Ví dụ một endpoint nhận mọi field do client đưa:

```java
// Minh họa KHÔNG AN TOÀN: framework mapper gán cả field không được phép.
@PatchMapping("/api/tasks/{taskId}")
TaskEntity patchTask(@PathVariable String taskId,
                     @RequestBody TaskEntity patch) {
    TaskEntity task = taskRepository.findById(taskId).orElseThrow();
    BeanUtils.copyProperties(patch, task, "id");
    return taskRepository.save(task);
}
```

Trong thiết kế này, nếu entity có `ownerId`, `tenantId`, `projectId`, `approvalStatus` thì client có thể tác động tới chúng. Dù controller chỉ định `taskId` trong URL, code vẫn thiếu kiểm tra **quyền đối tượng và danh sách trường có thể cập nhật**.

Một hướng khắc phục:

- Dùng DTO cập nhật theo **allowlist**, ví dụ chỉ `title` và `description`.
- Lấy principal/tenant từ **security context đã xác minh**, không lấy từ body.
- Tải task theo điều kiện tenant/membership/owner phù hợp.
- Thực thi nghiệp vụ và bảo toàn quan hệ hiện tại trong transaction.
- Áp kiểm tra quyền riêng cho việc chuyển dự án, đổi assignee, đổi owner hoặc duyệt trạng thái.

### 6.3. Xung đột ID giữa URL và body

Xét request:

```http
PATCH /api/projects/A-101/tasks/A-9001 HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <test-token-A-redacted>

{"taskId":"B-9101","projectId":"B-201","title":"Updated title"}
```

Phải định nghĩa:

1. ID nào quyết định **đối tượng được sửa**?
2. Body có được phép chứa `taskId`/`projectId` không?
3. Nếu có và khác URL, server có từ chối bằng `400/409` theo contract không?
4. Trước khi save, server xác minh task thực sự thuộc project trong URL và principal có quyền với task đó không?

Biện pháp dễ kiểm soát là **không nhận target/tenant/owner ID trong patch DTO khi không cần**. Khi có yêu cầu chuyển quan hệ, dùng một operation riêng với policy rõ ràng thay vì tự do ghi field.

### 6.4. Kiểm tra tác dụng phụ sau mutation

Một response `403` không đủ nếu code đã cập nhật database **trước** khi kiểm tra quyền rồi mới trả lỗi. Với mỗi negative mutation test:

1. Đọc trạng thái object trước phép thử bằng tài khoản chủ sở hữu hợp lệ.
2. Gửi request bị từ chối bằng tài khoản không có quyền.
3. Đọc lại trạng thái bằng chủ sở hữu để xác nhận **không có thay đổi**.
4. Kiểm tra audit log, queue, notification hoặc file lưu trữ nếu thao tác có side effect.
5. Dọn fixture/cancel job phù hợp; không sử dụng tài nguyên thật.

Điều này đặc biệt quan trọng cho `POST`, `PATCH`, `DELETE`, bulk operations và workflow bất đồng bộ.

## 7. Tài nguyên lồng nhau: phải kiểm tra cả quan hệ cha–con

Đường dẫn:

`GET /api/projects/{projectId}/tasks/{taskId}/comments/{commentId}`

có ít nhất ba định danh cần xác minh. Một chương trình có thể kiểm tra user được xem project nhưng sau đó tải comment **chỉ theo commentId**; người dùng ghép project hợp lệ của A với comment thuộc B và đọc được dữ liệu khác quyền.

### 7.1. Thế nào là quan hệ hợp lệ?

Với `projectId=A-101`, `taskId=A-9001`, `commentId=A-501`:

- Principal phải được phép xem project A-101 theo chính sách.
- Task A-9001 phải thực sự **thuộc project A-101**.
- Comment A-501 phải thực sự **thuộc task A-9001**.
- Principal phải được phép xem comment đó (có thể có ACL riêng).
- Tất cả object phải thuộc tenant/context phù hợp, kể cả khi ID là duy nhất trên toàn hệ thống.

Không thể thay thế các ràng buộc này bằng câu “user thuộc tenant Alpha” nếu project hoặc comment có quyền riêng.

### 7.2. Ma trận thay đổi ID từng cấp

| Case | Project trong URL | Task trong URL | Comment trong URL | Kỳ vọng |
|---|---|---|---|---|
N01 | A-101 | A-9001 | A-501 | Cho phép với A nếu role đúng. |
N02 | A-101 | B-9101 | B-601 | Từ chối: task thuộc tenant khác. |
N03 | A-101 | A-9001 | B-601 | Từ chối: comment không thuộc task. |
N04 | B-201 | A-9001 | A-501 | Từ chối: task không thuộc project B-201. |
N05 | A-102 | A-9001 | A-501 | Từ chối: task thuộc project A-101, dù cùng tenant. |
N06 | A-101 | A-9001 | ID không tồn tại | Not found theo policy, không lộ comment. |
N07 | A-101 | A-9001 | A-501 | B/C không được xem nếu thiếu membership. |

**Chỉ thay một ID ở mỗi lần thử** giúp xác định check nào thiếu. Sau đó thêm các ca **crossed IDs** để thấy lỗi chỉ kiểm tra parent mà không kiểm tra quan hệ descendant.

### 7.3. Minh họa logic dễ sai

```java
// KHÔNG AN TOÀN: chỉ xác minh principal có quyền xem project.
@GetMapping("/api/projects/{projectId}/tasks/{taskId}")
public TaskResponse getTask(String projectId, String taskId) {
    authorizationService.requireProjectRead(projectId);
    return taskService.getById(taskId);
}
```

Vấn đề: `getById(taskId)` có thể trả task không thuộc `projectId` đã kiểm tra. Kiểm tra trên URL cha **không tự ràng buộc** object con.

Hướng xử lý:

```java
@GetMapping("/api/projects/{projectId}/tasks/{taskId}")
public TaskResponse getTask(
        @PathVariable String projectId,
        @PathVariable String taskId,
        Authentication authentication) {
    String principal = authentication.getName();
    return taskService.findVisibleTask(
        principal, projectId, taskId);
}
```

`findVisibleTask` là hàm **giả định**; tính an toàn phụ thuộc implementation phải lọc theo **principal, tenant, membership, project và task**. Đừng chỉ đặt tên có chữ `Visible` rồi coi là có kiểm tra quyền.

### 7.4. Những mối quan hệ dễ bị bỏ sót

- **Folder → file/attachment:** user có quyền mở folder A nhưng đưa file ID từ folder B.
- **Order → order item:** chủ đơn hàng không được thay item thuộc đơn khác.
- **Workspace → project → issue:** hai dự án trong cùng tenant vẫn có ACL khác.
- **Course → lesson → submission:** giáo viên của lớp A không tự có quyền đọc bài nộp của lớp B.
- **Organization → member:** người dùng thuộc hai tổ chức nhưng chỉ có quyền admin ở một tổ chức.
- **Parent → child khi child đã chuyển chỗ:** dữ liệu di chuyển, cache permission hoặc reference cũ có thể khiến quan hệ không còn đúng.

## 8. Kiểm thử collection, batch và thao tác nhiều đối tượng

Lỗi phân quyền không chỉ nằm ở endpoint có `/{id}`. API có thể nhận danh sách ID hoặc trả một collection:

```http
POST /api/tasks/bulk-read HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <test-token-A-redacted>

{"taskIds":["A-9001","B-9101"]}
```

Các kết quả cần kiểm tra:

1. Nếu API định nghĩa trả **chỉ các tài nguyên được phép**, response có lọc bỏ B-9101 đúng contract không?
2. Nếu API yêu cầu **all-or-nothing**, nó có từ chối toàn bộ request và không gây side effect không?
3. Nếu có phân trang/tổng số, các trường `total`, `count`, `nextCursor` có vô tình tiết lộ số object bên ngoài quyền không?
4. Với bulk update/delete, liệu phần tử ngoài quyền có bị sửa dù response chỉ báo lỗi một phần?
5. Có xử lý trùng ID, task cùng tenant nhưng khác project hoặc object đang chuyển owner không?

Không có một chính sách chung bắt mọi batch request phải dùng 403. Nhưng **không được trả hoặc thay đổi các object bị cấm**; semantics lọc, từ chối và phản hồi partial success cần được tài liệu hóa.

### 8.1. Pagination và filter có thể rò rỉ metadata

`GET /api/tasks?projectId=B-201&page=0` từ User A có thể trả `items=[]`, nhưng `total=132` lại là số task thực của B. Nếu số lượng đối tượng được coi là dữ liệu không nên tiết lộ, đây có thể là lỗi phân quyền thuộc tính/metadata. Xác minh **cả thân response, header và thông tin phân trang**, không chỉ trường `items`.

### 8.2. Export, download và pre-signed URL

Đường tải file có thể không chứa `/task/{id}` nhưng dùng:

- `GET /download?fileId=...`
- `POST /exports` với `projectId` trong body.
- `GET /jobs/{jobId}/result`.
- URL tạm do object storage hoặc CDN trả về.

Phải kiểm tra **quyền ở lúc tạo job, lúc xem trạng thái và lúc tải kết quả**, cùng phạm vi tồn tại của URL chia sẻ. Một lần authorize thành công ở bước tạo chưa đảm bảo các bước sau đã ràng buộc quyền; những hợp đồng chia sẻ bằng link có thể có chính sách khác cần nêu rõ.

## 9. Thiết kế quy trình DAST có xác thực với hai phiên độc lập

### 9.1. Điều kiện bắt buộc trước khi kiểm tra

- Môi trường **staging** được chủ sở hữu phê duyệt.
- Token/cookie **thử nghiệm** của A, B, C được cấp qua flow hợp lệ.
- Bộ dữ liệu fixture có owner/project/tenant rõ; sẵn sàng phục hồi.
- Endpoint, method, payload và tác dụng phụ nằm trong scope.
- Proxy/IdP/gateway được hiểu đúng; không bypass authentication hoặc chặn bảo vệ mạng.
- Công cụ có cơ chế **ngừng scan** và giới hạn số request.
- Log/report đã được cấu hình để **không ghi token, cookie, PII**.

### 9.2. Quy trình đối chứng

```mermaid
flowchart TD
    A["Tạo fixtures A/B/C và policy"] --> B["Đăng nhập A và B bằng session độc lập"]
    B --> C["Baseline: A truy cập object A thành công"]
    C --> D["Giữ nguyên phiên A, thay ID bằng object B đã biết"]
    D --> E["Quan sát status, body và origin"]
    E --> F["Nếu mutation: đối chiếu DB/response bằng owner B"]
    F --> G{"Vi phạm chính sách hoặc thiếu evidence?"}
    G -- "Vi phạm" --> H["Verified BOLA / relation authorization issue"]
    G -- "Chưa rõ" --> I["Needs review: gateway, auth, data fixture"]
    G -- "Đúng policy" --> J["Negative case PASS trong scope"]
    H --> K["Fix + regression + triage"]
    I --> K
    J --> L["Ghi coverage và test thêm role/state"]
```

1. **Chạy baseline:** A gọi đúng object A; lưu schema/status đã ẩn dữ liệu.
2. **Đổi duy nhất target ID:** A gọi object B đã tạo; giữ method, body khác và token như baseline khi có thể.
3. **Kiểm tra response:** không có dữ liệu B, kể cả metadata/error.
4. **Kiểm tra nguồn response:** có thể do gateway/WAF trả; dùng log/request ID nếu cần.
5. **Đối chứng phía owner:** B vẫn truy cập object B hợp lệ; giúp xác nhận ID/fixture thật sự tồn tại.
6. **Với PATCH/DELETE:** B kiểm tra state trước và sau thử nghiệm; không có thay đổi trái quyền.
7. **Mở rộng đúng chiều:** thay path ID, body ID, parent ID, relation ID theo ma trận.
8. **Ghi nhãn:** case nào đã được xác minh, case nào chưa vào backend, trường nào chưa được test.

### 9.3. Ví dụ cURL với fixture và token giả

Các lệnh chỉ có mục đích minh họa cách tách tài khoản trong một bài test được cấp phép. Biến `TEST_TOKEN_A` phải được lấy từ hệ thống kiểm thử/secret manager phù hợp; không ghi trực tiếp vào file hoặc console.

```bash
# Baseline: token A xem task A trong staging.
curl --silent --show-error --header "Authorization: Bearer $TEST_TOKEN_A" --header "Accept: application/json" "https://staging.example.test/api/tasks/A-9001"

# Negative case: giữ token A, đổi ID sang task B đã tạo trước.
curl --silent --show-error --header "Authorization: Bearer $TEST_TOKEN_A" --header "Accept: application/json" "https://staging.example.test/api/tasks/B-9101"
```

Không dùng `curl --verbose` hoặc lưu HTTP trace thô vào CI artifact nếu header/token chưa được ẩn. Trong hệ thống thực, nên dùng test framework kiểm soát auth, dữ liệu và assertion thay cho chạy thủ công không có cleanup.

### 9.4. Lưu chứng cứ không chứa bí mật

| Trường | Ghi gì |
|---|---|
Case ID | `AUTHZ-URL-002`, `AUTHZ-BODY-004`, `AUTHZ-NESTED-006`. |
Build/Environment | Commit, image tag, staging URL được phép. |
Principal/role | `customer-A-test`, tenant Alpha, Editor của A-101. |
Target | ID và quan hệ fixture đã biết, không dùng dữ liệu thật. |
Thao tác | Method/path, body **đã redacted**, expected policy. |
Observed | HTTP status, schema/body khác biệt, side effect hoặc không. |
Attribution | Request ID/log gateway/service, tầng trả response. |
Classification | PASS, VERIFIED_ISSUE, NEEDS_REVIEW, NOT_COVERED. |
Owner | Team sở hữu endpoint và quyền xử lý. |

## 10. ZAP hỗ trợ kiểm thử quyền đối tượng ra sao?

**OWASP ZAP** có thể proxy traffic từ browser/API client, lưu request/response, hỗ trợ replay/chỉnh request và passive/active scanning theo tính năng được cấu hình. Trong kiểm thử BOLA, phần giá trị nhất thường là **bộ request có hai phiên với target ID/role đã biết** chứ không phải một danh sách payload tự động.

Một quy trình phù hợp:

1. Dùng browser/API client test qua ZAP để thu **request hợp lệ** cho A trên task A.
2. Xác định đúng request API tải dữ liệu, không nhầm với HTML SPA fallback.
3. Tạo kịch bản test cho A yêu cầu task B, với **token A được giữ riêng**, không lẫn session B.
4. Lặp lại cho quan hệ lồng nhau và body ID bằng fixture.
5. So sánh body/status và xác minh ứng dụng có side effect không.
6. Đưa các test đã ổn định vào automation của dự án; ZAP giúp quan sát và đối chiếu, không tự thay chính sách phân quyền nghiệp vụ.

### 10.1. Vì sao active scan tổng quát chưa đủ?

| Hạn chế | Minh họa |
|---|---|
Không biết owner | Scanner nhìn ID nhưng không biết task thuộc A hay B. |
Không có hai session khác nhau | Scanner dùng một cookie Admin cho mọi request. |
Không biết membership | Một project có thể public, project khác private. |
Không biết quan hệ lồng nhau | Scanner đổi ID ở leaf mà không biết project/task liên quan. |
Không kiểm tra side effect | HTTP status bị từ chối nhưng DB đã bị cập nhật. |
Không biết quy trình nghiệp vụ | Task đang khóa không được sửa dù user là owner. |
Scope có nhiều cấp | API route qua gateway/WAF/IdP với 401/403/429 khác nhau. |

Do đó, **đừng tự chạy active scan hàng loạt lên ID của người dùng thật** để “tìm BOLA”. Hãy có fixture và chỉ đưa vào công cụ những phép thử đã được cho phép; với write methods phải có chính sách tránh tác dụng phụ.

### 10.2. Cookie và token trong ZAP History

Traffic xác thực có thể chứa Bearer token, session cookie hoặc dữ liệu nhạy cảm trong JSON body. Phải:

- Sử dụng tài khoản staging, không token production.
- Giữ mỗi user test trong **authentication context riêng** hoặc test harness quản lý phiên.
- Không lưu screenshot/HTTP history thô chứa token vào ticket công khai.
- Redact Authorization/Cookie và trường PII ở mọi báo cáo chia sẻ.
- Không tự vô hiệu hóa WAF hoặc rate limit để bắt backend trả dữ liệu; nếu bị chặn, ghi **NOT_COVERED** và tìm phương án test được phê duyệt.

## 11. Sửa lỗi trong Java/Spring: ràng buộc object với principal

### 11.1. Ví dụ truy xuất không đủ kiểm soát

```java
@RestController
class TaskController {
    private final TaskRepository repository;

    TaskController(TaskRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/tasks/{id}")
    public TaskEntity find(@PathVariable String id) {
        return repository.findById(id).orElseThrow();
    }
}
```

Đoạn code minh họa thiếu object authorization; việc dùng `findById` riêng không tự chứng minh lỗ hổng vì **có thể có policy ở lớp khác**. Nhưng nếu đây là toàn bộ đường kiểm tra và dữ liệu riêng tư được trả, người dùng có khả năng đọc task không thuộc quyền khi biết ID.

### 11.2. Mô hình an toàn hơn

Ví dụ với chính sách **chỉ owner có quyền đọc task** (hẹp hơn chính sách membership ở các mục trước):

```java
@GetMapping("/api/tasks/{id}")
public TaskPublicResponse find(@PathVariable String id,
                               Authentication authentication) {
    String subject = authentication.getName();
    TaskEntity task = repository.findByIdAndOwnerSubject(id, subject)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND, "Task not found"));
    return new TaskPublicResponse(task.getId(), task.getTitle());
}
```

**Điều kiện bắt buộc:** `authentication` phải đến từ security context đã được xác thực đúng; `findByIdAndOwnerSubject` phải thực thi điều kiện ID + owner ở truy vấn/policy; DTO công khai chỉ chứa trường được phép. Các class, import, repository method và cấu hình xác thực là ví dụ, không phải ứng dụng có thể chạy độc lập.

Nếu nghiệp vụ cho phép thành viên dự án đọc task, phải thay điều kiện chỉ owner bằng kiểm tra **membership** và tenant thực sự, không ép chính sách owner-only sai nghiệp vụ.

### 11.3. Kiểm tra quan hệ cha–con trong repository

Giả sử controller nhận `projectId` và `taskId`; service nên truy vấn theo cả hai ID cùng principal:

```java
// Pseudocode service: policy logic phải được triển khai đúng ở repository.
public TaskPublicResponse findTaskInProject(
        String subject, String projectId, String taskId) {

    TaskEntity task = taskRepository
        .findVisibleInProject(subject, projectId, taskId)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));

    return new TaskPublicResponse(task.getId(), task.getTitle());
}
```

`findVisibleInProject` phải đảm bảo **task.project_id = projectId**, principal có membership/tenant/scope phù hợp và task không bị hạn chế theo policy. Nếu dùng quan hệ `Project → Task → Comment`, phải ràng buộc từng descendant hoặc có một kiểm tra đáng tin cậy trên object cuối cùng kèm quan hệ cha.

### 11.4. Vì sao query-scoped authorization hữu ích?

So sánh:

```text
Cách dễ mắc lỗi:
  task = findById(taskId)
  // Dùng task hoặc trả dữ liệu trước khi kiểm tra quyền?
  requireAuthorized(principal, task)

Cách phù hợp trong nhiều hệ thống:
  task = findByIdAndAuthorizedScope(taskId, principal, projectId)
  // Không trả task ngoài quyền ngay từ truy vấn.
```

**Ràng buộc quyền trong query/repository hoặc policy boundary** có thể giảm khả năng quên kiểm tra ở từng controller và giới hạn dữ liệu bị tải không cần thiết. Nhưng nó vẫn cần được thiết kế đúng cho quyền hợp lệ (chia sẻ, admin, role theo project), kiểm tra quyền cập nhật field riêng và đối phó thay đổi state đồng thời.

### 11.5. Mutation phải giữ kiểm tra và cập nhật nhất quán

Một flow dễ lỗi:

1. Kiểm tra user được sửa task.
2. Một luồng khác đổi owner/project/tenant của task.
3. Luồng đầu tiếp tục cập nhật task theo ID mà không xác minh lại điều kiện.

Đây là vấn đề **time-of-check/time-of-use** trong phân quyền. Với thao tác quan trọng, nên dùng transaction, điều kiện cập nhật có ràng buộc scope/owner, khóa hoặc optimistic concurrency phù hợp. Ví dụ update SQL có điều kiện `WHERE task_id = ? AND project_id = ?` cùng membership/tenant policy đã được đánh giá có thể giúp tránh sửa sai object khi state thay đổi.

Tính nhất quán phụ thuộc mô hình dữ liệu và isolation; không có một annotation transaction đơn lẻ tự giải quyết mọi lỗi cạnh tranh.

## 12. Kiểm thử tự động bằng Spring Security Test / MockMvc

Với ứng dụng Spring Boot có Spring Security, có thể viết integration test cho các trường hợp quyền đối tượng. Ví dụ minh họa giả định controller đọc principal từ JWT đã được xác minh qua resource server và fixture có task A/B:

```java
// JUnit 5 + Spring Security Test / MockMvc (minh họa, cần fixture/config).
@Test
void userA_cannotReadTaskOfUserB() throws Exception {
    mockMvc.perform(get("/api/tasks/B-9101")
            .with(jwt().jwt(token -> token.subject("user-A"))
                .authorities(new SimpleGrantedAuthority("SCOPE_tasks.read"))))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.title").doesNotExist());
}

@Test
void userA_canReadOwnTask() throws Exception {
    mockMvc.perform(get("/api/tasks/A-9001")
            .with(jwt().jwt(token -> token.subject("user-A"))
                .authorities(new SimpleGrantedAuthority("SCOPE_tasks.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value("A-9001"));
}
```

Ví dụ dùng `jwt()` của Spring Security Test để tạo authentication trong test, **không chứng minh chữ ký/issuer/audience của JWT ngoài đời đã được validate**. Token validation phải có test riêng tại boundary thích hợp. `404` là kỳ vọng theo chính sách ẩn object của ví dụ; nếu API thật dùng `403`, cần điều chỉnh assertion đúng contract mà vẫn không rò rỉ dữ liệu B.

### 12.1. Test nested resource

```java
@Test
void taskCannotBeReadUnderWrongProject() throws Exception {
    mockMvc.perform(get("/api/projects/A-101/tasks/B-9101")
            .with(jwt().jwt(token -> token.subject("user-A"))
                .authorities(new SimpleGrantedAuthority("SCOPE_tasks.read"))))
        .andExpect(status().isNotFound());
}
```

Test này phải dùng fixture khẳng định task B-9101 thuộc `B-201`, còn User A thuộc `A-101`. Nếu fixture bị sai, test có thể pass vì object không tồn tại thay vì vì authorization đúng. Một **positive control** với đúng project/task cũng cần được chạy trong cùng test suite.

### 12.2. Test mutation và side effect

Ví dụ mô tả:

```java
// Pseudocode test: repository readback phải dùng identity/fixture đáng tin.
String originalTitle = taskFixture.readTitle("B-9101");

mockMvc.perform(patch("/api/tasks/B-9101")
        .with(jwt().jwt(token -> token.subject("user-A"))
            .authorities(new SimpleGrantedAuthority("SCOPE_tasks.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"title\":\"Unexpected change\"}"))
    .andExpect(status().isNotFound());

assertEquals(originalTitle, taskFixture.readTitle("B-9101"));
```

Trong ứng dụng thật cần chuẩn bị database transaction/cleanup, test annotations và security configuration tương ứng; đây là **khung minh họa**, không phải test tự chạy ngoài dự án. Kiểm tra side effect ở queue/notification nếu endpoint có phát sự kiện.

### 12.3. Hướng thiết kế test matrix bền vững

| Assertion | Tại sao |
|---|---|
Case được phép trả object đúng ID và trường công khai | Chứng minh endpoint/code path có hoạt động, tránh pass giả do toàn 401/403. |
Case khác owner không trả nội dung | Kiểm soát object-level access. |
Case khác tenant không trả dữ liệu | Phòng vượt ranh giới tổ chức. |
Case cùng tenant khác project ACL bị từ chối | Không đánh đồng tenant membership với project membership. |
Nested ID lệch quan hệ bị từ chối | Chống bypass parent–child relation. |
Body ID không được đổi owner/tenant trái policy | Chống mass assignment và unauthorized relationship update. |
Mutation bị từ chối không tạo side effect | Bảo vệ tính toàn vẹn chứ không chỉ response. |
Các case role/permission hợp lệ vẫn hoạt động | Không sửa quá chặt làm hỏng nghiệp vụ. |

## 13. SAST kiểm tra phân quyền có thể giúp gì?

**Semgrep** và **CodeQL** có thể phát hiện một số pattern đáng nghi: controller tải entity theo ID nhận từ request, cập nhật entity trực tiếp bằng body, hoặc thiếu các lời gọi authorization đã được model hóa. Tuy nhiên **không có tool nào tự hiểu toàn bộ chính sách ownership/tenant/cộng tác nghiệp vụ của mọi ứng dụng**.

### 13.1. Ví dụ Semgrep để tạo danh sách vị trí cần review

```yaml
# Rule minh họa cú pháp: rất rộng, KHÔNG phải bằng chứng BOLA.
rules:
  - id: demo.java-entity-lookup-by-id-review
    languages: [java]
    severity: INFO
    message: "Review object-level authorization around findById."
    pattern: $REPO.findById($ID)
```

Rule này có thể bắt rất nhiều vị trí **hoàn toàn hợp lệ**: repository đã scoped thông qua service khác, object công khai, thao tác nội bộ trusted, hoặc authorization check nằm trước/sau. Đồng thời nó bỏ sót các query như `findOne`, `findByExternalId`, ORM tự sinh, `WebClient`, resolver GraphQL hoặc policy ở middleware.

Một quy tắc tốt hơn cho codebase thực phải được kiểm thử với corpus của chính tổ chức và mô hình controller/repository/authorization helper. Tránh hạ severity hoặc suppress hàng loạt thay vì bổ sung check thật ở boundary.

Ví dụ chạy khi rule được lưu trong repository thực hành:

```bash
# Tên file minh họa; bài học này không tạo rules/java-authz-review.yml.
semgrep scan --config rules/java-authz-review.yml --json --output authz-sast.json src/main/java
```

### 13.2. CodeQL và taint/data-flow có giới hạn gì?

CodeQL có thể hỗ trợ tìm luồng của các ID từ `@PathVariable`/`@RequestBody` vào truy vấn hoặc mutation, tùy query/model. Nhưng **một đường dữ liệu tới repository không phải lỗ hổng nếu policy được kiểm tra đúng**; ngược lại, không có finding không chứng minh quyền đối tượng đã được thực thi.

Khi đọc một finding:

1. ID nào thực sự quyết định object được tải/sửa?
2. Principal/tenant/role được lấy từ nơi tin cậy nào?
3. Có check quyền ở controller, service, repository, ORM filter hay policy engine không?
4. Check có ràng buộc **đúng object cuối cùng và parent–child relation** không?
5. Có đường return/save/event nào chạy trước kiểm tra quyền không?
6. Rule có theo được helper, annotation, async worker và query tùy biến không?

SAST rất hữu ích để **định vị những nơi cần code review**, còn DAST/API integration tests xác minh behavior theo fixture và principal cụ thể.

## 14. Phân biệt false positive, false negative và thiếu coverage

### 14.1. Những tình huống dễ hiểu sai

| Quan sát | Có thể là | Cách kiểm tra |
|---|---|---|
User B nhận 404 khi xem task A | Quyền được thực thi hoặc task ID sai/không tồn tại. | Đối chứng User A xem task A thành công và xem log route. |
User B nhận 403 từ WAF | Request chưa tới object authorization của service. | Xem request ID/gateway/backend log. |
Rule SAST báo `findById(id)`, nhưng policy engine ở service đã kiểm tra membership | Có thể FP của rule. | Review toàn bộ call chain và test ca âm tính. |
Không có alert từ ZAP vì scanner dùng token Admin | Thiếu coverage của BOLA A/B. | Dùng hai phiên thường khác quyền. |
GET bị từ chối nhưng PATCH vẫn sửa được task | **Verified authorization issue** trong thao tác ghi. | Đọc state trước/sau và kiểm tra side effect. |
Response rỗng nhưng `total` tiết lộ số object tenant khác | Có thể property/metadata exposure. | Soi toàn bộ response/header theo policy. |
Task thuộc project khác nhưng nested endpoint vẫn trả được | Có thể vi phạm parent–child relation. | So fixture và rule membership của object cuối. |
ID là UUID khó đoán | Không phải kiểm soát quyền. | Dùng ID fixture đã biết trong test được phép. |

### 14.2. Quy tắc phân loại

- **VERIFIED_ISSUE:** xác minh được principal không có quyền nhưng vẫn đọc/sửa/làm lộ dữ liệu hoặc tạo side effect trái chính sách.
- **FALSE_POSITIVE:** cảnh báo từ rule/công cụ sai khi đối chiếu policy và code path cụ thể.
- **FALSE_NEGATIVE:** một lỗi đã được xác minh nhưng rule/tool không phát hiện trong phạm vi được thiết kế bao phủ.
- **NOT_COVERED:** không chạy được case vì auth, fixture, route, vai trò, state hoặc scanner không hỗ trợ.
- **NEEDS_REVIEW:** tín hiệu có thể là lỗi nhưng thiếu bằng chứng chủ sở hữu, nguồn response hoặc tác dụng phụ.
- **RISK_ACCEPTED:** rủi ro thực được phê duyệt chấp nhận theo quy trình; **không biến thành FP**.

Một công cụ không báo lỗi trong lần chạy thiếu tài khoản B **không phải FN đã được chứng minh**, vì có thể chưa thử đúng case. Chỉ khi có lỗi thật và quy tắc lẽ ra bắt được mà không bắt, mới phân tích được nguyên nhân bỏ sót.

## 15. CI/CD: biến bộ ID swap test thành hồi quy kiểm soát được

Một chu trình hữu ích phải kiểm tra cả **mã nguồn**, **quy tắc quyền**, **hành vi runtime** và **độ bao phủ**.

```mermaid
flowchart TD
    A["PR đổi endpoint/model/ACL"] --> B["Semgrep / CodeQL + review policy"]
    B --> C["Unit tests authorization decisions"]
    C --> D["MockMvc / API integration with fixture A/B/C"]
    D --> E["Deploy staging + auth smoke"]
    E --> F["DAST/ZAP replay test matrix"]
    F --> G["Response + readback + audit correlation"]
    G --> H{"Policy và coverage đạt?"}
    H -- "Có trong phạm vi" --> I["Ghi kết quả + quyết định release"]
    H -- "Không" --> J["Fix code/fixture/session/test config"]
    J --> A
```

### 15.1. Các gate nên tách riêng

| Stage | Mục tiêu | Không được suy ra |
|---|---|---|
SAST/PR | Tìm vị trí ID-to-repository, mass assignment và policy cần review. | Không có finding không đồng nghĩa không có BOLA. |
Unit test | Rule membership/tenant/role/field được đánh giá đúng. | Mock không thay kiểm thử persistence và gateway. |
Integration test | Dùng identity A/B/C, DB fixture và repository thật theo dự án. | Case A/B pass không bao phủ mọi trạng thái/tenant. |
Staging smoke | Đăng nhập/test token, route, method hoạt động đúng. | 200 HTML SPA không chứng minh API trả JSON đúng. |
DAST/API replay | Đổi path/body/parent ID với session cố định. | Một scanner user không đủ chứng minh object authorization. |
Side-effect audit | Object bị cấm không bị update/delete/notify. | Status 403 không tự đảm bảo transaction rollback. |
Release | Verified issues, exceptions, coverage gaps có owner. | Không được gọi scan lỗi là PASS. |

### 15.2. Trạng thái máy đọc được (minh họa)

```text
AUTHN_NOT_READY       Test user/token không truy cập được API
FIXTURE_NOT_READY     Không có object đúng owner/tenant đã xác minh
CASE_ALLOWED_PASS     Case có quyền đọc/sửa đúng trong scope
CASE_DENIED_PASS      Case ngoài quyền không trả dữ liệu/side effect
AUTHZ_VIOLATION       Đã xác minh truy cập hoặc sửa trái policy
RELATION_MISMATCH     Parent-child check sai hoặc bị bỏ qua
PROPERTY_EXPOSURE     Trường nhạy cảm bị lộ/sửa trái quyền
NOT_COVERED           Còn role/operation/state chưa được thử
NEEDS_TRIAGE          Chưa rõ nguồn response hoặc tác dụng phụ
SCAN_ABORTED_SAFETY   Dừng vì tải, dữ liệu bất thường hoặc vượt scope
```

Đây là **schema quản trị nội bộ minh họa**, không phải mã trạng thái chuẩn của ZAP/Semgrep/CodeQL. Một lượt chạy có thể có nhiều trạng thái: ví dụ GET test PASS nhưng PATCH nested chưa bao phủ.

### 15.3. Khi nào chạy?

- **Mỗi PR thay controller/service/repository/membership policy:** chạy test matrix liên quan và SAST.
- **Sau deploy staging:** xác minh auth, routing, positive/negative cases ở các operation quan trọng.
- **Trước release hoặc định kỳ:** mở rộng role/tenant/workflow, các loại tài nguyên lồng nhau và batch endpoint.
- **Sau sửa BOLA:** giữ ca lỗi làm regression, kiểm tra thêm các ca đúng quyền để không vô tình khóa chức năng hợp pháp.

Các test ghi phải chạy trên fixture có thể dọn dẹp, có timeouts và giám sát tác dụng phụ. Không đưa thử nghiệm ID của user thật vào pipeline tự động.

## 16. Bài thực hành: tìm lỗi quan hệ parent–child và body ID

### 16.1. Đề bài

Một hệ thống staging có dữ liệu giả:

```text
Tenant Alpha
  User A: Editor của Project A-101
  User C: Member Alpha, không thuộc A-101
  Project A-101
    Task A-9001
      Comment A-501
  Project A-102
    Task A-9002

Tenant Beta
  User B: Editor của Project B-201
  Project B-201
    Task B-9101
      Comment B-601
```

Ứng dụng có các endpoint:

```text
GET   /api/projects/{projectId}/tasks/{taskId}
GET   /api/projects/{projectId}/tasks/{taskId}/comments/{commentId}
PATCH /api/projects/{projectId}/tasks/{taskId}
POST  /api/tasks/assign
POST  /api/tasks/bulk-read
```

Chính sách:

- User chỉ xem task và comment ở project mình có membership.
- Editor được đổi `title` nhưng không tự đổi `tenantId` hoặc `projectId`.
- Tác vụ assign chỉ cho phép gán user thuộc project; quyền assign cũng cần được kiểm tra.
- Batch-read chỉ trả các task mà caller được phép xem, không rò rỉ count của tenant khác.

### 16.2. Kết quả giả định cần phân loại

| Case | Request bằng User A | Quan sát giả định |
|---|---|---|
E01 | GET A-101 / Task A-9001 | 200 JSON đúng task A. |
E02 | GET A-101 / Task B-9101 | 200 JSON task B dù parent URL là A-101. |
E03 | GET A-101 / Task A-9001 / Comment B-601 | 200 JSON comment B. |
E04 | PATCH A-101 / Task A-9001 với `{"title":"New"}` | 200, chỉ title đổi. |
E05 | PATCH A-101 / Task A-9001 với `{"projectId":"B-201"}` | 200, task bị chuyển sang dự án B. |
E06 | POST assign với `taskId=B-9101`, `assigneeId=user-A` | 403, nhưng task B có assignee mới trong DB. |
E07 | POST bulk-read gồm A-9001 và B-9101 | 200, items chỉ có A nhưng `total=2`. |
E08 | GET A-101 / Task A-9001 với User C | 403 từ service, không có body task. |

**Dữ liệu và kết quả này hoàn toàn mô phỏng, không phải kết quả quét một ứng dụng thật.**

### 16.3. Câu hỏi

1. Những case nào đã đủ bằng chứng về **BOLA hoặc relation authorization** theo policy giả định?
2. Vì sao E05 liên quan **quyền thuộc tính và đổi quan hệ**, dù User A có quyền edit title?
3. E06 trả 403 nhưng assignee đã đổi. Tại sao chỉ kiểm tra status sẽ bỏ sót?
4. E07 có phải dữ liệu của B đã bị lộ không nếu `items` không chứa B-9101? Policy đếm dữ liệu ảnh hưởng thế nào?
5. E08 là PASS chắc chắn không? Cần kiểm tra thêm gì về nguồn trả 403 và test baseline?
6. Hãy đề xuất cách sửa `getTask(projectId, taskId)` sao cho không chỉ kiểm tra project A-101 mà còn ràng buộc task thuộc project.
7. Viết các regression cases cho POST assign, PATCH projectId và GET comment ID lệch task.
8. Tại sao không dùng một token Admin duy nhất để lặp lại toàn bộ bảng?

### 16.4. Gợi ý lời giải

- **E02, E03:** vi phạm relation check rõ khi object B được trả dưới path cha A, đồng thời có thể vượt tenant.
- **E05:** thao tác edit title không cho quyền **chuyển project/tenant**; body update không có allowlist.
- **E06:** verified unauthorized mutation vì side effect đã xảy ra trước/sau lỗi, phải sửa transaction và chính sách.
- **E07:** có thể là **metadata leakage** nếu policy không cho biết số object của B; cần xác minh semantics `total`.
- **E01/E04:** positive control cho những quyền hợp lệ đã thử.
- **E08:** tín hiệu từ chối đúng nhưng cần xem **response thực sự từ resource server hay WAF** và fixture C chưa có membership.
- Sửa bằng **repository query scoped + membership policy** hoặc quyền tại object cuối cùng, DTO cập nhật chỉ nhận trường cho phép, transaction/điều kiện cập nhật nhất quán.

### 16.5. Mẫu phiếu báo cáo một finding

```yaml
# Schema báo cáo học tập, không phải cấu hình ZAP hoặc Semgrep.
finding:
  id: AUTHZ-NESTED-002
  environment: staging
  endpoint: "GET /api/projects/{projectId}/tasks/{taskId}"
  principal: user-A-test
  role: editor-alpha-project-A-101
  path_parent: A-101
  path_child: B-9101
  expected: "deny: task not in project A-101 and not in tenant Alpha"
  observed: "HTTP 200 with redacted task B-9101"
  classification: verified_object_authorization_issue
  evidence: "request ID, response redacted, fixture ownership"
  owner: team-tasks
  remediation: "scope child query by parent and principal"
```

Đây là bản ghi mẫu dùng dữ liệu giả, không phải phát hiện trên hệ thống ngoài bài học. Với finding thực tế, tránh ghi token hay nội dung khách hàng vào báo cáo.

## 17. Những ngộ nhận phổ biến

**“Đổi một UUID rất khó đoán nên không cần kiểm tra quyền.”** Sai. Khó đoán ID không thay thế owner/tenant authorization ở server.

**“Có JWT và scope read thì user được đọc mọi object.”** Sai. Scope/role cần kết hợp quyền theo object, tenant và membership.

**“Đã kiểm tra project cha nên task con chắc chắn thuộc project đó.”** Sai. Phải ràng buộc parent-child thật trong query hoặc policy.

**“Chỉ URL ID mới gây IDOR.”** Sai. Body, query, multipart, batch, job ID và relation ID cũng có thể quyết định object.

**“Trả 403 chứng minh DB không bị sửa.”** Sai. Mutation có thể đã xảy ra, phải có readback và kiểm tra side effect.

**“Response không chứa object nhưng total count không quan trọng.”** Không luôn đúng. Số lượng, metadata và ID có thể thuộc phạm vi dữ liệu không được phép chia sẻ.

**“ZAP quét tự động một tài khoản là đủ.”** Sai. BOLA cần ma trận nhiều principal/role/resource, có ground truth.

**“SAST thấy `findById` là BOLA.”** Không đúng. Có thể policy ở tầng khác hoặc object public; phải xác minh toàn đường xử lý.

**“Một lần 401/403 từ WAF nghĩa là backend đã kiểm tra object.”** Sai. Response có thể đến từ lớp ngoài; coverage của backend chưa được chứng minh.

**“Chỉ cần kiểm tra ở frontend.”** Sai. Client có thể gửi request trực tiếp; server phải tự thực thi chính sách.

**“Test theo tenant đủ cho mọi project.”** Sai. Có thể có ACL/project membership khác nhau trong cùng tenant.

## 18. Checklist trước khi kết luận kiểm thử định danh

| Hạng mục | Câu hỏi tự kiểm tra |
|---|---|
Phạm vi hợp lệ | Target, môi trường, tài khoản test và endpoint đều được phê duyệt? |
Ground truth | Biết chính xác owner, tenant, project và quyền của từng fixture? |
Positive control | Có request hợp lệ chạy được bằng owner đúng, không chỉ toàn 401/403? |
Phiên độc lập | Token/cookie A, B, C được giữ riêng, không lẫn với Admin? |
Path IDs | Có thử đổi ID cùng tenant, khác tenant, khác membership và nonexistent? |
Query IDs | Có kiểm tra filter owner/tenant/project và pagination metadata? |
Body IDs | Có kiểm tra target, relation, owner, tenant, role và các field không được sửa? |
Nested resources | Có xác minh từng quan hệ project → task → comment/attachment? |
Batch endpoints | Có kiểm tra từng phần tử, partial success, count và side effect? |
HTTP response | Có xem schema/body/header, không chỉ status? |
Mutation state | Có readback và kiểm tra DB/event/queue sau request bị từ chối? |
Gateway/WAF | Có biết tầng nào trả 401/403/404, request đã vào service chưa? |
Coverage | Có ghi các role/operation/state chưa thử và lý do? |
Evidence | Token/PII được ẩn, log và request ID có thể đối chiếu? |
Hồi quy | Finding có owner, policy rõ và test tự động sau sửa? |

## 19. Tổng kết

**Kiểm thử phân quyền theo định danh** phải bắt đầu từ chính sách và dữ liệu thử, không bắt đầu từ việc đoán một loạt ID. Một người đã xác thực có thể được phép đọc một object nhưng không được đọc object khác; có thể được đổi tiêu đề nhưng không được đổi owner, tenant hoặc quan hệ dự án.

Vì vậy, hãy kiểm tra **ID trong URL, query, body, batch request và những đường dẫn lồng nhau** với hai hoặc nhiều phiên test độc lập. Với parent–child resources, server phải xác minh không chỉ quyền trên project cha mà còn cả **mối quan hệ thật của task/comment/attachment** và quyền của principal trên object cuối cùng. Với mutation, cần chứng minh **không có thay đổi trái quyền**, kể cả khi HTTP response báo lỗi.

Trong module **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** giúp tìm đường code cần review (ID → repository → response/mutation), còn **OWASP ZAP và API integration tests** giúp đối chứng hành vi runtime theo tài khoản, tenant và fixture. Báo cáo có giá trị phải chỉ rõ **expected policy, bằng chứng được kiểm chứng, độ bao phủ, false positive/false negative và những case chưa thử**. Khi những ca này trở thành regression tests trong CI/CD, đội phát triển có thể sửa lỗi BOLA/IDOR và duy trì ranh giới phân quyền theo thời gian mà không đánh đổi tính đúng đắn của chức năng hợp lệ.
