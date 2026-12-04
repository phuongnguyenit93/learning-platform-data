# Giám sát lỗi và thu hồi credential client bị lộ

Trong OAuth 2.0 và OpenID Connect (OIDC), **client credential** là thông tin hoặc khóa chứng minh danh tính của một OAuth client khi client cần xác thực với Authorization Server (AS). Credential có thể là client secret, private key dùng cho `private_key_jwt`, chứng thư TLS dùng cho mTLS hoặc một cơ chế xác thực khác được đăng ký. Nếu credential bị lộ, kẻ tấn công có thể giả mạo client, xin token bằng quyền được cấp cho client hoặc sử dụng refresh token/grant đã đánh cắp trong phạm vi chính sách cho phép.

Vì vậy, hệ thống cần giám sát lỗi xác thực client, phát hiện dấu hiệu sử dụng bất thường, quản lý vòng đời credential và có quy trình thu hồi/luân chuyển khẩn cấp. Việc thu hồi credential ngăn các lần xác thực client tiếp theo bằng credential đó, nhưng không tự động bảo đảm mọi access token đã phát hành mất hiệu lực tức thì. Cần phối hợp với quản lý grant, refresh token, token revocation và Resource Server để giới hạn thời gian ảnh hưởng.

Bài học thuộc phạm vi OAuth 2.0/OIDC tổng quát, áp dụng cho web server, SPA, native app, workload, API và dịch vụ. Các nguyên tắc không phụ thuộc Java, Spring hoặc một framework cụ thể.

## 1. Client credential là gì?

OAuth client là ứng dụng xin quyền truy cập tài nguyên thông qua Authorization Server. Với **confidential client**, AS có thể xác thực client tại token endpoint bằng một credential đã đăng ký. Credential chứng minh client đang gửi yêu cầu là client tương ứng; nó không chứng minh người dùng cuối đã xác thực và cũng không thay thế access token.

Các loại credential/phương thức thường gặp:

| Phương thức | Cách chứng minh client | Điểm cần bảo vệ |
| --- | --- | --- |
| `client_secret_basic` | Gửi `client_id` và `client_secret` qua HTTP Basic tại token endpoint. | Secret phải được lưu trong backend/secret manager; không nhúng vào ứng dụng phân phối công khai. |
| `client_secret_post` | Gửi secret trong request body. | Dễ bị lộ qua body logging; chỉ dùng khi AS/client buộc phải hỗ trợ và phải redaction nghiêm ngặt. |
| `private_key_jwt` | Client ký JWT assertion bằng private key; AS xác minh bằng public key đã đăng ký. | Bảo vệ private key, quản lý `kid`, thời hạn assertion và chống replay bằng `jti`. |
| mTLS (`tls_client_auth` hoặc `self_signed_tls_client_auth`) | Client chứng minh quyền sở hữu private key của chứng thư TLS trong kết nối. | Quản lý private key, chứng thư, chuỗi tin cậy, thời hạn và quy trình thu hồi chứng thư. |
| `none` | Client không có client authentication secret/key tại token endpoint. | Dành cho public client; phải dùng biện pháp phù hợp như Authorization Code Flow với PKCE và không giả vờ bảo vệ bằng secret nhúng trong app. |

AS có thể công bố phương thức được hỗ trợ trong metadata, chẳng hạn `token_endpoint_auth_methods_supported`. Client phải dùng đúng phương thức đã đăng ký. Không tự chuyển sang phương thức yếu hơn khi xác thực thất bại.

### 1.1. Client ID không phải bí mật

`client_id` là định danh của client và thường xuất hiện trong authorization request, log hoặc cấu hình ứng dụng. Nó không phải credential xác thực. Việc lộ `client_id` tự nó không tương đương lộ `client_secret` hoặc private key.

Tuy nhiên, client ID vẫn là dữ liệu hữu ích để phân tích hoạt động và xác định mục tiêu. Không nên coi client ID là mật khẩu hoặc dùng nó làm bằng chứng rằng request đến từ client hợp lệ.

### 1.2. Public client không thể giữ bí mật lâu dài

Ứng dụng native, SPA chạy trong trình duyệt và ứng dụng phân phối đến thiết bị người dùng thường không thể giữ một secret dùng chung an toàn. Secret được đóng gói trong binary, JavaScript hoặc file cấu hình phía client có thể bị trích xuất. Những client này thường đăng ký phương thức `none`, dùng Authorization Code Flow với PKCE và áp dụng redirect URI/deep link an toàn.

Không tạo một `client_secret` chung rồi nhúng vào ứng dụng mobile hoặc SPA với giả định rằng obfuscation sẽ giữ bí mật. Nếu cần một backend giữ credential, hãy đặt credential ở backend/BFF và để ứng dụng công khai gọi backend theo một cơ chế bảo vệ phù hợp.

## 2. Phân biệt lỗi xác thực client với lỗi xác thực người dùng

Một hệ thống OIDC có nhiều lớp xác thực. Giám sát cần phân biệt lỗi ở token endpoint, authorization endpoint, Resource Server và phiên người dùng để tránh điều tra sai nguyên nhân.

