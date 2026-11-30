# Yêu cầu lưu trữ credential: kiểm soát và bằng chứng tuân thủ cho password storage

## 1. Vì sao lưu trữ credential cần bằng chứng?

Password storage là một kiểm soát bảo mật cốt lõi. Nếu cơ sở dữ liệu bị sao chép, backup bị lộ hoặc tài khoản quản trị bị chiếm, attacker có thể mang password verifier ra ngoài và dò đoán ngoại tuyến. Nếu hệ thống lưu password dạng rõ hoặc dùng hash nhanh như SHA-256 đơn lẻ, việc lấy credential có thể dẫn đến chiếm tài khoản trên nhiều dịch vụ.

Một tổ chức cần chứng minh được ba điều:

1. **Thiết kế đúng:** chính sách và kiến trúc xác định cách bảo vệ credential, thuật toán, salt, pepper, quyền truy cập và vòng đời.
2. **Triển khai đúng:** ứng dụng, database, secret manager, backup và pipeline thực hiện đúng thiết kế đã duyệt.
3. **Vận hành liên tục:** kiểm thử, giám sát, quản lý thay đổi, xử lý ngoại lệ và ứng phó sự cố được thực hiện có bằng chứng.

Bài **“Yêu cầu lưu trữ credential”** thuộc chương **Tuân thủ và bằng chứng** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, đồng thời phân biệt password hashing với mã hóa thông thường. Vì vậy, nội dung dưới đây ưu tiên password verifier và mở rộng sang pepper, reset token, API key, session secret khi chúng cùng nằm trong phạm vi kiểm soát credential.

> **Nguyên tắc:** Bằng chứng phải chứng minh được kiểm soát đang hoạt động tại đúng hệ thống, đúng thời điểm và đúng phạm vi. Một policy được ký duyệt không chứng minh production đã triển khai; một ảnh chụp cấu hình không chứng minh kiểm soát vẫn hoạt động liên tục.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định credential nào được lưu, xử lý hoặc truyền trong hệ thống.
2. Chuyển yêu cầu bảo vệ password storage thành mục tiêu kiểm soát có thể kiểm tra.
3. Chứng minh password được xử lý bằng password KDF phù hợp, salt độc lập và tham số được quản lý.
4. Thu thập bằng chứng cho pepper, secret management, quyền truy cập, logging, backup và retention.
5. Xác minh thuật toán, cost, format và luồng rehash mà không xuất password verifier thật.
6. Lập evidence register có owner, thời điểm, nguồn, phạm vi, hash integrity và reviewer.
7. Phân biệt bằng chứng thiết kế, bằng chứng cấu hình, bằng chứng vận hành và bằng chứng kiểm thử.
8. Xử lý ngoại lệ, finding, remediation và bằng chứng đóng finding.
9. Ánh xạ kiểm soát với framework phù hợp mà không tuyên bố tuân thủ quá phạm vi.
10. Chuẩn bị một gói bằng chứng có thể tái kiểm tra cho auditor hoặc security assessor.

## 2. Credential và phạm vi dữ liệu cần kiểm soát

Credential là thông tin được dùng để xác thực một người dùng, workload hoặc dịch vụ. Không phải credential nào cũng được lưu theo cùng một cách.

| Loại | Ví dụ | Cách bảo vệ khi lưu |
| --- | --- | --- |
| Password | Mật khẩu người dùng | Không lưu plaintext; lưu verifier từ password KDF |
| Password verifier | PHC string, modular crypt string hoặc format tương đương | Giới hạn quyền đọc; coi là dữ liệu nhạy cảm có thể bị dò ngoại tuyến |
| Salt | Salt gắn với verifier | Lưu cùng verifier; không cần giữ bí mật; phải độc lập giữa credential |
| Pepper | Secret bổ sung cho password verification | Lưu tách khỏi database verifier, thường trong KMS/HSM/secret manager |
| Password reset token | Token một lần để đặt lại mật khẩu | Lưu dạng hash/token verifier có thời hạn; chỉ chấp nhận một lần |
| MFA seed/recovery code | TOTP seed, recovery code | Seed cần mã hóa bằng key quản lý riêng; recovery code nên lưu verifier/hash phù hợp |
| API/service key | Secret cho machine identity | Không lưu plaintext nếu không cần; dùng secret manager, hash hoặc envelope encryption theo khả năng xác minh |
| Session/refresh token | Bearer credential | Hạn chế thời hạn, lưu verifier/hash nếu cần tra cứu và revoke |
| Private key | Khóa ký hoặc khóa client | KMS/HSM hoặc cơ chế bảo vệ key chuyên dụng |

Trong bài này, **password verifier** là trọng tâm. Khi mở rộng phạm vi sang API key, token hoặc MFA seed, cần ghi rõ cơ chế bảo vệ riêng; không áp dụng password KDF cho mọi loại secret.

### 2.1. Lập data inventory

Inventory cần trả lời:

- Credential được tạo ở đâu?
- Component nào nhận password plaintext?
- Component nào thực hiện KDF và xác minh?
- Verifier được lưu ở database/table/collection nào?
- Replica, cache, search index, data warehouse hoặc analytics có bản sao không?
- Backup, snapshot, export và support bundle có chứa verifier không?
- Pepper/key material nằm ở đâu?
- Ai và workload nào có quyền đọc/ghi?
- Khi account bị xóa hoặc reset password, dữ liệu cũ được xử lý thế nào?

Không ghi giá trị password, verifier hoặc pepper vào inventory. Chỉ ghi loại dữ liệu, vị trí, owner, classification, retention và control reference.

### 2.2. Data flow và trust boundary

```mermaid
flowchart LR
    A["Client password"] -->|TLS| B["Auth API"]
    B --> C["Password KDF"]
    C --> D["Verifier + salt + parameters"]
    D --> E[("Credential database")]
    B --> F["Pepper service / KMS"]
    F --> C
    E --> G["Backup / replica"]
    H["Audit / metrics"] -. "Outcome only" .-> I["Monitoring platform"]
    B -. "No password/verifier" .-> H
```

Sơ đồ là ví dụ kiến trúc. Hệ thống thực tế có thể khác, nhưng cần thể hiện rõ password plaintext chỉ đi qua những component cần thiết, verifier được lưu ở đâu và pepper được tách khỏi database.

## 3. Mục tiêu kiểm soát cho password storage

Yêu cầu tuân thủ nên được viết thành mục tiêu có thể xác minh thay vì câu chung như “mật khẩu được mã hóa an toàn”.

