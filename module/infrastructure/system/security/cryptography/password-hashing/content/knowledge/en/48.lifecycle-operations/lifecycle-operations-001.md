# Quản lý tham số password KDF: chuẩn hóa, thay đổi và vận hành an toàn

## 1. Vì sao phải quản lý vòng đời tham số?

Password KDF được thiết kế để làm cho mỗi lần xác minh mật khẩu tiêu tốn tài nguyên có chủ đích. Tham số quyết định mức độ tốn CPU, RAM và thời gian của quá trình đó. Khi tham số quá thấp, verifier bị đánh cắp sẽ dễ bị dò đoán ngoại tuyến hơn. Khi tham số quá cao, login có thể chậm, worker cạn RAM hoặc endpoint trở thành mục tiêu từ chối dịch vụ.

Tham số vì vậy cần được quản lý trong suốt vòng đời: xác định profile, đánh giá bảo mật và năng lực, phê duyệt, triển khai, theo dõi, nâng cấp, duy trì tương thích và ngừng hỗ trợ profile cũ. Việc tăng một con số trong cấu hình mà không xem xét các bước này có thể làm gián đoạn đăng nhập hoặc tạo ra verifier không thể xác minh.

Bài **“Quản lý tham số”** thuộc chương **Vận hành vòng đời** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, đồng thời phân biệt password hashing với mã hóa thông thường. Nội dung này tập trung vào quản trị profile KDF trong hệ thống đang vận hành.

> **Nguyên tắc:** Mỗi verifier phải tự mô tả đủ thuật toán và tham số để có thể xác minh; mỗi tham số được chấp nhận phải nằm trong policy đã duyệt; profile dùng để tạo verifier mới phải có phiên bản rõ ràng và có thể triển khai an toàn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thuật toán, tham số, profile và phiên bản policy.
2. Xác định tham số có ý nghĩa khác nhau giữa Argon2id, bcrypt, scrypt và PBKDF2.
3. Thiết kế profile có security floor, performance budget và giới hạn parser.
4. Quản lý profile bất biến, versioning và compatibility.
5. Lập quy trình đánh giá, phê duyệt và triển khai thay đổi.
6. Nâng cấp verifier bằng rehash-on-login và xử lý race condition.
7. Duy trì legacy verification có thời hạn và retire profile cũ an toàn.
8. Thiết kế rollback không tạo verifier mới yếu hơn.
9. Theo dõi config drift, capacity, latency và tiến độ migration.
10. Thu thập bằng chứng vận hành và xử lý incident liên quan đến tham số.

## 2. Thuật ngữ: thuật toán, tham số và profile

Các khái niệm dưới đây cần có định nghĩa thống nhất giữa security, development, SRE và audit.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| KDF | Thuật toán dẫn xuất khóa/mật khẩu | Argon2id, bcrypt, scrypt, PBKDF2 |
| Parameter | Giá trị điều khiển hành vi/chi phí của KDF | memory, iterations, cost, parallelism |
| Verifier format | Cách lưu thuật toán, tham số, salt và kết quả | PHC string hoặc modular crypt format |
| Profile | Tập cấu hình đã được duyệt để tạo verifier | password-standard-v5 |
| Profile version | Phiên bản bất biến của profile | standard-v5.1 |
| Security floor | Mức thấp nhất được phép chấp nhận khi xác minh | Legacy profile có thời hạn |
| Current profile | Profile dùng để tạo verifier mới tại thời điểm hiện tại | standard-v5.1 |
| Legacy profile | Profile cũ còn được phép verify trong giai đoạn chuyển đổi | bcrypt-legacy-v2 |
| Parameter bounds | Min/max hợp lệ để parser không nhận cost tùy ý | memory/time range |
| Crypto agility | Khả năng thay đổi KDF/profile mà không mất khả năng xác minh credential cũ | verify legacy, rehash sau MATCH |

Không đồng nhất profile với thuật toán. Hai verifier đều dùng Argon2id vẫn có thể khác version, memory cost, time cost, parallelism, output length hoặc salt. Ngược lại, một hệ thống có thể đồng thời xác minh nhiều KDF trong giai đoạn migration nhưng chỉ tạo verifier mới theo một profile hiện hành.

### 2.1. Phân biệt tham số tạo mới và tham số xác minh

- **Write policy:** xác định profile duy nhất hoặc tập profile được phép tạo verifier mới.
- **Verify policy:** xác định các profile/format legacy được phép đọc trong thời gian chuyển đổi.
- **Parser policy:** giới hạn cấu trúc, độ dài và giá trị tham số trước khi thực thi KDF.
- **Migration policy:** xác định khi nào verifier được nâng cấp và khi nào legacy profile bị ngừng.

Một hệ thống có thể tạm thời có nhiều verify profile nhưng không nên để client tự chọn profile khi đăng ký hoặc reset mật khẩu.

## 3. Vòng đời quản lý tham số

Quản lý tham số là một quy trình có đầu vào, phê duyệt, phát hành và tiêu chí kết thúc.

```mermaid
flowchart TD
    A["Xác định policy và threat model"] --> B["Chọn KDF/profile ứng viên"]
    B --> C["Benchmark và capacity assessment"]
    C --> D["Security review và approval"]
    D --> E["Đóng băng profile version"]
    E --> F["Canary / staged rollout"]
    F --> G["Theo dõi latency, lỗi và tải"]
    G --> H{"Đạt tiêu chí?"}
    H -- "Có" --> I["Đặt làm current profile"]
    H -- "Không" --> J["Dừng rollout / rollback ứng dụng"]
    I --> K["Rehash legacy sau login thành công"]
    K --> L["Theo dõi cohort và ngoại lệ"]
    L --> M["Retire legacy profile"]
    M --> N["Review định kỳ / tạo version tiếp theo"]
    N --> A
```

Mỗi lần thay đổi cần một record có owner và reviewer. Không thay profile đang được dùng âm thầm tại runtime vì sẽ khó xác định verifier nào được tạo bởi cấu hình nào.

## 4. Những ràng buộc phải cân bằng

Một profile password KDF phải thỏa đồng thời các nhóm mục tiêu:

| Nhóm | Câu hỏi |
| --- | --- |
| Chống dò đoán ngoại tuyến | Chi phí mỗi candidate có đủ cao theo policy hiện hành không? |
| Capacity | Bao nhiêu phép verify đồng thời có thể chạy mà không cạn RAM/CPU? |
| Login SLO | p95/p99 verify latency có nằm trong ngân sách không? |
| Availability | KDF queue, timeout và backpressure có kiểm soát không? |
| Compatibility | Verifier cũ có thể tiếp tục xác minh trong thời gian chuyển đổi không? |
| Abuse resistance | Parser và request admission có chặn cost độc hại không? |
| Maintainability | Profile có thể kiểm kê, test và thay đổi có kiểm soát không? |
| Recovery | Có thể rollback ứng dụng mà vẫn verify được verifier đã tạo không? |

