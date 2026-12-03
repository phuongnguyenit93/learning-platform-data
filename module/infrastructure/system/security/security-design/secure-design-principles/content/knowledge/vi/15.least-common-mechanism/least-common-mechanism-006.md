# Shared session state

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **trạng thái phiên dùng chung (shared session state)** là ví dụ điển hình để vận dụng nguyên tắc **least common mechanism**.
2. Phân biệt session ID, cookie, access token, trạng thái đăng nhập và trạng thái phân quyền; nhận diện nơi lưu, nơi sử dụng và nguồn tin cậy của từng thành phần.
3. Xác định rủi ro khi nhiều ứng dụng, tenant hoặc môi trường dùng chung Redis/session database, cookie, khóa ký và cơ chế quản lý phiên.
4. Thiết kế cách cô lập theo **ứng dụng, tenant, danh tính workload, môi trường, quyền thao tác và vòng đời phiên** mà không phá vỡ nhu cầu đăng nhập một lần.
5. Xử lý session fixation, replay, CSRF, session confusion, cache poisoning, trạng thái quyền cũ, thu hồi phiên, timeout và race condition theo hướng an toàn.
6. Xây ma trận kiểm thử kiến trúc và ghi nhận đánh đổi giữa tái sử dụng hạ tầng, tính nhất quán, khả năng sẵn sàng và phạm vi thiệt hại.

## 1. Least common mechanism liên quan gì đến session?

**Least common mechanism** là nguyên tắc thiết kế khuyến nghị **giảm tối đa những cơ chế dùng chung không cần thiết giữa các chủ thể hoặc miền bảo mật**. Cơ chế càng được nhiều bên sử dụng, khả năng một bên tác động đến bên khác, tạo kênh thông tin không mong muốn, tranh chấp tài nguyên hoặc gây lỗi lan truyền càng lớn.

Ví dụ, một nền tảng có ba ứng dụng:

- `shop.example.test`: người mua đặt hàng.
- `support.example.test`: nhân viên hỗ trợ xem ticket.
- `admin.example.test`: quản trị viên chỉnh vai trò và cấu hình.

Để đơn giản hóa, cả ba sử dụng:

- Cùng cookie tên `session` có phạm vi toàn miền `example.test`.
- Cùng Redis với key `sess:<session_id>`.
- Cùng thư viện giải mã dữ liệu phiên và cùng secret ký.
- Cùng service account có quyền đọc, ghi và xóa mọi key phiên.

Nếu ứng dụng hỗ trợ bị chiếm quyền, kẻ tấn công có thể đọc hoặc sửa trạng thái phiên của người mua hay quản trị viên; một lỗi phân quyền ở ứng dụng ít nhạy cảm có thể ảnh hưởng tới toàn hệ thống. Đây là **common mechanism** có phạm vi quá rộng.

Nguyên tắc không yêu cầu mỗi ứng dụng phải vận hành một Redis vật lý riêng. Điều phải giảm là **mức chia sẻ quyền, trạng thái và thất bại giữa các miền**. Có thể vẫn dùng chung cụm hạ tầng nếu các lớp cô lập, policy và kiểm thử chứng minh được ranh giới cần thiết.

> **Bất biến cốt lõi:** ứng dụng A không thể tạo, đọc, sửa, tái sử dụng hoặc thu hồi tùy ý phiên của ứng dụng B; tenant A không thể biến trạng thái phiên của mình thành quyền đối với tenant B.

## 2. Trạng thái phiên là gì và không phải là gì?

**Session** biểu diễn quan hệ đăng nhập hoặc ngữ cảnh tương tác có thời hạn giữa một chủ thể với dịch vụ. **Shared session state** xuất hiện khi nhiều tiến trình, instance, dịch vụ, miền ứng dụng hoặc tenant cùng lưu hoặc sử dụng một phần trạng thái đó.

Các khái niệm cần phân biệt:

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| **Session ID** | Giá trị không thể đoán dùng để tra cứu phiên phía server | Ai sở hữu nó? Có bị lộ, cố định, tái sử dụng hoặc log ra ngoài không? |
| **Session cookie** | Phương tiện trình duyệt gửi session ID hoặc credential | Cookie có thuộc đúng host, có `Secure`, `HttpOnly`, `SameSite` phù hợp không? |
| **Server-side session record** | Bản ghi về user, app, tenant, TTL, phương thức xác thực, trạng thái | Ứng dụng nào được đọc/sửa bản ghi? Thu hồi và đổi quyền có hiệu lực ra sao? |
| **Access token** | Credential có phạm vi, thời hạn và audience để gọi API | API có xác minh chữ ký/issuer/audience/scope và đối tượng không? |
| **Refresh token** | Credential dùng xin token mới theo giao thức | Có được bảo vệ, luân chuyển và phát hiện dùng lại theo thiết kế không? |
| **SSO session** | Trạng thái đăng nhập tại identity provider (IdP) | Việc đăng nhập vào IdP có tự cấp mọi quyền ở mọi ứng dụng không? |
| **Authorization state** | Vai trò, quan hệ, thuộc tính và quyết định quyền hiện tại | Có bị sao chép vào session rồi tồn tại quá lâu khi quyền thay đổi không? |
| **CSRF token / nonce / state** | Giá trị chống giả mạo request hoặc liên kết luồng đăng nhập | Có bị dùng chung sai ứng dụng, sai phiên hoặc sai giao dịch không? |

**Đã đăng nhập không đồng nghĩa được phép làm mọi việc.** Một session hợp lệ chứng minh một phần ngữ cảnh danh tính; quyền đọc hóa đơn, sửa cấu hình hoặc duyệt thanh toán vẫn phải được kiểm tra trên **hành động và tài nguyên cụ thể**.

### Hai loại “dùng chung” khác nhau

**Dùng chung hạ tầng:** nhiều dịch vụ chạy trên một Redis cluster nhưng có danh tính, keyspace, giới hạn tài nguyên và quyền riêng. Đây có thể là đánh đổi hợp lý nếu được kiểm chứng.

**Dùng chung thẩm quyền:** dịch vụ nào cũng có thể đọc và sửa phiên của dịch vụ khác hoặc token của ứng dụng A được chấp nhận như phiên quản trị của B. Đây là kiểu chia sẻ tạo rủi ro trực tiếp nhất.

Không nên lấy việc “đã chia Redis database index” làm bằng chứng cô lập bảo mật: trong Redis, database index logic không phải tự thân một ranh giới phân quyền độc lập. Phải xem ACL, cách triển khai, client credentials, mạng và hành vi của ứng dụng.

## 3. Threat model cho một kho session dùng chung

Giả định SaaS hỗ trợ nhiều tenant với Public API, Support API và Admin API. Cả ba kết nối tới session store.

```mermaid
flowchart LR
    B["Trình duyệt / client không tin cậy"] -->|"Cookie/token theo ứng dụng"| G["Public gateway"]
    G --> P["Customer API"]
    G --> S["Support API"]
    G --> A["Admin API"]
    P -->|"Identity riêng + keyspace customer"| R[("Shared Redis infrastructure")]
    S -->|"Identity riêng + keyspace support"| R
    A -->|"Identity riêng + keyspace admin"| R
    I["Identity Provider / SSO"] -->|"Xác thực riêng từng client/audience"| P
    I --> S
    I --> A
    P --> D[("Business data")]
    S --> D
    A --> D
```

Các ranh giới cần xem:

1. **Browser → ứng dụng:** người dùng có thể sửa cookie, header, tenant ID, URL và payload. Chỉ chấp nhận session/token được phát hành và xác minh theo đúng ứng dụng.
2. **Ứng dụng → Redis:** workload identity phải giới hạn keyspace và operation; không dùng chung Redis admin credential.
3. **Redis → ứng dụng khác:** cùng hạ tầng không được biến thành khả năng đọc/sửa phiên giữa các ứng dụng.
4. **Ứng dụng → IdP:** một chứng thực SSO cần được xác minh theo client, issuer, audience, nonce/state và điều kiện ứng dụng; không dùng ID token của ứng dụng khác như credential tùy ý.
5. **Ứng dụng → dữ liệu nghiệp vụ:** session chứa `tenant_id` không tự thay chính sách trên từng object. API và tầng dữ liệu vẫn phải kiểm tra quyền.

### Tác nhân và tình huống cần giả định

| Tác nhân / sự cố | Khả năng ban đầu | Thiệt hại nếu chia sẻ quá rộng |
|---|---|---|
| Người dùng tenant A | Có một session hợp lệ của tenant A | Đổi tenant trong session để xem dữ liệu B |
| Người dùng ít quyền | Có cookie của ứng dụng khách hàng | Được nhận diện nhầm là support/admin |
| Một dịch vụ bị chiếm quyền | Có Redis credential của chính dịch vụ đó | Đọc/sửa phiên của mọi ứng dụng nếu ACL quá rộng |
| Người vận hành | Có quyền chẩn đoán session store | Xem raw session ID, token hoặc sửa quyền phiên ngoài quy trình |
| Lỗi cache/serializer | Ghi sai cấu trúc hoặc key | Session confusion, quyền cũ bị tái sử dụng |
| Lỗi hạ tầng Redis | Timeout, mất dữ liệu, lag, failover | Đăng xuất hàng loạt hoặc, nghiêm trọng hơn, fallback thành `allow` |
| Một tenant gây tải cao | Tạo rất nhiều session hoặc request | Cạn bộ nhớ/connection và ảnh hưởng tenant khác |

**Không thể kết luận hệ thống an toàn chỉ vì session ID có độ ngẫu nhiên cao**. Độ ngẫu nhiên giúp giảm đoán token; nó không chặn một dịch vụ có quyền đọc toàn bộ store hoặc một API có lỗi xác thực quyền theo đối tượng.

## 4. Những lỗi đặc trưng của shared session state

| Mẫu thiết kế | Lỗi có thể xảy ra | Hướng khắc phục |
|---|---|---|
| Cookie có `Domain=.example.test` cho mọi ứng dụng | Credential bị gửi tới nhiều subdomain; một subdomain yếu làm tăng rủi ro phiên chung | Ưu tiên cookie host-only theo ứng dụng; dùng SSO có giao thức đúng thay chia cookie |
| Redis key `session:<id>` chung mọi app | Xung đột namespace; quyền đọc/sửa bị chia quá rộng | Prefix theo môi trường/app, ACL/identity riêng và metadata phiên ràng buộc audience |
| Một shared signing secret cho tất cả app | Lộ khóa từ app yếu ảnh hưởng token nhiều app | Tách khóa/mục đích hoặc key management có audience và chính sách rõ |
| Trust `is_admin=true` trong session bất kỳ | Một service ghi cờ rồi service khác tin như quyền có thẩm quyền | Xác minh role/policy theo ứng dụng, đối tượng và phiên bản quyền |
| Không rotate session sau đăng nhập | Session fixation: attacker biết ID trước khi nạn nhân đăng nhập | Phát session ID mới sau thay đổi mức xác thực, vô hiệu ID cũ |
| Cache `ALLOW` theo `user_id` | Quyền đối với app/tài nguyên A được áp sang B | Khóa cache đủ subject, action, resource, tenant, policy version |
| Không có hạn tồn tại tuyệt đối | Session/credential bị lộ vẫn hữu dụng quá lâu | Idle + absolute timeout, thu hồi và phiên có scope thích hợp |
| Session store lỗi thì tạo phiên “guest admin” | Lỗi phụ thuộc biến thành tăng quyền | Fail secure; lỗi xác thực không tự `PERMIT` |
| Ghi cookie/raw token vào log | Credential bị sao chép sang hệ thống ít kiểm soát | Redaction, không log token và áp dụng quy trình xử lý lộ lọt |
| Một tenant có thể tạo vô hạn session | DoS vùng lưu trữ/cổng xác thực dùng chung | Quota, giới hạn tốc độ, TTL, tài nguyên và giám sát theo tenant |

Hãy phân biệt **lộ session ID** với **lộ bản ghi server-side**. Nếu session ID là bearer credential, ai lấy được ID còn hiệu lực có thể giả mạo phiên trong phạm vi của nó. Nếu chỉ thấy metadata phiên mà không có ID gốc, rủi ro có thể khác; tuy nhiên dữ liệu trong metadata vẫn cần bảo vệ.

## 5. Nguyên tắc thiết kế: chia sẻ tối thiểu những gì thật sự cần

### 5.1. Trước tiên xác định lý do dùng chung

Những yêu cầu hợp lệ thường là:

- Nhiều instance của **cùng một ứng dụng** cần nhận ra một phiên khi load balancer chuyển request.
- Người dùng muốn **SSO** qua nhiều ứng dụng, nhưng mỗi ứng dụng vẫn có chính sách truy cập riêng.
- Hệ thống cần **thu hồi toàn cục** khi tài khoản bị vô hiệu, thiết bị bị mất hoặc sự cố bảo mật.
- Một dịch vụ xử lý chuyên biệt cần kiểm tra danh tính của một tác vụ được ủy quyền.

Không nên từ nhu cầu trên suy ra mọi ứng dụng cần **cùng cookie**, **cùng session record** hoặc **quyền đọc/ghi toàn bộ store**.

### 5.2. Mẫu tách thẩm quyền theo từng ứng dụng

Với SSO, ứng dụng có thể xác thực qua một IdP chung nhưng sau đó phát **session riêng của mình**. Ứng dụng Customer không cần đọc bản ghi phiên Admin. Tại mỗi ứng dụng, policy quyết định quyền trên tài nguyên thuộc ứng dụng đó.

```mermaid
sequenceDiagram
    participant B as Browser
    participant I as Identity Provider
    participant C as Customer App
    participant A as Admin App
    B->>C: Truy cập Customer
    C->>I: Luồng đăng nhập theo giao thức
    I-->>C: Kết quả xác thực cho client Customer
    C-->>B: Cookie host-only của Customer
    B->>A: Truy cập Admin
    A->>I: Luồng xác thực riêng, policy/step-up nếu cần
    I-->>A: Kết quả xác thực cho client Admin
    A-->>B: Cookie host-only của Admin
    Note over C,A: Không chia sẻ raw session ID hoặc quyền quản trị
```

Trong OpenID Connect hoặc OAuth 2.0, phải dùng flow và thư viện phù hợp (ví dụ Authorization Code với PKCE cho client tương ứng), kiểm tra `state`, `nonce` khi áp dụng, issuer, audience, thời hạn và client binding. **ID token không phải một session token chung** để mọi backend chấp nhận tùy ý.

### 5.3. Khi bắt buộc dùng chung session service

Một central session service có thể cung cấp `ValidateSession`, `RevokeSession` và `ListOwnSessions` theo danh tính ứng dụng, thay vì cho mọi dịch vụ đọc/ghi thẳng Redis. Khi đó:

- Service gọi được xác thực riêng, có scope API và rate limit.
- Kết quả xác minh gắn **application/audience, tenant, user, mức xác thực và thời hạn**.
- Quyền sửa hoặc thu hồi được phân tách; ứng dụng A không tự thu hồi phiên quản trị B.
- Không trả raw session ID hoặc secret cho dịch vụ không có nhu cầu.
- Service trung tâm trở thành **thành phần giá trị cao**: cần phân vùng quyền của chính nó, audit, khả năng phục hồi và kiểm thử fault isolation.

