# Giảm quyền với registry credentials và imagePullSecrets

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Xây dựng tư duy bảo mật container xuyên suốt build, phân phối và chạy workload, từ image design, vulnerability scanning, SBOM, registry tới Linux privileges, secrets, chính sách Pod/Kubernetes, runtime monitoring và incident response.  
> **Chương:** Danh tính workload.  
> **Trọng tâm:** Least privilege cho **registry credentials** và Kubernetes **`imagePullSecrets`**, phân tách CI push, protected publisher, scanner và kubelet pull identities.  
> **Lưu ý lab:** Mọi host `example.invalid`, digest `<...>`, tên robot và namespace giả định đều là dữ liệu minh họa. Các lệnh tạo/sửa tài nguyên chỉ chạy trong cluster lab đã được cho phép.

## 1. Tình huống mở đầu: Pod chỉ cần pull nhưng được trao token có quyền push

Một nhóm dùng private registry để phát hành image của dịch vụ thanh toán. CI có robot token `release-bot` được phép pull, push, sửa tag và xóa artifacts trong nhiều repositories. Để Kubernetes kéo image được, một kỹ sư tạo `imagePullSecrets` từ chính robot token đó và gán cho mọi Pod production.

Đến một ngày, bản sao Docker config chứa token xuất hiện trong artifact debug, hoặc người có quyền tạo Pod trong namespace lợi dụng khả năng tham chiếu Secret để tải private images. Nếu raw credential bị lộ, attacker có thể sử dụng **quyền thật tại registry**: không chỉ đọc nội dung image mà còn push/tag/delete theo ACL. Từ một quyền kỹ thuật dùng để tải phần mềm, hệ thống đã vô tình cấp khả năng **thay thế nguồn phần mềm mà production sẽ chạy**.

Câu hỏi cần giải quyết:

1. Node cần đúng quyền nào để pull image từ private registry?
2. Ai nên có push, tag-update, delete và admin permissions?
3. `imagePullSecrets` do kubelet sử dụng có tự xuất hiện trong filesystem của app container không?
4. Kubernetes ServiceAccount token và registry robot credential có phải một thứ không?
5. Vì sao Secret Base64 và namespace-scoped references không đủ làm bảo mật?
6. Có thể giới hạn token theo repository, môi trường, cluster và thời gian không?
7. Khi token lộ/hết hạn, làm sao rotate không làm hỏng new node/rollout?

**Mục tiêu cốt lõi:** Mỗi actor chỉ có **đúng quyền, đúng repository, đúng môi trường và đúng thời hạn** cần thiết. Pull identity không được có quyền sửa image/release state.

## 2. Kết quả học tập và tiêu chí thực hành

Sau bài này, người học có thể:

- Phân biệt registry authentication/authorization, image integrity/signing và Kubernetes workload identity.
- Đọc image reference: hostname, repository, tag và digest.
- Phân loại quyền pull, push, retag/promote, delete, manage ACL và quản trị.
- Thiết kế permission matrix cho builder, scanner, signer, publisher và node.
- Giải thích kubelet/CRI pull sequence và các nguồn cung cấp credential.
- Hiểu Secret type `kubernetes.io/dockerconfigjson`, `imagePullSecrets` và ServiceAccount defaulting.
- Kiểm tra Secret metadata, Pod references và RBAC mà không in credential.
- Tách quyền registry theo namespace, môi trường, region, cluster và workload.
- So sánh robot token lâu dài, short-lived scoped token, OIDC federation và kubelet credential provider.
- Lập quy trình lifecycle issuance, storage, rotation, revocation và emergency access.
- Đánh giá nguy cơ từ quyền tạo Pod, đọc Secrets, node access và CI logs.
- Điều tra `ErrImagePull`/`ImagePullBackOff` theo từng lớp thay vì cấp admin token.
- Viết và kiểm thử policy, lab âm, audit/detection và runbook credential compromise.

### 2.1. Giới hạn của chủ đề

Least-privilege pull credentials không chứng minh image được build từ source đã duyệt, không thay chữ ký/provenance/SBOM/CVE scan, và không thay Pod runtime security. Các lớp này phối hợp nhưng phải có trust policies riêng.

## 3. Sơ đồ chuỗi cung ứng: không dùng chung identity

```mermaid
flowchart LR
    Source["Protected source"]
    Builder["CI builder"]
    Candidate["Candidate registry"]
    Scan["Scanner / SBOM"]
    Publisher["Protected publisher + signer"]
    Release["Release registry"]
    Auth["Registry IAM / token service"]
    Node["Kubelet / CRI runtime"]
    App["Application process"]
    Source --> Builder
    Builder -->|"Scoped candidate push"| Candidate
    Candidate -->|"Scoped scan pull"| Scan
    Scan --> Publisher
    Publisher -->|"Protected release push / sign"| Release
    Auth -. "Authorizes each actor separately" .-> Release
    Release -->|"Scoped pull only"| Node
    Node --> App
```

- **Builder**: tạo output và ghi repository ứng viên; không trực tiếp phát hành production.
- **Scanner**: đọc artifact; phát hành scan/SBOM evidence qua identity riêng.
- **Signer/publisher**: kiểm release decision và chỉ promote/sign đúng digest đã phê duyệt.
- **Kubelet/CRI**: lấy manifest/blobs từ approved registry; không cần push/delete.
- **Application process**: cần identity riêng cho API/database; thông thường không cần registry pull credential.
- **Registry administrator**: quản trị IAM, retention, storage; không làm credential chạy Pod.

### 3.1. Ranh giới tin cậy

| Ranh giới | Kiểm soát |
|---|---|
| Source → builder | Protected branch, reviewed commit, builder identity |
| Builder → registry | Chỉ push candidate repo, no production publisher role |
| Scanner → registry | Pull/inspect only, no tag replacement |
| Publisher → release | Approval, signed digest/provenance, separate permission |
| Kubelet → registry | Scoped pull, TLS, correct hostname, short credential lifetime |
| API server → Secret | RBAC, encryption at rest, audit, admission |
| Pod → business services | Workload identity/service account, API authorization riêng |
| Registry → node/runtime | Digest integrity, signature/admission, runtime controls |

### 3.2. Vì sao một robot token dùng chung nguy hiểm?

Cùng một token cho CI, scanner, Kubernetes và developers làm khó audit actor và khiến lộ token ở một nơi có thể ảnh hưởng mọi môi trường. Identity separation giảm phạm vi sự cố và cho phép revoke từng vai trò.

## 4. Hiểu đúng registry, repository, tag và digest

Image reference có thể là:

```text
registry.example.invalid/team/payments:release-2026-12
registry.example.invalid/team/payments@sha256:<verified-image-manifest-digest>
```

- **Registry**: nơi phân phối OCI image artifacts.
- **Repository**: `team/payments`, thường là phạm vi ACL.
- **Tag**: tên tham chiếu có thể bị đổi theo policy.
- **Digest**: content hash của manifest/index/blob, bất biến theo bytes.
- **Index**: tham chiếu tới nhiều platform manifests; một tag có thể chỉ tới index.

Biết digest không cấp quyền pull repository private. Có quyền pull cũng không tự chứng minh digest thuộc publisher được tin hoặc không chứa CVE. Image signature/admission phải được verify theo **digest thực**.

### 4.1. Các thao tác registry và quyền nên cấp

| Hành động | Ý nghĩa | Node runtime cần? |
|---|---|---|
| Pull | Đọc manifests/index/blobs của repo được phép | **Có** nếu private image |
| Push | Upload blobs/manifests | Không |
| Tag update | Gán/đổi tag sang digest khác | Không |
| Promote | Đưa digest vào release channel | Không |
| Delete/retention | Xóa artifact theo semantics registry | Không |
| List/catalog | Đọc repo/tag metadata | Không mặc định |
| IAM/admin | Sửa roles, robot accounts, policies | Không |

Granularity khác nhau theo vendor: nhiều registry gộp push với tag modifications. Khi không có quyền tách retag, dùng protected repositories và release pipeline để khóa ranh giới.

## 5. Registry authentication khác authorization

**Authentication** xác minh caller/credential. **Authorization** trả lời caller có được `pull` với repo `team/payments`, hay `push` với release repo không.

Một registry theo Docker Registry/OCI Distribution có thể yêu cầu token qua Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team/payments:pull"
```

Đây chỉ là ví dụ header. `401` khi chưa auth có thể bình thường, không đồng nghĩa lỗi hệ thống. Token service quyết định scope theo identity; registry kiểm action/resource. Các hệ triển khai khác có thể dùng Basic auth, IAM integration hoặc provider-specific mechanisms.

### 5.1. Trình tự pull

```mermaid
sequenceDiagram
    participant K as Kubelet / CRI
    participant R as Registry API
    participant I as IAM / token service
    participant S as Storage / CDN
    K->>R: GET manifest over TLS
    R-->>K: Bearer challenge if required
    K->>I: Authenticate, request repo pull scope
    I-->>K: Scoped token / authorization
    K->>R: Request manifest and layers
    R->>S: Authorized blob access / possible redirect
    S-->>K: Blob bytes through verified channel
    K->>K: Check digests and unpack
```

Network routes có thể bao gồm auth realm, object storage/CDN redirects và internal mirrors. Bảo vệ TLS/CA đúng cho mọi endpoint; không tắt verification để né lỗi pull.

### 5.2. Token scope có giới hạn gì?

Một token chỉ có `repository:team/payments:pull` không được phép push theo authorization contract. Tuy nhiên quyền thực tế do registry/issuer enforce, không phải do **tên token** hoặc label `readonly`. Cần test negative: pull đúng repo thành công; pull repo khác hoặc push bị từ chối.

### 5.3. Credential tạm không chữa ACL sai

Short-lived token giảm khoảng thời gian bị lạm dụng, nhưng nếu bất kỳ PR job nào cũng xin được production push token, issuer policy vẫn sai. Kiểm issuer, subject, audience, repo, action, TTL, environment và network conditions.

## 6. Sáu chiều của nguyên tắc least privilege

1. **Identity** — user/robot/node/CI job nào được cấp?
2. **Action** — pull, push, tag-change, delete, admin hay scan artifact?
3. **Resource** — repository, namespace, registry hostname nào?
4. **Environment** — dev/staging/prod, region/cluster nào?
5. **Lifetime** — TTL, renewal, rotation và revoke thế nào?
6. **Exposure** — token ở secret manager/CI/etcd/node memory/logs hay người dùng nào có thể đọc?

Có thể thêm source IP, private network, device trust, OIDC claims và request conditions khi sản phẩm hỗ trợ.

### 6.1. Ma trận permission tham chiếu

| Actor | Pull | Push/tag | Delete/admin |
|---|---|---|---|
| Developer | Approved dev repos | Không mặc định | Không |
| Untrusted PR | Public/allowlisted dependencies | Không release | Không |
| Protected builder | Base images và candidate | Candidate repo cụ thể | Không |
| Scanner/SBOM job | Candidate artifacts cần quét | Chỉ evidence repo nếu cần | Không |
| Release publisher | Approved candidates | Protected release repo | Không mặc định |
| Signer | Image subject/evidence cần ký | Signature artifacts nếu cần | Không |
| Production node | Release repo của workload | **Không** | **Không** |
| Registry admin | Theo nhiệm vụ vận hành | Theo nhiệm vụ vận hành | JIT/MFA/change control |

### 6.2. Pull-only vẫn cần bảo vệ

Private images có thể chứa binary độc quyền, source code, cấu hình, debug symbols hoặc secrets bị nhúng nhầm vào image layers. Pull tất cả repos trong tổ chức vẫn là quyền đọc rộng. Tối thiểu phân tách theo project, môi trường và cluster.

### 6.3. Đừng suy registry path = Kubernetes namespace

`team/payments` ở registry không tự tương ứng namespace `payments` trong Kubernetes. ACL riêng của registry và RBAC riêng của Kubernetes đều phải đúng.

## 7. Tách CI/publisher credential khỏi node pull credential

- **CI builder** thường cần read base images, write candidate artifacts.
- **Scanner** cần read image để tạo SBOM/CVE evidence, không phải admin.
- **Protected publisher** có quyền đưa approved digest lên release channel.
- **Signer** xác thực digest/attestations bằng identity hoặc key riêng.
- **Node/kubelet** chỉ cần read release repository.
- **Runtime app** cần API/cloud identity riêng, không dùng registry push token.

Credential image pull không được “tiện tay” dùng từ CI build secrets. Nếu token pull bị lộ, chỉ nên có khả năng đọc đúng repo, không được có đường ghi thay image production.

### 7.1. ServiceAccount token có thay Docker password được không?

Kubernetes ServiceAccount JWT dành cho audience/issuer cụ thể. Registry chỉ chấp nhận nó khi có integration được thiết kế để verify claims và đổi token thành registry authorization. Không đưa bừa Kubernetes API token vào Docker config rồi mặc định registry xác thực được.

## 8. Image pull trên Kubernetes diễn ra trước app startup

Kubelet trên node phối hợp với CRI/container runtime để pull image private trước khi start container. Credential có thể được cung cấp bởi:

- `imagePullSecrets` tham chiếu trong PodSpec.
- `imagePullSecrets` gắn với ServiceAccount và được default vào Pod khi tạo.
- Kubelet credential provider hoặc node-level registry configuration.
- Cloud-managed registry integration/node identity.
- Anonymous pull nếu repository public.

**Không nhầm:** `imagePullSecrets` không mặc nhiên là Secret volume/env được mount vào app. Nó được sử dụng trong **node image pull path**, còn Pod ServiceAccount API token là cơ chế khác.

### 8.1. Tại sao không thể dùng runtime CSI mount để pull chính image?

Image phải được tải trước khi app process/CSI-mounted runtime filesystem được thiết lập. External secret manager có thể hỗ trợ qua **sync Kubernetes Secret** hoặc node credential provider, nhưng đừng kỳ vọng một app tự chạy rồi cấp credential cho bước pull trước đó.

### 8.2. Image cache và kiểm thử auth

Nếu image đã có trên node, `imagePullPolicy`/cache có thể làm Pod start mà không thực sự kiểm registry auth theo cách bạn nghĩ. Lab kiểm quyền/rotation cần xét trường hợp image chưa cache, đồng thời không gây xáo trộn production nodes.

### 8.3. Pull policy khác security trust

`Always`, `IfNotPresent` và `Never` quyết định khi kubelet resolve/pull image; không thay registry ACL hoặc signature/provenance verification. Deploy bằng digest đã duyệt và kiểm admission riêng.
## 9. `imagePullSecrets`: tên Secret, không phải quyền mới của process

PodSpec có field `imagePullSecrets` để tham chiếu Kubernetes Secrets chứa credentials mà kubelet có thể sử dụng khi tải private container images.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-demo
  namespace: training
spec:
  serviceAccountName: payments-runtime
  imagePullSecrets:
    - name: payments-registry-pull
  containers:
    - name: app
      image: registry.example.invalid/release/payments@sha256:<verified-image-digest>
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
```

