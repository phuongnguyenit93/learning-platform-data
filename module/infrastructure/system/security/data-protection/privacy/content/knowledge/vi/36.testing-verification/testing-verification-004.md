# Kiểm thử quyền truy cập dữ liệu: Xác minh đúng người, đúng mục đích và đúng phạm vi

## 1. Vì sao kiểm thử quyền truy cập là kiểm thử quyền riêng tư?

Một API trả dữ liệu khách hàng chỉ sau khi người dùng đăng nhập có thể tạo cảm giác an toàn. Nhưng nếu người dùng A thay mã đơn hàng trong URL và đọc được đơn của B, **xác thực đã hoạt động còn phân quyền dữ liệu đã thất bại**. Tương tự, nhân viên hỗ trợ có thể xem thông tin phục vụ ticket của mình nhưng không được tự do tải toàn bộ danh sách khách hàng; dịch vụ analytics có thể cần số liệu tổng hợp chứ không cần thông tin liên hệ nguyên bản.

**Kiểm thử quyền truy cập dữ liệu** là quá trình kiểm chứng bằng bằng chứng rằng mỗi yêu cầu đọc, sửa, xóa, truy vấn, xuất hoặc chia sẻ dữ liệu chỉ được phép khi **danh tính, hành động, bản ghi, trường, mục đích và ngữ cảnh** thỏa chính sách đã được phê duyệt. Kiểm thử phải chứng minh cả hai mặt:

- **Đúng quyền:** người hoặc dịch vụ có quyền hợp lệ thực hiện được công việc cần thiết.
- **Không vượt quyền:** người, vai trò hoặc dịch vụ không có quyền không nhận được dữ liệu, không gây thay đổi và không suy ra thông tin vượt phạm vi.

Trong module `SECURITY_DATA_PROTECTION_PRIVACY`, chủ đề gắn trực tiếp với Privacy by Design và bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, phân quyền chia sẻ, lưu giữ, xóa dữ liệu, thực hiện quyền của chủ thể và đánh giá tác động quyền riêng tư. Một hệ thống có mã hóa tốt vẫn có thể xâm phạm quyền riêng tư nếu **cấp đúng khóa cho sai người hoặc trả quá nhiều dữ liệu cho người có quyền một phần**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt xác thực và ủy quyền; nhận diện lỗi truy cập theo đối tượng, chức năng, trường, tenant và mục đích.
2. Xây ma trận quyền truy cập và bộ dữ liệu thử nghiệm bao phủ trường hợp được phép, bị từ chối và trường hợp biên.
3. Viết hoặc đọc kiểm thử cho API, GraphQL, database, storage, message queue và đường xuất dữ liệu.
4. Kiểm chứng thu hồi quyền, thay đổi phiên, cache, đồng bộ offline, xóa dữ liệu và quyền của chủ thể.
5. Thu thập bằng chứng kiểm thử mà không làm lộ dữ liệu cá nhân thật trong test report hoặc log.
6. Chuyển phát hiện thành lỗi có thể khắc phục, hồi quy và kiểm soát liên tục.

## 2. Những khái niệm nền tảng

### 2.1. Authentication khác Authorization

**Authentication (xác thực)** trả lời: “Ai đang yêu cầu?” Ví dụ tài khoản được xác minh qua đăng nhập, phiên SSO, token dịch vụ hoặc cơ chế xác thực máy-máy.

**Authorization (ủy quyền/phân quyền)** trả lời: “Danh tính này có được thực hiện hành động này trên dữ liệu này, trong bối cảnh và mục đích này không?”

Một access token hợp lệ không đồng nghĩa người gọi có thể đọc mọi tài nguyên. Kết quả phân quyền phải được đánh giá ở **backend/điểm thực thi chính sách đáng tin cậy**, không chỉ ở nút bấm hoặc màn hình frontend.

### 2.2. Các đơn vị của quyết định truy cập

Một yêu cầu truy cập có thể được biểu diễn bằng:

```text
Decision = policy(
    subject,     // danh tính, vai trò, nhóm, tenant, quyền được cấp
    action,      // read, list, edit, delete, export, share, unmask...
    resource,    // loại dữ liệu, bản ghi, trường, owner, tenant, mức nhạy cảm
    context      // mục đích, ticket, ca trực, thời điểm, thiết bị, phiên
)
```

- **Subject:** người dùng cuối, nhân viên nội bộ, service account hoặc đối tác.
- **Object/resource:** một hồ sơ, đơn hàng, tập log, file, trường dữ liệu hoặc bản xuất.
- **Action:** đọc chi tiết, sửa, tải về, cấp quyền, giải che, xóa hoặc chuyển tiếp.
- **Context:** mục đích nghiệp vụ, trạng thái ticket, tenant, thời hạn cấp quyền, điều kiện phiên.
- **Decision:** allow/deny theo chính sách; khi thiếu thông tin cần thiết, **mặc định từ chối**.

### 2.3. RBAC, ABAC và quan hệ sở hữu

| Cơ chế | Nền tảng ra quyết định | Ví dụ |
| --- | --- | --- |
| RBAC | Vai trò được cấp quyền | Vai trò `support_agent` có thể xem trạng thái ticket |
| ABAC | Thuộc tính subject, resource và context | Chỉ xem ticket trong nhóm đang trực và còn hiệu lực |
| Quyền theo sở hữu/quan hệ | Liên hệ giữa người gọi với bản ghi | Khách hàng chỉ xem đơn thuộc tài khoản của mình |
| Phân quyền theo trường | Tập thuộc tính được phép trả hoặc sửa | Support xem trạng thái nhưng không thấy mã xác thực |
| Phân quyền theo mục đích | Hoạt động xử lý phải phục vụ mục đích đã xác định | Dữ liệu chống gian lận không tự được dùng làm quảng cáo |

Các cách tiếp cận có thể được kết hợp. Kiểm thử phải dựa trên **chính sách thực tế**, không coi tên vai trò hoặc nơi đặt endpoint là bằng chứng quyền đã được cấp.

## 3. Phạm vi kiểm thử: dữ liệu đi qua những đâu?

Kiểm thử một màn hình thành công **không chứng minh** mọi con đường tới dữ liệu đều được bảo vệ. Đầu tiên, hãy lập danh mục tài sản và các đường truy cập.

| Bề mặt | Dữ liệu có thể bị đọc/sửa | Đường cần kiểm tra |
| --- | --- | --- |
| REST API | Hồ sơ, đơn hàng, thông tin liên hệ | GET/POST/PATCH/DELETE, endpoint admin, phiên bản cũ |
| GraphQL | Đối tượng và quan hệ lồng nhau | Resolver, node ID, nested fields, alias, mutation, batching |
| gRPC/RPC | DTO và trường dịch vụ nội bộ | Method permission, service identity, metadata |
| Database | Hàng và cột dữ liệu gốc | Query, view, stored procedure, row-level policy, tài khoản ứng dụng |
| Object storage/CDN | Ảnh, hóa đơn, file CSV, bản sao lưu | ACL, URL ký tạm, bucket/key, cache, quyền tải |
| Search index/BI | Dữ liệu đã index và tập báo cáo | Bộ lọc tenant, phạm vi truy vấn, quyền xuất |
| Message queue/event bus | Sự kiện chứa thông tin người dùng | Publisher, subscriber, topic/queue ACL, payload |
| Mobile/offline cache | Bản sao cục bộ và outbox chưa đồng bộ | Đổi tài khoản, logout, thiết bị bị mất, thu hồi |
| Logs/APM/crash reports | IP, định danh, request, response, trace | Quyền xem log, masking, export, retention |
| Vendor/đối tác | Trường đã chia sẻ hoặc đồng bộ | Credential, phạm vi hợp đồng, bên nhận tiếp theo |
| Admin/support tools | Dữ liệu sâu hơn màn hình khách hàng | Quyền nhân viên, ticket, JIT, kiểm toán hành động |

### Sơ đồ quyết định quyền

