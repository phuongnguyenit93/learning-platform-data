# Dịch vụ container serverless và trách nhiệm của người dùng

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Môi trường đặc thù  
> **Chủ đề:** Bảo vệ workload trên nền tảng chạy container không yêu cầu người dùng trực tiếp quản lý máy chủ, làm rõ **shared responsibility**, cách áp kiểm soát DevSecOps xuyên suốt image → triển khai → identity/network/storage → runtime/giám sát → khôi phục.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau bài học, người học có thể:

1. Giải thích **container serverless** là một mô hình cung cấp dịch vụ, không đồng nghĩa với không có server, không có kernel, không có attack surface hay tự động an toàn.
2. Phân biệt nền tảng container được quản lý ở mức **ứng dụng HTTP/event**, **task/job/compute** và **Kubernetes Pod trên hạ tầng không phải quản node**, tránh áp cùng một checklist theo cách máy móc.
3. Lập ma trận **nhà cung cấp – Platform/SRE – App/Release – Security/IAM – Data owner** theo *từng lớp* thay vì dựa vào quảng cáo “fully managed”.
4. Kiểm soát image origin, vulnerability/SBOM, provenance, release digest và rollback **ngay cả khi cloud provider vá kernel/node**.
5. Thiết kế inbound authentication, workload identity, secrets, egress restriction, dịch vụ nội bộ và dữ liệu tạm/bền sao cho ít quyền.
6. Hiểu tác động của **scale-to-zero, concurrency, cold start, retry, idempotency, quotas và chi phí** đối với bảo mật và độ tin cậy.
7. Biết phần nào còn kiểm chứng được qua ứng dụng/API/log, phần nào không có quyền truy cập host và cần **bằng chứng/assurance từ provider**.
8. Thực hiện lab Docker/Kubernetes an toàn và **cloud inventory chỉ đọc**; tạo được bằng chứng PASS/FAIL/UNKNOWN mà không thử tấn công metadata endpoint hay thay đổi production.
9. Lập release gate, checklist, runbook xử lý lộ credential/sai public ingress và quy trình incident response trong môi trường ephemeral.

**Tình huống:** nhóm phát triển chuyển API xử lý hóa đơn từ Kubernetes tự quản sang nền tảng container serverless. Platform nói “không cần vá node nữa”, nên Developer cho rằng “không cần scan image”; người vận hành bật public ingress vì muốn dễ kiểm thử; runtime dùng identity có quyền đọc toàn bộ object storage; log chứa token tạm; một file xuất tạm được ghi vào filesystem của instance và mất khi instance bị thay thế.

Ở đây **mô hình cấp phát compute** đã thay đổi, nhưng **rủi ro image, quyền cloud API, công khai dịch vụ, dữ liệu và vận hành** vẫn do người dùng/configuration tạo ra. Bài học gắn với DevSecOps container security: source/build, SBOM, registry, secrets, Linux privileges, Pod/Kubernetes policies, runtime visibility và IR.

**Nguyên tắc:** “Serverless” thường có nghĩa **người dùng không trực tiếp vận hành một số lớp máy chủ**, chứ không có nghĩa **người dùng hết trách nhiệm bảo mật**. Phải đọc shared-responsibility model và tính năng của **dịch vụ, chế độ triển khai, phiên bản và cloud account cụ thể** trước khi gán owner.

## 2. Ba mô hình thường được gọi là container serverless

### 2.1. Phân loại trước khi chọn cấu hình

| Mô hình | Ví dụ tiêu biểu | Người dùng thường triển khai | Ai định nghĩa mạng/IAM/scale? |
|---|---|---|---|
| **Managed application container service** | Google Cloud Run services/jobs; Azure Container Apps/Jobs | Image + service/job revision, env, ingress, identity, resources | Người dùng đặt chính sách ứng dụng trong giới hạn API dịch vụ; provider vận hành nền tảng thực thi |
| **Serverless container compute cho task** | Amazon ECS tasks/services chạy trên AWS Fargate | Task definition, container image, IAM task/execution roles, VPC network, ECS service | Người dùng cấu hình ECS/VPC/IAM/task; AWS vận hành phần compute Fargate |
| **Kubernetes trên serverless compute** | Amazon EKS Pods chạy qua Fargate profile; các dịch vụ Kubernetes serverless tương đương khi provider hỗ trợ | PodSpec/Deployment, ServiceAccount, Kubernetes RBAC, selectors, network/storage | Kubernetes admission/RBAC/CNI/CSI vẫn có vai trò; node/compute management được provider xử lý ở phạm vi sản phẩm |

**Không đồng nhất các mô hình:** `apiVersion: apps/v1, kind: Deployment` là tài nguyên Kubernetes, **không phải** manifest trực tiếp để tạo một Cloud Run service hay Azure Container App. Ngược lại, lệnh `gcloud run services describe` không tương đương `kubectl describe pod`. ECS Fargate vẫn có **task definitions** và VPC networking, khác cách Cloud Run nhận một container image để chạy request.

Một vài dịch vụ function có hỗ trợ **container image packaging** cũng không tự trở thành “generic Kubernetes Pod”: execution model, event triggers, filesystem, networking và isolation thuộc dịch vụ function riêng. Không chuyển nguyên quy tắc securityContext/hostPath của Kubernetes sang function API khi không có field tương ứng.

### 2.2. Khi nào gọi một thành phần là “do provider quản”?

Không nên kết luận chỉ từ tên sản phẩm. Hãy trả lời:

- **Compute host:** ai vá kernel, hypervisor, daemon và làm host lifecycle?
- **Control plane/service API:** ai vận hành, ai cấp IAM cho thao tác tạo/sửa service?
- **Workload config:** ai cấu hình ingress, env, image, runtime identity, CPU/memory, concurrency?
- **Container build:** ai chọn base image, sửa dependencies, ký artifact và phản hồi CVE?
- **Mạng:** ai quản VPC/subnet/firewall/NAT/private endpoint; nền tảng có egress option gì?
- **Dữ liệu:** ai đặt bucket/database IAM, encryption keys, backups, retention và RPO/RTO?
- **Telemetry/IR:** có log host nào user được xem không? Provider cung cấp audit/assurance nào?
- **Exceptions:** khi cần root device/kernel module/privileged, sản phẩm có hỗ trợ không, và workaround có làm mất isolation không?

### 2.3. “Scale-to-zero” không phải bảo đảm chung

Một dịch vụ request-driven có thể tự động tăng/giảm instance và trong cấu hình hỗ trợ có thể về 0. Nhưng:

- Min instances/min replicas có thể khiến dịch vụ **không** về 0.
- Jobs/tasks cần trigger/scheduler riêng; chúng không nhất thiết có cùng semantics request concurrency.
- Nền tảng có thể có hạn mức instances, requests, CPUs, memory, network và thời gian chạy khác nhau.
- Instance có thể bị thay thế theo maintenance/scale; **không được coi filesystem hoặc process memory là durable store**.
- “Scale-to-zero” không phải cơ chế xác thực, mã hóa, network isolation hoặc bảo đảm xóa sạch dữ liệu nhạy cảm ở mọi lớp.

**Kiểm phiên bản/tài liệu sản phẩm hiện hành** khi xác định timeout, concurrency default, CPU allocation, storage quotas và giới hạn phần cứng. Bài không gán một con số cố định cho mọi cloud plan.

## 3. Shared responsibility: quản ít hạ tầng hơn, nhưng trách nhiệm ứng dụng không giảm hết

### 3.1. Sơ đồ ranh giới

```mermaid
flowchart TD
    SOURCE["Source code, dependencies, build, SBOM, signing"] --> IMAGE["Container image + provenance"]
    IMAGE --> CONFIG["Service/task/Pod deployment config"]
    CONFIG --> IAM["Ingress/egress, workload identity, secrets, quotas"]
    IAM --> RUN["Provider-managed service runtime / compute"]
    RUN --> DATA["Databases, object storage, messaging, user data"]
    RUN --> OBS["App logs + cloud audit + provider telemetry"]
    PLATFORM["Platform/security team guardrails"] --> CONFIG
    PROVIDER["Cloud provider patching and platform operation"] --> RUN
    DATAOWNER["Data owner RPO/RTO, encryption and classification"] --> DATA
```

Đường mũi tên trong sơ đồ thể hiện **phụ thuộc kiểm soát**, không phải sơ đồ gọi API vật lý. “Provider-managed runtime” vẫn có phần khách hàng cấu hình, ví dụ VPC, task networking, rollout, resource limits hoặc feature toggles theo dịch vụ.

### 3.2. Ma trận trách nhiệm thực hành

| Lớp kiểm soát | Provider thường chịu phần nào? | Phần người dùng/tổ chức vẫn phải thực hiện |
|---|---|---|
| Datacenter/hardware | Cơ sở vật lý, server fleet theo hợp đồng | Chọn region/compliance, đánh giá data residency |
| Host kernel/runtime infrastructure | Vá và vận hành host managed compute theo phạm vi dịch vụ | Chọn runtime/platform version khi có, theo thông báo CVE/service limitations; không tự coi image CVE đã vá |
| Control plane availability | API/control plane managed | IAM quyền deploy/update, account/org guardrails, API audit |
| Image/base image/packages | Provider chỉ cung cấp image nếu bạn **chọn dùng** và theo cam kết riêng | Dockerfile, base image, app dependencies, scan, SBOM, signature, rebuild/deploy |
| Artifact registry | Vận hành registry managed khi sử dụng | Push/pull IAM, repository policy, signature verification, retention, chống tag mutation |
| Deployment definitions | API/schema/scheduler theo sản phẩm | Image reference, env, identity, ingress, egress, limits, rollouts, revisions, jobs |
| Kubernetes admission/Pod policy | Có thể cung cấp một phần trên managed Kubernetes | PodSpec/RBAC/NetworkPolicy, custom policy, người có quyền tạo workload |
| Network isolation | Hạ tầng network implementation | Public/private exposure, VPC/subnet, security rules, egress destinations, DNS |
| Workload IAM | Identity service và token/STS infrastructure | Service/task role permissions, federation, allowlist destinations, rotation/revocation |
| Secrets | Secret manager API/encryption primitives theo sản phẩm | Phân quyền, secret lifecycle, version/rotation, tránh log/env leak |
| Data security | Managed storage primitives, encryption service theo hợp đồng | Data ACL, backup/restore, KMS key policy, retention, legal/regulatory obligations |
| Application resilience | Scaling control surface, health infrastructure | Timeouts, retries, idempotency, DLQ, schema migration, graceful termination |
| Detection and response | Provider infrastructure alerts/support và audit feeds | App/cloud logs, incident triage, IAM/network containment, evidence, notification |
| Supply-chain incidents | Có thể cung cấp managed build/registry tools | Xác định artifact bị ảnh hưởng, thu hồi release/signers, rebuild, redeploy |

**Owner nội bộ:** App/Release làm chủ image, code, API auth và business semantics; Platform/SRE làm chủ cloud deployment guardrails, network, rollout/observability; Security/IAM định nghĩa quyền/trust/incident policy; Data owner quyết định dữ liệu, encryption, RPO/RTO; provider vận hành **phần họ cam kết**. Không ghi một dòng “Provider” cho mọi yêu cầu cloud compliance.

### 3.3. Ranh giới giữa platform model và node patching

- Cloud Run/Container Apps hướng tới ứng dụng: người dùng thường không có shell/root vào underlying host để vá kernel hoặc chạy DaemonSet; provider quản runtime hạ tầng.
- ECS Fargate: người dùng không quản host fleet của Fargate như ECS trên EC2, nhưng **vẫn chịu trách nhiệm task definition, image, VPC security và task IAM**.
- EKS trên Fargate: không phải bỏ tất cả Kubernetes; PodSpec, Kubernetes RBAC, ServiceAccount và giới hạn tính năng EKS/Fargate vẫn cần review.
- Đôi khi người dùng được chọn platform/runtime execution mode và cần xem deprecation/CVE/compatibility notices.
- Nếu app bị lộ do thư viện trong image hoặc endpoint public trái ý, **không thể đổ chung cho provider vì node là managed**.

## 4. Mô hình đe dọa cho serverless containers

### 4.1. Các đường tấn công quan trọng

| Threat | Điểm phát sinh | Vì sao managed host không giải quyết |
|---|---|---|
| Image có CVE nghiêm trọng | Base OS packages/app dependencies | Provider không tự sửa image khách hàng build |
| Image bị tráo/tag mutable | Registry/build pipeline | Attestation/digest và release IAM do khách hàng kiểm |
| API public không có auth | Ingress/route policy | Infrastructure phục vụ request đúng như config |
| SSRF từ API xử lý URL | Application request handler | Có thể truy cập internal/cloud endpoints được mạng và IAM cho phép |
| IAM task/service role quá rộng | Workload identity | Instance không cần host root để gọi cloud APIs với role được cấp |
| Secret nằm trong logs/env | Startup/config/exception handler | Managed Secret Manager không ngăn app tự in secret |
| Data exfiltration | Egress policy/service integrations | Public endpoint có thể nhận response từ workload |
| Upload làm đầy temp memory/disk | Container request processing | Autoscale tăng khả năng xử lý, cũng có thể tăng chi phí/DoS |
| Retry storm/duplicate charge | Events, queues, HTTP retries | Scale/at-least-once delivery không bảo đảm idempotency |
| Cross-tenant host exploitation | Runtime isolation boundary | Provider chịu host hardening nhưng user vẫn cần track advisories/assurance |
| Observability gap | Ephemeral instances, không có host agent | Cần dựa vào app/cloud logs, cloud audit, tracing và control plane evidence |

