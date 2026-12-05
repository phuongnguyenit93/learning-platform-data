# Ẩn client information khi dùng opaque access token: giảm lộ metadata nhưng vẫn xác thực đúng

Trong OAuth 2.0, một **client** là ứng dụng yêu cầu quyền truy cập tài nguyên; Authorization Server (AS) cấp access token, còn Resource Server (RS) kiểm tra token khi API được gọi. **Ẩn client information** là thiết kế giảm mức độ thông tin về **ứng dụng, tổ chức, tenant, người dùng và mối quan hệ ủy quyền** bị bộc lộ cho những thành phần không thực sự cần biết. Mục tiêu không phải biến client thành “vô danh hoàn toàn”, mà là **giới hạn khả năng quan sát và liên kết dữ liệu** theo đúng vai trò, mục đích và phạm vi truy cập.

Với **opaque access token**, chuỗi token không phải một payload claim có thể tự giải mã: AS giữ metadata như `client_id`, `sub`, `scope`, `aud`, `exp` và trạng thái thu hồi. RS thường xác minh qua **OAuth 2.0 Token Introspection (RFC 7662)**. Đây là cơ hội để AS **chỉ trả metadata cần thiết cho RS đó**, thay vì phát một token tự mô tả chứa quá nhiều thông tin đến mọi bên nhận token. Tuy nhiên, tính opaque **không mặc nhiên che giấu mọi thông tin**: RS vẫn thấy raw token, endpoint API, dữ liệu request; proxy/log có thể thấy yêu cầu; AS vẫn nắm mapping token → client và có thể bộc lộ thông tin qua introspection nếu cấu hình sai.

Bài thuộc chương **Privacy** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, kết nối quyền riêng tư với scope, audience, thời hạn, thu hồi, introspection, caching và khả năng chịu lỗi. Phần lớn các cơ chế giảm lộ thông tin bên dưới là **quyết định thiết kế ứng dụng/AS–RS contract**, không phải một tùy chọn chung bắt buộc của chuẩn OAuth.

> **Điểm cần nhớ:** **`client_id` thường là định danh công khai, không phải client secret.** Vì vậy, “ẩn client information” không đồng nghĩa mã hóa `client_id` như một mật khẩu hay bỏ kiểm tra danh tính client. Điều cần bảo vệ có thể là **quan hệ giữa client và user**, client thuộc tổ chức nào, quyền được cấp, lịch sử truy cập, tài nguyên liên quan hoặc thông tin định danh bổ sung mà RS/proxy/bên thứ ba không cần nhận.

## 1. Phân biệt client identifier, client secret và client information

Ba khái niệm có mục đích hoàn toàn khác nhau:

| Dữ liệu | Ví dụ giả | Bản chất | Cách xử lý |
| --- | --- | --- | --- |
| **`client_id`** | `sales-portal` | Định danh OAuth client; **không phải một bí mật** theo RFC 6749 | Cần thiết ở các luồng giao thức; không dùng làm bằng chứng xác thực client |
| **Client secret** | `secret-value-not-shown` | Credential bí mật của confidential client khi sử dụng phương thức phù hợp | Chỉ AS/client được ủy quyền biết; không ghi log, không trả cho RS không cần |
| **Client public key/certificate** | JWK hoặc certificate | Vật liệu công khai để xác minh chữ ký hoặc mTLS identity | Có thể chia sẻ có kiểm soát; private key phải được bảo vệ |
| **Tên ứng dụng và chủ sở hữu** | “Sales Portal — Partner A” | Metadata nhận diện đối tác hoặc ứng dụng | Công bố đúng đối tượng; tránh lộ mối quan hệ kinh doanh không cần thiết |
| **`grant_id`, consent history** | `grant-725` | Liên kết user–client–quyền đã cấp | Thường cần bảo vệ, hạn chế truy vấn/retention |
| **`sub` và tenant của user** | `user-123`, `tenant-9` | Định danh và ngữ cảnh cá nhân/tổ chức | Hạn chế theo RS, tránh liên kết chéo ngoài nhu cầu |
| **Scope/audience/token usage** | `orders.read`, `orders-api` | Phản ánh quyền và bề mặt API client sử dụng | Chỉ công bố scope/audience cần thực thi policy |
| **Raw opaque access token** | `opq_demo_T1` | Bearer credential nếu không sender-constrained | Phải bảo mật như bí mật, bất kể không tự mô tả |

**RFC 6749** nêu `client_id` không phải secret và không được dùng một mình để xác thực client. Ngay cả khi ứng dụng dùng UUID khó đoán làm client ID, một bên nhìn thấy nó không tự có quyền yêu cầu token hoặc gọi API. Nếu bảo vệ chỉ bằng tính “khó đoán” của `client_id`, đó là **thiết kế xác thực sai**.

**Ví dụ quyền riêng tư:** trong một hệ thống phục vụ nhiều đối tác, chỉ biết “user-123 đang dùng `clinic-partner-A` để truy cập `records-api`” đã có thể tiết lộ **mối quan hệ nhạy cảm**, dù chuỗi `clinic-partner-A` tự nó không phải secret. Vì vậy cần bảo vệ **sự kết hợp của các trường**, không chỉ một trường đơn lẻ.

## 2. Mục tiêu quyền riêng tư phải được định nghĩa rõ

“Ẩn thông tin client” không phải một mục tiêu trừu tượng. Cần xác định **ẩn khỏi ai, trường nào, nhằm mục đích gì và trong bao lâu**.

| Bên quan sát | Thường cần biết | Có thể không cần biết |
| --- | --- | --- |
| **End user tại consent UI** | **Ứng dụng thật** đang xin quyền, quyền yêu cầu, nhà cung cấp đã xác minh khi cần | Client secret, internal shard ID, mã triển khai |
| **Authorization Server** | Danh tính client, authentication, grant, token, scope, audience và revocation state | Không nhất thiết toàn bộ dữ liệu nghiệp vụ của RS |
| **Resource Server `orders-api`** | Token active, audience, scope, expiry, subject/client attributes **cần cho authorization** | Client secret, refresh token, tên đối tác đầy đủ nếu không cần |
| **RS khác `billing-api`** | Thông tin của token dành cho nó nếu được phép | Metadata của token chỉ dành cho `orders-api` |
| **API gateway/proxy** | Route, kết quả kiểm tra mà gateway chịu trách nhiệm, correlation ID | Raw token trong log, toàn bộ consent/grant history |
| **Observability/SIEM** | Sự kiện an ninh và thời gian, route template, status, lỗi đã chuẩn hóa | Raw access token, refresh token, toàn bộ client–user graph |
| **Bên thứ ba không được ủy quyền** | Không nên biết trạng thái token hoặc mối quan hệ cấp quyền | `client_id` gắn với user/tenant/token và nội dung introspection |

