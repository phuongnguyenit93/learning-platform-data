# Thiết kế client scope, mapper và audience theo hợp đồng

Một hệ thống đăng nhập thành công vẫn có thể phát hành token chứa quá nhiều quyền, thiếu audience hoặc mang claim mà API diễn giải khác với đội quản trị danh tính. Trong bài thực hành này, bạn thiết kế nội dung token từ hợp đồng giữa bên phát hành, ứng dụng gọi và API nhận token; sau đó cấu hình Keycloak và kiểm chứng cả các trường hợp phải từ chối.

Bài học thuộc chương **Thực hành tổng hợp** của nền tảng quản lý danh tính Keycloak. Các bước tập trung vào OIDC, độc lập với ngôn ngữ và framework của ứng dụng. Bạn có thể áp dụng cho frontend, backend, thiết bị di động hoặc API được bảo vệ bằng thư viện giao thức phù hợp.

## 1. Bài toán thực hành và kết quả cần đạt

Nền tảng học tập có ba thành phần:

| Thành phần | Định danh trong bài | Trách nhiệm |
| --- | --- | --- |
| Keycloak realm | `learning-lab` | Xác thực và phát hành token theo cấu hình |
| Ứng dụng người dùng | `portal-web` | Đăng nhập bằng Authorization Code với PKCE; gọi API học tập |
| API học tập | `learning-api` | Đọc khóa học, cập nhật khóa học và kiểm tra tenant |
| API thanh toán | `billing-api` | Quản lý nghiệp vụ thanh toán, ngoài phạm vi token của bài |

`portal-web` cần yêu cầu quyền đọc hoặc ghi đối với `learning-api`. Một số người dùng đồng thời có role ở `billing-api`, nhưng token phục vụ luồng học tập không được vô tình mở rộng sang API thanh toán.

Kết quả cần có sau bài thực hành:

1. Một hợp đồng token có tên claim, kiểu dữ liệu, nguồn, bên sử dụng và cách xử lý khi thiếu hoặc sai.
2. Hai client scope tùy chọn cho quyền đọc và ghi; một scope mặc định cho ngữ cảnh được quản lý.
3. Mapper role, mapper thuộc tính và mapper audience tạo đúng nội dung dự kiến.
4. API xác minh token, audience, scope, role và tenant theo hợp đồng.
5. Bộ bằng chứng cho thấy token đúng được chấp nhận và token ngoài hợp đồng bị từ chối.

Chỉ thực hiện trong realm thử nghiệm và dùng dữ liệu tổng hợp. Các thao tác dưới đây là hướng dẫn dựng bài, không có nghĩa các thay đổi đã được áp dụng vào một hệ thống đang chạy.

## 2. Phân biệt các khái niệm trước khi cấu hình

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Client | Ứng dụng hoặc thành phần nào được đăng ký trong Keycloak? | `portal-web`, `learning-api` |
| Client scope | Gói mapper và role scope mapping nào áp dụng cho một client? | `learning-api.read` |
| Tham số OAuth `scope` | Client yêu cầu phạm vi nào cho giao dịch này? | `openid learning-api.read` |
| Role | Danh tính có quyền được gán nào? | Client role `course-read` |
| Role scope mapping | Những role nào được phép đi vào token của client hoặc scope? | Chỉ cho phép role đọc khi yêu cầu scope đọc |
| Protocol mapper | Dữ liệu hoặc cấu hình nào được biểu diễn thành claim? | Thuộc tính `tenant_id` thành claim chuỗi |
| Audience `aud` | Token được dành cho bên nhận nào? | `learning-api` |
| Claim `azp` | Trong ngữ cảnh token Keycloak này, client nào đã nhận token? | `portal-web` |

Client scope là cấu hình, không phải tài khoản và không phải một quyền được cấp trực tiếp cho người dùng. Việc client gửi chuỗi `learning-api.write` không được xem là bằng chứng người dùng có quyền ghi.

Tương tự, audience xác định bên nhận token nhưng không tự cho phép mọi thao tác tại bên nhận đó. API còn phải kiểm tra quyền và tài nguyên. Một token có `aud=learning-api` nhưng thiếu role ghi phải bị từ chối khi cập nhật khóa học.

