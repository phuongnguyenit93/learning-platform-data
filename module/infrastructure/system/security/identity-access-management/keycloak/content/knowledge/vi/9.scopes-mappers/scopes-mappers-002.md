# Default client scope và optional client scope

Client scope trong Keycloak là một cấu hình có thể dùng lại cho nhiều client, thường tập hợp protocol mappers, role scope mappings và những thiết lập liên quan. Khi liên kết một client scope với một client, cách liên kết quyết định nó được áp dụng mặc định hay chỉ được chọn khi client yêu cầu phù hợp.

Default client scope giúp áp dụng một hợp đồng dữ liệu nền nhất quán. Optional client scope giúp ứng dụng yêu cầu thêm dữ liệu hoặc phạm vi đã được cho phép khi có nhu cầu. Hai lựa chọn này điều khiển việc áp dụng cấu hình; chúng không tự cấp role nghiệp vụ cho người dùng.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt đối tượng client scope với kiểu liên kết default hoặc optional của nó.
- Dự đoán mapper và role scope nào có thể được áp dụng cho một yêu cầu OIDC.
- Đọc claim `scope` mà không nhầm nó với toàn bộ cấu hình hiệu lực.
- Chọn dữ liệu nền tối thiểu và dữ liệu chỉ nên yêu cầu khi cần.
- Hiểu quan hệ giữa scope, role, consent và audience.
- Kiểm tra tác động khi một scope được dùng chung hoặc khi cấu hình scope thay đổi.

Bài học tập trung vào OIDC trong Keycloak, không phụ thuộc ngôn ngữ hay framework ứng dụng. Với SAML, client scopes và mapper có ngữ cảnh giao thức riêng; không dùng nguyên cách yêu cầu `scope` trong OIDC để suy luận cho SAML.

## 2. Client scope là cấu hình, scope trong yêu cầu là tham số giao thức

Hai khái niệm có liên quan nhưng không phải cùng một đối tượng.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Client scope trong Keycloak | `work-contact` | Đối tượng cấu hình chứa mapper và role scope mappings |
| Liên kết client scope | `work-contact` được liên kết optional với `employee-portal` | Cho biết client đó áp dụng scope theo cách nào |
| Tham số OIDC `scope` | `scope=openid work-contact` | Những scope mà client yêu cầu trong một giao dịch |
| Claim `scope` trong access token | `"scope": "openid work-contact"` | Biểu diễn scope theo quy tắc phát token và cấu hình |
| Role của người dùng | `orders-api:order-reader` | Quyền hoặc vai trò được cấp cho chủ thể |

Một client scope có thể chỉ chứa mapper hồ sơ, chỉ chứa role scope mappings hoặc kết hợp nhiều cấu hình cần đi cùng nhau.

Ví dụ:

```text
Client scope: work-contact
  mapper:
    thuộc tính workPhone -> claim work_phone

Client scope: orders-read
  role scope mapping:
    orders-api: order-reader
  mapper liên quan:
    các claim cần cho hợp đồng gọi API, theo thiết kế
```

Không tạo một tên scope rồi giả định Keycloak tự hiểu nó là quyền hoặc tự biết claim nào cần phát. Ý nghĩa đến từ cấu hình liên quan và chính sách ứng dụng.

## 3. Default và optional là cách liên kết với từng client

Một client scope không nhất thiết chỉ có một cách sử dụng cho toàn realm. Cùng đối tượng có thể được liên kết theo cách khác nhau với các client khác nhau.

```text
Client scope: work-contact

employee-directory
  -> work-contact: default

employee-portal
  -> work-contact: optional

external-support
  -> không liên kết work-contact
```

Ứng dụng danh bạ có thể luôn cần thông tin liên hệ công việc; cổng nhân viên chỉ cần khi mở chức năng liên quan; ứng dụng hỗ trợ bên ngoài không nên nhận dữ liệu đó.