**Nguyên tắc thiết kế:** dữ liệu được công bố **theo nhiệm vụ**, không phải “có field là trả hết”. Một RS có thể cần `client_id` để áp quota hoặc chính sách từng client; một RS khác chỉ cần `scope`, `aud` và subject alias. Không được cố “ẩn” bằng cách cắt trường mà RS thực sự cần, rồi khiến authorization sai hoặc ngầm cho phép.

## 3. Threat model: thông tin có thể bị suy ra như thế nào?

Một kẻ quan sát không cần lấy được client secret để suy ra quan hệ client–user:

```mermaid
flowchart LR
    C["OAuth client"] -->|"Token request / authorization"| AS["Authorization Server"]
    AS -->|"Opaque token T1"| C
    C -->|"T1 + API request"| GW["Gateway / proxy"]
    GW --> RS["Resource Server"]
    RS -->|"Authenticated introspection"| AS
    AS -->|"active, aud, scope, optional client_id/sub"| RS
    GW -.-> LOG["Proxy/trace logs"]
    RS -.-> LOG
    AS -.-> AUDIT["Authorization/audit data"]
    LOG --> CORR["Correlation & analytics"]
    AUDIT --> CORR
```

**Các đường lộ thông tin:**

1. **Token metadata:** AS introspection trả `client_id`, `sub`, `username`, `aud` hoặc `scope` cho RS không cần chúng.
2. **Token format:** phát JWT chứa claim dễ đọc cho mọi bên cầm token, trong khi chỉ một RS cần xem một phần.
3. **HTTP/OAuth flows:** `client_id` trong authorization request, redirect, frontend telemetry hoặc error log có thể bị gắn với user/session.
4. **Log/trace:** gateway và AS lưu request URL, Authorization header, client ID, grant ID hoặc toàn bộ introspection body.
5. **Phân tích sử dụng:** stable identifiers và timestamps cho phép nối các sự kiện từ nhiều RS.
6. **Error oracle:** introspection hay endpoint quản trị trả thông tin quá chi tiết về token/client có tồn tại hay không.
7. **Cache và thông tin lẫn giữa caller:** cùng một phản hồi introspection giàu metadata được dùng chung cho hai RS với quyền quan sát khác nhau.

**Giả định phạm vi:** attacker có thể là RS đối tác được xác thực nhưng **không có quyền với mọi client**, người có quyền xem log quá rộng, công cụ phân tích bên thứ ba hoặc tác nhân gửi token tự tạo để thăm dò. Hệ thống vẫn phải kiểm thêm trường hợp attacker lấy được raw token, vì opaque bearer credential bị lộ vẫn có giá trị sử dụng.

## 4. Opaque token giúp giảm bộc lộ, nhưng không bảo đảm ẩn danh

Ví dụ bearer token:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

Client và proxy chỉ nhìn thấy **chuỗi opaque T1**, không thể decode trực tiếp `client_id`, `sub` hay scope từ token theo một định dạng JWT chung. AS có thể lưu nội bộ:

```json
{
  "lookup_ref": "hmac-token-fingerprint",
  "client_id": "sales-portal",
  "subject_ref": "user-123",
  "grant_ref": "grant-725",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null
}
```

Đây là **bản ghi minh họa trong AS**, không phải payload có thể giải mã từ `opq_demo_T1`.

**Lợi ích:** AS có quyền lựa chọn metadata trả cho từng RS tại thời điểm introspection và có thể **vô hiệu hóa token** bằng cập nhật trạng thái mà không phải thay raw token.

**Giới hạn:**

- Raw opaque token có thể bị **sao chép/replay** nếu là Bearer, bất kể không decode được.
- RS vẫn thấy API path, IP/network context, thời gian, dữ liệu request và có thể thấy subject khi API trả dữ liệu.
- Cùng một token raw được trình ở nhiều nơi có thể trở thành **stable correlation handle**, dù nội dung không tự mô tả.
- `client_id` còn xuất hiện trong **những OAuth request bắt buộc/phù hợp**, chẳng hạn authorization endpoint; opaque token không xóa phần giao thức đó.
- AS và các nhà vận hành được cấp quyền vẫn biết mapping nội bộ; “ẩn khỏi mọi bên” không thực tế.

**Không mã hóa hay hash `client_id` rồi tuyên bố đã ẩn toàn bộ client information.** Một định danh ổn định hoặc đoán được vẫn có thể bị nối với metadata khác qua logs, thời gian và hành vi.

## 5. So sánh quyền riêng tư giữa opaque access token và JWT

| Tiêu chí | Opaque access token | JWT access token |
| --- | --- | --- |
| Người cầm token đọc được claim bằng decode thông thường? | Thường **không**, vì token không tự mô tả | Với JWT ký **JWS**, payload thường đọc được dù không có khóa ký |
| RS nhận metadata từ đâu? | AS introspection hoặc cơ chế xác minh tin cậy | Token claim sau khi xác minh chữ ký/profile; có thể kết hợp trạng thái online |
| Có giảm claim theo RS được không? | AS có thể **lọc introspection response theo caller** | AS có thể phát **JWT riêng theo audience** với claim tối thiểu |
| Có che được raw token khỏi gateway? | **Không**, gateway đang forward credential vẫn nhìn thấy nó | **Không** |
| Thu hồi sớm qua trạng thái AS | Thường thực hiện qua introspection/cache | JWT kiểm offline không tự biết revoke nếu thiếu cơ chế bổ sung |
| Nguy cơ liên kết metadata | Từ token raw lặp lại, introspection, logs | Từ claim được đọc, `sub`/`client_id`, token raw lặp lại, logs |
| Client secret có an toàn hơn không? | Không phụ thuộc định dạng access token | Không phụ thuộc định dạng access token |

**JWS không đồng nghĩa JWE**: chữ ký bảo vệ tính toàn vẹn/xác thực, **không mã hóa nội dung**. Nếu sử dụng JWT cho RS, nên giảm claim và dùng đúng audience theo profile áp dụng (ví dụ RFC 9068), thay vì phát một JWT chứa toàn bộ tổ chức/đối tác/tenant và hy vọng client không đọc nó.

**Không suy ra opaque token luôn “private hơn” trong mọi hoàn cảnh.** Nếu AS trả `client_id`, `username` và toàn bộ grant history cho mọi introspection caller, quyền riêng tư vẫn bị xâm phạm; ngược lại, JWT claim tối thiểu và audience hẹp có thể giới hạn dữ liệu công bố.

## 6. Introspection RFC 7662: `client_id` là metadata tùy chọn

Với opaque access token, RS có thể gửi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-da-dang-ky-cua-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

Trong **RFC 7662**, `active` là thuộc tính bắt buộc của introspection response; `client_id`, `scope`, `sub`, `aud`, `exp`... là các trường **tùy chọn** theo nhu cầu và quyền của caller. AS phải bảo vệ endpoint bằng **xác thực và phân quyền**, không để bất kỳ client Internet nào dò metadata của token.

