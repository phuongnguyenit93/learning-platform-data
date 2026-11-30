# Đo rehash progress: theo dõi quá trình chuyển credential sang chính sách password hashing hiện hành

> **Chương:** Giám sát vận hành
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường.
>
> **Mục tiêu:** Đo chính xác tiến độ nâng cấp password hash từ thuật toán hoặc cost profile cũ sang policy hiện hành. Biết lập inventory và mẫu số đo, phân biệt rehash attempt với commit thành công, theo dõi cohort active/dormant, conflict và lỗi; xây dựng metrics, dashboard, cảnh báo, ước lượng thời gian hoàn tất và runbook mà không làm lộ password, hash hoặc thông tin định danh.

## 1. Rehash progress là gì và vì sao phải đo?

**Rehash progress** là mức độ credential đã được chuyển từ policy password hashing cũ sang policy hiện hành. Việc này thường xảy ra khi người dùng đăng nhập thành công: ứng dụng xác minh password bằng record cũ, tạo hash mới theo policy hiện tại rồi cập nhật record.

Một hệ thống có thể đã hỗ trợ Argon2id nhưng vẫn còn nhiều record bcrypt hoặc PBKDF2 từ trước. Việc deploy code mới không tự chuyển các record đó. Nếu không đo inventory và tốc độ rehash thực tế, đội vận hành không biết:

- Còn bao nhiêu credential dùng scheme hoặc cost profile cũ?
- Bao nhiêu record đã đạt policy hiện hành?
- Tốc độ rehash commit mỗi giờ/ngày là bao nhiêu?
- Bao nhiêu login thành công vẫn đi qua verifier legacy?
- Bao nhiêu lần rehash bị lỗi, bị hoãn hoặc thua race với password reset/change?
- Cohort dormant có còn chiếm phần lớn backlog không?
- Có thể retire legacy verifier vào thời điểm nào?
- Rehash workload có làm tăng latency login hoặc gây áp lực CPU/RAM không?

**Rehash progress là một chỉ số vòng đời credential**, không phải số lần login thành công và cũng không phải số lần gọi hàm hash. Một lần rehash chỉ được tính là hoàn thành khi record mới đã được ghi và transaction đã commit thành công.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Password verify** | Kiểm tra password candidate với hash đang lưu. |
| **Rehash needed** | Record hiện tại không còn đạt policy mục tiêu. |
| **Rehash attempt** | Ứng dụng bắt đầu tạo hash mới sau khi password cũ được verify thành công. |
| **Rehash commit** | Record mới và metadata liên quan đã được lưu thành công. |
| **Rehash conflict** | Credential revision/hash đã đổi trước khi cập nhật, ví dụ do reset password đồng thời. |
| **Rehash deferred** | Việc nâng cấp được hoãn vì capacity, policy hoặc luồng xác thực. |
| **Legacy backlog** | Số credential còn cần nâng cấp hoặc xử lý theo migration plan. |

Không dùng rehash attempt thay cho rehash commit. Nếu KDF tạo hash mới xong nhưng database transaction thất bại, credential vẫn còn ở policy cũ.

## 2. Xác định trạng thái credential trước khi tính tiến độ

Muốn đo đúng, cần một quy tắc phân loại ổn định. Không nên chỉ kiểm tra tên thuật toán: một record Argon2id vẫn có thể dùng memory/time cost thấp hơn policy hiện tại.

Một mô hình phân loại có thể gồm:

| State | Định nghĩa | Hành động |
| --- | --- | --- |
| **current** | Scheme, version, parameters, salt/digest profile và input profile đạt policy hiện hành. | Không cần rehash. |
| **legacy_supported** | Record hợp lệ, verifier còn hỗ trợ, nhưng scheme hoặc cost không còn là mục tiêu. | Có thể rehash sau khi xác minh password thành công. |
| **unsupported** | Scheme/version không còn reader hoặc metadata không thể xử lý an toàn. | Điều tra, recovery hoặc reset có kiểm soát. |
| **metadata_missing** | Thiếu policy/input/pepper metadata bắt buộc để chọn đúng verifier. | Khôi phục metadata có bằng chứng hoặc recovery. |
| **corrupt** | Record bị hỏng, sai format hoặc không parse được. | Fail closed và xử lý theo incident/recovery policy. |
| **excluded** | Credential không thuộc phạm vi migration, ví dụ account/service credential có policy riêng. | Theo dõi riêng, có lý do loại trừ. |

**current là một trạng thái theo policy**, không chỉ theo scheme. Ví dụ, Argon2id với m/t/p cũ có thể vẫn là legacy_supported; bcrypt cost thấp hơn chuẩn nội bộ cũng có thể cần rehash dù verifier vẫn hoạt động.

### Nguồn phân loại

Ưu tiên dùng metadata được quản lý rõ ràng:

- Scheme và algorithm version trong encoded hash hoặc cột tương ứng.
- Policy version được ghi khi tạo credential.
- Input profile version nếu password bytes được chuẩn hóa theo phiên bản.
- Pepper key version nếu ứng dụng dùng pepper.
- Kết quả kiểm tra parameters bằng parser/library được hỗ trợ.
- Quy tắc hiện hành của service để quyết định needs-rehash.

