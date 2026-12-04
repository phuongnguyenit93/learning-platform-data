# Liên kết danh tính workload và token exchange

Các workload như service, job chạy nền, pod trong Kubernetes hoặc function trên nền tảng đám mây thường cần gọi API của hệ thống khác. Nếu mỗi workload giữ một client secret hoặc khóa API tĩnh, việc cấp phát, xoay vòng và thu hồi bí mật trở thành gánh nặng vận hành, đồng thời làm tăng hậu quả khi credential bị lộ.

Workload identity cho phép hệ thống nhận diện một workload dựa trên bằng chứng danh tính do môi trường hoặc tổ chức tin cậy phát hành. Token exchange cho phép authorization server nhận một security token hiện có, kiểm tra danh tính và chính sách, rồi phát hành token mới phù hợp với tài nguyên đích. Kết hợp hai cơ chế giúp workload dùng danh tính ngắn hạn để lấy credential có phạm vi hẹp cho từng dịch vụ.

**Liên kết danh tính workload xác định workload nào được tin cậy; token exchange chuyển bằng chứng đó thành token phù hợp với API cần gọi.** Hai bước phải được ràng buộc bằng issuer, subject, audience, client và chính sách quyền rõ ràng.

## 1. Workload identity là gì?

Workload identity là danh tính được gán cho một thành phần phần mềm đang chạy, chẳng hạn:

- Một microservice xử lý đơn hàng.
- Một Kubernetes service account gắn với pod.
- Một batch job chạy theo lịch.
- Một serverless function.
- Một pipeline CI/CD cần truy cập registry hoặc dịch vụ triển khai.
- Một workload chạy trên máy ảo hoặc nền tảng container.

Danh tính workload thường có các thuộc tính như issuer, subject, namespace, service account, workload name, environment hoặc tenant. Những thuộc tính này cho phép hệ thống phân biệt một service production với một service thử nghiệm, hoặc một job được phép đọc dữ liệu với một job chỉ được phép ghi log.

Workload identity khác với danh tính người dùng. Người dùng có thể đăng nhập tương tác, có phiên và consent. Workload thường xác thực tự động, không có người dùng ngồi trước màn hình và cần credential được cấp, xoay vòng, thu hồi bởi hạ tầng. Không nên dùng token người dùng lâu dài làm credential chung cho service.

### 1.1. Nguồn cấp bằng chứng danh tính

Một môi trường có thể cung cấp bằng chứng danh tính qua nhiều cơ chế:

- **OIDC workload token:** nền tảng phát hành JWT có chữ ký, thường chứa `iss`, `sub`, `aud` và các claim mô tả workload.
- **Kubernetes projected service account token:** pod nhận token có thời hạn, audience được cấu hình và subject gắn với service account.
- **Cloud workload identity:** môi trường đám mây cung cấp credential hoặc token nhận diện workload, sau đó được liên kết với IAM hoặc authorization server.
- **SPIFFE/SVID:** workload nhận một danh tính theo SPIFFE ID; SVID có thể là chứng thư X.509 hoặc JWT, tùy mô hình triển khai.
- **Chứng thư client mTLS:** workload chứng minh danh tính bằng private key tương ứng với chứng thư được cấp và tin cậy.

Các nguồn này không có cùng định dạng hoặc giao thức. Một authorization server có thể tin cậy OIDC JWT trực tiếp, xác minh chứng thư qua một cơ chế riêng, hoặc yêu cầu một dịch vụ federation chuyển bằng chứng thành token phù hợp. Không nên giả định mọi workload identity đều có thể gửi thẳng đến cùng một token endpoint.

## 2. Liên kết danh tính workload với issuer tin cậy

Khi nhận một workload token bên ngoài, authorization server cần quyết định token đó đại diện cho workload nào trong miền tin cậy của tổ chức. Quá trình này thường được gọi là workload identity federation hoặc identity mapping.

Một quy trình liên kết thường gồm:

1. Tổ chức đăng ký issuer được phép, chẳng hạn issuer OIDC của cluster hoặc nền tảng CI.
2. Authorization server lấy metadata và khóa công khai từ nguồn tin cậy, hoặc cấu hình trust anchor theo cách phù hợp với nền tảng.
3. Khi nhận token, server xác minh chữ ký và các claim bắt buộc.
4. Server kiểm tra issuer, audience, thời hạn và các ràng buộc bổ sung.
5. Server ánh xạ subject và thuộc tính workload sang principal nội bộ.
6. Chính sách xác định principal đó được phép đổi lấy loại token nào, cho API nào và với quyền nào.

