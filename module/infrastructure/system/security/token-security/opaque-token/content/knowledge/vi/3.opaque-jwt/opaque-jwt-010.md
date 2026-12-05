# Chiến lược chuyển đổi giữa opaque access token và JWT

## 1. Chuyển đổi để giải quyết vấn đề gì?

Trong OAuth 2.0, **Authorization Server (AS)** cấp **access token** cho **Client**; **Resource Server (RS)** kiểm tra token và bảo vệ API. Hai cách biểu diễn access token thường gặp là:

- **Opaque access token:** chuỗi mà RS không tự giải mã thành các thông tin quyền hạn. RS thường gọi **token introspection** tới AS để biết token có hiệu lực hay không và nhận metadata như `scope`, `aud`, `sub`, `client_id` và `exp`.
- **JWT access token:** token có cấu trúc claims; khi được ký đúng chuẩn và RS tin cậy issuer/khóa ký, RS có thể kiểm tra chữ ký, thời hạn, audience và các claims **cục bộ**. JWT vẫn có thể cần kiểm tra trạng thái bổ sung nếu yêu cầu thu hồi tức thời hoặc chính sách cập nhật nhanh.

**Chiến lược chuyển đổi** là kế hoạch thay đổi cách phát hành, phân phối và xác minh access token từ một hình thức sang hình thức kia, trong khi bảo toàn các ràng buộc ủy quyền và tính sẵn sàng của API. Đây không phải thao tác đổi tên trường cấu hình hay tự “giải mã” một opaque token thành JWT.

Ví dụ: hệ thống quản lý công việc đang phát hành opaque token và mỗi API call phải introspect token tại `https://auth.example.com`. Lưu lượng tăng khiến introspection chịu tải lớn. Nhóm kiến trúc cân nhắc chuyển một số API sang JWT access token để RS xác minh cục bộ. Ngược lại, một hệ thống đang dùng JWT có thể muốn chuyển những API nhạy cảm sang opaque token để kiểm soát thu hồi tập trung hơn.

Mục tiêu của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** là hiểu các lựa chọn này trong bối cảnh OAuth 2.0 và thiết kế an toàn theo **scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi**.

> **Nguyên tắc nền tảng:** Đổi định dạng token không đồng nghĩa đổi quyền được cấp. Một request chỉ được chấp nhận sau khi RS xác minh được token theo cơ chế đáng tin cậy **và** xác định request thỏa chính sách của API.

## 2. Trước khi đổi, cần xác định hệ thống đang hoạt động thế nào

Không thể chọn phương án chỉ vì “JWT nhanh hơn” hoặc “opaque dễ thu hồi hơn”. Cần kiểm kê hợp đồng giữa AS, Client, RS và hạ tầng vận hành.

| Câu hỏi cần trả lời | Vì sao quyết định kiến trúc phụ thuộc vào nó? |
|---|---|
| AS hiện phát token ở dạng nào? Có cấu hình theo client, resource hay grant không? | Quyết định có thể chạy **hai dạng token song song** hay phải chuyển toàn bộ cùng lúc. |
| RS đang xác minh qua introspection, thư viện JWT hay API Gateway? | Xác định nơi phải thay đổi và ranh giới tin cậy. |
| Access token có thể dùng ở những API nào? | Cần danh sách audience/resource cụ thể để chống **token dùng nhầm API**. |
| Scope, role, permission và quyền theo đối tượng được kiểm tra ở đâu? | Tránh mất kiểm tra quyền khi đổi từ introspection sang xác minh cục bộ. |
| Token sống bao lâu? Có refresh token không? | Quyết định thời gian chạy song song và thời gian cần giữ khóa ký cũ. |
| Thu hồi khẩn cấp phải có hiệu lực trong bao lâu? | Chi phối TTL của JWT, cache introspection và nhu cầu denylist/introspection bổ sung. |
| API chịu được độ trễ, lỗi AS và downtime mức nào? | Quyết định lợi ích thực tế của JWT và cấu hình cache/circuit breaker cho opaque. |
| Client thuộc loại public hay confidential? Có dùng PKCE, mTLS, DPoP không? | Không làm suy giảm cách bảo vệ token trong quá trình chuyển đổi. |
| Có nhiều issuer, tenant, môi trường hoặc legacy client không? | Cần tách trust configuration để ngăn chấp nhận nhầm token từ hệ thống khác. |
| Có dữ liệu nhạy cảm trong claims không? | Payload của JWT được ký thường **đọc được bằng Base64URL**, không mặc nhiên được mã hóa. |

**Bộ số liệu nền** nên đo trước khi thay đổi: p95/p99 của API và introspection, số yêu cầu introspection/giây, tỷ lệ timeout/5xx của AS, cache hit ratio, tỷ lệ 401/403, độ trễ phát hiện thu hồi, kích thước token và tỷ lệ xác thực thành công theo từng Client/RS.

Số liệu cần tổng hợp theo mã lỗi và định danh đã giảm độ nhạy; **không ghi access token, refresh token, client secret hoặc toàn bộ JWT** vào log.

## 3. Chọn hướng chuyển đổi và mô hình xác minh

| Tiêu chí | Opaque + introspection | JWT + kiểm tra cục bộ |
|---|---|---|
| Đánh giá hiệu lực | RS hỏi AS, nhận `active` và metadata; có thể cache có giới hạn. | RS kiểm chữ ký và claims; nếu không hỏi AS, trạng thái thu hồi tập trung không cập nhật ngay. |
| Độ trễ mỗi yêu cầu | Có chi phí mạng nếu cache miss. | Thường tránh round-trip introspection. |
| Phụ thuộc vào AS khi gọi API | Cao hơn nếu phải introspect online; giảm khi cache. | Có thể xác minh khi AS tạm lỗi nếu RS có khóa và cấu hình tin cậy còn hợp lệ. |
| Thu hồi trước khi hết hạn | AS trả `active=false` khi introspection mới; cache RS có thể gây trễ. | Cần TTL ngắn hoặc trạng thái bổ sung như denylist/introspection nếu muốn thu hồi sớm. |
| Thông tin trong token | Có thể giữ metadata ở AS. | Claim thường đọc được bởi bên cầm token nếu chỉ ký. |
| Độ phức tạp chính | Xác thực RS với AS, timeout, caching, retry, circuit breaker, lỗi hạ tầng. | Quản lý chữ ký/khóa, issuer, audience, algorithm, clock skew, loại token, key rotation. |
| Kích thước token | Reference token thường gọn, nhưng không được giả định mọi opaque token đều ngắn. | Thường lớn hơn do claims và chữ ký; kích thước thực tế phụ thuộc profile. |

