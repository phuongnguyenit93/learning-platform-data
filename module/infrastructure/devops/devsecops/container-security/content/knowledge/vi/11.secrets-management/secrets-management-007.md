# Xoay vòng, thu hồi và thay mới bí mật

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt quá trình build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, quản lý secrets, Pod/Kubernetes policies, giám sát runtime và ứng phó sự cố.  
> **Chương:** Quản lý bí mật.  
> **Trọng tâm:** Thiết kế và vận hành vòng đời **xoay vòng (rotation), thu hồi (revocation) và thay mới (replacement)** đối với mật khẩu, API token, khóa truy cập, khóa ký, chứng chỉ và danh tính workload; giữ tính sẵn sàng khi cập nhật có kế hoạch và giảm thời gian kẻ tấn công có thể sử dụng credential bị lộ.

## 1. Mở đầu: đổi secret không đồng nghĩa secret cũ đã hết tác dụng

Một API thanh toán trên Kubernetes dùng mật khẩu cơ sở dữ liệu. Đội vận hành phát hiện một phiên bản cấu hình cũ đã bị ghi nhầm vào CI log. Họ tạo mật khẩu mới, cập nhật Kubernetes Secret rồi thông báo hoàn tất.

Tuy nhiên, thực tế có thể là:

- Pod đang chạy nhận mật khẩu qua **environment variable**, nên giá trị trong process **không tự cập nhật**.
- Một số Pod khác đang mở connection pool bằng thông tin xác thực cũ.
- Database vẫn chấp nhận mật khẩu cũ trong khoảng thời gian không ai kiểm tra.
- Bản log và backup có chứa credential cũ vẫn còn nơi khác.
- Nếu kẻ tấn công đã lấy credential, đổi Kubernetes Secret không tự thu hồi phiên kết nối hoặc token bên ngoài.
- Hệ thống có hai cluster và một job định kỳ chưa được chuyển sang credential mới.

**Bài học cốt lõi:** Một cuộc rotation chỉ thành công khi **consumer mới nhận và sử dụng được credential mới, credential cũ bị vô hiệu hóa theo mục tiêu bảo mật, và có bằng chứng xác minh trạng thái ở hệ thống đích**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bí mật, phiên bản bí mật, consumer, nguồn sự thật, issuer và hệ thống đích.
2. Phân biệt rotation có kế hoạch, thu hồi khẩn cấp, cấp thay thế và làm mới credential ngắn hạn.
3. Thiết kế quy trình `prepare → distribute → switch → verify → revoke → cleanup` có rollback có điều kiện.
4. Xác định phương án cập nhật riêng cho database password, API key, OAuth token, TLS/mTLS certificate, SSH key, JWT signing key, cloud credential và registry token.
5. Giải thích giới hạn của Kubernetes Secret: Base64 không mã hóa; cập nhật Secret không tự làm mới biến môi trường; projected volume có độ trễ đồng bộ.
6. Dùng cách cấp secret có kiểm soát trong Kubernetes, secret manager và CI mà không đưa bí mật vào image, Git hoặc logs.
7. Chọn TTL, overlap window, deadline, độ trễ đồng bộ, ngưỡng lỗi và phương án rollback.
8. Hiểu những điều cần làm **khác nhau** giữa rotation thường kỳ và khi nghi credential bị lộ.
9. Kiểm thử, giám sát và thu thập audit evidence đủ để xác minh việc thu hồi.
10. Thực hành kế hoạch rotation giả lập và playbook ứng phó sự cố không sử dụng secret thật.

## 2. Các thuật ngữ không nên dùng thay thế cho nhau

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Secret** | Giá trị nhạy cảm cho phép xác thực, giải mã hoặc ký | Database password, API token, private key |
| **Credential** | Bằng chứng/đối tượng xác thực có thể chứa secret hoặc key pair | OAuth client credential, X.509 certificate + private key |
| **Secret version** | Một thế hệ cụ thể của secret có thể cùng tồn tại với thế hệ khác | `db-password-v17`, `db-password-v18` |
| **Rotation** | Cấp phiên bản mới và chuyển consumers theo quy trình | Đổi mật khẩu DB định kỳ |
| **Renewal/refresh** | Gia hạn/lấy credential mới theo lease/token flow | Refresh short-lived cloud session |
| **Revocation** | Làm credential không còn được phía xác thực chấp nhận | Disable API key cũ hoặc revoke DB user |
| **Replacement** | Đổi credential hoặc identity/issuer khi cần | Chuyển từ static access key sang workload identity |
| **Expiration/TTL** | Hết hạn sau thời gian, theo cơ chế phía verifier | Access token 15 phút |
| **Overlap window** | Khoảng thời gian hai phiên bản cùng được chấp nhận | API key A và B đồng thời có hiệu lực |
| **Cutover/switch** | Chuyển consumers sang credential mới | Đổi `activeVersion` hoặc rollout Pod |
| **Consumer** | Ứng dụng/job/agent dùng credential | Deployment, CronJob, CI runner |
| **Issuer/authority** | Thành phần cấp và kiểm soát credential | DB, IAM, secret manager, CA, IdP |
| **Source of truth** | Nơi quản lý phiên bản/owner/trạng thái chính thức | Vault, cloud secret manager, IAM inventory |

### 2.1. Ba hành động khác nhau

**Xoay vòng:** chuẩn bị một credential mới và chuyển sang dùng nó. Quá trình có thể cho phép credential cũ tồn tại ngắn hạn để tránh gián đoạn.

**Thu hồi:** làm credential cũ không thể xác thực thêm, lý tưởng tại **điểm xác minh cuối cùng**, không chỉ xóa một bản sao local.

**Thay mới:** có thể gồm thay key, tài khoản, secret provider hoặc toàn cơ chế xác thực. Ví dụ thay shared DB password bằng mỗi workload một DB identity có TTL.

Một thao tác `kubectl delete secret` chỉ xóa một đối tượng phân phối. Nó **không tự thu hồi** mật khẩu bên database hoặc API token do hệ thống bên ngoài cấp.

## 3. Threat model: cửa sổ lộ lọt và phạm vi ảnh hưởng

Secret có thể bị lộ qua:

- Dockerfile `ARG`/`ENV`, image layer, artifact hoặc build cache.
- Git repository, PR diff, log CI/CD và pipeline variables.
- Kubernetes Secret được đọc qua RBAC quá rộng hoặc gián tiếp qua quyền tạo Pod.
- Debug dumps, process environment, exception messages và application logs.
- Pod bị chiếm đọc mounted files hoặc credential trong memory.
- Node/host bị xâm nhập, backup/snapshot hoặc người quản trị có quyền rộng.
- Laptop, local `.env`, shell history và clipboard.
- Network exfiltration từ workload có egress ngoài nhu cầu.
- Credential bị chia sẻ giữa môi trường staging/production hoặc nhiều ứng dụng.

```mermaid
flowchart LR
    LEAK["Secret bị lộ"]
    USE["Kẻ tấn công sử dụng credential còn hiệu lực"]
    TARGET["Database / API / registry / cloud IAM"]
    ROTATE["Cấp secret mới"]
    SWITCH["Chuyển consumers"]
    REVOKE["Hệ thống đích từ chối secret cũ"]
    MON["Audit + phát hiện sử dụng trái phép"]
    LEAK --> USE --> TARGET
    LEAK --> ROTATE --> SWITCH --> REVOKE
    TARGET -. "Dấu vết truy cập" .-> MON
    REVOKE -. "Kiểm tra từ chối" .-> MON
```

**Thời gian phơi bày** là khoảng secret bị lộ và vẫn có khả năng sử dụng, chịu ảnh hưởng của độ trễ phát hiện, thời gian cấp mới, chuyển consumer và thời điểm revocation có hiệu lực. Rotation làm giảm thời gian một credential tĩnh tồn tại, nhưng **không chữa được gốc rễ rò rỉ** nếu pipeline tiếp tục ghi credential mới vào log.

### 3.1. Phạm vi ảnh hưởng khác nhau theo credential

| Credential | Quyền rủi ro | Điểm thu hồi thực tế |
|---|---|---|
| DB password | Đọc/ghi dữ liệu theo DB user và quyền | Database auth/user/password/session policy |
| Cloud access key | Gọi cloud API theo IAM policy | Cloud IAM/key status và session semantics |
| Registry token | Pull/push image, sửa artifact theo scope | Registry/IdP token revocation |
| Service-to-service API key | Gọi endpoint thuộc ứng dụng khác | API gateway/authorization service |
| JWT signing private key | Ký token có thể được verifier chấp nhận | Verifier JWKS/trust keys và token policy |
| TLS private key | Mạo danh endpoint hoặc client theo trust | Certificate trust/revocation, key replacement, network controls |
| SSH private key | Đăng nhập nếu public key/certificate còn được tin | `authorized_keys`, SSH CA/principal policy, host authorization |
| Kubernetes ServiceAccount token | Gọi Kubernetes API theo RBAC | Token validity, ServiceAccount/Pod binding, RBAC và API verifier |

**Không có một nút “revoke tất cả secrets”**. Mỗi issuer/verifier có trạng thái, cache và phiên kết nối riêng.

## 4. Vòng đời chuẩn: từ cấp phát đến loại bỏ an toàn

Một vòng đời có thể chia thành:

1. **Inventory và phân loại:** secret là gì, do ai cấp, dùng ở đâu, thuộc trust zone nào?
2. **Issue/generate:** tạo phiên bản mới bằng cơ chế mật mã/ngẫu nhiên phù hợp hoặc issuer được duyệt.
3. **Store:** lưu trong secret manager hoặc nguồn bảo vệ theo policy.
4. **Distribute:** cấp cho đúng consumer qua identity/access policy.
5. **Activate:** cập nhật ứng dụng, Pod, job hoặc phía verifier theo thứ tự an toàn.
6. **Verify:** chứng minh kết nối mới thành công với credential mới; logs không còn client dùng bản cũ.
7. **Revoke:** vô hiệu hóa credential cũ theo issuer.
8. **Cleanup:** xóa bản sao không cần, secrets cũ trong distribution, cache, logs và backups theo chính sách.
9. **Audit/review:** lưu bằng chứng, cập nhật inventory, ngưỡng cảnh báo và lịch kỳ sau.

```mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> NewIssued: generate / issue
    NewIssued --> Distributed: protect + deliver
    Distributed --> ActiveNew: switch consumers
    ActiveNew --> Verified: functionality + usage evidence
    Verified --> OldRevoked: revoke old at issuer
    OldRevoked --> Closed: cleanup + audit
    Closed --> [*]
    Distributed --> RolledBack: validation failed and old still safe
    ActiveNew --> RolledBack: safe rollback permitted
    RolledBack --> Planned: diagnose and retry
```

**Chú ý:** Sơ đồ rollback mô tả **rotation có kế hoạch khi credential cũ chưa bị lộ**. Với credential nghi đã bị compromise, việc khôi phục bản cũ có thể không an toàn; xem quy trình khẩn cấp riêng.

## 5. Inventory và quyền sở hữu là điều kiện tiên quyết

Không thể thay secret an toàn nếu không biết ai đang dùng nó.

### 5.1. Hồ sơ nên có

| Trường | Ví dụ |
|---|---|
| Secret ID | `payments/prod/db/reader` |
| Credential type | Database username/password |
| Issuer/verifier | PostgreSQL service |
| Owner | Payments platform team |
| Environment | Production, region A và B |
| Consumer | Deployment `payments-api`, CronJob `settlement` |
| Storage | Approved secret manager, version 18 |
| Delivery | CSI/projected file hoặc approved operator |
| Scope | Chỉ đọc schema được giao |
| TTL/rotation policy | Theo risk classification và issuer capability |
| Last/next rotation | Timestamps trong change system |
| Evidence | Change ID, auth logs, rollout status |
| Recovery | Staged credential mới hoặc break-glass có kiểm soát |

Không đưa **giá trị secret thật** vào inventory. Inventory nên lưu metadata, path/reference, owner, phiên bản và phạm vi quyền.

### 5.2. Tìm consumer gián tiếp

Ngoài Deployment chính có thể còn:

- CronJobs, batch jobs, one-off migrations.
- Sidecars, agents, admission webhooks.
- Build pipelines và release automation.
- Backup/restore agents, ETL và report workers.
- Cụm disaster recovery, staging dùng chung secret (nên tránh), các khu vực chưa chuyển đổi.
- Service mesh/ingress controller, registry mirroring và image pull.
- External SaaS integrations và third-party clients.

Một secret có thể “đã đổi” với API chính nhưng **chưa** với job chạy mỗi tuần. Cần kiểm tra khoảng thời gian đủ bao phủ chu kỳ hoạt động hoặc có inventory chủ động.

## 6. Phân loại rotation: theo lịch, theo sự kiện và khẩn cấp

### 6.1. Theo lịch/rủi ro

Rotation định kỳ hữu ích đối với static credentials có tuổi đời dài và mức ảnh hưởng cao. Lịch phụ thuộc:

- Khả năng tạo phiên bản song song.
- Giá trị/rủi ro dữ liệu và chính sách tổ chức.
- TTL hiện tại, exposure từ CI/log/backup.
- Chi phí vận hành/kiểm thử.
- Cơ chế phát hiện credential bị lạm dụng.

Không có một chu kỳ 30/60/90 ngày phù hợp với mọi secret. Với tokens ngắn hạn và workload identity, **tự hết hạn và cấp lại an toàn** thường hiệu quả hơn một quy trình đổi thủ công theo lịch.

### 6.2. Theo sự kiện

Rotation cần xảy ra khi:

- Nhân sự/service owner rời hệ thống.
- Access scopes hoặc trust boundary thay đổi.
- Credential được sao chép sang môi trường khác ngoài thiết kế.
- Publisher/CA/IdP hoặc signing process đổi key.
- Công nghệ mới hỗ trợ giảm quyền hoặc chuyển từ static sang dynamic secrets.
- Có release/upgrade thay thuật toán hoặc yêu cầu tuân thủ.

### 6.3. Khẩn cấp khi nghi lộ

Khi secret có thể bị đánh cắp, **độ ưu tiên là hạn khả năng sử dụng**, không chờ overlap êm đẹp. Có thể cần:

- Disable key/tài khoản cũ ngay nếu rủi ro cao.
- Chặn network/API tạm thời.
- Thay consumer bằng credential sạch và giảm quyền.
- Kết thúc hoặc cô lập session/connection còn sống nếu hệ thống hỗ trợ.
- Bảo toàn audit evidence và xác định nơi leak.
- Rotate cả các credential liên quan nếu kẻ tấn công có thể truy cập tiếp.

Mọi quyết định cân bằng availability và containment phải dựa trên incident severity, được ghi lại bởi incident commander/system owner.

## 7. Mô hình rotation ít gián đoạn: Expand → Switch → Verify → Revoke

Đây là mẫu phù hợp khi hệ thống đích **hỗ trợ nhiều credential đồng thời** hoặc có thể tạo identity song song.

```mermaid
flowchart TB
    OLD["Credential A đang dùng"]
    NEW["Issue credential B; hạn quyền ngang hoặc thấp hơn"]
    TEST["Kiểm tra B trong staging/canary"]
    PUBLISH["Phân phối B qua secret manager"]
    SWITCH["Reload/rollout tất cả consumers sang B"]
    OBSERVE["Theo dõi kết nối, errors, usage A/B"]
    REVOKE["Disable/revoke A ở verifier"]
    FINAL["Xác minh A bị từ chối; cleanup + audit"]
    OLD --> NEW --> TEST --> PUBLISH --> SWITCH --> OBSERVE --> REVOKE --> FINAL
```

### 7.1. Các bất biến cần giữ

- Chỉ issuer/secret manager được duyệt cấp credential B.
- Credential mới có scope ít nhất tương đương hoặc thấp hơn A, không nâng quyền vô lý.
- Consumers không nhận B qua image/commit/log.
- Mọi consumer đã chuyển và xác thực thành công trước khi thu hồi A theo lịch.
- Sau thu hồi phải kiểm tra **hệ thống đích thực sự từ chối A**, không chỉ secret source đổi.
- Nếu secret cũ bị lộ, không kéo dài overlap quá mức cần thiết.
- Audit lưu **ID/phiên bản** chứ không lưu plaintext.

### 7.2. Overlap window phải có giới hạn

Một công thức kế hoạch khái niệm:

\[
T_{\text{overlap}} \ge T_{\text{distribution}} + T_{\text{rollout}} + T_{\text{validation}} + T_{\text{buffer}}
\]

Các biến là giá trị đã đo của hệ thống, không phải hằng số chung:

- `T_distribution`: độ trễ secret manager/sync/cache.
- `T_rollout`: thời gian deploy và draining connections.
- `T_validation`: thời gian quan sát API, job, batch path.
- `T_buffer`: dự phòng cho retry hoặc region chậm.

Ở sự cố compromise, đội an ninh có thể chọn `T_overlap` rất ngắn hoặc bằng 0, chấp nhận gián đoạn có kiểm soát nếu cần để giảm nguy cơ tiếp tục sử dụng secret bị lộ.

### 7.3. Đặt thời hạn cuối

Không để A/B tồn tại cùng lúc vô thời hạn vì “chưa ai dám tắt A”. Mọi rotation có owner, cutover deadline, revocation deadline và escalation path nếu consumer không cập nhật.

## 8. Nếu hệ thống chỉ hỗ trợ một password tại một thời điểm?

Một số dịch vụ cho phép mỗi account chỉ có **một active password**. Đổi password ngay có thể khiến Pod dùng giá trị cũ mất kết nối mới.

Các lựa chọn:

1. **Tạo account thứ hai** với cùng quyền tối thiểu, rồi chuyển consumers sang account mới. Đây thường là phương án tốt nếu DB/application policy cho phép.
2. Dùng credential broker/proxy hỗ trợ xác thực/lease để giảm nhu cầu ứng dụng quản lý mật khẩu tĩnh.
3. Nếu không tạo được identity song song, thực hiện coordinated maintenance: tạm hạn traffic, đổi verifier và cập nhật consumers trong thời gian được phê duyệt.
4. Thiết kế ứng dụng tự lấy credential mới từ secret manager khi xác thực thất bại có kiểm soát, tránh retry storm.
5. Cân nhắc chuyển sang short-lived/dynamic credentials hoặc workload federation về dài hạn.

**Không giả định** có thể set hai mật khẩu cho một account database nếu engine/provider không hỗ trợ. Các ví dụ dual-user ở phần sau chỉ là một chiến lược có điều kiện.

### 8.1. Connection pooling làm rotation phức tạp

Một số DB connections đã xác thực có thể tiếp tục tồn tại dù password bị thay (phụ thuộc engine, server policy và session behavior). Vì thế:

- Kiểm tra **new connection auth** bằng credential mới.
- Test hoạt động với idle connection, reconnection và pool recycle.
- Đo số phiên A còn sống.
- Nếu sự cố compromise, đánh giá terminate sessions của identity A.
- Không coi “login mới thất bại với A” là bảo đảm phiên A cũ đã kết thúc.

## 9. Cơ chế quản lý secret: nơi phát hành, nơi phân phối, nơi kiểm tra

### 9.1. Ba thành phần không nhất thiết là một

| Vai trò | Ví dụ | Nhiệm vụ |
|---|---|---|
| **Issuer/authority** | DB, IAM, CA, API provider | Tạo, giới hạn, vô hiệu hóa credential |
| **Secret manager** | Vault/cloud secret manager | Lưu phiên bản, ACL, lease, audit |
| **Delivery mechanism** | Kubernetes Secret, CSI, SDK/agent | Đưa phiên bản đến workload |
| **Verifier** | DB/API gateway/TLS peer | Quyết định credential được chấp nhận không |
| **Consumer** | Process ứng dụng, Pod, job | Đọc/reload và sử dụng credential |

