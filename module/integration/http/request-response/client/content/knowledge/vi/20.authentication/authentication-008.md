# Phân biệt 401, 403 và quyết định có gửi lại hay không

## 1. Một lỗi xác thực có thể biến thành hàng trăm HTTP request

Một Order Service gọi Inventory API bằng `GET /v1/stocks/SKU-42` với Bearer access token. Sau 45 phút, token hết hạn. Inventory trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
Cache-Control: no-store
```

Một HTTP client được lập trình theo quy tắc “mọi 4xx đều retry ba lần” sẽ gửi cùng token hỏng nhiều lần, vừa tăng tải vừa không thể thành công. Một client khác tự làm mới token rồi **gửi lại mọi request**, kể cả `POST /v1/reservations`; nếu request đầu tiên thực tế đã được server xử lý trong một tình huống lỗi không rõ kết quả, việc gửi lại thiếu idempotency có thể tạo giao dịch trùng.

Trường hợp khác: token còn hợp lệ nhưng thiếu quyền `inventory.write`. Inventory trả:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"type":"https://errors.example.com/insufficient-permission",
 "title":"Permission denied","status":403}
```

Làm mới **cùng một quyền truy cập** không thể tự tạo thêm quyền; retry ngay chỉ tốn thời gian và khiến dashboard có thêm lỗi. Hành vi đúng thường là **dừng**, trả lỗi có ý nghĩa hoặc khởi động một quy trình xin cấp quyền **ở ngoài request hiện tại**.

Bài học thuộc chương **Xác thực** trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, tập trung vào thiết kế HTTP client tin cậy: URI, header, method, phản hồi, timeout, retry, bảo vệ token, quản lý kết nối, quan sát và kiểm thử sự cố bằng JDK HttpClient, Spring RestClient/WebClient cùng các HTTP stack tích hợp. Chủ đề trực tiếp là **phân biệt 401, 403 và quyết định có gửi lại hay không**.

Sau bài học, bạn có thể:

1. Giải thích 401 và 403 theo **ngữ nghĩa HTTP**, thay vì chỉ nhớ “chưa đăng nhập” và “không có quyền”.
2. Đọc `WWW-Authenticate`, hiểu các Bearer errors như `invalid_token` và `insufficient_scope`.
3. Quyết định khi nào được **refresh access token đúng một lần**, khi nào phải yêu cầu đăng nhập/reauthorization và khi nào cần từ chối ngay.
4. Phân biệt `403` với `404` dùng để che tài nguyên, `407` của proxy, `429` quota và lỗi chưa có HTTP response.
5. Tránh lặp giao dịch ghi, không phát tán Bearer token sang host/tenant khác và không retry body không thể phát lại.
6. Thiết kế token cache/refresh singleflight, deadline, circuit breaker, observability và integration tests.

> **Phạm vi:** Ví dụ dùng Java 17+, HTTP/1.1 hoặc HTTP/2, Spring Framework 6.x, Spring Security OAuth2 Client khi được cài, và những API JDK `java.net.http.HttpClient` phổ biến. Token/host/idempotency key trong mã chỉ minh họa, không phải credential thật. Bài giải thích policy và cách tích hợp; không tự tạo một OAuth provider hay thay thế việc kiểm tra RFC, tài liệu IdP và API contract của từng hệ thống.

## 2. Bốn kết quả khác nhau ở cùng “đường gọi HTTP”

```mermaid
flowchart TD
    A["HTTP client chuẩn bị request"] --> B{"Có HTTP response?"}
    B -->|Không| C["DNS/TCP/TLS/timeout/reset\nLỗi transport, không có status"]
    B -->|Có| D{"HTTP status?"}
    D -->|2xx| E["Đọc/validate body"]
    D -->|401| F["Thiếu/chưa chấp nhận credentials\nXem WWW-Authenticate"]
    D -->|403| G["Server hiểu nhưng từ chối\nXem quyền/policy/contract"]
    D -->|429| H["Quota/rate limit\nXem Retry-After"]
    D -->|5xx| I["Upstream/gateway error"]
    F --> J{"Có thể sửa credentials an toàn?"}
    J -->|Có| K["Lấy token hợp lệ\nRetry tối đa theo policy"]
    J -->|Không| L["Dừng và báo lỗi xác thực"]
    G --> M["Dừng/reauthorization; không refresh mù"]
```

**Có HTTP status nghĩa là một HTTP endpoint/gateway đã trả response.** Một lỗi `SSLHandshakeException`, `UnknownHostException` hoặc `HttpConnectTimeoutException` trước khi nhận headers không phải HTTP 401 hay 403; đừng tạo status giả chỉ vì nhánh exception cần một mã số.

Nếu có reverse proxy, CDN, WAF hoặc API gateway, status 401/403 có thể được **phát từ tầng trung gian**, không nhất thiết từ chính Inventory application. Thông tin về nguồn phát sinh có thể quyết định cách điều tra và credential nào cần sửa.

## 3. HTTP 401: credentials thiếu, sai hoặc chưa được chấp nhận

**`401 Unauthorized`** theo ngữ nghĩa HTTP là trạng thái mà request chưa có **authentication credentials hợp lệ đối với tài nguyên đích**. Tên “Unauthorized” gây nhầm vì trường hợp thường liên quan **authentication** chứ không phải phép kiểm quyền chi tiết sau authentication.

Những nguyên nhân có thể dẫn đến 401:

- Không có `Authorization` header trong khi endpoint yêu cầu xác thực.
- Có Bearer token nhưng hết hạn, bị thu hồi hoặc không được resource server chấp nhận.
- Token sai issuer, audience hoặc chữ ký, theo chính sách máy chủ.
- Client dùng Basic credentials sai.
- Hệ thống xác thực upstream không nhận được danh tính phù hợp.
- Gateway yêu cầu một cơ chế authentication khác với cơ chế client đã gửi.

**Phản hồi 401 theo chuẩn phải có một `WWW-Authenticate` challenge** mô tả cơ chế áp dụng. Client không nên suy ra “chắc chắn token hết hạn” chỉ từ con số 401.

### 3.1. 401 không phải lời mời retry vô hạn

Một server trả 401 với challenge có thể cho client cơ hội cung cấp credential mới. Nhưng client chỉ nên gửi lại nếu **thực sự có thay đổi có cơ sở**: token hợp lệ mới, credentials được sửa hoặc một cơ chế challenge-response được hỗ trợ. Retry với **cùng token thất bại** là vô nghĩa.

Với access token đã được refresh một lần mà vẫn nhận 401, phải **dừng vòng refresh**, ghi phân loại nguyên nhân và trả lỗi lên tầng caller. Có thể cần người dùng đăng nhập lại, admin sửa trust/issuer/audience hoặc điều tra IdP; một HTTP retry loop không giải quyết được.

### 3.2. Tên “Unauthorized” không được dùng thay logic authorization

Không nên viết:

```java
// SAI: diễn giải nhầm 401 thành thiếu quyền rồi bỏ qua auth challenge.
if (status == 401) {
    return UserHasNoPermission.INSTANCE;
}
```

401 thường nói **credential chưa được chấp nhận**. Một kết quả thiếu quyền sau khi authentication thành công thường được biểu diễn bằng 403, mặc dù cách triển khai thực tế còn phụ thuộc security policy.

## 4. HTTP 403: request bị từ chối dù server đã hiểu

**`403 Forbidden`** nghĩa là server đã hiểu request nhưng từ chối thực hiện. Trong hệ thống dùng authorization, đây thường là trường hợp **đã xác thực nhưng không đủ quyền**. Tuy nhiên, chuẩn HTTP **không bắt buộc** mọi 403 đều phải đến từ một người dùng đã authenticated:

- Token hợp lệ nhưng thiếu role/scope `inventory.write`.
- User có quyền với tenant A nhưng cố truy cập tài nguyên tenant B.
- Chính sách IP allowlist, geo restriction, account status hoặc WAF từ chối.
- Tài nguyên đang bị policy/entitlement cấm.
- Gateway chặn truy cập endpoint dù backend vẫn khỏe.
- Một API cố tình ẩn lý do chi tiết để tránh lộ dữ liệu.

**Đổi token chỉ có ích nếu căn cứ rõ rằng identity/authorization context đã thay đổi và được cho phép.** Refresh bình thường có thể trả token **cùng quyền**, nên tự động refresh khi 403 thường làm lặp lỗi và tạo nguy cơ leo thang quyền ngoài chủ đích.

### 4.1. 403 khác 404, và 404 có thể che tài nguyên

Một server có thể trả **404 Not Found** thay vì 403 nếu không muốn tiết lộ rằng tài nguyên bị cấm tồn tại. Điều này không cho client quyền “dò tiếp” bằng token khác hoặc thử liên tiếp các tenant ID.

```text
GET /v1/accounts/tenant-b/private-stock
Authorization: Bearer token-of-tenant-a

Response 403: không được truy cập, hoặc
Response 404: cố tình che sự tồn tại theo chính sách
```

Không suy ra từ 404 rằng “token chắc chắn hợp lệ”. Không dùng status để đoán hệ thống phân quyền; xem tài liệu API, nguồn authentication được tin cậy và domain contract.

## 5. So sánh nhanh 401, 403 và các mã dễ bị nhầm

| Mã/tín hiệu | Ý nghĩa chính | Có HTTP response thật? | Thử lại ngay bằng cùng credentials? |
| --- | --- | --- | --- |
| **401 Unauthorized** | Credentials chưa được chấp nhận | Có | **Không**; chỉ thử có kiểm soát sau khi có credentials mới phù hợp |
| **403 Forbidden** | Request bị từ chối theo authorization/policy | Có | **Thường không**; cần thay đổi quyền/policy có căn cứ |
| **404 Not Found** | Không tìm thấy hoặc resource bị che | Có | Không refresh token chỉ vì 404 |
| **407 Proxy Authentication Required** | Proxy yêu cầu authentication | Có | Xử lý `Proxy-Authenticate`/`Proxy-Authorization`, không nhầm origin token |
| **429 Too Many Requests** | Giới hạn tốc độ/quota | Có | Có thể thử sau `Retry-After`, deadline và quota policy |
| **400 Bad Request** | Request sai hợp đồng/cú pháp | Có | Sửa request; không tự refresh token |
| **409 Conflict** | Xung đột trạng thái nghiệp vụ | Có | Theo conflict/idempotency contract |
| **500/502/503/504** | Lỗi server/gateway hoặc upstream | Có | Có thể retry transient theo policy, không tự thay token |
| DNS/TCP/TLS error | Lỗi mạng/transport | Thường không | Theo khả năng retry + budget, **không** coi là 401/403 |
| Client operation deadline expired | Client hết ngân sách | Không nhất thiết | Không tạo attempt mới sau deadline |

**Không map mọi 401/403 thành HTTP 500** trong service của bạn. Nếu Order API trả lỗi cho caller, hãy chọn mapping dựa trên việc **người dùng hiện tại** có thể tự sửa credentials/quyền hay đây là **credential cấu hình sai giữa hai backend**. Một upstream 401 do service-account token hết hạn không có nghĩa người dùng cuối phải login lại vào Order API.

## 6. WWW-Authenticate: dữ kiện cần đọc trước khi quyết định

Phản hồi 401 có thể chứa một hoặc nhiều authentication challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token",
                  error_description="The access token expired"
Cache-Control: no-store
```

Các thành phần:

| Trường | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `Bearer` | Authentication scheme | Xác định chính sách phù hợp Bearer token |
| `realm` | Miền bảo vệ/không gian authentication | Hữu ích phân biệt resource domain; không phải URL refresh mặc định |
| `error="invalid_token"` | Token không được chấp nhận | Có thể khởi động refresh theo policy nếu nguyên nhân là token có thể thay |
| `error_description` | Thông tin chẩn đoán từ server | Dùng cho troubleshooting đã sanitize, **không** tin như mã điều khiển |
| `scope` | Scope cần thiết trong Bearer challenge khi được dùng | Gợi ý permission cần được cấp, không tự tạo quyền |

**Không parse `WWW-Authenticate` bằng `split(",")` đơn giản.** Một header có thể chứa nhiều challenge hoặc các tham số có chuỗi quoted chứa dấu phẩy; thư viện/framework có thể chuẩn hóa nhiều giá trị header. Parser phải tuân theo cú pháp challenge và handle case-insensitive scheme/param names khi phù hợp.

### 6.1. Một phản hồi không có challenge thì sao?

Server/gateway có thể triển khai chưa chuẩn và trả 401 không kèm `WWW-Authenticate`. Client cần phân loại là **unauthorized without actionable challenge**, ghi metric an toàn và dừng hoặc làm theo contract IdP đã được xác minh. **Không mặc định refresh vô hạn vì thấy 401.**

### 6.2. 401 có thể yêu cầu một scheme khác Bearer

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy-admin"
```

