# Giảm dữ liệu cá nhân và kích thước token

Một token nên mang đủ thông tin để bên nhận hoàn thành chức năng đã được cho phép. Nó không nên trở thành bản sao đầy đủ hồ sơ người dùng, cấu trúc tổ chức và mọi quyền của người đó trong realm.

Giảm dữ liệu trong token đồng thời giúp hạn chế phạm vi tiết lộ thông tin, giảm chi phí truyền và tránh lỗi do giới hạn header hoặc nơi lưu trữ. Tuy nhiên, cần làm theo hợp đồng xác thực và phân quyền: không xóa những claim cần thiết rồi để API phỏng đoán danh tính hoặc bỏ qua kiểm tra quyền.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt tính toàn vẹn của token ký với tính bí mật của dữ liệu.
- Lập danh mục claim theo mục đích, bên nhận và nguồn có thẩm quyền.
- Giảm dữ liệu hồ sơ, group và role được phát cho từng client.
- Đo kích thước token theo byte và tìm giới hạn thực tế trên đường truyền.
- Chọn giữa dữ liệu tự chứa trong token, UserInfo, API tra cứu và introspection theo kiến trúc.
- Thực hiện thay đổi mà không phá hợp đồng hoặc bỏ sót token cùng dữ liệu đã phát trước đó.

Bài học tập trung vào token OIDC/OAuth của Keycloak, đặc biệt access token dạng JWT, không phụ thuộc ngôn ngữ hay framework ứng dụng. Những khả năng như token tối giản hoặc mapper cho introspection cần được kiểm tra theo phiên bản và chế độ triển khai thực tế.

## 2. Token ký không phải một vùng lưu dữ liệu bí mật

JWT dạng ký thông thường có ba phần:

```text
header.payload.signature
```

Header và payload được mã hóa biểu diễn bằng base64url, không phải được che giấu bằng mã hóa nội dung. Bên giữ token thường có thể đọc payload.

Chữ ký giúp bên xác minh phát hiện thay đổi và kiểm tra nguồn phát hành theo cấu hình tin cậy. Nó không làm những dữ liệu sau trở nên bí mật:

```json
{
  "email": "person@example.invalid",
  "phone_number": "+84...",
  "groups": ["/internal/sensitive-project"],
  "employee_id": "000042"
}
```

HTTPS bảo vệ đường truyền giữa các điểm kết nối phù hợp. Nó không ngăn ứng dụng nhận token, tiện ích trình duyệt có quyền, log, công cụ theo dõi lỗi hoặc một thành phần bị xâm phạm đọc nội dung mà chúng đang giữ.

### Không giải quyết thừa dữ liệu chỉ bằng mã hóa

Mã hóa token hoặc assertion có thể phù hợp với một số mô hình, nhưng bên nhận được phép giải mã vẫn thấy dữ liệu. Mã hóa cũng không tự giải quyết việc token quá lớn và có thể thêm chi phí cùng yêu cầu quản lý khóa.

Trước hết hãy xác định dữ liệu nào thực sự cần được phát. Sau đó chọn cơ chế bảo vệ phù hợp cho dữ liệu còn lại.

## 3. Không chỉ email mới là dữ liệu cần hạn chế

Thông tin đáng cân nhắc gồm:

| Nhóm dữ liệu | Ví dụ | Rủi ro khi phát rộng |
|---|---|---|
| Liên hệ cá nhân | Email, số điện thoại, địa chỉ | Tăng số hệ thống có thể lưu hoặc tiết lộ |
| Định danh nghiệp vụ | Mã nhân viên, mã khách hàng | Liên kết dữ liệu giữa nhiều hệ thống |
| Tổ chức | Đơn vị, group, chức danh | Tiết lộ cấu trúc và quan hệ nội bộ |
| Đặc quyền | Role quản trị, quyền xuất dữ liệu | Lộ khả năng và mục tiêu có giá trị |
| Membership | Danh sách tenant, dự án | Tiết lộ quan hệ khách hàng hoặc công việc |
| Thông tin vận hành | Dữ liệu thiết bị, thuộc tính nội bộ | Tăng khả năng theo dõi và tương quan |
| Dữ liệu nhạy cảm không cần thiết | Lý do kỷ luật, ghi chú cá nhân | Tạo hậu quả không phục vụ xác thực hoặc quyền |