Đây là **mẫu học tập**, không apply nguyên xi: digest placeholder không hợp lệ, Pod/ServiceAccount/Secret có thể chưa tồn tại và securityContext phải phù hợp image cùng Pod Security Standard.

### 9.1. Secret phải cùng namespace với Pod

Pod trong namespace `training` chỉ tham chiếu Secret `training/payments-registry-pull` bằng `imagePullSecrets`, không tham chiếu Secret thuộc namespace `production` theo tên namespace đầy đủ.

Nhưng **namespace isolation không giảm quyền của một token đã bị nhân bản**. Nếu cùng credential được copy tới 20 namespaces, lộ một bản sao vẫn làm lộ quyền của token đó trên registry.

### 9.2. Danh sách nhiều Secret

Một Pod có thể kéo app, init container và sidecar images từ nhiều registries; có thể cần nhiều image pull credentials. Mỗi Secret bổ sung cần owner, scope, rotation và risk assessment. Không dùng một secret chứa tất cả production registries chỉ để tránh quản lý.

### 9.3. Không tự tạo volume mount

`imagePullSecrets` không tự làm raw password xuất hiện trong environment/filesystem của app container. Tuy nhiên, người có quyền tạo Pod hoặc sửa Pod template có thể có các đường khai thác gián tiếp qua **Secret volumes**, ServiceAccount usage và Pod creation. Vì vậy bảo vệ PodSpec/admission không kém bảo vệ quyền đọc Secret.

## 10. Docker registry Secret type và cấu trúc dữ liệu

Kubernetes hỗ trợ type `kubernetes.io/dockerconfigjson`, với key `.dockerconfigjson` chứa Docker registry config JSON. Một cấu trúc **giả lập**:

```json
{
  "auths": {
    "registry.example.invalid": {
      "username": "<robot-readonly>",
      "password": "<DO_NOT_USE_A_REAL_PASSWORD>"
    }
  }
}
```

Một Docker config thực cũng có thể có trường `auth` chứa Base64 của `username:password`, credentials khác hoặc cơ chế helper. Kubernetes kiểm type/key và cú pháp JSON ở mức nhất định, **không** kiểm rằng token thật sự read-only, còn hạn hay có thể pull repo.

### 10.1. Base64 không mã hóa

Kubernetes Secret field `data` là các giá trị Base64-encoded trong YAML/JSON. Ai có quyền đọc chúng thường có thể giải mã; không xem `data` là encrypted.

Các lớp bảo vệ cần có:

- TLS giữa clients, API server và etcd theo cấu hình.
- Bật Secrets encryption at rest và quản trị KMS/keys/backups.
- RBAC hạn `get/list/watch` Secrets.
- Audit `get`/`update`/`patch` và Secret lifecycle.
- Namespace-level access constraints và admission.
- Token rotation/revocation tại registry issuer.

### 10.2. `stringData` không an toàn để commit

`stringData` giúp nhập plaintext vào Kubernetes API nhưng không tạo bí mật được mã hóa trong Git hoặc pull request. Không đưa credentials thật vào `stringData`, Helm values, Kustomize patches, CI output hoặc support tickets.

### 10.3. Docker config cá nhân có thể chứa credential rộng

Một file `~/.docker/config.json` sau nhiều lần `docker login` có thể tham chiếu credentials của nhiều registries hoặc dùng OS credential helper. Copy nguyên file này vào Kubernetes Secret có thể vừa thiếu auth kubelet cần, vừa vô tình mang quyền ở các registries không liên quan.

## 11. Tạo pull Secret đúng cách trong môi trường lab

Giả sử secret manager đã provision một file Docker config JSON chỉ có read-only registry credential cho project lab tại `/secure-lab/pull-only-config.json`. File phải được bảo vệ bằng ACL và xóa/rotate theo quy trình.

```bash
# CHỈ chạy trong cluster lab và namespace đã được cấp phép.
# File được tạo trước bằng secret provisioning workflow tin cậy.
kubectl -n training create secret generic payments-registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure-lab/pull-only-config.json
```

Đây là thao tác **ghi Secret**. Không chạy nếu file không tồn tại, credential không được duyệt hoặc namespace không phải lab.

### 11.1. Vì sao hạn chế `--docker-password` trên command line?

Lệnh như `kubectl create secret docker-registry ... --docker-password=<plaintext>` có thể làm credential xuất hiện trong process arguments, shell history, CI command traces hoặc terminal recording. Dùng cơ chế provision an toàn thay vì paste password vào argv.

### 11.2. Xác minh metadata, không xuất data

```bash
kubectl -n training get secret payments-registry-pull \
  -o jsonpath='{.type}{"\n"}'

kubectl -n training get pod payments-demo \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'
```

Không dùng `kubectl get secret -o yaml`, `-o json` để xuất bản báo cáo, hoặc giải mã nội dung `.dockerconfigjson`. Tên Secret, type và Pod reference đủ để kiểm một phần cấu hình; **chưa đủ chứng minh quyền tại registry**.

### 11.3. Không dùng Secret plaintext trong test automation logs

Nếu cần negative test pull credentials, dùng bot/token test tách biệt, hạn repo, TTL ngắn. CI chỉ report `pull allowed / push denied`, không in Authorization header, cookie, token hoặc toàn bộ config JSON.

### 11.4. Xóa Secret khác revoke registry token

Xóa Kubernetes Secret xóa một bản sao API resource; raw token có thể còn ở CI, registry issuer, backup, node credential cache hoặc log nếu đã bị lộ. Revoke/rotate ở issuer và xử lý toàn bộ copies theo lifecycle.

## 12. ServiceAccount và image pull credentials có quan hệ gì?

Kubernetes ServiceAccount đại diện cho identity workload khi truy cập API server và một số integrations. ServiceAccount cũng có field `imagePullSecrets` để cấu hình các Secret references cho Pod dùng ServiceAccount đó.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-runtime
  namespace: training
imagePullSecrets:
  - name: payments-registry-pull
