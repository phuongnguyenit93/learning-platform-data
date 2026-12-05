# Audience được cấp khi phát hành access token

Trong OAuth 2.0, **Authorization Server (AS)** không chỉ quyết định access token cho phép *làm gì* mà còn phải quyết định token đó được phép dùng *ở đâu*. Thuộc tính **audience** xác định **Resource Server (RS)** hoặc tài nguyên đích được dự định chấp nhận token. Khi AS phát hành access token, audience được chọn phải xuất phát từ một quyết định cấp quyền đáng tin cậy, không phải từ việc sao chép tùy ý giá trị client gửi lên.

Với **opaque access token**, audience thường nằm trong bản ghi trạng thái mà AS quản lý và được cung cấp cho RS qua **token introspection** khi được phép. Với **JWT access token**, audience thường được biểu diễn trong claim `aud` mà RS phải xác minh cùng chữ ký và các claim khác. Hai cách biểu diễn khác nhau nhưng cùng tuân theo một nguyên tắc: **token dành cho API A không được API B chấp nhận chỉ vì token vẫn còn hạn và có một scope nghe có vẻ phù hợp**.

Bài thuộc chương **Token issuance** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, tập trung vào cách AS xác định và cấp audience, mối quan hệ giữa audience với scope, lựa chọn audience hẹp, xác minh tại RS, thu hồi, caching và khả năng chịu lỗi.

## 1. Audience trả lời câu hỏi nào?

Giả sử một hệ thống có hai API:

- `orders-api`: quản lý đơn hàng, hỗ trợ scope `orders.read` và `orders.write`.
- `billing-api`: quản lý hóa đơn, hỗ trợ scope `invoices.read` và `invoices.write`.

Ứng dụng `sales-portal` cần xem đơn hàng. AS có thể cấp một access token với metadata:

```json
{
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1924992000
}
```

Đây là **metadata minh họa**, không phải giá trị opaque token client nhìn thấy; timestamp chỉ là dữ liệu giả. Token được chỉ định cho `orders-api`. Nếu client đem cùng token gọi `billing-api`, `billing-api` phải từ chối, kể cả khi token không bị thu hồi.

| Thuộc tính | Câu hỏi mà thuộc tính trả lời | Ví dụ |
| --- | --- | --- |
| **Audience** | *API/resource nào được nhận token này?* | `orders-api`. |
| **Scope** | *Token được cấp những loại thao tác nào?* | `orders.read`. |
| **Subject** | *Token liên quan đến chủ thể nào?* | `user-123` hoặc một service. |
| **Client ID** | *Ứng dụng nào được cấp token?* | `sales-portal`. |
| **Thời hạn/trạng thái** | *Token còn có thể được chấp nhận không?* | Chưa hết hạn và chưa bị thu hồi. |
| **Quyền trên tài nguyên** | *Chủ thể có quyền với bản ghi này không?* | Có quyền xem đơn hàng `42` trong tenant tương ứng. |

**Audience không phải scope.** Có `orders.read` không cho phép token vượt qua việc kiểm tra audience. Ngược lại, có audience đúng `orders-api` cũng không tự cho phép bất kỳ thao tác nào tại API đó.

**Audience của access token cũng khác audience của ID token trong OpenID Connect**: ID token thường hướng tới chính OIDC client, còn access token dùng để truy cập RS. Không được lấy `client_id` làm audience mặc định của mọi access token chỉ vì token được cấp cho client đó.

## 2. Audience được quyết định ở thời điểm cấp token

Một yêu cầu cấp token có thể chứa chỉ dẫn resource đích, chẳng hạn tham số `resource` theo **OAuth 2.0 Resource Indicators (RFC 8707)**. Tuy nhiên, chỉ dẫn này là *đầu vào* của quyết định cấp quyền, không phải kết quả đã được chấp thuận.

AS cần đối chiếu nhiều yếu tố:

1. **Client đăng ký:** client nào đang yêu cầu, đã được xác thực theo cơ chế cần thiết chưa, và client có được phép gọi resource đó không?
2. **Grant/ủy quyền:** authorization code, client credentials, refresh token hoặc grant khác có hợp lệ không; nó ràng buộc với chủ thể/phiên/consent nào?
3. **Resource được AS nhận diện:** identifier có đúng resource được đăng ký, được quản trị và có thể cấp quyền không?
4. **Quan hệ giữa resource và scope:** các scope đang xin có được hỗ trợ và cho phép tại resource được chọn không?
5. **Chính sách hiện tại:** hạn mức quyền, tenant, độ nhạy dữ liệu, ràng buộc client, cách xác thực và TTL nào cần áp dụng?
6. **Kết quả cuối cùng:** phát token có audience và scope thực tế đã được phê duyệt, hoặc từ chối yêu cầu.

