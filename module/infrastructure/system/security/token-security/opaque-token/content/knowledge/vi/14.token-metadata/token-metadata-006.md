# Audience field trong metadata của opaque access token

Trong OAuth 2.0, trường **audience** (thường đặt tên `aud`) thể hiện **Resource Server (RS) hoặc tài nguyên mà một access token được dự định sử dụng**. Nếu scope trả lời câu hỏi *token cho phép loại thao tác nào*, audience trả lời *API nào được phép chấp nhận token*. Một token còn hạn, có chữ ký hợp lệ hoặc được introspection xác nhận `active: true` **không tự động hợp lệ tại mọi API**.

Với **opaque access token**, giá trị token mà client cầm chỉ là một bearer secret không tự mô tả. Audience được **Authorization Server (AS)** quyết định trong lúc cấp token và thường nằm trong **metadata phía AS**. Khi RS introspect token theo **RFC 7662**, AS có thể trả trường `aud` cho RS được quyền nhận thông tin đó. RS phải đối chiếu `aud` với **định danh audience đã cấu hình cho chính mình**, không được tin bất kỳ audience do client tự khai.

Bài thuộc chương **Token metadata** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là ngữ nghĩa, kiểu dữ liệu, nguồn tin cậy, quy tắc so khớp và cách kiểm thử **Audience field**, cùng mối quan hệ của trường này với scope, hạn token, revocation, introspection cache và khả năng chịu lỗi.

## 1. Audience là ranh giới sử dụng token

Giả sử hệ thống có hai API độc lập:

| API | Audience identifier | Các scope do API sử dụng |
| --- | --- | --- |
| Orders API | `orders-api` | `orders.read`, `orders.write` |
| Billing API | `billing-api` | `invoices.read`, `invoices.write` |

AS cấp token **T-orders** cho `sales-portal` với `aud=orders-api`, `scope=orders.read`. Khi client gọi `orders-api`, RS vẫn phải xác minh token, kiểm tra audience, scope và quyền trên đơn hàng cụ thể. Nếu cùng token được trình cho `billing-api`, API thanh toán phải **từ chối vì sai audience**, dù token chưa hết hạn.

Một lỗ hổng điển hình xảy ra khi `billing-api` chỉ kiểm tra `active: true` rồi bỏ qua audience. Nếu hai API cùng tin AS, token do AS cấp cho service này có thể bị tái sử dụng ở service khác (**token substitution/cross-resource token confusion**). Trường `aud` giúp giới hạn ranh giới tin cậy nhưng chỉ có tác dụng nếu **từng RS thực thi kiểm tra**.

Audience không nhất thiết là một hostname thật. Nó có thể là một định danh logic, một URI resource được đăng ký hoặc một giá trị khác theo hợp đồng AS–RS. Quan trọng nhất là **định danh chuẩn, duy nhất trong phạm vi issuer và được so khớp nhất quán**.

## 2. Trường `aud` trong các chuẩn liên quan

Có ba lớp thường gặp, cần phân biệt:

| Nơi xuất hiện | Chuẩn liên quan | Vai trò trường audience |
| --- | --- | --- |
| **Token introspection response** | RFC 7662 | `aud` là trường **tùy chọn**; biểu diễn một định danh chuỗi hoặc danh sách định danh chuỗi của audience dự định |
| **JWT access token** | RFC 7519, RFC 9068 | `aud` nằm trong payload JWT; RS xác minh chữ ký, issuer, audience và những claim được yêu cầu trước khi tin nội dung |
| **Authorization/token request** | RFC 8707 | Client có thể nêu tham số `resource` để yêu cầu token cho một tài nguyên cụ thể, **nếu AS hỗ trợ** |

Đừng đồng nhất **`resource`** và **`aud`**: `resource` là một **đầu vào yêu cầu** (thường là URI); `aud` là **metadata được cấp** sau quyết định chính sách của AS. AS có thể ánh xạ một URI resource đã đăng ký thành audience logic. RS và AS phải biết chính xác quy tắc ánh xạ đó.

RFC 7662 không bắt buộc introspection response phải có `aud` trong mọi trường hợp. Tuy nhiên, nếu chính sách của RS yêu cầu bằng chứng token được cấp cho API đó, các bên cần thỏa thuận một **hợp đồng xác minh có audience đáng tin cậy**, hoặc một cơ chế kiểm soát resource tương đương. **Thiếu `aud` không có nghĩa token dùng được cho mọi RS.**

