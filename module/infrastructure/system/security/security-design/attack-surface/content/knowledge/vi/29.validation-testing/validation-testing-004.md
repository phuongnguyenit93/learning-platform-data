# Kiểm thử bảo mật có xác thực

> Chương: Validation và testing  
> Đề bài: Authenticated testing

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và phạm vi của authenticated testing trong đánh giá bảo mật ứng dụng, API và dịch vụ.
- Phân biệt authentication, authorization, session management và access control.
- Chuẩn bị tài khoản, role, token và dữ liệu thử nghiệm theo ma trận quyền.
- Kiểm tra quyền truy cập theo object, function, tenant và workflow.
- Phát hiện các lỗi phổ biến như BOLA/IDOR, privilege escalation, session weakness và authorization bypass.
- Kiểm thử API và giao diện trong trạng thái đã đăng nhập mà không làm thay đổi dữ liệu ngoài phạm vi.
- Ghi nhận bằng chứng, đánh giá mức độ ảnh hưởng và xác minh remediation.

## 1. Authenticated testing là gì?

Authenticated testing là hoạt động kiểm thử bảo mật trong đó người kiểm thử sử dụng danh tính đã được xác thực để đánh giá những chức năng, dữ liệu và hành động có thể truy cập sau khi đăng nhập. Mục tiêu là xác minh hệ thống có thực thi đúng quyền của từng principal hay không, đồng thời kiểm tra cách ứng dụng quản lý session, token, vai trò và ranh giới giữa người dùng.

Nhiều chức năng quan trọng chỉ xuất hiện sau đăng nhập: xem hồ sơ, truy cập dữ liệu khách hàng, quản lý đơn hàng, tải tài liệu, gọi API nội bộ, thay đổi cấu hình hoặc thao tác quản trị. Kiểm thử không đăng nhập chỉ nhìn thấy một phần bề mặt tấn công và có thể bỏ sót các lỗi authorization nghiêm trọng.

Ví dụ, một người dùng đã đăng nhập có thể xem hồ sơ của chính họ. Nếu thay `userId` trong request và nhận được hồ sơ của người khác, ứng dụng có thể mắc lỗi Broken Object Level Authorization (BOLA), thường được gọi là IDOR trong một số ngữ cảnh. Authentication đã thành công nhưng authorization theo object không được thực hiện đúng.

Authenticated testing giúp xác minh:

- Người dùng chỉ truy cập chức năng phù hợp với role.
- Người dùng chỉ thao tác trên object thuộc phạm vi được phép.
- Token và session được kiểm tra, giới hạn và thu hồi đúng cách.
- Các ranh giới tenant, project, account và organization được bảo vệ.
- Workflow nhiều bước không thể bị bỏ qua hoặc thực hiện sai thứ tự.
- Quyền quản trị và quyền đặc biệt không bị cấp nhầm.
- API và giao diện thực thi cùng một chính sách authorization ở server.

## 2. Phân biệt authentication và authorization

Hai khái niệm có quan hệ nhưng giải quyết vấn đề khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Bạn là ai? | Đăng nhập bằng mật khẩu và MFA |
| Authorization | Bạn được phép làm gì? | Chỉ quản lý đơn hàng thuộc tenant của mình |
| Session management | Trạng thái đăng nhập được duy trì và kết thúc ra sao? | Cookie session, idle timeout, logout |
| Access control | Chính sách nào quyết định quyền? | RBAC, ABAC, relationship-based access |
| Identity lifecycle | Danh tính và credential được tạo, thay đổi, thu hồi thế nào? | Offboarding và revoke token |

Một request có thể xác thực thành công nhưng vẫn phải bị từ chối vì caller không có quyền. Không được xem việc đã đăng nhập là bằng chứng rằng mọi endpoint hoặc object đều được phép truy cập.

Authorization nên được kiểm tra ở server tại mỗi operation và object. Ẩn nút trên giao diện chỉ là cải thiện trải nghiệm; caller có thể gửi request trực tiếp.

