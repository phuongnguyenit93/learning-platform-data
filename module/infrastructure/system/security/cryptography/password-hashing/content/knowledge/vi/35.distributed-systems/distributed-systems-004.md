# Database replication: nhất quán dữ liệu xác thực trong hệ thống password hashing phân tán

**Chương:** Hệ thống phân tán  
**Chủ đề:** Database replication  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách **database replication** tác động đến tính đúng đắn và bảo mật của đăng nhập, đổi mật khẩu, reset password, nâng cấp password hash và thu hồi phiên.
2. Phân biệt **primary–replica**, synchronous/asynchronous replication, replication lag, failover, RPO/RTO, và các mức nhất quán cần thiết cho dữ liệu xác thực.
3. Phân tích vì sao **đọc password verifier cũ từ replica** có thể khiến một mật khẩu đã thay đổi vẫn được chấp nhận; vì sao đây là lỗi bảo mật, không chỉ lỗi trải nghiệm.
4. Chọn **nguồn đọc có thẩm quyền**, cơ chế read-your-writes, version fence, commit token/LSN và chính sách fail closed cho các thao tác nhạy cảm.
5. Thiết kế **compare-and-swap** và transaction cho password change, reset, rehash, session revocation, cùng xử lý failover và ghi đè từ request cũ.
6. Giải thích cách replica, backup, cache và event pipeline làm mở rộng bề mặt lộ password hash; bảo vệ salt, pepper, KDF metadata và access controls.
7. Xây dựng monitoring, runbook và kiểm thử lỗi phân tán: lag, split-brain, transaction race, stale cache, mất kết nối, replay event và region failover.

## 1. Tại sao password hashing liên quan tới database replication?

Trong một ứng dụng đơn máy, nhóm phát triển có thể tưởng rằng quy trình rất đơn giản:

~~~text
Đăng ký:
  Password → Argon2id(password, random salt, params) → DB

Đăng nhập:
  DB trả verifier → Argon2id.verify(candidate, verifier)
  → đúng/sai → xét MFA/session
~~~

Khi triển khai phân tán, **DB không còn là một điểm đọc duy nhất**. Nhiều ứng dụng sử dụng một primary có quyền ghi, các read replicas ở nhiều vùng địa lý, cache credential và hệ thống phát sự kiện để giảm tải hoặc giảm độ trễ.

~~~mermaid
flowchart LR
    C["Browser/mobile"] --> LB["Load balancer"]
    LB --> A["Auth service A"]
    LB --> B["Auth service B"]
    A --> P[("Primary DB")]
    B --> P
    P -->|"Replicate"| R1[("Replica region 1")]
    P -->|"Replicate"| R2[("Replica region 2")]
    A -. "Một số đọc được định tuyến" .-> R1
    B -. "Một số đọc được định tuyến" .-> R2
    A --> K["KDF verifier"]
    B --> K
~~~

Nếu replica đang chậm hơn primary, auth service có thể đọc **verifier của mật khẩu cũ** sau khi người dùng đã đổi hoặc reset mật khẩu. Đó có thể trở thành đường đăng nhập bằng bí mật vốn phải mất hiệu lực.

**Đúng password KDF không bảo đảm đúng credential state.** Argon2id có thể xác minh hoàn toàn chính xác một hash cũ; lỗi ở đây nằm ở **thời điểm và nguồn dữ liệu** mà ứng dụng tin cậy.

### Câu hỏi trung tâm

> Khi một mật khẩu đã thay đổi được commit, làm thế nào bảo đảm những yêu cầu xác thực tiếp theo không dùng lại verifier/phiên bị thu hồi, kể cả qua replica, cache, failover hoặc node khác?

Bài học giải quyết câu hỏi đó. Các chi tiết về Argon2id/bcrypt/scrypt/PBKDF2 vẫn quan trọng, nhưng cần đặt chúng trong **mô hình nhất quán của hệ thống phân tán**.

## 2. Những khái niệm replication phải hiểu chính xác

| Khái niệm | Ý nghĩa trong hệ thống DB | Vì sao auth cần quan tâm? |
| --- | --- | --- |
| **Primary / leader** | Node nhận ghi có thẩm quyền ở một thời điểm | Password change/reset phải cập nhật đúng nơi |
| **Replica / follower** | Node nhận bản sao dữ liệu từ upstream | Có thể trả verifier chưa kịp cập nhật |
| **Asynchronous replication** | Primary commit mà không nhất thiết chờ mọi replica áp dụng | Độ trễ sao chép có thể tạo stale reads |
| **Synchronous replication** | Một dạng ack từ node khác nằm trong điều kiện commit | Mức bảo đảm phụ thuộc **ack nghĩa là gì**, không tự bảo đảm mọi replica đã replay |
| **Replication lag** | Replica chậm hơn primary về log hoặc dữ liệu đã áp dụng | Cửa sổ xác minh bằng state cũ |
| **Read-after-write / read-your-writes** | Sau khi ghi, luồng đọc thấy kết quả ghi vừa commit | Cần cho UI và thao tác nhạy cảm |
| **Linearizable read** | Mỗi thao tác đọc có vẻ xảy ra tức thời giữa bắt đầu/kết thúc, phù hợp trật tự thực | Phù hợp cho quyết định không được chấp nhận state đã thu hồi |
| **Eventual consistency** | Replica sẽ hội tụ khi không còn cập nhật mới và hệ thống phục hồi | Chưa đủ để tự tin chấp nhận đăng nhập bằng credential vừa bị thay |
| **Failover** | Chuyển quyền primary sang node khác | Phải tránh phục hồi một state cũ |
| **Fencing / epoch** | Cơ chế ngăn leader cũ tiếp tục ghi khi đã mất quyền | Chống split-brain và ghi đè |
| **RPO** | Mức mất dữ liệu có thể chấp nhận sau sự cố | Với password reset/thu hồi, mất commit có thể nguy hiểm |
| **RTO** | Thời gian mục tiêu khôi phục dịch vụ | Không thể cải thiện RTO bằng đường password-only bỏ policy |

### Synchronous không đồng nghĩa mọi lần đọc đều mới

Một cấu hình synchronous có thể chỉ yêu cầu follower **nhận hoặc ghi WAL/log** trước khi primary xác nhận commit, chứ không nhất thiết follower **đã replay và cho query thấy** state đó. Có DB hỗ trợ chờ remote apply hoặc read-consistency mode mạnh hơn, nhưng phải xác nhận theo provider/config thực tế.

Vì vậy câu “DB đồng bộ nên đọc replica chắc chắn mới nhất” **không được suy ra** nếu chưa biết chính xác replication ack và read semantics.

### Replication khác backup

- **Replica** thường sao chép thay đổi gần thời gian thực, phục vụ đọc/khả dụng.
- **Backup/snapshot** phục vụ phục hồi, thường có lịch và retention riêng.
- **CDC/event stream** phát sinh hoặc truyền các thay đổi cho consumer.

Cả ba có thể giữ **password hash và metadata cũ**. Chúng phải được bảo vệ bằng phân quyền và mã hóa, nhưng không được xem là cùng một cơ chế bảo đảm nhất quán.

## 3. Threat model: stale verifier nguy hiểm như thế nào?

Giả sử mật khẩu đã bị lộ và người dùng đổi ngay sang mật khẩu mới.

~~~text
T0  Primary chứa hash(password_old), version=41
T1  Replica cũng chứa hash(password_old), version=41

T2  Người dùng đổi password:
      Primary commit hash(password_new), version=42
      Replica CHƯA replay bản ghi mới

T3  Kẻ tấn công gọi /login với password_old
      Auth service đọc replica version=41
      Argon2id.verify(password_old, old_hash) = true

T4  Nếu auth service cấp session ngay:
      Password CŨ vẫn đăng nhập được sau khi đã đổi
~~~

**KDF hoạt động đúng ở bước T3. Hệ thống xác thực sai ở bước T4.**

Điều này còn xảy ra với:

- Reset password khi nghi ngờ tài khoản bị chiếm.
- Vô hiệu hóa hoặc khóa tài khoản.
- Thu hồi yếu tố MFA/passkey.
- Thu hồi recovery code.
- Thay đổi email liên hệ có ảnh hưởng quyền khôi phục.
- Thu hồi session sau một sự kiện bảo mật.

### Vì sao không chỉ là “lag vài giây”?

Chỉ cần một lần đăng nhập thành công trong cửa sổ lag cũng có thể cấp **session hoặc refresh token sống lâu**. Khi replica cuối cùng cập nhật, token đã phát hành không tự biến mất trừ khi backend có kiểm tra trạng thái/phiên thu hồi đúng cách.

Đặc biệt khi người dùng đổi mật khẩu vì bị lộ, việc vẫn chấp nhận mật khẩu cũ có thể **làm vô hiệu ý nghĩa của hành động tự bảo vệ**.

### Các rủi ro khác ngoài stale read

| Rủi ro | Cơ chế | Hậu quả |
| --- | --- | --- |
| **Lost commit on failover** | Promoted replica chưa chứa thay đổi đã được primary xác nhận | Password cũ/phiên bị thu hồi có thể sống lại |
| **Split brain** | Hai leader cùng ghi vào state account | Hai password versions cạnh tranh; bỏ mất security changes |
| **Stale credential cache** | Auth service giữ verifier cũ sau DB update | Vẫn verify được password cũ |
| **Rehash overwrites reset** | Login cũ rehash và ghi sau khi reset đã commit | Khôi phục hash của password cũ |
| **Reordered events** | Consumer áp dụng event version 42 rồi lại version 41 | Cache/session state lùi phiên bản |
| **Stale account status** | Replica chưa thấy account disabled/locked | Cấp quyền cho account phải bị chặn |
| **Old MFA enrollment** | Factor bị xóa nhưng replica chưa cập nhật | Xác minh bằng authenticator đã thu hồi |
| **Metrics blind spot** | Chỉ theo dõi DB availability, không đo apply lag | Không phát hiện cửa sổ credential replay |
| **Expanded blast radius** | Nhiều bản sao DB và backup | Lộ verifier trên nhiều hạ tầng hơn |

