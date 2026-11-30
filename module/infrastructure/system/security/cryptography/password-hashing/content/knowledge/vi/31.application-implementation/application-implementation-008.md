# Kiểm tra cấu hình production cho hệ thống password hashing

## 1. Vì sao kiểm tra cấu hình production là một bước bảo mật riêng?

Một ứng dụng có thể **dùng đúng thuật toán trong source code** nhưng vẫn mất an toàn khi triển khai: giá trị work factor ở production thấp hơn môi trường test, instance mới không đọc được pepper, reverse proxy ghi toàn bộ mật khẩu vào log, hoặc mỗi request Argon2id được phép cấp phát nhiều RAM đến mức làm dịch vụ ngừng hoạt động.

**Kiểm tra cấu hình production** là việc đối chiếu **chính sách bảo mật được phê duyệt**, **cấu hình thực tế tại từng thành phần** và **hành vi đo được của hệ thống đang chuẩn bị vận hành**. Mục đích không phải chỉ tìm một biến môi trường đúng tên, mà là chứng minh rằng các lớp tạo mật khẩu, lưu hash, xác minh, nâng cấp hash, đăng nhập, đổi mật khẩu, khôi phục và vận hành **không mâu thuẫn nhau**.

Bài **“Kiểm tra cấu hình production”** thuộc chương **Cài đặt ứng dụng**, trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng đến lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Ở production, những kiến thức ấy cần được chuyển thành **tiêu chí release có thể kiểm tra và theo dõi**.

### Kết quả học tập

Sau bài này, bạn có thể:

- Lập danh sách cấu hình cần kiểm tra ở **ứng dụng, runtime, database, secret manager, gateway, IdP và hạ tầng triển khai**.
- Đánh giá thuật toán, salt, work factor, định dạng hash và khả năng xác minh record cũ.
- Ước lượng ngân sách CPU/RAM, giới hạn KDF song song và chạy benchmark trước khi đặt tham số.
- Thiết kế **startup validation** để cấu hình thiếu, sai định dạng hoặc giảm bảo mật không đi vào phục vụ.
- Kiểm tra TLS, request body, rate limit, MFA, recovery, rehash, phiên và logging.
- Triển khai canary/rollback không làm mất khả năng xác minh mật khẩu khi hệ thống đã tạo hash mới.

## 2. Phân biệt bốn lớp cấu hình

| Lớp | Chứa gì? | Ai xác nhận? | Rủi ro khi lệch |
| --- | --- | --- | --- |
| **Security policy** | Thuật toán được phép, mức bảo đảm, cách phản hồi khi lỗi và yêu cầu mật khẩu. | Chủ sở hữu sản phẩm cùng nhóm bảo mật. | Mỗi service tự chọn một chuẩn khác nhau. |
| **Application configuration** | KDF writer profile, verifier allowlist, limits, feature flags và policy login. | Nhóm phát triển + security reviewer. | Tạo hash yếu, fallback hoặc bypass policy. |
| **Runtime/infrastructure** | RAM/CPU limit, số worker, autoscaling, TLS, logging, secrets và quyền DB. | Platform/SRE/DevSecOps. | KDF làm cạn RAM, secret bị lộ, drift giữa node. |
| **Stored credential records** | Algorithm/version, salt, cost, digest, password version, lịch sử và metadata. | Dịch vụ quản lý danh tính + chủ kho dữ liệu. | Đọc sai format, không verify hoặc không thể rollback. |

**Không được coi cấu hình file và cấu hình đang chạy là một.** Một Helm value hoặc biến môi trường trong repository có thể khác giá trị thực trên pod, VM, region hoặc bản rollout cũ. Việc kiểm tra phải có cách đối chiếu **tại runtime bằng metadata an toàn**, không đưa toàn bộ environment, secrets hay password hash ra health endpoint.

### Nguyên tắc release

Một bản phát hành chỉ được chấp nhận khi đồng thời đạt ba điều kiện:

1. **Đúng:** không có đường tạo hoặc xác minh password yếu trái chính sách, và chức năng đăng nhập/đổi/reset hoạt động như thiết kế.
2. **Chịu tải:** tham số KDF và concurrency đã được đo với CPU, RAM, độ trễ, tốc độ request và giới hạn container thật.
3. **Có thể phục hồi:** rollback, sự cố KMS/DB, nâng cấp format và tài khoản legacy có đường xử lý đã thử nghiệm.

## 3. Bảng kiểm cấu hình cần có trước khi triển khai

| Nhóm | Kiểm tra bắt buộc | Bằng chứng mong muốn |
| --- | --- | --- |
| **KDF ghi mới** | Thuật toán, phiên bản, cost, salt length và output length được phê duyệt. | Configuration validation + test tạo record. |
| **KDF đọc** | Verifier nhận đúng những profile đã lưu và **từ chối profile lạ/độc hại**. | Test format/legacy/tampered cost. |
| **Độ ngẫu nhiên** | Salt tạo bằng CSPRNG, độc lập cho mỗi lần tạo hash. | Code review + test nhiều record cùng password. |
| **Password input** | Không tự trim/truncate/lowercase; byte length và Unicode nhất quán. | Test nhiều kiểu input, ký tự NUL/Unicode/bcrypt legacy. |
| **Bí mật vận hành** | Pepper/HMAC key lấy từ secret manager, quyền hẹp, version và rotation rõ. | Kiểm tra startup/key ID/permission, không in secret. |
| **Tài nguyên** | RAM/CPU/concurrency/rate limit đủ cho KDF thực tế. | Benchmark và load test với giới hạn hạ tầng. |
| **Đăng nhập** | Không cấp phiên đầy đủ trước MFA; lỗi công khai không làm lộ account. | API integration/security tests. |
| **Đổi/reset password** | Bảo vệ CSRF/reauthentication/recovery, policy mới, CAS/transaction. | Concurrency + recovery tests. |
| **Mật khẩu đã lộ** | Blocklist/breached-password lookup có kết quả rõ và policy lỗi nguồn. | MATCH/NO_MATCH/UNAVAILABLE tests. |
| **Quan sát** | Log/traces/APM không chứa password, hash đầy đủ, cookie, token, OTP. | Canary test và review cấu hình thu thập dữ liệu. |
| **Rollout** | Bản cũ/bản mới hiểu credential format sẽ xuất hiện sau deploy. | Compatibility matrix, canary và rollback drill. |
| **Backup/sự cố** | Khóa, dữ liệu hash, backup, restore và vận hành khi hạ tầng lỗi. | Thử restore có kiểm soát và runbook. |

