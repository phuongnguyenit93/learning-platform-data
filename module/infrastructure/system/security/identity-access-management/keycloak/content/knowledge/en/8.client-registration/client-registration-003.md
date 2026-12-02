# Client ID, client secret và mã định danh nội bộ

Trong Keycloak, một client có thể đồng thời có tên hiển thị, Client ID, mã định danh nội bộ và thông tin xác thực như client secret. Những giá trị này phục vụ các mục đích khác nhau. Nhầm lẫn giữa chúng thường gây lỗi đăng nhập, gọi sai Admin REST API hoặc làm lộ bí mật vào trình duyệt và kho mã nguồn.

Cách phân biệt cốt lõi là:

- **Client ID** cho biết ứng dụng nào đang tham gia giao thức.
- **Client secret** là một loại thông tin xác thực để client phù hợp chứng minh danh tính của nó.
- **Mã định danh nội bộ** giúp Keycloak và công cụ quản trị trỏ đến đúng đối tượng client.

Một định danh không tự trở thành bằng chứng xác thực chỉ vì khó đoán. Ngược lại, secret phải được bảo vệ theo vòng đời thông tin xác thực, dù tên client hoàn toàn công khai.

## 1. Bảng phân biệt nhanh

| Giá trị | Ví dụ minh họa | Nơi thường sử dụng | Có phải bí mật? |
|---|---|---|---|
| Client ID | `finance-web` | Tham số `client_id`, cấu hình ứng dụng, hợp đồng giao thức | Không phải thông tin xác thực |
| Tên hiển thị | `Cổng Tài chính` | Giao diện quản trị hoặc giao diện liên quan | Không phải thông tin xác thực |
| Client secret | Một giá trị do hệ thống quản lý thông tin xác thực cung cấp | Xác thực confidential client theo phương thức đã cấu hình | Có |
| ID nội bộ của client | `7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012` | Đường dẫn Admin REST API và liên kết quản trị | Không thay thế secret |

Ví dụ biểu diễn client đã lược bỏ nhiều field:

```json
{
  "id": "7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012",
  "clientId": "finance-web",
  "name": "Cổng Tài chính",
  "protocol": "openid-connect",
  "enabled": true
}
```

Ở đây:

```text
id        -> đối tượng quản trị nội bộ
clientId  -> tên nhận diện client trong giao thức/cấu hình
name      -> tên cho con người đọc
```

Các response và file cấu hình khác có thể mang thêm thông tin nhạy cảm. Không xuất toàn bộ biểu diễn client ra log chỉ vì ví dụ rút gọn trên không chứa secret.

## 2. Client ID là định danh giao thức

Với OIDC, client gửi `client_id` để Keycloak xác định cấu hình ứng dụng đang yêu cầu đăng nhập hoặc token.

Ví dụ một phần authorization request:

```text
client_id=finance-web
response_type=code
scope=openid
```

Một request đầy đủ còn cần redirect URI, các tham số bảo vệ luồng và những giá trị khác theo cấu hình. Client ID chỉ chọn ứng dụng; nó không chứng minh bên gửi request thực sự là chủ sở hữu ứng dụng đó.

### Phạm vi duy nhất

Client ID được quản lý trong phạm vi realm. Hai realm khác nhau có thể có cùng Client ID `finance-web` nhưng đại diện cho hai đối tượng khác nhau.

Vì vậy, cấu hình thực tế phải xác định ít nhất:

```text
issuer/realm + client_id
```

Không chỉ ghi `client_id=finance-web` rồi để ứng dụng tự suy đoán realm theo tên người dùng hoặc dữ liệu không tin cậy. Đối với nền tảng nhiều tenant, việc chọn sai issuer có thể dẫn đến nhầm ranh giới danh tính và quyền.

### Client ID có thể nhìn thấy ở phía người dùng

Trong một luồng đăng nhập trình duyệt, Client ID thường xuất hiện trong request đến authorization endpoint. Vì vậy không thiết kế bảo mật dựa trên giả định người ngoài không biết Client ID.

Có thể dùng một tên dài hoặc ngẫu nhiên nếu có lý do vận hành, nhưng tính khó đoán không thay thế xác thực client, kiểm tra redirect URI, PKCE hoặc xác minh token.

### Quy ước đặt tên

Một tên phù hợp nên ổn định, có chủ sở hữu và phản ánh vai trò ứng dụng:

```text
finance-web
billing-api
billing-worker
support-portal
```

