# Quản lý mật khẩu, chứng thư và luân chuyển bí mật

Redis thường nằm giữa ứng dụng và dữ liệu truy cập rất thường xuyên: session, cache, hàng đợi, bộ đếm, Sorted Set xếp hạng và Streams sự kiện. Khi Redis dùng để hỗ trợ các nghiệp vụ đó, **mật khẩu, chứng thư TLS và các bí mật hạ tầng** không được xem là một dòng cấu hình cố định rồi để yên nhiều năm. Bí mật có thể rò rỉ qua file cấu hình, image container, log, hệ thống CI/CD, tài khoản quản trị dùng chung hoặc máy tính lập trình viên; chứng thư có thể hết hạn đúng thời điểm Sentinel chuyển primary; và việc đổi một mật khẩu trên primary nhưng quên replica có thể khiến replication dừng.

Bài học thuộc chương **Bảo mật** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`: hiểu Redis là cơ sở dữ liệu khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL và persistence, được triển khai cùng Java client, replication, Sentinel/Cluster và hệ thống giám sát. Trọng tâm bài này là **quản lý vòng đời** của các thông tin xác thực, không chỉ cú pháp `AUTH`. Ta sẽ thiết kế chính sách từ tạo, cấp phát, sử dụng, kiểm toán, xoay vòng, thu hồi cho đến phục hồi khi thay đổi thất bại.

> **Phạm vi kỹ thuật:** ví dụ chủ yếu dựa trên Redis Open Source hiện đại với ACL (Redis 6+), TLS được biên dịch/hỗ trợ từ Redis 6, Sentinel ACL từ Redis 6.2 và khả năng TLS của từng bản build. Redis Cloud/Redis Software/managed service có thể dùng API quản trị riêng, không cho phép mọi `ACL SETUSER` hoặc `CONFIG SET` như Redis OSS. Các tên `NEW_SECRET`/`OLD_SECRET` trong mã bên dưới chỉ là **ký hiệu**, tuyệt đối không phải mật khẩu để sử dụng ngoài môi trường học.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt mật khẩu của ứng dụng, ACL user, replication, Sentinel, Redis Cluster, TLS private key và CA trust.
2. Thiết kế danh tính riêng cho từng dịch vụ theo nguyên tắc **least privilege**, không dùng chung tài khoản `default` có toàn quyền.
3. Hiểu cơ chế `AUTH username password`, `ACL SETUSER`, `ACL GETUSER`, `ACL LIST`, `ACL DRYRUN`, `ACL LOG` và cách bảo vệ đầu ra chứa dữ liệu nhạy cảm.
4. Hiểu cú pháp ACL `>password`, `<password`, `#SHA256`, `!SHA256`, `resetpass` và chế độ nhiều mật khẩu cùng tồn tại.
5. Lập kế hoạch **add → distribute → switch → verify → revoke** nhằm xoay credential không gián đoạn.
6. Phân biệt secret rotation bằng **hai password trên một user** và **versioned user** với quyền tương đương.
7. Cấu hình TLS server, trust CA, mutual TLS (mTLS), xác minh SAN/hostname và TLS cho replication/Cluster/Sentinel.
8. Thiết kế vòng đời chứng chỉ với thời hạn, cảnh báo, thời gian overlap và CA rollover.
9. Hiểu các rủi ro khi cấu hình chỉ một Redis primary, bỏ sót replica hoặc Sentinel đang có thể thành primary.
10. Cấu hình Java/Jedis hoặc Lettuce lấy secret từ nguồn quản lý phù hợp, thay connection pool sau rotation và test connection mới.
11. Nhận diện `NOAUTH`, `WRONGPASS`, `NOPERM`, TLS handshake failure và lỗi quyền sau failover.
12. Viết runbook thay secret, xử lý sự cố rò rỉ và kiểm thử rotation trên môi trường cô lập.

## 2. Threat model: bí mật nào cần bảo vệ?

Không phải mọi “password Redis” đều có cùng quyền hoặc tác động khi bị lộ.

| Thành phần | Dùng để làm gì? | Nơi sử dụng | Rủi ro khi lộ |
| --- | --- | --- | --- |
| **Ứng dụng Redis ACL user** | Đọc/ghi key của dịch vụ | Java service → Redis data node | Truy cập hoặc sửa dữ liệu trong phạm vi ACL |
| **Admin ACL user** | Quản lý users, cấu hình, failover | Operator/automation → Redis | Chiếm quyền server, chỉnh chính sách bảo mật |
| **Replication credential** | Replica xác thực vào primary | Replica → Primary | Lạm dụng protocol replication, lộ dữ liệu |
| **Sentinel monitor credential** | Sentinel giám sát và điều phối data nodes | Sentinel → Redis primary/replica | Điều phối topology, chiếm quyền control plane |
| **Sentinel mesh credential** | Sentinel nói chuyện với Sentinel khác | Sentinel ↔ Sentinel | Giả mạo hoặc thao túng control plane |
| **Sentinel discovery credential** | Ứng dụng tìm primary | Java → Sentinel | Đọc metadata, có thể gây rối nếu quyền quá rộng |
| **TLS private key** | Chứng minh danh tính endpoint TLS | Redis/Sentinel/client | Giả mạo endpoint nếu kẻ tấn công còn có chứng chỉ/chuỗi tin cậy phù hợp |
| **CA private key** | Ký chứng chỉ được các peer tin | Hệ thống PKI, không đặt trong Redis | Cấp chứng chỉ giả mạo hàng loạt |
| **CA trust bundle** | Tin các CA phát hành | Redis/Sentinel/Java | Nếu bị sửa, có thể chấp nhận CA độc hại |
| **Secret manager token/identity** | Lấy bí mật từ kho quản lý | Workload/operator | Lộ nhiều secret ngoài phạm vi một Redis |

### 2.1. Phân tách data plane và control plane

```mermaid
flowchart TB
    J["Java app"] -->|"Redis user + TLS"| P["Redis primary"]
    P -->|"Replication stream TLS"| R["Redis replica"]
    R -->|"Replica user + TLS"| P
    J -->|"Discovery user + TLS"| S1["Sentinel S1"]
    S1 -->|"Monitor user + TLS"| P
    S1 -->|"Monitor user + TLS"| R
    S1 <-->|"Mesh user + TLS"| S2["Sentinel S2"]
    V["Secret manager / PKI"] -.->|"Cấp secret/cert qua identity được phép"| J
    V -.->|"Cấp secret/cert"| S1
    V -.->|"Cấp secret/cert"| P
```

**Data plane** xử lý `GET`, `SET`, `HSET`, `XADD`...; **control plane** thực hiện discovery, replica sync, Sentinel failover và cấu hình. Nếu chỉ bảo vệ mật khẩu Java nhưng để Redis admin/Sentinel mở cho toàn mạng, hệ thống vẫn có điểm yếu nghiêm trọng.

### 2.2. Các đường rò rỉ phổ biến

- Password hardcode trong Java source, `application.yml`, test fixture hoặc Git history.
- Truyền password qua HTTP/plaintext Redis connection thay vì TLS.
- Truyền password trực tiếp trong shell argument rồi để lộ qua history/process listing.
- File `redis.conf`, `sentinel.conf`, ACL file hoặc backup quá rộng quyền đọc.
- Biến môi trường bị in vào crash dump, debug endpoint hoặc support bundle.
- Kubernetes Secret YAML bị đưa vào repository; **base64 không phải encryption**.
- Chứng chỉ private key bị đưa vào container image hoặc shared filesystem không bảo vệ.
- CI/CD logs, command traces, APM metadata hoặc `CLIENT LIST`/application logs chứa thông tin kết nối.
- Tài khoản `default` với `nopass +@all ~* &*` vẫn bật sau khi triển khai ACL.
- Token của secret manager cấp cho workload quá rộng: có quyền đọc bí mật của mọi service.

Một chính sách hữu ích phải hạn chế cả **khả năng lấy được secret** lẫn **những gì secret cho phép làm**.

## 3. Redis AUTH và ACL từ Redis 6

Redis ACL có thể tạo user theo tên, cấp quyền theo lệnh, key pattern và Pub/Sub channel pattern. Ứng dụng xác thực bằng:

```redis
AUTH app_orders <APP_ORDERS_SECRET>
```

Trong RESP3, client có thể dùng `HELLO 3 AUTH username password` khi hỗ trợ. Phần lớn Redis Java client có tùy chọn username/password trong cấu hình kết nối; **không cần tự gửi chuỗi `AUTH` cho mỗi thao tác `GET`**.

### 3.1. Nguyên tắc cấp quyền tối thiểu

Một service chỉ cần đọc/ghi key `orders:*`, không nên được cấp:

```text
user app_orders on nopass ~* &* +@all
```

Thay vào đó, mô hình ACL (minh họa, tạo trong Redis test bằng kết nối quản trị):

```redis
ACL SETUSER app_orders reset on >APP_ORDERS_SECRET ~orders:* resetchannels -@all +get +set +del +expire
```

Giải thích:

- `reset` xóa toàn bộ quy tắc cũ rồi xây lại — **rủi ro nếu đang sửa user production có connection sống**.
- `on` bật user; `>...` thêm password để server lưu dưới dạng SHA-256 hash.
- `~orders:*` chỉ cho phép key khớp namespace, **không phải lọc dữ liệu theo trường JSON**.
- `resetchannels` không cho user dùng Pub/Sub channels.
- `-@all` chặn mọi command ban đầu; `+get +set +del +expire` cho đúng những lệnh được duyệt.

Nếu chỉ cần read-only:

```redis
ACL SETUSER app_orders_ro reset on >READ_ONLY_SECRET ~orders:* resetchannels -@all +get +mget +exists +ttl
```

Đây là mẫu đơn giản; lệnh `MGET` có thể liên quan nhiều key nên phải kiểm tra **tất cả keys** trong namespace, cũng như cùng-slot constraint của Redis Cluster. Lệnh thực tế cần cấp cho một thư viện Java còn phụ thuộc client handshake, health check, transaction/pipeline và phiên bản.

### 3.2. Cẩn thận với dấu `>` và `<` ở shell

Trong cửa sổ **redis-cli tương tác**, quy tắc ACL `>PASSWORD` là một argument. Nếu sao chép trực tiếp:

```bash
redis-cli ACL SETUSER app_orders >APP_ORDERS_SECRET
```

vào shell, ký tự `>` có thể bị shell hiểu thành **chuyển hướng output**, không gửi đúng password rule cho Redis. Không dùng cách này. Hãy sử dụng một cơ chế quản trị hỗ trợ truyền argument an toàn và che secret, tránh để secret xuất hiện trong shell history hoặc danh sách process.

### 3.3. Không dùng cùng user cho toàn bộ vai trò

Tách các user theo mục đích, ví dụ:

| Redis ACL user | Nơi dùng | Quyền |
| --- | --- | --- |
| `app_orders` | Java orders service | `~orders:*` và commands cần thiết |
| `app_cache_read` | Query service | Chỉ read keys `~cache:*` |
| `redis_replica` | Replica | `+psync +replconf +ping` theo phiên bản/config |
| `redis_sentinel_monitor` | Sentinels | Lệnh monitor/failover tối thiểu, channel hello |
| `redis_ops_admin` | Quản trị được kiểm soát | Lệnh ACL/CONFIG cần thiết; giới hạn người dùng và mạng |

**Người vận hành không nên dùng credential app** để chạy `ACL SETUSER`, và application không nên được cấp `+config`, `+acl`, `+debug`, `+module` chỉ vì tiện khi debugging.

## 4. Hiểu các quy tắc mật khẩu của ACL

Redis cho phép một user có **nhiều password cùng hợp lệ**, tạo cơ chế rất hữu ích cho rotation. Cần hiểu chính xác cú pháp trước khi dùng.

| Quy tắc | Tác dụng |
| --- | --- |
| `>plaintext` | Thêm plaintext password vào danh sách password hợp lệ; Redis lưu hash của nó |
| `<plaintext` | Loại một plaintext password khỏi danh sách hợp lệ |
| `#SHA256_HEX` | Thêm hash SHA-256 đã tính sẵn |
| `!SHA256_HEX` | Loại hash SHA-256 tương ứng |
| `resetpass` | Xóa tất cả passwords, bỏ trạng thái `nopass` |
| `nopass` | Cho user đăng nhập không cần password: **nguy hiểm với dữ liệu nhạy cảm** |
| `on`/`off` | Bật/tắt user để đăng nhập; tắt user không nhất thiết ngắt connection đã xác thực |
| `reset` | Reset toàn bộ quyền, patterns, password và trạng thái; **không phải chỉ đổi password** |

### 4.1. Redis lưu hash nhưng mật khẩu vẫn là shared secret

Khi thêm bằng `>plaintext`, Redis lưu hash SHA-256 và có thể hiển thị hash trong `ACL GETUSER`/`ACL LIST`. **Không nhầm “server không lưu plaintext” với “không cần bảo vệ kết nối AUTH”**. Bất kỳ client nào biết plaintext vẫn có thể đăng nhập nếu user còn quyền.

