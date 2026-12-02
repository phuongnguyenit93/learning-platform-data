# Quản lý thay thế thông tin xác thực và nguy cơ gián đoạn liên quan

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Quản lý vòng đời thay thế thông tin xác thực (*credential replacement/rotation*) trong vận hành dịch vụ: từ nhận diện danh tính, phụ thuộc và nguy cơ lộ lọt đến cấp mới, phân phối, chuyển đổi, vô hiệu hóa credential cũ và xác nhận không gián đoạn ngoài dự kiến. Bài học đặt các thao tác này trong ngữ cảnh **Incident Command, Security Incident Response, bảo toàn chứng cứ, giảm thiểu tác động người dùng, truyền thông, postmortem không đổ lỗi và diễn tập**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **credential, secret, identity, token, session, certificate, private key**, cùng các hành động **renew, replace, rotate, reissue, revoke, disable, expire** theo đúng ngữ cảnh.
2. Giải thích vì sao **cấp credential mới thành công** không đồng nghĩa **tất cả service đã dùng credential mới**, và **xóa secret cũ trong vault** không bảo đảm mọi phiên, token hay bản sao cũ đã bị vô hiệu.
3. Kiểm kê **người sở hữu, hệ thống tiêu thụ, đường cấp phát, cache, connection pool, thời hạn, quyền và blast radius** trước thay đổi.
4. Chọn quy trình có kế hoạch (*planned rotation*) hoặc quy trình ứng phó khẩn (*emergency revocation and replacement*) dựa trên rủi ro bảo mật, khả năng gián đoạn và thời gian còn lại.
5. Thiết kế chuyển đổi **có hoặc không có giai đoạn hai credential cùng được chấp nhận**; hiểu tại sao *overlap* hữu ích khi bảo trì nhưng có thể không an toàn khi credential bị nghi lộ.
6. Điều phối giữa Security Incident Lead, IAM/PKI/Secrets Owner, SRE, application/data owner, đối tác và Incident Commander khi một credential liên quan nhiều dịch vụ.
7. Bảo toàn **bằng chứng audit**, giới hạn quyền và thời gian tồn tại của credential cũ, không sao chép secret qua kênh incident.
8. Theo dõi **authentication failure, authorization failure, connection errors, handshake/certificate errors, request success, queue lag, data correctness** và kết quả người dùng sau thay đổi.
9. Đặt điều kiện hoàn tất rotation: tất cả consumer được kiểm chứng, credential cũ không còn khả năng gây hại theo chính sách và đường giám sát hoạt động.
10. Xây dựng runbook, case study, bài thực hành và diễn tập để giảm rủi ro gián đoạn do chính hoạt động xử lý sự cố gây ra.

## 2. Tình huống mở đầu: vô hiệu một khóa, làm hỏng ba dịch vụ

Một tài khoản tự động hóa dùng chung API key để gọi đối tác thanh toán, chạy đối soát cuối ngày và kiểm tra webhook. Security nhận được bằng chứng key đã xuất hiện trong một hệ thống không được phép. Đội trực lập tức xóa key trong secret manager và tạo key khác.

Một số pod đã tải key cũ vào bộ nhớ và **không tự reload**. Một integration dùng key được đặt trong secret của CI runner riêng. Một batch đang giữ connection/session đã xác thực. Nhà cung cấp bắt đầu từ chối một số request ngay sau khi key cũ bị vô hiệu.

Hệ quả có thể gồm:

- Checkout vẫn trả `202 Accepted` nhưng callback không được xác nhận.
- Webhook retry tăng và tạo backlog.
- Reconciliation job thất bại, số liệu tài chính đến trễ.
- Metrics server cho thấy CPU và pod `Ready` bình thường.
- Người dùng có thể thanh toán lại và tạo rủi ro trùng giao dịch.
- Đội bảo mật tưởng đã hoàn tất vì key cũ “deleted” trên một giao diện, nhưng chưa kiểm tra các token/credential liên quan.

**Bài toán thực sự không chỉ là tạo key mới.** Đó là thay thế **một khả năng truy cập phân tán**, bảo vệ khỏi rủi ro tiếp diễn và xác nhận **mọi hành trình bị ảnh hưởng vẫn đúng**.

### 2.1. Ba câu hỏi không được nhập làm một

| Câu hỏi | Chủ sở hữu thường gặp | Cách xác nhận |
| --- | --- | --- |
| Credential cũ có còn cho phép truy cập trái phép không? | Security/IAM/provider owner | Trạng thái hiệu lực, session/token, access audit và phép thử an toàn |
| Các consumer hợp lệ đã chuyển sang cơ chế mới chưa? | SRE/application/platform owner | Version/deployment state, logs không lộ secret, synthetic và audit truy cập hợp lệ |
| Kết quả người dùng và dữ liệu đã phục hồi chưa? | Service/data/partner owner | SLI end-to-end, queue/reconciliation, correctness, support reports |

Tạo secret mới chỉ là một bước trong **quá trình thay thế có thể kiểm chứng**.

## 3. Từ vựng về danh tính và thông tin xác thực

### 3.1. Các đối tượng thường gặp

| Đối tượng | Chức năng | Rủi ro cần hiểu |
| --- | --- | --- |
| **Identity/principal** | Đại diện người dùng, workload hoặc service trong hệ phân quyền | Identity có thể sở hữu nhiều credential/role |
| **Password/passphrase** | Bí mật dùng chứng minh quyền sở hữu một identity | Có thể lưu ở config, client hoặc người dùng |
| **API key / client secret** | Khóa hoặc secret để ứng dụng gọi API | Có thể nằm ở runner, app, proxy, integration |
| **Access token** | Chứng cứ cấp quyền theo thời hạn/scope | Cơ chế thu hồi tùy issuer, kiểu token và verifier |
| **Refresh token** | Được dùng để xin access token mới theo chính sách | Thu hồi refresh token không tự làm mọi access token còn hạn mất hiệu lực |
| **Session** | Trạng thái truy cập đã xác thực ở client/server | Thay password không luôn làm tất cả session kết thúc |
| **Private key** | Khóa riêng dùng ký/giải mã/chứng minh danh tính | Bị lộ có thể đòi hỏi thay cặp khóa và rà phạm vi tin cậy |
| **TLS certificate** | Ràng buộc danh tính public key với chủ thể trong PKI | Renew cert không nhất thiết rotate private key; trust chain và reload quan trọng |
| **SSH key** | Cơ chế xác thực theo khóa | Phải rà `authorized_keys`, agent, thiết bị và trust/CA nếu có |
| **Database credential** | Bí mật/identity dùng vào DB | Pool kết nối, long-lived session và quyền ghi dữ liệu |
| **Workload identity** | Danh tính được cấp cho pod/VM/CI job qua cơ chế trust | Giảm nhu cầu long-lived secret nhưng issuer/role binding vẫn cần quản lý |
| **Signing key** | Dùng ký artifact, token, webhook hoặc dữ liệu | Rotation có thể ảnh hưởng người xác minh chữ ký cũ |

Không phải mọi “key” đều là một secret. Public key hoặc chứng chỉ công khai có thể không nhạy cảm, trong khi **private key**, token và shared secret là thông tin cần bảo vệ. Phân loại trước khi thu thập hay chia sẻ chứng cứ.

### 3.2. Các động từ phải dùng chính xác

- **Renew:** gia hạn hiệu lực hoặc cấp mới theo vòng đời sản phẩm, có thể giữ cùng khóa hoặc thay khóa.
- **Rotate/replace:** chuyển từ credential cũ sang credential mới; thường bao gồm cập nhật consumer và decommission bản cũ.
- **Reissue:** cấp lại tài liệu/credential, có thể theo một khóa/cấu hình mới tùy hệ.
- **Revoke:** khiến credential/certificate/token không còn được tin cậy theo **cơ chế của hệ phát hành và nơi xác minh**.
- **Disable:** vô hiệu một account/key/policy ở control plane; cần xác minh hiệu lực và các phiên còn tồn.
- **Expire:** hết hạn theo thời gian; không bảo đảm mọi verifier tuân thủ tức thời hoặc không có cache.
- **Re-encrypt:** thay mã hóa dữ liệu/khóa bảo vệ; có thể độc lập với authentication secret rotation.

**Đừng tuyên bố “đã rotate” chỉ vì đã cập nhật một giá trị trong secret manager.** Rotation hoàn tất khi các consumer đã chuyển, quyền cũ được xử lý và kết quả được kiểm chứng theo chính sách.

## 4. Vòng đời an toàn của một credential

Một thiết kế tốt quản lý toàn chu kỳ:

```mermaid
flowchart LR
    A[Đề xuất identity và quyền cần thiết] --> B[Phê duyệt + cấp credential]
    B --> C[Lưu trữ và phân phối bảo mật]
    C --> D[Consumer xác thực + audit]
    D --> E[Giám sát usage, hạn và bất thường]
    E --> F{Rotation theo kế hoạch hay khẩn?}
    F -- Theo kế hoạch --> G[Cấp mới + chuyển đổi có kiểm soát]
    F -- Khẩn --> H[Security triage + containment có thẩm quyền]
    G --> I[Kiểm chứng consumer và dữ liệu]
    H --> I
    I --> J[Thu hồi/vô hiệu bản cũ theo chính sách]
    J --> K[Xác nhận access cũ không còn hiệu lực]
    K --> L[Đóng change, cập nhật inventory/runbook]
    L --> E
```

Sơ đồ chỉ mô tả mục tiêu; thứ tự **cấp mới trước revoke** có thể không an toàn với credential bị xác nhận đang bị lạm dụng. Khi đó containment khẩn theo playbook có thể ưu tiên, đồng thời đội vận hành chuẩn bị phương án thay thế và chấp nhận outage được quản trị.

### 4.1. Credential “còn hiệu lực” có nhiều nghĩa

Một key có thể:

1. Có trạng thái active trong hệ phát hành.
2. Tồn tại trong vault/config, còn ứng dụng đọc được.
3. Được một consumer cache trong RAM.
4. Đã được dùng để tạo token hoặc session còn hiệu lực.
5. Có quyền trong chính sách resource/IAM qua đường khác.
6. Xuất hiện trong bản build, log, file cấu hình, backup hoặc snapshot.
7. Được một bên thứ ba chấp nhận vì hệ thống chưa đồng bộ cấu hình.

Đánh giá rủi ro cần cả **trạng thái credential, quyền hiệu lực và hành vi thực tế**; xóa một bản sao không có nghĩa xóa mọi khả năng truy cập.

