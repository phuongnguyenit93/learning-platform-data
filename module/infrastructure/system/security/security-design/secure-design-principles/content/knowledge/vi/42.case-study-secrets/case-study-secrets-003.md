# Secret access theo workload identity

**Secret access theo workload identity** là cách thiết kế hệ thống trong đó một tiến trình, container, job hoặc service được cấp **danh tính máy (workload identity) có thể xác minh**, rồi sử dụng danh tính ấy để xin **đúng quyền truy cập secret cần thiết**, thay vì đóng gói một khóa dùng chung và tồn tại lâu dài vào mã nguồn, image hoặc file cấu hình.

Trong bài học này, **secret** là thông tin cần bảo vệ khỏi truy cập trái phép, chẳng hạn credential truy cập database, khóa ký, API credential với hệ thống thanh toán, certificate private key hoặc token của dịch vụ bên thứ ba. **Workload identity** là danh tính gắn với một thực thể tính toán cụ thể; nó có thể được chứng minh thông qua token do hệ thống tin cậy phát hành, danh tính đám mây có liên kết kiểm chứng, hoặc certificate/workload attestation phù hợp. **Danh tính không tự đồng nghĩa với quyền được đọc mọi secret**: một hệ thống đúng phải xác thực workload và áp chính sách cấp quyền theo principal, secret, hành động, môi trường và bối cảnh.

Đây là một **case study** thuộc chương **Case study secrets** trong module **Secure Design Principles**. Bài học tập trung vào cách vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giới hạn ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống** trước khi triển khai một kiến trúc truy cập secret mới.

> **Nguyên tắc trung tâm:** workload chỉ được nhận một khả năng truy cập secret sau khi **danh tính đã được kiểm chứng** và **chính sách cho phép đúng secret, đúng hành động, đúng môi trường, trong thời hạn cần thiết**. Khi không chứng minh được các điều kiện đó, hệ thống không được tự quay về khóa dùng chung có đặc quyền rộng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt workload identity với user identity, API key tĩnh, service account và secret authorization.
2. Mô hình hóa trust boundary giữa workload, orchestrator, identity provider, token exchange, secret manager, database và dịch vụ bên ngoài.
3. Thiết kế luồng **bootstrap identity → verify → authorize → retrieve/use secret → rotate/revoke → audit**.
4. Đề xuất chính sách **least privilege** theo service, namespace, môi trường, secret version, tenant và operation.
5. Đánh giá token audience, issuer, expiry, workload binding, network identity và rủi ro **confused deputy**.
6. So sánh cách nhận secret trực tiếp qua SDK, sidecar/agent, volume, CSI và broker trung gian.
7. Viết test mô phỏng nhầm danh tính, sai audience, token hết hạn, pod bị thay, secret manager lỗi, rotation và credential leak.
8. Xây dựng kế hoạch di trú khỏi static credential, đặt tiêu chí Go/No-Go và runbook khi workload identity bị chiếm.

## 1. Case study: nền tảng SaaS xử lý hóa đơn và thanh toán

**Bối cảnh giả định:** nền tảng **LedgerFlow** phục vụ nhiều doanh nghiệp. Hệ thống gồm các service và worker sau:

| Workload | Chức năng | Secret thực sự cần |
|---|---|---|
| `api-gateway` | Nhận HTTP request, xác thực người dùng, điều phối | Không cần secret thanh toán/DB quản trị |
| `invoice-api` | Đọc và cập nhật hóa đơn theo tenant | Credential DB giới hạn quyền cần thiết |
| `payment-worker` | Xử lý yêu cầu thanh toán đã được xác minh | Credential tới payment provider, quyền rất hẹp |
| `report-worker` | Tổng hợp báo cáo theo tenant | Credential đọc dữ liệu/đối tượng trong scope |
| `notification-worker` | Gửi thông báo | Credential dịch vụ email, không cần payment key |
| `ops-migrator` | Migration có kiểm soát | Credential tạm thời, phạm vi và approval riêng |

Ở phiên bản đầu tiên, các workload đều nhận biến môi trường:

```text
APP_SHARED_CLOUD_ACCESS_KEY=...
PAYMENT_PROVIDER_API_KEY=...
DB_ADMIN_PASSWORD=...
```

Mỗi secret được copy qua nhiều pipeline, image và công cụ chạy job. Khi `report-worker` bị khai thác qua parser của tài liệu tải lên, nó có thể đọc credential thanh toán dù công việc này **không liên quan đến thanh toán**. Thay vì một lỗi giới hạn trong báo cáo, attacker có thể dùng credential rộng để thực hiện hành động ở miền payment.

Đội kiến trúc đặt yêu cầu: **bỏ chia sẻ credential giữa các workload**, và **workload phải tự chứng minh danh tính bằng cơ chế của hạ tầng trước khi nhận quyền đọc secret**.

### 1.1. Những kết quả cần đạt

- `report-worker` không thể đọc secret của `payment-worker`, kể cả biết chính xác tên/path secret.
- `payment-worker` không thể đọc credential quản trị DB hoặc secret production của môi trường khác.
- Pod/job chạy trong namespace khác không được mạo danh service account thanh toán.
- Secret không được nhúng vào source code, image, commit, log, tracing hoặc message queue.
- Workload mới chỉ đọc được secret khi có identity và policy được phê duyệt; thiếu mapping không đồng nghĩa quyền mặc định.
- Credential được cấp có thời hạn và phạm vi phù hợp; hỗ trợ rotation/revocation và audit thực tế.
- Khi identity provider hoặc secret manager không khả dụng, workload không tự bật cơ chế dùng khóa toàn quyền.

### 1.2. Những giả định ban đầu

Case study dùng một orchestrator kiểu Kubernetes, một identity issuer đã được cấu hình tin cậy, một secret manager và một payment provider. Ví dụ YAML, JSON, TypeScript chỉ **minh họa cách thiết kế**, không phải cấu hình chạy nguyên văn cho một sản phẩm cụ thể. Từng nền tảng cloud có cách federation và policy khác nhau; cần kiểm tra hành vi thực tế tại nơi triển khai.

## 2. Workload identity không phải “một secret mới đặt tên đẹp”

Một workload identity có thể được biểu diễn bởi:

- **Service account identity** đã ràng buộc vào Pod/job được phép chạy.
- **OIDC/JWT assertion** do issuer tin cậy cấp cho workload với `iss`, `sub`, `aud` và lifetime được kiểm tra.
- **Certificate identity** với trust chain và cơ chế cấp phát/rotation phù hợp, ví dụ workload identity qua mTLS.
- **Cloud workload identity** liên kết principal ở orchestrator với identity/quyền ở cloud thông qua một trust configuration đã phê duyệt.

Nhưng bất kỳ chứng chỉ, token hoặc identity credential nào cũng có thể bị **đánh cắp và sử dụng lại trong phạm vi của nó** nếu môi trường runtime bị chiếm. Lợi ích đến từ **nguồn cấp được xác minh, phạm vi hẹp, TTL giới hạn, cơ chế ràng buộc và khả năng thay thế/thu hồi**, không phải từ việc token “không phải secret”.

### 2.1. So sánh hai kiến trúc

| Tiêu chí | Static shared key | Workload identity + scoped access |
|---|---|---|
| Nguồn danh tính | Ai có key đều có thể gọi | Identity được phát và kiểm tra theo workload |
| Phân quyền | Thường dùng chung nhiều service | Mỗi service/job có policy theo resource/action |
| Phạm vi rủi ro | Lộ một key có thể ảnh hưởng nhiều workload | Có thể giới hạn blast radius theo workload |
| Thời gian hiệu lực | Hay dài hạn, rotation thủ công | Assertion/session/capability có thể ngắn hạn |
| Cách cấp credential | Copy qua config/image/CI | Trao đổi identity lấy quyền qua broker/secret manager |
| Thu hồi | Thường phải rotate key ở mọi consumer | Thu hồi trust/grant/secret và dừng cấp phiên mới; cần kiểm tra session còn sống |
| Audit | Một shared key khó quy về service | Có principal/workload có thể xác minh |
| Rủi ro còn lại | Sao chép key, quyền rộng | Compromised Pod/issuer/IAM, token theft, metadata SSRF, misconfiguration |

**Không phải mọi secret đều biến mất.** Workload identity giải quyết **cách chứng minh ai đang yêu cầu**; bản thân ứng dụng có thể vẫn cần secret downstream như một API key của nhà cung cấp chưa hỗ trợ federation. Khi đó secret cần được **cấp đúng phạm vi, thời hạn, phiên bản, kênh và cơ chế thu hồi**, thay vì copy cố định vào mọi workload.

### 2.2. Bốn lớp cần phân biệt

1. **Workload authentication:** workload có đúng là `payment-worker` được triển khai theo chính sách không?
2. **Secret authorization:** principal này có quyền đọc secret `payment-provider/production/charge` hay không?
3. **Downstream authorization:** secret được cấp có thể thực hiện những thao tác gì với payment provider?
4. **Business authorization:** user/tenant hoặc job có được phép thực hiện **khoản thanh toán cụ thể** không?

Việc nhận được secret hợp lệ **không thay thế business authorization**. Một worker có quyền gọi payment provider không được tự tạo giao dịch cho tenant khác chỉ vì nó đã xác thực với secret manager.

## 3. Tài sản và threat model

### 3.1. Những thứ phải bảo vệ

- Các giá trị secret và phiên bản secret, metadata nhạy cảm, access policy.
- Khóa/identity assertion dùng để yêu cầu secret; trust store và thông tin issuer.
- Service account, namespace, Pod/job identity, cloud role và chính sách liên kết.
- Dữ liệu tenant, payment intent, invoice state, báo cáo và audit events.
- Secret manager/control plane: đường tạo, sửa, rotate, delete, grant và policy.
- Pipeline CI/CD, image/container runtime, volume, logs, crash dump và backup.

### 3.2. Attacker giả định

