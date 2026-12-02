# Cache password verification

Một cụm xác thực có 12 instance phía sau load balancer. Người dùng đăng nhập bằng mật khẩu và MFA trên instance A, sau đó đổi mật khẩu trên instance B. Trong vài giây kế tiếp, instance C vẫn giữ password verifier cũ trong cache. Nếu instance C chấp nhận mật khẩu đã bị thay và cấp một phiên mới, **cache đã biến việc thu hồi credential thành một thao tác không đáng tin**. Nguy cơ còn nghiêm trọng hơn khi mật khẩu cũ đã bị lộ: kẻ tấn công có thể cố đăng nhập qua node chưa đồng bộ, dù thao tác đổi mật khẩu đã thành công trên cơ sở dữ liệu.

**Cache password verification** không phải một thao tác kỹ thuật đơn giản kiểu “lưu kết quả `true` của hàm `verify()` vào Redis”. Cần phân biệt **cache bản ghi verifier**, **cache kết quả xác minh mật khẩu**, **cache trạng thái xác thực/phiên**, **cache metadata tài khoản** và **cache dữ liệu phục vụ rate limiting**. Mỗi loại có yêu cầu nhất quán, an toàn và vòng đời riêng. Đặc biệt, **không được lấy cache hit làm bằng chứng đủ để cấp session đăng nhập** khi credential hoặc các yếu tố xác thực có thể đã bị thay đổi.

Bài **“Cache password verification”** thuộc chương **Hệ thống phân tán**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module giúp nắm cách lưu/xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, work factor, nâng cấp hash và bảo vệ đăng nhập. Bài này tập trung vào **các quyết định cache trong hệ thống xác thực phân tán, đặc biệt là tính nhất quán sau đổi/reset mật khẩu, không lưu bí mật hoặc kết quả verify sai cách, bảo vệ KDF trước quá tải và tích hợp với session/MFA**.

## 1. Cache giúp gì và tại sao bài toán khó?

Một lượt đăng nhập bằng password thường bao gồm:

```text
Client
  -> HTTPS / ingress / WAF
  -> rate limiter / abuse checks
  -> tìm account và credential record
  -> đọc password verifier (algorithm, salt, cost, hash)
  -> password KDF verify (Argon2id/scrypt/bcrypt/PBKDF2)
  -> account state, forced-change, MFA hoặc step-up
  -> tạo session hoặc từ chối
```

Cache có thể giảm **độ trễ truy vấn DB** hoặc tải đọc metadata, nhưng phần tốn chi phí nhất có thể là **password KDF** — chính nó được thiết kế để chậm/đòi bộ nhớ nhằm chống đoán offline. Một DB read mất 1–5 ms trong một môi trường và một phép Argon2id mất nhiều chục hoặc hàng trăm mili giây trong môi trường khác là **ví dụ giả định**, không phải con số benchmark chung. Do đó:

- Cache bản ghi verifier **không loại bỏ** chi phí `verify()` nếu vẫn phải chạy KDF.
- Cache kết quả `verify(password) == true` có thể “nhanh” hơn nhưng **rất nguy hiểm nếu không ràng buộc chặt với credential/version/account/session**, và thường không đáng thiết kế.
- Cache session đã được xác thực đầy đủ là một bài toán **quản lý session/token**, không phải lý do để bỏ password KDF ở một lần đăng nhập mới.
- Cache rate-limit counter có thể giúp chống abuse nhưng phải có **ngữ nghĩa nhất quán, TTL và fail mode rõ ràng**.

**Tối ưu ưu tiên:** đo đúng bottleneck trước, kiểm soát số phép KDF đồng thời, tối ưu đường đọc DB và giảm việc xác minh lại không cần thiết do thiết kế endpoint, thay vì cố cache một câu trả lời bảo mật dưới dạng boolean.

## 2. Năm thứ thường bị gọi chung là “password verification cache”

| Đối tượng cache | Ví dụ | Giá trị hiệu năng | Rủi ro chính | Khuyến nghị |
| --- | --- | --- | --- | --- |
| **Credential/verifier record** | `argon2id PHC + input_policy + credential_version` | Giảm truy vấn DB ở một số thiết kế | Stale password, lộ hash để dò đoán offline | Chỉ khi có yêu cầu rõ, TTL/invalidation và **version freshness** |
| **Kết quả password verification** | `password_ok=true` của account A | Tránh chạy KDF | Replay, bypass đổi/reset, nhầm context/credential | **Không cache xuyên request** cho quyết định login thông thường |
| **Full authentication/session state** | Session ID và `auth_epoch` sau password + MFA | Tránh yêu cầu nhập password liên tục | Token/session cũ vẫn có quyền sau revoke | Dùng session service với revocation/epoch thực thi |
| **Account/identity metadata** | Account lookup, role, status, security policy | Giảm DB read | Stale `disabled`, `force_change`, role, MFA requirement | Đặt freshness theo độ nhạy; không dùng stale state để cấp quyền |
| **Rate-limit/abuse counters** | Số lần thử theo identifier và nguồn | Admission hiệu quả trên nhiều node | Counter mất, phân tán sai, bị bypass khi Redis lỗi | Atomic counters, multi-layer limit và chính sách lỗi |

Phân biệt thêm: **cache dummy verifier** dùng cho tài khoản không tồn tại có thể là một cấu hình hằng có thời hạn dài, nhưng không phải credential của user. Dummy KDF vẫn tiêu RAM/CPU và phải chịu giới hạn trước KDF.

### Điều không nên cache

**Không cache plaintext password**, “mật khẩu đã normalize”, mã MFA, pepper, reset token, recovery code hoặc toàn bộ request body chỉ để giảm số phép hash. Đừng cache `SHA-256(password)` làm khóa truy vấn nhanh: nó tạo một **password-equivalent identifier** và kho dữ liệu có thể hỗ trợ dò đoán ngoại tuyến/đối chiếu mật khẩu phổ biến, đặc biệt nếu không có khóa bí mật và scope ràng buộc.

Một chuỗi Argon2id verifier không phải plaintext nhưng **vẫn nhạy cảm**: ai sở hữu nó có thể dùng để thử đoán password offline. Đưa verifier sang một cache phân tán là **mở rộng nơi tồn tại của dữ liệu bảo mật**, không chỉ là tối ưu latency.

## 3. Mô hình đe dọa trong hệ thống nhiều node

Để chọn chiến lược cache cần liệt kê tình huống đối thủ có thể khai thác:

| Nguy cơ | Ví dụ | Điều cần bảo vệ |
| --- | --- | --- |
| **Stale credential** | Node A còn verifier password cũ sau khi user đổi ở node B | Không cấp session mới bằng credential bị thu hồi |
| **Stale security state** | Cache còn `mfa_required=false` sau khi bật MFA | Không bỏ MFA do dữ liệu cũ |
| **Stale forced-change flag** | Password bị lộ, DB đặt `password_change_required=true` nhưng cache giữ `false` | Không cho full access từ password bị lộ |
| **Cache poisoning** | Cache key sai tenant/account, giá trị do client điều khiển | Không verify theo verifier của account khác |
| **Cache exfiltration** | Redis snapshot/backup chứa hàng triệu PHC | Bảo vệ verifier như dữ liệu mật mã nhạy cảm |
| **Rate-limit bypass** | Node A và B đếm riêng hoặc Redis lỗi thì bỏ limiter | Không mở brute-force online/KDF DoS |
| **Replay positive result** | `verified=true` tồn tại lâu dù password đã đổi | Không lấy quyết định cache làm credential |
| **Session/token stale** | JWT cũ còn hạn sau revoke | `auth_epoch` hoặc revocation check thực sự có hiệu lực |
| **KDF resource exhaustion** | Bot spam nhiều account không tồn tại | Admission, concurrency/queue budget |
| **TOCTOU** | Credential đổi giữa lúc verify đúng và cấp session | Kiểm tra version/epoch và ràng buộc session với trạng thái hiện hành |

Một yêu cầu mới có thể đến bất kỳ node nào, theo các đường kết nối khác nhau và đúng lúc cache chưa được invalidated. Do đó **“eventually consistent sau vài giây” không phải mặc định phù hợp cho mọi quyết định cấp quyền**.

## 4. Điểm xuất phát an toàn: không cache credential cho login nếu chưa cần

Trong nhiều ứng dụng, **đọc password verifier trực tiếp từ authoritative credential store** ở lần đăng nhập là lựa chọn đơn giản và an toàn nhất. Password KDF vốn đắt hơn một truy vấn DB được tối ưu trong nhiều môi trường; cần đo trước khi tăng độ phức tạp.

```mermaid
flowchart TD
    A[Login request đến bất kỳ node] --> B[Rate limiting phân tán và local KDF budget]
    B --> C[Đọc credential từ authoritative DB]
    C --> D[Validate thuật toán, PHC, cost, input policy]
    D --> E[Verify password với salt + cost đã lưu]
    E --> F{MATCH?}
    F -->|Không| G[Từ chối chung, không cấp session]
    F -->|Có| H[Kiểm tra credential_version / auth_epoch / account state]
    H --> I[MFA/step-up và forced-change]
    I --> J{Đủ điều kiện?}
    J -->|Không| K[Restricted context hoặc từ chối]
    J -->|Có| L[Cấp session gắn auth_epoch]
```

Trong sơ đồ này:

1. **Không có cache tích cực cho `verify()==true`**. Password được xác minh trên mỗi lần khởi tạo xác thực bằng mật khẩu.
2. Đường kiểm tra account/security state phải dùng nguồn đủ mới theo chính sách. Nếu đọc replica không đồng bộ, **replica cũng có thể stale ngay cả khi không có Redis**.
3. Mật khẩu đúng chỉ là một yếu tố; MFA, trạng thái account và các biện pháp chống account takeover vẫn được áp dụng.
4. Nếu password bị đổi trong lúc login, phải xử lý **race cấp session** bằng cơ chế phiên bản/epoch và kiểm soát quyền sử dụng session, không chỉ bằng một lần SELECT ban đầu.

**Khuyến nghị:** bắt đầu từ kiến trúc này, đo DB/KDF latency và chỉ thêm cache verifier khi có bằng chứng rõ về lợi ích và có thể định nghĩa điều kiện freshness/revocation phù hợp.

## 5. Vì sao không cache `verify(password)==true`?

Một anti-pattern:

```python
# SAI: cache kết quả password verification làm quyết định đăng nhập.
cache.set(f"password-ok:{account_id}", True, ex=300)

# Request khác, hoặc request từ kẻ tấn công:
if cache.get(f"password-ok:{account_id}"):
    issue_session(account_id)  # BYPASS password hiện tại và MFA!
```

Lỗi không chỉ là TTL dài 300 giây. Bản thân một boolean thiếu:

- **Password candidate cụ thể** đã được verify — lưu boolean theo account cho phép request khác dùng kết quả.
- **Credential version** của lần verify — nếu password đổi, kết quả cũ không còn giá trị.
- **Mục đích/đường xác thực** — login, step-up, reset, forced change là hành động khác nhau.
- **Yếu tố MFA và authentication context** — password MATCH không phải full authentication.
- **Yêu cầu một lần và thời hạn** — kết quả reuse không ràng buộc challenge/session.
- **Kiểm tra trạng thái account hiện tại** — account bị khóa hay có sự kiện compromise phải được áp dụng.

Ngay cả nếu cache key gồm `HMAC(server_key, password)` thay vì hash nhanh công khai, kết quả `true` vẫn có nguy cơ stale, replay, cache-key leakage và tăng phạm vi secret; đồng thời phải quản lý HMAC key/rotation và sự liên kết với credential version. **Không tạo một lớp xác thực bí mật mới chỉ để tiết kiệm một lần Argon2id**, trừ khi có protocol được thiết kế/đánh giá chuyên sâu.

### Cách xử lý yêu cầu lặp khi mạng lỗi

Đừng giải bài toán retry bằng cache `password_ok=true` dùng chung. Nếu ứng dụng cần **idempotency** cho một giao dịch đăng nhập, hãy ràng buộc trạng thái vào **một authentication challenge hoặc flow ID ngẫu nhiên, TTL ngắn, client/session đã xác định, account, credential version và purpose**, và chỉ xử lý lại phản hồi của **đúng giao dịch ấy** trong giới hạn cho phép. Khi credential/epoch thay đổi, flow cũ phải bị từ chối.

**Không lấy kết quả của flow A để xác thực flow B** và không bỏ MFA trong một flow chỉ vì password từng khớp.

## 6. Cache verifier: lợi ích thật và chi phí an ninh

Một bản ghi password verifier có thể chứa:

```text
account_id
password_verifier = "$argon2id$v=19$m=65536,t=3,p=1$..."
input_policy = "utf8-nfc-v1"
credential_version = 12
auth_epoch = 9
password_change_required = false
updated_at
```

**Không được trả trường `password_verifier` ra API profile hoặc log**; không lưu bản sao plaintext password. Nếu đưa bản ghi này sang Redis hoặc memory cache, hệ thống cần giải quyết **hai bài toán độc lập**:

1. **Bảo vệ dữ liệu:** ACL, TLS giữa client Redis–server, encryption/storage/backup policies, giới hạn tenant, không debug/snapshot không kiểm soát; giảm TTL và số nơi giữ verifier.
2. **Bảo đảm tính mới:** invalidate khi change/reset/reissue/recovery/compromise, phân biệt phiên bản và xác minh trạng thái hiện hành trước khi cấp session.

**TTL không đồng nghĩa revocation.** Đặt `ex=30` chỉ có nghĩa bản ghi có thể stale tối đa khoảng 30 giây theo cơ chế TTL lý tưởng nếu không refresh/clock anomaly. Trong 30 giây ấy, một password cũ có thể vẫn verify đúng. Đối với quyền nhạy cảm, ngay cả vài giây không được chấp nhận theo policy.

### Cache lookup là tối ưu, không phải authority bảo mật

Một mô hình khả dụng nếu tổ chức **bắt buộc** cache verifier:

- Cache là lớp đọc hiệu năng; **authoritative DB** quyết định credential/version/epoch.
- Giá trị cache được gắn account/tenant, credential version, algorithm/input policy và TTL có giới hạn.
- Khi đổi credential, transaction DB commit version mới và outbox event để xóa cache.
- **Trước khi cấp phiên từ password MATCH**, hệ thống phải có cách chứng minh credential được verify vẫn là bản hiện hành theo yêu cầu nhất quán.
- Nếu nguồn freshness/version **không thể kiểm tra**, **không fail-open** bằng cách tin bản cache cũ.

Lưu ý: kiểm tra version với primary DB cho mỗi login có thể làm **lợi ích tiết kiệm DB read nhỏ đi**. Điều đó không phải thất bại thiết kế; nó cho thấy verifier cache có thể **không đáng chi phí/phức tạp** trong đường login nhạy cảm. Không được đổi một bảo đảm an ninh thành một giả định “Redis chắc sẽ invalidate kịp”.

## 7. Ví dụ thời gian: stale cache sau password change

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth node A
    participant B as Auth node B
    participant DB as Primary DB
    participant C as Shared cache
    participant X as Attacker/Node C
    U->>A: Đăng nhập với mật khẩu cũ P0
    A->>DB: Đọc verifier H0, version=7
    A->>C: Cache H0/v7
    U->>B: Đổi mật khẩu hợp lệ sang P1
    B->>DB: Commit H1/version=8, auth_epoch=9
    B-->>U: Đổi mật khẩu thành công
    Note over C: Cache vẫn chứa H0/v7 vì event trễ
    X->>C: Lookup H0/v7
    C-->>X: Verifier cũ
    X->>X: Verify P0 MATCH theo H0
    X->>DB: Kiểm tra version/epoch hiện hành
    DB-->>X: version=8, epoch=9
    Note over X: Bắt buộc từ chối kết quả stale, không cấp full session
```

Trong thực tế, đối tượng tấn công gửi request vào một auth node chứ không đọc cache trực tiếp; hình vẽ rút gọn để nhấn mạnh **cache hit + password MATCH vẫn có thể là bằng chứng đã hết hiệu lực**.

### Các mức nhất quán liên quan

| Mức | Điều được bảo đảm | Có phù hợp để chấp nhận password cũ sau reset? |
| --- | --- | --- |
| **Eventual consistency** | Bản cập nhật sẽ đến các bản sao sau một khoảng không xác định | **Không**, nếu yêu cầu thu hồi ngay |
| **TTL-based freshness** | Cache tự hết hạn sau một khoảng | Chỉ khi policy **chấp nhận rõ** cửa sổ stale ấy; thường không cho credential |
| **Read-your-writes trong một phiên** | Người vừa đổi thường thấy dữ liệu mới của họ | Không bảo đảm **attacker trên node khác** không đọc stale |
| **Version guard từ authority** | So credential version/epoch với trạng thái hiện hành | Có thể phát hiện stale, nhưng cần xử lý race giữa guard và cấp session |
| **Transaction/linearizable decision path** | Quyết định credential/revocation có thứ tự tương thích commit | Phù hợp cho thao tác bảo mật cần hiệu lực ngay, tùy datastore |

Không nên gọi Redis pub/sub hoặc cache invalidation “strongly consistent” chỉ vì chúng thường nhanh. Một message có thể đến trễ, thất lạc khi subscriber disconnect, hoặc đến sau bản cache được nạp lại từ replica stale.

## 8. Versioning: `credential_version` và `auth_epoch` làm gì?

Hai phiên bản này liên quan nhưng **không hoàn toàn giống nhau**:

| Trường | Khi nào thay đổi | Nó bảo vệ điều gì? |
| --- | --- | --- |
| `credential_version` | Verifier được thay: đổi/reset password, rehash hoặc migration | CAS, phát hiện bản ghi verifier stale |
| `auth_epoch` hoặc `session_version` | Sự kiện yêu cầu hủy hoặc giảm quyền các phiên hiện có | Chặn token/session thuộc phiên bản xác thực đã bị thu hồi |
| `factor_set_version` | MFA/passkey/recovery factor được thêm/xóa/thay | Phát hiện challenge/flow dựa trên factor cũ |
| `security_event_id` | Cờ compromise/forced-change được đặt hoặc xử lý | Không cho tác vụ cũ xóa tín hiệu sự cố mới |

**Đừng tăng `auth_epoch` tùy tiện khi chỉ nâng cost của cùng password** nếu điều đó buộc tất cả user đăng xuất mỗi lần lazy rehash mà không có chính sách. Ngược lại, với **đổi/reset password hoặc nghi chiếm quyền**, có thể cần tăng epoch để thu hồi phiên; chính sách này phải rõ và nhất quán.

**Không dùng timestamp wall-clock duy nhất thay `credential_version`** nếu timestamp có thể trùng độ phân giải, lệch clock giữa node hoặc bị override. Số version tăng đơn điệu và DB transaction/CAS thường dễ lập luận hơn cho cạnh tranh cập nhật.

### Sau khi kiểm tra version vẫn có race!

```text
T1: Node A verify P0/H0/version=7 -> MATCH.
T2: Node A hỏi DB: version vẫn =7.
T3: Node B đổi password -> H1/version=8, epoch=9 commit.
T4: Node A cấp session theo version=7.
```

Một SELECT tại T2 **không tự bảo đảm** rằng password vẫn là hiện hành tại T4. Cần một trong những phương án phù hợp: serializable/locked decision path, session issuance phối hợp transactional, hoặc **session/token gắn epoch và mọi lần dùng session đều được kiểm tra với trạng thái authoritative đủ mới**. Với phương án epoch, phiên vừa phát từ trạng thái cũ **phải vô hiệu ngay tại điểm kiểm tra quyền sau commit**; nếu resource servers vẫn tin bản epoch cache stale, lỗ hổng lại xuất hiện ở tầng session.

## 9. Invalidation khi đổi mật khẩu: không dựa vào một thông báo

Một triển khai thường muốn:

```text
BEGIN TRANSACTION
    verify quyền change/reset và current state
    UPDATE credential -> H1, credential_version=v+1
    UPDATE account auth_epoch=epoch+1 khi policy yêu cầu
    consume reset grant và clear forced-change đúng event
    INSERT audit + outbox event