Hash SHA-256 mà Redis dùng ở đây là verifier cho secret có độ entropy cao, **không phải password hashing chậm dành cho mật khẩu con người**. Do đó cần dùng **random token đủ dài**, không dùng mật khẩu ngắn dễ đoán chỉ vì “Redis đã hash rồi”.

### 4.2. ACL SETUSER là lệnh bổ sung quy tắc

Giả sử user đã có quyền `+get` và pattern `~orders:*`; lệnh:

```redis
ACL SETUSER app_orders >NEW_SECRET
```

chỉ **thêm password**, không xóa password cũ và không reset command/key patterns. Điều này cho phép chuyển dần client sang secret mới.

Nếu dùng:

```redis
ACL SETUSER app_orders resetpass >NEW_SECRET
```

password cũ bị hủy **ngay lập tức**, không có khoảng overlap; các client mới/reconnect bằng secret cũ sẽ không đăng nhập được. Đó là thao tác phù hợp ở **thu hồi khẩn cấp sau compromise** hoặc cuối rollout đã được duyệt, **không phải bước đầu tiên** của zero-downtime rotation.

### 4.3. User off không tự “kick” toàn bộ client

Theo Redis, `ACL SETUSER some_user off` khiến đăng nhập mới thất bại, nhưng **các connections đã xác thực trước đó có thể tiếp tục hoạt động**. `ACL DELUSER` ngắt các connections đã xác thực với user bị xóa; người vận hành cũng có thể dùng `CLIENT KILL USER user` với đánh giá tác động.

Vì vậy không thể khẳng định “đổi password xong là mọi kết nối dùng secret cũ đều mất quyền ngay”. Nếu đang xử lý rò rỉ, phải có kế hoạch **thu hồi credential** *và* **đóng những connections không còn đáng tin**, đồng thời khôi phục ứng dụng hợp lệ.

### 4.4. Redis 6/7/8 và managed service

Trên Redis OSS có thể dùng các quy tắc nêu trên. Một số dịch vụ Redis managed giới hạn subcommands và cách quản lý user/password; ví dụ Redis Software có API/UI riêng, không cho phép `ACL SETUSER` qua data endpoint theo cùng cơ chế OSS. Hãy kiểm tra chính xác **sản phẩm Redis nào và phiên bản nào** trước khi áp runbook.

## 5. Thiết kế vòng đời của một secret

Một secret không phải chỉ có hai trạng thái “đã tạo” và “đã thay”. Hãy quản lý như một đối tượng có vòng đời:

```mermaid
flowchart LR
    A["Generate random secret"] --> B["Store in secret manager"]
    B --> C["Provision to server"]
    C --> D["Deploy client / validate new connection"]
    D --> E["Monitor adoption"]
    E --> F["Revoke old secret"]
    F --> G["Audit and close rotation"]
    E -->|"Failure"| H["Rollback / controlled recovery"]
    H --> D
```

### 5.1. Generate: cần entropy và nguồn ngẫu nhiên an toàn

Một Redis application secret nên là **chuỗi ngẫu nhiên sinh từ CSPRNG**, đủ dài để chống đoán qua mạng hoặc rò rỉ hash. Redis OSS cung cấp:

```redis
ACL GENPASS 256
```

Lệnh tạo password ngẫu nhiên với entropy được yêu cầu (mặc định 256 bit nếu không truyền số). Output là **secret**, không phải số liệu vô hại; nếu chạy ở phiên quản trị, không copy vào tickets/log công khai. Có thể dùng secret manager/KMS hoặc nguồn CSPRNG đã được tổ chức phê duyệt thay vì sinh từ Redis.

**Không sinh** bằng timestamp, hostname, email người dùng, số random yếu, hoặc lấy lại password từ một test environment để dùng production.

### 5.2. Store: phân quyền theo workload identity

Một secret record nên có metadata:

| Trường | Ví dụ minh họa |
| --- | --- |
| Secret ID | `/prod/orders/redis/app-credential` |
| Owner | Team Orders + SRE |
| Scope | Redis Cluster production, keys `orders:*` |
| Consumer | Java orders application |
| Rotation version | `v17` |
| Creation time | Thời điểm phát hành đã kiểm toán |
| Expiration policy | Theo tiêu chuẩn tổ chức và lịch sự kiện |
| Rollback version | Version cũ chỉ được giữ trong overlap được kiểm soát |
| Review | Người phê duyệt và bằng chứng kiểm tra quyền |

Secret manager có thể là Vault, một cloud secrets service hoặc nền tảng nội bộ tương đương. Quan trọng không phải tên sản phẩm mà là **identity + policy + audit + versioning + rotation**.

### 5.3. Distribute: tránh copy secret qua nhiều kênh

Cấp secret cho workload bằng một cơ chế giới hạn theo identity, chẳng hạn:

- Process có workload identity được phép lấy đúng một nhóm secret.
- Kubernetes ServiceAccount và workload identity, với RBAC/secret store integration.
- File mount chỉ đọc có quyền hạn phù hợp cho service account.
- Java runtime lấy secret qua plugin/provider được kiểm soát.

Không gửi plaintext vào group chat, email không được bảo vệ, ticket công khai hoặc build artifact. Nếu bắt buộc dùng environment variables, phải hiểu environment có thể lộ qua debug tooling, process introspection hoặc log của môi trường chạy.

### 5.4. Use: bảo vệ cả lúc secret đang dùng

- Chỉ kết nối Redis/Sentinel qua mạng tin cậy, ưu tiên TLS.
- Không log connection URI có username/password.
- Giới hạn debug dumps, heap dumps, support bundles và quyền truy cập vào `/proc`.
- Không đưa secret vào metric labels hoặc traces.
- Không cho mọi component trong một pod đọc file secret nếu không cần.
- Mỗi microservice dùng account khác; không dùng một redis-admin password cho toàn bộ app.

### 5.5. Revoke: thu hồi tại mọi nơi và dọn dấu vết

Một rotation hoàn tất khi:

1. Redis/server không còn chấp nhận **credential cũ** cho đăng nhập mới.
2. Những connection cũ không còn đáng tin đã được xử lý theo chính sách.
3. Secret manager version cũ bị thu hồi/vô hiệu hóa phù hợp.
4. Deployment và CI/CD không còn tham chiếu secret cũ.
5. Kịch bản restart, reconnect, failover đều dùng version mới.
6. Có bằng chứng audit về thay đổi, xác minh và người phê duyệt.

Nếu password cũ vẫn có thể dùng từ một replica khác, rotation **chưa hoàn tất** dù client đã chạy được với password mới trên primary.

## 6. Luân chuyển mật khẩu không gián đoạn: hai password trên một ACL user

Đây là mô hình cơ bản khi Redis OSS hỗ trợ nhiều password trên một user và bạn không muốn đổi username đang dùng trong Java.

### 6.1. Tình huống

Ứng dụng `orders-service` đăng nhập Redis bằng:

```text
username = app_orders
password = OLD_SECRET
```

Mục tiêu: mọi instance chuyển sang `NEW_SECRET` **mà không đóng băng mọi request đồng thời**.

### 6.2. Bước 0 — Tiền điều kiện

- Có user quản trị riêng và đường truy cập khẩn cấp hợp lệ.
- Biết rõ các Redis **primary + replicas + nodes có thể promote**.
- Biết cách ACL được lưu bền: `aclfile`, inline `user` configuration, management API hoặc managed service.
- Secret mới đã được tạo trong kho quản lý, không hardcode.
- Có metrics để kiểm tra auth errors, timeouts, Redis clients và business requests.
- Có cơ chế triển khai lại Java/reinitialize connection pool.

### 6.3. Bước 1 — Thêm mật khẩu mới trước khi bỏ mật khẩu cũ

Trong **redis-cli tương tác tại môi trường thử nghiệm** hoặc qua API quản trị truyền arguments an toàn:

```redis
ACL SETUSER app_orders >NEW_SECRET
```

Vì `ACL SETUSER` cộng dồn rule, cả `OLD_SECRET` và `NEW_SECRET` đang hợp lệ nếu cả hai đã có trên user. Không thay đổi pattern/key commands ở bước này.

**Redis Cluster:** ACL là cấu hình của từng Redis process; phải provision thay đổi cho **tất cả node mà app có thể kết nối**, không tự suy rằng tạo user trên một primary sẽ đồng bộ sang các node khác. **Sentinel:** khi replica có thể thành primary, cũng phải có user và password mới trên replica trước khi client chuyển.

### 6.4. Bước 2 — Thử đăng nhập mới, không chỉ dùng connection đang mở

Tạo **connection mới** từ một client thử nghiệm đã có TLS/CA/username và secret mới:

```bash
redis-cli --tls \
  --cacert /secure/redis-ca.crt \
  --user app_orders --askpass \
  -h redis-primary.internal -p 6379 PING
```

Nhập secret mới tại prompt an toàn. Nếu server yêu cầu mTLS, bổ sung `--cert` và `--key` hợp lệ. Xác minh một lệnh **được phép** trên namespace test, đồng thời thử một lệnh **bị cấm** để phát hiện cấp quyền quá rộng.

Một `PING` qua connection đang sống từ trước **không chứng minh credential mới có thể AUTH**, vì session cũ đã được xác thực.

### 6.5. Bước 3 — Chuyển ứng dụng sang secret version mới

- Secret manager đánh dấu version mới là bản active cho workload.
- Cập nhật deployment/secret mount hoặc tạo client config mới.
- Recreate/reconnect **các connections trong pool** để chúng AUTH bằng password mới.
- Canary rollout, rồi tăng tỷ lệ instance; theo dõi Redis error `WRONGPASS`/`NOPERM`, app P99 và failed requests.
- Test reconnect sau network drop, failover và restart container.

Không mặc định **một connection pool đang hoạt động sẽ tự cập nhật mật khẩu** chỉ vì môi trường hoặc file mount đã thay đổi.

### 6.6. Bước 4 — Xác nhận không còn consumer cần password cũ

Thời gian overlap nên có giới hạn và quan sát được. Đừng chỉ kiểm tra application deployment hiện tại; cần xét:

- Worker nền, cron jobs, Lambda/serverless instances.
- Client đọc từ replicas.
- Các site dự phòng đang idle.
- Công cụ vận hành và test canary.
- Dịch vụ không hoạt động thường xuyên nhưng sẽ reconnect khi có sự cố.

Nếu chưa chắc có thể thu hồi, tạo danh sách consumer còn dùng credential cũ và làm chủ tác động trước khi rút.

### 6.7. Bước 5 — Loại credential cũ

Trong môi trường quản trị đã được phép, Redis ACL cung cấp:

```redis
ACL SETUSER app_orders <OLD_SECRET
```

Cú pháp `<...` xóa password plaintext tương ứng. Lưu ý: **đây là quy tắc ACL**, không phải toán tử so sánh hoặc shell redirect; thực hiện qua client/API truyền argument đúng.

Thay vì truyền lại plaintext của secret cũ, người quản trị có thể dùng `!<SHA256_HEX>` để xóa hash đã biết theo quy trình được phê duyệt. Không xuất hash vào ticket không bảo vệ: nó là vật liệu xác minh credential và cần được xử lý cẩn thận.

Sau bước này, connection **mới** dùng `OLD_SECRET` phải bị từ chối. Tuy nhiên **connection cũ đã xác thực trước đó có thể tiếp tục hoạt động**; nếu rủi ro an ninh cao, cần kế hoạch ngắt/restart các connection chưa đáng tin.

### 6.8. Bước 6 — Lưu bền và xác minh

Đọc:

```redis
ACL GETUSER app_orders
ACL LOG 10
```

Kiểm tra hash list/password count và user permissions, **không trích xuất toàn bộ hash list ra log công khai**. Thực hiện cơ chế save ACL phù hợp (`ACL SAVE` với external `aclfile`, hoặc quản lý lại cấu hình theo nguồn triển khai).

Test trên **mọi Redis node** và sau các trường hợp failover/restart. Cuối cùng đóng incident/change record với timestamp, scope, kết quả kiểm thử, mật khẩu cũ đã được thu hồi và thời điểm hết hiệu lực.

### 6.9. Có cần kill connections ngay sau bước 5?

Nếu mục tiêu chỉ là **rotation định kỳ** và các client đáng tin đã được chuyển, có thể quản lý vòng đời connection cũ theo rollout/pool restart. Nếu mục tiêu là **response to compromise**, connection đã xác thực bằng secret cũ có thể là attacker session; việc chỉ xóa password chưa đủ. Trong trường hợp đó cân nhắc ngắt connections theo user, IP, client name hoặc process, nhưng hiểu **`CLIENT KILL USER app_orders` sẽ ngắt cả client mới đang dùng cùng username**. Cần phối hợp rollback và business SLA.

## 7. Luân chuyển bằng versioned users: thay cả username

Khi cần **thu hồi toàn bộ connections của user cũ** mà ít ảnh hưởng user mới, một chiến lược tốt là tạo account version mới:

```text
app_orders_v17  -> OLD_SECRET
app_orders_v18  -> NEW_SECRET
```

