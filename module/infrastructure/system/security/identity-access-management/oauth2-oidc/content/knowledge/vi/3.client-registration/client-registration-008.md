# Tách client giữa môi trường và loại ứng dụng

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, client registration xác định một ứng dụng được phép tương tác với authorization server hoặc OpenID Provider (OP) theo những điều kiện nào. Đăng ký client cần phản ánh đúng môi trường triển khai và loại ứng dụng, bởi mỗi môi trường và mỗi nền tảng có ranh giới tin cậy, cách lưu thông tin xác thực, redirect URI và luồng OAuth/OIDC khác nhau.

OAuth 2.0 là framework ủy quyền; OpenID Connect (OIDC) bổ sung xác thực danh tính. Vì vậy, cấu hình client ảnh hưởng trực tiếp đến cách ứng dụng yêu cầu quyền, nhận token, xác minh kết quả đăng nhập và bảo vệ phiên. Nội dung này áp dụng cho ứng dụng web, SPA, mobile và dịch vụ máy chủ nói chung, độc lập với ngôn ngữ lập trình hay framework; không đi vào kiến thức riêng Java hoặc Spring Security.

## 1. Client registration là gì?

**Client registration** là bản ghi cấu hình một OAuth client tại authorization server. Bản ghi này cho server biết client là ứng dụng nào, được phép sử dụng những luồng nào, được chuyển hướng về đâu, có phải xác thực tại token endpoint hay không và có thể yêu cầu những phạm vi quyền nào.

Các thông tin thường gặp gồm:

| Thuộc tính | Ý nghĩa |
|---|---|
| **client_id** | Định danh client do authorization server cấp; thường không phải bí mật |
| **client_secret** hoặc khóa riêng | Thông tin xác thực client confidential, nếu phương thức xác thực yêu cầu |
| Redirect URI | Địa chỉ nhận phản hồi sau khi người dùng hoàn tất authorization request |
| Grant types | Những loại grant client được phép sử dụng |
| Response types | Kiểu phản hồi được hỗ trợ tại authorization endpoint |
| Scope | Phạm vi quyền client được phép yêu cầu |
| Token endpoint authentication method | Cách client xác thực khi gọi token endpoint |
| JWKS URI hoặc khóa công khai | Thông tin khóa công khai dùng trong một số phương thức xác thực client |
| Logout URI | Địa chỉ được phép nhận chuyển hướng hoặc thông điệp đăng xuất nếu nhà cung cấp hỗ trợ |

Tùy authorization server, giao diện quản trị và tên trường có thể khác nhau. Các thuộc tính được đăng ký cũng không nhất thiết là những quyền sẽ được cấp trong mọi giao dịch. Server vẫn phải áp dụng chính sách, consent và điều kiện của từng authorization request.

Client là ứng dụng hoặc thành phần phần mềm tham gia giao thức. Client không đồng nghĩa với người dùng, tài khoản người dùng, thiết bị hay API đích. Một người dùng có thể đăng nhập vào nhiều client; một client có thể gọi nhiều API nếu được cấp quyền phù hợp. API được bảo vệ thường được mô hình hóa và cấu hình như resource server riêng.

## 2. Vì sao phải tách client giữa các môi trường?

Một hệ thống thường có môi trường phát triển (development), kiểm thử tích hợp (staging hoặc test) và production. Những môi trường này khác nhau về dữ liệu, người dùng, tên miền, API, khóa, quy trình triển khai và mức độ ảnh hưởng nếu bị xâm nhập.

Nếu dùng chung một client registration cho tất cả môi trường, bản ghi có thể phải chứa redirect URI của cả localhost, staging và production; cùng một credential cũng có thể được sử dụng từ nhiều nơi. Khi một môi trường ít được bảo vệ hơn bị xâm nhập, kẻ tấn công có thể lợi dụng cấu hình hoặc credential dùng chung để tác động đến luồng xác thực production. Việc điều tra log và thu hồi quyền cũng khó xác định phạm vi hơn.