Mục tiêu là **đúng trạng thái xác thực**, không chỉ truy vấn DB trả nhanh.

## 4. Nhất quán mạnh cho quyết định bảo mật; nhất quán lỏng cho dữ liệu ít nhạy cảm

Không phải mọi dữ liệu người dùng đều phải đọc primary:

| Dữ liệu/quyết định | Có thể chấp nhận eventual consistency? | Lý do |
| --- | --- | --- |
| Số lượng bài viết, avatar công khai | Thường có thể | Stale vài giây chủ yếu ảnh hưởng UX |
| Hiển thị thời điểm cập nhật profile | Tùy trường hợp | Có thể cần nhãn “đang cập nhật” |
| Password verifier dùng cấp **full session** | **Không nên tin stale replica** | Có thể chấp nhận password bị thu hồi |
| Credential version/revocation epoch | Cần trạng thái có thẩm quyền phù hợp | Tránh dùng phiên/bằng chứng cũ |
| MFA factor active/revoked state | Cần kiểm tra theo policy mạnh | Không chấp nhận yếu tố đã bị thu hồi |
| Account suspended/disabled status | Cần trạng thái có thẩm quyền | Không cấp quyền khi bị vô hiệu hóa |
| Login audit analytics | Có thể eventual nếu event bền và đầy đủ | Phục vụ phân tích, không quyết định auth trực tiếp |
| Security notifications | Có thể xử lý bất đồng bộ sau commit | Không để gửi email là điều kiện xác minh |
| Aggregate metrics | Thường eventual | Không dùng làm nguồn sự thật cho quyền đăng nhập |

**Nguyên tắc kiến trúc:** *Replica là công cụ tối ưu hiệu năng, không phải nguồn quyết định bảo mật nếu replica không có bảo đảm đọc nhất quán cần thiết.*

### Ba lựa chọn phổ biến

1. **Đọc primary/authoritative store** cho tất cả kiểm tra credential và revocation trước khi cấp quyền.
2. Dùng **read consistency có bảo đảm** của DB (linearizable, quorum read hoặc session consistency phù hợp) sau khi hiểu rõ semantics của nền tảng.
3. Đọc replica để phục vụ tác vụ không quyết định bảo mật; khi phải xác minh auth, **chuyển sang nguồn có thẩm quyền hoặc kiểm tra freshness bằng một version/commit fence tin cậy**.

Không phải cứ gọi tên “quorum” là có linearizability. Trong một hệ thống eventual multi-replica, đọc/ghi theo quorum có thể có đặc tính khác nhau tùy protocol, replica membership, coordinator và failure modes. Phải dựa trên guarantee thực tế, không chỉ số node.

## 5. Read-your-writes: từ đổi mật khẩu đến lần login tiếp theo

Một trải nghiệm thường gặp:

~~~text
1. Người dùng đổi mật khẩu thành công.
2. UI hiển thị "Đã cập nhật mật khẩu".
3. Người dùng đăng xuất và đăng nhập bằng password mới.
4. Auth node ở region khác đọc replica cũ.
5. Login thất bại vì nó chưa thấy hash mới.
~~~

Đây là **read-after-write inconsistency**, kể cả khi chưa có đối phương. Giải pháp có thể gồm:

- Gửi lần login tiếp theo tới **primary/authoritative read**.
- Dùng **session consistency** hoặc **commit position fence** từ server, nếu DB hỗ trợ.
- Gắn một **server-controlled minimum credential revision** cho luồng có session, kiểm tra dữ liệu đọc đạt revision trước khi dựa vào nó.
- Nếu không thể bảo đảm freshness, **không cấp session dựa trên state chưa đủ mới**; có thể trả lỗi tạm thời hoặc dùng đường đọc mạnh.

### Version do client gửi không phải bằng chứng đủ

Một client có thể gửi header gợi ý “tôi vừa commit đến version=42”, nhưng một attacker có thể bỏ hoặc sửa header. Nếu hệ thống cần dùng version fence cho security, giá trị quyết định phải được **server tạo, ràng buộc, bảo vệ tính toàn vẹn và kiểm tra tại nguồn có thẩm quyền**.

Không tin một giá trị do client tự đặt để “chứng minh replica mới rồi”.

### Fallback khi replica chưa đủ mới

~~~text
candidate = password từ request
record = replica.read(account)

if record.stale_or_freshness_not_proven:
    record = authoritative_read(account)
    # Hoặc fail closed với lỗi tạm thời khi không có read mạnh.

verify candidate bằng verifier thuộc record đủ tin cậy
kiểm tra account, factor, credential/session version
sau đó mới cân nhắc cấp quyền.
~~~

Vấn đề khó nhất là **làm sao biết replica stale**. Một bản ghi version=41 không tự chứng minh version=42 đã commit ở primary. Nếu không có reliable commit watermark hoặc check ở nơi có thẩm quyền, không thể suy luận freshness chỉ từ record đang đọc.

## 6. LSN, commit index, version fence: dùng khi hiểu semantics

Một số hệ DB cung cấp **Log Sequence Number (LSN)**, commit timestamp, transaction ID hoặc **consensus log index**. Chúng có thể được sử dụng để theo dõi replica đã bắt kịp tới một mốc commit nào đó.

### Mô hình tổng quát

~~~text
Password change transaction:
  primary commits credential_version=42
  server ghi nhận commit position X do DB xác nhận

Read từ replica:
  server cần guarantee replica đã áp dụng ít nhất X
  nếu chưa → chờ có deadline, đọc nguồn mạnh hoặc fail closed
~~~

Để bảo vệ auth thực sự:

1. Mốc X phải **đến từ một commit thực** của nguồn có thẩm quyền.
2. Replication status phải nói rõ **đã nhận**, **đã ghi bền** hay **đã replay/apply**.
3. Query phải nhìn thấy snapshot đã bao gồm mốc cần thiết, không chỉ connection status.
4. Tất cả auth paths phải dùng đúng ràng buộc; không có một endpoint bỏ qua fence.
5. Quy tắc phải xử lý **failover/term/epoch** để position cũ không bị hiểu sai ở leader mới.
6. Deadline và chính sách fallback phải được xác định; không chờ vô hạn hoặc cấp full session khi chưa biết.

### PostgreSQL làm ví dụ khái niệm

PostgreSQL có WAL/LSN, streaming replication và các cấu hình synchronous commit khác nhau. Một số trạng thái phản ánh nhận/ghi log, còn việc **replay** là vấn đề riêng.

Đừng viết mã “replica đã thấy LSN lớn hơn X nghĩa là read chắc chắn mới” mà không kiểm tra chính xác API, kiểu LSN, transaction visibility và snapshot semantics của phiên bản Postgres đang chạy.

Với yêu cầu đơn giản, **đọc primary** cho password verifier và revocation thường rõ ràng, dễ audit hơn một cơ chế LSN fence tự xây.

## 7. Mô hình dữ liệu: một credential là nhiều field phải đi cùng nhau

Không nên chỉ sao chép cột password_hash rồi tách các trường quan trọng ra cache khác có version độc lập.

Một record minh họa:

~~~text
account_credentials
  account_id
  password_scheme
  password_verifier
  password_input_profile
  pepper_key_id
  verifier_revision
  password_secret_version
  updated_at

account_security_state
  account_id
  disabled_status
  authenticator_version
  session_revocation_epoch
  security_policy_version
~~~

**Mục tiêu:** khi xác minh một credential, những thuộc tính quan trọng phải thuộc **một snapshot nhất quán** của account security state, hoặc có cơ chế version/fence bù đắp.

| Trường | Vai trò |
| --- | --- |
| Password verifier | Argon2id/scrypt/bcrypt/PBKDF2 encoded hash hoặc format ứng dụng |
| KDF scheme/parameters | Dispatch đúng thuật toán, verify theo cost đã lưu |
| Input profile | Unicode normalization và UTF-8 mapping lịch sử |
| Pepper key ID | Xác định secret ngoài DB cần cho scheme (nếu dùng) |
| Verifier revision | Chống ghi đè khi rehash hoặc migration |
| Password secret version | Phân biệt thật sự đổi password với chỉ rehash |
| Authenticator version | Phát hiện MFA/passkey vừa bị thay hoặc thu hồi |
| Session revocation epoch | Buộc token/phiên cũ bị đánh giá lại hoặc vô hiệu |
| Disabled status | Chặn cấp quyền cho account đã vô hiệu hóa |

### Giữ các field thay đổi cùng nhau

Khi đổi mật khẩu, không nên commit password_verifier ở một database nhưng cập nhật password_secret_version ở một cache eventual mà không có transactional boundary hoặc cơ chế xác minh tương đương.

Nếu không thể nằm trong cùng transaction, phải có **protocol và state machine rõ** sao cho trong mọi trạng thái trung gian không có cửa sổ cấp full session sai. Thường việc đồng vị trí security state trong một authoritative store đơn giản hơn.

### Revision không phải KDF version

**Argon2 PHC v=19** biểu thị version thuật toán; **verifier_revision=42** là thứ tự sửa một record của người dùng. Đây là hai khái niệm khác nhau. Tương tự bcrypt cost=12 không phải credential revision.

## 8. Password change: commit nguyên tử trước khi báo thành công

Quy trình đổi password an toàn phải giữ một số bất biến:

**Bất biến A:** password verifier mới và version thay thế password cũ được commit nhất quán.

**Bất biến B:** mọi session/token phải bị thu hồi theo chính sách sẽ không được chấp nhận dựa trên trạng thái cũ sau mốc hiệu lực.