### 7.1. Tạo user mới với cùng quyền đã được duyệt

```redis
ACL SETUSER app_orders_v18 reset on >NEW_SECRET ~orders:* resetchannels -@all +get +set +del +expire
```

Không dùng `+@all` chỉ để tránh việc đối chiếu quyền. Cần so sánh ACL cũ và policy mới bằng danh sách command/namespace được duyệt, kiểm thử đọc/ghi key thật trong **môi trường test**, rồi deploy v18.

### 7.2. Chuyển dần

1. Cấp v18 trên toàn topology.
2. Verify login mới qua TLS, key restrictions và client reconnect.
3. Triển khai Java v18 theo canary/rolling update.
4. Theo dõi v17 consumers và xác minh không còn client cần v17.
5. Thu hồi user v17.

Trong Redis OSS:

```redis
ACL SETUSER app_orders_v17 off
```

sẽ chặn AUTH mới nhưng **không tự ngắt tất cả connections cũ**. Khi đủ điều kiện và có quyền:

```redis
ACL DELUSER app_orders_v17
```

Theo hành vi Redis, xóa user khiến connections đang xác thực với user đó bị ngắt. Đây là thay đổi gây tác động, nên thực hiện sau khi đã xác minh v18 hoàn chỉnh.

### 7.3. So sánh hai chiến lược

| Tiêu chí | Một user, hai password overlap | Versioned users |
| --- | --- | --- |
| Username client phải đổi | Không | Có |
| Rollout nhiều phiên bản app | Dễ | Dễ nếu client config linh hoạt |
| Phân biệt connection v17/v18 qua ACL user | Khó | Rõ ràng |
| Thu hồi connection của bản cũ | Có thể tác động cả user mới | Có thể ngắt riêng user cũ |
| Đổi quyền cùng lúc | Không nên | Có thể tạo quyền mới đã review |
| Tương thích managed Redis | Phụ thuộc hỗ trợ nhiều password | Phụ thuộc API tạo/xóa users |
| Rủi ro | Còn session cũ với cùng username | Config/user sprawl nếu quên dọn |

**Quyết định:** nếu mục tiêu rotation định kỳ, ít thay đổi app, multiple-password mode có thể phù hợp. Nếu cần phân tách audit và thu hồi mạnh, versioned user thường dễ kiểm soát hơn. Cả hai vẫn đòi hỏi **server-side provision trước khi client-side switch**.

## 8. ACL persistence và nhất quán sau restart

Một lỗi khó phát hiện là Redis nhận `ACL SETUSER` thành công, nhưng sau restart cấu hình quay lại trạng thái cũ. Vì ACL user có thể được khai báo trong file cấu hình hoặc trong **external ACL file**, cần xác định đâu là **source of truth**.

### 8.1. External ACL file

Ví dụ:

```conf
aclfile /secure/redis/users.acl
```

Trong mode có `aclfile`, sau khi cập nhật bằng `ACL SETUSER` và kiểm chứng, dùng quy trình `ACL SAVE` để lưu quyền hiện hành xuống ACL file khi được phép. `ACL LOAD` tải nội dung file, nhưng cần hiểu **nó có thể thay thế trạng thái ACL đang chạy**; không dùng để thử tùy tiện trên production.

```redis
ACL SAVE
```

Không cho ứng dụng bình thường có quyền `ACL SAVE` hoặc `ACL LOAD`. File chứa user definitions và password hashes cần quyền đọc/ghi theo least privilege và backup hợp lệ.

### 8.2. User rules inline trong redis.conf

Một số deployment dùng `user` directives trong `redis.conf` hoặc công cụ quản lý cấu hình. Cơ chế lưu bền phụ thuộc startup config và chính sách `CONFIG REWRITE` của bản Redis. **Không coi `ACL SAVE` là phương án chung khi không có aclfile**, và không sửa file cấu hình bằng cách không kiểm soát rồi ghi đè runtime changes.

Nếu hệ thống dùng IaC/GitOps, sau rotation:

- Cập nhật nguồn config hoặc secret reference được quản lý, **không commit plaintext**.
- Kiểm tra restart một replica/canary node có giữ user đúng.
- Sau failover kiểm tra client vẫn đăng nhập được vào primary mới.
- Giữ audit trail giữa version secret manager và trạng thái ACL đang chạy.

### 8.3. Không mặc định ACL được nhân bản qua Redis replication

Replication truyền dữ liệu/commands cần thiết cho dataset, **không phải cơ chế triển khai user/secret đồng nhất toàn bộ Redis topology**. Hãy provision ACL trên từng node theo công cụ quản lý, và kiểm tra từng candidate primary.

Một vòng rotation chỉ đổi ACL trên P nhưng quên R có thể trông khỏe cho tới lúc R được promote và ứng dụng đột nhiên nhận `WRONGPASS` hoặc `NOPERM`.

## 9. TLS: chứng thư máy chủ, private key và CA trust

Redis hỗ trợ TLS từ Redis 6 khi bản build hỗ trợ. TLS giúp mã hóa và xác thực các kết nối Redis client/data, replication, Cluster bus và Sentinel tùy cấu hình.

### 9.1. Cấu hình TLS server

Một Redis data node test có thể được cấu hình:

```conf
port 0
tls-port 6379
tls-cert-file /secure/redis/tls/server.crt
tls-key-file /secure/redis/tls/server.key
tls-ca-cert-file /secure/redis/tls/trusted-ca-bundle.crt
tls-auth-clients yes
```

| Chỉ thị | Ý nghĩa |
| --- | --- |
| `port 0` | Tắt listener plaintext |
| `tls-port 6379` | Mở listener TLS trên cổng được chọn |
| `tls-cert-file` | Certificate của server |
| `tls-key-file` | Private key tương ứng certificate |
| `tls-ca-cert-file` | CA bundle dùng xác minh peer |
| `tls-auth-clients yes` | Yêu cầu xác thực chứng chỉ client (mTLS) |

Khi cấu hình `port 6379` **và** `tls-port 6380` cùng hoạt động, Redis vẫn có listener **plaintext** trên 6379. Việc “TLS đã bật” không có nghĩa tất cả traffic đều đi qua TLS. Nếu mục tiêu là TLS-only, phải kiểm tra listener, firewall và route thực tế.

### 9.2. CA không phải server certificate

Một hệ PKI gồm:

```text
CA certificate + CA private key  -> ký leaf certificates
Redis server certificate + private key -> Redis chứng minh danh tính
Java client certificate + private key -> Java chứng minh danh tính khi mTLS
CA trust bundle -> Java/Redis xác minh peer
```

**CA private key tuyệt đối không cần nằm trên Redis server hoặc Java pod** để xử lý yêu cầu bình thường. Nó phải được giữ trong hệ thống PKI/HSM được bảo vệ, với quyền ký được kiểm soát và kiểm toán.

### 9.3. SAN/hostname verification

Giả sử Java kết nối `redis-primary.internal`. Certificate của Redis phải có SAN thích hợp, ví dụ:

```text
subjectAltName = DNS:redis-primary.internal
```

Nếu Sentinel sau failover trả `10.20.0.12` nhưng certificate của promoted replica chỉ có `DNS:redis-replica-2.internal`, client kiểm tra identity đúng sẽ từ chối handshake khi dùng IP không có IP SAN tương ứng.

Giải pháp:

- Cấp certificate có SAN phù hợp cho các tên/địa chỉ thực được client sử dụng.
- Thiết kế Redis/Sentinel announce hostname và DNS ổn định khi client hỗ trợ.
- Kiểm thử **primary mới sau failover**.

Không “sửa” bằng cách tắt kiểm tra hostname hoặc dùng trust-all certificate verifier trên production.

### 9.4. mTLS và Redis ACL là hai tầng riêng

Khi `tls-auth-clients yes`, Redis mặc định yêu cầu certificate client được CA tin cậy xác thực. Sau TLS handshake, ứng dụng **vẫn phải AUTH Redis** theo chính sách ACL.

| TLS | Redis ACL | Kết quả |
| --- | --- | --- |
| Không xác minh được certificate | Chưa tới ACL | TLS handshake lỗi |
| TLS thành công | Sai username/password | `WRONGPASS` hoặc `NOAUTH` |
| TLS thành công | Auth đúng nhưng thiếu quyền `GET`/key | `NOPERM` |
| TLS thành công | User và lệnh/key được cấp | Thao tác được xử lý theo điều kiện server |

`tls-auth-clients no` bỏ yêu cầu client certificate, **không vô hiệu hóa ACL**. Chỉ dùng khi tổ chức chấp nhận một kịch bản TLS server-auth-only và vẫn có cơ chế authentication/network policy phù hợp.

## 10. Quy trình cấp và lưu giữ chứng thư an toàn

Certificate rotation có thể fail vì lỗi PKI nhiều hơn lỗi Redis. Một certificate đúng phải có:

- **SAN** phù hợp hostname/IP dùng thực tế.
- **Thời hạn hiệu lực**: không hết hạn, không bắt đầu trong tương lai do lệch đồng hồ.
- **Chữ ký và chuỗi intermediate CA** hợp lệ.
- **Key Usage / Extended Key Usage (EKU)** phù hợp server/client TLS.
- **Private key** khớp certificate và có thuật toán/kích cỡ khóa phù hợp chuẩn tổ chức.
- **Trust bundle** trên peer chứa CA phù hợp.
- Quy trình tự động cấp lại và cảnh báo trước expiry.

### 10.1. Đề xuất cấu trúc file

```text
/secure/redis/tls/
  server.crt            # public cert + chain cần thiết
  server.key            # private key - chỉ Redis service account đọc
  trusted-ca-bundle.crt # public CA certificates
```

File `server.key` nên được quản lý bằng secret volume/mount với quyền tối thiểu, chẳng hạn Unix permission `0600` cho user chạy Redis khi phù hợp. File config chứa credential như `redis.conf`/`sentinel.conf` hoặc `users.acl` cũng không được world-readable.

**Không đưa private key vào image Docker, Git repository, artifact CI, backup không mã hóa hoặc support bundle**. Khi volume dùng Kubernetes Secret, phải bảo vệ quyền RBAC, encryption at rest, namespace isolation và quyền mount; base64 encoding tự nó không bảo vệ nội dung.

### 10.2. Không tự tạo CA tự ký cho production chỉ vì tiện

Trong lab, một CA tự ký có thể giúp học TLS. Với production, phải có:

- PKI được quản lý bởi tổ chức/provider.
- Quy trình duyệt phát hành/thu hồi certificate.
- CA trust distribution và log audit.
- Sự phân tách quyền cấp cert và quyền truy cập workload.
- Kế hoạch cứu hộ khi CA bị compromise.

Không dùng một certificate và private key chung cho **tất cả** Redis nodes/Java services nếu điều đó vi phạm nguyên tắc danh tính riêng; sự cố lộ key của một node không nên bắt mọi node chịu cùng rủi ro.

### 10.3. Certificate của server và certificate của client

Trong mTLS:

- Redis server cần certificate để client xác thực danh tính server.
- Java/replica/Sentinel có thể cần certificate client được server tin tưởng.
- Tên DNS/SAN được kiểm tra ở vai trò **server** theo endpoint được truy cập.
- Việc dùng cùng keypair cho cả server và client tùy chính sách EKU/PKI; không tự mặc định mọi certificate có thể dùng hai chiều.

Ví dụ Redis replica kết nối primary qua TLS cần `tls-replication yes` và bộ certificate/CA phù hợp khi primary yêu cầu mTLS. Nếu chỉ cấp cert cho primary mà quên replica, việc rotate TLS có thể làm replication ngừng.

## 11. TLS cho replication, Sentinel và Redis Cluster

Ứng dụng không phải peer duy nhất. TLS phải được cấu hình theo từng đường truyền.

### 11.1. Replication

Trong cấu hình replica:

```conf
replicaof redis-primary.internal 6379
masteruser redis_replica
masterauth <REPLICA_SECRET>
tls-replication yes
```

`tls-replication yes` giúp replica dùng TLS cho outbound replication connection; vẫn cần certificate/trust phù hợp nếu Redis data node có mTLS. `masteruser`/`masterauth` là **Redis ACL credential của replication**, không phải TLS private key.

### 11.2. Redis Cluster

Với Redis Cluster dùng TLS, cấu hình cần xét:

```conf
tls-cluster yes
```

`tls-cluster yes` áp TLS cho Cluster bus và các kết nối cross-node phù hợp. Ngoài data port, Cluster còn có **bus port**, địa chỉ announce và routing cần kiểm tra. Một Cluster có Java → Redis TLS nhưng bus inter-node plaintext hoặc không kết nối được do sai CA/cert sẽ không đáp ứng mục tiêu bảo vệ đồng bộ.

### 11.3. Sentinel

Sentinel thừa hưởng nhiều tham số TLS/network của Redis. Trong TLS deployment, cấu hình cần bao gồm:

```conf
port 0
tls-port 26379
tls-cert-file /secure/sentinel/tls/sentinel.crt
tls-key-file /secure/sentinel/tls/sentinel.key
tls-ca-cert-file /secure/sentinel/tls/trusted-ca-bundle.crt
tls-auth-clients yes
tls-replication yes
```