Một response giàu metadata có thể là:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "username": "example-user",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Tuy nhiên, nếu `orders-api` chỉ cần **audience, scope, expiry** và một định danh người dùng giả danh do AS cung cấp theo hợp đồng riêng, AS có thể **không trả `client_id` và `username`**:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Hai ví dụ là **minh họa policy khác nhau**, không hàm ý thứ hai luôn đủ cho mọi RS. Nếu RS cần `sub` để bảo vệ đơn hàng của user hoặc cần `client_id` cho **client-level authorization**, bỏ chúng mà không có thuộc tính thay thế đáng tin sẽ khiến RS không thể ra quyết định đúng. RS phải **từ chối khi thiếu dữ liệu bắt buộc**, không mặc định cho phép.

### Phân biệt hai loại “client” trong introspection

- **OAuth client được cấp token**: giá trị `client_id` trong metadata của token, nếu AS chọn công bố.
- **Caller đang gọi introspection**: RS/gateway hoặc OAuth client được AS xác thực tại introspection endpoint.

Hai bên **có thể không giống nhau**. Credential của RS trong header `Authorization` **không phải** secret của ứng dụng `sales-portal`. Không dùng `client_id` tự khai trong request để quyết định caller có quyền xem metadata.

## 7. Lọc introspection theo caller và audience

Một AS có thể áp dụng **response projection policy** theo identity RS đã xác thực, scope/tài nguyên RS phụ trách, tenant và contract nội bộ.

| Caller introspection | Token `aud` | Quyền xem token | Response nên xét |
| --- | --- | --- | --- |
| `orders-api` | `orders-api` | Được AS cho phép | `active`, `aud`, `scope`, `exp` và field thực sự cần |
| `billing-api` | `orders-api` | Không được phép introspect token của orders | `active:false` hoặc kết quả che thông tin theo policy RFC 7662 |
| `orders-api` | `orders-api`, nhưng cần client-specific fraud policy | Được phép | Có thể thêm `client_id` hoặc **RS-scoped alias** theo hợp đồng |
| Introspection caller chưa xác thực | Bất kỳ | **Không** | Lỗi xác thực HTTP/OAuth phù hợp; **không** tiết lộ trạng thái token |
| Caller được xác thực nhưng không có quyền với token cụ thể | Token không trong phạm vi caller | **Không** | Có thể trả `active:false` để không tiết lộ sự tồn tại |
| Token hết hạn/thu hồi | Bất kỳ | Không còn active | `active:false`, không kèm giải thích nhạy cảm |

**Lưu ý quan trọng:** RFC 7662 cho phép AS trả `active:false` khi token không còn hiệu lực, không tồn tại **hoặc** caller không được phép introspect token cụ thể. Điều này giúp tránh oracle về token. Nhưng **xác thực caller bị lỗi** và **hạ tầng storage lỗi** là những trạng thái khác: **không trả `active:true`**, cũng không nên đánh tráo outage thành token invalid mà gây sai lệch điều tra.

### Luồng tối thiểu hóa dữ liệu

```mermaid
sequenceDiagram
    autonumber
    participant RS as orders-api
    participant AS as Authorization Server
    participant P as Introspection policy
    participant DB as Token + grant store
    RS->>AS: POST introspect T1, xác thực RS
    AS->>AS: Kiểm danh tính, quyền caller và issuer
    AS->>DB: Tra token, exp, revoke, grant state
    DB-->>AS: Internal token metadata có client_id
    AS->>P: Policy theo authenticated caller + token audience
    alt RS được phép và token active
        P-->>AS: Chỉ field RS cần: active, aud, scope, exp
        AS-->>RS: Minimal introspection response
    else Token inactive / caller không có quyền đối với token
        AS-->>RS: active=false
    end
```

**Không chỉ lọc ở gateway output** nếu AS/gateway vẫn ghi response đầy đủ vào log hoặc cache dùng chung. Áp dụng minimization **tại nguồn sinh response**, rồi kiểm các pipeline sao chép sau đó.

## 8. Minh họa chính sách response projection bằng Python

Ví dụ sau diễn đạt **cách quyết định field được tiết lộ**; đây **không phải** endpoint OAuth/HTTP hoàn chỉnh và không thay thế cơ chế introspection tuân chuẩn.

```python
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class IntrospectionCaller:
    rs_id: str                 # Đến từ xác thực mTLS/client credential
    can_view_client_id: bool   # Đến từ policy server-side


def project_for_rs(
    *,
    caller: IntrospectionCaller,
    token_record: dict[str, Any] | None,
    now_epoch: int,
) -> dict[str, Any]:
    # Giả định caller đã được xác thực và phân quyền gọi endpoint.
    # Token lookup failure vì DB unavailable phải raise/lỗi hạ tầng,
    # KHÔNG đưa token_record=None để giả là token không tồn tại.
    if token_record is None:
        return {"active": False}

    aud = token_record.get("aud")
    allowed_audiences = (
        [aud] if isinstance(aud, str)
        else aud if isinstance(aud, list) else []
    )
    if caller.rs_id not in allowed_audiences:
        # Caller không được phép biết metadata token dành cho RS khác.
        return {"active": False}

    exp = token_record.get("exp")
    if (
        token_record.get("revoked_at") is not None
        or token_record.get("grant_active") is not True
        or not isinstance(exp, int)
        or now_epoch >= exp
    ):
        return {"active": False}

    # Các field này được RS cần theo contract của ví dụ.
    scope = token_record.get("scope")
    if not isinstance(scope, str):
        return {"active": False}

    response: dict[str, Any] = {
        "active": True,
        "aud": caller.rs_id,
        "scope": scope,
        "exp": exp,
    }
    if caller.can_view_client_id:
        client_id = token_record.get("client_id")
        if not isinstance(client_id, str) or not client_id:
            return {"active": False}
        response["client_id"] = client_id
    return response
```

Để vận hành thật, AS cần: xác thực RS qua mTLS/client credential, **policy per caller/token**, kiểm issuer, token format, token binding, client/grant state, hạn chế lỗi và rate limit, audit, storage consistency, JSON schema và hợp đồng thiếu trường. `can_view_client_id` là **quyền do AS cấp**, **không phải** Boolean mà RS tự gửi trong body.

**Điểm an ninh:** nếu RS bắt buộc phải kiểm `client_id` hoặc phân quyền theo user, response tối giản phải được **mở rộng có kiểm soát** hoặc có một **RS-scoped attribute** phù hợp. Đừng che thông tin bằng cách bỏ qua authorization.

## 9. Ẩn định danh với RS-scoped alias: giảm liên kết chéo

Nếu hai RS không cần nhận cùng `client_id` thật, AS có thể cân nhắc cấp **bí danh theo RS** để giảm khả năng nối dữ liệu:

```text
Internal AS client identity:
  client_id = "partner-A-internal"

orders-api nhận:
  client_alias = "app_orders_8mN2..."  (không công bố client_id thật)

billing-api nhận:
  client_alias = "app_billing_H7tQ..."  (khác alias orders)
```

