# Resource server trong mô hình OAuth 2.0

Trong OAuth 2.0, **Resource Server** (máy chủ tài nguyên, viết tắt **RS**) là thành phần **cung cấp tài nguyên được bảo vệ** và **thực thi quyết định cho phép hoặc từ chối truy cập** khi một client gửi access token. Resource Server thường là một API nghiệp vụ: dịch vụ đơn hàng, hồ sơ người dùng, thanh toán, tệp tin hoặc báo cáo. Nếu token là **opaque access token**, RS thường xác minh trạng thái token qua **introspection** với Authorization Server (AS), rồi tự áp dụng chính sách truy cập của tài nguyên đang được yêu cầu.

Bài học này thuộc chương **Mô hình OAuth2**, trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là xác định rõ **RS chịu trách nhiệm gì**, RS tin thông tin từ đâu, cách kiểm tra `scope`, `audience`, thời hạn, thu hồi, cache và cách xử lý lỗi để xây dựng API dùng opaque token an toàn. Những nguyên tắc phân quyền của RS cũng áp dụng khi token là JWT, dù cách kiểm tra hiệu lực token khác nhau.

## 1. Resource Server đứng ở đâu trong OAuth 2.0?

Bốn vai trò cơ bản của OAuth 2.0 gồm:

| Vai trò | Chức năng | Ví dụ |
|---|---|---|
| **Resource Owner** (chủ sở hữu tài nguyên) | Chủ thể có quyền cho phép truy cập tài nguyên được bảo vệ; thường là người dùng | Người sở hữu đơn hàng |
| **Client** | Ứng dụng xin và sử dụng quyền truy cập tài nguyên | Ứng dụng web bán hàng |
| **Authorization Server (AS)** | Xác thực/ủy quyền theo luồng phù hợp và phát hành access token; quản lý trạng thái token | `auth.example.com` |
| **Resource Server (RS)** | Nhận yêu cầu đến tài nguyên được bảo vệ, kiểm tra access token và thực thi chính sách truy cập | `api.example.com/orders` |

**AS phát hành quyền truy cập, RS thực thi quyền đó tại API.** Một triển khai có thể đặt AS và RS chung hệ thống vật lý, nhưng về mặt kiến trúc hai trách nhiệm vẫn khác nhau. RS không thể chỉ dựa vào việc client nói “đã đăng nhập” hoặc “được cấp quyền”.

Ví dụ một luồng OAuth có người dùng:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng (Resource Owner)
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (Orders API)
    U->>C: Muốn xem đơn hàng
    C->>AS: Bắt đầu luồng OAuth phù hợp
    AS->>U: Yêu cầu đăng nhập/chấp thuận khi cần
    U-->>AS: Hoàn tất bước theo luồng
    AS-->>C: Access token
    C->>RS: GET /orders/ord-42 + Bearer token
    RS->>AS: Introspection nếu là opaque token và cache miss
    AS-->>RS: Trạng thái token + metadata được phép công bố
    RS->>RS: Kiểm tra token và quyền trên ord-42
    RS-->>C: Tài nguyên hoặc lỗi truy cập
```

Sơ đồ minh họa trường hợp có người dùng và opaque token. Với **client credentials grant**, client có thể là một dịch vụ tự gọi API, không có người dùng tương tác. Khi đó RS có thể cấp quyền dựa trên danh tính và quyền của client; không được mặc định mọi access token đều phải có `sub` đại diện cho người dùng.

### Resource Server không phải thành phần nào?

- **Không phải Authorization Server:** RS không tự cấp access token chỉ vì đã nhận yêu cầu API; việc phát hành thuộc cơ chế AS.
- **Không phải OAuth Client:** client gọi API và mang access token; RS xác minh token được mang tới.
- **Không phải nơi sử dụng refresh token:** refresh token thường được client sử dụng tại token endpoint của AS để xin access token mới. RS thông thường chỉ nhận **access token** dùng cho tài nguyên của mình.
- **Không phải bộ giải mã token để tin ngay:** nếu RS nhận opaque token, việc token trông như dữ liệu có cấu trúc không làm nó trở nên tự xác minh được.

> OAuth 2.0 mô tả cơ chế ủy quyền truy cập. Một access token được cấp thành công **không tự chứng minh** người gọi được phép đọc mọi dữ liệu thuộc API, cũng không thay thế kiểm tra phân quyền ở tầng nghiệp vụ.

## 2. Một yêu cầu đến Resource Server gồm những gì?

Giả sử Client gọi Orders API:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_7TvUqR6mN4K...
Accept: application/json
```

