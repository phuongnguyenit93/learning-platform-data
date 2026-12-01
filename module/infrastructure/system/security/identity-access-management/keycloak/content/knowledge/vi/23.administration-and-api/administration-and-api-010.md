# Dynamic client registration và quyền đăng ký

## Mục tiêu và bối cảnh

Khi có nhiều ứng dụng hoặc nhiều instance triển khai, tạo client bằng tay trên Admin Console có thể trở thành một bước vận hành tốn công. Dynamic Client Registration – DCR cho phép phần mềm gửi metadata tới dịch vụ đăng ký và nhận client ID cùng thông tin cấu hình được chấp nhận.

Tự động hóa không có nghĩa mọi người được tạo client tùy ý. Một client có redirect URI, scope, phương thức xác thực và cấu hình ảnh hưởng đến token; quyền đăng ký vì vậy là một quyền cần quản trị.

Sau bài học, người học có thể:

- Phân biệt DCR với đăng ký người dùng và với Admin REST API.
- Chọn credential cho tạo client và quản lý client sau đăng ký.
- Hiểu metadata được đề nghị khác metadata được server chấp nhận.
- Giới hạn URI, scope, mapper, số lượng và vòng đời client.
- Thiết kế một quy trình DCR có audit, xử lý rotation và kiểm chứng quyền.

Các ví dụ sử dụng HTTP/JSON và pseudocode, không phụ thuộc ngôn ngữ hay framework. Bài không thực hiện đăng ký client trên một hệ thống thật.

## 1. DCR đăng ký phần mềm, không tự cấp quyền người dùng

Client là ứng dụng hoặc instance phần mềm tham gia OAuth/OIDC. DCR tạo hoặc quản lý thông tin client để phần mềm đó tương tác với authorization server.

Quy trình cơ bản:

```text
Được phép dùng endpoint đăng ký
→ Gửi metadata client
→ Server kiểm tra quyền và policy
→ Nhận client ID, metadata được chấp nhận và credential nếu phù hợp
→ Dùng client trong luồng OAuth/OIDC đã được cho phép
```