Không tối ưu riêng latency trung bình. Một profile phải được đánh giá cả p95/p99, concurrency, peak memory, queueing, error rate và tác động lên các dịch vụ dùng chung tài nguyên.

## 5. Tham số theo từng thuật toán

Các tham số có ý nghĩa và đơn vị khác nhau. Không so sánh trực tiếp số cost giữa các KDF.

### 5.1. Argon2id

Các trường thường gặp:

- **Variant:** chọn Argon2id theo policy password storage.
- **Version:** phiên bản thuật toán được thư viện hỗ trợ và ghi trong verifier.
- **Memory cost (m):** lượng bộ nhớ được sử dụng, thường biểu diễn theo KiB trong format phổ biến.
- **Time cost (t):** số pass/iteration qua vùng nhớ.
- **Parallelism (p):** số lane/parallelism được cấu hình.
- **Output length:** độ dài kết quả dẫn xuất.
- **Salt:** giá trị ngẫu nhiên riêng cho mỗi verifier.

Tăng memory hoặc time thường làm tăng chi phí verify; parallelism ảnh hưởng cách dùng CPU và tài nguyên đồng thời. Tác động thực tế phụ thuộc thư viện, phần cứng và concurrency. Không suy ra latency chỉ từ một tham số.

Verifier cần giữ version và các tham số cần thiết để thư viện có thể xác minh lại. Parser phải kiểm tra profile và bounds trước khi cấp phát bộ nhớ.

### 5.2. bcrypt

Các trường thường gặp:

- **Cost:** số mũ điều khiển số vòng tính toán; chi phí tăng theo cấp số nhân khi cost tăng.
- **Prefix/version:** xác định biến thể format/implementation.
- **Salt:** được mã hóa trong modular crypt string.
- **Output:** kết quả theo format bcrypt.

bcrypt có giới hạn đầu vào truyền thống khoảng 72 byte. Một số thư viện reject đầu vào dài, số khác có thể truncate hoặc có semantics riêng. Khi quản lý profile, phải ghi rõ hành vi của implementation đang dùng. Không thay đổi normalization, encoding hay truncation khi migration nếu chưa có compatibility plan.

### 5.3. scrypt

Các trường thường gặp:

- **N:** cost parameter điều khiển kích thước công việc; thường yêu cầu là lũy thừa của hai lớn hơn một theo đặc tả/implementation.
- **r:** block size parameter.
- **p:** parallelization parameter.
- **maxmem:** giới hạn bộ nhớ mà implementation được phép sử dụng.
- **Output length** và salt.

Ước lượng bộ nhớ cơ bản thường tỷ lệ với `128 × N × r` byte, chưa tính overhead, buffer bổ sung và chi phí của implementation. Dùng ước lượng này để sàng lọc profile ứng viên, sau đó đo trên runtime thực tế. Parser cần kiểm tra overflow, giới hạn maxmem và combination N/r/p trước khi chạy KDF.

### 5.4. PBKDF2

Các trường thường gặp:

- **PRF:** hàm giả ngẫu nhiên, thường là HMAC với hash được policy cho phép.
- **Iterations:** số vòng lặp.
- **Salt:** salt ngẫu nhiên riêng.
- **Derived key length:** độ dài kết quả dẫn xuất.

Iteration count ảnh hưởng tuyến tính đến lượng công việc theo cách triển khai phổ biến. Cần ghi rõ PRF và output length; chỉ ghi “PBKDF2” là chưa đủ để tái xác minh.

### 5.5. Bảng kiểm tham số

| KDF | Tham số cần ghi | Rủi ro cấu hình thường gặp |
| --- | --- | --- |
| Argon2id | version, m, t, p, output length, salt | RAM cao ngoài dự kiến, p không phù hợp, parser cấp phát trước khi kiểm tra |
| bcrypt | prefix/version, cost, input semantics | Cost thấp, cost tăng gây latency lớn, truncate password ngoài ý muốn |
| scrypt | N, r, p, maxmem, output length, salt | Memory explosion, integer overflow, maxmem không khớp |
| PBKDF2 | PRF, iterations, output length, salt | Iterations thấp, PRF không được duyệt, format thiếu metadata |

Các giá trị cụ thể phải lấy từ security standard và benchmark được duyệt cho hệ thống. Bài này không đặt một con số áp dụng chung cho mọi môi trường.

## 6. Salt, pepper và dữ liệu không thuộc profile cost

Salt và pepper có vai trò khác nhau:

- Salt là giá trị ngẫu nhiên, công khai, độc lập cho từng verifier; thường được lưu cùng verifier.
- Pepper là secret bổ sung tùy kiến trúc; phải được quản lý riêng khỏi database verifier.

Salt không thay thế work factor. Pepper không thay thế salt hoặc KDF. Không đặt salt hoặc pepper thành tham số client có thể điều khiển.

Nếu pepper có version, verifier metadata hoặc credential record chỉ nên lưu **key reference/version**, không lưu key material. Rotation cần policy riêng: verify với key version được phép, rehash sau MATCH khi có thể, và thu hồi key cũ theo điều kiện migration. Nếu key cũ mất hoặc bị compromise, quyết định reset/rotation phải theo incident plan.

## 7. Thiết kế profile chuẩn

Profile phải là cấu hình có tên, version, owner, trạng thái và phạm vi áp dụng. Tránh cấu hình rải rác trong source, environment variable không kiểm kê hoặc giá trị mặc định khác nhau giữa các service.

### 7.1. Cấu trúc profile tham khảo

```yaml
profile:
  id: password-standard
  version: "5.1"
  status: approved
  owner: identity-security
  approved_by: security-architecture
  effective_from: "2026-01-01"
  review_date: "2026-07-01"
  algorithm: argon2id
  library:
    name: approved-library
    version: pinned-version
  parameters:
    memory_cost_kib: "<approved-value>"
    time_cost: "<approved-value>"
    parallelism: "<approved-value>"
    output_length: "<approved-value>"
  salt:
    source: library-csprng
    unique_per_verifier: true
  bounds:
    max_verifier_length: "<approved-bound>"
    min_memory_cost_kib: "<approved-floor>"
    max_memory_cost_kib: "<approved-ceiling>"
    max_time_cost: "<approved-ceiling>"
    max_parallelism: "<approved-ceiling>"
  runtime:
    max_concurrent_verifications: "<capacity-derived-limit>"
    queue_limit: "<capacity-derived-limit>"
    timeout_ms: "<approved-budget>"
  migration:
    verify_legacy_profiles: ["bcrypt-legacy-v2", "pbkdf2-legacy-v1"]
    rehash_after_success: true
    legacy_retirement_target: "<approved-date>"
```

