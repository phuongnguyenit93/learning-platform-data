# UMA, permission ticket và Requesting Party Token

## 1. Bài toán UMA giải quyết

Một người dùng đã đăng nhập chưa chắc được truy cập mọi tài nguyên. Ví dụ, Lan sở hữu tài liệu `DOC-1042`; Minh muốn đọc tài liệu đó thông qua một ứng dụng. API cần xác định Minh có quyền `read` trên đúng tài liệu này, thay vì chỉ kiểm tra Minh có tài khoản hợp lệ.

UMA, viết đầy đủ là **User-Managed Access**, cung cấp một mô hình ủy quyền để resource server phối hợp với authorization server khi bảo vệ tài nguyên. Trong Keycloak Authorization Services, mô hình này liên quan chặt chẽ tới ba loại bằng chứng khác nhau:

- **Protection API Token — PAT:** cho phép một thành phần có thẩm quyền sử dụng Protection API theo phạm vi được cấp.
- **Permission ticket:** đại diện cho một yêu cầu quyền đã được ghi nhận, để client tiếp tục xin quyết định tại authorization server.
- **Requesting Party Token — RPT:** access token mang các quyền truy cập đã được cấp cho bên yêu cầu.

Điểm cần nhớ: ticket là đầu vào của quá trình xin quyền; RPT là token dùng để chứng minh những quyền đã được cấp. Có ticket không đồng nghĩa đã được phép đọc tài liệu.

UMA cũng không có nghĩa mọi yêu cầu đều phải chờ người sở hữu bấm chấp thuận. Một yêu cầu có thể được xử lý tự động bằng policy đã cấu hình; việc người sở hữu quản lý hoặc phê duyệt chia sẻ chỉ xuất hiện khi ứng dụng triển khai khả năng tương ứng.

## 2. Các bên tham gia và danh tính của họ

| Bên tham gia | Vai trò | Ví dụ |
| --- | --- | --- |
| Resource owner | Chủ sở hữu tài nguyên hoặc chủ thể có quyền quản lý việc chia sẻ theo mô hình ứng dụng | Lan |
| Requesting party | Chủ thể muốn truy cập tài nguyên | Minh |
| Client | Ứng dụng hành động thay cho requesting party | Ứng dụng đọc tài liệu |
| Resource server | API lưu trữ hoặc phục vụ tài nguyên được bảo vệ | `document-api` |
| Authorization server | Đánh giá điều kiện và cấp token quyền | Keycloak trong realm `company` |

Trong triển khai Keycloak, một client thường đại diện resource server và chứa cấu hình Authorization Services. Client đăng nhập cho giao diện có thể là một client khác.

Cần giữ riêng ba danh tính:

```text
Lan  -> người sở hữu hoặc quản lý quyền chia sẻ tài liệu
Minh -> người đang xin đọc tài liệu
document-api -> dịch vụ quản lý miền tài nguyên
```

Nếu API dùng token service account của chính nó để xin quyền rồi xem kết quả như quyền của Minh, hệ thống đang đánh giá sai chủ thể. Danh tính dịch vụ có thể có quyền khác và không thay thế được ngữ cảnh người dùng.

Tương tự, việc tài liệu có owner là Lan không tự tạo quyền cho Minh. Phải có policy hoặc cơ chế chia sẻ phù hợp để Minh được cấp quyền.

## 3. So sánh PAT, permission ticket và RPT

| Đặc điểm | PAT | Permission ticket | RPT |
| --- | --- | --- | --- |
| Mục đích | Gọi Protection API với quyền được cấp | Mang yêu cầu quyền tới authorization server | Chứng minh quyền truy cập tài nguyên đã được cấp |
| Bên thường giữ | Resource server hoặc thành phần quản lý tài nguyên được ủy quyền | Client đang thực hiện luồng xin quyền | Client hoặc thành phần gọi API |
| Quyền đọc tài liệu được chứng minh trực tiếp? | Không; đây không phải căn cứ mặc định cho quyền người dùng | Không | Có, nếu chứa đúng permission và token hợp lệ |
| Có thể gửi thay nhau? | Không | Không | Không |
| Cách xử lý | Bảo vệ như thông tin xác thực có đặc quyền | Xem là giá trị opaque, bảo vệ trong luồng xử lý | Bảo vệ như bearer access token |