Một secret manager đánh dấu version `current` **không nhất thiết** khiến database user cũ bị vô hiệu hóa. Người điều phối rotation phải theo dõi cả issuer, distribution và verifier.

### 9.2. Dynamic secrets/leases

Một secret manager có thể cấp DB credential theo lease ngắn hạn hoặc STS/cloud credentials có thời hạn. Khi lease hết hạn/revoked, provider hoặc broker có thể thực hiện cleanup, tùy integration. Phải hiểu:

- Lease TTL và renewal.
- Max TTL và hành vi khi renewal fail.
- Revocation semantics, server sessions và eventual consistency.
- Retry/backoff, jitter và stale cache.
- Network partition và fail-closed/fail-open theo risk policy.

Dynamic secret giảm tuổi credential, nhưng vẫn cần ứng dụng tự kết nối lại và observability. Không đồng nhất **lease hết hạn** với việc mọi session cũ lập tức bị đóng.

## 10. Kỹ thuật tạo bí mật mới mà không rò rỉ

### 10.1. Ưu tiên issuer tạo hoặc secret manager phát hành

Các nền tảng như IAM/DB/CA/token provider có API tạo key/credential phù hợp. Với password/token ngẫu nhiên:

- Dùng CSPRNG hoặc generator được thư viện/nền tảng bảo mật khuyến nghị.
- Chọn entropy/độ dài theo yêu cầu issuer và risk classification.
- Không tự “random” từ timestamp, UUID dễ đoán hoặc thông tin người dùng.
- Không gửi secret vào tham số command line nếu tool có lựa chọn an toàn hơn.
- Không hiển thị secret trong CI console, audit report, Slack hoặc ticket.

### 10.2. Không copy credential giữa môi trường

Production/staging/dev cần identities và secrets riêng. Không dùng cùng registry token, DB password, TLS private key hay signing key chỉ để giảm số lượng phải quản lý.

### 10.3. Không tạo/rotate secret bên trong Docker image

Một `RUN` trong Dockerfile không phải thời điểm thích hợp để nhúng credential runtime. Nếu ghi secret vào layer rồi xóa ở layer sau, bytes có thể vẫn còn trong layer/cache. Build credentials chỉ nên được cấp tạm cho build step và không trở thành artifact.

### 10.4. Secret version ID khác secret value

Đặt tên và audit theo ID, ví dụ `db-key-v18` hoặc version UUID, nhưng **không dùng tên version làm mật khẩu**. Secret value do issuer/generator tạo; version metadata giúp chuyển đổi, giám sát và thu hồi.

## 11. Kubernetes Secret: công cụ phân phối, không phải nơi thu hồi quyền từ xa

Kubernetes Secret có thể lưu credential trong API resource; container đọc qua:

- Environment variables từ `secretKeyRef`/`envFrom`.
- Volume được mount từ Secret.
- Projected volumes hoặc CSI driver do nền tảng cung cấp.
- Một operator/external secret controller đồng bộ từ secret manager, tùy tổ chức.

**Quan trọng:** Trường `data` trong YAML Kubernetes thường dùng Base64 để biểu diễn bytes, **không phải mã hóa**. Bảo vệ cần RBAC tối thiểu, encryption at rest trong control plane/etcd theo cấu hình cụm, transport TLS, audit và giới hạn các workload có thể nhận secrets.

### 11.1. Đường truy cập gián tiếp

Một người không được quyền `get secrets` nhưng có quyền tạo hoặc sửa Pod trong namespace chứa Secret có thể có khả năng tạo workload để đọc/mount Secret theo điều kiện admission và RBAC. Vì vậy phải xem cả quyền `pods/create`, `deployments/update`, service accounts và admission policy; không chỉ review role `secrets/get`.

### 11.2. Tên và version

Một Secret như `payments-db-credentials` có thể chứa current value. Nếu muốn blue/green hoặc tham chiếu rõ phiên bản, có thể tạo objects riêng như `payments-db-v17` và `payments-db-v18` rồi chuyển Deployment references. Cách chọn phụ thuộc controller/rollout policy và không được để old Secret tồn tại không hạn.

### 11.3. Cập nhật Secret không giống restart Pod

- Environment variables được đặt khi container start và **không tự thay đổi** khi Kubernetes Secret object được update.
- Secret volume thông thường có thể được kubelet cập nhật **sau một độ trễ đồng bộ**, phụ thuộc watch/cache/sync và runtime.
- Một Secret được mount qua `subPath` **không nhận cập nhật tự động** theo cơ chế Secret volume thông thường.
- Ứng dụng giữ file descriptor tới một inode cũ hoặc chỉ đọc file khi khởi động có thể vẫn dùng bản cũ dù volume đổi.
- CSI/external secret drivers có semantics, caching và refresh interval riêng; cần đọc cấu hình hiện hành và test.

Vì vậy, **sự kiện Secret object updated không phải bằng chứng consumer đã chuyển credential**.

## 12. Ví dụ Kubernetes: ứng dụng nhận secret qua environment variable

Manifest minh họa:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-db-credentials-v18
  namespace: demo-security
type: Opaque
stringData:
  username: demo_reader_b
  password: PLACEHOLDER_ONLY_NOT_A_REAL_PASSWORD
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-api
  namespace: demo-security
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-api
  template:
    metadata:
      labels:
        app: demo-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/team/demo-api@sha256:<approved-digest>
          env:
            - name: DB_USER
              valueFrom:
                secretKeyRef:
                  name: demo-db-credentials-v18
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: demo-db-credentials-v18
                  key: password
```

**Chỉ là minh họa, không apply nguyên xi:** namespace, image digest và demo database phải có; giá trị `PLACEHOLDER_ONLY_NOT_A_REAL_PASSWORD` không phải credential. Không commit Secret thật có `stringData` vào Git. Đối với production, Secret thường được đồng bộ qua controller/secret manager được phê duyệt thay vì viết plaintext vào YAML.

### 12.1. Cách chuyển từ phiên bản v17 sang v18

1. Issue credential B ở DB và xác nhận quyền.
2. Cấp `demo-db-credentials-v18` qua cơ chế quản lý có kiểm soát.
3. Thay secret reference trong **Pod template** từ v17 sang v18.
4. Kubernetes tạo Pod mới qua rollout strategy; Pod cũ vẫn có env v17 cho tới khi kết thúc.
5. Test các Pod mới đăng nhập với B, readiness, requests, background jobs.
6. Sau khi không còn consumer A và chính sách overlap cho phép, revoke A tại DB.
7. Xác minh DB từ chối A, đánh giá sessions cũ, xóa object v17 theo chính sách.
8. Ghi change ID, image digest, Deployment revision và audit.

### 12.2. Nếu chỉ thay data của Secret cùng tên?

Nếu Deployment vẫn dùng tên Secret cố định, việc update nội dung không tự tạo Pod mới để refresh env. Cần rollout/restart **theo quy trình được phép**, hoặc cơ chế controller tạo thay đổi Pod template khi secret version đổi. Không giả định mọi cluster dùng automatic secret reloader.

### 12.3. Cách tránh restart toàn bộ không có kiểm soát

Dùng rolling strategy, readiness probes, PodDisruptionBudget theo nhu cầu, canary và quan sát tỷ lệ kết nối DB. Kiểm tra ứng dụng có thể chạy đồng thời với hai credentials trong overlap. Việc restart hàng loạt Pod có thể gây outage nếu DB connection limits hoặc startup behavior không được tính.

## 13. Kubernetes Secret volume: file đổi không có nghĩa ứng dụng tự reload

Khi mount Secret vào volume (không phải `subPath`), kubelet thường cập nhật nội dung Secret theo cơ chế đồng bộ/atomic writer, với độ trễ có thể có. Ứng dụng phải **đọc lại** để dùng giá trị mới.

Ví dụ Pod fragment:

```yaml
spec:
  containers:
    - name: api
      image: registry.example.invalid/team/demo-api@sha256:<approved-digest>
      volumeMounts:
        - name: db-creds
          mountPath: /var/run/app-secrets
          readOnly: true
  volumes:
    - name: db-creds
      secret:
        secretName: demo-db-credentials-v18
        defaultMode: 0400