Đây là schema minh họa với placeholder. Trước khi triển khai, thay placeholder bằng giá trị đã đo, duyệt và lưu trong profile registry. Không copy ví dụ này thành production config mà bỏ qua benchmark và review.

### 7.2. Trường bắt buộc trong registry

- Profile ID và version bất biến;
- KDF, variant/version và parameters;
- Library/package version được pin;
- Salt/input encoding semantics;
- Bounds cho parser;
- Capacity assumptions và timeout;
- Current/legacy status;
- Owner, approver và ngày hiệu lực;
- Evidence link tới benchmark, tests và change record;
- Ngày review tiếp theo và retirement condition.

### 7.3. Không sửa version đã phát hành

Nếu profile v5.1 đã được deploy, không thay tham số bên trong v5.1. Tạo v5.2 với change record mới. Nhờ vậy, có thể biết verifier được tạo ở giai đoạn nào, so sánh cohort và tái dựng quyết định.

## 8. Security floor, target và legacy allowance

Một policy có thể định nghĩa ba mức:

1. **Target profile:** cấu hình khuyến nghị để tạo verifier mới.
2. **Minimum accepted profile:** mức thấp nhất có thể chấp nhận tạm thời khi verify legacy, với risk approval.
3. **Rejected profile:** format/algorithm/cost không còn được phép xác minh.

Không nên biến minimum accepted thành default cho verifier mới. Legacy allowance phải có owner, cohort, compensating control và expiry/review date.

### 8.1. Trạng thái profile

| Trạng thái | Có tạo verifier mới? | Có verify? | Điều kiện |
| --- | --- | --- | --- |
| Draft | Không | Không | Đang thiết kế/đánh giá |
| Candidate | Chỉ test | Chỉ test | Benchmark và review chưa hoàn tất |
| Approved/current | Có | Có | Được duyệt và deploy |
| Legacy/verify-only | Không | Có giới hạn | Có migration plan và expiry |
| Deprecated | Không | Chỉ theo exception | Cần retire theo deadline |
| Rejected/blocked | Không | Không | Risk không được chấp nhận |

Trạng thái phải được thực thi ở cả code path tạo verifier và code path xác minh.

## 9. Bounded parsing và bảo vệ trước tham số độc hại

Verifier thường chứa parameters. Nếu record bị sửa hoặc format đến từ nguồn không tin cậy, parser có thể nhận cost cực lớn và làm auth service cạn tài nguyên.

### 9.1. Thứ tự xử lý an toàn

1. Giới hạn độ dài chuỗi verifier trước khi parse;
2. Parse cấu trúc bằng thư viện/format parser được hỗ trợ;
3. Allowlist algorithm, variant và version;
4. Kiểm tra parameter range và combination;
5. Kiểm tra giới hạn memory/CPU có thể tính toán an toàn;
6. Chọn pepper/key version từ allowlist nếu áp dụng;
7. Chỉ sau đó mới cấp phát tài nguyên và chạy KDF;
8. Phân loại parse error riêng với password mismatch.

### 9.2. Không tin parameters chỉ vì chúng nằm trong database

Database có thể bị sửa bởi lỗi ứng dụng, migration sai, insider hoặc attacker. Parser phải coi verifier là input cần validate. Không chạy KDF trước rồi mới phát hiện cost vượt giới hạn.

### 9.3. Kiểm tra overflow và combination

Đối với scrypt, tính toán memory có thể overflow nếu nhân các tham số không được kiểm tra. Với Argon2id, cần xác thực memory/time/parallelism và giới hạn allocation của implementation. Với bcrypt, cần giới hạn cost tối đa trước khi verify. Với PBKDF2, cần giới hạn iterations và output length.

Bounds phải được lấy từ approved profile và capacity analysis. Một parser không nên tự động hạ cost của verifier vượt giới hạn để “cố đăng nhập”; cần reject an toàn, ghi event và đưa vào remediation/legacy review.

### 9.4. Ví dụ validator dạng pseudocode

```python
def validate_verifier(parsed, policy):
    if parsed.algorithm not in policy.allowed_algorithms:
        raise UnsupportedVerifier()

    profile = policy.profile_for(parsed.algorithm, parsed.version)
    if profile is None:
        raise UnsupportedVerifier()

    if not profile.accepts_parameters(parsed.parameters):
        raise VerifierParametersOutOfBounds()

    if not profile.accepts_salt_length(len(parsed.salt)):
        raise InvalidVerifier()

    if not profile.accepts_output_length(parsed.output_length):
        raise InvalidVerifier()

    return profile
```

Pseudocode chỉ mô tả thứ tự kiểm tra. Trong implementation, dùng parser và API của thư viện được duyệt; không tự viết parser cryptographic format nếu không có lý do và review chuyên môn.

## 10. Quy trình chọn hoặc nâng tham số

Thay đổi profile nên bắt đầu từ mục tiêu bảo mật và dữ liệu vận hành.

### 10.1. Xác định lý do

Ví dụ:

- Policy yêu cầu tăng security floor;
- Library/algorithm có advisory hoặc bị deprecate;
- Hardware thay đổi làm profile hiện tại quá nhẹ;
- Login latency hoặc KDF memory gây ảnh hưởng SLO;
- Legacy verifier cần được retire;
- Pepper/key rotation đòi hỏi version mới;
- Parser bounds cần sửa sau security review.

### 10.2. Thu thập baseline

Ghi nhận profile hiện tại, phân phối verifier, traffic, verify p50/p95/p99, CPU/RAM, concurrency, queue, timeout và error rate. Chụp snapshot có timestamp để so sánh trước/sau.

### 10.3. Đánh giá ứng viên

Chạy benchmark trên phần cứng, runtime và concurrency gần production. So sánh profile đã được security cho phép; không giảm security floor chỉ để đạt latency đẹp. Đo hash, verify, full login, memory peak và overload behavior.

### 10.4. Xác định tiêu chí chấp nhận

Tiêu chí nên có:

- KDF/parameters đúng policy;
- Parser bounds được kiểm tra;
- Login SLO còn đạt dưới tải mục tiêu;
- Memory budget đủ cho concurrency;
- Error/timeout không tăng quá ngưỡng;
- Legacy verifier vẫn verify được;
- Rehash không ghi đè password reset mới;
- Rollback app đã được kiểm thử;
- Monitoring và alert có sẵn.

### 10.5. Ghi quyết định

Lưu benchmark report, threat assessment, capacity model, approval, profile version, rollout plan và test evidence. Nếu ứng viên bị từ chối, ghi lý do để tránh lặp lại đánh giá.

## 11. Change request và phê duyệt

Một thay đổi KDF có thể ảnh hưởng tất cả người dùng. Change request cần mô tả đủ để security reviewer và service owner đánh giá.

### 11.1. Nội dung change request