Danh sách này là **release gate** có thể điều chỉnh theo kiến trúc cụ thể. Với dịch vụ dùng IdP bên ngoài, cần xác định ranh giới: ứng dụng có thể không lưu password hash nhưng **phải kiểm tra cấu hình IdP, trust boundary và session/token validation** theo trách nhiệm được giao.

## 4. Chọn thuật toán và profile KDF cho production

Password hashing khác **mã hóa hai chiều** và khác **digest nhanh**. Trong hầu hết luồng xác minh mật khẩu, server chỉ cần biết password được nhập **có khớp** với hash đã lưu; không cần giải mã để lấy plaintext.

| Thuật toán | Thuộc tính cần cấu hình | Vấn đề production cần xem |
| --- | --- | --- |
| **Argon2id** | `m` (memory cost), `t` (time cost), `p` (parallelism), phiên bản, salt/tag length. | Peak RAM cho nhiều verification đồng thời, CPU, profile Argon2id/version tương thích. |
| **scrypt** | `N`, `r`, `p`, salt và output length. | Memory allocation, chi phí CPU và thư viện giới hạn `N,r,p` phù hợp. |
| **bcrypt** | Prefix/biến thể, cost, salt và input encoding. | Giới hạn đầu vào **72 byte ở nhiều triển khai**, behavior thư viện cũ và tương thích prefix. |
| **PBKDF2-HMAC** | PRF (`SHA-256`, `SHA-512`...), iterations, salt, derived-key length. | Chi phí CPU, chuẩn/đòi hỏi tuân thủ và cấu hình mới đủ mạnh. |

**Không có một giá trị cost phù hợp cho mọi hệ thống.** Môi trường chỉ có vài worker RAM giới hạn khác với dịch vụ chạy trên node có tài nguyên lớn. Tham số nên dựa vào hướng dẫn hiện hành được tổ chức phê duyệt, **benchmark thực tế**, khả năng chịu tải và lộ trình tăng cost.

### Profile minh họa, không phải chuẩn bắt buộc

Giả sử tổ chức chọn profile hiện hành:

```text
scheme          = argon2id
argon2_version  = 19
memory_cost     = 65536 KiB   # 64 MiB cho mỗi phép KDF theo cấu hình
time_cost       = 3
parallelism     = 1
salt_length     = 16 bytes
hash_length     = 32 bytes
```

Đây là **đầu vào của một bài đánh giá năng lực**, không phải khẳng định hệ thống nào cũng phải dùng cấu hình này. Argon2id có thể được cấu hình profile mạnh/yếu khác nhau tùy yêu cầu. Khi triển khai, cần phân biệt **KiB** với **byte/MiB**, vì nhầm đơn vị có thể làm profile thấp hơn dự định hoặc tiêu tốn RAM ngoài dự đoán.

### Đừng để “tùy chỉnh bằng config” thành downgrade

Các lỗi cần chặn từ startup hoặc deploy:

- `PASSWORD_HASH_ALGORITHM=sha256` hoặc `md5` được chấp nhận cho password mới.
- `ARGON2_MEMORY_COST=1024` vì copy nhầm cấu hình dev sang production.
- `ARGON2_TIME_COST=0` hoặc giá trị `p` không hợp lệ.
- Toàn bộ profile được lấy từ một header/request mà người dùng có thể điều khiển.
- Nếu thuật toán mới lỗi, hệ thống tự **fallback sang hash nhanh** để đăng ký không bị gián đoạn.
- Lưu salt cố định trong config để mọi account dùng chung.

**Config validation** phải đọc giá trị thật, kiểm tra kiểu và ràng buộc, sau đó **không khởi động phục vụ** nếu không đáp ứng chính sách. Đừng âm thầm thay giá trị thiếu bằng một default yếu “cho tiện chạy”.

## 5. Cấu hình minh họa: phân biệt writer, verifier và giới hạn tải

Ví dụ dưới đây chỉ là tài liệu cấu hình **giả định**, không phải định dạng mặc định của một framework. Mọi con số phải được phê duyệt/đo trên hệ thống thật:

```yaml
environment: production

password_hash:
  writer_scheme: argon2id
  argon2_version: 19
  writer_profile:
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1
    salt_length_bytes: 16
    tag_length_bytes: 32

  # Verifier đọc các định dạng đang tồn tại; không có nghĩa được ghi mới.
  legacy_verifier_profiles:
    - "argon2id-v19-previous-approved"
    - "bcrypt-existing-only"

limits:
  max_password_input_bytes: 1024
  max_simultaneous_kdf_jobs_per_instance: 4
  reserved_kdf_memory_mib: 320
  request_body_max_bytes: 16384

security:
  require_tls: true
  log_request_body_on_auth_routes: false
  require_reauthentication_for_password_change: true
  enable_breached_password_screening: true
  enforce_registered_mfa: true
```

**Các giá trị này chỉ để học cách kiểm tra quan hệ giữa cấu hình**, không nên copy nguyên sang production. Mục `legacy_verifier_profiles` phải ánh xạ tới **profile thật có metadata và thời hạn hỗ trợ**, không phải cờ cho phép mọi biến thể bcrypt/Argon2id.

Với `max_simultaneous_kdf_jobs_per_instance=4`, nếu mỗi phép Argon2id cần vùng nhớ làm việc chủ đạo 64 MiB, riêng phần này đã có thể gần **256 MiB** cho 4 phép chạy đồng thời. Dành `320 MiB` làm **ngân sách minh họa** không có nghĩa đã đủ vì còn overhead của thư viện, worker, runtime, GC và memory spikes. Cần đo peak RSS thực tế và giới hạn tài nguyên node/container.

## 6. Kiểm tra cấu hình bằng code ngay khi khởi động

Một nguyên tắc tốt: **mỗi process phải kiểm tra cấu hình trước khi nhận traffic**, thay vì cho request đầu tiên phát hiện giá trị KDF/secret sai.

Ví dụ Python sau thể hiện một phần startup validation cho **writer Argon2id**. Nó không đọc file YAML ở trên; các giá trị được nạp từ biến môi trường bắt buộc, minh họa cách tránh default âm thầm. Các ngưỡng là **policy ví dụ** cho một deployment cụ thể, không phải yêu cầu chung của NIST/OWASP.

