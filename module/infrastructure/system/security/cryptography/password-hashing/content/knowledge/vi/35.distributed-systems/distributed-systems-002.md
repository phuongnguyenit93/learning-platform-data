# Đồng nhất cấu hình

**Đồng nhất cấu hình** (*configuration consistency*) trong hệ thống password hashing phân tán là việc bảo đảm những thành phần cùng phục vụ một chức năng xác thực hiểu và áp dụng **cùng hợp đồng bảo mật**, dù chúng chạy trên nhiều tiến trình, container, máy chủ, vùng địa lý hoặc phiên bản phần mềm đang triển khai xen kẽ. Hợp đồng đó gồm **chính sách tạo password hash mới**, **danh sách định dạng được phép xác minh**, **quy tắc chuyển Unicode thành byte**, **quản lý pepper/secret**, **giới hạn chi phí KDF**, **quy trình nâng cấp** và các kiểm soát đăng nhập liên quan.

Bài thuộc chương **Hệ thống phân tán** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu của module là lưu và xác minh mật khẩu trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing một chiều với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành salt riêng, điều chỉnh cost, nâng cấp hash và bảo vệ luồng đăng nhập. Khi mở rộng từ một auth server thành nhiều replica hoặc nhiều vùng, những cơ chế đó không còn là lựa chọn trong một file cấu hình đơn lẻ: **nhiều phiên bản dịch vụ có thể cùng tạo và xác minh password record**.

> **Nguyên tắc trọng tâm:** cần thống nhất **policy cho các bản ghi mới** và **khả năng hiểu các bản ghi cũ**, nhưng **không** lấy policy mới áp đè lên salt/cost đã lưu của một password hash cũ. Mỗi record phải có đủ metadata để được xác minh đúng. Một node chưa được hỗ trợ policy mới không nên phát hành record mới; một node dùng policy cũ không được **rehash xuống mức bảo vệ yếu hơn** sau khi node khác đã nâng cấp.

## 1. Từ một auth server tới nhiều replica: điều gì thay đổi?

Một ứng dụng ban đầu có một process đăng nhập:

```text
Client -> Auth service -> Password database
                |
          KDF config duy nhất
```

Khi tăng thành nhiều instance:

```mermaid
flowchart TB
    C["Client / password manager"] --> G["Gateway / load balancer"]
    G --> A["Auth node A: release r4"]
    G --> B["Auth node B: release r4"]
    G --> D["Auth node C: release r3"]
    A --> DB[("Password record store")]
    B --> DB
    D --> DB
    A --> K["Secret manager / KMS"]
    B --> K
    D --> K
    A --> R[("Distributed rate limiter")]
    B --> R
    D --> R
```

Đối với cùng một tài khoản, request có thể đến node A hôm nay, node C vài giây sau và node B khi người dùng đặt lại mật khẩu. Nếu các node:

- Tạo hash với **thuật toán hoặc tham số khác nhau**;
- Chọn **Unicode normalization** hoặc encoding khác nhau;
- Không biết **định dạng PHC/bcrypt/legacy** mà node khác vừa ghi;
- Dùng **pepper key khác** hoặc không truy cập được key version đã lưu;
- Tự động rehash theo cost mặc định riêng của từng instance;
- Có hạn mức KDF, fallback lỗi hoặc quy trình reset không đồng nhất;

thì có thể xuất hiện **đăng nhập lúc được lúc không**, mất khả năng khôi phục, downgrade bảo mật, khóa tài khoản do rehash đua nhau hoặc DoS khi một node nhận cost ngoài ngân sách.

**Đồng nhất không có nghĩa mọi node phải thực thi phép KDF trong cùng số mili-giây.** Máy khác nhau có thể nhanh/chậm khác nhau. Điều cần giống nhau là **quy tắc đọc/ghi record, điều kiện chấp nhận, giới hạn bảo mật và thứ tự rollout**, trong khi ngưỡng concurrency của từng loại máy có thể khác để phù hợp tài nguyên.

## 2. Phân biệt bốn loại “cấu hình” dễ bị trộn lẫn

Không phải mọi giá trị liên quan đến password KDF đều phải bằng nhau trên mọi record.

| Loại trạng thái/cấu hình | Ví dụ | Cần đồng nhất như thế nào? |
| --- | --- | --- |
| **Current creation policy** | Khi tạo hash mới dùng Argon2id, `m=65536 KiB, t=3, p=1` | Các node **được phép tạo record mới** phải theo chính sách phát hành đã định; rollout có kiểm soát |
| **Per-record verification metadata** | Record cũ `bcrypt $2b$12$...` hoặc Argon2id `m=32768` | Verifier dùng **đúng metadata của record**, không thay bằng cost mới |
| **Accepted verification profiles** | Chấp nhận `argon2id-v2`, `bcrypt-v1`, `pbkdf2-sha256-v1` ở chế độ verify-only | Fleet phục vụ login phải nhận diện được format đang có, theo allowlist/guard thống nhất |
| **Operational capacity guards** | KDF slots = 4 trên node RAM thấp, = 8 trên node RAM cao; input/max work | Có thể **khác theo năng lực node** nhưng phải đáp ứng mức bảo vệ và ngân sách đã phê duyệt |

Ngoài ra, **secret** như pepper key không phải “cost parameter”; **salt** là ngẫu nhiên riêng từng password hash, tuyệt đối **không** cần bằng nhau giữa các node hay tài khoản.

### Ví dụ quan trọng

Giả sử chính sách mới của ứng dụng là Argon2id `m=65536`. Một tài khoản được tạo năm trước có PHC:

```text
$argon2id$v=19$m=32768,t=3,p=1$<salt-cu>$<tag-cu>
```

Node A và B đều dùng current creation policy `m=65536`, nhưng **cả hai vẫn phải verify record trên bằng `m=32768` và salt cũ**. Sau khi mật khẩu đúng, node được phép rehash thành `m=65536` với **salt mới**, cập nhật có điều kiện. Nếu node B cố thay `m=32768` trong chuỗi record thành `m=65536` mà không chạy lại KDF, tag cũ không còn phù hợp.

**Kết luận:** sự không đồng nhất hợp lệ giữa **các record theo thời gian** không phải configuration drift. Drift nguy hiểm xảy ra khi **node có cùng vai trò/phạm vi chính sách** tạo hoặc xử lý record trái với hợp đồng hệ thống.

## 3. Threat model cho configuration drift

Đồng nhất cấu hình là yêu cầu bảo mật, không chỉ là yêu cầu DevOps. Những kịch bản điển hình:

| Sự cố | Hệ quả | Nguyên nhân thường gặp |
| --- | --- | --- |
| Một pod dùng bcrypt cost 10, pod khác cost 12 | Hash mới yếu/khác cost tùy nơi tạo | Biến môi trường khác, release cũ |
| Node cũ chỉ hiểu bcrypt; node mới tạo Argon2id | Đăng nhập thành công/thất bại tùy replica | Bật ghi format mới trước khi nâng verifier toàn fleet |
| Node A dùng NFC, B dùng raw UTF-8 | Mật khẩu có dấu đôi khi không khớp | Library hoặc text-profile config khác |
| Node A có pepper key v2, B chưa được cấp quyền | Một số hash không verify ở B | Secret rollout/KMS ACL sai |
| Node cũ gọi `check_needs_rehash` theo cost cũ | Hash mạnh bị ghi lại thành hash yếu | Không có chính sách chống downgrade |
| Node nhận PHC có `m` cực lớn và không validate | Cạn RAM/CPU, ảnh hưởng cả cluster | Trust metadata mù quáng |
| Redis rate limiter và fallback policy khác giữa node | Attacker tìm đường có nhiều lượt đoán hơn | Config guard phân tán không thống nhất |
| Một vùng không cập nhật policy sau khi rollback | Record mới hoặc hành vi xác thực khác nhau giữa vùng | Thiếu cơ chế tương thích đa vùng |

### Drift không nhất thiết do kẻ tấn công chủ động

Configuration drift có thể đến từ:

1. Deployment không đồng bộ, rolling upgrade hoặc canary.
2. ConfigMap/secret mount hoặc cache không được reload nhất quán.
3. Environment override khác ở từng cluster/vùng.
4. Thư viện Argon2/bcrypt/PBKDF2 hoặc phiên bản Unicode khác nhau.
5. Đội vận hành thay cost “tạm” ở một node để xử lý tải.
6. KMS key version/permission chỉ được cấp ở một phần fleet.
7. Rollback binary sau khi schema/record format mới đã được ghi.

**Không phải mọi drift đều có thể tự động suy ra từ phiên bản container**: cùng image nhưng biến môi trường, secret ref, feature flag và thư viện hệ thống khác vẫn có thể cho hành vi khác.

## 4. Tách creation policy khỏi verifier policy

Một thiết kế bền vững dùng hai chính sách độc lập:

**Creation policy:** chỉ định cách tạo password hash **hiện hành** khi đăng ký, đổi mật khẩu, đặt lại mật khẩu hoặc rehash đủ điều kiện.

**Verification policy:** chỉ định **danh sách định dạng lịch sử được phép** và bộ giới hạn tài nguyên/đầu vào cho từng định dạng khi user đưa mật khẩu ứng viên.