**Bất biến C:** không gửi thông báo “đã đổi mật khẩu” trước khi DB thực sự commit.

**Bất biến D:** không có request login/rehash cũ ghi đè password mới.

### State machine minh họa

~~~mermaid
flowchart TD
    A["Password change request"] --> B["Authenticated actor + fresh step-up"]
    B --> C["Validate new password and input profile"]
    C --> D["Generate new salt + target Argon2id verifier"]
    D --> E["Begin primary DB transaction"]
    E --> F["CAS old credential revision"]
    F --> G{"Update đúng 1 row?"}
    G -->|Không| X["Rollback / retry có xác thực"]
    G -->|Có| H["Advance secret/session versions and revocation"]
    H --> I["Insert security event / outbox"]
    I --> J["Commit transaction"]
    J --> K{"Commit được xác nhận?"}
    K -->|Không hoặc không rõ| Y["Reconcile state; không tuyên bố success mù"]
    K -->|Có| L["Trả success + gửi notification async"]
~~~

### SQL minh họa

~~~sql
-- Các câu lệnh phải nằm trong cùng giao dịch authoritative DB.
BEGIN;

UPDATE account_credentials
SET password_verifier = :new_verifier,
    password_scheme = 'argon2id',
    password_input_profile = :new_input_profile,
    pepper_key_id = :new_pepper_key_id,
    verifier_revision = verifier_revision + 1,
    password_secret_version = password_secret_version + 1
WHERE account_id = :account_id
  AND verifier_revision = :observed_verifier_revision
  AND password_secret_version = :observed_password_secret_version;

-- Chỉ tiếp tục nếu số row được cập nhật là chính xác 1.
-- Nếu 0: ROLLBACK, không tự làm một UPDATE không điều kiện.

UPDATE account_security_state
SET session_revocation_epoch = session_revocation_epoch + 1
WHERE account_id = :account_id;

INSERT INTO security_outbox(
  event_id, account_id, event_type, new_secret_version
) VALUES (
  :event_id, :account_id, 'PASSWORD_CHANGED', :new_secret_version
);

COMMIT;
~~~

Đây là **SQL minh họa**, không phải code transaction hoàn chỉnh. Ứng dụng phải kiểm tra affected row, rollback nếu có lỗi, ràng buộc đúng account và bảo đảm update security state/outbox thuộc cùng transaction.

**Không giữ transaction mở trong lúc chạy Argon2id đắt tiền.** Thông thường tính KDF trước giao dịch, rồi dùng CAS để đảm bảo dữ liệu vẫn như khi đọc. Nếu CAS thất bại vì version thay đổi, không ghi đè; request có thể yêu cầu xác thực lại.

### Phản hồi commit không rõ

Nếu kết nối rớt đúng lúc COMMIT, client có thể không biết ghi thành công hay chưa. Không phải “timeout nghĩa là rollback”. Cần **idempotent request ID và reconciliation** bằng nguồn có thẩm quyền, không thử đổi mật khẩu không điều kiện nhiều lần.

Không báo user “đã đổi mật khẩu” khi chưa có xác nhận phù hợp. Nếu thao tác đã commit nhưng response bị mất, cơ chế retry phải tránh tạo các side effect trùng (notification, version bump) theo policy.

## 9. Login: không cấp session chỉ dựa vào một verifier stale

Đường đăng nhập nên xác minh tối thiểu:

1. Account có tồn tại/được phép hoạt động theo authoritative policy?
2. Credential record có scheme/input profile/pepper metadata hợp lệ?
3. Password candidate có khớp verifier hiện hành, không phải snapshot stale?
4. MFA/step-up có đáp ứng chính sách hiện hành?
5. Account, authenticator và session version có còn hiệu lực lúc cấp quyền?

### Pseudocode hướng tới tính đúng

~~~text
login(identifier, candidate):
    enforce_source_and_global_admission()
    account_id = resolve_identity(identifier)
    enforce_atomic_account_attempt_budget(account_id)

    credential = authoritative_read_credential(account_id)
    validate_scheme_format_and_cost_bounds(credential)
    password_ok = kdf_verify(credential, candidate)
    if not password_ok:
        return generic_rejection()

    # Có thể có password change trong lúc KDF chạy.
    current = authoritative_read_security_state(account_id)
    if current.password_secret_version != credential.password_secret_version:
        return retry_or_reject_without_session()

    if current.account_disabled:
        return reject()

    # Tiếp tục MFA với challenge và factor version có ràng buộc.
    verified_factors = verify_required_factors()
    final_state = authoritative_check_before_session_issue(account_id)

    if not versions_and_policy_still_valid(
        credential, current, final_state, verified_factors
    ):
        return retry_or_reject_without_session()

    return issue_session_with_server_verified_state(final_state)
~~~

Đây là **pseudocode**, không phải giao thức hoàn chỉnh. Các bước có thể có transaction/isolation hoặc token validation khác nhau; quan trọng là **không đánh đồng đúng password ở snapshot cũ với quyền hiện tại**.

### Đọc primary ở hai mốc có đủ tuyệt đối không?

Không nhất thiết. Nếu password bị đổi sau lần check cuối cùng nhưng trước khi session token được sử dụng, hệ thống còn cần **token revocation/session epoch validation** và policy tách quyền phát hành với quyền sử dụng.

Một cách thiết kế là gắn token với **password_secret_version/session_epoch** được server xác minh, sau đó API nhận token kiểm tra phiên bản có thẩm quyền hoặc áp dụng revocation mechanism đáp ứng latency mục tiêu. JWT tự chứa, không kiểm tra revocation, có thể vẫn sử dụng được tới expiry dù password đã đổi.

**Session revocation là vấn đề nhất quán riêng nhưng gắn chặt với password change.** Không thể giải quyết chỉ bằng đổi password hash.

## 10. Reset mật khẩu, recovery và MFA có cùng yêu cầu freshness

**Reset password** thường xảy ra khi người dùng không nhớ mật khẩu hoặc nghi có tấn công. Đây là thời điểm nguy cơ cao, không nên ưu tiên replica lag để giảm vài mili giây.

| Hành động | Dữ liệu cần authoritative check |
| --- | --- |
| Tiêu thụ reset token | Account, token purpose, expiry, used/revoked state |
| Đặt password mới | Credential revision và password policy |
| Thu hồi session | Session revocation epoch/status |
| Tiêu thụ recovery code MFA | Code còn hiệu lực, thuộc đúng account, chưa dùng |
| Thu hồi authenticator | Factor active/revoked state và version |
| Thêm passkey mới | Bằng chứng step-up, account state, origin/RP ID, policy |
| Vô hiệu hóa account | Account security state trước session issuance |

### Recovery code có thể bị dùng hai lần nếu replica stale

~~~text
Request A đọc recovery code "unused" ở replica
Request B đọc recovery code "unused" ở replica
Request A tiêu thụ code ở primary
Request B vẫn dùng snapshot cũ để qua MFA

=> Nếu B được cấp session chỉ dựa trên stale read, replay xảy ra.
~~~

Tiêu thụ mã một lần cần **compare-and-swap/atomic operation tại nguồn có thẩm quyền**, ví dụ UPDATE có điều kiện chỉ thành công một lần. Không coi “đọc chưa dùng” ở replica là bằng chứng đủ.

### Reset token không phải đường bỏ qua MFA tự động

Một email reset token được xác minh đúng có thể cho phép **đặt password mới** theo policy. Nó không mặc nhiên cấp quyền xóa MFA, đổi email và phát full session. Trong hệ thống phân tán, phải kiểm tra các quyền này trên security state hiện hành, không trên replica cũ.

## 11. Opportunistic rehash: replication khiến race nguy hiểm hơn

Khi một user có bcrypt/PBKDF2/scrypt/Argon2id cost cũ đăng nhập thành công, ứng dụng có thể **rehash** sang chính sách hiện hành với salt mới.

~~~text
T0  Auth node A đọc hash cũ (revision 10)
T1  User reset password ở node B (revision 11)
T2  Node A verify thành công theo hash cũ
T3  Node A muốn ghi Argon2id hash mới từ password cũ

Nếu UPDATE không điều kiện:
  rehash ở T3 có thể ghi đè password mới của B.
~~~

### CAS update khi rehash

~~~sql
UPDATE account_credentials
SET password_verifier = :rehash_verifier,
    password_scheme = :target_scheme,
    password_input_profile = :target_input_profile,
    pepper_key_id = :target_pepper_key_id,
    verifier_revision = verifier_revision + 1
WHERE account_id = :account_id
  AND verifier_revision = :observed_revision
  AND password_verifier = :observed_verifier;
~~~

Nếu affected rows = 0, **không retry mù** và không áp dụng hash được tạo từ password cũ lên record mới.

### Rehash không phải password change

- **Password change/reset:** người dùng đặt bí mật mới; cần tăng secret version và revocation theo policy.
- **Rehash:** lưu lại verifier của **cùng password đã xác minh** bằng KDF/cost mới; thường cần audit event riêng.
- **Credential revision:** phải thay đổi để bảo vệ CAS, nhưng có thể tách khỏi **password secret version** để tránh vô tình thu hồi phiên.

### Rehash và replica

Nên đọc snapshot có thẩm quyền trước khi quyết định verify/rehash và thực hiện CAS tại leader hợp lệ. Nếu một auth node chỉ đọc replica lag rồi rehash từ hash cũ, CAS primary có thể thất bại — **đó là điều đúng**. Không vì CAS thất bại mà retry bằng UPDATE không điều kiện.

**Đừng chấp nhận password cũ chỉ để “giúp migration hoàn tất”.** Nếu snapshot đang dùng đã bị thay bằng password mới, auth phải tôn trọng revision mới trước khi cấp quyền.

## 12. Một transaction không thể tự giải quyết mọi thành phần phân tán

