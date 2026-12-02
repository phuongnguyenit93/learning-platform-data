# Dữ liệu nhạy cảm trong bộ nhớ, bản sao và bản sao lưu Redis

> **Chương:** Bảo mật  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Bối cảnh:** Redis là hệ thống khóa–giá trị cho String, Hash, Set, Sorted Set, Streams và TTL, có persistence, replication, Redis Cluster/Sentinel và Java clients.  
> **Trọng tâm:** Dữ liệu nhạy cảm trong RAM, replica, RDB/AOF, backup/restore; hạn chế của TTL/xóa; TLS, ACL, mã hóa tại nơi lưu và trong ứng dụng, KMS, logs, retention và phản ứng sự cố.

Một dịch vụ Java đặt hồ sơ người dùng vào Redis trong 10 phút. Sau 10 phút, `GET` trả nil. Dữ liệu đã “được xóa vĩnh viễn” hay chưa? **Không thể kết luận.** Bản ghi có thể đã được nhân bản tới replica, tồn tại trong ảnh RDB tạo trước đó, trong lịch sử AOF, backup/object store, bản restore để kiểm thử, swap/core dump hoặc logs chứa arguments của lệnh. Redis TTL điều khiển **vòng đời logic của key trên một instance**, không tự xóa byte khỏi mọi nơi đã nhận dữ liệu.

Bài này tập trung vào cách **giảm thông tin cần cache**, bảo vệ toàn bộ đường đi và chứng minh giới hạn mỗi lớp bảo mật. Redis tăng tốc cho ứng dụng; nó không thay thế data classification, secrets management, kiểm soát bản sao hoặc chính sách quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ vòng đời key/field từ Java qua Redis primary, replica, persistence, backup và restore.
2. Phân biệt key expiration, logical deletion, memory reclaim và secure/cryptographic erasure.
3. Hiểu rủi ro RAM, allocator, OS swap, core dumps, fork/COW và VM snapshots.
4. Phân tích RDB snapshot, AOF history, Redis 7+ multi-part AOF và Redis OSS 8.10+ `BACKUP`.
5. Nhận diện dữ liệu nhạy cảm trong Redis Cluster, Sentinel, replication và diskless sync.
6. Phân biệt ACL/TLS, disk encryption, backup encryption và application-layer encryption.
7. Thiết kế AES-GCM envelope có AAD, nonce và key rotation trong Java/Jedis.
8. Hiểu tác động mã hóa lên Redis commands, indexes, search và latency.
9. Ngăn lộ dữ liệu qua key names, `MONITOR`, `SLOWLOG`, traces và backup jobs.
10. Xây dựng chính sách retention, xóa theo yêu cầu, restore có reconciliation.
11. Thiết kế lab không dùng dữ liệu thật và runbook khi dữ liệu/backup bị lộ.
12. Kiểm tra bằng chứng ở mỗi lớp, không tuyên bố bảo vệ vượt khả năng thực tế.

## 2. Threat model: dữ liệu ở những đâu?

```mermaid
flowchart TD
    A["Java API / JVM heap"] -->|Redis protocol, nên qua TLS| B["Redis primary RAM"]
    B -->|"Replication stream"| C["Replica RAM"]
    B -->|"RDB snapshot"| D["RDB artifact"]
    B -->|"AOF append / rewrite"| E["AOF base, increments, manifest"]
    C -->|"RDB/AOF trên replica"| F["Replica artifacts"]
    D --> G["Backup / object storage / DR"]
    E --> G
    F --> G
    B --> H["Swap / core dump / VM snapshot"]
    C --> H
    A --> I["Logs / traces / metrics"]
    B --> I
    G --> J["Restore staging / test / region khác"]
```

Hãy hỏi với mỗi mũi tên và mỗi nơi nhận:
- Ai **có quyền** đọc, copy, giải mã, khôi phục hoặc xóa?
- Có mã hóa **trên đường truyền** và **khi lưu trữ** không?
- Có thêm bản sao trong vùng backup/replication không?
- TTL/key deletion của production có điều khiển bản sao này không?
- Retention, data residency, legal hold và kiểm toán thuộc ai?
- Nếu user revoke token hoặc yêu cầu xóa, bản restore có làm dữ liệu xuất hiện lại không?

### 2.1. Nguồn đe dọa

| Đối tượng | Con đường rủi ro |
| --- | --- |
| Client không tin cậy | Redis port lộ mạng, ACL yếu, credential bị đánh cắp |
| App account bị chiếm | Đọc mọi key của namespace/tenant quá rộng |
| Host/VM admin có quyền cao | Process memory, swap, disk, core dump |
| Tài khoản backup/cloud bị lộ | Snapshot/object versions, KMS decrypt |
| Công cụ quan sát | Raw arguments/key/value trong MONITOR, logs, SLOWLOG |
| Pipeline CI/CD | Secret trong env, command line, artifact hoặc job log |
| Staging/DR | Restore production data vào môi trường ít bảo vệ |
| Network attacker | Traffic Redis/replication/backup chưa có TLS |

### 2.2. Mục tiêu bảo mật

**Confidentiality** ngăn người không có quyền đọc data; **integrity** chống thay đổi trái phép; **availability** bảo đảm phục hồi; **retention** tránh lưu lâu hơn mục đích; **auditability** có bằng chứng thao tác; **data residency** giữ đúng region/quy định.

## 3. Dữ liệu logic, vật lý và lịch sử là những lớp khác nhau

```text
SET secret:value <sensitive-value> EX 600
    |
    +-- Primary RAM và client I/O buffers
    +-- Replication stream, replica RAM
    +-- AOF có thể lưu command và argument
    +-- RDB chụp ảnh tại một thời điểm
    +-- Backup, offsite copy, object versions
    +-- Monitoring hoặc JVM memory
    |
TTL hết / DEL / UNLINK
    |
    +-- Key không còn đọc logic qua instance này
    +-- Allocator có thể chưa zeroize memory
    +-- Backup cũ vẫn là backup cũ
    +-- AOF lịch sử có thể còn giá trị trước đó
    +-- JVM, logs, dumps có lifecycle riêng
```

Có ít nhất bốn khái niệm cần tách:
1. **Logical deletion:** không còn key trong current keyspace.
2. **Memory reclamation:** allocator/OS lấy lại allocation/page, không bảo đảm ghi đè zero.
3. **Artifact deletion:** các file RDB/AOF/backup/old versions hết retention hoặc được xử lý theo policy.
4. **Crypto-erasure:** ciphertext không thể giải mã vì key đúng phạm vi đã bị thu hồi/hủy; điều kiện là **không còn bản sao plaintext/khóa** ở đường khác.

Không có lệnh `GET` hay `EXISTS` nào chứng minh được cả bốn.

## 4. Phân loại dữ liệu trước khi lưu Redis

| Loại dữ liệu | Nhạy cảm | Quyết định kiến trúc |
| --- | --- | --- |
| Catalog công khai | Thường thấp | TTL/cache policy và ACL |
| Email, địa chỉ, số điện thoại | PII | Chỉ cache fields cần thiết, mã hóa khi cần |
| Session ID/bearer token | Có thể cấp quyền | Không dùng raw token làm tên key; TTL/revoke |
| OTP/reset code | Ngắn hạn nhưng dễ bị lợi dụng | Cân nhắc HMAC/opaque ID, rate limits |
| Password nguyên văn/private key | Cực kỳ cao | **Không lưu trực tiếp** trong Redis như một cache thông thường |
| Payment card/số dư tài chính | High impact, phạm vi tuân thủ | Tránh cache raw data; dùng DB có thẩm quyền |
| Phân quyền và revoked tokens | Dữ liệu quyết định truy cập | Tránh ra quyết định từ replica stale |
| Streams chứa đơn hàng | Có lịch sử, consumer groups và backup | Gửi opaque order ID, không gửi toàn bộ hồ sơ |
| Search/Vector embeddings, JSON | Có thể mang nội dung/định danh | Phân loại metadata và quyền index |

### 4.1. Minimize thay vì mã hóa mọi thứ

Nếu Java chỉ cần kiểm tra một account đã bật feature X, tránh cache cả hồ sơ chứa PII. Nếu worker chỉ cần `orderId`, Streams nên chứa ID tham chiếu để lấy dữ liệu từ database có quyền kiểm soát hơn. Giảm payload giảm đồng thời rủi ro ở RAM, replica, AOF, backup và logs.

