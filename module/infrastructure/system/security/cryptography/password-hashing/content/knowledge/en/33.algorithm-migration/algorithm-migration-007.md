# Đo tiến độ migration thuật toán password hashing

> **Chương:** Migration thuật toán
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Đo được **bao nhiêu password credential thật sự đã đạt chính sách mục tiêu, còn bao nhiêu chưa đạt, vì sao tiến độ chững lại**, và liệu migration có làm suy giảm an toàn hay khả năng đăng nhập không. Biết định nghĩa mẫu số và policy, phân loại credential, đối soát snapshot database với event rehash-on-login, lập dashboard, đo cohort và quyết định thời điểm dừng verifier legacy.

## 1. Vì sao không thể chỉ đếm số lần gọi hàm hash?

Một hệ thống chuyển từ bcrypt/PBKDF2 sang Argon2id, hoặc tăng cost cho Argon2id, nhằm làm cho việc thử mật khẩu **ngoại tuyến** từ bản sao database bị đánh cắp trở nên tốn CPU và/hoặc RAM hơn. Migration chỉ thành công khi **credential đang có hiệu lực** đã được tạo bằng thuật toán và tham số được phê duyệt.

Giả sử hệ thống ghi nhận 20.000 lần gọi hàm Argon2id trong tuần. Con số đó chưa cho biết:

- Có bao nhiêu **credential khác nhau** đã được thay đổi?
- Bao nhiêu lần gọi là **đăng ký mới, reset, đổi mật khẩu** hoặc rehash-on-login?
- Bao nhiêu hash mới **chưa từng commit**, do transaction rollback hoặc CAS conflict?
- Bao nhiêu tài khoản vẫn đang **đăng nhập bằng hash cũ**?
- Hash Argon2id mới có thực sự đạt **m/t/p, format và input profile** mục tiêu không?
- Có đường đăng nhập legacy hoặc instance chưa hỗ trợ **đọc format mới** không?
- Tỷ lệ đăng nhập thành công, độ trễ và bộ nhớ KDF có bị ảnh hưởng?

**Không dùng số lời gọi KDF như bằng chứng hoàn thành migration.** Cần đo song song:

| Loại số liệu | Câu hỏi | Nguồn tốt nhất |
| --- | --- | --- |
| **Stock / trạng thái** | Hiện có bao nhiêu credential trong scope đạt policy? | Credential database và bộ phân loại đáng tin cậy. |
| **Flow / thay đổi** | Trong khoảng thời gian đã cố nâng, commit, conflict, lỗi bao nhiêu lần? | Sự kiện ứng dụng/audit/outbox có dedup. |
| **Health / chất lượng** | Migration có gây login failures, tăng latency, OOM hay rollback không? | Auth metrics, resource metrics, canary test. |
| **Exposure / tồn đọng** | Nhóm nào còn hash legacy và vẫn có thể login? | Snapshot theo account, loại credential, tuổi lần đăng nhập. |

Số liệu trạng thái là **nguồn sự thật cuối cùng** về số password hash còn dùng được; sự kiện giải thích **điều gì đã xảy ra** để đi đến trạng thái đó.

## 2. Định nghĩa chuẩn “đã migrate” bằng policy có phiên bản

Một credential chỉ nên được gắn nhãn **compliant** nếu đáp ứng *chính sách mục tiêu* đã được phê duyệt. Ví dụ minh họa:

~~~yaml
target_policy_id: argon2id-2026-q4
scheme: argon2id
algorithm_version: 19
memory_cost_kib: 65536
time_cost: 3
parallelism: 1
salt_length_bytes: 16
digest_length_bytes: 32
input_profile: utf8_nfc_v1
pepper_version: key-v3 # Chỉ khi hệ thống có sử dụng pepper
~~~

Các thông số là **ví dụ để giảng dạy**, không phải khuyến nghị cố định cho tất cả ứng dụng. Phải đối chiếu hướng dẫn hiện hành của OWASP/RFC 9106 và benchmark thực tế theo CPU, RAM, tải đồng thời và mục tiêu độ trễ.

Một bản ghi có tiền tố **argon2id** chưa chắc compliant:

- Có thể dùng **m/t/p quá cũ**, version không hỗ trợ, salt/digest length không đúng profile.
- Có thể dùng **password input profile** (Unicode normalization/encoding) khác với chính sách mới.
- Có thể có **pepper version** không còn được phép cho hash mới.
- Có thể chỉ là một bản sao trong khi ứng dụng vẫn chấp nhận **legacy credential khác** cho cùng tài khoản.
- Có thể đã bị reset/thu hồi sau lúc assessment chạy.

**Đọc metadata không chứng minh mọi thuộc tính bảo mật.** Độ dài salt trong PHC không tự chứng minh salt đã được sinh bằng CSPRNG. Điều đó được bảo đảm bởi thư viện, quy trình tạo hash và kiểm thử. Cũng không thể suy ra mật khẩu người dùng đủ mạnh, có MFA hay đã từng bị lộ chỉ từ scheme/cost.

### Phân biệt các phiên bản

| Version | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Algorithm version** | Biến thể/phiên bản hàm mật mã. | v=19 trong PHC Argon2id. |
| **KDF policy version** | Cost, độ dài salt/digest, thuật toán cho hash mới. | argon2id-2026-q4. |
| **Input profile version** | Unicode/UTF-8 và quy tắc tiền xử lý password. | raw_utf8_v0, utf8_nfc_v1. |
| **Pepper version** | Khóa bí mật bổ sung ngoài DB, nếu có. | key-v3. |
| **Classifier version** | Logic đánh giá compliant/outdated/invalid. | inventory-classifier-v2. |
| **Credential revision** | Lần thay đổi bản ghi hash hiện hành. | 17, 18, 19... |