Không tự parse chuỗi bằng regex đơn giản rồi kết luận một record đạt policy. Dùng parser và API của thư viện password hashing; policy guard phải kiểm tra scheme, version và cost trước khi chạy KDF.

## 3. Chọn đơn vị đo và phạm vi inventory

Trước khi tạo dashboard, phải trả lời câu hỏi: **đang đếm credential records hay người dùng?**

Nếu mỗi user có một password credential, hai con số có thể gần bằng nhau. Nhưng hệ thống có thể có nhiều credential record cho một user, account hợp nhất, tenant membership hoặc service identity. Vì vậy cần xác định đơn vị.

Khuyến nghị cho password rehash:

- Đơn vị chính là **một password credential record đang hoạt động**.
- Chỉ tính record thuộc phạm vi password login đang được migration.
- Không tính WebAuthn/passkey, API key hoặc OAuth token như password credential.
- Account disabled, deleted, suspended hoặc service account phải có quy tắc include/exclude rõ ràng.
- Nếu một user có nhiều password credential hợp lệ, mỗi record được đếm riêng; dashboard có thể hiển thị thêm số user duy nhất ở một báo cáo khác.

### Phạm vi phải được ghi lại

Một inventory snapshot nên lưu:

- Thời điểm chụp.
- Environment/region hoặc shard được bao phủ.
- Loại credential và trạng thái account được tính.
- Policy version mục tiêu.
- Các state current, legacy_supported, unsupported, metadata_missing, corrupt và excluded.
- Quy tắc loại trừ và lý do.
- Tổng record và tổng user nếu cả hai được báo cáo.

Không so sánh hai snapshot có phạm vi khác nhau như thể tiến độ tăng/giảm là do rehash. Ví dụ, nếu snapshot mới bắt đầu loại account disabled, tỷ lệ current có thể tăng dù không có thêm một record nào được rehash.

## 4. Mẫu số: tránh phần trăm tiến độ gây hiểu lầm

Một dashboard chỉ có dòng “Rehash 85%” mà không nói mẫu số rất dễ gây hiểu nhầm.

Nên báo cáo **hai góc nhìn riêng**:

### Live policy coverage

Đo tỷ lệ credential đang hoạt động đạt policy hiện hành tại thời điểm snapshot:

\[
\text{Live coverage} =
\frac{\text{current}}
{\text{current}+\text{legacy supported}+\text{unsupported}+\text{metadata missing}+\text{corrupt}}
\times 100\%
\]

Công thức này tính cả record cần can thiệp thủ công vào mẫu số, để vấn đề không biến mất khỏi dashboard. Credential excluded được báo riêng và phải có lý do.

### Baseline cohort rehash progress

Chụp một tập credential legacy ban đầu làm baseline. Theo dõi số credential trong tập đó đã được rehash thành công:

\[
\text{Baseline rehash progress} =
\frac{\text{baseline credentials successfully rehashed}}
{\text{initial eligible legacy baseline}}
\times 100\%
\]

Giữ mẫu số baseline cố định trong suốt đợt migration. Credential bị xóa, revoke hoặc loại khỏi scope sau đó phải được báo thành lifecycle removal riêng; không âm thầm trừ khỏi baseline để phần trăm tăng giả tạo.

### Các con số phải hiển thị cạnh nhau

- Live current coverage (%).
- Current credential count.
- Legacy supported backlog.
- Unsupported/corrupt/metadata-missing count.
- Baseline cohort rehash commits (% và số lượng).
- Lifecycle removals khỏi baseline.
- Credential mới tạo theo policy hiện hành.
- Credential mới tạo nhưng còn legacy do rollback hoặc service cũ (nếu có).

**Không gộp credential mới tạo với credential legacy đã rehash** nếu mục tiêu là đo hiệu quả migration của cohort cũ. Cả hai đều có thể làm current count tăng, nhưng chỉ một nhóm phản ánh rehash progress.

## 5. Snapshot inventory: đếm đúng state

Inventory nên được tính từ nguồn dữ liệu credential authoritative, không suy ra từ số login hoặc số event telemetry.

Ví dụ schema minh họa:

~~~sql
SELECT
    scheme,
    policy_version,
    credential_state,
    COUNT(*) AS credential_count
FROM password_credentials
WHERE credential_type = 'password'
  AND deleted_at IS NULL
  AND migration_scope = 'password-v2'
GROUP BY
    scheme,
    policy_version,
    credential_state
ORDER BY
    scheme,
    policy_version,
    credential_state;
~~~

Tên bảng/cột chỉ là ví dụ. Ở hệ thống thật, state current/legacy có thể được suy ra từ policy metadata hoặc một inventory job dùng cùng thư viện/parser với ứng dụng.

### Yêu cầu với inventory job