Không có phương án tối ưu cho mọi hệ thống. Có thể dùng **JWT cho API đọc nhiều, độ trễ thấp** và **opaque cho API nhạy cảm cần khả năng thu hồi tập trung**, với điều kiện hợp đồng cấp quyền, phân quyền và khả năng vận hành được duy trì rõ ràng.

### Ba lựa chọn kiến trúc đáng cân nhắc

1. **Giữ opaque và tối ưu introspection:** thêm cache TTL ngắn, giảm trùng lặp request, giới hạn timeout và cải thiện năng lực AS. Đây có thể là lựa chọn đủ tốt nếu vấn đề chủ yếu là hiệu năng.
2. **Chuyển sang JWT và xác minh cục bộ:** giảm phụ thuộc runtime vào introspection; cần quản lý khóa và đưa yêu cầu thu hồi vào thiết kế TTL/denylist.
3. **Mô hình kết hợp:** một số audience/API dùng opaque, một số dùng JWT; hoặc giai đoạn chuyển tiếp RS chấp nhận cả hai nhưng **mỗi dạng phải qua đúng bộ xác minh**.

Trong mọi lựa chọn, nếu Client được nhận bearer access token, token bị đánh cắp vẫn có thể bị dùng lại cho đến khi hết hạn/không được chấp nhận. **Opaque không đồng nghĩa được mã hóa, JWT có chữ ký không đồng nghĩa được giữ bí mật.**

## 4. Hợp đồng bảo mật không được thay đổi trong quá trình chuyển đổi

Trước khi đụng vào cấu hình phát hành, lập một **hợp đồng xác minh token** mà cả bộ kiểm tra opaque lẫn JWT phải thỏa.

| Ràng buộc | Với opaque access token | Với JWT access token |
|---|---|---|
| **Nguồn tin cậy (issuer/AS)** | Chỉ gọi introspection endpoint đã cấu hình cho AS tin cậy; xác thực RS với AS. | Chỉ tin issuer đã cấu hình; xác minh chữ ký bằng khóa của issuer đó. |
| **Trạng thái/hợp lệ** | Yêu cầu `active=true` từ phản hồi tin cậy. | Xác minh chữ ký, claims thời gian và profile hợp lệ; trạng thái thu hồi bổ sung nếu chính sách yêu cầu. |
| **Audience** | Kiểm tra `aud` trong metadata theo hợp đồng AS; thiếu trường bắt buộc thì từ chối. | Kiểm tra `aud` chứa định danh chính xác của API. |
| **Scope** | Chuẩn hóa `scope` introspection, kiểm tra scope cần cho hành động. | Chuẩn hóa claim scope được AS bảo đảm; kiểm tra cùng chính sách. |
| **Thời hạn** | Tôn trọng `exp` nếu AS cung cấp và TTL cache. | Kiểm tra `exp`, `nbf` nếu có và giới hạn clock skew. |
| **Token type** | Không nhận refresh token hay ID token thay access token. | Kiểm tra token profile/type, tránh nhầm ID token thành access token. |
| **Chủ thể/quyền nghiệp vụ** | Đọc `sub`, `client_id` theo ngữ cảnh và kiểm tra bản ghi cụ thể. | Cùng chuẩn diễn giải `sub`/`client_id` và chính sách truy cập. |

**Điều kiện bất biến:** Token dành cho `https://billing.example.com` không được dùng ở `https://tasks-api.example.com` chỉ vì cả hai API có scope tên `read`. Mỗi RS phải biết audience đáng tin của chính mình và chỉ chấp nhận issuer/AS đã được phê duyệt.

Nếu AS hiện **không cung cấp audience** qua introspection, phải giải quyết bằng hợp đồng issuer/resource hoặc bổ sung metadata tương ứng trước khi triển khai logic audience mới. Không được âm thầm thay chính sách thành “không có `aud` thì chấp nhận mọi API”.

### Chuẩn hóa quyền giữa hai định dạng

AS có thể biểu diễn scope trong introspection bằng chuỗi `"tasks:read tasks:write"`, nhưng các hệ thống JWT khác nhau có thể dùng `scope`, `scp` hoặc claims riêng. Trước khi migration:

- Chọn một **mô hình quyền chuẩn** cho RS, ví dụ tập hợp scope, issuer, audience, subject/client, expiration và thông tin tenant nếu có.
- Ghi rõ **mỗi trường đến từ đâu** trong introspection/JWT. Chỉ chấp nhận mapping được AS cam kết, không tự đoán tên claim.
- Xác minh cùng một hành động (`GET /tasks`, `POST /tasks`) cho ra cùng quyết định phân quyền ở cả hai định dạng.
- Phân biệt **scope OAuth** với role/permission nghiệp vụ; chỉ scope `tasks:read` vẫn chưa chứng minh được người dùng có quyền đọc mọi task.

## 5. Kiến trúc chuyển tiếp: hai bộ xác minh với một chính sách truy cập

Trong giai đoạn migration, RS có thể cần phục vụ token cũ và mới. Thiết kế an toàn thường tách **bước xác thực token** khỏi **bước kiểm tra quyền**.

```mermaid
flowchart TD
    A[Client gọi API với Bearer token] --> B[Resource Server nhận token]
    B --> C{Định tuyến bộ xác minh theo hợp đồng AS}
    C -->|Opaque đã cấu hình| D[OAuth Introspection qua HTTPS]
    C -->|JWT access token đã cấu hình| E[Xác minh chữ ký và claims]
    C -->|Không xác định| X[Từ chối]
    D --> F{active và metadata hợp lệ?}
    E --> G{Chữ ký, issuer, aud, exp hợp lệ?}
    F -->|Không| X
    G -->|Không| X
    F -->|Có| H[Chuẩn hóa Security Context]
    G -->|Có| H
    H --> I{Scope và quyền nghiệp vụ đủ?}
    I -->|Có| J[Cho truy cập tài nguyên]
    I -->|Không| K[Từ chối thiếu quyền]
```