Không nên hiểu tên “default client scope” là một loại role mặc định hoặc một thuộc tính của người dùng. Đó là cách áp dụng cấu hình cho client nhận token.

## 4. Default client scope: áp dụng không cần yêu cầu riêng bằng tên

Một default client scope được áp dụng theo liên kết mặc định của client khi các điều kiện sử dụng liên quan được đáp ứng. Client không phải luôn thêm tên scope đó vào tham số `scope` để mapper của nó có hiệu lực.

Giả sử `employee-portal` có:

```text
Default client scopes:
  profile-lite

Optional client scopes:
  work-contact
```

`profile-lite` có mapper cho tên hiển thị và được cấu hình đưa vào loại đầu ra mà ứng dụng sử dụng.

Yêu cầu:

```text
scope=openid
```

vẫn có thể nhận claim tên hiển thị từ `profile-lite`. Không thấy tên `profile-lite` trong yêu cầu không có nghĩa mapper chưa chạy.

### Default không có nghĩa luôn có mọi claim

Claim chỉ xuất hiện khi những điều kiện tương ứng được đáp ứng, chẳng hạn:

- Client scope được phép áp dụng cho chủ thể và ngữ cảnh đó.
- Mapper thực sự có hiệu lực.
- Mapper được bật cho loại token hoặc đầu ra đang xem.
- Nguồn dữ liệu có giá trị phù hợp.
- Các chính sách hoặc cơ chế phát token không loại bỏ dữ liệu đó.

Nếu người dùng không có số điện thoại, một mapper đọc số điện thoại không tự tạo ra dữ liệu hợp lệ. Nếu mapper chỉ áp dụng cho UserInfo, không nên tìm claim đó trong access token rồi kết luận scope không hoạt động.

### Hệ quả về dữ liệu tối thiểu

Đặt một scope làm default làm tăng khả năng mọi giao dịch của client nhận dữ liệu trong scope đó. Chỉ dùng cho dữ liệu thực sự cần làm nền cho chức năng của client.

Không đưa toàn bộ hồ sơ, group và role vào một scope mặc định dùng chung chỉ vì các ứng dụng có thể bỏ qua phần không dùng.

## 5. Optional client scope: được yêu cầu khi có nhu cầu

Optional client scope được liên kết để client có thể yêu cầu sử dụng theo cơ chế của giao thức. Trong OIDC, client thường gửi tên của nó trong tham số `scope` cùng những scope khác.

Ví dụ:

```text
scope=openid work-contact
```

Nếu `work-contact` đã được liên kết optional với `employee-portal` và các điều kiện áp dụng được đáp ứng, mapper của nó có thể bổ sung `work_phone` vào đầu ra đã cấu hình.

Nếu yêu cầu chỉ có:

```text
scope=openid
```

thì không nên kỳ vọng `work-contact` được áp dụng chỉ vì nó nằm trong danh sách optional của client.

### Optional không có nghĩa tùy ý cho mọi client

Client khác không được liên kết với `work-contact` không tự nhận cùng cấu hình chỉ bằng việc biết tên và gửi tên đó.

Hành vi báo lỗi hoặc bỏ qua scope không được chấp nhận cần được kiểm tra theo ngữ cảnh và phiên bản. Tiêu chí an toàn là không phát dữ liệu hoặc quyền ngoài hợp đồng chỉ vì người gọi tự khai báo một chuỗi scope.

### Optional không phải cơ chế giữ bí mật tên quyền

Tên scope không phải bí mật. Một client được phép yêu cầu scope có thể gửi tên đó mà không cần người dùng đi đúng một nút trên giao diện ứng dụng.

Nếu dữ liệu không nên được client nhận trong bất kỳ trường hợp nào, đừng liên kết scope chỉ vì ứng dụng thông thường “sẽ không yêu cầu”. Nếu cần thêm điều kiện nghiệp vụ, phải có chính sách phù hợp, không chỉ dựa vào trạng thái giao diện.