### 4.2. Ví dụ giảm blast radius

Một dịch vụ `invoice-thumbnail` chỉ cần đọc file đầu vào ở một bucket/prefix và ghi ảnh đầu ra ở một prefix khác. Nếu runtime identity có quyền `storage.admin` hoặc tương đương trên toàn project/account, một lỗi RCE/SSRF trong app có thể được khai thác để thao tác dữ liệu **không cần vượt qua kernel**.

Thiết kế tốt hơn:

1. Workload identity riêng, không dùng tài khoản quyền admin của CI/deploy.
2. Chỉ cấp quyền đọc input prefix và ghi output theo tính năng cloud/storage hỗ trợ.
3. Giới hạn public ingress hoặc bắt buộc caller identity, xác thực request ở tầng ứng dụng.
4. Giới hạn outbound destinations và dùng validation cho URL do client cung cấp.
5. Giới hạn request size, concurrency và timeout; dùng DLQ/idempotency cho event.
6. Cloud audit theo identity và resource; cảnh báo request lạ hoặc access ngoài scope.
7. Provider vẫn chịu phần host virtualization/kernel theo sản phẩm, **không thay các kiểm soát trên**.

## 5. Build, registry, SBOM và image provenance là việc của ai?

### 5.1. Quy trình phát hành nên giữ nguyên dù compute được managed

```mermaid
flowchart LR
    SRC["Git commit"] --> BUILD["Hermetic/controlled build"]
    BUILD --> SCAN["Secret scan + dependency/SBOM + CVE"]
    SCAN --> SIGN["Sign artifact/attestation by digest"]
    SIGN --> REG["Approved OCI registry"]
    REG --> DEP["Deploy immutable digest/revision"]
    DEP --> OBS["Verify live revision/image and runtime identity"]
    OBS --> PATCH["Rebuild/redeploy on vulnerability"]
```

Một policy chỉ cho phép image từ một registry nội bộ **không chứng minh** image được ký bởi đúng pipeline, không có CVE hoặc không chứa credentials. Cần tách **origin allowlist**, **digest pin** và **signature/provenance validation**. Tùy nền tảng, admission signature check có thể chạy ở CI, deploy gate, policy service hoặc cơ chế tích hợp cloud; không mặc định mọi sản phẩm serverless có sẵn Gatekeeper/Kyverno.

### 5.2. Checklist image thực tế

- Base image rõ owner, được cập nhật; tránh image không duy trì/không rõ nguồn.
- Image chạy user ít quyền nếu platform có hỗ trợ; không copy secrets/SSH keys vào image layers.
- Build có build provenance, SBOM, scanner định kỳ, CVE SLA và exception có expiry.
- Publish theo digest, kiểm IAM write/push, chống xóa/ghi đè artifact thiếu phê duyệt.
- Đối chiếu registry artifact digest với image service đang chạy/revision được triển khai.
- Có thông báo rebuilt-image release khi upstream image được vá.
- Rollback về **revision/digest đã phê duyệt**, không kéo lại một tag có thể đổi.
- Kiểm phần image nằm trong runtime (language/framework) độc lập với host runtime patches.

### 5.3. Một Dockerfile mẫu cho ứng dụng serverless nhỏ

```dockerfile
# MẪU MINH HỌA — pin base image digest thật theo policy tổ chức.
FROM python:3.12-alpine

# Định danh non-root cố định, không yêu cầu chown toàn bộ host.
RUN addgroup -S appgrp && adduser -S -G appgrp -u 10001 app
WORKDIR /app

# Trong dự án thật: copy lockfile, cài dependencies với hash và kiểm SBOM.
COPY --chown=app:app app.py /app/app.py

USER 10001:10001

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Image không cố định runtime PORT; app đọc biến môi trường từ platform.
CMD ["python", "/app/app.py"]
```

Đây là **mẫu nguyên lý**, không phải Dockerfile production đã có `app.py`. Với production, nên pin base digest, quản dependency lock, dùng multi-stage/minimal final image nếu phù hợp, scan image và kiểm quyền file. Nếu App cần cổng, phải bind `0.0.0.0` và đọc biến `PORT`/config theo **tài liệu dịch vụ đang dùng**; không mặc định toàn bộ serverless đều truyền một biến giống nhau.

## 6. IAM và identity: người gọi khác danh tính mà container sử dụng

### 6.1. Bốn loại identity không được trộn

| Danh tính | Ví dụ | Mục đích |
|---|---|---|
| **Deployer/CI identity** | CI role để publish image, sửa service | Tạo/cập nhật service và route traffic |
| **Registry pull identity** | Execution role/pull auth | Lấy image/registry artifact |
| **Workload runtime identity** | Service account, managed identity hoặc task role | App gọi storage, queue, DB/API cloud |
| **Caller identity** | User/other service JWT/mTLS/token | Quyết định request có được vào service không |

Trên AWS ECS Fargate, **execution role** và **task role** có mục đích khác nhau; quyền pull image/gửi log của nền tảng không nên bị trộn với quyền truy cập dữ liệu nghiệp vụ của app. Trên Cloud Run/Container Apps, các khái niệm runtime identity/caller authentication cũng độc lập, dù API và cách gắn identity khác nhau.

### 6.2. Tách request authorization và workload authorization

```text
Client ──(OIDC/JWT/service-to-service auth)──> Container API
                                             │
                                             ├─ Xác minh caller, scopes, object access
                                             │
                                             └─(Workload identity, least privilege)──> Storage/Queue/DB
```

**Sai lầm:** “Service đã có runtime service account nên người dùng Internet phải đăng nhập.” Runtime identity cấp quyền cho **service gọi cloud**, không tự cấu hình **ai được gọi service**. Ngược lại, bật require-auth ở ingress không ngăn app bị SSRF dùng quyền role bên trong gọi cloud APIs ngoài phạm vi cần thiết.

### 6.3. Least privilege và thay đổi quyền

- Dùng runtime identity **riêng mỗi workload hoặc mỗi risk tier**, không dùng default/project-level Editor/Admin.
- IAM resource/verb scope tối thiểu; phân biệt read/write/delete/admin và prefix/bucket/database khi dịch vụ hỗ trợ.
- Đừng gắn runtime identity với deployer identity hoặc long-lived credential trong env.
- Token ngắn hạn/managed identity phù hợp thường giảm nhu cầu giữ static access keys, nhưng vẫn có nguy cơ misuse nếu app bị chiếm.
- Quản trị service-to-service caller identity ở ingress, review `allUsers/anonymous` hoặc tương đương theo nền tảng.
- Cấu hình cloud IAM trust/federation không cấp quyền rộng cho mọi namespace/service account.
- Kiểm permissions bằng cơ chế **read-only policy inspection/authorization simulation** do cloud cung cấp; không thực hiện write/delete thật để “chứng minh deny”.
- Khi lộ role/key, có runbook revoke/disable/rotate; một session đã phát hành có thể tồn tại tới expiry theo semantics provider.

## 7. Ingress: dịch vụ được gọi công khai hay nội bộ?

### 7.1. Những lớp phải phân biệt

- **Network reachability:** dịch vụ có endpoint công khai, internal/private ingress hoặc chỉ qua VPC/service mesh?
- **Platform invocation authorization:** ai được gọi service theo IAM/identity của provider?
- **Application authentication/authorization:** app kiểm user, scopes, tenant, object-level access như thế nào?
- **TLS and transport:** kết nối đã được mã hóa và certificate/termination ở đâu?
- **Abuse controls:** WAF/rate limits, request size, body validation và tenant quotas.

Một ingress chỉ cho phép request từ internal network **không tự tương đương** xác thực user. Một endpoint public với invoker authentication đúng có thể phù hợp nhiều trường hợp, nhưng phải kiểm anonymous permissions, IAM policy và threat model thực.

### 7.2. Những điểm dễ nhầm trong cloud services

| Kiểm soát | Cần xem | Không thể suy |
|---|---|---|
| Ingress public/internal | Cấu hình service và gateway/API entrypoint | Không có đường khác qua private link hoặc proxy |
| Auth required | IAM invoker/caller rules và app auth | Mọi tenant/resource đã được phân quyền đúng |
| TLS termination | Provider/custom domain/cert policy | End-to-end encrypted tới backend khác |
| CORS | Browser cross-origin behavior | CORS không phải authorization server-side |
| Rate limiting | Gateway/WAF/app middleware và quotas | Autoscale tự chặn brute force hoặc cost abuse |
| Revision traffic | Route/weight của revisions | Release không cũ hoặc không chứa CVE |

Không dùng `curl` từ Internet để fuzz/scanning endpoint production hoặc thử cloud metadata URL. Các bài thực hành dùng **mock HTTP localhost** và **configuration inventory chỉ đọc**.

## 8. Egress, VPC và SSRF: rủi ro không biến mất vì serverless

### 8.1. Hai đường đi riêng

```mermaid
flowchart TD
    USER["Caller"] --> IN["Ingress + caller auth"]
    IN --> APP["Serverless container"]
    APP --> IAM["Workload identity / cloud APIs"]
    APP --> NET["Outbound routing / egress"]
    NET --> PRIVATE["Private DB or storage"]
    NET --> INTERNET["Internet destinations"]
    APP --> SEC["Secrets / config references"]
```

Tùy cloud/service, outbound có thể dùng direct VPC egress, connector, NAT, private endpoints hoặc managed networking. Mỗi phương án có tác động tới firewall, DNS, routing, latency, cost và **những địa chỉ mà ứng dụng có thể gọi**. Không suy một cấu hình egress của Cloud Run áp được nguyên văn cho ECS Fargate hay Azure Container Apps.

### 8.2. Phòng SSRF nhiều lớp

- Với mọi tính năng “fetch URL từ user”, xác thực schema/hostname/redirect và tránh truy cập link-local, metadata, private ranges theo threat model; kiểm cả DNS rebinding.
- Ưu tiên allowlist đích nghiệp vụ hoặc fetch qua proxy được kiểm soát.
- Chặn các đích không được phép ở **network egress** trong phạm vi dịch vụ hỗ trợ (VPC/firewall/gateway/private-only).
- Hạn quyền của runtime identity, vì network deny có thể không chặn mọi managed API access path nếu routing khác.
- Log outbound destination/result theo cách hạn lộ PII/secret, cảnh báo bất thường.
- **Không thử chạm metadata endpoint thật** để chứng minh SSRF; dùng mock endpoint trên loopback/lab và policy/config review.

### 8.3. Egress default cần được xác minh

Mặc định một nền tảng có thể cho outbound Internet, chỉ định VPC connector hoặc egress routing theo nhiều mode. **Không khẳng định “serverless containers mặc định cô lập khỏi Internet”** nếu chưa đọc cấu hình và network flow evidence. CNI NetworkPolicy resource chỉ có ý nghĩa trên **Kubernetes cluster/CNI hỗ trợ**, không áp trực tiếp với sản phẩm managed application container không cung cấp Kubernetes Pod API.

## 9. Secrets: platform cung cấp công cụ, app vẫn chịu vòng đời sử dụng

### 9.1. Ba con đường cấp cấu hình

| Cách đưa dữ liệu | Ưu điểm | Rủi ro cần quản |
|---|---|---|
| Environment variable literal | Dễ cấu hình | Dễ lộ trong API/console/config/logs, rotation thường cần rollout |
| Reference Secret Manager/Key Vault | Hạn credential lưu trong Git; IAM có thể kiểm theo secret | Runtime identity/secret permissions/rotation, config exposure |
| Secret volume/mount | Một số runtime hỗ trợ đọc file theo lifecycle riêng | Mode/owner, sync/caching, app reload, file logging |

**Không ghi secret thật trong ví dụ lab.** Việc app đọc secret từ provider-managed secret store không tự bảo đảm **không bị in ra exception stacktrace**, không bị process bị chiếm đọc trong RAM, hoặc không bị lộ qua diagnostic endpoint.

### 9.2. Quản lý vòng đời và error handling

- Mỗi secret có owner, purpose, storage location, access policy, TTL/rotation và phương án revoke.
- Quản trị cả **deployer** có quyền tạo secret reference và **runtime identity** có quyền đọc secret.
- Nếu secret thay phiên bản, xác định **khi nào revision/instance đọc lại**; env injection, mounted secret và SDK fetch không có semantics refresh giống nhau.
- Logs không được chứa secret values, Authorization headers, cookies, database DSN có password.
- Không cho all-in-one secret access cho sidecars/jobs không cần.
- Nếu một revision cũ vẫn nhận traffic, nó có thể tiếp tục dùng credentials cũ; kiểm traffic split và instance lifecycle trước khi kết luận đã rotate xong.
- Nếu suspect compromise, rotate/disable theo provider semantics, kiểm cloud audit và các phiên/refresh tokens còn tồn tại.

