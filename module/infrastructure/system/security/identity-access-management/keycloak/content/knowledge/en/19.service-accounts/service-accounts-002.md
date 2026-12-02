# Bật khả năng Client Credentials Flow

Client Credentials Flow cho phép một dịch vụ lấy access token bằng danh tính của chính nó, không có người dùng tương tác đăng nhập. Trong Keycloak, mô hình này thường được triển khai bằng một OpenID Connect client có khả năng xác thực client và một service account được bật.

Ví dụ, một tác vụ đồng bộ kho cần gọi API tồn kho mỗi đêm. Tác vụ không nên dùng tài khoản của một nhân viên hoặc lưu mật khẩu đăng nhập của người đó. Nó có một client riêng, được cấp đúng quyền cần thiết, xác thực với Keycloak rồi dùng access token để gọi API.

Bài học này tập trung vào cách bật khả năng đó, điều kiện để lấy token và cách xác nhận rằng token chỉ cấp quyền mong muốn. Nội dung áp dụng cho dịch vụ, tác vụ nền và hệ thống tự động, độc lập với ngôn ngữ lập trình.

## 1. Hiểu đúng chủ thể của Client Credentials Flow

Luồng cơ bản:

```mermaid
sequenceDiagram
    participant W as Dịch vụ hoặc tác vụ nền
    participant K as Keycloak token endpoint
    participant A as API được bảo vệ
    W->>K: grant_type=client_credentials và xác thực client
    K->>K: Kiểm tra client, capability và quyền service account
    K-->>W: Access token
    W->>A: Authorization: Bearer access_token
    A->>A: Kiểm tra token và quyền thao tác
    A-->>W: Kết quả hoặc từ chối truy cập
```

Danh tính trong token là danh tính máy/dịch vụ theo mô hình service account, không phải danh tính người vừa sử dụng một giao diện.

Phân biệt với các luồng khác:

| Nhu cầu | Mô hình phù hợp để đánh giá |
|---|---|
| Dịch vụ thực hiện tác vụ bằng quyền riêng của nó | Client Credentials Flow |
| Người dùng đăng nhập vào ứng dụng | Luồng đăng nhập tương tác, thường là Authorization Code với các biện pháp phù hợp |
| Dịch vụ cần hành động theo danh tính/quyền của một người dùng | Mô hình truyền danh tính hoặc ủy quyền được thiết kế riêng, không tự thay bằng client credentials |
| Ứng dụng trình duyệt không thể giữ bí mật | Không nhúng client secret để giả làm confidential client |

Một API nhận token service account không được ghi audit rằng một nhân viên đã thực hiện hành động nếu không có bằng chứng và thiết kế ủy quyền tương ứng.

## 2. Ba thành phần phải được cấu hình riêng

Để một tác vụ gọi API thành công, cần đủ ba nhóm điều kiện:

1. **Client được phép lấy token theo grant này.** Đây là capability của client tại Keycloak.
2. **Client chứng minh được danh tính.** Ví dụ bằng client secret, hoặc một phương thức xác thực client được cấu hình hỗ trợ.
3. **Token có quyền và phạm vi phù hợp, API thực thi chúng.** Service account role, role scope, audience và chính sách API phải thống nhất.

Bật capability không tự cấp quyền nghiệp vụ. Lấy token thành công cũng không chứng minh API sẽ chấp nhận token hoặc cho phép mọi thao tác.

## 3. Cấu hình mẫu và quyền sở hữu

Dùng ví dụ:

| Thành phần | Giá trị minh họa |
|---|---|
| Realm | `automation` |
| Client của tác vụ | `inventory-sync-worker` |
| API đích | `inventory-api` |
| Client role được phép | `stock-read` |
| Thao tác không được phép | Ghi tồn kho hoặc quản trị realm |
| Token endpoint | `https://sso.example.org/realms/automation/protocol/openid-connect/token` |

Client của tác vụ và client đại diện API có trách nhiệm khác nhau:

- `inventory-sync-worker` là bên xin token và giữ thông tin xác thực máy.
- `inventory-api` là bên nhận token và kiểm tra quyền đối với API.

