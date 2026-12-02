# Function-level access: kiểm soát quyền ở cấp chức năng

## Mục tiêu bài học

Sau bài học này, người học có thể:

- Phân biệt xác thực, phân quyền ở cấp chức năng và phân quyền ở cấp đối tượng/dữ liệu.
- Nhận diện lỗi Broken Function Level Authorization (BFLA) trong API và ứng dụng.
- Lập inventory endpoint, thao tác và chức năng đặc quyền để xây dựng ma trận quyền.
- Thiết kế kiểm tra quyền phía máy chủ theo nguyên tắc mặc định từ chối và quyền tối thiểu.
- Kiểm thử cả đường truy cập trực tiếp, HTTP method, phiên bản API, resolver và tác vụ nền.
- Ghi bằng chứng, xử lý phát hiện và duy trì kiểm soát khi chức năng hoặc vai trò thay đổi.

## 1. Function-level access là gì?

Function-level access (kiểm soát truy cập ở cấp chức năng) xác định một danh tính được phép thực hiện hành động nào trong hệ thống. Một chức năng có thể là xem báo cáo, tạo đơn hàng, hoàn tiền, khóa tài khoản, thay đổi cấu hình, xuất dữ liệu hoặc quản lý người dùng.

Xác thực trả lời câu hỏi “người gọi là ai?”. Phân quyền cấp chức năng trả lời “người gọi có được phép thực hiện hành động này không?”. Phân quyền cấp đối tượng trả lời “người gọi có được phép thực hiện hành động đó trên bản ghi cụ thể này không?”. Ba câu hỏi liên quan nhưng không thay thế cho nhau.

Ví dụ, một nhân viên hỗ trợ đã đăng nhập và có quyền xem đơn hàng có thể vẫn không được phép hoàn tiền. Ngay cả khi nhân viên có quyền hoàn tiền, họ có thể chỉ được hoàn tiền cho đơn hàng thuộc nhóm hoặc phạm vi được giao. Vì vậy, hệ thống thường cần kiểm tra quyền chức năng và quyền trên đối tượng trong cùng một yêu cầu.

Lỗi Broken Function Level Authorization (BFLA) xảy ra khi ứng dụng không thực thi đúng quy tắc quyền ở cấp chức năng. Người dùng có quyền thấp có thể gọi trực tiếp một endpoint hoặc thao tác dành cho quản trị viên, nhân viên đặc quyền hay một vai trò khác. Lỗi thường xuất hiện khi backend chỉ ẩn nút giao diện, dựa vào tên URL, hoặc giả định rằng người dùng sẽ không biết endpoint.

## 2. Phân biệt BFLA với các lỗi kiểm soát truy cập khác

| Khái niệm | Câu hỏi bị kiểm tra sai | Ví dụ |
|---|---|---|
| Broken Function Level Authorization (BFLA) | Danh tính này có được phép gọi chức năng không? | Người dùng thường gọi được `/admin/users/export` dù chỉ quản trị viên mới được xuất dữ liệu |
| Broken Object Level Authorization (BOLA/IDOR) | Danh tính này có được phép thao tác trên đối tượng cụ thể không? | Nhân viên xem được đơn hàng của khách hàng khác bằng cách đổi `orderId` |
| Broken Object Property Level Authorization (BOPLA) | Danh tính này có được phép đọc hoặc sửa trường cụ thể không? | Người dùng tự gửi `role=admin` trong request cập nhật hồ sơ |
| Authentication failure | Danh tính có được xác minh đúng không? | Endpoint quản trị chấp nhận request không có thông tin xác thực |
| Session/token weakness | Phiên hoặc token có được bảo vệ và xác minh đúng không? | Token hết hạn vẫn được chấp nhận hoặc token có thể bị giả mạo |

Một request có thể đồng thời mắc nhiều lỗi. Ví dụ, endpoint quản trị không kiểm tra quyền chức năng (BFLA), sau đó trả về dữ liệu của mọi tenant (BOLA) và cho phép sửa trường `isAdmin` (BOPLA). Khi phân tích, ghi rõ từng lớp kiểm soát bị thiếu để chọn biện pháp khắc phục phù hợp.

## 3. Bề mặt chức năng cần kiểm kê

Không chỉ endpoint có chữ `admin` mới là chức năng đặc quyền. Chức năng nhạy cảm có thể nằm trong API thông thường, GraphQL resolver, RPC, webhook, giao diện nội bộ, tác vụ nền hoặc luồng hỗ trợ.