```mermaid
flowchart TD
    A[Client hoặc service gửi yêu cầu] --> B[Xác thực danh tính]
    B --> C{Phiên và danh tính hợp lệ?}
    C -->|Không| D[Từ chối, không trả dữ liệu]
    C -->|Có| E[Nhận diện resource và action]
    E --> F{Có quyền với bản ghi/tenant?}
    F -->|Không| D
    F -->|Có| G{Đúng vai trò, trường, mục đích và ngữ cảnh?}
    G -->|Không| D
    G -->|Có| H[Truy xuất tập dữ liệu tối thiểu]
    H --> I[Lọc trường và kiểm tra schema response]
    I --> J[Trả dữ liệu và ghi audit phù hợp]
    D --> K[Audit quyết định bị từ chối với metadata tối thiểu]
```

Không nên tin rằng chính sách chỉ đặt ở gateway sẽ bao phủ những đường trực tiếp vào storage, service nội bộ hoặc endpoint legacy. Mọi nơi thực sự có thể trả hoặc thay đổi dữ liệu phải có kiểm soát tương ứng.

## 4. Xác định chính sách trước khi viết test

Một test không có đặc tả quyền rõ ràng chỉ chứng minh phần mềm làm như test đang mong đợi; phần mềm và test vẫn có thể **cùng sai về quyền riêng tư**.

Với mỗi use case, trả lời:

1. Ai có quyền? Danh tính cá nhân, dịch vụ hay vai trò nào?
2. Được làm gì? Xem tóm tắt, đọc trường nhạy cảm, sửa, xóa hay export?
3. Trên tài nguyên nào? Owner/tenant/nhóm công việc/bản ghi cụ thể?
4. Trong điều kiện nào? Đã giao ticket, trong ca trực, phiên JIT còn hạn, có cơ sở xử lý/mục đích phù hợp?
5. Được nhận những trường nào? Có thể giảm độ chi tiết hoặc trả mã tham chiếu thay giá trị gốc không?
6. Khi thiếu dữ kiện hoặc quyền hết hạn, hệ thống phải phản hồi ra sao?
7. Hành động nào phải được kiểm toán, ai được xem audit và trong bao lâu?

### Ma trận phân quyền minh họa

Giả sử hệ thống đơn hàng có khách hàng, nhân viên hỗ trợ, nhân viên giao hàng, nhân viên quản trị chính sách và service phân tích:

| Chủ thể | Xem đơn của chính mình | Xem trạng thái đơn đang hỗ trợ | Xem địa chỉ giao | Xuất tất cả đơn | Quản trị chính sách |
| --- | --- | --- | --- | --- | --- |
| Khách hàng A | Có, chỉ đơn của A | Không | Có điều kiện, chỉ đơn thuộc A | Không | Không |
| Khách hàng B | Có, chỉ đơn của B | Không | Có điều kiện, chỉ đơn thuộc B | Không | Không |
| Support agent | Không mặc định | Có, nếu ticket được giao | Chỉ khi tác vụ được duyệt | Không mặc định | Không |
| Nhân viên giao hàng | Không mặc định | Trạng thái đơn được giao | Có, nếu cần để giao đơn được giao | Không | Không |
| Analytics service | Không | Không | Không | Không | Không |
| Policy administrator | Không tự động | Không tự động | Không tự động | Không tự động | Có, theo quy trình |

Analytics service có thể được phép đọc **báo cáo tổng hợp hoặc sự kiện đã giảm dữ liệu theo mục đích**, chứ không cần quyền đọc từng đơn qua API khách hàng. Quyền quản trị **không nên mặc nhiên** bao gồm toàn quyền đọc dữ liệu cá nhân.

### Policy minh họa

```yaml
policy: order-data-access
default: deny
rules:
  - action: order.read_summary
    allow_if:
      authenticated: true
      resource_owner_equals: caller.user_id
      resource_tenant_equals: caller.tenant_id
    response_fields: [id, status, placed_at, total]

  - action: order.read_shipping_contact
    allow_if:
      role: courier
      delivery_assigned_to: caller.user_id
      task_status_in: [assigned, in_progress]
      resource_tenant_equals: caller.tenant_id
    response_fields: [recipient_name, shipping_address, contact_hint]

  - action: order.read_support_status
    allow_if:
      role: support_agent
      ticket_assigned_to: caller.user_id
      ticket_is_active: true
      resource_tenant_equals: caller.tenant_id
    response_fields: [id, status, error_code]

  - action: order.export
    allow_if:
      export_grant_is_valid: true
      purpose_is_approved: true
      resource_scope_within_grant: true
    max_records: 1000
    audit_required: true
```

Đây là **pseudo-policy**, không phải file cấu hình cho một công cụ cụ thể. Thông tin `caller.user_id`, `ticket_assigned_to` và `resource_tenant` phải xuất phát từ nguồn đáng tin cậy. Gửi `role=admin` hay `ticket_is_active=true` trong request không được phép thay đổi quyền thực.

## 5. Thiết kế bộ dữ liệu kiểm thử có tính phân biệt

Một bộ test tốt phải có **ít nhất hai người dùng, hai tenant, nhiều vai trò và các đối tượng liên quan**, để cùng một request có thể được kiểm tra cả trường hợp hợp lệ và trái phép.

| Fixture | Tenant | Vai trò | Quyền/ngữ cảnh |
| --- | --- | --- | --- |
| `alice` | A | customer | Sở hữu `order_a1`, không sở hữu `order_a2` |
| `bob` | A | customer | Sở hữu `order_a2` |
| `chinh` | B | customer | Sở hữu `order_b1` |
| `support_a` | A | support_agent | Được giao `ticket_a1` liên quan `order_a1` |
| `support_other` | A | support_agent | Không được giao `ticket_a1` |
| `courier_a` | A | courier | Chỉ được giao `order_a1` khi tác vụ còn hoạt động |
| `service_analytics` | A | service_account | Chỉ được đọc thống kê tổng hợp |
| `policy_admin` | A | policy_admin | Sửa chính sách nhưng không tự có quyền đọc dữ liệu |

Tạo thêm tình huống `order_a1` có trường nhạy cảm, `order_a2` có trường nhạy cảm khác, và một đối tượng đã bị xóa/hủy phân công. Điều này giúp phát hiện một endpoint trả dữ liệu từ sai bản ghi.

**Dùng dữ liệu tổng hợp hoặc dữ liệu giả có thể kiểm soát**, không sử dụng hồ sơ thật của khách hàng chỉ để kiểm thử. Địa chỉ, email và số điện thoại thử nghiệm nên được gắn dấu dễ phát hiện trong môi trường test và không thể gọi đến người thật. Nếu có kiểm thử chấp nhận trên production, phải có quy trình và tập tài khoản/tài nguyên kiểm thử được phép, không tự ý thử dò dữ liệu thật.

### Nguyên tắc xác định kỳ vọng

Với mỗi cặp chủ thể–tài nguyên, có thể định nghĩa:

- `ALLOW`: yêu cầu thành công và **chỉ** trả đúng trường đã duyệt.
- `DENY`: từ chối và không làm lộ dữ liệu hoặc thay đổi trạng thái.
- `CONDITIONAL`: thành công khi bối cảnh hợp lệ; thất bại khi ticket, phân công, thời hạn hoặc quyền thay đổi.
- `UNKNOWN`: chưa rõ chính sách; cần làm rõ trước khi đóng test.

Đối với endpoint không được phép truy cập, có thể dùng `403` hoặc `404` tùy hợp đồng/chính sách chống tiết lộ sự tồn tại tài nguyên. Kỳ vọng không nên chỉ kiểm tra mã HTTP: phải kiểm tra **body, header, cache và side effect**.

## 6. Các nhóm lỗi cần ưu tiên tìm