**`client_alias` là trường tùy chỉnh theo hợp đồng, không phải `client_id` chuẩn của RFC 7662.** Khi RS thật sự cần client ID để làm quyết định policy interoperable với OAuth, không được tự thay nghĩa trường chuẩn bằng một alias rồi giả định mọi library đều hiểu.

### Mã Python minh họa HMAC alias theo audience

```python
import base64
import hashlib
import hmac


def rs_scoped_client_alias(
    *,
    issuer_id: str,
    rs_id: str,
    internal_client_id: str,
    alias_secret: bytes,
) -> str:
    if not issuer_id or not rs_id or not internal_client_id:
        raise ValueError("Missing issuer, RS or client identity")
    if len(alias_secret) < 32:
        raise ValueError("Alias secret must be strong")

    # Length-prefix các phần giúp tránh ambiguity khi nối chuỗi.
    pieces = [
        issuer_id.encode("utf-8"),
        rs_id.encode("utf-8"),
        internal_client_id.encode("utf-8"),
    ]
    message = b"client-alias-v1\x00" + b"".join(
        len(part).to_bytes(4, "big") + part for part in pieces
    )
    digest = hmac.new(alias_secret, message, hashlib.sha256).digest()
    encoded = base64.urlsafe_b64encode(digest[:18]).rstrip(b"=").decode("ascii")
    return "app_" + encoded
```

HMAC ở đây là **bí danh giả danh hóa (pseudonymization)**, **không phải ẩn danh tuyệt đối**:

- Cùng RS vẫn thấy **alias ổn định**, có thể liên kết nhiều request/token của một client.
- AS có thể tra mapping; nếu alias secret lộ, những client ID dễ đoán có thể bị thử và nối ngược.
- RS có thể suy danh tính qua hành vi ứng dụng, thời gian hoặc dữ liệu ngoài băng, dù alias khác.
- Alias key cần secret manager, quyền truy cập, version và rotation/migration; đổi key có thể làm mất continuity trong quota/audit.
- Nếu một đối tác được phép xem tên client thật vì contract/pháp lý, alias không được thay thế thông tin bắt buộc.

**Không dùng alias làm client authentication credential**: bí danh không phải secret và không thay chữ ký, client secret, mTLS hoặc chứng nhận AS.

## 10. Scope, audience và privacy: không tối thiểu hóa mù quáng

Mục tiêu privacy đôi khi xung đột với **nghĩa vụ phân quyền**. AS phải cấp token cho đúng RS và quyền, dù muốn che thông tin client.

| Metadata | Có thể tiết lộ điều gì? | Khi nào RS cần? | Hướng giảm lộ |
| --- | --- | --- | --- |
| **`aud`** | API/hệ thống client đang dùng | **Thông thường cần** để chống dùng token sai RS | Chỉ cấp audience cần thiết, không phát token đa-RS vô cớ |
| **`scope`** | Năng lực/nhóm hành động mà client đã được cấp | **Cần** để bảo vệ operation | Scope tối thiểu; không lộ unrelated grants |
| **`sub`** | Định danh người dùng hay chủ thể | Cần khi có user/resource authorization | RS-scoped subject identifier hoặc thuộc tính được bảo vệ nếu contract cho phép |
| **`client_id`** | Danh tính OAuth client đã được cấp token | Cần khi client-specific authorization, fraud, audit, rate limit | Chỉ trả cho RS có nhu cầu, hoặc dùng alias nếu phù hợp |
| **`username`, email** | Định danh trực tiếp user | Hiếm khi cần chỉ để kiểm token active | Không trả theo mặc định |
| **Grant/consent history** | Quan hệ người dùng và ứng dụng qua thời gian | Thường không cần trong introspection của từng request | Chỉ ở API quản trị riêng, có authorization và audit |
| **Key thumbprint `cnf`** | Thông tin khóa/chứng chỉ và khả năng liên kết | **Cần nếu** token sender-constrained | Chỉ cho RS thực thi DPoP/mTLS, hạn chế key reuse không cần thiết |

**Audience không thể bị bỏ** chỉ để che client information nếu RS dựa vào nó để chống confused-deputy. Nếu `scope` bị bỏ khỏi introspection mà RS cần nó để bảo vệ API, RS phải **từ chối**, không giả định token có mọi quyền.

Theo **RFC 8707**, tham số `resource` do client gửi là **yêu cầu resource indicator**, không tự chứng minh audience cuối cùng đã cấp. AS quyết định audience thực tế và RS kiểm với expected audience từ cấu hình tin cậy.

## 11. Privacy khi một token bị trình ở nhiều Resource Server

Một opaque token T1 có thể trở thành **linkable identifier** nếu cùng chuỗi được forward tới nhiều RS. Ngay cả khi AS không trả `client_id`, RS A và RS B có thể đối chiếu raw token được nhìn thấy qua log hoặc hợp tác ngoài phạm vi đã phê duyệt.

```text
Thiết kế dễ bị linkability:
  Client -> API A: token T_SHARED
  Client -> API B: token T_SHARED
  A và B có thể nhận thấy cùng chuỗi token nếu được nhìn thấy raw T_SHARED.

Thiết kế giảm liên kết:
  Client -> API A: token T_A, aud=A
  Client -> API B: token T_B, aud=B
  AS gắn metadata riêng theo token/audience/grant policy.
```

**Thực hành:** ưu tiên **audience-restricted token** và không phát access token dùng chung cho tất cả API nếu không cần. Nếu service A phải gọi B thay client, có thể cần **Token Exchange (RFC 8693)** hoặc luồng ủy quyền khác được AS kiểm soát, thay vì chuyển T_A sang B. Token mới chỉ có quyền hợp lệ, audience đúng và actor/delegation info theo policy.

**Giới hạn:** tách token theo audience không xóa hoàn toàn khả năng liên kết, vì user identity, timing, IP, device signals và business events vẫn có thể tương quan. Mục tiêu là **giảm dữ liệu và tăng giới hạn mục đích**, không tuyên bố anonymous tuyệt đối.

## 12. Consent UI: quyền riêng tư không có nghĩa giấu client khỏi người dùng

Một số thiết kế hiểu nhầm “ẩn client information” thành **không hiện tên ứng dụng xin quyền trên màn hình consent**. Điều này gây hại cho khả năng người dùng đưa ra quyết định có thông tin.

Ví dụ một consent screen đúng mục đích:

```text
Ứng dụng được xác minh: Sales Portal
Nhà phát triển/đối tác: Example Partner
Xin quyền:
  - Đọc danh sách đơn hàng (orders.read)
Tài nguyên: Orders API
Lựa chọn: Cho phép / Từ chối
```

**End user cần biết ứng dụng nào xin quyền**, mức quyền và ngữ cảnh cấp quyền theo thiết kế/chuẩn áp dụng. Ẩn thông tin client khỏi RS không cho phép che giấu bên nhận quyền khỏi user.