```python
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class PasswordHashConfig:
    scheme: str
    memory_cost_kib: int
    time_cost: int
    parallelism: int
    salt_length: int
    tag_length: int
    max_kdf_jobs: int
    reserved_kdf_memory_mib: int

    def validate_for_example_deployment(self) -> None:
        if self.scheme != "argon2id":
            raise ValueError("writer_scheme_not_approved")
        if self.memory_cost_kib != 65536:
            raise ValueError("unexpected_writer_memory_profile")
        if self.time_cost != 3 or self.parallelism != 1:
            raise ValueError("unexpected_writer_cpu_profile")
        if self.salt_length != 16 or self.tag_length != 32:
            raise ValueError("unexpected_record_lengths")
        if not 1 <= self.max_kdf_jobs <= 16:
            raise ValueError("invalid_kdf_parallelism_limit")
        if self.reserved_kdf_memory_mib <= 0:
            raise ValueError("invalid_kdf_memory_budget")
        estimate_kib = self.max_kdf_jobs * self.memory_cost_kib
        budget_kib = self.reserved_kdf_memory_mib * 1024
        if estimate_kib >= budget_kib:
            raise ValueError("kdf_budget_has_no_headroom")


def required_int(name: str) -> int:
    # Missing/malformed => startup failure, không fallback default.
    value = os.environ[name]
    if not value.isascii() or not value.isdecimal():
        raise ValueError(f"invalid_configuration_field:{name}")
    return int(value)


def load_password_hash_config() -> PasswordHashConfig:
    cfg = PasswordHashConfig(
        scheme=os.environ["PASSWORD_HASH_WRITER_SCHEME"],
        memory_cost_kib=required_int("ARGON2_MEMORY_COST_KIB"),
        time_cost=required_int("ARGON2_TIME_COST"),
        parallelism=required_int("ARGON2_PARALLELISM"),
        salt_length=required_int("ARGON2_SALT_LENGTH"),
        tag_length=required_int("ARGON2_TAG_LENGTH"),
        max_kdf_jobs=required_int("MAX_KDF_JOBS_PER_INSTANCE"),
        reserved_kdf_memory_mib=required_int("RESERVED_KDF_MEMORY_MIB"),
    )
    cfg.validate_for_example_deployment()
    return cfg
```

### Những điểm không thể suy ra từ code validation

- Hàm chỉ kiểm tra **8 trường giả định**, không biết container thực có bao nhiêu RAM, worker có dùng semaphore phân tán không, hoặc thư viện Argon2id đã được cấu hình đúng hay chưa.
- Công thức `max_jobs × memory_cost` chỉ là **ước lượng phần memory chủ đạo**, không phải bảo đảm RSS dưới giới hạn.
- Trong production phải **tạo KDF object từ `cfg` đã validate**, không dùng một bộ default ngầm khác ở endpoint.
- Cần kiểm tra version/gói thư viện, PRNG và hỗ trợ thuật toán khi khởi động; đồng thời không log toàn bộ environment hoặc secret.
- Những ngưỡng ví dụ `65536/3/1/16/32` là profile đã **giả định được phê duyệt**. Tổ chức khác phải thay bằng chính sách của họ và kiểm thử.
- Phải xác minh **giá trị trên từng instance đang chạy**; preflight pipeline trước deploy không đủ để phát hiện cấu hình bị thay đổi sau đó.

Một kiểm thử đơn vị của validator có thể xác nhận thiếu biến → lỗi, sai scheme → lỗi, ngân sách không đủ headroom → lỗi. Nhưng kiểm thử validator **không thay cho load test** của KDF thật.

## 7. Giới hạn tài nguyên: cân bằng offline security và availability

Password KDF được thiết kế **tốn tài nguyên có chủ đích**. Khi database hash bị lấy cắp, chi phí này gây bất lợi cho đối thủ dò đoán ngoại tuyến. Nhưng cùng chi phí đó xuất hiện khi người dùng đăng nhập, đổi mật khẩu hoặc đăng ký.

### 7.1. Lập ngân sách RAM

Với cấu hình Argon2id `memory_cost=65536 KiB` và tối đa **8** KDF job đang chạy:

\[
8\times 64\ \mathrm{MiB}=512\ \mathrm{MiB}.
\]

Đây chỉ là **bộ nhớ làm việc được yêu cầu theo profile**, chưa gồm heap ứng dụng, cache, thread stack, TLS, native overhead, memory fragmentation, hệ điều hành và các tác vụ khác. Nếu chạy 8 request song song trên một container giới hạn 512 MiB, nguy cơ **OOM kill** là rõ ràng.

Nếu nhiều endpoint cùng dùng KDF, limiter phải bao phủ **tổng số KDF jobs** ở mức instance, không chỉ riêng `/login`. Những đường sau cũng có thể chạy KDF:

- Đăng nhập sai hoặc đúng.
- Đăng ký/đổi/reset mật khẩu.
- Kiểm tra lịch sử mật khẩu, có thể verify **nhiều hash cũ**.
- Rehash-on-login hoặc migration thuật toán.
- Chạy nhiều verifier trong giai đoạn legacy (nếu chính sách cho phép).

### 7.2. Benchmark đúng môi trường

Một quy trình đo thực tế:

1. Chọn các profile KDF ứng viên đã được security review.
2. Đo verify và hash mới trên **loại máy/container thực**, dưới CPU quota và RAM limit thật.
3. Đo p50/p95/p99 latency, peak RSS, CPU và throughput khi có nhiều request đồng thời.
4. Thử tải với **mật khẩu sai, mật khẩu đúng, record legacy** và đường thay/reset mật khẩu.
5. Đo tác động tới DB pool, queue, GC và autoscaling khi số lượng KDF tăng.
6. Đặt **hạn mức KDF đồng thời**, hàng đợi có timeout, rate limit và shedding được phê duyệt.
7. Kiểm tra lại sau khi thay loại instance, thư viện, runtime, profile hoặc tỷ lệ request.

Không chọn work factor chỉ theo benchmark **một lần verify không có tải** trên laptop của developer. Cũng không giảm cost theo phản xạ khi hệ thống chậm mà không phân tích rate limit, autoscaling và cấu trúc ứng dụng.

### 7.3. Không tin cost lưu trong DB một cách vô hạn

Một hash record có thể chứa tham số KDF của thời điểm tạo. Để xác minh đúng, verifier phải dùng tham số **đã lưu**, nhưng không được đưa giá trị không giới hạn vào thuật toán. Trước verify:

- Kiểm tra format, phiên bản, kích thước salt/tag và tham số KDF.
- Chỉ chấp nhận **profile hiện tại hoặc legacy đã được phép**.
- Từ chối record hỏng hoặc cost quá cao/quá thấp ngoài chính sách hỗ trợ.
- Không fallback sang thuật toán dễ hơn hoặc “bỏ qua verify” khi library bị lỗi.
- Báo lỗi nội bộ cho hệ thống giám sát; client nhận phản hồi chung phù hợp.

## 8. Kiểm tra password hash record và khả năng nâng cấp