## 5. Kiểm kê trước thay thế: credential dependency graph

### 5.1. Mỗi credential cần có hồ sơ sở hữu

| Trường | Nội dung |
| --- | --- |
| `credential_ref` | Mã tham chiếu không chứa secret |
| `type` | API key, secret, private key, cert, DB password, token... |
| `issuer_or_provider` | Identity provider, cloud, vault, partner, CA |
| `principal` | Danh tính chịu quyền |
| `owner` | Team chịu trách nhiệm, on-call |
| `environment` | Production/staging và vùng |
| `scope` | Các hành động, tài nguyên và điều kiện được phép |
| `consumers` | Service, pod, job, mobile/server, partner, CI runner |
| `distribution` | Secret manager, workload identity, mount, env, CI config |
| `reload_model` | Đọc mỗi request, watch/reload, startup only, connection pool |
| `lifetime` | Thời điểm cấp, hết hạn, rotation window, policy |
| `revocation_semantics` | Provider áp dụng revoke ra sao, xử lý token/session thế nào |
| `evidence_refs` | Audit nguồn, log tham chiếu, change/approval |
| `recovery_owner` | Ai kiểm chứng use case và hậu quả tồn |

**Không đưa giá trị secret vào CMDB, bảng kê hoặc incident card.** Chỉ lưu reference, quyền, metadata và liên kết hệ quản lý đã được phê duyệt.

### 5.2. Vẽ đồ thị phụ thuộc

```mermaid
flowchart TD
    A[API credential của provider thanh toán] --> B[Checkout callback worker]
    A --> C[Refund service]
    A --> D[Daily reconciliation job]
    A --> E[CI release smoke test]
    B --> F[Order completion SLI]
    C --> G[Refund correctness]
    D --> H[Ledger freshness]
    E --> I[Deployment gate]
    A --> J[Secret manager bản hiện hành]
    J --> K[Pods đọc khi startup]
    J --> L[Job đọc theo lần chạy]
```

Một credential có thể phục vụ nhiều hành trình, nhưng không nhất thiết **tất cả** đều cần quyền giống nhau. Sự cố rotation là dịp phát hiện coupling và tạo action item **tách danh tính/least privilege** sau khi khẩn cấp đã được xử lý.

### 5.3. Phân biệt consumer đã biết và consumer có thể tồn tại

- **Known consumers:** hiển thị trong deployment/IaC, logs, owner inventory.
- **Observed consumers:** có audit xác thực hoặc request thực tới provider.
- **Potential consumers:** bản sao config, job theo lịch, DR environment hoặc external integration chưa chạy trong cửa sổ quan sát.
- **Unknown consumers:** thiếu owner, thiếu audit hoặc công cụ không bao phủ.

Một rotation thành công trong một giờ test không chứng minh job cuối tháng hoạt động. Kế hoạch xác minh phải xét **chu kỳ tiêu thụ thật**, lịch chạy và kịch bản DR.

## 6. Planned rotation và emergency replacement khác nhau ở quyết định nào?

| Khía cạnh | Rotation có kế hoạch | Thay thế/thu hồi do nghi sự cố |
| --- | --- | --- |
| **Lý do** | Hết hạn, tuân thủ, giảm tuổi secret, thay nhà cung cấp | Secret bị nghi lộ, truy cập trái phép hoặc quyền không còn tin cậy |
| **Dữ kiện ban đầu** | Inventory, thỏa thuận và cửa sổ bảo trì đã biết | Phạm vi có thể chưa rõ, audit có thể thiếu |
| **Tốc độ** | Có thời gian staging, canary và thông báo | Có thể cần containment ngay theo severity |
| **Overlap cũ–mới** | Có thể hợp lý nếu provider hỗ trợ, có thời hạn | Có thể kéo dài cơ hội lạm dụng; cần Security phê duyệt |
| **Phê duyệt** | Change management theo mức rủi ro | Security Incident Lead + emergency change authority nếu cần |
| **Evidence** | Audit/change logs thông thường | Thêm preservation/chain of custody nếu điều tra |
| **Roll back** | Có thể dùng credential cũ trong thời gian overlap đã duyệt | **Không** mặc định khôi phục credential nghi bị lộ |
| **Tiêu chí kết thúc** | Dịch vụ đúng, consumer đã chuyển, key cũ vô hiệu | Cộng thêm kiểm chứng containment, session/path khác và phạm vi exposure |

### 6.1. Hai trình tự minh họa

**Theo kế hoạch, khi credential cũ vẫn tin cậy:**

1. Kiểm kê consumers, baseline và quyền.
2. Cấp credential mới với scope tối thiểu.
3. Phân phối mới qua hệ bảo mật, kiểm thử một consumer.
4. Chuyển rollout theo đợt, quan sát ứng dụng và provider.
5. Chứng minh tất cả consumers đã chuyển, kể cả batch theo lịch.
6. Vô hiệu credential cũ theo timebox/approval.
7. Kiểm chứng old deny, new allow, user outcomes và audit.

**Trong security incident, khi credential cũ có thể đang bị lạm dụng:**

1. Security xác định độ khẩn, quyền/hoạt động còn diễn ra và hậu quả nếu chờ.
2. Ghi/giữ chứng cứ có thể thu an toàn; gọi Incident Commander và service owners.
3. Áp dụng containment/revoke **theo thẩm quyền** nếu không thể chờ an toàn.
4. Tạo credential mới từ **identity/issuer và đường cấp phát đủ tin cậy**, thu hẹp quyền.
5. Phân phối tới consumers theo kế hoạch khôi phục, không dùng bản sao bí mật cũ.
6. Kiểm tra truy cập cũ không còn hiệu lực trong scope và các phiên/đường tương đương.
7. Xác nhận SLI, correctness, dữ liệu tồn, audit và phạm vi điều tra.

Trình tự không cố định giữa mọi nhà cung cấp. **Nếu quyền khẩn yêu cầu revoke trước khi có key thay thế, việc gián đoạn có thể là đánh đổi phải chấp nhận** để bảo vệ người dùng và dữ liệu.

## 7. Điều phối Incident Command: thẩm quyền và trách nhiệm

Một rotation production có tác động bảo mật không nên là việc một người vừa quyết định vừa đổi key, vừa xác nhận hệ ổn mà không có bằng chứng độc lập.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Điều phối mục tiêu, severity, quyết định xuyên nhóm, nhịp cập nhật và trách nhiệm hậu quả |
| **Security Incident Lead (SIL)** | Đánh giá nguy cơ lộ/lạm dụng, containment, scope, điều kiện thu hồi và clearance |
| **IAM/Secrets/PKI Owner** | Cơ chế issuer, tạo/revoke, policy, session, quản lý phân phối và audit |
| **SRE/Ops Lead** | Đường dependency, cấu hình runtime, rollout/reload, SLO, failover và giám sát |
| **Service Owner** | Xác minh logic dùng credential, hành trình end-to-end và phương án lỗi |
| **Data/Domain Owner** | Giao dịch tồn, tính đúng đắn, khả năng replay/idempotency và deadline |
| **Forensics/Evidence Lead** | Nguồn chứng cứ cần giữ, provenance và lịch sử truy cập nếu có điều tra |
| **Privacy/Legal/Compliance** | Tham gia khi rủi ro liên quan dữ liệu/hợp đồng/nghĩa vụ |
| **Comms/Support/Partner Liaison** | Thông điệp đã duyệt, cập nhật đối tác và hướng dẫn người dùng |
| **Scribe/Timeline Owner** | Ghi nguồn, mốc, quyết định, người phê duyệt, kết quả và phần chưa biết |

### 7.1. Ma trận trách nhiệm rút gọn

| Quyết định / bước | IC | Security | IAM/PKI | SRE/Service | Data Owner |
| --- | --- | --- | --- | --- | --- |
| Đánh giá nghi vấn credential lộ | C | **A/R** | C | C | I |
| Kiểm kê phụ thuộc và SLO | C | C | R | **A/R** | C |
| Chọn containment khẩn | C/A điều phối | **A** theo policy | R/C | C | C |
| Phát hành credential mới | I | C/A về security | **R/A** theo quyền phát hành | C | I |
| Chuyển consumer và restart/reload | A/C điều phối | C | C | **A/R** | C |
| Kiểm chứng key cũ không hiệu lực | I | **A** | **R** | C | I |
| Xác minh user outcome & residual | C | C | I | **R** | **A/R** cho dữ liệu |
| Cho phép nới quyền/hết containment | A/C | **A** | R | C | C |
| Kết thúc incident | **A** theo policy | Đồng ý security gates | C | Đồng ý service gates | C |

R = thực hiện, A = trách nhiệm quyết định, C = tham vấn, I = thông báo. Nhiều ô A thuộc các **lĩnh vực thẩm quyền khác nhau**; cần xác định cơ chế giải quyết bất đồng trước khi sự cố xảy ra.

### 7.2. Quy tắc an toàn

- Không gửi secret thô trong chat/pager/ticket.
- Không tạo quyền admin lâu dài chỉ để làm nhanh rotation.
- Không tự rollback sang key bị nghi compromise.
- Không kết luận revoke thành công chỉ từ HTTP 200 của API quản trị.
- Không tuyên bố khôi phục nếu queue, ledger hoặc người dùng còn hậu quả tồn.
- Không đổ lỗi cho người trực khi thiết kế hệ thống không hỗ trợ dual key hoặc reload tự động; đưa vào action items.

## 8. Phiếu thay thế credential: đủ chi tiết nhưng không chứa bí mật

```yaml
# Mẫu kế hoạch học tập; KHÔNG phải API thực tế.
rotation_id: "SEC-ROT-2026-042"
incident_id: "SEC-2026-018"
mode: "emergency"
requested_at_utc: "2026-12-01T02:10:00Z"
credential:
  old_ref: "vault-reference://payments/provider-b/v1"
  new_ref: "vault-reference://payments/provider-b/v2"
  type: "partner_api_key"
  principal_ref: "payments-integration"
  issuer: "provider-b"
  scope: ["callback.read", "transaction.status"]
reason:
  observed: "Có bằng chứng credential xuất hiện ngoài kênh được phép"
  suspected: "Credential có thể bị dùng ngoài mục đích"
  confidence: "investigation_in_progress"
dependencies:
  - "checkout-callback-worker"
  - "refund-status"
  - "daily-reconciliation"
provider_semantics_to_confirm:
  - "key_revoke_effective_time"
  - "active_session_behavior"
  - "maximum_active_keys"
decision:
  security_approver_role: "security-incident-lead"
  operations_owner_role: "payments-sre-lead"
  issuer_owner_role: "partner-integration-owner"
  revoke_before_full_migration: "decide_by_risk"
evidence_refs:
  - "restricted-evidence://SEC-2026-018/OBS-01"
validation:
  expected_denied: "old_key_cannot_authorize_test_action"
  expected_allowed: "new_key_can_authorize_test_action"
  business_outcomes: "checkout_and_refund_reconciliation"
review_at_utc: "2026-12-01T03:00:00Z"
reopen_old_credential: "prohibited_until_security_clearance"
```

