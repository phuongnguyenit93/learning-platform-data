# Quyền thuộc tính người dùng và giới hạn tự gán đặc quyền

## Mục tiêu và phạm vi

Một thuộc tính như tên hiển thị có thể cho người dùng tự sửa. Một thuộc tính như `tenant_id`, trạng thái nhân viên hoặc mức quyền quản trị cần có nguồn cấp đáng tin cậy. Nếu hai nhóm dữ liệu này được quản lý như nhau, chức năng cập nhật hồ sơ có thể trở thành đường tự nâng quyền.

Trong chương **Bảo vệ sản xuất**, bài học này giúp bạn:

- Phân biệt dữ liệu hồ sơ, dữ liệu định danh và dữ liệu ảnh hưởng phân quyền.
- Cấu hình quyền xem/sửa của User Profile theo ngữ cảnh người dùng và quản trị.
- Hạn chế thuộc tính chưa khai báo, mapper và các đường cập nhật gián tiếp qua backend, LDAP hoặc IdP.
- Ngăn người dùng tự đổi tenant, gán role, vào group đặc quyền hoặc khai báo trạng thái được hưởng quyền.
- Kiểm chứng cả giá trị lưu, claim phát hành và quyền thực tế của API sau thay đổi.

Ví dụ dùng Keycloak cho nền tảng học tập đa tenant, gồm học viên, giảng viên, nhân viên hỗ trợ và quản trị viên. Các nguyên tắc áp dụng cho bảo mật chung, không phụ thuộc ngôn ngữ hoặc framework của ứng dụng. Các tên thuộc tính và payload dưới đây là minh họa.

## 1. Thuộc tính không tự động là quyền, nhưng có thể trở thành đầu vào cấp quyền

### 1.1. Phân loại theo tác động

| Nhóm dữ liệu | Ví dụ | Nguồn cập nhật phù hợp |
|---|---|---|
| Tùy chọn hồ sơ | Tên hiển thị, ngôn ngữ, múi giờ | Người dùng tự sửa với giới hạn định dạng và kích thước |
| Định danh/liên hệ | Email, username, số điện thoại | Theo chính sách xác minh và liên kết tài khoản |
| Quan hệ tổ chức | Mã nhân viên, tenant, đơn vị chính thức | Hệ thống nhân sự, quản trị hoặc quy trình phê duyệt đáng tin |
| Quyền truy cập | Role, group, entitlement, phạm vi quản trị | Chức năng cấp quyền được ủy quyền rõ ràng |
| Trạng thái nghiệp vụ có ảnh hưởng quyền | Gói thuê bao, trạng thái đã xác minh giảng viên | Dịch vụ nghiệp vụ sở hữu dữ liệu, không lấy từ tự khai |
| Dữ liệu nhạy cảm | Hồ sơ kiểm duyệt, ghi chú nội bộ | Chỉ người và hệ thống có mục đích/quyền phù hợp |

Không đánh giá rủi ro chỉ từ tên trường. `department` có vẻ là dữ liệu hồ sơ, nhưng trở thành dữ liệu phân quyền nếu API cho phép duyệt chi phí khi `department=finance`. Một khi dữ liệu được dùng để cấp quyền, phải bảo vệ nguồn tạo và mọi đường sửa dữ liệu đó.

### 1.2. Đường nâng quyền gián tiếp

Ví dụ thiết kế lỗi:

```text
Người dùng tự sửa thuộc tính access_level = admin
    -> protocol mapper đưa access_level vào access token
    -> API thấy access_level = admin và cho phép quản trị
```

Token có thể được Keycloak ký hoàn toàn hợp lệ. Lỗi nằm ở nguồn dữ liệu dùng để tạo claim, không cần kẻ tấn công sửa trực tiếp chữ ký JWT.

Một ví dụ khác:

```text
Người dùng tự sửa department = teaching
    -> job đồng bộ thêm người dùng vào group instructors
    -> group mang role sửa điểm
    -> người dùng có quyền mới
```

Đổi tên thuộc tính `department` thành một tên khó đoán không giải quyết được vấn đề. Cần chặn tự sửa hoặc thay cách suy ra quyền từ dữ liệu không đáng tin.