Có ba dữ kiện cần tách biệt:

1. **Token:** chuỗi `opq_7TvUqR6mN4K...` được client chuyển tới. Với bearer token, việc nắm giữ token thường đủ để thử sử dụng token; phải bảo vệ nó như một bí mật.
2. **Hành động:** `GET` yêu cầu đọc dữ liệu; ví dụ endpoint cần `orders:read`, không phải bất kỳ scope nào cũng đủ.
3. **Tài nguyên cụ thể:** `ord-42` có thể thuộc một người dùng hoặc tổ chức nhất định; ngay cả người có `orders:read` vẫn có thể không được xem đơn này.

Quy trình phía RS không kết thúc khi đọc được `Authorization` header. RS phải xác định token có thể tin cậy không, token có dành cho chính API không, phạm vi được cấp có đáp ứng hành động không, và chủ thể có quyền trên bản ghi đang truy cập không.

Access token có thể là opaque token hoặc JWT access token. Dù dùng dạng nào, RS phải **kiểm tra trước khi sử dụng metadata**. Không nên tin các giá trị `sub`, `scope`, `role` do client tự bổ sung qua request header hoặc body để quyết định quyền truy cập.

## 3. Trách nhiệm cốt lõi của Resource Server

Một Resource Server an toàn thường chịu sáu nhóm trách nhiệm:

| Nhóm | RS cần làm gì? | Sai sót điển hình |
|---|---|---|
| **Nhận và bảo vệ token** | Lấy bearer token từ vị trí được giao ước, dùng TLS, tránh ghi token vào log | Đưa token vào query string, log toàn bộ `Authorization` |
| **Xác minh hiệu lực** | Kiểm tra kết quả introspection hoặc xác minh JWT theo hợp đồng với AS | Nhận chuỗi có vẻ hợp lệ mà không xác minh |
| **Kiểm tra đúng nơi nhận** | Đảm bảo token dành cho chính RS, đúng issuer/tenant/ngữ cảnh | Dùng token của Billing API để gọi Orders API |
| **Kiểm tra scope** | So khớp scope được cấp với hành động endpoint yêu cầu | `orders:read` được dùng để xóa đơn hàng |
| **Ủy quyền theo đối tượng** | Kiểm tra quan hệ giữa chủ thể/client và dữ liệu cụ thể | Đọc đơn hàng của người khác chỉ bằng cách thay ID |
| **Vận hành xác minh** | Quản lý timeout, caching, thu hồi, giám sát, giới hạn tải | AS mất kết nối thì tự động cho qua |

Ở hệ thống nhiều tầng, API gateway có thể xác minh token ở lớp biên. Tuy nhiên, **trách nhiệm kiểm tra ủy quyền trên dữ liệu nghiệp vụ vẫn phải được thực thi ở nơi đủ ngữ cảnh**, thường là ứng dụng RS hoặc một chính sách ủy quyền có thẩm quyền. Chỉ tin header `X-User-Id` từ Internet vì gateway “thường đã kiểm tra” là rủi ro; nếu gateway truyền danh tính xuống backend, kênh nội bộ và cơ chế chống giả mạo header phải được thiết kế rõ ràng.

## 4. Resource Server xác minh opaque access token như thế nào?

Opaque token **không tự mô tả đối với RS**: API không thể suy ra một cách đáng tin cậy token được cấp cho ai, có scope nào, còn hạn hay bị thu hồi chỉ từ chuỗi token. Một cách xác minh phổ biến là **OAuth 2.0 Token Introspection**, được mô tả trong **RFC 7662**.