## 3. Chuẩn bị phạm vi và môi trường kiểm thử

Authenticated testing cần có phạm vi rõ ràng để kết quả có thể tái lập và không ảnh hưởng dữ liệu ngoài mục tiêu.

Trước khi bắt đầu, xác định:

- Ứng dụng, API, hostname, environment và phiên bản được phép kiểm thử.
- Tài khoản, role, tenant và chức năng nằm trong phạm vi.
- Các endpoint và workflow quan trọng.
- Dữ liệu thử nghiệm và object ID được tạo riêng cho test.
- Thời gian kiểm thử, giới hạn request và yêu cầu availability.
- Các thao tác được phép, thao tác chỉ quan sát và thao tác bị loại trừ.
- Cách xử lý dữ liệu nhạy cảm, log và bằng chứng.
- Người liên hệ khi phát hiện tác động ngoài dự kiến.
- Điều kiện dừng và quy trình khôi phục dữ liệu test.

Dùng môi trường staging hoặc test khi có thể. Nếu kiểm thử trên production theo phạm vi đã phê duyệt, ưu tiên request chỉ đọc, object test và thao tác không gây thay đổi. Không thử xóa, thanh toán, gửi thông báo thật hoặc thay đổi quyền người dùng thật khi chưa có phương án kiểm soát riêng.

Tài khoản test phải do owner hoặc hệ thống quản lý danh tính cấp. Không dùng credential của người dùng thật hoặc chia sẻ token qua tài liệu không bảo mật.

## 4. Thiết kế ma trận danh tính và quyền

Tạo các principal đại diện cho những mức quyền cần đánh giá. Một ma trận cơ bản có thể gồm:

| Principal | Vai trò | Quyền dự kiến |
|---|---|---|
| User A | Người dùng thường | Xem và sửa dữ liệu của chính A |
| User B | Người dùng thường khác | Xem và sửa dữ liệu của chính B |
| Manager | Quản lý | Xem dữ liệu nhóm thuộc phạm vi quản lý |
| Support | Hỗ trợ | Xem metadata cần thiết, không sửa dữ liệu nhạy cảm |
| Tenant Admin | Quản trị tenant | Quản lý người dùng và cấu hình trong tenant |
| Platform Admin | Quản trị nền tảng | Thực hiện thao tác toàn hệ thống theo nhiệm vụ |
| Anonymous | Chưa xác thực | Chỉ truy cập endpoint công khai |

Ma trận này giúp kiểm tra cả horizontal access và vertical access:

- **Horizontal access:** User A truy cập dữ liệu hoặc chức năng của User B cùng cấp quyền.
- **Vertical access:** User thường thực hiện chức năng chỉ dành cho Manager hoặc Admin.
- **Cross-tenant access:** Principal thuộc tenant A truy cập tài nguyên của tenant B.
- **Function-level access:** Principal gọi operation không thuộc role của họ.
- **Object-level access:** Principal truy cập object không thuộc phạm vi được phép.

Không giả định hai tài khoản cùng role có quyền truy cập dữ liệu của nhau. Role giống nhau không đồng nghĩa object ownership giống nhau.

## 5. Kiểm tra authentication flow

Kiểm tra cách ứng dụng xác định danh tính và xử lý trạng thái đăng nhập.

Các nội dung cần xem:

- Login có yêu cầu phương thức xác thực đúng policy không?
- MFA có được yêu cầu cho role hoặc thao tác nhạy cảm không?
- Thông báo lỗi có tiết lộ tài khoản tồn tại hay không theo threat model?
- Rate limit và lockout có chống brute force mà không tạo denial of service dễ dàng không?
- Password reset có token ngẫu nhiên, thời hạn và sử dụng một lần không?
- Recovery flow có mức bảo vệ tương đương mức rủi ro của tài khoản không?
- Session ID có được thay đổi sau đăng nhập hoặc thay đổi privilege không?
- Logout có làm session phía server mất hiệu lực không?
- Tài khoản bị disable có còn đăng nhập hoặc refresh token được không?

