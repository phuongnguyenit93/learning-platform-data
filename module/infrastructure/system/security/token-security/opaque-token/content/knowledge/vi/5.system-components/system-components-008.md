# API gateway trong hệ thống xác minh opaque access token

Khi một hệ thống có nhiều API, **API gateway** là điểm vào chung giúp định tuyến, kiểm soát truy cập và thực thi những chính sách bảo mật nhất quán. Với OAuth 2.0, gateway thường là nơi nhận **Bearer access token**, xác minh token trước khi chuyển yêu cầu đến dịch vụ phía sau và từ chối sớm những truy cập không hợp lệ.

Trong mô-đun bảo mật **opaque access token**, gateway đặc biệt hữu ích vì token opaque không chứa các claim mà gateway có thể tự tin đọc từ chuỗi. Gateway thường cần **token introspection** (RFC 7662) từ **Authorization Server**, sau đó kiểm tra **scope, audience, thời hạn, trạng thái thu hồi** và các quy tắc của route. Tuy vậy, kiểm tra ở gateway **không thay thế** phân quyền chi tiết trong Resource Server, nhất là quyền trên từng bản ghi.

Bài này giải thích vai trò của gateway trong hệ thống OAuth 2.0, cách xử lý request từng bước, cách chuyển ngữ cảnh danh tính an toàn đến backend, phương án cache, chống lỗi và những rủi ro khi tập trung kiểm tra token tại một lớp.

## 1. API gateway giữ vai trò gì trong OAuth 2.0?

OAuth 2.0 định nghĩa bốn vai trò chính: **Resource Owner**, **Client**, **Authorization Server (AS)** và **Resource Server (RS)**. API gateway **không phải vai trò OAuth 2.0 thứ năm**; nó là một thành phần kiến trúc có thể đứng trước một hoặc nhiều Resource Server.

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| Resource Owner | Chủ thể có thẩm quyền cấp quyền truy cập tài nguyên | Người dùng cho phép một ứng dụng xem đơn hàng |
| Client | Ứng dụng nhận và gửi access token | Ứng dụng báo cáo |
| Authorization Server | Cấp token, quản lý trạng thái/ủy quyền và cung cấp introspection khi hỗ trợ | `https://auth.example` |
| API gateway | Nhận request, định tuyến, áp dụng kiểm tra token và chính sách ở biên | `https://api.example` |
| Resource Server / backend | Cung cấp API được bảo vệ, kiểm tra quyền nghiệp vụ và tài nguyên | Orders Service, Billing Service |

Gateway có thể đảm nhận một phần trách nhiệm **kiểm tra token của Resource Server** hoặc là *policy enforcement point* (PEP) ở trước các RS. Mức trách nhiệm cụ thể do kiến trúc quyết định. Một dịch vụ phía sau vẫn phải bảo đảm rằng yêu cầu nó nhận được đến từ nguồn đáng tin và đã có đủ căn cứ phân quyền.

### 1.1. Hai tầng kiểm soát bổ sung nhau

- **Gateway:** có token hợp lệ không, token được cấp cho API/route nào, scope cơ bản có đủ không, request có vượt rate limit hay không?
- **Backend:** người dùng hoặc client này có được đọc **đơn hàng cụ thể** không, tenant có khớp không, trạng thái đơn hàng có cho phép sửa/xóa không?

Ví dụ token có scope `orders.read` không có nghĩa chủ thể được xem **mọi đơn hàng**. Nếu gateway cho qua yêu cầu `GET /orders/ord-999`, Orders Service vẫn phải kiểm tra quyền xem chính `ord-999`. Điều này tránh lỗi **Broken Object Level Authorization (BOLA)**.

## 2. Vị trí trong kiến trúc và ranh giới tin cậy

Sơ đồ triển khai tham khảo:

```mermaid
flowchart LR
    C["Client<br/>Bearer access token"] --> G["API Gateway<br/>TLS + token checks + routing"]
    G --> O["Orders Service<br/>Authorization theo đơn hàng"]
    G --> B["Billing Service<br/>Authorization theo hóa đơn"]
    G --> P["Profile Service<br/>Authorization theo hồ sơ"]
    G -. "Introspection mTLS / client auth" .-> A["Authorization Server<br/>Trạng thái token / policy"]
    A -. "Quản lý grant & thu hồi" .-> T[("Token state")]
```

Gateway là lớp tiếp nhận request từ vùng có mức tin cậy thấp hơn. Các dịch vụ phía sau cần được kết nối bằng mạng và định danh dịch vụ có kiểm soát. **Không để client bỏ qua gateway rồi gọi trực tiếp vào backend** nếu backend phụ thuộc hoàn toàn vào gateway để xác thực.

Tuy nhiên, “đặt backend trong mạng nội bộ” đơn thuần **không đủ** để tin mọi request. Môi trường nhiều service, nhiều team hoặc có nguy cơ bị xâm nhập nội bộ nên dùng **mTLS/service identity**, chính sách mạng và cơ chế xác nhận ngữ cảnh được gateway phát hành.