RS gửi token tới một **introspection endpoint đã cấu hình và tin cậy** của AS qua TLS. Endpoint đó xác thực và ủy quyền RS trước khi tiết lộ metadata. Ví dụ minh họa:

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <thong-tin-xac-thuc-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_7TvUqR6mN4K...&token_type_hint=access_token
```

Trong thực tế RS cần dùng phương thức xác thực đã được AS hỗ trợ, chẳng hạn HTTP Basic với credential bảo vệ phù hợp, mTLS hoặc cơ chế tương ứng. Giá trị `token_type_hint` chỉ là gợi ý loại token để AS xử lý hiệu quả hơn, **không** phải bằng chứng token là access token hợp lệ.

Một phản hồi minh họa cho token đang hoạt động:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1924992000
}
```

**Lưu ý về hợp đồng:** Trong RFC 7662, trường `active` là nền tảng; các trường `scope`, `aud`, `sub`, `exp`, `iss`, `client_id` là metadata có thể được trả khi phù hợp. RS không nên giả định mọi AS đều trả tất cả trường này. Hợp đồng AS–RS phải nêu rõ trường nào là bắt buộc đối với việc kiểm soát truy cập trong hệ thống. Ví dụ `exp` ở đây là Unix timestamp tính theo giây, chỉ dùng để minh họa.

Khi token không còn hoạt động, không tồn tại hoặc AS không công bố trạng thái token cho bên gọi, phản hồi có thể là:

```json
{
  "active": false
}
```

**Không đánh đồng HTTP status và trạng thái token:**

- HTTP `200 OK` với `"active": true` cho biết token được AS coi là hoạt động trong ngữ cảnh kiểm tra; RS vẫn cần kiểm tra quyền.
- HTTP `200 OK` với `"active": false` có nghĩa RS phải từ chối token; không suy đoán hoặc tiết lộ cho client lý do chi tiết token bị vô hiệu.
- HTTP `401` từ **introspection endpoint** có thể cho thấy RS xác thực với AS không thành công. HTTP `5xx`, timeout, lỗi mạng là lỗi **dịch vụ xác minh**, không phải kết quả `active: false`.
- Nếu hợp đồng yêu cầu một trường để cấp quyền, ví dụ `aud` hoặc `scope`, nhưng response thiếu trường đó, RS **không được mặc định cho phép**.

### Một RS có bắt buộc gọi AS ở mỗi request không?

Không. RS có thể sử dụng **cache kết quả introspection còn hiệu lực** để giảm độ trễ và tải cho AS. Nhưng khi cache còn chứa `active: true`, RS chưa biết được thay đổi mới xảy ra ở AS, chẳng hạn token vừa bị thu hồi. Vì thế TTL cache là một phần của quyết định bảo mật. Phần 7 sẽ làm rõ giới hạn này.

## 5. Các lớp kiểm tra trước khi trả dữ liệu

**`active: true` là điều kiện cần, chưa phải quyền truy cập cuối cùng.** Một cách tư duy hữu ích là đánh giá ba lớp:

```mermaid
flowchart TD
    A["Client gọi API bằng access token"] --> B{"Token có hợp lệ trong ngữ cảnh tin cậy?"}
    B -- Không --> X["401 hoặc lỗi xác minh phù hợp"]
    B -- Có --> C{"Đúng audience và đủ scope?"}
    C -- Không --> Y["401/403 theo nguyên nhân"]
    C -- Có --> D{"Chủ thể/client được phép thao tác trên tài nguyên?"}
    D -- Không --> Z["403 hoặc 404 theo chính sách API"]
    D -- Có --> E["Thực hiện thao tác và trả kết quả"]
```

### Lớp 1: Hiệu lực token và nguồn tin cậy

