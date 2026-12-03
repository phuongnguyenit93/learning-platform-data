# Rotation không downtime — Case study luân chuyển secrets an toàn

## 1. Bối cảnh, mục tiêu và vấn đề cần giải quyết

Một nền tảng thanh toán SaaS phục vụ nhiều tenant có API luôn hoạt động, sử dụng mật khẩu database, API key của nhà cung cấp thanh toán, khóa ký token, chứng thư TLS và secret xác minh webhook. Chính sách bảo mật yêu cầu thay credential định kỳ hoặc ngay khi nghi ngờ bị lộ. Nếu đội vận hành đổi tất cả giá trị trong secret manager rồi khởi động lại toàn bộ service, những instance còn giữ credential cũ có thể lỗi xác thực; các kết nối đang xử lý bị ngắt; token đã phát hành có thể không còn được xác minh; webhook từ đối tác bị từ chối.

**Secret rotation không downtime** là việc chuyển từ secret/credential/khóa cũ sang phiên bản mới mà những hành trình dịch vụ đã định nghĩa vẫn đáp ứng **mục tiêu khả dụng** và **bất biến bảo mật** trong suốt quá trình. “Không downtime” không có nghĩa mọi yêu cầu đều luôn có độ trễ bằng 0, hoặc có thể thực hiện rotation an toàn trong mọi điều kiện. Mục tiêu phải gắn với **SLO, error budget, thời gian chấp nhận hai phiên bản và giới hạn thu hồi** cụ thể.

Bài học thuộc chương **Case study secrets** trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Module hướng đến vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định trust boundary, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài học, người học có thể:

- Phân biệt **secret, credential, key material, certificate, public verification key** và tác động riêng của rotation với từng loại.
- Thiết kế quy trình **prepare → distribute → verify → switch → drain → revoke → cleanup**, có điều kiện chuyển trạng thái rõ.
- Áp dụng **overlapping validity** hoặc **dual-credential** đúng cách để service không mất kết nối đồng loạt; tránh duy trì credential cũ vô hạn.
- Phân biệt rotation kế hoạch với **emergency revocation** khi nghi ngờ bị lộ và biết lúc nào phải ưu tiên ngăn lạm dụng hơn uptime.
- Xử lý vòng đời **DB connection pool, JWT/JWKS, TLS certificate, webhook HMAC key, KMS encryption key** và các worker đang chạy.
- Thiết kế telemetry, canary, rollback, fault injection và test chứng minh **không fail-open, không rò secret, không mất dữ liệu, không cross-tenant**.

> **Nguyên lý xuyên suốt:** Có thể giảm gián đoạn bằng cách cho hệ thống **tạm thời chấp nhận cả phiên bản cũ và mới** ở đúng nơi, trong thời hạn kiểm soát, trong khi **chỉ phát hành/sử dụng phiên bản mới cho thao tác tạo mới**. Không được biến cơ chế tương thích thành “mọi secret đều hợp lệ mãi mãi”.

## 2. Định nghĩa chính xác “zero-downtime rotation”

Rotation có hai mục tiêu khác nhau, đôi khi xung đột:

1. **Availability:** Mọi request hợp lệ tiếp tục được xử lý trong ngân sách lỗi/độ trễ đã công bố.
2. **Security:** Credential cũ không còn sử dụng được sau thời điểm thu hồi, credential mới chỉ được cấp cho workload/tenant được phép, quá trình đổi không làm lộ khóa hoặc mở rộng quyền.

Với một API tài chính, cần bảo vệ thêm **integrity**: không mất acknowledgement, không ghi trùng charge/refund, không làm trạng thái thanh toán sai vì retry lúc credential được đổi. Với token, cần bảo vệ **authentication/authorization correctness**: token giả không trở nên hợp lệ chỉ vì trình xác minh thử nhiều key tùy ý.

### 2.1. Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa | Điều cần phân biệt |
| --- | --- | --- |
| **Secret** | Giá trị cần bảo mật như API token, mật khẩu, signing private key hoặc HMAC key | Public key/certificate công khai không nhất thiết là secret |
| **Credential** | Bằng chứng danh tính/quyền sử dụng để xác thực với dịch vụ | Credential có thể gồm ID + secret + scope + expiry |
| **Version** | Bản định danh cụ thể của vật liệu hoặc thông tin xác thực | `latest` là con trỏ, không phải ID bất biến |
| **Active / primary** | Phiên bản dùng cho yêu cầu mới, ký mới hoặc kết nối mới | Chấp nhận xác minh có thể có tập phiên bản lớn hơn |
| **Accepted / secondary** | Phiên bản cũ vẫn được phép trong khoảng chuyển tiếp | Không đồng nghĩa được phép phát hành token mới bằng key cũ |
| **Revoked / disabled** | Phiên bản không còn được chấp nhận ở điểm kiểm soát | Xóa vật liệu khỏi storage chưa chắc đã thu hồi được bản sao |
| **Drain** | Hoàn tất hoặc chủ động thay các kết nối/tác vụ còn phụ thuộc phiên bản cũ | Timeout của request khác TTL token |
| **Grace window** | Khoảng chấp nhận đồng thời có giới hạn | Phải tính session, retries, clock skew, queue delay |
| **Rollback** | Trở về cấu hình hoặc đường sử dụng an toàn đã xác minh | Không tự cấp lại quyền cho secret đã bị xác định là lộ |

**Không downtime là một kết quả đo được**, không phải tên của một thao tác trong secret manager. Nếu trong lúc rotation vẫn có 2% login thất bại, một lượng request DB bị 401/403 do credential mới chưa được cấp, hoặc webhook bị drop, hệ thống chưa đạt yêu cầu dù toàn bộ pod đều ở trạng thái `Running`.

### 2.2. Hai hướng rotation thường gặp

**Rotate credential mà bên nhận xác thực:** Database hoặc nhà cung cấp thanh toán giữ danh sách credential hợp lệ; ta tạo credential mới, triển khai ở client, rồi thu hồi credential cũ.

**Rotate key mà bên khác xác minh dữ liệu:** Authentication server ký JWT với private key; các verifier cần biết public key mới **trước** khi token mới xuất hiện. Quá trình phân phối và thời gian token cũ còn sống khác với việc đổi mật khẩu DB.

Vì vậy **không có một công thức “đổi secret xong restart” dùng chung cho mọi loại**.

## 3. Trust boundary trong hệ thống sử dụng secrets

Sơ đồ case study:

```mermaid
flowchart LR
  U["Client / partner"] --> GW["Gateway / TLS"]
  GW --> API["Payment API replicas"]
  API --> DB[("Payment DB / pool")]
  API --> OUT["Outbox / queue"]
  OUT --> W["Payment workers"]
  W --> PAY["Payment provider API"]
  PAY --> WH["Signed webhook ingress"]
  WH --> DB
  ID["Identity issuer / JWKS"] --> GW
  ID --> API
  SM["Secret manager / KMS"] --> API
  SM --> W
  SM --> WH
  OP["Approved rotation controller"] --> SM
  OP -.-> ID
```

Các ranh giới tin cậy:

- **Rotation controller → secret manager:** Ai có quyền tạo, đổi nhãn và thu hồi phiên bản? Có phân nhiệm và audit không?
- **Secret manager → workload:** Bí mật đến ứng dụng bằng workload identity nào, có scope môi trường/tenant, được bảo vệ khi truyền và lưu không?
- **Application → DB/provider:** Bên nhận chấp nhận credential nào và trong giai đoạn nào? Có hoạt động khi old/new cùng tồn tại không?
- **Issuer → JWT verifier:** Public key được phát hành, cache, chọn theo `kid` và thu hồi thế nào? Có bị đánh lừa bằng key/algorithm từ token không?
- **Provider → webhook:** Xác minh HMAC/chữ ký theo contract, xử lý event retry/replay và thời gian chấp nhận key cũ thế nào?
- **Service → logs/metrics/traces:** Có vô tình gửi raw token, connection string, private key hoặc signed URL qua telemetry không?

