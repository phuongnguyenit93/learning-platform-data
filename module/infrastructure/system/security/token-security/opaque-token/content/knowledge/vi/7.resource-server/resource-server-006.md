# Resource Server xác minh scope tại API

Trong OAuth 2.0, **Resource Server (RS)** là API sở hữu tài nguyên được bảo vệ. Khi client gửi **access token**, RS phải xác định token có hợp lệ, được cấp cho API này và mang **scope** phù hợp với thao tác đang được yêu cầu. Chỉ kiểm tra token tồn tại hoặc trả về `active: true` là chưa đủ để cho phép truy cập.

Với **opaque access token**, client gửi một chuỗi bearer token không tự mô tả; RS thường gọi **token introspection** tới Authorization Server (AS) để biết trạng thái và metadata đã được AS xác nhận. Với **JWT access token**, RS có thể xác minh chữ ký và claim cục bộ theo cấu hình tin cậy. Dù dùng loại nào, bước **xác minh scope tại API** và kiểm tra quyền đối với tài nguyên cụ thể vẫn là trách nhiệm của RS.

Bài thuộc chương **Resource Server** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là cách áp dụng scope đúng theo từng endpoint, phân biệt scope với audience và quyền nghiệp vụ, xử lý thiếu quyền, cache introspection, token bị thu hồi và sự cố AS.

## 1. Scope là gì và vì sao API phải kiểm tra?

**Scope** là phạm vi quyền mà AS đã cấp cho access token, thường thể hiện bằng các giá trị như `orders.read`, `orders.write`, `invoices.read`. Client có thể *yêu cầu* scope khi xin token, nhưng chỉ **scope thực sự được AS cấp** mới có giá trị để RS xét quyền. Client không thể tự tăng quyền bằng cách gửi thêm tham số `scope` trong lời gọi API.

Ví dụ với ứng dụng bán hàng:

| Lời gọi API | Scope được yêu cầu bởi chính sách API | Ý nghĩa |
| --- | --- | --- |
| `GET /v1/orders/42` | `orders.read` | Cho phép thử đọc đơn hàng. |
| `POST /v1/orders` | `orders.write` | Cho phép thử tạo đơn hàng. |
| `DELETE /v1/orders/42` | `orders.delete` | Cho phép thử xóa đơn hàng. |
| `GET /v1/invoices/77` | `invoices.read` | Cho phép thử đọc hóa đơn tại API thanh toán. |

Từ **“thử”** rất quan trọng: có `orders.read` **không tự động được đọc mọi đơn hàng**. RS còn phải xác minh chủ thể của token có quyền trên đơn hàng `42`, đúng tổ chức hoặc tenant, trạng thái tài khoản và quy tắc nghiệp vụ hiện tại.

Các khái niệm dễ nhầm lẫn:

| Điều kiện | Trả lời câu hỏi gì? | Ví dụ |
| --- | --- | --- |
| **Token validity** | Token còn hoạt động, chưa hết hạn, chưa bị thu hồi và đáng tin cậy không? | `active: true` từ introspection được xác thực. |
| **Audience** | Token có được dùng cho chính API này không? | `aud = orders-api`. |
| **Scope** | Token có được cấp quyền thực hiện *loại hành động* này không? | `orders.read`. |
| **Authorization nghiệp vụ** | Chủ thể có quyền trên *đối tượng cụ thể* này không? | `user-123` được xem đơn `42` của tenant `acme`. |

Một lời gọi chỉ thành công khi **tất cả điều kiện bắt buộc** đều đạt. Kiểm tra scope không thay thế kiểm tra issuer, audience, trạng thái token hoặc quyền trên dữ liệu.