Kiểm thử bằng tài khoản test và số lượng request giới hạn. Không dùng password spraying hoặc thử credential của người khác. Mục tiêu là xác minh policy và hành vi, không gây khóa tài khoản ngoài phạm vi.

## 6. Kiểm tra session management

Session duy trì trạng thái xác thực sau login. Nếu session token bị đánh cắp, đoán được, không hết hạn hoặc không bị thu hồi, kẻ tấn công có thể mạo danh người dùng.

Các điểm kiểm tra:

- Session ID đủ ngẫu nhiên và không chứa thông tin nhạy cảm.
- Cookie có `Secure`, `HttpOnly` và `SameSite` phù hợp.
- Session ID được rotate sau login, MFA hoặc thay đổi quyền khi cần.
- Idle timeout và absolute timeout được áp dụng.
- Logout kết thúc session ở server.
- Session cũ bị vô hiệu hóa sau password reset hoặc sự kiện rủi ro theo policy.
- Concurrent session được quản lý đúng yêu cầu.
- Session không bị đưa vào URL, referrer hoặc log.
- Cookie domain/path không mở rộng ngoài phạm vi cần thiết.

Kiểm thử session fixation trong môi trường được phép bằng cách quan sát session ID trước và sau xác thực. Kiểm tra session cũ không còn hợp lệ khi server yêu cầu rotate. Không ghi token thật vào báo cáo; dùng fingerprint hoặc giá trị đã che.

## 7. Kiểm tra access control theo object

Object-level authorization là điểm kiểm thử quan trọng trong API và ứng dụng đa người dùng.

Một endpoint có thể nhận object ID từ path, query hoặc body. Server phải xác minh principal có quyền trên đúng object, không chỉ kiểm tra ID có tồn tại.

Ví dụ endpoint:

```http
GET /api/accounts/acc-1001/transactions
Authorization: Bearer <test-token-user-a>
```

Kiểm tra theo kế hoạch:

1. Gọi endpoint với account thuộc User A và xác nhận kết quả phù hợp.
2. Dùng cùng token của User A truy cập account test thuộc User B.
3. Xác nhận server từ chối hoặc chỉ trả dữ liệu được phép theo policy.
4. Đối chiếu audit log và response để bảo đảm không rò rỉ metadata.
5. Lặp lại với ID trong path, query, body và nested object nếu API hỗ trợ.

Không chỉ thay ID tuần tự một cách không giới hạn. Dùng hai object test do nhóm kiểm thử tạo, được owner xác nhận và không chứa dữ liệu thật.

Một response 404 có thể được dùng để tránh tiết lộ object tồn tại, trong khi 403 thể hiện caller không có quyền. Lựa chọn phải nhất quán với thiết kế và không được làm lộ dữ liệu qua timing, message hoặc side channel.

## 8. Kiểm tra function-level authorization

Function-level authorization quyết định principal có được gọi một operation hay không. Những chức năng thường cần kiểm tra gồm:

- Tạo, sửa, xóa người dùng.
- Thay đổi role và quyền.
- Xem báo cáo quản trị.
- Export dữ liệu hàng loạt.
- Thay đổi cấu hình bảo mật.
- Quản lý billing hoặc payment.
- Thực hiện tác vụ hỗ trợ đặc biệt.
- Xem audit log hoặc secret metadata.

Kiểm tra trực tiếp endpoint, không chỉ dựa vào menu UI. Một chức năng có thể bị ẩn trên giao diện nhưng endpoint vẫn xử lý request.

Ví dụ, User thường không được phép gọi:

```http
POST /api/admin/users/user-test-02/disable
Authorization: Bearer <test-token-user-a>
Content-Type: application/json

{"reason":"test"}
```

Kết quả mong đợi là từ chối theo policy và không thay đổi trạng thái tài khoản test. Nếu endpoint có side effect, chỉ thử trong môi trường test và dùng object được phép.

## 9. Kiểm tra vertical privilege escalation

Privilege escalation xảy ra khi principal có thể thực hiện hành động vượt quyền của role được cấp.

