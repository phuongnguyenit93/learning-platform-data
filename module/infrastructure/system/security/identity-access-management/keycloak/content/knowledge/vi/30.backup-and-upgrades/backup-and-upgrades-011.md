# Xác minh đăng nhập và token sau khôi phục hoặc nâng cấp

Keycloak khởi động thành công chưa chứng minh hệ thống danh tính đã phục hồi đúng. Người dùng có thể nhìn thấy trang đăng nhập nhưng không đổi được authorization code thành token. Token có thể có chữ ký hợp lệ nhưng sai issuer, thiếu audience của API hoặc mang quyền đã bị thu hồi trước sự cố.

Sau khôi phục hoặc nâng cấp, cần xác minh cả luồng đăng nhập, tính hợp lệ của token và quyết định truy cập ở ứng dụng thực tế. Bài học này xây dựng một quy trình kiểm tra có thể lặp lại cho Keycloak, bao gồm OIDC, SAML, MFA, nguồn danh tính bên ngoài và các trạng thái phiên liên quan.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kiểm tra tiến trình, kiểm tra giao thức và kiểm tra quyền truy cập.
- Xác minh issuer, metadata, khóa ký và những claim cần thiết của từng loại token.
- Kiểm thử đăng nhập mới, phiên cũ, refresh, logout và token được phát hành trước mốc khôi phục.
- Phát hiện lỗi hostname, proxy, JWKS cache, role mapping, client secret và đồng hồ.
- Xây dựng kiểm thử âm để chứng minh hệ thống vẫn từ chối token hoặc danh tính không được phép.
- Đưa ra quyết định mở lại dịch vụ dựa trên bằng chứng theo từng realm và nhóm tích hợp.

## 2. Ba lớp bằng chứng cần có

```mermaid
flowchart TD
    A[Keycloak đã khởi động] --> B[Lớp 1: endpoint và cấu hình công khai đúng]
    B --> C[Lớp 2: luồng đăng nhập và token đúng]
    C --> D[Lớp 3: ứng dụng cho phép hoặc từ chối đúng]
    D --> E[Đối chiếu trạng thái bảo mật sau mốc phục hồi]
    E --> F[Đủ bằng chứng để mở dịch vụ theo phạm vi đã kiểm tra]
```

| Lớp | Ví dụ bằng chứng | Điều chưa chứng minh được |
|---|---|---|
| Hạ tầng và endpoint | HTTPS, readiness, issuer và metadata đúng | Người dùng hoàn tất đăng nhập và token có quyền đúng |
| Giao thức và token | Đăng nhập thành công, chữ ký và claim đạt | API thực tế thực thi đúng quyền |
| Quyết định truy cập | Người đúng quyền được phép, người thiếu quyền bị từ chối | Mọi realm và mọi tích hợp khác đều đúng |

Không lấy một health endpoint thành công làm kết quả kiểm tra danh tính. Cũng không lấy một ảnh chụp trang đăng nhập hoặc một chuỗi JWT đã giải mã làm bằng chứng token hợp lệ.

Đơn vị xác minh nên là một kịch bản cụ thể, chẳng hạn “người dùng local có MFA đăng nhập vào portal, gọi API đọc hồ sơ và bị từ chối thao tác quản trị”. Kịch bản đó rõ hơn câu “login OK”.

## 3. Chốt trạng thái mong đợi trước khi kiểm tra

### 3.1 Xác định mốc và phạm vi thay đổi

Ghi lại:

- Khôi phục hay nâng cấp; phiên bản Keycloak nguồn và đích.
- Mốc dữ liệu của database và tập phục hồi được dùng.
- Phiên bản cấu hình, provider và theme.
- Khóa ký, secret và chứng thư nào được giữ, cấp lại hoặc xoay.
- Các realm, client, nguồn danh tính và ứng dụng trong phạm vi.
- Những loại session dự kiến tiếp tục hoặc buộc đăng nhập lại.
- Những thay đổi bảo mật xảy ra sau mốc backup cần được đối chiếu.

Sau nâng cấp tại chỗ, dữ liệu thường tiếp tục từ trạng thái trước thay đổi. Sau phục hồi về bản cũ, trạng thái có thể quay ngược thời gian. Hai tình huống cần tiêu chí khác nhau; không thể dùng nguyên một kết luận “phiên cũ không hoạt động” cho cả hai mà không có kỳ vọng đã chốt.

### 3.2 Chuẩn bị các danh tính thử có ý nghĩa

Ít nhất nên có mẫu theo những nhóm đang sử dụng:

| Mẫu | Mục đích |
|---|---|
| Local user đang hoạt động | Kiểm tra credential và luồng cơ bản |
| User có MFA | Kiểm tra bước xác thực bổ sung |
| User không có quyền quản trị | Chứng minh không bị cấp thêm quyền |
| User đã bị khóa hoặc thu hồi quyền | Phát hiện việc phục hồi làm sống lại trạng thái cũ |
| User từ LDAP/AD | Kiểm tra federation và trust |
| User đăng nhập qua IdP ngoài | Kiểm tra brokering, callback và liên kết tài khoản |
| Client bí mật hoặc service account | Kiểm tra xác thực client và quyền máy với máy |
| Client công khai dùng PKCE | Kiểm tra luồng trình duyệt theo thiết kế |
| Client SAML | Kiểm tra metadata, chữ ký và quan hệ tin cậy SAML |