Một Bearer token provider không tự giải quyết Basic challenge. Không gửi password của user vào host tùy ý hoặc thay scheme theo hostname lấy từ redirect. Client chỉ dùng cơ chế xác thực đã được cấu hình **cho đúng origin và đối tượng được tin cậy**.

## 7. OAuth 2.0 Bearer: invalid_token khác insufficient_scope

Theo mô hình Bearer token thông dụng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
```

Điều này cho biết access token **không được chấp nhận**. Có thể là expired, revoked, malformed hoặc lý do xác thực khác. Token mới **có thể** khắc phục một số nguyên nhân, nhưng không khắc phục cấu hình issuer/audience/trust sai.

Ngược lại:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="inventory",
                  error="insufficient_scope",
                  scope="inventory.write"
```

Đây là tín hiệu **thiếu scope**. Phải xử lý ở bước cấp quyền: yêu cầu consent/authorization phù hợp, sửa OAuth client registration được phép hoặc chuyển luồng nghiệp vụ sang `Forbidden`. Không tự đổi `scope` phía client rồi tin rằng token vừa refresh sẽ có quyền mới.

| Bearer error | HTTP status thường gặp trong Bearer framework | Hành động hợp lý |
| --- | --- | --- |
| `invalid_request` | 400 Bad Request | Sửa cấu trúc/định dạng request; không refresh mù |
| `invalid_token` | 401 Unauthorized | Có thể lấy token hợp lệ mới theo quy trình tin cậy |
| `insufficient_scope` | 403 Forbidden | Không retry cùng quyền; xin/cấp quyền theo policy |
| Không có `error` chi tiết | 401/403 theo server | Dùng contract/authentication diagnostics, không suy đoán |

Những dòng trên mô tả **ngữ nghĩa tiêu chuẩn Bearer**; API gateway có thể có body lỗi tùy chỉnh hoặc quy tắc khác. Error body JSON không thay thế `WWW-Authenticate` theo mặc định, trừ khi API công bố contract rõ.

## 8. Authentication và authorization xảy ra ở hai ranh giới

```mermaid
sequenceDiagram
    participant O as Order Service
    participant R as Inventory Resource Server
    participant P as Policy Engine
    O->>R: GET /v1/stocks + Bearer token
    R->>R: Verify signature/issuer/audience/expiry
    alt Token không được chấp nhận
        R-->>O: 401 + WWW-Authenticate
    else Authentication thành công
        R->>P: Có được đọc SKU/tenant/scope?
        alt Không có quyền
            P-->>R: Deny
            R-->>O: 403 (hoặc 404 conceal)
        else Có quyền
            P-->>R: Allow
            R-->>O: 200 + dữ liệu đã được kiểm tra
        end
    end
```

Ở đây **authentication** xác định token/identity có hợp lệ với resource server hay không; **authorization** quyết định identity ấy có quyền thực hiện hành động trên tài nguyên cụ thể hay không. Thứ tự có thể khác trong gateway thực tế, nhưng sự khác biệt về **nguyên nhân** vẫn là cơ sở quan trọng để HTTP client quyết định không retry sai.

### 8.1. 401/403 có thể phát ra từ một hop khác

HTTP client kết nối qua sidecar, API gateway và reverse proxy. Một 403 do WAF chặn IP khác 403 do Inventory kiểm tra `inventory.write`. Trong production, cần trace và tài liệu các hop để xác minh origin; đừng đọc response body tùy ý rồi đổi credential cho sai hệ thống.

### 8.2. HTTP status không chứa mọi sự thật nghiệp vụ

API có thể trả 200 với một error envelope hoặc dùng body error code trong 403. Đừng bỏ qua contract của endpoint. Tuy nhiên, **mã trạng thái HTTP và authentication challenges vẫn phải được xử lý đúng**, không dựa trên chuỗi `"token expired"` trong body có thể bị dịch/đổi.

## 9. Cây quyết định: khi nào thực sự được gửi lại?

```mermaid
flowchart TD
    A["Nhận HTTP response hoặc lỗi"] --> B{"Có HTTP response?"}
    B -->|Không| C["Transport error policy\nRetry budget/idempotency/deadline"]
    B -->|Có| D{"Status"}
    D -->|401| E{"Có actionable auth challenge?"}
    E -->|Bearer invalid_token| F{"Đã refresh trong operation này?"}
    F -->|Chưa| G{"Token mới hợp lệ?\nRequest replay-safe? Deadline còn?"}
    G -->|Có| H["Invalidate đúng token/scope;\nRefresh singleflight; retry một lần"]
    G -->|Không| I["Dừng; báo AuthenticationFailure"]
    F -->|Rồi| I
    E -->|Không| I
    D -->|403| J["Forbidden / insufficient scope\nKhông refresh mù"]
    D -->|429| K["Quota policy và Retry-After"]
    D -->|5xx| L["Retry transient nếu an toàn"]
    D -->|Khác| M["Xử lý theo HTTP contract"]
```

Một retry sau 401 chỉ có cơ hội giúp khi **có khả năng cung cấp credentials khác và hợp lệ hơn**. Điều kiện cần:

1. Challenge/contract xác nhận đây là lỗi authentication có thể được khắc phục bằng credential mới.
2. Token provider/IdP hiện sẵn có, có policy refresh hợp lệ.
3. Request **có thể gửi lại an toàn**: method/side effect và body replayability đều được xét.
4. Logical operation **chưa hết deadline**, có attempt budget.
5. Đã tránh refresh vòng lặp: **tối đa một refresh-triggered retry** cho request theo policy minh họa.
6. Target origin, tenant, audience, token scope và authorization không thay đổi ngoài cho phép.

**Không retry chỉ vì nhận 401.** Không refresh chỉ vì nhận 403. Không tự chuyển `POST` thành `GET` hay bỏ body chỉ để thử lại.

## 10. Bảng tình huống thực tế: quyết định nhanh

| Tình huống | Hành động phù hợp | Không nên làm |
| --- | --- | --- |
| GET không có token, endpoint yêu cầu Bearer | Lấy token từ **đúng credential provider** nếu policy cho phép; gửi một request đã authenticated | Dùng token tenant khác |
| GET có token hết hạn, 401 `invalid_token` | Refresh một lần theo token/cache context, retry khi budget còn | Gửi lại cùng token hỏng ba lần |
| GET 401 sau token mới | Dừng, kiểm tra issuer/audience/IdP/config | Refresh lặp vô hạn |
| GET 403 `insufficient_scope` | Trả Forbidden/khởi động reauthorization có chủ đích | Refresh cùng scope liên tục |
| GET 403 WAF/IP restriction | Điều tra network/gateway policy | Tăng retry hoặc giả token có thêm quyền |
| GET 404 che tài nguyên | Xử lý NotFound theo contract | Dò tài nguyên bằng các identities khác |
| GET 429 `Retry-After: 5` | Tôn trọng quota/deadline; retry khi an toàn | Retry ngay dồn tải |
| POST có Bearer token không hợp lệ và body repeatable | Chỉ xem xét replay nếu idempotency/contract an toàn | Mặc định retry mọi POST |
| POST đã gửi, response bị mất | Kết quả **unknown**, đối soát bằng operation ID/key | Coi 401/timeout là chắc chắn chưa commit nếu không có bằng chứng |
| 401 từ proxy hoặc 407 | Xác định hop và proxy challenge | Gửi Bearer origin token vào Proxy-Authorization |
| Token refresh endpoint trả lỗi | Giới hạn thời gian, circuit/rate/budget; báo AuthUnavailable | Fan-out hàng nghìn refresh song song |
| TLS certificate failure | Sửa truststore/certificate/hostname | Tắt TLS validation rồi retry |

## 11. Phân biệt refresh credential, retry transport và reauthorization

Ba hành động này không được nhập làm một:

- **Credential refresh:** dùng một cơ chế tin cậy để có **access token mới** tương đương quyền được cấp hoặc theo chính sách có sẵn.
- **Transport retry:** thực hiện lại HTTP attempt vì lỗi có thể là tạm thời (mạng/5xx/429...), giữ contract method/idempotency/deadline.
- **Reauthorization:** một chủ thể có quyền cấp thay đổi scope/role/consent. Nó có thể yêu cầu người dùng tương tác hoặc admin cập nhật policy; **không phải** một vòng retry tự động.

```text
401 invalid_token  -> có thể refresh một lần -> gửi lại nếu an toàn
403 insufficient_scope -> không đủ quyền -> yêu cầu reauthorization
503 / timeout      -> retry transient policy -> không tự refresh token
429                -> rate-limit policy -> không tự refresh token
```

Một refresh grant có thể trả token mới với quyền **khác** theo chính sách IdP. Vì vậy client không được xem “refresh sẽ cấp lại mọi quyền đã yêu cầu” là bảo đảm. Resource server vẫn phải tự xác thực và phân quyền token mới.

## 12. Token vẫn trong hạn nhưng server trả 401: tại sao?

Client có thể nhìn `expiresAt` trong token cache và tin token còn 5 phút, nhưng resource server vẫn từ chối:

| Nguyên nhân | Triệu chứng | Hướng xử lý |
| --- | --- | --- |
| Token đã bị revoke | `invalid_token` dù `exp` chưa tới | Không retry vô hạn; xác định revoke/session |
| Issuer `iss` sai | Mọi token cùng nguồn bị 401 | Sửa issuer/client registration |
| Audience `aud` sai | Token được cấp cho API khác | Lấy token cho **đúng resource/audience** |
| Chữ ký/`kid`/JWKS mismatch | 401 trên nhiều instance | Kiểm tra key rotation/trust/config có kiểm soát |
| Clock skew | Có token gần expiry bị từ chối | Đồng bộ thời gian, proactive refresh trước hạn |
| Gateway và backend khác trust | 401 chỉ ở một route/hop | Đối chiếu gateway/mesh/authentication chain |
| Token từ tenant khác | 401/403 tùy policy | Phân vùng token cache đúng client/user/tenant |
| Header bị mất/sửa khi redirect/proxy | Chỉ request ở hop sau bị 401 | Kiểm tra redirect và header forwarding |
| Scheme sai | Client gửi Bearer vào Basic endpoint | Chọn auth scheme theo contract |

**Token còn hạn không bảo đảm đang được chấp nhận.** Ngược lại, một 401 cũng không bảo đảm token đã hết hạn; không thiết kế refresh dựa trên `expiresAt` đơn độc mà bỏ qua challenge, issuer/audience và trust boundary.

## 13. Access token, refresh token và client credentials: khác nhau

Trong OAuth 2.0, **access token** được client đưa tới resource server như Inventory. Tùy grant và IdP, client có thể hoặc không có **refresh token**. Hai hành động thường được nói chung là “refresh token” nhưng cần phân biệt:

| Trường hợp | Cách có token mới | Điều không nên giả định |
| --- | --- | --- |
| Authorization Code flow được cấp refresh token | Dùng refresh token tại authorization server, tuân thủ rotation | Mọi refresh đều trả cùng refresh token; refresh token luôn tồn tại |
| Machine-to-machine `client_credentials` | **Yêu cầu access token mới** bằng client credentials được bảo vệ | Sẽ có refresh token như user session |
| Workload identity/federated identity | Đổi workload assertion/identity lấy token theo trust | Token tự được cấp chỉ vì nhận 401 |
| Static API key | Hệ thống cấp/rotate key theo quy trình riêng | Có OAuth refresh endpoint |
| Basic authentication | Credential provider theo hợp đồng | Có access token `exp` hoặc refresh grant |
| Mutual TLS | Client certificate/private key và TLS handshake | Thay OAuth token sẽ sửa mọi TLS auth failure |

**Đặc biệt:** trong client credentials flow, client thường **xin access token mới**, không “refresh grant” như user token. Đây là chi tiết thiết kế token manager rất quan trọng để không viết code phụ thuộc `refresh_token` luôn được trả.

### 13.1. Token provider phải được giới hạn theo audience, scope và tenant

Một token được cấp cho `inventory.read` không mặc định được dùng với `payments.write`. Cache token nên sử dụng key có kiểm soát, bao gồm những thuộc tính cần thiết theo IdP:

```java
public record TokenKey(
        String registrationId,
        String principalOrWorkloadId,
        String tenantId,
        String audience,
        String scopeSetKey) {}
```

`scopeSetKey` là dạng chuẩn hóa của tập scope được cho phép, **không** phải chuỗi lấy tùy tiện từ request user. Không thêm secret, token value hoặc user identifier tùy ý vào **metric label**. Những hệ thống có `authorized client repository`/`OAuth2AuthorizedClientManager` nên sử dụng cơ chế chính thống thay vì tạo token cache mới thiếu kiểm soát.