Các trường hợp cần kiểm tra:

- User thường truy cập endpoint admin.
- User tự thay đổi role hoặc group membership.
- User gửi trường `isAdmin`, `role`, `permissions` hoặc `tenantId` trong request.
- Service account có thể gọi API quản trị ngoài nhiệm vụ.
- Manager có thể thao tác trên phạm vi tổ chức lớn hơn được cấp.
- Token cũ giữ quyền cao sau khi role bị hạ.
- Chức năng hỗ trợ có thể bypass approval hoặc separation of duties.

Kiểm tra cả API request và các luồng cập nhật quyền. Server phải lấy thuộc tính nhạy cảm từ nguồn tin cậy và áp dụng authorization riêng. Không tin role do client gửi.

Sau khi thay đổi role, xác minh session/token được cập nhật hoặc quyền cũ bị vô hiệu hóa theo policy. Với JWT tự chứa, cần xem xét token lifetime, refresh policy và cơ chế thu hồi.

## 10. Kiểm tra tenant và ranh giới tổ chức

Ứng dụng multi-tenant cần bảo vệ dữ liệu giữa tenant. Lỗi có thể xuất hiện ở API, search, export, report, cache, background job và storage.

Thiết kế test:

- Tạo Tenant A và Tenant B với dữ liệu test riêng.
- Tạo user trong từng tenant.
- Gọi API bằng token Tenant A với object thuộc Tenant B.
- Kiểm tra search, pagination, filter, export và download.
- Kiểm tra background job hoặc webhook có xác minh tenant context.
- Kiểm tra cache key có phân biệt tenant.
- Kiểm tra object storage path và signed URL.
- Kiểm tra thao tác admin tenant không vượt phạm vi.
- Xác minh audit log gắn đúng tenant và principal.

Không chỉ kiểm tra endpoint detail. Một API list có thể lọc sai tenant; một export có thể trả dữ liệu của nhiều tenant; cache có thể trả response đã tạo cho tenant khác.

Tenant ID từ client không phải bằng chứng quyền. Server cần xác định tenant context từ principal đã xác thực và kiểm tra quan hệ với object.

## 11. Kiểm tra API có xác thực

API testing cần bao phủ header, token, path, query, body và response.

Các câu hỏi:

- Endpoint có yêu cầu authentication đúng policy không?
- Token có được xác minh issuer, audience, signature, expiry và scope không?
- Token của service khác có bị chấp nhận nhầm không?
- Token hết hạn hoặc đã revoke có bị từ chối không?
- Authorization có được kiểm tra trên từng object và operation không?
- API có trả trường nhạy cảm ngoài quyền không?
- Pagination, filter và bulk endpoint có giữ tenant boundary không?
- Rate limit có áp dụng theo principal hoặc client phù hợp không?
- Error response có tiết lộ nội bộ không?
- API version cũ có còn bỏ qua kiểm soát mới không?

Ví dụ negative test với token thiếu scope:

```http
GET /api/reports/export
Authorization: Bearer <test-token-without-export-scope>
Accept: application/json
```

Kết quả mong đợi là từ chối theo policy và không tạo export job. Nếu API trả 202 hoặc tạo task trước khi kiểm tra scope, cần đánh giá side effect và sửa thứ tự authorization.

Không chỉ kiểm tra mã HTTP. Xác minh response body, database state, queue, audit log và downstream request để chắc chắn thao tác không xảy ra.

## 12. Kiểm tra workflow nhiều bước

Một số hành động yêu cầu nhiều bước như tạo yêu cầu, phê duyệt và thực hiện. Kiểm thử cần xác minh quyền và trạng thái ở mỗi bước.

Ví dụ workflow hoàn tiền:

1. User tạo yêu cầu hoàn tiền cho đơn thuộc phạm vi.
2. Manager xem và phê duyệt yêu cầu theo quyền.
3. Payment service thực hiện sau khi có approval hợp lệ.
4. Audit log ghi principal, thời điểm và trạng thái.