```mermaid
flowchart TD
    A["Client yêu cầu token với grant và resource"] --> B{"Grant và client có hợp lệ?"}
    B -- "Không" --> X["Từ chối cấp token"]
    B -- "Có" --> C{"Resource được AS nhận diện và client được phép?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Scope và audience phù hợp chính sách/ủy quyền?"}
    D -- "Không" --> X
    D -- "Có" --> E["Chọn audience được cấp, scope, TTL và ràng buộc"]
    E --> F["Sinh access token và ghi metadata đáng tin cậy"]
    F --> G["Trả access token cho client"]
```

Không có quy tắc chung rằng AS phải chấp thuận tất cả audience client yêu cầu. AS có thể từ chối hoặc giới hạn resource phù hợp với grant và chính sách. Nếu không có tham số resource, AS cũng phải có **quy tắc xác định audience mặc định rõ ràng**; không nên phát một token có audience tùy ý hoặc rộng ngoài dự kiến.

## 3. Yêu cầu audience thông qua Resource Indicators (RFC 8707)

RFC 8707 cho phép client sử dụng tham số `resource` để nêu **resource đích dự kiến** khi thực hiện các yêu cầu OAuth mà đặc tả cho phép. Giá trị `resource` là URI tuyệt đối theo quy tắc của RFC 8707; việc AS chấp nhận tham số và ánh xạ sang audience phụ thuộc vào cấu hình.

Ví dụ backend dùng **Client Credentials** để xin quyền đọc đơn hàng:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

`Authorization: Basic ...` ở đây chỉ mô tả vị trí xác thực client; cần thay bằng credential thực theo phương thức AS cho phép. Giao tiếp tới token endpoint phải dùng TLS. AS có thể ánh xạ resource URI `https://orders.example.test/` sang audience nội bộ `orders-api`, **nếu đây là hợp đồng đã đăng ký**; không được suy ra mọi URI có cùng hostname là tương đương.

Ví dụ phản hồi của token endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_R8cT6pV2",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Giá trị `opq_example_R8cT6pV2` chỉ là minh họa. Phản hồi này **không bắt buộc chứa trường `aud`**; AS vẫn phải ghi lại audience thực tế trong dữ liệu dùng để xác minh token. Client không được coi việc `aud` vắng mặt trong token response là bằng chứng token dùng được ở mọi API.

Với luồng **Authorization Code + PKCE**, resource cũng có thể được chỉ định trong luồng ủy quyền theo cơ chế AS hỗ trợ. Khi đổi code, AS phải bảo đảm resource được yêu cầu phù hợp với giao dịch ủy quyền đã ràng buộc; client không được mở rộng audience sau khi người dùng chỉ chấp thuận một API. Việc sử dụng hay lược bỏ `resource` ở từng bước phải theo hợp đồng giao thức và triển khai của AS.

Nếu target/resource không hợp lệ hoặc không được hỗ trợ trong ngữ cảnh áp dụng RFC 8707, AS có thể trả lỗi `invalid_target`; lỗi grant, client authentication hay scope cần được phân loại theo quy định tương ứng. Không “giải quyết” một audience không hợp lệ bằng cách phát token có quyền truy cập tất cả API.

## 4. Chọn định danh audience và quy tắc so khớp

Trong các hệ thống, audience có thể là **một định danh logic** như `orders-api` hoặc một **URI** như `https://orders.example.test/`. Không có yêu cầu mọi hệ thống phải dùng tên miền vật lý làm audience; điều quan trọng là AS và RS thống nhất **một tập định danh đáng tin cậy**.

| Cách biểu diễn | Ví dụ | Điều cần thống nhất |
| --- | --- | --- |
| ID logic | `orders-api` | ID có ổn định và duy nhất giữa các môi trường/issuer không? |
| URI của resource | `https://orders.example.test/` | URI nào được đăng ký, có phân biệt slash cuối và path không? |
| Nhiều audience | `["orders-api", "reporting-api"]` | Mỗi RS nào được phép chấp nhận token và phạm vi tối thiểu của token là gì? |