Không nên đồng nhất **phiên bản thư viện** với phiên bản hash hay chính sách. Một bản nâng cấp package có thể không đổi byte format, và đổi policy cũng không tự động tính lại hash cho mọi người dùng.

## 3. Chọn mẫu số: những ai thật sự nằm trong scope?

**Mẫu số** quyết định ý nghĩa của mọi tỷ lệ. Một cách phổ biến là đếm **password credentials còn được server chấp nhận để đăng nhập**, nhưng cần chốt rõ các trường hợp đặc biệt.

| Đối tượng | Thuộc scope? | Giải thích |
| --- | --- | --- |
| Active user có password credential đang sử dụng | **Có.** | Có bề mặt xác minh mật khẩu. |
| User không login nhiều tháng nhưng password vẫn hiệu lực | **Có.** | Dormant không có nghĩa hết nguy cơ. |
| Tài khoản pending activation đã có mật khẩu có thể dùng | Tùy trạng thái xác thực thật, cần ghi quy tắc. | Không dùng một cờ hiển thị UI để suy ra mật khẩu bị vô hiệu. |
| Tài khoản đã bị vô hiệu hóa **thực sự không thể password-login** | Thường loại khỏi active-login scope, báo cáo riêng. | Hash còn lưu trong backup vẫn có yêu cầu bảo vệ/retention. |
| User chỉ đăng nhập bằng SSO/passkey và **không có local password** | Không thuộc password KDF scope. | Không có hash cần migrate. |
| Service account còn dùng local password | **Có**, nên thành cohort riêng. | Cần kế hoạch rotate tránh gián đoạn tích hợp. |
| Một user có nhiều password credentials hợp lệ | Đếm **cả từng credential lẫn account**. | Một Argon2id hash không bù được legacy verifier vẫn hoạt động. |
| Password hash đã revoke, chỉ còn lưu để audit | Không thuộc active-login scope, theo dõi retention riêng. | Không được dùng để authenticate. |

Định nghĩa hai số đo:

1. **Credential-level coverage:** tỷ lệ **tất cả password credentials có thể verify** đáp ứng policy mục tiêu.
2. **Account-level coverage:** tỷ lệ tài khoản mà **mọi password credential được chấp nhận** đều compliant.

Nếu một tài khoản có một credential Argon2id và một legacy credential vẫn được chấp nhận, account-level **chưa đạt**, dù credential-level có thể tính một nửa.

**Tuyệt đối không bỏ dormant accounts khỏi scope chỉ để làm tỷ lệ đẹp.** Có thể có dashboard cohort “login trong 30 ngày”, nhưng tổng active exposure vẫn bao gồm mọi mật khẩu còn có thể dùng.

### Ghi scope cùng snapshot

~~~text
snapshot_at
target_policy_id
scope_definition_version
classifier_version
eligible_password_credential_count
eligible_password_account_count
assessment_freshness
~~~

Nếu chính sách hoặc cách chọn scope đổi, đường biểu đồ sau đó **không còn cùng một phép đo**. Phải ghi mốc thay đổi và/hoặc tính lại baseline.

## 4. Phân loại credential thành các nhóm loại trừ lẫn nhau

Một classifier đáng tin cậy đọc scheme/metadata và kiểm tra đúng policy, rồi trả **một trạng thái duy nhất**:

| Trạng thái | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| **compliant** | Scheme, parameters, input profile và các điều kiện policy đã kiểm chứng đạt target. | Không cần rehash chỉ vì package version mới. |
| **legacy_scheme** | bcrypt, scrypt, PBKDF2 hoặc scheme cũ còn được phép verify tạm thời. | Rehash-on-login hoặc password change/reset an toàn. |
| **outdated_parameters** | Đã dùng scheme mục tiêu nhưng cost/version/profile chưa đáp ứng policy. | Review sự khác biệt và nâng cấp có kiểm soát. |
| **unsupported_or_invalid** | Hash lỗi, format hỏng, scheme không hỗ trợ hoặc metadata không thể tin cậy. | Fail closed, điều tra và recovery; không bỏ khỏi backlog. |
| **unclassified** | Chưa kiểm tra hoặc kết quả đánh giá đã stale so với revision/policy. | Phải chạy assessment lại; không mặc định compliant. |

**Không được coi mọi parameter khác policy là yếu hơn.** Một Argon2id hash có memory cao hơn nhưng time khác, hoặc bcrypt cost cao hơn cấu hình hiện hành, không nên tự động hạ cấp chỉ vì hàm **check_needs_rehash()** trả true. Cần policy về **allowed profiles** và quyết định migration được duyệt.

**Unsupported/invalid vẫn là tồn đọng.** Việc loại hash lỗi khỏi tổng để được 100% compliant là sai về mặt bảo mật lẫn đo lường.

Một hệ thống có thể chia nhóm legacy thành bcrypt, scrypt, PBKDF2 và một số biến thể khác, nhưng tổng cuối cùng vẫn phải không trùng nhau:

~~~text
compliant + legacy_scheme + outdated_parameters
+ unsupported_or_invalid + unclassified
= total eligible password credentials
~~~

Nếu hai vế không bằng nhau thì pipeline đang bỏ sót, nhân đôi bản ghi hoặc trộn snapshot khác thời điểm.

## 5. Công thức tiến độ và ví dụ mẫu

Gọi:

- **N(t)**: tất cả password credentials thuộc scope ở thời điểm t.
- **C(t)**: compliant.
- **L(t)**: legacy_scheme.
- **P(t)**: outdated_parameters.
- **E(t)**: unsupported_or_invalid.
- **X(t)**: unclassified.

Khi mỗi credential đúng một trạng thái:

\[
N(t)=C(t)+L(t)+P(t)+E(t)+X(t).
\]