Trong tài liệu Redis, `tls-replication` còn quyết định Sentinel sử dụng TLS khi kết nối tới Redis monitored nodes và khi giao tiếp với Sentinel peers. Cần kiểm tra khả năng phiên bản, tên host được công bố và TLS identity của cả ba nhóm endpoint.

### 11.4. Ma trận phải PASS trước khi thay cert

| Kết nối | Username/secret | TLS identity phải khớp |
| --- | --- | --- |
| Java → Redis primary | App data ACL user | Primary hiện tại, và node có thể promote |
| Java → Sentinel | Sentinel discovery user | Từng Sentinel endpoint client có thể hỏi |
| Sentinel → Redis | Monitor ACL user | Redis primary + replica |
| Sentinel ↔ Sentinel | Mesh ACL user | Mọi Sentinel peer |
| Replica → Primary | Replication ACL user | Primary hiện tại và sau failover |
| Cluster node ↔ Cluster node | Cluster bus/network trust | Mọi node giao tiếp trong cluster |

Đổi cert của một node không thể được xem là xong chỉ vì `redis-cli PING` từ máy vận hành thành công; cần kiểm thử **mọi luồng đúng vai trò**.

## 12. Luân chuyển chứng thư cùng CA: thay leaf certificate

Trường hợp đơn giản nhất: CA không đổi, chỉ gia hạn leaf certificate/private key của một Redis/Sentinel endpoint.

### 12.1. Chuẩn bị

1. Sinh **private key mới** trong hệ thống PKI được phép; không gửi private key qua email.
2. Cấp certificate mới có SAN phù hợp tên DNS/IP hiện tại, thời hạn và EKU.
3. Phân phối certificate, chain và key mới tới secret volume/file protected.
4. Kiểm tra Redis server/client có thể sử dụng thuật toán/key/certificate đó.
5. Ghi lại ngày expiry certificate cũ/mới và rollback plan.

### 12.2. Triển khai theo pha

```mermaid
flowchart LR
    A["Issue new leaf cert"] --> B["Install new file/cert version"]
    B --> C["Reload / rolling restart theo phiên bản"]
    C --> D["Test new TLS connections"]
    D --> E["Test app and replication"]
    E --> F["Canary failover / validate peer roles"]
    F --> G["Revoke old leaf when safe"]
```

Hành vi **reload certificate tại runtime** phụ thuộc Redis version, cơ chế vận hành và configuration provider. Có deployment cần rolling restart; một số tùy chọn TLS có thể cập nhật bằng cách quản trị được hỗ trợ. **Không mặc định ghi đè file certificate sẽ khiến mọi connection đang sống tự đổi cert ngay**. Luôn đọc hướng dẫn phiên bản/server manager và đo bằng **new TLS handshake** sau thay đổi.

### 12.3. Chú ý connection reuse

TLS đã bắt tay thành công trên một connection cũ không chứng minh leaf certificate mới đang được server trình bày. Để kiểm tra rotation:

- Mở connection **mới** tới endpoint thực.
- Bật hostname verification và CA trust.
- Xác nhận certificate mới có serial/fingerprint và expiry mong đợi.
- Thử Redis AUTH/ACL với user đúng.
- Thử traffic và failover path tương ứng.

Không cần log private key hoặc plaintext password để chứng minh rotation thành công.

## 13. Luân chuyển CA: khó hơn thay leaf certificate

**CA rotation** ảnh hưởng cả **bên cấp certificate** lẫn **bên tin certificate**. Nếu thay CA trên server trước khi Java/replicas/Sentinels tin CA mới, các connection mới có thể đồng loạt handshake failure.

### 13.1. Quy trình hai CA chồng lấn

```text
T0: Peers trust CA_OLD; leaf certs được ký bởi CA_OLD.
T1: Phân phối trust bundle {CA_OLD, CA_NEW} tới mọi peer.
T2: Xác minh các peer vẫn kết nối bình thường với cert cũ.
T3: Cấp leaf cert mới ký bởi CA_NEW.
T4: Rotate leaf cert từng node, mở connection mới kiểm tra.
T5: Sau khi không còn endpoint dùng CA_OLD,
    rút CA_OLD khỏi trust bundles theo kế hoạch.
T6: Kiểm tra lại sau restart/failover và kết thúc overlap.
```

### 13.2. Tại sao phải trust CA mới trước?

CA trust là danh sách các nguồn mà client công nhận. Nếu server chuyển sang certificate ký bởi CA mới nhưng client vẫn chỉ tin CA cũ, TLS handshake từ client tới server sẽ thất bại **trước khi Redis nhận `AUTH`**. Chẩn đoán lúc đó cần nhìn TLS, không tăng quyền Redis ACL.

### 13.3. CA compromise là trường hợp khác rotation định kỳ

Nếu **CA private key bị xâm phạm**, tiếp tục tin CA cũ có thể là rủi ro nghiêm trọng. Quy trình emergency rollover có thể cần rút trust sớm hơn, cấp lại cert hàng loạt và chấp nhận tác động SLA có kiểm soát.

Không cố đảm bảo zero-downtime bằng cách duy trì trust cho một CA bị compromise vô thời hạn. Quyết định thuộc incident commander/security owner, dựa trên phạm vi xâm nhập và rủi ro.

### 13.4. Certificate pinning và rollover

Ứng dụng dùng certificate/public-key pinning cứng sẽ khó đổi leaf cert hoặc CA hơn. Nếu tổ chức chọn pinning, phải thiết kế **backup pins, thời gian overlap và cơ chế rotate**. Với nhiều dịch vụ nội bộ, quản lý truststore CA/hostname validation có thể vận hành bền vững hơn việc hardcode fingerprint của một leaf cert trong Java.

## 14. Xác minh TLS bằng redis-cli và công cụ PKI

Trong **môi trường test hoặc production được cấp quyền**, dùng CLI với CA trust và user password được cung cấp tại prompt:

```bash
redis-cli --tls \
  --cacert /secure/ca-bundle.crt \
  --cert /secure/client.crt \
  --key /secure/client.key \
  --user app_orders --askpass \
  -h redis-primary.internal -p 6379 PING
```

Ví dụ sử dụng mTLS; nếu chính sách server không yêu cầu client certificate, hai flag `--cert` và `--key` có thể không cần. `--askpass` giúp tránh password trong argument hiển thị trực tiếp.

Để kiểm tra SAN, expiry và chain certificate được cấp phát, nhóm PKI có thể sử dụng `openssl x509`/`openssl verify` theo quy trình riêng. Không cần in private key. Để kiểm tra server thực sự trình bày certificate mới, phải thực hiện handshake tới endpoint DNS/port thực, không chỉ đọc file mới đặt trên disk.

### 14.1. Sự khác biệt quan trọng khi gặp lỗi

| Dấu hiệu | Lỗi ở lớp nào? | Hướng kiểm tra |
| --- | --- | --- |
| `certificate verify failed` | TLS CA/chain | Trust bundle, chain, expiry |
| `hostname mismatch` | TLS identity | SAN, DNS, Sentinel announce, IP |
| `handshake failure` | TLS version/cipher/mTLS | Client cert/key, EKU, server TLS settings |
| `NOAUTH` | Redis application auth | Có gửi username/password chưa |
| `WRONGPASS` | ACL auth | Sai secret/user hoặc user off |
| `NOPERM` | ACL authorization | Key/command/channel permission |
| `READONLY` sau promote | Routing/role | Sentinel/Cluster discovery, endpoint mới |
| `NOREPLICAS` | Replication health gate | Minimum replicas/ACK lag, không phải password đơn thuần |

Một lỗi TLS **không nên được sửa bằng cách tắt ACL**, và một lỗi `NOPERM` **không nên được sửa bằng cách bỏ TLS verification**.

## 15. Rotation replication credential: primary và replica đổi vai trò

Một replica kết nối primary bằng:

```conf
masteruser redis_replica
masterauth <REPLICA_SECRET>
```

Redis primary cần có ACL user tương ứng (ví dụ quyền `+psync +replconf +ping` tùy tính năng, cấu hình và Redis version). **Đừng dùng app data password làm replication password**, vì replica là một danh tính hệ thống riêng.

### 15.1. Vấn đề của cấu hình nhiều node

```text
Primary P (hiện tại)
  ├── Replica R1 (có thể được promote)
  └── Replica R2 (có thể được promote)
```

Nếu chỉ thay password trên P:

- R1/R2 vẫn dùng `masterauth` cũ khi reconnect.
- Sau restart/network failure, replication link có thể bị `WRONGPASS`.
- Nếu R1 được promote, các replica khác có thể không xác thực được với R1 nếu ACL user/secret khác nhau.

Vì vậy phải provision policy trên **tất cả node có thể đóng vai primary**, cả hiện tại và tương lai.

### 15.2. Quy trình xoay an toàn

1. Tạo secret mới trong secret manager với scope replication.
2. Trên mọi Redis data node, **thêm secret mới** vào ACL user replication, giữ secret cũ trong overlap.
3. Chuyển cấu hình `masterauth` (và `masteruser` nếu dùng versioned user) của các replica theo từng node.
4. Làm mới kết nối replication theo cơ chế được hỗ trợ và change plan; test **full sync/partial sync**.
5. Kiểm tra `INFO replication` ở primary và từng replica.
6. Khi toàn bộ replica/ứng viên primary dùng secret mới, thu hồi secret cũ trên tất cả node.
7. Test failover trong môi trường staging hoặc canary được phép.

**Không cần chủ động phá replication link trên production chỉ để chứng minh password mới**; có thể xác minh trước trên new connection test/staging rồi đổi từng replica theo runbook.

### 15.3. Trạng thái cần quan sát

```redis
INFO replication
ROLE
```

Trên primary xem replica state, offset, `lag`; trên replica xem `master_link_status`, `master_last_io_seconds_ago`, `master_sync_in_progress`. Một connection đã nối từ trước có thể che dấu secret cũ vẫn đang chạy; hãy test **new authentication** và recovery path, không chỉ metrics tại thời điểm yên tĩnh.

## 16. Rotation Sentinel: ba tài khoản khác nhau

Với Redis Sentinel, một thay đổi password có thể đi qua **ba tập credential**:

| Credential | Nằm ở đâu? | Dùng để |
| --- | --- | --- |
| `sentinel auth-user mymaster ...` + `sentinel auth-pass mymaster ...` | Config Sentinel | Sentinel đăng nhập Redis primary/replicas |
| `sentinel sentinel-user ...` + `sentinel sentinel-pass ...` | Config Sentinel | Sentinel đăng nhập Sentinel peers |
| Redis ACL user discovery trên port Sentinel | ACL của Sentinel instance | Java/client hỏi master address |

Chúng khác `masteruser`/`masterauth` của replica.

### 16.1. Sentinel monitor user trên data nodes

Theo ví dụ quyền tối thiểu từ tài liệu Redis Sentinel, có thể cấp trên **tất cả Redis data nodes được giám sát**:

```redis
ACL SETUSER redis_sentinel_monitor on >MONITOR_SECRET resetchannels &__sentinel__:hello +multi +slaveof +ping +exec +subscribe +config|rewrite +role +publish +info +client|setname +client|kill +script|kill
```

Trong `sentinel.conf`:

```conf
sentinel monitor mymaster redis-primary.internal 6379 2
sentinel auth-user mymaster redis_sentinel_monitor
sentinel auth-pass mymaster <MONITOR_SECRET>
```

`mymaster` là tên master group được Sentinel giám sát. Secret này **không phải mật khẩu cho ứng dụng kết nối port Sentinel 26379**.

Khi rotation:

1. Thêm monitor secret mới trên **mọi primary/replica**.
2. Chuyển `sentinel auth-pass` trên từng Sentinel theo pha.
3. Theo dõi giám sát P/R, Pub/Sub discovery, thay đổi trạng thái Sentinel.
4. Test full failover/reconnect hợp lệ.
5. Thu hồi monitor secret cũ trên tất cả data nodes.

Nếu Sentinel S1 dùng secret mới nhưng S2/S3 chưa được chuyển, rút password cũ quá sớm có thể làm những Sentinel còn lại không theo dõi được Redis.

### 16.2. Bảo vệ channel __sentinel__:hello

Sentinel sử dụng Redis Pub/Sub channel `__sentinel__:hello` để các Sentinel khám phá nhau. Tài liệu Redis cảnh báo HELLO payload không có xác thực độc lập và được các Sentinel tin cậy. Do đó:

- Monitor user chỉ được `&__sentinel__:hello` cho channel này.
- **Mọi user không phải Sentinel** trên Redis data nodes phải **không có quyền publish/subscribe** channel đó, bao gồm legacy `default`.
- Không cấp `allchannels`/`&*` cho app user trên node do Sentinel quản lý.
- Rà soát channel ACL trước/sau rotation và rollout app user mới.

Nếu một app có quyền publish channel nội bộ này, chỉ xoay mật khẩu app chưa giải quyết root cause: **ACL channel permission vẫn quá rộng**.

