# Claim profile khác quyền truy cập nghiệp vụ

## Mục tiêu bài học

Sau bài học, người học có thể phân biệt claim mô tả hồ sơ người dùng với quyền truy cập nghiệp vụ; giải thích vai trò của scope `profile` trong OpenID Connect (OIDC); xác định thông tin nào nên dùng để hiển thị danh tính và thông tin nào có thể tham gia quyết định authorization; đồng thời tránh cấp quyền chỉ dựa trên tên, email, chức danh hoặc các thuộc tính hồ sơ khác.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Claim profile và quyền nghiệp vụ trả lời hai câu hỏi khác nhau

Sau khi người dùng đăng nhập qua OIDC, client có thể nhận các claim mô tả người dùng, chẳng hạn tên, ảnh đại diện, ngôn ngữ hoặc email. Những claim này giúp ứng dụng biết đang hiển thị thông tin của ai và cá nhân hóa giao diện. Chúng không tự trả lời câu hỏi người dùng được phép thực hiện hành động nào trong hệ thống.

Quyền truy cập nghiệp vụ là quyết định authorization: một chủ thể được phép thực hiện hành động cụ thể trên tài nguyên cụ thể trong một ngữ cảnh cụ thể hay không. Ví dụ: người dùng có được xem hồ sơ khách hàng này, phê duyệt khoản thanh toán, sửa cấu hình tổ chức hoặc tải báo cáo tài chính hay không.

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Claim profile | Người dùng được mô tả như thế nào? | `name`, `given_name`, `picture`, `locale`, `preferred_username`. |
| Claim danh tính | Chủ thể này là ai trong phạm vi một issuer? | `iss` và `sub` trong ID token. |
| Scope OAuth | Client được yêu cầu quyền truy cập API hoặc nhóm quyền nào? | `orders.read`, `calendar.write`. |
| Role/permission nghiệp vụ | Chủ thể được phép thực hiện hành động nào? | `invoice.approve`, `customer.record.update`. |
| Policy authorization | Hành động có được phép trong tài nguyên và ngữ cảnh hiện tại không? | Chỉ trưởng nhóm phụ trách mới được phê duyệt hóa đơn thuộc nhóm của mình dưới hạn mức quy định. |

Một ứng dụng có thể biết người dùng tên là “Nguyễn An” và có email công ty, nhưng điều đó không chứng minh họ là kế toán hoặc có quyền phê duyệt hóa đơn. Claim profile mô tả chủ thể; quyền nghiệp vụ phải đến từ cơ chế cấp quyền và chính sách được thiết kế rõ ràng.

## Scope `profile` trong OIDC dùng để làm gì?

Trong OIDC, scope `profile` yêu cầu quyền truy cập nhóm claim hồ sơ chuẩn của người dùng. Các claim có thể bao gồm:

- `name`, `given_name`, `family_name`, `middle_name`.
- `nickname`, `preferred_username`.
- `profile`, `picture`, `website`.
- `gender`, `birthdate`.
- `zoneinfo`, `locale`, `updated_at`.

Provider chỉ trả các claim có dữ liệu và được phép chia sẻ theo chính sách của họ. Việc yêu cầu `profile` không bảo đảm tất cả claim đều xuất hiện trong ID token hoặc UserInfo.

Scope `profile` giúp ứng dụng hiển thị thông tin như lời chào, tên tài khoản, ảnh đại diện hoặc lựa chọn ngôn ngữ. Nó không phải scope quản trị, không cấp quyền đọc dữ liệu nghiệp vụ và không biến người dùng thành nhân viên, quản lý hoặc quản trị viên.

Ví dụ authorization request:

```text
response_type=code
scope=openid profile
client_id=employee-portal
```

Yêu cầu này kích hoạt OIDC và yêu cầu nhóm claim hồ sơ. Nó không tương đương với:

```text
scope=employees.read payroll.approve admin
```

Các scope ở ví dụ thứ hai là tên quyền API/ứng dụng do hệ thống định nghĩa, không phải ý nghĩa của OIDC `profile`. Chúng chỉ có hiệu lực nếu authorization server và resource server đã định nghĩa, cấp và kiểm tra chúng theo chính sách.

## Các claim profile phổ biến không phải quyền nghiệp vụ

