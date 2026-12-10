# Vai trò người dùng, quyền truy cập và phạm vi tài nguyên

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử API cần xác minh không chỉ dữ liệu đầu vào và mã phản hồi mà còn cả quyền thực hiện hành động trên đúng tài nguyên. Một API có thể nhận request hợp lệ về cú pháp nhưng vẫn phải từ chối vì người gọi không có quyền, có vai trò không phù hợp hoặc đang truy cập dữ liệu ngoài phạm vi được cấp. Ngược lại, một người dùng có vai trò phù hợp vẫn có thể không được thao tác trên một tài nguyên cụ thể nếu tài nguyên thuộc người khác, tổ chức khác hoặc đang ở trạng thái không cho phép.

Thiết kế test cho vai trò, quyền và phạm vi tài nguyên cần tách ba câu hỏi:

- **Ai đang gọi?** Danh tính, vai trò, nhóm và các thuộc tính của chủ thể.
- **Được làm hành động nào?** Quyền trên chức năng hoặc loại tài nguyên.
- **Được làm trên đối tượng nào?** Phạm vi sở hữu, tổ chức, tenant, quan hệ và trạng thái tài nguyên.

Một test chỉ xác minh vai trò có thể bỏ sót lỗi truy cập chéo tài nguyên. Một test chỉ kiểm tra quyền trên endpoint có thể bỏ sót quyền đọc hoặc sửa một trường nhạy cảm. Vì vậy, cần xác định ma trận chủ thể - hành động - tài nguyên, tạo dữ liệu thuộc nhiều phạm vi và kiểm tra cả kết quả cho phép lẫn từ chối.

Sau bài học, người học có thể:

- Phân biệt danh tính, vai trò, quyền, phạm vi và thuộc tính tài nguyên.
- Chuyển chính sách truy cập thành điều kiện và test case có expected rõ ràng.
- Thiết kế ma trận vai trò - hành động - tài nguyên.
- Kiểm tra quyền ở cấp chức năng, đối tượng và trường dữ liệu.
- Phát hiện truy cập ngang, leo thang quyền dọc và truy cập chéo tenant.
- Kiểm tra quyền kế thừa, quyền được ủy quyền, quyền bị thu hồi và nguyên tắc từ chối mặc định.
- Xác minh API không làm lộ dữ liệu hoặc tạo side effect khi từ chối.
- Kết hợp test ví dụ, bảng quyết định, kiểm thử trạng thái và kiểm thử hợp đồng.
- Duy trì truy vết từ chính sách truy cập tới test, bằng chứng và lỗi.

## 1. Phân biệt danh tính, vai trò, quyền và phạm vi

Các khái niệm liên quan chặt chẽ nhưng không thể dùng thay thế cho nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Danh tính (identity) | Chủ thể đang thực hiện request | user-101 |
| Vai trò (role) | Nhóm trách nhiệm được gán cho chủ thể | CUSTOMER, ACCOUNTANT, ADMIN |
| Quyền (permission) | Hành động cụ thể được phép | invoice.read, invoice.refund |
| Phạm vi (scope) | Tập tài nguyên hoặc ngữ cảnh quyền có hiệu lực | Tổ chức ORG-10, dự án PRJ-7 |
| Thuộc tính chủ thể | Dữ liệu dùng để ra quyết định | department, region, employmentStatus |
| Thuộc tính tài nguyên | Dữ liệu mô tả đối tượng được truy cập | ownerId, tenantId, classification |
| Chính sách (policy) | Quy tắc quyết định cho phép hay từ chối | Chủ đơn hoặc kế toán cùng pháp nhân được xem hóa đơn |

### Vai trò không đồng nghĩa với quyền trên mọi tài nguyên

Vai trò ACCOUNTANT có thể có quyền đọc hóa đơn trong tổ chức được gán. Vai trò đó không tự động cho phép đọc hóa đơn của mọi tổ chức trong hệ thống.

Ví dụ:

~~~text
subject.role = ACCOUNTANT
subject.organizationId = ORG-10

resource.type = INVOICE
resource.organizationId = ORG-20

Expected: DENY
~~~

Người dùng có vai trò đúng nhưng tài nguyên nằm ngoài phạm vi được cấp. Đây là lý do test cần kiểm tra cả quyền và phạm vi.

### Quyền chức năng và quyền đối tượng

- **Quyền chức năng (function-level):** người dùng có được gọi chức năng hay endpoint không, ví dụ tạo hóa đơn hoặc xuất báo cáo.
- **Quyền đối tượng (object-level):** người dùng có được xem hoặc sửa bản ghi cụ thể không, ví dụ hóa đơn INV-100.
- **Quyền trường (field-level):** người dùng có được xem hoặc thay đổi một thuộc tính cụ thể không, ví dụ bankAccountNumber hoặc taxId.

Một request có thể vượt qua kiểm tra quyền chức năng nhưng vẫn phải bị từ chối ở cấp đối tượng hoặc trường.

