# Không nhúng secret trong source

> **Chương:** Case study secrets  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Định hướng:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Bài toán: một dòng cấu hình có thể biến thành sự cố bảo mật

Giả sử nhóm phát triển hệ thống học trực tuyến có dịch vụ `enrollment-api` cần kết nối PostgreSQL và xác minh webhook thanh toán. Một developer viết nhanh:

```typescript
// CHỐNG CHỈ ĐỊNH: không đưa mã kiểu này vào repository.
const dbPassword = "real-password-from-prod";
const webhookSigningKey = "real-signing-key-from-provider";
```

Hai giá trị này là ví dụ tượng trưng, không phải credential sử dụng được. Tuy nhiên, nếu thay bằng giá trị thực, rủi ro xuất hiện ngay khi commit: người đọc repository, hệ thống CI/CD, công cụ sao chép code, bản build, image, log, backup hoặc các lịch sử Git đã phân phối đều có thể lưu bản sao secret.

**Secret** là dữ liệu phải giữ bí mật để bảo vệ một quyền truy cập, một tác vụ ký/xác minh hoặc một thông tin nhạy cảm khác. Ví dụ: mật khẩu database, API key có quyền, refresh token, private key, webhook HMAC secret và credential của service account.

**Nguyên tắc cốt lõi:** source code mô tả **cách sử dụng secret**, không chứa **giá trị secret sống**. Secret cần được cấp tại runtime hoặc tại đúng bước cần thiết, bởi nguồn đáng tin, trong phạm vi quyền nhỏ nhất và với vòng đời cấp–xoay–thu hồi có kiểm soát.

Việc chỉ chuyển secret từ chuỗi trong code sang file cấu hình mà vẫn commit cùng repository **không đạt mục tiêu**. Chống nhúng secret phải bao phủ cả source, lịch sử sửa đổi, test fixture, script, file IaC, CI, container, client và các artifact được công bố.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các loại secret và nơi chúng có thể lọt vào source/build/runtime.
2. Giải thích vì sao `.gitignore`, môi trường private repository hoặc mã hóa đơn giản không đủ để giải quyết tất cả rủi ro.
3. Thiết kế ranh giới tin cậy giữa code, CI/CD, secret manager, runtime và dịch vụ ngoài.
4. Chọn cách cấp secret theo workload identity, quyền tối thiểu, TTL, rotation và audit.
5. Viết code nhận secret lúc chạy mà không hardcode, in log hoặc lộ ra response.
6. Phân biệt secret thực sự với identifier công khai và tình huống public client không thể giữ bí mật.
7. Xử lý secret bị commit hoặc rò rỉ theo đúng thứ tự cô lập, rotate, kiểm tra lịch sử và phòng ngừa tái diễn.
8. Thiết kế test và checklist review cho một service API thực tế.

## 2. Phân biệt secret, identifier và dữ liệu cấu hình

Không phải mọi chuỗi trông giống khóa đều cần giữ bí mật. Phân loại đúng giúp tránh bảo vệ nhầm hoặc lộ dữ liệu thật.

| Loại dữ liệu | Ví dụ | Có cần bí mật không? | Cách xử lý |
|---|---|---|---|
| **Credential có quyền** | Database password, bearer token, cloud access key | Có | Không commit; cấp qua kênh bảo vệ; rotate/revoke |
| **Private key** | Khóa riêng dùng ký token/chứng chỉ | Có | Bảo vệ trong KMS/HSM/secret store phù hợp; giới hạn quyền dùng khóa |
| **Webhook signing secret** | HMAC secret từ provider | Có | Cấp cho verifier hợp lệ; không đưa vào frontend |
| **Encryption key/DEK** | Khóa giải mã dữ liệu nội bộ | Có | Quản lý vòng đời và quyền decrypt; tránh ghi vào code/log |
| **OAuth client secret của confidential client** | Secret ứng dụng backend | Có | Chỉ đặt ở thành phần có thể bảo vệ credential |
| **Public OAuth client ID** | ID ứng dụng | Thường không | Có thể nằm trong cấu hình công khai, nhưng vẫn chống giả mạo callback |
| **Public API endpoint/hostname** | `https://api.example.org` | Không nhất thiết | Được phép cấu hình trong code, không nhầm là credential |
| **Public verification key** | Public key dùng kiểm tra chữ ký | Bản thân không bí mật | Phải bảo đảm đúng issuer/trust root và không bị thay |
| **Secret reference** | `prod/learning/enrollment/db` | Không chứa secret bytes, nhưng có thể nhạy cảm về topology | Có thể cấu hình; quản lý quyền truy cập và không tiết lộ dư thừa |
| **Test fixture giả** | `DUMMY_TEST_TOKEN_NOT_VALID` | Không có quyền thật | Có thể dùng khi chắc chắn là giả và không tái sử dụng ở production |

Điểm cần nhớ: một giá trị **không bí mật** vẫn cần **tính toàn vẹn**. Ví dụ public key xác minh JWT có thể công khai, nhưng nếu attacker thay được key đáng tin, hệ thống có thể chấp nhận chữ ký giả.

Một "test token" được dùng vào production một lần sẽ trở thành credential thật. Tên file `test` hay tiền tố `dummy` không quyết định mức nhạy cảm; **khả năng thực hiện hành động trong hệ thống mới quyết định**.

## 3. Vì sao repository private vẫn là nơi chứa secret không phù hợp?

Repository private giảm số người có thể truy cập, nhưng không bảo đảm secret không bị phân phối hoặc tồn tại lâu hơn dự kiến.

Các đường rò rỉ thường gặp:

- Người có quyền read repository không cần quyền truy cập môi trường production nhưng vẫn nhìn thấy credential.
- Code được clone xuống máy trạm, CI runner, máy của đối tác hoặc công cụ backup.
- Pull request, commit diff, code review, email thông báo hoặc kết quả tìm kiếm index lưu bản sao.
- Artifact từ CI, Docker build context/layers, source map hoặc file được publish có thể chứa secret.
- Repository được chuyển public, fork hoặc đồng bộ sang một nền tảng khác.
- Developer sao chép code vào ticket, tài liệu, đoạn chat hoặc công cụ phân tích bên ngoài.
- Dù dòng code bị xóa, commit/tag/branch và bản clone vẫn có thể giữ giá trị cũ.
- Một account Git bị chiếm có thể đọc secret của nhiều hệ thống nếu source chứa nhiều credential.

**Quyền đọc source và quyền sử dụng secret production là hai phạm vi khác nhau.** Least privilege yêu cầu không trao quyền thứ hai chỉ vì người đó cần quyền thứ nhất.

### Sai lầm hay gặp

> "Repository chỉ có 12 thành viên, nên để password trong file config cũng ổn."

Không ổn. Nếu một người hoặc một CI runner bị chiếm, attacker có thể thu được credential mà không cần tấn công secret manager hay môi trường chạy thật. Đồng thời credential trong Git thường khó rotate vì nhiều thành phần có thể đang phụ thuộc vào một bản sao cũ.

## 4. Threat model: attacker lấy secret rồi làm được gì?

Đánh giá cần bắt đầu từ **quyền mà secret mở ra**, không chỉ nơi nó được đặt.

| Tác nhân/đường lộ | Năng lực giả định | Hậu quả nếu secret quá quyền |
|---|---|---|
| Người đọc source không cần quyền runtime | Clone repository hoặc xem lịch sử | Truy cập database/cloud ngoài nhiệm vụ |
| CI runner bị chiếm | Đọc biến build, workspace hoặc artifact | Lấy credential production, ghi dữ liệu giả |
| Developer workstation bị mất | Có checkout và cache file cấu hình | Sử dụng token còn hạn, trích xuất DB |
| Client tải ứng dụng web/mobile | Xem JS bundle, network, binary, resource | Lấy key được nhúng trong frontend |
| Workload runtime bị chiếm | Đọc secret đã cấp cho chính process | Lateral movement nếu key dùng chung hoặc quyền rộng |
| Người có quyền đọc log | Truy vấn log/trace/crash report | Dùng lại token hoặc credential hiện sống |
| Attacker kiểm soát pull request | Sửa script build/test hoặc dependency | Exfiltrate CI secret nếu workflow thiếu trust boundary |
| Người có quyền đọc IaC state | Tải state hoặc bản plan/debug | Thu credential/ciphertext và metadata không được bảo vệ |
| Attacker có bản build/image | Phân tích layer, binary hoặc source map | Tìm khóa/credential từng được nhúng khi build |

