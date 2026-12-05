# Resource server compromise: mô hình đe dọa khi Resource Server bị chiếm quyền

> **Chương:** Threat model  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Phân tích những gì có thể xảy ra khi **Resource Server (RS)** trong hệ thống OAuth 2.0 dùng **opaque access token** bị chiếm quyền; xác định tài sản, bên tấn công, ranh giới tin cậy, đường đi của token và dữ liệu, tác động tới **introspection**, scope, audience, thời hạn, thu hồi và caching. Thiết kế biện pháp **ngăn chặn, giới hạn phạm vi ảnh hưởng, phát hiện, ứng cứu và khôi phục** dựa trên mô hình đe dọa thực tế. Phân biệt rõ những bảo đảm do Authorization Server (AS) cung cấp với những kiểm tra không còn đáng tin khi chính RS đã bị kiểm soát.

## 1. Resource Server compromise là gì?

**Resource Server compromise** là tình huống một bên không được ủy quyền giành quyền truy cập hoặc điều khiển một phần quan trọng của **Resource Server**: tiến trình ứng dụng, container, máy ảo, tài khoản triển khai, secret của service, lớp proxy, bộ nhớ, kho dữ liệu mà RS truy cập hoặc kênh quản trị.

Một RS trong OAuth thường nhận request:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Với opaque token, RS thường hỏi AS qua introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS trả metadata theo quyền của caller, ví dụ:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Trong trạng thái bình thường, RS kiểm tra metadata và quyền trên đơn hàng trước khi trả dữ liệu. Nhưng khi **RS bị chiếm quyền**, kẻ tấn công có thể lấy token đang đi qua, đọc dữ liệu mà tiến trình RS được phép đọc, đánh cắp credential introspection hoặc sửa logic trả response.

**Điểm cốt lõi:** bảo vệ access token bằng TLS, entropy cao hay introspection **không đảm bảo dữ liệu an toàn nếu chính thành phần xử lý dữ liệu/token bị kiểm soát**. Những biện pháp ấy vẫn có ích để **giảm khả năng tấn công lan sang hệ thống khác và giới hạn thời gian sử dụng credential bị lộ**.

### 1.1. Tình huống minh họa

~~~text
10:00  Một pod orders-api bị chiếm quyền.
10:01  Attacker đọc request Authorization trong bộ nhớ/log.
10:02  Attacker truy vấn dữ liệu đơn hàng qua quyền DB của orders-api.
10:03  Attacker cố dùng một orders-api token ở payments-api.
10:03  payments-api phải từ chối nếu token aud chỉ là orders-api.
10:04  Attacker lấy credential RS dùng cho introspection.
10:05  AS phải chỉ cho caller introspect theo quyền được đăng ký.
10:06  Đội vận hành cô lập pod, vô hiệu hóa credential và rà soát token lộ.
~~~

Đây là **kịch bản threat modeling**, không phải chuỗi sự kiện chắc chắn xảy ra với mọi kiến trúc. Kết quả phụ thuộc quyền thực tế, mạng, dữ liệu được phép đọc, scope/audience, caching và cơ chế phòng vệ độc lập.

### 1.2. Không nhầm RS compromise với AS compromise

| Sự cố | Thành phần bị chiếm | Hậu quả điển hình |
|---|---|---|
| **RS compromise** | API xử lý access token/tài nguyên | Lộ dữ liệu API, token đang đi qua, RS secrets, bypass authorization cục bộ |
| **AS compromise** | Hệ thống phát hành và quản lý token | Có thể ảnh hưởng tới issuance, revocation, introspection và nhiều RS |
| **Client compromise** | Ứng dụng giữ access/refresh token | Lộ token/Client secret/khóa và request do Client gửi |
| **Gateway compromise** | Entry point chung của API | Có thể ảnh hưởng nhiều RS, header, TLS termination và chính sách route |
| **Token store compromise** | Kho metadata của AS | Lộ trạng thái token, metadata hoặc secret tùy mô hình lưu |
| **Database compromise** | Kho nghiệp vụ RS sử dụng | Lộ/sửa dữ liệu, dù token validation còn đúng |

Một sự cố có thể lan sang loại khác nếu hệ thống **dùng chung credential, quyền rộng hoặc trust boundary yếu**. Threat model phải chỉ rõ điều kiện lan truyền, không giả định mọi compromise đều tự động chiếm toàn bộ OAuth infrastructure.

## 2. Tài sản cần bảo vệ

Bắt đầu threat model bằng cách liệt kê **assets** mà RS có thể đọc, thay đổi hoặc sử dụng.

| Asset | RS sử dụng thế nào? | Tổn thất nếu bị lộ/kiểm soát |
|---|---|---|
| **Opaque access token của Client** | Nhận trong Authorization header | Token Bearer có thể bị replay trong thời hạn còn hiệu lực |
| **Introspection credential của RS** | Xác thực RS với AS | Attacker có thể thử hỏi trạng thái token hoặc giả RS theo quyền credential |
| **Introspection response/cache** | Lưu active, scope, aud, exp, sub, client_id, cnf | Lộ metadata; cache bị giả có thể dẫn đến quyết định quyền sai |
| **Dữ liệu tài nguyên** | Đọc/ghi orders, profiles, documents | Rò rỉ, mất toàn vẹn, vi phạm quyền riêng tư |
| **DB/service credentials** | Truy cập database/downstream API | Lateral movement và thực thi hành động ngoài RS |
| **Workload identity/mTLS key** | Xác thực service-to-service | Giả mạo service tới hạ tầng tin cậy |
| **Token exchange credential** | Xin downstream token nếu được phép | Leo thang phạm vi truy cập qua delegated flow |
| **Authorization policy/config** | Xác định scope, audience, tenant/role | Bypass hoặc sửa kiểm tra quyền |
| **Signing/verification trust config** | Tin issuer/endpoint, CA, key | Giả nguồn introspection hoặc trust bypass |
| **Audit/telemetry** | Phát hiện lạm dụng, điều tra | Che giấu dấu vết hoặc làm lộ token |
| **Deployment/IaC secrets** | Đưa bản build vào production | Duy trì quyền truy cập hoặc kiểm soát nhiều instance |
| **Backup/snapshot** | Khôi phục trạng thái | Chứa credential, thông tin khách hàng hoặc state cũ |

**Không chỉ bảo vệ token.** Trong kịch bản RS đã bị chiếm hoàn toàn, **dữ liệu mà RS có quyền truy cập trực tiếp** có thể bị lấy mà attacker không cần replay access token.

### 2.1. Phân loại dữ liệu theo hậu quả

Ví dụ orders-api xử lý:

- **Order identifiers:** có thể dùng để tương quan thông tin người dùng.
- **Thông tin giao hàng:** dữ liệu cá nhân.
- **Tổng tiền và trạng thái đơn:** dữ liệu nghiệp vụ.
- **Thao tác hủy/hoàn tiền:** có tác động tài chính hoặc vận hành.
- **Access logs/traces:** có thể chứa thông tin người dùng hoặc token nếu cấu hình sai.

Điểm đánh giá không chỉ là “token có scope gì?” mà còn là **“process orders-api thật sự có quyền đọc/ghi dữ liệu nào khi không có một request OAuth hợp lệ?”**

### 2.2. Xác định crown jewels

Một hệ thống có thể đặt mục tiêu ưu tiên:

~~~text
Crown jewels:
  - Dữ liệu payment và PII.
  - Quyền cập nhật trạng thái thanh toán/hoàn tiền.
  - Credential dùng để truy cập downstream systems.
  - Quyền sửa policy hoặc triển khai service.
  - Token introspection credentials có phạm vi toàn tổ chức.

Desired security outcome:
  Compromise một orders-api pod không được dẫn đến
  truy cập payments-api hoặc dữ liệu mọi tenant.
~~~

Phần “desired outcome” phải được kiểm thử. Nếu mọi RS cùng dùng một credential DB superuser, mục tiêu này **không thể đạt chỉ bằng việc đặt audience trong token**.

## 3. Kiến trúc và ranh giới tin cậy

Một hệ thống có thể có các vùng:

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"HTTPS + AT"| G["API Gateway / WAF"]
    G -->|"TLS hoặc mTLS"| R["orders-api\nResource Server"]
    R -->|"HTTPS, RS auth"| A["Authorization Server\nIntrospection"]
    A --> T[("Token state store")]
    R -->|"Restricted DB credential"| D[("Orders database")]
    R -->|"Service credential"| P["Payments API"]
    G -.->|"Trusted request context"| R
    O["Monitoring / Audit"] <-->|"Telemetry hạn chế"| G
    O <-->|"Telemetry hạn chế"| R
~~~

**Trust boundaries cần đánh dấu:**

1. **Internet/Client → Gateway:** request và access token đến từ vùng không tin cậy.
2. **Gateway → RS:** backend chỉ được tin metadata đã được Gateway xác thực nếu không có bypass.
3. **RS → AS:** RS là **introspection caller** với quyền riêng, không phải AS.
4. **RS → database:** DB credential có quyền riêng, khác quyền OAuth Client.
5. **RS → downstream RS:** token và workload identity có thể có audience/scope khác.
6. **RS → telemetry/CI/CD:** log, secret và quyền triển khai có thể đi qua boundary mới.
7. **Region/pod → region/pod:** replication/caching không tự là trust equivalence.

### 3.1. Ranh giới nguy hiểm nhất

Nếu một RS được tin tuyệt đối bởi downstream chỉ vì nó nằm trong mạng nội bộ:

~~~text
orders-api compromised
  -> gọi payments-api qua private network
  -> payments-api tin "đến từ nội bộ"
  -> bỏ qua audience, scope hoặc service authorization
~~~

Đây là **lỗ hổng trust boundary**. Đối với các tác vụ cần phân quyền, downstream phải có **authorization độc lập**, không chỉ dựa trên nguồn IP, X-Forwarded-User hoặc sự hiện diện của service mesh mTLS.

### 3.2. Tại sao TLS không bảo vệ dữ liệu ngay trong RS?

TLS bảo vệ dữ liệu **trên kết nối** đã được xác thực và mã hóa. Sau khi Gateway hoặc RS kết thúc TLS, process xử lý request cần đọc header/body và có thể đọc plaintext token.

Do vậy:

- TLS giúp chống người nghe lén trên mạng.
- TLS **không** che token khỏi process hợp lệ mà attacker đã chiếm.
- mTLS service-to-service có thể xác thực workload, nhưng nếu attacker kiểm soát workload đang sở hữu private key hoặc đường ký, họ có thể lợi dụng quyền hiện hành của workload.