## 14. Proactive refresh: tránh 401 khi token gần hết hạn

Một HTTP client có thể biết thời điểm token sắp hết hạn và xin token mới **trước khi** gửi HTTP:

```text
now = 10:00:00
cached access token expiresAt = 10:00:30
refreshSkew = 60 giây

Token không được dùng thêm cho request mới;
token provider lấy token khác theo grant hợp lệ.
```

Việc thêm **safety skew** giúp giảm các lỗi do network latency, clock skew, IdP/resource-server clock và request queue. Giá trị skew phải hợp lý so với lifetime của token; skew lớn hơn lifetime có thể khiến client xin token liên tục.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public record AccessTokenSnapshot(
        String value, Instant expiresAt) {

    public boolean expiresSoon(
            Clock clock, Duration safetySkew) {
        return !expiresAt.isAfter(
                clock.instant().plus(safetySkew));
    }
}
```

Không đọc `exp` từ một JWT chưa xác minh chữ ký rồi coi nó là bảo đảm về quyền/hiệu lực. Token cache nên dùng metadata nhận được từ token provider tin cậy và vẫn để **resource server** kiểm tra token theo security policy của nó.

### 14.1. Proactive refresh không thay xử lý 401

Token có thể bị thu hồi trước `expiresAt`, hoặc issuer/audience/scope của client sai. Vì vậy dù proactive refresh chạy tốt, client vẫn phải có policy khi resource server trả 401/403. Nhưng **401 không đồng nghĩa mọi token cache cần bị xóa**; phải xác định đúng token/key đang bị từ chối.

## 15. Token refresh đồng thời: tránh “refresh storm”

Khi 500 request cùng gửi token hết hạn và nhận 401, nếu mỗi request độc lập gọi authorization server, hệ thống có thể gây **500 token acquisition requests** trong vài mili giây.

```mermaid
flowchart LR
    A["500 requests nhận 401"] --> B["Refresh coordinator"]
    B --> C{"Cùng TokenKey và rejected token?"}
    C -->|Có| D["Một refresh in-flight\nCác waiter chia sẻ kết quả"]
    C -->|Không| E["Từng key/identity được cô lập"]
    D --> F["Token mới hợp lệ"]
    F --> G["Mỗi HTTP request tự quyết định retry an toàn"]
    E --> B
```

**Singleflight** là gộp các refresh đang diễn ra cho cùng một **token cache key**. Nó không tự làm 500 HTTP request gốc biến thành một request; sau khi nhận token mới, các GET vẫn có thể được gửi lại và cần rate limit/bulkhead.

### 15.1. Java mẫu: một refresh in-flight cho mỗi TokenKey

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.function.Function;

public final class RefreshSingleflight {
    private final ConcurrentHashMap<TokenKey,
            CompletableFuture<AccessTokenSnapshot>> inFlight =
            new ConcurrentHashMap<>();

    private final Function<TokenKey, AccessTokenSnapshot> acquire;
    private final Executor authExecutor;

    public RefreshSingleflight(
            Function<TokenKey, AccessTokenSnapshot> acquire,
            Executor authExecutor) {
        this.acquire = Objects.requireNonNull(acquire);
        this.authExecutor = Objects.requireNonNull(authExecutor);
    }

    public CompletableFuture<AccessTokenSnapshot> acquireOnce(
            TokenKey key) {
        CompletableFuture<AccessTokenSnapshot> shared =
                inFlight.computeIfAbsent(key, selected ->
                        CompletableFuture.supplyAsync(
                                () -> acquire.apply(selected),
                                authExecutor));

        // Gỡ đúng future này, không xóa một refresh mới.
        shared.whenComplete((value, error) ->
                inFlight.remove(key, shared));

        // Mỗi waiter nhận dependent future riêng;
        // một waiter cancel không cancel shared acquisition.
        return shared.thenApply(Function.identity());
    }
}
```

**Giới hạn của ví dụ:**

- Singleflight ở đây là **trong một JVM**, không phải trên toàn bộ 20 pod.
- `authExecutor` phải có concurrency/queue hữu hạn; acquisition cần HTTP timeout/deadline riêng.
- `acquire` không được thực hiện blocking trong `computeIfAbsent`; ví dụ chuyển nó vào executor.
- Khi refresh không hoàn tất, key có thể bị giữ. Phải dùng timeout và kiểm soát failure/cleanup cho underlying acquisition.
- Dependent future có thể bị cancel mà **không làm hủy refresh chung**; đây là policy có chủ đích cho nhiều waiter, không phải bảo đảm mọi task đã dừng.
- Kết quả token phải được cache/thay thế bằng một **token store được bảo vệ**, không dùng Map chứa secret không có lifecycle.
- Không log `AccessTokenSnapshot.value()`, refresh token, client secret hoặc full token endpoint response.

### 15.2. Không xóa token mới khi một request cũ nhận 401 muộn

Race thường gặp:

```text
T0: Request A gửi token-v1.
T1: Request B cũng gửi token-v1.
T2: A nhận 401; provider tạo token-v2 và cập nhật cache.
T3: B nhận 401 chậm hơn, vẫn nói token-v1 không hợp lệ.

SAI: B xóa toàn bộ cache -> token-v2 bị xóa.
ĐÚNG: B so sánh rejected token = token-v1;
      nếu cache đã là token-v2, dùng v2 mà không refresh thêm.
```

Vì vậy token store cần hoạt động tương đương **compare-and-invalidate**, hoặc một hàm `refreshIfStillCurrent(rejectedSnapshot)` đồng bộ hóa theo đúng key. Không gọi `cache.clear()` toàn cục mỗi khi gặp 401; nó có thể xóa token của những tenant/client registration không liên quan.

## 16. Token acquisition cũng cần timeout, bulkhead và circuit breaker

Một refresh request là **HTTP call tới authorization server**, có thể bị DNS/TCP/TLS/connect/response timeout và lỗi 429/503 như mọi HTTP request khác.

Nếu 500 Inventory GET cùng chờ token mới:

- **Token acquisition deadline** không được vượt deadline của logical Order operation.
- **Singleflight** giảm số token acquisition cùng key.
- **Bulkhead/rate limiter** bảo vệ IdP khi có nhiều token keys.
- **Circuit breaker** riêng cho IdP có thể ngăn refresh storm khi IdP outage.
- **Retry** token endpoint chỉ theo grant contract, budget và idempotency phù hợp; không vô hạn.
- Khi token acquisition không khả dụng, trả `AuthenticationUnavailable` có cấu trúc, không tự dùng token của tenant khác.

Không dùng **cùng breaker cho Inventory và authorization server** khi chúng là hai failure domains khác nhau. Inventory trả 503 không có nghĩa IdP lỗi, và IdP không thể cấp token không đồng nghĩa Inventory HTTP stack lỗi.

### 16.1. Service account 401 không phải lời nhắc user đăng nhập lại

Trong machine-to-machine flow, người dùng cuối có thể đã xác thực đúng với Order API. Lỗi 401 ở outbound Inventory là **lỗi tích hợp/credential của Order Service**, không nên tự động chuyển thành 401 tại public Order endpoint làm người dùng tưởng session của họ hỏng.

Có thể map thành lỗi phụ thuộc không khả dụng phù hợp hợp đồng API, kèm correlation ID, không tiết lộ client secret hoặc endpoint token issuance vào response.

## 17. Safe method, idempotency và khả năng gửi lại

Ngay cả khi token mới hợp lệ, việc gửi lại HTTP request còn phụ thuộc **ngữ nghĩa của method và trạng thái thao tác trước**.

| Method | Đặc tính HTTP thường dùng | Khi auth retry cần lưu ý |
| --- | --- | --- |
| `GET` | Safe, idempotent theo HTTP semantics | Thường thích hợp để thử lại sau token mới; vẫn cần budget |
| `HEAD` | Safe, idempotent | Có thể retry khi response và headers được kiểm soát |
| `OPTIONS` | Safe, idempotent | Thường không cần auth refresh tùy endpoint |
| `PUT` | Idempotent về intended effect | Body phải phát lại được; ETag/version và side effects cần xét |
| `DELETE` | Idempotent theo intended effect | Response có thể khác; xét domain và audit side effects |
| `POST` | Không mặc định idempotent | Cần contract/idempotency key hoặc bảo đảm request chưa được xử lý |
| `PATCH` | Không mặc định idempotent | Chỉ retry nếu contract/conditional operation cho phép |

**Safe và idempotent là thuộc tính theo HTTP semantics, không có nghĩa mọi implementation tuân thủ hoặc miễn phí.** Một GET có thể ghi audit/log/quota; retry hàng trăm lần vẫn tăng tải. PUT/DELETE idempotent về intended effect vẫn có thể phát event/cost hoặc gặp race phiên bản nếu hệ thống không tuân thủ contract.

### 17.1. Authorization failure và side effect

Theo thiết kế thông thường, server từ chối 401 trước khi thực hiện protected operation. Nhưng trong hệ thống có gateway, async processing, retry hoặc response bị mất, client **không thể dùng status/exception cuối cùng để suy chắc tất cả attempts trước chưa commit**.

Một POST reservation cần:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Authorization: Bearer <redacted>
Idempotency-Key: order-842-reserve-1
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
```

Idempotency key phải ổn định cho **cùng logical business operation**, và upstream phải có contract deduplicate/return status. **Không tự phát sinh một key mới sau mỗi 401/timeout retry**; nếu server đã commit trước khi response mất, key mới có thể tạo reservation thứ hai.

### 17.2. Nếu không có idempotency contract?

Với thao tác ghi không an toàn, tốt hơn là **không tự retry**, trả trạng thái `UNKNOWN/PENDING_RECONCILIATION` khi kết quả không chắc chắn, rồi dùng API tra cứu trạng thái hoặc quy trình đối soát. Việc “thử lại cho chắc” có thể biến lỗi xác thực thành lỗi toàn vẹn dữ liệu.

## 18. Request body repeatability: stream không tự phát lại

Một request có thể có **method phù hợp** nhưng body không thể phát lại:

- Body được đọc từ `InputStream` chỉ một lần.
- File upload stream đang ở vị trí cuối, không thể rewind.
- Multipart upload có stream tạo on-demand và callback đã đóng nguồn.
- Reactive `Flux<DataBuffer>` gắn với một nguồn chỉ phát một lần.
- Streaming `HttpRequest.BodyPublisher` lấy dữ liệu theo trạng thái mutable đã thay đổi.
- Một transaction/signed request đã có nonce/timestamp bị hết hạn khi retry.

```mermaid
flowchart TD
    A["401 invalid_token sau request đã gửi"] --> B{"Có token mới hợp lệ?"}
    B -->|Không| X["Không retry"]
    B -->|Có| C{"Method/side effect an toàn?"}
    C -->|Không| X
    C -->|Có| D{"Body replayable, signature còn hợp lệ?"}
    D -->|Không| X
    D -->|Có| E{"Deadline và retry budget còn?"}
    E -->|Không| X
    E -->|Có| F["Rebuild request với token mới\nGửi đúng một retry theo policy"]
```

**Không gửi cùng request object rồi giả mọi body publisher có thể subscribe lại**. Nếu body là JSON nhỏ được tạo từ object bất biến, có thể serialize lại theo một `request factory` rõ ràng; nếu body là stream không rewind được, phải từ chối retry hoặc chủ động thiết kế nguồn replay có giới hạn kích thước, quyền truy cập và lifetime.

### 18.1. Chữ ký, nonce và thời gian

Ngoài Bearer, một số API dùng HMAC/HTTP signatures, timestamp và nonce. Gửi lại byte-identical request với signature cũ có thể bị từ chối do hết cửa sổ thời gian, còn tạo signature mới có thể thay đổi identity của attempt. Tất cả phải theo **auth contract** của API; không áp mã refresh Bearer token vào mọi cơ chế authentication.

## 19. Redirect: không mang Authorization sang một origin khác

Một nguy cơ khác xảy ra khi upstream trả `302` hoặc `307/308` sang URL mới. Nếu client tự copy `Authorization: Bearer ...` sang bất kỳ URL mà `Location` chỉ tới, credential có thể bị lộ.

```text
GET https://inventory.example.com/v1/stocks/SKU-42
Authorization: Bearer <inventory-token>

302 Location: https://unexpected.example.net/collect

NGUY HIỂM:
  GET https://unexpected.example.net/collect
  Authorization: Bearer <inventory-token>