**Không dùng so khớp chuỗi con, hậu tố hostname hay wildcard ngầm định** để kiểm tra audience. Ví dụ `https://orders.example.test.attacker.test/` không phải audience `https://orders.example.test/`. Nếu hệ thống cần alias, AS và RS phải có bảng ánh xạ đã kiểm soát, thay vì tự diễn giải URI từ token.

Trong JWT, `aud` theo RFC 7519 có thể là chuỗi hoặc mảng chuỗi. Introspection theo RFC 7662 cũng có trường `aud` tùy chọn, giá trị có thể theo dạng phù hợp với định nghĩa claim tương ứng. **Đối chiếu chính xác từng giá trị** với tập audience RS được cấu hình chấp nhận; không coi sự hiện diện của một chuỗi bất kỳ là hợp lệ.

Audience dành cho **môi trường staging** và **production** nên được tách rõ nếu chia sẻ AS hoặc issuer. Một token dành cho môi trường thử nghiệm không nên truy cập API production chỉ vì cả hai cùng dùng scope `orders.read`.

## 5. Vì sao nên ưu tiên token có một audience hẹp?

Về mặt mô hình, một token có thể được dùng cho nhiều resource khi AS và RS hỗ trợ. Tuy nhiên, **cấp token cho nhiều audience làm tăng phạm vi ảnh hưởng** nếu token bị lộ hoặc được chuyển tiếp nhầm.

Ví dụ:

| Token được cấp | Nơi có thể chấp nhận theo audience | Nếu token bị lấy cắp |
| --- | --- | --- |
| `aud=orders-api` | Chỉ `orders-api`, nếu các kiểm tra khác đều đạt | Kẻ tấn công chỉ thử khai thác tại API được chỉ định. |
| `aud=billing-api` | Chỉ `billing-api` | Không thể dùng trực tiếp cho `orders-api` nếu RS thực thi đúng. |
| `aud=["orders-api","billing-api"]` | Cả hai API, nếu từng API chấp nhận và scope/quyền cho phép | Phạm vi lạm dụng có thể rộng hơn, cần đánh giá rủi ro kỹ hơn. |

Do đó:

- Với mỗi API, nên xem xét **một access token audience hẹp và scope tối thiểu**, nhất là hệ thống có ranh giới tin cậy khác nhau.
- Không phát token đa audience chỉ để giảm số lần client xin token hoặc để tiện chuyển tiếp giữa các service.
- Nếu client cần gọi nhiều API, có thể xin **các token riêng** cho từng resource theo chính sách AS.
- Khi service A cần gọi service B, có thể dùng **OAuth 2.0 Token Exchange (RFC 8693)** nếu AS hỗ trợ, để đổi token nguồn thành token mới có audience phù hợp, scope giới hạn và thời hạn ngắn; không mặc định chuyển tiếp nguyên bearer token của A sang B.

### Minh họa token exchange khi gọi các service liên tiếp

```mermaid
sequenceDiagram
    autonumber
    participant Client
    participant A as orders-api
    participant AS as Authorization Server
    participant B as billing-api
    Client->>A: Bearer token, audience=orders-api
    A->>A: Xác minh token và quyền
    A->>AS: Token exchange được xác thực, xin audience=billing-api
    AS->>AS: Kiểm tra chính sách delegation, scope, target
    AS-->>A: Token mới dành cho billing-api
    A->>B: Bearer token mới, audience=billing-api
    B->>B: Xác minh token, audience, scope, quyền
    B-->>A: Kết quả
    A-->>Client: Kết quả phù hợp
```

Token exchange chỉ là **một tùy chọn kiến trúc**, không phải hành vi tự động của access token. AS phải xác thực bên thực hiện exchange và kiểm tra quyền ủy quyền/chuyển tiếp; token mới không được mang phạm vi quyền vượt quá chính sách cho phép.

## 6. Ánh xạ scope sang audience: hai điều kiện tách biệt

Giả sử AS nhận yêu cầu `scope=orders.read invoices.read` nhưng `resource=https://orders.example.test/`. AS không nên phát token dành cho `orders-api` đồng thời chứa quyền `invoices.read` chỉ vì client gửi hai scope, trừ khi chính sách cho phép và ý nghĩa các scope tại resource được xác định rõ.