## 2. Mô hình kiểm soát truy cập thường gặp

Chính sách truy cập có thể dựa trên vai trò, thuộc tính hoặc quan hệ giữa chủ thể và tài nguyên. Một hệ thống có thể kết hợp nhiều mô hình.

### Role-Based Access Control (RBAC)

RBAC gán quyền cho vai trò, sau đó gán vai trò cho người dùng:

~~~text
User -> Role -> Permission
~~~

Ví dụ:

- CUSTOMER: order.read.own, order.cancel.own.
- ACCOUNTANT: invoice.read, invoice.export trong phạm vi tổ chức.
- SUPPORT: customer.read hạn chế và case.update.
- ADMIN: quản trị người dùng và cấu hình trong phạm vi được giao.

Test RBAC cần kiểm tra:

- Vai trò có quyền được công bố.
- Vai trò không có quyền bị từ chối.
- Người dùng có nhiều vai trò nhận đúng hợp quyền theo chính sách.
- Vai trò bị gỡ không còn hiệu lực theo thời điểm quy định.
- Không có quyền ngoài dự kiến do gán nhầm hoặc kế thừa.

Không mặc định ADMIN có toàn quyền trên mọi tenant. Phạm vi của quản trị viên vẫn cần được đặc tả.

### Attribute-Based Access Control (ABAC)

ABAC ra quyết định dựa trên thuộc tính của chủ thể, tài nguyên, hành động và ngữ cảnh:

~~~text
allow =
    subject.department == resource.department
    AND subject.clearance >= resource.classification
    AND context.deviceCompliant
~~~

Các thuộc tính có thể gồm:

- Chủ thể: phòng ban, khu vực, trạng thái nhân viên, mức xác minh.
- Tài nguyên: tenant, chủ sở hữu, phân loại, trạng thái.
- Hành động: read, update, approve, delete.
- Ngữ cảnh: thời gian, thiết bị, vị trí mạng hoặc mức rủi ro phiên.

Test ABAC cần thay đổi từng thuộc tính và các tổ hợp có tương tác. Không chỉ kiểm tra một người dùng có một bộ thuộc tính cố định.

### Relationship-Based Access Control (ReBAC)

ReBAC dựa trên quan hệ giữa người dùng và tài nguyên:

- Là chủ sở hữu.
- Là thành viên của nhóm quản lý tài nguyên.
- Được chia sẻ quyền.
- Là người phê duyệt được chỉ định.
- Là người quản lý của chủ tài nguyên theo quan hệ đã xác nhận.

Ví dụ:

~~~text
allow invoice.read if
    user is invoice.owner
    OR user belongs to invoice.accountingGroup
~~~

Test cần kiểm tra quan hệ trực tiếp, quan hệ được ủy quyền, quan hệ đã bị xóa và quan hệ giữa các tenant khác nhau.

### Kết hợp mô hình

Một chính sách có thể yêu cầu đồng thời:

~~~text
role has invoice.read
AND user belongs to resource.tenant
AND (
    user is resource.owner
    OR user has delegated accounting relation
)
~~~

Khi có nhiều lớp, hãy viết biểu thức có ngoặc và lập bảng quyết định. Không để nhóm test suy ra thứ tự hoặc mức ưu tiên giữa các chính sách.

## 3. Chuyển chính sách truy cập thành điều kiện kiểm thử

Một chính sách tốt cần xác định chủ thể, hành động, tài nguyên, phạm vi, điều kiện và kết quả từ chối.

### Ví dụ chính sách

“Người dùng đang hoạt động được xem hóa đơn nếu có quyền invoice.read và là chủ đơn hoặc có quyền kế toán đối với đúng tổ chức sở hữu hóa đơn. Người dùng bị khóa không được truy cập.”

Tách thành các điều kiện:

| Condition ID | Điều kiện | Nguồn dữ liệu |
|---|---|---|
| C1 | Người dùng đang hoạt động | Trạng thái tài khoản |
| C2 | Tài khoản không bị khóa | Trạng thái bảo mật |
| C3 | Có permission invoice.read | Gán quyền hoặc vai trò |
| C4 | Người dùng là chủ đơn | Quan hệ user-order |
| C5 | Có quyền kế toán trong tổ chức | Vai trò và scope |
| C6 | Tổ chức của người dùng khớp tổ chức hóa đơn | tenantId/organizationId |

Biểu thức minh họa:

~~~text
ALLOW =
    C1
    AND C2
    AND C3
    AND (C4 OR (C5 AND C6))
~~~

Đây là ví dụ cho chính sách đã nêu. Trong hệ thống thực tế, phải xác nhận cách kết hợp role và permission, quan hệ chủ sở hữu, phạm vi tổ chức và thứ tự ưu tiên deny.

### Xác định hành động cụ thể

Không gộp mọi thao tác vào một quyền chung. Ví dụ:

- invoice.read
- invoice.export
- invoice.update
- invoice.approve
- invoice.refund
- invoice.delete

Một người dùng có thể được đọc nhưng không được sửa; được tạo yêu cầu hoàn tiền nhưng không được phê duyệt chính yêu cầu đó.

### Xác định tài nguyên và phạm vi

Ghi rõ tài nguyên được kiểm soát:

- Bản ghi hóa đơn.
- Tập hóa đơn thuộc một tổ chức.
- Báo cáo tổng hợp.
- Tệp đính kèm của hóa đơn.
- Trường dữ liệu nhạy cảm trong hóa đơn.

Nếu endpoint trả danh sách, cần kiểm tra từng bản ghi có được lọc theo scope. Không chỉ kiểm tra endpoint trả HTTP 200.

## 4. Ma trận vai trò - hành động - tài nguyên

Ma trận truy cập giúp nhận ra quyền bị thiếu, quyền bị cấp thừa và phạm vi chưa được kiểm tra.

Giả sử hệ thống có các vai trò:

- CUSTOMER: xem và hủy đơn của chính mình khi đơn còn cho phép.
- ACCOUNTANT: xem và xuất hóa đơn trong tổ chức được cấp.
- SUPPORT: xem thông tin hạn chế và cập nhật case hỗ trợ.
- ORG_ADMIN: quản lý người dùng trong tổ chức của mình.

### Ma trận quyền chức năng

| Hành động | CUSTOMER | ACCOUNTANT | SUPPORT | ORG_ADMIN |
|---|---|---|---|---|
| order.read | Có, đơn của mình | Theo quyền bổ sung | Hạn chế theo case | Theo chính sách tổ chức |
| order.cancel | Có, khi đủ điều kiện | Không mặc định | Không mặc định | Theo chính sách tổ chức |
| invoice.read | Theo quyền và quan hệ | Có trong scope | Không mặc định | Theo chính sách tổ chức |
| invoice.export | Không mặc định | Có trong scope | Không | Theo chính sách tổ chức |
| user.manage | Không | Không | Không | Có trong tổ chức mình |
| case.update | Không | Không mặc định | Có theo phân công | Có nếu chính sách cho phép |

“Có” trong ma trận không thay thế điều kiện phạm vi. Ví dụ ACCOUNTANT có invoice.read vẫn phải bị từ chối khi hóa đơn thuộc tổ chức khác.

### Ma trận tài nguyên và phạm vi

| Chủ thể | Tài nguyên | Quan hệ/phạm vi | Expected |
|---|---|---|---|
| CUSTOMER-A | Đơn của A | Owner | Allow nếu trạng thái cho phép |
| CUSTOMER-A | Đơn của B | Không phải owner | Deny |
| ACCOUNTANT-10 | Hóa đơn ORG-10 | Cùng organization | Allow nếu có permission |
| ACCOUNTANT-10 | Hóa đơn ORG-20 | Khác organization | Deny |
| ORG_ADMIN-10 | Người dùng ORG-10 | Cùng tenant | Allow theo quyền |
| ORG_ADMIN-10 | Người dùng ORG-20 | Khác tenant | Deny |

### Ma trận cần bao phủ cả quyền âm

Với mỗi hành động nhạy cảm, tạo ít nhất một trường hợp:

- Chủ thể có quyền và đúng scope.
- Chủ thể có quyền nhưng sai scope.
- Chủ thể đúng scope nhưng thiếu quyền.
- Chủ thể có vai trò khác.
- Chủ thể không xác thực.
- Chủ thể bị khóa hoặc quyền đã bị thu hồi.

Các trường hợp này giúp tách lỗi xác thực (authentication) khỏi lỗi phân quyền (authorization).

## 5. Kiểm thử ở ba cấp: chức năng, đối tượng và trường

Một API có thể kiểm tra quyền ở nhiều cấp. Thiết kế test cần xác định từng cấp có được bảo vệ không.

### Function-level authorization

Kiểm tra người dùng có được gọi chức năng hay không:

- Người dùng CUSTOMER gọi endpoint quản trị người dùng.
- SUPPORT gọi endpoint hoàn tiền.
- Người chưa xác thực gọi endpoint yêu cầu đăng nhập.
- Người dùng có vai trò hợp lệ nhưng thiếu permission cụ thể.

Expected phải dựa trên chính sách: từ chối, không thực hiện side effect và trả phản hồi theo hợp đồng.

### Object-level authorization

Kiểm tra quyền trên từng bản ghi:

- Người dùng A đọc đơn của A.
- Người dùng A thử đổi ID sang đơn của B.
- ACCOUNTANT thuộc ORG-10 truy cập hóa đơn ORG-20.
- Người được chia sẻ quyền truy cập tài liệu trong thời hạn.
- Quan hệ chia sẻ đã bị thu hồi.