### 4.2. Opaque identifier vẫn có thể là dữ liệu cá nhân

ID có thể vẫn liên kết tới người thật; một opaque session ID có thể là credential. Phân loại theo **khả năng nhận diện/quyền** chứ không chỉ theo hình thức ngẫu nhiên của chuỗi.

## 5. RAM: Redis ACL không mã hóa process memory

Redis thường giữ dataset trong RAM. Redis ACL giới hạn lệnh thông qua giao thức Redis, nhưng **không bảo vệ trước mọi đường đọc host memory**.

Những bản dữ liệu có thể ở:
- Allocator của Redis và các data structures.
- Input/output buffers của Redis clients.
- Replication backlog và output buffers.
- Lua/Functions/intermediate results, Redis modules.
- Child process khi `BGSAVE`/`BGREWRITEAOF`.
- Java heap, serialized byte arrays và network buffers.
- OS swap, core dump, VM snapshot và crash report.

### 5.1. DEL không phải memset

Redis `DEL` xóa key và trả allocations; `UNLINK` xóa logic nhanh rồi giải phóng phần lớn bộ nhớ bất đồng bộ. Allocator có thể giữ lại hoặc tái dùng các block mà không đảm bảo toàn bộ bytes lịch sử đã bị zeroize. Vì vậy `DEL` không là một lệnh “secure wipe” của RAM/SSD.

### 5.2. Fork và copy-on-write

Trong lúc Redis tạo RDB/AOF bằng child process, parent và child có thể chia sẻ các trang nhớ theo cơ chế COW. Child thấy dữ liệu ở thời điểm fork; parent xóa key sau đó **không buộc** snapshot child bỏ nội dung đã chụp. Khi child ghi file, file có thể giữ data trước lệnh xóa.

### 5.3. JVM cũng giữ plaintext

Nếu Java dùng `String` hoặc các bản sao DTO, bộ nhớ JVM, heap dump và logs có thể giữ plaintext ngay cả khi Redis value đã được mã hóa. `Arrays.fill(byteArray, 0)` chỉ làm sạch **một array mà code còn tham chiếu**, không có bảo đảm dọn hết các bản sao do JVM/JCA/GC tạo ra.

## 6. Key names và fields có thể tiết lộ secrets

Ví dụ **không nên làm**:

```text
user:alice@example.test:profile
session:<raw-bearer-token>
reset-password:actual-code
payment:card:...
```

Thay bằng:

```text
profile:tenant-demo:opaque-id-67fd
session:tenant-demo:hmac-tag-3a7e
job:tenant-demo:opaque-id-cc28
```

Ví dụ không chứa secrets thật.

- Đừng đưa email, JWT, reset token, phone hay card number vào tên key.
- Không để dữ liệu nhạy cảm trong field name, Search TAG, Stream channel hoặc hash tag Cluster.
- Nếu cần lookup theo một token ngẫu nhiên, cân nhắc **keyed HMAC digest** thay raw token; SHA-256 không keyed của mã OTP entropy thấp có thể bị brute-force offline.
- Tránh log `GET key` nguyên văn và tránh key làm Prometheus label.
- HMAC key cần được bảo vệ bằng KMS/secret manager, không để trong Redis cùng dữ liệu.

### 6.1. Mã hóa value không mã hóa metadata

Key, TTL, kích thước ciphertext, tên lệnh, access pattern và client identity vẫn có thể lộ với Redis operator. Với Redis Cluster, `{tenant-123}` có thể bị ghi lặp trong nhiều keys, nên chọn hash tag không chứa personal data trực tiếp.

## 7. TTL: hết hiệu lực không đồng nghĩa hết bản sao

`EXPIRE` và `SET ... EX` đặt expiration logic:

```redis
SET lab:security:009:temp "not-a-secret" EX 120
TTL lab:security:009:temp
```

Hệ quả:
- Trước khi hết hạn, key có thể nằm trong snapshot.
- Sau khi hết hạn, Redis không trả value bằng GET thông thường, nhưng memory reclaim không nhất thiết xảy ra cùng thời điểm.
- Replica có cơ chế expiration/replication riêng; lag/failover làm thời điểm quan sát khác nhau.
- AOF lịch sử, backup/VM snapshot và logs không tự đổi retention theo TTL key.
- Khi restore rất muộn, một key có thể bị loại vì expiration time đã qua, nhưng bytes vẫn hiện diện trong artifact gốc được lưu trước đó.

Ví dụ:

```text
10:00 SET user:42:private "demo" EX 600
10:01 BGSAVE fork -> snapshot chứa key
10:02 RDB lưu xong / upload object storage
10:10 TTL hết, GET trả nil
10:20 backup RDB 10:01 vẫn đang được giữ
```

**TTL Redis 10 phút ≠ retention backup 10 phút.**

## 8. Xóa key và những hạn chế quan trọng

| Lệnh | Tác dụng logic | Không bảo đảm |
| --- | --- | --- |
| `DEL key` | Xóa key hiện tại | Zeroize memory, xóa RDB/AOF/backup |
| `UNLINK key` | Xóa key và lazy free | Trả RAM/SSD ngay, xóa snapshot |
| `EXPIRE key n` | Đặt TTL | Quản lý thời gian lưu của AOF/backup |
| `PERSIST key` | Hủy TTL | Là một biện pháp bảo mật |
| `FLUSHDB`/`FLUSHALL` | Xóa hàng loạt keys (nguy hiểm) | Xóa an toàn mọi bytes |
| `BGREWRITEAOF` | Tạo representation mới của current dataset | Xóa artifacts lịch sử đã xuất ra |

Không chạy `FLUSHALL`, `FLUSHDB` hay `DEBUG` trên production chỉ để chứng minh “đã dọn dữ liệu”. Việc này có thể phá availability, gây mất dữ liệu mà vẫn không đạt secure erase.

### 8.1. Xóa token và revoke quyền là hai mục tiêu khác

Nếu bearer token bị lộ, cần ngăn token được chấp nhận trên đường xác thực ngay theo SLA. Đừng chỉ chờ TTL trên một cache có thể stale hoặc replica đang partition. Phải xem lại source of truth, policy revoke, idempotency và fallback fail-closed.

## 9. RDB snapshot là dữ liệu cần bảo vệ như production

RDB là point-in-time snapshot. `BGSAVE` tạo child chụp trạng thái tại thời điểm fork và ghi snapshot ra file. Kẻ có quyền đọc file RDB có thể khôi phục key/values từ ảnh, bất chấp Redis ACL không cho họ dùng `GET` trực tiếp.

### 9.1. RDB không tự được mã hóa vì Redis dùng password

`AUTH`, ACL hay `requirepass` kiểm soát Redis protocol, không biến RDB thành ciphertext được bảo vệ bằng một key KMS. Redis OSS tự quản lý cần đánh giá **disk/volume encryption, object backup encryption hoặc application-layer encryption**.

### 9.2. RDB có thể lưu lâu hơn key

File RDB tạo trước khi `DEL` hoặc TTL hết vẫn có thể chứa value ở thời điểm snapshot. Bản backup được copy khỏi node không bị thay thế khi Redis tiếp tục chạy hoặc ghi RDB mới.

### 9.3. Không download dump thật về laptop để “kiểm tra”

Cần kiểm chứng metadata encrypted-at-rest, backup IAM, integrity và restore drill trong môi trường cách ly. Tải RDB production có PII về máy cá nhân có thể tạo bản sao ngoài hệ thống kiểm soát.

## 10. AOF: lịch sử writes là bề mặt rò rỉ độc lập

AOF ghi những thao tác sửa đổi dữ liệu. Ví dụ:

```text
SET user:42:phone "old-phone"
SET user:42:phone "new-phone"
DEL user:42:phone
```

Current keyspace không còn phone, nhưng AOF incremental/history trước rewrite **có thể còn cả hai phiên bản**. Khi lưu AOF vào backup, object versioning hoặc snapshot volume, dữ liệu lịch sử có thể tiếp tục tồn tại.

### 10.1. RDB và AOF không tương đương