Ví dụ một token workload minh họa:

```json
{
  "iss": "https://cluster.example/oidc",
  "sub": "system:serviceaccount:orders:order-worker",
  "aud": "https://identity.example/token-exchange",
  "iat": 1796407500,
  "exp": 1796408100,
  "namespace": "orders",
  "service_account": "order-worker"
}
```

Các claim trong ví dụ phụ thuộc issuer và nền tảng. Không được mặc định claim `namespace` hoặc `service_account` luôn có mặt hay có cùng tên ở mọi môi trường. Quy tắc ánh xạ phải dựa trên hợp đồng claim đã xác nhận.

### 2.1. Ràng buộc issuer và subject

Chỉ kiểm tra chữ ký là chưa đủ. Authorization server cần xác minh:

- `iss` đúng với issuer đã đăng ký.
- `sub` khớp một workload hoặc mẫu subject được cho phép.
- `aud` dành cho đúng dịch vụ federation hoặc token exchange.
- `exp` và `nbf` còn hợp lệ; thời gian được kiểm tra với clock skew có giới hạn.
- Thuật toán và khóa ký thuộc cấu hình tin cậy.
- Các claim về môi trường, namespace, service account hoặc repository đáp ứng chính sách.

Không dùng quy tắc subject quá rộng như chấp nhận mọi subject từ một issuer. Một issuer có thể phát hành token cho nhiều namespace, repository, project hoặc workload có mức tin cậy khác nhau. Nếu mọi subject đều được ánh xạ vào một principal mạnh, lỗi cấu hình ở một workload có thể tạo quyền truy cập cho toàn bộ môi trường.

### 2.2. Audience ngăn dùng nhầm token

Workload token thường được cấp với audience dành riêng cho dịch vụ nhận hoặc đổi token. Token có audience dành cho một API khác không nên được chấp nhận chỉ vì chữ ký hợp lệ.

Ví dụ, token có `aud=cluster-api` không tự động được dùng làm bằng chứng cho `identity.example/token-exchange`. Authorization server phải kiểm tra audience phù hợp với vai trò của chính nó. Khi phát hành token đích, server cũng cần giới hạn audience hoặc resource để token mới chỉ được dùng tại dịch vụ cần thiết.

## 3. Token exchange theo OAuth 2.0

OAuth 2.0 Token Exchange được mô tả trong RFC 8693. Nó định nghĩa cách client gửi một security token đến token endpoint và yêu cầu authorization server phát hành token khác.

Token exchange thường dùng grant type:

`urn:ietf:params:oauth:grant-type:token-exchange`

Các tham số quan trọng:

| Tham số | Vai trò |
|---|---|
| `grant_type` | Chỉ ra request sử dụng token exchange |
| `subject_token` | Token đại diện cho chủ thể mà client muốn truy cập thay mặt |
| `subject_token_type` | URI xác định loại của subject token |
| `actor_token` | Token tùy chọn đại diện cho actor đang thực hiện hành động |
| `actor_token_type` | URI xác định loại actor token |
| `requested_token_type` | Loại token client muốn nhận |
| `audience` | Một hoặc nhiều audience mà token mới hướng đến |
| `resource` | Resource server hoặc resource đích theo cơ chế resource indicator |
| `scope` | Các quyền client yêu cầu trong token mới |

Một số token type URI thường gặp:

- `urn:ietf:params:oauth:token-type:access_token`
- `urn:ietf:params:oauth:token-type:refresh_token`
- `urn:ietf:params:oauth:token-type:id_token`
- `urn:ietf:params:oauth:token-type:jwt`
- `urn:ietf:params:oauth:token-type:saml2`

Khả năng hỗ trợ từng loại token và tham số phụ thuộc authorization server. Không phải mọi server đều hỗ trợ mọi loại token hoặc mọi tổ hợp audience, resource và scope.

### 3.1. Subject token và actor token

`subject_token` đại diện cho chủ thể mà quyền truy cập được yêu cầu. `actor_token` đại diện cho actor đang thực hiện hành động thay mặt subject. Actor token là tùy chọn; chỉ gửi khi mô hình ủy quyền có actor riêng và authorization server hỗ trợ.

Ví dụ:

- Service A gọi API bằng danh tính của chính Service A: workload token của A có thể là subject token; không nhất thiết cần actor token.
- Service A gọi API thay mặt người dùng Lan: access token của Lan là subject token, còn workload identity token của Service A có thể là actor token.
- Job CI/CD triển khai một ứng dụng: token của job là subject token nếu job truy cập như chính nó; chính sách có thể giới hạn chỉ deploy vào một project hoặc environment.

Việc phân biệt subject và actor giúp giữ lại ngữ cảnh “ai được truy cập” và “thành phần nào đang thực hiện hành động”. Không được thay subject bằng actor một cách tùy tiện vì điều đó có thể biến quyền của workload thành quyền của người dùng hoặc ngược lại.

### 3.2. Token response

Một phản hồi token exchange thành công có thể gồm:

```json
{
  "access_token": "<issued-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Đây là ví dụ minh họa. Authorization server có thể trả các trường bổ sung, và token mới có thể là JWT hoặc opaque token. Client phải kiểm tra token type, thời hạn, scope và audience theo hợp đồng của server. Không suy ra rằng token exchange luôn trả refresh token hoặc ID token.

## 4. Luồng liên kết workload identity và token exchange

Một kiến trúc phổ biến có workload nhận token ngắn hạn từ môi trường, sau đó đổi token đó lấy access token dành cho API đích.

```mermaid
sequenceDiagram
    participant W as Workload
    participant P as Platform identity issuer
    participant AS as Authorization server
    participant API as Resource API

    W->>P: Yêu cầu workload identity token
    P-->>W: Token ngắn hạn với audience federation
    W->>AS: Token exchange + subject_token
    AS->>AS: Xác minh issuer, subject, audience, expiry
    AS->>AS: Ánh xạ principal và đánh giá policy
    AS-->>W: Access token cho API đích
    W->>API: Request với access token mới
    API->>API: Xác minh token và quyền
    API-->>W: Response
```

Các bước quan trọng:

1. Workload lấy credential ngắn hạn từ môi trường được quản lý.
2. Workload gửi token đến token endpoint qua TLS.
3. Authorization server xác thực client theo phương thức đã đăng ký, nếu yêu cầu.
4. Authorization server xác minh subject token và liên kết với principal nội bộ.
5. Server đánh giá audience, resource, scope, actor và chính sách.
6. Server phát hành token đích có quyền và thời hạn phù hợp.
7. Workload gọi API bằng token mới.
8. Resource server xác minh token theo profile và chính sách riêng của nó.

Token exchange không tự cấp quyền chỉ vì token đầu vào hợp lệ. Authorization server có thể từ chối nếu workload không được phép truy cập resource, yêu cầu scope vượt quá chính sách hoặc actor không được phép hành động thay subject.

## 5. Request token exchange minh họa

Một request có thể dùng `application/x-www-form-urlencoded` tại token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<url-encoded-workload-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Ajwt
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=orders-api
&scope=orders%3Aread
```

Request thực tế cần encode form đúng cách, không nối chuỗi thủ công với token. Nếu workload là public client hoặc dùng phương thức xác thực khác, phần xác thực client thay đổi theo đăng ký. Không nhúng client secret tĩnh vào image container, mã nguồn hoặc biến môi trường có thể bị lộ qua dump và log.

Nếu dùng actor token, client thêm `actor_token` và `actor_token_type`. Server phải xác minh actor token độc lập, sau đó đánh giá quan hệ giữa subject và actor. Nếu không có actor riêng, không cần gửi hai tham số này.

## 6. Client authentication khác với subject token

Hai thông tin này thường bị nhầm:

- **Client authentication** xác định OAuth client nào đang gọi token endpoint và chứng minh client theo phương thức đăng ký.
- **Subject token** cung cấp bằng chứng danh tính của chủ thể mà client muốn đổi.
- **Actor token** (nếu có) cung cấp bằng chứng danh tính của thành phần hành động thay mặt subject.

Một workload có thể dùng workload identity token làm subject token nhưng vẫn cần xác thực OAuth client riêng. Trong một số kiến trúc, chính token workload cũng là phương thức client authentication; điều đó phụ thuộc cơ chế được authorization server hỗ trợ và phải được định nghĩa rõ. Không tự giả định subject token đã thay thế client authentication.