```text
                     Password request
                            |
                            v
                    Read stored record
                            |
                            v
                Identify scheme and profile
                            |
                            v
               Validate record and KDF budget
                            |
                            v
                  Verify using OLD metadata
                         /           \
                       fail          match
                        |              |
                   no session          v
                                rehash eligible?
                                   /      \
                                  no      yes
                                  |        |
                                  |   CURRENT creation policy
                                  |   + NEW CSPRNG salt
                                  |        |
                                  |   CAS record update
                                  \      /
                                   v    v
                              MFA/session policy
```

**Không dùng creation policy để quyết định record cũ “có đúng mật khẩu” hay không.** Record cũ đã được tính từ salt/cost/encoding riêng. Tương tự, **không dùng legacy verification policy để phát hành hash mới**: nếu một adapter bcrypt chỉ dành để verify, nó không được gọi từ signup hoặc reset.

### Quy tắc ở mọi node

- **Verify:** metadata lưu trong DB → kiểm tra schema/cost → một verifier tương ứng.
- **Create:** policy hiện hành đã được phê duyệt → salt riêng từ CSPRNG → encoded hash mới.
- **Rehash:** chỉ khi verify đúng, profile đủ điều kiện, policy mục tiêu **được phép nâng cấp** và ghi bằng CAS.
- **Error:** KDF không khả dụng hoặc record không hợp lệ phải fail closed; không đổi sang `SHA256(password)` hoặc bỏ pepper để giữ login.

## 5. Một hợp đồng cấu hình minh họa

Cấu hình nên có **định danh policy rõ, cấu trúc kiểm tra được và ràng buộc phiên bản**. Mẫu YAML dưới đây chỉ dùng để giải thích ý tưởng, **không phải schema của một framework cụ thể**:

```yaml
auth_password:
  config_schema_version: 2
  rollout_epoch: 17
  current_creation_policy: argon2id-v4

  creation_policies:
    argon2id-v4:
      scheme: argon2id
      version: 19
      memory_cost_kib: 65536
      time_cost: 3
      parallelism: 1
      salt_length_bytes: 16
      hash_length_bytes: 32
      text_profile: nfc-utf8-v1
      pepper_strategy: none

  accepted_verifiers:
    - profile_id: argon2id-v4
      mode: verify_and_rehash_if_older
    - profile_id: argon2id-v3
      mode: verify_only
    - profile_id: bcrypt-v1
      mode: verify_only
    - profile_id: scrypt-v1
      mode: verify_only
    - profile_id: pbkdf2-sha256-v1
      mode: verify_only

  resource_guards:
    max_request_body_bytes: 8192
    max_password_utf8_bytes: 1024
    max_encoded_record_bytes: 4096
    max_kdf_inflight_per_instance: 6
    max_waiting_kdf_requests: 24

  behavior:
    unknown_scheme: deny
    verifier_infrastructure_error: deny
    allow_downgrade_rehash: false
    rehash_write: compare_and_swap
```

**Lưu ý về ý nghĩa của cấu hình:**

1. `rollout_epoch` là **version quản lý triển khai**, không phải phiên bản Argon2 trong PHC. Có thể tăng epoch khi thay nội dung policy được phê duyệt.
2. `creation_policies` chỉ mô tả chính sách được phép phát hành; các cấu hình legacy đầy đủ cần nằm ở **bộ định nghĩa verifier** được kiểm soát.
3. `accepted_verifiers` không có nghĩa mọi record được thử lần lượt; mỗi record chọn **một verifier** theo scheme/profile hợp lệ.
4. `pepper_strategy: none` là trường hợp **không dùng pepper** trong ví dụ; nếu dùng pepper thì tham chiếu secret/key ID, không nhét secret vào YAML.
5. `max_kdf_inflight_per_instance` là **trần tài nguyên minh họa**, có thể thay theo phần cứng. Nó không tự giới hạn số request trên toàn cluster.
6. Các con số `m/t/p`, giới hạn và cost chỉ minh họa; cần benchmark và đối chiếu yêu cầu an toàn đang áp dụng.

### Config không thay metadata của password record

Nếu bản ghi cũ dùng Argon2id `m=32768`, config mới ghi `m=65536` **không thay đổi record cũ**. Verifier vẫn phải đọc đúng `m=32768` của PHC; chỉ **sau verify thành công** và kiểm tra chính sách mới tạo record với `m=65536`.

## 6. Bản ghi tự mô tả giúp các node verify nhất quán

Một encoded hash nên chứa hoặc tham chiếu đủ thông tin để tái hiện phép tính:

| Thuật toán | Thông tin cần verify | Ghi chú khi chạy đa node |
| --- | --- | --- |
| **Argon2id** | Scheme/version, `memory_cost` (KiB), `time_cost`, `parallelism`, salt, tag | PHC thường mang metadata; mọi node phải hỗ trợ biến thể `argon2id` cần đọc |
| **bcrypt** | Prefix/variant, cost, salt và hash encoded | Cần thư viện tương thích prefix và hành vi giới hạn 72 byte legacy |
| **scrypt** | `N`/`r`/`p`, `dklen`, salt, digest và text profile | API cấp thấp thường không tạo record format chung; ứng dụng phải version hóa |
| **PBKDF2-HMAC** | PRF, iterations, `dklen`, salt, digest và text profile | Không thay iterations cũ bằng current default; quản lý PRF allowlist |

Ví dụ PHC minh họa:

```text
$argon2id$v=19$m=65536,t=3,p=1$<base64-salt>$<base64-tag>
```

`m=65536` thường biểu diễn **KiB**, tức **64 MiB**, không phải 65536 byte. Việc tạo hash với salt mới cho mỗi lần đổi mật khẩu làm hai record có cùng password **thường cho tag khác nhau**. Điều này là đúng; **không cố tạo cùng salt trên mọi node để “đồng nhất hash”**.

### Cẩn thận với output format giữa thư viện

Nhiều thư viện Argon2 dùng PHC, nhưng không phải mọi thư viện phiên bản cũ đều hỗ trợ cùng cách parse, charset, giới hạn hoặc biến thể. Một `PasswordHasher` có thể nhận `str` và tự encode UTF-8; API cấp thấp có thể yêu cầu `bytes`. Tránh băm đôi hoặc encode khác giữa Python, Java, Go, Node.js.

**Không chỉ so tên thuật toán.** Cần test **record thật theo định dạng giả lập** qua mọi phiên bản runtime đang được hỗ trợ. Với bcrypt, kiểm tra `$2a$`/`$2b$` và lịch sử cắt 72 byte; với PBKDF2/scrypt custom, kiểm tra JSON/schema, Base64, kiểu số nguyên, độ dài salt/tag và PRF.

## 7. Unicode/UTF-8 là cấu hình phân tán, không chỉ vấn đề UI

Mật khẩu là chuỗi Unicode đối với người dùng, nhưng password KDF xử lý **byte**. Hai node áp dụng pipeline khác nhau có thể không tạo cùng byte từ cùng dữ liệu hiển thị.

```text
Node A: Unicode -> NFC -> UTF-8 -> KDF
Node B: Unicode -> raw UTF-8 ------> KDF

"café" dựng sẵn    : c a f U+00E9
"cafe" + dấu sắc  : c a f e U+0301

Trước NFC: byte khác nhau.
Sau NFC: nhiều trường hợp tương đương chuẩn tắc trở về byte giống nhau.
```

**Quy tắc:**

1. Xác định `text_profile` cho **từng thế hệ password record**: ví dụ `raw-utf8-v1`, `nfc-utf8-v1`. Không chọn ngẫu nhiên theo node hoặc thiết bị.
2. Khi verify, thực hiện đúng profile đã lưu; khi tạo hash mới, dùng profile hiện hành đã được phê duyệt.
3. Không tự `lower()`, `casefold()`, `trim()`, bỏ dấu tiếng Việt hay NFKC vì “cho dễ đăng nhập” khi không có chính sách rõ. Những biến đổi có thể hợp nhất các chuỗi bí mật khác nhau.
4. Tránh decoder dùng `ignore`/`replace` làm mất hoặc đổi ký tự; nhận UTF-8 hợp lệ và thống nhất xử lý malformed Unicode.
5. Đặt **giới hạn byte** sau khi áp dụng profile. Với bcrypt, 72 **byte** không phải 72 ký tự; emoji có thể dùng 4 byte UTF-8.
6. Kiểm tra version Unicode/runtime khi nâng thư viện hoặc phát hành mobile/backend mới, nhất là với dữ liệu lịch sử.

### Ví dụ kiểm thử cross-runtime

```python
import unicodedata

composed = "caf\u00e9"
decomposed = "cafe\u0301"

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert (
    unicodedata.normalize("NFC", composed).encode("utf-8")
    == unicodedata.normalize("NFC", decomposed).encode("utf-8")
)
```

Trong ứng dụng thật, test nên gồm **tiếng Việt có dấu, emoji, ký tự kết hợp, khoảng trắng, 72-byte boundary bcrypt** và dữ liệu test không nhạy cảm. Không ghi byte mật khẩu người dùng thật vào log để điều tra Unicode mismatch.

## 8. Salt phải ngẫu nhiên riêng, còn pepper phải truy cập nhất quán

Hai thành phần này rất khác nhau trong triển khai phân tán.

### Salt: không được làm giống nhau giữa các node