## 6. Bảng so sánh trực tiếp

| Tiêu chí | Default client scope | Optional client scope |
|---|---|---|
| Cách áp dụng | Theo liên kết mặc định khi đủ điều kiện | Khi được yêu cầu và chấp nhận theo cấu hình |
| Có cần luôn gửi tên trong yêu cầu | Không | Thông thường có với cách yêu cầu OIDC tương ứng |
| Mục đích phù hợp | Dữ liệu và cấu hình nền client luôn cần | Dữ liệu hoặc phạm vi chỉ cần cho một số chức năng |
| Có tự gán role cho người dùng | Không | Không |
| Có bảo đảm claim xuất hiện trong mọi token | Không | Không |
| Có tự bắt buộc màn hình consent mỗi lần | Không | Không |
| Có thể chứa mapper và role scope mapping | Có | Có |
| Có thể ảnh hưởng nhiều client khi sửa đối tượng dùng chung | Có | Có |
| Rủi ro nổi bật | Phát dữ liệu rộng trong nhiều giao dịch | Cấp khả năng yêu cầu dữ liệu mà client không nên nhận |

Sự khác nhau chính là thời điểm và điều kiện chọn áp dụng, không phải một bên “an toàn” còn một bên “nguy hiểm”. Cả hai cần phạm vi hợp lý và kiểm tra đầu ra.

## 7. Claim scope không phải ảnh chụp đầy đủ cấu hình hiệu lực

Keycloak có thiết lập liên quan đến việc đưa tên client scope vào claim `scope`. Vì vậy, một client scope có hiệu lực không nhất thiết luôn xuất hiện như một từ trong chuỗi `scope`.

Ví dụ giả định:

```text
profile-lite:
  được liên kết default
  mapper tên hiển thị có hiệu lực
  không đưa tên client scope vào claim scope
```

Access token vẫn có thể chứa claim do mapper tạo, nhưng chuỗi `scope` không có `profile-lite`.

Ngược lại, thấy một tên trong `scope` không chứng minh một claim cụ thể chắc chắn tồn tại hoặc người dùng chắc chắn có một role cụ thể.

Khi chẩn đoán, kiểm tra cả:

```text
Tham số yêu cầu
Liên kết default/optional của client
Điều kiện được dùng client scope
Mapper và loại đầu ra
Role scope mappings
Cấu hình đưa tên vào claim scope
Payload thực tế
```

Đừng xác định cấu hình chỉ bằng cách tìm một từ trong access token.

## 8. Điều kiện dùng client scope và role scope mappings

Default hoặc optional không có nghĩa bỏ qua mọi điều kiện sử dụng. Trong cơ chế client scope của Keycloak, role scope mappings có thể tham gia xác định chủ thể có được sử dụng client scope đó hay không.

Một điểm cần hiểu là client scope có role scope mappings không nên được diễn giải thành điều kiện “phải có tất cả role trong danh sách”. Trong mô hình tiêu chuẩn, việc có role phù hợp trong phạm vi được xét, gồm những quan hệ composite liên quan, có thể đủ để client scope được phép áp dụng. Client scope không có role scope mappings thường không tạo ra bộ lọc người dùng theo role theo cách này.

Cần kiểm tra hành vi cụ thể của phiên bản và chủ thể đang dùng, đặc biệt với composite và service account.

### Ví dụ tránh hiểu sai điều kiện AND

Giả sử `billing-access` có role scope mappings:

```text
billing-api: invoice-reader
billing-api: invoice-approver
```

Không dùng cấu hình này như cách chứng minh người dùng có đồng thời cả hai role. Một người chỉ có `invoice-reader` có thể đáp ứng điều kiện liên quan để scope được dùng, nhưng không vì thế tự nhận `invoice-approver`.

API muốn yêu cầu quyền phê duyệt phải kiểm tra đúng role hoặc chính sách phê duyệt. Nếu cần đồng thời nhiều điều kiện, hãy thể hiện chúng rõ ràng tại lớp quyết định phù hợp.