### 2.1. API gateway không tự phát hành token

Trong mô hình thông thường, gateway **nhận và kiểm tra** access token do AS phát hành. Việc phát hành, làm mới và thu hồi token thuộc AS hoặc các thành phần ủy quyền có thẩm quyền.

Một số kiến trúc có **token exchange** hoặc phát hành token nội bộ ở lớp biên. Đó là một quy trình riêng, cần định nghĩa rõ bên phát hành, audience, phạm vi và quan hệ tin cậy. Không mặc định rằng gateway có thể tạo access token chỉ vì nó vừa introspect thành công một token opaque.

## 3. Luồng xử lý request với opaque access token

Giả sử hệ thống có hai API:

- **Orders API:** `https://api.example/orders/**`; yêu cầu audience `https://api.orders.example` và scope `orders.read` đối với lệnh đọc.
- **Billing API:** `https://api.example/billing/**`; yêu cầu audience `https://api.billing.example` và scope `billing.read` đối với lệnh đọc.

Đây là ví dụ về **audience logic** được gắn với backend đích. URL gateway công khai không nhất thiết chính là giá trị `aud` mà token phải mang. AS và RS phải thống nhất audience chính xác trong hợp đồng tích hợp.

### 3.1. Tuần tự xử lý

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant O as Orders Service
    C->>G: GET /orders/ord-123 + Bearer opaque token
    G->>G: Chọn route và yêu cầu bảo mật
    G->>G: Trích token và tra cache còn hạn
    opt Cache miss
        G->>AS: POST /introspect + xác thực gateway
        AS-->>G: active, aud, scope, sub, exp...
    end
    G->>G: active + audience + scope + thời hạn
    alt Token không hợp lệ hoặc sai route
        G-->>C: 401 / 403 phù hợp
    else Đủ điều kiện ở gateway
        G->>O: Gửi request + ngữ cảnh đã xác minh
        O->>O: Kiểm tra quyền đọc đơn ord-123
        alt Được quyền
            O-->>G: Dữ liệu đơn hàng
            G-->>C: 200 OK
        else Không có quyền tài nguyên
            O-->>G: 403 Forbidden hoặc 404 theo chính sách
            G-->>C: Chuyển tiếp lỗi phù hợp
        end
    end
```

Thứ tự được khuyến nghị:

1. **Nhận request qua HTTPS**, áp dụng giới hạn kích thước, timeout và kiểm soát lưu lượng sơ bộ. Có thể chặn request bất thường trước khi gọi introspection.
2. **Khớp route đáng tin** từ cấu hình gateway. Route quyết định endpoint công khai hay bảo vệ, audience và scope yêu cầu.
3. **Đọc Bearer token** từ header `Authorization` theo cách được hỗ trợ. Không nhận token từ query string nếu không có lý do và cơ chế an toàn đặc biệt.
4. **Xác minh token**: introspection qua AS đã cấu hình hoặc cache còn hạn, đúng ngữ cảnh.
5. **Kiểm tra kết quả**: `active === true`, audience đúng backend/route, scope đủ, thời hạn và ràng buộc khác thỏa mãn.
6. **Định danh ngữ cảnh đáng tin**: xác định subject, client và tenant nếu hợp đồng cần; không lấy các giá trị đó từ header do client tự khai.
7. **Chuyển tiếp đến backend** qua kênh tin cậy, áp dụng policy về truyền token hoặc metadata.
8. **Backend kiểm tra quyền trên tài nguyên cụ thể**, trả dữ liệu hoặc lỗi. Gateway theo dõi metric, request ID và bảo vệ phản hồi nhạy cảm.

Một route công khai như `GET /health/public` có thể không yêu cầu Bearer token; điều này phải được **khai báo tường minh**. Không dùng mặc định “route mới là public” hoặc bypass xác thực khi cấu hình route không khớp.

## 4. Introspection giữa gateway và Authorization Server

Token opaque ví dụ:

```text
opq_AZ7mJv3...opaque-random-value...
```

Gateway không được tự suy luận `sub`, `scope`, `aud` hoặc `exp` từ chuỗi này. Theo RFC 7662, nó có thể gửi yêu cầu introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <gateway-client-credentials>

token=opq_AZ7mJv3...opaque-random-value...&token_type_hint=access_token
```

`token_type_hint` là **gợi ý tùy chọn**; nó không xác thực token hay quyết định loại token đáng tin. Trong thực tế, token phải được form-encode đúng chuẩn. Client authentication ở ví dụ này đại diện cho cơ chế gateway đã được AS cho phép; có thể thay bằng mTLS, private-key JWT hoặc cách được hỗ trợ khác.

Phản hồi ví dụ:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "reporting-client",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