Một định danh giả danh như subject không tự trở thành dữ liệu vô danh. Nếu các hệ thống có thể liên kết nó với một người, vẫn cần quản trị việc sử dụng và lưu giữ phù hợp.

Không đưa mật khẩu, OTP, credential dịch vụ hoặc token của hệ thống khác vào claim để tiện chuyển tiếp.

## 4. Bắt đầu bằng danh mục claim

Với từng claim, ghi lại:

```text
Tên và schema
Nguồn dữ liệu
Ai được phép sửa nguồn
Client hoặc API nào cần nhận
Mục đích sử dụng
Có cần trong mọi yêu cầu không
Độ mới cần thiết
Nơi phát hành: access token, ID token hay UserInfo
Điều gì xảy ra nếu claim thiếu
```

Ví dụ:

| Claim | Nhu cầu | Hướng xử lý có thể phù hợp |
|---|---|---|
| `iss`, `sub` và claim xác minh cần thiết | Nhận diện nguồn và chủ thể theo hồ sơ token | Giữ theo hợp đồng, không xóa tùy tiện |
| `aud` | Ràng buộc bên nhận | Giữ đúng API, tránh audience thừa |
| Role của `orders-api` | Kiểm tra hành động tại API đơn hàng | Chỉ phát những role phù hợp ngữ cảnh |
| Email | Hiển thị liên hệ ở một màn hình | Không nhất thiết cần trong mọi access token |
| Toàn bộ group | Một ứng dụng chỉ cần một khả năng | Xem lại nhu cầu, có thể dùng role hoặc tra cứu thích hợp |
| Mọi tenant từng tham gia | Chỉ gọi một tenant hiện tại | Thiết kế phạm vi hẹp hoặc tra cứu membership |
| Ghi chú nội bộ | Không phục vụ luồng đang xét | Không phát |

Không chỉ hỏi “có ai đang đọc claim này không”. Cần hỏi “ai được phép đọc và vì sao claim phải đi cùng token này”.

## 5. Phân biệt ba nơi cung cấp dữ liệu

### Access token

Access token phục vụ API hoặc resource server theo kiến trúc ủy quyền. Nó cần dữ liệu để API xác minh và ra quyết định, không nhất thiết cần mọi thông tin dùng để trang trí giao diện.

### ID token

ID token phục vụ client OIDC nhận kết quả xác thực theo giao thức. Không dùng nó như một bản hồ sơ đầy đủ và không thay access token bằng ID token để gọi API.

### UserInfo hoặc API hồ sơ

Một số dữ liệu hồ sơ có thể được lấy qua UserInfo hoặc API hồ sơ khi thực sự cần, theo quyền và hợp đồng tương ứng. Điều này có thể giảm việc đính kèm dữ liệu vào mọi token và mọi lời gọi API.

Tuy nhiên, chuyển dữ liệu sang một endpoint không tự làm dữ liệu ít nhạy cảm hơn. Endpoint vẫn cần kiểm soát truy cập, giới hạn đầu ra, bảo vệ đường truyền và chính sách lưu giữ.

### Không phát cùng dữ liệu ở mọi nơi theo thói quen

Một mapper có thể có tùy chọn đưa claim vào nhiều loại đầu ra. Chỉ bật những nơi cần thiết. Nếu email chỉ cần cho màn hình tài khoản, không nên mặc định phát email trong token của mọi API nền.

## 6. Giảm role không liên quan bằng scope

Giả sử người dùng có:

```text
orders-api: order-reader
billing-api: invoice-approver
reporting-api: report-exporter
```

Client hiện tại chỉ cần gọi `orders-api`. Token không nhất thiết phải chứa hai nhóm quyền còn lại.

