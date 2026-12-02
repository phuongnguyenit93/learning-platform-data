# Failover trong hệ thống password hashing phân tán: phục hồi dịch vụ mà không hạ cấp xác thực

> **Chương:** Hệ thống phân tán
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Hiểu **failover** của dịch vụ xác thực nhiều node/region, nhận diện rủi ro mất cập nhật password hash, reset token và session revocation khi chuyển leader; thiết kế tính nhất quán, cơ chế giới hạn tài nguyên KDF, phụ thuộc KMS/pepper và Redis, cùng bài kiểm thử sự cố và runbook phục hồi an toàn.

## 1. Failover là gì trong dịch vụ xác thực?

**Failover** là cơ chế chuyển công việc từ thành phần đã lỗi hoặc không còn phục vụ tin cậy sang một thành phần dự phòng. Trong ứng dụng xác thực, thành phần đó có thể là auth API instance, database primary, Redis primary, KMS/secret manager, session store hoặc một region.

Ví dụ: ba API instance sử dụng Argon2id để verify mật khẩu, đọc password hash từ PostgreSQL primary và dùng Redis cho rate limiting. Khi primary DB chết, hệ thống cần chuyển sang leader mới. **Chuyển hướng kết nối thành công** mới chỉ là điều kiện availability; chưa chứng minh leader mới đã nhận các cập nhật đổi mật khẩu và thu hồi token mới nhất.

### Phân biệt thuật ngữ

| Thuật ngữ | Ý nghĩa trong authentication |
| --- | --- |
| **High availability (HA)** | Dịch vụ tiếp tục đáp ứng trong một số tình huống lỗi thành phần. |
| **Failover** | Chuyển sang phần dự phòng và phục hồi khả năng xử lý an toàn. |
| **Replication** | Sao chép dữ liệu sang replica; có thể đồng bộ hay bất đồng bộ. |
| **RTO** | Thời gian khôi phục mục tiêu sau sự cố. |
| **RPO** | Lượng dữ liệu hoặc khoảng thời gian cập nhật có thể mất theo mục tiêu khôi phục. |
| **Retry** | Gửi lại thao tác khi lỗi/timeout; không bảo đảm idempotency tự động. |
| **Split brain** | Hai thành phần đều tin mình có quyền làm leader/nhận ghi, gây trạng thái phân kỳ. |
| **Fail closed** | Không cấp quyền khi không kiểm chứng được điều kiện bắt buộc. |
| **Fail open** | Cho phép đi tiếp khi một kiểm soát hỏng; có thể nguy hiểm trong xác thực. |

**Không biến failover thành fallback mật mã:** nếu thư viện Argon2id, database hoặc pepper KMS không hoạt động, không được tự chuyển sang SHA-256(password), bỏ pepper, chấp nhận OTP không xác minh hoặc tạo session chỉ để hệ thống trả HTTP 200.

Failover tốt cần trả lời đồng thời ba câu hỏi: **Dữ liệu mới nhất có còn không? Thành phần dự phòng có đọc/verify đúng chính sách không? Có đủ CPU/RAM để xử lý tải dồn vào không?**

## 2. Các bất biến bảo mật không được mất khi chuyển node

Trước khi thiết kế failover, hãy viết rõ những **bất biến** có thể kiểm thử.

1. **Mật khẩu đã thay không được sống lại:** password hash cũ bị vô hiệu không được sử dụng để cấp session mới chỉ vì replica chưa bắt kịp.
2. **Reset/recovery token dùng một lần:** token đã consumed hoặc revoked không được được chấp nhận lại sau leader promotion.
3. **Không cấp session từ credential stale:** kết quả KDF verify chỉ có giá trị đối với revision và account state vẫn còn hiệu lực tại thời điểm quyết định đăng nhập.
4. **Giữ đúng thuật toán/hash metadata:** xác minh bằng scheme, salt, cost, input profile và pepper version của bản ghi; không tự hạ cost.
5. **MFA và authorization vẫn bắt buộc:** failover không được bỏ step-up hoặc cho phép session vượt quyền.
6. **Không có hai writer trái phép:** leader election, fencing và routing phải ngăn split brain.
7. **Không tuyên bố commit khi chưa chắc chắn:** HTTP timeout không chứng minh transaction rollback; bản ghi audit/outbox phải phản ánh commit thật.
8. **KDF luôn có ngân sách tài nguyên:** số phép Argon2id/scrypt đồng thời không vượt khả năng máy đang sống.
9. **Không làm lộ bí mật:** password thô, reset token, pepper và session secret không được đưa vào metric, log hoặc queue khi recovery.
10. **Không rollback code mất tương thích:** nếu standby không đọc được hash mới đã commit, nó chưa sẵn sàng phục vụ login.

### Xếp hạng loại dữ liệu theo độ nhạy nhất quán

| Trạng thái | Hậu quả nếu bị mất hoặc đọc bản cũ | Kỳ vọng |
| --- | --- | --- |
| Password hash + revision | Chấp nhận lại mật khẩu đã đổi/reset. | Nguồn authoritative, durability và fresh read phù hợp. |
| Reset token consumed/revoked | Token dùng một lần được replay. | Cùng transaction với thay credential hoặc bất biến tương đương. |
| Session epoch/revoked refresh token | Session đã thu hồi trở lại hoạt động. | Revocation có tính nhất quán và được thực thi. |
| MFA challenge/last-used TOTP | Chấp nhận lại OTP hoặc cấp assurance sai. | Không cho qua nếu không kiểm chứng được trạng thái. |
| IP/account rate limits | Kẻ tấn công có thêm quota đoán mật khẩu. | Shared state và fallback có giới hạn. |
| KDF worker/queue | Nhiều request chiếm hết RAM/CPU. | Giới hạn concurrency, queue và timeout. |
| Notification outbox | Thông báo gửi trùng/chậm. | Event idempotent; không chứa credential thô. |

Với notification, một bản tin giao lại có thể chấp nhận nếu deduplicate. Với credential và one-time token, **mất trạng thái dùng một lần** có thể mở ra đường chiếm quyền.

## 3. Kiến trúc tham chiếu và điểm failover

~~~mermaid
flowchart TD
    U["Người dùng qua TLS"] --> E["Global LB / WAF / gateway"]
    E --> A["Auth API instance A"]
    E --> B["Auth API instance B"]
    A --> D["Credential DB leader"]
    B --> D
    D -. replicate .-> R["DB standby / candidate leader"]
    A --> L["Redis rate limiter"]
    B --> L
    A --> K["KMS / secret manager"]
    B --> K
    A --> S["Session / revocation state"]
    B --> S
    A --> Q["KDF local budget"]
    B --> Q
    D --> O["Transactional outbox"]
    O --> W["Audit / notification worker"]