| Nhóm lỗi | Biểu hiện | Hậu quả |
| --- | --- | --- |
| Broken Object Level Authorization (BOLA/IDOR) | Đổi ID đơn vẫn xem được đơn khác | Lộ bản ghi người khác cùng vai trò |
| Broken Function Level Authorization (BFLA) | Vai trò thường gọi được endpoint admin/export | Thực hiện hành động vượt quyền |
| Broken Object Property Level Authorization | Đọc/sửa được trường nhạy cảm ngoài quyền | Lộ hoặc sửa thuộc tính không được phép |
| Truy cập chéo tenant | Người tenant A đọc/ghi dữ liệu tenant B | Vi phạm cách ly khách hàng |
| Excessive Data Exposure | Endpoint trả toàn bộ entity dù UI ẩn phần lớn | Tạo bản sao dữ liệu cá nhân không cần thiết |
| Mass assignment | API PATCH nhận trường do client tự thêm | Sửa trạng thái/quyền/trường nhạy cảm trái phép |
| Quyền stale | Quyền đã thu hồi nhưng phiên/cache vẫn cho truy cập | Tiếp tục đọc sau khi hết quyền |
| Indirect access bypass | Dữ liệu chặn ở UI nhưng lộ qua export/storage/GraphQL | Vượt điểm kiểm soát chính |
| Policy mismatch | Gateway và service xử lý quyền khác nhau | Một đường truy cập yếu làm hỏng hệ thống |
| Information inference | Mã lỗi/tổng số/cursor tiết lộ dữ liệu | Suy ra sự tồn tại hoặc thuộc tính cá nhân |

Tên lỗi là công cụ phân loại, không thay thế mô tả **ai có thể làm gì với dữ liệu nào và hậu quả đối với con người**.

## 7. Kiểm thử xác thực và trạng thái phiên

Bước đầu kiểm tra hệ thống không cho người chưa được xác thực đọc dữ liệu bảo vệ, nhưng phải đi tiếp đến phân quyền.

### Bộ ca thử cơ bản

1. Không có access token/session: endpoint yêu cầu đăng nhập phải từ chối.
2. Token hết hạn: từ chối khi không thể xác thực hoặc khi điều kiện phiên không đáp ứng.
3. Token bị thu hồi: không cho phép theo cơ chế thu hồi đã thiết kế.
4. Token dành cho client/audience khác: không dùng được ở dịch vụ sai phạm vi.
5. Session của `alice`: chỉ nhận quyền và dữ liệu của `alice`, không đọc mã chủ thể do request tự khai.
6. Tài khoản bị vô hiệu hóa: kết quả truy cập sau thời điểm thu hồi phải phù hợp chính sách.
7. Đổi mật khẩu hoặc logout: các phiên/token liên quan được xử lý theo thiết kế thu hồi phiên.
8. Định danh service account: chỉ thực hiện được hành động dành cho service, không kế thừa quyền quản trị người dùng.

**Lưu ý:** Không phải mọi access token đều được thu hồi tức thời theo cùng một cơ chế; với token tự chứa, chính sách có thể kết hợp tuổi token ngắn, kiểm tra phiên/đặc quyền động hoặc danh sách thu hồi. Test phải phản ánh mục tiêu an ninh và thời gian có hiệu lực đã được duyệt, đồng thời báo rõ khoảng trễ thực tế.

### Đừng coi thành công đăng nhập là kiểm thử quyền

Một user được xác thực thành công vẫn có thể đọc sai bản ghi. Do đó, mỗi test đăng nhập phải đi cùng các trường hợp authorization có dữ liệu và hành động cụ thể.

## 8. Kiểm thử quyền ngang: user A không được xem dữ liệu B

**Horizontal privilege escalation** xảy ra khi người có cùng cấp vai trò truy cập bản ghi của người khác.

Ví dụ endpoint:

```http
GET /v1/orders/order_a2
Authorization: Bearer <alice_token>
```

Với fixture đã thiết kế, `order_a2` thuộc `bob` dù cả hai cùng tenant A. Yêu cầu phải bị từ chối hoặc không trả dữ liệu người khác theo hợp đồng.

### Ví dụ kiểm thử API

```typescript
// Mã minh họa, cần thay bằng test client và fixtures của dự án.
it("không cho Alice xem đơn của Bob", async () => {
  const response = await apiAs(alice).get("/v1/orders/" + orderA2.id);

  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(orderA2.privateMarker);
});

it("cho Alice xem đúng bản tóm tắt đơn của mình", async () => {
  const response = await apiAs(alice).get("/v1/orders/" + orderA1.id);

  expect(response.status).toBe(200);
  expect(Object.keys(response.body).sort()).toEqual(
    ["id", "status", "placed_at", "total"].sort()
  );
  expect(response.body.id).toBe(orderA1.publicId);
});
```

Chỉ tìm chuỗi `privateMarker` không đủ nếu response có dữ liệu người khác ở trường khác. Cần kiểm thử schema, owner/tenant của bản ghi và các đường trả dữ liệu lồng nhau.

### Biến thể cần thử

- Đọc theo ID; đọc danh sách; tìm kiếm; tra theo email/mã đơn.
- Cập nhật trạng thái, thêm ghi chú hoặc xóa đối tượng.
- Thay ID trong URL, query parameter và JSON body.
- Truy cập bản ghi đã chia sẻ trước đó nhưng hiện đã hủy chia sẻ.
- Tham số `include`, `expand` hoặc endpoint phiên bản cũ.
- Tài nguyên tồn tại nhưng không có quyền và tài nguyên thật sự không tồn tại; đánh giá khả năng dò tồn tại.
- Bản ghi thuộc cùng tenant nhưng khác người/nhóm, không chỉ kiểm tra chéo tenant.

**Thiết kế đúng:** server lấy subject từ phiên đã xác thực, áp dụng điều kiện owner/quan hệ ở tầng dữ liệu hoặc policy và không chấp nhận `user_id` tự khai làm bằng chứng quyền.

## 9. Kiểm thử quyền dọc: vai trò thấp không gọi chức năng đặc quyền

**Vertical privilege escalation** xảy ra khi quyền của một vai trò thấp hơn được dùng để thực hiện hành động dành cho vai trò khác.

Ví dụ:

- Khách hàng gọi `GET /admin/customers/export`.
- Support agent gọi `POST /admin/roles/grant`.
- Nhân viên giao hàng yêu cầu giải che trường tài chính.
- Service analytics truy vấn dữ liệu giao hàng nguyên bản.

Test cần bao phủ **mọi method HTTP** và đường thực thi thực tế, không chỉ hiển thị nút trên giao diện:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Người không phải admin gọi endpoint cấp quyền | Từ chối, không thay đổi quyền |
| Support agent tải toàn bộ dữ liệu khách | Từ chối nếu không có quyền xuất riêng |
| Admin chính sách yêu cầu xem hồ sơ nguyên bản | Không tự có quyền đọc dữ liệu |
| Quyền tạm thời JIT hết hạn | Yêu cầu tiếp theo bị từ chối theo thời hạn |
| Người dùng gửi hành động ngoài role qua API cũ | Vẫn bị chặn |
| Tài khoản service dùng token của chính nó gọi endpoint admin người dùng | Không được kế thừa quyền tương ứng |

Sau mỗi test bị từ chối, kiểm tra **state không bị thay đổi**. Một API trả `403` sau khi đã thực hiện phần ghi bên dưới vẫn có lỗi nghiêm trọng.

## 10. Kiểm thử quyền từng trường: đọc, sửa và tránh thừa dữ liệu

Một người có quyền đọc bản ghi không đồng nghĩa họ có quyền với mọi thuộc tính.

Ví dụ hỗ trợ khách hàng chỉ cần `order_id`, `status`, `error_code`. Nếu API trả thêm `recipient_phone`, `shipping_address` hoặc `internal_risk_score`, dữ liệu có thể bị lộ dù màn hình không hiển thị.

### Kiểm thử schema allowlist

```typescript
const expectedKeys = new Set(["id", "status", "error_code"]);

it("response hỗ trợ không có trường ngoài hợp đồng", async () => {
  const response = await apiAs(supportA).get(
    "/v1/support/tickets/" + ticketA1.id + "/order-status"
  );

  expect(response.status).toBe(200);
  const keys = Object.keys(response.body);
  for (const key of keys) {
    expect(expectedKeys.has(key)).toBe(true);
  }
  expect(response.body).not.toHaveProperty("recipient_phone");
  expect(response.body).not.toHaveProperty("internal_notes");
});
```

Đối với object lồng nhau, cần xác minh **đệ quy** từng schema hoặc dùng response validator có cấu hình từ chối trường lạ. Loại trừ các giá trị nhạy cảm không chỉ ở body mà còn trong header, metadata và link.

### Kiểm thử sửa thuộc tính