Những cấu hình cần xem:

- Full Scope Allowed của client.
- Role scope mappings riêng và qua client scopes có hiệu lực.
- Default client scopes và optional client scopes được yêu cầu.
- Mapper realm role và client role.
- Composite role có thể kéo thêm role thành phần.

Tắt Full Scope Allowed và cấu hình phạm vi tối thiểu giúp giới hạn những role có hiệu lực được phép biểu diễn theo cơ chế tương ứng. Điều đó không thu hồi role khỏi người dùng ở các ngữ cảnh khác.

### Không bỏ role cần thiết chỉ để token nhỏ

Nếu API đang cần một role để quyết định quyền, xóa mapper mà không thay hợp đồng có thể làm người dùng hợp lệ bị từ chối. Tệ hơn, nếu API coi thiếu role là được phép mặc định, thao tác giảm kích thước có thể tạo lỗ hổng.

Khi thay mô hình quyền, cập nhật nơi thực thi và kiểm tra cả những yêu cầu phải bị từ chối.

## 7. Group thường là nguồn tăng kích thước nhanh

Một group path có thể dài:

```text
/organization/region-south/departments/finance/projects/inventory/reviewers
```

Nếu token mang hàng chục hoặc hàng trăm đường dẫn, payload tăng nhanh. Danh sách này cũng tiết lộ cấu trúc nội bộ mà nhiều ứng dụng không cần biết.

Các hướng cần xem xét:

1. API có thực sự cần group, hay chỉ cần một số quyền hành động?
2. Có thể chỉ phát membership liên quan bằng cơ chế được hỗ trợ không?
3. Một role nhỏ có thể biểu diễn hợp đồng quyền ổn định hơn tên phòng ban không?
4. Membership lớn hoặc thay đổi nhanh có nên được tra cứu tại nguồn có thẩm quyền không?

### Không rút ngắn bằng cách làm mất nghĩa

Đổi full path thành tên group ngắn có thể làm hai group khác nhau trùng nhau:

```text
/departments/finance/reviewers
/departments/legal/reviewers
```

cùng thành:

```text
reviewers
```

Kích thước giảm nhưng namespace và ý nghĩa bị mất. Chỉ thay cách định danh khi có một hợp đồng thay thế rõ ràng và ứng dụng được cập nhật tương ứng.

Full Scope Allowed không phải bộ lọc group tổng quát. Mapper group cần được đánh giá riêng.

## 8. Thuộc tính người dùng: phát đúng trường, đúng kiểu

Một mapper có thể phát dữ liệu tùy chỉnh như `employee_id`, `cost_center` hoặc `tenant_ids`. Không nên gom toàn bộ attributes thành một object lớn chỉ vì ứng dụng có thể cần thêm trường sau này.

Ví dụ trước khi giảm:

```json
{
  "employee_id": "000042",
  "email": "person@example.invalid",
  "phone_number": "+84...",
  "cost_center": "FIN-02",
  "department_history": ["unit-a", "unit-b", "unit-c"],
  "internal_notes": "<du-lieu-khong-can-cho-api>",
  "tenant_ids": ["tenant-a", "tenant-b", "tenant-c"]
}
```

Với một API chỉ cần danh tính và quyền đọc tài nguyên, phần lớn dữ liệu trên có thể không cần đi cùng access token.

### Giữ schema ổn định

Không đổi kiểu chuỗi thành số hoặc mảng thành chuỗi phân tách bằng dấu phẩy chỉ để tiết kiệm vài ký tự. Một mã có số 0 ở đầu hoặc danh sách chứa ký tự đặc biệt có thể bị diễn giải sai.

Giảm claim thừa thường có giá trị hơn rút ngắn tên trường đến mức khó quản trị. Nếu cần đổi schema, thực hiện như một thay đổi hợp đồng có kiểm tra tương thích.

### Bảo vệ quyền ghi