Thông thường, nên tạo client registration riêng cho từng môi trường:

| Môi trường | Client ID minh họa | Redirect URI minh họa | Dữ liệu và quyền |
|---|---|---|---|
| Development | calendar-web-dev | https://dev.example.test/auth/callback | Tài khoản và dữ liệu thử nghiệm |
| Staging | calendar-web-staging | https://staging.example.test/auth/callback | Dữ liệu kiểm thử đã kiểm soát |
| Production | calendar-web-prod | https://app.example.com/auth/callback | Tài khoản và dữ liệu thật |

Tên và URI trong bảng chỉ minh họa cách tổ chức. Hệ thống thực tế phải dùng tên miền, issuer và định danh riêng đã được quản trị.

Tách client theo môi trường mang lại các lợi ích sau:

- **Giới hạn phạm vi sự cố:** credential của dev bị lộ không nên cho phép gọi token endpoint với tư cách client production.
- **Giảm nhầm lẫn redirect:** ứng dụng staging không cần redirect về tên miền production và ngược lại.
- **Tách consent và scope:** môi trường thử nghiệm có thể dùng scope hoặc API giả lập mà không ảnh hưởng người dùng thật.
- **Thu hồi độc lập:** có thể vô hiệu hóa client staging mà không làm gián đoạn đăng nhập production.
- **Dễ kiểm toán:** log và báo cáo có thể xác định client, môi trường, chủ sở hữu và mục đích sử dụng.

Client ID riêng là một phần của việc phân tách. Muốn có ranh giới thực sự, cần cân nhắc tách cả issuer hoặc tenant, API, dữ liệu, khóa ký, secret store và quyền quản trị. Nếu dev và production dùng cùng một authorization server, vẫn phải có client ID, redirect URI, credential và policy riêng; không nên coi việc đặt hậu tố dev trong tên là biện pháp cô lập đầy đủ.

Sơ đồ dưới đây minh họa nguyên tắc tách registration và đích tài nguyên theo môi trường:

~~~mermaid
flowchart TD
    DEV[Ứng dụng Development] --> CD[Client Registration Dev]
    STG[Ứng dụng Staging] --> CS[Client Registration Staging]
    PROD[Ứng dụng Production] --> CP[Client Registration Production]
    CD --> ASD[Authorization Server Dev]
    CS --> ASS[Authorization Server Staging]
    CP --> ASP[Authorization Server Production]
    ASD --> APID[API và dữ liệu Dev]
    ASS --> APIS[API và dữ liệu Staging]
    ASP --> APIP[API và dữ liệu Production]
~~~

Trong CI/CD, cấu hình client phải được chọn theo môi trường triển khai. Không nên để bản build production vô tình nhận client ID, redirect URI hoặc endpoint của dev. Secret production chỉ được cấp cho workload production có thẩm quyền; pipeline staging không nên có quyền đọc secret production.

## 3. Phân loại client theo khả năng giữ bí mật

Một phân biệt quan trọng trong OAuth 2.0 là **confidential client** và **public client**.

- **Confidential client** có môi trường thực thi mà ứng dụng có thể bảo vệ thông tin xác thực, chẳng hạn backend chạy trên máy chủ do tổ chức quản lý.
- **Public client** chạy trong môi trường mà người dùng hoặc bên thứ ba có thể quan sát, sao chép hoặc kiểm soát mã và dữ liệu, chẳng hạn SPA chạy trong trình duyệt hay ứng dụng mobile được cài trên thiết bị người dùng.

Phân loại này dựa trên khả năng giữ bí mật của môi trường thực thi, không dựa trên việc ứng dụng có giao diện người dùng hay không.

Client ID thường xuất hiện trong authorization request và không được xem là secret. Client secret nhúng trong JavaScript, gói cài đặt mobile hoặc mã phân phối cho người dùng có thể bị trích xuất; vì vậy không thể biến một public client thành confidential client bằng cách thêm secret vào ứng dụng.