**Một boundary quan trọng thường bị quên:** Secret manager có thể cập nhật tức thời nhưng process vẫn sử dụng bản **đã cache**, connection pool đang sống hoặc credential được đọc một lần khi khởi động. “Giá trị mới đã lưu” không đồng nghĩa “mọi nơi đã chuyển”.

## 4. Điều tra trước khi rotation: inventory và dependency graph

Không nên bắt đầu bằng “đổi tất cả secrets theo lịch” nếu chưa hiểu ai đang dùng chúng. Cần inventory có độ chính xác đủ để thay đổi **không gián đoạn và không mở rộng quyền**.

### 4.1. Bản đồ phụ thuộc

| Secret/credential | Chủ thể sử dụng | Bên xác thực | Cách được nạp | Điểm rủi ro khi thay |
| --- | --- | --- | --- | --- |
| DB password | Payment API, worker | Database | Startup env, connection pool | Kết nối mới lỗi, pool cũ sống lâu |
| Provider API key | Worker | Payment provider | SDK config, secret cache | 401 khi key cũ bị thu hồi quá sớm |
| JWT signing private key | Identity issuer | Gateway, API dùng public JWKS | Signer + verifier cache | Token mới không xác minh được; token cũ bị loại sớm |
| TLS private key/certificate | Gateway, service mesh | Client và peers | TLS listener / sidecar | Handshake lỗi khi key/cert hết hạn, listener reload sai |
| Webhook HMAC secret | Webhook verifier | Provider ký event | Env/secret manager | Callback bị từ chối khi provider đổi secret |
| KMS key / wrapping key | Encryption service | KMS và decrypt clients | Key ID + KMS API | Ciphertext cũ không giải mã được nếu key cũ bị vô hiệu quá sớm |
| Service-to-service token | Internal client | Downstream IAM | OIDC/workload token cache | Audience/scope sai, renew chậm |
| Backup recovery material | Disaster recovery | Backup/KMS | Secure vault + runbook | Không khôi phục dữ liệu nếu mất key giải mã |

**Dữ liệu cần thu thập cho mỗi mục:**

1. **Owner** nghiệp vụ và kỹ thuật; ứng dụng, môi trường, tenant và tài nguyên được phép.
2. **Nguồn phát hành** và backend xác thực; có hỗ trợ đồng thời nhiều credential không?
3. **Mức độ ảnh hưởng:** luồng nào ngừng nếu credential không hợp lệ, SLO/RTO và lỗi có thể chấp nhận.
4. **Nơi lưu/cấp phát:** secret manager, workload identity, config injection, cache, sidecar hoặc SDK.
5. **TTL và vòng đời:** certificate expiry, JWT lifetime, webhook retry window, queue retention, connection max age.
6. **Khả năng revoke:** thu hồi lập tức hay đợi cache/lease? Có cơ chế bắt buộc refresh không?
7. **Dependency vòng:** Muốn lấy secret mới có cần một hệ thống đang phụ thuộc chính secret cần thay không?
8. **Rollback và recovery:** đã kiểm thử ở staging chưa; fallback có giữ least privilege không?

### 4.2. “Shared secret” làm tăng blast radius

Nếu tất cả tenant hoặc dịch vụ dùng một API key sản xuất, một lần rò hoặc rotation sai có thể ảnh hưởng toàn hệ thống. Cần xem liệu có thể tạo credential riêng theo workload, môi trường hoặc tenant/đối tác theo khả năng của nhà cung cấp.

Không phải secret manager mạnh hơn sẽ tự sửa lỗi **quyền hiệu lực quá rộng**. Nếu cùng credential cho phép đọc mọi secret hoặc charge mọi tài khoản, rotation chỉ thay một giá trị nhưng giữ nguyên blast radius. Kết hợp rotation với **least privilege, phân vùng và thu hồi quyền thừa**.

## 5. Mô hình trạng thái rotation có kiểm soát

Mô hình dưới áp dụng cho một credential có thể chấp nhận **hai phiên bản đồng thời**. Đối với loại key hoặc nhà cung cấp không hỗ trợ overlap, phải chọn biến thể khác (blue/green principal, token exchange, endpoint migration hoặc maintenance window có đánh giá).

```mermaid
stateDiagram-v2
  [*] --> INVENTORY
  INVENTORY --> PREPARED: Tạo phiên bản mới, chưa dùng
  PREPARED --> DISTRIBUTED: Phân phối tới đúng workload
  DISTRIBUTED --> VERIFIED: Probe bằng quyền thật, không lộ secret
  VERIFIED --> SWITCHED: Request mới chỉ dùng new
  SWITCHED --> DRAINING: Hoàn tất kết nối/job dùng old
  DRAINING --> REVOKED: Không còn phụ thuộc old + hết window
  REVOKED --> CLEANED: Gỡ old khỏi cache/config/backup theo policy
  CLEANED --> [*]
  PREPARED --> ABORTED: Không đạt preflight
  DISTRIBUTED --> ABORTED: Không đủ replica sẵn sàng
  VERIFIED --> ABORTED: Probe thất bại
  SWITCHED --> DRAINING: Theo dõi lại khi cần
  ABORTED --> [*]
```

**Không nên có bước tự động “rollback sau REVOKED bằng cách bật lại old”**. Nếu old đã bị nghi lộ, hoặc đã được chứng minh phải thu hồi, khôi phục sử dụng old không còn là fallback được phép. Rollback trước khi thu hồi có thể trở về trạng thái “dùng old để tạo request mới” chỉ khi secret cũ vẫn hợp lệ và được cho phép theo chính sách; sau thu hồi thường phải **roll forward** bằng credential mới khác.

### 5.1. Điều kiện đi qua mỗi cổng

| Giai đoạn | Điều kiện bắt buộc để tiến | Bằng chứng |
| --- | --- | --- |
| **Prepare** | Credential mới được tạo đúng scope, không ghi vào log; old vẫn hợp lệ | Secret version ID, quyền hiệu lực, audit issuance |
| **Distribute** | Workload cần thiết có thể nạp new qua identity hợp lệ | Trạng thái phân phối theo instance, bản config có version |
| **Verify** | New xác thực thành công với operation tối thiểu tại môi trường đích | Probe từ representative replicas, canary result |
| **Switch** | New làm primary; không instance nào tạo request mới bằng old ngoài exception có kiểm soát | Metric credential generation/version **không chứa secret** |
| **Drain** | Kết nối/queue/retry phụ thuộc old đã hết hoặc có cách xử lý đã duyệt | Active connections, token TTL, webhook retry age |
| **Revoke** | Old không còn cần cho tác vụ hợp lệ; thời hạn phù hợp hoặc quy trình emergency | Revoke ack, negative auth test với old |
| **Cleanup** | Old đã bị bỏ khỏi config, cache, image, file và permission; audit còn theo retention | Inventory và evidence của phần còn lại |

### 5.2. Những bất biến không được phá

- Chỉ **phiên bản được phê duyệt** mới được tạo yêu cầu có quyền.
- Bên xác minh không tự “tin mọi giá trị” khi không tìm thấy key mới.
- Mọi refresh phải xác thực nguồn, không tự tải secret từ URL hoặc header do caller chỉ định.
- Quá trình rotation không làm tăng scope hoặc bỏ tenant isolation.
- Không log, trace, metrics-label hoặc gửi raw secret qua ticket/chat.
- Retry sau lỗi xác thực không gây side effect trùng hoặc thay idempotency key.
- Old phải được **thu hồi có thể kiểm chứng**, không chỉ đổi nhãn `current`.

## 6. Planned rotation khác emergency rotation

Với **planned rotation**, có thể tạo một khoảng overlap hữu hạn để tránh gián đoạn. Với **compromise suspected/confirmed**, ưu tiên ngăn sử dụng key đã lộ, chấp nhận có thể phải thu hồi ngay, cô lập workload, hạn chế chức năng hoặc vận hành chế độ an toàn.