Dữ liệu còn giữ lại để phân quyền phải có nguồn đáng tin cậy. Một token nhỏ chứa `is_admin=true` từ thuộc tính người dùng tự sửa vẫn là cấu hình không an toàn.

Tối thiểu hóa không thay thế việc xác minh nguồn và quyền ghi.

## 9. Default và optional scopes cho dữ liệu tối thiểu

Default client scope có thể áp dụng mà ứng dụng không gửi riêng tên trong yêu cầu. Vì vậy, một scope dùng chung chứa nhiều mapper có thể làm dữ liệu thừa xuất hiện ở nhiều client mà nhóm ứng dụng không nhận ra.

Optional client scope giúp chỉ yêu cầu một phần cấu hình khi cần, với điều kiện client được liên kết và các chính sách liên quan được đáp ứng.

Thiết kế minh họa:

```text
profile-lite:
  default cho những client thực sự cần tên hiển thị

work-contact:
  optional cho những client được phép lấy liên hệ công việc

orders-access:
  chỉ những mapper, role scope và audience cần cho API đơn hàng
```

Không phải dữ liệu nhạy cảm cứ đặt optional là đủ an toàn. Client được liên kết có thể yêu cầu scope đó; cần thêm quyền, consent nếu áp dụng và điều kiện nghiệp vụ phù hợp.

### Scope dùng chung cần được quản trị

Sửa mapper trong một scope dùng chung có thể làm thay đổi nhiều token cùng lúc. Khi thêm một trường hồ sơ, rà soát tất cả client liên kết, không chỉ ứng dụng đang có yêu cầu.

Đổi cấu hình gán scope cho client mới cũng không nên được coi là đã di chuyển mọi client cũ. Đối chiếu liên kết thực tế của từng client hoặc áp dụng một quy trình cập nhật có phạm vi rõ ràng.

## 10. Hiểu kích thước JWT theo byte

Một JWS compact thông thường có ba phần base64url ngăn bằng hai dấu chấm. Payload JSON lớn hơn sẽ làm token lớn hơn sau khi mã hóa biểu diễn.

Ước lượng khái quát:

```text
Kích thước token
  ≈ base64url(header)
    + base64url(payload)
    + base64url(signature)
    + hai dấu chấm
```

Base64url làm kích thước biểu diễn tăng xấp xỉ một phần ba so với dữ liệu nhị phân đầu vào, với khác biệt nhỏ do cách xử lý phần dư và padding.

Ví dụ nếu bỏ khoảng 3.000 byte dữ liệu JSON UTF-8 không cần thiết, riêng phần payload trong token có thể giảm xấp xỉ 4.000 ký tự base64url. Đây là ước lượng, không thay thế đo token thực tế.

### Số ký tự không phải số byte

Dữ liệu tiếng Việt hoặc ký tự Unicode có thể cần nhiều byte UTF-8 cho một ký tự. Đếm chiều dài chuỗi JSON theo ký tự không đủ để dự đoán kích thước header.

Chữ ký và header cũng chiếm chỗ. Không thay thuật toán ký hoặc bỏ kiểm tra bảo mật chỉ để giảm một phần kích thước; lựa chọn thuật toán phải đáp ứng hợp đồng và yêu cầu an toàn của hệ thống.

## 11. Đo kích thước mà không ghi token vào log

Một đoạn JavaScript minh họa khi token đã nằm trong bộ nhớ của công cụ thử nghiệm:

```javascript
const tokenBytes = new TextEncoder().encode(accessToken).length;
const authorizationValueBytes =
  new TextEncoder().encode("Bearer " + accessToken).length;

console.log({ tokenBytes, authorizationValueBytes });
```

Đoạn này chỉ in số đo, không in nội dung token. `accessToken` là giá trị được công cụ lấy qua luồng thử nghiệm phù hợp; không nhúng token thật trong mã nguồn để chạy ví dụ.

Để phân tích nguồn tăng kích thước, có thể đo riêng dữ liệu claim đã được xử lý trong môi trường bảo vệ, nhưng không gửi payload thật tới công cụ công khai.