| Trường | Nội dung |
| --- | --- |
| Change ID | Mã ticket/change |
| Current profile | ID/version đang deploy |
| Proposed profile | ID/version mới |
| Reason | Threat, policy, library hoặc capacity |
| Scope | Service, region, tenant, account cohort |
| Security impact | Offline guessing resistance, compatibility, downgrade |
| Performance impact | p95/p99, CPU, RAM, queue, throughput |
| Data impact | Verifier format, pepper version, database migration |
| Rollout | Canary, percentage, gate và duration |
| Rollback | Phiên bản app, verify compatibility và stop condition |
| Test evidence | Unit, integration, load, migration, fault injection |
| Approvers | Security, service owner, SRE/change authority |
| Expiry/review | Ngày review hoặc kết thúc legacy allowance |

### 11.2. Separation of duties

Người đề xuất không nên tự phê duyệt thay đổi rủi ro cao. Tùy quy mô, security architecture duyệt security floor, service owner duyệt behavior, SRE duyệt capacity và change authority duyệt thời điểm triển khai.

### 11.3. Emergency change

Nếu phải thay đổi khẩn cấp do lỗ hổng hoặc compromise, ghi lý do, phạm vi, approver theo emergency process và post-implementation review. Emergency không phải lý do bỏ kiểm thử tương thích hoặc bỏ ghi nhận profile version.

## 12. Triển khai profile mới theo giai đoạn

Không chuyển toàn bộ traffic ngay nếu chưa hiểu tác động. Một rollout điển hình:

1. **Offline validation:** test profile, parser bounds, compatibility và capacity.
2. **Pre-production:** chạy synthetic accounts, load/fault tests.
3. **Canary:** deploy một nhóm instance hoặc cohort giới hạn.
4. **Observe:** theo dõi latency, memory, errors, queue và login success.
5. **Expand:** tăng phạm vi theo gate đã duyệt.
6. **Make current:** chỉ định profile mới cho enrollment/reset/rehash.
7. **Migrate:** rehash legacy khi password MATCH.
8. **Retire:** dừng verify profile cũ khi đạt điều kiện.

### 12.1. Không để instance tạo verifier khác profile ngoài ý muốn

Trong rolling deployment, instance cũ và mới có thể cùng nhận request. Cần đảm bảo:

- Mỗi instance có profile version được ghi rõ;
- Chỉ instance đã được phép mới tạo verifier bằng profile mới;
- Mọi instance đều verify được các profile đang tồn tại;
- Rollout gate kiểm tra image/config version;
- Không để environment variable khác nhau tạo profile không kiểm kê.

### 12.2. Feature flag và kill switch

Feature flag có thể điều khiển rollout theo cohort, nhưng không nên cho phép operator tùy ý nhập cost. Flag chỉ trỏ tới profile ID đã duyệt. Kill switch dừng việc tạo verifier mới theo profile candidate; nó không tự ý hạ security floor.

## 13. Runtime configuration và config drift

Profile trong repository chưa chắc là profile đang chạy. Cần đối chiếu desired state với deployed state.

### 13.1. Nguồn cấu hình authoritative

Xác định rõ nguồn quyết định:

- Profile registry/versioned config;
- Build artifact hoặc signed deployment manifest;
- Runtime environment/secret reference;
- Feature flag đã duyệt;
- Database verifier metadata.

Không để nhiều nguồn có thể override lẫn nhau mà không có precedence rõ.

### 13.2. Drift cần phát hiện

- Service chạy profile version cũ;
- Một region dùng tham số khác;
- Một pod lấy default khác do thiếu environment variable;
- Image chứa thư viện KDF không đúng version;
- Parser bounds không đồng bộ với approved profiles;
- Feature flag bật ngoài rollout plan;
- Profile bị chỉnh sửa tại runtime;
- Verify-only profile vô tình được dùng để tạo verifier mới.

### 13.3. Drift detection

Định kỳ so sánh profile ID/version, library version và deployment digest của từng instance với registry. Alert khi:

- Có profile không tồn tại trong registry;
- Instance chạy profile bị revoke;
- Write profile khác current approved;
- Parameter hash/config digest không khớp;
- Instance không báo được profile version.

Không đưa secret hoặc verifier đầy đủ vào drift report. Có thể ghi profile ID, config digest và instance identity.

## 14. Verify flow và lựa chọn profile

Trong lúc xác minh, ứng dụng đọc verifier đã lưu và xác định profile tương ứng. Client không được gửi algorithm/cost để điều khiển server.

### 14.1. Luồng xác minh

1. Nhận password qua kênh được bảo vệ;
2. Tìm credential record hoặc chạy dummy path theo anti-enumeration design;
3. Parse verifier có giới hạn;
4. Xác định algorithm/version/parameters từ verifier;
5. Kiểm tra profile nằm trong verify allowlist;
6. Lấy pepper version theo policy nếu áp dụng;
7. Chạy verify;
8. Nếu MISMATCH, từ chối và không rehash;
9. Nếu MATCH và profile cần nâng cấp, tạo verifier mới theo current profile;
10. Cập nhật có điều kiện để không ghi đè thay đổi credential đồng thời.

### 14.2. Phân loại kết quả

Tách các trường hợp:

- MATCH;
- MISMATCH;
- INVALID_VERIFIER;
- UNSUPPORTED_PROFILE;
- PARAMETER_OUT_OF_BOUNDS;
- PEPPER_UNAVAILABLE;
- KDF_RUNTIME_ERROR.

Không chuyển lỗi parse, KMS hoặc runtime thành MISMATCH. Public response có thể trung tính, nhưng internal telemetry phải phân biệt để xử lý đúng.

## 15. Rehash-on-login và state transition

Khi policy mới có cost cao hơn hoặc algorithm mới, hệ thống không cần biết plaintext password của tất cả account. Sau khi user cung cấp password và verifier cũ trả MATCH, ứng dụng có thể tạo verifier mới bằng current profile.

### 15.1. State transition

```mermaid
stateDiagram-v2
    [*] --> Current
    [*] --> Legacy
    Legacy --> Verifying: login attempt
    Current --> Verifying: login attempt
    Verifying --> RehashPending: MATCH and upgrade required
    Verifying --> Authenticated: MATCH and current
    Verifying --> Rejected: MISMATCH
    Verifying --> Error: parser/KMS/KDF error
    RehashPending --> Authenticated: conditional write succeeds
    RehashPending --> Conflict: credential changed concurrently
    RehashPending --> Authenticated: write deferred under policy
    Conflict --> Verifying: reload latest verifier
    Authenticated --> [*]
    Rejected --> [*]
    Error --> [*]
```

Đây là state model rút gọn. Việc ghi session/token và việc cập nhật verifier cần tuân theo transaction/consistency model của ứng dụng.

### 15.2. Điều kiện rehash

Rehash chỉ xảy ra khi:

- Password verification đã MATCH;
- Verifier được parse và chấp nhận;
- Current profile đã approved;
- Pepper/key dependency sẵn sàng;
- Account credential chưa bị thay đổi trong lúc verify;
- Capacity budget cho rehash được bảo đảm.

Không rehash sau mismatch. Không chạy rehash với password candidate khi verifier malformed hoặc KMS unavailable.

### 15.3. Ví dụ pseudocode

```python
def authenticate(account, candidate, policy):
    stored = credential_store.load(account.id)
    parsed = parse_and_validate(stored.verifier, policy)

    if not verify(parsed, candidate):
        record_outcome("mismatch")
        return reject_login()

    if not policy.needs_upgrade(parsed.profile_id):
        record_outcome("match_current")
        return issue_session(account, credential_version=stored.version)

    replacement = hash_with_profile(
        candidate,
        policy.current_profile,
        pepper_version=policy.current_pepper_version,
    )

    updated = credential_store.compare_and_swap(
        account_id=account.id,
        expected_credential_version=stored.version,
        new_verifier=replacement,
    )

    if updated:
        record_outcome("rehash_committed")
        return issue_session(account, credential_version=stored.version + 1)

    record_outcome("rehash_conflict")
    latest = credential_store.load(account.id)
    latest_parsed = parse_and_validate(latest.verifier, policy)
    if not verify(latest_parsed, candidate):
        return reject_login()

    # The candidate still matches the current credential; do not overwrite it.
    return issue_session(account, credential_version=latest.version)
```

Pseudocode giả định các dependency error được phân loại riêng và candidate không bị log. Production cần xử lý trường hợp CAS conflict bằng cách reload credential state và áp dụng policy xác thực tương ứng.

Session được cấp sau verify nên gắn với credential version/session epoch hiện hành hoặc cơ chế tương đương. Nếu password reset xảy ra ngay sau bước re-verify, session validation phải nhận biết version đã thay đổi và áp dụng chính sách revoke; điều này khép kín race giữa xác minh và cấp session.

## 16. Xử lý race condition khi đổi credential

Một tình huống phổ biến:

1. Login đọc verifier version 10;
2. User reset password, ghi verifier version 11;
3. Login cũ hoàn tất verify và tạo verifier mới từ password cũ;
4. Nếu ghi vô điều kiện, verifier reset mới có thể bị ghi đè.

Giải pháp:

- Dùng credential version/updated_at hoặc row version;
- Cập nhật bằng compare-and-swap;
- Ghi verifier mới chỉ nếu version vẫn là version đã verify;
- Khi conflict, reload state và không ghi đè;
- Gắn session với credential version/session epoch để reset đồng thời có thể vô hiệu hóa session cũ.

Không dùng timestamp độ phân giải thấp làm CAS token nếu có thể xảy ra hai cập nhật trong cùng tick. Một integer version tăng đơn điệu hoặc database row version thường rõ ràng hơn.

## 17. Quản lý verifier legacy và retirement

Legacy profile cần được coi là một phần của inventory có owner, không phải trạng thái tồn tại vô thời hạn.

### 17.1. Phân nhóm cohort

- Current profile;
- Legacy nhưng còn trong security floor;
- Legacy cần exception;
- Unsupported/rejected;
- Malformed/corrupt;
- Unknown/unclassified.

Không tính unknown hoặc missing verifier như đã migrate. Báo cáo cần có denominator rõ và snapshot time.

### 17.2. Retirement criteria

Trước khi retire profile cũ, kiểm tra:

- Không còn verifier hợp lệ trong cohort, hoặc đã có reset plan được duyệt;
- Migration metrics đã reconcile với credential inventory;
- Account dormant đã có quyết định xử lý;
- App version mới không còn tạo profile cũ;
- Restore/backup policy không đưa verifier cũ trở lại mà không có plan;
- Support/runbook biết cách xử lý record còn sót;
- Security owner chấp thuận retirement.

### 17.3. Dormant accounts

Account không đăng nhập sẽ không tự rehash. Các lựa chọn gồm giữ verify legacy trong thời hạn có kiểm soát, yêu cầu reset khi account quay lại, hoặc retire account theo policy. Không giả định mọi account dormant đều có thể reset ngay; cần xét service account, legal hold, recovery channel và tác động kinh doanh.

### 17.4. Legacy deadline

Đặt ngày review/retirement và trigger khi có advisory, policy update hoặc incident. Nếu deadline bị trễ, tạo exception mới có risk owner và compensating controls; không âm thầm gia hạn.

## 18. Rollback mà không tạo downgrade

Rollback ứng dụng và rollback security profile là hai việc khác nhau.

Nếu phiên bản app mới có lỗi, có thể rollback binary nhưng binary cũ phải đọc được verifier đã tạo bởi profile mới. Vì vậy, trước rollout cần kiểm tra compatibility theo cả hai chiều cần thiết.

### 18.1. Nguyên tắc

- Dừng tạo verifier bằng candidate profile nếu rollout có vấn đề;
- Giữ verify support cho profile mới đã được ghi vào database;
- Không đổi verifier mới thành verifier yếu hơn;
- Không giảm security floor chỉ để khôi phục latency;
- Rollback app chỉ tới version có thể parse/verify current và legacy formats;
- Nếu không có compatibility, ưu tiên forward fix hoặc giữ service ở chế độ kiểm soát thay vì downgrade âm thầm.

### 18.2. Rollback checklist

- Binary cũ có hỗ trợ verifier format mới không?
- Có thư viện tương thích và version pin phù hợp không?
- Có profile registry và key version cần thiết không?
- Candidate write đã dừng chưa?
- Rehash in-flight được xử lý thế nào?
- Có thể tiếp tục login mà không ghi verifier yếu hơn không?
- Metrics/alert có xác nhận hệ thống phục hồi không?

Nếu app cũ không thể verify profile mới, cần thiết kế rollout theo hướng reader-first: phát hành phiên bản có khả năng đọc cả format cũ và mới trước, rồi mới cho phép writer tạo format mới.

## 19. Capacity và concurrency

KDF cost được nhân với số lần verify đồng thời. Với memory-hard KDF, RAM thường là giới hạn quan trọng; tăng concurrency có thể làm peak memory vượt capacity dù từng request chạy riêng lẻ vẫn ổn.

### 19.1. Capacity model

Ước lượng ban đầu:

```text
peak_kdf_memory
  ~= memory_per_verify * max_concurrent_verifications
     + process_overhead
     + queue_and_runtime_overhead
```

Đây là mô hình sơ bộ. Dùng memory đo được của implementation trong điều kiện concurrency thực tế, không chỉ dựa vào tham số KDF. Chừa headroom cho database client, TLS, application heap, OS và traffic burst.

### 19.2. Controls