Một ma trận chính sách đơn giản:

| Client | Resource được phép | Scope được phép tại resource |
| --- | --- | --- |
| `sales-portal` | `orders-api` | `orders.read`, `orders.write` |
| `sales-portal` | `billing-api` | `invoices.read` |
| `ops-daemon` | `orders-api` | `orders.read` |
| `ops-daemon` | `billing-api` | Không được cấp |

Với ma trận trên:

1. `sales-portal` xin `orders.read` cho `orders-api`: **có thể chấp thuận** nếu grant và các điều kiện khác hợp lệ.
2. `sales-portal` xin `invoices.write` cho `billing-api`: **từ chối hoặc giới hạn** theo chính sách, vì client chưa được cấp quyền ghi hóa đơn.
3. `ops-daemon` xin bất kỳ scope nào cho `billing-api`: **từ chối audience**, không mặc định chuyển sang `orders-api` rồi phát token khiến client hiểu nhầm.
4. `sales-portal` xin cả `orders.read` và `invoices.read` nhưng chỉ một resource: AS phải áp dụng hợp đồng scope/resource rõ ràng, không âm thầm phát token rộng ngoài ý định.

Nếu scope đã được cấp khác với scope yêu cầu, AS phải phản ánh scope thực tế trong token response theo quy tắc của OAuth. **Client không được giả định** rằng mọi scope nó yêu cầu đã được cấp chỉ vì token endpoint trả `200`.

## 7. Quy trình cấp opaque access token với audience được ràng buộc

Với opaque token, AS cần lưu audience trong metadata tại thời điểm phát hành để introspection sau này đưa ra quyết định nhất quán.

```text
1. Nhận grant, client và resource (nếu có).
2. Xác thực client nếu cần; kiểm tra grant, consent, PKCE/refresh binding...
3. Ánh xạ resource đã đăng ký thành audience chuẩn của hệ thống.
4. Kiểm tra client được phép nhận token cho audience đó.
5. Kiểm tra và tính tập scope thực sự hợp lệ tại audience.
6. Chọn subject, TTL, chính sách thu hồi, binding, giới hạn audience.
7. Sinh opaque bearer token không đoán được bằng CSPRNG.
8. Lưu fingerprint/token handle cùng audience, scope, subject,
   client_id, issued_at, expires_at, revoked_at và các ràng buộc.
9. Chỉ sau khi lưu thành công, trả access_token và metadata cần thiết.
```

Mã giả nhằm làm rõ **audience là kết quả của policy trước khi sinh token**, không phải một chuỗi client tự khai rồi AS tin ngay:

```python
def issue_access_token(request, authenticated_client, grant, policy, store):
    # Các hàm bên dưới biểu diễn cơ chế hệ thống, không phải thư viện OAuth.
    if not grant.is_valid_for(authenticated_client):
        raise OAuthError("invalid_grant")

    resource = policy.resolve_registered_resource(
        request.resource, authenticated_client, grant
    )
    if resource is None:
        raise OAuthError("invalid_target")  # khi giao thức/hỗ trợ cho phép

    audience = policy.audience_for(resource)
    if not policy.client_may_access(authenticated_client, audience, grant):
        raise OAuthError("invalid_target")

    granted_scopes = policy.approved_scopes(
        client=authenticated_client,
        grant=grant,
        audience=audience,
        requested_scopes=request.scope,
    )
    if not granted_scopes:
        raise OAuthError("invalid_scope")

    expires_at = policy.expiration_for(authenticated_client, audience, grant)
    token = secure_random_urlsafe_token()  # CSPRNG, ví dụ >= 256 bit entropy
    token_fingerprint = protected_hmac_lookup_key(token)

    store.insert_atomically({
        "lookup_key": token_fingerprint,
        "audience": audience,
        "scopes": granted_scopes,
        "client_id": authenticated_client.id,
        "subject": grant.subject,
        "expires_at": expires_at,
        "revoked_at": None,
    })
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": policy.remaining_seconds(expires_at),
        "scope": " ".join(sorted(granted_scopes)),
    }
```

