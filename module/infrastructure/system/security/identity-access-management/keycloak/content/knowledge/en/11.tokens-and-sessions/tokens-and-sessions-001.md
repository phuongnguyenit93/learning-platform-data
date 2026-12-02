# Access token, ID token và refresh token

Một lần đăng nhập OIDC qua Keycloak có thể trả về access token, ID token và refresh token. Chúng có thể cùng xuất hiện trong một response, đôi khi có hình thức tương tự nhau, nhưng phục vụ ba trách nhiệm khác nhau.

- **Access token:** bằng chứng để gọi API theo phạm vi được cấp.
- **ID token:** thông tin giúp client OIDC xác minh kết quả đăng nhập.
- **Refresh token:** bằng chứng để yêu cầu token mới theo điều kiện của grant và phiên.

Phân biệt đúng ba loại giúp tránh những lỗi như gửi ID token đến API, dùng refresh token làm bearer credential hoặc cho rằng logout đã vô hiệu hóa mọi token còn lưu hành.

## 1. Bảng so sánh cốt lõi

| Khía cạnh | Access token | ID token | Refresh token |
|---|---|---|---|
| Câu hỏi chính | Có bằng chứng truy cập nào cho resource server? | Client nhận được kết quả đăng nhập nào? | Có thể xin token mới theo grant này không? |
| Bên sử dụng chính | API/resource server | Client OIDC | Token endpoint của authorization server |
| Bên phát hành | Keycloak theo cấu hình | Keycloak trong luồng OIDC tương ứng | Keycloak khi luồng/cấu hình cho phép |
| Nơi gửi điển hình | Header Authorization khi gọi API | Client nhận và xác minh theo giao thức | Request tới token endpoint |
| Audience/mục đích | API được phép nhận | Client đăng nhập | Bị ràng buộc và sử dụng theo hợp đồng refresh |
| Có đại diện người dùng không? | Có thể là user hoặc danh tính máy | Kết quả đăng nhập của chủ thể theo OIDC | Liên kết grant/phiên, không tự là bằng chứng gọi API |
| Có nên gửi tới mọi dịch vụ? | Chỉ tới bên nhận phù hợp | Không | Không |
| Client nên tự phân tích không? | Theo hợp đồng; không mặc định mọi token đều là JWT | Xử lý bằng thư viện OIDC phù hợp | Nên coi là opaque credential, không dựa vào cấu trúc nội bộ |

Không chọn loại token bằng cách xem chuỗi nào dài hơn hoặc payload nào có nhiều thông tin hơn. Bên nhận và mục đích sử dụng mới là ranh giới quan trọng.

## 2. Ba loại token trong một luồng đăng nhập

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client OIDC
    participant K as Keycloak
    participant A as API
    U->>C: Bắt đầu đăng nhập
    C->>K: Luồng cấp phép OIDC
    K-->>C: Code qua callback theo luồng
    C->>K: Đổi code tại token endpoint
    K-->>C: ID token, access token và refresh token khi được cấp
    C->>C: Xác minh ID token, thiết lập phiên ứng dụng
    C->>A: Access token để gọi API
    A->>A: Xác minh token và phân quyền
    C->>K: Refresh token để xin token mới khi phù hợp
    K-->>C: Token response mới hoặc lỗi