### Ba tình huống phải đánh giá

1. **Confidentiality:** Ai có thể xem giá trị secret ngoài thành phần có nhu cầu sử dụng?
2. **Authorization:** Khi có secret đó, attacker có thể làm gì với database, cloud API, payment provider hoặc secret store?
3. **Lifecycle:** Khi phát hiện rò rỉ, có thể thu hồi, thay, tách quyền và chứng minh bản cũ vô hiệu không?

Đừng chỉ kiểm tra secret có hiện trong file hay không; hãy xem **blast radius** nếu account hoặc credential bị chiếm.

## 5. Ranh giới tin cậy giữa source, build, deploy và runtime

Một thiết kế đúng phân tách các miền quản lý khác nhau:

```mermaid
flowchart LR
    D["Developer + source repository"] -->|Code, manifests, secret references| C["CI / build"]
    C -->|Artifact không chứa secret| A["Artifact registry"]
    A --> R["Runtime workload"]
    I["Workload identity / IAM"] -->|Short-lived identity| R
    R -->|Authenticated request| S["Secret manager / KMS"]
    S -->|Secret đúng scope hoặc kết quả sử dụng khóa| R
    R -->|TLS + credential| B["Database / payment API"]
    L["Audit / telemetry"] -.-> R
    L -.-> S
```

**Các nguyên tắc của sơ đồ:**

- Source và artifact mang **code cùng tham chiếu cấu hình**, không mang secret production.
- CI chỉ nhận secret thực sự cần cho **bước build/deploy cụ thể**, không mặc định được đọc mọi secret của runtime.
- Runtime chứng minh workload identity trước khi nhận secret; secret manager xác minh principal và policy.
- Nếu có thể, dùng **federated identity, managed identity, workload identity** hoặc credential ngắn hạn thay secret tĩnh.
- Chỉ workload cần sử dụng secret mới có quyền đọc; tách môi trường `dev`, `staging`, `prod`.
- Telemetry nhận metadata hạn chế, **không thu giá trị secret**.

### Điều không thể bảo đảm

Nếu một process thực sự cần đọc plaintext database password để kết nối, việc process bị chiếm có thể khiến password đó bị lộ. Secret manager không biến process đã bị chiếm thành môi trường hoàn toàn đáng tin.

Vì thế cần đồng thời giảm **quyền của credential**, **thời gian còn hiệu lực**, **đường mạng tới đích**, **tính năng có thể gọi** và **khả năng thu hồi**. Với các nghiệp vụ có thể thực hiện bằng ký/giải mã từ xa, cân nhắc KMS/HSM để workload chỉ có quyền **sử dụng khóa trong phạm vi** mà không nhận private key bytes.

## 6. Thiết lập các bất biến bảo mật trước khi sửa code

Một **bất biến** là điều phải đúng trong mọi đường thực thi, kể cả build lỗi, restart, rollback và chuyển đổi secret.

| Mã | Bất biến | Cách thu bằng chứng |
|---|---|---|
| SEC-SRC-01 | Không có credential production sống trong source, test fixture, manifest hoặc lịch sử được chia sẻ | Secret scan, review, quy trình xử lý lịch sử |
| SEC-SRC-02 | Frontend/mobile không nhận credential dành cho confidential backend | Phân tích bundle/binary, test API |
| SEC-RUN-01 | Mỗi workload chỉ lấy được secret đúng nhiệm vụ và môi trường | IAM policy và negative test |
| SEC-RUN-02 | Không có một fallback password chung khi secret provider không khả dụng | Fault injection và review config |
| SEC-RUN-03 | Secret không được in vào log, trace, error response hoặc crash diagnostic | Canary test, redaction test |
| SEC-ROT-01 | Credential bị thay/thu hồi không còn thực hiện được thao tác mới theo giới hạn chính sách | Integration test sau revoke |
| SEC-ROT-02 | Rotation không bắt buộc cấp quyền wildcard để giữ dịch vụ hoạt động | Canary với quyền như cũ và test DENY |
| SEC-CI-01 | Pull request không đáng tin không tự nhận được production secret | CI trigger/permission review và test sandbox |
| SEC-IAC-01 | IaC state, plan và artifact không làm lộ credential ngoài quyền được phép | Kiểm tra access/state handling |
| SEC-OPS-01 | Nếu dependency secret manager lỗi, tác vụ nhạy cảm không tự chuyển sang credential yếu | Failure-mode test |

Từ mỗi bất biến có thể sinh test âm tính. Ví dụ `SEC-RUN-01` cần thử từ `enrollment-api` đọc secret `payment/refund/admin` và xác nhận bị từ chối **ngay tại secret manager**, không chỉ tại UI.

## 7. Case study: khoá thanh toán và mật khẩu DB của Enrollment Service

Giả sử hệ thống có bốn thành phần:

- `enrollment-api`: lưu đơn ghi danh, đọc trạng thái quyền học.
- `payment-webhook`: xác minh chữ ký webhook do nhà cung cấp thanh toán gửi.
- `payment-refund-worker`: hoàn tiền đã được phê duyệt.
- `reporting-worker`: đọc báo cáo tổng hợp, không có quyền thanh toán.

Các secret tiềm năng:

| Secret | Workload được dùng | Quyền tối thiểu | Không được cấp cho |
|---|---|---|---|
| `enrollment/db-runtime` | `enrollment-api` | Kết nối DB enrollment bằng role hẹp | Frontend, reporting, refund |
| `payment/webhook-hmac` | `payment-webhook` | Verify webhook từ nguồn đã định | Frontend, enrollment và reporting |
| `payment/refund-api` nếu provider bắt buộc credential tĩnh | `payment-refund-worker` | Refund theo scope, limits và approval | Webhook verifier và enrollment |
| `reporting/read-only-db` nếu thực sự cần | `reporting-worker` | Đọc projection được duyệt | API ghi danh và client |
| Private signing key nếu phải giữ trong hệ thống | Service chuyên trách hoặc KMS/HSM | Sign đúng thuật toán/mục đích | Mọi service chỉ verify public key |

Không nên có một biến `PAYMENT_SECRET` chung dùng cho cả webhook verification, hoàn tiền và đọc giao dịch. Một secret dùng chung làm tăng blast radius: lộ ở code kiểm tra webhook có thể kéo theo quyền hoàn tiền.

### Một tình huống truy cập trái quyền

Nếu `reporting-worker` có thể đọc `payment/refund-api` từ secret manager chỉ vì cùng namespace, việc bỏ hardcode trong source vẫn chưa đạt **least privilege**. Phải kiểm tra cả **ai được cấp secret** và **secret có quyền gì tại đích**.

## 8. Chiến lược lưu và cấp secret phù hợp

| Phương án | Khi nào phù hợp | Điều cần kiểm tra |
|---|---|---|
| **Workload identity / managed identity** | Dịch vụ hỗ trợ xác thực không cần mật khẩu tĩnh | Identity binding, trust policy, token TTL, scope |
| **Secret manager chuyên dụng** | Cần phân phối DB password/API key/cert theo workload | IAM, TLS, version, audit, rotation, outage behavior |
| **KMS/HSM operation** | Cần ký/giải mã nhưng không muốn phát private key | Policy trên `Sign/Decrypt`, key usage, audit |
| **Secret mount/CSI qua orchestrator** | Process cần file secret runtime | Quyền mount, file permission, cập nhật version, leakage qua volume |
| **Environment variable runtime** | Ứng dụng legacy hoặc triển khai đơn giản | Không commit; process env/debug/crash dump vẫn có thể lộ |
| **Encrypted config tại repository** | Chỉ khi có quy trình mã hóa/giải mã và quản lý khóa chặt | Key giải mã ở đâu, CI có quyền gì, ciphertext/state có bị phát tán? |
| **Local developer secrets** | Cần chạy thử bằng sandbox credential | File ngoài Git, test-only scope, TTL, device hygiene |

**Không có một vị trí duy nhất an toàn cho mọi secret.** Ưu tiên loại bỏ nhu cầu secret tĩnh nếu nền tảng hỗ trợ danh tính workload; nếu vẫn cần secret, cấp tại thời điểm cần, giới hạn phạm vi và thời hạn.

