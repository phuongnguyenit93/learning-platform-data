# Giới hạn dùng client credentials trong ứng dụng công khai

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, sau đó tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào giới hạn của **Client Credentials Grant** khi dùng với ứng dụng công khai (public client), chẳng hạn SPA chạy trong browser hoặc ứng dụng mobile được phân phối cho nhiều người dùng. Điểm cốt lõi là grant này dành cho confidential client có thể xác thực chính nó với authorization server. Mã nguồn và dữ liệu được phân phối tới thiết bị của người dùng không thể giữ một bí mật dùng chung ở mức đáng tin cậy.

Cần phân biệt:

- **Ứng dụng hướng tới công chúng:** website hoặc dịch vụ mà nhiều người có thể truy cập. Nó vẫn có thể có backend confidential client.
- **Public client:** phần mềm chạy trong môi trường mà chủ ứng dụng không thể bảo vệ một client credential dùng chung, ví dụ SPA hoặc native app cài trên thiết bị người dùng.
- **Confidential client:** thành phần có môi trường thực thi do tổ chức kiểm soát và có khả năng bảo vệ credential, ví dụ backend hoặc workload server-side.

Một website bán hàng có thể là sản phẩm công khai nhưng backend của nó vẫn là confidential client. Ngược lại, một SPA nội bộ vẫn là public client nếu mã chạy hoàn toàn trong browser và người dùng có thể kiểm tra, sửa đổi hoặc trích xuất dữ liệu được đóng gói.

Sau bài học, người học có thể:

- Giải thích Client Credentials Grant và vì sao chỉ phù hợp với confidential client.
- Phân biệt danh tính của ứng dụng/workload với danh tính và quyền của người dùng cuối.
- Nhận diện rủi ro khi nhúng client secret hoặc private key dùng chung vào SPA, mobile hay desktop app.
- Chọn kiến trúc backend, BFF, workload identity hoặc user-delegated flow phù hợp.
- Giới hạn scope, audience, tenant và thời hạn của access token.
- Phân tích lỗi confused deputy khi backend dùng quyền ứng dụng thay cho quyền của người dùng.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát; không gắn với Java, Spring Security hay framework cụ thể.

## 2. Client Credentials Grant là gì?

Client Credentials Grant là OAuth 2.0 grant trong đó client yêu cầu access token bằng danh tính và quyền của chính client. Không có người dùng cuối tham gia vào giao dịch cấp token. Authorization server xác thực client theo phương thức đã đăng ký rồi quyết định cấp token cho resource/audience và scope được phép.

Grant này thường dùng cho:

- Một service gọi API của service khác.
- Worker hoặc batch job truy cập tài nguyên nội bộ.
- Scheduled task đồng bộ dữ liệu.
- Backend xử lý tác vụ nền không gắn với một phiên người dùng cụ thể.
- Một integration server-side được quản trị và cấp quyền rõ ràng.

Ví dụ: dịch vụ invoice-worker định kỳ lấy danh sách hóa đơn cần xử lý từ billing-api. Nó cần quyền của workload invoice-worker, không cần giả làm một người dùng cụ thể.

Client Credentials Grant không thực hiện đăng nhập người dùng, không chuyển người dùng tới authorization endpoint, không dùng redirect URI và không tạo ID token. Kết quả chính là access token đại diện cho client theo chính sách của authorization server.

## 3. Luồng Client Credentials

Client confidential xác thực với token endpoint bằng phương thức đã đăng ký, rồi yêu cầu token:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Authorization: Basic BASE64(client_id:client_secret)
    Content-Type: application/x-www-form-urlencoded

    grant_type=client_credentials
    &scope=reports.read

Authorization server:

1. Xác định client registration.
2. Xác thực client bằng client authentication method đã đăng ký.
3. Kiểm tra grant client_credentials có được bật cho client hay không.
4. Kiểm tra scope và resource/audience được yêu cầu có nằm trong quyền client được cấp hay không.
5. Phát hành access token theo policy.