```

Sơ đồ minh họa Authorization Code Flow. Không phải mọi grant đều trả cả ba loại.

| Luồng | Access token | ID token | Refresh token |
|---|---|---|---|
| Authorization Code có yêu cầu OIDC phù hợp | Theo grant | Theo luồng OIDC | Khi được cấp theo cấu hình |
| Implicit | Theo response type | Theo response type OIDC | Không phải cơ chế refresh chuẩn của implicit |
| Client credentials | Thông thường có nếu grant hợp lệ | Không phải kết quả đăng nhập người dùng | Không nên mặc định phụ thuộc refresh; tùy chọn triển khai cần kiểm tra riêng |

Gửi tên scope hoặc bật một mapper không tự biến luồng máy–máy thành một lần đăng nhập người dùng.

## 3. Access token: bằng chứng gọi API

Access token được trình cho resource server để thực hiện hành động trong phạm vi hệ thống đã cấp. API phải xác minh token và áp dụng chính sách của mình.

Ví dụ request:

```http
GET /invoices/INV-2048
Authorization: Bearer <access-token>
```

Bearer có nghĩa bên giữ bằng chứng có thể sử dụng nó theo mô hình tương ứng. Nếu hệ thống dùng token ràng buộc bên gửi, cần cả việc phát hành và thực thi ràng buộc theo hồ sơ; không suy ra chỉ từ việc client xác thực mạnh khi xin token.

### Access token có thể mang gì?

Một JWT access token Keycloak có thể có payload rút gọn:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "aud": "billing-api",
  "azp": "finance-web",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  },
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

Đây là ví dụ đã lược bỏ nhiều claim. Cấu trúc và dữ liệu thực tế phụ thuộc scope, mapper, luồng và cấu hình.

API Billing cần kiểm tra:

```text
issuer được phép
chữ ký, thuật toán hoặc cơ chế xác minh phù hợp loại token
audience dành cho billing-api
thời hạn và điều kiện hồ sơ
role trong đúng namespace
phạm vi tenant/tài nguyên
điều kiện nghiệp vụ
```

Role `invoice.read` không cho duyệt hóa đơn. Đúng role vẫn không cho đọc hóa đơn thuộc tenant ngoài phạm vi.

### Chủ thể không luôn là người dùng tương tác

Với client credentials, `sub` có thể là service account. Không suy ra có người dùng cuối vừa đăng nhập chỉ vì token có `sub` hoặc tên hiển thị.

Danh tính cần được hiểu trong ngữ cảnh issuer. Hai realm có cùng chuỗi subject không tự là cùng một người hay workload.

## 4. ID token: kết quả đăng nhập dành cho client

ID token thuộc giao thức OpenID Connect và được client dùng để xác minh thông tin về lần đăng nhập. Nó không phải access token thứ hai có thể gửi tùy ý đến API.

Ví dụ payload rút gọn:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "aud": "finance-web",
  "nonce": "nonce-cua-giao-dich",
  "preferred_username": "lan"
}
```

Payload không đầy đủ và chỉ minh họa sự khác biệt audience. Claim được phát hành thực tế phụ thuộc luồng và mapper.

Client phải xác minh theo thư viện và hồ sơ phù hợp:

- Issuer khớp nguồn tin cậy của transaction.
- Chữ ký và thuật toán đúng.
- Audience dành cho đúng client, cùng điều kiện authorized party khi áp dụng.
- Thời hạn và các điều kiện thời gian.
- Nonce của giao dịch khi luồng yêu cầu/sử dụng.
- Những yêu cầu về hash, thời điểm xác thực hoặc mức xác thực khi hồ sơ đặt ra.

Không chỉ decode rồi lấy `sub`. Không dùng email hoặc tên hiển thị làm bằng chứng thay cho định danh và xác minh giao thức.

### ID token không chứng minh người dùng đang hoạt động ở mọi thời điểm

ID token là bằng chứng được phát hành trong một ngữ cảnh. Việc client đã xác minh nó và tạo phiên ứng dụng không có nghĩa mọi trạng thái tài khoản/phiên về sau đều tự cập nhật trong token đó.

Một ID token mới sau hoạt động làm mới, khi được phát hành, cũng không tự chứng minh người dùng vừa nhập lại mật khẩu hoặc thực hiện MFA. `iat` của token và thời điểm xác thực người dùng là những khái niệm khác nhau.

Nếu ứng dụng yêu cầu xác thực gần đây hoặc mức bảo đảm cụ thể, phải dùng luồng và kiểm tra phù hợp, chẳng hạn các điều kiện liên quan `auth_time`, `acr`/`amr` theo hợp đồng. Không suy từ role `admin` rằng người dùng đã hoàn thành MFA.

## 5. Vì sao API không được dùng ID token thay access token?

Hai loại có thể cùng issuer, cùng subject và đều được ký hợp lệ. Điều đó không làm chúng thay thế nhau.