| Tình huống | Lớp xảy ra | Dấu hiệu thường gặp | Cách xử lý ban đầu |
| --- | --- | --- | --- |
| Secret sai, key không khớp hoặc chứng thư không được tin cậy | Client authentication tại AS | `invalid_client` hoặc lỗi TLS/xác thực theo triển khai. | Kiểm tra credential version, phương thức, cấu hình và nguồn request. |
| Client không được phép dùng grant/flow | Chính sách client tại AS | Có thể là `unauthorized_client` hoặc lỗi tương ứng. | Kiểm tra đăng ký client và grant được phép. |
| Authorization code/refresh token sai, hết hạn hoặc đã dùng | Grant/token | `invalid_grant`. | Kiểm tra trạng thái giao dịch, rotation và dấu hiệu replay. |
| Scope không được cấp hoặc không hợp lệ | Yêu cầu quyền | `invalid_scope` hoặc lỗi scope tương ứng. | Kiểm tra scope được đăng ký/cấp consent. |
| Access token không hợp lệ tại API | Resource Server | Thường là `401` với `invalid_token` hoặc phản hồi tương ứng. | Kiểm tra issuer, audience, chữ ký, thời hạn và trạng thái token. |
| Token hợp lệ nhưng không đủ quyền | Resource Server | Thường là `403` hoặc `insufficient_scope`. | Kiểm tra scope, role và policy tài nguyên. |
| Người dùng nhập sai mật khẩu/MFA thất bại | Xác thực người dùng tại OP | Lỗi trong luồng đăng nhập, không nhất thiết là `invalid_client`. | Kiểm tra chính sách đăng nhập và bảo vệ tài khoản người dùng. |

Không phải mọi nhà cung cấp đều trả cùng HTTP status hoặc error body. Dùng error code theo giao thức và tài liệu của AS, đồng thời tránh suy luận rằng mọi `401` đều do client secret sai. Một client hợp lệ vẫn có thể nhận `invalid_grant` vì code hoặc refresh token đã hết hạn.

## 3. Ghi nhận sự kiện xác thực client an toàn

Log là nguồn dữ liệu quan trọng để phát hiện credential bị lộ, nhưng log cũng có thể trở thành nơi làm lộ credential. Không ghi nguyên văn `Authorization` header, client secret, JWT assertion, access token, refresh token, ID token, cookie hoặc registration access token.

### 3.1. Trường nên ghi

Một sự kiện xác thực client có thể ghi:

- `timestamp` theo UTC và mã tương quan request.
- `client_id` và môi trường (`prod`, `staging`, `dev`).
- `token_endpoint_auth_method` hoặc phương thức được dùng.
- `credential_version_id`, `kid` hoặc số serial chứng thư; đây là định danh phiên bản, không phải private key/secret.
- Endpoint, grant type và kết quả.
- Error code đã chuẩn hóa, không phải toàn bộ request body.
- IP nguồn, ASN, vùng địa lý gần đúng hoặc workload identity nếu chính sách cho phép.
- User-agent/service name ở mức cần thiết.
- Request ID của gateway, AS và workload để đối chiếu.
- Tần suất, số lần thất bại và số token phát hành trong khoảng thời gian.

Chỉ thu thập dữ liệu mạng/thiết bị ở mức phục vụ bảo mật, tuân thủ chính sách quyền riêng tư và thời hạn lưu. Không lưu fingerprint thiết bị quá mức hoặc dữ liệu cá nhân không cần thiết.

### 3.2. Ví dụ log không chứa bí mật

```json
{
  "event": "oauth_client_authentication_failed",
  "timestamp": "2026-12-04T10:35:12Z",
  "request_id": "req-6c29f1",
  "client_id": "billing-worker",
  "environment": "production",
  "auth_method": "private_key_jwt",
  "credential_version_id": "signing-key-2026-02",
  "grant_type": "client_credentials",
  "error_code": "invalid_client",
  "source_network": "203.0.113.0/24",
  "result": "rejected"
}
```

Ví dụ không chứa private key, client assertion, secret, token hoặc Authorization header. IP trong ví dụ là địa chỉ tài liệu minh họa.

### 3.3. Redaction tại mọi tầng

Redaction cần thực hiện tại reverse proxy, API gateway, load balancer, application logger, tracing agent, error reporting, APM và hệ thống hỗ trợ khách hàng. Chỉ redaction trong ứng dụng có thể chưa đủ nếu proxy ghi request trước khi ứng dụng nhận.

Các trường cần lọc hoặc loại bỏ:

- `Authorization`, `Proxy-Authorization` và cookie chứa session.
- `client_secret`, `client_assertion`, `assertion` và private key material.
- `access_token`, `refresh_token`, `id_token`, `token` và `code`.
- `registration_access_token` hoặc secret dùng để quản lý dynamic client registration.
- Request/response body của token, revocation, introspection và endpoint đăng ký khi có credential.

Không đưa token vào URL query string. Nếu hệ thống cũ buộc phải xử lý URL chứa dữ liệu nhạy cảm, cần loại bỏ query khỏi access log, analytics, Referer và trace; ưu tiên chuyển sang header/body theo giao thức.

## 4. Tín hiệu giám sát và phát hiện bất thường

Một credential bị lộ có thể được dùng ngay, dùng sau một khoảng thời gian hoặc chỉ được thử trên một số endpoint. Không dựa vào một dấu hiệu duy nhất. Kết hợp tần suất lỗi, nguồn mạng, thời điểm, grant type, credential version và lượng token phát hành để phát hiện.