| Tình huống | Ưu tiên | Phương án |
| --- | --- | --- |
| Rotation định kỳ, không có dấu hiệu lộ | SLO + security đồng thời | Phân phối new, canary, switch, drain, revoke old |
| Credential sắp hết hạn | Tránh hết hạn cùng lúc | Rotate trước thời hạn có đủ margin cho cache/TTL/rollback |
| Credential bị lộ nhưng chưa rõ phạm vi | Ngăn lạm dụng và xác minh phạm vi | Hạn chế quyền ngay, giám sát, tạo new, thu hồi old theo mức nguy cơ |
| Private signing key bị lộ | Ngăn token giả có chữ ký hợp lệ | Revoke/deny old key phù hợp, có thể invalidate token cũ; không cố giữ overlap để không gián đoạn |
| DB password lộ và bị sử dụng trái phép | Cắt quyền truy cập trái phép | Revoke/disable old và kill sessions theo khả năng, điều tra và đối soát |
| KMS/encryption key nghi bị lộ | Bảo vệ dữ liệu cũ và mới | Đánh giá mức lộ, key lifecycle, rewrap/reencrypt và recovery; không xóa khóa trước khi có khả năng giải mã |

**Không có cam kết zero downtime tuyệt đối khi khóa đã bị xâm phạm.** Trong một số sự cố, buộc yêu cầu đăng nhập lại hoặc tạm dừng chức năng là quyết định an toàn. Cần trình bày rõ trade-off này trong design review, không đẩy sang “fallback allow all”.

## 7. Case study chính: đổi API key của Payment Provider

Giả sử Payment Worker dùng một API key để gọi nhà cung cấp thanh toán. Provider hỗ trợ **hai API keys cùng hiệu lực trên một merchant account**, và có endpoint test không tạo giao dịch tài chính. Đây là **giả định của case study**, cần kiểm chứng tài liệu và thực tế của provider trước khi dùng.

### 7.1. Kiến trúc ban đầu và nguy cơ

Payment Service có 12 replica, mỗi replica khởi tạo SDK với API key trong biến môi trường khi start. Nếu ngay lập tức disable key cũ:

1. Replica chưa restart tiếp tục gửi old và nhận `401`.
2. Retry tự động có thể tạo bão request, giữ thread pool hoặc queue lâu.
3. Một request timeout sau khi charge được commit có thể bị gửi lại với idempotency key mới, làm charge trùng.
4. Worker chạy lâu đang chờ xử lý có thể tiếp tục sử dụng old.
5. Các canary mới có thể đọc secret mới nhưng vẫn không có đúng scope/merchant, dẫn tới lỗi chỉ xuất hiện với một nhóm tenant.

**Giải pháp không phải** nhét hai secret vào file rồi thử old nếu new lỗi vô điều kiện. Fallback tự động sang old có thể kéo dài thời gian sử dụng key đã phải thu hồi, làm khó phát hiện misconfiguration và tăng bề mặt lộ.

### 7.2. Thiết kế đề xuất

```mermaid
flowchart LR
  RC["Rotation controller (restricted)"] -->|Create new with minimal scope| PP["Provider credential management"]
  RC -->|Store version + policy| SM["Secret manager"]
  SM -->|Identity-scoped read| A["Worker group A"]
  SM -->|Identity-scoped read| B["Worker group B"]
  A -->|New key after switch| API["Provider API"]
  B -->|New key after switch| API
  A --> Q[("Job/outbox with idempotency")]
  B --> Q
  API --> OBS["Auth result + provider status telemetry"]
  OBS --> RC
```

**Kế hoạch theo từng bước:**

1. Xác nhận provider cho phép hai API keys cùng active, scope không rộng hơn, hỗ trợ test authorization không tạo charge.
2. Tạo key **new**, gắn owner, expiry, merchant/environment phù hợp. Đưa vào secret manager theo version; không in response tạo key ra logs.
3. Cho tất cả workers khả năng **nạp phiên bản new có xác thực** và refresh/hot-reload; không thay primary ngay.
4. Canary một nhóm worker dùng new để gọi probe và xử lý giao dịch sandbox/được phê duyệt; kiểm tra đúng merchant, tenant và permission.
5. Chuyển traffic sang new theo từng nhóm, dùng progressive rollout và giữ ổn định operation/idempotency key.
6. Đo tỷ lệ provider `401/403`, timeouts, success/unknown state, queue lag, worker version coverage; dừng rollout nếu vượt ngưỡng.
7. Drain worker có old config, tái tạo connection/client nếu SDK giữ credential ở client object; áp dụng deadline cho tasks còn dở.
8. Khi coverage đạt mục tiêu và không còn workload hợp lệ cần old, **revoke old tại provider**, rồi xác nhận old thật sự bị từ chối bằng thử nghiệm âm tính an toàn.
9. Gỡ old version khỏi runtime/config và giảm quyền secret manager phù hợp; giữ audit metadata và kế hoạch xử lý các bản sao đã từng lộ.

### 7.3. Không đổi identity của giao dịch khi đổi key

**Merchant account, payment intent, tenant và provider idempotency key** phải tiếp tục ràng buộc với cùng một nghiệp vụ. Nếu phát lại một charge sau timeout, hệ thống phải truy vấn theo operation reference đã có hoặc retry với **cùng downstream idempotency key và semantics được provider hỗ trợ**; không tạo request mới với key khác chỉ vì API credential đã đổi.

Rotation không thể là lý do chấp nhận trạng thái `UNKNOWN` như `FAILED`. Một charge được provider thực thi nhưng HTTP response bị mất cần reconciliation để bảo vệ tính toàn vẹn.

## 8. Hot reload secrets trong ứng dụng nhiều replica

Một thiết kế phù hợp thường giữ **cấu hình phiên bản có kiểm chứng** và thay đối tượng client một cách an toàn cho các **request mới**, trong khi request đang chạy giữ tham chiếu ổn định cho đến khi hoàn tất.

### 8.1. Pseudocode của worker dùng provider credential

Đây là pseudocode về đồng bộ và trạng thái; **không phải thư viện thực thi production**:

```python
class CredentialGeneration:
    def __init__(self, version, client):
        self.version = version
        self.client = client  # Client được khởi tạo với secret, không log secret.

class ProviderClientManager:
    def __init__(self, secret_source, credential_factory):
        self.secret_source = secret_source
        self.credential_factory = credential_factory
        self.active = None

    def prepare(self, version):
        # Secret source và version phải được xác minh/allowlist.
        secret = self.secret_source.read_authorized_version(version)
        candidate = CredentialGeneration(
            version=version,
            client=self.credential_factory.build(secret),
        )
        # Probe chỉ xác thực quyền tối thiểu, không tạo charge thật.
        candidate.client.check_scoped_access()
        return candidate

    def switch_atomically(self, prepared_generation):
        # Trong triển khai thật dùng đồng bộ/atomic reference
        # phù hợp runtime; yêu cầu mới chỉ lấy generation mới.
        old = self.active
        self.active = prepared_generation
        return old

    def submit_authorized_payment(self, approved_intent):
        generation = self.active
        if generation is None:
            raise SecurelyUnavailable("no_verified_credential")
        # intent đã được authorize, tenant/merchant được ràng buộc;
        # downstream idempotency key ổn định qua mọi retry và rotation.
        return generation.client.charge(
            merchant_id=approved_intent.merchant_id,
            amount=approved_intent.amount,
            currency=approved_intent.currency,
            idempotency_key=approved_intent.provider_key,
        )
```

**Những gì pseudocode chưa làm:** lập trình tham chiếu đang chạy, refcount/drain, concurrency, cleanup key material, retry budget, provider-specific SDK, giới hạn SSL, thread safety, audit và xử lý timeout. Chúng cần được thiết kế riêng theo runtime.

### 8.2. Không lưu secret trong process lâu hơn cần thiết

- Không đưa secret vào URL, metric label, exception, debug logs hay trace spans.
- Hạn chế quyền truy cập secret manager theo workload identity và version/stage cần thiết.
- Kiểm tra version metadata, source identity, checksum/integrity theo nền tảng; không nhận secret qua header hoặc cấu hình do client kiểm soát.
- Nếu ứng dụng không hỗ trợ reload an toàn, dùng **rolling restart** có readiness, surge, drain và đủ dự phòng; xác minh cả instance cũ/mới vẫn thực thi đúng policy.
- Đừng giả định xóa biến môi trường làm xóa vật liệu khỏi memory, crash dumps hoặc image; cần quản lý lifecycle của runtime và môi trường.

