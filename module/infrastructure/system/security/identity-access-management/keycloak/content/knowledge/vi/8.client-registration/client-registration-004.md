# Đăng ký ứng dụng web, SPA, mobile và dịch vụ

Đăng ký client là bước biến một thành phần của hệ thống thành một bên tham gia có cấu hình rõ ràng trong Keycloak: dùng giao thức nào, thực hiện luồng nào, nhận kết quả đăng nhập ở đâu và được mang theo những quyền nào. Một cấu hình phù hợp cho backend web không nên được sao chép nguyên trạng sang SPA, mobile hoặc tác vụ chạy nền.

Bài học thuộc chương **Đăng ký client**, hướng dẫn lựa chọn và kiểm chứng cấu hình cho các kiến trúc ứng dụng thường gặp. Trọng tâm là OIDC và OAuth 2.0 trong Keycloak; phần cuối phân biệt thêm trường hợp web dùng SAML. Các nguyên tắc áp dụng cho nhiều nền tảng và ngôn ngữ, không phụ thuộc framework bảo mật cụ thể.

## 1. Bắt đầu từ nơi thực hiện giao thức

Trước khi mở Admin Console, xác định thành phần nào:

- Khởi tạo yêu cầu đăng nhập.
- Nhận authorization code hoặc assertion.
- Gọi token endpoint.
- Giữ secret hoặc private key nếu có.
- Lưu token và gửi token tới API.

Một sản phẩm có thể cần nhiều đăng ký client:

```text
Nền tảng học trực tuyến
├── learning-web: backend web quản lý phiên
├── learning-spa: SPA trực tiếp thực hiện OIDC
├── learning-mobile: ứng dụng mobile
├── catalog-sync: tác vụ đồng bộ chạy nền
└── course-api: API có role và audience riêng theo thiết kế
```

Không bắt buộc phải có cả backend web lẫn SPA trong cùng sản phẩm. Sơ đồ minh họa các thành phần với ranh giới khác nhau, không phải một danh sách phải tạo đủ.

## 2. Ma trận lựa chọn cấu hình

| Thành phần | Chủ thể thực hiện OAuth/OIDC | Xác thực client | Luồng chính tham khảo |
|---|---|---|---|
| Web có backend giữ token | Backend | Bật với phương thức phù hợp | Authorization Code, kết hợp PKCE theo thiết kế |
| BFF phục vụ frontend | BFF | Bật nếu giữ được thông tin xác thực | Authorization Code và PKCE |
| SPA trực tiếp làm OIDC | Trình duyệt | Tắt đối với public client | Authorization Code với PKCE S256 |
| Mobile trực tiếp làm OIDC | Ứng dụng native | Không dựa vào shared secret nhúng sẵn | Authorization Code với PKCE S256 |
| Dịch vụ không có người dùng | Workload máy chủ | Bật | Client credentials nếu đúng nhu cầu |
| API chỉ nhận và kiểm tra JWT | Resource server | Theo vai trò và kiến trúc đăng ký | Không cần bật đăng nhập tương tác chỉ để xác minh token |

Tên công nghệ giao diện không quyết định hoàn toàn loại client. Một trang dùng JavaScript vẫn có thể sử dụng BFF confidential; một ứng dụng có backend vẫn có thể để SPA trực tiếp là public client. Cần xác định ai thực sự gọi token endpoint.

## 3. Chuẩn bị hồ sơ đăng ký

Một hồ sơ tối thiểu nên có:

| Thông tin | Ví dụ |
|---|---|
| Realm và môi trường | `learning`, production |
| Client ID | `learning-spa-prod` |
| Chủ sở hữu | Đội phụ trách cổng học viên |
| Kiểu ứng dụng | SPA trực tiếp thực hiện OIDC |
| URL ứng dụng | `https://learn.example.com` |
| Callback đăng nhập | `https://learn.example.com/auth/callback` |
| Điểm quay lại sau logout | `https://learn.example.com/signed-out` |
| Web origin cần thiết | `https://learn.example.com` |
| API đích | `course-api` |
| Role hoặc scope cần dùng | Quyền đọc và thao tác học tập theo chính sách |
| Phương thức quản lý thông tin xác thực | Không có shared secret ở SPA; backend/dịch vụ có cơ chế riêng |
| Tiêu chí kiểm tra | Đăng nhập, từ chối callback sai, quyền đúng và logout đúng phạm vi |