### Mapper trong scope cũng cần được xem xét

Nếu cùng scope có mapper dữ liệu nhạy cảm, điều kiện cho phép áp dụng scope có thể làm mapper đó được sử dụng cho những người đáp ứng phạm vi role liên quan. Vì vậy, không gom dữ liệu chỉ dành cho người phê duyệt vào một scope có thể dùng bởi người chỉ có quyền đọc nếu đó không phải ý định.

Một cách giảm nhầm lẫn là tách scope theo hợp đồng dữ liệu hoặc quyền rõ ràng, thay vì dùng một scope lớn cho nhiều nhóm có yêu cầu khác nhau.

## 9. Client scope không cấp role nghiệp vụ

Giả sử người dùng Nam không có `orders-api:order-reader`, còn Linh có role này qua group đã được phê duyệt.

Client scope `orders-read` cho phép biểu diễn `order-reader` theo role scope mapping và có mapper thích hợp.

| Chủ thể | Yêu cầu `orders-read` | Điều không được suy ra |
|---|---|---|
| Linh có role | Role có thể được đưa vào token nếu scope và mapper áp dụng | Không tự được đọc mọi đơn hàng ở mọi tenant |
| Nam không có role | Không tự nhận `order-reader` chỉ vì đã gửi tên scope | Scope không phải thao tác cấp role |

Phân biệt hai thay đổi:

- Gán role cho người dùng hoặc group: thay đổi quyền có hiệu lực của chủ thể.
- Liên kết hoặc yêu cầu client scope: thay đổi cấu hình có thể áp dụng cho token của ngữ cảnh client.

Nếu token thiếu quyền, cần xác định thiếu ở lớp nào. Đặt mọi client scope thành default hoặc bật Full Scope Allowed để “cho đủ” có thể tạo một token rộng hơn nhiều so với nhu cầu.

## 10. Quan hệ với Full Scope Allowed và composite

Full Scope Allowed ảnh hưởng việc giới hạn role có hiệu lực được phép biểu diễn cho client. Khi tắt, các role scope mappings của client và client scopes có hiệu lực trở thành phần quan trọng của phạm vi cho phép.

Ví dụ:

```text
Người dùng có:
  operations-staff
    -> orders-api: order-reader
    -> orders-api: order-editor
    -> reporting-api: report-reader

Client yêu cầu:
  scope=openid orders-read

orders-read cho phép:
  orders-api: order-reader
```

Mục tiêu là chỉ biểu diễn quyền đọc đơn hàng trong token này, dù người dùng có thêm quyền ở những ngữ cảnh khác.

Nếu client scope chứa một composite lớn trong role scope mappings, cần mở rộng đồ thị để đánh giá quyền thực tế. Thêm role thành phần vào composite có thể làm phạm vi token thay đổi mà không sửa liên kết default/optional của client.

Nếu Full Scope Allowed đang bật, không nên xem một optional scope có danh sách role nhỏ là bằng chứng toàn bộ token đã bị giới hạn vào danh sách đó. Phải kiểm tra cấu hình đầy đủ và payload thực tế.

## 11. Consent là một lớp riêng

Optional client scope thường liên quan đến trải nghiệm xin thêm dữ liệu, nhưng “optional” không đồng nghĩa Keycloak tự hiển thị một hộp thoại chấp thuận riêng mỗi lần.

Consent phụ thuộc cấu hình client, cấu hình hiển thị và nội dung consent của client scope, trạng thái chấp thuận đã có cùng những điều kiện triển khai liên quan.

Cần tách ba câu hỏi:

1. Client có được liên kết và yêu cầu scope này không?
2. Chủ thể và ngữ cảnh có được phép dùng scope không?
3. Cần có sự chấp thuận nào của người dùng, và hệ thống có thực thi nó không?

