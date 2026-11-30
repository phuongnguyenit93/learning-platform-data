# Version giữa service khi triển khai password hashing phân tán

## 1. Một hệ thống, nhiều phiên bản: vì sao đây là bài toán bảo mật?

Một ứng dụng ban đầu chỉ có một tiến trình đăng nhập có thể gọi thư viện `bcrypt.checkpw` và ghi verifier bcrypt vào database. Khi tăng trưởng, hệ thống thường có nhiều **authentication service**, API gateway, password-change/reset service, worker import tài khoản, kho phiên, cache, replica cơ sở dữ liệu và nhiều vùng triển khai. Những thành phần này không nhất thiết được cập nhật cùng lúc.

Giả sử service A đã nâng cấp để **ghi Argon2id**, nhưng service B ở một vùng khác chỉ biết xác minh **bcrypt**. Người dùng đổi mật khẩu ở A, rồi request đăng nhập tiếp theo được cân bằng tải sang B: mật khẩu đúng lại bị báo sai. Ngược lại, nếu B vẫn còn quyền **ghi bcrypt** sau khi A đã nâng chính sách, một lần reset qua B có thể **hạ chuẩn lưu trữ** của tài khoản đã di trú.

Đề bài **“Version giữa service”** thuộc chương **Hệ thống phân tán** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** tập trung giải quyết chính sự khác biệt phiên bản này. Mục tiêu module là nắm cách lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, phân biệt password hashing và mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

**Thách thức cốt lõi:** một password verifier là dữ liệu được **service phiên bản này ghi** nhưng có thể cần được **service phiên bản khác đọc**, trong khi credential của tài khoản có thể bị **đổi/reset/thu hồi đồng thời**. Hệ thống phải bảo đảm cả **tương thích dữ liệu** và **tính đúng đắn của quyền đăng nhập**, không chỉ bảo đảm API trả HTTP 200.

> **Nguyên tắc:** Tách bạch **khả năng đọc verifier cũ**, **quyền ghi verifier mới**, **phiên bản credential** và **chính sách bảo mật bắt buộc**. Triển khai reader tương thích trước khi bật writer mới; không dùng rollback code làm lý do tự động hạ thuật toán hoặc khôi phục mật khẩu đã đổi.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân loại các loại version trong hệ thống xác thực phân tán và giải thích vì sao chúng **không thay thế cho nhau**.
2. Thiết lập ma trận tương thích giữa service đọc, service ghi, format hash và tham số KDF.
3. Thiết kế rollout **expand → migrate → contract**, hay **dual-reader/single-writer**, có kiểm chứng từng giai đoạn.
4. Phòng lỗi **ghi đè credential** bằng CAS/transaction và tách thay đổi mật khẩu thực khỏi rehash chỉ thay định dạng.
5. Xử lý cache, replica, message bus, event trễ/lặp và multi-region mà không chấp nhận phiên bản credential đã bị thu hồi.
6. Phiên bản hóa pepper/key, schema và API contract, đồng thời tránh **downgrade** khi một service hoặc dependency bị lỗi.
7. Lập kế hoạch canary, rollback, observability, kiểm thử kết hợp phiên bản và xử lý sự cố khi triển khai không đồng đều.

## 2. Những loại “version” cần phân biệt

Không nên dùng một trường `version=3` chung rồi suy luận tất cả thành phần đều ở thế hệ 3. Có ít nhất **bảy trục phiên bản** độc lập:

| Trục | Ví dụ | Quyết định điều gì? | Không nên nhầm với |
| --- | --- | --- | --- |
| **Phiên bản service/image** | `auth-service 4.8.2` | Code và dependency được deploy | Định dạng hiện lưu cho từng user |
| **Phiên bản API contract** | `/auth/v2` hoặc message `schema_version=2` | Cấu trúc request/response/event | Work factor của KDF |
| **Định dạng verifier** | `argon2id-phc-v19`, `bcrypt-2b`, `pbkdf2-v1` | Parser, thuật toán và encoding cần đọc | Chính sách ghi mới của toàn hệ thống |
| **Version thuật toán/metadata KDF** | Argon2 `v=19`, bcrypt prefix; `m/t/p`, iterations | Cách tính để verify chính xác một record | SemVer của microservice |
| **Phiên bản chính sách hash** | `password-policy-2026Q4` | Thuật toán đích, cost, độ dài, migration rules | Credential đã thay đổi thực sự hay chưa |
| **Phiên bản pepper/key** | `pepper-key-v3` | Bí mật/version dùng trong scheme password verifier | Salt của từng tài khoản |
| **Phiên bản trạng thái credential** | `verifier_revision=17`, `credential_epoch=6` | Kiểm soát ghi đồng thời và thu hồi phiên | Library version hoặc policy version |

**Điểm đặc biệt quan trọng:** thay đổi từ bcrypt sang Argon2id **không đồng nghĩa** người dùng đã đổi mật khẩu. Rehash cùng mật khẩu bằng cost mới **không nhất thiết nên thu hồi tất cả session**. Ngược lại, đổi/reset mật khẩu có thể vẫn cùng thuật toán, nhưng phải cập nhật **epoch của credential** để áp chính sách vô hiệu hóa phiên.

### 2.1. Verifier lưu được đọc trong tương lai

Một encoded verifier Argon2id có thể trông như:

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded_salt>$<encoded_digest>
```

Đây là **chuỗi minh họa chứa placeholder**, không phải giá trị có thể verify. Nó mô tả rằng **record tự mang metadata để verifier đọc đúng salt và cost đã dùng lúc tạo**. Service đọc không được thay `m/t/p` bằng thông số policy mới để so với digest cũ.

Với bcrypt, prefix/cost và salt nằm trong chuỗi; với PBKDF2/scrypt, nhiều ứng dụng lưu thông số ở các cột hoặc format riêng. Định dạng phải có **allowlist**, version và giới hạn tài nguyên rõ ràng trước khi chạy KDF.

### 2.2. Version ứng dụng mới không có nghĩa tất cả record mới

Ngay cả sau khi 100% Pod đang chạy phiên bản service mới, DB vẫn có thể chứa **bcrypt hoặc PBKDF2 cũ** của tài khoản chưa đăng nhập lại. Một ứng dụng có thể có **code phiên bản mới**, **chính sách ghi Argon2id** và **dữ liệu lưu nhiều phiên bản**. Cả ba nhận định đều đúng cùng lúc.

## 3. Mô hình hệ thống thực tế

Xét một deployment có các thành phần:

- **Auth API:** nhận yêu cầu đăng nhập, kiểm soát tốc độ, xác minh mật khẩu và phối hợp MFA.
- **Password-change/reset API:** kiểm tra quyền đổi/reset và tạo verifier mới.
- **Credential store:** lưu encoded verifier, format ID và trạng thái credential.
- **Session service:** cấp hoặc thu hồi phiên theo quy tắc account/session và credential epoch.
- **Worker/import:** đôi khi tạo hoặc kích hoạt credential cho tài khoản đã nhập.
- **Cache/replica:** giảm độ trễ nhưng có thể chứa trạng thái cũ.
- **Secret manager/KMS:** cung cấp thao tác hoặc key pepper theo phiên bản được cấp quyền.
- **Event bus:** lan truyền sự kiện credential thay đổi cho các consumer.

```mermaid
flowchart TD
    C["Client / password manager"] --> G["API Gateway + HTTPS"]
    G --> A["Auth service — reader/verify"]
    G --> R["Password reset/change — writer"]
    I["Import/admin worker — writer"] --> P["Credential API / single-writer policy"]
    R --> P
    P --> DB[("Credential DB — verifier, revision, epoch")]
    A --> DB
    A --> M["MFA / Account policy"]
    M --> S["Session service"]
    S --> SC[("Session/epoch cache")]
    DB --> O["Transactional outbox"]
    O --> E["Event bus / consumers"]
    E --> SC
    A --> K["Secret manager/KMS — pepper version"]
    P --> K