Không cần dùng chung một client cho mọi tác vụ gọi cùng API. Mỗi workload riêng có thể có danh tính, quyền, chủ sở hữu và vòng đời credential riêng.

## 4. Bật Client authentication và Service accounts roles

Trong giao diện quản trị Keycloak, chọn đúng realm rồi tạo hoặc mở một client loại **OpenID Connect**.

Các bước theo giao diện phổ biến:

1. Đặt Client ID, chẳng hạn `inventory-sync-worker`.
2. Bật **Client authentication** để client phải xác thực với Keycloak.
3. Bật khả năng **Service accounts roles** cho client.
4. Lưu cấu hình.
5. Kiểm tra phần thông tin xác thực và phần quản lý role của service account đã có thể sử dụng.

Một số phiên bản cũ biểu diễn confidential client bằng lựa chọn **Access Type = confidential**. Không nên tìm một nhãn cũ rồi kết luận tính năng bị thiếu trong giao diện mới; điều cần xác nhận là client có xác thực và service account đã được bật.

### Các capability khác không thay thế cho client credentials

| Cấu hình | Ý nghĩa | Có đủ để bật client credentials không? |
|---|---|---|
| Client authentication | Cho phép/bắt buộc client chứng minh danh tính theo phương thức được cấu hình | Chưa đủ nếu chưa bật service account |
| Service accounts roles | Bật mô hình service account cho client | Cần đi cùng xác thực client hợp lệ |
| Standard Flow | Liên quan đến luồng Authorization Code | Không thay thế service account |
| Direct Access Grants | Liên quan đến luồng dùng thông tin xác thực người dùng | Không phải client credentials |
| Implicit Flow | Luồng đăng nhập khác | Không cần để triển khai tác vụ máy theo mô hình này |

Nếu client chỉ phục vụ một workload máy, chỉ bật các khả năng cần thiết cho workload đó. Không cần mở luồng người dùng để tác vụ xin token bằng client credentials.

Redirect URI cũng không phải thành phần dùng để nhận kết quả của grant này: token được trả trực tiếp cho client qua token endpoint, không qua trình duyệt.

## 5. Chọn phương thức xác thực client

Ví dụ đơn giản trong bài dùng client secret. Đây là thông tin xác thực của client, cần được bảo vệ như một credential máy.

Keycloak có thể hỗ trợ các phương thức khác theo phiên bản và cấu hình, chẳng hạn xác thực bằng JWT ký bởi client hoặc cơ chế chứng thư phù hợp. Không phải phương thức nào cũng có cùng yêu cầu triển khai hoặc cùng mức ràng buộc của access token.

Cần tách hai khái niệm:

- Cách client xác thực với token endpoint.
- Cách API xác minh access token được cấp sau đó.

API không cần biết client secret của worker để xác minh chữ ký JWT do Keycloak phát hành. Nó dùng khóa công khai/cơ chế xác minh phù hợp với issuer. Nếu API dùng introspection, danh tính và quyền truy cập introspection cũng cần được thiết kế riêng.

Với client secret:

- Lấy secret từ cấu hình credentials của đúng client theo quyền quản trị được phép.
- Cấp cho workload qua hệ thống quản lý bí mật hoặc cơ chế triển khai được kiểm soát.
- Không nhúng vào mã nguồn, gói ứng dụng trình duyệt hoặc ứng dụng được phân phối cho người dùng như một bí mật có thể giữ kín.
- Đặt chủ sở hữu, lịch xoay và cách thu hồi trước khi dùng sản xuất.

## 6. Gán role cho service account

Keycloak tạo/quản lý danh tính service account gắn với client. Tên hiển thị thường có dạng liên quan đến `service-account-<client-id>`, nhưng không nên dùng tên hiển thị đó thay cho định danh hoặc cấu hình client.

Trong phần role của service account, gán quyền cần thiết. Với ví dụ này:

```text
Service account của inventory-sync-worker
  được gán client role:
    inventory-api:stock-read
```