### 16.3. Sentinel mesh user trên chính Sentinel instances

Sentinel endpoints có ACL riêng (Redis 6.2+). Một user admin mesh có thể được tạo theo pattern Redis tài liệu:

```redis
ACL SETUSER sentinel_mesh_admin on >MESH_SECRET allchannels +@all
```

Sau khi đã thử user mới đầy đủ, các Sentinel dùng:

```conf
sentinel sentinel-user sentinel_mesh_admin
sentinel sentinel-pass <MESH_SECRET>
```

Quyền `+@all` ở đây dành cho **inter-Sentinel coordination user trên endpoint Sentinel** và là một đặc quyền rất nhạy cảm, không được đưa vào Java app discovery user hay Redis monitor user.

Sau khi toàn mesh đã dùng credential mới, rà soát quyền `default` và thu hồi user/password mesh cũ theo kế hoạch. Redis Sentinel password-only legacy có `requirepass` dùng cho inbound client và kết nối tới peers; **không trộn tùy tiện password-only mode và ACL mode** trong một nhóm Sentinel.

### 16.4. Sentinel discovery user cho ứng dụng

Một client Java thông thường chỉ cần lệnh khám phá:

```redis
SENTINEL get-master-addr-by-name mymaster
```

User discovery trên Sentinel nên có command ACL tối thiểu, ví dụ `+sentinel|get-master-addr-by-name +ping` cộng những command thực tế Jedis/Lettuce dùng để handshake/refresh. Không cấp `+sentinel|failover`, `+config` hoặc `+acl` cho app.

Khi xoay discovery credential, **Java thay Sentinel connection config**, không thay Redis data password nếu không có nhu cầu. Phải test ứng dụng vừa **tìm primary** vừa **đăng nhập vào primary**, vì đó là hai connections khác nhau.

## 17. Redis Cluster: bí mật phải nhất quán trên tất cả node liên quan

Redis Cluster có thể gồm nhiều primary và replica; client có thể gặp redirect `MOVED`/`ASK` hoặc primary mới sau failover. Khi đổi Redis ACL user:

- Cấp user/password mới trên **mọi primary** mà client có thể truy cập.
- Cấp trên **mọi replica có thể promote** thành primary.
- Với client read-from-replica, cũng phải cấp quyền phù hợp trên replica hiện tại.
- Cấu hình TLS identity, hostname, CA trust và `tls-cluster yes` nhất quán.
- Đo kết quả reconnect/redirect sau reshard hoặc failover.

### 17.1. Không giả định một ACL SETUSER lan toàn Cluster

Một lệnh `ACL SETUSER` tới primary P1 không tự biến thành chính sách ACL trên P2/P3. Redis Cluster không phải một secret manager phân phối account. Công cụ triển khai phải duy trì **đúng user/permissions/password trên từng process** theo chính sách.

### 17.2. Đổi secret lúc cluster đang reshard

Trong reshard, nhiều client có thể kết nối tới node mới. Nếu P1 đã nhận credential mới nhưng P2 chưa, request theo hash slot khác có thể thành công/thất bại không đều.

Thứ tự ưu tiên là **server-side add trên tất cả node**, verify new auth ở mọi node, sau đó mới **client-side switch**, cuối cùng **server-side revoke cũ**. Không đổi quyền và di chuyển hàng loạt hash slots cùng một lúc nếu không có kế hoạch điều phối và rollback rõ.

### 17.3. Khác với Cluster bus trust

Redis app password là cho ACL authentication trên data connection. Cluster bus được bảo vệ bằng `tls-cluster yes` và PKI/network tương ứng; không dùng app password để “mã hóa Cluster bus”. Sau CA rotation phải test both app → data và inter-node links.

## 18. Java Jedis: lấy secret lúc tạo connection

Java client nên dùng username/password được cấp từ secret provider hợp lệ, tránh embed vào source. Ví dụ Jedis hỗ trợ cấu hình:

```java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisClientConfig;

public final class RedisSecureClientExample {

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing Redis client configuration: " + key);
        }
        return value;
    }

    public static void main(String[] args) {
        String host = requiredEnv("REDIS_HOST");
        int port = Integer.parseInt(requiredEnv("REDIS_PORT"));

        // Demo environment variables; production nen dung secret provider
        // va TLS truststore/keystore da duoc cau hinh day du.
        JedisClientConfig config =
            DefaultJedisClientConfig.builder()
                .user(requiredEnv("REDIS_USERNAME"))
                .password(requiredEnv("REDIS_PASSWORD"))
                .ssl(true)
                .build();

        try (Jedis jedis = new Jedis(new HostAndPort(host, port), config)) {
            // Test mot lenh it quyen thay vi su dung admin user.
            String value = jedis.get("orders:health");
            System.out.println("Redis health key exists: " + (value != null));
        }
    }
}
```

Ví dụ dùng API thông dụng của Jedis hiện đại; kiểm tra đúng version trong project. `ssl(true)` kích hoạt kết nối TLS, **không tự đảm bảo** JVM đã có CA truststore, mTLS client certificate/keystore hay hostname verification theo PKI của tổ chức. Một bản Jedis mới có thể dùng API `SslOptions` thay cho cấu hình SSL legacy.

### 18.1. Secret trong environment chỉ là một cơ chế giao secret

Mật khẩu đọc từ `System.getenv` không bị hardcode trong source, nhưng có thể bị lộ qua:

- Dump environment hoặc diagnostic scripts.
- Debug sessions và container admin access.
- Monitoring/exception handlers in sai biến môi trường.
- Quản lý sai quyền `kubectl describe`, manifest hoặc CI environment.

Nếu ứng dụng dùng Vault/cloud secret manager, cần workload identity để lấy **đúng secret ID** và chế độ cache/reload an toàn. Không để Java log secret chỉ vì muốn biết config đang có version nào; log **secret version ID** thay cho plaintext.

### 18.2. Không “rotate secret” bằng cách đổi biến nhưng giữ pool cũ

Một Redis connection đã xác thực thường giữ auth state. Khi secret version đổi:

1. Secret provider báo version mới.
2. Tạo **client config/pool mới** với username/password mới.
3. Mở **connection mới** và kiểm tra TLS, AUTH, một lệnh read/write được phép.
4. Chuyển traffic mới sang pool mới qua canary.
5. Đợi in-flight requests từ pool cũ kết thúc theo timeout.
6. Close old pool và kiểm tra không có connection cũ tồn tại ngoài thời gian overlap.

Trong trường hợp gặp lỗi, rollback pool/client config có kiểm soát khi **server vẫn chấp nhận credential cũ**. Nếu server đã revoke secret cũ, việc rollback client sang password cũ không thể hoạt động.

### 18.3. Pseudocode rotation của connection pool

```text
onNewSecretVersion(newVersion):
    newConfig = readApprovedSecretVersion(newVersion)
    candidatePool = constructPool(newConfig)

    try:
        with candidatePool.borrow() as client:
            verifyTLSCertificateAndHostname(client)
            verifyACLReadOnlyProbe(client)
        atomicallyPublishCandidatePool(candidatePool)
        drainAndClosePreviousPool()
        recordRotationVersion(newVersion)
    catch error:
        close(candidatePool)
        alertRotationFailed(errorWithoutSecrets)
        keepUsingCurrentPoolIfPolicyAllows()
```

Đây là **pseudocode thiết kế**, không phải một SDK Java cụ thể. Phần `verifyTLSCertificateAndHostname` cần được TLS layer thực hiện khi handshake; không phải gọi một lệnh Redis để “kiểm tra hostname”. Nếu service có các operation không idempotent, phải để in-flight operation kết thúc/đối soát, tránh tự retry `INCR`/`XADD` gây trùng.

### 18.4. Sentinel-aware Java client

Với Sentinel, application có thể cần:

```text
redisDataUser + redisDataPassword
sentinelDiscoveryUser + sentinelDiscoveryPassword
TLS trust / mTLS configs for both Redis and Sentinel
masterGroup = mymaster
sentinelEndpoints = s1, s2, s3
```

Jedis có các API Sentinel-aware với khả năng khai báo client config cho Redis data và config riêng cho Sentinel. Lettuce/Spring Data Redis cũng hỗ trợ những khái niệm tương tự theo version. Không gán sentinel discovery password vào Redis data connections hoặc dùng Redis admin password cho discovery.

### 18.5. Khi Java reconnect sau failover

Hệ thống chỉ được xem là chuyển secret thành công nếu:

- Lấy được primary mới từ Sentinel/Cluster.
- DNS/port và certificate SAN của primary mới được xác minh.
- Credential mới có user/permissions đúng trên node mới.
- Java connection pool kết nối lại không phải dùng một password đã revoke.
- Các request timeout trong failover được xử lý bằng idempotency hoặc đối soát.

Một test `PING` trên P1 ban đầu chưa đủ để đảm bảo ứng dụng làm việc sau khi R1 được promote.

## 19. Spring Boot/Lettuce và chính sách tự động reload

Trong Spring Data Redis, Redis connection factory/pool có thể được tạo từ cấu hình khi application khởi động. Việc cập nhật Kubernetes Secret hoặc secret manager record **không có nghĩa bean/pool đang tồn tại sẽ tự tạo connection mới**.

Một chiến lược triển khai đáng tin:

1. Đưa **secret version reference** vào deployment config.
2. Khởi động canary với version mới; Redis đã được provision cho user/password mới.
3. Chạy readiness probe không có side effect, gồm TLS+AUTH+read test.
4. Dần chuyển traffic tới canary rồi rollout toàn bộ instances.
5. Đảm bảo pool cũ được đóng theo lifecycle và không còn retries với secret cũ.
6. Sau overlap, revoke secret cũ trên toàn topology.

### 19.1. Đừng giả định tên thuộc tính Spring cố định giữa các version

Các property Redis/Sentinel SSL, username/password có thể khác nhau theo Spring Boot/Spring Data Redis phiên bản và provider. Phải xem tài liệu thư viện cụ thể và test binding config; không sao chép “mẫu YAML chung” khi dùng managed Redis mà chưa kiểm tra semantics.

### 19.2. TLS truststore và client keystore

- **Truststore** chứa CA tin cậy (hoặc trust roots được runtime/PKI cho phép).
- **Keystore/client keypair** có thể cần cho mTLS.
- Không để application Java “trust all certificates”.
- Khi CA rollover, rollout trust của **CA cũ và mới** trước khi server chuyển leaf cert sang CA mới.
- Test SSL handshake của **connection mới**, không dựa trên pooled connection cũ.

Nếu dùng Redis Cluster, certificate phải hợp lệ với những địa chỉ host mà client sẽ nhận sau `MOVED`/`ASK`, không chỉ endpoint bootstrap.

## 20. Secret rotation và đặc tính của application write

Rotation không phải chỉ là việc đọc được từ Redis. Một số lệnh có tác dụng phụ:

```redis
INCR billing:counter
XADD audit:stream * operation refund id 124
LPUSH queue:jobs job-124
```

Nếu network bị ngắt giữa lệnh và response trong lúc pool đổi credentials, client có thể **không biết lệnh đã được thực thi hay chưa**. Tự gửi lại toàn bộ lệnh có thể làm tăng bộ đếm hai lần hoặc tạo thêm event/job.

### 20.1. Thiết kế ứng dụng có operation ID

Với nghiệp vụ quan trọng:

- Có business operation ID/idempotency key.
- Redis write thông qua Lua/Function được thiết kế để phát hiện thao tác lặp nếu phù hợp.
- Có persistent ledger/outbox ở nguồn sự thật khi yêu cầu durability cao.
- Retry phân biệt lỗi **authentication rejected trước thực thi** và lỗi **transport timeout có outcome không xác định**.
- Tách quá trình drain old pool khỏi việc hủy các request in-flight.

### 20.2. Khi nào rollback gây rủi ro?

Nếu secret mới được triển khai xong và password cũ đã revoke, rollback deployment về binary cũ **không kèm config secret mới** có thể khiến mọi instance không kết nối được Redis. Vì thế rollback phải độc lập với code version hoặc quản lý credential compatibility cho những bản ứng dụng có thể chạy.

### 20.3. Hạn chế thời gian chồng lấn

Overlap kéo dài giúp tránh downtime nhưng cũng giữ **hai credential có thể bị lợi dụng**. Do đó định nghĩa cửa sổ thời gian cố định, cảnh báo khi hết hạn mà old credential còn active, và có cơ chế exception/rollback phải được phê duyệt.

## 21. Kiểm toán ACL và quyền sau mỗi lần thay secret

Thay một secret chỉ đúng khi **tài khoản mới vẫn có quyền tối thiểu**. Các phép kiểm tra sau dành cho operator dùng Redis test hoặc môi trường có quyền giám sát phù hợp.

### 21.1. ACL GETUSER, ACL LIST, ACL WHOAMI

```redis
ACL GETUSER app_orders
ACL WHOAMI
ACL LIST
```