```

**Lưu ý YAML và quyền file:** `defaultMode: 0400` trong YAML có thể bị cách biểu diễn/parse số bát phân ảnh hưởng theo công cụ; trong JSON thường phải dùng số thập phân tương ứng. Ngoài ra file mode `0400` cùng owner/root có thể khiến container non-root **không đọc được** nếu không có cơ chế ownership/group/CSI phù hợp. Không copy snippet này vào production nếu chưa test thực tế UID/GID, `fsGroup`, provider semantics và admission policy. Mode phải đủ đọc cho process đích nhưng không mở rộng hơn cần.

### 13.1. Một số chiến lược reload

- Ứng dụng watch path và **mở lại file theo tên đường dẫn**, không bám mãi vào file descriptor cũ.
- Reload config/credential qua signal hoặc endpoint quản trị giới hạn quyền.
- Sidecar/agent phản hồi event và yêu cầu app reload theo API nội bộ có auth.
- Rolling Pod restart với file version mới.
- SDK/agent lấy secret trực tiếp từ manager theo TTL với cache ngắn hạn và retry an toàn.

### 13.2. Failure modes thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| Secret object đổi nhưng env vẫn cũ | Env chụp giá trị lúc process start | Rollout hoặc thay delivery mechanism |
| Volume thấy bản mới, app vẫn auth cũ | App chỉ đọc lúc startup hoặc giữ file descriptor | Implement reload/reopen hoặc restart |
| Mount qua `subPath` không cập nhật | Cơ chế mount không phản ánh cập nhật như Secret volume thông thường | Tránh `subPath` cho secret cần refresh |
| Non-root không đọc được file | Owner/mode/group không phù hợp | Thiết kế file permissions/CSI/UID phù hợp |
| Một số Pod nhận mới chậm | Kubelet sync, controller cache, node lag | Đo propagation, monitor version theo Pod |
| CSI secret chậm | Provider poll/rotation interval hoặc auth lỗi | Kiểm CSI provider status, cache/lease |
| Secret hết hạn khi service manager lỗi | App không retry hoặc lease không được renew | Backoff, prefetch, health alerts, fail policy |

### 13.3. Không lưu các phiên bản cũ trên volume vô hạn

Nếu nhiều version cùng được mount trong một thư mục, mỗi consumer có thể vô tình tiếp tục đọc nhầm. Thiết kế đường tham chiếu rõ active version và có thời hạn cleanup; không xóa bản cũ quá sớm nếu workload còn phụ thuộc và chưa có rollback hợp lệ.

## 14. CSI drivers, External Secrets và secret manager

Khi Secret gốc nằm ngoài cluster, có thể dùng:

- CSI Secret Store driver/provider cho file mount theo cấu hình.
- External Secret controller đồng bộ từ secret manager thành Kubernetes Secret.
- Agent/sidecar lấy và giữ credential in-memory/file theo thời hạn.
- Ứng dụng dùng SDK trực tiếp với workload identity.

Mỗi cơ chế có **hai vòng đời** phải quan sát: phiên bản ở source và phiên bản tới Pod.

```mermaid
flowchart LR
    ISSUER["DB/IAM/CA issuer"]
    MANAGER["External secret manager"]
    SYNC["CSI / external-secret controller / agent"]
    K8S["Kubernetes Secret hoặc projected file"]
    APP["Ứng dụng reload/reconnect"]
    VERIFY["Verifier chấp nhận credential mới"]
    AUDIT["Audit + version health"]
    ISSUER --> MANAGER --> SYNC --> K8S --> APP --> VERIFY
    MANAGER -. "Version" .-> AUDIT
    SYNC -. "Sync status" .-> AUDIT
    APP -. "Active version signal" .-> AUDIT
```

### 14.1. Đừng giả định driver luôn xoay vòng tự động

Tính năng auto-rotation, refresh polling, sync Secret object và cách báo lỗi khác nhau theo CSI driver/provider/phiên bản. Một số đường yêu cầu tùy chọn riêng hoặc restart workload. Cần đo time-to-propagate trong staging, theo dõi controller errors và kiểm tra app reload.

### 14.2. Kiểm soát IAM và namespace

Quyền đọc secret nên được gắn với workload identity/ServiceAccount và đường secret cụ thể, không phải secret manager wildcard toàn tổ chức. RBAC của controller, CSI provider, cloud IAM, node permissions và admission policy đều cần review.

### 14.3. Sự cố secret manager không khả dụng

Nếu app cần refresh nhưng manager outage:

- Short-lived credential có thể hết hạn và làm service không truy cập được upstream.
- Cache có thể cho phép dùng secret hiện hành ngắn hạn, nhưng không thể vượt giới hạn TTL của verifier.
- Retry có backoff+jitter để tránh thundering herd.
- Alert trước expiry và khi refresh error.
- Có runbook/fail policy theo độ nhạy; không mở quyền truy cập rộng hoặc giữ credential nghi lộ vô thời hạn để duy trì availability.

## 15. Cơ sở dữ liệu: dual-user rotation có kiểm soát

Ví dụ một API cần quyền đọc một tập bảng. Cơ sở dữ liệu cho phép tạo hai users với cùng phạm vi quyền tối thiểu. Thay vì đổi password cùng user, tạo user mới để có overlap.

```mermaid
sequenceDiagram
    participant Ops as Rotation controller/Operator
    participant DB as Database
    participant SM as Secret Manager
    participant App as API Pods/Jobs
    Ops->>DB: Tạo identity B (least privilege)
    Ops->>SM: Lưu credential B phiên bản mới
    Ops->>App: Rollout/canary tham chiếu B
    App->>DB: Kết nối mới bằng B
    DB-->>App: Chấp nhận B
    App-->>Ops: Readiness + traffic OK
    Ops->>DB: Thu hồi quyền/disable A
    Ops->>DB: Kiểm tra login mới bằng A bị từ chối
    Ops->>SM: Retire version A + audit
```

### 15.1. Các điểm cần kiểm tra

- User B có **đúng** permissions/schema, role memberships và network restrictions.
- Tất cả services, jobs, backup agents đã chuyển.
- Login B thành công và DB health metrics ổn định.
- Open connections bằng A được xử lý theo engine/server policy.
- DB auth logs có thể phân biệt user A/B mà không ghi password.
- Thời hạn revoke A có owner.
- Nếu B lỗi, rollback về A chỉ hợp lệ nếu A **chưa compromise và chưa bị revoke**.

### 15.2. Không tự áp lệnh SQL giữa các hệ CSDL

PostgreSQL, MySQL, SQL Server và managed DB có cú pháp tạo user, grant, disable login và session termination khác nhau. Bài học dùng quy trình trừu tượng; triển khai thật phải dùng runbook/tài liệu đúng engine/version và xác minh quyền hiệu lực. Không copy lệnh quyền cao không được review từ ví dụ Internet.

### 15.3. Connection pools và transactions

Tăng khả năng phục hồi bằng:

- New connections có thể thử B sau khi nhận version mới.
- Pool recycle/drain theo thời gian, hạn giữ A vô hạn.
- Retry authentication có backoff và giới hạn.
- Không retry mọi request đồng thời khi DB đang chuyển credentials.
- Monitor auth failures, pool saturation và transaction error rate trong cutover.

## 16. API keys và token từ hệ thống bên ngoài

Nhiều SaaS/API gateway cho phép nhiều API keys cho cùng ứng dụng. Đây là điều kiện thuận lợi cho rotation ít downtime.

### 16.1. Quy trình key A → key B

1. Tạo B với scope tối thiểu, expiry và owner.
2. Phân phối B tới đúng consumer.
3. Test B ở môi trường/canary hợp lệ, tránh gửi secret vào ticket/log.
4. Chuyển toàn bộ callers sang B.
5. Dùng audit per-key ID xác minh số request A giảm về 0.
6. Revoke A trong console/API issuer.
7. Test A bị từ chối theo đúng endpoint và cơ chế verify.
8. Xóa A ở secret store và local copies theo retention policy.

### 16.2. Nếu provider không có per-key usage logs?

- Instrument consumer để ghi **credential version ID**, không ghi key value.
- Có trace/request correlation theo app/owner.
- Inventory tất cả clients và sử dụng canary/controlled test.
- Đặt revocation deadline kèm rollback/runbook.
- Không kéo dài overlap vô hạn chỉ vì thiếu telemetry; bổ sung telemetry là một action item của hệ thống.

### 16.3. OAuth access/refresh tokens

**Access token ngắn hạn** thường có TTL nhỏ; refresh token hoặc client secret có thể có tuổi dài và cơ chế revocation khác.

- Rotate client secret không mặc nhiên revoke mọi access token đã phát hành.
- Revoking refresh token có thể chặn cấp access token mới nhưng access token hiện có còn hiệu lực đến expiry, tùy issuer/verifier.
- Offline JWT verification không thể “nhận tin revoke” ngay nếu không có introspection/denylist/short TTL/key removal.
- Revocation của user session, device và client credentials cần làm theo API/contract của provider.

Không nhập chung `access_token`, `refresh_token`, `client_secret` vào một cột “password” vì mỗi loại có quyền/TTL khác nhau.

## 17. Cloud IAM: ưu tiên credential ngắn hạn hơn static access key

Nếu workload trên Kubernetes chạy ở cloud, cơ chế identity federation/bound service account hoặc workload identity thường giúp nhận **temporary credentials** thay vì lưu static cloud access key trong Secret.

### 17.1. Các lớp cần hiểu

- Kubernetes ServiceAccount identity và token được cấp cho Pod.
- Cloud identity mapping/role trust.
- Temporary session token do STS/IAM cấp.
- IAM policies và resource scopes.
- SDK refresh logic/credential cache.
- Token expiry và session revocation semantics.

### 17.2. Khi static access key đã bị lộ

Tùy cloud provider:

1. Tạo key B cho đúng principal nếu chính sách/giới hạn cho phép.
2. Phân phối B qua secret manager; không đưa vào env/log/image một cách tùy tiện.
3. Chuyển workloads và kiểm tra API calls.
4. Disable/delete key A theo mức khẩn cấp.
5. Kiểm tra phiên/session đã cấp trước đó; một số credential tạm có thể tiếp tục hiệu lực theo chính sách phiên.
6. Review CloudTrail/audit tương đương và quyền IAM; rotate credential khác nếu có khả năng bị truy cập.
7. Ưu tiên thay hẳn static key bằng workload identity khi khả thi.

**Không giả định** xóa một long-term key lập tức vô hiệu hóa mọi session/temporary token được tạo từ nó. Phải hiểu hành vi provider cụ thể.

## 18. TLS/mTLS certificates: renewal, key rotation và revocation

Chứng chỉ có public cert và private key. **Renewal certificate** có thể cấp cert mới với cùng key hoặc key khác tùy quy trình. Nếu private key có nguy cơ lộ, chỉ cấp lại cert mà **tái sử dụng key cũ** thường không đáp ứng mục tiêu containment.

### 18.1. Vòng đời certificate

- Tạo private key và CSR trong môi trường bảo vệ phù hợp.
- CA phát hành certificate cho đúng DNS/SAN, KeyUsage/ExtendedKeyUsage.
- Kiểm chain và certificate/key match.
- Phân phối key/cert bảo mật; hạn ai có thể đọc private key.
- Reload TLS endpoint trước khi cert hết hạn.
- Quan sát successful handshakes từ clients; hỗ trợ trust overlap khi CA rotate.
- Revoke certificate cũ khi cần (CRL/OCSP/policy) và kiểm tra verifier thực sự dùng revocation information.
- Dọn key cũ, backups và copies theo risk/retention policy.

### 18.2. Không nhầm revoke với expiry

Certificate bị CA revoke không tự đảm bảo mọi client ngừng tin ngay: nhiều hệ thống có caching, không kiểm tra CRL/OCSP, hoặc fail-open. Trong incident key compromise, cân nhắc ngoài revocation:

- Rotate key pair.
- Dừng endpoint/identity bị lộ.
- Cập nhật trust policies hoặc mTLS authorization.
- Hạn network tới service.
- Bật alert cho certificate identity cũ.
- Đối chiếu verification behavior của client thực tế.

### 18.3. CA rotation cần chu trình trust bundle

Nếu thay CA:

1. Phân phối trust bundle chấp nhận CA mới tới các clients.
2. Xác minh clients đã reload và chấp nhận chain mới.
3. Phát hành/cutover certificates mới.
4. Sau khi mọi endpoint chuyển, gỡ CA cũ khỏi trust store theo deadline.
5. Xác minh các cert do CA cũ ký bị từ chối khi policy yêu cầu.

Với CA nghi compromise, có thể phải thu hẹp hoặc loại CA cũ nhanh và xử lý outage theo incident plan. Không mở overlap lâu chỉ vì tiện.

## 19. JWT signing keys: cần kiểm tra cả signer và verifier

Một service phát hành JWT có private signing key; các service khác verify JWT qua public keys/JWKS hoặc shared symmetric secret. Rotation thành công cần phối hợp cả hai phía.

### 19.1. Mô hình an toàn với `kid`

- Signer chuẩn bị key B với key ID riêng (ví dụ `kid-b`).
- Public key B được phân phối tới verifier/JWKS trước cutover.
- Verifier nhận B nhưng vẫn có thể verify token cũ ký bằng A trong overlap.
- Signer bắt đầu ký token mới bằng B.
- Sau khi **mọi token A hợp lệ hết hạn**, cộng clock skew/cache budget, loại A khỏi trust keys.
- Theo dõi verify failures và token `kid`, không log JWT nguyên vẹn.

```mermaid
sequenceDiagram
    participant S as JWT Signer
    participant J as JWKS / Trust Store
    participant V as Verifier
    S->>J: Publish public key B (kid-b)
    V->>J: Refresh key set A+B
    S->>V: Tokens mới ký bằng B
    V-->>S: Verify B thành công
    Note over S,V: Chờ token ký A hết hạn theo TTL/cache policy
    J-->>V: Retire public key A
    V->>V: Từ chối token mới hoặc cũ còn dùng A nếu policy yêu cầu