Các test cần thử:

- User tự phê duyệt yêu cầu do chính mình tạo nếu policy yêu cầu separation of duties.
- Manager phê duyệt yêu cầu thuộc tenant khác.
- Gọi bước thực hiện trực tiếp khi chưa có approval.
- Phát lại request phê duyệt.
- Thay đổi amount hoặc destination sau khi phê duyệt.
- Gửi request đồng thời để kiểm tra race condition.
- Thực hiện lại operation đã hoàn tất.

Workflow phải kiểm tra state transition và authorization ở server. Không dựa vào việc client chỉ hiển thị nút theo từng bước.

## 13. Kiểm tra token và API credential

Token có thể đại diện user, client application hoặc workload. Kiểm tra đúng loại token và ngữ cảnh sử dụng.

Với access token:

- Signature và thuật toán được xác minh theo policy.
- Issuer và audience đúng.
- Expiry và not-before được kiểm tra.
- Scope/role được giới hạn.
- Token không được chấp nhận ở API hoặc resource server khác ngoài audience.
- Token đã revoke hoặc principal bị disable được xử lý theo policy.

Với refresh token:

- Có rotation hoặc reuse detection khi nền tảng hỗ trợ.
- Revoke token family khi phát hiện compromise.
- Token được bảo vệ trong storage của client.
- Logout hoặc password reset có hành vi nhất quán với policy.

Với API key và service credential:

- Key có scope và owner.
- Key hết hạn hoặc revoke bị từ chối.
- Không xuất hiện trong URL, log hoặc error.
- Credential của môi trường test không dùng được ở production.
- Key dùng cho một service không được chấp nhận bởi service khác.

Không đưa token thực tế vào ảnh chụp, ticket hoặc báo cáo. Sử dụng token test có thời hạn ngắn và ghi nhận fingerprint/ID.

## 14. Kiểm tra MFA và step-up authentication

MFA giúp tăng độ tin cậy khi xác thực nhưng cần được kiểm tra theo policy và thao tác nhạy cảm.

Các tình huống:

- Tài khoản quản trị có bắt buộc MFA không?
- MFA có được yêu cầu khi đăng nhập từ thiết bị hoặc ngữ cảnh mới không?
- Thao tác nhạy cảm có yêu cầu step-up authentication không?
- Recovery flow có yếu hơn luồng MFA chính không?
- Session sau khi MFA có được rotate hoặc đánh dấu mức assurance không?
- MFA reset có yêu cầu xác minh danh tính và audit không?
- Backup code có dùng một lần và được bảo vệ không?
- API hoặc mobile client có bỏ qua yêu cầu MFA do khác luồng không?

Không chỉ xác minh giao diện hiển thị prompt. Kiểm tra backend có từ chối operation khi assurance level chưa đạt. Nếu policy yêu cầu re-authentication trước khi thay đổi thông tin thanh toán, request trực tiếp không có step-up proof phải bị từ chối.

## 15. Kiểm tra logout, timeout và thay đổi trạng thái tài khoản

Session có thể còn hiệu lực sau khi user logout, bị disable hoặc bị thay đổi role.

Kiểm tra:

- Logout kết thúc session phía server.
- Session cũ không dùng lại được.
- Idle timeout và absolute timeout hoạt động.
- Password reset có revoke session theo policy.
- Tài khoản bị disable không thể refresh token.
- Role bị hạ không giữ quyền cao qua session/token cũ ngoài thời hạn cho phép.
- Account lock hoặc risk event được áp dụng nhất quán.
- Thiết bị bị thu hồi không còn session hợp lệ.

Đối với hệ thống dùng JWT tự chứa, cần hiểu rằng logout phía client chỉ xóa token cục bộ; resource server có thể tiếp tục chấp nhận token đến khi hết hạn nếu không có cơ chế thu hồi. Đánh giá lifetime và compensating control.

## 16. Kiểm tra quyền với file, export và object storage

Các chức năng download/upload/export thường chứa dữ liệu nhạy cảm và cần authorization ở nhiều lớp.

