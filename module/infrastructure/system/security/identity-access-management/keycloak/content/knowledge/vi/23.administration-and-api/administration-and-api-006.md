# Admin REST API cùng token quản trị

## Mục tiêu và tình huống xuyên suốt

Một dịch vụ provisioning cần đọc tài khoản, tiếp nhận người dùng và cập nhật những thuộc tính đã được tổ chức giao quản lý. Thay vì tự động bấm Admin Console, dịch vụ có thể gọi Keycloak Admin REST API bằng access token của principal có quyền phù hợp.

Thách thức không chỉ là lấy được token. Hệ thống phải phân biệt token endpoint với Admin API, nguồn token với realm đích, client ID với ID nội bộ, đồng thời giới hạn quyền và tránh thực hiện lặp các thay đổi khi gặp lỗi mạng.

Sau bài học, người học có thể:

- Giải thích token quản trị thực chất là access token có mục đích và quyền quản trị phù hợp.
- Chọn danh tính con người hoặc service account cho từng loại tác vụ.
- Chuẩn bị token và yêu cầu audience/scope theo phiên bản.
- Đọc các tài nguyên qua endpoint đúng và xử lý response, pagination, conflict.
- Thiết kế token cache, retry và audit cho một công cụ quản trị đáng tin cậy.

Các ví dụ là HTTP và pseudocode, không phụ thuộc ngôn ngữ hay framework. Bài học không thực hiện thay đổi trên hệ thống Keycloak thật.

## 1. Admin REST API và token endpoint có vai trò khác nhau

Ví dụ trong cùng realm `workforce`:

```text
Base URL Keycloak:
https://id.example.test

Token endpoint:
https://id.example.test/realms/workforce/protocol/openid-connect/token

Admin REST API cho realm đích:
https://id.example.test/admin/realms/workforce
```

Token endpoint cấp token theo grant và phương thức xác thực client. Admin API kiểm tra credential và quyền để thực hiện thao tác quản trị.

```mermaid
sequenceDiagram
    participant Job as Dịch vụ provisioning
    participant Token as Token endpoint Keycloak
    participant Admin as Admin REST API
    Job->>Token: Xác thực client và yêu cầu access token
    Token-->>Job: Access token, thời hạn và metadata liên quan
    Job->>Admin: Request quản trị + Authorization Bearer
    Admin->>Admin: Kiểm tra token, mục đích và quyền trên tài nguyên
    Admin-->>Job: Kết quả hoặc lỗi theo hợp đồng endpoint
```

Admin API là một bề mặt đặc quyền. Không đưa credential quản trị vào frontend hoặc phân phối token quản trị chung cho các ứng dụng khách.

Cũng không nhầm Admin REST API với Account API cho người dùng tự quản tài khoản, Client Registration API hoặc API nghiệp vụ. Chúng có mục tiêu và điều kiện cấp quyền khác nhau.

Tài liệu endpoint/schema cần lấy từ [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html) của đúng phiên bản triển khai.

## 2. “Token quản trị” không phải một loại mật khẩu toàn năng

Trong bài này, token quản trị là access token mà Admin API chấp nhận và principal của token có quyền thực hiện operation được yêu cầu.

Một request thường dùng:

```http
Authorization: Bearer <admin-access-token>
```

Các điều kiện cần tách:

| Điều kiện | Ý nghĩa |
|---|---|
| Token xác thực được | Nguồn phát hành, tính toàn vẹn và thời hạn phù hợp |
| Token dành cho Admin API | Audience/scope/profile đúng với phiên bản và cấu hình |
| Principal có quyền | Role quản trị hoặc fine-grained permission cho operation/tài nguyên |
| Request đúng đích | Realm, ID đối tượng, method và dữ liệu hợp lệ |

Lấy token thành công không có nghĩa đã được phép quản trị. ID token không dùng thay access token; refresh token cũng không gửi như bearer credential của Admin API.

Một access token của người dùng ứng dụng không tự được dùng để quản trị chỉ vì cùng realm. Tên role nghiệp vụ như `billing-admin` cũng không tự mang ý nghĩa role quản trị Keycloak.

Không sửa mapper để tự thêm chuỗi role quản trị rồi coi đó là cấp quyền hợp lệ. Quyền phải được gán qua cơ chế quản trị được hỗ trợ và kiểm chứng trên principal thực tế.

## 3. Chọn principal theo tác vụ