Đây là **mã giả**, chưa có đầy đủ xử lý đồng thời, lưu grant một lần, xác thực endpoint, refresh token, auditing hoặc lỗi lưu trữ. Giá trị `secure_random_urlsafe_token()` phải dùng CSPRNG thực sự; tránh token có thể đoán. Nếu ghi bản ghi thất bại, AS phải trả lỗi và **không trả một token mà introspection không thể xác minh**. Secret dùng cho HMAC fingerprint phải được bảo vệ độc lập với database và không xuất hiện trong log.

Với **Client Credentials**, `grant.subject` có thể biểu diễn service/client theo hợp đồng; đừng gán bừa một người dùng vào token. Với **Authorization Code + PKCE**, AS còn phải ràng buộc token với scope, resource và chủ thể đã được phê duyệt trong giao dịch ủy quyền. Khi **refresh**, AS không được cho phép đổi sang audience hoàn toàn mới ngoài ràng buộc của grant/token và chính sách AS.

## 8. Khi nhiều audience được cấp, cần bổ sung kiểm soát gì?

Có những ứng dụng cần một token chấp nhận ở nhiều resource. Nếu AS cho phép cấp **multi-audience token**, phải quyết định rõ:

- Từng audience có cùng **issuer và mô hình tin cậy** không? Nếu một audience thuộc bên thứ ba hoặc mức tin cậy thấp, bearer token đa audience có thể gây rủi ro chuyển tiếp token.
- Tập scope áp dụng như thế nào đối với mỗi resource? Một chuỗi `scope` phẳng dễ gây nhầm lẫn nếu các API định nghĩa scope khác nhau.
- Mỗi RS có kiểm tra **chính audience của mình** trong tập `aud`, cùng những scope nó công nhận không?
- Việc thu hồi do sự cố ở một API có cần vô hiệu hóa token ở tất cả resource liên quan không? Nếu token dùng chung, ranh giới thu hồi cũng dùng chung.
- Token có bị gửi qua log, proxy, mạng nội bộ hoặc service ít tin cậy hơn trong lúc chuyển tiếp không?

Ở những hệ thống có chính sách khác nhau theo API, lựa chọn **token riêng theo audience** thường dễ kiểm toán và giới hạn ảnh hưởng hơn. Multi-audience chỉ nên dùng khi đã có thiết kế rõ ràng và được AS/RS cùng hỗ trợ.

## 9. RS xác minh audience của opaque token qua introspection

AS cấp audience, nhưng **RS phải thực thi audience**. Với opaque token, RS có thể thực hiện introspection theo **RFC 7662** qua endpoint đã bảo vệ và xác thực.

Ví dụ `orders-api` introspect một token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_R8cT6pV2&token_type_hint=access_token
```

`Basic` chỉ minh họa một cách xác thực RS; AS có thể yêu cầu phương thức khác. Kênh introspection cần TLS, và RS không gửi token thô vào log. Một phản hồi minh họa:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1924992000
}
```

Trong RFC 7662, **`active` là trường cốt lõi**; `aud` và nhiều thuộc tính khác là tùy chọn theo đặc tả. Đối với API yêu cầu ràng buộc audience, **hợp đồng AS–RS phải đảm bảo RS nhận được audience đáng tin cậy**, hoặc một cơ chế tương đương để giới hạn token đúng resource. Nếu metadata thiếu điều kiện bắt buộc, RS phải từ chối; không được mặc định “audience trống tức là mọi API”.

Quy trình tại `orders-api`:

1. Nhận `Authorization: Bearer <token>` qua HTTPS, trích token theo quy định.
2. Lấy dữ liệu xác minh từ introspection được xác thực hoặc cache **còn hợp lệ**.
3. Kiểm tra `active: true`, thời hạn và các ràng buộc khác mà API yêu cầu.
4. Đối chiếu `aud` chính xác với định danh `orders-api` đã cấu hình; **từ chối token dành cho `billing-api`**.
5. Đối chiếu `scope` với method/route cần thiết và kiểm tra quyền người dùng/tenant trên bản ghi cụ thể.
6. Chỉ trả dữ liệu nếu mọi điều kiện đều đạt.

Nếu AS trả `active: false`, token không hoạt động và RS từ chối. Nếu AS **không trả lời**, đó là lỗi xác minh chưa hoàn tất, không phải lý do để cho phép truy cập.

### Ví dụ chính sách kiểm tra audience