## 4. Phạm vi compromise và giả định về attacker

Không nên nói “RS bị hack” mà không xác định **cấp độ kiểm soát**.

| Cấp độ | Attacker có thể làm gì? | Điều chưa chắc làm được |
|---|---|---|
| **Lộ access log** | Đọc những token/thông tin đã bị ghi lại | Chưa chắc truy cập RAM hay DB |
| **Đọc file/container volume** | Đọc config, secret, cache trên disk | Chưa chắc thay đổi logic request |
| **Đọc memory/process** | Lấy bearer tokens, credentials, dữ liệu đang xử lý | Chưa chắc có quyền triển khai hoặc DB admin |
| **Remote code execution trong process** | Thực thi logic dưới danh tính RS, lấy credential, sửa xử lý request | Chưa chắc chiếm AS hoặc các RS khác |
| **Chiếm pod/node** | Can thiệp workload và network, có thể đọc secret/mount | Phụ thuộc isolation của cluster và quyền node |
| **Chiếm CI/CD/deployment identity** | Thay build/config, tạo persistence | Phụ thuộc phạm vi quyền CI và kiểm soát ký artifact |
| **Chiếm API Gateway chung** | Ảnh hưởng nhiều routes, headers và TLS boundary | Không mặc định có quyền token issuance của AS |

### 4.1. Các khả năng attacker cần xem xét

Một threat model thực tế có thể xem:

- Có thể đọc **Bearer token** đang đi qua RS hay không?
- Có thể ghi/đọc **introspection cache** và giả **active=true** không?
- Có thể truy cập **introspection credential** hoặc workload certificate không?
- Có thể gọi AS hoặc downstream từ network identity của RS không?
- Có thể sửa **middleware authorization** trước khi route được xử lý không?
- Có thể lấy dữ liệu qua **DB account của RS** không?
- Có thể thay đổi log, audit hoặc security alerts không?
- Có thể tạo token mới qua một flow hợp lệ với **Client credential** mà RS được trao không?
- Có thể sửa Gateway policy, deployment hoặc namespace secrets không?

Không giả định attacker có quyền AS signing key chỉ vì chiếm RS; với **opaque token**, RS thường **không cần giữ khóa ký token của AS** để kiểm tra trạng thái.

### 4.2. Mục tiêu an toàn mong muốn

Một mục tiêu có thể kiểm thử:

> Khi một instance orders-api bị chiếm quyền, thiệt hại được giới hạn vào quyền và dữ liệu riêng của instance/service; attacker không được tự tạo access token hợp lệ, không được truy vấn introspection của token ngoài phạm vi được cho phép, và không được dùng credential của orders-api để truy cập payments-api với quyền cao hơn.

**Không thể hứa cô lập tuyệt đối** khi RS có full access tới một database dùng chung chứa dữ liệu mọi tenant. Phải thiết kế giới hạn quyền từ trước.

## 5. STRIDE: liệt kê dạng đe dọa

**STRIDE** là khung giúp tổ chức phân tích đe dọa theo sáu nhóm.

| Nhóm | Resource Server compromise có thể gây gì? | Kiểm soát tiêu biểu |
|---|---|---|
| **S — Spoofing** | Dùng RS credentials để giả service/caller introspection | Workload identity riêng, short-lived credentials, rotation, AS authorization |
| **T — Tampering** | Sửa policy, dữ liệu DB, introspection cache hoặc response | Đặt enforcement ở boundary độc lập, write restrictions, integrity controls |
| **R — Repudiation** | Xóa/sửa local logs để phủ nhận thao tác | Audit tập trung, immutable/write-once records, correlation IDs |
| **I — Information disclosure** | Lấy raw tokens, user metadata, DB data, secrets | Data minimization, redaction, isolation, least privilege |
| **D — Denial of service** | Làm RS/AS quá tải qua introspection hoặc phá cache | Rate limits, quotas, circuit breakers, HA, bounded retry |
| **E — Elevation of privilege** | Dùng service identity truy cập DB/downstream vượt phạm vi | Separate roles, audience restrictions, policy at each downstream |

### 5.1. Vì sao STRIDE chưa đủ?

STRIDE giúp **không bỏ sót loại rủi ro**, nhưng không quyết định:

- Kịch bản nào khả thi trên hạ tầng cụ thể?
- Attacker đã có những quyền nào?
- Tài sản nào có giá trị nhất?
- Biện pháp nào thực sự độc lập khỏi RS?
- Mức thiệt hại và độ trễ phát hiện?
- Đội nào sở hữu phương án ứng cứu?

Cần chuyển các nhóm STRIDE thành **attack scenarios có điều kiện, bằng chứng, impact và control rõ ràng**.

## 6. Attack tree: từ một RS bị chiếm tới hậu quả

~~~mermaid
flowchart TD
    ROOT["Attacker kiểm soát orders-api"] --> T["Đánh cắp token/credentials"]
    ROOT --> D["Đọc/sửa dữ liệu trực tiếp"]
    ROOT --> B["Bypass policy ở RS"]
    ROOT --> L["Lateral movement"]
    ROOT --> P["Che giấu và duy trì truy cập"]

    T --> T1["Raw access token trong RAM/log"]
    T --> T2["Introspection caller credential"]
    T --> T3["Downstream service credential"]

    D --> D1["Orders DB qua quyền service"]
    B --> B1["Bỏ qua middleware"]
    B --> B2["Giả cache active/claims"]

    L --> L1["Reuse AT ở API khác"]
    L --> L2["Gọi downstream qua workload identity"]
    L --> L3["Lợi dụng shared credentials"]

    P --> P1["Xóa local logs"]
    P --> P2["Sửa workload/config"]
~~~

Các nhánh có thể bị chặn bởi kiểm soát khác nhau:

- **Audience** chặn token reuse tại một RS khác **nếu RS kia xác minh audience đúng**.
- **AS introspection caller authorization** giảm khả năng credential một RS dò metadata token bất kỳ.
- **DB least privilege** giới hạn lượng dữ liệu RS có thể truy cập trực tiếp.
- **DPoP/mTLS-bound access token** giảm nguy cơ dùng token bị lộ **bên ngoài** mà không có khóa/chứng thư tương ứng.
- **Independent audit** khiến việc xóa local log không xóa được tất cả bằng chứng.
- **Separate deployment identity** giảm đường từ pod compromise sang chỉnh sửa toàn môi trường.

**Không có kiểm soát đơn lẻ nào giúp một RS đã bị chiếm hoàn toàn trở thành môi trường đáng tin.**

## 7. Đánh cắp Bearer opaque access token tại RS

### 7.1. Token đi qua những nơi nào?

~~~text
Client -> Gateway -> RS:
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Các nơi token có thể xuất hiện trong một khoảng thời gian:
  - HTTP request parser.
  - Reverse proxy/WAF đã terminate TLS.
  - Application memory.
  - Middleware authentication.
  - Introspection request body do RS tạo.
  - Debug log/trace nếu redaction sai.
  - Crash dump hoặc heap dump.
  - Introspection cache key nếu lưu raw token.
~~~

Ngay cả khi AS **chỉ lưu HMAC token digest**, process RS vẫn phải **nhận chuỗi raw token từ Client** để gửi introspection. Một attacker đã có quyền đọc RAM của RS có thể lấy token mà không cần tấn công database của AS.

### 7.2. Những gì attacker có thể làm với token bị lộ

Giả sử token Bearer:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

Attacker có thể thử:

- Gọi **orders-api** khi token còn active và có quyền phù hợp.
- Gọi một API khác để tìm lỗi **audience validation**.
- Dùng token với route nhạy cảm để tìm lỗi **scope/ownership check**.
- Đưa token vào log hoặc tool khác, làm tăng khả năng credential tiếp tục rò rỉ.

Tuy nhiên, **token không tự có quyền ở payments-api** nếu audience chỉ là orders-api và payments-api thực thi audience đúng.

### 7.3. Token đã bị đánh cắp có hết hiệu lực ngay không?

Không. Việc RS compromise được phát hiện **không tự làm tất cả token trước đó inactive**. Cần:

- Xác định tập token có khả năng bị lộ.
- Tìm mốc thời gian từ lúc attacker có khả năng đọc request/log.
- Revoke token/grant liên quan theo chính sách AS.
- Giới hạn introspection positive cache và đưa invalidation khi có khả năng.
- Giảm khả năng attacker tiếp tục lấy token mới bằng **cách cô lập RS trước hoặc đồng thời với revocation**.

**Chỉ revoke token mà không cô lập RS bị chiếm** sẽ khiến attacker tiếp tục lấy token mới từ các request hợp lệ sau đó.

### 7.4. Không kỳ vọng token entropy giúp khi raw token đã lộ

Token ngẫu nhiên 256-bit có ích chống **guessing**. Một khi attacker có nguyên chuỗi, entropy không ngăn **replay của Bearer token**.

Bảo vệ cần nằm ở **sender constraint**, scope/audience hẹp, TTL, revocation và cô lập trust boundary.

## 8. Introspection credential của RS bị lộ

Trong kiến trúc opaque token, RS thường có quyền gọi **AS introspection endpoint**. Đó có thể là Client credential, private key/certificate hoặc một workload identity được AS công nhận.

Ví dụ:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

Attacker chiếm RS có thể cố truy cập **RS_INTROSPECTION_CREDENTIAL**. Điều này khác với việc chiếm **AS**; credential introspection chỉ nên có **phạm vi quyền hạn chế**.

### 8.1. Nguy cơ chính

- Giả RS gọi introspection để **kiểm tra các token attacker có được**.
- Khai thác endpoint cung cấp quá nhiều metadata như subject, client_id, audience hoặc grant data.
- Gây tải lớn AS bằng hàng loạt introspection requests.
- Lợi dụng credential dùng chung giữa nhiều RS để xem trạng thái token của ứng dụng khác.
- Dùng introspection permission như đường khám phá hệ thống nếu AS không giới hạn thông tin trả về.

**AS không nên coi caller chỉ cần xác thực thành công là được xem mọi token trong toàn hệ thống**.

### 8.2. AS phải thực thi authorization của caller

Thiết kế phòng vệ:

1. RS có **credential/identity riêng** cho chức năng introspection.
2. AS xác minh caller và chỉ cho phép **token/audience/resource/tenant phù hợp**.
3. AS có thể trả **active=false** cho token không thuộc phạm vi caller theo chính sách, hoặc từ chối request đúng quy tắc; không tiết lộ metadata ngoài quyền.
4. Chỉ công bố trường metadata thực sự cần cho RS.
5. Rate limit, quota và audit được thực hiện tại AS, độc lập với RS.
6. Credential introspection không mang quyền **phát hành hoặc revoke token** nếu không có lý do riêng.