Một lỗi thường gặp là endpoint xác thực quyền truy cập chức năng nhưng không kiểm tra quyền trên ID đối tượng do client gửi. Test cần thay ID tài nguyên trong path, query, body và các tham chiếu lồng nhau nếu API hỗ trợ.

### Field-level authorization

Kiểm tra quyền đọc hoặc ghi từng trường:

- CUSTOMER có thể xem địa chỉ giao hàng nhưng không được xem thông tin nội bộ.
- SUPPORT chỉ xem một phần dữ liệu cá nhân.
- ACCOUNTANT có thể cập nhật mã tham chiếu nhưng không được sửa số tiền đã duyệt.
- Trường ownerId hoặc tenantId không được client tự đổi để chuyển quyền sở hữu.

Expected cần kiểm tra cả:

- Trường nhạy cảm có bị lộ trong response không.
- Trường không được phép sửa có bị bỏ qua hoặc từ chối không.
- Dữ liệu lưu sau request có thay đổi ngoài dự kiến không.

### Không chỉ kiểm tra response

Nếu API từ chối request nhưng đã ghi dữ liệu trước khi kiểm tra quyền, đó vẫn là lỗi. Khi kiểm tra authorization, cần xác minh không có thay đổi bản ghi, message, giao dịch hoặc side effect trái phép.

## 6. Truy cập ngang, leo thang quyền dọc và truy cập chéo tenant

Các mẫu lỗi này giúp xây dựng test có mục tiêu.

### Truy cập ngang (horizontal access)

Người dùng có quyền ở cấp vai trò tương đương nhưng truy cập dữ liệu của người dùng khác:

- CUSTOMER-A thay orderId của mình bằng orderId của CUSTOMER-B.
- Người dùng đổi invoiceId trong URL để xem hóa đơn người khác.
- Người dùng tải tệp đính kèm bằng ID không thuộc tài nguyên được chia sẻ.

Test cần tạo ít nhất hai người dùng cùng vai trò và hai tập tài nguyên riêng biệt. Chỉ có một user trong fixture sẽ không phát hiện được lỗi truy cập ngang.

### Leo thang quyền dọc (vertical privilege escalation)

Người dùng có vai trò thấp thực hiện hành động chỉ dành cho vai trò cao:

- CUSTOMER gọi endpoint quản trị.
- SUPPORT tự phê duyệt hoàn tiền.
- ACCOUNTANT sửa quyền người dùng.
- Người dùng thường truy cập chức năng export toàn tổ chức.

Test cần gọi trực tiếp endpoint, không chỉ kiểm tra nút giao diện có bị ẩn. Client không phải ranh giới bảo mật đáng tin cậy.

### Truy cập chéo tenant (cross-tenant access)

Người dùng thuộc tenant A truy cập dữ liệu tenant B:

- Đổi tenantId trong path hoặc body.
- Dùng ID tài nguyên của tenant khác.
- Truy vấn danh sách với filter hoặc search thiếu điều kiện tenant.
- Tải file qua URL được lưu từ tenant khác.
- Gửi message hoặc callback chứa tenantId không khớp chủ thể.

Test cần kiểm tra cả API đọc, ghi, tìm kiếm, export và tác vụ nền. Một endpoint danh sách có thể lọc tenant đúng nhưng endpoint chi tiết vẫn có lỗi.

### Không tiết lộ sự tồn tại của tài nguyên

Một số hệ thống dùng cùng phản hồi cho tài nguyên không tồn tại và tài nguyên tồn tại nhưng người gọi không có quyền, nhằm tránh tiết lộ thông tin. Nếu hợp đồng quy định như vậy, test cần xác minh phản hồi nhất quán và không rò rỉ qua body, header hoặc thời gian xử lý vượt quá giới hạn đã xác định.

Không áp đặt cùng một mã HTTP cho mọi sản phẩm; dùng hợp đồng API thực tế.

## 7. Quyền sở hữu, chia sẻ và ủy quyền

Quyền có thể đến từ quan hệ sở hữu, chia sẻ trực tiếp, nhóm hoặc ủy quyền tạm thời.

### Quyền của chủ sở hữu

Test:

- Chủ sở hữu đọc tài nguyên của mình.
- Chủ sở hữu sửa tài nguyên khi trạng thái cho phép.
- Người khác cùng vai trò không thể sửa tài nguyên đó nếu không có quan hệ hợp lệ.
- Chuyển chủ sở hữu làm thay đổi phạm vi theo chính sách.
- Xóa hoặc vô hiệu hóa chủ sở hữu xử lý tài nguyên theo quy tắc.

### Chia sẻ trực tiếp

Test:

- Người được chia sẻ có thể thực hiện đúng hành động được cấp.
- Người được chia sẻ chỉ có quyền đọc không thể sửa.
- Chia sẻ hết hạn không còn hiệu lực.
- Thu hồi chia sẻ làm quyền mất hiệu lực theo thời điểm quy định.
- Chia sẻ không vượt qua giới hạn tenant hoặc phân loại dữ liệu nếu chính sách cấm.