| ID | Mục tiêu kiểm soát | Câu hỏi kiểm tra |
| --- | --- | --- |
| PS-01 | Password plaintext không được lưu lâu dài | Có plaintext trong DB, log, cache, backup hoặc export không? |
| PS-02 | Password verifier được tạo bằng password KDF phù hợp | Có dùng Argon2id, bcrypt, scrypt hoặc PBKDF2 theo policy không? |
| PS-03 | Mỗi verifier có salt độc lập | Salt có được sinh từ CSPRNG và lưu cùng verifier không? |
| PS-04 | Work factor được quản lý | Cost có được duyệt, benchmark và kiểm tra giới hạn không? |
| PS-05 | Pepper được bảo vệ tách biệt nếu áp dụng | Pepper có nằm ngoài database và có access policy không? |
| PS-06 | Verifier format có algorithm agility | Có nhận diện algorithm/version/parameters để nâng cấp không? |
| PS-07 | Luồng verify fail closed | Dependency/parser error có thể bị hiểu nhầm thành password match không? |
| PS-08 | Credential access theo least privilege | Chỉ workload/role cần thiết mới đọc được verifier hoặc key? |
| PS-09 | Credential không bị lộ qua telemetry | Log, trace, metrics và crash dump có chứa secret không? |
| PS-10 | Backup và recovery bảo vệ credential | Backup có mã hóa, access control, retention và restore test không? |
| PS-11 | Credential lifecycle có kiểm soát | Reset, revoke, rotation, deletion và rehash có audit trail không? |
| PS-12 | Kiểm thử và giám sát được thực hiện | Có test result, alert, review và remediation evidence không? |

Các mục tiêu này có thể được điều chỉnh theo risk assessment và phạm vi hệ thống. Không phải mọi loại credential đều dùng cùng một cơ chế.

## 4. Password hashing và mã hóa là hai kiểm soát khác nhau

Password hashing là phép biến đổi một chiều được thiết kế để xác minh password mà không cần khôi phục plaintext. Encryption là phép biến đổi có thể đảo ngược bằng key phù hợp.

| Cơ chế | Có thể khôi phục password? | Dùng cho |
| --- | --- | --- |
| Password KDF | Không | Lưu password verifier |
| General-purpose hash nhanh | Không, nhưng quá nhanh cho password storage | Checksum/integrity, không dùng đơn lẻ làm password verifier |
| Symmetric encryption | Có key thì giải mã được | Secret cần sử dụng lại, ví dụ MFA seed hoặc service credential |
| Public-key encryption | Có private key thì giải mã được | Trao đổi dữ liệu/secret theo kiến trúc phù hợp |

Mã hóa database hoặc disk là defense in depth. Nếu attacker lấy được database trong lúc ứng dụng có thể giải mã, encryption at rest không thay thế password KDF.

### 4.1. Bằng chứng cần có

- Thiết kế xác định password verifier được tạo bằng KDF;
- Code/config chỉ rõ thư viện và algorithm profile;
- Test xác nhận password đúng verify thành công, password sai bị từ chối;
- Database schema không có cột plaintext password;
- Log/trace test không ghi password hoặc verifier;
- Backup/export được đưa vào data inventory và access review.

Không chứng minh password storage bằng một dòng policy “AES-256 enabled”. Cần chứng minh password được xử lý bằng password KDF trước khi lưu.

## 5. Yêu cầu về thuật toán password KDF

Chọn thuật toán theo policy bảo mật, nền tảng triển khai, khả năng vận hành và threat model.

| KDF | Thuộc tính | Evidence cần kiểm tra |
| --- | --- | --- |
| Argon2id | Memory-hard, kết hợp khả năng chống tấn công side-channel phù hợp | Variant, version, memory/time/parallelism, library version |
| bcrypt | KDF lâu đời, cost điều chỉnh được, có giới hạn input truyền thống | Cost, prefix/version, input length semantics, implementation |
| scrypt | Memory-hard, có tham số CPU/RAM | N/r/p, memory bound, implementation |
| PBKDF2 | KDF dựa trên PRF/HMAC, được hỗ trợ rộng | PRF, iterations, output length, crypto provider |

Ưu tiên Argon2id khi nền tảng và policy cho phép. bcrypt, scrypt hoặc PBKDF2 có thể phù hợp trong bối cảnh tương thích hoặc yêu cầu cụ thể. Việc chọn thuật toán cần được ghi trong security standard và risk acceptance.

### 5.1. Không dùng hash nhanh làm password verifier

SHA-256, SHA-1 hoặc MD5 đơn lẻ không phải password KDF phù hợp. Những thuật toán này được tối ưu cho tốc độ, khiến attacker thử số lượng lớn password candidate khi có verifier dump.

Evidence có thể gồm:

- Approved cryptographic standard;
- Danh sách package/library được phép;
- Code search hoặc static analysis có phạm vi;
- Test cấu hình thuật toán;
- Dependency inventory/SBOM;
- Change review khi thuật toán hoặc library version thay đổi.

### 5.2. Work factor không có một con số chung cho mọi hệ thống

Cost phải được hiệu chỉnh theo môi trường production và policy hiện hành. Evidence cần ghi:

- Giá trị tham số đang triển khai;
- Nguồn policy/standard đã duyệt;
- Benchmark trên phần cứng/runtime tương ứng;
- Latency p50/p95/p99 và capacity impact;
- Thời điểm review gần nhất;
- Kế hoạch nâng cost khi phần cứng thay đổi.

Không dùng giá trị benchmark demo làm chuẩn bảo mật. Không hạ cost tự động để xử lý tải bất thường.

### 5.3. Giới hạn tham số từ verifier

Verifier lưu algorithm và parameters để có thể verify lại. Tuy nhiên, nếu parser chấp nhận cost tùy ý từ database, record bị sửa có thể khiến login gây cấp phát RAM/CPU quá lớn.

Evidence cần cho thấy:

- Algorithm/version nằm trong allowlist;
- Parameters nằm trong min/max policy;
- Verifier quá dài hoặc malformed bị reject;
- Unsupported format không fallback sang thuật toán yếu;
- Parser errors được phân loại riêng và có monitoring;
- KDF concurrency/queue có giới hạn.

## 6. Salt: bằng chứng về tính độc lập

Salt là giá trị ngẫu nhiên riêng cho mỗi password verifier. Salt được lưu cùng verifier và không cần bí mật.

Kiểm soát cần chứng minh:

- Salt được tạo bằng cryptographically secure random generator;
- Mỗi lần tạo verifier có salt độc lập;
- Salt không dùng lại cố định cho toàn bộ account;
- Salt được lưu cùng verifier hoặc trong format chuẩn;
- Salt không được dùng làm pepper;
- Migration không vô tình gán cùng một salt cho nhiều credential.

### 6.1. Bằng chứng phù hợp

- Code/config cho thấy dùng CSPRNG hoặc thư viện KDF tự sinh salt;
- Unit test kiểm tra salt khác nhau giữa các lần hash cùng password;
- Test vector kiểm tra verify đọc salt từ encoded verifier;
- Design document giải thích salt không phải secret;
- Code review và release commit cho phần enrollment/reset.

Không cần cung cấp danh sách salt production cho auditor. Có thể chứng minh bằng code, test fixture tổng hợp và truy vấn kiểm kê đã loại bỏ giá trị.

### 6.2. Salt và uniqueness test

```python
def test_same_password_gets_independent_salts(hasher):
    password = "synthetic-password-for-test"
    first = hasher.hash(password)
    second = hasher.hash(password)

    assert parse_verifier(first).salt != parse_verifier(second).salt
    assert hasher.verify(first, password)
    assert hasher.verify(second, password)
```