| Tín hiệu | Ví dụ | Ý nghĩa có thể có |
| --- | --- | --- |
| Tăng đột biến `invalid_client` | Một client có hàng trăm lần thất bại trong vài phút. | Secret bị thay sai, cấu hình rollout lỗi hoặc kẻ tấn công thử credential. |
| Nguồn mới bất thường | Client vốn chỉ chạy trong cloud region A nhưng xuất hiện từ ASN/region khác. | Credential bị sao chép hoặc workload mới chưa được đăng ký. |
| Nhiều credential version trong thời gian ngắn | Một client thử key cũ và key mới xen kẽ bất thường. | Rotation lỗi, deployment không đồng nhất hoặc key cũ bị sử dụng lại. |
| Tăng số token cấp thành công | Client Credentials phát hành token nhiều lần vượt baseline. | Workload bị lạm dụng, retry loop hoặc credential bị chiếm. |
| Grant type thay đổi | Client vốn dùng `client_credentials` đột nhiên thử grant khác. | Cấu hình sai hoặc hành vi không đúng mục đích đăng ký. |
| Lỗi assertion JWT | `iss`, `sub`, `aud`, `exp`, `jti` không hợp lệ hoặc `kid` lạ. | Key mismatch, clock skew, replay hoặc private key bị sử dụng ngoài dự kiến. |
| mTLS certificate bất thường | Serial/fingerprint mới hoặc chứng thư sắp hết hạn bị từ chối. | Rotation chưa hoàn tất, chứng thư bị sao chép hoặc cấu hình trust sai. |
| Tăng yêu cầu revocation/introspection | Nhiều request đến endpoint nhạy cảm từ nguồn lạ. | Hoạt động điều tra, lạm dụng endpoint hoặc lỗi tích hợp. |

### 4.1. Thiết lập baseline

Baseline nên phản ánh cách client thực sự vận hành:

- Nguồn mạng, workload identity, region hoặc cụm triển khai hợp lệ.
- Khung giờ hoạt động và lịch batch/job.
- Grant type, scope, audience và endpoint thường dùng.
- Số lần cấp token, tần suất refresh và tỷ lệ lỗi bình thường.
- Credential version/kid/certificate serial đang được triển khai.
- Thời gian triển khai release và lịch rotation đã được phê duyệt.

Baseline không phải allowlist bất biến. Workload có thể di chuyển hoặc mở rộng hợp lệ; thay đổi phải được cập nhật có kiểm soát và có audit trail. Không tự động khóa client chỉ vì IP thay đổi nếu kiến trúc có NAT, autoscaling hoặc egress gateway động.

### 4.2. Phân biệt lỗi cấu hình và hành vi tấn công

Một rollout có thể làm toàn bộ instance dùng secret mới trong khi một số instance vẫn dùng secret cũ. Kết quả là `invalid_client` tăng đột biến dù không có kẻ tấn công. Ngược lại, kẻ tấn công có thể dùng credential bị lộ từ nguồn mạng hợp lệ hoặc trong thời gian hoạt động bình thường.

Khi điều tra, đối chiếu thời điểm deploy, phiên bản cấu hình, credential version ID, nguồn request, số lần thành công và các thay đổi đăng ký client. Không ghi credential thô để so sánh; dùng version ID hoặc key ID đã đăng ký.

## 5. Chỉ số và cảnh báo vận hành

Các chỉ số hữu ích gồm:

| Chỉ số | Cách tính | Cảnh báo gợi ý |
| --- | --- | --- |
| Client auth failure rate | Số lần xác thực client thất bại / tổng lần xác thực theo client và auth method. | Tăng vượt baseline trong cửa sổ thời gian. |
| `invalid_client` count | Số lỗi `invalid_client` theo client, nguồn và credential version. | Có burst hoặc nguồn chưa từng thấy. |
| Token issuance rate | Số token được cấp theo client, grant type và audience. | Tăng bất thường hoặc scope/audience khác baseline. |
| Credential age | Thời gian kể từ khi secret/key/certificate được tạo hoặc thay gần nhất. | Credential vượt chính sách vòng đời hoặc sắp hết hạn. |
| Rotation completion | Tỷ lệ instance đã dùng credential version mới. | Còn instance dùng version cũ sau thời hạn rollout. |
| Revocation latency | Thời gian từ yêu cầu revoke đến khi hệ thống ngừng chấp nhận credential/token liên quan. | Vượt mục tiêu ứng phó đã định. |
| Assertion replay detection | Số `jti` trùng trong khoảng thời gian chống replay. | Bất kỳ replay hợp lệ về cấu trúc hoặc tăng bất thường. |

Không dùng một ngưỡng cố định cho mọi client. Một batch worker chạy một lần mỗi ngày có profile khác API gateway phục vụ hàng nghìn request mỗi phút. Cảnh báo cần có phân nhóm theo client, môi trường, grant và auth method.

### 5.1. Mức độ cảnh báo

- **Thông tin:** credential sắp hết hạn, rotation đã hoàn tất, thay đổi cấu hình được phê duyệt.
- **Cảnh báo:** tỷ lệ lỗi tăng, một số instance còn dùng credential cũ, nguồn request mới nhưng chưa có thành công bất thường.
- **Nghiêm trọng:** credential bị xác nhận lộ, xác thực thành công từ nguồn trái phép, private key bị công khai, refresh token family bị reuse hoặc token phát hành bất thường.