| Khía cạnh | RDB | AOF |
| --- | --- | --- |
| Biểu diễn | Snapshot tại một thời điểm | Các thao tác ghi và cơ chế rewrite |
| Tác động privacy | Giá trị hiện diện lúc snapshot | Có thể có giá trị cũ trước overwrite/delete |
| Cấu trúc | File snapshot | Một hoặc nhiều AOF files theo version |
| Xóa key sau đó | Snapshot cũ không thay đổi | Log cũ/backup không tự được dọn |
| Backup | File RDB hoàn chỉnh, đúng thời điểm | Tập files/manifest nhất quán nếu MP-AOF |

### 10.2. Redis 7+ multi-part AOF

Redis 7+ sử dụng multi-part AOF (MP-AOF) gồm:
- Base file (RDB hoặc AOF format).
- Một hay nhiều incremental files.
- Manifest mô tả tập files thuộc trạng thái backup/recovery.

Không copy riêng một incremental file rồi tuyên bố restorable. Không sao chép MP-AOF tùy ý trong lúc rewrite/manifest đổi; làm theo hướng dẫn backup của version triển khai.

### 10.3. AOF rewrite không xóa mọi lịch sử ở nơi khác

`BGREWRITEAOF` tạo representation gọn từ current state, nhưng old AOF files có thể còn trong backup, snapshots, object versions, log archive hoặc filesystem layers. Storage xóa file không mặc định là secure erase trên SSD/cloud.

## 11. Redis OSS 8.10+ có BACKUP command family

Theo tài liệu Redis hiện hành, từ **Redis Open Source 8.10.0**, nhóm lệnh `BACKUP` tạo bộ **BASE, INCR và manifest** có thể restore nhất quán. Nhóm lệnh liên quan:

```text
BACKUP START
BACKUP STATUS
BACKUP LIST
BACKUP SEAL
BACKUP CLEANUP
BACKUP ABORT
```

Một workflow **được nhà vận hành phê duyệt**:

1. `BACKUP START` mở backup window và tạo BASE.
2. `BACKUP LIST` trả danh sách artifacts được pin.
3. `BACKUP SEAL` chốt INCR + manifest, tạo bộ restorable.
4. Backup system copy đúng artifacts tới kho được mã hóa.
5. Kiểm tra integrity, permissions, archive và restore.
6. `BACKUP CLEANUP` giải phóng artifacts khi bảo đảm copy xong.

**Không coi những lệnh này là có trên mọi Redis.** Phải kiểm tra Redis version, build và compatibility; Redis Cloud/Software thông thường không hỗ trợ trực tiếp nhóm lệnh OSS này theo trang lệnh. Các lệnh quản trị này không phải lab read-only.

### 11.1. BACKUP không tự chứng minh file đã được mã hóa

BASE và INCR vẫn phải có encryption, IAM, retention, integrity và KMS bảo vệ. Manifest/path metadata cũng nhạy cảm. Lệnh tạo backup trực tuyến giải quyết consistency của artifacts, **không** thay mọi security control.

### 11.2. Redis 7+ chưa có BACKUP

Theo tài liệu persistence, backup MP-AOF phải quản lý đầy đủ file set và tránh trạng thái rewrite gây file set không nhất quán. Không sao chép hướng dẫn Redis 8.10 sang một server Redis 7 nếu command không hỗ trợ.

## 12. Replica: bảo vệ mọi bản sao của mỗi shard

Replication giữ bản sao dataset tại replica, thường là **bất đồng bộ**. Replica có RAM, quyền client, khả năng persistence, logs, storage và backup riêng.

```mermaid
flowchart LR
  P["Primary RAM"] -->|"Async replication"| R1["Replica R1 RAM"]
  P -->|"Async replication"| R2["Replica R2 RAM"]
  P --> A["RDB/AOF primary"]
  R1 --> B["RDB/AOF replica"]
  R2 --> C["DR backup hoặc snapshot"]
```

Cần bảo đảm:
- Redis replication links có TLS/xác thực theo policy.
- Replica không public Internet/tenant không có quyền.
- ACL/key patterns và OS permissions phù hợp.
- Backup của replica được phân loại và mã hóa như primary.
- Failover promotion không làm lệch TLS/ACL/backup policies.
- Secret rotation vẫn hoạt động qua reconnect, resync và failover.

### 12.1. Key đã xóa trên primary không có nghĩa replica xóa ngay

Replica có thể lag, network partition hoặc đang full sync; xóa đã ACK trên primary chưa chắc replica đã áp dụng tại thời điểm bạn truy vấn. Và dù key đã được xóa trên replica, **backup cũ vẫn độc lập**.

### 12.2. Sentinel và Redis Cluster

Sentinel là control plane cho primary/replica không sharding. Redis Cluster chia 16.384 hash slots thành shards; mỗi primary/replica giữ dữ liệu của shard tương ứng. Một RDB của P1 **không** là backup toàn cluster. Nhiều snapshot của các shards ở những thời điểm khác nhau không tự tạo global transactionally consistent snapshot.

### 12.3. Resharding

Key có thể chuyển giữa source/destination bằng các cơ chế migration của Cluster; dữ liệu đi qua mạng và có thể xuất hiện trong artifact của cả hai nodes ở các thời điểm khác nhau. Không giả định “key chỉ từng nằm ở một node” khi đánh giá xóa dữ liệu.

## 13. Full sync, diskless replication và traffic nhạy cảm

Khi không thể PSYNC partial bằng replication backlog/history, Redis cần full synchronization, có thể tạo/truyền ảnh RDB của dataset. Cấu hình `repl-diskless-sync` có thể cho child stream snapshot trực tiếp qua network thay vì ghi file RDB trung gian trên primary.

**Diskless ≠ encrypted.** Nó thay cách truyền snapshot nhưng không cấp TLS. Phải kiểm soát client/replica network, encryption và authentication.

```redis
INFO replication
CONFIG GET repl-diskless-sync
CONFIG GET repl-backlog-size
```

Các lệnh chỉ đọc này trên Redis OSS có thể hỗ trợ xác định replication mode, nhưng không chứng minh đường truyền thật đang được mã hóa. Muốn chứng minh cần deployment/cert/network evidence.

### 13.1. Replication backlog cũng có dữ liệu lịch sử ngắn hạn

Primary có backlog/output buffers giữ bytes phục vụ replica. Chúng có thể chứa biểu diễn những writes đã xảy ra; đừng coi việc xóa key đã xóa an toàn mọi bytes trong buffers.

### 13.2. Full sync không thay backup

Ảnh dataset được truyền để replica bắt kịp không mặc định là archive có retention, access audit và restore guarantee. HA và backup/DR là hai đường bảo vệ cần thiết kế riêng.

## 14. RAM ngoài Redis: swap, dumps và hạ tầng

| Nơi có thể chứa dữ liệu | Nguy cơ | Biện pháp |
| --- | --- | --- |
| OS swap | Trang RAM ra disk | Tối ưu RAM, swap encryption/chính sách OS |
| Core dump | Crash snapshot process memory | Giới hạn/disable theo policy, access và encryption |
| Java heap dump | Plaintext và keys trong JVM | Bảo vệ debug/actuator, không xuất tự phát |
| VM/host snapshot | Cả memory/disk được sao chép | Cloud IAM, region, encryption |
| Container/runtime | Host privilege có thể đọc namespace | Hardening/isolation, least privilege |
| Fork COW | Child giữ ảnh dữ liệu tại thời điểm fork | Bảo vệ RDB/AOF và snapshot |
| Support bundle | Logs/diagnostic dumps | DLP/redaction, secure transfer |
| Third-party monitoring | Raw key/value/arguments | Data minimization và RBAC |

Tắt swap có thể giảm một số rủi ro/latency nhưng cũng ảnh hưởng memory sizing; không tự chỉnh sysctl/container runtime từ một bài học. Redis ACL không ngăn host root đọc RAM.

## 15. TLS: bảo vệ dữ liệu đang truyền

Redis OSS có TLS tùy build và cấu hình cho **client connections, replication links và Cluster bus**. Xem toàn bộ:

```mermaid
flowchart LR
 J["Java/Jedis"] -->|"TLS + ACL"| P["Redis primary"]
 P -->|"TLS replication"| R["Replica"]
 P <-->|"Cluster bus TLS"| C["Other Cluster node"]
 P -->|"Encrypted backup transfer"| O["Object storage"]
```

- Java→Redis: xác thực server certificate, hostname và CA; không tắt verification.
- Primary→replica: cần TLS và auth giữa nodes.
- Cluster bus: áp TLS config/phân vùng mạng phù hợp.
- Admin/monitoring connections: giới hạn ACL/TLS.
- Backup/upload/restore: TLS cho object storage/network.
- Sentinel/discovery: bảo vệ endpoints và credentials đúng phiên bản.