- `ACL GETUSER` liệt kê cấu hình của một user: trạng thái, password hashes, commands, key/channel patterns.
- `ACL WHOAMI` xác định account đã xác thực của connection hiện tại.
- `ACL LIST` liệt kê ACL rules của server; output có thể chứa hash verifier, role topology và các user names.

Các lệnh introspection cần được bảo vệ; đừng gửi nguyên output cho ứng dụng hoặc đẩy vào log không có quyền. Hash không phải plaintext password, nhưng là dữ liệu security-sensitive và có thể bị dùng để đánh giá chính sách mật khẩu.

### 21.2. ACL DRYRUN (Redis 7+)

Redis 7.0+ có:

```redis
ACL DRYRUN app_orders GET orders:123
ACL DRYRUN app_orders SET orders:123 updated
ACL DRYRUN app_orders GET billing:secret
ACL DRYRUN app_orders CONFIG SET maxmemory 1000000
```

`ACL DRYRUN` mô phỏng quyết định cấp quyền, **không thực thi side effect của lệnh được kiểm tra**. Trong ví dụ policy `~orders:* +get +set +del +expire`:

| Mô phỏng | Kỳ vọng |
| --- | --- |
| `GET orders:123` | Allowed |
| `SET orders:123 updated` | Allowed |
| `GET billing:secret` | Denied do key pattern |
| `CONFIG SET ...` | Denied do command permission |

Đây là cách kiểm thử quyền **an toàn hơn** việc cố gửi một lệnh quản trị có side effect bằng user bị nghi cấp quyền quá rộng. Tuy nhiên `ACL DRYRUN` chỉ kiểm tra quyền, **không chứng minh thao tác dữ liệu thành công về mặt nghiệp vụ** và có thể không khả dụng trên Redis cũ.

### 21.3. ACL LOG

```redis
ACL LOG 10
```

`ACL LOG` hỗ trợ điều tra các lỗi authentication/authorization, ví dụ user có quyền kết nối nhưng bị `NOPERM` vì command hoặc key pattern không được phép. Khi đang rotation:

- `WRONGPASS` tăng có thể cho thấy instance chưa nhận secret mới hoặc một consumer vẫn dùng secret cũ.
- `NOPERM` tăng có thể cho thấy v18 user có quyền ít hơn requirement thực tế.
- Thiếu log ACL nhưng TLS handshake fail có thể do lỗi xảy ra **trước Redis AUTH**.
- Một vài lỗi bị ghi trong ứng dụng nhưng chưa được điều tra thì rotation chưa đủ bằng chứng thành công.

`ACL LOG RESET` làm mất dữ liệu điều tra gần đây, không dùng chỉ để bảng dashboard trông “đẹp”. Không tự khởi tạo testing bằng cách gửi một loạt password sai ở production gây cảnh báo.

### 21.4. Kiểm tra default user

Các triển khai Redis lâu đời có thể để:

```text
user default on nopass ~* &* +@all
```

Nếu mạng Redis bị lộ, account này nguy hiểm. Sau khi application, replica và Sentinel đã chuyển sang account riêng, quản trị viên có thể tắt hoặc hạn chế `default` theo policy. **Không tắt `default` trước khi có đường admin recovery và biết chắc các system clients không còn phụ thuộc nó**.

### 21.5. Kiểm tra config drift

Cần đối chiếu ít nhất:

```text
Desired state (IaC / secret manager)
          ↕ compare
Running ACL on Redis P/R/Cluster nodes
          ↕ compare
Stored ACL file / config, service restart state
          ↕ compare
Application/Sentinel/replica secret references
```

Sai khác giữa desired state và runtime là nguyên nhân rất thường gặp của việc “rotation pass hôm nay, restart ngày mai lại fail”.

## 22. Giám sát secret và chứng chỉ liên tục

Nhiều sự cố xảy ra **không phải khi đang đổi secret**, mà vài tuần sau khi các node idle reconnect bằng credential cũ. Hệ thống giám sát cần hiểu “credential adoption” và “TLS validity”.

### 22.1. Những tín hiệu nên có

| Nhóm | Tín hiệu | Cảnh báo có ý nghĩa |
| --- | --- | --- |
| Redis ACL | `WRONGPASS`, `NOAUTH`, `NOPERM` rate | Lỗi auth tăng sau deploy hoặc rotation |
| Redis connections | Connected clients, disconnect/reconnect | Làn sóng reconnect bất thường |
| Replica | `master_link_status`, replication offsets/lag | Replica không kết nối sau đổi `masterauth` |
| Sentinel | Quorum/peer count, monitor state, failover events | Sentinel mất quyền sau đổi monitor/mesh user |
| Cluster | Node link/down, redirections, handshake | Node khác chưa nhận ACL/cert |
| Java | Connection failures, pool borrow wait, TLS errors | Client config/truststore chưa đồng bộ |
| PKI | Days-to-expiry, CA expiry, certificate fingerprint/serial | Cảnh báo gia hạn theo thời hạn |
| Secret manager | Version age, consumer access, audit events | Secret cũ còn được đọc sau thời gian overlap |
| Deployment | Instances trên version mới/cũ | Còn pod/cron worker dùng credential trước |

### 22.2. Cảnh báo expiry

Ví dụ một chính sách **minh họa**, không phải Redis defaults:

```text
T-30 ngay:  cảnh báo certificate sắp đến kỳ gia hạn
T-14 ngày:  yêu cầu xác nhận certificate mới đã cấp
T-7 ngày:   escalation nếu chưa rollout thành công
T-0 ngày:   incident vì certificate hết hạn hoặc bị revoke
```

Khoảng thời gian nên được điều chỉnh theo năng lực cấp chứng chỉ, lead time, maintenance windows và SLA. Với CA trust rollover, cần nhiều thời gian hơn leaf certificate renewal.

### 22.3. Tính cả nodes chưa hoạt động

Nếu chỉ giám sát Redis primary đang live, một replica backup hoặc Sentinel thứ ba có thể giữ certificate hết hạn mà không bị phát hiện cho tới khi failover xảy ra.

Lập danh sách **toàn bộ endpoints có thể trở thành active**, kiểm tra certificate trên **new connection** tới từng node và so SAN với hostname được client dùng.

### 22.4. Không để metrics làm lộ secret

Nên log:

```text
redis_user=app_orders_v18
secret_version=v18
tls_cert_serial=...
tls_days_to_expiry=...
auth_success=true
```

Không log:

```text
redis_password=<actual secret>
tls_private_key=<actual private key>
redis_uri=rediss://user:password@host:6379
```

Ngay cả URL không có password vẫn có thể chứa hostname/topology nhạy cảm; cần giới hạn quyền xem logs và metrics theo chính sách.

## 23. Runbook khi phát hiện lộ mật khẩu Redis

Tình huống: token của `app_orders` bị lộ trong log CI/CD hoặc Git repository. Đây là **security incident**, không chỉ là yêu cầu rotation định kỳ.

### Bước 1 — Khoanh vùng

- Xác định secret nào, user nào, scope key/command/channel nào.
- Liệt kê node mà credential hợp lệ, bao gồm replicas/standby/Cluster primaries.
- Xác định khoảng thời gian có thể bị lộ và nơi secret được sao chép.
- Tạm thời hạn chế network access của nguồn bị nghi xâm nhập khi có thể.

### Bước 2 — Phát hành credential thay thế

- Sinh secret mới từ CSPRNG/secret manager.
- Nếu cần ngắt mọi session cũ, ưu tiên **versioned user** riêng để phân biệt new vs compromised connections.
- Cấp user/secret mới trên mọi node cần thiết.
- Kiểm tra login TLS và ACL quyền tối thiểu.

### Bước 3 — Chuyển consumer hợp lệ

- Canary/rolling redeploy Java clients.
- Recreate connection pools với new auth.
- Test lệnh đúng namespace và các trường hợp sau failover.
- Theo dõi authentication errors và business request outcomes.

### Bước 4 — Thu hồi kịp thời

- Thu hồi password/user cũ theo mức độ nghiêm trọng.
- Khi cần, ngắt connections còn authenticated với compromised user theo change plan; hiểu `CLIENT KILL USER` và `ACL DELUSER` gây tác động thực sự.
- Kiểm tra Sentinel/replication connections nếu secret bị lộ thuộc control plane.
- Nếu có nguy cơ bị dùng để leo thang quyền, cân nhắc cô lập và điều tra hosts tương ứng.

### Bước 5 — Điều tra và dọn nguồn rò rỉ

- Thu thập các sự kiện ACL/auth/TLS, logs và network evidence có quyền.
- Tìm giao dịch bất thường, keyspace thay đổi, command quản trị hoặc backup bị truy cập.
- Xóa secret khỏi nguồn code/log nếu có thể, nhưng **không nhầm xóa khỏi Git HEAD là secret đã được vô hiệu**: Git history, fork, caches và artifact cũ có thể vẫn chứa nó.
- Kiểm tra các bản sao credential trong secret manager, CI/CD, laptops, images và tickets.

### Bước 6 — Kết thúc và phòng ngừa

- Xác minh old credential không còn AUTH được trên mọi node.
- Xác minh all new clients, Sentinel, replication và Cluster hoạt động.
- Duy trì monitoring theo phạm vi incident.
- Review ACL đã cấp; giảm quyền thừa để hạn chế thiệt hại lần sau.
- Hoàn thành postmortem với nguyên nhân rò rỉ, hành động khắc phục và owner.

**Nếu secret bị lộ thuộc admin/Sentinel monitor hoặc CA private key**, mức ảnh hưởng lớn hơn account ứng dụng. Cần quy trình khẩn cấp liên quan security/incident response; không chờ hết lịch rotation thông thường mới thu hồi.

## 24. Runbook khi bị khóa truy cập vì đổi sai secret

Tình huống: operator tắt `default` hoặc `resetpass` account admin trong khi chưa xác minh user admin mới, khiến không còn kết nối quản trị hợp lệ.

### 24.1. Nguyên tắc phục hồi

1. Không thử ngẫu nhiên mật khẩu/`AUTH` vô hạn gây thêm auth logs và nguy cơ khóa theo policy.
2. Xác định Redis OSS/managed service, node scope, ACL file và nguồn cấu hình.
3. Dùng **đường quản trị khẩn cấp được tổ chức phê duyệt**; không đưa secret khôi phục vào chat/ticket công khai.
4. Với OSS tự quản lý, có thể cần thao tác có kiểm soát trên config/ACL file và rolling restart theo runbook; hiểu rủi ro data loss/downtime và persistence.
5. Với managed Redis, dùng control plane/API của provider và quyền admin đã được cấp, không giả định có thể SSH vào node.
6. Trước khi cho production traffic trở lại, test authentication mới, ACL least privilege và replication/Sentinel/Cluster paths.

### 24.2. Vì sao không cố “mở lại default nopass” như phương án thông thường?

Đưa user `default` về `nopass +@all` sẽ mở một đường admin không cần mật khẩu; nếu Redis có thể bị truy cập qua mạng không đủ bảo vệ, sự cố bảo mật còn nghiêm trọng hơn. Chỉ dùng cơ chế emergency access có giới hạn, kiểm toán và thời gian tồn tại ngắn theo chính sách tổ chức.

### 24.3. Khôi phục password nhưng không khôi phục quyền

Một user có thể AUTH thành công nhưng vẫn `NOPERM` khi thiếu command. Hãy kiểm tra **cả hai**:

```redis
ACL GETUSER app_orders
ACL DRYRUN app_orders GET orders:123
```

Không cấp `+@all` chỉ để biến `NOPERM` thành `OK` khi chưa xác định lệnh/key thực sự cần.

### 24.4. Rollback có điểm dừng

Một quy trình thay secret nên định nghĩa:

- Thời điểm nào còn cho phép rollback client sang old credential.
- Khi nào old credential đã revoke và rollback bằng password cũ **không còn hợp lệ**.
- Khi nào cần lựa chọn recover-forward (cấp lại secret mới) thay vì rollback.
- Ai có quyền phê duyệt thao tác làm gián đoạn connections hoặc failover.

Không chỉ có “quay về file YAML cũ” như một phương án rollback, vì trạng thái **Redis runtime**, secret manager và client pools có thể đã lệch khỏi file đó.

## 25. Bộ kiểm thử rotation có kiểm soát

Bộ kiểm thử này dành cho **Redis OSS test cô lập**, có ACL/TLS và ba node primary/replica/standby giả lập. Không chạy thao tác xóa user, thay cert hoặc cưỡng bức failover trên production nếu chưa có kế hoạch đã duyệt.

### Case A — Tạo user có quyền tối thiểu

Tạo user test `app_orders_v18` và thử:

```redis
ACL DRYRUN app_orders_v18 GET orders:123
ACL DRYRUN app_orders_v18 SET orders:123 updated
ACL DRYRUN app_orders_v18 GET billing:secret
ACL DRYRUN app_orders_v18 CONFIG SET maxmemory 1000000
```

**Kỳ vọng:** hai lệnh đúng namespace được phép, hai lệnh còn lại bị từ chối. Đây là dry-run quyền, không thay đổi dữ liệu thực tế.