```

**Không nhất thiết phải tách thành nhiều service.** Một số tổ chức hợp nhất Auth và Password API để giảm khả năng bất nhất và giữ một **quyền sở hữu credential** rõ ràng. Dù triển khai monolith hay microservices, bất kỳ node/version nào có thể đọc hoặc ghi verifier đều cần tuân theo cùng contract.

### 3.1. Service nào thực sự cần thấy password?

Ưu tiên **giảm số service nhận mật khẩu rõ**:

- Client gửi mật khẩu qua HTTPS tới **đầu mối xác thực được phân quyền**; các service khác nhận kết quả xác thực/claims hoặc token đã được phát hành đúng protocol.
- Không gửi mật khẩu, hash trung gian hay pepper qua event bus để “dịch vụ khác verify lại”.
- Gateway không nên log request body có mật khẩu; tracing phải có allowlist trường.
- Password-change service có thể cần plaintext **mật khẩu mới** để hash, nhưng không nên chuyển plaintext qua queue cho một worker bất đồng bộ xử lý lúc khác.

Việc service A không cần mật khẩu rõ là lợi ích bảo mật riêng, ngoài vấn đề tương thích version.

## 4. Ma trận tương thích giữa writer và reader

Tưởng tượng trong một thời gian có hai format:

- **F1:** bcrypt legacy với thông số đã lưu.
- **F2:** Argon2id PHC format hiện hành.

Ta có các phiên bản service:

| Loại service | Đọc F1 | Đọc F2 | Ghi F1 | Ghi F2 | Vai trò rollout |
| --- | :---: | :---: | :---: | :---: | --- |
| **S0 — legacy** | Có | **Không** | Có | Không | Phải rời khỏi đường đọc trước khi phát hành F2 |
| **S1 — compatible** | Có | Có | Theo policy chuyển tiếp | Theo policy, ban đầu chưa bật | Deploy reader tương thích |
| **S2 — new-writer** | Có | Có | **Không** | Có | Phát hành F2 trong khi còn đọc F1 |
| **S3 — legacy-closed** | Không cho login | Có | Không | Có | Cutoff sau xử lý tài khoản còn F1 |

Một ma trận này mô tả **khả năng**, nhưng chưa xác định một rollout có an toàn hay không. Cần biết **node nào có thể nhận traffic, writer nào có quyền ghi**, vùng DR có thể failover và cache/replica đang có gì.

### 4.1. Quy tắc tương thích cơ bản

Nếu **bất kỳ active reader nào** có thể được phân phối một record F2, reader ấy phải **hỗ trợ F2** trước khi writer bắt đầu ghi F2. Nếu không, thành công đăng nhập phụ thuộc vào load balancer chọn Pod nào.

Viết gọn:

```text
Mọi record có thể được tạo bởi writer đang hoạt động
    phải đọc được bởi mọi reader có thể nhận record đó.

For all active writer outputs W:
    W ⊆ intersection(read_capabilities of reachable readers)
```

Điều kiện trên có thể được thực hiện bằng **một auth service tập trung có khả năng đọc mới**, hoặc **phân vùng/traffic routing được kiểm soát chặt**. Nếu dùng routing để cô lập vùng, phải chứng minh failover, cache, background job, replica và DR không dẫn tới reader cũ thấy F2. Thiết kế “sticky session sẽ luôn đưa user vào đúng node” thường **không đủ làm invariant bảo mật**.

### 4.2. Mỗi service giữ policy riêng là một dạng split-brain

Nếu `reset-service` ghi Argon2id, nhưng `admin-tool` vẫn dùng bcrypt, **một tài khoản có thể đi ngược lộ trình migration** mỗi lần người dùng yêu cầu hỗ trợ. Vì vậy mọi luồng tạo verifier phải dùng **chính sách writer chung**, được áp dụng bằng ownership, API contract và quyền ghi DB, không chỉ chia sẻ một file cấu hình không có kiểm soát.

**Ưu tiên một authority cho credential writes.** Chỉ cấp quyền ghi password verifier cho credential service hoặc lớp lưu trữ trung gian được quản lý. Nếu nhiều service cần ghi trực tiếp, chúng phải dùng cùng **policy version được cưỡng chế ở server**, chứ không tự chọn thuật toán.

## 5. Trình tự rollout an toàn: expand → migrate → contract

Thay đổi cần **nhiều giai đoạn** vì không thể cập nhật đồng thời mọi reader, writer, worker và vùng triển khai.

```mermaid
flowchart TD
    A["S0: chỉ reader/writer legacy"] --> B["EXPAND: deploy reader hiểu F1 và F2"]
    B --> C{"Mọi reader reachable/DR đã hiểu F2?"}
    C -- "Chưa" --> D["Không bật ghi F2; đo và sửa coverage"]
    D --> C
    C -- "Rồi" --> E["MIGRATE: chỉ writer F2, reader vẫn F1/F2"]
    E --> F["Rehash khi MATCH; reset/đổi dùng F2"]
    F --> G["Inventory legacy + xử lý tài khoản dormant"]
    G --> H{"Đạt cutoff/recovery readiness?"}
    H -- "Chưa" --> G
    H -- "Rồi" --> I["CONTRACT: legacy login bị từ chối, recovery an toàn"]
    I --> J["Gỡ reader/dependency cũ, giữ policy history riêng nếu cần"]
    J --> K["Quản lý backup/retention và regression tests"]
```

### Giai đoạn A — EXPAND reader

1. Đưa adapter đọc **F1 và F2** vào tất cả node có thể xử lý login, gồm vùng dự phòng.
2. Trong giai đoạn này **chưa bật writer F2**, vì node phiên bản cũ chưa rời traffic có thể vẫn không biết F2.
3. Kiểm tra format/algorithm allowlist, giới hạn `m/t/p`, bcrypt cost, PBKDF2 iterations và scrypt `N/r/p` **trước KDF**.
4. Triển khai schema có thể chứa metadata mới mà không làm gãy binary cũ, nếu hệ thống dùng cột phiên bản/format riêng.
5. Chứng minh phiên bản mới hiểu cả **verifier thật được tạo bằng thư viện** lẫn dữ liệu legacy đã được cấp phép, không chỉ một chuỗi placeholder.

### Giai đoạn B — MIGRATE writer

1. Sau khi xác nhận coverage reader, đặt writer policy thành **F2-only** ở tất cả registration, change, reset, admin và import flows.
2. Các account F1 vẫn có thể đăng nhập trong thời gian chuyển tiếp qua adapter được phê duyệt.
3. Sau `MATCH` với F1, service **hash lại mật khẩu rõ vừa xác minh** bằng F2 với salt mới, rồi cập nhật DB theo CAS/version.
4. Ghi nhận `hash_created_format` sau **commit**, không chỉ khi code nhảy vào branch.
5. Cảnh báo lập tức nếu xuất hiện **bất kỳ writer F1 mới**.

### Giai đoạn C — CONTRACT reader

1. Kiểm kê tất cả **current verifier** F1 và tài khoản chưa hoạt động; không kết luận đủ điều kiện từ log 30 ngày không có F1.
2. Chuẩn bị **recovery/reset an toàn** cho account chưa được di trú, hoặc vô hiệu hóa password credential khi đã có phương thức hợp lệ khác.
3. Bật **server-side cutoff**: không verify F1 trong login; response công khai không tiết lộ account đang dùng F1.
4. Đo tỉ lệ recovery, support load, KDF saturation và sự kiện legacy sau cutoff.
5. Chỉ sau khi không còn phụ thuộc hợp lệ mới gỡ code/library F1 cho login. **History-only verifier** nếu còn phải được cô lập và có retention rõ.

**Không đảo thứ tự:** bật F2 writer trước khi reader sẵn sàng gây lỗi đăng nhập; tắt F1 reader trước khi có recovery gây khóa account; giữ F1 writer trong khi đã bật policy mới có thể **downgrade** dữ liệu đã nâng cấp.

## 6. Version của API contract và version của verifier

Khi một auth endpoint dùng `/v2/login`, điều đó **không buộc** nó chỉ hỗ trợ Argon2id. Version API mô tả **cách client trao đổi** với service; format verifier được xác định bởi **dữ liệu phía server** và policy nội bộ.

Ví dụ:

```http
POST /auth/v2/login HTTP/1.1
Content-Type: application/json

