# Kiểm thử tích hợp bằng HTTP và ứng dụng mẫu trung lập ngôn ngữ

## 1. Mục tiêu: chứng minh hành vi giữa Keycloak và ứng dụng

Một cấu hình client lưu thành công trong Keycloak chưa chứng minh ứng dụng đã tích hợp đúng. Cần kiểm tra token thật có được cấp như mong đợi, API có xác minh đúng và những request ngoài quyền có bị chặn trước khi tạo tác dụng phụ hay không.

Kiểm thử HTTP giúp quan sát ranh giới giữa các thành phần mà không phụ thuộc framework. Cùng một hợp đồng có thể được triển khai bằng nhiều ngôn ngữ, miễn là ứng dụng sử dụng thư viện OIDC/JWT phù hợp và đáp ứng hành vi đã định nghĩa.

Bài học xây dựng một mẫu nhỏ gồm đăng nhập web, phiên ứng dụng và API tài liệu. Nó có hai nhóm kiểm tra:

- Luồng người dùng: trình duyệt thực hiện Authorization Code + PKCE, backend xác minh kết quả và tạo phiên.
- Luồng API trực tiếp: HTTP client dùng access token thật để thử các trường hợp được phép và bị từ chối.

Token service account rất hữu ích cho kiểm thử API tự động, nhưng không thay thế kiểm thử đăng nhập tương tác, callback, MFA hoặc cookie phiên của người dùng.

## 2. Thiết kế một môi trường thử nghiệm rõ ràng

Ví dụ sử dụng các địa chỉ sau; cần thay bằng hostname và chứng thư hợp lệ của môi trường thử nghiệm thực tế:

```text
Issuer:  https://sso.lab.example/realms/integration-lab
Web:     https://web.lab.example
API:     https://api.lab.example
Callback https://web.lab.example/oidc/callback
```

Các thành phần:

```mermaid
flowchart LR
    B[Trình duyệt kiểm thử] <-->|OIDC chuyển hướng| KC[Keycloak: integration-lab]
    B <-->|Cookie phiên| WEB[Ứng dụng web mẫu]
    WEB -->|Access token| API[API tài liệu mẫu]
    H[HTTP test runner] -->|Xin token cho client test| KC
    H -->|Request trực tiếp bằng bearer token| API
    API -->|Metadata và JWKS tin cậy| KC
```

Dùng realm, tài khoản, client và dữ liệu riêng cho bài kiểm thử. Không cần quyền quản trị realm trong những token dùng để gọi API tài liệu.

Nếu môi trường dùng CA nội bộ, cấu hình trust store của công cụ và ứng dụng đúng cách. Không lấy việc tắt kiểm tra TLS làm điều kiện thường trực để bộ kiểm thử chạy được.

Ghi nhận phiên bản Keycloak, cấu hình ứng dụng và dữ liệu nền cho mỗi lần kiểm thử để có thể tái hiện kết quả.

## 3. Cấu hình client và danh tính thử nghiệm

Một cấu hình mẫu có thể gồm:

| Client | Vai trò |
| --- | --- |
| `lab-web` | Backend web đăng nhập người dùng, giữ thông tin xác thực client ở phía server |
| `lab-api` | Đại diện miền API nhận token và role nghiệp vụ |
| `lab-http-reader` | Service account kiểm thử chỉ đọc API |
| `lab-http-writer` | Service account kiểm thử có thể đọc và sửa dữ liệu được phép |

Với `lab-web`, cấu hình Authorization Code, PKCE `S256`, callback và đích logout phù hợp. Chỉ bật các luồng cần thiết.

Với các client HTTP, bật khả năng xác thực client và service account theo cấu hình triển khai. Cấp các client role nghiệp vụ của `lab-api`, chẳng hạn:

```text
lab-http-reader -> lab-api:read
lab-http-writer -> lab-api:read, lab-api:write
```