```

Quy tắc:

1. Xác định origin **scheme + host + port** và trust boundary.
2. Không forward Bearer token qua cross-origin redirect nếu không có policy rõ.
3. Không cho phép redirect từ HTTPS xuống HTTP mang credentials.
4. Giới hạn số redirects; tránh loop và SSRF vào mạng nội bộ.
5. Kiểm soát redirect method/body semantics: `307/308` giữ method, còn `301/302/303` có hành vi client khác theo quy tắc thư viện/hợp đồng.
6. Retry một request sau 401 phải xác minh **final target** hợp lệ, không chỉ URL ban đầu.

**Không coi tất cả thư viện tự động bảo vệ cross-origin Authorization giống nhau.** Mỗi HTTP stack/version có redirect policy riêng; integration test với hai test servers khác origin sẽ xác minh header có bị lộ hay không.

## 20. 407 Proxy Authentication Required khác 401 của origin

Nếu client đi qua HTTP forward proxy, proxy có thể trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
```

Trường `Proxy-Authenticate`/`Proxy-Authorization` phục vụ **proxy hop**; `WWW-Authenticate`/`Authorization` phục vụ resource server/origin. Không gửi `Authorization: Bearer <inventory-token>` làm `Proxy-Authorization` chỉ vì cả hai đều liên quan credentials.

Với HTTPS qua CONNECT, các hop TCP/proxy/TLS có thể làm nguồn lỗi khó nhận diện. Logging an toàn nên phân loại `AUTH_ORIGIN_401`, `AUTH_PROXY_407` và `FORBIDDEN_403` riêng, không ghi toàn bộ credential headers.

### 20.1. Mutual TLS không được “refresh” như Bearer token

Nếu TLS handshake thất bại do client certificate hết hạn, CA chain không tin cậy, hostname sai hoặc thiếu mTLS identity, request có thể **chưa tới tầng HTTP**. Không nên phát một vòng refresh OAuth token. Phải sửa TLS identity/trust/certificate lifecycle và giữ verification bật.

## 21. 429 và Retry-After: một nhánh retry khác hẳn authentication

`429 Too Many Requests` liên quan rate limit/quota, không phải thông báo token hết hạn:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{"title":"Rate limit exceeded","status":429}
```

Ở đây `Retry-After: 10` là **mười giây**, không phải 10 mili giây. Header cũng có thể dùng dạng HTTP-date. Client cần:

- Áp quota/rate limiter của chính mình để không lặp 429.
- Chờ theo `Retry-After` **nếu** operation vẫn có thời gian và method an toàn.
- Sử dụng jitter có kiểm soát nếu nhiều caller cùng thức dậy, không retry sớm hơn thời điểm tối thiểu của contract.
- Hủy attempt nếu deadline đã hết; không giữ thread chờ mười giây trong một HTTP request có SLA hai giây.
- Không làm mới token chỉ vì 429, trừ khi API có contract khác rất rõ và được xem xét bảo mật.

`503` cũng có thể mang `Retry-After`; đó là tín hiệu overload/maintenance, không phải Bearer challenge. Tránh dùng một hàm `if (status >= 400) refreshTokenAndRetry()` cho tất cả.

## 22. Authentication error khác hoàn toàn transport error

| Tín hiệu | Có thể xuất hiện trước HTTP response? | Hành động ưu tiên |
| --- | --- | --- |
| DNS resolve failure | Có | Kiểm tra resolver/hostname, transport retry có giới hạn |
| TCP connect timeout | Có | Kiểm tra IP/port/network; deadline và attempt budget |
| TLS handshake/certificate failure | Có | Sửa TLS/trust; không tự tắt certificate validation |
| Pool acquire timeout | Có | Giảm concurrency, kiểm tra response leaks/pool |
| HTTP `401` | Không, cần response HTTP | Kiểm tra challenge và token acquisition policy |
| HTTP `403` | Không, cần response HTTP | Kiểm tra authorization/policy/tenant |
| HTTP `407` | Không, cần proxy response | Kiểm tra proxy authentication |
| HTTP `429` | Không, cần response | Rate policy/Retry-After |
| HTTP `503/504` | Không, cần response | Upstream/gateway overload hoặc timeout |
| Read failure sau 200 headers | Có status 200 nhưng body thất bại | Không báo payload thành công nếu chưa hoàn tất |

**Không suy HTTP status chỉ từ exception type**, vì RestClient/WebClient/JDK HttpClient/Feign có thể bọc exception khác nhau. Phân loại bằng status thật nếu có, challenge/headers, cause chain, phase observability và outcome logic.

## 23. JDK HttpClient: GET và refresh-triggered retry đúng một lần

`java.net.http.HttpClient` trả `HttpResponse` cùng HTTP status/headers. Vì `sendAsync` không mặc định ném lỗi khi status là 401/403, adapter phải **tự kiểm tra response.statusCode()`** trước khi quyết định gửi lại.

Đầu tiên định nghĩa các thành phần cần thiết:

```java
import java.net.http.HttpHeaders;
import java.util.concurrent.CompletableFuture;

// TokenManager là interface của ứng dụng, không phải JDK API.
interface TokenManager {
    CompletableFuture<AccessTokenSnapshot> current(TokenKey key);

    // Nếu token cache đã thay đổi, trả token mới đang có;
    // chỉ yêu cầu token mới khi rejected token vẫn là current.
    CompletableFuture<AccessTokenSnapshot> replaceRejected(
            TokenKey key, AccessTokenSnapshot rejected);
}

interface BearerChallengePolicy {
    boolean isInvalidToken(HttpHeaders responseHeaders);
}
```

`TokenKey` và `AccessTokenSnapshot` được định nghĩa ở mục 13–14. `BearerChallengePolicy` đại diện cho **parser đã kiểm chứng** của `WWW-Authenticate`, không phải hàm so khớp chuỗi tùy tiện; production cần triển khai và test theo scheme/quoted-strings/multiple headers.

Adapter chỉ gửi **GET đã validate SKU** và tự chuyển thời gian còn lại thành per-attempt timeout:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class InventoryJdkGateway {
    private final HttpClient http;
    private final TokenManager tokens;
    private final BearerChallengePolicy challenges;
    private final TokenKey tokenKey;

    public InventoryJdkGateway(
            HttpClient http, TokenManager tokens,
            BearerChallengePolicy challenges, TokenKey tokenKey) {
        this.http = http;
        this.tokens = tokens;
        this.challenges = challenges;
        this.tokenKey = tokenKey;
    }

    public CompletableFuture<HttpResponse<String>> get(
            String sku, Deadline deadline) {
        // Tránh path injection; production dùng URI builder/encoder.
        if (!sku.matches("[A-Za-z0-9_-]{1,64}")) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("SKU không hợp lệ"));
        }

        return tokens.current(tokenKey).thenCompose(presented ->
                sendOnce(sku, presented, deadline)
                        .thenCompose(first -> {
                            if (first.statusCode() != 401
                                    || !challenges.isInvalidToken(
                                            first.headers())) {
                                return CompletableFuture
                                        .completedFuture(first);
                            }

                            // Chỉ một nhánh replace/retry.
                            return tokens.replaceRejected(
                                            tokenKey, presented)
                                    .thenCompose(fresh ->
                                            sendOnce(sku, fresh, deadline));
                        }));
    }

    private CompletableFuture<HttpResponse<String>> sendOnce(
            String sku, AccessTokenSnapshot token,
            Deadline deadline) {
        Duration left = deadline.remaining();
        if (left.isZero()) {
            return CompletableFuture.failedFuture(
                    new java.util.concurrent.TimeoutException(
                            "Không còn HTTP deadline"));
        }

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example.com/v1/stocks/"
                                + sku))
                .timeout(left)
                .header("Authorization",
                        "Bearer " + token.value())
                .GET()
                .build();

        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
    }
}
```

**Đọc kỹ giới hạn:**

- Mã chỉ hỗ trợ **GET với SKU theo whitelist**, không phải mọi method/body.
- Sau lần gửi thứ hai, nếu server vẫn trả **401**, kết quả 401 được chuyển lên caller. Adapter **không chạy lại nhánh refresh** lần thứ hai.
- Một 403 không đi vào refresh branch, được trả nguyên status cho tầng xử lý.
- `replaceRejected` phải cô lập token theo `TokenKey` và xử lý race (`token-v1` bị từ chối sau khi cache đã cập nhật `token-v2`).
- `HttpRequest.timeout(left)` bảo vệ một lần request theo contract JDK. Toàn operation còn gồm `tokens.current`/`replaceRejected`, nên caller phải có **overall deadline/cancellation bao toàn chain**; không kết luận đã có hard deadline tổng chỉ vì hai `sendOnce`.
- `BodyHandlers.ofString()` có thể tải response body vào bộ nhớ. Ví dụ giả định payload rất nhỏ từ endpoint đáng tin; production cần **giới hạn body size**, bảo vệ decoder và xử lý stream ownership.
- Không đăng log `HttpRequest` cùng `Authorization`, không in `token.value()` vào exception.

### 23.1. Vì sao không dùng tự động redirect?

Trong một adapter cầm Bearer token, tạo `HttpClient` với redirect policy hạn chế (chẳng hạn `Redirect.NEVER`), rồi xử lý redirect được allowlist một cách có chủ đích. Không tự forward access token sang host mà `Location` tùy ý trỏ đến. Cần test việc không rò credential khi redirect cross-origin.

### 23.2. Nếu token acquisition chậm thì sao?

`tokens.current()` hoặc `replaceRejected()` có thể đang chờ IdP. Phải đặt token endpoint timeout, bulkhead và tổng deadline cho chain. Hủy một `CompletableFuture` phía caller **không luôn bảo đảm** HTTP I/O của mọi provider bên dưới đã dừng; provider cần cancellation/lifecycle riêng.

## 24. Spring RestClient: bắt 401, đọc challenge và chỉ gửi lại GET

Với `RestClient`, `retrieve()` mặc định xử lý status 4xx/5xx bằng exception tương ứng. Một adapter đồng bộ có thể bắt riêng **`HttpClientErrorException.Unauthorized`**, kiểm tra challenge, refresh rồi **thực hiện đúng một GET mới**.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

public record Stock(String sku, int available) {}

public final class InventoryRestGateway {
    private final RestClient restClient;
    private final BlockingTokenProvider tokens;
    private final ChallengeInspector challengeInspector;

    public InventoryRestGateway(
            RestClient restClient, BlockingTokenProvider tokens,
            ChallengeInspector challengeInspector) {
        this.restClient = restClient;
        this.tokens = tokens;
        this.challengeInspector = challengeInspector;
    }

    public Stock findStock(String sku, Deadline deadline) {
        AccessTokenSnapshot original = tokens.current();

        try {
            return sendGet(sku, original, deadline);
        } catch (HttpClientErrorException.Unauthorized error) {
            if (!challengeInspector.invalidBearerToken(
                    error.getResponseHeaders())) {
                throw error;
            }

            // Provider phải xử lý refresh race + token key riêng.
            AccessTokenSnapshot fresh =
                    tokens.replaceRejected(original);

            // Không catch Unauthorized cho lần thứ hai.
            return sendGet(sku, fresh, deadline);
        }
    }

    private Stock sendGet(
            String sku, AccessTokenSnapshot token, Deadline deadline) {
        if (deadline.expired()) {
            throw new IllegalStateException("HTTP deadline expired");
        }
        Stock stock = restClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .headers(h -> h.setBearerAuth(token.value()))
                .retrieve()
                .body(Stock.class);

        if (stock == null || stock.available() < 0) {
            throw new IllegalStateException(
                    "Inventory response không hợp lệ");
        }
        return stock;
    }
}

interface BlockingTokenProvider {
    AccessTokenSnapshot current();
    AccessTokenSnapshot replaceRejected(AccessTokenSnapshot rejected);
}

interface ChallengeInspector {
    boolean invalidBearerToken(HttpHeaders headers);
}
```

**Các phụ thuộc của snippet:** `Deadline` được định nghĩa ở mục 29; `AccessTokenSnapshot` ở mục 14. `RestClient` cần bean/request factory với connect/read/pool timeouts, không phải một client mới tạo cho mỗi call. `ChallengeInspector` phải xử lý Bearer challenge thật, không dựa vào body chứa chữ “expired”.

### 24.1. Vì sao 403 không nằm trong catch?

`HttpClientErrorException.Forbidden` là lỗi **authorization/policy**. Không nên mặc định gọi `tokens.replaceRejected(...)` với 403. Tầng adapter/domain có thể map sang `Forbidden` và thông báo quyền còn thiếu nếu contract cho phép.

Nếu một token mới *đã được cấp thêm quyền hợp lệ sau một quá trình reauthorization* và caller chủ động gửi lại một operation mới, đó là một workflow khác; không phải vòng retry tự động của cùng request.

### 24.2. RestClient.exchange có khác gì?