~~~

Sơ đồ chỉ là **mô hình thành phần**, không phải yêu cầu mọi sản phẩm phải có đúng số lượng dịch vụ. Một hệ thống có thể giữ session/token và outbox trong cùng database; một hệ thống khác có nhiều vùng địa lý hoặc managed services.

### Tách nguồn sự thật khỏi cache

- **Credential DB** là nơi quyết định password hash đang hiệu lực, scheme, revision, trạng thái tài khoản.
- **Reset-token DB** cần có trạng thái consumed/revoked/expiry với durability đáp ứng chính sách. Đừng chỉ lưu consumed=true trong Redis cache bất đồng bộ rồi giả định token không thể replay.
- **Session store/revocation store** phải có yêu cầu nhất quán phù hợp; JWT tự chứa cần cơ chế epoch/revocation nếu muốn vô hiệu trước expiry.
- **Redis limiter** có thể mất counter khi failover; đó là vấn đề cần guard bằng policy suy giảm chứ không phải bằng bỏ mọi giới hạn.
- **KMS/secret manager** giữ secret/pepper version. Hash và salt trong database không thay thế khóa bí mật không khả dụng.
- **API/KDF workers** là compute; kết quả verify chỉ nên cấp quyền khi state authoritative còn phù hợp.

Điều chỉnh RTO/RPO riêng theo mỗi loại state. **Một RPO chấp nhận được cho telemetry có thể không chấp nhận được cho password reset và revocation.**

## 4. Database failover: nguy cơ hồi sinh mật khẩu cũ

Một kịch bản kinh điển:

~~~text
10:00:00  Leader A có credential_revision = 17, hash H_old.
10:00:01  Người dùng reset password, A COMMIT H_new, revision = 18.
10:00:02  A ngừng hoạt động trước khi replica B nhận commit.
10:00:03  B được promote dù vẫn có revision = 17.
10:00:04  Request đăng nhập với mật khẩu cũ đến B.
10:00:05  B verify H_old và có thể cấp session trái policy.
~~~

**Argon2id không sai ở đây.** Sai nằm ở cơ chế failover, khả năng lưu bền dữ liệu và việc xác minh từ một trạng thái **đã lỗi thời**.

### Các kiểu replication có đánh đổi khác nhau

| Loại replication | Đặc điểm | Cần kiểm tra |
| --- | --- | --- |
| **Bất đồng bộ** | Primary có thể xác nhận commit trước khi replica nhận log. | Replica có thể mất cập nhật gần nhất; RPO có thể lớn hơn 0. |
| **Đồng bộ với standby** | Commit chờ một mức acknowledgment theo cấu hình. | Chính xác chờ nhận, ghi bền vững hay apply? Những standby nào có thể promote? |
| **Consensus/quorum-backed** | Có giao thức leader/replication theo quorum. | Định nghĩa commit/linearizability, fencing và hành vi khi mất quorum. |
| **DR cross-region** | Phục hồi khi mất cả vùng. | Replication lag/RPO thường khác với HA nội vùng và cần runbook riêng. |

**Không tự suy “synchronous” tức là RPO bằng 0 trong mọi tình huống.** Cần hiểu cấu hình commit acknowledgment, log durability, thứ tự promote, split brain và backup restore trên hệ thống cụ thể.

**Nếu vùng dự phòng không có những cập nhật credential đã được xác nhận**, không nên im lặng mở toàn bộ login với state cũ. Các hướng xử lý có thể gồm kiểm tra log còn sót, xác minh replication position, khôi phục từ nguồn đáng tin, tạm hạn chế login/reset và áp quy trình recovery/step-up đã được phê duyệt. Điều kiện là không làm người dùng dùng mật khẩu cũ sau khi được xác nhận đã thay.

### Leader election và fencing

Một primary có thể bị **mất mạng chứ không chết**. Nếu cả node cũ và node mới đều nhận ghi, sẽ có hai chuỗi password_revision và trạng thái reset token khác nhau.

Cần:

1. Có **leader term/epoch, fencing token hoặc cơ chế tương đương** của database.
2. Chặn kết nối **ghi** đến leader bị loại; cập nhật routing/connection pools đáng tin.
3. Không promote chỉ dựa vào kết quả ping hoặc HTTP health.
4. Bảo đảm candidate có log position/durability đạt mục tiêu trước khi nhận thay credential.
5. Khi node cũ quay lại, rejoin/sync theo quy trình; không tự phục hồi vai trò primary.
6. Diễn tập network partition với hai node cùng tự coi là writer, kiểm tra chỉ một bên được phép commit.

DNS, load balancer và health check **không thay thế fencing**.

## 5. Read replica lag và các phiên đăng nhập từ state lỗi thời

Ngay cả khi primary không chết, một request **login đọc read replica** cũng có thể bị replica lag.

Ví dụ password vừa đổi từ **P_old** sang **P_new** trên leader. Một replica chưa nhận H_new vẫn lưu H_old. Nếu API verify P_old trên replica rồi cấp session, nó đã cấp quyền dựa trên credential vừa bị vô hiệu.

### Hướng giảm thiểu

- Ưu tiên **authoritative/leader read** đối với đường quyết định cấp session dựa vào mật khẩu, đặc biệt khi có reset/change/revocation.
- Nếu cần replica vì tải lớn, thiết kế **causal read, read-your-writes hoặc freshness verification** dựa trên log position/credential revision, không chỉ dựa vào TTL 1–5 giây.
- **Không dùng credential cache stale** làm nguồn sự thật để cấp session khi có thể bị reset/khóa từ node khác.
- KDF verify chạy ngoài transaction có thể kéo dài; trước khi cấp session cần bảo đảm **revision, session epoch và account state vẫn phù hợp**.
- Với session ngoài DB, chỉ kiểm tra trạng thái một lần rồi phát token không ràng buộc có thể còn khoảng race; cần một **linearization point hoặc epoch được thực thi tại authorization**.

### Một timeline hai request

~~~text
Request A: load hash/revision 5 -> bắt đầu Argon2id verify
Request B: reset password, COMMIT revision 6, session_epoch 9
Request A: verify mật khẩu cũ thành công từ revision 5
Request A: muốn tạo session

Nếu bỏ qua revision mới:
    session có thể được cấp từ credential đã revoke.
Nếu kiểm tra authoritative state:
    revision 5 != 6 -> không cấp session dựa trên snapshot cũ.