### 2.1. Audience ở dạng chuỗi

Ví dụ introspection response của AS:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Các giá trị chỉ nhằm minh họa. `aud` là **một chuỗi**, thích hợp khi token chỉ dành cho một RS. `exp` là Unix time tính theo giây, nhưng không phải lúc nào RFC 7662 cũng yêu cầu trường này xuất hiện. `active: true` là dữ liệu AS xác nhận tại thời điểm introspection, không phải quyền đọc mọi bản ghi.

### 2.2. Audience ở dạng danh sách

Nếu AS có chính sách cấp token cho nhiều resource, giá trị có thể là danh sách:

```json
{
  "active": true,
  "scope": "orders.read reports.read",
  "aud": ["orders-api", "reporting-api"],
  "exp": 1999999999
}
```

Mỗi RS chỉ chấp nhận token khi **chính định danh audience của mình** nằm trong danh sách, đồng thời scope và chính sách tại RS cho phép thao tác. Đừng suy ra rằng mọi RS trong danh sách đều hiểu mọi scope giống nhau. **Multi-audience** làm tăng phạm vi bị ảnh hưởng nếu bearer token bị lộ, vì vậy token audience hẹp thường dễ kiểm soát hơn.

### 2.3. Khi `aud` bị thiếu, rỗng hoặc sai kiểu

Những trường hợp sau cần chính sách rõ ràng:

```json
{"active": true, "scope": "orders.read"}
```

```json
{"active": true, "aud": ""}
```

```json
{"active": true, "aud": [123, "orders-api"]}
```

Với một RS có hợp đồng bắt buộc nhận `aud`, cả ba phản hồi trên đều **không đủ bằng chứng** để RS chấp nhận token. Không được mặc định audience thiếu = wildcard, chuỗi rỗng = mọi API, hoặc tự ép số thành chuỗi để sửa metadata. Hợp đồng AS–RS cần quy định kiểu dữ liệu, cách xử lý mảng rỗng/giá trị trùng, alias và điều kiện thất bại.

## 3. Phân biệt audience với các trường metadata khác

| Trường | Ý nghĩa | Có thể thay `aud` không? |
| --- | --- | --- |
| `active` | AS đánh giá token đang hoạt động và được phép công bố trong ngữ cảnh introspection | **Không**; active không chỉ ra RS đích |
| `scope` | Những loại hành động AS đã cấp cho token | **Không**; `orders.read` không chứng minh token dành cho `orders-api` |
| `client_id` | OAuth client được AS cấp token | **Không**; client được cấp token không phải API được phép nhận |
| `sub` | Chủ thể gắn với token (có thể là người dùng hoặc ngữ cảnh khác) | **Không**; chủ thể không quyết định resource đích |
| `iss` | Issuer của token khi có theo hợp đồng | **Không**; cùng một AS có thể cấp token cho nhiều RS |
| `exp`, `nbf`, `iat` | Các thời điểm liên quan đến vòng đời và hiệu lực | **Không**; thời hạn đúng không xác định audience |
| `token_type` | Loại sử dụng token, ví dụ `Bearer` | **Không**; Bearer không cho biết API đích |
| `aud` | RS hoặc resource dự kiến chấp nhận token | **Chính là ranh giới resource**, nhưng vẫn phải kiểm tra các trường khác |

**Đặc biệt dễ nhầm `aud` và `client_id`.** Ví dụ client `sales-portal` gọi `orders-api`: `client_id=sales-portal`, còn `aud=orders-api`. Trong OpenID Connect, ID token thường có audience là client, nhưng **ID token không được mặc nhiên dùng làm access token** cho API. Không áp dụng quy tắc audience của ID token cho mọi OAuth access token.

Scope và audience cũng không đủ để quyết định **quyền trên tài nguyên cụ thể**. Token dành cho `orders-api` và có `orders.read` vẫn có thể bị từ chối đọc đơn hàng `42` vì `sub=user-123` không thuộc tenant sở hữu đơn đó.

## 4. Authorization Server tạo và ràng buộc Audience field ra sao?

Quá trình cấp token gồm **xác minh grant** và **quyết định chính sách** trước khi tạo token:

```mermaid
flowchart TD
    A["Client gửi grant, scope, resource nếu có"] --> B{"AS xác thực client/grant hợp lệ?"}
    B -- "Không" --> X["Từ chối cấp token"]
    B -- "Có" --> C{"Resource đã đăng ký và được client/grant phép?"}
    C -- "Không" --> X
    C -- "Có" --> D["Chuẩn hóa resource theo registry của AS"]
    D --> E["Xác định audience và scope được phê duyệt"]
    E --> F["Chọn thời hạn, subject, binding và chính sách thu hồi"]
    F --> G["Sinh opaque token ngẫu nhiên bằng CSPRNG"]
    G --> H["Ghi token fingerprint cùng aud, scope, exp, trạng thái"]
    H --> I["Trả access token sau khi lưu thành công"]
```

Trong một hệ thống, AS có thể duy trì mapping:

| Resource URI mà client có thể yêu cầu | Audience chuẩn của hệ thống | Scope có thể cấp |
| --- | --- | --- |
| `https://orders.example.test/` | `orders-api` | `orders.read`, `orders.write` |
| `https://billing.example.test/` | `billing-api` | `invoices.read`, `invoices.write` |
| `https://reports.example.test/` | `reporting-api` | `reports.read` |

Mapping này là **ví dụ triển khai**, không phải quy tắc RFC bắt buộc. AS không tự động cấp quyền cho URI bất kỳ do client đưa vào; nó phải kiểm tra registry, client, grant, consent, scope và những ràng buộc khác.

### Ví dụ yêu cầu resource qua RFC 8707

Client backend xin token dành riêng cho Orders API:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

`Basic` ở đây là placeholder; token endpoint thực tế phải xác thực client theo phương thức đã đăng ký, qua HTTPS. RFC 8707 cho phép client nêu resource URI **nếu AS hỗ trợ**. `resource` không chứng minh client có quyền với URI đó và không bắt buộc dẫn tới cùng một `aud` literal; AS phải quyết định audience cuối cùng.

Một phản hồi cấp token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_3hR8vKp7",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Trong OAuth 2.0, token response này **không bắt buộc chứa `aud`**. AS vẫn phải ràng buộc audience với token trong kho trạng thái/metadata để RS xác minh đúng. Client không được suy ra “không thấy aud = dùng được cho mọi API”.

## 5. Lưu Audience field với opaque token mà không làm lộ bearer secret

Opaque token thường là chuỗi có entropy cao do AS sinh bằng **CSPRNG**. Giá trị token không cần nhúng `aud`, `sub`, `scope` hoặc `exp` vào dạng có thể đọc. Thay vào đó, AS lưu metadata ràng buộc với token.

Ví dụ bản ghi nội bộ:

```json
{
  "token_lookup_key": "hmac_fingerprint_example",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "issued_at": "2026-12-05T09:00:00Z",
  "expires_at": "2026-12-05T09:15:00Z",
  "revoked_at": null,
  "state": "active"
}
```

**Bản ghi ở trên không phải nội dung token client nhìn thấy.** `token_lookup_key` là khóa tra cứu mô phỏng (ví dụ HMAC-SHA-256 của giá trị token dưới khóa riêng phía AS), không phải raw token, không phải chuỗi HMAC thực. Khi RS introspect bằng raw token, AS tính lookup key rồi đối chiếu bản ghi, trạng thái và chính sách trước khi trả metadata phù hợp.

Thiết kế lưu trữ cần các ràng buộc:

1. Audience phải được **chốt sau quyết định chính sách** và lưu nhất quán với scope, client và grant.
2. Tránh lưu raw bearer token hoặc ghi `Authorization` header vào log, trace, cache key dễ bị lộ.
3. Nếu hệ thống có nhiều issuer hoặc môi trường, định danh audience phải được **ràng buộc với đúng issuer/environment** để tránh nhầm token production/staging.
4. Khi AS cấp token mới với audience khác, phải có quyết định cấp quyền mới; **không sửa chuỗi token ở client** để đổi audience.
5. Nếu metadata được cập nhật động, phải xác định **phiên bản, tính nhất quán và hiệu lực cache**. Với thay đổi quyền quan trọng, phát token mới và thu hồi token cũ thường dễ kiểm toán hơn việc sửa `aud` của token đang lưu hành.

## 6. Introspection: nơi RS nhận Audience field tin cậy