## 2. Luồng xác minh scope đối với opaque access token

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server: orders-api
    participant AS as Authorization Server
    participant DB as CSDL nghiệp vụ
    C->>RS: GET /v1/orders/42 + Bearer opaque-token
    RS->>RS: Trích token, xác định endpoint/method
    opt Chưa có kết quả xác minh đáng tin cậy còn hạn
        RS->>AS: POST introspection (RS xác thực với AS)
        AS-->>RS: active, aud, scope, sub, exp... (nếu được cấp)
    end
    RS->>RS: Token hợp lệ, đúng audience, có orders.read?
    alt Token không hợp lệ hoặc sai audience
        RS-->>C: 401 Unauthorized
    else Token hợp lệ nhưng thiếu scope
        RS-->>C: 403 insufficient_scope
    else Scope đáp ứng
        RS->>DB: Kiểm tra người dùng/tenant có quyền trên đơn 42
        alt Có quyền
            DB-->>RS: Dữ liệu được phép
            RS-->>C: 200 OK
        else Không có quyền đối tượng
            DB-->>RS: Từ chối
            RS-->>C: 403 hoặc 404 theo chính sách
        end
    end
```

Với opaque token, **RS không giải mã chuỗi token** để tìm scope. Metadata phải đến từ một nguồn đáng tin cậy, thường là introspection response của AS, hoặc từ một cơ chế xác minh nội bộ có bảo đảm tương đương.

### Ví dụ lời gọi của client

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_R7xQ9k4n
Accept: application/json
```

Client chỉ gửi access token cho **đúng API đích** qua HTTPS. Phần `opq_example_R7xQ9k4n` là chuỗi giả để minh họa. Client không gửi một header tự khai báo `X-Scopes: orders.read` làm bằng chứng cấp quyền.

### Ví dụ introspection từ RS đến AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_example_R7xQ9k4n&token_type_hint=access_token
```

Thông tin `Basic` trên là placeholder, **không phải credential sử dụng được**. RS phải xác thực với introspection endpoint theo cơ chế AS đã cấu hình; không mặc định mọi triển khai đều dùng Basic. Yêu cầu phải chạy qua TLS và được giới hạn quyền truy cập. `token_type_hint` chỉ là gợi ý, không chứng minh giá trị gửi đến thực sự là access token.

AS có thể phản hồi:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read orders.write",
  "aud": "orders-api",
  "exp": 1924992000,
  "token_type": "Bearer"
}
```

`exp` và các định danh là ví dụ giả. Theo **RFC 7662**, trường `active` xác nhận trạng thái token; các trường khác là **tùy chọn theo đặc tả**. Vì vậy, RS phải có hợp đồng với AS về những trường bắt buộc để đưa ra quyết định, ví dụ `aud`, `scope`, subject và các ràng buộc tài nguyên. Nếu introspection không cung cấp đủ dữ liệu mà endpoint yêu cầu, RS **không được tự suy đoán scope hoặc audience**.

Nếu token không còn hiệu lực, AS có thể trả:

```json
{
  "active": false
}
```

RS phải từ chối token. Đây là kết quả khác với việc AS không trả lời do timeout: **timeout nghĩa là chưa xác minh được**, không chứng minh token hợp lệ hoặc không hợp lệ.

## 3. Kiểm tra theo thứ tự an toàn

Trên một endpoint được bảo vệ, RS nên thực hiện các bước theo một quy trình thống nhất:

1. **Đọc credential** từ `Authorization: Bearer <access_token>`; từ chối thiếu token, bearer scheme không được chấp nhận hoặc header mơ hồ. Chỉ nhận token qua kênh vận chuyển đã được API quy định, ưu tiên header qua HTTPS.
2. **Xác minh token từ nguồn tin cậy**: opaque token qua introspection; JWT access token qua chữ ký và claim theo issuer/thuật toán/khóa đã cấu hình. Không sử dụng claim đã decode nhưng chưa kiểm tra chữ ký.
3. **Kiểm tra tính hợp lệ**: xác nhận `active: true` cho opaque token, thời hạn và những ràng buộc trạng thái/binding theo chính sách; từ chối token bị thu hồi hoặc hết hạn.
4. **Kiểm tra audience/resource**: chỉ chấp nhận token được phát hành cho API hiện tại. Token dành cho `billing-api` không được gọi `orders-api`.
5. **Lấy scope từ dữ liệu đã xác minh** và đối chiếu với chính sách của **HTTP method + route**. Không lấy scope từ query string, request body, cookie tự đặt hoặc header do client tự khai.
6. **Kiểm tra chủ thể và quyền nghiệp vụ**: lấy subject/client context đã xác minh, kiểm tra quyền trên đơn hàng, tổ chức, tenant, trạng thái tài nguyên và các điều kiện liên quan.
7. **Trả kết quả hoặc từ chối đúng loại lỗi**, tránh lộ token hay thông tin nhạy cảm trong log và response.