Đối với cảnh báo nghiêm trọng, cần quy trình on-call và người có quyền vô hiệu hóa client/credential. Không gửi secret hoặc token vào ticket, chat hay thông báo cảnh báo.

## 6. Quản lý credential theo vòng đời

Credential client cần có chủ sở hữu, mục đích, môi trường, thời hạn và quy trình thay đổi rõ ràng. Tránh secret không rõ nguồn gốc hoặc credential dùng chung cho nhiều dịch vụ.

Một bản ghi quản lý credential có thể gồm:

| Thuộc tính | Ví dụ | Lưu ý |
| --- | --- | --- |
| Client ID | `billing-worker` | Định danh công khai của client. |
| Credential version | `secret-v4` | Mã phiên bản không nhạy cảm. |
| Auth method | `client_secret_basic` | Phải khớp cấu hình AS. |
| Owner | `billing-platform` | Nhóm chịu trách nhiệm vận hành. |
| Environment | `production` | Không dùng chung credential giữa prod và dev. |
| Created/expiry time | Ngày tạo và hạn thay | Cảnh báo trước khi hết hạn. |
| Deployment scope | Các workload/cluster được phép | Giới hạn nơi có thể đọc credential. |
| Status | `ACTIVE`, `ROTATING`, `REVOKED` | Chuyển trạng thái có audit. |

### 6.1. Lưu trữ

- Dùng secret manager, HSM, KMS hoặc kho credential được quản lý phù hợp với loại credential.
- Giới hạn quyền đọc theo workload identity và least privilege.
- Tách môi trường dev, test, staging và production.
- Không commit secret vào Git, image container, file cấu hình phân phối hoặc pipeline log.
- Không đưa private key vào biến môi trường hoặc file tạm nếu nền tảng có cơ chế an toàn hơn.
- Mã hóa backup và kiểm soát ai có thể export/restore credential.
- Có audit cho thao tác đọc, tạo, rotate, disable và revoke.

### 6.2. Quyền hạn tối thiểu của client

Credential bị lộ nguy hiểm đến đâu phụ thuộc quyền của client. Hạn chế grant type, scope, audience, redirect URI, nguồn mạng và quyền quản trị ở mức cần thiết. Client Credentials nên đại diện cho workload/service cụ thể, không dùng một client có quyền quản trị toàn hệ thống cho mọi job.

Tách client theo dịch vụ hoặc ranh giới tin cậy để một credential bị lộ không ảnh hưởng mọi workload. Không chia sẻ secret giữa production và non-production.

## 7. Luân chuyển client secret

Rotation định kỳ giảm thời gian sử dụng một secret. Rotation khẩn cấp được dùng khi nghi ngờ hoặc xác nhận secret bị lộ. Nếu AS hỗ trợ nhiều secret còn hiệu lực trong một giai đoạn, có thể dùng quy trình overlap để tránh downtime.

### 7.1. Rotation có overlap

1. Tạo secret mới tại AS hoặc hệ thống quản lý client theo cơ chế được hỗ trợ.
2. Lưu secret mới vào secret manager với credential version ID mới.
3. Cấp quyền đọc secret mới cho workload được phép.
4. Triển khai workload đọc secret mới; theo dõi tỷ lệ `invalid_client` và token issuance.
5. Xác nhận toàn bộ instance đã dùng secret mới và không còn request hợp lệ dùng version cũ.
6. Thu hồi secret cũ tại AS.
7. Xác nhận secret cũ bị từ chối và secret mới vẫn hoạt động.
8. Đóng rotation, lưu audit event và cập nhật inventory.

```mermaid
flowchart TD
    A[Credential v1 đang hoạt động] --> B[Tạo credential v2]
    B --> C[Lưu v2 trong secret manager]
    C --> D[Rollout workload dùng v2]
    D --> E{Tất cả instance đã chuyển?}
    E -- Chưa --> F[Điều tra instance cũ và lỗi cấu hình]
    F --> D
    E -- Rồi --> G[Thu hồi v1 tại Authorization Server]
    G --> H[Kiểm thử v1 bị từ chối, v2 thành công]
    H --> I[Đóng rotation và lưu audit]
```

Không phải AS nào cũng hỗ trợ hai secret đồng thời. Nếu chỉ hỗ trợ một secret, cần lập kế hoạch thời gian chuyển đổi, cơ chế rollout đồng bộ hoặc một cửa sổ bảo trì. Không tự giả định overlap có sẵn.

### 7.2. Rotation khẩn cấp

Nếu credential bị lộ, không kéo dài thời gian overlap chỉ để tránh gián đoạn. Ưu tiên chặn việc sử dụng credential cũ, tạo credential mới từ nguồn tin cậy, cập nhật workload và thu hồi credential bị lộ. Nếu cần, tạm disable client để ngăn phát hành token mới trong lúc điều tra.

## 8. Luân chuyển khóa cho `private_key_jwt`

Với `private_key_jwt`, client ký client assertion bằng private key. AS dùng public key đã đăng ký (thường qua JWKS hoặc metadata đăng ký) để xác minh. Khi private key bị lộ, kẻ tấn công có thể ký assertion giả mạo client cho đến khi AS ngừng tin public key tương ứng.

### 8.1. Quản lý `kid` và JWKS