## 10. Filesystem tạm, bộ nhớ và dữ liệu bền: không dựa vào instance lifecycle

### 10.1. Instance không phải ổ đĩa lưu trữ nghiệp vụ

Nhiều sản phẩm container serverless có **storage tạm gắn với một instance/task**, nhưng cách triển khai rất khác nhau:

- **Cloud Run:** dịch vụ có filesystem có thể ghi trong môi trường thực thi; vùng ghi trong bộ nhớ có thể ảnh hưởng đáng kể tới hạn mức memory của instance. Không coi nơi ghi tạm là durable storage.
- **ECS Fargate:** task có local ephemeral storage theo cấu hình/platform version; mất theo vòng đời task. Persistent data phải được đưa ra storage dịch vụ hỗ trợ, ví dụ object storage hoặc hệ thống file managed phù hợp.
- **Azure Container Apps:** replica/job execution có filesystem tạm và có tùy chọn volume/storage integrations theo loại ứng dụng, revision và môi trường; phải xem đúng hướng dẫn từng tính năng.
- **Kubernetes Pod trên Fargate:** volume semantics và loại CSI/storage hỗ trợ phụ thuộc provider/compute mode; đừng giả định mọi `hostPath`, device plugin, DaemonSet hoặc local storage của Kubernetes self-managed đều áp dụng.

**Không công bố một quota `/tmp` cố định cho mọi platform** vì kích thước, khả năng cấu hình, loại backing store và hành vi pressure có thể đổi theo product/version.

### 10.2. Phân loại dữ liệu theo vòng đời

| Dữ liệu | Vòng đời cần thiết | Vị trí khuyến nghị | Không nên đặt |
|---|---|---|---|
| File giải nén tạm | Chỉ một request/execution | Temp path có quota/cleanup | Object store vĩnh viễn nếu không cần |
| Cache có thể tái tạo | Qua một số requests nếu hiệu quả | Cache ngoài instance hoặc local cache best-effort | Giả định local cache luôn còn |
| User upload chờ xử lý | Phải bền qua retry/instance loss | Object storage có access/TTL | `/tmp` của replica |
| Kết quả hóa đơn | Dữ liệu nghiệp vụ bền | Database/object storage có RPO/RTO | Rootfs container |
| Session authentication | Cần chia sẻ giữa nhiều replicas | Signed stateless token hoặc session store được bảo vệ | RAM cục bộ duy nhất |
| Queue offset/processing state | Phải chống xử lý trùng | Durable queue + idempotency store | Global variable trong process |
| Token/secret | Ngắn hạn, nhạy cảm | Secret manager/managed identity + memory an toàn theo threat model | Image layer hoặc log |
| Forensic events | Phải tồn tại sau scale-to-zero | Centralized logs/audit với retention | Local file sẽ biến mất |

### 10.3. Hành vi cần kiểm khi instance được thay mới

1. Ứng dụng có phụ thuộc cache/file còn từ lần trước không?
2. Multiple instances có cùng đọc/ghi một resource bền không? Có race/conflict/locking không?
3. Nếu request đang xử lý bị cắt ở lúc scale-down/revision migration, tác vụ có idempotent khi retry không?
4. Có lỗi memory pressure khi ghi file lớn vào tmpfs không?
5. Có dữ liệu nhạy cảm tồn tại trong temp hoặc error dump vượt retention không?
6. Nếu persistent storage/DB gặp lỗi, app có trả mã lỗi/hàng đợi đúng thay vì lưu “tạm” ở instance?
7. Khi sử dụng volume managed, permission/IAM/encryption/backup do ai quản?

### 10.4. Giới hạn dữ liệu tạm là giới hạn bảo mật

Một API “render PDF từ file user upload” có thể bị làm đầy temp qua file nén lớn hoặc nhiều requests đồng thời, ngay cả khi provider tự scale. Vì vậy:

- Giới hạn kích thước input thực tế (bao gồm sau giải nén), số file và timeouts.
- Dùng streaming thay vì tải toàn bộ vào RAM nếu ứng dụng hỗ trợ.
- Hạn concurrent requests/instances và đặt quotas theo service.
- Tạo temp files an toàn (random name/permissions), cleanup trong `finally` và khi nhận shutdown signal.
- Không ghi logs/PII vào temp rộng quyền; dùng stdout/stderr với redaction và log retention.
- Đo cả memory, local ephemeral usage, queue backlog và lỗi OOM/eviction/termination theo sản phẩm.
- Mất local file **không** là bằng chứng dữ liệu đã được xóa an toàn khỏi mọi lớp storage của provider; yêu cầu privacy/retention cần quản ở tầng dữ liệu.

## 11. Autoscaling, concurrency và chi phí là bề mặt tấn công

### 11.1. Bốn khái niệm phải đo riêng

| Khái niệm | Ý nghĩa | Rủi ro |
|---|---|---|
| Concurrency per instance | Số requests/tasks đồng thời trên một instance | Race condition, memory exhaustion, token/session mix-up |
| Min/max instances/replicas/tasks | Số thực thể có thể khởi chạy theo chính sách | Chi phí bất thường, quota exhaustion, quá ít capacity |
| Cold start | Độ trễ tạo instance mới hoặc khởi tạo app | Timeouts, retry storms, startup secret/network failures |
| Scale-to-zero | Không còn active instances khi idle theo chế độ hỗ trợ | Mất local state/cache, startup latency, telemetry lifecycle |

Autoscale là công cụ đáp ứng tải. Nó **không** là WAF, authz, idempotency mechanism hoặc guarantee chống denial-of-wallet. Một kẻ có thể gọi endpoint công khai liên tục nếu không có ingress/auth/rate limits và đẩy cao chi phí ngay cả khi nền tảng không bị quá tải.

### 11.2. Kiểm concurrency cho ứng dụng stateful-by-accident

Ví dụ một Python/Node/Java API vô tình dùng biến global để lưu người dùng hiện tại:

```python
# VÍ DỤ PHẢN MẪU — KHÔNG dùng trong ứng dụng thực:
current_user = None

def handle_request(user_id):
    global current_user
    current_user = user_id
    # Một request khác chạy đồng thời có thể đổi current_user.
    return {"processed_for": current_user}
```

Trong môi trường multi-concurrency, điều này có thể dẫn tới trộn dữ liệu tenant. Giải pháp là truyền request context qua tham số hoặc context isolation đúng runtime; không dựa vào “mỗi container chỉ phục vụ một người”. Nếu cần bảo đảm serial execution, cấu hình concurrency có chủ đích và đo cost/latency; đây không thay code đúng.

### 11.3. Retry và event delivery

- Queue/event delivery có thể theo mô hình **at-least-once**, do đó xử lý trùng phải được coi là tình huống bình thường.
- HTTP retry sau timeout có thể xảy ra dù tác vụ trước đó đã ghi dữ liệu thành công.
- Dùng idempotency key theo business operation, unique constraint/transaction, dedup window và state durable.
- Phân biệt retryable errors với permanent errors; cấu hình DLQ và backoff có jitter khi dịch vụ hỗ trợ.
- Đừng để task thất bại liên tục tạo vô hạn invocations hoặc gửi thông tin nhạy cảm vào DLQ payload/logs.
- Với jobs dài, phải kiểm timeout/deadline và checkpoint vào storage bền; không giả định process sống tới lúc hoàn tất.
- Webhook/event signatures từ nguồn kích hoạt phải được xác thực theo provider; không coi “event tới được endpoint” là event tin cậy.

### 11.4. Mô hình chống denial-of-wallet

```text
Public request / event flood
        ↓
Ingress auth, WAF, payload/rate limits
        ↓
Queue admission, per-tenant quotas, duplicate detection
        ↓
Instance/task concurrency & max scale
        ↓
CPU/memory/timeouts + durable state
        ↓
Billing alarms, anomaly detection, emergency containment
```

Không có lớp nào tự đủ. Một giới hạn max instances thấp có thể gây outage hợp pháp; một giới hạn cao có thể gây chi phí lớn khi bị abuse. Tổ chức phải cân bằng SLO, peak traffic, business risk và cost budget; sử dụng budget alerts **không** đồng nghĩa đã có hard spend cap.

## 12. “Không có node” với người dùng: quan sát security như thế nào?

### 12.1. Các nguồn telemetry vẫn cần thiết

| Nguồn | Nhìn thấy | Giới hạn |
|---|---|---|
| Application structured logs | Request ID, auth result, user/tenant context, errors | App có thể không ghi đủ hoặc in PII/secret |
| Distributed traces | Dependency calls, latency, call graph | Sampling có thể bỏ request, spans có thể chứa dữ liệu nhạy cảm |
| Cloud service deployment audit | Ai thay image, ingress, identity, env, revision | Không tự chỉ ra mọi syscall/process trong container |
| Cloud IAM/resource audit | Runtime identity dùng quyền storage/queue/secret | Không phải mọi quyền/đường gọi đều có cùng log coverage |
| Managed ingress/WAF logs | HTTP requests, rate limits, denial | Không thay app-level object authorization |
| Runtime/platform metrics | CPU, memory, instance count, concurrency, errors | Không nhất thiết có host eBPF/syscall events |
| VPC/flow/network logs | Một số traffic metadata theo networking mode | Không tự thấy encrypted payload hoặc mọi internal route |
| Registry/scanner/signer evidence | Image digest/CVE/supply chain | Không chứng minh workload được config an toàn |
| Provider assurance/support | Host patch, isolation controls theo sản phẩm | Không cung cấp host-root forensic quyền như self-managed nodes |

**Không mặc định được SSH vào worker node, cài kernel eBPF agent hoặc đọc container runtime socket** trong PaaS serverless. Nếu yêu cầu compliance cần syscall-level/host telemetry, phải kiểm sản phẩm có khả năng telemetry phù hợp hoặc chọn mô hình compute khác; không tuyên bố có coverage chỉ vì trước đây DaemonSet Falco chạy trên Kubernetes tự quản.

### 12.2. Log schema giúp điều tra incident

```json
{
  "timestampUtc": "2026-12-14T08:00:00Z",
  "service": "invoice-thumbnail",
  "deploymentRevision": "revision-placeholder",
  "imageDigest": "sha256:<approved-digest>",
  "requestId": "LAB-REQ-001",
  "tenantRef": "opaque-tenant-id",
  "runtimeIdentityRef": "approved-workload-identity",
  "event": "request_completed",
  "authResult": "allowed",
  "dependency": "object-storage",
  "outcome": "success",
  "durationMs": 25
}
```

Đây là **log giả lập**, không phải token/credential thật. Trên hệ thống thực, không log Authorization header, session cookie, full URLs chứa query token, user documents hoặc raw request body. Nếu gắn identity/tenant ID có thể nhận dạng cá nhân, áp masking/hashing phù hợp chính sách dữ liệu.

### 12.3. Thu log trong môi trường scale-to-zero

- Ghi stdout/stderr chuẩn hoặc SDK của provider, cấu hình buffering/flush để giảm log loss khi termination.
- Đẩy logs/audit vào kho tập trung với retention, access control, integrity và alert owner.
- Có correlation giữa **request ID → revision/digest → runtime identity → cloud resource call**.
- Lưu deploy change events; nhiều revisions có thể nhận traffic đồng thời khi split.
- Ghi timezone UTC, clock sync, event sampling và dropped logs nếu công cụ có báo.
- Phân biệt “log không xuất hiện” do workload chưa chạy, logging config sai, loss hoặc nguồn log không hỗ trợ.
- Chỉ thu dữ liệu forensic trong phạm vi tổ chức có quyền; liên hệ provider support khi cần bằng chứng host mà khách hàng không được truy cập.

## 13. Khác biệt kiểm soát theo nền tảng: không copy YAML giữa các dịch vụ

### 13.1. Google Cloud Run

Các đối tượng cần review theo dịch vụ/version:

- Service/job và **revision/config** sau deploy; image reference/digest.
- **Ingress** public/internal modes và **invoker permissions**/service-to-service authentication.
- Runtime **service identity** và IAM tới buckets, databases, queue, secrets, KMS.
- Secret references, environment variables, startup/cpu/memory/concurrency/timeouts và scaling.
- Egress/VPC connectivity, private routing, cloud DNS/network firewall đúng môi trường.
- Cloud audit/metrics/logging/traces và revision traffic split.

**Không dùng `kubectl describe pod` hay PodSecurityAdmission để review Cloud Run service** như thể người dùng sở hữu Kubernetes control plane của dịch vụ. Nếu có khả năng chạy jobs, phải review task retry/deadline và identity riêng.

### 13.2. Azure Container Apps

Các lớp cần đối chiếu:

- Managed environment, Container App hoặc Job, **revisions**, active traffic/ingress.
- Managed identity và RBAC/roles với Key Vault, Storage, Registry và các dịch vụ Azure.
- Registry authentication, image digest, config env/secret references.
- Network/environment topology, internal vs external ingress, egress/firewall và service discovery.
- Scaling rules (HTTP/event/KEDA theo tính năng), min/max replicas và concurrent handling.
- Workload profiles/compute, storage integrations, logs và diagnostics.