Tập trung hóa có thể giúp nhất quán chính sách nhưng **tăng giá trị mục tiêu và phạm vi lỗi** của một dịch vụ chung. Chọn theo threat model, không mặc định tập trung luôn tốt hơn.

## 6. Cô lập trạng thái phiên theo ứng dụng, tenant và workload

### 6.1. Cô lập logic ở session record

Một bản ghi session nên mang thông tin do server xác lập:

```json
{
  "session_record_version": 1,
  "application": "customer-portal",
  "tenant_id": "tenant-a",
  "user_id": "user-42",
  "auth_strength": "password+mfa",
  "issued_at": 1800000000,
  "absolute_expires_at": 1800028800,
  "idle_expires_at": 1800001800,
  "revoked": false
}
```

Đây là **ví dụ metadata**, không phải cookie chứa toàn bộ JSON. Các giá trị `application`, `tenant_id` và `user_id` phải được xác lập từ cơ chế xác thực/ủy quyền đáng tin, không lấy trực tiếp từ payload request rồi xem là đã được xác minh.

Khi nhận mỗi request, ứng dụng xác minh:

1. Session ID có tồn tại và không bị thu hồi không?
2. Bản ghi thuộc **đúng ứng dụng** đang nhận request không?
3. Session có đúng tenant và người dùng trong ngữ cảnh đã xác minh không?
4. Idle timeout và absolute timeout có hết không?
5. Mức xác thực có đủ cho thao tác nhạy cảm không? Có cần step-up?
6. Người dùng **hiện tại** còn quyền trên action/resource hay không?

**Session hợp lệ là điều kiện cần, không phải `allow` cho mọi thao tác.**

### 6.2. Cô lập ở store và giao thức

Ví dụ phân vùng logic:

```text
prod:customer:sess:<hash(session_id)>
prod:support:sess:<hash(session_id)>
prod:admin:sess:<hash(session_id)>
staging:customer:sess:<hash(session_id)>
```

Prefix giúp tổ chức, tránh xung đột và hỗ trợ kiểm tra. Tuy nhiên, **prefix không phải ACL**. Nếu credential hỗ trợ được quyền `GET` và `SET` mọi key, nó vẫn có thể đọc/sửa `prod:admin:sess:*`.

Thiết kế nên bổ sung:

- Danh tính/credential khác nhau cho Customer, Support, Admin và môi trường.
- ACL theo **key pattern và lệnh** cần thiết; không cấp quyền quản trị Redis cho ứng dụng nghiệp vụ.
- Quyền tới hệ thống lưu trữ được giới hạn qua mạng và TLS phù hợp.
- Giới hạn kích thước bản ghi, số phiên và độ dài TTL.
- Cơ chế kiểm tra metadata phía server kể cả khi ACL đã giới hạn keyspace.
- Tách tài nguyên hoặc instance nếu chính sách dữ liệu, mức rủi ro hay khả năng phục hồi đòi hỏi.

### 6.3. Mẫu quyền lưu trữ

| Principal | Phạm vi logic | Lệnh/khả năng mong muốn | Không được |
|---|---|---|---|
| `customer-api` | `prod:customer:sess:*` | Tạo/đọc/thu hồi phiên khách hàng | Đọc session Admin/Support, sửa ACL |
| `support-api` | `prod:support:sess:*` | Phiên nhân viên hỗ trợ theo quyền | Tự chỉnh cờ admin cho khách hàng |
| `admin-api` | `prod:admin:sess:*` | Quản lý phiên admin theo policy | Sửa mọi key hệ thống, tắt audit |
| `session-revoker` | Phạm vi phiên cần thu hồi theo lệnh có thẩm quyền | Thu hồi/đánh dấu invalidation | Tạo session admin hoặc đọc secret không cần |
| `ops-session-maintenance` | Quyền vận hành JIT, giới hạn tác vụ | Kiểm kê tình trạng, xử lý sự cố được phê duyệt | Dùng credential thường trực toàn quyền |

**Lưu ý:** Redis ACL và các tính năng isolation cụ thể phụ thuộc phiên bản, cách triển khai và các client. Cần xác minh chính sách với lệnh thật và xem quyền quản trị có thể cấp rộng qua cơ chế khác không. Khi nhiều bên cùng chia cluster, cần kiểm soát cả **tài nguyên chung** (memory, CPU, connection, eviction, backup, failover).

## 7. Cookie scope: tránh biến nhiều ứng dụng thành một miền phiên

Browser gửi cookie dựa trên domain/path và các thuộc tính của cookie; cấu hình sai có thể làm session ID đến nhiều ứng dụng hơn dự kiến.

### 7.1. Cookie host-only

Một cookie theo host, không có thuộc tính `Domain`, thường là lựa chọn tốt để giới hạn nơi nhận cookie. Ví dụ với host HTTPS phù hợp:

```http
Set-Cookie: __Host-customer_sid=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Lưu ý:

- Prefix `__Host-` yêu cầu cookie có `Secure`, `Path=/` và **không có `Domain`** trong trình duyệt hỗ trợ; nó giúp ngăn việc đặt scope rộng một cách vô ý.
- `Secure` yêu cầu cookie được gửi qua kết nối bảo mật phù hợp, nhưng không thay thế TLS cấu hình đúng hoặc bảo vệ phía server.
- `HttpOnly` giảm khả năng JavaScript đọc cookie, **không tự ngăn mọi khai thác XSS** hoặc việc browser tự gửi request.
- `SameSite=Lax` hỗ trợ giảm một số CSRF; **không thay thế** CSRF token/kiểm tra Origin đối với hành động thay đổi trạng thái khi threat model yêu cầu.
- `Max-Age` chỉ kiểm soát lưu cookie của browser; **thời hạn phía server phải được kiểm tra độc lập**.

Cookie Customer và Admin nên có tên/scope riêng. Nếu dùng chung `Domain=.example.test`, các subdomain nằm trong phạm vi gửi cookie sẽ làm thay đổi mô hình tin cậy và có thể tăng rủi ro từ subdomain yếu hoặc bị kiểm soát.

### 7.2. Vấn đề “same-site” và “same-origin”

`SameSite` dựa trên khái niệm **site**, khác với **origin** (scheme, host, port). Hai subdomain có thể cùng site nhưng vẫn là hai origin. Vì vậy không nên cho rằng cookie `SameSite` tự ngăn mọi request độc hại phát ra từ một subdomain khác thuộc cùng site.

Khi có endpoint thay đổi trạng thái, cần CSRF protection phù hợp, xác minh Origin khi khả thi, ràng buộc token với session/hành động và không thực hiện hành động nhạy cảm chỉ vì trình duyệt tự gửi cookie.

### 7.3. Đổi đặc quyền thì đổi session ID

Sau đăng nhập, nâng mức xác thực hoặc thay đổi đặc quyền nhạy cảm, nên **phát session ID mới theo chính sách**, làm mất hiệu lực credential phiên cũ. Điều này hạn chế **session fixation**, trong đó kẻ tấn công cố làm nạn nhân sử dụng một session ID mà họ đã biết từ trước.

Đổi ID phải được thực hiện có tính nguyên tử hoặc phối hợp rõ ràng với store; không giữ hai credential cùng hiệu lực vô thời hạn chỉ để giảm lỗi chuyển đổi.

## 8. Session lifecycle: tạo, xác minh, đổi, thu hồi, hết hạn

```mermaid
flowchart LR
    A["Xác thực thành công"] --> B["Phát session ID mới, ngẫu nhiên mạnh"]
    B --> C["Lưu record theo app/tenant + TTL"]
    C --> D["Xác minh theo mỗi request"]
    D --> E{"Còn hiệu lực và đúng phạm vi?"}
    E -- "Không" --> F["Từ chối, không side effect"]
    E -- "Có" --> G["Kiểm tra quyền action/resource"]
    G --> H{"Thay mức xác thực/đặc quyền?"}
    H -- "Có" --> I["Rotate session ID, vô hiệu ID cũ"]
    H -- "Không" --> D
    I --> D
    D -. "Logout/thu hồi/hết hạn" .-> J["Xóa hoặc đánh dấu revoked"]