- Giới hạn số KDF chạy đồng thời;
- Giới hạn queue depth và thời gian chờ;
- Rate limit/admission control trước KDF;
- Tách KDF worker pool khỏi request thread chung;
- Backpressure khi capacity cạn;
- Theo dõi RSS/peak memory/OOM;
- Kiểm thử burst, sustained load và recovery;
- Capacity planning theo peak traffic và rollout rehash.

### 19.3. Không tự hạ cost khi quá tải

Giảm cost khi attacker đang gây tải có thể tạo downgrade và làm yếu verifier mới. Khi quá tải, ưu tiên admission control, rate limit, queue bound, capacity scaling và incident response. Thay đổi KDF cost chỉ qua quy trình security approval và profile version mới.

## 20. Telemetry cho vòng đời tham số

Telemetry cần cho biết profile nào đang được tạo, profile nào đang được xác minh và migration tiến triển ra sao.

### 20.1. Metric gợi ý

| Metric | Ý nghĩa |
| --- | --- |
| password_verifier_created_total | Verifier mới theo profile |
| password_verify_total | Verify result theo profile/outcome |
| password_rehash_attempt_total | Rehash đã bắt đầu |
| password_rehash_commit_total | Rehash được ghi thành công |
| password_rehash_conflict_total | CAS conflict |
| password_rehash_failure_total | Rehash lỗi/deferred |
| password_profile_distribution | Số verifier theo profile/cohort qua inventory snapshot |
| password_kdf_duration_seconds | Verify/rehash latency |
| password_kdf_in_flight | Số KDF đang chạy |
| password_kdf_queue_depth | Queue hiện tại |
| password_verifier_parse_error_total | Lỗi parse/bounds/unsupported |
| password_profile_drift_total | Instance lệch desired profile |

### 20.2. Label an toàn

Có thể dùng label hữu hạn như service, environment, region, algorithm_family, profile_id đã được giới hạn, operation và outcome. Không dùng username, email, raw account ID, raw IP, password, verifier hoặc request ID làm metric label.

Principal-level investigation nên dùng event store/SIEM với pseudonymous reference và access control. Không đưa identifier duy nhất vào Prometheus label.

### 20.3. Dashboard

Dashboard nên hiển thị:

- Current profile theo service/region;
- Số verifier theo current/legacy/unknown cohort;
- Rehash attempts, commits, conflicts và failures;
- Login verify latency p50/p95/p99;
- KDF concurrency, queue, CPU/RAM và OOM;
- Parser/out-of-bounds errors;
- Config drift và deployment version;
- Legacy backlog theo snapshot và deadline.

### 20.4. Không suy diễn migration progress từ số login

Tỷ lệ rehash-on-login trên traffic không phải tỷ lệ toàn bộ verifier đã migrate. Cần denominator từ inventory snapshot, phân biệt active/dormant, missing, corrupt và excluded records. Ghi thời điểm snapshot và replica completeness.

## 21. Alert và điều kiện dừng rollout

Alert nên gắn với hành động và owner.

| Alert | Tín hiệu | Hành động |
| --- | --- | --- |
| KDF latency regression | p95/p99 vượt SLO sau deploy | Dừng mở rộng rollout, kiểm tra profile và capacity |
| KDF memory pressure | RSS/queue/OOM tăng | Admission control, capacity incident |
| Unexpected profile creation | Verifier mới có profile không phải current | Chặn writer, kiểm tra config drift |
| Parser out-of-bounds | Verifier có cost ngoài policy | Fail closed, điều tra record/source |
| Rehash conflict spike | CAS conflict tăng | Kiểm tra reset/change concurrency |
| Legacy backlog stalled | Cohort không giảm theo kế hoạch | Phân tích dormant/failure cohort và deadline |
| KMS/pepper error | Key provider không sẵn sàng | Dependency incident, không fallback |
| Unsupported verifier | App không nhận dạng format | Dừng migration writer và xử lý compatibility |
| Config drift | Instance khác approved profile | Cô lập instance hoặc reconcile deployment |

Stop condition cần được xác định trước rollout, ví dụ SLO breach kéo dài, OOM, unexpected verifier profile hoặc lỗi xác minh tăng rõ. Không đợi đến khi toàn bộ cohort bị ảnh hưởng mới dừng.

## 22. Evidence cho quyết định và thay đổi tham số

Mỗi profile version cần evidence đủ để giải thích vì sao chọn, ai duyệt và đang chạy ở đâu.

### 22.1. Evidence register cho profile

| Evidence | Nội dung |
| --- | --- |
| Threat assessment | Mục tiêu chống offline guessing và risk |
| Approved profile | KDF, parameters, bounds, library/version |
| Benchmark report | Latency, throughput, memory, concurrency, hardware |
| Capacity assessment | Peak traffic, worker limit, headroom |
| Security approval | Owner, reviewer, rationale, date |
| Compatibility tests | Legacy/current verifier tests |
| Rollout record | Canary scope, gates, timeline |
| Runtime inventory | Profile ID/config digest theo deployment |
| Migration report | Cohort, denominator, commits/conflicts/backlog |
| Retirement record | Legacy criteria, exceptions và approval |
| Incident/rollback record | Trigger, action, outcome nếu có |

### 22.2. Evidence freshness

Gắn timestamp, commit/build ID, image digest, profile version, environment và owner. Benchmark từ phần cứng cũ không tự động chứng minh profile phù hợp với hạ tầng hiện tại. Runtime snapshot không chứng minh config giữ nguyên sau thời điểm chụp.

### 22.3. Không lưu secret trong evidence

Không đưa password, verifier production, salt inventory đầy đủ, pepper/key material hoặc token vào report. Dùng synthetic verifier, redacted config, digest và metadata cần thiết.

## 23. Automated tests cho parameter lifecycle

### 23.1. Profile schema validation

Kiểm tra:

- Profile ID/version duy nhất;
- Algorithm/variant nằm trong allowlist;
- Parameter set đầy đủ;
- Values nằm trong approved bounds;
- Library version được pin;
- Current profile có đúng một lựa chọn theo scope;
- Legacy profile có expiry/owner;
- No secret material trong config.

### 23.2. Verifier parser tests

- Verifier hợp lệ cho từng profile được chấp nhận;
- Unknown algorithm bị reject;
- Unsupported version bị reject;
- Verifier quá dài bị reject trước KDF;
- Cost quá thấp/cao hoặc combination không hợp lệ bị reject;
- Integer overflow và memory bound được test;
- Parse error không bị map thành password mismatch.

### 23.3. Migration tests

- Password MATCH tạo verifier theo current profile;
- Password MISMATCH không rehash;
- Rehash failure không ghi verifier một phần;
- CAS conflict không ghi đè reset/password change;
- Legacy profile chỉ verify, không tạo mới;
- Pepper version đúng được dùng;
- KMS outage fail closed;
- Current verifier không bị downgrade.

### 23.4. Deployment tests