Ví dụ một bản Argon2id theo định dạng PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<hash_b64>
```

Các đoạn `<...>` là **chỗ giữ chỗ**, không phải salt/hash hợp lệ. PHC string lưu **thông tin cần thiết để verify**: thuật toán, version, cost, salt, digest. Không tách salt ra rồi quên version/cost, cũng không sửa trực tiếp `m,t,p` của record cũ và gọi đó là “nâng cấp”.

### Ba kiểm tra trên dữ liệu thực

**Kiểm tra 1 — Writer tạo record hiện hành.** Tạo hai record từ cùng một mật khẩu mẫu ở môi trường thử:

- Salt ngẫu nhiên độc lập, vì vậy PHC string không nên trùng nhau.
- Cả hai đều verify được với password mẫu.
- Kiểu format, version, cost và length phù hợp writer profile.

**Kiểm tra 2 — Reader đọc profile lịch sử.** Lấy test fixture legacy đã được phê duyệt; verify bằng thuật toán/PRF/cost/salt **của chính record**, không bằng default writer hiện tại.

**Kiểm tra 3 — Nâng cấp không mất dữ liệu.** Khi cần rehash, chỉ tạo hash mới từ **mật khẩu gốc vừa được xác minh**, với salt mới. Dùng `password_version` hoặc CAS để không ghi đè một lần đổi mật khẩu khác.

```mermaid
flowchart TD
    A["Credential record theo scheme/version đã lưu"] --> B["Validate format + cost allowlist"]
    B --> C{"Record hợp lệ và được phép?"}
    C -- "Không" --> X["Fail closed; xử lý legacy/recovery"]
    C -- "Có" --> D["Verify password bằng đúng KDF profile"]
    D --> E{"Khớp?"}
    E -- "Không" --> F["Lỗi xác thực chung, rate limit"]
    E -- "Có" --> G["Hoàn tất MFA/chính sách tài khoản"]
    G --> H{"Record cần rehash?"}
    H -- "Không" --> I["Cấp phiên theo policy"]
    H -- "Có" --> J["Hash plaintext đã xác minh với salt/profile mới"]
    J --> K["CAS theo password_version và old hash"]
    K --> L["Nếu conflict: không overwrite"]
    K --> I