Mọi URI trong mẫu chỉ là **tham chiếu giả định**, không chứa credential thật. Có thể chưa biết `new_ref` khi mới lập phiếu: ghi `pending` và bổ sung qua audit thay vì bịa giá trị.

## 9. Cấp credential mới: ít quyền, đường tạo đáng tin và phân phối an toàn

### 9.1. Điều kiện trước khi cấp

- Issuer/IAM/PKI có nằm trong phạm vi nghi bị xâm nhập không?
- Danh tính cần thay có thể tách khỏi identity dùng chung?
- Quyền mới có thể thu hẹp theo action/resource/tenant/environment không?
- Đường phát hành có audit, approval, khả năng xác thực người tạo và bảo vệ khóa riêng?
- Secret sẽ được lưu ở đâu, mã hóa/kiểm soát quyền/retention thế nào?
- Consumer sẽ nhận dữ liệu bằng API identity/secret manager hay bị chép thủ công?
- Có cần cập nhật allowlist, trust store, certificate chain hoặc đối tác không?
- Có giới hạn số credential active, rate limit hoặc thời gian propagation của issuer?

### 9.2. Phân phối tối thiểu

Ưu tiên giải pháp do tổ chức phê duyệt như managed secrets, workload identity, short-lived credentials hoặc key management phù hợp. Tránh:

- Đưa token vào repository, CI logs, Docker build args có thể ghi trong history, manifest công khai.
- Gửi private key qua email/chat.
- In credential trong exception stack trace, metrics label hoặc annotation.
- Copy secret sang máy cá nhân để “đối chiếu”.
- Ghi trực tiếp secret vào incident tracker/CMDB.
- Dùng một tài khoản chung không thể audit ai đã đọc/đổi secret.

Nếu một hệ legacy buộc dùng phương pháp ít an toàn hơn, Security và owner cần ghi **kiểm soát bù, thời hạn khắc phục và người chịu trách nhiệm**, không mặc định xem đó là chấp nhận lâu dài.

### 9.3. Nên có hai lớp kiểm tra

1. **Access-control check:** credential mới chỉ có quyền tối thiểu và không thể làm những hành động ngoài mục đích.
2. **Business-flow check:** với quyền mới, consumer vẫn hoàn tất hành trình cuối như checkout → callback → order confirmed, không chỉ xác thực “login OK”.

## 10. Phân phối không đồng nghĩa consumer đã nạp bản mới

Một secret mới được cập nhật trong vault không bảo đảm tiến trình dùng ngay. Các mô hình thường gặp:

| Cách tiêu thụ | Hành vi cần dự kiến | Rủi ro rotation |
| --- | --- | --- |
| Đọc secret **mỗi request** | Có thể cập nhật nhanh, tùy cache/throttle | Throttle, lỗi secret manager gây outage |
| Đọc lúc **startup** | Chỉ thay khi process/pod reload hoặc restart | Phiên bản cũ tiếp tục dùng bí mật đã revoke |
| Sidecar/agent đồng bộ file | Secret file đổi theo chu kỳ | Ứng dụng có thể không watch/reopen file |
| Env variable | Thường cố định với process đã chạy | Update Kubernetes Secret không tự thay env của pod đang chạy |
| Client pool/DB connection | Session cũ có thể tồn tại | Revoke làm connection mới lỗi; session cũ có thể sống tiếp |
| Serverless/concurrency pool | Một số invocation/container vẫn dùng bản cache | Phiên bản cũ–mới cùng chạy trong một thời gian |
| Scheduled job | Không chạy trong đợt canary | Lỗi chỉ xuất hiện cuối ngày/tháng |
| Edge/mobile application | Client do người dùng kiểm soát, cập nhật chậm | Không thể đặt long-lived server secret vào client |
| Integration bên thứ ba | Có quy trình xác nhận và propagation riêng | Provider có thể chỉ cho một key active, thời gian đổi khó dự đoán |

### 10.1. Kubernetes: hai ngữ nghĩa không được lẫn

- **Secret được nạp qua biến môi trường:** container đang chạy thường không nhận giá trị mới chỉ vì Secret object được cập nhật; cần cơ chế rollout/recreate có kiểm soát.
- **Secret được mount dạng volume:** nội dung có thể được cập nhật sau độ trễ theo cơ chế kubelet, **nhưng ứng dụng phải thực sự đọc lại file**; mount bằng `subPath` có hạn chế cập nhật đặc thù.
- **External secrets/CSI:** behavior phụ thuộc controller/driver, secret store, cache và cấu hình.

Bởi vậy, phải **kiểm chứng consumer thực tế đã đổi phiên bản tham chiếu**, không suy từ lệnh cập nhật Secret thành công.

### 10.2. Ví dụ triển khai config có tham chiếu version, không để lộ secret

```yaml
# Ví dụ cấu hình tham chiếu phiên bản, không chứa khóa thật.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-callback-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-callback-worker
  template:
    metadata:
      labels:
        app: checkout-callback-worker
      annotations:
        credential-version: "v2-reviewed"
    spec:
      containers:
        - name: worker
          image: registry.example.invalid/checkout-worker:approved-digest-ref
          env:
            - name: PAYMENT_API_KEY
              valueFrom:
                secretKeyRef:
                  name: payment-provider-b-current
                  key: api-key
```

**Không triển khai nguyên văn.** Tên registry, image và reference là placeholder. Annotation version có thể giúp trigger rollout nếu thay đổi pod template, nhưng **không chứng minh** secret của mọi pod đúng hoặc key đã được issuer chấp nhận. Production cần image digest thực đã kiểm tra, rollout strategy, readiness dựa vào kết quả phù hợp, quyền namespace, và cách xác minh end-to-end.

## 11. Overlap hai credential: công cụ bảo trì, không phải quy luật bắt buộc

Trong planned rotation, hệ có thể chấp nhận **old và new key đồng thời trong một khoảng ngắn**, cho phép consumer chuyển dần. Nhưng khi old key có khả năng bị chiếm, overlap kéo dài **cửa sổ lạm dụng**.

### 11.1. So sánh ba chiến lược

| Chiến lược | Ưu điểm | Rủi ro | Khi cân nhắc |
| --- | --- | --- | --- |
| **Revoke old trước, rồi cấp/chuyển new** | Ngăn old nhanh nếu revoke thực sự có hiệu lực | Có thể gây gián đoạn ngay | Credential nghi bị dùng trái phép và nguy cơ chờ lớn |
| **Tạo new, chuyển consumer, sau đó revoke old** | Dễ canary, giảm downtime | Old tiếp tục active trong overlap | Rotation được lên lịch, old còn được tin cậy |
| **Contain quyền/phạm vi old, triển khai new, rồi revoke hoàn toàn** | Có thể cân bằng access risk và continuity | Cần kiểm chứng hạn chế đã ngăn đúng hành vi | Rủi ro có thể khoanh ở action/resource và có Security approval |

Không phải provider nào cũng cho phép hai key active hoặc thay scope riêng của key. Có nơi rotate một key sẽ vô hiệu old ngay; có nơi cấp new song song nhưng thực thi revoke qua cơ chế khác. **Luôn xác nhận semantics và thử trên môi trường an toàn trước**.

### 11.2. Không biến grace period thành quyền “quay lại” khi có lộ lọt

Một grace period có thể hữu ích cho việc nâng cấp client, nhưng nếu old bị nghi lộ và có quyền dữ liệu nhạy cảm, Security IR phải quyết định liệu rủi ro overlap có chấp nhận được không. Nếu không, chọn containment ngay và **quản lý outage như một tác động cần giảm thiểu**, không giữ key hoạt động chỉ để KPI availability đẹp.

## 12. Token, session và cache: thời gian vô hiệu thực sự

Một số giả định dễ sai:

- “Đổi mật khẩu sẽ đăng xuất mọi thiết bị.”
- “Thu hồi refresh token sẽ hủy ngay mọi access token.”
- “Delete API key trong vault sẽ ngăn issuer chấp nhận nó.”
- “Rotate private key mới khiến chữ ký đã tạo trước không còn kiểm chứng.”
- “Một token `exp` còn hạn luôn có thể revoke ngay từ phía server.”

Thực tế phụ thuộc **kiểu token, hệ issuer, verifier, revocation list/introspection, session store, cache và TTL**.

### 12.1. Hai kiểu kiểm tra token phổ biến

1. **Stateful/online validation:** verifier hỏi session/issuer hoặc revocation state; có thể nhận biết revoke theo propagation/caching.
2. **Offline/stateless validation:** verifier kiểm tra chữ ký và claims; token đã cấp có thể còn dùng được tới hết hạn nếu không có cơ chế invalidation bổ sung.

Ví dụ nếu access token tối đa 15 phút, credential bị lộ lúc 09:00 và refresh token bị thu hồi lúc 09:02, **không được mặc định mọi access token hết hiệu lực lúc 09:02**. Security phải đánh giá session/issuer semantics, token audience, scope và khả năng cắt phiên theo chính sách.

### 12.2. Xác nhận theo nhiều cấp

| Cấp | Câu hỏi | Điều chứng minh |
| --- | --- | --- |
| Issuer | Credential cũ có được cấp token mới nữa không? | Hành vi phát hành/refresh sau revoke |
| Verifier | Một request thử an toàn với credential cũ bị từ chối? | Effective deny trong phạm vi kiểm thử |
| Session store | Các phiên/tokens liên quan đã bị xử lý? | State và audit theo cơ chế cụ thể |
| Resource policy | Có đường truy cập qua role/key khác? | Effective permissions/trust graph |
| Data plane | Hoạt động nghi vấn có tiếp diễn? | Logs độc lập có độ mới, source coverage |
| Business flow | Key mới có giúp giao dịch đúng/đủ không? | Synthetic, ledger, domain outcomes |