- Mọi instance báo cùng profile version;
- Image digest và library version khớp approved release;
- Rollback binary vẫn đọc format mới;
- Feature flag chỉ trỏ profile ID được duyệt;
- Config drift alert hoạt động;
- Canary gate có thể dừng rollout.

## 24. Runbook thay đổi tham số

### Trước triển khai

1. Xác nhận Change ID, owner và approvers;
2. Xem threat assessment và profile version;
3. Kiểm tra benchmark/capacity report;
4. Kiểm tra parser bounds và library pin;
5. Xác nhận legacy/current compatibility;
6. Chạy unit, integration, load và fault tests;
7. Xác nhận dashboards, alerts, stop conditions;
8. Xác nhận rollback/forward-fix plan.

### Trong triển khai

1. Deploy reader-compatible build trước;
2. Bật candidate writer cho canary theo profile ID;
3. Theo dõi login success, latency, memory, queue và parser errors;
4. Kiểm tra verifier mới thực sự mang profile version dự kiến;
5. Chỉ mở rộng khi gates đạt;
6. Dừng rollout nếu stop condition xảy ra.

### Sau triển khai

1. Đối chiếu runtime inventory với registry;
2. Xác nhận current profile được dùng cho enrollment/reset;
3. Theo dõi rehash commit/conflict/failure;
4. Reconcile migration metrics với database cohort snapshot;
5. Cập nhật evidence register và change record;
6. Review legacy backlog theo deadline;
7. Lên lịch retirement và review tiếp theo.

## 25. Incident liên quan đến tham số

### 25.1. Cost bị cấu hình quá thấp

Hành động:

- Xác định cohort verifier được tạo trong khoảng thời gian bị ảnh hưởng;
- Dừng tạo verifier bằng profile sai;
- Đánh giá khả năng offline guessing và exposure;
- Phát hành profile mới theo change/emergency process;
- Rehash-on-login sau MATCH;
- Xem xét reset theo threat assessment;
- Giữ evidence và theo dõi migration.

### 25.2. Cost quá cao gây outage

Hành động:

- Dừng mở rộng rollout;
- Giới hạn concurrency/queue và traffic theo policy;
- Khôi phục binary/config đã được duyệt nếu compatibility cho phép;
- Giữ verify support cho verifier mới đã tạo;
- Tạo profile version điều chỉnh sau security/capacity review;
- Không âm thầm ghi verifier yếu hơn.

### 25.3. Malicious verifier parameters

Hành động:

- Fail closed cho record vượt bounds;
- Giới hạn request trước KDF;
- Xác định record/source và blast radius;
- Kiểm tra database integrity và migration;
- Không thử chạy KDF cost bất thường để “xác minh cho chắc”;
- Tạo finding, test regression và cập nhật alert.

### 25.4. Pepper version bị mất hoặc compromise

Đánh giá key access log, verifier cohort và khả năng dùng key cũ. Nếu key bị compromise, phối hợp incident response để rotate/re-hash hoặc reset credential theo risk. Nếu key mất, verifier phụ thuộc key đó có thể không xác minh được; cần recovery hoặc reset plan. Không fallback bỏ pepper.

## 26. Những anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Sửa tham số trực tiếp tại runtime | Không tái dựng được verifier profile | Versioned profile và change approval |
| Một cost áp cho mọi KDF | So sánh sai thuật toán | Policy riêng theo KDF |
| Dùng benchmark demo làm security floor | Cấu hình thiếu cơ sở | Security standard + benchmark production-like |
| Client tự gửi cost | Attacker điều khiển tài nguyên | Server-side approved profile |
| Tin parameters từ DB | KDF DoS | Bounded parser và allowlist |
| Tự giảm cost khi overload | Downgrade security | Admission control/capacity |
| Rehash trước MATCH | Ghi verifier từ password sai | Rehash-on-login sau verify thành công |
| Ghi đè verifier không CAS | Reset password bị ghi đè | Credential version/CAS |
| Retire legacy ngay sau deploy | Account cũ mất khả năng login | Reader-first, cohort và retirement gate |
| Rollback app không kiểm tra format mới | Login outage | Compatibility test trước rollout |
| Không theo dõi profile theo instance | Config drift | Runtime inventory và alert |
| Legacy allowance không expiry | Nợ kỹ thuật vô hạn | Owner, deadline và exception review |
| Dùng raw user ID làm metric label | Cardinality/privacy risk | Aggregate metrics và restricted event store |
| Log verifier để debug | Tạo nguồn offline guessing | Synthetic fixtures và redaction |

## 27. Tình huống vận hành mẫu

| Tình huống | Quan sát | Quyết định |
| --- | --- | --- |
| Tăng Argon2id memory | p95 và RSS tăng, SLO vẫn đạt | Canary tiếp, giữ headroom và theo dõi concurrency |
| Bcrypt legacy còn nhiều | Cohort giảm chậm do dormant users | Giữ verify-only có expiry; đánh giá reset/retire |
| scrypt record yêu cầu maxmem quá lớn | Parser phát out-of-bounds | Reject trước KDF, điều tra record |
| PBKDF2 PRF không nằm allowlist | Unsupported verifier tăng | Không fallback; kiểm kê nguồn tạo record |
| Hai region tạo profile khác nhau | Config drift alert | Dừng writer sai profile và reconcile |
| Reset race với rehash | CAS conflict tăng | Reload credential state, không ghi đè |
| KMS outage | Pepper retrieval error tăng | Fail closed và xử lý dependency |
| App rollback không đọc profile mới | Compatibility test fail | Dùng reader-compatible release hoặc forward fix |
| Migration backlog đứng yên | Login legacy cohort thấp | Phân tích dormant/service accounts và deadline |
| Cost thấp bị phát hiện | Security review finding | Dừng writer, scope cohort và nâng cấp theo plan |

## 28. Bài tập tình huống kèm lời giải

### Bài 1 — Tăng cost trong production

**Đề:** Một engineer sửa cost trong environment variable để tăng bảo mật ngay lập tức. Cần bổ sung gì?

**Lời giải:** Đưa thay đổi vào profile version mới, đánh giá capacity/compatibility, phê duyệt, test parser/rollout/rollback và ghi runtime profile ID. Không thay giá trị âm thầm.

### Bài 2 — So sánh cost giữa bcrypt và Argon2id

**Đề:** bcrypt cost 12 lớn hơn Argon2id time cost 3 nên có an toàn hơn?

**Lời giải:** Không thể so trực tiếp. Tham số có semantics khác nhau. Đánh giá từng KDF theo security policy, benchmark và threat model.

### Bài 3 — Verifier có memory cost bất thường

**Đề:** Một record Argon2id khai báo memory cost vượt mức cho phép. Có nên chạy verify rồi mới báo?

**Lời giải:** Không. Reject trước cấp phát KDF, phân loại parameter-out-of-bounds và điều tra nguồn record.