### Consent không thay thế phân quyền dữ liệu

Người dùng chấp thuận cho ứng dụng đọc một thông tin không có nghĩa họ có quyền tiết lộ dữ liệu của người khác hoặc tự phê duyệt quyền nghiệp vụ.

Tương tự, trong client credentials không có một người dùng tương tác để bấm chấp thuận như luồng trình duyệt. Danh tính dịch vụ cần quyền được phê duyệt và cấu hình scope phù hợp riêng.

Với dữ liệu nhạy cảm, cần kiểm tra cả màn hình consent, đầu ra token và hành vi khi đã có consent từ một lần trước. Không chỉ chụp một màn hình lần đầu rồi kết luận chính sách đã đúng trong mọi phiên.

## 12. Ví dụ hợp đồng scope cho cổng nhân viên

Giả sử `employee-portal` có ba nhu cầu:

- Luôn cần tên hiển thị để dựng giao diện tài khoản.
- Chỉ cần số điện thoại công việc khi người dùng mở màn hình liên hệ.
- Chỉ cần token đọc đơn hàng khi mở chức năng theo dõi đơn.

Thiết kế minh họa:

| Client scope | Kiểu liên kết | Cấu hình chính |
|---|---|---|
| `profile-lite` | Default | Mapper tên hiển thị tối thiểu |
| `work-contact` | Optional | Mapper thuộc tính liên hệ công việc đã được quản lý |
| `orders-read` | Optional | Role scope, mapper và audience phù hợp với API đơn hàng theo thiết kế |

### Giao dịch đăng nhập cơ bản

```text
scope=openid
```

Khi các điều kiện được đáp ứng, client vẫn nhận đầu ra nền từ `profile-lite`. Không yêu cầu thêm dữ liệu liên hệ hoặc phạm vi đơn hàng ngoài nhu cầu.

### Giao dịch cần thông tin liên hệ

```text
scope=openid work-contact
```

Ứng dụng thực hiện giao dịch theo luồng được hỗ trợ và chính sách consent nếu có. Không tự coi việc người dùng đang có phiên ứng dụng là đã hoàn tất mọi yêu cầu chấp thuận bổ sung.

### Giao dịch cần gọi API đơn hàng

```text
scope=openid orders-read
```

Nếu người dùng có role phù hợp và các cấu hình áp dụng, access token có thể có dạng:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "aud": ["orders-api"],
  "scope": "openid orders-read",
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

Ví dụ đã rút gọn và giả định các thiết lập hiển thị tên scope cùng mapper audience tương ứng. Nó không khẳng định mọi realm tự tạo payload này chỉ bằng việc đặt tên `orders-read`.

Audience phải được cấu hình và kiểm tra riêng. Một role scope mapping không phải bằng chứng token chắc chắn có đối tượng nhận đúng.

## 13. Default client scopes ở cấp realm và liên kết của client hiện tại

Keycloak có cấu hình những client scope được gán mặc định khi tạo client mới, với kiểu liên kết tương ứng theo khả năng quản trị.

Cần phân biệt:

```text
Mẫu áp dụng cho client sẽ được tạo

và

Danh sách scope đang liên kết với một client đã tồn tại
```

Thay đổi cấu hình dùng cho client mới không nên được coi là đã tự di chuyển mọi client hiện tại. Nếu muốn thay đổi toàn bộ tập client, cần một thao tác hoặc quy trình áp dụng rõ ràng, rồi đọc lại các liên kết thực tế.

Ngược lại, sửa nội dung một đối tượng client scope dùng chung có thể tác động đến nhiều client đang liên kết đối tượng đó. Đây là thay đổi nội dung, khác với thay đổi mẫu gán cho client mới.

### Ba loại thay đổi có phạm vi khác nhau