Những role này thuộc ứng dụng mẫu, không phải role quản trị `realm-management`. Không cấp `realm-admin` chỉ để kiểm thử một API nghiệp vụ.

Đảm bảo access token của caller có audience `lab-api` theo hợp đồng. Có thể cần audience mapper hoặc client scope phù hợp. Kiểm tra token mới sau cấu hình, không suy rằng client ID của caller tự tạo audience mong muốn.

Tạo thêm người dùng thử nghiệm cho luồng trình duyệt, ví dụ một người chỉ đọc và một người có quyền ghi. Nếu có MFA hoặc required action trong thiết kế, giữ chúng trong ca kiểm thử tương ứng.

## 4. Hợp đồng của ứng dụng mẫu

Mẫu không cần một giao diện lớn. Các endpoint sau đủ để quan sát những ranh giới chính:

| Thành phần | Endpoint | Hành vi |
| --- | --- | --- |
| Web | `GET /login` | Khởi tạo giao dịch OIDC và redirect |
| Web | `GET /oidc/callback` | Xác minh giao dịch, đổi code và tạo phiên |
| Web | `GET /session` | Trả thông tin phiên tối thiểu hoặc trạng thái chưa đăng nhập |
| Web | `POST /logout` | Kết thúc phiên cục bộ theo cơ chế bảo vệ phù hợp |
| API | `GET /api/me` | Trả thông tin định danh tối thiểu sau xác thực token |
| API | `GET /api/documents/{id}` | Yêu cầu role `read` và quyền với tài liệu |
| API | `PATCH /api/documents/{id}` | Yêu cầu role `write`, kiểm tra tài liệu và trường cập nhật |
| Dịch vụ | `GET /health` | Kiểm tra sức khỏe theo hợp đồng, không trả dữ liệu bí mật |

`/api/me` không nên trả toàn bộ token hoặc mọi claim chỉ để tiện debug. Một phản hồi kiểm thử có thể gồm issuer, subject và các role nghiệp vụ được phép công bố trong môi trường đó.

Mẫu dữ liệu:

```json
{
  "id": "D-A",
  "tenantId": "tenant-a",
  "title": "Tài liệu kiểm thử A",
  "version": 1
}
```

Tạo thêm `D-B` thuộc tenant khác. Thiết lập fixture ánh xạ những danh tính thử nghiệm với tenant được phép ở phía đáng tin cậy. Không lấy `tenantId` caller tự gửi làm bằng chứng có quyền.

Một role đọc toàn API không tự quyết định mọi ranh giới tenant. Mẫu cần nêu rõ cả điều kiện role lẫn điều kiện dữ liệu.

## 5. Mã giả trung lập ngôn ngữ cho API

```text
function handleDocumentRequest(request):
    identity = oidcLibrary.validateAccessToken(
        bearerToken = readBearerHeader(request),
        issuer = trustedIssuer,
        audience = "lab-api",
        algorithms = configuredAllowlist,
        expirationRequired = true,
        trustedKeySource = configuredJwksSource
    )

    tenant = resolveAllowedTenant(identity, request)
    document = findDocument(request.documentId, tenant)
    if document does not exist:
        return configuredResourceUnavailableResponse()

    if request.method == "GET":
        require identity has client role "lab-api:read"
        return allowedDocumentFields(document)

    if request.method == "PATCH":
        require identity has client role "lab-api:write"
        require request changes only permitted fields
        update with appropriate consistency checks
        return updated allowed fields

    return methodNotAllowed
```

Tên hàm chỉ mô tả trách nhiệm. Không tự thay phần `validateAccessToken` bằng thao tác base64 decode. Thư viện phải kiểm tra chữ ký, issuer, audience, thời gian và profile access token được chấp nhận.

Hợp đồng API cũng phải quy định rõ phản hồi: token thiếu hoặc không hợp lệ thường là `401`; danh tính hợp lệ thiếu quyền thường là `403`; tài nguyên ngoài phạm vi có thể được trả bằng một phản hồi không tiết lộ sự tồn tại theo chính sách nhất quán.