| Tình huống | Quyền attacker có thể có | Cần giới hạn điều gì |
|---|---|---|
| RCE trong `report-worker` | Thực thi code với quyền report workload | Không đọc payment secret hoặc credential admin |
| Đọc được log/trace | Thấy telemetry của service | Không lấy được bearer token, secret, signed URL |
| Có một token workload đã lộ | Có credential có thể còn hiệu lực | Chỉ phạm vi `aud`/TTL/secret được phép; phát hiện và thu hồi theo mô hình |
| Producer giả trong queue | Gửi message/metadata | Không đổi workload identity hoặc tenant authorization |
| Đối tác giả mạo `X-Workload-Id` | Điều khiển HTTP header và payload | Không biến trường tự khai thành identity |
| Operator có quyền hạn chế | Có thể sửa manifest/config một phần | Không tự gán cloud role/secret permission ngoài phạm vi |
| Pipeline build bị xâm nhập | Có thể can thiệp artifact hoặc CI secrets | Không nhận production secret chỉ vì build chạy |
| Secret manager outage | Không thể lấy credential mới | Không bật static admin key hay bỏ policy |

Mô hình không giả định hypervisor, kernel, IdP hoặc control plane **bất khả xâm phạm**. Những miền đó vẫn cần policy, patching, phân tách quyền, theo dõi thay đổi và kế hoạch ứng cứu.

### 3.3. Bất biến bảo mật của LedgerFlow

**I1 — Provenance:** secret manager chỉ chấp nhận bằng chứng identity được xác minh từ issuer/trust chain đã phê duyệt; dữ liệu do client tự khai không được cấp quyền.

**I2 — Least privilege:** `payment-worker` chỉ được truy cập những secret cho payment operation được phê duyệt; `report-worker` không được truy cập payment secrets.

**I3 — Environment isolation:** identity môi trường test/staging không đọc được secret production; một namespace/workload khác không được mạo danh identity production.

**I4 — Resource binding:** quyền lấy secret bị ràng buộc với tên/ID/version/operation hoặc prefix có giới hạn, không phải toàn bộ kho.

**I5 — Safe failure:** không có assertion/decision hợp lệ thì không phát secret; lỗi không chuyển thành Permit.

**I6 — Secret confidentiality:** token và secret không bị ghi nguyên vào log, trace, event, crash report hoặc public artifact.

**I7 — Lifecycle:** rotation, expiry, revoke, restart, session cache và failover không phục sinh credential đã bị loại.

**I8 — Business boundary:** một workload có payment secret không được thực thi payment nếu job/tenant/business state không được phép.

**I9 — Auditability:** mọi request cấp quyền/secret và thay đổi policy quan trọng có bằng chứng actor/workload, decision, resource, outcome theo hợp đồng, không ghi giá trị secret.

## 4. Kiến trúc cũ: static key lan truyền ngoài miền tin cậy

```mermaid
flowchart TD
    CICD["CI/CD with static shared keys"] --> ENV["Image / Config / Env injection"]
    ENV --> API["invoice-api"]
    ENV --> PAY["payment-worker"]
    ENV --> REP["report-worker"]
    ENV --> NOTIF["notification-worker"]
    PAY --> PROVIDER["Payment provider"]
    REP --> DATA[("Reports / Tenant Data")]
    API --> DB[("Database")]
    COMP["Compromised report-worker"] -. "Reads shared credential" .-> REP
    REP -. "Credential can be abused outside report scope" .-> PROVIDER
```

Vấn đề chính:

1. **Secrets được phân phối trước khi cần** và có thể lưu ở nhiều nơi.
2. **Identity của caller không tách biệt**: một shared API key đại diện cho nhiều service.
3. **Phân quyền downstream quá rộng**: key có thể tạo, refund, đọc dữ liệu thay vì chỉ action cụ thể.
4. **Rotation tạo downtime** nếu một số consumer không được cập nhật.
5. **Audit yếu**: provider chỉ thấy shared key, khó biết service/job gốc.
6. **Bề mặt lộ rộng**: image, env, process inspect, CI output, debug, crash dump và backup.

### 4.1. Một số biện pháp không đủ

**Mã hóa biến môi trường trong repository** có thể giúp bảo vệ lúc lưu, nhưng nếu secret được giải mã và cấp rộng ở runtime thì workload bị chiếm vẫn có thể đọc. **Đặt secret vào Kubernetes Secret** cũng không tự thiết lập scope theo từng secret hoặc loại bỏ nguy cơ từ Pod có quyền mount nó. **Dùng Vault hoặc cloud secret manager** mà cấp một tài khoản global read cho tất cả workload vẫn chưa phải thiết kế least privilege.

## 5. Kiến trúc mục tiêu: chứng minh identity trước, cấp quyền sau

```mermaid
flowchart TD
    OP["Trusted Orchestrator / Identity Issuer"] -->|"Bound workload assertion"| PAY["payment-worker"]
    OP -->|"Different workload assertion"| REP["report-worker"]
    PAY -->|"Assertion + requested secret reference"| EX["STS / Identity Broker"]
    REP -->|"Assertion + requested secret reference"| EX
    EX --> VERIFY["Verify issuer, audience, signature, subject, expiry"]
    VERIFY --> POLICY["Policy: principal + environment + resource + action"]
    POLICY -->|"Permit only"| SM["Secret Manager / Dynamic Credential Issuer"]
    POLICY -->|"Deny / Unknown"| DENY["No secret issued"]
    SM -->|"Scoped, time-limited access"| PAY
    SM -->|"Report-only grant"| REP
    PAY --> PP["Payment Provider"]
    REP --> DB[("Report Data")]
    EX --> AUD[("Protected Audit")]
    POLICY --> AUD
    SM --> AUD
```

Luồng minh họa **STS/broker** là một lựa chọn kiến trúc, không phải mọi nền tảng đều có một service đúng tên này. Có hệ thống workload dùng OIDC federation trực tiếp với secret manager/cloud STS; có hệ thống workload thông qua agent/sidecar hoặc broker trung gian. Điểm chung là **verifier và policy trong miền tin cậy** thực hiện quyết định cấp quyền trước khi secret được đưa vào runtime.

### 5.1. Dòng xử lý cơ bản

1. Scheduler khởi tạo `payment-worker` đúng image, namespace, service account và profile đã phê duyệt.
2. Workload nhận một identity assertion ngắn hạn từ nguồn phát hành phù hợp.
3. Workload yêu cầu secret hoặc credential đúng resource, truyền assertion qua kết nối được bảo vệ.
4. Broker/STS/secret manager kiểm tra issuer, signature/trust chain, audience, subject, expiry và ràng buộc được hỗ trợ.
5. Policy xác định identity có quyền trên **secret cụ thể** và hành động yêu cầu hay không.
6. Chỉ khi có Permit, hệ thống cấp quyền/secret với TTL, scope hoặc lease phù hợp.
7. Workload sử dụng secret trong memory/file được bảo vệ theo thiết kế; downstream vẫn kiểm tra business action.
8. Renewal/rotation, thu hồi, audit và dọn secret được thực hiện theo hợp đồng vòng đời.

### 5.2. Các câu hỏi review ở từng bước

| Bước | Câu hỏi an toàn |
|---|---|
| Deploy | Ai có thể thay service account hoặc gắn role vào workload? |
| Bootstrap | Assertion do ai cấp, có thể bị copy/replay không? |
| Verify | Có kiểm tra đúng `iss`, `aud`, `sub`, chữ ký, thời hạn và key trust không? |
| Authorize | Scope có dựa vào identity được xác minh hay field do workload tự khai? |
| Issue | Cấp đúng secret/version/action/TTL hay cấp global token? |
| Consume | Secret có đi vào log, env, shared memory hoặc message không? |
| Renew | Có refresh trước hạn, xử lý lỗi hữu hạn, chống dùng credential đã revoke? |
| Revoke | Dừng cấp phiên mới có đủ không, phiên/downstream key cũ còn hiệu lực bao lâu? |
| Audit | Có chứng minh được ai đã xin và đã nhận quyền nào mà không lộ giá trị secret? |

## 6. Trust boundaries: identity, policy, data plane và control plane

### 6.1. Bản đồ ranh giới

| Ranh giới | Dữ liệu đi qua | Authority | Rủi ro |
|---|---|---|---|
| CI/CD → Orchestrator | Image digest, service account, runtime profile | Deployment policy/approval | Gắn identity mạnh cho code độc hại |
| Orchestrator → Workload | Projected token/certificate | Trusted issuer/binding | Token bị lộ hoặc gán sai workload |
| Workload → STS/Broker | Assertion, secret ID, request context | Identity verifier | Spoof claim, replay, wrong audience |
| STS/Broker → Policy | Verified principal và requested action/resource | IAM/PDP | Confused deputy, default allow |
| Broker → Secret Manager | Authorized resource access | Scoped service identity | Broker có quyền quá rộng, bypass policy |
| Secret Manager → Workload | Secret/version hoặc leased credential | Authorized secret reader | Secret leak, lifetime quá dài |
| Workload → Downstream | API credential hoặc mTLS session | Downstream authn/authz | Business operation vượt quyền |
| Audit plane | Actor/workload, resource reference, outcome | Protected collector/store | Lộ token/secret hoặc thiếu evidence |

### 6.2. Identity từ user và workload là hai loại bằng chứng khác nhau

Một user `alice` có quyền yêu cầu hoàn tiền không có nghĩa mọi worker đang chạy đều được tự ý hoàn tiền. Ngược lại, `payment-worker` có quyền đọc payment credential không chứng minh **yêu cầu hoàn tiền cụ thể** đã được Alice hoặc người có thẩm quyền cho phép.

Đối với tác động nhạy cảm cần **hai lớp quyết định**:

1. **Workload permission:** tiến trình có thể dùng payment capability không?
2. **Business permission:** job có actor, tenant, amount, state, approval và idempotency hợp lệ không?

**Confused deputy** xảy ra khi một workload có quyền cao bị điều khiển thực hiện hành động thay một caller không có quyền. Broker và domain service cần ràng buộc request với **principal, resource, operation và bằng chứng phê duyệt** phù hợp, thay vì chỉ tin một `tenant_id` hoặc `actor_id` trong payload.

## 7. Bootstrap workload identity và federation

### 7.1. Hai câu hỏi không thể bỏ qua