| Thay đổi | Phạm vi cần đánh giá |
|---|---|
| Đổi kiểu liên kết một scope từ optional sang default trên client A | Các giao dịch của A có thể tự nhận thêm cấu hình |
| Sửa mapper trong một scope dùng chung | Những client đang sử dụng scope đó khi nó có hiệu lực |
| Đổi danh sách realm dùng để gán cho client mới | Những client được tạo theo cấu hình đó; client cũ cần kiểm tra riêng |

Công cụ import hoặc provisioning có thể chủ động áp dụng lại cấu hình cho client cũ. Phải biết nguồn có thẩm quyền và hành vi của công cụ thay vì chỉ nhìn Admin Console tại một thời điểm.

## 14. Mapper, loại token và dữ liệu thực tế

Một client scope có thể có mapper cho những đầu ra khác nhau. Khi kiểm tra, cần xác định rõ đang xem:

- Access token.
- ID token.
- UserInfo hoặc đầu ra tương ứng được cấu hình.

Scope có hiệu lực không bảo đảm tất cả dữ liệu xuất hiện ở cả ba nơi. Một mapper có thể chỉ đưa claim vào một loại token, và nguồn dữ liệu có thể chưa có giá trị.

Không dùng ID token để gọi API chỉ vì nó có một claim role. API cần access token và hợp đồng xác minh phù hợp.

### Dữ liệu được ký chưa chắc là dữ liệu có thẩm quyền nghiệp vụ

Nếu một mapper lấy `department` từ thuộc tính mà người dùng tự sửa, chữ ký token chỉ bảo vệ nội dung được phát hành; nó không biến trường đó thành bằng chứng người dùng đã được phòng nhân sự xác nhận.

Với những claim ảnh hưởng quyền, cần kiểm soát nguồn ghi và quy trình xác minh. Default hay optional chỉ điều khiển lúc áp dụng cấu hình, không sửa được một nguồn dữ liệu không đáng tin cậy.

## 15. Những scope có ngữ nghĩa giao thức riêng

Không nên coi mọi từ trong tham số `scope` đều là một package mapper tùy ý có cùng hành vi.

Ví dụ:

- `openid` có ý nghĩa nhận diện yêu cầu OpenID Connect.
- Những scope chuẩn như `profile` hoặc `email` có ý nghĩa dữ liệu theo giao thức, được hiện thực bằng cấu hình tương ứng.
- `offline_access` liên quan đến việc xin quyền truy cập offline theo điều kiện hỗ trợ và chính sách.

Yêu cầu `offline_access` không tự bảo đảm sẽ được cấp token dài hạn trong mọi trường hợp. Nó cũng không chỉ là thêm một claim hồ sơ. Cần kiểm tra điều kiện của chủ thể, client, phiên và chính sách được áp dụng.

Không liên kết quyền offline rộng cho mọi ứng dụng chỉ vì một công việc nền cần hoạt động lâu. Trước hết xác định đó là danh tính người dùng được ủy quyền hay một dịch vụ nên dùng client credentials.

## 16. Phiên, refresh và thay đổi scope

Thay đổi cấu hình scope không viết lại token đã phát hành. Một JWT đang ở client giữ payload đã ký tại thời điểm phát hành.

Sau khi gỡ một mapper hoặc đổi scope từ default sang optional, token cũ có thể vẫn chứa dữ liệu trước đó đến khi hết hiệu lực hoặc được xử lý theo cơ chế thu hồi của hệ thống.

### Không dùng refresh để tự mở rộng phạm vi ngoài giao dịch đã được cấp

Ứng dụng không nên coi refresh token là cách tùy ý xin thêm mọi optional scope về sau. Việc làm mới phải tuân thủ phạm vi và chính sách được cấp cùng khả năng hỗ trợ của máy chủ.

Nếu chức năng mới cần scope chưa có, hãy dùng quy trình yêu cầu bổ sung được thiết kế và hỗ trợ, bao gồm consent nếu áp dụng. Kiểm tra việc phát token mới qua phiên cũ, refresh và giao dịch mới, vì hành vi có thể chịu ảnh hưởng của cấu hình hiện tại cùng trạng thái phiên.