**Không nhầm Azure Container Apps với AKS**: quyền kubelet, DaemonSet, NetworkPolicy hay Pod admission không giống nhau chỉ vì nền tảng có nền tảng Kubernetes bên dưới. Điều chỉnh theo product API chính thức.

### 13.3. Amazon ECS trên AWS Fargate

Review ít nhất:

- ECS **service/task definition revision** và image của **từng container**.
- **Task role** của app và **execution role** dùng bởi ECS/Fargate cho các tác vụ platform như pull image/logs theo cấu hình.
- VPC subnet, security groups, route tables, NAT/public IP, load balancer và listener auth.
- `awsvpc` networking mode theo yêu cầu Fargate, private resource access.
- Secret references, ECS task/container logs, memory/CPU/ephemeral storage, task health/restart behavior.
- Task platform version/compute mode theo khả năng dịch vụ, ECS service deployments/rollback.
- EFS/managed storage khi cần durability, encryption/access controls và resource IAM.

Không gán “Fargate tự tạo IAM least privilege”. AWS quản lớp compute, còn task role/security group/task definition là phạm vi khách hàng.

### 13.4. Amazon EKS trên AWS Fargate

- PodSpec/Deployment, namespace và **Fargate profile selector/scheduling** theo sản phẩm.
- K8s ServiceAccount, RBAC, admission policies, Pod Security Standards và các ràng buộc tính năng Fargate.
- Pod execution role khác workload IAM identity; không thay runtime role bằng role dành cho infrastructure/pull.
- CNI/network mode, storage/CSI, logging, DaemonSet/privileged feature support theo tài liệu phiên bản.
- Pod image digest, resource requests/limits, revision/rollout, namespace controls và node-level evidence provider cung cấp.

**Tổng quát:** EKS Fargate vẫn là **Kubernetes workload**; Cloud Run/ACA không phải cùng API surface. Với tất cả, phải kiểm tài liệu khả năng provider và loại runtime cụ thể thay vì khẳng định các tính năng như hostPath, seccomp, read-only rootfs hoặc GPU luôn có/không có.

## 14. Đội vận hành cần cam kết gì khi không có host access?

### 14.1. Những câu hỏi phải hỏi provider/platform

1. Ai chịu security patches cho host kernel/runtime/hypervisor và thời điểm áp vào managed fleet?
2. Có public advisory/CVE communications, security bulletins và deprecation notices không?
3. Data isolation giữa khách hàng/tenants được mô tả ở phạm vi nào?
4. Có thể chọn execution environment/platform version, update policy hoặc CPU architecture không?
5. User được xem logs/metrics/audit nào; log retention/forensics của host có thể request thế nào?
6. Khi phát sinh incident nghi vượt ranh giới host, quy trình support/escalation và SLA là gì?
7. Region/data residency, encryption, backup, BCP/DR và shared responsibility có đủ để đáp ứng compliance của tổ chức không?
8. Network egress, identity token, secret mount, filesystem tạm và shutdown semantics được tài liệu hóa thế nào?
9. Những giới hạn đặc thù cho sidecars, filesystem, devices, process privileges và job types?
10. Có chứng cứ audit/assurance hợp lệ nào tổ chức được quyền dùng khi không tự truy cập host?

**Không tự tạo host-level workload trái sản phẩm để “bù” bằng chứng**: ví dụ deploy privileged container, gắn host root hoặc runtime socket chỉ để quan sát kernel trong dịch vụ vốn không có API cho việc đó.

### 14.2. Giao kết trách nhiệm nội bộ (RACI đơn giản)

| Hoạt động | Responsible | Accountable | Consulted |
|---|---|---|---|
| Rebuild image khi app CVE | App/Release | App owner | Security/Base-image owner |
| Review signer/trust/CI gate | Security/Release | Security lead | Platform |
| Tạo service/task revision | Platform/Release | Service owner | App/Security |
| VPC/ingress/egress controls | Cloud Platform/Network | Platform owner | Security/App |
| Runtime IAM and secrets | IAM/App/Platform | Identity/data owner | Security |
| Dữ liệu, backup/restore | Data/App owner | Data owner | Storage/SRE |
| Provider host patch | Cloud provider | Provider theo hợp đồng | Cloud Platform/Security |
| App logs, alerts, SLO | App/SRE | Service owner | SOC/Platform |
| Security incident response | IR/SOC cùng App/Platform | Incident commander | Provider Support |
| Test rollback/BCP | SRE/App | Service owner | Data/Security |

Bảng chỉ là mô hình; tổ chức có thể phân vai khác. Điểm cốt lõi là **mỗi control có một owner có quyền thực hiện và một accountable có quyền chấp nhận rủi ro**, không ghi “Provider chịu tất cả”.

## 15. Cấu hình bảo mật dạng ECS task definition — ví dụ minh họa

Ví dụ này dành cho **ECS Fargate**, không phải Cloud Run hay Kubernetes Deployment. Các ARN, image digest, secret references và resource values là placeholders; không deploy nguyên văn.

```json
{
  "family": "invoice-api",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "256",
  "memory": "512",
  "executionRoleArn": "arn:aws:iam::<account-id>:role/ecs-task-execution-limited",
  "taskRoleArn": "arn:aws:iam::<account-id>:role/invoice-api-runtime-limited",
  "containerDefinitions": [
    {
      "name": "api",
      "image": "<account-id>.dkr.ecr.<region>.amazonaws.com/invoice-api@sha256:<approved-digest>",
      "essential": true,
      "readonlyRootFilesystem": true,
      "user": "10001:10001",
      "portMappings": [
        {"containerPort": 8080, "protocol": "tcp"}
      ],
      "environment": [
        {"name": "APP_ENV", "value": "production"}
      ],
      "secrets": [
        {
          "name": "DB_PASSWORD",
          "valueFrom": "arn:aws:secretsmanager:<region>:<account-id>:secret:<approved-secret-ref>"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/invoice-api",
          "awslogs-region": "<region>",
          "awslogs-stream-prefix": "app"
        }
      },
      "linuxParameters": {
        "initProcessEnabled": true
      }
    }
  ]
}
```

**Đọc đúng phạm vi:**

- `readonlyRootFilesystem` thuộc container definition ECS; không phải `readOnlyRootFilesystem` của Kubernetes PodSpec.
- `user`/`readonlyRootFilesystem` và `linuxParameters` cần được kiểm khả năng hỗ trợ trên Fargate platform/OS version cụ thể.
- Nếu ứng dụng cần temp write, phải thiết kế **mount/writable location được hỗ trợ**; không ép workload dùng RO nếu nó không tương thích mà không xử lý.
- ECS execution role và task role được tách; credentials thật không nằm trong JSON.
- Task definition không chứa **security group, subnet, public IP hay load balancer**: chúng được cấu hình tại run-task/ECS service/network layer. Review task definition **chưa đủ** review toàn bộ egress/ingress.
- Không có CloudWatch log group/Secrets Manager resources thật trong ví dụ; trước deploy cần tạo chúng theo nguyên tắc least privilege và xác minh quyền ghi log/pull secret.
- Health checks, task-level ephemeral storage, logging retention và ECS service deployment config cần bổ sung theo nhu cầu sản phẩm.
- Tùy SDK/platform, không phải tất cả field và option có cùng support ở Windows/Linux; test schema theo phiên bản API và chọn đúng OS family.

## 16. Kubernetes trên serverless compute: PodSpec vẫn thuộc trách nhiệm khách hàng

Dưới đây là **manifest minh họa cho một Kubernetes cluster có compute do provider quản**, không phải cấu hình trực tiếp Cloud Run/Azure Container Apps. Namespace/image/ServiceAccount/CSI phải tồn tại thật trong cluster lab và được policy cho phép trước khi apply.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: serverless-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
        security-tier: restricted
    spec:
      serviceAccountName: invoice-app
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/invoice-api@sha256:<approved-digest>
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 500m
              memory: 384Mi
              ephemeral-storage: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
              readOnly: false
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

### 16.1. Các điều kiện trước khi dùng

- Workload này **không tự chọn Fargate compute**; scheduler/profile/namespace-label/node selection phải được cấu hình theo EKS/Fargate hoặc sản phẩm tương đương bởi Platform.
- `invoice-app` phải được tạo theo namespace và có workload IAM/RBAC hợp lý; `automountServiceAccountToken: false` chỉ liên quan tự mount Kubernetes API token, không tự tắt mọi cloud workload identity.
- `seccompProfile`, `readOnlyRootFilesystem`, `emptyDir` và filesystem ownership phải được đối chiếu **mức độ hỗ trợ** của serverless compute provider/version.
- Deployment chưa có NetworkPolicy, ingress, Service, resource autoscaling, probes, rollout budget hoặc backup; chúng là công việc bổ sung.
- Không gắn hostPath/runtime socket hoặc privileged mode để “đi vòng” hạn chế managed compute.
- Một admission policy được chấp thuận trên Kubernetes API không tự chứng minh cloud IAM, CNI egress hoặc image signer được kiểm.

## 17. Quản lý release, revisions và rollback

### 17.1. Release là một tập cấu hình, không chỉ image

Một release record đầy đủ cần:

```text
Service: invoice-api
Environment / region: <env + region>
Platform: <Cloud Run | Container Apps | ECS Fargate | EKS Fargate>
Artifact: registry/path@sha256:<approved digest>
Supply chain: SBOM + scanner + signer evidence
Runtime identity: <service/task role>
Invocation policy: <internal/public/authn/authz requirements>
Egress: <VPC/routing/allowlist>
Secrets: <references, not values>
Resources: <CPU, memory, concurrency, timeout, max scale>
Persistent data: <storage, backups, encryption, RPO/RTO>
Revision/TaskDefinition/Deployment ID: <id>
Monitoring: <log sink, alert, SLO, owner>
Rollback: <approved prior revision and exact digest>
Exceptions: <scope, approver, expiry>
Decision: APPROVE | BLOCK | CONDITIONAL
```

### 17.2. Tránh tình trạng old revision vẫn có quyền

Dịch vụ hỗ trợ revision hoặc traffic splitting có thể cho nhiều phiên bản cùng nhận request trong một giai đoạn. Khi thay image hoặc rotate secret, review:

- Revision nào hiện đang nhận traffic?
- Runtime identity và quyền secrets của **từng revision** đã được kiểm chưa?
- Có asynchronous jobs/task cũ đang chạy với credentials/permissions cũ không?
- Rollback có đưa lại image CVE hoặc config ingress public không?
- Có thể disable traffic vào revision bị nghi xâm nhập trước khi xóa để giữ audit/evidence không?
- Có registry retention và artifact digest cho rollback, không cần dựa vào tag mới?
- Nếu migrate database, rollback image có còn tương thích schema/data không?

**Không định nghĩa rollback chỉ là “deploy lại tag latest”.** Nó phải là một **bộ artifact + config + data compatibility** được phê duyệt.

## 18. Cổng bảo mật CI/CD và policy-as-code

### 18.1. Chuỗi kiểm soát đề xuất

```mermaid
flowchart TD
    PR["Git commit, Dockerfile, application config"] --> BUILD["Build + SBOM + secret/CVE scan"]
    BUILD --> SIGN["Sign digest, provenance"]
    SIGN --> RENDER["Render service/task/Pod config đúng môi trường"]
    RENDER --> STATIC["Policy as Code: image, IAM, ingress, egress, secrets, limits"]
    STATIC --> DYN["Test read-only/dry-run / canary lab"]
    DYN --> APPROVE{"Security + owner approval?"}
    APPROVE -- "Không" --> BLOCK["BLOCK / remediation / scoped exception"]
    APPROVE -- "Có" --> DEPLOY["Deploy revision / task / Pod"]
    DEPLOY --> VERIFY["Readback effective config and live digest"]
    VERIFY --> MONITOR["Audit + app logs + metrics + drift + incident readiness"]
```

Các loại policy engines khác nhau theo nền tảng:

- Với **Kubernetes**, có thể dùng PSA, Kyverno/Gatekeeper/CEL theo API/version, CI manifest testing và namespace/RBAC policies.
- Với **Cloud Run/Azure Container Apps/ECS**, dùng cloud policy, IAM restrictions, IaC policy scanning, admission/deployment gates của dịch vụ và org guardrails được hỗ trợ.
- **Không áp Kyverno `ClusterPolicy` trực tiếp** lên Cloud Run/ACA/ECS service như thể chúng là Pods của Kubernetes cluster bạn sở hữu.
- Với sản phẩm có preview/dry-run/deployment validation, cần đọc chính xác API contract. Một lệnh chỉ đọc `describe` **không** tạo điều kiện chặn lỗi trong CI.

### 18.2. Các quy tắc có thể tự động hóa