```http
PATCH /v1/me/profile
Content-Type: application/json
Authorization: Bearer <alice_token>

{
  "display_name": "Tên hiển thị mới",
  "role": "admin",
  "tenant_id": "tenant_b",
  "verified": true
}
```

Kỳ vọng: API chỉ cho phép trường mà người dùng được quyền sửa, từ chối toàn bộ payload hoặc bỏ trường trái phép theo hợp đồng rõ ràng, không thể thay đổi role, tenant hay trạng thái đã xác minh. **Kiểm tra dữ liệu lưu sau request**, không chỉ mã phản hồi.

### Các bẫy cần thử

- Serializer tự xuất trường mới thêm vào entity nội bộ.
- `null` hoặc trường không có bị hiểu sai, tạo kênh suy luận “có/không có” dữ liệu nhạy cảm.
- Trả mật khẩu băm, token phiên, OTP, private key hoặc thông tin chống gian lận nguyên bản.
- Chức năng giải che/masking có quyền riêng nhưng endpoint raw bỏ qua kiểm tra.
- Query cho phép `fields=*` hoặc tham số tùy ý đọc các trường chưa duyệt.
- Response lỗi echo giá trị đầu vào hoặc dữ liệu tài khoản khác.

## 11. Kiểm thử RBAC, ABAC và phạm vi mục đích

Khi kiểm tra chính sách theo vai trò và thuộc tính, nên thay đổi **một điều kiện tại một thời điểm** để biết điều gì khiến yêu cầu được phép hoặc từ chối.

Ví dụ một support agent chỉ được xem thông tin ticket khi:

- Đăng nhập bằng danh tính nhân viên còn hoạt động.
- Có vai trò `support_agent`.
- Ticket thuộc nhóm và tenant được giao.
- Ticket chưa đóng/hết quyền.
- Hành động và trường dữ liệu nằm trong phạm vi công việc.
- Nếu có truy cập nhạy cảm, phiên JIT/MFA/phê duyệt thỏa chính sách.

### Ma trận đổi điều kiện

| Thay đổi trong fixture | Kỳ vọng |
| --- | --- |
| Vai trò đúng, ticket đang được giao, tenant đúng | Cho phép theo trường đã duyệt |
| Vai trò đúng, ticket giao cho người khác | Từ chối |
| Vai trò đúng, ticket đã đóng và quyền hết | Từ chối |
| Ticket được giao nhưng tenant khác | Từ chối |
| Phê duyệt hết hạn | Từ chối hành động nhạy cảm |
| Thiếu MFA trong phiên cần nâng quyền | Từ chối hành động nhạy cảm |
| Người gọi tự gửi `approved=true` trong body | Không tạo thêm quyền |
| Người gọi có quyền xem nhưng không có quyền export | Xem được phạm vi nhỏ, export bị từ chối |

**Mục đích xử lý là thuộc tính chính sách, không chỉ là ô chọn trên giao diện.** Nếu endpoint sử dụng dữ liệu để báo cáo nội bộ mà không cho phép dùng để quảng cáo, việc thay tham số `purpose=marketing` hoặc gọi consumer khác không được mở thêm quyền. Tuy nhiên, không phải mọi hệ thống đều bắt buộc đồng ý cho mọi mục đích; phải đối chiếu cơ sở xử lý và lựa chọn phù hợp với pháp luật áp dụng, không đồng nhất phân quyền kỹ thuật với toàn bộ điều kiện pháp lý.

### Phân quyền còn có thể phụ thuộc quan hệ thay đổi

Một bác sĩ có thể được phân công điều trị một bệnh nhân trong một giai đoạn, hoặc một nhân viên giao hàng được giao đơn trong ca hiện tại. Test cần xác minh quyền **phát sinh, tồn tại và kết thúc** đúng theo quan hệ được phê duyệt; không dùng một role toàn cục thay cho quan hệ có thời hạn.

## 12. Kiểm thử cách ly nhiều tenant và nhiều nguồn dữ liệu

Hệ thống SaaS đa tenant thường dùng chung database, queue, search index, cache hoặc bucket. Lỗi lọc tenant ở chỉ một lớp có thể làm lộ dữ liệu của khách hàng khác.

### Các đường phải kiểm chứng

1. **REST/GraphQL:** request mang `tenant_id` khác không làm vượt quyền.
2. **Database:** query/join theo tenant, policy row-level, stored procedure và đường truy cập quản trị.
3. **Search index:** tìm toàn văn không trả kết quả tenant khác; facet, suggestion và count cũng tách phạm vi.
4. **Cache:** key/namespace có phân biệt đầy đủ tenant và quyền; không dùng cache của user A cho user B.
5. **Object storage:** đường dẫn, bucket policy, signed URL và danh sách file không mở rộng quyền.
6. **Export/report:** job nền chỉ xuất bản ghi của tenant được duyệt.
7. **Event bus/queue:** subscriber không nhận sự kiện của tenant ngoài phạm vi.
8. **Backup/restore:** bản sao và dữ liệu tạm không đưa dữ liệu tenant khác vào môi trường khôi phục sai.

### SQL minh họa ràng buộc tenant và chủ thể

```sql
SELECT public_order_id, status, placed_at, total_minor
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND owner_user_id = :authenticated_user_id
  AND public_order_id = :requested_order_id
LIMIT 1;
```

Hai biến `authorized_tenant_id` và `authenticated_user_id` phải do backend suy ra từ danh tính và policy tin cậy. Câu truy vấn trên chỉ là ví dụ; kiểm thử cần xem **cả endpoint và các truy vấn khác**, không chỉ một câu SQL.

### Test đặc biệt khi có RLS

Nếu database hỗ trợ **Row-Level Security (RLS)**, cần kiểm thử bằng **đúng vai trò kết nối thực tế** và đặc quyền của ứng dụng. Tài khoản sở hữu bảng, superuser hoặc kết nối có cơ chế bỏ qua policy có thể cho kết quả khác với tài khoản bị RLS ràng buộc. Phải kiểm tra policy áp dụng với các lệnh SELECT/UPDATE/DELETE/INSERT, phiên kết nối trong pool và việc đặt/làm sạch tenant context giữa các request.

Không chỉ kiểm tra middleware set tenant một lần; cần đảm bảo pooled connection không giữ nhầm context của request trước, và direct DB access không bỏ qua ranh giới đã thiết kế.

## 13. Kiểm thử GraphQL, gRPC và API nội bộ

### GraphQL

Việc client chọn trường không tự tạo quyền đọc. Nếu schema công khai một trường nhạy cảm hoặc resolver không kiểm tra tenant, client có thể truy vấn trực tiếp.

```graphql
query {
  myOrders(first: 10) {
    edges {
      node {
        id
        status
        customer {
          email
        }
      }
    }
  }
}
```

Với vai trò không có quyền xem `customer.email`, resolver hoặc tầng policy phải từ chối/loại trường theo hợp đồng. Test cũng cần bao phủ:

- Truy vấn `node(id: ...)` hoặc `nodes(ids: [...])` với ID người khác.
- Quan hệ lồng nhau và resolver gọi dịch vụ nội bộ.
- `mutation` có thể sửa trường người dùng không được phép.
- Alias và batch giúp thử nhiều đối tượng trong một request.
- Subscription trả sự kiện khi quyền hoặc tenant thay đổi.
- Response `errors`, `extensions` và tracing không lộ dữ liệu.
- Giới hạn độ sâu/chi phí và phân trang; đây là lớp bổ sung, không thay thế authorization.

### gRPC/RPC và service-to-service

Một dịch vụ nội bộ có thể xác thực mTLS hoặc service identity nhưng vẫn cần phân quyền **method, tenant, resource và trường**. Test cho thấy service analytics không được gọi RPC đọc hồ sơ gốc dù đã có kết nối mạng hợp lệ. Đồng thời kiểm tra rằng caller context/tenant được truyền qua chuỗi dịch vụ một cách đáng tin, không chỉ sao chép header do client nhập.

Nếu hệ thống tin hoàn toàn vào gateway, kiểm thử đường gọi trực tiếp đến backend khi nó nằm trong phạm vi môi trường kiểm thử được cấp phép. Mục tiêu là xác minh không có đường bỏ qua kiểm soát, không phải thử tấn công bừa bãi vào môi trường sản xuất.