~~~

**Một phép re-read đơn thuần không đủ cho bất biến tuyệt đối** nếu state có thể thay ngay sau đó. Session issuance và revocation cần giao thức phù hợp, chẳng hạn tạo session record trong transaction ở kho nhất quán, hoặc gắn token với **epoch/revision** và bắt buộc kiểm tra nó tại các request được bảo vệ.

## 6. Đổi/reset mật khẩu phải có ranh giới transaction rõ

Một password reset an toàn thường đụng nhiều state:

1. Mật khẩu mới được tạo **Argon2id hash với salt mới và cost hiện hành**.
2. Bản ghi credential tăng **password_revision**.
3. Reset token được đánh dấu **consumed**, các token/grant khác bị revoke nếu policy yêu cầu.
4. **Session epoch** tăng hoặc ghi ý định thu hồi session.
5. Audit/outbox ghi sự kiện bảo mật không chứa raw token/mật khẩu.
6. Transaction commit **cùng lúc** hoặc theo giao thức phân tán chứng minh bất biến tương đương.

~~~mermaid
sequenceDiagram
    participant Client
    participant API
    participant KDF
    participant DB as Credential leader
    participant Worker as Outbox worker

    Client->>API: Reset token + mật khẩu mới qua TLS
    API->>API: Rate limit, validate input, token digest lookup
    API->>KDF: Hash mật khẩu mới với Argon2id và salt mới
    KDF-->>API: PHC encoded hash
    API->>DB: BEGIN + lock user rồi reset token
    API->>DB: Kiểm tra expiry/consumed/revision hiện hành
    API->>DB: Update hash/revision/epoch + consume token
    API->>DB: Revoke tokens khác + insert audit/outbox
    alt COMMIT thành công
        DB-->>API: commit OK
        API-->>Client: Hoàn tất reset
        DB-->>Worker: Outbox event
        Worker->>Worker: Thông báo, dedup event ID
    else Conflict/rollback/commit chưa rõ
        DB-->>API: Failure/uncertain
        API->>DB: Truy vấn trạng thái theo operation ID khi có thể
        API-->>Client: Lỗi/trạng thái an toàn, không giả báo success
    end
~~~

**Tạo hash ngoài transaction giữ khóa** vì Argon2id/scrypt có thể tiêu thụ CPU và RAM đáng kể. Nhưng phải **kiểm tra lại toàn bộ quyền reset, expiry và revision trong transaction** trước commit.

### SQL PostgreSQL minh họa

Giả sử có các bảng:

- **users(id, password_hash, credential_revision, session_epoch)**.
- **password_reset_tokens(id, user_id, token_digest, issued_revision, expires_at, consumed_at, revoked_at)**.
- **security_outbox(id, user_id, event_type, operation_id, created_at)**.

~~~sql
BEGIN;

-- Một thứ tự khóa nhất quán giúp giảm deadlock giữa các flow.
SELECT id, credential_revision, session_epoch
FROM users
WHERE id = :user_id
FOR UPDATE;

SELECT id, token_digest, issued_revision, expires_at, consumed_at, revoked_at
FROM password_reset_tokens
WHERE id = :token_id AND user_id = :user_id
FOR UPDATE;

-- Code tin cậy PHẢI kiểm tra:
-- token candidate khớp digest; chưa expired/consumed/revoked;
-- issued_revision trùng revision; account state và policy hợp lệ.

UPDATE users
SET password_hash = :new_phc,
    credential_revision = credential_revision + 1,
    session_epoch = session_epoch + 1
WHERE id = :user_id
  AND credential_revision = :expected_revision;

-- Phải kiểm tra affected_rows = 1, nếu không ROLLBACK.

UPDATE password_reset_tokens
SET consumed_at = now()
WHERE id = :token_id AND user_id = :user_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > now();

-- Phải kiểm tra affected_rows = 1, nếu không ROLLBACK.
-- Có thể thu hồi các reset token khác trong cùng transaction.

INSERT INTO security_outbox (
    id, user_id, event_type, operation_id, created_at
) VALUES (
    :event_id, :user_id, 'password_reset_completed',
    :operation_id, now()
);

COMMIT;
~~~

Đây là **SQL minh họa, không phải stored procedure chạy nguyên trạng**. Phần code điều phối phải kiểm tra token digest và số hàng ảnh hưởng trước COMMIT; sai điều kiện phải rollback toàn bộ. Không log raw password, token, pepper hoặc encoded hash trong outbox.

**Nếu failover làm mất transaction đã xác nhận**, SQL nguyên tử vẫn không sửa được vấn đề. RPO/durability của credential store và cơ chế promote mới là yếu tố quyết định.

## 7. Commit mơ hồ: timeout không chứng minh rollback

Trong một failover, ứng dụng có thể mất kết nối **sau khi DB commit nhưng trước khi nhận response**. Một lệnh password change/reset có thể ở trạng thái:

- Chưa commit nên rollback.
- Đã commit, response bị mất.
- Primary đã xác nhận commit nhưng thay đổi chưa bền vững trên failover target.
- Client nhận response nhưng backend chưa có event delivery hoàn chỉnh.

**Không retry mù một lệnh đổi credential chỉ vì HTTP timeout.** Retry có thể ghi đè password mới, cấp hai reset token hoặc đổi revision ngoài ý muốn.

### Operation ID và idempotency

Một cách tiếp cận: tạo **operation_id duy nhất**, lưu trong cùng transaction với credential change và một bản ghi kết quả **không chứa bí mật**:

~~~text
operation_id
user_id
operation_kind = change_password | reset_password | rehash
result = committed
credential_revision_after
committed_at
~~~

Sau timeout, backend kiểm tra operation_id tại **authoritative leader** để xác định kết quả. Lưu ý:

- **Idempotency không thay thế durability:** nếu toàn transaction mất sau failover, bảng operation cũng mất.
- **Không lưu mật khẩu bản rõ** để có thể replay response.
- Một lần retry tạo Argon2id hash khác vì salt mới; so hai encoded hash không thể xác định có cùng password hay không.
- Không dùng một kết quả verify ở revision cũ để ghi đè reset mới; cần CAS và kiểm tra state.
- Với thao tác **cấp mật khẩu tạm**, nếu plaintext response đã mất, không thể “xem lại” từ hash; cần quy trình cấp mới được ủy quyền, không lưu plaintext lâu dài.

### Transactional outbox