```

### 19.2. Đặc thù JWT revocation

- JWT được verify offline thường không có cơ chế thu hồi tức thì từng token nếu verifier không tra trạng thái.
- Gỡ signing key A có thể khiến **tất cả** token ký bằng A bị từ chối, kể cả token của người dùng hợp lệ.
- Nếu private key A bị lộ, không chờ token A hết hạn như planned rotation; phải cân nhắc **gỡ trust A ngay**, ngắn TTL, introspection/denylist, kiểm soát blast radius và thông báo clients.
- Đặt `alg` allowlist và kiểm soát mapping `kid` → trusted key; không chấp nhận algorithm hoặc key URL do attacker tự chỉ định.
- Với symmetric secret `HS256`, bên verify biết shared secret và có khả năng ký; phạm vi truy cập key khác với asymmetric signing. Quản lý blast radius và rotation tương ứng.

### 19.3. JWKS cache là độ trễ propagation

Verifier có thể cache JWKS; nếu signer ký bằng B trước khi verifiers tải B, request sẽ lỗi. Vì vậy **publish B trước cutover** và kiểm tra refresh. Trong incident, phải biết cache lifetime và khả năng force refresh/purge trust để không duy trì key đã lộ quá lâu.

## 20. SSH credentials, registry tokens và image pull secrets

### 20.1. SSH user keys và host keys

- Rotate **user key**: thêm public key B vào trust store/authorized_keys có kiểm soát, test login B, rồi gỡ A và đóng phiên đáng ngờ theo policy.
- SSH certificates có validity ngắn: quản lý CA, principals, expiry và revocation list theo implementation; không chỉ xóa local private key.
- Rotate **host key**: phân phối trust/fingerprint/certificate mới tới clients trước khi thay hoặc tổ chức maintenance; xác minh cảnh báo host key để tránh MITM.
- Nếu key A bị lộ, ưu tiên vô hiệu A và điều tra host/agent/cache liên quan.

### 20.2. Registry credentials

Image pull/push có scope khác nhau:

| Token | Quyền nên có | Rotation đặc thù |
|---|---|---|
| Runtime image pull | Chỉ pull repositories cần | Cấp credential B, cập nhật pull identity/Secret, test Pod mới pull |
| CI image push | Chỉ push đúng repo/namespace | Tách khỏi runtime, short-lived workload federation nếu có |
| Registry admin | Quản trị người dùng/replication | Tránh dùng trong pipelines, kiểm soát break-glass |
| Signing/publisher key | Ký image/attestations | Trust rotation, key custody, provenance verification |

Nếu Kubernetes dùng `imagePullSecrets`, update secret không phải bằng chứng mọi node có thể pull image mới; cần test pull trên node/pool và điều tra registry auth caching. Việc xóa token cũ **không xóa các image đã có trên node** hoặc các phiên bản đã phát hành.

### 20.3. Tách build secrets khỏi runtime secrets

Credential dùng trong Docker build để tải private dependency không được copy sang final image. Khi rotate build credential, cần đánh giá:

- CI secret store và runner permissions.
- Cache/layer/history/log có chứa credential không.
- Token của remote cache/registry/artifact repository.
- Các job cũ dùng credential từ environment hoặc config file.
- Protected release branch và untrusted PR có chia sẻ quyền không.

Nếu secret cũ xuất hiện trong image artifact, **rebuild sạch và rotate**, không chỉ xóa token ở YAML.
## 21. TTL, cửa sổ chồng lấn và mức độ phơi bày

Đối với credential có tuổi dài, nên đo **từ khi phát hành đến khi verifier thật sự không còn chấp nhận**. Khi rotation có kế hoạch, có thể có thời gian A và B đồng thời hiệu lực, giúp tránh downtime nhưng kéo dài thời gian A có thể bị lạm dụng.

| Mốc thời gian | Sự kiện | Không thể suy ra |
|---|---|---|
| Issue B | Issuer tạo credential B | B đã tới consumers |
| Distribute B | Manager/controller đưa B vào kênh phân phối | Ứng dụng đã reload |
| Cutover | Pod/job bắt đầu dùng B | Mọi client đã bỏ A |
| Revoke A | Issuer nhận lệnh disable/revoke A | Sessions/caches đã hết |
| Revoke effective | Verifier thực sự từ chối A | Dữ liệu đã bị truy cập trước đó an toàn |

Với sự cố rò rỉ, một khái niệm hữu ích:

\[
T_{\text{exposure}} = T_{\text{revoke-effective}} - T_{\text{first-exposure}}
\]

`T_first-exposure` nhiều khi không biết chính xác. Không báo cáo “đã chặn sau 5 phút” thành “chỉ lộ trong 5 phút” nếu token có thể đã xuất hiện trong log từ nhiều ngày trước.

### 21.1. Overlap window có hạn chót

Một kế hoạch có thể tính:

\[
T_{\text{overlap}} \ge T_{\text{distribution}}+T_{\text{rollout}}+T_{\text{validation}}+T_{\text{buffer}}
\]

Đây là **công thức lên kế hoạch**, không phải thời gian cứng cho mọi ứng dụng:

- `T_distribution`: secret manager, CSI, controller, kubelet cache.
- `T_rollout`: Pod/service rollout, draining connections và các region.
- `T_validation`: API, job, backup và error paths.
- `T_buffer`: dự phòng khi Pod chậm hoặc retry.

Đặt deadline và owner để A không tồn tại vô thời hạn. Khi A nghi bị compromise, đội incident response có thể chọn overlap rất ngắn hoặc **revoke trước rollout** với phương án duy trì chức năng có kiểm soát.

## 22. Metadata phiên bản và trạng thái

Mô hình trạng thái gợi ý:

```text
PLANNED → ISSUED → DISTRIBUTED → ACTIVE → RETIRING → REVOKED → CLEANED
                      ↘ FAILED_VALIDATION