Đối với ứng dụng dùng Authorization Services và permission theo resource/scope, thay phần kiểm tra role bằng hoặc bổ sung kiểm tra permission đúng hợp đồng. Không xem ví dụ role đơn giản này là bằng chứng rằng mọi trường hợp phân quyền theo đối tượng đã được giải quyết.

## 6. Kiểm tra discovery và JWKS trước khi thử đăng nhập

Request khám phá:

```http
GET /realms/integration-lab/.well-known/openid-configuration HTTP/1.1
Host: sso.lab.example
```

Cần xác nhận:

- `issuer` khớp cấu hình tin cậy của ứng dụng.
- Authorization endpoint và token endpoint có địa chỉ bên ngoài đúng.
- `jwks_uri` thuộc miền và cấu hình được chấp nhận.
- TLS được kiểm tra thành công bởi ứng dụng và test runner.

Sau đó kiểm tra API có thể lấy và dùng khóa để xác minh token thật. Một endpoint JWKS trả `200` chưa chứng minh API đã cấu hình đúng audience hoặc issuer.

Không thay cấu hình sang “tin mọi issuer” để vượt qua khác biệt hostname giữa proxy và Keycloak. Sửa sự nhất quán của cấu hình URL.

## 7. Kiểm thử luồng người dùng bằng trình duyệt và quan sát HTTP

Bắt đầu khi chưa có phiên ứng dụng:

```http
GET /session HTTP/1.1
Host: web.lab.example
```

Ứng dụng phải trả trạng thái chưa đăng nhập theo hợp đồng. Sau đó truy cập `/login` và quan sát response chuyển hướng tới authorization endpoint.

Authorization request cần có các dữ liệu phù hợp:

```text
response_type=code
client_id=lab-web
redirect_uri=<callback đã đăng ký>
scope=openid ...
state=<giá trị riêng của giao dịch>
nonce=<giá trị riêng của giao dịch>
code_challenge=<S256 challenge>
code_challenge_method=S256
```

Hoàn tất đăng nhập bằng trình duyệt thật. Nếu thiết kế có MFA, required action hoặc liên kết identity provider, kiểm thử những bước đó trong chính luồng tương tác.

Khi callback về, xác nhận:

1. Backend liên kết đúng giao dịch và kiểm tra state.
2. Code được đổi ở phía server bằng verifier và xác thực client phù hợp.
3. Kết quả OIDC được xác minh trước khi tạo phiên.
4. Cookie phiên mới có các thuộc tính bảo vệ theo thiết kế.
5. `/session` trả đúng người dùng nhưng không lộ token.
6. Access token và refresh token không xuất hiện trong URL ứng dụng hoặc dữ liệu frontend ngoài thiết kế.

HTTP client thông thường không tự chứng minh được toàn bộ hành vi MFA, trang đăng nhập, WebAuthn hoặc chuyển hướng của trình duyệt. Có thể tự động hóa bằng công cụ trình duyệt với tài khoản thử nghiệm, đồng thời dùng HTTP để kiểm tra API trực tiếp.

Không bật password grant hoặc tạo một endpoint đăng nhập giả trong ứng dụng chỉ để mọi ca thử đều có thể chạy bằng một lệnh curl. Nếu dùng test double trong kiểm thử đơn vị, giữ tách biệt và không coi kết quả đó là kiểm thử tích hợp thật với Keycloak.

## 8. Xin access token cho kiểm thử API bằng HTTP

Yêu cầu minh họa cho service account chỉ đọc:

```http
POST /realms/integration-lab/protocol/openid-connect/token HTTP/1.1
Host: sso.lab.example
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=lab-http-reader&client_secret=<reader-secret>
```