Với confidential client, phương thức có thể là `private_key_jwt`, mTLS hoặc client secret được quản lý an toàn nếu chính sách cho phép. Với workload có danh tính từ nền tảng, xác thực bất đối xứng hoặc federation thường giúp tránh secret dùng chung. Phải tuân theo metadata và cấu hình đăng ký client.

## 7. Giới hạn quyền của token mới

Token exchange có thể phát hành token mới với quyền hẹp hơn token đầu vào. Đây là một lợi ích quan trọng trong kiến trúc nhiều service: token của workload không cần chứa quyền truy cập toàn bộ hệ thống; nó chỉ cần đủ để xin token cho API cụ thể.

Authorization server nên đánh giá:

- Principal đã ánh xạ từ subject token.
- Client đang yêu cầu exchange.
- Actor nếu có.
- Audience hoặc resource đích.
- Scope được yêu cầu và scope tối đa được phép.
- Tenant, namespace, project, environment hoặc các thuộc tính ngữ cảnh.
- Thời hạn của subject token và chính sách thời hạn token mới.
- Trạng thái thu hồi, rủi ro và điều kiện bổ sung.

Quyền token mới không nên rộng hơn mức mà chính sách cho phép từ subject, actor và client. Không nhất thiết phải sao chép toàn bộ scope từ token đầu vào. Server có thể chỉ cấp `orders:read` dù token workload đầu vào có một tập claim rộng hơn, nếu đó là chính sách đã định nghĩa.

### 7.1. Audience và resource

Audience chỉ định API hoặc bên nhận được phép sử dụng token. Resource indicator cho phép client chỉ rõ resource server đích bằng tham số `resource` khi authorization server hỗ trợ. Dù dùng `audience` hay `resource`, mục tiêu là tránh phát hành token có thể dùng ở mọi API.

Một token dành cho `orders-api` không nên được chấp nhận ở `payments-api`. Resource server phải kiểm tra audience của chính nó, không chỉ kiểm tra chữ ký.

### 7.2. Scope và thời hạn

Scope cần phản ánh hành động tối thiểu cần thực hiện. Ví dụ, service chỉ đọc đơn hàng thì yêu cầu `orders:read`, không yêu cầu `orders:admin`. Token mới nên có TTL ngắn phù hợp với workload và tác vụ.

Nếu subject token sắp hết hạn, server cần có chính sách cho thời hạn token mới. Không nên vô tình cho phép một token ngắn hạn tạo ra chuỗi token dài hạn vượt quá giới hạn của danh tính gốc, trừ khi chính sách ủy quyền cho phép rõ ràng.

## 8. Diễn tả subject và actor trong token mới

RFC 8693 định nghĩa claim `act` để mô tả actor trong token được phát hành. Claim này có thể được lồng nhau để biểu diễn chuỗi delegation. Claim `may_act` có thể xuất hiện trong subject token để cho biết một actor cụ thể được phép hành động thay subject theo chính sách của issuer.

Ví dụ payload minh họa:

```json
{
  "iss": "https://identity.example",
  "sub": "user-482",
  "aud": "orders-api",
  "scope": "orders:read",
  "act": {
    "sub": "service:order-worker"
  },
  "exp": 1796408100
}
```

Ở đây, subject là người dùng, actor là workload đang thực hiện request. Resource server cần hiểu profile token và chính sách delegation của issuer. Không nên chỉ nhìn thấy claim `act` rồi mặc định mọi hành động của actor đều được phép; scope, audience và quyền trên tài nguyên vẫn phải được kiểm tra.

Chuỗi actor lồng nhau có thể mô tả nhiều tầng delegation, nhưng cần giới hạn độ sâu và định nghĩa rõ cách đọc. Nếu không, log và quyết định phân quyền trở nên khó hiểu, đồng thời có nguy cơ nhầm actor trực tiếp với actor ban đầu.

## 9. Ví dụ: service gọi API thay mặt người dùng

Một người dùng đăng nhập vào ứng dụng web và nhận access token có quyền `orders:read`. Ứng dụng gọi Service A. Service A cần truy cập Orders API thay mặt người dùng, nhưng không nên dùng token người dùng như một credential chung cho mọi downstream service.

Một luồng token exchange có thể là:

1. Service A nhận access token của người dùng theo kênh được bảo vệ.
2. Service A lấy workload identity token của chính nó từ nền tảng.
3. Service A gửi subject token là access token người dùng, actor token là workload identity token.
4. Authorization server xác minh cả hai token và kiểm tra Service A được phép đại diện cho người dùng trong ngữ cảnh này.
5. Server phát hành access token dành riêng cho Orders API, với scope `orders:read`.
6. Service A gọi Orders API bằng token mới.
7. Orders API kiểm tra issuer, audience, thời hạn, scope và các chính sách tài nguyên.

Token đích thể hiện người dùng là subject và Service A là actor. Nhờ đó, audit log có thể ghi nhận cả người được truy cập thay mặt và workload thực hiện request. Nếu Service A không được phép đại diện cho người dùng, exchange phải bị từ chối dù từng token đầu vào riêng lẻ đều hợp lệ.

## 10. Ví dụ: workload truy cập API như chính nó

Một job xử lý báo cáo cần đọc dữ liệu từ Reporting API. Job chạy trong namespace `analytics` với service account `report-reader`. Nền tảng phát hành OIDC token ngắn hạn có subject gắn với service account và audience dành cho identity broker.

Job gửi token làm subject token đến authorization server. Server ánh xạ issuer, namespace và service account sang principal `analytics-report-reader`, sau đó chỉ cấp access token có audience `reporting-api` và scope `reports:read`.

Nếu job chuyển sang namespace `sandbox`, hoặc dùng service account khác, subject mapping không còn khớp và exchange bị từ chối. Đây là cách ngăn một workload thử nghiệm dùng nhầm danh tính production.

## 11. Rủi ro và biện pháp phòng vệ

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| Tin issuer quá rộng | Workload ngoài dự kiến có thể được liên kết | Allowlist issuer và xác minh metadata/khóa |
| Subject mapping quá rộng | Nhiều workload nhận cùng principal mạnh | Ràng buộc subject, namespace, project và environment |
| Audience không đúng | Token bị dùng tại dịch vụ khác | Kiểm tra audience đầu vào và giới hạn audience đầu ra |
| Token đầu vào bị đánh cắp | Kẻ tấn công có thể yêu cầu token mới | TTL ngắn, bảo vệ nơi lưu, chống replay và ràng buộc người gửi khi phù hợp |
| Scope escalation | Token mới có quyền vượt quá nhu cầu | Chính sách quyền tối đa, scope allowlist và đánh giá delegation |
| Nhầm client authentication với subject token | Một token hợp lệ bị dùng sai vai trò | Kiểm tra riêng client, subject và actor |
| Actor không được phép | Workload hành động thay người dùng trái phép | Ràng buộc actor-subject và kiểm tra `may_act` nếu dùng |
| Token exchange thành chuỗi không giới hạn | Quyền và danh tính khó truy vết | Giới hạn delegation depth, TTL và loại token được exchange |
| Log lộ token | Credential có thể bị phát lại | Redact token và secret ở log, trace, metric |
| Thu hồi không đồng bộ | Token đích vẫn được chấp nhận sau khi danh tính gốc bị thu hồi | TTL ngắn, introspection/denylist hoặc trạng thái phiên phù hợp |

### 11.1. Chống replay và bảo vệ credential

Workload token nên có thời hạn ngắn và audience riêng cho dịch vụ exchange. Không lưu token trong image, source control hoặc log. Nếu nền tảng hỗ trợ, dùng cơ chế ràng buộc người gửi như mTLS hoặc proof-of-possession phù hợp với giao thức. Authorization server có thể theo dõi `jti` hoặc trạng thái credential khi cần hạn chế việc dùng lại token bị đánh cắp.

Không nên cho phép token đầu vào được dùng vô hạn lần nếu rủi ro yêu cầu một lần hoặc một khoảng thời gian ngắn. Tuy nhiên, chính sách chống replay phải tương thích với retry hợp lệ của workload; một request bị timeout sau khi server đã xử lý cần có cách xử lý idempotent hoặc cấp token mới theo quy trình rõ ràng.

### 11.2. Thu hồi và thay đổi trust mapping

Khi một workload bị xâm phạm, tổ chức có thể cần thu hồi token hiện tại, vô hiệu hóa service account, loại bỏ issuer hoặc thay đổi mapping. Những thay đổi này không tự làm mọi access token đã exchange biến mất.

Resource server xác minh JWT ngoại tuyến có thể tiếp tục chấp nhận token đích cho đến khi hết hạn. Với thao tác nhạy cảm, cần cơ chế kiểm tra trạng thái, token TTL ngắn hoặc denylist. Cũng cần có quy trình khẩn cấp khi khóa ký của issuer bị lộ và verifier đang cache JWKS.

