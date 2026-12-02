# Permission check

## Mục tiêu bài học

Một ứng dụng có thể xác thực người dùng thành công nhưng vẫn cho phép họ xem hồ sơ của người khác, sửa tài nguyên ngoài phạm vi được giao hoặc gọi chức năng quản trị. Nguyên nhân thường nằm ở bước kiểm tra quyền: hệ thống nhận diện được chủ thể nhưng quyết định sai chủ thể đó được làm gì trên tài nguyên cụ thể.

Sau bài học, người học có thể:

- Phân biệt xác thực danh tính với kiểm tra quyền truy cập.
- Xác định đầy đủ chủ thể, hành động, tài nguyên và ngữ cảnh trước khi đưa ra quyết định.
- Thiết kế kiểm tra quyền nhất quán ở API, dịch vụ, tác vụ nền và lớp dữ liệu.
- Phát hiện lỗi thiếu kiểm tra ở cấp chức năng, đối tượng, thuộc tính và tenant.
- Xây dựng ca kiểm thử cho cả quyền được phép, quyền bị từ chối và các tình huống biên.

## 1. Permission check là gì?

**Permission check** là bước xác định một chủ thể có được phép thực hiện một hành động trên một tài nguyên trong một ngữ cảnh cụ thể hay không. Kết quả thường là cho phép hoặc từ chối. Quyết định phải dựa trên chính sách truy cập đã được tổ chức định nghĩa và trạng thái hiện tại của chủ thể, tài nguyên.

Ví dụ, người dùng đã đăng nhập vào hệ thống quản lý đơn hàng. Việc đăng nhập chỉ chứng minh hệ thống đã xác thực được tài khoản. Trước khi trả về một đơn hàng, ứng dụng vẫn phải kiểm tra người dùng có quyền xem đơn đó hay không, đơn hàng thuộc tenant nào, người dùng có vai trò phù hợp không và trạng thái đơn có cho phép thao tác được yêu cầu không.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Xác thực (authentication) | Chủ thể là ai? | Xác minh phiên đăng nhập hoặc token |
| Kiểm tra quyền (authorization) | Chủ thể được làm gì trên tài nguyên nào? | Người dùng được xem đơn hàng thuộc nhóm mình phụ trách |
| Quản lý phiên | Bằng chứng xác thực còn hiệu lực không? | Kiểm tra thời hạn, thu hồi và trạng thái phiên |
| Kiểm toán truy cập | Ai đã yêu cầu hành động nào và kết quả ra sao? | Ghi nhận yêu cầu sửa quyền được chấp nhận hoặc từ chối |

Một kiểm tra quyền đúng cần được thực hiện ở nơi thực thi hành động. Ẩn nút trên giao diện giúp trải nghiệm rõ ràng nhưng không bảo vệ API nếu endpoint vẫn chấp nhận yêu cầu trực tiếp. Tương tự, một gateway xác thực token không tự động chứng minh rằng dịch vụ phía sau đã kiểm tra quyền trên từng đối tượng.

## 2. Mô hình hóa quyết định truy cập

Trước khi viết điều kiện kiểm tra, hãy xác định bốn nhóm dữ liệu cơ bản:

1. **Chủ thể (subject):** người dùng, nhóm, service account, workload identity hoặc ứng dụng đang yêu cầu hành động.
2. **Hành động (action):** đọc, tạo, sửa, xóa, phê duyệt, xuất dữ liệu, cấp quyền hoặc thực hiện một thao tác nghiệp vụ.
3. **Tài nguyên (resource):** bản ghi, đơn hàng, tệp, dự án, chức năng, API, tenant hoặc tập hợp dữ liệu cần bảo vệ.
4. **Ngữ cảnh (context):** tenant, trạng thái tài nguyên, thời điểm, nguồn truy cập, mức xác thực, thiết bị, môi trường và các điều kiện nghiệp vụ liên quan.