Nếu không thể thử old key một cách an toàn và hợp pháp, dùng công cụ chính thức đánh giá status/effective policy cùng audit; ghi giới hạn, không tạo request phá hủy hay phát tán credential.

## 13. TLS certificate và private key: khác với đổi API key

Rotation TLS có thêm yêu cầu **PKI trust, tên miền, expiry, chain và reload**.

### 13.1. Những loại tình huống

- **Certificate sắp hết hạn:** planned renewal có thể gia hạn certificate, nhưng cần quyết định có thay private key hay không theo policy.
- **Private key nghi bị lộ:** chỉ gia hạn certificate trên cùng private key **không xử lý nguy cơ khóa riêng bị lộ**; cần thay khóa và xử lý trust/revocation theo PKI.
- **Certificate chain/CA thay đổi:** consumer/client có thể thiếu trust root/intermediate.
- **Mutual TLS:** cả hai phía có thể phải chấp nhận/đổi identity hoặc trust bundle, chú ý thời gian rollout.
- **Signing certificate/key:** có thể cần hỗ trợ kiểm chứng chữ ký lịch sử hoặc token còn hạn theo policy, tránh cắt mọi verify một cách không cần thiết.

### 13.2. Kiểm tra trước cutover

| Mục | Phép kiểm tra |
| --- | --- |
| Subject/SAN | Tên host/service đúng |
| Validity | `notBefore`/`notAfter` và đồng hồ client đúng |
| Trust chain | Intermediate/root được client liên quan chấp nhận |
| Private key | Quyền truy cập tối thiểu; key mới nếu yêu cầu, không lộ trong logs |
| Termination points | LB, reverse proxy, ingress, service mesh, application endpoint |
| Reload | Config mới được thực sự nạp trên mọi replica |
| Client cohorts | Mobile/legacy/partner có trust store khác nhau? |
| Revocation semantics | OCSP/CRL hoặc cơ chế provider có hành vi và độ trễ cụ thể |
| Synthetic | Handshake, hostname check và luồng nghiệp vụ end-to-end |
| Audit/expiry monitoring | Cert inventory, source và alerts còn hoạt động |

Đừng chỉ nhìn trình duyệt của kỹ sư mở được website: hệ thống có thể có **nhiều client/region/mTLS peers** và trust khác nhau.

### 13.3. Quản lý thời gian trước hạn

Một cảnh báo còn 30 ngày chỉ có ích nếu có đủ thời gian phê duyệt, cấp/chuyển cert, kiểm tra đối tác và dự phòng rollback. Không dùng mốc cứng cho tất cả cert; xác định **lead time** theo nhà cung cấp, phụ thuộc và độ phức tạp của change.

## 14. Database credentials: connection pool và dữ liệu đang xử lý

Khi đổi mật khẩu DB hoặc thông tin xác thực của một service, có thể xảy ra:

- Connection cũ vẫn sống theo cơ chế server/session.
- New connection bắt đầu bị từ chối vì app cache giá trị cũ.
- Pool retry liên tục làm tăng tải DB.
- Transaction đang chạy bị rollback hoặc timeout.
- Worker nhận lỗi sau khi đã ghi một phần side effect vào hệ khác.
- Job batch không chạy trong window thử, nên lỗi xuất hiện muộn.

### 14.1. Kế hoạch chuyển đổi

1. Kiểm tra DB role, quyền, consumer và cách auth thực tế.
2. Đánh giá rủi ro credential cũ (theo kế hoạch hay nghi lộ).
3. Kiểm tra schema và transaction semantics; không gọi revoke “không gián đoạn” khi chưa biết pool behavior.
4. Cấp identity/credential mới đúng least privilege và phương án an toàn của DB/provider.
5. Chuyển consumer theo đợt với health check thật, test read/write hợp lệ bằng dữ liệu thử.
6. Theo dõi login failures, connection churn, pool saturation, transaction rollback và query latency.
7. Thu hồi cũ theo policy và kiểm tra session cũ/role tương đương.
8. Đối soát pending jobs, idempotency và tính đúng đắn dữ liệu sau cutover.

**Không đưa lệnh thay mật khẩu sản xuất trực tiếp vào tài liệu học để người dùng chạy không có ngữ cảnh.** Cần runbook chính thức cho engine và topology cụ thể, nhất là replication/failover.

## 15. CI/CD, cloud IAM và workload identity

### 15.1. Khi CI token/runner credential bị nghi lộ

- Tạm dừng hoặc giới hạn **đường phát hành liên quan** theo Security decision.
- Xác định source/build/runner/artifact/registry/provenance đã bị ảnh hưởng đến đâu.
- Không tạo credential mới bằng **chính runner không đáng tin** rồi giả định an toàn.
- Dùng kênh phát hành khẩn đã kiểm soát nếu cần vá nóng.
- Kiểm tra mọi consumer của credential cũ: publish artifact, deploy, IaC, secret retrieval, signing.
- Xác minh credential mới bị giới hạn quyền và artifact đang chạy khớp nguồn phê duyệt.

### 15.2. Cloud IAM role và temporary sessions

Một IAM principal có thể giả định nhiều role hoặc tạo sessions/tokens. Hạn chế một access key có thể không đủ nếu:

- Principal đã tạo key khác.
- Trust policy cho phép một identity liên quan.
- Session đã cấp còn hiệu lực theo cơ chế nhà cung cấp.
- Resource policy cho phép đường truy cập khác.
- Control plane có độ trễ propagation.

Vì vậy, quyết định security cần xét **khả năng gây hại đang tồn tại**, không chỉ số key đã revoke. SRE cần kiểm tra hậu quả của thay đổi quyền trên các service và đường recovery.

### 15.3. Workload identity giúp giảm bí mật lâu dài, không xóa trách nhiệm

Managed/workload identity có thể tránh phát long-lived key vào pod/runner, nhưng vẫn cần:

- Quản lý issuer/trust configuration.
- Giới hạn role, audience và resource.
- Audit token issuance và sử dụng.
- Giám sát quyền được mở rộng ngoài mục đích.
- Thay trust/credential khi issuer hoặc signing key có rủi ro.
- Kiểm tra service không vô tình phụ thuộc vào static secret cũ.

Đây là hướng cải tiến kiến trúc sau incident, không nhất thiết thực hiện toàn bộ trong lúc đang giảm thiểu khẩn cấp.

## 16. Ký số, webhook và giai đoạn chấp nhận chữ ký cũ

Hệ thống webhook hoặc message signing đôi khi dùng shared secret để ký/kiểm tra chữ ký. Một đổi key đơn giản có thể dẫn tới:

- Receiver từ chối webhook hợp lệ ký bằng key cũ đang transit.
- Provider và consumer cutover không cùng lúc.
- Event retry mang chữ ký/cách ký không khớp.
- Signature verification middleware dùng cache.
- Replay/idempotency bị xử lý sai, gây sự kiện trùng.

### 16.1. Phân biệt rotation verifier và signer

Nếu secret cũ **chưa bị lộ**, một hệ có thể có giai đoạn kiểm tra chữ ký với hai key trong một khoảng bounded để xử lý event transit, nhưng Security và owner phải đánh giá liệu đây có phải kiến trúc được phép không.

Nếu **secret đã lộ**, tiếp tục chấp nhận chữ ký bằng secret đó kéo dài khả năng kẻ không được phép tạo event trông hợp lệ. Có thể phải **chặn chữ ký cũ ngay** và xử lý event pending qua reconciliation/re-delivery được xác minh, không tiếp tục tin old signature vì convenience.

### 16.2. Điều kiện đúng đắn

- Event ID và idempotency không bị đổi nghĩa sau rotation.
- Cutoff rõ: event trước/sau thời điểm nào được xử lý theo chế độ nào.
- Có nguồn đối soát trạng thái cuối từ provider/hệ nghiệp vụ.
- Không tự lấy HTTP 200 trả webhook làm bằng chứng đã hoàn tất payment/booking.
- Nếu phải chặn event cũ, xác định queue/DLQ và trách nhiệm retry lại an toàn.
- Chỉ kiểm tra với fixture/test event được phê duyệt, không tạo thanh toán thật để thử secret.

## 17. Giảm nguy cơ gián đoạn bằng rollout có kiểm soát

Với **planned rotation** hoặc security-approved overlap, một rollout theo wave có thể giảm rủi ro:

| Wave | Mục tiêu | Gate trước chuyển tiếp |
| --- | --- | --- |
| **W0 — Inventory/baseline** | Biết các consumer, độ trễ, SLI, logs, provider contract | Owner và đường phản ứng khẩn rõ |
| **W1 — Non-production** | Xác minh cấp phát, auth, quyền và reload | Deny/allow test, synthetic hợp lệ |
| **W2 — Canary hạn chế** | Một replica/region/job test chuyển sang key mới | Auth success, user outcome, audit mới đủ |
| **W3 — Production expansion** | Các nhóm còn lại theo failure domain | Không tăng lỗi, latency/backlog và correctness |
| **W4 — Low-frequency consumers** | Batch, scheduled job, DR/partner flows | Đã thực thi thật hoặc có kiểm chứng theo hợp đồng |
| **W5 — Old decommission** | Vô hiệu bản cũ và đường tương đương | Security approval, effective deny và no legacy usage |
| **W6 — Post-change verification** | Xác nhận business/recovery và residual | SLI/SLO, đối soát, security audit và closure |

**Trong emergency compromise, W1–W4 không phải điều kiện trì hoãn việc revoke.** Security có thể yêu cầu containment trước, rồi sử dụng các wave để khôi phục an toàn dưới thời gian và rủi ro bị kiểm soát.

### 17.1. Các gate chặn mở rộng

Dừng hoặc hạn chế mở rộng rollout khi:

- Auth failure mới tăng ở consumer đã chuyển.
- Provider phản hồi signature/key invalid không giải thích được.
- SLI journey không hoàn tất dù HTTP gateway OK.
- Queue age/backlog vượt deadline nghiệp vụ.
- Audit hoặc notification missing làm mất khả năng quan sát.
- Một service không thể reload credential mà không gây data loss.
- Phát hiện principal/session cũ vẫn sử dụng key ngoài phạm vi cho phép.

Một số tình huống yêu cầu **tiếp tục containment nhưng tạm dừng recovery rollout**, không “rollback” sang credential nguy hiểm.

## 18. Phân biệt tín hiệu lỗi xác thực, phân quyền và hệ thống