Một credential chỉ có quyền **introspect orders-api tokens** không nên dùng được để xin **payments:execute**.

### 8.3. Phân biệt lỗi caller với token inactive

| Kết quả | Ngữ nghĩa |
|---|---|
| **HTTP 200 + active=true** | Token có trạng thái hợp lệ trong ngữ cảnh AS xác nhận |
| **HTTP 200 + active=false** | Token không được xác nhận hoạt động cho câu hỏi/caller |
| **HTTP 401/403 introspection** | Caller RS không được xác thực/cho phép |
| **Timeout/5xx** | Không có kết luận trạng thái mới |
| **TLS certificate error** | Chưa xác minh được AS endpoint |

Khi credential introspection của RS bị revoke, **RS hợp pháp có thể ngừng xác minh được token**. Hệ thống phải ưu tiên **không fail open**, đồng thời triển khai kế hoạch cấp credential mới và rollback/traffic management.

## 9. Quyền đọc dữ liệu tại AS từ introspection bị lạm dụng

Giả sử introspection response trả quá nhiều metadata:

~~~json
{
  "active": true,
  "sub": "user-42",
  "email": "person@example.vn",
  "customer_tier": "premium",
  "scope": "orders:read payments:execute",
  "aud": ["orders-api", "payments-api"],
  "exp": 1893489300,
  "internal_risk_label": "high"
}
~~~

Không phải metadata nào ở ví dụ cũng là trường RFC 7662 mặc định; các trường bổ sung do AS và profile quyết định. Một RS bị chiếm có thể tận dụng những trường **không cần thiết** để thu thập thông tin nhạy cảm.

### 9.1. Giảm metadata theo người hỏi

Đối với orders-api, response có thể chỉ cần:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Nếu token dùng DPoP/mTLS-bound, RS còn cần **confirmation metadata** phù hợp. AS nên cân nhắc có cần **email, tenant display name, internal risk scores** hay không.

**Data minimization không thay authorization**, nhưng giúp giảm thiệt hại nếu một RS lộ introspection responses.

### 9.2. Không để AS tin claims do RS gửi

RS gửi token và thông tin xác thực caller. Nó **không được tự yêu cầu AS trả active=true** bằng tham số như “trusted=true” do Client/RS không đủ thẩm quyền quyết định.

Authorization Server phải **tra trạng thái token có thẩm quyền** và tự áp policy. Một RS bị chiếm không được sửa **issued_at, exp, aud, scope, client_id** trong token state bằng API introspection.

### 9.3. Không nhầm token_type_hint với bằng chứng loại token

**token_type_hint=access_token** chỉ là hint để AS tối ưu tra cứu; nó không chứng minh chuỗi token chắc chắn là access token. AS và RS phải áp loại credential được kiểm chứng theo hợp đồng, tránh refresh token/ID token confusion.

## 10. Bypass kiểm tra quyền ở một RS đã bị chiếm

Đây là giới hạn bảo vệ quan trọng của OAuth.

Một RS khỏe mạnh có thể thực hiện:

~~~text
Request -> TLS/Gateway -> parse token -> introspect
        -> active -> exp -> aud -> scope -> tenant/ownership
        -> database operation
~~~

Nhưng khi attacker **kiểm soát process RS**, họ có thể thay logic hoặc gọi DB trực tiếp trong quyền hiện có.

### 10.1. “Có middleware” không chứng minh middleware còn chạy

Nếu middleware trong **cùng tiến trình bị chiếm**, attacker có thể:

- Bỏ qua một đoạn xác minh.
- Giả kết quả introspection cache.
- Thay principal/context nội bộ.
- Trả response trực tiếp từ DB.
- Bỏ kiểm tra ownership.

Vì thế **kiểm soát chạy trong vùng đã compromise không được coi là boundary độc lập** khi đánh giá khả năng hạn chế attacker.

### 10.2. Defense-in-depth thật sự phải độc lập

Ví dụ:

- DB account của orders-api chỉ được đọc các bảng cần thiết.
- Payments API tự xác minh token/audience và authorizes từng operation.
- AS hạn chế introspection caller và issuance.
- Gateway buộc mọi inbound request qua policy riêng, chặn backend direct access.
- Audit được gửi tới một service độc lập với quyền ghi append-only.
- Cloud IAM không cho pod dùng identity của AS hoặc triển khai service khác.

**Independent enforcement** không ngăn attacker làm mọi việc trong quyền hợp pháp của compromised RS, nhưng **giảm phạm vi mà nó có thể tác động**.

### 10.3. Row-level security có giúp không?

Nếu database có policy **row-level security** dựa trên identity/context thực sự được DB xác thực và không thể bị RS tự giả mạo, có thể giảm phạm vi dữ liệu bị lộ.

Ngược lại, nếu database chỉ tin biến **tenant_id** do RS có quyền tự SET rồi bỏ qua mọi kiểm tra, một RS bị chiếm có thể giả tenant khác. **Đặt RLS không tự tạo một boundary độc lập** khi nguồn identity/context vẫn do compromised RS kiểm soát.

## 11. Audience và scope giới hạn lateral movement như thế nào?

### 11.1. Audience restriction

Ví dụ AS cấp token:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

Một attacker lấy token tại orders-api rồi mang tới payments-api:

~~~http
POST /payments/transfer HTTP/1.1
Host: payments.example.vn
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
~~~

**payments-api phải từ chối** do audience không dành cho payments-api, dù token có active=true tại AS.

Điều kiện: payments-api phải thực sự kiểm tra **audience của chính mình** và tin metadata từ AS. Nếu nó chỉ kiểm tra active=true thì audience restriction không được thực thi.

### 11.2. Scope không thay domain authorization

Token có scope **orders:read** có thể cho phép đọc đơn hàng thuộc user/tenant phù hợp. Nhưng không có nghĩa user được đọc **mọi** đơn hàng.

RS khỏe mạnh cần kiểm tra:

~~~text
token active
AND token audience == orders-api
AND token scope includes orders:read
AND request tenant belongs to trusted principal context
AND requested order belongs to permitted domain
~~~

Khi **orders-api đã bị chiếm hoàn toàn**, các kiểm tra nằm trong process có thể bị bỏ qua. Nếu cần bảo vệ dữ liệu ngay cả khi process lỗi, phải giới hạn DB/API permissions và đặt kiểm soát riêng ở boundary độc lập.

### 11.3. Multi-audience token làm tăng blast radius

Một token cấp cho:

~~~json
{"aud": ["orders-api", "payments-api"]}
~~~

có thể dùng ở cả hai RS nếu scope/policy phù hợp. Nếu token bị lộ tại orders-api, nó có khả năng bị thử ở payments-api.

**Ưu tiên cấp token theo resource cụ thể** khi kiến trúc cho phép, tham khảo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707). Không dùng một token có quyền quá rộng chỉ để giảm số lần Client xin token.

### 11.4. Không tin dữ liệu audience/scope từ Client request

RS phải dùng metadata đã được AS xác minh. Attacker không được chuyển:

~~~text
X-Token-Scope: payments:execute
X-Token-Audience: payments-api
~~~

thành quyền thật. Headers do Client khai không là chứng cứ cấp quyền OAuth.

## 12. Token bị dùng ở downstream: giao tiếp service-to-service

RS có thể gọi service khác để hoàn thành API request.

~~~mermaid
flowchart LR
    C["Client"] -->|"AT audience orders-api"| O["orders-api"]
    O -->|"Service credential hoặc AT downstream"| P["payments-api"]
    O -->|"DB credential"| D[("Orders DB")]
    A["AS"] -->|"Cấp token audience riêng"| O
    P -->|"Xác minh identity/token riêng"| A
~~~

### 12.1. Anti-pattern: forward nguyên access token

Một thiết kế nguy hiểm:

~~~text
orders-api nhận access token cho orders-api.
orders-api forward nguyên token ấy sang payments-api.
payments-api chấp nhận vì active=true và cùng issuer.
~~~

Sai vì token được cấp cho orders-api có thể **không dành cho payments-api**. Audience phải được kiểm tra tại service nhận.

### 12.2. Khi cần delegated downstream access

Một số kiến trúc cần orders-api gọi payments-api nhân danh user. Có thể cân nhắc **token exchange** hoặc token được AS cấp riêng theo audience, scope và policy phù hợp.

Không tự biến một token orders:read thành payments:execute. Token exchange phải do AS kiểm soát, ràng buộc Client/actor/subject, resource và hạn, không phải tự cấp quyền do RS khai.

### 12.3. Workload identity không đồng nghĩa user authorization

mTLS giữa orders-api và payments-api có thể xác thực **service identity**. Nó không tự chứng minh user-42 được phép tạo payment trên đơn 123.

Downstream phải kiểm tra đúng **kiểu quyền**: service-to-service privilege, delegated user privilege, resource ownership và bất kỳ chính sách cần thiết nào.

### 12.4. Hạn chế service account

- Không dùng cùng Client secret cho mọi RS.
- Không cấp quyền token issuance rộng cho introspection-only service.
- Giới hạn DB permissions theo nhiệm vụ orders-api.
- Không chia sẻ cloud IAM role mạnh giữa workload không cùng trust boundary.
- Ưu tiên short-lived workload credentials/rotation và theo dõi issuance.
- Có khả năng revoke/disable identity của một RS mà không cắt toàn bộ hệ thống.

## 13. DPoP-bound token có giúp khi RS bị chiếm không?

**Có ích trong phạm vi cụ thể, nhưng không bảo vệ được mọi thứ.**

Với DPoP-bound access token:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF>
~~~

AS ràng buộc token với **cnf.jkt**, RS phải kiểm tra proof signature, key binding, htm/htu, iat, jti, ath và nonce khi áp dụng.

### 13.1. Nếu attacker chỉ lấy token từ RS

Nếu private key DPoP nằm ở Client và **không bị lộ**, attacker không thể tự tạo proof mới cho request ở một RS độc lập mà họ không kiểm soát.

Điều này làm giảm khả năng mang token bị lộ tại orders-api sang một API khác và giả người dùng.

### 13.2. Nếu attacker lấy token và một proof đã dùng

Một DPoP proof có jti đã được chấp nhận nên bị replay detection từ chối khi trình lại trong cùng phạm vi bảo vệ, nếu RS khác có replay state nhất quán.

Nếu proof chưa được dùng, attacker có thể cố **race** dùng proof trước Client trong cửa sổ thời gian/nonce. Vì vậy, DPoP không thay thế TLS, jti replay cache và hạn proof.