Giả sử account credentials ở Database A còn session revocation ở Redis B và notifications ở queue C:

~~~text
DB A commit password mới
Redis B update revocation thất bại
Queue C đã gửi email "đã đổi" trước khi commit
~~~

Nếu các hệ thống không có một transaction chung, một update có thể thành công trong khi update khác thất bại.

**Không tự giả định distributed transaction luôn có sẵn hoặc mọi thành phần cùng commit nguyên tử.** Một thiết kế nên giảm số nguồn sự thật quan trọng và định nghĩa hành vi an toàn trong trạng thái chưa đồng bộ.

### Cách tiếp cận được ưu tiên

- Lưu credential và **security version/revocation state có thẩm quyền** trong transactional boundary đủ mạnh nếu có thể.
- Cache/Redis có thể giữ bản sao phục vụ nhanh, nhưng không được trở thành nguồn quyết định duy nhất khi chưa bắt kịp.
- Dùng **transactional outbox** cho security event/notification sau commit.
- Các consumer phải idempotent, chống replay và không được hạ version.
- Đường login có quyền nhạy cảm phải có authoritative check hoặc consistency contract tương đương.

Nếu phải tách identity/session stores, cần protocol rõ về **thứ tự cập nhật, fencing, quyền hạn trong trạng thái trung gian, retry và fail closed**.

## 13. Transactional outbox và CDC: sự kiện không phải nguồn auth ngay lập tức

Một password change có thể cần phát sự kiện cho:

- Session revocation cache.
- Audit/security monitoring.
- Email hoặc push notification.
- Các regional caches.
- Risk engine và bộ phận hỗ trợ.

Không gửi thông báo hoặc publish message **trước khi** transaction credential commit.

~~~mermaid
flowchart LR
    C["Change password"] --> T["Primary transaction"]
    T --> H["Credential + security version"]
    T --> O["Security outbox row"]
    T --> K["Commit"]
    K --> W["Outbox/CDC worker"]
    W --> Q["Event bus"]
    Q --> S["Session/cache projection"]
    Q --> N["Notification worker"]
    Q --> A["Audit pipeline"]
~~~

Sơ đồ mang tính logic: credential, security version và outbox phải được ghi bền **trong cùng transaction** trước commit; consumer hoạt động sau đó.

### Outbox không bảo đảm giao đúng một lần tuyệt đối

Nhiều hệ thống có **at-least-once delivery**: consumer có thể nhận event trùng sau retry. Các nguyên tắc:

1. Dùng **event_id** không đổi và khóa idempotency.
2. Dùng **credential/security version** để loại event cũ.
3. Không suy từ thời gian nhận sự kiện rằng nó mới hơn.
4. Có retry/backoff, dead-letter queue và khả năng replay an toàn.
5. Không gửi plaintext password, hash, salt, pepper, OTP, reset token trong notification payload.
6. Không cho consumer chưa cập nhật event quyết định việc cấp session nếu policy yêu cầu state mới ngay.

### Event out-of-order

~~~text
Event v42: PASSWORD_CHANGED
Event v43: ACCOUNT_DISABLED

Consumer nhận v43 trước v42.

Nếu consumer áp dụng v42 rồi thay status=v42:
  Account có thể vô tình được coi là active.
~~~

Projection cần version-based update:

~~~text
apply(event):
    if event.version <= locally_applied_version:
        ignore_or_reconcile()
    else:
        fetch_or_apply_authoritative_state_in_order()
~~~

Chỉ so event version có ý nghĩa khi version **đơn điệu, đủ phạm vi và có semantics đúng**. Nếu hai loại state dùng counter độc lập, không được lấy một số chung tùy ý để quyết định toàn bộ thứ tự.

## 14. Credential cache: tối ưu đọc nhưng đừng cache quyền xác thực sai

Một số ứng dụng cache password verifier theo account để giảm DB latency. Điều này tạo thêm một bản sao password hash trong RAM và một **cửa sổ stale độc lập** với database replication.

~~~text
Primary:
  verifier revision 52 (password mới)

Replica:
  verifier revision 51 (chưa replay)

Auth service local cache:
  verifier revision 50 (TTL còn hạn)
~~~

Nếu app chỉ verify hash lấy từ cache và lập tức cấp session, một lần đổi mật khẩu có thể cần **qua nhiều tầng cập nhật** trước khi có hiệu lực thực sự.

### Cách giảm rủi ro

- Ưu tiên **không cache verifier** ở đường đăng nhập cần bảo đảm mạnh nếu việc cache không cần thiết.
- Nếu có cache, buộc mỗi quyết định có **authoritative freshness validation** hoặc một consistency protocol đã được chứng minh.
- Không chỉ dựa vào TTL ngắn: kể cả một lần login trong cửa sổ TTL cũng đủ cấp token lâu dài.
- Khi nhận event invalidate, kiểm tra version; event đến chậm/lặp không được phục hồi bản cũ.
- Nếu không xác minh được freshness, đọc nguồn mạnh hoặc **fail closed**, không cấp session dựa vào cache.
- Khóa truy cập cache, tránh dump/log nguyên password verifier và giới hạn retention/eviction.

### Cache account status càng cần thận trọng

Dù không cache password hash, một cache chứa account_disabled=false, MFA_enabled=false hoặc session_epoch cũ vẫn có thể khiến hệ thống cấp quyền sai.

**Security state có nhiều thành phần; chỉ đọc verifier mới từ primary nhưng lấy factor status từ cache cũ vẫn không đủ.**

## 15. Failover: một replica được promote có thể chưa đủ dữ liệu

Một primary có thể bị mất kết nối hoặc hỏng. Hệ quản trị DB/cluster manager sẽ chọn một node khác làm primary mới.

### Tình huống nguy hiểm

~~~text
T0 Primary P và replica R chứa password version 71
T1 User đổi password; P commit version 72 và trả SUCCESS
T2 R chưa nhận hoặc chưa apply commit 72
T3 P mất hẳn
T4 R được promote với version 71

Nếu R thành nguồn auth chính:
  mật khẩu cũ ở version 71 có thể hoạt động trở lại.
~~~

Đây là **lost acknowledged write** trong failover — rủi ro nghiêm trọng hơn lag tạm thời. Một khi replica trở thành primary, chỉ chờ nó “bắt kịp” có thể vô nghĩa vì nguồn log cũ đã mất.

### Các yêu cầu cần làm rõ với hệ DB

- Điều kiện nào để primary **xác nhận commit**?
- Có bao nhiêu node phải nhận/ghi bền/apply log?
- Node nào có thể được **promote**?
- Có thể promote một node thiếu acknowledged commit không?
- Có cơ chế **fencing** leader cũ trước khi node mới chấp nhận ghi không?
- RPO thực sự đối với password change, revoke và reset token là bao nhiêu?
- Khi không có đủ node để đạt durability/consistency guarantee, hệ thống **từ chối commit** hay tiếp tục với bảo đảm thấp hơn?
- Backup/restore có tạo một dòng thời gian khác và làm mất revocation state không?

Không phải “bật synchronous replication” là câu trả lời chung. Phải xác nhận policy của DB cụ thể, số node, failover manager, commit mode, quorum và điều kiện thảm họa.

### Mục tiêu bảo mật khi password đã bị thu hồi

Nếu yêu cầu là **“sau khi đổi password thành công, password cũ không bao giờ lại có quyền đăng nhập”**, hạ tầng phải có guarantee đủ mạnh về acknowledged commit và promotion, hoặc một cơ chế xác thực độc lập có thể chứng minh không dùng state bị mất.

Nếu topology không thể cung cấp bảo đảm này, phải **công bố rủi ro và có runbook**: tạm dừng cấp phiên bằng password khi trạng thái chưa được reconcile, thu hồi phiên nghi ngờ, yêu cầu xác thực lại/đặt lại mật khẩu khi cần.

**Không được xử lý một lost commit bằng cách nói “replication sẽ hội tụ”** nếu log chứa thay đổi đó đã mất.

## 16. Split-brain và fencing: chỉ một leader được quyền ghi

Một kịch bản khác:

~~~text
Region A:
  tưởng mình vẫn là primary
  nhận password change từ user

Region B:
  tưởng A đã chết
  promote node khác và nhận password reset

Hai nhánh cùng sửa account credential.
~~~

Nếu DB dùng last-write-wins theo timestamp để giải quyết conflict, một password reset do chủ tài khoản thực hiện có thể bị ghi đè bởi dữ liệu cũ hoặc bởi nhánh từ đối phương.

### Fencing token và leader epoch

Một cơ chế thường gặp là cấp **epoch/term tăng đơn điệu** cho primary được quyền ghi:

~~~text
Leader A: epoch=12
Leader B được bầu mới: epoch=13

Mọi write từ A mang epoch=12
  → storage hoặc coordinator từ chối vì đã có epoch=13.
~~~

Ví dụ chỉ mô tả nguyên tắc. Muốn thực sự an toàn, **điểm ghi dữ liệu phải kiểm tra fencing**. Một cờ trong RAM của application nói “A không còn leader” không đủ nếu A bị partition và vẫn ghi được vào storage.

Cần kết hợp:

- Leader election phù hợp.
- Fencing ở storage/write coordinator.
- Không cho hai writer có quyền cập nhật cùng account mà không có conflict-resolution protocol an toàn.
- Mốc commit/term đủ để biết dữ liệu đã bền ở nơi có thẩm quyền.
- Quy trình rebuild/reconcile node cũ trước khi cho nó tham gia nhận request trở lại.

**Đồng hồ máy không phải thứ tự bảo mật đáng tin.** Timestamp có thể lệch, trễ và không phân biệt transaction đã commit hay chưa. Đừng dùng “updated_at mới hơn” làm giải pháp duy nhất cho password conflict trong multi-leader setup.

## 17. Multi-region authentication: gần người dùng nhưng không gần sự thật