Gateway không nên chỉ kiểm tra HTTP status của introspection. **Phản hồi HTTP 200 với `{"active": false}` vẫn có nghĩa token không được chấp nhận.** Trường `active` là bắt buộc trong phản hồi introspection thành công; các trường khác phụ thuộc AS và hợp đồng tích hợp.

### 4.1. Cách dùng từng trường

| Trường | Gateway nên dùng thế nào | Lỗi cần tránh |
| --- | --- | --- |
| `active` | Chỉ cho qua khi giá trị boolean đúng bằng `true` | Coi bất cứ phản hồi HTTP 200 là hợp lệ |
| `aud` | Đối chiếu audience bắt buộc của **route/backend đích** | Chấp nhận token dành cho dịch vụ khác |
| `scope` | Tách danh sách scope theo quy ước AS và kiểm tra quyền yêu cầu | So chuỗi bằng phép chứa con, ví dụ `read` trùng `orders.read` |
| `sub` | Xác định subject theo ngữ nghĩa grant; dùng cho chính sách bổ sung | Mặc định mọi token có subject là người dùng cuối |
| `client_id` | Xác định client được cấp token | Tin `client_id` do client tự đưa qua header |
| `exp` | Bảo đảm không dùng quá hạn; giới hạn thời gian sống của cache | Dùng cache lâu hơn thời hạn token |
| `iss` | Nếu AS cung cấp, kiểm tra theo hợp đồng issuer/nguồn tin cậy | Dùng metadata từ AS không tin cậy |

**Audience và scope độc lập:** `orders.read` cho biết loại thao tác; `aud` xác định dịch vụ dự kiến nhận token. Cả hai phải khớp chính sách. Nếu AS không cung cấp metadata cần thiết, gateway phải có ràng buộc tin cậy tương đương; nếu thiếu, **không được mặc định cho qua**.

### 4.2. Bảo vệ introspection endpoint

- Gateway **xác thực với AS** và chỉ truy cập endpoint đã cấu hình. Không lấy URL introspection từ header hoặc tham số do client cung cấp.
- Dùng HTTPS/TLS, kiểm tra chứng chỉ, quản lý credential an toàn; giới hạn quyền truy cập metadata theo API gọi.
- Đặt timeout, connection pool, giới hạn retry và kiểm soát lưu lượng để tránh mỗi request độc hại gây ra quá nhiều lần introspection.
- Không log nguyên văn token, header `Authorization`, credential hoặc toàn bộ response introspection có dữ liệu nhạy cảm.
- Không chia sẻ kết quả introspection từ một gateway/Resource Server sang bên khác nếu hợp đồng AS quy định metadata theo caller hoặc audience.

## 5. Route, scope và audience: tránh nhầm quyền truy cập

Giả sử gateway có cấu hình logic sau:

| Route | Phương thức | Audience yêu cầu | Scope cơ bản |
| --- | --- | --- | --- |
| `/orders/{id}` | GET | `https://api.orders.example` | `orders.read` |
| `/orders/{id}` | DELETE | `https://api.orders.example` | `orders.delete` |
| `/billing/invoices/{id}` | GET | `https://api.billing.example` | `billing.read` |
| `/profile/me` | GET | `https://api.profile.example` | `profile.read` |

Token có `aud = https://api.orders.example`, `scope = orders.read` chỉ có thể đáp ứng bước kiểm tra cơ bản cho **GET Orders API**. Nó không đủ cho `DELETE /orders/{id}` và cũng không dành cho Billing API.

**Không kiểm tra scope bằng phép tìm chuỗi con.** Ví dụ scope `orders.read.private` không nhất thiết cấp `orders.read`; cần tách các scope thành những token độc lập theo quy ước, so khớp chính xác.

Đường dẫn và phương thức cần được **chuẩn hóa/diễn giải nhất quán giữa gateway và backend**. Nếu gateway hiểu `/orders/../billing` khác backend, kẻ tấn công có thể tìm ra đường vòng qua chính sách route. Phải kiểm soát URL decoding, encoded slash, case-sensitivity và path rewriting ở các lớp.

### 5.1. Phân quyền ở mức đối tượng vẫn thuộc backend

Gateway có thể biết **token hợp lệ và có `orders.read`**, nhưng thường không biết `user-42` có được xem `ord-123` hay không. Backend có dữ liệu nghiệp vụ để đối chiếu:

```text
allowReadOrder =
    tokenValidatedByTrustedEnforcementPoint
    AND audienceAllowedForOrders
    AND scopeIncludesExactly("orders.read")
    AND subjectHasAccessTo(request.orderId, request.tenant)
    AND currentBusinessPolicyAllowsRead
```

Nếu backend hoàn toàn tin gateway, nó phải có cách **xác thực bằng chứng gateway đã kiểm tra token**, giữ ràng buộc yêu cầu/tenant và tránh request trực tiếp từ nguồn khác. Trong trường hợp quyền nghiệp vụ thay đổi nhanh, backend nên đọc trạng thái quyền hiện tại thay vì dựa hoàn toàn vào role claim cũ.