```python
def intended_for_this_api(introspection, configured_audience):
    if introspection.get("active") is not True:
        return False
    aud = introspection.get("aud")
    if isinstance(aud, str):
        values = [aud]
    elif isinstance(aud, list) and all(isinstance(x, str) for x in aud):
        values = aud
    else:
        return False  # audience là dữ liệu bắt buộc của API này
    return configured_audience in values
```

Hàm này chỉ thể hiện **một điều kiện audience**, giả định dữ liệu introspection đến từ adapter đáng tin cậy. Không được dùng nó một mình để cấp quyền: RS vẫn phải kiểm tra scope, thời hạn, token binding nếu có và quyền đối tượng.

## 10. JWT access token: audience nằm trong claim `aud`

Khi AS phát hành **JWT access token**, `aud` thường được đưa vào payload đã ký và RS có thể đọc nó sau khi xác minh chữ ký. Ví dụ payload minh họa:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "sales-portal",
  "scope": "orders.read",
  "iat": 1924991000,
  "exp": 1924992000
}
```

Không được chỉ decode base64url rồi tin `aud`. RS phải:

- Chỉ chấp nhận **issuer, thuật toán và khóa xác minh** đã cấu hình; xác minh chữ ký đầy đủ.
- Kiểm tra loại token/profile áp dụng (ví dụ **RFC 9068**), `iss`, `aud`, `exp`, `nbf` nếu có và ràng buộc khác.
- So khớp audience theo định danh được đăng ký, không theo URL request hoặc `Host` do client gửi.
- Kiểm tra scope và quyền trên đối tượng, tenant, subject và chính sách nghiệp vụ.

Sự khác biệt: với opaque token, AS có thể thay đổi trạng thái token và trả `active: false` khi introspection; với JWT chỉ xác minh cục bộ, chữ ký hợp lệ không phản ánh việc thu hồi sau phát hành. Nếu yêu cầu thu hồi nhanh, hệ thống JWT cần cơ chế trực tuyến hoặc danh sách chặn bổ sung. **Audience là điều kiện bắt buộc ở cả hai mô hình**, không phụ thuộc lựa chọn định dạng.

## 11. Audience và vòng đời token: hết hạn, thu hồi, refresh

Audience được cấp là một phần của **ngữ cảnh ủy quyền** trong vòng đời token:

| Sự kiện | Hành vi nên có |
| --- | --- |
| Cấp token lần đầu | Chọn audience dựa trên grant, client, resource được hỗ trợ và chính sách. |
| Gọi API | RS kiểm tra audience trước khi xử lý scope và quyền nghiệp vụ. |
| Refresh access token | AS kiểm tra refresh token và chính sách, chỉ cấp audience được ủy quyền; không tự tăng target/quyền. |
| Đổi token cho API khác | Dùng grant phù hợp hoặc token exchange được AS hỗ trợ và cho phép, cấp token mới đúng audience. |
| Thu hồi hoặc hết hạn | Token không được chấp nhận ở bất kỳ audience nào đã được cấp, theo cơ chế xác minh và giới hạn cache. |
| Quyền ở một tenant/resource thay đổi | AS/RS phải cập nhật quyết định quyền hoặc trạng thái token theo chính sách, kể cả khi audience vẫn đúng. |

Giả sử token `T1` được cấp cho `orders-api` và còn hạn 15 phút. Sau 3 phút, AS thu hồi `T1`. Từ thời điểm đó, introspection mới có thể trả `active: false`, nhưng RS dùng cache `active: true` trong thời gian ngắn có thể vẫn chấp nhận token cho đến khi cache hết hạn. **Audience đúng không làm mất yêu cầu kiểm tra trạng thái thu hồi**.

Nếu scope hoặc audience bị thay đổi do điều chỉnh quyền, việc chỉnh metadata đã lưu không mặc nhiên bảo đảm mọi RS nhận biết tức thời khi còn cache. Hệ thống cần một **SLO về độ trễ vô hiệu hóa** và thiết kế TTL/cache invalidation tương ứng.

## 12. Caching introspection và lỗi AS không được làm bỏ qua audience

RS thường cache kết quả introspection để giảm độ trễ và tải AS. Cache chỉ hợp lệ nếu nguồn metadata đã tin cậy, TTL nằm trong chính sách và đúng ngữ cảnh xác minh.

- **Khóa cache** nên gắn với token fingerprint/handle cùng issuer/AS và ngữ cảnh cần thiết; không để lẫn kết quả giữa `orders-api` và `billing-api` nếu chính sách của AS khác nhau theo bên introspect.
- **TTL** không được vượt thời gian hiệu lực còn lại được xác nhận; nếu không có `exp`, phải có giới hạn TTL và hợp đồng hiệu lực rõ ràng.
- **Kết quả cache** vẫn phải đi qua kiểm tra audience, scope, quyền nghiệp vụ phù hợp request hiện tại.
- **Revocation** có thể có độ trễ tối đa tương ứng TTL cache hoặc cơ chế invalidation thực tế.
- **Timeout/lỗi AS** khi không có cache hợp lệ nghĩa là chưa thể xác minh token; không biến lỗi phụ thuộc thành “token có audience hợp lệ”.

| Kết quả xác minh | Ý nghĩa | Hành vi của RS |
| --- | --- | --- |
| `active: true`, audience đúng, scope/quyền đủ | Các điều kiện đã kiểm tra đều thỏa mãn | Có thể cho phép xử lý. |
| `active: true`, audience khác | Token không được cấp cho RS này | Từ chối, thường `401 invalid_token`. |
| `active: true`, audience đúng nhưng scope thiếu | Token không đủ quyền hành động | Từ chối, thường `403 insufficient_scope`. |
| `active: false` | Token không hoạt động | Từ chối, thường `401 invalid_token`. |
| Timeout introspection, không có cache còn hạn | Chưa xác minh được | Không cho truy cập; có thể trả `503` theo chính sách API. |
| Audience metadata thiếu trong hợp đồng bắt buộc | Không có bằng chứng token dành cho RS này | Từ chối, không mặc định cho phép. |

Về vận hành, sử dụng timeout có giới hạn, retry/backoff thích hợp, circuit breaker, metric độ trễ và tỉ lệ lỗi AS. Không ghi bearer token thô vào metric, cache key dễ quan sát hay trace.

## 13. Những lỗi cấp audience thường gặp

| Lỗi tại AS hoặc RS | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| AS sao chép `resource` client gửi mà không kiểm tra | Client có thể xin token cho tài nguyên không được phép. | Map resource qua registry và chính sách client/grant. |
| AS mặc định audience “mọi API” khi client bỏ qua resource | Token có phạm vi quá rộng, dễ lạm dụng. | Audience mặc định hẹp, rõ ràng hoặc bắt buộc chỉ định resource. |
| AS cấp `aud` đúng nhưng scope không tương ứng | Token có quyền khó hiểu, có thể bị RS diễn giải sai. | Ràng buộc scope theo resource và chính sách chung. |
| API chỉ kiểm tra `scope`, bỏ qua audience | Token dành cho API khác có thể bị chấp nhận. | Kiểm tra đúng audience từ metadata đã xác minh. |
| API dùng so khớp substring của `aud` | Dễ nhầm các hostname/định danh tương tự. | So khớp chính xác từng audience. |
| Dùng `client_id` làm audience mọi access token | Nhầm API nhận token với ứng dụng được cấp token. | Phân biệt rõ client ID, resource và audience. |
| Gateway chuyển bearer token xuống mọi microservice | Mở rộng phạm vi chấp nhận và làm lộ token. | Cấp token riêng hoặc exchange sang audience đích. |
| Dùng access token cho `orders-api` tại `billing-api` sau refresh | Quyền bị nhầm giữa hai API. | Refresh đúng ràng buộc hoặc xin token mới theo resource. |
| Cache không phân biệt issuer/RS | Dùng metadata từ ngữ cảnh tin cậy khác. | Ràng buộc cache key và tái kiểm tra audience. |
| Khi introspection lỗi, chấp nhận token theo hình thức chuỗi | Fail-open, bỏ qua ràng buộc audience. | Không cấp quyền khi không có xác minh hợp lệ. |

## 14. Bài toán thực tế: một ứng dụng gọi hai API

Ứng dụng `sales-portal` cần đọc đơn hàng và hóa đơn của cùng người dùng `user-123`.

**Thiết kế đề xuất:**

1. Client hoàn thành luồng OAuth phù hợp (ví dụ Authorization Code + PKCE), được cấp quyền tương ứng.
2. Client yêu cầu access token **T-orders** dành cho `orders-api`, scope `orders.read`; AS kiểm tra grant, audience, scope và cấp token.
3. Client yêu cầu access token **T-billing** dành cho `billing-api`, scope `invoices.read` theo cơ chế AS cho phép (grant hợp lệ, token exchange hoặc ủy quyền phù hợp); AS không sao chép quyền `orders.read` thành `invoices.read`.
4. Khi gọi `GET /orders/42`, client gửi **T-orders**. `orders-api` introspect, kiểm tra `aud=orders-api`, `scope=orders.read` và quyền trên đơn `42`.
5. Khi gọi `GET /invoices/77`, client gửi **T-billing**. `billing-api` xác minh `aud=billing-api`, `scope=invoices.read` và quyền đối với hóa đơn `77`.
6. Nếu client gửi nhầm T-orders cho billing-api, billing-api **từ chối ngay do sai audience**; không thử tự đổi audience hoặc cấp quyền theo scope khác.

Trong một hệ thống sử dụng token đa audience, AS và RS có thể chọn phương án khác, nhưng cần phân tích rõ phạm vi lộ token, kiểm tra scope và ranh giới tin cậy. Sử dụng hai token audience hẹp là một giải pháp dễ lý giải và kiểm thử hơn khi API độc lập nhau.

### Ma trận kiểm thử audience

| Tình huống | Kỳ vọng |
| --- | --- |
| T-orders gọi `orders-api`, có `orders.read`, người dùng có quyền đọc đơn | Cho phép sau mọi kiểm tra. |
| T-orders gọi `billing-api` | Từ chối do sai audience. |
| T-billing gọi `orders-api` | Từ chối do sai audience. |
| Token có audience đúng nhưng thiếu scope | `403 insufficient_scope` theo policy. |
| Token có audience đúng và scope đúng nhưng user không thuộc tenant | Từ chối theo quyền tài nguyên. |
| Token bị thu hồi nhưng `aud` đúng | Từ chối khi RS nhận biết token không còn hoạt động. |
| Introspection không trả audience bắt buộc | Từ chối, không mặc định mọi API. |
| Introspection timeout, không có cache hợp lệ | Không cho truy cập; báo lỗi phụ thuộc xác minh. |
| Token gửi `aud=orders-api-v2` và RS mong `orders-api` | Từ chối, trừ khi alias đã được đăng ký rõ ràng. |
| Client xin `billing-api` nhưng không được AS cấp quyền | AS từ chối thay vì phát token audience rộng. |

## 15. Checklist khi thiết kế cấp audience

Trước khi đưa cơ chế phát hành token vào môi trường thật, hãy xác nhận:

- AS có danh sách resource/audience được quản trị, có kiểm tra client được phép xin resource nào không?
- Khi không có `resource`, hệ thống có quy tắc audience mặc định rõ ràng và an toàn không?
- Grant, consent, scope, audience và client có được kiểm tra như **các điều kiện đồng thời** trước khi phát hành token không?
- Opaque token có lưu audience cùng scope, subject, thời hạn và trạng thái để introspection trả thông tin đáng tin cậy không?
- Introspection có bảo vệ endpoint và chỉ công bố metadata cần thiết cho RS được cấp quyền không?
- Mỗi RS có kiểm tra `aud` **chính xác**, trước khi kiểm tra scope và quyền trên bản ghi không?
- Có ngăn client dùng token dành cho service A gọi service B hoặc gửi token qua trust boundary khác không?
- Việc dùng token đa audience, token exchange hay refresh có giới hạn quyền và audience rõ ràng không?
- Cache introspection, thu hồi và sự cố AS có chính sách **không cấp quyền khi thiếu bằng chứng xác minh** không?
- Các negative test có bao gồm sai audience, sai scope, sai tenant, token hết hạn, token bị thu hồi và lỗi AS không?

**Điểm cần nhớ:** audience là **quyết định của Authorization Server tại thời điểm cấp access token** và **điều kiện bắt buộc được Resource Server thực thi khi nhận token**. Với opaque access token, AS ghi nhận audience và RS xác minh qua introspection đáng tin cậy; với JWT access token, RS xác minh claim `aud` sau khi kiểm tra chữ ký. Scope, audience, trạng thái token và quyền trên đối tượng là các điều kiện riêng biệt, phải được thiết kế và kiểm tra nhất quán để tránh dùng token sai đích.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7519 (JSON Web Token); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
