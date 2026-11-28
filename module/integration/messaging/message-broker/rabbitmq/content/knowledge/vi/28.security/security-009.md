# Các backend xác thực ngoài như LDAP, OAuth 2.0 và điều kiện tích hợp

> **Chương:** Bảo mật  
> **Phạm vi:** RabbitMQ AMQP 0-9-1 với Java và Spring AMQP. Bài học giải thích cách tích hợp hệ thống danh tính ngoài (LDAP/Active Directory, OAuth 2.0/OIDC), phân tách authentication/authorization, ánh xạ quyền theo virtual host, exchange, queue và routing key, cấu hình TLS, luân chuyển credential, kiểm thử quyền, giám sát và xử lý sự cố.

## 1. Vì sao RabbitMQ cần backend xác thực ngoài?

Khi mới thử RabbitMQ, một ứng dụng thường kết nối bằng user/password lưu trong RabbitMQ nội bộ. Với vài service và môi trường lab, cách này dễ hiểu. Tuy nhiên khi một tổ chức có hàng trăm ứng dụng Java/Spring Boot, nhiều nhân viên vận hành và nhiều virtual host, việc tạo, phân quyền, thu hồi tất cả tài khoản ngay trên broker có những giới hạn:

- Nhân viên rời tổ chức nhưng quyền trên broker chưa bị thu hồi.
- Mỗi service được cấp một mật khẩu riêng nhưng không có quy trình rotation thống nhất.
- Quản trị viên có nhiều tài khoản ở các hệ thống khác nhau, khó audit và quản lý quyền.
- User service được cấp quyền quá rộng (`.*` cho configure/write/read) để tránh lỗi triển khai.
- Mật khẩu xuất hiện trong file cấu hình, CI log hoặc ảnh chụp Management UI.
- Khi thay đổi nhóm quyền, phải chỉnh nhiều môi trường broker thủ công.

RabbitMQ cho phép ủy quyền cho **authentication/authorization backends** khác, bao gồm LDAP và OAuth 2.0. Mục tiêu là để broker dựa vào danh tính hoặc chứng thực do hệ thống tin cậy quản lý, đồng thời vẫn áp dụng mô hình quyền riêng của RabbitMQ.

**Lưu ý:** dùng LDAP/OAuth 2.0 **không thay thế** TLS, phân quyền tối thiểu, publisher confirms, consumer acknowledgements hay idempotency. Đây là lớp kiểm soát ai được kết nối và được phép thao tác gì, không phải cam kết không mất hoặc không xử lý trùng message.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **authentication (authN)**, **authorization (authZ)** và cơ chế SASL của AMQP.
2. Mô tả cách RabbitMQ tích hợp LDAP/Active Directory qua plugin `rabbitmq_auth_backend_ldap`.
3. Cấu hình kết nối LDAP bảo vệ bằng TLS và query phân quyền cho vhost/resource/topic.
4. Giải thích cách OAuth 2.0/OIDC cấp access token, RabbitMQ kiểm tra JWT và ánh xạ scopes.
5. Viết cấu hình Spring Boot/Java client dùng credential LDAP hoặc access token trên kênh AMQPS.
6. Chọn chiến lược fallback, token renewal và caching mà không làm giảm bảo mật.
7. Kiểm thử trường hợp được phép, bị từ chối, token hết hạn, IdP gián đoạn và sai phạm vi quyền.
8. Xây dựng checklist rollout/audit cho cụm RabbitMQ nhiều node.

## 2. Authentication khác authorization thế nào?

Một kết nối AMQP thường trải qua nhiều bước kiểm tra:

1. **Kết nối mạng/TLS:** client có thể truy cập listener RabbitMQ và xác minh broker.
2. **Authentication:** broker quyết định danh tính có hợp lệ không (mật khẩu LDAP, token JWT, certificate...).
3. **Virtual host access:** danh tính đó được quyền vào vhost yêu cầu không?
4. **Resource authorization:** danh tính có quyền `configure`, `write`, `read` trên exchange/queue cụ thể không?
5. **Topic authorization:** nếu áp dụng quyền routing key ở topic exchange, action có được phép với routing key đó không?

```mermaid
flowchart TD
    C[Java / Spring AMQP client] --> N[Network + AMQPS TLS]
    N --> A{Authentication backend}
    A -->|LDAP bind| L[(LDAP / AD)]
    A -->|OAuth 2.0 JWT| I[(OIDC issuer + JWKS)]
    L --> B{AuthN success?}
    I --> B
    B -->|Không| X[Reject AMQP connection]
    B -->|Có| V{Vhost access}
    V -->|Không| Y[Access refused]
    V -->|Có| R{Resource and topic permissions}
    R -->|Cho phép| O[Publish / Consume / Declare]
    R -->|Từ chối| Z[Operation refused]
```

| Khái niệm | Ví dụ | Sai lầm hay gặp |
| --- | --- | --- |
| **AuthN** | LDAP bind thành công hoặc JWT có chữ ký hợp lệ | Nghĩ login thành công là có quyền mọi queue |
| **AuthZ vhost** | User chỉ được vào vhost `orders` | Cho user truy cập `/` vì tiện |
| **AuthZ resource** | Producer có `write` trên `orders.events`; consumer có `read` trên queue | Cấp cả ba quyền `.*` cho mọi service |
| **AuthZ topic** | Producer chỉ publish key `orders.created` | Nghĩ resource permission đủ cho mọi routing key |
| **Management tags** | `management`, `monitoring`, `policymaker`, `administrator` | Tặng admin tag cho service account |
| **Transport TLS** | Mã hóa AMQP/LDAP và xác minh endpoint | Dùng OAuth token qua TCP không mã hóa |

**Phân biệt AMQP `PLAIN` và TLS:** `PLAIN` là cơ chế SASL truyền thông tin xác thực, **không** có nghĩa transport được mã hóa. Nếu chạy qua listener `amqp://` không có TLS, credential có nguy cơ bị lộ. Nên yêu cầu `amqps://` hoặc lớp bảo vệ mạng tương đương đã được đánh giá.

## 3. Những backend thường gặp và điều kiện chọn

| Backend | Cách xác thực | Phân quyền | Khi phù hợp | Điều kiện cần |
| --- | --- | --- | --- | --- |
| `internal` | User/password trong RabbitMQ | Permission regex trong broker | Lab, hệ thống nhỏ, emergency account kiểm soát chặt | Quản lý mật khẩu/rotation |
| `ldap` | LDAP bind/AD | LDAP query DSL hoặc kết hợp internal backend | Tổ chức có AD/OpenLDAP và nhóm quyền | Plugin LDAP, reachability, TLS, schema/groups |
| `oauth2` | Access token, thường là JWT | RabbitMQ scopes/tags trong token | Workload identity, IdP/OIDC, thời hạn token ngắn | Plugin OAuth, issuer/JWKS, `aud`, `exp`, scopes |
| `rabbit_auth_backend_http` | HTTP service xác thực/phân quyền | HTTP endpoints theo protocol plugin | Hệ thống danh tính tùy chỉnh cần chính sách riêng | Plugin HTTP, server API bảo vệ bằng TLS |
| Certificate + `EXTERNAL` | Client TLS certificate | Backend/policy phù hợp | Hệ thống mTLS dùng client certificate | TLS listener, CA, client cert, backend tương thích |

