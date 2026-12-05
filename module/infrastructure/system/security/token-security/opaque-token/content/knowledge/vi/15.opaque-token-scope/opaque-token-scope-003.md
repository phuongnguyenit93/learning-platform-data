# Scope đã cấp trong opaque access token

**Scope đã cấp** (*granted scope*) là tập quyền mà **Authorization Server (AS)** thực sự gắn với một OAuth 2.0 access token sau khi kiểm tra client, authorization grant, sự đồng ý/quyền của chủ thể (nếu áp dụng), resource đích và chính sách bảo mật. Đây là **kết quả của quyết định ủy quyền**, không phải bản sao mặc định của tham số `scope` mà client gửi khi xin token.

Trong hệ thống dùng **opaque access token**, client chỉ nhìn thấy một chuỗi bearer secret không tự mô tả; các scope đã cấp được AS lưu như **metadata** và có thể được cung cấp cho **Resource Server (RS)** qua **OAuth 2.0 Token Introspection (RFC 7662)**. RS phải xác minh token còn hoạt động, đúng **audience**, có **scope cần thiết** và chủ thể được phép thao tác trên tài nguyên thực tế.

Bài học thuộc chương **Scope** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là quy trình quyết định scope thực cấp, phân biệt scope yêu cầu/scope đã cấp, lưu trữ và introspection, cách RS kiểm tra, cùng hệ quả của thời hạn, thu hồi, caching và sự cố xác minh.

> **Nguyên tắc:** `scope` do client **yêu cầu** không phải bằng chứng cấp quyền. Chỉ `scope` do AS **đã cấp và RS xác minh được** mới được dùng để xét quyền tại API.

## 1. Scope đã cấp khác scope yêu cầu như thế nào?

Giả sử ứng dụng `sales-portal` yêu cầu:

```text
requested scope = "orders.read orders.write orders.delete"
```

Nhưng client chỉ được đăng ký quyền đọc/ghi, người dùng chỉ đồng ý quyền đọc và chính sách hiện tại không cho phép xóa đơn. AS có thể quyết định:

```text
granted scope   = "orders.read"
```

Nếu AS chọn cấp tập quyền hẹp hơn, token mang **chính tập quyền thực cấp**. Client không được suy luận token có `orders.write` hoặc `orders.delete` chỉ vì những scope đó có trong request ban đầu.

| Khái niệm | Nguồn hình thành | Ai được tin để xác định? | Ý nghĩa |
| --- | --- | --- | --- |
| **Requested scopes** | Tham số `scope` trong authorization/token request | Client chỉ **đề xuất** | Mong muốn quyền của ứng dụng |
| **Allowed scopes** | Đăng ký client, resource, policy của AS | AS | Quyền tối đa có thể cấp trong ngữ cảnh này |
| **Consented/authorized scopes** | Quyết định của resource owner hoặc grant/chính sách có thẩm quyền | AS kiểm tra và ràng buộc | Quyền được chấp thuận cho giao dịch |
| **Granted scopes** | Kết quả cuối của AS khi phát hành token | **AS** | Tập quyền đi kèm access token |
| **Required scopes** | Chính sách method/route/operation của RS | **RS** | Quyền token phải có để thực hiện một thao tác |

Việc AS quyết định cấp ít quyền hơn là một phần của **least privilege**. Nhưng AS không buộc phải “cấp phần còn lại” cho mọi yêu cầu quá rộng: khi không đáp ứng yêu cầu, AS cũng có thể **từ chối** bằng lỗi giao thức thích hợp, ví dụ `invalid_scope`. Sự lựa chọn phụ thuộc grant và chính sách AS.

## 2. Scope trong OAuth 2.0 được biểu diễn ra sao?

Theo OAuth 2.0, một giá trị `scope` thông thường là danh sách các **scope token** phân cách bằng **dấu cách ASCII (SP)**, ví dụ:

```text
orders.read orders.write invoices.read
```

Các định danh scope được **so khớp nguyên giá trị** và **phân biệt chữ hoa/thường** theo RFC 6749. Ý nghĩa tên gọi do AS và RS thỏa thuận, không do OAuth tự suy ra.

| Giá trị | Cách hiểu đúng |
| --- | --- |
| `orders.read` | Một scope độc lập |
| `orders.read orders.write` | Hai scope |
| `orders.read_all` | **Không** tự bao hàm `orders.read` |
| `Orders.Read` | **Không** mặc nhiên tương đương `orders.read` |
| `orders.*` | **Không** là wildcard tiêu chuẩn nếu hệ thống chưa định nghĩa |
| `orders.admin` | **Không** mặc nhiên bao hàm mọi scope `orders.*` |

Điểm dễ sai: không kiểm tra `"orders.read" in scope_string` bằng so khớp chuỗi con, vì `orders.read_all` có thể bị coi nhầm là `orders.read`. Hãy phân tách thành tập scope và kiểm tra **membership chính xác**.

**Không có thứ bậc tự động giữa scope.** Nếu muốn `orders.admin` cho phép đọc và ghi, hệ thống phải có **quy tắc policy tường minh** hoặc cấp các scope cụ thể. Việc đặt tên có dấu chấm chỉ là quy ước, không phải phép kế thừa quyền.