### Đo trên những chủ thể đại diện

Không chỉ đo một người dùng ít quyền. Cần có:

- Người dùng có nhiều role qua composite.
- Người dùng thuộc nhiều group với path dài.
- Người có nhiều membership tenant.
- Dữ liệu hồ sơ có Unicode và giá trị dài hợp lệ.
- Service account với tập quyền lớn nhất được phê duyệt.
- Những tổ hợp optional scope mà client thực sự có thể yêu cầu.

Theo dõi phân bố và giá trị lớn nhất hợp lệ giúp phát hiện lỗi mà một token mẫu nhỏ không thể hiện.

## 12. Giới hạn nằm trên toàn bộ đường truyền

Một yêu cầu có thể đi qua:

```text
Trình duyệt hoặc client
  -> CDN/WAF
  -> load balancer
  -> reverse proxy
  -> API gateway
  -> web server
  -> ứng dụng
```

Mỗi thành phần có thể có giới hạn cho một header, tổng header, cookie hoặc dữ liệu yêu cầu. Không có một con số kích thước token an toàn phổ quát cho mọi đường truyền.

Khi đặt ngân sách, cần xét:

```text
Giới hạn một header có liên quan

và

Giới hạn tổng header
  trừ cookie, header truy vết, header khác
  trừ khoảng dự phòng vận hành
```

Ngoài token, trình duyệt có thể gửi nhiều cookie và các header khác. Một token vẫn vừa khi thử trực tiếp với API có thể thất bại khi đi qua đường sản xuất đầy đủ.

### Không giải quyết chỉ bằng tăng giới hạn

Tăng giới hạn có thể là một phần điều chỉnh hạ tầng hợp lệ, nhưng không thay thế việc loại dữ liệu thừa. Nó cũng cần đánh giá bộ nhớ, hiệu năng và các giới hạn khác trên đường truyền.

Nén body không tự làm Authorization header nhỏ lại. Các cơ chế truyền hoặc nén header của giao thức cũng không phải lý do bỏ qua giới hạn cấu hình và dữ liệu được phát.

## 13. Token trong cookie và phiên ứng dụng

Một số ứng dụng lưu token hoặc trạng thái phiên trong cookie. Trình duyệt và hạ tầng có giới hạn cho cookie cùng tổng header; nhét nhiều token lớn vào cookie có thể làm yêu cầu tăng mạnh.

Một lựa chọn kiến trúc có thể là backend giữ token, còn trình duyệt giữ một định danh phiên gọn. Tuy nhiên, cách này thêm trách nhiệm quản lý phiên phía máy chủ, cookie, CSRF và bảo vệ backend.

Không phải chuyển một token lớn sang cookie mã hóa là đã giảm kích thước. Nếu toàn bộ dữ liệu vẫn nằm trong cookie, chi phí có thể còn tăng.

Thiết kế lưu trữ cần dựa trên loại ứng dụng, mô hình tấn công và khả năng vận hành. Không đưa access token vào URL để tránh giới hạn header, vì URL dễ xuất hiện trong lịch sử, log và các thành phần quan sát.

## 14. Khi nào nên tra cứu dữ liệu thay vì nhúng vào token?

| Đặc điểm dữ liệu | Hướng xem xét |
|---|---|
| Nhỏ, ổn định và cần cho hầu hết quyết định của API | Có thể phù hợp với token tự chứa |
| Chỉ cần ở một màn hình hồ sơ | UserInfo hoặc API hồ sơ theo hợp đồng |
| Rất nhiều membership hoặc quyền chi tiết | Dịch vụ tra cứu hoặc mô hình ủy quyền phù hợp |
| Thay đổi nhanh, yêu cầu thu hồi gần thời điểm thực | Kiểm tra trạng thái tại nguồn có thẩm quyền theo kiến trúc |
| Nhạy cảm và nhiều API không cần biết | Hạn chế phát, chỉ cung cấp cho bên có nhu cầu |