Có thể biểu diễn một quyết định như sau:

```text
decision = authorize(subject, action, resource, context)
```

Ví dụ: `authorize(user-17, order.read, order-842, tenant-A)` cần kiểm tra người dùng có quyền đọc đơn hàng 842, đơn hàng có thuộc tenant A hay không và chính sách của vai trò hiện tại có cho phép hành động đó không.

Không nên dùng một thuộc tính đơn lẻ như `isAuthenticated=true` hoặc `role=admin` làm câu trả lời cho mọi yêu cầu. Một người dùng có thể là quản trị viên của một dự án nhưng không có quyền quản trị tenant khác. Một service account có thể đọc hàng đợi sự kiện nhưng không được phép thay đổi cấu hình định tuyến.

## 3. Các mô hình kiểm soát truy cập

Các mô hình có thể được sử dụng riêng hoặc kết hợp. Việc lựa chọn phụ thuộc vào cách tổ chức quyền và quan hệ giữa chủ thể với tài nguyên.

| Mô hình | Cách quyết định | Trường hợp phù hợp | Điểm cần chú ý |
|---|---|---|---|
| DAC – Discretionary Access Control | Chủ sở hữu tài nguyên cấp quyền cho chủ thể khác | Chia sẻ tệp hoặc tài liệu theo người dùng | Cần kiểm soát việc chia sẻ lại, quyền kế thừa và thu hồi |
| MAC – Mandatory Access Control | Chính sách tập trung dựa trên nhãn và mức phân loại | Môi trường có yêu cầu phân loại dữ liệu nghiêm ngặt | Nhãn và quy tắc phải được quản lý nhất quán |
| RBAC – Role-Based Access Control | Quyền gắn với vai trò; người dùng được gán vai trò | Hệ thống có nhóm chức năng tương đối ổn định | Vai trò quá rộng hoặc tích lũy nhiều vai trò có thể tạo quyền thừa |
| ABAC – Attribute-Based Access Control | Quyết định dựa trên thuộc tính của chủ thể, tài nguyên và ngữ cảnh | Quy tắc phụ thuộc tenant, phòng ban, độ nhạy hoặc điều kiện truy cập | Thuộc tính cần có nguồn đáng tin cậy, được cập nhật và kiểm tra |
| ReBAC – Relationship-Based Access Control | Quyền dựa trên quan hệ giữa chủ thể và tài nguyên | Tài liệu, dự án, nhóm cộng tác, quan hệ sở hữu hoặc quản lý | Phải xác minh quan hệ và cách kế thừa, tránh suy diễn quyền quá rộng |

Ví dụ RBAC có thể quy định vai trò `order-reader` được phép đọc đơn hàng. ABAC bổ sung điều kiện `resource.tenant_id == subject.tenant_id`. ReBAC có thể cho phép người quản lý dự án đọc các đơn hàng gắn với dự án mà họ phụ trách. Kết hợp các mô hình giúp biểu diễn chính sách nghiệp vụ chính xác hơn, nhưng cần tránh tạo quá nhiều quy tắc chồng chéo khó kiểm tra.

## 4. Kiểm tra quyền ở đúng cấp độ

Một yêu cầu có thể đi qua nhiều lớp kiểm tra. Mỗi lớp trả lời một câu hỏi khác nhau.

### 4.1. Cấp chức năng (function-level)

Kiểm tra chủ thể có được gọi chức năng hay endpoint hay không. Ví dụ, chỉ người có quyền `report.export` mới được gọi chức năng xuất báo cáo; chỉ nhóm vận hành được phép truy cập endpoint quản trị.

Không nên chỉ dựa vào tên route hoặc giao diện người dùng. Mọi đường gọi tới cùng một chức năng, bao gồm API cũ, endpoint nội bộ và tác vụ được gọi qua gateway, cần áp dụng chính sách tương đương.

### 4.2. Cấp đối tượng (object-level)