## 6. Chuyển danh tính từ gateway đến backend sao cho an toàn?

Sau khi token được xác minh, backend cần đủ dữ liệu để thực thi phân quyền. Có hai mô hình chính, có thể phối hợp tùy kiến trúc.

### 6.1. Chuyển nguyên access token

Gateway chuyển tiếp `Authorization: Bearer ...`, backend tự validate token hoặc dùng cơ chế xác thực nội bộ đã thiết kế.

**Ưu điểm:** backend chủ động kiểm tra token, giảm phụ thuộc vào metadata gateway; phân quyền dựa trên kết quả xác minh của chính mình.

**Rủi ro:** Bearer token xuất hiện thêm ở các hop; cần bảo vệ TLS, log, tracing và quyền của từng service. Một access token dành cho Orders API không nên bị chuyển tiếp sang Billing API. Nếu token dùng sender constraint như DPoP/mTLS, phải thiết kế chính xác việc xác minh bằng chứng/ràng buộc qua các hop, không mặc định forward token là đủ.

### 6.2. Chuyển ngữ cảnh đã được xác minh

Gateway có thể chuyển metadata, chẳng hạn `subject`, `client_id`, `scope`, `tenant` trong header nội bộ, hoặc phát hành **token nội bộ ngắn hạn có chữ ký** qua cơ chế được hệ thống tin cậy.

Ví dụ ngữ cảnh mà **gateway tự tạo sau khi xác minh**, không lấy trực tiếp từ request client:

```http
GET /internal/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-Subject: user-42
X-Verified-Client: reporting-client
X-Verified-Scopes: orders.read
X-Request-Id: req-123
```

Đây **chỉ là minh họa**; header dạng `X-Verified-*` không tự có tính xác thực mật mã. Để an toàn:

1. **Gateway xóa/ghi đè toàn bộ header danh tính do client gửi**, gồm các biến thể chữ hoa/chữ thường, tên tương đương và header đã được proxy khác chuẩn hóa.
2. **Backend chỉ tin metadata từ gateway đã xác thực**: mTLS/service identity + chính sách mạng, hoặc token nội bộ được ký với issuer/audience/thời hạn phù hợp.
3. **Không để backend công khai đường vào bỏ qua gateway**. Nếu có nhiều entry point, tất cả phải áp dụng cơ chế xác thực tin cậy tương đương.
4. **Chỉ chuyển thông tin tối thiểu** mà backend cần; xử lý dữ liệu cá nhân và các header nhạy cảm theo chính sách.
5. **Backend tự thực thi quyền tài nguyên**. Có `X-Verified-Subject` không có nghĩa subject được phép đọc mọi đối tượng.

Khi sử dụng token nội bộ, cần định nghĩa chính xác ai phát hành, ai được tin, scope/audience, hạn dùng và cách tránh tái sử dụng ở dịch vụ khác. Việc “đổi” token bên ngoài thành token nội bộ thường cần hợp đồng OAuth token exchange hoặc một thiết kế ủy quyền riêng có biện pháp bảo vệ tương đương.

### 6.3. Quy tắc cho hệ thống nhiều tenant

Gateway không được coi `tenant_id` do client tự khai là căn cứ phân quyền. Nếu route chứa tenant (ví dụ `/tenants/{tenantId}/orders`), phải so khớp tenant yêu cầu với **quyền đã được xác minh từ nguồn tin cậy**, sau đó backend tiếp tục kiểm tra quyền trên từng bản ghi.

Một client có nhiều tenant có thể cần chọn tenant chủ động; lựa chọn đó vẫn phải được đối chiếu với danh sách tenant mà subject/client có quyền truy cập.

## 7. Caching introspection: hiệu năng đổi lấy độ mới của trạng thái

Nếu gateway introspect mọi request, AS có thể trở thành điểm nghẽn. Caching giúp giảm latency và tải nhưng khiến token đã bị **thu hồi** có thể tiếp tục được chấp nhận cho tới khi cache hết hạn.

Ví dụ:

| Mốc thời gian | Sự kiện | Hành vi có thể xảy ra |
| --- | --- | --- |
| 10:00:00 | Gateway introspect, `active: true`; cache 30 giây | Request được qua lớp token validation |
| 10:00:01 | AS thu hồi token | Trạng thái AS thay đổi |
| 10:00:10 | Token cũ được gửi lại | Gateway có thể dùng cache còn hạn |
| 10:00:30 | Cache hết TTL; gateway introspect lại | Nhận `active: false` và từ chối |

Đây là ví dụ giả định. Nếu yêu cầu thu hồi có hiệu lực trong **5 giây** thì chỉ dùng cache 30 giây mà không invalidation **không đáp ứng** mục tiêu đó.