## 3. AS xác định tập scope thực cấp

Một quyết định phát hành scope thường dựa trên **nhiều ràng buộc đồng thời**:

1. **Client**: đã đăng ký, được phép sử dụng grant hiện tại và có quyền yêu cầu các scope nào.
2. **Authorization grant**: code, refresh token, Client Credentials hoặc grant khác có hợp lệ và bị ràng buộc vào phạm vi nào.
3. **Resource owner/consent**, nếu có: người dùng đã cho phép quyền gì; trạng thái consent có còn hiệu lực không.
4. **Subject và chính sách hiện tại**: quyền của chủ thể, tenant, vai trò, mức rủi ro và yêu cầu nghiệp vụ.
5. **Resource/audience**: scope đó có ý nghĩa và được chấp thuận tại API đích hay không.
6. **Thời hạn và ràng buộc token**: TTL, token binding, các điều kiện an ninh và khả năng thu hồi.

```mermaid
flowchart TD
    A["Client yêu cầu scope và resource qua grant OAuth"] --> B{"Client và grant hợp lệ?"}
    B -- "Không" --> X["Từ chối cấp token"]
    B -- "Có" --> C["Đối chiếu scope client được phép xin"]
    C --> D["Kiểm tra consent / grant / principal policy"]
    D --> E["Kiểm tra scope theo audience/resource"]
    E --> F{"Có tập quyền được cấp hợp lệ?"}
    F -- "Không" --> X
    F -- "Có" --> G["Quyết định granted scopes, audience, TTL"]
    G --> H["Sinh opaque token và lưu metadata an toàn"]
    H --> I["Trả access token và scope thực cấp khi cần"]
```

Đây là sơ đồ logic: AS có thể trả lỗi sớm ở bất cứ bước nào. Nó **không được phát token trước khi các ràng buộc cấp quyền hoàn tất**. Tất cả quyết định phải được xác thực tại AS; client không thể tự gửi một JSON như `{"granted_scopes":["orders.admin"]}` để đòi AS tin giá trị.

### Mô hình policy minh họa

Giả sử hệ thống có đăng ký:

| Client | Audience cho phép | Scope client được phép xin | Scope đã được chủ thể đồng ý |
| --- | --- | --- | --- |
| `sales-portal` | `orders-api` | `orders.read`, `orders.write` | `orders.read` |
| `sales-portal` | `billing-api` | `invoices.read` | `invoices.read` |
| `ops-service` | `orders-api` | `orders.read` | Không áp dụng consent người dùng với Client Credentials |

Với `sales-portal` và `orders-api`, nếu client xin `orders.read orders.write`, một chính sách cấp tập quyền giao nhau có thể chỉ cấp **`orders.read`**. Tuy nhiên, **phép giao tập hợp chỉ là mô hình đơn giản**; chính sách thật có thể bổ sung giới hạn tenant, bảo đảm không kết hợp các quyền xung đột, yêu cầu xác thực mạnh hoặc từ chối hoàn toàn một yêu cầu không hợp lệ.

## 4. Các grant ảnh hưởng tới scope đã cấp

### 4.1. Authorization Code + PKCE

Trong luồng có người dùng, client có thể xin scope ở authorization endpoint. Sau khi AS xử lý đăng nhập, consent và chính sách, **authorization code** được ràng buộc với ngữ cảnh cấp quyền đã chấp thuận. Khi client đổi code tại token endpoint, AS phải kiểm tra **code dùng một lần, đúng client, redirect binding khi áp dụng và PKCE** theo thiết kế. Không cho phép client mở rộng scope bằng cách thay tham số lúc đổi code.

Ví dụ client yêu cầu:

```http
GET /authorize?response_type=code&client_id=sales-portal&scope=orders.read%20orders.write&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Đây là **mẫu rút gọn**: để chạy thật cần đầy đủ cơ chế bảo vệ OAuth như `state`, PKCE verifier/challenge hợp lệ, giao dịch ủy quyền và đăng ký redirect URI chính xác. Giả sử AS chỉ chấp thuận `orders.read`; quyền đã cấp phải là **`orders.read`**, không phải toàn bộ `scope` client yêu cầu.

### 4.2. Client Credentials

Một backend service có thể xin token đại diện cho **chính client**, không có resource owner đăng nhập theo thời gian thực. Ví dụ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

Header `Basic` chỉ là placeholder. Trong triển khai thật, client phải xác thực theo phương thức AS đăng ký (có thể Basic, private_key_jwt, mTLS...) qua TLS. AS quyết định scope theo **chính sách dành cho client**, không dựa vào consent của người dùng không tồn tại. Token cấp qua Client Credentials **không tự đại diện cho một user bất kỳ**; RS phải phân biệt quyền máy-máy với quyền người dùng.

### 4.3. Refresh Token

Khi AS cho phép refresh, scope yêu cầu trong refresh request **không được mở rộng vượt quá scope vốn đã được cấp**. Theo RFC 6749, scope trong request làm mới là tùy chọn; nếu được cung cấp, nó **không được bao gồm scope chưa được cấp ban đầu**. Khi bỏ qua tham số, phạm vi được xét từ ủy quyền ban đầu và chính sách hiện hành; AS vẫn có thể từ chối hoặc thu hẹp quyền nếu trạng thái chính sách đã thay đổi.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-gia>&scope=orders.read&client_id=sales-portal
```