LDAP và OAuth 2.0 là hai mẫu chính trong bài. HTTP backend hoặc cơ chế certificate không tự tương đương với LDAP/OAuth; khi chọn cần đánh giá khả năng vận hành và cách cấp quyền tương ứng.

### Quy tắc chọn nhanh

- **Con người đăng nhập Management UI:** thường phù hợp SSO/OIDC, nhưng phải cấu hình management OAuth riêng và cấp tags tối thiểu.
- **Ứng dụng Spring Boot có tài khoản dịch vụ ổn định:** LDAP service account có thể phù hợp nếu tổ chức đã có cơ chế quản lý mật khẩu.
- **Ứng dụng cloud-native, token ngắn hạn, quyền theo workload:** OAuth 2.0 client credentials với JWT và scopes rõ thường phù hợp.
- **Đường xử lý cực nhạy với IdP outage:** đánh giá caching, key discovery, token lifetime, khả năng refresh/reconnect và chiến lược degrade có kiểm soát.
- **Cần phân quyền động theo nhóm:** LDAP group queries có thể dùng, nhưng phải kiểm thử hiệu năng và ngữ nghĩa thu hồi quyền.

## 4. Cấu trúc auth backend và plugin trên RabbitMQ

RabbitMQ có plugin riêng cho LDAP và OAuth 2.0. Tên plugin không phải lúc nào cũng giống tên backend dùng trong `rabbitmq.conf`:

```bash
# Chỉ thực hiện trên node thuộc cluster test hoặc môi trường được phê duyệt.
rabbitmq-plugins enable rabbitmq_auth_backend_ldap
rabbitmq-plugins enable rabbitmq_auth_backend_oauth2

# Xem plugin hiện có trên node đang thao tác.
rabbitmq-plugins list --enabled
```

Khi dùng cluster, **mọi node RabbitMQ mà client có thể kết nối phải có backend/plugin và cấu hình tương thích**. Nếu chỉ bật OAuth trên node A nhưng node B vẫn dùng internal backend, người dùng có thể login được ở A nhưng bị từ chối khi reconnect vào B.

Cấu hình chọn backend:

```ini
# rabbitmq.conf — chỉ LDAP
auth_backends.1 = ldap

# Hoặc chỉ OAuth 2.0
# auth_backends.1 = oauth2
```

Một số cấu hình cho phép nhiều backend hoặc tách authN và authZ:

```ini
# Ví dụ riêng, KHÔNG cộng vào cấu hình chỉ-LDAP ở trên.
auth_backends.1.authn = ldap
auth_backends.1.authz = internal

# User LDAP muốn được cấp quyền bằng internal backend
# phải có user/permissions tương ứng trong RabbitMQ internal DB.
```

Việc tách hai backend **không tự đồng bộ user/group/permissions**. Nếu dùng LDAP authN + internal authZ, phải bảo đảm danh tính user đã được provision đúng ở internal DB để tra quyền.

### Lưu ý về fallback

RabbitMQ cho phép danh sách backend, ví dụ:

```ini
auth_backends.1 = ldap
auth_backends.2 = internal
```

Cấu hình này có thể fallback sang internal khi backend trước không xác thực được theo semantics của RabbitMQ. Nó **không phải thiết kế an toàn mặc định**: có thể vô tình để user local trùng tên hoặc tài khoản cũ vượt qua chính sách LDAP. Nếu cần break-glass account, hãy đưa nó vào thiết kế bảo mật đã review, giới hạn quyền, giám sát và test cả trường hợp LDAP từ chối/LDAP lỗi mạng. Không thêm fallback rộng chỉ để tránh mất kết nối khi IdP gián đoạn.

## 5. LDAP: mô hình hoạt động

LDAP là giao thức truy vấn thư mục; Microsoft Active Directory là một triển khai danh tính thường gặp có thể tương tác qua LDAP. RabbitMQ LDAP plugin thường làm hai loại công việc:

1. **Authentication:** dịch username do AMQP client cung cấp thành Distinguished Name (DN) hoặc tra DN, sau đó bind vào LDAP bằng mật khẩu phù hợp.
2. **Authorization:** thực hiện những truy vấn LDAP được cấu hình để quyết định user có quyền vào vhost, queue, exchange, topic và management tag hay không.

```mermaid
sequenceDiagram
    participant J as Spring AMQP app
    participant R as RabbitMQ LDAP backend
    participant L as LDAP / AD
    J->>R: AMQPS + SASL PLAIN username/password
    R->>L: TLS connect + bind / DN lookup
    L-->>R: Authentication result
    R->>L: Vhost/group/resource query
    L-->>R: Allowed / denied
    R-->>J: Connection opened or rejected
    J->>R: Publish / consume
    R->>L: Authorisation query when required
    L-->>R: Permission decision
```

LDAP **không tự tạo RabbitMQ virtual host**. Vhost vẫn phải được provision trên broker. Thông tin nhóm trong LDAP chỉ có ý nghĩa với RabbitMQ khi được dịch thành **query phân quyền phù hợp**.

### LDAP prerequisite checklist

- LDAP v3/AD endpoint có DNS hoạt động từ **mọi node** RabbitMQ.
- Đã thống nhất username format: `uid`, `sAMAccountName` hay `userPrincipalName`.
- Có DN lookup/base hoặc `user_dn_pattern` phù hợp schema.
- Chứng thư CA tin cậy, hostname đúng và TLS handshake kiểm tra thành công.
- LDAP service có quyền tìm user/group cần thiết; nếu dùng bind account, credential nằm trong secret manager.
- Đã xác định nhóm reader/writer/admin cho từng vhost.
- Đã thiết kế authorization queries **không giữ mặc định allow-all**.
- Có giới hạn timeout, quan sát độ trễ, chính sách cache và kế hoạch LDAP outage.

Đặc biệt, trên một số hệ điều hành tách Erlang OTP packages, LDAP plugin còn cần thư viện Erlang `eldap`. Nếu plugin báo thiếu phụ thuộc, phải kiểm tra gói Erlang tương ứng trước khi khắc phục cấu hình ứng dụng.

## 6. LDAP `rabbitmq.conf`: kết nối LDAPS an toàn

Ví dụ có hai máy chủ LDAP, cổng 636 (LDAPS), user DN dạng `uid=<username>`:

```ini
# RabbitMQ LDAP backend trên một node (triển khai nhất quán toàn cluster).
auth_backends.1 = ldap

auth_ldap.servers.1 = ldap1.identity.example.net
auth_ldap.servers.2 = ldap2.identity.example.net
auth_ldap.port = 636
auth_ldap.use_ssl = true

# Hãy cài đặt CA bundle/tin cậy chứng thư theo hạ tầng.
auth_ldap.ssl_options.cacertfile = /etc/rabbitmq/certs/ldap-ca.pem
auth_ldap.ssl_options.verify = verify_peer

# Chỉ phù hợp khi LDAP thực sự dùng schema uid theo cấu trúc này.
auth_ldap.user_dn_pattern = uid=${username},ou=people,dc=example,dc=net

# Tránh LDAP request treo vô hạn khi mạng/IdP gặp sự cố.
auth_ldap.timeout = 5000
auth_ldap.log = false
```