**Ranh giới tin cậy rất quan trọng:**

- Định tuyến bộ xác minh phải theo **hợp đồng của AS/RS và profile token**, chẳng hạn định dạng có quy ước riêng được AS bảo đảm, issuer và audience được cấu hình, hoặc chính sách theo đường API/client trong giai đoạn chuyển tiếp.
- Một token “có ba đoạn ngăn bằng dấu chấm” **không chứng minh** nó là JWT access token hợp lệ. Trường `iss` đọc được từ JWT **chưa xác minh** là dữ liệu chưa tin cậy; không dùng giá trị đó để tự động tải khóa từ URL bất kỳ.
- Nếu token được định tuyến đến bộ xác minh JWT nhưng chữ ký/claims sai, **từ chối**, không tự động thử introspection như một đường vòng để bỏ qua lỗi xác minh.
- Nếu RS không có cách phân loại token đáng tin và AS hỗ trợ introspect **cả opaque lẫn JWT**, có thể dùng một cơ chế introspection thống nhất trong giai đoạn đầu. Chỉ bật xác minh JWT cục bộ khi có hợp đồng xác định loại token đủ rõ.
- Mỗi nhánh cuối cùng phải cung cấp cùng mô hình quyền; không nhánh nào tự cho phép chỉ vì token đã đi qua bộ parse.

Pseudocode dưới đây minh họa **ý tưởng**; `classifyByTrustedContract` và hai bộ xác minh cần được hiện thực bằng thư viện giao thức thích hợp:

```text
function authorizeRequest(request, apiPolicy, trustedIssuers):
    token = extractSingleBearerToken(request)
    if token is missing:
        return unauthorized(401)

    tokenProfile = classifyByTrustedContract(token, apiPolicy, trustedIssuers)

    if tokenProfile == "opaque":
        result = introspectWithAuthenticatedRS(token, apiPolicy.asConfig)
        if result is unavailable:
            return temporarilyUnavailable(503)  // fail closed
        if result.active != true:
            return unauthorized(401)
        context = normalizeTrustedIntrospection(result)

    else if tokenProfile == "jwt-access-token":
        claims = verifyJwtSignatureTypeAndClaims(
            token, apiPolicy.trustedIssuer, apiPolicy.expectedAudience
        )
        if verification failed:
            return unauthorized(401)           // no permissive fallback
        context = normalizeVerifiedJwtClaims(claims)

    else:
        return unauthorized(401)

    if not matchesIssuerAudienceAndValidity(context, apiPolicy):
        return unauthorized(401)
    if not hasRequiredScope(context, apiPolicy):
        return forbidden(403)
    if not mayAccessRequestedObject(context, request.resource):
        return forbidden(403)

    return proceed()
```

Ở đây `401` áp dụng cho token không hợp lệ/không được chấp nhận, `403` cho trường hợp token hợp lệ nhưng thiếu quyền. Khi AS introspection không khả dụng và không có cache hợp lệ, `503` là cách diễn đạt hợp lý cho lỗi dịch vụ; mã lỗi cụ thể phụ thuộc hợp đồng API. Không chuyển timeout thành `active=false` và cũng không coi timeout là `active=true`.

## 6. Lộ trình A — từ opaque token sang JWT access token

### Bước A1. Xác định lợi ích có thể đo

Ví dụ mục tiêu: giảm lượng introspection online, giảm p95 latency API và giảm phụ thuộc của RS vào độ sẵn sàng của AS. Đặt thêm điều kiện: không tăng tỷ lệ token sai được chấp nhận, không làm lộ claims nhạy cảm và bảo đảm ngưỡng thu hồi theo nghiệp vụ.

Nếu chỉ cần cải thiện vài mili-giây và AS đang ổn định, thử tối ưu cache/connection pooling/timeout introspection trước khi chấp nhận chi phí quản lý JWT.

### Bước A2. Thiết kế profile JWT access token

Nếu dùng **JWT Profile for OAuth 2.0 Access Tokens** (RFC 9068), thống nhất các trường/profile mà AS phát hành và RS kiểm tra:

| Thành phần | Quy định mẫu cần chốt |
|---|---|
| **`iss`** | Issuer chính xác của AS, ví dụ `https://auth.example.com`. |
| **`aud`** | Định danh RS đích, ví dụ `https://tasks-api.example.com`; có thể là mảng tùy profile. |
| **`exp`, `iat`, `nbf`** | Claims thời gian theo Unix epoch giây; kiểm tra hạn sử dụng và clock skew có giới hạn. |
| **`scope`** | Các quyền được cấp thực tế; Client không tự quyết định nội dung. |
| **`sub`, `client_id`** | Định danh chủ thể và client theo grant; không nhầm client credentials với danh tính người dùng. |
| **JWT header** | Chỉ cho phép thuật toán ký đã cấu hình; kiểm tra `typ` phù hợp access-token profile (ví dụ `at+jwt`). |
| **Khóa ký** | AS quản lý private key; RS lấy public keys từ **JWKS URI tin cậy** theo cấu hình/metadata AS. |

**Không** cho phép `alg=none`, không chọn thuật toán tùy ý theo token, không chấp nhận khóa công khai do token chỉ vào một URL không được tin cậy (ví dụ header `jku`, `x5u`). `kid` chỉ dùng để chọn khóa từ **tập khóa tin cậy đã ghim với issuer**, không phải bằng chứng tin cậy độc lập.

Payload JWT được ký thường không giữ bí mật. Chỉ đưa claims thực sự cần thiết, tránh nhúng dữ liệu cá nhân, permission khổng lồ hoặc trạng thái nghiệp vụ thay đổi liên tục. Dùng **TLS** để bảo vệ token khi truyền.

### Bước A3. Chuẩn bị RS trước khi phát JWT cho Client