```

### Bảo vệ migration với nhiều instance

Đừng triển khai writer mới tạo Argon2id nếu **một nhóm reader production vẫn chỉ hiểu bcrypt** và có thể nhận traffic từ cùng tài khoản. Chiến lược rollout thường là:

1. Phát hành **reader mới hỗ trợ cả format cũ lẫn mới**, nhưng vẫn viết theo format cũ trong cửa sổ tương thích.
2. Xác minh toàn bộ instance đã dùng reader mới, không còn consumer cũ cần đọc credential.
3. Bật **writer profile mới** theo canary/feature flag có kiểm soát.
4. Quan sát hash creation, verify errors, migration, latency và tương thích phiên.
5. Dừng reader legacy khi đã hết record cần hỗ trợ hoặc có quy trình reset an toàn.

**Rollback chỉ code là không đủ**: khi writer mới đã tạo record mà bản code cũ không đọc được, rollback binary có thể **khóa người dùng khỏi tài khoản**. Bản rollback phải còn verifier tương thích với record đã được ghi hoặc có phương án phát hành khẩn cấp đã thử.

## 9. Salt, pepper và secret manager trong production

### Salt

Salt phải do CSPRNG sinh mới **cho mỗi password hash mới** (bao gồm đổi mật khẩu/rehash). Salt thường **không bí mật** và được lưu cùng bản ghi. Không đặt một salt chung trong biến `PASSWORD_SALT` dùng cho toàn hệ thống.

### Pepper

Nếu ứng dụng dùng pepper hoặc khóa HMAC để bảo vệ thêm verifier, đó là **secret của dịch vụ**, không nên nằm cùng database password hash. Cần xác định:

- Nguồn khóa: secret manager/KMS/HSM hoặc cơ chế bí mật được phê duyệt.
- Quyền đọc khóa theo **service account** và môi trường; không cho pipeline CI in khóa.
- Version/`key_id` cho xử lý key rotation nếu kiến trúc cần nhiều khóa đồng thời.
- Hành vi khi secret manager lỗi hoặc thiếu khóa: **fail closed**, không tắt pepper rồi xác minh theo phương thức yếu hơn.
- Kịch bản xoay/thu hồi pepper, vì **không thể tái tạo password verifier mới từ hash cũ** nếu thiếu mật khẩu gốc, trừ khi thiết kế đã hỗ trợ cơ chế đặc biệt được đánh giá.
- TTL/cache khóa trong RAM, quyền truy cập process và xử lý crash dump.

**Không nhất thiết mọi ứng dụng phải dùng pepper.** Nếu dùng, nó phải cải thiện threat model mà không tạo rủi ro mất dữ liệu do khóa không thể phục hồi. Đừng “bật pepper” bằng cách nối chuỗi tùy ý vào password mà không có định dạng/version và quy trình migration rõ ràng.

### Kiểm soát bí mật ở nơi khác

- Salt của một record có thể công khai; password, pepper, recovery code, OTP seed và session token thì **không**.
- Không in secret vào log startup, command-line arguments, crash reports, support tickets hoặc metadata của container.
- Bảo vệ môi trường staging/dev: **không sao chép production pepper/keys** chỉ để kiểm thử.
- Backup database và backup secret manager có vòng đời/quyền truy cập riêng; thử restore trên môi trường được cô lập.

## 10. Kiểm tra chính sách đầu vào và các endpoint

Một hệ thống có nhiều đường tạo password: đăng ký, đổi mật khẩu, đặt lại qua email, admin-created account và migration. **Tất cả các đường writer** phải áp dụng cùng chính sách hiện hành trừ ngoại lệ được phê duyệt.

| Endpoint / flow | Kiểm tra trước KDF | Kiểm tra sau KDF / commit |
| --- | --- | --- |
| **Đăng ký** | Độ dài/cấu trúc theo policy, input size, breach/common-password check, rate limit. | CSPRNG salt, KDF profile, unique account, không log password. |
| **Đăng nhập** | TLS, body limit, lookup/rate limit, profile hash allowlist, chống enumeration. | Verify, pending MFA khi cần, tạo session đúng mức bảo đảm. |
| **Đổi mật khẩu** | Xác thực lại/step-up, CSRF khi dùng cookie, kiểm tra history và breached-passwords. | Hash mới, transaction/CAS, xử lý phiên và thông báo. |
| **Quên/reset password** | Recovery token entropy cao, scope, TTL, single-use, giới hạn thử. | Hash mới theo policy, tiêu thụ token nguyên tử, session revocation khi cần. |
| **Cấp mật khẩu tạm** | Xác thực người quản trị/quy trình, CSPRNG và quyền hạn hạn chế. | Không gửi plaintext qua kênh không an toàn, có cơ chế buộc thay. |
| **Rehash/upgrade** | Record hợp lệ, password vừa verify, điều kiện quyền phù hợp. | Salt/profile mới và CAS, không ghi đè password đang đổi. |

### Input normalization không được làm mất tương thích

Không `trim()`, lowercase, tự loại ký tự hay truncate password trước khi verify nếu quy tắc lúc tạo record không làm như vậy. Với Unicode, cần biết chính xác cách chuyển sang byte và có quy tắc nhất quán. Với bcrypt legacy, phải hiểu **giới hạn đầu vào theo byte** của phiên bản thư viện.

Một giới hạn byte nhằm chống request cực lớn **không nên được sử dụng để tự cắt password**. Nếu quá giới hạn, từ chối có kiểm soát theo chính sách; không âm thầm hash tiền tố.

### Breached-password screening

Khi đăng ký/đổi/reset mật khẩu, có thể kiểm tra ứng viên với danh sách mật khẩu phổ biến hoặc đã lộ. Nếu dùng API range kiểu SHA-1 prefix, không gửi plaintext password hoặc full SHA-1 digest gắn với tài khoản ra ngoài. Nếu nguồn tra cứu lỗi:

- `MATCH`: có bản ghi trùng trong nguồn đang dùng → từ chối ứng viên.
- `NO_MATCH`: đã tra cứu thành công nhưng chưa thấy trùng → tiếp tục các kiểm tra khác.
- `UNAVAILABLE`: timeout/429/parse lỗi/nguồn quá hạn → **không** coi như `NO_MATCH`; áp dụng chính sách dự phòng hoặc từ chối tạm thời được phê duyệt.

## 11. Bảo vệ đăng nhập production: MFA, throttling và session

**Password hashing mạnh không thay thế được bảo vệ online guessing**. Rate limiter cần hoạt động **trước** khi đưa request vào hàng đợi KDF đắt tài nguyên, đồng thời có giới hạn ở account, nguồn và tổng số tác vụ.

### Các điểm cần xác minh end-to-end

1. **TLS:** client gửi password qua HTTPS; TLS termination ở gateway phải được cấu hình và kiểm soát, không log body.
2. **Không dò tồn tại tài khoản:** phản hồi public không tiết lộ email/username tồn tại hay hash scheme của họ.
3. **Không bỏ qua KDF:** lỗi database, hash parser, pepper hoặc timeout không được coi là đăng nhập thành công.
4. **Không tự tạo tài khoản/phiên đầy đủ:** password đúng nhưng cần MFA → trạng thái chờ MFA có quyền tối thiểu.
5. **MFA verifier:** OTP/cryptographic assertion được verify ở server; TOTP ngắn có rate limit và anti-replay, WebAuthn kiểm tra origin/challenge/RP ID/signature theo chuẩn.
6. **Session:** rotate identifier khi nâng từ pre-auth sang authenticated; cookie Secure/HttpOnly/SameSite phù hợp, CSRF, timeout và thu hồi khi rủi ro tăng.
7. **Reauthentication/step-up:** đổi mật khẩu, email, recovery factor hoặc gỡ MFA có chính sách kiểm tra quyền khác với việc xem trang thông thường.

### Account lockout không nên thành công cụ DoS

Chỉ cần nhập tên tài khoản của nạn nhân rồi gửi nhiều mật khẩu sai **không nên làm nạn nhân bị khóa vĩnh viễn**. Phối hợp throttling, progressive delay, cảnh báo và bước xác minh tăng cường theo rủi ro. Nếu dùng khóa tạm, cần kiểm tra trạng thái phân tán và cơ chế mở khóa/recovery, không để bộ đếm lỗi DB/KDF tự tính thành “password sai”.

### Anti-enumeration và chi phí KDF

Phản hồi công khai có thể dùng cùng thông báo cho “tài khoản không tồn tại” và “password sai”, nhưng điều đó **không tự bảo đảm timing giống nhau**. Một cơ chế dummy verification có thể làm giảm khác biệt thời gian trong một số thiết kế, song **mỗi KDF giả đều có chi phí CPU/RAM** và có thể bị lợi dụng gây DoS. Cần đo latency và ngân sách cùng rate limit; không tuyên bố constant-time toàn bộ endpoint chỉ vì thông báo chung.

## 12. Cấu hình logging, tracing và giám sát

**Không thu thập bí mật để chứng minh hệ thống an toàn.** Log hợp lệ trong hệ thống password hashing nên mô tả **sự kiện**, không mang theo dữ liệu xác thực.

| Sự kiện / metric | Nên giữ | Không được đưa vào |
| --- | --- | --- |
| `password_hash_created` | Scheme/profile, thời gian, kết quả, request ID an toàn. | Plaintext, full PHC/MCF hash record, salt gắn với user. |
| `password_verify_result` | Nhóm kết quả `MATCH/MISMATCH/ERROR`, độ trễ, KDF profile. | Password input, pepper, raw DB row. |
| `kdf_inflight` / `kdf_peak_rss` | Tổng số job, RAM/CPU, queue delay. | Password, payload, hash digest. |
| `password_rehash_completed` | Từ profile cũ sang mới, CAS result, số lượng tổng hợp. | Old/new full hash record và plaintext. |
| `mfa_challenge_result` | Loại factor, status, limiter counters tổng hợp. | OTP, seed, recovery code, cookie. |
| `auth_error` | Code hạ tầng, service version, trace ID. | Request body, Authorization header và secret-manager response. |
| `production_config_profile` | Profile ID/hash của **cấu hình không bí mật** và deploy version. | Dump toàn bộ biến môi trường hoặc file chứa khóa. |

Các nguồn rò rỉ ngoài code ứng dụng cần kiểm tra:

- Reverse proxy/load balancer/API gateway/WAF ghi request/response body.
- Framework auto-logging DTO, validation error hoặc exception `repr`.
- APM/error tracking lưu local variables, headers, breadcrumbs hay session replay.
- HTTP client log đầy đủ URL chứa reset token.
- Job queue, dead-letter queue, cache và thông điệp event chứa plaintext password.
- Hệ thống CI/CD in biến môi trường khi debug hoặc chạy shell với tracing.

**Kiểm thử canary:** dùng mật khẩu/token giả có giá trị nhận diện rõ trong môi trường thử được cô lập; thực hiện flow bình thường và lỗi, sau đó kiểm tra các hệ thống log/trace được phép. Không tìm mật khẩu thật của người dùng trong log production để “kiểm tra chất lượng”.

## 13. Quản lý cấu hình theo môi trường và tránh drift

### Dev, staging và production khác nhau ở đâu?

Trong dev có thể cần profile KDF nhỏ hơn để tăng tốc test hoặc dữ liệu giả; điều đó **không được lan sang production**. Đồng thời, staging nên có một môi trường **production-like** riêng để benchmark profile thật trước khi release.

| Môi trường | Mục đích | Ràng buộc |
| --- | --- | --- |
| **Unit test/dev** | Test logic nhanh và lặp lại. | Có thể dùng fixture/params test nhưng phải phân biệt rõ, không làm default production. |
| **Staging/performance** | Kiểm tra tải, cost, memory, migration, KMS/DB failover. | Profile KDF và tài nguyên gần production; chỉ dữ liệu giả/đã cho phép. |
| **Production** | Xử lý credential thật. | Chỉ profile được phê duyệt, secrets đúng môi trường, logging an toàn, giám sát và rollback. |

Không cho một biến như `DISABLE_MFA=true`, `SKIP_PASSWORD_VERIFY=true` hoặc `USE_FAST_HASH_FOR_TESTS=true` ảnh hưởng production chỉ do cấu hình nhầm. Những cờ test nguy hiểm nên **không có mặt trong đường chạy production**, hoặc được chặn bằng validation/policy triển khai.

### Kiểm soát quyền thay đổi

- Config có review và version; thay KDF policy, secret source, password constraints hay MFA là thay đổi bảo mật cần được phê duyệt.
- Chỉ một số vai trò được sửa production secrets/policy; áp dụng least privilege và audit.
- Không dùng file `.env` chứa pepper thật trong repository hay đính kèm ticket.
- Pin/kiểm tra version thư viện KDF, runtime và image; theo dõi advisory và sự thay đổi hành vi thư viện.
- Tách quyền **đọc secret**, **deploy code**, **thay policy** và **truy cập credential DB** khi kiến trúc cho phép.
- Cấu hình đang chạy phải có định danh phiên bản an toàn để phát hiện drift giữa region/node.

## 14. Canary, rollback và xử lý sự cố cấu hình

Một chiến lược release an toàn cần kiểm tra **hành vi trước khi mở rộng**:

```mermaid
flowchart TD
    A["Policy + config review"] --> B["Startup validation + unit tests"]
    B --> C["Integration và load test production-like"]
    C --> D{"Pass chức năng/bảo mật/tải?"}
    D -- "Không" --> X["Chặn release, sửa cấu hình"]
    D -- "Có" --> E["Deploy canary tỷ lệ nhỏ"]
    E --> F["Đo KDF latency/RSS, auth failures, rehash, MFA"]
    F --> G{"Canary ổn định?"}
    G -- "Không" --> H["Rollback có kiểm tra credential format"]
    G -- "Có" --> I["Mở rộng theo từng đợt"]
    I --> J["Theo dõi drift, errors và trạng thái migration"]