- Chạy read-only trên nguồn dữ liệu được chỉ định.
- Có snapshot timestamp và phạm vi nhất quán.
- Dùng pagination/batching để tránh full-table memory load.
- Không xuất password, encoded hash, salt, digest, pepper hoặc raw identifier.
- Không chạy KDF cho mọi record chỉ để đếm; inventory thường chỉ cần metadata/parameter inspection đã được guard.
- Ghi riêng record malformed, unsupported và metadata thiếu.
- Kiểm soát replica lag nếu inventory chạy trên read replica.
- Nếu scan không bao phủ hết shard/partition, phải đánh dấu snapshot incomplete.
- Không coi query timeout hoặc thiếu shard là inventory bằng 0.

Nếu thư viện cần parse encoded hash để xác định policy, parser phải có input length và resource bounds; không gọi verify/KDF trong inventory job.

## 6. Rehash-on-login: nguồn tiến độ tự nhiên

Trong đa số hệ thống, server không biết password plaintext của người dùng khi họ không đăng nhập. Vì password hashing là một chiều, ứng dụng **không thể chuyển hash cũ sang hash mới chỉ bằng cách băm lại encoded hash**.

Luồng rehash-on-login thường là:

1. Nhận password candidate từ login request.
2. Đọc credential record và metadata.
3. Verify candidate bằng verifier cũ được hỗ trợ.
4. Nếu mismatch, kết thúc login; không rehash.
5. Nếu match và record cần nâng cấp, tạo hash mới bằng policy hiện hành với salt mới.
6. Cập nhật record bằng transaction/CAS dựa trên credential revision hoặc hash cũ.
7. Chỉ sau commit mới tăng bộ đếm rehash thành công.
8. Tiếp tục account state, MFA, session và các kiểm tra đăng nhập còn lại theo policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant V as Legacy verifier
    participant K as Current KDF
    participant D as Credential DB
    U->>A: Login với password candidate
    A->>D: Đọc hash và revision
    D-->>A: Legacy hash, revision 12
    A->>V: Verify candidate
    V-->>A: Match
    A->>K: Hash candidate theo policy mới
    K-->>A: Encoded hash mới
    A->>D: CAS update nếu revision vẫn là 12
    D-->>A: Commit thành công
    A-->>U: Tiếp tục MFA/session policy
~~~

Nếu password sai, không được tạo hash mới từ candidate. Nếu update conflict, không được ghi đè credential mới hơn.

## 7. Attempt, commit, conflict và failure: đo từng trạng thái

Để hiểu vì sao backlog giảm hoặc không giảm, cần tách các bước.

| Event | Thời điểm ghi nhận | Có làm backlog giảm? |
| --- | --- | --- |
| **legacy_login_verified** | Password candidate khớp record legacy. | Không. |
| **rehash_attempt_started** | Sau verify thành công, trước khi tạo hash mới. | Không. |
| **rehash_hash_generated** | KDF mới đã tạo encoded hash trong memory. | Không. |
| **rehash_commit_succeeded** | Database transaction/CAS đã commit. | Có. |
| **rehash_cas_conflict** | Revision/hash đã thay đổi trước khi update. | Không; đọc lại trạng thái mới. |
| **rehash_kdf_failed** | KDF tạo hash mới lỗi hoặc resource budget từ chối. | Không. |
| **rehash_storage_failed** | DB write/transaction thất bại. | Không. |
| **rehash_deferred** | Có chủ đích hoãn vì capacity/policy. | Không. |
| **rehash_not_needed** | Record đã đạt policy hiện hành. | Không cần giảm backlog. |

### Điểm quan trọng

- Không tăng commit counter trước khi transaction commit.
- Không coi hash generated là migrated.
- Không tăng attempt counter cho mỗi HTTP retry nếu cùng một logical operation đã được deduplicated; chọn semantics và ghi rõ.
- CAS conflict không nhất thiết là lỗi bảo mật. Password reset/change có thể đã cập nhật credential trước đó.
- Nếu record sau conflict đã là current, backlog thực tế đã giảm do một flow khác; inventory snapshot sẽ phản ánh điều đó. Không tính commit cho worker thua race.
- Tách lỗi KDF, DB, KMS/pepper và serialization để tìm đúng bottleneck.
- Không gộp rehash failure vào password mismatch; hai sự kiện có ý nghĩa vận hành khác nhau.

## 8. CAS và tính đúng đắn khi password reset/change xảy ra đồng thời

Một login có thể đọc legacy hash, verify thành công và bắt đầu rehash. Trong lúc đó, người dùng hoặc recovery flow có thể đổi password. Nếu login ghi hash mới mà không kiểm tra revision, nó có thể ghi đè password mới.

Ví dụ:

~~~text
Initial credential:
    revision = 12
    hash = legacy_hash

Login request:
    đọc revision 12
    verify password cũ thành công
    tạo current_hash

Password reset:
    ghi reset_hash
    revision = 13
    commit

Login request:
    CAS expected_revision = 12
    update không thành công
~~~

Kết quả đúng là **không ghi đè revision 13**. Hệ thống đọc lại state theo policy và không cấp session chỉ dựa trên snapshot cũ nếu credential đã thay đổi theo cách làm mất hiệu lực xác thực đó.