Tách client giữa môi trường giúp không phải đưa callback localhost hoặc staging vào đăng ký production. Client ID là định danh có thể công khai; secret hoặc private key là thông tin cần được bảo vệ.

Không tái sử dụng một client cho các ứng dụng có chủ sở hữu, luồng hoặc quyền rất khác nhau chỉ để giảm số mục trong Admin Console.

## 4. Các bước chung trong Keycloak

### Bước 1: Chọn đúng realm và giao thức

Tạo client trong realm đã được quyết định theo kiến trúc danh tính và tenant. Với ứng dụng OIDC, chọn giao thức OpenID Connect. Nếu ứng dụng thực sự là SAML Service Provider, cần cấu hình theo SAML và metadata tương ứng.

Không chọn giao thức chỉ vì một loại giao diện đăng nhập trông quen thuộc. Giao thức phải khớp khả năng của ứng dụng.

### Bước 2: Đặt Client ID và thông tin nhận diện

Chọn ID ổn định, có quy ước và phân biệt được môi trường. Tên hiển thị có thể thân thiện với người dùng, nhưng hệ thống tích hợp phải dùng đúng Client ID.

Keycloak còn có mã nội bộ của client. Khi dùng Admin API, cần phân biệt mã nội bộ này với Client ID; nhiều endpoint quản trị yêu cầu mã nội bộ.

### Bước 3: Bật đúng khả năng

Chỉ bật các luồng được kiến trúc sử dụng. Không bật đồng thời standard flow, implicit flow, direct access grants và service account theo thói quen.

Đối với các kiến trúc tương tác được mô tả trong bài, ưu tiên code flow với PKCE thay vì chuyển token trực tiếp qua luồng implicit hoặc tự thu thập mật khẩu người dùng tại ứng dụng.

### Bước 4: Khai báo URL và phương thức xác thực

Nhập callback, post-logout redirect và origin theo đúng vai trò của từng trường. Với confidential client, cấu hình phương thức xác thực và cấp phát thông tin xác thực qua kênh vận hành phù hợp.

### Bước 5: Thiết kế scope, role và audience

Xác định role người dùng/service account có thể có và phạm vi role client được nhận. Kiểm tra mapper phát claim cho API và audience của token.

### Bước 6: Kiểm chứng bằng luồng thật

Đăng nhập hoặc cấp token bằng đúng ứng dụng, sau đó gọi API. Kiểm tra cả thao tác được phép và bị từ chối. Phản hồi lưu client thành công chưa chứng minh tích hợp hoạt động đúng.

## 5. Đăng ký ứng dụng web có backend

### 5.1. Mô hình

Trình duyệt được chuyển tới Keycloak để xác thực. Authorization code quay về callback của backend. Backend đổi code, giữ token và quản lý phiên ứng dụng theo thiết kế.

```text
Trình duyệt → Keycloak → callback backend
                             ↓
                       token endpoint
                             ↓
                      phiên ứng dụng
```

Backend có thể là confidential client nếu môi trường vận hành giữ được secret hoặc private key khỏi người dùng cuối.

### 5.2. Cấu hình tham khảo

| Mục | Lựa chọn tham khảo |
|---|---|
| Client authentication | Bật |
| Standard flow | Bật |
| PKCE | Dùng S256 theo thư viện và chính sách triển khai |
| Implicit flow | Tắt nếu không có nhu cầu đã được xác định |
| Direct access grants | Tắt cho kiến trúc đăng nhập qua trình duyệt này |
| Service account | Tắt nếu client không thực hiện công việc bằng danh tính máy |
| Valid redirect URIs | Callback cụ thể của backend |
| Valid post logout redirect URIs | Điểm quay lại được phép, nếu sử dụng |
| Web origins | Chỉ khai báo khi có truy cập chéo nguồn từ trình duyệt thật sự cần thiết |