### Chỉ tham chiếu, không nhúng giá trị

Ví dụ source có thể chứa **định danh tham chiếu**:

```typescript
// Tham chiếu cấu hình không phải mật khẩu:
const DB_SECRET_REF = "prod/learning/enrollment/db-runtime";
```

Nhưng quyền đọc tham chiếu ấy phải được kiểm soát bởi IAM trên workload. Việc biết tên secret không được phép là đủ để lấy giá trị.

## 9. Code mẫu TypeScript: lấy secret qua identity đáng tin

Giả sử runtime sử dụng một secret provider có khả năng xác thực bằng workload identity. Pseudocode:

```typescript
type DatabaseCredential = {
  username: string;
  password: string;
  expiresAt?: string;
};

interface SecretProvider {
  readJson<T>(reference: string): Promise<T>;
}

async function makeEnrollmentDbPool(provider: SecretProvider) {
  // Tên tham chiếu có thể cấu hình; không chứa mật khẩu sống.
  const reference = "prod/learning/enrollment/db-runtime";

  // Provider xác thực workload và kiểm tra IAM ở phía server.
  const credential = await provider.readJson<DatabaseCredential>(reference);
  if (!credential.username || !credential.password) {
    throw new Error("DB_CREDENTIAL_UNAVAILABLE");
  }

  const pool = createDbPool({
    host: "enrollment-db.internal.example",
    database: "learning",
    username: credential.username,
    password: credential.password,
    tls: { verifyServerIdentity: true },
  });

  // Không log credential, connection string chứa password hoặc
  // serialize toàn bộ cấu hình pool trong exception.
  return pool;
}
```

Đây là **pseudocode về kiến trúc**, không phải SDK triển khai sẵn. `SecretProvider` phải có thực thi chống giả identity, TLS server verification, timeout, cache/refresh và permission theo workload. `createDbPool` đại diện driver có cấu hình TLS xác minh server thích hợp, không phải API chuẩn của một thư viện cụ thể.

### Nếu secret không tải được?

**Không** dùng fallback có mật khẩu production nhúng trong code:

```typescript
// CHỐNG CHỈ ĐỊNH:
const dbPassword = await loadFromManager().catch(
  () => "hardcoded-prod-fallback-password"
);
```

Thay bằng lỗi cấu hình có kiểm soát, retry giới hạn hoặc sử dụng credential **đã được cấp hợp lệ và còn hạn** theo chính sách được duyệt. Không tự cấp quyền mới khi thiếu bằng chứng xác thực.

### Trường hợp biến môi trường

Nếu kiến trúc triển khai buộc phải dùng biến môi trường, code có thể đọc biến **được inject tại runtime**, không commit giá trị:

```typescript
function runtimeDatabasePassword(): string {
  const password = process.env.DB_PASSWORD;
  if (!password) throw new Error("DB_PASSWORD_NOT_CONFIGURED");
  return password;
}
```

Biến môi trường giải quyết **không hardcode vào source**, nhưng **không phải secret store**: nó có thể lộ qua quyền xem process, crash dump, diagnostic, config dump hoặc triển khai sai. Không log `process.env` hoặc in toàn bộ config; cân nhắc mount hoặc identity-based authentication khi cần bảo vệ mạnh hơn.

## 10. Code mẫu Python: tránh xuất secret khi lỗi

Trong ứng dụng Python legacy, việc tách secret khỏi source vẫn phải kiểm soát exception và logging:

```python
import os

def get_webhook_signing_secret() -> bytes:
    # Giá trị được cấp qua runtime; không nằm trong source.
    raw = os.environ.get("WEBHOOK_SIGNING_SECRET")
    if not raw:
        raise RuntimeError("WEBHOOK_SECRET_UNAVAILABLE")
    return raw.encode("utf-8")

def start_webhook_verifier() -> None:
    secret = get_webhook_signing_secret()
    verifier = WebhookVerifier(secret=secret)  # Minh họa interface nội bộ
    verifier.start()

# Không sử dụng:
# logger.info("webhook secret = %s", secret)
# raise RuntimeError(f"bad secret: {secret!r}")
```

Đây cũng là **pseudocode minh họa** vì `WebhookVerifier` không được định nghĩa. Giá trị secret cần được lấy đúng định dạng/encoding theo hợp đồng provider (ví dụ có provider cấp khóa ở dạng base64 thì phải decode đúng), không tự suy đoán kiểu dữ liệu.

Khi dùng thư viện bên ngoài, kiểm tra xem exception có chứa credential, request header, full URL hoặc connection string hay không. Một middleware ném lại raw exception vào response có thể khiến secret rò rỉ ngay cả khi source không hardcode.

## 11. File .env và cấu hình local: tiện lợi nhưng phải có ranh giới

File `.env` có thể hỗ trợ trải nghiệm lập trình local, nhưng **đặt secret trong .env không tự động an toàn**.

### Quy tắc khuyến nghị

- `.env.example` chỉ chứa **tên biến** và giá trị giả rõ ràng, không phải credential dùng được.
- `.env.local` chứa credential sandbox cần thiết, nằm ngoài Git và có quyền file phù hợp.
- `.gitignore` chỉ ngăn file **chưa được Git track** được thêm vào theo mặc định; nó không xóa file đã track hoặc lịch sử cũ.
- Không commit `.env.prod`, Docker Compose override chứa password, IDE launch config có credential hoặc file test backup.
- Với developer, cấp secret scope nhỏ, hạn ngắn, tách dữ liệu giả khỏi production.
- Có cách khởi tạo local an toàn: identity từ developer login có MFA, sandbox secret manager hoặc mock provider.

Ví dụ:

```dotenv
# .env.example (CHỈ BIẾN MÔ TẢ; KHÔNG ĐIỀN GIÁ TRỊ THẬT)
DB_HOST=localhost
DB_NAME=learning_dev
DB_USER=learning_dev
DB_PASSWORD=SET_FROM_LOCAL_SECRET_STORE
WEBHOOK_SIGNING_SECRET=SET_FAKE_VALUE_FOR_LOCAL_TEST_ONLY
```

Các chuỗi `SET_FROM_*` là placeholder, **không phải mật khẩu mặc định triển khai**. Nếu ứng dụng gặp placeholder mà vẫn chạy và chấp nhận nó như secret, đó là lỗi thiết kế.

### Ví dụ quy tắc .gitignore

```gitignore
.env
.env.*
!.env.example
*.pem
*.p12
local-secrets/
```

Quy tắc `*.pem` có thể chặn cả **public certificate** cần commit; hãy điều chỉnh theo cấu trúc dự án. Ngược lại, secret có thể nằm ở bất kỳ extension nào, nên `.gitignore` không thể thay secret scanning hay review. Nếu một file đã tracked, phải xử lý riêng và coi credential từng lộ là cần đánh giá/rotate.

## 12. Git và lịch sử: xóa dòng không đủ để thu hồi secret

Khi một secret được commit, có nhiều bản sao tiềm ẩn:

```mermaid
flowchart TD
  A["Secret được commit"] --> B["Branch / tag / lịch sử Git"]
  A --> C["Pull request / code review"]
  A --> D["CI runner / artifact"]
  A --> E["Developer clones / forks"]
  A --> F["Build image / package / source map"]
  B --> G["Credential phải được coi là đã lộ"]
  C --> G
  D --> G
  E --> G
  F --> G
```

### Thứ tự xử lý phù hợp

1. **Khoanh vùng** credential, môi trường, tài nguyên có thể bị tác động và nơi đã phân phối.
2. **Thu hồi/rotate secret** theo playbook; nếu đang bị lạm dụng, cô lập hoặc khóa ngay và chuyển sang credential mới an toàn.
3. Kiểm tra dấu vết dùng credential trái phép, thay đổi dữ liệu và quyền.
4. **Loại giá trị khỏi source, cấu hình, log và artifact** hiện tại, thay bằng reference.
5. Xem xét loại khỏi Git history với công cụ/quy trình được phê duyệt nếu cần giảm phơi lộ thứ cấp.
6. Thông báo nhóm sở hữu repository, downstream clones và bên quản trị liên quan để xóa bản sao theo quy trình.
7. Thêm guardrail để secret không bị commit lại.