### 1.3. Role thực và thuộc tính có tên giống role

Một user attribute tên `roles`, `is_admin` hoặc `groups` không tự trở thành role mapping hay membership chuẩn của Keycloak. Tuy nhiên, mapper, extension hoặc ứng dụng có thể diễn giải nó thành quyền.

Ngược lại, role thật có thể đến từ nhiều đường: gán trực tiếp, group, composite role, mapper hoặc tích hợp được cấu hình. Kiểm kê quyền hiệu lực cần xét các đường đó, không chỉ nhìn một field trong trang hồ sơ.

## 2. Vẽ nguồn tin cậy từ lúc nhập đến lúc sử dụng

```mermaid
flowchart LR
    U[Tự phục vụ hồ sơ] --> P[User Profile và kiểm tra server]
    A[Quản trị / provisioning] --> P
    E[LDAP / IdP ngoài] --> S[Mapper và chính sách nguồn]
    P --> D[Dữ liệu người dùng]
    S --> D
    D --> M[Protocol mapper / logic cấp quyền]
    M --> T[Token / assertion / entitlement]
    T --> R[API kiểm tra quyền tài nguyên]
```

Với mỗi thuộc tính ảnh hưởng quyền, cần trả lời:

1. Hệ thống nào sở hữu ý nghĩa và giá trị của nó?
2. Ai có thể tạo, sửa hoặc xóa giá trị ở nguồn đó?
3. Giá trị có được người dùng kiểm soát gián tiếp không?
4. Mapper nào đưa nó vào token hoặc dùng để cấp group/role?
5. API nào tin nó và còn kiểm tra điều kiện gì khác?
6. Khi giá trị sai đã được phát hành, sửa và thu hồi hiệu lực bằng cách nào?

Một claim nhận qua kết nối HTTPS chỉ chứng minh dữ liệu tới từ endpoint đang được xác minh. Nó không chứng minh người dùng không tự sửa được claim đó tại IdP ngoài. Nguồn tin cậy phải bao gồm cả quyền thay đổi dữ liệu ở phía nguồn.

## 3. User Profile của Keycloak: quyền theo ngữ cảnh

### 3.1. Cấu hình theo realm