Salt là giá trị ngẫu nhiên **riêng từng password hash**, thường **không bí mật**. Mỗi node khi tạo hash mới phải dùng **CSPRNG** đáng tin, tạo salt mới hoặc để thư viện password KDF tạo. Khi verify, node lấy salt từ password record. Không được:

- Cấu hình một biến môi trường `GLOBAL_SALT` dùng chung mọi người;
- Tạo salt bằng username, ngày giờ, IP hoặc node ID;
- Dùng lại salt cũ khi **tạo hash thay thế** chỉ vì muốn output giống bản trước;
- Cố đồng bộ bộ sinh ngẫu nhiên giữa các node để hai lần tạo hash trùng nhau.

**Sự khác nhau của salt giữa record là yêu cầu an toàn**, không phải cấu hình bị lệch.

### Pepper: cùng chiến lược, đúng key version

Pepper là secret phía server **không** lưu cùng password hash. Nếu hệ thống sử dụng sơ đồ pepper đã được đánh giá, mọi node xác minh record liên quan phải có khả năng thực hiện **đúng chiến lược và key version**. Điều này không nhất thiết có nghĩa mỗi node giữ raw pepper trong RAM: có thể dùng KMS/HSM hoặc một dịch vụ giữ khóa với hợp đồng API được kiểm soát.

| Thành phần | Đồng nhất cần đạt | Rủi ro |
| --- | --- | --- |
| Pepper strategy/version | Record biết cách dùng key tương ứng | Đổi trình tự HMAC/KDF làm mọi verify sai |
| Pepper key ID | Từng record/chính sách biết version cần tìm | Node gọi nhầm key hoặc không có quyền |
| KMS IAM/ACL | Mọi node được phép phục vụ record phải có quyền cần thiết | Login thành công ở vùng A, lỗi ở vùng B |
| Rotation state | Key cũ còn được giữ theo lịch migration | Xóa key cũ trước khi record được nâng khiến user bị khóa |
| Failure policy | Không bỏ qua pepper khi secret service lỗi | Fail-open có thể phá tính đúng đắn scheme |

**Không dùng pepper như “mật khẩu chung” nối tùy ý vào input** mà thiếu thiết kế. Không log pepper, không gắn raw pepper vào config fingerprint hoặc metrics, và không gửi secret qua broker để nhân bản “cho đồng nhất”.

## 9. Quản lý cấu hình tập trung không đồng nghĩa mọi node cập nhật tức thì

Một nguồn quản lý chính sách tập trung (version-controlled config, GitOps, service configuration hoặc control plane) giúp giảm drift, nhưng khi triển khai phân tán vẫn có:

- **Propagation delay:** node này thấy version mới trước node khác.
- **Cache TTL/hot reload:** một số process dùng policy đã cache dù file config được thay.
- **Restart requirement:** thư viện hoặc worker pool chỉ đọc cấu hình khi khởi động.
- **Partial deployment:** chỉ một phần node nhận feature flag hoặc secret.
- **Network partition:** vùng bị cô lập có thể không nhận cập nhật mới.
- **Rollback:** phiên bản application cũ có thể không hiểu schema config mới.

Một thiết kế ổn định nên tạo **snapshot cấu hình bất biến cho vòng đời request**, có version rõ. Không đọc lại một nửa policy giữa lúc đang hash:

```text
Request bắt đầu -> lấy PolicySnapshot(version=17)
       |
       +-- validate/create/verify theo snapshot + record metadata
       |
Request kết thúc

Control plane phát version=18 giữa request
       |
       +-- node xác nhận/áp ở điểm chuyển đổi được quản lý
       +-- request mới dùng version=18 sau khi node sẵn sàng
```

**Config consistency không phải sự nhất quán của password database**: ngay cả khi policy snapshot đồng nhất, các bản ghi user được nhân bản bất đồng bộ giữa vùng vẫn có thể cũ/mới khác nhau. Hai vấn đề cần thiết kế **riêng**.

## 10. Gắn version, kiểm tra drift và không công khai secret

Mỗi node có thể xuất metadata vận hành về **policy snapshot đang áp dụng**:

```json
{
  "service": "auth-service",
  "release": "r42",
  "config_schema_version": 2,
  "rollout_epoch": 17,
  "current_creation_policy": "argon2id-v4",
  "accepted_verifier_set": "legacy-set-2026-q4",
  "text_profile": "nfc-utf8-v1",
  "pepper_strategy_id": "pepperless-current",
  "config_digest": "sha256-of-canonical-public-policy",
  "readiness": "ready"
}
```

Đây là **JSON minh họa**, không phải response public endpoint. Các thông tin này nên được cung cấp qua **trang giám sát nội bộ có kiểm soát quyền**, không để một client Internet dùng để dò thuật toán của tài khoản.

### Config digest tính trên cái gì?

Một fingerprint có thể được tạo bằng `SHA-256` trên **cấu hình không bí mật đã chuẩn hóa thứ tự trường**, chẳng hạn scheme, cost, text profile, danh sách verifier và guardrails chính sách. Nó giúp phát hiện node đang dùng cấu hình **khác nhau**, nhưng:

- **Không được đưa raw pepper, API key hoặc credential KMS** vào dữ liệu để hash/log.
- **Digest không tự xác thực nguồn gốc config**: attacker có thể thay cả file lẫn digest nếu không có cơ chế tin cậy. Cần chữ ký, phân quyền, GitOps approval hoặc kênh phân phối được bảo vệ.
- Nếu mỗi node có **capacity limits** được phép khác nhau theo lớp phần cứng, nên tách digest **security policy chung** khỏi digest **resource capacity profile**, tránh báo drift giả.
- Một digest bằng nhau cũng không bảo đảm thư viện KDF hai bản build xử lý input hệt nhau; cần test tương thích.

**Version/epoch không phải phép so sánh độ mạnh giữa thuật toán.** `argon2id-v4` có thể được tổ chức phê duyệt thay cho `bcrypt-v3`, nhưng không thể kết luận mật mã chỉ từ số hậu tố. Phải có **transition policy** rõ ràng.

## 11. Readiness gate: node không tương thích không được nhận traffic tạo hash

Node nên kiểm tra cấu hình **khi khởi động** và trước khi báo `ready`:

1. Schema config có hợp lệ, phiên bản được hỗ trợ, không có trường bắt buộc thiếu?
2. `current_creation_policy` có đúng một giá trị được chấp thuận, các tham số KDF có nằm trong profile đã benchmark?
3. Mọi verifier cần thiết cho tập record hiện đang được hỗ trợ đã được cài đặt?
4. Text profile và Unicode handling của ứng dụng có phù hợp chính sách?
5. Pepper/KMS key ID cần cho các luồng được phép đã được provision và có quyền truy cập theo điều kiện vận hành?
6. Giới hạn RAM/CPU/concurrency có phù hợp memory limit/container và được thực thi?
7. Những biến môi trường/feature flag có mâu thuẫn giữa creation và verification policy?
8. Policy version đang chạy có được rollout coordinator cho phép nhận **login, signup, reset** không?

**Không nhất thiết phải làm toàn service unavailable nếu một dependency không cần thiết cho mọi action bị lỗi.** Có thể tách readiness theo chức năng hoặc để node chỉ nhận các request an toàn trong degraded mode theo kiến trúc. Tuy nhiên, với một tác vụ cần pepper/MFA mà dependency đang lỗi, phải **fail closed cho tác vụ đó**; không tự bỏ qua bước bảo mật.

Nếu node không thể đọc định dạng hash mới mà một node khác đã bắt đầu tạo, **không để node ấy nhận login cho những record đó** rồi trả “sai mật khẩu” giả. Cần triển khai verifier trước, hoặc có routing/migration gate được thiết kế rõ cho giai đoạn quá độ.

## 12. Ví dụ Python: policy snapshot bất biến và kiểm tra cấu hình

Một hướng triển khai là tải cấu hình đã được phát hành từ kênh tin cậy, **validate một lần ở startup**, rồi truyền một đối tượng **bất biến** vào các thành phần tạo hash hoặc xác minh. Ví dụ dưới đây không yêu cầu KDF để thấy rõ phần quản lý chính sách:

```python
from dataclasses import dataclass
from hashlib import sha256
import json


@dataclass(frozen=True)
class Argon2CreationPolicy:
    policy_id: str
    algorithm: str
    memory_cost_kib: int
    time_cost: int
    parallelism: int
    salt_len_bytes: int
    tag_len_bytes: int
    text_profile: str


@dataclass(frozen=True)
class PolicySnapshot:
    rollout_epoch: int
    creation: Argon2CreationPolicy
    accepted_profiles: frozenset[str]
    max_password_bytes: int
    max_kdf_inflight: int


def validate_snapshot(p: PolicySnapshot) -> None:
    if type(p.rollout_epoch) is not int or p.rollout_epoch <= 0:
        raise ValueError("invalid rollout_epoch")
    if p.creation.algorithm != "argon2id":
        raise ValueError("unsupported current algorithm")
    if p.creation.policy_id not in p.accepted_profiles:
        raise ValueError("current policy must be verifiable")
    if p.creation.text_profile != "nfc-utf8-v1":
        raise ValueError("unsupported creation text profile")
    for x in (
        p.creation.memory_cost_kib,
        p.creation.time_cost,
        p.creation.parallelism,
        p.creation.salt_len_bytes,
        p.creation.tag_len_bytes,
        p.max_password_bytes,
        p.max_kdf_inflight,
    ):
        if type(x) is not int:
            raise TypeError("policy numbers must be integers")

    # Các dải minh họa cho môi trường đã benchmark, không là chuẩn chung.
    if not (16384 <= p.creation.memory_cost_kib <= 262144):
        raise ValueError("memory outside approved range")
    if not (1 <= p.creation.time_cost <= 10):
        raise ValueError("time_cost outside approved range")
    if not (1 <= p.creation.parallelism <= 8):
        raise ValueError("parallelism outside approved range")
    if not (16 <= p.creation.salt_len_bytes <= 32):
        raise ValueError("salt length outside approved range")
    if not (16 <= p.creation.tag_len_bytes <= 64):
        raise ValueError("tag length outside approved range")
    if not (1 <= p.max_password_bytes <= 4096):
        raise ValueError("input limit outside approved range")
    if not (1 <= p.max_kdf_inflight <= 32):
        raise ValueError("concurrency outside approved range")


def public_policy_digest(p: PolicySnapshot) -> str:
    # KHÔNG truyền pepper, API key, reset token hoặc mật khẩu vào đây.
    # Chuẩn hóa trường không bí mật để so cấu hình giữa các node.
    value = {
        "epoch": p.rollout_epoch,
        "policy_id": p.creation.policy_id,
        "algorithm": p.creation.algorithm,
        "m": p.creation.memory_cost_kib,
        "t": p.creation.time_cost,
        "p": p.creation.parallelism,
        "salt_len": p.creation.salt_len_bytes,
        "tag_len": p.creation.tag_len_bytes,
        "text_profile": p.creation.text_profile,
        "accepted": sorted(p.accepted_profiles),
        "max_password_bytes": p.max_password_bytes,
    }
    canonical = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return sha256(canonical).hexdigest()


SNAPSHOT = PolicySnapshot(
    rollout_epoch=17,
    creation=Argon2CreationPolicy(
        policy_id="argon2id-v4",
        algorithm="argon2id",
        memory_cost_kib=65536,
        time_cost=3,
        parallelism=1,
        salt_len_bytes=16,
        tag_len_bytes=32,
        text_profile="nfc-utf8-v1",
    ),
    accepted_profiles=frozenset({
        "argon2id-v4", "argon2id-v3", "bcrypt-v1",
        "scrypt-v1", "pbkdf2-sha256-v1",
    }),
    max_password_bytes=1024,
    max_kdf_inflight=6,
)

validate_snapshot(SNAPSHOT)
print(SNAPSHOT.rollout_epoch, public_policy_digest(SNAPSHOT))
```

**Cách đọc đúng ví dụ:**

- `frozen=True` khiến field của dataclass không thể bị gán lại thông thường; nó giúp giảm thay đổi vô tình trong một request. **Không phải một ranh giới bảo mật tuyệt đối** hay chữ ký chứng nhận cấu hình.
- `public_policy_digest` dùng `SHA-256` để **phát hiện khác biệt config không bí mật**, không dùng để hash password người dùng. Password vẫn cần Argon2id/bcrypt/scrypt/PBKDF2 có salt/cost.
- Snapshot không chứa pepper secret. Nếu config thật chứa secret ref, phải phân loại thông tin có thể xuất ra metrics và quản lý quyền phù hợp.
- Validator mô tả dải giá trị **minh họa**, không xác nhận các giá trị đã đủ bảo vệ. Nên kiểm tra tổ hợp `m/t/p` với giới hạn RAM/concurrency thực tế.
- Trong triển khai có nhiều capacity class, `max_kdf_inflight` có thể khác theo node. Có thể tách **digest của policy bảo mật** và **digest của capacity profile** thay vì ép mọi node có cùng một số.
- Chữ ký hoặc kênh phân phối được xác thực mới tạo niềm tin rằng đây là policy được phê duyệt. Chỉ một chuỗi hash tự tính không thể bảo đảm config do đúng tổ chức cấp.

### Snapshot có phải thứ duy nhất verifier đọc?

Không. Với record cũ, verifier cần **tham số thực tế từ record**, nhưng chỉ chấp nhận khi record thuộc allowlist và nằm trong resource bounds phù hợp. Snapshot cung cấp **quy tắc chấp nhận/nguồn phiên bản**; password record cung cấp **salt/cost đã dùng để tạo tag**.

## 13. Ví dụ gắn Argon2id creation policy với verifier hiện hành

Giả sử ứng dụng Python dùng `argon2-cffi`. Cấu hình nhất quán cho **hash mới** có thể dùng API cấp cao như sau:

```python
import unicodedata
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)

# SNAPSHOT được tạo và kiểm tra lúc startup ở ví dụ trước.
creation = SNAPSHOT.creation
hasher = PasswordHasher(
    memory_cost=creation.memory_cost_kib,
    time_cost=creation.time_cost,
    parallelism=creation.parallelism,
    salt_len=creation.salt_len_bytes,
    hash_len=creation.tag_len_bytes,
    type=Type.ID,
)


def create_password_hash(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("expected str")
    normalized = unicodedata.normalize("NFC", password)
    utf8_bytes = normalized.encode("utf-8", "strict")
    if not (1 <= len(utf8_bytes) <= SNAPSHOT.max_password_bytes):
        raise ValueError("invalid password length")
    # PasswordHasher tự sinh salt mới, dùng UTF-8 cho chuỗi Python.
    return hasher.hash(normalized)


def verify_argon2id_password(
    password: str, stored_phc: str, stored_profile: str
) -> bool:
    if stored_profile != "nfc-utf8-v1":
        return False  # Profile legacy khác cần adapter tương ứng.
    normalized = unicodedata.normalize("NFC", password)
    if len(normalized.encode("utf-8")) > SNAPSHOT.max_password_bytes:
        return False
    try:
        # Production: preflight phải kiểm tra PHC scheme/size/m,t,p
        # TRƯỚC khi gọi verify(), vì cost đến từ stored_phc.
        return bool(hasher.verify(stored_phc, normalized))
    except VerifyMismatchError:
        return False
    except (VerificationError, InvalidHashError):
        # Fail closed; phân loại lỗi kỹ thuật ở phía server.
        return False
```

**Lưu ý quan trọng về an toàn của ví dụ:** phần **parse/validate PHC trước KDF** đang được mô tả bằng comment, chưa có implementation. Không sao chép đoạn mã này làm endpoint production mà bỏ qua guard. Cần giới hạn `m/t/p`, số byte record và loại scheme trên **encoded hash**, bằng parser/thư viện đã được kiểm định, trước khi để verifier cấp phát bộ nhớ. Ngoài ra còn cần rate limit, giới hạn KDF đồng thời, lỗi công khai an toàn và MFA.

`hasher.verify(stored_phc, password)` của `argon2-cffi` dùng **tham số và salt của stored PHC**, ngay cả khi cấu hình `hasher` hiện hành khác. Ngược lại, `hasher.hash(password)` tạo record mới theo **creation policy đã cấu hình**, với salt mới. Đây chính là ranh giới cần giữ nhất quán qua nhiều node.

**Không so trực tiếp** `hasher.hash(candidate) == stored_phc`: mỗi lần tạo có salt mới nên kết quả thường khác, kể cả khi password đúng.

## 14. Rolling upgrade: thứ tự “đọc được trước, ghi mới sau”

Một kế hoạch thay policy cần tính tới thời gian hai phiên bản dịch vụ chạy xen kẽ. **Đây là khoảng dễ gặp drift nhất**, dù deployment tự động.

```text
Phase 0: Fleet cũ
  Read: bcrypt-v1, argon2id-v3
  Write: argon2id-v3

Phase 1: Triển khai VERIFIER mới lên mọi node
  Read: bcrypt-v1, argon2id-v3, argon2id-v4
  Write: argon2id-v3 (CHƯA bật creation mới)

Phase 2: Xác nhận fleet đều đọc được v4 và có năng lực
  Read: bcrypt-v1, argon2id-v3, argon2id-v4
  Write: argon2id-v4 (feature flag có kiểm soát)

Phase 3: Rehash sau login, theo policy transition và CAS
  Read: như Phase 2
  Write: argon2id-v4
  Rehash: v3/legacy -> v4 khi đủ điều kiện

Phase 4: Retire legacy có kế hoạch
  Read: v4 + legacy còn được phép
  Write: v4
```

### Không chỉ “đổi một biến môi trường”

Nếu bật create v4 trên 10% node trước khi 90% node còn lại biết verify v4, tài khoản vừa reset mật khẩu qua node mới có thể **không đăng nhập được khi request sau tới node cũ**. Tăng cost trong cùng scheme đôi khi vẫn verify được vì record tự mô tả, nhưng thay **scheme/variant/text profile/pepper strategy** có thể yêu cầu nâng thư viện hoặc key trước.

**Feature flag cần được kiểm soát:** một cờ `write_new_hashes=true` không được tự bật ở pod vừa khởi động chỉ vì nó có image mới; nên có điều kiện toàn fleet đạt trạng thái **read-compatible**, kể cả vùng dự phòng dùng khi failover.

### Canary không đồng nghĩa tuân thủ chính sách vĩnh viễn