| Claim | Có thể dùng cho | Không nên tự suy ra |
|---|---|---|
| `name` | Hiển thị tên người dùng. | Quyền quản trị hoặc quyền phê duyệt. |
| `preferred_username` | Tên tài khoản hiển thị hoặc gợi ý đăng nhập. | Vai trò, nhóm quyền hoặc danh tính duy nhất trên nhiều issuer. |
| `email` | Hiển thị địa chỉ liên hệ hoặc gửi thông báo theo chính sách. | Được phép truy cập dữ liệu chỉ vì email thuộc một domain. |
| `email_verified` | Biết provider đã xác minh email theo quy trình của họ hay chưa. | Người dùng là nhân viên hiện tại hoặc có quyền nghiệp vụ. |
| `picture` | Hiển thị ảnh đại diện. | Danh tính đã được xác minh bằng ảnh hoặc mức độ tin cậy của tài khoản. |
| `locale` | Chọn ngôn ngữ giao diện. | Quốc gia cư trú, vị trí thực tế hoặc quyền theo vùng. |
| `zoneinfo` | Gợi ý múi giờ hiển thị. | Vị trí địa lý hiện tại hoặc quyền truy cập theo địa điểm. |
| `birthdate` | Hiển thị ngày sinh hoặc hỗ trợ quy trình cần tuổi nếu có căn cứ và chính sách phù hợp. | Tự động đủ điều kiện pháp lý hoặc quyền truy cập vào một dịch vụ. |
| `website` | Liên kết trang web hồ sơ. | Chủ sở hữu website được phép quản trị hệ thống. |

Một số thuộc tính hồ sơ có thể là dữ liệu do người dùng tự khai báo, có thể cũ hoặc chỉ được provider xác minh ở mức nhất định. Ngay cả khi ID token được ký hợp lệ, chữ ký chỉ xác nhận token đến từ issuer tương ứng và không làm cho mọi claim trở thành nguồn thẩm quyền cho mọi quyết định nghiệp vụ.

## Claim danh tính khác claim hồ sơ

Trong OIDC, cặp `iss` và `sub` là nền tảng để client nhận diện chủ thể trong phạm vi issuer:

- `iss` xác định OpenID Provider đã phát hành ID token.
- `sub` xác định chủ thể tại issuer đó.

Ứng dụng nên dùng cặp `(iss, sub)` làm khóa liên kết danh tính bên ngoài. Không nên dùng `email`, `name` hoặc `preferred_username` làm định danh bền vững vì các giá trị này có thể thay đổi, trùng lặp hoặc được tái sử dụng.

Ví dụ hai nhà cung cấp có thể cùng trả `email=an@example.com` nhưng `sub` khác nhau. Chúng có thể là hai danh tính khác nhau dù email giống nhau. Ngược lại, cùng một người có thể đổi email nhưng vẫn giữ nguyên `sub` tại issuer.

`sub` xác định chủ thể, nhưng bản thân nó cũng không phải quyền. Biết một người dùng có subject `user-481` không có nghĩa người đó được phép truy cập mọi bản ghi gắn với subject đó. Hệ thống vẫn cần ánh xạ chủ thể sang tài khoản nội bộ và áp dụng authorization policy.

## Quyền truy cập nghiệp vụ đến từ đâu?

Quyền nghiệp vụ có thể được biểu diễn bằng scope, role, permission, group hoặc policy tùy kiến trúc. Các nguồn thường gặp:

1. **Authorization server:** cấp scope hoặc quyền cho client trong access token theo grant, consent và chính sách.
2. **Hệ thống quản lý danh tính và quyền (IAM):** quản lý vai trò, nhóm, quan hệ nhân viên và phân công trách nhiệm từ nguồn có thẩm quyền.
3. **Ứng dụng nghiệp vụ:** lưu quan hệ người dùng với tổ chức, dự án, hồ sơ hoặc tài nguyên và quyết định quyền theo ngữ cảnh.
4. **Resource server/API:** xác minh access token, kiểm tra scope/permission và thực thi policy trước khi trả dữ liệu hoặc thay đổi trạng thái.

Ví dụ, một access token có thể mang scope `invoices.read`. API dùng scope đó để biết client được phép gọi chức năng đọc hóa đơn. Tuy nhiên, API vẫn cần kiểm tra người dùng có quyền đọc hóa đơn cụ thể trong tổ chức tương ứng hay không. Scope rộng không nên thay thế kiểm tra quyền trên từng tài nguyên.