PAT thường là một access token OAuth gắn với khả năng bảo vệ tài nguyên, liên quan tới `uma_protection`. Trong Keycloak, cấu hình quyền của service account và client đại diện resource server có vai trò quan trọng đối với việc lấy và sử dụng PAT. Không xem mọi token lấy bằng `client_credentials` là PAT có đầy đủ quyền Protection API.

RPT cũng là access token, không phải ID token và không phải refresh token. Nó có thể mang những permission cụ thể như `read` trên resource tương ứng tài liệu `DOC-1042`.

Permission ticket không phải một danh sách quyền để API tin trực tiếp. Client nên coi nó là một chuỗi do authorization server phát hành, không tự sửa, giải mã rồi tạo lại hoặc suy luận quyền từ cấu trúc bên trong.

## 4. Chuẩn bị miền tài nguyên trong Keycloak

Trước khi thực hiện luồng UMA, cần có cấu hình nền tảng:

1. Một realm và các client được cấu hình đúng vai trò.
2. Authorization Services được bật cho client đại diện resource server theo điều kiện của phiên bản triển khai.
3. Resource biểu diễn tài liệu hoặc miền tài liệu.
4. Scope nghiệp vụ như `read`, `edit`, `share`.
5. Permission liên kết resource hoặc scope với các policy.
6. Một điểm thực thi tại API kiểm tra kết quả phân quyền.
7. Thông tin xác thực và quyền thích hợp cho thành phần sử dụng Protection API.

Ví dụ về ánh xạ:

```text
Resource server: document-api
Đối tượng nghiệp vụ: DOC-1042
Resource ID trong Keycloak: <resource-id-for-DOC-1042>
Scopes: read, edit
```

ID nghiệp vụ và resource ID của Keycloak có thể khác nhau. API phải duy trì ánh xạ đáng tin cậy; không cho caller tùy ý dùng resource ID của tài liệu khác để vượt kiểm tra.

Nếu triển khai cho phép người sở hữu quản lý việc chia sẻ, cần cấu hình rõ khả năng đó ở các cấp liên quan, owner của resource và phạm vi quản lý quyền được hỗ trợ. Một tài nguyên mặc định thuộc resource server chưa tự trở thành tài nguyên do người dùng quản lý. Không giả định đã bật Authorization Services thì toàn bộ giao diện và quy trình chia sẻ cho owner cũng tự hoàn chỉnh.

## 5. Khám phá các endpoint UMA

Keycloak cung cấp metadata khám phá UMA tại đường dẫn phù hợp với realm. Với cấu trúc URL ví dụ:

```http
GET /realms/company/.well-known/uma2-configuration HTTP/1.1
Host: sso.example.com
```

Metadata cung cấp các endpoint cần thiết, chẳng hạn token endpoint, resource registration endpoint và permission endpoint.

Các đường dẫn thường gặp trong một triển khai Keycloak có dạng:

| Endpoint | Chức năng |
| --- | --- |
| `/realms/company/protocol/openid-connect/token` | Nhận yêu cầu token, bao gồm grant UMA được hỗ trợ |
| `/realms/company/authz/protection/resource_set` | Quản lý đăng ký tài nguyên qua Protection API |
| `/realms/company/authz/protection/permission` | Tạo permission ticket và các hoạt động liên quan theo API |

Địa chỉ bên ngoài có thể có hostname hoặc tiền tố khác tùy reverse proxy và cấu hình triển khai. Ưu tiên metadata từ issuer đã được tin cậy thay vì rải nhiều URL suy đoán trong ứng dụng.

Client không được tự động tin một `as_uri` hoặc URL khám phá bất kỳ nhận từ bên ngoài. Cần đối chiếu authorization server với cấu hình tin cậy, dùng HTTPS và tránh biến việc khám phá thành khả năng gọi tùy ý tới các địa chỉ nội bộ hoặc máy chủ không được chấp nhận.

## 6. Luồng tổng thể từ request đến RPT