- Mỗi khóa có `kid` duy nhất trong tập khóa liên quan và được quản lý trong inventory.
- Private key chỉ nằm trong HSM/KMS hoặc secret store phù hợp; không công bố private key qua JWKS.
- Public JWK được công bố qua kênh đã đăng ký và được bảo vệ tính toàn vẹn.
- Assertion dùng `iss` và `sub` đúng client ID, `aud` đúng token endpoint/AS theo cấu hình, `exp` ngắn và `jti` duy nhất.
- AS kiểm tra replay `jti` trong cửa sổ thời gian phù hợp.
- Đồng bộ thời gian hệ thống để tránh lỗi assertion do clock skew.

### 8.2. Rotation có kế hoạch

1. Tạo key pair mới trong HSM/KMS.
2. Công bố public key mới với `kid` mới theo cơ chế đăng ký/JWKS đã thỏa thuận.
3. Chờ AS nhận và tin public key mới; tính đến cache JWKS và thời gian phân phối.
4. Chuyển workload sang ký bằng private key mới.
5. Theo dõi xác thực bằng `kid` mới và lỗi assertion.
6. Gỡ public key cũ khỏi đăng ký khi chắc chắn không còn workload hợp lệ dùng nó.
7. Hủy hoặc lưu trữ private key cũ theo chính sách và yêu cầu điều tra.

### 8.3. Khi private key bị lộ

- Disable hoặc gỡ public JWK tương ứng khỏi cấu hình client tại AS càng sớm càng tốt.
- Nếu AS hỗ trợ, vô hiệu hóa client hoặc phương thức `private_key_jwt` trong khi containment.
- Tạo key pair mới từ HSM/KMS sạch; không tái sử dụng private key cũ.
- Cập nhật workload, xác minh `kid` mới và thu hồi key cũ.
- Kiểm tra log assertion, token issuance, IP/ASN, audience và grant trong khoảng thời gian bị ảnh hưởng.
- Đánh giá token/grant đã được cấp và thực hiện revocation hoặc chặn tại Resource Server nếu cần.

Không chỉ xóa file private key khỏi repository rồi coi sự cố đã kết thúc. Public key cũ vẫn có thể được AS tin cậy cho đến khi bị gỡ/thu hồi ở phía đăng ký client.

## 9. Luân chuyển chứng thư mTLS

Với mTLS client authentication, AS xác thực client dựa trên chứng thư TLS và quan hệ với private key tương ứng. Việc đổi chứng thư cần cập nhật cả client và trust/registration phía AS.

### 9.1. Rotation có kế hoạch

1. Phát hành chứng thư mới từ CA hoặc quy trình tự ký được AS tin cậy.
2. Đăng ký certificate/public key mới theo phương thức mTLS đã cấu hình.
3. Triển khai chứng thư và private key mới đến workload được phép.
4. Xác minh TLS handshake và client authentication thành công.
5. Theo dõi serial/fingerprint chứng thư đang sử dụng.
6. Thu hồi hoặc gỡ chứng thư cũ sau khi rollout hoàn tất.
7. Kiểm tra CRL/OCSP hoặc cơ chế trust status mà hạ tầng sử dụng.

### 9.2. Khi chứng thư hoặc private key bị lộ

- Thu hồi chứng thư tại CA hoặc gỡ khỏi trust/registration của AS.
- Chặn serial/fingerprint bị lộ nếu gateway/AS có cơ chế denylist.
- Phát hành chứng thư mới và thay private key; không chỉ gia hạn chứng thư cũ với cùng private key đã lộ.
- Cập nhật workload và xác nhận chứng thư cũ không còn được chấp nhận.
- Đánh giá liệu chứng thư có được dùng ở hệ thống khác hay không; nếu dùng chung, mở rộng phạm vi ứng phó.

Thu hồi chứng thư ở CA có thể không lập tức có hiệu lực ở mọi thành phần nếu chúng cache trạng thái hoặc không kiểm tra revocation. Cần xác nhận cách AS/gateway cập nhật trust và đo thời gian propagation.

## 10. Quy trình ứng phó khi credential client bị lộ

Khi có dấu hiệu credential bị công khai, cần phân loại nhanh loại credential, client, môi trường và quyền có thể bị ảnh hưởng. Quy trình sau là khung vận hành; điều chỉnh theo năng lực AS và mức độ nghiêm trọng.

### Bước 1: Xác nhận và khoanh vùng

- Xác định client ID, môi trường, credential version, auth method và owner.
- Xác định credential là secret, private key, chứng thư hay registration access token.
- Xác định nơi bị lộ: repository, image, CI/CD log, ticket, chat, artifact, endpoint công khai hoặc máy bị xâm nhập.
- Ghi nhận thời điểm phát hiện, khoảng thời gian có thể bị lộ và các hệ thống chứa bản sao.
- Không sao chép credential vào ticket/chat để “xác minh”; dùng version ID, key ID hoặc vị trí bằng chứng đã kiểm soát.

### Bước 2: Containment

- Nếu có dấu hiệu đang bị lạm dụng, disable client hoặc credential bị ảnh hưởng tại AS ngay khi có thể.
- Thu hồi secret cũ, gỡ public key tương ứng hoặc thu hồi chứng thư tùy loại credential.
- Chặn nguồn request bất thường ở gateway/WAF/network control khi có bằng chứng đủ tin cậy.
- Tạm dừng workload bị xâm nhập hoặc cách ly môi trường nếu credential có thể bị lấy từ runtime.
- Nếu một client có nhiều credential, chỉ giữ lại credential sạch đã xác minh; không để credential nghi ngờ tiếp tục hoạt động vì mục tiêu uptime.