Ghi **audit/outbox event** trong cùng transaction đổi credential, rồi giao sau commit. Worker có thể gửi thông báo xong nhưng crash trước khi đánh dấu processed, nên hệ thống phải thiết kế **at-least-once delivery + dedup theo event ID**.

Thông báo có thể giao trùng; **credential update không được lặp** vì consumer xử lý lại event. Và event không được chứa mật khẩu, reset token, PHC hash hay pepper. Nếu thật sự cần truyền secret qua worker, phải thiết kế kênh mã hóa và lifecycle riêng; không để event bus thông thường giữ plaintext.

## 8. Redis failover và rate limiting bị mất bộ đếm

Redis thường dùng cho limiter theo IP/account, velocity, một số challenge state, session cache hoặc phân bổ concurrency. Sau replica promotion, một phần counter/key gần nhất có thể chưa được sao chép.

| Redis state | Nếu bị mất khi failover | Chính sách cần có |
| --- | --- | --- |
| IP rate-limit counter | Client có thêm quota thử password. | Edge/local fallback + global KDF budget, có cảnh báo. |
| Account-based throttle | Nhiều IP thử cùng tài khoản nhiều hơn. | Chính sách chống brute force đa lớp, không chỉ IP. |
| MFA challenge hoặc last-used OTP state | Có thể mất challenge hoặc chống replay sai. | Không gán MFA verified nếu state không đủ tin cậy. |
| Reset token consumed | Token có thể được dùng lại. | Không giữ nguồn sự thật duy nhất ở cache RPO không bảo đảm. |
| Revoked refresh token | Token bị thu hồi có thể hoạt động lại. | Bảo vệ revocation với durability/consistency phù hợp. |
| KDF distributed semaphore | Slot có thể bị đếm sai sau chuyển node. | Luôn có local semaphore/queue cap ngay tại worker. |

### Fail-open và fail-closed không thể áp dụng máy móc

- **Login thông thường:** có thể tạm dùng limiter ở gateway và quota cục bộ nghiêm hơn, nhưng không được bỏ bảo vệ tài nguyên memory-hard KDF.
- **Password reset, recovery, đổi MFA:** khi không thể đảm bảo rate/nonce/one-time state, thường cần giữ yêu cầu chờ hoặc từ chối an toàn theo policy.
- **Tài khoản đặc quyền:** không bypass MFA hoặc anti-abuse do Redis lỗi.
- **Health diagnostics:** có thể phục vụ tuyến kiểm tra riêng không chứa credential để hỗ trợ vận hành.

Nếu Redis lỗi và mọi instance có fallback cục bộ, tổng quota toàn cluster **không còn giống shared limiter**. Phải đo mode suy giảm và không tuyên bố giữ nguyên hiệu lực chống credential stuffing.

**Chống retry storm:** sử dụng timeout nhỏ có kiểm soát, exponential backoff có jitter, circuit breaker và giới hạn số request chờ. Không tạo hàng đợi login vô hạn trong lúc Redis hoặc DB đang failover.

## 9. KMS/pepper failover: không có khóa thì không được bỏ khóa

**Pepper** là bí mật tùy chọn bổ sung cho password hashing, thường nằm ngoài database trong KMS/secret manager/HSM. Khác với salt, pepper không được công khai và cần có quản lý version.

Nếu credential đã tạo với một pepper cụ thể, verifier phải dùng **đúng phiên bản khóa và đúng thứ tự biến đổi đã được thiết kế**. Nếu KMS down, không thể tự thay pepper bằng chuỗi rỗng hoặc khóa mặc định để tiếp tục login.

### Ma trận lựa chọn

| Tình huống | Phản ứng phù hợp |
| --- | --- |
| Key còn sẵn qua KMS/secret-manager HA ở region được cho phép | Sử dụng **đúng pepper_version**, verify theo policy. |
| KMS không trả được key đang cần | Fail closed cho bản ghi liên quan; hướng lỗi/recovery bảo mật. |
| Region dự phòng không được phép giữ key | Không tự nhân bản bí mật vượt policy chỉ để tăng availability. |
| Pepper rotation đang diễn ra | Lưu pepper_version, giữ verifier phù hợp cho bản ghi cũ theo chính sách. |
| Key bị nghi lộ và bị revoke | Không dùng cache key vô thời hạn; thực hiện incident-response/rotation plan. |

**Cache pepper** trong RAM có thể giúp vượt outage ngắn nhưng tăng rủi ro lộ trong process memory và làm chậm việc revoke key. Cache phải có giới hạn thời gian/quyền truy cập và cách xử lý rotation. Trong runtime có garbage collector, đặt biến null **không chứng minh đã xóa mọi bản sao bí mật khỏi bộ nhớ**.

**Đừng nhầm failover KMS với nhu cầu đổi thuật toán:** Argon2id cần salt ngẫu nhiên riêng và cost được benchmark dù có pepper. Không chuyển sang SHA-256(password) khi không lấy được key. Không dùng mã hóa có thể giải mã password như một đường dự phòng để tránh KDF.
## 10. Failover của session store, JWT và MFA

Sau khi password verify, hệ thống vẫn phải kiểm tra trạng thái tài khoản, MFA và quyền. Một sự cố session store không được tạo ra đường đăng nhập password-only hoặc dùng token đã bị revoke.

### Session epoch và JWT tự chứa

Ví dụ một token được cấp ở session epoch 12:

~~~text
users.session_epoch = 12
access_token.session_epoch = 12
~~~

Khi reset mật khẩu, server tăng **users.session_epoch = 13**. Token epoch 12 chỉ bị từ chối nếu tầng authorization **thực sự đối chiếu epoch với state authoritative** hoặc có cơ chế revocation tương đương. JWT có chữ ký hợp lệ **không tự hết hiệu lực** chỉ vì database password hash đổi.

Sau failover, nếu service đọc epoch 12 từ replica stale, nó có thể chấp nhận token đã bị revoke. Vì vậy:

- Chọn kho session/revocation với **durability và consistency** phù hợp mức rủi ro.
- Dùng TTL hợp lý cho access token; xác định cơ chế thu hồi refresh token và access token.
- Không sử dụng cache epoch quá cũ nếu yêu cầu revocation tức thời.
- Có phân biệt **session đã thu hồi trên nguồn authoritative** với **lệnh thu hồi chỉ mới nằm trong queue**.
- Nếu không thể xác minh session trạng thái quan trọng, không tự cấp quyền từ dữ liệu phiên đã mất hiệu lực.

### MFA state có thể bị replay