`parse_verifier` là adapter giả định theo format của thư viện; test thực tế cần dùng parser/metadata API được hỗ trợ. Không dùng password thật hoặc verifier production trong test output.

## 7. Pepper và quản lý key

Pepper là secret bổ sung được dùng trong password verification. Khác salt, pepper phải được giữ bí mật và lưu tách khỏi database verifier.

Nếu tổ chức sử dụng pepper, cần chứng minh:

- Pepper được lưu trong KMS/HSM/secret manager được phê duyệt;
- Database backup không chứa pepper;
- Chỉ workload cần thiết có quyền gọi key/secret;
- Key access được audit;
- Có versioning và rotation/recovery plan;
- Ứng dụng không fallback sang verify không pepper khi KMS lỗi;
- Pepper không xuất hiện trong source, config plaintext, log hoặc crash dump.

### 7.1. Key inventory

| Trường | Nội dung ví dụ |
| --- | --- |
| Key/secret reference | `password-pepper-prod-v3` |
| Purpose | Password verifier pepper |
| Owner | Identity platform |
| Storage | Managed KMS/HSM |
| Consumers | Auth service production identity |
| Access model | Least privilege, workload identity |
| Rotation policy | Theo key-management standard |
| Recovery | Quy trình được phê duyệt và kiểm thử |
| Audit | KMS access logs và periodic review |

Reference trên là tên giả. Evidence không được chứa key material hoặc secret value.

### 7.2. Pepper rotation

Rotation có thể cần version marker hoặc chiến lược migration. Cần xác định:

- Verifier record liên kết pepper version bằng cách nào;
- Cách đọc key version cũ trong thời gian chuyển đổi;
- Điều kiện rehash sau khi password MATCH;
- Cách xử lý account dormant không đăng nhập;
- Thời điểm thu hồi key cũ;
- Khả năng khôi phục nếu migration lỗi.

Không xóa pepper cũ trước khi xác định mọi verifier phụ thuộc key đó đã được migrate hoặc có kế hoạch reset credential được phê duyệt.

### 7.3. KMS outage

Nếu pepper provider không khả dụng, verification phải fail closed. Bằng chứng gồm:

- Integration test giả lập KMS timeout;
- Log/event chỉ ghi outcome dependency error, không ghi secret;
- Alert và runbook;
- Không có code path fallback bỏ pepper;
- Recovery test sau khi KMS hoạt động trở lại.

## 8. Verifier format và algorithm agility

Một verifier format tốt cần giữ đủ metadata để xác minh và nâng cấp:

- Algorithm identifier;
- Variant/version;
- Cost parameters;
- Salt;
- Derived verifier output;
- Pepper/key version nếu kiến trúc cần.

Ví dụ format PHC có cấu trúc thể hiện algorithm và parameters. Evidence có thể dùng synthetic verifier để minh họa parser; không cần export record thật.

### 8.1. Algorithm agility

Ứng dụng cần biết verifier nào được tạo bằng Argon2id, bcrypt, scrypt hoặc PBKDF2 và parameters tương ứng. Khi policy thay đổi, hệ thống có thể:

- Verify verifier cũ theo compatibility policy;
- Sau khi password MATCH, tạo verifier mới theo profile hiện hành;
- Ghi lại kết quả rehash/migration;
- Không thay verifier nếu password MISMATCH;
- Không fallback sang KDF yếu khi parser hoặc dependency lỗi.

### 8.2. Bằng chứng migration

- Policy xác định current profile và legacy profile;
- Test fixture cho từng format được hỗ trợ;
- Test positive/negative cho password đúng/sai;
- Test rehash chỉ sau MATCH;
- Test concurrency/CAS khi reset password xảy ra đồng thời;
- Metric cho số verifier theo algorithm/cost bucket;
- Báo cáo migration có cohort, denominator và thời điểm snapshot.

Không bắt buộc bulk rehash bằng cách khôi phục plaintext. Rehash-on-login thường là cách chuyển verifier khi người dùng cung cấp password đúng.

## 9. Password lifecycle và luồng reset

Credential storage không chỉ là bước đăng ký. Cần kiểm soát toàn bộ vòng đời:

1. Enrollment/password creation;
2. Login/verification;
3. Rehash hoặc algorithm migration;
4. Password change;
5. Password reset/recovery;
6. Account disable/suspend;
7. Credential revocation;
8. Account deletion và retention.

### 9.1. Enrollment

Evidence:

- Flow diagram;
- Input validation/encoding policy;
- KDF profile được chọn;
- Salt generation;
- Database write path;
- Test xác nhận không lưu plaintext;
- Review code/config và release reference.

### 9.2. Login

Evidence:

- Positive/negative verification tests;
- Constant-time comparison do library/API cung cấp khi phù hợp;
- Generic public error response;
- Rate-limit and abuse control;
- No session issued on mismatch;
- No rehash/write on mismatch;
- Failure outcome monitoring.

### 9.3. Password reset

Evidence:

- Reset token có entropy phù hợp và thời hạn;
- Token không được log;
- Token chỉ sử dụng một lần;
- Reset flow xác minh quyền sở hữu kênh recovery;
- Password mới đi qua cùng policy/KDF;
- Session cũ bị revoke theo policy;
- Audit event ghi reset result mà không chứa secret.

### 9.4. Password change

Kiểm tra session re-authentication hoặc step-up theo risk, CSRF protection, password policy và thông báo thay đổi. Không log password cũ/mới trong audit event.

## 10. Access control cho credential store

Password verifier vẫn là dữ liệu nhạy cảm. Nếu attacker lấy được verifier, họ có thể dò đoán ngoại tuyến. Vì vậy, access control là lớp bảo vệ quan trọng.

### 10.1. Phân tách quyền

| Principal | Quyền tối thiểu có thể cần |
| --- | --- |
| Auth service | Đọc verifier theo account; cập nhật verifier khi enrollment/reset/rehash |
| User-facing application | Gọi auth API; không truy vấn trực tiếp credential table |
| DBA | Quản trị DB theo nhiệm vụ; truy cập nội dung credential có kiểm soát |
| Support | Không có quyền đọc verifier hoặc pepper |
| Analytics | Không nhận verifier; dùng aggregate hoặc pseudonymized data |
| Backup service | Tạo/restore backup theo role riêng; không có quyền dùng pepper |
| Security auditor | Evidence đã redaction; truy cập dữ liệu chi tiết chỉ khi được phê duyệt |

### 10.2. Database controls

- RBAC/ABAC và service identity;
- Network segmentation/private endpoint;
- Encryption in transit và at rest;
- Audit query/export/privileged access;
- Separation of duties cho admin;
- Periodic access review;
- Break-glass access có approval và post-review;
- Query/export limit hoặc alert cho bulk read bất thường.

### 10.3. Bằng chứng quyền truy cập

- Database role matrix;
- IAM policy đã redaction;
- Access review có reviewer/date;
- KMS policy và access log;
- Privileged session/audit log;
- Ticket phê duyệt break-glass;
- Evidence thu hồi quyền khi nhân sự đổi vai trò/nghỉ việc.