### 13.3. Nếu chính RS xác minh proof đã bị chiếm

Attacker kiểm soát chính **orders-api** có thể bỏ qua bước proof validation hoặc đọc dữ liệu bằng quyền process; **DPoP không biến process đó thành đáng tin**.

DPoP chủ yếu giúp giảm khả năng **reuse token bên ngoài** nơi attacker có quyền kiểm soát, khi key chưa bị chiếm và những RS khác thực thi binding.

### 13.4. Nếu Client key cũng bị lộ

Khi attacker có cả access token và private key DPoP, họ có thể tạo proof hợp lệ. Hệ thống vẫn cần expiration, revocation, key rotation/re-authorization, monitoring và xử lý sự cố.

### 13.5. Không nhầm DPoP với JWT access token

DPoP proof là JWT; access token vẫn có thể là opaque. Với opaque token, RS lấy **cnf.jkt** từ AS introspection hoặc nguồn tin cậy tương đương.

Đừng tin public key do attacker tự đưa trong proof nếu không đối chiếu **cnf.jkt đã được AS ràng buộc với access token**.

## 14. mTLS-bound token và giới hạn của certificate binding

[RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) mô tả mTLS Client authentication và certificate-bound access token.

Ví dụ introspection metadata:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "exp": 1893489300,
  "cnf": {
    "x5t#S256": "<CLIENT_CERTIFICATE_THUMBPRINT>"
  }
}
~~~

RS so chứng thư Client được xác thực trên kết nối với binding AS đã cung cấp.

### 14.1. Khi chỉ token bị lộ

Attacker không có chứng thư/private key tương ứng sẽ khó trình token ở một RS độc lập có kiểm tra mTLS binding.

### 14.2. Khi RS process bị chiếm

mTLS của Client **không che dữ liệu khỏi RS đã được phép xử lý request**. Attacker có thể lợi dụng quyền và dữ liệu của process compromised.

mTLS **workload service-to-service** cũng khác mTLS **certificate-bound access token**. Workload certificate không tự cho phép RS bỏ qua audience/scope.

### 14.3. Khi RS dùng mTLS để xác thực với AS

Nếu private key/identity của RS dùng để gọi introspection bị chiếm quyền sử dụng, cần revoke/rotate workload credential hoặc giảm quyền ở AS. Một HSM có thể hạn chế xuất raw private key nhưng attacker kiểm soát process được phép ký vẫn có thể **sử dụng khả năng xác thực trong thời gian compromise**.

## 15. Introspection cache: bị đọc hoặc bị sửa

RS có thể cache kết quả introspection:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

### 15.1. Cache disclosure

Nếu attacker đọc cache, họ có thể biết:

- Token identifier nếu cache key lưu raw token.
- Metadata về subject, Client, scope, audience.
- Thời gian hiệu lực và patterns truy cập.

**Không dùng raw bearer token làm cache key** trong nơi có khả năng bị log/dump. Có thể dùng **HMAC digest** với secret riêng để giảm phơi bày tại tầng cache.

Nhưng nếu attacker đã đọc RAM nơi RS nhận token, **HMAC key không cứu được mọi token đang đi qua**. Đây là kiểm soát giảm rủi ro, không bảo đảm tuyệt đối.

### 15.2. Cache tampering

Nếu attacker sửa cache entry:

~~~text
active=false -> active=true
scope=orders:read -> orders:write
aud=orders-api -> payments-api
~~~

và middleware tin cache không xác minh integrity, quyết định quyền có thể sai.

Kiểm soát:

- Cache trong boundary được giới hạn quyền ghi.
- Không dùng một Redis cache công khai chung cho nhiều hệ thống.
- Namespace theo issuer/audience/tenant/policy.
- Giới hạn ai có thể thay active metadata.
- Independent enforcement khi cần kiểm soát nguy cơ RS process bị chiếm.
- Kiểm tra exp và các policy ở nơi có thể tin cậy.

**Nếu attacker có quyền sửa chính process authorization**, cache ACL đơn thuần không ngăn họ bypass code. Threat model cần ghi nhận residual risk.

### 15.3. Cache key phải chứa đủ ngữ cảnh

Một biểu thức khái niệm:

~~~text
cache_key =
    HMAC(cache_secret, raw_access_token)
    + trusted_issuer_id
    + resource_server_audience
    + tenant_or_validation_policy_context
~~~

Ghép theo cấu trúc không nhập nhằng. Kết quả introspection cho orders-api không được tự áp cho payments-api.

### 15.4. Cache TTL và thu hồi

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_policy_cache_ttl,
        remaining - safety_margin
    )
)
~~~

Không giữ **active=true** vượt exp. Cache hit vẫn cần kiểm tra scope/audience, quyền tài nguyên và sender proof nếu có.

Nếu AS thu hồi token tại thời điểm t, RS cache active=true có thể còn hợp lệ theo policy trong vài giây; cần có **revocation-lag budget**. Khi RS bị chiếm, attacker có thể thao túng cache hoặc tắt revalidation, nên **cô lập compromised RS** quan trọng hơn chỉ giảm TTL.

## 16. Expiration, rotation và revocation trong sự cố RS

### 16.1. Access token TTL ngắn

TTL ngắn giúp giới hạn khoảng thời gian một **Bearer token bị lộ** có thể dùng trước expiration, nếu không có grant/credential cho attacker xin token mới.

Nhưng nếu compromised RS tiếp tục phục vụ traffic, attacker có thể lấy **nhiều token mới liên tục**; giảm TTL không tự xử lý nguyên nhân.

### 16.2. Revocation

AS có thể đánh dấu access token inactive theo [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) và chính sách nội bộ.

Kế hoạch ứng cứu phải trả lời:

- Những token nào đi qua RS trong khoảng compromise?
- Có thể revoke theo grant, Client, tenant hoặc family không?
- Ảnh hưởng đến người dùng/Client hợp pháp thế nào?
- RS/cache/replica mất bao lâu nhận biết?
- Có cần đổi Client credentials hoặc DPoP/mTLS keys không?
- Có phương thức reauthorization/recovery an toàn cho người dùng không?

### 16.3. Refresh token thường không nên có ở RS

RS nhận **access token** cho Resource API, không cần raw refresh token để introspect hoặc thực hiện authorization.

Nếu một compromised RS có thể đọc **refresh token của người dùng**, đó là tín hiệu thiết kế Client/server boundary sai hoặc có flow đặc biệt cần được đánh giá lại.

Nếu backend đồng thời đóng vai **OAuth Client và RS**, phải tách vai trò/logical permissions/credential storage; đừng giả định mọi credential thấy trong process đều thuộc nhu cầu RS.

### 16.4. Refresh token rotation không thay containment

Nếu Client dùng refresh token rotation, việc attacker chỉ lấy access token qua RS không nhất thiết cho phép attacker refresh. Điều này có ích.

Tuy nhiên, nếu attacker có quyền **Client secret hoặc refresh token** do kiến trúc đặt chúng trong cùng process, có thể cần thu hồi family, rotate Client credential và xử lý reuse.

### 16.5. Token issuance policy sau compromise

AS có thể áp quyết định:

- Tạm chặn hoặc hạn chế Client/service identity bị nghi compromised.
- Giảm token TTL hoặc scope cho workload có rủi ro, theo policy.
- Yêu cầu reauthentication/authorization lại.
- Phát hành token audience hẹp cho deployment mới.
- Giám sát issuance/introspection sau khi khôi phục.

**Không đơn giản đặt mọi token của tổ chức hết hạn ngay nếu chưa đánh giá ảnh hưởng và phạm vi**, nhưng cũng không chỉ dựa vào expiration tự nhiên khi credential đang bị lạm dụng.

## 17. Logs, traces và crash dumps: đường lộ token thứ cấp

Một RS có thể bị chiếm quyền **qua nơi lưu logs**, không nhất thiết qua request handler.

### 17.1. Anti-pattern: log toàn bộ headers

~~~text
[DEBUG] GET /orders/123
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
X-Request-Id: ...
~~~

Log tập trung có thể truy cập bởi nhiều người và có retention dài hơn access token TTL. Khi token chưa hết hạn, bên đọc log có thể sử dụng nó. Tệ hơn, log có thể chứa **refresh token hoặc RS introspection credential** nếu middleware ghi mọi request.

### 17.2. Redaction theo lớp

- Gateway/WAF: redact **Authorization**, **DPoP**, Cookie, Client assertions.
- Application: không ghi raw access token, token endpoint/introspection body.
- Tracing: cấm capture sensitive headers/bodies theo mặc định.
- Error reporting: không đính kèm full HTTP dumps có credentials.
- Crash/heap dumps: hạn chế tạo, bảo vệ truy cập và thời hạn retention.
- Observability: safe token identifier dẫn xuất, không biến token thành metric label.

### 17.3. Audit độc lập

Nếu attacker có quyền xóa local logs, cần **centralized audit** mà RS chỉ có quyền ghi tối thiểu, không được xóa hoặc sửa sự kiện đã được lưu.

Không khẳng định “immutable logs” nếu attacker cùng nắm cả cloud IAM quản lý log bucket. Phân tách quyền quản trị và kiểm thử khả năng xóa/sửa log là yêu cầu quan trọng.

### 17.4. Phản ứng khi phát hiện raw token trong logs

1. Chặn tiếp tục ghi credentials.
2. Hạn chế người có thể đọc logs đã có.
3. Xác định khoảng thời gian và loại credential bị lộ.
4. Thu hồi/rotate credential theo rủi ro và phạm vi.
5. Rà soát dấu hiệu sử dụng token bất thường.
6. Điều chỉnh retention, redaction và alert.
7. Xác minh bằng test dữ liệu giả, không dùng credential thật.

**Xóa log mà không revoke credential còn hạn** có thể chưa đủ để loại bỏ tác động.

## 18. API Gateway compromise hoặc bypass làm thay đổi threat model

Nếu Gateway kiểm tra token rồi chuyển tiếp một identity header:

~~~http
X-Authenticated-Subject: user-42
X-Authenticated-Scopes: orders:read
~~~

Backend chỉ nên tin những trường này nếu:

- Gateway đã xác minh token/proof đúng.
- Client không thể tự giả headers đó.
- Gateway xóa/ghi đè headers từ nguồn không tin.
- Gateway–backend được xác thực và bảo vệ.
- Backend không có đường public bypass Gateway.
- Context có tính toàn vẹn và ràng buộc đúng request.

### 18.1. Khi RS bị chiếm