Trong hệ thống opaque token, RS cần introspect token để xác minh trạng thái và lấy metadata được AS cho phép công bố:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as orders-api
    participant AS as Authorization Server
    C->>RS: GET /orders/42, Bearer opaque token
    RS->>AS: POST /introspect + xác thực RS
    AS->>AS: Kiểm tra caller, token, trạng thái, quyền công bố
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: So khớp audience với cấu hình orders-api
    RS->>RS: Kiểm tra scope và quyền đơn 42/tenant
    RS-->>C: 200 nếu mọi điều kiện đều đạt
```

Ví dụ request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_3hR8vKp7&token_type_hint=access_token
```

`Basic` chỉ là ví dụ vị trí credential; trong thực tế AS có thể dùng phương thức xác thực RS khác. Endpoint introspection phải được bảo vệ, dùng TLS và giới hạn quyền xem metadata. `token_type_hint` chỉ là gợi ý, không phải bằng chứng token là access token.

Một phản hồi thành công theo hợp đồng minh họa:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Khi token không tồn tại, hết hạn, bị thu hồi hoặc không được bên gọi biết trạng thái chi tiết theo chính sách, AS có thể trả:

```json
{
  "active": false
}
```

Không được trộn lẫn **introspection `active: false`** với **lỗi network/timeout/HTTP 5xx**. Trường hợp thứ hai không phải một kết quả xác minh tin cậy; RS phải xử lý theo chính sách lỗi phụ thuộc, không tự coi token hợp lệ.

### AS có nên lọc metadata theo Resource Server?

**Có, theo mô hình quyền phù hợp.** AS phải xác thực và phân quyền introspection caller; không phải RS nào cũng được xem đầy đủ `sub`, scope và audience của mọi token. Nếu token không dành cho RS đang gọi, AS có thể hạn chế metadata hoặc trả `active: false` theo chính sách tiết lộ thông tin. Tuy nhiên, RS vẫn nên có **kiểm tra audience riêng** dựa trên dữ liệu tin cậy hoặc bằng chứng resource-binding tương đương; không coi việc endpoint introspection đáp lời là phép kiểm audience.

Điểm cần thống nhất: nếu AS áp dụng chính sách trả `active: false` cho token sai audience, RS có thể từ chối như token không hợp lệ mà không được biết audience thực tế. Không cần tiết lộ audience của token không thuộc RS.

## 7. Quy tắc so khớp Audience field an toàn tại RS

Một thuật toán kiểm tra điển hình:

1. Lấy access token từ `Authorization: Bearer ...` qua HTTPS, không chấp nhận token từ vị trí ngoài chính sách.
2. Xác minh token bằng introspection đã xác thực hoặc cache metadata **còn hiệu lực**.
3. Yêu cầu `active` là Boolean `true` thật sự; từ chối `false`, thiếu field hoặc response không tin cậy.
4. Đọc `aud` theo **kiểu được hợp đồng chấp nhận**: chuỗi không rỗng hoặc danh sách các chuỗi hợp lệ.
5. So khớp **giá trị audience chính xác** với một hoặc các định danh RS đã cấu hình. Không dùng substring, prefix, URL host do client gửi hay wildcard mặc định.
6. Chỉ sau khi audience hợp lệ mới xét `scope`, thời hạn, token binding (nếu có) và quyền truy cập tài nguyên/tenant.
7. Nếu thiếu bằng chứng cần thiết, **không cấp quyền**.

### Mã Python kiểm tra audience trên metadata đã xác minh

```python
from typing import Any


def parse_audiences(aud_value: Any) -> frozenset[str] | None:
    # Chấp nhận chuỗi hoặc mảng chuỗi theo hợp đồng AS-RS.
    if isinstance(aud_value, str):
        return frozenset({aud_value}) if aud_value else None

    if isinstance(aud_value, list):
        if not aud_value:
            return None
        if not all(isinstance(item, str) and item for item in aud_value):
            return None
        return frozenset(aud_value)

    return None


def audience_check(introspection: dict[str, Any], expected: str) -> bool:
    # Chỉ được gọi khi introspection đến từ AS tin cậy.
    if introspection.get("active") is not True:
        return False
    if not expected:
        return False

    audiences = parse_audiences(introspection.get("aud"))
    if audiences is None:
        return False

    return expected in audiences


verified_metadata = {
    "active": True,
    "aud": ["orders-api", "reporting-api"],
    "scope": "orders.read",
}

assert audience_check(verified_metadata, "orders-api") is True
assert audience_check(verified_metadata, "billing-api") is False
```

