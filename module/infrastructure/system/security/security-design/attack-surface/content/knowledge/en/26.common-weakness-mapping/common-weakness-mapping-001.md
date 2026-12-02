# Broken access control: nhận diện và ngăn truy cập vượt quyền

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích broken access control và phân biệt kiểm soát truy cập với xác thực danh tính.
- Nhận diện lỗi truy cập ở cấp đối tượng, chức năng, thuộc tính, tenant và quy trình nghiệp vụ.
- Phân tích các tình huống IDOR/BOLA, leo thang quyền ngang và dọc, truy cập tài nguyên ngoài phạm vi.
- Thiết kế chính sách authorization theo nguyên tắc từ chối mặc định, quyền tối thiểu và kiểm tra ở phía máy chủ.
- Kiểm chứng quyền truy cập cho API, giao diện, tác vụ nền, tệp và dịch vụ liên kết.
- Theo dõi, điều tra và khắc phục sự cố truy cập vượt quyền bằng bằng chứng rõ ràng.

## 2. Broken access control là gì?

**Broken access control (kiểm soát truy cập bị lỗi)** xảy ra khi ứng dụng không thực thi đúng quy tắc xác định ai được phép thực hiện hành động nào trên tài nguyên nào trong một ngữ cảnh cụ thể. Người dùng có thể xem dữ liệu của người khác, sửa tài nguyên ngoài quyền sở hữu, gọi chức năng quản trị, truy cập tenant khác hoặc bỏ qua một bước kiểm tra nghiệp vụ.

Kiểm soát truy cập là một phần cốt lõi của bề mặt tấn công. Mỗi API, trang quản trị, chức năng xuất dữ liệu, endpoint tải tệp, tác vụ nền và thao tác thay đổi trạng thái đều là nơi cần xác định quyền. Nếu một đường dẫn có thể được gọi trực tiếp mà không kiểm tra quyền ở phía máy chủ, việc ẩn nút trên giao diện không bảo vệ được tài nguyên.

Một quyết định authorization đúng cần xem xét ít nhất:

- **Chủ thể (subject):** người dùng, service account, workload identity hoặc tiến trình đang yêu cầu.
- **Hành động (action):** đọc, tạo, sửa, xóa, phê duyệt, xuất, chia sẻ hoặc quản trị.
- **Tài nguyên (resource):** bản ghi, tệp, báo cáo, tenant, API, chức năng hoặc cấu hình.
- **Ngữ cảnh (context):** tenant, trạng thái nghiệp vụ, thiết bị, thời gian, nguồn yêu cầu và các điều kiện khác.
- **Chính sách (policy):** quy tắc xác định yêu cầu được phép hay bị từ chối.

Một phiên đăng nhập hợp lệ chỉ chứng minh danh tính đã được xác thực. Nó không tự động cấp quyền tới mọi tài nguyên hoặc chức năng.

### 2.1. Phân biệt authentication và authorization

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Người hoặc workload này là ai? | Xác minh mật khẩu, passkey, chứng thư hoặc token |
| Authorization | Danh tính này được phép làm gì trên tài nguyên nào? | Người dùng chỉ được xem hồ sơ thuộc tenant và phạm vi được giao |
| Accounting / audit | Ai đã thực hiện hành động nào và khi nào? | Ghi nhận người sửa hồ sơ, thời gian và kết quả |

Lỗi xác thực và lỗi phân quyền có thể xuất hiện cùng nhau, nhưng cách kiểm tra khác nhau. Một ứng dụng có thể xác thực rất tốt, yêu cầu MFA cho mọi người dùng, nhưng vẫn để bất kỳ người dùng đã đăng nhập nào đọc hồ sơ bằng cách thay đổi ID trong URL. Đây là lỗi authorization.

### 2.2. Quyền ngang và quyền dọc

- **Horizontal privilege escalation:** người dùng truy cập tài nguyên của người dùng khác có cùng mức quyền, ví dụ xem đơn hàng hoặc hồ sơ không thuộc quyền của mình.
- **Vertical privilege escalation:** người dùng có mức quyền thấp thực hiện chức năng dành cho vai trò cao hơn, ví dụ gọi API quản trị hoặc thay đổi cấu hình bảo mật.
- **Cross-tenant access:** người dùng hoặc workload truy cập dữ liệu, tài nguyên hay thao tác thuộc tenant khác.
- **Unauthorized property access:** người dùng đọc hoặc thay đổi trường dữ liệu không thuộc phạm vi quyền, kể cả khi được phép truy cập bản ghi tổng thể.