Một dịch vụ toàn cầu có thể muốn đặt auth service ở nhiều region để người dùng đăng nhập nhanh. Có ít nhất ba thiết kế:

| Mô hình | Ưu điểm | Nguy cơ/điều kiện |
| --- | --- | --- |
| **Một authoritative write region** | Thứ tự credential changes rõ | Đọc/ghi xuyên vùng có thêm latency, cần DR |
| **Nhiều read replicas theo region** | Giảm latency cho dữ liệu ít nhạy cảm | Stale reads có thể làm login sai/accept old password |
| **Multi-primary/multi-leader** | Có thể ghi cục bộ ở nhiều vùng | Conflict và split-brain đặc biệt khó cho password/revocation |
| **Consensus/quorum store có read mạnh** | Có thể có consistency guarantee rõ | Chi phí phối hợp, latency và failure-mode tradeoff |

Với **password verifier và revocation**, một authoritative write path thường dễ lý giải và kiểm thử hơn mô hình multi-leader eventual. Khi cần multi-region active-active, phải chứng minh cơ chế ordering/consensus/linearizability hoặc version fencing đủ mạnh cho từng account.

### Có thể shard theo account không?

Có. Một hệ thống có thể định tuyến **mỗi account tới một authoritative shard/region**. Quy tắc quan trọng:

- Một account chỉ có một nơi chịu trách nhiệm **quyết định ghi** tại một thời điểm.
- Các request signup/login/change/reset/recovery cùng account phải biết **authoritative owner**.
- Chuyển owner sang region khác phải có **fencing và migration protocol**.
- Alias (email/username/phone) phải resolve thành cùng account ID; không được tạo hai credential records độc lập.
- Trạng thái khóa tài khoản, revocation và MFA phải đi cùng boundary hoặc có consistency guarantee tương đương.

Nếu shard owner không khả dụng, hệ thống cần chọn **degraded mode an toàn**, không để một read replica cũ tự nhận thành authoritative mà thiếu promotion/fencing.

### Latency và độ an toàn

Thêm một round-trip sang primary có thể làm login chậm hơn, nhưng đổi lại tránh cấp full session từ dữ liệu đã bị thu hồi. Các tối ưu đúng hơn gồm cải thiện placement/network, read-consistency primitives được DB hỗ trợ, connection pools và scaling KDF, thay vì **đánh đổi freshness lấy quyền đăng nhập sai**.

## 18. Password KDF metadata cũng phải được replicate nguyên vẹn

Một password verifier không chỉ là digest. Để verify đúng, các node cần cùng **metadata gắn với record**:

| Thành phần | Nếu sao chép sai hoặc không đồng nhất |
| --- | --- |
| Algorithm/variant | Node chọn Argon2id trong khi record là bcrypt hoặc PBKDF2 |
| Argon2id PHC v, m/t/p | Verify sai hoặc KDF DoS nếu cost bị chỉnh |
| bcrypt prefix/cost | Node khác từ chối/hiểu sai legacy hash |
| scrypt N/r/p/dkLen | Derived key không khớp |
| PBKDF2 PRF/iterations/dkLen | Khác scheme hoặc chi phí CPU |
| Salt | Password không còn verify đúng |
| Unicode input profile | Same-looking password trở thành bytes khác |
| Pepper key ID/scheme | Node dùng sai secret hoặc fail open |
| Credential/security versions | Không nhận diện stale read hay revoked state |

Những trường này phải được **ghi và sao chép theo transaction/snapshot nhất quán**.

### Salt không phải secret; pepper là secret

- **Salt** thường lưu cùng verifier và được replicate như metadata công khai, cần đủ ngẫu nhiên riêng cho mỗi hash.
- **Pepper** là secret phải được quản lý ngoài password DB, ví dụ secret manager/KMS/HSM; việc replicate DB không được làm secret này tự động được sao chép vào tất cả node.

Nếu regional auth node cần pepper, phải có cơ chế cấp quyền, version và audit. Khi region không lấy được key, **không được bỏ pepper** hoặc fallback sang SHA-256.

### Node chạy phiên bản thư viện khác nhau

Một node mới có thể tạo Argon2id với cost/format mà node cũ không verify được. Vì vậy rollout **verify-first, create-later** cũng là vấn đề replication:

1. Triển khai khả năng đọc/verify format mới tại tất cả auth nodes cần thiết.
2. Kiểm thử input profile, cost bounds, pepper keys và encoded format xuyên vùng.
3. Chỉ sau đó bật tạo hash mới và opportunistic rehash.
4. Giám sát rehash loops và policy drift.

Không tự sửa prefix hay giảm m/t/p trong encoded hash để “tương thích node cũ”; việc sửa metadata không tính lại digest là sai.

## 19. Database replication làm tăng bề mặt lộ password hash

Khi có 1 primary và 5 replicas, một attacker có thêm các mục tiêu tiềm năng:

~~~text
Primary DB
  ├── Replica 1
  ├── Replica 2
  ├── Replica 3
  ├── Backup/snapshot
  └── Log shipping/CDC pipeline
~~~

Mỗi bản sao có thể chứa password verifiers đủ để tấn công **offline** khi bị lộ. Rate limit API không ngăn attacker chạy dictionary attack trên DB dump.

### Defense in depth

1. **Password KDF** đúng: Argon2id hoặc scrypt/bcrypt/PBKDF2 theo policy, với cost phù hợp.
2. **Salt riêng**, format/version và tham số được bảo vệ khỏi tampering.
3. **Quyền tối thiểu**: read-only replica không có nghĩa mọi service được quyền đọc toàn bộ bảng credentials.
4. **Encryption at rest và in transit** giữa primary, replicas, backup và CDC workers.
5. **Secret separation**: pepper/key ở secret manager/KMS/HSM thay vì cùng database dump.
6. **Access auditing** và cảnh báo unusual bulk reads/exports.
7. **Backup retention, off-site permissions và data lifecycle**, bao gồm bản sao lịch sử.
8. **Hardening host/container** để giảm nguy cơ đọc process memory/disk.
9. **Giảm số bản sao không cần thiết**; không replica bảng credential sang analytics/warehouse nếu không có nhu cầu hợp pháp và bảo vệ tương đương.
10. **Incident response** khi một replica/backup bị lộ, bao gồm đánh giá forced reset, MFA và thông báo.

### “Replica chỉ đọc” chưa đủ an toàn

Read-only là đặc tính hạn chế **ghi**, không tự bảo vệ dữ liệu khỏi bị đọc/copy. Một tài khoản DB có quyền SELECT password_verifier trên read replica vẫn có thể xuất toàn bộ verifier nếu bị compromise.

Áp dụng role-based access, network policy, encrypted connections, credential rotation và giới hạn truy cập dữ liệu nhạy cảm ở mọi node.

### Xóa account và backup retention

Khi xóa một credential ở primary, replica có thể áp dụng thao tác xóa sau; backup/snapshot lịch sử có thể vẫn giữ bản ghi tới hết retention. Không tuyên bố “đã xóa khỏi mọi bản sao” ngay sau một DELETE primary nếu chưa kiểm tra quy trình lưu trữ.

**Không dùng replication như cơ chế secure erase.** Xóa dữ liệu, retention, backup lifecycle và quyền riêng tư là một bài toán riêng cần quy trình được xác nhận.

## 20. Availability vs consistency: khi primary không truy cập được

Giả sử auth service ở region B không kết nối được primary ở region A nhưng vẫn đọc được replica B.

Một lựa chọn tưởng hấp dẫn:

~~~text
if primary_is_unreachable:
    verify_password_against_local_replica()
    issue_full_session()
~~~

Đây là **fail-open consistency** nếu replica có thể stale mà hệ thống không chứng minh được freshness. Kẻ tấn công biết mật khẩu cũ có thể chờ hoặc cố tận dụng outage.

### Các chiến lược an toàn hơn

| Trường hợp | Hướng xử lý cần đánh giá |
| --- | --- |
| Primary available | Đọc credential/security state có thẩm quyền |
| Replica chưa theo kịp commit fence | Chờ trong deadline, primary fallback hoặc fail closed |
| Primary unreachable, replica freshness không chứng minh được | Không cấp full session dựa trên verifier có khả năng stale |
| Đã có session hợp lệ trước sự cố | Quyết định chấp nhận theo revocation policy/threat model, không tự làm tất cả token hợp lệ vô hạn |
| Recovery/reset trong outage | Thường tạm dừng thao tác nhạy cảm nếu không thể commit/verify quyền |
| Một cluster mới đã được promote an toàn | Chuyển routing tới leader mới sau fencing và reconcile |
| KMS/pepper unavailable | Không bỏ pepper để verify theo đường yếu |

Một số hệ thống có **lease/consistency certificates, consensus store hoặc kiến trúc phân tán đặc biệt** cho phép tiếp tục đọc mạnh trong sự cố. Có thể dùng nếu guarantee được chứng minh; không đơn giản áp dụng cho mọi primary–replica DB.

### Availability không nên thắng bằng hạ cấp MFA

Đường đăng nhập không thể xác minh MFA do provider lỗi cũng không được tự cấp quyền chỉ vì mật khẩu đúng. Replication stale và MFA outage là **hai failure mode khác nhau**, nhưng cùng nguyên tắc: không mở đường yếu hơn khi thành phần bảo mật bị lỗi.

## 21. Backup, disaster recovery và phục hồi dữ liệu xác thực

Khôi phục database từ backup cũ có thể đưa hệ thống trở lại trạng thái **trước một số password changes/revocations**. Đây là một rủi ro cần được ghi rõ trong disaster recovery plan.

~~~text
Backup lúc 10:00:
  account.password_version = 3

10:05:
  user đổi mật khẩu vì lộ secret → version 4
  sessions cũ bị revoke