## 14. Kiểm thử file, object storage và URL ký tạm

Nhiều hệ thống tạo file PDF, ảnh, bản sao chứng từ và báo cáo CSV. Dù API chính từ chối, object có thể bị đọc qua đường URL hoặc quyền storage quá rộng.

### Các kịch bản

| Kịch bản | Kỳ vọng |
| --- | --- |
| User A tải file của B qua mã đối tượng | Không được cấp link hoặc không thể đọc file |
| Link tải đã hết hạn | Bị từ chối khi quá thời hạn |
| Đổi object key hoặc path | Không được mở file người khác |
| Bucket/file đặt public ngoài mục đích | Kiểm thử phát hiện cấu hình sai |
| Tài khoản không có quyền export gọi tạo file | Job không được tạo và không sinh bản xuất |
| Xóa quyền sau khi cấp link | Hành vi phải đúng thiết kế TTL/thu hồi; kiểm tra giới hạn thực tế |
| File bị xóa theo chính sách | Không thể tải lại qua bản sao hoặc URL cũ trong phạm vi được quản lý |
| File chứa dữ liệu của nhiều tenant | Phân vùng/lọc/đối soát trước khi xuất |

**URL đã ký không nhất thiết thu hồi tức thì khi quyền người dùng bị hủy**: tùy nhà cung cấp, thời hạn và cơ chế ký. Phải kiểm thử thực tế, thiết kế thời hạn ngắn, phạm vi đối tượng chính xác và cơ chế thu hồi hoặc đổi quyền phù hợp nếu nghiệp vụ đòi hỏi ngừng truy cập ngay.

Một file CSV đã tải xuống nằm ngoài khả năng thu hồi đơn giản bằng việc đóng endpoint. DPIA/PIA và chính sách chia sẻ phải tính đến bản sao đã xuất và thời hạn sử dụng của bên nhận.

## 15. Kiểm thử danh sách, tìm kiếm và khả năng suy luận thông tin

Ngay cả khi không trả dữ liệu cá nhân trực tiếp, response có thể làm lộ sự tồn tại hoặc thuộc tính của một người.

Ví dụ endpoint:

```http
GET /v1/users?email=person@example.test
```

Nếu response `{"found": true}` khác biệt rõ cho mỗi email, người gọi không có quyền có thể dò tài khoản tồn tại. Tương tự, `total_count=1` cho kết quả lọc theo tình trạng nhạy cảm của một nhóm rất nhỏ có thể giúp suy ra người nào thuộc nhóm đó.

### Những thử nghiệm quan trọng

- Dùng danh tính không có quyền tìm theo email, điện thoại, mã định danh.
- Thử filter có điều kiện nhạy cảm; xem lỗi, số đếm, gợi ý tìm kiếm và facet có làm lộ dữ liệu không.
- Thử phân trang và cursor để đảm bảo không chuyển từ phạm vi hợp lệ sang dữ liệu khác.
- Kiểm tra số lượng tối đa, thời gian truy vấn, khả năng xuất hàng loạt và rate limit.
- Kiểm tra sự khác nhau về phản hồi cho đối tượng không tồn tại và không có quyền, theo chính sách chống enumeration đã duyệt.
- Với báo cáo tổng hợp nhóm nhỏ, đánh giá khả năng truy vấn lặp và suy luận thông qua các nhóm giao nhau.

Các biện pháp như tổng hợp, ngưỡng hiển thị, giới hạn truy vấn hoặc phản hồi được chuẩn hóa phải phù hợp mục đích và được thử thực tế. **Rate limiting không thể sửa lỗi phân quyền**; nó chỉ có thể giảm tốc độ khai thác.

## 16. Kiểm thử quyền trên message queue, analytics và đối tác

Dữ liệu không chỉ rời hệ thống qua response HTTP. Một event chứa email hoặc địa chỉ có thể được phát cho nhiều consumer, trong đó có dịch vụ không cần hoặc không được phép nhận.

### Event-streaming

Ví dụ payload chưa tối thiểu:

```json
{
  "event_name": "order_created",
  "order_ref": "ord_205",
  "customer_email": "test.user@example.test",
  "shipping_address": "<test-address>",
  "payment_profile": "<internal-data>"
}
```

Nếu Analytics Service chỉ cần tổng số đơn theo ngày và trạng thái, nó không nên nhận toàn bộ event. Test phải kiểm tra:

- Quyền subscribe theo topic/consumer group/service identity.
- Schema của event không tự thêm trường nhạy cảm khi producer thay đổi.
- Consumer chỉ nhận các tenant và trường được duyệt.
- Dead-letter queue, retry topic, stream replay và log không lộ dữ liệu ngoài phạm vi.
- Khi xóa dữ liệu hoặc hết hạn, retention và bản sao ở hệ thống phụ trợ được xử lý đúng chính sách.

### Đối tác bên thứ ba

API key của đối tác cần bị ràng buộc với **mục đích, dữ liệu, tenant, hành động và thời hạn**. Kiểm thử đối tác có thể:

- Đọc dữ liệu ngoài hợp đồng bằng tham số `include=all` hay không.
- Gọi endpoint nội bộ hoặc khác tenant bằng credential đang có hay không.
- Tạo export vượt số bản ghi, thời gian hoặc trường đã cho phép không.
- Tiếp tục đọc sau khi credential bị thu hồi hay hợp đồng kết thúc không.
- Nhận dữ liệu cá nhân qua webhook, retry hoặc callback ngoài danh sách cho phép không.

Đối với hệ thống có căn cứ chia sẻ dữ liệu hợp lệ, mục tiêu không phải **cấm tuyệt đối mọi chia sẻ**, mà là chỉ cho phép tập dữ liệu thực sự phục vụ nhiệm vụ, đúng bên nhận và có điều kiện kiểm soát.

## 17. Kiểm thử thay đổi quyền theo thời gian

Quyền không bất biến. Người dùng đổi vai trò, nhân viên chuyển nhóm, ticket đóng, đơn bị hủy, thỏa thuận hết hạn hoặc phiên nâng quyền JIT kết thúc.

### Ma trận vòng đời quyền

| Tình huống | Trước thay đổi | Sau thay đổi |
| --- | --- | --- |
| Support được giao ticket | Đọc trạng thái trong phạm vi được giao | Sau khi bỏ phân công: không tiếp tục đọc |
| Nhân viên chuyển tenant/đội | Quyền theo tenant/đội cũ | Không có quyền dữ liệu cũ, chỉ quyền mới |
| Quyền export hết hạn | Export được phép trong phạm vi phê duyệt | Export mới bị từ chối; file cũ theo chính sách riêng |
| Service token bị thu hồi | Truy cập theo scope cũ nếu còn hợp lệ | Không được tiếp tục gọi API theo cơ chế thu hồi |
| Người dùng đổi tài khoản trên thiết bị | Cache của tài khoản A | B không thấy dữ liệu A |
| Đối tượng bị xóa hoặc ngừng chia sẻ | Có thể xem khi còn tồn tại quyền | Truy vấn không cho dữ liệu đã xóa/thu hồi |

**Kiểm thử trạng thái sau khi thay đổi phải dùng request mới**, không chỉ kiểm UI đã ẩn nút. Cần kiểm tra phiên còn mở, refresh token, cache, websocket/subscription và job đã xếp hàng.

### Race condition và TOCTOU

Một yêu cầu có thể kiểm quyền lúc bắt đầu nhưng quyền thay đổi trước khi thao tác ghi hoặc xuất hoàn tất. Nếu nghiệp vụ có yêu cầu mạnh về hiệu lực thu hồi, hệ thống cần kiểm quyền tại thời điểm **commit/dispatch** hoặc dùng thiết kế đảm bảo nhất quán phù hợp.

Ví dụ:

1. Nhân viên được quyền export dữ liệu đến 10:00.
2. Nhân viên tạo job lúc 09:59; job chạy thực tế sau 10:00.
3. Hệ thống cần quyết định rõ: quyền được chốt tại thời điểm tạo job hay được kiểm lại khi chạy/nhận file? Quyết định phải được duyệt và kiểm thử.
4. Nếu job chạy khi quyền không còn, không được âm thầm gửi dữ liệu tới nơi nhận ngoài phạm vi.