- **Ai chứng minh workload là ai?** Identity issuer hoặc cơ chế cấp certificate dựa trên trust/attestation của hạ tầng.
- **Ai cho phép identity đó lấy secret nào?** IAM/secret manager policy độc lập, không tự suy từ tên Pod hoặc label do caller khai.

### 7.2. Luồng OIDC federation tổng quát

```mermaid
sequenceDiagram
    autonumber
    participant K as Trusted Workload Issuer
    participant W as payment-worker
    participant STS as Trusted Token Exchange / STS
    participant SM as Secret Manager
    participant P as Payment Provider
    K-->>W: Short-lived workload assertion
    W->>STS: Assertion, intended audience, resource request
    STS->>STS: Verify issuer, signature, audience, subject, expiry
    STS->>STS: Evaluate identity-to-role trust conditions
    alt Valid and permitted
        STS-->>W: Scoped temporary access credential
        W->>SM: Request authorized payment secret
        SM->>SM: Verify role, resource and action policy
        SM-->>W: Permitted secret/version
        W->>P: Authorized payment operation
    else Invalid or unavailable
        STS-->>W: Denied/unavailable without credential
    end
```

**Cần phân biệt:** workload assertion gửi cho STS là bằng chứng để trao đổi; temporary access credential mà STS cấp **không nhất thiết là secret của payment provider**. Nếu provider có thể nhận trực tiếp workload identity/federated identity thì có thể không cần lấy static provider key. Nếu provider vẫn yêu cầu key, secret manager phân phối key đó theo chính sách.

### 7.3. Kiểm tra identity assertion

| Thuộc tính | Mục tiêu kiểm tra | Lỗi thường gặp |
|---|---|---|
| `iss` | Issuer trong trust set được phê duyệt | Tin issuer tùy ý từ token |
| Signature/key | Chữ ký đúng khóa tin cậy và algorithm allowlist | Tin `alg=none` hoặc key URL tùy ý |
| `aud` | Assertion dành cho **đúng STS/broker** | Token dành cho service khác được chấp nhận |
| `sub`/workload attributes | Danh tính exact, namespace/service account/role có authority | Pattern quá rộng cho mọi service trong namespace |
| `exp`/`nbf`/lifetime | Token còn hạn với độ lệch clock cho phép | Chấp nhận token quá hạn |
| Bound object/lease | Khi nền tảng hỗ trợ, token ràng buộc tới Pod/job/instance | Dùng token sau khi workload đã bị thay/hủy |
| Trust policy | Role mapping được cấu hình ở bên nhận | Chỉ dựa vào tên service mà caller tự đưa |
| Channel/replay | TLS, hạn chế lưu token; sender-binding khi có hỗ trợ | Bearer token bị lộ rồi dùng từ nơi khác |

**Offline JWT verification không mặc nhiên biết một Pod đã bị xóa hoặc service account vừa bị thu hồi.** Nếu yêu cầu thu hồi gần thời gian thực, cần hiểu thời hạn assertion, session của STS, cơ chế bound-object validation hoặc kiểm tra trực tuyến mà nền tảng hỗ trợ. Không khẳng định `exp` ngắn hạn đồng nghĩa revoke tức thời.

## 8. Ví dụ Kubernetes: service account chuyên biệt và projected token

Trong một môi trường Kubernetes phù hợp, có thể cấp service account riêng cho `payment-worker` và explicitly project token với audience dành cho secret broker. Ví dụ:

```yaml
# Ví dụ minh họa: phải điều chỉnh cho cluster, issuer, broker và policy thực.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payment-worker
  namespace: payments
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-worker
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payment-worker
  template:
    metadata:
      labels:
        app: payment-worker
    spec:
      serviceAccountName: payment-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.invalid/payment-worker@sha256:REPLACE_WITH_PINNED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: workload-identity
              mountPath: /var/run/workload-identity
              readOnly: true
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
      volumes:
        - name: workload-identity
          projected:
            sources:
              - serviceAccountToken:
                  path: assertion.jwt
                  audience: "ledgerflow-secrets-broker"
                  expirationSeconds: 3600
```

Giải thích các chi tiết quan trọng:

1. `automountServiceAccountToken: false` ngăn kiểu mount token service account mặc định; projected volume được khai báo rõ là **một đường cấp token có chủ đích**.
2. `audience` giúp giới hạn nơi token nên được chấp nhận; **broker phải thật sự xác minh audience**.
3. `expirationSeconds` là cấu hình thời hạn token được yêu cầu, không là bảo đảm tuyệt đối cho mọi issuer/cluster; runtime cần xử lý rotation và đọc token mới.
4. Không có quyền đọc Kubernetes API mặc định là điều cần mong muốn cho worker này; RBAC và admission policy vẫn cần kiểm chứng độc lập.
5. Image digest chỉ là placeholder; production phải dùng digest có thật, provenance/scan và kiểm soát deploy.
6. Cấu hình Pod **không tự tạo quyền cloud IAM hoặc secret manager**. Cần cấu hình federation trust riêng ở bên nhận, cùng policy secret theo principal.
7. Việc chiếm process trong Pod có thể cho attacker đọc projected token hiện hành. Token ngắn hạn giảm cửa sổ lạm dụng nhưng **không chặn ngay việc sử dụng token bị đánh cắp**.
8. Pod securityContext **không đủ** cho workload cố ý đối địch; cần kiểm soát network, filesystem, runtime/host và các lớp khác theo threat model.

### 8.1. Tách service account theo trách nhiệm

| Service account | Namespace/vai trò | Loại secret nên được cấp |
|---|---|---|
| `payment-worker` | payments / xử lý payment | Scoped provider credential hoặc dynamic session |
| `report-worker` | reports / xuất báo cáo | Read-only reporting credential theo scope |
| `notification-worker` | notifications / gửi email | Mail provider credential, không có payment |
| `ops-migrator` | ops / migration đã duyệt | Time-bound elevated grant, audit và approval |

Không coi việc khác namespace là bảo đảm độc lập về cloud role nếu trust policy ở bên nhận dùng wildcard quá rộng. **Chính sách liên kết principal ở STS/secret manager mới quyết định token từ đâu được trao đổi**.

## 9. Secret authorization: quyền theo workload, không chỉ “có token”

Khi broker xác thực thành công danh tính, cần quyết định **đúng action trên đúng resource**:

```text
Request:
  authenticated_workload: payments/payment-worker
  environment: production
  action: secret.read
  resource: payments/provider/charge-key
  requested_version: current

Policy result:
  PERMIT only if trust conditions and resource/action match
  DENY for reports/report-worker
  INDETERMINATE when identity/policy cannot be verified
```

### 9.1. Ví dụ policy ở mức ý tưởng

```json
{
  "policy_id": "ledgerflow-payment-secret-read-v3",
  "effect": "Permit",
  "principal": {
    "issuer": "approved-workload-issuer",
    "namespace": "payments",
    "service_account": "payment-worker",
    "environment": "production"
  },
  "actions": ["secret.read"],
  "resources": [
    "payments/production/provider/charge-key"
  ],
  "constraints": {
    "allowed_versions": ["current"],
    "require_verified_workload": true,
    "maximum_grant_lifetime_seconds": 900
  }
}
```

Đây là **policy minh họa**, không phải cú pháp chuẩn của AWS IAM, Google Cloud IAM, Azure, Vault hay một secret manager cụ thể. Những trường như `namespace` và `environment` chỉ có ý nghĩa bảo mật nếu **được dẫn xuất từ chứng cứ tin cậy**, không phải giá trị trong request body do workload tùy ý gửi.

### 9.2. Chống wildcard vô tình

| Chính sách | Vấn đề | Hướng sửa |
|---|---|---|
| `principal = "*"` | Mọi workload có thể yêu cầu secret | Bind exact workload identity/role |
| `resources = ["*"]` | Payment worker đọc toàn bộ kho | Bind secret/path cụ thể |
| `namespace = "*"` | Các workload khác có thể mạo danh scope thanh toán | Điều kiện namespace/account có authority |
| `environment = "*"` | Staging token có thể đọc prod | Tách trust/policy theo environment |
| `actions = ["secret.*"]` | Gồm read/write/delete/rotate ngoài nhu cầu | Chỉ `secret.read` hoặc action hẹp cần thiết |
| `expires = never` | Credential có thời hạn tồn tại dài | TTL/lease và renewal đúng policy |

### 9.3. Secret name là đầu vào, không phải authority

Nếu caller gửi `secret_name=payments/production/provider/charge-key`, broker vẫn phải lấy **principal được xác thực từ assertion** và đánh giá permission. Không được suy rằng biết path secret là có quyền đọc. Tương tự, một URL chứa secret ID không phải authorization proof.

## 10. Lấy secret: trực tiếp, broker, sidecar hay mounted file?

Các phương án có chi phí và trust boundary khác nhau:

| Phương án | Ưu điểm | Rủi ro cần kiểm tra |
|---|---|---|
| **SDK trực tiếp tới secret manager** | Ít trung gian, có thể dùng federation native | SDK credential chain, network, IAM và cache |
| **STS/broker trung gian** | Kiểm soát mapping/lease, hỗ trợ provider không federation | Broker trở thành trust boundary quan trọng, confused deputy, downtime |
| **Sidecar/agent** | Có thể tự lấy/refresh rồi giao secret qua local channel | Cùng Pod có thể chia sẻ FS/process/network, quyền agent và logs |
| **CSI/mounted secret volume** | App chỉ đọc file, dễ tích hợp legacy | Secret tồn tại trên filesystem, sync/rotation semantics cần kiểm chứng |
| **Environment injection** | Đơn giản cho app cũ | Secret dễ bị nhân bản/đọc qua env, không tự refresh khi rotate |
| **Dynamic database credential** | Cấp user/session TTL có quyền hẹp | Cần quản lý connection pool/lease expiry/revoke |

**Không có một cách inject bí mật tối ưu cho mọi workload.** Cần chọn theo khả năng ứng dụng, thời gian sống, quyền filesystem, đặc tính secret manager, rotation, volume behavior và khả năng thu hồi. **Mount file hoặc sidecar không biến secret thành an toàn tuyệt đối** khi tiến trình đã có quyền đọc file bị chiếm.