### Metrics cho race condition

- CAS attempts.
- CAS commits.
- CAS conflicts.
- Conflict reason theo enum hữu hạn: password_changed, revision_changed, concurrent_rehash hoặc stale_record.
- Retry/read-after-conflict count.
- Credential state sau conflict nếu có thể xác định an toàn.

Không đưa user ID, email hoặc encoded hash vào metric label. Conflict rate tăng có thể chỉ ra traffic password reset/change cao, duplicate login hoặc transaction contention; cần phân tích theo cohort và endpoint.

## 9. Metrics cốt lõi để đo rehash progress

Nên có inventory gauges và event counters riêng.

| Metric gợi ý | Loại | Ý nghĩa |
| --- | --- | --- |
| password_credential_inventory{state,scheme,policy_version} | Gauge | Số credential theo state trong snapshot gần nhất. |
| password_rehash_baseline_credentials{state} | Gauge | Số record thuộc baseline cohort theo trạng thái migration. |
| password_rehash_attempts_total{from_scheme,to_scheme,source} | Counter | Số lần bắt đầu rehash. |
| password_rehash_commits_total{from_scheme,to_scheme,source} | Counter | Số lần commit rehash thành công. |
| password_rehash_failures_total{reason,from_scheme} | Counter | Lỗi rehash theo nhóm nguyên nhân. |
| password_rehash_conflicts_total{reason} | Counter | CAS/revision conflicts. |
| password_rehash_deferred_total{reason} | Counter | Rehash được hoãn. |
| password_legacy_login_total{scheme,policy_version} | Counter | Login thành công qua verifier legacy. |
| password_rehash_duration_seconds{from_scheme,to_scheme} | Histogram | Thời gian rehash path hoặc phần hash/write đã được định nghĩa. |
| password_rehash_inflight | Gauge | Số rehash đang chạy. |
| password_rehash_queue_depth | Gauge | Số rehash đang chờ nếu có worker queue. |

Tên metric chỉ là đề xuất. Chọn một naming convention thống nhất và định nghĩa rõ đơn vị, điểm increment, reset behavior và scrape scope.

### Label cardinality

Chỉ dùng label có tập giá trị hữu hạn và được kiểm soát:

- scheme: argon2id, bcrypt, scrypt, pbkdf2.
- state: current, legacy_supported, unsupported, corrupt, metadata_missing.
- source: login, password_change, password_reset, admin_recovery, migration_worker.
- reason: kdf_error, storage_error, cas_conflict, capacity_deferred, key_unavailable.
- policy_version: phiên bản ngắn, hữu hạn, không phải chuỗi tự do từ record.

**Không dùng** email, username, user ID, tenant ID tùy ý, IP, password, PHC string, salt, digest, pepper hoặc request ID làm metric label. Nếu cần phân tích tenant, dùng cohort/tier đã được kiểm soát hoặc dashboard có quyền truy cập riêng với aggregation phù hợp.

## 10. PromQL: backlog, coverage và commit throughput

Các query dưới đây là ví dụ, cần khớp metric thực tế.

### Số credential còn legacy

~~~promql
sum(password_credential_inventory{state="legacy_supported"})
~~~

### Current policy coverage

~~~promql
100 *
sum(password_credential_inventory{state="current"})
/
clamp_min(
  sum(password_credential_inventory{
    state=~"current|legacy_supported|unsupported|metadata_missing|corrupt"
  }),
  1
)
~~~

Query này chỉ có ý nghĩa nếu inventory snapshot bao phủ đầy đủ scope và mọi state dùng cùng đơn vị credential. Excluded records không nằm trong denominator nhưng phải được báo cáo riêng.

### Rehash commit mỗi giờ

~~~promql
sum by (from_scheme, to_scheme) (
  increase(password_rehash_commits_total[1h])
)
~~~

### Tỷ lệ commit trên attempt

~~~promql
sum(increase(password_rehash_commits_total[24h]))
/
clamp_min(
  sum(increase(password_rehash_attempts_total[24h])),
  1
)
~~~

Đây là **attempt-to-commit ratio**, không phải phần trăm backlog đã hoàn tất. Attempt và commit có thể lệch cửa sổ thời gian nếu operation kéo dài; cần đối chiếu duration và in-flight trước khi kết luận lỗi.

### Rehash failure rate

~~~promql
sum(increase(password_rehash_failures_total[24h]))
/
clamp_min(
  sum(increase(password_rehash_attempts_total[24h])),
  1
)
~~~

Nếu một operation có nhiều failure event, hãy deduplicate hoặc định nghĩa metric sao cho mỗi attempt chỉ có một terminal outcome. Nếu không, tỷ lệ có thể vượt 100%.

### Legacy login rate

~~~promql
sum by (scheme) (
  rate(password_legacy_login_total[1h])
)
~~~

Legacy login rate cho biết còn hoạt động đăng nhập qua verifier cũ. Nó không phải số credential legacy còn lại: một account có thể đăng nhập nhiều lần, còn một account dormant không tạo event nào.