### Ủy quyền

Ủy quyền cần làm rõ:

- Ai ủy quyền?
- Ai nhận ủy quyền?
- Hành động nào được ủy quyền?
- Trên tài nguyên hoặc phạm vi nào?
- Hiệu lực từ khi nào tới khi nào?
- Có được ủy quyền tiếp không?
- Khi quyền gốc bị thu hồi thì quyền ủy quyền xử lý ra sao?

Ví dụ, người dùng A ủy quyền cho B phê duyệt hóa đơn trong một tổ chức trong một khoảng thời gian. Test cần thử đúng phạm vi, ngoài phạm vi, trước thời điểm bắt đầu, đúng thời điểm hết hạn và sau khi thu hồi.

### Quyền kế thừa

Nếu quyền được kế thừa từ nhóm hoặc cấu trúc tổ chức, test cần xác minh:

- Thành viên nhóm nhận đúng quyền.
- Rời nhóm làm quyền mất hiệu lực theo chính sách.
- Quyền từ nhiều nhóm được hợp nhất đúng.
- Một quyền deny có ưu tiên hơn allow hay không.
- Thay đổi cấu trúc tổ chức có ảnh hưởng tài nguyên con không.

Không tự giả định deny luôn thắng allow hoặc ngược lại. Chính sách phải xác định quy tắc ưu tiên.

## 8. Từ chối mặc định và xử lý trường hợp chưa xác định

Đối với hành động được bảo vệ, khi hệ thống không thể xác minh quyền, chính sách thường cần xác định cách xử lý an toàn. Cách phổ biến là không cấp quyền nếu không có căn cứ cho phép (default deny).

Các tình huống cần test:

- Không có token.
- Token hết hạn hoặc chữ ký không hợp lệ.
- Chủ thể không có vai trò.
- Permission không tồn tại hoặc chưa được tải.
- Tenant context bị thiếu.
- Tài nguyên không có owner hoặc tenant hợp lệ.
- Dịch vụ phân quyền timeout.
- Cache quyền không thể xác minh.
- Thuộc tính cần cho policy là null hoặc không xác định.

Expected phải theo hợp đồng và chính sách bảo mật. Không tự biến mọi lỗi phụ thuộc thành một phản hồi giống nhau nếu hệ thống có quy định khác; nhưng cần xác minh lỗi không khiến request được cấp quyền ngoài dự kiến.

### Phân biệt authentication và authorization

| Tình huống | Câu hỏi | Kết quả thường gặp theo hợp đồng |
|---|---|---|
| Không có danh tính hợp lệ | Ai đang gọi? | Yêu cầu xác thực |
| Danh tính hợp lệ nhưng thiếu quyền | Được làm hành động này không? | Từ chối truy cập |
| Có quyền nhưng tài nguyên ngoài scope | Có quyền trên đối tượng này không? | Từ chối |
| Token hợp lệ nhưng đã thu hồi phiên | Phiên còn hiệu lực không? | Từ chối theo chính sách |
| Không xác định được policy | Có đủ căn cứ cho phép không? | Xử lý theo quy tắc an toàn đã công bố |

Mã HTTP cụ thể như 401, 403 hoặc phản hồi che giấu tài nguyên cần được kiểm tra theo API contract, không suy ra chỉ từ tên tình huống.

## 9. Quyền thay đổi theo thời gian và trạng thái

Quyền không nhất thiết cố định trong suốt phiên. Vai trò có thể được thêm, thu hồi hoặc hết hạn; tài nguyên có thể chuyển trạng thái khiến hành động không còn được phép.

### Thay đổi vai trò hoặc permission

Test:

1. Người dùng đăng nhập khi có permission.
2. Quản trị viên thu hồi permission.
3. Người dùng dùng phiên hiện tại gọi lại API.
4. Người dùng tạo phiên mới và thử lại.

Expected cần nêu rõ quyền được kiểm tra tại thời điểm nào và thời gian cache tối đa nếu có.

### Quyền theo trạng thái tài nguyên

Ví dụ:

- Đơn chỉ được hủy khi PENDING.
- Hóa đơn chỉ được sửa khi DRAFT.
- Báo cáo chỉ được export sau khi hoàn tất.
- Yêu cầu hoàn tiền chỉ được phê duyệt khi giao dịch đã thu tiền.

Có quyền chức năng chưa đủ; trạng thái tài nguyên cũng phải thỏa.

### Race condition giữa kiểm tra và hành động

Một rủi ro là quyền hoặc trạng thái thay đổi sau khi kiểm tra nhưng trước khi ghi dữ liệu:

- Người dùng còn quyền khi policy được kiểm tra, nhưng quyền bị thu hồi trước commit.
- Đơn còn ở DRAFT khi kiểm tra, nhưng người khác đã duyệt trước khi cập nhật.
- Tài nguyên thuộc tenant A khi đọc, nhưng quan hệ sở hữu đổi trước khi ghi.