Trong canary, có thể chấp nhận **trong thời gian ngắn** hai creation policy nếu đó là quyết định được phê duyệt và mọi verifier có thể đọc cả hai. Khi đã tuyên bố cutover hoàn tất, việc một node tiếp tục tạo hash cost cũ là **drift cần cảnh báo**. Phân biệt **mixed deployment được chủ ý** và **stale configuration ngoài kế hoạch** qua rollout epoch, feature flag và thời hạn rõ.

## 15. Chặn vòng lặp rehash và downgrade giữa các replica

Giả sử:

```text
Node A: current m=65536 KiB, t=3
Node B: current m=32768 KiB, t=3

User login qua A: record m=32768 -> rehash lên m=65536
User login qua B: node B gọi check_needs_rehash()
                  thấy m=65536 KHÁC default của B
                  -> rehash xuống m=32768
User login qua A: lại nâng lên...
```

Nhiều thư viện có hàm `check_needs_rehash` trả lời **“hash này có khớp tham số hiện tại của hasher không?”**. Hàm đó không nhất thiết biết **policy nào mạnh hơn**, và các thuật toán cũng không có một thang số đơn giản để so Argon2id với PBKDF2.

### Quy tắc chống hạ cấp

1. Có **transition graph/allowlist** được quản lý: ví dụ `bcrypt-v1 -> argon2id-v4` và `argon2id-v3 -> argon2id-v4`; **không** cho `argon2id-v4 -> argon2id-v3`.
2. Node cũ không được tự rehash record có policy ID mới hơn nó hiểu.
3. Chỉ rehash khi **record đã verify thành công**, profile cũ đủ tin cậy và transition được phê duyệt.
4. Ghi hash bằng **CAS** để tránh ghi đè reset hoặc lần đổi mật khẩu xảy ra đồng thời.
5. Audit cả **migration_skipped_downgrade** và **rehash_committed**, không chỉ log “login success”.

```python
# PSEUDOCODE: một bảng chuyển được quản lý, không tự so số m/t/rounds.
APPROVED_UPGRADES = frozenset({
    ("bcrypt-v1", "argon2id-v4"),
    ("scrypt-v1", "argon2id-v4"),
    ("pbkdf2-sha256-v1", "argon2id-v4"),
    ("argon2id-v3", "argon2id-v4"),
})


def may_rehash(old_policy_id: str, current_policy_id: str) -> bool:
    return (old_policy_id, current_policy_id) in APPROVED_UPGRADES


assert may_rehash("argon2id-v3", "argon2id-v4")
assert not may_rehash("argon2id-v4", "argon2id-v3")
assert not may_rehash("unknown", "argon2id-v4")
```

**Bảng này chỉ là điều kiện cần, không đủ.** Nếu bcrypt legacy đã cắt 72 byte hoặc text profile cũ không rõ, một lần verify “thành công” có thể chưa đủ để khẳng định mọi byte mật khẩu ứng viên đã được xác minh. Khi ấy cần **yêu cầu đặt mật khẩu mới qua quy trình an toàn** chứ không rehash mù toàn bộ ứng viên dài.

### Version policy và version record khác nhau

- **Rollout epoch/policy version:** quyết định node được phép phát hành loại hash nào.
- **Password record version:** hỗ trợ **CAS** khi record bị thay bởi reset/change/rehash đồng thời.
- **Credential version:** có thể phục vụ thu hồi phiên khi bí mật xác thực đổi. Rehash chỉ thay cách lưu cùng mật khẩu **không nhất thiết** làm mất hiệu lực mọi phiên.

Không dùng một biến phiên bản duy nhất để suy ra tất cả những điều này mà thiếu định nghĩa.

## 16. CAS và tính nhất quán của password record khi đổi mật khẩu

Configuration consistency không thể thay thế transaction đúng. Một request login đang rehash có thể đua với reset:

```text
t0 Login A đọc H_old, credential_version=5, record_version=10
t1 A verify H_old đúng, bắt đầu tạo H_upgrade
t2 Reset B được xác minh, ghi H_reset, credential_version=6,
   record_version=11, COMMIT
t3 A cố ghi H_upgrade không có điều kiện
   -> nếu UPDATE mù, H_reset bị ghi đè
```

Một cơ chế phòng vệ là cập nhật có điều kiện trên **record revision** hoặc giá trị hash cũ:

```sql
-- PSEUDOCODE SQL; cần điều chỉnh schema và transaction thực tế.
UPDATE users
SET password_hash = :new_hash,
    hash_policy_id = :new_policy_id,
    password_record_version = password_record_version + 1
WHERE id = :user_id
  AND password_record_version = :version_read_at_verify
  AND password_hash = :hash_read_at_verify;

-- row_count = 1: rehash đã commit.
-- row_count = 0: record đã đổi, KHÔNG ghi đè.
```

Mọi thao tác **reset/change** cũng cần duy trì quy tắc version và invalidate session/token theo chính sách. Khi CAS trả 0, không retry vô hạn với `H_upgrade` cũ. Nếu quyết định tiếp tục cấp session dựa trên login vừa verify, cần **đọc/kiểm tra credential version hiện hành một cách nhất quán**; không cho một password đã bị thay ở t2 trở thành cơ sở cấp phiên không hạn chế ở t3.

### Dữ liệu nhân bản khác với policy nhân bản

Trong cluster database có read replica hoặc active-active multi-region, một node có thể thấy **password record cũ** sau khi reset ở nơi khác đã commit. Khi ấy **dù config hoàn toàn giống nhau**, node vẫn có thể chấp nhận mật khẩu đã bị thay:

```text
Region A: reset password -> H_new đã commit
Region B: read replica còn H_old trong vài giây
Login ở B bằng password cũ -> verifier match H_old
```

**Giảm rủi ro:** thiết kế read-after-write/strong read tại những điểm cấp quyền nhạy cảm, hoặc dùng một credential version/revocation state được xác minh từ nguồn đủ nhất quán trước khi cấp session. Truy vấn từ replica không đồng bộ có thể phù hợp với nhiều loại dữ liệu, nhưng **không nên mặc định** phù hợp để quyết định một mật khẩu vừa bị thu hồi có còn hợp lệ không.

**Không tuyên bố chỉ cần GitOps config đồng nhất là session revocation và password change sẽ nhất quán.** Đây là yêu cầu giao dịch và tính nhất quán dữ liệu riêng.

## 17. Đa vùng: độ trễ cập nhật config và mức cho phép hoạt động

Với hai vùng xác thực, có thể có một control plane phân phối policy:

```mermaid
flowchart TB
    P["Policy control plane: epoch 18"] --> CA["Config cache: Region A"]
    P --> CB["Config cache: Region B"]
    CA --> A["Auth replicas Region A"]
    CB --> B["Auth replicas Region B"]
    A --> DA[("Credential store A")]
    B --> DB[("Credential store B")]
    DA <-->|"replication (consistency contract)"| DB
    A --> K["Pepper/KMS"]
    B --> K
```

**Một partition** có thể làm vùng B tiếp tục dùng policy snapshot 17 trong khi vùng A đã dùng 18. Cần có quy tắc rõ, ví dụ:

| Trạng thái vùng | Quyết định có thể cân nhắc | Điều kiện |
| --- | --- | --- |
| Vùng B dùng epoch 17 nhưng **đọc được format epoch 18**, creation cũ còn được cho phép tạm | Cho phép verify; có thể tạm giữ create theo policy cũ trong cửa sổ được phê duyệt | Cảnh báo drift, thời hạn hết hiệu lực, ngăn downgrade |
| Vùng B **không đọc được format mới** đã được nơi khác ghi | Không phục vụ login tới những record ấy cho đến khi tương thích | Routing có bảo vệ hoặc disable read-incompatible node |
| Vùng B không nhận được policy cập nhật bắt buộc/thu hồi khẩn cấp | Hạn chế hoặc từ chối tác vụ nhạy cảm theo fail policy | Không dùng cache cũ vô hạn sau yêu cầu emergency |
| Pepper key mới chưa sẵn sàng ở B | Không xác minh record cần key ấy, fail closed | Provision key trước khi bật tạo hash dùng key mới |
| DB ở B có dữ liệu xác thực trễ so với reset ở A | Kiểm tra credential version với nguồn đủ nhất quán | Tránh chấp nhận mật khẩu đã bị thay |

**Không có một mức nhất quán duy nhất cho mọi tổ chức.** Tùy rủi ro, một ứng dụng có thể tạm nhận policy cũ trong một khoảng kiểm soát để duy trì tính sẵn sàng; nhưng thao tác **gỡ MFA, reset password, đổi kênh khôi phục, cấp admin** có thể đòi bảo đảm cao hơn.

### Đồng nhất chính sách không bắt buộc một bộ đếm KDF toàn cầu

Tham số Argon2id/scrypt dùng để **xác minh từng record**; thông thường không cần một transaction giữa các node cho phép KDF chạy. Ngược lại, **rate limit toàn dịch vụ** cần trạng thái/budget chia sẻ hoặc phân bổ rõ, nếu không số request được phép có thể tăng theo replicas. Đây là một vấn đề liên quan nhưng khác với sự nhất quán của **policy version**.

## 18. Giới hạn tài nguyên: policy nhất quán, capacity từng node có thể khác