**Giới hạn ví dụ:** hàm chỉ kiểm tra **audience** trong metadata giả định đã được xác minh, **không** tự gọi AS, xác thực TLS/caller, kiểm tra issuer hoặc bảo vệ cache. Hàm trả `True` **chưa có nghĩa cho phép truy cập**. Để cấp quyền, RS còn phải đánh giá trạng thái token, scope, hạn, subject/client và quyền trên tài nguyên cụ thể; nếu metadata thiếu những điều kiện bắt buộc thì phải từ chối.

Trong hệ thống production, chuẩn hóa định danh audience phải thực hiện **tại bước đăng ký/ánh xạ có kiểm soát**, không tùy tiện biến đổi chuỗi đến từ token. Ví dụ không tự xóa slash cuối URI, không dùng `.lower()` trên toàn bộ audience, không tự so khớp domain suffix.

## 8. Sai lầm dễ gây token confusion

| Cách kiểm tra sai | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Bỏ qua audience** | Chỉ xét `active: true` và scope | Chấp nhận token được cấp cho API khác |
| **Tin `client_id` như audience** | `client_id=sales-portal` nên cho gọi mọi API của portal | Nhầm ứng dụng được cấp token với resource đích |
| **So chuỗi con** | `orders-api` được nhận từ `orders-api-test` | Lẫn token thử nghiệm/production |
| **Dùng suffix hostname** | `https://orders.example.test.attacker.test/` | Có thể chấp nhận một URI không thuộc resource |
| **Tin `Host` header làm expected audience** | Client tự đổi host để match `aud` | Expected audience bị điều khiển từ request |
| **Xem `aud` rỗng là wildcard** | `{"aud": ""}` | Cấp quyền khi không có bằng chứng resource đích |
| **Ép kiểu dữ liệu** | `aud: [123, "orders-api"]` rồi chuyển sang string | Bỏ qua hợp đồng dữ liệu, che lỗi tích hợp |
| **Decode opaque token như JWT** | Tách chuỗi opaque theo dấu chấm để tìm `aud` | Metadata không đáng tin hoặc từ chối token hợp lệ |
| **Chấp nhận ID token làm access token** | JWT có `aud=sales-portal` được dùng ở `orders-api` | Token substitution giữa các loại token |
| **Dùng dữ liệu cache từ issuer khác** | Cache key chỉ dựa trên token string | Sai ranh giới issuer/resource, nguy cơ nhầm metadata |

**Issuer và audience luôn phải gắn đúng ngữ cảnh.** Khi có nhiều AS, RS phải chọn AS tin cậy theo cấu hình/protocol đáng tin, không dựa vào giá trị do client tự khai trong một opaque token. Với JWT, xác minh issuer, tập khóa và thuật toán tin cậy phải đi cùng kiểm tra audience.

## 9. Multi-audience: khi nào cần và rủi ro đi kèm

Token dành cho nhiều RS không bị cấm theo mô hình metadata. Tuy nhiên, khi một bearer token có thể được trình ở nhiều nơi, **phạm vi thiệt hại nếu bị lộ** có thể tăng lên.