Ví dụ shell sau dùng `curl` thực và `jq`. Secret đã được cấp vào một file chỉ test runner được đọc; không viết giá trị thật vào mã nguồn hoặc lịch sử lệnh.

```bash
set -eu
set +x
umask 077

ISSUER='https://sso.lab.example/realms/integration-lab'
API_BASE='https://api.lab.example'
READER_SECRET_FILE='/run/secrets/lab-http-reader'
TEST_OUT=$(mktemp -d)

TOKEN_RESPONSE=$(curl --silent --show-error --fail \
  --request POST "$ISSUER/protocol/openid-connect/token" \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'client_id=lab-http-reader' \
  --data-urlencode "client_secret@${READER_SECRET_FILE}")

READER_TOKEN=$(printf '%s' "$TOKEN_RESPONSE" | jq -er '.access_token')
unset TOKEN_RESPONSE
```

Không bật shell tracing hoặc verbose HTTP quanh dữ liệu xác thực. Thư mục kết quả có quyền giới hạn vì phản hồi API cũng có thể chứa dữ liệu cần bảo vệ.

Phải sử dụng token thực tế từ môi trường đã chuẩn bị; ví dụ không tạo một JWT giả có role rồi yêu cầu API bỏ kiểm tra chữ ký.

## 9. Kiểm tra dương: token hợp lệ được truy cập đúng dữ liệu

Ví dụ kiểm tra `/api/me`:

```bash
ME_STATUS=$(printf 'Authorization: Bearer %s\n' "$READER_TOKEN" |
  curl --silent --show-error \
    --header @- \
    --output "$TEST_OUT/reader-me.json" \
    --write-out '%{http_code}' \
    "$API_BASE/api/me")

test "$ME_STATUS" = '200'
jq -e '.issuer == "https://sso.lab.example/realms/integration-lab"' \
  "$TEST_OUT/reader-me.json" > /dev/null
```

Ví dụ giả định `/api/me` trả field `issuer` theo hợp đồng mẫu. Điều kiện kiểm thử phải bám vào schema thật của ứng dụng, không chỉ kiểm tra response là JSON.

Token được truyền qua đầu vào chuẩn cho header để tránh đặt giá trị token trực tiếp trong danh sách tham số của tiến trình curl. Cần phiên bản curl hỗ trợ cách đọc header này.

Tiếp tục đọc một tài liệu được fixture cho phép:

```bash
READ_STATUS=$(printf 'Authorization: Bearer %s\n' "$READER_TOKEN" |
  curl --silent --show-error \
    --header @- \
    --output "$TEST_OUT/reader-document.json" \
    --write-out '%{http_code}' \
    "$API_BASE/api/documents/D-A")

test "$READ_STATUS" = '200'
jq -e '.id == "D-A" and .tenantId == "tenant-a"' \
  "$TEST_OUT/reader-document.json" > /dev/null
```

Không coi mọi `200` là thành công. Kiểm tra đúng đối tượng, đúng tenant, đúng trường dữ liệu và không có thông tin ngoài hợp đồng.

## 10. Kiểm tra âm: caller chỉ đọc không được sửa

Gửi một request ghi bằng token reader:

```bash
DENIED_STATUS=$(printf 'Authorization: Bearer %s\n' "$READER_TOKEN" |
  curl --silent --show-error \
    --request PATCH \
    --header @- \
    --header 'Content-Type: application/json' \
    --data '{"title":"Thay đổi không được phép"}' \
    --output "$TEST_OUT/reader-write-denied.json" \
    --write-out '%{http_code}' \
    "$API_BASE/api/documents/D-A")

test "$DENIED_STATUS" = '403'
```

Không dừng ở mã HTTP. Đọc lại bằng danh tính được phép và xác nhận title, version cùng các tác dụng phụ không đổi. Nếu API trả `403` sau khi đã ghi dữ liệu hoặc gửi sự kiện, ranh giới quyền vẫn thất bại.