Các dạng này thường được gọi chung là lỗi kiểm soát truy cập. Một yêu cầu có thể vượt nhiều ranh giới cùng lúc, chẳng hạn người dùng thường sửa trường **role** của một tài khoản thuộc tenant khác.

## 3. Những dạng broken access control thường gặp

### 3.1. Truy cập trực tiếp đối tượng không được phép

IDOR (Insecure Direct Object Reference) và BOLA (Broken Object Level Authorization) xảy ra khi ứng dụng dựa vào mã định danh đối tượng mà không xác minh người gọi có quyền trên đối tượng đó.

Ví dụ, một API nhận yêu cầu xem hóa đơn theo mã hóa đơn. Người dùng đã đăng nhập có thể thay mã hóa đơn trong yêu cầu và nhận dữ liệu của người khác nếu máy chủ chỉ kiểm tra phiên đăng nhập. Mã định danh tuần tự, UUID khó đoán hay đường dẫn được che giấu đều không thay thế kiểm tra quyền.

Cần xác minh quyền ở mọi thao tác đọc, cập nhật, xóa, tải xuống, chia sẻ và xuất đối tượng. Kiểm tra quyền lúc mở trang nhưng bỏ qua ở API cập nhật vẫn tạo ra lỗ hổng.

### 3.2. Truy cập chức năng không đúng vai trò

Broken Function Level Authorization xảy ra khi ứng dụng không kiểm tra quyền của người gọi đối với chức năng. Người dùng có thể gọi endpoint quản trị trực tiếp dù giao diện không hiển thị nút tương ứng.

Các ví dụ thường gặp:

- Người dùng thường gọi endpoint quản lý tài khoản hoặc cấu hình.
- Nhân viên hỗ trợ truy cập chức năng phê duyệt dành cho quản lý.
- Tài khoản chỉ có quyền đọc vẫn gọi được API xóa hoặc thay đổi trạng thái.
- API nội bộ được mở cho client bên ngoài mà thiếu kiểm tra vai trò.

Kiểm soát cần được áp dụng ở từng hành động và endpoint. Kiểm tra vai trò chung ở đầu phiên không đủ nếu các chức năng có phạm vi quyền khác nhau.

### 3.3. Truy cập hoặc sửa thuộc tính ngoài quyền

Broken Object Property Level Authorization xảy ra khi người dùng có quyền với một đối tượng nhưng được phép đọc hoặc sửa các trường vượt phạm vi. Ví dụ:

- API trả về trường nội bộ như ghi chú quản trị, thông tin định danh hoặc dữ liệu nhạy cảm không cần thiết.
- API cập nhật chấp nhận trường **isAdmin**, **ownerId**, **tenantId**, **approvalStatus** hoặc **creditLimit** từ payload người dùng.
- Một chức năng chỉnh sửa hồ sơ cho phép thay đổi các trường chỉ dành cho quản trị viên.

Đây là rủi ro phổ biến trong các API nhận JSON rộng hoặc tự động ánh xạ payload vào model. Cần định nghĩa rõ trường nào được đọc và trường nào được ghi cho từng vai trò, hành động và trạng thái.

### 3.4. Bỏ qua thứ tự quy trình nghiệp vụ

Một số quyền chỉ hợp lệ khi quy trình đạt tới trạng thái cụ thể. Nếu ứng dụng kiểm tra quyền theo vai trò nhưng không kiểm tra trạng thái nghiệp vụ, người dùng có thể:

- Gửi đơn hàng trực tiếp sang trạng thái đã thanh toán.
- Phê duyệt yêu cầu mà họ không được phân công.
- Hoàn tất quy trình trước bước kiểm tra hoặc xác nhận bắt buộc.
- Sửa hồ sơ sau khi đã khóa hoặc đóng.
- Gọi lại thao tác đã hoàn tất để tạo tác động lặp.

Authorization vì thế cần xét cả quyền của chủ thể và điều kiện trạng thái. Một người có vai trò quản lý không nhất thiết được phê duyệt mọi yêu cầu ở mọi bước.

### 3.5. Bỏ qua kiểm soát ở các kênh phụ

Lỗi có thể chỉ xuất hiện trong một đường truy cập ít được kiểm tra:

- API phiên bản cũ hoặc endpoint không còn được giao diện sử dụng.
- GraphQL resolver, WebSocket message hoặc RPC method.
- Tác vụ nền, hàng đợi và worker xử lý yêu cầu thay mặt người dùng.
- Chức năng export, download, preview hoặc tạo link chia sẻ.
- Giao diện hỗ trợ, công cụ nội bộ và API dành cho nhà cung cấp.
- Tệp tĩnh, object storage hoặc CDN có quyền truy cập không phù hợp.

Danh mục chức năng phải bao gồm cả những đường không xuất hiện trong điều hướng giao diện.

## 4. Ranh giới và điều kiện cần kiểm tra

### 4.1. Ranh giới người dùng và tenant

Trong hệ thống nhiều tenant, mọi thao tác cần xác định tenant có thẩm quyền. Không nên tin vào **tenantId** do client tự gửi nếu máy chủ chưa xác minh người dùng thuộc tenant đó và được phép thực hiện hành động.

Các câu hỏi cần kiểm tra:

- Tenant được xác định từ danh tính đã xác thực hay từ dữ liệu client?
- Người dùng có thể đổi tenant trong URL, header, query hoặc payload không?
- Quyền sở hữu đối tượng được xác minh trong cùng tenant không?
- Có chức năng hỗ trợ hoặc quản trị xuyên tenant không, và quyền đó được cấp theo cơ chế nào?
- Cache, export, tìm kiếm và báo cáo có tách khóa theo tenant không?
- Tác vụ nền có giữ đúng tenant context từ lúc tạo yêu cầu tới lúc xử lý không?

### 4.2. Ranh giới vai trò và quyền

RBAC (Role-Based Access Control) gán quyền thông qua vai trò. ABAC (Attribute-Based Access Control) đánh giá thuộc tính của chủ thể, tài nguyên và ngữ cảnh. Hệ thống thực tế có thể kết hợp hai mô hình.

| Mô hình | Thành phần chính | Phù hợp khi |
|---|---|---|
| RBAC | User/group → role → permission | Vai trò tương đối ổn định, chức năng rõ |
| ABAC | Subject, resource, action và context attributes | Quyền phụ thuộc tenant, sở hữu, trạng thái hoặc điều kiện |
| Relationship-based | Quan hệ giữa chủ thể và tài nguyên | Chia sẻ, nhóm, tổ chức và quan hệ cộng tác phức tạp |

Dù dùng mô hình nào, phải kiểm soát quyền hiệu lực. Một người có thể nhận quyền qua nhiều nhóm hoặc quan hệ; chỉ xem role trực tiếp có thể bỏ sót quyền kế thừa.

### 4.3. Ranh giới dịch vụ và danh tính máy

Không phải mọi yêu cầu đều đến từ người dùng. Microservice, worker, webhook receiver và tác vụ định kỳ cũng cần danh tính và quyền riêng.

- Dùng service identity riêng cho từng dịch vụ hoặc chức năng.
- Giới hạn API mà service được gọi và tài nguyên mà service được phép truy cập.
- Truyền ngữ cảnh người dùng một cách xác thực khi dịch vụ thực hiện hành động thay mặt người dùng.
- Phân biệt quyền của dịch vụ với quyền của người dùng cuối.
- Không coi một yêu cầu đến từ mạng nội bộ là mặc nhiên đáng tin.
- Rà soát quyền của worker, job scheduler, webhook và tài khoản tích hợp.

Một dịch vụ có quyền đọc dữ liệu rộng không nên tự động dùng quyền đó cho mọi yêu cầu của người dùng. Nếu hành động được thực hiện thay mặt người dùng, cần giữ và kiểm tra ngữ cảnh authorization phù hợp.

### 4.4. Ranh giới tệp và dữ liệu được sinh ra

Tệp, báo cáo, bản sao và link chia sẻ thường có đường truy cập khác API chính. Kiểm tra:

- Quyền xem trước, tải xuống, xuất và chia sẻ.
- Cách xác định chủ sở hữu và tenant của tệp.
- Link ký có thời hạn, phạm vi và khả năng thu hồi.
- Bucket/object policy và quyền kế thừa.
- Tệp tạm, bản export và cache sau khi quyền bị thu hồi.
- Quyền truy cập qua CDN, email hoặc hệ thống lưu trữ bên thứ ba.

