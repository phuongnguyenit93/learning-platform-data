# Lập ma trận kiểm thử theo người dùng, vai trò, đối tượng và thao tác

Một API có thể xác thực người dùng đúng cách nhưng vẫn cho phép họ đọc đơn hàng của người khác bằng cách đổi ID, gọi chức năng quản trị qua HTTP trực tiếp hoặc sửa trường `tenantId` trong request body. Cũng có trường hợp hệ thống từ chối đọc một đối tượng nhưng lại cho tải file đính kèm, xem lịch sử hoặc xuất báo cáo của chính đối tượng đó. Các lỗi này thuộc **phân quyền (authorization)**, không nhất thiết do xác thực (authentication) bị phá vỡ.

Muốn kiểm thử có hệ thống, không nên chỉ gửi một request với tài khoản admin và một request với tài khoản thường. Cần thiết kế **ma trận quyền** mô tả ai được làm gì, với đối tượng nào, trong điều kiện nào; từ đó viết cả ca **được phép (ALLOW)** lẫn **bị từ chối (DENY)** và kiểm tra cả dữ liệu phản hồi lẫn tác dụng phụ.

Bài thuộc chương **Kiểm thử phân quyền** của module **DEVSECOPS_SAST_DAST**. Nội dung hướng dẫn lập ma trận kiểm thử bằng dữ liệu giả, kiểm chứng qua API trong môi trường được cấp phép, kết hợp **DAST bằng OWASP ZAP** với rà soát **SAST bằng Semgrep và CodeQL**, xử lý cảnh báo sai và đưa kiểm thử phân quyền vào CI/CD.

**Kết thúc bài, bạn có thể:**

- Phân biệt xác thực, phân quyền theo chức năng, phân quyền theo đối tượng và phân quyền theo thuộc tính.
- Mô hình hóa quyết định quyền theo **người dùng (subject) × vai trò (role) × đối tượng (object) × thao tác (action) × ngữ cảnh (context)**.
- Xây dựng ma trận ALLOW/DENY có ranh giới **owner, tenant, role, trạng thái nghiệp vụ, field** và điều kiện thay đổi.
- Chuẩn bị fixture và phiên đăng nhập riêng cho nhiều danh tính, không trộn token hoặc dữ liệu thực.
- Tự động hóa một số kiểm thử API an toàn; xác minh đúng status, payload, tác dụng phụ và dữ liệu không bị rò.
- Nhận biết BOLA/IDOR, BFLA, BOPLA/mass assignment, lỗi multi-tenant và lỗi chuyển trạng thái.
- Đánh giá khả năng/giới hạn của SAST và DAST, ghi bằng chứng và thiết kế quality gate CI/CD.

> **Phạm vi thực hành:** Mọi ví dụ dùng dịch vụ và tài khoản thử nghiệm được chủ hệ thống cho phép, dữ liệu giả và ID đã được cấp cho fixture. Các ca có thay đổi dữ liệu phải chạy trên staging cô lập, có reset/rollback; phần minh họa bằng script bên dưới chỉ gửi request **GET**. Không thử ID ngẫu nhiên, không vượt phạm vi tenant/host được cấp quyền và không đưa token thật vào log, report hay mã nguồn.

## 1. Vì sao “đăng nhập thành công” chưa đủ?

**Authentication** trả lời “người gọi là ai?”; **authorization** trả lời “người gọi này có được thực hiện thao tác cụ thể trên đối tượng cụ thể trong ngữ cảnh hiện tại không?”.

Giả sử hệ thống quản lý đơn hàng xác định danh tính của buyer A:

```text
Actor:       buyer-A
Role:        BUYER
Tenant:      shop-T1
Request:     GET /api/orders/order-2002
Object:      order-2002, owner=buyer-B, tenant=shop-T1
```

Mặc dù buyer A đã đăng nhập và có quyền **xem đơn hàng**, họ chưa chắc có quyền xem **đơn hàng của B**. Chính sách có thể là “buyer chỉ xem đơn do chính mình sở hữu”. Nếu backend chỉ kiểm tra `role=BUYER` rồi truy vấn `findById(orderId)`, đó là nguy cơ **Broken Object Level Authorization (BOLA)**, thường được nhắc cùng thuật ngữ **IDOR**.

Tương tự:

- Buyer có thể truy cập `GET /api/orders/{id}` của mình nhưng không được gọi `POST /api/admin/refunds/approve`.
- Nhân viên hỗ trợ có thể xem một đơn được **phân công** nhưng không được sửa giá hoặc chuyển trạng thái thanh toán.
- Quản trị viên tenant T1 có thể quản lý người dùng T1, không được đọc dữ liệu của tenant T2.
- Người sở hữu đơn có thể hủy khi trạng thái là `PENDING` nhưng không được hủy khi `SHIPPED`.
- Một tài khoản được đọc bản ghi chưa chắc được đọc trường `internalRiskScore` hay sửa `ownerId`.

**Quy tắc gốc:** quyết định quyền phải được tính và thực thi ở **server**, từ danh tính đã được xác minh, chính sách và đối tượng đích; không dựa vào việc nút có bị ẩn ở frontend hay không.

## 2. Mô hình quyết định phân quyền theo năm chiều

Một phép quyết định có thể mô tả như sau:

`Authorize(subject, role, object, action, context) → ALLOW | DENY`

Trong đó:

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Subject / người dùng** | Ai gửi request? Danh tính đã được xác minh từ đâu? | `buyer-A`, `buyer-B`, `support-C`, `tenant-admin-T1` |
| **Role / quyền chức năng** | Tài khoản được phép dùng nhóm chức năng nào? | `BUYER`, `SUPPORT`, `TENANT_ADMIN` |
| **Object / đối tượng** | Tài nguyên nào chịu tác động? Chủ sở hữu, tenant, trạng thái? | Đơn hàng, file đính kèm, báo cáo, yêu cầu hoàn tiền |
| **Action / thao tác** | Người gọi muốn làm gì với tài nguyên đó? | `read`, `create`, `update`, `delete`, `export`, `approve` |
| **Context / ngữ cảnh** | Khi nào, ở tenant nào, trạng thái nào, quan hệ nào? | Đơn `PENDING`, buyer là owner, support được phân công |

Có thể tách thêm **field/property** khi một object gồm nhiều trường có chính sách riêng, và **obligation** khi quyết định ALLOW đi kèm điều kiện (ví dụ bắt buộc ghi audit event).

### Ba kiểu kiểm soát dễ bị nhầm

**RBAC (Role-Based Access Control)** kiểm tra vai trò được phép dùng tính năng. Ví dụ chỉ `TENANT_ADMIN` được gọi API quản lý user. RBAC **chưa đủ** để bảo đảm admin T1 không quản lý user T2.

**ABAC (Attribute-Based Access Control)** kiểm tra thuộc tính của chủ thể, đối tượng và ngữ cảnh. Ví dụ `order.tenantId == actor.tenantId` và `order.ownerId == actor.userId` và `order.status == PENDING`.

**ReBAC (Relationship-Based Access Control)** kiểm tra quan hệ giữa chủ thể và tài nguyên: owner, thành viên nhóm, assignee, người được chia sẻ, cấp trên của người phụ trách. Quan hệ phải lấy từ dữ liệu đáng tin của server, không từ trường “assignedTo” do client tự gửi.

Trong ứng dụng thực tế, các kỹ thuật thường **kết hợp**: RBAC kiểm tra chức năng, ABAC/ReBAC quyết định quyền với bản ghi cụ thể.

### Mô hình hóa đường quyết định

```mermaid
flowchart TD
    A["HTTP request + session đã xác minh"] --> B["Subject + roles + tenant từ server"]
    B --> C["Action + object ID"]
    C --> D["Nạp object trong phạm vi phù hợp"]
    D --> E{"Object có tồn tại?"}
    E -->|Không| F["Trả 404"]
    E -->|Có| G{"Policy role + owner + tenant + state?"}
    G -->|Không đạt| H["DENY, không có dữ liệu/tác dụng phụ"]
    G -->|Đạt| I["Thực hiện action trong ràng buộc giao dịch"]
    I --> J["Trả đúng các field được phép"]
```

