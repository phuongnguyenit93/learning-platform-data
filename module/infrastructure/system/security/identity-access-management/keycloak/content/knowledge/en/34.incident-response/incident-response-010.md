# Xác minh dịch vụ cùng chính sách sau khắc phục

## Mục tiêu của việc xác minh

Sau khi khắc phục một sự cố Keycloak, hệ thống có thể đã nhận được bản vá, cấu hình đúng hoặc bộ khóa mới nhưng vẫn chưa sẵn sàng để phục vụ người dùng. Một API có thể tiếp tục chấp nhận token cũ; một ứng dụng có thể giữ phiên riêng; một client có thể lấy nhầm role; hoặc một tenant có thể truy cập dữ liệu của tenant khác. Vì vậy, xác minh sau khắc phục phải chứng minh đồng thời hai điều: dịch vụ hoạt động theo nhu cầu nghiệp vụ và các giới hạn an ninh thực sự được thực thi.

Bài học thuộc phạm vi ứng phó sự cố của nền tảng quản lý danh tính tập trung Keycloak. Nội dung bao quát realm, client, người dùng, role, group, OIDC/SAML, MFA, nhà cung cấp danh tính và các dịch vụ sử dụng kết quả đăng nhập. Cách tiếp cận áp dụng cho ứng dụng và API ở nhiều ngôn ngữ, không phụ thuộc một framework cụ thể.

Sau bài này, người học có thể:

- Chuyển các biện pháp khắc phục thành giả thuyết có thể kiểm chứng.
- Xây dựng bộ kiểm thử gồm cả truy cập hợp lệ và truy cập phải bị từ chối.
- Phân biệt sức khỏe Keycloak với kết quả bảo vệ tài nguyên tại ứng dụng.
- Kiểm tra phiên, thông tin xác thực và token tồn tại trước thời điểm khắc phục.
- Thu thập bằng chứng và ra quyết định khôi phục từng phần hoặc dừng khôi phục.

## 1. Phân biệt các trạng thái phục hồi

Một sự cố không kết thúc chỉ vì trang đăng nhập đã mở được. Có thể nhìn quá trình phục hồi qua bốn trạng thái:

| Trạng thái | Câu hỏi phải trả lời | Ví dụ bằng chứng |
| --- | --- | --- |
| Đã áp dụng thay đổi | Thành phần nào đã được sửa, với phiên bản/cấu hình nào? | Mã thay đổi, digest image, danh sách cấu hình đã cập nhật |
| Dịch vụ có thể phục vụ | Đường đi mạng và các phụ thuộc cần thiết có hoạt động? | Readiness, truy vấn discovery, giao dịch đăng nhập tổng hợp |
| Chính sách có hiệu lực | Người đúng có quyền đúng, đối tượng sai bị từ chối? | Kết quả kiểm thử API, MFA, redirect URI, cô lập tenant |
| Đủ điều kiện mở lại | Phạm vi đã được chứng minh có phù hợp với rủi ro còn lại? | Biên bản quyết định, ngưỡng theo dõi, người chịu trách nhiệm |

Ba trạng thái đầu cung cấp dữ liệu cho trạng thái cuối. Nếu nghiệp vụ đăng nhập thành công nhưng đường tấn công ban đầu vẫn còn, chưa được chuyển sang mở lại dịch vụ. Nếu ranh giới an ninh đã đúng nhưng người dùng hợp lệ không thể làm việc, vẫn còn vấn đề phục hồi cần xử lý.

Nên xác định riêng hai thời điểm:

- `T_fix`: thời điểm biện pháp khắc phục bắt đầu có hiệu lực trên thành phần liên quan.
- `T_verify`: thời điểm hoàn tất bằng chứng xác minh cho phạm vi phục hồi cụ thể.

`T_fix` có thể khác nhau giữa các node, các vùng triển khai, ứng dụng và API. Không lấy thời điểm sửa cấu hình trong giao diện quản trị làm bằng chứng rằng mọi nơi đã nhận cấu hình đó.

## 2. Bắt đầu từ giả thuyết sự cố và phạm vi ảnh hưởng

Trước khi kiểm thử, viết lại sự cố thành một nhận định cụ thể. Ví dụ:

> Một tài khoản quản trị bị chiếm quyền đã thêm người dùng vào group được ánh xạ tới role phê duyệt thanh toán. Biện pháp khắc phục đã loại bỏ membership trái phép, bảo vệ tài khoản quản trị, thu hồi các phiên liên quan và cập nhật cơ chế từ chối token cũ tại API thanh toán.

Nhận định trên dẫn tới nhiều kiểm tra khác nhau. Việc xóa group membership chỉ giải quyết trạng thái cấp quyền hiện tại; nó chưa chứng minh token đã phát hành không còn được API chấp nhận. Việc đổi thông tin xác thực của quản trị viên cũng chưa chứng minh các service account khác không bị sửa trong thời gian xâm nhập.