- **TOTP:** một số thiết kế lưu time-step đã dùng để hạn chế phát lại OTP. Nếu state này bị mất khi failover, OTP cũ có thể được chấp nhận lại trong cửa sổ còn thời hạn.
- **Push MFA:** worker chuyển vùng có thể giao thông báo trùng; cần chống MFA fatigue, rate limit và ràng buộc transaction/challenge.
- **WebAuthn:** server phải verify challenge, origin/RP ID, chữ ký, user presence/verification theo policy; nếu mất challenge state, **không mặc định verified**.
- **Recovery codes:** mã một lần phải được consume trên kho đủ nhất quán, tránh dùng lại sau rollback của storage.
- **Enrollment/disable MFA:** thay đổi yếu tố là thao tác nhạy cảm, cần recent step-up và cập nhật atomically với revision, không được dùng state stale.

Với các thao tác như đổi kênh khôi phục hoặc tắt MFA, có thể cần chính sách khắt khe hơn login thông thường khi dependency bị gián đoạn.

## 11. Failover liên vùng và DR: RTO/RPO phải áp dụng theo state

Một hệ thống nhiều region có thể chọn **active/passive** hoặc **active/active**. Các câu hỏi thiết kế quan trọng:

1. **Region nào có quyền ghi credential authoritative?**
2. Nếu nhiều region cùng nhận ghi, các xung đột **password change/reset và consume token** được ngăn hoặc giải quyết thế nào?
3. Cơ chế nào chứng minh **replica được promote** đã nhận đủ những thay đổi password/revocation quan trọng?
4. Pepper có thể được truy cập tại region dự phòng với **đúng key version** và theo ràng buộc pháp lý/chính sách?
5. Các API ở region phụ có đọc được tất cả **scheme/PHC format/Unicode input profile** đã phát hành?
6. Region dự phòng có đủ **RAM/CPU** cho Argon2id khi mọi traffic dồn về?
7. Hạ tầng routing có ngừng cấp quyền ghi cho primary cũ, không dẫn đến split brain?
8. Chính sách session store và MFA provider có thể phục hồi mà không chấp nhận token/OTP đã thu hồi?

~~~mermaid
flowchart LR
    C["Client"] --> G["Global traffic manager"]
    G -->|"Bình thường"| A["Region A: Auth + credential leader"]
    G -. "Khi failover" .-> B["Region B: standby auth"]
    A -->|"Replication theo cấu hình"| R["Region B: candidate DB"]
    B --> R
    A --> K["Secret infrastructure theo chính sách"]
    B --> K
~~~

**Không suy từ sơ đồ rằng RPO=0.** Nếu cross-region replication bất đồng bộ, một region lỗi có thể làm mất những commit gần nhất. Nếu failover target không có recent revocation/password change, phải xác minh và xử lý theo runbook, có thể **tạm hạn chế authentication** thay vì cho phép mật khẩu đã đổi hoạt động lại.

### Bảng yêu cầu phục hồi

| Thành phần | RPO có thể ảnh hưởng | Khi vượt mức cho phép |
| --- | --- | --- |
| Credential DB | Password reset/change có thể bị đảo ngược. | Chặn/giới hạn đường auth, reconciliation/recovery an toàn. |
| Reset-token store | One-time token bị replay. | Không cấp quyền reset từ state không nhất quán. |
| Session/revocation store | JWT/refresh token bị thu hồi có thể hợp lệ lại. | Xác minh epoch/tình trạng authoritative; chặn khi thiếu bằng chứng. |
| Redis limiter | Có thể phát lại quota bị mất. | Fallback hạn mức, KDF budget và alert. |
| KMS/pepper | Không có key cần thiết để verify. | Không bỏ pepper; fail closed hoặc dùng HA được phê duyệt. |
| Notification outbox | Event bị gửi chậm/trùng. | Dedup, retry sau commit, không chứa bí mật. |
| KDF compute | Region phụ không đủ worker memory. | Queue/reject bounded, scale theo capacity. |

**RPO của authentication không thể chỉ dựa vào mục tiêu trên giấy.** Cần kiểm tra log position, commit acknowledgment, replication mode, candidate selection và dữ liệu thực tế sau failover.

## 12. KDF compute failover: Argon2id vẫn cần RAM khi mất node

Password hashing được cố ý làm tốn tài nguyên để chống dò đoán **ngoại tuyến**. Đổi vùng hoặc mất một số worker không làm Argon2id rẻ hơn.

Ví dụ cấu hình minh họa **Argon2id memory_cost = 65536 KiB ≈ 64 MiB**:

| Số phép KDF đồng thời | Vùng nhớ hashing ước lượng |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1.024 MiB = 1 GiB |
| 32 | 2.048 MiB = 2 GiB |

Chỉ là phép tính ngân sách **memory cost nhân số tác vụ**, không phải cam kết RSS chính xác: còn heap, thread stacks, DB pool, native overhead, allocator và service khác.

Giả sử hệ thống có 4 auth instance, mỗi instance giới hạn 8 Argon2id verify đồng thời. Sau khi 2 instance chết, traffic của toàn cụm dồn vào 2 instance còn lại. Nếu tự nâng giới hạn lên 16 để giữ throughput, mỗi node có thể phải cấp gần gấp đôi RAM cho KDF và dễ **OOM**, dẫn đến cascade failure.

### Chống quá tải khi failover

- Đặt **per-process KDF semaphore** dựa trên RAM thực tế và thời gian verify, không chỉ dựa trên CPU core.
- Có **global overload protection** tại gateway/cụm, cùng giới hạn input size trước KDF.
- **Rate limit theo IP và account** trước verify; không bỏ rate limit vì Redis primary lỗi.
- Hàng đợi **bounded**, timeout và phản hồi 429/503 phù hợp thay vì xếp vô hạn.
- Worker pool của Node/Python/Java cần được cấu hình; tránh block event loop bằng thao tác tốn CPU.
- Thử tải với kịch bản **N-1, mất một AZ hoặc một region** và đo p50/p95/p99, peak RSS, OOM, queue length.
- Tách **liveness** khỏi **readiness**; node đang cạn memory/không có dependency xác thực phù hợp không nên tiếp tục nhận toàn bộ login traffic.
- Giữ policy tạo hash và cost đã được phê duyệt. **Không đổi sang SHA-256(password)** hoặc tự giảm m/t/p khi quá tải.

Cần đo cả **bcrypt/PBKDF2 CPU workload** và **scrypt N/r/p memory** nếu có legacy verifier. Khi failover, một số user vẫn dùng hash legacy; đường verify đúng của họ không được biến mất đột ngột.

## 13. Deploy/rollback khác phiên bản cũng là tình huống failover