Ví dụ:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read invoices.read"
}
```

Với token này, từng API phải kiểm tra **audience của mình**, và chỉ diễn giải scope thuộc chính sách API đó. `orders-api` không nên tự hiểu `invoices.read` là quyền có ý nghĩa đối với đơn hàng. Token cũng phải được bảo vệ trước việc service ít tin cậy chuyển tiếp sang một service khác ngoài mục đích.

Ưu tiên **token audience hẹp** khi các API có chính sách hoặc ranh giới tin cậy khác nhau:

- Client xin token riêng cho `orders-api` và `billing-api` nếu AS hỗ trợ grant/resource phù hợp.
- Service A muốn gọi B có thể dùng **OAuth 2.0 Token Exchange (RFC 8693)** nếu được hỗ trợ, để được cấp token mới có `aud=B` và scope giới hạn, sau khi AS kiểm tra chính sách.
- Không tự thay `aud` bằng cách sửa chuỗi opaque token; chỉ AS hoặc dịch vụ phát hành được ủy quyền mới được tạo một token mới với ràng buộc mới.
- Không phát multi-audience token chỉ để tiện tránh một lần gọi token endpoint; hãy cân nhắc rủi ro, quyền và độ phức tạp kiểm toán.

## 10. Cache introspection phải giữ nguyên ràng buộc Audience field

RS có thể cache kết quả introspection để giảm độ trễ và tránh tăng tải AS. Nhưng cache tạo ra hai rủi ro khác nhau:

1. **Stale token state:** token đã bị thu hồi/hết hạn nhưng cache `active: true` vẫn còn TTL, RS có thể tiếp tục chấp nhận tạm thời.
2. **Cross-resource cache confusion:** một kết quả introspection được sử dụng nhầm cho issuer, audience hoặc RS khác, khiến ràng buộc audience bị bỏ qua.

Ví dụ timeline giả định:

| Mốc | Tại AS | Tại RS |
| --- | --- | --- |
| 11:00:00 | T1 hoạt động, audience `orders-api` | RS introspect, cache metadata T1 trong 20 giây |
| 11:00:05 | AS thu hồi T1 | RS có thể vẫn có cache `active: true` còn hạn |
| 11:00:10 | T1 bị thu hồi | RS có thể còn chấp nhận nếu policy cache cho phép và các quyền khác đạt |
| 11:00:20 | T1 vẫn bị thu hồi | RS phải dùng kết quả xác minh mới hoặc invalidation, không tự gia hạn cache |

TTL ở đây chỉ để minh họa, không phải khuyến nghị chung. Thiết kế phù hợp gồm:

- Cache key dùng **fingerprint/handle được bảo vệ** cùng issuer/AS và ngữ cảnh introspection phù hợp, không dùng raw token dễ bị log.
- Nếu AS áp dụng chính sách khác nhau theo từng RS introspect, **phân vùng cache theo RS/audience** hoặc kiểm chứng đầu ra đủ mạnh để tránh chia sẻ sai.
- Trả `aud` cùng metadata từ nguồn tin cậy; **RS luôn kiểm tra audience trên kết quả lấy từ cache**, không đánh dấu “đã check cho mọi API”.
- TTL giới hạn, không vượt thời hạn token còn lại (khi có `exp`); có cơ chế invalidation nếu nghiệp vụ đòi hỏi thu hồi nhanh.
- Khi AS timeout và cache **hết hạn**, không được dùng lại metadata cũ vô hạn.

Nếu quyền của người dùng hoặc tenant thay đổi liên tục, việc cache `aud` và `scope` không thay thế việc **kiểm tra quyền nghiệp vụ động** tại thời điểm xử lý request.

## 11. Phản hồi HTTP khi Audience field không đạt

Nên phân biệt ba nguyên nhân:

| Kết quả kiểm tra | Ý nghĩa | Phản hồi của RS thường gặp |
| --- | --- | --- |
| Token `active: false`, hết hạn hoặc bị thu hồi | Token không có hiệu lực | `401 Unauthorized`, `invalid_token` |
| Token `active: true` nhưng `aud` không dành cho API này hoặc thiếu metadata audience bắt buộc | Token không hợp lệ **đối với RS hiện tại** | Thường `401 Unauthorized`, `invalid_token` |
| Token đúng audience nhưng thiếu scope cho endpoint | Token hợp lệ nhưng thiếu quyền thao tác | `403 Forbidden`, `insufficient_scope` |
| Token đúng audience/scope nhưng không có quyền trên bản ghi | Authorization nghiệp vụ từ chối | `403` hoặc `404` tùy chính sách |
| Không thể introspect do AS timeout và không có cache hợp lệ | Chưa xác minh được token | Không cấp quyền; có thể trả `503 Service Unavailable` |

Ví dụ token sai audience tại Orders API:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ token đúng audience nhưng thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Tránh tiết lộ audience thực tế của token không thuộc RS trong phản hồi công khai. Không ghi raw bearer token vào log hoặc truyền token qua URL. Khi lỗi hạ tầng, ghi **correlation ID** và loại lỗi đã được chuẩn hóa để điều tra, không giả lập `active: true`.

## 12. Audience field trong JWT khác opaque token ở đâu?

Với JWT access token (ví dụ theo **RFC 9068**), claim `aud` là phần của payload có cấu trúc; RS cần **xác minh chữ ký, issuer, algorithm, token type/profile và thời hạn** trước khi tin `aud`. Chỉ decode base64url rồi đọc claim không đủ.

| Vấn đề | Opaque access token | JWT access token |
| --- | --- | --- |
| Client nhìn thấy audience? | Thường **không**, vì token raw là chuỗi opaque | Payload JWT ký thường có thể đọc, không phải dữ liệu được mã hóa bí mật |
| Nơi RS lấy `aud` đáng tin? | Introspection response từ AS được xác thực hoặc cơ chế xác minh tin cậy | Payload **đã xác minh chữ ký** và issuer/profile |
| Thu hồi token đã cấp? | AS có thể trả `active: false`; RS có thể bị trễ vì cache | RS xác minh offline không tự biết token đã bị thu hồi |
| Rủi ro nhận token sai API? | Có nếu RS bỏ qua trường audience | Có nếu RS bỏ qua `aud` hoặc xác minh sai issuer/chữ ký |
| Scope và quyền tài nguyên? | RS vẫn phải kiểm tra | RS vẫn phải kiểm tra |

Sự khác biệt cốt lõi là **cách RS nhận được metadata**, không phải “JWT có audience còn opaque không có audience”. Một opaque token vẫn có audience ràng buộc ở AS dù không thể đọc từ chuỗi raw.

## 13. Tình huống thực tế: cùng một client gọi hai API

Giả sử client `sales-portal` được phép đọc đơn hàng và hóa đơn, nhưng hai API thuộc các ranh giới truy cập khác nhau.

```mermaid
sequenceDiagram
    autonumber
    participant C as sales-portal
    participant AS as Authorization Server
    participant O as orders-api
    participant B as billing-api
    C->>AS: Xin token T-orders, resource=orders
    AS-->>C: T-orders (aud=orders-api trong metadata AS)
    C->>O: GET /orders/42 + Bearer T-orders
    O->>AS: Introspect T-orders
    AS-->>O: active=true, aud=orders-api, scope=orders.read
    O->>O: Kiểm tra aud, scope, tenant/ownership
    O-->>C: 200 nếu được phép
    C->>B: GET /invoices/77 + Bearer T-orders
    B->>AS: Introspect T-orders
    AS-->>B: active=false hoặc metadata bị giới hạn theo policy
    B-->>C: 401, không cho phép sai audience
    C->>AS: Xin T-billing qua grant/resource phù hợp
    AS-->>C: T-billing (aud=billing-api)
    C->>B: GET /invoices/77 + Bearer T-billing
    B->>B: Xác minh aud, scope, quyền hóa đơn
    B-->>C: Kết quả theo chính sách