Các nhóm chức năng thường cần xem xét:

- **Quản trị danh tính:** tạo, khóa, mở khóa, xóa tài khoản; đặt lại MFA; thay đổi vai trò hoặc nhóm.
- **Quản trị cấu hình:** thay đổi policy, feature flag, domain, endpoint, khóa hoặc tham số hệ thống.
- **Tài chính:** hoàn tiền, điều chỉnh số dư, hủy giao dịch, thay đổi thông tin thanh toán.
- **Dữ liệu:** xuất, tải xuống, xóa hàng loạt, truy vấn báo cáo hoặc truy cập dữ liệu nhạy cảm.
- **Vận hành:** triển khai, chạy lại job, xem log đặc quyền, thay đổi trạng thái dịch vụ hoặc kích hoạt tác vụ bảo trì.
- **Hỗ trợ khách hàng:** truy cập hồ sơ, giả lập phiên hỗ trợ, thay đổi thông tin hoặc thao tác thay mặt người dùng.
- **Tích hợp:** quản lý API key, webhook, OAuth client, service account và quyền của ứng dụng bên thứ ba.
- **Bảo mật:** quản lý chính sách, danh sách cho phép, thiết bị tin cậy, khóa ký và cấu hình kiểm soát.

Với mỗi chức năng, xác định ai có thể gọi, trong điều kiện nào, trên phạm vi dữ liệu nào và hành động có tạo tác động không thể đảo ngược hay không.

## 4. Nguyên nhân phổ biến của BFLA

| Nguyên nhân | Biểu hiện | Rủi ro |
|---|---|---|
| Chỉ ẩn chức năng trên UI | Nút quản trị bị ẩn nhưng endpoint vẫn nhận request | Người dùng gọi trực tiếp API và vượt giao diện |
| Thiếu kiểm tra quyền phía server | Backend chỉ xác minh token hoặc trạng thái đăng nhập | Bất kỳ tài khoản đã xác thực nào cũng có thể gọi chức năng |
| Dựa vào tên hoặc đường dẫn | Backend tin rằng `/admin/` chỉ dành cho admin | Route alias, route mới hoặc endpoint cũ không được bảo vệ |
| Kiểm tra quyền không nhất quán | Một controller kiểm tra role, controller khác quên kiểm tra | Bỏ sót trong chức năng mới hoặc nhánh xử lý phụ |
| HTTP method không được kiểm soát | GET bị bảo vệ nhưng POST, PUT, PATCH hoặc DELETE không có policy tương ứng | Có thể gọi cùng chức năng qua method khác |
| API phiên bản cũ bị bỏ quên | V2 được bảo vệ nhưng V1 vẫn còn hoạt động | Endpoint cũ trở thành đường vòng |
| Quyền mặc định quá rộng | Người dùng mới hoặc service account nhận role mặc định có đặc quyền | Mở rộng quyền ngoài nhu cầu |
| Nhầm vai trò với quyền | Chỉ kiểm tra tên role nhưng không xét phạm vi và điều kiện | Nhân viên có role đúng tên vẫn truy cập chức năng ngoài nhiệm vụ |
| Tác vụ nền thiếu xác minh | Job hoặc message handler tin dữ liệu do người dùng gửi | Người gọi gián tiếp kích hoạt thao tác đặc quyền |
| Cache kết quả phân quyền sai | Cache dùng chung giữa người dùng hoặc tenant | Quyền của người này được áp dụng cho người khác |

## 5. Mô hình quyền ở cấp chức năng

### 5.1. Vai trò và quyền cụ thể

Role-Based Access Control (RBAC) gán quyền thông qua vai trò. Ví dụ, `support_agent` có quyền `order.read.assigned`, `finance_operator` có quyền `payment.refund`, còn `platform_admin` có quyền quản trị một số cấu hình nền tảng.

Không nên để tên role tự nó trở thành quy tắc mơ hồ trong mọi nơi. Hãy định nghĩa quyền cụ thể theo hành động và tài nguyên, ví dụ:

- `user.read.basic`
- `user.disable`
- `order.read.assigned`
- `order.cancel`
- `payment.refund`
- `report.export.sensitive`
- `security.policy.update`