| Loại client | Khả năng giữ secret | Cách xác thực client điển hình | Hướng triển khai |
|---|---|---|---|
| Web backend | Có, nếu secret/khóa chỉ nằm ở máy chủ được bảo vệ | client_secret_basic, private_key_jwt hoặc mTLS tùy chính sách | Authorization Code; có thể dùng refresh token |
| SPA chạy trong trình duyệt | Không | none tại token endpoint; dùng PKCE | Authorization Code + PKCE |
| Ứng dụng mobile | Không | none tại token endpoint; dùng PKCE | Authorization Code qua trình duyệt hệ thống |
| Dịch vụ máy chủ gọi API | Có, nếu workload và khóa được quản lý an toàn | private_key_jwt, mTLS hoặc secret riêng theo chính sách | Client Credentials khi không đại diện người dùng |

Phương thức cụ thể phụ thuộc khả năng của authorization server và mức bảo đảm mà tổ chức yêu cầu. Public client vẫn phải được nhận diện bằng client ID và chịu các giới hạn của registration; việc không có client secret không có nghĩa là server bỏ qua kiểm tra redirect URI, PKCE hoặc scope.

## 4. Tách client theo loại ứng dụng

Một tổ chức có thể cung cấp cùng một chức năng trên web, trình duyệt, mobile và API-to-API. Những ứng dụng này có thể chia sẻ thương hiệu hoặc backend nhưng không có cùng mô hình bảo mật. Nên tạo registration riêng khi loại ứng dụng có cách lưu credential, redirect, grant, token hoặc quyền quản trị khác nhau.

### Web application có backend

Web backend có thể giữ client credential ở phía máy chủ. Trình duyệt chuyển hướng người dùng đến authorization server, sau đó backend nhận authorization code và đổi code lấy token tại token endpoint. Token có thể được giữ trong backend; trình duyệt thường chỉ nhận cookie phiên của ứng dụng.

Một registration web có thể cho phép Authorization Code, redirect URI cụ thể và phương thức xác thực client tại token endpoint. Nếu dùng refresh token, backend phải bảo vệ token trong kho lưu trữ an toàn và áp dụng rotation, thu hồi cùng chính sách thời hạn. Secret hoặc khóa riêng không được gửi xuống trình duyệt.

Ví dụ redirect URI:

~~~text
https://app.example.com/oidc/callback
~~~

Nếu web backend có các môi trường dev, staging và production, mỗi môi trường cần registration và credential riêng.

### Single-page application (SPA)

SPA chạy trong trình duyệt là public client. Mã JavaScript và cấu hình client có thể được tải xuống thiết bị người dùng; không thể giữ client secret một cách bí mật. SPA nên dùng Authorization Code + PKCE và registration công khai với phương thức xác thực token endpoint phù hợp cho public client.

Redirect URI phải được đăng ký chính xác. Danh sách origin được phép gọi qua CORS là một cấu hình khác; CORS không thay thế kiểm tra redirect URI và không chứng minh client là đáng tin cậy. Không đưa access token hoặc refresh token vào URL. Cần cân nhắc rủi ro XSS khi lưu token trong bộ nhớ hoặc storage mà JavaScript có thể đọc.

Trong kiến trúc backend-for-frontend (BFF), backend là OAuth confidential client và thực hiện luồng Authorization Code ở phía máy chủ; trình duyệt tương tác với BFF qua phiên cookie. Nếu SPA chỉ gọi BFF và không trực tiếp tham gia giao thức OAuth, SPA không cần một client registration riêng tại authorization server. Không nên dùng cùng một client ID cho BFF và một SPA trực tiếp thực hiện OAuth với các đặc tính public/confidential khác nhau.

### Ứng dụng mobile

Ứng dụng mobile được cài trên thiết bị người dùng là public client. Secret nhúng trong gói ứng dụng có thể bị trích xuất và không thể được xem là credential bí mật. Ứng dụng nên dùng trình duyệt hệ thống cho đăng nhập, Authorization Code + PKCE và redirect URI gắn với ứng dụng bằng cơ chế phù hợp như claimed HTTPS link hoặc private-use URI scheme theo hướng dẫn nền tảng và authorization server.