Các điểm phòng thủ:

- Tên ứng dụng, logo, redirect URI và publisher metadata phải đến từ **client registration được AS quản lý/kiểm chứng**; không hiển thị một tên tự khai thiếu kiểm tra như dấu chứng thực.
- User không nên bị lừa bởi tên ứng dụng gần giống client tin cậy hoặc logo chưa được xác minh.
- Màn hình quản lý **Ứng dụng đã kết nối** phải cho user biết client nào đang có quyền và cách **thu hồi**.
- Không hiển thị **client secret, token raw, internal grant ID, private key**.
- Khi liên kết tổ chức/đối tác nhạy cảm, bảo vệ consent history khỏi các RS và bên vận hành không cần biết, **không che khỏi chính người dùng có quyền quản lý**.

**Privacy phải đi cùng transparency và khả năng kiểm soát**, không phải cố giấu danh tính ứng dụng đang xin dữ liệu.

## 13. Authorization request và các URL chứa client metadata

OAuth Authorization Code flow thông thường có `client_id` trong request tới authorization endpoint:

```http
GET /authorize?response_type=code&client_id=sales-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders.read&state=<opaque-state> HTTP/1.1
Host: auth.example.test
```

**`client_id` ở đây là thành phần giao thức bình thường**, khác hoàn toàn với **`access_token` trong URI query của protected API** (bị RFC 9700 cấm đối với OAuth client theo phương thức Bearer query cũ). Không xây một policy “cấm mọi query có client_id” vì tưởng đó là access-token leakage.

Tuy nhiên, query của authorization request có thể bị gắn với:

- User session, IP, device signal và thời điểm truy cập AS.
- `redirect_uri` cho thấy ứng dụng/đối tác nào đang hoạt động.
- Scope cho biết ứng dụng muốn yêu cầu dữ liệu gì.
- Log CDN/WAF, browser history hoặc analytics nếu triển khai thiếu bảo vệ.

Nên giới hạn logging raw authorization URL và `state`; `state` là dữ liệu chống CSRF/đối chiếu flow, có thể mang giá trị nhạy cảm nếu client dùng sai. Không đưa user email, tenant secret hay quyền nội bộ vào `state` plaintext chỉ vì OAuth cho phép chuỗi tùy ý.

**PKCE (RFC 7636)** bảo vệ Authorization Code flow khỏi một số hình thức chiếm code, **không tự ẩn client identity** khỏi authorization endpoint hoặc các proxy đã nhìn thấy request. OAuth client vẫn cần đăng ký và sử dụng `redirect_uri`, `state` và PKCE đúng.

## 14. Proxy, logging và telemetry: ẩn client–user association

Thông tin riêng tư có thể lộ **mà không cần raw token**. Ví dụ log có:

```text
2026-12-05T09:30:00Z client_id=clinic-partner-A
sub=user-123 route=/medical-records/42
```

Nó cho phép bên đọc log suy ra quan hệ giữa một user và ứng dụng/loại dữ liệu. Vì vậy cần hai lớp:

1. **Credential secrecy:** không ghi raw access/refresh token, Authorization header, client secret, DPoP proof hoặc form body có credential.
2. **Metadata privacy:** tránh kết hợp `client_id`, `sub`, tenant, endpoint nhạy cảm, email và full URL trong telemetry phổ biến khi không cần.

| Nguồn log | Dữ liệu nên giữ | Dữ liệu cần hạn chế |
| --- | --- | --- |
| Reverse proxy | Request ID, method, route template, status, latency | Raw Authorization, token trong query, full sensitive URL |
| API gateway | Result category, authenticated RS/client **category** nếu cần | Client–user mapping trong tất cả request logs |
| AS token endpoint | Grant type, policy outcome, client reference được bảo vệ, correlation ID | Raw refresh token, client secret, authorization code |
| AS introspection | Caller category, active/inactive outcome, latency | Token raw, full `client_id/sub` trong high-volume logs |
| Business audit | Actor, action, resource, client context **đủ chứng minh** | Sao chép metadata không liên quan, quyền truy cập rộng không kiểm soát |
| Metric/telemetry | Đếm lỗi, latency, route group, anonymized labels | Token fingerprint, user/client ID làm metric label high-cardinality |

**Audit và privacy không loại trừ nhau:** audit cho điều tra an ninh có thể cần client identity chính xác, nhưng phải là kho **phân quyền riêng, có mục đích, retention và truy vết truy cập**. Không dùng một log toàn quyền cho cả dashboard marketing, debugging và điều tra an ninh.

### Không thể sửa toàn bộ nguy cơ bằng một regex

Client ID hoặc subject có thể nằm trong URL, request body, trace attributes, error message, event name, database query log, support ticket hay screenshot. **Ưu tiên allowlist field tại nguồn phát sự kiện**; redaction tại collector là lớp thứ hai, không thay thế chính sách thu thập.

## 15. Caching introspection: tránh rò metadata qua caller khác

Nếu introspection response được **lọc theo RS caller**, cache phải giữ đúng **ngữ cảnh quyền quan sát**. Sai lầm nguy hiểm:

```text
RS-A introspect T1 -> nhận client_id và sub vì có quyền.
Cache key chỉ = hash(T1).
RS-B introspect T1 -> nhận cache entry RS-A, lộ client_id/sub.
```

Đây là **data disclosure** qua cache, dù token còn hiệu lực và AS đã thực hiện policy chính xác khi tạo response đầu tiên.

**Cache key cần xét:**

- Issuer/AS và token fingerprint được quản lý an toàn.
- **Danh tính caller đã xác thực** hoặc tập quyền/projection policy tương đương.
- Audience/resource khi metadata thay đổi theo RS.
- Policy version nếu quy tắc hiển thị field thay đổi.
- TTL/expiration và trạng thái revoke/invalidation tương thích SLO.

Ví dụ khái niệm:

```text
cache_key = (
    issuer_id,
    rs_caller_identity,
    authorization_policy_version,
    HMAC(cache_key_secret, raw_token)
)

cache_value = {
    active,
    approved_metadata_projection,
    expires_no_later_than_policy_and_token_exp
}
```

**Không coi cache key này là chuẩn RFC**, và đừng log/cache key fingerprint trong metric labels. Nếu một RS không có quyền xem metadata, AS có thể trả `active:false` theo RFC 7662; cache của RS khác không được làm lộ response giàu thông tin.

Khi AS hoặc token store **timeout**, không được tái sử dụng response đã hết TTL hoặc chuyển `active:false` thành `active:true`. Cache privacy và revocation correctness cùng cần được kiểm.

## 16. Client information trong errors, denial responses và oracle

Một endpoint có thể tiết lộ client bằng **thông báo lỗi** chứ không cần response thành công:

```json
{
  "error": "invalid_token",
  "details": "Token belongs to client sales-portal, user-123"
}
```