### Bỏ claim không thu hồi dữ liệu đã nhận

Một ứng dụng đã nhận số điện thoại có thể đã lưu bản sao. Gỡ `work-contact` chỉ thay đổi việc cấp dữ liệu tiếp theo; nó không tự xóa dữ liệu trong cơ sở dữ liệu hoặc log của ứng dụng.

Chính sách dữ liệu cần có vòng đời riêng về lưu giữ, cập nhật và xóa, bên cạnh cấu hình scope.

## 17. Bộ kiểm tra cho default và optional scopes

Chuẩn bị client thử nghiệm với `profile-lite` là default, `work-contact` là optional và một scope không được liên kết. Dùng những tài khoản có dữ liệu và role khác nhau.

| Trường hợp | Điều cần xác minh |
|---|---|
| Chỉ yêu cầu `openid` | Default scope áp dụng theo điều kiện; optional không tự được chọn |
| Yêu cầu thêm `work-contact` | Mapper xuất hiện đúng loại đầu ra khi được phép |
| Không liên kết `work-contact` nhưng vẫn gửi tên | Không nhận dữ liệu ngoài hợp đồng |
| Tắt việc đưa tên scope vào claim `scope` | Mapper có thể vẫn hoạt động; không chẩn đoán chỉ từ chuỗi scope |
| Người dùng không có dữ liệu nguồn | Không tự sinh một giá trị được coi là hợp lệ |
| Client scope có role mappings | Kiểm tra điều kiện áp dụng cho người có một role phù hợp và người không có |
| Người không có role nhưng yêu cầu scope quyền | Không tự được cấp role |
| Full Scope Allowed tắt | Role scope của các scope có hiệu lực giới hạn role đúng thiết kế |
| Consent được yêu cầu | Kiểm tra lần đầu, lần đã chấp thuận và khi cần dữ liệu bổ sung |
| Service account | Không giả định có trải nghiệm consent người dùng hoặc cùng tập role |
| Sửa scope dùng chung | Kiểm tra những client liên kết khác bị ảnh hưởng |
| Token trước và sau thay đổi | Phân biệt nội dung cũ với cấu hình mới |

Sau kiểm tra payload, gọi API hoặc chức năng ứng dụng để xác nhận quyền và dữ liệu được sử dụng đúng. Claim có mặt không có nghĩa mọi tài nguyên đều được phép.

## 18. Chẩn đoán khi claim bị thiếu hoặc xuất hiện ngoài ý muốn

### Claim bị thiếu

Thứ tự kiểm tra:

1. Đang dùng đúng client, realm và chủ thể không?
2. Scope đã liên kết với client theo kiểu nào?
3. Nếu optional, yêu cầu có gửi tên scope theo cách được hỗ trợ không?
4. Chủ thể có đáp ứng điều kiện sử dụng client scope không?
5. Mapper có nằm trong scope và được bật cho đầu ra đang xem không?
6. Dữ liệu nguồn có tồn tại và có quyền đọc phù hợp không?
7. Nếu là role, chủ thể có role có hiệu lực và scope có cho phép không?
8. Token có được phát hành sau thay đổi không?

### Claim xuất hiện ngoài ý muốn

Kiểm tra xem claim có đến từ:

- Một default scope mà ứng dụng không cần ghi tên trong yêu cầu.
- Cấu hình riêng của client hoặc dedicated scope tương ứng.
- Một optional scope được thư viện tự gửi trong yêu cầu.
- Một mapper khác cùng tạo claim.
- Một scope dùng chung vừa được sửa.
- Token cũ hoặc dữ liệu ứng dụng đã lưu từ lần trước.

Không xóa ngẫu nhiên một mapper dùng chung trước khi biết các client khác phụ thuộc vào nó.

## 19. Quản trị hợp đồng scope