COMMIT

Sau commit:
    publish "credential-changed(account_id, new_version)"
    delete/invalidate Redis verifier cache
    revoke refresh/session theo policy
    notify user và monitor
```

Trong mô hình outbox, việc **ghi event vào bảng outbox cùng transaction** giúp worker retry khi publish lỗi. Nhưng **outbox vẫn bất đồng bộ**: không thể tự bảo đảm các node không sử dụng H0 trong thời gian chờ message. Nếu yêu cầu chặn password cũ ngay sau commit, đường quyết định đăng nhập **phải kiểm tra authority/version hoặc có giao thức đồng bộ đáp ứng yêu cầu**.

Đặc biệt:

- **Delete sau commit:** giúp giảm thời gian stale, nhưng không phải guarantee hoàn toàn; request khác có thể nạp lại H0 từ replica chậm.
- **Delete trước commit:** nếu transaction rollback, cache đã mất nhưng DB vẫn H0; thường ảnh hưởng hiệu năng hơn là sai xác thực, song không giải quyết race khi commit thành công.
- **Pub/sub:** thường là tín hiệu tối ưu hóa invalidation, không phải nguồn chân lý.
- **TTL:** là lưới an toàn cho cache rò rỉ invalidation, không là bằng chứng mạnh về quyền truy cập.
- **Write-through:** ngay cả nếu cập nhật cache trong cùng request, **DB và Redis không nằm chung transaction** theo mặc định; cần thiết kế cho partial failure.

Nếu không có chiến lược nhất quán đủ mạnh mà hệ thống yêu cầu thu hồi ngay, **không cache verifier trong đường login** là phương án đáng ưu tiên.

## 10. Redis cache key, TTL và cách tránh trộn tenant

Một cache verifier (nếu được cho phép) cần key và value rõ ràng:

```text
key:
    credential-record:v1:{tenant_id}:{opaque_account_id}

value:
    schema_version
    account_id / tenant_id
    credential_version
    input_policy
    verifier_format / PHC
    cached_at

TTL:
    được chọn theo threat model/capacity
    KHÔNG thay thế version freshness
```

Không lấy email do client nhập trực tiếp làm key không phân vùng tenant nếu có khả năng trùng, Unicode/case folding khác nhau hoặc cache poisoning. Account identity và tenant phải được chuẩn hóa, resolve theo server/repository trước khi truy cập credential. Key phải được bảo vệ khỏi thao tác cross-tenant; **account ID không phải một bằng chứng quyền**.

### Các yêu cầu kỹ thuật

1. **Không để client truy cập Redis credential namespace**. Chỉ auth service với service identity và ACL tối thiểu được đọc/ghi.
2. **Không dùng cache value do client gửi** làm verifier đã lưu. Nhận từ trusted repository, kiểm soát serializer/schema.
3. **Bảo vệ cache network, snapshot, swap/disk, backup và log**, đặc biệt khi chứa PHC verifier.
4. **Giới hạn memory/eviction** để cache không làm Redis cạn bộ nhớ, kéo theo rate limiter/challenge store lỗi.
5. **Không dùng shared key `password_ok:{email}`**; lưu boolean kết quả verify tạo đường bypass.
6. **Không cho cache hoạt động như authoritative store khi DB lỗi** nếu điều đó làm mất khả năng xác nhận credential/epoch mới nhất.
7. **Đừng tin TTL do client đề xuất**. TTL cấu hình ở server, có tiêu chí rủi ro và đo lường.

**Thông thường tách namespace/instance theo độ nhạy và failure domain**: credential cache, rate limiter, session store và các cache nội dung công khai có nhu cầu ACL, persistence và eviction khác nhau. Không nhất thiết mỗi loại phải một cluster, nhưng tránh để eviction của catalog cache khiến toàn bộ rate-limit counters biến mất.

## 11. Kiến trúc có cache nhưng giữ authority khi login

Nếu DB query thật sự là bottleneck, một hướng thỏa bảo đảm **credential freshness** là dùng cache như bản sao tối ưu và **version guard trên nguồn authoritative**. Hướng này đánh đổi thêm DB request nhỏ để tránh phải truyền PHC lớn mỗi lần:

```mermaid
flowchart TD
    A[Login request] --> B[Rate limit + KDF budget]
    B --> C[Resolve account theo authority]
    C --> D[Đọc metadata/version mới nhất từ primary]
    D --> E[Lookup verifier cache theo account+version]
    E --> F{Cache hit đúng version/schema?}
    F -->|Có| G[Dùng verifier cached cho đúng version]
    F -->|Không| H[Đọc verifier bản mới từ primary]
    H --> I[Cache bằng key/version immutable, TTL ngắn]
    I --> G
    G --> J[Validate format/cost + verify KDF]
    J --> K{MATCH và version/epoch còn hợp lệ?}
    K -->|Không| L[Từ chối/retry từ primary trong giới hạn]
    K -->|Có| M[MFA + session issuance gắn epoch]
```

Đường này **vẫn cần cơ chế chống race sau check** như đã phân tích: token/session gắn epoch và resource servers kiểm tra được epoch authoritative. Nếu chỉ kiểm tra version lúc đầu rồi không kiểm tra nữa, password có thể đổi trong khi Argon2id đang verify.

### Caching theo version immutable

Một thiết kế giảm **stale overwrite** là lưu:

```text
credential:{tenant}:{account}:v7 -> H0
credential:{tenant}:{account}:v8 -> H1
```

Khi quyền truy cập mới đã xác định current version =8 từ authority, node không được lấy value v7. Các key cũ có thể đợi TTL hết mà không ảnh hưởng **quyết định chính thức**, với điều kiện mọi luồng auth đều có version guard đúng. Nhưng key v7 vẫn chứa hash cũ trong cache, nên có **rủi ro dữ liệu tồn dư**; cân nhắc xóa ngay sau commit và TTL ngắn.

**Không cố gắng tạo chứng cứ về current version từ cùng cache eventual-consistent** rồi coi đó là bảo đảm. Ví dụ lấy `credential:current-version` từ Redis stale và `credential:v7` từ cùng Redis sẽ dẫn tới cùng lỗi như caching toàn bản ghi.

## 12. Python minh họa: đọc verifier có version guard, không cache kết quả password

Đây là ví dụ **pseudocode tích hợp**, sử dụng những interface giả định `repo`, `verifier_cache`, `limiter`, `kdf_pool`, `session_service`. Nó thể hiện **ràng buộc an ninh** chứ không phải một endpoint copy–paste để triển khai production.

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class PasswordStep(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    STALE = "stale"
    DENIED = "denied"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class CurrentCredentialMeta:
    tenant_id: str
    account_id: str
    credential_version: int
    auth_epoch: int
    security_event_version: int
    account_status: str


@dataclass(frozen=True)
class CredentialSnapshot:
    account_id: str
    tenant_id: str
    credential_version: int
    verifier_phc: str
    input_policy: str


hasher = PasswordHasher()  # Production: inject policy được duyệt.


def verify_password_with_cache_guard(
    tenant_id: str,
    account_id: str,
    candidate_password: str,
    *,
    repo,
    verifier_cache,
    limiter,
    kdf_pool,
) -> tuple[PasswordStep, CurrentCredentialMeta | None]:
    # account_id/tenant_id phải được resolve từ trusted identity store.
    if not limiter.allow_before_kdf(tenant_id, account_id):
        return PasswordStep.DENIED, None

    # Phải đọc metadata/version với consistency đủ mạnh từ authority.
    # Không nhận giá trị này từ Redis eventual hoặc replica lag.
    meta = repo.read_current_security_meta_from_primary(
        tenant_id, account_id
    )
    if meta is None or meta.account_status != "ACTIVE":
        return PasswordStep.DENIED, None

    # Cache key bao gồm immutable credential version.
    cache_key = (
        f"cred:v1:{meta.tenant_id}:{meta.account_id}:"
        f"{meta.credential_version}"
    )
    snapshot = verifier_cache.get(cache_key)

    if (
        snapshot is None
        or snapshot.tenant_id != meta.tenant_id
        or snapshot.account_id != meta.account_id
        or snapshot.credential_version != meta.credential_version
    ):
        snapshot = repo.read_credential_version_from_primary(
            tenant_id, account_id, meta.credential_version
        )
        if snapshot is None:
            return PasswordStep.STALE, None
        verifier_cache.set(cache_key, snapshot, ttl_seconds=30)

    # Policy phải được xác minh theo record: NFC/raw UTF-8/legacy.
    # repo/services bên ngoài ví dụ phải giới hạn input và PHC m/t/p
    # TRƯỚC khi chạy KDF; không pass-through verifier tampered.
    if not repo.verifier_preflight_approved(snapshot):
        return PasswordStep.UNAVAILABLE, None
    try:
        prepared = repo.apply_stored_input_policy(
            candidate_password, snapshot.input_policy
        )
    except ValueError:
        return PasswordStep.DENIED, None

    # Bounded worker pool xử lý KDF, tránh KDF chạy vô hạn.
    try:
        with kdf_pool.acquire():
            hasher.verify(snapshot.verifier_phc, prepared)
    except VerifyMismatchError:
        return PasswordStep.MISMATCH, None
    except (InvalidHashError, VerificationError):
        return PasswordStep.UNAVAILABLE, None

    # CHECK LẠI version/epoch sau khi KDF có thể đã chạy lâu.
    latest = repo.read_current_security_meta_from_primary(
        tenant_id, account_id
    )
    if (
        latest is None
        or latest.credential_version != meta.credential_version
        or latest.auth_epoch != meta.auth_epoch
        or latest.security_event_version != meta.security_event_version
        or latest.account_status != "ACTIVE"
    ):
        return PasswordStep.STALE, None

    # MATCH là password step, KHÔNG phải full login.
    # MFA/forced-change/session tiếp tục do orchestrator.
    return PasswordStep.MATCH, latest
```