Ví dụ:

```text
Client ID: learning-web-prod
Callback: https://portal.example.com/oidc/callback
Sau logout: https://portal.example.com/signed-out
```

URL trên phải khớp với cấu hình thư viện của backend, kể cả scheme, hostname, port và đường dẫn. Nếu ứng dụng chạy sau reverse proxy, cần kiểm tra URL công khai mà backend tạo ra thay vì chỉ nhìn địa chỉ nội bộ.

### 5.3. Thông tin xác thực và phiên

Secret hoặc private key phải được giữ tại backend, không được đưa vào HTML hoặc endpoint cấu hình trả cho trình duyệt. Nếu dùng cookie phiên ứng dụng, cấu hình cookie và bảo vệ CSRF phù hợp với thiết kế.

Code flow có xác thực client không làm mất nhu cầu kiểm tra tương quan giao dịch, token và phiên. Dùng thư viện OIDC phù hợp và giữ các bước kiểm tra của thư viện.

## 6. Đăng ký SPA trực tiếp thực hiện OIDC

### 6.1. Mô hình

SPA chạy trong trình duyệt nhận code và trực tiếp đổi code lấy token. Mã frontend không thể giữ một secret dùng chung khỏi người dùng.

Vì vậy, dùng public client và Authorization Code với PKCE S256. Biến môi trường được đóng gói vào bundle frontend vẫn có thể bị đọc; không dùng nó để cất client secret.

### 6.2. Cấu hình tham khảo

| Mục | Lựa chọn tham khảo |
|---|---|
| Client authentication | Tắt |
| Standard flow | Bật |
| PKCE | Yêu cầu hoặc thực thi S256 theo cấu hình được hỗ trợ |
| Implicit flow | Tắt cho kiến trúc này |
| Direct access grants | Tắt |
| Service account | Tắt |
| Valid redirect URIs | Các route callback chính xác mà thư viện sử dụng |
| Web origins | Origin frontend cụ thể cần gọi endpoint từ trình duyệt |

Ví dụ:

```text
Client ID: learning-spa-prod
Ứng dụng: https://learn.example.com
Callback: https://learn.example.com/auth/callback
Origin: https://learn.example.com
Sau logout: https://learn.example.com/signed-out
```

Nếu thư viện dùng thêm một callback chuyên biệt để kiểm tra phiên hoặc xử lý một luồng cụ thể, chỉ đăng ký đường dẫn cần thiết sau khi xác nhận chức năng đó thực sự được dùng.

### 6.3. Redirect URI khác origin

Hai giá trị sau có nhiệm vụ khác nhau:

```text
Redirect URI: https://learn.example.com/auth/callback
Origin:       https://learn.example.com
```

Redirect URI là nơi nhận kết quả điều hướng. Origin gồm scheme, host và port nếu có, không phải đường dẫn callback. CORS không thay thế kiểm tra redirect URI và không xác thực danh tính client ngoài trình duyệt.

### 6.4. Token nằm trong ranh giới trình duyệt

Cần thiết kế quản lý token cùng phòng chống XSS và vòng đời phiên. PKCE giúp ràng buộc code với giao dịch gốc, nhưng không bảo vệ token khỏi mã độc đang chạy trong chính origin của SPA.

Nếu yêu cầu kiến trúc muốn giữ token khỏi JavaScript, cân nhắc BFF thay vì thêm secret vào SPA.

## 7. Đăng ký frontend dùng BFF

Trong mô hình BFF, frontend gọi backend chuyên trách và backend mới là OAuth/OIDC client. BFF nhận callback, xác thực với Keycloak, đổi code và có thể giữ token hoàn toàn tại máy chủ.