RS cần sẵn sàng xác minh JWT và tiếp tục nhận opaque token cũ trong cửa sổ chuyển đổi. Cấu hình riêng cho issuer, JWT profile, audience và scope. Mô phỏng cùng một yêu cầu bằng token opaque và token JWT được cấp với quyền tương đương, bảo đảm **kết quả phân quyền giống nhau**.

Một lỗi phổ biến là thêm thư viện giải mã JWT, rồi chỉ lấy `sub` mà bỏ kiểm tra `iss`, `aud`, `exp` hoặc chữ ký. Việc decode một chuỗi chỉ giúp **đọc** dữ liệu, không chứng minh token được AS tin cậy cấp.

### Bước A4. Bật phát JWT cho nhóm nhỏ, có ranh giới rõ

Một cách triển khai là canary theo client hoặc audience, nếu AS hỗ trợ cấu hình đó. Chọn một Client thử nghiệm, phạm vi scope hẹp và một API có thể quan sát tốt. Các Client cũ tiếp tục nhận opaque token. Quan sát 401/403, latency, lỗi key lookup và kết quả kiểm tra permission.

**Token đã cấp trước cutover vẫn phải được xử lý theo chính sách cũ** đến khi hết hạn hoặc bị thu hồi. Việc bật phát JWT không khiến opaque token đã cấp tự đổi định dạng.

### Bước A5. Tăng lưu lượng và kết thúc giai đoạn song song

Mở rộng theo dịch vụ/client, theo dõi lỗi và đợi **thời gian sống tối đa của opaque access token** cùng các cơ chế gia hạn, cache và lịch phát hành đã được tính đến. Chỉ gỡ nhánh opaque khi không còn Client/RS được hỗ trợ cần nó và không còn token opaque hợp lệ thuộc phạm vi gỡ bỏ.

Nếu còn refresh token phát cho client cũ, việc refresh có thể sinh JWT mới hoặc opaque mới theo chính sách AS. Cần thử trường hợp refresh sau cutover: Client **không được dựa vào hình dạng access token** trừ khi hợp đồng API quy định.

## 7. Lộ trình B — từ JWT sang opaque access token

Hướng này thường phù hợp khi cần **tra cứu trạng thái tập trung**, phản ánh thay đổi quyền hoặc thu hồi theo thời gian gần thực, giảm claims lộ trong token hoặc đơn giản hóa xác minh tại nhiều RS.

### Bước B1. Xây hợp đồng introspection giữa RS và AS

RS cần một endpoint AS tin cậy, dùng HTTPS và xác thực thích hợp (ví dụ HTTP Basic với credential riêng, private-key JWT hoặc mTLS tùy AS). AS chỉ cung cấp metadata phù hợp cho RS được ủy quyền. Không công bố token introspection endpoint không được bảo vệ cho khách ngoài hệ thống.