Sau đó lấy token writer theo cùng cách, dùng secret riêng của `lab-http-writer`. Với dữ liệu thử nghiệm riêng, xác nhận writer sửa được trường được phép rồi khôi phục fixture theo quy trình kiểm thử.

Không cấp thêm role cho reader chỉ để ca PATCH thành công. Mục tiêu là chứng minh hai profile có hành vi khác nhau.

## 11. Kiểm thử xác thực thất bại

Một số ca không cần dữ liệu nhạy cảm:

```http
GET /api/me HTTP/1.1
Host: api.lab.example
```

```http
GET /api/me HTTP/1.1
Host: api.lab.example
Authorization: Bearer not-a-token
```

Cả hai phải bị từ chối theo hợp đồng xác thực. Tiếp tục chuẩn bị token thật cho các trường hợp:

| Token thử nghiệm | Điều được kiểm tra |
| --- | --- |
| Hết hạn | API thực thi `exp` với dung sai đã cấu hình |
| Phát hành từ realm thử nghiệm khác | Issuer validation |
| Đúng issuer nhưng chỉ dành cho API khác | Audience validation |
| Payload bị sửa nhưng chữ ký cũ | Signature validation |
| Thuật toán ngoài cấu hình cho phép | Algorithm allowlist |
| ID token thay access token | Ngăn token substitution theo profile API |
| Khóa đã xoay theo kịch bản kiểm thử | JWKS cache và hành vi xoay khóa |

Không tắt kiểm tra chữ ký, audience hoặc thời hạn trong API để tạo dữ liệu đầu vào “dễ chạy”. Token âm cần bị từ chối bởi cấu hình bảo vệ thật.

Với ca hết hạn, sử dụng cấu hình thời hạn ngắn trong môi trường riêng và đợi theo kịch bản phù hợp. Không thay đồng hồ sản xuất hoặc tăng dung sai vô hạn.

## 12. Kiểm thử phân quyền theo đối tượng và tenant

Cho caller tenant A gọi tài liệu `D-B` của tenant B. Kết quả phải không trả dữ liệu hoặc tạo thay đổi trái phép, kể cả caller có role `read` hoặc `write` trong ứng dụng.

Kiểm tra các cách sửa request:

```text
Đổi ID trong URL
Thêm tenantId khác trong query
Gửi ownerId hoặc tenantId khác trong body
Gửi resourceId của một đối tượng được phép để thao tác đối tượng khác
Gọi endpoint export hoặc download thay vì endpoint đọc chính
```

Phản hồi có thể là `403` hoặc một dạng không tiết lộ sự tồn tại theo hợp đồng. Bộ kiểm thử phải xác định trước chính sách, không chấp nhận mọi mã lỗi như nhau chỉ để ca thử xanh.

Kiểm tra cả danh sách, số đếm và phân trang. API không được lọc nội dung nhưng để lộ tổng số bản ghi hoặc dữ liệu thống kê của tenant khác ngoài hợp đồng.

Nếu mẫu dùng permission theo resource/scope, thêm ca token có `read` trên `D-A` nhưng yêu cầu `write`, hoặc dùng permission của `D-A` để gọi `D-B`.

## 13. Phiên, refresh và logout cần ca tích hợp riêng

Một access token service account dùng được tại API chưa chứng minh phiên web hoạt động đúng. Với người dùng thử nghiệm, kiểm tra:

| Ca thử | Bằng chứng cần quan sát |
| --- | --- |
| Login thành công | Danh tính đúng, session ID mới, cookie theo chính sách |
| Callback sai state hoặc bị phát lại | Không tạo hoặc chiếm phiên |
| Access token hết hạn nhưng phiên còn tiếp tục được | Refresh được điều phối và request tiếp tục đúng |
| Nhiều request đồng thời cần refresh | Không làm mất refresh token mới hoặc trộn phiên |
| Refresh bị từ chối | Có điểm dừng hoặc yêu cầu tương tác, không redirect vòng |
| Logout cục bộ | Cookie và bản ghi phiên không còn cho truy cập |
| Logout SSO hoặc back-channel logout | Phiên ứng dụng phản ánh theo cấu hình đã xác minh |
| Logout trong lúc refresh | Phản hồi muộn không hồi sinh phiên |
| Quyền bị thay đổi | Hiệu lực thực tế khớp chính sách token và cache |