Các bước có thể được triển khai ở API gateway, middleware và service nghiệp vụ, nhưng **không được tạo lỗ hổng giữa các tầng**. Nếu gateway chỉ xác minh token và gửi header danh tính cho service phía sau, service phải tin header đó **chỉ khi** đến từ kênh nội bộ đã xác thực, header do client gửi được loại bỏ/ghi đè và ranh giới tin cậy được bảo vệ. Nếu service có thể bị gọi trực tiếp, service vẫn cần tự xác minh hoặc buộc tất cả request đi qua lớp kiểm soát đáng tin cậy.

## 4. Diễn giải chuỗi scope cho đúng

Theo OAuth 2.0, một danh sách scope được biểu diễn thành **các scope token phân cách bằng dấu cách ASCII (SP)**; ví dụ `orders.read orders.write` chứa **hai** scope. Mỗi scope là một định danh nguyên vẹn, việc phân biệt chữ hoa/chữ thường có ý nghĩa. Chỉ so khớp chính xác theo tên được hệ thống định nghĩa.

### Những cách đối chiếu sai

- **So khớp chuỗi con:** kiểm tra `"orders.read" in "orders.read_all"` và kết luận có `orders.read` là sai.
- **Tự chuẩn hóa chữ hoa/thường:** `Orders.Read` không mặc nhiên tương đương `orders.read`.
- **Tự diễn giải wildcard hoặc tiền tố:** `orders.*` chỉ có ý nghĩa khi AS và RS **chủ động định nghĩa, phát hành và thực thi** chính sách wildcard tương ứng; OAuth không định nghĩa wildcard cấp quyền mặc định.
- **Chấp nhận chuỗi rỗng/metadata thiếu** như scope “toàn quyền”.
- **So nhầm một scope với nhiều scope:** endpoint cần cả `orders.read` và `tenant.member` không được cho qua khi token chỉ có một trong hai.

### Toán tử AND và OR giữa các scope

Policy của mỗi endpoint cần nói rõ:

| Chính sách | Phép kiểm tra | Ví dụ |
| --- | --- | --- |
| **Một scope bắt buộc** | Token có scope chính xác đó. | `orders.read`. |
| **AND** | Token có **tất cả** scope cần thiết. | `orders.write` **và** `orders.approve`. |
| **OR** | Token có **ít nhất một** scope trong tập được phép. | `orders.read` **hoặc** `orders.admin` nếu hệ thống định nghĩa cả hai cho thao tác đọc. |
| **AND kết hợp OR** | Token có mọi scope nền tảng và ít nhất một scope thay thế. | `tenant.member` **và** (`orders.read` **hoặc** `orders.admin`). |

Đây là **logic policy do ứng dụng thiết kế**, không có quy tắc OAuth tự suy diễn rằng `orders.write` bao hàm `orders.read`, hoặc `orders.admin` bao hàm mọi scope. Nếu muốn bao hàm, phải mã hóa rõ quy tắc tại RS hoặc phát hành những scope thực tế cần thiết.

## 5. Xây dựng bảng policy cho endpoint

Thay vì tản mát `if` kiểm tra chuỗi trong từng controller, API nên có **bảng policy dễ kiểm toán** áp dụng theo method, route và hoạt động nghiệp vụ.

| Method + route | Scope tối thiểu | Điều kiện quyền sau kiểm tra scope |
| --- | --- | --- |
| `GET /v1/orders/{id}` | `orders.read` | Chủ thể có quyền xem đơn `id` trong tenant tương ứng. |
| `POST /v1/orders` | `orders.write` | Chủ thể được tạo đơn cho tenant đích. |
| `PATCH /v1/orders/{id}` | `orders.write` | Chủ thể được sửa đúng đơn hàng và trạng thái cho phép sửa. |
| `POST /v1/orders/{id}/approve` | `orders.approve` | Chủ thể có vai trò phê duyệt và không vi phạm separation of duties. |
| `DELETE /v1/orders/{id}` | `orders.delete` | Chủ thể có quyền xóa, đơn không ở trạng thái cấm xóa. |
| `GET /v1/orders` | `orders.read` | Kết quả truy vấn phải được **lọc theo quyền và tenant**, không trả toàn bộ bản ghi. |

