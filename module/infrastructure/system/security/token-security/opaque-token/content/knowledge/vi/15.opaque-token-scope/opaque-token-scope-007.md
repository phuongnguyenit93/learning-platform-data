# Scope dạng write

## 1. Scope dạng write là gì?

Trong OAuth 2.0, **scope** là cơ chế biểu diễn phạm vi truy cập được cấp cho một **access token**. Một scope có tên như `orders.write` thường được hệ thống dùng để biểu thị **khả năng thực hiện các thao tác thay đổi dữ liệu đơn hàng** tại một Resource Server (RS), chẳng hạn tạo, cập nhật hoặc xóa nếu chính sách API định nghĩa như vậy.

Tuy nhiên, **OAuth 2.0 không định nghĩa sẵn một scope chuẩn tên `write`, `orders.write` hay quy tắc rằng “write cho phép tất cả thao tác ghi”**. Tên, ý nghĩa và phạm vi của mỗi scope là **hợp đồng do Authorization Server (AS), Resource Server và client thống nhất**.

Ví dụ một hệ thống bán hàng quy định:

~~~text
orders.read   = đọc những đơn hàng mà caller được phép xem
orders.write  = tạo hoặc cập nhật những đơn hàng caller được phép sửa
orders.cancel = hủy đơn hàng theo chính sách riêng
~~~

Theo hợp đồng này, token chứa `orders.write` **không mặc nhiên** được phép hủy đơn, đọc mọi đơn hay sửa đơn của người khác. RS còn phải kiểm tra endpoint, chủ thể, quyền trên tài nguyên, trạng thái đơn hàng và các giới hạn nghiệp vụ.

**Scope dạng write** vì vậy phải được hiểu là **một quyền đã được AS cấp ở mức thao tác**, không phải giấy phép bỏ qua kiểm soát quyền của API.

Bài thuộc chương **Scope** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Chúng ta sẽ xem cách AS cấp `write` scope cho **opaque access token**, cách RS nhận phạm vi quyền qua introspection, phân biệt với JWT, và cách xử lý audience, thời hạn, thu hồi, caching, khả năng chịu lỗi trong hệ thống ghi dữ liệu an toàn.

## 2. Write scope nằm ở đâu trong mô hình cấp quyền?

Một request thay đổi dữ liệu đi qua nhiều lớp kiểm tra:

| Lớp | Câu hỏi | Bên thực hiện |
| --- | --- | --- |
| **Client / grant** | Ứng dụng có được phép xin `orders.write` không? | Authorization Server |
| **Consent / policy** | Người dùng hoặc chính sách tổ chức có chấp thuận phạm vi ghi này không? | Authorization Server |
| **Token state** | Access token còn hoạt động, chưa hết hạn/thu hồi và đúng API không? | Resource Server, thường qua introspection tới AS |
| **Endpoint scope** | Endpoint yêu cầu `orders.write` và token có đúng scope này không? | Resource Server |
| **Quyền trên bản ghi** | Chủ thể được sửa **đơn hàng số 123** không? | Tầng nghiệp vụ/ACL của Resource Server |
| **Ràng buộc nghiệp vụ** | Đơn đã chốt, đã thanh toán hay vượt hạn mức sửa chưa? | Tầng nghiệp vụ/transaction của Resource Server |

Ví dụ:

~~~text
Token:
  active = true
  scope  = "orders.write"
  aud    = ["https://api.example.com/orders"]
  sub    = "user-42"

Request:
  PATCH /api/orders/123

Kiểm tra:
  1. Token hợp lệ và đúng audience?          Có
  2. Có scope orders.write?                  Có
  3. user-42 sở hữu/được phân quyền đơn 123? Không

Kết quả: TỪ CHỐI, dù scope write hợp lệ.
~~~

**Phạm vi quyền token khác quyền trên dữ liệu cụ thể.** Nếu RS chỉ so `orders.write` rồi cho phép sửa bất kỳ `/orders/{id}` nào, hệ thống có nguy cơ **Broken Object Level Authorization (BOLA)/IDOR**.

## 3. Read và write: không tự suy ra quyền bao hàm

Trong nhiều hệ thống, người thiết kế chọn cặp `read` và `write` vì dễ hiểu. Nhưng **không có quan hệ phân cấp mặc định trong OAuth 2.0**:

- `orders.read` không tự cho phép sửa.
- `orders.write` **không tự hàm ý** `orders.read`.
- `orders.write` cũng **không tự bao gồm** `orders.cancel`, `orders.refund` hay `orders.approve`.
- Một token mang cả `orders.read orders.write` chỉ có các quyền mà chính sách của API gán cho từng scope; không phải toàn quyền đối với mọi đơn.

| Scope trong token | GET yêu cầu `orders.read` | PATCH yêu cầu `orders.write` | POST /cancel yêu cầu `orders.cancel` |
| --- | --- | --- | --- |
| `orders.read` | Đạt kiểm tra scope | Không đạt | Không đạt |
| `orders.write` | **Không mặc định đạt** | Đạt kiểm tra scope | Không đạt |
| `orders.read orders.write` | Đạt | Đạt | Không đạt |
| `orders.write orders.cancel` | Không mặc định đạt | Đạt | Đạt |

Tất cả các ô “đạt” trong bảng chỉ nghĩa **vượt qua kiểm tra scope**. RS vẫn phải xác minh audience, thời hạn, quyền trên dữ liệu và điều kiện nghiệp vụ.

Nếu tổ chức muốn quy định “write bao gồm read”, đó là **chính sách mở rộng phải được viết và kiểm thử rõ ràng**, không được mặc định từ cái tên. Cách tách quyền đọc và quyền ghi giúp cấp **quyền tối thiểu** và dễ giải thích khi người dùng chỉ muốn cho một ứng dụng xem dữ liệu.

### Vì sao cần tách hành động nhạy cảm khỏi write chung?

Không phải mọi thao tác thay đổi dữ liệu có cùng mức rủi ro:

| Hành động | Scope gợi ý | Rủi ro đặc trưng |
| --- | --- | --- |
| Tạo đơn hàng | `orders.write` | Spam, đặt hàng giả, thay đổi dữ liệu |
| Chỉnh địa chỉ giao hàng | `orders.write` hoặc `orders.address.update` | Thay đổi đích giao hàng |
| Hủy đơn đã thanh toán | `orders.cancel` | Tác động dòng tiền, kho |
| Hoàn tiền | `payments.refund` | Tổn thất tài chính |
| Cấp quyền quản trị | `access.manage` | Leo thang đặc quyền |

Đây là **ví dụ thiết kế**, không phải danh mục scope do OAuth bắt buộc. Với hành động rủi ro cao, có thể yêu cầu **scope chuyên biệt, xác minh lại người dùng hoặc phê duyệt bổ sung** thay vì đưa tất cả vào `write`.

## 4. Quy tắc đặt tên và biểu diễn write scope

RFC 6749 $3.3 mô tả `scope` trong OAuth 2.0 dưới dạng **chuỗi gồm các scope phân tách bằng dấu cách**. Các giá trị scope **phân biệt chữ hoa/chữ thường**. Hệ thống có thể chọn các tên như:

~~~text
orders.write
orders.read
inventory.write
profile.update
payments.refund
~~~

Nguyên tắc đặt tên tốt:

1. **Gắn với tài nguyên/nghiệp vụ:** `orders.write` dễ phân biệt với `inventory.write` hơn một scope chung toàn hệ thống `write`.
2. **Nêu rõ hành vi:** các thao tác nguy hiểm có thể cần scope `orders.cancel`, `payments.refund` riêng.
3. **Định nghĩa bằng tài liệu:** endpoint nào cần scope nào, dữ liệu nào được sửa và điều kiện nghiệp vụ nào luôn áp dụng.
4. **Cẩn thận tương thích:** đổi tên hoặc ý nghĩa scope có thể khiến client cũ mất quyền hoặc token cũ được hiểu quá rộng.
5. **Không đặt PII vào scope:** tên scope không nên chứa username, email, số đơn hàng thật hoặc mã bí mật.

### So sánh scope theo token hoàn chỉnh

Không dùng phép tìm kiếm substring:

~~~text
# Sai: "orders.write" có thể bị lẫn trong chuỗi tên khác
if "orders.write" in raw_scope_string:
    allow_write()
~~~

Cách đúng theo ý tưởng:

~~~text
granted_scopes = parse_space_delimited_scope(introspection.scope)
if "orders.write" not in granted_scopes:
    deny_insufficient_scope()
~~~

Lưu ý `orders.Write` là **tên khác** với `orders.write`. Không âm thầm đổi chữ hoa/chữ thường hoặc suy ra `orders.*` nếu hợp đồng scope không định nghĩa wildcard đó.

## 5. Authorization Server quyết định có cấp write scope hay không

Client có thể **yêu cầu** `orders.write`, nhưng chỉ **Authorization Server** mới quyết định **granted scope** được đặt vào access token sau khi kiểm tra client, grant và chính sách.

Một số điều kiện:

| Nguồn giới hạn | Ví dụ | Quyết định của AS |
| --- | --- | --- |
| **Client Registry** | `shop-web` chỉ được xin `orders.read` và `orders.write` | Không được xin `payments.refund` |
| **Grant type** | `client_credentials` cho backend | Không tự biến thành quyền của người dùng |
| **Consent** | Người dùng chỉ đồng ý xem đơn | Không tự cấp `orders.write` |
| **User/tenant policy** | Tài khoản chỉ được phép đọc | Giới hạn hoặc từ chối quyền ghi |
| **Resource/audience** | Client xin token cho Orders API | Không tự cấp write scope cho Billing API |
| **Security policy** | Thao tác sửa nhạy cảm cần điều kiện bổ sung | Yêu cầu bước kiểm tra bổ sung hoặc từ chối |

Mô hình tư duy:

~~~text
requested = {"orders.read", "orders.write"}
client_allowed = {"orders.read", "orders.write"}
owner_approved = {"orders.read"}
policy_allowed = {"orders.read"}
resource_allowed = {"orders.read", "orders.write"}

candidate = intersection(
    requested,
    client_allowed,
    owner_approved,
    policy_allowed,
    resource_allowed
)
# candidate = {"orders.read"}
~~~

Phép giao chỉ là **minh họa**, không phải thuật toán OAuth bắt buộc. AS còn phải kiểm tra ràng buộc phụ thuộc giữa scope, quy tắc consent, loại grant và chính sách quyền đặc biệt. Khi không thể cấp một tập quyền an toàn, **từ chối yêu cầu** có thể thích hợp hơn cấp một tập con.

Theo RFC 6749, **AS có thể bỏ toàn bộ hoặc một phần scope được yêu cầu** theo chính sách/ủy quyền. Nếu **scope được cấp khác scope yêu cầu**, token response **phải thông báo `scope` được cấp thực tế**.

## 6. Luồng Authorization Code + PKCE xin write scope

Một public client có người dùng có thể xin quyền đọc và sửa đơn qua **Authorization Code + PKCE**:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Shop Web (OAuth client)
    participant AS as Authorization Server
    participant ST as Token Store
    participant RS as Orders API
    C->>C: Sinh state, code_verifier, code_challenge
    C->>AS: /authorize + scope=orders.read orders.write + PKCE
    AS->>U: Xác thực và xin consent khi cần
    U-->>AS: Chỉ đồng ý orders.read
    AS->>AS: Tính granted scope theo client/grant/policy
    AS-->>C: Authorization code (qua redirect URI hợp lệ)
    C->>AS: /token + code + code_verifier
    AS->>ST: Lưu opaque token với scope=orders.read, aud, exp
    AS-->>C: Opaque access token + scope=orders.read
    C->>RS: GET /api/orders + Bearer token
    RS->>AS: Introspection token
    AS-->>RS: active=true, scope=orders.read, aud=Orders
    RS-->>C: Cho phép đọc theo ACL; không cho sửa