### Scope không nhất thiết là role

Scope thường biểu diễn phạm vi mà client được phép yêu cầu từ API. Role thường biểu diễn trách nhiệm hoặc vị trí quyền hạn của một chủ thể trong một miền nghiệp vụ. Một role có thể ánh xạ thành nhiều permission; một permission có thể được cấp thông qua nhiều role hoặc policy.

Ví dụ:

```text
Role: finance-approver
Permissions:
  - invoice.read
  - invoice.approve

OAuth scopes được API công bố:
  - invoices.read
  - invoices.write
```

API có thể dùng scope để giới hạn khả năng của client, rồi dùng role/permission nội bộ để xác định người dùng có quyền phê duyệt hóa đơn cụ thể hay không. Hai lớp kiểm tra có mục đích khác nhau và nên được kết hợp theo nguyên tắc quyền tối thiểu.

## ID token, UserInfo và access token có vai trò khác nhau

OIDC định nghĩa ID token để client xác minh kết quả xác thực và nhận các claim liên quan đến chủ thể. UserInfo endpoint trả claim về người dùng khi client gọi bằng access token có quyền phù hợp. Access token dùng để resource server quyết định có cho phép truy cập API hay không.

| Dữ liệu | Đối tượng sử dụng chính | Mục đích |
|---|---|---|
| ID token | OIDC client | Xác minh phiên xác thực và đọc claim danh tính/profile theo yêu cầu. |
| UserInfo response | OIDC client | Lấy claim người dùng từ endpoint được bảo vệ bằng access token. |
| Access token | Resource server/API | Xác minh quyền gọi tài nguyên, scope, audience và các ràng buộc liên quan. |

Không dùng ID token thay access token khi gọi API. Không giả định access token luôn là JWT hoặc luôn chứa claim profile. Nếu access token là opaque, API có thể cần introspection hoặc cơ chế xác minh khác do authorization server cung cấp.

Nếu access token JWT chứa claim như `roles`, `groups` hoặc `permissions`, resource server chỉ được sử dụng chúng theo hợp đồng tin cậy đã thiết lập với issuer: xác minh chữ ký, issuer, audience, thời hạn, loại token và ngữ nghĩa claim. Không được lấy claim có tên `role` từ bất kỳ token nào rồi tự động cấp quyền quản trị.

## Có thể dùng thuộc tính profile trong policy không?

Có thể sử dụng thuộc tính người dùng trong một policy kiểu Attribute-Based Access Control (ABAC), nhưng chỉ khi thuộc tính đó có nguồn gốc, ý nghĩa, độ mới và mức tin cậy phù hợp với quyết định cần đưa ra.

Ví dụ, `locale` có thể dùng để chọn ngôn ngữ giao diện; nó không nên quyết định người dùng được xem dữ liệu của quốc gia nào. Một thuộc tính `department` có thể tham gia policy nếu đến từ hệ thống nhân sự có thẩm quyền, được đồng bộ đáng tin cậy và có quy tắc cập nhật rõ ràng. Nếu `department` chỉ là một trường profile do người dùng tự sửa, không nên dùng nó để cấp quyền phê duyệt.

Trước khi dùng một claim profile trong authorization policy, hãy trả lời:

- **Nguồn:** Ai phát hành hoặc quản lý thuộc tính? Người dùng có tự thay đổi được không?
- **Ngữ nghĩa:** Giá trị có ý nghĩa gì và có được định nghĩa thống nhất giữa các provider không?
- **Độ mới:** Claim được cập nhật khi nào? Token có thể cũ bao lâu?
- **Phạm vi:** Thuộc tính áp dụng cho issuer, tenant, tổ chức hay tài nguyên nào?
- **Tính toàn vẹn:** Token và claim đã được xác minh đúng issuer, audience, chữ ký và thời hạn chưa?
- **Hậu quả:** Nếu thuộc tính sai hoặc bị thay đổi, người dùng có thể nhận thêm quyền gì?