Một request `GET /v1/orders/42` và `DELETE /v1/orders/42` có cùng đường dẫn nhưng quyền khác nhau. Middleware phải ràng buộc **HTTP method** với đúng route, không kiểm tra chỉ theo URL. Với endpoint có tham số tài nguyên, `id` lấy từ route không phải chứng cứ sở hữu; service nghiệp vụ phải tra quyền dựa trên danh tính đã xác minh.

Nếu API có nhiều phiên bản, batch endpoint, GraphQL hoặc RPC, thiết kế policy còn phải áp dụng cho **thao tác thực tế được thực thi**, kể cả khi mọi request đi qua cùng một URL `/graphql` hoặc `/rpc`.

## 6. Mã giả kiểm tra scope an toàn trong Resource Server

Ví dụ Python sau mô tả **phần đánh giá metadata đã được xác minh**, sau khi RS đã trích token qua HTTPS và nhận kết quả introspection tin cậy. Đây là mã minh họa cho phép kiểm tra chính sách; chưa bao gồm mạng, xác thực introspection endpoint, logging, hoặc framework HTTP hoàn chỉnh.

```python
def has_required_scopes(scope_value, required_all, required_any=frozenset()):
    if not isinstance(scope_value, str):
        return False

    # OAuth scope list dùng dấu cách ASCII, và so khớp nguyên token.
    granted = set(scope_value.split(" ")) - {""}
    if not required_all.issubset(granted):
        return False
    if required_any and not granted.intersection(required_any):
        return False
    return True


def evaluate_token_metadata(meta, *, expected_audience, required_all,
                            required_any=frozenset(), now_epoch):
    # meta đến từ adapter introspection đã được tin cậy.
    if not isinstance(meta, dict) or meta.get("active") is not True:
        return "invalid_token"

    aud = meta.get("aud")
    if isinstance(aud, str):
        audiences = [aud]
    elif isinstance(aud, list) and all(isinstance(x, str) for x in aud):
        audiences = aud
    else:
        return "invalid_token"  # contract yêu cầu có audience

    if expected_audience not in audiences:
        return "invalid_token"

    exp = meta.get("exp")
    if exp is not None:
        if isinstance(exp, bool) or not isinstance(exp, (int, float)):
            return "invalid_token"
        if now_epoch >= exp:
            return "invalid_token"

    if not has_required_scopes(meta.get("scope"), required_all, required_any):
        return "insufficient_scope"

    # Chỉ trả kết quả đã vượt các kiểm tra token/scope.
    # Handler còn phải kiểm tra quyền trên tài nguyên thật.
    return "scope_ok"


policy = {
    "expected_audience": "orders-api",
    "required_all": frozenset({"orders.read"}),
}

# Ví dụ: evaluate_token_metadata(introspection, **policy, now_epoch=clock())
```

**Lưu ý khi biến thành code sản xuất:**

1. `meta` phải được lấy từ adapter đã xác minh nguồn AS, không được tạo từ JSON request do client gửi. `active` là Boolean thực sự, không phải chuỗi `"true"`.
2. RFC 7662 không bắt buộc AS luôn trả `aud`, `scope` hoặc `exp`; ví dụ này **chủ động yêu cầu audience và scope** theo hợp đồng của API, còn hạn hiệu lực phải được AS kiểm tra khi trả `active`. Trong hệ thống có trường bắt buộc khác (issuer, token type, `cnf`, tenant), phải kiểm tra tương ứng.
3. Hàm trả `scope_ok` **chưa phải là quyết định cho truy cập**. Controller/service vẫn phải đánh giá `sub`, `client_id` và quyền cụ thể trên tài nguyên.
4. Cần ràng buộc route/method với đúng policy và xử lý lỗi introspection **trước khi** gọi hàm. Không chuyển timeout thành metadata `{"active": true}`.
5. `required_all` và `required_any` là tập policy được **cấu hình phía máy chủ**, không do client cung cấp.