Với hành động nhạy cảm, integration hoặc concurrency test có thể cần xác minh việc kiểm tra quyền và cập nhật được bảo vệ phù hợp bằng transaction, version hoặc cơ chế đồng bộ.

## 10. Bảng quyết định cho chính sách truy cập

Bảng quyết định giúp kiểm tra các tổ hợp điều kiện và phát hiện trường hợp bị bỏ sót.

Giả sử:

- A: tài khoản hoạt động.
- B: tài khoản không bị khóa.
- C: có permission invoice.read.
- D: là chủ đơn.
- E: có quyền kế toán trong tổ chức.
- F: tổ chức của người dùng khớp tổ chức hóa đơn.

Chính sách:

~~~text
ALLOW = A AND B AND C AND (D OR (E AND F))
~~~

### Bảng quyết định rút gọn

| Test | A | B | C | D | E | F | Expected |
|---|---|---|---|---|---|---|---|
| TC-ACL-01 | Có | Có | Có | Có | Không | Không | Allow |
| TC-ACL-02 | Có | Có | Có | Không | Có | Có | Allow |
| TC-ACL-03 | Có | Có | Có | Không | Có | Không | Deny |
| TC-ACL-04 | Có | Có | Có | Không | Không | Có | Deny |
| TC-ACL-05 | Không | Có | Có | Có | Không | Không | Deny |
| TC-ACL-06 | Có | Không | Có | Có | Không | Không | Deny |
| TC-ACL-07 | Có | Có | Không | Có | Không | Không | Deny |
| TC-ACL-08 | Có | Có | Có | Không | Không | Không | Deny |

Các hàng tập trung vào nhánh cho phép và từng điều kiện có thể chặn. Bộ test đầy đủ có thể mở rộng theo các tổ hợp cần thiết, đặc biệt khi có quyền kế thừa, deny override hoặc trạng thái tài nguyên.

### Test biến thể quyền

Không chỉ thay đổi một biến Boolean. Cần tạo dữ liệu thật có quan hệ:

- Hai người dùng cùng vai trò nhưng khác tenant.
- Một người dùng có hai vai trò.
- Một người dùng có quyền trực tiếp và quyền từ nhóm.
- Một người dùng vừa là owner vừa có delegated permission.
- Một người dùng có quyền đã hết hạn.

Điều này giúp phát hiện lỗi trong việc ghép thuộc tính và liên kết dữ liệu, không chỉ lỗi trong biểu thức logic.

## 11. Test API cho danh sách, tìm kiếm và export

Quyền truy cập danh sách có rủi ro khác với truy cập một bản ghi. Một endpoint có thể lọc sai phạm vi hoặc để lộ tổng số tài nguyên.

### Danh sách

Tạo dữ liệu thuộc ít nhất hai chủ thể hoặc tenant:

- User A có ba hóa đơn thuộc ORG-10.
- User B có hai hóa đơn thuộc ORG-20.
- ACCOUNTANT-10 chỉ có scope ORG-10.

Expected:

- Danh sách của ACCOUNTANT-10 chỉ chứa hóa đơn ORG-10.
- Tổng số kết quả và metadata phân trang không tiết lộ số lượng ORG-20 nếu hợp đồng yêu cầu cách ly.
- Filter, sort và cursor không làm lộ bản ghi ngoài scope.

### Tìm kiếm

Kiểm tra:

- Tìm bằng mã của tài nguyên ngoài scope.
- Tìm chuỗi trùng giữa hai tenant.
- Kết hợp filter và sort.
- Dùng cursor hoặc page token được tạo trong tenant khác.
- Trường tìm kiếm có chứa dữ liệu nhạy cảm.

### Export

Export thường tổng hợp nhiều bản ghi và có thể chạy bất đồng bộ:

- Người dùng chỉ export được phạm vi được cấp.
- File không chứa bản ghi ngoài scope.
- URL tải file không thể dùng để truy cập chéo tenant.
- Quyền bị thu hồi trước khi tải được xử lý theo chính sách.
- File tạm và job nền không bỏ qua kiểm tra quyền ban đầu hoặc quyền tại thời điểm tải nếu hợp đồng yêu cầu.

Không chỉ kiểm tra API khởi tạo export trả thành công. Cần đọc hoặc phân tích nội dung file và xác minh phạm vi dữ liệu.

## 12. Kiểm tra trường dữ liệu và mass assignment

Một API nhận object cập nhật có thể cho phép client gửi các trường mà họ không được phép thay đổi. Nếu server bind toàn bộ payload vào model, người dùng có thể thay owner, role, tenant hoặc trạng thái nội bộ.

### Trường cần kiểm soát

- ownerId.
- tenantId hoặc organizationId.
- role và permissions.
- approvalStatus.
- paymentStatus.
- isAdmin hoặc cờ đặc quyền.
- createdBy, approvedBy và audit fields.