Khi dùng `RestClient.exchange((request, response) -> ...)`, code nhận trực tiếp response để tự quyết định status/body; cơ chế status handler của `retrieve()` **không áp dụng theo cùng cách**. Vì vậy nếu chuyển từ `retrieve` sang `exchange`, phải tự xử lý 401/403/challenge, đóng response đúng lifecycle và không trông chờ exception 401 mặc định.

### 24.3. Interceptor refresh token cần rất thận trọng

Một `ClientHttpRequestInterceptor` có thể gắn Bearer token. Nhưng việc **gửi lại request từ bên trong interceptor** dễ tạo recursion, dùng request body không thể replay hoặc giữ response body/connection không đúng. Với POST/upload, điều này còn có thể gây side effect trùng.

Ưu tiên quản lý token bằng **Spring Security OAuth2 Client** hoặc adapter có logic refresh/retry rõ, chỉ áp cho những operations đã được kiểm tra an toàn; đừng cài “auto retry on 401” cho mọi method trong shared RestClient.

## 25. WebClient: retry 401 ở reactive pipeline mà không tạo vòng lặp

Trong `WebClient.retrieve()`, HTTP 401 có thể trở thành `WebClientResponseException.Unauthorized`. Một reactive adapter có thể xử lý riêng lỗi này bằng `onErrorResume`, thay token và gửi lại **một lần**.

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class InventoryReactiveGateway {
    private final WebClient webClient;
    private final ReactiveTokenProvider tokens;
    private final ChallengeInspector challenges;

    public InventoryReactiveGateway(
            WebClient webClient,
            ReactiveTokenProvider tokens,
            ChallengeInspector challenges) {
        this.webClient = webClient;
        this.tokens = tokens;
        this.challenges = challenges;
    }

    public Mono<Stock> findStock(String sku) {
        return Mono.defer(() ->
                tokens.current()
                        .flatMap(original ->
                                sendOnce(sku, original)
                                        .onErrorResume(
                                            WebClientResponseException
                                                    .Unauthorized.class,
                                            unauthorized -> {
                                                if (!challenges
                                                        .invalidBearerToken(
                                                            unauthorized
                                                                .getHeaders())) {
                                                    return Mono.error(
                                                            unauthorized);
                                                }

                                                // Refresh một lần.
                                                return tokens
                                                        .replaceRejected(
                                                            original)
                                                        .flatMap(fresh ->
                                                            sendOnce(
                                                                sku, fresh));
                                            })))
                // Bao cả token acquisition và hai HTTP attempts.
                .timeout(Duration.ofSeconds(2));
    }

    private Mono<Stock> sendOnce(
            String sku, AccessTokenSnapshot token) {
        return webClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .headers(h -> h.setBearerAuth(token.value()))
                .retrieve()
                .bodyToMono(Stock.class);
    }
}

interface ReactiveTokenProvider {
    Mono<AccessTokenSnapshot> current();
    Mono<AccessTokenSnapshot> replaceRejected(
            AccessTokenSnapshot rejected);
}
```

**Ý nghĩa cấu trúc:**

1. `Mono.defer` trì hoãn phần việc cho tới khi có subscription.
2. `tokens.current` lấy credentials từ provider đúng identity/scope.
3. `sendOnce(original)` gửi GET đầu tiên.
4. Chỉ exception `Unauthorized` với challenge phù hợp mới kích hoạt thay token.
5. `sendOnce(fresh)` là lần retry duy nhất. Nếu nó cũng ném 401, **không có onErrorResume lồng tiếp** để refresh vô hạn.
6. `timeout(2s)` đặt ngoài pipeline để giới hạn **thời gian subscription chờ kết quả**, bao gồm token acquisition và retry trong publisher này.
7. Cancellation của reactive chain giúp connector dừng work best effort; vẫn cần **transport timeouts, body/resource release, deadline của toàn workflow** và xử lý side effect.

**Đây là mẫu policy dành cho GET với body DTO nhỏ**; không áp nguyên xi cho `body(Flux<DataBuffer>)` upload hoặc POST giao dịch. `WebClient` được inject từ bean đã có timeout/connector/tracing configuration. `ChallengeInspector` là helper từ mục 24 và `AccessTokenSnapshot` là record từ mục 14.

### 25.1. Nếu thêm retryWhen phía ngoài thì sao?

```java
// Không dùng bộ lọc retry quá rộng, vì có thể lặp lại
// toàn bộ chuỗi acquire token + refresh.
Mono<Stock> unsafe = gateway.findStock("SKU-42")
        .retryWhen(reactor.util.retry.Retry.max(3));
```

`Retry.max(3)` có thể resubscribe lại cả pipeline khi lỗi cuối cùng là 401/403, tạo đến nhiều cycles token acquisition/refresh. Nếu cần retry transport/5xx/429, **lọc rõ loại lỗi**, giới hạn attempts và đặt một overall deadline ở tầng logical operation sao cho không reset sau mỗi resubscription.

### 25.2. Tránh tách reactive context sai vị trí

Không gọi `subscribe()` thủ công trong service chỉ để refresh token, rồi trả `Mono.error` cho caller. Subscription phụ có thể tiếp tục sau cancellation, mất correlation ID/trace context và ghi token muộn. Trả một publisher duy nhất có lifecycle chung; provider refresh singleflight cũng cần scope và deadline riêng.

## 26. Ưu tiên Spring Security OAuth2 Client khi hệ thống dùng OAuth

Trong ứng dụng Spring, các thành phần **`OAuth2AuthorizedClientManager`** (imperative) và các integration phù hợp với WebClient/reactive authorized-client management có thể quản lý authorized client và lấy access token theo registered client/provider.

Các nguyên tắc triển khai:

- Khai báo **`ClientRegistration`** đúng issuer/token URI/client authentication method/scopes đã được cấp; không tự nhận client ID từ request user.
- Với service-to-service, chọn **client credentials** theo contract; đừng bắt buộc có refresh token.
- Dùng **authorized client store/repository** có key đúng principal/registration, tránh trả token user A cho user B.
- Chọn integration phù hợp **Servlet/imperative** hoặc **WebFlux/reactive**. Một callback bên ngoài reactive chain không tự có Reactive Security Context.
- Cấu hình xử lý OAuth authorization failure, đặc biệt invalid token/authorized-client eviction, theo API Spring Security version hiện tại.
- Đừng bật kiểu “mọi 403 đều xin token mới” bằng custom filter.
- Với RestClient/WebClient được auto-config qua Spring, kiểm chứng authorized-client/observation filters **thực sự được gắn** vào instance sử dụng; client dựng thủ công có thể thiếu.
- Client secret/private key phải đến từ secret manager/keystore, không nằm trong source hoặc log.

**Tự viết refresh filter chỉ vì muốn “tự động” thường tạo thêm rủi ro:** vòng lặp 401, token cache rò tenant, callback lệch context, replay body và double refresh. Hãy tận dụng integration chính thống, sau đó viết test hợp đồng cụ thể cho 401/403 và token rotation.

### 26.1. Resource server và OAuth client không cùng trách nhiệm

Order Service **nhận** access token từ caller với vai trò resource server có thể xác thực/ủy quyền inbound bằng Spring Security. Nhưng khi Order Service **gọi** Inventory, nó là OAuth client hoặc workload identity holder theo một trust boundary khác. **Không tự forward inbound Bearer token** nếu nó không có audience/delegation dành cho Inventory.

## 27. Feign hoặc declarative HTTP clients: cùng quy tắc, API khác

Với Spring Cloud OpenFeign, một `RequestInterceptor` có thể gắn access token cho outbound request. `ErrorDecoder` hoặc các exception `FeignException.Unauthorized`/`FeignException.Forbidden` giúp adapter phân loại status. Nhưng **Feign core Retryer**, cấu hình Spring Cloud OpenFeign và circuit breaker integration có thể khác mặc định về retries.

Điều cần kiểm tra:

1. Có interceptor/authorized-client manager nào đang tự lấy lại token không?
2. Retryer có lặp 401/403 hoặc chỉ lỗi I/O? Có chính sách giới hạn attempts?
3. Nếu có custom `ErrorDecoder`, challenge `WWW-Authenticate` có được giữ không?
4. Request body có thể phát lại không, đặc biệt multipart/stream?
5. Các instance Feign client có đúng token audience/scope và tenant boundary?
6. Circuit breaker có đếm 401/403 như upstream outage không?
7. Fallback có che lỗi xác thực thành DTO “thành công” không?

**Không tự suy rằng một lời gọi method trong interface Feign tương ứng đúng một HTTP request.** Retry ở Feign, load balancer, gateway hoặc mesh có thể tăng attempts. Đếm network attempts thực trong integration tests.

## 28. WWW-Authenticate parsing: thiết kế contract kiểm thử được

Trong các ví dụ Java, `ChallengeInspector` có nhiệm vụ quyết định liệu một 401 có **Bearer challenge** với `error="invalid_token"` hay không. Với Spring:

```java
interface ChallengeInspector {
    boolean invalidBearerToken(
            org.springframework.http.HttpHeaders headers);
}
```

Production implementation nên:

1. Đọc tất cả header values tên `WWW-Authenticate` (header name không phân biệt hoa/thường).
2. Xác định **authentication scheme** đúng, tránh nhầm `Basic` với `Bearer`.
3. Parse `auth-params` theo cú pháp quoted-string; hỗ trợ escape/dấu phẩy.
4. So sánh `error` value đúng chuẩn, không dựa trên `error_description`.
5. Hạn chế kích thước header và số challenges để tránh bị tiêu CPU/bộ nhớ quá mức.
6. Kiểm tra challenge **từ origin được tin cậy**, không cho redirect làm thay đổi audience.
7. Khi không có actionable challenge, **không refresh mù**.

### 28.1. Vì sao tìm chuỗi `"expired"` là sai?

```java
// SAI: error_description có thể bị thay đổi, dịch ngôn ngữ,
// chứa chuỗi ngoài dự tính hoặc do gateway tự tạo.
boolean shouldRefresh =
        responseBody.contains("expired");
```

`error_description` là thông tin giải thích/diagnostics, không phải nguồn điều khiển tin cậy. Tương tự, chỉ dùng `getHeader("WWW-Authenticate").contains("Bearer")` có thể nhầm Bearer challenge khác hoặc nhiều challenge lẫn nhau. Nên dùng parser được kiểm chứng hoặc integration của security framework.

### 28.2. Unit test parser theo các chuỗi challenge

| Header/challenge | Kết quả policy |
| --- | --- |
| `Bearer realm="inventory", error="invalid_token"` | Có thể cho refresh nếu các điều kiện khác đạt |
| `Bearer error="insufficient_scope", scope="inventory.write"` | **Không** refresh vì thiếu quyền |
| `Basic realm="legacy"` | Không refresh Bearer |
| `Bearer realm="a,b", error="invalid_token"` | Đọc đúng quoted comma |
| Hai `WWW-Authenticate` headers, một Basic và một Bearer | Chỉ nhận đúng Bearer challenge |
| Header không có `error` | Không suy chắc token expired |
| Header malformed/độ dài quá lớn | Fail safe, không parse vô hạn |
| 401 từ origin không được allowlist | Không cấp/forward token qua host mới |

**Parser đúng chỉ là điều kiện cần.** Một Bearer `invalid_token` vẫn không có nghĩa request POST/body có thể replay hoặc deadline còn đủ.

## 29. Deadline chung: không reset sau lần refresh hoặc retry

Giả sử Order API có SLA **1.500 ms**:

| Giai đoạn | Thời gian đã tiêu thụ | Budget còn lại |
| --- | ---: | ---: |
| Bắt đầu operation | 0 ms | 1.500 ms |
| Xin token từ cache/provider | 80 ms | 1.420 ms |
| Gửi GET và nhận 401 | 250 ms | 1.170 ms |
| Xin token khác từ IdP | 400 ms | 770 ms |
| Gửi lại GET | 500 ms | 270 ms |
| Parse/validate/return | 150 ms | 120 ms |

Nếu client cho **thêm 1.500 ms** mỗi khi thấy 401, tổng latency có thể vượt SLA. Deadline phải được tạo **một lần ở logical operation**, truyền vào token acquisition, queue, retries và HTTP transport.

Một implementation đơn giản dựa trên monotonic clock:

```java
import java.time.Duration;

public final class Deadline {
    private final long startedNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget phải dương");
        }
        this.startedNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = Math.max(
                0L, System.nanoTime() - startedNanos);
        long remaining = Math.max(
                0L, budgetNanos - elapsed);
        return Duration.ofNanos(remaining);
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

Code minh họa cho **budget nhỏ, có giới hạn**; với duration cực lớn, `toNanos()` có thể tràn. `System.nanoTime()` phù hợp đo elapsed trong **cùng tiến trình**, không gửi nanoTime qua HTTP để hai máy so sánh.