Client sau đó gọi API bằng token:

    GET /v1/reports
    Host: reports-api.example.com
    Authorization: Bearer ACCESS_TOKEN

Token request thực tế có thể dùng client_secret_basic, private_key_jwt hoặc mTLS tùy cấu hình. Ví dụ trên chỉ minh họa một phương thức; client phải tuân thủ chính xác phương thức trong registration.

### 3.1. Token đại diện cho ai?

Access token từ Client Credentials đại diện cho client/workload đã được xác thực. Nó không chứng minh một người dùng đã đăng nhập và không tự mang quyền của người dùng cuối.

Tùy profile, access token có thể có các claim như client_id, sub, scope, aud, iss, exp hoặc claim riêng của authorization server. Không giả định mọi server phát hành cùng một tập claim hoặc luôn dùng sub theo một cách. Resource server phải xác minh token theo profile và hợp đồng đã thống nhất.

Ví dụ khái niệm:

    {
      "iss": "https://as.example.com",
      "sub": "invoice-worker",
      "client_id": "invoice-worker",
      "aud": "billing-api",
      "scope": "invoices.read invoices.process",
      "exp": 1796385600
    }

Ví dụ này mô tả token cho workload invoice-worker. Nó không có nghĩa người dùng Alice đã cấp quyền hoặc Alice là người thực hiện tác vụ.

### 3.2. Grant này không tạo user session

Client Credentials không tạo phiên đăng nhập cho người dùng, không xác minh mật khẩu người dùng và không tạo ID token OIDC. Không dùng token này để đăng nhập người dùng vào giao diện, điền hồ sơ cá nhân hoặc xác định người đang thao tác.

Nếu một API cần biết người dùng nào đã khởi tạo hành động, cần một cơ chế delegated authorization phù hợp hoặc một mô hình audit context đáng tin cậy. Không suy ra user identity từ client_id.

## 4. Vì sao public client không nên dùng Client Credentials?

OAuth 2.0 quy định Client Credentials Grant chỉ được dùng bởi confidential client. Lý do là authorization server cần xác thực client, trong khi public client không thể bảo vệ một credential dùng chung khỏi người có quyền kiểm tra phần mềm hoặc thiết bị chạy phần mềm đó.

Một SPA được tải xuống browser của người dùng. Người dùng có thể xem JavaScript bundle, source map, network request và bộ nhớ runtime. Một ứng dụng mobile hoặc desktop được cài trên thiết bị người dùng cũng có thể bị phân tích, debug, unpack hoặc chạy trong môi trường đã bị can thiệp.

Nếu nhúng client secret vào ứng dụng:

- Secret có thể bị trích xuất khỏi bundle, package hoặc binary.
- Người dùng có thể quan sát secret trong memory hoặc request.
- Kẻ tấn công có thể tự động hóa việc trích xuất từ nhiều bản cài đặt.
- Một secret dùng chung bị lộ sẽ ảnh hưởng mọi người dùng và mọi thiết bị dùng cùng client registration.
- Xoay vòng secret có thể buộc phải phát hành lại ứng dụng hoặc vẫn không ngăn được bản cũ tiếp tục sử dụng secret nếu server chưa vô hiệu hóa.

Đặt secret trong biến môi trường lúc build, mã hóa chuỗi, obfuscate, minify hoặc đổi tên biến không biến nó thành bí mật. Nếu ứng dụng phải giải mã hoặc sử dụng credential trên thiết bị người dùng, kẻ có quyền kiểm soát thiết bị có thể tìm cách lấy hoặc sử dụng credential đó.

client_id không phải bí mật và không cần được che giấu. Việc biết client ID không tương đương với quyền xác thực client. Rủi ro nằm ở việc một public client được cấp credential hoặc quyền server-side mà mọi bản cài đặt đều có thể dùng.

## 5. Public-facing application không đồng nghĩa public client