### Bước 3: Xoay credential sạch

- Tạo secret/key/certificate mới trong hệ thống quản lý tin cậy.
- Cập nhật client registration và workload.
- Dùng credential version ID/kid/serial mới để xác nhận rollout.
- Kiểm thử token request hợp lệ và xác nhận credential cũ bị từ chối.
- Nếu cần giữ dịch vụ, chỉ cho phép credential mới sau khi đã kiểm tra nguồn triển khai và quyền truy cập.

### Bước 4: Đánh giá token và grant đã phát hành

- Liệt kê token/grant được cấp cho client trong khoảng thời gian có thể bị ảnh hưởng.
- Thu hồi refresh token và grant liên quan nếu có cơ sở nghi ngờ bị lạm dụng.
- Dùng token revocation/introspection hoặc denylist tại Resource Server nếu cần chặn access token còn hiệu lực.
- Đánh giá token theo audience, scope, subject/workload và API đã truy cập.
- Nếu AS chỉ phát hành JWT access token tự chứa và Resource Server không kiểm tra trạng thái, xác định thời gian tối đa token cũ còn được chấp nhận.

### Bước 5: Điều tra và khôi phục

- Đối chiếu log token endpoint, gateway, AS, Resource Server, secret manager, CI/CD và cloud audit.
- Tìm dấu hiệu sử dụng credential từ nguồn lạ, token issuance tăng, scope/audience bất thường hoặc truy cập tài nguyên không đúng mục đích.
- Kiểm tra liệu credential có được dùng chung ở dịch vụ khác; thay đổi các bản sao liên quan.
- Khôi phục workload từ artifact/cấu hình sạch; loại bỏ đường xâm nhập khiến credential bị lấy.
- Theo dõi chặt chẽ sau khôi phục và đặt cảnh báo cho credential version mới.

### Bước 6: Đóng sự cố

- Lưu timeline, phạm vi, hành động containment, kết quả revoke và thời điểm credential cũ bị từ chối.
- Ghi nhận token/grant bị ảnh hưởng, API truy cập và dữ liệu có khả năng bị đọc/thay đổi.
- Cập nhật inventory, owner, rotation schedule và runbook.
- Rà soát nguyên nhân gốc: secret trong Git, log thiếu redaction, quyền secret manager quá rộng, credential dùng chung hoặc không có cảnh báo.
- Thực hiện cải tiến và kiểm thử lại quy trình thu hồi.

```mermaid
flowchart TD
    A[Phát hiện credential có thể bị lộ] --> B[Phân loại client, credential và phạm vi]
    B --> C{Có dấu hiệu lạm dụng đang diễn ra?}
    C -- Có --> D[Disable client/credential và containment]
    C -- Chưa rõ --> E[Điều tra nhanh với log đã redaction]
    E --> D
    D --> F[Tạo credential sạch và cập nhật workload]
    F --> G[Kiểm thử credential mới, xác nhận credential cũ bị từ chối]
    G --> H[Đánh giá token, refresh token và grant đã cấp]
    H --> I[Revoke hoặc chặn token còn hiệu lực khi cần]
    I --> J[Điều tra, khôi phục và theo dõi]
    J --> K[Cập nhật runbook và đóng sự cố]
```

## 11. Thu hồi credential, client, grant và token

Các thao tác sau có phạm vi khác nhau:

| Thao tác | Tác động chính | Không nên giả định |
| --- | --- | --- |
| Revoke client secret/key/certificate | Credential đó không còn được dùng để xác thực client sau khi AS áp dụng thay đổi. | Access token đã cấp tự động mất hiệu lực. |
| Disable client | Ngăn client thực hiện các hoạt động mới theo chính sách AS. | Mọi Resource Server lập tức từ chối token cũ nếu không kiểm tra trạng thái. |
| Revoke refresh token | Ngăn dùng refresh token bị thu hồi để xin token mới. | Access token đã cấp trước đó lập tức mất hiệu lực. |
| Revoke grant/authorization | Thu hồi quyền đã cấp theo phạm vi AS hỗ trợ. | Mọi hệ thống đã cache quyền đều biết ngay nếu không có propagation. |
| Revoke access token | Yêu cầu AS đánh dấu token không còn hợp lệ theo RFC 7009 và triển khai. | Resource Server offline hoặc chỉ kiểm tra JWT cục bộ sẽ tự biết ngay. |
| Revoke certificate tại CA | Đánh dấu chứng thư không còn tin cậy theo PKI. | Mọi TLS verifier cập nhật trạng thái tức thì. |

OAuth Token Revocation (RFC 7009) cung cấp endpoint để client yêu cầu thu hồi token. Client cần dùng endpoint đã công bố, HTTPS và xác thực theo yêu cầu. Cách AS xử lý token liên quan, grant hoặc refresh token family có thể phụ thuộc đặc tả và chính sách triển khai.

### 11.1. Token đã cấp trước thời điểm credential bị lộ