### 8.3. Cẩn trọng với tự động fallback

Sau khi new lỗi xác thực, chiến lược an toàn thường là **dừng chuyển phiên bản, cô lập lỗi và rollback có điều kiện trước thời điểm revoke**, chứ không phải thử old với mọi request trong thời gian không giới hạn. Nếu new không có đúng merchant/tenant scope, retry bằng old có thể che giấu lỗi phân quyền.

## 9. Database credential rotation không cắt các kết nối hợp lệ

Việc đổi mật khẩu DB có hai mặt:

- **Connection mới:** phải dùng credential new được database chấp nhận.
- **Connection đã tồn tại:** có thể vẫn sống sau khi mật khẩu old đổi hoặc bị thu hồi, tùy DB/driver/cơ chế xác thực. Không thể giả định hành vi này giống nhau ở mọi hệ thống.

### 9.1. Phương án blue/green DB principal

Nếu database cho phép, tạo **principal mới** với đúng tập quyền của workload, cấu hình kết nối mới, rồi thu hồi principal cũ sau khi đã drain. Cách này thường dễ quan sát hơn việc đổi một mật khẩu của cùng principal vì có thể theo dõi connections/grants theo identity riêng.

```mermaid
sequenceDiagram
  participant Op as Rotation controller
  participant DB as Database/IAM
  participant SM as Secret manager
  participant S as Service replicas
  Op->>DB: Create green identity with minimal grants
  Op->>SM: Publish green credential version
  S->>SM: Read green using workload identity
  S->>DB: Probe new pool with green
  DB-->>S: Auth + scoped query PASS
  Op->>S: Progressive switch to green pool
  S->>DB: Complete or drain old blue connections
  Op->>DB: Revoke blue, verify negative test
  Op->>SM: Remove old runtime references
```

### 9.2. Các chi tiết dễ gây downtime

1. **Connection pooling:** pool có `maxLifetime` hoặc rotation policy đủ ngắn để thay kết nối; không đóng tất cả active connections đồng loạt.
2. **Transactions dài:** xác định giới hạn thời gian xử lý, deadline và cách hoàn tất/đối soát; tránh cắt giữa transaction quan trọng.
3. **Readiness:** service chỉ nhận traffic khi tạo được connection mới với đúng role/tenant scope, không chỉ vì process còn sống.
4. **Least privilege:** green không được cấp `SUPERUSER` hoặc `ALL PRIVILEGES` để probe vượt qua.
5. **Replication/failover:** secret hoặc identity có hiệu lực tại primary, replica, proxy và tất cả failover targets theo cơ chế DB cụ thể.
6. **Background jobs:** migration, scheduled tasks, readonly reporting có thể còn dùng blue không nằm trong request path.
7. **Revocation semantics:** thu hồi password khác với đóng session đang mở. Muốn ngăn credential đã bị lộ, cần đánh giá việc terminate sessions và tác động.
8. **Rollback:** nếu blue đã bị disable vì compromise, phải dùng green/fresh credential; không phục hồi blue bằng cách cấp quyền lại cho tiện.

### 9.3. Kiểm chứng bằng giao dịch đại diện

Một `SELECT 1` xác nhận kết nối nhưng không chứng minh quyền phù hợp. Probe nên dùng một truy vấn hoặc giao dịch **không thay đổi dữ liệu nhạy cảm**, đủ đại diện cho quyền cần thiết và có kiểm tra tenant isolation. Mọi lỗi `permission denied` hoặc authentication phải được phân biệt, không tự mở quyền để “sửa”.

## 10. JWT signing key rotation: phát hành trước, dùng sau, thu hồi đúng hạn

Với JWT ký bất đối xứng, **private signing key** chỉ nằm ở issuer được bảo vệ; các verifier kiểm tra chữ ký bằng **public key** được phát hành qua kênh tin cậy như JWKS có xác minh nguồn. Public key không phải bí mật, nhưng **nguồn, ánh xạ `kid`, thuật toán và thời hạn** rất quan trọng.

### 10.1. Quy trình rotation không gián đoạn dự kiến

1. Tạo signing key pair mới trong HSM/KMS hoặc key store phù hợp; **không xuất private key** ra logs hay tệp không được bảo vệ.
2. Xuất bản **public key new** với `kid` duy nhất qua JWKS tin cậy, trong khi issuer **vẫn ký bằng old**.
3. Chờ verifier refresh theo cache policy, chủ động làm ấm cache hoặc xác minh coverage các verifier (kể cả ứng dụng mobile hoặc đối tác nếu là bên kiểm tra).
4. Chuyển issuer ký token **mới** bằng private key new, với thuật toán được định nghĩa cố định.
5. Tiếp tục công bố **public key old** đủ cho token cũ hợp lệ hết hạn, cân nhắc clock skew, cache và chính sách session/revocation.
6. Khi đã hết thời hạn được phê duyệt và không còn trường hợp hợp lệ phụ thuộc old, bỏ old khỏi tập accepted keys, thu hồi/hủy private key theo policy; kiểm thử old token bị từ chối theo điều kiện tương ứng.

**Lưu ý:** Nếu JWT old còn sống 30 phút nhưng verifier chỉ refresh JWKS mỗi 60 phút, việc ký bằng new ngay sau khi phát hành JWKS sẽ gây lỗi xác minh. Phải tính **thời gian phân phối tối đa**, không chỉ thời gian sống token.

### 10.2. Chống key-confusion khi dual verification

Verifier không được:

- Tin thuật toán `alg` trong token rồi tự chọn chế độ yếu hoặc `none`.
- Tải một `jku`/`x5u` tùy ý do token điều khiển mà không có chính sách nguồn tin cậy.
- Chọn key theo `kid` mà không xác minh issuer/audience, key type, intended use và algorithm allowlist.
- Chấp nhận chữ ký sai chỉ vì key new chưa có trong cache.
- Cho phép một token ký bằng key thuộc môi trường khác hoặc tenant khác vượt đúng scope.

**Rotation có hai public keys không đồng nghĩa verifier có thể tin bất kỳ key nào tìm được.** Tập key hợp lệ phải gắn với issuer và trust configuration đã phê duyệt.

### 10.3. Khi old private key bị lộ

Trong tình huống này không nên giữ old public key cho đến hết TTL chỉ để giảm lỗi, vì attacker có thể ký token giả. Cần theo quy trình emergency: giảm/khóa quyền, chặn old key hoặc issuer/session liên quan, làm mới token, giám sát và chấp nhận có thể phải buộc đăng nhập lại. Mức ảnh hưởng tùy mô hình threat và khả năng thu hồi.

## 11. TLS certificate rotation và các kết nối đang tồn tại

Certificate rotation có hai phần độc lập:

1. Đưa key/certificate chain mới được chấp nhận vào TLS endpoint.
2. Bảo đảm client tin chain/CA phù hợp và các kết nối mới bắt tay thành công.

Nếu chỉ thay file trên disk mà listener không reload, service có thể tiếp tục trình cert cũ cho đến restart. Nếu reload listener không an toàn, có thể gián đoạn handshake mới.

### 11.1. Checklist TLS

- Tạo key/cert theo tên miền hoặc workload identity cần thiết, đúng SAN/EKU và trust chain.
- Kiểm tra hạn, chain, private key matching, quyền file/secret, thuật toán theo policy và cấu hình SNI.
- Triển khai tới các instance, **kiểm chứng handshake mới** trước khi đổi traffic.
- Với service mesh/mTLS, xác định rotation của **leaf certificate** khác rotation của **root/trust anchor**; thay CA thường cần overlap trust bundle theo trình tự phù hợp.
- Không ép đóng tất cả active TLS connections nếu không cần; kiểm tra long-lived gRPC/WebSocket và chính sách drain.
- Quan sát handshake failures, certificate expiry và số endpoints còn trình cert cũ.
- Sau cutover, gỡ cert/key cũ khỏi các endpoint; điều tra nơi lưu bản sao và backdoor cấu hình.