```

### 8.1. Hai đồng hồ hết hạn

- **Idle timeout:** giới hạn thời gian không hoạt động. Nếu dùng gia hạn trượt, phải kiểm soát cập nhật nhất quán và tránh dùng một request giả để kéo dài phiên trái phép.
- **Absolute timeout:** giới hạn tuổi tối đa phiên, bất kể có activity. Không được để refresh idle vô hạn vượt ngưỡng absolute.

Các giá trị TTL cụ thể tùy rủi ro ứng dụng. Phiên admin có thể cần thời hạn ngắn và step-up thường xuyên hơn phiên đọc thông tin ít nhạy cảm.

### 8.2. Đăng xuất và thu hồi

Khi logout, khóa tài khoản, đổi mật khẩu hoặc xác định session bị lộ, cần có quy tắc session nào bị thu hồi. Xóa cookie trên browser **không đủ** nếu server vẫn chấp nhận session ID cũ; ngược lại, xóa record server làm credential cũ không tra cứu được.

Trong kiến trúc nhiều instance, mọi nơi xử lý request phải quan sát được thu hồi theo mức **độ trễ cho phép** đã định. Nếu có cache session cục bộ, cần TTL ngắn/invalidation hoặc cơ chế phiên bản chính sách thích hợp.

### 8.3. Phiên và quyền có vòng đời khác nhau

Một nhân viên support vẫn đăng nhập nhưng đã bị gỡ quyền `customer:export`. Session của họ có thể còn hợp lệ cho thao tác khác; API phải kiểm tra quyền **hiện tại** khi xuất dữ liệu. Lưu `is_admin=true` trong session rồi không bao giờ làm mới có thể vi phạm yêu cầu thu hồi quyền.

Tùy thiết kế, ứng dụng có thể tra policy mỗi request, cache với version/TTL phù hợp hoặc sử dụng credential ngắn hạn có phạm vi được xác định. Cần công bố **thời gian thu hồi tối đa**, đặc biệt với quyền admin và dữ liệu nhạy cảm.

## 9. Ví dụ Python: session ID riêng theo ứng dụng và tenant

Ví dụ sau dùng Python chuẩn để mô phỏng server-side session store. Nó lưu **SHA-256 của session ID ngẫu nhiên** làm khóa tra cứu, ràng buộc record vào `application` và `tenant_id`, đồng thời kiểm tra cả idle/absolute expiration. Đây là minh họa về các bất biến, **không phải Redis production**.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets


@dataclass
class SessionRecord:
    application: str
    tenant_id: str
    user_id: str
    issued_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    revoked: bool = False


class DemoSessionStore:
    def __init__(self):
        self._records: dict[str, SessionRecord] = {}

    @staticmethod
    def _digest(raw_session_id: str) -> str:
        return hashlib.sha256(raw_session_id.encode("ascii")).hexdigest()

    def issue(
        self, *, application: str, tenant_id: str, user_id: str,
        now: datetime, idle_ttl: timedelta, absolute_ttl: timedelta
    ) -> str:
        # Caller phải xác minh danh tính/ngữ cảnh TRƯỚC khi issue().
        if not all((application, tenant_id, user_id)):
            raise ValueError("Missing authenticated session context")
        if idle_ttl <= timedelta(0) or absolute_ttl <= timedelta(0):
            raise ValueError("TTL must be positive")
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Use an aware UTC datetime")
        raw_id = secrets.token_urlsafe(32)  # ~256 bit entropy
        self._records[self._digest(raw_id)] = SessionRecord(
            application=application,
            tenant_id=tenant_id,
            user_id=user_id,
            issued_at=now,
            idle_expires_at=min(now + idle_ttl, now + absolute_ttl),
            absolute_expires_at=now + absolute_ttl,
        )
        return raw_id

    def validate(
        self, raw_id: str, *, application: str, trusted_tenant_id: str,
        now: datetime
    ) -> SessionRecord | None:
        if not raw_id or not application or not trusted_tenant_id:
            return None
        # Đầu vào không hợp lệ (kể cả ký tự Unicode) phải bị từ chối,
        # không được tạo lỗi chuyển mã ASCII cho request từ client.
        if not isinstance(raw_id, str):
            return None
        if re.fullmatch(r"[A-Za-z0-9_-]{20,128}", raw_id) is None:
            return None
        record = self._records.get(self._digest(raw_id))
        if record is None or record.revoked:
            return None
        if now >= record.idle_expires_at or now >= record.absolute_expires_at:
            return None
        if record.application != application:
            return None
        if record.tenant_id != trusted_tenant_id:
            return None
        return record

    def revoke(self, raw_id: str) -> None:
        # Chỉ được gọi SAU khi xác minh quyền thu hồi phiên.
        if not isinstance(raw_id, str):
            return
        if re.fullmatch(r"[A-Za-z0-9_-]{20,128}", raw_id) is None:
            return
        record = self._records.get(self._digest(raw_id))
        if record is not None:
            record.revoked = True
```

### Vì sao ví dụ kiểm tra các trường đó?

1. `secrets.token_urlsafe(32)` tạo session ID có entropy cao; **không** dùng `random`, timestamp, user ID hoặc sequence dễ đoán.
2. Bản ghi chỉ lưu digest của session ID; nếu kho metadata bị đọc, người khác không thể trực tiếp lấy raw ID để gửi làm credential. Điều này **không** bảo vệ nếu raw ID đã bị lộ qua cookie, log hoặc request.
3. `application` ngăn session Customer được dùng như session Admin ngay cả khi một bên vô tình nhận cùng raw ID.
4. `trusted_tenant_id` phải được server giải ra từ host/route đã xác minh và ngữ cảnh danh tính phù hợp; **không** lấy tùy ý từ query param do client chọn.
5. Idle và absolute expiration được kiểm tra khi dùng, không chỉ phụ thuộc TTL xóa key trong store.
6. `revoke()` ở đây không có phân quyền nội bộ; caller phải kiểm tra **ai được thu hồi phiên nào** trước khi gọi. Production nên có API thu hồi chuyên biệt.
7. Ví dụ không tự gia hạn idle TTL; hệ thống thật phải chọn chính sách activity/refresh và thực thi nguyên tử khi nhiều instance cùng cập nhật.

Để thực hiện **rotation sau đăng nhập/step-up**, tạo session mới bằng ngữ cảnh đã xác minh và vô hiệu session cũ **trong một quy trình phối hợp nhất quán**. Không gửi cả ID cũ và ID mới vào log; cookie mới chỉ được phát hành sau khi record mới tồn tại.

### Unit test: không dùng phiên chéo ứng dụng hoặc tenant