### Những giả định không thể bỏ qua

- `read_current_security_meta_from_primary` phải cho độ mới phù hợp; nếu primary DB/authority không khả dụng, **fail closed** thay vì dùng metadata stale từ cache.
- `read_credential_version_from_primary` cần bảo đảm bản ghi cùng account/version thật, không nạp từ replica lag. Metadata và credential snapshot lấy ở hai lần đọc có thể **bị race**; code xử lý bằng điều kiện phiên bản nhưng production có thể cần transaction/snapshot consistency phù hợp.
- `verifier_cache` không lưu plaintext, password candidate, phiên MFA hoặc kết quả `MATCH`. Nó chỉ được dùng làm bản sao của verifier record.
- `repo.verifier_preflight_approved` phải kiểm tra allowlist algorithm, PHC format, cost/resource bounds và kích thước trước Argon2id. `hasher.verify()` tự đọc salt và cost từ PHC, không cần sinh salt mới.
- `repo.apply_stored_input_policy` phải dùng đúng normalization/encoding theo credential (ví dụ `utf8-nfc-v1`); không áp `strip()/lower()` tùy tiện.
- `kdf_pool.acquire()` chỉ đại diện cho admission semaphore; **mọi** đường verify/dummy/hash/rehash phải chịu ngân sách KDF đồng thời thực sự.
- `MATCH` sau check cuối vẫn có race với lần đổi password ở thời điểm tiếp theo. **Session service cần gắn token với epoch và resource server phải từ chối epoch cũ đủ nhanh**; không hiểu kết quả return là “được cấp full session”.
- Ví dụ dùng `PasswordHasher()` mặc định cho tính gọn. Production phải **pin và benchmark cấu hình**, không phụ thuộc thay đổi default library trong các lần nâng cấp.

### Có nên đổi cache sang Redis distributed để chống stale?

**Không đủ.** Chuyển từ local cache sang Redis dùng chung giúp các node thấy một giá trị chung, nhưng nếu Redis chưa nhận event sau commit thì **tất cả node cùng nhận giá trị cũ**. Strong consistency là thuộc tính của **giao thức quyết định quyền và authority**, không phải thuộc tính tự có vì cache tập trung.

## 13. SQL và transactional outbox cho đổi/reset password

Thao tác đổi mật khẩu là nơi cần **ghi nhất quán** trước khi các cache phản ánh thay đổi. Ví dụ thiết kế PostgreSQL tối giản:

```sql
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    input_policy VARCHAR(40) NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE account_security_state (
    account_id BIGINT PRIMARY KEY,
    auth_epoch BIGINT NOT NULL DEFAULT 1,
    security_event_version BIGINT NOT NULL DEFAULT 1,
    password_change_required BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE auth_outbox (
    event_id UUID PRIMARY KEY,
    account_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    credential_version BIGINT NOT NULL,
    auth_epoch BIGINT NOT NULL,
    published_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Lưu ý:** schema này chưa có bảng account/tenant, reset grant, MFA factor, audit ACL, index phục vụ batch hay retention policy. Trong production phải có foreign keys/tenant binding, sự kiện duy nhất, giao thức phát event và phân quyền phù hợp. Bản ghi outbox chỉ nên chứa **metadata**, không chứa password rõ, verifier hoặc token phục hồi.

### Transaction đổi mật khẩu minh họa

```sql
-- Mã giả phối hợp nhiều câu lệnh trong MỘT transaction.
BEGIN;

-- Orchestrator đã xác minh quyền đổi/reset và password mới
-- đã được hash bằng KDF với salt mới, KHÔNG ghi plaintext vào DB.

SELECT credential_version
FROM password_credentials
WHERE account_id = :authorized_account_id
FOR UPDATE;

-- Phải kiểm tra version, recovery grant, account state, forced-change
-- event và chứng cứ hợp lệ TRONG transaction trước UPDATE.

UPDATE password_credentials
SET password_verifier = :new_verifier,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE account_id = :authorized_account_id
  AND credential_version = :expected_version
RETURNING credential_version;

UPDATE account_security_state
SET auth_epoch = auth_epoch + 1
WHERE account_id = :authorized_account_id
RETURNING auth_epoch;

-- Tiêu thụ grant/reset token đúng account/purpose và ghi audit/outbox
-- TRONG CÙNG transaction; kiểm tra row counts và rollback khi lỗi.

INSERT INTO auth_outbox (
    event_id, account_id, event_type, credential_version, auth_epoch
) VALUES (
    :event_id, :authorized_account_id,
    'PASSWORD_CHANGED', :new_credential_version, :new_auth_epoch
);

COMMIT;
```

Nếu CAS/UPDATE trả **0 dòng**, rollback và **không dùng lại** proof/grant cũ như thể thao tác thành công. Sau commit, worker outbox có thể xóa các key verifier cache cũ, thu hồi refresh token và phát thông báo theo cơ chế idempotent. Nhưng **không phụ thuộc worker đã chạy thành công để chặn mật khẩu cũ**: phiên bản authoritative và session epoch vẫn phải kiểm soát quyết định bảo mật.

### Cần quan tâm thứ tự lock

Nếu một transaction khóa `password_credentials` trước rồi `account_security_state`, trong khi giao dịch khác khóa ngược lại, có thể tạo deadlock khi tải cao. Tổ chức nên quy định **thứ tự lock nhất quán** và có retry an toàn cho lỗi transaction, nhưng **retry không được dùng lại một recovery grant đã tiêu thụ mà không kiểm tra lại** hoặc ghi đè credential mới.

Với bản ghi verifier **lazy rehash do đăng nhập** (không phải đổi password thật), transaction thông thường chỉ CAS `password_verifier`, `input_policy`, `credential_version`. Không tự tăng `auth_epoch` hoặc `password_changed_at` trừ khi chính sách đã đánh giá yêu cầu; khác biệt này giúp không tự đăng xuất mọi người mỗi khi cập nhật work factor.

## 14. Redis invalidation: pub/sub, streams, TTL và phiên bản

Một hệ thống có thể kết hợp nhiều cách giảm độ trễ stale:

| Cơ chế | Ưu điểm | Giới hạn |
| --- | --- | --- |
| `DEL key` sau password change | Đơn giản, loại bản ghi được biết | Không bao phủ cache local hoặc race nạp stale sau DEL |
| Redis Pub/Sub | Gửi invalidation gần thời gian thực đến subscribers | Subscriber offline có thể bỏ lỡ message; không phải log bền vững |
| Redis Streams/queue có consumer state | Có khả năng retry/ack theo thiết kế | Vẫn có lag/duplicate/reordering, không tự tạo transaction với DB |
| Transactional outbox | DB change và ghi sự kiện cùng commit | Publish/consume sau commit vẫn asynchronous |
| TTL ngắn | Giới hạn thời gian lưu các key không được xóa | Không chặn ngay cửa sổ stale |
| Immutable key theo `credential_version` | Ngăn ghi đè key version mới bằng bản cũ | Cần current-version authority; key cũ vẫn chứa verifier |
| Version/tombstone có tính đơn điệu | Có thể giúp bỏ event cũ đến trễ | Phải định nghĩa authority và xử lý lost updates |

### Race invalidate–populate

```text
T1: Node A cache miss, đọc replica chậm -> H0/v7.
T2: Node B đổi password ở primary -> H1/v8.
T3: Worker nhận event v8, DEL key trong Redis.
T4: Node A SET cache=H0/v7 sau khi worker DEL.
T5: Node C tiếp tục nhận H0/v7 từ Redis cho đến TTL.
```

**Không giải được chỉ bằng “xóa cache nhanh hơn”.** Hướng xử lý có thể dùng immutable versioned keys và metadata current-version authoritative, compare-and-set theo version, đọc từ primary khi cần bảo đảm mới, hoặc **không cache verifier trong đường quyết định auth**.

Nếu dùng cache key không có version, cần hạn chế **stale fill** (không cho bản cũ ghi lại sau event mới). Redis Lua script hoặc CAS có thể kiểm tra version/tombstone trong **một transaction Redis**, nhưng nếu bản version bên Redis stale do mất sự kiện, nó vẫn không thành authority. **Đừng xem tính nguyên tử nội bộ Redis là nhất quán với DB transaction bên ngoài**.

## 15. Read replica và multi-region: replica cũng là cache theo nghĩa nhất quán

Trong hệ thống nhiều vùng, một cách tối ưu thường gặp là đọc password verifier từ read replica gần người dùng. Điều này có vẻ ít rủi ro hơn Redis, nhưng **replica có thể trễ so với primary**:

```text
Region A primary:
    Password P0 -> P1 đã commit, version=8, epoch=9.