## 11. Dashboard nên có những panel nào?

Một dashboard vận hành nên cho biết cả **quy mô backlog, tốc độ giảm và tác động tới login**.

| Panel | Nội dung | Câu hỏi trả lời |
| --- | --- | --- |
| Live inventory by state | Current/legacy/unsupported/corrupt. | Còn bao nhiêu record mỗi loại? |
| Current policy coverage | Phần trăm current trên in-scope inventory. | Bao nhiêu credential đạt policy? |
| Baseline cohort progress | Migrated commits / initial eligible baseline. | Đợt migration ban đầu đã tiến tới đâu? |
| Legacy backlog trend | Legacy count theo snapshot/time. | Backlog đang giảm, đứng yên hay tăng? |
| Rehash commits rate | Commit mỗi giờ/ngày theo scheme. | Tốc độ hoàn tất thực tế là bao nhiêu? |
| Attempts vs commits | Hai counter trên cùng cửa sổ. | Có nhiều attempt nhưng ít commit không? |
| Failure/conflict reasons | KDF/storage/CAS/pepper/capacity. | Vì sao rehash không hoàn tất? |
| Legacy login rate | Login qua scheme/policy cũ. | Người dùng legacy còn hoạt động thế nào? |
| Dormant cohort | Legacy theo last-login age bucket. | Bao nhiêu backlog khó tự chuyển qua login? |
| Rehash latency and in-flight | Histogram/gauge. | Rehash ảnh hưởng latency và capacity ra sao? |
| Auth SLO overlay | Login p95/p99, success, 429/503. | Migration có làm suy giảm đăng nhập không? |

### Bộ lọc hữu ích

- Environment và region.
- Scheme/from_scheme/to_scheme.
- Policy version.
- Source flow: login, reset, change, recovery.
- Cohort last-login age bucket.
- Current vs baseline inventory.
- Migration release/canary window.

Bộ lọc phải có cardinality thấp. Không đưa identifier cá nhân vào dashboard tổng quát.

## 12. Ước lượng thời gian hoàn tất (ETA)

Một phép ước lượng đơn giản:

\[
\text{ETA days} =
\frac{\text{remaining eligible legacy credentials}}
{\text{sustainable successful rehash commits per day}}
\]

Ví dụ còn 120.000 credential legacy đủ điều kiện và hệ thống commit trung bình 4.000 rehash/ngày:

\[
120{,}000 / 4{,}000 = 30 \text{ ngày}
\]

Đây chỉ là **ước lượng tuyến tính**, không phải cam kết. Rehash-on-login phụ thuộc người dùng quay lại, nên throughput có thể giảm khi nhóm active đã được migrate và chỉ còn dormant accounts.

### Cách làm ETA đáng tin hơn

- Dùng moving average qua nhiều ngày, không lấy một giờ peak.
- Tách rehash do login, password reset/change và recovery.
- Loại retry/conflict khỏi commit throughput.
- Theo dõi backlog theo last-login age bucket.
- Tính riêng tốc độ của cohort active và dormant.
- Hiển thị range hoặc confidence band nếu traffic biến động.
- Không ngoại suy nếu commit rate đang giảm mạnh hoặc policy rollout mới bắt đầu.
- Đặt điều kiện “ETA unknown” khi chưa đủ dữ liệu hoặc không có commit trong cửa sổ quan sát.

Nếu rehash chỉ xảy ra khi người dùng đăng nhập, backlog dormant có thể không bao giờ về 0. Cần một kế hoạch riêng như yêu cầu reset ở lần truy cập kế tiếp, thông báo, session step-up hoặc deprecate credential theo policy; không thể tạo hash mới từ hash cũ mà không có password plaintext.

## 13. Cohort analysis: active, dormant và legacy profile

Một tổng số backlog không nói được phần còn lại dễ hay khó migrate.

Có thể phân nhóm theo thời gian đăng nhập cuối cùng:

| Cohort | Ví dụ phân loại | Ý nghĩa vận hành |
| --- | --- | --- |
| **Recently active** | Login trong 30 ngày gần nhất. | Cơ hội rehash-on-login cao. |
| **Occasionally active** | Login 31–90 ngày. | Tiến độ phụ thuộc chu kỳ sử dụng. |
| **Dormant** | Login 91–365 ngày. | Cần kế hoạch nhắc/reset hoặc chấp nhận kéo dài. |
| **Long dormant** | Không login trên 365 ngày hoặc chưa từng login. | Khó tự migrate; cần lifecycle/recovery policy. |

Các ngưỡng chỉ là ví dụ. Chọn theo hành vi người dùng, quy định lưu trữ và product lifecycle.

### Phân tích cohort theo scheme

Một dashboard có thể cho thấy:

- bcrypt legacy còn lại chủ yếu ở nhóm long dormant.
- PBKDF2 legacy đang giảm nhanh do cohort active.
- Argon2id legacy vẫn tồn tại vì cost cũ thấp hơn policy hiện hành.
- Unsupported record tập trung ở một đợt import cũ.

