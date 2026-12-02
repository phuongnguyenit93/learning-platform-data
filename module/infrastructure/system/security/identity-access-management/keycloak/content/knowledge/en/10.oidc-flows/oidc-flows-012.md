# Lỗi giao thức thường gặp cùng cách truy vết yêu cầu

Một lần đăng nhập OIDC đi qua ứng dụng, trình duyệt, Keycloak, reverse proxy và có thể thêm IdP bên ngoài. Lỗi người dùng nhìn thấy ở cuối luồng chưa chắc phát sinh ở nơi hiển thị lỗi. Một `403` của API khác với lỗi đổi code, còn một trang callback không tìm thấy giao dịch có thể chưa từng gọi tới token endpoint.

Cách chẩn đoán hiệu quả là xác định **bước thất bại đầu tiên**, đối chiếu yêu cầu với cấu hình tương ứng và giữ được quan hệ giữa các bước mà không ghi lại credential. Không nên bật thêm mọi luồng, mở wildcard callback hoặc bỏ xác minh token chỉ để lỗi tạm biến mất.

Bài học thuộc chương **Luồng OIDC**, hướng dẫn phân loại lỗi OAuth/OIDC trong Keycloak và truy vết xuyên các thành phần. Nội dung áp dụng cho web, SPA, native app và dịch vụ ở nhiều nền tảng, không phụ thuộc framework bảo mật.

## 1. Vẽ đúng chuỗi yêu cầu trước khi đọc mã lỗi

Với Authorization Code và PKCE, chuỗi chính là:

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant C as Client
    participant P as Proxy/load balancer
    participant K as Keycloak
    participant A as API
    B->>C: Bắt đầu đăng nhập
    C-->>B: Điều hướng authorization request
    B->>P: Yêu cầu tới authorization endpoint
    P->>K: Chuyển tiếp
    K-->>B: Kết quả điều hướng
    B->>C: Callback
    C->>K: Token request
    K-->>C: Token response hoặc lỗi
    C->>C: Xác minh kết quả OIDC
    C->>A: Access token và yêu cầu nghiệp vụ
    A-->>C: Cho phép hoặc từ chối