RS cần xác minh kết quả đến từ AS đã cấu hình qua kết nối được bảo vệ, và `active` đúng là boolean `true`. Nếu hợp đồng có `iss`, RS đối chiếu issuer kỳ vọng; trong hệ thống nhiều tenant phải bảo đảm token của tenant này không được chấp nhận nhầm trong tenant khác. RS cũng cần tôn trọng `exp`, `nbf` và các ràng buộc thời gian nếu có trong hợp đồng xác minh, xét sai lệch đồng hồ theo chính sách đã định.

### Lớp 2: Audience và scope

**Audience** xác định tài nguyên hoặc API nào được phép sử dụng token. Ví dụ `aud = https://api.example.com/orders` chỉ cho Orders API; Billing API không được chấp nhận token đó chỉ vì cùng tổ chức phát hành.

**Scope** mô tả các phạm vi quyền được ủy quyền, chẳng hạn:

- `orders:read`: xem đơn hàng trong phạm vi được phép;
- `orders:write`: tạo hoặc sửa đơn hàng theo chính sách;
- `orders:delete`: xóa đơn hàng nếu nghiệp vụ cho phép.

RS cần **tách scope thành các mục rồi so khớp chính xác**. Không dùng so khớp chuỗi con: `orders:read` không tự tương đương `orders:read-all`. Những tên scope trên là ví dụ do hệ thống định nghĩa, không phải tập tên chuẩn bắt buộc của OAuth 2.0.

### Lớp 3: Phân quyền trên tài nguyên nghiệp vụ

Một user có `orders:read` có thể được xem **đơn hàng của chính họ**, nhưng không phải tất cả đơn hàng. RS kiểm tra ownership, quan hệ tổ chức, vai trò, trạng thái đơn, chính sách chia sẻ hoặc ACL tương ứng.

Đối với **machine-to-machine**, token được cấp cho client ứng dụng; RS đánh giá quyền của `client_id`/principal theo chính sách máy–máy. Không nên dùng giá trị `sub` vắng mặt để suy luận có một người dùng ẩn danh được cấp quyền.

| Trường hợp | Token còn hoạt động? | Điều kiện bổ sung | Quyết định |
|---|---|---|---|
| A | Có | Đúng audience, `orders:read`, user sở hữu `ord-42` | Cho phép đọc `ord-42` |
| B | Có | Chỉ có `orders:read` nhưng gọi API yêu cầu `orders:delete` | Từ chối do thiếu scope |
| C | Có | Token dành cho Billing API | Từ chối do audience sai |
| D | Có | Đúng audience/scope nhưng user không có quyền xem `ord-42` | Từ chối ở tầng dữ liệu |
| E | Không | Scope và audience không còn ý nghĩa cấp quyền | Từ chối token |
| F | Chưa xác minh được | AS timeout, cache hết hạn | Không tự động cho phép |

## 6. Quy trình xử lý mẫu tại Orders API

Giả định endpoint `GET /orders/{id}` yêu cầu `orders:read`. Pseudocode sau biểu diễn các bước phân tách rõ ràng; đây **không phải mã sản phẩm hoàn chỉnh**:

```text
handle_get_order(request, order_id):
    token = parse_bearer_authorization_header(request)

    if token is missing or malformed:
        return HTTP_401_WITH_BEARER_CHALLENGE

    try:
        metadata = lookup_valid_introspection_cache(token, trusted_as, api_context)
        if metadata is absent:
            metadata = introspect_with_authenticated_as(token)
            cache_if_policy_allows(metadata)
    except IntrospectionUnavailable:
        return HTTP_503_TEMPORARILY_UNAVAILABLE

    if metadata.active is not exactly true:
        return HTTP_401_INVALID_TOKEN

    if not matches_expected_issuer_and_tenant(metadata):
        return HTTP_401_INVALID_TOKEN

    if not token_is_for_this_api(metadata.aud):
        return HTTP_401_INVALID_TOKEN

    if not meets_required_time_constraints(metadata):
        return HTTP_401_INVALID_TOKEN

    scopes = parse_scope_as_set(metadata.scope)
    if "orders:read" not in scopes:
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = resolve_trusted_principal(metadata.sub, metadata.client_id)
    order = load_order(order_id)

    if not business_policy_allows_read(principal, order):
        return HTTP_403_OR_404_ACCORDING_TO_API_POLICY

    return HTTP_200_WITH_AUTHORIZED_ORDER
```