```

### Điều kiện rollback phải kiểm tra trước

1. **Reader compatibility:** bản rollback có verify được hash mới đã ghi hay không?
2. **Credential state:** migration/re-hash/đổi mật khẩu có dùng version/CAS tránh ghi đè dữ liệu mới không?
3. **Secret version:** khóa/pepper có cần cả version cũ và mới trong cửa sổ chuyển tiếp không?
4. **Storage format:** thay đổi schema có tương thích ngược không; rollback có gây mất metadata salt/cost không?
5. **Rate limiter/session:** những state phân tán cũ có còn hợp lệ và được xử lý an toàn không?
6. **Nguồn breach/MFA:** fallback có vô tình bỏ qua kiểm tra không?

**Không rollback mù** từ một bản tạo Argon2id mới sang một bản chỉ biết bcrypt rồi coi rollout đã “khôi phục thành công”. Nếu cần, rollback **traffic/feature flag writer** trong khi vẫn duy trì reader phiên bản mới cho mọi hash đã tồn tại.

### Runbook khi production báo lỗi KDF

| Dấu hiệu | Giả thuyết cần kiểm chứng | Xử lý ưu tiên |
| --- | --- | --- |
| **OOM kill tăng** | Memory cost × concurrency vượt RAM có thể cấp. | Giảm KDF in-flight theo phương án phê duyệt, điều chỉnh capacity; không vội hạ cost/hash scheme. |
| **Login thất bại sau deploy** | Reader không hiểu record mới/legacy, pepper key thiếu hoặc format parser đổi. | Dừng rollout, giữ log metadata, kiểm tra verifier tương thích và KMS, không fallback bỏ verify. |
| **Latency p99 tăng mạnh** | KDF queue, CPU throttle, DB pool, hash history hoặc cost mới. | Benchmark/trace an toàn, tăng capacity hoặc giảm song song có kiểm soát. |
| **Rehash tạo conflict** | Đồng thời đổi mật khẩu, reset, nhiều login. | CAS, không ghi đè, kiểm tra trạng thái sau conflict. |
| **Secret manager không khả dụng** | KMS outage, quyền không đủ, key version sai. | Fail closed và xử lý sự cố; không dùng khóa mẫu hoặc tắt pepper. |
| **Password xuất hiện trong log** | Middleware/body capture/APM/trace đang thu secret. | Ngăn tiếp tục thu thập, giới hạn truy cập, đánh giá rò rỉ và thu hồi theo incident process. |

## 15. Ma trận kiểm thử production readiness

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Writer profile hiện hành tạo hash cho cùng password hai lần | Hai salt/record khác nhau, đều verify được. |
| Config writer scheme bị sửa thành `sha256` | Startup/deploy bị chặn; không tạo password hash nhanh. |
| `ARGON2_MEMORY_COST_KIB` thiếu/sai kiểu | Startup validation thất bại, không dùng default yếu. |
| Record PHC sửa `m` thành giá trị cực lớn | Bị validator/profile allowlist từ chối trước KDF, không OOM. |
| Record legacy bcrypt/PBKDF2 được phép | Verifier đúng thuật toán, salt, cost; vẫn chịu rate limit/MFA. |
| Record không có salt hoặc scheme lạ | Fail closed và ghi lỗi nội bộ; không đăng nhập thành công. |
| Mật khẩu chứa Unicode, dấu cách, NUL hợp lệ theo policy | Quy tắc encoding nhất quán, không cắt/trim ngầm. |
| Mật khẩu input quá giới hạn byte | Bị từ chối có kiểm soát, không truncate hay tạo tải KDF lớn. |
| Nhiều login sai và nhiều request đổi mật khẩu đồng thời | KDF concurrency budget và rate limit hoạt động, RAM/CPU trong giới hạn đo. |
| Password đúng nhưng thiếu MFA | Không có session đủ quyền, pending challenge có TTL/rate limit. |
| Hai request dùng cùng recovery token | Tối đa một request tiêu thụ thành công; transaction nhất quán. |
| Đổi password và rehash cùng lúc | CAS không ghi đè password mới. |
| Mật khẩu mới thuộc breached blocklist | Từ chối theo policy, không lưu hash mới. |
| Breach lookup trả timeout/429 | `UNAVAILABLE`, không tự coi `NO_MATCH`. |
| Database/KMS lỗi khi verify | Không bypass password/pepper; có metric và phản hồi an toàn. |
| Có bản hash mới sau canary, cần rollback | Reader trên bản rollback vẫn verify được bản ghi mới. |
| Log/APM/proxy nhận canary password giả | Không thu thập secret ở thành công, thất bại và exception. |
| Khôi phục backup hash records | Verifier và metadata salt/cost vẫn dùng được trong môi trường cô lập. |
| Hai instance cấu hình khác nhau ngoài policy | Được phát hiện qua profile/version metadata và cảnh báo drift. |
| Deploy tắt MFA hoặc bật test-fast-hash | Bị config policy/release gate chặn. |

### Ví dụ kiểm thử cấu hình bằng Python (mang tính minh họa)

```python
from dataclasses import replace
import pytest