### Bài 4 — Rehash ghi đè reset

**Đề:** Login bắt đầu trước password reset, sau đó ghi verifier từ password cũ. Cách ngăn?

**Lời giải:** Dùng credential version/CAS. Chỉ cập nhật nếu version chưa thay đổi; conflict thì reload, không ghi đè.

### Bài 5 — Rollback không đọc được verifier mới

**Đề:** Binary cũ không hỗ trợ format mới. Rollback ngay có an toàn?

**Lời giải:** Không. Cần reader-compatible build trước khi bật writer mới; nếu đã phát hành, dừng writer và forward-fix hoặc dùng binary có khả năng đọc cả hai format.

### Bài 6 — Legacy account không đăng nhập

**Đề:** Account dormant giữ bcrypt legacy. Có thể tính là migrated?

**Lời giải:** Không. Phải tách dormant cohort, ghi denominator, expiry và quyết định reset/retire theo policy.

### Bài 7 — Overload sau tăng memory

**Đề:** KDF queue tăng mạnh sau nâng memory cost. Có nên tự hạ memory?

**Lời giải:** Không. Giới hạn concurrency, queue và admission; đánh giá capacity, sau đó đề xuất profile mới qua security review nếu cần.

### Bài 8 — Profile drift

**Đề:** Một pod tạo verifier với profile ID không tồn tại trong registry. Xử lý?

**Lời giải:** Chặn writer hoặc cô lập pod theo runbook, xác định config/image digest, kiểm tra cohort verifier đã tạo và reconcile registry.

### Bài 9 — Pepper key rotation

**Đề:** Key version cũ sắp bị thu hồi nhưng còn verifier phụ thuộc. Bước tiếp theo?

**Lời giải:** Kiểm kê cohort, xác định rehash-on-login hoặc reset plan, theo dõi migration và chỉ thu hồi khi đủ điều kiện được duyệt.

### Bài 10 — Migration metric báo 100%

**Đề:** Dashboard báo 100% rehash nhưng database snapshot còn nhiều record unknown. Tin dashboard?

**Lời giải:** Không. Reconcile denominator, replica completeness, unknown/missing/corrupt states và snapshot time; sửa metric semantics.

### Bài 11 — Library upgrade đổi input semantics

**Đề:** Thư viện mới thay đổi xử lý password dài hơn giới hạn bcrypt. Cần làm gì?

**Lời giải:** Kiểm tra release notes, test vectors và verifier compatibility; không thay đổi truncation/normalization âm thầm. Xây migration hoặc reset plan rõ.

### Bài 12 — Parser error bị tính là password sai

**Đề:** Dashboard mismatch tăng sau khi migration tạo format mới. Nguyên nhân có thể?

**Lời giải:** Có thể parser không hiểu format. Tách invalid verifier/unsupported profile khỏi mismatch, kiểm tra reader compatibility và deployment.

### Bài 13 — Feature flag nhập cost tùy ý

**Đề:** Operator có thể nhập số memory/time trực tiếp trên dashboard. Rủi ro?

**Lời giải:** Thay bằng lựa chọn profile ID đã duyệt. Mọi profile mới cần review, versioning và bounds.

### Bài 14 — Verifier yếu được tạo trong một khoảng thời gian

**Đề:** Phát hiện một release tạo verifier cost thấp. Cần xác định những gì?

**Lời giải:** Scope theo build/time/profile, dừng writer, inventory cohort, đánh giá risk, rehash sau MATCH và reset theo threat assessment. Giữ evidence và post-incident review.

### Bài 15 — Không có rollback plan

**Đề:** Change request chỉ ghi deploy steps, không ghi rollback. Có thể phê duyệt?

**Lời giải:** Chưa đủ. Bổ sung reader compatibility, stop condition, binary/config rollback, verifier format behavior và forward-fix option.

## 29. Checklist quản lý tham số

- [ ] Có owner và policy cho password KDF parameters.
- [ ] Có current profile ID/version bất biến.
- [ ] Có security floor và danh sách legacy verify-only được duyệt.
- [ ] Mỗi KDF có parameter schema và semantics riêng.
- [ ] Library/runtime version được pin và inventory.
- [ ] Salt được tạo ngẫu nhiên độc lập; pepper được quản lý riêng nếu áp dụng.
- [ ] Parser giới hạn verifier length, algorithm, version, cost và parameter combination.
- [ ] Có overflow/memory bound tests.
- [ ] Có benchmark/capacity evidence cho profile ứng viên.
- [ ] Có p95/p99, concurrency, peak RAM, queue và overload analysis.
- [ ] Change request ghi security, compatibility, performance, rollout và rollback.
- [ ] Có security/service/SRE approvals theo risk.
- [ ] Reader-compatible build được triển khai trước writer mới.
- [ ] Canary và stop conditions được xác định.
- [ ] Verifier mới chỉ được tạo theo current approved profile.
- [ ] Legacy chỉ được verify theo allowlist và có expiry.
- [ ] Rehash chỉ sau password MATCH.
- [ ] Rehash write dùng CAS/credential version.
- [ ] Không ghi đè password reset/change đồng thời.
- [ ] Rollback không tạo verifier yếu hơn hoặc mất khả năng đọc format mới.
- [ ] Runtime config drift được phát hiện.
- [ ] Metrics không dùng raw account ID/IP/request ID làm label.
- [ ] Migration dashboard có denominator, snapshot time và unknown cohort.
- [ ] Dormant accounts và exception có quyết định/owner/deadline.
- [ ] Có runbook cho bad cost, overload, parser attack và pepper incident.
- [ ] Evidence register giữ profile, benchmark, approval, deployment, migration và retirement records.
- [ ] Profile được review định kỳ và khi threat/library/hardware thay đổi.

## 30. Tiêu chí hoàn thành

Bạn có thể giải thích từng tham số của KDF đang dùng, xác định profile hiện hành và legacy, chứng minh parser chỉ chấp nhận cấu hình đã duyệt, và triển khai thay đổi qua quy trình có approval, test, canary và rollback. Bạn cũng có thể nâng cấp verifier sau khi password xác minh thành công, tránh ghi đè password reset đồng thời, theo dõi migration bằng denominator rõ ràng và retire profile cũ theo tiêu chí có thời hạn. Mọi quyết định đều có owner, version và evidence để có thể tái kiểm tra.

### Tài liệu tham khảo

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): thuật toán Argon2 và tham số.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): tham số và yêu cầu scrypt.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2 và password-based cryptography.
- [PHC string format reference](https://github.com/P-H-C/phc-string-format): format tự mô tả password hash (tham khảo implementation và ecosystem).
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn KDF, salt, pepper, work factor và migration.
- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html): hướng dẫn verifier và quản lý authenticator.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý key/secret và rotation.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metric và monitoring cho vận hành profile.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): metrics, logs và traces.