Có thể tách registration cho iOS và Android khi redirect URI, chính sách phân phối, nhận diện ứng dụng hoặc khả năng quản trị khác nhau. Tối thiểu, mobile cần được tách khỏi web backend và các môi trường khác. Token cần được lưu bằng cơ chế bảo mật của hệ điều hành khi có thể; khi đăng xuất hoặc thu hồi, ứng dụng cần xóa dữ liệu phiên và xử lý token theo chính sách.

### Dịch vụ gọi dịch vụ

Một workload gọi API mà không đại diện cho người dùng thường dùng grant client_credentials. Mỗi workload hoặc nhóm workload có ranh giới tin cậy riêng nên có client registration và credential riêng. Không dùng chung một secret giữa nhiều dịch vụ nếu việc tách credential giúp thu hồi và kiểm toán chính xác hơn.

Dịch vụ confidential có thể xác thực bằng private_key_jwt hoặc mTLS nếu authorization server hỗ trợ. Client chỉ nên được cấp scope và audience cần thiết cho API đích. Nếu dịch vụ gọi API thay mặt người dùng, cần một mô hình ủy quyền chuyển tiếp được thiết kế riêng; client_credentials biểu diễn quyền của ứng dụng, không tự mang danh tính người dùng cuối.

## 5. Chọn grant type, response type và scope theo mục đích

Client registration cần giới hạn những luồng client được phép dùng. Không bật mọi grant type chỉ để tránh phải thay đổi cấu hình sau này. Mỗi grant mở ra một cách cấp token và một bề mặt tấn công khác nhau.

| Trường hợp | Grant thường phù hợp | Ghi chú |
|---|---|---|
| Người dùng đăng nhập vào web backend | authorization_code | Confidential client xác thực tại token endpoint |
| SPA hoặc mobile đăng nhập người dùng | authorization_code | Public client phải dùng PKCE |
| Dịch vụ gọi API bằng danh tính workload | client_credentials | Không đại diện người dùng cuối |
| Làm mới quyền truy cập | refresh_token | Chỉ bật khi cần và có chính sách bảo vệ, rotation, thu hồi |

Với OIDC, yêu cầu đăng nhập cần có scope openid; các scope như profile và email chỉ nên yêu cầu khi chức năng cần các claim tương ứng. Scope API như calendar.read hoặc invoice.write cần phản ánh quyền tối thiểu. Việc registration cho phép một scope không có nghĩa mọi người dùng đều được cấp scope đó; authorization server còn áp dụng consent và policy.

Không nên dùng Resource Owner Password Credentials grant cho ứng dụng mới. Implicit grant cũng không phải lựa chọn phù hợp cho ứng dụng hiện đại; Authorization Code + PKCE là hướng đi phổ biến cho các client tương tác. Các grant cũ chỉ nên tồn tại khi có yêu cầu tương thích đã được đánh giá và kiểm soát.

Cần tách quyền của client khỏi quyền của người dùng. Một client được phép yêu cầu invoice.read vẫn không có nghĩa mọi user đăng nhập qua client đều được đọc mọi hóa đơn. Resource server phải xác minh token và áp dụng quyền nghiệp vụ trên từng tài nguyên.

## 6. Redirect URI và endpoint đăng xuất

Redirect URI là một phần quan trọng của client registration vì authorization code hoặc kết quả xác thực được chuyển về địa chỉ này. Nếu URI quá rộng, kẻ tấn công có thể lợi dụng open redirect, callback giả hoặc ứng dụng khác để lấy phản hồi.

Các nguyên tắc cần áp dụng:

- Đăng ký URI cụ thể cho từng môi trường và từng loại ứng dụng.
- So khớp redirect URI chặt chẽ với giá trị đã đăng ký; tránh wildcard và quy tắc khớp tiền tố tùy tiện.
- Chỉ dùng HTTPS cho web callback trong môi trường thực tế.
- Không lấy redirect URI tùy ý từ tham số do người dùng kiểm soát rồi chuyển tiếp đến authorization server.
- Bảo vệ endpoint callback, kiểm tra state và xử lý authorization code một lần.
- Với mobile, dùng loại redirect URI được khuyến nghị cho nền tảng và ràng buộc với ứng dụng; không dựa vào secret nhúng trong app.

Trong metadata đăng ký OIDC, RP có thể khai báo danh sách post_logout_redirect_uris; khi gửi yêu cầu đăng xuất, tham số post_logout_redirect_uri phải khớp một địa chỉ đã đăng ký. Nhà cung cấp có thể có thêm cấu hình logout riêng, vì vậy cần kiểm tra đúng profile và tài liệu của hệ thống đang dùng. Đăng xuất khỏi ứng dụng, đăng xuất khỏi OP và đăng xuất liên ứng dụng là những hành vi khác nhau; cấu hình redirect chỉ là một phần của quy trình đó.

## 7. Credential và khóa của từng client

Mỗi confidential client cần credential riêng. Dùng chung một client secret giữa web backend, dịch vụ nền và nhiều môi trường làm giảm khả năng giới hạn sự cố. Khi một thành phần bị xâm nhập, tổ chức khó thu hồi riêng credential của nó mà không ảnh hưởng những thành phần còn lại.

Một số lựa chọn xác thực client:

- **Client secret:** dễ triển khai nhưng cần sinh đủ ngẫu nhiên, lưu ở secret manager, giới hạn quyền đọc và xoay vòng định kỳ hoặc khi có dấu hiệu lộ.
- **Private key JWT:** client ký assertion bằng khóa riêng; authorization server xác minh bằng khóa công khai đã đăng ký. Khóa riêng phải được bảo vệ và có kế hoạch rotation.
- **Mutual TLS (mTLS):** client chứng minh quyền sở hữu chứng thư trong kết nối TLS; cần quản lý cấp phát, gia hạn, thu hồi và ánh xạ chứng thư với client.
- **None:** dùng cho public client; không có client secret tại token endpoint. Public client vẫn cần PKCE và các kiểm tra khác theo luồng.

Không ghi secret, private key, authorization code, access token hoặc refresh token vào log, mã nguồn, kho cấu hình công khai hay hệ thống theo dõi lỗi. Cần có quy trình cấp mới, rotation, thu hồi và điều tra khi credential bị lộ. Secret của dev không được dùng ở production; credential production không nên có mặt trong máy phát triển cá nhân.

## 8. Ví dụ cấu hình registration

Ví dụ dưới đây minh họa metadata cho hai client có mục đích khác nhau. Đây là cấu hình giả lập để giải thích các trường; authorization server thực tế có thể yêu cầu tên trường hoặc phương thức xác thực khác.

Web backend confidential client:

~~~json
{
  "client_id": "calendar-web-prod",
  "redirect_uris": [
    "https://app.example.com/oidc/callback"
  ],
  "grant_types": [
    "authorization_code",
    "refresh_token"
  ],
  "response_types": [
    "code"
  ],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "openid profile calendar.read"
}
~~~

SPA public client:

~~~json
{
  "client_id": "calendar-spa-prod",
  "redirect_uris": [
    "https://calendar.example.com/auth/callback"
  ],
  "grant_types": [
    "authorization_code"
  ],
  "response_types": [
    "code"
  ],
  "token_endpoint_auth_method": "none",
  "scope": "openid profile calendar.read"
}
~~~

Ở cả hai trường hợp, authorization request cần dùng response_type=code; SPA phải gửi PKCE challenge và gửi verifier khi đổi code. Với web backend, việc xác thực client bằng private key JWT chỉ đúng khi authorization server đã đăng ký khóa công khai và hỗ trợ phương thức này. Không sao chép nguyên cấu hình minh họa vào production mà chưa đối chiếu khả năng và policy của nhà cung cấp.