Sử dụng tài khoản thử có quyền tối thiểu phù hợp. Không thử tùy tiện tài khoản thật của người dùng hoặc yêu cầu họ đưa mật khẩu/MFA cho người vận hành.

Các tài khoản đã bị khóa và quyền đã bị thu hồi cần có bằng chứng trạng thái hiện tại từ nguồn quản trị đáng tin cậy. Nếu chỉ nhìn database cũ sau restore, bạn có thể đang lấy chính trạng thái bị quay lui làm đáp án đúng.

## 4. Xác minh endpoint, issuer và đồng hồ

### 4.1 HTTPS và địa chỉ công khai

Từ đường truy cập tương tự ứng dụng, kiểm tra DNS, chứng thư TLS, chuỗi tin cậy, hostname và khả năng đi qua proxy hoặc ingress. Nếu chỉ kiểm tra từ bên trong cụm, bạn có thể bỏ sót lỗi chứng thư hoặc header proxy trên đường bên ngoài.

Các node phục vụ cùng một realm phải thể hiện cấu hình công khai nhất quán. Nếu lỗi issuer hoặc redirect chỉ xuất hiện trên một phần yêu cầu, cần đối chiếu node, phiên bản và cấu hình hiệu lực của chúng.

Thay đổi hostname còn có thể ảnh hưởng redirect URI, callback của IdP, WebAuthn và metadata SAML. Không chỉ sửa một URL trong ứng dụng rồi coi mọi quan hệ tin cậy đã cập nhật.

### 4.2 Metadata OIDC

Với issuer đã được cấu hình tin cậy, kiểm tra discovery document. Ví dụ đường dẫn của một realm minh họa:

```http
GET https://id.example.test/realms/employees/.well-known/openid-configuration
```

Đối chiếu ít nhất:

- `issuer` khớp giá trị mà ứng dụng tin cậy.
- `authorization_endpoint`, `token_endpoint`, `jwks_uri` trỏ tới endpoint đúng.
- Những endpoint và khả năng bổ sung mà ứng dụng thực sự dùng, chẳng hạn logout, cũng phù hợp.
- Không xuất hiện hostname nội bộ, cổng nội bộ hoặc giao thức không mong đợi.

Trong kiểm tra OIDC, issuer là định danh có ý nghĩa chính xác. Không bỏ qua sai lệch bằng cách tự xóa đường dẫn, dấu gạch hoặc đổi sang tên miền “gần giống”. Cấu hình proxy, hostname và đường dẫn phải được sửa ở nguồn phù hợp.

Chỉ truy xuất discovery/JWKS từ issuer hoặc endpoint đã được cấu hình tin cậy. Không nhận một token bất kỳ, đọc `iss` rồi tự động tin và truy cập URL đó. Trong hệ thống nhiều realm, danh sách issuer được chấp nhận phải được quản lý rõ ràng.

### 4.3 Đồng hồ và thời gian

Keycloak, database, reverse proxy, ứng dụng và hệ thống SAML liên quan cần có đồng hồ đồng bộ theo yêu cầu vận hành. Sai giờ có thể gây lỗi token hết hạn, token chưa có hiệu lực, TOTP hoặc cửa sổ thời gian assertion.

Đánh giá thời gian theo UTC hoặc một quy ước được thống nhất. Token thường dùng timestamp dạng số, còn log và báo cáo có thể hiển thị múi giờ khác. Không kết luận token sai chỉ vì so timestamp UTC với giờ địa phương mà chưa chuyển đổi.

Cho phép độ lệch đồng hồ chỉ trong giới hạn policy đã định. Tăng clock skew lên rất lớn để làm bài kiểm tra qua sẽ làm yếu việc kiểm soát thời hạn hiệu lực và che nguyên nhân thật.

## 5. Kiểm tra luồng OIDC từ đầu đến cuối

### 5.1 Đi qua authorization code flow thật

Với một client dùng authorization code flow, thực hiện bằng ứng dụng hoặc test harness tương thích:

1. Ứng dụng tạo yêu cầu đăng nhập với redirect URI đã đăng ký.
2. Ràng buộc yêu cầu với phiên trình duyệt bằng cơ chế của client, bao gồm kiểm tra `state` theo thiết kế.
3. Với PKCE, tạo code verifier và code challenge; kiểm tra phương thức được phép, thường là S256 cho thiết kế sử dụng PKCE.
4. Người dùng hoàn tất các bước mật khẩu, MFA hoặc IdP ngoài.
5. Ứng dụng nhận code tại callback đúng và kiểm tra thông tin liên kết yêu cầu.
6. Ứng dụng đổi code tại token endpoint bằng phương thức xác thực client và PKCE đã cấu hình.
7. Bộ xác minh của ứng dụng kiểm tra ID token hoặc access token theo đúng vai trò.
8. Ứng dụng tạo phiên của mình và gọi API có bảo vệ.