Ví dụ request minh họa (credentials và token là giá trị giả):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_tasks_7D3_example&token_type_hint=access_token
```

Phản hồi có thể là:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Trường `active` là trọng tâm của RFC 7662. Các metadata còn lại tùy khả năng và chính sách AS; trước cutover phải thống nhất tên, kiểu, tính bắt buộc của từng trường. Một phản hồi `{"active": false}` không chứng minh token không từng tồn tại; AS có thể trả như vậy cho token không hoạt động hoặc không được phép tiết lộ thông tin.

### Bước B2. Cài bộ xác minh opaque và định nghĩa lỗi

RS phải phân biệt:

1. AS trả `active=true` cùng metadata đủ để xét quyền.
2. AS trả `active=false`: token không được chấp nhận; thường là lỗi xác thực (`401`).
3. AS trả timeout, 5xx, lỗi TLS hoặc RS thất bại xác thực với AS: đây là **lỗi không xác minh được**; xử lý fail closed và giám sát như sự cố hạ tầng.
4. Token hợp lệ nhưng thiếu scope/permission: từ chối truy cập (`403`).

Không dùng opaque token làm khóa truy vấn đến nguồn không đáng tin. Hạn chế log/sao chép token, giới hạn kích thước đầu vào và thực hiện rate limiting phù hợp để giảm tải introspection do token rác.

### Bước B3. Chọn cache theo yêu cầu thu hồi

Cache có thể làm giảm số lần RS gọi AS nhưng kéo dài thời gian tin vào thông tin cũ. Ví dụ với phản hồi có `exp` hợp lệ:

```text
effective_cache_ttl = min(policy_max_ttl, exp - now)
```

Cần tính TTL tối thiểu không âm, đồng hồ lệch và TTL cho kết quả âm (`active=false`) theo chính sách. Nếu không có `exp`, RS phải có TTL tối đa riêng đủ thận trọng. Không cache vô hạn. Cache cần phân tách đúng issuer/tenant và ngữ cảnh xác minh để tránh lẫn token giữa môi trường.

Ví dụ AS thu hồi token lúc 10:02, RS đã cache `active=true` đến 10:04: RS có thể vẫn chấp nhận token trong hai phút đó. Nếu yêu cầu thu hồi trong tối đa 10 giây, TTL hai phút là **không đạt yêu cầu** dù triển khai opaque.

### Bước B4. Phát opaque dần và chờ JWT cũ hết hiệu lực

AS bật phát opaque cho Client/audience thử nghiệm. RS giữ bộ xác minh JWT cho các access token đang sống, đồng thời kiểm tra opaque qua introspection. Theo dõi hiệu năng AS và tỷ lệ cache hit khi mở rộng.

Chỉ gỡ bộ xác minh JWT sau khi toàn bộ JWT hợp lệ đã hết hạn hoặc bị vô hiệu hóa, Client được hỗ trợ đã chuyển và có bằng chứng vận hành. Nếu JWT trước đây có hạn sống dài hoặc phát cho các Client ít hoạt động, cần tính cửa sổ chuyển tiếp kỹ hơn, không tắt đột ngột.

## 8. Token đang tồn tại được chuyển đổi thế nào?

Một access token **đã phát hành** không tự đổi thành dạng khác. Hai cách chuyển tiếp thường gặp:

- **Cấp mới token theo profile mới:** Client hoàn tất authorization grant hoặc dùng refresh token (nếu được cấp và còn hiệu lực) để nhận access token mới. Đây là cách phổ biến và dễ kiểm soát.
- **Token exchange được AS hỗ trợ:** nếu cần trao đổi token giữa các đối tượng/tài nguyên, có thể xem xét **OAuth 2.0 Token Exchange** (RFC 8693). AS phải xác minh token đầu vào, ủy quyền việc exchange và phát token đích với audience/scope phù hợp. Đây là một giao thức riêng, **không phải giải mã opaque hay ký lại JWT tùy ý ở Client/RS**.

Không lấy chuỗi opaque rồi tự bọc làm claim JWT để “chuyển đổi”; không chấp nhận JWT cũ và ký lại bằng khóa RS nếu RS không được ủy quyền làm token issuer. Việc trao đổi phải được kiểm soát về quyền, chủ thể, giới hạn ủy quyền và độ dài hiệu lực.

Đối với **refresh token**, các quy tắc lưu trữ, ràng buộc client và rotation cần giữ nguyên/được thay đổi theo chính sách AS; định dạng access token thay đổi không có nghĩa refresh token cũng phải thay đổi.

## 9. Khóa ký, xoay khóa và khả năng chịu lỗi khi dùng JWT

### 9.1. Quy trình xác minh JWT tối thiểu

Với một JWT access token được mong đợi từ issuer tin cậy, RS phải:

1. Trích xuất đúng một Bearer token; giới hạn kích thước và kiểm tra cú pháp an toàn.
2. Xác định profile/issuer **theo cấu hình đáng tin**; không tải JWKS từ URL do token tự đưa ra.
3. Chọn khóa xác minh bằng `kid` trong tập JWKS của issuer đã cấu hình; thực hiện kiểm tra chữ ký bằng thuật toán **allowlist**.
4. Kiểm tra loại token `typ` theo profile (ví dụ `at+jwt` của RFC 9068), `iss`, `aud`, `exp` và `nbf` khi có; kiểm tra yêu cầu khác trong hợp đồng của AS.
5. Chuẩn hóa claims và kiểm tra scope, quyền nghiệp vụ/tenant. Nếu dùng sender-constrained token (mTLS/DPoP), phải kiểm tra **bằng chứng ràng buộc người gửi** theo giao thức, không chỉ nhìn một claim.

**JWT ký hợp lệ nhưng sai audience vẫn phải bị từ chối.** JWT mang chữ ký hợp lệ từ issuer lạ cũng bị từ chối. `iat` đơn lẻ không thay cho `exp`.

### 9.2. Xoay khóa

AS nên chuẩn bị khóa mới, công bố public key trong JWKS đáng tin trước khi phát JWT bằng khóa đó; RS cập nhật/refresh JWKS có kiểm soát. Khi chuyển sang ký bằng khóa mới, nên giữ khóa xác minh cũ đủ lâu để các JWT còn hợp lệ được xác minh, trừ khi phải thu hồi khẩn cấp vì khóa bị lộ.

Không xóa public key cũ ngay khi đổi `kid` nếu vẫn tồn tại JWT hợp lệ được ký bằng khóa đó. Mặt khác, khi private key bị xâm phạm, giữ khóa quá lâu có thể kéo dài rủi ro: cần kế hoạch thu hồi/chặn token, cập nhật RS và có thể buộc cấp token mới.

Một RS đang có bộ khóa tin cậy trong cache có thể xác minh JWT khi AS tạm mất kết nối, nhưng vẫn cần chính sách cache JWKS, refresh khi `kid` mới xuất hiện và giới hạn retry. Cần phân biệt **lỗi lấy khóa mới** với **JWT có chữ ký sai**; không tự động cho phép khi xác minh thất bại.

## 10. Thu hồi token, caching và tác động đến SLA

Đây là khác biệt thường quyết định hướng chuyển đổi.

| Tình huống | Opaque + introspection | JWT xác minh cục bộ |
|---|---|---|
| **Token hết hạn** | AS trả `active=false` khi RS kiểm tra mới; cache không được vượt giới hạn hiệu lực token. | RS bác bỏ khi `exp` đã qua, với clock skew nhỏ theo chính sách. |
| **Người dùng đăng xuất hoặc token bị thu hồi** | AS có thể phản ánh ngay ở lần introspection kế tiếp; RS cache có thể trì hoãn. | JWT vẫn vượt qua chữ ký và `exp` nếu chưa có cơ chế thu hồi bổ sung. |
| **Scope/quyền thay đổi** | AS có thể đổi metadata/trạng thái tại nguồn; cache RS vẫn có độ trễ. | Claims cũ vẫn tồn tại đến hết hạn; có thể cần phiên bản quyền, denylist hoặc truy vấn chính sách động. |
| **AS tạm thời không khả dụng** | Cache hợp lệ có thể giúp một thời gian; nếu cache miss, fail closed. | RS có thể tiếp tục xác minh bằng khóa đã biết, nhưng phụ thuộc kiến trúc phân quyền và nguồn dữ liệu khác. |

### Chọn cơ chế theo yêu cầu thực tế

**Yêu cầu thu hồi gần tức thời:** ưu tiên introspection với cache rất ngắn/được chủ động vô hiệu hóa, hoặc bổ sung tra cứu trạng thái bắt buộc cho JWT. Khi đó lợi ích “hoàn toàn offline” của JWT giảm.

**Yêu cầu độ trễ rất thấp và quyền ít đổi:** JWT access token sống ngắn, audience chặt và khóa được quản lý tốt có thể phù hợp. Phải chấp nhận thực tế: một JWT đã cấp có thể tiếp tục được chấp nhận tới `exp` nếu không có cơ chế thu hồi online khác.

**Mô hình hỗn hợp:** API nhạy cảm có thể yêu cầu một bước kiểm tra trạng thái/permission riêng ngay cả khi JWT hợp lệ; API ít rủi ro có thể chỉ xác minh cục bộ. Định nghĩa rõ vì sao từng API khác nhau và không làm lỏng audience, scope ở nhánh nào.

**Cách định lượng:** nếu chính sách cho phép độ trễ thu hồi tối đa `R` giây, thì TTL cache introspection và độ trễ phân phối sự kiện invalidation phải phù hợp với `R`. Với JWT xác minh cục bộ không có denylist, vòng đời token tối đa còn lại sau lúc thu hồi có thể gần bằng **thời gian sống còn lại** của JWT; chỉ “đã ghi revoked trong AS” không làm RS tự biết.

## 11. Kế hoạch triển khai theo giai đoạn

Một rollout có kiểm soát nên tách **thay bộ xác minh** và **thay cách phát token**.

| Giai đoạn | Thực hiện | Điều kiện đi tiếp |
|---|---|---|
| **0. Khảo sát** | Liệt kê AS, RS, Client, grant, issuer, audience, scopes, lifetime, revocation, dữ liệu claims, SLO. | Có hợp đồng bảo mật và số liệu nền được xác nhận. |
| **1. Chuẩn bị** | RS hỗ trợ cơ chế xác minh mới; chuẩn hóa security context; kiểm tra thư viện và cấu hình. | Cùng một quyền sinh quyết định giống nhau ở hai nhánh. |
| **2. Thử nghiệm nội bộ** | Phát token mới cho test client; thử token hợp lệ, hết hạn, sai audience/issuer và các lỗi hạ tầng. | Không có trường hợp token sai được chấp nhận, telemetry đầy đủ. |
| **3. Canary** | Chuyển ít Client/audience trước; còn hỗ trợ token cũ. | Latency, lỗi 401/403/5xx và độ trễ thu hồi đạt ngưỡng đã đặt. |
| **4. Mở rộng** | Tăng tỷ lệ phát hành token mới theo nhóm rõ ràng; trực vận hành giám sát. | Mỗi lần mở rộng có thể tạm dừng hoặc quay về phát token cũ. |
| **5. Ổn định** | Duy trì xác minh song song đến khi token cũ không còn hiệu lực; xử lý Client ít hoạt động. | Không còn token cũ cần hỗ trợ theo cửa sổ lifetime và chính sách. |
| **6. Dọn dẹp** | Gỡ nhánh không dùng, credential/khóa không cần thiết và cấu hình chuyển tiếp theo kế hoạch. | Các kiểm tra bảo mật và runbook sau migration vẫn đạt. |

Đừng bật “accept both” toàn hệ thống vô điều kiện: hãy khoanh vùng theo issuer, audience, client/tenant và thời gian chuyển tiếp. Việc cho phép thêm một định dạng token là **mở rộng bề mặt xác thực**, cần ràng buộc chặt.

### Ví dụ chiến lược canary

API `tasks-api` có ba nhóm client: `web-prod`, `mobile-prod`, `batch-sync`.

1. RS `tasks-api` triển khai cả bộ xác minh opaque và JWT với cùng policy `tasks:read`/`tasks:write`, audience `https://tasks-api.example.com`.
2. AS chỉ phát JWT mới cho `batch-sync` trong môi trường thử nghiệm, sau đó một nhóm nhỏ `web-prod` ở production (nếu AS hỗ trợ phân nhóm).
3. Theo dõi tỷ lệ token JWT/opaque hợp lệ, lỗi kiểm tra `iss`/`aud`, sự cố JWKS, cache introspection, thời gian phản hồi API và kết quả thu hồi token test.
4. Khi đạt tiêu chí, mở rộng sang client khác. Sau thời gian token opaque cũ hết hiệu lực, gỡ nhánh opaque ở API này nếu không còn đối tượng cần nó.