**Đây là phản hồi không nên công bố công khai.** Người gọi có thể dò quan hệ client–user từ nhiều request hoặc sử dụng token bị lộ để thăm dò identity.

| Điểm vào | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| Protected API RS | Trả client ID và user khi token không hợp lệ | Dùng challenge `invalid_token`/`insufficient_scope` thích hợp, hạn chế lý do nội bộ |
| Introspection | Đáp trạng thái/metadata cho caller không có quyền | Caller authentication + authorization; `active:false` cho token ngoài phạm vi |
| OAuth revocation endpoint | Tiết lộ token tồn tại qua 200/404 khác biệt | RFC 7009 trả **HTTP 200** cho token đã revoked/không hợp lệ trong ngữ cảnh client request hợp lệ |
| Consent/grant management API | Đoán `grant_id` để biết user dùng ứng dụng nào | Kiểm tra ownership, hạn chế enumeration và trả lỗi phù hợp |
| Client registration/management | Publicly enumerate nhạy cảm partner/tenant metadata | AuthN/AuthZ, giới hạn field, rate limits theo policy |
| WAF/gateway error page | Lặp raw URL, Authorization hoặc client info | Generic error response + correlation ID, không echo secrets |

**Không đánh tráo trạng thái:** AS introspection caller **chưa xác thực** phải bị từ chối theo cơ chế xác thực; token không hoạt động hoặc caller không có quyền biết token **có thể** nhận `active:false`; lỗi DB hoặc AS unavailable là **lỗi hạ tầng**, không phải bằng chứng token không tồn tại.

### Độ trễ và enumeration

Ngay cả khi response ẩn `client_id`, sự khác biệt lớn về **status, response size và latency** có thể giúp suy luận khi lặp nhiều lần. Áp dụng rate limits, thống nhất lỗi công khai, không tiết lộ internal shard/tenant hoặc client name, đồng thời theo dõi dò tìm. Không khẳng định hệ thống “constant-time tuyệt đối” chỉ nhờ một nhánh `return {"active": false}`.

## 17. Token binding cũng có thể tạo định danh có thể liên kết

Với sender-constrained token, RS cần xác minh khóa của bên trình token:

- **DPoP (RFC 9449)**: AS gắn token với **JWK thumbprint** `cnf.jkt`; client ký proof JWT theo request.
- **mTLS (RFC 8705)**: AS gắn token với thumbprint certificate `cnf["x5t#S256"]`; RS kiểm client certificate từ TLS đã xác thực.

Những thumbprint này không phải client secret nhưng **có thể là định danh ổn định** nếu cùng khóa/certificate được dùng ở nhiều audience hoặc nhiều RS. Một RS không cần PoP key metadata không nên nhận nó chỉ để tiện logging.

**Thiết kế cân bằng:**

1. Không bỏ `cnf` nếu RS **bắt buộc cần** để xác minh PoP; thiếu binding metadata thì phải từ chối, không hạ cấp thành Bearer.
2. Hạn chế tái sử dụng cùng key giữa bối cảnh không liên quan **nếu threat model đòi giảm linkability**, nhưng cần AS/client hỗ trợ quản lý nhiều khóa và rotation.
3. Không đưa `jkt`, certificate hash hoặc DPoP proof nguyên vẹn vào analytics/metric labels không cần thiết.
4. Khi đổi khóa/chứng chỉ, token cũ **không tự đổi binding**; cần cấp token mới và xử lý revoke/caching đúng policy.
5. Nếu client hoặc private key bị compromise, PoP không thay thế incident response: attacker có thể ký proof hợp lệ bằng khóa đã lộ.

**Quan trọng:** giảm khả năng liên kết giữa các RS không được làm giảm chất lượng xác minh chữ ký, proof freshness, `jti` anti-replay, `ath` hoặc mTLS trust boundary.

## 18. Lifecycle, retention và quyền truy cập mapping

AS cần ánh xạ token → grant → client để cấp, kiểm tra, thu hồi và điều tra. **Không thể xóa mapping đang cần cho token còn hiệu lực** mà vẫn mong introspection hoạt động đúng; privacy cần được thiết kế theo **vòng đời dữ liệu**.

| Giai đoạn | Metadata cần giữ | Biện pháp privacy |
| --- | --- | --- |
| **Client registration** | Client ID, phương thức xác thực, redirect URI, publisher/profile | Phân quyền registry; không công bố internal notes/secret |
| **Authorization/consent** | User–client–scope/audience và thời điểm chấp thuận | Giới hạn truy cập quản trị; user được xem đúng grant của mình |
| **Token issuance** | Token lookup fingerprint, client/grant, exp, audience/scope, binding | Không lưu raw bearer secret không cần; mã hóa và phân quyền token store |
| **Introspection** | Trạng thái token và field RS được quyền xem | Projection theo caller và audience, cache partition theo quyền |
| **Revocation** | Trạng thái revoked, version và event để chống hồi sinh | Không phát lộ lý do nhạy cảm ra response; audit truy cập riêng |
| **Expiration/cleanup** | Dữ liệu cần giữ đến khi token không còn có thể được dùng và retention đáp ứng yêu cầu | Dọn theo TTL/retention, không giữ lịch sử đầy đủ vô hạn |
| **Incident response** | Bằng chứng phục vụ điều tra được phê duyệt | Retention/legal hold theo chính sách, quyền đọc kiểm soát |

**HMAC lookup fingerprint** của token giúp tránh lưu raw bearer secret nhưng không phải một phép “xóa sạch tính nhạy cảm”. Nếu dùng fingerprint ổn định để nối logs/analytics, nó vẫn cho phép linkability. Không đưa raw token hay fingerprint vào metric labels và hệ thống bên thứ ba không được phép.

**Privacy by design** cần ràng buộc với quy định dữ liệu đang áp dụng, chính sách retention, yêu cầu audit và quyền của người dùng; các mốc thời gian cụ thể tùy bối cảnh, không có một TTL toàn cầu do OAuth quy định.

## 19. Phân quyền RS theo client mà vẫn giới hạn rò rỉ

Có những trường hợp **RS thực sự cần biết client nào đang gọi**:

- Áp quota/usage budget theo đối tác.
- Chỉ một số client được phép gọi endpoint quản trị.
- Áp fraud policy hoặc yêu cầu hợp đồng theo client.
- Audit một hành động nghiệp vụ cần chứng minh actor ứng dụng.
- Phân biệt **Client Credentials token** với delegated user token theo policy.

Khi đó, **không xóa `client_id` một cách máy móc**. Có ít nhất ba phương án:

| Phương án | Khi phù hợp | Điều kiện an ninh/privacy |
| --- | --- | --- |
| **Trả client_id thật** | RS có quyền và nghĩa vụ dùng danh tính thật | Introspection caller authorization, logs/retention giới hạn |
| **Trả RS-scoped alias** | RS chỉ cần quota/grouping ổn định, không cần tên thật | Contract tùy chỉnh, alias mapping, policy key rotation, không dùng alias như secret |
| **AS/gateway thực thi client policy trước** | RS chỉ cần kết quả policy đã được bảo vệ | Assertion/decision có ràng buộc caller, route, TTL; RS vẫn kiểm quyền nghiệp vụ |