Kiểm tra:

- Download URL có được ràng buộc với user, tenant và object không?
- Signed URL có thời hạn ngắn, scope cụ thể và không dùng lại ngoài policy không?
- Upload có kiểm tra quyền tạo object trong đúng thư mục/tenant không?
- Object key do client cung cấp có thể ghi đè object khác không?
- Export job có giữ tenant context và role khi chạy nền không?
- File tạm và kết quả export có được xóa theo retention không?
- Link chia sẻ có thể bị đoán hoặc truy cập khi chưa xác thực không?
- Quyền CDN/cache có làm lộ nội dung riêng tư không?

Signed URL là bearer capability: ai có URL có thể dùng trong thời gian và phạm vi được cấp. Không đưa URL chứa token vào log hoặc báo cáo; kiểm tra expiration, method, resource và khả năng revoke.

## 17. Kiểm tra hành vi lỗi và thông tin rò rỉ

Authenticated testing cũng cần kiểm tra response khi authorization thất bại.

Thông tin không nên lộ:

- Object có tồn tại hay không nếu policy yêu cầu che giấu.
- Email, số điện thoại hoặc thông tin cá nhân của người khác.
- Role và quyền nội bộ ngoài phạm vi.
- Stack trace, SQL, đường dẫn file và tên service nội bộ.
- Token, secret hoặc header nhạy cảm.
- Dữ liệu từ tenant khác trong error message hoặc pagination metadata.

Lỗi nên có mã ổn định và correlation ID. Log nội bộ có thể chứa chi tiết cần thiết nhưng phải được bảo vệ và không ghi token dạng rõ.

## 18. Ma trận kiểm thử authenticated

Một bộ test nên có principal, object, operation, expected result và evidence.

| ID | Principal | Test | Kết quả mong đợi |
|---|---|---|---|
| A01 | Anonymous | Gọi endpoint cần login | Bị từ chối |
| A02 | User A | Đọc object của A | Cho phép |
| A03 | User A | Đọc object của B | Bị từ chối |
| A04 | User A | Sửa object của B | Bị từ chối, không side effect |
| A05 | User thường | Gọi admin operation | Bị từ chối |
| A06 | Manager | Truy cập dữ liệu ngoài team | Bị từ chối |
| A07 | Tenant A | Truy cập object Tenant B | Bị từ chối |
| A08 | Token thiếu scope | Gọi export API | Bị từ chối |
| A09 | Token hết hạn/revoked | Gọi resource | Bị từ chối |
| A10 | Session cũ | Dùng sau logout | Bị từ chối |
| A11 | User bị disable | Refresh token | Bị từ chối |
| A12 | User chưa step-up | Thay đổi thao tác nhạy cảm | Bị từ chối |
| A13 | User A | Tìm kiếm/export | Chỉ có dữ liệu được phép |
| A14 | User A | Truy cập signed URL ngoài scope | Bị từ chối hoặc hết hạn |
| A15 | Workflow actor | Bỏ qua bước approval | Bị từ chối |

Mỗi test cần lưu test account ID, role, tenant, request ID, endpoint, thời điểm, expected result và actual result. Không lưu password hoặc token thật.

## 19. Quy trình thực hiện và ghi nhận phát hiện

Quy trình tham khảo:

1. Xác nhận scope, môi trường và tài khoản test.
2. Đăng nhập từng role và ghi nhận session context.
3. Lập inventory endpoint, chức năng và object trong phạm vi.
4. Xây dựng ma trận quyền dự kiến.
5. Kiểm tra positive case để xác nhận chức năng hợp lệ.
6. Kiểm tra negative case theo horizontal, vertical, tenant và function-level.
7. Kiểm tra session, token, MFA và logout.
8. Kiểm tra workflow, file và export.
9. Ghi evidence tối thiểu và đánh giá tác động.
10. Thông báo phát hiện theo quy trình, tránh thay đổi ngoài phạm vi.
11. Xác minh remediation bằng test case tương ứng.
12. Thu hồi tài khoản và token test, xóa dữ liệu test theo policy.