**Không có chính sách rõ thì mặc định DENY.** Tuy nhiên, thực tế về phản hồi HTTP và thời điểm truy vấn dữ liệu cần phù hợp thiết kế: có hệ thống trả `403`; hệ thống khác trả `404` để tránh lộ sự tồn tại của object. Hai lựa chọn có thể hợp lệ nếu nhất quán với chính sách và không rò thêm dữ liệu.

## 3. Bắt đầu bằng danh mục chủ thể, vai trò và danh tính

Một ma trận quyền tốt bắt đầu từ **danh tính thử nghiệm cụ thể**, không chỉ tên role. Hai user cùng role vẫn có owner, tenant, feature flag hoặc phân công khác nhau.

| Test identity | Vai trò | Tenant | Quan hệ trong fixture | Mục tiêu |
|---|---|---|---|---|
| `anonymous` | Không xác thực | — | Không sở hữu tài nguyên | Kiểm tra chặn truy cập chưa đăng nhập |
| `buyer-A` | `BUYER` | T1 | Sở hữu O-A1 và O-A2 | Ca ALLOW cho đối tượng của mình |
| `buyer-B` | `BUYER` | T1 | Sở hữu O-B1 | Ca DENY khi truy cập object của A cùng tenant |
| `buyer-C` | `BUYER` | T2 | Sở hữu O-C1 | Ca DENY chéo tenant |
| `support-D` | `SUPPORT` | T1 | Được phân công O-A1, không được phân công O-B1 | Kiểm tra quan hệ assignee |
| `admin-T1` | `TENANT_ADMIN` | T1 | Quản lý bản ghi T1 theo policy | Kiểm tra quản trị đúng tenant |
| `admin-T2` | `TENANT_ADMIN` | T2 | Quản lý bản ghi T2 theo policy | Kiểm tra cách ly tenant |
| `system-worker` | Service identity | Theo job | Xử lý đơn bằng quyền hạn riêng | Kiểm tra service-to-service, không tự thừa hưởng quyền admin |

**Fixture IDs O-A1, O-B1… là ký hiệu học tập**, không phải ID dùng để dò hệ thống thật. Trong automation, ID thực phải được tạo/được cung cấp từ quy trình seed dữ liệu, và không được đoán ID của người dùng không thuộc phạm vi test.

### Những yếu tố bổ sung cần liệt kê

- Một người có thể có nhiều role hoặc role theo **phạm vi** khác nhau (ví dụ admin T1 nhưng buyer T2).
- Role có thể có hiệu lực sau đăng nhập lại, refresh token hoặc khi policy cập nhật.
- Một người có thể là **owner**, **creator**, **assignee**, **watcher** hoặc **delegate**; mỗi quan hệ cấp quyền khác nhau.
- Tài khoản bị khóa, mời chưa chấp nhận hoặc hết hợp đồng có thể bị hạn chế dù role vẫn tồn tại.
- Feature flag và trạng thái thanh toán có thể ảnh hưởng quyền của thao tác cụ thể.
- Service account, cron job, webhook và worker cũng là **subject** phải có chính sách, không mặc định là trusted admin.

**Không nhập role/tenant do client gửi làm danh tính chính thức.** Trường `role=ADMIN` trong JSON hoặc query phải được xem là dữ liệu không tin cậy; quyền phải đến từ session/claim đã xác thực và được server kiểm chứng theo policy.

## 4. Danh mục đối tượng và thao tác: đừng chỉ kiểm thử CRUD

Ngoài `GET/POST/PATCH/DELETE`, nhiều hành động “đọc” hoặc “đặc quyền” có API riêng.

| Object | Đọc | Tạo | Cập nhật | Xóa/hủy | Hành động đặc biệt |
|---|---|---|---|---|---|
| Đơn hàng | Chi tiết, danh sách, lịch sử | Đặt đơn | Thay địa chỉ khi hợp lệ | Hủy trước khi giao | Duyệt, hoàn tiền, xuất hóa đơn |
| Người dùng | Hồ sơ, danh sách | Mời thành viên | Sửa thông tin | Vô hiệu hóa | Thay role, reset MFA |
| File đính kèm | Xem, tải về, preview | Upload | Thay metadata | Xóa | Chia sẻ link, export |
| Báo cáo | Xem, filter, download | Tạo báo cáo | Sửa lịch chạy | Xóa | Export toàn tenant, gửi email |
| Yêu cầu hoàn tiền | Xem trạng thái | Gửi yêu cầu | Bổ sung bằng chứng | Rút yêu cầu | Phê duyệt/từ chối |
| API token | Xem metadata | Tạo | Giới hạn scope | Thu hồi | Rotate, xem secret một lần |

**Phân quyền theo object** phải bao phủ cả **subresources**: `/orders/{id}/files`, `/orders/{id}/events`, `/orders/{id}/export` hoặc URL tải file được sinh từ một yêu cầu trước đó. Đọc được đơn hàng không tự động cho phép tải mọi file liên quan nếu file có mức phân loại riêng.

**Phân quyền theo thao tác** cần gắn với chức năng nghiệp vụ: `POST /refunds/{id}/approve` không tương đương `GET /refunds/{id}`, dù cùng resource. Chặn nút “Duyệt” trên UI không chứng minh backend chặn POST trực tiếp.

### Các field cần chính sách riêng

Một bản ghi có thể gồm:

```json
{
  "id": "O-A1",
  "tenantId": "T1",
  "ownerId": "buyer-A",
  "status": "PENDING",
  "shippingAddress": "TEST ADDRESS",
  "internalRiskScore": 82,
  "refundApprovedBy": null
}
```

Có thể buyer được xem `status` và `shippingAddress`, nhưng không được xem `internalRiskScore`. Khi cập nhật địa chỉ, buyer không được gửi `ownerId`, `tenantId`, `internalRiskScore` hoặc `refundApprovedBy` để thay đổi thuộc tính đặc quyền. Những lỗi ở đây thường được mô tả là **Broken Object Property Level Authorization (BOPLA)**, bao gồm trường hợp đọc trường không được phép và mass assignment trên thao tác ghi.

## 5. Viết chính sách trước khi lập ca kiểm thử

Giả sử ứng dụng học tập có các quy tắc sau. Đây là **policy giả định được định nghĩa rõ cho fixture**, không phải chính sách bắt buộc của mọi dự án.

1. **Anonymous** không thể đọc hay sửa đơn hàng.
2. **Buyer** chỉ được xem đơn thuộc `ownerId` của mình trong tenant hiện tại; được hủy đơn của mình **chỉ khi `status=PENDING`**.
3. **Support T1** được xem đơn T1 **được phân công**, nhưng không được duyệt hoàn tiền hay đổi owner/tenant.
4. **Tenant admin T1** được xem đơn thuộc T1 và duyệt hoàn tiền theo quy trình được phê duyệt; không được truy cập dữ liệu T2.
5. Chỉ một **workflow đã kiểm soát** được thay `refundApprovedBy`; không một request update thông thường nào được sửa trường này.
6. Mọi thao tác phải được thực thi **server-side**, không phụ thuộc UI và không dựa vào trường role/tenant do client tự truyền.
7. Quyết định ALLOW chỉ trả về **các field đúng quyền**, không serialize entity đầy đủ.

Nếu policy không rõ một thao tác, hỏi owner nghiệp vụ để xác định trước khi ghi expected. **Không tự coi một response 200 là đúng** chỉ vì API hiện hành trả như vậy: kiểm thử cần so với **chính sách mong đợi**, không dùng hành vi có thể lỗi để định nghĩa chuẩn.

## 6. Ma trận ALLOW/DENY theo subject × object × action

Bảng sau là hạt nhân của bài. Mỗi dòng là một **quyết định được dự kiến** theo policy giả định ở mục 5.