Đây là ví dụ cú pháp; public/confidential client có phương thức định danh và xác thực khác nhau. AS phải kiểm tra refresh token còn hợp lệ, bị ràng buộc đúng client, chưa thu hồi và đáp ứng quy tắc rotation/reuse detection (nếu áp dụng). **Không gửi refresh token tới RS** như access token.

### 4.4. Token Exchange

Nếu AS hỗ trợ **OAuth 2.0 Token Exchange (RFC 8693)**, một dịch vụ có thể xin access token mới cho audience khác với scope đã được chính sách chấp thuận. Token mới **không tự được mở rộng** chỉ vì token nguồn từng có nhiều scope. AS phải kiểm tra quyền của bên đổi token, quyền ủy quyền/chuyển tiếp và resource đích, rồi cấp token mới có phạm vi phù hợp.

## 5. AS thông báo scope đã cấp cho client

Sau khi phát hành thành công, token endpoint trả OAuth 2.0 token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_W7f9Lk2x",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Giá trị token và thời hạn ở đây là **giả để minh họa**, không phải credential sử dụng được. OAuth 2.0 yêu cầu trường `scope` trong **token response** nếu scope thực cấp **khác** scope client yêu cầu; nếu giống hoàn toàn, trường này có thể được bỏ qua. Do đó:

| Yêu cầu của client | Scope AS thực cấp | Response cần thể hiện |
| --- | --- | --- |
| `orders.read` | `orders.read` | Có thể bỏ `scope`; nên có hợp đồng/SDK xử lý rõ ràng |
| `orders.read orders.write` | `orders.read` | **Phải phản ánh `scope=orders.read`** khi trả token thành công |
| `orders.write` | Không được cấp | AS có thể trả lỗi `invalid_scope` hoặc lỗi phù hợp theo chính sách |
| Client không gửi `scope` | AS áp dụng default được định nghĩa | Xử lý theo chính sách mặc định, không mặc định cấp toàn quyền |

Không nên cho client quyết định quyền dựa trên **request cũ** thay vì token response. Nhưng cũng không nên coi token response là nguồn tin cậy **của RS**: client có thể giả metadata khi gọi API. RS chỉ tin scope **sau khi AS xác nhận** bằng introspection hoặc kiểm tra JWT hợp lệ.

Nếu client không chỉ định `scope`, AS có thể dùng **default scope** đã được định nghĩa rõ hoặc từ chối yêu cầu không đủ scope (ví dụ `invalid_scope`) tùy chính sách. Default không có nghĩa cấp mọi quyền được đăng ký của client.

## 6. Scope đã cấp được lưu với opaque access token như thế nào?

Opaque token thường là chuỗi có entropy cao được AS sinh bằng **CSPRNG**. Client không đọc được scope từ raw token; thay vào đó, AS lưu thông tin đã cấp:

```json
{
  "token_lookup_key": "hmac_sha256_example_not_a_real_digest",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "granted_scopes": ["orders.read"],
  "issued_at": "2026-12-05T09:00:00Z",
  "expires_at": "2026-12-05T09:15:00Z",
  "revoked_at": null,
  "status": "active",
  "grant_id": "grant_reference_example"
}
```

**Đây là bản ghi nội bộ minh họa**, không phải nội dung mã hóa trong chuỗi access token. `token_lookup_key` là ví dụ fingerprint/HMAC dùng để tra cứu; AS có thể dùng cấu trúc lưu khác, nhưng phải bảo vệ raw bearer credential. Metadata scope phải là kết quả từ policy và grant đã được xác minh; không lưu một tập scope client tự khai làm “granted”.

**Một mô hình phát hành an toàn:**

1. Kiểm tra client và grant, scope yêu cầu, consent, audience và chính sách.
2. Tính `granted_scopes` và giới hạn thời hạn.
3. Sinh token không đoán được bằng CSPRNG, ví dụ 32 byte ngẫu nhiên rồi base64url.
4. Ghi lookup key/fingerprint cùng scope, audience, subject, client, expiration và trạng thái.
5. **Chỉ trả raw access token sau khi kho trạng thái ghi thành công**. Khi ghi lỗi, AS không được trả `200 OK` với token mà RS không thể introspect.

Lưu raw token vào log/trace là nguy hiểm vì bearer secret còn hạn có thể bị phát lại. Nếu cần audit issuance, dùng ID sự kiện, ID bản ghi hoặc fingerprint có kiểm soát. Không đưa `access_token`, `refresh_token` hoặc credential của client vào metric label.

### Mã giả quyết định granted scope tại AS