Một số điểm trong mẫu là lựa chọn của API:

- **`401 Unauthorized`** thường dành cho thiếu/không hợp lệ access token và có thể kèm `WWW-Authenticate: Bearer` với tham số lỗi theo RFC 6750.
- **`403 Forbidden`** thường dùng khi token hợp lệ nhưng thiếu scope (`insufficient_scope`), hoặc khi chủ thể không có quyền nghiệp vụ.
- **`404 Not Found`** có thể được dùng theo chính sách để tránh tiết lộ sự tồn tại của tài nguyên không được phép xem.
- **`503 Service Unavailable`** là một cách phản ánh lỗi xác minh tạm thời khi AS không sẵn sàng. Lỗi nội bộ trong quá trình kiểm tra không nên bị biến thành quyền truy cập mặc định.

Ví dụ HTTP cho token thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Phần thông báo lỗi được tiết lộ ra ngoài cần được cân nhắc để không làm lộ thông tin về người dùng, tài nguyên hay token.

## 7. Caching, thu hồi và tính sẵn sàng của Resource Server

Khi RS phải gọi introspection cho mọi yêu cầu, mỗi lần API nhận token có thể phát sinh thêm một round trip tới AS. Điều đó đơn giản hóa việc nhìn thấy trạng thái token mới, nhưng tăng độ trễ và tạo phụ thuộc vào AS. **Cache** làm giảm số lần gọi song đặt ra câu hỏi: “RS chấp nhận thông tin cũ trong bao lâu?”

Ví dụ:

- Lúc **10:00:00**, RS introspect token; AS trả `active: true`, token còn hạn đến 10:30.
- RS cache kết quả trong **60 giây**.
- Lúc **10:00:10**, quản trị viên thu hồi token trên AS.
- Cho tới khi cache hết hạn hoặc bị vô hiệu hóa chủ động, RS có thể tiếp tục dùng kết quả `active: true` đã xác minh trước đó, nếu các kiểm tra khác đều đạt.
- Sau khi cache hết hạn, lần introspection mới sẽ trả `active: false` khi AS đã áp dụng thu hồi.

Vậy **thu hồi ở AS không nhất thiết có hiệu lực tức thời tại RS**. Khả năng phát hiện thu hồi phụ thuộc TTL cache, cơ chế chủ động vô hiệu hóa và độ trễ đồng bộ trạng thái AS.

| Chiến lược | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Introspection mỗi yêu cầu | Trạng thái mới được kiểm tra thường xuyên | Độ trễ, tải AS, phụ thuộc kết nối |
| Cache `active: true` với TTL ngắn | Giảm tải và giữ độ mới tương đối cao | Chấp nhận trạng thái cũ trong thời hạn cache |
| Cache TTL dài | Tăng tỷ lệ cache hit | Khoảng trễ thu hồi dài hơn |
| Cache + thông báo thu hồi/xóa cache | Có thể rút ngắn trễ phát hiện thu hồi | Cần kênh sự kiện đáng tin cậy và xử lý lỗi đồng bộ |

### Quy tắc tối thiểu cho caching

1. **Giới hạn TTL:** không giữ kết quả active qua `exp` đã biết. Có thể dùng `min(TTL_chính_sách, exp - hiện_tại)` với quy định về sai lệch thời gian. Khi thiếu `exp`, áp dụng TTL ngắn theo hợp đồng hoặc không cache.
2. **Đặt khóa cache đúng ngữ cảnh:** tách AS/issuer, tenant, RS và các tham số ảnh hưởng quyền được introspect. Có thể dùng fingerprint bảo mật từ token làm khóa, tránh đưa nguyên token vào log hoặc metric.
3. **Không cache lỗi như token bị thu hồi:** timeout, HTTP `5xx` hoặc RS xác thực sai với AS là lỗi kỹ thuật. Không ghi chúng thành `active: false`.
4. **Cache kết quả âm thận trọng:** `active: false` có thể được cache rất ngắn nhằm giảm tải, nhưng phải đánh giá tác động và ngữ cảnh.
5. **Kiểm tra quyền nghiệp vụ ở mỗi request:** cache kết quả introspection không thay thế kiểm tra ownership/ACL có thể thay đổi độc lập.