Một finding nên có:

- Title và loại lỗi.
- Asset, endpoint, operation và môi trường.
- Principal/role dùng để tái hiện.
- Object test và tenant context.
- Request/response đã che dữ liệu nhạy cảm.
- Expected behavior và actual behavior.
- Điều kiện khai thác và tác động.
- Bằng chứng không gây side effect ngoài dự kiến.
- Khuyến nghị sửa ở server-side.
- Owner, severity và trạng thái retest.

## 20. Tình huống minh họa: BOLA trong API đơn hàng

Ứng dụng có endpoint `GET /api/orders/{orderId}`. User A và User B đều có thể xem đơn hàng của chính mình. Kiểm thử cho thấy token của User A có thể truy cập order ID test thuộc User B.

**Tái hiện có kiểm soát**

- Tạo hai tài khoản test và hai đơn hàng test.
- Gọi endpoint bằng token User A với order ID của A.
- Xác nhận response chỉ chứa dữ liệu của A.
- Gọi endpoint bằng token User A với order ID của B.
- Ghi nhận response, status, request ID và không thực hiện thay đổi dữ liệu.
- Xác minh audit log có principal và object ID liên quan.

**Phân tích**

Ứng dụng có thể xác thực token đúng nhưng thiếu kiểm tra quan hệ giữa caller và order. Nếu ID có thể đoán hoặc lộ qua API khác, người dùng có thể truy cập dữ liệu đơn hàng ngoài phạm vi.

**Khắc phục**

- Xác định principal từ token đã xác minh.
- Truy vấn object trong phạm vi tenant/owner được phép.
- Áp dụng authorization cho mọi operation đọc, sửa, xóa và export.
- Không dựa vào ID do client gửi để quyết định ownership.
- Thêm regression test cho hai user và nhiều tenant.
- Kiểm tra cả endpoint detail, list, search, export và background job.

**Xác minh**

Sau khi sửa, token User A không thể đọc hoặc sửa order của B. User A vẫn truy cập được order của chính họ. Audit log ghi nhận request bị từ chối mà không tiết lộ dữ liệu của B.

## 21. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm thử anonymous | Bỏ sót chức năng sau login và lỗi quyền | Tạo ma trận role và test authenticated |
| Cho rằng login thành công nghĩa là được phép | BOLA và privilege escalation | Authorization tại từng operation/object |
| Chỉ ẩn chức năng trên UI | API vẫn có thể bị gọi trực tiếp | Kiểm tra server-side |
| Dùng một tài khoản test cho mọi role | Không phát hiện ranh giới quyền | Dùng principal độc lập |
| Không có dữ liệu test riêng | Rủi ro tác động dữ liệu thật | Tạo object và tenant test |
| Chỉ test object detail | Bỏ sót list, search, export, cache | Kiểm tra mọi đường truy cập |
| Không test token cũ | Quyền cũ còn hiệu lực | Kiểm tra expiry, revoke và role change |
| Bỏ qua workflow | Có thể gọi thẳng bước nhạy cảm | Test state transition và approval |
| Tin tenantId từ request | Cross-tenant access | Xác định tenant từ principal và policy |
| Chỉ xem status code | Side effect vẫn có thể xảy ra | Kiểm tra DB, queue, audit và downstream |
| Ghi token vào báo cáo | Rò rỉ credential test | Che token, dùng ID/fingerprint |
| Không retest sau sửa | Không chứng minh lỗi đã được xử lý | Chạy lại test case và regression |

## 22. Checklist authenticated testing

### Chuẩn bị

- [ ] Scope, environment và thời gian được xác định.
- [ ] Có tài khoản test cho từng role và tenant.
- [ ] Có object/dữ liệu test riêng.
- [ ] Có ma trận quyền dự kiến.
- [ ] Có giới hạn request và điều kiện dừng.
- [ ] Có cách lưu evidence an toàn.

### Kiểm thử