Từ đó quyết định migration path và deadline retire từng verifier. Không nên ép toàn bộ người dùng dormant đổi password chỉ để đạt một biểu đồ 100% nếu risk assessment không yêu cầu.

## 14. Rehash có ảnh hưởng capacity và latency login

Rehash-on-login thường thêm một lần hash mới sau khi verify cũ thành công. Một login legacy thành công có thể tiêu thụ:

1. Một lần verify theo scheme/cost cũ.
2. Một lần hash theo policy mới.
3. Một lần database write/CAS.
4. Có thể thêm key lookup nếu dùng pepper.
5. Logging/metrics và session operations.

Vì vậy, khi tỷ lệ rehash tăng, KDF operations/s có thể tăng dù login RPS không đổi.

### Các chỉ số cần theo dõi đồng thời

- Rehash in-flight và duration.
- KDF verify duration theo from_scheme.
- KDF hash-new duration theo to_scheme.
- CPU/RSS/queue và KDF semaphore utilization.
- Login p95/p99 và session-issued rate.
- CAS conflict và DB write latency.
- KMS/pepper provider latency nếu có.

### Kiểm soát tải

- Đặt KDF concurrency budget chung hoặc phân bổ rõ cho interactive verify/hash.
- Tách background work khỏi login path.
- Có thể defer rehash khi capacity vượt ngưỡng, nếu policy cho phép và credential vừa verify vẫn hợp lệ.
- Không tạo queue rehash vô hạn.
- Không giảm cost của hash mới để bắt kịp tiến độ.
- Không chạy batch “rehash hash cũ” vì không có password gốc.

Mục tiêu là tăng current coverage mà không làm login SLO xấu đi hoặc tạo KDF DoS.

## 15. Instrumentation: đặt counter ở đúng thời điểm

Ví dụ pseudocode minh họa:

~~~python
def login_and_maybe_rehash(identifier, candidate_password):
    credential = repository.get_password_credential(identifier)

    if credential is None:
        return verify_dummy_and_return_generic(candidate_password)

    verified = verifier.verify(
        candidate_password,
        credential.encoded_hash,
        input_profile=credential.input_profile,
        pepper_version=credential.pepper_version,
    )

    if not verified:
        return generic_invalid_credentials()

    if not policy.needs_rehash(credential):
        return continue_account_mfa_and_session_checks(credential)

    metrics.rehash_attempt_started(
        from_scheme=credential.scheme,
        to_scheme=policy.current_scheme,
        source="login",
    )

    try:
        new_record = hasher.hash_new(
            candidate_password,
            policy=policy.current,
            input_profile=policy.current_input_profile,
        )

        committed = repository.compare_and_swap_credential(
            credential_id=credential.id,
            expected_revision=credential.revision,
            expected_encoded_hash=credential.encoded_hash,
            new_record=new_record,
        )

        if committed:
            # Chỉ increment sau transaction commit.
            metrics.rehash_commit_succeeded(
                from_scheme=credential.scheme,
                to_scheme=new_record.scheme,
                source="login",
            )
        else:
            metrics.rehash_conflict(reason="credential_changed")

    except KdfCapacityExceeded:
        metrics.rehash_deferred(reason="capacity")
    except PepperProviderUnavailable:
        metrics.rehash_failed(reason="pepper_unavailable")
    except StorageUnavailable:
        metrics.rehash_failed(reason="storage_error")

    return continue_account_mfa_and_session_checks(credential)
~~~

Đây là **pseudocode**, không phải API có sẵn. Trong hệ thống thật cần xác định policy khi rehash lỗi: có thể tiếp tục login nếu password cũ đã verify và credential chưa bị revoke, hoặc yêu cầu retry/step-up theo security policy. Không được cấp session từ credential snapshot đã stale nếu password reset/change xảy ra đồng thời.

### Instrumentation rules

- Attempt counter tăng sau khi password cũ đã verify và thực sự bắt đầu rehash.
- Commit counter tăng sau database commit.
- Failure counter chỉ tăng cho terminal failure đã phân loại.
- Deferred counter không được tính là failure nếu policy chủ động hoãn.
- CAS conflict là outcome riêng.
- Một logical attempt chỉ có một terminal outcome.
- Không đưa candidate password, encoded hash hoặc credential ID vào event/metric.
- Nếu transaction commit nhưng metric export lỗi, inventory snapshot vẫn là nguồn xác nhận cuối cùng; metrics event không được quyết định trạng thái credential.

## 16. Kiểm tra tính nhất quán giữa event metrics và inventory

Counters cho biết sự kiện xảy ra; inventory cho biết trạng thái hiện tại. Hai nguồn cần đối chiếu.

Ví dụ trong một ngày:

- Rehash attempts: 10.000.
- Hash generated: 9.900.
- Commit success: 9.700.
- CAS conflict: 150.
- KDF/storage failure: 50.

Không thể kết luận backlog giảm 9.700 nếu trong ngày có thêm credential mới, password reset/change, account deletion, rollback hoặc writer cũ tạo record legacy. Inventory snapshot sẽ cho biết số lượng state thực tế.