Không đưa credential table dump vào evidence pack để chứng minh access control.

## 11. Encryption at rest và bảo vệ đường truyền

Password KDF bảo vệ password verifier khi database bị lấy. Encryption at rest bảo vệ storage media, snapshot hoặc backup trong những threat scenario khác. Hai lớp này bổ sung cho nhau.

Kiểm soát cần có:

- TLS cho client-to-service và service-to-service;
- Database/storage encryption theo architecture;
- Backup encryption;
- Key management tách biệt khỏi dữ liệu được mã hóa;
- Key access audit;
- Rotation và recovery procedure;
- Không đưa key vào image, source hoặc deployment manifest plaintext.

### 11.1. Evidence

- TLS policy/configuration;
- Certificate inventory/expiry monitoring;
- Database encryption configuration;
- KMS key policy;
- Backup encryption settings;
- Key rotation records;
- Restore test evidence.

Ảnh chụp “encryption enabled” không chứng minh key access được giới hạn, backup đã mã hóa hoặc ứng dụng không lưu plaintext password.

## 12. Logging, monitoring và audit trail

Logs cần chứng minh sự kiện đã xảy ra mà không tạo thêm nơi lưu credential.

### 12.1. Những gì có thể ghi

- Login success/failure outcome;
- Rate-limit/challenge decision;
- Password reset/change event;
- Rehash/migration outcome;
- Privileged credential store access;
- KMS/secret access metadata;
- Policy/configuration change;
- Security test result;
- Incident and remediation reference.

### 12.2. Những gì không được ghi

- Password plaintext;
- Password verifier/PHC string;
- Pepper hoặc key material;
- Reset token, session cookie, refresh token;
- Authorization header/API secret;
- MFA seed hoặc recovery code;
- Raw request body chứa credential.

### 12.3. Log control evidence

- Logging standard;
- Field allowlist/redaction rule;
- Test gửi credential giả và xác minh log không chứa secret;
- SIEM alert;
- Access control và retention config;
- Audit trail cho log export/deletion;
- Incident evidence nếu phát hiện secret leakage.

### 12.4. Metrics và cardinality

Metrics không nên có username, email, account ID, raw IP, request ID hoặc token làm label. Dùng outcome/algorithm/service/region có tập giá trị hữu hạn. Correlation theo principal pseudonym thuộc event store có kiểm soát.

## 13. Backup, replication và recovery

Credential verifier thường được sao lưu cùng dữ liệu account. Nếu backup bị lộ, attacker có thể thực hiện offline guessing. Vì vậy, backup cần cùng mức phân loại hoặc cao hơn tùy threat model.

### 13.1. Backup controls

- Backup encryption;
- Key tách khỏi backup data;
- Access control và approval cho restore/export;
- Immutable/offline copy khi phù hợp;
- Retention và deletion schedule;
- Audit backup access;
- Restore test định kỳ;
- Backup scope bao gồm replica/snapshot/export;
- Pepper/key backup/recovery theo quy trình riêng.

### 13.2. Pepper không được vô tình đi cùng database backup

Nếu pepper được lưu chung backup với verifier database, việc tách pepper khỏi database mất ý nghĩa. Cần kiểm tra backup job, environment dump, support bundle và secret export.

### 13.3. Restore test

Restore test nên xác minh:

- Database có verifier record hợp lệ;
- Auth service đọc được format hiện hành và legacy;
- KMS/pepper version cần thiết có thể truy cập theo recovery procedure;
- Password đúng verify được trong môi trường test an toàn;
- Password sai bị từ chối;
- Không có secret trong test output;
- Access và audit log hoạt động;
- Restore không vô tình đưa account/session/revocation state cũ trở lại trái policy.

Không dùng password thật của người dùng để chứng minh restore.

## 14. Retention, deletion và data minimization

Credential data phải có retention rule rõ:

- Verifier tồn tại trong thời gian account hoạt động theo policy;
- Verifier cũ được xử lý sau reset/rehash theo retention requirement;
- Reset token hết hạn hoặc đã dùng bị xóa/không còn hiệu lực;
- Backup tuân theo retention và deletion policy;
- Log/audit có retention phù hợp với nghĩa vụ pháp lý và điều tra;
- Test data không chứa credential production;
- Data export và support package được kiểm soát.

Không đặt một thời hạn chung cho mọi loại dữ liệu. Retention phải dựa trên legal basis, contract, regulatory scope, incident need và data protection policy.

### 14.1. Bằng chứng deletion

- Data retention schedule;
- Job/config xóa dữ liệu;
- Job execution result;
- Backup expiry/deletion report;
- Test chứng minh token hết hạn không còn được chấp nhận;
- Account deletion workflow evidence;
- Exception có approval và expiry.

Đối với backup immutable, deletion có thể hoàn tất theo chu kỳ retention thay vì xóa ngay từng record. Cần ghi rõ cách xử lý và giới hạn.

## 15. Kiểm thử chứng minh password storage

Một bộ test nên bao phủ thiết kế, implementation và behavior.

| Test ID | Kiểm tra | Expected result | Evidence |
| --- | --- | --- | --- |
| CRED-01 | Password plaintext không xuất hiện trong DB | Không có plaintext field/value | Schema review, synthetic test |
| CRED-02 | KDF allowlist | Chỉ algorithm/profile được duyệt | Config test |
| CRED-03 | Salt uniqueness | Hash cùng password tạo verifier khác nhau | Unit test |
| CRED-04 | Password đúng | Verify MATCH | Integration test |
| CRED-05 | Password sai | Verify MISMATCH | Negative test |
| CRED-06 | Malformed verifier | Reject/fail closed | Parser test |
| CRED-07 | Cost vượt giới hạn | Reject trước cấp phát tài nguyên lớn | Bounds test |
| CRED-08 | KMS unavailable | Dependency error, không fallback bỏ pepper | Fault-injection test |
| CRED-09 | Rehash | Chỉ sau MATCH | State transition test |
| CRED-10 | Concurrent password reset | Không ghi đè verifier mới | CAS/race test |
| CRED-11 | Logs/traces | Không chứa password/verifier/token | Redaction test |
| CRED-12 | DB access | Role không được phép bị từ chối | Access-control test |
| CRED-13 | Backup restore | Verifier và key dependency phục hồi đúng | Restore test |
| CRED-14 | Algorithm migration | Legacy verify đúng; new verifier dùng profile hiện hành | Compatibility test |
| CRED-15 | Timing/error behavior | Không lộ account existence qua response | API/timing test |
| CRED-16 | Rate limiting | Abuse bị giới hạn mà không gây lockout DoS dễ dàng | Load/security test |

### 15.1. Test không dùng dữ liệu thật

Tạo account, password và verifier tổng hợp. Nếu cần kiểm tra production, dùng canary account được phê duyệt với credential riêng, không có quyền nhạy cảm. Không xuất production verifier chỉ để làm test fixture.

### 15.2. Evidence từ test

Mỗi report nên có:

- Test ID và mục tiêu;
- Commit/build ID;
- Environment;
- Tool/framework version;
- Test data classification (synthetic);
- Expected/actual result;
- Timestamp;
- Pass/fail;
- Reviewer/owner;
- Finding và remediation link nếu fail.