Cấu hình client thường tương tự web backend:

```text
Client authentication: bật
Standard flow: bật
PKCE: S256 theo thiết kế
Callback: endpoint của BFF
Secret/private key: chỉ BFF được truy cập
```

Frontend có thể dùng cookie phiên với BFF thay vì tự giữ access token. Điều này chuyển trách nhiệm quản lý token sang backend, đồng thời tạo trách nhiệm quản lý phiên, CSRF và giới hạn những API mà BFF cho phép gọi.

Không xây một endpoint trả secret cho frontend để frontend tự đổi code. Khi đó thông tin xác thực đã vượt khỏi ranh giới confidential và mô hình BFF không còn đạt mục tiêu ban đầu.

## 8. Đăng ký ứng dụng mobile

### 8.1. Chọn public client cho ứng dụng trực tiếp làm OAuth

Bản cài mobile được phân phối tới người dùng, nên không dựa vào một client secret cố định nhúng sẵn. Dùng code flow với PKCE S256 và cơ chế trình duyệt hệ thống phù hợp với nền tảng.

| Mục | Lựa chọn tham khảo |
|---|---|
| Client authentication | Tắt đối với native public client thông thường |
| Standard flow | Bật |
| PKCE | S256 |
| Direct access grants | Tắt cho kiến trúc này |
| Service account | Tắt |
| Redirect URI | Callback native đã được kiểm soát theo nền tảng |
| Web origins | Không sao chép origin của SPA nếu ứng dụng không có nhu cầu CORS tương ứng |

### 8.2. Chọn callback native

Callback có thể dùng cơ chế HTTPS được hệ điều hành liên kết với ứng dụng hoặc URI scheme phù hợp với nền tảng và máy chủ xác thực.

Ví dụ về hình dạng, không phải cấu hình dùng chung cho mọi nền tảng:

```text
HTTPS app link: https://mobile-login.example.com/oauth/callback
Custom scheme: com.example.learning:/oauth2redirect
```

Với HTTPS app link, tổ chức cần kiểm soát domain và thiết lập liên kết ứng dụng theo yêu cầu hệ điều hành. Với custom scheme, cần đánh giá việc ứng dụng khác có thể đăng ký cùng scheme và duy trì bảo vệ PKCE.

Ứng dụng desktop dùng loopback callback là trường hợp riêng. Cách xử lý host và port phải phù hợp với nền tảng, thư viện và phiên bản Keycloak đang dùng; không giải quyết bằng một wildcard cho phép callback tới mọi địa chỉ.

### 8.3. Tách client khi ranh giới vận hành khác nhau

Có thể tách client cho iOS, Android hoặc các bản phát hành có callback và chính sách khác nhau. Quyết định dựa vào khả năng quản trị, điều tra và thu hồi, không chỉ vì tên sản phẩm giống nhau.

Không ghi token hoặc verifier vào log ứng dụng khi hỗ trợ người dùng. Bảo vệ token được lưu trên thiết bị theo khả năng hệ điều hành và có quy trình xử lý khi người dùng mất thiết bị.

## 9. Đăng ký dịch vụ chạy nền hoặc machine-to-machine

### 9.1. Xác nhận có thật sự là danh tính máy

Một worker đồng bộ danh mục không cần giả làm học viên hoặc thu thập mật khẩu quản trị viên. Nếu tác vụ được thực hiện bằng danh tính của chính dịch vụ, có thể dùng client credentials.

Ví dụ:

```text
Client ID: catalog-sync-prod
Nhiệm vụ: cập nhật danh mục khóa học
API đích: course-api
Quyền cần: catalog.sync
```

### 9.2. Cấu hình tham khảo