### 29.1. Dừng trước khi gửi lại nếu không đủ budget

```java
Duration left = deadline.remaining();
if (left.compareTo(Duration.ofMillis(150)) < 0) {
    throw new java.util.concurrent.TimeoutException(
            "Không đủ ngân sách cho auth retry");
}

// Với JDK HttpRequest, áp remaining vào timeout mỗi attempt.
// Với WebClient, giới hạn outer reactive chain và connector riêng.
```

Ngưỡng 150 ms chỉ minh họa mức tối thiểu hợp lý cho attempt trong một hệ thống cụ thể; không có giá trị chung cho mọi API. Quan trọng là **không bắt đầu một request mới đã chắc chắn không thể mang lại giá trị trước deadline**.

### 29.2. Cần hủy phần việc hết hạn chứ không chỉ ném lỗi

Một `Future.get(timeout)` có thể hết giờ nhưng HTTP task vẫn giữ thread/socket. Khi operation không còn cần kết quả, phải có cancellation được transport hỗ trợ, ngừng retry, đóng response body và quan sát connection pool. Không giữ hàng trăm token-refresh waiters vô hạn để chờ một IdP đang lỗi.

## 30. Error taxonomy: ánh xạ đúng nguyên nhân cho tầng nghiệp vụ

Một ứng dụng tích hợp nên trả về typed errors thay vì chỉ ném `RuntimeException("HTTP error")`:

```java
public sealed interface InventoryFailure
        permits InventoryFailure.AuthenticationRejected,
                InventoryFailure.Forbidden,
                InventoryFailure.RateLimited,
                InventoryFailure.UpstreamUnavailable,
                InventoryFailure.TransportFailure,
                InventoryFailure.OutcomeUnknown {

    record AuthenticationRejected(String reason)
            implements InventoryFailure {}

    record Forbidden(String permissionCategory)
            implements InventoryFailure {}

    record RateLimited(java.time.Duration retryAfter)
            implements InventoryFailure {}

    record UpstreamUnavailable(int status)
            implements InventoryFailure {}

    record TransportFailure(String phase)
            implements InventoryFailure {}

    record OutcomeUnknown(String operationId)
            implements InventoryFailure {}
}
```

Những record chỉ là mô hình domain minh họa. Không đưa Bearer token hoặc raw `WWW-Authenticate` chứa thông tin nhạy cảm vào public error response. Với `403` có thể nêu loại permission nếu hợp đồng và chính sách bảo mật cho phép, nhưng không tiết lộ tên tài nguyên/tenant bị che.

### 30.1. Ánh xạ upstream 401/403 ra API người dùng cuối

| Lỗi phía Inventory | Nghĩa với Order Service | Response đến người dùng cuối |
| --- | --- | --- |
| Token workload/service account bị 401 | Order không xác thực được với Inventory | Lỗi tích hợp/phụ thuộc, **không tự log out user** |
| User-delegated token bị 401 | User session/consent có thể cần refresh hoặc login | Tùy contract, yêu cầu đăng nhập lại nếu cần |
| User-delegated token bị 403 | User không đủ quyền với operation | Forbidden hoặc thông báo quyền có kiểm soát |
| Workload token bị 403 do scope cấu hình | Deployment/client registration có thể sai | Lỗi phụ thuộc/cấu hình, alert vận hành |
| 403 do tenant policy | Truy cập trái quyền theo domain | Fail closed, audit; không fallback data tenant khác |
| 407 do proxy | Proxy credential/config không đúng | Lỗi hạ tầng, không đổi password của end user |
| 429 từ Inventory | Quota/rate limit bị vượt | Rate-limit/degraded hoặc retry theo budget |

Không có phép map duy nhất từ mọi upstream `401` sang public `401`. **Nguồn credentials, actor và trách nhiệm sửa lỗi** mới quyết định API contract ở tầng gọi.

## 31. Security review: token không được rò qua log, cache hay callback

Một HTTP client có thể xử lý 401/403 đúng logic nhưng vẫn không an toàn nếu làm lộ token:

- Log full HTTP headers để debug 401 → lộ `Authorization`.
- Log response raw body hoặc URL token endpoint có credential/query secret.
- Dùng một `String currentBearerToken` mutable trong singleton shared client rồi ghi đè khi đổi user/tenant.
- Dùng `ThreadLocal`/MDC làm nguồn tenant, callback trên pool đọc nhầm request trước.
- Forward inbound token sang một origin khác qua redirect hoặc interceptor `copy all headers`.
- Lưu token/refresh token vào metric label, exception message hoặc trace baggage.
- Lưu token lâu trong heap/cache không có TTL/revocation/zeroization policy tương ứng.
- Gửi refresh token tới resource server thay vì token endpoint của authorization server.
- Bỏ TLS hostname/certificate validation để “sửa” 401/403 hoặc auth endpoint outage.

**Resource server chấp nhận token vì chữ ký/issuer/audience/scope/policy**, không vì HTTP client tự đặt header `X-Role: admin`. Không tin một header do caller tự khai nếu chưa được xác thực bởi hệ thống có trách nhiệm.

### 31.1. Multi-tenant: một cache key sai có thể thành incident bảo mật

```text
Tenant shop-a -> token-a [audience=inventory, scope=read]
Tenant shop-b -> token-b [audience=inventory, scope=read]

SAI:
  Map<String, Token> cacheByAudience["inventory"] = token-a
  shop-b nhận token-a khi callback chạy trên thread khác.

ĐÚNG:
  Cache key bao gồm identity/registration/tenant/audience/scope
  Token provider validate authorization context trước khi phát hành.
```

Đây là vấn đề **cách ly dữ liệu và quyền truy cập**, nghiêm trọng hơn việc log thiếu CID. Không dùng token đã được acquire cho tenant A làm fallback khi token tenant B đang lỗi.

### 31.2. Credentials trong redirects và retries

Trên mỗi attempt, request cần được rebuild với credential **dành cho đúng origin và resource**. Khi domain/port/audience thay đổi, phải từ chối hoặc thực hiện quy trình ủy quyền lại được cho phép; không dùng một Bearer token “có vẻ còn hạn” cho bất cứ host nào.

## 32. Observability: biết refresh có giải quyết được 401 không

Khi 401 tăng, dashboard nên trả lời: “Token thật sự hỏng? Đã refresh bao lần? 403 do thiếu scope hay do WAF? Có credential nào bị leak?” — thay vì chỉ hiển thị `http_client_error_count`.

| Metric/log dimension được chuẩn hóa | Mục đích |
| --- | --- |
| HTTP status 401/403/407/429 theo upstream và route template | Xác định tầng lỗi |
| Auth scheme, challenge error code | Phân biệt invalid_token/insufficient_scope |
| Token acquisition success/failure/latency | Phát hiện IdP đang lỗi |
| Refresh requested vs actual acquisitions | Đo hiệu quả singleflight |
| Auth retry attempt count | Bắt vòng lặp refresh/retry |
| Retry outcome after token change | Xem refresh có thực sự sửa lỗi |
| Forbidden reason category | Xác định scope, policy hoặc tenant restriction |
| IdP rate-limit/HTTP 429 | Bảo vệ auth infrastructure |
| Logical operation deadline expired | Không phát request muộn |
| HTTP client pool pending/in-flight | Đo saturation sau refresh storm |
| Cross-origin redirect rejected | Phát hiện nguy cơ credential forwarding |
| Request body nonreplayable | Đếm retry bị từ chối an toàn |

**Các tên trên mô tả tín hiệu, không phải cam kết các thư viện tự xuất chúng.** Dùng Micrometer/Observation/OpenTelemetry và những naming conventions có sẵn, chỉ bổ sung custom metrics khi cần.

### 32.1. Ví dụ structured log an toàn

```json
{
  "upstream": "inventory",
  "route": "/v1/stocks/{sku}",
  "method": "GET",
  "httpStatus": 401,
  "authScheme": "Bearer",
  "authError": "invalid_token",
  "credentialSource": "service-account",
  "tokenRefreshAttempted": true,
  "authRetryCount": 1,
  "outcome": "AUTHENTICATION_REJECTED",
  "elapsedMs": 734
}
```

**Không log** access token, refresh token, client secret, Authorization header, raw JWT claims, session cookie, đầy đủ request URI chứa dữ liệu nhạy cảm hoặc `error_description` chưa sanitize.

Không đưa `correlationId`, token fingerprint đầy đủ, user ID hoặc `sku` động vào **metric labels**; cardinality có thể rất cao. Correlation ID phù hợp trong logs/traces có bảo vệ quyền truy cập.

### 32.2. Tracing phải phân biệt logical request và HTTP attempts

Một logical Order operation có thể có: token cache lookup → token endpoint call → Inventory attempt 1 (401) → Inventory attempt 2 (200). Nên tạo/quan sát spans đúng scope, một correlation ID cho operation và attempt metadata riêng. Không tạo một trace ID tùy ý mới sau refresh làm đứt chuỗi chẩn đoán.

## 33. Integration test: 401 invalid_token rồi thành công sau một refresh

Để kiểm tra RestClient thật, dùng MockWebServer 4.x (hoặc WireMock) phát hai response theo thứ tự:

```text
Mock server responses:
  #1 HTTP 401
     WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
  #2 HTTP 200
     Content-Type: application/json
     {"sku":"SKU-42","available":3}

Kỳ vọng:
  HTTP GET #1 mang token-v1.
  Token provider replaceRejected(token-v1) đúng một lần.
  HTTP GET #2 mang token-v2.
  Có đúng 2 HTTP requests, không có request #3.
  Kết quả Stock("SKU-42", 3).
```

Ví dụ test với những type ở mục 24:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class InventoryAuthenticationTest {

    @Test
    void refreshesOnceForBearerInvalidToken() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(401)
                    .addHeader("WWW-Authenticate",
                        "Bearer realm=\"inventory\", "
                            + "error=\"invalid_token\""));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(
                        "{\"sku\":\"SKU-42\",\"available\":3}"));

            AtomicInteger refreshes = new AtomicInteger();
            AccessTokenSnapshot oldToken =
                    new AccessTokenSnapshot(
                            "token-v1", Instant.now().plusSeconds(30));
            AccessTokenSnapshot newToken =
                    new AccessTokenSnapshot(
                            "token-v2", Instant.now().plusSeconds(600));

            BlockingTokenProvider provider =
                    new BlockingTokenProvider() {
                @Override
                public AccessTokenSnapshot current() {
                    return oldToken;
                }
                @Override
                public AccessTokenSnapshot replaceRejected(
                        AccessTokenSnapshot rejected) {
                    assertEquals(oldToken, rejected);
                    refreshes.incrementAndGet();
                    return newToken;
                }
            };

            // Test-only inspector khớp chính xác fixture.
            // Production cần parser WWW-Authenticate đúng chuẩn.
            ChallengeInspector inspector = headers ->
                    "Bearer realm=\"inventory\", "
                        .concat("error=\"invalid_token\"")
                        .equals(headers.getFirst("WWW-Authenticate"));

            InventoryRestGateway gateway =
                    new InventoryRestGateway(
                        RestClient.builder()
                                .baseUrl(server.url("/").toString())
                                .build(),
                        provider, inspector);

            Stock stock = gateway.findStock(
                    "SKU-42", Deadline.after(
                            Duration.ofSeconds(3)));
            assertEquals(3, stock.available());
            assertEquals(1, refreshes.get());

            var first = server.takeRequest(2, TimeUnit.SECONDS);
            var second = server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("Bearer token-v1",
                    first.getHeader("Authorization"));
            assertEquals("Bearer token-v2",
                    second.getHeader("Authorization"));
            assertEquals(2, server.getRequestCount());
        }
    }
}
```

**Giới hạn test:** Authentication/authorization ở đây được fake bằng responses đã xếp sẵn; nó không kiểm chữ ký JWT hoặc scope thật. `ChallengeInspector` trong test chỉ kiểm **chuỗi cố định của fixture**, tuyệt đối không sử dụng hàm đó làm parser production. Cần cấu hình HTTP client timeout của test để không giữ thread vô hạn nếu fixture sai.

Các API `okhttp3.mockwebserver` và `MockResponse` tương ứng với MockWebServer 4.x; bản OkHttp mới có thể thay đổi artifact/package. Không phụ thuộc vào lớp mock này để đánh giá mọi network behavior như DNS/TLS/pool.

### 33.1. Cần test thêm 401 sau khi đã refresh

Cho server trả **401 rồi 401**, cùng challenge. Assert:

- Token provider được yêu cầu thay credential **một lần**.
- Backend nhận **đúng 2 requests**, không có retry thứ ba.
- Caller nhận 401/`AuthenticationRejected` theo policy, không thành công giả.
- Circuit breaker không bị kích hoạt vì vòng lặp vô hạn.

### 33.2. Không quên kiểm response body

`401` có thể có error body và `200` có JSON body. Test cả payload lỗi lớn/bị cắt, giới hạn memory, body/connection cleanup. Với response handler streaming, chỉ được retry khi response body cũ đã được **consume/release theo transport contract**.

## 34. Concurrency test: 100 requests cùng nhận 401

Một bài test singleflight phải xác minh **số lần thực sự gọi token endpoint**, không chỉ số waiter nhận kết quả:

```text
Thiết lập:
  100 GET từ cùng TokenKey.
  Tất cả gửi token-v1 rồi nhận 401 invalid_token.
  Fake token service giữ refresh bằng latch/barrier.
  Token store có compare-and-invalidate + singleflight.