Credential client thường được dùng để xin token mới. Sau khi token được phát hành, Resource Server kiểm tra token theo cơ chế riêng. Nếu access token là JWT tự chứa và Resource Server chỉ xác minh chữ ký/claim, việc thu hồi client secret không nhất thiết làm token đó mất hiệu lực trước `exp`.

Các lựa chọn giảm thời gian ảnh hưởng:

- Access token có thời hạn ngắn phù hợp với mức rủi ro.
- Token introspection để Resource Server hỏi trạng thái token tại AS.
- Denylist hoặc session/grant state được chia sẻ đến Resource Server.
- Thu hồi refresh token/grant để ngăn cấp token mới.
- Chặn audience/scope hoặc client cụ thể tại gateway/policy engine khi sự cố nghiêm trọng.

Lựa chọn phụ thuộc yêu cầu độ sẵn sàng, độ trễ, khả năng kết nối AS và mức độ cần thu hồi tức thời. Phải kiểm thử propagation thực tế, không chỉ dựa vào thông báo API thành công.

## 12. Dynamic Client Registration và credential quản trị

Nếu AS hỗ trợ Dynamic Client Registration (DCR), registration access token có thể cho phép đọc hoặc cập nhật metadata đăng ký client. Token này có thể nguy hiểm tương đương credential quản trị client và phải được bảo vệ như bí mật.

Không ghi registration access token vào log hoặc chia sẻ qua ticket/chat. Hạn chế quyền và thời hạn theo khả năng của AS. Khi token bị lộ, thu hồi hoặc thay thế theo cơ chế DCR của nhà cung cấp, rà soát các thay đổi metadata, redirect URI, JWKS URI và auth method đã xảy ra trong khoảng thời gian bị ảnh hưởng.

Không chấp nhận thay đổi đăng ký client chỉ dựa vào một request không xác thực. Mọi thao tác cập nhật redirect URI, JWKS, chứng thư, grant type hoặc credential phải được xác thực và audit.

## 13. Bảo vệ client assertion và chống replay

Với `private_key_jwt`, client assertion là JWT được dùng để xác thực client tại token endpoint. Assertion thường có các claim:

- `iss`: client ID.
- `sub`: client ID.
- `aud`: Authorization Server/token endpoint theo yêu cầu đã thỏa thuận.
- `exp`: thời hạn ngắn.
- `iat`: thời điểm phát hành.
- `jti`: định danh duy nhất để phát hiện replay.

AS cần xác minh chữ ký bằng khóa client đã đăng ký, kiểm tra issuer/subject/audience/thời hạn và chống replay `jti` trong cửa sổ thời gian phù hợp. Client cần đồng bộ thời gian và không tái sử dụng assertion.

Nếu log chứa toàn bộ assertion, kẻ tấn công có thể thu thập dữ liệu xác thực hoặc thông tin hỗ trợ replay trong cửa sổ hiệu lực. Hãy log `kid`, credential version và kết quả xác minh, không log assertion đầy đủ.

## 14. Kiểm thử giám sát và quy trình thu hồi

Kiểm thử nên bao gồm tình huống lỗi cấu hình, credential hết hạn, credential bị lộ giả lập và token đã phát hành. Thực hiện trên môi trường test với client, secret, key và dữ liệu giả lập; không dùng credential production thật.

| # | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Client gửi secret hợp lệ bằng auth method đã đăng ký. | AS xác thực client và xử lý grant theo chính sách. |
| 2 | Client gửi secret sai. | Request bị từ chối; log có `client_id`, auth method và error code, không có secret. |
| 3 | Client dùng auth method không được đăng ký. | AS từ chối; không tự fallback sang phương thức yếu hơn. |
| 4 | Client ID không tồn tại hoặc credential không khớp. | AS trả lỗi phù hợp theo giao thức/triển khai và không tiết lộ bí mật. |
| 5 | `private_key_jwt` dùng `kid` không được đăng ký. | Assertion bị từ chối và sự kiện được ghi nhận an toàn. |
| 6 | Assertion JWT có `aud` hoặc `exp` sai. | AS từ chối assertion; không cấp token. |
| 7 | Assertion dùng lại `jti`. | AS phát hiện replay trong cửa sổ chống replay và từ chối. |
| 8 | mTLS dùng chứng thư hết hạn hoặc không tin cậy. | Handshake/client authentication thất bại; log chỉ ghi serial/fingerprint phù hợp. |
| 9 | Rotation có overlap, workload chuyển sang credential mới. | Tất cả instance dùng version mới; credential cũ được revoke sau xác nhận. |
| 10 | Credential cũ bị revoke nhưng một instance vẫn dùng nó. | Instance nhận lỗi; cảnh báo xác định được version cũ và workload liên quan. |
| 11 | Secret bị lộ giả lập và bị sử dụng từ nguồn mới. | Cảnh báo bất thường phát hiện được; runbook containment có thể thực hiện. |
| 12 | Client bị disable sau khi đã cấp JWT access token. | Token cũ được xử lý đúng theo chính sách RS; không giả định tự mất hiệu lực. |
| 13 | Refresh token/grant bị revoke. | Không thể tiếp tục cấp token mới bằng credential/grant đã thu hồi. |
| 14 | Log/tracing thu nhận token endpoint request. | Secret, assertion, token và Authorization header được redaction ở mọi tầng. |
| 15 | Registration access token bị lộ giả lập. | Token được thu hồi/thay thế và thay đổi metadata bất thường được rà soát. |