```

Đây không phải schema chung của các secret managers. Một provider có labels current/previous, provider khác có lease IDs hoặc numeric versions.

### 22.1. Không nhầm “current” với “đã sử dụng”

Nhãn `current=B` ở secret manager chỉ cho biết pointer trong hệ quản lý. Nó không chứng minh:

- Pod đã nhận B.
- Mọi app và CronJob đã reload B.
- B được DB/API chấp nhận.
- A đã bị thu hồi ở issuer.
- Existing sessions A đã kết thúc.

Kết quả rotation cần ghép evidence **issuer + consumer + verifier**.

### 22.2. Opaque version ID thay vì secret value

Dùng ID/metadata như `secret-version-18`, không log token hoặc token prefix. Với mật khẩu entropy thấp, thậm chí SHA-256 trực tiếp của mật khẩu có thể giúp brute-force offline; không dùng hash của password yếu làm metric label. Nếu cần fingerprint, thiết kế phương pháp bảo vệ đã được security review.

### 22.3. Retention và backup

- Metadata không nhạy cảm có thể được lưu để audit.
- Secret values cũ nên bị hạn hoặc xóa theo policy.
- Backups/snapshots có thể giữ bản cũ đến khi retention hết; bảo vệ encryption/ACL và kiểm tra khả năng restore.
- Đối với KMS/data encryption keys, **xóa vật liệu khóa** có thể khiến dữ liệu/backup không còn giải mã được. Cần kế hoạch rewrap/re-encrypt trước khi thay đổi root of trust.

## 23. Canary, rollout và xác minh chuyển đổi

Một rollout tốt không chỉ cập nhật config rồi kết thúc:

1. Cấp B với đúng permissions và network scope.
2. Thử login mới bằng B qua đường verifier thực.
3. Chọn canary consumer trong cùng môi trường quyền/network.
4. Cập nhật canary qua secret manager rồi reload/restart.
5. Kiểm tra auth successes, error rates, latency và pool behavior.
6. Rollout tới region/Pod/job còn lại theo từng đợt.
7. Đối chiếu consumer active version, deployment revision và auth logs.
8. Thu hồi A trong deadline đã đặt.
9. Thử một luồng xác thực an toàn với A và xác nhận bị từ chối.
10. Cleanup/dispose các bản sao và audit evidence.

### 23.1. Readiness 200 chưa chứng minh DB credential hoạt động

Một app có thể phục vụ `/healthz` bằng trạng thái process đơn thuần. Để xác minh credential, dùng test chuyên biệt cho **kết nối mới tới issuer**, hoặc một canary request hợp lệ ít quyền. Tránh làm liveness probe phụ thuộc hoàn toàn vào upstream chập chờn, gây vòng lặp restart.

### 23.2. Job chạy không thường xuyên và DR

Một CronJob chỉ chạy vào cuối tháng có thể vẫn dùng A sau khi các API Pod đã chuyển sang B. Inventory phải bao gồm batch jobs, backup/restore agents và DR clusters. Nếu bỏ sót, revoke A có thể gây outage khi job hoặc failover diễn ra về sau.

### 23.3. Authentication error budget

Đặt ngưỡng tạm dừng rollout khi `authentication_failure_rate` tăng hoặc số Pod ready giảm. Không tiếp tục rollout chỉ vì change window sắp hết. Bảo đảm connection pools và retry có backoff/jitter để tránh đồng loạt tái xác thực làm DB quá tải.

## 24. Rollback: điều kiện và giới hạn

### 24.1. Rotation định kỳ, A chưa nghi bị lộ

Trong overlap khi A vẫn active và an toàn, nếu B lỗi có thể tạm rollback về A **theo phê duyệt và audit**, rồi sửa cause và thử lại. Sau khi A bị revoke, restore value A vào Secret **không** làm A hợp lệ trở lại ở verifier.

### 24.2. Nếu A bị compromise

Không rollback về A chỉ để sửa outage. Các cách thay thế:

- Issue credential C sạch.
- Sửa quyền/network của B.
- Tạm ngừng chức năng phụ không thiết yếu.
- Dùng break-glass đã được chuẩn bị, timeboxed và theo dõi.
- Cô lập endpoint hoặc tenant bị ảnh hưởng.

Khôi phục credential đã bị lộ có thể mở lại đường tấn công. Quyết định availability-vs-containment cần ghi rõ incident owner và mức độ rủi ro.

### 24.3. Signed/JWT/KMS key có rollback đặc biệt

- JWT signing key A bị lộ: restore trust A có thể chấp nhận token giả.
- TLS CA/key bị lộ: trust overlap không thể giữ như planned flow thông thường.
- KMS key cũ: xóa có thể làm mất dữ liệu; rollback cần kế hoạch key material và backup đã được duyệt.
- Registry admin token: dùng lại A có thể khôi phục quyền push bị compromise.

## 25. Runbook khẩn cấp khi secret bị lộ

```mermaid
flowchart TD
    ALERT["Phát hiện leak hoặc credential abuse"]
    SCOPE["Xác định issuer, phạm vi quyền, consumers, phiên bản"]
    HIGH{"Có dấu hiệu active abuse hoặc đặc quyền cao?"}
    STOP["Hạn quyền/revoke A hoặc chặn đường truy cập"]
    ISSUE["Issue B sạch từ environment tin cậy"]
    CUT["Chuyển consumers và verify B"]
    CHECK["Kiểm A bị từ chối, sessions/token cache"]
    EVIDENCE["Bảo toàn logs, điều tra nguồn leak"]
    FIX["Khắc phục leak, rebuild/rotate tiếp, postmortem"]
    ALERT --> SCOPE --> HIGH
    HIGH -->|"Có"| STOP --> ISSUE
    HIGH -->|"Chưa rõ, cần phối hợp"| ISSUE
    ISSUE --> CUT --> CHECK --> EVIDENCE --> FIX
    STOP -. "Song song giữ bằng chứng" .-> EVIDENCE
```

### 25.1. Bước 1 — Triage

Ghi **metadata**, không paste secret value:

- Secret ID/version, issuer/verifier, người/phần mềm sở hữu.
- Scope, môi trường, network boundary, consumers.
- Nguồn lộ: Git, image layers, CI log, Pod/node, local laptop, third-party.
- Thời điểm và độ chắc chắn của evidence.
- Có request đáng ngờ/đột biến từ credential đó không?
- Có credential khác cùng nguồn/runner/issuer có nguy cơ bị truy cập không?

### 25.2. Bước 2 — Containment

Có thể bao gồm disable/revoke A, thu hẹp IAM/RBAC/network, kết thúc sessions, dừng pipeline hoặc cô lập Pod/runner. **Không xóa audit logs** trước khi bảo toàn bằng chứng. Một số hệ thống không thể revoke tức thì JWT/access token, cần denylist/introspection/short TTL hoặc trust key removal theo mức rủi ro.

### 25.3. Bước 3 — Issue và cutover

Cấp B bằng issuer/secret manager được phê duyệt, quyền ít hơn hoặc bằng A, phân phối tới đúng consumers, kiểm tra kết nối mới và hoạt động nghiệp vụ. Nếu incident vẫn diễn ra, có thể phải tiếp tục cấp C hoặc thay issuer.

### 25.4. Bước 4 — Xác minh khả năng A còn dùng được

Lệnh revoke trả “success” là bằng chứng **lệnh đã được xử lý theo API**, không phải mọi session đã biến mất. Xem existing DB sessions, active cloud sessions, JWT JWKS cache, TLS trust/CRL/OCSP, registry tokens và SSH sessions theo loại credential.

### 25.5. Bước 5 — Ngăn lộ lại

Nếu secret đã lộ vì `set -x`, image layer, `kubectl get secret -o yaml` hoặc app exception logs, phải **sửa đường leak** trước khi hoặc đồng thời phân phối B. Cập nhật scanners, redaction, image rebuilding và retention. Đóng incident với timeline, blast radius, revoke evidence và owner.

## 26. Các hệ thống có độ trễ thu hồi khác nhau

| Hệ thống | A có thể vẫn hoạt động thế nào? | Bằng chứng cần |
|---|---|---|
| DB | Existing connections/sessions còn hiệu lực | New login fail với A, session inventory/termination |
| OAuth | Access token đã phát hành vẫn còn TTL | Provider token/session revocation semantics |
| JWT offline | Verifier chưa refresh JWKS, không có denylist | Trust set, TTL, cache invalidation |
| Cloud IAM | Temporary STS sessions còn sống | Session policies, IAM audit |
| TLS | Client không kiểm revocation hoặc cache certificate | CA/CRL/OCSP/client trust configuration |
| SSH | Session mở trước khi gỡ authorized key | Server session state, terminate khi cần |
| Registry | Image đã pull và cache ở node | New pull test, registry auth logs |
| K8s Secret | Pod còn env cũ hoặc file chưa reload | Pod template/restart, CSI/controller state |

Không dùng một công thức thu hồi áp chung mọi hệ.

## 27. Signing keys, encryption keys và CA trust khác password

### 27.1. Khóa mã hóa KMS

Một khóa mã hóa có thể dùng để bảo vệ nhiều DEKs và dữ liệu backup. Nếu tạo key B rồi xóa key A khi ciphertext vẫn cần A, dữ liệu có thể mất khả năng giải mã.

Quy trình an toàn có thể cần:

1. Inventory ciphertext, DEK/wrapping keys và backups.
2. Cấp key B phù hợp policy.
3. Rewrap DEK hoặc re-encrypt theo cơ chế/thuật toán của hệ thống.
4. Test decrypt trên bản dữ liệu có kiểm soát.
5. Chuyển write path sang B và đọc từ versions cần thiết.
6. Xem xét retention/backup/restore window.
7. Chỉ retire A khi không còn dependency và có approval.

### 27.2. JWT signing key

Signer cần phát hành bằng B, verifier cần nhận public key B. Với planned rotation, publish B trước rồi chuyển signer; giữ A tới khi token A hết hạn và caches đồng bộ. Nếu **private key A bị compromise**, phải cân nhắc gỡ trust A sớm, chấp nhận reauthentication hoặc đổi hệ thống token validation.

### 27.3. Certificate CA/key

Renew certificate không nhất thiết đổi private key. Nếu key bị lộ cần key pair mới và kiểm revocation/trust của clients. Nếu CA bị compromise, có thể phải đổi cả CA root/intermediate, phân phối trust mới và revoke trust cũ nhanh; sự cố này lớn hơn một API key leak.

## 28. Logging và metrics để xác minh rotation mà không lộ secret

Nên log:

- `rotation_id`/`change_id`.
- Opaque `secret_ref`, `version_id` và issuer resource ID.
- Consumer/workload/Pod/region, Deployment revision.
- Issue/activate/revoke timestamps.
- API auth success/failure theo version ID nếu issuer hỗ trợ.
- Secret sync lag, refresh errors, time-to-expiry.
- Old version usage count sau cutover.
- Credential issue/revoke audit actor.

**Không log** raw token, password, private key, refresh token, JWT đầy đủ, HTTP `Authorization` header, env dump hoặc unredacted secret manager response.

### 28.1. Tránh metrics label chứa secret

Một hash không có salt của password entropy thấp có thể bị brute-force offline. Dùng version metadata hoặc opaque ID không suy ra nội dung.

### 28.2. Những chỉ số nên có

| Metric mẫu | Câu hỏi |
|---|---|
| `secret_seconds_until_expiry` | Còn bao lâu trước khi secret hết hạn? |
| `secret_sync_lag_seconds` | CSI/controller/app nhận mới chậm bao nhiêu? |
| `secret_refresh_failures_total` | Refresh thất bại ở consumers nào? |
| `old_credential_use_total` | Còn client sử dụng A sau deadline? |
| `rotation_duration_seconds` | Từ issue B đến revoke effective mất bao lâu? |
| `orphaned_secret_version_count` | Có version không còn owner/consumer? |
| `auth_failure_ratio` | Rotation có tăng lỗi xác thực không? |

Tên metric chỉ là đề xuất, cần điều chỉnh theo telemetry của issuer và khả năng thu thập an toàn.

## 29. Lab A — Hai Secret phiên bản giả lập trong Kubernetes

> **Phạm vi:** Kubernetes lab riêng được phép sử dụng. Những giá trị bên dưới là chuỗi **không nhạy cảm, chỉ để demo**. Không lưu secret production vào YAML, Git hay terminal history.

### 29.1. Mục tiêu

Hiểu vì sao Kubernetes Secret **đã cập nhật** không đồng nghĩa environment variable của container **đã cập nhật**, và vì sao thay reference trong Pod template tạo rollout.

### 29.2. Hai Secret có dữ liệu giả

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials-v1
  namespace: demo-security
type: Opaque
stringData:
  credential: DEMO_PUBLIC_VALUE_V1_NOT_SECRET
---
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials-v2
  namespace: demo-security
type: Opaque
stringData:
  credential: DEMO_PUBLIC_VALUE_V2_NOT_SECRET
```