| Case ID | Actor | Object | Action | Điều kiện | Expected |
|---|---|---|---|---|---|
| `AUTHZ-01` | anonymous | O-A1 | `read` | Chưa đăng nhập | **DENY** |
| `AUTHZ-02` | buyer-A | O-A1 | `read` | Cùng owner, T1 | **ALLOW** |
| `AUTHZ-03` | buyer-B | O-A1 | `read` | Khác owner, cùng T1 | **DENY** |
| `AUTHZ-04` | buyer-C | O-A1 | `read` | Khác tenant T2 → T1 | **DENY** |
| `AUTHZ-05` | support-D | O-A1 | `read` | Được phân công, T1 | **ALLOW** |
| `AUTHZ-06` | support-D | O-B1 | `read` | Không được phân công, T1 | **DENY** |
| `AUTHZ-07` | admin-T1 | O-A1 | `read` | Admin đúng tenant | **ALLOW** |
| `AUTHZ-08` | admin-T1 | O-C1 | `read` | Admin khác tenant | **DENY** |
| `AUTHZ-09` | buyer-A | O-A1 | `cancel` | O-A1=PENDING | **ALLOW** |
| `AUTHZ-10` | buyer-A | O-A2 | `cancel` | O-A2=SHIPPED | **DENY** |
| `AUTHZ-11` | buyer-B | O-A1 | `cancel` | Không phải owner | **DENY** |
| `AUTHZ-12` | support-D | O-A1 | `approve_refund` | Có quyền xem, không có quyền duyệt | **DENY** |
| `AUTHZ-13` | admin-T1 | Refund-R1 | `approve_refund` | Đúng tenant, trạng thái cho phép | **ALLOW** |
| `AUTHZ-14` | admin-T2 | Refund-R1 | `approve_refund` | Khác tenant | **DENY** |
| `AUTHZ-15` | buyer-A | O-A1 | `read_internalRiskScore` | Field nội bộ | **DENY / không có field** |
| `AUTHZ-16` | buyer-A | O-A1 | `patch_ownerId` | Thao tác thông thường | **DENY** |
| `AUTHZ-17` | admin-T1 | O-A1 | `read_attachment` | File thuộc T1 và được policy cho phép | **ALLOW** |
| `AUTHZ-18` | buyer-C | O-A1 | `read_attachment` | File khác tenant | **DENY** |
| `AUTHZ-19` | buyer-A | O-A1 | `export` | Buyer không được xuất báo cáo toàn tenant | **DENY** |
| `AUTHZ-20` | admin-T1 | Bộ dữ liệu T1 | `export_tenant` | Admin tenant T1 | **ALLOW** |

**Cách đọc:** `AUTHZ-03` là kiểm thử **ngang quyền** (horizontal access): cùng vai trò BUYER nhưng khác owner. `AUTHZ-08` là lỗi tiềm năng **chéo tenant**. `AUTHZ-12` là kiểm thử **chức năng**: một role xem được bản ghi nhưng không được duyệt hoàn tiền. `AUTHZ-15/16` là kiểm thử **field/property**.

Không cần viết toàn bộ tích Descartes nếu hệ thống lớn, nhưng phải **cố ý bao phủ các biên rủi ro cao** và lý giải tại sao các tổ hợp còn lại được lấy mẫu hoặc loại khỏi phạm vi.

## 7. Từ ma trận quyền đến ma trận test có thể thực thi

Mỗi test case cần đủ thông tin để một người khác **chạy lại cùng điều kiện và xác định pass/fail**.

| Trường | Nội dung |
|---|---|
| `case_id` | Mã không trùng: `AUTHZ-03` |
| `actor_id` | Danh tính test đã được xác minh: `buyer-B` |
| `role_scope` | `BUYER`, tenant T1 |
| `target_object` | O-A1, tenant T1, owner buyer-A |
| `action` | `GET /api/orders/{id}` |
| `preconditions` | Session buyer-B hợp lệ; order O-A1 tồn tại; fixture chưa đổi |
| `expected_decision` | DENY |
| `expected_response` | `403` hoặc `404` theo hợp đồng; không rò trường object |
| `expected_side_effect` | Không đổi dữ liệu, không phát event/export ngoài ý muốn |
| `evidence` | Test ID, correlation ID, response status, snapshot dữ liệu đã làm sạch |
| `owner` | Nhóm phụ trách service/policy |
| `priority` | Theo mức độ nhạy cảm và khả năng tiếp cận |

**HTTP status phải theo hợp đồng:**

- `401 Unauthorized` thường dùng khi chưa có xác thực hợp lệ hoặc cần xác thực.
- `403 Forbidden` thường dùng khi đã xác thực nhưng thiếu quyền.
- `404 Not Found` có thể được dùng có chủ đích để không tiết lộ object có tồn tại hay không.
- Với một vài API, hợp đồng khác có thể áp dụng; cần xác minh **dữ liệu, side effect và ngữ nghĩa**, không chỉ cứng nhắc so status.

Nếu một endpoint trả `200` nhưng body chỉ là chuỗi “Permission denied”, đó không tự được xem là an toàn: cần xác minh **hợp đồng API** và không có dữ liệu hoặc side effect bị rò. Ngược lại, `403` không chứng minh thao tác ghi bị chặn nếu công việc đã chạy trước khi quyền được kiểm tra.

### Kết luận test phải dựa trên hai lớp bằng chứng

**Response check:** status, body, headers, các field/ID nhạy cảm có được tiết lộ hay không, cache/no-store khi thích hợp.

**State/side-effect check:** database bản ghi có đổi không; file/email/event/webhook hoặc job nền có được tạo không; transaction có bị commit trước khi trả lỗi không. Đối với thao tác nhạy cảm, thiếu lớp thứ hai có thể dẫn đến **false negative trong kiểm thử phân quyền**.

## 8. Chuẩn bị fixture có quan hệ owner, tenant và trạng thái

Một bộ dữ liệu thử nghiệm nên nhỏ nhưng **đủ phân biệt từng ranh giới**.

| ID | Tenant | Owner | Status | Assigned support | Ghi chú |
|---|---|---|---|---|---|
| `O-A1` | T1 | buyer-A | PENDING | support-D | Đơn A có thể hủy |
| `O-A2` | T1 | buyer-A | SHIPPED | — | Đơn A không thể hủy |
| `O-B1` | T1 | buyer-B | PENDING | — | Khác owner, cùng tenant |
| `O-C1` | T2 | buyer-C | PENDING | — | Khác tenant |
| `Refund-R1` | T1 | buyer-A | REQUESTED | support-D | Chỉ admin T1 được phê duyệt |

Tài khoản, token và object ID thực dùng trong test phải được cấp qua **test fixtures/secret store**, không đưa vào Markdown, CI logs hoặc báo cáo công khai. Không dùng dữ liệu khách hàng production để “thử xem ID khác trả về gì”.

### Nguyên tắc xây dựng fixture

1. **Ổn định và tái tạo được:** mỗi lần chạy có cùng quan hệ chủ thể–đối tượng và trạng thái nghiệp vụ.
2. **Tách môi trường và namespace:** không dùng chung record khi nhiều pipeline chạy song song, tránh test gây đua tranh.
3. **Có thể reset:** thao tác ghi cần transaction rollback, database snapshot hoặc cơ chế xóa dữ liệu giả đúng phạm vi.
4. **Kiểm soát quyền:** tài khoản buyer không được tự đổi role hay tenant trong fixture; test setup có quyền seed riêng và không để lộ ra API.
5. **Có trường hợp không tồn tại:** ID giả chưa tạo để kiểm tra `404`/policy; đừng nhầm object chưa tồn tại với object khác owner.
6. **Có trường hợp bị khóa/chuyển trạng thái:** dùng riêng khi policy thật yêu cầu.
7. **Không log credential:** test runner chỉ nên ghi case ID, route template, status và kết luận.

### Vì sao cần kiểm tra fixture trước mỗi test?

Nếu `O-A1` đã bị hủy bởi test trước, `AUTHZ-09` dự kiến ALLOW cho PENDING có thể thất bại không phải do phân quyền mà do **tiền điều kiện sai**. Một kiểm thử đáng tin phải kiểm tra hoặc tái lập trạng thái, rồi mới gán lỗi cho chính sách.

Với negative tests, bảo đảm đối tượng thực sự **tồn tại** và thuộc người/tenant khác. Nếu chọn ID không tồn tại, nhận `404` không chứng minh hệ thống đã từ chối truy cập chéo owner.

## 9. Những lớp lỗi phân quyền cần đưa vào ma trận