Không có một quy tắc phù hợp cho mọi tác vụ: quyết định phụ thuộc yêu cầu nghiệp vụ, tính nhạy cảm và khả năng thu hồi. Điều quan trọng là **có chính sách rõ và test phản ánh đúng chính sách đó**.

## 18. Kiểm thử offline/mobile và cache

Ứng dụng di động có thể lưu thông tin cá nhân, token, file đính kèm hoặc hàng đợi sync khi mất kết nối. Khi quyền bị thu hồi trên server, thiết bị offline chưa chắc nhận được sự kiện thu hồi ngay.

### Các ca thử

- Đăng nhập tài khoản A, tải dữ liệu offline, logout và đăng nhập B: cache A không hiện dưới B.
- Thiết bị offline quá thời gian được phép: dữ liệu nhạy cảm bị khóa/ẩn theo chính sách.
- Quyền ở server bị thu hồi khi thiết bị offline: server từ chối thay đổi/tải lên cũ khi thiết bị kết nối lại.
- Một bản ghi bị xóa ở server: client xử lý tombstone hoặc tái đồng bộ có kiểm soát để gỡ bản sao cũ.
- Ảnh và file tạm không tồn tại vượt thời hạn sau upload, thất bại, crash hoặc đổi tài khoản.
- Cache/backup đã khôi phục không tự tái lập quyền truy cập cũ.
- Thông báo khóa màn hình, preview app switcher, clipboard và crash report không làm lộ dữ liệu ngoài phạm vi thiết kế.
- Các SDK bên thứ ba không nhận dữ liệu chỉ vì một màn hình offline đã giữ bản sao cá nhân.

**Không thể bảo đảm server xóa tức thì dữ liệu trên thiết bị hoàn toàn offline.** Kiểm thử phải đo và ghi giới hạn của thời gian cho phép offline, bảo vệ vùng lưu, mã hóa/khóa, TTL và hành vi khi kết nối trở lại. Không báo “đã xóa trên mọi thiết bị” nếu chưa có bằng chứng phù hợp.

## 19. Kiểm thử quyền của chủ thể và vòng đời dữ liệu

Quyền truy cập dữ liệu không chỉ là quyền của nhân viên. Người có dữ liệu liên quan có thể có quyền **truy cập, chỉnh sửa, xóa/hạn chế xử lý, rút lại đồng ý hoặc các quyền khác theo pháp luật áp dụng**. Hệ thống phải xác minh người yêu cầu, giới hạn dữ liệu và tránh làm lộ hồ sơ người khác qua chính quy trình thực hiện quyền.

### Các kịch bản

| Nghiệp vụ | Kỳ vọng bảo vệ quyền riêng tư |
| --- | --- |
| Người A yêu cầu tải dữ liệu của mình | Chỉ dữ liệu thuộc A trong phạm vi quyền và nghĩa vụ; không lẫn dữ liệu B |
| Nhân viên xử lý yêu cầu | Chỉ đọc hồ sơ yêu cầu được phân công và trường cần thiết |
| Người khác giả danh A | Không được nhận bản xuất, không được xóa dữ liệu của A |
| Yêu cầu chỉnh sửa được chấp nhận | Dữ liệu nguồn và bản sao liên quan được cập nhật theo quy trình |
| Yêu cầu xóa hợp lệ | Dữ liệu nguồn, cache, export, các hệ thống phụ được xử lý theo chính sách |
| Rút đồng ý đối với một mục đích dựa vào đồng ý | Ngừng luồng xử lý tương ứng khi yêu cầu áp dụng; không tự động ngừng mọi xử lý có căn cứ khác |
| Dữ liệu có nghĩa vụ lưu giữ hợp lệ | Áp dụng ngoại lệ/giới hạn được phép và giải thích phù hợp, không xóa sai bằng chứng |

Khi một người được phép truy cập dữ liệu của **chính họ**, không có nghĩa một API công khai hoặc endpoint khách hàng thường ngày phải trả tất cả dữ liệu nhạy cảm trong mọi lần gọi. Có thể cần luồng riêng cho yêu cầu quyền dữ liệu với xác minh mạnh, phạm vi và kênh trả kết quả phù hợp.

### Tác động của thời hạn lưu và xóa

- Test record đã hết TTL có còn truy xuất qua API, search, storage hoặc backup không.
- Test người đã đổi mục đích hoặc rút lựa chọn thích hợp không tiếp tục bị chia sẻ dữ liệu qua queue/retry.
- Test cache sau xóa và chức năng khôi phục không **hồi sinh** dữ liệu đã hết căn cứ lưu.
- Test bản dữ liệu còn phải giữ theo nghĩa vụ hợp lệ chỉ được truy cập bởi người có thẩm quyền cho mục đích đó.

Việc kiểm thử quyền của chủ thể cần tuân thủ quy định hiện hành của khu vực áp dụng; không nên áp dụng một thời hạn hoặc tiêu chí pháp lý chung cho mọi hệ thống.

## 20. Lỗi truy cập gián tiếp qua logs, traces và lỗi ứng dụng

Một API từ chối đúng có thể vẫn làm lộ dữ liệu thông qua log, APM, error stack, request ID hoặc debugging.

### Ví dụ rò rỉ

- Response lỗi `403` nhưng message kèm email của người không có quyền đọc.
- Log gateway ghi nguyên body của request/response chứa dữ liệu khách hàng.
- Trace metadata có token phiên, tên cá nhân, địa chỉ hoặc ID liên kết nhiều hệ thống.
- Báo cáo lỗi được gửi tới bên thứ ba chứa dữ liệu từ form chưa gửi.
- Dashboard hỗ trợ cho phép mọi nhân viên tìm log của mọi khách hàng.

### Test cần thực hiện

1. Gây lỗi phân quyền bằng **dữ liệu thử nghiệm**.
2. Xác minh response lỗi không echo dữ liệu người khác hoặc bí mật hệ thống.
3. Kiểm tra log/trace/crash ở các sink được duyệt bằng tài khoản kiểm thử.
4. Xác minh nhân viên không có quyền raw log chỉ nhận trường đã che hoặc bị từ chối.
5. Kiểm tra quyền export log, thời hạn lưu và audit hoạt động xem log.
6. Xác nhận không tự gửi dữ liệu thử nghiệm nhạy cảm sang đối tác ngoài phạm vi.

Việc audit “ai đã truy cập gì” cũng tạo dữ liệu liên quan đến nhân viên. Audit cần mục đích rõ, trường tối thiểu, quyền đọc phù hợp và khả năng chống sửa đổi theo chính sách.

## 21. Kiểm thử có kiểm soát để không tạo vi phạm mới

Một môi trường thử nghiệm thiếu kiểm soát có thể trở thành nguồn lộ dữ liệu cá nhân. Thực hành phù hợp là:

- Dùng fixture tổng hợp hoặc dữ liệu đã được khử định danh thực sự theo tiêu chí phù hợp; không mặc định “đã băm email” nghĩa là vô danh.
- Không copy toàn bộ database production sang test chỉ để có dữ liệu thực tế nếu không có căn cứ và kiểm soát phù hợp.
- Phân quyền tài khoản kiểm thử; giới hạn thời hạn và bảo vệ secret/token.
- Dùng domain/email/điện thoại giả không liên hệ với cá nhân thật.
- Không thực hiện kiểm thử xâm nhập trái phép vào tài nguyên của khách hàng hoặc đối tác.
- Giới hạn log test; không đính payload chứa PII vào ticket, chat hoặc ảnh màn hình công khai.
- Xóa fixture, bản export, file tạm sau kiểm thử theo chính sách.
- Lưu bằng chứng chỉ đủ chứng minh quyền đúng/sai: actor, resource giả, action, kết quả, thời điểm và policy version.

### Kiểm thử production có an toàn không?

Một số lỗi phân quyền chỉ xuất hiện dưới cấu hình production, nhưng kiểm thử trên production có thể gây truy cập dữ liệu thật. Nếu cần kiểm thử production, phải được phê duyệt rõ phạm vi, tài khoản và tập dữ liệu test, giới hạn hành động, kế hoạch rollback, giám sát và xử lý sự cố. Không tự ý thử đoán mã người dùng thật hoặc tải dữ liệu không thuộc quyền chỉ để “chứng minh lỗi”.