Nếu tự động hóa trình duyệt, dùng cơ chế của công cụ để giữ cookie giữa các bước cho tài khoản thử nghiệm. Không xuất cookie phiên thật của người dùng vào một file chia sẻ để tiện chạy curl.

Không bổ sung endpoint công khai “tạo phiên test” vào ứng dụng triển khai thật. Nếu có hỗ trợ fixture hoặc mock, phải giữ trong phạm vi test và không thay thế bước kiểm thử OIDC thật.

## 14. Lỗi hạ tầng và đường truy cập thay thế

Các ca quan trọng khác:

- Keycloak không sẵn sàng khi ứng dụng cần token hoặc quyết định mới.
- JWKS tạm không truy cập được khi có hoặc không có khóa cache hợp lệ.
- Kho phiên không sẵn sàng hoặc node web bị thay thế.
- Request tới API trực tiếp, bỏ qua giao diện hoặc gateway.
- API phiên bản cũ, endpoint download, bulk hoặc job nền truy cập cùng dữ liệu.
- Đồng hồ lệch quanh ranh giới thời gian được phép.

Kết quả cần bám vào thiết kế: không bỏ xác thực hoặc mở quyền khi hạ tầng lỗi; cache chỉ được dùng theo phạm vi và thời hạn đã thống nhất.

Không đồng nhất “không trả dữ liệu” với “hệ thống đúng” trong mọi trường hợp. Một cấu hình từ chối cả reader hợp lệ có thể an toàn trước truy cập trái phép nhưng vẫn thất bại về chức năng. Cần giữ cả ca dương lẫn ca âm.

## 15. Báo cáo bằng bằng chứng, không chỉ bằng trạng thái pass

Một bản ghi kiểm thử có ích có thể gồm:

| Trường | Ví dụ |
| --- | --- |
| Mã ca | `API-READER-CANNOT-WRITE` |
| Phiên bản và môi trường | Bản ứng dụng, Keycloak, realm lab |
| Profile caller | Reader của tenant A, không ghi token thật |
| Request | Method, endpoint và fixture liên quan |
| Mong đợi | `403`, không đổi dữ liệu hoặc phát tác dụng phụ |
| Quan sát | Mã HTTP, field cần kiểm tra, trạng thái trước và sau |
| Kết quả | Pass hoặc fail cùng lý do |
| Mã liên kết | Correlation ID phục vụ điều tra |

Không đính kèm raw access token, refresh token, Authorization header, cookie phiên, code hoặc client secret vào báo cáo. Che token bằng vài ký tự không nhất thiết đủ nếu công cụ vẫn giữ toàn bộ request ở nơi khác; kiểm tra cấu hình lưu artifact và log.

Dọn fixture và dữ liệu nhạy cảm theo phạm vi môi trường thử nghiệm đã xác định. Những bước thay đổi realm, client hoặc token policy cần được tách khỏi dữ liệu sản xuất và có khả năng tái tạo cấu hình lab.

Ứng dụng mẫu trung lập ngôn ngữ nên giữ hợp đồng nhỏ nhưng thật: đăng nhập qua OIDC, token được xác minh, phiên được quản lý và dữ liệu được bảo vệ. Kiểm thử HTTP có giá trị khi nó chứng minh cả hành vi được phép lẫn hành vi bị cấm trên chính ranh giới đó, thay vì chỉ chứng minh token endpoint có thể trả một chuỗi access token.