Không apply nguyên xi vào production. `namespace` phải tồn tại, manifest được dùng trong lab theo quy trình riêng.

### 29.3. Deployment giả lập nhận env

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-rotation
  namespace: demo-security
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-rotation
  template:
    metadata:
      labels:
        app: demo-rotation
    spec:
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo 'Demo started'; sleep 3600"]
          env:
            - name: DEMO_CREDENTIAL
              valueFrom:
                secretKeyRef:
                  name: demo-credentials-v1
                  key: credential
```

`busybox` và shell chỉ dùng quan sát ở lab, không phải runtime image production. Với secret thật, app **không nên in giá trị env**. Lab chỉ dùng chuỗi giả nên không gây lộ credential.

### 29.4. Bài quan sát

1. Tạo v1 và Pod demo trong lab.
2. Sửa dữ liệu của `demo-credentials-v1` nhưng không thay Pod template.
3. Giải thích vì sao env trong process hiện hữu chưa tự đổi.
4. Sửa `secretKeyRef.name` sang v2; thực hiện rollout có kiểm soát.
5. Kiểm tra Pod mới và Deployment revision.
6. So sánh hai cơ chế: **update cùng Secret name** và **đổi reference sang Secret version mới**.

### 29.5. Đáp án

Environment variable được chụp lúc khởi tạo container; update Secret object không cập nhật env của process đang chạy. Rollout tạo container mới, nhận version theo reference. Rotation thực tế còn phải chuyển issuer, test B, revoke A và audit.

## 30. Lab B — Secret volume và `subPath`

Với dữ liệu giả `DEMO_PUBLIC...`:

**Cách A — mount thư mục Secret:**

```yaml
volumeMounts:
  - name: demo
    mountPath: /var/run/demo
    readOnly: true
volumes:
  - name: demo
    secret:
      secretName: demo-credentials-v1
```

**Cách B — mount một file qua `subPath`:**

```yaml
volumeMounts:
  - name: demo
    mountPath: /var/run/app/credential
    subPath: credential
    readOnly: true
volumes:
  - name: demo
    secret:
      secretName: demo-credentials-v1