### 7.1. Cấu hình cache có điều kiện

Các quy tắc khuyến nghị:

- **Khóa cache:** lấy hash mật mã của token với namespace issuer/AS, Resource Server hoặc ngữ cảnh caller nếu cần. Không lưu token thô làm cache key xuất hiện trong log/metrics.
- **Giới hạn TTL:** không vượt quá thời gian còn lại tới `exp` khi có; dùng TTL bảo mật nội bộ và khoảng dự phòng lệch đồng hồ.
- **Giới hạn khi thiếu `exp`:** đặt TTL tối đa hữu hạn theo hợp đồng hoặc không cache cho endpoint nhạy cảm.
- **Định danh route/audience:** chỉ dùng lại kết quả giữa các route khi ngữ cảnh được chứng minh tương đương; **kiểm tra audience/scope cho mỗi request** dù metadata lấy từ cache.
- **Không cache mãi `active: true`:** token có thể bị thu hồi khi chưa hết hạn.
- **Cache negative response:** nếu có, phải có TTL ngắn và quy tắc riêng; không nhầm lỗi AS/timeout thành `active: false`.
- **Cache invalidation:** nếu AS phát sự kiện thu hồi, xóa entry ở mọi gateway instance liên quan, có xử lý mất sự kiện và đồng bộ nhiều vùng.