### Case B — Add new password trước khi revoke old

1. User `app_orders` đang có secret A.
2. Thêm secret B bằng `ACL SETUSER app_orders >NEW_SECRET`.
3. Tạo connection mới với secret A và connection mới với secret B.

**Kỳ vọng:** cả hai hợp lệ trong thời gian overlap; quyền của user không bị thay đổi.

### Case C — Revoke secret A

Trong test, loại A bằng `ACL SETUSER app_orders <OLD_SECRET`. Tạo **connection mới** bằng A và bằng B.

**Kỳ vọng:** A bị từ chối khi AUTH mới; B vẫn hợp lệ. Connection A **đã xác thực từ trước** có thể vẫn tồn tại; test này phải phân biệt điều đó.

### Case D — Versioned user isolation

Tạo `app_orders_v19` với secret mới; chuyển test client sang v19, sau đó `ACL DELUSER app_orders_v18`.

**Kỳ vọng:** connections của v18 bị ngắt; v19 không bị ảnh hưởng trực tiếp. Nếu policy cần, đo số request đang in-flight tại thời điểm ngắt.

### Case E — Lưu ACL rồi restart test node

Trong test có external `aclfile`:

1. Cập nhật ACL.
2. Gọi `ACL SAVE` bằng admin.
3. Thực hiện restart test instance theo cơ chế kiểm soát.
4. Xác minh user mới AUTH thành công, user cũ không còn hợp lệ.

**Kỳ vọng:** không bị quay lại cấu hình trước rotation. Nếu không có `aclfile`, kiểm tra phương thức persistence đúng với deployment thay vì cố gọi `ACL SAVE`.

### Case F — TLS certificate renewal

1. Cấp leaf cert mới có SAN và CA hợp lệ.
2. Đổi cert trên Redis test theo cơ chế version hỗ trợ.
3. Kết nối TLS **mới** với hostname đúng, auth và đọc key test.

**Kỳ vọng:** certificate mới được trình bày; CA, hostname và Redis AUTH đều pass.

### Case G — CA rollover

1. Trust bundle của test client chứa CA cũ + CA mới.
2. Đổi leaf cert của Redis sang cert ký bởi CA mới.
3. Test connection mới; sau đó thu hồi CA cũ trên test client.

**Kỳ vọng:** connection liên tục hoạt động đúng khi đi qua mỗi pha; rollback trước khi rút trust cũ đã được kiểm tra.

### Case H — mTLS thiếu client certificate

Nếu `tls-auth-clients yes`:

- Test client không có client certificate bị từ chối tại TLS handshake.
- Client có certificate/key hợp lệ và credential Redis đúng được kiểm tra tiếp ở ACL.

**Kỳ vọng:** hai lớp TLS client authentication và Redis ACL độc lập.

### Case I — Sentinel monitor rotation

Trong môi trường ba Sentinel và hai Redis data nodes:

- Cấp monitor secret mới trên P/R trước.
- Chuyển từng Sentinel sang auth-pass mới.
- Xác minh monitor state và quorum.
- Thu hồi old monitor secret sau khi cả ba Sentinel đã chuyển.

**Kỳ vọng:** Sentinel vẫn phát hiện primary/replicas, client discovery chạy và failover test được phép.

### Case J — Replica auth sau failover

Trong test, dùng credential replication mới và promote R1 theo cơ chế quản lý. R2 phải xác thực với primary mới.

**Kỳ vọng:** replication link lên, offset tiếp tục tăng, ứng dụng dùng app credential mới kết nối tới R1 được.

### Case K — Cluster ACL consistency

Tạo v2 user trên mọi primary/replica test. Đọc key ở nhiều slot qua cluster-aware client, thực hiện redirect/failover canary.

**Kỳ vọng:** không có shard nào bị `WRONGPASS`/`NOPERM` do chưa nhận user mới.

### Case L — Java pool và credential refresh

Đổi secret provider sang v2, tạo pool mới, verify connection mới, đổi traffic, drain old pool, revoke v1.

**Kỳ vọng:** business operations vẫn đạt SLO, không tăng timeout sai lệch và không có connection nào phải AUTH bằng v1 sau thời gian overlap.

### 25.1. Ma trận ghi nhận

| Case | Server ACL | New TLS handshake | Client AUTH | Failover/reconnect | PASS/FAIL |
| --- | --- | --- | --- | --- | --- |
| A/B/C: ACL/password | Đúng quyền, đúng overlap | Theo policy | A/B theo kỳ vọng | Connection mới | Ghi sau test |
| D: versioned user | V19 đúng, V18 bị xóa | Theo policy | V19 pass | V18 bị ngắt | Ghi sau test |
| E: ACL persistence | Sau restart giữ config | Theo policy | New pass | Restart pass | Ghi sau test |
| F/G/H: cert/CA/mTLS | Không đổi | Cert, CA, SAN đúng | Auth đúng sau TLS | Reconnect pass | Ghi sau test |
| I/J: Sentinel/replication | Monitor/replica đúng | Mọi peer links pass | AUTH đủ | Failover pass | Ghi sau test |
| K/L: Cluster/Java | Mọi shard/role đúng | Node mới pass | New version pass | Pool rotation pass | Ghi sau test |

Đây là **kỳ vọng**, không phải kết quả chạy thực tế. Không đánh dấu PASS chỉ vì đã đọc hướng dẫn; phải có bằng chứng từ môi trường test khi thực hiện.

## 26. Các quyết định thiết kế cần đánh đổi

Một chương trình bảo mật tốt không chỉ yêu cầu “rotate mỗi X ngày”, mà phải giải thích từng lựa chọn ảnh hưởng thế nào tới độ tin cậy.

### 26.1. Một account cho nhiều microservices?

Giả sử có ba dịch vụ:

```text
orders-service     -> orders:*
inventory-service  -> inventory:*
analytics-service  -> analytics:*
```

Nếu cả ba dùng `default` hoặc `app_shared` có quyền `+@all ~*`, leak từ analytics có thể cho phép sửa tồn kho/đơn hàng. Phương án tốt hơn là ba ACL users có command/key patterns độc lập. Điều này làm tăng công việc cấp phát/rotation, nhưng **giảm blast radius** và giúp audit.

### 26.2. Có cần một user riêng cho staging và production?

**Có.** Dùng cùng password giữa staging và production làm rò rỉ từ môi trường thử nghiệm ít được bảo vệ lan tới production. Nên có secret record, ACL user, PKI identities và policy riêng theo environment, kể cả khi mã Java và tên namespace giống nhau.

### 26.3. Dùng expiration tự động cho credential?

Secret manager có thể có lease/TTL, nhưng Redis ACL user không tự biết rằng một version của secret manager đã hết hạn nếu chưa được server-side revoke hoặc provider quản lý tương ứng. Vì vậy cần quy trình đồng bộ:

```text
Secret manager marks old version retired
       +
Redis ACL removes old password/user
       +
Java/replica/Sentinel clients stop using old version
```

Chỉ thay metadata ở secret store mà không thu hồi password trên Redis không ngăn attacker tiếp tục `AUTH` bằng password cũ.

### 26.4. Rotation đồng thời hay rolling?

- **Rolling** phù hợp với app clients, replica và nhiều Redis nodes: có canary và quan sát.
- **Đồng thời** có thể cần trong tình huống compromise nghiêm trọng khi old secret phải bị vô hiệu rất nhanh, nhưng có thể tạo gián đoạn.
- **CA trust rollover** thường cần rolling theo thứ tự trust-add → leaf-rotate → trust-remove.

Không chọn thời gian triển khai chỉ vì muốn script ngắn. Phải ưu tiên giới hạn rủi ro theo dữ liệu và thời gian khôi phục được phép.

### 26.5. Password rotation khác encryption key rotation

Redis `AUTH` password là **credential kiểm soát truy cập Redis**. Nó không phải khóa mã hóa để tự động giải mã/encrypt toàn bộ dataset, AOF hay RDB.

Nếu dữ liệu lưu trên disk được bảo vệ bằng **disk encryption/KMS key**, việc xoay Redis ACL password **không xoay khóa disk**. Nếu application tự encrypt field trong Redis, khóa application-level encryption phải có quy trình key versioning/decrypt compatibility/re-encryption riêng.

### 26.6. TLS private key compromised khác certificate expired

| Sự kiện | Cách xử lý ưu tiên |
| --- | --- |
| Leaf certificate sắp hết hạn, key không bị lộ | Renew leaf theo lịch, test new handshake |
| Leaf private key bị lộ | Cấp keypair mới, revoke cert cũ, điều tra, chuyển nhanh |
| CA trust bundle hết hạn | Lập kế hoạch CA renewal/trust rollover |
| CA private key bị lộ | Incident PKI quy mô rộng, đánh giá thu hồi trust khẩn cấp |
| Redis app password bị lộ | Rotate/revoke ACL và connections; audit truy cập |
| Sentinel monitor password bị lộ | Xoay trên tất cả data nodes và Sentinel configs, kiểm tra topology |

Chọn cùng một playbook cho mọi trường hợp sẽ bỏ sót rủi ro khác nhau.

## 27. Bài tập thực hành và câu hỏi kiểm tra

### Bài 1 — Vai trò của TLS và ACL

Client đã kết nối TLS thành công với Redis nhưng `SET orders:1 paid` nhận `NOPERM`. Có nên tắt TLS verification?

**Đáp án:** Không. TLS đã hoạt động; lỗi là Redis ACL command/key permission. Kiểm tra user, `ACL GETUSER` và `ACL DRYRUN`.

### Bài 2 — Password mới và cũ

`ACL SETUSER app_orders >NEW_SECRET` có tự xóa `OLD_SECRET` không?

**Đáp án:** Không. `ACL SETUSER` cộng dồn password rules, cho phép cả hai hợp lệ trong overlap.

### Bài 3 — Thu hồi old password

Lệnh theo quy tắc Redis ACL nào loại password `OLD_SECRET` mà không xóa toàn bộ quyền user?

**Đáp án:** `ACL SETUSER app_orders <OLD_SECRET`, gửi đúng dưới dạng argument qua client quản trị an toàn.

### Bài 4 — resetpass

Điều gì xảy ra nếu ngay đầu rollout chạy `ACL SETUSER app_orders resetpass >NEW_SECRET`?

**Đáp án:** Old password bị xóa ngay. Các connection mới/reconnect vẫn dùng old password thất bại; chưa có khoảng overlap.

### Bài 5 — Existing connections

Đã loại password cũ nhưng một connection xác thực từ trước vẫn chạy `GET`. Có phải Redis bỏ qua ACL?

**Đáp án:** Không. Việc loại password chủ yếu ảnh hưởng authentication mới; session đã xác thực có thể vẫn hoạt động. Muốn ngắt connection bị nghi compromise cần kế hoạch riêng.

### Bài 6 — Versioned users

Lợi ích của `app_orders_v19` so với việc giữ cùng `app_orders` và thay password?

**Đáp án:** Dễ phân biệt và ngắt riêng toàn bộ connections của user cũ mà không trực tiếp ngắt user mới; đổi username cần client rollout.

### Bài 7 — disable vs delete

`ACL SETUSER old_user off` và `ACL DELUSER old_user` có cùng tác động tới connections đã đăng nhập không?

**Đáp án:** Không. User off ngăn login mới nhưng connections trước đó có thể tiếp tục; xóa user ngắt connections xác thực với user đó.

### Bài 8 — ACL DRYRUN

Redis 7+ dùng lệnh nào kiểm tra user có được phép `SET billing:secret abc` mà **không thực thi SET**?

**Đáp án:** `ACL DRYRUN app_orders SET billing:secret abc`, thực hiện từ account được phép quản trị ACL.

### Bài 9 — Password hashing

Redis lưu ACL password dạng SHA-256. Có thể dùng password dễ đoán như `123456` vì “đã hash” không?

**Đáp án:** Không. Password là shared secret, hash nhanh không bảo vệ secret yếu khỏi đoán/offline analysis khi verifier bị lộ. Dùng CSPRNG và token dài.

### Bài 10 — Source of truth

`ACL SETUSER` trả `OK`, nhưng sau restart account mới biến mất. Hướng điều tra?

**Đáp án:** Kiểm tra `aclfile`/`ACL SAVE` hoặc cấu hình/IaC/provider control plane đã lưu đúng chưa; không coi runtime ACL tự tồn tại vĩnh viễn.

### Bài 11 — Replica

P có replication user/password mới nhưng R vẫn giữ `masterauth` cũ. Khi network reconnect có thể xảy ra gì?

**Đáp án:** Replication authentication thất bại; cần rotate trên cả server-side ACL lẫn replica-side credential theo thứ tự add trước, switch sau.

### Bài 12 — Sentinel

`sentinel auth-pass mymaster ...` và `sentinel sentinel-pass ...` có cùng ý nghĩa không?

**Đáp án:** Không. `auth-pass` dùng Sentinel → Redis data nodes; `sentinel-pass` dùng inter-Sentinel trong ACL mode.

### Bài 13 — HELLO channel

Vì sao user app không được phép publish `__sentinel__:hello`?