Nếu cấu trúc scope của AS không phải một chuỗi phân tách bằng dấu cách, hai bên phải có hợp đồng rõ ràng; không tự chuyển đổi kiểu tùy tiện rồi coi quyền được cấp là đáng tin cậy.

## 7. Phân biệt thiếu scope với thiếu quyền trên tài nguyên

Giả sử AS xác nhận một token có:

```json
{
  "active": true,
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read"
}
```

Khi `user-123` gọi `GET /v1/orders/42`, RS xác định token đúng audience và có scope cần thiết, nhưng **chưa thể trả dữ liệu** cho đến khi biết đơn `42` có thuộc tenant mà `user-123` được phép truy cập không.

| Tình huống | Scope hợp lệ? | Quyền dữ liệu? | Kết quả minh họa |
| --- | --- | --- | --- |
| `GET /orders/42`, đơn thuộc tenant được phép | Có | Có | `200 OK`. |
| `GET /orders/99`, đơn của tenant khác | Có | Không | `403` hoặc `404` theo chính sách tránh lộ tồn tại. |
| `POST /orders` khi token chỉ có `orders.read` | Không | Chưa cần xét tiếp | `403 insufficient_scope`. |
| `GET /orders/42` khi `aud=billing-api` | Không xét, token sai audience | Không xét | Từ chối token, thường `401`. |

Trong hệ thống đa tenant, **tenant ID do client gửi không thể là nguồn tin cậy duy nhất**. RS cần liên kết tenant/subject từ token đã xác minh với dữ liệu nội bộ và chính sách membership hiện tại. Tương tự, service gọi service bằng Client Credentials không thể mặc nhiên hành động thay một người dùng nếu token chỉ biểu diễn quyền của chính client.

Scope nên được xem như **cổng quyền ở mức hành động**, còn RBAC/ABAC và kiểm tra sở hữu/tenant là lớp quyết định sau đó. Phải kiểm tra ngay cả khi cùng một client đã đọc được tài nguyên khác trước đó.

## 8. Phản hồi HTTP khi không đủ scope

OAuth 2.0 Bearer Token Usage (RFC 6750) quy định cách Resource Server báo những vấn đề liên quan đến bearer token thông qua header `WWW-Authenticate`.

**Thiếu thông tin xác thực:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

**Token không hợp lệ, hết hạn hoặc đã bị thu hồi:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

**Token hợp lệ nhưng thiếu scope cho thao tác:**

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

`scope` trong challenge là thông tin về phạm vi quyền cần thiết mà RS **có thể** công bố theo chính sách. Với chính sách AND/OR phức tạp hoặc yêu cầu bảo mật, API nên tránh tiết lộ chi tiết quyền nhạy cảm không cần thiết. `403` vì thiếu quyền trên đối tượng nghiệp vụ không nhất thiết phải kèm `insufficient_scope`: token có thể đã mang đúng scope nhưng chủ thể không được quyền với tài nguyên đó.

| Tín hiệu | Cách xử lý phù hợp ở client |
| --- | --- |
| `401` thiếu token | Thực hiện luồng lấy access token hợp lệ. |
| `401 invalid_token` | Có thể thử refresh bằng cơ chế hợp lệ rồi gửi lại **có giới hạn**; nếu không thành công thì xác thực lại. |
| `403 insufficient_scope` | Không lặp lại access token cũ với hy vọng qua được; nếu chính sách cho phép, xin thêm scope qua luồng ủy quyền thích hợp. |
| `403` do không có quyền trên đơn hàng | Hiển thị không đủ quyền; refresh token không tự giúp thay đổi chính sách tài nguyên. |
| `503` do không thể introspect | Xử lý như lỗi hạ tầng tạm thời, retry có backoff nếu an toàn; không mặc định xóa phiên người dùng. |

Mã HTTP phải phản ánh đúng nguyên nhân. Không đánh đồng AS timeout với `active: false` và không biến thiếu scope thành lỗi `500` không kiểm soát.

## 9. Scope, audience và thời hạn trong cache introspection