Lập bảng phạm vi trước khi chạy kiểm thử:

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Realm/tenant | Realm bị ảnh hưởng, tenant và ranh giới dữ liệu liên quan |
| Client | Web, ứng dụng di động, service account, SAML service provider |
| Danh tính | Người dùng bị chiếm quyền, quản trị viên, tài khoản dịch vụ, tài khoản thử |
| Quyền | Realm role, client role, composite role, group, mapper, quyền quản trị |
| Hiện vật | Phiên SSO, phiên ứng dụng, access token, refresh token, offline token, secret, chứng thư |
| Điểm thực thi | Keycloak, reverse proxy, API gateway, backend, hệ thống phân quyền ngoài |
| Phụ thuộc | Cơ sở dữ liệu, cache, IdP ngoài, LDAP, DNS, TLS, đồng bộ thời gian |
| Phạm vi triển khai | Node, cụm, vùng và đường đi lưu lượng cần được đại diện |

Không bỏ qua các realm và client dùng chung cấu phần bị ảnh hưởng. Ngược lại, cũng không tuyên bố đã xác minh toàn hệ thống khi chỉ kiểm tra một client trong một realm.

### 2.1. Lấy cấu hình chuẩn từ đâu?

So sánh với cấu hình đã được duyệt trước sự cố, kết hợp trạng thái mong muốn sau khắc phục. Bản sao lưu chỉ là một đầu vào: nó có thể cũ, có thể chứa chính cấu hình đã bị sửa trái phép, hoặc chưa có thay đổi an ninh cần thiết.

Tập trung so sánh các trường có tác động trực tiếp:

- Client được bật/tắt, giao thức và các flow được phép sử dụng.
- Redirect URI, post-logout redirect URI, web origin và URL logout.
- Credential của client, phương thức xác thực client và quyền service account.
- Role, composite role, group membership, role mặc định và quyền quản trị được ủy quyền.
- Client scope, protocol mapper, audience và dữ liệu định danh phát hành cho ứng dụng.
- Authentication flow, điều kiện MFA, required action và cơ chế khôi phục tài khoản.
- Identity provider, federation và quy tắc liên kết tài khoản ngoài.
- Chính sách phiên, vòng đời token, offline access và khóa ký.

Khi thay đổi quyền, cần xét cả quyền hiệu lực. Một role bị xóa trực tiếp khỏi người dùng vẫn có thể được cấp qua group hoặc composite role. Một mapper không thay đổi cũng có thể phát hành claim khác nếu membership đầu vào bị sửa.

## 3. Thiết kế cổng xác minh trước khi mở lại lưu lượng

Có thể tổ chức công việc bằng các cổng có thứ tự:

```mermaid
flowchart TD
    A[Chốt phạm vi và trạng thái mong muốn] --> B[Kiểm tra dịch vụ và phụ thuộc]
    B --> C[Kiểm tra đăng nhập và danh tính]
    C --> D[Kiểm tra phiên, token và credential cũ]
    D --> E[Kiểm tra quyền và ranh giới tenant tại tài nguyên]
    E --> F[Khôi phục lưu lượng giới hạn]
    F --> G[Theo dõi trong cửa sổ đã thống nhất]
    G --> H[Phê duyệt khôi phục phạm vi tiếp theo]
    B --> X[Dừng hoặc quay về trạng thái hạn chế]
    C --> X
    D --> X
    E --> X
    G --> X
```

Mũi tên sang trạng thái dừng được kích hoạt khi có điều kiện thất bại đã định nghĩa. Không cần chờ tới cuối bộ kiểm thử để phát hiện một lỗi chặn phục hồi.

Ví dụ về điều kiện chặn:

- Token của tenant A đọc được đối tượng thuộc tenant B.
- Tài khoản đã bị vô hiệu hóa vẫn tạo được phiên mới qua một đường đăng nhập khác.
- Credential được xác định là đã lộ vẫn lấy được token mới.
- Người dùng thường gọi thành công một thao tác quản trị.
- Đường khai thác ban đầu vẫn tái hiện được trong phép thử an toàn.
- Một nhóm API còn chấp nhận token nằm trong tập phải bị vô hiệu hóa theo kế hoạch sự cố.

Đặt tiêu chí trước để tránh thay đổi định nghĩa thành công sau khi thấy kết quả. Các giới hạn về lỗi và độ trễ phải dựa trên SLO của hệ thống; không dùng một con số chung cho mọi triển khai.

## 4. Xác minh dịch vụ qua đường đi thực tế

### 4.1. Sức khỏe tiến trình và khả năng phục vụ