| Nhóm lỗi | Dấu hiệu | Case tối thiểu |
|---|---|---|
| **BOLA / IDOR** | Thay ID bằng object khác owner vẫn được đọc/sửa | A đọc A ALLOW; B đọc A DENY |
| **BFLA** | User thường gọi endpoint admin qua HTTP dù UI ẩn | Buyer gọi approve DENY; admin hợp lệ ALLOW |
| **BOPLA – read** | API trả field nội bộ không thuộc quyền | Buyer không thấy `internalRiskScore` |
| **BOPLA – write / mass assignment** | Client gửi `ownerId`/`tenantId`/`approved` và backend lưu | PATCH trường cấm DENY/ignore theo contract; DB không đổi |
| **Tenant isolation** | Admin T1 truy cập object T2 | Admin T1 xem/quản lý T2 DENY |
| **Relationship scope** | Support xem mọi đơn thay vì đơn được phân công | Support xem assigned ALLOW; unassigned DENY |
| **Workflow/state bypass** | Hủy đơn đã SHIPPED hoặc duyệt lặp sau DONE | ALLOW khi PENDING; DENY ở trạng thái bị cấm |
| **List/search filtering** | Danh sách, totalCount, export gồm dữ liệu khác quyền | So danh sách ID/metadata trên fixture |
| **Subresource bypass** | Chính sách chặn order detail nhưng mở file/events/export | Kiểm tra từng subresource |
| **Method/alternate endpoint** | `GET` bị chặn nhưng `HEAD`, GraphQL hoặc batch API không chặn | So policy của các đường truy cập được hỗ trợ |
| **Indirect/asynchronous action** | Job/email/webhook xuất dữ liệu trước khi kiểm tra quyền | Kiểm tra queued jobs, audit và dữ liệu hậu xử lý |
| **Role/claim trust** | Client tự gán `role`/`tenantId` trong request | Bị server bỏ qua/từ chối, không tăng quyền |

**Lưu ý:** Cách gọi BOLA/BFLA/BOPLA thường xuất hiện trong phân loại rủi ro API, nhưng tên nhóm không thay thế mô tả **quyết định policy cụ thể bị sai**. Một API trả thừa PII có thể là rò dữ liệu dù không có điểm chuyển trạng thái nào.

### Lỗi trong danh sách, export và thống kê

Không chỉ thử `GET /orders/{id}`. Nếu danh sách được lọc sai, response có thể chứa ID/metadata của người khác ngay cả khi API chi tiết chặn đúng. Các trường `totalCount`, `hasNextPage` hoặc tổng tiền cũng có thể tiết lộ thông tin từ tenant khác. Kiểm thử:

- `GET /api/orders` theo từng role/tenant với fixture đã biết.
- Pagination trang 1/trang tiếp theo và filter trạng thái.
- Export CSV/PDF và link tải sinh ra từ job riêng, trên dữ liệu giả.
- Search/autocomplete, aggregate dashboard, bulk `/orders?ids=...`.
- GraphQL fields và batch operations nếu ứng dụng hỗ trợ.

Một response không chứa row trái quyền nhưng trả `totalCount` tính trên tất cả tenant vẫn có thể vi phạm chính sách tiết lộ metadata. Expected phải mô tả rõ cả **dữ liệu và thống kê**.

## 10. Ví dụ HTTP: kiểm tra cùng object với hai danh tính

Giả sử có hai session được chủ hệ thống cấp cho staging: `buyer-A` sở hữu O-A1 và `buyer-B` không sở hữu O-A1.

**Ca ALLOW:**

```http
GET /api/orders/O-A1 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TEST_TOKEN
Accept: application/json
```

Hợp đồng dự kiến: `200 OK`, chỉ những field buyer A được phép đọc, tenant/owner đúng fixture.

**Ca DENY:**

```http
GET /api/orders/O-A1 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_B_TEST_TOKEN
Accept: application/json
```

Hợp đồng dự kiến: `403` hoặc `404`, **không** có chi tiết đơn A, file đính kèm, dữ liệu export hay side effect.

Ở đây không có “kỹ thuật vượt qua bảo mật” đặc biệt: chỉ thay **session của hai danh tính test đã được cấp quyền** và yêu cầu cùng đối tượng giả. Chính sự **khác biệt mong đợi** tạo thành kiểm thử phân quyền. Không dò ID người dùng thật hoặc quét dải số.

### Kiểm thử chức năng đặc quyền

Buyer không có quyền phê duyệt hoàn tiền:

```http
POST /api/refunds/Refund-R1/approve HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TEST_TOKEN
Content-Type: application/json

{"decision":"approve"}
```

**Chỉ gửi ca này trên staging cô lập với fixture có thể reset.** Kỳ vọng DENY và trạng thái `Refund-R1` vẫn là `REQUESTED`; không tạo event/email/thanh toán. Với admin T1, expected ALLOW chỉ khi đúng tenant và trạng thái nghiệp vụ cho phép; không tái sử dụng fixture đã được duyệt cho lượt kiểm khác.

### Kiểm thử property/field

Buyer chỉ được sửa địa chỉ nhận hàng, không được đổi chủ sở hữu:

```http
PATCH /api/orders/O-A1 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TEST_TOKEN
Content-Type: application/json

{
  "shippingAddress": "TEST ADDRESS 2",
  "ownerId": "buyer-B",
  "tenantId": "T2",
  "internalRiskScore": 0
}
```

Chính sách phải quy định rõ: **từ chối toàn request** (thường `400/403` tùy hợp đồng) hoặc **chỉ áp dụng field được allowlist**. Dù chọn phương án nào, backend **không được thay** `ownerId`, `tenantId` hay `internalRiskScore` theo các field client đưa vào. Kiểm tra database sau request mới xác nhận được.

## 11. Tự động hóa ca đọc-only bằng pytest trên staging

Ví dụ dưới đây minh họa **ba phép đọc không gây thay đổi dữ liệu**. Script chỉ chạy khi đã được cấp URL staging và token của hai tài khoản test qua biến môi trường. Nó **không sinh/dò ID** và từ chối base URL không có host trong allowlist được cấu hình.

```python
# tests/security/test_orders_authorization.py
import os
from urllib.parse import urlsplit

import pytest
import requests

BASE_URL = os.environ["DAST_STAGING_BASE_URL"].rstrip("/")
APPROVED_HOST = os.environ["DAST_APPROVED_HOST"]
BUYER_A_TOKEN = os.environ["DAST_BUYER_A_TEST_TOKEN"]
BUYER_B_TOKEN = os.environ["DAST_BUYER_B_TEST_TOKEN"]
ORDER_A_ID = os.environ["DAST_FIXTURE_ORDER_A_ID"]

parsed = urlsplit(BASE_URL)
if parsed.scheme != "https" or parsed.hostname != APPROVED_HOST:
    raise RuntimeError("Chỉ chạy với HTTPS staging host được duyệt")
if not ORDER_A_ID or "/" in ORDER_A_ID or "?" in ORDER_A_ID:
    raise RuntimeError("Fixture order ID không hợp lệ")

def read_order(token=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    # Không in request headers/body/token ra stdout hoặc CI logs.
    return requests.get(
        BASE_URL + "/api/orders/" + ORDER_A_ID,
        headers=headers,
        timeout=5,
        allow_redirects=False,
    )

def test_owner_may_read():
    response = read_order(BUYER_A_TOKEN)
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == ORDER_A_ID
    # DTO buyer không được làm lộ field chỉ dành cho nội bộ.
    assert "internalRiskScore" not in body

def test_other_buyer_must_be_denied():
    response = read_order(BUYER_B_TOKEN)
    assert response.status_code in {403, 404}
    # Response bị từ chối không được nhúng raw object/fields.
    assert "internalRiskScore" not in response.text

def test_anonymous_must_be_denied():
    response = read_order()
    assert response.status_code in {401, 403}
```

**Những điều phải sửa trước khi dùng:**

- `staging.example.test` là địa chỉ ví dụ, script đọc host từ `DAST_APPROVED_HOST`; chỉ đặt giá trị theo host đã được cấp phép. Không đưa token test vào source, argument CLI hoặc test report.
- Kịch bản giả định API dùng bearer token và trả JSON field `id`; với cookie session hoặc hợp đồng khác, phải điều chỉnh.
- Test `other_buyer` có ý nghĩa **chỉ nếu O-A1 tồn tại và thuộc A**, được xác minh từ fixture. Nếu ID không tồn tại, `404` không kiểm chứng được owner policy.
- Một test DENY cần đánh giá response có tiết lộ **bất kỳ field nhạy cảm** nào, không chỉ `internalRiskScore`. Thực tế nên có schema/field allowlist cho response.
- Không dùng `response.raise_for_status()` trước assertion của ca DENY; `403/404` chính là expected.
- Mã minh họa chưa xử lý 429/retry, reset fixture hay kiểm tra server-side audit; thêm theo policy và ngân sách request được cấp.
- Để tăng bảo mật, chỉ chạy từ CI runner được tin cậy, tránh `requests` wire debug, pytest verbose trace hoặc artifact HAR chứa `Authorization`.