| Khía cạnh | ID token | Access token |
|---|---|---|
| Mục đích | Kết quả đăng nhập của client | Truy cập resource server |
| Audience điển hình | Client OIDC | API theo hợp đồng |
| Dữ liệu | Thông tin xác thực/danh tính phù hợp | Quyền và thông tin cần cho API |
| Cách dùng | Client xác minh trong luồng OIDC | API xác minh trong request truy cập |

Nếu API chỉ kiểm chữ ký của realm rồi chấp nhận bất kỳ JWT nào, nó có thể nhận một token không được phát hành cho mục đích gọi API.

Cần kiểm tra mục đích token theo hồ sơ, audience và các ràng buộc liên quan; không chỉ nhận diện bằng việc header có `typ=JWT` hoặc payload có một field role. Mapper có thể đưa thông tin tương tự vào nhiều loại token, nhưng mục đích giao thức vẫn khác.

Nếu claim API cần chỉ có trong ID token, hãy xem lại mapper/hợp đồng dữ liệu. Gửi ID token đến API không phải cách sửa phù hợp.

## 6. Refresh token: khả năng tiếp tục nhận token

Refresh token được gửi tới token endpoint để yêu cầu token mới theo grant và phiên liên quan. Nó không được dùng làm bearer token gọi API nghiệp vụ.

Vì có thể tạo thêm access token trong thời gian được phép, refresh token cần được bảo vệ như một credential có giá trị cao.

### Request minh họa của confidential client

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <thong-tin-xac-thuc-client-do-thu-vien-tao>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-da-form-encode>
```

Client phải xác thực theo phương thức đã đăng ký, có thể khác Basic. Public client không có shared secret tĩnh an toàn và cần dùng những tham số/bằng chứng phù hợp mô hình của nó.

Ví dụ phần body cho public client theo hợp đồng tương ứng:

```text
grant_type=refresh_token&client_id=portal-spa&refresh_token=<refresh-token-da-form-encode>
```

Client ID là thông tin nhận diện công khai, không tự bảo vệ refresh token nếu nó bị lộ. Cần bảo vệ nơi lưu, rotation hoặc các ràng buộc bên gửi khi thiết kế có sử dụng và hỗ trợ.

PKCE bảo vệ bước authorization code tương ứng. Không mặc định mọi refresh request chuẩn đều cần gửi lại code verifier như một cách xác thực client.

### Refresh không tự tăng phạm vi

Refresh token không phải chìa khóa để xin mọi role hoặc optional scope mới. Phạm vi còn chịu điều kiện của grant đã cấp, trạng thái hiện tại và chính sách server.

Nếu ứng dụng cần một phạm vi mới chưa được cấp, dùng cơ chế cấp phép phù hợp. Không thêm tùy ý `scope=admin` vào refresh request rồi kỳ vọng nó tạo quyền.

## 7. Đọc một token response

Một response có thể gồm:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "refresh_token": "<refresh-token>",
  "refresh_expires_in": 1800,
  "id_token": "<id-token>",
  "token_type": "Bearer",
  "scope": "openid profile billing-read"
}
```

Các thời hạn chỉ là ví dụ. Không mặc định access token luôn sống 5 phút hoặc refresh token luôn sống 30 phút.

Phân biệt:

- `expires_in` là thông tin thời gian sống tương đối theo response, không phải timestamp tuyệt đối.
- `exp` trong JWT là giá trị thời gian theo quy ước token tương ứng.
- `refresh_expires_in` khi deployment trả về cần được xử lý theo hợp đồng của server.
- Việc thiếu một field có thể phản ánh luồng/cấu hình không phát hành loại token đó.

Không phân tích refresh token để tự dựng logic phiên dựa trên cấu trúc nội bộ. Dù một phiên bản có thể dùng định dạng có thể giải mã, client nên dựa vào hợp đồng giao thức và response đã được hỗ trợ.

## 8. Refresh token rotation và sử dụng lại

Keycloak có những lựa chọn liên quan thu hồi/sử dụng lại refresh token, trong đó có cấu hình rotation và mức cho phép tái sử dụng tùy phiên bản. Không mặc định mọi refresh token đều dùng một lần hoặc mọi bản cũ đều tiếp tục hợp lệ.