Tránh dùng tên hiển thị thay cho định danh giao thức hoặc nhét bí mật vào tên:

```text
Cổng Tài chính mới nhất
finance-web-secret-...
client-cua-minh-tam-thoi
```

Quy ước như chữ thường ASCII và dấu gạch nối giúp giảm sai sót, nhưng là quy ước của tổ chức, không phải bằng chứng bảo mật. Tên môi trường chỉ nên được thêm khi phù hợp với mô hình triển khai; nếu môi trường đã tách bằng realm hoặc hệ thống riêng, cần giữ cấu hình rõ ràng và nhất quán.

## 3. Client secret là thông tin xác thực của client

Client secret là một bí mật chia sẻ được dùng trong phương thức xác thực client tương ứng. Nó giúp một client có khả năng giữ bí mật chứng minh danh tính với Keycloak, chẳng hạn khi gọi token endpoint.

Client secret không phải:

- Mật khẩu của người dùng.
- Access token hoặc refresh token.
- Khóa ký token của realm.
- Mã định danh nội bộ của client.
- Bằng chứng rằng client được phép làm mọi việc.

Xác thực client thành công chỉ giải quyết câu hỏi “đây có phải client được đăng ký theo phương thức đó không?”. Keycloak còn phải kiểm tra luồng được bật, authorization code hoặc grant tương ứng, quyền của chủ thể, scope và các chính sách khác.

### Confidential client và public client

| Loại môi trường | Khả năng giữ bí mật | Cách tiếp cận |
|---|---|---|
| Backend do tổ chức vận hành | Có thể bảo vệ secret bằng cơ chế máy chủ phù hợp | Có thể dùng confidential client và phương thức xác thực đã chọn |
| Tiến trình máy chạy trên hạ tầng được quản lý | Có thể sử dụng kho bí mật hoặc thông tin xác thực máy | Dùng danh tính máy, quyền tối thiểu |
| Ứng dụng chạy hoàn toàn trong trình duyệt | Không giữ được secret tĩnh trước người dùng | Public client, dùng cơ chế bảo vệ luồng phù hợp như Authorization Code với PKCE |
| Ứng dụng native phân phối đến thiết bị người dùng | Không thể coi secret nhúng chung là bí mật an toàn | Thiết kế public client theo nền tảng và luồng phù hợp |

Các phiên bản giao diện Keycloak có thể biểu diễn điều này bằng Client authentication bật/tắt hoặc các thuật ngữ cấu hình khác. Cần xem đúng phương thức xác thực đang chọn, không chỉ tìm xem có field secret hay không.

Một file `.env` được đóng gói vào mã frontend không phải kho bí mật. Mã được làm rối, ứng dụng mobile được biên dịch hoặc secret bị che trong giao diện cũng không biến nó thành bí mật mà client công khai có thể bảo vệ đáng tin cậy.

Nếu một hệ thống có cả frontend và backend, phải xác định nơi thực sự trao đổi token và giữ thông tin xác thực. Không đưa secret của backend cho trình duyệt để tiện tái sử dụng cấu hình.

### Không phải client nào cũng dùng shared secret

Một confidential client có thể dùng phương thức xác thực khác được hỗ trợ và cấu hình phù hợp, chẳng hạn cơ chế dựa trên khóa bất đối xứng. Khi đó cần quản lý đúng private key, public key và thuật toán liên quan, thay vì tiếp tục giả định mọi client đều có một chuỗi secret.

Sự lựa chọn phương thức phải phù hợp với phiên bản, client library và yêu cầu vận hành. Không tự đổi phương thức trên Keycloak mà chưa chuẩn bị phía ứng dụng.

## 4. Ví dụ sử dụng tại token endpoint