Một cấu hình bảo mật không thể tách rời **khả năng thực thi an toàn**. Argon2id/scrypt chủ động tiêu tốn RAM, bcrypt/PBKDF2 chủ yếu tiêu tốn CPU; nhiều request cùng lúc có thể làm dịch vụ quá tải dù mỗi phép verify được cấu hình đúng.

### Ước lượng RAM của Argon2id

Giả sử policy dùng Argon2id `memory_cost=65536 KiB`, tương đương **64 MiB vùng làm việc chính mỗi phép verify**. Nếu một process cho 12 verify chạy đồng thời:

\[
12 \times 64\ \mathrm{MiB} = 768\ \mathrm{MiB}.
\]

Con số này **chưa bao gồm** heap, thread stacks, runtime, allocator, DB connections, HTTP buffers và OS. Trên một pod có memory limit 1 GiB, 12 slot có thể là quá nhiều. Hai node đều dùng Argon2id `m=65536` có thể cần **số KDF slots khác nhau** vì RAM thực tế khác.

| Kiểm soát | Đồng nhất cần đạt | Có thể khác theo node? |
| --- | --- | --- |
| Thuật toán/cost tạo record mới | Policy đã phê duyệt | Không tùy tiện thay đổi vì node yếu |
| Upper bound cost **được phép verify** | Cận bảo mật/tài nguyên tương thích các record cần hỗ trợ | Có thể cần phân lớp node, nhưng không gây login thất thường |
| KDF inflight slots | Luôn có trần, không chạy vô hạn | Có, theo memory/CPU limit |
| Độ dài queue và timeout | Không cho backlog không giới hạn | Có, theo SLO và capacity |
| Rate limit theo nguồn/identifier | Mục tiêu hạn mức toàn hệ thống và anti-enumeration | Phải có nghĩa nhất quán; bộ đếm per-node không tự là global |
| Xử lý record/secret không hợp lệ | Fail closed, không fallback xuống hash nhanh | Không |

### Không dùng “node yếu hơn thì giảm cost hash mới”

Đây là cách sai để tối ưu: node có ít RAM bí mật tạo Argon2id `m=8192` trong khi node khác tạo `m=65536`; người dùng bị phân vào node yếu vô tình nhận record kém bảo vệ ngoại tuyến. Giải pháp hợp lý hơn là:

- Giảm **concurrency** hoặc số worker trên node nhỏ;
- Giới hạn **admission** trước phép KDF;
- Đặt hàng đợi có giới hạn, timeout và backpressure;
- Điều chỉnh capacity của cụm hoặc chọn một policy phù hợp **trên tất cả node được phép tạo record**;
- Không đưa node thiếu tài nguyên vào nhóm phục vụ tác vụ KDF có cost cao nếu không đáp ứng năng lực.

Đối với hệ thống có **nhiều lớp phần cứng**, có thể định nghĩa các **capacity classes** đã kiểm định và routing có chủ ý. Nhưng không để mỗi node tự chọn thuật toán yếu khi CPU/RAM bận.

### Validate record cost trước phép tính

Password record được lưu có thể chứa Argon2id `m/t/p`, scrypt `N/r/p`, bcrypt rounds hoặc PBKDF2 iterations. Verifier phải kiểm tra **kiểu, định dạng, giới hạn trên, độ dài salt/tag và scheme allowlist** trước khi cấp phát CPU/RAM. Record có `m=999999999` hoặc `iterations=999999999` không được buộc một node chạy phép tính khổng lồ chỉ vì nó “đến từ DB”.

**Không coi PHC string hoặc metadata trong DB là lệnh cấu hình đặc quyền.** Nó là đầu vào để một verifier đã được cho phép thực thi, sau khi đi qua guard.

## 19. Failure mode: không đồng nhất lúc lỗi còn nguy hiểm hơn lúc bình thường

Một số sai lệch chỉ xuất hiện khi hệ thống bị lỗi:

| Sự kiện | Phản ứng sai | Phản ứng được thiết kế rõ |
| --- | --- | --- |
| Một node không tải được current policy | Tự dùng default cost cũ hoặc `SHA256(password)` | Startup/readiness thất bại cho chức năng cần policy hoặc giữ snapshot hợp lệ trong thời hạn cho phép |
| KMS không trả pepper key đúng phiên bản | Bỏ pepper và vẫn cấp login | Fail closed cho tác vụ cần key; sự cố kỹ thuật có audit |
| Verifier legacy bị thiếu thư viện | Thử các thuật toán khác đến khi match | Không cấp quyền từ record không hỗ trợ; điều phối rollout/recovery |
| Config service mất kết nối | Tự dùng bản cache không giới hạn tuổi | Dùng last-known-good có version/expiry nếu được policy cho phép; hạn chế hoạt động nhạy cảm khi quá hạn |
| PHC có cost lớn hơn trần node | Bắt đầu KDF rồi OOM | Reject trước KDF, báo sự cố kỹ thuật; không cấp session |
| Redis limiter không sẵn sàng | Mọi login fail-open và chạy KDF vô hạn | Degraded mode có quota/capacity guard theo loại hành động, telemetry |
| DB read replica trễ sau password reset | Nhận password đã bị thay và cấp session | Đọc/truy vấn credential version từ nguồn đủ nhất quán trước quyết định cấp quyền |
| Rollback code sau khi v4 đã tạo hash | Node cũ báo “sai mật khẩu” v4 | Giữ verifier tương thích hoặc tránh rollback không hỗ trợ record đã phát hành |

### Last-known-good cần có hợp đồng

Một policy snapshot được lưu cục bộ có thể cho phép hệ thống **tiếp tục verify** khi control plane lỗi. Nhưng phải có các điều kiện:

1. Snapshot trước đó đã được **xác thực nguồn gốc** và validate.
2. Có epoch và thời hạn/điều kiện **hết hiệu lực** phù hợp rủi ro.
3. Nó không cho phép tạo **hash mới yếu hơn** current policy đã được bắt buộc áp dụng.
4. Nó hỗ trợ những định dạng record cần thiết hoặc từ chối có kiểm soát.
5. Khi có một emergency policy thu hồi key/algorithm, cần một chiến lược không duy trì cache cũ vô hạn.
6. Degraded mode được đo và alert; không được vô tình trở thành cấu hình bình thường lâu dài.

**Không có một lựa chọn fail-open/fail-closed duy nhất cho mọi yêu cầu.** Một request xem tài nguyên công khai và một request xóa security key admin có mức rủi ro khác nhau. Nhưng nếu không xác minh được bằng chứng bắt buộc, **không tự cấp quyền** chỉ vì dependency đang lỗi.

### Mã lỗi nội bộ khác phản hồi bên ngoài

Ở trong service, có thể phân loại `UNSUPPORTED_PROFILE`, `COST_OVER_LIMIT`, `KMS_UNAVAILABLE`, `STALE_POLICY_EPOCH`, `CAS_CONFLICT`. Tuy nhiên, HTTP response không nên tiết lộ **tài khoản nào dùng thuật toán gì hoặc tồn tại hay không**. Dùng thông báo chung cho xác thực thất bại, hoặc mã lỗi dịch vụ tạm thời khi phù hợp toàn bộ ngữ cảnh, nhất quán trên các node để không tạo **account enumeration oracle**.

## 20. Monitoring drift: đo cái gì để biết cấu hình đã thống nhất?

Không thể suy ra “fleet đồng nhất” chỉ vì Kubernetes báo mọi pod healthy. Cần so sánh **thực tế node đang chạy** với **desired policy epoch** và kết quả record được tạo.

| Metric/event minh họa | Ý nghĩa | Cách tránh dữ liệu nhạy cảm |
| --- | --- | --- |
| `auth_policy_epoch{region,release,epoch}` | Biết nhóm node ở epoch nào | Không gắn username |
| `auth_policy_digest_mismatch_total` | Phát hiện khác biệt policy công khai trong cùng nhóm | Digest chỉ trên config không chứa secret |
| `auth_node_read_compatible{scheme,release}` | Node có khả năng verify format cần hỗ trợ | Không tiết lộ qua endpoint public |
| `auth_hash_created_total{policy_id,region}` | Phát hiện node vẫn tạo hash theo policy cũ | Chỉ policy ID, không ghi raw hash |
| `auth_hash_rehash_total{from,to,outcome}` | Theo dõi nâng cấp/skip/downgrade blocked | Cardinality thấp; không dùng per-user label |
| `auth_password_verify_duration_ms{scheme,profile}` | So chi phí KDF giữa các node | Không chứa password hoặc identifier |
| `auth_kdf_inflight{instance}`, `auth_kdf_queue_depth` | Đánh giá năng lực và overload | Chỉ thông tin tài nguyên |
| `auth_kdf_resource_errors_total` | Phát hiện cost vượt trần, OOM, timeout | Reason class, không log PHC đầy đủ |
| `auth_pepper_key_access_errors{region,key_id}` | Kiểm tra quyền secret rollout | Chỉ key ID không bí mật; không raw pepper |
| `auth_credential_stale_read_total` | Phát hiện đọc record/version lỗi thời | Correlation ID có phân quyền |

### Alert cần dẫn đến hành động