```python
def resolve_granted_scopes(requested, *, client_allowed,
                           authorized_by_grant, resource_allowed,
                           policy_allowed):
    # requested và các tập allowed là dữ liệu đã parse/kiểm tra từ nguồn
    # phù hợp; trong production còn phải xét quy tắc phụ thuộc giữa scope.
    if requested is None:
        raise ValueError("apply documented default-scope policy first")

    if not requested:
        raise ValueError("no requested scope under this policy")

    granted = (
        set(requested)
        & set(client_allowed)
        & set(authorized_by_grant)
        & set(resource_allowed)
        & set(policy_allowed)
    )
    if not granted:
        raise ValueError("invalid_scope or policy denial")

    return frozenset(granted)


effective = resolve_granted_scopes(
    {"orders.read", "orders.write"},
    client_allowed={"orders.read", "orders.write"},
    authorized_by_grant={"orders.read"},
    resource_allowed={"orders.read", "orders.write"},
    policy_allowed={"orders.read"},
)
assert effective == frozenset({"orders.read"})
```

Đây chỉ là **mã giả phép giao ràng buộc**, không phải quyết định OAuth hoàn chỉnh: chính sách có thể **từ chối toàn bộ** khi requested scope chứa quyền không hợp lệ, cần xét consent, subject/tenant, grant, kiểm tra độ tin cậy nguồn và biểu diễn lỗi chuẩn. Không dùng `set(requested)` trực tiếp với một chuỗi scope chưa parse: nó sẽ biến thành tập **ký tự**, không phải tập scope.

## 7. Scope đã cấp được RS nhận từ introspection

Với opaque token, RS thường xác minh hiệu lực và lấy metadata qua **Token Introspection (RFC 7662)**. Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server: orders-api
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Bearer opaque token
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>AS: Tra token, trạng thái, audience và scope đã cấp
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: So khớp audience + scope của endpoint
    RS->>RS: Kiểm tra quyền đối tượng, tenant và chính sách
    RS-->>C: 200 nếu mọi kiểm tra đều đạt
```

Request introspection minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_W7f9Lk2x&token_type_hint=access_token
```

Header `Basic` ở đây chỉ là placeholder. AS phải dùng TLS, xác thực và phân quyền RS được introspect; có thể dùng mTLS hoặc phương thức khác theo cấu hình. `token_type_hint` chỉ là gợi ý, không chứng minh token là access token.

Phản hồi khi token hợp lệ và metadata được công bố:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "token_type": "Bearer",
  "exp": 1999999999
}
```

**RFC 7662 chỉ yêu cầu trường `active`** trong một introspection response hợp lệ; `scope`, `aud`, `sub`, `exp` và các trường khác là **tùy chọn theo đặc tả**, chịu chính sách công bố metadata. Nếu RS **cần** một scope cụ thể để cấp quyền, AS và RS phải có hợp đồng bảo đảm cung cấp metadata đáng tin cậy tương ứng. **Thiếu `scope` không có nghĩa cấp mọi quyền.**

Khi token hết hạn, bị thu hồi, không tồn tại hoặc AS không được phép công bố trạng thái chi tiết cho RS:

```json
{"active": false}
```

RS từ chối token. Nếu AS **timeout hoặc trả 5xx**, đây là **không thể xác minh**, khác với `active: false`; RS không được tạo metadata `{"active": true, "scope": "admin"}` để “chạy tạm”.

## 8. RS kiểm tra scope đã cấp theo từng endpoint

Mỗi endpoint được bảo vệ cần một policy do **RS kiểm soát**, ít nhất ràng buộc **HTTP method + route/operation**:

| Method + endpoint | Scope bắt buộc theo policy | Kiểm tra quyền nghiệp vụ sau scope |
| --- | --- | --- |
| `GET /v1/orders/{id}` | `orders.read` | Subject được đọc đơn `id` trong tenant tương ứng |
| `POST /v1/orders` | `orders.write` | Subject/client được tạo đơn cho tenant |
| `PATCH /v1/orders/{id}` | `orders.write` | Được sửa đúng đơn và trạng thái nghiệp vụ cho phép |
| `POST /v1/orders/{id}/approve` | `orders.approve` | Có quyền phê duyệt, đáp ứng separation of duties |
| `GET /v1/invoices/{id}` | `invoices.read` | Token dành cho `billing-api`, quyền trên hóa đơn cụ thể |

Điều kiện kiểm tra tại RS:

1. Nhận bearer token qua HTTPS; không tin `X-Scope` hoặc `scope` do client tự đính kèm.
2. Xác minh token qua introspection đáng tin cậy hoặc metadata đã xác minh còn trong cache hợp lệ.
3. Kiểm tra `active: true`, audience đúng RS, thời hạn/binding và issuer/AS theo hợp đồng.
4. Lấy **scope thực cấp** từ metadata đã xác minh, parse thành tập các tên scope.
5. Kiểm tra scope yêu cầu của **thao tác hiện tại** bằng so khớp chính xác.
6. Kiểm tra thêm subject, client, tenant, quyền sở hữu bản ghi và policy nghiệp vụ hiện hành.
7. Chỉ trả dữ liệu nếu **mọi** điều kiện đạt; phân loại lỗi 401/403/503 khi không đạt.

Một token có `orders.read` cho phép **thử** gọi `GET /orders/42`, nhưng không chứng minh người dùng được xem đơn hàng của tenant khác. **Scope là quyền ở mức loại thao tác**, không phải bản thân phép kiểm tra quyền trên một tài nguyên cụ thể (object-level authorization).

### So khớp AND và OR

| Chính sách endpoint | Điều kiện scope |
| --- | --- |
| Cần `orders.read` | Token chứa đúng scope `orders.read` |
| Cần `orders.write` **và** `orders.approve` | Token phải có **cả hai** |
| Cho phép `orders.read` **hoặc** `orders.admin` | Token có ít nhất một trong hai, **nếu RS định nghĩa quy tắc này** |
| Cần `tenant.member` **và** (`orders.read` hoặc `orders.admin`) | Kiểm tra cả điều kiện bắt buộc và lựa chọn thay thế |

OAuth không tự quy định một scope mang tên `admin` có quyền tối cao. **AND/OR là policy của API**, không được suy luận từ tên scope hoặc do client tự chọn.

## 9. Ví dụ kiểm tra scope đúng cú pháp bằng Python

Ví dụ Python chỉ đánh giá **metadata đã được xác minh** từ introspection. Nó không cung cấp HTTP adapter, xác thực AS, TTL cache hoặc kiểm tra quyền trên tài nguyên.

```python
from typing import Any