Kiểm tra chủ thể có quyền trên đúng bản ghi hoặc đối tượng được yêu cầu hay không. Ví dụ, quyền `order.read` không có nghĩa người dùng được đọc mọi đơn hàng trong hệ thống. Phải xác minh quyền trên đơn hàng có ID cụ thể.

Đây là điểm dễ phát sinh lỗi truy cập đối tượng trực tiếp không an toàn (BOLA/IDOR). ID khó đoán hoặc UUID không thay thế cho kiểm tra quyền. Kẻ gọi API có thể thay ID trong URL, query, payload hoặc tham số của thao tác hàng loạt.

### 4.3. Cấp thuộc tính (property-level)

Kiểm tra chủ thể được xem hoặc thay đổi trường dữ liệu nào. Một nhân viên có thể xem thông tin liên hệ của khách hàng nhưng không được đọc trường ghi chú nội bộ, thông tin thanh toán hoặc dữ liệu định danh nhạy cảm. Khi cập nhật, chỉ chấp nhận danh sách trường cho phép; không bind trực tiếp toàn bộ payload vào đối tượng miền nghiệp vụ.

Việc lọc dữ liệu ở đầu ra cũng quan trọng như kiểm tra quyền ghi. API nên xây dựng response theo các trường mà chủ thể được phép xem, thay vì trả toàn bộ đối tượng rồi trông chờ giao diện ẩn trường.

### 4.4. Cấp tenant và phạm vi dữ liệu

Với ứng dụng nhiều tenant, mỗi truy vấn và thao tác phải được giới hạn theo tenant đã được xác minh từ danh tính hoặc ngữ cảnh tin cậy. Không nhận `tenant_id` từ request rồi mặc nhiên coi đó là tenant hợp lệ. Nếu người dùng được phép làm việc với nhiều tenant, cần kiểm tra quan hệ thành viên và quyền chọn tenant ở mỗi yêu cầu.

Ràng buộc tenant nên được áp dụng xuyên suốt API, service, truy vấn dữ liệu, cache, tác vụ nền, tệp đính kèm, export và báo cáo. Một truy vấn đọc đúng tenant nhưng cache dùng khóa thiếu tenant vẫn có thể làm lộ dữ liệu giữa các khách hàng.

## 5. Đặt kiểm tra tại điểm thực thi

Một thiết kế tốt có thể có nhiều lớp kiểm tra, nhưng quyết định cuối cùng phải được thực thi ở thành phần có quyền truy cập tài nguyên hoặc thực hiện hành động.

- **Giao diện:** ẩn hoặc vô hiệu hóa thao tác không được phép để tránh gây nhầm lẫn. Đây chỉ là hỗ trợ trải nghiệm.
- **API gateway:** xác minh token, giới hạn route, scope tổng quát, quota và chính sách biên.
- **Ứng dụng hoặc service:** kiểm tra quyền chức năng, quyền trên đối tượng, thuộc tính và tenant trước khi thực hiện hành động.
- **Lớp dữ liệu:** giới hạn truy vấn theo tenant hoặc chủ sở hữu; có thể dùng row-level security như một lớp bảo vệ bổ sung.
- **Worker và tác vụ nền:** kiểm tra danh tính dịch vụ, nguồn tạo tác vụ, phạm vi tài nguyên và quyền tại thời điểm thực thi.

Không chuyển một quyết định quyền đã cũ qua hàng đợi rồi mặc nhiên tin rằng nó còn hợp lệ khi worker xử lý. Tài khoản người dùng có thể bị thu hồi quyền giữa lúc tạo tác vụ và lúc thực thi. Worker cần xác minh danh tính dịch vụ và các điều kiện nghiệp vụ phù hợp, đồng thời lưu dấu vết chủ thể khởi tạo.

## 6. Quy trình kiểm tra quyền trong một yêu cầu

Một luồng xử lý có thể gồm các bước:

1. Xác minh token hoặc phiên và tạo ngữ cảnh chủ thể đáng tin cậy.
2. Xác định hành động cụ thể mà yêu cầu muốn thực hiện.
3. Tải tài nguyên từ phạm vi dữ liệu hợp lệ, tránh tìm kiếm toàn cục trước rồi mới lọc ở giao diện.
4. Xác định tenant, quan hệ sở hữu, vai trò và thuộc tính cần thiết từ nguồn đáng tin cậy.
5. Đánh giá chính sách; nếu thiếu thông tin quan trọng hoặc dịch vụ chính sách không sẵn sàng, từ chối theo chế độ an toàn.
6. Thực hiện hành động sau khi kiểm tra thành công, trong cùng ranh giới giao dịch phù hợp để tránh trạng thái thay đổi giữa kiểm tra và sử dụng.
7. Ghi log quyết định ở mức cần thiết, bao gồm chủ thể, hành động, tài nguyên, kết quả và mã tương quan.

Ví dụ pseudocode:

```typescript
async function readOrder(request, principal) {
  const order = await orders.findById(request.params.orderId);
  if (!order) {
    return notFound();
  }

  const context = {
    tenantId: principal.activeTenantId,
    authenticationLevel: principal.authenticationLevel
  };

  const allowed = await policy.authorize({
    subject: principal,
    action: "order.read",
    resource: order,
    context
  });

  if (!allowed) {
    return forbidden();
  }

  return orderPresenter.forPrincipal(order, principal);
}
```

Đoạn mã chỉ minh họa luồng. Trong ứng dụng nhiều tenant, truy vấn lấy đối tượng nên được giới hạn tenant ngay từ đầu hoặc kết hợp kiểm tra tenant rõ ràng trước khi trả dữ liệu. `orderPresenter` cũng cần lọc thuộc tính theo quyền. Không dùng mã trạng thái hoặc cách trả lỗi để tiết lộ sự tồn tại của tài nguyên ngoài phạm vi.

Ví dụ truy vấn giới hạn tenant:

```sql
SELECT order_id, status, created_at, total
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :trusted_tenant_id;
```

`trusted_tenant_id` phải lấy từ ngữ cảnh đã xác minh và chính sách thành viên, không lấy trực tiếp từ một trường request chưa được kiểm tra.

## 7. Chính sách mặc định và cách xử lý lỗi

Một nguyên tắc quan trọng là **deny by default**: chỉ cho phép hành động khi có quy tắc rõ ràng cho phép. Nếu không tìm thấy chính sách, không đọc được thuộc tính cần thiết, quan hệ không xác định hoặc dịch vụ quyết định quyền gặp lỗi, hệ thống cần từ chối an toàn và ghi nhận lý do kỹ thuật phù hợp.

Phân biệt các trường hợp:

- **Allow:** chính sách cho phép hành động và mọi điều kiện bắt buộc đã được thỏa mãn.
- **Deny:** có quy tắc từ chối hoặc chủ thể không đáp ứng điều kiện.
- **Indeterminate/error:** không thể đưa ra quyết định do thiếu dữ liệu hoặc lỗi dịch vụ; cần xử lý như từ chối đối với thao tác được bảo vệ.

Nếu có quy tắc cho phép và từ chối cùng áp dụng, cần định nghĩa thứ tự ưu tiên nhất quán. Một cách thường dùng là quy tắc từ chối rõ ràng có ưu tiên cao hơn, nhưng hệ thống phải ghi lại và kiểm thử cách đánh giá thực tế. Không để kết quả phụ thuộc vào thứ tự ngẫu nhiên của danh sách policy.

Không nên để lỗi kiểm tra quyền biến thành cho phép mặc định. Ví dụ, nếu policy service timeout mà ứng dụng tiếp tục xử lý vì “không nhận được lệnh từ chối”, đó là lỗi fail-open. Với thao tác nhạy cảm như xuất dữ liệu, cấp quyền hoặc xóa tài nguyên, lỗi kiểm tra phải ngăn hành động cho tới khi có thể đánh giá lại.