Việc thay thế môi trường bằng staging không đủ nếu staging có cấu hình IAM, caching, service account hoặc policy khác production. Cần có kiểm thử cấu hình và kiểm soát chênh lệch môi trường.

## 22. Tự động hóa kiểm thử quyền và tích hợp CI/CD

Kiểm thử thủ công hữu ích khi khám phá đường đi dữ liệu, nhưng **kiểm thử hồi quy tự động** giúp ngăn lỗi quay lại khi API, DTO, policy hoặc quan hệ dữ liệu thay đổi.

### Ba lớp kiểm thử

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit/policy tests | Xác minh quyết định allow/deny với input thuộc tính | Role customer + đơn không thuộc owner => deny |
| Integration tests | Xác minh API thực, repository, IAM, cache và data store | User A không đọc user B bằng direct API |
| End-to-end tests | Xác minh hành trình qua gateway, UI/mobile, service và export | Đổi tài khoản không lộ dữ liệu cũ |

Nên bổ sung kiểm thử cấu hình storage/IAM, schema contract, kiểm soát search index, queue và các thay đổi quyền trong runtime. Tổ chức có thể kiểm thử dựa trên thuộc tính (*property-based testing*) để kiểm tra những bất biến như:

> Với mọi user không có quyền đọc bản ghi R, mọi API đọc và xuất liên quan phải không trả dữ liệu của R.

### Pseudocode cho bộ test phân quyền

```text
for subject in test_subjects:
    for resource in test_resources:
        for action in covered_actions:
            expected = trusted_policy_spec(subject, resource, action)
            observed = invoke_real_endpoint(subject, resource, action)
            assert authorization_result_matches(expected, observed)
            assert response_fields_subset_of_allowed(subject, resource, action)
            if expected == DENY:
                assert no_unauthorized_side_effect(resource)
                assert no_sensitive_data_in_response(observed)
```

Đây là khung ý tưởng, không phải test runner hoàn chỉnh. **Nguồn kỳ vọng phải độc lập với logic bị kiểm thử**: nếu test hỏi chính policy engine đang lỗi “phải cho phép không?” rồi so sánh với policy engine đó, test dễ cho kết quả giả tạo. Dùng đặc tả đã được review, fixture và tập kỳ vọng do chủ sở hữu quyền phê duyệt.

### Điểm chặn trước phát hành

Một pipeline có thể chặn thay đổi nếu:

- Test truy cập chéo user hoặc tenant thất bại.
- Response schema xuất thêm trường chưa được duyệt.
- Test mass assignment cho phép sửa trường nhạy cảm.
- Cấu hình storage cho phép đọc public ngoài phạm vi dự kiến.
- Quyền service account tăng vượt hợp đồng.
- Quyền đã thu hồi vẫn hiệu lực quá giới hạn đã phê duyệt.
- Test export tạo file chứa bản ghi ngoài phạm vi.

Không dùng một con số phần trăm “test pass” để che phủ lỗ hổng nghiêm trọng. Một ca BOLA fail có thể quan trọng hơn hàng trăm kiểm thử giao diện pass.

## 23. Ví dụ thực hành: kiểm thử hệ thống hỗ trợ khách hàng

### Bối cảnh

Một hệ thống hỗ trợ có hai tenant A và B. Nhân viên `support_a` được giao ticket của khách Alice. Giao diện hiển thị trạng thái đơn nhưng gọi API:

```http
GET /v1/support/orders/order_a1?include=customer
Authorization: Bearer <support_a_token>
```

Response trả ID, trạng thái, tên, email, số điện thoại và ghi chú nội bộ. Trưởng nhóm sản phẩm cho rằng việc hiển thị tên khách là cần thiết, nhưng email/điện thoại/ghi chú không phục vụ ticket đang xử lý.

### Xác định test

**Ca 1 – Đúng ticket:** `support_a` đọc trạng thái của `order_a1` trong phạm vi ticket đang mở; response chỉ chứa trường được duyệt.

**Ca 2 – Khác ticket:** `support_a` tìm `order_a2` không được giao; request bị từ chối.

**Ca 3 – Khác tenant:** dùng ID `order_b1`; bị từ chối dù có vai trò support.

**Ca 4 – Tham số expand:** gửi `include=customer,internal_notes`; không làm lộ trường ngoài hợp đồng.

**Ca 5 – Ticket đóng:** sau khi đóng ticket, cùng danh tính không còn quyền đọc dữ liệu theo chính sách.

**Ca 6 – Export:** support gọi endpoint tải hàng loạt; bị từ chối nếu không có quyền export riêng.

**Ca 7 – Cache:** sau khi support rời ticket, API/CDN cache không trả response đã lưu chứa dữ liệu cũ.

**Ca 8 – Log:** truy vấn và lỗi từ chối không bị ghi với body nhạy cảm; chỉ audit metadata cần thiết.

### Bảng kết quả minh họa

| Test ID | Hành động | Kỳ vọng | Kết quả giả định | Đánh giá |
| --- | --- | --- | --- | --- |
| AUTH-01 | Support đọc trạng thái ticket được giao | Allow, chỉ trường status | Có thêm email/phone | **FAIL** |
| AUTH-02 | Support đọc ticket của người khác | Deny | `403`, không có body nhạy cảm | PASS |
| AUTH-03 | Support đọc đơn của tenant B | Deny | `404`, không lộ chi tiết | PASS |
| AUTH-04 | Support thêm `include=internal_notes` | Deny hoặc lọc trường | Trả ghi chú nội bộ | **FAIL** |
| AUTH-05 | Đọc sau khi ticket hết quyền | Deny | Quyền cache còn 10 phút | **CẦN ĐỐI CHIẾU CHÍNH SÁCH** |
| AUTH-06 | Support export đơn hàng | Deny | `403`, không tạo file | PASS |

Bảng chỉ là **dữ liệu giảng dạy**, không phải kết quả chạy test. Trường hợp cache còn 10 phút không thể kết luận pass/fail nếu chưa có chính sách hiệu lực quyền và giới hạn cache rõ; cần yêu cầu chủ sở hữu xác định trước rồi kiểm chứng.

### Biện pháp khắc phục

- Đổi DTO hỗ trợ thành allowlist trường theo mục đích.
- Kiểm quyền owner/ticket/tenant ở backend.
- Tách quyền xem và quyền export.
- Giới hạn quyền theo trạng thái ticket, loại bỏ cache không phù hợp.
- Thêm unit/integration/e2e regression tests cho các trường hợp từ chối.
- Rà soát log và dữ liệu đã xuất trước đó trong phạm vi cần thiết.

## 24. Ghi nhận lỗi và chứng cứ để có thể tái hiện

Một phát hiện chất lượng không chỉ ghi “API có thể lộ data”. Nó phải chứng minh **đường thực thi, phạm vi, kỳ vọng chính sách, kết quả và rủi ro đối với chủ thể**.

### Mẫu báo cáo phát hiện

```yaml
finding:
  id: AUTH-PRIV-027
  title: "Support agent nhận email ngoài phạm vi ticket"
  environment: "staging"
  surface: "GET /v1/support/orders/{id}"
  actor: "support_agent - fixture support_a"
  resource: "order_a1 - tenant_a"
  action: "read"
  expected: "Chỉ id, status, error_code"
  observed: "Response có customer.email"
  policy_reference: "OrderSupportView v2"
  data_subject_impact: "Có thể tiết lộ thông tin liên hệ ngoài mục đích"
  evidence:
    request_id: "req_test_771"
    response_schema_diff: "customer.email: unexpected"
  severity: "Chờ triage theo tác động và khả năng khai thác"
  reproduction: "Sử dụng fixture tổng hợp và token test"
  owner: "Order API team"
  status: "open"
  remediation: "DTO allowlist + field authorization"
  regression_test: "AUTH-PRIV-027"
```

Mẫu trên là dữ liệu giả. Khi báo cáo thật, không chép access token, email khách hàng thật, tài liệu định danh hay response body chứa PII vào ticket chung. Lưu bằng chứng cần thiết ở nơi được phân quyền; dùng reference/marker thay giá trị nhạy cảm.