Một role có thể bao gồm nhiều permission. Mỗi permission cần mô tả ý nghĩa, chủ sở hữu, điều kiện áp dụng và quy trình phê duyệt. Khi cần giới hạn theo thuộc tính như tenant, nhóm, vùng, mức giao dịch hoặc thời gian, kết hợp Attribute-Based Access Control (ABAC) hoặc policy tương đương.

### 5.2. Ma trận chức năng và vai trò

Ví dụ ma trận rút gọn:

| Chức năng | Khách hàng | Support agent | Finance operator | Platform admin |
|---|---:|---:|---:|---:|
| Xem hồ sơ của chính mình | Cho phép | Không mặc định | Không mặc định | Theo nhiệm vụ |
| Xem đơn được giao | Không | Cho phép | Theo nhu cầu | Theo nhiệm vụ |
| Hủy đơn chưa xử lý | Theo điều kiện | Theo quy trình | Không mặc định | Theo nhiệm vụ |
| Hoàn tiền | Không | Không mặc định | Cho phép theo hạn mức | Theo phê duyệt |
| Xuất báo cáo nhạy cảm | Không | Không | Theo phạm vi | Theo nhiệm vụ và audit |
| Thay đổi policy bảo mật | Không | Không | Không | Cho phép theo quy trình đặc quyền |
| Quản lý tài khoản quản trị | Không | Không | Không | Tách quyền và phê duyệt |

Ma trận phải phản ánh quy tắc nghiệp vụ thực tế. “Theo nhiệm vụ” hoặc “theo điều kiện” cần được cụ thể hóa bằng policy: phạm vi dữ liệu, hạn mức, trạng thái, phê duyệt kép, thời hạn hoặc lý do truy cập. Tránh dùng một role quản trị toàn năng cho mọi thao tác.

### 5.3. Quy tắc quyết định truy cập

Một quyết định cho phép nên dựa trên tối thiểu:

1. Danh tính đã được xác thực và còn hiệu lực.
2. Quyền cụ thể cho hành động đang yêu cầu.
3. Phạm vi dữ liệu hoặc đối tượng mà người gọi được phép thao tác.
4. Điều kiện nghiệp vụ như trạng thái, hạn mức, tenant, thời gian hoặc phê duyệt.
5. Ngữ cảnh rủi ro khi cần, chẳng hạn thiết bị, mạng, MFA hoặc mức độ nhạy cảm.

Nếu không xác định được policy hoặc dịch vụ phân quyền gặp lỗi, hệ thống cần từ chối theo hướng an toàn. Không chuyển sang cho phép chỉ vì không tải được danh sách quyền.

## 6. Quy trình kiểm kê và review function-level access

### Bước 1 — Thu thập danh sách chức năng và endpoint

Kết hợp API specification, route/controller, gateway, GraphQL schema, RPC definition, giao diện, job scheduler và message consumer. Đối chiếu tài liệu với code và cấu hình đang triển khai.

Với mỗi entry point, ghi:

- Method và path hoặc operation/resolver name.
- Phiên bản API, service và môi trường.
- Chức năng nghiệp vụ và mức độ nhạy cảm.
- Danh tính được yêu cầu: người dùng, service account, client hoặc webhook.
- Quyền cụ thể cần có và phạm vi đối tượng.
- Chủ sở hữu kỹ thuật và owner nghiệp vụ.
- Tác động của hành động: đọc, ghi, xóa, xuất dữ liệu, chuyển tiền hoặc thay đổi cấu hình.

Đừng chỉ tìm route có tiền tố `/admin`. Các chức năng nhạy cảm có thể mang tên bình thường như `/users/{id}/status`, `POST /reports/export` hoặc mutation `approvePayment`.

### Bước 2 — Phân loại chức năng

Phân nhóm theo tác động và dữ liệu: công khai, người dùng thông thường, dữ liệu cá nhân, tài chính, vận hành, quản trị và bảo mật. Đánh dấu thao tác đặc quyền, thao tác hàng loạt, thao tác không thể đảo ngược và thao tác có thể cấp thêm quyền.

Chức năng cấp quyền, xuất dữ liệu, hoàn tiền, xóa hàng loạt hoặc thay đổi cấu hình bảo mật thường cần review sâu hơn vì có tác động rộng hoặc khó khôi phục.

### Bước 3 — Xác định policy mong đợi

Với từng chức năng, trả lời:

- Ai được phép gọi và vì lý do nghiệp vụ nào?
- Quyền nào là bắt buộc? Có cần role, permission, thuộc tính hoặc phê duyệt không?
- Người gọi được thao tác trên phạm vi nào: bản thân, nhóm, tenant, khu vực hay toàn hệ thống?
- Có điều kiện về trạng thái đối tượng, hạn mức, thời gian hoặc MFA không?
- Có cần tách người yêu cầu và người phê duyệt (separation of duties) không?
- Nếu thiếu thông tin hoặc policy service lỗi, hệ thống xử lý thế nào?

Ghi policy bằng ngôn ngữ rõ ràng trước khi kiểm thử. Không suy ra quyền mong đợi từ hành vi hiện tại của ứng dụng vì hành vi đó có thể chính là lỗi cần phát hiện.

### Bước 4 — Kiểm tra mọi đường vào

Kiểm tra route chính, alias, route cũ, phiên bản API, method khác, endpoint nội bộ, GraphQL resolver, RPC method, webhook và tác vụ nền. Xác minh middleware hoặc policy được áp dụng ở đúng điểm thực thi phía server.

Kiểm tra các trường hợp:

- Người dùng chưa đăng nhập.
- Người dùng đã đăng nhập nhưng không có permission.
- Người dùng có permission nhưng thuộc tenant hoặc nhóm khác.
- Service account có quyền đọc nhưng thử gọi thao tác ghi.
- Quyền vừa bị thu hồi nhưng token hoặc cache cũ vẫn còn hiệu lực.
- Chức năng được gọi qua API cũ hoặc đường nội bộ.
- Request dùng method, content type hoặc encoding khác nhưng cùng mục đích.

### Bước 5 — Kiểm tra quyền trên đối tượng và thuộc tính

Sau khi xác nhận quyền chức năng, kiểm tra riêng quyền trên từng bản ghi và trường dữ liệu. Người có `order.read` chưa chắc được xem mọi đơn hàng; người có `user.update` chưa chắc được sửa `role`, `isAdmin` hoặc `accountStatus`.

Không dùng việc endpoint đã kiểm tra role để thay cho kiểm tra tenant, owner, assignment hoặc field-level policy. Hai lớp này cần được thực thi ở server và có kiểm thử riêng.

### Bước 6 — Kiểm tra tác vụ bất đồng bộ và quyền gián tiếp

Nếu API tạo message hoặc job, ghi danh tính khởi tạo và quyền cần thiết cho thao tác sau đó. Worker không nên tin một trường như `requestedByRole=admin` do client truyền. Dữ liệu message cần được xác thực nguồn, kiểm tra tính toàn vẹn và liên kết với yêu cầu đã được cấp quyền.

Với tác vụ đặc quyền, cân nhắc phát hành một command có chữ ký hoặc record yêu cầu được lưu phía server, gắn actor, scope, thời điểm, lý do và approval. Worker xác minh quyền và trạng thái trước khi thực thi; không chỉ dựa vào việc message đã nằm trong queue.

### Bước 7 — Kiểm tra audit và khả năng truy vết

Với chức năng nhạy cảm, ghi actor, action, target, kết quả, thời điểm, correlation ID, nguồn gọi và lý do nghiệp vụ khi cần. Ghi cả lần bị từ chối để phát hiện dò tìm chức năng đặc quyền. Log không được chứa token, mật khẩu, dữ liệu thẻ hoặc payload nhạy cảm không cần thiết.

### Bước 8 — Ghi nhận, khắc phục và retest

Mỗi phát hiện cần có endpoint/operation, vai trò thử nghiệm, policy mong đợi, request đã làm sạch, phản hồi, bằng chứng phía server, tác động, mức độ, owner và hạn xử lý. Sau khi sửa, chạy lại ca cho phép và ca từ chối, kiểm tra cả phiên bản và đường gọi khác có liên quan.

## 7. Kiểm soát ở phía máy chủ

### 7.1. Thực thi policy tại điểm tin cậy

Mọi request phải được kiểm tra quyền tại backend hoặc lớp policy có thẩm quyền. Giao diện có thể ẩn hoặc vô hiệu hóa nút để cải thiện trải nghiệm, nhưng không phải là ranh giới bảo mật.

Ví dụ pseudocode:

```text
function refundPayment(request, actor):
    requireAuthenticated(actor)
    requirePermission(actor, "payment.refund")

    payment = loadPayment(request.paymentId)
    requireCanAccessPayment(actor, payment)
    require(payment.status == "captured")
    require(payment.amount <= actor.refundLimit)
    requireApprovalIfRequired(actor, payment)

    recordAudit(actor, "payment.refund.requested", payment.id)
    return executeRefund(payment)
```