**Làm sạch lịch sử không thay việc thu hồi.** Một secret đã xuất hiện trong commit có thể tồn tại trong clone, fork, PR, CI cache, backup hoặc screenshot mà bạn không kiểm soát. Không được kết luận "đã xóa khỏi main branch nên không còn lộ".

### Cẩn trọng khi rewrite history

Thay lịch sử Git có thể làm thay đổi commit hash, phá liên kết branch/tag, ảnh hưởng CI và những người đang làm việc. Đây là thao tác phối hợp với owner và quy trình repository, không phải cách sửa bí mật duy nhất. Quan trọng nhất là **làm credential cũ vô hiệu** theo chính sách và chứng minh việc thu hồi có hiệu lực.

## 13. Secret scanning: phòng ngừa, phát hiện và xử lý false positive

**Secret scanning** nhằm phát hiện chuỗi có khả năng là credential trong source, commit, diff, artifact hoặc repository history. Công cụ thường dùng quy tắc mẫu, entropy, format nhận diện hoặc cơ chế kiểm chứng token khi được phép.

### Ba điểm kiểm soát

| Thời điểm | Mục tiêu | Giới hạn |
|---|---|---|
| Local/pre-commit | Bắt lỗi trước khi push | Có thể bị bỏ qua; không phải trust root |
| Pull request/CI | Chặn thay đổi chứa secret trước merge | Không phát hiện mọi định dạng hoặc đường dữ liệu |
| Repository/history/artifact scan | Tìm secret cũ, nhúng trong file khác hoặc build | Có false positives/negatives, cần quy trình xử lý |

Một pipeline không nên chạy secret scanning với quyền đọc toàn bộ secret production chỉ để "kiểm tra khóa có hợp lệ không". Hoạt động xác minh token thật phải theo chính sách, tránh gửi giá trị tới dịch vụ không tin cậy.

### Quy trình khi có phát hiện

1. Xác định chuỗi là secret sống, credential đã hết hạn, public identifier hay fixture giả.
2. **Không paste lại secret** vào ticket hoặc đoạn chat để nhờ review.
3. Nếu là secret sống hoặc không thể bác bỏ khả năng sử dụng, xử lý như rò rỉ: thu hồi và điều tra.
4. Đánh giá đường phân phối: commit, PR, artifact, CI logs và downstream systems.
5. Ghi lý do false positive hoặc exemption ở dạng hẹp có owner và thời hạn; không tắt toàn bộ rule.
6. Bổ sung test hoặc policy cho loại secret mới.

### Scanner không thay security design

Một secret có thể được tạo từ nhiều phần chuỗi, encoded, tải vào build script hoặc xuất qua log mà scanner bỏ sót. Ngược lại, một chuỗi entropy cao không phải lúc nào cũng là credential. **Guardrail** hiệu quả cần kết hợp training, code review, runtime identity, IAM và kiểm thử.

## 14. CI/CD: không biến pipeline thành kho credential dài hạn

Pipeline có thể cần quyền để tải dependency, ký artifact, deploy hoặc nhận token ngắn hạn. Rủi ro lớn là cấp secret quá rộng cho tất cả workflow.

### Các kịch bản sai

- Mọi pull request đều có production cloud key trong environment.
- Một job build của thư viện frontend có quyền đọc database production.
- Workflow in tất cả environment variables để chẩn đoán.
- Pipeline viết credential vào file rồi đưa nguyên workspace vào artifact.
- Docker build dùng `ARG DB_PASSWORD` và tạo layer có chứa giá trị.
- Script test của pull request không đáng tin có thể gọi secret manager bằng token CI có quyền production.
- Một deploy token có quyền tạo/sửa IAM rộng hơn mức cần triển khai.

### Thiết kế tốt hơn

- Tách **untrusted build/test** khỏi **trusted deploy**.
- Ưu tiên OIDC/workload federation cấp **credential ngắn hạn đúng audience** cho runner/job được tin.
- Chỉ job triển khai đã được phê duyệt mới nhận quyền production; khóa môi trường, branch/ref và reviewer theo chính sách.
- Không cấp secret production cho workflow chạy code không đáng tin từ pull request/fork.
- Mỗi job có permissions scope hẹp, timeout và artifact output đã kiểm tra.
- Không ghi token vào log, cache, artifact hoặc build output; redaction không phải hàng rào duy nhất.
- Tách danh tính CI khỏi runtime; job deploy không mặc nhiên có quyền đọc DB credential.
- Cấu hình rotation/revocation và cảnh báo sử dụng credential CI bất thường.

### Vì sao OIDC hữu ích?

Trong mô hình federation, runner nhận bằng chứng danh tính công việc có thời hạn ngắn, sau đó đổi lấy quyền phù hợp theo trust policy. Điều này giảm nhu cầu đặt cloud access key dài hạn trong repository hoặc cấu hình CI. Tuy nhiên, trust policy phải ràng buộc **issuer, audience, repository/ref/environment/workflow** phù hợp; nếu policy quá rộng, một job không được tin vẫn có thể lấy quyền.

## 15. Container image và Docker build

Container có thể chứa bí mật ngay cả khi source chính đã sạch, ví dụ build context đưa `.env` vào image hoặc một lệnh `RUN` ghi credential ra layer.

### Anti-pattern

```dockerfile
# CHỐNG CHỈ ĐỊNH: không truyền mật khẩu production bằng ARG.
ARG DB_PASSWORD
ENV DB_PASSWORD=$DB_PASSWORD
COPY . .
```

Build args và environment có thể xuất hiện trong lịch sử/image metadata hoặc các layer tùy cách build. Dù sau đó xóa file trong layer khác, nội dung ở layer trước hoặc build cache vẫn có thể còn tồn tại.

### Nguyên tắc triển khai

- Image phải **bất biến và không chứa secret** cho mọi môi trường.
- Dùng `.dockerignore` để tránh đưa file local secret vào build context; vẫn cần kiểm tra file đã tồn tại trong các artifact khác.
- Không truyền credential production qua `ARG`/`ENV` lúc build.
- Nếu **bắt buộc** dùng credential chỉ để tải dependency private ở bước build, sử dụng secret mount/credential helper đúng cách của builder, không ghi ra layer/log, và thu hẹp quyền/thời hạn.
- Tách build identity khỏi runtime identity.
- Cấp secret runtime sau deploy qua workload identity, secret manager hoặc mount được kiểm soát.
- Kiểm tra Docker image layers, build logs và registry permissions đối với giá trị từng bị lộ.

### Ví dụ .dockerignore

```gitignore
.git
.env
.env.*
!.env.example
local-secrets/
*.key
*.p12
```

Ngay cả khi file được loại khỏi build context, credential hardcode ngay trong source vẫn có thể vào image. Quét artifact và kiểm tra quyền nguồn vẫn cần thiết.

## 16. Kubernetes Secrets: base64 không phải cơ chế mã hóa bí mật

Kubernetes `Secret` là đối tượng lưu dữ liệu có thể được phân phối vào pod theo cấu hình. Giá trị ở `data` được biểu diễn bằng base64 trong manifest; **base64 là encoding, không phải encryption**.

### Anti-pattern

```yaml
# CHỐNG CHỈ ĐỊNH: không commit một manifest có giá trị secret thật.
apiVersion: v1
kind: Secret
metadata:
  name: enrollment-db
type: Opaque
stringData:
  password: "REAL_PRODUCTION_PASSWORD_HERE"
```

Giá trị trong ví dụ là placeholder; không phải secret thật. Đổi từ `stringData` sang `data` sau khi base64 encode **không** khiến việc commit manifest trở nên an toàn.

### Cách thiết kế phù hợp

- Dùng secret manager bên ngoài hoặc hệ thống phân phối secret được tổ chức phê duyệt.
- Nếu sử dụng Kubernetes Secret, cần bảo vệ bằng **RBAC**, tách namespace/trust domain, encryption at rest của datastore theo yêu cầu và chính sách truy cập API.
- Chỉ workload được phép mới mount/nhận secret; pod trong cùng namespace không mặc nhiên cần quyền xem tất cả secret.
- Xem xét CSI/external secret integration và vòng đời đồng bộ khi provider mất kết nối.
- Không cho job debug, agent telemetry hoặc sidecar không cần thiết đọc mount chứa secret.
- Giới hạn quyền tạo pod/deployment: quyền tạo pod có thể mang lại khả năng mount service account/secret nếu admission/RBAC thiết kế yếu.
- Kiểm tra chiến lược cập nhật: secret dưới dạng environment variable thường cần restart process/pod để nhận phiên bản mới; mount có thể cập nhật theo cơ chế cụ thể nhưng ứng dụng vẫn phải reload an toàn.
- Thiết kế phương án rotate và revoke trên **đích sử dụng secret** (database/provider), không chỉ xóa Kubernetes Secret.