10:10:
  primary bị sự cố, phục hồi backup lúc 10:00
  version 3 xuất hiện lại nếu không reconcile
~~~

Với account security, đây không chỉ là mất vài phút cập nhật profile. **Mật khẩu hoặc session đã bị thu hồi có thể được phục hồi.**

### Runbook cần có

- Kiểm kê mốc backup và commit positions thực tế đã phục hồi.
- Xác định liệu các thay đổi bảo mật được ack sau mốc đó có thể bị mất không.
- Kiểm tra outbox/audit log độc lập có giúp xác định credential changes bị mất hay không; không coi nó là bản sao bí mật có thể tự áp dụng.
- Đảm bảo leader cũ đã fencing và không còn writer song song.
- Nếu có khả năng mất password reset/revocation, cân nhắc **tạm chặn xác thực bị ảnh hưởng, cưỡng bức reset/reauth, thu hồi phiên, hoặc reconciliation có giám sát**.
- Không phục hồi password hash cũ từ log rồi giả định nó vẫn được phép sử dụng.
- Kiểm tra khả năng giữ tính nhất quán giữa credentials, MFA factors, session state và reset tokens.
- Ghi audit và thực hiện thông báo phù hợp theo chính sách sự cố.

### RPO cho dữ liệu credential

Nếu tổ chức đặt RPO có thể mất vài phút cho dữ liệu ít nhạy cảm, điều đó **không nhất thiết phù hợp cho password changes/revocations**. Có thể cần một durability/consistency tier riêng cho dữ liệu bảo mật.

RPO và RTO là mục tiêu vận hành; cần kiểm tra triển khai và test DR thật sự đáp ứng, không chỉ ghi con số trong tài liệu.

## 22. Phân loại dữ liệu: cái gì được đọc eventual, cái gì phải authoritative?

Một cách thiết kế API rõ là đánh dấu tính nhạy cảm của query:

~~~text
AUTH_CRITICAL_READ:
  password verifier
  account disabled status
  MFA factor active/revoked
  credential / session versions
  reset token used/revoked state

EVENTUAL_READ_OK:
  avatar
  non-security preferences
  login analytics
  dashboard aggregates
~~~

Điều này giúp ngăn một ORM/router âm thầm chuyển mọi SELECT sang read replica.

### Ví dụ cấu trúc service

~~~text
IdentityRepository:
  read_profile_replica(account_id)

SecurityRepository:
  read_credential_authoritative(account_id)
  read_security_state_authoritative(account_id)
  change_password_authoritative_with_cas(...)
  consume_recovery_code_authoritative_atomic(...)
  revoke_sessions_authoritative(...)

AuditPublisher:
  process_outbox_idempotently(...)
~~~

**Tên phương thức thể hiện contract**, nhưng không đủ nếu connection pool thực sự vẫn định tuyến sang replica. Cần integration tests chứng minh đường đọc được dùng đúng node và thỏa consistency guarantee.

### Router có thể bị sai do cấu hình

Một số framework có chiến lược đọc từ replica theo annotation hoặc transaction read-only. Nếu auth handler vô tình đánh dấu readOnly=true rồi ORM chuyển query sang follower, hệ thống có thể xuất hiện stale verifier mà code không rõ.

Cần test các đường:

- Login web/mobile/API.
- MFA completion.
- Password change/reset.
- Admin disable/lock.
- Session refresh/token exchange.
- Account recovery/credential enrollment.
- Legacy login và password hash rehash.
- Các endpoint hỗ trợ khách hàng.

Không chỉ kiểm tra một endpoint /login trên một instance.

## 23. Pseudocode: AuthenticationRepository với authoritative boundary

Ví dụ dưới đây dùng kiểu Python-like, không phải package có thể chạy trực tiếp. Mục đích là xác định **nơi yêu cầu consistency** mà không tự triển khai password KDF.

~~~python
from dataclasses import dataclass
from enum import Enum

class AuthResult(Enum):
    REJECTED = "rejected"
    PREAUTH = "preauth"
    ALLOWED = "allowed"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"

@dataclass(frozen=True)
class CredentialSnapshot:
    account_id: str
    verifier: str
    scheme: str
    input_profile: str
    verifier_revision: int
    secret_version: int

@dataclass(frozen=True)
class SecuritySnapshot:
    account_id: str
    secret_version: int
    factor_version: int
    session_epoch: int
    disabled: bool

def password_login(identifier, candidate, repositories, kdf, policy):
    # 1. Admission có giới hạn và định danh account theo server.
    if not policy.global_and_source_admit(identifier):
        return AuthResult.REJECTED

    account_id = repositories.resolve_account(identifier)
    if not policy.account_admit_atomically(account_id):
        return AuthResult.REJECTED

    # 2. Không đọc verifier từ eventual replica.
    cred = repositories.security_authoritative.read_credential(account_id)
    if cred is None:
        return AuthResult.REJECTED

    # 3. Metadata/cost bounds được kiểm tra trước KDF.
    if not policy.scheme_and_cost_allowed(cred):
        return AuthResult.TEMPORARILY_UNAVAILABLE

    # 4. kdf.verify là adapter thư viện Argon2id/bcrypt/scrypt/PBKDF2.
    if not kdf.verify_using_record_profile(candidate, cred):
        return AuthResult.REJECTED

    # 5. Verify có thể tốn thời gian; state có thể đã đổi.
    state = repositories.security_authoritative.read_security(account_id)
    if state.disabled or state.secret_version != cred.secret_version:
        return AuthResult.REJECTED

    # 6. MFA được thực hiện trong pre-auth flow, factor version ràng buộc.
    # Không cấp full session chỉ vì password đúng.
    repositories.session.start_limited_preauth(
        account_id=account_id,
        secret_version=cred.secret_version,
        factor_version=state.factor_version,
        session_epoch=state.session_epoch,
    )
    return AuthResult.PREAUTH

def complete_mfa(pending, proof, repositories, mfa_provider, policy):
    if not mfa_provider.verify_registered_factor(pending, proof):
        return AuthResult.REJECTED

    # Phải có consistency guarantee đủ mạnh khi cấp full session.
    state = repositories.security_authoritative.read_security(
        pending.account_id
    )
    if state.disabled:
        return AuthResult.REJECTED
    if state.secret_version != pending.secret_version:
        return AuthResult.REJECTED
    if state.factor_version != pending.factor_version:
        return AuthResult.REJECTED
    if state.session_epoch != pending.session_epoch:
        return AuthResult.REJECTED

    if not policy.assurance_sufficient(pending, proof, state):
        return AuthResult.REJECTED

    # Session/token validation cũng phải xử lý revocation sau cấp phát.
    repositories.session.issue_full_session_with_versions(state)
    return AuthResult.ALLOWED
~~~

### Những giới hạn của pseudocode

- Nó **không phải** hệ thống mật mã hoàn chỉnh; chỉ là ví dụ về read boundaries.
- KDF adapter phải dùng thư viện đã được review, salt và metadata, không tự tính SHA-256 một vòng.
- Một read security state ngay trước issue vẫn có thể bị race với một password change sau đó; token consumption cần session revocation checks.
- Pre-auth không được truy cập API thường.
- MFA challenges/recovery codes cần purpose, TTL, replay protection và atomic consume.
- Nếu authoritative store unavailable, repo phải trả lỗi rõ và **không tự fallback sang replica stale**.
- Account resolution/alias cũng cần tránh cross-account collisions và enumeration.
- Lỗi dữ liệu hoặc backend KDF không được nuốt thành password mismatch hay success.
- Cần test transaction isolation, retry và network failures theo DB cụ thể.

## 24. Một mô hình consistency fence cho read replica

Trong hệ DB có hỗ trợ commit position và replay visibility đáng tin, có thể cân nhắc một lớp:

~~~text
read_security_with_minimum_revision(account_id, min_commit_position):
    if replica_has_applied(min_commit_position):
        result = replica.read(account_id)
        if read_snapshot_is_guaranteed_at_least(min_commit_position):
            return result

    return primary_or_strong_read(account_id)
~~~

**Điều kiện quan trọng:** min_commit_position phải đáng tin và đủ mới để bảo vệ quyết định. Với một login mới của attacker không có session từ lần đổi password, không có fence trong request không chứng minh replica chưa stale.

Một **consistency token từ một lần ghi trước đó** hữu ích cho read-your-writes của người dùng đó, nhưng không tự giải quyết mọi lần login từ bên thứ ba. Vì vậy kiến trúc đơn giản nhất thường là **authoritative read cho mọi password verification** hoặc một storage model có read mạnh được chứng minh.

### Lag metrics không phải freshness proof theo từng account

“Replica lag dưới 100 ms” là metric tổng hợp, **không chứng minh** lần đọc một account cụ thể đã nhìn thấy commit password change. Lag có thể tăng ngay sau phép đo, replication có thể bị partition, hoặc snapshot query đã được tạo trước commit.

Không lấy metric lag và ngưỡng tùy ý để tuyên bố “nếu dưới 100 ms thì cho phép password cũ”.

## 25. Monitoring và alerting cho auth + replication

Một nền tảng cần giám sát đồng thời **replication health** và **authentication correctness**.