**Lưu ý:** các số ngưỡng về p95, tỷ lệ lỗi hoặc thời gian thu hồi phải được chủ sản phẩm và vận hành xác định từ yêu cầu thực, không tự coi một con số ví dụ là tiêu chuẩn chung.

## 12. Kế hoạch rollback cần có trước cutover

Rollback phải trả hệ thống về trạng thái chấp nhận được **mà không chặn nhầm token hợp lệ hoặc bỏ qua kiểm tra bảo mật**.

**Nếu đang chuyển opaque → JWT:** có thể dừng phát JWT mới và quay AS về phát opaque. Tuy nhiên RS vẫn cần xác minh JWT **đã phát** cho đến khi chúng hết hạn hoặc bị thu hồi hợp lệ. Đừng gỡ JWT validator ngay nếu đang có người dùng giữ JWT còn sống.

**Nếu đang chuyển JWT → opaque:** có thể dừng phát opaque mới và tạm quay về JWT, nhưng RS vẫn phải nhận opaque còn hiệu lực trong khoảng hỗ trợ. Nếu lỗi là introspection/AS outage, việc quay về JWT không có nghĩa các opaque token cũ sẽ tự chạy được qua JWT validator.

**Khi nghi ngờ lộ khóa ký hoặc sai chính sách audience:** đây là sự cố bảo mật, không đơn thuần rollback hiệu năng. Có thể phải thu hồi token, thay khóa, cập nhật allowlist và chặn token nguy hiểm theo runbook sự cố; ưu tiên không chấp nhận token chưa xác minh.

Một checklist rollback tối thiểu gồm: ai đổi cấu hình phát token, ai có thể đưa validator cũ trở lại, thời gian sống tối đa của token đang lưu hành, cách xoay khóa/revoke, nơi theo dõi 401/403/503 và điều kiện xác nhận rollback thành công.

## 13. Kiểm thử bắt buộc trước khi tăng lưu lượng

Tập test cần cố tình tạo **token không hợp lệ** và **trạng thái hạ tầng lỗi**. Không chỉ kiểm tra trường hợp “token đúng → 200”.