## 8. Những tình huống dễ làm sai lệch quyết định

### 8.1. Quyền kế thừa và tích lũy vai trò

Một người dùng có thể nhận quyền từ vai trò trực tiếp, nhóm, dự án, tenant hoặc nhóm cha. Cần xác định cách kết hợp quyền, cách xử lý xung đột và thời điểm cập nhật khi người dùng rời nhóm. Việc chỉ kiểm tra một role trực tiếp có thể bỏ sót quyền thừa được kế thừa.

### 8.2. Thay đổi trạng thái tài nguyên

Quyền có thể phụ thuộc trạng thái. Người tạo bản nháp được sửa trước khi gửi duyệt; sau khi phê duyệt, chỉ một nhóm khác được thay đổi. Kiểm tra quyền phải kết hợp trạng thái nghiệp vụ và thực hiện chuyển trạng thái theo quy tắc được định nghĩa.

### 8.3. Race condition và TOCTOU

Nếu kiểm tra quyền rồi chờ lâu mới thực hiện hành động, trạng thái sở hữu hoặc quyền có thể đã thay đổi. Với thao tác nhạy cảm, nên kiểm tra và cập nhật trong cùng giao dịch hoặc dùng điều kiện phiên bản để phát hiện thay đổi đồng thời. Không dựa vào bản sao đối tượng cũ khi quyền đã bị thu hồi.

### 8.4. Cache và phiên bản policy

Cache quyết định quyền có thể tăng hiệu năng nhưng gây rủi ro nếu khóa cache thiếu subject, action, resource, tenant hoặc phiên bản policy. Khi quyền bị thu hồi, cache cũ có thể tiếp tục cho phép truy cập. Cần đặt TTL phù hợp, cơ chế vô hiệu hóa và kiểm thử hành vi sau thay đổi quyền.

### 8.5. Danh tính dịch vụ và tác vụ thay mặt người dùng

Một service account có quyền rộng có thể trở thành confused deputy nếu nhận yêu cầu từ người dùng rồi sử dụng quyền của chính nó mà không kiểm tra quyền của người gọi. Dịch vụ cần phân biệt quyền của workload với quyền mà người dùng đã ủy quyền, giới hạn phạm vi token và truyền ngữ cảnh chủ thể theo cách có thể xác minh.

## 9. Ví dụ: kiểm tra quyền cập nhật đơn hàng

Một hệ thống bán hàng có ba vai trò: nhân viên bán hàng, quản lý cửa hàng và quản trị viên nền tảng. Nhân viên bán hàng được xem và cập nhật một số trường của đơn hàng do cửa hàng mình phụ trách. Quản lý cửa hàng được phê duyệt hủy đơn trong phạm vi cửa hàng. Quản trị viên nền tảng quản lý cấu hình hệ thống nhưng không mặc nhiên có quyền xem toàn bộ dữ liệu khách hàng.

Một yêu cầu `PATCH /orders/{id}` cần kiểm tra:

1. Token còn hiệu lực và danh tính đã được xác minh.
2. Chủ thể có quyền `order.update` theo vai trò hoặc quan hệ công việc.
3. Đơn hàng thuộc tenant và cửa hàng mà chủ thể được phép truy cập.
4. Các trường được sửa nằm trong danh sách cho phép của vai trò; trường như `tenant_id`, `approved_by`, `payment_state` không thể bị thay đổi tùy ý.
5. Trạng thái đơn hàng cho phép chuyển đổi được yêu cầu.
6. Nếu thay đổi là phê duyệt hoặc hủy, chủ thể đáp ứng điều kiện bổ sung và có thể cần xác thực tăng cường.
7. Kết quả được ghi audit với ID đơn hàng, hành động, chủ thể, kết quả và mã yêu cầu; tránh ghi nội dung nhạy cảm không cần thiết.