Nếu một link tải xuống có thể được dùng lâu dài hoặc không gắn với người nhận, việc xóa quyền trong ứng dụng có thể không thu hồi được quyền ở nơi lưu trữ.

## 5. Thiết kế authorization an toàn

### 5.1. Từ chối mặc định và cấp quyền tối thiểu

Mỗi yêu cầu nên bị từ chối cho tới khi có quy tắc rõ ràng cho phép. Khi thêm endpoint hoặc hành động mới, trạng thái mặc định phải là không có quyền. Không dùng logic kiểu “nếu không bị cấm thì cho phép”.

Cấp quyền tối thiểu theo:

- Tài nguyên cụ thể hoặc tập tài nguyên cần thiết.
- Hành động cụ thể như read, update, approve hoặc delete.
- Phạm vi tenant và quyền sở hữu.
- Trạng thái nghiệp vụ.
- Thời gian hoặc ngữ cảnh khi cần.
- Vai trò và trách nhiệm của người thực hiện.

Tránh dùng role tổng quát như admin cho tác vụ thông thường. Nếu có quyền khẩn cấp, cần giới hạn người được cấp, thời hạn, phê duyệt và audit.

### 5.2. Kiểm tra quyền ở phía máy chủ cho từng yêu cầu

Máy chủ phải xác minh quyền mỗi khi thực hiện thao tác nhạy cảm. Giao diện chỉ giúp trải nghiệm người dùng; nó không phải ranh giới bảo mật.

Ví dụ mã giả cho thao tác xem hồ sơ:

~~~python
def get_invoice(current_user, invoice_id):
    invoice = invoice_repository.find(invoice_id)

    if invoice is None:
        raise NotFound()

    if not authorization.can(
        subject=current_user,
        action="invoice:read",
        resource=invoice,
        context={"tenant_id": current_user.tenant_id},
    ):
        raise NotFound()

    return invoice_view_for(current_user, invoice)
~~~

Trong ví dụ, quyền được kiểm tra trên đối tượng đã tải từ kho dữ liệu. Việc trả về NotFound thay vì Forbidden có thể giúp tránh tiết lộ sự tồn tại của đối tượng, tùy chính sách sản phẩm. Cần bảo đảm mọi đường truy cập khác tới hóa đơn đều dùng cùng quy tắc.

### 5.3. Kiểm tra quyền trước khi thay đổi dữ liệu

Thao tác cập nhật cần xác minh đối tượng, hành động, trường được phép và trạng thái nghiệp vụ. Không ánh xạ trực tiếp toàn bộ payload client vào đối tượng dữ liệu.

~~~python
def update_profile(current_user, profile_id, request_data):
    profile = profile_repository.find(profile_id)

    if profile is None:
        raise NotFound()

    if not authorization.can(
        subject=current_user,
        action="profile:update",
        resource=profile,
    ):
        raise NotFound()

    allowed_fields = {"display_name", "phone_number"}
    changes = validate_fields(request_data, allowed_fields)

    profile.apply(changes)
    profile_repository.save(profile)
    return profile_view_for(current_user, profile)
~~~

Ví dụ chỉ cho phép cập nhật hai trường đã định nghĩa. Các trường như role, owner_id, tenant_id và approval_status cần quy trình riêng với quyền và audit phù hợp. Trong triển khai thật, cần xử lý đồng thời, kiểm tra phiên bản dữ liệu và xác minh quyền tại thời điểm ghi.

### 5.4. Ràng buộc truy vấn theo quyền

Có thể giới hạn tập dữ liệu ngay trong truy vấn để giảm nguy cơ quên kiểm tra đối tượng sau khi tải. Ví dụ, truy vấn chỉ tìm hóa đơn trong tenant và phạm vi sở hữu được phép.

~~~sql
SELECT invoice_id, amount, status, created_at
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND owner_id = :authorized_owner_id;
~~~

Các giá trị authorized_tenant_id và authorized_owner_id phải được suy ra từ ngữ cảnh đã xác minh ở phía máy chủ. Không lấy chúng trực tiếp từ tham số client rồi coi là đáng tin. Với quyền chia sẻ hoặc vai trò hỗ trợ, truy vấn cần phản ánh chính xác chính sách tương ứng.

### 5.5. Kiểm soát trường dữ liệu và phản hồi API