```

Tùy chính sách AS, lúc introspect T-orders tại billing-api, AS có thể trả `active: false` thay vì công bố `aud=orders-api`. Điều không thay đổi là **billing-api không được cấp quyền khi không có bằng chứng audience phù hợp**.

**Lưu ý:** việc xin token cho resource khác phải theo grant và quyền đã được AS chấp thuận; client không mặc nhiên đổi scope/audience chỉ bằng cách thay chuỗi `resource`.

## 14. Bộ kiểm thử cần có cho Audience field

| Input hoặc tình huống | Expected audience tại RS | Kết quả cần đạt |
| --- | --- | --- |
| `aud="orders-api"` | `orders-api` | Qua bước audience; tiếp tục scope, thời hạn và quyền |
| `aud=["orders-api","reporting-api"]` | `orders-api` | Qua bước audience nếu multi-audience được policy hỗ trợ |
| `aud="billing-api"` | `orders-api` | Từ chối vì audience không khớp |
| `aud="orders-api-test"` | `orders-api` | Từ chối; không dùng substring |
| `aud="https://orders.example.test.attacker.test/"` | `https://orders.example.test/` | Từ chối; không so khớp hậu tố URL |
| `aud` bị thiếu | `orders-api` | Từ chối nếu hợp đồng đòi audience |
| `aud=[]` hoặc `aud=""` | `orders-api` | Từ chối, không coi là wildcard |
| `aud=[123,"orders-api"]` | `orders-api` | Từ chối metadata sai kiểu |
| `active=false` dù `aud="orders-api"` | `orders-api` | Từ chối vì token không hoạt động |
| `active=true`, `aud` đúng nhưng scope thiếu | `orders-api` | `403 insufficient_scope` |
| `active=true`, `aud` đúng, scope đúng nhưng tenant khác | `orders-api` | Từ chối theo quyền trên dữ liệu |
| Introspection timeout, không có cache hợp lệ | `orders-api` | Không cho truy cập; phân loại lỗi phụ thuộc |
| Cache metadata từ issuer khác | `orders-api` | Không dùng lẫn nguồn tin cậy |
| Token audience cho staging gửi production | Audience production | Từ chối nếu audience/issuer không đúng môi trường |
| AS không trả `aud` cho RS không được phép introspect | RS hiện tại | Từ chối, không suy ra audience từ `client_id` hoặc scope |

