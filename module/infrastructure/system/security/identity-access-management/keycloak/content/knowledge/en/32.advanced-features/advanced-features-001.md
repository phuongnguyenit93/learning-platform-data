# Token exchange và giới hạn audience hoặc quyền

Khi một API gọi tiếp một API khác thay mặt người dùng, chuyển nguyên access token ban đầu có thể làm lộ nhiều quyền hơn cần thiết. Token dành cho dịch vụ đơn hàng không nên mặc nhiên trở thành thông tin xác thực dùng được ở dịch vụ thanh toán, báo cáo và quản trị.

Token exchange cho phép một client yêu cầu hệ thống cấp quyền phát hành token khác dựa trên token hiện có và chính sách cho phép. Giá trị an ninh của cơ chế này phụ thuộc vào **ai được đổi**, **token đầu vào được chấp nhận trong ngữ cảnh nào**, **token đầu ra dành cho ai** và **quyền nào thực sự được phát hành**.

Bài này tập trung vào thiết kế giới hạn audience và quyền trong Keycloak, độc lập với ngôn ngữ hoặc framework của các dịch vụ sử dụng token.

## 1. Phân biệt các vai trò trong một lần exchange

Một tình huống minh họa:

```text
Người dùng → ứng dụng web → API đơn hàng → API tồn kho
                              │
                              │ gửi yêu cầu đổi token
                              ▼
                           Keycloak
                              │
                              └→ token dành cho API tồn kho
```

Các vai trò cần phân biệt:

| Vai trò | Trong ví dụ | Trách nhiệm |
|---|---|---|
| Chủ thể được đại diện | Người dùng | Có quyền nghiệp vụ phù hợp |
| Client ban đầu | Ứng dụng web | Nhận token qua luồng được phép |
| Client yêu cầu exchange | API đơn hàng | Chứng minh danh tính client và yêu cầu token theo chính sách |
| Authorization server | Keycloak | Kiểm tra yêu cầu và quyết định nội dung token mới |
| Resource server đích | API tồn kho | Xác minh token và thực thi quyền đối với tài nguyên |

API đơn hàng vừa đóng vai trò resource server khi nhận yêu cầu từ web, vừa đóng vai trò OAuth client khi yêu cầu exchange. Hai vai trò không làm quyền của chúng tự động tương đương.

RFC 8693 định nghĩa cơ chế yêu cầu token mới tại token endpoint. `subject_token` biểu diễn chủ thể liên quan; `audience` chỉ bên nhận mong muốn, còn `scope` chỉ phạm vi yêu cầu. Chuẩn định nghĩa giao thức, còn quyết định tin cậy và cấp quyền thuộc chính sách triển khai. [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html).

## 2. Token exchange không đồng nghĩa với tự động giảm quyền

Một giả định nguy hiểm là “đã đổi token thì token mới luôn ít quyền hơn”. Token exchange là cơ chế phát hành; kết quả phụ thuộc vào cấu hình và chính sách. Token mới có thể có audience khác, claims khác hoặc quyền khác với token đầu vào.

Nếu mục tiêu là giảm quyền, phải biến mục tiêu đó thành điều kiện được thực thi và kiểm thử. Ví dụ:

```text
Audience đầu ra thuộc tập đích được duyệt cho client yêu cầu.

Quyền đầu ra chỉ phục vụ thao tác cần thiết tại đích.

Người dùng không có quyền nghiệp vụ thì exchange hoặc API đích phải từ chối.

Đổi token không tạo đường truy cập sang tenant khác.
```

Một token chỉ có một audience vẫn có thể quá nhiều quyền bên trong audience đó. Một token có scope tên `read` vẫn có thể chứa role quản trị hoặc bị API diễn giải sai. Giảm số audience và giảm quyền là hai kiểm soát liên quan nhưng riêng biệt.

## 3. Phân biệt các biến thể token exchange của Keycloak

Keycloak có các triển khai và khả năng hỗ trợ khác nhau theo phiên bản. Trước khi cấu hình, xác định đang dùng **Standard token exchange** hay cơ chế **Legacy**, lộ trình được hỗ trợ và phạm vi sử dụng. Không trộn ví dụ cấu hình quyền của hai cơ chế.