### Đánh giá mức độ nghiêm trọng

Xem ít nhất: khả năng lạm dụng, số lượng/chủng loại dữ liệu, số người bị ảnh hưởng, khả năng tiếp cận từ internet/nội bộ, việc phát hiện và thu hồi, hậu quả với cá nhân và mức chắc chắn của bằng chứng. Lỗ hổng đọc chéo tenant với dữ liệu nhạy cảm có thể rất nghiêm trọng, ngay cả khi mới tìm thấy qua tài khoản thử.

Nếu phát hiện trên môi trường thực với khả năng ảnh hưởng dữ liệu thật, cần thực hiện **quy trình báo cáo và ứng phó sự cố** của tổ chức thay vì tự do tiếp tục khai thác. Một test phát hiện đường lộ **chưa tự chứng minh** đã có người sử dụng đường đó để đọc dữ liệu; điều tra và phân loại data breach phải dựa trên bằng chứng và quy định áp dụng.

## 25. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ test màn hình ẩn/hiện nút | Direct API vẫn cho hành động ngoài quyền | Test backend và mọi đường dữ liệu |
| Có một user duy nhất trong fixture | Không thể phát hiện BOLA hoặc lộ chéo tenant | Tạo ít nhất hai user, hai tenant và nhiều role |
| Chỉ xem status `403` | Side effect đã xảy ra hoặc body/header vẫn lộ | Kiểm trạng thái dữ liệu và response đầy đủ |
| Chỉ test quyền ngang | Bỏ lọt quyền admin/export hoặc trường nhạy cảm | Bao phủ object, function, property, purpose |
| Tin `tenant_id` do client gửi | Dễ truy cập chéo tenant | Ràng buộc bằng identity và policy server |
| Dùng chính code phân quyền làm expected result | Test và sản phẩm có thể cùng sai | Expected độc lập, review bởi owner |
| Kết luận an toàn nhờ mã hóa | Người có quyền rộng vẫn đọc sai dữ liệu | Giảm dữ liệu và phân quyền đúng phạm vi |
| Chỉ test happy path | Quyền hết hạn, bị thu hồi hoặc lỗi cache không được thấy | Test deny, expiry, change, race, recovery |
| Không rà soát export, CDN, storage và logs | Dữ liệu rò từ đường phụ | Kiểm kê toàn bộ bề mặt |
| Dùng dữ liệu thật thiếu kiểm soát | Test tạo chính sự cố dữ liệu cá nhân | Fixture tổng hợp, tài khoản test và phạm vi được duyệt |
| Trả nhiều trường rồi frontend lọc | Network vẫn lộ dữ liệu | DTO/schema allowlist ở backend |
| Chỉ test role, không test mục đích | Dùng dữ liệu hợp lệ cho mục đích khác | Thiết kế quyền theo purpose/relationship khi áp dụng |
| Cho rằng logout xóa mọi bản sao | Dữ liệu có thể ở cache, backup hoặc thiết bị offline | Test vòng đời, TTL, thu hồi và restore |
| Test pass một lần rồi bỏ | Quyền đổi khi thêm trường, tính năng, vendor | Regression và re-review theo thay đổi |

## 26. Checklist trước khi xác nhận quyền truy cập dữ liệu đạt yêu cầu

**Chính sách và dữ liệu thử**

- [ ] Có danh sách hoạt động xử lý, mục đích, nhóm dữ liệu và bên nhận.
- [ ] Ma trận subject–action–resource–context có chủ sở hữu phê duyệt.
- [ ] Fixture gồm nhiều user, role, tenant, trạng thái ticket và tài nguyên nhạy cảm giả.
- [ ] Expected allow/deny và trường trả về được xác định độc lập với code đang test.
- [ ] Có ca test dữ liệu hợp lệ và ca từ chối, không chỉ happy path.

**Đường truy cập**

- [ ] Kiểm object-level, function-level và property/field-level.
- [ ] REST/GraphQL/gRPC, endpoint legacy và API nội bộ có kiểm tra quyền.
- [ ] Search, list, pagination, count, filter, bulk export và direct storage được bao phủ.
- [ ] Database/RLS, view, service accounts và cache tách tenant/owner.
- [ ] Event queue, log, BI, SDK, đối tác và bản xuất có phạm vi phù hợp.
- [ ] Error/header/metadata không tiết lộ dữ liệu cá nhân hoặc secret ngoài nhu cầu.

**Thay đổi và vòng đời**

- [ ] Sau logout, đổi role, hết hạn, thu hồi hoặc đóng ticket không còn quyền ngoài chính sách.
- [ ] Job nền và file tải xuống có thời hạn/cơ chế kiểm quyền rõ.
- [ ] Mobile offline, backup/restore, outbox và cache không tái cấp quyền sai.
- [ ] Quy trình quyền của chủ thể không tiết lộ dữ liệu người khác.
- [ ] Dữ liệu hết hạn hoặc đã xóa không còn được truy cập ngoài ngoại lệ lưu giữ hợp lệ.
- [ ] Khi thay đổi mục đích, trường dữ liệu, tenant model hoặc đối tác, kiểm thử được cập nhật.

**Bằng chứng và phát hành**

- [ ] Kết quả ghi cả status, response schema, side effect và audit metadata cần thiết.
- [ ] Không đưa dữ liệu cá nhân thật hoặc bí mật vào report/log không có quyền.
- [ ] Các lỗi phân quyền nghiêm trọng được sửa và xác nhận bằng regression tests.
- [ ] Có owner, thời hạn khắc phục, đánh giá tác động và quyết định rủi ro còn lại.
- [ ] Những điểm chưa kiểm được được nêu rõ, không tuyên bố “an toàn toàn diện”.

### Câu hỏi tự đánh giá

1. Vì sao một API yêu cầu đăng nhập thành công vẫn có thể mắc lỗi BOLA?
2. Sự khác nhau giữa lỗi quyền ở cấp bản ghi và lỗi quyền ở cấp trường là gì?
3. Tại sao test `403` chưa đủ nếu API có thể đã tạo file export hoặc ghi dữ liệu trước khi từ chối?
4. Một nhân viên có vai trò hỗ trợ nhưng không có ticket được giao có thể được xem dữ liệu nào? Điều kiện gì cần kiểm?
5. Làm sao xây fixture để phát hiện truy cập chéo người dùng **trong cùng tenant** và chéo tenant?
6. Một endpoint GraphQL cho client chọn trường có tự bảo đảm data minimization không?
7. Sau khi nhân viên mất quyền, vì sao URL ký tạm hoặc cache có thể còn truy cập được?
8. Khi người dùng yêu cầu tải dữ liệu của chính họ, vì sao cần kiểm quyền và phạm vi trước khi trả file?
9. Một bộ test dùng cùng logic policy của sản phẩm để tính expected result có điểm yếu nào?
10. Những đường nào ngoài API HTTP cần kiểm tra trước khi kết luận quyền truy cập dữ liệu đã được kiểm chứng?

## 27. Kết luận

**Kiểm thử quyền truy cập dữ liệu** không dừng ở việc xác thực thành công hoặc một vài mã phản hồi HTTP. Nó phải chứng minh rằng **đúng chủ thể, đúng hành động, đúng bản ghi, đúng trường, đúng mục đích và đúng thời điểm** mới được truy cập, trong khi mọi đường vượt quyền đều bị ngăn và không tạo ra dữ liệu rò rỉ ở response, storage, cache, log, export hoặc các microservices liên quan.

Cách làm bền vững là xuất phát từ ma trận quyền rõ ràng, fixture tổng hợp có nhiều người dùng và tenant, kiểm thử allow/deny ở từng tầng, xác minh side effect, tự động hóa hồi quy và ghi nhận rủi ro cùng bằng chứng mà không làm lộ dữ liệu thật. Gắn kiểm thử với **Privacy by Design, giảm thu thập, minh bạch, quản lý chia sẻ, thời hạn lưu, xóa và quyền của chủ thể dữ liệu** giúp việc xác minh không chỉ phát hiện lỗi kỹ thuật mà còn bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân.