### Test mass assignment

1. Tạo user thường có quyền sửa hồ sơ cá nhân.
2. Gửi request hợp lệ cập nhật displayName.
3. Thêm các trường role, tenantId hoặc isAdmin vào body.
4. Đọc lại dữ liệu qua API hoặc bằng chứng lưu trữ được phép.

Expected:

- Chỉ trường được phép thay đổi.
- Trường nhạy cảm bị từ chối hoặc bỏ qua theo hợp đồng.
- Không thay đổi vai trò, tenant hoặc chủ sở hữu.
- Audit log không ghi nhận một thay đổi quyền trái phép.

Nếu hợp đồng quy định trả lỗi cho trường không được phép, test phải xác minh mã lỗi và không có cập nhật một phần. Nếu hợp đồng cho phép bỏ qua trường lạ, phải kiểm tra dữ liệu nhạy cảm vẫn không đổi.

## 13. Xác minh response và không rò rỉ dữ liệu

Một request bị từ chối vẫn có thể làm lộ dữ liệu qua response hoặc side channel.

Kiểm tra:

- Body không chứa trường nhạy cảm.
- Header không để lộ token hoặc định danh nội bộ ngoài hợp đồng.
- Error message không tiết lộ tài nguyên thuộc người khác nếu chính sách che giấu.
- Response không trả một phần object trước khi từ chối.
- Metadata, pagination và count không rò rỉ dữ liệu ngoài scope.
- URL, log và correlation data không chứa bí mật.

Nếu yêu cầu có quy định về thời gian phản hồi hoặc chống dò đoán ID, kiểm tra timing theo phương pháp thống kê phù hợp. Một phép đo đơn lẻ không đủ để kết luận có side channel.

### Kiểm tra không có side effect

Sau khi authorization thất bại, xác minh:

- Không tạo hoặc sửa bản ghi.
- Không phát message nghiệp vụ.
- Không gọi gateway có tác động.
- Không thay đổi số dư, tồn kho hoặc trạng thái.
- Không tạo file export hoặc URL tải ngoài dự kiến.

Đây là phần quan trọng của expected result, không chỉ là kiểm tra mã HTTP.

## 14. Mẫu test case và ma trận truy vết

### Mẫu đặc tả chính sách truy cập

| Trường | Nội dung |
|---|---|
| Policy ID | Mã chính sách |
| Subject | Người dùng, service account hoặc nhóm |
| Role/Permission | Vai trò và quyền cần có |
| Action | Hành động cụ thể |
| Resource type | Loại tài nguyên |
| Resource scope | Owner, tenant, organization hoặc quan hệ |
| Context | Trạng thái, thời gian, thiết bị hoặc điều kiện bổ sung |
| Allow rule | Điều kiện cho phép |
| Deny rule | Điều kiện từ chối và mức ưu tiên |
| Failure response | Phản hồi theo API contract |
| Side effects | Tác động được phép hoặc bị cấm |

### Mẫu test case

~~~text
Test ID:
Tên:
Policy ID:
Requirement / Rule / Risk ID:

Subject:
- User ID:
- Roles:
- Permissions:
- Tenant / Organization:
- Account state:

Action:
Resource:
- Resource ID:
- Owner:
- Tenant / Organization:
- Resource state:

Context:
Preconditions:
Request:
1.
2.

Expected:
- Authorization decision: ALLOW / DENY
- HTTP/API response theo contract:
- Response fields được phép:
- Trạng thái dữ liệu:
- Side effects:
- Audit evidence:

Related test:
~~~

### Ma trận truy vết ví dụ

| Policy / Requirement | Rủi ro | Test ID | Bằng chứng |
|---|---|---|---|
| POLICY-INV-READ-01 | Truy cập hóa đơn ngoài tổ chức | TC-ACL-03 | Response bị từ chối; không lộ nội dung |
| POLICY-ORDER-OWNER-01 | Truy cập ngang đơn hàng | TC-ACL-09 | User A không đọc được đơn B |
| POLICY-ADMIN-01 | Leo thang quyền dọc | TC-ACL-10 | CUSTOMER không gọi được user.manage |
| POLICY-TENANT-01 | Truy cập chéo tenant | TC-ACL-11 | Không đọc, sửa hoặc export dữ liệu tenant khác |
| POLICY-FIELD-01 | Mass assignment | TC-ACL-12 | role, ownerId và tenantId không đổi |
| POLICY-REVOKE-01 | Quyền cũ còn hiệu lực | TC-ACL-13 | Request sau thu hồi bị xử lý theo thời hạn chính sách |