Giả sử backend `finance-web` dùng Authorization Code và phương thức xác thực bằng client secret. Một token request có thể có dạng:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <giá trị do thư viện OAuth tạo từ thông tin xác thực client>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=<redirect-uri-da-ma-hoa>&code_verifier=<pkce-verifier>
```

Thư viện phải sử dụng đúng Client ID và secret, đồng thời mã hóa theo phương thức OAuth đã cấu hình. Không tự ghép chuỗi thiếu xử lý ký tự đặc biệt rồi giả định mọi secret đều hoạt động.

Trong ví dụ:

- Client ID được dùng để nhận diện `finance-web` trong bước xác thực client.
- Secret chứng minh quyền sử dụng thông tin xác thực của client.
- Authorization code liên kết với kết quả cấp phép của luồng.
- Redirect URI và PKCE được kiểm tra theo điều kiện tương ứng.

Secret đúng không làm một authorization code hết hạn trở lại hợp lệ. Secret đúng cũng không cho phép dùng code đã cấp cho client khác.

Với client credentials, client còn cần được cấu hình cho luồng và service account phù hợp. Secret không tự gán role cho service account hoặc mở mọi scope.

Không đưa secret vào URL query để xác thực. URL dễ xuất hiện trong lịch sử, log, hệ thống quan sát và thông tin chuyển tiếp. Dùng phương thức mà server và client đã thống nhất, qua kết nối bảo mật, với công cụ không ghi lộ credential.

## 5. Mã định danh nội bộ dùng cho quản trị

Keycloak thường cấp một ID nội bộ cho đối tượng client. Trong Admin REST API, nhiều đường dẫn yêu cầu ID này, không yêu cầu Client ID.

Ví dụ:

```http
GET /admin/realms/workforce/clients/{client-internal-id}
Authorization: Bearer <admin-access-token>
```

Nếu `{client-internal-id}` được thay bằng `finance-web` trong khi API yêu cầu ID nội bộ, request có thể không tìm được đối tượng. Điều này không chứng minh client chưa tồn tại.

### Tìm ID từ Client ID

Có thể truy vấn danh sách client theo Client ID:

```http
GET /admin/realms/workforce/clients?clientId=finance-web
Authorization: Bearer <admin-access-token>
```

Công cụ quản trị cần đọc response, kiểm tra đúng `clientId` và lấy field `id`. Không lấy phần tử đầu tiên một cách mù quáng nếu chưa xác minh kết quả truy vấn.

Ví dụ kết quả rút gọn:

```json
[
  {
    "id": "7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012",
    "clientId": "finance-web",
    "name": "Cổng Tài chính"
  }
]
```

Sau đó gọi tài nguyên theo ID nội bộ:

```http
GET /admin/realms/workforce/clients/7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012
Authorization: Bearer <admin-access-token>
```

Query parameters cần được mã hóa đúng. Nếu công cụ liệt kê nhiều client, phải xử lý phân trang và điều kiện tìm kiếm theo endpoint đang dùng.

### Đừng dùng ID nội bộ thay Client ID trong OIDC

Một lỗi đối xứng là lấy ID từ URL quản trị rồi gửi:

```text
client_id=7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012
```

Nếu Client ID thật là `finance-web`, đây là giá trị sai cho giao thức. Hai ID có thể cùng là chuỗi, nhưng không thay thế nhau.

### Không giả định ID giống nhau giữa các môi trường

Development, staging và production có thể cùng Client ID nhưng ID nội bộ khác nhau. Khi tự động hóa, hãy phân giải trong đúng realm/môi trường hoặc sử dụng dữ liệu triển khai đã được xác minh.

Không sao chép cứng một ID quản trị từ môi trường thử nghiệm sang production rồi coi đó là định danh giao thức dùng chung.

## 6. Không nhầm với các định danh trong token

Một access token OIDC có thể chứa:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "azp": "finance-web",
  "aud": "billing-api",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  }
}
```

Payload này chỉ minh họa, không phải token đầy đủ. Cấu trúc cụ thể phụ thuộc cấu hình mapper và luồng phát hành.

| Field | Ý nghĩa cần phân biệt |
|---|---|
| `iss` | Bên phát hành và ngữ cảnh realm |
| `sub` | Chủ thể của token; không mặc định là Client ID |
| `azp` | Client được xác định trong luồng phát hành tương ứng |
| `aud` | Bên nhận dự kiến của token |
| `resource_access` | Namespace client role theo cấu hình mapper |
| `kid` ở JWT header khi có | Định danh khóa ký, không phải ID nội bộ của client |

Không dùng client secret làm khóa kiểm chữ ký một JWT được ký bằng thuật toán bất đối xứng như RS256. API phải xác minh theo khóa công khai và metadata của issuer, cùng thuật toán, audience, thời hạn và các điều kiện yêu cầu.

Nếu một API gọi introspection endpoint bằng thông tin xác thực client, đó là xác thực request introspection. Nó khác với việc dùng secret để kiểm chữ ký JWT cục bộ.

## 7. SAML cũng có định danh client nhưng cơ chế khác