- **Sau cutover:** vẫn có record được tạo bởi policy cũ → kiểm tra pod/release/feature flag.
- **Config digest khác** trên hai node cùng capacity class/policy epoch → kiểm tra config distribution.
- **Node không đọc được record mới** → ngăn nhận traffic liên quan và kiểm tra rollout verifier.
- **Rehash downgrade bị chặn** → phát hiện node stale, không chỉ tăng counter.
- **KMS access error tại một vùng** → kiểm tra permission/key version trước khi bật tạo hash dùng key mới.
- **p95/p99 KDF, RSS hoặc queue tăng** → giảm concurrency có kiểm soát; không tự hạ cost.
- **Tỷ lệ login lỗi sau reset tăng** → xem data replication lag, credential version và token/session invalidation.

**Không dùng email, username, password, raw encoded hash, reset token hoặc pepper làm metric labels.** Dữ liệu nhạy cảm có thể tồn tại lâu trong dashboard, log collector và APM; ưu tiên policy ID, release, vùng, trạng thái và loại lỗi. Audit thay credential nên có correlation ID và quyền truy cập/retention chặt.

### Phân biệt ba mức xác nhận rollout

**Desired:** hệ thống quản lý phát policy epoch 18.

**Observed:** mỗi node báo đang dùng snapshot epoch 18, verifier set phù hợp và secret được provision.

**Effective:** các password hash **thực sự được tạo** theo policy 18, không có downgrade, login verify hoạt động trên tất cả phiên bản cần hỗ trợ, và hệ thống vẫn trong ngân sách tài nguyên.

Chỉ nhìn desired state là chưa đủ. Một node có thể báo version 18 nhưng thư viện cũ tạo định dạng khác hoặc còn flag mặc định để tạo bcrypt legacy.

## 21. Ma trận kiểm thử và tình huống thực hành

### Ma trận kiểm thử cross-node/cross-region

| Test case | Kỳ vọng |
| --- | --- |
| Node A và B dùng cùng creation policy, tạo hash cho cùng password | Hash **khác nhau bình thường** do salt mới; mỗi record đều verify đúng ở cả hai node |
| Node A tạo PHC Argon2id mới, node B đã có verifier tương thích | B verify được với salt/cost PHC, không cần cost mặc định trùng record |
| Node B chưa có verifier mới | B **không được nhận** traffic đòi format ấy khi cutover; rollout bị chặn |
| Node A/B nhận Unicode composed/decomposed | Chuyển byte theo **text profile của record**, cho kết quả nhất quán |
| Node A có pepper key v2, B chưa được cấp quyền | Gate tạo hash dùng key v2; verify lỗi phải fail closed |
| Cùng policy nhưng máy khác RAM | Cost hash không tự giảm; KDF slots được đặt theo capacity |
| Node cũ thử rehash hash mới | Không downgrade; ghi metric/cảnh báo |
| Hai node login/rehash cùng một account | CAS đảm bảo không ghi đè lẫn nhau |
| Login rehash đua với password reset | CAS không ghi đè reset; session issuance kiểm tra credential version |
| Read replica vùng B còn hash cũ sau reset ở A | Không dùng stale credential để cấp full session không giới hạn |
| Config service không khả dụng | Last-known-good/fail policy đúng version và expiry, có alert |
| KMS mất kết nối | Không bỏ pepper; không cấp quyền thiếu bằng chứng |
| Argon2id PHC m/t/p vượt trần | Từ chối trước khi cấp phát KDF tốn RAM |
| PBKDF2 record iterations khổng lồ | Từ chối, không CPU exhaustion |
| scrypt N/r/p lớn hoặc format lỗi | Từ chối trước KDF, không thử thuật toán khác |
| Bcrypt legacy có password dài hơn 72 byte | Xử lý theo profile lịch sử, không rehash mù đuôi chưa được verify |
| Redis rate limiter outage | Degraded mode có guard tài nguyên và không mở lượt thử vô hạn |
| Logout/thu hồi phiên sau đổi mật khẩu | Session và credential version phản ánh trạng thái mới theo consistency contract |
| Rollback binary sau khi record mới đã tồn tại | Phiên bản được chạy vẫn phải đọc được format đã phát hành |
| Audit/metrics dưới tải | Không chứa plaintext, password hash đầy đủ, OTP, raw token hoặc pepper |

**Điểm rất quan trọng của test đầu tiên:** hai node tạo hash khác nhau cho cùng password **không phải sai lệch cấu hình**. Salt ngẫu nhiên phải khác. Điều cần kiểm tra là **encoded hash phản ánh cùng policy và có thể xác minh qua các node**.

### Golden test vectors và tương thích thư viện

Trong môi trường test, có thể dùng **password giả cố định** và **salt cố định chỉ cho test vector**, để xác minh các implementation tạo hoặc xác minh cùng kết quả theo những tham số xác định. Điều này rất hữu ích khi nâng thư viện hoặc thay runtime. **Không dùng salt cố định của fixture trong production.**

Test vector nên bao gồm:

1. Argon2id PHC theo phiên bản/`m/t/p` mà fleet hỗ trợ.
2. Bcrypt prefix/cost hợp lệ, biên 72 byte và dữ liệu Unicode.
3. Scrypt `N/r/p` và PBKDF2-HMAC PRF/iterations/salt/tag với schema custom.
4. NFC/NFD, tiếng Việt có dấu, emoji, khoảng trắng và malformed input.
5. Mismatch, record hỏng, unsupported scheme, resource-limit error và KMS outage.

**Không chỉ so đầu ra hash** nếu API dùng salt ngẫu nhiên: với hash mới, so **metadata chính sách, salt uniqueness và khả năng verify chéo**. Với fixture có salt cố định, so expected digest để phát hiện hành vi encoding/algorithm thay đổi.

### Tình huống thực hành: sau autoscale, người dùng đăng nhập lúc được lúc không

**Bối cảnh giả định:** một hệ thống đa vùng có sáu auth replicas. Đội bảo mật quyết định chuyển current policy từ bcrypt sang Argon2id `m=65536 KiB, t=3, p=1`. Đợt triển khai có:

- Node A/B chạy release mới, tạo Argon2id PHC và chuẩn hóa password theo NFC.
- Node C/D chạy release cũ, chỉ biết bcrypt; vẫn tạo bcrypt cost thấp khi người dùng reset password.
- Node E/F chạy mã mới nhưng biến môi trường cũ, tạo Argon2id `m=32768` và rehash theo default của node.
- Vùng B chưa có quyền đọc pepper key version mới (một số record cũ cần pepper).
- DB ở vùng B đọc từ replica bất đồng bộ, có lúc chậm vài giây sau reset.
- Rate limit của gateway giới hạn theo IP, nhưng các endpoint mobile cũ bypass qua gateway khác.

Một tài khoản có thể đăng nhập trên A, bị báo sai mật khẩu trên C, bị tạo hash cost thấp hơn khi đi qua E và đôi khi được xác minh bằng mật khẩu cũ ngay sau khi reset ở vùng B.

#### Phân tích theo lớp

| Biểu hiện | Nguồn lỗi | Biện pháp |
| --- | --- | --- |
| C không verify được Argon2id PHC | Bật create trước read compatibility | Triển khai verifier trước trên toàn fleet |
| E tạo hash `m=32768` | Env/config drift | Policy snapshot + epoch/digest + gate cutover |
| E rehash xuống cost thấp | Không có transition allowlist | Ngăn downgrade, CAS, theo dõi policy ID |
| NFC khác raw UTF-8 | Đường vào text profile không thống nhất | Version text profile trên record, cross-runtime vectors |
| Vùng B không có pepper key | KMS permission chưa phân phối | Provision/kiểm tra key trước khi cho write policy mới |
| Login được bằng mật khẩu cũ sau reset | Data replication lag | Đọc credential version từ nguồn đủ nhất quán |
| Mobile API có số lượt đoán khác | Gateway/rate-limit coverage thiếu | Phủ tất cả entry points, chia sẻ/kiểm soát hạn mức |

#### Kế hoạch sửa theo thứ tự

**Bước 1 — Ngăn tạo record không tương thích:** tạm tắt creation policy mới trên node chưa đạt điều kiện hoặc điều phối traffic theo policy đã phê duyệt, nhưng không tự hạ bảo mật các hash đã phát hành.

**Bước 2 — Nâng khả năng verify:** mọi node được phép nhận login phải hiểu Argon2id mới, bcrypt legacy đang hỗ trợ và text profile tương ứng.

**Bước 3 — Chuẩn hóa config:** dùng rollout epoch, policy ID, signed/controlled distribution, validate startup và so digest của phần không bí mật; phân loại capacity profile theo phần cứng.

**Bước 4 — KMS/pepper:** đảm bảo mọi node phục vụ record dùng pepper có quyền với key version cần thiết. Không bỏ pepper khi key lỗi, có alert.

**Bước 5 — Bảo vệ ghi/đọc credential:** rehash chỉ sau verify, CAS chống reset race; yêu cầu nguồn đủ nhất quán trước khi cấp session khi credential version thay đổi.

**Bước 6 — Benchmark tải:** giữ cùng cost creation policy, điều chỉnh KDF slots/queue theo RAM từng node. Thống nhất rate limiting và bảo vệ tất cả đường login/reset.

**Bước 7 — Canary/cutover:** chỉ cho tạo hash policy mới khi toàn fleet read-compatible, theo dõi effective hash creation, login error, latency, downgrade blocked và drift theo vùng.

#### Câu hỏi thảo luận