- [ ] Authentication, MFA và recovery flow.
- [ ] Session rotation, logout và timeout.
- [ ] Object-level authorization.
- [ ] Function-level authorization.
- [ ] Horizontal và vertical privilege escalation.
- [ ] Tenant isolation.
- [ ] API token, scope, expiry và revocation.
- [ ] Workflow và approval.
- [ ] File upload/download/export và signed URL.
- [ ] Error response và thông tin rò rỉ.
- [ ] Side effect và audit log.

### Kết thúc

- [ ] Findings có request/response đã che dữ liệu nhạy cảm.
- [ ] Có owner, severity và remediation recommendation.
- [ ] Dữ liệu test được dọn theo policy.
- [ ] Token và account test được revoke/disable khi không còn cần.
- [ ] Có retest và regression evidence.
- [ ] Báo cáo phân biệt confirmed, suspected và not reproduced.

## 23. Bài tập thực hành

**Bài tập 1: Ma trận role**

Thiết kế ma trận quyền cho User, Manager, Tenant Admin và Platform Admin. Chọn ít nhất năm operation và ba loại object. Ghi rõ positive và negative test cho từng quan hệ.

**Bài tập 2: Kiểm tra BOLA**

Trong ứng dụng test, tạo hai user và hai object. Kiểm tra truy cập chéo bằng ID của object khác. Ghi request, response, expected result và cách sửa server-side.

**Bài tập 3: Kiểm tra session**

Kiểm tra session ID trước/sau login, logout, password reset và role change. Xác minh session cũ không còn hiệu lực theo policy. Không ghi token thực tế vào evidence.

**Bài tập 4: Kiểm tra API scope**

Tạo token test có scope khác nhau. Kiểm tra endpoint export, read và admin. Xác minh resource server từ chối token thiếu scope hoặc sai audience.

**Bài tập 5: Kiểm tra tenant isolation**

Tạo hai tenant và dữ liệu riêng. Kiểm tra detail, list, search, export, cache và signed URL. Chứng minh không có dữ liệu cross-tenant.

**Tiêu chí hoàn thành**

Người học hoàn thành khi xây dựng được ma trận danh tính/quyền, thực hiện positive và negative test có kiểm soát, phát hiện hoặc loại trừ lỗi object/function/tenant authorization, kiểm tra session/token và lưu bằng chứng đủ để tái hiện.

## Thuật ngữ

- **Authenticated testing:** Kiểm thử bảo mật bằng principal đã xác thực.
- **Authentication:** Xác minh danh tính của caller.
- **Authorization:** Quyết định caller được phép thực hiện hành động nào trên tài nguyên nào.
- **BOLA:** Broken Object Level Authorization, lỗi không kiểm tra quyền truy cập theo object.
- **IDOR:** Insecure Direct Object Reference, lỗi truy cập object qua tham chiếu trực tiếp mà thiếu kiểm tra quyền.
- **Privilege escalation:** Nâng quyền vượt phạm vi được cấp.
- **Horizontal access:** Truy cập tài nguyên của principal cùng cấp khác.
- **Vertical access:** Truy cập chức năng hoặc tài nguyên cần role cao hơn.
- **Tenant isolation:** Cô lập dữ liệu và quyền giữa các tenant.
- **Session fixation:** Tình huống attacker có thể khiến nạn nhân sử dụng session ID đã biết hoặc kiểm soát.
- **Step-up authentication:** Yêu cầu xác thực tăng cường trước thao tác nhạy cảm.
- **Bearer token:** Token mà người sở hữu có thể sử dụng để truy cập trong phạm vi token cấp.

Authenticated testing cho thấy hệ thống bảo vệ dữ liệu và chức năng như thế nào sau khi caller đã đăng nhập. Khi kiểm thử theo ma trận role, object, tenant, token và workflow, nhóm có thể phát hiện các lỗi authorization mà kiểm tra bề mặt công khai không nhìn thấy. Kết quả cần được gắn với bằng chứng, owner và regression test để xác nhận quyền được thực thi nhất quán trong toàn bộ ứng dụng và API.