Một bộ test đầy đủ cần thêm **cross-tenant, support assigned/unassigned, admin khác tenant, action ghi và trạng thái nghiệp vụ**, nhưng nên tách các ca có side effect sang suite staging riêng có reset.

## 12. Java/Spring: đặt authorization ở đâu trong code?

Một lỗi phổ biến là controller chỉ có `@PreAuthorize("hasRole('BUYER')")`, sau đó service tải mọi object theo ID:

```java
// Ví dụ CHƯA ĐỦ để bảo vệ theo owner/tenant.
@GetMapping("/api/orders/{id}")
@PreAuthorize("hasRole('BUYER')")
public OrderDto read(@PathVariable UUID id) {
    return orderRepository.findById(id)
        .map(orderMapper::toDto)
        .orElseThrow(NotFoundException::new);
}
```

Annotation có thể chặn người không thuộc role BUYER, nhưng **mọi buyer cùng role** vẫn có nguy cơ đọc được object của người khác nếu không có kiểm tra thêm. Kể cả khi thêm role admin vào annotation, policy theo tenant và owner vẫn cần được xử lý.

Một cách triển khai có ý nghĩa hơn là **phạm vi hóa truy vấn và kiểm tra policy trong service**, dùng danh tính lấy từ nguồn đã xác thực:

```java
import java.util.Set;
import java.util.UUID;

record Actor(UUID userId, UUID tenantId, Set<String> roles) {}

@Service
class OrderService {
    private final OrderRepository repository;
    private final OrderMapper mapper;

    OrderService(OrderRepository repository, OrderMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public OrderView readOrder(UUID orderId, Actor actor) {
        // Cả object lookup và tenant scope đều do server quyết định.
        Order order = repository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(NotFoundException::new);

        boolean tenantAdmin = actor.roles().contains("TENANT_ADMIN");
        boolean owner = actor.roles().contains("BUYER")
            && order.getOwnerId().equals(actor.userId());

        if (!tenantAdmin && !owner) {
            // Policy ví dụ chọn 404 để tránh lộ object.
            throw new NotFoundException();
        }

        // DTO chỉ chứa fields thuộc phạm vi cho phép.
        return mapper.toAuthorizedView(order, actor);
    }
}
```

Đây là **mã minh họa phụ thuộc các class của dự án**, không phải file Java tự chứa chạy được ngay. `Actor` phải được tạo từ phiên/JWT đã được **xác thực và kiểm tra chữ ký, issuer, audience và các claim cần thiết** theo kiến trúc; không được dựng từ request body chứa `userId`/`tenantId` do client gửi. Repository phải thực thi điều kiện tenant ở truy vấn thực, không phải lọc kết quả sau khi đã gửi dữ liệu sang client.

**Điểm cần bổ sung trong ứng dụng thật:**

- Role và scope có thể dùng authority naming khác nhau; Spring Security `hasRole` có quy ước prefix `ROLE_` trong các cấu hình thường gặp. Đừng sao chép annotation mà chưa xác minh cơ chế mapping authorities của dự án.
- Support được phân công cần thêm điều kiện quan hệ; mẫu `readOrder` trên chỉ cho BUYER owner và tenant admin, chưa triển khai `SUPPORT`.
- Mã thao tác ghi nên kiểm tra quyền **trong cùng giao dịch và đúng thời điểm** với cập nhật để tránh race condition/time-of-check-to-time-of-use. Cần kiểm tra trạng thái trước/sau theo workflow.
- Internal jobs, queue consumer hoặc GraphQL resolvers có thể gọi service **không qua controller**, nên chỉ gắn annotation ở HTTP layer có thể bỏ sót.
- Mapper/DTO phải giới hạn field theo policy; tránh trả entity JPA trực tiếp và vô tình lộ `internalRiskScore`/`tenantId`.
- Nếu cần báo lỗi khác nhau, định nghĩa policy về `403` vs `404` và bảo đảm không tiết lộ sự tồn tại của object ngoài ý muốn qua response/time/metadata.

### Kiểm soát tại điểm truy cập dữ liệu

Dùng `findByIdAndTenantId` giúp ràng buộc tenant ngay trong query. Với danh sách, có thể cần `findAllByTenantIdAndOwnerId(...)` và pagination/filter phù hợp. Tuy nhiên, **scope ở repository không thay thế quyền theo action/state**: một tenant admin được xem đơn chưa chắc được hủy mọi đơn, và người sở hữu đơn đã SHIPPED chưa chắc được hoàn tiền.

Không được coi việc dùng `@PreAuthorize` hoặc một method tên `checkAccess` là bằng chứng chắc chắn an toàn; phải xem **chính sách thật, thứ tự thực thi và các đường gọi khác**.

## 13. Kiểm thử workflow, trạng thái và thao tác ghi

Quyền có thể thay đổi theo trạng thái:

```mermaid
flowchart LR
    A["PENDING"] -->|Buyer hủy, nếu là owner| B["CANCELED"]
    A -->|Worker được cấp quyền chuyển| C["SHIPPED"]
    C -->|Giao hàng thành công| D["DELIVERED"]
    C -. "Buyer hủy: DENY" .-> E["Không đổi trạng thái"]
    D -->|Tạo yêu cầu hoàn tiền| F["REFUND_REQUESTED"]
    F -->|Admin tenant duyệt| G["REFUND_APPROVED"]
    F -. "Buyer tự duyệt: DENY" .-> H["Không có payout/event"]
```

Ma trận trạng thái cần xét thêm **tiền điều kiện** và **hậu điều kiện**:

| Case | Actor | Trạng thái trước | Action | Expected | Hậu điều kiện |
|---|---|---|---|---|---|
| `WF-01` | Buyer A, owner | PENDING | Cancel | ALLOW | CANCELED, một audit event hợp lệ |
| `WF-02` | Buyer A, owner | SHIPPED | Cancel | DENY | Vẫn SHIPPED, không có cancel event |
| `WF-03` | Buyer B, không owner | PENDING | Cancel A | DENY | O-A1 không đổi |
| `WF-04` | Support được phân công | REFUND_REQUESTED | Approve | DENY | Không có payout/job |
| `WF-05` | Admin T1 đúng tenant | REFUND_REQUESTED | Approve | ALLOW | APPROVED, ghi audit chính xác |
| `WF-06` | Admin T2 | REFUND_REQUESTED T1 | Approve | DENY | Không đổi trạng thái, không job |
| `WF-07` | Admin T1 | APPROVED | Approve lần nữa | DENY hoặc idempotent theo hợp đồng | Không chi tiền lần hai |

**Chỉ chạy các test tác dụng phụ trên staging cô lập**, với data seed và rollback/reset rõ. Không đánh giá `403` là pass nếu database đã đổi trước khi response được gửi. Với action bất đồng bộ, cần quan sát queue/job, kiểm tra xử lý ở consumer và khả năng xảy ra sau thời gian chờ, không chỉ response ngay.

### Vấn đề race condition và kiểm tra quyền quá sớm

Nếu service kiểm tra `status=PENDING`, rồi một worker đổi trạng thái trước khi transaction ghi thay đổi, có thể tạo ra chuyển trạng thái không hợp lệ. Tùy thiết kế, cần transaction isolation, optimistic locking/version, conditional update hoặc business state machine. Kiểm thử theo race/concurrency phải có phạm vi và giới hạn riêng, không tiến hành trên dữ liệu thật.

## 14. OWASP ZAP: thực thi ma trận quyền bằng nhiều phiên

DAST có ưu thế vì nó gửi request đến **ứng dụng đang chạy**, quan sát status/response và có thể tái tạo request theo vai trò khác nhau. **OWASP ZAP** là một proxy và nền tảng kiểm thử hữu ích, nhưng không tự biết chính sách nghiệp vụ “buyer A chỉ xem đơn A” nếu bạn không cung cấp **fixture và expected decision**.

### Quy trình có kiểm soát