Các giá trị host, DN và CA chỉ là **placeholder môi trường lab**. Không copy DN pattern này nếu tổ chức dùng AD với `userPrincipalName` hoặc bind theo username không phải DN. Trong những trường hợp đó, dùng `dn_lookup_attribute` và `dn_lookup_base`/bind strategy phù hợp.

Với server yêu cầu StartTLS trên port LDAP, thay `use_ssl` bằng `auth_ldap.use_starttls=true` và cấu hình cổng/phương thức TLS thích hợp; **không bật `use_ssl` và `use_starttls` cùng lúc**.

**Không tắt xác minh chứng thư** (`verify_none`) để sửa nhanh lỗi CA hoặc hostname. Cần cài trust chain/hostname đúng; LDAPS không có peer verification dễ bị tấn công trung gian.

### DN pattern hay DN lookup?

| Cách | Ví dụ | Phù hợp |
| --- | --- | --- |
| `user_dn_pattern` | `uid=${username},ou=people,dc=example,dc=net` | DN có cấu trúc cố định, username khớp uid |
| `dn_lookup_attribute` + `dn_lookup_base` | Tìm theo `userPrincipalName` trong cây directory | AD/cây thư mục phức tạp, DN không dự đoán được |
| `user_bind_pattern` | Template để LDAP bind khác DN lookup | Khi sơ đồ xác thực và tra cứu sử dụng các tên khác nhau |

Ví dụ lookup DN theo thuộc tính (minh họa, phải kiểm tra quyền bind và sơ đồ LDAP):

```ini
auth_ldap.dn_lookup_attribute = userPrincipalName
auth_ldap.dn_lookup_base = dc=example,dc=net

# Nếu cần service account tra cứu trước bind:
# auth_ldap.dn_lookup_bind.user_dn = cn=ldap-lookup,ou=services,dc=example,dc=net
# auth_ldap.dn_lookup_bind.password = <inject-from-secret-manager>
```

Không lưu mật khẩu bind account trong Git. Cần đánh giá cách triển khai secret thành effective configuration trên node và quyền xem log/environment. Việc dùng lookup service account phải có quyền chỉ đọc tối thiểu.

## 7. Cảnh báo quan trọng: LDAP authZ mặc định quá rộng

LDAP plugin có các query quyết định quyền RabbitMQ:

| Query | Được kiểm tra khi | Giá trị mặc định cần chú ý |
| --- | --- | --- |
| `vhost_access_query` | User truy cập virtual host | Có thể cho phép mọi vhost |
| `resource_access_query` | Thao tác trên exchange/queue | Có thể cho phép mọi resource |
| `topic_access_query` | Quyền theo routing key trên topic exchange | Có thể cho phép mọi topic |
| `tag_queries` | Management roles/tags | Không tự cấp administrator |

**Kết luận:** Bật `auth_backends.1=ldap` và cấu hình LDAP bind thành công **không đủ để có least privilege**. Nếu chưa cấu hình authorization queries, nhiều thao tác có thể được phép rộng hơn mong muốn. Trước rollout, phải thiết lập các query phân quyền theo nhóm hoặc tách authN với backend authZ đã provision.

LDAP authorization queries được biểu diễn bằng **Erlang terms trong `advanced.config`**, không phải tùy tiện viết JSON/YAML ở `rabbitmq.conf`.

## 8. LDAP `advanced.config`: phân quyền theo nhóm

Ví dụ lab định nghĩa quyền cơ bản cho vhost `orders`:

- Chỉ user thuộc nhóm `rabbitmq-orders-users` được vào vhost `orders`.
- Quyền `configure` mặc định từ chối.
- Nhóm `rabbitmq-orders-publishers` có quyền `write`.
- Nhóm `rabbitmq-orders-consumers` có quyền `read`.
- Không ai được cấp admin/management tags chỉ vì có mặt trong nhóm LDAP chung.

```erlang
[
  {rabbitmq_auth_backend_ldap, [
    {vhost_access_query,
      {'and', [
        {equals, {string, "${vhost}"}, {string, "orders"}},
        {in_group, "cn=rabbitmq-orders-users,ou=groups,dc=example,dc=net"}
      ]}},

    {resource_access_query,
      {for, [
        {permission, configure, {constant, false}},
        {permission, write,
          {'and', [
            {equals, {string, "${vhost}"}, {string, "orders"}},
            {in_group, "cn=rabbitmq-orders-publishers,ou=groups,dc=example,dc=net"}
          ]}},
        {permission, read,
          {'and', [
            {equals, {string, "${vhost}"}, {string, "orders"}},
            {in_group, "cn=rabbitmq-orders-consumers,ou=groups,dc=example,dc=net"}
          ]}}
      ]}},

    {topic_access_query, {constant, false}},

    {tag_queries, [
      {administrator, {constant, false}},
      {management,    {constant, false}},
      {monitoring,    {constant, false}},
      {policymaker,   {constant, false}}
    ]}
  ]}
].
```

Ví dụ nhấn mạnh **deny by default**, không phải policy dùng ngay cho mọi ứng dụng. `topic_access_query={constant,false}` sẽ chặn những thao tác liên quan topic authorization; nếu ứng dụng dùng topic exchange, phải viết query cho routing key phù hợp với vai trò. `configure=false` cũng khiến ứng dụng **không thể tạo queue/exchange/binding**; cần platform provision topology trước hoặc cấp quyền configure hạn chế cho service triển khai chuyên trách.

Quan trọng hơn, `resource_access_query` trong ví dụ cấp quyền write/read theo **nhóm và vhost**, chưa giới hạn **từng tên exchange/queue**. Với production, thêm điều kiện `${resource}`, `${name}` hoặc pattern đã được duyệt để không cho producer ghi tất cả exchanges trong vhost. Phân quyền theo group ở LDAP **không tự bảo vệ routing key**.

### Phân quyền topic theo routing key

LDAP cung cấp biến `${routing_key}` cho `topic_access_query` và query DSL có thể kiểm tra chuỗi/pattern. Ví dụ minh họa chỉ cho phép publishing theo pattern `orders.created`:

```erlang
{topic_access_query,
 {for, [
    {permission, write,
      {match, {string, "${routing_key}"}, {string, "^orders[.]created$"}}},
    {permission, read, {constant, false}}
 ]}}
```

Mảnh code trên cần đặt vào đúng `advanced.config` và kết hợp điều kiện nhóm/vhost/resource ở trên. Không coi pattern routing key là bộ lọc duy nhất: tên exchange, vhost, quyền write/read của resource và các thao tác binding cũng cần được kiểm tra.

### Thay đổi nhóm có hiệu lực lúc nào?

LDAP query caching và trạng thái connection/channel có thể làm việc thu hồi quyền **không được nhìn thấy tức thì ở mọi nơi**. Phải hiểu cơ chế cache, timeout, phiên làm việc và khi nào RabbitMQ thực hiện authorization checks. Với tài khoản bị compromise, ngoài đổi group hãy xem xét đóng connection hiện có và thu hồi credential theo runbook; không chỉ chờ group sync.

## 9. LDAP query cache và khả dụng

Một hệ thống có nhiều consumer và hàng nghìn operations có thể gây tải lớn cho LDAP khi quyền được kiểm tra liên tục. Plugin `rabbitmq_auth_backend_cache` được RabbitMQ khuyến nghị dùng kết hợp khi thích hợp để giảm độ trễ và số request LDAP. Nhưng cache tạo trade-off:

| Lựa chọn | Lợi ích | Rủi ro |
| --- | --- | --- |
| Không cache hoặc TTL ngắn | Phát hiện đổi quyền tương đối nhanh | LDAP bị tải cao, latency tăng khi IdP chậm |
| Cache lâu | Ít request LDAP, ổn định hơn | Quyền thu hồi có thể còn hiệu lực trong TTL |
| Nhiều LDAP endpoints | Có đường kết nối dự phòng | Replica LDAP có thể chưa đồng bộ nhóm |
| LDAP timeout hữu hạn | Tránh treo quá lâu | Sự cố LDAP có thể làm reject/timeout login |
| Fallback nội bộ không kiểm soát | Một số tài khoản có thể login khi LDAP lỗi | Có nguy cơ bỏ qua chính sách danh tính tập trung |

Không đặt một TTL cache tùy tiện mà chưa có yêu cầu **maximum acceptable revocation delay**. Với quyền nhạy cảm, cần một cơ chế thu hồi chủ động/connection termination và thử nghiệm sự cố IdP.

## 10. OAuth 2.0: RabbitMQ đóng vai trò resource server

Với OAuth 2.0, ứng dụng thường xin **access token** từ Identity Provider (IdP) hoặc Authorization Server. RabbitMQ kiểm tra token và chuyển scopes thành quyền AMQP; RabbitMQ **không phải** thành phần phát access token.

```mermaid
sequenceDiagram
    participant S as Spring Service
    participant I as Identity Provider / OIDC
    participant R as RabbitMQ OAuth Backend
    S->>I: OAuth client credentials (TLS)
    I-->>S: Signed JWT access token
    S->>R: AMQPS / SASL PLAIN, password = access token
    R->>I: OIDC discovery / JWKS (khi cần)
    R->>R: Verify signature, issuer, aud, exp, scopes
    R-->>S: AMQP connection accepted / rejected
    S->>R: Publish / consume according to scopes
```

Điểm quan trọng:

- Với **AMQP 0-9-1**, client thường truyền access token dưới dạng **password trong SASL PLAIN**; username field không phải nguồn danh tính mà RabbitMQ dùng để xác thực token.
- Token phải hợp lệ về chữ ký và các claims theo cấu hình resource server; quyền không tự có chỉ vì token được IdP phát.
- `scope`/roles của IdP phải tương thích với **ngữ pháp scope RabbitMQ**, hoặc được ánh xạ qua aliases/claims.
- **ID token dùng đăng nhập người dùng không phải access token dành cho RabbitMQ**. Không gửi JWT bất kỳ với `aud` dành cho ứng dụng web khác.
- Việc ứng dụng tự đọc JSON của JWT mà không xác thực chữ ký không chứng minh token hợp lệ; để RabbitMQ thực hiện validation và phía client xin token đúng từ IdP.

## 11. OAuth 2.0 prerequisites và `rabbitmq.conf`

Một cấu hình cơ bản dùng issuer OIDC có discovery endpoint và resource server ID `rabbitmq`:

```ini
# Tất cả RabbitMQ nodes chạy cùng plugin/backend config.
auth_backends.1 = oauth2

# Audience của access token phải chứa resource_server_id tương ứng.
auth_oauth2.resource_server_id = rabbitmq

# RabbitMQ dùng OIDC discovery để lấy JWKS/signing keys.
auth_oauth2.issuer = https://idp.example.net/realms/messaging

# Nếu CA nội bộ, cung cấp CA được tin cậy:
# auth_oauth2.https.cacertfile = /etc/rabbitmq/certs/idp-ca.pem

# Không tắt audience validation hoặc expiration validation
# chỉ để qua kiểm thử.
```

Trước khi bật:

1. Bật `rabbitmq_auth_backend_oauth2` trên các node.
2. IdP hỗ trợ phát **JWT access token** có chữ ký theo algorithm được RabbitMQ hỗ trợ.
3. RabbitMQ truy cập được issuer discovery/JWKS URL qua HTTPS và tin cậy CA.
4. `iss` đúng issuer đã khai báo.
5. `aud` có resource server ID `rabbitmq`; mặc định RabbitMQ kiểm tra audience.
6. `exp` hợp lệ và token chưa hết hạn; hạn chế clock skew giữa broker và IdP.
7. `scope` chứa quyền RabbitMQ đúng, không chỉ `openid profile email`.
8. Có service identity và OAuth client phù hợp (ví dụ client credentials với workload).
9. Có chiến lược refresh/reconnect token và giám sát JWKS/key rotation.
10. Có test cho Management UI OAuth nếu muốn bật SSO cho người vận hành.

**Không nên dùng `auth_oauth2.verify_aud=false` hay cho phép token không có expiry chỉ để giảm lỗi login.** Điều đó làm yếu mục tiêu dùng resource-scoped, short-lived tokens.

Nếu IdP không hỗ trợ OIDC discovery, có thể cấu hình `auth_oauth2.jwks_uri` hoặc keys theo tài liệu đúng phiên bản; tránh dùng key `jwks_url` đã bị deprecated ở các dòng RabbitMQ mới.

## 12. OAuth scopes ánh xạ vào quyền RabbitMQ

Với `auth_oauth2.resource_server_id=rabbitmq`, prefix scope mặc định là `rabbitmq.`. Ví dụ các quyền hợp lệ:

| Scope | Quyền được biểu diễn |
| --- | --- |
| `rabbitmq.write:orders/orders.events` | Write trên resource phù hợp trong vhost `orders` |
| `rabbitmq.read:orders/orders.created.q` | Read trên queue `orders.created.q` |
| `rabbitmq.configure:orders/orders.created.q` | Configure queue đó |
| `rabbitmq.write:orders/orders.events/orders.created` | Topic write cho routing key cụ thể |
| `rabbitmq.tag:management` | Management tag dành cho UI/API theo quyền liên quan |
| `rabbitmq.tag:administrator` | Quyền quản trị cao, chỉ cấp khi thật sự cần |

Ngữ pháp cơ bản:

```text
<prefix><permission>:<vhost_pattern>/<resource_pattern>[/<routing_key_pattern>]

Ví dụ:
rabbitmq.write:orders/orders.events
rabbitmq.read:orders/orders.created.q
```

Các pattern ở đây là **wildcard patterns theo cơ chế mặc định** của OAuth backend RabbitMQ; không giả định mọi biểu thức regular expression dùng nguyên văn được. Nếu tên vhost/resource chứa dấu phân cách như `/` hoặc ký tự đặc biệt, phải encode/escape theo quy tắc scope của RabbitMQ và test riêng. Ví dụ sử dụng vhost `orders` để tránh nhầm slash path.

### Ví dụ JWT claims minh họa

```json
{
  "iss": "https://idp.example.net/realms/messaging",
  "aud": ["rabbitmq"],
  "sub": "svc-orders-publisher",
  "client_id": "svc-orders-publisher",
  "iat": 1795800000,
  "exp": 1795803600,
  "scope": "rabbitmq.write:orders/orders.events"
}
```

Đây là **payload JSON minh họa**, **không phải JWT hợp lệ có chữ ký**. Trong thực tế, JWT còn cần header/signature do IdP phát và token phải có thời gian thực theo `iat`/`exp`. Không copy object JSON rồi dùng như password.