### 18.1. Authentication khác authorization

- **Authentication (401 hoặc lỗi tương đương):** hệ không chấp nhận chứng cứ danh tính; nhưng giao thức/provider có thể dùng mã khác.
- **Authorization (403 hoặc lỗi tương đương):** danh tính có thể được nhận diện nhưng không đủ quyền; tuy nhiên không suy từ HTTP code đơn lẻ với mọi API.
- **Provider throttling/5xx/timeout:** có thể xảy ra đúng lúc rotation nhưng không phải lỗi credential.
- **TLS handshake/certificate error:** có thể do trust chain, hostname, private key/cert pair, client policy hoặc clock.
- **Application/domain failure:** đã xác thực nhưng thao tác không hoàn tất đúng hạn hoặc tạo dữ liệu sai.

Giữ các trường `error_class`, `operation`, `provider`, `credential_version_ref` (không phải secret), `environment` và `region` ở cardinality hợp lý để điều tra; tránh tạo metric label chứa token, session ID hay request ID động.

### 18.2. Bảng tín hiệu quan sát

| Tín hiệu | Có thể chỉ ra | Cần đối chiếu |
| --- | --- | --- |
| 401 tăng sau cutover | Consumer còn dùng key cũ, issuer không chấp nhận new, clock issue | Phiên bản cấu hình thực, logs, audit provider |
| 403 tăng | Quyền new quá hẹp hoặc resource policy/trust đổi | Effective policy và use cases hợp lệ |
| TLS handshake fail | Trust chain/cert reload/hostname, client version | Synthetic từ các peer và SAN/chain |
| Queue lag tăng | Authentication làm worker không hoàn tất job | Broker, callback, domain completion, retry |
| SLI toàn cục vẫn xanh | Có thể chỉ cohort nhỏ/low traffic bị lỗi | SLI theo provider/version/region và sample size |
| Secret manager trả 200 | Credential được ghi/đọc thành công ở store | Consumer thực dùng new? Issuer có chấp nhận? |
| No audit events | Không có hành vi mới **hoặc** nguồn thu bị hỏng | Presence, freshness, expected source coverage |
| Old key usage xuất hiện | Consumer chưa chuyển hoặc truy cập nghi vấn tiếp diễn | Principal, source và quyền, không phát tán key |

### 18.3. PromQL minh họa: lỗi xác thực sau cutover

Giả sử metric có counter `outbound_requests_total{service,provider,result}`, trong đó `result` phân loại hữu hạn:

```promql
sum by (service, provider) (
  rate(outbound_requests_total{
    environment="production",
    result="authentication_failed"
  }[5m])
)
/
sum by (service, provider) (
  rate(outbound_requests_total{
    environment="production"
  }[5m])
)
```

Cần xử lý mẫu số bằng 0, counter chưa khởi tạo, series `authentication_failed` vắng mặt, low traffic, sampling và metric missing. Biểu thức chỉ minh họa cách theo dõi **tỷ lệ lỗi**; production alert phải dùng SLI/end-to-end outcomes, số mẫu và nguồn độc lập, không coi “không trả series” là 0 lỗi.

### 18.4. PromQL minh họa: mất dữ liệu từ một collector

```promql
absent_over_time(
  credential_usage_audit_heartbeat_timestamp_seconds{
    environment="production",
    source="identity-provider"
  }[10m]
)
```

Nếu một vài region còn metric, selector chung vẫn có thể có dữ liệu và **không phát hiện thiếu một vùng**. Cần expected inventory theo từng nguồn/account/region và kiểm tra freshness, completeness, delivery đến người trực.

## 19. Đếm số consumer thực sự đã chuyển

Đừng chỉ nhìn số pod `Ready`. Có thể xây dựng **tỷ lệ chuyển đổi có kiểm chứng** trên inventory:

\[
\mathrm{migration\ coverage} =
\frac{\text{số consumer thuộc inventory đã xác minh dùng new}}
{\text{số consumer kỳ vọng thuộc phạm vi}}.
\]

Ví dụ inventory có 20 consumer:

- 16 pod/service đã được xác minh chạy với bản mới.
- 2 batch theo lịch đã hoàn thành thành công với new.
- 1 integration DR chưa được thử.
- 1 webhook consumer bên thứ ba chưa xác nhận.

Khi đó có **18/20 = 90% coverage** theo cách đếm consumer của inventory; không có nghĩa 90% request an toàn hoặc 10% người dùng bị lỗi. Hai consumer chưa kiểm chứng có thể là đường quan trọng nhất và không thể bỏ qua.

### 19.1. Tránh coverage giả

- Consumer chỉ được deploy chưa chắc đã **xác thực thành công** với new.
- Đếm replica có thể nhân đôi một logic consumer hoặc bỏ sót batch/DR.
- Có thể có consumer ẩn ngoài inventory.
- Một key cũ có thể vẫn dùng bởi một workload không quan sát được do logs mất.
- Cùng service ở nhiều region có thể nhận bản config khác nhau.

Hãy giữ **mẫu số và cách xác minh** rõ, đồng thời báo danh sách unknown thay vì làm tròn 100% để đóng change.

## 20. Bảo toàn chứng cứ khi credential bị nghi lộ

Một security incident có thể cần xác định:

- Credential bị tạo/phát hành khi nào, ai truy cập store?
- Secret có xuất hiện ngoài đường được phép không?
- Những identity/role/session nào đã dùng nó?
- Các hành động đọc/sửa/xóa nào thực sự thành công?
- Credential liên quan có quyền cấp key mới hay sửa audit không?
- Khoảng thời gian, vùng hoặc account nào mất logs?
- Có dữ liệu nhạy cảm bị tiếp cận hoặc hậu quả integrity không?

### 20.1. Những gì nên giữ

| Loại chứng cứ | Nội dung cần giữ | Tránh |
| --- | --- | --- |
| Identity/issuer audit | Event tạo, dùng, thay đổi quyền, revoke, nguồn và giờ | Dán token/raw secret vào incident |
| Secret store audit | Ai đọc/sửa và phiên bản tham chiếu | Xuất secret value chỉ để đối chiếu |
| Cloud/IAM audit | Action/resource/role/trust/session liên quan | Xóa role/event trước khi ghi record |
| CI/CD provenance | Commit, runner, build, artifact, approval | Xóa runner chưa đánh giá forensic |
| Application logs | Lỗi auth/permission, timestamp, operation class | Log headers chứa Authorization |
| Partner reports | Mốc usage, key identifier an toàn, trạng thái revoke | Gửi secret thật qua email |
| Domain events | Giao dịch pending/confirmed/refund và idempotency | Xóa DLQ/retry state làm mất dấu |

Chứng cứ cần provenance, thời gian, quyền truy cập, retention và chain of custody theo quy trình. **Nếu rủi ro đang tiếp diễn cần thu hồi ngay**, không trì hoãn containment chỉ để thu đủ logs; ghi những gì có thể mất và lý do quyết định.

### 20.2. Timeline không chỉnh lại mốc phát hiện

```text
02:07Z OBSERVED:
  Secret-store audit ghi credential được đọc bởi principal lạ.
  Chưa có kết luận dữ liệu đã bị lộ.

02:10Z DETECTED:
  Security on-call nhận tín hiệu có thể hành động; candidate opened.

02:12Z DECISION:
  SIL đánh giá risk cao, yêu cầu emergency revoke theo policy.

02:15Z ACTION:
  Issuer xác nhận đã nhận lệnh vô hiệu credential cũ.

02:18Z SECURITY_CHECK:
  Kiểm tra khả năng dùng cũ và các session theo cơ chế provider;
  còn một nguồn audit đang delay, ghi UNKNOWN.

02:25Z RECOVERY:
  Service owner đưa new credential vào pool đáng tin.

02:40Z BUSINESS_CHECK:
  Checkout mới hoàn tất; callback backlog vẫn tồn.

03:05Z RECONCILED:
  Xử lý pending đúng theo idempotency, không charge trùng trong
  phạm vi đã kiểm chứng.

04:10Z RECONSTRUCTED:
  Audit đến muộn cho thấy activity sớm hơn tại 02:02Z.
  Cập nhật activity estimate, không viết lại detected_at=02:10Z.
```

Đây là các mốc học tập. Trong thực tế, status “Issuer nhận lệnh” khác “revoke hiệu lực”, và status “không thấy key usage” cần có độ tin cậy của audit source.

## 21. Lựa chọn thu hồi khi có nghi vấn lộ bí mật

### 21.1. Mô hình quyết định

```mermaid
flowchart TD
    A[Credential nghi lộ / hết hạn / yêu cầu rotation] --> B{Có bằng chứng/rủi ro dùng trái phép đang diễn ra?}
    B -- Có hoặc hậu quả lớn --> C[Security IR đánh giá containment khẩn]
    B -- Không và còn tin cậy --> D[Planned rotation: test + canary + overlap có kiểm soát]
    C --> E{Có thể giới hạn năng lực gây hại đủ hiệu lực, nhanh và có kiểm chứng?}
    E -- Có --> F[Restriction hẹp + phát hành/thay thế new]
    E -- Không hoặc không đủ chắc --> G[Revoke/disable khẩn theo authority; chấp nhận service impact]
    D --> H[Migrate consumers theo wave + test]
    F --> H
    G --> I[Recovery plan từ identity/issuer tin cậy]
    I --> J[Kiểm chứng old denied + new allowed + business outcomes]
    H --> J
    J --> K{Security and service gates đạt?}
    K -- Chưa --> L[Escalation / containment bổ sung / điều tra khoảng mù]
    L --> J
    K -- Có --> M[Decommission old, điều tra/residual có owner, đóng theo policy]
```

**Không phải lúc nào cũng có thời gian, phương án overlap hoặc khả năng issuer cho thu hồi từng phiên.** Nếu không có, đó là **giới hạn kỹ thuật phải ghi**, không được làm như tính năng ấy tồn tại.

### 21.2. Khi issuer hoặc secret store cũng bị nghi không tin cậy

Phát hành key mới từ một hệ đã bị nghi xâm nhập có thể chỉ tạo thêm credential mà adversary tiếp cận được. Security/IAM cần đánh giá trust boundary; có thể phải chuyển qua **đường cấp phát/phê duyệt dự phòng được kiểm soát** và xác minh danh tính người thực hiện ngoài băng.

Không tự tạo tài khoản admin tạm không kiểm toán hoặc bỏ qua kiểm soát nguồn tạo key.