Đây là minh họa logic. Trong ứng dụng thực tế, cần xử lý transaction, chống gửi lặp, concurrency, lỗi nhà cung cấp và trạng thái trung gian để tránh hoàn tiền hai lần hoặc ghi trạng thái không nhất quán.

### 7.2. Quyền tối thiểu và mặc định từ chối

- Cấp quyền theo chức năng cần thiết, không cấp role rộng chỉ để tránh lỗi truy cập.
- Tách quyền đọc, tạo, cập nhật, xóa, phê duyệt và quản trị.
- Dùng scope theo tenant, nhóm, assignment hoặc tài nguyên.
- Mặc định từ chối khi không có policy phù hợp.
- Thu hồi quyền kịp thời khi thay đổi công việc, nhóm hoặc trạng thái tài khoản.
- Giới hạn quyền service account và worker theo đúng tác vụ.
- Với thao tác rủi ro cao, yêu cầu xác thực tăng cường, phê duyệt kép hoặc thời hạn quyền ngắn.

### 7.3. Kiểm tra nhất quán giữa method và route

Một chức năng có thể được gọi qua nhiều method hoặc endpoint. Ví dụ, `GET /users/export`, `POST /users/export`, `POST /reports/generate` hoặc một GraphQL mutation có thể dẫn tới cùng thao tác xuất dữ liệu. Tất cả đường vào phải có policy tương ứng.

Không giả định `OPTIONS`, `HEAD`, method override, route alias hoặc endpoint nội bộ không có tác động bảo mật. Xác định hành vi thực tế của framework và gateway; bảo đảm không có method không được dự kiến vô tình kích hoạt chức năng.

### 7.4. Phân quyền ở GraphQL và RPC

GraphQL thường có một endpoint chung, nên chỉ bảo vệ route `/graphql` là chưa đủ. Cần kiểm tra quyền ở resolver, mutation và field nhạy cảm. Một query có thể gọi nhiều resolver; mỗi resolver cần xác minh permission và scope cần thiết.

Với gRPC hoặc RPC, kiểm tra quyền theo từng method và resource trong message. Xác minh interceptor có được áp dụng đồng nhất, nhưng vẫn giữ kiểm tra nghiệp vụ tại service method. Không dựa vào tên package hoặc service để suy ra quyền.

## 8. Ví dụ cấu hình permission minh họa

Một policy có thể mô tả permission theo chức năng và scope. Cấu trúc cụ thể phụ thuộc framework hoặc policy engine:

```yaml
permissions:
  - name: order.read.assigned
    description: Read orders assigned to the support agent
    resource: order
    action: read
    scope: assigned

  - name: payment.refund
    description: Request a refund within the operator limit
    resource: payment
    action: refund
    scope: approved-merchant
    conditions:
      - payment.status == captured
      - payment.amount <= actor.refund_limit

  - name: security.policy.update
    description: Update security policy after privileged approval
    resource: security-policy
    action: update
    scope: platform
    conditions:
      - actor.has_mfa == true
      - approval.required == true
```

Không dùng cấu hình minh họa này trực tiếp như policy engine. Cần xác định cách hệ thống parse, đánh giá và kiểm thử từng điều kiện; nếu policy không được hiểu hoặc thiếu thuộc tính, kết quả phải từ chối an toàn.

## 9. Chiến lược kiểm thử function-level access

### 9.1. Ma trận kiểm thử

Tạo tài khoản kiểm thử cho từng vai trò và một số scope khác nhau. Với mỗi chức năng, kiểm tra ít nhất:

| Trường hợp | Danh tính / ngữ cảnh | Kết quả mong đợi |
|---|---|---|
| Chưa xác thực | Không có phiên hoặc token hợp lệ | Từ chối; thường là 401 hoặc cơ chế challenge phù hợp |
| Đã xác thực, không có quyền | Người dùng thường gọi chức năng quản trị | Từ chối; thường là 403 hoặc 404 theo chính sách tiết lộ tài nguyên |
| Có quyền chức năng nhưng sai scope | Support agent truy cập đơn không được giao | Từ chối theo policy đối tượng/scope |
| Có quyền và đúng scope | Finance operator hoàn tiền giao dịch hợp lệ trong hạn mức | Cho phép và ghi audit |
| Có quyền nhưng sai điều kiện | Giao dịch chưa capture hoặc vượt hạn mức | Từ chối và ghi lý do phù hợp |
| Quyền đã thu hồi | Token cũ hoặc cache cũ sau khi role bị gỡ | Từ chối trong thời gian thu hồi đã cam kết |
| Đường gọi thay thế | API version cũ, alias, method khác hoặc resolver | Cùng policy; không có đường vòng |
| Tác vụ bất đồng bộ | Message giả mạo hoặc yêu cầu không có approval | Worker từ chối và ghi nhận sự kiện |