```mermaid
sequenceDiagram
    participant Client as Ứng dụng của Minh
    participant API as Document API
    participant KC as Keycloak

    Client->>API: Yêu cầu đọc DOC-1042
    API->>API: Xác định resource và scope read
    API->>KC: Yêu cầu permission ticket bằng PAT
    KC-->>API: Permission ticket
    API-->>Client: Challenge UMA kèm ticket
    Client->>KC: Xin quyền bằng ticket và ngữ cảnh của Minh
    KC->>KC: Đánh giá policy và permission
    KC-->>Client: RPT nếu được cấp quyền
    Client->>API: Gọi lại với RPT
    API->>API: Kiểm tra token, resource và scope
    API-->>Client: Nội dung tài liệu nếu mọi kiểm tra đạt
```

Sơ đồ là một luồng điển hình khi client chưa có token quyền phù hợp. Nếu client đã có RPT còn hiệu lực chứa đúng permission, API có thể xử lý request mà không cần phát ticket mới.

Keycloak không tự chặn mọi request tới API chỉ vì đã có resource và policy. API hoặc thành phần thực thi trước API phải tích hợp luồng kiểm tra quyền và xử lý challenge theo thiết kế.

## 7. Bước 1: resource server lấy và sử dụng PAT

Một cách thường gặp là resource server xác thực bằng danh tính client riêng và lấy token thông qua `client_credentials`.

Yêu cầu minh họa, giả định phương thức xác thực client dùng secret trong body được cấu hình phù hợp:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=document-api&client_secret=<secret>
```

Việc token có được sử dụng như PAT hay không phụ thuộc quyền và cấu hình tương ứng. Cần xác minh khả năng gọi Protection API thực tế, không chỉ thấy token endpoint trả `200`.

PAT phải được giữ ở phía đáng tin cậy. Không đưa secret của `document-api` hoặc PAT vào mã JavaScript gửi tới trình duyệt. Thông tin xác thực nên được cấp qua hệ thống quản lý secret và chỉ những workload cần thiết mới được truy cập.

Quyền quản lý tài nguyên cũng phải được giới hạn. Một thành phần chỉ cần tạo ticket cho miền tài nguyên của nó không nên được cấp thêm quyền quản trị realm không liên quan.

Đặc biệt, **PAT không phải bằng chứng rằng Minh có quyền đọc tài liệu**. Nó thể hiện thẩm quyền gọi API bảo vệ tài nguyên theo phạm vi được cấp cho chủ thể của PAT.

## 8. Bước 2: tạo permission ticket và trả challenge

Khi API xác định caller chưa có quyền phù hợp, nó yêu cầu ticket cho resource và scope cần thiết. Ví dụ:

```http
POST /realms/company/authz/protection/permission HTTP/1.1
Host: sso.example.com
Authorization: Bearer <PAT>
Content-Type: application/json

[
  {
    "resource_id": "<resource-id-for-DOC-1042>",
    "resource_scopes": ["read"]
  }
]
```

Một phản hồi thành công có thể chứa:

```json
{
  "ticket": "<opaque-permission-ticket>"
}
```

API phải tự xác định resource và scope từ request đang được xử lý. Không nhận một cặp tùy ý do caller đưa vào rồi tạo ticket bằng PAT mà không kiểm tra. Ví dụ, route `/documents/DOC-1042` phải ánh xạ tới resource của `DOC-1042`, không phải tài liệu khác được caller khai trong body.

Một challenge UMA điển hình:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: UMA realm="company", as_uri="https://sso.example.com/realms/company", ticket="<opaque-permission-ticket>"
```

Đây là ví dụ minh họa giao thức. Cách API biểu diễn trường hợp chưa xác thực, thiếu quyền hoặc từ chối cuối cùng phải được thống nhất với client và công cụ tích hợp. Không biến mọi lỗi `403` thành yêu cầu đăng nhập lại vô hạn.

Ticket ghi nhận yêu cầu quyền; nó chưa khẳng định yêu cầu sẽ được chấp thuận. Keycloak còn phải đánh giá requester, policy, permission và ngữ cảnh cần thiết khi client xin quyền.

Không gán thời gian sống cố định hoặc giả định ticket luôn có thể dùng lại. Client phải xử lý ticket hết hạn hoặc không còn hợp lệ theo phản hồi thực tế và hợp đồng của triển khai.

## 9. Bước 3: client dùng ticket để xin RPT