Tra cứu có chi phí: độ trễ, phụ thuộc khả dụng, credential dịch vụ và chính sách cache. Cần quyết định hành vi khi nguồn không khả dụng, đặc biệt đối với thao tác nhạy cảm.

### Cache không được làm mất mục tiêu độ mới

Nếu tra cứu membership rồi cache quá lâu, quyền đã thu hồi vẫn có thể được dùng trong khoảng cache. Thiết kế thời gian cache dựa trên yêu cầu nghiệp vụ và thu hồi, không chỉ dựa trên giảm số request.

Không quay sang phát mọi dữ liệu trong token dài hạn chỉ để tránh một dịch vụ chưa được thiết kế tốt. Hãy so sánh các phương án với nhu cầu thực tế.

## 15. Token tối giản và introspection

Một số phiên bản hoặc chế độ Keycloak hỗ trợ những lựa chọn token tối giản và cách đưa claim vào kết quả introspection theo cấu hình mapper. Nếu sử dụng, cần kiểm tra đúng khả năng của triển khai, không áp dụng một bộ cờ lấy từ phiên bản khác.

Ý tưởng kiến trúc:

```text
Token mang ít dữ liệu hơn
    -> API dùng cơ chế xác minh phù hợp
    -> khi cần, lấy trạng thái hoặc claim từ endpoint tin cậy
```

Introspection không tự là một lệnh gọi công khai để mọi ứng dụng đọc toàn bộ dữ liệu. Cần xác thực và phân quyền caller theo khả năng máy chủ, bảo vệ kết nối, quản lý cache và kiểm tra những trường như trạng thái hoạt động, issuer/audience cùng quyền theo hợp đồng.

Không giả định một kết quả active là đủ cho mọi API. Token vẫn phải đúng đối tượng nhận và đủ quyền tài nguyên.

### Đây là thay đổi kiến trúc, không chỉ giảm một trường JSON

API đang xác minh JWT tự chứa có thể không còn đủ dữ liệu nếu chuyển sang token tối giản. Cần cập nhật cơ chế xác minh, theo dõi độ trễ và khả dụng, cùng hành vi khi backchannel không hoạt động.

Chọn phương án sau khi xác định dữ liệu cần thiết và yêu cầu độ mới, thay vì chỉ tìm cách giảm số byte bằng mọi giá.

## 16. Ví dụ trước và sau khi tối thiểu hóa

Giả sử một ứng dụng kho chỉ gọi API đơn hàng, nhưng token đang chứa:

```text
Thông tin xác minh token cần thiết
Tên, email, điện thoại và địa chỉ
Mã nhân viên và lịch sử đơn vị
Role của đơn hàng, hóa đơn, tuyển dụng và báo cáo
Toàn bộ group path
Danh sách mọi tenant từng tham gia
```

Sau rà soát, hợp đồng mục tiêu có thể là:

```text
Thông tin xác minh và danh tính cần thiết
Audience của orders-api
Role đơn hàng phù hợp
Dữ liệu phạm vi cần thiết cho API theo nguồn có thẩm quyền
```

Tên hiển thị được cung cấp cho client ở đầu ra phù hợp; thông tin liên hệ chỉ lấy khi chức năng liên hệ thực sự cần; membership lớn được giải quyết theo một cơ chế quyền đã thiết kế.

### Điều kiện để thay đổi có ý nghĩa

- API vẫn nhận đủ dữ liệu để từ chối truy cập không hợp lệ.
- Dữ liệu còn lại không bị đổi kiểu hoặc mất namespace.
- Những ứng dụng khác không phụ thuộc mapper bị xóa một cách ngoài dự kiến.
- Token mới giảm byte thực tế ở các trường hợp đại diện.
- Thử nghiệm trên đường truyền đầy đủ, không chỉ trong một công cụ giải mã.

## 17. Quy trình triển khai thay đổi

### Bước 1: đo và tìm nguồn

Đo token thực tế đã được bảo vệ trong môi trường phù hợp. Tìm claim nào lớn và mapper hoặc scope nào tạo nó.