- Dùng schema đầu vào rõ ràng và allowlist trường được phép ghi.
- Dùng response model riêng cho từng vai trò và mục đích.
- Loại bỏ trường nội bộ, secret, dữ liệu cá nhân không cần thiết và metadata quản trị.
- Kiểm tra quyền theo từng thuộc tính khi có trường nhạy cảm.
- Tránh mass assignment và binding tự động vào toàn bộ entity.
- Áp dụng kiểm soát tương tự cho GraphQL selection, nested object và resolver.
- Không dựa vào việc client bỏ qua trường hoặc ẩn chức năng.

### 5.6. Giữ ngữ cảnh authorization trong tác vụ nền

Khi một yêu cầu tạo job hoặc event, cần xác định job chạy với tư cách ai và được phép làm gì.

- Ghi lại requester, tenant, resource scope, action và correlation ID đã xác minh.
- Phân biệt job thực hiện thay mặt người dùng với job hệ thống.
- Kiểm tra lại quyền khi job chạy nếu quyền có thể thay đổi trong thời gian chờ.
- Giới hạn service identity của worker theo đúng loại job.
- Không chấp nhận tenant hoặc owner từ message mà không xác minh nguồn và tính toàn vẹn.
- Kiểm tra quyền khi worker đọc tệp, gửi thông báo, export hoặc thay đổi trạng thái.

## 6. Kiểm soát theo vòng đời và trạng thái nghiệp vụ

Authorization không phải quyết định cố định ở thời điểm đăng nhập. Quyền có thể thay đổi khi người dùng chuyển nhóm, tài nguyên đổi chủ, tenant bị khóa hoặc quy trình đạt trạng thái mới.

### 6.1. Quyền sở hữu và chia sẻ

Cần xác định rõ:

- Ai là chủ sở hữu tài nguyên?
- Người khác được truy cập theo quan hệ nào: được chia sẻ, là thành viên nhóm, là người được phân công hay là quản trị viên?
- Quyền chia sẻ có thể chuyển tiếp cho người khác không?
- Chủ sở hữu có thể thu hồi chia sẻ không?
- Khi người dùng rời nhóm hoặc tenant, quyền cũ được thu hồi như thế nào?
- Tệp và bản sao được tạo từ tài nguyên có kế thừa quyền hay không?

Không nên suy ra quyền sở hữu chỉ từ ID người dùng gửi trong request. Quan hệ sở hữu phải được kiểm tra từ dữ liệu có thẩm quyền ở phía máy chủ.

### 6.2. Trạng thái và quy trình phê duyệt

Một quy trình có thể có các trạng thái như Draft, Submitted, Approved, Rejected và Closed. Quyền thay đổi trạng thái cần gắn với người được phân công, vai trò và trạng thái hiện tại.

Ví dụ:

| Trạng thái hiện tại | Hành động | Điều kiện |
|---|---|---|
| Draft | Submit | Chủ sở hữu bản nháp |
| Submitted | Approve | Người phê duyệt được phân công và không phải người tạo nếu có quy tắc tách nhiệm vụ |
| Submitted | Reject | Người phê duyệt được phân công |
| Approved | Edit | Chỉ vai trò được phép mở lại theo quy trình |
| Closed | Reopen | Quyền đặc biệt và lý do được ghi audit |

Kiểm tra trạng thái phải diễn ra ở phía máy chủ trong cùng giao dịch hoặc thao tác nguyên tử với việc cập nhật. Nếu chỉ kiểm tra trước rồi ghi sau, trạng thái có thể thay đổi giữa hai bước và tạo race condition.

### 6.3. Thu hồi quyền và cache

- Thu hồi phiên, token và quyền khi vai trò hoặc quan hệ chia sẻ thay đổi.
- Xác định thời gian hiệu lực tối đa của cache quyền.
- Tránh cache kết quả authorization mà không gắn tenant, principal, resource và phiên bản policy.
- Xóa hoặc làm mất hiệu lực link tải xuống khi quyền bị thu hồi.
- Kiểm tra cache ở API gateway, CDN, browser và service-to-service.
- Đảm bảo quyền mới không được áp dụng trước khi chính sách và dữ liệu liên quan đồng bộ.

Cache có thể khiến quyền đã thu hồi vẫn còn hiệu lực trong một khoảng thời gian. Với thao tác nhạy cảm, cần chiến lược invalidation rõ và thời gian tồn tại phù hợp với mức rủi ro.

## 7. Kiểm thử broken access control

Kiểm thử phải xác minh cả trường hợp được phép và bị từ chối. Một bộ test chỉ chứng minh người dùng hợp lệ truy cập được tài nguyên sẽ bỏ sót lỗi phân quyền.