**AUTH/ACL không thay TLS.** Ngược lại TLS không thay kiểm soát quyền GET/SET/backup. Đừng đưa password vào command line/shell history hoặc URI được log.

## 16. Mã hóa at rest: bảo vệ đúng trust boundary

| Công nghệ | Giúp bảo vệ | Không tự bảo vệ |
| --- | --- | --- |
| TLS | Traffic trên đường truyền | Admin có quyền đọc RAM/snapshot |
| Volume/disk encryption | Raw block device/SSD bị lấy | Process/user có quyền đọc file khi mount |
| Object storage KMS encryption | Object bytes ở storage | Principal có quyền `GetObject` + decrypt |
| Application-layer encryption | Redis/RDB/AOF/backup chỉ giữ ciphertext value | Lộ key, metadata, app plaintext |
| Tokenization/opaque IDs | Không đưa PII/token raw vào cache | Token vault hoặc mapping bị lộ |
| HMAC lookup | Giảm lộ raw token trong key/index | KMS/HMAC key bị compromise |

### 16.1. Redis OSS RDB/AOF không tự “AES encrypt” bằng ACL password

Redis OSS serialization không phải cơ chế mã hóa payload bằng mật khẩu Redis. Để bảo vệ backup OSS, dùng volume/object/KMS encryption hoặc mã hóa ở tầng ứng dụng; kết hợp IAM, lifecycle và audit.

### 16.2. Redis Cloud khác Redis OSS

Tài liệu Redis Cloud mô tả dữ liệu persistent **được mã hóa at rest**, keys mặc định do cloud provider quản lý và có tùy chọn customer-managed/self-managed encryption keys theo plan. Nhưng backup export, file được tải về, access/unwrap permissions và các bản sao khác vẫn phải được kiểm soát.

### 16.3. Mã hóa không thay access control

Redis mở volume để phục vụ clients, nên admin/app có quyền đọc plaintext (nếu value chưa được mã hóa ở tầng ứng dụng) vẫn có thể đọc dữ liệu. Encryption at rest và least privilege cần được áp dụng cùng nhau.

## 17. Mã hóa payload ở tầng ứng dụng trước Redis

Khi dữ liệu nhạy cảm buộc phải cache, ứng dụng có thể mã hóa **trước khi SET**:

```text
Java:
  authorize tenant / reduce fields
  -> get DEK via KMS envelope design
  -> AEAD encrypt (AES-GCM)
  -> SET ciphertext bytes

Redis RAM / replica / RDB / AOF / backup:
  ciphertext value + plaintext metadata/key/TTL

Java đủ quyền:
  GET ciphertext -> resolve key version -> verify/decrypt
```

### 17.1. Lợi ích

Một người chỉ lấy được snapshot Redis mà **không có key giải mã** không thể đọc value plaintext theo giả định thuật toán và KMS vận hành đúng. Có thể tăng bảo vệ trước việc backup/object storage bị lộ.

### 17.2. Giới hạn

- Key name, length, TTL, access patterns vẫn lộ.
- Java memory vẫn có plaintext; quyền KMS rất nhạy.
- Redis không thực thi trực tiếp `HINCRBY`/`ZINCRBY`/`FT.SEARCH` trên ciphertext để giữ semantics plaintext.
- Tăng CPU/latency và độ phức tạp failure/rotation.
- KMS outage có thể làm cache data không decrypt được.
- Redis không tự bảo đảm integrity/authorization của dữ liệu ở cấp business.

### 17.3. Tránh tự chế mã hóa

Không dùng base64/XOR/“encrypt” bằng SHA-256; không dùng AES-ECB cho dữ liệu cấu trúc; với AES-GCM **không tái sử dụng nonce dưới cùng key**, phải kiểm tra authentication tag và bảo vệ key khỏi source/log/Redis.

## 18. Ví dụ Java AES-GCM với key do KMS cấp

Envelope minh họa: `[version:1][nonce:12][ciphertext+GCM tag]`. Đây là ví dụ **dữ liệu tổng hợp**, không chứa khóa production.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class RedisPayloadCipher {
    private static final byte VERSION = 1;
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_BITS = 128;
    private final SecureRandom secureRandom = new SecureRandom();

    public byte[] encrypt(byte[] plaintext, SecretKey key, String context)
            throws Exception {
        byte[] nonce = new byte[NONCE_LENGTH];
        secureRandom.nextBytes(nonce); // Không trùng với cùng key.
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(context.getBytes(StandardCharsets.UTF_8));
        byte[] sealed = cipher.doFinal(plaintext);
        return ByteBuffer.allocate(1 + nonce.length + sealed.length)
                .put(VERSION).put(nonce).put(sealed).array();
    }

    public byte[] decrypt(byte[] envelope, SecretKey key, String context)
            throws Exception {
        if (envelope.length < 1 + NONCE_LENGTH + 16
                || envelope[0] != VERSION) {
            throw new IllegalArgumentException("Invalid envelope");
        }
        ByteBuffer data = ByteBuffer.wrap(envelope);
        data.get(); // version
        byte[] nonce = new byte[NONCE_LENGTH];
        data.get(nonce);
        byte[] sealed = new byte[data.remaining()];
        data.get(sealed);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(context.getBytes(StandardCharsets.UTF_8));
        return cipher.doFinal(sealed); // Sai tag/AAD -> fail.
    }
}
```

### 18.1. Lưu ciphertext bằng Jedis

```java
import java.nio.charset.StandardCharsets;
import redis.clients.jedis.Jedis;

// pool dùng ACL/TLS, key do KMS/envelope service cấp.
// Các biến dưới đây được inject từ lớp cấu hình đã bảo vệ.
try (Jedis jedis = pool.getResource()) {
    byte[] redisKey = "lab:security:009:{tenant-demo}:profile"
            .getBytes(StandardCharsets.UTF_8);
    byte[] synthetic = "{\"nickname\":\"demo\"}"
            .getBytes(StandardCharsets.UTF_8);
    String aad = "tenant-demo|profile|v1";
    byte[] ciphertext = payloadCipher.encrypt(synthetic, dataKey, aad);
    jedis.set(redisKey, ciphertext);
    byte[] stored = jedis.get(redisKey);
    byte[] decoded = payloadCipher.decrypt(stored, dataKey, aad);
    // Không log decoded hoặc dataKey.
}
```

`pool`, `payloadCipher` và `dataKey` được khởi tạo bên ngoài đoạn minh họa. Để dùng production cần định dạng envelope có **key ID, version/algorithm**, giới hạn số encrypts mỗi DEK, key rotation, nonce policy, tampering tests và lỗi KMS rõ ràng. Dùng AAD để bind ciphertext vào tenant/record context; không dùng AAD như một bí mật.

### 18.2. Nonce và plaintext copies

96-bit random nonce phù hợp nhiều use cases nhưng có xác suất va chạm; cần định mức khối lượng mã hóa/DEK và rotation để kiểm soát rủi ro. JVM/Cipher có thể tạo nhiều byte arrays, nên không hứa một lần `Arrays.fill` làm sạch mọi bản sao.

## 19. Key management và rotation

Một mô hình envelope encryption:

- **DEK (data encryption key):** mã hóa payload.
- **KEK/KMS key:** bảo vệ DEK, điều khiển quyền unwrap.
- **Key ID/version:** xác định key đúng cho ciphertext cũ.
- **Policy:** tenant/record scope, rotation, audit, retention.
- **Key availability:** khi KMS unavailable, ứng dụng cần policy fail-closed/fallback được xác định.

### 19.1. Backup cũ phải có key cũ

Backup tạo khi key v1 đang dùng có thể cần key v1 để restore. Nếu hủy v1 trước khi hết backup retention, restore có thể không giải mã được. Nếu giữ v1 vô thời hạn, exposure tăng. Phải đồng bộ key lifecycle với retention, legal hold và restore drill.

### 19.2. Crypto-erasure có phạm vi

Hủy DEK per-tenant đúng cách có thể làm ciphertext tenant đó không còn đọc được, nhưng:
- Dữ liệu plaintext có thể đã vào logs/exports khác.
- Shared key cho nhiều tenants không thể hủy riêng một tenant.
- KMS key backups và cached unwrap permissions cần được kiểm soát.
- Bản sao đã decrypt không tự mất đi.
- Crypto-erasure không đồng nghĩa secure wipe vật lý.

**Không tuyên bố crypto-erasure là bằng chứng mọi byte đã bị xóa ở mức vật lý.**

## 20. ACL và phân vùng mạng cho hệ thống có PII

Redis ACL (Redis 6+) có thể giới hạn user theo commands và key patterns. Nhưng quyền Redis chỉ là **một lớp**: host admin, backup identity và ứng dụng đã được cấp quyền vẫn có đường đọc dữ liệu khác.

Những nguyên tắc cần dùng:
1. Mỗi service một Redis identity riêng, không dùng chung admin/default account.
2. Chỉ cấp `GET`, `SET`, `HGET`, `XADD`... đúng nhu cầu và key patterns phù hợp.
3. Không cấp `MONITOR`, `CONFIG`, `DEBUG`, `MODULE`, `ACL`, `FLUSHALL`, `SAVE` hoặc backup admin cho account ứng dụng nếu không thật sự cần.
4. Redis endpoint chỉ mở cho trusted networks/services; không đưa trực tiếp ra Internet.
5. Bật TLS, xác minh certificates và bảo vệ credentials bằng secrets manager.
6. ACL của replica và node mới sau failover phải tuân theo policy tương đương primary.
7. Tách quyền Redis data plane, host/volume admin và backup/KMS operations.
8. Có quyền tạm thời kiểu break-glass cho sự cố, kèm approval, expiry và audit.

### 20.1. ACL key patterns không là tenant isolation tuyệt đối

Một pattern quá rộng có thể cho phép đọc dữ liệu tenant khác; ứng dụng có thể tạo sai prefix. Thêm vào đó, một backup của instance dùng chung có thể chứa dữ liệu của nhiều tenants bất kể ACL từng tenant. Khi yêu cầu isolation nghiêm ngặt, cân nhắc tách Redis instance/shard/backup domain.

### 20.2. Ví dụ mô tả quyền, không phải cấu hình để copy

```text
catalog-api:
  GET/SET theo namespace catalog:*
  MONITOR/CONFIG/ACL/backup commands: DENIED