### Bước 2: chốt hợp đồng tối thiểu

Làm rõ dữ liệu xác minh, quyền hành động, tenant và dữ liệu giao diện. Không gỡ claim mà chưa biết ứng dụng nào sử dụng.

### Bước 3: sửa nguồn cấu hình đúng lớp

Có thể cần thay liên kết scope, mapper, Full Scope Allowed, role scope hoặc một mô hình dữ liệu lớn. Đừng thu hồi quyền người dùng nếu mục tiêu chỉ là không phát quyền đó cho một client không liên quan.

### Bước 4: kiểm tra cho phép và từ chối

Người hợp lệ vẫn làm được việc. Người thiếu quyền, sai audience hoặc khác tenant vẫn bị chặn. Dữ liệu hồ sơ không bị phát cho client không có nhu cầu.

### Bước 5: đo sau thay đổi

So sánh byte của token cùng request thực tế. Kiểm tra những người dùng và tổ hợp scope lớn nhất hợp lệ.

### Bước 6: áp dụng và theo dõi

Theo dõi lỗi xác minh token, lỗi thiếu claim, lỗi header/cookie và thời gian tra cứu nếu kiến trúc thay đổi. Cập nhật template và nguồn cấu hình tự động để tránh phát lại dữ liệu thừa sau triển khai.

## 18. Token cũ và dữ liệu đã đến ứng dụng

Gỡ mapper không viết lại token đã phát hành. Một JWT cũ vẫn có thể chứa email, group hoặc role đã bị loại khỏi cấu hình mới.

Thay đổi cần xem xét:

- Thời hạn access token và phiên liên quan.
- Refresh theo cấu hình và những giao dịch cấp token tiếp theo.
- Offline access nếu đang sử dụng.
- Token được lưu trong cache hoặc công cụ vận hành.
- Dữ liệu đã được ứng dụng chép sang cơ sở dữ liệu, log hay hệ thống phân tích.

Không coi token mới gọn hơn là bằng chứng dữ liệu cũ đã bị xóa ở mọi nơi. Chính sách lưu giữ và xóa dữ liệu tại ứng dụng là một công việc riêng.

Nếu token từng chứa bí mật không nên được phát, chỉ gỡ mapper có thể chưa đủ. Cần xử lý credential hoặc phạm vi truy cập tương ứng theo bằng chứng thực tế.

## 19. Ma trận kiểm tra tối thiểu hóa

| Trường hợp | Điều cần xác minh |
|---|---|
| Người dùng ít quyền | Token nhỏ, đủ hợp đồng nền |
| Người có nhiều group/composite | Không mang quyền và cấu trúc không liên quan |
| Hồ sơ Unicode dài hợp lệ | Đo theo UTF-8, schema vẫn đúng |
| Nhiều tenant | Không tạo danh sách không kiểm soát hoặc lộ dữ liệu ngoài nhu cầu |
| Optional scopes kết hợp | Token vẫn trong ngân sách đã thiết kế |
| ID token so với access token | Mỗi loại chỉ nhận claim cần thiết |
| Service account | Không mang hồ sơ nhân viên không liên quan |
| Thiếu claim bị loại | Ứng dụng không chuyển sang cho phép mặc định |
| Sai audience và thiếu role | API vẫn từ chối |
| Đường CDN/proxy/gateway đầy đủ | Không vượt giới hạn thực tế |
| Token cũ và token mới | Hiểu phạm vi dữ liệu còn tồn tại |
| Tra cứu không khả dụng hoặc cache cũ | Hành vi đáp ứng chính sách quyền và độ mới |

Với SAML, nguyên tắc hạn chế attribute, group và dữ liệu cá nhân cũng áp dụng. Tuy nhiên, cần đo assertion cùng binding thực tế, giữ những thành phần bắt buộc để SP xác minh, và không dùng trực tiếp ngân sách Authorization header của JWT cho mọi thông điệp SAML.