```

Nếu có identity brokering, thêm các bước giữa Keycloak và IdP. Nếu SPA trực tiếp đổi code, token request xuất phát từ trình duyệt. Nếu dùng BFF, request đó xuất phát từ backend.

Câu hỏi đầu tiên là `bước nào không đạt điều kiện?`, không phải `cần cấp thêm role nào?`.

## 2. Phân biệt các lớp lỗi

| Lớp lỗi | Ví dụ | Nơi cần xem trước |
|---|---|---|
| Mạng và hạ tầng | TLS, DNS, timeout, proxy trả 502 | Client mạng, proxy, load balancer và trạng thái dịch vụ |
| Yêu cầu authorization | Sai callback, response type không được phép | Request điều hướng và cấu hình client |
| Xác thực/tương tác | Hủy đăng nhập, cần MFA, cần consent | Luồng xác thực, sự kiện và yêu cầu tương tác |
| Token endpoint | Sai xác thực client, code không hợp lệ, verifier sai | Token request và cấu hình client/luồng |
| Xác minh token | Sai issuer/audience, chữ ký hoặc nonce | Thư viện client/API và cấu hình tin cậy |
| Phân quyền tài nguyên | Thiếu role, sai tenant, trạng thái tài nguyên | API hoặc điểm quyết định/thực thi quyền |
| Phiên ứng dụng | Callback mất state, cookie không gửi | Quản lý giao dịch/phiên của ứng dụng |

Một thông báo chung như `Đăng nhập thất bại` không phân biệt được các lớp này. Sản phẩm nên có mã hỗ trợ hoặc mã tương quan để đội vận hành tìm được bằng chứng cụ thể.

## 3. Bằng chứng tối thiểu cho một lần điều tra

Ghi nhận trong phạm vi công cụ được bảo vệ:

```text
Môi trường và realm
Client ID và kiểu client
Luồng/endpoint đang sử dụng
Thời điểm có timezone rõ ràng
Mã giao dịch nội bộ và mã request nếu có
Bước thành công cuối cùng
Bước thất bại đầu tiên
HTTP status và mã lỗi giao thức đã lọc dữ liệu
Phiên bản cấu hình liên quan
```

Với lỗi API, thêm tài nguyên/hành động và ngữ cảnh tenant phù hợp. Với nhiều instance, thêm node xử lý hoặc deployment version.

Không cần thu toàn bộ request/response chứa bí mật. Một bản log ngắn, có quan hệ giữa các bước, thường hữu ích hơn nhiều megabyte HTTP dump không được lọc.

## 4. Các mã lỗi OAuth/OIDC thường gặp

Tên lỗi là điểm bắt đầu thu hẹp nguyên nhân, không phải một chẩn đoán duy nhất.

| Mã lỗi | Ý nghĩa khái quát | Những điểm cần đối chiếu |
|---|---|---|
| `invalid_request` | Request thiếu, sai hoặc không phù hợp yêu cầu | Tham số bắt buộc, định dạng, redirect, điều kiện PKCE và policy |
| `invalid_client` | Xác thực/nhận diện client không hợp lệ theo endpoint | Client ID, realm, trạng thái client, phương thức và credential |
| `unauthorized_client` | Client không được dùng phương thức/luồng yêu cầu | Khả năng đã bật, loại client và client policy |
| `invalid_grant` | Grant/token đầu vào không hợp lệ cho giao dịch | Code, redirect, verifier, refresh token, phiên hoặc điều kiện của grant |
| `unsupported_grant_type` | Grant type không được hỗ trợ/nhận diện | Giá trị grant_type, endpoint và tính năng hỗ trợ |
| `invalid_scope` | Phạm vi yêu cầu không hợp lệ theo ngữ cảnh | Tên scope, client scope được gắn và chính sách |
| `access_denied` | Yêu cầu bị từ chối trong luồng tương ứng | Người dùng từ chối, policy hoặc điều kiện cấp phép |
| `login_required` | Không thể hoàn tất mà không cần đăng nhập | Phiên SSO và yêu cầu không tương tác |
| `consent_required` hoặc lỗi cần tương tác tương ứng | Cần người dùng chấp thuận/tương tác | Consent đã lưu, scope mới và tham số prompt |
| `interaction_required` | Cần tương tác mà request hiện tại không đáp ứng | MFA, consent, required action hoặc chính sách |
| `server_error`/`temporarily_unavailable` | Không thể xử lý do lỗi hoặc tạm thời không sẵn sàng | Sự kiện máy chủ, phụ thuộc, tải và hạ tầng |

Không phải mọi lỗi ở mọi bước đều được trả bằng cùng một mã hoặc cùng HTTP status giữa các phiên bản. Một proxy còn có thể trả HTML hoặc lỗi mạng trước khi request tới Keycloak.

## 5. Truy vết authorization request

### 5.1. Kiểm tra đúng endpoint và client

Xác nhận issuer/discovery từ cấu hình tin cậy. Đối chiếu realm, Client ID, `response_type` và scope. Không nhầm token endpoint với authorization endpoint chỉ vì cùng nằm dưới realm.

Với code flow, kiểm tra Standard flow và chính sách PKCE. Public/confidential phải khớp nơi đổi code, không chỉ khớp tên công nghệ frontend.

### 5.2. Redirect URI là nguyên nhân phổ biến

Đối chiếu request thực tế với allowlist:

```text
Đã đăng ký:
https://learn.example.com/training/auth/callback