Trong **Realm settings → User profile**, quản lý thuộc tính được khai báo và quyền của chúng. User Profile được dùng ở các ngữ cảnh như đăng ký, cập nhật/review hồ sơ, Account Console và quản trị. Quyền `view`/`edit` dùng các giá trị `user` và `admin` để mô tả ngữ cảnh tương ứng. Xem [Keycloak: Managing user attributes](https://www.keycloak.org/docs/latest/server_admin/).

`admin` trong cấu hình thuộc tính không phải một role nghiệp vụ tùy ý tên `admin`. Nó chỉ ngữ cảnh quản trị. Ai được vào ngữ cảnh đó còn phụ thuộc quyền Admin API/Console và cách ứng dụng trung gian sử dụng chúng.

Không điền tên role như `teacher` hoặc `support-agent` vào `permissions.edit` rồi cho rằng đã tạo chính sách chỉnh sửa theo role. Nếu cần phân quyền chi tiết hơn, thiết kế theo khả năng quản trị được phiên bản hỗ trợ hoặc một dịch vụ nghiệp vụ có kiểm soát rõ ràng.

### 3.2. Ví dụ thuộc tính tự phục vụ

Một mục thuộc tính minh họa trong cấu hình User Profile:

```json
{
  "name": "preferred_display_name",
  "displayName": "Tên hiển thị",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin", "user"]
  },
  "validations": {
    "length": {
      "min": 1,
      "max": 80
    }
  }
}
```

Người dùng được tự sửa trường này theo chính sách minh họa. Ứng dụng vẫn cần xử lý đầu ra an toàn khi hiển thị tên; quyền chỉnh sửa không có nghĩa nội dung có thể được chèn trực tiếp vào HTML hoặc câu lệnh.

### 3.3. Ví dụ thuộc tính dùng cho tenant

```json
{
  "name": "tenant_id",
  "displayName": "Đơn vị quản lý",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "validations": {
    "length": {
      "min": 1,
      "max": 64
    }
  }
}
```

Đây là một **mục thuộc tính**, cần được tích hợp vào cấu hình hiện tại của realm. Không thay toàn bộ cấu hình User Profile bằng riêng ví dụ này; phải giữ các thuộc tính chuẩn và chính sách đang cần thiết.

Chỉ quản trị được sửa `tenant_id` theo chính sách trên. Điều đó không có nghĩa mọi người có quyền gọi một backend hồ sơ đều phải được backend chuyển tiếp qua Admin API. Đường trung gian phải tự áp dụng đúng phạm vi tự phục vụ, như phần sau phân tích.

Giới hạn độ dài chỉ kiểm tra hình thức. Nó không chứng minh tenant tồn tại, người dùng thuộc tenant đó hoặc quản trị viên hiện tại có quyền chuyển người sang tenant khác. Những điều kiện nghiệp vụ này cần được kiểm tra ở quy trình sở hữu chúng.

### 3.4. Quyền xem khác quyền xuất claim

Nếu một thuộc tính chỉ cho `admin` xem trong hồ sơ, đừng mặc định nó sẽ biến mất khỏi access token, ID token, UserInfo hoặc SAML assertion. Quyền quản lý hồ sơ và cấu hình xuất dữ liệu qua protocol mapper là các lớp cần kiểm tra riêng.

Ngược lại, người dùng có thể được xem tenant hiện tại để hiểu phạm vi tài khoản mà vẫn không được sửa. Tính nhạy cảm và tính ảnh hưởng quyền không đồng nhất: một mã tenant công khai vẫn phải chống sửa trái phép.

## 4. Hạn chế thuộc tính chưa khai báo

### 4.1. Managed và unmanaged attributes

Managed attribute là thuộc tính nằm trong schema User Profile. Unmanaged attribute không được khai báo ở đó. Keycloak có các chính sách như `Disabled`, `Enabled`, `Admin can view` và `Admin can edit`; quyền xử lý khác nhau theo ngữ cảnh. Cấu hình chặt giúp tránh người dùng đưa vào những field ngoài dự kiến. Xem phần managed/unmanaged attributes trong [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Với production, nên ưu tiên khai báo rõ những trường cần dùng và chọn chính sách unmanaged hạn chế phù hợp hệ thống. Không bật `Enabled` trên diện rộng chỉ để một form tùy chỉnh hết lỗi mà chưa hiểu thuộc tính nào được mở thêm.

### 4.2. Không suy rằng khóa unmanaged đã làm sạch dữ liệu cũ

Có thể trước đây một người dùng đã có thuộc tính `access_level=admin`. Thay chính sách hôm nay không bảo đảm mọi giá trị lịch sử đã bị xóa khỏi nơi lưu, mapper hoặc bản sao ở ứng dụng.

Cần kiểm kê những thuộc tính ảnh hưởng quyền đã tồn tại, nguồn của chúng và cách chúng được dùng. Nếu phát hiện dữ liệu không đáng tin, tách việc khóa đường ghi mới khỏi việc làm sạch trạng thái cũ. Đừng chạy một thao tác xóa hàng loạt không biết còn tích hợp nào phụ thuộc; chuẩn bị kế hoạch thay thế và xác minh quyền sau sửa.

### 4.3. Trường không xuất hiện trên giao diện vẫn phải được bảo vệ

Ẩn input, đặt HTML `readonly`, bỏ một tab trong theme hoặc dùng annotation hiển thị không tạo kiểm soát quyền ở server. Người dùng có thể gửi request khác giao diện.

Cần thử trực tiếp đường xử lý được ứng dụng cung cấp bằng tài khoản thử: thêm field lạ, sửa field cấm, thay mảng nhiều giá trị hoặc xóa giá trị bắt buộc. Kết quả quan trọng là **trạng thái không thay đổi trái phép**, không chỉ một thông báo trong UI.

## 5. Backend tự phục vụ không được trở thành đại diện quản trị toàn quyền

### 5.1. Lỗi mass assignment

Giả sử portal có endpoint cập nhật hồ sơ. Backend giữ service account được phép quản lý người dùng tại Keycloak. Cách xử lý nguy hiểm:

```text
Nhận JSON của người dùng
    -> sao chép toàn bộ field vào request quản trị
    -> gọi Admin API bằng service account
```

Payload minh họa mà một bài kiểm tra có thể gửi:

```json
{
  "firstName": "An",
  "attributes": {
    "preferred_display_name": ["An"],
    "tenant_id": ["academy-b"],
    "access_level": ["administrator"]
  }
}
```

Người dùng chỉ nên sửa tên hiển thị, nhưng backend đã biến đầu vào tự phục vụ thành thao tác quản trị. Thuộc tính `tenant_id` cho phép ngữ cảnh admin sửa có thể được cập nhật đúng như cấu hình, trong khi người gọi thực tế không được phép làm việc đó.

Đây là vấn đề mass assignment và phân quyền của ứng dụng trung gian. Nguyên tắc dùng danh sách trường cho phép và đối tượng cập nhật có phạm vi được trình bày trong [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).

### 5.2. Cách xử lý an toàn hơn

Mã giả cho đường tự phục vụ:

```text
update_my_profile(request, verified_identity):
    require authenticated identity from expected issuer
    target = resolve_current_user_from_verified_identity(verified_identity)

    allowed = {"firstName", "lastName", "preferred_display_name", "locale"}
    require request contains only fields allowed by this operation

    changes = build_explicit_update(request, allowed)
    validate_format_size_and_business_rules(changes)
    require no change to tenant, roles, groups or verified state

    execute_only_the_intended_update(target, changes)
    record_audit(actor = verified_identity, target, changed_field_names)
```

Danh sách trường trên là ví dụ, phải thống nhất với User Profile của realm. Một trường được phép sửa trong bài học không tự động là trường nên mở ở mọi hệ thống.

Không lấy user ID đích từ body rồi tin nó là người dùng hiện tại. Với đường “hồ sơ của tôi”, xác định đích từ danh tính đã xác minh. Trong hệ thống nhiều issuer/realm, giữ đúng ngữ cảnh issuer và subject, tránh định danh chỉ bằng email hoặc username có thể trùng/thay đổi.

Nếu phải dùng Admin API, cấp service account quyền tối thiểu và giới hạn endpoint của backend. Không cấp credential đó cho trình duyệt. Tách endpoint tự phục vụ khỏi endpoint quản trị, cùng kiểm tra actor, đối tượng và hành động ở phía server.

### 5.3. Update một phần và xung đột dữ liệu

Một số đường cập nhật có thể mang toàn bộ tập thuộc tính thay vì bản vá từng field. Backend đọc hồ sơ, sửa tên rồi ghi cả tập cũ có thể vô tình ghi đè một thay đổi tenant vừa được quản trị phê duyệt.

Cần hiểu ngữ nghĩa API phiên bản đang dùng: phần nào bị thay thế, field vắng mặt có nghĩa gì và cách xử lý xung đột. Không tự giả định có ETag, transaction hoặc kiểm tra phiên bản nếu API không cung cấp.

Giữ danh sách trường rõ, kiểm soát dữ liệu được gửi và thử cập nhật đồng thời trong môi trường đại diện. Audit cần ghi actor thật, không chỉ tên service account đã thực hiện cuộc gọi cuối cùng.

## 6. Protocol mapper và client scope là một phần của ranh giới quyền

### 6.1. Đừng để claim đáng tin lấy từ trường người dùng tự khai

Protocol mapper có thể đưa thuộc tính hoặc role mapping vào token/assertion; xem [Keycloak: Protocol Mappers](https://www.keycloak.org/admin-api/protocol-mappers). Vì vậy, cần rà soát mapper cùng quyền ghi nguồn dữ liệu, không xem hai việc này tách biệt.

| Đường dữ liệu | Rủi ro | Hướng thiết kế |
|---|---|---|
| `preferred_display_name` → claim hiển thị | Nội dung do người dùng kiểm soát | Chỉ dùng để hiển thị, xử lý đầu ra an toàn |
| Thuộc tính tự sửa → `is_admin` | Tự nâng quyền trong ứng dụng | Bỏ ánh xạ quyền từ nguồn đó; dùng quyền được quản lý |
| `tenant_id` đã được cấp qua onboarding tin cậy → claim tenant | Phụ thuộc toàn bộ quy trình ghi và chuyển tenant | Khóa tự sửa, kiểm tra tenant/quyền tại API |
| Nhóm/role được quản lý → role claim | Cấp nhầm hoặc thừa qua group/composite | Kiểm kê membership, quyền cấp và client scope |
| Thuộc tính riêng tư → token gửi nhiều client | Rò rỉ dữ liệu | Chỉ xuất dữ liệu cần thiết cho đúng mục đích |

Không để tên claim trùng hoặc xung đột với các claim bảo mật mà ứng dụng đang tin. Quản lý rõ đường tạo `iss`, `sub`, `aud`, role và các claim phân quyền; không dùng một “mapper tất cả thuộc tính” như cách tiện lợi để mở rộng hồ sơ.

### 6.2. Scope không hợp thức hóa nguồn dữ liệu

Một client yêu cầu scope `profile` hoặc một scope tùy chỉnh không làm dữ liệu trong đó đáng tin để cấp quyền. Scope quyết định dữ liệu/quyền được yêu cầu theo giao thức và cấu hình; nó không chứng minh ai có quyền sửa nguồn claim.

Nếu mọi client đều được cấp một scope chứa thuộc tính nhạy cảm, một dữ liệu vốn chỉ cần cho backoffice có thể tới ứng dụng học viên. Tách nhu cầu nhận dữ liệu với nhu cầu dùng nó để phân quyền và kiểm tra cả hai.

### 6.3. Bảo vệ người được sửa mapper

Người không được cấp role quản trị trực tiếp vẫn có thể tạo ảnh hưởng lớn nếu được phép chỉnh mapper, client scope, group hoặc logic đồng bộ. Ví dụ mapper hardcode claim đặc quyền có thể khiến API tin người dùng có quyền.

Vì vậy, quyền chỉnh client/mapper và quyền quản lý role phải được đánh giá cùng nhau. Khả năng ủy quyền quản trị thay đổi theo phiên bản Keycloak; không giả định một quyền tên “manage client” chỉ cho sửa những trường vô hại. Cần thử đúng phạm vi quyền được cấp bằng tài khoản đại diện.

## 7. LDAP, IdP và provisioning: dữ liệu ngoài không mặc nhiên có thẩm quyền

### 7.1. LDAP read-only tại Keycloak chưa đủ

Giả sử Keycloak không cho sửa `department` và LDAP mapper chỉ đọc. Nếu nhân viên vẫn có thể tự đổi trường `department` trong cổng hồ sơ doanh nghiệp, dữ liệu đó vẫn là đầu vào do người dùng chi phối.

Cần biết ACL ở thư mục và hệ thống nguồn. Tài khoản bind của Keycloak ít quyền giúp bảo vệ thư mục, nhưng không chứng minh giá trị mà nó đọc có nguồn quản trị đáng tin.

Với trường ảnh hưởng quyền, chọn thuộc tính nguồn có chủ sở hữu rõ, giới hạn người ghi và xác định cách xử lý xung đột giữa giá trị local với giá trị federation. Thử lại sau đồng bộ và sau đăng nhập, không chỉ ngay sau thao tác quản trị.

### 7.2. Claim từ IdP ngoài

Một IdP có thể ký claim `organization=academy-a`, nhưng người dùng có thể đã tự nhập `organization` ở phía đó. Chữ ký chứng minh bên phát hành dữ liệu, không tự xác nhận ý nghĩa nghiệp vụ mà bạn muốn gán.

Khi mapping dữ liệu từ IdP:

- Phân loại trường nào chỉ để hiển thị và trường nào có thể cấp quyền.
- Xác minh ai có quyền thay giá trị tại IdP nguồn.
- Kiểm soát cách dữ liệu được nhập lần đầu và cập nhật ở các lần đăng nhập sau.
- Xem bước Review Profile có cho người dùng sửa giá trị trước khi lưu không.
- Không tự cấp tenant/group/role chỉ dựa trên một trường tự khai đã được ký.

Email đã xác minh chứng minh quyền kiểm soát hộp thư trong điều kiện của flow. Nó không tự chứng minh hợp đồng giảng viên, quan hệ nhân viên hoặc quyền quản trị tenant. Các quan hệ đó cần quy trình cấp riêng.

### 7.3. Import và service account

Một file CSV hoặc job provisioning có thể đưa giá trị đặc quyền vào nhiều hồ sơ cùng lúc. Kiểm soát nguồn file, quyền người duyệt, schema, danh sách tenant/role cho phép và audit theo lô.

Không dùng một service account toàn quyền cho cả đồng bộ tên hiển thị, cấp role và di chuyển tenant. Nếu một tác vụ chỉ cần cập nhật dữ liệu không ảnh hưởng quyền, đừng trao cho nó khả năng thay cấu hình realm hoặc mọi thuộc tính phân quyền.

Nếu có extension hoặc API tùy chỉnh ghi trực tiếp vào mô hình người dùng, phải kiểm tra nó có áp dụng schema và quyền mong muốn không. Không mặc định mọi mã mở rộng đều đi qua cùng đường kiểm soát User Profile.

## 8. Thiết kế onboarding và quản trị đa tenant

### 8.1. Người dùng chọn yêu cầu, server quyết định quyền

Có thể cho người dùng nhập mã mời hoặc chọn tổ chức trong đăng ký, nhưng đó nên là **yêu cầu gia nhập**, không phải giá trị tenant được tin ngay.

Ví dụ:

```text
Người dùng nhập mã mời
    -> server xác minh nguồn cấp, hạn dùng và điều kiện sử dụng
    -> xác định tenant và quyền tối đa theo lời mời
    -> ghi membership/tenant qua thao tác đáng tin
    -> đánh dấu lời mời đã dùng theo chính sách
```

Không nhận cả `tenant_id` và `role=tenant-admin` từ form rồi lưu sau khi chỉ kiểm tra chuỗi không rỗng. Nếu lời mời chỉ cho phép học viên, người dùng không được nâng thành quản trị bằng cách sửa thêm một field.

### 8.2. Quản trị tenant không có quyền đổi ranh giới của chính mình

Một tenant admin có thể được phép quản lý học viên trong tenant A. Cần ngăn họ:

- Chuyển chính mình sang tenant B.
- Sửa tenant của đối tượng để đưa dữ liệu ngoài phạm vi vào phạm vi của mình.
- Tự cấp realm admin hoặc role cao hơn quyền được ủy quyền.
- Thêm người vào group mang quyền ngoài tenant.
- Sửa mapper hoặc nguồn thuộc tính để tạo claim đặc quyền gián tiếp.

User Profile `edit=["admin"]` không tự biểu diễn đầy đủ quy tắc “admin A chỉ sửa người thuộc A và không được đổi tenant”. Cần chính sách quản trị/tầng nghiệp vụ phù hợp, kiểm tra cả đối tượng hiện tại lẫn trạng thái sau thay đổi.

### 8.3. API vẫn phải bảo vệ tài nguyên

Ngay cả khi `tenant_id` được bảo vệ tốt, API phải kiểm tra quyền truy cập tài nguyên. Không lấy `tenant_id` trong URL hoặc body làm quyền truy cập chỉ vì token có một tenant hợp lệ.

Ví dụ mã giả:

```text
require token is valid for this API
actor = resolve_authorized_principal(token)
resource = load_requested_resource()

require actor may perform this action
require actor's allowed tenant scope includes resource.tenant_id
require any additional business conditions
```

Áp dụng mặc định từ chối và kiểm tra quyền trên từng hành động/đối tượng là nguyên tắc của [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Không giả định mọi người chỉ có một tenant nếu sản phẩm thực sự hỗ trợ nhiều membership. Thiết kế dữ liệu và token phải biểu diễn đúng mô hình đó, thay vì dùng một chuỗi có thể bị thay đổi để chuyển quyền.

## 9. Kiểm thử từ đầu vào đến quyền hiệu lực

### 9.1. Tài khoản và trạng thái thử

Chuẩn bị tối thiểu:

- Người dùng thường tenant A.
- Người dùng thường tenant B.
- Quản trị có phạm vi tenant A.
- Tài khoản provisioning và tài khoản chỉ có quyền hỗ trợ cần thiết.
- Người dùng đi qua LDAP/IdP nếu hệ thống bật các tích hợp đó.

Dùng dữ liệu thử và lưu trạng thái gốc để đối chiếu. Không đưa token thật, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào báo cáo.

### 9.2. Ma trận kiểm chứng

| Trường hợp | Kết quả mong đợi |
|---|---|
| Người dùng sửa tên hiển thị hợp lệ | Được lưu đúng, không đổi field khác |
| Người dùng thêm `tenant_id`, `is_admin` hoặc field ngoài allowlist | Không tạo thay đổi trái phép |
| Người dùng gửi field cấm dù UI không có input | Server vẫn thực thi chính sách |
| Đổi giá trị một thành mảng nhiều giá trị | Không làm sai nghĩa tenant/quyền; giá trị sai bị xử lý đúng |
| Xóa field ảnh hưởng quyền | Không rơi về mặc định cấp quyền rộng |
| Sửa thông qua Account Console và cập nhật hồ sơ trong flow | Cùng ranh giới quyền mong muốn |
| Đăng ký hoặc Review Profile từ broker | Không tự khai tenant/role đặc quyền |
| Backend tự phục vụ dùng Admin API | Chỉ ghi allowlist, đích là người dùng đã xác minh |
| Tenant admin A sửa người dùng B | Bị từ chối theo chính sách phạm vi |
| Tenant admin A đổi tenant của chính mình | Bị chặn nếu không thuộc thẩm quyền |
| Người có quyền sửa client/mapper hạn chế | Không tạo được claim đặc quyền ngoài phạm vi |
| Đồng bộ LDAP/IdP sau khi quản trị sửa | Hành vi ưu tiên nguồn và quyền vẫn đúng |
| Đổi dữ liệu hồ sơ rồi lấy token mới | Claim và role vẫn phản ánh nguồn đã được cho phép |
| Dùng token gọi API tài nguyên tenant khác | API từ chối đúng phạm vi |

Không yêu cầu mọi phiên bản và endpoint phải trả cùng HTTP status cho field cấm. Một số đường có thể từ chối request, đường khác có thể bỏ qua dữ liệu không được phép. Tiêu chí an ninh là không ghi trái phép, không tạo quyền và không làm mất dữ liệu hợp lệ ngoài ý định.

### 9.3. Kiểm tra cả token cũ và token mới

Token đã phát hành không tự đổi khi sửa thuộc tính hoặc role. Cần lấy token mới theo flow phù hợp để xem mapper hiện tại tạo dữ liệu gì, đồng thời đánh giá token cũ còn được API chấp nhận bao lâu.

Nếu mục tiêu là thu hồi quyền khẩn cấp, chỉ khóa field trong User Profile chưa đủ. Phải xử lý giá trị đã lưu, role/group đã được suy ra, token/phiên đã cấp và cache quyền của ứng dụng theo thiết kế.

## 10. Xử lý khi phát hiện người dùng đã tự gán đặc quyền

### 10.1. Chặn đường ghi và đường sử dụng nguy hiểm

Trước hết xác định nguồn: tự phục vụ Keycloak, backend trung gian, unmanaged attribute, IdP, LDAP hay job import. Khóa đường thay đổi trái phép và tránh tiếp tục dùng claim không đáng tin để cấp quyền.

Không chỉ sửa giao diện. Không chỉ đổi mapper rồi để role/group đã được cấp gián tiếp còn nguyên. Cần theo dấu dữ liệu tới mọi nơi đã tạo hiệu lực.

### 10.2. Làm sạch và rút hiệu lực có kiểm chứng

Một kế hoạch có thể gồm:

1. Kiểm kê tài khoản và giá trị bị ảnh hưởng bằng truy vấn/quy trình chỉ đọc có kiểm soát.
2. Đối chiếu nguồn nghiệp vụ đáng tin để phục hồi tenant, trạng thái và quyền đúng.
3. Gỡ role/group hoặc entitlement đã được cấp sai theo quy trình được duyệt.
4. Đánh giá kết thúc phiên, thu hồi token hoặc chặn quyền tại API khi cần.
5. Kiểm tra token mới và hành động nghiệp vụ sau khắc phục.
6. Xem lại audit để xác định có truy cập hoặc thay đổi tài nguyên trái phép không.

Giá trị thiếu hoặc không hợp lệ phải dẫn đến xử lý an toàn. Không thay mọi giá trị lỗi bằng tenant mặc định có quyền rộng hoặc role quản trị “để người dùng tiếp tục hoạt động”.

### 10.3. Audit và phát hiện thay đổi nhạy cảm

Theo dõi thay đổi các field như tenant, trạng thái nhân sự, quyền đặc biệt và nguồn membership, cùng actor và đường thực hiện. Với thao tác đi qua service account, cố gắng giữ actor nghiệp vụ và mã tương quan trong lớp ứng dụng.

Không ghi toàn bộ hồ sơ vào log mỗi lần sửa tên. Ghi tên field, đích, nguồn và thông tin cần cho điều tra theo chính sách dữ liệu. Quyền xem audit cũng cần được giới hạn, vì lịch sử có thể chứa dữ liệu nhạy cảm.

## 11. Bài tập tình huống

Một nền tảng học tập dùng thuộc tính `teacher_verified` để cho phép xuất bản khóa học. Người dùng không thấy field này trong Account Console. Tuy nhiên:

- Realm đang cho unmanaged attributes ở mọi ngữ cảnh.
- Portal chuyển toàn bộ JSON cập nhật hồ sơ sang Admin API bằng service account.
- Mapper đưa `teacher_verified` vào access token.
- API cho quyền xuất bản nếu claim có chuỗi `true`.
- IdP ngoài cũng có một trường người dùng tự nhập mang tên tương tự.

**Yêu cầu:** xác định vì sao ẩn field không đủ và đề xuất chuỗi khắc phục.

**Hướng phân tích:**

1. Có nhiều đường người dùng chi phối giá trị, dù UI không hiển thị. Backend mass assignment còn có thể biến thao tác tự phục vụ thành cập nhật quản trị.
2. Khai báo rõ `teacher_verified` với quyền ghi từ nguồn đáng tin và siết unmanaged policy phù hợp. Bảo vệ đường ghi tại portal bằng allowlist riêng.
3. Xác định dịch vụ hoặc quản trị viên có thẩm quyền xác minh giảng viên; IdP field tự khai không được tự động thay trạng thái đó.
4. Rà soát mapper và API. Dùng biểu diễn/kiểm tra dữ liệu chặt, không để chuỗi tùy ý hoặc giá trị thiếu tạo quyền. Việc đổi tên claim không tự sửa nguồn dữ liệu.
5. Tìm giá trị đã bị tự gán, quyền đã phát sinh và token còn hiệu lực. Làm sạch, thu hồi theo nhu cầu và thử lại quyền xuất bản.
6. Kiểm thử cả đăng ký, Account Console, backend, Review Profile, đồng bộ IdP và token mới.

Mẫu quyết định cho một thuộc tính ảnh hưởng quyền:

```text
Thuộc tính và ý nghĩa nghiệp vụ:
Ai sở hữu nguồn dữ liệu:
Ai được xem / ai được sửa:
Ngữ cảnh User Profile:
Nguồn IdP/LDAP/provisioning được chấp nhận:
Backend/API nào có thể cập nhật:
Mapper và client scope xuất dữ liệu:
Role/group/entitlement nào có thể phát sinh:
API/tài nguyên nào dùng để cấp quyền:
Cách xử lý thiếu, nhiều giá trị hoặc sai định dạng:
Cách sửa dữ liệu cũ và thu hồi hiệu lực:
Bằng chứng kiểm thử tự sửa và chéo tenant:
```

Mục tiêu cuối cùng là bảo đảm người dùng chỉ thay đổi dữ liệu thuộc thẩm quyền của họ, còn quyền truy cập đến từ nguồn và quy trình được tin cậy. Một trường đã được Keycloak lưu hoặc ký vào token vẫn cần được đánh giá theo **ai đã có thể tạo và sửa giá trị đó**.