session-api:
  GET/SET/EXPIRE trong namespace session:*
  Không đọc global keys

metrics-agent:
  INFO/health commands được duyệt
  Không có quyền đọc raw payload/backup

backup-agent:
  Quyền đặc biệt theo job, không dùng trong ứng dụng
  IAM/KMS scope tối thiểu và audit
```

Không lấy ví dụ này làm Redis ACL syntax hoàn chỉnh; thực thi cần xác minh commands và categories theo Redis version và tổ chức.

## 21. Logs và tracing: bản sao dữ liệu ngoài Redis

Một hệ thống có encrypted RDB/AOF vẫn có thể lộ raw data qua logs. Đặc biệt `MONITOR` có thể stream commands/arguments; `SLOWLOG` có thể giữ args của lệnh chậm; Java instrumentation có thể log Redis key/value/URI.

| Bề mặt | Dữ liệu có thể lộ | Kiểm soát |
| --- | --- | --- |
| `MONITOR` | Raw command stream, key names, values | Không bật dài hạn, hạn chế quyền |
| `SLOWLOG` | Slow command arguments/keys | Quyền/retention, không export raw |
| Java debug logs | DTO, request body, JWT, exception | Structured redaction, deny sensitive fields |
| OpenTelemetry | `db.statement` hoặc key/arguments | Tên operation, safe attributes |
| `CLIENT LIST` | Service addresses/client names | Access control, không public |
| Core/support bundle | Memory fragments và configs | Secure storage/transfer |
| CI/CD pipeline | Password trong lệnh/env/URI | Secrets manager, no echo, masking test |
| Backup job | Signed URL, object path, KMS identifiers | Logs chỉ metadata an toàn |

### 21.1. Redaction tự động không đủ cho custom data

Redis có thể che một số commands/arguments nhạy cảm theo version, nhưng không biết `SET cache:foo <json-customer>` đang chứa PII. Chặn logging raw payload **ngay tại ứng dụng**; không chỉ kỳ vọng lọc sau khi dữ liệu đã đi tới log aggregator.

### 21.2. Không dùng user ID/token làm metric label

Label có cardinality cao và lưu thông tin cá nhân qua metrics. Dùng `command=GET`, `service=profile-api`, `node_role=primary`, `result=timeout` thay vì raw key hoặc email.

### 21.3. Redis Search/Vector và Streams

`FT.SEARCH` query text, `JSON.SET` payload, `XADD` fields hay embeddings có thể chứa dữ liệu riêng tư. Nếu cần search trên plaintext thì application encryption toàn bộ value có thể mâu thuẫn với yêu cầu; cần review field-level architecture, quyền index, lifecycle và dữ liệu gửi tới embedding model.

## 22. Backup pipeline an toàn từ source đến restore

Một backup phải được bảo vệ trong **toàn bộ chuỗi tạo–chuyển–lưu–giữ–khôi phục**.

```mermaid
flowchart LR
    R["Redis RDB/AOF/online BACKUP"] --> A["Artifact set nhất quán"]
    A --> B["Encryption + integrity"]
    B --> C["TLS upload"]
    C --> D["Bucket/volume: KMS + IAM"]
    D --> E["Retention / offsite copy"]
    E --> F["Restore test cô lập"]
    F --> G["Validation + post-restore reconciliation"]