**Tỷ lệ đạt chính sách:**

\[
\operatorname{Coverage}(t)=\frac{C(t)}{N(t)}\times100\%.
\]

**Tồn đọng tuyệt đối:**

\[
\operatorname{BacklogCount}(t)=N(t)-C(t).
\]

**Tỷ lệ tồn đọng:**

\[
\operatorname{BacklogRate}(t)=\frac{L(t)+P(t)+E(t)+X(t)}{N(t)}\times100\%.
\]

Nếu **N(t) = 0**, trả **N/A**, không tự coi 100% hay thực hiện phép chia cho 0.

### Snapshot minh họa

| Trạng thái | Credential |
| --- | ---: |
| compliant | 7.200 |
| legacy_scheme | 2.100 |
| outdated_parameters | 500 |
| unsupported_or_invalid | 80 |
| unclassified | 120 |
| **Tổng trong scope** | **10.000** |

Coverage = **7.200 / 10.000 = 72%**; backlog = **2.800**. Trong backlog có **200 record** lỗi hoặc chưa phân loại, cần triage riêng chứ không xem giống các bcrypt hash hợp lệ.

### Hai góc nhìn cùng cần thiết

| Snapshot giả lập | Tổng credentials hiện hành | Compliant | Coverage |
| --- | ---: | ---: | ---: |
| Tuần 0 | 10.000 | 7.200 | 72,0% |
| Tuần 1 | 10.050 | 7.650 | Khoảng 76,1% |
| Tuần 2 | 10.120 | 8.120 | Khoảng 80,2% |

Có **920 compliant credentials nhiều hơn** nhưng tổng scope cũng tăng 120. Vì vậy nên theo dõi:

- **Coverage trên scope hiện hành**: thể hiện exposure của hệ thống lúc này.
- **Coverage của cohort baseline cố định**: những tài khoản/credential có ở đầu chương trình, để đo xử lý tồn đọng cũ.

Tài khoản bị xóa/chuyển sang SSO-only **không được tự gọi là đã rehash**; sự thay đổi scope phải được ghi nguyên nhân.

## 6. Lấy snapshot có thể đối soát từ database

**Credential database** đang được backend sử dụng là nguồn đáng tin cậy cho số lượng compliant hiện tại. Event logs có thể trùng/mất, còn frontend analytics không phản ánh trạng thái credential thật.

Không nên chạy regex SQL tùy tiện trên hàng triệu PHC strings trong luồng phục vụ login. Có thể dùng một **classification job được kiểm soát** hoặc phân loại khi credential được tạo/sửa, dùng **thư viện đọc parameter đã được phê duyệt** rồi lưu một assessment chỉ chứa metadata cần thiết.

Ví dụ cấu trúc assessment:

~~~text
user_id
credential_revision_inspected
target_policy_version_inspected
classifier_version
classification
inspected_at
metadata_format_valid
~~~

**Assessment phải gắn với credential revision và policy version.** Nếu hash bị đổi sau khi đánh giá hoặc target policy được cập nhật, kết quả cũ **stale** và không được tính compliant.

### SQL PostgreSQL: đếm trạng thái theo policy

Giả định **schema minh họa**, không phải schema có sẵn của sản phẩm:

- **users(id, status)**;
- **password_credentials(user_id, credential_revision, password_login_enabled)**;
- **password_credential_assessments(user_id, credential_revision_inspected, policy_version_inspected, classification)**.

Ví dụ mỗi user có một password credential đang dùng và assessment được bảo đảm tối đa một dòng/user:

~~~sql
WITH eligible AS (
    SELECT
        c.user_id,
        c.credential_revision,
        a.credential_revision_inspected,
        a.policy_version_inspected,
        a.classification
    FROM password_credentials AS c
    JOIN users AS u ON u.id = c.user_id
    LEFT JOIN password_credential_assessments AS a
           ON a.user_id = c.user_id
    WHERE u.status = 'active'
      AND c.password_login_enabled = TRUE
),
classified AS (
    SELECT
        CASE
            WHEN credential_revision_inspected
                     IS DISTINCT FROM credential_revision
              OR policy_version_inspected
                     IS DISTINCT FROM :target_policy_version
              OR classification IS NULL
                THEN 'unclassified'
            ELSE classification
        END AS state
    FROM eligible
)
SELECT state, COUNT(*) AS credential_count
FROM classified
GROUP BY state
ORDER BY state;
~~~

**Điều kiện cần trước khi dùng:**

1. Classifier phải do server kiểm soát và đọc đúng scheme, version, m/t/p, bcrypt cost, scrypt N/r/p hoặc PBKDF2 PRF/iterations, salt/digest length, Unicode profile và pepper version nếu có.
2. Nếu assessment có nhiều dòng/user, JOIN phải chọn **đúng revision/policy** và có constraint hoặc quy tắc chọn deterministic, tránh đếm đôi.
3. Scope chỉ gồm user **active** theo ví dụ; sản phẩm có pending activation, service accounts, tenant và multi-credential cần **bổ sung rule rõ**.
4. Query không tự xác minh **chất lượng mật khẩu** hoặc thuộc tính ngẫu nhiên của salt; chúng thuộc phần kiểm soát lúc tạo hash.
5. Không xuất encoded hash, salt hoặc pepper lên hệ thống dashboard chỉ để tính tỷ lệ.

Với dữ liệu lớn, phân loại theo batch/partition có checkpoint, giới hạn tải CPU/DB; định kỳ chạy đối soát để phát hiện event bỏ sót. Theo dõi **snapshot age**, không hiển thị số cũ như hiện tại.

## 7. Đo rehash-on-login bằng sự kiện đúng ranh giới commit

Migration thường dựa trên **rehash-on-login**:

1. Đọc credential và chọn **legacy verifier** đúng scheme/profile.
2. Verify mật khẩu do người dùng vừa gửi bằng **salt/cost cũ**; không tạo hash mới rồi so chuỗi.
3. Nếu đúng, policy và account state cho phép, hash **chính mật khẩu ứng viên vừa verify** bằng Argon2id/current policy với salt mới.
4. Ghi **scheme + encoded hash + profile + revision** bằng compare-and-swap (CAS) hoặc transaction nguyên tử.
5. Nếu affected rows = 1 và commit thành công, ghi sự kiện migration. Nếu 0 row hoặc rollback, **không** ghi thành công.
6. Tiếp tục kiểm tra MFA/session policy và trạng thái credential mới nhất trước khi cấp quyền.

~~~mermaid
sequenceDiagram
    participant User
    participant API
    participant DB
    participant KDF
    participant Event as Metrics/Outbox

    User->>API: Đăng nhập qua TLS
    API->>API: Rate limit và kiểm tra input
    API->>DB: Đọc scheme/hash/revision
    DB-->>API: Legacy credential
    API->>KDF: Verify theo hash cũ
    KDF-->>API: Mật khẩu đúng
    API->>Event: rehash_eligible
    API->>KDF: Hash mật khẩu vừa verify, salt mới
    KDF-->>API: PHC Argon2id mới
    API->>DB: CAS theo revision/old hash
    alt Commit thành công
        DB-->>API: 1 row committed
        API->>Event: rehash_committed
    else Conflict / rollback
        DB-->>API: 0 rows hoặc lỗi
        API->>Event: rehash_conflict/failed
        API->>API: Đọc lại account state
    end
    API-->>User: Kết quả theo MFA/session policy
~~~

**Không tăng counter migrated ngay khi hàm hash() chạy thành công.** Transaction có thể rollback, commit thất bại hoặc hash mới đã bị yêu cầu reset khác ghi đè.

### Bộ sự kiện cần phân biệt

| Event | Ý nghĩa | Có làm tăng stock compliant ngay? |
| --- | --- | --- |
| **rehash_eligible** | Verify hợp lệ và policy kết luận cần nâng. | Không. |
| **rehash_started** | Bắt đầu tạo hash mới, tiêu thụ CPU/RAM. | Không. |
| **rehash_committed** | CAS + commit đã được xác nhận thành công. | Có thể, phải đối soát snapshot. |
| **rehash_cas_conflict** | Một thay đổi credential khác đã đi trước. | Không; có thể là race hợp lệ. |
| **rehash_failed** | KDF/DB lỗi hoặc rollback. | Không. |
| **credential_new_policy_committed** | Signup/change/reset ghi credential mới đạt policy. | Có thể tăng compliant, **không phải rehash-on-login**. |
| **legacy_verify_attempt** | Vẫn còn lượt xác minh qua verifier cũ. | Không. |
| **legacy_verifier_retired** | Đường legacy đã được gỡ/khóa theo rollout và kiểm thử. | Không tự làm thay đổi hash. |

Một user login nhiều lần có thể tạo nhiều attempt, nhưng chỉ **một lần chuyển trạng thái credential ở revision cụ thể**. Vì vậy **event count khác distinct credential count**.

Nếu dùng **transactional outbox**, worker có thể giao event **at-least-once**; consumer phải deduplicate theo event ID. Event không chứa mật khẩu, encoded hash, raw reset token hoặc pepper. Với lỗi mạng lúc COMMIT, dùng credential revision/snapshot kiểm tra lại trước khi xác nhận trạng thái, không retry thay hash bừa bãi.

## 8. Dashboard: hiển thị coverage, backlog và sức khỏe xác thực

Một dashboard đúng phải đồng thời cho thấy **đã đạt bao nhiêu, còn bao nhiêu, migration có đang tiến triển và đăng nhập có bị hỏng hay không**.

### Mẫu bảng điều hành

~~~text
TARGET POLICY: argon2id-2026-q4
SCOPE: Active password credentials
SNAPSHOT: 2026-11-29 10:00 UTC
FRESHNESS: 8 phút

Credential-level coverage       80,2%
Compliant                       8.120
Backlog                         2.000
  legacy_scheme                 1.450
  outdated_parameters             360
  unsupported_or_invalid           40
  unclassified                    150
Total in scope                10.120

7-day committed rehash            420
7-day CAS conflict                 18
7-day KDF/DB failure                4
New credential write compliance  99,9%
Authentication SLO              Trong giới hạn theo dõi
~~~

**Toàn bộ số liệu là giả lập**, không phải số thực của hệ thống. Bảng phải cho phép xem **thời điểm snapshot, policy version, cách tính mẫu số và độ tươi dữ liệu**.

### Những KPI cần có

| KPI | Cách đọc |
| --- | --- |
| **Credential-level coverage** | Tỷ lệ password credentials in-scope đạt target policy. |
| **Account-level coverage** | Tỷ lệ tài khoản không còn password credential legacy nào vẫn được chấp nhận. |
| **Backlog absolute** | Số credential chưa đạt, phân theo legacy/outdated/invalid/unknown. |
| **Committed rehash events** | Số lần nâng cấp đã commit sau dedup, không phải distinct account. |
| **Distinct migrated credentials** | Số credential ID thực sự chuyển trạng thái trong khoảng thời gian. |
| **New write compliance** | Tỷ lệ hash mới từ registration/change/reset/admin đạt policy. |
| **Legacy verifier traffic** | Số attempt còn phải đi qua bcrypt/scrypt/PBKDF2 hoặc verifier legacy khác. |
| **Rehash failure/CAS conflict** | Lỗi thật phân biệt với race condition hợp lệ. |
| **Authentication success rate** | Người dùng có còn đăng nhập được sau rollout? |
| **KDF p95/p99 latency, peak RAM, concurrency** | Memory-hard KDF có vượt ngân sách tải không? |
| **Assessment freshness** | Snapshot có còn phản ánh DB/policy hiện hành? |
| **Legacy dormant exposure** | Bao nhiêu credential cũ còn hiệu lực dù user ít login? |