Gọi introspection mỗi request có thể tăng độ trễ và tải lên AS. RS thường cân nhắc **cache kết quả xác minh opaque token**, bao gồm scope/audience đã được AS xác nhận, nhưng việc cache khiến trạng thái thu hồi hoặc thay đổi quyền không được nhận biết tức thời.

Ví dụ token được cấp lúc 09:00, RS introspect và cache `active: true` trong 20 giây lúc 09:02:00. AS thu hồi token lúc 09:02:05. Trong khoảng cache còn hiệu lực, RS **có thể** tiếp tục chấp nhận token nếu thiết kế không có cơ chế invalidation. Đây là **độ trễ thu hồi do policy cache**, không phải bằng chứng AS chưa ghi nhận revocation.

Các nguyên tắc bảo vệ:

1. **Chỉ cache metadata đã được xác minh** từ đúng AS, với khóa cache phân biệt token, issuer và ngữ cảnh resource/audience theo hợp đồng; tránh dùng nhầm metadata giữa các API.
2. **Giới hạn TTL**: TTL tối đa phải nhỏ, theo mức rủi ro; không vượt thời gian sống còn lại của token khi có `exp`. Đồng bộ đồng hồ và có biên sai lệch hợp lý.
3. **Đảm bảo policy không thay đổi ngoài ý muốn**: nếu scope hoặc quyền bị rút, cache cần ngắn, invalidation chủ động, hoặc API phải tiếp tục kiểm tra quyền động.
4. **Không dùng token raw làm khóa cache dễ bị log**; dùng fingerprint/HMAC hoặc một dạng khóa tra cứu được bảo vệ và kiểm soát truy cập cache.
5. **Cache không phải quyền truy cập vĩnh viễn**: khi TTL hết, phải xác minh lại; không tự kéo dài cache bởi AS đang lỗi nếu chính sách không cho phép.

Một giới hạn TTL khái niệm:

```text
ttl = min(configured_max_ttl, exp - current_time - clock_skew)
if ttl <= 0:
    không cache kết quả active
```

Nếu AS không trả `exp`, RS phải dựa vào chính sách TTL tối đa và hợp đồng hiệu lực rõ ràng; không suy ra token sống vô hạn. Mọi cache kết quả `active: false` cũng cần chính sách riêng, tránh gây tác dụng ngoài dự kiến nếu trạng thái hoặc định danh token có thay đổi.

## 10. Khi Authorization Server gặp lỗi hoặc không kết nối được

Opaque token thường yêu cầu RS liên hệ AS khi không có cache tin cậy còn hạn. Sự cố mạng, timeout, `429` hoặc `5xx` từ introspection **không phải phản hồi `active: true` hay `active: false`**. RS phải xử lý đây là **trạng thái chưa xác minh được**.

| Điều RS quan sát | Ý nghĩa | Hành vi khuyến nghị |
| --- | --- | --- |
| Introspection `active: false` | Token không hoạt động theo AS. | Từ chối token; thường `401 invalid_token`. |
| Introspection `active: true`, sai audience | Token không được cấp cho API này. | Từ chối; thường `401 invalid_token`. |
| Metadata hợp lệ nhưng thiếu scope cần thiết | Token không có quyền thực hiện thao tác. | `403 insufficient_scope`. |
| AS không phản hồi, không có cache hợp lệ | RS chưa thể xác minh token. | **Không cấp quyền**; trả lỗi dịch vụ như `503`, theo chính sách. |
| AS không phản hồi, có cache còn trong TTL đã phê duyệt | Có kết quả xác minh trước đó chưa hết hạn. | Có thể dùng đúng cache theo policy; vẫn kiểm tra quyền tài nguyên. |
| AS không phản hồi, chỉ còn cache đã hết hạn | Không còn dữ liệu xác minh được tin dùng. | Từ chối xử lý theo lỗi phụ thuộc, không âm thầm gia hạn cache. |

Để giảm thiểu gián đoạn, RS có thể đặt timeout cho introspection, retry có giới hạn và jitter, circuit breaker, connection pooling, cache TTL phù hợp và giám sát error rate/latency của AS. Các retry cần tránh khuếch đại tải khiến AS quá tải nặng hơn.