### 11.2. Phân biệt rotation leaf và trust anchor

Thay leaf certificate có thể không yêu cầu client đổi trust store nếu chain vẫn được tin. **Thay CA root** có thể ảnh hưởng toàn bộ workloads: thường phải phân phối **trust bundle chấp nhận old+new root** trước, sau đó đổi issuance sang new, rồi loại old khi mọi certificate hợp lệ và consumer đã chuyển. Không xử lý root CA giống việc thay một file secret của ứng dụng.

## 12. Webhook HMAC secret rotation: đồng bộ với đối tác

Webhook dùng secret đối xứng thường có một bên ký và một bên xác minh. Nếu provider bắt đầu ký bằng new trước khi bên nhận biết new, webhook hợp lệ sẽ bị từ chối; nếu bên nhận xóa old quá sớm, các event cũ được retry có thể bị mất.

### 12.1. Trình tự an toàn

1. Xác minh provider hỗ trợ **dual-secret overlap**, secret identifier hoặc cơ chế chuyển đổi theo lịch không; không tự giả định.
2. Phân phối new vào verifier trước khi provider bắt đầu dùng new.
3. Verifier giữ tập secret được phê duyệt cho **đúng provider, endpoint, tenant và khoảng hiệu lực**.
4. Provider chuyển ký bằng new; quan sát validation success theo key version hoặc metadata không nhạy cảm.
5. Giữ old trong **grace window hữu hạn** đủ cho retry/event còn tồn theo contract.
6. Thu hồi old ở nơi provider quản lý và ở verifier; negative test xác nhận event ký bằng old bị từ chối sau window.

**Không log raw signature hay secret**; nếu cần audit, ghi event ID, provider, result, key version identifier và correlation ID đã giảm nhạy cảm.

### 12.2. Verify raw bytes đúng hợp đồng

Nếu provider ký HMAC trên **raw HTTP body**, verifier phải xác minh trên chính bytes tương ứng, không parse/serialize JSON rồi kiểm tra ký. Cần áp dụng scheme, header, timestamp, event ID, key selection và timing-safe comparison theo tài liệu provider. Trong mọi trường hợp, **HMAC hợp lệ không có nghĩa business event hợp lệ**: vẫn phải kiểm tra amount, merchant, tenant, refund/payment reference, replay và state transition.

Nếu provider không hỗ trợ overlap, có thể cần endpoint/verifier versioning hoặc phối hợp thời điểm switch trong giới hạn cụ thể, nhưng không thể mặc định cam kết zero downtime. Các webhook chưa xử lý phải có cơ chế retry/reconciliation an toàn.

## 13. KMS encryption key rotation: không làm dữ liệu cũ không thể đọc

Encryption key rotation khác với credential authentication: dữ liệu đã mã hóa có thể cần **key cũ để giải mã lâu dài**, ngay cả khi mọi write mới đều dùng key mới.

### 13.1. Envelope encryption và key version

Một mô hình thường gặp:

- **Data Encryption Key (DEK)** mã hóa plaintext.
- **Key Encryption Key (KEK)** do KMS quản lý, dùng để wrap/unwrap DEK.
- Ciphertext metadata tham chiếu **key ID/version/algorithm** đủ để giải mã đúng.

Rotation KEK có thể là **rewrap DEK** bằng phiên bản KEK mới, không nhất thiết mã hóa lại toàn bộ dữ liệu bằng DEK mới. Đổi DEK lại có thể yêu cầu **reencrypt** dữ liệu, phụ thuộc yêu cầu và thuật toán. Đây là hai thao tác khác nhau và phải được thiết kế theo dịch vụ KMS thực tế.

```mermaid
flowchart LR
  P["Plaintext record"] --> DEK["Encrypt with DEK"]
  DEK --> CT["Ciphertext + metadata"]
  OLD["Old KEK"] --> WD["Wrapped DEK old"]
  NEW["New KEK"] --> WN["Wrapped DEK new"]
  WD -->|Verified unwrap + rewrap| WN
  CT --> READ["Read path resolves referenced key version"]
  WN --> READ
```

### 13.2. Đường chuyển đổi dữ liệu

1. Kiểm kê nơi lưu ciphertext và metadata phiên bản, backup, snapshot, long-lived data, replicated data.
2. Tạo key version mới đúng scope và quyền; kiểm tra encrypt/decrypt trên dữ liệu giả.
3. Chuyển **write mới** sang key mới; **read** tiếp tục được giải mã bằng đúng key version được tham chiếu.
4. Rewrap/reencrypt dữ liệu cũ khi cần theo batch có checkpoint, integrity verification, retry/idempotency và giới hạn tải.
5. Theo dõi số bản ghi phụ thuộc old, backup/archival và đường restore; kiểm tra dữ liệu đại diện qua read path thật.
6. Chỉ disable/destroy old khi bảo đảm mọi dữ liệu cần thiết còn giải mã được, theo retention/compliance và chính sách khôi phục.

**Cảnh báo nghiêm trọng:** Xóa khóa mã hóa cũ quá sớm có thể gây mất dữ liệu vĩnh viễn. “Đổi được key hiện tại” không đủ; phải chứng minh **restore từ backup** vẫn hoạt động. Với key nghi bị lộ, cần đánh giá phạm vi lộ của ciphertext, phân quyền, reencrypt và thu hồi phù hợp chứ không tự xóa key mà chưa có kế hoạch.

## 14. Caching, propagation delay và thời gian overlap

Giai đoạn overlap phải được tính từ hành vi runtime, không chọn cảm tính “đợi 5 phút”.

### 14.1. Các yếu tố cần xét

- Secret refresh interval của ứng dụng/sidecar.
- Thời gian rollout tối đa tới mọi instance/region và khả năng instance offline quay lại.
- SDK/DB connection pool lifetime; background job/transaction thời gian dài.
- JWT access token TTL, JWKS cache TTL, clock skew và khoảng chấp nhận session.
- Webhook retry age, queue visibility timeout, DLQ/replay policy.
- Propagation của provider IAM/secret revoke, certificate cache và trust store.
- SLO, downtime budget, các tình huống được phép chặn để bảo vệ security.

Với **planned rotation**, grace window ít nhất phải phù hợp với những phụ thuộc hợp lệ còn chấp nhận phiên bản cũ theo mô hình, đồng thời có **upper bound** được phê duyệt. Không nên chỉ cộng các TTL máy móc: một số thời gian chạy song song, một số nối tiếp, và có consumer offline.

### 14.2. Ví dụ tính thời hạn cho signing key

Giả sử **chỉ để minh họa**:

- Verifier được cấu hình refresh JWKS chậm nhất sau 10 phút.
- Token mới có TTL 20 phút.
- Clock skew tối đa theo policy là 2 phút.
- Thời gian rollout/canary ký bằng new mất 15 phút.

Không ký bằng new cho đến khi **public key new đã được phân phối đủ** hoặc đã kiểm chứng các verifier sẽ tải key an toàn khi gặp `kid` chưa biết. Sau khi dừng ký bằng old, giữ old verification key ít nhất theo **thời điểm token old cuối cùng có thể còn hợp lệ** (bao gồm skew theo hợp đồng), không phải chỉ sau lúc rollout hoàn tất.

Nếu một verifier không tuân refresh contract hoặc bị offline quá hạn, cần xử lý theo chính sách: từ chối token mới an toàn, không fallback bỏ signature. **Số liệu TTL ở ví dụ không phải cấu hình khuyến nghị mặc định.**

## 15. Secret manager không phải nguồn tin cậy duy nhất

Secret manager giúp versioning, ACL, audit và rotation, nhưng chính nó có thể lỗi hoặc bị cấu hình sai. Một hệ thống an toàn cần phân biệt:

1. **Mất kết nối tạm:** Workload có credential đang hợp lệ có thể tiếp tục trong khoảng lease/TTL cho phép; yêu cầu mới cần secret ngoài phạm vi không được tự cho phép.
2. **Bản phát hành sai:** Secret version mới có sai merchant/environment/scope; phải phát hiện qua probe, canary và identity binding.
3. **Quyền truy cập bị mở:** Workload không có nhu cầu có thể đọc mọi version; cần IAM policy và negative tests.
4. **Đường phân phối lộ dữ liệu:** Secret bị đưa vào CI logs, file cấu hình world-readable, container image hoặc telemetry.
5. **Phụ thuộc vòng:** Workload cần DB credential để khởi tạo, nhưng lookup secret lại yêu cầu một dịch vụ dùng chính DB ấy.

### 15.1. Nguyên tắc thiết kế phân phối

- Xác thực workload/tenant/environment trước khi cấp secret.
- Dùng **version immutable ID** cho chuẩn bị và kiểm chứng; chỉ đổi alias `current` khi có bằng chứng.
- Phân biệt khả năng **read secret** và **manage/rotate/revoke secret**; phân nhiệm khi mức rủi ro yêu cầu.
- Giới hạn secret trong bộ nhớ/runtime và đường mạng; tránh xuất private key khi có KMS/HSM operation phù hợp.
- Không copy secret từ production sang staging để “kiểm tra độ tương thích”.
- Dùng startup readiness, refresh failure telemetry và cơ chế shutdown/drain an toàn.
- Định nghĩa emergency mode nếu secret manager không sẵn sàng; **không có default/admin secret hard-coded** để vượt kiểm soát.

## 16. Triển khai nhiều vùng và nhiều phiên bản mà vẫn giữ invariant

**Multi-AZ/multi-region** giúp phân tán traffic nhưng tăng complexity: một vùng có thể nhận new trong khi vùng khác còn old; policy, secret manager và KMS có thể có replication lag hoặc namespace khác nhau.

### 16.1. Bảng trạng thái phân phối

| Vùng/nhóm | Secret new có thể đọc? | Probe đúng scope? | Tạo request mới bằng | Tiến độ |
| --- | --- | --- | --- | --- |
| Region A canary | Có | PASS | New | Đang canary |
| Region A stable | Có | PASS | Old → new theo rollout | Đang chuyển |
| Region B stable | Có | PASS | Old | Chưa chuyển |
| Batch workers | Có | PASS | Old → new theo job boundary | Chờ drain |
| Disaster recovery standby | Chưa xác minh | Chưa test | Không dùng để failover | **BLOCK cutover** |

Giá trị minh họa này cho thấy **chỉ nhìn production active không đủ**. Nếu standby chưa có credential mới nhưng old đã revoke, một failover lúc incident sẽ tạo downtime.

### 16.2. Canaries phải kiểm tra cả bảo mật

Không chỉ `healthz = 200`. Canary cần:

- Một operation hợp lệ được xác thực bằng new và đúng scope.
- Một operation **vượt quyền** bị từ chối; ví dụ merchant khác, tenant khác hoặc API không được cấp.
- Retry/idempotency không tạo side effect trùng.
- Không log secret hoặc trả chi tiết nhạy cảm khi error.
- Latency và error rate ổn định; không tạo retry storm.

Điều này biến rotation thành **thay đổi kiến trúc có bằng chứng**, không chỉ thao tác của quản trị viên secret manager.

## 17. Test plan: chứng minh zero-downtime và fail securely

Mọi test nên chạy trước ở staging với credential và provider sandbox. Nếu được phê duyệt chạy kiểm chứng production, phải có giới hạn blast radius, không dùng dữ liệu thật để mô phỏng hành vi phá hoại, có owner và điều kiện dừng.

### 17.1. Positive và compatibility tests

| Test | Cách chạy | PASS khi |
| --- | --- | --- |
| Old-only baseline | Gửi workload test với old trước rotation | Đáp ứng baseline được duyệt, không lỗi auth bất thường |
| New credential probe | Dùng new với quyền tối thiểu | Auth thành công cho operation hợp lệ, scope đúng |
| Mixed replicas | Một phần worker dùng old, phần còn lại new | Giao dịch hợp lệ tiếp tục, không vượt ngân sách lỗi |
| Rolling restarts | Khởi động lại instance có traffic | Readiness/drain bảo đảm đường yêu cầu hợp lệ còn đủ capacity |
| DB pool renewal | Tạo connection mới qua green principal | Query/transaction đúng scope, không RLS bypass |
| JWKS pre-publish | Verifier nhận cả old/new public keys | Token được ký đúng key và kiểm tra issuer/alg/audience |
| Webhook overlap | Provider giả ký theo old/new trong window | Chấp nhận đúng event được ký hợp lệ, xử lý idempotent |
| TLS reload | Bắt tay TLS mới trong rollout | SAN/chain/workload identity đúng, không handshake lỗi vượt SLO |
| KMS rewrap | Rewrap bản ghi test và thử restore | Đọc được trước/sau, metadata key version đúng |
| Standby failover | Switch sang DR replica đã chuẩn bị | Không thiếu secret, giữ tenant/policy và RTO mục tiêu |

### 17.2. Negative security tests

| Tình huống | Kỳ vọng |
| --- | --- |
| Workload không được cấp quyền đọc new | Secret manager từ chối, không rò raw value |
| New key thiếu scope cho merchant khác | Provider/IAM từ chối, rollout bị dừng |
| Secret new lấy từ environment sai | Không được sử dụng ở production |
| Client tự chỉ định secret version trong header | Không làm server chọn arbitrary credential |
| Token JWT có `kid` lạ, alg không cho phép hoặc issuer sai | Verifier từ chối; không chọn key tùy ý |
| Webhook ký bằng secret sai hoặc thuộc tenant khác | Từ chối trước side effect |
| Old đã revoke, request ký/xác thực bằng old | Bị từ chối theo revocation contract |
| Old key bị lộ trong emergency scenario | Không được dùng “rollback” để tái cấp quyền |
| Secret manager timeout khi chưa có credential hợp lệ | Không fail-open hoặc dùng default admin credential |
| Metrics và error paths | Không xuất secret/token/private key ra log, trace, error body |

### 17.3. Fault injection và concurrency

| Lỗi mô phỏng | Kết quả chấp nhận |
| --- | --- |
| Mất secret manager giữa lúc refresh | Workload dùng cache **còn hiệu lực** nếu policy cho phép, nếu không dừng an toàn |
| Key new sai tenant/scope | Canary fail; không tự nới quyền |
| 10% replicas chưa nạp new | Không revoke old nếu các replica còn phục vụ traffic hợp lệ; rollout có cảnh báo |
| Revoke old trước khi connection pool drain | Lỗi được phát hiện; không auto switch sang admin credential |
| Provider timeout sau charge commit | Reconciliation đúng operation ID; không charge trùng |
| Worker crash ngay sau side effect | Redelivery idempotent và không mở rộng quyền |
| JWKS cache stale | Không ký bằng key chưa được phân phối nếu kế hoạch chưa đạt; verifier không fail-open |
| Webhook old signature tới sau grace | Từ chối theo policy và có reconciliation với provider nếu cần |
| KMS key old bị disable trong thử nghiệm khôi phục | Không phá dữ liệu thật; test phát hiện dependency backup/restore |
| Mất một region lúc rotation | Chỉ failover đến region có credential/policy đang hợp lệ |
| Deployment rollback phiên bản cũ | Phiên bản không hiểu new credential phải bị chặn hoặc có migration an toàn |

### 17.4. Property tests

```text
For every approved payment intent x and rotation generation g:
  authorized_effect(x, g) must preserve the same tenant,
  merchant, amount, recipient and idempotency identity.

For every credential version v and principal p:
  after v is revoked, p must not gain new authority by
  reusing v, falling back to v, or requesting another scope.

For every encrypted record r needed for recovery:
  before deactivating its referenced key, there must be
  a verified decryption/restore path under approved policy.
```

Các property cần kiểm tra trong **môi trường và phạm vi đã xác định**; một mock chỉ chứng minh logic test chứ chưa chứng minh propagation của provider, KMS hoặc cluster thật. Kết hợp contract tests, integration tests và đo vận hành để có bằng chứng đủ.