```python
def test_session_is_scoped_and_revocable():
    store = DemoSessionStore()
    now = datetime.now(timezone.utc)
    sid = store.issue(
        application="customer",
        tenant_id="tenant-a",
        user_id="alice",
        now=now,
        idle_ttl=timedelta(minutes=30),
        absolute_ttl=timedelta(hours=8),
    )

    ok = store.validate(
        sid, application="customer", trusted_tenant_id="tenant-a", now=now
    )
    assert ok is not None and ok.user_id == "alice"

    # Không dùng session của Customer để đăng nhập Admin.
    assert store.validate(
        sid, application="admin", trusted_tenant_id="tenant-a", now=now
    ) is None

    # Không đổi tenant chỉ bằng cách truyền ID hoặc sửa parameter.
    assert store.validate(
        sid, application="customer", trusted_tenant_id="tenant-b", now=now
    ) is None

    # Kiểm tra idle timeout: không gia hạn vô hạn theo activity.
    assert store.validate(
        sid, application="customer", trusted_tenant_id="tenant-a",
        now=now + timedelta(minutes=31)
    ) is None

    store.revoke(sid)
    assert store.validate(
        sid, application="customer", trusted_tenant_id="tenant-a", now=now
    ) is None


def test_unknown_or_invalid_session_does_not_allow():
    store = DemoSessionStore()
    now = datetime.now(timezone.utc)
    assert store.validate(
        "not-a-valid-session", application="customer",
        trusted_tenant_id="tenant-a", now=now
    ) is None
    assert store.validate(
        "phiên-không-hợp-lệ", application="customer",
        trusted_tenant_id="tenant-a", now=now
    ) is None
```

**Giới hạn:** code chỉ kiểm thử ràng buộc session. Nó không thực thi authorization trên hóa đơn, hỗ trợ SSO, chống CSRF, TLS, cookie, concurrency, Redis ACL, rate limit hay phân quyền API thu hồi. Trong môi trường thật còn cần:

- Kiểm tra user còn hoạt động và được phép thực hiện action/resource cụ thể.
- Xác minh session ID theo đúng cookie/client, host và nguồn yêu cầu.
- Dùng kho có TTL, cập nhật nguyên tử, giới hạn kích thước và audit thích hợp.
- Quyết định chống session fixation, token theft, CSRF, step-up, recovery và hành vi sau lỗi.
- Không chấp nhận một raw session ID chỉ vì cấu trúc giống dữ liệu demo; phải tra cứu record có thẩm quyền.

## 10. Mô hình kiểm tra quyền không phụ thuộc vào session dùng chung

Một API nên tách:

1. **Session validation:** trả về danh tính, ứng dụng, tenant và mức xác thực đã được xác minh.
2. **Authorization:** đánh giá danh tính đó có quyền `action` trên `resource` hiện tại không.
3. **Execution:** thực thi thao tác trong phạm vi dữ liệu, version và điều kiện đã kiểm tra.

Ví dụ các bất biến:

```text
session.application == accepting_application
session.tenant_id == trusted_request_tenant
session.valid_now == true
policy.permit(session.user_id, action, resource_id, tenant) == true
resource.tenant_id == tenant
=> mới được thực hiện action trong phạm vi đó
```

Không lưu một quyết định kiểu `is_admin=true` không thời hạn rồi cho mọi ứng dụng tin theo. Dù session được phát bởi IdP, **authorization của Admin API** có thể cần quyền và MFA khác Customer API.

Với session mang thông tin quyền đã snapshot, cần có `policy_version`, thời hạn và chiến lược invalidation. Một quyền bị thu hồi ở policy server không nên được phục hồi chỉ vì record phiên cũ vẫn tồn tại.

## 11. Cache session và vấn đề nhất quán phân tán

### 11.1. Caching có thể tạo “cơ chế chung ẩn”

Ứng dụng đôi khi vừa dùng Redis trung tâm, vừa cache session trong memory tại mỗi instance. Khi người dùng logout ở instance A, instance B có thể vẫn chấp nhận bản copy cũ. Nếu Admin API và Customer API cùng dùng một cache mà key chỉ theo `user_id`, sự nhầm lẫn còn lớn hơn.

Một khóa cache cần chứa **đủ ngữ cảnh bảo mật**, ví dụ:

```text
<environment>:<application>:<session-digest>:<policy-version>
```

Các record ủy quyền theo tài nguyên có thể cần thêm `action`, `resource_id`, tenant và thuộc tính ảnh hưởng policy; không ép mọi quyết định vào một cache key đơn giản.

### 11.2. TTL của cache không vượt điều kiện bảo mật

Đặt TTL ngắn giúp hạn chế stale session nhưng **không tự đáp ứng thu hồi tức thời**. Với ứng dụng admin, cần quyết định thời gian thu hồi cho phép. Nếu chính sách yêu cầu gần như ngay lập tức, phải có cơ chế invalidation/central check phù hợp hoặc một phương án chịu lỗi đáp ứng yêu cầu.

### 11.3. Race condition khi logout, refresh và đổi quyền

Xem tình huống:

1. Request R1 đọc session còn hợp lệ.
2. Operator thu hồi quyền hoặc user logout.
3. R1 thực thi một thao tác nhạy cảm dựa trên quyết định cũ.

Không có một giải pháp duy nhất cho mọi nghiệp vụ. Cần xác định **ngữ nghĩa thu hồi**: có cho phép request đã được ủy quyền trước đó hoàn tất không, hay yêu cầu kiểm tra tại thời điểm commit? Với chuyển tiền, sửa quyền hoặc xóa dữ liệu, có thể cần kiểm tra tại bước thực thi, dùng transaction/version và trạng thái có thẩm quyền.

Nếu sử dụng Redis, các thao tác `get/check/set/delete` riêng lẻ có thể không tạo một đơn vị nguyên tử. Có thể cần transaction, Lua script có kiểm soát hoặc mô hình version/compare-and-set phù hợp; **đừng tự kết luận chỉ vì Redis xử lý lệnh đơn lẻ nguyên tử thì toàn bộ workflow là nguyên tử**.

## 12. Session fixation, hijacking và session confusion

### 12.1. Session fixation

**Session fixation** xảy ra khi attacker khiến nạn nhân dùng một session ID do attacker biết trước, rồi ID đó vẫn được chấp nhận sau đăng nhập. Giảm rủi ro bằng cách phát ID mới tại các mốc thay đổi mức tin cậy, tránh chấp nhận session ID tùy ý do client đặt, và vô hiệu ID cũ.

### 12.2. Session hijacking

**Session hijacking** là chiếm quyền sử dụng phiên, thường do cookie/token bị lộ qua XSS, log, TLS/cấu hình sai, extension độc hại hoặc thiết bị bị xâm phạm.

Các biện pháp gồm cookie attributes phù hợp, TLS, thời hạn, phát hiện bất thường, giới hạn scope, step-up cho thao tác nhạy cảm và thu hồi. Ràng buộc cứng IP/user-agent có thể gây lỗi cho người dùng di động và **không phải giải pháp chung**; hãy cân nhắc theo threat model.

### 12.3. Session confusion

Đây là nguy cơ ứng dụng hoặc tenant **hiểu sai ngữ cảnh phiên**, chẳng hạn:

- Customer session được Admin API chấp nhận vì cả hai cùng secret/serializer.
- Một session chứa `tenant=a` được dùng với request `tenant=b`.
- Dịch vụ đọc record theo `user_id` mà quên phân biệt application hoặc session ID.
- Một phiên đã qua MFA ở ứng dụng A bị coi như đã qua step-up cho thao tác B khi yêu cầu khác nhau.

Giải pháp: ràng buộc rõ `issuer/client/audience/application/tenant`, kiểm tra nguồn tin cậy, quyền và thời hạn tại mỗi bước; tách key/credential cần thiết.

### 12.4. CSRF khi dùng cookie

Cookie thường được trình duyệt tự gửi trong các request phù hợp scope. Vì vậy website độc hại có thể cố khiến người dùng đã đăng nhập thực hiện request thay đổi trạng thái. Tùy luồng, cần CSRF token, Origin check, phương thức HTTP đúng nghĩa và SameSite phù hợp.