```

Bộ tiêu chí tối thiểu:
- Tạo backup artifacts **nhất quán** đúng Redis version.
- Không sao chép AOF trong khi rewrite tạo một tập files thiếu manifest.
- Backup role chỉ có quyền cần thiết, không dùng app credential.
- Encryption at rest và in transit; KMS key tách khỏi payload.
- Object storage không public; policy bucket/IAM, access logging, audit decrypt.
- Integrity verification bằng cơ chế checksum/signature/authenticated encryption phù hợp.
- Lưu giữ bản backup khác fault domain, region theo yêu cầu data residency.
- Retention, versioning, immutable protections và legal hold được thống nhất.
- Secure deletion theo lifecycle, kể cả old object versions/snapshots.
- Recovery drills xác minh **restore được** và dữ liệu chỉ được dùng trong môi trường phù hợp.

### 22.1. Mã hóa và integrity là hai kiểm tra khác nhau

Checksum cho biết artifact có thay đổi ngoài dự kiến, không mã hóa secrets. Encryption chống đọc trái phép nếu key/permissions đúng, không thay việc xác minh file set đầy đủ hoặc restore application hợp lệ.

### 22.2. Không để khóa mã hóa cùng quyền với backup

Nếu attacker có cả `GetObject` và `kms:Decrypt`, encryption at rest có thể không còn ngăn đọc plaintext. Tách grants/IAM roles, audit decrypt spikes và cách lưu wrapped DEKs. Không hardcode KMS credentials trong backup script hay CI logs.

### 22.3. Copy snapshot không phải “đã thử khôi phục”

Backup job upload thành công chỉ chứng minh có tệp ở đích. Phải test restore version-compatible, schema, ACL/TLS, key management và kết quả nghiệp vụ; không giả định AOF/RDB không bị corrupt.

## 23. Retention: nhiều đồng hồ cùng chạy

Một record có thể có các vòng đời độc lập:

```text
Redis key TTL        : 15 phút
Replica data         : áp dụng async
RDB backup           : snapshot mỗi giờ
AOF incremental      : tới rewrite/lifecycle
Offsite archive      : 30–90 ngày (minh họa)
Object versions      : theo versioning policy
Java logs            : theo log retention
VM snapshots         : theo backup vận hành
Legal hold           : theo quy trình bắt buộc
```

Đây là ví dụ chính sách giả định, không phải mặc định Redis. **TTL Redis không tự làm giảm thời gian lưu của RDB, AOF, backups, logs hoặc object versions.**

### 23.1. Data inventory theo lineage

Lập bảng cho mỗi loại dữ liệu:
- Source of truth và key namespace.
- Replicas/shards nào có thể chứa dữ liệu.
- Có RDB/AOF không, backup xuất ở đâu, bao nhiêu phiên bản.
- IAM roles được đọc, decrypt, restore.
- Thời điểm xóa và ngoại lệ legal hold.
- Khi khôi phục bản cũ cần reapply deletions nào.

### 23.2. Object versioning và immutable backups

Versioning/immutability giúp chống ransomware nhưng cũng giữ lại bản cũ có dữ liệu đã xóa. Phải có retention/legal/privacy design rõ ràng. Không đặt retention vô thời hạn chỉ vì backup “rẻ”.

## 24. Khi người dùng yêu cầu xóa dữ liệu

Một yêu cầu xóa có thể cần phối hợp:
1. Xác định identity/records liên quan mà không tạo thêm log chứa PII.
2. Xóa hoặc vô hiệu hóa record ở database có thẩm quyền.
3. Xóa cache keys/Stream messages/Search indexes phù hợp.
4. Revoke token/permissions ngay theo risk/SLA.
5. Tạo **tombstone/deletion ledger** bền vững nếu dùng để chống hồi sinh khi restore.
6. Kiểm tra backup retention, encryption key scope và legal hold.
7. Xử lý data exports/analytics/logs theo chính sách áp dụng.
8. Xác nhận cleanup trên các replicas và nodes theo cơ chế chính thức, không ép reset cluster.
9. Ghi bằng chứng timestamp, hệ thống, request ID và trạng thái, không log lại payload.
10. Có workflow exceptions/legal review khi xóa vật lý ngay không khả thi.

### 24.1. Xóa backup chung không phải phản ứng mặc định

Một backup có thể chứa hàng triệu bản ghi, phải giữ cho disaster recovery hoặc legal hold; xóa cả archive để xử lý một record có thể phá RPO/RTO. Cần quyết định với security/privacy/legal/SRE; có thể dùng retention đến hạn, crypto-erasure đúng phạm vi hoặc post-restore deletion controls.

### 24.2. Restore có thể “hồi sinh” dữ liệu

Nếu khôi phục backup hai ngày trước, record đã bị xóa hôm qua có thể xuất hiện lại. Không mở dịch vụ restored ra production trước khi áp dụng deletion ledger và đối soát với nguồn có thẩm quyền.

### 24.3. Định nghĩa đảm bảo chính xác

“Key không còn trả qua GET”, “plaintext không còn giải mã được vì DEK bị hủy” và “mọi byte vật lý đã bị ghi đè trên mọi ổ lưu trữ” **không đồng nghĩa**. Báo cáo tuân thủ phải nói đúng loại kiểm soát đã kiểm chứng.

## 25. Khác biệt Redis OSS, Redis Cloud và Redis Software

| Khía cạnh | Redis OSS tự quản lý | Redis Cloud/Software |
| --- | --- | --- |
| Network/TLS | Tự cấu hình build, certificates, replication/cluster TLS | Provider controls, private connectivity |
| ACL | Redis user/command/key patterns | Có thể thêm RBAC/identity ở control plane |
| RDB/AOF | Tùy config/version, kiểm soát file trực tiếp | Provider persistence/backup options |
| At rest | OS/volume/object encryption hoặc app-level | Redis Cloud mô tả at-rest encryption mặc định |
| Key control | KMS/HSM của tổ chức | Keys do provider quản lý hoặc tùy chọn BYOK theo plan |
| Online BACKUP 8.10 | Theo version/feature Redis OSS | Không suy khả dụng nếu provider không hỗ trợ |
| File/host access | Host/operator có quyền trên artifacts | Provider shared responsibility |
| DR/retention | Tự vận hành | Theo dịch vụ và plan |

**Không** mặc định một lệnh admin hay một cấu hình OSS có cùng hiệu lực/khả năng trên dịch vụ managed. Mỗi kết luận cần version, edition, provider settings và bằng chứng từ chính deployment.

## 26. Java Jedis: bảo vệ dữ liệu ở application boundary

Một service Java nên:
- Lấy Redis credential từ secret manager, không hardcode.
- Bật TLS và xác minh CA/hostname.
- Chỉ gửi fields cần thiết thay vì cả object hồ sơ.
- Tránh raw token/email trong key names.
- Không log `jedis.get` result, Redis URI có password hoặc raw DTO.
- Với dữ liệu nhạy cảm, encrypt value trước khi `SET` hoặc dùng opaque reference.
- Kiểm soát Java heap dumps và debug endpoints.
- Xử lý timeout có retry budget; không biến lỗi thành logs chứa payload.
- Dùng tenant-aware authorization **trước** khi lấy key/decrypt data.
- Dùng metrics theo command/result, không raw key.

### 26.1. Pseudocode log an toàn

```java
long started = System.nanoTime();
try (Jedis jedis = pool.getResource()) {
    jedis.set(redisKeyBytes, encryptedValueBytes);
    metrics.record("redis.set.success",
                   System.nanoTime() - started);
} catch (RuntimeException ex) {
    metrics.increment("redis.set.failure");
    // Không đưa key/value/token/password vào error context.
    throw ex;
}
```

`pool`/`metrics`/`redisKeyBytes` và `encryptedValueBytes` do service cung cấp; đoạn này minh họa nguyên tắc, không phải chương trình biên dịch độc lập. Exception message cũng có thể chứa thông tin kết nối; error exporter phải sanitize.

### 26.2. Khi có Redis Cluster

Một Cluster-aware client định tuyến key tới shard phù hợp; khi `MOVED`/`ASK` hoặc failover, topology có thể đổi. Observability cần phản ánh node/role mà không ghi raw key. Encryption envelope và ACL phải vẫn đúng trên primary mới/replicas.

## 27. Các lệnh quan sát an toàn

Trên **Redis OSS lab riêng** hoặc tài khoản được cấp quyền:

```redis
PING
INFO server
INFO persistence
INFO replication
INFO memory
ROLE
ACL WHOAMI
```

Nếu ACL cho phép:

```redis
CONFIG GET appendonly
CONFIG GET save
CONFIG GET appenddirname
CONFIG GET dir
CONFIG GET tls-port
```

Các lệnh này giúp kiểm tra cấu hình Redis, **không chứng minh** snapshot/object storage thật đã mã hóa hoặc có lifecycle phù hợp. Cần kết hợp IAM, KMS, backup metadata và restore evidence.

### 27.1. Tránh tạo bản sao ngoài luồng

Không download RDB/AOF của production vào laptop để “xem có dữ liệu nhạy cảm không”. Không dump `MONITOR`/`SLOWLOG` raw vào ticket hoặc paste error trace có token. Kiểm tra qua environment được phê duyệt và evidence không chứa payload.

## 28. Metrics bảo mật và bằng chứng kiểm soát

| Nhóm | Tín hiệu | Câu hỏi |
| --- | --- | --- |
| Network | Redis port exposure, TLS errors | Có client ngoài trusted network không? |
| ACL | NOPERM, admin actions, account changes | Quyền có vượt nguyên tắc least privilege? |
| Replication | New replicas, failover, sync events | Node mới có bảo mật tương đương? |
| Persistence | RDB/AOF status, failures | Có artifact mới cần bảo vệ? |
| Backup storage | Object put/get/delete, versioning | Ai đã copy hoặc tải backup? |
| KMS | Decrypt/unwrap spikes, grants/rotation | Có ai giải mã ngoài policy? |
| DR | Restore jobs, region/target environment | Có clone sang môi trường kém bảo mật? |
| Host | Swap/core dumps/VM snapshots | Có bản sao memory ngoài Redis? |
| Logs | DLP cảnh báo raw key/token | Công cụ quan sát có rò rỉ data? |
| Retention | Expired artifacts còn tồn tại | Lifecycle có thực sự được áp? |
| Restore | Integrity/decrypt/TTL/tombstones | Có thể restore mà không hồi sinh data? |

Không coi `CONFIG GET appendonly` là bằng chứng đầy đủ về backup encryption hoặc security của cả cluster.

## 29. Runbook khi nghi Redis bị truy cập trái phép

1. Ghi node/cluster, thời gian, accounts, network source và classes dữ liệu có thể bị ảnh hưởng.
2. Kiểm tra firewall/VPC, TLS, ACL và credentials; khóa exposure theo incident approval.
3. Thu thập metadata/audit logs qua secure channel, **không dump raw data** vào chat/ticket.
4. Kiểm tra replica, backups, DR/test clones và support bundles cùng phạm vi.
5. Đánh giá cần rotate/revoke token hoặc credentials nào, theo thứ tự tránh downtime.
6. Kiểm tra integrity ở nguồn dữ liệu có thẩm quyền nếu có nguy cơ thay đổi.
7. Bảo tồn bằng chứng theo legal/security policy.
8. Khôi phục quyền, mạng, TLS và least privilege có kiểm soát.
9. Theo dõi hành vi bất thường sau containment, kiểm thử lại.
10. Viết báo cáo, cập nhật threat model và retention controls.

Đừng bật MONITOR vô điều kiện trong incident: có thể làm phát sinh thêm stream chứa secrets.

## 30. Runbook khi backup bị tải ra ngoài trái phép

1. Xác định backup IDs, object versions, region, loại RDB/AOF/MP-AOF và phạm vi tenants.
2. Kiểm tra encryption state, KMS grants, ai có quyền decrypt.
3. Truy vết object storage audit, IAM, signed URLs và backup job logs.
4. Thu hồi credentials hoặc quyền bị lộ; đánh giá decrypt keys cần rotation.
5. Kiểm tra khả năng kẻ tấn công có **đủ BASE/INCR/manifest** để restore hay không.
6. Đánh giá plaintext copy, staging/test clones, local exports và old versions.
7. Giữ evidence theo quy trình, không xóa vội làm hỏng điều tra.
8. Phối hợp privacy/legal/incident response về notification obligations.
9. Củng cố access policies, lifecycle, logging và encryption.
10. Thực hiện restore drill, kiểm tra key rotation không phá khả năng DR.

**Mã hóa at rest không vô hiệu hóa rủi ro nếu attacker có cùng lúc ciphertext và quyền KMS decrypt.**

## 31. Lab: vòng đời key bằng dữ liệu tổng hợp

**Chỉ thực hiện trên Redis lab do bạn sở hữu hoặc được cấp phép.** Không dùng production/shared database, không đưa PII/token thật vào các lệnh.

### 31.1. Tạo key lab và đọc TTL

```redis
SET lab:security:009:temporary "synthetic-only" EX 120
HSET lab:security:009:profile nickname demo tier training
TYPE lab:security:009:temporary
TTL lab:security:009:temporary
GET lab:security:009:temporary
```

### 31.2. Quan sát cấu hình không làm phát sinh snapshot

```redis
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET save
```

Nếu bị `NOPERM`, dừng bước đó. Không yêu cầu quyền admin chỉ để làm lab.

### 31.3. Xóa key lab

```redis
UNLINK lab:security:009:temporary
UNLINK lab:security:009:profile
EXISTS lab:security:009:temporary
```

`EXISTS=0` chỉ chứng minh logical state của instance, **không** chứng minh xóa vật lý khỏi RDB/AOF/backup.

### 31.4. Những điều không làm

Không `FLUSHALL`, không tải backup có dữ liệu thật, không tạo core dump hoặc buộc replica full sync, không tắt ACL/TLS, không gửi snapshot ra storage cá nhân và không thử mã hóa bằng keys production.

## 32. Lab: kiểm tra encryption bằng Java dữ liệu giả

1. Tạo một AES test key qua JCA `KeyGenerator`, không hardcode.
2. Encrypt payload tổng hợp bằng AES-GCM với nonce mới.
3. Ghi ciphertext vào Redis lab qua Jedis binary-safe API.
4. GET rồi decrypt với đúng key/AAD, kiểm tra roundtrip.
5. Sửa một byte ciphertext, xác nhận decrypt fail authentication.
6. Dùng AAD tenant khác, xác nhận decrypt fail.
7. Kiểm tra Redis key/TTL/length vẫn là metadata có thể thấy.
8. Không log raw key/value/key material trong test.
9. Xóa đúng lab key sau test.
10. Mở rộng production cần envelope key ID/version và KMS rotation/restore test.

Lab này chỉ xác nhận crypto behavior của code và Redis lưu ciphertext, không chứng minh mọi lớp network/host/backup đã an toàn.

## 33. Tình huống nghiệp vụ thường gặp

### 33.1. Session token

Không lưu raw bearer JWT trong tên key. Có thể dùng keyed digest từ token hoặc opaque random session ID, TTL ngắn và revoke ở authorization path có thẩm quyền. Replica stale có thể làm token đã revoke vẫn được chấp nhận nếu policy thiết kế sai.

### 33.2. Customer profile cache

Chỉ cache fields UI cần; không biến Redis thành shadow database chứa toàn bộ hồ sơ. Opaque key, encryption, audit và deletion ledger phải hoạt động sau backup restore.

### 33.3. Streams job queue

Nếu worker chỉ cần order ID, đừng đẩy full payment/customer payload vào `XADD`. Streams có retention/trim, replica/persistence/backup, không có bảo đảm xóa an toàn dữ liệu lịch sử chỉ bằng `XDEL`.

### 33.4. Search/Vector

Embeddings và text queries có thể tiết lộ nội dung. Nếu encrypt toàn bộ fields, Redis không còn tìm kiếm plaintext theo cách thông thường. Tách search metadata đã được phê duyệt khỏi PII cần encrypt/đặt ở nguồn khác.

### 33.5. Disaster recovery

Restore snapshot cũ có thể hồi sinh record đã xóa sau snapshot. Chỉ mở traffic production sau restore validation, reapply tombstone/deletion ledger và kiểm tra KMS key versions.

## 34. Những nhầm lẫn nguy hiểm

| Nhầm lẫn | Sai ở đâu | Cách đúng |
| --- | --- | --- |
| TTL hết thì mọi bytes đã mất | Backup/log/replica độc lập | Policy retention toàn bộ artifacts |
| DEL zeroize RAM | Allocator không hứa ghi đè | Logical delete != secure erase |
| UNLINK giải phóng toàn bộ memory ngay | Lazy freeing + OS reuse | Không suy từ một GET nil |
| RDB là binary nên không đọc được | Có thể parse/restore | Mã hóa và hạn chế access |
| AOF chỉ giữ value cuối | Lịch sử writes có old values | Kiểm soát AOF/backup lifecycle |
| AOF rewrite xóa old backups | Không thay object versions | Retention riêng |
| Redis 7 chỉ có một AOF | Multi-part AOF/manifest | Backup đúng file set |
| BACKUP Redis 8.10 tự AES encrypt | Backup consistency != encryption | IAM/KMS riêng |
| Redis Cloud mã hóa mọi bản export ngoài cloud | Export có lifecycle khác | Kiểm tra copy destinations |
| Diskless replication nghĩa TLS | Hai đặc tính khác nhau | TLS replication links |
| Replica không có dữ liệu nhạy cảm | Chứa bản sao của shard | Security parity |
| ACL chặn host root đọc RAM | Không áp ở tầng OS | Host hardening |
| TLS mã hóa backup file | TLS chỉ trên đường truyền | Encryption at rest |
| Application encryption che cả key | Key/TTL/length lộ metadata | Opaque key/minimization |
| Base64 là encryption | Chỉ encoding | AEAD và key management |
| SHA-256 OTP ngắn khó brute force | Entropy thấp | Keyed HMAC/secret |
| Hardcode AES key trong Java | Lộ source/images | KMS/secrets manager |
| GCM nonce reuse vô hại | Phá security | Unique nonce/key policy |
| Rotation key không ảnh hưởng restore | Old backups cần old keys | Key retention + drill |
| Encrypted backup không cần IAM | Decrypt-capable principal còn | Least privilege/audit |
| SLOWLOG/MONITOR an toàn để share | Có thể có arguments/PII | Secure telemetry |
| Dev/test restore không nhạy cảm | Production data vẫn là PII | Masking/isolation |
| Xóa production là đủ cho GDPR-like request | DR có thể hồi sinh data | Deletion ledger |
| Xóa mọi backup ngay là đúng | Phá DR/legal hold | Privacy/legal/SRE policy |

## 35. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `GET` trả nil sau TTL không bảo đảm dữ liệu biến mất ở mọi nơi?

**Câu 2.** Phân biệt xóa logic, memory reclaim, artifact deletion và crypto-erasure.

**Câu 3.** `DEL` và `UNLINK` khác nhau gì? Lệnh nào bảo đảm zeroize mọi bytes?

**Câu 4.** RDB snapshot và AOF incremental giữ dữ liệu nhạy cảm khác nhau ra sao?

**Câu 5.** Redis 7+ multi-part AOF cần những file nào?

**Câu 6.** Nhóm `BACKUP` Redis OSS 8.10+ gồm những lệnh nào? Có tự encrypt không?

**Câu 7.** Vì sao child `BGSAVE` có thể ghi key đã được parent xóa sau fork?

**Câu 8.** Replica có thể đọc dữ liệu cũ sau khi primary đã xử lý DEL không?

**Câu 9.** Diskless replication có ngăn đọc lén dữ liệu nếu thiếu TLS không?

**Câu 10.** Một RDB của một Cluster primary có là backup toàn cluster không?

**Câu 11.** ACL, TLS và disk encryption bảo vệ những trust boundaries nào?

**Câu 12.** Payload AES-GCM ciphertext vẫn có thể lộ metadata gì?

**Câu 13.** Vì sao không được reuse AES-GCM nonce với cùng key?

**Câu 14.** AAD gắn tenant/record context đem lại tác dụng gì?

**Câu 15.** Vì sao encrypt value làm khó Redis Hash increments/Search?

**Câu 16.** Lý do nên dùng keyed HMAC cho token lookup thay vì raw token key?

**Câu 17.** Tại sao MONITOR/SLOWLOG không là nơi chứa dữ liệu an toàn?

**Câu 18.** Java heap dumps ảnh hưởng gì dù Redis chỉ lưu ciphertext?

**Câu 19.** Vì sao encrypted backup vẫn nguy hiểm nếu KMS decrypt credential lộ?

**Câu 20.** Key rotation liên quan backup retention thế nào?

**Câu 21.** Sau restore backup cũ, cần bước nào để tránh hồi sinh dữ liệu đã xóa?

**Câu 22.** Có thể dùng một lệnh Redis để chứng minh secure erase mọi bản sao không?

**Câu 23.** Vì sao restore drill là một phần của backup security?

**Câu 24.** Khi xảy ra backup leak, cần kiểm tra những thành phần nào ngoài backup file?

### Đáp án gợi ý

1. Replica, persistence, backups, logs, swap/dumps có vòng đời riêng.
2. Xóa key; giải phóng allocations; hết đời files; hủy key giải mã đúng phạm vi.
3. UNLINK lazyfree; không lệnh nào bảo đảm xóa vật lý mọi bản sao.
4. RDB là point-in-time; AOF có thể giữ nhiều writes, kể cả old values.
5. Base, incremental files và manifest.
6. START/STATUS/LIST/SEAL/CLEANUP/ABORT; không thay IAM/encryption.
7. Child giữ ảnh dataset tại thời điểm fork.
8. Có thể nếu replication lag hoặc node lỗi; backup cũ còn độc lập.
9. Không, cần TLS và authentication.
10. Không; là bản của shard, thiếu global consistent snapshot mặc định.
11. Redis commands; traffic; storage blocks.
12. Key name, TTL, kích thước, patterns, client address.
13. Reuse nonce làm suy yếu nghiêm trọng tính bí mật/xác thực của GCM.
14. Giúp không chấp nhận ciphertext ở ngữ cảnh tenant/record khác.
15. Redis không thấy plaintext để tính toán/index trực tiếp.
16. Tránh lộ credential raw, bảo vệ trước offline guessing khi HMAC key giữ kín.
17. Có thể chứa raw commands/keys/arguments hoặc PII.
18. Plaintext sau decrypt vẫn nằm ở ứng dụng.
19. Attacker có thể giải mã object khi có quyền KMS phù hợp.
20. Backup cũ có thể cần key version cũ; hủy quá sớm phá restore.
21. Reapply deletion ledger, đối soát với nguồn có thẩm quyền.
22. Không; chỉ có thể đưa bằng chứng theo lớp/thiết kế.
23. Xác minh integrity, key availability, access và tính đúng sau restore.
24. KMS grants, object versions, IAM, replica, exports, logs và nơi DR.

## 36. Checklist production

| Hạng mục | Tiêu chí nghiệm thu | Bằng chứng |
| --- | --- | --- |
| Data inventory | Biết fields/secrets/owners và mục đích cache | Classification |
| Key naming | Không raw token/email/PII | Code review/tests |
| Minimization | Chỉ lưu fields cần thiết | Schema review |
| TTL | Phù hợp nghiệp vụ | Integration test |
| Deletion | Không tái xuất records bị xóa sau restore | Deletion ledger |
| Redis ACL | Service accounts least privilege | ACL review |
| Network | Redis/replicas không public | Firewall/VPC evidence |
| TLS | Client/replication/Cluster bus được bảo vệ | Cert/config checks |
| Host | Swap/core dump/debug policies | OS audit |
| Persistence | RDB/AOF được bảo vệ | INFO + disk controls |
| MP-AOF | Backup đủ files, manifest hợp lệ | Restore test |
| Redis 8.10 BACKUP | Chỉ dùng khi version hỗ trợ | Compatibility check |
| At rest | KMS/volume/object encryption | Storage metadata |
| App encryption | AEAD + AAD + version/nonce tests | Crypto tests |
| KMS | Key rotation + access audit | Key policies |
| Backup IAM | App account không đọc backup | Permission tests |
| Backup retention | Có expiry và legal hold exceptions | Lifecycle config |
| DR | Đúng region và security tier | DR topology |
| Logs/tracing | Không raw values/keys/secrets | DLP sample |
| Monitoring | INFO/aggregates, không MONITOR 24/7 | Dashboard |
| Incident | Runbook rò rỉ Redis/backup | Tabletop |
| Restore | Đã test integrity và post-restore cleanup | Drill report |
| Change control | Không tự tắt security để debug | Approval record |

## Tài liệu tham khảo

- [Redis security — TLS, network isolation và authentication](https://redis.io/docs/latest/operate/oss_and_stack/management/security/)
- [Redis ACL — user/command/key pattern permissions](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis persistence — RDB, AOF, MP-AOF và backup](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis BACKUP START — Redis OSS 8.10+](https://redis.io/docs/latest/commands/backup-start/)
- [Redis BACKUP SEAL — đóng băng bộ backup](https://redis.io/docs/latest/commands/backup-seal/)
- [Redis BACKUP LIST — artifacts để sao chép](https://redis.io/docs/latest/commands/backup-list/)
- [Redis BACKUP STATUS — trạng thái backup](https://redis.io/docs/latest/commands/backup-status/)
- [Redis replication — PSYNC, full sync và bản sao dữ liệu](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Cluster specification — sharding và failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis EXPIRE — semantics TTL](https://redis.io/docs/latest/commands/expire/)
- [Redis DEL — logical key deletion](https://redis.io/docs/latest/commands/del/)
- [Redis UNLINK — lazy freeing](https://redis.io/docs/latest/commands/unlink/)
- [Redis MONITOR — stream command/arguments](https://redis.io/docs/latest/commands/monitor/)
- [Redis SLOWLOG — command execution và arguments](https://redis.io/docs/latest/commands/slowlog/)
- [Redis INFO — runtime/persistence/replication metrics](https://redis.io/docs/latest/commands/info/)
- [Redis Cloud encryption at rest](https://redis.io/docs/latest/operate/rc/security/encryption-at-rest/)
- [Redis Cloud self-managed encryption keys](https://redis.io/docs/latest/operate/rc/security/manage-encryption-keys/)
- [Redis Jedis — Java clients](https://redis.io/docs/latest/develop/clients/jedis/)
- [NIST SP 800-57 — key management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-38D — GCM mode](https://csrc.nist.gov/pubs/sp/800/38/d/final)

**Ghi nhớ:** Dữ liệu Redis có thể tồn tại trong **RAM/JVM heap, replica, replication buffers, RDB, AOF, backup, VM snapshots, swap/core dumps và logs**. `TTL`/`DEL`/`UNLINK` chỉ giải quyết **vòng đời logic**, không tự xóa bytes ở các bản sao. RDB lưu ảnh cũ; AOF có thể giữ lịch sử; Redis 7+ có multi-part AOF và Redis OSS 8.10+ có nhóm `BACKUP`, nhưng các cơ chế đó không tự thay encryption/IAM/retention. Để bảo vệ dữ liệu nhạy cảm cần **data minimization, key names an toàn, TLS, ACL, mã hóa at rest/ứng dụng khi cần, KMS/rotation, backup security, retention/deletion ledger, telemetry không chứa secrets, restore drill và incident runbook**. Báo cáo chính xác mức bảo vệ đã kiểm chứng; `GET` trả nil không chứng minh dữ liệu “đã bị xóa vĩnh viễn”.