Trong một client SAML, Client ID thường liên quan đến Entity ID/issuer của service provider theo cấu hình tích hợp. Không áp dụng máy móc ý nghĩa `client_id` và client secret của token endpoint OIDC vào SAML.

SAML thường cần xem xét các yếu tố như:

- Entity ID của service provider.
- Assertion Consumer Service URL và endpoint liên quan.
- Chữ ký request/assertion.
- Chứng thư và private key tương ứng.
- Audience, recipient và thời hạn assertion.

Chứng thư công khai không phải client secret. Private key là bí mật phải được bảo vệ. Khóa ký của Keycloak và khóa của service provider cũng không phải cùng một đối tượng chỉ vì cả hai tham gia một tích hợp.

Mã định danh nội bộ vẫn phục vụ quản trị client trong Keycloak. Vì vậy, ngay cả với SAML vẫn phải phân biệt định danh giao thức, định danh quản trị và thông tin mật dùng cho mật mã.

## 8. Đăng ký client còn có những credential khác

Trong các luồng đăng ký client được hỗ trợ, có thể gặp initial access token hoặc registration access token. Chúng không phải client secret.

| Giá trị | Mục đích điển hình |
|---|---|
| Initial access token | Cho phép thực hiện đăng ký client trong phạm vi được cấp |
| Registration access token | Quản lý đăng ký client theo cơ chế đăng ký tương ứng |
| Admin access token | Thực hiện thao tác quản trị theo quyền của chủ thể quản trị |
| Client secret | Xác thực client bằng phương thức shared secret đã cấu hình |

Không đưa registration access token vào field client secret. Không dùng admin access token như credential lâu dài của ứng dụng chỉ vì nó gọi được nhiều API.

File xuất cấu hình hoặc kết quả đăng ký có thể chứa nhiều loại thông tin nhạy cảm cùng lúc. Chỉ phân phối từng giá trị cho đúng thành phần cần sử dụng và quản lý theo vòng đời của nó.

## 9. Lưu trữ và phân phối secret

Một cấu hình ứng dụng có thể tách dữ liệu công khai khỏi tham chiếu bí mật:

```yaml
identity:
  issuer: https://identity.example.test/realms/workforce
  client_id: finance-web
  client_secret_reference: secrets/production/finance-web/oauth-client
```

Đây là cấu hình minh họa của ứng dụng, không phải schema cấu hình bắt buộc của Keycloak. Thành phần triển khai phải giải quyết secret reference bằng cơ chế được quản lý.

Nguyên tắc vận hành:

- Mỗi ứng dụng và môi trường dùng thông tin xác thực phù hợp, tránh chia sẻ một secret cho nhiều trách nhiệm không liên quan.
- Chỉ những workload và người vận hành cần thiết được đọc secret.
- Không ghi secret vào log, thông báo lỗi, ticket, ảnh chụp hoặc tài liệu hướng dẫn.
- Không commit secret hay file export chứa secret vào kho mã nguồn.
- Không để quy trình build frontend đóng gói secret của backend.
- Có thể theo dõi phiên bản credential và thời điểm cập nhật mà không lưu giá trị secret trong bằng chứng.

Biến môi trường là một phương tiện phân phối cấu hình trong một số hệ thống, không tự là giải pháp bảo vệ đầy đủ. Cần đánh giá ai đọc được cấu hình tiến trình, log triển khai và công cụ chẩn đoán. Lựa chọn kho bí mật phải đi cùng kiểm soát truy cập và quy trình cập nhật.

Không dùng chung client secret của production với development để tránh phải cấu hình lại. Một sự cố ở môi trường ít được bảo vệ hơn có thể ảnh hưởng trực tiếp credential production.

## 10. Xoay vòng client secret

Rotation thay secret đang dùng bằng thông tin xác thực mới. Việc này cần phối hợp Keycloak và tất cả bản sao ứng dụng sử dụng secret.

### Không mặc định luôn có khoảng chồng lấn

Khả năng giữ secret cũ trong thời gian chuyển tiếp, chính sách hết hạn và hành vi tái tạo phụ thuộc phiên bản, phương thức xác thực và client policies đang cấu hình.

Không giả định Keycloak luôn chấp nhận hai secret hoặc secret cũ sẽ tiếp tục hợp lệ sau khi bấm regenerate. Nếu hệ thống chưa cấu hình và kiểm chứng cơ chế chồng lấn, kế hoạch phải tính đến thời điểm chuyển đổi phối hợp.

### Quy trình rotation