**Không chỉ nhìn biểu đồ phần trăm.** Một cohort có 99% compliant nhưng 1% còn lại là **tài khoản quản trị** có thể nguy hiểm hơn 90% compliant ở hệ thống khác.

## 9. Ví dụ metrics Prometheus và cảnh báo

Có thể xuất một metric **gauge** với trạng thái đã phân loại theo cùng snapshot:

~~~text
password_migration_credentials{state="compliant",policy="argon2id-2026-q4"} 8120
password_migration_credentials{state="legacy_scheme",policy="argon2id-2026-q4"} 1450
password_migration_credentials{state="outdated_parameters",policy="argon2id-2026-q4"} 360
password_migration_credentials{state="unsupported_or_invalid",policy="argon2id-2026-q4"} 40
password_migration_credentials{state="unclassified",policy="argon2id-2026-q4"} 150
~~~

Các **counter** riêng có thể mang nhãn ít biến động như:

~~~text
password_migration_rehash_committed_total{from_scheme="bcrypt"}
password_migration_rehash_cas_conflict_total{from_scheme="bcrypt"}
password_migration_rehash_failed_total{reason="kdf_error"}
password_migration_new_write_total{compliant="true"}
password_migration_snapshot_timestamp_seconds
~~~

Đây là **tên metric minh họa**, không phải dashboard đã được instrument thực tế. Không đưa **email, user_id, IP, credential ID, encoded hash, reset token** làm label: chúng làm tăng cardinality và rò dữ liệu. Truy vết một user nên nằm trong **audit store được bảo vệ**.

### PromQL tính phần trăm coverage

~~~promql
100 *
sum(password_migration_credentials{state="compliant",policy="argon2id-2026-q4"})
/
clamp_min(
  sum(password_migration_credentials{policy="argon2id-2026-q4"}),
  1
)
~~~

clamp_min giúp tránh phép chia cho 0, nhưng **tổng scope bằng 0 phải được hiển thị N/A**, không tự gán ý nghĩa 0% hoặc 100%. Các gauge state cần được xuất từ **cùng một snapshot nhất quán**; nếu không, tổng có thể tạm sai vì metrics cập nhật không đồng thời.

### Nhóm cảnh báo quan trọng

| Điều kiện | Phản ứng phù hợp |
| --- | --- |
| **New write compliance** giảm. | Kiểm tra nhánh signup/reset/admin hoặc instance cũ vẫn ghi legacy. |
| **Unsupported/invalid** tăng. | Điều tra format/parser/dependency và đường recovery. |
| **Unclassified** tăng hoặc snapshot quá cũ. | Chạy lại inventory, kiểm tra job và policy version. |
| **Rehash KDF/DB errors** tăng. | Xem exceptions, DB, native binding và lỗi commit. |
| **Login success giảm, p95/p99 tăng** ngay sau rollout. | Dừng canary/write-new, kiểm tra tương thích và năng lực. |
| **RAM/CPU/KDF concurrency** vượt ngân sách. | Giới hạn worker/queue và điều chỉnh năng lực, không hạ cấp SHA-256. |
| **Coverage không tiến triển** lâu ngày. | Phân tích dormant cohort và event/assessment pipeline. |
| **App cũ không verify hash mới**. | Dừng rollout/rollback không tương thích, khôi phục reader hỗ trợ. |

Ngưỡng phần trăm hay thời gian cảnh báo phải được hiệu chỉnh theo **SLO và dữ liệu nền** của sản phẩm; không coi một ngưỡng minh họa là tiêu chuẩn bắt buộc.

## 10. Theo dõi cohort và tài khoản chưa đăng nhập

**Rehash-on-login** thường tăng nhanh ở người dùng hoạt động thường xuyên rồi chững lại khi còn các tài khoản dormant. Server không thể chuyển trực tiếp hash bcrypt cũ thành hash Argon2id **của mật khẩu gốc** nếu không có mật khẩu ứng viên đã được xác minh.

| Cohort | Câu hỏi chính | Hướng giải quyết |
| --- | --- | --- |
| Login trong 7 ngày | Vì sao user active chưa compliant? | Kiểm tra rehash attempts, commit, CAS conflict, old clients. |
| Login trong 30–90 ngày | Migration có dừng ở phiên bản ứng dụng/tenant nào? | Phân tích deployment và format compatibility. |
| Không login hơn 180 ngày | Bao nhiêu credential cũ còn có thể login? | Kế hoạch reset-on-next-login và truyền thông. |
| Tài khoản privileged | Hash cũ còn trên admin/owner account không? | Ưu tiên đánh giá rủi ro, xác thực mạnh và recovery. |
| Service account | Có thể rotate theo lịch an toàn không? | Rotation có thử nghiệm, tránh gián đoạn tích hợp. |
| Unsupported/invalid | Có thể recover mà không hạ cấp verifier không? | Triage, fail closed, kênh recovery tin cậy. |
| Client/runtime legacy | Có nhóm reader chưa hỗ trợ Argon2id mới? | Read-new-before-write-new deployment. |

**Không được “hoàn thành” bằng cách xóa dormant accounts khỏi mẫu số nếu password của họ vẫn hợp lệ.** Khi policy yêu cầu dừng legacy verifier, cần **đường khôi phục an toàn** cho những người không thể rehash-on-login.

### Các pha xử lý tồn đọng