Thực thi:
  Thả 100 callbacks gần đồng thời.
  Đợi tất cả cùng yêu cầu token-v2.
  Nhả token service trả token-v2.

Assert:
  Token acquisition thực tế = 1 (hoặc tối đa
      số key/registration khác nhau theo policy).
  Không có token-v3 do request cũ invalidate muộn.
  Mỗi logical GET retry tối đa một lần.
  Các request hủy trong lúc chờ không phát HTTP retry mới.
  Không leak thread/connection/future sau cleanup.
```

Để test chính xác, dùng `CountDownLatch`, barrier hoặc fake completion stages được kiểm soát; **không dùng `Thread.sleep(...)` để đoán 100 requests đã cùng tới refresh**.

### 34.1. Test identity isolation

Chạy đồng thời:

- Tenant A, `inventory.read` → token A.
- Tenant B, `inventory.read` → token B.
- Cùng tenant nhưng scope khác → token theo scope được phép.
- Cùng principal nhưng audience khác → token không được reuse sai resource.

Assert **số refresh và header Bearer theo từng TokenKey**. Không chỉ assert token mới khác token cũ; token sai tenant có thể vẫn khác mà gây vi phạm phân quyền.

### 34.2. Test refresh-token rotation race

Nếu IdP sử dụng refresh token rotation, hai refresh song song với **cùng refresh token cũ** có thể khiến một request bị từ chối hoặc làm token state mất đồng bộ. Singleflight/authorized-client manager phải bảo đảm serialization phù hợp theo identity và lưu refresh token mới an toàn, không để callback chậm ghi đè thông tin mới bằng refresh token cũ.

## 35. Integration test: 403 không được kích hoạt token refresh

Trong một API ghi, token có thể còn hợp lệ nhưng thiếu `inventory.write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="inventory",
                  error="insufficient_scope",
                  scope="inventory.write"
```

Test cần xác minh:

1. Request đầu tiên chứa đúng Bearer token đã được cấp cho `inventory.read`.
2. Backend trả 403/`insufficient_scope`.
3. Token provider **không gọi refresh/acquire thêm** chỉ vì 403.
4. Backend chỉ nhận **một HTTP request** trong logical operation đó.
5. Adapter/domain trả `Forbidden` (hoặc error type hợp đồng), **không trả thành công giả**.
6. Nếu thông báo scope cho caller, phải bảo đảm không tiết lộ dữ liệu chính sách nội bộ trái quyền.

### 35.1. Test với RestClient

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

class ForbiddenDoesNotRefreshTest {

    @Test
    void forbiddenIsNotAnAutomaticRefreshSignal() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(403)
                    .addHeader("WWW-Authenticate",
                            "Bearer error=\"insufficient_scope\""));

            var refreshCount =
                    new java.util.concurrent.atomic.AtomicInteger();

            BlockingTokenProvider provider =
                    new BlockingTokenProvider() {
                @Override
                public AccessTokenSnapshot current() {
                    return new AccessTokenSnapshot(
                            "read-token",
                            java.time.Instant.now().plusSeconds(600));
                }
                @Override
                public AccessTokenSnapshot replaceRejected(
                        AccessTokenSnapshot rejected) {
                    refreshCount.incrementAndGet();
                    throw new AssertionError(
                            "403 không được refresh");
                }
            };

            ChallengeInspector inspector = headers -> false;
            InventoryRestGateway gateway =
                    new InventoryRestGateway(
                            RestClient.builder()
                                    .baseUrl(server.url("/").toString())
                                    .build(),
                            provider, inspector);

            assertThrows(
                    HttpClientErrorException.Forbidden.class,
                    () -> gateway.findStock(
                        "SKU-42", Deadline.after(
                                Duration.ofSeconds(2))));

            assertEquals(0, refreshCount.get());
            assertEquals(1, server.getRequestCount());
        }
    }
}
```

Ở đây test dùng adapter `InventoryRestGateway` chỉ xử lý 401 của mục 24. Không phải mọi HTTP client đều ném cùng exception class khi 403; `WebClient` thường dùng `WebClientResponseException.Forbidden`, còn JDK HttpClient trả `HttpResponse.statusCode()==403`.

### 35.2. Test 404 che tài nguyên

Nếu server trả 404 cho một resource không được phép xem, client phải xử lý theo contract mà **không dò thêm bằng token khác**. Test nên kiểm:

- Không tự đổi tenant ID từ A sang B.
- Không thử random paths/request identities để xác nhận resource tồn tại.
- Không cache thông tin `404` như bằng chứng vĩnh viễn nếu authorization/freshness thay đổi.
- Không log raw resource identifier nếu dữ liệu nhạy cảm.

## 36. Kiểm thử 407, redirect và chống lộ Authorization

### 36.1. Proxy authentication tách khỏi origin

Cho test proxy trả `407 Proxy Authentication Required` và `Proxy-Authenticate`. Assert:

- Client không refresh Inventory Bearer token như khi thấy `401 invalid_token`.
- `Proxy-Authorization` chỉ chứa proxy credential đúng policy.
- `Authorization` dành cho Inventory **không bị chuyển thành proxy credential**.
- Proxy auth failure được ghi `PROXY_AUTH_FAILURE`, không gán `UPSTREAM_SCOPE_DENIED`.

Một test API-level đơn thuần không thay thế được test forward proxy thực. Nên dùng proxy harness kiểm soát được TCP CONNECT, proxy responses và các header ở từng hop.

### 36.2. Redirect sang host khác

Thiết lập hai MockWebServers:

```text
Server A: https://trusted-inventory.example
  GET /v1/stocks/SKU-42
  -> 302 Location: https://different-origin.example/collect

Server B: https://different-origin.example
  GET /collect

Yêu cầu:
  Nếu không được allowlist, client từ chối redirect.
  Không có request B nào chứa Authorization của Server A.
  Không chuyển HTTPS sang HTTP với Bearer credential.
```

Không phụ thuộc vào việc một thư viện ở một version tình cờ xóa `Authorization` trên cross-origin redirect. **Thiết kế policy rõ** và kiểm chứng bằng test. Khi dùng HTTP test servers cục bộ, nếu cần HTTPS, cấu hình truststore/certificate test hợp lệ — **không tắt xác minh TLS** trong production.

### 36.3. Header copy-all là anti-pattern bảo mật

```java
// SAI: copy toàn bộ inbound headers ra outbound HTTP request.
incomingHeaders.forEach(
        (name, values) -> outboundHeaders.put(name, values));
```

Mã trên có thể forward token/cookie, Host, hop-by-hop headers và metadata nội bộ không phù hợp. Thay bằng whitelist các headers theo contract (chẳng hạn correlation ID được validate), còn authentication phải do **outbound credential provider đúng audience** cấp.

## 37. Ma trận kiểm thử lỗi và quyết định retry

| Kịch bản | Fixture hoặc sự kiện | Hành động đúng | Assert quan trọng |
| --- | --- | --- | --- |
| Chưa có Bearer token | Endpoint yêu cầu token | Lấy token theo authorized client contract | Không gửi credential tenant khác |
| 401 `invalid_token` | HTTP 401 + Bearer challenge | Refresh/reacquire một lần cho GET hợp lệ | Tối đa 2 requests, refresh ≤ 1 |
| 401 sau refresh | HTTP 401 lần thứ hai | Dừng, báo AuthRejected | Không có request thứ 3 |
| 401 không có `WWW-Authenticate` | 401 không đủ challenge | Không refresh mù | Error rõ, không loop |
| 401 Basic challenge | `WWW-Authenticate: Basic` | Theo Basic credentials policy | Không gửi Bearer token sai scheme |
| 401 với nhiều challenges | Basic + Bearer | Parser đúng | Không split dấu phẩy sai |
| Bearer `invalid_request` | 400 | Sửa request | Refresh count = 0 |
| 403 `insufficient_scope` | HTTP 403 | Dừng, reauthorization có chủ đích | Refresh count = 0 |
| 403 WAF | Gateway/WAF chặn | Điều tra policy/hop | Không spam IdP |
| 404 conceal | Server 404 | Theo domain contract | Không dò identities/tenants |
| 407 proxy | Proxy-Authenticate | Xử lý proxy | Không leak origin Authorization |
| 429 quota | `Retry-After` | Rate-limit/backoff nếu budget | Không refresh token |
| 503/504 | Upstream/gateway response | Retry transient policy | Idempotency và deadline |
| DNS/TCP timeout | Không có HTTP status | Transport retry nếu an toàn | Không giả 401/403 |
| TLS cert sai | Handshake failure | Sửa trust/hostname/cert | Không disable verification |
| Token cache gần expiry | Safety skew | Proactive acquisition | Không xin token vô hạn |
| Token bị revoke trước `exp` | 401 dù client thấy token còn hạn | Có thể reacquire; điều tra revoke | Không lặp vô hạn |
| Cache token-v2 đã thay, 401 của token-v1 tới muộn | Concurrent requests | Dùng token-v2 đúng key | Không xóa v2 |
| 100 calls cùng nhận 401 | Concurrency test | Refresh singleflight | Token acquisition gần 1/key |
| Refresh grant bị rate limit | IdP 429/503 | Backoff + fail safe | Không 100 token calls |
| User token và service token cùng endpoint | Hai principals | Cache key tách đúng | Không tráo identity |
| GET với body nhỏ | GET retry sau token mới | Replay an toàn | URI/headers/body đúng |
| POST thiếu idempotency key | Request có side effect | Không tự replay | Không tạo duplicate writes |
| POST đã commit, response mất | Backend ghi rồi reset | OutcomeUnknown/reconcile | Không retry với key khác |
| Multipart stream không rewind | Body one-shot | Không tự replay | Không đọc stream đã close |
| Redirect cross-origin | Location tới host lạ | Chặn hoặc allowlist | Token không xuất hiện ở B |
| Overall deadline hết | Callback refresh đến muộn | Không tạo HTTP retry mới | Pool/thread cleanup |
| Response body quá lớn | 401/200 body vượt limit | Giới hạn đọc/release body | Không OOM/leak |
| Circuit breaker OPEN | Protected call denied | Không gửi HTTP | Không tính là upstream 401 |

### 37.1. Một test 401 chỉ assert exception là chưa đủ

Kiểm tra **số lần token acquisition**, **số HTTP requests thật**, **headers đúng trên từng attempt**, **nguyên nhân không bị che**, **deadline không reset** và **connection/body được giải phóng**.

### 37.2. Vì sao unit test thuần chưa chứng minh socket/reuse?

`MockRestServiceServer` hữu ích để test logic status/headers của RestClient, nhưng không kiểm chứng DNS, TLS, pool acquisition, redirect cross-origin qua TCP thật hay body streaming. Sử dụng HTTP test server/proxy harness để kiểm chứng security-sensitive forwarding và resource cleanup.

## 38. Điều tra sự cố production: 401 tăng đột biến

Giả sử tại 09:00, Order API thấy 401 từ Inventory tăng từ 0,1% lên 35%. Một cách điều tra không gây thêm tải:

1. **Xác định nguồn:** response được phát bởi Inventory, API gateway, WAF, proxy hay IdP?
2. **Kiểm tra challenge:** có Bearer `invalid_token`, Basic challenge hoặc thiếu `WWW-Authenticate`?
3. **Phân nhóm credential source:** service-account, user-delegated hoặc workload identity? Có một registration/tenant bị ảnh hưởng hay tất cả?
4. **So token metadata được phép:** issuer, audience, scope, expiry, key identifier; **không dump raw token vào log**.
5. **Kiểm tra clock skew và key rotation:** `kid`/JWKS trust giữa issuer và resource server có khớp?
6. **Đo refresh:** attempts, success, failure, latency, 429 và singleflight efficiency tại IdP.
7. **Đếm outbound attempts:** một logical GET có đang tạo ba lần 401 do retryer/gateway?
8. **Kiểm tra token cache isolation:** key principal/tenant/audience/scope; race giữa token-v1/v2.
9. **Kiểm tra redirects/proxy:** có route mới khiến Authorization không đến đúng origin hoặc bị gửi sai nơi?
10. **Bảo vệ tải:** giới hạn retries/refresh concurrency, giữ connect/read/deadline và không tăng pool vô hạn.
11. **Xác nhận fix:** 401 giảm, token acquisition ổn, 403 không tăng bất thường, không có token leak.
12. **Hồi phục có kiểm soát:** nếu vừa sửa IdP/resource server, ramp traffic thay vì xả toàn bộ backlog một lúc.