### Phòng vệ chiều sâu

Một pod đã bị chiếm có thể đọc secret đã mount cho nó. Vì vậy việc phân tách workload và cấp ít quyền ở **đích cuối** là thiết yếu. Một credential database read-only không thể tự trở thành account DROP TABLE chỉ vì nằm trong một Kubernetes Secret.

## 17. Infrastructure as Code và file state

Không chỉ ứng dụng, các file Terraform/Helm/Ansible hoặc template triển khai cũng có thể chứa secret.

### Những điểm dễ bị bỏ qua

- Giá trị `password = "..."` ngay trong file IaC.
- File `*.tfvars`, Helm values hoặc `inventory` chứa credential.
- Terraform state có thể giữ thuộc tính nhạy cảm từ resource/provider, dù CLI ẩn chúng trên màn hình.
- Bản plan, debug output, policy violation report hoặc pipeline artifact có thể chứa giá trị.
- Một encrypted values file có khóa giải mã được commit cạnh nó.
- Bootstrap script tạo secret rồi in vào stdout.
- Template render secret sang ConfigMap hoặc biến client-side.
- Đối tác được cấp quyền đọc state/plan rộng hơn quyền cần để vận hành.

### Kiểm soát

1. Tách cấu hình không bí mật khỏi secret bytes.
2. Dùng secret reference, external provider hoặc cơ chế secret management được duyệt.
3. Bảo vệ remote state, mã hóa khi lưu/truyền, kiểm soát IAM và audit.
4. Không xuất state/plan nhạy cảm vào artifact công khai hoặc ticket.
5. Ràng buộc quyền deploy theo environment; không dùng credential quản trị dài hạn cho mọi pipeline.
6. Quét repository và artifact có nguy cơ chứa secret; đánh giá những trường hợp provider ghi secret vào state.
7. Cấp quyền xem state cho số ít principal thật sự cần; state có thể chứa nhiều tài nguyên nhạy cảm dù source sạch.

**Thuộc tính "sensitive" của một công cụ không nhất thiết ngăn secret nằm trong state.** Phải hiểu semantics và nơi dữ liệu thực sự được lưu, không suy luận từ việc CLI in dấu `***`.

## 18. Frontend và mobile: public client không thể cất private secret

Mọi code, biến build hoặc artifact gửi đến browser/mobile phải coi là **có thể bị người dùng phân tích**.

### Ví dụ sai

```javascript
// CHỐNG CHỈ ĐỊNH: frontend không thể che giấu khóa backend.
const PAYMENT_PROVIDER_SECRET = "SERVER_SECRET_HERE";
fetch("https://payment-provider.example/refunds", {
  headers: { Authorization: "Bearer " + PAYMENT_PROVIDER_SECRET }
});
```

Ngay cả khi minify, obfuscate, chia chuỗi thành nhiều phần hoặc tải ở runtime từ endpoint không xác thực, secret vẫn có thể bị truy xuất qua bundle, network trace hoặc debugger.

### Mẫu kiến trúc đúng

```mermaid
flowchart LR
  B["Browser / mobile app"] -->|User access token| API["Backend API"]
  API -->|Verified workload identity + scope| V["Secret manager"]
  API -->|Authorized operation + credential| P["Payment provider"]
  API -->|Public sanitized result| B
```

- Browser/mobile gửi yêu cầu nghiệp vụ tới backend.
- Backend xác thực user và kiểm tra quyền theo action/resource/tenant.
- Backend lấy credential của chính workload nếu cần rồi gọi provider.
- Client nhận **kết quả đã lọc**, không nhận private API key.
- Với OAuth cho public client, ưu tiên **Authorization Code + PKCE** và cấu hình client type đúng; không giả định client secret nhúng trong mobile có thể giữ kín.

### Public key/identifier thì sao?

Một public client ID, key dùng hiển thị dữ liệu public hoặc public verification key có thể không bí mật. Tuy nhiên nhà cung cấp có thể gắn quota/restriction theo origin, bundle ID hoặc API key; phải hiểu hợp đồng cụ thể, không gọi mọi chuỗi tên `API_KEY` là "secret có thể giấu trong frontend".

## 19. Webhook signing secret và ranh giới xác thực thông điệp

Khi nhận webhook thanh toán, service cần xác minh thông điệp thực sự từ provider và chưa bị thay đổi/phát lại trái chính sách. Nếu dùng HMAC, secret phải được cấp **chỉ cho verifier**, không commit vào code hoặc frontend.

### Luồng xác minh tham khảo

1. Nhận raw request body với giới hạn kích thước.
2. Lấy header chữ ký/timestamp đúng theo provider.
3. Chọn secret version được phép sử dụng.
4. Kiểm tra HMAC theo canonicalization và thuật toán đúng hợp đồng.
5. So sánh trong thời gian gần hằng số khi thích hợp, tránh so sánh chuỗi có timing leak.
6. Kiểm tra freshness, event ID/replay và idempotency.
7. Chỉ sau khi chứng minh authenticity/integrity mới thực hiện business validation và thay trạng thái.

### Pseudocode minh họa

```typescript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifySignature(
  rawBody: Buffer,
  receivedHex: string,
  signingSecret: Buffer,
): boolean {
  if (!/^[a-f0-9]{64}$/i.test(receivedHex)) return false;
  const expected = createHmac("sha256", signingSecret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(receivedHex, "hex");
  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}
```

Đây là ví dụ một **HMAC-SHA256 trên raw body**; chỉ phù hợp nếu provider **thực sự** ký đúng payload theo định dạng này. Nhiều provider ký cả timestamp hoặc một canonical string; phải theo tài liệu của provider. Không tự thiết kế protocol production dựa trên ví dụ.

**Bảo vệ secret không thay các kiểm tra khác**: quyền gửi loại event, trạng thái giao dịch, tenant/order, freshness và event dedupe vẫn phải được kiểm chứng. Nếu provider secret bị lộ, cần xoay khóa và xác minh replay/rủi ro event giả trong cửa sổ lộ.

## 20. Rotation: thay secret mà không làm gián đoạn hợp lệ

Một secret manager tốt phải giúp quản lý **vòng đời**, không chỉ lưu giá trị.

### Các trạng thái cơ bản

```mermaid
stateDiagram-v2
  [*] --> Issued
  Issued --> Active
  Active --> Overlap: Prepare replacement
  Overlap --> Retired: All consumers switched
  Retired --> Revoked: Disable at provider/database
  Revoked --> [*]
```

Sơ đồ là khung minh họa. Với secret bị lộ, có thể cần chuyển **trực tiếp** sang revoke/emergency rotation thay vì kéo dài overlap.

### Quy trình rotation có kiểm soát

1. Xác định secret thuộc service nào, principal nào đang dùng và quyền tại đích.
2. Tạo credential/key mới với scope **không rộng hơn** bản cũ.
3. Cấp phiên bản mới cho đúng workload; dùng cơ chế canary để kiểm tra kết nối.
4. Khi phù hợp, cho phép **overlap ngắn có kiểm soát** để client chuyển đổi.
5. Đổi các connection pool/job/webhook verifier sang phiên bản mới.
6. Thu hồi phiên bản cũ ở **provider/database/IAM**, không chỉ xóa file tham chiếu.
7. Kiểm tra credential cũ bị từ chối, credential mới dùng được và nghiệp vụ không hỏng.
8. Dọn bản sao cũ trong logs, artifact, vault version theo retention được duyệt.
9. Audit thời điểm, owner và các nguồn vẫn cố dùng credential cũ.

### Khác biệt theo loại secret

| Loại | Đặc điểm rotation |
|---|---|
| Database password | Phải chuyển pool/kết nối, kiểm tra quyền role và session cũ |
| Provider API key | Có thể tạo key mới song song; kiểm tra quota/scope và từng client |
| Webhook HMAC secret | Có thể cần verifier chấp nhận key cũ/mới trong khoảng ngắn, với key ID/phiên bản rõ |
| JWT signing private key | Có chu trình publish/withdraw public verification key và token TTL; không nhận key không đáng tin |
| mTLS/workload cert | Tự động cấp/rotate theo danh tính, kiểm tra trust root và revocation/expiry |
| Encryption key/KMS | Xác định data migration, envelope encryption hoặc rewrap; không xóa key làm mất khả năng giải mã hợp pháp |