Nếu cùng chức năng có staging và dev, tạo registration tương ứng với client ID, redirect URI, credential, issuer và API của từng môi trường. Không đưa redirect URI production vào registration dev chỉ để tiện thử nghiệm.

## 9. Quản trị vòng đời client registration

Client registration cần có chủ sở hữu và vòng đời rõ ràng. Khi số lượng ứng dụng tăng, registration cũ có thể còn tồn tại dù ứng dụng đã ngừng hoạt động; credential cũ hoặc redirect URI không còn được kiểm soát sẽ trở thành bề mặt tấn công.

Một quy trình quản trị nên bao gồm:

1. **Yêu cầu đăng ký:** xác định chủ sở hữu, mục đích, môi trường, loại ứng dụng, API đích, dữ liệu và mức nhạy cảm.
2. **Phân loại client:** xác định public hay confidential dựa trên nơi chạy và khả năng giữ credential.
3. **Cấu hình tối thiểu:** chỉ đăng ký redirect URI, grant, response type, scope và phương thức xác thực cần thiết.
4. **Phê duyệt:** người có trách nhiệm xem xét quyền, callback, credential, audience và yêu cầu bảo mật.
5. **Cấp credential:** sinh riêng cho từng client và môi trường; lưu trong kho bí mật phù hợp.
6. **Theo dõi:** ghi nhận chủ sở hữu, ngày tạo, mục đích, lần rà soát gần nhất và các thay đổi cấu hình.
7. **Rà soát định kỳ:** kiểm tra scope, redirect URI, grant, credential và nhu cầu thực tế; loại bỏ cấu hình không còn cần.
8. **Ngừng hoạt động:** thu hồi credential và grant, vô hiệu hóa registration, cập nhật các hệ thống phụ thuộc và lưu lại dấu vết kiểm toán cần thiết.

Dynamic Client Registration có thể hỗ trợ tạo registration qua API, nhưng endpoint này phải được bảo vệ bằng chính sách đăng ký, quyền quản trị và kiểm tra metadata. Không mở đăng ký client tùy ý cho bất kỳ bên nào nếu hệ thống chưa có cơ chế kiểm soát phù hợp.

## 10. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng cùng client ID và secret cho dev, staging, production | Sự cố ở môi trường yếu có thể ảnh hưởng môi trường thật; khó thu hồi riêng | Tách registration và credential theo môi trường |
| Nhúng client secret vào SPA hoặc mobile | Secret có thể bị trích xuất và tái sử dụng | Đăng ký public client, dùng Authorization Code + PKCE |
| Dùng chung một registration cho web backend và SPA | Khó áp dụng chính sách xác thực client, redirect và grant đúng từng loại | Tách registration theo mô hình tin cậy |
| Cho phép redirect URI quá rộng | Có thể chuyển authorization response đến đích ngoài ý muốn | So khớp chính xác và rà soát callback |
| Bật mọi grant type | Tăng bề mặt tấn công và làm khó kiểm toán | Chỉ bật grant thực sự cần |
| Cấp scope quá rộng | Token có thể cho phép truy cập vượt nhu cầu | Least privilege, consent rõ ràng và kiểm tra quyền tại API |
| Dùng một secret cho nhiều workload | Không thể thu hồi một workload mà không ảnh hưởng các workload khác | Credential riêng theo client hoặc workload |
| Không có chủ sở hữu và ngày rà soát | Registration cũ có thể bị bỏ quên | Gắn owner, quy trình review và decommission |
| Cho phép đăng ký động không kiểm soát | Kẻ lạ có thể tạo client để lợi dụng hệ thống | Bảo vệ endpoint và giới hạn đối tượng được đăng ký |

## 11. Ví dụ tổng hợp: một sản phẩm lịch trên ba nền tảng

Một sản phẩm lịch cung cấp web backend, SPA và ứng dụng mobile, đồng thời có môi trường staging và production. Thay vì dùng một registration chung, nhóm vận hành xác định client theo từng ranh giới tin cậy:

| Ứng dụng | Môi trường | Loại client | Luồng chính |
|---|---|---|---|
| Web backend | Staging | Confidential | Authorization Code |
| Web backend | Production | Confidential | Authorization Code |
| SPA | Staging | Public | Authorization Code + PKCE |
| SPA | Production | Public | Authorization Code + PKCE |
| Mobile iOS | Production | Public | Authorization Code + PKCE |
| Mobile Android | Production | Public | Authorization Code + PKCE |
| Worker đồng bộ lịch | Production | Confidential | Client Credentials |

Mỗi registration có client ID riêng, redirect URI đúng với ứng dụng và môi trường, scope tối thiểu, cùng phương thức xác thực phù hợp. Worker đồng bộ lịch có credential riêng và chỉ được gọi API cần thiết. SPA và mobile không có client secret. Web backend giữ credential ở máy chủ. Môi trường staging dùng tài khoản và dữ liệu kiểm thử; production dùng issuer, API và dữ liệu thật theo chính sách triển khai.

Khi mobile iOS bị nghi ngờ lộ credential hoặc redirect bị cấu hình sai, đội vận hành có thể thu hồi registration của iOS và xử lý sự cố riêng. Việc đó không buộc phải thu hồi client của web backend hoặc worker. Đây là lợi ích thực tế của việc chia client theo môi trường và loại ứng dụng.

## 12. Checklist trước khi đưa client vào sử dụng

Trước khi bật một client registration, hãy xác nhận:

- [ ] Đã xác định chủ sở hữu, mục đích, loại ứng dụng và môi trường.
- [ ] Client ID riêng, không dùng chung giữa các ranh giới cần cô lập.
- [ ] Đã xác định client là public hay confidential theo môi trường thực thi.
- [ ] Không nhúng secret vào SPA hoặc gói mobile.
- [ ] Redirect URI và logout URI được đăng ký cụ thể, đúng môi trường.
- [ ] Chỉ bật grant type và response type cần thiết.
- [ ] Public client dùng Authorization Code + PKCE; confidential client xác thực tại token endpoint theo phương thức đã đăng ký.
- [ ] Scope và audience phù hợp với API, chức năng và nguyên tắc quyền tối thiểu.
- [ ] Credential và khóa được lưu trữ, rotation và thu hồi theo chính sách.
- [ ] Có log kiểm toán, người phụ trách, thời điểm rà soát và quy trình ngừng client.
- [ ] Cấu hình production không phụ thuộc secret hoặc endpoint của môi trường thử nghiệm.

## 13. Những điểm cần ghi nhớ

- Client registration là cấu hình nhận diện và giới hạn cách một ứng dụng tương tác với authorization server hoặc OP.
- Tách registration theo môi trường giúp giới hạn phạm vi sự cố, redirect, credential, consent và quyền.
- Public client như SPA và mobile không thể giữ client secret; confidential client chỉ phù hợp khi môi trường thực thi có thể bảo vệ credential.
- Web backend, SPA, mobile và service-to-service có mô hình tin cậy và grant khác nhau; nên cấu hình theo đúng loại ứng dụng.
- Client ID là định danh, không phải bí mật. Secret và khóa riêng phải được quản lý riêng cho từng client.
- Redirect URI, grant type, response type, scope và phương thức xác thực client cần được giới hạn theo nhu cầu.
- Việc tạo registration chỉ là một phần của bảo mật; tổ chức vẫn phải quản lý vòng đời, quyền API, phiên, token, kiểm toán và thu hồi.

Khi thiết kế client registration, hãy bắt đầu bằng việc trả lời ba câu hỏi: ứng dụng chạy ở đâu và ai kiểm soát môi trường đó; ứng dụng cần gọi API nào với quyền gì; và nếu credential hoặc cấu hình của ứng dụng bị lộ thì phạm vi ảnh hưởng cần được giới hạn đến đâu. Những câu trả lời này định hướng cách tách client theo môi trường và loại ứng dụng.