Region B replica:
    Vẫn thấy verifier H0, version=7 trong 400 ms.

Login từ Region B:
    Verify P0 với H0 -> MATCH nếu không guard.
```

Không nên coi “đọc từ SQL” luôn mang tính nhất quán mạnh. Cần làm rõ:

- DB driver đọc **primary**, read replica, cache layer hay follower?
- Có **read-after-write** hoặc **linearizable read** cho credential/security state trong môi trường này không?
- Cross-region failover và topology split-brain có cho hai nguồn cùng nhận ghi password không?
- Mức stale và độ trễ thay đổi trong quá trình mạng đứt/hàng đợi replication lớn thế nào?
- Token được cấp ở region B có bị từ chối ngay khi region A commit auth epoch mới không?

**Quy tắc:** các quyết định bảo mật cần hiệu lực thu hồi ngay phải được neo vào **authority có ngữ nghĩa nhất quán phù hợp**. Có thể sử dụng một home region/leader cho credential và security epoch, hoặc giao thức đồng bộ có kiểm chứng. Không tự hứa “toàn cầu thu hồi tức thì” với replication bất đồng bộ và token được xác minh offline ở mọi nơi.

### Partition và lựa chọn an toàn

Nếu region B mất kết nối tới authority nhưng vẫn giữ credential cache, có hai mục tiêu xung đột: **availability** và **không chấp nhận credential bị thu hồi**. Khi yêu cầu bảo mật đòi freshness, **không được fail-open từ cache cũ** chỉ để tiếp tục login. Có thể trả lỗi tạm thời, yêu cầu thử lại hoặc chuyển tới đường xác thực có authority sẵn sàng; cần tài liệu hóa quyết định availability/security cho từng loại tài khoản.

## 16. Session cache và JWT: một vấn đề gần nhưng khác password verify

Sau khi password và MFA đã hoàn tất, hệ thống thường không muốn bắt người dùng chạy Argon2id trên mọi HTTP request. Đây là vai trò của **session/cookie hoặc access token**, không phải cache kết quả password để đăng nhập lần nữa.

Ví dụ token phiên có thể mang:

```json
{
  "sub": "opaque-account-id",
  "sid": "opaque-session-id",
  "auth_epoch": 9,
  "amr": ["pwd", "otp"],
  "iat": 1000,
  "exp": 1300
}
```

Các con số timestamp chỉ là **ký hiệu minh họa**, không phải thời gian Unix có ý nghĩa cho production. Token phải được ký/xác minh theo giao thức được phê duyệt; đây không phải giấy phép để khách hàng tự gửi JSON rồi đăng nhập.

Khi password đổi:

1. Quyết định **session nào phải bị thu hồi** và khi nào `auth_epoch` tăng.
2. Refresh token/session store được cập nhật hoặc thu hồi theo chính sách.
3. Resource server phải kiểm tra token/session còn hợp lệ, bao gồm epoch/revocation khi cần.
4. Nếu resource server cache epoch trong 60 giây, có thể tiếp tục chấp nhận token cũ trong cửa sổ đó. **Đừng tuyên bố thu hồi tức thì nếu kiến trúc chỉ bảo đảm eventual revocation**.

**JWT stateless không tự bị hủy khi người dùng đổi mật khẩu.** Nếu resource server chỉ xác minh chữ ký và `exp`, token còn hạn vẫn có thể hoạt động đến expiry. Một giải pháp cần cân bằng TTL ngắn, introspection/state check, revocation list, epoch check và availability.

### Đổi mật khẩu và access token đang cấp

Ngay cả khi password verify/epoch check diễn ra gần thời điểm cấp token, một password change có thể commit ngay sau đó. Việc **gắn phiên với epoch** giúp sau commit những request sử dụng token phiên bản cũ bị từ chối tại điểm kiểm tra quyền, với điều kiện epoch lookup thực sự đủ mới. Một cache epoch stale trên gateway sẽ tái tạo nguy cơ cũ trong lớp token.

## 17. MFA, step-up và password hashing là ba bước khác nhau

Cache password verifier hoặc kết quả password MATCH **không** được:

- Biến `password_verified=true` thành `mfa_verified=true`.
- Bỏ qua TOTP/passkey vì người dùng “vừa đăng nhập gần đây” nếu một hành động cần **step-up mới**.
- Cho phép người có password đã lộ gỡ factor thứ hai qua đường reset yếu.
- Dùng recovery token đúng email làm bằng chứng tự động đủ để bỏ mọi MFA khi policy yêu cầu factor độc lập.
- Xóa `password_change_required` chỉ vì lazy rehash đã nâng Argon2id cost.
- Bỏ qua kiểm tra phiên vừa bị thu hồi do incident hoặc account disable.

Một session full-access phải đại diện cho **toàn bộ authentication context** đã được kiểm tra: account, purpose, freshness, các factor đã hoàn thành, thời điểm step-up, security epoch và giới hạn scope. Cache session metadata chỉ được phép nếu sự nhất quán và revocation đúng với mức bảo đảm yêu cầu.

### Challenge/OTP store không phải password verifier cache

TOTP có thể yêu cầu chống dùng lại mã trong cùng time step; WebAuthn cần challenge/transaction state; reset token dùng một lần. Các state này có thể nằm trong Redis hoặc DB nhưng phải có **TTL, atomic consume và account/purpose binding**, không dùng cùng TTL/eviction semantics với credential verifier. Khi Redis lỗi, không mặc định bỏ OTP và chấp nhận password một mình.

## 18. Work factor, cache hit và ngân sách KDF

Password KDF như Argon2id/scrypt cố tình tiêu RAM. Nếu thiết kế cache khiến verifier đọc nhanh hơn nhưng số phép KDF không thay đổi, **chi phí RAM verify vẫn còn**:

```text
Memory cost một phép Argon2id: 64 MiB
Số phép verify KDF đồng thời: 40

RAM làm việc ước tính:
    40 × 64 MiB = 2560 MiB = 2,5 GiB
```

Đây là **vùng nhớ thuật toán ước tính**, chưa tính process heap, DB client, thread stacks, cache client hoặc overhead hệ điều hành. Nếu 200 request cùng đến, một Redis cache hit không bảo vệ khỏi việc 200 phép Argon2id được chạy đồng thời.

Các lớp bảo vệ cần có:

| Lớp | Thực thi | Vì sao cần |
| --- | --- | --- |
| **Rate limit trước KDF** | Theo IP/prefix tin cậy, account/attempted identifier, tenant/global | Ngăn bot kích hoạt vô hạn phép KDF |
| **KDF semaphore/worker pool** | Bounded concurrency theo RAM/CPU và tổng cụm | Tránh OOM và event-loop blocking |
| **Queue có hạn** | Throttle/reject khi backlog tăng | Không giữ vô hạn password request trong memory |
| **Kích thước input** | Giới hạn byte sau policy Unicode và request body | Ngăn payload cực lớn gây phí normalize/encode |
| **Verifier preflight** | Allowlist algorithm/version, `m,t,p` hoặc `N,r,p`/iterations | Ngăn PHC tampered ép cấp phát RAM bất thường |
| **Rehash quota** | Giảm lazy rehash khi tải cao theo policy | Ngăn verify + hash mới gây rehash storm |
| **Metrics và load test** | p50/p95/p99, RAM peak, queue depth, KDF inflight | Chọn cost/concurrency có căn cứ |

**Không dùng cache kết quả verify để tránh thiết kế concurrency KDF.** Nếu chỉ muốn giảm việc phải nhập password ở các request sau, sử dụng session an toàn và bảo vệ session theo chuẩn, không lưu Boolean `password_ok`.

### Rate limiting phân tán và tính nguyên tử

Một limiter dùng Redis nên áp atomic increment/expiry hoặc thuật toán token bucket/sliding window được kiểm thử. Nếu mỗi node tự có bộ đếm 5 lần thử, một bot phân phối đều qua 12 node có thể thực hiện nhiều lần hơn giới hạn dự kiến. Ngược lại, một limiter toàn cụm quá chặt theo IP NAT chung có thể khóa người dùng hợp lệ.

Một sự cố Redis không nên dẫn đến: `if redis_down: allow_every_login()`. Thiết kế một **degraded-mode policy** có giới hạn KDF cứng, request budget và phản hồi tạm thời phù hợp; với luồng reset/MFA nhạy cảm có thể phải từ chối cho tới khi store phục hồi.

## 19. Cache và lazy rehash: tránh rollback verifier

Khi tăng memory cost Argon2id hoặc chuyển bcrypt/PBKDF2 sang Argon2id, một lần login đúng có thể tạo verifier mới. Nếu cache vẫn giữ H0 thì việc rehash cần cẩn trọng:

```text
T0: DB H0/v10; cache H0/v10.
T1: Node A đọc H0/v10 và verify MATCH.
T2: Node B đổi password, DB H2/v11.
T3: Node A hash lại password cũ thành H1.