## 22. Recovery gates: bảo mật, độ tin cậy và dữ liệu

| Gate | Điều kiện nghiệm thu | Chủ sở hữu |
| --- | --- | --- |
| **G1 — Issuer trust** | Nguồn phát hành, quyền và audit đủ tin cậy | Security/IAM |
| **G2 — New scope** | Credential mới chỉ có quyền cần, không thêm privilege ngoài mục đích | IAM/Security |
| **G3 — Consumer migration** | Consumer trong inventory đã xác thực bằng new hoặc có phương án xử lý/owner | Service/SRE |
| **G4 — Old containment** | Credential cũ/related sessions bị xử lý và hành vi gây hại bị chặn trong scope | SIL/IAM |
| **G5 — Business availability** | Synthetic E2E, SLI/SLO theo provider/region/cohort đạt điều kiện | SRE/Service owner |
| **G6 — Data correctness** | Không thiếu/trùng thao tác, pending và DLQ có kết quả/owner | Data/Domain owner |
| **G7 — Observability** | Audit, metrics, logs, notification đủ presence/freshness/coverage | Security/Observability |
| **G8 — Evidence and obligations** | Evidence, timeline, trách nhiệm thông tin và giới hạn còn lại được quản lý | Forensics/Privacy/IC |
| **G9 — Residual and follow-up** | Batch/DR/low-frequency consumer, temporary access và action items có owner | IC/Service owners |

Một gate có thể được **chuyển sang trách nhiệm điều tra dài hạn theo policy**, nhưng không được tự xóa vì dashboard xanh. Nếu mở lại traffic khi có unknown quan trọng, IC phải ghi risk acceptance có thẩm quyền và giám sát bù.

### 22.1. Các mốc khác nhau

- `credential_replacement_requested_at`: khi có yêu cầu.
- `new_credential_issued_at`: khi issuer cấp mới.
- `new_credential_first_accepted_at`: khi lần xác thực mới thành công theo audit.
- `consumer_migration_verified_at`: khi phạm vi consumer đã được chứng minh.
- `old_credential_revoked_at`: khi issuer xử lý lệnh thu hồi.
- `old_credential_effectively_denied_at`: khi phạm vi kiểm chứng không còn chấp nhận.
- `security_contained_at`: khi đường rủi ro liên quan bị kiểm soát theo Security.
- `service_impact_ended_at`: khi hành trình người dùng hết lỗi mới.
- `residual_cleared_at`: khi pending và job tồn được xử lý.
- `incident_closed_at`: quyết định theo policy.

Trình tự có thể khác nhau giữa planned và emergency; đừng lấy một mốc `done` thay tất cả.

## 23. Case study A: key thanh toán lộ và checkout vẫn xanh

### 23.1. Bối cảnh giả định

Một nền tảng thương mại điện tử tích hợp provider P. Server trả `202` sau khi chấp nhận yêu cầu; callback và reconciliation mới tạo ra kết quả cuối. Một API key có quyền đọc trạng thái giao dịch và xác nhận webhook bị phát hiện nằm trong kho tạm không được phép. Các thời điểm và số liệu sau **đều giả định để đào tạo**.

| Mốc UTC | Tín hiệu | Quyết định và phép kiểm chứng |
| --- | --- | --- |
| **08:00** | Checkout gateway SLI xanh, callback completion bình thường | Baseline theo provider |
| **08:05** | Security nhận cảnh báo key xuất hiện ngoài secret store được duyệt | Suspected exposure, ghi reference |
| **08:07** | Audit usage cho thấy cùng key có request từ runtime lạ | Củng cố nghi vấn; cần kiểm tra provider logs |
| **08:09** | SIL và Payments on-call ACK, IC được kích hoạt | Phân vai và đánh giá nguy cơ đang diễn ra |
| **08:11** | Owner xác nhận 3 consumer và một batch cuối ngày dùng key | Dependency graph chưa hoàn toàn được chứng minh |
| **08:13** | SIL quyết định revoke khẩn do mức rủi ro, không đợi batch | Ghi risk/authority, bằng chứng có thể mất |
| **08:15** | Provider nhận thao tác revoke; key cũ bắt đầu bị từ chối theo kiểm chứng | Phân biệt issuer acknowledgement và effective deny |
| **08:17** | Một callback worker tiếp tục gửi key cũ trong cache và nhận auth failure | App chưa chuyển; không rollback dùng old |
| **08:20** | Credential mới cấp từ kênh đáng tin, scope được thu hẹp | Không để credential trong ticket/chat |
| **08:24** | Một worker canary dùng new thành công; synthetic checkout hoàn tất | Khả năng auth + domain outcome |
| **08:30** | Các worker còn lại chuyển sang new; provider status API ổn | Đếm consumer coverage và region |
| **08:38** | Pending callback giảm; một batch reconciliation vẫn chưa chạy | Chưa xác nhận full migration |
| **08:55** | Đối soát callback tồn, không charge trùng trong phạm vi kiểm tra | Data integrity được xác minh |
| **09:20** | Partner xác nhận old denied và không thấy usage mới qua nguồn audit đủ mới | Security validation với giới hạn scope |
| **Sau đó** | Security rà soát phiên, nhật ký và tác động dữ liệu; batch có owner test | Điều tra và residual follow-up |

### 23.2. Vì sao SLI gateway xanh không đủ?

Nếu API trả 202 trước khi xử lý xong, chỉ số HTTP success không đo **giao dịch hoàn tất**. Một key bị revoke có thể làm callback thất bại trong khi ingress vẫn thành công. SLI nên phản ánh outcome đã đến hạn, ví dụ:

\[
\text{completion success rate} =
\frac{\text{giao dịch hợp lệ hoàn tất đúng hạn}}
{\text{tổng giao dịch hợp lệ đã đến hạn}}.
\]

Mẫu số phải được định nghĩa rõ, loại thao tác chưa tới deadline và tính đến idempotency. Không tuyên bố đã phục hồi chỉ vì ingress 2xx.

### 23.3. Đánh đổi có chủ đích

Nếu đợi 25 phút để mọi consumer chuyển trước revoke, key nghi lộ có thể tiếp tục được dùng. Nếu revoke ngay, có thể mất một phần checkout trong khoảng ngắn. **SIL và IC phải ghi rõ** vì sao chấp nhận outage tạm, owner xử lý giao dịch tồn và nhịp thông báo cho support/đối tác.

### 23.4. Hành động hậu kiểm

- Tách key theo consumer và scope (callback/refund/report).
- Không dùng long-lived key tại nơi có thể dùng identity ngắn hạn.
- Tự động hóa rotation có kiểm soát, version inventory và canary.
- Bổ sung completion SLI, provider auth errors và queue watermark.
- Thử recovery khi revoke xảy ra **trước khi mọi pod reload**.
- Bảo vệ secret khỏi pipeline logs, staging artifacts và file tạm.
- Giao owner cho batch low-frequency/DR.
- Postmortem không đổ lỗi tập trung vào hệ thống thay vì cá nhân.

## 24. Case study B: thay DB password gây lỗi chậm sau khi deploy

### 24.1. Bối cảnh giả định

Một doanh nghiệp quay vòng mật khẩu DB theo lịch. Database cho phép một tài khoản ứng dụng có nhiều phiên hoạt động; application pool giữ connection lâu. Phần lớn request qua connection cũ vẫn hoạt động, làm dashboard ban đầu xanh. Sau một đợt scale-out, replica mới khởi tạo connection bằng password cũ và báo lỗi.

| Mốc | Quan sát | Bài học |
| --- | --- | --- |
| **10:00** | DB credential mới được cấp và config store đổi tham chiếu | Mới có issuer/store state |
| **10:05** | Một replica được restart, auth bằng new thành công | Canary được kiểm chứng hẹp |
| **10:10** | Các replica cũ dùng connection pool cũ nên vẫn khỏe | Không chứng minh đã reload |
| **10:20** | Password cũ bị revoke theo lịch | Có thể lộ consumer chưa chuyển |
| **10:28** | Autoscaler tạo replica, kết nối DB thất bại | Kiểm thử thiếu scale-out |
| **10:30** | API error rate tăng ở một cohort, SRE phát hiện | Thêm event vào timeline |
| **10:35** | SRE xác định env config còn tham chiếu old và image chưa reload đúng | Cần sửa distribution/restart policy |
| **10:42** | Rollout từ new secret và connection tests hoàn tất | Không tự khôi phục old nếu Security không cho phép |
| **10:50** | API SLI và DB pool metrics ổn, batch được kiểm tra | Recovery theo cohort |
| **11:10** | Job cuối giờ chạy thành công, audit không còn old usage | Migration coverage cao hơn |

Đây là ví dụ **planned rotation**, không có kết luận credential đã bị lộ. Biện pháp tránh tái diễn: canary **new connections**, thử scale-up, kiểm tra mọi replica có version đúng, pool reset/drain có kiểm soát và scheduled job.

### 24.2. Thứ tự khôi phục an toàn

Vì old credential chưa bị nghi compromise trong tình huống này, rollback **có thể** là lựa chọn theo change policy và provider semantics. Tuy nhiên, nếu security đã tuyên bố key cũ không an toàn, không được tái mở chỉ để giảm 5xx. Chọn phương án phát hành/áp dụng new đúng hơn, đánh giá service impact và truyền thông phù hợp.

## 25. Case study C: đổi certificate đúng hạn nhưng một client cũ lỗi

### 25.1. Bối cảnh giả định

Một edge proxy đã cài chứng chỉ TLS mới, có SAN đúng và thời hạn hợp lệ. Web desktop thành công; một số client legacy và partner dùng trust store cũ nên handshake fail.

| Điều quan sát | Giải thích có thể | Phép kiểm chứng |
| --- | --- | --- |
| Desktop browser vào được | Browser tin chain mới | Chưa đại diện mobile/partner |
| Legacy client handshake fail | Thiếu intermediate/root hoặc policy TLS khác | Client cohort, trust chain, error class |
| Một region vẫn dùng certificate cũ | Rollout/cache giữa các termination points lệch | Kiểm tra từng LB/ingress |
| Server báo cert mới đúng | Config ở một điểm đã đổi | Xác minh tất cả endpoint thực |
| Synthetic HTTP 200 | Probe dùng trust store khác client thật | Synthetic đa loại client đã phê duyệt |
| Cert cũ gần hết hạn | Cần hoàn tất cutover trước deadline | Owner, provider SLA và rollback guard |