Nếu attacker kiểm soát backend, họ có thể bỏ qua identity headers hoặc xử lý dữ liệu trực tiếp. Gateway giúp ngăn **những request không được phép đi qua edge**, nhưng không kiểm soát mọi hoạt động nội bộ của process đã bị chiếm.

### 18.2. Khi Gateway bị chiếm

Một Gateway chung bị kiểm soát có thể:

- Thấy Bearer tokens của **nhiều RS**.
- Sửa forwarded identity/authorization context.
- Định tuyến traffic tới endpoint sai.
- Can thiệp DPoP htu context và HTTP methods.
- Làm mất redaction hoặc tăng logging nhạy cảm.

Vì thế cần threat model riêng cho Gateway compromise, không xem nó là cùng phạm vi với một orders-api pod.

### 18.3. Không tin X-Forwarded-* tự khai

Header **X-Forwarded-Proto: https** không là bằng chứng TLS nếu attacker có thể gửi trực tiếp. Hãy xác minh **trusted proxy chain** và không để backend bị truy cập ngoài boundary dự kiến.

## 19. Data store và tenant isolation

### 19.1. Database least privilege

Một orders-api có thể chỉ cần:

~~~text
SELECT / UPDATE trên orders theo những operation được cho phép
Không cần:
  - Quyền schema admin.
  - Quyền đọc Client secrets.
  - Quyền đọc payments ledger.
  - Quyền xuất toàn database.
  - Quyền tạo user DB mới.
~~~

Thiết kế DB role riêng giảm hậu quả khi process bị chiếm. Nơi có thể, dùng **stored procedures, RLS với identity không thể giả hoặc data access services** để tạo boundary có kiểm soát.

### 19.2. Phân quyền tenant

Nếu một instance phục vụ nhiều tenant và dùng một DB credential có quyền đọc tất cả, **một RS compromise có thể ảnh hưởng mọi tenant** ngay cả khi API request bình thường luôn kiểm tra tenant.

Nếu mục tiêu là cô lập tenant mạnh:

- Cân nhắc partition dữ liệu/credentials theo tenant hoặc trust domain.
- Kiểm soát quyền ở data service/database độc lập.
- Tránh tenant context chỉ là biến do compromised process tự khai.
- Kiểm tra khả năng truy xuất dữ liệu không cần qua HTTP API.
- Đánh giá tradeoff chi phí, vận hành và complexity.

### 19.3. Backup/snapshot là tài sản độc lập

Trong một sự cố, snapshot có thể chứa PII hoặc secrets và bị truy cập bằng quyền storage của workload.

Không trao quyền đọc backups hoặc quản trị snapshot cho service account chỉ cần truy cập dữ liệu runtime. Backup/restore phải được bảo vệ bởi identity riêng, encryption và audit.

## 20. Network segmentation và service identity

Một kiến trúc nhiều service có thể dễ bị lateral movement nếu mọi pod:

~~~text
- Gọi được mọi API nội bộ.
- Dùng chung Kubernetes service account.
- Dùng chung DB credential.
- Có quyền đọc toàn bộ secrets namespace.
- Được tin chỉ vì đi từ private IP.
~~~

### 20.1. Kiểm soát mạng

- **Default-deny network policy** giữa các nhóm service khi khả thi.
- Chỉ mở egress từ orders-api tới AS introspection, Orders DB và downstream thật sự cần.
- Chặn truy cập metadata/admin endpoints không cần thiết.
- Kiểm soát DNS và endpoint allowlist theo hợp đồng.
- Giám sát egress bất thường và lượng dữ liệu xuất.

Network segmentation giới hạn đường kết nối nhưng **không thay authorization**: nếu orders-api được phép gọi payments-api, payments-api vẫn phải kiểm tra quyền của mỗi thao tác.

### 20.2. Workload identity

Mỗi RS nên có danh tính service riêng, với credential không dùng chung giữa các workload rủi ro khác nhau.

Khi một identity bị lộ:

- Có thể revoke/disable chính identity đó.
- Không cần xoay secret chung của hàng chục services nếu kiến trúc đã tách tốt.
- Audit có thể gắn request với nguồn đáng tin.
- AS có thể gắn introspection permission với workload identity cụ thể.

### 20.3. Short-lived credentials và rotation

Short-lived service credentials giới hạn thời gian lạm dụng nếu attacker chỉ lấy một credential rồi mất quyền truy cập quá trình rotate.

Nhưng nếu attacker **vẫn kiểm soát RS** và có quyền nhận credential mới, rotation một mình không giải quyết xâm nhập. Cần **isolate workload, revoke identity và loại bỏ persistence**.

## 21. Phát hiện RS compromise từ tín hiệu nào?

### 21.1. Những tín hiệu có thể thu thập

| Tín hiệu | Có thể gợi ý gì? | Giới hạn |
|---|---|---|
| Tăng introspection QPS theo RS identity | Dò token/truy vấn bất thường hoặc lỗi Client | Cần baseline và thông tin tải hợp lệ |
| AS thấy RS introspect token ngoài audience | Dò credential ngoài phạm vi | AS phải phân biệt chính sách và lỗi tích hợp |
| RS gọi endpoint downstream không nằm trong allowlist | Lateral movement | Cần kiểm tra service-to-service flow hợp lệ |
| Egress tới đích mới/lượng dữ liệu lớn | Exfiltration | Có thể là thay đổi nghiệp vụ |
| DB query bất thường | Data harvesting hoặc bypass API | Cần audit của DB độc lập |
| Nhiều 401/403 về audience/scope | Dùng token sai ngữ cảnh, dò quyền | Có thể là bug Client |
| Token xuất hiện trong URL/log | Lỗ hổng logging và leak | Cần redaction detector |
| Container/host process bất thường | Code execution, persistence | Cần runtime security |
| Secret manager requests bất thường | Credential harvesting | Cần phân loại rotation hợp lệ |
| Deployment artifact/config thay đổi | Tampering | Cần attestations/change audit |
| Audit gap hoặc agent bị tắt | Che giấu hoạt động | Phải có central monitoring |
| DPoP jti replay anomalies | Proof reuse hoặc Client retry lỗi | Không chứng minh RS compromise một mình |

**Một chỉ số đơn lẻ không đủ kết luận compromise.** Tương quan **identity, thời gian, route, deployment, network egress và authorization failures** có giá trị hơn.

### 21.2. Phân tách nguồn phát hiện

Một RS compromised có thể tắt log của chính nó, nhưng có thể khó thay đổi:

- AS introspection audit.
- Gateway ingress/access counts.
- DB audit.
- Cloud identity/security logs.
- Network flow logs.
- External synthetic probes.
- Independent incident response evidence store.

**Các tín hiệu độc lập** giúp giảm rủi ro attacker che tất cả dấu vết.

### 21.3. Thu thập telemetry an toàn

Tránh đưa raw access token/secret vào alerts và incident tickets. Dùng request ID, service identity, safe token digest, scope/audience identifiers và thời gian, với policy privacy phù hợp.

## 22. Quy trình ứng cứu RS compromise

Một kế hoạch thực tế nên có **thứ tự hành động và người chịu trách nhiệm**, vì containment trễ có thể làm attacker tiếp tục thu token mới.

### 22.1. Giai đoạn 1 — xác nhận và phân loại

Thu thập các thông tin tối thiểu:

- RS/service/instance nào bị nghi chiếm?
- Phát hiện lúc nào? **Earliest plausible compromise time** là khi nào?
- Attacker có quyền đọc RAM/log, thực thi code hay sửa deployment?
- RS đã xử lý loại token nào, dữ liệu nào và audience nào?
- Credential introspection/downstream nào có thể đã bị truy cập?
- Có dấu hiệu truy cập AS, DB hoặc API khác không?
- Độ tin cậy của evidence ra sao?

Không chờ có đủ mọi câu trả lời mới làm containment khi rủi ro tiếp diễn cao.

### 22.2. Giai đoạn 2 — containment

Ví dụ các hành động có thể được ủy quyền theo incident plan:

1. **Ngừng/điều hướng traffic** khỏi instance bị nghi ngờ.
2. **Cô lập workload** khỏi mạng và dữ liệu cần bảo vệ.
3. Revoke/disable **RS introspection identity** và các downstream credentials bị nghi lộ.
4. Hạn chế egress và quyền cloud/IAM/Kubernetes của workload.
5. Chặn tiếp tục thu thập raw access token trong RAM/log mới bằng cách loại khỏi traffic.
6. Tạm tăng theo dõi ở AS, Gateway, DB và downstream services.

Để bảo toàn chứng cứ, tùy mức độ nghiêm trọng có thể **snapshot có kiểm soát trước khi xóa pod** nếu không kéo dài quyền attacker; đây là quyết định của incident response team, không phải quy tắc tuyệt đối.

### 22.3. Giai đoạn 3 — giới hạn credential đã lộ

- Xác định access tokens có khả năng đi qua RS trong cửa sổ compromise.
- Revoke token/grant theo mức độ có căn cứ và quyền AS.
- Rotate introspection credentials, service credentials và keys có thể đã lộ.
- Đánh giá DPoP/mTLS-bound tokens: token riêng lẻ khác mức rủi ro với token + private key.
- Gửi cache invalidation theo cơ chế được hỗ trợ; rút ngắn cache TTL khi chính sách cho phép.
- Thông báo các RS/downstream có audience liên quan; tăng kiểm tra độc lập.

### 22.4. Giai đoạn 4 — điều tra dữ liệu và lateral movement

- Rà soát queries DB, read volumes, export events.
- Xác định tenant và tập dữ liệu có nguy cơ truy cập.
- Đối chiếu AS introspection audit, Gateway logs và downstream API calls.
- Kiểm tra thay đổi policy, deployment, IAM và credentials.
- Xác định attacker có chạm tới Client secrets/refresh tokens hay không.
- Đánh giá nghĩa vụ thông báo bảo mật/quyền riêng tư theo chính sách tổ chức và pháp luật áp dụng.

Không kết luận “không có dấu hiệu trong RS log = không có sự cố” nếu attacker có thể xóa local logs.

### 22.5. Giai đoạn 5 — phục hồi từ nguồn tin cậy

- Thay thế bằng image/artifact đã xác minh, không chỉ restart process bị chiếm.
- Vá nguyên nhân ban đầu, giảm quyền và chặn đường tấn công lại.
- Cấp **identity/secret mới** với phạm vi tối thiểu.
- Kiểm tra AS/RS connectivity, TLS, introspection authorization và cache keys.
- Kiểm thử token invalidation, audience, scope và ownership.
- Xác nhận endpoint downstream vẫn độc lập xác minh quyền.
- Theo dõi sau khôi phục để phát hiện persistence và re-compromise.