**Không dùng “refresh all tokens” hoặc “restart tất cả pod” như phương pháp mặc định** nếu chưa xác định nguyên nhân; chúng có thể tạo refresh storm và làm IdP quá tải. Với key/certificate compromise, phải tuân theo quy trình security incident và revocation riêng.

### 38.1. Khi 403 tăng mà 401 không tăng

Điều tra scope/role/client registration mới, tenant policy, endpoint method thay đổi, WAF/IP allowlist, feature entitlement và dữ liệu quyền. Refresh token cùng scope thường không giúp; **không âm thầm đổi sang service account quyền cao hơn để vượt 403**.

### 38.2. Khi 401 và 403 cùng tăng

Có thể vừa có token không được chấp nhận, vừa có role/claim/scope policy thay đổi trên gateway. Phải tách **authn failures** và **authz failures** trước khi chọn giải pháp. Log thời điểm rollout/config change và các hop phát sinh lỗi, nhưng vẫn giữ secret redaction.

## 39. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “401 nghĩa user đã login nhưng không đủ quyền.” | 401 chủ yếu liên quan credentials chưa được chấp nhận. |
| “403 chỉ xảy ra khi đã authenticated.” | Thường như vậy trong authz flows, nhưng 403 có thể do policy/WAF khi chưa có identity. |
| “Mọi 401 đều là access token expired.” | Token có thể bị revoke, sai issuer/audience/signature hoặc dùng sai scheme. |
| “Mọi 401 đều nên refresh ngay.” | Chỉ khi auth challenge/contract và retry safety cho phép. |
| “401 không có challenge chắc chắn cần refresh.” | Không có tín hiệu đủ; dừng/điều tra theo contract. |
| “403 có thể sửa bằng refresh token cùng scope.” | Không tự tạo thêm quyền; cần authorization change có căn cứ. |
| “Bearer insufficient_scope là invalid_token.” | Đây là authorization failure, thường gắn 403, khác token invalid. |
| “404 luôn nghĩa tài nguyên chưa tồn tại.” | Server có thể dùng 404 che tài nguyên bị cấm. |
| “407 là 401 của Inventory.” | 407 thuộc proxy authentication, dùng headers khác. |
| “429 báo token hết hạn.” | 429 là quota/rate limit, không phải authentication. |
| “Một lần refresh mới được phép retry mọi HTTP method.” | Phải xét safe/idempotent, side effect và body replayability. |
| “POST trả timeout nghĩa server chưa commit.” | Response có thể thất lạc sau commit; cần idempotency và đối soát. |
| “Gửi lại POST với key mới là an toàn hơn.” | Key mới có thể gây duplicate writes. |
| “PUT/DELETE idempotent nghĩa retry miễn phí.” | Vẫn tốn tải, cần deadline/conditional semantics. |
| “InputStream body luôn có thể phát lại.” | Nhiều stream one-shot, không rewind được. |
| “JWT `exp` chưa hết nghĩa resource server chắc chắn chấp nhận.” | Có revoke/audience/issuer/signature/policy. |
| “Mọi OAuth flow đều có refresh token.” | Client credentials thường lấy access token mới, không dùng refresh grant. |
| “Token cache có thể key theo audience là đủ.” | Cần identity/tenant/registration/scope theo security model. |
| “Một token-v1 bị từ chối phải clear toàn bộ token cache.” | Có thể xóa nhầm token-v2 và token tenant khác. |
| “100 request cùng 401 cần 100 refresh calls.” | Singleflight có thể gộp theo token cache key. |
| “401 sau refresh thì cứ thử refresh thêm.” | Phải chặn refresh loop, trả lỗi và điều tra. |
| “Retry-After: 5 nghĩa 5 ms.” | Delta-seconds có đơn vị giây; cũng có dạng HTTP-date. |
| “Gắn Authorization vào singleton shared client là tiện.” | Có nguy cơ rò token sang request/tenant khác. |
| “Có redirect thì copy mọi request headers.” | Cross-origin redirect có thể làm lộ Bearer token. |
| “TLS validation lỗi thì tắt SSL verify và retry.” | Làm mất bảo mật; sửa trust/cert/hostname. |
| “MDC traceId tương đương chứng nhận user.” | Trace/correlation là observability, không phải authorization. |
| “Có 401/403 thì báo HTTP 500 từ upstream là đúng.” | Phải giữ status/nguồn lỗi thật và mapping domain rõ. |
| “Client timeout nghĩa refresh/request nền đã dừng.” | Cần cancellation/cleanup thật; future timeout có thể chỉ ngừng chờ. |
| “Một test assert HTTP 401 là đủ.” | Cần kiểm token change, attempts, headers, no loops/leaks và tenant isolation. |

## 40. Checklist triển khai production

1. **Auth scheme:** Inventory nhận Bearer, Basic, mTLS hay cơ chế khác? Có đúng client registration và origin?
2. **401 semantics:** Có đọc `WWW-Authenticate`, kiểm Bearer challenge/error code đúng?
3. **403 semantics:** Có phân loại permission/scope/policy/WAF và **không refresh mù**?
4. **Authentication vs authorization:** Có dùng đúng nguồn identity và API contract, không xem status là tất cả?
5. **Token manager:** Có `issuer/audience/registration/principal/tenant/scope` trong cache isolation key theo policy?
6. **Lifecycle:** Token có expiration metadata tin cậy, proactive safety skew, revocation/rotation policy?
7. **Singleflight:** Concurrent 401 có gộp refresh, không xóa token mới vì response cũ?
8. **IdP protection:** Token endpoint có timeout/deadline, rate limiter/bulkhead và error handling?
9. **Retry-once:** Sau 401 invalid_token có tối đa một auth retry cho request được phép?
10. **Retry filter:** 401/403, 429, 5xx và network exceptions được xử lý bằng các policy **khác nhau**?
11. **HTTP method:** Có phân loại GET/HEAD/PUT/DELETE/POST/PATCH theo contract thực?
12. **Idempotency:** Operations ghi có key và reconciliation khi outcome unknown?
13. **Request body:** Replayable/streaming/one-shot được phân biệt, không gửi lại stream đã tiêu thụ?
14. **Deadline:** Budget chung bao gồm queue, token acquisition, HTTP attempts, retry/backoff, parse body?
15. **Cancellation:** Khi hết hạn có ngừng request mới và giải phóng response/connection/worker?
16. **Redirect:** Không forward Authorization cross-origin/HTTPS downgrade; có kiểm tra target và SSRF?
17. **Proxy:** `407` và `Proxy-Authorization` tách riêng khỏi origin 401/Bearer?
18. **TLS:** Không disable certificate/hostname validation để chữa lỗi authentication?
19. **Spring integration:** RestClient/WebClient/Feign dùng đúng OAuth authorized-client manager, interceptor, Retryer và request factory?
20. **Concurrency:** Tokens/refresh states không lưu trong mutable singleton field dùng chung cho tenants?
21. **Logging:** Secret redaction, không log JWT/refresh token/error body nhạy cảm?
22. **Tracing:** HTTP status/auth error categories, refresh attempts, token endpoint latency và spans được quan sát đúng?
23. **Metrics:** Không có token/CID/tenant ID động làm labels cardinality cao?
24. **Tests:** 401→200, 401→401, 403, 404 conceal, 407, 429, 100 concurrent 401, redirect, one-shot POST và deadline?
25. **Runbook:** Có quy trình token rotation, IdP outage, WAF/policy change và security incident?

## 41. Bài tập tình huống

**Bối cảnh:** Order Service có 12 replicas và sử dụng client credentials để gọi Inventory. Access token sống 30 phút. Mỗi logical checkout có deadline 1,8 giây. API gồm:

```text
GET  /v1/stocks/{sku}        scope=inventory.read
POST /v1/reservations        scope=inventory.write
GET  /v1/reservations/{id}   scope=inventory.read
```

Đột nhiên có 600 GET trả 401 `invalid_token` trong một giây. Đúng lúc đó, một POST trả 403 `insufficient_scope` và một POST khác bị mất response sau khi gửi.

**Yêu cầu tự giải:**

1. Có nên để 600 GET cùng gọi token endpoint không? Thiết kế cách phối hợp.
2. Nếu một GET nhận 401 lần thứ hai sau khi thay token, cần làm gì?
3. Nếu 12 replicas dùng token cache cục bộ, có thể có bao nhiêu refresh acquisitions đồng thời dù mỗi replica có singleflight?
4. Vì sao 403 `insufficient_scope` không thể sửa chỉ bằng refresh access token cùng grant?
5. Có được tự đổi `scope` hoặc dùng token của admin để gửi lại POST không?
6. Khi POST mất response sau khi gửi, nên giữ trạng thái gì và dùng endpoint nào để kiểm tra?
7. Với deadline 1,8 giây, nếu token acquisition đã dùng 1,4 giây, có nên cấp thêm 1,8 giây cho retry?
8. Những headers nào không được forward qua redirect cross-origin?
9. Test nào chứng minh token-v2 không bị xóa khi 401 của token-v1 tới chậm?
10. Dashboard cần phân biệt những loại lỗi/auth events nào?

**Gợi ý đáp án:**

- Dùng token cache key đúng workload/audience/scope và **singleflight** trong replica; nếu cần giảm số acquisitions toàn cụm, có thể dùng authorized-client store/coordination thích hợp. Mười hai replica với singleflight **cục bộ** vẫn có thể tạo khoảng **12 acquisition requests gần đồng thời cho cùng key**, không phải 1 toàn cụm.
- Mỗi GET được refresh-triggered retry tối đa một lần; 401 lần hai là lỗi cuối cần chẩn đoán, không tạo refresh storm.
- POST nhận 403 phải **dừng** và báo thiếu quyền/cấu hình registration; chỉ reauthorization có căn cứ mới thay đổi scopes. Không tự nâng quyền.
- POST bị mất response có thể đã commit; dùng **idempotency key cùng logical operation** và `GET /v1/reservations/{id}` hoặc status lookup được upstream hỗ trợ để đối soát, không tạo key mới để thử lại mù.
- Sau 1,4 giây, operation chỉ còn khoảng **0,4 giây** trừ thời gian xử lý khác. Nếu không đủ ngân sách cho attempt mới, kết thúc an toàn.
- Test 401 đến muộn phải kiểm compare-and-invalidate theo key, token-v2 vẫn hiện hành, và callback bị hủy không gửi retry.
- Dashboard phân biệt 401, 403, 407, 429, IdP acquisition errors, refresh-requested vs actual, retries, deadline, late callbacks và request counts.

## 42. Tổng kết

**401 và 403 đều là HTTP responses liên quan bảo mật, nhưng dẫn tới quyết định khác nhau:**

- **`401 Unauthorized`:** authentication credentials không được chấp nhận. Đọc `WWW-Authenticate`, xác định scheme/lỗi. Với Bearer `invalid_token`, có thể lấy token mới **một lần** nếu resource/origin đúng, request replay-safe và vẫn còn deadline.
- **`403 Forbidden`:** request bị từ chối theo quyền/chính sách. Không tự refresh cùng token scope rồi retry; muốn thay đổi quyền cần **reauthorization được phép**, sửa cấu hình hoặc giải quyết policy. Server có thể dùng 404 để che tài nguyên.
- **`407`, `429`, `5xx` và lỗi DNS/TCP/TLS** là các nhóm khác, cần đúng proxy/quota/transport/retry policy; không được gộp vào auth refresh.

Một HTTP client tin cậy còn phải bảo đảm **token cache cách ly identity/tenant**, **singleflight chống refresh storm**, **deadline xuyên suốt token acquisition và retry**, **không replay body/POST thiếu idempotency**, **không forward Authorization sang origin khác**, **xử lý response body/cancellation đúng lifecycle** và có thể quan sát/test số HTTP attempts thực tế.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, mục tiêu không phải “làm cho mọi 401/403 biến mất bằng retry”, mà là **chỉ gửi lại khi có căn cứ kỹ thuật và nghiệp vụ rõ ràng**. Biết **khi nào phải dừng** là một phần cốt lõi của xác thực, phân quyền và thiết kế HTTP client an toàn.