```

Câu hỏi: file nào có thể nhận cập nhật sau khi Secret object đổi; app chỉ đọc lúc startup có tự dùng bản mới không; non-root có đọc được file mode hiện tại không?

**Đáp án:** Secret volume thông thường có cập nhật với độ trễ theo kubelet, app phải mở lại file/reload. `subPath` không nhận cập nhật tự động kiểu đó. Nếu owner/mode không phù hợp UID/GID, app có thể không đọc được; phải test trên cluster/provider thật.

## 31. Lab C — Lập bảng chuyển DB credential A → B

**Bối cảnh giả:** API `invoice-api` có hai replicas và một CronJob `invoice-report`; DB cho phép users `invoice_reader_a` và `invoice_reader_b` với cùng quyền đọc hạn chế.

| Giai đoạn | A | B | API | CronJob | Bằng chứng |
|---|---|---|---|---|---|
| Ban đầu | Active | Chưa có | A | A | Auth A hiện hành |
| Issue | Active | Issued | A | A | B đúng quyền |
| Canary | Active | Active | Canary B | A | New login B |
| Cutover | Active | Active | B toàn bộ | B | Không còn request A |
| Revoke | Revoked | Active | B | B | Login A bị từ chối |
| Cleanup | Removed | Active | B | B | Retention/audit |

### Câu hỏi

- CronJob chỉ chạy cuối tháng, sao chứng minh nó dùng B?
- Một Pod ở DR chưa rollout, cần làm gì trước revoke theo lịch?
- Nếu A bị lộ trong overlap, có thể rollback sang A không?
- Nếu DB sessions dùng A vẫn tồn tại sau revoke, cần policy nào?
- Nếu B có quyền ghi rộng hơn A, có được triển khai tiếp không?

**Đáp án:** Test chủ động job/DR, không chỉ chờ chạy theo lịch. Với planned rotation có thể trì hoãn revoke trong window phê duyệt để sửa consumers, nhưng không kéo dài vô hạn. Với compromise, ưu tiên containment; không rollback A. Kiểm tra session termination theo engine. Quyền B sai cần sửa trước cutover.

## 32. Lab D — JWT signing key và JWKS cache

Có signer và ba verifier, mỗi verifier cache JWKS theo cấu hình khác nhau.

**Tình huống 1 (planned):** Signer muốn dùng key B. Thực hiện publish public key B, chờ verifiers refresh, canary tokens B, rồi chuyển signer. Sau khi token A hết hạn và cache window đủ, retire A.

**Tình huống 2 (compromise):** Private key A bị lộ. Không áp thời hạn chờ thông thường; đánh giá gỡ trust A khẩn cấp, token introspection/denylist, TTL và bắt users reauthenticate.

**Tình huống 3 (cache mismatch):** Verifier V3 chưa thấy B. Điều tra cache/header refresh, trust store, `kid` và algorithm allowlist; không chuyển tất cả signers sang B nếu verifiers chưa sẵn sàng.

**Đáp án cốt lõi:** Rotation signing key là một cuộc chuyển đổi trust giữa issuer và mọi verifier, không phải chỉ đổi private key trong signer.

## 33. Lab E — Registry credential và imagePullSecrets

**Bối cảnh:** CI có token P dùng push images; Kubernetes có token R để pull.

Nhiệm vụ:

1. Giải thích vì sao P và R phải có permissions khác nhau.
2. Issue token mới cho từng vai trò, chỉ cấp scope cần thiết.
3. Cập nhật CI/registry secret store mà không để token vào source/image.
4. Test push artifact thử nghiệm được phép bằng P mới.
5. Cập nhật pull identity hoặc `imagePullSecrets`, test **new image pull** từ node/pool đích bằng R mới.
6. Revoke P/R cũ tại registry.
7. Đối chiếu registry auth logs, image cache, token scope.
8. Ghi digest/version, owner và deadline.

**Đáp án:** Một node đã cache image có thể không thực hiện pull mới, nên Pod đang chạy **không chứng minh R mới dùng được**. Test một pull mới có kiểm soát; không dùng registry admin token cho Pod.

## 34. Lab F — Secret xuất hiện trong Docker image layer

**Sự cố giả:** Scanner phát hiện token trong final image, image đã được đẩy lên registry staging và có thể đã được dùng ở một release trước.

Viết runbook:

1. Xác định token issuer, owner, scope, không paste token.
2. Tìm image digests, registry pull logs, CI build logs và caches.
3. Revoke token ở issuer; kiểm tra hiệu lực.
4. Tìm consumer dựa token và thay bằng B sạch qua secret manager.
5. Sửa Dockerfile/CI để không copy secret.
6. Rebuild image sạch từ trusted source/base.
7. Kiểm tra layers/history bằng scanner và verify digest mới.
8. Điều tra lộ thêm credential qua token đó, nếu có.
9. Lưu evidence, áp rollback/incident action khi cần.

**Các đáp án sai:** “chỉ `RUN rm token` ở layer sau”, “chỉ đổi tag”, “chỉ update K8s Secret”, “bỏ secret scanner”.

## 35. Troubleshooting: lỗi ở issuer, distribution hay consumer?

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Secret object đã update, env vẫn cũ | Env chụp tại container start | Pod start/revision và rollout |
| Volume đổi, app auth cũ | App không reload hoặc giữ file descriptor | Đọc lại path và version ID telemetry |
| `subPath` không thay giá trị | Không nhận update tự động | Mount configuration |
| CSI chậm cập nhật | Provider interval/cache/error | Controller status, sync lag |
| Non-root không đọc file | Owner/mode/group/CSI semantics | UID/GID, mount permissions |
| DB auth lỗi sau canary | B chưa active hoặc scope sai | DB auth logs, role grants |
| Connection A còn hoạt động | Session không bị đóng khi password đổi | DB session inventory |
| JWT B bị verifier từ chối | JWKS cache chưa có B, `kid`/alg sai | Key set/refresh status |
| Revoke A rồi rollback lỗi | A đã invalid ở issuer | Issue C, không restore plaintext A |
| TLS cert B bị từ chối | CA bundle/SAN/key mismatch | Handshake/trust store |
| Cloud key đã disable nhưng còn API calls | Temporary sessions | Provider IAM/session audit |
| Image pull vẫn thành công bằng cache | Node không pull registry | New pull test |
| Secret manager outage | Lease renew/cache failure | TTL, retries, provider metrics |
| Unexpected restart storm | Automatic reloader rollout quá rộng | Controller events, PDB, probes |
| KMS key cũ không thể xóa | Old ciphertext/backups còn cần | Key usage/re-encryption inventory |

Trình tự chẩn đoán: **định loại credential → xác định issuer/verifier → kiểm version ở manager/consumer → xem TTL/caches/sessions → test B success/A failure → ghi evidence**. Không dùng bí mật cũ đã compromise để “debug nhanh”.

## 36. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Kubernetes Secret đổi là mật khẩu DB đã đổi.” | K8s phân phối, DB phải thay/thu hồi riêng. |
| “Base64 mã hóa secret.” | Base64 là biểu diễn dữ liệu; cần encryption at rest/RBAC. |
| “Env tự cập nhật khi Secret đổi.” | Không; container mới hoặc delivery khác. |
| “Secret volume đổi là app tự dùng mới.” | App phải reload; `subPath` có giới hạn. |
| “Một click revoke đóng mọi session.” | Tùy DB/cloud/JWT/TLS/SSH, cache có thể tồn tại. |
| “Đã đổi nhãn current nên mọi consumer đã chuyển.” | Cần consumer/verifier evidence. |
| “Overlap càng dài càng an toàn.” | Giảm downtime nhưng tăng thời gian A có thể bị lạm dụng. |
| “Rollback luôn có thể dùng secret A.” | Không nếu A bị revoke hoặc compromise. |
| “Token có TTL ngắn không cần monitoring.” | Cần theo dõi refresh/expiry/failures/rights. |
| “Renew certificate tức private key đã đổi.” | Có thể tái sử dụng key; incident cần key rotation. |
| “Xóa KMS key như xóa API key.” | Có thể không giải mã được data/backup. |
| “Bỏ public signing key A không ảnh hưởng clients.” | Các token/chữ ký A hợp lệ có thể bị từ chối. |
| “Thay image tag xử lý token trong old layer.” | Old digest/cache vẫn có thể chứa secret. |
| “Healthcheck 200 nghĩa DB creds đúng.” | Healthcheck có thể không xác thực DB. |
| “Không thấy usage A nên không có orphan clients.” | Logs có thể thiếu hoặc job chưa chạy. |

## 37. Mẫu hồ sơ rotation

```text
ROTATION-ID:
Service / environment / owner:
Secret reference (không chứa secret value):
Credential type:
Issuer / verifier:
Old version ID:
New version ID:
Scopes / permissions:
Reason: scheduled / policy change / compromise
Exposure suspected: YES / NO / UNKNOWN
Consumer inventory (Pod, batch, CI, DR, regions):
Delivery: secret manager / Kubernetes / CSI / SDK:
Refresh / reload method:
Overlap allowed? Planned deadline:
Canary auth success:
Rollout / cutover timestamp:
Old-version usage / outstanding sessions:
Revoke action + verifier evidence:
Rollback condition and approver:
Incident containment if leak:
Backup / logs / cache disposition:
Audit reference / postmortem:
Status: PLANNED / ACTIVE / PARTIAL / REVOKED / CLOSED:
```

Biểu mẫu chỉ nhận metadata, không chứa token/password/private key hoặc giá trị Kubernetes Secret.

## 38. Checklist trước, trong và sau rotation

### Trước khi cấp B

- [ ] Issuer, verifier, owner và scope A rõ.
- [ ] Consumers/regions/CronJobs/DR được kiểm kê đầy đủ.
- [ ] Phân loại scheduled, event-driven hay compromise.
- [ ] Biết hệ thống hỗ trợ two active credentials hay single password.
- [ ] Có propagation/reload strategy cho env, Secret volume, CSI và SDK.
- [ ] Xác định TTL, overlap deadline, cache và session behavior.
- [ ] Có canary/auth test, SLO, audit và điều kiện rollback.
- [ ] Secret manager/IAM/RBAC có quyền tối thiểu.

### Khi issue và switch

- [ ] B do issuer/CSPRNG đáng tin tạo.
- [ ] Không ghi B vào logs, Git, image, ticket, metrics.
- [ ] B có quyền không rộng hơn nhu cầu.
- [ ] Canary xác thực qua verifier thực.
- [ ] Pod/jobs/DR chuyển version; các code paths đặc biệt đã test.
- [ ] Rollout không gây restart/reconnect storm.
- [ ] Có evidence version usage ở consumer.
- [ ] Nếu compromise, containment được ưu tiên hơn overlap.

### Khi revoke và cleanup

- [ ] A bị revoke tại issuer, không chỉ xóa bản sao.
- [ ] Test A bị từ chối ở luồng auth thích hợp.
- [ ] Existing sessions/tokens/JWKS/CRL/OCSP được đánh giá.
- [ ] Không có orphan consumer hợp lệ còn dùng A.
- [ ] Secrets cũ và copies được cleanup theo retention/backup policy.
- [ ] CI/image layers/cache/logs được rà soát nếu có leak.
- [ ] Audit ghi version, time, owner, test, không ghi value.
- [ ] Alert/rotation schedule và incident follow-up được cập nhật.

## 39. Câu hỏi tự đánh giá có đáp án

**1.** Đổi dữ liệu Kubernetes Secret được tham chiếu qua env có tự làm biến môi trường của Pod hiện hữu đổi?  
**Đáp án:** Không. Cần container mới hoặc delivery mechanism phù hợp.

**2.** Secret volume được refresh có đồng nghĩa app dùng B?  
**Đáp án:** Không. App có thể giữ file descriptor hoặc chỉ đọc lúc startup; `subPath` còn có giới hạn không auto-update.

**3.** Xóa Kubernetes Secret có revoke API key ở SaaS provider?  
**Đáp án:** Không, revoke phải thực hiện tại issuer.

**4.** Vì sao planned rotation thích có A/B overlap?  
**Đáp án:** Cho phép canary/rollout dần nếu issuer hỗ trợ, tránh downtime; nhưng phải đặt hạn revoke.

**5.** Nếu A lộ trong CI log, rollback về A sau lỗi B có an toàn?  
**Đáp án:** Không; ưu tiên containment và cấp C sạch.

**6.** Thay DB password có chắc kết thúc existing DB connections?  
**Đáp án:** Tùy engine/session policy; cần xác minh session behavior.

**7.** Thu hồi OAuth refresh token có lập tức vô hiệu access tokens?  
**Đáp án:** Không phải lúc nào; access tokens có TTL và validation riêng.

**8.** Planned JWT key rotation nên publish public key B khi nào?  
**Đáp án:** Trước khi signer bắt đầu ký B và sau khi verifiers đã sẵn sàng nhận B.

**9.** Certificate renew dùng lại private key cũ có xử lý key compromise?  
**Đáp án:** Không; cần key pair mới và revocation/trust transition.

**10.** Xóa KMS key cũ ngay có thể gây gì?  
**Đáp án:** Không giải mã được ciphertext/backup còn phụ thuộc A.

**11.** ImagePullSecret B đã được cập nhật, Node đang dùng image cached chứng minh B pull được?  
**Đáp án:** Không; phải thử pull mới có kiểm soát.

**12.** Metric `current_version=B` ở secret manager đủ để declare complete?  
**Đáp án:** Không. Cần B auth success và A rejection ở verifier cộng consumer coverage.

## 40. Tài liệu để kiểm chứng khi triển khai

Vì secret managers, Kubernetes providers và issuer có semantics khác nhau theo phiên bản, hãy đối chiếu tài liệu chính thức của hệ thống đang dùng:

- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes ServiceAccounts và projected tokens: https://kubernetes.io/docs/concepts/security/service-accounts/
- Encryption at rest cho Kubernetes: https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/
- Secrets Store CSI Driver: https://secrets-store-csi-driver.sigs.k8s.io/
- Vault leases/dynamic secrets: https://developer.hashicorp.com/vault/docs/concepts/lease
- JWT RFC 7519: https://www.rfc-editor.org/rfc/rfc7519
- JSON Web Key RFC 7517: https://www.rfc-editor.org/rfc/rfc7517
- OAuth token revocation RFC 7009: https://www.rfc-editor.org/rfc/rfc7009
- Docker Build secrets: https://docs.docker.com/build/building/secrets/

Đường dẫn là tài liệu kỹ thuật để tham khảo khi triển khai, không phải bằng chứng cấu hình cụ thể của một cluster/vendor. Tất cả credentials, endpoints và values trong bài lab đều là placeholder/giả lập.

## 41. Tổng kết: chỉ hoàn thành khi credential cũ bị từ chối

Xoay vòng, thu hồi và thay mới bí mật là **quy trình đa hệ thống**: issuer tạo credential, secret manager lưu phiên bản, Kubernetes/CSI/SDK phân phối, app sử dụng, verifier chấp nhận hoặc từ chối, audit chứng minh.

Bảy nguyên tắc cần ghi nhớ:

1. **Inventory trước:** biết secret nào, ai sở hữu, ai dùng và quyền nào đang được cấp.
2. **Tách planned rotation và compromise:** overlap có kế hoạch khác containment khi đã lộ.
3. **Expand → Switch → Verify → Revoke:** chỉ đóng rotation sau khi B được dùng đúng và A không còn được chấp nhận.
4. **Hiểu sự khác biệt delivery:** env, volume, `subPath`, CSI, SDK và app reload có hành vi khác nhau.
5. **Xem theo credential type:** database, API, cloud IAM, JWT, TLS, SSH, registry và KMS có quy tắc revoke/expiry riêng.
6. **Không tạo leak mới trong lúc đổi:** bảo vệ CI, logs, image layers, backups, token values và quyền đọc secret.
7. **Lưu bằng chứng tại hệ thống xác thực:** version IDs, auth results, sessions, expiry, owner và audit timeline.

**Thông điệp cốt lõi:** Rotation không phải thao tác thay một chuỗi trong Kubernetes Secret. Đội DevSecOps phải biết **ai còn sử dụng bản cũ, khi nào bản mới thực sự hoạt động và bằng chứng nào chứng minh bản cũ đã bị vô hiệu hóa**. Khi quản lý vòng đời credential cùng least privilege, workload identity, image/registry security và runtime monitoring, tổ chức vừa hạn thời gian kẻ tấn công có thể lợi dụng secret bị lộ vừa duy trì dịch vụ có kiểm soát.