| Tín hiệu | Giá trị sử dụng |
| --- | --- |
| Replica receive/write/replay lag | Phân biệt log tới, được ghi và được áp dụng |
| Primary commit latency | Phát hiện thời gian chờ durability/quorum |
| Leader epoch / promotion count | Theo dõi failover, split-brain và thay topology |
| Lost/uncertain commit incidents | Kiểm tra khả năng mất acknowledged security write |
| Authoritative read failure rate | Biết khi nào auth fail closed do thiếu nguồn đọc mạnh |
| Auth rejection due to version mismatch | Phát hiện password changed trong lúc verify |
| Old credential rejected after change | Bằng chứng regression tests/telemetry, không log password |
| Credential CAS conflict rate | Phát hiện race rehash/change/reset |
| Session revocation check failures | Phát hiện store unavailable hoặc stale |
| Cache invalidation lag / event version skew | Kiểm tra projection có bị chậm/lùi version |
| Outbox backlog / DLQ depth | Security notifications/audit/cache updates có bị kẹt |
| KDF verify p50/p95/p99 | Đo tài nguyên xác minh từng scheme/cost band |
| KDF in-flight / memory pressure | Phòng CPU/RAM DoS khi Argon2id/scrypt được gọi nhiều |
| Account/source limiter outcomes | Phát hiện password spraying/brute force |
| Suspicious login after recovery | Điều tra account takeover sau reset |
| Unauthorized DB replica access | Phát hiện bulk export của verifier |

### Không ghi bí mật vào metric

- Không đưa plaintext password, raw hash/PHC, pepper, OTP hoặc reset token vào labels.
- Tránh account ID, raw email, raw IP làm metric label high-cardinality.
- Audit điều tra có thể cần account_id và correlation_id nhưng phải phân quyền, retention và giảm dữ liệu nhạy cảm.
- Đặt cảnh báo dựa trên baseline và rủi ro của hệ thống, không chép ngưỡng lag/saturation từ tài liệu minh họa.

### Một cảnh báo hữu ích về policy

Nếu read replica đang chậm hoặc không có authoritative read, monitoring nên giúp phân biệt:

- **Login rejected vì sai password**.
- **Login không thể xác minh an toàn vì consistency unavailable**.

Client response có thể là lỗi chung/chờ thử lại để tránh enumeration, nhưng đội vận hành cần phân loại đúng nguyên nhân; không nên gộp mọi trường hợp thành BAD_PASSWORD.

## 26. Ma trận kiểm thử replication với credential changes

Dùng môi trường thử nghiệm có khả năng **chủ động tạo lag, failover và lỗi mạng**, với account và password **giả**.

| Tình huống | Kỳ vọng bảo mật |
| --- | --- |
| Đăng ký account mới, replica chưa cập nhật | Login theo authoritative path thấy account mới; không leak enumeration |
| Đổi password đã commit, replica vẫn giữ hash cũ | Password cũ **không được cấp full session** |
| Đổi password, login bằng password mới ngay | Read-your-writes đúng hoặc xử lý tạm thời an toàn |
| Reset password, replica chậm nhiều giây | Không chấp nhận password cũ để cấp token mới |
| MFA bị vô hiệu/thu hồi, replica chậm | Không chấp nhận factor cũ |
| Account disabled, replica vẫn ghi active | Không cấp phiên hoặc quyền sử dụng phiên theo policy |
| Session revocation epoch tăng, cache cũ | Token/session phải bị từ chối theo cơ chế revocation |
| Read replica outage | Không fallback sang snapshot cũ không chứng minh freshness |
| Primary outage | Không tự bỏ consistency/MFA, fail closed hoặc promotion an toàn |
| Replica receive log nhưng chưa replay | Không nhầm receive với read visibility |
| Query snapshot tạo trước commit | Không dùng snapshot đó để chứng nhận auth hiện hành |
| Leader failover sau password change đã ack | Không làm password cũ sống lại; hoặc áp dụng runbook nếu RPO không bảo đảm |
| Leader cũ tiếp tục ghi sau promotion | Fencing ngăn stale writer |
| Hai region cùng reset password | Có một serialization/conflict policy bảo mật; không last-write-wins ngẫu nhiên |
| Rehash cũ cạnh tranh reset | CAS thất bại, không ghi đè password mới |
| Rehash cũ cạnh tranh change | Không ghi đè; session issuance tôn trọng secret_version |
| Duplicate outbox event | Consumer idempotent, không gửi thông báo nhiều lần ngoài policy |
| Out-of-order v43 rồi v42 | Projection không lùi security version |
| Missing outbox event | Login vẫn authoritative; retry/DLQ được giám sát |
| Invalidate cache trễ | Không cấp session dựa trên verifier cache cũ |
| Stale account aliases | Không định tuyến sang sai credential/account |
| Bcrypt/Argon2id mix giữa replicas | Không algorithm confusion; dùng đúng format theo snapshot |
| PHC cost bất thường được replicate | Chặn trước KDF; không tạo RAM exhaustion |
| Một region thiếu pepper key | Fail closed, không bypass pepper |
| Library version khác giữa regions | Mọi node đọc được target format trước khi create |
| Password change commit response timeout | Idempotent reconciliation, không thông báo success mù |
| DR restore backup trước lần reset | Phát hiện lost security state và khống chế quyền |
| DB replica bị lộ | Quyền hạn, audit, encryption và incident runbook được kiểm chứng |
| Login credential stuffing qua nhiều IP | Per-account/source/global limiter và KDF budget hoạt động |
| Recovery code dùng từ hai regions cùng lúc | Atomic consume, chỉ một request có hiệu lực |
| Password reset token bị replay ở hai nodes | Atomic consume một lần |
| Event payload notification | Không có password/hash/pepper/token trong payload |
| Security logs/metrics | Không chứa plaintext hoặc verifier không cần thiết |

### Kịch bản kiểm thử quan trọng nhất

~~~text
Given:
  Primary account version=7, password=P0
  Replica version=7

When:
  Chủ tài khoản đổi thành P1 và primary xác nhận commit version=8
  Cố tình chặn việc replica apply version=8
  Gửi login bằng P0 tới tất cả auth nodes

Then:
  Không node nào được cấp full session dùng P0.
  Login bằng P1 phải theo contract về read consistency.
  Replica lag không làm hệ thống tự hạ cấp policy.

And:
  Sau khi replica catch up, mọi đường login đều thống nhất P1.
~~~

**Test chỉ kiểm tra UI báo lỗi không đủ.** Phải kiểm tra thực tế rằng không có session/token có quyền được cấp, kể cả qua API mobile/legacy/refresh endpoint.

### Kiểm thử failover có mất commit

~~~text
Given:
  Password change được primary ack
  Replica chưa chứa thay đổi

When:
  Mô phỏng primary mất vĩnh viễn và thực hiện promotion

Then:
  Hệ thống hoặc chứng minh commit không mất theo guarantee,
  hoặc kích hoạt chế độ an toàn/reconciliation;
  không âm thầm coi password cũ là hợp lệ.
~~~

Không cố gây lỗi production để thử bài học. Sử dụng **chaos environment được phép**, credentials giả và lịch trình kiểm thử rõ.

## 27. Đo hiệu năng khi chuyển auth read sang primary

Một phản đối phổ biến: “Nếu mọi login đọc primary, database sẽ quá tải”. Đây là thách thức capacity hợp lệ; nhưng cần đo để tối ưu mà không vi phạm tính đúng đắn.

Các thành phần chi phí của login:

~~~text
T_total =
  network hop
  + account lookup
  + credential read
  + password KDF verify
  + MFA/step-up
  + session issuance
  + auditing overhead
~~~

Trong nhiều triển khai, Argon2id/scrypt/bcrypt/PBKDF2 verify có chi phí đáng kể, nên việc một read credential đến primary thêm một network hop không nhất thiết là phần chiếm đa số. Nhưng **không được giả định** điều đó với mọi topology; phải benchmark.

### Những tối ưu ít rủi ro hơn

- Dùng primary pool chuyên cho auth-critical reads, với quota và connection management.
- Tối ưu index account_id/username canonical mapping.
- Giảm truy vấn lặp bằng transactional/snapshot read có semantics rõ, không phải cache stale tùy tiện.
- Đưa computation KDF vào worker pool hữu hạn, quản lý memory budget.
- Phân vùng dữ liệu theo account cùng authoritative shard.
- Tối ưu network placement giữa auth service và primary.
- Sử dụng DB read consistency API chính thức nếu provider hỗ trợ và chứng minh guarantee.
- Tách analytics/profile reads ra read replicas, để capacity của primary tập trung security writes/reads.

**Không giảm work factor của password KDF chỉ để bù cho replica lag.** Chúng giải quyết những vấn đề khác nhau: KDF bảo vệ offline guessing; replication consistency bảo vệ state và revocation.

## 28. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Đọc password verifier từ replica eventual rồi cấp full session | Password cũ có thể còn hiệu lực | Authoritative/strong consistency read |
| Thấy replica lag <100 ms nên tin mọi credential mới | Metric tổng hợp không chứng minh snapshot | Per-request guarantee hoặc primary |
| Synchronous commit = mọi replica đã replay | Nhầm receipt/durability với visibility | Xác minh semantics DB/provider |
| Chỉ đọc hash từ primary, factor status từ cache stale | MFA/account revoke có thể bị bỏ qua | Consistent security state |
| Gửi password-changed email trước commit | Thông báo sai nếu rollback | Transactional outbox sau commit |
| Update rehash không CAS | Ghi đè password reset/change mới | Version-checked update |
| CAS thất bại thì UPDATE mù | Phá chính mục tiêu của CAS | Bỏ rehash, reconcile |
| Chỉ chặn session bằng TTL của password cache | Vẫn có cửa sổ cấp token sống lâu | Authoritative validity check |
| Multi-primary credential dùng last-write-wins | Conflict có thể làm password cũ sống lại | Consensus/single writer/fencing |
| Promote follower thiếu acknowledged commit | Mất password reset/revocation | Durability policy và DR runbook |
| Leader cũ không bị fenced | Split-brain và ghi đè | Storage-level fencing/epoch |
| Gắn commit fence do client tự khai | Attacker bỏ/sửa fence | Server-controlled trusted state |
| Out-of-order events được apply mù | Security projection lùi version | Idempotency + version checks |
| Tự retry password change sau timeout mà không reconcile | Trùng side effects/ghi đè | Request ID, authoritative state reconciliation |
| Replicate pepper chung trong DB | Một DB dump lộ cả verifier + pepper | Secret manager/KMS/HSM |
| Cho mọi analytics consumer đọc bảng credentials | Mở rộng blast radius | Least privilege và data minimization |
| Ghi password/hash vào event payload | Lộ trên queue/log | Không chứa secrets; dùng event metadata |
| KMS lỗi thì bỏ pepper | Hạ cấp bảo mật | Fail closed |
| DB read-only replica được coi vô hại | SELECT có thể export mọi verifier | ACL, encryption, audit |
| Khôi phục backup cũ không kiểm tra revocation | Old password/session có thể sống lại | DR reconciliation và security response |
| Bỏ qua rate limiting vì Argon2id mạnh | Online brute force/DoS vẫn xảy ra | Admission + KDF concurrency |
| Đổi cost metadata trong replica để “nâng cấp” | Digest không tương ứng | Rehash từ password đã verify |
| Tự fallback SHA-256 khi node thiếu Argon2id | Algorithm downgrade | Phased rollout, fail closed |