Các ca thử nghiệm cần bao gồm nhân viên sửa đơn của chính cửa hàng, nhân viên thử sửa đơn cửa hàng khác, quản lý phê duyệt trong phạm vi, quản lý phê duyệt ngoài phạm vi, người dùng sửa trường bị cấm và người dùng gửi yêu cầu sau khi quyền bị thu hồi.

## 10. Kiểm thử permission check

Kiểm thử cần xác minh cả trường hợp được phép và bị từ chối. Đừng chỉ kiểm tra một tài khoản quản trị có thể thao tác thành công.

| Nhóm kiểm thử | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Không xác thực | Gọi endpoint cần đăng nhập mà không có phiên hoặc token | Từ chối; không trả dữ liệu bảo vệ |
| Chức năng | Người dùng thường gọi endpoint quản trị | Từ chối |
| Đối tượng | Người dùng thay ID sang tài nguyên của người khác | Từ chối hoặc trả kết quả không tiết lộ tài nguyên ngoài phạm vi |
| Thuộc tính | Gửi thêm trường không được phép sửa | Trường bị loại bỏ hoặc yêu cầu bị từ chối theo chính sách |
| Tenant | Người dùng đổi tenant ID trong request | Chỉ truy cập tenant đã được xác minh và được cấp quyền |
| Vai trò kế thừa | Người dùng có quyền qua nhóm hoặc dự án | Kết quả đúng với chính sách kế thừa đã định nghĩa |
| Thu hồi quyền | Thu hồi role hoặc quan hệ rồi gửi lại yêu cầu | Yêu cầu mới bị từ chối theo thời hạn hiệu lực đã công bố |
| Lỗi policy | Policy service timeout hoặc thiếu thuộc tính bắt buộc | Từ chối an toàn; có log vận hành |
| Cache | Thay đổi quyền khi quyết định cũ đang được cache | Cache được vô hiệu hóa hoặc hết hiệu lực đúng thời hạn |
| Tác vụ nền | Worker xử lý tác vụ sau khi quyền người khởi tạo thay đổi | Xử lý theo chính sách được định nghĩa tại thời điểm thực thi |
| Truy cập hàng loạt | Export, search, report hoặc bulk update | Mọi bản ghi trong tập kết quả đều nằm trong phạm vi quyền |

Có thể dùng ma trận chủ thể – hành động – tài nguyên – ngữ cảnh để sinh ca kiểm thử. Mỗi quy tắc quan trọng nên có ít nhất một ca cho phép, một ca từ chối và một ca biên. Với ứng dụng nhiều tenant, luôn có dữ liệu kiểm thử ở hai tenant khác nhau để phát hiện truy cập chéo.

Ví dụ ma trận rút gọn:

| Chủ thể | Hành động | Tài nguyên | Ngữ cảnh | Kết quả |
|---|---|---|---|---|
| Nhân viên cửa hàng A | `order.read` | Đơn hàng A-10 | Tenant A | Allow |
| Nhân viên cửa hàng A | `order.read` | Đơn hàng B-20 | Tenant B | Deny |
| Quản lý cửa hàng A | `order.cancel` | Đơn hàng A-10 | Đơn ở trạng thái cho phép hủy | Allow |
| Quản lý cửa hàng A | `order.cancel` | Đơn hàng B-20 | Tenant B | Deny |
| Nhân viên cửa hàng A | `order.approve` | Đơn hàng A-10 | Không có quyền phê duyệt | Deny |

## 11. Ghi log và giám sát quyết định quyền

Log authorization giúp điều tra việc lạm dụng quyền và phát hiện lỗi chính sách. Tùy độ nhạy và tải hệ thống, nên ghi các trường tối thiểu:

- Thời điểm và mã tương quan của yêu cầu.
- ID chủ thể hoặc danh tính workload theo định danh nội bộ.
- Hành động và loại tài nguyên; dùng ID tài nguyên khi cần truy vết.
- Tenant hoặc phạm vi truy cập liên quan.
- Kết quả allow/deny/error và mã quy tắc hoặc lý do ở mức an toàn.
- Phiên bản policy và thành phần thực thi quyết định.

Không ghi access token, mật khẩu, session cookie, secret hoặc toàn bộ dữ liệu tài nguyên vào log. Hạn chế quyền đọc log và bảo vệ tính toàn vẹn của dữ liệu kiểm toán. Theo dõi các dấu hiệu như nhiều lần bị từ chối trên nhiều tài nguyên, thay đổi role bất thường, truy cập chéo tenant, export số lượng lớn và lỗi policy tăng đột biến.

## 12. Mẫu chính sách minh họa

Ví dụ YAML dưới đây mô tả một quy tắc đơn giản cho thao tác đọc đơn hàng. Đây là dữ liệu minh họa; cấu trúc thực tế cần theo engine chính sách của hệ thống.

```yaml
policy_id: order-read-same-tenant
action: order.read
resource_type: order
effect: allow
conditions:
  - subject.authenticated == true
  - subject.status == active
  - subject.tenant_id == resource.tenant_id
  - subject.permissions contains order.read
default_effect: deny
audit:
  log_decision: true
  include:
    - subject_id
    - action
    - resource_id
    - tenant_id
    - decision
    - policy_id
```

Quy tắc này chỉ là một phần của chính sách hoàn chỉnh. Hệ thống vẫn cần xác minh nguồn của `tenant_id`, cách tính `permissions`, trạng thái tài khoản, quyền theo đối tượng, lọc thuộc tính đầu ra và cách xử lý lỗi khi không thể đánh giá điều kiện.

## 13. Checklist rà soát

Trước khi đưa một chức năng hoặc API vào vận hành, hãy xác nhận:

- [ ] Đã xác định chủ thể, hành động, tài nguyên và ngữ cảnh cần thiết.
- [ ] Xác thực và authorization được tách biệt; đăng nhập thành công không tự động cấp quyền.
- [ ] Có kiểm tra quyền ở cấp chức năng, đối tượng, thuộc tính và tenant khi phù hợp.
- [ ] Quyền được lấy từ nguồn đáng tin cậy; không tin role, owner hoặc tenant ID do client tự khai báo.
- [ ] Chính sách có mặc định từ chối và xử lý lỗi theo chế độ an toàn.
- [ ] Mọi đường gọi, bao gồm API cũ, tác vụ nền và thao tác hàng loạt, đều được bảo vệ.
- [ ] Quyền kế thừa, quan hệ, xung đột và thu hồi được định nghĩa rõ.
- [ ] Cache và giao dịch không cho phép dùng quyết định quyền đã lỗi thời.
- [ ] Truy vấn dữ liệu và cache được giới hạn theo tenant hoặc phạm vi tương ứng.
- [ ] Có kiểm thử allow, deny, truy cập chéo đối tượng, chéo tenant và tình huống biên.
- [ ] Log quyết định đủ để điều tra nhưng không chứa bí mật hoặc dữ liệu thừa.
- [ ] Có chủ sở hữu chính sách, quy trình rà soát và bằng chứng xác minh định kỳ.

## 14. Kết luận

Permission check bảo đảm một danh tính chỉ thực hiện được hành động phù hợp trên tài nguyên thuộc phạm vi được cấp. Kiểm tra cần xét đồng thời chủ thể, hành động, tài nguyên và ngữ cảnh; bao phủ chức năng, đối tượng, thuộc tính và tenant; được thực thi ở phía server và các thành phần thực hiện hành động. Chính sách mặc định từ chối, kiểm thử cả allow lẫn deny, xử lý quyền kế thừa và thu hồi, cùng log quyết định có kiểm soát giúp giảm nguy cơ truy cập trái phép và duy trì ranh giới tin cậy của hệ thống.