SAI:
    UPDATE password_credentials SET verifier=H1 WHERE account=A;
    -> H2 bị ghi đè, password cũ sống lại!

ĐÚNG:
    UPDATE ... SET verifier=H1, version=11
    WHERE account=A AND version=10 AND verifier=H0;
    -> 0 dòng; không ghi H1, invalidate cache stale.
```

### SQL CAS cho storage upgrade

```sql
-- Lazy rehash: chỉ chạy khi password đã verify MATCH.
UPDATE password_credentials
SET password_verifier = :new_phc,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :authorized_account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_phc
RETURNING credential_version;
```

**Không cập nhật `password_changed_at` trong lazy rehash** chỉ vì tăng `m` hay đổi thuật toán mà password thật không đổi. Không tự clear flag forced-change, không tự revoke mọi session nếu policy không yêu cầu, và không tự tăng `auth_epoch` gây logout không cần thiết.

Trong cache:

- Version v10 có thể giữ TTL còn lại, nhưng **không được dùng làm bằng chứng hiện hành** sau khi DB ở v11.
- Eviction/invalidation là tối ưu; **CAS ở DB** chặn stale writer.
- Nếu một node có PHC mới với `m=128MiB` nhưng node khác preflight chỉ cho `m<=64MiB`, login sẽ thất bại theo node. Rollout phải **cho mọi node verify được hash mới trước khi bật tạo hash mới**.

**Đừng cache salt/derived hash ở định dạng khác rồi bỏ qua policy tạo verifier**. Nếu record legacy raw UTF-8 chuyển sang NFC sau verify, input_policy và hash phải được cập nhật nguyên tử bằng CAS.

## 20. Pepper và cache: bí mật cấp hệ thống không được nhân bản tùy tiện

Pepper là bí mật tùy chọn có thể tham gia vào scheme password hashing, được quản lý ngoài DB (ví dụ secret manager/HSM) với quyền truy cập tối thiểu. Nếu service dùng pepper:

1. **Không lưu pepper trong Redis credential cache** cùng PHC.
2. Không tạo một `pepper_cache` chung không kiểm soát quyền, dump và rotation.
3. Không bỏ pepper khi secret manager lỗi rồi verify theo đường “không pepper”.
4. Ghi rõ version/key ID và chuẩn hóa input để các node dùng chung scheme được phê duyệt.
5. Có kế hoạch key rotation/availability; **đổi pepper khác với đổi salt hoặc cost**.

Ví dụ lỗi:

```text
if key_manager_unavailable:
    verify_without_pepper(password, stored_hash)  # SAI: fail-open/downgrade
```

Một cache pepper nội bộ memory có thể thuộc thiết kế KMS/HSM client trong các sản phẩm cụ thể, nhưng vòng đời/rotation và quyền truy cập phải được đánh giá; **không mặc định mở rộng bí mật sang mọi node vì muốn giảm network latency**.

## 21. Bảo vệ credential cache khỏi rò rỉ và cache poisoning

Nếu thật sự cần giữ password verifier trong cache, phải xem đó là **dữ liệu mật mã nhạy cảm** dù hash không phải plaintext.

### Bảo vệ dữ liệu

- Chỉ service có quyền mới được đọc/ghi key credential; dùng Redis ACL, TLS/mTLS khi cần, network segmentation và identity giữa service.
- Cấu hình backup/snapshot/RDB/AOF/logging theo threat model; tránh lưu credential cache lâu hơn DB nguồn. Cần hiểu Redis persistence có thể giữ bản sao hash sau khi key đã hết TTL.
- Không gửi full PHC qua error monitoring, distributed tracing, request-body capture hoặc debug endpoint.
- Không cache plaintext password, normalized password, OTP, reset token, recovery code hoặc secret pepper.
- Không đưa verifier vào một cache dùng chung với analytics/reporting hoặc tenant có quyền truy cập rộng.
- Xác định TTL và memory eviction, tránh cache chứa bản ghi stale vô thời hạn vì bug refresh.

### Kiểm soát integrity

- Cache key phải ràng buộc tenant/account/version; value cũng phải tự mô tả và được validate khi đọc.
- Không tin client có thể sửa header, cookie hoặc query để chọn `credential_version`, algorithm, salt hay work factor.
- Phân quyền write: chỉ auth/repository layer được populate cache từ authoritative source.
- Phòng **stale event reorder**: không để invalidation v7 ghi đè state v8 hoặc tự đưa key v7 trở lại dùng làm current.
- Nếu cache trả value sai schema, thiếu metadata, sai tenant hoặc không có khả năng kiểm tra freshness, **bỏ cache hit** và dùng authority, không fail-open.

**Kẻ tấn công lấy được Redis credential cache có thể có thêm một bản password verifier database để crack offline.** Việc dùng một KDF mạnh và salt riêng vẫn cần thiết, nhưng không xóa trách nhiệm giảm phạm vi lưu hash.

## 22. Tối ưu hiệu năng an toàn hơn cache kết quả verify

Trước khi đầu tư vào một giao thức cache credential có nhiều điểm cần chứng minh, hãy xem các lựa chọn ít rủi ro:

| Phương án | Khi nào hữu ích | Điều vẫn phải kiểm tra |
| --- | --- | --- |
| **Connection pooling cho DB** | DB connect/handshake là bottleneck | Độ mới đọc primary, transaction và timeout |
| **Index/lookup tốt hơn cho account** | Query theo identifier chậm | Không lộ username/email trong index/cache tùy tiện |
| **Giảm số query phụ không nhạy cảm** | Nhiều lần lấy profile/config lặp | Security state vẫn phải có freshness phù hợp |
| **Coalesce cùng một request nội bộ** | Một request gọi cùng repository nhiều lần | Không chia sẻ `verified=true` giữa hai request |
| **Bounded KDF pool và admission** | CPU/RAM bị quá tải bởi burst | Không giảm work factor mất kiểm soát |
| **Session đã hoàn tất MFA** | Ứng dụng yêu cầu lại password trên mọi API | Revocation/epoch, cookie security, step-up |
| **Read replica cho metadata ít nhạy cảm** | Profile/setting ít cần tức thì | Không dùng replica stale làm authority reset/MFA |
| **Phân tách worker KDF** | Event loop bị chặn bởi hash đồng bộ | Không gửi plaintext qua queue bền vững, giới hạn RAM |
| **Benchmark và chỉnh cost** | Latency vượt budget | Không hạ cost chỉ vì áp lực bot; cân bằng bảo mật/capacity |
| **Giảm lazy rehash khi load cao** | Sau rollout work factor mới gây double KDF | Không dừng các yêu cầu thay password do lộ bí mật |

### Request-scoped memoization khác cache authentication

Một handler có thể đọc `CurrentCredentialMeta` một lần rồi truyền object đó giữa các hàm **trong cùng một request**. Đó là tối ưu truyền dữ liệu nội bộ, nhưng **không có nghĩa dữ liệu trở nên authoritative mãi cho đến cuối request**. Sau một phép KDF kéo dài, vẫn cần xét race với thay đổi credential/security epoch trước khi cấp quyền.

Nếu hai coroutine của cùng một request gọi lặp một phép verify giống nhau, có thể thiết kế **single-flight scoped bên trong request** để không chạy KDF hai lần; nhưng việc lưu plaintext candidate trong map, chia sẻ kết quả giữa request hoặc bỏ qua policy khác đều tạo rủi ro. Với đa số ứng dụng, đơn giản hóa orchestration để **mỗi password step chỉ gọi KDF một lần** dễ kiểm chứng hơn.

### Cache “password verification success” ở đâu là hợp lý?

Sau khi authentication thành công, **session đã được phát có thể đại diện cho kết quả xác thực đầy đủ** trong một thời gian hữu hạn. Đó là session design với token/cookie, scope, MFA state, expiration và revocation, chứ không phải cache một kết quả hàm `verify()` có thể được dùng để khởi tạo những session mới bất kỳ.

## 23. Observability: đo cache hit không đủ để chứng minh an toàn

Một dashboard chỉ có `cache_hit_ratio=99%` có thể rất đẹp trong khi password cũ vẫn được chấp nhận ở một vùng sau reset. Cần metrics biểu diễn **tính đúng đắn và chi phí**, không chỉ throughput.

| Metric/sự kiện | Giá trị | Không thu thập |
| --- | --- | --- |
| `verifier_cache_hit/miss` | Xem cache có thực sự giảm DB read | Plaintext/password candidate |
| `stale_credential_detected` | Đếm trường hợp cached version cũ | Full PHC hoặc hash |
| `credential_version_guard_latency_ms` | Chi phí freshness check | Token/session bí mật |
| `auth_epoch_mismatch_total` | Đo phiên bị thu hồi đến gateway | Nội dung JWT đầy đủ |
| `credential_invalidation_lag_ms` | Đo độ trễ event sau commit | Credential value |
| `outbox_queue_lag` / `outbox_retry` | Phát hiện worker chậm/lỗi | Reset grant/OTP |
| `rehash_cas_conflict_total` | Phát hiện race change/reset/rehash | Verifier cũ/mới |
| `kdf_inflight` / `kdf_queue_depth` | Ngân sách CPU/RAM | Password trong queue snapshot |
| `password_verify_duration_ms` theo policy | Benchmark Argon2id/legacy | Raw/normalized secret |
| `rate_limit_denied_total` | Chống online abuse | Địa chỉ định danh rõ không có nhu cầu |
| `redis_auth_error/unavailable` | Phát hiện failure domain | Redis payload nhạy cảm |
| `login_after_reset_denied` | Kiểm tra rằng stale credential không tạo phiên | Nội dung password cũ |

**Các nhãn metrics phải hạn chế cardinality và dữ liệu cá nhân.** Không đưa `account_id` hoặc email làm nhãn Prometheus mặc định cho mỗi request; nếu cần điều tra account cụ thể, dùng audit store có ACL/retention phù hợp.

### SLO gắn với bảo mật

Ví dụ các mục tiêu có thể xác định theo policy tổ chức:

- “Không có trường hợp cấp full session bằng credential đã bị thu hồi, theo mô hình đồng bộ và test concurrency được phê duyệt.”
- “Không có request KDF vượt ngân sách memory/CPU/concurrency được cấu hình.”
- “Sau password reset, resource server thực thi `auth_epoch`/revocation theo cơ chế được mô tả, có test xác nhận.”
- “Cache outage không chuyển hệ thống sang xác thực không cần password hoặc bỏ MFA.”
- “Không có plaintext password/full PHC trong log/tracing.”

Các mục tiêu này cần **được kiểm chứng** bằng test, audit và đo lường; không thể suy trực tiếp từ p99 latency hoặc cache hit ratio.

## 24. Thiết kế triển khai và rollback

Nếu nhóm phát hiện credential DB read thật sự là nút thắt và đã chứng minh một chiến lược cache an toàn, nên rollout có thứ tự:

1. **Xác định contract nhất quán:** password change/reset, disable account và MFA recovery phải có hiệu lực khi nào? Có chấp nhận cửa sổ stale nào không?
2. **Đo baseline không cache:** DB latency, Argon2id/scrypt cost, nguồn request, p95/p99, peak RAM và số lần query thực tế.
3. **Định nghĩa authority và epoch:** primary credential store, nơi ghi `credential_version`, `auth_epoch` và quy tắc session consumption.
4. **Xác định dữ liệu được phép cache:** tốt nhất metadata không nhạy cảm; nếu PHC, phải có phê duyệt bảo mật, ACL và TTL.
5. **Triển khai version guard và fail-closed path trước:** test stale verifier, DB outage, Redis outage, event delivery trễ.
6. **Canary ở một phần traffic/region**, đo stale detect, Redis/DB load, p99 và KDF inflight, không chỉ cache hits.
7. **Chạy chaos/concurrency tests**, gồm cache poisoning, invalidation reorder, read replica lag, cross-region partition và race password reset–login.
8. **Mở dần rollout** khi session epoch/revocation bảo đảm như thiết kế, và có giám sát các event bất thường.
9. **Rollback an toàn:** tắt đọc verifier cache và chuyển về authoritative DB read. Không đổi parser/cost/algorithm của verifier hoặc cho session cũ bypass policy.

### Rollback không nên để lại đường xác thực lạ

Nếu cache mới lỗi, rollback nên **chọn lại đường đọc verifier trực tiếp** và giới hạn tải theo khả năng DB. Không thay bằng:

```python
# SAI: fallback khi Redis lỗi.
if cache_unavailable:
    return password_ok_from_last_attempt