| Nhóm kiểm thử | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| Đúng quyền | Opaque/JWT được cấp cho `tasks-api` với `tasks:read`, gọi `GET /tasks`. | Chấp nhận sau khi xác minh và kiểm tra quyền trên dữ liệu. |
| Thiếu scope | Token chỉ có `tasks:read` gọi `POST /tasks` yêu cầu `tasks:write`. | Từ chối quyền, thường `403`. |
| Sai audience | Token dành cho `billing-api` gọi `tasks-api`. | Từ chối, dù chữ ký hợp lệ hoặc introspection `active=true`. |
| Sai issuer | Token từ AS/tenant không tin cậy, claims đẹp và chưa hết hạn. | Từ chối. |
| Hết hạn | JWT `exp` quá hạn; opaque được AS xác nhận không còn hoạt động. | Từ chối, thường `401`. |
| Thu hồi | Opaque đã revoke; JWT có/không có denylist tùy thiết kế. | Tuân thủ độ trễ thu hồi cam kết, không giả định hai cơ chế giống nhau. |
| JWT bị sửa | Thay payload, chữ ký, thuật toán hoặc `kid` lạ. | Từ chối, không fallback permissive. |
| Nhầm loại token | Gửi ID token hoặc refresh token vào Bearer API. | Từ chối. |
| Introspection lỗi | Timeout, 5xx, TLS lỗi, RS authentication lỗi; cache miss. | Fail closed, báo lỗi dịch vụ phù hợp và phát cảnh báo. |
| JWKS/rotation | Khóa mới xuất hiện, khóa cũ còn token hợp lệ; khóa lạ không đáng tin. | Xác minh đúng khóa trong tập tin cậy, không tải URL tùy ý. |
| Multi-tenant | Token tenant A truy cập dữ liệu tenant B. | Chặn bằng issuer/tenant binding và quyền tài nguyên. |
| Canh thời gian | Token gần `exp`, clock skew nhỏ, cache sắp hết hạn. | Không chấp nhận quá giới hạn được cấu hình. |
| Chuyển tiếp | Token cũ vẫn còn hạn sau ngày cutover. | Được xử lý theo chính sách hỗ trợ còn hiệu lực. |
| Không nhận diện token | Token không đúng profile được phân loại. | Từ chối; không coi chuỗi giống JWT là bằng chứng hợp lệ. |

Đặc biệt cần test **so sánh quyết định phân quyền**: cùng một principal và scope được AS cấp bằng opaque hoặc JWT phải cho cùng kết quả với cùng resource. Test sự thay đổi permission ở backend để thấy rõ sự khác nhau giữa metadata introspection, cache và claims JWT cũ.

## 14. Theo dõi vận hành và khả năng chịu lỗi

**Chỉ số nên theo dõi:**

- Tỷ lệ request theo loại token/cơ chế xác minh, theo API và Client.
- Tỷ lệ 401/403, phân tách **token lỗi** với **thiếu quyền**.
- Thời gian kiểm tra token p50/p95/p99 và độ trễ toàn API.
- Số cuộc gọi introspection, cache hit/miss, timeout, 5xx, retry, circuit breaker.
- Lỗi JWT do chữ ký, issuer, audience, expiration, thiếu khóa, thuật toán/profile.
- Tuổi khóa JWKS trong cache và lỗi refresh JWKS.
- Thời gian từ sự kiện revoke đến khi RS thật sự ngừng chấp nhận token trong bài test.
- Tỷ lệ client phát hành token theo profile mới/cũ và số legacy client chưa chuyển.

**Cách gắn telemetry an toàn:** dùng nhãn loại lỗi và ID/nhóm client đã chuẩn hóa; nếu cần liên kết request, dùng request ID hoặc hash đã được thiết kế an toàn theo chính sách vận hành. Không log raw Bearer token, Authorization header, refresh token, client secret hoặc JWT payload nhạy cảm. Với token trong cache, kiểm soát quyền truy cập và tránh đưa token thành cache key hiển thị qua giao diện quản trị/log.

**Khả năng chịu lỗi:** RS dùng opaque nên có timeout rõ ràng, giới hạn concurrency và retry hợp lý, cache TTL theo rủi ro và fail closed. RS dùng JWT cần cache khóa có kiểm soát, cách xử lý `kid` mới/không biết, clock synchronization và runbook khi AS xoay khóa. Đổi sang JWT chỉ giảm một loại phụ thuộc runtime, không làm biến mất nhu cầu kết nối chính sách quyền, dữ liệu người dùng hay việc phát token.

## 15. Bài toán thực hành: chuyển đổi API quản lý công việc

**Bối cảnh giả định:**

- AS: `https://auth.example.com`.
- RS: `https://tasks-api.example.com`.
- Client web: `tasks-web`.
- Scope: `tasks:read`, `tasks:write`.
- Người dùng `user-42` chỉ được đọc task thuộc dự án mình có quyền.
- Hiện tại mỗi request cache miss sẽ introspect opaque token. Nhóm muốn giảm độ trễ bằng JWT.

### Thiết kế chuyển đổi đề xuất

1. **Cố định chính sách API:** mọi token phải có issuer tin cậy, audience `https://tasks-api.example.com`, scope tương ứng và quyền theo dự án. Đây là nguồn tiêu chí đánh giá, độc lập với định dạng token.
2. **Chọn JWT profile:** AS phát JWT access token có `iss`, `aud`, `sub`, `client_id`, `scope`, `iat`, `exp` và header `typ=at+jwt` phù hợp RFC 9068; TTL được quyết định theo yêu cầu thu hồi. Không nhúng chi tiết danh sách project vào claims nếu chúng thường xuyên thay đổi.
3. **Chuẩn bị RS:** cài JWT verifier có allowlist thuật toán và JWKS từ issuer tin cậy. Giữ opaque introspection cho token cũ; hai nhánh trả về một Security Context chung.
4. **Chạy canary:** phát JWT cho nhóm Client nhỏ, thử đọc/ghi task hợp lệ, token sai audience, sửa chữ ký, token hết hạn và quyền dự án vừa bị thu hồi.
5. **Đo và mở rộng:** đối chiếu p95 API, số request introspection, tỷ lệ 401/403, khả năng xử lý key rotation và thời gian chặn token bị revoke.
6. **Hoàn tất:** chỉ gỡ opaque verifier khi không còn opaque token hợp lệ được phép sử dụng và Client liên quan đã sẵn sàng; tiếp tục giám sát.

### Quyết định trong các trường hợp cụ thể

**Trường hợp A — JWT hợp lệ nhưng không có `tasks:write`:** khi Client gọi `POST /tasks`, RS trả `403`. Chữ ký đúng chỉ chứng minh claims được phát hành đúng, không cấp thêm quyền.