1. **Opportunistic migration:** rehash sau login hợp lệ hoặc khi user đổi/reset mật khẩu.
2. **Targeted remediation:** liên hệ hợp lý với cohort dormant, hỗ trợ reset qua token có hạn/dùng một lần sau xác minh.
3. **Controlled deprecation:** hạn chế dần verifier legacy theo policy đã duyệt, không chặn đột ngột toàn bộ account không có đường recovery.
4. **Retirement:** gỡ đường legacy chỉ sau khi không còn credential hợp lệ yêu cầu nó hoặc có ngoại lệ/recovery được chấp thuận.

**Không hash encoded bcrypt/PBKDF2 digest lần nữa** để làm số liệu migration tăng. Đó không tương đương với hash mật khẩu gốc, và có thể phá luồng xác minh.

## 11. Dự báo tốc độ: tránh hứa ngày đạt 100% quá sớm

Tỷ lệ tăng ở tuần đầu có thể giảm nhanh khi những người hay login đã được migrate. Vì thế cần phân biệt **tiến độ netto** với **số event commit**.

Với **cùng cohort và policy ổn định**:

\[
\operatorname{NetProgress}=C(t_2)-C(t_1),
\]

\[
\operatorname{DailyRate}=\frac{C(t_2)-C(t_1)}{t_2-t_1}.
\]

Nhưng nếu có đăng ký mới, account bị xóa hoặc scope/policy thay đổi, hiệu **C(t₂)−C(t₁)** không còn chỉ đo số legacy credentials đã rehash.

Một phép đối soát nên giải thích:

~~~text
Compliant(t2)
  = Compliant(t1)
  + legacy/outdated -> compliant (commit thành công)
  + credentials mới tạo compliant
  - compliant credentials rời khỏi scope
  +/- thay đổi scope, policy và classification
~~~

**Không ngoại suy tuyến tính từ 7 ngày đầu** để khẳng định một ngày kết thúc chính xác. Dự báo nên phân theo:

- **Active cohort:** số người có khả năng login trong 7/30/90 ngày, tỷ lệ rehash thành công và thực tế login.
- **Dormant cohort:** số người cần reset/recovery; không tự dịch chuyển bằng tính toán backend.
- **Service accounts:** thời điểm có thể rotate theo lịch triển khai của hệ thống tích hợp.
- **Unsupported/invalid:** thời gian triage, không nằm chung tốc độ rehash-on-login.
- **Policy change:** tạo baseline mới và giải thích sự khác biệt, không nối đồ thị thiếu nhãn.

Nếu không đủ dữ liệu, báo cáo **“chưa thể dự báo đáng tin cậy”** sẽ chính xác hơn một ngày dự kiến không có cơ sở.

## 12. Đo migration song hành với an toàn rollout và rollback

Một migration an toàn thường có các pha:

~~~mermaid
flowchart TD
    A["Inventory + chốt target policy/baseline"] --> B["Mọi instance đọc được hash cũ và mới"]
    B --> C["Canary: bật ghi hash mới trên phạm vi nhỏ"]
    C --> D["Đo coverage, verify failures, KDF latency/RAM"]
    D --> E{"Có lỗi vượt gate?"}
    E -- "Có" --> F["Dừng write-new; giữ reader đọc được hash đã commit"]
    E -- "Không" --> G["Rollout writer cho toàn hệ thống"]
    G --> H["Rehash-on-login + change/reset + cohort remediation"]
    H --> I["Kiểm tra còn legacy verifier được sử dụng không"]
    I --> J["Review exit criteria + dừng legacy an toàn"]
~~~

**Read-new-before-write-new:** nếu một instance cũ không verify được hash mới nhưng vẫn nhận login, tỷ lệ Argon2id adoption tăng có thể đồng thời làm người dùng **không đăng nhập được**. KPI migration **không được lấn át KPI xác thực**.

| Cổng kiểm soát | Bằng chứng cần có |
| --- | --- |
| **Baseline** | Mọi credential in-scope có nhóm phân loại, unknown được báo riêng. |
| **Reader compatibility** | Test fixture hash cũ/mới trên mọi phiên bản runtime còn phục vụ. |
| **Canary writer** | Hash mới đúng policy và mọi reader cần thiết verify được. |
| **Authentication SLO** | Login success, latency, timeout, RAM/KDF concurrency và MFA bình thường. |
| **Data integrity** | CAS/transaction, revision, event vs snapshot reconciliation. |
| **Legacy retirement** | Không còn đường password-login cần verifier cũ hoặc có recovery được duyệt. |
| **Rollback** | Bản rollback vẫn có thể đọc các hash mới **đã commit**. |

**Rollback mã nguồn không rollback hash đã lưu.** Không thể chuyển hash Argon2id mới trở về bcrypt bằng cách đổi nhãn scheme hoặc hash lại encoded string; nếu bản rollback không đọc được hash mới, phải giữ reader tương thích thay vì ép người dùng vào trạng thái không thể đăng nhập.

## 13. Đừng đánh đổi an toàn để làm dashboard đẹp

Các cách tăng phần trăm nhưng làm sai mục tiêu:

1. Đếm **calls to hash()** thay vì bản ghi đã commit.
2. Đổi **scheme label** trong database mà không tạo hash từ mật khẩu thật.
3. Hash lại **stored bcrypt/PBKDF2 digest** như thể đó là mật khẩu gốc.
4. Bỏ tài khoản dormant trong khi mật khẩu còn được server chấp nhận.
5. Hạ **cost policy** hoặc tự động chuyển một profile mạnh hơn thành profile yếu hơn.
6. Bỏ nhóm unsupported/unclassified khỏi mẫu số.
7. Chỉ thống kê cột primary hash mà bỏ **legacy login path** vẫn chấp nhận credential cũ.
8. Tiếp tục tạo hash legacy trong registration/reset/admin tool nhưng chỉ theo dõi login rehash.
9. Để log **mật khẩu, encoded hash, pepper hoặc reset token** để debug.
10. Tắt **MFA, rate limiting hoặc global KDF concurrency limit** cho nhanh migration.