Rotation không được biến thành lý do cho **fallback hardcode**. Nếu provider không hỗ trợ hai credential cùng lúc, phải xây kế hoạch chuyển đổi/gián đoạn được kiểm soát, thay vì đặt mật khẩu admin chung trong code.

## 21. Khi phát hiện secret bị lộ: xử lý sự cố đúng thứ tự

Giả sử scanner phát hiện database password production trong commit ba tuần trước. Đây là sự cố bảo mật tiềm năng, không chỉ là "bug clean code".

### Playbook tham khảo

**Giai đoạn A — Triage và containment**

- Xác minh loại secret, môi trường, account, quyền và còn hiệu lực không mà không phát tán giá trị.
- Phân loại độ khẩn cấp theo quyền có thể thực hiện và mức truy cập repository/artifact.
- Thông báo owner/security response theo quy trình.
- Nếu nguy cơ đang xảy ra, chặn hoặc thu hồi credential ngay, cô lập đường truy cập và cấp credential mới an toàn.
- Không paste toàn bộ secret vào ticket, log hoặc chat để xin trợ giúp.

**Giai đoạn B — Rotation/revocation**

- Cấp mới đúng scope, cập nhật workload và kiểm thử.
- Thu hồi bản cũ tại đích.
- Kiểm tra bản cũ thực sự không kết nối/không ký/không gọi API được nữa theo policy.
- Xem xét ảnh hưởng của session đã tồn tại, token được phát hành từ secret lộ và quyền có thể đã bị lợi dụng.

**Giai đoạn C — Điều tra**

- Kiểm tra audit từ database/provider, IP/workload, thời gian và thao tác bất thường trong khoảng lộ.
- Tìm nguồn lộ khác: Git history, PR, CI, image, log, artifact, backup, knowledge base.
- Đối soát tác động dữ liệu; khi phù hợp, khởi động quy trình báo cáo sự cố theo tổ chức/pháp luật áp dụng.
- Không ngầm kết luận không có truy cập chỉ vì không tìm thấy log; ghi rõ giới hạn điều tra.

**Giai đoạn D — Phòng ngừa tái diễn**

- Sửa source thành secret reference/runtime identity.
- Thêm scanner, rule CI và review.
- Thu hẹp quyền account và tách secret theo workload.
- Cập nhật runbook rotation, alert và test quyền bị từ chối.

### Điều không nên làm

- Chỉ xóa dòng chứa secret rồi đóng ticket.
- Force push để ẩn commit nhưng giữ credential cũ còn hiệu lực.
- Tạm tắt toàn bộ secret scanning khi có false positive.
- Dùng cùng secret mới cho mọi service để giảm việc cấu hình.
- Ghi secret mới vào ticket hoặc CI log khi cần khắc phục production.

## 22. Logging, telemetry và lỗi phải không làm lộ bí mật

Nhiều sự cố rò rỉ không bắt đầu từ source mà từ **mã xử lý lỗi** hoặc debug.

### Anti-pattern

```typescript
// CHỐNG CHỈ ĐỊNH:
logger.info({ config: process.env });
logger.error({ url: dbConnectionStringWithPassword });
res.status(500).json({ details: error, config: runtimeConfig });
```

### Thiết kế tốt hơn

- Định nghĩa public error codes như `SECRET_UNAVAILABLE`, `DEPENDENCY_UNAVAILABLE`, không phản chiếu raw exception.
- Logger chỉ thu resource reference, mã lỗi, principal class, request ID và secret **version/ID an toàn** khi cần.
- Redact header `Authorization`, `Cookie`, `Set-Cookie`, các biến tên secret/password/token và trường PII.
- Không log full environment, request body nhạy cảm, raw webhook payload hoặc connection string chứa credential.
- Kiểm tra telemetry agent, APM, crash dump, profiler và debug endpoints có thể đọc process memory/env hay không.
- Phân quyền log và thời gian lưu phù hợp, xử lý alert mà không phải mở secret ra màn hình.
- Với CI, không dùng `set -x` hoặc chế độ verbose sẽ in lệnh có credential vào stdout.

**Redaction không phải hàng rào duy nhất**: một thư viện có thể ghi lại thông tin dưới khóa khác hoặc trong stack trace. Hạn chế nội dung **ngay tại nguồn** và test bằng canary giả để xác minh không xuất ra.

## 23. Fail securely khi secret manager không khả dụng

Các failure mode cần được định nghĩa **trước khi triển khai**.

| Sự cố | Anti-pattern | Hành vi an toàn |
|---|---|---|
| Secret manager timeout | Fallback sang hardcoded production password | Trả lỗi/khởi động không thành công, hoặc dùng credential đã được cấp hợp lệ còn hạn theo chính sách |
| Identity token hết hạn | Bỏ xác thực workload để lấy secret | Không nhận secret mới khi không chứng minh được danh tính |
| Secret không tồn tại | Đặt mật khẩu mặc định có thể đoán | Fail configuration/operation, cảnh báo owner |
| Nhận sai secret version | Tự thử mọi secret của namespace | Từ chối, xác minh reference và policy |
| Database reject credential mới | Tự dùng account superuser từ file backup | Rollback **đúng quyền** hoặc sửa rotation có kiểm soát |
| Webhook key không tải được | Bỏ signature verification | Reject/quarantine message, retry có giới hạn |
| KMS `Decrypt` bị DENY | Ghi log cả ciphertext và key rồi trả cho client | Giữ lỗi nội bộ trung tính, không bypass |
| Cache secret hết hạn | Dùng vô thời hạn | Tuân TTL/refresh/revocation và mức rủi ro đã định |
| Secret mount rỗng | Khởi động service với auth disabled | Readiness fail hoặc vô hiệu hóa endpoint cần secret |
| Thay policy làm service mất quyền | GRANT wildcard cho cả namespace để sửa gấp | Review đúng workload/reference, phục hồi quyền hẹp |

### Cache secret có được không?

Có thể, nếu policy cho phép và bảo vệ bộ nhớ/TTL. Tuy nhiên cache là **bản sao secret**, không phải ngoại lệ khỏi threat model. Xác định rõ khi nào cần reload, nếu key bị thu hồi khẩn cấp thì cache có còn được phép sử dụng hay không, và thời gian tối đa chấp nhận credential cũ.

### Graceful degradation

Nếu reporting không cần payment key, reporting vẫn có thể chạy khi secret provider dành cho payment lỗi. Phân tách secret theo workload giúp tránh một dependency lỗi kéo sập tất cả chức năng. Với chức năng cần key để bảo vệ giao dịch, từ chối tạm thời an toàn hơn bỏ bước kiểm tra.

## 24. Thiết kế IAM và giảm blast radius

Giả sử secret manager chứa:

```text
prod/learning/enrollment/db-runtime
prod/learning/payment/webhook-hmac
prod/learning/payment/refund-api
prod/learning/reporting/read-only
staging/learning/enrollment/db-runtime
```

Các dòng là **tên tham chiếu giả**, không phải giá trị secret.

### Ma trận cấp quyền minh họa

| Principal | Đọc DB secret enrollment | Đọc webhook HMAC | Đọc refund API key | Đọc reporting secret |
|---|---|---|---|---|
| `enrollment-api-prod` | ALLOW | DENY | DENY | DENY |
| `payment-webhook-prod` | DENY | ALLOW | DENY | DENY |
| `payment-refund-prod` | DENY | DENY | ALLOW | DENY |
| `reporting-worker-prod` | DENY | DENY | DENY | ALLOW |
| `enrollment-api-staging` | DENY với secret prod | DENY | DENY | DENY |
| `ci-build-untrusted` | DENY | DENY | DENY | DENY |
| `ci-deploy-approved` | Chỉ metadata/permission cần triển khai | Theo tác vụ được duyệt | Không tự đọc secret runtime | Theo tác vụ được duyệt |

### Kiểm tra hai lớp quyền