```

Nếu DB primary lỗi cùng lúc Redis còn bản ghi, chính sách phải quyết định có cho **đăng nhập mới** hay không theo yêu cầu bảo mật. Đối với hệ thống cần revoke ngay, **không nên cấp phiên mới từ bản verifier cũ không kiểm tra được**. Session đã phát từ trước có thể có chính sách availability khác, nhưng không được dùng nó để bypass credential/reset revocation.

## 25. Bộ kiểm thử tính nhất quán và bảo mật

Kiểm thử nên chạy trên nhiều node, có công cụ mô phỏng độ trễ mạng và race, chứ không chỉ một hàm cache `get/set`.

```text
01. Cache miss -> đọc primary credential, verify KDF đúng.
02. Cache hit cùng version -> vẫn chạy KDF, không dùng cached boolean.
03. Cache hit verifier cũ sau password change -> phát hiện STALE.
04. Password cũ sau reset đã commit -> không cấp full session.
05. Password mới sau reset -> verify đúng trên mọi node được hỗ trợ.
06. Cache hit đúng PHC nhưng account disabled -> không cấp session.
07. Password-change-required flag vừa bật -> không bị stale cache bỏ qua.
08. MFA vừa bật trên node khác -> password MATCH không tự bỏ MFA.
09. Token/session epoch cũ -> resource server thực sự từ chối.
10. JWT vẫn còn hạn nhưng epoch đã tăng -> không chấp nhận nếu policy revoke.
11. Request login đang verify thì password reset commit -> phiên cũ không dùng được.
12. Hai password reset đồng thời -> chỉ transaction hợp lệ commit.
13. Lazy rehash với password change concurrent -> CAS không ghi đè.
14. Invalidation bị trễ -> version guard vẫn từ chối H0.
15. Pub/sub subscriber offline -> không làm cache stale thành authority.
16. Redis DEL rồi stale SET từ replica -> không cấp phiên với version cũ.
17. Event v9 đến trước v8 -> không rollback current-version metadata.
18. Redis reconnect -> không tin cache cũ nếu freshness không kiểm chứng.
19. Read replica lag sau reset -> không dùng làm primary auth authority.
20. Cross-region partition -> theo policy không fail-open.
21. Credential cache sai tenant/account -> reject, không verify nhầm.
22. Cache value sai schema/PHC malformed -> fail closed.
23. PHC m/t/p vượt budget -> chặn trước KDF, không OOM.
24. KDF pool bão hòa -> bounded wait/reject, không mở worker vô hạn.
25. Redis limiter unavailable -> fallback policy kiểm soát tải.
26. Bot thử nhiều identifier không tồn tại -> giới hạn dummy KDF.
27. Cache chứa full PHC -> ACL/backup/network được bảo vệ theo policy.
28. Log, tracing, metrics -> không chứa plaintext, PHC, pepper, reset token.
29. Cache eviction do memory pressure -> auth vẫn đúng qua authority.
30. TTL hết hạn -> nạp bản hiện hành, không tái dùng event cũ.
31. Logout hoặc revoke session -> cached session không còn quyền.
32. MFA challenge/recovery code -> atomic single-use, không trộn cache boolean.
33. Input Unicode legacy -> verify theo stored input_policy, không đổi ngầm.
34. Bcrypt/PBKDF2 legacy -> dispatcher đúng algorithm, không fallback SHA-256.
35. Rollback verifier cache -> login qua primary vẫn hoạt động.
36. Multi-node canary -> cache correctness không lệ thuộc node may rủi.
```

### Cách kiểm thử race có thể tái hiện

Một test tích hợp có thể dùng **barrier** giữa các bước:

```text
1. Tạo account với password P0, H0, version=7, epoch=8.
2. Cho node A lookup verifier H0 từ cache, tạm dừng trước verify.
3. Node B hoàn tất đổi sang P1: commit H1/version=8, epoch=9.
4. Cho node A tiếp tục verify P0 (MATCH theo H0 cũ).
5. Node A phải thấy version/epoch stale và KHÔNG cấp quyền.
6. Nếu token v8 đã được tạo trước commit, resource server phải
   từ chối sử dụng token sau khi epoch=9 có hiệu lực theo policy.