**Ví dụ Client Credentials:** token không có user resource owner trong request theo cùng nghĩa delegated token; `sub` có thể gắn client/principal tùy profile. Nếu RS gán mọi token cho “user-123” hoặc coi thiếu `sub` là lỗi không thể phân quyền, kiến trúc có thể sai. Phải có hợp đồng rõ giữa AS và RS về **client principal, user principal và delegation**.

Ngược lại, nếu token thay mặt user và RS cần bảo vệ `/users/{id}/orders`, chỉ có client alias chưa đủ: RS phải nhận một **subject/tenant claim đáng tin** hoặc lấy quyền qua nguồn riêng, rồi kiểm ownership/authorization.

## 20. Khả năng chịu lỗi không được đánh đổi privacy

Hệ thống phân tán thường có lỗi AS introspection, cache hoặc replica. Không dùng lỗi đó để **trả nhiều metadata hơn** nhằm “debug” hoặc “đảm bảo availability”.

| Tình huống | Điều biết chắc | Hành vi phù hợp |
| --- | --- | --- |
| AS trả `active:true`, field đúng policy | Token còn active tại thời điểm xác minh và RS có metadata đủ theo hợp đồng | RS kiểm audience/scope/PoP/quyền |
| AS trả `active:false` | Token không được công nhận trong ngữ cảnh caller | Từ chối; không lộ client name/subject trong lỗi |
| AS storage timeout | Chưa xác minh được token | Lỗi phụ thuộc; **không cấp quyền**, không log raw token |
| Introspection response thiếu client field mà RS bắt buộc cần | Thiếu dữ liệu phân quyền | Từ chối hoặc dùng nguồn policy tin cậy khác; không suy đoán |
| RS-A cache có field riêng, RS-B request | Cache không được dùng chéo | Tạo projection cho B hoặc `active:false` theo quyền |
| Cache hết hạn nhưng AS đang lỗi | Bằng chứng cũ không còn trong policy TTL | Không kéo dài TTL ngầm; có thể `503` |
| Revocation commit nhưng RS cache active cũ | Staleness trong cửa sổ được thiết kế | Giới hạn theo SLO thu hồi, invalidation nếu yêu cầu |
| Debug mode khi incident | Cần tìm nguyên nhân | Dùng correlation ID, synthetic token và controlled audit, không bật full token/client–user dump |

**Fail-closed** liên quan đồng thời đến xác thực **và** privacy: khi hệ thống thiếu bằng chứng xác minh/ủy quyền hoặc không thể áp dụng metadata projection, mặc định **không cấp quyền và không công bố thông tin nhạy cảm**.

## 21. Tình huống xuyên suốt: cùng client dùng hai RS

Giả sử một công ty dùng `sales-portal` (OAuth client C1) xin opaque token để truy cập **Orders API** và **Billing API**. AS lưu client_id thật, user/grant và quyền; các RS có nhu cầu khác nhau.

| Thời điểm | Sự kiện | Thiết kế privacy |
| --- | --- | --- |
| **09:00** | User chấp thuận cho C1 đọc đơn hàng | Consent UI hiển thị **ứng dụng thật** và quyền `orders.read` |
| **09:01** | AS phát T-orders, `aud=orders-api` | Opaque token không mang client metadata tự đọc |
| **09:02** | Orders API introspect T-orders | AS trả `active`, `aud`, `scope`, `exp`; ẩn client_id nếu Orders không cần |
| **09:03** | Billing API nhận nhầm T-orders | AS/RS không công bố metadata Orders; Billing từ chối sai audience |
| **09:04** | AS phát T-billing theo grant/resource được phép | Token riêng với `aud=billing-api`, không reuse T-orders |
| **09:05** | Billing có policy quota theo client | AS trả `client_alias` riêng cho Billing theo contract, không bắt buộc tên thật |
| **09:06** | Telemetry ghi nhiều request | Ghi route template, outcome và correlation ID; không log raw token và client–user pair đại trà |
| **09:07** | User thu hồi grant Orders | AS cập nhật trạng thái; Orders từ chối theo introspection/cache SLO |
| **09:08** | Billing vẫn còn grant hợp lệ riêng | Không tùy tiện thu hồi Billing nếu không thuộc phạm vi user/policy |

**Hai điểm cần nhấn mạnh:**

1. **Privacy và authorization phải nhất quán.** Nếu Billing không được biết chi tiết token Orders, trả `active:false` không được hiểu là lỗi storage; là một quyết định công bố theo quyền caller.
2. **Alias và audience không làm user vô danh tuyệt đối.** Dữ liệu nghiệp vụ có thể vẫn nhận diện user/client; chính sách privacy cần áp dụng cả response data và audit ngoài OAuth metadata.

## 22. Ma trận kiểm thử quyền riêng tư của client information

| Kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| `client_id` xuất hiện ở authorization request theo OAuth | Hệ thống nhận request đúng; không coi client ID là secret |
| Confidential client chỉ gửi client_id, thiếu client authentication hợp lệ | AS không coi client_id là bằng chứng xác thực |
| Client secret bị ghi vào log/trace | Test redaction phát hiện và loại bỏ |
| Public RS `orders-api` chỉ cần audience/scope | Introspection không lộ `client_id`/`username` theo policy |
| RS có client-level authorization thật | Có field client đáng tin/alias được phép; RS không bỏ kiểm tra |
| Caller RS chưa xác thực introspect một token | AS từ chối caller, không công bố metadata |
| Caller RS được xác thực nhưng token thuộc RS khác | Không lộ metadata; `active:false` theo policy RFC 7662 |
| Token đã expired/revoked | `active:false`, không kèm client name |
| Storage timeout | Không giả `active:false`/`active:true`; báo dependency failure |
| RS-A có quyền `client_id`, RS-B không có | Cache của B không nhận projection của A |
| Introspection response không có `scope` nhưng RS cần kiểm scope | RS từ chối, không cho quyền mặc định |
| Token `aud=orders-api` được gửi billing-api | Billing từ chối dù token active tại AS |
| Token shared được dùng ở hai RS | Threat model nhận diện linkability; đánh giá token riêng theo audience |
| RS-scoped alias tính cho Orders và Billing | Hai alias khác nhau cho cùng internal client ID |
| Alias key rotation | Mapping/quota/audit có migration/version, không làm lẫn danh tính |
| Client ID ngắn/dễ đoán và alias HMAC key bị lộ | Security review nhận diện khả năng liên kết hoặc thử dictionary |
| Client alias được gửi như client authentication | AS/RS từ chối vì alias không phải secret/credential |
| DPoP `cnf.jkt` bị bỏ để “ẩn” | RS từ chối token PoP thiếu binding metadata |
| mTLS certificate thumbprint bị ghi vào public metrics | Redaction và quyền truy cập được kiểm |
| Consent UI ẩn tên ứng dụng thật | Test UX/security fail; user phải biết bên xin quyền |
| Consent UI hiển thị logo/tên tự khai không được xác minh | Test phát hiện nguy cơ mạo danh |
| Grant management của user A truy vấn grant user B | Bị từ chối theo ownership, không lộ client relationship |
| Lỗi RS tiết lộ `client_id`, `sub` khi token không hợp lệ | Lỗi công khai không chứa metadata nhạy cảm |
| RFC 7009 revocation token không hợp lệ trong request client hợp lệ | HTTP 200 theo hợp đồng chuẩn, tránh existence oracle |
| Trace/analytics ghi raw URL/Authorization/subject-client pair | Test data minimization phát hiện vi phạm |
| Xóa token store sau expiry nhưng audit retention còn yêu cầu | Cleanup bảo toàn chính sách audit hợp lệ, không giữ dữ liệu không cần |
| BFF/gateway giả identity header từ Internet | Backend không tin client-provided metadata |
| Cache introspection của RS hết TTL khi AS outage | Không fail-open và không trả metadata từ cache quá hạn |
| Client Credentials token không có user subject như delegated flow | RS áp policy phù hợp loại grant, không đoán user |
| Access token revoked nhưng RS còn positive cache | Độ trễ từ chối trong SLO đã phê duyệt |