### Khi Authorization Server bị lỗi

Nếu cache còn hạn theo chính sách, RS có thể dùng kết quả đã xác minh trước đó. Nếu cache không có hoặc đã hết hạn mà AS timeout, RS **không còn đủ bằng chứng để cấp quyền mới**. Cách xử lý an toàn mặc định là **fail closed**: từ chối thực hiện thao tác được bảo vệ và trả lỗi dịch vụ phù hợp.

Để vận hành ổn định, có thể áp dụng timeout ngắn hợp lý, retry có giới hạn (tránh khuếch đại tải), circuit breaker, connection pooling, giới hạn số yêu cầu introspection đồng thời, rate limiting trước các request dùng token ngẫu nhiên và giám sát lỗi. Quyết định dùng kết quả **stale sau TTL** chỉ được đưa ra khi có chính sách rủi ro riêng, giới hạn rõ ràng; không áp dụng ngầm cho các thao tác nhạy cảm.

## 8. Phân biệt khi RS nhận opaque token và JWT access token

Resource Server chịu **cùng trách nhiệm ủy quyền**, dù cách lấy dữ liệu xác minh khác nhau:

| Tiêu chí | Opaque access token | JWT access token |
|---|---|---|
| RS có thể tin nội dung tự đọc từ token? | Không; token không tự mô tả đáng tin cậy đối với RS | Chỉ sau khi xác minh chữ ký, issuer, audience, thời hạn và các điều kiện bắt buộc |
| Cách RS thường kiểm tra trạng thái | Gọi introspection đến AS hoặc dịch vụ xác minh tin cậy; có thể cache | Xác minh cục bộ bằng khóa/chính sách đã cấu hình; có thể kết hợp introspection hay cơ chế trạng thái khác |
| Thu hồi sớm | AS có thể trả `active: false` khi kiểm tra mới | Chữ ký hợp lệ **không tự** cho biết đã bị thu hồi; cần cơ chế bổ sung nếu yêu cầu thu hồi sớm |
| Phụ thuộc vận hành | Độ trễ và khả dụng AS/introspection; TTL cache | Quản lý và xoay khóa, thuật toán, issuer/audience, thời hạn và trạng thái khóa |
| Kiểm tra scope/audience/quyền dữ liệu | RS phải thực hiện | RS vẫn phải thực hiện |

**Opaque không đồng nghĩa bảo mật tuyệt đối**: bearer token bị đánh cắp vẫn có thể bị phát lại đến khi bị vô hiệu hoặc hết hạn. Ngược lại, JWT ký chỉ bảo vệ tính toàn vẹn và xác thực nguồn phát hành khi kiểm tra đúng; payload JWT thường có thể đọc được và không nên chứa bí mật không cần thiết.

Một hệ thống có thể dùng **sender-constrained access token** như mTLS-bound token hoặc DPoP khi được hỗ trợ để giảm rủi ro dùng token bị đánh cắp. Đây là ràng buộc người gửi, độc lập với cách token biểu diễn metadata.

## 9. Tình huống thiết kế thực tế: nhiều Resource Server

Giả sử hệ thống có hai API:

| API | Audience được chấp nhận | Scope để đọc |
|---|---|---|
| **Orders API** | `https://api.example.com/orders` | `orders:read` |
| **Billing API** | `https://api.example.com/billing` | `invoices:read` |