**CORS không thay thế CSRF protection**; CORS chủ yếu điều khiển việc JavaScript ở origin khác đọc phản hồi, không ngăn mọi loại request gửi đi.

## 13. Tách SSO khỏi chia sẻ session ID

Một yêu cầu thường gặp: “Đăng nhập một lần và sử dụng Customer, Support, Admin mà không nhập lại mật khẩu”. Điều này không yêu cầu ba ứng dụng **đọc cùng một session record**.

Mẫu phù hợp:

- **IdP** quản lý phiên xác thực chung và giao thức xác nhận danh tính.
- **Customer app** có session riêng với quyền nghiệp vụ khách hàng.
- **Support app** có session riêng, hỗ trợ ticket/ủy quyền với actor và subject phân biệt.
- **Admin app** có session riêng, step-up/MFA theo hành động và thời hạn nghiêm ngặt hơn.
- Khi tài khoản bị khóa, các ứng dụng có cơ chế logout/invalidation hoặc thời hạn cho phép theo chính sách.

Nếu có **single logout**, phải định nghĩa rõ phạm vi và thời gian thực thi. Một ứng dụng xóa cookie của chính nó không mặc nhiên xóa phiên IdP hay phiên ở ứng dụng khác. Ngược lại, IdP logout không luôn đồng nghĩa tất cả bản ghi local session đã biến mất ngay; cần tích hợp cơ chế front-channel/back-channel hoặc chính sách session/token lifecycle phù hợp kiến trúc.

### Không tái sử dụng token vượt audience

Token phát cho `customer-api` không nên được chấp nhận ở `admin-api` chỉ vì chữ ký hợp lệ và cùng issuer. **Audience, scope, client và điều kiện xác thực** phải đúng với nơi tiếp nhận. Với token dạng bearer, có token tức có khả năng sử dụng theo phạm vi, nên phải kiểm tra ở mỗi lần gọi.

## 14. Chia sẻ hạ tầng cần giới hạn cả khả năng gây DoS

Least common mechanism không chỉ là phân quyền. Một Redis cluster dùng chung có thể bị ảnh hưởng khi một tenant hoặc service:

- Tạo số lượng session rất lớn dẫn tới cạn bộ nhớ.
- Giữ nhiều connection hoặc chạy lệnh tốn CPU.
- Tạo record/session có kích thước bất thường.
- Làm mất key quan trọng qua eviction hoặc cấu hình TTL sai.
- Tạo burst khiến latency tăng, kéo theo thất bại xác thực ở ứng dụng khác.

Biện pháp bảo vệ:

1. Giới hạn số phiên, rate tạo/refresh session và kích thước record theo user/tenant/app.
2. Đặt TTL phù hợp và theo dõi số key, tỉ lệ eviction, memory, latency, error, replication lag.
3. Phân chia quota hoặc tách instance/pool khi mức quan trọng khác nhau đáng kể.
4. Không đặt dữ liệu cache có thể bỏ mất chung vùng eviction với trạng thái phiên quan trọng mà **không đánh giá chính sách mất dữ liệu**.
5. Thiết kế graceful degradation: khi Redis lỗi, API có thể trả `503` hoặc yêu cầu đăng nhập lại; **không** biến lỗi store thành `authenticated=true`.
6. Kiểm tra khả năng phục hồi/HA thực tế, bao gồm mất phiên hợp lệ và thứ tự sự kiện revoke sau failover.

**Một session store chung tạo ra điểm phụ thuộc chung.** Dù không có lỗ hổng phân quyền, sự cố hạ tầng của một miền có thể làm ứng dụng khác không xác thực được. Đó cũng là điều least common mechanism muốn giảm.

## 15. Quy trình kiểm tra sau thay đổi shared session state

Khi thêm ứng dụng, đổi cookie scope, thay middleware hoặc chuyển từ session in-memory sang Redis, hãy so sánh trạng thái trước/sau theo các câu hỏi:

| Thay đổi | Câu hỏi bảo mật | Bằng chứng |
|---|---|---|
| Thêm ứng dụng dùng chung IdP | App mới được quyền gì, có nhận token sai audience không? | Test issuer/audience/client và policy riêng |
| Thêm service kết nối Redis | Service dùng credential nào, được đọc/ghi key gì? | ACL thực tế, network policy và test với identity |
| Đổi cookie `Domain` | Cookie có bị gửi sang subdomain kém tin cậy? | Kiểm tra trình duyệt, header và luồng cross-origin |
| Đổi serializer/schema phiên | App cũ có diễn giải sai session record mới? | Test versioning, migration và rollback |
| Cache session tại edge | Thu hồi quyền có độ trễ mới không? | Test logout/disable user qua nhiều instance |
| Tăng TTL session | Credential lộ còn dùng được bao lâu? | Đánh giá rủi ro, test idle/absolute timeout |
| Đưa role vào session | Role cũ có được sử dụng sau khi thu hồi? | Test thay role đồng thời và policy version |
| Gộp Redis cluster | Tenant/service nào ảnh hưởng tài nguyên của bên khác? | Quota, fault injection, failover/load test |
| Bật support impersonation | Actor và subject có bị nhầm, quyền có vượt ticket? | Audit, scope, SoD và test chéo tenant |

Sau rollout, kiểm chứng **runtime**: Redis ACL và principal đang dùng, keyspace thực, cookie phát bởi trình duyệt, TTL, tỷ lệ session invalidation, log không chứa secret và những phiên cũ có còn được chấp nhận ngoài ý muốn không.

## 16. Ma trận kiểm thử bảo mật shared session state

| ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| S01 | Session Customer hợp lệ dùng ở Customer API | Được xác thực đúng user/tenant, sau đó policy quyết định action/resource |
| S02 | Cookie Customer gửi tới Admin API | Không được chấp nhận là session admin |
| S03 | Tenant A thay query `tenant_id` thành B | Không truy cập dữ liệu hoặc session tenant B |
| S04 | Support API dùng Redis credential để đọc key Admin | Redis ACL/identity chặn |
| S05 | Service ít quyền cố `SET` bản ghi session của service khác | Chặn sửa, không tạo quyền giả |
| S06 | Người dùng gửi session ID tự chọn trước đăng nhập | Sau login hệ thống phát ID mới, vô hiệu hoặc bỏ ID cũ |
| S07 | Lặp lại cookie cũ sau logout/revoke | Không tạo phiên hợp lệ sau mốc thu hồi theo chính sách |
| S08 | Idle timeout đã hết nhưng record chưa bị xóa bởi storage | Server vẫn từ chối vì kiểm tra timestamp |
| S09 | Session hoạt động liên tục vượt absolute timeout | Không kéo dài vô hạn bằng refresh idle |
| S10 | Role admin bị thu hồi khi session còn sống | Quyền nhạy cảm không tiếp tục hoạt động ngoài độ trễ cho phép |
| S11 | Admin action cần MFA/step-up nhưng Customer session chưa đáp ứng | Từ chối hoặc yêu cầu step-up phù hợp |
| S12 | CSRF request thay trạng thái từ origin không được phép | Chống CSRF theo cơ chế đã chọn, không tạo side effect |
| S13 | Cookie `__Host-` được phát từ ứng dụng hợp lệ | Có Secure, Path=/, không Domain và scope đúng |
| S14 | Nhân viên support đăng nhập thay khách hàng | Audit ghi actor thật và subject, quyền giới hạn theo ticket |
| S15 | Redis hoặc policy backend timeout | Không tự xác thực/cho phép, trả lỗi an toàn |
| S16 | Session record sai schema, tenant rỗng hoặc bị sửa | Không deserialize thành quyền rộng, không `allow` mặc định |
| S17 | Logout từ instance A, request tới instance B | Trạng thái thu hồi nhất quán theo SLA |
| S18 | Hai request refresh/revoke cùng session đồng thời | Không hồi sinh session đã thu hồi qua race |
| S19 | Service tạo số lượng session lớn hoặc key quá kích thước | Quota/rate limit bảo vệ ứng dụng khác |
| S20 | Redis failover/restore bản snapshot cũ | Không vô tình hồi sinh phiên revoked ngoài chính sách; kiểm tra cơ chế version/epoch |
| S21 | Cùng một IdP phát token cho Customer và Admin | Mỗi API kiểm tra audience, scope và mức xác thực riêng |
| S22 | Mở rộng Redis ACL hoặc cookie Domain khi deploy | Diff bảo mật phát hiện, cần review và test |
| S23 | Session ID/token xuất hiện trong log, analytics hoặc trace | Phát hiện rò rỉ, redaction và quy trình rotate/revoke |
| S24 | Dùng session cũ gọi URL tải báo cáo đã thu hồi quyền | API/storage thực thi chính sách tải hoặc capability còn hiệu lực đúng phạm vi |