### 7.1. Ma trận kiểm thử chủ thể – hành động – tài nguyên

Xây dựng ma trận gồm nhiều danh tính và loại tài nguyên:

| Chủ thể | Tài nguyên của mình | Tài nguyên cùng tenant | Tài nguyên tenant khác | Chức năng quản trị |
|---|---|---|---|---|
| Người dùng thường | Theo quyền | Theo chia sẻ/phân công | Từ chối | Từ chối |
| Quản lý nhóm | Theo phạm vi quản lý | Theo nhóm được giao | Từ chối | Chỉ chức năng được cấp |
| Quản trị tenant | Theo chính sách tenant | Theo chính sách tenant | Từ chối mặc định | Trong tenant được quản lý |
| Quản trị hệ thống | Theo quyền đặc biệt | Theo quyền đặc biệt | Theo phê duyệt và phạm vi | Theo chính sách quản trị |

Ma trận thực tế cần điều chỉnh theo nghiệp vụ. Tránh mặc định rằng quản trị tenant có quyền xem dữ liệu của mọi tenant hoặc quản trị hệ thống luôn được phép bỏ qua mọi kiểm soát.

### 7.2. Các nhóm test cần thực hiện

- **Object-level:** đổi ID, owner, tenant hoặc parent ID; kiểm tra đọc, sửa, xóa và tải xuống.
- **Function-level:** gọi trực tiếp endpoint của vai trò cao hơn; thử các HTTP method và API version khác nhau.
- **Property-level:** thêm trường ngoài allowlist, sửa role, owner, trạng thái, số tiền hoặc thuộc tính nhạy cảm.
- **Workflow-level:** gọi hành động sai thứ tự, lặp hành động, bỏ qua bước phê duyệt hoặc sửa sau khi đóng.
- **Tenant-level:** thay tenant context trong URL, header, token, payload, cache key và job message.
- **File-level:** thử link chia sẻ, object key, signed URL, preview và export sau khi thu hồi quyền.
- **Async-level:** kiểm tra worker và scheduler giữ đúng danh tính, tenant, scope và trạng thái quyền.
- **API-level:** kiểm tra REST, GraphQL, WebSocket, RPC và endpoint cũ.

### 7.3. Kiểm thử âm và kiểm thử hồi quy

Với mỗi quy tắc authorization, tạo ít nhất một trường hợp được phép và các trường hợp không được phép. Khi phát hiện lỗi, giữ lại test hồi quy để bảo đảm sửa đổi không bị mất trong lần thay đổi tiếp theo.

Ví dụ bảng kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Người dùng A đọc hóa đơn của A | Cho phép nếu quyền và trạng thái hợp lệ |
| Người dùng A đổi ID sang hóa đơn của B | Từ chối |
| Người dùng thường gọi API xóa tài khoản | Từ chối |
| Người dùng sửa trường role trong payload | Từ chối hoặc bỏ qua theo chính sách rõ ràng |
| Người dùng tenant A truy cập tài nguyên tenant B | Từ chối |
| Người phê duyệt tự duyệt yêu cầu của mình khi quy tắc cấm | Từ chối |
| Worker xử lý job sau khi quyền requester bị thu hồi | Xử lý theo chính sách đã định nghĩa, có kiểm tra lại khi cần |

### 7.4. Kiểm thử tự động và review thiết kế

- Thêm authorization test vào unit test, integration test và API contract test.
- Dùng fixture với nhiều tenant, người sở hữu, vai trò và trạng thái nghiệp vụ.
- Review route, controller, resolver, service và repository để tìm đường bỏ qua policy.
- Dùng static analysis hoặc rule lint để phát hiện endpoint thiếu cơ chế kiểm tra quyền theo pattern của dự án.
- Kiểm tra log khi test bị từ chối để xác nhận hệ thống ghi nhận đúng mà không tiết lộ dữ liệu.
- Chạy kiểm thử trên môi trường được phê duyệt với dữ liệu thử nghiệm, tránh truy cập dữ liệu thật ngoài phạm vi.

## 8. Giám sát và phát hiện truy cập vượt quyền

Log authorization cần đủ thông tin để tái dựng quyết định nhưng không ghi lại bí mật hoặc dữ liệu nhạy cảm không cần thiết.

Các trường hữu ích gồm:

- Principal ID hoặc workload identity.
- Tenant và nhóm quyền tại thời điểm yêu cầu.
- Action, resource type và mã tham chiếu tài nguyên.
- Kết quả cho phép hoặc từ chối và policy/rule liên quan.
- Nguồn yêu cầu, thiết bị, API route và correlation ID.
- Thời gian, phiên bản policy và trạng thái nghiệp vụ.
- Mã lỗi hoặc lý do từ chối đã được chuẩn hóa.

Các dấu hiệu cần theo dõi:

- Một danh tính liên tục yêu cầu tài nguyên ngoài phạm vi sở hữu.
- Người dùng gọi endpoint quản trị mà vai trò không thường sử dụng.
- Nhiều lần thử ID hoặc tenant khác nhau trong thời gian ngắn.
- Một principal thay đổi trường quyền, chủ sở hữu hoặc trạng thái bất thường.
- Tải xuống hoặc export tăng đột biến.
- Job chạy bằng danh tính không đúng với requester hoặc tenant.
- Quyền bị thu hồi nhưng vẫn có yêu cầu thành công từ cache hoặc link cũ.
- Một thay đổi policy mở rộng quyền cho nhiều nhóm hoặc tài nguyên cùng lúc.

Cảnh báo cần kết hợp mức nhạy cảm của tài nguyên, tần suất, phạm vi và bối cảnh. Một lỗi 403 đơn lẻ có thể là thao tác nhầm; chuỗi truy cập nhiều tenant và export dữ liệu lớn cần được điều tra ưu tiên.

## 9. Ứng phó và khắc phục sự cố

Khi phát hiện truy cập vượt quyền:

1. Xác định principal, tài nguyên, tenant, hành động và khoảng thời gian bị ảnh hưởng.
2. Thu hồi phiên, token, link chia sẻ hoặc quyền có thể đang bị lạm dụng.
3. Tắt hoặc giới hạn endpoint, chức năng hay job có lỗi theo quy trình ứng phó.
4. Bảo toàn audit log, request metadata, policy version và bằng chứng ở storage/API gateway.
5. Xác định dữ liệu đã được xem, sửa, tải xuống, chia sẻ hoặc xóa.
6. Kiểm tra các tài nguyên và tenant có cùng lỗi hoặc cùng policy.
7. Sửa quy tắc ở nguồn thực thi authorization, bổ sung test hồi quy và kiểm tra quyền hiệu lực.
8. Khôi phục dịch vụ sau khi xác minh các trường hợp được phép và bị từ chối.
9. Thông báo cho chủ sở hữu dữ liệu và các bên liên quan theo quy trình sự cố của tổ chức.
10. Cập nhật danh mục endpoint, threat model và quy trình review.

Không chỉ sửa một URL hoặc ẩn nút giao diện. Cần tìm nguyên nhân gốc trong policy, quyền kế thừa, truy vấn dữ liệu, cache, worker hoặc đường API phụ.

## 10. Ví dụ thực tế: API quản lý đơn hàng nhiều tenant

Một nền tảng bán hàng phục vụ nhiều cửa hàng. API nhận mã đơn hàng và trả về thông tin chi tiết. Người dùng đã đăng nhập có thể truy cập đơn hàng của cửa hàng khác bằng cách thay mã đơn trong request. API kiểm tra token hợp lệ nhưng không xác minh tenant và quan hệ sở hữu của đơn hàng.

Phân tích cho thấy:

- Authentication hoạt động đúng: token thuộc một người dùng hợp lệ.
- Authorization thiếu kiểm tra object-level: API không xác minh đơn hàng thuộc cửa hàng mà người dùng được phép truy cập.
- API export và endpoint cập nhật cũng dùng chung cách truy vấn nên có nguy cơ tương tự.
- Cache phản hồi chỉ dùng mã đơn làm khóa, không bao gồm tenant và principal.

Thiết kế được điều chỉnh:

1. Xác định tenant từ danh tính đã xác thực và kiểm tra membership ở phía máy chủ.
2. Truy vấn đơn hàng trong phạm vi tenant và quyền sở hữu được phép.
3. Áp dụng policy cho đọc, cập nhật, hủy, export và tải hóa đơn.
4. Dùng response schema chỉ trả về trường người dùng được phép xem.
5. Tách cache key theo tenant và phạm vi quyền; vô hiệu hóa cache khi quyền hoặc quan hệ sở hữu thay đổi.
6. Bổ sung test với người dùng của hai cửa hàng, gồm trường hợp đổi mã đơn và gọi endpoint phụ.
7. Ghi audit cho yêu cầu bị từ chối và cảnh báo khi một principal thử truy cập nhiều tài nguyên ngoài phạm vi.