~~~

Yêu cầu ủy quyền minh họa, xuống dòng để dễ đọc (thực tế là một URL được mã hóa đúng):

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=shop-web
  &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
  &scope=orders.read%20orders.write
  &state=<random-state>
  &code_challenge=<s256-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

AS kiểm tra redirect URI, code, client binding, PKCE, grant, consent và chính sách. Với **confidential client**, PKCE không thay cho client authentication nếu AS yêu cầu. Với **public client**, không coi `client_id` hay client secret nhúng trong browser/mobile là bằng chứng giữ bí mật.

Token response sau khi AS chỉ cấp quyền đọc:

~~~json
{
  "access_token": "ot_Jn2...illustrative-random-handle",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Vì phạm vi cấp **khác** `orders.read orders.write` được yêu cầu, AS phải trả `scope: "orders.read"` theo RFC 6749. Client phải **tắt chức năng sửa** hoặc xử lý yêu cầu cấp thêm quyền; nó không được coi token có quyền ghi chỉ vì trước đó đã gửi scope write.

**Việc ẩn nút sửa trên giao diện chỉ hỗ trợ trải nghiệm.** Orders API vẫn phải kiểm tra token và scope cho mỗi request thay đổi dữ liệu.

## 7. Client Credentials và write scope cho dịch vụ

Một dịch vụ backend có thể xin token qua `client_credentials` để đồng bộ đơn hàng. Trong grant này, AS thường xác thực **confidential client** và cấp quyền cho chính client/dịch vụ, **không có bước người dùng cuối đồng ý trực tiếp ở mỗi request**.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-service-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.write
~~~

AS phải xác minh:

- Client thực sự là backend `warehouse-sync` đã đăng ký và có quyền dùng grant này.
- Scope `inventory.write` được phép cho dịch vụ và cho **resource/audience** tương ứng.
- Thời hạn token, hạn mức, ràng buộc bên gửi và chính sách môi trường đúng yêu cầu.

Phản hồi ví dụ:

~~~json
{
  "access_token": "ot_D4p...illustrative-service-token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.write"
}
~~~

Nếu dịch vụ xin `orders.write` ngoài quyền được đăng ký, AS không được cấp chỉ vì client authentication thành công. Nó có thể **từ chối `invalid_scope`** hoặc thu hẹp phạm vi theo hợp đồng partial grant.

Ở RS, token này có thể đại diện cho **service principal** như `client_id=warehouse-sync`, không mặc định có `sub` là một người dùng. Nếu endpoint chỉ cho người dùng sửa đơn của mình, RS phải từ chối service principal không đáp ứng điều kiện đó dù nó mang một scope có tên tương tự.

## 8. Opaque token lưu write scope ở đâu?

Với **opaque reference access token**, chuỗi token thường chỉ là một handle khó đoán. AS lưu hoặc tra được metadata và trạng thái tương ứng, gồm **scope thực sự đã cấp**.

Ví dụ mô hình Token Store:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[lookup_key] = {
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-145",
    granted_scopes: ["orders.read", "orders.write"],
    audiences: ["https://api.example.com/orders"],
    issued_at: now,
    expires_at: now + 600 seconds,
    revoked_at: null
}
~~~

Đây là **mô hình tham khảo**, không phải định dạng token hay schema bắt buộc của OAuth. Sử dụng CSPRNG để tạo handle entropy cao giúp chống đoán token; dùng HMAC làm chỉ mục có thể giảm việc lưu raw Bearer token trong kho. Cần bảo vệ khóa HMAC, dữ liệu trạng thái và kiểm soát quyền truy cập Token Store.

Điểm quan trọng:

1. **Chỉ ghi `granted_scopes`** vào bản ghi quyền của token; không nhầm `requested_scopes` với quyền được cấp.
2. Scope write phải gắn với **client/grant/audience** phù hợp.
3. Thời hạn ngắn, cơ chế thu hồi và trạng thái client/grant cần được áp dụng khi introspect.
4. Một token đã bị thu hồi **không thể được tái chấp nhận chỉ vì scope write vẫn còn trong bản ghi**.
5. Không đưa scope hoặc user ID vào chuỗi opaque theo cách làm token dễ đoán chỉ để RS tự đọc.

## 9. Introspection: Resource Server xác nhận write scope như thế nào?

Khi client gửi opaque token, RS phải xác minh với AS hoặc một cơ chế trạng thái tin cậy đã được thỏa thuận. RFC 7662 định nghĩa **Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**RS gọi introspection bằng danh tính được phép riêng** qua HTTPS; không lấy URL AS từ token hoặc request chưa xác minh. `token_type_hint` là gợi ý tùy chọn, không chứng minh token hợp lệ.

Ví dụ phản hồi:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

Trong RFC 7662:

- `active` là **Boolean bắt buộc** trong phản hồi introspection thành công.
- `scope` là **chuỗi** chứa các giá trị scope phân cách bằng dấu cách; không mặc định là một mảng.
- `aud` có thể là chuỗi hoặc mảng; `iss` là chuỗi; `exp` là Unix timestamp tính bằng giây nếu được cung cấp.
- Trừ `active`, các trường trên là **tùy chọn theo RFC**. Nếu RS cần `scope`, `aud`, `iss` hoặc `exp`, hãy đưa chúng vào **hợp đồng AS–RS** hoặc áp dụng cơ chế ràng buộc tin cậy tương đương.

Nếu token không hoạt động, AS có thể trả:

~~~json
{"active": false}
~~~

**HTTP 200 kèm `active: false` vẫn có nghĩa token không được chấp nhận.** Còn HTTP 5xx, timeout hoặc credential introspection sai là **sự cố xác minh**, không phải bằng chứng `active: true`.

**Không dùng scope do client gửi** trong header `X-Scope`, form body hay token text để thay cho scope do AS trả. RS nên ánh xạ các scope đã được xác minh thành authorities rồi áp dụng chính sách endpoint.

## 10. Resource Server kiểm tra write scope và quyền dữ liệu

Một request ghi có thể được chấp nhận **chỉ khi tất cả điều kiện bắt buộc cùng đúng**:

~~~mermaid
flowchart TD
    REQ[HTTP POST / PATCH / PUT / DELETE + Bearer] --> T{Token được xác minh?}
    T -->|Không hợp lệ| R401[401 invalid_token]
    T -->|AS lỗi và không có cache hợp lệ| R503[503 / lỗi hạ tầng, fail closed]
    T -->|Có| A{Đúng issuer, audience, thời hạn?}
    A -->|Không| R401
    A -->|Có| S{Có required write scope?}
    S -->|Không| R403[403 insufficient_scope]
    S -->|Có| O{Có quyền sửa đối tượng?}
    O -->|Không| R403
    O -->|Có| B{Đạt trạng thái và quy tắc nghiệp vụ?}
    B -->|Không| R409[409 hoặc lỗi nghiệp vụ phù hợp]
    B -->|Có| W[Thực hiện thay đổi trong transaction]
~~~

Ví dụ:

~~~text
PATCH /api/orders/123

expected_issuer   = "https://auth.example.com"
expected_audience = "https://api.example.com/orders"
required_scope    = "orders.write"

verified = introspect_or_use_fresh_trusted_cache(token)
if verified is unavailable:
    return 503
if verified.active is not Boolean true:
    return 401
if not issuer_audience_exp_and_sender_policy_valid(verified):
    return 401

granted_scopes = parse_exact_scopes(verified.scope)
if required_scope not in granted_scopes:
    return 403

caller = map_verified_subject_or_service_principal(verified)
order = load_order_for_authorization(order_id)
if not may_modify_order(caller, order):
    return 403
if not allowed_state_transition(order, requested_change):
    return 409

apply_allowlisted_fields_and_save_atomically(order, requested_change)
return 200
~~~

Đây là **mã giả**. Những hàm validation có thể lấy bằng chứng issuer/audience từ metadata hoặc hợp đồng caller-bound với AS, nhưng **không được bỏ qua điều kiện** khi hệ thống đòi hỏi chúng.

### Vì sao còn cần ACL sau khi có write scope?

Giả sử `user-42` có `orders.write` nhưng chỉ được sửa đơn của mình. Nếu attacker thay `PATCH /orders/123` thành `PATCH /orders/999`, scope **vẫn là write**, nhưng quyền trên đơn 999 có thể không tồn tại.

RS phải sử dụng **subject/client/tenant đã được xác minh** và dữ liệu nghiệp vụ để quyết định có cho phép sửa bản ghi hay không. Một cách khác là truy vấn luôn theo cả object ID và tenant/owner:

~~~sql
UPDATE orders
SET shipping_note = :validated_note
WHERE id = :order_id
  AND owner_user_id = :verified_user_id
  AND status = 'DRAFT';
~~~

Câu SQL chỉ minh họa điều kiện nghiệp vụ; hệ thống thực tế phải dùng **truy vấn tham số hóa**, transaction và kiểm tra số hàng cập nhật. Ở hệ thống đa tenant, cần thêm ràng buộc tenant và chính sách quyền đầy đủ. Không dùng `username` có thể đổi/trùng làm khóa ACL thay cho định danh tin cậy.

## 11. Gắn write scope với HTTP method và endpoint

Một API thường áp dụng quy ước HTTP:

| Endpoint ví dụ | Tác vụ | Scope gợi ý | Kiểm tra bổ sung |
| --- | --- | --- | --- |
| `GET /api/orders` | Liệt kê đơn | `orders.read` | Chỉ dữ liệu được phép xem |
| `GET /api/orders/{id}` | Xem đơn | `orders.read` | Chủ sở hữu/tenant/ACL |
| `POST /api/orders` | Tạo đơn | `orders.write` | Hạn mức tạo, trường cho phép, quy tắc khách hàng |
| `PUT /api/orders/{id}` | Thay toàn bộ representation theo contract | `orders.write` | Quyền sửa, validation toàn bộ, concurrency |
| `PATCH /api/orders/{id}` | Sửa một phần | `orders.write` | Allowlist field, ownership, trạng thái |
| `DELETE /api/orders/{id}` | Xóa nếu nghiệp vụ hỗ trợ | `orders.delete` hoặc `orders.write` theo contract | Quyền hủy/xóa, audit và ràng buộc dữ liệu |
| `POST /api/orders/{id}/cancel` | Hủy đơn | `orders.cancel` | Quyền hủy, trạng thái, hoàn tiền |

Đây là **bảng thiết kế gợi ý**, không phải bản ánh xạ HTTP method → scope do OAuth định nghĩa. Một `PUT` có thể bị cấm hoàn toàn; một `POST` có thể chỉ khởi tạo tác vụ không làm thay đổi tài nguyên cụ thể; và một lệnh `DELETE` có thể cần quyền nhạy cảm hơn write chung.

**Không chỉ dựa vào HTTP method để quyết định quyền.** Cần bảo vệ mọi đường dẫn dẫn đến side effect, bao gồm message consumer, scheduled job, batch endpoint, GraphQL mutation và WebSocket command nếu cùng thao tác ghi. Hành vi làm thay đổi trạng thái **không nên ẩn trong GET**; đó còn là vấn đề an toàn và ngữ nghĩa HTTP.

### Ví dụ tạo đơn qua Bearer token

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_v9...illustrative-token
Content-Type: application/json
Idempotency-Key: illustrative-request-811

{
  "product_id": "p-103",
  "quantity": 2
}
~~~

`Idempotency-Key` ở đây là **một cơ chế ứng dụng tùy triển khai**, không phải tham số bắt buộc của OAuth. Nó có thể giúp chống tạo trùng khi client retry; RS phải ràng buộc key với caller và request, có TTL/độ nhất quán phù hợp. **Idempotency không thay thế write scope hay kiểm tra quyền**.

Tránh nhận các trường như `owner_user_id`, `tenant_id`, `is_admin` hoặc `approved` từ body rồi ghi nguyên mà không kiểm soát. Dữ liệu xác định chủ sở hữu/tenant nên đến từ authentication và chính sách tin cậy; validate hoặc allowlist field để tránh **mass assignment**.

## 12. Ví dụ Spring Security: bảo vệ write endpoint

Trong Spring Boot/Spring Security, Resource Server có thể được cấu hình để dùng **opaque token introspection**. Ví dụ `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Thông tin xác thực introspection thuộc **backend Resource Server**, lấy từ secret manager hoặc cấu hình runtime an toàn. **Không hardcode hoặc đưa vào JavaScript công khai**. Ví dụ này giả định AS hỗ trợ HTTP Basic; nếu cần mTLS hoặc `private_key_jwt`, RS phải cấu hình introspector/HTTP client phù hợp.

Với cách ánh xạ thông thường, scope `orders.write` từ introspection được chuyển thành `GrantedAuthority("SCOPE_orders.write")`. Một cấu hình minh họa:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.PUT, "/api/orders/*")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.DELETE, "/api/orders/*")
                .hasAuthority("SCOPE_orders.delete")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("SCOPE_orders.cancel")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Đây là **ví dụ Spring Security Servlet** với import/dependency cần có, không phải một ứng dụng biên dịch độc lập. Chính sách ví dụ tách `orders.delete` và `orders.cancel` khỏi `orders.write`. Hệ thống thật phải bảo vệ đầy đủ mọi route/method, kể cả API version khác, nested resources và những đường đi phát sinh side effect.

**Quan trọng:** Cấu hình scope trên **không tự chứng minh audience/issuer đã được xác minh**. Khi dùng opaque token, cần đảm bảo RS kiểm tra `active`, issuer, audience, thời hạn và ràng buộc sender theo hợp đồng AS–RS **trước khi authentication được chấp nhận**. Có thể dùng `OpaqueTokenIntrospector` tùy biến để thực hiện validation.

### Method security và quyền bản ghi

Ví dụ ở tầng service:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.write')")
@Transactional
public OrderDto updateOrder(String orderId, OrderPatch request,
                            VerifiedCaller caller) {
    Order order = orderRepository.findForUpdate(orderId)
        .orElseThrow(NotFoundException::new);

    authorizationPolicy.requireCanEdit(caller, order);
    orderRules.requireEditable(order);
    orderPatchPolicy.applyAllowedFields(order, request);

    return orderMapper.toDto(orderRepository.save(order));
}
~~~

Đoạn code mang tính minh họa: `VerifiedCaller` phải được tạo từ principal đã xác minh, không phải đối tượng tự do client gửi vào. Cần chú ý proxy/method-security configuration và transaction để annotation thật sự được áp dụng, kiểm tra optimistic locking hoặc khóa phù hợp để xử lý ghi đồng thời.

Một method có `@PreAuthorize` kiểm tra scope **vẫn cần** `requireCanEdit`: nếu thiếu bước đó, người có `orders.write` có thể sửa đơn không thuộc quyền của mình.

## 13. Những rủi ro đặc biệt của write scope

**Write scope có mức tác động cao hơn quyền chỉ đọc ở nhiều hệ thống**, vì cho phép thay đổi trạng thái, gây mất dữ liệu, phát sinh giao dịch hoặc ảnh hưởng người khác. Không nên mặc định mọi write scope phải có chung TTL hay phương thức bảo vệ; mức kiểm soát cần dựa trên rủi ro nghiệp vụ.

| Nguy cơ | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Token bị đánh cắp** | Kẻ giữ Bearer token còn hạn sửa đơn | Scope tối thiểu, audience cụ thể, TTL phù hợp, phát hiện bất thường, sender constraint nếu hỗ trợ |
| **Scope bị cấp quá rộng** | Ứng dụng xem đơn lại được cấp `orders.write` | Client Registry, consent, policy và kiểm tra granted scope |
| **BOLA/IDOR** | Thay path ID để sửa đơn người khác | ACL/ownership/tenant tại RS |
| **Mass assignment** | Gửi `approved=true` hoặc `owner_id` trong JSON | Chỉ cho phép những field cụ thể được sửa |
| **Replay/double write** | Retry tạo nhiều đơn/hóa đơn | Idempotency, transaction, kiểm soát replay nghiệp vụ |
| **CSRF trong ứng dụng dùng cookie/session** | Browser tự gửi cookie và thực hiện thao tác ghi | Cơ chế chống CSRF phù hợp với mô hình auth; Bearer header không tự giải quyết mọi tình huống |
| **Race condition** | Hai request đồng thời sửa cùng đối tượng | Locking/versioning, transaction và kiểm tra điều kiện tại thời điểm ghi |
| **Write scope dùng sai audience** | Token Orders bị dùng ở Payments | Kiểm tra audience chính xác |
| **Không thu hồi kịp** | Token đã revoke nhưng RS cache `active:true` | Cache TTL giới hạn, invalidation, giám sát độ trễ thu hồi |
| **Lạm dụng quyền ghi hợp lệ** | Client ghi hàng nghìn đơn giả | Rate limit, quota, audit, fraud detection |

Mặc dù opaque token không tiết lộ trực tiếp các claim trong chuỗi, **nó vẫn là Bearer credential nếu được phát hành dưới kiểu Bearer**: ai lấy được token còn hiệu lực có thể cố dùng quyền ghi. Vì thế cần bảo vệ token trên đường truyền và trong bộ nhớ/log, không chỉ dựa vào tính “opaque”.

### Sender-constrained token

Khi yêu cầu bảo mật cao và hệ sinh thái hỗ trợ, có thể cân nhắc:

- **mTLS certificate-bound access token** theo RFC 8705.
- **DPoP-bound access token** theo RFC 9449.

Những cơ chế này có thể giảm khả năng tái sử dụng token bị lộ bởi bên không nắm khóa/chứng chỉ. Nhưng **không thay thế kiểm tra scope, audience, quyền bản ghi hoặc chính sách ghi**. Chúng cũng không tự làm mọi token an toàn nếu private key và token bị đánh cắp cùng nhau.

## 14. Ghi audit mà không làm lộ credential

Các hành động write thường cần khả năng truy vết: ai yêu cầu, từ client nào, đối tượng gì, kết quả và lý do từ chối. Hệ thống có thể ghi một sự kiện:

~~~json
{
  "event": "order.update.denied",
  "request_id": "req-202",
  "resource": "orders",
  "operation": "update",
  "reason_code": "NOT_RESOURCE_OWNER",
  "client_id": "shop-web",
  "timestamp": "2026-12-05T02:00:00Z"
}
~~~

Dữ liệu trên chỉ minh họa. Với dữ liệu nhạy cảm, danh tính/resource ID trong log phải được tối thiểu hóa, phân quyền người đọc và tuân thủ thời hạn lưu. Đặc biệt:

- **Không ghi nguyên `Authorization: Bearer ...`** hoặc refresh token.
- Không log client secret, khóa ký, khóa HMAC hay nguyên response introspection có dữ liệu cá nhân.
- Không dùng toàn bộ access token làm nhãn metrics, vì tăng cardinality và rò rỉ credential.
- Nếu cần liên kết sự kiện theo token, dùng fingerprint an toàn có khóa và giới hạn vòng đời theo thiết kế.
- Audit chỉ phản ánh request/decision thực tế; không xem việc có `orders.write` là đủ chứng minh thao tác đã được phép trên bản ghi.

## 15. Thời hạn, thu hồi và caching đối với write scope

Một token có quyền ghi **không còn sử dụng được** nếu đã hết hạn hoặc bị thu hồi, bất kể chuỗi scope còn tồn tại trong dữ liệu cũ.

~~~mermaid
stateDiagram-v2
    [*] --> Active: Cấp token với scope write
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi
    Active --> Disabled: Grant/client không còn hợp lệ
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

Khi AS đánh dấu token revoked, introspection mới qua nguồn trạng thái nhất quán phải phản ánh `active:false`. Tuy nhiên, nếu RS đang cache `active:true`, RS **có thể tiếp tục chấp nhận token đến hết TTL cache hợp lệ**. Do đó yêu cầu “thu hồi write trong 5 giây” phải tính cả TTL, replication lag và propagation, không thể chỉ dựa vào thời điểm AS ghi `revoked_at`.

### Cache introspection như thế nào?

Ví dụ chính sách RS cho token có scope ghi:

~~~text
max_positive_cache_ttl = 15 seconds
clock_safety_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(
        max_positive_cache_ttl,
        exp - now - clock_safety_margin
    ))
else:
    ttl = short_ttl_by_explicit_contract_or_zero

cache_key = (
    trusted_issuer,
    introspection_caller_id,
    expected_audience,
    HMAC_SHA256(local_cache_key, opaque_token)
)
~~~

Nếu token còn **10 giây** trước `exp`, TTL tối đa theo ví dụ là **8 giây**, không phải 15 giây. Đây là **tham số chính sách minh họa**, không phải TTL do OAuth 2.0 yêu cầu.

Nguyên tắc:

1. Không dùng kết quả cache quá `exp`, không kéo dài TTL ngầm khi AS mất kết nối.
2. Cache theo đúng **issuer/RS/audience/caller context**, nhất là khi AS giới hạn metadata theo caller.
3. Cache `active:false`, nếu có, phải ngắn và theo chính sách; **không biến timeout/HTTP 5xx thành kết quả `active:false`**.
4. Đo và công bố **cửa sổ chậm thu hồi**; với quyền ghi nhạy cảm có thể cần TTL ngắn hơn hoặc xác minh mới ở mỗi yêu cầu rủi ro cao.
5. Cache token state **không tự cache quyền sở hữu đối tượng**; quyền dữ liệu có thể thay đổi độc lập.
6. Không cache hay log Bearer token nguyên bản ở hệ thống dễ bị truy cập.

### Write scope và refresh token

Khi refresh, client **không được tăng scope vượt quyền của grant gốc**. Nếu grant ban đầu chỉ có `orders.read`, client không thể xin thêm `orders.write` bằng cách đưa tham số đó vào refresh request.

AS phải kiểm tra client binding, trạng thái grant, quyền hiện tại và chính sách replay protection. Với public client, có thể cần **refresh token rotation** hoặc sender-constraining theo khuyến nghị bảo mật hiện đại. Nếu quyền ghi bị rút, AS phải áp dụng chính sách thu hồi/token mới phù hợp; không mặc định token cũ mất quyền ngay khi giao diện quản trị đổi cấu hình.

## 16. Xử lý lỗi write request cho đúng

Trong OAuth Bearer, cần phân biệt **token không hợp lệ**, **thiếu scope** và **lỗi hệ thống**:

| Tình huống | Kết luận | HTTP thường phù hợp |
| --- | --- | --- |
| Thiếu Bearer token trên endpoint yêu cầu xác thực | Chưa có credential | 401 + Bearer challenge |
| `active:false`, token hết hạn hoặc revoked | Token bị từ chối | 401 + `invalid_token` |
| `active:true` nhưng sai issuer/audience | Token không được chấp nhận tại API này | Thường 401 + `invalid_token` |
| Token hợp lệ nhưng không có `orders.write` | Thiếu quyền endpoint | 403 + `insufficient_scope` |
| Token đúng scope nhưng không sở hữu bản ghi | Thiếu quyền nghiệp vụ | 403 hoặc 404 theo chính sách |
| Token hợp lệ, đủ quyền nhưng sửa trạng thái không hợp lệ | Xung đột nghiệp vụ | Có thể 409 hoặc mã thích hợp |
| Introspection HTTP 5xx/timeout, cache không hợp lệ | Chưa thể xác minh | Fail closed; có thể 503 |
| Credential introspection của RS sai | Lỗi cấu hình RS–AS | Không tự kết luận token invalid; xử lý lỗi hạ tầng |

Ví dụ phản hồi khi token được xác minh nhưng thiếu write scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

Ví dụ khi token không hoạt động:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Chỉ tiết lộ mức thông tin phù hợp theo RFC 6750 và chính sách hệ thống. Không trả về trong error response rằng “token thuộc người dùng X” hoặc token được cấp scope nào ngoài nhu cầu. **HTTP 403 vì thiếu write scope khác với lỗi HTTP 401 do client không xác thực được với token endpoint của AS.**

## 17. Đối chiếu opaque access token và JWT access token

Write scope có thể được biểu diễn ở cả opaque token và JWT. Khác biệt quan trọng là **RS lấy và xác minh scope bằng cách nào**:

| Khía cạnh | Opaque access token | JWT access token ký số (JWS) |
| --- | --- | --- |
| Chuỗi token | Thường không có claim mà RS cần tự đọc | Payload có cấu trúc và thường đọc được bằng Base64url |
| RS xác minh token | Thường qua RFC 7662 introspection hoặc cơ chế trạng thái tin cậy | Thường xác minh chữ ký, issuer, audience, thời gian và claim |
| Nguồn write scope | Metadata AS đã xác minh, ví dụ `scope` trong introspection | Claim `scope`/quy ước profile đã được xác minh |
| Thu hồi trước hạn | AS cập nhật trạng thái; RS thấy qua introspection/cache | RS xác minh offline cần cơ chế bổ sung để biết thu hồi trước `exp` |
| Rủi ro lộ thông tin | Introspection/Token Store/cache có metadata scope | Bên có JWT JWS có thể đọc claim scope chưa mã hóa |
| Quyền nghiệp vụ | **Vẫn phải kiểm tra tại RS** | **Vẫn phải kiểm tra tại RS** |

Với JWT, **decode được không đồng nghĩa token hợp lệ**: phải xác minh chữ ký và claim. Với opaque token, **không parse chuỗi để lấy `scope`**. Hai cơ chế có thể cùng tạo một đối tượng Authentication chứa authority `SCOPE_orders.write`, nhưng đường xác minh token phải đúng hợp đồng.

JWT cũng có thể được introspect nếu kiến trúc quy định như vậy. Tên write scope không quyết định token thuộc opaque hay JWT.

## 18. Case study: Orders API với quyền đọc, sửa và hủy

Giả sử:

- AS: `https://auth.example.com`.
- Orders API: audience `https://api.example.com/orders`.
- `shop-web`: public client dùng Authorization Code + PKCE cho người dùng.
- `warehouse-sync`: confidential client dùng Client Credentials để cập nhật tồn kho.
- Scope của Orders API: `orders.read`, `orders.write` và `orders.cancel`.
- Người dùng `user-42` chỉ được sửa các đơn thuộc tenant và quyền của mình.

### Tình huống A — Người dùng xin đọc và sửa nhưng chỉ được cấp đọc

`shop-web` xin `orders.read orders.write`. Người dùng chỉ chấp thuận đọc. AS cấp opaque token `T1` với `scope=orders.read` và trả `scope` thực tế trong token response. Khi client gửi `PATCH /orders/123`, RS introspect `T1`, thấy token hợp lệ nhưng **không có `orders.write`**: trả 403, không cập nhật.

### Tình huống B — Đủ write scope nhưng đơn không thuộc người dùng

AS cấp token `T2` với `orders.write`, đúng audience. Client gửi `PATCH /orders/999`, trong khi đơn 999 thuộc người dùng khác. RS xác minh token và scope thành công, sau đó kiểm tra ownership và **từ chối**. Đây là lớp kiểm soát chống BOLA.

### Tình huống C — Có quyền sửa nhưng không được hủy

Client dùng `T2` gọi `POST /orders/123/cancel`. Hợp đồng endpoint yêu cầu `orders.cancel`; RS trả 403 dù `T2` có `orders.write`. Một hành động hủy có thể còn yêu cầu trạng thái đơn, thời gian hủy, phê duyệt hoặc xác minh lại.

### Tình huống D — Token write bị lộ và thu hồi

Đội an ninh phát hiện `T2` bị lộ, yêu cầu AS thu hồi. Introspection mới trả `active:false`. Nếu Orders API có cache `active:true` còn hạn, việc thu hồi **không nhất thiết thấy tức thời**; phải kiểm soát TTL, invalidation và đo độ trễ thu hồi. Thu hồi không hoàn tác những thay đổi đã thực hiện trước đó; cần audit và quy trình xử lý sự cố.

### Tình huống E — AS mất kết nối khi client muốn sửa

Orders API không thể introspect token và không có cache còn hiệu lực. RS **không được cho phép ghi chỉ vì token có prefix quen thuộc hoặc từng được chấp nhận**. Nó fail closed, có thể trả 503 để client phân biệt lỗi xác minh với thiếu scope.

## 19. Ma trận kiểm thử cho write scope

| Test | Đầu vào/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Cấp đúng write scope | Client/grant/policy cho phép `orders.write` | AS cấp scope và lưu nhất quán |
| User chỉ đồng ý read | Xin cả read/write, consent read | AS thu hẹp hoặc từ chối; không tự cấp write |
| AS partial grant | Requested scope khác granted scope | Token response có `scope` thực tế |
| Client Credentials xin quyền ngoài đăng ký | Xin `payments.refund` trái policy | AS không cấp quyền không hợp lệ |
| Scope khác chữ hoa/thường | `orders.Write` thay `orders.write` | Không tự xem là tương đương |
| Scope chỉ giống substring | `orders.write_all` | Không mặc định đạt yêu cầu `orders.write` |
| Token `orders.read` gọi PATCH | Đúng issuer/audience, thiếu write | 403 `insufficient_scope` |
| Token `orders.write` gọi GET cần read | Không có read và policy không hàm ý | 403 thiếu read |
| Token `orders.write` gọi PATCH | Đúng token/scope | Kiểm tra tiếp ACL, trạng thái đơn |
| Token `orders.write` gọi cancel | Thiếu `orders.cancel` | 403 |
| Token active nhưng wrong audience | Token dành Payments API | Orders API từ chối, thường 401 |
| Token active nhưng wrong issuer | AS/tenant không tin cậy | RS từ chối |
| Token active nhưng hết hạn | `exp` đã qua | RS không chấp nhận |
| Token revoked | Introspection `active:false` | RS từ chối |
| Introspection HTTP 200 với `active:false` | Response âm | Không tạo Authentication thành công |
| Introspection response thiếu scope khi policy cần | Không có `scope` | Không tự bịa write scope |
| Scope là mảng JSON không theo contract RFC 7662 | Dữ liệu sai kiểu | Từ chối hoặc báo lỗi tích hợp, không cấp quyền |
| Chủ thể không sở hữu đơn | Scope write hợp lệ, ACL sai | Từ chối dù có write |
| Client tự gửi `owner_user_id` trong body | Mass assignment attempt | Bỏ qua/từ chối field không được phép |
| User có write nhưng trạng thái đơn đã CLOSED | Business policy không cho chỉnh | Từ chối theo trạng thái |
| Request tạo đơn được retry | Cùng idempotency key theo contract | Không tạo trùng ngoài thiết kế |
| Hai PATCH đồng thời | Có xung đột version/state | Transaction/concurrency policy được thực thi |
| AS timeout, không có cache hợp lệ | Không xác minh được token | Fail closed, có thể 503 |
| AS timeout, có cache đúng context còn TTL | Quyết định trước đó còn tươi | Có thể xử lý theo policy, vẫn kiểm tra ACL |
| Cache Orders dùng cho Payments | Sai RS/audience context | Không tái sử dụng |
| Revoke token nhưng cache còn TTL | Chậm cập nhật quyền | Không vượt giới hạn thu hồi đã cam kết |
| Refresh xin thêm write từ grant chỉ read | Scope escalation | AS từ chối quyền mới |
| Log chứa bearer token | Sự kiện ghi | Kiểm thử bảo đảm token/secret không xuất hiện |

**Ưu tiên kiểm thử:** partial grant, write không tự hàm ý read/cancel, đúng scope nhưng sai quyền bản ghi, wrong audience, mass assignment, token vừa thu hồi, cache cũ, lỗi AS và retry/concurrency của thao tác ghi.

## 20. Checklist thiết kế và triển khai production

1. **Ý nghĩa scope:** Có định nghĩa `orders.write` cho những thao tác nào, và hành động rủi ro cao nào cần scope riêng?
2. **Không suy luận phân cấp:** Có văn bản rõ write có hoặc không bao gồm read/delete/cancel; không tự đặt quan hệ?
3. **Phân quyền cấp token:** AS có kiểm tra client registry, grant, consent khi có, user policy, resource/audience và scope trước khi phát hành?
4. **Partial grant:** Nếu write không được cấp, token response có công bố granted scope khác requested scope theo RFC 6749?
5. **Opaque token:** AS có lưu scope thực sự đã cấp và trạng thái token; RS không tự decode handle?
6. **Introspection:** RS có xác thực caller tới endpoint tin cậy; kiểm tra `active` Boolean, các metadata bắt buộc theo hợp đồng?
7. **Issuer và audience:** RS có từ chối token sai AS hoặc sai API ngay cả khi có write scope?
8. **Endpoint mapping:** Mọi đường ghi (POST/PUT/PATCH/DELETE, mutation, batch, worker) có kiểm tra required scope phù hợp?
9. **ACL/tenant:** Có kiểm tra quyền trên từng đối tượng, không để write scope bỏ qua ownership hoặc tenant?
10. **Field policy:** Có chặn mass assignment, validate input, trạng thái nghiệp vụ và thao tác nhạy cảm?
11. **Ghi đồng thời:** Có concurrency control, transaction, optimistic locking và idempotency phù hợp?
12. **Bearer security:** Có HTTPS, quản lý token an toàn, ngăn log token, TTL hợp lý và sender-constraining khi cần?
13. **Thu hồi:** Có SLA revocation rõ, giám sát độ trễ từ AS đến RS qua cache/replication?
14. **Caching:** Cache theo đúng issuer/RS/audience, TTL không vượt `exp`, không dùng cache quá hạn khi AS lỗi?
15. **Fail closed:** Timeout/5xx/lỗi introspection không bị biến thành token hợp lệ hoặc quyền ghi?
16. **Audit:** Có ghi sự kiện thay đổi dữ liệu và từ chối phù hợp, không lộ token hoặc dữ liệu cá nhân quá mức?
17. **Kiểm thử:** Có bộ test wrong scope, wrong audience, expired/revoked, IDOR, mass assignment, retry và downtime?

**Kết luận:** *Scope dạng write* là **phạm vi thao tác thay đổi dữ liệu mà Authorization Server quyết định cấp cho access token**, không phải quyền tuyệt đối. Với opaque token, Resource Server xác minh granted scope qua introspection và chỉ cho phép ghi khi token **còn hiệu lực, đúng issuer/audience, đủ write scope, đủ quyền trên đối tượng và đáp ứng chính sách nghiệp vụ**. Caching, thời hạn và thu hồi phải được thiết kế cẩn thận vì mỗi quyền ghi bị lạm dụng đều có thể tạo thay đổi dữ liệu thật.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope theo $3.3, grant và quyết định cấp quyền từ AS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access token, `invalid_token` và `insufficient_scope`.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope` và metadata tại Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): yêu cầu thu hồi access/refresh token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token với Resource Server đích.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained token bằng chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): ràng buộc token với bên gửi.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth 2.0 hiện đại.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principal và scope authorities trong Spring Security.