def parse_granted_scopes(scope_value: Any) -> frozenset[str] | None:
    if not isinstance(scope_value, str):
        return None
    if not scope_value:
        return frozenset()

    # Phân tách theo dấu cách ASCII theo OAuth 2.0; không dùng substring.
    parts = scope_value.split(" ")
    if any(not part for part in parts):
        return None  # ví dụ này cố ý từ chối cách biểu diễn mơ hồ
    return frozenset(parts)


def require_scopes(metadata: dict[str, Any], *,
                   expected_audience: str,
                   required_all: frozenset[str],
                   required_any: frozenset[str] = frozenset()) -> str:
    # Metadata chỉ được lấy từ AS đáng tin cậy / cache đúng ngữ cảnh.
    if metadata.get("active") is not True:
        return "invalid_token"

    aud = metadata.get("aud")
    if isinstance(aud, str):
        audiences = {aud}
    elif isinstance(aud, list) and all(isinstance(a, str) for a in aud):
        audiences = set(aud)
    else:
        return "invalid_token"
    if expected_audience not in audiences:
        return "invalid_token"

    granted = parse_granted_scopes(metadata.get("scope"))
    if granted is None:
        return "invalid_token"  # hợp đồng yêu cầu scope đúng định dạng

    if not required_all.issubset(granted):
        return "insufficient_scope"
    if required_any and not granted.intersection(required_any):
        return "insufficient_scope"

    return "scope_ok"  # Chưa thay cho kiểm tra authorization nghiệp vụ.


assert require_scopes(
    {"active": True, "aud": "orders-api", "scope": "orders.read"},
    expected_audience="orders-api",
    required_all=frozenset({"orders.read"}),
) == "scope_ok"
```

**Giới hạn cần bổ sung khi triển khai thật:** `exp`, issuer/AS, loại token, sender-constraining nếu có, clock skew, chính sách tenant, quyền dữ liệu và timeout introspection cần được kiểm tra ở adapter/middleware phù hợp. Code từ chối chuỗi scope có dấu cách lặp/đầu-cuối là **chính sách parser minh họa**; giao thức không bắt RS dùng đúng hàm này. Nếu AS và RS cho phép biểu diễn scope hợp lệ khác, phải thống nhất cách parse trong hợp đồng.

**Không dùng `scope_ok` làm quyết định cuối cùng.** Một API có thể trả `403` vì người dùng không có quyền đọc đơn hàng cụ thể dù token có scope `orders.read`.

## 10. Scope đã cấp phải gắn với audience

Scope và audience trả lời **hai câu hỏi độc lập**:

- **Scope:** token được AS cấp quyền làm *loại hành động gì*.
- **Audience:** token được dự định sử dụng *tại API/resource nào*.

Ví dụ:

| Metadata token | API nhận | Kết luận |
| --- | --- | --- |
| `aud=orders-api`, `scope=orders.read` | `orders-api` | Đúng audience và có thể đủ scope cho GET; còn xét quyền đơn cụ thể |
| `aud=billing-api`, `scope=orders.read` | `orders-api` | **Sai audience**, phải từ chối |
| `aud=orders-api`, `scope=invoices.read` | `orders-api` | Audience đúng nhưng không có scope thao tác orders |
| `aud=orders-api`, `scope=orders.write` | `orders-api` thực hiện GET | Không mặc định `orders.write` bao hàm `orders.read` |

AS có thể hỗ trợ tham số `resource` theo **RFC 8707** để client chỉ định resource dự kiến khi xin token. Đây là **đầu vào**, không phải audience đã được tự động phê duyệt. AS phải kiểm tra client/grant có quyền với resource và scope tương ứng rồi cấp token với audience phù hợp.

Ví dụ client xin `orders.read` cho `https://orders.example.test/`, AS ánh xạ URI đăng ký thành audience `orders-api`; mapping đó là **quy ước triển khai**. RS phải so khớp audience chính xác, không dùng hostname/suffix/chuỗi con. Token audience hẹp thường giảm thiểu tác động khi bearer secret bị lộ.