Đối với client bí mật, dùng phương thức xác thực đã đăng ký và giữ credential ở phía được phép. Không đưa client secret vào JavaScript chạy trên trình duyệt để hoàn thành kiểm thử.

Một request đổi code cho client công khai dùng PKCE có hình thức minh họa như sau:

```http
POST https://id.example.test/realms/employees/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&client_id=portal-public
&code=<new-authorization-code>
&redirect_uri=<exact-registered-callback>
&code_verifier=<verifier-from-the-original-request>
```

Đây là mô tả giao thức với placeholder, không phải một bộ credential để chạy trực tiếp. Các giá trị form phải được mã hóa đúng. Client bí mật cần bổ sung cách xác thực client theo cấu hình của nó.

### 5.2 Kiểm thử chuyển node khi có nhiều node

Nếu hệ thống có nhiều node hoặc vừa rolling upgrade, kiểm tra cả trường hợp:

- Các bước của luồng ở cùng node theo cơ chế affinity.
- Luồng được chuyển sang node khác khi thiết kế cho phép.
- Node phục vụ ban đầu bị rút theo quy trình graceful shutdown.
- Refresh đến node khác với node đã phát hành token.

Không cần cố chuyển node theo cách trái với topology được hỗ trợ. Mục tiêu là chứng minh những tình huống failover và phân phối lưu lượng mà hệ thống thực tế cam kết xử lý.

Nếu chỉ đăng nhập một lần và tình cờ luôn vào cùng một node khỏe, bạn chưa kiểm tra được lỗi cấu hình lệch hoặc mất trạng thái giữa các node.

### 5.3 Kiểm tra âm cho code flow

Trong môi trường kiểm soát, xác nhận:

- Redirect URI ngoài danh sách cho phép bị từ chối.
- Code đã dùng không thể dùng lại.
- Code verifier sai không đổi được code khi PKCE được yêu cầu.
- Callback không khớp yêu cầu ban đầu không tạo phiên đăng nhập hợp lệ.
- Client không được phép dùng một flow không thể lách bằng cách tự gọi token endpoint.

Không thay authorization code flow bằng password grant chỉ để bài kiểm thử dễ tự động hóa. Làm vậy sẽ bỏ qua redirect, PKCE, MFA và những bước tương tác thực sự của ứng dụng.

## 6. Xác minh token bằng bộ kiểm tra thực tế

### 6.1 Giải mã không phải xác minh

Một JWT có thể được tách và giải mã phần header/payload mà không cần khóa. Kết quả đó chỉ giúp quan sát cấu trúc. Kẻ tấn công cũng có thể tự tạo payload mang role quản trị.

Bằng chứng cần thiết là thư viện hoặc thành phần bảo mật thực tế của ứng dụng đã xác minh token theo cấu hình tin cậy. Không tự viết một đoạn so sánh vài claim rồi gọi đó là bộ xác minh JWT đầy đủ.

Không gửi token sản xuất đến các website giải mã token công cộng. Dùng công cụ nội bộ được kiểm soát, che dữ liệu trong báo cáo và tránh lưu token thô vào log.

### 6.2 Phân biệt loại token

| Loại | Mục đích | Đối tượng tiêu thụ chính |
|---|---|---|
| ID token | Chuyển thông tin về lần xác thực người dùng trong OIDC | OIDC client nhận kết quả đăng nhập |
| Access token | Cấp quyền gọi tài nguyên theo thiết kế OAuth | Resource server hoặc API |
| Refresh token | Xin token mới theo policy | Client được phép làm mới |
| SAML assertion | Chuyển kết quả xác thực hoặc thuộc tính theo SAML | Service provider SAML |

Không đưa ID token vào API như một access token chỉ vì cả hai có thể là JWT. Không đưa refresh token vào header gọi API. Bộ kiểm tra phải có quy tắc nhận đúng loại token phù hợp với endpoint và giao thức.

Keycloak thường phát hành access token dạng JWT trong những cấu hình thông dụng, nhưng hệ thống tích hợp có thể có cách xử lý token khác. Chọn xác minh cục bộ hoặc introspection theo thiết kế thực tế; không bắt đầu bằng giả định mọi chuỗi token đều giải mã được như JWT.

### 6.3 Những điều cần kiểm tra đối với JWT

| Thành phần | Nội dung xác minh |
|---|---|
| Chữ ký | Đúng khóa tin cậy và thuật toán cho phép |
| `iss` | Khớp issuer được cấu hình cho realm |
| `aud` | Có đối tượng nhận mà token phải phục vụ |
| `exp` | Chưa hết hạn theo đồng hồ và độ lệch được phép |
| `nbf`, nếu có | Đã đến thời điểm được phép sử dụng |
| Ngữ cảnh và loại token | Đúng vai trò token theo giao thức và policy ứng dụng |
| `sub` | Định danh chủ thể phù hợp, không suy ra chỉ từ username |
| Scope, role, claim liên quan | Đủ quyền cho thao tác đang yêu cầu |
| Điều kiện OIDC bổ sung | Nonce và những ràng buộc liên quan theo flow/client đang dùng |