| Mục | Lựa chọn tham khảo |
|---|---|
| Client authentication | Bật |
| Service account/client credentials | Bật |
| Standard flow | Tắt nếu không có người dùng đăng nhập qua client này |
| Implicit flow | Tắt |
| Direct access grants | Tắt |
| Redirect URI | Không cần callback tương tác cho riêng client credentials |
| Role service account | Chỉ các role máy cần dùng |
| Role scope mapping | Giới hạn tập role có thể phát cho client |
| Audience | API mà dịch vụ thật sự gọi |

Xác thực bằng secret hoặc phương thức dựa trên chữ ký phải khớp cấu hình của client. Thông tin xác thực được cấp cho workload qua cơ chế quản lý bí mật, không đặt trong repository hoặc frontend.

### 9.3. Yêu cầu token minh họa

Ví dụ khi client được cấu hình dùng `client_secret_basic`:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Thư viện cần tạo header đúng phương thức xác thực đã chọn. Đây là hình dạng minh họa; không thay bằng thông tin xác thực thật trong tài liệu hoặc log hỗ trợ.

Token này đại diện cho ngữ cảnh dịch vụ, không chứng minh một người dùng cuối đã phê duyệt hành động. API cần phân biệt các kiểu chủ thể theo hợp đồng của hệ thống.

### 9.4. Kiểm tra cả role service account và scope của client

Có thể xảy ra hai lỗi khác nhau:

- Service account chưa được gán role cần thiết.
- Service account có role nhưng phạm vi client hoặc mapper không phát role vào token.

Bật service account không tự cấp quyền nghiệp vụ hay quyền quản trị realm. Chỉ cấp quyền đủ cho nhiệm vụ của dịch vụ.

## 10. Đăng ký API với vai trò resource server

API có thể cần đăng ký riêng để định nghĩa client role, audience hoặc cấu hình Authorization Services theo kiến trúc. Vai trò này khác với client khởi tạo đăng nhập.

Ví dụ:

```text
learning-spa-prod → yêu cầu đăng nhập và nhận token
course-api       → tài nguyên nhận token
```

Token có thể được phát cho SPA nhưng có audience là `course-api` và mang các role thuộc `course-api`, nếu scope và mapper được cấu hình phù hợp.

Không bật code flow hoặc service account cho API chỉ vì muốn API kiểm tra JWT. API có thể xác minh token bằng khóa công khai đáng tin cậy từ Keycloak theo cấu hình; không cần phân phối client secret của SPA cho API.

Nếu API dùng introspection, Authorization Services hoặc gọi các endpoint cần xác thực client, phải cấu hình cơ chế tương ứng. Không coi mọi API có cùng nhu cầu.

## 11. Cấu hình role, scope và audience sau khi tạo client

Đăng ký client mới chỉ tạo khung giao thức. Cần hoàn thiện hợp đồng quyền:

1. Định nghĩa role ở phạm vi realm hoặc client phù hợp.
2. Gán role cho người dùng, group hoặc service account theo chính sách.
3. Giới hạn phạm vi role client được nhận.
4. Gắn default/optional client scope cần thiết.
5. Kiểm tra mapper phát đúng claim hoặc attribute.
6. Bảo đảm audience phù hợp với API đích.
7. Kiểm tra quyền trên tenant và tài nguyên tại API.

Người dùng có role không buộc mọi client nhận role đó. Client được phép nhận role cũng không tự cấp role cho mọi người dùng.

Nếu dùng `Full Scope Allowed`, cần hiểu mức độ mở rộng phạm vi token. Khi thiết kế yêu cầu allowlist rõ ràng, tắt phạm vi toàn bộ và cấu hình role scope mapping tương ứng. Không bật mọi scope chỉ để một thử nghiệm hết báo `403`.

## 12. Tạo client qua Admin REST API

Có thể đăng ký bằng Admin Console hoặc tự động hóa qua Admin API. Tự động hóa giúp lặp lại cấu hình giữa môi trường, nhưng vẫn phải xác nhận đúng realm và tránh cập nhật nhầm client đang tồn tại.

Ví dụ tạo một SPA public client:

```http
POST /admin/realms/learning/clients HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

{
  "clientId": "learning-spa-prod",
  "name": "Cổng học viên",
  "protocol": "openid-connect",
  "enabled": true,
  "publicClient": true,
  "standardFlowEnabled": true,
  "implicitFlowEnabled": false,
  "directAccessGrantsEnabled": false,
  "serviceAccountsEnabled": false,
  "fullScopeAllowed": false,
  "redirectUris": [
    "https://learn.example.com/auth/callback"
  ],
  "webOrigins": [
    "https://learn.example.com"
  ],
  "attributes": {
    "pkce.code.challenge.method": "S256"
  }
}
```

Đây là ví dụ thuộc mô hình SPA trực tiếp làm OIDC. Nó không thay thế toàn bộ cấu hình realm, client scope, role scope mapping, audience, post-logout redirect và chính sách áp dụng. Với `fullScopeAllowed` tắt, cần bổ sung phạm vi role đúng nhu cầu trước khi kỳ vọng token có role ứng dụng.

Khi tạo thành công, ghi nhận mã nội bộ của client từ phản hồi hoặc truy vấn xác nhận. Nếu Client ID đã tồn tại, công cụ phải đối chiếu chủ sở hữu và trạng thái thay vì tự ghi đè toàn bộ cấu hình.

Không dùng cùng một JSON rồi chỉ đổi Client ID để tạo confidential web, mobile và dịch vụ. Mỗi loại cần thay đổi có chủ đích về xác thực, luồng, callback và quyền.

Nếu tổ chức dùng Dynamic Client Registration, cần thiết kế riêng chính sách ai được đăng ký, loại token đăng ký và khả năng cập nhật. Không coi endpoint đăng ký động là API công khai không cần kiểm soát chỉ vì muốn onboarding nhanh.

## 13. URL công khai, reverse proxy và môi trường

Ứng dụng và Keycloak có thể chạy qua load balancer hoặc reverse proxy. Cần thống nhất:

- Issuer và hostname công khai mà ứng dụng tin cậy.
- Địa chỉ authorization/token endpoint mà thư viện sử dụng theo cấu hình.
- URL callback do ứng dụng tạo ra sau proxy.
- Context path nếu Keycloak hoặc ứng dụng có prefix.
- Scheme HTTPS, port và đường dẫn bên ngoài.

Ví dụ lỗi thường gặp:

```text
Đăng ký callback: https://portal.example.com/oidc/callback
Ứng dụng gửi:     http://internal-web:8080/oidc/callback
```

Thêm địa chỉ nội bộ vào production để che lỗi proxy có thể làm danh sách callback rộng hơn cần thiết. Cần sửa cấu hình tạo URL và topology tin cậy trước.

Mỗi môi trường nên có cấu hình và thông tin xác thực riêng. Không dùng secret production cho local development, và không giữ callback thử nghiệm trong client production nếu không có nhu cầu được xác nhận.

## 14. Kiểm thử theo từng loại ứng dụng

### 14.1. Kiểm tra chung

- Đúng realm, issuer và Client ID.
- Callback hợp lệ được chấp nhận; callback ngoài danh sách bị từ chối.
- Token có audience và quyền đúng nhu cầu.
- Người không có quyền không thực hiện được thao tác được bảo vệ.
- Không có token hoặc thông tin xác thực nhạy cảm trong log.
- Logout và trạng thái phiên được diễn giải đúng phạm vi.

### 14.2. Ma trận kiểm tra riêng

| Loại ứng dụng | Kiểm tra quan trọng |
|---|---|
| Web backend | Secret/key chỉ ở backend; callback công khai đúng; tương quan giao dịch và phiên đúng |
| BFF | Token không bị trả ngoài ý muốn cho frontend; cookie và CSRF được bảo vệ; không proxy tùy ý mọi API |
| SPA | Không có secret trong bundle; PKCE sai bị từ chối; origin và callback chính xác |
| Mobile | Callback vào đúng ứng dụng; verifier theo từng giao dịch; xử lý hủy đăng nhập và mất thiết bị |
| Dịch vụ | Sai thông tin xác thực bị từ chối; service account có quyền tối thiểu; xoay vòng hoạt động |
| API | Token sai audience/issuer bị từ chối; role đúng vẫn không vượt tenant hoặc quyền tài nguyên |