## 11. Scope thay đổi trong refresh, thu hồi và hết hạn

Đã cấp một lần không có nghĩa scope sẽ hợp lệ mãi:

| Sự kiện | Token cũ T1 | Token mới T2 (nếu có) |
| --- | --- | --- |
| AS cấp T1 | Có `orders.read` tới khi hết hạn hoặc bị vô hiệu hóa | Chưa tồn tại |
| Client refresh hợp lệ | T1 **không tự mất hiệu lực** chỉ vì T2 được phát hành, trừ chính sách có quy định | T2 có scope hợp lệ theo refresh grant và chính sách hiện tại |
| Người dùng mất quyền `orders.read` | AS/RS phải có chính sách thu hồi, đổi trạng thái hoặc kiểm tra quyền động | T2 **không được** cấp `orders.read` nếu chính sách hiện tại cấm |
| T1 bị thu hồi | Raw token không đổi nhưng introspection có thể trả `active: false` | Chỉ phát hành T2 khi grant/client/subject và chính sách cho phép |
| T1 hết hạn | T1 không được chấp nhận dù metadata từng có scope | T2 có thời hạn và metadata riêng |

### Khi quyền bị rút nhưng token chưa hết hạn

Giả sử T1 được cấp lúc 09:00 với `scope=orders.read`, TTL 15 phút. Lúc 09:03 người dùng bị gỡ khỏi nhóm có quyền đọc đơn. Nếu AS chỉ lưu scope tại thời điểm cấp và RS chỉ kiểm tra scope đó, token **có thể vẫn vượt bước kiểm tra scope** dù quyền hiện tại đã bị rút.

Để giảm rủi ro, kiến trúc phải chọn chính sách rõ ràng:

1. **Thu hồi T1** và introspection mới trả `active: false`.
2. **Kiểm tra quyền nghiệp vụ động tại RS** để từ chối truy cập ngay khi không còn quyền, kể cả scope cũ vẫn có trong metadata.
3. **Tính trạng thái hiệu lực từ chính sách tại AS** nếu thiết kế introspection cho phép và có tính nhất quán phù hợp.
4. Dùng token sống ngắn, cache hạn chế hoặc cơ chế invalidation; lưu ý TTL ngắn **không bảo đảm thu hồi tức thời**.

Không nên “sửa âm thầm” scope trong bản ghi đang lưu hành mà không xem xét race condition, tính nhất quán dữ liệu AS/RS và cache. Trong nhiều trường hợp, **thu hồi token cũ và cấp token mới** có scope được phê duyệt lại dễ kiểm toán hơn.

## 12. Caching introspection ảnh hưởng ra sao tới scope đã cấp?

RS có thể cache phản hồi introspection để giảm latency và tải AS. Một cache entry có thể chứa `active`, `aud`, `scope`, `exp` và metadata khác từ AS. Nhưng **scope tại cache là ảnh chụp tại thời điểm xác minh**, không nhất thiết phản ánh thay đổi quyền vừa xảy ra.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Bearer T1
    RS->>AS: Introspection T1
    AS-->>RS: active=true, scope=orders.read, aud=orders-api
    Note over RS: Cache metadata còn hạn theo TTL policy
    AS->>AS: Thu hồi T1 do thay đổi quyền
    C->>RS: GET /orders/42 + Bearer T1
    Note over RS: Có thể còn cache kết quả cũ
    RS->>RS: Luôn kiểm tra audience/scope và quyền bản ghi
    Note over RS: Cache hết TTL / bị invalidate
    C->>RS: Bearer T1
    RS->>AS: Introspection lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Nguyên tắc cho cache:

- Cache key phải ràng buộc token fingerprint/handle, issuer/AS và ngữ cảnh introspection của RS khi cần; không dùng raw access token ở nơi dễ ghi log.
- Cache **metadata đã xác minh**, không cache `scope` do client gửi. RS vẫn phải kiểm tra scope theo **route/method của từng request**.
- TTL phải có giới hạn, không vượt thời hạn token còn lại khi có `exp`; ngưỡng TTL gắn với rủi ro thu hồi quyền.
- Nếu cần thu hồi rất nhanh, dùng TTL rất ngắn, invalidation chủ động hoặc xác minh trực tuyến theo chính sách.
- Khi AS timeout, **không tự kéo dài cache đã hết TTL**. Nếu còn cache hợp lệ, chỉ dùng theo policy đã phê duyệt và tiếp tục kiểm tra quyền nghiệp vụ.

**Ví dụ giả định:** RS cache `orders.read` trong 20 giây. AS thu hồi T1 sau 5 giây. RS có thể vẫn dựa vào cache `active: true` trong phần TTL còn lại nếu không có invalidation; đây là **độ trễ thực thi thu hồi**, không có nghĩa AS chưa thu hồi. Cần đo và công bố **SLO độ trễ thu hồi/đổi quyền**, không chỉ cấu hình TTL một cách tùy ý.

## 13. Lỗi HTTP khi token không có scope đã cấp phù hợp