Với API rất nhạy cảm, yêu cầu **thu hồi tức thì** có thể đòi hỏi không cache hoặc cache được invalidation chủ động. Điều này tạo đánh đổi với khả năng phục vụ khi AS không sẵn sàng; cần định nghĩa **SLO về độ trễ thu hồi** và **SLO sẵn sàng API** rõ ràng.

## 11. Nếu access token là JWT thì scope được xác minh ra sao?

Với JWT access token, RS thường xác minh chữ ký và claim cục bộ thay cho introspection trên mỗi request. Tuy nhiên:

- Phải xác minh JWT với **khóa tin cậy và thuật toán được cho phép**, không chỉ decode base64url rồi tin `scope`.
- Phải kiểm tra `iss`, `aud`, `exp`, loại token/profile như **RFC 9068** khi áp dụng, cùng các ràng buộc khác của hệ thống.
- Chỉ sau các bước trên mới đọc `scope` theo hợp đồng JWT access token và đối chiếu với policy route/method.
- JWT ký không tự cho biết token đã bị thu hồi sau khi phát hành. Nếu hệ thống cần thu hồi tức thời, phải có cơ chế bổ sung như kiểm tra trạng thái hoặc denylist có đồng bộ phù hợp.
- JWT bearer vẫn có thể bị **replay** khi bị đánh cắp; chữ ký không ràng buộc người cầm token với bên gửi HTTP. DPoP hoặc mTLS là các biện pháp sender-constrained token riêng khi được triển khai.

Khác biệt chính nằm ở **nguồn và cách xác minh metadata**; logic nghiệp vụ `requiredScopes`, audience, tenant và quyền trên tài nguyên vẫn tương tự. Không viết hai bộ quy tắc phân quyền mâu thuẫn nhau chỉ vì một API nhận opaque, API khác nhận JWT.

## 12. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ cần `active: true` là cho qua | Token hợp lệ nhưng scope/audience không phù hợp vẫn truy cập được. | Luôn kiểm tra audience, scope và quyền dữ liệu. |
| Dùng `includes("orders.read")` trên chuỗi scope | `orders.read_all` có thể bị nhận nhầm thành `orders.read`. | Parse thành tập và so khớp **nguyên token**. |
| Tin scope do client gửi ở header/body | Client tự tăng quyền. | Chỉ tin scope từ AS qua xác minh token. |
| Có scope là đọc được mọi bản ghi | Lộ dữ liệu khác người dùng/tenant (IDOR/BOLA). | Kiểm tra subject, tenant, quyền từng đối tượng. |
| Không đối chiếu audience | Token dành cho API khác có thể bị tái sử dụng. | Kiểm tra `aud` phù hợp RS. |
| Cho phép “fallback scope” khi introspection thiếu metadata | Lỗ hổng fail-open. | Xác định hợp đồng field bắt buộc; từ chối khi không đủ bằng chứng. |
| Bỏ qua xác minh vì AS timeout | Truy cập khi không có bằng chứng token còn hợp lệ. | Trả lỗi phụ thuộc; cache chỉ trong TTL chính sách. |
| Cache `active: true` quá lâu | Thu hồi và giảm quyền có hiệu lực chậm. | TTL theo rủi ro, invalidation và kiểm tra quyền động. |
| Kiểm tra một lần ở gateway rồi tin header client gửi | Giả mạo identity/scope qua đường đi trực tiếp. | Bảo vệ trust boundary và loại bỏ/ghi đè header không tin cậy. |
| Kiểm tra scope trên route nhưng bỏ qua method/operation | Dùng quyền đọc để thực hiện ghi hoặc thao tác khác. | Policy theo method + route + operation thực tế. |

## 13. Tình huống kiểm thử: một token, nhiều thao tác

Giả sử AS cấp opaque token với metadata tin cậy:

```json
{
  "active": true,
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api"
}
```

Và RS có policy `GET /v1/orders/{id} -> orders.read`, `POST /v1/orders -> orders.write`.