- **Quyền lấy secret:** IAM/secret manager quyết định workload nào được nhận value hoặc gọi KMS operation.
- **Quyền sử dụng secret tại đích:** database/payment provider/KMS giới hạn thao tác, resource và thời hạn.

Nếu secret refund bị lộ mà có quyền hoàn tiền vô hạn, chặn truy cập từ secret manager **không đủ** khi attacker đã giữ bản sao. Cần có giới hạn từ provider, phê duyệt nghiệp vụ, rate/amount threshold, anomaly detection và revocation.

### Phân tách môi trường

Không cấp `prod/*` cho `staging` chỉ vì cả hai chạy trong cùng cloud account. Ranh giới IAM, trust domain, secret namespace và mạng phải nhất quán; credential production tuyệt đối không nên nằm trong test fixture hay smoke test của môi trường ít tin cậy.

## 25. Kiểm thử: chứng minh secret không còn trong source và artifact

Test cần có **positive cases** (service hợp lệ vẫn hoạt động) và **negative cases** (workload/consumer ngoài phạm vi không lấy được secret).

### Ma trận kiểm thử

| Case | Cách kiểm thử trong môi trường được phép | Kỳ vọng |
|---|---|---|
| Secret scan source mới | Quét diff, file, config, commit | Không có secret sống được commit |
| Secret scan history | Quét lịch sử/phạm vi repository theo quy trình | Phát hiện vấn đề lịch sử và tạo xử lý sự cố |
| Source artifact | Kiểm tra bundle/package/source map | Không chứa secret backend |
| Container layers | Quét image và metadata/build logs | Không có password/key trong layer hoặc ENV image |
| CI pull request | PR không đáng tin thử dùng secret runtime | Không có quyền nhận production secret |
| Runtime identity | `enrollment-api` đọc DB secret của mình | ALLOW và kết nối DB đúng role |
| Negative IAM | `reporting-worker` đọc refund key | DENY |
| Cross-environment | `staging` đọc `prod` secret | DENY |
| Rotation positive | Workload dùng credential mới | ALLOW trên operation đúng scope |
| Rotation negative | Credential cũ sau revoke | DENY trên kết nối/giao dịch mới |
| Secret store outage | Provider timeout | Không fallback hardcoded hoặc thành account admin |
| Error/log canary | Đưa chuỗi giả vào lỗi có kiểm soát | Không xuất vào public response/log không được phép |
| Frontend/mobile scan | Phân tích bundle và network | Không có private credential của backend |
| Helm/IaC/state scan | Kiểm tra rendered manifests/state permissions | Không lộ secret ngoài quyền; không coi base64 là mã hóa |
| Webhook verification | Chữ ký đúng/sai, replay, key version | Chỉ chấp nhận message đáp ứng policy |
| Connection pool rotate | Pool chuyển sang credential mới | Không tiếp tục dùng tài khoản cũ vượt thời hạn |

### Test canary giả, không dùng secret thật

Một giá trị có dạng `DUMMY_SECRET_CANARY_FOR_TEST_ONLY` được thiết kế để **không bao giờ có quyền thật**. Test gửi nó qua luồng lỗi sandbox rồi tìm xem có xuất hiện ở public response, error telemetry hoặc artifact ngoài phạm vi không.

Không nên dùng credential production làm canary vì việc chạy test sẽ tự tạo thêm nơi rò rỉ.

### Test hành vi, không chỉ grep

Không thấy chuỗi `password=` trong repository chưa chứng minh không có secret. Secret có thể được dựng từ nhiều đoạn, encoded, nằm trong artifact đã build hoặc tự đi vào log khi runtime lỗi. Cần test **lúc build, lúc triển khai, lúc chạy và khi rotation**.

## 26. Quy trình phát triển an toàn cho cả nhóm

Một thiết kế tốt phải dễ làm đúng ở thao tác thường ngày, không chỉ dựa vào việc developer luôn ghi nhớ mọi quy tắc.

### Developer onboarding

1. Cấp danh tính developer và môi trường sandbox với quyền tối thiểu.
2. Cung cấp script/config mẫu **chỉ chứa references và placeholders**.
3. Hướng dẫn đăng nhập secret manager/credential broker theo quy trình của tổ chức.
4. Kiểm tra file local được bỏ qua khỏi Git và có quyền truy cập file phù hợp.
5. Kích hoạt local scanner/pre-commit guardrail và CI scanning.
6. Mô tả cách rotate hoặc báo cáo khi lỡ paste secret.
7. Dùng fixture giả cho unit test, không lấy data/credential production.
8. Khi cần chạy integration test, cấp token ngắn hạn của test environment.

### Code review checklist rút gọn

- Có giá trị trông giống password, private key, token, webhook secret trong diff hoặc test fixture?
- Có biến môi trường nào được **in ra log** hoặc phản chiếu qua exception?
- Secret được cấp cho đúng workload, đúng environment và đúng scope?
- Dockerfile/IaC/CI có đưa secret vào image, state, artifact hoặc workflow không tin cậy?
- Phụ thuộc build hoặc script postinstall có thể truy cập secret runtime không?
- Có hardcoded "fallback" khi secret provider lỗi?
- Có rotation/revoke được mà không cần thay source và rebuild tất cả client?
- Chức năng không cần secret này có bị ảnh hưởng khi nó không khả dụng?
- Đã thử credential cũ bị từ chối và key mới hoạt động theo quyền nhỏ nhất?
- Có ai chịu trách nhiệm xử lý phát hiện scanner và privilege drift?

### Đặt secure default

Ứng dụng nên **fail startup/readiness** hoặc vô hiệu hóa tác vụ nhạy cảm khi thiếu credential bắt buộc. Không dùng password mặc định chung, không tự tạo API key production tại runtime bằng seed cố định, không cho phép debug mode bypass. Nếu có local mode, cần cách xác định môi trường mạnh và tránh bị kích hoạt nhầm ở production.

## 27. Case study tổng hợp: di chuyển secret khỏi Enrollment Service

### Hiện trạng giả định

Repository `learning-platform` chứa:

- `src/config.ts` định nghĩa database password và webhook signing key sống.
- `docker-compose.yml` có một biến `PAYMENT_KEY` thật.
- `.env.production` đã từng được commit rồi xóa ở commit mới.
- CI runner dùng cloud access key dài hạn để deploy mọi service.
- Frontend bundle có provider API key với quyền server-side.
- Một role `learning-admin` dùng chung cho API, webhook và reporting.
- Error middleware log `process.env` khi khởi động thất bại.
- Docker image chứa file local config từ `COPY . .`.
- Không có kế hoạch rotation và không biết service nào phụ thuộc key cũ.

### Bước 1 — Triage mức rủi ro

Phân loại từng secret theo quyền và phạm vi:

| Vấn đề | Ưu tiên | Hành động đầu tiên |
|---|---|---|
| Database password production trong commit | Cao | Cô lập nếu cần; rotate/revoke và điều tra truy cập |
| Payment server key trong frontend | Cao | Thu hồi ngay theo mức rủi ro, chuyển logic lên backend |
| Webhook secret dùng chung nhiều service | Cao | Tách quyền, rotate, bảo vệ verifier |
| CI cloud key dài hạn | Cao | Chuyển sang federated identity, thu hồi key cũ |
| File .env production trong Git history | Cao | Xác định mọi credential từng chứa, rotate trước làm sạch lịch sử |
| Docker image có credential | Cao | Thu hồi, rebuild/redeploy artifact sạch, kiểm tra registry/cache |
| Error logger in environment | Cao | Tắt xuất secret, xử lý những log đã phát sinh |
| Public client ID trong frontend | Không mặc nhiên là secret | Kiểm tra hợp đồng provider và tính toàn vẹn cấu hình |

Mức "cao" ở ví dụ dựa trên giả định credential **đang sống và có quyền production**. Trong thực tế phải đánh giá mức độ lộ, quyền, dấu hiệu sử dụng và yêu cầu phản ứng của tổ chức.

### Bước 2 — Thiết kế kiến trúc đích

```mermaid
flowchart TD
    Git["Repository: code + secret references"] --> CI["Build không nhận secret runtime"]
    CI --> Image["Signed/verified image không có secret"]
    Image --> E["Enrollment API"]
    Image --> W["Payment Webhook"]
    Image --> R["Reporting Worker"]
    E -->|Workload identity E| V["Secret manager"]
    W -->|Workload identity W| V
    R -->|Workload identity R| V
    V -->|DB secret E only| E
    V -->|Webhook HMAC W only| W
    V -->|Read-only reporting credential| R
    E --> DB[("Enrollment database")]
    W --> Q["Verified payment events"]
    R --> RP[("Approved reporting projection")]
```