### 22.6. Giai đoạn 6 — lessons learned

Ghi nhận:

~~~text
Incident scope:
  Which RS instances?
  Which credentials and token types?
  Which tenants and data classes?
  How long was exposure possible?

Control gaps:
  Logging? Shared credential? Excessive DB rights?
  No AS introspection caller scoping?
  Weak audience checks at downstream?
  Long cache TTL? Missing independent audit?

Actions:
  Owner, severity, deadline, verification test.
~~~

Không phải mọi điều tra đều cần công bố raw token hoặc danh sách người dùng trong tài liệu rộng quyền truy cập. Dùng dữ liệu tối thiểu.

## 23. Khôi phục an toàn không chỉ là rotate secret

Một lỗi thường gặp:

~~~text
Phát hiện RS compromised
  -> đổi Client secret
  -> restart pod cũ
  -> coi incident kết thúc
~~~

Nếu attacker vẫn có RCE hoặc persistence trong image, họ có thể lấy **secret mới**.

### 23.1. Bốn mục tiêu phục hồi độc lập

| Mục tiêu | Câu hỏi cần trả lời |
|---|---|
| **Eradication** | Điểm vào và persistence đã bị loại bỏ chưa? |
| **Credential recovery** | Secret, tokens và keys bị lộ đã được vô hiệu hóa/rotate đúng chưa? |
| **Data integrity** | Dữ liệu có bị sửa? Có khôi phục/tái đối soát được không? |
| **Authorization correctness** | RS và các API liên quan có còn kiểm tra active/aud/scope/ownership đúng không? |

### 23.2. AS introspection credentials sau rotation

Khi thay credential của RS, AS nên:

- Vô hiệu hóa credential cũ.
- Chỉ cấp quyền cho workload identity mới.
- Giữ audience/resource scoping.
- Giám sát introspection từ credential cũ và nguồn bất thường.
- Không tự cấp quyền issuance/revocation cho identity chỉ cần introspection.

Nếu nhiều RS dùng chung credential, việc rotate có thể gây outage diện rộng. Đó là lý do cần **không dùng chung secrets từ đầu**.

### 23.3. Token revocation propagation

Ngay cả khi AS đã revoke token, RS còn cache active=true có thể tạm thời chấp nhận nó theo TTL. Trong sự cố thật, cần xác định:

- Cache nào đang được sử dụng?
- Có hỗ trợ invalidation không?
- TTL tối đa có nằm trong revocation budget không?
- Có thể thay thế/cô lập toàn bộ compromised instances không?
- Downstream APIs đang dùng cache metadata riêng hay không?

**Không đánh đồng việc AS đã ghi revoked với mọi Resource Server đã ngừng cấp quyền ở cùng một thời điểm.**

## 24. Ma trận rủi ro và mức ưu tiên

Một nhóm có thể lượng hóa **likelihood** và **impact** để ưu tiên biện pháp.

| Kịch bản | Điều kiện cần | Impact giả định | Biện pháp quan trọng |
|---|---|---|---|
| Raw Bearer token lộ trong log | Log có token, attacker đọc được log | Cao nếu quyền nhạy cảm | Redaction, TTL, revocation, sender constraint |
| Introspection credential RS bị lộ | Secret/key có thể lấy từ process/store | Trung bình–cao | Credential riêng, AS caller authorization, rotate |
| RS truy vấn DB ngoài HTTP authorization | RS có DB privileges rộng | Rất cao | Least privilege, independent DB controls |
| Reuse token ở API khác | Audience sai hoặc RS kia bỏ kiểm tra | Cao | Audience per resource, RS validation |
| Compromised RS sửa authorization cache | Cache có quyền ghi từ RS | Cao | Cache isolation, independent controls, alert |
| DPoP token bị lộ riêng | Key không bị lộ, RS khác enforce đúng | Thấp hơn so với Bearer replay | cnf.jkt, proof, replay cache |
| mTLS workload credential bị dùng | Attacker có quyền ký/identity | Trung bình–cao | Identity isolation, short-lived creds, revoke |
| Multi-tenant DB access | RS role đọc được toàn dữ liệu | Rất cao | Tenant isolation, DB policy, partition |
| AS introspection bị gây quá tải | Compromised RS có egress tới AS | Trung bình–cao | Quota, rate limit, WAF/AS isolation |
| Local audit bị xóa | Logs nằm trong boundary bị chiếm | Trung bình–cao | Independent central audit |
| Shared CI/CD token bị lộ | Pod có credential triển khai | Rất cao | Tách runtime/deployment identities |
| Restore snapshot chứa secret cũ | Restore không rotate/reconcile | Cao | Recovery procedures, revocation state |

**Các mức impact chỉ là ví dụ**, không phải kết luận cho hệ thống thực tế. Cần đánh giá theo phân loại dữ liệu, khách hàng, quyền tài chính, blast radius và detection time cụ thể.

### 24.1. Không đánh giá rủi ro chỉ theo CVSS

CVSS có thể hữu ích để đánh giá lỗ hổng kỹ thuật, nhưng threat model cần thêm:

- Business context và dữ liệu bị ảnh hưởng.
- Tính khả thi của privilege escalation.
- Thời gian token còn hiệu lực.
- Quyền của RS workload identity.
- Độ tươi introspection/revocation.
- Khả năng truy cập downstream và dữ liệu đa tenant.
- Tính độc lập của detection/response.

## 25. Pseudocode: AS giới hạn introspection caller

Pseudocode này là **mô hình phòng vệ ở AS**, không phụ thuộc vào việc RS có còn đáng tin hay không.

~~~python
def introspect_for_resource_server(
    raw_token, authenticated_rs, now_epoch_seconds
):
    # RS authentication phải dùng nguồn đã đăng ký, TLS đáng tin.
    if not authenticated_rs or not authenticated_rs.can_introspect:
        return reject_http(401, "unauthorized_introspection_caller")

    if not bounded_token_input(raw_token):
        return {"active": False}

    try:
        record = token_store.lookup(protected_lookup_digest(raw_token))
    except StoreUnavailable:
        # Không biến backend outage thành token inactive.
        return reject_http(503, "introspection_unavailable")

    if record is None:
        return {"active": False}

    # Không cung cấp metadata ngoài quyền caller.
    if record.issuer != authenticated_rs.allowed_issuer:
        return {"active": False}

    if not resource_intersects_allowed_audience(
        record.audiences,
        authenticated_rs.allowed_resources,
    ):
        return {"active": False}

    if not tenant_policy_allows_introspection(authenticated_rs, record):
        return {"active": False}

    if record.token_class != "access_token":
        return {"active": False}

    if record.status != "active" or now_epoch_seconds >= record.expires_at:
        return {"active": False}

    if not grant_and_client_policy_still_allows(record):
        return {"active": False}

    # Data minimization: AS chỉ trả metadata caller thực sự cần.
    result = {
        "active": True,
        "client_id": record.client_id,
        "scope": allowed_scopes_for_rs(authenticated_rs, record),
        "aud": resource_audience_for_rs(authenticated_rs, record),
        "exp": record.expires_at,
    }

    if token_is_sender_constrained(record):
        result["cnf"] = confirmation_metadata_required_by_rs(record)

    return result
~~~

### 25.1. Vì sao ở AS?

Nếu RS đã bị chiếm, một check như:

~~~python
if current_request_is_authorized():
    call_introspection()
~~~

chạy **trong RS** có thể bị bỏ qua. **AS phải tự kiểm soát** quyền của caller introspection, không chỉ dựa trên lời RS rằng nó đã kiểm tra permission.

### 25.2. Scope của metadata không phải quyền phát hành

Hàm **allowed_scopes_for_rs** ở ví dụ nhằm **giới hạn metadata hiển thị**; nó không được **sửa quyền thực sự của token trong kho** hoặc cho RS tự nâng scope.

### 25.3. Lỗi xác thực RS không phải token expired

Nếu credential RS bị revoke, AS trả lỗi caller phù hợp, không ngụy trang thành “mọi user token đã hết hạn” trong hệ thống monitoring.

## 26. Pseudocode: Resource Server khỏe mạnh kiểm tra token

Mã dưới đây áp dụng khi **RS còn được tin cậy**. Nó không phải bảo đảm chống attacker có RCE và kiểm soát process.

~~~python
def handle_orders_request(request, now_epoch_seconds):
    if not trusted_tls_or_authenticated_gateway_context(request):
        return reject(400, "secure_transport_required")

    token = parse_single_bearer_authorization_header(request)
    if token is None or not valid_bounded_token(token):
        return reject(401, "invalid_token")

    try:
        info = introspection_or_verified_cache(
            token=token,
            issuer="https://auth.example.vn",
            resource_audience="orders-api",
        )
    except IntrospectionUnavailable:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    if "orders:read" not in set(info.get("scope", "").split()):
        return reject(403, "insufficient_scope")

    # Sender-constrained AT cần xác minh proof độc lập mỗi request.
    if not sender_proof_valid_when_required(request, info):
        return reject(401, "invalid_token")

    principal = verified_principal(info)
    order_id = trusted_route_params(request)["order_id"]

    if not resource_policy_allows(principal, "read", order_id):
        return reject(403, "forbidden")

    return orders_repository.read_authorized_order(
        principal=principal,
        order_id=order_id,
    )
~~~

### 26.1. Vì sao không coi đây là chống RS compromise?

Một attacker kiểm soát process có thể thay/không gọi **handle_orders_request**, giả principal hoặc truy cập orders_repository trực tiếp trong quyền DB.

Chính vì vậy phải **giới hạn quyền DB**, tách identity, network, audit và kiểm soát downstream **bên ngoài process bị chiếm**.

### 26.2. Không biến 503 thành quyền truy cập

Nếu introspection AS timeout và RS không có cache đã xác minh còn hạn, phải **fail closed**. Đối với hệ thống cần availability cao, giải pháp là HA AS, positive cache giới hạn theo rủi ro, circuit breaker phù hợp và thiết kế SLO, không bỏ xác minh token.

## 27. Pseudocode: playbook kiểm soát blast radius

Đây là mô hình điều phối incident ở mức khái niệm, **không phải script để chạy tự động**. Các hành động thực cần quyền, ghi log thay đổi và người chịu trách nhiệm.