## 20. Quản trị lâu dài

Mỗi claim nên có chủ sở hữu và lý do tồn tại. Khi thêm mapper mới, cần xem xét bên nhận, loại token, kích thước và quyền ghi nguồn, thay vì chỉ kiểm tra claim đã xuất hiện.

Một bảng theo dõi có thể gồm:

```text
Client hoặc nhóm client
Audience và API đích
Danh mục claim được chấp nhận
Nguồn mapper/scope
Ngân sách kích thước theo đường truyền
Kết quả đo ở các chủ thể đại diện
Thời gian rà soát và bên chịu trách nhiệm
```

Theo dõi số đo tổng hợp, chẳng hạn phân bố kích thước theo client hoặc luồng, giúp phát hiện tăng trưởng. Không cần ghi token hoặc định danh cá nhân vào mọi metric để thực hiện việc này.

Khi đổi scope dùng chung, review các client liên kết. Khi một ứng dụng ngừng dùng một claim, loại bỏ cấu hình không còn cần thiết và kiểm tra dữ liệu đã lưu theo chính sách.

## 21. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| JWT có chữ ký nên payload bí mật | Hạn chế dữ liệu và bảo vệ nơi giữ token |
| Phát mọi thuộc tính để ứng dụng tự chọn | Chốt hợp đồng tối thiểu cho từng bên nhận |
| Chỉ tối ưu số ký tự JSON | Đo byte UTF-8 và token sau mã hóa biểu diễn |
| Tăng mọi giới hạn header thay cho rà soát claim | Loại dữ liệu thừa và kiểm tra toàn đường truyền |
| Rút group path thành tên trùng nhau | Giữ định danh không mơ hồ hoặc thiết kế hợp đồng thay thế |
| Bỏ role rồi cho phép khi thiếu claim | Giữ nguyên tắc từ chối khi không đủ điều kiện |
| Optional nghĩa là dữ liệu không thể bị yêu cầu ngoài giao diện | Kiểm soát liên kết, quyền và chính sách thực tế |
| Token tối giản không cần thay API | Cập nhật cơ chế xác minh, dữ liệu và khả dụng backchannel |
| Gỡ mapper làm dữ liệu cũ biến mất | Xử lý token cũ và bản sao tại ứng dụng riêng |
| Thu nhỏ token bằng cách đổi thuật toán thiếu đánh giá | Giữ yêu cầu an toàn và tương thích thuật toán |

## 22. Câu hỏi tự đánh giá

1. Chữ ký JWT bảo vệ điều gì và không bảo vệ điều gì đối với dữ liệu cá nhân?
2. Vì sao role và group cũng có thể là dữ liệu cần hạn chế?
3. Những claim nào một API cần để xác minh và phân quyền, khác với dữ liệu giao diện?
4. Full Scope Allowed và role scope mappings giúp giảm token ở lớp nào?
5. Tại sao full path của group có thể lớn nhưng không nên rút gọn tùy tiện?
6. Cần đo gì để xác định một token vượt giới hạn đường truyền?
7. Chuyển hồ sơ sang UserInfo hoặc API tra cứu tạo thêm những yêu cầu vận hành nào?
8. Khi nào dữ liệu thay đổi nhanh nên được kiểm tra ngoài token tự chứa?
9. Vì sao token mới đã giảm dữ liệu chưa chứng minh dữ liệu cũ đã được xóa?
10. Bộ kiểm tra cần có những chủ thể và tổ hợp scope nào để tránh kết luận từ một token nhỏ?

Tối thiểu hóa token bắt đầu từ mục đích sử dụng dữ liệu, không chỉ từ số byte. Giữ những claim cần cho xác minh và quyền, loại dữ liệu không liên quan, phát đúng đầu ra và đo trên đường truyền thực tế. Một token gọn, có hợp đồng rõ ràng giúp giảm phạm vi tiết lộ và làm hệ thống dễ vận hành hơn mà vẫn giữ đủ điều kiện từ chối truy cập sai.