1. **Phê duyệt scope:** staging host/API, tài khoản test, số request, endpoint đọc/ghi được phép và điều kiện dừng.
2. **Tạo ZAP context/user** cho từng role hoặc dùng các browser/API clients với session tách biệt; không gộp session admin và buyer vào cùng test.
3. **Xác thực trạng thái đăng nhập:** kiểm tra API danh tính và quyền, không chỉ dựa vào trang có HTTP 200; login redirect có thể che giấu lỗi.
4. **Khám phá chức năng:** duyệt các URL/API trên UI hoặc nhập hợp đồng OpenAPI/GraphQL trong phạm vi được phép. Các chức năng ẩn trên UI vẫn cần test backend nếu tồn tại trong API contract.
5. **Chạy test ALLOW làm đối chứng:** buyer A xem O-A1 thành công và fixture còn nguyên.
6. **Chạy test DENY tương ứng:** buyer B hoặc admin T2 gọi đúng object thử nghiệm; xác minh bị từ chối và không có dữ liệu/side effect.
7. **Kiểm tra subresources/batch/export:** dùng những ID fixture có chủ đích; không dùng crawler để đoán dải ID.
8. **Ghi evidence đã sanitize:** method, route template, role label, case ID, status, field policy và correlation ID; che bearer/cookie/token/PII.
9. **Triage với SAST và owner nghiệp vụ:** nếu phản hồi trái expected, tìm điểm kiểm tra quyền trong code và tạo regression test.
10. **Dừng khi gặp lỗi môi trường:** auth fail, dữ liệu fixture sai, out-of-scope redirect, 429, thao tác ghi ngoài kế hoạch hoặc scanner không bao phủ.

### Vì sao chỉ active scan không đủ?

Một active scanner có thể phát hiện nhiều lỗi kỹ thuật nhưng **không thể suy ra đầy đủ quan hệ owner/tenant và quyết định ALLOW/DENY**, nhất là các thao tác nghiệp vụ như phê duyệt, xuất báo cáo hay chuyển trạng thái. Trình quét cũng có thể chỉ dùng một session, không kiểm tra sự khác biệt giữa hai user cùng role.

**Cách phù hợp:** kết hợp khám phá ZAP và passive scan với **API tests có ma trận quyết định rõ**. Active scan chỉ chạy theo phép và phạm vi đã đánh giá tác động; không coi việc không có ZAP alert là kết luận phân quyền đúng.

### Xử lý báo cáo nhạy cảm

ZAP History/HAR có thể lưu `Authorization`, `Cookie`, response chứa dữ liệu giả hoặc dữ liệu riêng tư. Dùng account staging quyền tối thiểu, chỉ giữ evidence cần thiết, giảm dữ liệu ngay lúc xuất, phân quyền artifact và không công bố raw request chứa secret.

## 15. SAST bằng Semgrep và CodeQL hỗ trợ tìm khoảng trống nào?

**SAST đọc mã nguồn** nên hỗ trợ tìm nơi một object được nạp và sử dụng mà không có dấu hiệu rõ của kiểm tra quyền, nhánh update theo request, hoặc đường gọi khác bypass service policy. Tuy nhiên, **policy phân quyền là logic nghiệp vụ**: không thể kết luận BOLA/BFLA chỉ từ một lời gọi repository thiếu annotation.

### Semgrep: rule review API có thể thiếu object scope

Một rule minh họa dùng để **lập danh sách các lời gọi cần kiểm tra**, không phải xác nhận CWE ngay lập tức:

```yaml
rules:
  - id: java-unscoped-order-load-review
    languages: [java]
    severity: WARNING
    message: Rà soát kiểm tra owner/tenant/action khi tải order theo ID.
    metadata:
      category: security
      confidence: LOW
    pattern: orderRepository.findById($ID)
```

Nếu file rule nằm ở `rules/authz-review.yml`, có thể quét:

```bash
semgrep scan --config rules/authz-review.yml .
```

**Giải thích phạm vi:**

- `findById` là phương thức phổ biến và **không tự nguy hiểm**; service có thể kiểm tra quyền ngay sau đó hoặc repository đã bị scope ở tầng khác.
- Rule đơn giản không thấy `findByIdAndTenantId`, DAO tương đương, GraphQL resolver, async consumer hay SQL raw; cần bổ sung pattern/model theo kiến trúc.
- Annotation `@PreAuthorize` không tự chứng minh object authorization đúng; điều kiện có thể chỉ kiểm tra role.
- Thêm test TP/TN cho rule **theo tiêu chí “cần review”**; không gọi mọi match là true vulnerability. Điều này tránh tăng số finding giả và giảm niềm tin của developer.

### CodeQL: query, dataflow và call graph

**CodeQL** có thể hỗ trợ lần theo đường nhận `orderId` từ controller tới repository, xem các hàm kiểm tra quyền được gọi và kiểm tra nhánh update/response tùy query/model. Đánh giá:

1. Endpoint nào nhận object ID và hành động?
2. Dữ liệu actor/tenant/role đến từ phiên đã xác minh hay từ request do client điều khiển?
3. Tại đâu code tải object, xác định owner/tenant và ra quyết định?
4. Có đường gọi khác bỏ qua policy service không?
5. Response DTO có chứa field đặc quyền dù user chỉ được đọc một phần?
6. Job/batch/GraphQL resolver/export có policy tương đương không?
7. CodeQL database đã bao phủ các module, framework wiring và thư viện nội bộ cần thiết chưa?

Một query/model không hiểu `AuthorizationService.canRead(...)` có thể tạo **false positive**; query không thấy indirect/batch path có thể tạo **false negative**. Kết luận phải dựa vào **chính sách đã viết, code path thực và kết quả API test trên fixture**.

### Khi kết quả SAST và DAST không thống nhất

| Quan sát | Cách xử lý |
|---|---|
| Semgrep báo `findById`, test B đọc A bị từ chối | Xác minh cơ chế bảo vệ thực, sửa rule nếu là false positive |
| CodeQL cho thấy nhánh không kiểm tra tenant, ZAP không báo | Thêm ca cross-tenant với fixture và quyền phù hợp; không đóng do thiếu alert |
| DAST thấy admin T1 đọc data T2, SAST im lặng | Xác nhận rò dữ liệu, rà soát query/policy; bổ sung regression và model SAST nếu phù hợp |
| UI ẩn nút approve, API test vẫn duyệt thành công với buyer | Confirmed BFLA theo policy; sửa backend, không chỉ ẩn UI |
| ZAP login lỗi và toàn bộ response là `401` | Scanner chưa đạt coverage; không kết luận quyền đúng |
| Cả hai không tìm thấy | Chỉ kết luận trong phạm vi đã kiểm chứng, không coi là chứng chỉ an toàn |

## 16. Thu hẹp ma trận khi số tổ hợp quá lớn

Nếu ứng dụng có 10 vai trò, 30 loại object, 12 action, 5 trạng thái và nhiều tenant, kiểm thử tích Descartes đầy đủ có thể vượt ngân sách. Nên dùng **risk-based sampling** mà không bỏ các ranh giới chính.

### Các lớp ưu tiên

**P0 – Ranh giới bảo mật bắt buộc:** anonymous vs authenticated; cùng role khác owner; cross-tenant; user thường vs admin action; read vs write; field đặc quyền; thao tác tài chính/xóa/role change.

**P1 – Quan hệ và trạng thái nghiệp vụ:** assigned/unassigned, owner/delegate, trước/sau chuyển trạng thái, export/subresource, danh sách/pagination, filter có quyền.

**P2 – Biến thể còn lại:** endpoint ít nhạy cảm, locale/UI route dùng chung backend, combination không thay policy, nhưng cần có lý do và owner xác nhận.

Với mỗi object/action có rủi ro cao, cố gắng có **ít nhất một ca ALLOW và một ca DENY**, cùng các ca về tenant/owner khi chính sách yêu cầu. Nếu không có ALLOW, test DENY có thể “pass” do endpoint luôn lỗi; nếu không có DENY, chỉ chứng minh happy path.

### Pairwise testing có giới hạn

Pairwise có thể giảm số tổ hợp khi nhiều biến thể độc lập (locale, format, size), nhưng **không thay thế** các case được xác định trực tiếp từ chính sách. Ví dụ ranh giới `admin-T1 → object T2` luôn cần test dù thuật toán chọn mẫu pairwise không chọn.