Nếu refresh response trả refresh token mới, consumer cần cập nhật trạng thái theo hợp đồng. Một lỗi thường gặp là dùng token mới nhưng tiếp tục lưu bản cũ hoặc để một response đến chậm ghi đè bản mới hơn.

### Nhiều tab và nhiều replica

Hai nơi cùng giữ một refresh token có thể cùng làm mới. Nếu rotation/reuse policy không cho phép cách sử dụng đó, một request có thể thất bại và gây đăng xuất không mong muốn.

Cần thiết kế điều phối:

```text
chỉ một thao tác refresh cho cùng trạng thái token
các request liên quan chờ hoặc dùng access token còn phù hợp
cập nhật token mới một cách nhất quán
không để response cũ ghi đè trạng thái mới
```

Cách thực hiện phụ thuộc kiến trúc SPA, backend hoặc nhiều replica. Một khóa chỉ trong bộ nhớ process không luôn bảo vệ được trạng thái chia sẻ trên nhiều instance.

### Khi response bị mất

Server có thể đã tạo refresh token mới nhưng consumer không nhận được response. Nếu bản cũ không còn được chấp nhận, retry mù quáng có thể tiếp tục lỗi.

Phải phân loại lỗi mạng, trạng thái không xác định và lỗi grant. Khi không khôi phục được bằng chứng hợp lệ, ứng dụng cần luồng đăng nhập lại phù hợp; không bỏ kiểm tra hoặc dùng refresh token quá hạn.

## 9. Token và phiên là các lớp khác nhau

Một hệ thống Keycloak thường có nhiều trạng thái liên quan:

| Lớp | Mục đích |
|---|---|
| Phiên SSO tại Keycloak | Ghi nhận trạng thái đăng nhập và vòng đời SSO |
| Trạng thái/phiên client tại Keycloak | Liên kết hoạt động của client theo mô hình triển khai |
| Phiên ứng dụng | Cookie/session mà ứng dụng quản lý |
| Access token | Bằng chứng truy cập đã phát hành |
| Refresh token | Bằng chứng để tiếp tục grant theo điều kiện |
| Phiên IdP bên ngoài khi có brokering | Trạng thái đăng nhập ở nhà cung cấp upstream |

Hết hạn một access token không nhất thiết có nghĩa người dùng phải nhập lại mật khẩu ngay. Client có thể refresh nếu còn được phép hoặc bắt đầu luồng đăng nhập mới sử dụng phiên SSO còn hợp lệ.

Ngược lại, access token còn hạn không chứng minh refresh sẽ thành công. Phiên, grant, credential client hoặc policy có thể đã không còn cho phép.

ID token hết hạn không tự quyết định mọi phiên ứng dụng phải kết thúc đúng lúc đó; ứng dụng có chính sách phiên riêng. Nhưng không được dùng một ID token hết hạn như bằng chứng mới mà bỏ yêu cầu xác minh.

### Idle và maximum lifespan

Cấu hình phiên có thể có giới hạn idle, giới hạn tối đa và phạm vi client tương ứng. Việc làm mới có thể ảnh hưởng một số trạng thái hoạt động nhưng không nên được hiểu là kéo dài vô hạn mọi giới hạn tối đa.

Cần quan sát cấu hình thực tế, không lấy một trường thời hạn refresh làm toàn bộ mô hình phiên.

## 10. Offline access không phải access token vô hạn

Khi hệ thống cho phép offline access theo cấu hình và quyền tương ứng, vòng đời grant/phiên có thể khác với refresh thông thường.

Điểm cần giữ rõ:

- Không phải access token trở thành vĩnh viễn.
- Credential có khả năng xin token về sau vẫn cần bảo vệ và thu hồi.
- Cần kiểm tra scope, quyền được cấp và các giới hạn offline tương ứng.
- Logout thông thường và thu hồi offline access không được mặc định là cùng một tác động.

Không yêu cầu offline access cho mọi ứng dụng chỉ để giảm số lần người dùng đăng nhập. Nó là một quyết định về thời gian duy trì quyền, cần có mục đích và trách nhiệm vận hành.

## 11. Độ mới của role và thuộc tính