## 18. Telemetry: quan sát tiến độ mà không đo bằng secret thô

Rotation nên có tín hiệu theo **version ID không nhạy cảm**, workload group, environment và operation type; không cần lộ raw secret hoặc giá trị băm của secret vào metrics.

| Tín hiệu | Ý nghĩa | Ngưỡng/cách phản ứng cần xác định |
| --- | --- | --- |
| `credential_generation_active` | Bao nhiêu instance dùng new để tạo request? | Không revoke old khi coverage chưa đạt |
| `secret_refresh_success_total` | Refresh/hot-reload có thành công? | Cảnh báo khi error tăng, phân nhóm reason |
| `provider_auth_failures_total` | 401/403 sau switch | Stop rollout, kiểm tra scope/merchant |
| `db_new_connection_failures_total` | DB green principal kết nối được không? | Gating readiness và drain |
| `jwt_unknown_kid_total` | Verifier chưa có public key mới | Dừng switch issuer hoặc sửa distribution |
| `tls_handshake_failures_total` | Cert/chain sai hoặc listener chưa reload | Phát hiện failover/certificate issue |
| `webhook_signature_denied_total` | Callback lỗi khi provider chuyển key | Đo retry/DLQ, kiểm tra source/version |
| `old_credential_usage_after_switch` | Workload nào còn tạo request bằng old | Drain và xử lý ngoại lệ có owner |
| `rotation_phase_duration` | Giai đoạn nào kéo dài bất thường? | Deadlines và escalation |
| `payment_unknown_operations` | Timeout/async còn chờ reconcile | Đừng tự retry với intent mới |
| `kms_old_key_dependencies` | Còn bản ghi/backup cần old để decrypt | Không disable old encryption key |

### 18.1. Audit trail phải có tính giải trình

Ghi actor/operator, action, secret **reference/version ID**, phê duyệt, policy version, thời điểm transition, kết quả probe/revoke và evidence. Chỉ những vai trò có quyền phù hợp mới được xem audit. **Không ghi secret plaintext, raw provider key, password, token hoặc private key.**

Khi audit bắt buộc không ghi được, hành vi triển khai/revoke phải tuân chính sách tổ chức (ví dụ lưu sự kiện bền vững trong vùng có kiểm soát hoặc dừng thay đổi nhạy cảm). Không tạo một “rotation successful” chỉ bằng ghi log không bền vững.

### 18.2. Điều kiện dừng rollout

Cần thống nhất trước: một tỷ lệ auth failure, latency hoặc lỗi payment cụ thể; số canary ngoài quyền bị cấp phép; credential lộ ra logs; PDP/KMS không sẵn sàng; DR site chưa đủ điều kiện; có bất kỳ vi phạm tenant isolation, charge trùng hoặc thất bại decryption. Nếu phát hiện security invariant bị vi phạm, **dừng rollout và xử lý như sự cố**, không đánh đổi bằng tạm tắt xác thực.

## 19. Rollback và roll-forward: ranh giới an toàn

Rollback không chỉ là đổi nhãn `current` về old. Trong rotation, trạng thái ở provider, secret manager, ứng dụng, JWKS và connection pool có thể thay đổi không đồng thời.

### 19.1. Khi chưa revoke old

Nếu new fail do scope/config và old **không bị nghi lộ**, có thể dừng chuyển, giữ workload trên old theo chính sách đã duyệt, sửa new và thử lại. Cần xác minh:

- Old vẫn còn hợp lệ và có quyền không vượt phạm vi đã phê duyệt.
- Worker đã chuyển sang new có thể xử lý request đang chạy mà không đổi idempotency key.
- Không có data schema/policy rollback mở lại lỗ hổng.
- Rotation vẫn có owner, thời hạn và kế hoạch hoàn tất; không bị bỏ dở với hai key tồn tại mãi mãi.

### 19.2. Khi đã revoke old hoặc nghi bị lộ

**Không được lặng lẽ bật lại credential cũ**. Phương án thường là **roll forward**: tạo version mới khác, phân phối và chuyển lại bằng quy trình kiểm soát, hoặc tạm dừng một chức năng nhạy cảm để bảo vệ hệ thống. Với JWT signing key bị lộ, có thể phải từ chối token old và xử lý lại session. Với DB credential lộ, cần đánh giá connection còn sống và quyền truy cập còn hiệu lực.

### 19.3. Runbook rollback phải đầy đủ

Runbook ghi rõ các trạng thái nguồn sự thật: provider key nào active, secret manager alias/version nào, nhóm nào dùng generation nào, token/webhook/queue nào vẫn hợp lệ, bằng chứng giao dịch đã commit và điều kiện có thể rollback. Một dòng “git revert deployment” không đủ để khôi phục an toàn.

## 20. Bài thực hành: rotation gây lỗi thanh toán theo từng vùng

### 20.1. Tình huống

Một đội vận hành chuẩn bị đổi **provider API key** và **webhook HMAC secret** cho hệ thống thanh toán của hai tenant Alpha/Beta, chạy ở hai vùng. Nhà cung cấp cho phép hai API key song song nhưng webhook chỉ có **một signing secret đang active**, với thời điểm chuyển key do provider áp dụng. Region A dùng secret manager mới, Region B nạp secret một lần lúc khởi động. Worker thanh toán có retry mặc định và có lúc tạo **idempotency key mới cho mỗi retry**. Signed webhooks có thể được provider thử gửi lại trong 48 giờ theo hợp đồng giả định. Runbook hiện tại:

1. Tạo API key mới.
2. Thay giá trị ở secret manager.
3. Xóa API key cũ ngay.
4. Đổi webhook secret ở dashboard provider.
5. Restart một nửa pods ở region A; region B để sau.
6. Nếu lỗi, bật `ignore_signature=true` cho webhook để tránh mất event.

**Yêu cầu phân tích:**

1. Chỉ ra ít nhất **sáu lỗi thiết kế** trong runbook.
2. Xác định trust boundary của provider API, webhook, secret manager và worker.
3. Thiết kế kế hoạch API key rotation có overlap và rollout ở cả hai vùng.
4. Với webhook chỉ có một secret active, làm sao tổ chức cutover và reconciliation? Có thể cam kết zero downtime tuyệt đối không?
5. Khi key cũ bị lộ, thay đổi quyết định gì so với planned rotation?
6. Viết positive, negative và fault tests phải PASS trước khi revoke.
7. Định nghĩa các metric và điều kiện dừng rollback/roll-forward.

### 20.2. Gợi ý phân tích

**Những lỗi chính:**

- Thu hồi API key cũ trước khi mọi worker/DR standby đã nạp và xác minh key mới.
- Region B không hot-reload nên tiếp tục gọi bằng old.
- Webhook có bước bỏ xác minh chữ ký (`ignore_signature=true`) gây nguy cơ event giả và thay đổi trạng thái payment trái phép.
- Không có kế hoạch dành cho webhook đang retry và event được ký bằng old.
- Retry đổi idempotency key dẫn đến nguy cơ charge trùng sau timeout.
- Không đo provider auth failures, webhook validation, unknown operations và rotation coverage.
- Không xét scope merchant/tenant và quyền của key mới; key hợp lệ có thể thuộc account sai.
- Không có runbook cho DR, active requests, queue backlog, audit/approval hoặc phương án stop rollout.

**Kế hoạch API key:** Tạo new đúng merchant/scope → cất version và kiểm tra IAM → phân phối cả hai vùng và standby → probe quyền bằng operation sandbox → canary → switch generation cho các request mới theo từng nhóm → drain/reconcile → xác minh không còn old usage → revoke old tại provider → negative test old → cleanup.