{
  "identifier": "demo@example.invalid",
  "password": "<password-entered-by-user>"
}
```

Đây là **request minh họa**, không phải mật khẩu thực. Client không được truyền `algorithm=sha1`, `allow_legacy=true`, `pepper_version=1` hoặc `skip_mfa=true` để điều khiển máy chủ.

### 6.1. Response công khai và contract nội bộ

| Thành phần | Contract nên có | Không nên có |
| --- | --- | --- |
| **Client login** | Kết quả chung, MFA challenge hoặc session an toàn | Raw password hash, salt, cost, key ID, `account_exists` |
| **Auth service → credential repository** | User ref nội bộ, encoded verifier + format metadata + row revision | User-supplied verifier từ request |
| **Auth → session service** | Auth context đã chứng minh, `credential_epoch` và policy outcome được bảo vệ | Mật khẩu rõ hoặc pepper |
| **Credential → event consumers** | `event_id`, `user_ref`, `credential_epoch`, event schema/version, timestamp | Candidate password, PHC string, reset token |
| **Metrics/analytics** | Số lượng theo nhóm format/policy/outcome, latency bucket | Email/password/hash làm metric label |

Nếu một service con cần “biết mật khẩu đúng chưa”, hãy cho nó nhận **xác nhận đã được xác thực theo cơ chế tin cậy**, không lặp lại mật khẩu ở mỗi microservice. Điều này cũng giảm nhu cầu duy trì tất cả thư viện KDF ở khắp hệ thống.

### 6.2. Dùng version để thay đổi event schema

Ví dụ một event **không chứa bí mật**:

```json
{
  "schema_version": 2,
  "event_type": "auth.credential.changed",
  "event_id": "example-evt-9a",
  "user_ref": "internal-user-ref-17",
  "credential_epoch": 12,
  "verifier_revision": 31,
  "change_kind": "password_reset"
}
```

Những giá trị này là **mẫu giả**, không phải sự kiện sản xuất. `schema_version` quy định parser message; `credential_epoch` biểu diễn thay đổi credential thật; `verifier_revision` quản lý ghi DB. Consumer cần phiên bản hóa event **tương thích tiến/lùi**, có policy khi gặp phiên bản không biết và chống xử lý event cũ đến trễ.

## 7. Hai counter đặc biệt: verifier_revision và credential_epoch

Trong hệ thống phân tán, chỉ có một cột `version` dễ gây lỗi logic. Hãy xem xét **hai khái niệm tách biệt**:

- **`verifier_revision`**: tăng khi nội dung lưu credential thay đổi, bao gồm rehash đổi format/cost và đổi/reset mật khẩu. Dùng để **CAS**, phát hiện ghi đồng thời và tránh ghi đè.
- **`credential_epoch`**: tăng khi **quyền sử dụng mật khẩu hoặc trạng thái xác thực được thay đổi về bản chất**, như đổi/reset/thu hồi password credential theo policy. Dùng trong đánh giá phiên, sự kiện thu hồi và chống cấp session dựa trên trạng thái lỗi thời.

### 7.1. Bảng minh họa

| Thao tác | verifier_revision | credential_epoch | Giải thích |
| --- | :---: | :---: | --- |
| Đăng ký tài khoản mới | Khởi tạo | Khởi tạo | Đặt trạng thái đầu tiên |
| **Rehash-on-login**: bcrypt → Argon2id nhưng cùng password | **Tăng** | Thường **giữ nguyên** | Đổi biểu diễn lưu trữ, không phải người dùng đổi mật khẩu |
| **Tăng Argon2id cost** sau MATCH | **Tăng** | Thường **giữ nguyên** | Thay work factor, không cấp quyền mới |
| **Đổi mật khẩu** hợp lệ | **Tăng** | **Tăng** | Credential cũ cần bị vô hiệu theo policy |
| **Reset mật khẩu** hợp lệ | **Tăng** | **Tăng** | Đánh giá thu hồi các session/token trước đó |
| **Vô hiệu hóa password login** | Có thể tăng | **Tăng** hoặc phiên bản trạng thái auth riêng | Chính sách xác thực đã đổi |
| **Phát hành phiên mới** | Không đổi | Không đổi | Session ghi nhận epoch hiện tại |

Đây là một mô hình đề xuất, không phải định nghĩa bắt buộc của mọi hệ thống. Có hệ thống dùng tên `credential_generation`, `security_stamp`, `password_changed_at` hoặc một số epoch riêng. Điều quan trọng là **định nghĩa bất biến** và kiểm thử. Dùng timestamp đơn lẻ có thể gặp độ phân giải thấp, lệch đồng hồ và race; counter tăng **nguyên tử tại authority** thường dễ lập luận hơn.

### 7.2. Vì sao không tăng credential_epoch khi chỉ rehash?

Nếu một user login qua vùng A và A nâng cost, rồi vùng B cũng nâng cost vì policy khác, tăng epoch mỗi lần rehash có thể làm **phiên đăng nhập hợp lệ bị thu hồi hàng loạt** dù người dùng không đổi password. Một luồng “tối ưu hóa lưu trữ” trở thành sự kiện an ninh làm gián đoạn sản phẩm.

Vì vậy cần tách thay đổi **biểu diễn verifier** khỏi thay đổi **quyền xác thực**. Nhưng nếu một sự kiện rehash thực sự có hàm ý bảo mật khác theo tổ chức, chính sách có thể quyết định cách xử lý khác — phải được ghi rõ, không phải hành vi phát sinh ngẫu nhiên từ cột version dùng chung.

### 7.3. Vì sao session cần chú ý tới credential_epoch?

Một session hoặc auth flow có thể được tạo từ trạng thái `epoch=7`. Khi user reset mật khẩu, DB tăng epoch lên 8. Nếu session service hoặc resource server tiếp tục chấp nhận phiên có epoch 7 **mà không kiểm tra chính sách thu hồi**, người dùng có thể đã đổi password nhưng phiên cũ vẫn hợp lệ ngoài dự kiến.

Với JWT tự chứa, kiểm tra epoch có thể yêu cầu tra trạng thái revocation/epoch từ authority hoặc chấp nhận một **cửa sổ mất hiệu lực được xác định** đến khi token hết hạn; không có phép màu vừa hoàn toàn stateless vừa thu hồi ngay mọi token mà không có kênh kiểm tra/trạng thái khác.

## 8. Schema lưu trữ gợi ý và transaction CAS

Ví dụ schema đơn giản, **không phải migration SQL áp dụng trực tiếp**:

```sql
CREATE TABLE account_credentials (
    user_id BIGINT PRIMARY KEY,
    encoded_verifier TEXT NOT NULL,
    verifier_format VARCHAR(64) NOT NULL,
    verifier_revision BIGINT NOT NULL DEFAULT 1,
    credential_epoch BIGINT NOT NULL DEFAULT 1,
    policy_version VARCHAR(64) NOT NULL,
    pepper_key_version VARCHAR(64),
    password_changed_at TIMESTAMP NOT NULL,
    last_rehashed_at TIMESTAMP
);
```

Các tên cột chỉ minh họa. Nếu một tài khoản có **nhiều phương thức đăng nhập** (password, passkey, SSO), cần mô hình identity/credential tách biệt và định nghĩa epoch theo **phạm vi thu hồi** của từng phương thức.

### 8.1. CAS khi rehash cùng mật khẩu

```sql
-- PSEUDOCODE SQL: hash mới được tính từ candidate đã verify MATCH.
UPDATE account_credentials
SET encoded_verifier = :new_encoded_argon2id,
    verifier_format = 'argon2id-phc-v19',
    policy_version = :current_policy_version,
    verifier_revision = verifier_revision + 1,
    last_rehashed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision
  AND credential_epoch = :observed_epoch;

-- Updated rows = 1: rehash thành công.
-- Updated rows = 0: đã có write cạnh tranh; KHÔNG ghi đè mù quáng.
-- Không tăng credential_epoch chỉ vì rehash đổi format/cost.
```

**Điều kiện quan trọng:** dữ liệu dùng trong `WHERE` phải đến từ snapshot tin cậy; counter được tăng nguyên tử tại **writer authority**. Nếu một node ở region A chỉ cập nhật bản local rồi hai region khác nhau cùng chấp nhận write, CAS trên local replica **không đủ** để bảo đảm global ordering.

### 8.2. Đổi/reset mật khẩu phải tăng epoch

```sql
-- PSEUDOCODE SQL: trong một transaction có quyền đổi/reset hợp lệ.
UPDATE account_credentials
SET encoded_verifier = :new_encoded_verifier,
    verifier_format = :new_format,
    policy_version = :policy_version,
    verifier_revision = verifier_revision + 1,
    credential_epoch = credential_epoch + 1,
    password_changed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision;

-- Trong transaction/atomic boundary tương thích:
--   consume valid reset token (nếu là reset);
--   add previous verifier to password_history theo retention;
--   record outbox intent để revoke sessions/notify user;
--   COMMIT.
```

Nếu session store hoặc email provider nằm ngoài database transaction, cần **outbox + xử lý có thể retry/reconcile**. Không báo “đã thu hồi tất cả phiên” nếu event chưa được xử lý xong theo độ bảo đảm của kiến trúc.

### 8.3. Hai request đến từ hai service version khác nhau

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth S2
    participant B as Reset S2
    participant DB as Credential authority
    U->>A: Login với mật khẩu hiện tại
    A->>DB: Read F1, revision=10, epoch=4
    DB-->>A: Snapshot verifier F1
    Note over A: Verify F1 MATCH; chuẩn bị rehash F2
    U->>B: Reset hợp lệ sang mật khẩu mới
    B->>DB: Change password; revision=11, epoch=5
    DB-->>B: Commit OK
    A->>DB: Rehash CAS expected revision=10, epoch=4
    DB-->>A: Conflict — 0 rows updated
    Note over A: Không hồi sinh mật khẩu cũ
    A->>DB: Re-check epoch/state trước cấp session
    DB-->>A: Epoch=5
    A-->>U: Yêu cầu xác thực lại theo policy
```

Đây là lý do không thể chỉ nói “service version mới chạy ổn”. **Tính đúng đắn của credential** cần cơ chế nhất quán và điều kiện ghi cả khi mọi service đều dùng cùng library.

## 9. Chọn một authority cho credential trong multi-region

### 9.1. Vấn đề eventual consistency

Nếu region A và B đọc/ghi password verifier vào **hai bản sao cuối cùng mới hội tụ**, có thể xảy ra:

1. A chấp nhận reset password từ P1 sang P2 và tăng epoch.
2. B vẫn có snapshot cũ P1; tiếp tục verify P1 và tạo session.
3. B đồng thời rehash P1 hoặc cập nhật phiên bản local.
4. Khi replication hội tụ, hệ thống phải chọn xung đột giữa P1/P2. Một chính sách last-write-wins theo timestamp có thể **làm sống lại P1**.

Đối với credential và việc thu hồi truy cập, cách giải quyết xung đột “eventual last write wins” **không nên được xem là an toàn mặc định**. Lệch đồng hồ, đồng bộ trễ và failover làm lý luận về “bản mới nhất” phức tạp.

### 9.2. Một số kiến trúc khả thi