Không chỉ lưu ảnh chụp màn hình màu xanh. Giữ report machine-readable và liên kết đến build/test execution.

## 16. Evidence types: thiết kế, triển khai và vận hành

| Evidence type | Ví dụ | Chứng minh điều gì | Giới hạn |
| --- | --- | --- | --- |
| Policy/standard | Password storage standard | Yêu cầu đã được định nghĩa và phê duyệt | Không chứng minh production tuân thủ |
| Architecture | Data flow, trust boundary | Component và luồng dữ liệu đã được thiết kế | Có thể không phản ánh deployment mới nhất |
| Source/config | KDF wrapper, approved profile | Implementation có cơ chế theo policy | Source không chứng minh đúng artifact đang chạy |
| Build artifact | Image digest, SBOM, signature | Artifact cụ thể và dependency inventory | Không tự chứng minh behavior an toàn |
| Runtime config | Deployed config snapshot | Setting tại thời điểm thu thập | Có thể thay đổi sau đó |
| Test report | Unit/integration/security tests | Hành vi đã được kiểm tra trong scope | Test coverage có giới hạn |
| Access evidence | IAM/DB/KMS audit | Ai có quyền hoặc đã truy cập | Cần xác định retention và completeness |
| Operational record | Alert, review, rotation log | Kiểm soát được vận hành | Cần chứng minh không bị bỏ sót |
| Incident record | Finding, containment, remediation | Sự cố được xử lý | Không thay thế kiểm soát phòng ngừa |
| Independent assessment | Audit/penetration test | Đánh giá độc lập trong scope | Chỉ có giá trị với scope và thời điểm được nêu |

Một control thường cần nhiều loại evidence. Ví dụ, “pepper được bảo vệ” cần architecture, KMS policy, workload identity, access logs, rotation test và outage test.

## 17. Evidence register

Evidence register là danh mục để truy xuất bằng chứng và biết bằng chứng có còn hiệu lực không.

### 17.1. Các trường nên có

| Field | Ý nghĩa |
| --- | --- |
| Evidence ID | Mã định danh duy nhất |
| Control ID | Mục tiêu kiểm soát được hỗ trợ |
| Title | Tên bằng chứng |
| Scope | Service/environment/region |
| Source | Hệ thống hoặc repository gốc |
| Owner | Người/team chịu trách nhiệm |
| Collected at | Thời điểm thu thập UTC |
| Period covered | Khoảng thời gian bằng chứng đại diện |
| Artifact reference | Link tới evidence store |
| Integrity digest | SHA-256 hoặc integrity metadata của artifact |
| Classification | Internal/confidential/restricted |
| Redaction | Các trường đã loại bỏ |
| Reviewer | Người kiểm tra tính đầy đủ |
| Valid until/review date | Ngày cần thu thập hoặc review lại |
| Result | Pass/fail/partial/not applicable |
| Finding reference | Ticket/exception nếu có |

### 17.2. Ví dụ register

| Evidence ID | Control | Bằng chứng | Scope | Kết quả |
| --- | --- | --- | --- | --- |
| EV-PS-001 | PS-01 | Schema review + synthetic enrollment test | auth-prod | Pass |
| EV-PS-002 | PS-02 | Approved KDF profile + deployed library inventory | auth-prod | Pass |
| EV-PS-003 | PS-03 | Salt uniqueness test report | auth-service | Pass |
| EV-PS-004 | PS-05 | Redacted KMS policy + access review | pepper-prod | Pass |
| EV-PS-005 | PS-08 | DB/IAM role matrix + quarterly review | credential-db | Pass |
| EV-PS-006 | PS-09 | Log redaction integration test | auth-platform | Pass |
| EV-PS-007 | PS-10 | Encrypted backup config + restore report | credential-db | Pass |

Các ID và kết quả trên chỉ là ví dụ. Không dùng chúng làm bằng chứng thực tế cho hệ thống.

### 17.3. Evidence freshness

Evidence cần gắn với thời điểm và version:

- Policy có version/effective date;
- Code/config có commit;
- Artifact có digest;
- Runtime snapshot có timestamp;
- Access review có period;
- Test report có build ID;
- Key rotation có event ID;
- Backup restore có ngày thực hiện.

Evidence cũ có thể hữu ích cho lịch sử nhưng không chứng minh trạng thái hiện tại. Đặt review frequency theo risk và tốc độ thay đổi.

## 18. Thu thập evidence an toàn

Evidence collection có thể tạo ra một bản sao mới của dữ liệu nhạy cảm. Vì vậy, quá trình thu thập cũng phải được kiểm soát.

### 18.1. Trước khi thu thập

1. Xác định control ID và câu hỏi audit;
2. Xác định environment/scope/time period;
3. Chọn nguồn authoritative;
4. Kiểm tra evidence có chứa secret/PII không;
5. Chọn phương pháp redaction;
6. Xác định người được quyền thu thập/review;
7. Tạo evidence ID và ticket/change reference.

### 18.2. Trong khi thu thập

- Ưu tiên export cấu hình đã redaction hoặc report từ hệ thống gốc;
- Dùng synthetic record thay cho credential thật;
- Không copy database dump;
- Không paste secret vào ticket/chat/email;
- Không chụp màn hình có token, password, verifier hoặc key;
- Ghi timestamp, tool version và query/filter;
- Giữ nguyên bản gốc trong hệ thống có kiểm soát nếu cần chain of custody.

### 18.3. Sau khi thu thập

- Tính integrity digest cho artifact;
- Lưu trong evidence repository có access control;
- Gắn classification và retention;
- Review nội dung redaction;
- Ghi reviewer và collection metadata;
- Theo dõi link/ticket và ngày hết hiệu lực;
- Xóa working copy theo procedure.

### 18.4. Evidence integrity

Checksum giúp phát hiện file thay đổi so với digest đã ghi. Nếu cần chain of custody mạnh hơn, dùng signed manifest hoặc evidence platform có audit log bất biến. Checksum không chứng minh nội dung ban đầu là đúng hoặc nguồn tạo file là đáng tin cậy.

## 19. Ví dụ gói evidence cho password storage

Một gói evidence hợp lý có thể được tổ chức như sau:

```text
credential-storage-evidence/
  index.md
  control-matrix.csv
  scope/
    system-boundary.md
    data-inventory.csv
    data-flow.mmd
  policy/
    password-storage-standard.pdf
    key-management-standard.pdf
    retention-standard.pdf
  design/
    password-verifier-architecture.pdf
    threat-model.pdf
  implementation/
    approved-kdf-profile-redacted.yml
    source-commit-reference.txt
    runtime-image-digest.txt
    sbom.cdx.json
  testing/
    kdf-positive-negative-tests.xml
    salt-uniqueness-test.xml
    malformed-verifier-test.xml
    pepper-outage-test.xml
    log-redaction-test.xml
  operations/
    access-review-redacted.pdf
    kms-access-review.pdf
    backup-restore-report.pdf
    rotation-record.pdf
    monitoring-dashboard-export.pdf
  exceptions/
    approved-exceptions.csv
  manifest/
    evidence-manifest.json
```