```

### 12.1. Khi nào reference được đưa vào Pod?

Trong cluster chuẩn, ServiceAccount admission thường bổ sung references từ ServiceAccount vào Pod lúc **tạo Pod**, khi Pod không đặt `imagePullSecrets`. Không mặc định việc đổi ServiceAccount sau đó sẽ tự cập nhật mọi Pod hiện hữu.

### 12.2. Pod có field explicit sẽ ra sao?

Nếu PodSpec đã đặt `imagePullSecrets` tường minh, không nên kỳ vọng entries từ ServiceAccount được merge tự động. Kiểm PodSpec sau admission để biết chính xác danh sách được lưu.

### 12.3. Không nên patch `default` ServiceAccount với token chung

Một namespace có nhiều workloads sẽ dùng default SA nếu không chỉ định. Đặt một credential đọc toàn registry ở `default` có thể làm nhiều Pods dùng chung token, tăng blast radius. Tách SA cho workload hoặc trust tier khi cần.

### 12.4. `automountServiceAccountToken: false` không tắt image pulling

Option này điều khiển việc mount Kubernetes API token vào container theo semantics của Pod/ServiceAccount. Nó không tự xóa `imagePullSecrets` và không phải công tắc cấm kubelet dùng registry credential.

### 12.5. SA JWT không mặc nhiên là Docker registry password

ServiceAccount token cần đúng audience/issuer và relying party có support. Chỉ registry integration hoặc credential provider được thiết kế cho mô hình đó mới nên exchange/verify workload identity cho pull. Đừng dùng Kubernetes API token như static Docker password theo cách không có hợp đồng xác thực.

## 13. Kubernetes RBAC: bảo vệ data và quyền tham chiếu Secret

### 13.1. Quan sát Pod không cần `secrets get`

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payments-observer
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

Một observer không cần `get/list/watch secrets` để xem trạng thái Pod. Dù vậy, logs có thể chứa PII/secrets; quyền đọc logs cũng cần giới hạn riêng.

### 13.2. Tách quyền cấp phát và quyền sử dụng

| Actor | Nên được làm gì? | Không mặc định cần |
|---|---|---|
| Secret provisioner | Tạo/rotate pull Secret cụ thể | Cluster admin |
| Service owner | Xác định registry repo/workload cần pull | Read raw Secret |
| Deployment controller | Apply PodSpec/SA references theo policy | Registry push |
| Operator observer | Xem Pod, event, logs đã redaction | Secrets get |
| Node runtime | Dùng credential để pull | Sửa release repo |
| Security auditor | Đọc audit/roles, kiểm policy | Đọc password/token |
| CI publisher | Push release theo protected workflow | Kubernetes pull secrets |

### 13.3. Nguy cơ quan trọng: người có quyền tạo Pod có thể dùng Secret gián tiếp

Người có `create pods` trong namespace có thể thường tạo Pod tham chiếu Secret tên đã biết mà không cần trực tiếp có `get secret`. Với Kubernetes, việc dùng **Secret volume hoặc env** trong Pod do họ tạo có thể khiến Secret data xuất hiện trong process/filesystem của container do họ kiểm soát, trừ khi admission/policy hoặc platform controls ngăn. Đây là đường nghiêm trọng hơn chỉ sử dụng `imagePullSecrets` để node pull.

Vì vậy, không thể chỉ “ẩn Secret bằng RBAC” trong khi cho phép untrusted actor tạo arbitrary Pods với quyền mount Secrets.

### 13.4. Hạn quyền tạo Pod/ServiceAccount

- Chỉ cho deployment controller hoặc trusted developers tạo/sửa workloads production.
- Admission kiểm ServiceAccount được phép dùng và Secret references/mounts theo workload owner.
- Pod Security Standards kiểm privileged, hostPath, host namespaces, capabilities.
- Giới hạn khả năng `exec` vào Pod nhạy cảm và xem logs nhạy cảm.
- Audit `create/patch` Pods, ServiceAccounts, Secrets và RoleBindings.
- Kiểm `impersonate` và quyền tạo SA tokens riêng.
- Rà soát effective permissions do RBAC additive và ClusterRoleBindings.

### 13.5. `resourceNames` không giải quyết mọi trường hợp

RBAC `resourceNames` hữu ích cho một số resource-specific operations, nhưng không thể đơn giản dùng nó để bảo đảm người có quyền tạo Pod không tham chiếu Secret khác. Policy/admission và architecture cần giải quyết trường hợp đó.
## 14. Ánh xạ namespace, cluster và registry repo theo trust tier

Kubernetes Namespace và registry repository là hai phạm vi authorization khác nhau. Cần mapping có chủ đích, không lấy cùng một credential chỉ vì các Pods cùng cluster.

| Workload scope | ServiceAccount | Pull credential | Registry repo |
|---|---|---|---|
| `dev/payments` | `payments-dev` | Read-only dev | `dev/payments` |
| `stage/payments` | `payments-stage` | Read-only staging | `stage/payments` |
| `prod/payments` | `payments-prod` | Read-only production | `release/payments` |
| `prod/orders` | `orders-prod` | Read-only production | `release/orders` |
| `ci/payments` | CI identity riêng | Candidate push | `candidate/payments` |

### 14.1. Một token được nhân bản không tạo ra nhiều boundaries

Nếu cùng token đọc `release/*` được copy sang nhiều namespaces, lộ bất kỳ bản sao nào đều ảnh hưởng tất cả repos trong scope đó. Chia token theo project/environment/cluster nếu registry hỗ trợ.

### 14.2. Cluster và region

Với nhiều clusters/regions, pull identity riêng giúp audit, revoke và incident containment. Nhưng phải có phương án registry/issuer HA; DR không được fallback sang registry admin credential hay unapproved public image.

### 14.3. Tên Secret không chứng minh privilege

`team-payments-readonly` chỉ là tên metadata. Quyền thực tế do registry IAM/ACL quyết định; cần **negative authorization test** với test identity: pull đúng repo pass, pull repo khác và push bị từ chối.

### 14.4. Chính sách đa tenant

Một Kubernetes node có thể chạy Pods từ nhiều namespaces. Nếu node IAM có pull toàn registry, một workload được phép tạo Pods trên node đó có thể lợi dụng **quyền node pull chung** trong phạm vi platform policy. Namespace RBAC và node IAM scope không tương đương; thiết kế taints/node pools và admission khi cần trust isolation cao.

## 15. Đe dọa khi Secret lộ: quyền read và write có hậu quả khác nhau

| Credential bị lộ | Hậu quả có thể |
|---|---|
| Pull một private repo | Lộ image, binary, config và secrets nhúng trong layers |
| Pull mọi private repos | Rò rỉ thông tin từ nhiều teams |
| Push candidate | Upload artifact không đáng tin vào build distribution |
| Push release hoặc retag | Thay content được production resolve từ mutable tag |
| Delete/retention | Xóa release/rollback artifact, gây outage |
| IAM/admin | Tạo token mới, mở quyền, thay policy |

### 15.1. Secret trong image layers

Nếu Dockerfile copy token vào layer rồi xóa ở layer sau, file có thể vẫn tồn tại trong layer blob trước. Pull-only access tới image đó có thể làm lộ token. Dùng build secret mechanisms, kiểm scan layers, rotate exposed credentials.

### 15.2. Đường rò rỉ phổ biến

- Kubernetes API/etcd/backups.
- CI build logs/artifacts và Git histories.
- Docker config cá nhân, developer workstation hoặc kubeconfig không bảo vệ.
- Helm values/templates, deployment manifests chứa `stringData`.
- Debug sessions, support tickets, terminal recordings, shell history.
- Workload Pod được tạo với Secret volume/env reference trong namespace.
- Node/CRI access, credential cache, registry bearer token logs.
- HTTP Authorization header, presigned URLs bị ghi vào trace hoặc proxy logs.

### 15.3. Không đồng nhất “pull dùng Secret” và “raw token bị lộ”

Kubelet có thể sử dụng Secret mà process app không đọc được raw token. Incident response phải xét cả khả năng **lợi dụng credential gián tiếp qua image pulls** và bằng chứng **token thực sự bị trích xuất**; không kết luận đồng nhất.

## 16. Node identity, registry credential providers và cloud IAM integration

Một số managed registries cho phép kubelet/node lấy credential thông qua node IAM identity, kubelet credential provider, cloud integration hoặc cơ chế cấp short-lived token thay vì lưu password tĩnh trong Kubernetes Secret.

### 16.1. Lợi ích tiềm năng

- Giảm static passwords lưu trong etcd.
- Token ngắn hạn, có thể refresh tự động.
- Dễ ràng buộc identity của node pool/cluster.
- Audit issuance và repository actions theo IAM.
- Không phải sao chép cùng secret qua hàng chục namespaces.

### 16.2. Điều kiện an toàn

- Node role **chỉ pull**, không push/delete/admin.
- Scope repositories cần thiết; không mặc định `*`.
- Kiểm node pool có chứa workloads thuộc các trust tiers khác nhau không.
- Bảo vệ node metadata/credential endpoint và không expose cho Pods không cần.
- Đảm bảo refresh/expiry/revocation và provider availability.
- Kiểm logs không chứa raw access token.
- Thử case node mới/cache rỗng, registry failover và credential provider outage.

### 16.3. Node role thường rộng hơn per-Pod scope

Một pull credential provider hoạt động theo node có thể cho phép nhiều Pods trên node hưởng khả năng pull cùng phạm vi. Không suy nó đã tách quyền theo namespace chỉ vì Pods có ServiceAccounts khác. Cần xem phiên bản provider, khả năng truyền Pod/ServiceAccount identity, audience và policies hiện có.

### 16.4. ServiceAccount token dành cho app khác credential của kubelet

Một Pod SA token thường được projected cho app để gọi Kubernetes API theo audience, khi enabled. Kubelet credential provider có thể dùng identity/token exchange theo cơ chế khác tùy phiên bản. Không dùng app token làm registry credential nếu chưa có integration thẩm định issuer/audience/claims.

## 17. Static robot token, short-lived token và OIDC federation

| Loại credential | Ưu điểm | Rủi ro / trade-off |
|---|---|---|
| Long-lived robot password | Đơn giản, tương thích rộng | Exposure dài, xoay vòng thủ công, hay bị sao chép |
| Repo-scoped robot access token | Hạn action/resource, có thể có expiry | Vẫn cần bảo vệ nơi provision/store |
| Short-lived token exchange | Giảm thời gian token bị lạm dụng | Issuer policy và renewal phải đúng |
| OIDC federated workload identity | Không lưu shared password tĩnh nếu integration hỗ trợ | Audience, subject, branch, issuer, token broker cần bảo vệ |
| Kubelet node credential provider | Tự động cấp/refresh pull auth | IAM scope theo node/provider và HA |
| Anonymous registry pull | Không phải quản lý credential | Không bảo vệ confidentiality, phải kiểm image trust |
| Internal mirror | Có thể hạn upstream network/dependency | Mirror source, cache permissions và identity riêng |

### 17.1. Chọn theo threat model, không theo trào lưu

Nếu provider hỗ trợ dynamic pull token với scope đúng và vận hành tốt, thường đáng ưu tiên. Nếu chỉ có robot token, cấu hình repo read-only, TTL nhỏ hợp lý, owner, rotation và hạn phân phối. Một federation sai policy cho phép mọi PR nhận release token có thể nguy hiểm hơn một robot token giới hạn nghiêm.

### 17.2. Identity trust phải được ràng buộc

OIDC không tự an toàn: kiểm issuer, audience, subject, workflow identity, branch protection, cluster workload identity, token expiry và role mapping. Chỉ protected builder/publisher mới được push release theo policies; app runtime không nhận quyền đó.

### 17.3. Không mở admin khi pull fail

Một lỗi `401`, `403`, `manifest unknown` hoặc `TLS handshake` cần chẩn đoán đúng nguyên nhân. Đổi sang registry admin token để Pod “chạy được” làm mất separation of duties.

## 18. Least privilege cho imagePullSecrets không thay image verification

Node được pull một image chưa chắc image đó được duyệt. Các lớp supply-chain cần giữ:

1. Registry/repository allowlist.
2. Exact image digest pinning.
3. Image signature + allowed signer identity.
4. Provenance: protected source/builder/workflow.
5. SBOM, vulnerability scanning, VEX và exceptions có hạn.
6. Kubernetes admission/GitOps policy.
7. Runtime non-root/capabilities/seccomp/LSM/NetworkPolicy.
8. Runtime inventory kiểm image digest đang chạy.

Chữ ký hợp lệ không có nghĩa image đã hết CVE. Token chỉ pull không chứng minh nhà phát hành tin cậy. **Registry authorization** và **artifact authenticity** là hai câu hỏi riêng.

## 19. Bảo vệ credential tại developer workstation và Docker CLI

Docker CLI có thể lưu registry auth trong credential helper, OS keychain hoặc config tùy nền tảng. Không coi file `~/.docker/config.json` luôn an toàn; nó có thể chứa `auth` được Base64 encoding chứ không encrypted.

### 19.1. Không truyền password trên argv

Một mẫu command dùng `--password-stdin`, với credential được secret manager cung cấp vào file/FD an toàn:

```bash
# Registry host là placeholder.
# File /secure-runtime/registry-token có ACL chặt và lifecycle ngắn.
docker login registry.example.invalid \
  --username "$ROBOT_USER" \
  --password-stdin < /secure-runtime/registry-token
```

Đây là ví dụ cho môi trường được cấp quyền. `ROBOT_USER` và file không tồn tại mặc định. Không ghi token vào Git, terminal transcript, CI output, tracing hoặc command arguments.

### 19.2. `docker logout` không revoke server token

Logout thường xóa local credential entry, không bảo đảm token đã lộ bị thu hồi tại registry issuer. Nếu credential nghi bị compromise, revoke/rotate tại hệ cấp token rồi kiểm nhật ký truy cập và các bản sao khác.

### 19.3. Không dùng Docker config của cá nhân làm pull Secret

Một developer có thể đã login vào nhiều registries hoặc có quyền push. Kubernetes chỉ nên nhận credential chuyên biệt cho read-only pull repository cần thiết, được provision qua quy trình không đưa raw value vào chat/Git.

### 19.4. Certificate private CA

Kubelet/CRI phải trust CA của registry/token realm/mirror theo cấu hình node; trust store trên laptop của developer không tự áp dụng cho containerd. Đừng chuyển sang `insecure-registries`/HTTP để sửa CA production.

## 20. Vòng đời credential: issuance, deploy, rotate, revoke, verify

Một credential cần có **owner** và vòng đời thay vì sống vô thời hạn.

```mermaid
flowchart LR
    Policy["Define identity, repo, action and TTL"]
    Issue["Issue token via approved IAM/registry"]
    Store["Store in secret manager / approved Secret"]
    Deploy["Reference from SA/Pod or node provider"]
    Observe["Audit use and expiry"]
    Rotate["Rotate without outage"]
    Revoke["Revoke old token at issuer"]
    Verify["Verify authorized pull and denied push"]
    Policy --> Issue --> Store --> Deploy --> Observe --> Rotate --> Revoke --> Verify
```

### 20.1. Cấp phát

Ghi registry, repositories, allowed actions, environment, token issuer, owner, issuance/expiry time, secret store và revocation method. Không đưa raw token vào change ticket.

### 20.2. Phân phối

Đưa credential tới đúng namespace hoặc provider. Hạn người/automation có thể sửa Secret, SA hoặc PodSpec. Secret sync controller cần RBAC nhỏ nhất, không nhất thiết cluster-admin.

### 20.3. Xoay vòng có kiểm chứng

Đối với static token:

1. Tạo token mới có scope nhỏ tương đương hoặc chặt hơn.
2. Cập nhật Kubernetes Secret/provider qua workflow an toàn.
3. Kiểm Pod references, pull từ image chưa cache/new node và registry logs.
4. Xác nhận rollout/scale-out không bị block.
5. Revoke token cũ ở issuer.
6. Xác minh old token không còn pull/push trong sandbox và token mới không được push.
7. Audit các bản sao, hết hạn và cleanup.

**Không** revoke credential cũ trước khi confirm token mới hoạt động nếu việc đó sẽ gây outage ngoài kế hoạch; trong compromise nghiêm trọng có thể cần thu hồi ngay và dùng emergency registry path đã thiết kế.

### 20.4. Một Pod đang chạy không chứng minh token còn tốt

Pods có image đã cache vẫn chạy bình thường ngay cả khi registry credential hết hạn. Kiểm bằng planned scale-out/new node và đừng phụ thuộc duy nhất vào sức khỏe Pods hiện hữu.

### 20.5. Rotation không buộc Pod hiện tại re-pull

Cập nhật Secret không tự khiến mọi running Pod restart/pull image. Quan sát rollout/restart/new Pods và kiểm dữ liệu actual, tránh thông báo hoàn tất chỉ vì Secret resource version thay đổi.

## 21. Phân phối Secrets giữa nhiều namespaces và clusters

### 21.1. Sao chép Secret thủ công có nguy cơ gì?

- Dễ copy cả push token thay vì pull-only.
- Không biết mỗi bản sao đang ở namespace nào.
- Một namespace dev giữ token production.
- Rotation bỏ sót bản sao và để old credentials sống lâu.
- Secrets xuất hiện ở Git, support tickets hoặc CLI output.
- Khó xác định owner và audit nguồn provisioning.

### 21.2. Mô hình quản trị tập trung

Có thể dùng external secret manager + secret sync controller/Operator để tạo Kubernetes Secrets theo namespace có policy. Nhưng controller có quyền đọc upstream secrets và ghi vào cluster, nên phải có IAM/RBAC chặt, reconciliation logs và kiểm namespace/resource mapping.

### 21.3. CSI Secret Store không tự giúp kubelet pull image

Mount secrets vào app qua CSI xảy ra ở runtime volume lifecycle, không tự cấp credentials cho image pull bước trước. Nếu muốn dùng external secrets cho imagePullSecrets, phải **đồng bộ thành Kubernetes Secret** hoặc dùng node credential provider được kubelet hỗ trợ. Test thứ tự/lifecycle và trường hợp sync service outage.

### 21.4. Namespace deletion

Xóa namespace có thể xóa các Secrets bên trong cluster, nhưng không revoke credential tại registry issuer hoặc xóa secrets ở central manager. Reconcile orphan identities và thu hồi tokens thuộc workload đã decommission.

## 22. Multi-registry, mirrors và credential matching

Một Pod có thể chứa init/app/sidecar images khác registries. Docker auth config có thể có nhiều `auths` entries; kubelet/CRI cần match credential với image registry theo cú pháp/implementation.

### 22.1. Sai hostname hoặc URL

`registry.example.invalid`, `registry.example.invalid:5000` và một mirror hostname có thể được xử lý khác nhau. Nếu credentials được lưu dưới key không match image reference, pull có thể bị 401/403 dù token còn hợp lệ. Kiểm config của đúng kubelet/runtime/provider.

### 22.2. Token của mirror khác upstream

Node có thể pull qua approved internal mirror. Mirror access control, storage auth, token realm và upstream replication identity là những vai trò tách biệt. Không đưa upstream admin credential cho mọi node chỉ vì có mirror.

### 22.3. CDN/redirect là đường mạng chứ không là permission mới

Registry có thể redirect blob download tới signed storage URL. Registry phải chỉ cấp quyền đọc blobs tương ứng cho caller, TLS và TTL/URL handling đúng. Bảo vệ query parameters có signatures trong logs/tracing.

### 22.4. Digest và multi-platform

Tag có thể resolve tới OCI index, kubelet chọn child manifest theo architecture. Credentials chỉ cho node đọc artifact; nếu policy yêu cầu image verification, phải xác minh index/child scan/signature coverage riêng. Không coi one-platform scan đủ cho mọi nodes.

## 23. CI/CD secrets không được tái sử dụng thành imagePullSecrets

CI build và production node có trust boundaries khác nhau.

### 23.1. CI protected publisher

Release publisher có thể push images và artifacts/attestations sau approvals. Token phải được giữ trong protected workflow, không available với untrusted PR/fork jobs hoặc build scripts tùy ý.

### 23.2. Node puller

Node chỉ cần lấy approved images; không được tạo release tag. Từ bỏ tiện ích “reuse CI credential” để tránh lộ push rights khi Pod/namespace bị compromise.

### 23.3. Build cache khác release repository

Build cache import/export trong registry có write/read scopes riêng. Một untrusted cache producer có thể ảnh hưởng build pipeline nếu cache được dùng không đúng trust. Không cấp cache-write token vào production runtime.

### 23.4. Scanner và signing token

Scanner nên đọc artifact và phát hành scan attestation qua role riêng; signer có key/identity và trust policy riêng. Một token có `push` image không tự có quyền ký image; ngược lại, “signed” không bảo đảm image đã được review/CVE-free.

## 24. ImagePullSecrets cho ephemeral/debug images và init containers

Trước khi Pod start, runtime có thể phải pull images của init containers, sidecars và app. Mỗi image private cần credential phù hợp theo Pod/node policy.

### 24.1. Debug không được mở rộng credential scope

Đưa debug image từ private tooling registry vào production namespace có thể khiến operator muốn thêm token đọc toàn tooling registry. Ưu tiên approved debug images được ký/pin digest, token read-only scope riêng và approval cho ephemeral container quyền cao.

### 24.2. Không coi imagePullSecrets là secret cho runtime debugger

Debug container được thêm vào Pod không tự đọc raw pull token chỉ vì kubelet dùng nó để tải debug image. Nhưng debug image có thể tiếp cận Pod process/network/volumes tùy cấu hình, từ đó ảnh hưởng **secrets khác**. Kiểm RBAC `pods/ephemeralcontainers`, image allowlist, privileged mode và filesystem mounts.

### 24.3. Nên có sẵn debug artifact trong DR

Nếu registry/token issuer outage, node mới có thể không pull được debug image. DR plan cần approved mirror/credential provider, không dùng wildcard admin token hoặc tải image không rõ nguồn.
## 25. Admission policy và GitOps: kiểm soát nơi pull, không chỉ ai pull

Registry read-only credential hạn hành động tại registry, nhưng người có quyền sửa PodSpec vẫn có thể chọn image từ repo mà token cho phép. Một production release cần policy song song:

- Allowed registry host/repositories theo namespace/service.
- Image reference phải được pin digest hoặc được resolve/mutate có kiểm soát.
- Signature/provenance signer policy cho release artifact.
- Chỉ approved ServiceAccounts/`imagePullSecrets` references.
- Chặn production Pods gắn secret dành cho CI/publisher.
- Hạn `secrets` volume/env mounts theo Pod/service owner nếu cần data isolation.
- Hạn tạo Pod/Deployment, cho phép GitOps controller trusted apply.
- Pod Security Standards và runtime policies.

### 25.1. Mẫu policy intent (không phải YAML chạy trực tiếp)

```yaml
# PSEUDOCODE: chuyển thành policy thực cho engine được chọn.
production_image_pull_policy:
  allowed_registries:
    - registry.example.invalid
  allowed_repositories:
    - release/payments
  require_digest_pinning: true
  require_signature_verification: true
  allowed_pull_secret_names:
    - payments-registry-pull
  allowed_service_accounts:
    - payments-runtime
  deny_ci_publisher_credentials: true
  deny_unapproved_secret_volume_references: true
  deny_insecure_registry_transport: true
  audit_policy_version: true
```

Cấu hình trên diễn tả yêu cầu, không phải policy schema Kubernetes/OPA/Kyverno nào được xác thực. Tính khả thi của matching registry repo, Docker auth scope và Secret reference phụ thuộc engine/controller; không giả định mọi engine biết đọc raw registry ACL một cách an toàn.

### 25.2. Policy cho Pod creation không thay hạn secret read

Dù PodSpec chỉ cho image source đã duyệt, untrusted actor có `get secrets` hoặc có quyền sửa Secret vẫn có thể lấy raw token. Ngược lại, RBAC khóa `get secrets` chưa chặn được arbitrary Pod mounts nếu actor được tạo Pod. Cần bảo vệ cả **data path** và **execution/control-plane path**.

### 25.3. Digest pinning giảm tag race, không thay repository ACL

Image signed/approved vẫn phải được pull qua repo được phép. Kubelet có thể pull theo digest từ registry private; token nên cấp pull, không cấp publisher push. Nếu registry mirror/copy làm digest đổi do transform, phải verify source/destination identities và attestation mapping.

### 25.4. GitOps drift

Nếu ServiceAccount hoặc `imagePullSecrets` được sửa thủ công để dùng admin token, GitOps controller và security monitor nên phát hiện drift. Phải bảo vệ quyền write của GitOps repo, controller identity và audit API mutations, không chỉ kiểm YAML trong Git.

## 26. Kết hợp Linux/Pod Security để giảm rủi ro khi pull credential bị lạm dụng

### 26.1. Vì sao runtime restriction vẫn cần?

Người có quyền tạo Pod và mount Secret có thể chạy process để lấy raw credential. Nếu Pod còn privileged, hostPath, runtime socket hoặc cloud metadata access, phạm vi ảnh hưởng còn rộng hơn.

Các kiểm soát hữu ích:

- Pod Security Restricted/Baseline theo workload.
- `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop capabilities.
- `readOnlyRootFilesystem` khi app hỗ trợ.
- Seccomp RuntimeDefault, AppArmor/SELinux theo node support.
- Không mount Docker/containerd socket vào Pods.
- Giới hạn ServiceAccount API permissions và token automount.
- NetworkPolicy/egress, metadata endpoint protection.
- Admission hạn Secret volumes/env, service account usage và workload image policy.

### 26.2. Không nhầm Secret read protection và runtime protection

Một process app có Secret volume được mount có thể đọc secret nếu filesystem permissions cho phép dù user non-root. `readOnlyRootFilesystem` chỉ ngăn một số đường ghi, **không ngăn đọc Secret**. Giới hạn quyền mount Secret ngay từ Pod spec và phân tách workload identity.

### 26.3. Debug/exec có thể gây leak dù imagePullSecrets không tự mount

Người được exec vào một Pod có thể đọc **các runtime Secrets khác**, ServiceAccount tokens, config hoặc data. Không cấp `pods/exec` rộng để giải quyết vấn đề pull image. Use read-only events/logs and registry audit first.

## 27. Audit: kết nối actor với credential, repository và Pod

Một access control có thể được coi vận hành tốt khi trả lời được:

- Token nào đã được cấp/rotate/revoke, vào lúc nào, do ai?
- Subject/role nào dùng token để pull/push repository nào?
- Kubernetes Secret nào chứa credential reference, nằm trong namespace nào?
- ServiceAccount/Pod nào tham chiếu Secret?
- Node nào thực hiện pull, tới image digest nào?
- Có token dùng ngoài node/cluster expected hoặc ngoài giờ?
- Có tag updates, unexpected push hoặc delete events?
- Có change/ticket cho sửa Secret, SA, RBAC hoặc PodSpec?

### 27.1. Ma trận audit sources

| Nguồn | Evidence hữu ích |
|---|---|
| Registry API | Auth success/denied, actor, repo, operation, tag/digest |
| Token service/IAM | Issuance, issuer, subject, audience, scopes, expiry/revoke |
| Kubernetes API audit | Secret create/update/get/delete, SA/Pod changes, RBAC bindings |
| Kubelet/CRI events | Pull attempts, auth errors, image digest, node |
| Admission/GitOps logs | Image source, Secret references, policy allow/deny |
| CI/CD logs | Build/publish job ID, protected workflow, release digest |
| Node/host telemetry | Runtime socket access, suspicious processes, credential store |
| Network flow/DNS | Registry, token realm, blob storage/CDN endpoints |

### 27.2. Không log raw token

Không ghi Authorization header, Basic auth password, Docker `auth` value, Secret `data` field hoặc signed blob URLs vào audit SIEM. Nếu cần correlation, dùng token ID/key ID hoặc identifier do issuer cấp, không lưu hash token theo cách có thể khôi phục/đoán credential.

### 27.3. Kubernetes events không phải forensic records hoàn chỉnh

`kubectl describe pod` có thể cho thấy `Failed to pull image`/`ImagePullBackOff` và reason. Events có retention, aggregation và nội dung khác nhau theo cluster; không coi chúng là bằng chứng đầy đủ về token value, request headers hoặc toàn bộ auth history.

## 28. Phát hiện credential abuse và cấu hình sai

| Signal | Ý nghĩa có thể | Hành động |
|---|---|---|
| Node pull token xuất hiện trong push request | Scope sai/lộ token | Alert critical, revoke, inspect tag history |
| Pull nhiều private repos ngoài baseline | Token bị reuse hoặc access sai | Kiểm node/role, reduce repo scope |
| Token từ dev environment truy cập release repo | Boundary violation | Block IAM, investigate copies |
| `secrets get/list` bất thường | Có thể đọc raw credentials | Audit user/Pod creation |
| Secret `.dockerconfigjson` thay đổi ngoài change window | Tampering/rotation sai | Xác minh issuer và approver |
| Default SA mới nhận shared pull secret | Token spread tới nhiều Pods | Review mappings, cleanup |
| New RoleBinding cấp `secrets get` rộng | Escalation hoặc mistake | Revoke/review effective permissions |
| Registry 401/403 tăng sau rotation | Credential expired/incorrect scope | Kiểm issuer/config, no admin workaround |
| New node `ImagePullBackOff` nhưng old Pods khỏe | Cache che auth outage | Test provider/registry path |
| Pull secret chứa nhiều `auths` hosts | Excess exposure | Split credentials by registry |
| Unapproved public registry image | Supply-chain bypass | Admission deny, check image signer/digest |
| CA verification disabled | Transport trust loss | Restore TLS trust, remove insecure bypass |

### 28.1. Alert cần chứa gì?

Actor/token identifier (không phải token value), operation, registry/repo, cluster/namespace, expected baseline, timestamp, Pod UID/digest và dashboard link. Không gửi full Kubernetes Secret hoặc private Docker config vào chat notifications.

### 28.2. Tách lỗi availability và security

Nhiều 401 có thể do token expired; một 401 đơn lẻ chưa chứng minh intrusion. Một successful push bằng pull-only robot role thì bất thường rõ. Correlate issuer logs, registry ACL và Kubernetes admission trước khi kết luận.

## 29. Troubleshooting: ErrImagePull và ImagePullBackOff không phải lúc nào do thiếu Secret

Lỗi pull có nhiều lớp nguyên nhân:

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra an toàn |
|---|---|---|
| `401 Unauthorized` | Chưa auth, credential sai/hết hạn, token audience | Bearer challenge, token issuer logs |
| `403 Forbidden` | Repo pull scope không đủ hoặc policy deny | IAM/ACL role và repo/action |
| `manifest unknown` | Tag/digest không có hoặc sai repository | Exact image reference và registry metadata |
| `no basic auth credentials` | Không match Docker auth host hoặc thiếu credential | Secret type/reference/key, node provider |
| `ErrImagePull` | Giai đoạn pull lỗi | Pod events và node logs |
| `ImagePullBackOff` | Kubelet retry sau pull failure | Root cause từ events, không chỉ backoff |
| `x509 unknown authority` | CA/trust store sai | Node/containerd/kubelet, auth realm, mirror CA |
| `x509 hostname mismatch` | DNS/cert SAN sai | Hostname/cert chain; không tắt verify |
| `connection refused/timeout` | Network/proxy/firewall/registry outage | DNS, egress, token realm, storage redirect |
| `429` | Registry rate limit/quota | Throttle/cache/quota; avoid token sharing |
| `blob unknown` | Storage/replication/GC inconsistency | Registry backend health, manifest→blob refs |
| Old Pods run, new node fails | Cache, token expiry/provider outage | Test authorized cold pull |
| Only ARM64 nodes fail | Missing platform manifest or different auth path | Inspect OCI index/platform and child |
| Pull from mirror fails | Mirror auth/source/host matching | Node mirror config and registry logs |

### 29.1. Thứ tự chẩn đoán có kỷ luật

1. Xác định Pod/namespace/container/image reference/host.
2. Đọc Pod events và failure status, không in Secret.
3. Xác định source credential: Pod Secret, SA default, node provider, anonymous.
4. Kiểm Secret tồn tại đúng namespace/type/reference, không dump `data`.
5. Kiểm registry authentication/token audience/TTL và **repo pull scope**.
6. Kiểm TLS/CA cho registry, auth realm, mirrors và storage redirect.
7. Kiểm image tag/digest thực tồn tại và platform có manifest.
8. Kiểm network, rate limits, backend availability, cache/node.
9. Sửa lớp bị lỗi; xác minh bằng controlled cold pull và push-denied test.
10. Ghi owner, action, affected clusters/Pods và follow-up.

### 29.2. Vì sao không chọn “insecure registry”?

Tắt TLS hoặc certificate verification làm mất server authentication và có thể lộ credentials/content trên đường truyền. Sửa CA trust/certificate chain, proxy và endpoint allowlist đúng nơi kubelet/CRI thực chạy.

### 29.3. Vì sao không dùng registry admin token để chữa 403?

403 có thể do repo policy đúng đang chặn caller. Cấp admin làm bỏ qua least privilege, tăng hậu quả credential leak. Chẩn đoán repo/action cần cho image, tạo đúng pull-only identity.

## 30. Runbook khi registry credential bị nghi compromise

### 30.1. Phân loại

Ghi token ID, issuer, subject, role/action scopes, repository list, TTL, nơi lưu/copies và dấu hiệu exposure. Không paste token value vào ticket.

### 30.2. Containment

1. Ngăn issuance mới từ compromised identity nếu phù hợp.
2. Revoke/disable token ở registry issuer, ưu tiên token có push/admin scope.
3. Bảo vệ release tags/digests/permissions khi có nghi vấn push tampering.
4. Tạm hạn unknown pull requests/exfiltration theo sự cố.
5. Kiểm cluster/new Pod readiness; chuẩn bị replacement pull credentials.
6. Preserve audit logs, CI traces, Secret metadata, Pod specs, registry events.
7. Cô lập compromised runner/Pod/node nếu có dấu hiệu thực thi ngoài ý muốn.

### 30.3. Điều tra

- Token đã được dùng từ IP/node/CI job nào?
- Có pull repositories ngoài baseline?
- Có push, tag update hoặc delete nào xảy ra?
- Images nào có thể đã bị lộ; có secrets trong image layers không?
- Secret được copy qua namespaces, Git, backup hoặc developer laptops?
- Có Pods nào được tạo để mount Secret qua env/volume?
- Có runtime node access/metadata credential exposure?
- Signed release/provenance có bị ảnh hưởng bởi publisher key không?

### 30.4. Recovery

- Cấp identity pull-only mới theo least privilege.
- Cập nhật Secrets/credential providers ở affected namespaces/clusters.
- Kiểm cold pull, test push-denied, node scale-out và DR path.
- Revoke old tokens nếu chưa; verify không còn dùng được.
- Rebuild/republish suspect artifacts nếu integrity bị ảnh hưởng.
- Rotate exposed secrets nhúng trong images và deploy patched digests.
- Cập nhật RBAC/admission/CI controls, audit alerts và postmortem.

### 30.5. Restart Pod không phải bước thu hồi token

Restart không revoke registry token tại issuer; nó cũng không xóa copies ở logs/backups/CI. Ngược lại, revoke token trước khi chuẩn bị replacement có thể làm new nodes fail pull. Điều phối recovery theo severity và availability plan.

## 31. Case study A — Dùng nhầm release publisher token làm pull Secret

**Bối cảnh:** Release bot được quyền push/tag-update trong `release/payments`. Token được sao vào `prod/payments-pull` để chữa lỗi `ImagePullBackOff`.

**Điểm đứt:** Quyền ứng dụng cần `pull` nhưng được cấp `push`/retag.

**Rủi ro:** Nếu token bị đọc từ Secret volume khác, CI logs hoặc developer machine, attacker có thể thay tag release mà production mới sẽ kéo. Admission dùng mutable tag có thể không thấy mismatch.

**Khắc phục:**

1. Kiểm scope thực của token; lập tức thay bằng pull-only read repo cụ thể.
2. Revoke publisher token cũ tại issuer và cấp publisher credential mới chỉ cho protected workflow.
3. Kiểm tag history/digests, signs/provenance, audit push events.
4. Kiểm PodSpec/ServiceAccount references và imageIDs đang chạy.
5. Tách publisher identity khỏi kubelet/node identity.
6. Test pull allowed / push denied bằng token test, không ghi token.
7. Bật alerts nếu node-role thực hiện push hoặc thay tag.

**Bài học:** Phạm vi lỗi không chỉ Kubernetes Secret; source-of-truth IAM và release policy phải được sửa.

## 32. Case study B — Cùng robot pull token cho tất cả namespaces

**Bối cảnh:** Một robot token `org-readall` được đồng bộ vào 40 namespaces để tránh tạo nhiều tài khoản.

**Điểm đứt:** Namespace isolation không phân tách registry authorization; lộ một bản sao có thể đọc tất cả private image repos.

**Khắc phục:** Chia token theo project/trust tier, chọn token expiration/issuer lifecycle phù hợp, dùng central secret sync với namespace mapping, audit tất cả copies và rotate old shared token. Đảm bảo Pod creation policy chặn arbitrary secret volumes/mounts.

**Bài học:** “Chỉ đọc” không có nghĩa vô hại nếu tài sản private image chứa thông tin nhạy cảm.

## 33. Case study C — Static token hết hạn trong lúc cluster scale-out

**Bối cảnh:** Pods hiện có khỏe; node autoscaler tạo nodes mới sau registry token expiry. New Pods gặp `ErrImagePull`.

**Điểm đứt:** Cached images làm mất cảnh báo sớm; rotation không được thử cold pull và chưa có issuer failover.

**Khắc phục:**

- Dùng short-lived credentials với renewal tự động hoặc planned rotation trước expiry.
- Monitor issuer errors và token expiry timestamps.
- Test new node/image not cached theo kịch bản được phê duyệt.
- Chuẩn bị approved DR registry/mirror có credentials read-only.
- Không sử dụng anonymous/untrusted registry hoặc admin token làm workaround.

**Bài học:** Least privilege cần đi cùng reliability và lifecycle automation.

## 34. Case study D — Quyền tạo Pod cho phép đọc Secret gián tiếp

**Bối cảnh:** Một nhóm được quyền tạo Pods trong namespace shared; họ không được `get secrets`. Namespace chứa registry pull Secret.

**Điểm đứt:** Nếu policy cho phép arbitrary Secret volumes/env refs, họ có thể tạo Pod do họ điều khiển để mount Secret đó vào filesystem, tùy API/admission/permissions.

**Khắc phục:**

- Giảm quyền tạo Pod/Deployment theo workload owners.
- Dùng dedicated namespaces/ServiceAccounts.
- Admission kiểm Secret references cho volumes/env và allowed SA.
- Không đặt high-privilege registry token trong namespace đa tenant.
- Giới hạn Pod Security/host mounts/egress.
- Audit Pod create/Secret read/credential usage.
- Revoke/rotate token nếu nghi đã bị lấy.

**Bài học:** RBAC từ chối `get secrets` không ngăn mọi cách sử dụng Secret gián tiếp.

## 35. Case study E — Registry mirror và sai credential host mapping

**Bối cảnh:** Node dùng image reference của approved upstream nhưng container runtime chuyển pull qua internal mirror. Secret chứa auth cho upstream host; mirror yêu cầu identity riêng.

**Triệu chứng:** `401`/`403` hoặc pull timeout chỉ trên vài node pools.

**Cách điều tra:**

1. Kiểm image reference, registry mirror configuration và request route thực.
2. Xác định token realm/host được runtime tiếp cận.
3. Kiểm Docker config auth hostname matching và credential provider mapping.
4. Kiểm TLS CA cho mirror, token service và blob storage.
5. Kiểm mirror có repo pull-only policy và source allowlist.
6. Không đưa upstream admin token cho node hoặc tắt TLS.
7. Verify image digest và signer khi pull qua mirror.

**Bài học:** Registry auth, DNS/endpoint routing và image trust cần được kiểm độc lập.
## 36. Lab A — Thiết kế ma trận quyền registry cho một dịch vụ

> **Loại lab:** mô phỏng trên giấy hoặc trong policy sandbox, không cần real credentials.

**Dữ liệu đề bài:**

```text
Registries:
  registry.example.invalid/candidate/payments
  registry.example.invalid/release/payments
  registry.example.invalid/release/orders
Actors:
  untrusted-pr, protected-builder, scanner,
  release-publisher, payments-node, orders-node, registry-admin
Actions:
  pull, push, tag-update, delete, manage-IAM
```

### 36.1. Nhiệm vụ

1. Tạo bảng actor → repo → action.
2. Chọn identity nào được pull base images.
3. Chọn identity nào được upload candidate.
4. Chọn identity được thay tag release và quy trình approve.
5. Hạn quyền của `payments-node` ở `release/payments`.
6. Bảo đảm `orders-node` không pull được private payments repo nếu không có yêu cầu.
7. Chỉ định owner, TTL, issuer và rotation cho từng identity.
8. Đặt alert nếu node token có push request.

### 36.2. Đáp án mẫu

| Actor | Candidate/payments | Release/payments | Release/orders |
|---|---|---|---|
| Untrusted PR | Không push; chỉ đọc nguồn approved khi cần | Không | Không |
| Protected builder | Push candidate, đọc cần thiết | Không push | Không |
| Scanner | Pull candidate | Không push | Không |
| Release publisher | Pull approved candidate | Push/tag theo gate | Không |
| Payments node | Không cần | Pull only | Không |
| Orders node | Không cần | Không | Pull only |
| Registry admin | Operations có phê duyệt riêng | Operations có phê duyệt riêng | Operations có phê duyệt riêng |

**Tiêu chí đạt:** node credential không có write/admin; CI untrusted không có production secrets; permissions theo repo và environment; có owner/TTL và negative tests.

### 36.3. Câu hỏi nâng cao

Registry chỉ hỗ trợ quyền push gộp tag-update. Làm thế nào tách publisher role? **Đáp án:** dùng candidate/release repos và protected promotion pipeline, giới hạn IAM cho release repo và admission policy; không cấp push production cho build job.

## 37. Lab B — Quan sát Pod, ServiceAccount và pull Secret mà không đọc data

> **Môi trường:** Kubernetes training namespace; read-only access. Không dump YAML/JSON Secret data.

```bash
# Xem Pod và ServiceAccount references; không in Secret values.
kubectl -n training get pods -o wide
kubectl -n training get serviceaccounts

kubectl -n training get sa payments-runtime \
  -o jsonpath='{.imagePullSecrets[*].name}{"\n"}'

kubectl -n training get pod payments-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}'

kubectl -n training get secret payments-registry-pull \
  -o jsonpath='{.type}{"\n"}'
```

**Lưu ý:** commands giả định resources tồn tại; lỗi NotFound là bình thường nếu lab chưa được setup.

### 37.1. Nhiệm vụ

- Xác định image pull credential reference từ Pod hay ServiceAccount.
- Kiểm tra PodSpec thực có references mong đợi sau admission.
- Tìm Secret type (không đọc `data`).
- Xác định app có được mount Kubernetes API token hay không từ Pod config, nhưng **không hiển thị token**.
- Giải thích vì sao type/reference đúng chưa chứng minh registry ACL read-only.
- Nếu SA được patch sau khi Pod tạo, dự đoán Pod cũ có thay references không.

### 37.2. Đáp án

References có thể được default khi tạo Pod. Kiểm PodSpec đang lưu thay vì chỉ xem ServiceAccount hiện tại. Token scope phải được xác minh ở registry issuer/authorization tests. Secret type không nói gì về quyền thật.

### 37.3. Điều không được làm

Không chạy `kubectl get secret payments-registry-pull -o yaml` để đưa lên chat; không copy Kubernetes API token, registry token hoặc Docker config JSON vào báo cáo học tập.

## 38. Lab C — Kiểm RBAC và tìm đường đọc Secret gián tiếp

> **Môi trường:** read-only authorization queries trong namespace training, không impersonate nếu chưa được cấp phép.

```bash
kubectl auth can-i get secrets -n training
kubectl auth can-i list secrets -n training
kubectl auth can-i create pods -n training
kubectl auth can-i patch serviceaccounts -n training
kubectl auth can-i patch deployments.apps -n training
kubectl auth can-i create pods/exec -n training
kubectl auth can-i get pods/log -n training
```

### 38.1. Nhiệm vụ

1. Xác định quyền nào có thể trực tiếp trả Secret data.
2. Xác định quyền nào có thể tạo Pod tham chiếu Secret volume/env.
3. Chỉ ra tại sao `get secrets=no` nhưng `create pods=yes` vẫn cần review.
4. Kiểm quyền patch SA có thể mở rộng credential references ra nhiều Pods hay không.
5. Chỉ ra vai trò của admission policy và Pod Security.
6. Xác định nên alert sự kiện nào trong Kubernetes API audit.

### 38.2. Đáp án

`get/list/watch secrets` là đường trực tiếp tới data. `create pods` có thể cho phép sử dụng Secret volume/env cùng namespace theo platform policies, vì vậy không tự động tương đương “không thể đọc secret”. `patch deployments` có thể đưa image/command do actor chọn vào Pod. Admission phải hạn Secret usage, SA choice và workload security; audit cả direct/indirect paths.

### 38.3. Kiểm impersonation (chỉ quản trị viên)

```bash
# Chỉ chạy khi đã được cấp quyền impersonate và trong cluster lab.
kubectl auth can-i get secrets \
  -n training --as=trainee@example.invalid
```

Impersonation là permission nhạy cảm, không cấp cho user thường chỉ để thực hành.

## 39. Lab D — Tạo Secret từ file và kiểm rotation metadata trong sandbox

> **Môi trường:** Kubernetes namespace training đã được cấp quyền và robot token test không dùng production. Lab này có thao tác ghi; có thể làm theo cách mô phỏng nếu không có cluster lab.

### 39.1. Chuẩn bị

- Registry test chứa một image private, với approved digest.
- Pull-only robot token cho đúng repo lab.
- Docker config JSON đã được secret provisioner tạo vào file an toàn.
- Namespace training và SA riêng, không dùng default SA.
- Không có người ngoài lab có quyền đọc Secrets.

### 39.2. Tạo Secret (không in raw credentials)

```bash
kubectl -n training create secret generic payments-registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure-lab/pull-only-config.json

kubectl -n training get secret payments-registry-pull \
  -o jsonpath='{.metadata.name}{"\t"}{.type}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

Nếu Secret đã tồn tại thì create có thể trả `AlreadyExists`; không tự overwrite production Secret. Update/rotate phải qua workflow/provisioner có ownership và approvals.

### 39.3. Kiểm sử dụng Secret

- SA/Pod trỏ đúng tên Secret.
- Pod mới pull approved private image thành công (test node không có cache khi khả thi).
- Registry logs ghi pull action và role expected.
- Credential không có push/delete permission.
- Token expiry và renewal có monitoring.

### 39.4. Dọn lab

Revoke test token ở issuer, cleanup Secret/Pod test theo quyền được cấp, kiểm logs không chứa credential. Nếu dùng ephemeral token thì verify expiry; không kết luận chỉ xóa Secret là revoke.

## 40. Lab E — Chẩn đoán `ImagePullBackOff` không mở rộng quyền bừa bãi

**Tình huống mô phỏng:** Một Pod ở namespace `training` không pull được image `registry.example.invalid/release/payments@sha256:<D>`. Event có thông điệp `unauthorized` hoặc `no basic auth credentials`.

### 40.1. Lệnh quan sát an toàn

```bash
kubectl -n training get pod payments-demo -o wide

kubectl -n training describe pod payments-demo

kubectl -n training get pod payments-demo \
  -o jsonpath='{.spec.containers[*].image}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}'
```

`describe` có thể in events; rà soát trước khi chia sẻ output vì annotations và error details có thể nhạy cảm. Không gửi raw Secret config.

### 40.2. Nhiệm vụ

Chẩn đoán theo thứ tự:

1. Image reference/registry host/repo/digest đúng chưa?
2. Secret tồn tại cùng namespace?
3. Secret type `kubernetes.io/dockerconfigjson` đúng?
4. Pod thực tham chiếu Secret sau defaulting?
5. Token issuer có cấp đúng repository pull scope?
6. Token hết hạn hoặc đã revoke?
7. Runtime dùng mirror/node provider khác hostname không?
8. Registry/auth realm TLS/CA và network có hoạt động?
9. Manifest/architecture có sẵn?
10. Node cache có che lỗi ở Pods khác?

### 40.3. Đáp án

Khi thiếu auth, sửa reference hoặc provision scoped pull credential. Khi thiếu permission, cấp đúng repo pull scope, không cấp admin. Khi lỗi CA, sửa node/runtime trust store, không bật insecure registry. Khi image không tồn tại, sửa image reference; thêm credential không giải quyết được.

## 41. Lab F — Diễn tập xoay vòng token không làm hỏng scale-out

**Input giả:**

```text
Old token T1:
  repository = release/payments
  action = pull
  expires = 2026-12-20
New token T2:
  repository = release/payments
  action = pull
  TTL = short
Cluster:
  2 node pools, one DR mirror
  production Pods currently healthy via cache
```

### 41.1. Nhiệm vụ

- Lập timeline issue T2 → provision → verify → revoke T1.
- Xác định nơi có T1: Secret objects, secret manager, CI, backups, nodes.
- Test pull với **node/image chưa cache**, không chỉ kiểm Pods hiện hữu.
- Test không có push permission với T2.
- Xác định rollback hoặc DR procedure khi T2 sai repo scope.
- Đảm bảo token issuer/trust store của DR mirror vẫn đúng.
- Ghi lại thời điểm revoke và audit old token denial.

### 41.2. Failure injection

1. T2 dùng sai repo.
2. Secret cập nhật thành công nhưng PodSpec trỏ tới Secret khác.
3. Mirror cần credential khác upstream.
4. T1 bị revoke ngay trước new node scale-out.
5. T2 chỉ pull arm64 manifest không đủ blobs do backend lỗi.
6. Có namespace còn giữ T1.

### 41.3. Kết quả mong đợi

Rotation PASS khi tất cả required clusters/nodes pull image không cache thành công, write operations bị từ chối, token cũ không còn hiệu lực và inventory không bỏ sót bản sao. Nếu compromise đang diễn ra, ưu tiên revoke ngay theo incident policy và dùng DR/approved contingency.

## 42. Lab G — Threat model multi-tenant: shared node pull credential

**Bối cảnh:** Một node pool chạy nhiều namespaces. Node IAM role có pull `release/*`. Developers ở namespace test có quyền tạo Pods.

### 42.1. Nhiệm vụ

- Vẽ actor → Pod creation → kubelet identity → registry repo → image content.
- Xác định image private nào thuộc tenant khác.
- Đánh giá per-node credential scope có vượt namespace trust boundary không.
- Liệt kê controls giảm nguy cơ: per-node pool isolation, taints/tolerations, namespace admission, allowed image repo, per-workload creds nếu provider hỗ trợ.
- Quy định IAM pull scopes và audit node/cluster identity.
- Kiểm khả năng tạo Pod tùy ý và Secret volume mounts.
- Lập thử nghiệm negative “tenant A không thể khiến node chạy image tenant B”.

### 42.2. Đáp án

Namespace RBAC **không** tự chia node IAM pull role. Nếu actor được phép tạo Pod chạy image repo B và node role pull được B, image content có thể lộ qua workload actor điều khiển. Cần admission hạn repositories/owners, node pool isolation hoặc credential scope hẹp hơn.

## 43. Lab H — Policy negative tests: allowed pull nhưng denied push

**Mục tiêu:** Chứng minh quyền tại registry thật sự tối thiểu.

### 43.1. Ma trận thử nghiệm trong sandbox

| Test | Credential | Action | Expected |
|---|---|---|---|
| A | Payments pull token | Pull release/payments | ALLOW |
| B | Payments pull token | Pull release/orders | DENY |
| C | Payments pull token | Push candidate/payments | DENY |
| D | Payments pull token | Retag release/payments | DENY |
| E | Payments pull token | Delete release/payments | DENY |
| F | CI builder token | Push candidate/payments | ALLOW |
| G | CI builder token | Push release/payments | DENY |
| H | Untrusted PR identity | Obtain release push token | DENY |
| I | Node pull token expired | Pull uncached image | DENY/RENEW through provider |
| J | Pod image from unapproved repo | Admission | DENY |

**Không thực hiện** thử push/delete trên registry production. Có thể dùng mock authorization service, disposable test repo hoặc IAM policy simulator để thực hiện negative tests mà không sửa artifact quan trọng.

### 43.2. Điều kiện đánh giá

Một lệnh trả 401/403 chưa đủ để xác nhận toàn bộ policy nếu credential bị lỗi format hoặc registry down. Kiểm test setup bảo đảm token hợp lệ, action/repo đúng, registry khỏe và kết quả deny thật sự do scope/action policy.

## 44. Lab I — Điều tra sử dụng token ngoài phạm vi và phản ứng sự cố

**Tình huống:** Registry audit ghi nhận token được gắn nhãn `payments-node-pull` có request push vào `release/payments` ngoài change window; từ một IP không thuộc nodes được duyệt.

### 44.1. Nhiệm vụ

1. Kiểm token ID, issuer, ACL action thật và có policy deny/allow.
2. Preserve audit logs với source metadata và timestamp.
3. Xác định Credential đã xuất hiện trong những Kubernetes Secrets/CI logs/backup nào.
4. Revoke token nếu nghi compromise; cấp replacement read-only pull credential.
5. Kiểm tag history và digests đã được ký/phê duyệt.
6. Xác định Pods/CRIs đang chạy artifact nào, trên cluster/node nào.
7. Kiểm network/CI/registry events để đánh giá quyền write đã được sử dụng không.
8. Rotate secrets bị lộ; review Secret/RBAC/Pod creation permissions.
9. Update alert cho node identities có write action.
10. Tổng hợp lessons learned, owners và SLA follow-up.

### 44.2. Đáp án

Một push request có thể bị từ chối (403) hoặc được chấp nhận nếu ACL sai. Cần phân biệt **attempt** với **successful mutation**, nhưng cả hai đều cần điều tra. Trong trường hợp write thành công, review image tag/digest integrity và signed provenance; chỉ đổi token không hoàn tác image tampering.
## 45. Lab J — Kiểm tra image trust và registry least privilege là hai phép thử khác nhau

**Bối cảnh:** Pod production sử dụng image từ `registry.example.invalid/release/payments@sha256:<D>`. Node có read-only registry token; một release image có chữ ký hợp lệ, nhưng scan policy không thể xác minh SBOM.

### 45.1. Bài tập

1. Xác minh token node chỉ có `pull` với repo chính xác.
2. Kiểm image ref là digest hay mutable tag.
3. Kiểm image signature signer identity và subject D.
4. Kiểm SBOM/scan attestation subject cùng D và đủ platform coverage.
5. Nếu registry pull được nhưng SBOM missing, admission nên làm gì?
6. Nếu signature verified nhưng registry 403, có nên cấp push cho node?
7. Nếu Pod đang chạy digest D_old trong khi release approved D_new, hành động cần làm?
8. Nếu token expired nhưng image cached, có thể tuyên bố rotation thành công không?

### 45.2. Đáp án

- Registry least privilege PASS không thay image verification.
- Signature của D không chứng minh CVE status.
- Missing/stale scan evidence cần `HOLD/DENY` theo policy, không tự cho phép.
- Registry 403 là vấn đề AuthZ; không cấp push để “sửa”.
- Runtime image digest phải được reconcile với release approved digest và child manifests.
- Cold pull test là cần thiết để xác minh token mới.

**Kết quả lab:** Người học phân biệt được hai lớp: **được phép tải image** và **có bằng chứng đủ để tin và chạy image**.

## 46. Ma trận kiểm thử và tiêu chí nghiệm thu khi triển khai

### 46.1. Kiểm danh tính và quyền

| Test | Kỳ vọng |
|---|---|
| Node pull token đọc đúng repo | PASS |
| Node pull token push/delete/retag | DENY |
| Dev token pull production private repo không được giao | DENY |
| Untrusted PR nhận publisher token | DENY |
| Scanner có thể read candidate, không sửa release | PASS/DENY tương ứng |
| Secret type đúng nhưng token expired | Pull DENY; monitoring phát hiện |
| Unknown registry hostname hoặc mirror | DENY hoặc xử lý qua approved config |
| Image from allowed repo nhưng unsigned/unapproved | Admission DENY |

### 46.2. Kiểm Kubernetes

| Test | Kỳ vọng |
|---|---|
| Pod reference Secret khác namespace | Không dùng được theo `imagePullSecrets` semantics |
| Pod tham chiếu Secret đúng namespace | Pull theo quyền token thực |
| ServiceAccount được patch sau Pod create | Pod cũ không tự coi đã cập nhật reference |
| SA `automountServiceAccountToken: false` | Image pull path vẫn hoạt động khi auth đúng |
| Observer `get pods` nhưng không `get secrets` | Hạn direct Secret read |
| Untrusted Pod creator mount arbitrary Secret | Bị policy chặn ở namespace nhạy cảm |
| Prod Pod dùng CI publisher credential | Admission/guardrail DENY |
| Secrets encryption at rest chưa bật | Security review/block theo policy |
| Old token revoked, new node fresh | Pull dùng token mới thành công |
| Runtime debug image từ unapproved registry | Admission/policy DENY |

### 46.3. Điều kiện dừng release khi thiếu evidence

Nếu registry outage, token issuance error, CA mismatch hoặc Secret provisioning fail, phân biệt `ERROR` và `DENY` rõ ràng. Không coi một Pod đang chạy bằng cache là bằng chứng hệ thống kéo được image mới. Nếu signer/SBOM/scan evidence thiếu, đó là image trust failure khác với credential auth failure.

### 46.4. Chỉ số vận hành đáng theo dõi

- Số token registry có quyền push/admin được dùng cho nodes: mục tiêu **0**.
- Tỷ lệ workload production dùng dedicated SA/pull credential.
- Số tokens thiếu owner/expiry/rotation plan.
- Tỷ lệ cold-pull tests thành công sau rotation.
- Số `ImagePullBackOff` do AuthN/AuthZ so với network/backend.
- Số Kubernetes Secrets chứa cùng token/repository wildcard.
- Số requests push từ node identity.
- Thời gian phát hiện/revoke credential compromise.
- Tỷ lệ artifact deployment đúng digest/signature/scan policy.

Các KPI nên có định nghĩa cụ thể và không khuyến khích ghi/thu thập raw tokens để đo lường.

## 47. Những ngộ nhận phổ biến và cách sửa

| Ngộ nhận | Thực tế |
|---|---|
| “imagePullSecrets là password của app.” | Kubelet/runtime dùng để pull; app không tự được mount raw credential. |
| “Kubernetes ServiceAccount chính là Docker robot account.” | Khác danh tính; tích hợp chỉ tồn tại khi được thiết kế/cấu hình. |
| “Base64 trong Secret là mã hóa.” | Base64 chỉ encoding, có thể giải mã. |
| “Secret trong namespace A không ảnh hưởng B.” | Nếu token được copy hoặc scope rộng, leak A vẫn ảnh hưởng B. |
| “Tên Secret readonly bảo đảm chỉ pull.” | IAM registry mới quyết định quyền thật. |
| “Pull-only không cần bảo vệ.” | Private images có thể chứa source, binaries, embedded secrets. |
| “get secrets=no nghĩa không thể lấy Secret.” | Quyền tạo Pod có thể mount Secret qua volume/env nếu policy cho phép. |
| “Pod tạo bởi developer không thể lợi dụng node IAM.” | Node pull role có thể cho nhiều Pods cùng node dùng scope rộng. |
| “Secret được tạo đúng type là token hợp lệ.” | K8s không xác minh token còn hạn hoặc quyền repo. |
| “Patch SA xong, mọi Pod tự có Secret mới.” | Defaulting thường ở thời điểm tạo Pod; kiểm PodSpec hiện tại. |
| “automountServiceAccountToken=false cấm pull private image.” | Đây là kiểm soát mount API token, không tự tắt image pulling. |
| “Secret volume CSI cấp token cho việc kéo chính image.” | Image pull xảy ra trước app runtime mount; cần sync Secret hoặc provider. |
| “imagePullPolicy Always kiểm chữ ký.” | Pull policy không thay signature/admission. |
| “Image có digest nên được tin.” | Digest định danh bytes; cần provenance/signer policy. |
| “Pod đang chạy chứng minh token mới tốt.” | Local image cache có thể che lỗi credentials. |
| “Xóa Kubernetes Secret là revoke token.” | Token ở issuer có thể vẫn hợp lệ. |
| “docker logout thu hồi token đã lộ.” | Logout chủ yếu xóa local entry; revoke ở issuer. |
| “401 là registry bị hack.” | Có thể là Bearer challenge bình thường hoặc token hết hạn. |
| “403 thì cấp admin sẽ sửa đúng.” | Có thể ACL đang hoạt động đúng; phải hiểu action/repo scope. |
| “Registry mirror dùng cùng auth với upstream.” | Hostname, realm, node config và issuer có thể khác. |
| “Một token read-all đủ cho mọi teams.” | Tăng rủi ro exfiltration và khó thu hồi từng team. |
| “Chỉ cần hạn node token; CI dùng chung cũng được.” | CI publisher compromise vẫn có thể thay supply-chain artifact. |
| “Đã pull qua HTTPS nghĩa image sạch CVE.” | TLS bảo vệ transport, không tự đánh giá artifact. |
| “Cấp read-only bằng annotation/label.” | Labels không tạo permission ở registry. |
| “Quay vòng chỉ là update Secret.” | Cần verify cold pull, revoke cũ và xử lý copies. |

## 48. Checklist least privilege cho registry credentials và imagePullSecrets

### Registry/IAM

- [ ] Mọi credential có owner, issuer, purpose, repository scopes và expiry/rotation.
- [ ] Kubelet/node identities **không** có push/tag-update/delete/admin.
- [ ] Pull scope được giới hạn theo service/repository/environment.
- [ ] CI builder, scanner, signer, publisher, registry admin tách roles.
- [ ] Untrusted PR không được nhận protected publisher credentials.
- [ ] Có short-lived tokens/federation/credential provider khi phù hợp.
- [ ] Có negative tests cho wrong repo, push, delete, expired token.
- [ ] Token issuer, registry và mirror có TLS/CA và HA phù hợp.
- [ ] Có audit request actor, repo, operation, digest và denial.
- [ ] Không dùng wildcard read-all trừ khi exception được review.

### Kubernetes/Secret

- [ ] `imagePullSecrets` đúng namespace và Secret type/key.
- [ ] Không copy Docker config cá nhân hoặc CI publisher credentials.
- [ ] Dedicated ServiceAccount khi cần cô lập workload/trust tier.
- [ ] Không gắn token đọc toàn registry lên default SA một cách tiện lợi.
- [ ] PodSpec sau admission chứa expected pull secret references.
- [ ] Secrets encryption at rest/KMS/backups được bảo vệ theo policy.
- [ ] RBAC `get/list/watch secrets` giới hạn tối đa.
- [ ] Quyền tạo Pod và sử dụng Secret volume/env có guardrail.
- [ ] ServiceAccount usage/patch permissions được review.
- [ ] Không truyền plaintext token qua Git/Helm/argv/CI logs.
- [ ] External secret sync controller chỉ có IAM/RBAC nhỏ nhất.
- [ ] Node credential provider được scope/audit và test expiry.
- [ ] Image pull credentials không tự được mount vào app trừ khi có cấu hình khác cần xử lý.
- [ ] Runtime socket/hostPath và Pod debug quyền cao bị hạn.

### Release/runtime

- [ ] Pod images dùng approved registry/repository và immutable digest.
- [ ] Signer/provenance/scan/SBOM policies được enforce độc lập registry ACL.
- [ ] Init/sidecar/debug images cũng nằm trong allowed source policy.
- [ ] Multi-platform index/child image được kiểm coverage nếu cần.
- [ ] Runtime inventory kiểm actual image digest và drift.
- [ ] New-node uncached pull đã được thử sau rotation.
- [ ] Known-good DR mirror có auth/permission read-only.
- [ ] Không có fallback insecure registry hoặc unapproved public image.
- [ ] `ImagePullBackOff` monitoring phân loại auth, TLS, network và artifact lỗi.
- [ ] Incident playbook revoke, replacement, evidence, rollback đã diễn tập.

### Vòng đời

- [ ] Token issuer có cơ chế revoke/rotate, audit và owner.
- [ ] Quay vòng không lãng quên copies ở namespace/cluster/CI/backups.
- [ ] Old credential bị revoke sau cutover hoặc ngay theo incident severity.
- [ ] Token mới PASS pull và DENY push trong test sandbox.
- [ ] Pod hiện hữu không được dùng làm chứng cứ duy nhất cho readiness.
- [ ] Namespace/cluster teardown thu hồi token ở issuer.
- [ ] Sau sự cố có postmortem và cập nhật IAM/admission/detection.

## 49. Mẫu hồ sơ truy vết quyền pull một image

```text
CONTROL-ID:
Service / owner:
Environment / cluster / node pool:
Namespace / Pod / ServiceAccount:
Image registry host:
Repository / artifact digest:
Manifest type / platform coverage:
Pull Secret name or node credential provider:
Credential issuer / subject / token ID (NO secret value):
Registry allowed scopes (repo + pull action):
Registry denied scopes (push/delete/admin):
Credential issuance / expiry / rotation owner:
ServiceAccount defaulting / explicit Pod references:
Secret type and namespace:
Secrets encryption at rest / access policy:
RBAC for direct Secret read:
Admission policy for Pod Secret refs:
Node identity / provider IAM scope:
Approved registry/mirror and CA trust:
Signer/provenance/SBOM/scan policy:
Cold-pull test environment and result:
Push-denied authorization test:
Audit event IDs:
Old token revocation / evidence:
DR / failover test:
Decision: PASS / FAIL / HOLD / INVESTIGATE
Follow-up owner / deadline:
```

Không lưu raw passwords, bearer tokens, Kubernetes Secret `data`, signing private keys hoặc Docker `auth` values trong mẫu hồ sơ. Nếu bất kỳ điều kiện quan trọng nào là `unknown` thì không tự đổi thành PASS.

## 50. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** Node Kubernetes cần quyền `push` để pull image private không?  
**Đáp án:** Không; node cần pull/read scope phù hợp.

**Câu 2.** `imagePullSecrets` có tự mount token vào app container không?  
**Đáp án:** Không; kubelet/runtime sử dụng cho image pull. Những secrets được mount qua volumes/env là đường khác.

**Câu 3.** Secret `data` ở dạng Base64 có được mã hóa không?  
**Đáp án:** Không. Cần encryption at rest/KMS/RBAC/audit.

**Câu 4.** Pod trong namespace A tham chiếu trực tiếp `imagePullSecrets` thuộc namespace B được không?  
**Đáp án:** Không qua field name semantics bình thường; Secret phải cùng namespace.

**Câu 5.** Copy một token read-all sang 20 namespaces có tạo 20 ranh giới ACL khác nhau không?  
**Đáp án:** Không; token có cùng quyền registry tại mọi bản sao.

**Câu 6.** ServiceAccount API token và registry robot password có cùng audience không?  
**Đáp án:** Không mặc nhiên; chỉ tích hợp có xác thực issuer/audience mới đổi được.

**Câu 7.** Người có `create pods` nhưng không `get secrets` có thể làm lộ Secret không?  
**Đáp án:** Có thể nếu được tạo Pod mount Secret volume/env trong namespace và không có admission controls ngăn.

**Câu 8.** Vì sao không patch default ServiceAccount bằng credential rộng?  
**Đáp án:** Nhiều Pods có thể tự nhận pull reference, tăng phạm vi sử dụng token và khó audit/rotate.

**Câu 9.** `automountServiceAccountToken: false` làm kubelet không pull được private image?  
**Đáp án:** Không, đó là điều khiển projected API token trong container.

**Câu 10.** Một Pod cũ đang chạy khỏe chứng minh token registry mới hoạt động?  
**Đáp án:** Không, image có thể đã cache; cần controlled cold-pull test.

**Câu 11.** Registry 401/403 có nên sửa bằng admin token không?  
**Đáp án:** Không; xem challenge, issuer, expiry, repo scope và TLS/network.

**Câu 12.** Có signature image là đủ để không cần quản lý registry ACL?  
**Đáp án:** Không; signature kiểm source/integrity theo trust, ACL kiểm quyền đọc/ghi.

**Câu 13.** Delete Kubernetes Secret có revoke credential ở registry không?  
**Đáp án:** Không; revoke tại issuer/registry và cleanup copies.

**Câu 14.** Dùng node IAM role có luôn cô lập per-namespace không?  
**Đáp án:** Không; nhiều nodes dùng chung roles và Pods cùng node có thể cùng khả năng pull tùy provider/admission.

**Câu 15.** Tại sao static pull credential vẫn cần TTL?  
**Đáp án:** Hạn thời gian có thể bị lạm dụng và hỗ trợ rotation/revocation.

**Câu 16.** Kubelet có thể lấy credential từ đâu ngoài imagePullSecret?  
**Đáp án:** Kubelet credential provider/node-level/cloud IAM integration hoặc anonymous pull khi cho phép.

**Câu 17.** Nếu Secret đúng type nhưng pull báo manifest unknown, nguyên nhân chắc là token không đủ scope?  
**Đáp án:** Không; image tag/digest/repo có thể sai hoặc artifact chưa tồn tại.

**Câu 18.** Registry mirror làm mọi image auto-trusted không?  
**Đáp án:** Không; vẫn cần source allowlist, digest, signature/provenance/SBOM và ACL.

**Câu 19.** Token pull có thể rò rỉ thông tin nghiêm trọng dù không có push?  
**Đáp án:** Có; private image có thể chứa source, binaries và secret nhúng sai.

**Câu 20.** Kết quả nghiệm thu tốt nhất cho least-privilege pull credential là gì?  
**Đáp án:** Authorized cold pull PASS, unauthorized repos và push/delete DENY, Pod reference/SA đúng, token có owner/TTL/rotation/revoke, audit đầy đủ và image trust policy độc lập PASS.

## 51. Thuật ngữ then chốt

- **Registry:** dịch vụ phân phối OCI/container images.
- **Repository:** tài nguyên chứa image references/content theo mô hình registry authorization.
- **Image reference:** hostname/repository cùng tag hoặc digest.
- **Tag:** tên tham chiếu có thể mutable.
- **Digest:** content hash của manifest/index/blob.
- **OCI manifest/index:** descriptor cho image components/platform manifests.
- **Pull:** tải image artifacts; quyền read.
- **Push:** upload/ghi manifest/blobs; có thể liên quan tag update.
- **Robot account:** identity dành cho automation thay vì người dùng.
- **Scoped token:** token giới hạn repository/action/audience/lifetime.
- **Bearer token:** credential chứng minh quyền theo issuer/auth flow.
- **OIDC federation:** trao đổi identity claims theo trust rules để lấy access.
- **Workload identity:** danh tính process/service trong hạ tầng/cloud.
- **Node identity:** danh tính node/kubelet dùng cho các tác vụ hạ tầng.
- **Kubelet:** agent điều phối container trên node.
- **CRI:** Container Runtime Interface.
- **imagePullSecrets:** PodSpec Secret references hỗ trợ registry auth khi kubelet pull.
- **dockerconfigjson:** Secret type lưu Docker registry config JSON.
- **ServiceAccount:** Kubernetes identity của workload, khác pull credential trừ tích hợp riêng.
- **RBAC:** Kubernetes Role-Based Access Control.
- **Admission:** kiểm soát tài nguyên lúc tạo/sửa qua control plane.
- **Least privilege:** đúng quyền, tài nguyên, actor và thời gian tối thiểu.
- **Blast radius:** phạm vi ảnh hưởng khi credential bị lộ hoặc lạm dụng.
- **JIT:** cấp quyền theo thời gian khi có nhu cầu.
- **Credential provider:** plugin/integration cấp auth cho image pull.
- **Secret sync controller:** hệ đồng bộ credential từ external manager thành K8s Secret.
- **KMS:** Key Management Service.
- **Cold pull:** tải image chưa cache hoặc từ node mới để kiểm thực đường auth.
- **ImagePullBackOff:** trạng thái retry/backoff do image pull failure.
- **Registry mirror:** proxy/cache/replica cho image artifacts.
- **Signature/provenance:** bằng chứng xác thực artifact và quá trình build.
- **SBOM/VEX:** inventory thành phần và tuyên bố tình trạng ảnh hưởng lỗ hổng.
- **Revocation:** hủy hiệu lực credential tại issuer.

## 52. Tài liệu kỹ thuật chính thức để đối chiếu

Cần kiểm tài liệu theo phiên bản Kubernetes, CRI, registry vendor và identity provider thực tế:

- Kubernetes — Pull an Image from a Private Registry: https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/
- Kubernetes — Images and imagePullPolicy: https://kubernetes.io/docs/concepts/containers/images/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Configure Service Accounts for Pods: https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Good Practices for Kubernetes Secrets: https://kubernetes.io/docs/concepts/security/secrets-good-practices/
- Kubernetes — Encrypting Secret Data at Rest: https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Kubelet Credential Provider: https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Docker — docker login: https://docs.docker.com/reference/cli/docker/login/
- Docker — Docker Registry Token Authentication: https://docs.docker.com/reference/api/registry/auth/
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- OCI Image Specification: https://github.com/opencontainers/image-spec
- Sigstore/Cosign documentation: https://docs.sigstore.dev/
- SLSA provenance: https://slsa.dev/

Một số tích hợp (node workload identities, per-Pod credential providers, referrers, auth scopes, mirror semantics) phụ thuộc vendor/version. Không coi YAML/pseudocode của bài là manifest production hợp lệ nếu chưa kiểm thực công cụ và test cả trường hợp từ chối.

## 53. Tổng kết: danh tính kéo image phải nhỏ hơn quyền phát hành image

Kubernetes cần lấy private image để khởi chạy workload; đây là nhu cầu vận hành bình thường. Nhưng vì image pull nằm trên đường phân phối phần mềm, dùng nhầm credential có quyền **push/delete/admin** có thể biến lỗi Secret management thành sự cố chuỗi cung ứng.

Tám điều cần nhớ:

1. **Tách actor:** builder, scanner, signer, publisher, node và app runtime không dùng chung một credential mặc định.
2. **Giới hạn pull:** node chỉ được đọc đúng repository/môi trường cần chạy; không có push/tag/delete/admin.
3. **Hiểu imagePullSecrets:** tham chiếu Secret cùng namespace do kubelet/runtime dùng, không tự là token được mount cho app.
4. **Bảo vệ cả RBAC và Pod creation:** từ chối trực tiếp `get secrets` chưa đủ nếu người dùng có thể tạo Pod mount Secret.
5. **Đừng coi Base64 là encryption:** bật secret protection at rest, TLS, RBAC, audit và không để credential vào Git/argv/logs.
6. **Giảm static credentials:** ưu tiên short-lived scoped tokens hoặc node credential provider khi có và được cấu hình đúng trust scope.
7. **Kiểm lifecycle thực:** rotation cần cold-pull test, push-denied test, old-token revoke, coverage mọi namespaces/clusters và DR.
8. **Độc lập giữa pull permission và image trust:** registry ACL chỉ nói ai được tải; signature, provenance, SBOM, vulnerability policy, admission và runtime monitoring quyết định image nào đáng được chạy.

**Thông điệp cốt lõi:** Quyền **pull image** phải được coi là một phần của danh tính hạ tầng, chứ không phải lý do để phát tán release publisher token tới Pods. Một thiết kế an toàn phải trả lời được **ai cấp credential, cho node/Pod nào, trên repository nào, chỉ làm hành động gì, trong bao lâu, cách thu hồi ra sao và bằng chứng nào xác nhận mọi đường truy cập đã được giới hạn đúng**.