Sau khi sửa, kiểm thử xác nhận người dùng truy cập được đơn hàng thuộc phạm vi của mình, bị từ chối khi yêu cầu đơn hàng của cửa hàng khác và không thể sửa trường quản trị trong payload. Các endpoint export và download cũng phải tuân theo cùng quy tắc.

## 11. Checklist rà soát broken access control

- [ ] Mỗi endpoint, chức năng và tác vụ có quy tắc authorization rõ ràng.
- [ ] Authentication và authorization được kiểm tra như hai quyết định riêng.
- [ ] Quyền được kiểm tra ở phía máy chủ cho từng yêu cầu nhạy cảm.
- [ ] Mọi thao tác đối tượng xác minh chủ sở hữu, tenant hoặc quan hệ chia sẻ.
- [ ] Chức năng quản trị và thao tác đặc quyền có kiểm tra quyền riêng.
- [ ] Payload và response dùng allowlist trường theo vai trò và hành động.
- [ ] Tenant context được suy ra hoặc xác minh từ danh tính đáng tin.
- [ ] Worker, webhook và service-to-service giữ đúng principal, tenant và scope.
- [ ] Quy trình nghiệp vụ kiểm tra trạng thái và người được phân công.
- [ ] Cache, signed URL, CDN và link chia sẻ có thời hạn và cơ chế thu hồi.
- [ ] Quyền kế thừa, nhóm, role và policy được tính trong quyền hiệu lực.
- [ ] Có test âm cho object, function, property, tenant, file và workflow.
- [ ] Log quyết định authorization có đủ ngữ cảnh nhưng không lộ dữ liệu nhạy cảm.
- [ ] Có cảnh báo cho truy cập bất thường và quy trình ứng phó.
- [ ] Test hồi quy được duy trì sau khi sửa lỗi.

## 12. Bài tập tự kiểm tra

**Bài tập 1 — IDOR trong API**

Một API trả về hồ sơ theo profileId. Người dùng A có thể đăng nhập và xem hồ sơ của mình. Hãy mô tả các kiểm tra cần thực hiện để xác minh API không cho phép A đọc hoặc sửa hồ sơ của B.

**Gợi ý:** kiểm tra quyền trên từng đối tượng ở phía máy chủ, quan hệ sở hữu hoặc chia sẻ, mọi HTTP method, endpoint export và tải tệp. Mã ID khó đoán không thay thế authorization.

**Bài tập 2 — Quyền theo thuộc tính**

Một endpoint cập nhật tài khoản nhận các trường displayName, email, role, tenantId và isActive. Hãy phân loại trường nào người dùng thường có thể sửa và đề xuất cách bảo vệ các trường còn lại.

**Gợi ý:** xác định allowlist đầu vào, tách chức năng quản trị, kiểm tra quyền theo trường, ghi audit và kiểm tra tenant ở phía máy chủ.

**Bài tập 3 — Quy trình phê duyệt**

Một nhân viên tạo yêu cầu hoàn tiền và hệ thống cho phép người có vai trò quản lý phê duyệt. Hãy xác định các điều kiện authorization cần kiểm tra để ngăn người tạo tự phê duyệt, người quản lý ngoài phạm vi duyệt yêu cầu hoặc yêu cầu đã đóng bị thay đổi.

**Gợi ý:** kiểm tra người được phân công, quan hệ với người tạo, tenant, trạng thái hiện tại, quyền hành động và cập nhật nguyên tử.

## 13. Kết luận

Broken access control xảy ra khi hệ thống không giới hạn đúng chủ thể, hành động, tài nguyên và ngữ cảnh. Để giảm rủi ro, cần kiểm tra quyền ở phía máy chủ cho từng thao tác, xác minh quyền trên đối tượng và thuộc tính, bảo vệ ranh giới tenant, giữ ngữ cảnh trong tác vụ nền và kiểm tra trạng thái nghiệp vụ. Ma trận quyền, kiểm thử âm, audit và giám sát giúp phát hiện các đường truy cập vượt quyền trước khi chúng dẫn tới lộ dữ liệu hoặc thay đổi trái phép.