Mỗi client scope nên có tài liệu đủ ngắn để review:

```text
Tên: work-contact
Chủ sở hữu: nhóm quản trị dữ liệu nhân viên
Mục đích: thông tin liên hệ công việc cho ứng dụng được phê duyệt
Mapper: nguồn và claim đích đã xác định
Đầu ra: những loại token hoặc endpoint được phép
Điều kiện chủ thể: role hoặc chính sách liên quan nếu có
Consent: yêu cầu và nội dung hiển thị theo thiết kế
Client sử dụng: danh sách cùng kiểu liên kết default/optional
Dữ liệu không bao gồm: những trường không cần cho hợp đồng
```

Khi sửa mapper hoặc role scope mappings, kiểm tra tất cả client liên kết. Khi chuyển optional thành default, đánh giá sự gia tăng dữ liệu trong những giao dịch trước đây không yêu cầu scope đó.

Với realm hoặc client được quản lý tự động, cập nhật nguồn cấu hình để các liên kết không bị trả về trạng thái cũ sau triển khai. Ghi nhận bằng chứng thay đổi nhưng không lưu token thật hay dữ liệu hồ sơ không cần thiết vào repository.

## 20. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Default client scope là role mặc định | Tách cấu hình token khỏi phép gán quyền của người dùng |
| Optional scope đã liên kết thì luôn áp dụng | Kiểm tra yêu cầu và điều kiện chọn scope |
| Không có tên trong claim `scope` là mapper không chạy | Kiểm tra thiết lập hiển thị tên và payload thực tế |
| Scope có hai role nghĩa là bắt buộc cả hai | Kiểm tra điều kiện dùng scope và thực thi yêu cầu AND riêng nếu cần |
| Yêu cầu scope tự cấp role | Xác minh role có hiệu lực trước lớp biểu diễn token |
| Optional luôn tạo consent mới mỗi lần | Cấu hình và kiểm tra consent như một lớp riêng |
| Thêm scope trong realm là mọi client đều dùng được | Kiểm tra liên kết của từng client |
| Đổi mẫu cho client mới là đã sửa mọi client cũ | Thực hiện và xác minh di chuyển liên kết riêng |
| Sửa scope dùng chung chỉ ảnh hưởng ứng dụng đang xem | Kiểm kê mọi client liên kết |
| Gỡ scope làm dữ liệu đã gửi biến mất | Xử lý token cũ và dữ liệu ứng dụng đã lưu riêng |

## 21. Câu hỏi tự đánh giá

1. Cùng một client scope có thể là default cho client A và optional cho client B không?
2. Vì sao yêu cầu chỉ có `openid` vẫn có thể nhận claim của một default client scope?
3. Những điều kiện nào có thể khiến scope có hiệu lực nhưng claim không có trong access token?
4. Vì sao chuỗi `scope` trong token không phải danh sách đầy đủ mọi mapper đã áp dụng?
5. Một scope có role mappings gồm reader và approver có tự chứng minh người dùng có cả hai không?
6. Optional scope khác phép gán role ở điểm nào?
7. Consent giải quyết câu hỏi gì mà liên kết default/optional chưa giải quyết?
8. Khi sửa một client scope dùng chung, cần tìm những bên phụ thuộc nào?
9. Vì sao đổi optional thành default có thể làm tăng dữ liệu được phát hành?
10. Khi gỡ một scope chứa dữ liệu nhạy cảm, cần xem xét gì ngoài token mới?

Default client scope tạo hợp đồng nền cho một client; optional client scope cho phép yêu cầu thêm cấu hình khi phù hợp. Chọn dựa trên dữ liệu và quyền thực sự cần, hiểu điều kiện áp dụng và kiểm tra từng loại đầu ra. Kết hợp với nguồn dữ liệu có thẩm quyền, role scope, audience cùng chính sách ứng dụng, hai kiểu liên kết giúp kiểm soát rõ ràng những gì mỗi client được nhận.