| Kiến trúc | Ưu điểm | Điều phải kiểm soát |
| --- | --- | --- |
| **Single primary/leader credential store** | Thứ tự write rõ ràng, CAS mạnh | Failover, quorum và độ trễ cross-region |
| **Per-user home region** | Có một writer/authority cho từng user | Routing/fencing khi chuyển home region và xử lý region outage |
| **Distributed strongly consistent DB** | Điều kiện ghi/đọc có linearizable semantics theo thiết kế | Chi phí latency, tính sẵn sàng và giới hạn triển khai |
| **Eventual replica chỉ phục vụ cache/read** | Giảm latency/DB load | Không dùng stale verifier để cấp session trái policy |
| **All-region active-active writes** | Khả dụng rộng | Cần conflict resolution nghiêm ngặt; CAS local không đủ |

**Khuyến nghị thiết kế:** Có một **nguồn sự thật có thứ tự nhất quán** cho mỗi account/credential và quy tắc **read freshness** tại thời điểm phát hành session. Một read replica có thể dùng cho dữ liệu ít nhạy cảm, nhưng **read stale password verifier** và **read stale credential_epoch** có thể làm sai chính sách đổi/reset.

### 9.3. Fencing khi failover

Trong một hệ thống có leader, nếu leader cũ chưa biết mình đã mất quyền, nó có thể tiếp tục nhận write trong một khoảng ngắn. Dùng **fencing token/term** hoặc cơ chế của database/consensus để bảo đảm writer có epoch lãnh đạo cũ **không thể commit** khi leader mới đã được chọn.

Không dùng timestamp của máy ứng dụng như bằng chứng tuyệt đối writer mới hơn. Đồng hồ có thể lệch; muốn bảo đảm thứ tự credential cần authority cung cấp ordering hoặc transaction semantics đúng.

## 10. Cache verifier và session: stale data là vấn đề bảo mật

### 10.1. Cache password verifier thường không phải tối ưu miễn phí

Cache `encoded_verifier` trong nhiều service tạo các bản sao nhạy cảm và có thể cho đăng nhập bằng mật khẩu cũ **sau khi user reset**, nếu cache chưa bị vô hiệu. Ngay cả khi dùng Argon2id tốt, **KDF được thực hiện trên candidate phù hợp với bản verifier cũ** vẫn có thể trả MATCH.

Nếu cần cache:

- Xác định **TTL rất rõ** và rủi ro stale credential được chấp nhận (nếu có).
- Dùng **revision/epoch** để quyết định cache entry còn hợp lệ, tránh đọc vô hạn.
- Chủ động invalidation sau password change/reset bằng event và/hoặc kiểm tra authority.
- Với hành vi an ninh nhạy cảm, có thể yêu cầu **strong read** từ credential authority thay vì dựa hoàn toàn vào cache.
- Không chia sẻ cache verifier rộng cho service không cần password verify; bảo vệ RAM, dump, logs và quyền truy cập.

### 10.2. Event-driven invalidation không đồng nghĩa thu hồi tức thì

Một event `auth.credential.changed` có thể bị trễ, được phát **ít nhất một lần**, tới sai thứ tự hoặc consumer bị downtime. Nếu session service chỉ dựa vào event để cập nhật local cache, có một **cửa sổ stale**.

Những lựa chọn cần mô tả trung thực:

1. **Introspection/authoritative epoch check** khi cần quyết định truy cập: tăng độ mới nhưng tốn latency/dependency.
2. **Short-lived token + eventual revocation:** giảm cửa sổ nhưng không phải thu hồi tức thì.
3. **Push invalidation + periodic reconciliation:** giảm stale trong vận hành bình thường, vẫn cần xử lý mất event/outage.
4. **Session DB với transactional authority** cho các quyết định đặc biệt nhạy cảm.

Không tuyên bố “reset mật khẩu sẽ tự thu hồi ngay mọi JWT” chỉ vì đã publish một event bất đồng bộ.

### 10.3. Mã giả consumer idempotent và monotonic

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class CredentialChanged:
    event_id: str
    user_ref: str
    credential_epoch: int
    schema_version: int


def apply_epoch_event(event: CredentialChanged, epoch_store) -> str:
    # epoch_store là một adapter atomic, dùng schema đã xác minh và
    # nguồn sự kiện được xác thực; không phải dict in-memory production.
    if not isinstance(event, CredentialChanged):
        return "invalid"
    if event.schema_version != 2 or event.credential_epoch < 1:
        return "unsupported"
    if not event.event_id or not event.user_ref:
        return "invalid"

    # atomic_max là thao tác có tính nguyên tử/tính đơn điệu trên
    # cùng key user_ref, tránh event cũ ghi lùi epoch mới hơn.
    applied = epoch_store.atomic_max(
        user_ref=event.user_ref,
        new_epoch=event.credential_epoch,
        idempotency_key=event.event_id,
    )
    return "applied" if applied else "duplicate_or_old"
```

**Giới hạn:** ví dụ chỉ biểu diễn consumer và invariant **epoch không giảm**. Nó chưa triển khai transport authentication, authorization, replay window, transactional outbox hoặc session invalidation. Việc tin một event đến từ bus phải dựa trên danh tính nguồn được cấp quyền, không dựa vào `schema_version=2` do một client tùy ý gửi.

## 11. Policy version giữa service: tránh cấu hình “trôi”

Ngay cả khi mọi service đều đọc Argon2id, chúng có thể **khác policy cost**:

- A tạo `m=65536,t=3,p=1`, B tạo `m=32768,t=2,p=1`.
- A tự động rehash lên cost của nó; B thấy hash “khác policy” và rehash **xuống cost thấp hơn**.
- Hai request qua A/B gây **rehash ping-pong**, tốn CPU/RAM và tạo thêm CAS conflict.

Do đó phải phân biệt **reader tương thích với nhiều cost hợp lệ** và **writer buộc dùng policy mục tiêu duy nhất**.

### 11.1. Invariant không downgrade

Một cách đặt luật:

```text
Reader:
    verify(stored_format, stored_parameters) theo allowlist + cost bounds

Writer:
    create_hash(candidate, approved_active_policy)

Rehash decision:
    only when verified MATCH
    and stored verifier is eligible for upgrade to active policy
    never rehash to a policy known to be weaker or retired