### Reconciliation

Theo chu kỳ:

1. Chụp inventory theo cùng scope.
2. So với snapshot trước.
3. Đối chiếu commits, credential creation, password reset/change, lifecycle removal và policy changes.
4. Tìm chênh lệch không giải thích được.
5. Xác minh một mẫu record bằng parser/policy check đã được guard, không log hash.
6. Ghi reconciliation status và snapshot timestamp.

Không yêu cầu counter bằng chính xác chênh lệch inventory nếu các event khác cũng thay đổi state. Cần một reconciliation equation có đầy đủ inflow/outflow:

\[
\text{Legacy}_{t+1} =
\text{Legacy}_{t}
+ \text{New legacy writes}
- \text{Rehash commits}
- \text{Lifecycle removals}
+ \text{Reclassified into legacy}
\]

Nếu policy rollout đổi, một số record trước đây được xem là current có thể thành legacy theo policy mới; cần ghi nhận reclassification riêng.

## 17. Cảnh báo vận hành

Cảnh báo nên dựa vào xu hướng và điều kiện có ý nghĩa, không chỉ một counter tăng.

| Alert | Điều kiện ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Legacy backlog stalled** | Backlog còn lớn nhưng commits gần 0 trong cửa sổ đủ dài. | Rehash path không chạy hoặc cohort không active. |
| **Rehash failure elevated** | Failure/attempt ratio vượt ngưỡng vận hành. | KDF, DB, pepper hoặc storage lỗi. |
| **CAS conflict spike** | Conflict rate tăng bất thường. | Concurrent reset/change/rehash hoặc transaction contention. |
| **Unsupported credentials present** | Unsupported/corrupt/metadata-missing count > 0. | Có record cần xử lý thủ công/recovery. |
| **Legacy login remains high** | Legacy login rate không giảm theo rollout. | Reader/writer policy hoặc migration coverage có vấn đề. |
| **Rehash latency high** | p95 hash-new/CAS duration vượt SLO. | Rehash làm chậm login hoặc DB. |
| **KDF capacity pressure** | In-flight/queue/RSS gần giới hạn. | Rehash có thể cạnh tranh với login verify. |
| **Inventory stale/incomplete** | Snapshot quá hạn hoặc thiếu shard. | Progress dashboard không còn đáng tin. |
| **New legacy writes** | Current rollout nhưng vẫn phát sinh record legacy. | Old writer, rollback hoặc service khác chưa cập nhật. |

Ngưỡng cụ thể phải dựa trên baseline, SLO, backlog và traffic. Tránh alert “commit rate = 0” khi không có login traffic; hãy kết hợp legacy backlog, login attempts và snapshot age.

## 18. Rollout và retire legacy verifier

Một kế hoạch migration thường có các giai đoạn:

1. **Inventory:** xác định scheme/cost/profile hiện tại và số lượng record theo cohort.
2. **Reader compatibility:** deploy verifier hỗ trợ current và legacy formats trên toàn fleet.
3. **Current writer:** đảm bảo signup, password change/reset và recovery tạo record theo policy mới.
4. **Canary rehash:** bật rehash-on-login cho một cohort nhỏ; theo dõi commit, conflict, errors và login SLO.
5. **Progressive rollout:** mở rộng theo region/tenant/cohort, có rollback plan.
6. **Dormant-account plan:** xác định cách xử lý record không được rehash vì người dùng không đăng nhập.
7. **Legacy backlog review:** xác nhận unsupported/corrupt và exception đã có owner/recovery.
8. **Retirement criteria:** chỉ retire verifier cũ khi inventory, backup/restore, rollback và retention policy đều được xem xét.

### Điều kiện trước khi retire

- Không còn active credential cần verifier cũ trong scope, hoặc đã có exception/recovery được duyệt.
- Không còn writer cũ tạo legacy records.
- Standby/rollback versions không yêu cầu format cũ ngoài kế hoạch.
- Backup/restore retention đã được đánh giá: restore snapshot cũ có thể đưa legacy records quay lại.
- Các batch/tenant/region đã được reconciliation.
- Security owner chấp thuận thời điểm retire.
- Có alert nếu legacy login hoặc legacy write xuất hiện trở lại.

Không xóa code verifier cũ chỉ vì dashboard hiện 100% current ở một snapshot. Cần xem snapshot coverage, backup lifecycle, replica lag, rollback window và nguồn ghi credential.

## 19. Dormant accounts: vì sao backlog có thể không về 0?

Rehash-on-login chỉ có password candidate khi người dùng đăng nhập. Với account dormant, server chỉ có encoded hash một chiều; không thể tính hash mới theo policy từ record cũ.

Các lựa chọn tùy risk và product policy:

- Giữ legacy verifier trong thời gian chuyển tiếp đã phê duyệt.
- Yêu cầu password reset khi người dùng quay lại.
- Buộc step-up/recovery nếu credential quá cũ hoặc thuộc scheme bị deprecate.
- Disable/revoke account theo account lifecycle policy nếu đủ điều kiện.
- Gửi thông báo hoặc nhắc cập nhật credential theo quy trình sản phẩm.
- Xử lý service accounts bằng rotation workflow riêng, có owner và downtime plan.