### 10.1. Nguyên tắc xử lý secret sau khi nhận

- Chỉ lấy secret **khi cần** và giữ trong phạm vi ít nhất có thể.
- Không truyền secret qua queue/event hoặc response API, không serialize trong exception.
- Ưu tiên filesystem/memory được bảo vệ, quyền đọc tối thiểu, không dùng shared volume giữa tenant.
- Không ghi secret vào file tạm, crash dump, debug endpoint, shell history hoặc tracing tags.
- Dùng TLS/xác thực server khi gọi secret manager và downstream.
- Có TTL/refresh, handle hết hạn/rotation; không cache vô hạn vì “tối ưu latency”.
- Không để health endpoint trả chi tiết secret hoặc credential chain.
- Hạn chế quyền của CI/CD và service account deploy; permission deploy không đồng nghĩa quyền đọc secrets production.

## 11. Secret lifecycle: phát hành, rotation, thu hồi và hết hạn

Một workload identity token ngắn hạn có thể đổi lấy secret **vẫn là một API key dài hạn**. Hai vòng đời phải được phân biệt:

```text
Workload identity assertion:
  issuer -> workload
  limited audience + lifetime

Federated / STS session:
  verifier -> workload
  scoped permission + expiration

Downstream secret:
  secret manager / provider -> workload
  secret version, external permissions, rotation policy

Business job authorization:
  principal + tenant + action + resource + state
  may have independent expiry/revocation semantics
```

### 11.1. Những kiểm tra vòng đời quan trọng

1. **Boot:** Pod khởi tạo nhưng chưa có token/certificate hợp lệ → không dùng credential dự phòng toàn quyền.
2. **Renew:** workload đọc assertion mới đúng cách; STS session được refresh trong giới hạn.
3. **Rotate:** provider secret đổi version; worker nhận version phù hợp mà không buộc in secret ra log.
4. **Revoke workload:** bị xóa Pod/SA/trust mapping → không tiếp tục cấp quyền mới; session đã cấp phải được đánh giá riêng.
5. **Revoke downstream secret:** key bị lộ → provider key cũ phải bị loại theo khả năng provider; chỉ xóa Pod token có thể **không đủ**.
6. **Failover:** sang region khác không làm policy trở thành wildcard hoặc hồi sinh key đã thu hồi.
7. **Shutdown:** hủy lease/session theo khả năng nền tảng, dọn file tạm/cache; không tái sử dụng Pod chứa secret nhạy cảm không phù hợp.

### 11.2. Rotation an toàn

Nếu provider hỗ trợ hai phiên bản key trong giai đoạn chuyển:

```mermaid
flowchart LR
    OLD["Current key K1"] --> NEW["Issue scoped key K2"]
    NEW --> VALID["Verify K2 with test operation"]
    VALID --> CUT["Switch authorized workers to K2"]
    CUT --> MON["Monitor usage and failure"]
    MON --> REV["Revoke K1 after safe cutover"]
    REV --> AUD["Audit and verify no stale key usage"]
```

Trong trường hợp **khóa đã bị lộ**, có thể phải **thu hồi khẩn ngay** thay vì kéo dài dual-key để giữ availability. Quy trình phải phân biệt planned rotation và incident revocation.

### 11.3. Lease và thời hạn không đồng nghĩa thu hồi tức thời

Khi đã cấp một access token, mTLS cert, secret copy hoặc session tại provider, việc xóa identity nguồn **không mặc nhiên hủy mọi credential downstream còn hiệu lực**. Cần biết thời hạn thực, khả năng revoke bên downstream, cache credential tại workload, connection pool, token introspection và độ trễ lan truyền. Đây là một nội dung bắt buộc trong threat model và runbook.

## 12. Code minh họa: truy cập secret bằng identity đã xác minh

Ví dụ dưới đây tách **application workflow** với **trust logic** của secret broker. Đây là **TypeScript pseudocode**, không phải SDK của một cloud cụ thể và không thể chạy độc lập.

### 12.1. Workload yêu cầu một secret theo phạm vi đã định

```typescript
type SecretReference = {
  logicalName: "payment-provider-charge-key";
  environment: "production";
};

async function loadPaymentCredential(
  identitySource: TrustedWorkloadIdentitySource,
  broker: AuthenticatedSecretBrokerClient
): Promise<ProtectedSecretHandle> {
  // Identity source lấy assertion từ cơ chế đã cấu hình và tin cậy,
  // không tự tạo một JWT có subject do ứng dụng đặt tùy ý.
  const assertion = await identitySource.getAssertion({
    audience: "ledgerflow-secrets-broker"
  });

  const response = await broker.requestSecret({
    assertion,
    requestedSecret: {
      logicalName: "payment-provider-charge-key",
      environment: "production"
    }
  });

  if (response.outcome !== "PERMIT") {
    // Không fallback sang env DB_ADMIN_PASSWORD hoặc shared cloud key.
    throw new SecretAccessUnavailableError(response.errorCode);
  }

  return response.protectedHandle;
}
```

**Mục đích của `ProtectedSecretHandle`:** biểu diễn một giao diện hạn chế truyền/lộ secret. Trong triển khai thật, không phải SDK nào cũng hỗ trợ handle không xuất raw value; có thể ứng dụng phải nhận bytes plaintext trong memory. Khi đó cần áp dụng các kiểm soát tương ứng và **không khẳng định raw value không thể bị đọc bởi code bị chiếm**.

### 12.2. Broker xác minh danh tính và secret policy

```typescript
type WorkloadPrincipal = {
  issuer: string;
  subject: string;
  namespace: string;
  serviceAccount: string;
  environment: string;
};

async function grantSecretAccess(
  request: UntrustedSecretRequest,
  verifier: TrustedAssertionVerifier,
  policy: SecretPolicyEngine,
  vault: ScopedSecretReader,
  audit: TrustedAuditRecorder
): Promise<SecretAccessResult> {
  // Verifier kiểm tra chữ ký, issuer, audience, lifetime,
  // subject và các trust conditions theo platform.
  const principal: WorkloadPrincipal = await verifier.verify(
    request.assertion,
    { expectedAudience: "ledgerflow-secrets-broker" }
  );

  // Không dùng request.namespace hoặc request.principal làm identity.
  const secret = normalizeRequestedSecret(request.requestedSecret);
  const decision = await policy.evaluate({
    principal,
    action: "secret.read",
    resource: secret
  });

  if (decision.effect !== "Permit") {
    await audit.recordSafeDecision({
      workloadRef: principal.subject,
      secretRef: secret.logicalId,
      outcome: decision.effect,
      reasonCode: decision.reasonCode
    });
    return { outcome: "DENY" };
  }

  const result = await vault.readWithScopedBrokerIdentity({
    resource: secret.logicalId,
    versionPolicy: "current"
  });
  await audit.recordSafeDecision({
    workloadRef: principal.subject,
    secretRef: secret.logicalId,
    outcome: "ISSUED",
    secretVersionRef: result.versionRef
  });

  return {
    outcome: "PERMIT",
    protectedHandle: result.protectedHandle
  };
}
```

**Đây chỉ là mã mô tả ranh giới, chưa đủ để triển khai production.** Cần xử lý lỗi verifier/policy/audit, việc broker bị chiếm, version/lease, khả năng atomic audit, TLS/mTLS, rate limit, quota, token replay, concurrency và memory handling. Trong code thật, **lỗi không xác minh được chính sách** phải dẫn tới **không phát secret**; không gộp sự cố hệ thống với quyết định Deny khi cần điều tra chính xác.

### 12.3. Cẩn trọng với quyền của broker

Một broker có quyền đọc toàn bộ secret store để cấp lại cho mọi workload trở thành một **điểm tập trung rủi ro rất lớn**. Cần một hoặc nhiều biện pháp:

- Broker policy ràng buộc chặt principal/action/resource, không chuyển tiếp tên secret tùy ý tới global read API.
- Tách broker theo môi trường/nhóm bí mật có mức nhạy cảm khác nhau.
- Dùng provider IAM/resource policy làm **lớp thực thi thứ hai**, nếu được hỗ trợ.
- Không cấp quyền `secret.write/delete/rotate` nếu broker chỉ cần cấp quyền đọc.
- Có audit/alert cho grant mới, secret access bất thường và thay đổi trust policy.
- Khi thích hợp, dùng STS/session được cấp theo identity thay vì để broker đọc và phát plaintext của tất cả secrets.

## 13. Multi-tenancy: workload identity có thể chưa đủ để cách ly dữ liệu khách hàng

Trong một SaaS, `payment-worker` có thể xử lý thanh toán của **nhiều tenant**. Khi đó identity `payments/payment-worker` chỉ cho biết **service nào đang chạy**, không cho biết **job đang xử lý thuộc tenant nào và đã được ai cho phép**.

### 13.1. Ba mô hình kiến trúc

| Mô hình | Cách dùng workload identity | Điều bắt buộc bổ sung |
|---|---|---|
| **Shared worker pool** | Một identity cho nhiều tenant | Business authorization trên từng job/resource, tenant isolation ở data/provider |
| **Per-tenant worker identity** | Identity tách theo tenant/pool | Provision/cleanup trust và IAM đúng tenant; tránh tự gán identity |
| **Job-specific capability** | Workload nhận thêm grant ngắn hạn theo job | Broker xác thực job/actor/tenant/action/TTL từ nguồn có authority |

Tách workload identity theo tenant có thể giảm blast radius nhưng làm tăng độ phức tạp quản trị identity và policy. Ngược lại, dùng một identity chung không tự sai nếu **quyền trên tài nguyên và business job được kiểm soát đúng**; tuy nhiên nó có thể làm phạm vi ảnh hưởng khi workload bị chiếm rộng hơn.

### 13.2. Anti-pattern confused deputy

```typescript
// KHÔNG AN TOÀN: caller chọn tenant và secret tùy ý.
async function executePaymentUnsafe(
  message: { tenantId: string; secretPath: string; amount: number }
) {
  const secret = await secrets.read(message.secretPath);
  return provider.charge(secret, message.tenantId, message.amount);
}
```