```

Không lấy `check_needs_rehash` giữa hai instance có cấu hình khác nhau làm cơ chế quyết định **tính mới hơn** của policy. Hàm `check_needs_rehash` của thư viện có thể so tham số với config cục bộ, **không biết chính sách bảo mật toàn hệ thống**. Chỉ tiến hành rehash khi policy version/target đã được cấp quyền rõ ràng.

### 11.2. Policy authority và drift detection

| Yêu cầu | Cách thực hiện |
| --- | --- |
| Tất cả writer biết target | Một nguồn policy ký/xác thực, triển khai có phê duyệt |
| Không ghi format cũ khi config bị lùi | Storage/credential API từ chối writer policy đã retired |
| Phiên bản hỗ trợ cũ nhưng không downgrade | Reader allowlist tách writer allowlist |
| Service cũ quay lại do rollback | Startup/health check xác nhận **minimum writer policy** |
| Rollout multi-region khác tốc độ | Báo cáo coverage từng region/worker/DR, không chỉ một dashboard tổng |
| Có nhu cầu FIPS/khả năng thư viện khác | Target algorithm theo quy định phù hợp, không giả định mọi hệ thống đều giống nhau |

**Không có “một số cost an toàn tuyệt đối”.** Argon2id/bcrypt/scrypt/PBKDF2 cần benchmark memory/latency/tải và tuân thủ yêu cầu hiện hành. Điều cốt lõi của bài là **mọi service ghi theo cùng chính sách đang có hiệu lực**, không tự ý chỉnh cost riêng.

## 12. Pepper và key version khi triển khai không đồng đều

Một số hệ thống bổ sung **pepper hoặc thao tác HMAC** để bảo vệ password verifier theo threat model. Pepper khác salt: **salt ngẫu nhiên riêng cho từng verifier thường không phải bí mật**, còn pepper phải ở secret manager/KMS/HSM với quyền và vòng đời riêng.

### 12.1. Phân tách khả năng dùng key và policy writer

| Tình trạng | Reader | Writer |
| --- | --- | --- |
| Transition từ key K1 sang K2 | Có thể cần xác minh scheme K1 và K2 theo policy | **Chỉ tạo verifier dùng K2** khi đã đủ readiness |
| Sau cutoff K1 | Không còn dùng K1 cho login; account chưa chuyển cần recovery | Chỉ K2 |
| Pepper/KMS outage | `ERROR/UNAVAILABLE`, xử lý fallback đã phê duyệt không bypass key | Không tạo hash bằng scheme yếu hơn |
| Kho history/backup còn K1 | Xem xét retention và reader history chuyên biệt | Không tự mở lại login bằng K1 |

**Không bật K2 writer khi một auth node cần thiết không thể xác minh K2**. Ngược lại, không cho node còn K1 dùng **K1 để ghi mới** chỉ vì nó chưa được cập nhật.

### 12.2. Thiết kế key version có quyền hạn rõ

- Ghi **key ID/version không bí mật** trong record theo scheme được phê duyệt, nhưng không ghi key material.
- Nếu một scheme dùng pepper **trước KDF**, adapter phải áp dụng **đúng scheme của verifier cũ**; không tự thay thứ tự phép toán rồi mong verify đúng.
- Nếu dùng KMS/HSM cho HMAC, đánh giá whether key material có xuất vào process hay thao tác được thực hiện bên trong dịch vụ quản lý khóa.
- Secret rotation cần **readiness, key access, migration, recovery và cutoff** như format migration.
- Hạn chế quyền đọc/verify theo key version; không để service bất kỳ có thể tải mọi key cũ.

**Không mặc định “pepper ở KMS” nghĩa process hoàn toàn không thấy secret hoặc input nhạy cảm.** Nó phụ thuộc API và thiết kế crypto cụ thể.

## 13. Bảo mật khi service cũ hoặc lỗi cố tình downgrade

Trong rollout phân tán, service cũ có thể **vô tình** hoặc **do bị chiếm quyền** tạo verifier yếu, gửi event schema cũ hoặc chấp nhận token đã thu hồi. Mô hình phòng vệ không thể chỉ tin rằng “nhóm đã deploy đúng phiên bản”.

### 13.1. Những đường downgrade cần chặn

| Đường | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Writer downgrade** | Old reset worker ghi bcrypt sau khi user đã có Argon2id | Writer authority cưỡng chế target policy + quyền ghi tối thiểu |
| **Reader fallback yếu** | Parse F2 lỗi rồi tự thử MD5/SHA-1 | Format allowlist, `ERROR` và recovery; không guessing |
| **Rehash downgrade** | Node cost thấp ghi đè hash cost cao | Policy authority và điều kiện chỉ upgrade |
| **Event downgrade** | Event epoch 8 đến sau epoch 9 và cache bị ghi lùi | Atomic max/monotonic state + idempotency |
| **Credential rollback** | Restore DB snapshot trước lúc reset | Reconciliation và fencing, không hồi sinh password cũ |
| **Key downgrade** | KMS lỗi thì bỏ pepper/HMAC | Fail-safe theo scheme, không bypass |
| **Auth bypass** | Node cũ cấp session khi password MATCH nhưng chưa MFA | Session service kiểm tra assurance/policy tối thiểu |
| **Client-driven version** | Client gửi `format=md5` | Bỏ qua/loại request; source of truth là server |

### 13.2. Không gửi password/hash qua service bus để giải bài toán version

Một anti-pattern là phát message:

```json
{
  "type": "verify",
  "user": "demo",
  "password": "<actual-secret>",
  "stored_hash": "<database-verifier>",
  "pepper": "<secret-key>"
}
```

Đây là **mẫu phản diện**. Queue/bus có thể lưu message vào retry/DLQ, debug consumer, trace, snapshot và backup; nó tạo nhiều nơi giữ bí mật hơn và làm mọi consumer phải đồng bộ version của KDF. Tập trung việc verify ở service tin cậy, trả kết quả xác thực đã được chứng minh, không phát tán vật liệu mật mã qua event stream.

## 14. Cơ chế “compatibility gate” bằng Python

Ví dụ sau **không triển khai Argon2id/bcrypt thật**, mà kiểm soát điều kiện **được phép bật writer format F2** khi mọi reader có khả năng truy cập F2 đều tương thích. Đây là logic kiểm tra configuration/capability dùng cho rollout; trong production phải lấy dữ liệu từ **deployment inventory tin cậy** và có xét routing, DR, worker, replica, health, phiên bản image thực.

```python
from dataclasses import dataclass
from enum import Enum


class Readiness(str, Enum):
    READY = "ready"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ReaderDeployment:
    name: str
    reachable_for_auth: bool
    supported_formats: frozenset[str]
    ready: bool


@dataclass(frozen=True)
class WriterPolicy:
    active_format: str
    minimum_policy_generation: int


LEGACY_FORMAT = "bcrypt-2b"
CURRENT_FORMAT = "argon2id-phc-v19"


def can_activate_writer_format(
    readers: tuple[ReaderDeployment, ...],
    candidate_policy: WriterPolicy,
) -> Readiness:
    if not readers or candidate_policy.minimum_policy_generation < 1:
        return Readiness.BLOCKED
    if candidate_policy.active_format != CURRENT_FORMAT:
        return Readiness.BLOCKED

    for reader in readers:
        # Inventory phải bao gồm tất cả reader có thể nhận verifier F2,
        # kể cả region dự phòng/canary/instance rollback còn reachable.
        if reader.reachable_for_auth:
            if not reader.ready:
                return Readiness.BLOCKED
            if candidate_policy.active_format not in reader.supported_formats:
                return Readiness.BLOCKED

    return Readiness.READY


before_rollout = (
    ReaderDeployment("region-a", True,
                     frozenset({LEGACY_FORMAT, CURRENT_FORMAT}), True),
    ReaderDeployment("region-b", True,
                     frozenset({LEGACY_FORMAT}), True),
)
after_rollout = (
    ReaderDeployment("region-a", True,
                     frozenset({LEGACY_FORMAT, CURRENT_FORMAT}), True),
    ReaderDeployment("region-b", True,
                     frozenset({LEGACY_FORMAT, CURRENT_FORMAT}), True),
)
target = WriterPolicy(CURRENT_FORMAT, minimum_policy_generation=2)

assert can_activate_writer_format(before_rollout, target) == Readiness.BLOCKED
assert can_activate_writer_format(after_rollout, target) == Readiness.READY
```

**Bốn giới hạn bắt buộc nhớ:**

1. Đây là **gate minh họa**, không phải nguồn chân lý cho những service khác. Một inventory **thiếu node** có thể trả READY sai; phải chứng minh phạm vi khám phá đầy đủ.
2. Nó kiểm tra **format support**, không chứng minh thư viện verify đúng, cost bounds, pepper KMS, Unicode hay mọi phiên bản protocol.
3. Nếu có reader chỉ dùng cho history hoặc một service có quyền ghi bằng đường khác, phải kiểm riêng; một `frozenset` capability không đủ cho toàn topology.
4. Một policy `minimum_policy_generation` cần được **cưỡng chế tại writer authority** và lưu/audit đúng phiên bản. Chỉ có trường số không tự chặn một Pod cũ.

### 14.1. Kiểm tra writer không được ghi thấp hơn policy authority

Mã giả cấp API:

```text
PSEUDOCODE — request của một service có danh tính được xác thực:

write_credential(command):
    authorize_service_identity(command.caller)
    active_policy = policy_authority.current()
    if command.format != active_policy.writer_format:
        reject("unsupported_writer_format")
    if command.policy_generation < active_policy.minimum_generation:
        reject("retired_policy_generation")

    bound_metadata = validate_format_and_kdf_parameters(command.verifier)
    if not bound_metadata.matches(active_policy):
        reject("verifier_policy_mismatch")

    db.transaction:
        enforce_expected_verifier_revision_or_fencing()
        write_verifier_and_revision()
        if command.kind in [PASSWORD_CHANGE, PASSWORD_RESET]:
            increment_credential_epoch()
            insert_outbox_event()
        commit()