Một rolling deployment có thể còn hai phiên bản:

~~~text
App v1:
    Verify bcrypt và Argon2id cũ, chưa hiểu input_profile mới.
App v2:
    Verify cả hash cũ và mới, hiểu PHC/metadata đầy đủ.
App v3:
    Bắt đầu tạo Argon2id với cost/profile mới.

Nếu v3 viết hash mới khi v1 còn nhận login:
    Failover/load balancer route user sang v1 => login có thể thất bại.
~~~

**Quy tắc read-new-before-write-new:**

1. Bật **đọc được hash legacy và format mới** trên toàn bộ reader fleet, cả standby/region dự phòng.
2. Kiểm thử fixture Argon2id, bcrypt/scrypt/PBKDF2 legacy trên **runtime và native binary cuối cùng**.
3. Chỉ sau khi mọi reader cần thiết hiểu format mới mới bật **writer mới**.
4. Canary rollout, theo dõi login failures, malformed hashes, KDF latency, peak RAM.
5. Rehash-on-login bằng mật khẩu **vừa verify**, Argon2id salt mới, CAS theo old hash/revision.
6. Rollback chỉ về phiên bản **vẫn đọc được** hash đã phát hành. Không thể “hash ngược” Argon2id sang bcrypt từ encoded hash.
7. Gỡ legacy verifier sau khi còn không có credential hợp lệ cần nó hoặc có quy trình recovery được chấp thuận.

Một thư viện verifier có thể đọc Argon2id **m/t/p cũ** từ PHC; không thay trực tiếp parameter trong PHC rồi coi hash đã được nâng cấp. Với pepper và Unicode, cả **pepper_version** và **password_input_profile** là metadata cần giữ đúng ở mọi region.

## 14. Ví dụ pseudocode: login an toàn trong quá trình failover

Pseudocode Python dưới đây minh họa các điểm kiểm tra **rate limit, KDF budget, credential state và MFA**. Không phải ứng dụng hoàn chỉnh; mọi interface repository/provider là giả định.

~~~python
from dataclasses import dataclass
from enum import Enum


class LoginStatus(str, Enum):
    SUCCESS = "success"
    INVALID = "invalid_credentials"
    STEP_UP = "step_up_required"
    TEMP_UNAVAILABLE = "temporarily_unavailable"


@dataclass(frozen=True)
class CredentialSnapshot:
    user_id: str
    encoded_hash: str
    scheme: str
    input_profile: str
    pepper_version: str | None
    revision: int
    session_epoch: int
    account_state: str


def login_with_failover_guards(
    identifier,
    password,
    verified_client_ip,
    credential_repo,
    rate_limit,
    kdf_budget,
    verifier_registry,
    mfa,
    session_service,
):
    # verified_client_ip do trusted edge xác định, không từ
    # X-Forwarded-For tự khai bởi client.
    if not rate_limit.allow_or_safe_degrade(
        verified_client_ip, identifier
    ):
        return LoginStatus.TEMP_UNAVAILABLE

    # Nguồn authoritative/consistency đúng policy.
    snapshot = credential_repo.load_authoritative(identifier)
    if snapshot is None:
        # Trả lỗi chung, không tiết lộ user tồn tại.
        return LoginStatus.INVALID

    verifier = verifier_registry.for_allowed_scheme(snapshot.scheme)
    prepared = verifier.prepare_by_profile(
        password, snapshot.input_profile
    )

    # Nếu dùng pepper, phải lấy đúng key version.
    # KMS lỗi thì không được silently bỏ pepper.
    pepper_handle = verifier.resolve_pepper_or_fail(
        snapshot.pepper_version
    )

    with kdf_budget.acquire_or_reject():
        verified = verifier.verify(
            snapshot.encoded_hash, prepared, pepper_handle
        )

    if not verified:
        return LoginStatus.INVALID

    if not mfa.assurance_satisfied(snapshot.user_id):
        return LoginStatus.STEP_UP

    # Đây là một abstraction yêu cầu triển khai nhất quán.
    # Session issuance có thể nằm trong cùng DB transaction
    # hoặc token bị bind vào revision/epoch và được kiểm tra
    # ở mọi protected request theo chính sách.
    with credential_repo.authoritative_auth_decision(
        snapshot.user_id
    ) as decision:
        if not decision.state_matches(
            expected_revision=snapshot.revision,
            expected_session_epoch=snapshot.session_epoch,
            expected_account_state=snapshot.account_state,
        ):
            return LoginStatus.TEMP_UNAVAILABLE

        session_service.issue_bound_to_decision(
            user_id=snapshot.user_id,
            revision=snapshot.revision,
            session_epoch=snapshot.session_epoch,
            decision=decision,
        )

    return LoginStatus.SUCCESS
~~~

**Điểm giới hạn của ví dụ:** mã này không có logic exception/retry, không chạy độc lập. Trong production, **authoritative_auth_decision()** và **issue_bound_to_decision()** cần phối hợp để không có race giữa phép kiểm tra revision và cấp session. Nếu session được lưu ở hệ thống khác, một lệnh đọc DB rồi ghi session ngoài transaction **không tự tạo ra tính nguyên tử**; phải dùng giao thức state/epoch có cơ chế enforcement phù hợp.

**Phân loại lỗi:**

| Lỗi | Phản ứng an toàn |
| --- | --- |
| Mật khẩu sai | Thông báo chung và ghi metric an toàn, không phát session. |
| PHC hỏng/unsupported scheme | Fail closed, cảnh báo vận hành, recovery nếu cần. |
| KMS pepper unavailable | Không verify bằng pepper rỗng hoặc scheme yếu. |
| Credential leader/consistency unknown | Không cấp session từ cache stale. |
| Redis limiter unavailable | Suy giảm theo policy nhưng còn KDF budget và anti-abuse khác. |
| KDF budget exhausted | Queue bounded hoặc từ chối có kiểm soát. |
| MFA challenge/session state unavailable | Không coi MFA đã vượt qua. |
| CAS/credential revision changed | Re-read state, không cấp session từ password đã revoke. |

## 15. Health checks, metrics và quan sát sự cố

Một **/health = 200** có thể chỉ chứng minh process còn trả HTTP, không chứng minh DB leader có state đúng hoặc pepper key dùng được.