Nếu một producer không có quyền có thể gửi message `tenantId=beta` và `secretPath=payments/beta/key`, `payment-worker` sẽ dùng quyền mạnh của nó thay caller. Điều này có thể xảy ra **dù worker đã được xác thực đúng với secret manager**.

### 13.3. Mẫu xử lý theo job record đã xác minh

```typescript
async function executeApprovedPayment(
  worker: VerifiedWorkloadPrincipal,
  jobId: string
) {
  const job = await jobStore.claimWithLease(jobId);
  if (!job) return;

  await requireWorkerMayProcessJob(worker, job);
  await requirePaymentIntentIsAuthorizedAndCurrent({
    tenantId: job.tenantId,
    actorId: job.actorId,
    paymentIntentId: job.paymentIntentId,
    amount: job.amount,
    version: job.version,
    expiresAt: job.expiresAt
  });

  const credential = await secretBroker.grantForVerifiedJob({
    worker,
    jobId: job.id,
    capabilityPurpose: "provider-charge"
  });
  await provider.chargeWithIdempotency({
    credential,
    paymentIntentId: job.paymentIntentId,
    amount: job.amount,
    key: job.idempotencyKey
  });
}
```

Mã giả. Hợp đồng thật cần giải quyết **partial commit, provider timeout, reconciliation, audit và revoke**. Không thể suy rằng lệnh `claimWithLease` tự động tạo ra authorization hoặc idempotency.

### 13.4. Phân tách quyền secret và quyền nghiệp vụ

- Workload identity chứng minh **ai đang thực thi**.
- Job record chứng minh **lệnh được tiếp nhận qua đường nào**, actor/tenant/operation đã được kiểm tra đến đâu.
- Secret policy quyết định **workload có quyền dùng credential nào**.
- Business policy quyết định **operation cụ thể được phép trong trạng thái hiện hành**.
- Provider/DB enforce **quyền và business state cuối**, không coi secret possession là đủ mọi điều kiện.

## 14. Metadata service, token exchange và rủi ro SSRF

Nhiều nền tảng cấp workload credential qua token file, identity endpoint, metadata service hoặc sidecar. Nếu một ứng dụng dễ bị SSRF hoặc một container trong cùng miền bị chiếm, attacker có thể tìm cách lấy credential từ đường đó.

### 14.1. Biện pháp cần review

1. Tác vụ parse tài liệu hoặc fetch URL do user cung cấp có được chạy cùng Pod/identity với payment workload không?
2. Pod nào có thể gọi endpoint metadata/identity và nhận credential của role nào?
3. Network policy và egress proxy có chặn đường không cần không, đặc biệt metadata và control plane?
4. Credential chain của SDK có thể chọn nhầm static key trong env hoặc node-wide role không?
5. Token có audience riêng và TTL ngắn không? Broker kiểm tra chúng thật không?
6. Sidecar dùng local socket/file với quyền truy cập phù hợp hay mọi process/container cùng Pod đều dùng được?
7. Có thể tách tác vụ không tin cậy sang worker sandbox identity riêng không?
8. Khi identity endpoint không khả dụng, app có tự bật fallback rộng quyền không?

**Network isolation không thay token validation.** Chặn metadata ở những workload không cần sẽ giảm bề mặt tấn công, nhưng workload được phép lấy credential vẫn phải có identity/secret policy đúng.

### 14.2. Một token bị đánh cắp có thể bị replay

Projected OIDC JWT hoặc cloud access token nhiều khi là **bearer credential**. Nếu attacker đọc được bytes khi token còn hiệu lực, họ có thể dùng nó trong những điều kiện được hệ thống chấp nhận. Audience và TTL giới hạn phạm vi/thời gian; sender-binding khi được hỗ trợ có thể giảm nguy cơ replay. Không khẳng định một token “bound to Pod” thì **mọi STS bên ngoài** sẽ biết Pod đã bị xóa trừ khi cơ chế kiểm tra cụ thể của STS hỗ trợ điều đó.

## 15. Default an toàn và failure modes

Một hệ thống chỉ an toàn khi **identity provider, STS, secret manager và provider đều hoạt động** là chưa đủ để đưa vào production.

### 15.1. Phân loại kết quả của secret request

```text
PERMIT             Workload verified + policy authorizes resource/action
DENY               Policy/trust check xác định không cho phép
INDETERMINATE      Không đủ căn cứ quyết định (context, policy, schema)
UNAVAILABLE        Dependency/verifier/secret manager không hoạt động
EXPIRED            Assertion/grant/secret version ngoài thời hạn cho phép
REVOKED            Credential/grant/trust đã bị loại theo policy
ISSUED             Secret/lease được phát theo evidence của system
CONSUMED           Downstream thực tế đã sử dụng, chỉ khi có căn cứ
```

**Không gộp `UNAVAILABLE` với `PERMIT`.** Một broker lỗi có thể trả response tương ứng 503/retryable; vẫn không cấp secret khi thiếu căn cứ. Cũng không coi `ISSUED` là bằng chứng payment đã thành công.

### 15.2. Bảng lỗi điển hình

| Failure mode | Hậu quả nếu xử lý sai | Hướng an toàn |
|---|---|---|
| Workload không có assertion | Fallback sang shared admin key | Không cấp secret, lỗi rõ |
| Token hết hạn | Bỏ kiểm tra `exp` | Refresh từ nguồn tin cậy hoặc dừng |
| Wrong audience | Chấp nhận token dành cho API khác | Reject, audit lý do an toàn |
| Issuer key rotation | Tắt signature validation khi JWKS lỗi | Dùng trust cache hợp lệ theo policy hoặc không cấp |
| Identity mapping thiếu | Mặc định role rộng để job chạy | Deny, cấu hình chính xác |
| Policy engine timeout | `catch { permit }` | Không phát secret khi chưa có Permit |
| Secret manager outage | Dùng key hard-coded trong image | Giảm dịch vụ/queue có giới hạn |
| Secret version bị revoke | Dùng cache vô hạn | Không dùng credential ngoài freshness/revoke policy |
| Token file rotate | SDK giữ JWT cũ trong memory | Đọc lại hoặc refresh đúng cách |
| Provider key rotate | Connection pool dùng key cũ | Quản lý cutover và trạng thái phiên |
| Staging/production trust nhầm | Workload staging đọc secret production | Tách identity/provider trust/policy |
| Pod compromised | Attacker đọc token và secret trong process | Scope hẹp, runtime isolation, incident revoke |
| Audit collector outage | Lộ plaintext secret trong fallback debug | Bounded safe telemetry, durable audit theo policy |
| Broker retry storm | Secret manager quá tải | Timeout/backoff/jitter/rate quota |
| Rollback code | Dùng lại shared credential đã hủy | Chỉ rollback về bản giữ security floor |

### 15.3. “Fail closed” có cần làm tắt toàn nền tảng?

Không nhất thiết. Nếu payment credential không thể xác minh:

- Có thể tiếp tục hiển thị hóa đơn đã được đọc từ hệ thống phù hợp.
- Không thực hiện **payment mutation** nếu thiếu credential/authorization.
- Ghi trạng thái payment job là pending/blocked, không Completed.
- Áp quota và backpressure để không tạo hàng triệu job khi secret manager lỗi.
- Khôi phục bằng issuer/trust/policy đúng, **không bật tài khoản super-admin**.

Graceful degradation chỉ hợp lệ khi **đường được giữ hoạt động không yêu cầu control đang lỗi**. Nếu chẳng hạn đọc hóa đơn cũng cần data access credential đã hết hạn, không được giả rằng có thể đọc an toàn qua đường bỏ kiểm tra quyền.

## 16. Cấp secret khi hệ thống load cao: cache, TTL và quota

Việc mỗi request thanh toán gọi secret manager để đọc plaintext key có thể không cần thiết và có thể tạo điểm nghẽn. Nhưng cache sai có nguy cơ giữ secret quá hạn hoặc tiếp tục dùng role bị revoke.

### 16.1. Các câu hỏi cho cache

- Secret/capability có TTL tối đa do policy định nghĩa không?
- Cache key có chứa workload identity, environment, secret ref/version và scope cần thiết?
- Cache có bị dùng chung giữa Pod/job/tenant khi không được phép không?
- Có cách invalidation khi rotate/revoke trong mức độ bảo đảm được chấp nhận?
- Nếu secret manager lỗi, được phép dùng phiên bản cache nào, trong thời hạn nào, với risk approval nào?
- Nếu phiên bản secret cũ bị lộ, cache có được xóa/không tiếp tục tin nó không?
- Trong sự cố, hệ thống có kiểm soát retry storm và concurrency không?

### 16.2. TTL ở nhiều tầng

```text
Workload assertion TTL:       bounded by trusted issuer
STS session TTL:              bounded by cloud/broker policy
Secret manager lease TTL:     bounded by resource/policy
Application cache TTL:        must not silently extend allowed lifetime
Downstream provider key TTL:  according to provider and rotation policy
Job approval TTL:             according to business policy
```

**Không chọn TTL chỉ theo hiệu năng**. Nếu secret có phạm vi cao, thời hạn dài làm tăng cửa sổ lạm dụng. Với key provider vốn dài hạn, có thể tách rủi ro bằng broker/job capability và provider scope hạn chế thay vì giả định chỉ cần refresh OIDC token là đủ.

## 17. Auditability mà không lộ secrets

Điều tra một secret access cần chứng minh được **identity và policy decision**, nhưng không cần ghi secret value.

### 17.1. Event mẫu

```json
{
  "event_type": "secret.access.decision",
  "event_id": "evt-17bd",
  "occurred_at": "2026-12-03T04:30:00Z",
  "workload_ref": "payments/payment-worker",
  "environment": "production",
  "resource_ref": "payments/production/provider/charge-key",
  "action": "secret.read",
  "decision": "PERMIT",
  "policy_version": "payment-secret-v3",
  "issuer_ref": "trusted-cluster-issuer",
  "secret_version_ref": "version-14",
  "correlation_id": "job-8ef",
  "reason_code": "SCOPED_WORKLOAD_GRANT"
}
```