Tên file chỉ mang tính gợi ý. Không đưa database dump, password list, PHC string thật, pepper, private key hoặc token vào gói này.

## 20. Control matrix và ví dụ mapping

Một control matrix nối requirement, implementation và evidence.

| Control | Yêu cầu | Implementation evidence | Operating evidence | Test |
| --- | --- | --- | --- | --- |
| PS-01 | Không lưu password plaintext | Schema/code review | Data scan có kiểm soát | Synthetic enrollment |
| PS-02 | Dùng password KDF phù hợp | Approved profile/library | Runtime artifact/SBOM | Verify tests |
| PS-03 | Salt độc lập | KDF API/config | Không cần export salt production | Salt uniqueness |
| PS-04 | Cost theo policy | Parameter standard | Config snapshot/benchmark | Bounds/performance |
| PS-05 | Pepper tách biệt | Architecture/KMS policy | KMS access/rotation log | KMS outage test |
| PS-06 | Algorithm agility | Verifier format design | Legacy/current inventory | Compatibility/rehash |
| PS-07 | Fail closed | Error handling design | Error metrics/alerts | Malformed/KMS tests |
| PS-08 | Least privilege | IAM/DB role design | Access review/audit | Unauthorized access test |
| PS-09 | Không lộ secret | Logging standard | SIEM/config review | Redaction test |
| PS-10 | Backup/recovery | Backup design | Backup and restore records | Restore test |
| PS-11 | Lifecycle | Reset/revoke design | Audit events | Reset/revoke tests |
| PS-12 | Continuous assurance | Test/monitor plan | Review/alert/exception records | Control effectiveness review |

### 20.1. Mapping sang framework

Framework có phạm vi, phiên bản, applicability và cách diễn giải riêng. Bảng sau chỉ là crosswalk định hướng để bắt đầu lập control matrix; không phải tuyên bố rằng một control kỹ thuật tự động đáp ứng toàn bộ framework.

| Framework/reference | Chủ đề liên quan | Cách dùng trong assessment |
| --- | --- | --- |
| NIST SP 800-63B-4 | Password verifier, authenticator management và xác thực số | Đối chiếu yêu cầu password verifier với phiên bản áp dụng |
| NIST SP 800-53 Rev. 5 | IA-5 Authenticator Management, SC-13 Cryptographic Protection, AC-6 Least Privilege, AU controls | Map control objective, tailor theo system security plan |
| ISO/IEC 27001:2022 Annex A | 5.17 Authentication information; 8.24 Use of cryptography; 8.15 Logging; 8.16 Monitoring | Đối chiếu SoA, risk treatment và procedure nội bộ |
| SOC 2 Trust Services Criteria | Logical access, confidentiality, monitoring và change management | Map theo criteria thực sự được đưa vào audit scope |
| PCI DSS 4.0.1 | Requirement 8 và các yêu cầu bảo vệ authentication factors trong phạm vi áp dụng | Xác định CDE/scope và đối chiếu wording chính thức của phiên bản |
| OWASP Password Storage Cheat Sheet | KDF, salt, pepper, work factor và migration | Dùng làm technical guidance, không thay thế policy/regulation |

### 20.2. Không tuyên bố tuân thủ quá mức

Không viết “đã compliant với ISO/PCI/NIST” chỉ vì đã dùng Argon2id hoặc bật encryption at rest. Kết luận tuân thủ cần:

- Xác định đúng phiên bản framework;
- Xác định legal/regulatory/contractual applicability;
- Chốt scope và system boundary;
- Đánh giá toàn bộ control objective liên quan;
- Có evidence đủ mới và đủ tin cậy;
- Xử lý exception/finding;
- Có assessor/auditor review theo quy trình.

## 21. Ví dụ bằng chứng cấu hình đã redaction

Ví dụ dưới đây mô tả cấu hình policy, không phải thông số bắt buộc hay giá trị khuyến nghị áp dụng cho mọi hệ thống.

```yaml
password_storage:
  algorithm: argon2id
  profile_id: approved-password-profile-v4
  library: approved-library-name
  library_version: pinned-version
  parameters:
    memory_cost: "<approved-value>"
    time_cost: "<approved-value>"
    parallelism: "<approved-value>"
  salt:
    source: library_csprng
    unique_per_verifier: true
  pepper:
    enabled: true
    provider: managed-kms
    key_reference: "<redacted-key-reference>"
    key_material: "<never-export>"
  verifier_format: phc
  legacy_verification: allowlisted
  rehash: after_successful_verification_only
  parser:
    max_input_length: "<approved-bound>"
    cost_bounds: enforced
  failure_behavior:
    malformed_verifier: fail_closed
    pepper_unavailable: fail_closed
    no_weak_fallback: true
```

Evidence cần liên kết file cấu hình với deployment commit/image digest, approval record và test result. Không đưa giá trị secret vào evidence; giá trị parameters có thể được chia sẻ theo classification và policy.

## 22. Bằng chứng về dependency và software supply chain

Password KDF phụ thuộc vào package, runtime, native binding và crypto provider. Một policy đúng nhưng library bị lỗi hoặc artifact deploy khác artifact đã test vẫn tạo risk.

Evidence nên gồm:

- Dependency manifest và lockfile;
- SBOM của artifact deploy;
- Package source/provenance theo policy;
- SCA/vulnerability scan result;
- Fixed-version/remediation record;
- Build provenance/signature nếu có;
- Runtime image digest;
- Regression test sau nâng library;
- Exception cho finding chưa thể khắc phục.

Không chỉ scan source repository. Cần biết binary/native library và OS packages có trong image production.

### 22.1. Dependency change review

Khi nâng KDF library, lưu:

- Advisory/reason for update;
- Old/new package version;
- Lockfile/transitive diff;
- API/ABI compatibility assessment;
- Verifier compatibility test;
- Performance/capacity result;
- Approval/change ticket;
- Artifact digest sau build;
- Scan result và deployment record.

## 23. Change management và approval

Thay đổi password KDF, cost, pepper, verifier format hoặc database schema có thể ảnh hưởng cả bảo mật lẫn khả năng đăng nhập.

### 23.1. Change request cần nêu

- Mục tiêu thay đổi;
- Risk và threat scenario;
- Current/new algorithm profile;
- Compatibility với verifier cũ;
- Capacity/latency impact;
- Rollout plan;
- Rollback plan;
- Test plan;
- Owner/approver;
- Monitoring/alert sau deploy.

### 23.2. Separation of duties

Tùy risk, tách người đề xuất, người review security, người phê duyệt và người triển khai. Emergency change vẫn cần post-implementation review và evidence.

### 23.3. Bằng chứng

- Ticket/change request;
- Pull request và code review;
- Security approval;
- Test report;
- CI artifact;
- Deployment log;
- Post-deploy verification;
- Rollback/incident record nếu có.

## 24. Exceptions, risk acceptance và remediation

Không phải finding nào cũng có thể khắc phục ngay. Nhưng ngoại lệ phải được kiểm soát và có hạn.