Đối với ID token, audience thường phải bao gồm client nhận kết quả OIDC theo quy tắc của giao thức. Nếu yêu cầu ban đầu có nonce, client phải kiểm tra nó phù hợp với lần đăng nhập đã khởi tạo. Những điều kiện OIDC khác cần do thư viện tương thích xử lý theo flow được dùng.

Đối với access token gọi API, expected audience là tài nguyên/API đã thiết kế. Không mặc định `client_id` hoặc `azp` có thể thay cho `aud`. Audience của access token phụ thuộc cấu hình phát hành, client scope và mapper tương ứng.

Những claim như `realm_access.roles` hoặc `resource_access.<client>.roles` là cấu trúc thường gặp trong một số cấu hình token Keycloak. Không coi chúng luôn có mặt hoặc luôn là nguồn quyền đúng cho mọi client. Đối chiếu hợp đồng token đã được chốt và mapper thực tế.

### 6.4 Header, thuật toán và khóa

`kid` giúp chọn khóa trong tập khóa tin cậy; bản thân nó không chứng minh token đáng tin. Bộ xác minh phải giới hạn thuật toán và loại khóa được phép, không chấp nhận token không ký hoặc chuyển sang thuật toán khác chỉ vì header yêu cầu.

Một số thiết kế dùng giá trị `typ` để củng cố phân biệt loại token. Không áp một giá trị header tùy ý cho mọi cấu hình Keycloak; kiểm tra đúng hợp đồng của hệ thống và khả năng của bộ xác minh.

Luồng kiểm tra khái niệm:

```text
issuer_config = lookup_preconfigured_trusted_issuer(request_context)
validated_claims = trusted_token_validator.validate(
    token,
    issuer_config,
    expected_audience,
    allowed_algorithms,
    token_kind,
    time_policy
)
authorization_policy.evaluate(validated_claims, requested_action)
```

Đây là mã giả. Các thao tác kiểm tra chữ ký và quy tắc giao thức phải do thư viện hoặc sản phẩm bảo mật phù hợp thực hiện, không được thay bằng thao tác giải mã payload.

## 7. JWKS và khóa sau khôi phục hoặc nâng cấp

### 7.1 Đối chiếu khóa phát hành mới

Lấy một token mới qua luồng hợp lệ, ghi nhận `kid` trong môi trường kiểm tra và để bộ xác minh tìm khóa từ nguồn tin cậy. Đối chiếu thuật toán, khóa công khai và metadata với trạng thái đã dự kiến.

Không chỉ so tên `kid`. Nếu cùng một định danh bị gắn với vật liệu khóa khác do cấu hình sai, cần phát hiện qua khóa công khai hoặc fingerprint được tính bằng công cụ phù hợp.

Endpoint công khai không được làm lộ vật liệu khóa riêng. Nếu phát hiện trường dữ liệu khóa riêng hoặc secret trong metadata công khai, dừng mở dịch vụ và xử lý như một vấn đề bảo mật.

### 7.2 Kiểm tra cả cache nóng và cache lạnh

Ứng dụng có thể cache JWKS. Sau thay khóa hoặc restore, hai instance của cùng API có thể có kết quả khác nhau:

- Instance đã giữ khóa cũ vẫn xác minh được một token.
- Instance vừa khởi động phải lấy JWKS mới và không tìm thấy khóa tương ứng.
- Một instance chưa làm mới cache không nhận ra khóa mới.
- Cấu hình issuer khác nhau khiến mỗi instance dùng một tập khóa khác.

Vì vậy, kiểm tra cả đường đã có cache và đường khởi tạo mới trong môi trường kiểm soát. Xác nhận cách bộ xác minh làm mới khi gặp `kid` chưa biết theo thiết kế của nó, đồng thời có giới hạn phù hợp để tránh mỗi token giả gây một lần truy xuất không kiểm soát.

Không sửa lỗi bằng cách bỏ kiểm tra chữ ký, chấp nhận khóa từ token hoặc cho phép bất kỳ issuer nào. Cần sửa quan hệ giữa tập khóa, cấu hình issuer, việc phân phối metadata và policy cache.

### 7.3 Khóa sau restore có thể quay ngược thời gian

Nếu database được phục hồi về trước một lần xoay khóa, khóa mới có thể không còn trong trạng thái phục hồi. Ngược lại, khóa đã bị ngừng hoặc thu hồi có thể xuất hiện trở lại.

Phải phân biệt hai yêu cầu:

1. Khả năng xác minh những token cũ còn được phép dùng.
2. Yêu cầu không sử dụng lại khóa hoặc token đã bị coi là không an toàn.