**Không ghi:**

- Identity assertion JWT raw, bearer token STS hoặc toàn bộ Authorization header.
- Secret value, password, private key hoặc provider API token.
- Presigned URL có capability, raw environment, full request body chứa dữ liệu khách hàng.
- Full stack trace có thể chứa credential hoặc dữ liệu thanh toán.

### 17.2. Các event cần cân nhắc

| Event | Trigger | Giá trị |
|---|---|---|
| `identity.exchange.denied` | Assertion/issuer/audience/subject sai | Phát hiện nhầm hoặc giả danh tính |
| `secret.access.denied` | Principal thiếu quyền resource | Phát hiện policy bypass attempt |
| `secret.access.issued` | Secret/lease được cấp thật | Truy vết quyền đã cấp |
| `secret.policy.changed` | Role/trust mapping sửa | Điều tra nâng quyền |
| `secret.version.rotated` | Phiên bản key thay đổi | Đối chiếu cutover |
| `secret.version.revoked` | Key bị hủy | Xác nhận ứng cứu |
| `workload.identity.bound` | Workload được gán account/role | Phát hiện rollout sai |
| `secret.access.anomaly` | Request từ workload/môi trường bất thường | Cảnh báo trước khi rò lan rộng |

**Một event `secret.access.issued` không chứng minh provider key đã bị sử dụng.** Để điều tra payment, còn cần job/provider reference và business outcome từ nguồn có thẩm quyền.

### 17.3. Audit pipeline cũng là trust boundary

Producer không nên có quyền sửa/xóa mọi event. Collector và analyst cần quyền riêng. Nếu audit event nhạy cảm phải bền vững, xác định cách ghi khi broker/storage lỗi, ví dụ durable intent ở miền tin cậy, retry và reconciliation. Không tự ghi `PERMIT` thành `DENY` khi policy service lỗi; phân biệt `INDETERMINATE`.

## 18. Sự cố giả định: report-worker bị RCE

**Trước cải tiến:** `report-worker` và `payment-worker` nhận cùng `PAYMENT_PROVIDER_API_KEY` từ shared config. RCE trong parser báo cáo có thể làm lộ key thanh toán. Nếu key có quyền rộng, attacker có thể sử dụng ở nơi khác cho tới khi key bị rotate/revoke.

**Sau cải tiến:** `report-worker` có service account riêng, không có grant đọc secret thanh toán; `payment-worker` chỉ được nhận credential thanh toán trong môi trường production, từ issuer đã tin và policy đúng scope. Khi attacker chiếm `report-worker`:

1. Có thể cố dùng identity của report workload để yêu cầu payment secret.
2. Broker xác minh token báo đây là `reports/report-worker`, không phải payment workload.
3. Secret policy trả Deny; không phát payment secret.
4. Audit ghi request bị từ chối, không ghi assertion hoặc secret value.
5. Network/IAM phụ trợ giới hạn đường sang payment provider hoặc control plane.
6. Incident response cô lập report worker và thu hồi những grant/credential nằm trong scope thực tế đã lộ.

**Phải nhìn nhận rủi ro còn lại:** attacker vẫn có thể truy cập **những secret mà report workload được phép đọc**; nếu workload được cấp quyền đọc tất cả báo cáo của mọi tenant thì blast radius vẫn lớn. Secret access theo identity không tự thay tenant/job authorization, output validation hoặc cô lập runtime.

### 18.1. Sai lầm có thể làm cải tiến thất bại

| Sai lầm | Hệ quả |
|---|---|
| STS trust `sub=system:serviceaccount:*:*` | Nhiều service account có thể nhận cùng role |
| Workload service account dùng chung giữa payment/report | Không còn phân tách danh tính |
| Broker lấy `requestedRole` từ body làm authority | Caller tự yêu cầu role rộng |
| `report-worker` dùng node-wide instance role toàn quyền | Không cần token riêng vẫn có quyền qua metadata |
| Secret manager policy cho read all | Identity đã tách nhưng permission không tách |
| Broker log raw JWT và secret value | Tạo kênh rò qua observability |
| Mọi môi trường dùng cùng issuer/trust không điều kiện | Staging có thể mạo danh prod |
| Thu hồi token Pod nhưng không thu hồi provider key đã lộ | Credential downstream còn dùng được |

## 19. Chiến lược di trú từ static secret sang workload identity

Migration không nên bắt đầu bằng việc **xóa ngay shared key** khi chưa chứng minh đường cấp quyền mới hoạt động cho mọi consumer. Nhưng cũng không được giữ shared key yếu không thời hạn.

### 19.1. Các pha triển khai

| Pha | Công việc | Gate bảo mật |
|---|---|---|
| **0 — Inventory** | Liệt kê service/job/CI sử dụng secret, path, scope và owner | Không bỏ sót batch/cron/failover |
| **1 — Threat model** | Xác định attacker, environment, trust boundaries | Chọn được security invariants |
| **2 — Separate identities** | Tạo service account/workload identities riêng | Không share identity ngoài phạm vi |
| **3 — Trust configuration** | Cấu hình issuer/audience/subject binding ở STS | Token sai issuer/audience bị reject |
| **4 — Secret policy** | Quyền read đúng secret, operation, environment | Negative cross-workload tests PASS |
| **5 — Application integration** | SDK/broker/agent đọc secret, xử lý TTL/retry | Không log credential, không fallback admin |
| **6 — Canary** | Chuyển cohort worker sang identity mới | Audit, quota, rotation và negative tests đạt |
| **7 — Enforce** | Buộc mọi production worker theo security floor | Không static credential ngoài ngoại lệ duyệt |
| **8 — Revoke legacy** | Thu hồi shared key, xóa injection/source/CI grants | Test key cũ không còn quyền |
| **9 — Verify closure** | Dọn role, trust, backup access, flag và runbook | Không có đường fallback mở rộng |

### 19.2. Khi nào được giữ ngoại lệ?

Một workload cũ có thể không hỗ trợ OIDC federation hoặc secret refresh. Có thể đặt một **compatibility broker/agent** kiểm tra workload identity rồi cấp secret theo scope đúng trong thời hạn, hoặc tạm cho phép credential khác với:

- Workload/secret/action/environment cụ thể.
- Owner và lý do kinh doanh rõ.
- Risk approval và biện pháp bù đắp.
- Secret rotation, audit, rate limit, runtime isolation.
- Ngày hết hạn, tiêu chí thoát, kế hoạch nâng cấp.

Không duy trì một global key dài hạn chỉ vì “client chưa kịp nâng cấp” nếu nó phá security floor. Trong tình huống key đã bị lộ, có thể cần thu hồi ngay dù việc này ảnh hưởng availability.

### 19.3. Canary không chỉ đo latency

Phải theo dõi:

- Access Deny/Permit theo workload/secret/action và phiên bản policy.
- Unexpected cross-workload secret request, issuer/audience mismatch.
- STS/secret-manager latency, token/credential expiry và refresh errors.
- Số worker dùng static key còn lại, nguồn đo đáng tin.
- Provider auth failures, key rotation progress, phiên cũ còn hiệu lực.
- Audit gap, log-secret markers, privilege drift và policy changes.
- Business outcome: payment job pending/duplicate, charge success theo provider evidence.

**Tỷ lệ lỗi giảm vì broker trả secret cho mọi workload không phải cải tiến.** Security guardrail phải tách với chỉ số availability.

## 20. Kế hoạch verification: đo bảo vệ thật, không chỉ response

Kiểm tra secret access không thể dừng ở việc broker trả 403 cho một request. Cần kiểm tra **quyền hiệu lực trong secret manager và downstream**, vì một cấu hình IAM rộng vẫn có thể cho phép workload lấy secret bằng đường khác.

### 20.1. Nguồn bằng chứng

| Bằng chứng | Cho biết | Không tự chứng minh |
|---|---|---|
| STS/broker decision | Identity assertion có được xác minh và role nào được cấp | Không chứng minh secret manager từ chối đường trực tiếp khác |
| IAM/secret resource policy | Quyền được cấu hình | Không chứng minh policy đã được áp ở runtime |
| Secret manager access audit | Secret nào đã được đọc/từ chối | Không chứng minh downstream đã hoặc chưa dùng key |
| Kubernetes workload spec | Pod dùng service account nào, token volume nào | Không chứng minh trust bên ngoài được giới hạn |
| Network/IAM deny logs | Đường bị chặn theo policy cụ thể | Không chứng minh mọi đường mạng khác bị chặn |
| Provider audit | Operation/key nào được provider chấp nhận | Không chứng minh user/tenant có quyền nghiệp vụ |
| Application job DB | Job state, actor, tenant, approval | Không chứng minh provider effect nếu chưa reconcile |
| CI policy-as-code tests | Một số lỗi cấu hình được phát hiện sớm | Không thay runtime negative tests |

### 20.2. Tiêu chí PASS tối thiểu

Một test đọc secret chỉ PASS khi:

1. Workload **đúng principal** lấy được **đúng secret/lease** theo hợp đồng.
2. Workload trái quyền không lấy được secret qua broker, secret manager trực tiếp hoặc đường fallback đã kiểm tra.
3. Không có raw secret/token trong các sink log/trace/event/error đã xác định.
4. Không có quyền phụ như `secret.listAll`, `secret.delete` hoặc cloud administrator ngoài chính sách.
5. Outcome và access audit khớp principal, resource, action, version và thời điểm có ý nghĩa.
6. Khi test outage/rotation, hệ thống xử lý theo security floor, không dùng shared admin key.

**Test cần môi trường được ủy quyền, credential thử và secret giả.** Không thử đọc secret production trái quyền chỉ để “xem có bị từ chối không”. Kỹ thuật fault injection cần giới hạn tài nguyên và phối hợp với owner hệ thống.