**Kế hoạch webhook:** Vì provider chỉ có một signing secret active, cần xác minh chính xác thời điểm và khả năng API cho secret trước/sau cutover. Chuẩn bị verifier có thể chọn **old hoặc new** trong một window đã duyệt nếu contract và cơ chế phát hành cho phép, chuyển secret với coordination, ghi nhận sự kiện ký old/new và sử dụng event IDs chống replay. Nếu webhook old bị retry sau khi old hết window, thực hiện reconciliation qua API provider có xác thực theo trạng thái nguồn sự thật; không bỏ xác minh chữ ký. Nếu provider không cho biết khi nào key có hiệu lực, không có hỗ trợ dual verifier hoặc có consumer không thể cập nhật kịp, **không được hứa zero downtime tuyệt đối**; cần kế hoạch an toàn có thể làm trễ xử lý callback và đảm bảo trạng thái thanh toán được đối soát.

**Nếu suspected compromise:** Có thể cần ngừng chấp nhận old ngay và tăng mức cô lập, dù làm gián đoạn một số yêu cầu. Quyết định này phải theo incident response, không đổi sang một secret fallback rộng không kiểm soát.

### 20.3. Ma trận kiểm thử bàn giao

| Test | Thao tác | Kết quả PASS |
| --- | --- | --- |
| API key new cho Alpha | Probe đúng merchant Alpha | Request tối thiểu thành công, không charge thật |
| API key new ngoài scope | Thử operation/merchant không có grant | Từ chối, không cấp thêm quyền |
| Region B còn cấu hình old | Canary/rollout qua region B | Phát hiện và chặn revoke old trước thời hạn |
| Worker crash sau provider commit | Redeliver cùng intent | Không charge trùng, reconciliation đúng |
| Webhook signed new | Gửi event mẫu với key mới | Verifier xác thực đúng và xử lý đúng tenant/payment |
| Webhook signed old trong grace | Gửi retry hợp lệ | Hành vi đúng window/contract, dedup |
| Webhook giả hoặc stale/replay | Sai chữ ký/sai reference | Không thay đổi payment state |
| Webhook response timeout | Provider gửi lại event | Không nhân đôi ledger entry |
| Secret manager lỗi | Worker refresh thất bại | Không dùng key không được xác minh hay fail-open |
| Provider old key revoked | Gọi thử read-only với old | Xác nhận bị từ chối sau revoke |
| Rollback service v1 | Service không biết new secret | Bị chặn hoặc có đường rollback an toàn |
| Region failover | Chuyển traffic sang standby | Dùng credential hợp lệ, đúng tenant/quyền và RTO |

**Bằng chứng bắt buộc:** version ID và grants (không kèm raw secret), kết quả probe, coverage từng vùng, log status/ledger có kiểm soát, kết quả webhook signature và dedup, số request old còn lại, xác nhận revoke từ provider, negative tests và runbook điều tra trạng thái `UNKNOWN`.

## 21. Checklist design review và release gate

Một kế hoạch rotation nên được hỏi kỹ trước khi thực hiện:

1. **Asset inventory:** Secrets/key/cert nào được đổi; còn ở app, sidecar, CI, worker, standby, backup và vendor nào?
2. **Owner:** Ai được phát hành, duyệt, phân phối và revoke; có tách quyền và audit không?
3. **Identity scope:** Credential new có đúng principal, environment, tenant, merchant và permission tối thiểu không?
4. **Provider semantics:** Bên xác thực hỗ trợ overlap/version, revoke, session/connection kill và propagation thế nào?
5. **Runtime loading:** Các workload đọc secret khi khởi động hay hot-reload? Có rolling restart/drain an toàn không?
6. **Generation switch:** Request mới dùng new; request cũ được drain/đối soát; không fallback vô hạn về old?
7. **Grace/TTL:** Đã tính token lifetime, JWKS cache, queue/retry, webhook age, clock skew và latency phân phối chưa?
8. **Crypto specifics:** JWT key, TLS leaf/root, HMAC và KMS KEK/DEK có quy trình riêng đúng semantics không?
9. **Data continuity:** Old encryption key còn cần để decrypt backup, snapshot và dữ liệu lâu đời không?
10. **Business invariants:** Payment/refund, idempotency, tenant isolation, merchant binding và trạng thái UNKNOWN được bảo vệ không?
11. **Secret hygiene:** Không lộ raw secret qua CI, env dumps, log, trace, ticket, metric và error message?
12. **Canary:** Có test positive **và negative** đúng scope/tenant trên phiên bản mới không?
13. **Coverage:** Mọi vùng, replica, long-running job, failover site và background worker có new sẵn sàng không?
14. **Telemetry:** Có đo old/new usage, auth errors, handshake, webhook signature, queue lag, unknown operations và KMS read dependencies?
15. **Fail securely:** Secret manager, provider, IdP, PDP lỗi có tạo đường auth bypass hay quyền admin mặc định không?
16. **Revoke:** Có điều kiện và bằng chứng rằng old không còn được chấp nhận sau thời điểm kết thúc không?
17. **Emergency:** Khi suspected compromise, có quy trình ngăn lạm dụng trước khi tối ưu availability không?
18. **Rollback:** Có phân biệt trước/sau revoke, chặn phục hồi old compromised và tương thích phiên bản cũ không?
19. **Recovery:** Có runbook, người thay thế, key backup/restore đúng quyền và diễn tập phù hợp không?
20. **Acceptance:** SLO, error budget, security invariants, test evidence, owner sign-off và phần chưa kiểm chứng có rõ ràng không?

Một **release gate minh họa**:

```text
ROTATION_CUTOVER_ALLOWED =
  new_credential_scoped_and_verified
  AND all_required_workloads_ready
  AND canary_positive_tests_pass
  AND canary_negative_tests_pass
  AND no_unreconciled_critical_side_effect
  AND rollback_or_roll_forward_path_approved

OLD_REVOCATION_ALLOWED =
  cutover_complete
  AND no_required_old_usage_remains
  AND grace_window_and_contract_satisfied
  AND recovery_dependencies_checked
  AND authorized_revoke_decision_recorded
```

Các điều kiện trên chỉ là khung đánh giá; với **emergency compromise**, quyết định revoke có thể cần thực hiện sớm hơn dù chưa đạt coverage và phải kèm chế độ bảo vệ/ứng phó sự cố. Không dùng gate planned rotation để trì hoãn vô hạn việc thu hồi secret đã lộ.

## 22. Tổng kết

**Rotation không downtime** là bài toán **phối hợp trạng thái trên nhiều trust boundary**: bên phát hành, nơi lưu, workload sử dụng, bên xác thực, dữ liệu cũ, kết nối đang hoạt động và công cụ giám sát. Thành công không được đo bằng “secret manager đã có version mới” mà bằng bằng chứng rằng **các request hợp lệ tiếp tục hoạt động trong mục tiêu khả dụng, các request trái quyền vẫn bị từ chối và credential cũ thật sự bị thu hồi đúng lúc**.

Hãy giữ các nguyên tắc thiết kế an toàn trong toàn bộ quy trình:

- **Đặc quyền tối thiểu:** Mỗi secret và workload chỉ có permission/tenant/environment scope cần thiết, kể cả credential chuyển tiếp.
- **Mặc định an toàn:** Không có secret hợp lệ, chữ ký đúng hoặc chính sách đáng tin thì không tự cấp quyền hay bỏ kiểm tra.
- **Phòng vệ chiều sâu:** Secret manager IAM, workload identity, data-plane permission, credential overlap có hạn, canary và negative tests bổ trợ nhau.
- **Giảm bề mặt tấn công:** Loại shared long-lived credentials, secret trong logs/images, fallback cũ vô hạn và quyền rotation không cần thiết.
- **Fail securely:** Nếu rollout thất bại, provider timeout, key bị lộ hoặc KMS không giải mã được, ưu tiên giữ invariant và đối soát; không đổi lấy uptime bằng cách nới quyền.

Câu hỏi cuối cho reviewer là: **“Từ lúc tạo secret mới tới lúc old bị vô hiệu, có thời điểm nào một request hợp lệ bị mất đường xác thực, một request trái phép được mở quyền, hoặc một dữ liệu cũ mất khả năng phục hồi không?”**. Một kế hoạch rotation đạt yêu cầu khi câu hỏi ấy được trả lời bằng **dependency map, policy, rollout có cổng kiểm soát, fault tests và bằng chứng revoke/restore**, không chỉ bằng một lịch thay mật khẩu.