Một công thức TTL đơn giản:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxTtl, remaining)
```

`exp` và `now` dùng cùng đơn vị thời gian. `clockSkewMargin` là biên an toàn. Hệ thống thực tế cần đồng bộ đồng hồ và tính cả hợp đồng AS khi token không có `exp`.

### 7.2. Tránh bão introspection

Gateway rất dễ bị kẻ tấn công gửi hàng loạt chuỗi Bearer ngẫu nhiên để khiến AS bị quá tải:

1. Giới hạn kích thước token/header và rate limit request từ nguồn chưa xác thực.
2. Có hàng đợi/connection pool và giới hạn **số introspection đồng thời**.
3. Dùng cache kết quả hợp lệ có TTL; với token giả, cân nhắc negative caching thận trọng để tránh lưu lượng xấu làm tràn cache.
4. Dùng single-flight/request coalescing cho nhiều request mang **cùng token** chưa có cache, nếu thư viện hỗ trợ.
5. Giới hạn retry với backoff/jitter cho lỗi tạm thời; không retry vô hạn trong hot path.

Tối ưu chỉ được áp dụng trong phạm vi bảo đảm rằng **token chưa được kiểm tra không bị coi như hợp lệ**.

## 8. Khả năng chịu lỗi: gateway làm gì khi Authorization Server gặp sự cố?

Introspection đưa AS vào đường xử lý của request API. Nếu AS chậm, lỗi DNS, TLS, xác thực gateway thất bại hoặc quá tải, gateway phải có hành vi xác định trước.

| Tình huống | Quyết định an toàn |
| --- | --- |
| AS trả `active: false` | Từ chối token; không coi lỗi trạng thái này là outage |
| AS trả `active: true` nhưng thiếu metadata bắt buộc | Từ chối hoặc dùng nguồn tin cậy tương đương đã thiết kế |
| AS timeout; có cache **còn hạn và đúng ngữ cảnh** | Có thể dùng theo chính sách, chấp nhận độ trễ thu hồi đã xác định |
| AS timeout; không có cache hợp lệ | **Không cấp quyền**; trả lỗi dịch vụ phù hợp theo chính sách |
| AS trả HTTP 5xx, lỗi xác thực gateway hoặc TLS | Không mặc định token hợp lệ; điều tra và cảnh báo |
| Gateway mới khởi động, cache rỗng và AS không sẵn sàng | Endpoint được bảo vệ không được cho qua chỉ vì lỗi dependency |
| Gateway hết kết nối cache phân tán | Dùng quy tắc fallback đã định; nếu không xác minh được thì fail closed |
| Lỗi event thu hồi | Dựa vào TTL/invalidation reconcile đã thiết kế; không cho cache cũ vô hạn |

**Fail closed** nghĩa là khi thiếu bằng chứng xác minh bắt buộc, gateway **không cho phép truy cập**. Điều này không bắt buộc mọi sự cố xác minh phải trả HTTP 401: một **token thật sự không hợp lệ** thường nhận 401, còn **hạ tầng xác minh tạm thời không hoạt động** có thể nhận 503 để biểu đạt lỗi dịch vụ, đồng thời vẫn chặn request.

### 8.1. Bảo đảm một lớp bảo vệ không trở thành điểm lỗi duy nhất

Có thể dùng:

- Nhiều gateway instance, autoscaling và health check có kiểm soát.
- Nhiều instance AS/introspection, connection pooling, circuit breaker.
- Cache phân tán hoặc cache cục bộ với TTL và invalidation thích hợp.
- Rate limit trước introspection; tách quyền truy cập cho backend nhạy cảm.
- Metrics về p95/p99 introspection, cache hit ratio, request bị từ chối, lỗi AS và độ trễ thu hồi.
- Kiểm thử dependency failure trước khi triển khai.

Không bật chế độ “**temporarily skip auth**” khi AS lỗi. Nếu có đường bảo trì hoặc emergency access, đó phải là cơ chế riêng có danh tính, quyền, giới hạn và audit rõ ràng.

## 9. Nếu access token là JWT thì gateway thay đổi điều gì?

Gateway cũng có thể kiểm tra **JWT access token ký số (JWS)** tại biên. Điểm thay đổi nằm ở cách xác minh token:

| Nội dung | Opaque token | JWT access token (JWS) |
| --- | --- | --- |
| Cách xác minh | Introspection/lookup từ AS | Verify chữ ký bằng khóa đáng tin, kiểm tra claims |
| Yêu cầu mạng thường xuyên | Có nếu không cache | Thường không, khi khóa/JWKS đã cache |
| Trạng thái thu hồi trước hạn | Phát hiện khi introspection cập nhật | Không tự phát hiện chỉ từ chữ ký/`exp` |
| Metadata quyền | Nhận từ AS | Đọc claims **sau khi verify** |
| Sai sót đặc trưng | Tin `active` cũ, bỏ qua audience | Chỉ decode mà không verify, tin sai issuer/algorithm/key |
| Gateway mất kết nối AS | Phụ thuộc cache/chính sách fail closed | Có thể tiếp tục verify bằng khóa còn đáng tin |

Với JWT, gateway phải giới hạn **issuer, audience, thuật toán, kiểu token, JWKS URL**, kiểm tra `exp`, `nbf` nếu có và các yêu cầu của profile được chấp nhận. Header `kid` là gợi ý chọn khóa trong tập tin cậy, không phải căn cứ tự tải khóa từ URL bất kỳ trong token. **JWT được ký đúng nhưng gửi sai audience vẫn phải bị từ chối**.

Nếu gateway chỉ xác minh JWT offline, một token đã thu hồi ở AS có thể vẫn qua được cho đến `exp`. Muốn chặn sớm cần denylist, introspection JWT, đồng bộ trạng thái phiên/grant hoặc cơ chế khác.

Dù là JWT hay opaque, backend vẫn phải kiểm tra quyền chi tiết. Đừng để gateway chấp nhận **ID token** như access token chỉ vì nó là JWT có chữ ký hợp lệ.

## 10. Sender-constrained token qua gateway

Với **Bearer token**, ai nắm được chuỗi token có thể sử dụng nó trong phạm vi token còn hiệu lực. Một số hệ thống dùng **sender-constrained access token** như OAuth mTLS hoặc **DPoP** để ràng buộc token với khóa/chứng chỉ của bên trình token.

Khi gateway là nơi kết thúc TLS hoặc xác minh DPoP, cần chú ý:

- **mTLS-bound access token:** gateway xác minh chứng chỉ client và đối chiếu ràng buộc với token. Nếu backend cần xác nhận sender constraint, phải có cơ chế truyền bằng chứng bảo đảm không bị giả mạo.
- **DPoP-bound access token:** gateway xác minh DPoP proof, phương thức/URI đích, thời điểm, nonce nếu yêu cầu và liên kết với khóa có trong token, theo RFC 9449. Đặc biệt chú ý việc gateway **rewrite path, host, scheme**, vì URI trong proof phải được đối chiếu đúng với HTTP request mà proof bảo vệ.
- Không tự coi token sender-constrained là Bearer thông thường khi chuyển tiếp sang backend. Nếu thay đổi mô hình tin cậy, phải thiết kế ràng buộc ở từng hop và kiểm thử chống replay.

Đây là nhóm yêu cầu nâng cao. Một gateway chỉ hỗ trợ Bearer thường **không thể tự nhận là hỗ trợ DPoP/mTLS-bound token** nếu chưa kiểm tra bằng chứng người trình token.

## 11. Ví dụ cấu hình chính sách gateway và pseudocode

Ví dụ dưới đây minh họa **hợp đồng cấu hình**, không phải cú pháp của một sản phẩm gateway cụ thể:

```yaml
security:
  token_mode: opaque
  introspection:
    url: "https://auth.example/oauth2/introspect"
    authentication: "mtls-or-confidential-client"
    timeout_ms: 500
    positive_cache_ttl_seconds: 15
    fail_policy: "deny"
  routes:
    - path: "/orders/{id}"
      method: "GET"
      audience: "https://api.orders.example"
      required_scopes: ["orders.read"]
      backend: "orders-service"
    - path: "/orders/{id}"
      method: "DELETE"
      audience: "https://api.orders.example"
      required_scopes: ["orders.delete"]
      backend: "orders-service"
    - path: "/billing/invoices/{id}"
      method: "GET"
      audience: "https://api.billing.example"
      required_scopes: ["billing.read"]
      backend: "billing-service"