Nếu phục hồi sau sự cố lộ khóa, mục tiêu không phải làm cho mọi token cũ đều hợp lệ trở lại. Mục tiêu là giữ hoặc thiết lập lại quan hệ tin cậy an toàn theo kế hoạch ứng phó.

## 8. Phiên, refresh token, logout và introspection

### 8.1 Đăng nhập mới không đủ

Một lần đăng nhập mới có thể hoạt động trong khi refresh của client đang chạy thất bại hoặc session của người dùng bị hỏng. Chuẩn bị ma trận theo thời điểm:

| Nhóm | Ví dụ | Kỳ vọng cần chốt trước |
|---|---|---|
| Token trước mốc backup | Access token còn hạn được phát hành trước khi chụp dữ liệu | Còn được chấp nhận hay yêu cầu xác thực lại theo policy |
| Token sau mốc backup, trước restore | Token dùng khóa hoặc session chưa có trong bản backup | Cách xử lý trạng thái thiếu và yêu cầu đăng nhập lại |
| Token sau khi hệ thống trở lại | Token mới phát hành bởi trạng thái đích | Được xác minh đúng và mang quyền hiện tại |
| Refresh/offline token cũ | Token liên quan session bền vững hoặc cơ chế làm mới đang dùng | Còn tiếp tục được theo trạng thái đã phục hồi hay bị từ chối |
| Phiên ứng dụng cũ | Cookie phiên của portal vẫn tồn tại | Ứng dụng có làm mới hoặc tái xác thực đúng khi cần không |

Không bắt buộc mọi nhóm đều phải tiếp tục được sử dụng. Nhưng kết quả phải phù hợp kế hoạch và được truyền đạt cho các ứng dụng liên quan.

Token hoặc code đang ở giữa luồng lúc restore có thể không tiếp tục được. Trải nghiệm xử lý lỗi nên hướng người dùng khởi tạo lại luồng hợp lệ thay vì lặp vô hạn hoặc chấp nhận dữ liệu không còn ràng buộc với session.

### 8.2 Kiểm thử refresh

Thực hiện những trường hợp phù hợp cấu hình:

1. Refresh hợp lệ trước và sau thay đổi.
2. Refresh sau khi đổi node hoặc sau khi node ban đầu bị rút.
3. Refresh sau logout hoặc thao tác kết thúc session theo chính sách.
4. Refresh với token hết hạn, sai client hoặc không còn session hợp lệ.
5. Nếu có policy xoay hoặc giới hạn tái sử dụng refresh token, kiểm tra hành vi đúng của policy đó.
6. Với offline token, kiểm tra riêng vì vòng đời và trạng thái liên quan có thể khác phiên online.

Không mặc định cơ chế xoay, thời gian hiệu lực hoặc điều kiện tái sử dụng giống nhau giữa mọi realm và phiên bản. Đối chiếu policy đã cấu hình và hợp đồng sử dụng của client.

Sau restore, trạng thái theo dõi vòng đời refresh token có thể quay về quá khứ nếu nằm trong dữ liệu đã phục hồi. Cần đánh giá nguy cơ một token đáng ra đã hết quyền sử dụng xuất hiện hợp lệ trở lại và áp dụng biện pháp thu hồi hoặc buộc đăng nhập lại theo kế hoạch.

### 8.3 Logout không đồng nghĩa mọi access token ngừng hợp lệ ngay

Phân biệt:

- Session của người dùng tại Keycloak.
- Session riêng của ứng dụng.
- Refresh token và khả năng xin token mới.
- Access token đang được API xác minh tại chỗ.
- Cơ chế front-channel hoặc back-channel logout nếu được dùng.

Một access token có chữ ký và claim còn hợp lệ có thể tiếp tục được resource server xác minh cục bộ đến khi hết hạn, trừ khi kiến trúc có thêm cơ chế kiểm tra hoặc thu hồi phù hợp. Vì vậy, “logout xong nhưng token còn gọi được API” không thể kết luận đúng hoặc sai nếu chưa biết cam kết của hệ thống.

Kiểm thử phải xác nhận hành vi đã thiết kế. Nếu yêu cầu nghiệp vụ là thu hồi gần như tức thời, cần chứng minh cơ chế đáp ứng yêu cầu đó ở API, không chỉ chứng minh nút logout hoạt động.

### 8.4 Introspection

Nếu ứng dụng dùng token introspection, kiểm tra:

- Endpoint và phương thức xác thực client đúng.
- Client có quyền thực hiện thao tác cần thiết.
- Token hợp lệ được đánh giá đúng theo trạng thái hiện tại.
- Token bị từ chối theo policy trả kết quả phù hợp.
- Ứng dụng xử lý timeout hoặc lỗi kết nối theo thiết kế an toàn.
- Kết quả được ràng buộc với đúng tài nguyên, claim và quyền cần thiết.

Một kết quả `active` không thay thế toàn bộ quyết định phân quyền của API. Ứng dụng vẫn cần kiểm tra điều kiện liên quan như audience, scope hoặc quyền theo hợp đồng của nó.