### 3.1. Người quản trị thực hiện thao tác tương tác

Dùng danh tính cá nhân, luồng đăng nhập được hỗ trợ, MFA và chính sách phiên theo trách nhiệm quản trị. Điều này giúp audit xác định người thực hiện và thu hồi quyền khi họ đổi vai trò.

Không dùng một tài khoản quản trị chia sẻ cho cả đội nếu cần truy vết theo cá nhân. Cũng không đưa mật khẩu người quản trị vào mọi script như phương thức tích hợp mặc định.

### 3.2. Dịch vụ tự động

Một service account của confidential client phù hợp cho job chạy không tương tác. Ví dụ client `directory-provisioner` chỉ phục vụ một chức năng provisioning đã xác định.

Chuẩn bị khái niệm:

```text
Client authentication: bật
Service account: bật theo khả năng/giao diện phiên bản
Credential: quản lý tại server bằng cơ chế phù hợp
Quyền: chỉ role/permission cần cho tài nguyên và operation được giao
Client scope phục vụ Admin API: theo yêu cầu phiên bản
```

Keycloak mô tả cách service account lấy token bằng client credentials và quan hệ giữa role gán cho service account với role scope mappings trong [Using a service account](https://www.keycloak.org/docs/latest/server_admin/#_service_accounts).

Client là danh tính workload, không đại diện một người dùng cuối đang đăng nhập. Audit nên ghi đúng service account thực thi, kèm mã yêu cầu và người khởi tạo nếu có bằng chứng nghiệp vụ liên quan.

### 3.3. Giới hạn role và permission

Có thể dùng role quản trị từ `realm-management` theo phạm vi đã xác định hoặc FGAP để giới hạn chi tiết hơn. Role `realm-admin` không phải cấu hình khởi đầu hợp lý cho mọi tác vụ tự động.

Nếu job chỉ đọc tập user được giao, thiết kế permission view/query tương ứng. Nếu job tạo hoặc sửa user, phân tích riêng quyền create/manage và các giới hạn của phiên bản. Không suy rằng quyền xem một tài nguyên luôn bao gồm quyền thay đổi nó.

Role quản trị rộng có thể làm bỏ qua các giới hạn fine-grained tương ứng. Vì vậy, rà soát cả gán trực tiếp, group và composite role trước khi kết luận một service account đã bị giới hạn.

## 4. Audience và scope Admin API phải đúng phiên bản

Một thay đổi quan trọng trong Keycloak 26.8.2 là Admin REST API thực thi audience check. Built-in client scope `kc-admin-api` thêm audience dạng URL Admin API của realm, được giải quyết từ cấu hình frontend URL. Token cần cả audience này và scope `kc-admin-api`.

Client tự tạo và service account cần được gắn client scope đó theo dạng default hoặc optional; với optional phải yêu cầu scope khi lấy token. Các client quản trị built-in được cập nhật theo cơ chế migration. Xem [Migrating to 26.8.2 – Admin REST API audience check](https://www.keycloak.org/docs/latest/upgrading/index.html).

Đây là yêu cầu có mốc phiên bản, không phải mô tả bất biến của mọi bản Keycloak cũ. Với bản phân phối hoặc nhánh có backport, kiểm tra hướng dẫn nâng cấp của chính bản đó.

Ví dụ trong realm workforce, audience được kỳ vọng theo cấu hình có thể là:

```text
https://id.example.test/admin/realms/workforce
```

Không giả định audience là client ID `directory-provisioner`, `realm-management` hoặc một chuỗi tự đặt `admin-api`. Cũng không chỉ thêm một Hardcoded Audience tùy ý rồi cho rằng tương đương hoàn toàn với yêu cầu built-in scope.

Hệ quả vận hành:

- Sau nâng cấp, custom client có thể lấy token thành công nhưng gọi Admin API bị `401` vì chưa có scope cần thiết.
- URL public/hostname/frontend URL phải nhất quán với kiến trúc và mapper liên quan.
- Cluster đang rolling upgrade có thể có node cấp token và node kiểm tra token ở trạng thái khác nhau; cần kiểm chứng theo hướng dẫn nâng cấp.
- Không chọn tắt kiểm tra audience như một cách sửa cấu hình mặc định của ứng dụng.

Yêu cầu mục đích token không thay thế kiểm tra quyền. Token có `kc-admin-api` vẫn có thể bị từ chối thao tác vì principal không có quyền.

## 5. Ví dụ lấy access token bằng client credentials

Ví dụ HTTP, giả định client đã được cấu hình và được phép yêu cầu scope:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: id.example.test
Authorization: Basic <base64-cua-client-id-va-client-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=kc-admin-api
```

Base64 trong Basic authentication là cách mã hóa biểu diễn, không bảo mật được secret nếu không có HTTPS. Phương thức xác thực client có thể khác theo deployment, như signed assertion; phải dùng đúng cấu hình client.

Response minh họa:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer",
  "scope": "kc-admin-api"
}
```

Đây không phải token thật; thời hạn chỉ là ví dụ. Không giả định client credentials luôn trả refresh token. Công cụ có thể lấy access token mới bằng credential client khi cần, theo cấu hình và chính sách của hệ thống.

Khi xử lý response:

1. Kiểm tra HTTP status và response có định dạng hợp lệ.
2. Chỉ sử dụng `access_token` theo `token_type` được hỗ trợ.
3. Ghi thời điểm hết hạn để điều phối lần xin tiếp theo.
4. Giữ token trong phạm vi server/process được bảo vệ.
5. Không in toàn bộ response ra console hoặc log CI.

Việc decode token có thể giúp chẩn đoán issuer, audience, scope và subject trong môi trường kiểm soát. Decode không phải bước tự cấp quyền hay thay cho validation phía Admin API.

## 6. Realm cấp token và realm mục tiêu không luôn là một

Các ví dụ trong bài chủ ý dùng service account của workforce để quản trị tài nguyên workforce. Mô hình quản trị qua master realm có cơ chế cấp quyền chéo realm riêng.

Cần ghi rõ:

```text
Token được cấp từ realm nào?
Principal và client tồn tại ở realm nào?
Admin API đang nhắm tới realm nào?
Quyền chéo realm, nếu có, đến từ đâu?
Audience/scope của mô hình phiên bản đó được tạo và kiểm tra ra sao?
```

Không thay đoạn `/admin/realms/workforce` thành một realm khác rồi kỳ vọng token tự mang quyền ở đích mới. Ngược lại, không ép mọi công cụ phải dùng master realm nếu nhiệm vụ chỉ cần quyền giới hạn trong một realm ứng dụng.

Khi xây công cụ đa realm, dùng danh mục đích được cấu hình. Không lấy URL server hoặc realm tùy ý từ input người dùng rồi gắn admin token vào request đi tới đích đó.

## 7. Bắt đầu bằng request đọc và dùng đúng định danh

Ví dụ liệt kê user theo trang:

```http
GET /admin/realms/workforce/users?first=0&max=50 HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Accept: application/json
```

Ví dụ đọc một user:

```http
GET /admin/realms/workforce/users/{user-id} HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Accept: application/json
```

Ví dụ tìm client:

```http
GET /admin/realms/workforce/clients?clientId=billing-portal HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Accept: application/json
```

Các điểm cần phân biệt:

| Giá trị | Ý nghĩa |
|---|---|
| `{realm}` trên các route này | Tên realm, không phải UUID realm |
| `{user-id}` | ID tài khoản, không mặc định là username/email |
| `clientId=billing-portal` trong query | Định danh client thân thiện để tìm kiếm |
| `{client-uuid}` trong route client chi tiết | ID tài nguyên nội bộ, khác `clientId` |

Tài liệu REST của Keycloak ghi rõ kiểu path/query và representation; đọc đúng operation thay vì suy từ tên placeholder ở ví dụ khác.

Không mặc định query luôn trả đúng một kết quả. Kiểm tra điều kiện lọc, semantics exact/search của phiên bản và số lượng kết quả trước khi thực hiện thay đổi theo ID.

### Pagination và quyền nhìn thấy

Dùng `first`, `max` hoặc cơ chế phân trang mà endpoint hỗ trợ; không giả định một request trả toàn bộ user. Với FGAP, danh sách có thể đã được lọc theo quyền.

Một lượt quét nhiều trang cũng không tự là snapshot nhất quán nếu có người dùng được thêm/xóa trong lúc chạy. Công cụ đồng bộ nên có chiến lược phát hiện trùng, đối chiếu lại và đánh giá thay đổi, thay vì suy ra mọi ID không thấy trong một lần quét đều đã bị xóa.

## 8. Ví dụ ghi cần có kế hoạch đối chiếu và xử lý trùng

Ví dụ tạo user mới trong môi trường thử nghiệm, sau khi công cụ đã được cấp đúng quyền:

```http
POST /admin/realms/workforce/users HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "username": "sample-provisioned-user",
  "enabled": false,
  "firstName": "Sample",
  "lastName": "User",
  "email": "sample-user@example.test"
}
```

Đây là ví dụ payload, không phải yêu cầu đang được thực hiện. Cần bổ sung/điều chỉnh theo User Profile và policy của realm. `enabled: false` là lựa chọn của tình huống minh họa, không thay thế toàn bộ quy trình onboarding.

Một create thành công có thể trả `201 Created` và Location trỏ tới user mới; không giả định luôn có body JSON chứa ID. Đối chiếu status, header và representation theo operation của phiên bản.

Quy trình nên:

1. Xác định khóa nghiệp vụ/idempotency ở phía công cụ provisioning.
2. Kiểm tra tài khoản hiện có theo tiêu chí đủ chặt.
3. Tạo tài khoản nếu đúng kế hoạch.
4. Lưu mapping tới user ID được tạo.
5. Readback các field thuộc trách nhiệm quản lý.
6. Thực hiện bước cấp quyền/kích hoạt tiếp theo theo quy trình riêng.

Kiểm tra trước rồi tạo không loại bỏ race condition: hai worker vẫn có thể cùng thấy chưa tồn tại. Cần xử lý conflict và đối chiếu tài khoản có thực sự thuộc cùng yêu cầu nghiệp vụ không.

Không tự ghép hai người dùng chỉ vì email giống nhau, và không ghi đè tài khoản hiện có để “khôi phục” một job tạo mới bị timeout.

### Cập nhật representation không đồng nghĩa JSON Patch

Với PUT/update, đọc semantics của field và endpoint. Các object, attributes, danh sách mapper hoặc cấu hình có thể có hành vi khác nhau; không gửi lại một GET representation đầy đủ chỉ vì tiện.

Đặc biệt, giá trị secret bị che trong response không phải secret thật để dùng cho mọi cập nhật. Chỉ quản lý những field thuộc trách nhiệm công cụ, giữ rõ quy trình thay đổi credential và kiểm chứng readback.

## 9. Xử lý lỗi theo tầng để tránh mở quyền hoặc lặp thao tác

| Kết quả | Hướng điều tra/xử lý |
|---|---|
| `400` | Kiểm tra dữ liệu, schema, policy và semantics operation |
| `401` | Token hết hạn/sai mục đích, thiếu audience/scope hoặc credential không được chấp nhận |
| `403` | Principal không có quyền tương ứng; không giải quyết mặc định bằng cấp realm-admin |
| `404` | Kiểm tra realm, ID nội bộ, route và quyền nhìn thấy theo hợp đồng |
| `409` | Xung đột trạng thái hoặc đối tượng trùng; đối chiếu trước khi quyết định tiếp |
| `429` nếu hạ tầng/endpoint trả | Tôn trọng giới hạn tải và Retry-After nếu có |
| Timeout/`5xx` | Phân biệt lỗi tạm thời với thao tác có thể đã hoàn tất ở server |

Một request GET có thể được retry có giới hạn khi lỗi tạm thời phù hợp. Một POST tạo user, gửi email hoặc xoay secret cần thận trọng hơn: mất response không chứng minh thao tác chưa xảy ra.

Pseudocode:

```text
result = sendPlannedAdminOperation(operation, currentToken)

if result proves token is no longer usable:
    obtainOneNewTokenIfAppropriate()
    retryOnlyIfOperationSemanticsAllow()
else if result is permissionDenied:
    stopAndReportMissingPermission()
else if result has unknownCompletion:
    readBackTargetStateUsingStableIdentity()
    reconcileBeforeAnyRetry()
else:
    handleAccordingToEndpointContract()
```

Đây là logic thiết kế, không phải thư viện Keycloak. Không dùng vòng retry vô hạn hoặc tự đổi sang tài khoản quản trị cao hơn khi có lỗi.

Với `204 No Content`, không cố parse body JSON. Với response lỗi, lưu mã nguyên nhân đã che dữ liệu nhạy cảm và correlation ID nếu có.

## 10. Token cache và HTTP client cần giới hạn phạm vi

Một công cụ gọi nhiều request không nên xin token ở mỗi lần gọi nếu token hiện tại vẫn dùng được theo chính sách. Nhưng cache phải gắn với đúng issuer/realm, client và mục đích/scope; không dùng chung token vô tình giữa các môi trường hoặc tác vụ có phạm vi khác nhau.

Các yêu cầu thiết kế:

- Xin token mới trước khi hết hạn với ngưỡng nhỏ phù hợp, không giả định đồng hồ luôn khớp tuyệt đối.
- Điều phối các worker đồng thời để tránh bùng nổ request token.
- Khi quyền/credential thay đổi, xử lý lại cache theo chính sách và kiểm chứng hiệu lực.
- Giới hạn timeout, số kết nối, kích thước response và retry.
- Không tự theo redirect sang host khác kèm Authorization header.
- Chỉ gọi những server/realm được cấu hình cho tác vụ.

TLS cần được xác minh đúng. Không thêm tùy chọn bỏ kiểm tra chứng thư để sửa lỗi môi trường mà chưa giải quyết nguồn tin cậy CA/hostname.

Với đa tenant, một admin token có quyền trên nhiều tài nguyên càng cần một lớp kế hoạch thao tác rõ ràng. Hệ thống gọi phải xác minh tenant/organization và đối tượng đã được phê duyệt trước khi gọi Admin API; không biến token đặc quyền thành proxy quản trị tùy ý cho frontend.

## 11. Audit, secret và vòng đời công cụ

Những gì nên ghi:

```text
Mã yêu cầu hoặc job
Principal/service account thực thi
Realm đích và resource ID
Operation cùng các field được quản lý đã che dữ liệu nhạy cảm
Trạng thái HTTP, kết quả đối chiếu và thời điểm
Phiên bản cấu hình/công cụ và correlation ID
```

Những gì cần tránh trong log/artifact:

```text
Client secret
Access token/refresh token đầy đủ
Authorization header
Mật khẩu mới
Response có dữ liệu cá nhân không cần cho điều tra
```

Cấu hình admin events phía Keycloak và log phía công cụ nên hỗ trợ đối chiếu, nhưng phải xét dữ liệu representation có thể nhạy cảm. Thay đổi quyền của service account, xoay secret và gỡ quyền khi tác vụ ngừng sử dụng cần có chủ sở hữu.

Tách môi trường và credential cho development, staging, production. Không để một lỗi cấu hình base URL khiến job thử nghiệm sử dụng token quản trị production.

## 12. Bộ kiểm chứng tối thiểu trước khi vận hành

Bảng sau là tiêu chí kiểm chứng đề xuất, chưa phải kết quả chạy thử thực tế trong bài học.

| Ca | Kết quả mong đợi |
|---|---|
| Client lấy token nhưng chưa có quyền quản trị | Admin operation bị từ chối |
| Token đúng quyền nhưng thiếu scope/audience theo bản yêu cầu | Bị từ chối, xác định đúng nguyên nhân `401` |
| Token đúng mục đích nhưng không đủ operation/resource | Bị từ chối phân quyền |
| GET tài nguyên được phép | Trả đúng representation và phạm vi nhìn thấy |
| Thay realm hoặc ID sang tài nguyên ngoài quyền | Không tác động/đọc trái phép |
| Query trả nhiều kết quả | Công cụ không tự chọn nhầm đối tượng để sửa |
| Danh sách vượt một trang | Công cụ xử lý phân trang và thay đổi đồng thời đúng thiết kế |
| Tạo user trùng hoặc hai worker tạo cùng lúc | Conflict được đối chiếu, không ghi đè sai danh tính |
| POST đã xong nhưng response bị mất | Retry không tạo thêm tác dụng ngoài kế hoạch |
| Response `204` | Không phát sinh lỗi parse JSON giả |
| Credential bị xoay hoặc quyền bị thu hồi | Công cụ dừng/đổi token đúng quy trình, không fallback toàn quyền |
| Nâng cấp Keycloak | Schema, yêu cầu token và quyền operation vẫn được kiểm chứng |

Một tích hợp Admin REST API tốt giữ rõ bốn mối liên hệ: token được cấp cho mục đích nào, principal có quyền gì, request nhắm tài nguyên nào và kết quả thực tế đã xảy ra ra sao. Token quản trị khi đó phục vụ một công việc có phạm vi, có thể đối chiếu và thu hồi, thay vì trở thành credential toàn quyền được dùng chung trong hệ thống.