## 12. Vận hành trust và token exchange

Một triển khai workload identity nên quản lý trust như cấu hình bảo mật quan trọng:

- Duy trì danh sách issuer được phép theo môi trường.
- Xác minh issuer và audience bằng so sánh chính xác.
- Xoay vòng khóa và kiểm soát tuổi JWKS cache.
- Quản lý mapping subject thành principal có review và audit.
- Phân biệt production, staging và development.
- Đặt scope, resource, TTL và loại token được phép exchange theo từng workload.
- Ghi nhận client, subject, actor, audience, scope, issuer và kết quả exchange bằng metadata an toàn.
- Có quy trình thu hồi workload identity khi service account, job hoặc nền tảng bị xâm phạm.
- Theo dõi lỗi xác minh, exchange bị từ chối, scope escalation attempt và tỷ lệ token exchange bất thường.

Không ghi token thô vào log. Khi cần tương quan, dùng mã giao dịch hoặc hash được thiết kế để không trở thành credential. Log cần đủ để điều tra ai đã đổi token cho ai, đến resource nào và theo policy nào, nhưng không tiết lộ token đầu vào hoặc đầu ra.

## 13. Kiểm thử thiết kế

Nên kiểm thử các trường hợp thành công và thất bại:

- Token workload từ issuer được tin cậy, subject và audience đúng phải được exchange theo chính sách.
- Token có issuer không được đăng ký phải bị từ chối.
- Subject thuộc namespace hoặc service account khác phải bị từ chối.
- Token hết hạn, chưa đến `nbf`, sai chữ ký hoặc dùng thuật toán ngoài allowlist phải bị từ chối.
- Token có audience dành cho API khác không được dùng làm subject token nếu policy yêu cầu audience exchange riêng.
- Client authentication sai phải bị từ chối dù subject token hợp lệ.
- Actor token không hợp lệ hoặc actor không được phép đại diện subject phải bị từ chối.
- Scope yêu cầu vượt quyền được phép phải bị từ chối hoặc giảm xuống theo chính sách đã công bố.
- Audience/resource đầu ra phải giới hạn đúng API đích.
- Token đích hết hạn theo TTL đã cấu hình và không thể dùng ở API khác.
- Mapping bị thu hồi phải ngăn exchange mới; kiểm tra riêng tác động lên token đích đã phát hành.
- Mô phỏng token exchange timeout và retry; xác nhận không tạo quyền vượt quá hoặc audit event trùng gây sai lệch.
- Kiểm tra log và trace để bảo đảm token, client secret và private key không bị ghi lại.

Các chỉ số nên theo dõi gồm số lượt exchange theo workload và issuer, tỷ lệ từ chối theo nguyên nhân, scope được cấp, audience đích, thời hạn token mới, số lần dùng token sai audience và độ trễ từ khi thu hồi workload đến khi API ngừng chấp nhận token đích.

## 14. Nguyên tắc cần nhớ

- Workload identity là danh tính của service, job, pod hoặc function; credential nên được cấp ngắn hạn từ môi trường tin cậy.
- Federation liên kết issuer và subject bên ngoài với principal nội bộ; token exchange phát hành token mới theo chính sách cho resource đích.
- RFC 8693 phân biệt subject token và actor token; actor token chỉ cần khi có thành phần hành động thay subject.
- Client authentication, subject token và actor token là các vai trò khác nhau, cần được kiểm tra theo đúng hợp đồng.
- Issuer, subject, audience, thời hạn và khóa ký phải được xác minh chính xác trước khi ánh xạ danh tính.
- Token mới cần audience/resource và scope tối thiểu, TTL phù hợp; không sao chép quyền rộng một cách tự động.
- Claim `act` giúp ghi nhận actor, nhưng không thay thế quyết định phân quyền.
- Thu hồi workload identity không tự xóa token đích đã phát hành; cần TTL, kiểm tra trạng thái hoặc cơ chế thu hồi bổ sung.
- Bảo vệ token, khóa và log; theo dõi toàn bộ đường đi từ workload identity đến API đích.

Một kiến trúc tốt có thể giải thích rõ workload nào đang gọi API, danh tính đó được tin cậy từ đâu, token mới được cấp cho resource nào và vì sao các quyền được cấp chỉ đủ cho tác vụ đang thực hiện.