Với Standard V2 được mô tả trong tài liệu hiện hành, requester là confidential client cần bật khả năng exchange và xác thực client; luồng nội bộ dùng access token trong cùng realm. `audience` lọc audience có thể được tạo từ cấu hình scope, không tự thêm đích mới; `scope` có thể yêu cầu optional scopes. Vì vậy, không suy ra output là tập con của input. [Hướng dẫn token exchange của Keycloak](https://www.keycloak.org/securing-apps/token-exchange).

Tên công tắc, loại token được hỗ trợ, điều kiện chấp nhận subject token và khả năng liên quan delegation có thể thay đổi. Hãy khóa kế hoạch vào đúng phiên bản triển khai và kiểm tra hướng dẫn tương ứng trước khi dùng một ví dụ trên môi trường thật.

Đặc biệt, không mặc định khả năng đổi token nội bộ cũng cho phép đổi token từ issuer ngoài, đổi sang mọi giao thức hoặc thay danh tính người dùng tùy ý. Mỗi trường hợp cần được đánh giá như một ranh giới tin cậy riêng.

## 4. Audience và quyền trả lời hai câu hỏi khác nhau

### 4.1. Audience: token được trình cho dịch vụ nào?

Claim `aud` thể hiện bên nhận dự kiến của token theo hợp đồng được triển khai. API cần kiểm tra audience của chính mình, cùng các điều kiện tin cậy khác.

Ví dụ thiết kế mong muốn:

```text
Token đầu vào API đơn hàng:
  aud = order-api

Token dùng để gọi API tồn kho:
  aud = inventory-api
```

API tồn kho phải từ chối token chỉ dành cho API đơn hàng. Nếu mọi API chỉ kiểm tra chữ ký từ cùng một issuer và bỏ qua audience, việc tách token theo đích sẽ không đạt mục đích an ninh.

Audience là ràng buộc ở lớp giao thức; nó không thay thế kiểm tra quyền nghiệp vụ. Có token dành cho `inventory-api` không tự cho phép người dùng xóa kho hoặc xem dữ liệu của tenant khác.

### 4.2. Scope, role và claims: được làm gì tại đích?

Các hệ thống có thể dùng scope, client role, realm role hoặc claims khác để biểu diễn quyền. Cần xác định API đích thực thi điều kiện nào.

| Khái niệm | Ví dụ minh họa | Điều cần kiểm tra |
|---|---|---|
| Audience | `inventory-api` | API chỉ nhận token đúng đích |
| Scope nghiệp vụ | `inventory.read` | Chỉ thao tác cần thiết được phép |
| Client role | Role đọc tồn kho của client đích | Không có role ghi hoặc quản trị ngoài dự kiến |
| Realm role | Role nghiệp vụ dùng chung | Không vô tình được API coi là quyền quản trị |
| Claim tenant | Định danh tenant theo hợp đồng | Phải ràng buộc với tài nguyên truy cập |
| Thuộc tính hồ sơ | Bộ phận hoặc tổ chức | Không được tin như quyền nếu chính sách không quy định |

`scope` trong OAuth, client scope của Keycloak và role scope mapping là những khái niệm liên quan nhưng không phải cùng một thứ. Cần lần theo cấu hình phát hành đến quyết định thực tế ở API, tránh suy ra quyền chỉ từ một chuỗi scope.

### 4.3. Realm role hoặc dữ liệu không gắn client có thể vẫn cần kiểm soát

Đừng coi lọc audience là cơ chế tự loại mọi claim không cần thiết. Sau exchange, kiểm tra toàn bộ dữ liệu liên quan đến quyền và riêng tư trong token đầu ra: role dùng chung, group, tenant và thuộc tính tùy chỉnh.

Nếu API chỉ cần quyền đọc tồn kho, việc mang thêm dữ liệu hồ sơ hoặc nhóm quản trị vẫn có thể là sai thiết kế dù audience đã đúng.

## 5. Thiết kế chính sách giảm quyền

### 5.1. Dùng mô hình giao nhau làm mục tiêu thiết kế

Về mặt nghiệp vụ, có thể đặt yêu cầu:

```text
Quyền cho phép tại đích
  ⊆ quyền hợp lệ của người dùng
     ∩ quyền được phép qua client yêu cầu
     ∩ quyền đích chấp nhận
     ∩ quyền cần cho tác vụ hiện tại
```

Đây là điều kiện thiết kế, không phải công thức mặc định mà mọi cấu hình Keycloak tự thực thi. Các tập quyền có thể được biểu diễn khác nhau trong token đầu vào và đầu ra; muốn so sánh phải hiểu ý nghĩa nghiệp vụ, không chỉ so chuỗi ký tự.

Ví dụ, `order-process` ở một hệ thống có thể được ánh xạ sang `inventory.read` ở hệ thống khác theo chính sách được duyệt. Ngược lại, hai scope cùng tên `read` có thể mang ý nghĩa và phạm vi tài nguyên khác nhau.

### 5.2. Áp dụng chính sách downscoping khi có nhu cầu

Keycloak có policy executor `downscope-assertion-grant-enforcer` trong các phiên bản được tài liệu hóa để giới hạn scope khi Standard token exchange. Hướng dẫn cũng mô tả ngoại lệ đối với một số client scope bắt buộc không hiện trong chuỗi scope. Cần kiểm tra đúng phiên bản, cấu hình và hành vi thực tế trước khi áp dụng. [Downscoping trong Server Administration Guide](https://www.keycloak.org/docs/26.6.4/server_admin/#_client_scopes_downscoping).

Một cơ chế giới hạn scope vẫn không thay thế kiểm tra audience, role hiệu lực, tenant và quyền ở resource server. Sau khi bật chính sách, phải có ca thử cố yêu cầu scope vượt phạm vi để chứng minh nó bị từ chối.

### 5.3. Hạn chế cấu hình mặc định của requester

Khi xây dựng client yêu cầu exchange, xem xét:

- Default client scopes có phát hành dữ liệu hoặc quyền không cần thiết không.
- Optional scopes nào thực sự được phép sử dụng.
- Role scope mapping có bị rộng hơn yêu cầu không.
- Mapper nào thêm audience, role hoặc thuộc tính nhạy cảm.
- Client có quyền quản trị hoặc quyền dịch vụ không liên quan không.
- Client nào có thể thay cấu hình này và nhật ký thay đổi được giữ ở đâu.

Một tham số `scope` ngắn trong request không bảo đảm output tối thiểu nếu cấu hình mặc định vẫn rộng.

## 6. Ví dụ luồng đơn hàng gọi tồn kho

### 6.1. Yêu cầu nghiệp vụ

Người dùng Lan được xem tồn kho của tenant A, nhưng không được sửa tồn kho. API đơn hàng cần đọc tồn kho để hiển thị khả năng cung ứng. Nó không cần gửi token ban đầu tới mọi dịch vụ nội bộ.

Thiết kế mong muốn:

| Thành phần | Yêu cầu |
|---|---|
| Subject token | Hợp lệ cho API đơn hàng theo chính sách đầu vào |
| Requester | Client `order-api`, có khả năng exchange được giới hạn |
| Đích | Client đại diện `inventory-api` |
| Quyền đầu ra | Chỉ quyền đọc cần thiết theo hợp đồng |
| Tenant | Vẫn là tenant A, được API đích kiểm tra với tài nguyên |
| Thời hạn | Ngắn và phù hợp tác vụ; được xác nhận từ token thực tế |
| Lưu trữ | Giữ token trong phạm vi cần thiết, không ghi log |

Đây là mô hình giả định cần được chuyển thành cấu hình cụ thể. Việc người dùng được xem tồn kho phải được chứng minh bằng dữ liệu quyền hợp lệ, không phát sinh chỉ vì API đơn hàng gửi tên audience.

### 6.2. Request minh họa

Ví dụ dưới đây mô tả hình dạng yêu cầu, dùng placeholder và không phải lệnh chứa thông tin xác thực có thể chạy trực tiếp:

```http
POST /realms/business/protocol/openid-connect/token HTTP/1.1
Host: login.example.test
Authorization: <AUTHENTICATION_OF_ORDER_API>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<SUBJECT_ACCESS_TOKEN>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=inventory-api&
scope=inventory.read
```

Các giá trị cần được mã hóa form đúng cách; phương thức xác thực client phải là phương thức đã cấu hình. Không đưa client secret hoặc subject token thật vào lịch sử shell, tệp chia sẻ hay log HTTP.

Các tham số `grant_type`, `subject_token`, `subject_token_type`, `requested_token_type`, `audience` và `scope` thuộc mô hình yêu cầu của RFC 8693. Có tham số trong chuẩn không đồng nghĩa mọi sản phẩm hỗ trợ nó hoặc có cùng chính sách. [Yêu cầu token exchange trong RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html#section-2.1).

### 6.3. Output phải được kiểm chứng

Một bản tóm tắt **mong muốn** để kiểm tra có thể là:

```json
{
  "issuerMatchesTrustedRealm": true,
  "subjectMatchesExpectedUser": true,
  "audiences": ["inventory-api"],
  "allowedBusinessActions": ["inventory.read"],
  "unexpectedWriteOrAdminPermission": false,
  "tenantMatchesRequestedResource": true,
  "expirationWithinApprovedBound": true
}
```

Đây là báo cáo kiểm thử tự định nghĩa, không phải payload token thật. Không giả định request trên tự tạo chính xác kết quả này. Cấu hình scope, mapper, role và chính sách phải được kiểm tra để biến kỳ vọng thành sự thật.

Nếu exchange thành công nhưng output có thêm audience hoặc quyền ngoài yêu cầu, ca kiểm thử vẫn thất bại theo chính sách tối thiểu đã đặt ra.

## 7. Xác minh tại API đích

API tồn kho phải thực hiện ít nhất các nhóm kiểm tra phù hợp với token và hợp đồng của nó:

1. Token đến từ issuer được tin cậy và xác minh tính toàn vẹn đúng cơ chế.
2. Thuật toán và nguồn khóa phù hợp chính sách.
3. Audience chứa đích mà API yêu cầu.
4. Token còn hiệu lực theo thời gian và dung sai đã định.
5. Chủ thể và ngữ cảnh danh tính được diễn giải đúng.
6. Scope/role cho phép thao tác cụ thể.
7. Tenant, quyền sở hữu hoặc điều kiện tài nguyên được thỏa mãn.

Một token có chữ ký hợp lệ không chứng minh người dùng có quyền với mọi đối tượng. Ví dụ, quyền `inventory.read` vẫn phải được kết hợp với ràng buộc kho thuộc tenant A nếu đó là mô hình nghiệp vụ.

Không dùng ID token làm access token của API chỉ vì nó có chữ ký hợp lệ. Loại token và mục đích sử dụng phải phù hợp hợp đồng.

## 8. Ngăn client trở thành cầu nối cấp quyền ngoài dự kiến

### 8.1. Chứng minh caller có quyền yêu cầu exchange

Xác thực client và quyền exchange là hai lớp cần đánh giá. Biết một client là ai chưa đủ để cho nó yêu cầu token cho mọi người dùng và mọi đích.

Một chính sách nên xác định:

- Những requester nào được tham gia.
- Subject token nào được chấp nhận cho requester đó.
- Những audience nào có thể được yêu cầu.
- Những scope/quyền nào được phát hành.
- Loại token, thời hạn và ngữ cảnh nào được phép.
- Những trường hợp phải từ chối hoặc cần xác thực bổ sung.

Không thay một ràng buộc khó cấu hình bằng quyền quản trị rộng hoặc khả năng impersonation tùy ý. Điều đó có thể mở một bề mặt rủi ro lớn hơn nhiều so với bài toán gọi API ban đầu.

### 8.2. Tránh confused deputy

Một dịch vụ có quyền riêng mạnh có thể bị lợi dụng nếu nó nhận yêu cầu của người dùng rồi dùng quyền của mình để thực hiện thao tác mà người dùng không được phép làm.

Token exchange chỉ giúp nếu chính sách và API giữ được ràng buộc giữa chủ thể, requester, thao tác và tài nguyên. Nếu API đơn hàng đổi được token có quyền ghi tồn kho cho mọi người dùng chỉ vì tài khoản dịch vụ của nó có quyền cao, thiết kế đã không đạt mục tiêu thay mặt người dùng có giới hạn.

Phải phân biệt tác vụ **thay mặt người dùng** với tác vụ **dịch vụ tự thực hiện bằng danh tính của mình**. Hai loại có mô hình kiểm toán và phân quyền khác nhau; không chọn ngẫu nhiên loại nào dễ lấy token hơn.

## 9. Delegation, impersonation và dấu vết chủ thể

Trong một chuỗi gọi dịch vụ, cần biết người dùng nào được đại diện và dịch vụ nào thực hiện hành động. Đừng suy ra đầy đủ chuỗi này từ một claim duy nhất hoặc chỉ từ `sub`.

RFC 8693 phân biệt impersonation với delegation và mô tả `act` để biểu diễn actor trong JWT khi mô hình tương ứng được sử dụng. Việc token cụ thể có thể hiện actor hay không phụ thuộc vào triển khai và chính sách. [Ngữ nghĩa delegation và impersonation](https://www.rfc-editor.org/rfc/rfc8693.html#section-1.1).

Trong Keycloak, phải xác nhận khả năng của đúng cơ chế và phiên bản. Không mặc định tham số hoặc claim được mô tả trong RFC sẽ tự xuất hiện khi chỉ bật token exchange.

Nếu ứng dụng cần quy trách nhiệm, thiết kế audit có thể kết hợp danh tính người dùng từ token đã xác minh, danh tính dịch vụ theo hợp đồng và correlation ID độc lập. Không ghi toàn bộ token để làm bằng chứng về chuỗi gọi.

## 10. Thời hạn, refresh, cache và thu hồi

### 10.1. Đặt giới hạn thời gian như một yêu cầu kiểm thử

Nếu chính sách yêu cầu token mới không sống lâu hơn một giới hạn nhất định, ghi rõ điều kiện và kiểm tra `exp` thực tế theo phiên bản/cấu hình. Không mặc định vòng đời token đầu ra luôn bị chặn bởi thời điểm hết hạn của subject token.

Không tự thêm một tham số tên có vẻ hợp lý để yêu cầu thời hạn nếu giao thức và Keycloak không hỗ trợ nó. Dùng cơ chế được tài liệu hóa và xác minh output.

### 10.2. Refresh token mở rộng bài toán

Một tác vụ ngắn thường chỉ cần access token phù hợp. Nếu cấp thêm khả năng refresh, phải xem xét cách lưu, luân chuyển, thu hồi, thời gian sống và quyền tiếp tục phát hành token sau tác vụ ban đầu.

Không yêu cầu refresh token theo thói quen khi không có nhu cầu rõ ràng. Những tùy chọn được hỗ trợ phải được xác nhận với cơ chế exchange đang dùng.

### 10.3. Cache phải gắn đúng ngữ cảnh

Nếu cache token đã đổi để giảm tải, khóa cache phải phân biệt mọi điều kiện ảnh hưởng đến quyền, chẳng hạn chủ thể, realm/issuer, requester, audience, scope và tenant theo thiết kế. Không cache một token có quyền rộng rồi dùng lại cho người dùng khác.

Giữ thời hạn cache trong giới hạn hiệu lực và chính sách, kiểm soát truy cập bộ nhớ/kho cache và không đưa token vào log khi cache hit/miss. Cần có kế hoạch khi quyền hoặc trạng thái tài khoản thay đổi.

### 10.4. Thu hồi token gốc không phải một lời hứa chung về mọi token mới

Không mặc định thu hồi token đầu vào hoặc kết thúc một phiên sẽ làm mọi token đã trao đổi lập tức bị từ chối tại mọi API. Cần kiểm tra chuỗi thu hồi, loại token, phiên và cách resource server xác minh trong đúng triển khai.

Đặc biệt, API xác minh access token tại chỗ có thể tiếp tục chấp nhận token còn hạn theo chính sách của nó. Nếu cần ngắt truy cập nhanh, phải thiết kế và diễn tập toàn bộ cơ chế tương ứng.

## 11. Ma trận kiểm thử audience và quyền

| Ca | Điều kiện | Kỳ vọng theo chính sách mẫu |
|---|---|---|
| T01 | Requester hợp lệ, user có quyền đọc, đích được duyệt | Token đầu ra đúng audience và quyền tối thiểu |
| T02 | Sai thông tin xác thực client | Từ chối |
| T03 | Client không được phép exchange | Từ chối |
| T04 | Subject token không hợp lệ, hết hạn hoặc sai nguồn | Từ chối theo kiểm tra của hệ thống |
| T05 | Subject token không đáp ứng quan hệ với requester | Từ chối |
| T06 | Yêu cầu audience ngoài phạm vi | Không phát hành quyền truy cập ngoài chính sách |
| T07 | Yêu cầu thêm scope vượt giới hạn downscoping đã đặt | Từ chối hoặc không cấp phần vượt theo hợp đồng đã định; kiểm chứng chính xác hành vi |
| T08 | Không gửi audience | Kiểm tra output để phát hiện audience mặc định rộng ngoài yêu cầu |
| T09 | Chỉ quyền đọc nhưng yêu cầu thao tác ghi | API đích từ chối |
| T10 | Token đích tồn kho được trình cho API khác | API khác từ chối do hợp đồng audience |
| T11 | Đúng quyền nhưng sai tenant/tài nguyên | Từ chối |
| T12 | Role tổng hợp hoặc group thay đổi | Không tạo quyền thừa ngoài chính sách |
| T13 | Token cũ/mới sau thu hồi hoặc hết hạn | Hành vi đúng với thiết kế vòng đời đã kiểm chứng |
| T14 | Sender-constrained token nếu đang dùng | Ràng buộc và chứng minh sở hữu được xử lý theo khả năng hỗ trợ |
| T15 | Lỗi exchange, retry hoặc timeout | Không ghi token/secret, không chuyển sang quyền rộng hơn |

Không dùng chỉ mã HTTP thành công làm tiêu chí đạt. Cần kiểm tra token đã xác minh và quyết định tại API đích. Một ca từ chối cũng phải xác định nó bị chặn đúng lý do hoặc ít nhất đúng ranh giới bảo mật cần kiểm tra.

## 12. Quan sát mà không lộ token

Các trường có thể hữu ích nếu được phép theo chính sách dữ liệu:

- Thời gian, môi trường, realm và requester.
- Audience yêu cầu và kết quả chuẩn hóa.
- Nhóm scope được duyệt hoặc loại lỗi an toàn.
- Độ trễ, tỷ lệ thất bại và số lần retry.
- Correlation ID độc lập với token.
- Tham chiếu thay đổi cấu hình nếu đang triển khai.

Không ghi subject token, output token, refresh token, header xác thực client hoặc request/response thô. Claims và user ID cũng có thể nhạy cảm; chỉ lưu những trường thực sự cần và giới hạn quyền đọc/thời hạn phù hợp.

Theo dõi thay đổi của quyền exchange, scope, mapper và client authentication. Một cấu hình được kiểm thử an toàn hôm nay có thể bị mở rộng quyền sau một thay đổi role tổng hợp hoặc default scope.

## 13. Checklist thiết kế trước khi sử dụng

- Đã xác định đúng phiên bản, cơ chế token exchange và phạm vi được hỗ trợ.
- Requester có danh tính riêng và chỉ có khả năng cần thiết.
- Quan hệ giữa subject token, requester và đích được kiểm tra.
- Audience đầu ra được giới hạn và API thực sự kiểm tra audience.
- Scope, role, mapper và dữ liệu tenant tạo đúng quyền hiệu lực.
- Chính sách giảm quyền được thực thi, không chỉ là mong muốn ở tham số request.
- Đã thử trường hợp không gửi audience và yêu cầu vượt quyền.
- Thời hạn, refresh, cache và thu hồi có hành vi đã kiểm chứng.
- Có kiểm tra tại API cho cả thao tác được phép và thao tác bị cấm.
- Log và bằng chứng kiểm thử không chứa token hoặc bí mật.

Token exchange hữu ích khi nó tạo ra một thông tin xác thực phù hợp hơn cho bước gọi tiếp theo. Audience giới hạn nơi sử dụng; chính sách quyền giới hạn thao tác; API đích bảo vệ tài nguyên cụ thể. Cả ba phải cùng hoạt động để việc đổi token thực sự thu hẹp rủi ro.