~~~yaml
incident_playbook:
  trigger: "suspected_orders_rs_compromise"

  assess:
    - determine_affected_workloads_and_time_window
    - classify_access_to_tokens_secrets_and_data
    - correlate_as_gateway_db_and_cloud_audit
    - preserve_evidence_under_incident_policy

  contain:
    - remove_affected_instances_from_traffic
    - isolate_workload_network_and_identity
    - disable_compromised_introspection_credential
    - restrict_downstream_and_database_access

  credentials:
    - identify_potentially_exposed_access_tokens
    - revoke_tokens_or_grants_by_risk_and_scope
    - rotate_rs_and_downstream_credentials
    - assess_dpop_mtls_private_key_exposure
    - propagate_supported_invalidation_to_rs_caches

  recover:
    - redeploy_trusted_artifact
    - fix_initial_vulnerability
    - enforce_least_privilege
    - validate_as_rs_introspection_contract
    - test_audience_scope_tenant_and_revocation
    - monitor_for_recompromise

  verify:
    - no_bypass_path_to_backend
    - no_shared_high_privilege_runtime_secrets
    - as_rejects_old_rs_identity
    - downstream_denies_orders_token_for_payments
    - sensitive_headers_redacted
~~~

### 27.1. Những gì playbook không giải quyết một mình

- Không khôi phục dữ liệu bị sửa nếu chưa có backup/integrity reconciliation.
- Không chứng minh attacker chưa exfiltrate data.
- Không tự phục hồi credential của Client đã bị lấy cắp.
- Không thay điều tra thời gian compromise và scope.
- Không thể làm một image bị backdoor trở thành an toàn chỉ bằng restart.

## 28. Thiết kế kiểm soát trước sự cố: bảng đối chiếu

| Đe dọa | Prevent / constrain | Detect | Respond / recover |
|---|---|---|---|
| Token trong access logs | Redaction ở Gateway/RS/trace | Secret scanning, logging QA | Rotate/revoke, thu hẹp log access |
| RS có introspection credential toàn hệ thống | AS caller authorization và credential riêng | AS introspection anomaly | Disable credential, cấp mới |
| RS DB role quá rộng | Least privilege / tách tenant | DB audit bất thường | Cô lập role, điều tra dữ liệu |
| Token reuse cross-resource | audience per resource | Downstream audience mismatch | Revoke token, sửa validator |
| Scope/ownership bypass | Independent policy boundary khi cần | Access anomaly, audit | Vá, kiểm thử domain auth |
| DPoP token lộ riêng | Sender proof + cnf.jkt | jti replay/invalid proof | Revoke nếu cần; đánh giá key |
| mTLS credential bị chiếm | Protected key, workload identity | Unusual mTLS caller traffic | Revoke cert/identity, redeploy |
| RS cache bị sửa | Cache isolation, integrity/ACL | Active metadata anomalies | Purge cache, khôi phục image |
| Introspection outage | AS HA, bounded verified cache | Error metrics / alerts | Fail closed, khôi phục AS |
| RS compromise trên nhiều nodes | Per-workload identities, network isolation | Runtime/audit anomaly | Cô lập theo blast radius |
| RS logs bị xóa | Independent audit store | Alert on telemetry gaps | Preserve evidence, restore |
| CI/CD identity lộ | Separate deployment/runtime permission | Artifact signature mismatch | Revoke CI credential, clean rebuild |

**Prevent** không nhất thiết ngăn compromise ban đầu; một số biện pháp chỉ **constrain blast radius**. Hãy ghi rõ kỳ vọng trong threat register thay vì gọi mọi control là “chống tấn công tuyệt đối”.

## 29. Kịch bản end-to-end: một orders-api bị chiếm

### 29.1. Kiến trúc giả định

~~~text
OAuth Clients:
  order-web, order-mobile

AS:
  auth.example.vn

RS:
  orders-api
  payments-api

Access tokens:
  Opaque Bearer hoặc DPoP-bound tùy Client/grant.
  Audience cấp theo resource.
  TTL ví dụ 15 phút.

Data:
  Orders DB và Payments DB tách credential và quyền.
~~~

### 29.2. Attacker có quyền đọc RAM của orders-api

Attacker thấy:

- Bearer access tokens của Clients đang gọi orders-api.
- Introspection response metadata.
- Có thể thấy credential RS gọi introspection nếu lưu trong process.
- Thông tin orders mà service đang xử lý.

Attacker **không tự có** AS signing key, payments DB secret hay DPoP private key nằm ở Client nếu ranh giới lưu trữ được duy trì đúng.

### 29.3. Thử mang orders token sang payments-api

payments-api introspect, xác minh audience và scope:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

**Kết quả mong đợi:** payments-api từ chối vì audience không phù hợp. Nếu payments-api chỉ kiểm tra active=true, đây là một lỗi thiết kế cross-resource cần sửa.

### 29.4. Attacker dùng RS introspection credential

AS nhận diện identity **orders-introspection-client** và kiểm tra quyền. Nó không cung cấp metadata cho token ngoài resource/tenant cho phép.

**Kết quả mong đợi:** caller chỉ truy vấn phạm vi đã cấp; requests ngoài quyền bị từ chối hoặc không tiết lộ trạng thái theo policy. Rate limit/audit hoạt động độc lập ở AS.

### 29.5. Attacker đọc Orders DB trực tiếp

Nếu orders-api DB role có quyền đọc tất cả orders của mọi tenant, attacker có thể lấy dữ liệu mà không cần request OAuth mới.

**Kết quả:** audience restriction của token không bảo vệ được DB khi process đã có quyền quá rộng. Cần phân quyền dữ liệu ở boundary đáng tin và giới hạn DB access.

### 29.6. Attacker lấy DPoP-bound token

Attacker chỉ có opaque DPoP access token nhưng không có Client private key. Một RS khỏe mạnh có kiểm tra cnf.jkt và proof sẽ từ chối request do attacker tự ký bằng key khác.

**Tuy nhiên:** trong compromised orders-api, attacker có thể bỏ qua check và xử lý data trong quyền process. DPoP giảm token reuse ở nơi khác, không khôi phục integrity của RS đã chiếm.

### 29.7. Incident response

Team cô lập orders-api instances, vô hiệu hóa RS identity, xem xét token lộ, kiểm tra DB/audit, thay deployment bằng artifact tin cậy, giảm DB rights và test audience/authz ở payments-api.

Mục tiêu hậu sự cố:

~~~text
Compromise orders-api instance:
  Không làm lộ payments DB credential.
  Không cho dùng orders token ở payments-api.
  Không cho orders introspection credential xem mọi token.
  Không cho sửa/xóa audit tập trung.
  Có thể cô lập và thay instance mà không phá AS.
~~~

**Đây là các tiêu chí cần đo/kiểm thử**, không phải bảo đảm có sẵn trong OAuth.

## 30. Ma trận kiểm thử Resource Server compromise

| Tình huống | Kết quả mong đợi |
|---|---|
| orders-api nhận opaque token hợp lệ | RS khỏe mạnh introspect và kiểm tra quyền |
| Token đúng format nhưng AS active=false | Từ chối |
| Token active nhưng sai audience | Từ chối |
| Token đúng aud nhưng thiếu scope | Từ chối thao tác |
| Token có scope nhưng sai tenant/ownership | Từ chối khi authorization còn đáng tin |
| now = exp | Từ chối token quá hạn |
| RS positive cache còn nhưng now >= exp | Từ chối |
| AS revoke token trước exp | Introspection mới phản ánh inactive |
| RS cache giữ active sau revoke | Độ trễ theo policy, có giám sát |
| Introspection timeout, không cache hợp lệ | Fail closed, lỗi hạ tầng |
| RS introspection credential bị revoke | AS từ chối caller, không trả metadata |
| Credential orders RS introspect token payments | AS không tiết lộ metadata trái quyền |
| RS introspection với token không tồn tại | active=false theo policy |
| RS gửi token_type_hint access_token cho refresh token | Hint không biến RT thành AT |
| orders-api token được gửi tới payments-api | payments-api từ chối vì aud |
| Compromised orders-api gọi downstream bằng service identity | Downstream áp service authz độc lập |
| RS tries to access payments DB credential | Runtime identity không có quyền |
| orders DB role đọc bảng payments | DB denies |
| RS DB role xuất toàn database | Quyền/kiểm soát được giới hạn theo policy |
| Compromised RS sửa local claims | AS không nhận metadata do RS tự cấp |
| Compromised RS giả scope trong X-Token-Scope | Downstream bỏ qua header không tin |
| Gateway X-Forwarded-User do Client khai | Bị loại/ghi đè, không thành principal tin cậy |
| Backend bypass Gateway | Network/authentication policy chặn |
| RS read raw bearer token từ log | Kiểm thử phát hiện redaction thất bại |
| Token bị lộ và đem đi dùng trước exp tại đúng API | Rủi ro được nhận diện; sender constraint có thể giảm |
| DPoP-bound token lộ riêng, key Client không lộ | RS độc lập từ chối proof từ key lạ |
| DPoP token đúng nhưng jti proof đã dùng | RS từ chối proof replay |
| mTLS-bound token thiếu Client certificate đúng | RS từ chối |
| Compromised RS bỏ qua DPoP check cục bộ | Threat model ghi residual risk; boundary độc lập bảo vệ nơi khác |
| Attacker sửa introspection cache | Bị giới hạn quyền/giám sát; không coi cache là boundary độc lập khi process bị chiếm |
| RS bị ngừng telemetry | Alert từ independent monitoring |
| RS xóa local audit | Central audit vẫn lưu sự kiện đã nhận |
| RS gọi AS quá nhiều lần | AS quota/rate limit giới hạn |
| RS egress tới host lạ | Network policy deny hoặc cảnh báo |
| RS cố đọc cloud metadata/admin | Bị hạn chế theo workload policy |
| AS signing key không có trên RS | Không thể lấy key từ RS runtime do không triển khai ở đó |
| AS introspection credential dùng chung nhiều RS | Test phát hiện thiết kế blast radius lớn |
| Compromised identity bị disable | AS/DB/downstream từ chối identity cũ |
| Pod bị restart mà root cause chưa vá | Security test xác định vẫn còn rủi ro |
| Image mới, secrets cũ bị lộ | Không coi phục hồi thành công |
| Restore backup cũ sau revoke | Không làm sống lại token/credentials bị thu hồi |
| Revocation propagation nhiều region | Được đo theo ngân sách rủi ro |
| Multi-tenant DB role có quyền toàn tenant | Threat review phát hiện phạm vi lộ lớn |
| Token leak qua crash dump | Dump permissions/retention và incident handling phù hợp |
| Incident ticket chứa raw token | Bị chặn/redact |
| Audit của AS, Gateway, DB lệch nhau | Có correlation và xử lý investigation |
| Dữ liệu đã bị sửa | Integrity check/reconciliation phát hiện và xử lý |
| Khôi phục workload từ trusted artifact | Tất cả authz/secret/telemetry checks PASS |