**Kiểm thử cần chạy với token, người dùng, client và tenant giả trong môi trường được phép**. Không gửi raw production token/client secret hoặc dữ liệu quan hệ người dùng–đối tác vào benchmark, issue tracker hay analytics.

## 23. Checklist thiết kế và câu hỏi tự kiểm tra

**Checklist triển khai:**

- Xác định rõ **client information cần ẩn khỏi ai**: RS khác, proxy, bên thứ ba, người xem log hay endpoint công khai.
- Phân biệt `client_id` (**identifier, thường công khai**) với client secret/private key (**credential phải bảo vệ**).
- Xác định **quan hệ user–client–tenant–grant–audience** nào là dữ liệu nhạy cảm trong bối cảnh hệ thống.
- Opaque token được sinh an toàn, lookup key được bảo vệ; **không lưu/log raw bearer secret** không cần thiết.
- AS introspection xác thực/phân quyền caller, kiểm token active/expiry/revoke, rồi **lọc metadata theo RS và policy**.
- RS không dùng token chỉ vì `active:true`; vẫn kiểm **audience, scope, binding và object-level authorization**.
- Không bỏ field client/subject mà RS bắt buộc cần; thay bằng **RS-scoped alias/thuộc tính được bảo vệ** nếu hợp đồng cho phép.
- Nếu dùng alias, hiểu đó là **pseudonymization chứ không phải anonymity**, bảo vệ key, quản lý version, hạn chế linkability.
- Ưu tiên token **audience-restricted**, tránh forward chung một bearer token sang nhiều RS/đối tác.
- Consent UI và trang ứng dụng kết nối vẫn phải **minh bạch danh tính ứng dụng thật** với người dùng.
- Không dùng `client_id` như client authentication; giữ client secret, mTLS/DPoP private key và refresh token khỏi log/proxy không cần.
- Logging/metrics dùng allowlist; không đưa token, client–user pair, `jkt` hoặc grant history vào nơi không cần.
- Cache introspection **partition theo authenticated caller/projection policy**, có TTL/revoke SLO, không dùng chéo response giàu metadata.
- Xử lý `active:false`, caller authentication failure, RS authorization denial và AS outage thành các tình huống riêng.
- Quản lý retention, quyền truy cập audit, cleanup và incident response mà không làm mất khả năng thu hồi token còn hiệu lực.
- Kiểm thử negative về client enumeration, cache leak, alias correlation, audience isolation, missing metadata và fail-closed.

### Câu hỏi tự kiểm tra

1. Tại sao `client_id` trong OAuth 2.0 **không phải client secret**, và điều gì vẫn có thể nhạy cảm khi nhìn thấy nó cùng user identity?
2. Opaque token làm giảm lộ claim nào so với JWT ký dạng JWS? Nó có che được raw token khỏi proxy đang forward request không?
3. Theo RFC 7662, `client_id` có bắt buộc trong response introspection không? Field nào là bắt buộc?
4. Hai RS có thể nhận **hai projection metadata khác nhau** của cùng một token không? Cần kiểm soát gì để an toàn?
5. Vì sao bỏ `client_id` khỏi introspection nhưng không cung cấp dữ liệu thay thế có thể làm hỏng client-specific authorization?
6. Alias `client_alias` theo RS có phải field tiêu chuẩn hay cơ chế xác thực client không?
7. Tại sao HMAC alias ổn định vẫn cho phép RS liên kết request trong cùng một audience?
8. Nếu hai RS có quyền xem introspection khác nhau nhưng cache key chỉ dựa trên token, có thể lộ dữ liệu thế nào?
9. Vì sao consent UI phải cho user biết client thật, dù policy privacy yêu cầu hạn chế client metadata ở RS?
10. Tham số `client_id` trong authorization request khác gì `access_token` trong query của protected API theo RFC 9700?
11. Khi RS cần `cnf.jkt` để kiểm DPoP, việc bỏ field đó nhằm “ẩn client information” có an toàn không?
12. Khi AS unavailable, có được kéo dài cache metadata giàu thông tin đã hết TTL để duy trì hoạt động không?
13. Tại sao retention và audit phải được thiết kế tách khỏi high-volume access logs?
14. Một token được cấp cho `orders-api` có nên được gửi nguyên sang `billing-api` chỉ để giảm số lượng token không?

**Ghi nhớ:** **Ẩn client information** không có nghĩa giấu `client_id` khỏi mọi bước OAuth hay biến nó thành secret. Với opaque access token, ưu điểm là **metadata nằm tại AS** và có thể được **công bố có chọn lọc** qua introspection cho từng RS. Bảo vệ tốt đòi hỏi **caller authentication, audience isolation, response projection, alias có kiểm soát, cache tách quyền, logging tối thiểu, consent minh bạch, retention phù hợp** và RS vẫn kiểm scope/audience/quyền tài nguyên. **Giảm lộ metadata không được làm mất bằng chứng xác thực hoặc khả năng thu hồi**; khi không thể xác minh an toàn, hệ thống phải **không cấp quyền và không tiết lộ thêm thông tin**.

**Tài liệu chuẩn tham khảo:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework* (client identifier và client authentication): https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 7636** — *Proof Key for Code Exchange (PKCE)*: https://www.rfc-editor.org/rfc/rfc7636.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8693** — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 8707** — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- **RFC 9068** — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*: https://www.rfc-editor.org/rfc/rfc9068.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