Tên gọi dễ gây nhầm: một sản phẩm có thể phục vụ công chúng nhưng vẫn có backend confidential client.

| Thành phần | Phân loại thường gặp | Có thể giữ credential server-side? |
|---|---|---|
| JavaScript SPA trong browser | Public client | Không thể bảo vệ secret dùng chung |
| Native mobile app phân phối qua store | Public client | Không thể bảo vệ secret dùng chung được nhúng trong app |
| Desktop app cài trên máy người dùng | Public client | Không thể bảo vệ secret dùng chung được nhúng trong app |
| Backend của website | Confidential client | Có thể, nếu môi trường và quyền truy cập được kiểm soát |
| BFF phục vụ SPA | Confidential client | Có thể, nếu credential được giữ phía server |
| Worker hoặc service trong môi trường quản trị | Confidential client/workload | Có thể dùng workload identity, key hoặc secret được quản lý |

Ví dụ một trang thương mại điện tử có giao diện công khai và backend riêng. Giao diện browser không được giữ client secret. Backend có thể xác thực với authorization server bằng credential server-side để gọi API nội bộ trong các tác vụ thực sự thuộc quyền của backend.

Không được lấy việc backend có client credential làm lý do cho phép browser yêu cầu backend thực hiện bất kỳ thao tác nào bằng toàn bộ quyền của service. Backend vẫn phải xác thực phiên người dùng, kiểm tra quyền trên từng đối tượng và giới hạn hành động theo ngữ cảnh người dùng.

## 6. Rủi ro khi nhúng credential vào SPA hoặc ứng dụng mobile

### 6.1. Trích xuất credential

Credential tĩnh trong JavaScript, file cấu hình, resource bundle hoặc mobile binary có thể bị tìm thấy bằng cách tải ứng dụng, giải nén package, kiểm tra source map, phân tích strings hoặc quan sát request.

Kẻ tấn công không cần phá thuật toán mã hóa. Nếu ứng dụng phải dùng secret để tạo request, secret hoặc khả năng sử dụng secret có thể bị quan sát trên thiết bị do người dùng kiểm soát.

### 6.2. Mạo danh toàn bộ bản cài đặt

Nếu mọi bản cài đặt chia sẻ một client secret, kẻ tấn công lấy được secret có thể gửi token request trực tiếp tới authorization server mà không cần chạy ứng dụng chính thức. Authorization server không thể phân biệt bản cài đặt hợp lệ với script của kẻ tấn công chỉ dựa trên secret đã bị sao chép.

### 6.3. Quyền quá rộng

Client Credentials thường cấp quyền theo workload. Nếu client registration có scope như users.read, payments.write hoặc quyền quản trị rộng, bất kỳ ai lấy được credential đều có thể dùng quyền đó trong phạm vi token và policy.

Một token đại diện cho service có thể có quyền truy cập dữ liệu của nhiều người hoặc nhiều tenant. Việc token không gắn với user không làm nó ít rủi ro; đôi khi phạm vi ảnh hưởng còn lớn hơn token của một người dùng.

### 6.4. Rò rỉ qua hệ thống quan sát

Credential và token có thể bị lộ qua:

- JavaScript console, debug log hoặc mobile crash report.
- URL, query string, source map hoặc file cấu hình.
- Proxy log, request capture, tracing và telemetry.
- CI/CD artifact, container image hoặc repository.
- Screenshot, ticket hỗ trợ hoặc tài liệu triển khai.

Không ghi client secret, private key, client assertion hoặc access token nguyên vẹn vào log. Redact trường nhạy cảm tại nhiều lớp và giới hạn quyền truy cập hệ thống quan sát.

## 7. Kiến trúc phù hợp cho ứng dụng công khai

### 7.1. SPA dùng Authorization Code với PKCE

Khi SPA cần gọi API thay mặt người dùng đã đăng nhập, lựa chọn thông thường là Authorization Code Flow với PKCE:

1. SPA tạo code_verifier ngẫu nhiên và code_challenge S256.
2. Browser chuyển người dùng tới authorization endpoint.
3. Người dùng xác thực tại OpenID Provider/authorization server và cấp consent nếu cần.
4. Client nhận authorization code tại redirect URI.
5. SPA đổi code với code_verifier; public client không gửi client secret.
6. Authorization server xác minh PKCE và cấp access token theo quyền được người dùng/authorization policy cho phép.
7. SPA gọi API bằng access token đúng audience.

PKCE bảo vệ authorization code khỏi bị bên khác đổi nếu họ không có verifier. PKCE không biến SPA thành confidential client và không tạo ra client secret. Nó là cơ chế bảo vệ authorization code flow cho public client.

ID token, nếu có OIDC scope openid, được dùng để RP xác minh đăng nhập. Access token được dùng để gọi API. Không dùng ID token làm access token.

### 7.2. BFF giữ token ở phía server

Một kiến trúc BFF có thể:

- Giữ client credential và token ở server.
- Thực hiện OIDC Authorization Code Flow và PKCE theo cấu hình phù hợp.
- Tạo phiên ứng dụng riêng cho browser bằng cookie bảo mật.
- Không trả refresh token hoặc client secret xuống JavaScript.
- Kiểm tra quyền người dùng trước mỗi hành động nhạy cảm.
- Gọi API phía sau bằng delegated access token hoặc service token tùy đúng mục đích.

Browser gửi cookie phiên tới BFF; BFF xác định người dùng từ session store. Nếu BFF dùng Client Credentials để gọi một API, API sẽ thấy danh tính service chứ không tự biết người dùng. BFF phải kiểm tra quyền người dùng trước khi dùng quyền service và ghi nhận audit context phù hợp.

### 7.3. Mobile/native dùng public-client flow

Ứng dụng native thường dùng external user-agent và Authorization Code Flow với PKCE. Không nhúng client secret dùng chung vào binary.

Nếu sản phẩm cần nhận diện từng thiết bị, có thể thiết kế quy trình enrollment riêng với khóa riêng cho từng cài đặt, secure hardware-backed storage hoặc device attestation khi nền tảng hỗ trợ. Đây là mô hình device identity và cần đánh giá trust, recovery, mất thiết bị và thu hồi. Nó không làm cho một secret dùng chung trong ứng dụng trở nên an toàn và cũng không tự chứng minh người dùng có quyền truy cập dữ liệu.

## 8. Khi nào Client Credentials là lựa chọn phù hợp?

Client Credentials phù hợp khi mọi điều kiện chính sau được đáp ứng:

- Tác vụ là giữa workload/service với resource server, không cần đại diện cho người dùng đang tương tác.
- Client chạy trong môi trường do tổ chức quản lý và có thể bảo vệ credential.
- Client được đăng ký riêng, có chủ sở hữu và mục đích rõ ràng.
- Scope và audience giới hạn đúng API và thao tác cần thiết.
- Token có thời hạn phù hợp và credential có quy trình rotation/revocation.
- Resource server hiểu token đại diện cho client và áp dụng policy tương ứng.

Ví dụ phù hợp:

| Tác vụ | Lý do |
|---|---|
| Worker đêm đọc dữ liệu tổng hợp từ reporting API | Tác vụ nền do workload sở hữu, không đại diện user đang đăng nhập |
| Service A gửi sự kiện tới Service B | Danh tính service và quyền gọi API được quản trị riêng |
| Backend đồng bộ catalog từ đối tác | Integration server-side có credential được quản lý |
| Job sao lưu gọi storage API | Workload có scope riêng và quyền truy cập giới hạn |

Không phù hợp:

| Tác vụ | Lý do |
|---|---|
| SPA gọi token endpoint bằng client secret nhúng trong JavaScript | Secret có thể bị trích xuất từ browser |
| Mobile app dùng một client secret chung cho mọi bản cài đặt | Một thiết bị bị phân tích có thể làm lộ credential của toàn bộ ứng dụng |
| Desktop app lưu secret trong file cấu hình cài cùng ứng dụng | Người dùng kiểm soát máy có thể đọc file hoặc quan sát runtime |
| Backend dùng service token để bỏ qua quyền của người dùng | API chỉ thấy service principal và có thể thực hiện thao tác vượt quyền user |
| Dùng client credentials để tạo user session hoặc ID token | Grant không thực hiện user authentication và không đại diện user |

## 9. Client Credentials không thay thế delegated authorization

Hãy phân biệt hai câu hỏi:

- **Application permission:** service này được phép làm gì với API?
- **Delegated user permission:** người dùng cụ thể đã đăng nhập được phép làm gì, và client đang hành động thay mặt người dùng nào?

Client Credentials trả lời câu hỏi thứ nhất. Nó không tự trả lời câu hỏi thứ hai.

Nếu một người dùng đang mở trang và yêu cầu xem hóa đơn của họ, backend không nên chỉ dùng token invoice-service có quyền đọc mọi hóa đơn rồi tin user_id do browser gửi lên. Backend phải xác thực phiên người dùng, kiểm tra quyền truy cập hóa đơn đó và dùng token delegated phù hợp nếu API phía sau cần danh tính user.

Các lựa chọn có thể gồm:

- Authorization Code Flow với PKCE để lấy token delegated cho client public.
- BFF thực hiện Authorization Code Flow và giữ token ở server.
- OAuth 2.0 Token Exchange (RFC 8693) hoặc cơ chế on-behalf-of theo nền tảng, nếu authorization server hỗ trợ, để đổi token đầu vào thành token có audience/actor phù hợp.
- Một API gateway hoặc backend kiểm tra user authorization trước khi gọi downstream bằng service identity, đồng thời truyền context đã xác minh theo hợp đồng nội bộ đáng tin cậy.

Không tự tạo header X-User-Id từ dữ liệu client gửi rồi coi đó là bằng chứng user đã xác thực. Nếu truyền user context giữa các service, phải có cơ chế xác thực nguồn gửi, tính toàn vẹn, ranh giới tin cậy và quy tắc chống giả mạo.

## 10. Nguy cơ confused deputy

Confused deputy xảy ra khi một thành phần có quyền mạnh hơn người yêu cầu bị dụ sử dụng quyền của chính nó để thực hiện hành động mà người yêu cầu không được phép.

Ví dụ:

1. Backend portal-api có client credentials với scope documents.read.all.
2. Browser gửi request GET /documents/other-user-document kèm cookie phiên của Alice.
3. Backend dùng service token gọi document API.
4. Backend không kiểm tra quyền sở hữu document theo Alice.
5. Document API thấy token hợp lệ của portal-api và trả dữ liệu.

Kết quả: backend đã dùng quyền service rộng để vượt qua giới hạn của Alice.

Biện pháp:

- Xác thực user session độc lập với service identity.
- Kiểm tra object-level authorization tại backend trước khi gọi downstream.
- Giữ tenant và user context từ nguồn đã xác minh, không lấy trực tiếp từ tham số không tin cậy.
- Nếu API cần tự kiểm tra user, dùng delegated token hoặc token exchange được cấu hình đúng.
- Chỉ cấp service scope tối thiểu cần thiết; tránh quyền đọc/ghi toàn hệ thống nếu tác vụ chỉ cần một phần.
- Audit cả service principal và user context đã được xác minh khi một thao tác được thực hiện thay mặt user.

## 11. Giới hạn scope, audience và tenant

Một client credential bị lộ có thể gây ảnh hưởng lớn nếu token có scope rộng hoặc dùng được ở nhiều API.

### 11.1. Scope tối thiểu

Chỉ yêu cầu scope cần cho tác vụ. Ví dụ, worker chỉ đọc báo cáo nên dùng reports.read, không xin reports.write hoặc admin. Authorization server cần giới hạn scope được cấp theo client registration và policy, không mặc định cấp mọi scope client yêu cầu.