1. Kiểm kê consumer: các replica, worker, tác vụ nền và môi trường đang dùng credential.
2. Xác định cơ chế rotation và hành vi của secret cũ trong cấu hình hiện tại.
3. Tạo credential mới bằng thao tác quản trị được kiểm soát.
4. Cập nhật kho bí mật và consumer theo kế hoạch, bao gồm cache hoặc tiến trình cần nạp lại cấu hình.
5. Kiểm tra việc xác thực client bằng credential mới.
6. Ngừng chấp nhận credential cũ theo chính sách được hỗ trợ.
7. Xác minh consumer không còn phụ thuộc bản cũ và ghi bằng chứng hoàn tất.

Với shared secret, Admin REST API có thao tác quản trị tạo mới/tái tạo tại tài nguyên tương ứng, chẳng hạn:

```http
POST /admin/realms/{realm}/clients/{client-internal-id}/client-secret
Authorization: Bearer <admin-access-token>
```

Đây là thao tác thay đổi thông tin xác thực, không phải request kiểm tra trạng thái vô hại. Không gọi thử trong script chẩn đoán và không retry mù quáng khi chưa biết lần gọi trước đã tạo secret mới hay chưa. Response có thể chứa credential nhạy cảm nên phải xử lý bằng đường quản lý bí mật, không in ra log.

### Rotation không tự thu hồi mọi token đã phát hành

Thay client secret chủ yếu tác động đến khả năng client tiếp tục xác thực bằng credential đó. Access token đã ký không tự biến mất hoặc đổi payload.

Có thể xảy ra:

- Request xin token mới bằng secret cũ bị từ chối.
- Access token cũ vẫn được API chấp nhận đến khi hết hiệu lực theo cơ chế triển khai.
- Refresh request của confidential client thất bại nếu ứng dụng chưa nạp credential mới.
- Một replica cập nhật thành công nhưng replica khác vẫn dùng secret cũ, gây lỗi chập chờn.

Nếu rotation do lộ bí mật, phải đánh giá token và phiên được tạo trong khoảng thời gian bị ảnh hưởng, cùng quyền service account và hành động tại API. Rotation đơn thuần không chứng minh sự cố đã được xử lý toàn bộ.

## 11. Thay đổi Client ID và xóa–tạo lại client

Client ID thường trở thành một hợp đồng tích hợp. Đổi nó có thể ảnh hưởng:

- Cấu hình `client_id` ở ứng dụng và công cụ triển khai.
- Những claim hoặc audience được cấu hình theo Client ID.
- Namespace client role trong token.
- Policy, mapper, cấu hình gọi API và công cụ vận hành.
- Các tích hợp đăng nhập, đăng xuất và phiên liên quan.

Mức tác động cụ thể phụ thuộc cách hệ thống cấu hình và những reference đang tồn tại. Không xem đổi Client ID là sửa một nhãn hiển thị.

Nếu chỉ cần đổi tên con người nhìn thấy, hãy đánh giá field tên hiển thị thay vì lập tức thay Client ID. Nếu thực sự cần đổi định danh, kiểm kê consumer và lên kế hoạch chuyển đổi token/phiên cùng hợp đồng claim.

Xóa rồi tạo lại một client cùng Client ID có thể tạo ID nội bộ khác và làm mất cấu hình, role mappings hoặc liên kết quản trị. Tên giống nhau không chứng minh đó là cùng đối tượng trước đây.

Công cụ triển khai có thể sử dụng logic:

```text
tìm client theo Client ID trong đúng realm
xác minh đối tượng và trạng thái dự kiến
nếu tồn tại:
    cập nhật những field đã được quản lý và phê duyệt
nếu chưa tồn tại:
    tạo theo quy trình đăng ký
không xóa–tạo lại chỉ để tránh xử lý khác biệt
```

Không tái tạo secret mỗi lần chạy triển khai nếu không có yêu cầu rotation. Thao tác đó có thể làm các consumer mất đồng bộ mà không tạo thêm giá trị bảo mật thực tế.

## 12. Chẩn đoán lỗi theo đúng loại giá trị

### `invalid_client`

Lỗi này có thể liên quan đến nhiều nguyên nhân: sai realm, sai Client ID, client bị tắt, phương thức xác thực không phù hợp, secret sai hoặc đã thay đổi. Không kết luận ngay rằng chỉ cần tạo secret mới.

Trình tự kiểm tra:

```text
đúng issuer/realm?
đúng Client ID giao thức?
client đang bật?
phương thức xác thực hai phía có khớp?
consumer có dùng đúng phiên bản credential?
request có được mã hóa đúng?
```

Chỉ kiểm tra sự tồn tại và phiên bản secret bằng thông tin vận hành an toàn; không yêu cầu người dùng gửi secret vào ticket.

### Admin API không tìm thấy client

Kiểm tra realm và việc endpoint đang yêu cầu ID nội bộ hay Client ID. Dùng truy vấn quản trị để phân giải thay vì thử ngẫu nhiên nhiều chuỗi ID.

Quyền quản trị cũng có thể ảnh hưởng khả năng xem hoặc thao tác tài nguyên. Không mở rộng quyền toàn realm chỉ để chữa một lỗi tra cứu khi chưa xác định nguyên nhân.

### `unauthorized_client` hoặc lỗi grant

Client có thể đã xác thực nhưng không được phép dùng loại luồng đang yêu cầu. Secret đúng không bật thay cấu hình Authorization Code, service account hay grant tương ứng.

### `invalid_grant`

Lỗi có thể nằm ở authorization code, redirect URI, PKCE, refresh token hoặc điều kiện luồng. Không coi đây là bằng chứng chắc chắn client secret đã sai. Cần xem log và response theo ngữ cảnh, tránh làm lộ credential khi tăng mức chẩn đoán.

### Lỗi xuất hiện theo từng replica

Kiểm tra phiên bản secret được nạp, thời điểm cập nhật và cache cấu hình của từng consumer. Sự khác biệt giữa các replica có thể tạo lỗi ngẫu nhiên sau rotation dù Keycloak hoạt động bình thường.

## 13. Tình huống áp dụng

Một hệ thống có SPA `finance-ui`, backend `finance-backend` và API `billing-api`. Đội triển khai vô tình lấy secret của backend đưa vào cấu hình build SPA. Đồng thời, script quản trị dùng `clientId` trong endpoint yêu cầu ID nội bộ.

Hai lỗi cần được xử lý độc lập:

1. Secret đã phân phối tới trình duyệt phải được đánh giá như credential có thể đã lộ. Cần loại bỏ khỏi frontend, rotation theo quy trình và kiểm tra việc sử dụng liên quan.
2. Script cần phân giải `clientId` sang `id` trong đúng realm trước khi gọi tài nguyên quản trị.

Không giải quyết lỗi thứ nhất bằng cách đổi Client ID cho khó đoán. Không giải quyết lỗi thứ hai bằng cách regenerate secret. Mỗi giá trị phục vụ một mục đích khác nhau.

Mô hình đích cần xác định rõ thành phần nào là public client, thành phần nào xác thực bằng credential máy chủ, token được trao đổi ở đâu và API kiểm tra audience/role nào. Cấu hình trong trình duyệt chỉ chứa thông tin có thể công khai; secret nằm ở consumer có khả năng bảo vệ nó.

## 14. Các kiểm chứng cần hoàn thành

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Request OIDC dùng Client ID đúng và realm đúng | Chọn đúng cấu hình client |
| Request dùng ID nội bộ thay `client_id` | Không được coi là định danh giao thức đúng |
| Admin API dùng Client ID tại chỗ yêu cầu internal ID | Công cụ phát hiện và phân giải đúng |
| Người biết Client ID nhưng không có credential cần thiết | Không xác thực được như confidential client |
| Frontend được kiểm tra mã và cấu hình phát hành | Không chứa secret máy chủ |
| Service account có secret đúng nhưng thiếu quyền | Không được cấp quyền nghiệp vụ còn thiếu |
| Rotation giữa nhiều replica | Consumer dùng credential mới nhất quán |
| Secret cũ được loại bỏ | Không tiếp tục xác thực client bằng bản cũ |
| Access token phát hành trước rotation | Hiệu lực được đánh giá riêng, không suy đoán đã bị thu hồi |
| Client ID được đổi hoặc client được tạo lại | Các phụ thuộc được kiểm kê và kiểm chứng |
| Tích hợp SAML | Phân biệt Entity ID, ID quản trị và khóa/chứng thư |

Quản lý client rõ ràng bắt đầu từ việc đặt đúng câu hỏi: cần nhận diện ứng dụng, nhận diện đối tượng quản trị hay chứng minh danh tính của client? Khi ba mục đích này được tách rõ, việc đăng ký, tích hợp, rotation và xử lý sự cố trở nên chính xác hơn.