Client gửi ticket tới token endpoint với grant UMA. Một ví dụ sử dụng access token của requesting party để cung cấp ngữ cảnh đã xác thực:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Bearer <access-token-of-Minh>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:uma-ticket&ticket=<permission-ticket>
```

Giá trị trong body thực tế phải được mã hóa form đúng quy tắc. Cách xác thực client và cung cấp ngữ cảnh requester phải phù hợp với luồng, loại client và cấu hình Keycloak đang dùng. Ví dụ trên không có nghĩa mọi client đều được bỏ qua yêu cầu xác thực của chính nó.

Keycloak đánh giá các policy và permission liên quan. Các khả năng gồm:

- Quyền được cấp, trả về access token dùng như RPT.
- Yêu cầu bị từ chối.
- Luồng cần xử lý bổ sung hoặc yêu cầu được ghi nhận để giải quyết theo khả năng quản lý quyền đã cấu hình.

Không diễn giải “đã ghi nhận yêu cầu” thành “đã được phép”. Khi không có permission phù hợp, client không được tự tạo RPT hoặc cho API tiếp tục như đã thành công.

Một phản hồi cấp token có thể có dạng rút gọn:

```json
{
  "access_token": "<RPT>",
  "token_type": "Bearer",
  "expires_in": 300
}
```

`300` chỉ là giá trị minh họa, không phải thời hạn mặc định phải có. Client cần dùng dữ liệu phản hồi và chính sách thời hạn của triển khai.

Một số luồng hỗ trợ đưa RPT hiện có vào yêu cầu để đánh giá hoặc mở rộng quyền. Không giả định việc gửi RPT cũ làm tất cả quyền cũ luôn được giữ lại, hoặc mặc định mọi lần xin quyền sẽ cấp toàn bộ quyền của người dùng. API phải kiểm tra permission thật sự có trong token nhận được.

## 10. Bước 4: API kiểm tra RPT trước khi trả tài nguyên

Client gọi lại API:

```http
GET /documents/DOC-1042 HTTP/1.1
Host: api.example.com
Authorization: Bearer <RPT>
```

Một trích đoạn payload minh họa:

```json
{
  "iss": "https://sso.example.com/realms/company",
  "sub": "<Minh-user-id>",
  "aud": "document-api",
  "authorization": {
    "permissions": [
      {
        "rsid": "<resource-id-for-DOC-1042>",
        "rsname": "document:DOC-1042",
        "scopes": ["read"]
      }
    ]
  }
}
```

Trích đoạn này không phải token đầy đủ. Audience có thể được biểu diễn khác theo cấu hình và phải được kiểm tra bằng thư viện hoặc logic phù hợp. Một số trường mô tả permission có thể phụ thuộc cấu hình; hợp đồng thực thi cần được xác định rõ.

API cần kiểm tra ít nhất:

1. Token được phát hành bởi issuer được tin cậy, có chữ ký hợp lệ và còn trong thời gian được chấp nhận.
2. Token được sử dụng đúng đích nhận theo hợp đồng của API.
3. Chủ thể và ngữ cảnh cần thiết được xác định đúng.
4. Có permission cho resource tương ứng `DOC-1042`.
5. Permission đó có scope `read`.
6. Những điều kiện nghiệp vụ còn lại, như tenant và trạng thái tài liệu, vẫn được thỏa mãn.

Không chỉ kiểm tra có trường `authorization.permissions`. Một danh sách permission cho tài liệu khác hoặc chỉ có `edit` theo mô hình không hàm ý `read` chưa chắc thỏa yêu cầu hiện tại. Quan hệ giữa scope phải được thiết kế rõ; không suy rằng tên scope tự tạo quan hệ kế thừa.

`rsname` có thể hữu ích cho quan sát, nhưng ánh xạ resource dùng để bảo vệ truy cập phải đủ ổn định và không bị nhầm với tên hiển thị có thể đổi.

Nếu dùng introspection, một phản hồi `active=true` chưa tự chứng minh token có đúng resource và scope. Vẫn cần kiểm tra nội dung quyền và các điều kiện của API. Nếu kiểm tra JWT cục bộ, việc giải mã payload cũng chưa phải xác minh token.

## 11. UMA theo ticket khác yêu cầu quyền trực tiếp

Keycloak Authorization Services còn có các cách yêu cầu quyền khác tùy luồng tích hợp, chẳng hạn chỉ rõ resource server và các permission muốn xin tại token endpoint.

Cần phân biệt:

| Cách tiếp cận | Đầu vào nổi bật | Ý nghĩa |
| --- | --- | --- |
| Luồng ticket | Ticket do cơ chế bảo vệ tài nguyên tạo | Client tiếp tục yêu cầu quyền đã được ghi nhận |
| Yêu cầu quyền trực tiếp | Resource server và resource/scope được yêu cầu theo giao thức hỗ trợ | Client chủ động nêu quyền cần đánh giá |

Việc cả hai dùng grant liên quan UMA hoặc cùng nhận token quyền không làm ticket trở thành bắt buộc trong mọi thiết kế. Ngược lại, một request có `permission` không có nghĩa nó đã đi qua challenge UMA từ API.

Chọn luồng theo khả năng của client, cách xác định tài nguyên và yêu cầu chia sẻ. Không trộn các tham số từ nhiều ví dụ mà chưa xác định danh tính đang được đánh giá và endpoint nào thực sự cấp quyền.

## 12. Chia sẻ do resource owner quản lý

Giả sử Lan muốn cho Minh đọc tài liệu nhưng không sửa:

```text
Owner: Lan
Resource: DOC-1042
Người nhận: Minh
Được chia sẻ: read
Không được chia sẻ: edit
```

Thiết kế phải xác định rõ:

- Ai có thẩm quyền chia sẻ tài nguyên đó?
- Lan được chia sẻ những scope nào?
- Việc chia sẻ có cần thêm policy của tổ chức không?
- Minh được nhận quyền dưới danh tính nào?
- Khi Lan thu hồi chia sẻ, quyền đang nằm trong token hoặc cache được xử lý thế nào?

Quyền owner quản lý không tự vượt qua mọi policy hoặc ranh giới tổ chức. Ứng dụng cần quyết định rõ mối quan hệ giữa chia sẻ của người dùng và các điều kiện bắt buộc như tenant, phân loại dữ liệu hoặc giới hạn đối tác.

Không cho phép đổi owner hoặc tenant bằng dữ liệu không được xác thực. Một thay đổi metadata sai có thể trở thành thay đổi quyền trên tài nguyên.

Việc người dùng gửi yêu cầu truy cập và việc owner thực sự phê duyệt là hai trạng thái khác nhau. Giao diện cần thể hiện đúng trạng thái; API chỉ cho truy cập khi có quyết định và bằng chứng quyền hợp lệ.

## 13. Thu hồi, thời hạn và trạng thái thay đổi

Một RPT có thể tiếp tục được API chấp nhận trong một khoảng thời gian sau khi policy hoặc chia sẻ thay đổi, đặc biệt nếu API chỉ xác minh token cục bộ và không đánh giá lại quyền.

Ví dụ:

```text
09:00 -> Minh được cấp RPT có quyền read
09:05 -> Lan thu hồi chia sẻ
09:06 -> Minh gửi lại RPT đã cấp trước đó
```

Kết quả ở 09:06 phụ thuộc cơ chế thực thi, thời hạn token, cache và khả năng thu hồi đang dùng. Không mặc định thay đổi chia sẻ sẽ lập tức sửa nội dung một JWT đã phát hành.

Cần xác định mức trễ chấp nhận được và chọn biện pháp phù hợp:

- Thời hạn RPT đủ ngắn với mức rủi ro.
- Đánh giá lại hoặc kiểm tra trạng thái khi yêu cầu cần quyền mới nhất.
- Quản lý cache với phạm vi và thời hạn rõ ràng.
- Biện pháp chặn khẩn cấp đã được kiểm thử khi token hoặc client bị lộ.

Introspection không nên được mô tả đơn giản là “chạy lại mọi policy cho từng request”. Phải xác minh chính xác thông tin nào được endpoint kiểm tra và phản ánh trong mô hình đang triển khai.

Tương tự, luân chuyển secret của resource server không tự bảo đảm mọi PAT hoặc RPT đã cấp lập tức mất hiệu lực. Kiểm thử riêng việc xin token mới và sử dụng token đã tồn tại.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng ticket như bearer token để đọc dữ liệu | Tin một yêu cầu xin quyền như quyền đã cấp | Chỉ chấp nhận token quyền phù hợp tại API |
| Gửi PAT xuống trình duyệt | Lộ thông tin xác thực có khả năng quản lý tài nguyên | Giữ PAT và secret ở thành phần đáng tin cậy |
| Xin RPT bằng danh tính service account rồi coi là quyền người dùng | Quyết định dựa trên sai chủ thể | Giữ đúng ngữ cảnh requesting party |
| Chỉ kiểm tra token còn hạn | Bỏ sót resource, scope hoặc audience | Kiểm tra đầy đủ hợp đồng truy cập |
| Cho caller tự chọn resource ID để tạo ticket mà không đối chiếu | Tạo yêu cầu cho tài nguyên ngoài đường truy cập dự kiến | Ánh xạ request tới resource tại phía server |
| Thấy ticket được phát hành rồi trả tài nguyên ngay | Bỏ qua bước đánh giá quyền | Chờ bằng chứng quyền hợp lệ |
| Tự tin một URL authorization server từ challenge | Có thể gửi token tới nơi không được tin cậy | Chỉ dùng issuer và endpoint được cấu hình tin cậy |
| Quyền `read` trên tài liệu A dùng cho tài liệu B | Truy cập sai đối tượng | Đối chiếu resource ID với đối tượng thực tế |
| Giả định thu hồi chia sẻ có hiệu lực ngay với token cũ | Khoảng thời gian truy cập ngoài kỳ vọng | Thiết kế và kiểm thử thời hạn, cache và thu hồi |
| Chỉ ẩn nút trên giao diện | API vẫn có thể bị gọi trực tiếp | Thực thi quyền tại ranh giới API |

Token, ticket và phản hồi dữ liệu đều cần logging có chọn lọc. Không ghi toàn bộ `Authorization` header, PAT, RPT hoặc secret vào log. Ticket cũng không nên bị phát tán dù riêng nó chưa phải quyền truy cập.

## 15. Ma trận kiểm thử cho luồng UMA

Dùng tài nguyên và tài khoản kiểm thử riêng để xác minh cả giao thức lẫn phân quyền:

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Minh chưa có quyền, API phát challenge đúng tài liệu và scope | Client nhận ticket hợp lệ theo luồng |
| Minh đáp ứng policy, đổi ticket | Nhận RPT có quyền dự kiến |
| Minh không đáp ứng policy hoặc chưa được chia sẻ | Không đọc được tài liệu |
| Minh có `read` nhưng gọi thao tác `edit` | Bị từ chối |
| RPT cấp cho `DOC-1042` nhưng dùng với tài liệu khác | Bị từ chối |
| Người dùng tenant khác có cùng role | Vẫn bị chặn theo ranh giới tenant |
| Ticket sai, hết hạn hoặc không còn hợp lệ | Luồng kết thúc hoặc khởi tạo lại có kiểm soát; không tự cấp quyền |
| PAT không đủ quyền Protection API | Không tạo hoặc quản lý tài nguyên ngoài phạm vi |
| RPT sai issuer, sai đích nhận hoặc hết hạn | Bị từ chối |
| Owner thu hồi chia sẻ | Hiệu lực quan sát được khớp với chính sách thời hạn đã thống nhất |
| Keycloak không sẵn sàng khi cần quyết định mới | Không tự động cho phép để bỏ qua kiểm tra |
| Gọi API trực tiếp, bỏ qua giao diện | Cùng ranh giới quyền vẫn được áp dụng |

Khi điều tra lỗi, ghi nhận loại token đang dùng, chủ thể, client, realm, resource ID, scope yêu cầu và bước bị từ chối. Không sao chép token thật vào báo cáo.

UMA tách quá trình yêu cầu quyền khỏi việc sử dụng quyền: resource server ghi nhận nhu cầu bằng ticket, authorization server đánh giá và cấp RPT, rồi API kiểm tra RPT cho tài nguyên cụ thể. Mô hình an toàn khi ba loại bằng chứng PAT, ticket và RPT được dùng đúng vai trò và API luôn giữ ranh giới giữa danh tính hợp lệ với quyền truy cập đã được cấp.