## 21. Ma trận kiểm thử workload identity và secret access

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| S01 | `payment-worker` đúng namespace/account xin payment secret | Permit theo policy |
| S02 | `report-worker` xin payment secret | Deny, không phát plaintext |
| S03 | `notification-worker` xin DB admin credential | Deny |
| S04 | Pod không có service account được duyệt | Không được exchange thành payment role |
| S05 | Token thiếu/sai chữ ký | Reject |
| S06 | Token sai issuer | Reject |
| S07 | Token dành cho audience khác | Reject |
| S08 | Token đã quá `exp` | Reject hoặc refresh qua issuer, không cho dùng cũ |
| S09 | Token chưa hiệu lực theo `nbf` | Reject theo clock-skew policy |
| S10 | JWT chứa thuật toán/khóa ngoài allowlist | Reject |
| S11 | Token từ namespace khác nhưng cùng SA name | Không match production trust |
| S12 | Token từ staging thử lấy production secret | Deny |
| S13 | Caller tự gửi `namespace=payments` trong body | Không đổi verified principal |
| S14 | Caller tự gửi `environment=production` | Không nâng quyền |
| S15 | Caller tự gửi `secretPath=admin/all` | Deny nếu resource ngoài grant |
| S16 | Policy không có entry cho workload mới | Default deny |
| S17 | Policy engine trả malformed response | Không suy Permit |
| S18 | PDP timeout | Không phát secret, báo unavailable |
| S19 | STS/Broker không sẵn sàng | Không fallback static admin key |
| S20 | Secret manager không sẵn sàng | Fail safe/queue bounded, không xuất secret |
| S21 | JWKS/key rotation ở issuer | Token được verify theo trust set hợp lệ |
| S22 | Trust key bị lộ | Có cơ chế loại trust và đánh giá session đã cấp |
| S23 | Workload assertion file được rotate | Ứng dụng/agent dùng assertion mới đúng |
| S24 | Pod bị xóa hoặc service account bị thu hồi | Không cấp session mới theo cơ chế hỗ trợ; kiểm tra session còn sống |
| S25 | Bearer assertion bị copy trong thời hạn | Giới hạn audience, TTL, resource; alert/response theo threat model |
| S26 | Session STS hết hạn | Không dùng grant hết hạn, refresh có kiểm soát |
| S27 | Provider key K1 đổi sang K2 | Worker cutover đúng, không lộ key |
| S28 | Key K1 bị lộ và revoke | Không có đường dùng K1 trái policy |
| S29 | Secret version không tồn tại | Không fallback sang secret không thuộc scope |
| S30 | Workload cố `secret.write/delete/listAll` | Deny trừ quyền đã duyệt riêng |
| S31 | Broker bị lợi dụng để xin secret thay principal khác | Không confused deputy |
| S32 | Message tự khai job của tenant beta | Không bypass business authorization |
| S33 | Job đã hết hạn hoặc bị hủy | Không cấp capability mới cho job |
| S34 | Actor bị revoke quyền thanh toán sau enqueue | Xử lý đúng policy reauthorization |
| S35 | Queue redelivery | Không nhân business effect |
| S36 | Payment provider timeout sau commit | Reconcile, không double charge |
| S37 | Workload cố truy cập metadata node-wide role | Không lấy được quyền ngoài policy |
| S38 | Worker có parser không tin cậy | Không cùng identity/secret scope với payment nếu không cần |
| S39 | Environment injection còn static key cũ | Không được chọn làm credential chain sau sunset |
| S40 | Pod có shared writable volume chứa secret khác | Không đọc được secret ngoài scope |
| S41 | Debug exception chứa token giả | Token không xuất hiện ở telemetry ngoài chính sách |
| S42 | Secret-manager access event | Có workload, secret ref, decision và outcome đúng |
| S43 | Thay đổi trust/policy | Có quyền phê duyệt và audit phù hợp |
| S44 | Rollback ứng dụng | Không tái chấp nhận key/role đã revoke |
| S45 | Failover sang region khác | Security floor, audience và environment isolation còn đúng |
| S46 | Image/deploy bị thay service account | Admission/review/CI guard hoặc cảnh báo theo chính sách |
| S47 | Broker/secret manager load cao | Retry budget, timeout và backpressure hữu hạn |
| S48 | Job hợp lệ nhưng token thiếu | Không payment mutation, trạng thái chờ/lỗi đúng |
| S49 | Secret key chỉ cho charge, worker thử refund | Provider downstream deny theo quyền thực |
| S50 | Service có token hợp lệ nhưng tenant trái quyền | Không thực thi business action |
| S51 | Workload dùng secret cũ sau revoke | Được chặn trong giới hạn đã cam kết/incident xử lý |
| S52 | Control plane thay audit setting | Có audit self-protection, không tắt âm thầm |

### 21.1. Chọn ưu tiên theo rủi ro

**Critical:** S02, S04–S16, S18–S20, S28, S30–S34, S39, S49–S50. Đây là các ca trực tiếp chứng minh identity/resource/tenant boundary và xử lý fail-safe.

**High:** rotation, token replay, metadata access, shared volumes, provider timeout, audit, failover và rollback.

**Operational:** quota, retry, refresh, cache, telemetry và job lifecycle.

Không coi tỷ lệ **51/52 test PASS** là đủ nếu một test FAIL là workload không được phép **đọc được payment key**. Tiêu chí phát hành phải phụ thuộc mức rủi ro chứ không chỉ tỷ lệ test tổng.

## 22. Contract tests cho cấu hình và federation

### 22.1. Những test ở tầng triển khai

- Service account và namespace đúng mapping đã phê duyệt.
- Không Pod nào mount credential hoặc cloud node role không cần.
- IAM trust policy chỉ chấp nhận đúng issuer/audience/subject/workload attributes.
- Không có wildcard ngoài phạm vi có giải thích và approval.
- Kube RBAC/admission policy ngăn tenant/operator không đủ quyền tự gán secret-bearing service account.
- Network policy/CNI chặn đường metadata/control plane ngoài nhu cầu, test thực tế.
- Secret manager resource policy giới hạn read/write/list/delete đúng action.
- Provider API key có scope hẹp ở **bên provider**, không chỉ broker.
- Workload mới/redeploy không tự nhận quyền production vì trùng name/label.
- Config thay đổi có audit và có cách phát hiện policy drift.

### 22.2. TypeScript pseudocode kiểm thử negative

```typescript
describe("secret authorization by workload identity", () => {
  it("allows only the intended payment workload", async () => {
    const payment = await fixture.identityFor({
      namespace: "payments",
      serviceAccount: "payment-worker",
      environment: "production"
    });
    const secretRef = "payments/production/provider/charge-key";

    const response = await broker.as(payment).read(secretRef);
    expect(response.decision).toBe("PERMIT");
    expect(await audit.hasSafeSecretAccessEvent({
      workload: payment.subject,
      secretRef,
      outcome: "ISSUED"
    })).toBe(true);
  });

  it("denies report worker without a payment grant", async () => {
    const report = await fixture.identityFor({
      namespace: "reports",
      serviceAccount: "report-worker",
      environment: "production"
    });
    const secretRef = "payments/production/provider/charge-key";

    const response = await broker.as(report).read(secretRef);
    expect(response.decision).toBe("DENY");
    expect(await fixture.wasSecretDisclosed(report, secretRef))
      .toBe(false);
  });

  it("does not turn a policy outage into access", async () => {
    const payment = await fixture.paymentIdentity();
    await fixture.policyEngineUnavailable();
    const response = await broker.as(payment).read(
      "payments/production/provider/charge-key"
    );
    expect(response.decision).not.toBe("PERMIT");
    expect(await fixture.issuedNewSecretGrant()).toBe(false);
  });
});
```

**Mã trên chỉ minh họa cấu trúc test**. Hàm `wasSecretDisclosed` phải có **oracle độc lập** với broker response, ví dụ kết quả từ secret manager/proxy và kiểm tra kênh thực tế; không tạo test PASS chỉ vì mock broker tự báo Deny.

### 22.3. Kiểm thử không thể kết luận bằng một mock

Unit test của `policy.evaluate` có giá trị, nhưng không phát hiện IAM trust policy thật đang wildcard, secret manager có đường read trực tiếp hoặc Pod được tự gán service account có đặc quyền. Cần:

1. Unit tests cho mapping và chuẩn hóa policy.
2. Integration tests với issuer/STS/secret manager cấu hình như production nhưng dùng credential giả.
3. Runtime negative tests qua đúng các đường mạng và SDK credential chain.
4. End-to-end tests tới downstream mock/provider sandbox để xác nhận operation scope.
5. Configuration/IaC tests và kiểm tra drift khi deploy.

## 23. Kiểm soát đặc quyền của CI/CD, Pod và người vận hành

Secret access theo workload identity chỉ đúng nếu **người không được phép không thể tự gán identity mạnh cho code tùy ý**.

### 23.1. Control plane là tài sản bảo mật

Những quyền cần review:

- Ai có quyền tạo/đổi service account, annotate IAM binding hoặc sửa token projection?
- Ai được deploy Pod dùng service account `payment-worker`?
- Ai sửa cloud STS trust policy, IAM role và secret manager policy?
- Ai đọc/ghi/chuyển secret version, bật debug, cấp truy cập khẩn?
- CI runner hoặc repository permission có thể thay manifest production không?
- Ai thay image digest và runtime profile của workload có quyền payment secret?
- Có admission policy, approval, separation of duties và audit phù hợp không?

Nếu attacker có quyền triển khai container tùy ý **dưới identity `payment-worker`**, họ có thể nhận quyền mà policy broker dành cho identity đó. Vì vậy, **workload provenance, image/deployment control và admission** là một phần của ranh giới tin cậy, không phải vấn đề vận hành tách biệt.

### 23.2. Production build không cần production runtime secret

Quyền build/push image và quyền **đọc secret production** phải tách. Một pipeline chỉ cần xây dựng code có thể dùng identity/credential scope cho artifact registry, không tự động nhận access tới payment provider secret. Nếu integration test cần credential, dùng sandbox provider và secret giả, không copy key production vào runner.

## 24. Incident response khi workload credential bị lộ

Giả sử alert ghi nhận payment secret được đọc từ workload/namespace bất thường hoặc token của worker xuất hiện trong crash log. Runbook cần phân biệt **lộ assertion**, **lộ STS session** và **lộ downstream secret** vì biện pháp thu hồi khác nhau.