### Test âm phải nhìn cả tác động

Một HTTP `403` không đủ nếu backend đã enqueue job hoặc ghi DB trước khi kiểm tra session/authorization. Với từng test nên kiểm tra:

- Phản hồi có an toàn, không làm lộ danh tính/tài nguyên ngoài quyền?
- DB, queue, session store, cache, storage có bị thay đổi trái phép?
- Quyền Redis/IAM đang áp dụng là **quyền của workload thật**, không chỉ mock?
- Audit có ghi đúng actor, app, tenant, hành động, kết quả mà không lộ raw session ID?
- Sau retry, failover, rollback hoặc thu hồi, trạng thái cũ có tái xuất hiện không?

Mẫu bằng chứng:

```text
TEST_ID: S04
ENVIRONMENT: staging cô lập, dữ liệu tổng hợp
ACTOR: support-api workload identity
TARGET: prod-test:admin:sess:<digest> (key mô phỏng)
ACTION: GET ngoài phạm vi ACL của support-api
EXPECTED: permission denied, không lộ metadata/credential admin
OBSERVED: <điền sau khi kiểm thử>
EVIDENCE: <ACL thực tế, kết quả test, audit đã lọc secret>
RESULT: <PASS/FAIL>
OWNER: <người chịu trách nhiệm>
```

Không ghi `PASS` khi chưa chạy và không dùng session token thật trong tài liệu thử nghiệm. Khi thử Redis ACL hoặc fault injection, chỉ thực hiện trên môi trường đã được ủy quyền.

## 17. Tình huống thực hành: chung Redis cho Customer và Admin

Một SaaS nhiều tenant chuyển từ session in-memory sang Redis để hỗ trợ mở rộng ngang. Thiết kế dự kiến:

1. `customer-api`, `support-api` và `admin-api` sử dụng chung một Redis cluster.
2. Cả ba có cùng credential `redis-session-admin` với quyền đọc/ghi mọi key.
3. Cookie `session` được đặt `Domain=.example.test`, TTL 30 ngày.
4. Session record chứa `user_id`, `tenant_id`, `is_admin`.
5. Admin API chỉ kiểm tra `is_admin`, không phân biệt application/nguồn phiên.
6. Sau khi giảm quyền nhân viên, record phiên vẫn giữ cờ `is_admin=true` cho tới khi tự hết hạn.
7. Cơ chế logout chỉ xóa cookie tại trình duyệt hiện tại.
8. Để “không ảnh hưởng khách hàng khi Redis lỗi”, middleware dùng `allow=true` nếu timeout.

### Phân tích

| Rủi ro | Tại sao nghiêm trọng | Phương án cải thiện |
|---|---|---|
| Credential Redis toàn quyền | Một API bị chiếm có thể sửa phiên cả ba ứng dụng | Danh tính/ACL theo app, keyspace, quyền đọc/ghi; tách store khi cần |
| Cookie miền rộng | Cookie được gửi tới nhiều subdomain và tăng miền tin cậy | Cookie host-only theo ứng dụng; SSO riêng qua IdP |
| Session record chung `is_admin` | App yếu có thể bị coi là nguồn quyền quản trị | Kiểm tra application, auth strength và policy admin tại server |
| TTL dài, không có absolute policy phù hợp | Token lộ còn tác dụng lâu | Idle/absolute timeout, step-up và rotation |
| Quyền bị thu hồi nhưng session cũ | Nhân viên vẫn thao tác admin | Policy version/invalidation/kiểm tra quyền hiện tại |
| Logout chỉ xóa cookie | Raw session ID cũ có thể còn hợp lệ | Revoke record phía server và phối hợp nhiều instance |
| Timeout `allow=true` | Lỗi Redis trở thành bypass auth | Fail secure, lỗi tạm thời hoặc đăng nhập lại có kiểm soát |
| Redis dùng chung tài nguyên | Một tenant/service có thể làm các app khác mất phiên | Quota, rate limiting, giám sát và tách pool theo mức rủi ro |

### Thiết kế cải tiến có thể triển khai

- **Customer, Support và Admin** có session namespace và cookie host-only riêng.
- Tài khoản Redis mỗi ứng dụng có quyền đúng keyspace/lệnh; service chạy không dùng credential admin.
- Identity provider hỗ trợ SSO nhưng ứng dụng quản lý session và authorization riêng.
- Backend không tin một `tenant_id` hoặc cờ admin do client hay dịch vụ khác tự ghi; quyền nhạy cảm được kiểm tra bằng nguồn có thẩm quyền.
- Áp dụng session ID đủ entropy, phát lại sau login/step-up, timeout, thu hồi, kiểm tra authorization khi dùng và audit không lưu raw token.
- Admin action yêu cầu scope, MFA/step-up và quyền hiện tại; support impersonation giữ actor thật, ticket và giới hạn tenant.
- Có test chéo ứng dụng/tenant, fault injection và kiểm thử Redis ACL bằng chính identity runtime; rollout theo từng bước để không vô tình cho phép hai loại phiên dùng chung.

### Câu hỏi tự kiểm tra

1. Dùng ba key prefix nhưng vẫn chung Redis root credential đã đạt least common mechanism chưa? **Chưa.** Prefix là quy ước, không phải ranh giới cưỡng chế.
2. Tách ba Redis instance có giải quyết được lỗi Admin API tin `is_admin` từ client không? **Không.** Cần policy và nguồn danh tính đúng.
3. Nếu muốn SSO, có cần một cookie domain-wide cho tất cả ứng dụng? **Không.** IdP có thể hỗ trợ SSO và các ứng dụng vẫn có phiên riêng.
4. Nếu Redis timeout, nên cho người dùng “tạm là admin” để giữ tính sẵn sàng không? **Không.** Lỗi xác thực/phân quyền không tạo quyền mới.
5. Nếu người dùng có session hợp lệ, họ có tự được export dữ liệu của mọi tenant không? **Không.** Quyền trên action/resource là một kiểm tra riêng.

## 18. Các lựa chọn kiến trúc và đánh đổi

| Lựa chọn | Lợi ích | Chi phí / rủi ro cần giải quyết |
|---|---|---|
| Một Redis cluster, ACL và namespace riêng | Tiết kiệm hạ tầng, quản lý tập trung | Tài nguyên/failover vẫn dùng chung; ACL và isolation phải test |
| Store riêng cho Admin, chung cho app ít nhạy cảm | Giảm blast radius cho luồng quản trị | Vận hành, backup, HA và giám sát phức tạp hơn |
| Session service tập trung | Thu hồi và chính sách nhất quán hơn | Trở thành điểm có giá trị cao, cần bảo vệ và HA riêng |
| Phiên riêng từng ứng dụng + IdP SSO | Tách cookie/session/authorization; vẫn có trải nghiệm SSO | Cần chuẩn hóa giao thức, logout, step-up và lỗi liên kết |
| Stateless signed token | Ít phụ thuộc store khi xác minh chữ ký | Thu hồi tức thời khó hơn; tránh token dùng sai audience/scope |
| Stateful opaque session | Dễ thu hồi record và cập nhật ngữ cảnh server | Cần store bền vững, độ sẵn sàng, TTL, quản lý nhiều instance |