Mã HTTP cụ thể có thể phụ thuộc thiết kế. Điều quan trọng là không thực hiện chức năng trái phép và không làm lộ dữ liệu qua response. Tránh dùng phản hồi 404 một cách tùy tiện nếu nó làm mất khả năng giám sát hoặc che giấu lỗi cấu hình; hãy áp dụng chính sách nhất quán.

### 9.2. Kiểm thử âm tính

Kiểm thử âm tính xác minh người không có quyền thực sự bị từ chối. Với một endpoint quản trị, dùng tài khoản người dùng thường và gửi request trực tiếp tới backend, không dựa vào UI. Sau đó kiểm tra log và trạng thái dữ liệu để chắc chắn thao tác không xảy ra.

Ví dụ minh họa trong môi trường thử nghiệm:

```bash
curl -i \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" \
  -X POST \
  https://test.example.invalid/api/admin/users/export \
  -d '{"format":"csv"}'
```

`USER_TOKEN` là biến giữ token tài khoản kiểm thử có quyền thấp; không ghi token thật vào shell history, log hoặc tài liệu. Hostname `.invalid` là ví dụ. Chỉ gửi request tới hệ thống thử nghiệm thuộc phạm vi được phép.

Sau request, xác minh:

- Backend từ chối vì thiếu permission phù hợp.
- Không tạo file export, job, message hoặc side effect.
- Không trả dữ liệu nhạy cảm trong body, header hoặc thông báo lỗi.
- Log ghi nhận actor, chức năng, kết quả từ chối và correlation ID mà không chứa token.
- Tài khoản có quyền phù hợp vẫn sử dụng được chức năng theo policy.

### 9.3. Kiểm thử hồi quy

Khi thêm endpoint hoặc thay đổi route, bổ sung ca kiểm thử quyền vào pipeline. Kiểm tra các vai trò chính, scope, trạng thái đối tượng, API version và resolver. Dùng test policy riêng để phát hiện route không khai báo permission hoặc permission không còn được sử dụng.

## 10. Ưu tiên xử lý phát hiện

| Mức độ | Ví dụ | Hành động |
|---|---|---|
| Nghiêm trọng | Người dùng thường có thể thay đổi role, truy cập quản trị nền tảng, hoàn tiền hàng loạt hoặc xuất dữ liệu nhạy cảm diện rộng | Giới hạn chức năng, bảo toàn log, đánh giá tác động và xử lý quyền/phiên có liên quan ngay |
| Cao | Vai trò thấp gọi được chức năng quản trị hoặc thao tác tài chính ngoài hạn mức | Chặn đường gọi, sửa policy phía server, kiểm tra các endpoint tương tự và retest |
| Trung bình | Một API version cũ hoặc route phụ thiếu kiểm tra quyền nhưng phạm vi dữ liệu hạn chế | Gỡ hoặc bảo vệ route, thêm test hồi quy và cập nhật inventory |
| Thấp | Ma trận quyền hoặc tài liệu owner chưa đầy đủ nhưng chưa có bằng chứng vượt quyền | Hoàn thiện policy, owner và kế hoạch xác minh |

Đánh giá dựa trên khả năng thực thi, phạm vi dữ liệu, quyền có thể đạt được và tác động nghiệp vụ. Nếu chưa có log hoặc test coverage, ghi nhận độ không chắc chắn thay vì mặc định không có ảnh hưởng.

## 11. Duy trì kiểm soát trong vòng đời phát triển

- Mỗi API, resolver, RPC method và job mới phải khai báo permission mong đợi.
- Review thay đổi quyền cùng review code và API contract.
- Duy trì ma trận role-permission có owner và quy trình phê duyệt.
- Tự động phát hiện route hoặc operation chưa có policy.
- Kiểm thử âm tính trong CI cho chức năng nhạy cảm.
- Theo dõi thay đổi role, permission, scope và quyền đặc quyền.
- Rà soát quyền định kỳ và thu hồi quyền không còn cần thiết.
- Có quy trình cấp quyền tạm thời, thời hạn hết hiệu lực và audit.
- Kiểm tra cache phân quyền và thời gian đồng bộ khi quyền thay đổi.
- Đưa endpoint cũ vào kế hoạch deprecation và xác minh đã ngừng hoạt động.