def example_config() -> PasswordHashConfig:
    return PasswordHashConfig(
        scheme="argon2id",
        memory_cost_kib=65536,
        time_cost=3,
        parallelism=1,
        salt_length=16,
        tag_length=32,
        max_kdf_jobs=4,
        reserved_kdf_memory_mib=320,
    )


def test_writer_policy_accepts_approved_profile():
    example_config().validate_for_example_deployment()


def test_writer_policy_rejects_fast_hash():
    with pytest.raises(ValueError):
        replace(example_config(), scheme="sha256").validate_for_example_deployment()


def test_writer_policy_rejects_no_memory_headroom():
    with pytest.raises(ValueError):
        replace(
            example_config(), max_kdf_jobs=5,
            reserved_kdf_memory_mib=320
        ).validate_for_example_deployment()
```

Mẫu này tham chiếu `PasswordHashConfig` ở phần trước và dùng thư viện `pytest`; chưa phải bộ test production đầy đủ. Những bài kiểm thử quan trọng nhất vẫn phải xác minh **KDF thật với cấu hình runtime thật**, các endpoint, trạng thái phân tán, rate limiter và khả năng rollback.

## 16. Các sai lầm thường gặp khi cấu hình production

| Sai lầm | Hệ quả | Hướng khắc phục |
| --- | --- | --- |
| Copy cấu hình `fast_hash_for_tests` từ dev. | Password mới có cost yếu hoặc dùng hash nhanh. | Production validation chặn các scheme/flags không được phép. |
| Chọn Argon2id `m,t,p` mà không đo RAM khi concurrent. | OOM, latency và nguy cơ DoS. | Benchmark, concurrency budget, load shedding, scaling. |
| Dùng cùng salt cấu hình cho tất cả tài khoản. | Hash cùng password có thể giống nhau, dễ tối ưu đoán nhiều account. | CSPRNG salt riêng cho từng record mới. |
| Lưu `SHA256(password)` như credential record vì API đã có MFA. | Offline guessing nhanh khi DB bị lấy cắp. | Password KDF thích hợp và salt; MFA là lớp bổ sung. |
| Đọc cost từ hash record và gọi KDF không kiểm tra. | Record lỗi/độc hại có thể gây cạn tài nguyên. | Schema/version/profile allowlist trước KDF. |
| Dùng writer profile mới nhưng reader cũ không đọc được. | Rollback hoặc traffic sang instance cũ làm login thất bại. | Reader-first rollout và compatibility test. |
| Rehash sau login rồi UPDATE không kiểm tra version. | Ghi đè lần đổi/reset mật khẩu đồng thời. | CAS/transaction và xử lý conflict. |
| Lỗi KMS khiến ứng dụng tự tắt pepper. | Đường xác minh bị downgrade, rủi ro bảo mật khó phát hiện. | Fail closed và runbook xử lý KMS. |
| Thông báo lỗi chứa account/hash scheme. | Dò tồn tại tài khoản và lộ cấu trúc nội bộ. | Phản hồi chung, metadata chi tiết chỉ trong log an toàn. |
| Không có rate limit KDF vì đã bật MFA. | Request password sai vẫn làm cạn CPU/RAM. | Giới hạn trước KDF và MFA limiter riêng. |
| Health endpoint in toàn bộ env để kiểm tra config. | Lộ pepper/key/token vào hệ thống giám sát. | Chỉ hiển thị non-secret policy version và trạng thái. |
| Reverse proxy/APM ghi plaintext password dù app không log. | Rò bí mật trong kho log ngoài kiểm soát trực tiếp của app. | Review mọi điểm TLS termination, body capture và telemetry. |
| Bật `DISABLE_MFA` tạm thời để cứu release. | Hạ bảo vệ trong lúc sự cố, có thể thành trạng thái kéo dài. | Thiết kế recovery và rollback phù hợp, có phê duyệt rủi ro. |
| Coi `git diff` cấu hình giống runtime state. | Drift trên pod/region không bị phát hiện. | Runtime metadata không bí mật, attest/policy check và alert. |
| Backup hash DB nhưng không kiểm tra key version/restore. | Không xác minh được password sau disaster recovery. | Restore drill và quản lý secrets/pepper version. |

## 17. Tình huống thực hành

**Tình huống A — Argon2id đúng thuật toán, sai đơn vị.** Developer dự định cấu hình 64 MiB nhưng biến được thư viện hiểu bằng KiB; giá trị gửi vào là `64`.

*Phân tích:* Tham số không còn phản ánh security profile đã chọn. Phải dùng tên `memory_cost_kib`, validation chính xác theo profile và test tạo PHC record trước deploy.

**Tình huống B — Nhiều request KDF làm container OOM.** Profile dùng 64 MiB, một worker xử lý 16 phép verify đồng thời trên container RAM hạn chế.

*Phân tích:* Chỉ riêng memory chủ đạo của KDF có thể lên gần **1 GiB**, chưa kể overhead. Giới hạn KDF in-flight, benchmark và scaling; không giảm ngay thuật toán/cost khi chưa đánh giá phương án khác.

**Tình huống C — Writer mới, reader cũ.** Một instance bắt đầu ghi Argon2id PHC, instance khác đang chạy bản trước chỉ nhận bcrypt.

*Phân tích:* Người dùng có thể đăng nhập thành công ở instance mới rồi thất bại ở instance cũ. Cần reader-first rollout, kiểm tra mixed-version cluster và rollback compatibility.

**Tình huống D — Không kết nối được secret manager.** Dịch vụ dùng pepper nhưng khi KMS timeout, code thử xác minh hash không pepper để “giữ uptime”.

*Phân tích:* Đây là lỗi downgrade. Phải fail closed, trả lỗi phù hợp, cảnh báo vận hành và phục hồi KMS; không bỏ pepper tự động.

**Tình huống E — Login đúng password nhưng không qua MFA.** API tạo session đầy đủ ở bước password, frontend mới mở màn hình OTP.

*Phân tích:* MFA chỉ còn là giao diện. Backend phải giữ pending state quyền tối thiểu và chỉ cấp session sau khi proof MFA được verify.

**Tình huống F — Thay mật khẩu đồng thời với rehash.** Một request login nâng hash cũ, còn request khác hoàn tất reset mật khẩu.

*Phân tích:* Nếu UPDATE không có version, rehash có thể ghi đè password người dùng vừa đặt. Dùng CAS/hash version và không retry mù khi conflict.

**Tình huống G — Logger ghi request body trên lỗi 500.** Endpoint đổi mật khẩu có `old_password` và `new_password`; APM tự thu payload khi KDF timeout.

*Phân tích:* Ứng dụng dù dùng Argon2id vẫn đang rò plaintext. Tắt body capture, scrub trước khi telemetry, kiểm thử canary trên các đường lỗi và xử lý log đã thu theo quy trình sự cố.

**Tình huống H — Nhóm vận hành rollback binary nhưng không rollback được credential format.** Sau canary, một phần tài khoản đã có Argon2id records; binary cũ không có verifier tương ứng.

*Phân tích:* Rollback có thể khiến account bị khóa. Cần giữ reader tương thích, xác định quy tắc rollback writer, thực hiện rehearsal và không cố đổi prefix/thuật toán của hash cũ.

**Tình huống I — Cấu hình production khác giữa hai vùng.** Region A dùng `m=65536,t=3`, region B dùng `m=8192,t=1` để giảm latency.

*Phân tích:* Tài khoản mới có mức bảo vệ không nhất quán và region B vi phạm policy. Cần cấu hình tập trung có review, startup validation, metric profile writer **không bí mật**, cảnh báo drift và quy trình sửa an toàn.

## 18. Checklist chốt release

- [ ] Có **security policy được phê duyệt** và người chịu trách nhiệm thay đổi cấu hình.
- [ ] Production writer chỉ dùng KDF/phiên bản được phép; không tồn tại fallback MD5/SHA-1/SHA-256 để lưu password.
- [ ] Argon2id/scrypt/bcrypt/PBKDF2 được cấu hình bằng profile đã benchmark; hiểu đơn vị cost và compatibility.
- [ ] Salt do CSPRNG tạo độc lập cho mỗi hash mới; PHC/MCF hoặc schema lưu đủ algorithm, version, params, salt và digest.
- [ ] Verifier có allowlist cho record hiện tại/legacy; kiểm tra size/cost trước KDF; lỗi bất thường fail closed.
- [ ] Thử input Unicode, whitespace, kích thước và giới hạn bcrypt byte; không trim/truncate âm thầm.
- [ ] KDF concurrency/CPU/RAM/rate limit đã thử dưới tải đúng container và node production-like.
- [ ] Pepper/key nếu dùng được quản lý qua KMS/secret manager, phân quyền và key version; lỗi đọc khóa không bypass.
- [ ] Đăng ký/đổi/reset và mọi credential writer đều thực thi chính sách mật khẩu mới, breach screening phù hợp.
- [ ] Login không tiết lộ account, có throttling và không cấp phiên đầy đủ trước MFA khi policy yêu cầu.
- [ ] Recovery token, reset token, backup code có entropy, scope, TTL/single-use và rate limit tương ứng.
- [ ] Đổi password/rehash/history update dùng CAS/transaction và đã test race condition.
- [ ] TLS, cookie, CSRF, session rotation/revocation và step-up được kiểm thử end-to-end.
- [ ] Log/APM/gateway/CI không thu password, full hash, pepper, OTP, recovery code, session token hoặc URL reset đầy đủ.
- [ ] Runtime validation chặn config thiếu/sai/yếu, môi trường production không bật test bypass flags.
- [ ] Đã có metadata cấu hình **không chứa secret** để phát hiện drift và theo dõi profile qua instance/region.
- [ ] Deploy theo reader-first khi nâng hash format, canary có giám sát và rollback đã thử với hash mới đã ghi.
- [ ] Backup, restore, key rotation, KMS outage, DB outage và xử lý leak được diễn tập.
- [ ] Release report ghi rõ kết quả **đạt/chưa đạt**, rủi ro còn lại, chủ sở hữu và hành động sau phát hành.

## 19. Ghi nhớ

**Kiểm tra cấu hình production không dừng ở việc nhìn thấy “Argon2id enabled”.** Cần xác minh profile thực tế, salt, verifier legacy, ngân sách CPU/RAM, khả năng cập nhật nguyên tử, bảo vệ MFA/recovery, secrets, logs, nhiều instance và phương án rollback. Một chỗ cấu hình yếu có thể vô hiệu hóa những phần code được viết đúng.

Điểm cốt lõi là **không đánh đổi im lặng tính bảo mật lấy tính sẵn sàng**: khi KDF, KMS, dữ liệu hash hoặc nguồn breach gặp lỗi, hệ thống phải có trạng thái và policy rõ ràng; không tự cho qua password, hạ cost hoặc tắt MFA. Triển khai có thể kiểm chứng, đo tải và phục hồi được mới biến password hashing an toàn thành **khả năng vận hành thực tế**.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn Argon2id/bcrypt/scrypt/PBKDF2, salt, work factor, pepper và migration.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, reauthentication, thông báo lỗi và bảo vệ luồng đăng nhập.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — hoàn tất MFA, enrollment và recovery.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — token reset, rate limit và bảo vệ quy trình khôi phục.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý bí mật/khóa và vòng đời.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — tránh ghi dữ liệu nhạy cảm trong log.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — chính sách bí mật xác thực và bảo đảm xác thực.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — thuật toán, tham số và cấu trúc Argon2.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — thao tác hash/verify và kiểm tra nhu cầu rehash.