Token đã phát hành là một bản chụp dữ liệu theo ngữ cảnh phát hành. Sửa role, group hoặc thuộc tính không làm payload JWT cũ tự đổi.

Ví dụ:

```text
10:00: phát hành access token A1 có invoice.approve
10:02: quản trị viên thu hồi nguồn cấp role approve
sau đó: token A1 vẫn chứa claim cũ trong nội dung của nó
```

Việc API còn chấp nhận A1 đến khi nào phụ thuộc thời hạn và cơ chế thu hồi/xác minh thực tế.

Token mới có thể phản ánh trạng thái quyền hiện tại theo cách phát hành và cấu hình, nhưng phải kiểm chứng. Không dùng một lần refresh thành công làm bằng chứng mọi cache/phân quyền trong toàn bộ hệ thống đã đồng bộ.

Nếu điều kiện nghiệp vụ thay đổi nhanh, như hóa đơn đã bị hủy hoặc người dùng không còn sở hữu tài nguyên, API có thể cần kiểm tra trạng thái tài nguyên hiện tại thay vì dựa hoàn toàn vào claim trong token.

## 12. Logout, đổi credential và thu hồi là những việc khác nhau

| Hành động | Tác động cần đánh giá riêng |
|---|---|
| Xóa token tại frontend | Bản sao ở nơi khác có còn dùng được không? |
| Kết thúc phiên ứng dụng | Phiên Keycloak/IdP và token khác có còn tồn tại không? |
| Logout tại Keycloak | Các client, phiên ứng dụng và access token cũ phản ứng thế nào? |
| Thu hồi refresh token/grant | Access token đã phát hành còn hiệu lực ra sao? |
| Đổi client secret | Client xin/refresh token bằng bản cũ bị ảnh hưởng; token cũ không tự đổi |
| Bỏ role hoặc vô hiệu hóa tài khoản/client | Những lần cấp mới và bằng chứng đang lưu hành chịu tác động nào? |

API xác minh JWT cục bộ có thể tiếp tục chấp nhận token cũ còn hạn nếu không có cơ chế thu hồi bổ sung phù hợp. Introspection hoặc kiểm tra trạng thái có thể là một phần thiết kế, nhưng cần kiểm chứng hiệu lực và cache cho loại thu hồi cụ thể.

Không tuyên bố “logout vô hiệu hóa mọi token ngay lập tức” nếu chưa có bằng chứng toàn bộ chuỗi thực thi đáp ứng điều đó.

## 13. Lưu trữ và phân phối theo kiến trúc

### Backend/BFF

Backend có thể giữ credential và token, còn browser dùng cookie phiên ứng dụng. Cần bảo vệ kho token, quyền truy cập, cookie và CSRF theo thiết kế.

Không đưa refresh token ra browser nếu kiến trúc đã chọn giữ nó tại backend mà không có nhu cầu được phê duyệt.

### SPA

Token có thể nằm trong môi trường JavaScript. Cần đánh giá XSS, nguồn script, độ bền lưu trữ và cơ chế refresh.

LocalStorage và sessionStorage không phải nơi chống mã JavaScript cùng ngữ cảnh. Lưu trong bộ nhớ giảm một số độ bền nhưng không chặn mã độc đang chạy trong trang.

Không đưa client secret vào bundle để bảo vệ refresh token. Public client cần mô hình bảo vệ phù hợp, không một bí mật tĩnh giả định.

### Native và workload máy

Dùng cơ chế lưu trữ credential phù hợp nền tảng và quyền tối thiểu. Workload máy–máy thường có vòng đời xin access token theo danh tính máy; không tự dùng refresh token của một người dùng để chạy tiến trình lâu dài nếu không có mô hình ủy quyền tương ứng.

### Token không phải dữ liệu công khai

JWT được ký không đồng nghĩa được mã hóa. Payload có thể chứa thông tin cá nhân, group và quyền. Chỉ phát hành dữ liệu cần cho từng bên nhận và tránh chuyển token qua URL hoặc nơi không thuộc mục đích sử dụng.

## 14. Xác minh đúng ở từng thành phần

Một cách phân công rõ ràng:

```text
Client OIDC:
  kiểm tra transaction và ID token
  quản lý token/phiên theo kiến trúc
  gửi access token đúng API
  gửi refresh token đúng token endpoint

API:
  xác minh access token dành cho mình
  kiểm tra quyền, tenant và điều kiện tài nguyên

Keycloak:
  kiểm tra grant, client, phiên và policy khi phát hành/làm mới
```

Không để API nhận cả ba loại rồi tự thử xem loại nào giải mã được. Không để client gửi refresh token đến API như một cách chứng minh phiên vẫn còn hoạt động.

Nếu thư viện cung cấp xác minh, cấu hình issuer, audience, thuật toán và nguồn khóa theo hồ sơ. Không coi việc dùng thư viện là đủ khi các kiểm tra quan trọng đã bị tắt.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng kiểm tra |
|---|---|
| API từ chối dù frontend đã đăng nhập | Có gửi đúng access token, audience và quyền không? |
| ID token có claim nhưng API không thấy | Mapper phát hành ở đâu; không đổi sang gửi ID token |
| Refresh thất bại sau rotation secret | Consumer có dùng credential mới và đúng phương thức không? |
| Refresh lỗi ngẫu nhiên ở nhiều tab/replica | Rotation/reuse policy và cập nhật trạng thái đồng thời |
| Role đã bỏ nhưng API vẫn cho phép | Token cũ, nguồn cấp khác hoặc cache/phân quyền API |
| Logout xong token vẫn gọi được API | Cơ chế xác minh/thu hồi và vòng đời token hiện hữu |
| Access token hết hạn nhưng người dùng không nhập lại mật khẩu | Có thể refresh hoặc SSO còn hợp lệ; không tự là lỗi |
| Token mới có `iat` mới | Không suy ra người dùng vừa thực hiện MFA |
| Workload có `sub` nhưng không có ID token | Có thể là danh tính máy; kiểm tra grant thực tế |

Khi ghi log, dùng loại bước, issuer/client, kết quả và tham chiếu tương quan cần thiết. Không ghi access token, ID token, refresh token, authorization code, verifier hoặc credential client nguyên vẹn.

Nếu cần quan sát claim, dùng tài khoản thử nghiệm và dữ liệu đã lọc trong công cụ nội bộ phù hợp. Không gửi token production cho công cụ giải mã công khai.

## 16. Ma trận kiểm chứng ba loại token

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Client nhận ID token đúng giao dịch | Xác minh OIDC thành công trước khi tạo phiên |
| ID token sai issuer/audience/nonce khi phải kiểm tra | Không tạo phiên hợp lệ |
| API nhận access token đúng audience và quyền | Cho phép trong phạm vi tài nguyên |
| API nhận ID token | Không dùng thay bằng chứng truy cập đúng mục đích |
| API nhận refresh token | Không coi là access token |
| Refresh token dùng ở client không đúng | Bị từ chối theo ràng buộc và phương thức |
| Public client chỉ gửi Client ID | Không coi Client ID là một bí mật bảo vệ token |
| Refresh trả credential mới | Consumer cập nhật nhất quán, không bị response cũ ghi đè |
| Rotation/reuse policy được bật | Hành vi dùng lại được hiểu và kiểm chứng |
| Mất response refresh | Có phương án xử lý an toàn, không retry vô hạn |
| Access token đã phát hành trước khi bỏ role | Hiệu lực được đánh giá riêng |
| Phiên/grant không còn cho refresh | Không suy từ access token còn hạn rằng refresh phải thành công |
| Token mới được phát hành | Không coi `iat` là thời điểm người dùng xác thực lại |
| Client credentials | Không giả định có người dùng tương tác hoặc ID token đăng nhập |
| Logout và thu hồi | Tác động từng lớp được chứng minh |
| Log/telemetry | Không phát tán bất kỳ loại token nhạy cảm nào |

Ba loại token hỗ trợ ba nhiệm vụ khác nhau: xác nhận đăng nhập cho client, truy cập API và duy trì khả năng cấp token. Quản lý đúng chúng đòi hỏi biết ai nhận, ai xác minh, bằng chứng có hiệu lực bao lâu và điều gì xảy ra với token đã phát hành khi phiên hoặc quyền thay đổi.