### 14.1. Kiểm thử độ trễ thu hồi

Đo thời gian từ khi thực hiện thao tác disable/revoke đến khi:

1. AS từ chối xác thực bằng credential cũ.
2. Không còn workload hợp lệ sử dụng credential version cũ.
3. Refresh token/grant liên quan không thể phát hành token mới.
4. Resource Server từ chối access token cần thu hồi, nếu kiến trúc có cam kết này.
5. Gateway, cache, JWKS và trust store đã nhận thay đổi.

Ghi nhận độ trễ thực tế theo từng thành phần. Nếu Resource Server chỉ xác minh JWT offline, kết quả có thể là token còn được chấp nhận đến hết hạn; điều đó phải được phản ánh trong mục tiêu ứng phó sự cố.

## 15. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Ghi `client_secret` hoặc assertion vào log | Log trở thành nguồn rò rỉ credential. | Redaction ở proxy, gateway, app, tracing và APM. |
| Dùng chung secret giữa nhiều client | Một lần lộ có thể ảnh hưởng nhiều dịch vụ. | Tách credential theo client, môi trường và ranh giới tin cậy. |
| Nhúng secret trong SPA/native app | Secret có thể bị trích xuất từ binary hoặc runtime. | Dùng public client với PKCE; giữ credential ở backend nếu cần. |
| Không theo dõi credential version | Không biết workload nào còn dùng secret cũ. | Quản lý version ID, owner, trạng thái và rollout. |
| Rotation nhưng không revoke secret cũ | Secret cũ tiếp tục được sử dụng nếu bị đánh cắp. | Thu hồi và kiểm thử credential cũ bị từ chối. |
| Chỉ xóa private key ở client | AS vẫn có thể tin public key cũ. | Gỡ/revoke public JWK tại AS và đánh giá token đã cấp. |
| Chỉ thu hồi chứng thư tại CA | Thành phần cache hoặc không kiểm tra revocation có thể vẫn tin chứng thư. | Cập nhật trust/registration và kiểm tra propagation. |
| Revoke credential rồi giả định JWT cũ vô hiệu ngay | Resource Server offline có thể chấp nhận token đến `exp`. | Dùng introspection, denylist, token ngắn hạn hoặc state check. |
| Cảnh báo chỉ dựa trên IP | Dễ false positive khi autoscaling/NAT và bỏ lỡ attacker trong mạng hợp lệ. | Kết hợp nhiều tín hiệu và baseline theo workload. |
| Retry vô hạn khi `invalid_client` | Tạo tải lớn và che khuất sự cố credential. | Exponential backoff, giới hạn retry và cảnh báo. |
| Không có owner/runbook | Sự cố bị chậm vì không ai có quyền revoke. | Gán owner, on-call và kiểm thử quy trình định kỳ. |
| Bảo vệ client registration access token kém | Kẻ tấn công có thể thay đổi cấu hình client. | Lưu như credential quản trị, giới hạn quyền và audit. |

## 16. Checklist vận hành

**Inventory và lưu trữ**

- [ ] Mỗi client có owner, môi trường, auth method và mục đích rõ ràng.
- [ ] Credential có version ID, thời điểm tạo/hết hạn và trạng thái.
- [ ] Secret/private key/certificate nằm trong kho được bảo vệ; không commit vào source hoặc image.
- [ ] Public client không chứa secret giả định là bí mật.
- [ ] Quyền đọc credential theo least privilege và có audit.

**Giám sát**

- [ ] Ghi nhận `client_id`, auth method, credential version/kid/serial, grant, kết quả và error code.
- [ ] Không ghi secret, assertion, token, cookie hoặc Authorization header.
- [ ] Redaction áp dụng tại gateway, proxy, application, APM, tracing và CI/CD.
- [ ] Có baseline cho nguồn mạng, grant, token issuance và credential version.
- [ ] Cảnh báo `invalid_client` tăng đột biến, nguồn mới, token issuance bất thường và assertion replay.
- [ ] Có phân biệt lỗi client authentication, grant, người dùng và Resource Server.

**Rotation và ứng phó**

- [ ] Có lịch rotation và quy trình overlap khi AS hỗ trợ.
- [ ] Sau rollout, xác nhận toàn bộ instance dùng credential mới rồi revoke credential cũ.
- [ ] Có quy trình khẩn cấp để disable client/revoke secret, key hoặc certificate bị lộ.
- [ ] Đánh giá refresh token, grant và access token đã phát hành trong khoảng ảnh hưởng.
- [ ] Đo propagation của revoke/disable đến AS, gateway và Resource Server.
- [ ] Có owner/on-call đủ quyền thực hiện containment.
- [ ] Kiểm thử runbook trên môi trường không production và cập nhật sau mỗi lần diễn tập.

Giám sát client authentication có hiệu quả khi hệ thống biết client nào đang dùng credential version nào, từ đâu, theo grant nào và với tần suất ra sao. Khi credential bị lộ, hãy chặn credential cũ tại Authorization Server, triển khai credential sạch, đánh giá token/grant đã phát hành và xác nhận Resource Server thực sự ngừng chấp nhận những token cần thu hồi. Không ghi bí mật vào log và không coi thao tác revoke thành công là bằng chứng rằng mọi thành phần đã cập nhật tức thì.