Giải pháp không phải mặc định **bật chấp nhận TLS yếu** hoặc tắt kiểm tra certificate. Cần đánh giá trust chain, client compatibility, đường nâng cấp hoặc điều chỉnh rollout được Security/PKI phê duyệt.

## 26. Định lượng tác động và thời gian cửa sổ rủi ro

### 26.1. Tính downtime của một cohort

Giả sử một provider có 1.200 giao dịch hợp lệ/10 phút. Trong 4 phút sau revoke, chỉ 30% luồng callback hoàn tất đúng hạn và không có fallback; các giả định tốc độ đều cho ta:

\[
120\ \text{giao dịch/phút}\times4\text{ phút}=480
\]

Nếu 30% hoàn tất, số chưa hoàn tất đúng hạn trong cửa sổ xấp xỉ:

\[
480\times(1-0.30)=336.
\]

**336 là số ước lượng thao tác không hoàn tất đúng hạn**, không có nghĩa 336 đã mất dữ liệu, bị thu tiền trùng hay còn pending tại thời điểm kiểm tra. Cần đối soát theo operation ID và kết quả cuối thực tế.

### 26.2. Cửa sổ old key còn chấp nhận

Ví dụ planned rotation:

- New issued 09:00.
- Canary pass 09:10.
- Consumer cuối chuyển 09:40.
- Old revoke effective 09:45.

Khoảng new/old cùng có thể được chấp nhận có thể kéo dài **45 phút** kể từ 09:00 trong giả định issuer cho overlap từ lúc cấp new; đây là **một khoảng quản trị rủi ro**, không phải bằng chứng đã có lạm dụng 45 phút.

Trong emergency, mục tiêu có thể là cắt old sớm nhất **đủ an toàn theo severity**. Không đánh đổi một “số phút overlap đẹp” với nguy cơ lộ dữ liệu đang tiếp diễn.

### 26.3. Lập ngân sách thời gian cho rotation

Tổng thời gian từ quyết định đến kiểm chứng có thể xấp xỉ:

\[
T_{\mathrm{total}} =
T_{\mathrm{approval}} + T_{\mathrm{issuance}} +
T_{\mathrm{distribution}} + T_{\mathrm{rollout}} +
T_{\mathrm{verification}}.
\]

Đây là mô hình kế hoạch **các bước nối tiếp**; nếu một số công việc chạy song song, không cộng tuyến tính. Với planned rotation, phải bắt đầu đủ sớm so với expiry; với emergency, rủi ro có thể buộc bỏ bước overlap/rollout thông thường để containment trước, rồi thực hiện recovery.

## 27. Truyền thông khi thay credential gây tác động người dùng

### 27.1. Mẫu cập nhật nội bộ cho IC

```text
Incident: SEC-... / INC-...
Detected at: [UTC] qua [nguồn + reference]
State:
  Security: [suspected / containment active / investigation ongoing]
  Credential: [old risk, new issued, effective revoke status]
  Service: [healthy / degraded / recovering]
  Evidence: [secured / gaps]

Observed:
- [Issuer/IdP audit, principal, action và kết quả]
- [Consumer/region đang dùng credential version nào]
- [User-facing SLI, callback completion, backlog]

Unknown:
- [Credential/session khác còn hiệu lực?]
- [Consumer DR/batch chưa chạy?]
- [Audit thiếu nguồn nào?]

Decisions:
- [Người phê duyệt, emergency revoke/overlap, scope, mốc]
- [Phương án service recovery, owner và điều kiện mở rộng]

Next:
- Security: [verify old deny, scope và audit]
- SRE: [new allow, rollout, user outcomes]
- Data: [reconcile pending/duplicates]
Next update: [UTC/offset]
```

### 27.2. Hướng dẫn khách hàng và đối tác

Thông báo cần phân biệt:

- **Tác động đã xác minh:** ví dụ xác nhận thanh toán đến trễ.
- **Công việc đang thực hiện:** đội đang kiểm tra kết quả giao dịch và kênh tích hợp.
- **Hành động người dùng:** chẳng hạn không thanh toán lại giao dịch pending khi chưa kiểm tra.
- **Khi nào cập nhật:** mốc thời gian và timezone.
- **Phần còn đang điều tra:** không khẳng định có rò rỉ dữ liệu chỉ vì thay credential.

Nội dung bảo mật/đối tác do Security, Privacy/Legal khi phù hợp, communications và owner liên quan duyệt. Không tiết lộ secret, chi tiết issuer nội bộ, dữ liệu khách hàng hay lỗ hổng chưa được kiểm soát.

## 28. Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| “Đã tạo key mới nên xong” | Consumer chưa nạp; old có thể còn active | Coverage, new allow, old deny, audit |
| Đổi secret trong vault và chờ pod tự cập nhật | Env/startup cache không tự reload | Reload/rollout strategy đã thử |
| Thu hồi rộng không có dependency map khi còn thời gian đánh giá | Outage, mất backup, CI và telemetry | Scope rõ; emergency authority nếu nguy cơ cần |
| Giữ key bị nghi lộ đến khi mọi batch xong | Kéo dài khả năng lạm dụng | SIL đánh giá revoke/containment ưu tiên |
| Tự rollback về old key bị compromise | Mở lại đường rủi ro | New/trusted identity và recovery plan |
| Dùng key mới quyền admin cho “chắc chạy” | Mở rộng blast radius | Least privilege, owner và policy tests |
| Đẩy token vào chat/CI logs để “test nhanh” | Tạo thêm lộ lọt | Reference và cơ chế secret delivery được duyệt |
| Chỉ thử một request `/health` | Không đo domain outcome/partner callback | Synthetic end-to-end, data reconciliation |
| Không rà access/refresh tokens và sessions | Revoke không hoàn chỉnh | Provider-specific revocation validation |
| Không kiểm tra client legacy/trust chain | TLS lỗi cục bộ | Multi-client/region validation |
| Bỏ scheduled job/DR khỏi inventory | Lỗi xuất hiện nhiều ngày sau | Low-frequency consumer plan |
| Dùng silence rộng để che 401/403 sau rollout | Mất cảnh báo security và outage | Alert có context, owner, expiry hẹp |
| Dùng “không còn audit event” làm bằng chứng | Collector có thể hỏng | Expected-source health và nguồn độc lập |
| Nới quyền để phục hồi mà không phê duyệt | Tái mở rủi ro | Security clearance + change control |
| Không lưu quyết định và trade-off | Khó điều tra, trách nhiệm mơ hồ | Timeline, decision log, postmortem không đổ lỗi |

## 29. Bài thực hành: rotation khẩn của service account dùng chung

### 29.1. Đề bài

Một tổ chức có ba dịch vụ production `checkout`, `refund`, `reporting` dùng credential `integrations-prod` của đối tác. Lúc 13:00 UTC:

| ID | Bằng chứng | Giới hạn |
| --- | --- | --- |
| **A** | Secret-store audit: credential bị truy cập từ một principal không có change ticket | Có thể là một job khẩn chưa ghi nhận |
| **B** | Provider audit: old key có request từ runtime chưa thuộc inventory | Chưa xác nhận actor trái phép |
| **C** | Checkout gateway 2xx bình thường nhưng callback completion giảm 8% | Có tác động domain cần xác minh |
| **D** | Refund job chỉ chạy mỗi 4 giờ, lần tới 15:00 | Không thể chứng minh hoàn tất trong canary 10 phút |
| **E** | Reporting batch 600 record đang pending, deadline 13:30 | Revoke ngay có thể làm trễ |
| **F** | Provider cho phép 2 API key active, nhưng chưa xác nhận revoke làm gì với session hiện tại | Semantics còn unknown |
| **G** | SRE xác nhận 6/8 replicas đọc secret lúc startup | Hai consumer khác có reload behavior riêng |
| **H** | Audit collector region-b đến chậm 12 phút | Không thể kết luận không có usage mới chỉ từ log trống |
| **I** | Security on-call nhận alert lúc 13:00, SRE ACK 13:03, IC declare 13:06 | Các mốc cần ghi riêng |

Security Incident Lead đánh giá có khả năng rủi ro lộ secret đang diễn ra. Có hai đề xuất:

- **A:** Giữ old active 30 phút để mọi consumer chuyển.
- **B:** Thu hồi ngay theo emergency policy, chấp nhận service impact và khôi phục bằng new/trusted identity.

**Yêu cầu thực hành:**

1. Liệt kê observed, suspected, unknown và tác động user/data đã có bằng chứng.
2. Vẽ dependency graph hoặc bảng consumer, gồm batch low-frequency và vùng thiếu audit.
3. Nêu điều kiện nào khiến A bị bác bỏ, hoặc B trở thành ưu tiên.
4. Lập kế hoạch cấp new, phân phối, reload và kiểm thử theo thứ tự có thẩm quyền.
5. Viết các phép kiểm tra `old denied`, `new allowed`, token/session và trust path tương đương.
6. Lập recovery gates cho callback, refund, reporting và dữ liệu tồn.
7. Ước tính số thao tác có nguy cơ khi callback completion giảm với tốc độ 500 thao tác/10 phút trong 20 phút, giả định tỷ lệ 8% áp dụng đều.
8. Nêu cách thu chứng cứ mà không chậm containment nguy hiểm.
9. Soạn handoff 90 giây cho IC.
10. Đề xuất ít nhất bốn action items và một tabletop drill.

### 29.2. Gợi ý lời giải

**Câu 1:** A, B là sự kiện audit đáng nghi; C là tác động domain có thể đang diễn ra, không chỉ availability. D–H là dependency/unknown: refund batch chưa chạy, provider session semantics chưa xác minh, replicas dùng startup cache, region-b collector trễ. Chưa có bằng chứng xác nhận toàn bộ key bị compromise hoặc dữ liệu đã bị lộ; rủi ro vẫn đủ để security triage khẩn.

**Câu 2:** Bảng consumer ít nhất gồm checkout callback workers (đủ replicas/regions), refund scheduled job, reporting batch, CI test/DR nếu inventory cho thấy có. Mỗi dòng phải có version, reload mechanism, auth test, business outcome, owner, deadline và trạng thái confirmed/unknown.

**Câu 3:** Nếu old key có khả năng đang bị sử dụng trái phép để đọc/sửa dữ liệu, **30 phút overlap có thể không được phép**. SIL có thể chọn B ngay theo policy dù gián đoạn. A chỉ cân nhắc nếu Security xác minh rủi ro chờ có thể chấp nhận và provider hỗ trợ thời gian overlap với giới hạn; không chọn chỉ vì mục tiêu SLO.