Scope không thay thế authorization chi tiết. Resource server vẫn cần kiểm tra quyền trên đối tượng, trạng thái tài nguyên và tenant context.

### 11.2. Audience/resource giới hạn

Token nên được cấp cho đúng resource server. Nếu authorization server hỗ trợ Resource Indicators (RFC 8707), client có thể chỉ định resource theo quy tắc đã cấu hình; một số hệ thống dùng tham số audience riêng. Client và server phải thống nhất cơ chế cụ thể.

Không dùng một token audience rộng cho nhiều API nếu không cần. Resource server phải từ chối token có audience không dành cho mình.

### 11.3. Tenant context

Một service token không tự chứng minh workload có quyền trong mọi tenant. Nếu workload hoạt động cho nhiều tenant:

- Xác định tenant theo quan hệ và policy được quản trị.
- Không tin tenant_id do browser hoặc caller không tin cậy tự gửi.
- Ràng buộc tenant với resource, scope hoặc authorization context theo mô hình hệ thống.
- Kiểm tra tenant ở từng API và từng đối tượng.
- Không chia sẻ cache kết quả authorization giữa tenant nếu khóa cache không chứa tenant context.

Nếu authorization server cấp token riêng theo tenant, phải xác minh claim/metadata tenant theo trust contract. Không tự suy ra tenant từ email domain hoặc tên client.

## 12. Xác thực client confidential

Một workload dùng Client Credentials cần phương thức xác thực client phù hợp:

| Phương thức | Mô tả | Điểm cần bảo vệ |
|---|---|---|
| client_secret_basic | Client gửi ID và secret qua HTTP Basic trên TLS | Secret storage, rotation, không log header |
| private_key_jwt | Client ký assertion bằng private key, server xác minh public key | Key custody, audience, thời hạn, jti và chống replay |
| tls_client_auth | Client xác thực bằng chứng thư TLS | Phát hành, lưu trữ, gia hạn và thu hồi certificate |
| Workload identity federation | Authorization server tin cậy identity assertion từ môi trường/workload đã cấu hình | Trust policy, issuer, audience, subject và ranh giới môi trường |

Ưu tiên credential ngắn hạn hoặc workload identity khi nền tảng hỗ trợ. Nếu dùng client secret tĩnh, lưu trong secret manager, giới hạn quyền đọc, xoay vòng và thu hồi khi nghi ngờ bị lộ.

Không chia sẻ cùng một credential giữa development, staging và production. Mỗi workload nên có client registration và quyền riêng để giảm phạm vi ảnh hưởng.

## 13. Vòng đời access token và credential

Access token từ Client Credentials thường có thời hạn tương đối ngắn. Khi token hết hạn, confidential client có thể xác thực lại và yêu cầu token mới theo grant đã được cấp.

Với grant này, authorization server thường không cấp refresh token; RFC 6749 nêu refresh token không nên được bao gồm trong response của Client Credentials Grant. Client cần tuân theo hành vi và policy của authorization server, không giả định có refresh token.

Thực hành:

- Chỉ lưu access token trong memory hoặc kho server-side được bảo vệ, tùy môi trường.
- Cache token theo client, audience/resource và tập scope; không dùng chung token rộng cho tác vụ có quyền khác nhau.
- Làm mới token trước khi hết hạn với khoảng đệm nhỏ, tránh gửi request bằng token đã hết hạn.
- Tránh nhiều worker cùng refresh/request token không cần thiết bằng cơ chế single-flight hoặc cache coordination.
- Xóa token khỏi cache khi client bị vô hiệu hóa hoặc credential bị thu hồi.
- Resource server xác minh JWT theo profile hoặc introspect opaque token theo hợp đồng.
- Với JWT bearer token đã phát hành, thu hồi có thể không có hiệu lực tức thời nếu resource server chỉ kiểm tra chữ ký và exp; cân nhắc thời hạn ngắn, introspection, denylist hoặc sender-constrained token tùy nhu cầu.