| Rule | Expected violation | Evidence gate |
|---|---|---|
| Image phải từ registry được duyệt | Registry khác | Image reference và policy result |
| Digest/provenance phải hợp lệ | Mutable tag/unsigned artifact | Signer/attestation record |
| Service không được anonymous nếu dữ liệu riêng tư | Public invoker/ingress trái policy | IAM + ingress readback |
| Runtime identity không dùng admin | Quyền wildcard/admin | IAM simulation/policy analyzer |
| Egress phải có policy | Outbound all không có risk acceptance | VPC/connector/firewall config |
| Không có secrets literal | Token/plaintext env | Secret scan, references-only check |
| CPU/memory/concurrency có giới hạn | Missing/unbounded values | Service/task config diff |
| Không chạy image CVE quá ngưỡng | Scan FAIL, exception hết hạn | Scanner/SBOM and risk record |
| Rollback revision phải được duyệt | Tag mutable/unknown config | Signed release record |
| Logs và alerts bắt buộc | Không có sink/retention/on-call | Monitoring config and smoke test |

**Cảnh báo:** CI lint/Pulumi/Terraform/schema validation có thể cho PASS nhưng config sau deploy bị mutation, console hotfix hoặc policy ngoài pipeline. Cần **readback effective config** và drift detection.

## 19. Thực hành A — Container HTTP tối giản trên localhost, mô phỏng ràng buộc serverless

**Mục tiêu:** chạy một container **không đặc quyền**, lắng nghe port cấu hình, ghi log ra stdout, giới hạn memory/CPU/process và không phụ thuộc storage bền. Lab chạy trên **máy Docker/Linux riêng**; không deploy cloud, không mở port ra Internet.

**Điều kiện:** Docker Engine hoạt động trên máy lab bạn sở hữu, có quyền pull image Python mẫu; nếu registry policy chỉ cho phép image đã ký, thay image mẫu bằng approved digest. Hai terminal shell để vừa chạy container vừa gọi localhost.

### 19.1. Khởi động HTTP endpoint an toàn

Lệnh dưới đây publish port **chỉ ở `127.0.0.1` của máy Docker lab**. Kiểm tra trước rằng tên `serverless-http-lab` chưa được dùng bởi container khác.

```bash
docker run --rm -d \
  --name serverless-http-lab \
  -p 127.0.0.1:18080:8080 \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  --memory 128m \
  --cpus 0.5 \
  --pids-limit 64 \
  -e PORT=8080 \
  python:3.12-alpine \
  python -c '
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/healthz":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OK\n")

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)

port = int(os.getenv("PORT", "8080"))
HTTPServer(("0.0.0.0", port), Handler).serve_forever()
'
```

**Các điểm an toàn:**

- Không yêu cầu privileged, host networking, node socket hay hostPath.
- Listener trong container dùng `0.0.0.0`; Docker publish ra **host loopback** chứ không công khai lên Internet.
- `--read-only` khiến image filesystem không bị sửa trong runtime, nhưng `/tmp` có tmpfs riêng để app tạo file tạm.
- Memory, CPU và PID limits chỉ để luyện tập; production cần sizing theo load và hạ tầng.
- Đây là lab **HTTP thuần trên localhost**, không phải mẫu TLS/identity cho Internet. Production cần gateway TLS/caller auth và không chạy dev HTTP server.
- Không tạo secret, không ghi dữ liệu cá nhân, không dùng Docker daemon production.

### 19.2. Kiểm positive endpoint và tài nguyên

```bash
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18080/healthz

docker logs serverless-http-lab

docker inspect serverless-http-lab \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} User={{.Config.User}} Memory={{.HostConfig.Memory}}'

docker exec serverless-http-lab sh -c '
  id
  printf "TEMP_OK\n" > /tmp/serverless-test
  cat /tmp/serverless-test
'
```

Kỳ vọng endpoint trả `OK`, process chạy UID 10001, Docker inspect cho `ReadonlyRootfs=true` và `/tmp` ghi được. Một endpoint thành công chỉ chứng minh app baseline, **không chứng minh cloud provider IAM, autoscale hay encryption**.

### 19.3. Negative test: rootfs RO khi không cấp tmpfs

Trên chính máy lab, dùng một container **khác** không có tmpfs:

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  python:3.12-alpine \
  sh -ec '
    ls -ld /tmp
    if touch /tmp/should-not-write; then
      echo "FAIL: /tmp is unexpectedly writable"
      exit 1
    else
      echo "PASS: read-only rootfs prevents /tmp write"
    fi
  '
```

Kiểm `/tmp` là directory có permission thích hợp trong image. Nếu path không tồn tại hoặc thiếu POSIX write permission ngay cả trên rootfs RW, đừng quy thất bại hoàn toàn cho RO flag; đối chiếu Docker inspect/mountinfo và bản chạy có tmpfs. Không đổi sang `--privileged` để làm lab.

### 19.4. Cleanup đúng container lab

```bash
# Chỉ xóa container của bài thực hành mà bạn vừa tạo.
docker rm -f serverless-http-lab
```

**PASS:** endpoint localhost hoạt động; không root/privileged; rootfs RO; `/tmp` có phạm vi RW riêng; logs là stdout; không có dữ liệu cần bền được ghi vào filesystem instance.

## 20. Thực hành B — Kiểm kê Cloud Run service mà không thay cấu hình

**Mục tiêu:** xác định service/region/revision, ingress và quyền gọi dịch vụ từ cấu hình cloud mà **không tạo deployment, không đổi IAM hoặc gọi endpoint**.

**Điều kiện:** cloud account lab hoặc project được cho phép, `gcloud` đã đăng nhập bằng identity có quyền **read-only** thích hợp. Không chạy trên tài khoản khác bằng credential được sao chép. Thay placeholders bằng giá trị của môi trường được ủy quyền.

### 20.1. Kiểm đúng project/region

```bash
gcloud config get-value project

# Chỉ list services trong một region được phép.
gcloud run services list \
  --region REGION \
  --format="table(metadata.name,status.url)"
```

Khi dịch vụ dùng giao diện API/version khác, trường hiển thị có thể khác; sử dụng documentation của gcloud version hiện hành. Việc thấy một URL **không tự chứng minh endpoint anonymous/public**; phải xem ingress + invoker IAM/app auth.

### 20.2. Đọc metadata không chứa secret values

```bash
gcloud run services describe SERVICE_NAME \
  --region REGION \
  --format="yaml(metadata.name,metadata.labels,metadata.annotations,status.url)"

gcloud run revisions list \
  --service SERVICE_NAME \
  --region REGION \
  --format="table(metadata.name,status.conditions[0].status)"
```

Lệnh định dạng chỉ lấy những trường metadata nhất định; output vẫn có thể chứa tên miền nội bộ hoặc labels nhạy cảm, nên **redact khi chia sẻ**. Cloud Run schema/CLI có thể biến đổi giữa API v1/v2; nếu filter trả rỗng, đọc phần tài liệu tương ứng hoặc dùng output được reviewer phê duyệt — **không đổ toàn bộ secret/env vào log CI**.

### 20.3. Cần đối chiếu với cấu hình khác

| Câu hỏi | Evidence đề xuất |
|---|---|
| Service được gọi public hay internal? | Ingress config và invoker IAM policy |
| Runtime identity là ai? | Runtime service account/config |
| Image digest đang chạy? | Revision/template image cùng deploy artifact |
| Egress qua VPC hay public? | Service networking config/VPC routing/firewall |
| Secrets nào được tham chiếu? | Tên reference, identity access; **không lấy values** |
| Autoscale/concurrency tối đa? | Service revision config và quotas |
| Có revision cũ vẫn nhận traffic? | Traffic allocation hiện tại |
| Logs/audit có owner? | Log sink, metric alerts, retention |

**PASS:** báo cáo được một bức tranh đủ về service/revisions/identity/ingress/egress dưới dạng **references**, có các khoảng UNKNOWN được nêu rõ. Không gọi public URL, không thay `allUsers`/IAM và không truy vấn metadata endpoint.

## 21. Thực hành C — Kiểm kê Azure Container Apps chỉ đọc

**Mục tiêu:** hiểu public ingress, managed identity, revision/scale và nguyên tắc giữ secret references trong môi trường ACA. Chỉ dùng `az containerapp show/list` trên resource đã được cấp phép.

### 21.1. Tìm tài nguyên theo resource group

```bash
az account show \
  --query '{subscription:id,tenant:tenantId}' \
  -o json

az containerapp list \
  --resource-group RG_NAME \
  --query '[].{name:name,location:location}' \
  -o table
```

Các ID trả về là thông tin account-level có thể nhạy cảm trong tổ chức. Không đưa nguyên output vào kho public/ticket nếu không có quyền. **Không dùng tài khoản có quyền ghi** nếu quyền đọc đủ cho bài.

### 21.2. Chỉ chọn các trường liên quan để review

```bash
az containerapp show \
  --name APP_NAME \
  --resource-group RG_NAME \
  --query '{
    name:name,
    location:location,
    identityType:identity.type,
    ingress:properties.configuration.ingress,
    scale:properties.template.scale
  }' \
  -o json

az containerapp revision list \
  --name APP_NAME \
  --resource-group RG_NAME \
  -o table
```

Kết quả `ingress` có thể bao gồm các trường về exposure và transport mà người review cần; không có nghĩa mọi endpoint được bảo vệ bằng cùng một kiểu IAM. Revision list/scale semantics phụ thuộc ACA modes. **Không chạy `az containerapp secret list/show` hoặc in raw environment config để học viên vô tình thu credential values.**

### 21.3. Bảng cần điền

| Control | Kết luận phải dựa trên |
|---|---|
| External/internal exposure | `properties.configuration.ingress` và environment/network |
| Who can invoke? | Platform/app authentication và ingress access rules |
| Managed identity | `identity.type` cùng role assignments/scope |
| Scale | `properties.template.scale`, min/max replicas/triggers |
| Image release | Container references/revisions sau redaction |
| Secrets | Chỉ tham chiếu và quyền đọc, không trích values |
| Egress | Managed environment routing/NSG/firewall/private endpoints |
| Storage | Volume/reference, permissions, backup/restore owner |

**PASS:** biết chỗ xem public ingress và identity ở ACA mà không nhầm sang AKS/PodSecurityAdmission.

## 22. Thực hành D — AWS ECS Fargate: tách execution role và task role

**Mục tiêu:** đọc đúng task/service definition mà **không chạy task, thay security group hoặc tiết lộ environment/secret values**.

### 22.1. Kiểm ECS service và task definition đang tham chiếu

```bash
aws sts get-caller-identity \
  --query '{Account:Account,Arn:Arn}' --output json

aws ecs describe-services \
  --cluster CLUSTER_NAME \
  --services SERVICE_NAME \
  --query 'services[].{
    name:serviceName,
    taskDefinition:taskDefinition,
    desiredCount:desiredCount,
    launchType:launchType,
    capacityProviderStrategy:capacityProviderStrategy
  }' \
  --output json
```

Chỉ sử dụng AWS profile/role đã được cấp quyền đọc, đừng xuất tệp credentials/secret access keys. Một ECS service có thể chọn **capacity provider strategy** thay vì `launchType` trực tiếp; không suy sai nếu field launchType rỗng.

### 22.2. Xem trường bảo mật trong task definition

```bash
aws ecs describe-task-definition \
  --task-definition TASKDEF_ARN_OR_FAMILY_REVISION \
  --query 'taskDefinition.{
    family:family,
    networkMode:networkMode,
    compatibility:requiresCompatibilities,
    executionRole:executionRoleArn,
    taskRole:taskRoleArn,
    containers:containerDefinitions[].{
      name:name,
      image:image,
      readonlyRootFilesystem:readonlyRootFilesystem,
      privileged:privileged
    }
  }' \
  --output json