Không dùng `azp` thay thế kiểm tra `aud`. Nếu API có chính sách chỉ chấp nhận một số ứng dụng gọi, có thể kiểm tra thêm client gọi theo hợp đồng; kiểm tra đó bổ sung cho audience.

## 3. Viết hợp đồng trước khi mở Admin Console

### 3.1. Quy tắc truy cập của bài

Bài thực hành sử dụng các quy tắc rõ ràng:

- Đọc khóa học yêu cầu audience `learning-api`, scope `learning-api.read` và client role `course-read`.
- Ghi khóa học yêu cầu audience `learning-api`, scope `learning-api.write` và client role `course-write`.
- Cả hai thao tác chỉ áp dụng cho tài nguyên thuộc tenant của danh tính theo chính sách của bài.
- Role thanh toán không xuất hiện trong token dùng cho hai phạm vi này.
- ID token phục vụ phiên đăng nhập của `portal-web`; API nhận access token.

Tách scope và role ở đây là quyết định thiết kế: scope giới hạn phạm vi giao dịch mà client yêu cầu, còn role biểu diễn quyền của danh tính trong phạm vi đó. Không phải mọi hệ thống đều bắt buộc kiểm tra cả hai, nhưng nếu chọn mô hình này thì cả bên phát hành lẫn API phải thực hiện nhất quán.

### 3.2. Bảng hợp đồng access token

| Trường | Kiểu hoặc giá trị | Nguồn đáng tin cậy | Quy tắc tại `learning-api` |
| --- | --- | --- | --- |
| `iss` | URL issuer chính xác của `learning-lab` | Cấu hình realm và hostname | Phải khớp issuer được cấu hình ở API |
| `sub` | Chuỗi định danh chủ thể | Bên phát hành | Bắt buộc; dùng cùng issuer để định danh |
| `aud` | Chuỗi hoặc mảng chuỗi chứa `learning-api` | Audience mapper | Thiếu hoặc không chứa API thì từ chối |
| `azp` | `portal-web` trong luồng đang thử | Keycloak | Có thể kiểm tra thêm theo danh sách client được phép |
| `scope` | Chuỗi các giá trị ngăn cách bằng dấu cách | Scope thực sự được cấp | Kiểm tra phần tử đầy đủ, không tìm chuỗi con |
| `resource_access.learning-api.roles` | Mảng chuỗi | Role được phép đưa vào token | Bắt buộc có role tương ứng với thao tác |
| `tenant_id` | Một chuỗi tenant đã chuẩn hóa | Thuộc tính do quản trị cấp | Thiếu, sai kiểu hoặc không khớp tài nguyên thì từ chối |
| `token_contract` | Chuỗi `learning-v1` | Mapper giá trị cố định | Dùng để kiểm tra tương thích, không dùng như quyền |
| `exp`, `iat` và `nbf` nếu có | Giá trị thời gian theo hồ sơ token sử dụng | Bên phát hành | Thư viện xác minh áp dụng quy tắc thời gian và độ lệch đồng hồ cho phép |

API không chọn khóa, issuer hoặc danh sách thuật toán chỉ dựa vào dữ liệu chưa được tin cậy trong token. Cấu hình nguồn khóa và bộ quy tắc xác minh nằm ở phía API. Đọc được payload không có nghĩa chữ ký và token đã hợp lệ.