Không log access token hoặc client assertion. Token là credential có thể bị sử dụng lại nếu bị đánh cắp.

## 14. Mô hình kiến trúc tham khảo

### 14.1. SPA và backend

    Browser / SPA
        |
        | OIDC Authorization Code + PKCE
        v
    Authorization server
        |
        | delegated access token
        v
    Browser hoặc BFF
        |
        | user session / authorization context
        v
    Application backend
        |
        | kiểm tra user + object + tenant policy
        |
        | nếu cần: delegated token hoặc service token
        v
    Resource API

SPA không giữ client secret. Backend chỉ dùng service token cho tác vụ thuộc quyền service và phải kiểm tra user authorization nếu request bắt nguồn từ người dùng.

### 14.2. Service-to-service

    Scheduled worker
        |
        | client authentication
        | grant_type=client_credentials
        v
    Authorization server
        |
        | access token: aud=reporting-api
        | scope=reports.read
        v
    Reporting API

Trong mô hình này không có browser hoặc người dùng cuối. Token đại diện cho scheduled worker. Reporting API áp dụng policy dành cho workload đó.

### 14.3. Mobile app với backend

    Mobile app -- Authorization Code + PKCE --> Authorization server
        |
        | delegated access token hoặc phiên app
        v
    Application backend
        |
        | kiểm tra user authorization
        | workload credential chỉ dùng cho tác vụ service riêng
        v
    Downstream API

Không nhúng client secret dùng chung vào mobile app. Nếu cần nhận diện thiết bị, thiết kế device enrollment riêng và không nhầm device identity với user authorization.

## 15. Các sai lầm thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
|---|---|---|
| Nhúng client secret vào SPA/mobile | Secret bị trích xuất, mạo danh client | Dùng public-client flow với PKCE hoặc BFF |
| Dùng Client Credentials để đăng nhập user | Không có user authentication; token đại diện client | Dùng OIDC Authorization Code Flow |
| Dùng service token để thay quyền user | Confused deputy và truy cập chéo người dùng | Kiểm tra user/object policy hoặc dùng delegated token |
| Cấp scope quá rộng | Credential bị lộ có phạm vi ảnh hưởng lớn | Scope tối thiểu và audience giới hạn |
| Dùng một client registration cho mọi workload | Khó thu hồi riêng, tăng blast radius | Tách client identity theo workload/môi trường |
| Cho browser tự gửi user_id/tenant_id để backend dùng service token | Caller có thể giả mạo ngữ cảnh | Lấy context từ session/token đã xác minh và kiểm tra quyền |
| Nghĩ CORS có thể bảo vệ client secret | CORS không che giấu mã hoặc credential đã tải xuống browser | Không đưa secret vào public client |
| Obfuscate hoặc mã hóa secret trong app rồi coi là an toàn | Credential vẫn có thể bị trích xuất hoặc sử dụng tại runtime | Giữ credential ở backend hoặc dùng identity riêng cho workload |
| Không giới hạn audience | Token bị dùng ở API khác nếu API chấp nhận sai | Resource server kiểm tra aud |
| Không có rotation/revocation | Secret bị lộ có thể dùng lâu dài | Quy trình rotation, disable client và giám sát |

## 16. Checklist quyết định có dùng Client Credentials hay không

- [ ] Tác vụ có thực sự là service-to-service, không đại diện một user đang tương tác?
- [ ] Client chạy trong môi trường do tổ chức kiểm soát?
- [ ] Có thể bảo vệ client credential bằng secret manager, KMS/HSM, mTLS hoặc workload identity?
- [ ] Client registration được tạo riêng cho workload và môi trường?
- [ ] Grant client_credentials được bật rõ ràng cho client?
- [ ] Scope chỉ gồm quyền cần thiết?
- [ ] Audience/resource được giới hạn cho API đích?
- [ ] Resource server hiểu token đại diện cho client, không nhầm với user?
- [ ] Nếu request bắt nguồn từ user, backend kiểm tra quyền user và quyền trên đối tượng?
- [ ] Tenant context được lấy từ nguồn tin cậy và kiểm tra ở API?
- [ ] Token có thời hạn hợp lý và cache đúng theo scope/audience?
- [ ] Có rotation, revocation, giám sát và xử lý sự cố khi credential bị lộ?
- [ ] Không có client secret hoặc private key dùng chung trong SPA/mobile/desktop package?