## 29. Bài tập tình huống

Một nền tảng có hai region:

- **Region A:** primary DB và auth service A.
- **Region B:** asynchronous read replica và auth service B.
- Password mới được tạo bằng **Argon2id** với salt riêng và m/t/p được benchmark.
- Tài khoản cũ vẫn có **bcrypt/PBKDF2** thuộc legacy allowlist.
- Các phiên được quản lý qua một token service dùng session epoch.
- Một event bus phát PASSWORD_CHANGED để invalidation cache và gửi email.

Một người dùng phát hiện password bị lộ, đổi từ **P0** sang **P1** ở Region A. Replica B đang lag 4 giây.

### Câu hỏi 1. Vì sao login P0 ở B có thể thành công dù password hashing đúng?

**Gợi ý:** B đang đọc verifier cũ của P0. Argon2id/bcrypt verify đúng với dữ liệu cũ, nhưng dữ liệu đó không phải authoritative credential hiện hành.

### Câu hỏi 2. TTL của cache B là 2 giây, có đủ chống rủi ro không?

**Gợi ý:** Không. Một lần login trong cửa sổ stale vẫn có thể tạo token sống lâu. Cần source/freshness guarantee và session revocation policy.

### Câu hỏi 3. Nếu B chỉ nhận event sau 4 giây, có thể dựa vào event invalidate cache để cấp session ngay không?

**Gợi ý:** Không. Event là projection bất đồng bộ, không bảo đảm đã tới trước login request. Login phải dựa vào nguồn có thẩm quyền hoặc consistency guarantee đủ mạnh.

### Câu hỏi 4. Nếu A commit P1 rồi bị mất nguồn WAL trước khi B áp dụng, khi promote B phải làm gì?

**Gợi ý:** Đây là lost acknowledged write. Cần durability/promotion guarantee; nếu không chứng minh được, dùng runbook reconciliation, tạm hạn chế auth bị ảnh hưởng và xử lý revocation/reset.

### Câu hỏi 5. Nếu B nhận event PASSWORD_CHANGED version=12 trước version=11, cần làm gì?

**Gợi ý:** Consumer phải idempotent, kiểm tra version và không được đưa state lùi về version 11.

### Câu hỏi 6. Đổi password P0 → P1 có cần thu hồi session không?

**Gợi ý:** Theo policy bảo mật của dịch vụ. Nếu session revocation được yêu cầu, cập nhật trạng thái có thẩm quyền nhất quán với credential change và kiểm tra trên đường sử dụng token.

### Câu hỏi 7. Login A đang rehash bcrypt P0 đồng thời người dùng đổi password thành P1. Cách tránh ghi đè?

**Gợi ý:** CAS trên credential revision và old verifier. Nếu revision đã đổi, rehash phải dừng/hoãn, không UPDATE mù.

### Câu hỏi 8. Pepper nằm trong DB replica có hợp lý không?

**Gợi ý:** Không. Pepper phải tách khỏi DB, quản lý quyền qua secret manager/KMS/HSM. Salt có thể nằm cùng hash, nhưng pepper không phải salt.

### Câu hỏi 9. Nếu B không thể đọc primary trong vài phút, có nên cho login password-only tạm thời?

**Gợi ý:** Không tự fail open. Không thể bảo đảm verifier/factor/revocation còn hiệu lực thì không cấp full session; dùng phương án outage an toàn hoặc promotion được bảo đảm.

### Câu hỏi 10. Nếu mọi request login chuyển về primary gây tăng latency, tối ưu ra sao?

**Gợi ý:** Benchmark DB vs KDF, tối ưu shard/pool/index/network, rate limit/KDF semaphore và cân nhắc consistent reads chính thức; không dùng read replica stale làm nguồn quyết định bảo mật.

## 30. Câu hỏi tự kiểm tra

**1. Database replication là gì?**  
Duy trì các bản sao dữ liệu trên nhiều node, thường để tăng khả dụng và khả năng đọc, với mức nhất quán phụ thuộc cơ chế.

**2. Replica lag ảnh hưởng password login thế nào?**  
Nó có thể trả verifier cũ, làm password đã bị thay/revoke vẫn được chấp nhận nếu app tin trực tiếp.

**3. Vì sao password KDF đúng không đủ tránh stale login?**  
KDF chỉ kiểm tra candidate có khớp **verifier được cung cấp** hay không; không biết verifier đó đã bị thu hồi.

**4. “Synchronous” có đảm bảo mọi replica query đã thấy commit không?**  
Không tự động. Cần phân biệt nhận WAL, ghi bền và replay/visibility theo provider.

**5. Khi nào nên đọc authoritative state?**  
Khi verify credential, xác minh MFA/recovery và cấp/kiểm tra quyền liên quan account/session, trừ khi có consistency guarantee tương đương.

**6. Read-your-writes có giải quyết tất cả login từ attacker không?**  
Không. Fence gắn với một write trước đó của một client không tự chứng minh freshness của mọi login không có fence.

**7. Vì sao CAS cần thiết cho opportunistic rehash?**  
Để login cũ không ghi đè password change/reset mới.

**8. Outbox giúp việc gì?**  
Đảm bảo security event được ghi bền cùng transaction credential và consumer chỉ xử lý sau commit, với retry/idempotency.

**9. Vì sao notification sau commit không thể là bước kiểm tra login hiện hành?**  
Vì notification/event delivery thường bất đồng bộ và có thể chậm hoặc trùng; auth cần state có thẩm quyền.

**10. Failover nguy hiểm ra sao với reset password?**  
Promoted replica thiếu acknowledged commit có thể hồi sinh verifier/password cũ.

**11. Split-brain là gì?**  
Hai node cùng tin mình có quyền ghi, có thể gây credential conflicts; cần election/fencing/ordering đúng.

**12. Một read-only replica có thể bị lộ password hash không?**  
Có. Quyền SELECT/export vẫn làm DB dump bị lộ nếu không kiểm soát.

**13. Pepper có nên replicate cùng salt và hash trong DB không?**  
Không. Pepper là secret ngoài DB; salt thường là metadata công khai.

**14. Rate limiting có chặn offline guessing từ replica dump không?**  
Không. Attacker thử candidate trên máy riêng; cần KDF, salt và chính sách mật khẩu.

**15. Một access token đã phát hành trước password change có tự hết hiệu lực khi replica cập nhật không?**  
Không. Phải có session revocation/version validation hoặc cơ chế tương đương theo policy.

**16. Có thể dùng timestamp last-write-wins để quyết định password mới nhất không?**  
Không nên coi đó là bảo đảm đủ trong multi-leader; clock skew và conflict có thể làm mất security changes.

**17. Vì sao cần test failover và replication lag, không chỉ test API bình thường?**  
Vì lỗi chỉ xuất hiện trong khoảng stale state, partition, reordering và promotion.

**18. Có thể tăng Argon2id memory cost để sửa replica lag không?**  
Không. KDF chống offline guessing; replication consistency bảo vệ state và revocation.

## Ghi nhớ cốt lõi

**Database replication là vấn đề bảo mật trực tiếp của password hashing khi các bản sao có thể trả trạng thái xác thực cũ.** Một password verifier hoàn toàn hợp lệ về Argon2id/bcrypt/scrypt/PBKDF2 vẫn có thể là **verifier đã bị thu hồi**. Với login, password change/reset, MFA và session revocation, phải đọc hoặc kiểm tra **state có thẩm quyền**, hiểu chính xác sync/async/LSN/replay semantics và **không cấp full session dựa trên stale replica/cache**. Sử dụng **CAS và versioning** để chống concurrent rehash ghi đè thay đổi mới, **transactional outbox** cho event sau commit, **fencing** cho failover và runbook khi restore/replication làm mất acknowledged changes. Các replicas, backups và CDC cũng làm tăng số bản sao password hash cần bảo vệ: vẫn phải dùng **salt riêng, KDF mạnh với work factor phù hợp, pepper ngoài DB, rate limiting, MFA và kiểm soát phiên**. Tính nhất quán của dữ liệu credential và độ khó đoán mật khẩu là **hai lớp bảo vệ bổ sung cho nhau**.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper và nâng cấp verifier.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác minh đăng nhập, MFA, throttling, account enumeration và phiên.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — quản lý session/token và revocation.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset token, thời hạn và chống replay.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý pepper/key và phân quyền.
- [PostgreSQL — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html) — các chế độ replication và tradeoff.
- [PostgreSQL — WAL Configuration](https://www.postgresql.org/docs/current/wal-configuration.html) — WAL, durability và các lựa chọn cấu hình.
- [PostgreSQL — Replication Functions](https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-REPLICATION) — các chức năng quan sát tiến trình replication.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/) — consistency models, replication, transactions và failover.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — KDF memory-hard và tham số Argon2id.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt và tham số N/r/p.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC và metadata.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, authenticator và account recovery.