Ứng dụng gửi:
http://internal-web:8080/auth/callback
```

Đây thường là vấn đề public URL/proxy của ứng dụng. Thêm wildcard rộng hoặc địa chỉ nội bộ vào allowlist không phải cách sửa gốc.

Cần kiểm tra scheme, hostname, port, path và cách mã hóa. Home URL hoặc Root URL không thay thế Valid redirect URIs.

### 5.3. Không có callback có thể là hành vi bảo vệ đúng

Nếu client hoặc redirect URI không hợp lệ, máy chủ có thể không chuyển lỗi tới địa chỉ đó để tránh gửi thông tin sang một đích không được tin cậy.

Do đó, không thấy callback không nhất thiết là lỗi mạng. Xem phản hồi tại authorization endpoint và sự kiện tương ứng trước.

### 5.4. Silent request khác đăng nhập tương tác

Với yêu cầu không tương tác như `prompt=none`, thiếu phiên hoặc cần consent/MFA có thể dẫn tới lỗi yêu cầu tương tác. Client cần chuyển sang trải nghiệm phù hợp theo chính sách, không tự coi là đã đăng nhập hoặc lặp silent request vô hạn.

## 6. Truy vết callback và trạng thái giao dịch

Một callback có code không có nghĩa client được bỏ qua kiểm tra trạng thái.

Cần đối chiếu:

- Giao dịch chờ có tồn tại không?
- `state` có khớp và gắn đúng ngữ cảnh trình duyệt không?
- Giao dịch còn hạn và chưa hoàn tất chưa?
- Có code hay lỗi giao thức?
- Callback đang tới đúng route và đúng instance/cấu hình không?

### 6.1. State không tìm thấy thường là lỗi phía client

Nguyên nhân có thể gồm cookie không được gửi, session mất, cache giao dịch không dùng chung, callback sai domain hoặc dữ liệu bị ghi đè khi mở nhiều tab.

Nếu client từ chối trước token request, Keycloak có thể không có một sự kiện lỗi token tương ứng. Không tìm thấy lỗi ở token endpoint là phù hợp với đường đi này.

Không bỏ kiểm tra state để cho callback đi tiếp. Cần sửa khả năng giữ và đối chiếu giao dịch.

### 6.2. Callback trùng lặp

Tải lại trang hoặc xử lý hai lần có thể khiến cùng code được đổi nhiều lần. Nên dùng cơ chế xử lý một lần theo thư viện/kho giao dịch.

Một token request thành công rồi một request khác báo code không hợp lệ không nhất thiết là Keycloak phát code sai. Có thể ứng dụng đã xử lý cùng kết quả hai lần.

## 7. Truy vết token endpoint

### 7.1. invalid_client

Kiểm tra theo thứ tự:

1. Đúng realm và Client ID chưa?
2. Client đang bật và có đúng loại không?
3. Phương thức xác thực có khớp cấu hình không?
4. Secret/private key có đúng phiên bản không?
5. Consumer đã tải lại credential sau rotation chưa?
6. Có ký tự xuống dòng hoặc sai cách nạp bí mật không?
7. Header/body có bị proxy hoặc thư viện thay đổi ngoài ý muốn không?

Không tắt client authentication chỉ vì thao tác đó làm hết lỗi. Nếu client phải là confidential, cần sửa phương thức hoặc cấp phát credential.

Nếu thực tế là SPA public, không khắc phục bằng cách đưa secret vào bundle. Cần chỉnh ranh giới kiến trúc và cấu hình cho khớp.

### 7.2. invalid_grant khi đổi authorization code

Các nguyên nhân cần đối chiếu gồm:

- Code đã hết hạn hoặc đã được dùng.
- Code thuộc client/giao dịch khác.
- Redirect URI không khớp với giao dịch.
- Verifier thiếu, sai hoặc bị ghép với challenge của giao dịch khác.
- Điều kiện phiên/người dùng/policy không còn đáp ứng.

Một verifier mới tạo sau callback không thay thế được verifier gốc. Nếu mất trạng thái, phải xử lý theo thư viện và bắt đầu giao dịch mới khi cần, không thử đoán verifier.

### 7.3. invalid_grant khi refresh

Cùng tên lỗi có thể liên quan đến một tập nguyên nhân khác:

- Refresh token hết hạn, bị thu hồi hoặc không còn phù hợp với phiên.
- Sai client hoặc điều kiện ràng buộc grant.
- Token rotation/reuse và các yêu cầu refresh đồng thời.
- Trạng thái người dùng hoặc phiên đã thay đổi.

Đối chiếu grant type trước khi áp dụng hướng điều tra. Không dùng checklist của authorization code để giải thích mọi lỗi refresh.

### 7.4. unauthorized_client

Kiểm tra khả năng luồng có được bật và được policy cho phép không. Ví dụ service account/client credentials cần cấu hình phù hợp; public client không được trở thành danh tính máy đáng tin cậy chỉ vì biết Client ID.

Không bật mọi grant để tránh từng lỗi. Chỉ bật những luồng mà kiến trúc thật sự dùng.

## 8. Timeout và trạng thái kết quả chưa biết

Nếu token request timeout, Keycloak có thể đã xử lý code và phát token nhưng client chưa nhận response. Retry có thể gặp lỗi vì code đã dùng.

Cần xem chuỗi thời gian và request tương quan, không mặc định lần thất bại sau là lần đầu tiên được xử lý.

Đối với code, xử lý theo thư viện và chính sách giao dịch; nếu không thể khôi phục an toàn, bắt đầu đăng nhập mới. Không retry vô hạn bằng code cũ.

Với refresh, cần kiểm soát đồng thời và cập nhật token mới theo chính sách rotation. Hai instance cùng refresh một phiên có thể tạo lỗi khó tái hiện nếu không có điều phối phù hợp.

## 9. Lỗi xác minh sau khi đã nhận token

Nhận HTTP thành công từ token endpoint chưa đủ để tạo phiên hoặc cho API xử lý yêu cầu.

| Lỗi xác minh | Cần kiểm tra |
|---|---|
| Chữ ký/khóa không hợp lệ | Issuer tin cậy, metadata/JWKS, cache khóa, rotation và thuật toán |
| Không nhận ra kid | Cache khóa và khả năng tải khóa đúng issuer; không tải từ URL tùy ý của token |
| Issuer không khớp | Hostname/context path của Keycloak và cấu hình client/API |
| Audience không khớp | Token dành cho ai và mapper/audience theo hợp đồng |
| Token hết hạn/chưa hợp lệ | Đồng hồ hệ thống, đơn vị thời gian và độ lệch cho phép |
| Nonce không khớp ID token | Giao dịch bị nhầm, state/nonce bị ghi đè hoặc dùng sai ID token |
| Dùng sai loại token | ID token bị gửi tới API hoặc refresh token dùng sai mục đích |

Không sửa bằng cách chấp nhận mọi issuer, bỏ audience hoặc bỏ xác minh chữ ký. Client secret cũng không mặc định là khóa để xác minh JWT ký bằng khóa bất đối xứng của realm.

Khi kiểm tra thời gian, phân biệt NumericDate của token với giá trị millisecond mà một API thời gian nội bộ có thể sử dụng. Cho phép clock skew phải có giới hạn, không biến thành nới hạn vô thời hạn.

## 10. UserInfo và lỗi truy cập API

### 10.1. UserInfo

Khi UserInfo từ chối hoặc thiếu dữ liệu, kiểm tra token, ngữ cảnh OIDC/scope, mapper bật cho UserInfo và dữ liệu nguồn. ID token không thay access token trong yêu cầu UserInfo.

Nếu UserInfo trả subject khác ID token tương ứng, không ghép dữ liệu theo email rồi tiếp tục. Điều tra token hoặc giao dịch bị nhầm.

### 10.2. API 401 và 403

Thông thường hai mã giúp gợi ý xác thực hoặc phân quyền, nhưng cách sử dụng có thể khác giữa ứng dụng/gateway. Xem log quyết định của thành phần trả lỗi.

Nếu token đã được xác minh nhưng thiếu role, kiểm tra:

```text
Role hiệu lực của người dùng
→ role scope mapping
→ client scope áp dụng
→ mapper phát claim
→ API đọc đúng namespace
```

Nếu role đúng mà vẫn bị từ chối, kiểm tra tenant, chủ sở hữu, trạng thái tài nguyên và policy bổ sung. Không cấp thêm role rộng để vượt một điều kiện tài nguyên đang hoạt động đúng.

UserInfo thành công không chứng minh API phải cho phép: hai endpoint có nhiệm vụ khác nhau.

## 11. Lỗi logout và chuyển hướng sau logout

Nếu logout báo tham số hoặc đích không hợp lệ, kiểm tra request theo khả năng phiên bản, gồm client/ngữ cảnh phiên, ID token hint khi được dùng và post-logout redirect.

Home URL không tự cho phép mọi địa chỉ quay về sau logout. Cần đối chiếu danh sách post-logout redirect được cấu hình.

Nếu trình duyệt quay về đúng trang nhưng ứng dụng vẫn có vẻ đăng nhập, kiểm tra riêng:

- Phiên SSO ở Keycloak.
- Cookie và phiên riêng của ứng dụng.
- Thông báo logout nếu sử dụng.
- Token cũ và cache tại API.

Không gọi đây là lỗi `redirect_uri` chỉ vì biểu hiện cuối là quay về một trang chưa mong muốn.

## 12. Truy vết mà không làm lộ credential

### 12.1. Dùng mã tương quan nội bộ

Client có thể tạo mã giao dịch nội bộ để nối các bước trong log. Mã request của proxy/backend giúp tìm đúng lần gọi, nhưng không phải bằng chứng danh tính hoặc quyền.

Không cần ghi nguyên state hoặc nonce để thay cho mọi mã tương quan. Chúng có thể chứa hoặc liên kết dữ liệu giao dịch và cần được xử lý theo thiết kế của thư viện.

Với chuyển hướng qua nhiều bên, không mặc định mọi hệ thống đều truyền một custom header của bạn. Dùng quan hệ giao dịch được quản lý và thời điểm để đối chiếu theo khả năng thực tế.

### 12.2. Dữ liệu không nên ghi nguyên dạng

- Access token, ID token và refresh token.
- Authorization code và code verifier.
- Client secret, private key, password và OTP.
- Cookie phiên.
- URL đầy đủ chứa query nhạy cảm hoặc Location header có code.

Lọc access log của proxy, log ứng dụng và log pipeline, không chỉ log phía Keycloak. Một nơi đã lọc không bảo vệ những bản sao còn lại.

### 12.3. error_description cũng là dữ liệu cần xử lý

Mô tả lỗi có thể chứa thông tin cấu hình hoặc dữ liệu đầu vào. Khi hiển thị, escape theo ngữ cảnh và không render như HTML tin cậy. Khi log, chọn lọc và giới hạn dữ liệu thay vì sao chép mọi nội dung.

## 13. Đối chiếu sự kiện Keycloak với log các bên

Tùy cấu hình và phiên bản, sự kiện có thể cung cấp thông tin như client, người dùng liên quan, địa chỉ nguồn, loại hoạt động, lỗi và chi tiết bổ sung.

Cần cấu hình việc lưu sự kiện theo nhu cầu. Không mặc định mọi loại lỗi đều có lịch sử đầy đủ nếu chưa bật chức năng tương ứng.

Khi đối chiếu:

1. Chuẩn hóa thời điểm và timezone giữa các nguồn.
2. Tìm realm/client và khoảng thời gian hẹp.
3. Xác định request có thực sự tới Keycloak không.
4. Ghép với bước giao dịch và node xử lý.
5. Kiểm tra có request thành công trước một request lỗi trùng lặp không.
6. Nếu có IdP, mở rộng chuỗi tới phía upstream theo phạm vi được phép.

Không gửi toàn bộ profile hay token cho một bên hỗ trợ chỉ để họ tìm theo email. Dùng dữ liệu tối thiểu và kênh được kiểm soát.

## 14. Ba tình huống truy vết hoàn chỉnh

### 14.1. Chỉ lỗi sau khi thêm load balancer

Bằng chứng:

```text
Bắt đầu đăng nhập tại instance A
Callback tới instance B
Client báo không tìm thấy giao dịch
Không có token request tương ứng tại Keycloak
```

Hướng xử lý: kiểm tra kho giao dịch/session, cookie và topology phía ứng dụng. Không sửa PKCE policy hoặc role vì lỗi xảy ra trước khi đổi code.

### 14.2. Token endpoint trả lỗi sau một lần thành công

Bằng chứng:

```text
Một callback được xử lý hai lần
Token request thứ nhất thành công
Token request thứ hai dùng lại cùng giao dịch và thất bại
```

Hướng xử lý: sửa xử lý một lần, callback trùng và retry. Không tăng thời hạn code hoặc bỏ tính dùng một lần.

### 14.3. Đăng nhập đúng nhưng API vẫn từ chối

Bằng chứng:

```text
OIDC client xác minh ID token thành công
API nhận access token đúng issuer/audience
Token không có course.edit
Người dùng có role hiệu lực trong Keycloak
Client đang giới hạn phạm vi và chưa cho role đó
```

Hướng xử lý: cập nhật đúng role scope mapping theo quyền đã được duyệt và phát token mới. Không gán quyền quản trị realm hoặc mở Full Scope Allowed cho mọi client.

Nếu token đã có role nhưng tài nguyên khác tenant, hướng xử lý lại là kiểm tra quan hệ tenant và chính sách tài nguyên, không phải mở scope.

## 15. Lỗi hạ tầng nhìn giống lỗi giao thức

Cần xét thêm:

- Chứng thư hoặc DNS sai.
- Proxy đổi scheme/host làm URL công khai không khớp.
- Token/header lớn vượt giới hạn hạ tầng.
- CORS khiến trình duyệt không đọc được response.
- Cookie bị giới hạn bởi domain, path hoặc chính sách trình duyệt.
- Một vùng hoặc node chạy cấu hình cũ.
- Đồng hồ lệch khiến token bị xem là hết hạn/chưa hợp lệ.

Phân biệt một response OAuth dạng JSON với HTML lỗi của proxy. Nếu request chưa tới Keycloak, thay đổi client scope không giải quyết nguyên nhân.

Tăng log chi tiết có thể hữu ích trong phạm vi và thời gian kiểm soát, nhưng phải lọc dữ liệu nhạy cảm và trả mức log về trạng thái vận hành phù hợp sau điều tra.

## 16. Runbook ngắn cho một sự cố

1. Ghi nhận mã hỗ trợ, thời điểm, client, realm và hành động.
2. Xác định bước thành công cuối cùng và điểm từ chối đầu tiên.
3. Phân loại lỗi mạng, giao thức, giao dịch, xác minh hay phân quyền.
4. Đối chiếu request đã lọc với cấu hình đúng lớp.
5. Tìm bằng chứng tương quan ở client, proxy, Keycloak và API.
6. Tạo giả thuyết có thể kiểm tra mà không làm yếu bảo vệ.
7. Tái hiện trong môi trường phù hợp và sửa đúng phạm vi.
8. Kiểm tra cả trường hợp hợp lệ và trường hợp phải bị từ chối.
9. Xác nhận token/phiên mới, cache và mọi instance liên quan.
10. Ghi nguyên nhân, thay đổi và bằng chứng, không lưu credential thật.

Khi thông tin chưa đủ, kết luận nên nói rõ phần đã xác nhận và bước còn chưa quan sát được. Đừng biến một lỗi tổng quát thành một nguyên nhân chắc chắn chỉ để có câu trả lời nhanh.

## 17. Bài thực hành

Trong realm thử nghiệm, lần lượt tạo các tình huống:

```text
Callback ngoài allowlist
Verifier sai
State không có giao dịch tương ứng
Confidential client dùng sai credential
Code bị xử lý hai lần
Token sai audience tại API
Role bị loại bởi scope của client
UserInfo thiếu mapper cho claim thử nghiệm
```

Với mỗi tình huống, ghi bảng gồm endpoint, request metadata, bước thất bại đầu tiên, mã lỗi quan sát và cách kiểm chứng. Sau khi sửa, thử lại một yêu cầu đúng và một yêu cầu sai để xác nhận bảo vệ vẫn hoạt động.

Kỹ năng quan trọng là nối được chuỗi bằng chứng từ ứng dụng tới Keycloak và tài nguyên mà không biến log thành nơi lưu bí mật. Khi biết chính xác lỗi thuộc lớp nào, việc khắc phục có thể nhỏ, có mục đích và không cần mở rộng quyền ngoài yêu cầu.