Client được AS cấp **opaque access token dành cho Orders API**, scope `orders:read`. Client có thể gọi:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_orders_8Nc...
```

Nếu introspection trả `active: true`, audience và scope phù hợp, user được xem `ord-42`, Orders API có thể trả dữ liệu. Nhưng nếu Client dùng **chính token đó** cho:

```http
GET /billing/invoices HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_orders_8Nc...
```

thì Billing API **phải từ chối** vì token không dành cho Billing API và thiếu `invoices:read`, ngay cả khi AS trả `active: true`. Không được chia sẻ quyền giữa các RS chỉ vì cùng một AS phát hành token.

Tương tự, nếu Orders API gọi một downstream API, RS không nên tự chuyển tiếp bearer token của client vào mọi dịch vụ khác. Hệ thống cần có cơ chế ủy quyền phù hợp cho downstream, chẳng hạn token dành cho audience đích hoặc OAuth 2.0 Token Exchange khi được hỗ trợ và thiết kế đúng.

## 10. Checklist triển khai Resource Server

Khi thiết kế hoặc review một RS dùng opaque access token, có thể đối chiếu:

- [ ] Endpoint bảo vệ tài nguyên chỉ nhận access token theo cơ chế đã quy định; không chấp nhận ID token hoặc refresh token làm access token.
- [ ] Truyền token và introspection qua TLS; bảo vệ thông tin xác thực RS với AS.
- [ ] RS chỉ tin AS đã cấu hình; kiểm tra issuer/tenant và audience đúng ngữ cảnh.
- [ ] Xử lý `active: false`, kết quả thiếu trường, lỗi xác thực introspection, timeout và HTTP `5xx` như các trường hợp khác nhau.
- [ ] Tách phạm vi scope theo đúng quy tắc; không so khớp chuỗi con hoặc tin scope từ client.
- [ ] Kiểm tra chính sách trên từng đối tượng nghiệp vụ, kể cả khi `active: true` và scope hợp lệ.
- [ ] Cache introspection có TTL giới hạn, không vượt hạn token; mô tả rõ độ trễ thu hồi.
- [ ] Không ghi bearer token vào log, URL, metric label hoặc thông báo lỗi.
- [ ] Có timeout, giới hạn tải, giám sát tỷ lệ introspection thất bại và kế hoạch khi AS không khả dụng.

### Câu hỏi tự kiểm tra

**1. Vì sao Resource Server không thể cấp quyền chỉ dựa vào `active: true`?**

Vì `active` chỉ xác nhận trạng thái hoạt động trong ngữ cảnh xác minh; RS còn phải kiểm tra đúng audience, scope, chủ thể/client và quyền trên tài nguyên cụ thể.

**2. Một token có `scope=orders:read` và `aud=Orders API` có được dùng cho Billing API không?**

Không. Audience không đúng, và scope cũng không cấp quyền cho Billing API. Việc AS và RS thuộc cùng hệ thống không thay đổi nguyên tắc này.

**3. AS bị timeout, cache token đã hết hạn. RS có thể giả định token hợp lệ vì yêu cầu trước đó đã thành công không?**

Không. Đó là lỗi xác minh; mặc định fail closed và trả lỗi phù hợp, tránh cấp quyền dựa trên dữ liệu đã hết hiệu lực theo chính sách.

**4. Nếu JWT có chữ ký hợp lệ, RS có thể bỏ qua kiểm tra quyền trên đơn hàng không?**

Không. JWT hợp lệ về mặt mật mã cũng chưa chứng minh người gọi được phép xem hoặc sửa một đơn hàng cụ thể.

## Ghi nhớ

**Resource Server là điểm thực thi bảo vệ tài nguyên trong OAuth 2.0.** Với opaque access token, RS dùng thông tin đáng tin cậy từ AS qua introspection (hoặc cơ chế xác minh tương đương), sau đó kiểm tra audience, scope và phân quyền nghiệp vụ. Cache, thu hồi, kiểm soát thời hạn và cách xử lý khi AS lỗi là các quyết định trực tiếp ảnh hưởng đến độ an toàn và tính sẵn sàng của API.

**Tài liệu tham khảo:** [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