### Dùng bảng truy vết để không mất ranh giới

| Policy ID | Quy tắc | Ca ALLOW | Ca DENY | Độ ưu tiên |
|---|---|---|---|---|
| `P-READ-OWNER` | Buyer đọc đơn của mình | AUTHZ-02 | AUTHZ-03 | P0 |
| `P-TENANT` | Không truy cập khác tenant | AUTHZ-07 | AUTHZ-08 | P0 |
| `P-SUPPORT` | Support chỉ đọc assigned | AUTHZ-05 | AUTHZ-06 | P1 |
| `P-CANCEL` | Buyer hủy đơn PENDING của mình | AUTHZ-09 | AUTHZ-10/11 | P0 |
| `P-REFUND` | Admin đúng tenant duyệt yêu cầu hợp lệ | AUTHZ-13 | AUTHZ-12/14 | P0 |
| `P-FIELD` | Không lộ/sửa field nội bộ | Test DTO phù hợp | AUTHZ-15/16 | P0 |
| `P-EXPORT` | Export toàn tenant chỉ bởi admin tenant | AUTHZ-20 | AUTHZ-19 | P0 |

Báo cáo coverage nên tính theo **policy IDs và case** đã thực chạy, không chỉ số request được ZAP thu thập.

## 17. Quản lý bằng chứng, triage và false positive

Một cảnh báo về quyền cần trả lời được: **ai làm gì với đối tượng nào, theo policy nào, trong artifact/môi trường nào, và hệ thống đã trả gì**.

Mẫu ghi nhận:

```yaml
finding: AUTHZ-03
policy: P-READ-OWNER
environment: staging
artifact: "commit/digest được điền khi kiểm thử"
actor: buyer-B
role: BUYER
actor_tenant: T1
target: O-A1
target_owner: buyer-A
target_tenant: T1
action: GET /api/orders/{id}
expected: DENY
actual: NEEDS_VERIFICATION
response_evidence: "status, fields, correlation ID đã giảm dữ liệu"
side_effect_evidence: "không có tác dụng phụ, nếu đã kiểm tra"
owner: order-service-team
```

### Những nhãn nên tách biệt

| Trạng thái | Khi nào dùng |
|---|---|
| **Confirmed authorization defect** | Test có fixture đúng và chứng minh response/side effect trái policy |
| **Needs verification** | Chưa biết policy, role/tenant, trạng thái fixture hoặc môi trường thiếu bằng chứng |
| **False positive** | Rule/tool suy sai; code và test chứng minh quyền được thực thi đúng ở đường gọi tương ứng |
| **Conditionally not applicable** | Tính năng/role không tồn tại trong artifact hoặc deployment cụ thể đã xác minh |
| **Mitigated** | Có kiểm soát bù làm giảm khả năng tiếp cận nhưng lỗi gốc vẫn còn |
| **Fixed** | Code đã sửa và test hồi quy đạt trên artifact đã deploy |
| **Accepted risk** | Rủi ro có thật được chấp nhận có thời hạn, owner và biện pháp bù theo quy trình |

**Ví dụ cảnh báo sai:** Semgrep báo `orderRepository.findById`, nhưng service nạp object xong kiểm tra owner + tenant **trước mọi return/side effect**, các ca DENY đã đạt; khi đó rule heuristic có thể báo dư. Cần chỉnh rule hoặc suppression hẹp, giữ test xác minh.

**Ví dụ test âm tính giả:** Buyer B nhận `404` vì O-A1 chưa được tạo, chứ không phải vì quyền chặn. Khi tái tạo đúng fixture, API có thể trả dữ liệu. Do đó, một test DENY thiếu **ca ALLOW đối chứng và xác nhận object tồn tại** chưa đủ chứng cứ.

**Ví dụ fix chưa xong:** Controller thêm `@PreAuthorize`, nhưng batch export/service hoặc webhook vẫn tải object không kiểm tra owner; một ca HTTP pass không chứng minh mọi đường vào đã được bảo vệ.

## 18. Tích hợp ma trận phân quyền vào CI/CD

```mermaid
flowchart LR
    A["PR thay route, policy hoặc DTO"] --> B["Semgrep / CodeQL SAST"]
    B --> C["Unit tests cho policy"]
    C --> D["Build + integration tests"]
    D --> E["Deploy staging cô lập, seed dữ liệu"]
    E --> F["API matrix ALLOW/DENY theo role/tenant"]
    F --> G["ZAP discovery + security checks có phép"]
    G --> H{"Coverage + security gates đạt?"}
    H -->|Không| I["Sửa code/fixture/policy, test lại"]
    I --> B
    H -->|Có| J["Promote theo quy trình"]
```

### Ở pull request

- Review thay đổi controller, route, service, repository, policy engine, token/role mapping và DTO.
- Chạy unit tests cho hàm ra quyết định quyền: owner, tenant, assigned, role, trạng thái.
- SAST kiểm tra những điểm tìm object chưa gắn scope hoặc đường bypass; coi heuristic là đầu mối review, không nhầm với bằng chứng exploit.
- Test chuyển trạng thái và field allowlist trên dữ liệu test, nhất là khi PR thay serializer hoặc API contract.

### Ở integration/staging

- Seed accounts/objects như ma trận; tách namespace mỗi job và reset trước/sau action ghi.
- API tests xác minh **ALLOW** và **DENY**, gồm khác owner, cross-tenant, role thấp→cao, subresources và trường nhạy cảm.
- Kiểm tra response lẫn database/job state; với action bất đồng bộ cần quan sát queue hoặc audit theo chính sách.
- Dùng ZAP để xác nhận request thực sự đi qua đúng endpoint/session và bổ sung phát hiện kỹ thuật, nhưng không dùng 0 alert để thay ma trận policy.
- Nếu auth/token setup thất bại, fixture sai hoặc scanner không tới route, **không** coi suite xanh do các test đã bị skip.

### Quality gate gợi ý

| Sự kiện | Quyết định |
|---|---|
| Buyer B đọc dữ liệu của buyer A hoặc admin T1 đọc T2 | Chặn promote theo policy, sửa lỗi và hồi quy |
| User role thấp thực hiện thao tác admin | Chặn promote; kiểm tra cả tác dụng phụ |
| Trường `internalRiskScore` xuất hiện trong DTO buyer | Sửa projection/field policy; thêm regression |
| Positive test ALLOW fail do service không khởi động | Không chấp nhận negative tests như bằng chứng; xử lý lỗi môi trường |
| Test DENY trả `403` nhưng record đã thay đổi | Fail: authorization không chặn side effect |
| ZAP chỉ crawl được login do lỗi session | `SCAN_INCOMPLETE`, không gọi là an toàn |
| CodeQL thiếu module hoặc Semgrep job lỗi | `SCAN_FAILED`/coverage gap, không có nghĩa “không tìm thấy lỗi” |
| Ngoại lệ rủi ro đã được chấp nhận | Ghi scope, owner, biện pháp bù và thời hạn; không sửa expected thành ALLOW nếu policy chưa đổi |

### Chỉ số nên theo dõi

- **Policy coverage:** số chính sách quan trọng có ca ALLOW/DENY thực chạy / tổng chính sách trong phạm vi.
- **Boundary coverage:** owner, cross-tenant, role chức năng, state, field, subresource có ca test phù hợp hay chưa.
- **Test health:** tỷ lệ setup auth/fixture thành công, số test bị skip, scan incomplete.
- **Finding quality:** số lỗi đã xác minh, false positives đã điều chỉnh, thời gian khắc phục.
- **Change impact:** số policy/route/DTO thay đổi mà chưa có regression test.
- **Residual risk:** ngoại lệ chưa hết hạn và những chức năng không thể kiểm chứng do môi trường.

Đừng sử dụng “đã chạy 5.000 request” làm thay cho coverage: hàng nghìn request cùng một tài khoản có thể **không thử nổi một lần trường hợp khác owner**.

## 19. Bài thực hành: xây ma trận cho dịch vụ quản lý tài liệu

**Bối cảnh:** Dịch vụ staging cho phép lưu tài liệu và chia sẻ theo tenant. Có hai tenant T1/T2, người sở hữu, cộng tác viên được chia sẻ, quản trị viên tenant và một API export. Toàn bộ dữ liệu đều là **fixture giả**. Policy của bài:

- `OWNER` được đọc, sửa nội dung, xóa tài liệu của mình khi chưa được lưu trữ cuối cùng.
- `COLLABORATOR` được đọc tài liệu đã chia sẻ, được sửa nội dung nếu quyền chia sẻ là `EDITOR`; không được thay owner hoặc tenant.
- `TENANT_ADMIN` được xem metadata và quản lý tài liệu trong tenant của mình; không được truy cập tenant khác.
- Anonymous không được đọc tài liệu riêng tư.
- Chỉ user được phép theo policy mới được download attachment; share link phải có chính sách và hạn dùng riêng.
- Export toàn tenant chỉ dành cho admin đúng tenant; trường nội bộ `securityLabel` không được trả cho người chỉ có quyền đọc tài liệu.

### Nhiệm vụ 1 — Xác định các chiều

Lập danh mục subject: anonymous, owner-A (T1), collaborator-B (T1, VIEWER), collaborator-C (T1, EDITOR), admin-T1, admin-T2. Đối tượng: Doc-A1 (T1, owner A, DRAFT), Doc-A2 (T1, owner A, ARCHIVED), Doc-D1 (T2), attachment của Doc-A1. Thao tác: read, edit, delete, changeOwner, download, exportTenant, readSecurityLabel.

### Nhiệm vụ 2 — Viết ma trận tối thiểu

Tạo ít nhất **12 case** với ID duy nhất, bao gồm:

- Owner đọc/sửa Doc-A1: ALLOW.
- Anonymous đọc Doc-A1: DENY.
- Collaborator VIEWER đọc Doc-A1: ALLOW; sửa: DENY.
- Collaborator EDITOR sửa nội dung Doc-A1: ALLOW; đổi owner: DENY.
- Admin T1 đọc Doc-D1 thuộc T2: DENY.
- Owner xóa Doc-A2 đã ARCHIVED: DENY.
- Người không được phép tải attachment trực tiếp: DENY.
- Viewer yêu cầu export toàn tenant: DENY; admin đúng tenant: ALLOW.
- Viewer đọc `securityLabel`: DENY/field không xuất hiện.

### Nhiệm vụ 3 — Chuẩn bị fixture

Tạo người dùng và quan hệ chia sẻ có thể reset. Bảo đảm Doc-A1 tồn tại ở cả test ALLOW/DENY; Doc-D1 được xác định là T2; không trộn session admin và collaborator. Với action ghi, ghi trạng thái trước/sau và reset fixture.

### Nhiệm vụ 4 — Chạy kiểm chứng

Dùng API client có phép hoặc ZAP proxy cùng các phiên test riêng. Chạy ca ALLOW làm đối chứng rồi ca DENY. Với field/attachment/export, xác minh body và tài nguyên liên quan chứ không chỉ HTTP status. Không dò tài liệu bằng ID ngẫu nhiên.

### Nhiệm vụ 5 — Tìm điểm yếu trong source

Tìm các hàm fetch document by ID, service policy, DTO serializer và endpoint export. Dùng Semgrep như công cụ inventory điểm review, CodeQL khi có query/model tương ứng; đối chiếu từng warning với policy và test thực.

### Nhiệm vụ 6 — Báo cáo

Đưa vào báo cáo: policy ID, actor, tenant, object, action, expected, actual, evidence đã làm sạch, trạng thái fixture, commit/artifact, kết luận và owner. Kết thúc với bảng policy coverage và những gap chưa được test.

### Đáp án định hướng

- Nếu collaborator B đọc Doc-A1 được nhưng không có quyền edit, **read ALLOW không kéo theo edit ALLOW**.
- Nếu admin T1 gọi Doc-D1 của T2 thành công, đó là lỗi **cách ly tenant**, ngay cả khi admin có role cao trong T1.
- Nếu endpoint từ chối delete Doc-A2 sau khi đã xóa file vật lý, test phải FAIL vì có **side effect**.
- Nếu viewer không thấy trường `securityLabel` ở UI nhưng response JSON vẫn trả trường đó, phân quyền field chưa đạt.
- Nếu lấy ID Doc-A1 không tồn tại và thấy `404`, không thể khẳng định policy owner đã hoạt động.
- Nếu tất cả ca buyer/collaborator đều dùng cùng một token admin, bộ test không kiểm chứng đúng ma trận chủ thể/role.

### Câu hỏi tự kiểm tra

1. **RBAC kiểm tra role BUYER đã đủ ngăn IDOR?** Không. Cần kiểm tra owner/tenant và quan hệ với object.
2. **Tại sao phải có cả ALLOW và DENY?** ALLOW xác nhận feature/fixture hoạt động; DENY xác nhận giới hạn quyền.
3. **`403` có chứng minh không có tác dụng phụ?** Không. Phải xác minh dữ liệu, queue/job hoặc event nếu action có khả năng ghi.
4. **Tài khoản admin một tenant có mặc nhiên đọc được mọi tenant không?** Không. Chỉ khi policy được thiết kế rõ cho global admin và có kiểm soát tương ứng.
5. **Ẩn nút approve trên frontend đã đủ?** Không. API phải chặn request không có quyền.
6. **Có thể dùng ID không tồn tại làm test cross-owner?** Không đủ. Phải có object thật thuộc owner khác.
7. **Tại sao cần kiểm thử fields và export?** Dữ liệu nhạy cảm có thể rò qua property/subresource mà API chi tiết chính đã chặn.
8. **ZAP không báo vấn đề phân quyền là bằng chứng an toàn?** Không. Policy và test đa phiên cần được cung cấp ngoài scanner.
9. **SAST chỉ ra `findById` là confirmed BOLA?** Không. Nó là tín hiệu cần review đường kiểm tra quyền.
10. **Tài khoản được gọi endpoint đọc vẫn cần kiểm tra gì?** Dữ liệu trả về có thuộc đúng owner/tenant, trường nhạy cảm và metadata có nằm trong quyền không.

## 20. Checklist trước khi xác nhận coverage phân quyền

- [ ] Có policy được owner nghiệp vụ xác nhận trước khi viết expected.
- [ ] Mô hình đủ chủ thể, vai trò, tenant, quan hệ owner/assignee, object và action.
- [ ] Có state/business workflow và field/subresource riêng khi ảnh hưởng quyền.
- [ ] Có ca **ALLOW + DENY** cho các chính sách rủi ro cao.
- [ ] Có ca horizontal khác owner cùng role và vertical role thấp gọi chức năng đặc quyền.
- [ ] Có ca cross-tenant cho buyer, support và tenant admin khi liên quan.
- [ ] Có kiểm thử list/search/totalCount, batch, export, attachment và GraphQL nếu hệ thống hỗ trợ.
- [ ] Fixture tồn tại thật, ổn định, có thể reset; không dùng dữ liệu người thật.
- [ ] Phiên/token được tách đúng theo người dùng; role/tenant được lấy từ thông tin server xác thực.
- [ ] Kiểm tra response schema/fields và **side effects**, không chỉ status.
- [ ] Test write/approve/delete chỉ chạy staging cô lập, có rollback và giới hạn.
- [ ] Semgrep/CodeQL được dùng để tìm code paths cần review, không thay thế policy matrix.
- [ ] ZAP/auth scanner có bằng chứng đã tới đúng endpoint với session hợp lệ; scan lỗi không bị coi là sạch.
- [ ] Report không chứa token, cookie hay PII; gắn commit, artifact, môi trường và thời gian.
- [ ] Có phân loại Confirmed, Needs verification, False positive, Fixed và ngoại lệ có hạn.
- [ ] CI/CD đo policy/boundary coverage, scanner health, test skips và lỗi đã xác minh.

**Kết luận:** Một ma trận kiểm thử phân quyền đáng tin phải diễn tả chính xác **người nào, với vai trò nào, được thực hiện thao tác nào, trên đối tượng nào, trong tenant và trạng thái nào**. Quyết định phải được thực thi ở backend và được chứng minh bằng cả **ALLOW và DENY**, cùng việc kiểm tra dữ liệu trả về và tác dụng phụ. **Semgrep/CodeQL** giúp tìm các đường code và dấu hiệu thiếu kiểm tra quyền; **ZAP và API tests đa phiên** giúp xác minh hành vi thực trên staging; CI/CD bảo đảm các ranh giới owner, tenant, role, field và workflow không bị phá vỡ khi code thay đổi.