| Trường hợp kiểm thử | Kỳ vọng | Điều đang được kiểm tra |
| --- | --- | --- |
| GET đơn `42` thuộc tenant của `user-123` | `200` | Token, audience, scope và quyền tài nguyên đều hợp lệ. |
| GET đơn `99` thuộc tenant khác | `403` hoặc `404` | Chặn truy cập ngang đối tượng dù scope đúng. |
| POST đơn mới khi chỉ có `orders.read` | `403 insufficient_scope` | Chính sách theo HTTP method. |
| GET với token chỉ có `orders.read_all` | `403 insufficient_scope` | Không dùng so khớp chuỗi con. |
| GET với `aud=billing-api` | Thường `401` | Không chấp nhận token sai audience. |
| GET với token đã bị AS trả `active: false` | `401 invalid_token` | Thu hồi/hết hạn phải chặn. |
| GET thiếu bearer token | `401` + Bearer challenge | Yêu cầu xác thực token. |
| GET khi introspection timeout và không có cache hợp lệ | `503` hoặc lỗi phụ thuộc tương ứng, **không trả dữ liệu** | Không fail-open khi AS mất kết nối. |
| GET với scope metadata thiếu hoặc sai kiểu | Từ chối truy cập | Không tự suy đoán phạm vi quyền. |
| GET sau khi quyền tenant bị rút dù scope chưa hết hạn | Từ chối truy cập | Kiểm tra authorization nghiệp vụ hiện hành. |

Trong kiểm thử tự động, cần chạy bảng tình huống trên **tất cả đường đi đến handler** (gateway, service, API version, endpoint tương đương), nhằm tránh tồn tại một route bypass middleware.

## 14. Checklist triển khai và câu hỏi tự kiểm tra

Checklist trước khi đưa API vào hoạt động:

- Mọi endpoint bảo vệ có policy **method/operation + scope** rõ ràng, được kiểm toán và có negative test.
- RS chỉ tin metadata từ AS/introspection hoặc JWT đã xác minh đúng issuer, chữ ký, audience và thời hạn.
- Scope được parse thành các giá trị phân cách bằng SP và so khớp chính xác; các quy tắc AND/OR được thể hiện rõ.
- RS kiểm tra audience, token type/ràng buộc cần thiết trước khi đánh giá scope.
- Sau khi vượt kiểm tra scope, API vẫn kiểm tra **subject, tenant, quyền đối tượng và chính sách nghiệp vụ**.
- Thiếu token, token không hợp lệ, thiếu scope và sự cố introspection được phân loại đúng; không tiết lộ bí mật qua lỗi.
- Cache introspection có TTL và chính sách thu hồi phù hợp; khi AS lỗi, API không chuyển sang cho phép không xác minh.
- Access token, authorization header và metadata nhạy cảm không bị lộ qua log, trace, metric, cache key dễ quan sát hoặc URL.

Câu hỏi tự kiểm tra:

1. Vì sao `active: true` từ introspection chưa đủ cho phép `POST /orders`?
2. Token có `orders.read_all` có mặc nhiên mang `orders.read` không? Vì sao?
3. Khi introspection không trả `scope`, RS nên làm gì nếu endpoint bắt buộc `orders.read`?
4. Một token có `orders.read` nhưng audience dành cho `billing-api` có được dùng ở `orders-api` không?
5. Tại sao một người dùng có `orders.read` vẫn có thể bị chặn đọc đơn hàng `99`?
6. API nên phân biệt phản hồi nào khi thiếu scope, token hết hạn và AS không thể kết nối?
7. Cache introspection ảnh hưởng thế nào đến thời gian phát hiện token bị thu hồi hoặc quyền bị rút?

**Ghi nhớ:** xác minh scope tại Resource Server là **một bước bắt buộc trong chuỗi quyết định ủy quyền**, chứ không phải toàn bộ chuỗi. Với opaque access token, RS lấy scope từ introspection đã xác thực, kiểm tra đúng audience và trạng thái token, so khớp scope theo policy endpoint, rồi kiểm tra quyền với tài nguyên cụ thể. Thời hạn, revocation, cache và khả năng chịu lỗi phải được thiết kế để khi không có đủ bằng chứng tin cậy, API không cấp quyền truy cập.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8707 (OAuth 2.0 Resource Indicators); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