### 24.1. Exception register

| Field | Nội dung |
| --- | --- |
| Exception ID | Mã duy nhất |
| Control ID | PS-xx |
| Finding | Mô tả vấn đề và evidence |
| Scope | Service/environment/data |
| Risk | Likelihood, impact và exposure |
| Compensating controls | Biện pháp giảm rủi ro |
| Owner | Người chịu trách nhiệm |
| Approver | Risk/security owner |
| Created/expiry | Ngày tạo và ngày hết hạn |
| Remediation plan | Hành động, milestone và ticket |
| Review trigger | CVE mới, deploy, config change hoặc hết hạn |
| Closure evidence | Test/scan/review xác nhận đã xử lý |

### 24.2. Ví dụ exception

Một verifier legacy dùng thuật toán không còn được phép tạo mới nhưng cần duy trì verify tạm thời để tránh khóa người dùng. Exception cần:

- Chỉ rõ cohort và số lượng record;
- Không cho tạo verifier mới bằng thuật toán legacy;
- Rehash sau password MATCH theo current profile;
- Theo dõi progress bằng denominator cố định;
- Xác định xử lý account dormant;
- Có deadline và owner;
- Có kế hoạch reset/retire nếu không thể migrate.

### 24.3. Đóng finding

Không đóng finding chỉ vì ticket đã chuyển Done. Cần evidence cho thấy:

- Fixed version/config đã deploy;
- Runtime artifact đúng digest;
- Test liên quan PASS;
- Scan/review không còn finding trong scope;
- Exception được đóng hoặc cập nhật;
- Monitoring xác nhận behavior sau deploy.

## 25. Incident evidence và credential exposure

Nếu nghi database, backup hoặc process memory bị lộ, evidence phải giúp xác định loại credential và phạm vi mà không tạo thêm bản sao secret.

### 25.1. Phân biệt các tình huống

| Sự cố | Rủi ro chính | Bằng chứng cần giữ |
| --- | --- | --- |
| Verifier database dump | Offline password guessing | Access/audit log, DB scope, time window, backup/export evidence |
| Pepper/KMS compromise | Tăng khả năng kiểm tra password candidate | KMS access log, key version, IAM/change record |
| Plaintext password log | Credential trực tiếp bị lộ | Log location, retention, access/export history |
| Backup exposure | Verifier/secret snapshot bị truy cập | Backup catalog, encryption/key access, download audit |
| Reset token leakage | Password reset trái phép | Token issuance/consumption metadata, access logs |
| Application memory exposure | Password/pepper/session có thể còn trong memory | Process scope, dump policy, forensic record |

### 25.2. Evidence preservation

- Giữ timeline và incident ID;
- Xác định source system và scope;
- Ghi người thu thập, thời điểm và method;
- Hash artifact/manifest khi phù hợp;
- Lưu trong restricted evidence store;
- Không đưa secret vào incident ticket;
- Redact bản sao dùng cho review;
- Giữ chain of custody theo incident procedure.

### 25.3. Credential response

Tùy loại exposure, có thể cần:

- Revoke session/refresh token;
- Rotate pepper/key;
- Buộc reset password theo risk và scope;
- Revoke API/service key;
- Vô hiệu hóa reset token;
- Điều tra login success bất thường;
- Tăng monitoring;
- Thông báo theo legal/contractual requirement.

Không tự động reset mọi password chỉ vì có một database alert. Quyết định dựa trên evidence, threat model, khả năng dò đoán và quy trình incident response.

## 26. Audit sampling và kiểm tra tính đầy đủ

Auditor có thể lấy mẫu từ nhiều nguồn:

- Account enrollment;
- Password reset/change;
- Login verification;
- Rehash migration;
- Privileged DB access;
- KMS key access;
- Backup/restore;
- Change/deployment;
- Security alert/incident.

### 26.1. Sampling cần đại diện

Mẫu cần bao gồm:

- Các environment/region trong scope;
- Các application version;
- Các KDF/legacy cohorts;
- Tài khoản mới và tài khoản cũ;
- Reset/rehash paths;
- Privileged operations;
- Backup và recovery processes.

Không chỉ chọn các record đã PASS hoặc account dễ truy cập. Ghi population, sampling method, sample size, exclusions và lý do.

### 26.2. Sampling không thay thế continuous control

Một mẫu nhỏ không chứng minh toàn bộ population. Kết hợp sampling với automated tests, configuration monitoring, access logs và exception review.

### 26.3. Reconciliation

Đối chiếu:

- Inventory account với credential records;
- KDF migration metrics với DB cohort snapshot;
- KMS key inventory với workload config;
- Backup catalog với retention policy;
- Deployed image digest với SBOM/test artifact;
- Access review với active role assignment.

Ghi rõ thời điểm snapshot và xử lý replica lag/incomplete shard. Nếu dữ liệu không đầy đủ, không báo coverage 100%.

## 27. Auditor walkthrough

Một buổi walkthrough có thể đi theo trình tự:

1. Xác nhận system boundary, owner và data classification;
2. Xem data flow password enrollment/login/reset;
3. Xem password storage standard và approved KDF profile;
4. Xem implementation/library/deployed artifact;
5. Xem test chứng minh salt, verify, negative path và parser bounds;
6. Xem pepper/KMS policy và access review nếu áp dụng;
7. Xem database privilege và audit;
8. Xem log redaction/monitoring;
9. Xem backup/restore và retention;
10. Xem change, exception và remediation;
11. Chọn một evidence ID và truy ngược về source/build/test;
12. Ghi gap, owner và deadline nếu evidence chưa đủ.

Không cần cho auditor xem password hoặc verifier production để chứng minh password storage. Dùng architecture, redacted configuration, synthetic tests và restricted evidence theo quy trình.

## 28. Checklist evidence readiness

- [ ] Có system boundary, data inventory và data-flow diagram.
- [ ] Đã liệt kê password, verifier, salt, pepper và credential liên quan.
- [ ] Có password storage standard được phê duyệt.
- [ ] Có approved KDF/library/profile và rationale.
- [ ] Chứng minh password plaintext không được lưu trong DB/log/backup/export.
- [ ] Có salt uniqueness/CSPRNG evidence.
- [ ] Có work-factor benchmark và review record.
- [ ] Có parser bounds và fail-closed tests.
- [ ] Có pepper/KMS architecture, IAM policy, access review và outage test nếu áp dụng.
- [ ] Có verifier format/algorithm agility và migration evidence.
- [ ] Có positive/negative login, reset, rehash và concurrency tests.
- [ ] Có database role matrix, privileged access audit và periodic review.
- [ ] Có TLS, encryption at rest và key management evidence.
- [ ] Có logging/redaction test và metrics cardinality review.
- [ ] Có backup encryption, restore test và pepper recovery procedure.
- [ ] Có retention/deletion schedule và execution evidence.
- [ ] Có dependency inventory, SBOM, vulnerability scan và change records.
- [ ] Có monitoring, alert, incident runbook và operational review.
- [ ] Evidence register có ID, scope, source, owner, timestamp, digest, classification và reviewer.
- [ ] Evidence được redaction; không chứa password, verifier, pepper, token hoặc key material.
- [ ] Exceptions có risk owner, approval, compensating controls và expiry.
- [ ] Audit sampling có population, method, exclusions và reconciliation.
- [ ] Mapping framework đã xác nhận phiên bản, applicability và scope.
- [ ] Finding chỉ được đóng khi có remediation evidence.