```

Các con số như `500 ms` hay `15 giây` chỉ là **giá trị ví dụ**. Production phải chọn dựa trên latency thực tế, khả năng AS và mục tiêu thời gian phản ánh thu hồi.

Pseudocode xử lý request:

```text
function gatewayHandle(request):
    route = matchTrustedRoute(request.method, request.path)
    if route == NONE:
        return 404

    enforceUnauthenticatedRateLimitAndRequestLimits(request)

    if route.isPublic:
        return forwardWithPublicRoutePolicy(request, route)

    token = parseOneBearerTokenFromAuthorizationHeader(request)
    if token missing or malformed:
        return 401 with WWW-Authenticate: Bearer

    result = introspectOrGetUnexpiredCache(token, route.validationContext)
    if result is unavailable:
        return 503    // không cho request đi qua

    if result.active is not exactly true:
        return 401 with WWW-Authenticate: Bearer error="invalid_token"

    if !confirmedAudience(result, route.audience):
        return 401

    if !containsAllScopesExactly(result.scope, route.required_scopes):
        return 403 with Bearer insufficient_scope when appropriate

    if mandatoryContextMissing(result):
        return 401

    removeAllUntrustedIdentityHeaders(request)
    context = makeVerifiedContext(result, route)
    return forwardSecurelyToBackend(request, route.backend, context)
```

Trong triển khai thực tế cần xử lý lỗi HTTP của introspection, giới hạn clock skew, phân biệt token invalid với hạ tầng lỗi và kiểm tra từng phương thức/path đúng chính sách. **Gateway không được tự tạo một ngữ cảnh được coi là đã xác minh khi introspection trả lỗi hoặc không thể liên lạc AS.**

### 11.1. Những gì backend tiếp tục phải kiểm tra

```text
function getOrder(request, verifiedContext):
    assert request originates from authenticated gateway
    assert verifiedContext is authentic and bound to this request
    assert verifiedContext audience and scope are acceptable here

    order = ordersRepository.findById(request.orderId)
    if order missing:
        return 404

    if !policy.canRead(
        verifiedContext.subject,
        verifiedContext.clientId,
        verifiedContext.tenant,
        order
    ):
        return 403 or 404 according to resource exposure policy

    return 200 with permitted order fields