**Trường hợp B — JWT có `tasks:read` nhưng `user-42` xin đọc task của dự án lạ:** RS vẫn kiểm tra quyền trên task và từ chối. Không “đóng băng” toàn bộ permission nghiệp vụ vào JWT rồi mặc định còn đúng mãi.

**Trường hợp C — AS thu hồi một JWT lúc 10:00 và RS xác minh hoàn toàn offline:** JWT có thể tiếp tục hợp lệ theo chữ ký đến `exp`. Nếu cần chặn tức thì, phải thay thiết kế bằng denylist/introspection/kiểm tra trạng thái hoặc rút ngắn TTL cho phù hợp.

**Trường hợp D — AS introspection timeout khi Client gửi opaque token cũ:** RS dùng cache còn tin cậy nếu chính sách cho phép; nếu không, fail closed. Không chuyển token đó sang nhánh JWT chỉ vì AS đang lỗi.

## 16. Các nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu và xử lý đúng |
|---|---|
| “Có JWT là không cần kiểm tra quyền nữa.” | Vẫn phải kiểm tra issuer, audience, time, scope và quyền nghiệp vụ. |
| “Chuyển sang JWT sẽ thu hồi token ngay lập tức.” | Chỉ đúng nếu bổ sung cơ chế trạng thái/thu hồi đủ nhanh; chữ ký cục bộ tự nó không phản ánh revoke tại AS. |
| “Opaque tự động an toàn hơn JWT.” | Rủi ro phụ thuộc lưu trữ, bearer/sender constraint, TTL, kiểm tra quyền, vận hành và chính sách. |
| “Opaque token nào cũng là ID trong database.” | Reference token là cách triển khai phổ biến, không phải định nghĩa bắt buộc. |
| “Mọi token có ba phần đều xác minh bằng JWT verifier.” | Hình dạng chuỗi không chứng minh loại token hoặc issuer; chỉ định tuyến theo hợp đồng tin cậy. |
| “JWT sai chữ ký thì thử introspection để tăng tỷ lệ thành công.” | Đây có thể thành đường vòng xác minh nguy hiểm; không fallback một cách dễ dãi. |
| “Bật JWT issuance đồng nghĩa token opaque cũ biến mất.” | Token đã cấp còn tồn tại đến khi hết hạn/được thu hồi và cần kế hoạch tương thích. |
| “Chỉ kiểm tra `active=true` là đủ để chấp nhận opaque token.” | Cần kiểm tra audience, scope, issuer/chủ thể và chính sách tài nguyên. |
| “Xóa khóa ký cũ ngay khi tạo khóa mới.” | Có thể làm hỏng JWT còn hợp lệ; cần quy trình rotation và kế hoạch ứng phó khóa lộ riêng. |
| “Đổi opaque sang JWT bằng cách base64 encode chuỗi token.” | Không tạo ra JWT access token có nguồn cấp/claims tin cậy; phải xin token mới hoặc exchange qua AS hỗ trợ. |

## 17. Câu hỏi tự kiểm tra

**1.** Hệ thống có yêu cầu thu hồi trong tối đa vài giây. JWT xác minh hoàn toàn offline với lifetime dài có đáp ứng được không?  
**Trả lời:** Không bảo đảm. Cần giảm thời gian sống phù hợp hoặc bổ sung cơ chế kiểm tra trạng thái/denylist; nếu dùng opaque, TTL cache và độ trễ invalidation cũng phải đáp ứng.

**2.** Sau khi bật phát JWT, một Client vẫn gửi opaque access token còn hạn. Nên xử lý thế nào?  
**Trả lời:** Theo hợp đồng chuyển tiếp: giữ opaque verifier cho đến khi hết thời gian hỗ trợ/token hết hiệu lực, hoặc thực hiện thu hồi có kiểm soát nếu cần. Không được đoán token cũ đã biến mất.

**3.** JWT có chữ ký hợp lệ, `scope=tasks:read`, nhưng `aud=https://billing.example.com`. Có nên cho gọi `tasks-api`?  
**Trả lời:** Không; sai audience dù scope trùng tên.

**4.** RS gặp JWT `alg=none` và payload `sub=user-42`. Có thể tin claims không?  
**Trả lời:** Không. Chỉ chấp nhận thuật toán ký và profile đã cấu hình và phải xác minh chữ ký cùng claims.

**5.** Introspection trả `active=true` nhưng không có `aud` trong khi policy đòi audience. Nên làm gì?  
**Trả lời:** Từ chối theo policy và xử lý thiếu metadata như lỗi hợp đồng tích hợp; không mở quyền mặc định.

**6.** Đổi từ JWT sang opaque làm p99 latency tăng mạnh vì AS introspection quá tải. Có nên cho API tiếp tục khi introspection timeout?  
**Trả lời:** Không. Ưu tiên fail closed, cache có giới hạn theo chính sách, cải thiện năng lực/khả dụng AS và cân nhắc điều chỉnh lộ trình hoặc rollback phát hành theo kế hoạch.

## 18. Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): các vai trò, grant và access token trong OAuth 2.0.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): truyền bearer token và mã lỗi khi gọi RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint introspection, `active` và metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): yêu cầu thu hồi token.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): profile JWT access token để AS và RS thống nhất.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): thực hành an toàn khi xử lý JWT.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): biểu diễn khóa dùng cho JWT/JWKS.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): khám phá metadata AS/endpoint từ nguồn đáng tin.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): trao đổi token khi AS hỗ trợ.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): yêu cầu token cho tài nguyên/audience cụ thể.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các nguyên tắc bảo mật OAuth 2.0 hiện đại.

**Tư duy cốt lõi:** Chuyển đổi opaque ↔ JWT là thay đổi **hợp đồng cấp phát và xác minh token** trong hệ thống phân tán. Kế hoạch tốt phải tính cả **token cũ còn sống, mapping scope/audience, quản lý khóa, TTL/thu hồi, timeout/cache, canary, đo lường và rollback**. Một access token chỉ được dùng khi đã được xác minh theo cơ chế phù hợp và request đáp ứng đầy đủ chính sách tài nguyên.