| Kiểm tra | Mục đích | Lưu ý |
| --- | --- | --- |
| **Liveness** | Process có cần restart không? | Không gọi KDF nặng hoặc KMS nhiều lần mỗi giây gây restart storm. |
| **Readiness** | Có nên gửi login traffic tới node không? | Xem các dependency tối thiểu, KDF overload và policy version. |
| **Synthetic KDF smoke** | Library tạo/verify hash theo test fixture. | Chỉ dùng mật khẩu thử nghiệm; không dùng credential người dùng thật. |
| **Leader consistency** | DB endpoint đúng role/term, replica lag phù hợp. | Không chỉ kiểm tra TCP kết nối được. |
| **KMS availability** | Key version cần dùng có thể truy cập. | Không trả key/pepper trong health response. |
| **Rate-limit degradation** | Biết hệ thống đang ở mode bình thường hay fallback. | Redis lỗi không được ngầm làm mọi request được phép. |
| **Session revocation state** | Có khả năng kiểm tra epoch/revocation. | Không bỏ check chỉ để readiness pass. |

### Metrics/SLO nên ghi

- **Auth success/failure rate:** đặc biệt các login bằng mật khẩu **đúng** theo synthetic tests, không chỉ số HTTP 2xx.
- **KDF p50/p95/p99, queue depth, concurrent verifies và RSS/peak memory.**
- **DB leader changes, replica lag, term, commit uncertainty và CAS conflicts.**
- **Reset token replay/revoke rejects, session epoch mismatches.**
- **Redis degraded mode, limiter timeouts, 429/503 rates.**
- **KMS key retrieval errors, key version mismatch và failover latency.**
- **MFA challenge failures, push duplicate, session store availability.**
- **Outbox backlog và số event giao trùng**, thời gian notification sau commit.
- **Policy version distribution** giữa active/standby instances.
- **RTO/RPO thực tế sau diễn tập**, so với mục tiêu đã được phê duyệt.

Không đưa mật khẩu, encoded hash, salt/digest, pepper, reset token, session cookie, email/user ID hoặc IP đầy đủ vào nhãn metrics. Truy vết người dùng cụ thể phải nằm trong audit store có quyền truy cập, retention và chính sách riêng.

**Cảnh báo chất lượng:** Có thể thấy login 200 OK tăng sau failover chỉ vì hệ thống vô tình **bỏ MFA/rate limit**. Do đó phải đo **tỷ lệ thực thi kiểm soát bắt buộc**, không tối ưu availability bằng cách làm yếu xác thực.

## 16. Runbook failover cho đội vận hành

### Trước sự cố

1. Lập sơ đồ phụ thuộc auth API, credential DB, replicas, Redis, KMS, MFA, session store, outbox và KDF workers.
2. Định nghĩa **RTO/RPO và các security invariants** theo từng loại state.
3. Kiểm tra **fencing, leader election và candidate selection** ở database.
4. Benchmark Argon2id m/t/p trên node dự phòng, thử tải với **N-1 hoặc mất region**.
5. Đảm bảo mọi standby **đọc được hash cũ và mới, pepper version, Unicode input profile**.
6. Kiểm tra phương án Redis degraded mode và hạn mức KDF khi mất shared limiter.
7. Chuẩn bị synthetic accounts, test reset token và session epoch **không dùng secret người dùng thật**.
8. Diễn tập rollback code và database recovery, ghi RTO/RPO đo được thay vì chỉ mục tiêu trên giấy.

### Khi sự cố xảy ra

1. Xác định **lớp lỗi**: DB leader, network partition, Redis, KMS, compute pool hay region.
2. Với database, **fence leader cũ** trước khi mở ghi trên candidate mới.
3. Kiểm tra **replication position/durability** và các thao tác password reset/consume token gần thời điểm lỗi.
4. Nếu credential/revocation state không đủ tin cậy, tạm **giữ hoặc giới hạn authentication/đổi mật khẩu** theo runbook thay vì cho phép dùng state cũ.
5. Kiểm tra standby có quyền lấy đúng pepper key và đúng **policy/library/PHC support**.
6. Route traffic từ từ, giữ rate limiter fallback và KDF concurrency budget.
7. Kiểm tra session epoch và MFA state trước khi mở đường truy cập nhạy cảm.
8. Ghi incident event ID và trạng thái, không đưa raw credential vào ticket hoặc log.

### Sau khi chuyển vùng

1. Đối soát **credential revision, reset token consumed và session epoch** tại vùng mới.
2. Tra cứu operation IDs của những commit mơ hồ trước/tại thời điểm failover.
3. Quan sát login success, KDF latency/RAM, Redis degraded mode và KMS errors.
4. Khôi phục worker outbox, tránh gửi lại raw secrets và dedup notifications.
5. Cho primary cũ rejoin theo quy trình, không cho nó lấy lại quyền ghi thiếu fencing.
6. Báo cáo **RTO/RPO thực tế**, lost/uncertain transactions và các bất biến đã kiểm tra.
7. Làm postmortem, nâng cấp hạ tầng/chính sách nếu phát hiện rollback credential hoặc session replay.

## 17. Ma trận kiểm thử lỗi và chaos engineering

Kiểm thử trong môi trường kiểm soát, với synthetic accounts và giới hạn blast radius. Không tự ý kill production leader khi chưa có phê duyệt vận hành.

| Tình huống | Kết quả phải kiểm chứng |
| --- | --- |
| Auth instance chết giữa password verify | Không cấp session nếu chưa verify xong; có retry/timeout có giới hạn. |
| Mất nửa số KDF workers | Không OOM cascade, queue bounded, giữ cost Argon2id. |
| DB primary crash sau commit đổi mật khẩu | Leader mới không chấp nhận mật khẩu cũ nếu mục tiêu RPO đòi hỏi không mất cập nhật. |
| Replication async lag có chủ đích | Phát hiện lag/unsafe promotion và chuyển sang chế độ bảo vệ đúng policy. |
| Primary cũ chỉ mất mạng rồi quay lại | Fencing ngăn hai writer; primary cũ không ghi tiếp. |
| Login đọc hash stale sau reset | Không cấp session từ credential revision cũ. |
| KDF verify xong thì password đổi | Revision/epoch guard ngăn session từ state đã bị revoke. |
| Hai request dùng cùng reset token | Tối đa một transaction thành công, token consumed đúng một lần. |
| HTTP response mất sau COMMIT | Không retry ghi đè mật khẩu; operation status được đối soát. |
| Redis primary failover mất limiter counter | Có fallback, KDF semaphore, giám sát và hạn mức bảo vệ. |
| Redis mất MFA challenge/last-used state | Không chấp nhận challenge đã lỗi thời/replay. |
| KMS không cung cấp pepper | Không fallback pepper rỗng hoặc hash yếu. |
| Pepper rotation trùng lúc failover | Verify đúng pepper_version, key revocation tuân thủ policy. |
| Session store mất revocation record | Token đã revoke không được phục hồi trái chính sách. |
| JWT chỉ kiểm tra chữ ký | Test phát hiện token cũ vẫn dùng được; thiết kế epoch/TTL theo yêu cầu. |
| Standby app chưa đọc được PHC mới | Canary/readiness gate từ chối route login không tương thích. |
| Outbox worker gửi rồi crash | Thông báo có thể giao lại nhưng có dedup và không lộ secret. |
| Rehash-on-login conflict với reset | CAS ngăn ghi đè và auth state được kiểm tra lại. |
| Metric stale sau failover | Snapshot freshness/leader check phát hiện, không báo xanh giả. |