RFC 7591 mô tả đăng ký metadata và trả thông tin client; quyền sử dụng registration endpoint không đồng nghĩa được truy cập mọi protected resource. Xem [OAuth 2.0 Dynamic Client Registration](https://www.rfc-editor.org/rfc/rfc7591.html).

Ba việc cần tách:

| Việc | Kết quả |
|---|---|
| Đăng ký client | Server biết ứng dụng và metadata của nó |
| Cấp quyền đăng ký/quản lý client | Một principal hoặc token được phép thực hiện thao tác quản trị tương ứng |
| Cấp quyền truy cập cho client/người dùng | Scope, role, consent, audience và policy quyết định quyền dùng tài nguyên |

Client mới được tạo không tự trở thành thành viên organization, quản trị viên realm hoặc chủ sở hữu dữ liệu tenant. Nếu hệ thống cần liên kết client với tenant, phải có quy trình và mapping được quản trị riêng.

## 2. Chọn đúng endpoint và định dạng metadata

Endpoint OIDC DCR của Keycloak có dạng:

```text
https://id.example.test/realms/workforce/clients-registrations/openid-connect
```

Có thể lấy thông tin registration endpoint từ discovery của issuer tin cậy. Đối chiếu trong [Using the client registration service](https://www.keycloak.org/securing-apps/client-registration).

Keycloak từng cung cấp nhiều registration provider với định dạng khác nhau. Từ mốc 26.8, các provider `default`, `install` và SAML Entity Descriptor được đánh dấu deprecated trong tài liệu; tích hợp mới nên chọn OIDC DCR chuẩn hoặc Admin REST API đúng nhu cầu.

Không trộn hai kiểu representation:

```text
OIDC metadata: redirect_uris, client_name, token_endpoint_auth_method
Keycloak representation: clientId, redirectUris, publicClient, ...
```

Gửi một body đúng với Admin REST API sang provider OIDC không có nghĩa các field sẽ được diễn giải giống nhau. Hãy đọc schema và khả năng hỗ trợ của đúng endpoint/phiên bản.

Nếu cần quản lý đầy đủ cấu hình đặc thù Keycloak, Admin REST API có thể phù hợp hơn. Nhưng thay đường tạo client cũng làm thay đổi lớp quyền và policy được áp dụng; phải kiểm chứng cả đường quản trị đó.

## 3. Bốn credential thường bị nhầm

| Credential | Mục đích chính | Không nên dùng như |
|---|---|---|
| Initial Access Token – IAT | Cho phép tạo client mới trong hạn dùng và số lượng đã cấu hình | Token sửa mọi client hoặc token gọi API nghiệp vụ |
| Registration Access Token – RAT | Quản lý registration của client cụ thể theo khả năng dịch vụ | Quyền quản trị toàn realm |
| Access token của user/service account có quyền phù hợp | Thực hiện các thao tác registration được cấp | Bằng chứng mọi user cùng realm đều được đăng ký |
| Client secret hoặc credential client | Xác thực client tại token endpoint theo cấu hình | Credential quản lý registration có thể thay thế RAT một cách mặc định |

ID token cũng không phải credential đăng ký hay quản trị client.

### 3.1. Initial Access Token giới hạn quyền khởi tạo

Keycloak hỗ trợ IAT có thời hạn và giới hạn số client được tạo. Giá trị token cần được lưu an toàn khi phát hành; không nên phân phối một IAT dài hạn, quota lớn làm credential dùng chung cho nhiều đối tác.

Ví dụ một quyết định thiết kế có thể cấp IAT cho một yêu cầu đăng ký cụ thể, thời hạn ngắn và quota nhỏ. Các con số phải theo vận hành thực tế, không phải mặc định chung của Keycloak.

Hạn dùng/quota không thay kiểm tra metadata. Một bên có IAT hợp lệ vẫn không nên được đăng ký redirect URI, scope hoặc cấu hình token ngoài phạm vi được cho phép.

### 3.2. Registration Access Token là quyền quản lý một registration

Sau khi đăng ký, dịch vụ có thể trả RAT và URI quản lý client. RAT cho phép đọc/cập nhật/xóa cấu hình client đó theo giao thức và policy được áp dụng.

RFC 7592 mô tả registration management với `registration_client_uri` và `registration_access_token`. Xem [Dynamic Client Registration Management](https://www.rfc-editor.org/rfc/rfc7592.html).

RAT có khả năng thay đổi những cấu hình nhạy cảm, nên phải được bảo vệ như credential quản trị có phạm vi. Đừng lưu nó cạnh file cấu hình công khai chỉ vì client ID là dữ liệu công khai.

### 3.3. Bearer access token cần có quyền registration phù hợp

Dịch vụ đăng ký còn có thể chấp nhận access token của user hoặc service account có quyền tương ứng. Quyền tạo, xem và cập nhật/xóa là những quyền khác nhau.

Nếu chỉ cần tạo client, chọn một principal có quyền tạo phù hợp thay vì cấp toàn quyền realm. Không giả định điều kiện audience/scope của Admin REST API áp dụng giống hệt mọi endpoint Client Registration Service; chúng là các bề mặt cần được kiểm chứng riêng theo phiên bản.

## 4. Quy trình đăng ký có kiểm soát

Một mô hình quản trị có thể là:

```mermaid
sequenceDiagram
    participant Team as Đội hoặc hệ thống triển khai
    participant Owner as Bộ phận quản trị nền tảng
    participant DCR as Keycloak DCR
    participant Store as Kho credential được bảo vệ
    Team->>Owner: Đề nghị ứng dụng, URI và scope cần dùng
    Owner->>Owner: Xác minh chủ sở hữu và phạm vi đăng ký
    Owner-->>Team: IAT giới hạn hoặc cơ chế đăng ký được duyệt
    Team->>DCR: POST metadata + credential đăng ký
    DCR->>DCR: Kiểm tra token, quota và policy metadata
    DCR-->>Team: Client metadata được chấp nhận + thông tin quản lý
    Team->>Store: Lưu credential và liên kết ownership
    Team->>Team: Kiểm chứng login, callback, scope và vận hành
```

Sơ đồ là quy trình mẫu, không yêu cầu mọi deployment phải có cùng một portal phê duyệt. Điểm cần giữ là biết ai được đăng ký phần mềm nào và chịu trách nhiệm vòng đời của client đó.

Trước khi đăng ký, xác định:

- Realm/issuer đích được phép.
- Chủ sở hữu ứng dụng và môi trường triển khai.
- Client công khai hay confidential, dựa trên khả năng giữ credential.
- Redirect/logout URI, grant và scope cần thiết.
- Chính sách cấp/giữ RAT và client credential.
- Cách xử lý khi đăng ký xong nhưng triển khai thất bại.
- Mốc rà soát hoặc cleanup client không còn dùng.

Không đưa IAT có quyền tạo nhiều client hoặc RAT quản trị vào bundle frontend để mọi instance tự sử dụng. Nếu có đăng ký từ user-agent, phải thiết kế rõ quyền và giới hạn dữ liệu mà user-agent được nhận.

## 5. Ví dụ OIDC registration request và response

Giả định một server-side web app đã được duyệt, với IAT hợp lệ:

```http
POST /realms/workforce/clients-registrations/openid-connect HTTP/1.1
Host: id.example.test
Authorization: Bearer <initial-access-token>
Content-Type: application/json
Accept: application/json

{
  "client_name": "Partner Billing Portal",
  "redirect_uris": [
    "https://billing.partner.example.test/oidc/callback"
  ],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic",
  "scope": "openid profile"
}
```

Các URL và metadata là ví dụ; server chỉ chấp nhận giá trị đáp ứng khả năng và policy của realm. Không thêm grant hoặc scope chỉ vì field cho phép gửi một mảng/chuỗi.

Response minh họa:

```json
{
  "client_id": "generated-client-id",
  "client_name": "Partner Billing Portal",
  "client_secret": "<secret-neu-duoc-cap>",
  "registration_client_uri": "https://id.example.test/realms/workforce/clients-registrations/openid-connect/generated-client-id",
  "registration_access_token": "<registration-access-token>",
  "redirect_uris": [
    "https://billing.partner.example.test/oidc/callback"
  ],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic"
}
```

Không phải mọi loại client đều được cấp client secret; public client không thể bảo mật một secret được phân phối cho người dùng. Hãy đối chiếu metadata server trả về và client type thật, không chỉ giữ nguyên body đã gửi.

Ví dụ không chỉ định một field OIDC chuẩn tên `require_pkce`. Nếu cần bắt buộc PKCE hoặc chính sách bảo mật khác, phải dùng cơ chế được Keycloak/phiên bản hỗ trợ, chẳng hạn Client Policies phù hợp, rồi kiểm chứng luồng thực tế.

Registration thành công mới chứng minh cấu hình đã được tạo. Cần kiểm tra thêm callback đúng, token endpoint authentication, scope/audience và logout theo yêu cầu ứng dụng.

## 6. Quyền đăng ký không được cho phép metadata tùy ý

Metadata có thể làm thay đổi đường đi credential và dữ liệu:

| Metadata/khả năng | Rủi ro cần giới hạn |
|---|---|
| Redirect URI | Code hoặc kết quả đăng nhập bị đưa tới đích ngoài quyền |
| Post-logout/logout endpoint | Điều hướng sai hoặc gọi ra đích không được quản trị |
| JWKS URI, request URI hoặc URL liên quan | Server có thể truy cập địa chỉ mạng ngoài dự kiến |
| Grant types và authentication method | Ứng dụng được bật luồng không phù hợp |
| Client scope | Kéo theo quyền, mapper hoặc dữ liệu ngoài nhu cầu |
| Protocol mapper đặc thù | Khả năng định hình claim/token nhạy cảm |
| Web origin | Cho script ở origin khác tham gia luồng browser |
| Client logo/name | Nhận diện ứng dụng gây hiểu nhầm hoặc nguồn nội dung không tin cậy |

Các nguyên tắc thiết kế:

- Xác minh quyền sử dụng domain/URI theo quy trình tổ chức, không chỉ kiểm tra chuỗi có dạng URL.
- Dùng danh sách origin/host/pattern phù hợp và kiểm tra ranh giới host chính xác.
- Không coi wildcard rộng là cách giải quyết thay đổi môi trường triển khai.
- Giới hạn các URL có thể được server truy cập, kèm kiểm soát outbound theo kiến trúc.
- Chỉ cho phép scope và mapper thực sự cần thiết; kiểm tra cấu hình nằm bên trong client scope đó.
- Tách cấu hình cho development, staging và production.

Một scope có tên vô hại vẫn có thể chứa role scope mapping hoặc mapper rộng. Việc cho phép gắn scope là quyết định cấp một gói cấu hình, không chỉ chấp nhận một nhãn.

Cũng không coi consent của người dùng là thay thế việc quản trị metadata. Người dùng chấp nhận consent không tự chứng minh redirect URI hay URL do server truy cập là an toàn.

## 7. Client Registration Policies và Client Policies cần được phân biệt

Keycloak có các policy registration như kiểm soát trusted hosts, consent, mapper, client scope, full scope, số lượng client hoặc trạng thái disabled sau tạo. Các tên và mặc định phải đối chiếu bản triển khai.

Một cấu hình chính sách cần trả lời:

```text
Authenticated registration được phép làm gì?
Anonymous registration được phép làm gì?
Tạo mới và cập nhật có cùng giới hạn URI/scope không?
Policy áp dụng qua endpoint nào?
Client mới có được kích hoạt ngay hay cần phê duyệt?
```

Theo tài liệu hiện hành, Trusted Hosts mặc định không có danh sách host được cho phép nên anonymous registration bị hạn chế theo policy đó. Không nên xem mặc định là thay cho kiểm chứng endpoint từ nguồn ngoài dự kiến.

Một điểm quan trọng: Client Registration Policies áp dụng cho Client Registration Service, không tự chạy trên mọi request Admin REST API. Nếu cùng hệ thống cho tạo/cập nhật client qua cả hai đường, phải đảm bảo yêu cầu bảo mật được thực thi trên từng đường.

Client Policies là cơ chế khác, có thể phục vụ các yêu cầu rộng hơn theo điều kiện/executor và phiên bản. Không chỉ dựa vào tên gọi gần giống để suy rằng hai tập policy có cùng phạm vi.

Các mô tả và giới hạn của registration policy nằm trong [tài liệu nguồn Client Registration của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/guides/securing-apps/client-registration.adoc). Đặc biệt, khả năng thêm mapper có thể bị giới hạn đồng thời ở policy đăng ký và cấu hình realm; không giải quyết bằng cách cho phép tất cả mapper.

## 8. Anonymous registration không đồng nghĩa anonymous management

Chuẩn và Keycloak có thể hỗ trợ đăng ký không kèm token nếu chính sách cho phép. Đây là lựa chọn kiến trúc cần chủ đích, quota và metadata controls phù hợp.

Ngay cả khi tạo mới được phép ẩn danh, thao tác đọc/cập nhật/xóa client đã tạo vẫn cần credential quản lý theo giao thức. RAT của client là một credential có phạm vi, không phải bằng chứng có thể bỏ các policy còn lại.

Theo mô hình Keycloak, registration có nguồn gốc anonymous có thể tiếp tục chịu anonymous policies khi quản lý bằng RAT. Vì vậy, tạo thành công rồi cập nhật từ host khác hoặc cố tắt consent có thể vẫn bị từ chối theo cấu hình.

CORS cũng cần được cấu hình nếu registration đi từ browser. Origin được phép không thay thế quyền đăng ký; client ngoài browser không bị cơ chế CORS giới hạn giống JavaScript. Đừng mở mọi web origin để sửa một lỗi token hoặc policy metadata.

Với nhiều đối tác/tenant, cần quota và khả năng truy vết theo chủ sở hữu. Một giới hạn tổng client trong realm không tự trả lời đối tác nào được tạo bao nhiêu client.

## 9. Quản lý registration và rotation token

Khi có `registration_client_uri`, dùng nó trong phạm vi issuer/endpoint tin cậy đã cấu hình:

```http
GET /realms/workforce/clients-registrations/openid-connect/generated-client-id HTTP/1.1
Host: id.example.test
Authorization: Bearer <registration-access-token>
Accept: application/json
```

Đối với update/delete, dùng operation và body mà provider hỗ trợ, không chuyển nguyên JSON Keycloak representation từ Admin API sang OIDC endpoint.

Một số deployment bật RAT rotation. Khi operation trả RAT mới, công cụ phải lưu credential mới nhất cùng trạng thái registration theo cách nhất quán. Hành vi rotation có thể khác theo provider, operation và policy; không suy rằng mọi GET của mọi provider đều tiêu thụ token giống một lần update.

Mẫu xử lý:

```text
Khóa hoặc điều phối thao tác quản lý trên một client.
Đọc registration URI và RAT hiện hành từ kho credential.
Gửi operation đã được duyệt.
Kiểm tra status cùng metadata server trả về.
Nếu có RAT mới: lưu cùng phiên bản trạng thái mới một cách nguyên tử.
Nếu kết quả chưa rõ: đối chiếu trạng thái trước khi retry.
```

Đây là quy trình khái niệm, không phải API thư viện. Hai worker cùng dùng RAT cũ có thể tạo lỗi hoặc mất khả năng quản lý sau rotation nếu ghi đè credential của nhau.

RAT bị mất hoặc bị lộ cần quy trình phục hồi/thu hồi bằng quản trị được phép, theo khả năng phiên bản. Đừng phát hành lại IAT rồi tạo thêm một client chỉ để tránh xử lý registration cũ.

## 10. Retry, ownership và cleanup cần đi cùng đăng ký

Một POST bị timeout có thể đã tạo client ở server. Retry mù có thể tạo nhiều client, tiêu hao quota và để lại credential không được quản lý.

Nên lưu hồ sơ yêu cầu đăng ký với các trường khái niệm:

```yaml
requestId: partner-billing-staging-0042
ownerReference: platform-team-billing
issuer: https://id.example.test/realms/workforce
environment: staging
approvedRedirects:
  - https://billing.partner.example.test/oidc/callback
registrationStatus: planned
clientReference: CHUA_DUOC_CAP
credentialReference: CHUA_DUOC_LUU
reviewAt: THEO_CHINH_SACH_TO_CHUC
```

Đây là schema ứng dụng minh họa, không phải file cấu hình Keycloak. Các giá trị token/secret phải nằm trong kho được bảo vệ, không nằm trong hồ sơ công khai này.

Sau lỗi không rõ kết quả, dùng thông tin ownership và kênh quản trị phù hợp để đối chiếu. Không nhận một client bất kỳ có tên giống nhau làm kết quả của request đã mất response.

Khi ứng dụng ngừng hoạt động, xác định quy trình vô hiệu/xóa client, thu hồi credential, xử lý RAT và kiểm tra các tác động tới phiên/token theo chính sách. Xóa client cũng cần đúng phạm vi; không dùng một script cleanup lấy tên gần giống rồi xóa hàng loạt.

## 11. Audit và kiểm chứng quyền đăng ký

Audit nên biết ai hoặc cơ chế nào được cấp IAT, request đăng ký thuộc chủ sở hữu nào, client được tạo có ID nào, metadata nào thay đổi, operation nào bị từ chối và credential nào đã được xoay/thu hồi bằng tham chiếu an toàn.

Không ghi toàn bộ IAT, RAT, client secret hoặc Authorization header. Bản thân client metadata cũng có thể chứa URL nội bộ và thông tin nhạy cảm cần giới hạn chia sẻ.

Bộ kiểm chứng đề xuất:

| Ca | Kết quả mong đợi |
|---|---|
| IAT hợp lệ, metadata đúng policy | Tạo được client đúng phạm vi |
| IAT hết hạn hoặc hết quota | Không tạo thêm client |
| IAT dùng sửa client hiện có | Không coi quyền tạo là quyền sửa |
| RAT client A dùng quản lý client B | Bị từ chối |
| Update trả RAT mới | Công cụ lưu đúng, xử lý token cũ theo policy |
| Hai worker dùng cùng RAT | Không làm mất trạng thái quản lý hoặc ghi đè token mới |
| Redirect/JWKS URI ngoài phạm vi được duyệt | Bị chặn theo policy được thiết kế |
| Yêu cầu scope/mapper ngoài danh sách | Không nhận thêm quyền/cấu hình ngoài mục tiêu |
| Anonymous request từ nguồn không được phép | Bị từ chối theo policy |
| Tạo được nhưng update cố mở metadata | Update vẫn chịu kiểm soát tương ứng |
| Đi qua Admin API thay vì DCR | Yêu cầu bảo mật vẫn được kiểm chứng trên đường đó |
| Timeout sau POST | Retry/đối chiếu không để lại client trùng không có chủ sở hữu |

Các ca trên là tiêu chí triển khai, chưa phải kết quả chạy thử trong bài học.

DCR có giá trị khi việc tạo client được tự động hóa cùng với quyền, metadata và vòng đời có chủ sở hữu rõ ràng. IAT giới hạn bước khởi tạo, RAT giới hạn quản lý registration cụ thể, còn policy quyết định cấu hình nào được chấp nhận. Những lớp đó phải phối hợp để việc đăng ký thuận tiện không trở thành đường mở rộng đặc quyền ngoài kiểm soát.