Không gán role quản trị realm để giải quyết lỗi thiếu quyền đọc tồn kho. Quyền quản trị và quyền nghiệp vụ là hai phạm vi khác nhau.

### 6.1. Role được gán và role xuất hiện trong token

Role thực tế trong token phụ thuộc vào cả:

- Role được gán cho service account, bao gồm quan hệ thừa hưởng được áp dụng.
- Role scope mappings hiệu lực của client/client scopes.
- Cấu hình như Full Scope Allowed và mapper phát hành role.

Có thể hình dung:

```text
Role của service account
        ∩
Phạm vi role mà client được phép đưa vào token
        ↓
Role có thể được phát hành theo mapper/cấu hình hiệu lực
```

Nếu bật Full Scope Allowed, phạm vi có thể rộng hơn thiết kế giới hạn bằng role scope mappings. Dù vậy, cấu hình này không tự tạo role mà service account chưa có.

Một cấu hình dễ kiểm soát cho workload quyền hẹp là xác định rõ role của service account và phạm vi role được đưa vào token. Cần kiểm tra token thực tế sau khi lưu thay đổi.

### 6.2. Tham số scope không phải nút tự cấp quyền

Client không thể nhận một role chưa được phép chỉ bằng cách gửi:

```text
scope=stock-admin
```

OAuth scope, client scope của Keycloak và role nghiệp vụ là các khái niệm liên quan nhưng không đồng nhất. Một optional client scope có thể cần được yêu cầu khi xin token, nhưng bản thân tên scope không thay thế cấu hình quyền.

## 7. Cấu hình audience cho API

Một token được ký hợp lệ bởi Keycloak chưa chắc được phát hành cho `inventory-api`. API cần kiểm tra audience theo hợp đồng token của mình.

Vì vậy, hãy xác định cách audience đích được đưa vào token, chẳng hạn một audience mapper/client scope được cấu hình phù hợp, hoặc cơ chế giải quyết audience dựa trên role khi đã được thiết kế và kiểm chứng.

Không mặc định rằng `client_id` của bên xin token tự là audience của mọi API được gọi. Cũng không dùng `azp` thay thế cho `aud` một cách tùy ý:

- `azp`, khi có trong token theo cấu hình, thường giúp nhận diện client được cấp/ủy quyền trong ngữ cảnh tương ứng.
- `aud` cho biết bên nhận mà token dành cho theo hợp đồng token.

API nên kiểm tra đúng thông tin nó yêu cầu, không chỉ tìm Client ID ở bất kỳ vị trí nào trong payload.

## 8. Xin access token từ token endpoint

Yêu cầu có dạng:

```http
POST /realms/automation/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-sync-worker&client_secret=<credential>
```

Đây là biểu diễn minh họa. Các trường phải được form-encode đúng và gửi qua HTTPS. Secret thuộc body hoặc cơ chế xác thực client được hỗ trợ, không đặt trên query string của URL.

Keycloak có thể chấp nhận phương thức như HTTP Basic hoặc secret trong body theo cấu hình/phương thức xác thực hỗ trợ. Chọn một phương thức thống nhất và dùng thư viện OAuth hoặc HTTP xử lý encoding đúng, thay vì tự dựng chuỗi credential có thể chứa ký tự đặc biệt.

### Ví dụ PowerShell dùng credential đã được cấp cho môi trường chạy

Ví dụ sau dùng secret trong form body để minh họa đường gọi. Các biến môi trường phải được hệ thống triển khai cung cấp trước; không điền secret thật vào đoạn mã lưu trong repository.

```powershell
$tokenEndpoint = 'https://sso.example.org/realms/automation/protocol/openid-connect/token'

if ([string]::IsNullOrWhiteSpace($env:KC_CLIENT_ID) -or
    [string]::IsNullOrWhiteSpace($env:KC_CLIENT_SECRET)) {
    throw 'Missing client credentials'
}

$tokenResult = Invoke-RestMethod `
    -Method Post `
    -Uri $tokenEndpoint `
    -ContentType 'application/x-www-form-urlencoded' `
    -Body @{
        grant_type    = 'client_credentials'
        client_id     = $env:KC_CLIENT_ID
        client_secret = $env:KC_CLIENT_SECRET
    }

$tokenResult | Select-Object token_type, expires_in
```