Trong **Bearer Token Usage (RFC 6750)**, API nên phân biệt các lỗi:

| Tình huống | Phản hồi thường gặp | Ý nghĩa |
| --- | --- | --- |
| Thiếu Bearer credential | `401 Unauthorized` và Bearer challenge | Client chưa trình token |
| Token đã hết hạn/thu hồi hoặc introspection `active: false` | `401 invalid_token` | Token không có hiệu lực |
| Token `active: true`, đúng audience nhưng thiếu scope của endpoint | `403 insufficient_scope` | Token không có đủ quyền thực cấp |
| Scope đủ nhưng không có quyền đọc đối tượng/tenant | `403` hoặc `404` theo chính sách | Quyền nghiệp vụ từ chối |
| Introspection timeout, không có cache hợp lệ | Có thể `503 Service Unavailable` | **Chưa xác minh được** token |
| Client yêu cầu scope không được AS hỗ trợ/phê duyệt tại token endpoint | `invalid_scope` hoặc lỗi grant/policy tương ứng | Lỗi **cấp quyền**, chưa có token cho RS |

Ví dụ token hợp lệ nhưng không được cấp `orders.write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Giá trị `scope` trong challenge cho biết phạm vi cần thiết nếu API **có thể công bố an toàn**. Không tiết lộ policy nhạy cảm hoặc dữ liệu người dùng ngoài cần thiết. Nếu token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Khi thiếu scope, client không nên lặp lại cùng token vô hạn; có thể phải khởi động luồng xin quyền bổ sung nếu AS và ứng dụng hỗ trợ. Khi AS unavailable, không được “sửa” bằng cách coi token có mọi scope; lỗi hạ tầng cần timeout/retry/backoff, circuit breaker và metric riêng.

## 14. Những lỗi thiết kế scope thường gặp

| Lỗi | Hậu quả | Biện pháp |
| --- | --- | --- |
| AS luôn cấp nguyên `scope` client yêu cầu | Client có thể được cấp vượt quyền | Kiểm tra client, grant, consent, audience và policy |
| AS không trả scope thực cấp khi giảm quyền | Client hiểu nhầm token có quyền rộng | Thực hiện quy tắc token response của RFC 6749 |
| RS tin `scope` ở request body/header của client | Client tự nâng quyền | Chỉ lấy từ metadata AS đã xác minh |
| RS dùng so khớp chuỗi con | `orders.read_all` bị nhận nhầm `orders.read` | Parse chính xác thành tập scope |
| Tự coi `write` bao hàm `read` | Tăng quyền ngoài policy | Định nghĩa quy tắc AND/OR tường minh |
| RS kiểm scope mà bỏ audience | Token của API khác được chấp nhận | Kiểm `aud` chính xác trước khi cấp quyền |
| Có scope là được xem mọi bản ghi | Lỗi BOLA/IDOR giữa các tenant | Kiểm tra ownership/tenant/object authorization |
| Refresh token cấp scope ngoài grant ban đầu | Escalation qua refresh | Kiểm tra phạm vi đã cấp và chính sách hiện tại |
| Cache `active: true`/scope quá lâu | Thu hồi quyền có hiệu lực chậm | TTL, invalidation, kiểm tra quyền động |
| AS timeout thì cho qua mặc định | Fail-open khi không có xác minh | Không cấp quyền khi thiếu căn cứ đáng tin |
| Đặt scope vào chuỗi opaque có thể đoán hoặc ghi token raw vào log | Lộ thông tin hoặc bearer credential | CSPRNG và tách metadata, redaction |
| Đưa mọi quyền của hệ thống vào một scope `admin` không kiểm soát | Phạm vi thiệt hại lớn khi lộ token | Least privilege, audience hẹp, TTL thích hợp |

## 15. Tình huống xuyên suốt: chỉ được cấp quyền đọc đơn

Ứng dụng `sales-portal` yêu cầu quyền đọc và ghi đơn hàng, nhưng người dùng chỉ phê duyệt quyền đọc. AS phát hành một **opaque access token T1**, metadata có `aud=orders-api`, `scope=orders.read` và thời hạn 15 phút.

1. **Đề nghị**: client xin `orders.read orders.write` cho `orders-api` qua grant hợp lệ.
2. **Quyết định**: AS đối chiếu client, consent, subject và resource, xác định chỉ cấp `orders.read`.
3. **Phát hành**: AS sinh T1 bằng CSPRNG, lưu scope thực cấp, audience, hạn và trạng thái, trả token response **có `scope=orders.read`** vì khác scope yêu cầu.
4. **Gọi GET**: client gửi `Authorization: Bearer T1` tới `GET /orders/42`; RS introspect, thấy `active: true`, `scope=orders.read`, audience đúng, rồi kiểm tra người dùng có quyền trên đơn `42` hay không.
5. **Gọi POST**: client dùng T1 cho `POST /orders`. Token vẫn có thể `active: true`, nhưng thiếu `orders.write`; RS trả `403 insufficient_scope`.
6. **Rút quyền**: AS thu hồi T1 vì người dùng bị gỡ quyền hoặc phiên bị khóa. Introspection mới trả `active: false`; RS phải từ chối sau khi nhận trạng thái mới. Nếu có cache còn TTL, độ trễ thu hồi phụ thuộc chính sách cache/invalidation.
7. **Client làm mới**: nếu refresh grant còn hợp lệ, AS chỉ có thể cấp T2 với scope nằm trong phạm vi được phép ở thời điểm mới, không tự cấp `orders.write` để bù lỗi `403`.

### Bảng kiểm thử

| Test | Kỳ vọng |
| --- | --- |
| Requested `read write`, granted `read` | Token response phản ánh `scope=read` thực cấp |
| `GET /orders/42`, T1 có `orders.read`, user có quyền | Được xử lý sau mọi kiểm tra |
| `POST /orders`, T1 chỉ có `orders.read` | `403 insufficient_scope` |
| `GET /orders/42`, token có `orders.read_all` nhưng không có `orders.read` | Không qua kiểm tra scope chính xác |
| `GET /orders/42`, token có `orders.write` nhưng không có `orders.read` | Không tự coi write bao hàm read |
| T1 có `orders.read` nhưng audience `billing-api` | Từ chối sai audience |
| T1 có scope/audience đúng nhưng người dùng thuộc tenant khác | Từ chối quyền đối tượng |
| Introspection `active: true` nhưng thiếu `scope` bắt buộc | Từ chối, không mặc định toàn quyền |
| AS trả `active: false` | `401 invalid_token` |
| AS timeout, không có cache hợp lệ | Không cho truy cập; xử lý lỗi phụ thuộc |
| AS rút quyền nhưng RS còn cache `active: true` | Kiểm tra độ trễ thu hồi theo TTL/invalidation đã phê duyệt |
| Client refresh xin thêm scope ngoài grant cũ | AS từ chối mở rộng quyền |
| Token/raw Authorization header đi qua log | Test redaction phải phát hiện và chặn |

## 16. Checklist và câu hỏi tự kiểm tra

Trước khi đưa hệ thống vào production, hãy xác nhận:

- AS **phân biệt requested và granted scope**, xác minh client/grant/consent/policy trước khi cấp.
- Nếu scope đã cấp khác scope yêu cầu, **token response công bố scope thực cấp** theo RFC 6749.
- Default scope, grant type và quy tắc xử lý scope không hợp lệ được định nghĩa và kiểm thử rõ.
- Opaque token được sinh ngẫu nhiên mật mã; scope được lưu như metadata AS, không cần nhúng vào raw token.
- AS bảo vệ introspection endpoint; RS chỉ tin metadata từ AS đáng tin cậy hoặc cache còn hạn.
- RS kiểm tra **`active`, audience, scope theo method/operation và quyền trên tài nguyên/tenant** trước khi cho phép.
- Scope được parse thành tập theo dấu cách ASCII; không substring, wildcard hoặc hierarchy ngầm.
- Refresh/token exchange không làm tăng scope ngoài phạm vi đã được ủy quyền/chính sách mới.
- Token hết hạn hoặc bị thu hồi không được chấp nhận dù scope từng hợp lệ.
- Cache có TTL và SLO thu hồi quyền phù hợp; khi AS unavailable, không tự cấp quyền do thiếu dữ liệu.
- Các lỗi `invalid_scope` ở AS, `invalid_token` và `insufficient_scope` ở RS được phân loại rõ.
- Access token, refresh token, header `Authorization` và dữ liệu nhạy cảm được redaction trong log/trace/audit.

**Câu hỏi tự kiểm tra:**

1. Nếu client yêu cầu `orders.read orders.write` nhưng AS chỉ cấp `orders.read`, client và RS phải dựa vào thông tin nào?
2. Khi nào trường `scope` trong token endpoint response là bắt buộc theo RFC 6749?
3. Tại sao token introspection `active: true` không đủ cho phép `POST /orders`?
4. Scope `orders.write` có mặc nhiên bao hàm `orders.read` không? Vì sao?
5. Nếu introspection không trả `scope` cho endpoint cần `orders.read`, RS nên làm gì?
6. Vì sao scope đúng mà audience sai vẫn phải bị từ chối?
7. Khi một quyền bị thu hồi nhưng RS có cache introspection cũ, cần đo/giới hạn điều gì?
8. Một refresh request có được xin scope chưa nằm trong grant đã cấp ban đầu không?

**Ghi nhớ:** **scope đã cấp** là quyết định ủy quyền của Authorization Server tại thời điểm phát hành access token, có thể **hẹp hơn** scope client yêu cầu. Với opaque token, phạm vi này được AS giữ như metadata và RS nhận qua introspection được xác thực. RS chỉ cho phép khi **token đang hoạt động, audience đúng, scope thực cấp đáp ứng policy và chủ thể được quyền đối với tài nguyên**. Việc refresh, thu hồi, cache và xử lý lỗi hạ tầng phải giữ nguyên các ranh giới đó, không bao giờ mặc định cho phép khi không đủ căn cứ.

**Tài liệu chuẩn tham khảo:** RFC 6749 (The OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7636 (Proof Key for Code Exchange); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8693 (OAuth 2.0 Token Exchange); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