Kết quả xác minh JWT tại chỗ và introspection có thể khác khi trạng thái session hoặc thu hồi thay đổi. Đừng so sánh hai cơ chế như thể chúng luôn hỏi cùng một câu hỏi trong cùng một thời điểm.

## 9. MFA, federation và liên kết IdP

### 9.1 MFA

Với MFA, kiểm tra cả thành công và thất bại:

- Tài khoản đã có MFA vẫn phải đi qua bước được yêu cầu.
- Mật khẩu đúng nhưng chưa hoàn tất MFA không tạo phiên được coi là đã xác thực đầy đủ.
- Mã hoặc phản hồi MFA sai bị từ chối.
- Luồng đăng ký credential mới hoạt động cho tài khoản thử được phép.
- Những điều kiện yêu cầu mức xác thực cao hơn vẫn được áp dụng.
- Recovery code hoặc phương án khôi phục, nếu có, giữ đúng vòng đời và quyền sử dụng.

TOTP phụ thuộc đồng hồ và vật liệu bí mật tương ứng. Backup credential không giúp nếu runtime mới sai giờ. Với WebAuthn, kiểm tra origin, RP ID và chính sách liên quan hostname; thiết bị hoặc authenticator phía người dùng vẫn là một phần của luồng, không được phục hồi bằng database Keycloak.

Không thay luồng MFA bằng một tài khoản miễn MFA rồi dùng kết quả đó để xác nhận toàn bộ hệ thống.

### 9.2 LDAP/AD và user federation

Kiểm tra kết nối, TLS/trust, credential bind, quyền đọc dữ liệu và mapper. Sau đó xác minh cả ngữ nghĩa:

- Đúng người dùng được nhận diện.
- Thuộc tính và group/role cần thiết được ánh xạ đúng.
- Tài khoản bị khóa ở nguồn gốc không được tự nhiên hoạt động trở lại.
- Thay đổi mật khẩu hoặc trạng thái mới nhất được xử lý theo mô hình federation.
- Hành vi khi nguồn danh tính không truy cập được phù hợp policy.

Có thể Keycloak đã phục hồi dữ liệu cũ trong khi directory vẫn giữ trạng thái mới. Cần đối chiếu theo nguồn sở hữu dữ liệu, không cố đưa directory quay về quá khứ chỉ để khớp bản backup Keycloak.

### 9.3 Identity brokering

Với một IdP ngoài, đi hết vòng chuyển hướng, xác thực ở IdP và quay về callback. Xác minh client credential, chứng thư hoặc metadata liên quan và các điều kiện issuer/audience theo giao thức.

Kiểm tra subject và liên kết tài khoản ổn định. Email hoặc username trùng không đủ để kết luận hai danh tính phải được liên kết. Một lỗi ở first broker login flow hoặc mapper có thể tạo tài khoản trùng hoặc liên kết sai sau nâng cấp.

Cần có trường hợp thử người đã từng liên kết và người mới đăng nhập lần đầu. Hai nhóm có thể đi qua các nhánh khác nhau của luồng.

## 10. Xác minh SAML sau thay đổi

Với client SAML, kiểm tra tại service provider thực tế hoặc một bộ kiểm thử tương thích với cấu hình đó:

| Nhóm | Điều cần xác minh |
|---|---|
| Metadata | Entity ID, endpoint đăng nhập/logout và chứng thư tin cậy đúng |
| Chữ ký | Response/assertion được ký và được xác minh theo chính sách đã cấu hình |
| Audience | Assertion dành cho service provider mong đợi |
| Destination và Recipient | Đích nhận phù hợp endpoint đang dùng |
| Ràng buộc request | `InResponseTo` và tương quan yêu cầu đúng với flow có sử dụng |
| Thời gian | Assertion nằm trong cửa sổ cho phép với clock skew hữu hạn |
| Chủ thể và thuộc tính | NameID, role và thuộc tính ánh xạ đúng |
| Chống phát lại | Assertion không được tái sử dụng ngoài điều kiện được phép |
| Logout | Cơ chế được triển khai thực hiện đúng phạm vi đã cam kết |

Dùng thư viện hoặc sản phẩm SAML phù hợp để xác minh cấu trúc và chữ ký, không chỉ trích một phần XML rồi nhìn thấy thẻ chữ ký là kết luận hợp lệ.

Sau xoay chứng thư, kiểm tra cả metadata phía Keycloak và trust phía service provider. Có những service provider không tự cập nhật metadata; thay đổi khóa trên Keycloak không tự động làm phía đó tin chứng thư mới.

Một lần SAML login thành công bằng tài khoản có nhiều quyền vẫn chưa chứng minh mapping quyền của tài khoản thông thường đúng. Giữ cả kiểm tra truy cập được phép và kiểm tra bị từ chối.

## 11. Kiểm thử âm cho token và quyền

Kiểm thử thành công chứng minh hệ thống có thể cho vào. Kiểm thử âm chứng minh hàng rào bảo vệ vẫn tồn tại.