7. Node C xác minh P1 thành công và hoàn tất MFA hợp lệ.
```

**Không cần biết mật khẩu thật** để test: dùng password tổng hợp chỉ tồn tại trong môi trường test. Phải phân biệt sự cố user phải retry do race với **lỗi bảo mật** khi hệ thống cấp quyền từ credential đã bị thu hồi.

## 26. Tình huống thực tế

### Tình huống A — Cache `password_ok` theo account

Developer cache `password_ok:user42=true` sau khi user42 đăng nhập. Một request khác chỉ cần gửi `user42` là API thấy cache hit và cấp phiên.

**Phân tích:** kết quả verify thiếu candidate/context, bị replay và bypass password. **Xóa cơ chế này**; mỗi login bằng password phải verify candidate, hoặc sử dụng session đã xác thực với token và revocation độc lập.

### Tình huống B — Password reset nhưng Redis vẫn giữ verifier cũ

Người dùng reset P0 sang P1, DB đã cập nhật. Redis còn H0 và một node chưa nhận invalidation.

**Phân tích:** không được chỉ dựa vào TTL. Đường login phải xác minh credential version/epoch authoritative; trong trường hợp không bảo đảm freshness, đọc trực tiếp primary hoặc từ chối tạm thời.

### Tình huống C — Đã xóa cache nhưng stale fill ghi lại

Node A đọc H0 từ read replica trước khi reset, rồi treo. Node B reset và xóa cache. A tiếp tục ghi lại H0.

**Phân tích:** delete không giải quyết stale populate. Dùng immutable versioned keys + authority version hoặc transaction/conditional update, không cấp quyền từ dữ liệu stale.

### Tình huống D — Redis dùng chung giữa rate limit và catalog

Catalog cache tăng đột biến làm Redis eviction nhiều key; bộ đếm thử password cũng biến mất. Bot có thể tiếp tục thử.

**Phân tích:** tách failure domains/namespace/eviction theo mức nhạy cảm, bảo vệ limiter và bounded KDF pool. Không để cache nội dung công khai có quyền phá kiểm soát login.

### Tình huống E — Session epoch bị cache quá lâu

Đội auth tăng `auth_epoch` sau password reset, nhưng gateway cache epoch trong 5 phút. JWT cũ vẫn gọi API được.

**Phân tích:** bảo đảm revoke thực tế chỉ mạnh bằng nơi gateway kiểm tra. Cần cơ chế authoritative hoặc bound được phê duyệt; không hứa logout tức thì nếu gateway vẫn chấp nhận epoch cũ.

### Tình huống F — Một DB replica phục vụ login gần user

Primary ở region A đã commit password mới; replica B trễ 700 ms. User gửi login tới region B bằng password cũ.

**Phân tích:** vấn đề stale không chỉ thuộc Redis; replica cũng là nguồn đọc thiếu freshness. Với bảo mật cần thu hồi ngay, dùng primary/strong-consistency authority cho quyết định cấp quyền.

### Tình huống G — Cache hit tăng nhưng p99 không giảm

Sau khi cache PHC, DB QPS giảm rõ nhưng login p99 gần như không đổi. Phép Argon2id vẫn chiếm phần lớn latency.

**Phân tích:** cache không tối ưu đúng nút thắt và tạo thêm rủi ro chứa verifier. Có thể bỏ cache, tối ưu admission/KDF concurrency, profile DB và session architecture dựa trên dữ liệu thật.

### Tình huống H — Lazy rehash lưu PHC cũ đè password mới

Node A verify H0 rồi tính H1 để tăng work factor; node B reset password thành H2. Node A ghi H1 không dùng CAS.

**Phân tích:** lỗi race độc lập với cache. Cần CAS theo credential version và old verifier, không ghi lại H1 nếu password mới đã commit.

### Tình huống I — Pepper bị lưu cùng Redis verifier

Để không phải gọi secret manager, app lưu pepper bên cạnh PHC trong Redis. Một backup Redis bị lộ.

**Phân tích:** đã gộp hai lớp bí mật vào cùng một failure domain. Pepper phải được quản lý riêng theo secret/HSM policy và rotation. Không cache pepper cạnh verifier.

### Tình huống J — Thêm MFA nhưng cache account state không cập nhật

Người dùng bật TOTP. Node A giữ `mfa_required=false` trong local cache một phút và chấp nhận password-only.

**Phân tích:** trạng thái MFA là security state, không được coi như profile metadata eventual nếu policy yêu cầu hiệu lực ngay. Factor/version check cần nguồn đủ mới và session flow tương ứng.

### Tình huống K — DoS từ dummy verifier sau tăng work factor

Để che account enumeration, API verify dummy Argon2id 128 MiB cho tất cả email không tồn tại. Bot gửi hàng nghìn identifier mới.

**Phân tích:** cache dummy verifier không giảm memory cost tính lại; phải limit trước KDF, bounded worker budget, đo availability/timing và không cấp phát không giới hạn.

### Tình huống L — Cache outage làm dịch vụ “bỏ kiểm tra password”

Khi Redis không thể kết nối, code fallback trả `verified=true` để giảm gián đoạn đăng nhập.

**Phân tích:** đây là fail-open nghiêm trọng. Chuyển sang đọc DB authoritative trong ngân sách hoặc từ chối tạm thời; không cho cache outage biến thành bypass authentication.

## 27. Bảng kiểm kiến trúc trước production

| Câu hỏi | Điều kiện đạt |
| --- | --- |
| Đã phân biệt credential cache, auth-result cache và session store chưa? | Không dùng `password_ok` cached để cấp session |
| Có đo bottleneck DB so với password KDF không? | Biết lợi ích cache có đáng rủi ro hay không |
| Password verifier được coi là dữ liệu nhạy cảm không? | ACL/TLS/backup/retention và không đưa vào log |
| Có tránh lưu plaintext/normalized password/HMAC secret trong cache không? | Không tạo kho mật khẩu hoặc password-equivalent digest |
| Có authoritative credential source rõ ràng không? | Không dựa eventual Redis làm current version |
| Có `credential_version` cho mọi đổi/reset/rehash không? | Detect stale, CAS tránh overwrite |
| Có `auth_epoch`/revocation cho session khi cần không? | Resource server từ chối token epoch cũ |
| Có kiểm thử race verify–reset–issue token không? | Không cấp quyền từ credential đã stale |
| Có đọc primary/strongly consistent source cho security state không? | Không nhầm read replica lag thành dữ liệu hiện hành |
| Invalidation có outbox/retry/idempotency không? | Event chậm/lost không phá tính đúng đắn |
| Có xử lý race DEL–SET và event out-of-order không? | Cache versioned/tombstone hoặc bỏ cache |
| Có tách tenant/account/version trong cache key không? | Không cache poisoning/cross-tenant |
| Có preflight algorithm/cost/input policy trước KDF không? | Không cho PHC tampered gây OOM |
| Có rate limit và KDF worker cap theo cụm không? | Cache hit không đồng nghĩa resource protection |
| Có dummy verifier strategy và limiter không? | Không lộ account hoặc gây KDF DoS |
| Có bảo vệ MFA/forced-change/security event state không? | Password MATCH không tự bỏ MFA |
| Có rehash CAS và không xóa cờ compromise không? | Storage upgrade không khôi phục mật khẩu cũ |
| Có fail-closed khi Redis/DB/KMS unavailable không? | Không bỏ qua password, pepper, MFA hoặc epoch |
| Có chaos test cross-region/replica lag không? | Biết ngữ nghĩa consistency khi network partition |
| Có metrics stale, invalidation lag, epoch mismatch không? | Đo đúng tính nhất quán, không chỉ cache hit |
| Có rollback về DB authoritative không? | Không giữ đường xác thực cache-only khi lỗi |
| Có tài liệu hóa cửa sổ thu hồi phiên được bảo đảm không? | Không hứa tức thì nếu chỉ eventual |

## 28. Ghi nhớ

- **Cache password verifier khác hoàn toàn cache kết quả xác minh password.** Kết quả `verify()==true` dùng lại giữa các request không phải bằng chứng đăng nhập hợp lệ; thường **không nên cache**.
- **Password verifier vẫn là dữ liệu nhạy cảm**, dù salt không bí mật. Đưa PHC vào Redis mở rộng bề mặt lộ hash và dò đoán ngoại tuyến, cần bảo vệ ACL, network, log, snapshot và TTL.
- **TTL và pub/sub không bảo đảm thu hồi ngay.** Sau đổi/reset password, cached verifier hoặc read replica có thể stale; khi cần bảo đảm tức thì phải dựa vào authority/version/epoch, không chỉ invalidation bất đồng bộ.
- **Credential version bảo vệ tính nhất quán verifier; auth epoch bảo vệ session/token.** Một check trước khi phát token vẫn có race; nơi chấp nhận session phải thực thi revocation/epoch theo chính sách.
- **Cache hit không bỏ được phép Argon2id/scrypt verify**. Salt, work factor và memory cost vẫn áp dụng; giới hạn KDF concurrency và rate limit trước KDF mới giảm online resource abuse.
- **Rehash sau MATCH với salt mới và CAS**, không để stale login ghi đè password đã đổi hoặc xóa cờ forced-change. Thay hash cùng password đã lộ không làm nó bí mật trở lại.
- **MFA, reset grant và session có vòng đời riêng.** Password MATCH không cho phép bỏ MFA hoặc cấp full session khi account đang bị hạn chế.
- **Ưu tiên giải pháp ít phức tạp:** đọc verifier trực tiếp từ authoritative DB nếu chi phí chấp nhận được, tối ưu DB/admission/session trước; chỉ cache PHC khi có lý do đo được và mô hình nhất quán kiểm chứng được.

### Tài liệu tham khảo

- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ luồng đăng nhập, reauthentication, chống account enumeration và rate limiting.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password verifier, salt, pepper, Argon2id/scrypt/bcrypt/PBKDF2, nâng cấp hash.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session identifiers, session lifecycle, invalidation và bảo vệ cookie.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset token, một lần dùng, thu hồi phiên và recovery an toàn.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, step-up và yếu tố dự phòng.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): quản lý credential, verifier, authenticators và session.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): chi phí bộ nhớ, thời gian và parallelism của Argon2id.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): memory-hard scrypt và tham số `N,r,p`.
- [Redis Documentation — Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): đặc điểm giao message và giới hạn khi subscriber mất kết nối.
- [Redis Documentation — Streams](https://redis.io/docs/latest/develop/data-types/streams/): luồng sự kiện, consumer groups, acknowledgment và xử lý trễ/duplicate.
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): mức cô lập giao dịch, nhất quán read/lock và hành vi transaction.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash()`, `verify()` và `check_needs_rehash()`; salt và PHC verifier.