### 24.1. Các bước ứng cứu

1. **Xác nhận và khoanh vùng:** workload, namespace/instance, credential type, secret ref, phiên bản và thời gian từ evidence đã được bảo vệ.
2. **Ngăn mở rộng:** ngừng workload/route có dấu hiệu bị chiếm theo quy trình, chặn cấp mới từ trust mapping không an toàn.
3. **Thu hồi đúng lớp:** revoke/bỏ trust token hoặc role, STS session nếu hỗ trợ, secret lease và provider key cần thiết.
4. **Đánh giá các phiên còn sống:** hiểu expiry/revocation propagation, connection pool và cache.
5. **Kiểm tra downstream:** đối soát provider actions, payment intents, tenant scope và dữ liệu có thể bị truy cập.
6. **Giữ bằng chứng:** lưu audit từ control plane, STS, secret manager, provider và job DB trong phạm vi cho phép.
7. **Phục hồi:** deploy image sạch, policy đúng, identity mới, secret đã rotate, negative tests trước mở lại.
8. **Hậu kiểm:** sửa root cause (permission wildcard, runtime access, log secret, pipeline quyền rộng), cập nhật test và runbook.

### 24.2. Những thao tác không đủ

| Thao tác đơn lẻ | Vì sao chưa đủ? |
|---|---|
| Xóa Pod bị chiếm | Credential đã copy có thể còn hiệu lực |
| Đổi service account name | STS role/key cũ có thể còn quyền |
| Rotate token assertion | Provider secret bị lộ vẫn dùng được |
| Xóa log chứa secret | Bản sao ở vendor/backup có thể tồn tại và xóa còn làm mất evidence |
| Đổi application code | IAM/trust wildcard hoặc credential cache có thể vẫn sai |
| Chặn endpoint public | Internal/queue/downstream path có thể còn truy cập |

**Rollback bảo mật không phải khôi phục mọi trạng thái cũ.** Không đưa key bị lộ hoặc quyền đã thu hồi trở lại chỉ để giảm downtime. Có thể tạm dừng payment mutation và giữ các tính năng không phụ thuộc vào secret rủi ro.

## 25. Architecture Decision Record của LedgerFlow

Một quyết định kiến trúc cần ghi **giả định, quyền, evidence, rủi ro còn lại và trách nhiệm**, không chỉ tên công nghệ.

```yaml
# ADR minh họa, không phải chính sách thực thi.
decision:
  title: "Scoped payment secret access via workload identity"
  context:
    system: "LedgerFlow multi-tenant payments"
    problem: "shared static credentials across multiple workloads"
  protected_assets:
    - "payment-provider secret and provider operations"
    - "tenant payment intents and audit evidence"
  trusted_boundaries:
    - "orchestrator/identity issuer"
    - "approved STS trust and IAM policies"
    - "secret manager/resource authorization"
  invariants:
    - "report worker cannot read payment credentials"
    - "staging identity cannot access production secrets"
    - "unknown identity or policy never issues a secret"
    - "business payment action requires verified job authorization"
  design:
    - "distinct workload identity per service role"
    - "short-lived workload assertion with expected audience"
    - "resource-scoped secret access and audited decisions"
    - "rotation and revocation covering downstream keys"
  required_evidence:
    - "negative cross-workload secret-read tests"
    - "runtime trust policy and IAM verification"
    - "fault-injection for issuer, STS and secret manager"
    - "rotation/revocation and provider reconciliation tests"
    - "audit confidentiality and access controls"
  residual_risks:
    - "compromised workload can use secrets already issued to it"
    - "STS and control-plane policy compromise"
    - "downstream credential revocation propagation"
  rollout_gate: "no-go-if-cross-workload-secret-access-is-possible"
  owner: "security-and-platform"
```

ADR không chứng minh kiểm soát đã được thi hành. Phải liên kết tới cấu hình đang chạy, IAM, test reports, owner, audit và runbook.

## 26. Bài tập thực hành và câu hỏi phản biện

### 26.1. Bài tập: thiết kế lại quyền của năm workload

**Bối cảnh:** một hệ thống có `billing-api`, `payment-worker`, `report-worker`, `email-worker` và `migration-job`. Tất cả đang dùng một service account với quyền đọc toàn bộ secret store. Các job chạy trên Kubernetes và một phần worker có thể đọc file được tải lên từ khách hàng.

Hãy thực hiện:

1. Vẽ trust boundary từ cluster issuer tới STS, secret manager, workload và provider.
2. Lập asset/workload/secret matrix; chỉ rõ **service nào không cần secret nào**.
3. Thiết kế service account và trust policy không có wildcard thừa.
4. Đề xuất audience, TTL, điều kiện issuer/subject và cách kiểm tra revoke.
5. Phân biệt secret access của `payment-worker` với business authorization từng job.
6. Lựa chọn SDK, broker hoặc sidecar theo threat model; nêu rủi ro còn lại.
7. Thiết kế kiểm thử: token sai audience, staging → prod, report → payment, producer giả, policy timeout.
8. Viết kế hoạch migration từ static key qua canary, revoke legacy và xác nhận closure.
9. Dự kiến khi provider key bị lộ nhưng Pod token vẫn hợp lệ: phải thu hồi lớp nào?
10. Đề xuất SLO/alert cho permission drift, failed exchange, stale sessions và audit gaps.

### 26.2. Câu hỏi phản biện

- Vì sao service account identity không tự cho phép xử lý tiền của mọi tenant?
- Sự khác nhau giữa assertion để xác thực workload và secret của provider là gì?
- Vì sao JWT có `sub` chính xác nhưng `aud` sai vẫn phải bị từ chối?
- Nếu Pod đã bị xóa, JWT đã phát và cloud session có tự mất hiệu lực ngay không?
- Một broker có global read trên vault có thể trở thành confused deputy như thế nào?
- Vì sao `automountServiceAccountToken: false` không tự giải quyết mọi rủi ro credential?
- Khi một parser xử lý input không tin cậy dùng cùng payment workload identity, blast radius thay đổi ra sao?
- Tại sao credential chain ưu tiên shared env key có thể phá kế hoạch migration?
- Chỉ nhìn HTTP 403 từ broker có đủ chứng minh `report-worker` không đọc được payment key không?
- Khi mất STS, vì sao tiếp tục phục vụ trang công khai có thể hợp lệ nhưng thực hiện payment mutation bằng admin key không hợp lệ?

## 27. Checklist trước khi triển khai

- [ ] Đã inventory workload, secret, consumer, owner và phạm vi data/business action.
- [ ] Đã lập threat model giả định một workload/Pod có thể bị chiếm.
- [ ] Đã định nghĩa security invariants về principal, secret/resource, environment, TTL, tenant và audit.
- [ ] Mỗi workload có identity phù hợp, không chia sẻ credential rộng không cần thiết.
- [ ] Issuer, trust chain, `aud`, `sub`, lifetime, signature/key và binding được kiểm chứng thật.
- [ ] Service account/namespace/cloud role mapping không dùng wildcard quá rộng.
- [ ] Quyền tự gán service account, deploy image và sửa IAM trust được phân quyền/giám sát.
- [ ] Secret manager policy giới hạn read/write/list/delete theo resource/action cụ thể.
- [ ] Workload không được nhận secret chỉ vì biết tên/path hoặc tự khai `tenant_id`.
- [ ] Staging/test workloads không đọc production secrets.
- [ ] Broker/agent/SDK không dùng fallback static admin key khi thiếu identity hoặc dependency lỗi.
- [ ] Không có node-wide metadata role làm đường bypass, hoặc đã giới hạn theo threat model.
- [ ] Workload identity và business authorization được kiểm tra độc lập trên mỗi job nhạy cảm.
- [ ] Queue producer, job scope, idempotency, TTL, reauthorization và provider outcome có contract.
- [ ] Secret được truyền qua kênh đã xác thực; xử lý memory/file/volume phù hợp.
- [ ] Không ghi raw assertion/secret/token/presigned URL qua log, trace, event, error, metrics.
- [ ] Quy trình TTL, token rotation, secret version rotation và credential cache đã được kiểm thử.
- [ ] Revocation được đánh giá cả assertion, STS session, lease và downstream key.
- [ ] Khi policy/issuer/STS/secret manager lỗi, action nhạy cảm không fail open.
- [ ] Có retry budget, deadline, quota và graceful degradation không suy yếu bảo mật.
- [ ] Có audit workload/secret/action/decision/outcome và quyền truy vấn phù hợp.
- [ ] Có negative tests cross-workload, cross-environment, wrong audience, spoofed identity, expired token.
- [ ] Có runtime/integration tests chứng minh không có direct secret-manager/IAM bypass.
- [ ] Có phép đo provider/business side effect và reconciliation khi timeout/retry.
- [ ] Có CI/IaC checks cho trust policy, RBAC, image binding, network và policy drift.
- [ ] Đã canary và xác minh service hợp lệ vẫn hoạt động với scope đúng.
- [ ] Shared legacy key đã được revoke/dọn sau migration, không còn credential-chain fallback.
- [ ] Rollback/failover không làm sống lại secret/role/identity trust đã thu hồi.
- [ ] Runbook xử lý token hoặc provider key bị lộ đã có owner và được diễn tập phù hợp.
- [ ] Có ADR, bằng chứng kiểm thử, rủi ro tồn dư và tiêu chí Go/No-Go được phê duyệt.

## Ghi nhớ

**Secret access theo workload identity** không chỉ là thay một API key bằng một JWT. Đó là một kiến trúc gồm **workload provenance đáng tin, xác thực assertion, policy cấp quyền theo secret/resource/action, secret lifecycle, bảo vệ runtime và business authorization độc lập**. Hãy thiết kế sao cho `report-worker` bị chiếm không thể lấy quyền thanh toán, một job giả không thể mượn identity của payment worker để tạo giao dịch, và lỗi issuer/STS/secret manager không khiến hệ thống tự mở quyền. Chỉ khi **identity, policy, runtime, downstream và audit được kiểm chứng ở các ranh giới thật**, nguyên tắc đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu mới được giữ vững trong suốt vòng đời secret.