**Câu 4:** IC điều phối; SIL phê duyệt containment; IAM/partner owner cấp key mới qua đường tin cậy; SRE đưa new reference vào apps và rollout kiểm soát; service/data owner kiểm chứng callback/refund/reporting. Nếu B, thực hiện revoke có thẩm quyền trước/đồng thời với recovery, không cho rollback old.

**Câu 5:** Kiểm tra revoke status, thử auth được cho phép trong môi trường test/fixture, theo dõi provider audit; rà cached tokens, sessions, key khác/role tương đương. Old key bị từ chối theo phương pháp an toàn, new key thực thi đúng các hành động tối thiểu; nguồn audit phải còn mới và đủ vùng.

**Câu 6:** Checkout end-to-end completion và no duplicate; refund correctness sau scheduled run hoặc test có kiểm soát; reporting cutoff, job pending và deadline; SLI/queue, audit health, security gates. Nếu refund chưa thể test theo lịch, ghi owner và điều kiện verify theo policy, không giả định đã đủ 100% migration.

**Câu 7:** 500 thao tác/10 phút tương ứng 50/phút. Trong 20 phút có 1.000 thao tác đủ điều kiện theo giả định tốc độ đều; 8% không hoàn tất đúng hạn ≈ **80 thao tác**. Không suy 80 giao dịch mất tiền hoặc charge trùng; cần đối soát kết quả thực tế.

**Câu 8:** Thu references và logs/issuer audit, secret read records, principal, time, action, source, provider statement theo playbook; giữ bản gốc/metadata và phân quyền. Nếu risk cao đang diễn ra, không trì hoãn revoke chỉ để hoàn tất forensic; ghi evidence gap.

**Câu 9 — handoff mẫu:**

```text
Incident candidate: integrations-prod credential suspected exposure.
Detected 13:00Z qua security alert; Ops ACK 13:03Z, IC 13:06Z.
Observed: secret-store access ngoài change; provider usage từ runtime lạ;
checkout callback completion giảm ở cohort cần xác minh.
Unknown: actor, session revocation semantics, region-b audit delay,
scheduled refund job và toàn bộ consumers.
Security decision: SIL đang/đã phê duyệt containment theo policy.
Ops plan: new least-privilege credential; rollout theo reload semantics;
không rollback old khi bị nghi lộ.
Verification: old effectively denied; new allowed; payment/refund/report
outcomes, pending/duplicates và audit coverage.
Next update: [UTC, owner].
```

**Câu 10:** Tách key theo consumer, tự động inventory/version/reload, hỗ trợ emergency revoke/clean recovery, tăng monitoring domain completion, kiểm tra audit freshness, test low-frequency jobs và diễn tập callback pending khi revoke xảy ra sớm hơn dự kiến.

### 29.3. Tiêu chí đánh giá bài thực hành

| Khía cạnh | Chưa đạt | Đạt |
| --- | --- | --- |
| Security priority | Giữ old chỉ vì sợ outage | So sánh rủi ro exposure, issuer/session và chính sách |
| Ownership | Một kỹ sư tự làm mọi bước | SIL/IC/IAM/SRE/Data owner rõ quyền |
| Consumers | Chỉ thấy pod đang chạy | Thêm batch/DR/partner và unknown |
| Effectiveness | Chỉ nhìn secret store update | Old deny, new allow, token/session, audit |
| Correctness | Chỉ nhìn HTTP gateway 2xx | Domain completion, idempotency, reconciliation |
| Evidence | Gửi key vào chat hoặc xóa audit | Tham chiếu, provenance, bảo toàn theo playbook |
| Recovery | Tự rollback key cũ | Trusted credential, least privilege, security clearance |
| Communication | Khẳng định breach hoặc an toàn thiếu dữ kiện | Observed/suspected/unknown, nhịp cập nhật |

## 30. Runbook: thay thế credential có kiểm soát và ứng phó gián đoạn

```text
TRIGGER
- Key/token/secret/cert bị nghi lộ, dùng trái phép hoặc sắp hết hạn.
- Security IR yêu cầu revoke/rotate khi production có phụ thuộc.
- Auth failures/handshake errors tăng sau thay credential.
- Một credential dùng chung liên quan nhiều service/partner.

INTAKE
1. Ghi nguồn, event/received/detected_at UTC, actor/action/resource.
2. Phân loại planned vs emergency; observed/suspected/unknown.
3. Xác định owner, issuer, principal, scope và các consumer.
4. Kiểm tra audit health và bằng chứng cần giữ theo playbook.
5. Gọi SIL/IC/IAM/SRE/Data/Partner khi phù hợp.

ASSESS
6. Hành vi rủi ro còn tiếp diễn? Hậu quả nếu chờ revoke?
7. Provider hỗ trợ revoke, overlap và phiên hiện có như thế nào?
8. Inventory: pods, jobs, DB pools, CI, DR, regional/legacy clients.
9. SLI, end-to-end completion, batch deadline, queue và correctness?
10. Có trusted issuer/secret distribution path và rollback an toàn?

DECIDE
11. Security phê duyệt revoke/containment/overlap theo mức rủi ro.
12. IC thống nhất mục tiêu, trách nhiệm, nhịp cập nhật và trade-off.
13. IAM/PKI owner cấp credential mới với least privilege.
14. Ops đưa phương án rollout/reload và phép thử hợp lệ.
15. Nếu khẩn: containment sớm theo thẩm quyền, chấp nhận impact.

EXECUTE
16. Không gửi raw secret vào ticket/chat/CI log.
17. Thay reference qua secret system được duyệt.
18. Cập nhật consumers theo cơ chế reload thật; có canary nếu an toàn.
19. Xác minh issuer accepted, auth mới thành công, business flows đúng.
20. Revoke old theo Security decision; không hồi sinh compromised key.

VERIFY
21. Kiểm tra old effectively denied, related sessions/tokens và trust.
22. Rà consumer coverage gồm low-frequency, partner và DR.
23. Kiểm tra 401/403, TLS errors, latency, SLI, synthetic và queue.
24. Đối soát pending/duplicate/missing business operations.
25. Xác minh logs, audit source coverage và notification không bị mất.
26. Ghi mốc issuer/revoke/effective denial/user recovery riêng.

CLOSE / LEARN
27. SIL xác nhận containment; Service/Data xác nhận recovery.
28. Tồn đọng có owner, risk acceptance/pháp lý theo policy.
29. Cập nhật inventory, expiry alerts, runbook và change records.
30. Postmortem không đổ lỗi; diễn tập emergency revoke và batch/DR.
```

## 31. Checklist sẵn sàng vận hành

- [ ] Có inventory credential theo principal, issuer, owner, scope, environment và consumers.
- [ ] Có danh sách low-frequency consumers, scheduled jobs, DR và external partners.
- [ ] Ghi rõ loại secret/token/certificate, expiry và provider-specific revoke semantics.
- [ ] Có nguồn audit cấp phát, sử dụng, đọc secret, session và revoke có đủ coverage.
- [ ] Có escalation Security IR/IC/SRE/IAM/PKI/Service/Data với người dự phòng.
- [ ] Có cơ chế phê duyệt planned/emergency rõ, không trì hoãn containment nguy hiểm.
- [ ] Phân biệt overlap an toàn của planned rotation và nguy cơ exposure của emergency.
- [ ] Có phương án phát hành new từ issuer/đường phân phối đáng tin.
- [ ] New credential có quyền tối thiểu; không tạo admin/key dùng chung vô hạn.
- [ ] Không có secret thực trong source code, chat, ticket, metric, log và Docker layers.
- [ ] Biết consumer đọc key lúc startup, lúc request hay qua cache/sidecar/volume.
- [ ] Đã thử reload/rollout, scale-out, pool reconnect và cách consumer nhận new.
- [ ] Có phương án xử lý session, access/refresh tokens, role/trust tương đương.
- [ ] Với TLS, kiểm tra SAN/chain/private key, reload mọi termination point và client cohorts.
- [ ] Với DB, kiểm tra connection pools, transactions, batch và failover.
- [ ] Với webhook/payment, có idempotency, reconciliation và cutoff an toàn.
- [ ] Có phép thử **old denied + new allowed** không gây tác động phá hủy.
- [ ] Có SLI end-to-end theo provider/region/cohort, không chỉ gateway 2xx.
- [ ] Có monitoring 401/403/handshake failure, queue lag và business completion.
- [ ] Có nguồn audit health/expected inventory và fallback khi telemetry mất.
- [ ] Có recovery gates: security, consumer coverage, correctness, observability và residual.
- [ ] Không tự rollback sang credential bị nghi compromised khi service lỗi.
- [ ] Có kịch bản diễn tập revoke sớm, version lệch giữa pods, batch chưa chạy.
- [ ] Change/incident timeline ghi người duyệt, issuer, thời điểm hiệu lực, tác động và kết quả.
- [ ] Postmortem giao action items với owner, deadline và bài kiểm thử nghiệm thu.

## 32. Ghi nhớ

**Thay thông tin xác thực là thay một năng lực truy cập đang được nhiều hệ thống sử dụng, không chỉ thay chuỗi bí mật trong kho lưu trữ.** Trước khi quyết định, phải biết danh tính, quyền, session, consumers, phương thức reload, dependency và hậu quả nghiệp vụ. Trong rotation có kế hoạch, có thể chuyển đổi theo đợt với khoảng chấp nhận song song đã duyệt; trong sự cố nghi lộ credential, việc giữ bản cũ hoạt động có thể không chấp nhận được và **Security IR có thể yêu cầu containment ngay**, dù dịch vụ chịu gián đoạn tạm thời. Incident Commander điều phối trách nhiệm; IAM/PKI kiểm soát issuer và trạng thái quyền; SRE/Service Owner kiểm chứng bản mới được dùng thật; Data Owner đối soát những thao tác chưa hoàn tất; Forensics bảo toàn chứng cứ. Chỉ hoàn thành khi **credential cũ không còn gây hại trong phạm vi được xác minh, credential mới có quyền vừa đủ, các consumer và hành trình người dùng hoạt động đúng, audit còn tin cậy và hậu quả tồn đã có chủ sở hữu**. Qua postmortem không đổ lỗi và diễn tập, tổ chức cải thiện cả an toàn lẫn khả năng vận hành liên tục.