**Least privilege:** một service chỉ publish không cần `read` toàn queue, `configure:*/*` hoặc `tag:administrator`. Một consumer không tự cần quyền publish tới mọi exchange. Nếu Spring app có `RabbitAdmin` auto-declare topology, quyền configure có thể cần cho deployment; tốt hơn nên tách quyền provision topology khỏi quyền runtime nếu mô hình tổ chức cho phép.

### Topic authorization có điểm riêng

Khi gửi vào topic exchange với routing key `orders.created`, chỉ có write resource mà không có scope topic phù hợp có thể vẫn bị từ chối tùy cách RabbitMQ thực hiện topic authorization. Cần kiểm tra scope ở cả:

- Vhost.
- Exchange/queue resource.
- Routing key (khi dùng topic permissions).
- Các thao tác binding yêu cầu quyền read/write tương ứng.

## 13. IdP roles/scopes chưa chắc là RabbitMQ scopes

Nhiều IdP trả roles theo cấu trúc riêng, ví dụ:

```json
{
  "realm_access": {
    "roles": ["orders-publisher", "developer"]
  },
  "scope": "openid profile email"
}
```

Token này có thể hợp lệ về chữ ký và audience nhưng **không mang scopes mà RabbitMQ nhận ra**. Cần cấu hình ở IdP để phát RabbitMQ scopes, hoặc ánh xạ roles qua `auth_oauth2.additional_scopes_key` và scope aliases phù hợp.

Ví dụ định nghĩa alias có chủ đích trong `rabbitmq.conf`:

```ini
# Chỉ áp dụng nếu token thực sự mang role "orders-publisher"
# trong claim đã được cấu hình để RabbitMQ đọc.
auth_oauth2.additional_scopes_key = realm_access.roles

# Chỉ cấp quyền publish một exchange tại vhost orders.
auth_oauth2.scope_aliases.orders-publisher = rabbitmq.write:orders/orders.events
```

Các key/cách ánh xạ roles có thể khác theo version RabbitMQ và cấu trúc JWT; phải thử bằng **token thực do IdP phát** và đối chiếu phiên bản đang chạy. Đừng alias một role rộng như `developer` thành `rabbitmq.configure:*/*` hoặc `tag:administrator` mà không có review bảo mật.

### Lưu ý giữa scopes và management tags

`management`/`monitoring`/`administrator` là **tags** phục vụ Management UI/API, không mặc nhiên đồng nghĩa quyền đọc/ghi mọi queue theo mọi vhost. Cần cấu hình role/tag và quyền AMQP tương ứng một cách có chủ đích; không cấp admin tag chỉ để làm cho UI “hiện nhiều tab hơn”.

## 14. OAuth 2.0 trên RabbitMQ Management UI

Cấu hình OAuth backend cho AMQP **không tự tạo màn hình SSO hoạt động hoàn chỉnh**. Để trình duyệt đăng nhập Management UI bằng OAuth, cần thêm cấu hình của management plugin và IdP.

```ini
# rabbitmq.conf — chỉ khi có nhu cầu SSO cho Management UI.
management.oauth_enabled = true

# Theo hướng dẫn RabbitMQ, khi bật OAuth UI,
# basic authentication của UI có thể bị vô hiệu mặc định.
# Không mở lại basic login một cách vô tình.
```

Tùy IdP, còn cần client ID, redirect URI, allowed origin/HTTPS URL và các thông số authorization flow của management plugin. Không đưa client secret của confidential client vào public browser bundle; dùng cơ chế OAuth được hỗ trợ bởi phiên bản Management UI.

**Điểm an toàn:** SSO của Management UI và xác thực AMQP là hai đường dùng token có cách tương tác khác nhau. Spring service không cần flow tương tác trình duyệt; nó thường dùng **client credentials**. Người vận hành qua UI cần danh tính người dùng, authorization code flow, chống CSRF/redirect và đúng OAuth scopes/tags.

Nếu bật cả UI OAuth và Basic Auth cho tương thích, hãy ghi rõ lý do và giới hạn ai được dùng Basic, theo chính sách bảo mật của tổ chức.

## 15. Java client với OAuth access token

Với AMQP 0-9-1, một kết nối sử dụng OAuth backend có thể đặt access token vào password field. Ví dụ Java RabbitMQ client, minh họa **một kết nối ngắn hạn** với token được lấy an toàn từ IdP trước đó:

```java
package com.example.messaging.security;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.SSLContext;

public final class OAuthPublishExample {

    public static void publishWithToken(String accessToken) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("mq.example.net");
        factory.setPort(5671);
        factory.setVirtualHost("orders");

        // RabbitMQ OAuth backend xác thực bằng access token ở password.
        factory.setUsername("oauth-client");
        factory.setPassword(accessToken);

        // TLS context dùng trust material của môi trường chạy.
        factory.useSslProtocol(SSLContext.getDefault());
        factory.enableHostnameVerification();

        try (Connection connection = factory.newConnection("orders-producer");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            channel.basicPublish(
                    "orders.events",
                    "orders.created",
                    true, // mandatory; cần xử lý basic.return nếu không route.
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "evt-101".getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

Đoạn code **không tự xin token từ IdP**, không xử lý rotation/refresh, và chưa thu thập `basic.return` dù đã đặt mandatory. Nó minh họa kết nối bằng access token và TLS đúng hướng, **không phải producer production hoàn chỉnh**. Với hệ thống thật:

- Dùng provider cấp token an toàn theo `client_credentials`/workload identity.
- Cache token tới gần hết hạn, tránh mỗi message lại gọi token endpoint.
- Không in token, đưa token vào URL, Java exception messages hay metrics labels.
- Tổ chức **renewal/update-secret hoặc reconnect** trước khi token hết hạn.
- Dùng publisher confirms, returns, idempotency/outbox tùy yêu cầu xử lý message.
- Không gửi token qua AMQP plaintext hoặc bỏ xác minh broker certificate.

### Spring Boot configuration khi dùng token ngắn hạn

Với lab ngắn, có thể cấu hình `spring.rabbitmq.username` tùy ý và `password` là access token đã lấy trước startup:

```yaml
spring:
  rabbitmq:
    host: mq.example.net
    port: 5671
    virtual-host: orders
    username: oauth-client
    password: ${RABBITMQ_ACCESS_TOKEN}
    ssl:
      enabled: true
      verify-hostname: true