```

Hàm trên là mô tả logic. Tùy kiến trúc, backend có thể **xác minh lại access token** thay vì tin metadata gateway, nhưng phải có hợp đồng rõ để không bỏ sót kiểm tra ở cả hai phía.

## 12. Các trường hợp kiểm thử quan trọng

| Trường hợp | Kết quả đúng |
| --- | --- |
| Request bảo vệ không có header `Authorization` | Từ chối 401 |
| Token opaque không tồn tại, introspection `active: false` | Từ chối 401 |
| Introspection HTTP 200 nhưng thiếu `active` | Từ chối |
| Introspection HTTP 500 hoặc timeout, không có cache còn hạn | Chặn truy cập; trả lỗi dịch vụ phù hợp |
| Token đã bị thu hồi nhưng cache active chưa hết hạn | Hành vi theo TTL/SLA đã định; đo độ trễ thu hồi |
| Token có scope đúng nhưng `aud` của Billing API gửi vào Orders API | Từ chối |
| Token có audience đúng nhưng scope chỉ `orders.read`, request DELETE | Từ chối 403 nếu token đã xác thực |
| Token hợp lệ nhưng người dùng không được xem `ord-123` | Backend từ chối |
| Client tự thêm `X-Verified-Subject: admin` | Gateway phải xóa/ghi đè; backend không tin |
| Client gọi trực tiếp `orders.internal` và giả mạo metadata gateway | Bị chặn bởi mạng/service identity hoặc backend verification |
| Route không khớp, URL path có encoded slash hoặc rewrite bất thường | Không bypass chính sách |
| Token hết hạn nhưng cache introspection chưa hết TTL cấu hình | Không chấp nhận token quá `exp` |
| Gateway một region nhận sự kiện thu hồi, region khác chưa nhận | Được phát hiện qua kiểm thử; không vượt SLA thu hồi |
| Hàng loạt token giả gửi đến gateway | Rate limit/bulkhead bảo vệ introspection |
| JWT chữ ký đúng nhưng issuer/audience/typ sai | Từ chối |
| DPoP/mTLS sender-constrained token không có proof/binding hợp lệ | Từ chối theo profile áp dụng |

Ngoài pass/fail, nên kiểm tra p95/p99 latency khi cache hit/miss, tỉ lệ request lỗi khi AS ngừng hoạt động, số introspection trên mỗi token, mức độ phân tán lỗi ở nhiều gateway instance và thời gian thu hồi hiệu lực tại toàn bộ Resource Server liên quan.

## 13. Những lỗi kiến trúc thường gặp

**Lỗi 1: Gateway chỉ kiểm tra token tồn tại.** Nếu chỉ thấy Bearer header rồi cho qua, kẻ tấn công tự tạo chuỗi bất kỳ. Với opaque token phải xác minh trạng thái qua nguồn tin cậy; với JWT phải verify chữ ký và claims.

**Lỗi 2: Dùng một audience cho tất cả API.** Token được cấp cho Orders API có thể bị dùng chéo sang Billing API. Cần audience hợp đồng theo Resource Server hoặc nhóm resource được chủ đích bảo vệ.

**Lỗi 3: Backend tin header do bất kỳ caller nào gửi.** Một request có `X-User-Id: admin` có thể bị giả mạo. Header danh tính chỉ được tin khi do gateway đã xác thực phát hành và backend không có đường vòng không được bảo vệ.

**Lỗi 4: Coi scope là quyền trên mọi bản ghi.** Scope giới hạn loại thao tác; backend còn phải kiểm tra tenant, đối tượng và quy tắc nghiệp vụ.

**Lỗi 5: Khi introspection lỗi thì cho request đi qua.** “Fail open” giúp API có vẻ hoạt động nhưng làm mất ranh giới kiểm soát truy cập. Thay vào đó phải có chính sách fail closed, cache còn hạn và cách báo lỗi dịch vụ rõ ràng.

**Lỗi 6: Cache `active: true` quá lâu.** Token đã thu hồi vẫn được dùng. Cần TTL ràng buộc bởi `exp`, SLA thu hồi và cơ chế invalidation nếu cần.

**Lỗi 7: Coi gateway là lớp bảo vệ duy nhất.** Backend có đường mạng trực tiếp hoặc có endpoint không qua gateway sẽ bỏ qua xác minh. Phải bảo vệ network/service identity và định nghĩa trách nhiệm xác thực ở mọi entry point.

**Lỗi 8: Xử lý URL không thống nhất.** Gateway áp policy trên path khác với path backend nhận sau rewrite, dẫn tới bypass. Kiểm tra canonicalization và routing ngay trong kiểm thử tích hợp.

**Lỗi 9: Ghi token vào log.** Bearer token trong log/tracing là credential có thể bị tái sử dụng. Log request ID, loại lỗi, issuer/subject định danh theo chính sách mà không lưu token nguyên văn.

## 14. Những quyết định cần thống nhất khi thiết kế gateway

Để triển khai thực tế, đội gateway, Authorization Server và các Resource Server cần thống nhất các vấn đề sau:

1. **Route nào cần token**; route nào công khai; mặc định từ chối thế nào khi cấu hình route không khớp.
2. **Token type nào được chấp nhận**: opaque, JWT access token theo profile nào, có sender constraint không.
3. **Nguồn xác minh**: introspection endpoint, phương thức xác thực gateway, trust store/JWKS nếu là JWT.
4. **Audience theo Resource Server** và scope theo hành động; không suy từ prefix URL tùy ý.
5. **Metadata bắt buộc**: subject/client/tenant, cách truyền tới backend, cách backend xác thực nguồn và thực thi quyền.
6. **Caching và thu hồi**: TTL, hạn token, cache key, invalidation nhiều instance, mục tiêu thời gian thu hồi.
7. **Khi AS mất khả năng phục vụ**: timeout, retry/bulkhead, fallback từ cache còn hạn, lỗi HTTP trả client, fail closed.
8. **Kiểm thử và quan sát**: metrics, audit, tracing được che thông tin, kiểm thử bypass gateway và lỗi quyền tài nguyên.

API gateway là vị trí thuận lợi để **thực thi chính sách token nhất quán và giảm tải lặp lại ở các dịch vụ**, đặc biệt khi các Resource Server sử dụng **opaque access token** và cần introspection. Thiết kế an toàn đòi hỏi gateway xác minh token đúng, cache có giới hạn, xử lý sự cố không mở quyền ngoài ý muốn và truyền ngữ cảnh đáng tin. **Resource Server vẫn chịu trách nhiệm về quyền truy cập tài nguyên cụ thể.**

### Tài liệu chuẩn liên quan

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** các vai trò OAuth 2.0 và phát hành access token.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách gửi Bearer token, lỗi `invalid_token` và `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** trạng thái `active`, metadata và bảo vệ introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** cách yêu cầu thu hồi token và mối liên hệ đến trạng thái được kiểm tra.
- **RFC 7519 — JSON Web Token (JWT):** định dạng và các claim thường gặp.
- **RFC 8725 — JSON Web Token Best Current Practices:** xác minh JWT bằng khóa/thuật toán và nguồn tin cậy.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** chỉ định resource dự kiến để hỗ trợ audience restriction.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** xác minh JWT access token theo profile.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** ràng buộc token với khóa của sender.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các nguyên tắc bảo mật OAuth 2.0.