## 12. Những sai lầm cần tránh

**Chỉ ẩn nút trên giao diện.** Người dùng có thể gửi request trực tiếp. Quyền phải được kiểm tra ở server.

**Chỉ xác thực mà không phân quyền.** Token hợp lệ chứng minh danh tính, không chứng minh người gọi được phép thực hiện mọi chức năng.

**Chỉ kiểm tra role ở một lớp.** Gateway, controller, resolver, worker và service nội bộ có thể có đường gọi khác nhau. Cần bảo vệ ở điểm thực thi có thẩm quyền và xác minh mọi entry point.

**Nhầm BFLA với BOLA.** Một người có thể có quyền gọi chức năng nhưng không có quyền trên đối tượng cụ thể. Kiểm tra cả hai lớp.

**Tin rằng route có chữ `admin` tự được bảo vệ.** Tên đường dẫn không phải cơ chế phân quyền. Endpoint bất kỳ có thể thực hiện hành động đặc quyền.

**Bỏ qua tác vụ nền.** Worker có thể thực hiện thao tác với quyền rộng sau khi nhận message do người dùng kích hoạt. Cần xác minh actor, scope, approval và tính toàn vẹn của yêu cầu.

**Cho phép khi policy service lỗi.** Hệ thống không nên tự mở quyền khi không thể đánh giá policy. Cần từ chối an toàn và phát cảnh báo vận hành.

## 13. Checklist review function-level access

- [ ] Inventory endpoint, method, route, resolver, RPC và job đã được lập.
- [ ] Mỗi chức năng có owner, mục đích, mức nhạy cảm và permission cụ thể.
- [ ] Ma trận role-permission và điều kiện scope đã được phê duyệt.
- [ ] Backend thực thi kiểm tra quyền; UI chỉ hỗ trợ trải nghiệm.
- [ ] Mọi API version, alias, method và đường gọi thay thế được kiểm tra.
- [ ] GraphQL resolver, RPC method, webhook và worker có policy tương ứng.
- [ ] Quyền chức năng được tách khỏi quyền trên object và property.
- [ ] Mặc định từ chối khi thiếu policy hoặc policy service lỗi.
- [ ] Quyền tối thiểu, hạn mức, MFA và phê duyệt kép áp dụng cho chức năng rủi ro cao.
- [ ] Kiểm thử âm tính xác nhận không có side effect hoặc rò rỉ dữ liệu.
- [ ] Audit log có actor, action, target, outcome và correlation ID.
- [ ] Thu hồi quyền, cache và API cũ được kiểm tra.
- [ ] Phát hiện có bằng chứng, owner, hạn xử lý và kết quả retest.

## 14. Tự kiểm tra

1. BFLA khác BOLA ở điểm nào? Một request có thể mắc cả hai lỗi không?
2. Vì sao ẩn nút quản trị trên giao diện không ngăn được truy cập trái phép?
3. Những nguồn nào cần được đối chiếu để lập inventory chức năng đầy đủ?
4. Một finance operator có permission `payment.refund` nhưng vượt hạn mức thì hệ thống cần xử lý ra sao?
5. Vì sao GraphQL cần kiểm tra quyền ở resolver hoặc mutation thay vì chỉ ở endpoint `/graphql`?
6. Khi một API tạo job hoàn tiền bất đồng bộ, worker cần xác minh những thông tin nào trước khi thực thi?
7. Những bằng chứng nào chứng minh kiểm thử âm tính đã thực sự ngăn side effect?

## Kết luận

Function-level access bảo đảm mỗi danh tính chỉ gọi được những chức năng phù hợp với nhiệm vụ và điều kiện nghiệp vụ. Để ngăn BFLA, cần kiểm kê mọi entry point, định nghĩa permission rõ ràng, thực thi policy phía server, kiểm tra scope và đối tượng, bảo vệ cả tác vụ bất đồng bộ, đồng thời kiểm thử các đường gọi thay thế. Ma trận quyền, audit log và kiểm thử hồi quy giúp kiểm soát tiếp tục đúng khi API và vai trò thay đổi.