- Hai hash Argon2id có salt khác nhau nhưng cùng `m/t/p` có chứng minh drift không? Vì sao?
- Nếu B chỉ có verifier bcrypt mà A vừa tạo Argon2id, nên sửa theo thứ tự triển khai nào?
- Tại sao chỉ so `check_needs_rehash` với local defaults có thể gây vòng lặp hạ cấp?
- KMS không có key version đúng gây vấn đề **cấu hình bí mật** hay tham số cost?
- Vì sao read replica lag sau reset là vấn đề khác với policy epoch drift?
- Vì sao không được giảm `memory_cost` khi một pod sắp OOM?
- Những metric nào chứng minh policy đã có hiệu lực trong record **thực sự được tạo**, không chỉ nằm trong file config?

## 22. Những ngộ nhận, checklist và tự kiểm tra

### Những ngộ nhận thường gặp

**“Mọi node phải tạo ra cùng hash cho một password.”** Sai. Salt CSPRNG riêng làm hash mới có thể khác; điều cần giống là scheme/policy và khả năng verify.

**“Thay default cost ở tất cả node sẽ tự nâng cost của hash cũ.”** Không. Verifier đọc salt/cost trong record cũ; rehash cần mật khẩu được xác minh và salt mới.

**“Có Redis/Kubernetes/ConfigMap thì các node luôn đồng nhất.”** Không. Cache, feature flag, release, secret permission và propagation delay vẫn tạo drift.

**“Current creation policy cũng chính là verification policy.”** Không. Một hệ thống có thể tạo Argon2id mới trong khi vẫn verify bcrypt/scrypt/PBKDF2 cũ theo allowlist có giới hạn.

**“Cost thấp trên node nhỏ giúp hệ thống linh hoạt mà không ảnh hưởng bảo mật.”** Không. Hash tạo tại node nhỏ có thể yếu hơn; nên quản trị **concurrency/capacity**.

**“Đổi policy epoch có nghĩa dữ liệu password cũng đã được chuyển.”** Không. Epoch là metadata quản trị deployment, không phải thao tác rehash tất cả record.

**“Cứ bật `check_needs_rehash` trên mọi phiên bản là luôn nâng bảo mật.”** Không. Node cũ có thể rehash xuống cost thấp hơn nếu không có thứ tự transition.

**“Hash khác nhau giữa hai node nghĩa là có lỗi encoding.”** Không. Cần phân biệt salt ngẫu nhiên với byte encoding khác nhau; so test vector có salt cố định **chỉ ở môi trường test** khi cần.

**“Một config digest giống nhau bảo đảm secret và thư viện giống nhau.”** Không. Digest trên policy không bí mật không kiểm chứng KMS access, binary behavior hay dữ liệu DB.

**“Hash dùng Argon2id là không cần giới hạn số verify đồng thời.”** Không. Memory-hardness làm mỗi phép thử đắt hơn với attacker ngoại tuyến **và** tiêu tốn RAM của server khi bị flood.

**“GitOps giải quyết được login bằng mật khẩu cũ sau reset.”** Không. Đây là vấn đề tính nhất quán dữ liệu/credential version và session issuance.

**“KMS lỗi ở một vùng thì có thể bỏ pepper.”** Không. Phải fail closed cho phương thức cần key và có phương án vận hành/recovery an toàn.

**“Rollback image cũng rollback password hash mới.”** Không. Record đã commit vẫn tồn tại, nên phần mềm rollback phải đọc được hoặc có kế hoạch tương thích.

**“Config đã đồng nhất thì rate limiter per-node là global.”** Không. Bộ đếm request phân tán cần state chia sẻ/phân bổ có chủ ý.

### Checklist triển khai

- [ ] Có **current creation policy** duy nhất hoặc canary nhiều policy được phê duyệt có giới hạn thời gian?
- [ ] Có danh sách **accepted verifier profiles** rõ ràng, tách khỏi quyền tạo hash mới?
- [ ] Password record lưu đủ scheme/version, salt, cost, tag, text profile và pepper key ID nếu có?
- [ ] Mọi node verify **theo metadata record** và không dùng default cost mới để tính lại hash cũ?
- [ ] Salt được tạo riêng từng record bằng **CSPRNG**, không dùng chung giữa node/tài khoản?
- [ ] Argon2id `m/t/p`, bcrypt cost/72 byte, scrypt `N/r/p`, PBKDF2 PRF/iterations được validate và benchmark?
- [ ] Có **policy version, rollout epoch, immutable snapshot**, schema validation và nguồn config được xác thực/phân quyền?
- [ ] Có quan sát **desired / observed / effective** policy, phân biệt security digest với capacity profile?
- [ ] Triển khai **verifier-first** trước khi bật tạo hash format hoặc pepper strategy mới?
- [ ] Node không read-compatible có readiness/routing gate, không được đoán fallback thuật toán?
- [ ] Mọi node/vùng cần key cũ/mới đều được provision/authorize đúng trên KMS/secret manager?
- [ ] Text/Unicode normalization và UTF-8 dùng đúng profile trên record; có cross-runtime golden vectors?
- [ ] Có policy **không downgrade**, transition allowlist và rehash sau khi password đã verify đúng?
- [ ] Dùng CAS/record version để rehash không ghi đè password reset/đổi credential đồng thời?
- [ ] Cấp session kiểm tra credential version/tình trạng thu hồi với mức nhất quán phù hợp?
- [ ] Có giới hạn KDF in-flight, queue, RAM/CPU và rate limiting trước KDF, tách resource guard khỏi cost creation policy?
- [ ] Có last-known-good/expiry và fail policy rõ khi config/KMS/Redis/DB gặp lỗi?
- [ ] Rollback binary vẫn verify được những record mới đã được ghi, hoặc có kế hoạch tương thích được kiểm thử?
- [ ] Metrics/audit không chứa mật khẩu, raw hash, OTP, reset token, pepper hoặc identifier cá nhân làm label?
- [ ] Đã thử partial deployment, multi-region partition, stale read, Unicode mismatch, key rotation, CAS race và OOM?
- [ ] Có kế hoạch bỏ verifier legacy và xử lý tài khoản cần password reset an toàn?

### Câu hỏi tự kiểm tra

1. Vì sao cấu hình giống nhau trên tất cả node không có nghĩa mọi record có cùng salt/cost lịch sử?
2. **Creation policy** khác **verification policy** thế nào trong quá trình chuyển bcrypt sang Argon2id?
3. Một node có `memory_cost=65536` và node khác có `memory_cost=32768`: những hoàn cảnh nào là drift không an toàn, hoàn cảnh nào chỉ là record lịch sử hợp lệ?
4. Vì sao muốn rollback ứng dụng phải nghĩ tới record đã được ghi bằng scheme mới?
5. Một config SHA-256 digest phát hiện điều gì, và nó **không** chứng minh điều gì về độ tin cậy?
6. Tại sao pepper key ID phải được provision cho toàn bộ các node **trước khi** node mới phát hành record cần key ấy?
7. Vì sao một node yếu RAM nên giảm KDF slots thay vì tự hạ Argon2id cost khi tạo hash?
8. `check_needs_rehash` có thể làm vòng lặp downgrade giữa hai bản phát hành ra sao?
9. CAS với `password_record_version` giúp tránh loại race nào khi login và reset xảy ra đồng thời?
10. Vì sao đọc hash từ replica bất đồng bộ có thể làm chấp nhận mật khẩu cũ ngay sau reset, dù creation policy giống nhau?
11. Tại sao cần test `NFC`/UTF-8/emoji và giới hạn bcrypt 72 **byte** ở nhiều runtime?
12. Một pod không biết scheme PHC mới nên làm gì thay vì tự thử bcrypt hoặc coi record là sai mật khẩu?
13. Cấu hình nào nên giống nhau giữa node, cấu hình nào được phép thay theo capacity và cần cách theo dõi riêng?
14. Vì sao không được để client tự chỉ định `algorithm`, `memory_cost` hoặc `iterations` trên endpoint login?
15. Sự khác nhau giữa sự cố **config distribution**, **pepper key access** và **credential database replication** là gì?
16. Làm sao xác nhận rollout **effective** đã hoàn tất thay vì chỉ nhìn desired config trong Git?
17. Những biện pháp nào vẫn cần thiết để chống dò đoán **trực tuyến**, dù toàn cluster đã dùng Argon2id đúng?
18. Rate limiting phân tán có làm kẻ tấn công crack hash từ bản database dump bị lộ chậm lại không?

**Ghi nhớ:** trong hệ thống password hashing phân tán, **đồng nhất cấu hình nghĩa là thống nhất hợp đồng an toàn và thứ tự thay đổi**, không phải ép mọi hash hoặc mọi node có cùng số byte, độ trễ hay số worker. Hãy tách **policy tạo hash hiện hành** khỏi **metadata và verifier của record lịch sử**; dùng salt CSPRNG riêng, phiên bản chính sách, phân phối config được kiểm soát, text profile và pepper key version rõ. Triển khai khả năng **đọc trước khi ghi mới**, ngăn rehash downgrade, dùng CAS/credential version và kiểm tra nhất quán khi đổi mật khẩu, đồng thời đo tài nguyên và drift thực tế. Các biện pháp này giúp **Argon2id, bcrypt, scrypt, PBKDF2** được vận hành đúng cùng rate limiting, MFA/passkey và quy trình khôi phục tài khoản an toàn.