| Ca kiểm thử trong môi trường kiểm soát | Kết quả mong đợi |
|---|---|
| Token bị sửa payload mà không có chữ ký hợp lệ | Bị từ chối |
| Token hết hạn ngoài độ lệch cho phép | Bị từ chối |
| Token có issuer khác realm được tin cậy | Bị từ chối |
| Token cấp cho audience khác API đang gọi | Bị từ chối |
| ID token được đưa vào nơi yêu cầu access token | Bị từ chối theo hợp đồng token |
| Token có thuật toán ngoài danh sách cho phép | Bị từ chối |
| User không có role thực hiện thao tác quản trị | Không được phép |
| User đã bị khóa theo trạng thái hiện tại | Không tạo được đăng nhập mới trái policy |
| Client secret cũ đã bị thu hồi | Không được xác thực như secret hiện hành |
| Callback hoặc code không khớp yêu cầu ban đầu | Không tạo phiên hợp lệ |

Tạo token thử bằng hạ tầng kiểm thử hoặc dùng token hợp lệ được cấp cho một client/resource thử khác để kiểm tra sai audience. Không phát tán khóa riêng sản xuất để tiện tạo token giả.

Phân biệt xác thực thất bại với thiếu quyền. Nhiều API dùng 401 cho token thiếu/không hợp lệ và 403 cho chủ thể hợp lệ nhưng không đủ quyền; kết quả cụ thể phải khớp hợp đồng API. Điều cốt yếu là không trả dữ liệu hoặc thực hiện thao tác bị cấm.

Tránh một bài kiểm thử âm vô nghĩa: gọi API bằng một token sai định dạng rồi thấy bị từ chối, trong khi token đúng định dạng nhưng sai audience vẫn được chấp nhận. Mỗi ca cần kích hoạt đúng điều kiện muốn kiểm chứng.

## 12. Xác minh không hoàn tác biện pháp bảo mật sau backup

Xét dòng thời gian:

```text
01:00  Backup database
01:30  Thu hồi quyền payroll-admin của một người dùng
02:00  Sự cố
02:30  Phục hồi database về mốc 01:00
02:40  Đăng nhập mới thành công, token có chữ ký đúng
```

Nếu không áp dụng lại thay đổi 01:30, token mới có thể mang quyền payroll-admin từ dữ liệu cũ. Kiểm tra chữ ký, issuer và thời hạn đều có thể đạt nhưng hệ thống vẫn cấp sai quyền.

Cần đối chiếu các thay đổi có giá trị bảo mật kể từ mốc phục hồi, chẳng hạn:

- Khóa hoặc xóa tài khoản.
- Thu hồi role, thay group và thay quyền quản trị.
- Đổi mật khẩu hoặc xử lý credential bị lộ.
- Xoay client secret hoặc credential của IdP.
- Xoay, ngừng hoặc thu hồi khóa ký.
- Đổi redirect URI, authentication flow hoặc policy MFA.
- Kết thúc session và thu hồi token theo sự cố.

Nguồn đối chiếu có thể là audit, lịch sử thay đổi hoặc hệ thống sở hữu dữ liệu liên quan. Bảo đảm bản audit cần dùng không chỉ nằm trong phần database cũng bị quay lui.

Không mở lại dịch vụ chỉ vì bộ smoke test đạt nếu vẫn còn thay đổi bảo mật quan trọng chưa được hòa giải. Với nâng cấp không quay lui dữ liệu, cũng cần kiểm tra những hành vi đã thay đổi hoặc những giá trị mặc định khác ảnh hưởng đến policy.

## 13. Quy trình vận hành và lưu bằng chứng

### 13.1 Trước khi nhận lưu lượng người dùng

1. Giữ môi trường trong phạm vi truy cập kiểm soát và ngăn tác động ngoài ý muốn, như gửi email thật.
2. Kiểm tra phiên bản, cấu hình, hostname, chứng thư, clock và metadata.
3. Kiểm tra khóa phát hành, nguồn JWKS và quyền dùng secret.
4. Thực hiện các luồng đăng nhập mới đại diện.
5. Kiểm tra token tại bộ xác minh của ứng dụng và gọi API thật trong phạm vi kiểm thử.
6. Kiểm tra âm và các tài khoản bị hạn chế.
7. Kiểm tra session, refresh, logout và token cũ theo ma trận kỳ vọng.
8. Đối chiếu thay đổi bảo mật sau mốc backup.
9. Quyết định mở lại theo phạm vi đã đạt hoặc giữ đóng phần chưa đạt.

Nếu một realm dùng riêng cho tenant có tích hợp SAML chưa kiểm tra xong, cần quyết định rõ phạm vi mở. Không ghi “toàn bộ hệ thống PASS” chỉ vì realm local-user đã hoạt động.

### 13.2 Sau khi mở lưu lượng

Theo dõi lỗi đăng nhập, token endpoint, refresh, issuer/audience, lấy JWKS và kết nối IdP ngoài. So sánh theo realm, client, node và phiên bản nếu hệ thống quan sát hỗ trợ.