Nếu không đáp ứng điều kiện confidential client, không dùng Client Credentials trong phần mềm phân phối cho người dùng. Chọn public-client flow với PKCE hoặc chuyển tác vụ service-side tới backend được quản trị.

## 17. Bài tập thực hành

1. Một SPA cần đọc hồ sơ người dùng đã đăng nhập. Giải thích vì sao Client Credentials không phù hợp và đề xuất flow thay thế.
2. Một mobile app chứa client_secret trong binary. Mô tả các bước kẻ tấn công có thể dùng để trích xuất và lạm dụng secret.
3. Một backend có service token documents.read.all và nhận document_id từ browser. Thiết kế kiểm tra để Alice không thể đọc tài liệu của Bob.
4. Một scheduled worker đọc báo cáo cho một tenant. Xác định client identity, audience, scope và cách ràng buộc tenant.
5. Phân biệt access token đại diện service với delegated access token đại diện quyền người dùng.
6. Một nhóm muốn dùng cùng client registration cho staging và production. Phân tích rủi ro và đề xuất cách tách môi trường.
7. Authorization server cấp token opaque thay vì JWT cho Client Credentials. Resource server cần xác minh token theo cách nào?
8. Credential của một workload bị lộ. Liệt kê hành động disable client, rotate credential, thu hồi token, điều tra log và giảm blast radius.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Client Credentials Grant | Grant cấp access token dựa trên danh tính của client |
| Public client | Client không thể bảo vệ credential dùng chung |
| Confidential client | Client có khả năng bảo vệ credential trong môi trường được kiểm soát |
| Workload identity | Danh tính của service, job hoặc workload |
| Client authentication | Xác minh client với authorization server |
| Delegated authorization | Quyền client hành động thay mặt người dùng |
| BFF | Backend for Frontend, giữ token/credential ở phía server |
| PKCE | Cơ chế ràng buộc authorization code với code_verifier |
| Scope | Quyền được yêu cầu/cấp theo policy |
| Audience | Resource server dự kiến nhận token |
| Token Exchange | Cơ chế đổi token theo RFC 8693 khi authorization server hỗ trợ |
| Confused deputy | Thành phần có quyền mạnh bị lợi dụng để vượt quyền của caller |
| Least privilege | Chỉ cấp quyền tối thiểu cần cho tác vụ |

## 19. Tài liệu chuẩn liên quan

- **RFC 6749, mục 4.4 và 4.4.3:** Client Credentials Grant, yêu cầu client là confidential client và cách xử lý token response.
- **RFC 7636:** PKCE, cơ chế bảo vệ authorization code cho public client.
- **RFC 8693:** OAuth 2.0 Token Exchange, dùng khi cần đổi token theo actor, subject hoặc audience được authorization server hỗ trợ.
- **RFC 8707:** Resource Indicators for OAuth 2.0, cách chỉ định resource/audience mục tiêu trong authorization request.

Client Credentials là lựa chọn cho workload confidential cần truy cập resource bằng quyền của chính workload. Nó không phải cách cấp một bí mật cho mọi bản cài đặt của SPA hoặc mobile app và không đại diện cho người dùng cuối. Khi ứng dụng công khai cần quyền theo người dùng, hãy dùng flow delegated phù hợp; khi cần tác vụ nền, chuyển credential và grant sang backend/workload được quản trị, giới hạn scope/audience và kiểm tra quyền tại từng ranh giới.