Không in toàn bộ `$tokenResult` vào log vì nó chứa access token. Trong mã vận hành, thư viện OAuth và tích hợp kho bí mật có thể quản lý việc cấp credential, lấy token và che dữ liệu nhạy cảm nhất quán hơn.

Đây là mẫu yêu cầu, chưa phải lệnh đã được chạy với một hệ thống thật.

## 9. Đọc phản hồi token đúng mục đích

Một phản hồi minh họa:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

Giá trị thời hạn chỉ là ví dụ; dùng giá trị trả về từ cấu hình thực tế, không hard-code một thời hạn giả định.

Với client credentials, thường chỉ cần access token. Không xây luồng đăng nhập người dùng dựa trên service account hoặc giả định phải có ID token. Keycloak thường không trả refresh token cho client credentials theo cấu hình mặc định; các khả năng tùy chọn ở một số phiên bản không nên trở thành giả định của client.

Mô hình đơn giản là workload xin token mới khi token hiện tại gần hết hạn, bằng phương thức xác thực client đã được cấu hình. Nếu dùng một cơ chế refresh riêng, phải xác định rõ chính sách và kiểm chứng hỗ trợ của triển khai.

### Payload để đối chiếu cấu hình

Nếu access token là JWT, phần payload có thể chứa các thông tin như:

```json
{
  "iss": "https://sso.example.org/realms/automation",
  "sub": "<service-account-subject>",
  "aud": "inventory-api",
  "azp": "inventory-sync-worker",
  "exp": 1796000000,
  "resource_access": {
    "inventory-api": {
      "roles": ["stock-read"]
    }
  }
}
```

Đây là payload minh họa, không phải token hợp lệ. Các claim cụ thể phụ thuộc mapper và cấu hình; `aud` cũng có thể được biểu diễn bằng mảng khi có nhiều audience.

Giải mã Base64 để nhìn payload chỉ giúp chẩn đoán. API phải xác minh chữ ký hoặc kiểm tra token bằng cơ chế tin cậy phù hợp, cùng issuer, audience, thời gian và quyền.

## 10. Gọi API và xác nhận quyền

Sau khi có token:

```powershell
$apiResult = Invoke-RestMethod `
    -Method Get `
    -Uri 'https://inventory.example.org/api/stock' `
    -Headers @{
        Authorization = 'Bearer ' + $tokenResult.access_token
    }
```

API cần thực thi ít nhất hợp đồng xác thực/phân quyền đã chọn:

- Token do issuer được phép phát hành.
- Chữ ký hoặc trạng thái token hợp lệ theo cơ chế sử dụng.
- Token còn trong thời hạn được chấp nhận.
- Audience phù hợp với API.
- Có role/scope cần cho thao tác cụ thể.

Nên kiểm tra cả hai hướng:

```text
GET /api/stock
  → thành công với stock-read

POST /api/stock-adjustments
  → bị từ chối nếu không có quyền ghi tương ứng