**Policy compliance không đồng nghĩa tài khoản an toàn tuyệt đối.** Với Argon2id, salt, m/t/p và việc dùng đúng library vẫn phải đi cùng bảo vệ session, chống credential stuffing, mật khẩu không nằm trong danh sách đã lộ và MFA theo rủi ro.

Đặc biệt, một hệ thống có **99% compliant** nhưng 1% legacy là các tài khoản quản trị có thể có ưu tiên xử lý cao hơn hệ thống 95% compliant mà tồn đọng còn lại chỉ là tài khoản ít đặc quyền. Luôn theo dõi **mức độ rủi ro của backlog**, không chỉ tỷ lệ.

## 14. Audit, quyền riêng tư và chất lượng số liệu

Audit trail có thể ghi:

~~~text
event_id
event_type = rehash_eligible | rehash_committed | rehash_failed
             | credential_reset_committed | policy_changed
credential_revision_before / credential_revision_after
target_policy_version
old_scheme / new_scheme
source_flow = login | registration | change | reset | admin_rotation
result = committed | conflict | failed
reason_code
timestamp
~~~

Nếu cần user_id để điều tra, lưu trong **audit store có phân quyền và retention**, không đặt trong label metrics công khai. Chỉ lưu metadata thật sự cần thiết.

**Không log:** password bản rõ, prepared/normalized password bytes, encoded PHC/MCF hash, salt/digest đầy đủ, pepper, MFA secret, raw reset token hoặc request body chứa credentials.

### Các nguồn sai lệch thường gặp

- Event outbox bị giao **at-least-once**, dẫn tới đếm đôi nếu không dedup.
- Event bị mất do phát ra ngoài transaction hoặc application chết sau commit.
- Credential được thay trong DB nhưng **assessment vẫn gắn revision cũ**.
- Classifier được chạy với **policy version cũ**.
- Nhiều credential/user làm JOIN nhân đôi nếu thiếu unique key.
- Mẫu số thay đổi khi chuyển SSO-only, khóa/xóa account hoặc đổi tenant.
- Counter metric bị reset khi process restart; phải dùng phép tính phù hợp với loại metric, không trừ các giá trị thô tùy ý.
- Dashboard dùng snapshot stale mà không hiển thị độ trễ.

Phải định kỳ **đối soát event commit đã dedup với chênh lệch stock**, giải thích sự khác biệt do account mới/xóa, password change/reset, conflict và policy/scope change.

## 15. Ma trận kiểm thử pipeline đo tiến độ

| Tình huống | Kết quả đo mong đợi |
| --- | --- |
| Bcrypt hash verify thành công, rehash Argon2id và commit | Backlog giảm một, compliant tăng một, event committed phù hợp. |
| KDF tạo hash mới nhưng DB rollback | Không tăng stock migrated; ghi attempt/failed riêng. |
| CAS conflict khi reset đã thay password | Không ghi đè credential mới; conflict không tính success. |
| User login lại sau khi đã compliant | Không nhân đôi số distinct credentials migrated. |
| Signup mới dùng Argon2id target | Tổng scope và compliant tăng; không tính là legacy rehash. |
| Reset credential legacy thành Argon2id | Compliant tăng, source_flow=reset. |
| Metadata hỏng hoặc scheme không hỗ trợ | Vào unsupported_or_invalid, không bị loại khỏi mẫu số. |
| Assessment chưa có hoặc stale revision/policy | Vào unclassified, không mặc định compliant. |
| Một user có hai credentials, một legacy | Account-level chưa đạt; credential-level phân loại từng bản ghi. |
| Dormant user vẫn có password login | Vẫn thuộc scope, không mất khỏi backlog. |
| SSO-only, local password đã revoke | Rời active password scope có lý do; không gọi là rehash. |
| Outbox event bị giao hai lần | Consumer dedup; committed unique không bị nhân đôi. |
| Policy target được cập nhật | Snapshot cũ được gắn nhãn policy cũ, tạo baseline mới. |
| Không có credential in-scope | Hiển thị N/A; không chia 0 hoặc tự cho 100%. |
| Một bản app cũ không đọc hash mới | Canary/rollback gate chặn trước khi phá login. |
| KDF mới vượt ngân sách RAM/CPU | SLO/alert phát hiện; giới hạn concurrency và kiểm tra capacity. |
| Login success rate giảm sau rollout | Tạm dừng write-new, điều tra thay vì chỉ khen coverage tăng. |
| Admin reset path còn tạo hash legacy | New write compliance giảm, được báo riêng. |

### Pseudocode kiểm tra các bất biến của báo cáo

Ví dụ dưới chỉ kiểm thử **công thức tổng hợp**, không tự đọc DB, không hash mật khẩu, không thay cho integration tests.

~~~python
from collections import Counter

ALLOWED_STATES = {
    "compliant",
    "legacy_scheme",
    "outdated_parameters",
    "unsupported_or_invalid",
    "unclassified",
}


def summarize_states(states: list[str]) -> dict:
    # Mỗi credential hợp lệ trong scope phải có đúng một state.
    counts = Counter(states)
    if any(state not in ALLOWED_STATES for state in counts):
        raise ValueError("Unexpected migration classification")

    total = sum(counts.values())
    compliant = counts["compliant"]

    return {
        "total": total,
        "compliant": compliant,
        "backlog": total - compliant,
        "coverage": compliant / total if total else None,
        "by_state": {s: counts[s] for s in ALLOWED_STATES},
    }