Các ID là ví dụ minh họa. Dự án cần dùng mã chính sách, test và risk thực tế.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra vai trò | Bỏ sót scope và quan hệ tài nguyên | Kiểm tra subject, action, resource và context |
| Chỉ kiểm tra giao diện ẩn nút | API vẫn có thể bị gọi trực tiếp | Gọi endpoint trực tiếp với nhiều danh tính |
| Chỉ dùng một người dùng trong fixture | Không phát hiện truy cập ngang | Tạo nhiều user và tài nguyên độc lập |
| Không tạo tenant thứ hai | Bỏ sót lỗi cách ly dữ liệu | Dùng ít nhất hai tenant trong test scope |
| Chỉ test GET | Bỏ sót sửa, xóa, export và side effect | Kiểm tra mọi hành động nhạy cảm |
| Chỉ kiểm tra HTTP status | Không phát hiện dữ liệu bị lộ hoặc cập nhật một phần | Kiểm tra body, storage, event và side effect |
| Cho client quyết định owner hoặc tenant | Có thể bị mass assignment | Kiểm tra trường nhạy cảm ở server boundary |
| Giả định ADMIN luôn toàn quyền | Bỏ sót giới hạn của quản trị viên | Đặc tả scope cho từng vai trò |
| Không test thu hồi quyền | Phiên cũ có thể giữ quyền ngoài chính sách | Kiểm tra phiên hiện tại, phiên mới và cache |
| Không xác định deny precedence | Kết quả phụ thuộc implementation | Viết rõ cách xử lý allow/deny xung đột |
| Chỉ test một bản ghi | Bỏ sót lọc danh sách và export | Kiểm tra list, search, pagination và file |
| Không kiểm tra side effect khi từ chối | Request bị deny nhưng vẫn thay đổi dữ liệu | Xác minh trạng thái và lời gọi ngoài |

## 16. Quy trình thiết kế test cho vai trò, quyền và phạm vi

1. **Đọc chính sách:** xác định nguồn yêu cầu, vai trò, quyền, scope và ngoại lệ.
2. **Tách chủ thể - hành động - tài nguyên:** ghi rõ ai làm gì trên đối tượng nào.
3. **Xác định mô hình:** RBAC, ABAC, ReBAC hoặc kết hợp.
4. **Viết điều kiện:** dùng biểu thức có ngoặc và xác định deny precedence.
5. **Lập ma trận:** bao phủ vai trò, hành động, resource owner và tenant.
6. **Tạo fixture đa chủ thể:** ít nhất hai user và hai phạm vi khi cần kiểm tra cách ly.
7. **Thiết kế test theo cấp:** function, object và field-level.
8. **Thêm biến thể trạng thái:** khóa, thu hồi quyền, hết hạn, thay đổi owner và trạng thái tài nguyên.
9. **Kiểm tra response và side effect:** xác minh không lộ dữ liệu hoặc thay đổi trái phép.
10. **Truy vết và duy trì:** liên kết Policy ID, Requirement ID, Risk ID, Test ID và defect.

## 17. Checklist trước khi hoàn tất

- [ ] Danh tính, vai trò, quyền, scope và thuộc tính được phân biệt rõ.
- [ ] Chính sách xác định chủ thể, hành động và tài nguyên.
- [ ] Mô hình RBAC, ABAC hoặc ReBAC được chọn theo quy tắc thực tế.
- [ ] Allow, deny và thứ tự ưu tiên được đặc tả.
- [ ] Ma trận vai trò - hành động - tài nguyên có cả trường hợp cho phép và từ chối.
- [ ] Có test function-level, object-level và field-level phù hợp.
- [ ] Có ít nhất hai chủ thể hoặc hai tenant để kiểm tra cách ly khi cần.
- [ ] Có test truy cập ngang và leo thang quyền dọc.
- [ ] Có test owner, chia sẻ, ủy quyền và quyền kế thừa nếu hệ thống hỗ trợ.
- [ ] Có test quyền bị thu hồi, hết hạn và tài nguyên đổi trạng thái.
- [ ] Request trực tiếp được kiểm tra, không phụ thuộc UI.
- [ ] Response không làm lộ dữ liệu ngoài scope.
- [ ] Từ chối không tạo side effect hoặc cập nhật một phần.
- [ ] Trường nhạy cảm chống mass assignment.
- [ ] List, search, pagination và export tuân thủ scope.
- [ ] Test liên kết với policy, requirement, risk và bằng chứng.

## Kết luận

Kiểm thử vai trò và quyền truy cập phải xác minh đồng thời danh tính, hành động và phạm vi tài nguyên. RBAC, ABAC và ReBAC cung cấp các cách biểu diễn chính sách; ma trận chủ thể - hành động - tài nguyên giúp chuyển chính sách thành test có hệ thống. Khi kiểm tra ở cấp chức năng, đối tượng và trường, đồng thời bao phủ truy cập ngang, leo thang quyền, tenant isolation, thu hồi quyền và side effect, bộ test có thể phát hiện những lỗi phân quyền mà chỉ kiểm tra vai trò hoặc mã phản hồi sẽ bỏ sót.