### Test một reset token từ hai instance

~~~text
Given:
    reset_token T đang hợp lệ
    password_revision = 31
    instance A và B cùng nhận T với hai mật khẩu mới khác nhau

When:
    A và B tạo Argon2id hash độc lập ngoài transaction
    mỗi bên lần lượt lock user/token và kiểm tra revision
    chỉ transaction có state hợp lệ được commit

Expect:
    tối đa một commit password_revision = 32
    reset_token T consumed cùng transaction thắng
    yêu cầu còn lại không đổi password và không tạo session
    sau failover, trạng thái ở leader mới vẫn đúng bất biến
    với durability/RPO đã được cam kết
~~~

**Đừng chỉ kiểm tra một HTTP 200.** Sau failover phải đọc authoritative state để xác minh token consumed, credential revision, session epoch, và thử verify đúng password mới của request thắng, đồng thời xác nhận password cũ không còn được chấp nhận.

## 18. Tình huống tích hợp: mất region giữa lúc reset mật khẩu

Một dịch vụ vận hành hai region. Region A có credential primary, region B có standby được replicate bất đồng bộ. Argon2id dùng salt mới mỗi lần đặt password; Redis làm rate limit; pepper nằm trong KMS.

Diễn biến:

1. User gửi reset token và mật khẩu mới tới region A.
2. A verify token và **COMMIT** hash mới, revision 52, consume token và tăng session epoch.
3. A mất mạng **trước khi B nhận commit**.
4. Traffic manager chuẩn bị route toàn bộ login sang B.

Trước khi mở dịch vụ ở B, đội vận hành cần trả lời:

- B đã nhận log/transaction chứa **revision 52** chưa?
- Primary A đã bị **fence** và không thể tiếp tục ghi chưa?
- Nếu B chỉ có revision 51, liệu mật khẩu cũ và token đã consumed có **sống lại** không?
- B có thể lấy đúng **pepper key version** cho cả hash cũ/mới không?
- Auth binary ở B có đọc được **PHC/m/t/p/input profile** đang được A dùng?
- Rate limit trên B có giữ đủ anti-abuse protection khi counter Redis chưa đồng bộ?
- B có đủ CPU/RAM cho số phép Argon2id verify khi traffic tăng vọt?
- Có operation ID hoặc log nào giúp nhận biết những reset commit đã **được A xác nhận** nhưng chưa có ở B?

**Một quyết định an toàn có thể là tạm giữ login/reset hoặc yêu cầu kiểm tra/khôi phục thêm**, không nhất thiết bật B ngay. HA chỉ có ý nghĩa khi người dùng không thể chiếm tài khoản bằng credential đã được thu hồi.

## 19. Checklist production

1. **Định nghĩa bất biến:** mật khẩu cũ không hồi sinh, reset token một lần, session/OTP revocation có hiệu lực.
2. **RTO/RPO theo từng nguồn dữ liệu**; credential/token/revocation không đánh đồng với metric/cache.
3. **Leader fencing và replication durability** được kiểm chứng dưới network partition.
4. **Login không cấp session từ replica/hash cache stale** nếu không có cơ chế consistency/epoch phù hợp.
5. **Password reset/change + token consume + revision + audit/outbox** được cập nhật nguyên tử hoặc đảm bảo tương đương.
6. **Rehash-on-login dùng CAS**, không ghi đè reset đồng thời.
7. **Commit mơ hồ được đối soát bằng operation ID**, không retry mù hay lưu plaintext để trả lại.
8. **KDF verify đúng scheme, salt, cost, input profile**; failover không tự hạ về SHA-256.
9. **Pepper key version có HA được phê duyệt**, không dùng pepper rỗng hoặc key mặc định khi KMS down.
10. **Redis rate limit có fallback hữu hạn**, account/IP throttling và KDF budget còn hiệu lực.
11. **Session epoch/MFA/revocation state** được kiểm tra từ nguồn authoritative sau failover.
12. **Argon2id/scrypt memory budget** được benchmark dưới N-1/region loss và có semaphore/hàng đợi bounded.
13. **Read-new-before-write-new** trên mọi reader/standby; rollback vẫn verify format đã tạo.
14. **Readiness/metrics** kiểm tra leader, lag, KMS, rate-limit degraded mode, KDF overload và MFA.
15. **Audit không chứa password/hash/pepper/token**, outbox giao trùng có dedup.
16. **Chaos tests dùng synthetic credentials**, có kiểm tra commit, token replay, session revocation và fencing.
17. **Runbook xác định cổng mở lại login**, cảnh báo và đường recovery nếu credential state không đáng tin.
18. **Kết quả failover được đo thực tế** và có postmortem về durability, auth SLO và rủi ro còn lại.

**Ghi nhớ:** Failover của hệ thống password hashing không chỉ là đổi sang node còn hoạt động. Nó phải giữ đúng trạng thái **mật khẩu đã đổi, token đã dùng, session đã thu hồi, pepper key và chính sách KDF**. Khi tính nhất quán bị mất, không thể lấy availability làm lý do mở đường cho mật khẩu cũ hoặc bỏ MFA. Hệ thống đáng tin cần **durability, leader fencing, transaction/CAS, kiểm soát tài nguyên KDF, rate limiter suy giảm có giới hạn, phiên bản triển khai tương thích và kiểm thử các sự cố khó nhất**.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [RFC 9106 — Argon2](https://www.rfc-editor.org/rfc/rfc9106), [PostgreSQL High Availability](https://www.postgresql.org/docs/current/high-availability.html), [PostgreSQL Synchronous Replication](https://www.postgresql.org/docs/current/warm-standby.html#SYNCHRONOUS-REPLICATION), [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Cần kiểm chứng bằng tài liệu và thử nghiệm đúng phiên bản database, KMS, thư viện KDF và hạ tầng đang vận hành.