sample = (
    ["compliant"] * 7200
    + ["legacy_scheme"] * 2100
    + ["outdated_parameters"] * 500
    + ["unsupported_or_invalid"] * 80
    + ["unclassified"] * 120
)
summary = summarize_states(sample)
assert summary["total"] == 10_000
assert summary["compliant"] == 7_200
assert summary["backlog"] == 2_800
assert summary["coverage"] == 0.72
assert summarize_states([])["coverage"] is None
~~~

Trong hệ thống thật, database nên aggregate dữ liệu thành các bucket, không cần tải mọi account ID về một list của dashboard. Phải kiểm tra classifier, scope, format và độ tươi assessment độc lập với phép cộng trong ví dụ.

## 16. Tình huống thực tế: migration dừng ở 92%

Một nhóm chuyển từ bcrypt/PBKDF2 sang Argon2id. Sau ba tuần coverage đạt **92%**, nhưng tuần tiếp theo gần như không tăng dù traffic đăng nhập vẫn cao.

**Cách điều tra:**

1. Xem **backlog tuyệt đối** và breakdown theo scheme, policy, tenant, loại tài khoản, ngày login cuối; không chỉ nhìn 92%.
2. Kiểm tra **new write compliance**: có endpoint nào vẫn tạo bcrypt/PBKDF2 hash không?
3. Với login vào credential legacy, kiểm tra chuỗi **verify → eligible → hash → CAS → commit**; event nào đang dừng?
4. Phân biệt **CAS conflict bình thường** với KDF/DB failures. Kiểm tra việc vô tình cấp session dựa vào credential đã bị reset.
5. Nếu hầu hết 8% còn lại **lâu không đăng nhập**, thừa nhận rehash-on-login đã đạt giới hạn tự nhiên; chuẩn bị kế hoạch reset/recovery.
6. Kiểm tra **service accounts và admin accounts**, không để nhóm rủi ro cao bị ẩn sau tỷ lệ tổng hợp.
7. Đối soát snapshot cùng event; kiểm tra classifier/policy version/assessment freshness.
8. Xác nhận tất cả reader vẫn verify được hash mới, KDF RAM/latency và authentication success không suy giảm.
9. Chuẩn bị thời điểm **ngừng legacy verifier** chỉ khi phần còn lại có đường xử lý đã được phê duyệt.

**Không nên:** loại dormant accounts khỏi scope, hash lại bcrypt digest để “đạt chỉ tiêu”, bỏ legacy verifier ngay khi còn người dùng cần nó, hoặc giảm security controls khi migration tăng tải.

### Exit criteria cần được phê duyệt

- Mọi đường tạo password hash mới đều dùng target policy, trừ ngoại lệ **có căn cứ và hết hạn**.
- Không còn password credential active unsupported/invalid chưa triage.
- Những legacy credentials còn lại được xử lý hoặc có **recovery plan** rõ, đặc biệt nhóm privileged.
- Không còn **legacy authentication fallback** được phép ngoài ngoại lệ đã phê duyệt.
- Reader/rollback đã được thử trên toàn bộ format còn được dùng.
- Login, reset, MFA, rate limit và KDF resource SLO không bị suy giảm trái mục tiêu.
- Stock metrics đối soát được với DB và event, policy/scope/version được ghi rõ.

Không tự định nghĩa “95% tức là hoàn tất” khi 5% còn lại chứa những tài khoản rủi ro cao.

## 17. Checklist triển khai đo migration

1. **Chốt target policy có version**, bao gồm scheme, parameters, salt/digest length, input profile và pepper version nếu có.
2. **Xác định scope chính xác**: mọi password credential vẫn có thể đăng nhập, kể cả dormant.
3. **Phân loại không bỏ sót**: compliant, legacy, outdated, unsupported/invalid, unclassified.
4. **Có credential-level và account-level coverage** khi tồn tại nhiều credential hợp lệ.
5. **Đo trạng thái từ DB**, flow từ event; chỉ ghi committed sau CAS/transaction thành công.
6. **Assessment gắn credential revision + policy version**, phát hiện stale và có batch reconciliation.
7. **Theo dõi tất cả writer** (signup/change/reset/admin) để không tiếp tục tạo hash legacy.
8. **Đo rehash-on-login**: eligible, started, committed, conflict, failed, dedup outbox.
9. **Báo cáo theo cohort**: active, dormant, privileged, service account, tenant/legacy clients.
10. **Đo auth SLO và KDF resources**: login success, errors, latency, CPU/RAM, concurrency và rate limit.
11. **Read-new-before-write-new** khi rolling deploy và kiểm tra rollback không khóa người dùng.
12. **Không downgrade** thuật toán/cost hoặc chấp nhận hash cũ trái policy để tăng số đo.
13. **Không đưa mật khẩu, hash, pepper, token vào telemetry**; metrics labels ít biến động, audit có ACL.
14. **Đối soát event và snapshot**; giải thích thay đổi scope/policy và event duplicate.
15. **Có đường recovery** cho dormant, legacy không hỗ trợ và tài khoản bị lỗi.
16. **Có exit criteria được duyệt**, với người chịu trách nhiệm và lịch review tồn đọng.

**Ghi nhớ:** Đo tiến độ migration không phải đếm bao nhiêu lần gọi Argon2id, mà là đo **bao nhiêu password credentials vẫn đang được dùng đã đạt đúng policy**, còn bao nhiêu tồn đọng và quá trình nâng cấp có giữ hệ thống đăng nhập an toàn không. Kết hợp **snapshot DB, event sau commit, cohort analysis và auth/KDF SLO**, không làm đẹp tỷ lệ bằng hạ cấp bảo mật, bỏ tài khoản dormant hoặc ghi bí mật vào log.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/), [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Đối chiếu chính sách, schema, phiên bản thư viện và hạ tầng thực tế trước khi triển khai.