## 29. Bài tập tình huống kèm lời giải

### Bài 1 — Policy nói dùng Argon2id

**Đề:** Tổ chức có policy yêu cầu Argon2id, nhưng production image vẫn chứa code path tạo SHA-256(password). Có thể đánh dấu compliant vì policy đã ký?

**Lời giải:** Không. Policy là evidence thiết kế; implementation/runtime evidence cho thấy control chưa được triển khai đầy đủ. Chặn code path, kiểm thử và xác minh artifact deploy.

### Bài 2 — Auditor yêu cầu verifier mẫu

**Đề:** Auditor muốn nhận một số password verifier production để xác minh format. Cách đáp ứng?

**Lời giải:** Dùng synthetic verifier tạo bằng cùng library/profile, kèm redacted config, source/build reference và test report. Chỉ truy cập record production theo quy trình đặc biệt nếu thật sự cần và được phê duyệt; không đưa verifier vào evidence pack thông thường.

### Bài 3 — Salt giống nhau

**Đề:** Test cho thấy hai account dùng cùng salt. Điều tra gì?

**Lời giải:** Kiểm tra API salt, random source, caching, migration và serialization. Tạo regression test uniqueness, đánh giá scope record bị ảnh hưởng và remediation plan.

### Bài 4 — Pepper nằm trong backup

**Đề:** Pepper được lưu trong cùng backup archive với credential database. Rủi ro?

**Lời giải:** Tách secret/key management khỏi database backup, review backup jobs và support exports, đánh giá access history, rotate theo incident/key policy nếu có exposure.

### Bài 5 — Bật encryption at rest

**Đề:** DB có TDE, team kết luận password storage an toàn. Còn thiếu gì?

**Lời giải:** TDE không thay password KDF. Cần evidence verifier được tạo bằng KDF, salt, cost policy, access control, logs, backup và tests.

### Bài 6 — Không có log password

**Đề:** Team chứng minh log không có password nhưng không có test. Evidence bổ sung?

**Lời giải:** Logging standard, field allowlist, synthetic credential injection test, log/trace scan, SIEM rule và review.

### Bài 7 — Legacy bcrypt

**Đề:** Một số verifier bcrypt còn tồn tại sau khi policy chọn Argon2id. Có phải tất cả đều vi phạm?

**Lời giải:** Phụ thuộc policy migration và exception. Không tạo verifier mới bằng thuật toán legacy; duy trì verify legacy trong phạm vi duyệt, rehash sau MATCH, theo dõi cohort và deadline.

### Bài 8 — KMS outage fallback

**Đề:** Code fallback bỏ pepper để login tiếp tục khi KMS timeout. Đánh giá?

**Lời giải:** Không chấp nhận fallback yếu. Fail closed, phát dependency alert và có recovery procedure.

### Bài 9 — Backup restore chỉ test DB

**Đề:** Database restore thành công nhưng không kiểm tra KMS/pepper. Evidence đã đủ?

**Lời giải:** Chưa. Test end-to-end cần xác minh key dependency, legacy verifier, login positive/negative và audit.

### Bài 10 — Screenshot cấu hình

**Đề:** Screenshot dashboard hiển thị Argon2id. Có đủ chứng minh production dùng đúng cấu hình?

**Lời giải:** Không. Liên kết config với source commit, image digest, runtime deployment và test report; ghi thời điểm snapshot.

### Bài 11 — Hash verifier trong log

**Đề:** Log không có plaintext password nhưng có PHC string. Có thể chấp nhận?

**Lời giải:** Không mặc định. PHC string là verifier có thể bị dùng cho offline guessing. Xử lý như secret exposure, xóa/giới hạn bản sao theo incident procedure và thêm redaction test.

### Bài 12 — Evidence cũ

**Đề:** KMS access review cách đây 18 tháng được dùng cho audit kỳ hiện tại. Vấn đề?

**Lời giải:** Evidence không chứng minh trạng thái hiện tại. Thu thập review trong kỳ, đối chiếu active principals, policy và key usage; ghi period covered.

### Bài 13 — Exception không có expiry

**Đề:** Legacy verifier exception được phê duyệt nhưng không có ngày hết hạn. Cần làm gì?

**Lời giải:** Bổ sung owner, risk acceptance, compensating controls, migration milestones và expiry/review trigger. Không để exception vô thời hạn.

### Bài 14 — SBOM không khớp artifact

**Đề:** SBOM được tạo trước build cuối, còn production chạy image khác. Có thể dùng SBOM đó?

**Lời giải:** Không. Tạo SBOM cho artifact cuối, gắn digest/provenance và scan đúng image đang deploy.

### Bài 15 — Auditor hỏi “đã compliant chưa?”

**Đề:** Team có đủ policy và test nội bộ nhưng chưa xác định regulatory scope. Trả lời thế nào?

**Lời giải:** Báo cáo trạng thái control và evidence theo scope hiện có; xác nhận framework version/applicability với compliance owner. Không tự tuyên bố compliant toàn framework.

## 30. Tiêu chí hoàn thành

Bạn có thể lập một gói bằng chứng cho password storage, trong đó mỗi mục tiêu kiểm soát liên kết được với policy, architecture, source/config, artifact, test và hoạt động vận hành tương ứng. Bằng chứng có scope, timestamp, owner, integrity metadata, classification và reviewer; không làm lộ password, password verifier, pepper hoặc token. Bạn cũng phân biệt được bằng chứng thiết kế với bằng chứng production, biết cách xử lý legacy/exception và chỉ đưa ra kết luận tuân thủ trong đúng framework version và phạm vi đã xác định.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu về password và verifier trong digital identity.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): catalog security/privacy controls, gồm authenticator management, access control, cryptographic protection và audit.
- [ISO/IEC 27001:2022](https://www.iso.org/standard/27001): ISMS requirements và Annex A controls.
- [ISO/IEC 27002:2022](https://www.iso.org/standard/75652.html): guidance cho information security controls.
- [AICPA Trust Services Criteria](https://www.aicpa-cima.com/resources/download/2017-trust-services-criteria-with-revised-points-of-focus-2022): tham chiếu cho SOC 2 control objectives.
- [PCI Security Standards Council](https://www.pcisecuritystandards.org/): tiêu chuẩn PCI DSS và tài liệu áp dụng cho môi trường thuộc phạm vi.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, pepper, work factor và migration.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu trữ, truy cập, rotation và audit secrets.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log hygiene và dữ liệu nhạy cảm.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): lựa chọn và quản lý cryptographic storage.
- [CycloneDX](https://cyclonedx.org/): chuẩn SBOM và metadata chuỗi cung ứng phần mềm.
- [SLSA](https://slsa.dev/): provenance và bảo vệ build supply chain.