**Không coi dormant account là đã migrate** chỉ vì nó không tạo login event. Cũng không hash lại encoded hash cũ: kết quả đó không tương đương với hash password gốc và làm hỏng khả năng verify.

Dashboard cần hiển thị dormant backlog riêng và ghi rõ policy xử lý. Nếu migration goal là retire một legacy algorithm vào deadline, cần một kế hoạch bắt buộc hơn rehash-on-login thuần túy.

## 20. Tình huống thực hành: attempt tăng nhưng backlog không giảm

Một dashboard cho thấy 20.000 rehash attempts trong tuần, nhưng legacy inventory chỉ giảm 2.000. Không nên kết luận counter sai ngay; hãy kiểm tra toàn bộ flow.

### Điều tra

1. So sánh attempts với commits, không so attempts với inventory reduction.
2. Xem CAS conflict, storage failure, KDF failure và deferred count.
3. Kiểm tra attempts có bị tăng lại khi client/gateway retry cùng logical login không.
4. Kiểm tra transaction có commit thật hay metric được increment trước commit.
5. Kiểm tra password reset/change đồng thời có làm CAS conflict.
6. Kiểm tra current writer có tạo record mới trong cùng khoảng thời gian.
7. Kiểm tra một service/region cũ có tiếp tục ghi legacy hash.
8. Kiểm tra inventory snapshot có cùng scope, đủ shard và cùng policy version.
9. Kiểm tra baseline cohort và live inventory có bị trộn lẫn.
10. Kiểm tra credential bị xóa/revoke có được tính lifecycle removal riêng không.

### Hành động

- Sửa điểm increment commit sau transaction commit.
- Deduplicate logical attempts hoặc phân biệt retry.
- Điều tra CAS conflict và stale revision.
- Cập nhật writer policy ở service còn ghi legacy.
- Reconcile inventory bằng snapshot đầy đủ.
- Tách dormant backlog khỏi active cohort.
- Điều chỉnh ETA dựa trên commit throughput thực tế.
- Không tăng KDF concurrency vô hạn chỉ để nâng commit rate.

## 21. Checklist production

1. **Định nghĩa scope và đơn vị**: credential record hay user; account state nào được tính.
2. **Phân loại current/legacy/unsupported/corrupt/metadata_missing/excluded** theo policy version, không chỉ theo scheme.
3. **Có inventory snapshot đầy đủ**, timestamp, shard coverage và scope được ghi lại.
4. **Công bố rõ denominator** cho live coverage và baseline cohort progress.
5. **Tách rehash attempt, generated, commit, conflict, failure và deferred.**
6. **Chỉ tính commit sau transaction/CAS commit**; không lấy attempt làm migration success.
7. **Dùng credential revision/CAS** để không ghi đè password reset/change mới hơn.
8. **Chỉ rehash sau khi password candidate verify thành công**; không hash encoded hash cũ.
9. **Theo dõi scheme, cost profile, input profile và pepper version** nếu có.
10. **Tách current writer, legacy reader và unsupported records**; không fallback yếu khi record lỗi.
11. **Đo legacy login rate và new legacy writes** để phát hiện service cũ còn hoạt động.
12. **Theo dõi dormant cohort** và có lifecycle/recovery plan.
13. **Đo KDF duration, in-flight, RSS, queue và login SLO** để rehash không gây overload.
14. **Dùng metrics label hữu hạn**; không đưa email, user ID, hash, salt, pepper hoặc token vào labels.
15. **Đối chiếu event counters với inventory snapshots** và giải thích lifecycle/reclassification.
16. **ETA dựa trên sustainable successful commits**, có range và điều kiện dữ liệu đủ.
17. **Alert backlog stalled, failures, conflicts, unsupported records, stale inventory và legacy writes.**
18. **Retire legacy verifier sau khi xem xét backup/restore, rollback, replica và mọi region.**
19. **Có runbook** cho KDF/storage/KMS failure, CAS conflict spike, dormant backlog và legacy writer.
20. **Giữ nguyên KDF policy**; không giảm cost hoặc bỏ pepper để tăng tốc migration.

**Ghi nhớ:** Đo rehash progress phải kết hợp **inventory snapshot và event metrics**. Inventory cho biết hiện có bao nhiêu credential current/legacy; counters cho biết rehash attempt và commit diễn ra thế nào. Chỉ transaction commit mới được tính là migrated. Mẫu số phải rõ, cohort baseline không được âm thầm thay đổi, dormant accounts cần kế hoạch riêng vì không có password plaintext để rehash. Theo dõi đồng thời backlog, commit throughput, failures/conflicts, legacy login rate và login SLO để retire verifier cũ có căn cứ.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Tên metric, schema, ngưỡng cảnh báo và policy version trong bài là ví dụ; cần ánh xạ theo implementation và quy trình migration thực tế.