ID token có hợp đồng khác: nó phục vụ client xác thực người dùng và có audience của client đó. Không đưa ID token vào API để thay access token. Sự phân biệt về ID token được mô tả trong [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

### 3.3. Mô tả chính sách ở dạng dữ liệu

Đoạn YAML sau là **tài liệu thiết kế**, không phải định dạng import realm của Keycloak:

```yaml
contract: learning-v1
issuer: https://sso.example.test/realms/learning-lab
requesting_client: portal-web
resource_server: learning-api

operations:
  read-course:
    required_scope: learning-api.read
    required_role: course-read
  write-course:
    required_scope: learning-api.write
    required_role: course-write

constraints:
  required_audience: learning-api
  tenant_must_match_resource: true
  billing_roles_allowed_in_token: false
  id_token_accepted_by_api: false
```

Tên scope, role và claim là một phần của giao diện tích hợp. Thay đổi chúng cần được đánh giá tương tự thay đổi API, thay vì coi là chi tiết chỉ nằm trong Admin Console.

## 4. Chuẩn bị môi trường và dữ liệu

Ghi lại phiên bản Keycloak, cách cấu hình hostname, phiên bản thư viện OIDC ở client và bộ xác minh token ở API. Tên màn hình hoặc một số tùy chọn có thể khác giữa các phiên bản; mục tiêu là đạt cấu hình hiệu lực trong các bảng của bài.

Tạo realm riêng `learning-lab`. Không sửa các client scope dùng chung của một realm thật để tiện thử nghiệm.

### 4.1. Tạo client và role

Tạo client OIDC `portal-web` theo kiểu ứng dụng của bạn. Với ứng dụng chạy trong trình duyệt, đây là public client: bật Authorization Code, yêu cầu PKCE S256 và không nhúng client secret vào mã trình duyệt. Đăng ký chính xác callback URL và web origin dùng trong môi trường thử nghiệm. Với ứng dụng có backend giữ được bí mật, cấu hình client authentication theo thiết kế của backend.

Bài không cần Direct Access Grants, Implicit Flow hoặc service account ở `portal-web`; để các khả năng không sử dụng ở trạng thái tắt. Hướng dẫn bảo vệ luồng chuyển hướng và giới hạn quyền access token có trong [OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700.html#section-2).

Tạo client `learning-api` đại diện cho resource server và hai client role:

- `course-read`.
- `course-write`.

Tạo client `billing-api` cùng role `invoice-read` để kiểm tra khả năng loại bỏ quyền ngoài phạm vi. Hai client API này không cần bật luồng đăng nhập tương tác chỉ để có client ID làm audience và nơi chứa client role. Nếu API còn có nhiệm vụ gọi dịch vụ khác bằng danh tính máy, thiết kế client hoặc khả năng đó riêng.

### 4.2. Tạo tài khoản thử nghiệm

| Người dùng | `tenant_id` | Role ở `learning-api` | Role ở `billing-api` |
| --- | --- | --- | --- |
| `learner-a` | `tenant-a` | `course-read` | Không có |
| `editor-a` | `tenant-a` | `course-read`, `course-write` | `invoice-read` |
| `viewer-b` | `tenant-b` | `course-read` | Không có |
| `no-learning-role` | `tenant-a` | Không có | `invoice-read` |

Trong bài, gán role trực tiếp để dễ kiểm chứng. Khi thay bằng group hoặc composite role, phải kiểm tra quyền hiệu lực sau khi mở rộng quan hệ kế thừa, không chỉ xem danh sách gán trực tiếp.

Cấu hình `tenant_id` là thuộc tính được quản trị trong User Profile hoặc nguồn danh tính đã kiểm soát. Người dùng cuối không được tự sửa thuộc tính dùng để ra quyết định cách ly tenant qua đăng ký, cập nhật hồ sơ hoặc đường API khác. Nếu không bảo đảm được nguồn dữ liệu này, chưa sử dụng claim đó làm căn cứ phân quyền.

## 5. Lập kế hoạch client scope và mapper

Bài chọn audience tường minh để hợp đồng không phụ thuộc việc tự suy ra audience từ role. Đồng thời, bài giới hạn mapper role ở đúng `learning-api`.

| Client scope hoặc vị trí | Loại liên kết với `portal-web` | Nội dung |
| --- | --- | --- |
| `learning-context` | Default | `tenant_id` và `token_contract` trong access token |
| `learning-api.read` | Optional | Audience `learning-api`; role scope mapping `course-read` |
| `learning-api.write` | Optional | Audience `learning-api`; role scope mapping `course-write` |
| Dedicated scope của `portal-web` | Gắn trực tiếp với client | Mapper client role chỉ cho `learning-api`; giới hạn role hiệu lực |

Default scope áp dụng theo cấu hình dù client không ghi tên nó trong tham số `scope`. Optional scope cần được yêu cầu. Tùy chọn **Include in token scope** điều khiển việc xuất hiện tên scope trong claim `scope`; tắt nó không đồng nghĩa tắt mapper. Các quy tắc liên kết được mô tả trong [tài liệu client scope của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/con-client-scopes.adoc).

Vì `learning-context` chỉ là gói claim ngữ cảnh, bài để Include in token scope ở trạng thái tắt. Với `learning-api.read` và `learning-api.write`, bật tùy chọn này để API có thể kiểm tra tên scope trong access token.

Lưu ý: optional có nghĩa là chỉ áp dụng khi được yêu cầu và đủ điều kiện, không có nghĩa ứng dụng hoặc người dùng được tự cấp quyền. Trong Keycloak, khi scope có role scope mapping, việc áp dụng còn phụ thuộc giao giữa role của người dùng và role của scope. Ở bài này, người không có role học tập không được nhận scope học tập tương ứng.

## 6. Cấu hình scope ngữ cảnh

Trong **Client scopes**, tạo scope OIDC `learning-context` rồi thêm hai mapper.

### 6.1. Mapper tenant

| Tùy chọn | Giá trị của bài |
| --- | --- |
| Mapper Type | User Attribute |
| User Attribute | `tenant_id` |
| Token Claim Name | `tenant_id` |
| Claim JSON Type | String |
| Multivalued | Off |
| Add to access token | On |
| Add to ID token | Off |
| Add to UserInfo | Off nếu màn hình có tùy chọn này |

Chỉ sử dụng một giá trị tenant theo hợp đồng của bài. Nếu sản phẩm cho phép một người dùng thuộc nhiều tenant, cần hợp đồng khác về danh sách tenant, tenant đang chọn và cách xác thực lựa chọn đó; không tự biến chuỗi đơn thành mảng mà không sửa bên nhận.

Không bật giá trị mặc định kiểu `tenant-a` khi thuộc tính thiếu. API phải từ chối thao tác cần tenant nếu claim không đáp ứng hợp đồng.

### 6.2. Mapper phiên bản hợp đồng

Thêm mapper **Hardcoded claim**, claim name `token_contract`, giá trị `learning-v1`, kiểu String. Chỉ đưa vào access token, không đưa vào ID token hoặc UserInfo trong bài.

Claim này giúp quan sát cấu hình đã áp dụng và kiểm thử tương thích. Nó không phải quyền; bất kỳ API nào cũng vẫn phải xác minh token và các điều kiện truy cập đầy đủ.

Protocol mapper quyết định cách dữ liệu được đưa vào claim và đích token nào nhận claim. Cần cấu hình đích rõ ràng thay vì dựa vào mặc định của màn hình. Tham khảo [tài liệu protocol mapper của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/con-protocol-mappers.adoc).

Liên kết `learning-context` với `portal-web` dưới dạng **Default**. Không đặt các role học tập hoặc thanh toán vào role scope mapping của scope này, vì đây là gói ngữ cảnh chung, không phải phạm vi cấp quyền nghiệp vụ.

## 7. Cấu hình phạm vi đọc, ghi và audience

### 7.1. Scope đọc

Tạo scope OIDC `learning-api.read`:

1. Bật Include in token scope.
2. Trong phần Scope hoặc role scope mappings, thêm **client role** `learning-api / course-read`.
3. Trong Mappers, tạo mapper loại **Audience**.
4. Đặt Included Client Audience là `learning-api`.
5. Bật Add to access token; tắt Add to ID token trong cấu hình bài.
6. Liên kết scope với `portal-web` dưới dạng Optional.

### 7.2. Scope ghi

Lặp lại với scope `learning-api.write`, nhưng role scope mapping là `learning-api / course-write`. Audience vẫn là `learning-api`; Include in token scope bật; liên kết Optional.

Khi yêu cầu cả hai scope, kết quả cần chứa hai tên scope và các role mà người dùng thực sự có trong phạm vi cho phép. Không suy ra quyền ghi từ quyền đọc hoặc ngược lại nếu hợp đồng không quy định quan hệ đó.

### 7.3. Vì sao chọn audience tường minh?

Keycloak hỗ trợ Audience mapper để thêm một audience xác định và Audience Resolve để suy ra audience từ client role áp dụng. Bài chọn cách đầu nhằm làm rõ bên nhận trong từng gói cấu hình. Nếu hệ thống chọn Audience Resolve, phải kiểm thử tác động của việc thêm hoặc mở rộng client role tới `aud`. Chi tiết hai cách có trong [hướng dẫn audience của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_audience).

Không đặt `billing-api` vào audience để “dự phòng”. Token cho nhiều API làm tăng số nơi có thể sử dụng token khi bị lộ và khiến hợp đồng khó kiểm soát hơn. Nếu nghiệp vụ thật cần nhiều API, thiết kế phạm vi, audience và luồng cấp token tương ứng rồi kiểm chứng riêng.

## 8. Giới hạn role và tránh mapper được kế thừa ngoài ý muốn

### 8.1. Không cho phép toàn bộ role đi vào token

Mở `portal-web` → Client scopes → dedicated scope → phần Scope. Với phiên bản còn hiển thị **Full Scope Allowed**, đặt Off. Mục tiêu là chỉ cho phép các role scope mapping đã khai báo tại client và các scope thực sự được áp dụng.

Không thêm `course-read`, `course-write` hoặc `invoice-read` trực tiếp vào dedicated role scope mapping trong bài. Hai role học tập được cho phép thông qua scope đọc và ghi; như vậy yêu cầu chỉ đọc không vô tình mang quyền ghi.

### 8.2. Chỉ xuất role của API học tập

Kiểm tra các scope mặc định được kế thừa. Scope `roles` dựng sẵn thường có mapper role và Audience Resolve. Để bài có một nguồn cấu hình role rõ ràng, **gỡ liên kết scope `roles` khỏi riêng `portal-web`**, rồi tạo mapper tại dedicated scope của client:

| Tùy chọn | Giá trị của bài |
| --- | --- |
| Mapper Type | User Client Role |
| Client ID | `learning-api` |
| Token Claim Name | `resource_access.learning-api.roles` |
| Claim JSON Type | String |
| Multivalued | On |
| Add to access token | On |
| Add to ID token | Off |
| Add to UserInfo | Off nếu có |

Không sửa scope `roles` dùng chung của realm. Cũng không tạo mapper cố định luôn thêm `course-write`; mapper cố định như vậy có thể biến cấu hình nội dung token thành một đường cấp quyền ngoài mô hình role đã thiết kế.

Với role mapper chuẩn, các role xuất hiện dựa trên giao giữa quyền của danh tính và phạm vi role được phép dùng, bao gồm ảnh hưởng của group và composite role. Cơ chế này được mô tả trong [tài liệu role trong token của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/oidc/con-token-role-mappings.adoc).

### 8.3. Kiểm kê các mapper còn lại

Giữ các mapper nền tảng cần cho token hợp lệ ở phiên bản đang dùng. Không xóa tùy tiện scope nền như `basic` khi phiên bản đó dùng nó để phát hành claim chuẩn.

Với các scope như `profile` hoặc `email`, chỉ giữ khi hợp đồng có nhu cầu. Nếu vẫn liên kết chúng như Default, việc client chỉ yêu cầu `openid learning-api.read` không tự loại bỏ claim do các scope mặc định đó tạo ra.

Trong bài, không cần đưa email, số điện thoại, địa chỉ, toàn bộ cây group hoặc role quản trị vào access token. Cấu hình sao cho không có mapper thứ hai ghi đè `tenant_id`, `token_contract` hoặc claim role. Claim trùng tên thường là dấu hiệu cần hợp nhất trách nhiệm cấu hình.

## 9. Đánh giá cấu hình trước khi lấy token thật

Sử dụng chức năng **Evaluate** của client scopes nếu phiên bản Admin Console có hỗ trợ. Chọn `portal-web`, người dùng và bộ scope dự kiến rồi xem:

- Client scope nào thực sự được áp dụng.
- Mapper nào có hiệu lực.
- Role scope mapping và role hiệu lực.
- Access token mẫu và ID token mẫu.

Thử ít nhất bốn tổ hợp:

| Người dùng | Scope yêu cầu | Nội dung mong đợi |
| --- | --- | --- |
| `learner-a` | `openid learning-api.read` | Audience học tập và role đọc |
| `editor-a` | `openid learning-api.read` | Chỉ role đọc trong phạm vi học tập; không có quyền thanh toán |
| `editor-a` | `openid learning-api.read learning-api.write` | Role đọc và ghi; audience học tập |
| `no-learning-role` | `openid learning-api.write` | Không được cấp phạm vi ghi hoặc role ghi |

Evaluate giúp kiểm tra mô hình cấu hình, nhưng không thay thế giao dịch thật qua ứng dụng, proxy và API. Nó cũng không chứng minh PKCE, callback hoặc quyết định phân quyền ở API đã đúng.

Nếu kết quả của `editor-a` khi chỉ yêu cầu scope đọc vẫn có `course-write`, hãy rà các role scope mapping ở dedicated scope, default scopes, optional scopes thực sự được yêu cầu và composite role. Không chữa bằng cách cho frontend tự xóa role khỏi payload; frontend không thể sửa một token đã ký thành token hợp lệ mới.

## 10. Lấy access token bằng giao dịch đăng nhập thật

Dùng thư viện OIDC của ứng dụng để bắt đầu Authorization Code với PKCE. Ví dụ dưới mô tả các trường cần quan sát, các giá trị trong dấu ngoặc nhọn được tạo riêng cho mỗi giao dịch:

```http
GET /realms/learning-lab/protocol/openid-connect/auth?
    client_id=portal-web&
    response_type=code&
    redirect_uri={CALLBACK_URL_DA_DANG_KY}&
    scope=openid%20learning-api.read&
    state={GIA_TRI_NGAU_NHIEN}&
    nonce={GIA_TRI_NGAU_NHIEN_KHAC}&
    code_challenge={PKCE_CHALLENGE}&
    code_challenge_method=S256
Host: sso.example.test
```

Đây là cách trình bày tham số cho dễ đọc; yêu cầu thực tế dùng một URL được thư viện mã hóa đúng. Thư viện phải kiểm tra phản hồi, ràng buộc giao dịch và đổi code bằng `code_verifier` tương ứng.

Không dùng Password Grant để thay cho luồng thật chỉ vì dễ viết lệnh gọi. Làm vậy có thể bỏ qua đặc tính của trình duyệt, MFA, IdP liên kết và chính luồng mà ứng dụng sẽ sử dụng.

Sau đăng nhập, phần payload đã lược bớt của access token cho `learner-a` có thể như sau:

```json
{
  "iss": "https://sso.example.test/realms/learning-lab",
  "sub": "synthetic-user-a",
  "aud": "learning-api",
  "azp": "portal-web",
  "scope": "openid learning-api.read",
  "tenant_id": "tenant-a",
  "token_contract": "learning-v1",
  "resource_access": {
    "learning-api": {
      "roles": ["course-read"]
    }
  }
}
```

Đây là dữ liệu tổng hợp mô tả một phần hợp đồng, không phải token đầy đủ có thể gửi tới API. Token thật còn có header, chữ ký và các trường thời gian cần thiết. Một số trường hoặc cách biểu diễn audience có thể khác theo cấu hình; API phải hỗ trợ audience là chuỗi hoặc mảng theo hồ sơ token đã chọn.

Tuyệt đối không gửi token thật vào công cụ giải mã công khai. Dùng công cụ cục bộ hoặc khả năng kiểm tra của môi trường phát triển, che dữ liệu khi lưu bằng chứng và không ghi bearer token vào log chung.

## 11. Triển khai quy tắc ở API theo hợp đồng

Mapper không thay thế bộ xác minh token và cũng không thay thế quyết định truy cập tài nguyên. Luồng xử lý tại `learning-api` có thể mô tả như sau:

```text
claims = verifier.verifyAccessToken(
    token,
    trustedIssuer,
    trustedKeySource,
    allowedAlgorithms,
    expectedAudience = "learning-api",
    acceptedClockSkew
)

require claims.token_contract == "learning-v1"
require claims.tenant_id is a non-empty string

if operation == readCourse:
    require "learning-api.read" in parseScopeSet(claims.scope)
    require "course-read" in claims.resource_access["learning-api"].roles

if operation == writeCourse:
    require "learning-api.write" in parseScopeSet(claims.scope)
    require "course-write" in claims.resource_access["learning-api"].roles

resource = loadResourceById(request.resourceId)
require resource.tenantId == claims.tenant_id

performOperation(resource)
```

Đây là mã giả, không phải hướng dẫn tự cài thuật toán JWT. Bộ xác minh phải kiểm tra chữ ký, issuer, audience và hiệu lực token bằng thư viện phù hợp. Các hướng dẫn về xác minh JWT access token có trong [RFC 9068, mục 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4); chỉ áp dụng yêu cầu riêng của hồ sơ RFC 9068 khi hệ thống thực sự chọn hồ sơ đó, không mặc định mọi token Keycloak đều có cùng header và claim.

Với `scope`, tách thành tập giá trị theo dấu cách và so khớp phần tử. `learning-api.read-all` không phải `learning-api.read`. Với role, kiểm tra đúng namespace client `learning-api`, không tìm một role cùng tên ở bất kỳ vị trí nào trong token.

Nếu API có thao tác tạo tài nguyên mới, tenant của tài nguyên phải được quyết định từ ngữ cảnh đã xác minh hoặc kiểm tra theo chính sách; không tin tenant trong request body chỉ vì token chứa một `tenant_id` khác.

Không trả chi tiết cấu hình bảo mật hoặc dữ liệu tenant khác trong thông báo lỗi. Hợp đồng API cần quy định lỗi xác thực, lỗi thiếu quyền và cách tránh lộ sự tồn tại của tài nguyên theo thiết kế sản phẩm.

## 12. Ma trận kiểm thử nghiệm thu

Dùng tài nguyên tổng hợp của `tenant-a` và `tenant-b`. Lấy token mới cho từng bộ tham số; không tái sử dụng token cũ khi vừa thay cấu hình rồi kết luận cấu hình không có tác dụng.

| Mã | Chủ thể và scope | Thao tác | Kết quả bắt buộc |
| --- | --- | --- | --- |
| C01 | `learner-a`, scope đọc | Đọc khóa học A | Thành công |
| C02 | `learner-a`, scope đọc | Ghi khóa học A | Từ chối |
| C03 | `learner-a`, yêu cầu scope ghi | Ghi khóa học A | Không có quyền ghi; API từ chối |
| C04 | `editor-a`, chỉ scope đọc | Ghi khóa học A | Từ chối dù người dùng có role ghi trong Keycloak |
| C05 | `editor-a`, scope đọc và ghi | Ghi khóa học A | Thành công |
| C06 | `editor-a`, scope đọc | Kiểm tra access token | Không có role hoặc audience của `billing-api` |
| C07 | `learner-a`, scope đọc | Đọc khóa học B | Từ chối vì tenant |
| C08 | `viewer-b`, scope đọc | Đọc khóa học A | Từ chối vì tenant |
| C09 | `no-learning-role`, scope đọc | Đọc khóa học A | Không được truy cập API học tập |
| C10 | Token hợp lệ cho audience khác | Gọi `learning-api` | Từ chối tại lớp xác thực token |
| C11 | ID token của `portal-web` | Gọi `learning-api` | Từ chối |
| C12 | Token thiếu `tenant_id` | Truy cập tài nguyên cần tenant | Từ chối |
| C13 | Token hết hạn hoặc chữ ký sai | Gọi `learning-api` | Từ chối |
| C14 | `portal-web`, chỉ `openid` | Gọi thao tác đọc | Từ chối vì thiếu phạm vi và quyền cần thiết |

C03 không được hiểu là bắt buộc Keycloak trả một mã lỗi cụ thể cho yêu cầu scope. Điều cần chứng minh là danh tính không được cấp scope/role ghi hiệu lực và không thực hiện được thao tác. Ghi nhận hành vi cấp token thực tế của phiên bản đang dùng.

Với C10 hoặc C12, tạo điều kiện trong realm hoặc client thử nghiệm được kiểm soát để có token ký hợp lệ nhưng sai hợp đồng. Không chỉ sửa payload của token rồi dùng nó kiểm tra audience hoặc claim thiếu: chữ ký sai sẽ làm yêu cầu bị chặn trước, khiến bạn chưa chứng minh được quy tắc muốn kiểm tra.

Khi kiểm tra tính toàn vẹn chữ ký ở C13, việc sửa token là một ca phù hợp vì mục tiêu chính là xác minh chống sửa đổi. Mỗi ca cần tạo lỗi đúng ở lớp cần kiểm chứng.

Ngoài phản hồi API, kiểm tra token không chứa dữ liệu ngoài hợp đồng và thao tác bị từ chối không tạo thay đổi nghiệp vụ. Với tác vụ bất đồng bộ, kiểm tra cả tạo tác vụ, xem trạng thái và tải kết quả.

## 13. Chẩn đoán khi kết quả khác dự kiến

| Quan sát | Nơi cần kiểm tra |
| --- | --- |
| Không có `learning-api.read` trong `scope` | Tên scope, liên kết Optional, tham số request, Include in token scope, điều kiện role của scope |
| Có tên scope nhưng thiếu audience | Audience mapper có hiệu lực không, có đưa vào access token không, client audience có đúng không |
| Có audience nhưng thiếu role | Người dùng có role không, role scope mapping nào áp dụng, client role mapper có đúng Client ID và claim name không |
| Có `course-write` khi chỉ xin đọc | Full Scope Allowed, dedicated/default mappings, composite role và các scope thật sự được áp dụng |
| Có `billing-api` trong `aud` | Audience Resolve hoặc mapper audience khác đang được kế thừa |
| Role xuất hiện trong ID token | Tùy chọn đích của mapper và mapper trùng chức năng |
| `tenant_id` sai kiểu | Claim JSON Type, Multivalued, dữ liệu nguồn và mapper ghi trùng |
| Token mới đúng nhưng API vẫn từ chối | Issuer cấu hình ở API, audience, thời gian, khóa xác minh, quy tắc scope/role và dữ liệu tenant |
| Evaluate đúng nhưng giao dịch thật sai | Client ID thật, bộ scope thật, môi trường, flow đang dùng và token cũ được lưu ở client |

Không sửa lỗi audience bằng cách tắt kiểm tra audience ở API. Không sửa lỗi thiếu role bằng cách bật toàn bộ role. Những thay đổi đó làm mất ràng buộc mà hợp đồng đang cố thiết lập.

## 14. Quản lý thay đổi hợp đồng khi hệ thống phát triển

Khi bổ sung endpoint hoặc API mới, rà lại năm câu hỏi:

1. API nào thực sự là bên nhận token?
2. Scope nào diễn đạt phạm vi giao dịch và role nào biểu diễn quyền của danh tính?
3. Claim mới có nguồn đáng tin cậy, kiểu dữ liệu và quy tắc thiếu giá trị rõ ràng chưa?
4. Claim có phải xuất hiện trong access token, ID token hoặc UserInfo không?
5. Bộ test nào chứng minh thay đổi không làm mở rộng token của client khác?

Thêm audience, thêm role vào composite hoặc sửa mapper dùng chung đều có thể làm thay đổi phạm vi truy cập mà không đổi mã ứng dụng. Vì vậy, quản lý cấu hình scope và mapper như một phần của thay đổi bảo mật: lưu dấu phiên bản, so sánh cấu hình hiệu lực và gắn với kiểm thử hợp đồng.

Không đổi `tenant_id` từ String sang mảng hoặc đổi tên namespace role trong cùng một lần triển khai mà API cũ chưa hỗ trợ. Có thể triển khai chuyển tiếp có thời hạn, cho bên nhận hỗ trợ cả hợp đồng cũ và mới theo quy tắc rõ ràng, rồi loại bỏ đường cũ sau khi xác minh.

Thay mapper chỉ ảnh hưởng các token được phát hành sau đó theo cấu hình có hiệu lực; không viết lại payload JWT đã tồn tại. Kiểm thử đồng thời giai đoạn token cũ và mới còn được sử dụng nếu thay đổi có ảnh hưởng đến tương thích hoặc quyền.

## 15. Sản phẩm bàn giao của bài thực hành

Bộ bài làm cần đủ để người khác tái hiện và đánh giá:

- Bảng hợp đồng access token, phân biệt rõ với ID token.
- Danh sách client, role, client scope và mapper, bao gồm các liên kết Default/Optional.
- Phiên bản Keycloak và cấu hình hiệu lực liên quan, không kèm bí mật.
- Payload mẫu tổng hợp hoặc đã che dữ liệu cho người đọc, người ghi và danh tính không có quyền.
- Kết quả ma trận kiểm thử, ghi rõ phạm vi nào đã chạy thật và phạm vi nào mới được đánh giá cấu hình.
- Giải thích được vì sao người dùng có role thanh toán nhưng token cho học tập không chứa quyền thanh toán.

Bài thực hành đạt yêu cầu khi bạn có thể truy vết từng quyền và từng claim từ hợp đồng tới nguồn dữ liệu, mapper, scope được áp dụng và quyết định tại API. Khi đó, client scope, mapper và audience trở thành một cấu trúc tích hợp có thể kiểm tra và duy trì, thay vì một tập tùy chọn được bật đến khi đăng nhập thành công.