Nên chạy negative tests ở **gateway và từng service**, kể cả đường gọi nội bộ, để tránh trường hợp gateway kiểm audience nhưng service cho truy cập trực tiếp bỏ qua bước đó. Trường hợp JWT cũng cần kiểm tra `aud` sau xác minh chữ ký và loại token đúng profile.

## 15. Checklist thiết kế và vận hành Audience field

- AS quản lý danh mục audience/resource và **chỉ cấp audience theo grant, client, scope và chính sách được phê duyệt**.
- `resource` trong request, nếu được hỗ trợ, chỉ là **đầu vào**; audience trong metadata là **quyết định của AS**.
- Opaque token được sinh ngẫu nhiên, metadata audience được lưu cùng trạng thái và scope mà không để lộ raw bearer secret.
- Hợp đồng AS–RS quy định rõ **`aud` có mặt hay không, kiểu chuỗi/mảng, cách ánh xạ URI/ID và xử lý sai kiểu**.
- Introspection caller được **xác thực và phân quyền**; AS không cho RS tùy ý xem token của bên khác.
- RS dùng **expected audience từ cấu hình đáng tin**, không từ Host header, request body, header tự khai hoặc chuỗi opaque token.
- So khớp audience **nguyên giá trị**, không substring, suffix hay wildcard ngầm định.
- Multi-audience, nếu dùng, được đánh giá về **phạm vi rủi ro, scope và chính sách riêng của từng API**.
- RS vẫn kiểm tra **`active`, scope, thời hạn, subject/tenant/quyền đối tượng** sau audience; không coi audience đúng là đủ quyền.
- Cache introspection được ràng buộc issuer/resource, có TTL, invalidation và hành vi khi AS không sẵn sàng.
- Thu hồi/hết hạn được thực thi dù audience đúng; lỗi introspection không được biến thành quyền mặc định.
- Audit/telemetry không chứa raw token, `Authorization` header, client secret hay toàn bộ metadata nhạy cảm khi không cần.
- Negative tests bao phủ audience thiếu/sai/đa trị, token bị thu hồi, thiếu scope, sai tenant, token giữa các môi trường và lỗi AS.

### Câu hỏi tự kiểm tra

1. Vì sao `active: true` và `scope=orders.read` vẫn chưa đủ để Orders API chấp nhận token?
2. `aud` trong phản hồi RFC 7662 có bắt buộc trong mọi trường hợp không? Nếu API cần audience mà AS không trả, phải xử lý thế nào?
3. Phân biệt `client_id=sales-portal`, `sub=user-123` và `aud=orders-api`.
4. Vì sao `resource=https://orders.example.test/` do client gửi không được tự động coi là audience đã phê duyệt?
5. Những rủi ro nào phát sinh khi một bearer token có `aud=["orders-api","billing-api"]`?
6. Vì sao việc so khớp `orders-api` theo chuỗi con có thể tạo lỗi bảo mật?
7. Lỗi AS timeout và trường hợp introspection `active: false` khác nhau thế nào trong quyết định của RS?
8. Nếu JWT có `aud=orders-api` nhưng chữ ký chưa được xác minh, RS có được tin audience không?

**Ghi nhớ:** **Audience field là ràng buộc token với Resource Server được dự định chấp nhận**, không phải quyền thao tác và không phải danh tính client. Đối với opaque access token, AS cấp và lưu audience như metadata; RS nhận bằng introspection đã xác thực và phải so khớp chính xác với định danh của mình. Việc kiểm audience **luôn đi cùng** kiểm tra trạng thái, scope, thời hạn, thu hồi, quyền tài nguyên và chính sách cache/fail-closed.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7519 (JSON Web Token); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