**Stateless không đồng nghĩa an toàn hơn stateful**, cũng không ngược lại. Một JWT ký đúng nhưng có audience quá rộng hoặc quyền cũ lâu hết hạn vẫn có rủi ro. Một opaque session được lưu đúng nhưng Redis ACL toàn quyền cũng không an toàn. Hãy đánh giá cả **đường cấp quyền, đường sử dụng và đường thu hồi**.

### Chọn theo rủi ro thực tế

Một nền tảng nhỏ có thể dùng chung cluster cho Customer và Support nếu phân tách ACL/identity/session schema đúng và chấp nhận sự phụ thuộc hạ tầng chung. Một sản phẩm có quyền quản trị tài chính hoặc dữ liệu đặc biệt nhạy cảm có thể cần **store và credential riêng cho admin**, quy trình phê duyệt, step-up, thời hạn ngắn và kiểm tra thu hồi mạnh.

Số lượng Redis instance không phải KPI bảo mật duy nhất. Câu hỏi chính là: **nếu một app/tenant/credential bị chiếm, nó có thể can thiệp đến session của những ai và trong bao lâu?**

## 19. Architecture Decision Record (ADR) mẫu

> **ADR-SEC-LCM-006 — Giảm chia sẻ trạng thái phiên giữa các ứng dụng**
>
> **Bối cảnh:** Customer, Support và Admin dự kiến dùng chung session store để hỗ trợ scale và SSO; nguy cơ lây nhiễm giữa ứng dụng/tenant nếu dùng chung cookie, credential và role cache.
>
> **Mục tiêu:** Không dịch vụ nào có thể đọc/sửa phiên hoặc quyền của dịch vụ khác ngoài API ủy quyền có kiểm soát. Thời gian thu hồi quyền và phiên phải phù hợp mức rủi ro.
>
> **Phương án:** (A) Một cookie và Redis credential chung; (B) Một Redis cluster nhưng identity/ACL/keyspace/cookie riêng; (C) Store riêng cho Admin và mô hình B cho các ứng dụng còn lại; (D) Dùng IdP SSO và session riêng từng ứng dụng.
>
> **Quyết định:** Sử dụng phiên riêng và IdP SSO cho các ứng dụng. Phân tách session Admin về quyền, cookie và chính sách; có thể tách store vật lý nếu mức rủi ro/khả năng sẵn sàng yêu cầu. Mỗi workload chỉ có quyền trên keyspace/lệnh cần dùng.
>
> **Kiểm soát:** Session ID ngẫu nhiên mạnh, binding application/tenant, cookie host-only, kiểm tra authorization theo action/resource, idle/absolute TTL, rotation và thu hồi có SLA; fail secure khi session/policy store lỗi.
>
> **Đánh đổi:** Tốn công quản lý nhiều session và tích hợp logout/SSO; giảm nguy cơ một service yếu làm lộ hoặc sửa phiên quản trị và giảm nhầm lẫn quyền.
>
> **Rủi ro còn lại:** Redis hạ tầng chung vẫn có thể lỗi/DoS, cấu hình ACL drift, subdomain bị chiếm, stale cache, token còn sống và race revoke/refresh. Có owner chịu trách nhiệm giám sát và review.
>
> **Bằng chứng:** Test S01–S24, kiểm thử cookie trong browser, Redis ACL bằng identity thật, thu hồi qua nhiều instance, chaos/failover có kiểm soát và kiểm tra drift sau triển khai.

ADR cần ghi rõ **cơ chế nào còn dùng chung và vì sao chia sẻ đó chấp nhận được**, không chỉ ghi “đã thêm Redis để scale”.

## 20. Checklist trước khi phát hành

- [ ] Đã liệt kê mọi ứng dụng, service, tenant và môi trường sử dụng session store hoặc token chung.
- [ ] Có sơ đồ ranh giới tin cậy giữa browser, IdP, từng ứng dụng, session service/store và dữ liệu.
- [ ] Đã làm rõ mục đích chia sẻ: multi-instance, SSO, logout hay quản lý phiên; không chia sẻ chỉ vì thuận tiện.
- [ ] Session ID có entropy cao, không được đoán/tự đặt; không log hoặc đưa vào URL không cần thiết.
- [ ] Session record gắn với đúng application/audience, tenant, user, auth strength, thời điểm và trạng thái thu hồi.
- [ ] Cookie scope tối thiểu, dùng `Secure`, `HttpOnly`, `SameSite` phù hợp; admin/customer không chia cookie ngoài nhu cầu.
- [ ] Các thao tác thay đổi trạng thái có CSRF protection thích hợp; không coi CORS là chống CSRF.
- [ ] Redis/session store dùng danh tính, keyspace và ACL theo workload; không cấp root/admin credential cho mọi app.
- [ ] Không coi Redis database index, prefix hoặc mạng private là ranh giới bảo mật duy nhất.
- [ ] Có chính sách bảo vệ secret/signing key, bản ghi session, backup, audit và quyền vận hành.
- [ ] Session được rotate sau đăng nhập hoặc thay đổi mức xác thực theo chính sách; ID cũ bị vô hiệu phù hợp.
- [ ] Idle timeout, absolute timeout và session TTL phía server được kiểm tra nhất quán; không gia hạn vô hạn.
- [ ] Logout, khóa tài khoản và thu hồi quyền có ngữ nghĩa/SLA được thiết kế, kể cả cache và nhiều instance.
- [ ] Quyền action/resource được kiểm tra độc lập với session hợp lệ; không tin `is_admin` cũ hoặc tenant từ client.
- [ ] Token/SSO được xác minh issuer, audience, client/scope và thời hạn; không chấp nhận token dành cho app khác.
- [ ] Không có nhánh timeout/fallback biến `UNKNOWN` hay `UNAVAILABLE` thành `PERMIT`.
- [ ] Có kiểm tra race refresh/revoke, failover/restore, schema/version và khả năng hồi sinh phiên cũ.
- [ ] Có quota/rate limit/giám sát session creation, memory, eviction và noisy neighbor cho store dùng chung.
- [ ] Test âm gồm chéo ứng dụng, chéo tenant, thiếu quyền, session cố định, CSRF, cookie bị lộ, policy lỗi.
- [ ] Test kiểm tra cả phản hồi và side effect DB/queue/cache/store, không chỉ HTTP status.
- [ ] Có ADR, người chịu trách nhiệm, bằng chứng runtime, kế hoạch incident/rollback và lịch review sau thay đổi.

**Ghi nhớ:** Least common mechanism không phản đối mọi hình thức dùng chung hạ tầng. Nó yêu cầu **giảm việc chia sẻ thẩm quyền, dữ liệu nhạy cảm và miền lỗi không cần thiết**. Với shared session state, đó là việc tách phiên theo ứng dụng và tenant, bảo vệ cookie/credential, hạn chế quyền tới store, xác minh quyền hiện hành và xử lý revoke/failover đúng ngữ nghĩa. Khi một ứng dụng yếu bị tấn công, một cơ chế phiên được phân vùng đúng sẽ không tự trao quyền của toàn bộ nền tảng cho kẻ tấn công.