Chú ý các làn sóng client thử lại, session cũ cần đăng nhập lại và lỗi chỉ xảy ra khi cache hết hạn. Một bài thử ngay sau mở có thể chưa phát hiện lỗi khóa chỉ xuất hiện sau khi ứng dụng làm mới JWKS.

Nếu xuất hiện lỗi, dừng mở rộng lưu lượng hoặc thực hiện phương án đã chốt. Không tự bỏ một kiểm tra bảo mật ở ứng dụng để giảm số lỗi trong dashboard.

### 13.3 Báo cáo kiểm tra

Báo cáo nên chứa:

| Trường | Ví dụ nội dung |
|---|---|
| Mã lần kiểm tra | Định danh duy nhất của đợt restore/upgrade |
| Phạm vi | Realm, client, loại luồng và ứng dụng được kiểm tra |
| Trạng thái triển khai | Phiên bản và image digest |
| Mốc phục hồi | Backup hoặc recovery set dùng để dựng hệ thống |
| Kỳ vọng | Kết quả đã chốt cho từng nhóm token/session |
| Kết quả | PASS/FAIL theo từng kịch bản |
| Bằng chứng | Mã sự kiện, correlation ID, thời gian, lỗi đã che dữ liệu |
| Hạn chế | Luồng hoặc tenant chưa xác minh |
| Quyết định | Mở dịch vụ, mở một phần hoặc tiếp tục giữ trong bảo trì |
| Người chịu trách nhiệm | Vai trò xác nhận và thời gian quyết định |

Không ghi password, authorization code, refresh token, client secret hoặc token thô vào báo cáo. Dùng mã lần thử và correlation ID để liên hệ log đã được kiểm soát. Nếu cần giữ artifact nhạy cảm phục vụ điều tra, dùng nơi lưu chuyên trách, quyền tối thiểu và thời hạn lưu rõ ràng.

## 14. Những dấu hiệu lỗi và hướng khoanh vùng

| Dấu hiệu | Nhóm nguyên nhân nên kiểm tra |
|---|---|
| Trang đăng nhập mở nhưng callback sai | Hostname, proxy, redirect URI, cookie và ràng buộc yêu cầu |
| Code đổi token thất bại | Code hết hạn/đã dùng, PKCE, redirect URI, phương thức xác thực client |
| Token mới có issuer khác kỳ vọng | Cấu hình hostname/proxy hoặc ứng dụng dùng sai realm |
| API báo không tìm thấy `kid` | Khóa bị mất sau restore, JWKS sai issuer, cache chưa cập nhật |
| Chữ ký hợp lệ nhưng API từ chối audience | Client scope, mapper hoặc hợp đồng audience |
| Chỉ một số instance API lỗi | Cache JWKS, cấu hình issuer/audience hoặc phiên bản validator lệch nhau |
| Chỉ refresh lỗi | Session không còn, policy vòng đời token, trạng thái quay lui hoặc client dùng sai token |
| MFA TOTP đồng loạt lỗi | Đồng hồ, credential hoặc luồng MFA |
| WebAuthn lỗi sau đổi tên miền | Origin, RP ID, credential và chính sách authenticator |
| LDAP/IdP ngoài lỗi nhưng local user được | Truststore, credential tích hợp, mạng, callback, mapping |
| Người dùng có thêm quyền sau restore | Role/group/policy quay về trước thay đổi thu hồi |
| SAML chỉ lỗi ở một SP | Metadata/chứng thư trust, audience, endpoint hoặc cách cập nhật metadata của SP |

Bảng này phục vụ khoanh vùng ban đầu. Cần kiểm tra bằng log và test theo luồng thay vì tự động áp một cách sửa cho mọi lỗi có cùng thông báo.

## 15. Bài tập áp dụng

Thiết kế một bộ kiểm thử sau restore cho hệ thống có hai realm, một API nhận access token, một portal OIDC có MFA và một ứng dụng SAML. Trước khi backup, mọi người dùng đều hoạt động; sau backup đã có một tài khoản bị khóa, một role bị thu hồi và một client secret được xoay.

Chuẩn bị:

1. Ma trận đăng nhập mới, token trước backup, token sau backup và token phát hành sau restore.
2. Kỳ vọng issuer, audience, khóa, thời gian và quyền cho từng nhóm token.
3. Kịch bản kiểm tra với cả JWKS cache nóng và cache lạnh.
4. Các ca từ chối sai chữ ký, sai audience, sai realm và thiếu quyền.
5. Cách đối chiếu, áp dụng lại ba thay đổi bảo mật sau backup.
6. Bằng chứng cần lưu và tiêu chí mở lại từng realm.
7. Cách phát hiện lỗi sau khi mở lưu lượng mà không ghi token hoặc secret vào log.

Kết quả đạt yêu cầu phải chứng minh hệ thống vừa cho phép đúng người, đúng client, đúng tài nguyên, vừa tiếp tục từ chối các trường hợp không hợp lệ. Đó là bằng chứng phục hồi hành vi danh tính, vượt ra ngoài việc tiến trình Keycloak đã chạy trở lại.