```

**Chỉ là ví dụ khởi động**, vì token có thể hết hạn khi connection còn sống và Spring Boot property tĩnh sẽ **không tự đi xin token mới**. Đối với ứng dụng sống hàng ngày, phải tích hợp OAuth credentials provider/token refresh của RabbitMQ Java client hoặc Spring connection factory tương ứng phiên bản, đồng thời kiểm tra interaction với connection recovery và caching.

## 16. Java/Spring AMQP với tài khoản LDAP

Khi RabbitMQ dùng backend LDAP, Spring AMQP client có thể tiếp tục gửi **username/password** thông thường, nhưng broker đưa việc xác thực sang LDAP. Đây là điểm tiện lợi: ứng dụng không phải tự gọi LDAP trước rồi chuyển một mã đặc biệt cho RabbitMQ.

```yaml
spring:
  rabbitmq:
    host: mq.example.net
    port: 5671
    virtual-host: orders
    username: ${RABBITMQ_LDAP_USERNAME}
    password: ${RABBITMQ_LDAP_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
```

Trên RabbitMQ, phải có đúng virtual host `orders` và nhóm LDAP tương ứng. Nếu cấu hình LDAP authN nhưng resource query không cấp quyền, Java client có thể **xác thực thành công nhưng bị `ACCESS_REFUSED` khi declare queue hoặc publish/consume**. Đây là lỗi phân quyền, không phải lỗi Java serializer.

Nếu Spring Boot tự khai báo queue/exchange/binding bằng `RabbitAdmin`, service account cần quyền tương ứng ở thời điểm declare. Nên cân nhắc tách một provisioning identity có `configure` khỏi identity runtime chỉ có `write` hoặc `read`.

### Hai đường TLS khác nhau

```mermaid
flowchart LR
    APP[Spring Boot / Java] -->|AMQPS TLS| R[RabbitMQ node]
    R -->|LDAPS TLS| L[(LDAP / AD)]
    R -->|HTTPS TLS| I[(OIDC Discovery / JWKS)]
```

Client và RabbitMQ xác minh nhau theo chính sách AMQPS. **RabbitMQ** lại đóng vai TLS client khi kết nối LDAP hoặc JWKS endpoint. CA cho AMQPS và CA cho LDAPS/HTTPS có thể khác nhau. Nếu CA đúng ở ứng dụng nhưng RabbitMQ không tin cậy CA của LDAP/IdP, auth backend vẫn có thể thất bại.

## 17. Token expiration, refresh và key rotation

Access token có hạn sử dụng. Với **AMQP 0-9-1**, token hết hạn trên connection đang mở có thể khiến RabbitMQ **từ chối hoạt động tiếp theo sau khoảng thời gian nhất định**, thay vì bắt buộc đóng connection ngay lúc `exp`.

Client có hai chiến lược tùy khả năng phiên bản:

1. Nếu RabbitMQ/AMQP Java client hỗ trợ **`update-secret`** theo phiên bản sử dụng, cập nhật access token trên connection hiện có trước expiry.
2. Nếu client không hỗ trợ cập nhật secret, **đóng và kết nối lại bằng token mới**, phối hợp với consumer recovery, publisher confirms/outbox và redelivery.

Không nên giả định `CachingConnectionFactory` tự phát hiện token mới từ environment variable rồi thay credential của **connection đang tồn tại**.

### Token lifecycle minh họa

```mermaid
sequenceDiagram
    participant A as Spring Client
    participant I as IdP
    participant R as RabbitMQ
    A->>I: Request access token for rabbitmq audience
    I-->>A: JWT exp = T
    A->>R: AMQPS authenticate with token
    Note over A: Tới ngưỡng refresh (trước T)
    A->>I: Request new token
    I-->>A: New JWT exp = T2
    A->>R: update-secret if supported / reconnect
    R-->>A: Connection/operation accepted
```

Với JWT signing key rotation:

- IdP xuất bản keys mới qua JWKS, mỗi key thường có `kid`.
- RabbitMQ phải truy xuất/nhận diện key mới theo cơ chế plugin và cache.
- Giữ overlap giữa key cũ/mới phù hợp tới khi token ký bởi key cũ hết hạn.
- Test trường hợp `kid` mới, JWKS endpoint chậm, key bị thu hồi và issuer certificate đổi.
- Không vô hiệu chữ ký/audience verification để che lỗi rotation.

**Phân biệt revocation:** token tự chứa (self-contained JWT) có thể tiếp tục hợp lệ tới khi hết hạn nếu broker chỉ xác minh offline và không có cơ chế thu hồi realtime. Khi cần thu hồi tức thì, cân nhắc token lifetime ngắn, connection termination và quy trình IdP/backend tương ứng; không hứa JWT đã phát sẽ biến mất ngay khi user bị disable.

## 18. Điều kiện tích hợp vào cụm RabbitMQ nhiều node

Với cluster có nhiều node, mọi node phải được cấu hình nhất quán:

| Thành phần | Điều cần đồng bộ/kiểm chứng |
| --- | --- |
| Plugin | LDAP/OAuth backend có trên tất cả node nhận client |
| Auth backends | Thứ tự, cách split authN/authZ, fallback giống nhau |
| LDAP endpoints | DNS, port, CA, DN lookup và group query |
| OAuth | Issuer/JWKS, resource server ID, scope prefix, algorithms |
| TLS | Broker/server cert, CA phía broker tới LDAP/IdP, hostname verification |
| Cluster config | Cấu hình node cần rollout/restart theo thay đổi |
| Virtual hosts | Vhost phải tồn tại trước khi app kết nối |
| Definitions/topology | Exchange/queue/binding đúng owner |
| Client failover | Client kết nối lại node khác và vẫn xác thực được |
| Observability | Thống kê lý do failed auth/authZ trên từng node |

Một rollout an toàn thường:

1. Dựng broker test cùng version/plugin/IdP test.
2. Cấu hình các query/scopes và kiểm thử quyền âm tính/dương tính.
3. Đặt alert về auth failure, authZ denied và token/LDAP latency.
4. Áp dụng đến staging, thử reconnect giữa các node.
5. Chuẩn bị đường recovery với admin identity được quản lý chặt chẽ.
6. Triển khai từng bước theo cơ chế cấu hình/restart hỗ trợ; không vô tình khóa toàn bộ cluster.
7. Quan sát kết nối producer/consumer, publisher confirms, consumer ACK và dead-lettering.
8. Audit diff và giữ rollback plan **không xóa quyền hoặc secret đang còn cần trước khi client chuyển đổi**.

## 19. Khi backend ngoài gặp sự cố

### LDAP unreachable

Nếu RabbitMQ không kết nối LDAP để bind/tra quyền, việc tạo connection hoặc authorization checks có thể timeout/failed theo cấu hình và cache. Các connection hiện có có thể có hành vi khác nhau tùy hoạt động và cache; không giả định tất cả sẽ luôn hoạt động hoặc luôn bị đóng ngay.

Cần kiểm tra DNS, TLS, LDAP bind account, timeout, connection pool và nhóm quyền. Không tự bật internal fallback rộng chỉ để che lỗi LDAP; hãy kích hoạt runbook IdP outage đã được review.

### OIDC discovery/JWKS không truy cập được

RabbitMQ có thể không lấy được signing keys cần thiết, đặc biệt với key mới. Kiểm tra CA, issuer URL, DNS, HTTP status, token `kid`/algorithm và chiến lược cache/rotation. Nếu key đã cache vẫn hợp lệ có thể có những hoạt động tiếp tục; không coi đó là bảo đảm IdP offline vô hạn.

### Token expired

Client cần xin token mới, cập nhật secret hoặc reconnect. Chỉ tăng RabbitMQ heartbeat hoặc consumer prefetch không giải quyết `exp`. Nếu nhiều consumer reconnect đồng loạt khi IdP hồi phục, cần jitter/backoff và rate control để tránh “thundering herd”.

### Authorization denied sau login

Kiểm tra vhost tồn tại chưa; sau đó xem query/scopes cho `read/write/configure/topic` và các bindings/topic routing keys. Đừng sửa bằng cách cấp `configure:*/*` hoặc `administrator` tràn lan.

## 20. Ma trận kiểm thử bảo mật tích hợp

Mọi test nên chạy trên **RabbitMQ và IdP/LDAP lab**, có vhost/queue riêng, không dùng credential sản xuất.

| Test case | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| LDAP đúng user/password/group | LDAPS tin cậy CA | AuthN thành công; thao tác trong phạm vi được phép |
| LDAP sai mật khẩu | User hợp lệ, password sai | AuthN bị từ chối |
| LDAP ngoài nhóm vhost | Đúng password, không thuộc nhóm | AuthN có thể thành công nhưng vhost bị từ chối |
| LDAP chỉ reader | Đã cấp `read` cho queue | Consume được, publish/declare ngoài quyền bị từ chối |
| LDAP thiếu configure | App auto-declare queue | `ACCESS_REFUSED`, không cho tạo resource |
| LDAP CA/hostname sai | LDAP TLS peer verification bật | Kết nối LDAP thất bại; không downgrade âm thầm |
| LDAP down | Endpoint timeout | Có lỗi xác thực đúng thời hạn và alert |
| OAuth JWT đúng `iss/aud/exp/scope` | JWT ký bởi trusted key | Chỉ thao tác được trong scope |
| OAuth sai `aud` | Token dành cho API khác | AuthN bị từ chối |
| OAuth hết hạn | `exp` đã qua | Login/operation bị từ chối theo semantics token |
| OAuth chữ ký sai / `kid` không hợp lệ | Key không tin cậy | Bị từ chối |
| OAuth token đúng nhưng thiếu scope | No matching RabbitMQ permission | AuthZ từ chối resource/topic |
| OAuth đổi key | JWKS có key mới | Token mới được xác thực sau key discovery |
| OAuth không refresh | Connection token hết hạn | Operation fail theo giới hạn, client phải renew |
| Multi-node reconnect | Client chuyển node A → B | Cùng chính sách authN/authZ trên cả hai |
| Cố tình cấp admin tag cho publisher | Scope/policy over-privileged | Test security baseline phải FAIL |

### Integration test cơ bản bằng Spring AMQP

Ví dụ service gửi message và chỉ hoạt động nếu credential có `write` trên exchange đã provision:

```java
package com.example.messaging.security;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SecurePublisher {

    private final RabbitTemplate rabbitTemplate;

    public SecurePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendOrderEvent(String eventId) {
        try {
            rabbitTemplate.convertAndSend(
                    "orders.events",
                    "orders.created",
                    eventId);
        } catch (AmqpException ex) {
            // Không log mật khẩu/token, không tự fallback credentials.
            throw new IllegalStateException(
                    "Publish failed; inspect broker auth/permissions/route", ex);
        }
    }
}
```

Một test authorization đúng cần kiểm chứng cả **negative cases**: producer không được consume queue và consumer không được publish exchange ngoài quyền. Với AMQP, một số lỗi authorization có thể đóng channel/connection thay vì ném exception ngay tại nơi dự kiến; test phải chờ kết quả xác định theo lifecycle, không suy luận chỉ từ method return.

**Không thử security trên vhost production**; một `purgeQueue` hoặc `queueDelete` nhầm có thể gây mất message thật.

## 21. Giám sát, audit và cảnh báo

Các số liệu nên quan sát:

| Metric/log | Ý nghĩa |
| --- | --- |
| AuthN failure count theo node/backend | Có password/token sai, IdP unreachable hoặc brute force? |
| AuthZ denied theo vhost/resource/action | Có scope/group thiếu hay cố truy cập vượt quyền? |
| LDAP bind/query latency | Directory đang chậm, cache hoạt động ra sao? |
| LDAP connection pool saturation | Thiếu kết nối LDAP hoặc IdP bị tải |
| OAuth JWKS/discovery failures | Broker không lấy được signing keys |
| Token expiry/reconnect failures | Client refresh/reconnect có vấn đề |
| AMQP channel/connection closures | AuthZ errors có gây churn không |
| Management login failure / admin actions | Phát hiện truy cập không hợp lệ và thay đổi quyền |
| Publisher returns/confirms và consumer ACK | Sau rollout auth, ứng dụng còn gửi/nhận ổn định? |

**Không ghi token hoặc password vào log**, kể cả debug log hoặc exception message. Tránh bật LDAP `network_unsafe` logging vì có thể ghi credential nhạy cảm; nếu tạm bật logging chẩn đoán trên lab, phải xem chính xác mức log và dọn artifact sau test. Với JWT, không đưa nguyên `Authorization`/`access_token` vào tracing baggage, message headers hoặc audit logs.

### Cảnh báo ưu tiên

- Tăng đột biến `ACCESS_REFUSED` sau deploy quyền mới.
- Mất liên lạc IdP/LDAP hoặc TLS failure trên một số node.
- JWKS key rotation dẫn tới token mới bị từ chối.
- Token lifecycle làm publisher/consumer reconnect liên tục.
- Service account được cấp `administrator`, `configure:*/*` hoặc vhost ngoài contract.
- Management API xuất hiện hoạt động admin ngoài maintenance window.

Một số metric cần tự instrument/export từ broker/ứng dụng; không giả định tên trong bảng là Prometheus metric chuẩn được cung cấp sẵn.

## 22. Anti-pattern và cách xử lý

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ bật LDAP plugin rồi cho rằng phân quyền đã an toàn | Default query có thể cho phép quá rộng | Viết và test authZ queries |
| Để `verify_none` với LDAPS | Dễ bị giả mạo LDAP endpoint | Tin cậy CA và verify hostname/peer |
| Cấp user `configure/write/read=.*` cho mọi service | Vượt least privilege | Quyền riêng theo vhost/resource/action |
| Dùng cùng username/password LDAP cho tất cả ứng dụng | Khó audit/rotate, tăng blast radius | Identity riêng từng workload |
| Dùng `auth_backends.2=internal` làm fallback không kiểm soát | Có thể bypass chính sách tập trung | Review security và kiểm thử fallback |
| Trộn authN LDAP với authZ internal mà không provision users | Login thành công nhưng quyền sai | Đồng bộ danh tính và permissions đúng scope |
| Đưa JWT access token vào message payload/headers | Rò rỉ token qua broker/consumer/DLQ | Chỉ dùng token trên kênh xác thực |
| Dùng ID token để login AMQP | Sai audience/semantics | Dùng access token dành cho RabbitMQ |
| Bỏ kiểm tra `aud` để “fix” token | Token dành cho dịch vụ khác có thể được chấp nhận | Cấp token đúng resource server ID |
| Bỏ `exp` hoặc dùng token rất dài | Khó thu hồi và tăng tác động khi lộ | Token ngắn hạn, refresh đúng |
| Static password property chứa OAuth token mà không refresh | Mất quyền khi token hết hạn | Credentials provider/update-secret/reconnect |
| Bật OAuth backend nhưng tưởng Management UI SSO tự hoạt động | Login browser không được cấu hình | Cấu hình management OAuth và IdP client |
| Chỉ kiểm tra login, không test publish/consume | Thiếu scopes hoặc group authorization | Test từng quyền và negative cases |
| Không cấp TLS CA cho broker → IdP | AuthN lỗi dù Java app tin CA | Kiểm tra cả hai đoạn TLS |
| Cho phép user app tự declare topology tràn lan | Tăng khả năng thay đổi queue/binding | Provision bằng identity riêng |
| Phụ thuộc vào default scope prefix | Token scope không khớp resource server ID | Kiểm tra prefix và token thực |
| Rotate JWKS key không có overlap | Token đang dùng có thể bị từ chối | Kiểm tra `kid`, overlap và cache |
| Không kiểm tra policy trên mọi node | Failover connection có kết quả khác | Rollout/check đồng nhất cluster |

## 23. Bài thực hành: LDAP và OAuth 2.0 với RabbitMQ

**Bối cảnh:** vhost `orders` có exchange `orders.events` và queue `orders.created.q`. Hai ứng dụng Spring Boot:

- `orders-producer` chỉ publish `orders.created`.
- `orders-consumer` chỉ nhận từ queue và ACK sau khi xử lý thành công.

### Phần A — Chuẩn bị topology và quyền

1. Dựng RabbitMQ test broker hoặc cluster lab riêng, bật Management để quan sát.
2. Tạo vhost `orders`, exchange, queue, binding theo contract.
3. Bật AMQPS, cấp CA cho client.
4. Đặt user/service identity riêng cho producer và consumer.
5. Kiểm tra không dùng `guest/guest` hay default unrestricted permissions trong production design.

### Phần B — LDAP

1. Dựng OpenLDAP/AD lab với các user thuộc nhóm `rabbitmq-orders-users`, `rabbitmq-orders-publishers`, `rabbitmq-orders-consumers`.
2. Bật plugin LDAP trên mọi node RabbitMQ thử nghiệm.
3. Cấu hình LDAPS, trust CA, DN pattern/lookup, timeout.
4. Viết `advanced.config` với vhost/resource/topic queries theo least privilege.
5. Kết nối Spring Boot bằng LDAP credential qua AMQPS.
6. Xác minh producer publish được; consumer consume được.
7. Test publisher **không** consume được và consumer **không** được tự tạo exchange.
8. Thu hồi user khỏi nhóm, xem ảnh hưởng cache/connection; xác định thời gian thu hồi hiệu lực.

### Phần C — OAuth 2.0

1. Dựng IdP/OIDC lab (ví dụ Keycloak) với issuer/JWKS HTTPS.
2. Tạo OAuth client riêng cho producer/consumer; dùng client credentials hoặc workload identity được tổ chức cho phép.
3. Cấp `aud=rabbitmq` và `scope` tương ứng (writer/reader tối thiểu).
4. Bật plugin OAuth 2.0, cấu hình `resource_server_id`/`issuer` trên RabbitMQ.
5. Lấy access token hợp lệ, kết nối AMQPS bằng SASL PLAIN với token trong password field.
6. Test JWT sai audience, hết hạn, thiếu scope và chữ ký không hợp lệ.
7. Giả lập token expiry, thực hiện refresh/update-secret hoặc reconnect đúng version.
8. Đổi signing key tại IdP và xác minh JWKS rotation hoạt động không gián đoạn ngoài SLO cho phép.

### Phần D — So sánh, vận hành và audit

1. Ghi lại số lượng auth failures, authZ denials, token reconnect và LDAP latency.
2. Chạy thử một node RabbitMQ mất kết nối tới LDAP/IdP; xác định hành vi login và rollback.
3. Chạy thử reconnect client sang node RabbitMQ khác; xác minh policy nhất quán.
4. Đánh giá blast radius nếu một credential hoặc token bị lộ.
5. Viết báo cáo khuyến nghị: chọn LDAP hay OAuth 2.0 cho từng loại workload, lý do và các điều kiện bắt buộc.

### Tiêu chí đạt

- Có minh chứng **authN** và **authZ** đều đúng, bao gồm negative tests.
- Mọi kết nối có dữ liệu xác thực nhạy cảm đều được bảo vệ bằng TLS và xác minh certificate.
- Quyền producer/consumer tách biệt và không có admin tag không cần thiết.
- JWT được phát đúng issuer/audience/scope, có expiry và refresh/reconnect.
- LDAP group queries từ chối ngoài phạm vi thay vì mặc định allow-all.
- Mọi RabbitMQ node có plugin và cấu hình thống nhất.
- Hệ thống xử lý lỗi IdP theo timeout/runbook, không tự mở fallback trái phép.

## 24. Câu hỏi tự kiểm tra

1. LDAP backend và OAuth 2.0 backend khác nhau ở cách chứng minh danh tính thế nào?
2. Vì sao xác thực thành công không đồng nghĩa quyền tạo queue?
3. Ba loại quyền `configure`, `write`, `read` dùng để làm gì?
4. Vì sao bật LDAP plugin mà không cấu hình authorization queries có thể không an toàn?
5. `user_dn_pattern` khác `dn_lookup_attribute`/`dn_lookup_base` ở điểm nào?
6. Vì sao LDAP `advanced.config` cần chứa query DSL Erlang?
7. `in_group` hỗ trợ điều kiện phân quyền nào?
8. Vì sao cần TLS xác thực cả client→RabbitMQ và RabbitMQ→LDAP/IdP?
9. Khi IdP phát JWT có `aud=orders-api` nhưng RabbitMQ cần `aud=rabbitmq`, điều gì phải xảy ra?
10. `scope=rabbitmq.write:orders/orders.events` khác `tag:administrator` ở đâu?
11. Vì sao một JWT hợp lệ về chữ ký vẫn có thể bị từ chối vì thiếu scope?
12. Static Spring property chứa access token có tự refresh token trên connection lâu dài không?
13. AMQP 0-9-1 có thể làm gì khi token trên connection hết hạn?
14. LDAP caching mang lại lợi ích và rủi ro thu hồi quyền nào?
15. Vì sao fallback internal backend phải được review nghiêm ngặt?
16. Management UI OAuth login và OAuth 2.0 cho AMQP service khác nhau thế nào?
17. Khi đổi JWKS signing key, cần kiểm thử gì?
18. Tại sao phải test negative cases ngoài happy-path publish/consume?
19. Nếu Spring `RabbitAdmin` gặp `ACCESS_REFUSED`, nên kiểm tra gì trước khi cấp wildcard permissions?
20. Có thể dùng OAuth 2.0 để thay thế publisher confirms, consumer acknowledgements và idempotency không?

## 25. Ghi nhớ

RabbitMQ hỗ trợ nhiều **authentication/authorization backends**, trong đó LDAP và OAuth 2.0 là hai lựa chọn phổ biến để tích hợp với hệ thống danh tính tổ chức. **LDAP** xác thực qua directory bind và phân quyền qua các LDAP queries (hoặc backend authZ kết hợp). **OAuth 2.0** xác thực access token do IdP phát, RabbitMQ kiểm tra chữ ký, issuer, audience, expiry và diễn dịch scopes thành quyền trên vhost/exchange/queue/topic.

Tích hợp an toàn đòi hỏi **plugin và cấu hình nhất quán trên mọi node**, TLS được kiểm chứng ở cả đường AMQP và đường tới LDAP/IdP, quyền tối thiểu, không giữ cấu hình allow-all mặc định, token renewal hoặc reconnect, audit và kiểm thử quyền bị từ chối. Việc bật backend thành công chỉ là khởi đầu; hệ thống tin cậy còn cần publisher confirms, consumer ACK, retry/DLQ và idempotency đúng với nghiệp vụ.

## Tài liệu tham khảo chính thức

- [RabbitMQ — LDAP Support](https://www.rabbitmq.com/docs/ldap)
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2)
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — OAuth 2.0 with Java Client](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