### 30.1. Test theo mô hình quyền thực

Một thử nghiệm bảo mật có kiểm soát không cần khai thác trái phép. Có thể **giả lập** compromised RS identity trong staging để kiểm tra:

~~~text
Given:
  identity = orders-api-runtime
  introspection rights = orders-api only
  DB rights = orders data only
  no deployment/admin rights

Try authorized negative checks:
  Access payments-api with orders-only token.
  Query payment metadata through AS introspection.
  Use orders identity to read payments DB.
  Alter central audit entries from workload identity.

Expected:
  All operations outside approved boundary are denied.
~~~

Mọi test phải chạy trên môi trường và identity được ủy quyền, dùng **token giả/test data**, không sao chép production secrets.

### 30.2. Test revocation và cache

~~~mermaid
sequenceDiagram
    autonumber
    participant IR as Incident responder
    participant A as Authorization Server
    participant R as Healthy Resource Server
    participant C as Cache

    R->>A: Introspection trước incident
    A-->>R: active=true, exp=T
    R->>C: Cache metadata có hạn
    IR->>A: Revoke token hoặc grant liên quan
    A-->>IR: Cập nhật trạng thái
    Note over R,C: Cache có thể chưa hết TTL
    R->>C: Kiểm tra entry và exp
    R->>A: Introspection mới sau cache expiry/invalidation
    A-->>R: active=false
    R-->>IR: Không chấp nhận token
~~~

Test này chỉ chứng minh **RS khỏe mạnh** tôn trọng revocation/cache policy; nó không chứng minh một **RS đang bị attacker điều khiển** sẽ tuân thủ code. Cần kiểm thử **containment/traffic removal** riêng.

## 31. Checklist threat model cho Resource Server compromise

- [ ] Xác định service/instance, owner và dữ liệu mà RS có thể truy cập.
- [ ] Liệt kê **access tokens, RS credentials, downstream secrets, DB privileges và logs**.
- [ ] Ghi rõ các cấp compromise: log read, file read, process RCE, node, deployment.
- [ ] Vẽ các ranh giới **Client–Gateway–RS–AS–DB–downstream**.
- [ ] Không giả định TLS bảo vệ token khỏi process đã terminate TLS.
- [ ] Không coi token entropy cao là chống replay sau khi raw token bị lộ.
- [ ] AS token issuance và introspection state được đặt ngoài quyền RS.
- [ ] RS chỉ có quyền **introspection cần thiết**, không dùng credential toàn quyền.
- [ ] AS xác thực và **phân quyền introspection caller**, có quota/audit.
- [ ] AS không tiết lộ metadata ngoài nhu cầu của RS.
- [ ] Không dùng **token_type_hint** làm chứng minh loại credential.
- [ ] Resource Server khỏe mạnh kiểm tra active, exp, audience, scope và quyền tài nguyên.
- [ ] Downstream RS tự kiểm tra audience/scope, không chỉ tin service ở mạng nội bộ.
- [ ] Token được cấp audience hẹp khi có thể; không forward token sang RS khác tùy tiện.
- [ ] DB/service roles tuân **least privilege**, không dùng chung superuser.
- [ ] Tenant isolation không chỉ phụ thuộc vào biến do compromised process tự khai.
- [ ] Runtime identity không có quyền đọc CI/CD secrets, AS signing keys và backups không cần.
- [ ] Mạng RS dùng default-deny/egress allowlist theo threat model.
- [ ] Gateway xóa/ghi đè headers không tin cậy; backend không thể bị bypass.
- [ ] Có phương án sender-constrained token khi rủi ro Bearer theft đòi hỏi.
- [ ] DPoP/mTLS binding được kiểm tra ở những RS còn đáng tin.
- [ ] DPoP token lộ riêng khác với token + private key cùng lộ.
- [ ] Không mặc định DPoP bảo vệ dữ liệu trong chính RS đã compromise.
- [ ] Positive introspection cache TTL không vượt exp và revocation budget.
- [ ] Không dùng raw token làm log key, cache key dễ lộ hoặc metric label.
- [ ] Central audit/monitoring **độc lập** khỏi quyền xóa/sửa của RS.
- [ ] Có alert về introspection bất thường, DB reads, egress và credential use.
- [ ] Có playbook cô lập RS trước khi attacker tiếp tục thu token mới.
- [ ] Có khả năng revoke/rotate RS introspection credential riêng, không gây outage toàn hệ thống.
- [ ] Có quy trình đánh giá access tokens, grants và Client credentials bị ảnh hưởng.
- [ ] Có quy trình khôi phục trusted artifact và loại bỏ persistence.
- [ ] Có test quyền DB/downstream từ identity của RS đã bị giả lập.
- [ ] Có test AS không trả metadata token ngoài phạm vi caller.
- [ ] Có test token audience đúng/sai, scope đúng/sai và ownership.
- [ ] Có test AS outage, cache expired, revocation propagation và fail closed.
- [ ] Có test backend bypass Gateway và forwarded header injection.
- [ ] Có kế hoạch bảo vệ evidence và điều tra exfiltration/data tampering.
- [ ] Ghi nhận residual risk: RS toàn quyền vẫn có thể lạm dụng dữ liệu/quyền chính nó.

## 32. Câu hỏi tự kiểm tra

1. **Resource Server compromise** khác **Authorization Server compromise** thế nào?
2. Những asset nào ở RS đáng lo ngoài raw access token?
3. Vì sao opaque token có entropy cao vẫn bị replay nếu đã lộ nguyên chuỗi?
4. Trong một RS, access token có thể xuất hiện ở những lớp memory/log/cache nào?
5. Tại sao TLS không ngăn attacker đã kiểm soát RS đọc Authorization header?
6. Introspection credential của RS dùng để làm gì và không nên có quyền nào?
7. AS phải giới hạn quyền introspection caller ra sao khi RS có thể bị chiếm?
8. Vì sao HTTP 401 introspection caller khác active=false của token?
9. Nếu RS đã RCE, việc middleware kiểm tra scope có còn là boundary độc lập không?
10. Những kiểm soát nào vẫn có thể giới hạn quyền của compromised RS?
11. Vì sao DB least privilege quan trọng ngay cả khi API có OAuth authorization đúng?
12. RLS có ích trong trường hợp nào và khi nào tenant context có thể bị giả?
13. Một token aud=orders-api có thể được dùng ở payments-api hợp lệ không nếu payments-api kiểm tra audience đúng?
14. Vì sao chỉ kiểm tra active=true từ introspection là không đủ?
15. Scope đúng có chứng minh user được đọc mọi bản ghi của tenant không?
16. Một token multi-audience làm tăng blast radius thế nào?
17. Service mesh mTLS có thay kiểm tra user permissions ở downstream không?
18. Token exchange được dùng để giải quyết vấn đề downstream nào?
19. DPoP giúp gì khi attacker chỉ lấy access token nhưng không có Client private key?
20. DPoP có bảo vệ được mọi dữ liệu ở chính RS đã bị chiếm không?
21. Nếu attacker có cả token và private key, sender constraint còn giúp được gì?
22. mTLS Client authentication và certificate-bound access token khác nhau thế nào?
23. Vì sao compromised RS có thể bypass cache/authorization checks trong process?
24. HMAC cache key giúp giảm rủi ro gì và không ngăn được điều gì?
25. Khi AS revoke token, RS cache có thể gây độ trễ như thế nào?
26. Tại sao cô lập RS phải diễn ra trước hoặc cùng với revoke tokens?
27. Những nguồn logs nào nên độc lập khỏi RS để điều tra?
28. Một đơn hàng bị đọc trực tiếp qua DB có cần attacker dùng access token không?
29. Vì sao dùng chung introspection credential giữa nhiều RS làm sự cố lớn hơn?
30. Khi backend bị truy cập bypass Gateway, điều gì xảy ra với trusted identity headers?
31. Những dấu hiệu nào gợi ý attacker đang dùng RS để truy cập downstream?
32. Tại sao restart pod với image/secret cũ không đủ để đóng sự cố?
33. Khi nào cần revoke grants hoặc rotate Client credentials, ngoài access tokens?
34. Một incident playbook phải kiểm tra những gì trước khi đưa RS vào production lại?
35. “Fail closed” khi introspection lỗi khác với “401 invalid_token” như thế nào?
36. Test negative authorization nào xác định audience boundary hoạt động giữa orders-api và payments-api?
37. Tại sao kiểm thử token validation trên RS khỏe mạnh chưa chứng minh containment khi RS bị chiếm?
38. Làm thế nào định nghĩa blast radius có thể đo lường và chấp nhận được?
39. Vì sao cần giới hạn quyền CI/CD và backup khỏi runtime identity?
40. Những rủi ro còn lại nào phải được ghi nhận ngay cả sau khi triển khai DPoP/mTLS/audience scoping?

**Ghi nhớ:** Khi **Resource Server bị chiếm quyền**, attacker có thể đọc các Bearer tokens đi qua, lộ credential introspection, bỏ qua authorization chạy trong chính process, hoặc sử dụng quyền database/downstream mà workload đang nắm giữ. **Opaque token và introspection không tự làm một RS compromised trở thành đáng tin.** Chiến lược phòng vệ là **giới hạn quyền và dữ liệu tại các trust boundaries độc lập**: AS tự xác thực/phân quyền introspection caller; downstream tự kiểm tra audience/scope; database và cloud IAM dùng least privilege; token có TTL/thu hồi và sender constraint phù hợp; logs được bảo vệ riêng. Khi phát hiện, phải **cô lập workload, hạn chế credential và token bị lộ, điều tra dữ liệu, khôi phục từ nguồn tin cậy và xác minh từng boundary**. Giảm thiểu **blast radius** thực tế quan trọng hơn việc chỉ đảm bảo validator trong RS hoạt động đúng khi chưa bị chiếm.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò Client, AS, RS và token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): nguy cơ tiết lộ và replay Bearer token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác thực/phân quyền introspection caller và metadata active.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token, grant liên quan và độ trễ propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): tách access token theo audience/resource.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): cấp token có ngữ cảnh cho downstream API.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS và sender-constrained access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): public-key binding và proof-of-possession.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo vệ OAuth và refresh token.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): tổ chức phản ứng sự cố.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): rủi ro API authorization, dữ liệu và service access.
- [OWASP Threat Modeling](https://owasp.org/www-community/Threat_Modeling): tư duy asset, trust boundary và STRIDE.