```

Các điều kiện này phải chạy **ở trusted service**, không chỉ trong frontend hoặc code của chính client gọi API. Nếu một worker có quyền sửa thẳng DB, policy ở API có thể bị bypass; thu hẹp quyền write và audit đường DB là phần của thiết kế.

## 15. Deployment, dependency và schema version

### 15.1. Thư viện Argon2id/bcrypt khác phiên bản giữa node

Node A có thư viện đọc PHC và xử lý input dài khác node B; PBKDF2 backend có behavior giới hạn khác; bcrypt Python ở phiên bản mới có thể từ chối input quá 72 byte trong khi bản cũ từng xử lý khác. Những khác biệt này có thể làm cùng password/hash cho kết quả **khác nhau**.

Để kiểm soát:

- Pin version dependency và OS crypto backend được duyệt; test matrix theo **thư viện/runtime**, không chỉ tên service.
- Dùng verifier test vectors giả gồm mật khẩu đúng/sai, Unicode, khoảng trắng, input dài, format/version legacy.
- Kiểm tra behavior bcrypt 72 byte và pre-hash legacy **đúng với dữ liệu tạo từ phiên bản cũ**.
- Parser/cost bounds được cập nhật đồng bộ trước khi bật format mới.
- Khi parser gặp encoded format không biết, trả **lỗi nội bộ an toàn**, không fallback thử SHA-1/MD5 hoặc “mật khẩu sai”.

### 15.2. Schema migration theo kiểu expand-contract

Khi đổi schema:

1. **Expand:** thêm cột `verifier_format`, `verifier_revision`, `credential_epoch`, `policy_version` với default/backfill rõ ràng; service cũ vẫn hoạt động theo contract được hỗ trợ.
2. **Backfill:** bổ sung metadata từ **record đáng tin cậy**, có idempotency và kiểm tra bất thường; không tự đoán thuật toán bằng chiều dài digest đơn thuần.
3. **Switch:** service mới ghi schema/policy mới; kiểm tra mọi reader có thể đọc.
4. **Contract:** sau khi không còn binary cũ và dữ liệu phù hợp, mới bỏ cột/field không còn dùng.

Không thực hiện `DROP COLUMN old_password_hash` trước khi xác nhận mọi reader/writer/DR đã dùng cấu trúc mới và recovery đã sẵn sàng. Ngược lại, giữ hai cột hash độc lập như hai nguồn sự thật lâu dài cũng dễ tạo **split-brain credential**; nên có một trường current verifier có authority rõ, các cột cũ chỉ phục vụ quá trình di trú được kiểm soát.

### 15.3. Vấn đề rolling deployment

Một cluster Kubernetes có thể cập nhật từng Pod. Tại cùng thời điểm:

- Pod cũ đang phục vụ request in-flight;
- Pod mới đã ready nhưng cache chưa ấm;
- Region khác chưa cập nhật;
- Job nền/cron/DR vẫn chạy binary cũ;
- Load balancer vẫn có thể route vào Pod sắp terminate.

Vì vậy cần **readiness gate, draining, deployment inventory, canary và quan sát post-deploy**; không lấy việc CI build mới đã thành công làm bằng chứng toàn hệ thống đã chuyển version.

## 16. Khác phiên bản có thể gây account enumeration và DoS

### 16.1. Account enumeration từ lỗi format

Nếu HTTP trả “Tài khoản cũ dùng bcrypt, vui lòng đổi mật khẩu” cho identifier tồn tại, nhưng “Tài khoản không tồn tại” cho identifier lạ, kẻ tấn công có thể phân loại account và biết security posture.

Nguyên tắc:

- Dùng thông điệp công khai trung tính cho **sai identifier, sai mật khẩu, legacy cần recovery** khi chưa chứng minh quyền.
- Không xuất `stored_format`, `policy_generation`, `pepper_key_id` vào response client.
- Trong recovery, chỉ cung cấp hướng dẫn cụ thể sau khi xác minh người dùng theo kênh đáng tin.
- Kiểm tra sự khác biệt **timing, HTTP status, MFA/challenge rendering**, không chỉ text.

Không hứa mọi luồng có độ trễ bằng nhau tuyệt đối; quan trọng là tránh **sự khác biệt dễ khai thác** trong threat model đã đánh giá.

### 16.2. DoS từ nhiều policy và cost khác nhau

Một login có thể dùng Argon2id với memory cost lớn. Nếu hàng trăm request đến trên nhiều node, việc **chọn đúng stored cost** là cần thiết nhưng có thể làm cạn RAM nếu không giới hạn số KDF đồng thời.

Kiểm soát:

- Validate **độ dài password/verifier** và **tham số KDF** trước khi chạy thư viện;
- Rate limiting theo nguồn, account/flow và risk signals, không chỉ mỗi IP;
- Semaphore/queue **theo ngân sách bộ nhớ** và backpressure ở mỗi node, kết hợp quota chung khi cần;
- Điều phối **rehash-on-login** vì một request có thể tốn **verify + hash mới**;
- Giám sát p95/p99, RAM peak, KDF queue, concurrency và lỗi timeout theo policy/version;
- Không hạ work factor để giải quyết brute-force/DoS tức thời; phải dùng bảo vệ tải phù hợp.

Khi một node không hỗ trợ format/pepper đang dùng, **đừng gửi lại mật khẩu rõ qua nhiều service để thử từng thuật toán**. Xử lý như lỗi compatibility/dependency và bảo vệ luồng xác thực.

## 17. Canary, feature flags và rollback

### 17.1. Feature flag chỉ được thay đổi hành vi đã chuẩn bị sẵn

Một flag có thể bật **writer policy mới** sau khi reader capability đã được triển khai. Nhưng nếu bật `write_argon2id=true` ở một vùng trong khi vùng khác vẫn có reader bcrypt-only, flag có thể tạo dữ liệu không đọc được.

Vì vậy flag cần:

1. **Chỉ được điều khiển từ server/operation authority**, không do client.
2. Gắn với **policy generation và các điều kiện readiness**.
3. Có audit ai thay đổi, khi nào, vùng nào, thời hạn và lý do.
4. Không tự cho phép hạ từ Argon2id xuống bcrypt/SHA-1 khi API mới lỗi.
5. Xem xét failover/DR trước khi canary viết dữ liệu format mới; một account đã ghi F2 có thể đi sang reader cũ sau failover.

### 17.2. Rollback của code khác rollback của credential

| Rollback | Có thể làm an toàn không? | Rủi ro chính |
| --- | --- | --- |
| **UI thay đổi form** | Có, nếu không đổi policy server-side | UX/recovery có thể lỗi |
| **Auth binary** | Chỉ nếu binary cũ vẫn đọc **mọi format đang có** | Reader không hiểu F2 làm login lỗi |
| **Writer policy** | Chỉ theo quy trình bảo mật, không downgrade tùy tiện | Tạo verifier yếu mới |
| **Database snapshot** | Cần reconciliation credential/epoch/token | **Mật khẩu đã reset có thể sống lại** |
| **Pepper key** | Chỉ theo key rotation/recovery plan | Không verify được account hoặc bypass pepper |
| **Event consumer** | Cần tương thích schema và giữ epoch monotonic | Cache/session bị ghi lùi vì event cũ |

**Quy tắc bảo vệ:** sau khi một tài khoản đã có verifier F2, quay lại binary F1-only **không phải rollback tương thích**. Và sau khi password P1 đã được đổi thành P2, restore snapshot chứa P1 **không phải chỉ là lỗi UX** mà có thể khôi phục một credential đã bị thu hồi.

### 17.3. Khi canary thất bại

Ví dụ: 1% account đã được rehash F2 rồi phát hiện bản service mới có lỗi. Hành động an toàn **không** phải xóa F2 và yêu cầu các node khác dùng F1. Cần:

- Dừng **writer F2 thêm** nếu cần, nhưng giữ **reader hiểu F2** cho những record đã tạo;
- Sửa/hotfix phiên bản reader/writer vẫn giữ chính sách chặn downgrade;
- Kiểm tra các account đã ghi F2, không làm mất password hiện tại;
- Dùng recovery có xác minh khi thực sự cần, thay vì khôi phục verifier cũ;
- Giám sát vùng chưa cập nhật, canary và DR trước khi mở traffic trở lại.

## 18. Observability: đo được version drift mà không lộ secret

Một rollout cần quan sát **cả capability, format dữ liệu và quyết định xác thực**.

### 18.1. Các metrics và event gợi ý

| Metric/event | Ý nghĩa | Không nên chứa |
| --- | --- | --- |
| `auth_reader_supported_format` | Capability theo release/region | Password, verifier raw |
| `credential_writer_policy_generation` | Generation đang áp dụng theo writer | Pepper material, account ID |
| `credential_hash_created_total` | Số hash ghi thành công theo format/policy | Full hash và salt |
| `credential_verifier_format_count` | Inventory current verifier theo format | Email/password làm label |
| `auth_verify_outcome_total` | MATCH/MISMATCH/ERROR, bounded algorithm family | Mật khẩu ứng viên |
| `auth_rehash_cas_conflict_total` | Có race giữa rehash và thay đổi credential | Raw token/PHC string |
| `auth_credential_epoch_lag` | Độ trễ lan truyền epoch/event tới cache | Bearer tokens |
| `auth_legacy_after_cutoff_total` | Legacy login vẫn được thử sau cutoff | Identifier thật trong metric labels |
| `auth_kdf_memory_pressure` | KDF CPU/RAM/queue theo policy generation | Request body |
| `deployment_auth_version_coverage` | Những image/version còn reachable | Environment secret |

### 18.2. Kiểm kê định kỳ quan trọng hơn một cửa sổ log

Nếu 30 ngày không thấy login bcrypt, có thể vẫn còn **current verifier bcrypt** của account lâu không đăng nhập. Cần aggregate từ credential DB theo format và trạng thái password login, kết hợp inventory vùng triển khai. Ngoài ra, một account đã migrate có thể còn bcrypt trong **password history hoặc backup**: đó là **bề mặt lưu trữ**, khác với bề mặt login active.

Không ghi toàn bộ verifier hoặc pepper key vào analytics để xác định format. Nếu metadata có thể truy xuất bằng parser/field đã lưu, chỉ lưu **nhóm format/version và số lượng**.

### 18.3. Alert cần có

- Một writer tạo format đã bị retire.
- Một reader active không hỗ trợ target format sau khi writer mới bật.
- Hai region báo target policy generation khác nhau ngoài cửa sổ rollout.
- Tăng `unsupported_format`, `pepper_key_unavailable`, `invalid_cost`.
- CAS conflict hoặc rehash ping-pong bất thường.
- Rejected login tăng sau rollback/failover và phụ thuộc theo region.
- Event epoch bị ghi lùi, duplicate không được idempotent hoặc độ trễ session revocation vượt policy.
- Replica/DR restore dữ liệu credential epoch cũ hơn mốc an toàn.

Một alert không phải kết luận có tấn công; nó là tín hiệu cần phân loại. Không tiết lộ password hoặc verifier để tăng “chi tiết chẩn đoán”.

## 19. Kiểm thử tích hợp nhiều phiên bản service

### 19.1. Test matrix tối thiểu

| Tình huống | Kỳ vọng |
| --- | --- |
| S0 reader bcrypt-only gặp F2 | **Không được cho writer F2 bật** khi S0 còn reachable |
| S1 reader F1/F2 và writer chỉ F1 | Có thể deploy an toàn trong giai đoạn EXPAND |
| Tất cả reader S1/S2 ready, writer F2-only | F1 vẫn login trong transition; F2 được đọc ở mọi node |
| Một import job còn tạo F1 | Writer policy/DB authority từ chối và alert |
| F1 password MATCH và rehash F2 | Tạo F2 với salt mới, CAS thành công, session vẫn theo MFA/policy |
| Rehash F2 bị CAS conflict với reset | Không ghi đè, kiểm tra lại credential_epoch |
| Rehash F2 chỉ đổi cost | Tăng verifier_revision, không vô cớ thu hồi phiên |
| Password reset P1→P2 | Tăng credential_epoch, session policy xử lý epoch cũ |
| Consumer nhận event epoch 8 sau epoch 9 | Không ghi lùi cache/session state |
| Cùng event được gửi lặp | Idempotency, không tạo side effect sai |
| Region B dùng verifier cache cũ sau reset | Không cấp phiên trái chính sách thu hồi |
| JDWP/inspector/debug logs ở node cũ | Không rò plaintext, verifier, pepper hay token |
| Pepper K1 không khả dụng | `ERROR` an toàn, không bỏ pepper |
| Bcrypt legacy input dài >72 byte | Hành vi verify đúng version lịch sử, không cắt tùy tiện |
| Format PHC có `m/t/p` bất thường | Không chạy KDF vượt resource bounds |
| Rollback auth image chỉ biết F1 | Bị chặn nếu DB đã có F2 |
| Restore DB snapshot epoch cũ | Không làm mật khẩu đã thu hồi hợp lệ trở lại |
| Tắt F1 reader khi còn dormant account | Có flow reset/recovery và phản hồi chống enumeration |
| Password history có F1 sau cutoff | Không bypass reuse âm thầm; retention/adapter riêng |

### 19.2. Test phối hợp theo thời gian

```text
T0: Deploy reader R1 hiểu F1 + F2; writer vẫn ghi F1.
T1: Mọi reader/DR đều R1; kiểm tra capability và sample F2.
T2: Bật writer policy F2-only trên mọi đường ghi.
T3: User login F1 ở region A; bắt đầu rehash.
T4: User reset sang P2 ở region B; epoch tăng.
T5: Rehash cũ cố commit => CAS conflict; không thể sống lại P1.
T6: Event epoch mới tới session/cache chậm hoặc bị duplicate.
T7: Session authority vẫn áp chính sách revocation; cache không ghi lùi.
T8: Rollback một region: binary phải vẫn đọc được F2.
T9: Đạt readiness; cutoff F1 login, bật recovery.
T10: Gỡ adapter F1 login, kiểm soát history/backups theo retention.
```

Test này cần chạy trên môi trường **test với mật khẩu/identity giả**, không chứa người dùng thật. Nên chủ động bơm **latency, duplicate events, replica lag, failover, rolling deploy và worker retry** để nhìn thấy lỗi chỉ xuất hiện khi phân tán.

### 19.3. Kiểm thử tính nhất quán của session

- Login đã verify password ở epoch `e`, nhưng epoch tăng trước session issuance: session service xử lý thế nào?
- Một access token được phát trước reset nhưng chưa hết hạn: policy có cho dùng tới TTL hay cần introspection/deny list?
- Nếu event `credential.changed` mất hoặc đến muộn, cơ chế reconcile có phát hiện không?
- User có MFA/passkey/SSO: epoch của password thay đổi có thu hồi tất cả credential hay chỉ password-related session?
- Làm sao tránh **cấp session mới từ verifier stale** sau reset khi failover sang vùng khác?

Không thể trả lời bằng một flag `session_valid=true` từ client. Phải thiết kế **nguồn authority**, thời điểm kiểm tra và độ trễ thu hồi được chấp nhận theo threat model.

## 20. Những lỗi thiết kế dễ gặp

| Sai lầm | Hậu quả | Cách phòng |
| --- | --- | --- |
| Chỉ cập nhật một Auth Pod, bật Argon2id writer ngay | Pod khác không verify được | Expand reader toàn vùng trước writer |
| Chỉ nhìn version binary | DB vẫn còn verifier cũ | Inventory current/history và rollout state |
| Gộp API version với KDF version | Tưởng client /v2 luôn phải có Argon2id | Tách contract API và stored verifier metadata |
| Writer tự chọn cost theo cấu hình riêng | Argon2id ping-pong/downgrade | Policy authority một chiều |
| Dùng `check_needs_rehash` không biết policy generation | Rehash xuống cost của node lỗi thời | Gate theo active target policy |
| Chỉ có một `version` cho cả CAS và thu hồi phiên | Rehash thu hồi phiên không cần thiết | Phân biệt revision và epoch |
| Rehash không CAS | Mật khẩu cũ sống lại sau reset | Transaction/version + revalidate |
| CAS local ở hai region eventual | Có hai write đều “thành công” | Authority có ordering/fencing |
| Cache verifier không có invalidation | Password cũ còn được verify | Epoch/freshness/strong read theo policy |
| Coi event bus delivered là session revoked ngay | Cửa sổ stale không đo được | Introspection/reconcile, nêu rõ guarantee |
| Consumer xử lý event cũ rồi ghi lùi epoch | Phục hồi quyền đã thu hồi | Atomic max + idempotency |
| Restore snapshot DB tùy tiện | Phục hồi credential/reset token đã thu hồi | DR reconciliation và fencing |
| Pepper key mới chưa có ở mọi reader | Đăng nhập bị lỗi theo region | Key readiness và key-version plan |
| KMS lỗi thì bỏ pepper | Downgrade scheme | Fail-safe, error monitoring/recovery |
| Client chọn `algorithm=md5` | Mở đường yếu | Server-driven allowlist |
| Gửi password/hash qua message bus | Rò secret tại retry/DLQ | Tập trung verify, event không chứa bí mật |
| Login MATCH là cấp session ngay | Bỏ MFA/account policy | Auth flow đầy đủ và session commit |
| Tắt legacy adapter khi history còn dùng | Bypass password reuse | History-only policy hoặc retention |
| Lấy “30 ngày không thấy F1” làm bằng chứng đóng | Dormant/DR chưa migrate | Aggregate DB + inventory rollout |
| Logger ghi full PHC để so version | Tạo kho verifier bị dò ngoại tuyến | Log format family/policy/outcome |

## 21. Bài tập tình huống kèm lời giải

### Bài 1 — Reader chưa cập nhật

**Đề:** Có 10 Pod. Bốn Pod S2 đọc bcrypt và Argon2id, sáu Pod S0 chỉ đọc bcrypt. Product muốn bật Argon2id writer hôm nay. Có được không?

**Lời giải:** Chưa. Nếu F2 được ghi, request sau đó có thể gặp S0 không hiểu F2. Cần cập nhật **mọi reachable reader** (gồm failover/DR), chứng minh parser và cost bounds tương thích, rồi mới bật writer F2 theo policy chung.

### Bài 2 — Version API và verifier

**Đề:** Client gọi `POST /auth/v2/login`, nhưng DB chứa bcrypt của một user lâu chưa đăng nhập. Có phải API version 2 buộc phải từ chối ngay?

**Lời giải:** Không nhất thiết. **Version API** nói về protocol; chấp nhận verifier bcrypt phụ thuộc **migration policy của server**. Trong transition, reader có thể verify bcrypt rồi rehash. Sau cutoff, không verify legacy và hướng recovery an toàn.

### Bài 3 — Rehash và credential_epoch

**Đề:** Người dùng đăng nhập với bcrypt đúng. Service chuyển sang Argon2id cùng mật khẩu; có phải tăng epoch để hủy tất cả phiên?

**Lời giải:** Thường **không cần** nếu chỉ đổi encoding/KDF cost. Tăng `verifier_revision` để bảo vệ CAS; `credential_epoch` dành cho thay đổi có ý nghĩa thu hồi như password change/reset. Quy tắc phải được ghi rõ cho kiến trúc thực.

### Bài 4 — Race khi reset

**Đề:** A verify mật khẩu cũ và chuẩn bị rehash. B reset mật khẩu mới thành công; A commit hash của mật khẩu cũ sau đó. Lỗi?

**Lời giải:** Thiếu CAS/fencing. A phải cập nhật theo snapshot `verifier_revision` (và epoch cần thiết). Khi B đã tăng version, A không được ghi đè. Trước khi cấp session, recheck trạng thái credential mới theo policy.

### Bài 5 — Event đến sai thứ tự

**Đề:** Session cache đang có epoch 9, rồi event epoch 8 đến muộn. Consumer ghi lại 8 và chấp nhận phiên cũ. Sửa?

**Lời giải:** Dùng **monotonic update** như atomic max trên epoch do authority cấp, idempotency theo `event_id` và xử lý nguồn event đã được xác thực. Không bao giờ để event cũ ghi lùi trạng thái mới.

### Bài 6 — Dùng replica để verify

**Đề:** User reset P1→P2 ở primary. Region B đọc replica còn P1 rồi verify thành công P1 và cấp phiên. Vấn đề cốt lõi?

**Lời giải:** **Stale credential read** tại thời điểm ra quyết định xác thực. Cần bảo đảm freshness/authority hoặc kiểm tra epoch/current credential theo mô hình đủ mạnh trước khi cấp session; eventual replica đơn thuần không có bảo đảm thu hồi tức thì.

### Bài 7 — Rehash ping-pong

**Đề:** Node A có Argon2id cost cao, B cost thấp. Cả hai gọi `check_needs_rehash` theo config riêng rồi ghi hash mới mỗi login. Có thể xảy ra gì?

**Lời giải:** Hash có thể bị rehash đi lại, thậm chí **downgrade** ở B. Dùng một **policy authority** và luật chỉ nâng cấp, writer không được ghi format/cost đã retire; library helper không tự biết policy toàn cluster.

### Bài 8 — Bcrypt legacy dài

**Đề:** Runtime bcrypt mới từ chối input trên 72 byte, nhưng bản cũ từng chấp nhận/cắt. Vì sao “cả hai đều dùng bcrypt” vẫn chưa đủ tương thích?

**Lời giải:** Thư viện/phiên bản và **hành vi encoding legacy** có thể khác. Cần test vectors theo old runtime, plan migration/recovery phù hợp; không tự truncate input của người dùng mà chưa xác minh contract.

### Bài 9 — Key pepper K2

**Đề:** Reset service đã tạo verifier scheme K2, nhưng region B không có quyền dùng K2. Cần làm gì?

**Lời giải:** Trước khi bật writer K2 phải chứng minh **mọi reader reachable** có khả năng verify scheme K2 theo policy, KMS và quyền key tương ứng. Nếu sự cố, dùng error/recovery an toàn, không bỏ pepper hoặc tự quay về K1.

### Bài 10 — Rollback binary

**Đề:** Sau khi 2% user đã có F2, đội muốn rollback về bản S0 chỉ đọc F1 vì sự cố UI. Có an toàn không?

**Lời giải:** Không nếu S0 có thể gặp F2. Rollback **UI** hoặc bản auth vẫn có reader F2; dừng tạo F2 thêm nếu cần nhưng không xóa/ghi đè F2 đã lưu. Recovery có quyền khi cần.

### Bài 11 — Feature flag client

**Đề:** Frontend có tham số `legacy_mode=true` làm server dùng bcrypt hoặc SHA-1 khi login lỗi. Rủi ro?

**Lời giải:** Client được tự chọn đường xác minh yếu hơn, có thể tạo **downgrade/oracle**. Format và scheme phải lấy từ **stored verifier server-side** và policy allowlist; lỗi thì xử lý an toàn, không thử ngẫu nhiên các thuật toán.

### Bài 12 — Đăng nhập thành công nhưng MFA lỗi

**Đề:** Service auth phiên bản mới verify Argon2id MATCH, sau đó session service cũ cấp token mà không kiểm tra MFA. Đây là lỗi KDF hay contract?

**Lời giải:** Là lỗi **auth contract giữa service**: password MATCH chỉ là một yếu tố; session service cần assurance context và policy tin cậy, không suy ra toàn bộ login thành công.

### Bài 13 — Inventory trước cutoff

**Đề:** Dashboard báo 0 successful bcrypt login trong 60 ngày. Có thể đóng verifier cũ ngay không?

**Lời giải:** Chưa thể kết luận. Cần kiểm kê **current legacy records**, dormant accounts, history, DR/worker cũ, recovery readiness và phép kiểm thử sau cutoff. Zero traffic không chứng minh zero dữ liệu.

### Bài 14 — Ghi hash qua queue

**Đề:** Một đội đề xuất gửi mật khẩu mới và pepper vào Kafka để worker tạo Argon2id bất đồng bộ, nhằm giải quyết khác biệt version. Nêu rủi ro.

**Lời giải:** Queue, retry, DLQ và telemetry có thể lưu **plaintext secret** rất lâu, mở rộng quyền truy cập. Giữ hash/verify trong vùng tin cậy khi mật khẩu đang được cung cấp hợp lệ; dùng event **không chứa secret** để đồng bộ trạng thái sau commit.

### Bài 15 — Restore backup và credential version

**Đề:** Snapshot hôm qua có epoch 11 và mật khẩu P1, hôm nay user đã reset thành P2/epoch 12. DR restore snapshot và tiếp tục cấp session với P1. Sai ở đâu?

**Lời giải:** Đã **rollback credential state**, không chỉ sai format. Cần DR reconciliation/fencing, bảo đảm epoch và trạng thái thu hồi không bị lùi, có thể yêu cầu recovery/reset hợp lệ trước khi cho đăng nhập lại.

### Bài 16 — Capability gate thiếu vùng dự phòng

**Đề:** Compatibility gate kiểm tra mọi Pod đang nhận traffic trong region chính nhưng quên cluster DR có thể failover, rồi báo READY. Kết luận có đáng tin không?

**Lời giải:** Không. Reader coverage cần gồm mọi **reader có thể gặp record F2**, kể cả DR, batch, rollback image, route đặc biệt. Inventory thiếu làm gate trả READY sai; phải bổ sung khám phá và test failover.

## 22. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã phân biệt **service version**, API/event schema, verifier format, KDF parameters, policy generation, pepper/key version và credential state.
- [ ] Các format verifier lưu đủ thuật toán/version/salt/cost để verify theo bản ghi đã tạo.
- [ ] Có **allowlist reader** và **single-writer policy** được cưỡng chế tại authority, không phụ thuộc flag client.
- [ ] Reader support cho target format được triển khai/test ở **mọi node có thể nhận credential**, gồm multi-region, DR và rollback images.
- [ ] Chỉ bật target writer sau khi **compatibility gate có bằng chứng**, không dựa một region hoặc số release.
- [ ] Không tạo verifier legacy mới qua registration, reset/change, admin, import, worker hoặc batch jobs.
- [ ] Trong transition, legacy verify có cost bounds, rate limiting, policy deadline và rehash sau MATCH.
- [ ] Rehash dùng **salt mới, policy mới, CAS/version**, không hash hash cũ và không làm sống lại password vừa reset.
- [ ] Đã định nghĩa **verifier_revision** khác **credential_epoch**, có test cho rehash vs password change/reset.
- [ ] Session/MFA/step-up chỉ hoàn tất sau khi auth context và credential state được xác minh theo policy.
- [ ] Có authority/order/fencing cho multi-region writes; không coi local CAS trên eventual replica là toàn cục.
- [ ] Cache verifier/credential_epoch có freshness/invalidation/reconciliation rõ, không dùng stale data để vượt thu hồi.
- [ ] Event có `schema_version`, `event_id`, `credential_epoch`, xử lý duplicate/out-of-order bằng monotonic update.
- [ ] Pepper/KMS key version có capability/readiness và rotation độc lập; không bypass secret khi dependency outage.
- [ ] KDF library versions, Unicode, bcrypt 72 byte, PHC parsing, PBKDF2/scrypt metadata được kiểm thử theo matrix.
- [ ] API/client không được chọn thuật toán, bypass MFA, yêu cầu legacy hoặc biết account có format gì.
- [ ] Input/verifier/cost bounds và KDF concurrency bảo vệ CPU/RAM khi workload phân tán.
- [ ] Metrics và audit có format/policy/outcome/latency nhưng không chứa plaintext, encoded verifier, token hoặc pepper.
- [ ] Có rollout **expand → migrate → contract**, canary, go/no-go, recovery và đường rollback **không downgrade**.
- [ ] Dormant accounts còn legacy có kênh reset/recovery an toàn; history/backup có retention và kế hoạch riêng.
- [ ] Kiểm thử matrix S0/S1/S2/S3, rolling deploy, failover, replica lag, event trễ/lặp, CAS conflict và DR restore.
- [ ] Sau cutoff, regression test ngăn legacy writer/reader login quay lại qua phiên bản cũ hoặc cấu hình sai.

**Tiêu chí hoàn thành:** Bạn thiết kế được chiến lược **version giữa service** cho hệ thống password hashing phân tán: các reader hỗ trợ định dạng mới trước khi writer phát hành, một authority cưỡng chế policy ghi, rehash được bảo vệ bằng CAS, `credential_epoch` không bị lùi bởi cache/event/restore, phiên bản pepper và API không bị nhầm với KDF format, và rollout/rollback đa vùng **không làm yếu bảo mật, không phục hồi mật khẩu đã thu hồi và không tiết lộ bí mật**.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt, cost, pepper và migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực, quản lý lỗi và bảo vệ phiên.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời phiên, token và kiểm soát truy cập.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset an toàn và tránh reuse token.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): key/pepper và vòng đời secret.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifier, bảo vệ truy cập và lifecycle.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `verify`, `hash`, `check_needs_rehash` và khác biệt policy.
- [Martin Fowler — Expand and Contract](https://martinfowler.com/bliki/ParallelChange.html): phương pháp triển khai thay đổi contract theo pha, áp dụng như một mô hình kỹ thuật.