Với quyết định nhạy cảm, nên tra cứu thuộc tính từ hệ thống có thẩm quyền hoặc policy service thay vì dựa vào claim profile lâu ngày trong token. Có thể cần kiểm tra lại quan hệ tổ chức, trạng thái nhân viên, quyền sở hữu tài nguyên hoặc phân công hiện hành tại thời điểm yêu cầu.

## Vì sao không cấp quyền dựa trên email hoặc chức danh?

Một số quy tắc tưởng như tiện lợi nhưng không an toàn:

```text
if email ends with "@example.com":
    grant administrator

if name contains "Admin":
    allow configuration changes

if preferred_username starts with "manager":
    allow invoice approval
```

Các điều kiện này không xác minh được vai trò nghiệp vụ. Email domain có thể bao gồm nhiều nhóm người dùng, tài khoản nhà thầu hoặc tài khoản dịch vụ. Email có thể thay đổi hoặc được tái sử dụng. Tên hiển thị và `preferred_username` có thể do người dùng chọn hoặc được quản trị viên thay đổi.

Chức danh như “Manager” trong hồ sơ cũng không đủ để quyết định quyền. Một người có thể là quản lý ở phòng ban này nhưng không có thẩm quyền với tài nguyên thuộc phòng ban khác. Quyền cần gắn với phạm vi, quan hệ và policy cụ thể.

Thay vì suy quyền từ profile, hãy ánh xạ danh tính `(iss, sub)` sang tài khoản nội bộ, sau đó tra role/permission và kiểm tra quan hệ với tài nguyên. Nếu có quyền quản trị, quyền đó phải được cấp qua quy trình quản trị có kiểm soát, có audit và có thể thu hồi.

## Ví dụ: cổng nhân viên và hệ thống phê duyệt hóa đơn

Một nhân viên đăng nhập vào cổng nội bộ bằng OIDC. Client yêu cầu `openid profile email`. ID token đã xác minh có thể cung cấp `iss`, `sub`, `name` và `email`; ứng dụng dùng tên để chào người dùng và email để hiển thị thông tin liên hệ.

Khi người dùng mở chức năng phê duyệt hóa đơn, backend không kiểm tra tên hoặc domain email. Backend thực hiện các bước:

1. Xác minh phiên ứng dụng được tạo từ kết quả OIDC hợp lệ.
2. Xác định tài khoản nội bộ bằng issuer và subject đã liên kết.
3. Lấy quyền nghiệp vụ hiện hành từ IAM hoặc hệ thống quản lý quyền có thẩm quyền.
4. Kiểm tra access token có audience phù hợp và scope cho phép gọi API phê duyệt.
5. Kiểm tra người dùng có permission `invoice.approve` và được phân công cho tổ chức/đơn vị sở hữu hóa đơn cụ thể hay không.
6. Kiểm tra các điều kiện bổ sung như hạn mức, trạng thái hóa đơn, phân tách nhiệm vụ và yêu cầu xác thực gần đây.
7. Chỉ thực hiện phê duyệt khi tất cả điều kiện đều đạt; ghi audit về chủ thể, tài nguyên và quyết định.

Như vậy, claim profile giúp hiển thị và nhận diện người dùng; scope giới hạn khả năng gọi API của client; role/permission cùng policy quyết định quyền thực hiện hành động nghiệp vụ. Không lớp nào tự thay thế toàn bộ các lớp còn lại.

## Ví dụ: profile claim có thể thay đổi

Giả sử người dùng có claim `preferred_username=an.nguyen` và `email=an@example.com`. Sau đó người dùng đổi tên đăng nhập và địa chỉ email. Nếu ứng dụng dùng email làm khóa chính hoặc suy quyền từ tên đăng nhập, việc thay đổi profile có thể gây lỗi liên kết tài khoản hoặc tạo quyền ngoài ý muốn.

Nếu ứng dụng liên kết tài khoản bằng `(iss, sub)`, các thay đổi hiển thị không làm thay đổi định danh chủ thể. Quyền nghiệp vụ vẫn được quản lý trong hệ thống IAM và ứng dụng, có thể được thu hồi độc lập với profile. Đây là lý do cần tách dữ liệu hiển thị khỏi nguồn quyết định quyền.

## Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách thiết kế đúng |
|---|---|---|
| Coi scope `profile` là quyền truy cập ứng dụng | Người dùng được hiểu nhầm là có quyền nghiệp vụ. | Dùng `profile` cho claim hồ sơ; định nghĩa scope API và policy riêng. |
| Cấp admin cho email thuộc domain công ty | Nhà thầu, tài khoản cũ hoặc tài khoản không đúng vai trò có thể được cấp quyền cao. | Ánh xạ danh tính vào IAM và cấp quyền qua quy trình quản trị. |
| Dùng `name` hoặc `preferred_username` làm khóa tài khoản | Đổi tên hoặc trùng tên có thể liên kết nhầm tài khoản. | Dùng `(iss, sub)` làm định danh bên ngoài. |
| Tin claim role từ token không rõ nguồn | Token từ issuer/audience khác có thể bị dùng để nâng quyền. | Xác minh token và chỉ dùng claim theo hợp đồng issuer/resource server cụ thể. |
| Dùng ID token để gọi API | Nhầm token xác thực với token ủy quyền. | Gửi access token phù hợp đến resource server. |
| Chỉ kiểm tra scope mà bỏ kiểm tra tài nguyên | Người dùng có quyền chung có thể truy cập bản ghi không thuộc phạm vi. | Kết hợp scope với permission và kiểm tra quyền trên từng tài nguyên. |
| Dùng claim profile cũ làm căn cứ quyền | Nhân viên đã chuyển bộ phận hoặc bị thu hồi quyền vẫn giữ quyền trong token cũ. | Dùng dữ liệu có thẩm quyền, giới hạn tuổi token và kiểm tra trạng thái hiện hành khi cần. |
| Coi chữ ký token là bằng chứng mọi claim đều có thẩm quyền nghiệp vụ | Claim hợp lệ về nguồn phát hành nhưng không phù hợp ngữ nghĩa của policy. | Xác minh cả nguồn, ngữ nghĩa, phạm vi và độ mới của thuộc tính. |

## Checklist phân biệt profile và quyền nghiệp vụ

- Ứng dụng có dùng `profile` cho hiển thị/personalization thay vì cấp quyền không?
- Danh tính bên ngoài có được liên kết bằng issuer và subject không?
- Có tách ID token, UserInfo và access token theo đúng mục đích không?
- Scope API có được định nghĩa riêng và được resource server kiểm tra không?
- Role/permission có nguồn cấp quyền rõ ràng, quy trình thu hồi và audit không?
- Các quyết định truy cập có kiểm tra tài nguyên, tenant, tổ chức và ngữ cảnh cần thiết không?
- Claim profile có được dùng trong policy chỉ khi nguồn, ngữ nghĩa và độ mới phù hợp không?
- Email, tên hiển thị, ảnh, locale hoặc chức danh có bị dùng nhầm làm bằng chứng quyền không?
- Token có được xác minh issuer, audience, chữ ký và thời hạn trước khi đọc claim không?
- Khi quyền nghiệp vụ thay đổi, hệ thống có cơ chế cập nhật/thu hồi đủ nhanh không?

## Tự kiểm tra

1. Scope `profile` trong OIDC yêu cầu điều gì? Vì sao nó không cấp quyền nghiệp vụ?
2. Claim `name`, `email` và `preferred_username` khác `iss`/`sub` ở điểm nào?
3. Vì sao email thuộc domain công ty không đủ để cấp quyền quản trị?
4. Scope, role, permission và policy authorization có quan hệ như thế nào?
5. Khi nào một thuộc tính profile có thể được dùng trong ABAC? Cần xác minh những yếu tố nào?
6. Vì sao resource server không nên chỉ kiểm tra scope mà bỏ qua quyền trên tài nguyên cụ thể?
7. Hãy mô tả cách cổng nhân viên dùng claim profile để hiển thị tên nhưng dùng IAM/policy để quyết định quyền phê duyệt hóa đơn.

Khi thiết kế OAuth 2.0/OIDC, hãy dùng claim profile để mô tả và cá nhân hóa trải nghiệm người dùng, dùng định danh issuer/subject để liên kết đúng tài khoản, và dùng scope cùng role/permission/policy để kiểm soát hành động. Chỉ đưa thuộc tính profile vào quyết định authorization khi nguồn và ngữ nghĩa của nó đã được xác lập rõ ràng; không suy quyền từ những thông tin được tạo ra chủ yếu để hiển thị.