```

Lấy token thành công nhưng API trả lỗi không có nghĩa phải cấp thêm mọi role. Hãy phân biệt lỗi xác thực token với lỗi thiếu quyền. Nhiều API dùng 401 cho vấn đề xác thực và 403 cho thiếu quyền, nhưng cần đọc hợp đồng và log của API thay vì chỉ suy từ mã HTTP.

## 11. Quản lý token trong workload

Một workload không cần xin token cho từng HTTP request nếu token hiện tại còn hợp lệ và chính sách cho phép tái sử dụng. Cách quản lý thường gồm:

1. Giữ token trong bộ nhớ của workload.
2. Dùng `expires_in` hoặc thông tin hiệu lực đã xác minh để tính thời điểm xin token mới.
3. Xin mới trước hạn một khoảng phù hợp để xử lý độ trễ.
4. Tránh nhiều luồng cùng xin token đồng thời gây tải đột biến.
5. Phân biệt lỗi credential cố định với lỗi kết nối tạm thời; retry có giới hạn cho lỗi phù hợp.

Không lưu access token dài hạn trong log hoặc một tệp chia sẻ chỉ để tránh phải gọi token endpoint. Token bearer có thể được người giữ nó sử dụng trong phạm vi được chấp nhận.

Cũng không coi việc xác thực client bằng một cơ chế mạnh hơn tự làm mọi access token trở thành token ràng buộc với khóa. Cơ chế ràng buộc token, nếu có, cần được cấu hình và kiểm tra riêng.

## 12. Lỗi thường gặp khi bật flow

| Triệu chứng | Kiểm tra ưu tiên |
|---|---|
| `invalid_client` hoặc lỗi xác thực client | Đúng realm, Client ID, credential, phương thức xác thực và trạng thái client |
| Client không được dùng grant | Client authentication và service account capability đã bật/lưu chưa |
| Lỗi encoding hoặc request | Content-Type là form, `grant_type` đúng, body được mã hóa đúng |
| Có token nhưng thiếu role | Role service account, role scope mappings, client scopes và mapper |
| Có role nhưng sai audience | Audience mapper/client scope hoặc cơ chế audience đã thiết kế |
| API vẫn từ chối | Issuer, chữ ký, audience, thời gian và quyền thao tác |
| Đổi secret xong một số instance lỗi | Credential được cấp cho các instance chưa đồng nhất hoặc còn cache cấu hình |
| Cần mật khẩu người dùng để xin token | Đang nhầm client credentials với luồng thông tin xác thực người dùng |

Tên mã lỗi và nội dung chi tiết có thể khác theo cấu hình hoặc phiên bản. Dùng chúng để định vị lớp lỗi, không để kết luận rằng phải mở thêm luồng hoặc cấp quyền rộng.

## 13. Ma trận kiểm chứng trước vận hành

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Client đúng, credential đúng, capability đã bật | Xin được access token |
| Credential sai | Không cấp token |
| Client hoặc service account capability không được phép | Không cấp token theo grant này |
| Chỉ có quyền đọc | API đọc thành công, thao tác ghi bị từ chối |
| Token không dành cho API | API từ chối theo kiểm tra audience |
| Token hết hạn | API từ chối, workload xin token mới theo thiết kế |
| Không yêu cầu optional client scope cần thiết | Token/phạm vi phản ánh đúng cấu hình, không tự có quyền ngoài yêu cầu |
| Role bị thu hồi | Token mới không còn quyền; token cũ được đánh giá theo cơ chế hiệu lực/thu hồi |
| Credential được xoay | Các instance dùng credential mới và ngừng dùng credential cũ theo kế hoạch |
| Client bị vô hiệu hóa | Không xin được token mới; đánh giá riêng token đã phát hành |

Đặc biệt, xoay secret hoặc disable client không tự làm một JWT bearer đã phát hành biến mất khỏi API chỉ kiểm tra cục bộ. Cần chính sách thời hạn và thu hồi phù hợp nếu yêu cầu ngừng truy cập nhanh.

## 14. Một cấu hình hoàn chỉnh cần có chủ sở hữu

Trước khi coi workload sẵn sàng, ghi lại:

```text
Workload: inventory-sync-worker
Chủ sở hữu: đội vận hành nghiệp vụ được chỉ định
Realm: automation
Grant: client_credentials
Phương thức xác thực client: đã thống nhất
Role: inventory-api:stock-read
Audience: inventory-api
Nơi cấp credential: hệ thống quản lý bí mật của triển khai
Cách lấy token mới: trước khi hết hạn theo chính sách
Cách thu hồi: credential/client + quyền + xử lý token theo yêu cầu
Bằng chứng: API đọc được, API ghi bị từ chối
```

Bật Client Credentials Flow là bước mở khả năng nhận token cho danh tính máy. Kết quả vận hành đúng còn đòi hỏi phương thức xác thực client được bảo vệ, service account có quyền tối thiểu, token có audience phù hợp và API thực thi đầy đủ hợp đồng đó.