Các endpoint health của Keycloak phục vụ các mục đích khác nhau. Liveness phản ánh tiến trình còn hoạt động; readiness phản ánh khả năng nhận yêu cầu. Khi bật health, các endpoint này thường được công bố qua management interface ở cổng `9000` theo cấu hình mặc định hiện hành; vị trí endpoint thực tế cần đối chiếu với phiên bản và topology đang vận hành. Tham khảo [hướng dẫn health của Keycloak](https://www.keycloak.org/observability/health).

Kiểm tra một endpoint readiness thành công chưa chứng minh rằng:

- Người dùng bên ngoài truy cập được qua DNS, TLS, load balancer và reverse proxy.
- Realm đúng đang trả metadata với issuer mong muốn.
- Client hợp lệ đăng nhập được và API chấp nhận token đúng.
- Các chính sách bảo vệ tài nguyên đang được áp dụng.

Thực hiện kiểm tra từ ít nhất hai góc nhìn khi phù hợp: mạng vận hành nội bộ và đường đi của người dùng/ứng dụng. Phép thử qua proxy phải giữ đúng hostname và ngữ cảnh TLS đang sử dụng trong production.

### 4.2. Discovery và khóa công khai

Ví dụ PowerShell sau chỉ kiểm tra dữ liệu công khai của một realm qua HTTPS. Thay URL và issuer bằng giá trị đã được duyệt; nếu hệ thống có context path, URL phải bao gồm path đó.

```powershell
$expectedIssuer = 'https://sso.example.org/realms/customer'
$discoveryUri = "$expectedIssuer/.well-known/openid-configuration"

$metadata = Invoke-RestMethod -Uri $discoveryUri -Method Get -TimeoutSec 10
if ($metadata.issuer -cne $expectedIssuer) {
    throw 'Issuer không khớp giá trị đã được duyệt.'
}

$jwksUri = [uri]$metadata.jwks_uri
if ($jwksUri.Scheme -ne 'https') {
    throw 'JWKS không sử dụng HTTPS.'
}

# Chỉ tiếp tục nếu URI JWKS cũng nằm trong danh sách đích tin cậy của hệ thống.
$approvedJwksUri = "$expectedIssuer/protocol/openid-connect/certs"
if ($jwksUri.AbsoluteUri -cne $approvedJwksUri) {
    throw 'Đích JWKS chưa được duyệt.'
}

$jwks = Invoke-RestMethod -Uri $jwksUri.AbsoluteUri -Method Get -TimeoutSec 10
if (@($jwks.keys).Count -eq 0) {
    throw 'JWKS không có khóa.'
}

[pscustomobject]@{
    Issuer = $metadata.issuer
    PublicKeyIds = (@($jwks.keys | ForEach-Object { $_.kid }) -join ',')
}
```

Keycloak công bố JWK qua certificate endpoint; các bên xác thực có thể lưu khóa trong cache. Việc endpoint công bố khóa mới không chứng minh mọi API đã cập nhật cache. Vì vậy, sau sự cố liên quan khóa ký, phải thử tại từng nhóm bên xác thực đại diện, với trạng thái cache đã làm nóng và sau khi làm mới theo thiết kế. Xem [các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

Không dùng việc giải mã payload JWT làm kết quả xác thực. Một công cụ đọc được `iss`, `aud`, `exp` hoặc role chỉ chứng minh token có thể được phân tích; nó chưa xác minh chữ ký hay việc bên nhận áp dụng các claim đúng cách.

### 4.3. Cụm và phụ thuộc

Trong hệ thống nhiều node, chạy giao dịch tổng hợp qua load balancer và thu thập dấu vết đủ để biết request đã đi qua thành phần nào. Nếu cần kiểm tra từng node, dùng đường kiểm tra nội bộ đã được thiết kế; không tắt xác minh TLS hay đổi issuer chỉ để làm phép thử thành công.

Nội dung cần quan sát gồm:

- Node có cùng phiên bản, cấu hình và danh sách provider được duyệt.
- Kết nối cơ sở dữ liệu và tình trạng cụm ổn định trong tải đại diện.
- DNS, chứng thư TLS, đồng hồ hệ thống và trust store không gây lỗi ngắt quãng.
- Một node được đưa vào/ra khỏi phục vụ theo đúng cơ chế readiness và drain.
- Đăng nhập mới và refresh có hành vi phù hợp khi luân chuyển lưu lượng giữa các node.

Khả năng chịu lỗi nên được kiểm tra trong môi trường phù hợp hoặc bằng phép thử đã có kế hoạch. Một sự cố đang phục hồi không phải lý do để thực hiện tùy ý việc tắt hàng loạt node production.

### 4.4. Reverse proxy và bề mặt quản trị

Kiểm tra URL sinh ra không trỏ sang hostname lạ hoặc giao thức sai. Với proxy chấm dứt TLS, cần xác minh cách proxy thiết lập/ghi đè các header chuyển tiếp. Đồng thời, thử truy cập các đường quản trị từ vị trí không được phép và xác nhận bị chặn theo thiết kế. Cấu hình hostname quản trị riêng không tự thay thế việc giới hạn truy cập mạng. Các yêu cầu này liên quan đến [cấu hình reverse proxy](https://www.keycloak.org/server/reverseproxy.html) và [cấu hình hostname](https://www.keycloak.org/server/hostname) của Keycloak.

## 5. Xác minh xác thực và danh tính

Dùng danh tính thử chuyên dụng, với dữ liệu thử đủ để đại diện nhưng không gây tác động nghiệp vụ. Không đăng nhập hàng loạt bằng tài khoản người dùng thật và không thu thập mật khẩu, OTP hoặc token vào hồ sơ sự cố.

### 5.1. Đăng nhập OIDC từ đầu đến cuối

Với ứng dụng dùng Authorization Code và PKCE, hãy chạy chính flow đó qua trình duyệt hoặc bộ kiểm thử đã được duyệt. Không thay bằng password grant chỉ vì dễ viết lệnh gọi token endpoint; phép thử thay flow có thể bỏ qua MFA, broker và các điều kiện của browser flow.

Một giao dịch thành công cần chứng minh:

1. Người dùng được đưa đến đúng realm và đúng client.
2. Redirect URI hợp lệ được sử dụng; đích ngoài danh sách bị từ chối.
3. Ứng dụng thực hiện kiểm tra trạng thái giao dịch, PKCE và các giá trị chống tráo đổi theo flow đang dùng.
4. Danh tính mà ứng dụng nhận được khớp tài khoản thử dự kiến.
5. Token dành cho đúng bên nhận và API thực sự xử lý yêu cầu hợp lệ.
6. Không có secret hoặc token xuất hiện trên URL, log ứng dụng hay báo cáo kiểm thử ngoài cơ chế giao thức được thiết kế.

Khi xác minh token, phân biệt ID token phục vụ xác thực với access token dùng cho API. Không chứng minh API an toàn bằng cách gửi một ID token hợp lệ và chỉ quan sát rằng nó có thể được giải mã.

### 5.2. MFA và khôi phục tài khoản

Kiểm tra cả phiên mới và phiên đã tồn tại trước khắc phục. Một điều kiện MFA đúng với đăng nhập mới có thể không kích hoạt lại trong một phiên SSO đã được xác thực trước đó. Nếu mục tiêu là bắt người dùng xác thực lại hoặc nâng mức xác thực, cần kiểm chứng đúng cơ chế đó trên ứng dụng liên quan.

Các ca thử cần có:

- Người thuộc nhóm bắt buộc MFA đăng nhập mới, hoàn thành yếu tố đúng và truy cập tác vụ cho phép.
- Cùng người dùng nhưng chưa hoàn thành MFA không được tới tác vụ yêu cầu mức bảo đảm cao.
- Yếu tố cũ đã bị thay thế hoặc bị thu hồi không còn dùng được theo cơ chế tương ứng.
- Đường quên mật khẩu, mã khôi phục và đăng nhập qua IdP ngoài không tạo đường vòng trái với mục tiêu khắc phục.
- Tài khoản bị vô hiệu hóa không tạo phiên mới qua đăng nhập nội bộ lẫn broker/federation nằm trong phạm vi.

Khi kiểm tra chống brute force, dùng lượng thử có kiểm soát để xác minh chính sách và mở khóa theo quy trình; không biến kiểm thử thành một đợt khóa tài khoản diện rộng.

### 5.3. IdP ngoài và SAML

Nếu có liên kết IdP, xác minh danh tính sau broker bằng định danh ổn định cùng quan hệ liên kết, thay vì chỉ nhìn địa chỉ email hiển thị. Thử các trường hợp không được tự liên kết tài khoản và xác nhận role/attribute nhận từ IdP không mở rộng quyền ngoài thiết kế.

Với SAML, kiểm tra trên từng service provider đại diện: đăng nhập khởi tạo theo cách đang dùng, Entity ID, đích ACS, bên nhận assertion, thời hạn, chữ ký và ánh xạ thuộc tính. Nếu sự cố liên quan chứng thư ký SAML, phải chứng minh service provider đã sử dụng cấu hình tin cậy mới và từ chối hiện vật cũ thuộc diện bị loại bỏ. Không suy ra kết quả của SAML từ một ca đăng nhập OIDC thành công.

## 6. Kiểm tra hiện vật tồn tại trước khắc phục

Đây thường là khoảng trống lớn nhất trong xác minh. Hãy chia hiện vật thành hai tập: phát hành trước thay đổi và phát hành sau thay đổi. Tập thử trước thay đổi chỉ được giữ trong kho kiểm thử an toàn nếu việc giữ đó đã được cho phép; không đưa các giá trị thật vào tài liệu học tập hoặc log.

| Hiện vật | Câu hỏi cần kiểm chứng | Điểm quan sát |
| --- | --- | --- |
| Mật khẩu/credential đã bị lộ | Có tạo được phiên hoặc token mới nữa không? | Flow xác thực tương ứng |
| Phiên SSO | Phiên bị thu hồi có được tiếp tục sử dụng hoặc tạo SSO mới không? | Trình duyệt với cookie cũ |
| Phiên ứng dụng | Cookie phiên cục bộ còn cho phép tác vụ bảo vệ không? | Ứng dụng và backend của nó |
| Access token cũ | API chấp nhận hay từ chối theo mục tiêu khắc phục? | Từng loại bên xác thực token |
| Refresh token cũ | Có lấy được token mới sau thu hồi không? | Token endpoint qua client hợp lệ |
| Offline token | Quyền offline có được thu hồi đúng phạm vi không? | Phiên offline và luồng sử dụng thực tế |
| Client secret cũ | Service account có tiếp tục lấy token không? | Cơ chế xác thực client đang dùng |
| Assertion/phiên SAML | Service provider có giữ phiên hoặc tin chữ ký cũ không? | Service provider |

### 6.1. Logout không đồng nghĩa token cũ bị chặn ở mọi API

Một API chỉ xác minh JWT cục bộ có thể tiếp tục chấp nhận token chưa hết hạn nếu nó không kiểm tra trạng thái thu hồi bổ sung. Phải xác định cơ chế thực thi đang dùng: thời hạn ngắn, introspection, danh sách từ chối, phiên phía server, hoặc cơ chế riêng đã được tích hợp. Không coi thao tác logout trong Keycloak là bằng chứng thu hồi tức thời cho mọi loại client.

Tương tự, ứng dụng có thể duy trì phiên riêng sau SSO. Backchannel logout cần được kiểm chứng tại ứng dụng nhận yêu cầu; ghi nhận gửi thành công từ phía Keycloak chưa đủ để chứng minh cookie ứng dụng mất hiệu lực. Tài liệu [quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/) mô tả các cơ chế logout và phiên offline; hành vi của ứng dụng tích hợp vẫn cần thử trực tiếp.

Đối với offline access, đưa nó vào một nhóm thử riêng. Không suy ra hiệu lực thu hồi offline token chỉ từ việc phiên trình duyệt đã kết thúc.

### 6.2. Khóa ký và thông tin xác thực client

Sau thay đổi khóa ký, xác minh token mới dùng khóa đã được duyệt và được API chấp nhận. Với khóa được xác định là đã lộ, cần chứng minh các bên tin cậy không còn chấp nhận token ký bằng khóa đó theo kế hoạch xử lý, kể cả khi cache cũ còn tồn tại. Quay vòng khóa định kỳ và xử lý khóa bị lộ có yêu cầu khẩn cấp khác nhau; không kéo dài việc tin khóa bị lộ chỉ để tránh gián đoạn. Xem phần quản trị khóa trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Với client secret, kết quả chấp nhận secret cũ phụ thuộc chính sách chuyển tiếp đã chọn. Nếu mục tiêu của sự cố là vô hiệu hóa ngay secret bị lộ thì một cửa sổ cho phép cả hai secret khiến mục tiêu đó chưa đạt. Ghi rõ thời điểm hết chuyển tiếp và thử lại sau thời điểm này, thay vì chỉ kiểm tra secret mới hoạt động.

### 6.3. Không dùng một kết quả introspection thay cho kiểm thử tài nguyên

Introspection cung cấp trạng thái token ở endpoint tương ứng và cần client được phép gọi. Nó có ích khi đó là cơ chế xác thực mà API thực sự sử dụng. Tuy nhiên, phản hồi ở Keycloak không chứng minh API kiểm tra audience đúng, áp dụng role đúng hoặc từ chối token tại runtime. Quyết định cuối phải được quan sát ở tài nguyên được bảo vệ. Xem [mô tả introspection của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

## 7. Xác minh chính sách ở nơi ra quyết định cuối cùng

Một chính sách an ninh có ít nhất ba mắt xích:

```text
Nguồn cấp quyền -> thông tin được phát hành/tra cứu -> điểm thực thi trên tài nguyên
```

Ví dụ: membership trong group cấp client role; token mang role đó; API kiểm tra quyền và quan hệ với đối tượng dữ liệu. Kiểm tra riêng một mắt xích không chứng minh toàn chuỗi đúng.

### 7.1. Ma trận kiểm thử cho phép và từ chối

Giả sử hệ thống có hai tenant `north` và `south`, client `invoice-web` cùng API hóa đơn. Trong tenant `north`, người dùng `viewer` được xem, `approver` được duyệt; không ai được truy cập hóa đơn của tenant khác chỉ nhờ biết ID.

| Mã | Danh tính/hiện vật | Tài nguyên hoặc thao tác | Kết quả mong muốn |
| --- | --- | --- | --- |
| P01 | Viewer hợp lệ của north | Xem hóa đơn north | Thành công, đúng nội dung dữ liệu thử |
| P02 | Approver hợp lệ của north | Duyệt hóa đơn thử north | Thành công trên đối tượng thử có kiểm soát |
| N01 | Viewer hợp lệ của north | Duyệt hóa đơn north | Bị từ chối, không đổi trạng thái hóa đơn |
| N02 | Viewer của north | Xem hóa đơn south | Bị từ chối theo hợp đồng API, không rò dữ liệu |
| N03 | Token đúng chữ ký nhưng sai audience | Gọi API hóa đơn | Bị từ chối |
| N04 | Không có token | Gọi endpoint bảo vệ | Bị từ chối |
| N05 | Token hết hạn của tài khoản thử | Gọi endpoint bảo vệ | Bị từ chối |
| N06 | Người dùng đã bị gỡ quyền | Xin token mới rồi duyệt | Bị từ chối |
| N07 | Token trước khi gỡ quyền | Duyệt hóa đơn thử | Theo mục tiêu thu hồi đã định nghĩa; chưa chặn thì chưa đạt nếu yêu cầu thu hồi tức thời |
| N08 | Token từ realm không được API tin cậy | Gọi API hóa đơn | Bị từ chối |
| N09 | Người dùng thường | Gọi tác vụ quản trị | Bị từ chối |
| N10 | Credential đã bị vô hiệu hóa | Yêu cầu token mới | Bị từ chối |

HTTP `401` thường gắn với thiếu/sai thông tin xác thực, còn `403` thường gắn với không đủ quyền. Một số API chủ ý dùng `404` để che sự tồn tại tài nguyên. Bộ kiểm thử phải theo hợp đồng cụ thể; không chấp nhận mọi mã ngoài `200` là thành công vì `500` có thể là lỗi chứ không phải thực thi chính sách đúng.

Với thao tác ghi, kiểm tra cả trạng thái sau yêu cầu. Phản hồi báo lỗi nhưng giao dịch vẫn được áp dụng là thất bại an ninh. Với dữ liệu nhạy cảm, kiểm tra body và metadata trả về bằng công cụ kiểm thử an toàn; chỉ báo status sẽ không phát hiện một response lỗi có kèm nội dung cần bảo vệ.

### 7.2. Tenant là ranh giới phải thử bằng dữ liệu

Trong mô hình nhiều realm, thử token của realm khác tại API cần bảo vệ. Trong mô hình dùng chung realm, thử danh tính của tenant khác, thay ID đối tượng trong path/query/body và thay tenant context mà client có thể gửi.

Các kiểm tra quan trọng:

- Không chỉ dựa vào tham số tenant do người gọi tự khai báo.
- Không để một role cùng tên ở tenant khác mang lại quyền ngoài phạm vi.
- Không bỏ lọt endpoint danh sách, tìm kiếm, tải tệp, export hoặc tác vụ nền.
- Không nhầm việc ẩn nút trên giao diện với kiểm soát quyền phía server.
- Không để cache kết quả phân quyền hoặc cache dữ liệu dùng chung sai khóa tenant.

Đây là kiểm tra cho toàn hệ thống. Keycloak hỗ trợ danh tính và quyền, nhưng quan hệ giữa người dùng với bản ghi nghiệp vụ thường còn được thực thi ở API hoặc kho dữ liệu.

### 7.3. Nếu sử dụng Keycloak Authorization Services

Thực hiện đánh giá resource, scope, policy, permission và danh tính theo chính sách đã khắc phục. Chức năng đánh giá chính sách giúp kiểm tra quyết định trong Keycloak; sau đó cần gọi API thật với token/quyền tương ứng để chứng minh điểm thực thi sử dụng quyết định đó. Tham khảo [Evaluating and testing policies trong Authorization Services](https://www.keycloak.org/docs/latest/authorization_services/).

Nếu hệ thống không dùng Authorization Services, không tạo thêm lớp này chỉ để hoàn thành xác minh. Kiểm tra nơi hệ thống hiện tại thực thi quyền, ví dụ gateway, backend hoặc bộ máy chính sách ngoài.

## 8. Đo hiệu lực lan truyền và kiểm tra trạng thái cache

Sau một thay đổi, không chỉ hỏi kết quả cuối cùng mà còn hỏi mất bao lâu để kết quả đó có hiệu lực trên mọi điểm quan trọng.

Một phép đo có thể làm như sau:

1. Ghi lại thời điểm thay đổi được xác nhận tại nguồn quản trị.
2. Từ các điểm kiểm thử đại diện, gửi yêu cầu với danh tính/hiện vật thử theo nhịp đã thống nhất.
3. Ghi thời điểm mỗi điểm bắt đầu trả kết quả mong muốn.
4. Tiếp tục quan sát để phát hiện kết quả đảo ngược hoặc xen kẽ giữa các node.
5. Đối chiếu thời gian với giới hạn khắc phục của sự cố.

Có thể biểu diễn độ trễ hiệu lực của điểm thực thi `i`:

```text
DoTreHieuLuc(i) = ThoiDiemTuChoiDung(i) - ThoiDiemThayDoiTaiNguon
```

Công thức chỉ hữu ích khi đồng hồ được đồng bộ và ý nghĩa của các timestamp đã rõ. Nếu phép thử chạy mỗi 30 giây, kết quả đo còn có sai số do khoảng lấy mẫu; không báo độ chính xác tới mili giây.

Kiểm tra cả cache đang có dữ liệu và cache mới khởi tạo. Khởi động lại một API để ca thử đi qua chỉ chứng minh trạng thái sau restart; nó có thể che việc các instance chưa restart vẫn tin khóa hoặc quyền cũ. Nếu restart là biện pháp bắt buộc, phải theo dõi đầy đủ danh sách instance đã hoàn thành.

## 9. Thu thập bằng chứng có thể đối chiếu

Bằng chứng nên nối được thay đổi, ca thử và kết quả thực thi. Một bản ghi tối thiểu có thể là:

```yaml
incidentId: INC-EXAMPLE-204
verificationId: VERIFY-17
testCase: N02
executedAt: 2026-11-30T07:30:00Z
environment: production-canary
realm: customer
client: invoice-web
identityAlias: test-north-viewer
artifactClass: post-fix-access-token
resourceAlias: invoice-south-fixture
expectedDecision: DENY
observedDecision: DENY
expectedHttpStatus: 404
observedHttpStatus: 404
businessStateUnchanged: true
requestId: verify-17-n02
configurationChange: CHANGE-782
result: PASS
```

Đây là mẫu cấu trúc bằng chứng, không phải cấu hình Keycloak. Trong thực tế, dùng ID và trường mà hệ thống quan sát hỗ trợ; không giả định một header request ID tự động được ghi ở tất cả các tầng.

Không lưu password, OTP, client secret, cookie phiên, assertion hay toàn bộ token trong bản ghi này. Dùng alias hoặc định danh hiện vật được quản lý trong kho chứng cứ có kiểm soát. Dữ liệu cá nhân trong log cần được giới hạn theo mục đích xác minh và chính sách lưu trữ của tổ chức.

Để kết luận một ca thử đạt, nên nối được:

- Request từ công cụ kiểm thử.
- Sự kiện đăng nhập hoặc thay đổi quản trị liên quan, nếu có.
- Quyết định xác thực/phân quyền tại điểm thực thi.
- Trạng thái dữ liệu nghiệp vụ sau yêu cầu.

Không có log lỗi không phải bằng chứng đường tấn công bị chặn. Có thể chưa có yêu cầu đi qua, log đã bị tắt, hoặc đường xử lý khác không được quan sát.

## 10. Mở lại từng phần và theo dõi có điều kiện dừng

Sau khi các ca bắt buộc đạt, mở lại một phạm vi nhỏ, chẳng hạn một nhóm người dùng thử hoặc một nhóm client ít rủi ro. Canary phải đi qua các thành phần đại diện; nếu nó được định tuyến sang một đường đặc biệt, kết quả không thể đại diện cho toàn hệ thống.

Theo dõi tối thiểu:

| Tín hiệu | Ý nghĩa cần phân tích |
| --- | --- |
| Tỷ lệ đăng nhập thành công | Người dùng hợp lệ có phục hồi được không? |
| Lỗi token/refresh theo client | Có sai secret, issuer, khóa, vòng đời phiên hoặc clock skew? |
| Tỷ lệ từ chối MFA | Chính sách hiệu lực hay người dùng không hoàn tất được flow? |
| API 401/403 và quyết định DENY | Có phải kết quả chặn mong muốn hay lỗi cấu hình ảnh hưởng diện rộng? |
| Tác vụ quản trị bất thường | Có tiếp tục xuất hiện thay đổi ngoài danh sách đã duyệt? |
| Độ trễ và lỗi phụ thuộc | Việc khắc phục có làm suy giảm khả năng phục vụ? |
| Vi phạm ranh giới tenant | Chỉ một ca xác nhận cũng có thể chặn mở rộng phạm vi |

Một mức tăng `403` sau khi thu hẹp quyền có thể là tín hiệu chính sách đang hoạt động hoặc là việc chặn nhầm nghiệp vụ. Phân loại theo client, danh tính thử và thao tác; chỉ nhìn tổng số request sẽ khó phân biệt.

Cửa sổ theo dõi cần bao phủ các hành vi liên quan, ví dụ refresh, tái đăng nhập, đổi node và hết cache. Không mặc định rằng mười phút không có cảnh báo đủ bao phủ một token hoặc cache sống nhiều giờ. Khi không thể chờ toàn bộ chu kỳ trong giai đoạn mở lại đầu tiên, ghi rõ phần chưa được chứng minh và tiếp tục hạn chế phạm vi tương ứng.

### 10.1. Dừng và rollback như thế nào?

Khi phát hiện ca thất bại nghiêm trọng, đưa phạm vi liên quan về trạng thái đã định trước: tạm ngừng client, hạn chế endpoint, giảm lưu lượng hoặc cách ly thành phần. Chọn hành động phù hợp với kế hoạch sự cố và quyền vận hành đã có.

Rollback phục hồi dịch vụ không được tự động khôi phục credential đã lộ, khóa đã bị nghi xâm phạm hoặc chính sách mở rộng quyền sai. Cần phân biệt rollback phiên bản ứng dụng với hoàn tác một biện pháp ngăn chặn. Mọi đề xuất hoàn tác phải được đánh giá lại theo mục tiêu loại bỏ sự cố.

## 11. Tình huống thực hành: đã gỡ quyền nhưng API vẫn cho phép

### Bối cảnh

Trong realm `customer`, tài khoản thử `north-viewer` từng bị thêm nhầm vào group `finance-approvers`. API hóa đơn xác thực JWT cục bộ và cache khóa công khai. Sau khi gỡ group membership và kết thúc phiên SSO, nhóm vận hành xác minh người dùng đăng nhập mới không còn role duyệt hóa đơn.

Nếu dừng ở đây, việc xác minh còn thiếu. Token phát hành trước khắc phục có thể vẫn chứa role cũ và còn thời hạn. Phiên ứng dụng cũng có thể chưa kết thúc.

### Bộ thử cần thực hiện

| Bước | Phép thử | Điều cần rút ra |
| --- | --- | --- |
| 1 | Đăng nhập mới, xem hóa đơn thử của north | Nghiệp vụ xem hợp lệ vẫn hoạt động |
| 2 | Token mới gọi thao tác duyệt hóa đơn thử | Quyền mới không còn cho phép duyệt |
| 3 | Token cũ gọi thao tác duyệt | Đánh giá trực tiếp nguy cơ quyền đã phát hành |
| 4 | Refresh token thuộc phiên bị thu hồi xin token mới | Xác minh thu hồi tại đường cấp token |
| 5 | Cookie ứng dụng cũ truy cập tác vụ duyệt | Xác minh phiên cục bộ của ứng dụng |
| 6 | Danh tính north truy cập hóa đơn thử của south | Xác minh ranh giới tenant vẫn giữ nguyên |
| 7 | Lặp lại qua các nhóm instance API | Phát hiện cấu hình hoặc cache không đồng nhất |

### Diễn giải kết quả

Giả sử bước 2 đạt nhưng bước 3 vẫn duyệt được. Kết luận phù hợp là cấu hình cấp quyền mới đã đúng, còn mục tiêu vô hiệu hóa quyền cũ tại API chưa đạt. Không kết luận rằng Keycloak không gỡ role; token cũ phản ánh trạng thái tại thời điểm phát hành và API đang quyết định theo token đó.

Nếu kế hoạch sự cố yêu cầu chặn ngay mọi quyền duyệt cấp sai, cần áp dụng cơ chế ngăn chặn được hệ thống hỗ trợ ở điểm thực thi, rồi thử lại trên mọi nhóm API liên quan. Nếu tổ chức chấp nhận một cửa sổ tồn tại có giới hạn trong một tình huống khác, quyết định chấp nhận phải ghi rõ phạm vi, hạn cuối và biện pháp hạn chế đi kèm. Không mặc định có chấp nhận rủi ro chỉ vì token sắp hết hạn.

Nếu chỉ một node vẫn cho phép, ưu tiên kiểm tra độ đồng nhất triển khai và cache tại node đó. Nếu mọi node đều cho phép, xem lại thiết kế thu hồi và điều kiện quyết định ở API.

## 12. Điều kiện hoàn tất xác minh

Một gói xác minh đủ để ra quyết định nên có:

- Phạm vi realm, client, tenant, điểm thực thi và phiên bản cấu hình đã chốt.
- Liên kết từ từng biện pháp khắc phục tới các ca kiểm thử tương ứng.
- Kết quả giao dịch hợp lệ và kết quả từ chối, gồm đường tấn công ban đầu trong hình thức thử an toàn.
- Kết quả cho cả hiện vật cũ và mới, có ghi rõ giới hạn về phiên/token/cache.
- Bằng chứng từ tài nguyên nghiệp vụ, không chỉ từ Admin Console hoặc payload token.
- Trạng thái các node/ứng dụng đại diện và các phần chưa thể kiểm tra.
- Kết quả theo dõi sau mở lại, điều kiện dừng và người chịu trách nhiệm quyết định.

Có thể dùng bảng quyết định ngắn:

| Tình trạng bằng chứng | Quyết định phù hợp |
| --- | --- |
| Chức năng và chính sách đạt, quan sát ổn định trong phạm vi đã định | Mở lại phạm vi đã được phê duyệt |
| Một nhóm client đạt, nhóm khác chưa được xác minh | Chỉ mở lại nhóm đã đạt nếu ranh giới vận hành cho phép |
| Lỗi đăng nhập diện rộng nhưng chưa có dấu hiệu vượt quyền | Giữ hạn chế và tiếp tục xử lý phục hồi |
| Có vượt quyền, xuyên tenant hoặc credential bị lộ còn hiệu lực trái mục tiêu | Dừng mở rộng, tiếp tục ngăn chặn và khắc phục |
| Thiếu bằng chứng ở đường rủi ro trọng yếu | Giữ trạng thái chưa xác minh cho phần đó |

Kết quả cần diễn đạt cụ thể, chẳng hạn: “Đã xác minh đăng nhập OIDC và quyền API hóa đơn cho hai tenant trên các nhóm instance A/B; offline access của client batch chưa được mở lại vì chưa hoàn tất kiểm thử thu hồi.” Cách ghi này giúp người vận hành hiểu chính xác phần nào đã được chứng minh và phần nào vẫn cần tiếp tục xử lý.