**Đáp án:** Channel mang thông tin discovery Sentinel được peers tin cậy, có thể bị lạm dụng nếu application user được publish quá rộng.

### Bài 14 — TLS listener

Redis có `port 6379` và `tls-port 6380`. Có thể nói mọi traffic đều TLS không?

**Đáp án:** Không. Port 6379 vẫn là plaintext nếu không bị tắt; cần đánh giá `port 0` và network policy.

### Bài 15 — mTLS

Redis bật `tls-auth-clients yes`, client có Redis password đúng nhưng thiếu certificate client. Lệnh `AUTH` có thể chạy không?

**Đáp án:** Không nếu handshake bị từ chối; TLS client certificate được kiểm tra trước Redis AUTH.

### Bài 16 — CA rollover

Tại sao phải rollout trust bundle chứa CA cũ + mới trước khi Redis bắt đầu dùng certificate mới ký bởi CA mới?

**Đáp án:** Nếu client chưa tin CA mới, nó sẽ từ chối TLS handshake ngay khi server đổi certificate.

### Bài 17 — SAN sau failover

Jedis kết nối primary cũ bằng `redis-p1.internal`, Sentinel promote R1 và trả `10.20.0.12`; R1 cert chỉ có `DNS:redis-r1.internal`. Vấn đề?

**Đáp án:** Có thể hostname/IP SAN mismatch. Sửa endpoint announce/DNS hoặc cert SAN, không tắt identity verification.

### Bài 18 — Java connection pool

Kubernetes Secret đã đổi nhưng Java pool vẫn sử dụng connections tạo bằng old password. Đã rotate xong chưa?

**Đáp án:** Chưa. Phải đảm bảo new pool/connections AUTH bằng credential mới, drain pool cũ, revoke old server-side và test reconnect.

### Bài 19 — Cloud managed Redis

Hệ thống Redis Cloud/Software không cho `ACL SETUSER`. Có nên thử thêm `CONFIG SET` để bypass?

**Đáp án:** Không. Dùng API/UI/RBAC của provider, quyền quản trị đã cấp và quy trình rotation chính thức.

### Bài 20 — Lộ secret trong Git

Xóa dòng password khỏi commit mới đã đủ làm secret an toàn chưa?

**Đáp án:** Không. Git history, forks, caches và artifacts có thể giữ secret cũ; phải revoke/rotate và điều tra.

### Bài 21 — Audit

Client gặp `WRONGPASS` sau rollout, nhưng `ACL LOG` không ghi gì và TLS handshake cũng thất bại. Nên bắt đầu ở đâu?

**Đáp án:** Kiểm tra TLS handshake/CA/SAN/client certificates trước, vì lỗi có thể xảy ra trước Redis AUTH/ACL. Không coi một thông điệp client chung là bằng chứng nguyên nhân ACL.

### Bài 22 — Khóa nhầm admin

Operator muốn chạy `ACL SETUSER default off` trước khi test admin user mới. Có hợp lý không?

**Đáp án:** Không. Cần xác minh đường admin recovery và login mới trước để tránh tự khóa truy cập.

### Bài 23 — Key rotation

Xoay Redis ACL password có thay luôn khóa mã hóa dữ liệu trên disk/RDB/AOF không?

**Đáp án:** Không. ACL credential và encryption keys là hai hệ riêng; disk/app encryption rotation cần quy trình riêng.

### Bài 24 — Cluster

Client dùng secret mới vào P1 được nhưng vào P2 báo `WRONGPASS`. Khả năng cao?

**Đáp án:** ACL/secret chưa được provision đồng nhất trên P2 hoặc role candidate; cần triển khai và kiểm chứng theo toàn topology.

### Bài 25 — Giới hạn quyền

Một ứng dụng chỉ `GET orders:*` nhưng user được cấp `+@all ~* &*`. Có đạt least privilege không?

**Đáp án:** Không. Cần giới hạn commands, key pattern và channel access phù hợp.

## 28. Các lỗi triển khai và ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Mật khẩu Redis chỉ cần khai báo một lần” | Phải quản lý toàn lifecycle và có rotation/audit |
| “Có TLS thì không cần AUTH/ACL” | TLS identity/transport khác authorization commands/keys |
| “Có ACL thì traffic không thể bị nghe lén” | Redis AUTH trên plaintext vẫn có nguy cơ; cần TLS |
| “Một mật khẩu admin dùng chung giúp dễ support” | Tăng blast radius; tách identities và least privilege |
| “`ACL SETUSER >new` luôn thay password cũ” | Thêm password, old vẫn hợp lệ tới khi revoke |
| “`resetpass` là bước add trong zero-downtime rotation” | Nó revoke tất cả passwords hiện có ngay |
| “`off` ngắt mọi client cũ” | Connections đã xác thực có thể tiếp tục |
| “Thu hồi password là chắc chắn attacker đã mất kết nối” | Cần xét old authenticated sessions và network containment |
| “Hash SHA-256 trong ACL có nghĩa password yếu vẫn an toàn” | Cần CSPRNG/entropy cao; hash là verifier |
| “`ACL SAVE` dùng được khi không có aclfile” | ACL SAVE áp dụng khi Redis có external ACL file |
| “ACL trên primary tự copy tới mọi Cluster node” | Phải provision từng process theo deployment |
| “TLS cert server mới có nghĩa Java pool đã đổi TLS connection” | Phải kiểm tra handshake của **connection mới** |
| “Dùng cùng CA private key trong Redis container để tiện” | CA signing key phải ở PKI/HSM, không cần trên Redis node |
| “`tls-port` bật thì không còn plaintext” | `port` không bằng 0 vẫn có listener không TLS |
| “Bật mTLS sẽ thay Redis user permissions” | mTLS và ACL độc lập |
| “Có đúng CA thì không cần kiểm tra SAN” | Hostname/IP identity vẫn phải khớp |
| “Đổi leaf cert và đổi CA trust theo bất kỳ thứ tự nào” | Phải trust CA mới trước khi chuyển leaf cert |
| “Kubernetes Secret base64 là được mã hóa” | Base64 là encoding, cần RBAC/encryption/network controls |
| “Thay Secret volume thì Jedis pool tự AUTH lại” | Pool có thể giữ connection cũ; phải thiết kế reload |
| “Redis Sentinel discovery password cũng là Redis data password” | Hai connections và ACL domains khác nhau |
| “Chỉ test primary hiện tại là đủ” | Phải test candidate primary, replica, Sentinel/Cluster redirects |
| “Rotation pass vì PING của connection cũ thành công” | Phải test **new auth/new TLS handshake** |
| “Xóa secret khỏi Git HEAD là đã thu hồi” | Cần rotate/revoke và xử lý lịch sử/artifacts |
| “Mọi lỗi reconnect là sai password” | Có thể TLS/CA/SAN, network, role, replication hoặc ACL quyền |
| “Rollback binary là rollback credential” | Runtime Redis, secret store và client pools có thể đã thay đổi |

## 29. Checklist triển khai production

- [ ] Đã kiểm kê mọi Redis primary, replica, Sentinel, Cluster node, Java clients, automation và endpoints dự phòng.
- [ ] Đã xác định Redis OSS/managed version và khả năng ACL/TLS của bản triển khai.
- [ ] Có sơ đồ **data plane vs control plane** và các danh tính/secret riêng.
- [ ] Không dùng account `default nopass +@all` làm đường truy cập công khai.
- [ ] User application chỉ có commands, key patterns và channel permissions được duyệt.
- [ ] Tài khoản Redis admin tách application, có đường quản trị khẩn cấp và audit.
- [ ] Mỗi environment/service có secret độc lập, không dùng chung staging/production.
- [ ] Secret được sinh bằng CSPRNG và lưu ở secret manager với quyền tối thiểu.
- [ ] Mọi secret có owner, scope, version, thời điểm tạo, lịch review và mục tiêu rotation.
- [ ] Không có plaintext password/private key trong Git, CI logs, container images, URL hoặc ticket.
- [ ] Redis/Sentinel config và ACL file được bảo vệ quyền đọc/ghi và lưu bền đúng cơ chế.
- [ ] Có cơ chế nhiều password overlap hoặc versioned users được hỗ trợ.
- [ ] Server-side **add** trên mọi node diễn ra trước client-side **switch**.
- [ ] Có kiểm thử AUTH mới bằng **connection mới**, không chỉ connection tồn tại từ trước.
- [ ] Có canary/rolling deployment để đổi Jedis/Lettuce pool và drain connections cũ.
- [ ] Đã xác định thời gian overlap, rollback point, owner phê duyệt và SLA.
- [ ] Old credential bị revoke trên **tất cả** primary/replica/candidate nodes sau chuyển đổi.
- [ ] Nếu rò rỉ secret, có biện pháp ngắt những connections cũ không đáng tin.
- [ ] `ACL GETUSER`/`ACL DRYRUN`/`ACL LOG` được dùng theo quyền kiểm toán hợp lệ.
- [ ] ACL persistence được kiểm tra sau restart, không chỉ runtime `OK`.
- [ ] Replica `masteruser/masterauth` đã đồng bộ với user/secret trên mọi potential primary.
- [ ] Sentinel monitor, mesh và discovery users/passwords được quản lý **riêng**.
- [ ] User application không được publish `__sentinel__:hello` trên data nodes được Sentinel giám sát.
- [ ] TLS được bật ở data ports và các đường replication/Cluster bus/Sentinel theo chính sách.
- [ ] Nếu TLS-only, đã xác nhận `port 0` hoặc listener plaintext bị chặn đúng cách.
- [ ] Certificate SAN/EKU/validity/chain đúng với DNS/IP mà client thực sự truy cập.
- [ ] Nếu dùng mTLS, peer có client cert/key phù hợp và CA trust đúng.
- [ ] CA private key không nằm trên Redis/Sentinel/Java nodes.
- [ ] CA rollover có bước tin cả CA cũ/mới trước khi đổi leaf certificates.
- [ ] Leaf certificates mới được kiểm tra bằng **TLS handshake mới**, gồm sau failover.
- [ ] Đã kiểm tra các DNS/announce endpoints của Sentinel và Cluster sau promote/redirect.
- [ ] Có monitoring certificate expiry cho cả nodes idle/standby.
- [ ] Đã kiểm thử ACL, TLS, replication, Sentinel quorum và Cluster reconnect trên môi trường cô lập.
- [ ] Có cảnh báo auth failures, ACL denies, TLS failures, secret version drift và stale consumers.
- [ ] Java retry xử lý timeout không rõ kết quả bằng idempotency/đối soát, không lặp mù.
- [ ] Có runbook compromise, lockout, rollback và recover-forward.
- [ ] Sau rotation đã thu hồi old secret manager version, dọn deployment references và lưu audit evidence.

**Ghi nhớ:** Redis security không kết thúc ở `AUTH` hay `tls-port`. Một chiến lược đáng tin đòi hỏi **identities tách biệt, ACL tối thiểu, bí mật được quản lý theo version, TLS peer verification, thứ tự rotation an toàn, đồng bộ qua replica/Sentinel/Cluster và Java reconnect thực sự bằng credential mới**. Đối với password, triển khai **add → switch → verify → revoke**; đối với CA, triển khai **trust-new → rotate-leaf → verify → untrust-old**. Khi có compromise phải xét cả sessions đã xác thực và phạm vi các node, không chỉ xóa một dòng password khỏi file.

## Tài liệu tham khảo

- [Redis — ACL: quản lý user, passwords, keys/channels và persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis — ACL SETUSER: các rule >, <, #, !, resetpass và user on/off](https://redis.io/docs/latest/commands/acl-setuser/)
- [Redis — ACL GENPASS: sinh bí mật ngẫu nhiên](https://redis.io/docs/latest/commands/acl-genpass/)
- [Redis — ACL DRYRUN: kiểm tra quyền không có side effect](https://redis.io/docs/latest/commands/acl-dryrun/)
- [Redis — ACL GETUSER: quan sát cấu hình người dùng](https://redis.io/docs/latest/commands/acl-getuser/)
- [Redis — ACL LOG: audit authorization/authentication failures](https://redis.io/docs/latest/commands/acl-log/)
- [Redis — ACL SAVE: lưu ACL nếu dùng external aclfile](https://redis.io/docs/latest/commands/acl-save/)
- [Redis — CLIENT KILL USER: ngắt connections của user](https://redis.io/docs/latest/commands/client-kill/)
- [Redis — Security: auth, network isolation và ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/)
- [Redis — TLS encryption: certificate, CA, mTLS, replication, Cluster, Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/)
- [Redis — Sentinel: ACL monitor, inter-Sentinel, HELLO channel và auth](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis — Replication: thông tin masterauth và link trạng thái](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis — Redis Cluster specification: node topology/failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis — redis-cli: TLS và xác thực](https://redis.io/docs/latest/develop/tools/cli/)
- [Redis — Jedis client: connection, authentication, TLS](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Redis — Redis Software ACL: khác biệt so với Redis Open Source](https://redis.io/docs/latest/operate/rs/security/access-control/redis-acl-overview/)