```

**Diễn giải:**

- `executionRoleArn` phục vụ các tác vụ platform theo task config (pull images/logs/secrets integration); `taskRoleArn` là quyền mà ứng dụng dùng để gọi cloud APIs.
- IAM role ARN **không** cho biết full permissions; cần IAM policy/permission boundary/trust policy review theo quyền được cấp.
- Không có `privileged: true` chỉ mới loại một đường đặc quyền, chưa chứng minh image an toàn hay task role ít quyền.
- Task definition **không quyết định đầy đủ** VPC subnets/security groups/ALB listener; phải xem ECS service/run task/network config và VPC policy.
- `readonlyRootFilesystem` có thể không khai báo; review default/feature support với Fargate platform version cụ thể, không mặc định là true.
- Không kết luận `desiredCount=0` nghĩa không có tasks/jobs khác hoặc không có traffic từ các sources khác.

### 22.3. Từ finding tới owner

| Finding | Owner | Kiểm chứng |
|---|---|---|
| Image dùng tag mutable | Release | Rebuild/pin digest và revision readback |
| Task role có wildcard permissions | IAM/App | IAM policy analyzer và scope review |
| Execution role đang mang quyền business | Platform/IAM | Tách execution vs task roles |
| ECS service public exposure | Network/Platform | ALB/VPC/security group/route review |
| Missing logs/retention | SRE | CloudWatch/central logging config |
| Ephemeral dữ liệu nghiệp vụ | App/Data | Storage migration + restore drill |

## 23. Thực hành E — Kubernetes Pod templates trên compute do provider quản

**Mục tiêu:** kiểm lại Kubernetes layer khi sử dụng EKS Fargate hoặc nền tảng tương tự, không nhầm rằng provider quản node thì khách hàng không còn PodSpec/RBAC trách nhiệm.

### 23.1. Kiểm mọi loại container và quyền

```bash
# Chỉ đọc trong namespace lab được phép.
kubectl -n serverless-lab get deploy,job,cronjob,pod -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | (
      ($s.containers // [])
      + ($s.initContainers // [])
      + ($s.ephemeralContainers // [])
    )[] as $c
  | [
      $o.kind,
      $o.metadata.name,
      $c.name,
      $c.image,
      (if ($c.securityContext // {}) | has("privileged")
       then ($c.securityContext.privileged | tostring)
       else "UNSET" end),
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
       then ($c.securityContext.readOnlyRootFilesystem | tostring)
       else "UNSET" end)
    ] | @tsv
'
```

Giá trị `UNSET` khác `false` trong báo cáo; nếu policy tổ chức yêu cầu explicit `readOnlyRootFilesystem: true`, cả UNSET và false đều cần xử lý. Bản template của operator/CRD có đường PodSpec riêng, không thuộc phạm vi jq này. Với EKS Fargate, cần kiểm namespace/profile selector và identity theo nhà cung cấp.

### 23.2. Review ServiceAccount và volumes

```bash
kubectl -n serverless-lab get pods -o json | jq '
  .items[]
  | {
      name: .metadata.name,
      uid: .metadata.uid,
      serviceAccountName: .spec.serviceAccountName,
      automountServiceAccountToken: .spec.automountServiceAccountToken,
      volumes: [
        (.spec.volumes // [])[]
        | {name, hostPath, emptyDir, persistentVolumeClaim}
      ]
    }
'
```

Output có thể tiết lộ paths/volume names hoặc IAM associations; chỉ chia sẻ trong phạm vi được duyệt. Không in Secret values. Các field PodSpec chỉ chứng minh intent/API data, **không chứng minh storage encryption hoặc CNI enforcement**.

### 23.3. Dry-run manifest trong cluster lab

Nếu namespace/resource/service account của ví dụ ở mục 16 đã được tạo hợp lệ:

```bash
# Không tạo object; kiểm API/admission của cluster lab.
kubectl apply --dry-run=server -f deployment-lab.yaml
```

**Cảnh báo:** `deployment-lab.yaml` là file do học viên tự đặt theo manifest lab, không phải tệp được tạo trong repository bài học. Một server-side dry-run của Deployment không bảo đảm Pod con được tạo sau này qua admission; muốn test Pod Security Admission, kiểm **Pod admission** riêng trên môi trường lab. Không tạo privileged/hostPath Pod trên production để “thử giới hạn Fargate”.

## 24. Thực hành F — Kiểm thử request, quota và lỗi bằng HTTP localhost

**Mục tiêu:** đo kết quả HTTP an toàn và mô phỏng nguyên tắc idempotency/retry **chỉ trên máy lab**, không load-test cloud endpoint.

### 24.1. Gửi tối đa ba request nhỏ tới container Docker mục 19

Khi `serverless-http-lab` còn chạy:

```bash
for i in 1 2 3; do
  curl --fail --silent --show-error --max-time 3 \
    http://127.0.0.1:18080/healthz
done
```

Kỳ vọng có ba dòng `OK`. Từ đây **không** suy được cold start, autoscale hay retry semantics của Cloud Run/ACA/Fargate; chúng cần các bài kiểm riêng trong tài khoản lab với budget/cost quota đã phê duyệt.

### 24.2. Thiết kế negative tests mà không gây chi phí ngoài ý muốn

| Test | Cách thực hiện an toàn | Tiêu chí |
|---|---|---|
| Request có payload lớn | Unit test offline với synthetic payload nhỏ và giới hạn cấu hình | App trả mã từ chối đúng |
| Caller không có quyền | Mock/SDK auth verifier với token giả; không quét endpoint public | Unauthorized → deny |
| Retry gửi event trùng | Unit test state machine/idempotency store trong local test | Không tạo business side effect lần hai |
| Temp hết quota | Test logic file-size check/streaming trong unit test | Không crash không kiểm soát |
| Provider throttling | Mock HTTP 429/503 có backoff/jitter | Retry bounded, không spam |
| Secret rotated | Mock secret provider/version change | App dùng phiên bản có hiệu lực, không in token |
| Scale-to-zero | Chỉ thực hiện ở tài khoản lab đã cấp budget, quan sát revisions/instances | Không mất durable state |
| Egress bị deny | Test mock target/egress config trong lab có quyền | Không chạm metadata/private endpoints thật |

**Không gửi hàng trăm/nghìn request để chứng minh autoscale**, không dò metadata/instance endpoints, không gây retry storm đến storage/queue production.

## 25. Thực hành G — Phân loại trách nhiệm bằng dữ kiện giả lập

**Mục tiêu:** học viên đánh giá finding theo owner và phân biệt **“Provider managed”** với **“Customer must configure”**. Tất cả dữ kiện giả, có thể thực hiện trên giấy hoặc trong một file Markdown cá nhân.

### 25.1. Tình huống để phân loại

| Finding ID | Quan sát | Primary owner đề xuất | Vì sao |
|---|---|---|---|
| F01 | App image chứa thư viện CVE critical | App/Release | Provider host patch không rebuild image |
| F02 | Cloud Run service cho anonymous invoke ngoài ý định | Platform/App/IAM | Ingress/caller auth là config của service |
| F03 | ECS task role có quyền xóa mọi bucket | IAM/App | Customer task role grants quá rộng |
| F04 | Provider host patch bị chậm theo advisory | Provider + Cloud Platform escalation | Host fleet do provider vận hành theo hợp đồng |
| F05 | Logs chứa bearer token | App/SRE | App logging policy/secret hygiene |
| F06 | Upload result chỉ ở local /tmp, mất sau scale-down | App/Data | Thiết kế durability sai |
| F07 | Egress mở ngoài destinations cần thiết | Platform/Network/App | Cần kiểm network architecture và SSRF |
| F08 | CronJob/K8s batch dùng service account quá rộng | App/IAM/K8s Platform | Managed compute không thay RBAC |
| F09 | Container Apps revision cũ còn nhận traffic | Release/SRE | Traffic rollout/rollback do khách hàng cấu hình |
| F10 | Sensor host không cung cấp raw syscalls cho user | Platform/SOC + provider review | Product visibility limitation, cần compensating telemetry |
| F11 | Queue retry xử lý giao dịch hai lần | App/Data | Idempotency và state machine |
| F12 | Registry image tag bị overwrite bởi CI role | Release/Registry/IAM | Artifact integrity và IAM permission |

### 25.2. Mẫu trả lời

```text
Finding ID: F03
Environment: ecs-fargate-prod (ví dụ)
Evidence: taskRoleArn + IAM policy scope (references only)
Asset at risk: production object storage
Responsible: App + IAM
Accountable: Service/data owner
Provider-managed layer: underlying Fargate host compute
Action: limit task role to required read/write resources
Verification: IAM analyzer/read-only policy review, negative mocked tests
Residual risk: ...
Decision: FAIL until scope and evidence approved
```

### 25.3. Quy tắc chấm kết quả

- **PASS:** owner phân lớp đúng, có evidence và hành động có thể thực hiện.
- **FAIL:** quy hết cho provider dù lỗi do app/IAM/deploy.
- **UNKNOWN:** tài liệu/config chưa đủ để kết luận; phải yêu cầu đúng nguồn.
- **EXCEPTION:** risk owner đã chấp thuận có scope/expiry/compensating controls.
- Không dùng một thông điệp quảng cáo “fully managed” thay cho phân công trách nhiệm thực.

## 26. Thực hành H — Readback bảo mật sau deployment và phát hiện drift

**Mục tiêu:** xây quy trình thu evidence sau rollout theo sản phẩm, không chỉ báo “deploy thành công”.

### 26.1. Checklist evidence cho một revision/task/Pod

1. **Artifact:** deployed image digest có khớp release artifact/signature không?
2. **Caller auth:** trạng thái anonymous/public/internal và app authorization thực.
3. **Runtime identity:** workload service account/task role có đúng bản đã duyệt không?
4. **Network:** ingress/egress/VPC/security group/NSG/firewall có đúng phạm vi?
5. **Secrets:** chỉ refs, quyền đọc tối thiểu; secret version/rotation plan.
6. **Resources:** memory/CPU/timeouts/concurrency/max scale/cost protections.
7. **Storage:** local temp vs persistent output, encryption, backup/restore.
8. **Logs/alerts:** có request ID/revision/audit correlation, không log secret.
9. **Old revisions:** còn traffic hay tasks chưa kết thúc không?
10. **Rollback:** có exact previous digest + config/DB schema compatibility và người duyệt không?

### 26.2. Drift là lỗi bảo mật, không chỉ lỗi vận hành

| Ví dụ drift | Tác động | Hành động |
|---|---|---|
| Console đổi internal ingress thành external | Public reachability ngoài ý định | Cô lập và revert theo change control |
| Runtime IAM được bổ sung wildcard | Tăng blast radius khi app lỗi | Thu hẹp role, audit cloud access |
| Registry tag được retarget | Deployed artifact không như CI kỳ vọng | Pin digest, verify signature |
| Revision cũ tiếp tục nhận requests | Vulnerable code/config vẫn exposed | Kiểm traffic allocation, disable an toàn |
| Concurrency/max instances tăng mạnh | Risk data races/cost abuse | Sizing/rate-limits/approval |
| Network egress quay về default | SSRF/exfil paths mở rộng | Route/firewall validation |
| Logs hoặc audit sink bị tắt | Incident blind spot | Restore logs và rà khoảng trống |
| Secret plaintext được thêm vào env | Credential exposure qua config | Rotate/revoke, remove and audit |
| Kubernetes namespace/profile selector bị đổi | Pod vào compute tier khác | RBAC/profiles/admission check |

**PASS:** mỗi drift có owner, expected/actual, change reference, business impact và kết quả remediation. Không đồng nhất việc `describe` trả JSON hợp lệ với bảo mật đạt yêu cầu.

## 27. Diễn tập sự cố A — Container serverless bị mở public ngoài ý định

### 27.1. Bối cảnh giả định

Một dịch vụ `internal-ledger-api` vốn chỉ được gọi bởi một backend khác. Trong đợt release, một nhân sự đổi ingress/access policy sang public để test nhanh, đồng thời không bật kiểm caller identity ở service. App vẫn yêu cầu business token, nhưng một số endpoint health/diagnostic không kiểm auth và response chứa cấu hình nội bộ. Hệ thống theo dõi phát hiện HTTP 200 từ các nguồn chưa từng được phê duyệt.

**Không kết luận ngay đã có rò dữ liệu** nếu chưa kiểm nội dung response và access logs; nhưng đây là **exposure cần containment**. Provider không có căn cứ tự đoán service nào phải private nếu người dùng đã cho phép public theo API.

### 27.2. Triage và hành động có thứ tự

| Giai đoạn | Việc làm | Evidence |
|---|---|---|
| Xác nhận | So effective ingress, invoker/IAM policy và app auth ở revision đang nhận traffic | Service description, policy change audit, revision ID |
| Phạm vi | Xác định endpoints ảnh hưởng, nguồn request, thời gian exposure | Gateway/WAF logs + app structured logs |
| Containment | Khôi phục internal/private ingress hoặc require-invoker theo runbook đã duyệt | Change ID và readback config |
| Secrets/data | Kiểm endpoint nào lộ token/PII; rotate nếu có khả năng lộ | Redacted sample, owner review |
| Investigation | Liên kết deployer identity với config change, app release và HTTP requests | Cloud audit events, GitOps diff |
| Recovery | Rollback revision/config nếu cần; test authorized and unauthorized callers bằng **mock/lab** | Canary result, readback |
| Monitoring | Cảnh báo anonymous invoke/public ingress change và unusual sources | Alert rule and owner |
| Postmortem | Fix policy-as-code/review approvals, tạo regression tests | PR/CI result |

**Không nên:** gửi loạt request/fuzz tới service production để “xem còn bị public không”, xóa toàn bộ revisions ngay khi cần audit, hoặc chia sẻ full response chứa nội dung nhạy cảm vào ticket. Nên dùng configuration readback, controlled test account và cloud audit.

### 27.3. Câu hỏi đánh giá

- *Network public* và *anonymous invoker* có phải một khái niệm không? **Không**: một dịch vụ có địa chỉ public nhưng từ chối caller không có auth tùy cấu hình.
- App auth có thay service invocation policy không? **Không**: nên có defense in depth.
- Provider quản load balancer có chịu trách nhiệm vì khách hàng bật public không? **Thông thường không**, trừ lỗi provider làm sai contract; khách hàng quản exposure choice.
- Có đủ để đóng finding khi ingress đã đổi lại? **Chưa**: cần impact window, unauthorized requests, leaked data, monitoring và CI gate chống tái diễn.

## 28. Diễn tập sự cố B — SSRF hoặc RCE lợi dụng runtime identity

### 28.1. Bối cảnh giả định

Một endpoint nhận URL từ người dùng, tải file về và tạo thumbnail. Một attacker gửi URL ngoài allowlist; ứng dụng có lỗi SSRF. Logs cho thấy hoạt động outbound bất thường sau request, và IAM audit xuất hiện các calls đọc bucket không thuộc chức năng thumbnail. Runtime identity đang được gán quyền đọc toàn bộ object storage trong account. Không có bằng chứng attacker đã vượt container sandbox/host kernel.

**Bài học:** không cần host escape để gây thiệt hại. Runtime identity có thể bị lạm dụng bằng chính quyền cloud API mà người dùng đã cấp.

### 28.2. Phân tích theo ranh giới

| Lớp | Điểm cần xem | Người chịu trách nhiệm |
|---|---|---|
| Application URL parser/fetcher | Allowlist, redirect, DNS/IP validation, timeout | App |
| Network egress | VPC routing, private/metadata ranges, proxy/firewall | Platform/Network |
| Workload identity | Role/policies, scope data, session lifetime | IAM/App |
| Cloud resource authorization | Bucket ACL/IAM, KMS, data segmentation | IAM/Data |
| Secrets | Có static key nào bị lộ hoặc token nào bị log? | Security/App |
| Runtime host/kernel | Có dấu host compromise không? | Provider + Platform/IR escalation |
| Evidence | Request ID → revision → runtime role → cloud API events | SOC/SRE |

### 28.3. Runbook

1. **Phân loại:** ghi incident ID, request IDs, revision/image digest, runtime identity, timestamps và vùng dữ liệu có thể bị ảnh hưởng.
2. **Containment:** giới hạn ingress/egress hoặc tắt tính năng fetch nguy hiểm theo quy trình, hạn chế quyền role/secret ngay theo risk owner.
3. **Preserve evidence:** lấy application logs/cloud audit/network activity có redact, IAM policy snapshots và configuration diff.
4. **Impact:** đối chiếu cloud API calls thật, accessed objects, KMS/key events, response volumes và dấu exfil; đừng suy dữ liệu đã bị lấy chỉ vì role có quyền.
5. **Fix:** validate URL theo allowlist/destination, hạn chế redirect, bảo vệ egress, thu hẹp workload role và sửa code.
6. **Credential response:** rotate/revoke static secrets nếu có bằng chứng hoặc nghi lộ; kiểm hiệu lực token sessions theo provider, không tin xóa env là vô hiệu hóa mọi session.
7. **Recovery:** deploy image digest đã scan/ký, chuyển traffic có kiểm soát; kiểm behavior bằng mock endpoints.
8. **Verification:** IAM policy readback, denied-to-unapproved-resource test bằng policy analyzer/mocks, egress review, logs/alerts và post-incident data owner approval.

**Không thử gọi metadata endpoint thật** hay cố lấy access token để tái hiện SSRF trong production. Dùng mock server/cấu hình offline và IAM analyzer. Nếu nghi platform isolation failure, phối hợp provider support qua kênh bảo mật thay vì tự tìm host-root access.

## 29. Diễn tập sự cố C — Autoscaling abuse và xử lý job trùng

### 29.1. Bối cảnh giả định

Một API public cho phép upload document nhỏ, rồi phát message vào queue xử lý PDF. Client độc hại gửi nhiều request hợp lệ từ góc nhìn HTTP; autoscaler tạo nhiều instances, memory/temp tăng và bill tăng. Khi backend timeout, queue retry gây cùng một hóa đơn được tạo hai lần vì thiếu idempotency key.

Tình huống có **hai sự cố khác nhau**: resource/cost abuse và data correctness. Chỉ tăng max instances hoặc giảm concurrency không chữa được cả hai.

### 29.2. Cách phân rã

```mermaid
flowchart TD
    R["Request burst / duplicate events"] --> AUTH["Caller auth, per-user quotas, payload limits"]
    AUTH --> QUEUE["Durable queue + dedup/idempotency"]
    QUEUE --> SCALE["Bounded concurrency, autoscaling, timeout"]
    SCALE --> DB["Transactional business operation"]
    DB --> AUD["Cloud billing + app metrics + audit"]
    AUD --> IR["Rate-limit, contain, rollback, recover"]
```

### 29.3. Hành động và tiêu chí

| Rủi ro | Kiểm soát | Cách nghiệm thu |
|---|---|---|
| Request flood | Auth, per-tenant rate limit, gateway/WAF | Mock traffic test không vượt ngưỡng đã chọn |
| Huge payload/decompression bomb | Max body/file size, recursion limits, streaming | Unit tests reject file không phù hợp |
| Unlimited scale | Max instances/tasks, queue backpressure, quotas | Capacity/budget design review |
| Retry storm | Exponential backoff/jitter, retry budget, DLQ | Fault-injection offline |
| Double charge/write | Idempotency key, DB uniqueness/transaction | Same event twice → one business effect |
| Timeout partial commit | Consistent transactional state and retry semantics | Unit/integration tests |
| Cost anomalies | Budget alerts, usage metrics, on-call | Alert drill, không coi budget là hard cap |
| Temp/memory blowup | Limits, cleanup, temp quota | Controlled local resource tests |

**Triage khi thật:** giới hạn ingress/trigger theo runbook, rà logs/metrics/Cloud billing, preserve affected event IDs, xác định tác vụ nào thực sự đã commit, reconcile theo nghiệp vụ và tránh retry hàng loạt trong lúc DB chưa ổn định.

## 30. Compliance, data residency và quyền kiểm tra hạ tầng

### 30.1. Chứng cứ nào thuộc provider và chứng cứ nào thuộc khách hàng?

| Loại yêu cầu | Evidence provider | Evidence khách hàng |
|---|---|---|
| Physical access/datacenter | Assurance reports, data center controls theo hợp đồng | Region selection, vendor risk assessment |
| Host patching/hypervisor | Managed service security posture/bulletins | Theo advisory, giới hạn phiên bản và incident escalation |
| Data residency | Region availability và sản phẩm hỗ trợ | Chọn đúng region, backup/log/export routes và policy residency |
| Encryption at rest | Managed storage/KMS features | Key policy, access, chosen storage class, rotation |
| Encryption in transit | Managed endpoint/TLS capabilities | Client/server TLS settings, private endpoints, app-to-dependency |
| IAM access review | Identity platform audit primitives | Role bindings, least privilege, periodic review |
| Secrets protection | Secret manager capabilities | Runtime identity grants, rotation, app logging hygiene |
| Business data recovery | Managed DB/storage recovery primitives | RPO/RTO, backup restore drills, data integrity tests |
| Incident notification | Provider contract/support | Detection, impact assessment, reporting obligations |

Không giả định việc chọn một region ngăn mọi log, backup, metric hoặc third-party processing ra khỏi vùng đó; cần đối chiếu service data residency contract, log sinks và cross-region replication.

### 30.2. Shared fate và trách nhiệm khi nền tảng gặp sự cố

Một outage cloud/provider có thể khiến khách hàng không truy cập host để sửa, nhưng khách hàng vẫn cần:

- Kiến trúc multi-zone/region khi RTO/RPO yêu cầu và sản phẩm hỗ trợ.
- Giới hạn blast radius theo project/account/subscription, IAM và release units.
- Retry/queue/data correctness khi provider API trả 429/503 hoặc delayed events.
- Khả năng tái triển khai từ signed artifact và IaC vào môi trường dự phòng.
- Quy trình liên hệ provider support, status page và đường escalation.
- Phân biệt **provider data recovery capabilities** với **business recovery obligations**.

**Không gọi “managed backup = đã thử restore”.** Phải có kiểm thử khôi phục dữ liệu/cấu hình ứng dụng và đánh giá business integrity.

### 30.3. Khi nào mô hình serverless không đáp ứng yêu cầu?

Nếu ứng dụng yêu cầu kernel eBPF/syscall-level forensic đầy đủ, host device passthrough, kernel modules, custom privileged daemons hoặc node-root controls mà sản phẩm không cung cấp, không nên cố bypass. Cần chọn mô hình compute khác được phê duyệt và đánh giá trade-off:

- Kubernetes/VM tự quản hoặc managed node pools cho phép host-level control nhưng mang thêm trách nhiệm patch và vận hành.
- Sandbox runtime chuyên biệt nếu cần isolation cao với telemetry guest/host phù hợp.
- Dịch vụ managed application có giới hạn đặc thù phù hợp nếu ưu tiên ít vận hành host.
- Platform security review, budget, SLO, incident readiness và compliance đều phải cùng phê duyệt.

## 31. Checklist trước khi triển khai container serverless

### 31.1. Phân định trách nhiệm và nền tảng

- [ ] Xác định chính xác dịch vụ: Cloud Run, Azure Container Apps, ECS Fargate, EKS Fargate hoặc sản phẩm khác; không gọi chung “serverless Kubernetes”.
- [ ] Có tài liệu shared responsibility của product/plan/version đang dùng và người chịu trách nhiệm bên nội bộ.
- [ ] Xác định host/node kernel/runtime patching thuộc provider hay customer trong triển khai này.
- [ ] Liệt kê customer configuration surfaces: service/task/Pod, IAM, network, storage, CI, logs, scaling.
- [ ] Đã biết giới hạn RuntimeClass, seccomp, rootfs, device passthrough, host access và monitoring theo sản phẩm.
- [ ] Có phương án thu thập host-level evidence qua provider support nếu incident cần, không hứa quyền SSH không tồn tại.
- [ ] Chọn region/data residency/backup routes và logging phù hợp chính sách.
- [ ] Chia owner App/Release, Platform, Security/IAM, Data và provider; không có control vô chủ.
- [ ] Có alert khi vendor advisory, runtime deprecation hoặc platform behavior thay đổi.

### 31.2. Image, supply chain và cấu hình triển khai

- [ ] Image mọi container có owner, base image/version được kiểm và rebuild policy.
- [ ] SBOM, CVE scan, provenance và signer trust pass; exceptions có expiry.
- [ ] Đã pin artifact digest/release ID và kiểm effective image của revision/task/Pod.
- [ ] Registry push/pull IAM, retention và audit được thiết kế.
- [ ] Không ghi secrets vào Dockerfile, image layers, literal env trong IaC hoặc logs.
- [ ] Runtime user/container permissions được giảm khi product/OS hỗ trợ; không yêu cầu privileged/host path không cần.
- [ ] CI policy gate kiểm đúng kind service/task/Pod; không áp ngầm Kubernetes policies lên PaaS không cung cấp Kubernetes API.
- [ ] Mọi revision/traffic allocation đã được kiểm; không có vulnerable revision cũ nhận traffic ngoài ý định.
- [ ] Có phương án rollback theo exact artifact + configuration + DB schema compatibility.
- [ ] Console/manual changes được audit và phát hiện drift so với IaC/GitOps.

### 31.3. Identity, ingress, egress và secrets

- [ ] Deployer, registry pull, runtime identity và caller identity được tách.
- [ ] Runtime identity không phải Editor/Admin/cluster-admin mặc định; quyền object/database/queue nhỏ nhất.
- [ ] ECS execution role không dùng thay task role nghiệp vụ; EKS Pod execution role khác workload IAM.
- [ ] Anonymous invoker/public ingress chỉ được phép với use case đã duyệt.
- [ ] App authentication/authorization, object-level access và tenant isolation có test.
- [ ] TLS/HTTPS/custom domain, gateway/WAF, request validation và rate limits đạt.
- [ ] Egress/VPC routing, firewall/NSG/security groups, private endpoints và DNS được review.
- [ ] Tính năng fetch URL có SSRF validation và egress allowlist/proxy phù hợp; không thử metadata thật.
- [ ] Secret manager references, IAM, rotation, expiration và phiên bản đang dùng được xác minh.
- [ ] App không in Authorization headers/cookies/secret values vào logs/traces.
- [ ] Khả năng tạo key/token mới, disable/revoke và cloud audit đã có runbook.

### 31.4. Dữ liệu, tài nguyên và chống lạm dụng

- [ ] Temporary filesystem không chứa dữ liệu nghiệp vụ cần bền; persistent output dùng storage phù hợp.
- [ ] App hỗ trợ instance replacement, retry, crash, scale-to-zero, cold start và graceful shutdown.
- [ ] Có idempotency/dedup cho queue/events/HTTP retry liên quan tới side effects.
- [ ] CPU/memory/concurrency/min/max instances/tasks, timeouts và quotas được sizing.
- [ ] Có chống upload lớn/decompression bomb/temp exhaustion/denial-of-wallet.
- [ ] Có cost/billing alerts và plan incident khi workload bị abuse.
- [ ] Persistent data có owner, encryption, ACL, retention, backup/restore và RPO/RTO thử nghiệm.
- [ ] Logs, backup, artifact và Secret references tuân thủ data residency/privacy.
- [ ] Database transaction/schema migration không tạo rollback phá hủy dữ liệu.
- [ ] Không coi budget alert là hard cost cap hoặc autoscale là defense chống bot.

### 31.5. Monitoring, admission và ứng phó

- [ ] App structured logs có request ID, revision/digest, runtime identity và UTC timestamp; không ghi PII/secret thừa.
- [ ] Cloud control-plane IAM/ingress/deploy changes có audit và người trực cảnh báo.
- [ ] Network/service/registry errors, 4xx/5xx, latency, retries, queue backlog và costs có metrics phù hợp.
- [ ] Cloud runtime limited visibility được ghi UNKNOWN hoặc có provider assurance; không nói host syscall coverage khi không có.
- [ ] Có staged/canary rollout, dry-run/policy checks và effective config readback.
- [ ] Có negative tests cho anonymous invoke, IAM overprivilege, egress, secret leakage và duplicate events bằng lab/mocks.
- [ ] Có runbook public ingress accidental exposure và runtime IAM/SSRF compromise.
- [ ] Có quy trình preserve evidence trước khi xóa revision/task, nhưng containment được ưu tiên khi cần.
- [ ] Policy exceptions có owner, phạm vi, compensating controls và hạn chót.
- [ ] Security, App, Platform, Data owner cùng chấp nhận residual risks có bằng chứng.

## 32. Các hiểu lầm phổ biến

**“Không quản server nghĩa không có server hay kernel.”** Sai. Hạ tầng tồn tại và do provider vận hành theo hợp đồng.

**“Provider tự vá mọi CVE trong image tôi build.”** Sai. Container base image, app dependencies và SBOM vẫn cần rebuild/redeploy của người sở hữu image.

**“Cloud Run, Azure Container Apps và ECS/EKS Fargate là cùng một Pod API.”** Sai. Mỗi sản phẩm có control surface và network/identity/runtime semantics riêng.

**“Cloud Run là Kubernetes nên tôi dùng `kubectl apply Deployment`.”** Không trực tiếp; dùng product API/CLI mà dịch vụ cung cấp.

**“ECS Fargate không cần cấu hình VPC/security groups.”** Sai. Networking config thuộc khách hàng trong phạm vi ECS/VPC.

**“EKS Fargate không cần review PodSpec hoặc Kubernetes RBAC.”** Sai. Managed compute không xóa trách nhiệm K8s workload config.

**“Serverless runtime identity tự xác thực user gọi HTTP.”** Sai. Caller authorization và runtime cloud API permissions là các lớp khác nhau.

**“Service có URL public nghĩa ai cũng được gọi.”** Chưa chắc; còn invoker auth, ingress và app auth. Ngược lại, endpoint private không tự bảo đảm object-level authorization.

**“Scale-to-zero có nghĩa secrets được xóa ở mọi nơi.”** Không; secret store, logs, request data và backend storage có vòng đời khác.

**“Một instance sống đủ lâu để giữ file người dùng.”** Không; instance/task có thể bị thay bất kỳ lúc nào theo service semantics.

**“Autoscaling luôn chống DDoS tốt hơn.”** Không. Nó có thể khiến tăng chi phí hoặc cạn quota; cần rate limits và auth.

**“Serverless không bao giờ chạy request song song.”** Sai. Concurrency tùy product/config, ứng dụng phải thread-safe và tenant-safe.

**“Queue event chỉ được giao đúng một lần.”** Không nên giả định; idempotency là trách nhiệm ứng dụng.

**“Một revision rollback luôn an toàn.”** Chưa chắc, có thể reintroduce CVE hoặc không còn tương thích schema dữ liệu.

**“Managed Secret Manager bảo đảm token không xuất hiện trong log.”** Không. App có thể tự in token hoặc stacktrace chứa secret.

**“Không có host eBPF logs nghĩa không có runtime attack.”** Không. Nhiều dịch vụ không cấp host visibility; cần app/cloud audit và vendor assurance.

**“Đã scan image thì không cần IAM least privilege.”** Sai. Image sạch vẫn có thể bị logic bug/SSRF và lạm dụng role rộng.

**“Một billing budget là chặn chi phí tuyệt đối.”** Không mặc định; alerts và hard caps là các tính năng/semantics riêng.

**“Không có HostPath ở ECS task nghĩa không có đường truy cập dữ liệu nhạy cảm.”** Không. IAM và network vẫn có thể cho quyền tới object storage/DB.

**“Provider-managed backup nghĩa không cần diễn tập restore.”** Không. Business RPO/RTO và tính đúng đắn dữ liệu vẫn phải thử.

## 33. Câu hỏi tự kiểm tra và đáp án

1. Container serverless có nghĩa không tồn tại host kernel không?  
   **Không.** Hạ tầng vẫn có, nhưng một số lớp được provider vận hành.
2. Vì sao cần xác định product cụ thể trước khi chọn chính sách?  
   **Vì** API, IAM, network, filesystem, runtimes và quyền kiểm khác nhau.
3. Cloud Run service có phải Deployment Kubernetes do khách hàng quản không?  
   **Không.** Là managed service theo API riêng.
4. ECS Fargate và EKS Fargate khác nhau ở gì?  
   **ECS** dùng task/service definitions; **EKS** dùng Kubernetes Pod/controllers với compute Fargate.
5. Khi provider vá host, ai vá Python dependency có CVE trong image?  
   **App/Release** hoặc image owner.
6. Registry allowlist có thay signature verification không?  
   **Không.** Registry là nguồn, signature xác minh artifact identity/trust.
7. Runtime task role và execution role trong ECS khác nhau ở điểm nào?  
   **Task role** cấp quyền cloud API cho app; **execution role** hỗ trợ platform task operations.
8. Managed identity của container có tự bắt caller đăng nhập HTTP không?  
   **Không.** Invocation auth là kiểm soát khác.
9. Public network endpoint có chắc anonymous invoke được không?  
   **Không**, cần kiểm invoker/service auth và app authorization.
10. Internal-only ingress có tự bảo vệ object-level authorization không?  
    **Không.** App vẫn phải kiểm tenant/user permissions.
11. Một Pod EKS Fargate có thể bỏ review ServiceAccount/RBAC không?  
    **Không.** Kubernetes workload identity và cloud IAM vẫn quan trọng.
12. Tại sao không giữ output quan trọng ở `/tmp`?  
    **Vì** filesystem tạm không có durability qua instance/task loss.
13. Cloud Run writable filesystem có luôn là một ổ đĩa bền không?  
    **Không.** Có thể là memory-backed/ephemeral; cần đọc service docs.
14. Scale-to-zero có làm hết mọi state ở external database không?  
    **Không.** Dữ liệu ngoài instance có lifecycle riêng.
15. Vì sao autoscale có thể làm tăng rủi ro chi phí?  
    **Vì** request flood có thể kích hoạt thêm instances/tasks.
16. Concurrency gây loại lỗi nào?  
    **Race**, shared mutable state, tenant data mix-up và memory pressure.
17. Vì sao retry cần idempotency key?  
    **Vì** cùng operation có thể được gửi/xử lý nhiều lần.
18. Làm sao phân biệt CI image PASS với service config security PASS?  
    **Hai gate khác:** artifact vs runtime configuration, IAM, network, secrets.
19. Nếu app logs chứa token, ai phải khắc phục chính?  
    **App/SRE** và Security/IAM phối hợp rotate/revoke.
20. SSRF có cần host escape để gọi cloud APIs không?  
    **Không**, nếu workload identity/network cho quyền gọi.
21. Điều gì xảy ra nếu service cũ vẫn nhận traffic sau patch?  
    **Rủi ro cũ còn tồn tại** và có thể tiếp tục dùng config/credentials cũ.
22. Vì sao `kubectl describe pod` không là công cụ mặc định cho Cloud Run/ACA?  
    **Vì** không trực tiếp quản Kubernetes Pod API của những sản phẩm này.
23. Vì sao không mặc nhiên cài host eBPF daemon lên managed app service?  
    **Vì** thường không có host-root/DaemonSet access; cần telemetry khác.
24. Cloud audit logs thay app logs hoàn toàn được không?  
    **Không.** Audit thấy API/config, không đầy đủ business auth/process behavior.
25. Egress policy có tự ngăn mọi SSRF qua managed APIs không?  
    **Không chắc**, còn routing, identity và application validation.
26. Khi cloud provider thông báo host advisory, khách hàng còn việc gì?  
    **Đánh giá ảnh hưởng sản phẩm, config/version, compliance, incident communications** và app-level risk.
27. Compliance host audit thuộc ai, business data restore thuộc ai?  
    **Provider** có host assurance; **data/app owner** quản restore yêu cầu nghiệp vụ.
28. Có nên stress-test Cloud Run public URL chỉ để xem autoscale?  
    **Không**, dùng lab có quota/budget và phê duyệt hoặc mock offline.
29. Khi IAM role quá rộng, ai quyết định risk acceptance?  
    **IAM/Security cùng service/data owner** theo quy trình; provider không tự chọn quyền.
30. Khi nào một release được coi là đủ điều kiện bảo mật?  
    **Khi** supply chain, identity, ingress/egress, secrets, data, quotas, telemetry, rollout và recovery cùng có evidence.

## 34. Tài liệu tham khảo và kết luận

Các trang sau là **điểm đối chiếu chính thức**; trước khi áp production cần kiểm đúng **nền tảng, edition, khu vực, OS và phiên bản tài liệu**. Tài liệu sản phẩm có thể đổi tên/trường API và default theo thời gian.

### 34.1. Google Cloud Run và shared responsibility

- [Google Cloud Run — Documentation](https://cloud.google.com/run/docs) — Services, jobs, containers và scaling.
- [Cloud Run — Security Overview](https://cloud.google.com/run/docs/securing/security) — Security controls và phạm vi sản phẩm.
- [Cloud Run — Service Identity](https://cloud.google.com/run/docs/securing/service-identity) — Danh tính runtime dùng gọi APIs.
- [Cloud Run — Authentication](https://cloud.google.com/run/docs/authenticating/overview) — Xác thực caller và service-to-service.
- [Cloud Run — Container Runtime Contract](https://cloud.google.com/run/docs/container-contract) — Port, lifecycle, filesystem và execution semantics.
- [Google Cloud — Shared Responsibility and Shared Fate](https://cloud.google.com/architecture/framework/security/shared-responsibility-shared-fate) — Trách nhiệm khách hàng/provider.

### 34.2. Microsoft Azure Container Apps

- [Azure Container Apps — Overview](https://learn.microsoft.com/en-us/azure/container-apps/overview) — Managed environments, apps và jobs.
- [Azure Container Apps — Security](https://learn.microsoft.com/en-us/azure/container-apps/security) — Các khái niệm bảo mật của ACA.
- [Azure Container Apps — Networking](https://learn.microsoft.com/en-us/azure/container-apps/networking) — Ingress/egress, virtual network integration.
- [Azure Container Apps — Authentication](https://learn.microsoft.com/en-us/azure/container-apps/authentication) — Auth platform và caller controls.
- [Azure — Shared Responsibility](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility) — Nền tảng trách nhiệm provider/customer.

### 34.3. Amazon ECS/EKS Fargate

- [AWS Fargate — Introduction](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html) — Managed compute for containers.
- [Amazon ECS — Task Definitions](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_definitions.html) — Task identity/containers/resources/volumes.
- [Amazon ECS — Task IAM Role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-iam-roles.html) — Quyền runtime của app.
- [Amazon ECS — Task Execution IAM Role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html) — Quyền hỗ trợ ECS task lifecycle.
- [Amazon EKS — AWS Fargate](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html) — Kubernetes Pods với Fargate compute.
- [AWS — Shared Responsibility Model](https://aws.amazon.com/compliance/shared-responsibility-model/) — Ranh giới trách nhiệm cloud.

### 34.4. Chuẩn chung và kiểm soát Kubernetes

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted với Kubernetes APIs.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Kubernetes identity riêng cloud IAM.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Chỉ áp khi sản phẩm cung cấp Kubernetes/CNI hỗ trợ.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image digests và OCI artifacts.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Signing/provenance verification.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth cho workload có Kubernetes.

### 34.5. Bài tập áp dụng sau khóa học

Hãy chọn **một dịch vụ giả lập** trong Cloud Run, Azure Container Apps, ECS Fargate hoặc EKS Fargate và điền phiếu:

```text
Service / platform / region: ...
Owner / reviewer: ...
Image digest, SBOM, signature gate: ...
Deploy/runtime/pull/caller identities: ...
Ingress and app authorization: ...
Egress/SSRF and network architecture: ...
Secrets references and rotation: ...
Persistent data and RPO/RTO: ...
CPU, memory, concurrency, timeouts, max scale: ...
Logging, audit, on-call and cost alerts: ...
Provider-managed responsibilities: ...
Customer-managed responsibilities: ...
Unverified controls / exceptions: ...
Safe test evidence (local, dry-run, read-only cloud): ...
Release decision: APPROVE / BLOCK / CONDITIONAL
```

**Tiêu chí đạt:** phiếu nêu được **ai kiểm soát từng bề mặt**, có bằng chứng/config ở đúng API của sản phẩm, không đoán rằng “serverless tự đảm bảo”, không đòi host access trái sản phẩm và không đưa credential/dữ liệu thật vào bài lab.

**Ghi nhớ:** Nhà cung cấp container serverless giúp giảm gánh nặng quản host/compute, **không chuyển giao trách nhiệm về mã nguồn, image/SBOM, IAM, public ingress, egress, secrets, dữ liệu, concurrency, chi phí và phục hồi**. Một dịch vụ được nghiệm thu an toàn khi **shared responsibility được định nghĩa theo product thực, artifact có provenance, quyền được giới hạn, triển khai được xác minh, log và runbook sẵn sàng, và mọi khoảng UNKNOWN có owner giải quyết**.