Đăng xuất không tự viết lại JWT đã phát. Nếu tiêu chí sản phẩm yêu cầu thu hồi gần thời gian thực, phải kiểm tra thêm cơ chế trạng thái hoặc thu hồi của API, thay vì chỉ nhìn việc trình duyệt quay lại trang đăng nhập.

## 15. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Những điểm cần kiểm tra |
|---|---|
| Bị từ chối redirect | Scheme, host, port, path, mã hóa URL, cấu hình sau reverse proxy |
| Public client bị yêu cầu secret | Loại client và cấu hình thư viện không khớp |
| Frontend có secret nhưng vẫn lỗi | Sai ranh giới kiến trúc; cần sửa public/confidential trước khi tiếp tục |
| Trao đổi code thất bại | Code, redirect URI, PKCE, thời điểm sử dụng và phương thức xác thực client |
| Trình duyệt báo CORS | Origin thực tế và endpoint được gọi; không thay bằng wildcard toàn cục theo thói quen |
| Service token không có role | Role service account, role scope mapping và mapper |
| Token có role nhưng API từ chối | Audience, issuer, loại token, namespace role và điều kiện tài nguyên |
| Sau logout vẫn gọi được API bằng token cũ | Thời hạn access token, thu hồi, introspection và cache theo thiết kế |
| Chỉ lỗi khi có nhiều instance | Trạng thái giao dịch/phiên, cấu hình đồng nhất, proxy và quản lý secret trên các instance |

Các lỗi như `invalid_grant` hoặc `invalid_client` là điểm bắt đầu điều tra, không phải bằng chứng duy nhất cho một nguyên nhân cố định. Đối chiếu log phù hợp mà không ghi lại code, verifier, token hoặc secret thật.

## 16. Trường hợp ứng dụng web dùng SAML

Nếu ứng dụng là SAML Service Provider, đăng ký theo thông tin SAML thay vì sao chép cấu hình OIDC:

- Entity ID của Service Provider.
- Assertion Consumer Service và binding phù hợp.
- Điểm logout nếu sử dụng.
- Chính sách chữ ký, chứng thư, mã hóa assertion nếu có.
- `NameID`, attribute mapper và yêu cầu của ứng dụng.

Khả năng giữ private key của Service Provider vẫn quan trọng, nhưng không áp dụng máy móc các trường OIDC như PKCE hoặc client credentials cho SAML.

Metadata từ các bên là đầu vào cần xác nhận và quản lý vòng đời. Không bỏ kiểm tra chữ ký hoặc audience chỉ để một cấu hình SAML thử nghiệm hoạt động.

## 17. Bàn giao một đăng ký client có thể vận hành

Sau khi hoàn tất, hồ sơ bàn giao nên thể hiện:

- Client thuộc ứng dụng, môi trường và đội sở hữu nào.
- Luồng và phương thức xác thực nào được bật.
- Callback, origin và điểm logout đã được xác nhận.
- Role, client scope, mapper và audience cần thiết.
- Cách cấp phát và xoay vòng secret/key nếu có.
- Cách kiểm tra đăng nhập, quyền và phiên.
- Các phụ thuộc vào proxy, domain hoặc callback native.

Một đăng ký client tốt phản ánh đúng kiến trúc thực tế. Web backend giữ thông tin xác thực ở máy chủ, SPA và native public client dùng PKCE, dịch vụ có danh tính máy riêng, còn API xác minh token và quyền trên tài nguyên. Khi các ranh giới này rõ ràng, cấu hình Keycloak dễ kiểm tra, dễ thay đổi và ít phải mở rộng quyền chỉ để xử lý lỗi tích hợp.