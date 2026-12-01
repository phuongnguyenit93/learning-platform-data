# SCIM cùng khả năng đồng bộ người dùng, nhóm theo phiên bản

Một hệ thống đăng nhập tập trung cần biết tài khoản nào được tạo, ai đã chuyển bộ phận, người nào vừa nghỉ việc và thành viên của nhóm nào đã thay đổi. Nếu những thao tác này chỉ được làm thủ công trên từng hệ thống, dữ liệu dễ lệch và quyền có thể tồn tại lâu hơn nhu cầu thực tế.

**SCIM — System for Cross-domain Identity Management** chuẩn hóa giao diện quản lý dữ liệu danh tính, đặc biệt là người dùng và nhóm. Trong Keycloak, cần phân biệt chuẩn SCIM với khả năng cụ thể của phiên bản đang dùng: có endpoint nào, thao tác nào được hỗ trợ, hệ thống nào đóng vai trò client và ai là nguồn dữ liệu có thẩm quyền.

Bài này tập trung vào provisioning, đồng bộ và thu hồi quyền theo vòng đời tài khoản. Các ứng dụng sử dụng Keycloak có thể thuộc bất kỳ nền tảng lập trình nào.

## 1. SCIM giải quyết bài toán gì?

SCIM định nghĩa schema danh tính cùng giao thức HTTP để trao đổi và quản lý tài nguyên. Hai nhóm tài nguyên cốt lõi là **User** và **Group**. Schema được mô tả trong [RFC 7643](https://www.rfc-editor.org/rfc/rfc7643.html); giao thức được mô tả trong [RFC 7644](https://www.rfc-editor.org/rfc/rfc7644.html).

Một mô hình triển khai:

```text
Nguồn vòng đời nhân sự hoặc nền tảng quản trị danh tính
                         │
                         │ SCIM client thực hiện provisioning
                         ▼
                  SCIM service provider
                         │
                         ▼
                 Người dùng và group ở đích
```

Nguồn nhân sự không nhất thiết tự gọi SCIM. Một nền tảng quản trị danh tính hoặc connector có thể nhận dữ liệu nhân sự, áp dụng chính sách rồi gọi API đích.

SCIM cung cấp cách trao đổi dữ liệu. Nó không tự xác định nhân viên nào nên có quyền gì, group nào được ánh xạ thành role hoặc khi nào một tài khoản phải bị khóa khẩn cấp. Các quyết định này thuộc chính sách và quy trình vận hành.

## 2. Phân biệt SCIM, federation và đăng nhập liên kết

| Cơ chế | Mục đích chính | Câu hỏi điển hình |
|---|---|---|
| SCIM provisioning | Tạo, cập nhật, vô hiệu hóa hoặc xóa dữ liệu danh tính qua API theo khả năng hỗ trợ | Tài khoản và thành viên group ở đích đã phản ánh nguồn chưa? |
| User federation như LDAP | Kết nối và làm việc với nguồn người dùng ngoài theo cấu hình | Keycloak tìm và xác thực người dùng từ nguồn nào? |
| Identity brokering OIDC/SAML | Chuyển xác thực sang IdP ngoài và xử lý danh tính trả về | Người dùng đăng nhập bằng nhà cung cấp nào? |
| Admin REST API | Quản trị tài nguyên theo giao diện riêng của Keycloak | Công cụ tự động hóa thực hiện thao tác quản trị nào? |

Đăng nhập thành công qua một IdP không chứng minh tài khoản nghỉ việc đã được vô hiệu hóa ở mọi hệ thống. Tương tự, provisioning một tài khoản không tự chứng minh người dùng có mật khẩu, MFA và flow đăng nhập sử dụng được.

Các cơ chế có thể cùng tồn tại, nhưng cần phân quyền sở hữu rõ ràng. Nếu LDAP và SCIM cùng được phép sửa một thuộc tính mà không có quy tắc, giá trị có thể bị ghi đè qua lại.

## 3. Khả năng hỗ trợ của Keycloak thay đổi theo phiên bản

### 3.1. Không dùng một kết luận cũ cho mọi phiên bản

Keycloak 26.8.0 công bố SCIM API được chuyển từ preview sang supported, phục vụ quản lý người dùng và nhóm trong realm. Bản phát hành cũng nêu các cải tiến về thuộc tính nhiều giá trị, quyền User Profile và tìm kiếm theo quyền quản trị chi tiết. Thông tin này không nên được áp ngược cho mọi phiên bản cũ. [Ghi chú phát hành Keycloak 26.8.0](https://www.keycloak.org/2026/10/keycloak-2680-released).

Khi đánh giá một môi trường, ghi đủ:

- Phiên bản Keycloak và bản phân phối đang chạy.
- SCIM là API tích hợp, tính năng preview ở bản đó hay phần mở rộng bên ngoài.
- Cơ chế được bật ở cấp server và realm như thế nào.
- Chiều provisioning: hệ thống ngoài đẩy vào Keycloak hay Keycloak đẩy sang hệ thống khác.
- Các giới hạn về schema, filter, phân trang, quyền và nguồn người dùng.

Không suy ra có SCIM service provider thì cũng có một bộ máy outbound provisioning hoàn chỉnh. Hai vai trò phải được xác minh riêng.

### 3.2. Ma trận khả năng trước khi tích hợp

| Khả năng | Điều cần xác nhận ở phiên bản/provider |
|---|---|
| Users | Tạo, đọc, sửa toàn phần, PATCH, xóa và vô hiệu hóa |
| Groups | Tạo, đọc, sửa, xóa và thay đổi thành viên |
| Discovery | Schema, resource type và metadata khả năng |
| Filter | Toán tử, thuộc tính, phép kết hợp và giới hạn thực tế |
| Phân trang | Tham số, kích thước tối đa và hành vi khi dữ liệu biến động |
| Extension | Enterprise User và thuộc tính tùy chỉnh cần dùng |
| Nguồn ngoài | Đọc/ghi người dùng federation và giới hạn tương ứng |
| Quyền | Phân quyền theo thao tác, tài nguyên và tenant |
| Đồng thời | ETag/version hoặc cơ chế tránh ghi đè nếu có |
| Bulk/đồng bộ tăng dần | Có được hỗ trợ thật không, không suy từ tên chuẩn |
| Kiểm toán | Sự kiện nào được ghi và có nhận diện được connector không |

Một endpoint trả lời được không chứng minh connector tương thích. Hai bên có thể khác nhau về filter mà connector gửi, dạng PATCH hoặc thuộc tính bắt buộc.

### 3.3. Khi dùng phần mở rộng

Với phần mở rộng SCIM, đánh giá phiên bản tương thích, cách ánh xạ thuộc tính, quyền quản trị cần dùng, vòng đời hỗ trợ và hành vi lỗi. Không tự xem khả năng của một provider bên ngoài là cam kết của Keycloak tích hợp.

Khi chuyển từ phần mở rộng sang API tích hợp, cần kế hoạch định danh và đối soát. Nếu đích mới tạo ID khác, connector có thể hiểu mọi tài khoản là mới rồi tạo bản sao hoặc xóa sai.

## 4. SCIM API tích hợp: bật và phân quyền đúng phạm vi

Tài liệu Keycloak hiện hành mô tả API theo realm tại `/realms/<realm>/scim/v2`, có các endpoint discovery, `/Users` và `/Groups`. Cần bật SCIM cho realm sau khi khả năng server sẵn sàng. Truy cập dùng client phù hợp, token và quyền quản trị cần thiết; tài liệu cũng quy định audience cho SCIM API. [Quản lý người dùng và nhóm qua SCIM](https://www.keycloak.org/docs/latest/server_admin/#_scim).

Khi áp dụng, kiểm tra đúng hướng dẫn của phiên bản đang chạy. Không cấp quyền quản trị toàn nền tảng chỉ để connector tìm hoặc cập nhật một tập người dùng nếu có cơ chế giới hạn phù hợp.

Một trình tự triển khai hợp lý:

1. Tạo danh tính client riêng cho connector và quản lý thông tin xác thực trong kho bí mật.
2. Xác định thao tác cần dùng: chỉ đọc, tạo/cập nhật người dùng, quản lý nhóm hay toàn bộ vòng đời.
3. Cấu hình quyền và phạm vi token tương ứng, xác minh bằng ca cho phép/từ chối.
4. Xác định URL công khai, audience và đường proxy đúng với môi trường.
5. Bật và kiểm tra discovery theo quyền được yêu cầu.
6. Tạo một tài nguyên thử nghiệm rồi đọc lại trạng thái.

Không đưa client secret hoặc access token vào tệp cấu hình chia sẻ, lịch sử lệnh hay log HTTP. Connector có thể có quyền tác động lớn đến vòng đời tài khoản, nên bản thân nó là một thành phần nhạy cảm.

## 5. Mô hình dữ liệu và ánh xạ danh tính

### 5.1. Phân biệt `id`, `externalId` và `userName`

| Thuộc tính | Vai trò khái niệm | Điều cần lưu ý |
|---|---|---|
| `id` | Định danh tài nguyên do service provider cấp | Không tự đặt bằng email hoặc giả định bằng ID ở hệ thống khác |
| `externalId` | Tham chiếu từ phía provisioning client | Cần không gian nguồn rõ ràng; không mặc định duy nhất toàn cầu |
| `userName` | Tên người dùng theo schema và chính sách | Có thể đổi; xung đột phải được xử lý |
| `active` | Trạng thái quản trị tài khoản theo diễn giải của provider | Cần kiểm tra ánh xạ tới khả năng đăng nhập và quyền |
| `emails` | Thuộc tính email nhiều giá trị theo schema | Không dùng email làm bằng chứng liên kết danh tính duy nhất |
| `members` của Group | Quan hệ thành viên ở group | Cần dùng đúng định danh và khả năng thao tác của provider |

Các thuộc tính lõi và quy tắc schema thuộc [SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643.html). Hợp đồng triển khai phải chỉ rõ cách ánh xạ sang dữ liệu Keycloak.

Một bảng liên kết của hệ thống đồng bộ có thể dùng:

```text
(source_system, source_subject_id, target_realm)
    → target_scim_user_id
```

Bảng này giúp thao tác lặp lại cập nhật đúng tài khoản ngay cả khi email hoặc tên đăng nhập đổi. Phải bảo vệ nó như dữ liệu danh tính và có cách phục hồi nhất quán với trạng thái đích.

### 5.2. Thuộc tính tùy chỉnh không tự mang cùng ý nghĩa

Các trường như bộ phận, mã nhân sự, tenant hoặc nhóm kinh doanh cần hợp đồng tên, kiểu, số lượng giá trị, giá trị rỗng và quyền sửa. Một extension schema được hỗ trợ không có nghĩa mọi thuộc tính nội bộ nên được phát hành hoặc cho connector ghi.

Đặc biệt, thuộc tính ảnh hưởng đến quyền phải có nguồn đáng tin cậy. Không cho một nguồn hồ sơ tự phục vụ tùy ý đặt thuộc tính mà mapper hoặc API coi là quyền quản trị.

### 5.3. Mật khẩu và MFA là bài toán riêng

Đồng bộ hồ sơ và nhóm không đồng nghĩa đồng bộ toàn bộ credential. Không mặc định mật khẩu đã băm, passkey, TOTP hoặc trạng thái MFA có thể chuyển qua SCIM theo cùng cách.

Cần xác định phương thức xác thực thực tế: người dùng đăng nhập qua IdP ngoài, qua nguồn federation hay thông tin xác thực tại Keycloak. Những trường schema hoặc thao tác credential mà provider hỗ trợ phải được đánh giá riêng; không đọc hoặc ghi bí mật chỉ để kiểm tra người dùng đã tồn tại.

## 6. Thiết lập nguồn dữ liệu có thẩm quyền

### 6.1. Quyền sở hữu theo thuộc tính

Ví dụ chính sách:

| Dữ liệu | Nguồn có thẩm quyền | Đích khác được làm gì? |
|---|---|---|
| Mã nhân sự và trạng thái làm việc | Hệ thống nhân sự/quản trị danh tính | Đọc và áp dụng thay đổi |
| Tên hiển thị | Theo chính sách tổ chức | Có thể cho sửa cục bộ nếu đã quy định |
| Group nghiệp vụ | Nguồn provisioning được duyệt | Không tự thêm quyền quản trị từ tên group |
| Role quản trị nền tảng | Quy trình quản trị riêng | Connector thông thường không tự cấp |
| MFA và khôi phục tài khoản | Hệ thống xác thực theo thiết kế | Không ghi đè bởi đồng bộ hồ sơ ngoài phạm vi |

Quyền sở hữu phải bao gồm giá trị bị xóa hoặc rỗng. Nếu nguồn bỏ một thuộc tính, đích giữ nguyên, xóa hay áp giá trị mặc định? Không quyết định tùy hứng theo cách request được tạo.

### 6.2. Một chiều hay hai chiều?

Đồng bộ một chiều thường dễ xác định trách nhiệm hơn: nguồn quyết định, connector đưa trạng thái mong muốn đến đích. Đồng bộ hai chiều cần thêm quy tắc phát hiện xung đột, tránh vòng lặp và giải quyết thay đổi đồng thời.

“Giá trị mới nhất thắng” chỉ có ý nghĩa khi định nghĩa được thời gian, nguồn đáng tin cậy và thứ tự xử lý. Với khóa tài khoản hoặc thu hồi quyền, một bản cập nhật hồ sơ cũ đến muộn không được vô tình kích hoạt lại tài khoản.

## 7. Vòng đời joiner, mover, leaver

### 7.1. Joiner: tạo người dùng mới

Quy trình nên:

1. Xác minh dữ liệu nguồn hợp lệ và định danh ổn định.
2. Tìm liên kết hiện có theo quy tắc được hỗ trợ.
3. Tạo tài khoản khi chưa có, ghi lại ID đích.
4. Gán group tối thiểu được duyệt.
5. Chuẩn bị cách kích hoạt/đăng nhập và MFA theo thiết kế.
6. Đọc lại, đối chiếu trạng thái và thử một luồng đại diện.

Không tự động gộp tài khoản chỉ vì cùng email. Nếu gặp xung đột, đưa vào quy trình xử lý có người chịu trách nhiệm thay vì tạo quyền cho tài khoản “gần giống nhất”.

### 7.2. Mover: chuyển bộ phận hoặc vai trò

Thay đổi group cần xem xét cả thêm và gỡ. Chỉ thêm nhóm mới mà không thu hồi nhóm cũ có thể tạo tích lũy quyền.

Nếu thứ tự thao tác quan trọng, xác định khoảng chuyển tiếp có được phép đồng thời hai nhóm không. Nếu không, thiết kế quy trình phù hợp và kiểm tra trạng thái cuối, chứ không giả định nhiều request SCIM tạo thành một giao dịch chung.

Quyền hiệu lực có thể đến từ group lồng nhau, role tổng hợp, gán trực tiếp và mapper. Gỡ một group chưa chứng minh mọi đường cấp quyền đã được loại bỏ.

### 7.3. Leaver: vô hiệu hóa và thu hồi truy cập

Tài khoản nghỉ việc cần một quy trình rõ thời hạn:

```text
Nguồn xác nhận nghỉ việc hoặc khóa khẩn cấp
→ connector áp trạng thái tại đích
→ đối soát nhóm/quyền theo chính sách
→ xử lý phiên và token theo yêu cầu
→ kiểm tra đăng nhập mới và truy cập tài nguyên
→ ghi nhận bằng chứng hoàn tất
```

`active=false` cần được xác minh theo provider: nó ánh xạ đến trạng thái nào, ảnh hưởng đăng nhập mới ra sao và có tác động gì đến phiên đã tồn tại. Không mặc định một lần PATCH tự làm mọi API từ chối access token đã cấp.

Xóa tài khoản và vô hiệu hóa là hai thao tác khác nhau. Chính sách phải cân nhắc liên kết dữ liệu ứng dụng, kiểm toán, khả năng khôi phục và nghĩa vụ lưu giữ của tổ chức. Không dùng xóa hàng loạt như cách sửa một feed nguồn tạm thời thiếu dữ liệu.

## 8. Ví dụ giao thức bằng dữ liệu giả

Các request sau mô tả SCIM 2.0 ở mức minh họa. Base URL, schema extension, quyền và thao tác được hỗ trợ phải được kiểm tra với provider thực tế.

### 8.1. Tạo tài khoản

```http
POST /realms/workforce/scim/v2/Users HTTP/1.1
Host: login.example.test
Authorization: Bearer <PROVISIONING_ACCESS_TOKEN>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "hr-employee-1042",
  "userName": "employee1042",
  "active": true,
  "name": {
    "givenName": "Lan",
    "familyName": "Nguyen"
  },
  "emails": [
    {"value": "lan1042@example.test", "type": "work", "primary": true}
  ]
}
```

Lưu ID do đích trả về và kiểm tra tài nguyên đã được tạo đúng. Không coi dữ liệu request là bằng chứng rằng mọi trường đều được chấp nhận và lưu nguyên vẹn.

### 8.2. Vô hiệu hóa theo trạng thái nguồn

```http
PATCH /realms/workforce/scim/v2/Users/<TARGET_USER_ID> HTTP/1.1
Host: login.example.test
Authorization: Bearer <PROVISIONING_ACCESS_TOKEN>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

Sau thao tác, đọc lại trạng thái và chạy kiểm tra truy cập phù hợp. Không ghi header xác thực hoặc request nhạy cảm vào log để chứng minh tác vụ đã chạy.

### 8.3. Chọn PUT và PATCH có chủ đích

SCIM dùng PUT cho thay thế tài nguyên và PATCH cho cập nhật một phần khi được hỗ trợ. PATCH có các thao tác như thêm, gỡ hoặc thay giá trị theo quy tắc SCIM; không được xem nó là JSON Patch tùy ý. [SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644.html).

Đặc biệt, một connector gửi PUT với tập trường thiếu có thể làm thay đổi dữ liệu ngoài ý muốn theo ngữ nghĩa thay thế. Cần biết các trường mà connector sở hữu và kiểm thử với tài nguyên có thuộc tính ngoài tập đó.

## 9. Đồng bộ group và tác động đến quyền

### 9.1. Group không tự tương đương role

SCIM chuẩn hóa nhóm và quan hệ thành viên; cách group Keycloak được gắn role hoặc phát hành vào token là cấu hình khác. Không ánh xạ tên group thành quyền đặc biệt mà thiếu bảng chính sách được duyệt.

Ví dụ:

| Group nguồn | Group đích | Quyền hiệu lực dự kiến |
|---|---|---|
| hr-sales | workforce/sales | Quyền nghiệp vụ bán hàng đã định |
| hr-sales-leads | workforce/sales-leads | Thêm quyền duyệt trong phạm vi được phép |
| hr-platform-admins | Không tự chuyển | Cấp quyền quản trị theo quy trình riêng |

Cần kiểm tra người dùng được thêm, gỡ và chuyển nhóm, kể cả trường hợp còn role trực tiếp hoặc quan hệ kế thừa khác.

### 9.2. Định danh nhóm và thành viên

Dùng ID ổn định trong bảng liên kết thay vì chỉ tên hiển thị. Khi nhóm đổi tên, connector nên cập nhật đúng nhóm hiện có thay vì tạo một nhóm khác rồi để quyền cũ tồn tại.

Kiểm tra khả năng group lồng nhau, thành viên nhiều nhóm và hạn chế của provider. Không giả định schema cho phép một quan hệ thì Keycloak hoặc connector đang dùng đã triển khai đầy đủ quan hệ đó.

### 9.3. Bảo vệ nhóm nhạy cảm

Các group mang quyền quản trị hoặc thuộc mô hình đặc biệt cần ranh giới riêng. API hiện hành có thể áp dụng bảo vệ hoặc hạn chế với một số tài nguyên; bản tích hợp phải kiểm tra hành vi thực tế thay vì liên tục retry mọi lỗi quyền.

Một yêu cầu bị từ chối do bảo vệ tài nguyên không nên được “sửa” bằng cách cấp connector thêm toàn bộ quyền hoặc chuyển sang sửa trực tiếp cơ sở dữ liệu.

## 10. Retry, thứ tự và đối soát

### 10.1. Không coi POST là tự động lặp an toàn

Nếu request tạo tài khoản timeout, đích có thể đã tạo thành công nhưng connector chưa nhận phản hồi. Gửi lại ngay có thể gặp xung đột hoặc tạo bản sao tùy dữ liệu và provider.

Cần có cơ chế tra cứu/đối chiếu theo định danh nguồn và bảng liên kết, xử lý xung đột rõ ràng và ghi trạng thái công việc. Không kết luận “không nhận được 2xx” đồng nghĩa chắc chắn chưa có thay đổi.

### 10.2. Xử lý lỗi theo loại

| Nhóm lỗi | Hướng xử lý |
|---|---|
| Mất mạng/timeout/lỗi tạm thời | Retry có giới hạn và backoff, rồi đối soát trạng thái |
| Dữ liệu không hợp lệ | Sửa dữ liệu/schema; không retry vô hạn |
| Xung đột định danh | Điều tra ánh xạ; không tự gộp tài khoản |
| Thiếu quyền hoặc token không hợp lệ | Kiểm tra thông tin xác thực, quyền, audience và cấu hình |
| Tài nguyên không còn tồn tại | Đối soát nguồn/đích và quyết định tạo lại hay kết thúc liên kết |
| Thao tác không được hỗ trợ | Đổi tích hợp theo khả năng, không giả lập bằng hành vi nguy hiểm |

Luôn đọc phản hồi SCIM và tài liệu provider trong ngữ cảnh cụ thể. Mã HTTP giúp phân loại nhưng không thay thế phân tích trạng thái thực tế.

### 10.3. Đối soát định kỳ vẫn cần thiết

Một feed sự kiện có thể bị thiếu, xử lý sai thứ tự hoặc có lỗi kéo dài. Cần định kỳ so sánh trạng thái mong muốn với trạng thái đích, đặc biệt là tài khoản bị khóa và quyền bị thu hồi.

Phân trang phải xử lý toàn bộ tập kết quả theo khả năng server. Không lấy trang đầu rồi coi là danh sách đầy đủ. Nếu dữ liệu thay đổi trong khi quét, cần thiết kế đối soát để không bỏ sót hoặc xóa nhầm.

Đồng bộ tăng dần bằng mốc thời gian, filter hoặc cơ chế thay đổi phải được provider hỗ trợ thật. Không giả định mọi server có feed tombstone cho tài khoản đã xóa hoặc chấp nhận mọi filter `meta.lastModified`.

### 10.4. Chặn tác động hàng loạt ngoài dự kiến

Có thể đặt các ngưỡng bảo vệ vận hành như: số tài khoản bị vô hiệu hóa/xóa bất thường, nguồn trả danh sách rỗng hoặc tỷ lệ lỗi vượt ngưỡng. Khi gặp, dừng phần tác động và điều tra theo runbook thay vì tiếp tục xóa toàn bộ đích.

Ngưỡng phải phù hợp quy mô và tình huống nghiệp vụ; nó không được làm mất đường khóa khẩn cấp các tài khoản thật sự cần thu hồi. Cần phân biệt sự cố feed với một đợt thay đổi có kế hoạch đã được xác nhận.

## 11. Quan sát và bằng chứng đồng bộ

Các chỉ số hữu ích gồm:

- Độ trễ từ thay đổi nguồn đến trạng thái đích được xác nhận.
- Số tài nguyên tạo/cập nhật/vô hiệu hóa/xóa thành công và thất bại.
- Số xung đột định danh và mục chờ xử lý.
- Backlog, retry, thời gian xử lý và lỗi theo loại.
- Sai lệch phát hiện qua đối soát.
- Thời gian hoàn tất thu hồi quyền cho tài khoản quan trọng.

Phân biệt “request đã được gửi”, “API trả thành công”, “đã đọc lại đúng trạng thái” và “truy cập đã bị chặn đúng yêu cầu”. Đây là các mốc khác nhau.

Log nên chứa định danh công việc, client/nguồn, realm, loại thao tác, ID tài nguyên theo chính sách và kết quả đã chuẩn hóa. Không ghi token, secret, mật khẩu hoặc toàn bộ hồ sơ người dùng khi chỉ cần biết thao tác thành công.

## 12. Ma trận kiểm thử trước khi vận hành

| Ca | Điều cần chứng minh |
|---|---|
| Tạo người dùng mới | Không thiếu thuộc tính bắt buộc; ID nguồn/đích được liên kết đúng |
| Chạy lại sau timeout | Không tạo tài khoản trùng hoặc ghi đè ngoài ý muốn |
| Đổi tên/email | Vẫn cập nhật đúng người dùng qua định danh ổn định |
| Trùng email/userName | Xung đột được xử lý an toàn, không gộp sai |
| Thuộc tính nhiều giá trị | Không mất giá trị hoặc đổi kiểu ngoài hợp đồng |
| PATCH/PUT | Chỉ tác động đúng phạm vi, không làm mất dữ liệu ngoài sở hữu |
| Thêm/gỡ group | Quyền được cấp và thu hồi đúng tại token/API |
| Group đổi tên | Không tạo nhóm dư hoặc để quyền cũ tồn tại |
| Người dùng federation | Hành vi đọc/ghi/xóa đúng giới hạn và không bị nguồn tái tạo ngoài dự kiến |
| Vô hiệu hóa | Đăng nhập mới, phiên và token có hành vi đã định |
| Sai realm/tenant | Connector không đọc hoặc sửa tài nguyên ngoài phạm vi |
| Thiếu quyền/sai audience | API từ chối và có lỗi chẩn đoán an toàn |
| Dữ liệu nhiều trang | Không bỏ sót tài nguyên, đối soát đúng khi dữ liệu biến động |
| Nguồn lỗi/trả rỗng | Không xóa hoặc khóa hàng loạt ngoài chủ đích |
| Thay đổi đồng thời/đến muộn | Không kích hoạt lại tài khoản hoặc khôi phục quyền đã thu hồi |
| Nâng cấp provider/Keycloak | Khả năng, schema, filter và định danh còn tương thích |

## 13. Tiêu chí sẵn sàng

- Đã xác định phiên bản, provider và chiều provisioning cụ thể.
- Discovery và các khả năng connector sử dụng đã được kiểm chứng.
- Có định danh nguồn ổn định và bảng liên kết có thể phục hồi.
- Quyền sở hữu thuộc tính, group và trạng thái tài khoản rõ ràng.
- Connector có quyền tối thiểu, đúng audience và bí mật được quản lý.
- Joiner/mover/leaver bao phủ cả tạo và thu hồi quyền.
- Retry, đối soát và ngưỡng tác động hàng loạt hoạt động.
- Có ca kiểm tra tài khoản federation, tenant và quyền bị từ chối.
- Hành vi phiên/token sau vô hiệu hóa được hiểu và đáp ứng yêu cầu.
- Có giám sát độ trễ và người xử lý các mục thất bại.

SCIM giúp chuẩn hóa cách đưa trạng thái danh tính đến một hệ thống đích. Khả năng đồng bộ đáng tin cậy chỉ hình thành khi chuẩn giao thức được kết hợp với đúng hỗ trợ phiên bản, nguồn dữ liệu có thẩm quyền, ánh xạ định danh và quy trình xác nhận quyền đã được cấp hoặc thu hồi thật sự.