Điểm thiết kế cần xác minh:

- Runtime image giống nhau giữa các môi trường ở mức code, không chứa credential.
- Đường cấp secret phụ thuộc identity của **instance/workload hiện tại**, không phụ thuộc người có quyền đọc source.
- Webhook verifier không có quyền refund, báo cáo không có quyền đọc database password của Enrollment API.
- Secret rotation không yêu cầu commit source hoặc phát hành frontend mới.
- Không một cờ `ALLOW_ALL_WHEN_SECRET_MISSING` nào được bật khi provider lỗi.

### Bước 3 — Kế hoạch triển khai

1. **Thu hồi credential bị lộ** theo runbook, có đường cấp mới song song khi bảo đảm an toàn cho phép.
2. Chuyển code sang secret references và runtime provider, tách account.
3. Tạo trust policy workload identity và IAM tối thiểu.
4. Cập nhật CI/CD: untrusted PR không nhận secret, deploy identity ngắn hạn.
5. Chặn file local secret qua ignore + scanning; sửa Docker build context.
6. Thử nghiệm role ALLOW/DENY, lỗi provider, rotation và xử lý webhook.
7. Deploy canary và đối chiếu service connections, tỷ lệ lỗi và audit access.
8. Thu hồi credential cũ tại DB/provider; kiểm tra nó không còn hoạt động.
9. Đối soát Git history/artifact/log/registry; xử lý bản sao theo quy trình.
10. Gỡ shared account/legacy flags và kiểm tra lại toàn bộ phạm vi.

### Bước 4 — Tiêu chí nghiệm thu

| Điều kiện | Bằng chứng |
|---|---|
| Không còn secret sống trong source và artifact mới | Kết quả scan, review thủ công với các điểm rủi ro |
| Không còn credential cũ dùng được | Negative test ở database/provider sau revoke |
| Enrollment API hoạt động bằng account hẹp | Integration test và audit principal |
| Webhook verifier chỉ có key cần thiết | IAM negative test, test chữ ký và replay |
| Reporting không có quyền refund/DB admin | Policy và test DENY |
| CI của PR không đáng tin không nhận quyền prod | Review workflow và test permission |
| Không lộ secret trong error/log/bundle | Canary scan, kiểm tra telemetry và artifact |
| Rotation/failure không mở bypass | Fault injection và runbook được diễn tập |
| Có owner cho secret và thời hạn rà soát | Inventory, policy, audit event |

## 28. Bài tập tự thực hành

### Bài tập A — Tìm secret hardcoded và đường lưu trữ phụ

Cho cấu trúc dự án giả định:

```text
learning-app/
  src/config.ts
  src/webhook.ts
  public/app.bundle.js
  test/fixtures/auth.json
  .env.example
  .env.production
  Dockerfile
  .dockerignore
  infra/terraform/
  .github/workflows/deploy.yml
```

Hãy xác định file nào cần review để loại bỏ secret, file nào có thể chứa reference an toàn, và đâu là những nơi có nguy cơ phát tán qua image, state, CI hoặc frontend. Trả lời cần lưu ý rằng **một file không có tên "secret" vẫn có thể chứa credential**.

### Bài tập B — Vẽ ranh giới IAM

Có ba workload `enrollment-api`, `payment-webhook`, `reporting-worker` và ba secret DB, webhook, reporting. Hãy lập ma trận ALLOW/DENY, sau đó bổ sung test cho:

- Webhook workload thử đọc DB secret.
- Reporting thử lấy webhook signing key.
- Staging identity thử đọc production secret.
- CI build từ untrusted pull request thử lấy refund key.
- Credential bị revoke tiếp tục được thử dùng.

Mọi phép thử phải thực hiện với identity sandbox/được cấp quyền, không truy cập secret thật của hệ thống ngoài phạm vi.

### Bài tập C — Xử lý một commit chứa secret

Giả sử scanner phát hiện webhook HMAC secret từng được dùng ở production trong một commit cũ. Hãy lập playbook có thứ tự:

1. Xác minh secret còn hiệu lực và phạm vi lộ.
2. Chặn/rotate/revoke theo mức rủi ro và tác động.
3. Kiểm tra hành vi event giả/replay có thể đã xảy ra.
4. Dọn source/artifact/log/history theo quy trình.
5. Thêm guardrails và test chứng minh key cũ không còn được chấp nhận.

Nêu rõ tại sao "xóa commit" không đủ và cách giữ người dùng hợp lệ không bị gián đoạn ngoài mức cần thiết.

## 29. Checklist review trước khi release

- [ ] Có inventory loại secret, owner, workload dùng, quyền tại đích, môi trường và ngày rotation.
- [ ] Không có credential production sống trong source, test fixture, file config, IaC, Dockerfile hoặc sample.
- [ ] Đã xem xét Git history, PR, clone, artifact, image, CI log và các bản sao từng phát tán.
- [ ] Secret không đi vào frontend/mobile bundle hoặc source map.
- [ ] Public identifier và secret thực sự được phân loại đúng.
- [ ] Source chỉ chứa code và secret reference, không chứa secret bytes.
- [ ] Workload nhận secret thông qua identity và policy đủ mạnh, không bằng quyền đọc repository.
- [ ] CI build untrusted không có quyền đọc production secret.
- [ ] CI/deploy dùng quyền tối thiểu và credential ngắn hạn khi có thể.
- [ ] Local `.env`/IDE config không được track; `.gitignore` không bị dùng như hàng rào duy nhất.
- [ ] Docker build context, image metadata, layers và cache không mang secret.
- [ ] Kubernetes Secret không bị commit dạng `stringData` hoặc base64 như "đã mã hóa".
- [ ] IaC state/plan/Helm values được bảo vệ theo dữ liệu thực có trong đó.
- [ ] Runtime workload chỉ đọc secret đúng chức năng, không có wildcard trên namespace.
- [ ] Đã test DENY cho secret của workload/tenant/environment khác.
- [ ] Secret tại đích có scope nhỏ nhất và quyền admin/refund được tách riêng.
- [ ] Rotation/revoke có owner, playbook, test old-key DENY và new-key ALLOW.
- [ ] Secret provider/KMS lỗi không tạo fallback hardcoded hoặc bỏ xác minh.
- [ ] Logging, tracing, response, crash dump và telemetry không lưu credential sống.
- [ ] Webhook verification kiểm tra signature, freshness, replay và business invariant theo provider.
- [ ] Client public dùng OAuth flow phù hợp, không phụ thuộc client secret nhúng.
- [ ] Test bao phủ cả build, deploy, runtime, lỗi, rotate và side effect.
- [ ] Có phương án sự cố khi credential từng xuất hiện ở lịch sử Git hoặc artifact.
- [ ] Sau cutover, credential cũ và quyền dùng chung được thu hồi đúng mức.

## 30. Ghi nhớ

**Không nhúng secret trong source** là một quyết định kiến trúc nhằm phân tách **quyền đọc mã nguồn** khỏi **quyền sử dụng credential của hệ thống**. Cần quản lý secret từ khi cấp, lưu trữ, phân phối, sử dụng, giám sát, xoay vòng đến lúc thu hồi; source code chỉ mô tả cách lấy và sử dụng secret qua một ranh giới tin cậy phù hợp.

Chuyển mật khẩu từ biến hằng sang `.env` đã commit, Docker layer, Kubernetes Secret base64 hay file IaC state không giải quyết rò rỉ. Tương tự, chuyển sang secret manager nhưng cấp quyền đọc toàn bộ cho mọi workload cũng chưa thực hiện **least privilege**. Thiết kế an toàn kết hợp secret reference, workload identity, quyền tối thiểu ở nguồn và đích, rotation có kiểm chứng, CI/CD phân vùng tin cậy và **fail securely** khi credential không sẵn sàng.

Một kết quả có thể kiểm chứng phải chứng minh **cả hai vế**: service có quyền vẫn hoàn thành nghiệp vụ bằng credential mới hợp lệ, còn source/artifact và những workload không được phép không thể lấy hoặc sử dụng secret ngoài phạm vi.
