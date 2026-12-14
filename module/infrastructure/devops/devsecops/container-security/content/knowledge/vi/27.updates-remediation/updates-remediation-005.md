# Canary, rolling update và kiểm chứng sau triển khai

> **Ngữ cảnh học phần:** Bài học thuộc chương **Cập nhật và khắc phục** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun rèn tư duy bảo mật container xuyên suốt xây dựng, phân phối và vận hành workload: thiết kế image, quét lỗ hổng, SBOM, registry, đặc quyền Linux, secrets, Kubernetes Pod policy, theo dõi runtime và ứng phó sự cố. Chủ đề ở đây là cách đưa **bản vá container** tới workload thật bằng **rolling update** hoặc **canary**, rồi **chứng minh** bản triển khai không còn lỗi đã được khắc phục mà vẫn vận hành an toàn.

**Luận điểm trung tâm:** **“Image đã vá” ≠ “Pod đã chạy image vá” ≠ “Bản vá có hiệu lực an toàn trên toàn hệ thống”.** Phải nối liên tục các bằng chứng: lỗ hổng và bản sửa → artifact digest đã kiểm duyệt → rollout revision/Pod UID/node → traffic thật → kiểm chứng chức năng, bảo mật và SLO → quyết định tiếp tục, dừng hoặc hoàn nguyên.

> **An toàn thực hành:** Tên registry `registry.example.invalid`, digest `sha256:REPLACE_WITH_APPROVED_DIGEST`, namespace và domain trong bài đều là **placeholder**, không chạy nguyên văn. Chỉ dùng cluster, namespace và image test được cấp quyền. Lệnh chỉnh Deployment/Service/rollout được đánh dấu riêng; **không thực hiện trên production** nếu thiếu change approval, dashboard, người trực, ngưỡng dừng và đường rollback. Không dùng scan an ninh, thử exploit hay truy xuất dữ liệu thật để chứng minh bản vá trong lab.

## 1. Mục tiêu học tập và tiêu chí hoàn thành

Sau bài học, người học có thể:

1. Phân biệt vulnerability remediation, image rebuild, rollout, canary, rollback và post-deployment verification.
2. Giải thích tại sao tag mutable, stale ReplicaSet, node image cache và workload ít sử dụng có thể khiến CVE còn tồn tại sau khi pipeline báo thành công.
3. So sánh RollingUpdate, canary, blue/green, recreate và progressive delivery theo blast radius, độ phức tạp và mục tiêu khắc phục.
4. Thiết kế Deployment rolling update dùng `maxSurge`, `maxUnavailable`, `minReadySeconds`, `progressDeadlineSeconds` và readiness/startup/liveness probes.
5. Diễn giải đúng giới hạn của Kubernetes Deployment: `rollout status` không tự đo bảo mật; progress deadline không tự rollback; replica ratio không phải traffic weighting chính xác.
6. Thiết kế canary với stable/canary workloads, ingress/mesh/Gateway traffic routing, metrics và điều kiện promote/abort.
7. Kiểm soát phụ thuộc giữa image patch, schema/data migration, configuration, secrets và runtime policy.
8. Phối hợp HPA, PodDisruptionBudget, topology, node draining, requests/limits và cluster capacity.
9. Xây ma trận positive/negative tests trước, trong và sau rollout; kiểm tra hiệu lực bản vá trên **Pod đang chạy**, không chỉ manifest.
10. Xây ngưỡng SLO, phân tích thống kê cơ bản, alert và bằng chứng release theo revision, digest, Pod UID và môi trường.
11. Thực hiện rollback/hotfix an toàn trong trường hợp bản cũ cũng có lỗ hổng, data migration không đảo ngược được hoặc canary lộ thông tin nhạy cảm.
12. Lập kế hoạch GitOps/CI-CD, thực hành labs an toàn, checklist nghiệm thu và runbook ứng phó.

## 2. Tình huống mở đầu: vá CVE nhưng dịch vụ vẫn còn rủi ro

Một hệ thống xử lý đơn hàng chạy Deployment `orders-api` với 20 Pods. Đội bảo mật phát hiện thư viện trong base image bị ảnh hưởng bởi một CVE. Builder cập nhật dependency, tạo image mới và scanner báo không còn finding tương ứng. Pipeline đổi image tag `release-current` và triển khai; sau vài phút, dashboard hiển thị “deploy success”.

Điều tra sau đó phát hiện:

- Hai Pods ở một node vẫn dùng digest cũ do rollout chưa hoàn tất.
- Một CronJob cùng image cũ không được cập nhật.
- Canary đã chạy nhưng chỉ kiểm tra HTTP 200, bỏ qua authorization regression làm API đọc được dữ liệu của tenant khác.
- Image mới có SBOM và chữ ký đúng, nhưng cấu hình production cho phép Linux capability/volume vượt policy.
- Một lỗi schema migration làm rollback sang binary cũ không còn an toàn.

**Bài học:** Cần kiểm soát ít nhất **ba câu hỏi độc lập**:

| Câu hỏi | Bằng chứng tối thiểu |
|---|---|
| **Đã tạo bản sửa đúng chưa?** | Source commit, base image digest, SBOM, scan/triage, chữ ký/provenance, test |
| **Đã triển khai bản sửa tới đâu?** | Desired spec, revision, ReplicaSets, Pods, `imageID`/digest, node, workload inventory |
| **Bản triển khai còn an toàn và hoạt động tốt không?** | Security negative tests, canary/stable telemetry, health, error rate, latency, resource/capacity, audit |

Triển khai theo canary hay rolling không thay thế bước nào trong ba câu hỏi đó.

## 3. Mô hình từ bản vá đến bảo đảm sau triển khai

~~~mermaid
flowchart LR
  A["Finding: CVE / config risk / exposed secret"] --> B["Triage: impacted image/workloads"]
  B --> C["Patch + rebuild trusted image"]
  C --> D["Scan, SBOM, sign, attest, tests"]
  D --> E{"Release gate passes?"}
  E -- "No" --> C
  E -- "Yes" --> F["Deploy: canary or rolling"]
  F --> G["Verify observed Pod digest + policy"]
  G --> H["Canary functional/security/SLO checks"]
  H --> I{"Evidence meets gates?"}
  I -- "No" --> J["Pause/abort/contain + safe fix"]
  I -- "Yes" --> K["Promote + fleet-wide verification"]
  J --> C
  K --> L["Inventory old artifacts + follow-up monitoring"]
~~~

### 3.1. Điều cần giữ bất biến

- **Artifact identity:** Một release phải quy về digest cố định (OCI image manifest/index), không chỉ tên tag.
- **Ownership:** Ai phê duyệt thay image, Deployment, policy, canary routing và migration?
- **Blast radius:** Chỉ một phần traffic/Pods được tiếp xúc bản mới ở mỗi giai đoạn.
- **SLO:** Quyết định promote/abort phải dựa trên ngưỡng được thống nhất trước.
- **Security baseline:** Phải duy trì admission, non-root, least privilege, NetworkPolicy, secrets và supply-chain verification trong mọi bước.
- **Rollback safety:** Biết chính xác rollback binary có đảo ngược được dữ liệu/schema/policy không.

### 3.2. Vulnerability remediation có nhiều đích

| Nơi có lỗ hổng | Điều cần cập nhật | Bằng chứng kết thúc |
|---|---|---|
| Application/library trong image | Source/dependency, image mới | Chạy digest mới trên tất cả workload liên quan |
| Base image user-mode package | Rebase/rebuild/push/redeploy | Base digest/scan + observed Pod digest |
| Host kernel/container runtime | Node image/OS/CRI patch | Node build/version, draining/health, workload relocation |
| Kubernetes controller/add-on | Add-on/chart/control-plane patch | Component/version/behavior trên cluster |
| Secrets bị lộ | Revoke/rotate, update identity use | Old credential không còn dùng được; audit |
| IAM/NetworkPolicy/Pod permissions | Policy/config change | Negative tests và effective runtime policy |

Không dùng mỗi `kubectl rollout restart` để tuyên bố xử lý một lỗ hổng trong image; nếu Pod template/image digest không đổi, nó có thể chỉ tạo lại cùng image dễ tổn thương.

## 4. Chiến lược cập nhật: chọn theo rủi ro và chức năng

| Chiến lược | Cơ chế | Ưu điểm | Cảnh báo bảo mật/vận hành |
|---|---|---|---|
| **RollingUpdate** | Thay từng nhóm Pods trong Deployment | Có sẵn trong Kubernetes, thường giữ availability | Không kiểm soát tỷ lệ người dùng thật một cách chính xác; cả old/new cùng tồn tại |
| **Canary** | Cho phiên bản mới nhận một tập traffic/tenant nhỏ rồi tăng dần | Phát hiện regression trước khi mở rộng | Cần routing/telemetry/gates; sample size nhỏ dễ đánh giá sai |
| **Blue/green** | Dựng hai môi trường rồi chuyển route | Dễ so sánh/khôi phục về service cũ | Chi phí nhân đôi; state/schema/data backward compatibility vẫn khó |
| **Recreate** | Dừng Pods cũ trước khi tạo Pods mới | Đơn giản khi không thể song song phiên bản | Có downtime; không phù hợp SLO availability cao |
| **Shadow/mirror** | Sao chép requests sang bản mới, bỏ response | Thử đọc/truy vấn mà chưa phục vụ response | Có thể nhân đôi writes/PII/side effects nếu không cách ly; không dùng tùy tiện |
| **Feature flag** | Bật/tắt hành vi ở application layer | Giảm blast radius của behavior mới | Không thay thế patch code/image nếu bản cũ vẫn chứa CVE |

### 4.1. Khi ưu tiên rolling

Workload stateless có nhiều replicas, schema tương thích hai phiên bản, runtime traffic ổn định, probes đầy đủ, capacity đáp ứng `maxSurge`, nguy cơ chức năng có thể đo bằng smoke/monitoring.

### 4.2. Khi ưu tiên canary

Thay base image/OS package lớn, runtime identity, cryptography, auth middleware, routing, policy, cách serialize dữ liệu hoặc logic có rủi ro cross-tenant. Cần giới hạn nhóm người dùng/tổ chức đầu tiên và so sánh behavior cũ-mới trước khi tăng tỷ lệ.

### 4.3. Không mặc định rolling/canary là “an toàn”

Một binary có lỗ hổng đang bị khai thác có thể cần nhanh chóng cô lập hoặc thay trên toàn fleet, không nên để old version phục vụ lâu vì quy trình canary quá chậm. Ngược lại, rollout toàn bộ không kiểm soát có thể gây sự cố availability lớn. Incident commander cân bằng **rủi ro tiếp tục để lộ** với **rủi ro deploy hỏng**, có biện pháp bù trừ tạm thời (network/IAM restrictions) và timeline rõ.

## 5. Release preflight: yêu cầu trước khi Pod đầu tiên được thay

### 5.1. Khóa artifact

~~~text
change_id:            CHG-EXAMPLE-124
finding_id:           CVE-EXAMPLE / issue ticket
service:              orders-api
source_commit:        <trusted VCS commit>
build_pipeline:       <approved runner/workflow>
base_image_digest:    sha256:<verified-value>
target_image_digest:  sha256:<verified-value>
os_arch:              linux/amd64 + linux/arm64 where required
sbom_reference:       <SPDX/CycloneDX artifact>
provenance_signature: <verified attestation/referrer>
scanner_findings:     <triage/report ID>
environment:          staging -> canary -> production
owner_approver:       <role/person with access>
rollback_target:      <tested safe revision/digest>
~~~

**Không sử dụng chuỗi `<verified-value>` làm digest thật.** Nếu dùng OCI image index đa kiến trúc, cần ghi cả index digest và **platform-specific manifest digest**/observed runtime imageID khi đối chiếu node; không suy rằng mọi node có cùng manifest digest.

### 5.2. Gates về image

- Build từ commit đã review với builder/workflow được tin cậy.
- Có SBOM và inventory dependency/base image hiện hành.
- Quét image, triage CVE theo mức độ ảnh hưởng thực tế; không tuyên bố scanner “0 finding” là an toàn tuyệt đối.
- Xác minh chữ ký/provenance gắn đúng digest và đúng build identity.
- Admission policy từ chối image không tin cậy theo environment/trust policy.
- Không nhúng secrets trong layers, build args, environment hoặc command output.
- Quét lại image tồn kho để tìm tags/digests tương đương vẫn chứa CVE.

### 5.3. Gates về workload

- Security context non-root/privilege restrictions, seccomp/LSM/capabilities đúng policy.
- ServiceAccount và cloud IAM chỉ có quyền cần, không tự nới role do migration.
- ConfigMap/Secret schema, rotation, token lifetime và network dependencies đã kiểm tra.
- NetworkPolicy cho đúng ingress/egress và không mở toàn CIDR.
- ImagePullSecrets/registry availability, resource quota, capacity, affinity và topology đúng.
- Tests tương thích stable/new versions, nhất là DB message formats, shared cache và API contracts.

### 5.4. Gates về rollout

Có SLO baseline ít nhất qua một khoảng có ý nghĩa, dashboard/alert per-version, người có quyền rollback, feature flag kill switch, migration strategy, rollout plan/gates và thời điểm kiểm chứng sau triển khai. Không đoán availability từ một lần `curl /healthz`.

## 6. Kubernetes Deployment RollingUpdate: cơ chế thật

Deployment quản lý các ReplicaSets theo Pod template. Khi thay `spec.template` (ví dụ image digest, environment hoặc Pod labels), controller tạo/scale ReplicaSet mới và giảm ReplicaSet cũ theo rolling strategy.

### 6.1. Các trường trọng tâm

| Field | Ý nghĩa | Điều dễ hiểu sai |
|---|---|---|
| `replicas` | Desired Pod count | Không phải số request hoặc số người dùng |
| `strategy.type: RollingUpdate` | Thay Pods từng phần | Không bảo đảm không downtime khi app/probes/capacity sai |
| `maxSurge` | Mức Pods vượt desired khi rollout | Cần node capacity/quota dự phòng |
| `maxUnavailable` | Mức Pods không available tối đa trong update | Không ngăn Pod tự crash hoặc node chết ngoài rollout |
| `minReadySeconds` | Số giây Pod liên tục Ready trước khi được tính Available | Không thay smoke/security testing |
| `progressDeadlineSeconds` | Deadline controller báo rollout không tiến triển | **Không tự động rollback** |
| `revisionHistoryLimit` | Số ReplicaSets cũ giữ lại | Rollback không chứng minh revision cũ an toàn |

### 6.2. Mặc định và làm tròn

Mặc định của RollingUpdate là `maxSurge: 25%` và `maxUnavailable: 25%`. Khi dùng tỷ lệ %, Kubernetes **làm tròn lên maxSurge** và **làm tròn xuống maxUnavailable**. Với `replicas: 10`:

~~~text
maxSurge:       25% => ceil(10 * 0.25)  = 3
maxUnavailable: 25% => floor(10 * 0.25) = 2
Desired replicas: 10
Nominal maximum non-terminating Pods during update: 13
Nominal minimum available Pods during update: 8
~~~

Các Pod đang terminating có thể tiếp tục tiêu tốn tài nguyên một thời gian nên số Pods thực tế quan sát được/tổng mức tiêu thụ có thể vượt phép tính surge danh nghĩa. Đừng chỉ dựa vào công thức này để cấp phát memory/CPU. Tối thiểu một trong `maxUnavailable` hoặc `maxSurge` phải khác 0.

### 6.3. Lựa chọn thiên về availability

Ví dụ với `replicas: 6`, `maxUnavailable: 0`, `maxSurge: 1`: controller cố gắng tạo Pod mới trước khi giảm Pod cũ, nhờ vậy giảm gián đoạn chủ động nếu mọi Pod đủ tài nguyên và readiness đúng. Không khẳng định tuyệt đối zero downtime; kết nối dài, process shutdown, node failure, external dependencies và queue drain vẫn có thể gây gián đoạn.

### 6.4. Readiness và availability liên quan chặt

Pod được đánh giá Ready để nhận traffic theo Service/EndpointSlices; `minReadySeconds` cần Pod Ready liên tục mới tính Available. Một Pod vừa lên HTTP 200 nhưng vẫn chưa làm warmup cache, load TLS keys hoặc thiết lập DB pool có thể trở thành Ready quá sớm. Probe phải phản ánh khả năng phục vụ traffic **thật**.

### 6.5. Progress deadline không phải nút hoàn nguyên

Khi không tiến triển đủ lâu, Deployment có thể có condition `Progressing=False` với reason `ProgressDeadlineExceeded`. **Kubernetes không tự hoàn nguyên Deployment chỉ vì condition này**; CI/CD hoặc controller bổ sung phải nhận tín hiệu để dừng/promote/rollback theo policy. Khi Deployment bị pause, progress deadline không được tính theo cùng cách. Đây là điều quan trọng khi thiết kế automation.

### 6.6. Phân biệt rolling, restart và đổi digest

`kubectl rollout restart deployment/orders-api` tạo lại Pod template/revision theo cơ chế restart, nhưng nếu image tham chiếu digest/tag cũ, thao tác đó **không chứng minh đã vá CVE**. Phải cập nhật target digest, đối chiếu Pod hiện chạy và tìm mọi workload khác dùng digest cũ.

## 7. Deployment mẫu cho rolling remediation

### 7.1. Manifest học tập

Mẫu dành cho **ứng dụng Linux HTTP stateless** trong namespace sandbox `rollout-lab`. Image phải được thay bằng artifact thật đã được phê duyệt; ứng dụng cần cung cấp các endpoint `/startup`, `/ready` và `/live`.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: rollout-lab
  labels:
    app: orders-api
spec:
  replicas: 6
  revisionHistoryLimit: 5
  minReadySeconds: 15
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        component: api
    spec:
      serviceAccountName: orders-api-lab
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
~~~

**Phụ thuộc cố ý để ngỏ:** Namespace `rollout-lab`, ServiceAccount `orders-api-lab`, registry authorization, endpoint handlers, writable temporary mounts và container UID/GID cần được thiết lập đúng trên sandbox. Ứng dụng phải chịu được root filesystem read-only hoặc được cấp volume/tmpfs cho đúng path. Mẫu **không thể triển khai nguyên văn** với placeholder digest.

### 7.2. Ý nghĩa cấu hình

- `replicas: 6` cho phép tồn tại old/new Pods.
- `maxSurge: 1`, `maxUnavailable: 0` thiên về availability, cần tài nguyên dự phòng.
- `minReadySeconds: 15` yêu cầu Ready ổn định trước khi được tính Available.
- `startupProbe` ngăn liveness giết Pod trong giai đoạn startup hợp lệ.
- `readinessProbe` kiểm soát endpoint nhận traffic.
- `livenessProbe` phát hiện process không khỏe cần restart.
- `progressDeadlineSeconds: 300` tạo condition failure để automation/owner xử lý.
- `readOnlyRootFilesystem`, seccomp và drop capabilities duy trì hardening sau vá.

### 7.3. Service cho các Pods

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
~~~

Service điều hướng tới endpoints Ready theo labels. Nó không tự phân chia chính xác 5% canary, cũng không xác minh CVE đã được vá.

### 7.4. Các lệnh quan sát và thay image trong sandbox

~~~bash
# Chỉ đọc trạng thái:
kubectl -n rollout-lab get deploy orders-api -o wide
kubectl -n rollout-lab rollout history deployment/orders-api
kubectl -n rollout-lab get pods -l app=orders-api -o wide

# LỆNH THAY ĐỔI: chỉ chạy với digest thật và approval trên lab.
kubectl -n rollout-lab set image deployment/orders-api \
  api=registry.example.invalid/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST

# Watch trạng thái, thoát nonzero nếu lỗi/timeout:
kubectl -n rollout-lab rollout status deployment/orders-api --timeout=5m
~~~

Trên môi trường GitOps, thay desired manifest qua pull request và approval thay vì `set image` trực tiếp gây drift.

## 8. Probes, draining và tính sẵn sàng thật

### 8.1. Startup, readiness, liveness khác nhau

| Probe | Câu hỏi | Hệ quả khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã khởi động đủ để kiểm tra chưa? | Liveness/readiness chưa bắt đầu cho đến khi startup thành công; quá ngưỡng gây restart |
| Readiness | Pod có sẵn sàng nhận request **bây giờ** không? | Loại Pod khỏi tập endpoints Ready, cần thời gian propagation |
| Liveness | Process có kẹt ở trạng thái cần restart không? | Kubelet restart container |

Không làm liveness phụ thuộc đồng thời vào mọi backend DB/identity provider, vì sự cố backend có thể tạo restart storm trên toàn fleet. Readiness cũng phải chịu được transient errors theo thiết kế.

### 8.2. Graceful shutdown

Khi thay Pod, endpoint routing, signal, `preStop` hooks và `terminationGracePeriodSeconds` phối hợp để ngừng phục vụ. Connection keep-alive, WebSocket, streaming/long jobs, DNS/routing propagation và message consumers vẫn có thể hoạt động một khoảng sau sự kiện terminating.

Thiết kế ứng dụng: dừng lấy công việc mới; drain connection/queue; hoàn tất hoặc checkpoint công việc; bảo đảm retries/idempotency; chỉ tắt listener khi đã đủ thời gian. `preStop` delay tính trong termination grace period và không bảo đảm drain hoàn hảo.

### 8.3. HTTP 200 không đủ cho security gate

Một Pod đã Ready vẫn có thể:

- Cho phép tenant A đọc data của tenant B.
- Dùng nhầm cloud IAM role hoặc ServiceAccount.
- Ghi token/secret vào log.
- Mất TLS verification hoặc bypass NetworkPolicy.
- Gây schema/data corruption dưới workload hỗn hợp old/new.
- Vẫn chạy image digest chứa lỗ hổng cần khắc phục.

Vì vậy readiness chỉ là **một** tín hiệu. Phải có smoke test, contract test, security negative tests và canary telemetry.

## 9. Canary: giới hạn người dùng/traffic, không chỉ số Pod

### 9.1. Ba mô hình canary

| Cách | Cơ chế | Giới hạn |
|---|---|---|
| **Replica split + một Service** | Stable và canary Pods cùng match selector | Chỉ xấp xỉ theo số endpoints/connections, không bảo đảm % requests/users |
| **Hai Services + traffic router** | Gateway, ingress hay mesh chia request theo weight/cohort | Cần router thực sự hỗ trợ, có metrics và bảo vệ bypass |
| **Progressive delivery controller** | Controller điều phối ReplicaSets, pause, phân tích và routing | Cần CRDs/controller, RBAC, routing và metric integrations đúng version |

### 9.2. Một Pod trong 20 Pods không bảo đảm đúng 5% request

~~~text
Stable Deployment: 19 Ready Pods (track=stable)
Canary Deployment:  1 Ready Pod  (track=canary)
Service selector:   app=orders-api

Share of Ready endpoints: 1 / 20 = 5%
Share of HTTP requests:   UNKNOWN
Share of distinct users:  UNKNOWN
~~~

Load balancing, keepalive, session affinity, sticky cookies, gRPC streams, TCP connection pooling, NodePort/locality, retries và readiness có thể làm tỷ lệ thực tế khác nhiều so với replica ratio. Điều này càng nguy hiểm khi một canary phải giới hạn phạm vi lộ dữ liệu.

### 9.3. Tách Service để kiểm thử stable và canary

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-stable
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
    track: stable
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: orders-canary
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
    track: canary
  ports:
    - port: 80
      targetPort: 8080
~~~

Để hai Services có endpoints, **hai Deployments thực tế phải đặt đúng** labels `app` và `track` trên Pod template và dùng image digests stable/canary khác nhau theo release. Đây là đoạn cấu hình Service **minh họa**, không thay thế toàn bộ Deployment manifests.

Hai Services cho phép synthetic smoke test riêng cho hai track; chưa chia public traffic 95/5 nếu không có controller/route phía trước. Đối với Kubernetes Gateway API, một số implementations hỗ trợ `HTTPRoute.backendRefs.weight`; phải xác minh controller và version của cluster. Với ingress/service mesh khác, dùng cấu hình chính thức riêng.

### 9.4. Mọi entry path đều quan trọng

Canary 5% qua HTTP Gateway không kiểm soát các luồng bypass như:

- Batch workers/CronJobs chạy bản mới 100%.
- Message consumers đọc chung một queue.
- Internal callers gọi trực tiếp PodIP hoặc Service khác.
- Background jobs và webhooks.
- Cache/shared database messages được xử lý bởi cả hai phiên bản.
- Admin/debug APIs hoặc gRPC/streaming ngoài edge route.

Inventory và kiểm soát theo **flow thực**. Một bản vá thư viện network có thể chỉ bị tác động bởi worker path, không phải frontend route.

## 10. Argo Rollouts và progressive delivery controller

### 10.1. Argo Rollouts không có sẵn trong Deployment

Argo Rollouts là một **controller và CRD bổ sung**. Nó hỗ trợ steps như `setWeight`, `pause` và tích hợp traffic routing/analysis theo provider. Trước khi dùng:

1. Xác minh CRD/controller hiện diện và khỏe.
2. Kiểm tra version và RBAC quyền thay Services/routes.
3. Xác minh traffic router support `stableService` và `canaryService`.
4. Kết nối metrics provider, test query và error/failure behavior.
5. Thiết lập ngưỡng tự động abort và manual approval phù hợp.

### 10.2. Rollout YAML minh họa

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  replicas: 10
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - containerPort: 8080
  strategy:
    canary:
      steps:
        - setWeight: 10
        - pause: {duration: 5m}
        - setWeight: 25
        - pause: {duration: 10m}
        - setWeight: 50
        - pause: {}
~~~

Đoạn ví dụ **không cấu hình `trafficRouting` hay AnalysisTemplate**, do đó canary weight **chỉ là xấp xỉ theo tỷ lệ replicas**; không dùng như cam kết tỷ lệ request. Các probes/security context/limits đã lược bỏ để minh họa CRD, phải bổ sung trước khi chạy. Chỉ áp lên cluster lab có Argo Rollouts controller tương thích; không áp nguyên văn lên namespace sản xuất.

### 10.3. Traffic routing chính xác hơn cần nhiều thành phần

Một triển khai canary đo theo requests cần:

- Stable Service và Canary Service.
- Ingress, Gateway API, service mesh hoặc routing provider có weighted traffic support.
- Controller được cấp quyền cập nhật routes và đọc metrics.
- Phân vùng cohort/session khi hành vi stateful.
- Metric queries theo release track và time window; hard-gate security tests.
- Đường hủy (`abort`) đưa route trở lại stable **an toàn**, chưa kể dữ liệu đã ghi.

Ngay cả khi controller cấu hình weight 5%, tỷ lệ requests quan sát được có thể sai khác do sample nhỏ và long-lived sessions. Xác minh từ telemetry per-track chứ không dựa chỉ vào desired CRD.

### 10.4. Các mốc có điều kiện

~~~text
Gate 0: source + artifact + signature + admission PASS
Gate 1: synthetic requests/negative security tests PASS
Gate 2: 5% cohort for sufficient observation, no hard fail
Gate 3: 25% traffic, stable/canary SLI comparison PASS
Gate 4: 50% traffic, error-budget and resource budget PASS
Gate 5: promote 100%; fleet-wide digest verification

At any gate:
  unauthorized data access -> ABORT and contain
  untrusted image/policy drift -> ABORT
  high error/latency regression -> PAUSE/ABORT
  sample too small -> HOLD/INCONCLUSIVE, not PASS
~~~

Các tỷ lệ và thời gian là **giá trị học tập**, không phải SLO mặc định. Lựa chọn theo nguy cơ, traffic, impact, owner và yêu cầu bảo mật.

## 11. Canary metrics, thống kê sơ bộ và security gates

### 11.1. Ma trận tín hiệu

| Lớp | Tín hiệu | Câu hỏi |
|---|---|---|
| Rollout | updated/ready/available Pods, revision, events | Controller đã triển khai/tiến triển chưa? |
| Functional | success, 5xx, timeout, retries | Có regression theo endpoint hoặc client không? |
| Performance | p50/p95/p99 latency, CPU, memory, OOM, throttling | Tải thực tăng bất thường? |
| Capacity | queue lag, DB connections, HPA backlog, node scheduling | Surge/scale có thiếu headroom không? |
| Business | checkout/order success, duplicate writes | Thành công HTTP có phản ánh giao dịch đúng không? |
| Security | authz negative tests, secret leakage, runtime policy, TLS | Boundary có bị nới rộng sau patch không? |
| Remediation | Pod imageID/digest, SBOM/CVE applicability | Còn Pod đang chạy artifact dễ tổn thương không? |
| Data | schema migration, queue compatibility, idempotency | Old/new cùng tồn tại có an toàn không? |

### 11.2. Baseline và sample size

Một canary nhận năm requests đều thành công **không chứng minh** bản vá an toàn. So sánh với stable cùng khoảng thời gian và cùng route/tenant class; giữ đủ sample size, có traffic thực/peak đủ ý nghĩa, biết error budget và yêu cầu security hard gates.

Quyết định có thể ở ba trạng thái: `PASS`, `FAIL` hoặc **`INCONCLUSIVE`**. Không có metrics hoặc sample quá nhỏ phải HOLD/ESCALATE, không tự cho qua.

### 11.3. Ví dụ tính 5xx

~~~text
Stable:
  Requests: 18000
  5xx:         36
  Ratio: 36/18000 = 0.20%

Canary:
  Requests: 1000
  5xx:        15
  Ratio: 15/1000 = 1.50%

Absolute increase: 1.30 percentage points
Relative multiple: 7.5x
~~~

Đây là phép tính minh họa, **không phải** kiểm định thống kê đầy đủ; còn cần confidence, sample bias, route mix, workload mix, upstream health và thời gian. Nếu vượt hard guardrail đã thống nhất, pause/abort theo runbook ngay.

### 11.4. Security thường là hard gate

Không chờ “đủ 10.000 requests” khi phát hiện:

- Tenant A truy cập được dữ liệu của tenant B.
- Pod dùng IAM principal/ServiceAccount hoặc securityContext trái duyệt.
- Image digest/chữ ký/provenance không đúng bản sửa.
- Token/secret/PII bất ngờ xuất hiện trong logs hoặc egress.
- NetworkPolicy bị mở CIDR rộng hoặc TLS validation bị tắt.
- Admission bypass, runtime host mount/socket access trái policy.

Các negative tests phải dùng synthetic identities/resources được cấp quyền, không khai thác dữ liệu production.

### 11.5. Metric labels không được tạo cardinality bùng nổ

Nên phân loại `service`, `version`/digest rút gọn, `route`, `status` và `environment`; tránh gắn raw JWT, email, user ID, full URL/query, Pod UID cho mọi application metrics làm bùng cardinality và lộ dữ liệu. Pod UID/image digest có thể nằm ở inventory/logs riêng để correlation.

## 12. DB/schema, queue và feature flags trong thời gian hai phiên bản cùng chạy

### 12.1. Expand → migrate → contract

Giả sử ứng dụng đổi trường `customer_name` thành `customer_display_name`:

1. **Expand:** thêm field/cột mới, giữ field cũ.
2. **Readers:** bản mới đọc được cả hai; bản cũ vẫn đọc field cũ.
3. **Backfill:** chuyển dữ liệu lịch sử theo batch có checkpoint.
4. **Dual write/read** (khi cần): quản lý xung đột, idempotency và eventual consistency.
5. **Canary:** giữ old/new cùng truy cập schema hợp lệ.
6. **Promote:** toàn bộ consumers/readers được kiểm chứng.
7. **Contract:** chỉ xóa field cũ sau khi hết callers và đã có recovery plan.

Không chạy destructive schema migration trước khi bản cũ ngừng phụ thuộc. Audit data migration tách khỏi rollout Pod.

### 12.2. Rollback binary không tự đảo dữ liệu

`kubectl rollout undo` có thể đổi Deployment Pod template về revision cũ còn lưu, nhưng **không rollback** database schema, dữ liệu đã ghi, message formats, cache, object mutations, certificate/key rotation hoặc external API side effects. Những phần đó cần backup/compensation/forward fix theo thiết kế.

### 12.3. Queue consumers và idempotency

Trong canary, nhiều consumers có thể chia nhau queue và nhận tỉ lệ jobs khác hẳn HTTP traffic weighting. Các jobs có thể retry/được phân phối lại; dùng idempotency key, deduplication, event schema compatibility, DLQ và monitoring lag. Không coi Gateway 5% là 5% queue jobs.

### 12.4. Feature flag khác vá lỗ hổng

Tắt feature dễ khai thác có thể là mitigation tạm thời nhưng không loại bỏ package dễ tổn thương khỏi image. Dùng kill switch có audit/expiry và tiếp tục rebuild/triage/verify artifact. Một feature flag không thay đổi kernel/base-image CVE.

## 13. HPA, PDB, capacity và placement trong rollout

### 13.1. Horizontal Pod Autoscaler

HPA điều chỉnh `replicas` theo metrics, nên số Pods stable/canary và khả năng surge có thể thay đổi khi tải tăng. Cần kiểm tra HPA target, min/max replicas, metrics, CPU requests, autoscaling latency và việc controller có cạnh tranh với thao tác scale thủ công hay không. HPA **không kiểm soát chính xác phần trăm HTTP requests** tới canary.

### 13.2. PodDisruptionBudget

PDB giới hạn một số voluntary evictions thông qua **Eviction API**, ví dụ `kubectl drain`, **không trực tiếp giới hạn rolling upgrade của Deployment**. Deployment dùng `maxSurge` và `maxUnavailable`; không dùng PDB làm bằng chứng rollout chắc chắn giữ mức available tối thiểu trong mọi trường hợp.

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: orders-api
~~~

Với ví dụ 6 replicas, PDB đặt mức tối thiểu 5 Pods available cho những evictions thuộc phạm vi nó quản lý. PDB không chặn mọi Pod deletion, node crash hay application rollout; không tạo nhiều PDB có selectors chồng nhau trên một Pod.

### 13.3. Topology và placement

Nếu cả 6 Pods chạy cùng node, một node failure có thể làm mất toàn bộ service bất kể `maxUnavailable=0`. Dùng topology spread/anti-affinity, failure zones và node pools theo SLO; nhưng rule placement quá chặt có thể làm new Pods Pending. Phải đo capacity headroom, scheduling và topology availability trước khi roll.

### 13.4. Resources và terminating Pods

`maxSurge: 1` đòi thêm capacity cho một Pod nhưng old Pods terminating, image pulls/decompression, sidecars, storage initialization, security agents và CPU throttling có thể tiêu thụ thêm. Theo dõi quota, ephemeral storage, memory requests, registry bandwidth và node utilization. Đừng coi công thức maxSurge là trần tuyệt đối của mọi resource hoặc số Pods còn terminating.

### 13.5. Một replica duy nhất

`replicas=1` và surge một Pod có thể tạo overlap. Nhưng application có exclusive volume/lock, DB writer singleton hoặc license không cho song song old/new. Nếu kiến trúc không hỗ trợ overlap, cân nhắc `Recreate`/maintenance window, giải pháp active/passive hoặc thay kiến trúc; không tuyên bố zero-downtime chỉ bằng manifest.

## 14. Không phải workload nào cũng dùng Deployment

### 14.1. StatefulSet

StatefulSet có stable identities, persistent volumes và rollout order/partition semantics riêng. Cập nhật DB/broker cần bảo đảm quorum, leadership handoff, backup, protocol/schema compatibility và replication lag. Hoàn nguyên image không tự hoàn nguyên data.

### 14.2. DaemonSet

DaemonSet có thể chạy CNI, storage, log collector hoặc security sensor trên các nodes. Rolling DaemonSet cần kiểm tra node coverage, security agent continuity, kernel/CRI compatibility, network path và rollback theo docs nhà cung cấp. Một lỗi CNI có thể ảnh hưởng toàn cluster chứ không chỉ service đang sửa.

### 14.3. CronJob/Job

Đổi Deployment không cập nhật CronJob hoặc các Jobs đã khởi tạo. Jobs đang chạy thường không đổi image giữa chừng. Tìm tất cả workload dùng affected digest, quyết định job nào có thể hoàn tất, retry, checkpoint, recreate an toàn; tránh thực thi công việc lần hai gây side effects.

### 14.4. Host/kernel/CRI patch khác image patch

Nếu CVE nằm ở host kernel, container runtime hoặc CNI, chỉ rebuild application image chưa khắc phục. Node remediation cần:

1. Vá canary node và ghi OS/runtime/node image version.
2. Cordon/drain theo **Eviction API** khi phù hợp; tôn trọng PDB và storage policy.
3. Bảo đảm capacity cho Pods chạy lại và phân bổ qua failure zones.
4. Kiểm chứng workload và node-agent health trên nodes đã vá.
5. Xác nhận old vulnerable nodes đã được thay thế/cô lập.

Không chạy `kubectl drain` hoặc restart production nodes chỉ để thực hành. Control-plane/add-on upgrades cần playbook riêng.

## 15. Cổng kiểm chứng bảo mật trước, trong và sau mỗi làn rollout

### 15.1. Trước deploy: artifact, policy và runtime intent

| Gate | Positive evidence | Negative evidence |
|---|---|---|
| Image digest | Target digest khớp chữ ký, SBOM và provenance | Artifact ngoài allowlist bị từ chối |
| Vulnerability remediation | Finding đã được triage và patch đúng dependency/OS layer | Affected digest cũ không được promote |
| Pod security | Non-root, seccomp, drop capabilities theo baseline | Privileged/hostPath/mount ngoài scope bị chặn |
| Workload identity | Đúng KSA, token audience và cloud principal | KSA lạ không đọc được protected resource |
| Network | Chỉ kết nối tới peers/ports đã phê duyệt | Cross-namespace/external egress bị DENY |
| Secrets | Runtime injection, rotation, không leak log | Old/revoked credential không còn hiệu lực |
| Admission | Policy controller thấy digest + config đúng | Images không ký/không hợp lệ bị reject |

### 15.2. Trong canary: bảo vệ traffic thật

- Không gửi production requests trước khi internal synthetic tests đạt.
- Dùng synthetic tenants với positive/negative authorization tests và xem audit.
- Kiểm tra TLS validation, gateway auth, WAF/mesh rules và gắn canary release identity.
- Xác minh imageID của canary Pod, node architecture, securityContext và IAM principal.
- Theo dõi egress, unexpected exec/child processes, secret access và network anomalies.
- Nếu một security hard gate fail, không chờ sample lớn hơn mới dừng.

### 15.3. Sau promote: kiểm kê toàn scope

“Deployment 6/6 Available” chưa chứng minh:

- Old ReplicaSet đã về 0 Pods hay chưa.
- Standalone Pods, Jobs/CronJobs, DaemonSets, StatefulSets, node pools khác còn dùng affected image không.
- Sidecar/init containers còn dependency CVE không.
- Platform-specific manifest/imageID trên mọi OS/arch đã đúng target chưa.
- Canary route/header/feature flag override đã được dọn chưa.
- Legacy workloads ở namespace/cluster/region khác có được liệt kê không.

Không xóa artifact cũ hoặc forensic evidence khi cần giữ audit; áp deny-deploy/quarantine cho vulnerable digest có thể tốt hơn delete ngay. Đóng ticket chỉ khi remediation scope, exceptions và chủ sở hữu được ghi rõ.

### 15.4. Không khai thác production để kiểm chứng CVE

Ưu tiên dependency version proof, vendor advisory, build attestation, static/dynamic tests trong lab được phép, scanner và runtime digest inventory. Với lỗ hổng RCE/auth bypass/deserialization, không bắn exploit thử vào production. Nếu cần PoC, phải có sandbox cô lập và dữ liệu giả.

## 16. Quan sát Deployment, ReplicaSet và digest đang chạy

### 16.1. Lệnh chỉ đọc

~~~bash
kubectl -n rollout-lab get deploy orders-api -o wide
kubectl -n rollout-lab describe deployment orders-api
kubectl -n rollout-lab get replicaset -l app=orders-api -o wide
kubectl -n rollout-lab get pods -l app=orders-api -o wide
kubectl -n rollout-lab rollout history deployment/orders-api
kubectl -n rollout-lab rollout status deployment/orders-api --watch=false
kubectl -n rollout-lab get events --sort-by=.metadata.creationTimestamp
~~~

`rollout status --watch=false` chụp trạng thái nhất thời, không chứng nhận SLO hoặc security. Khi có nhiều lần rollout liên tiếp, dùng `--revision=N` nếu version `kubectl` hỗ trợ để tránh trộn kết quả hai release.

### 16.2. Desired image khác observed image ID

~~~bash
# Desired Pod template, chưa chứng minh Pod hiện chạy:
kubectl -n rollout-lab get deployment/orders-api \
  -o jsonpath='{.spec.template.spec.containers[0].image}'

# Runtime evidence theo Pod/container:
kubectl -n rollout-lab get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
~~~

Trường `status.containerStatuses[*].imageID` được CRI/containerd/provider biểu diễn khác nhau. Với OCI multi-architecture, index digest và platform manifest digest có thể khác. Phải ghép release index/manifest, registry và node OS/arch; không so sánh hai chuỗi theo giả định sai. Nếu Pod có sidecars hoặc init containers, kiểm tra **từng** image thay vì chỉ container đầu tiên.

### 16.3. Mẫu evidence

~~~text
change_id:          CHG-EXAMPLE-124
environment:        production
cluster_namespace:  <approved context>
deployment_rev:     <number>
approved_image:     sha256:<index digest>
observed_image_ids: <per-Pod/per-container list>
old_digest_found:   YES | NO | UNKNOWN
rollout_status:     PASS | FAIL | INCONCLUSIVE
security_gates:     <test IDs, outcomes>
canary_metrics:     <dashboard and time window>
exceptions:         <owner/expiry>
closure_owner:      <authorized reviewer>
~~~

Logs/evidence phải redacted; không copy Kubernetes Secrets, JWT, cloud tokens hoặc customer payload vào ticket.

## 17. CI/CD, GitOps và quyền hạn trong quá trình khắc phục

### 17.1. Đường triển khai có kiểm soát

~~~text
Source patch PR -> trusted build -> immutable image digest
    -> SBOM + scan/triage + signature/provenance
    -> sandbox integration/security tests
    -> GitOps manifest PR + admission/policy review
    -> canary or rolling rollout
    -> functional/security/SLO gates
    -> promote or abort
    -> observed Pod digest inventory
    -> old image deployment prevention + finding closure
~~~

### 17.2. Tách vai trò

| Vai trò | Nên làm | Không nên tự có quyền |
|---|---|---|
| Builder CI | Rebuild, attest, sign, push repo scope | Read production data/IAM admin |
| Release controller | Update workloads, routes, đọc metrics | Unrestricted cluster-admin |
| Security reviewer | Verify signatures, CVE applicability, admission | Bỏ gate ngoài change process |
| SRE | Observe, pause, abort, rollback theo runbook | Ghi secrets hoặc sửa registry tags không audit |
| Application owner | Schema, business tests, feature flags | Tùy ý thay node kernel/CNI |

### 17.3. GitOps và emergency changes

`kubectl rollout undo` có thể bị GitOps controller ghi đè để đưa cluster trở lại desired manifest chứa bản lỗi. Khi khẩn cấp:

1. Xác định controller nguồn sự thật (Argo CD/Flux/Helm/operator).
2. Theo emergency change process, commit rollback/hotfix hoặc tạm dừng đúng reconciliation nếu được phép.
3. Đối chiếu revision/digest trước/sau, ghi approver và incident ID.
4. Sau ổn định, cập nhật desired manifest khớp cluster và verify automation không tái triển khai affected image.
5. Không quên kiểm tra data migration và old-vulnerable-image policy trước khi rollback.

### 17.4. Một màu xanh trong CI không đủ

CI chỉ xác nhận những tests đã được chạy trong môi trường đó. Phê duyệt release còn cần Platform/SRE/Security/Data owner đánh giá network, IAM, capacity, persistent storage và incident impact. Không gom tất cả thành một nút “CI passed” rồi đóng remediation ticket.

## 18. Rollback an toàn: sửa lỗi mới nhưng không khôi phục lỗ hổng cũ

### 18.1. Vì sao `rollout undo` không phải lời giải chung?

Kubernetes có thể quay lại Pod template của revision cũ, nhưng revision đó có thể:

- Vẫn chứa CVE ban đầu, thậm chí CVE đã bị khai thác.
- Không tương thích schema/data format vừa migrate.
- Dùng secret hoặc cert đã revoke.
- Không đáp ứng admission policy hiện tại.
- Dùng image tag mutable hiện không trỏ về bytes ban đầu.
- Thiếu registry permission hoặc artifact đã bị xóa/quarantine.

Do vậy phải **định nghĩa safe rollback target** trước khi deploy. Nếu không có safe target, ưu tiên **forward fix/hotfix và containment** thay vì rollback gây tái phơi lộ.

### 18.2. Ma trận quyết định

| Tình huống | Hành động ưu tiên | Kiểm tra |
|---|---|---|
| Canary có regression nhẹ, stable **không có critical vulnerability** | Giữ stable, abort canary, sửa và thử lại | Stable digest/permissions còn được duyệt |
| Canary có regression, stable vẫn có critical RCE đang exploited | Contain/giảm traffic, hotfix hoặc approved mitigation; không undo mù | Incident commander và risk owner chấp thuận |
| Bản mới làm hỏng schema không backward compatible | Dừng rollout, thực hiện data recovery/forward fix plan | Backup/restore/compensation readiness |
| Canary image signature/identity sai | Ngừng routing và isolate artifact/release | Evidence signature/policy/audit |
| Rollout stalled do ImagePullBackOff | Sửa registry/auth/artifact availability; không disable image verification | Kube events, image digest thật |
| SLO regression do capacity | Pause, tăng capacity/quota theo change approval, test lại | Không nới IAM/Pod privileges |
| Authz bypass ở canary | Abort ngay, giữ bằng chứng, đánh giá data exposure | Negative test DENY trở lại |
| Stable vẫn là phiên bản cũ có thể truy cập công khai | Chặn exploit path/giảm scope rồi triển khai safe fix nhanh | Time-to-remediate và residual risk |

### 18.3. Lệnh Kubernetes rollback trong **sandbox**

~~~bash
# READ-ONLY: xem revisions trước:
kubectl -n rollout-lab rollout history deployment/orders-api

# READ-ONLY: xem template của revision nếu còn lưu:
kubectl -n rollout-lab rollout history deployment/orders-api --revision=2

# MUTATING: chỉ dùng trên lab sau khi xét target an toàn:
kubectl -n rollout-lab rollout undo deployment/orders-api --to-revision=2

# READ-ONLY: xác minh sau undo:
kubectl -n rollout-lab rollout status deployment/orders-api --timeout=5m
kubectl -n rollout-lab get pods -l app=orders-api -o wide
~~~

Revision số 2 chỉ là ví dụ. Một số revision có thể không còn vì `revisionHistoryLimit` hoặc GitOps/controller làm việc khác. `rollout undo` cũng **không** tự rollback canary traffic routing do provider ngoài Deployment quản lý.

### 18.4. Rollback là một release mới cần verify

Sau khi undo/abort:

- Kiểm tra observed imageIDs và ReplicaSets, không chỉ `rollout status`.
- Kiểm tra router đã trả traffic về safe target, không còn canary requests.
- Kiểm tra schema, queue, cache, secrets và IAM tương thích.
- Kiểm tra SLO, negative security tests và audit logs.
- Đồng bộ desired GitOps state, vô hiệu hóa artifact lỗi trong release pipeline.
- Ghi residual vulnerability nếu phải tạm khôi phục image cũ theo quyết định khẩn cấp.

### 18.5. Không xóa bằng chứng để “dọn sự cố”

Giữ release artifacts, SBOM, provenance, Pod/ReplicaSet event snapshots, canary metrics, audit trails và data migration logs theo retention policy. Nếu có data breach, phân quyền forensic evidence và redact secrets. Sau điều tra mới quyết định quarantine/delete registry tags/digests.

## 19. Quy trình nghiệm thu sau triển khai theo thời gian

### 19.1. Các cột mốc

**T0 — Trước rollout:** Chốt finding scope, inventory affected workloads, release manifest/digest, security baseline, baseline SLO và rollback plan.

**T1 — Pod canary đầu tiên Ready:** Xác minh imageID, config, ServiceAccount, seccomp/privileges, NetworkPolicy, synthetic smoke và negative tests.

**T2 — Canary traffic:** So sánh canary/stable metrics theo đúng request class, theo dõi errors, logs/egress/identity anomalies; hold nếu sample không đủ.

**T3 — Promote:** Xác minh rollout revision/route và tất cả Pods serving traffic.

**T4 — Fleet sweep:** Tìm mọi Deployment/DaemonSet/StatefulSet/Job/CronJob/standalone Pod/node còn artifact hoặc vulnerability cũ.

**T5 — Observation window:** Theo dõi một khoảng đã xác định để bao phủ background tasks, peak traffic và job schedules.

**T6 — Closure:** Lưu evidence, exceptions, owner, risk acceptance còn lại và cam kết ngăn tái deploy artifact cũ.

### 19.2. Post-deploy verification matrix

| Câu hỏi | Cách kiểm chứng | PASS khi |
|---|---|---|
| Workload dùng đúng bản sửa? | Target digest + Pod/container imageID + platform | Mọi workload trong scope dùng approved artifacts |
| Pods phục vụ ổn định? | Available/Ready, restarts, events, SLO | Không còn rollout stall/critical regression |
| Lỗ hổng đã được xử lý? | Advisory, dependency version, SBOM, scan, sandbox regression | Có bằng chứng phù hợp cho CVE và workload |
| Cấu hình bảo mật giữ nguyên? | Admission policy, Pod spec, runtime inspection | Không có privileged/KSA/network drift |
| Chính sách xác thực đúng? | Authn/authz positive và negative tests | Không có unauthorized access |
| Secret/identity phù hợp? | Secret rotation, cloud IAM audit, logs | Không dùng old credential hoặc principal ngoài scope |
| Dữ liệu tương thích? | Migration status, backfill, errors, idempotency | Không gây corruption/duplicate writes |
| Old workloads đã thoát? | All resource kinds, clusters, nodes, registry policy | Affected digest không còn ở nơi cần remediation |
| Rollback/forward fix ready? | Revision/digest inventory, data strategy | Đường khôi phục được xác minh |
| Monitoring tiếp tục? | Alert firing test, dashboard/retention | Có tín hiệu cho regression muộn |

### 19.3. Trạng thái kết luận

- **PASS:** Evidence đầy đủ, phạm vi đúng, không vi phạm security/SLO gates.
- **FAIL:** Có bằng chứng lỗi nghiêm trọng hoặc rollout chưa đạt; dừng/contain.
- **INCONCLUSIVE:** Thiếu quan sát, ít traffic, log mất, node chưa kiểm kê; giữ ticket mở và nêu rõ owner/due date.
- **EXCEPTION:** Có risk acceptance được ủy quyền, giới hạn phạm vi/thời gian; không giả dạng PASS.

### 19.4. Canaries có volume thấp

Đối với hệ thống ít request, khoảng 5% có thể cần rất lâu mới nhận được các route hiếm. Có thể tăng traffic có kiểm soát, dùng synthetic tests/tenant cohort, rehearsal ở staging với load giả, hoặc staged rollout theo namespace/region. Không rút ngắn kiểm chứng và tự suy an toàn từ vài health probes.

## 20. Quan sát hậu triển khai và tiêu chí cảnh báo

### 20.1. Các loại cảnh báo

| Alert | Nguồn | Hành động |
|---|---|---|
| Rollout stalled | Deployment condition/events | Pause, kiểm tra scheduling/pull/probes |
| New digest không match release | Pod imageID/inventory | Contain/reconcile đúng artifact |
| Canary 5xx/p95 vượt guardrail | Metrics per version/route | Hold/abort theo SLO |
| Restart/OOM spike | Kubelet/runtime metrics | Kiểm tra resource/app, không kill hàng loạt |
| Authz DENY biến thành ALLOW | Synthetic security tests/audit | Critical abort, incident response |
| Cloud IAM principal drift | Cloud audit/KSA mapping | Revoke/quarantine và điều tra |
| Unexpected egress/host access | CNI/EDR/runtime logs | Contain theo network/runtime policy |
| Old CVE digest vẫn serving | Fleet inventory/scan | Tiếp tục remediation, chặn tái triển khai |
| Argo analysis unavailable | Analysis provider/controller | Hold; không auto-promote mù |
| GitOps drift sau rollback | Git desired vs observed | Đồng bộ desired, không tự tái triển khai lỗi |

### 20.2. Ngưỡng minh họa — không phải SLO mặc định

~~~text
Release gates (SAMPLE ONLY):
  required_canary_requests:   >= 1000 relevant customer requests
  error_guardrail:            canary 5xx <= approved stable baseline + margin
  latency_guardrail:          p95 within approved tolerance
  restarts:                   no unexpected crash loop
  security_negative_tests:    100% expected DENY
  identity_drift:             0 unauthorized principals
  image_drift:                0 unexpected digests
  data_integrity:             0 known corruption/duplicate writes

If insufficient samples / missing observability:
  HOLD + page owner; do not mark PASS.
~~~

Con số 1.000 là ví dụ, không có giá trị thống kê phổ quát; threshold phải tính theo base error rate, minimum detectable change và impact. Đừng đổi guardrail trong lúc canary gặp lỗi để hợp thức hóa promote.

### 20.3. Khi nào cần manual approval?

Đặc biệt cân nhắc manual gate khi:

- Vá lỗi RCE đang bị khai thác trên đường public.
- Thay TLS/crypto/auth middleware và service identity.
- Có DB migration hoặc external side effects khó đảo.
- Chạy canary trên dữ liệu tài chính/PII/tenant nhạy cảm.
- Rollout node kernel/CRI/CNI hoặc admission policy chung.
- Việc rollback đưa trở lại một critical vulnerability đã xác định.

Manual gate có người chịu trách nhiệm không thay thế automated evidence.

## 21. Runbook khi canary hỏng, rollout kẹt hoặc lỗ hổng vẫn còn

### 21.1. Nhận dạng incident

| Loại | Dấu hiệu | Điều phải bảo vệ |
|---|---|---|
| Canary functional regression | 5xx/p95/business metric xấu đi | Availability, customer transactions |
| Security regression | Authz bypass, secret leak, IAM/NetworkPolicy drift | Data boundary, credentials, audit |
| Rollout stall | `ProgressDeadlineExceeded`, ImagePullBackOff, Pending | Capacity, baseline availability |
| Remediation incomplete | Affected digest còn ở Pods/Jobs/regions | Vulnerability exposure time |
| Node patch disruption | NodeNotReady, storage/network agent failure | Scheduling, cluster availability |
| Reconciliation drift | GitOps đưa digest lỗi quay lại | Desired vs observed state |
| Rollback unsafe | Old revision vulnerable hoặc schema không tương thích | Prevent reintroduction/excess data loss |

### 21.2. Trình tự ứng phó

1. **Freeze promotion:** Dừng tăng traffic/cập nhật mới qua controller, ghi revision/weight/route và incident start time.
2. **Triage mức độ:** Security hard fail, PII exposure, SLO budget, node failure hay thiếu metrics? Chọn incident commander/owner.
3. **Giữ bằng chứng:** Image digest, source provenance, Pod UIDs/nodes, admission results, routing state, canary metrics, Kube events, data migration history và audit logs.
4. **Contain:** Đưa traffic ra khỏi canary, cô lập workload/egress hoặc revoke credential theo playbook; hạn chế tác động tới stable users.
5. **Chọn rollback/forward fix:** Kiểm tra bản stable có vulnerable hay không; nếu có, ưu tiên mitigation + hotfix mới thay vì quay về trạng thái dễ khai thác.
6. **Khắc phục nguyên nhân:** Registry/auth/Pod scheduling/probe resource, application bug, IAM, image patch hoặc schema.
7. **Kiểm tra an toàn:** Smoke/negative tests, readiness, actual imageID, policy, routes và business consistency.
8. **Tiếp tục có kiểm soát:** Chỉ restart canary sau approvals, dữ liệu đo đủ và các hard gates PASS.
9. **Dọn rác có chọn lọc:** Dọn canary route/feature flag cũ nhưng giữ forensic artifacts theo retention.
10. **Postmortem:** Root cause, time-to-detect/time-to-contain, blast radius, affected image inventory và action items.

### 21.3. Mẫu incident decision record

~~~text
incident_id:       INC-EXAMPLE-89
detected_at_utc:   <RFC3339>
release_change_id: <approved ID>
service_scope:     <clusters/namespaces/kinds>
target_digest:     sha256:<approved value>
old_digest:        sha256:<previous value>
revision:          <observed>
traffic_weight:    <desired and observed>
affected_pods:     <UID/node list>
finding:           <CVE/config/security regression>
metrics_window:    <reference>
security_evidence: <redacted logs/test IDs>
data_migration:    <status/reversibility>
safe_rollback:     YES | NO | UNKNOWN
containment:       <owner/actions>
decision:          PAUSE | ABORT | ROLLBACK | FORWARD_FIX
follow_up:         <owner/date>
~~~

Không đưa Secrets, kubeconfig, tokens, full customer request payload hoặc compromised private keys vào record.

### 21.4. Khi không có safe rollback

Nếu stable bị CVE nghiêm trọng hoặc data migration đã phá backward compatibility, tổ chức có thể chọn:

- Tạm giới hạn entry point, block vulnerable route hoặc chuyển maintenance mode có kiểm soát.
- Khóa IAM/egress/feature có nguy cơ, giảm privilege trong thời gian hotfix.
- Triển khai **forward fix** dùng một digest mới đã kiểm chứng.
- Chuyển traffic sang một môi trường đã có bản sửa an toàn.
- Thực hiện restore/compensation dữ liệu theo DR plan nếu cần.

Đây là quyết định incident/risk management, không phải mệnh lệnh tự động mở quyền để hệ thống “chạy lại”.

## 22. Các bẫy thực tế khiến “deploy green” không đáng tin

### 22.1. Mutable tag và image pull policy

Một tag `latest` hay `release-current` có thể trỏ artifact khác nhau theo thời điểm/node cache. `imagePullPolicy: Always` không phải image verification policy và không đảm bảo CVE biến mất trên tất cả workloads. Dùng immutable digest, cập nhật Pod template, kiểm chứng imageID runtime và artifact provenance.

### 22.2. Rollout success không bao phủ sidecars

Một bản sửa library ở application container có thể không vá vulnerable sidecar, init container hoặc security agent. Phải inventory tất cả images trong Pod; một Pod có nhiều containers và image IDs riêng. Việc một container được sửa không chứng minh toàn Pod không còn CVE.

### 22.3. HPA thay đổi tỷ lệ canary không kiểm soát

Nếu 1 canary/19 stable được tạo thủ công, HPA scale stable xuống hoặc canary lên sẽ làm tỷ lệ endpoints đổi. Long-lived requests còn làm traffic share khác. Khi cần 5% users/request, dùng router theo weight/cohort với observability chứ không dùng phép chia replicas.

### 22.4. Readiness probe quá nông

`/healthz` chỉ trả 200 khi process đang chạy nhưng auth dependency, cache/schema warmup hoặc TLS trust chưa sẵn sàng. Kết quả Pod Ready và rollout complete nhưng các request quan trọng fail. Thiết kế readiness, startup và synthetic tests đại diện luồng thật.

### 22.5. Hỏng Registry/CI giữa release

Canary Pods đã pull image, nhưng new Pods sau đó ImagePullBackOff vì tag bị xóa, IAM hết quyền hoặc registry rate-limit. Không tắt signature verification hoặc mở registry quyền rộng chỉ để sửa. Giữ artifact availability, OCI digest immutability và fallback/registry mirror được phê duyệt.

### 22.6. Pipeline cho qua CVE vì database scanner cũ

Scanner có thể chưa cập nhật vulnerability feeds. Re-scan image lưu trữ khi có advisory mới, dùng vendor advisories/SBOM dependency inventory và theo dõi reintroduced vulnerabilities. “Không có finding” là quan sát theo thời điểm/tool coverage, không phải bằng chứng vĩnh viễn.

### 22.7. Quên namespace/cluster/region khác

Deployment chính đã lên digest mới, nhưng một DR cluster, CronJob, DaemonSet hoặc test endpoint public vẫn chạy image cũ. Closure yêu cầu fleet scope rõ, query inventory xuyên tất cả clusters và exceptions có owner/expiry.

### 22.8. Rollback tạo lại bản đã bị khai thác

Trong thời gian khắc phục CVE RCE, revert về image cũ có thể tái mở attack path. Phải đánh giá exploit exposure và business continuity, ưu tiên contain + safe hotfix/forward fix khi không có previous safe image.

### 22.9. Giữ canary route sau khi promote

Traffic router còn route header/cookie/tenant cohort tới bản test, hoặc GitOps manifest để lại canary Service. Kiểm tra route effective, DNS/proxy cache, Service selectors và cleanup controller. Không giả định canary đã ngừng chỉ vì ReplicaSet canary scale về zero.

### 22.10. Canary pass ở off-peak

Latency, HPA, queue lag và DB locks chỉ hỏng ở giờ cao điểm. Observation window phải bao phủ yêu cầu tải/luồng kinh doanh quan trọng hoặc có synthetic load tương ứng trong sandbox. Không coi quan sát 10 phút lúc rảnh là bảo đảm cho chu kỳ vận hành dài.

## 23. Bài thực hành an toàn (Lab A–N)

> **Quy tắc lab:** Mọi tình huống dùng **namespace/cluster sandbox**, image/digest hư cấu, synthetic traffic và tài nguyên không nhạy cảm. Không quét lỗ hổng/exploit production. Lệnh có `apply`, `set image`, `rollout undo`, `drain` hoặc thay routing là **lệnh thay đổi**; chỉ thực hiện trên tài nguyên lab được cấp quyền hoặc làm tabletop, không tự chạy ở production. Nếu không có cluster, hoàn thành lab bằng bảng quyết định, manifest review và expected outcomes; ghi `NOT EXECUTED` thay vì giả vờ đã test.

### Lab A — Từ CVE đến danh mục cần khắc phục

**Bối cảnh:** CVE ảnh hưởng base image digest `sha256:OLD`. Có 5 workload:

| Workload | Loại | Observed digest | Đã được review? |
|---|---|---|---|
| orders-api | Deployment, cluster A | `sha256:NEW` | Có |
| export-job | CronJob, cluster A | `sha256:OLD` | Chưa |
| batch-reports | Job đang chạy | `sha256:OLD` | Chưa |
| orders-api | Deployment, DR cluster B | `sha256:OLD` | Chưa |
| legacy-sidecar | Sidecar trong Pod | `sha256:OLD` | Chưa |

**Nhiệm vụ:**

1. Chỉ ra vì sao `orders-api` 6/6 Ready không thể đóng finding.
2. Xác định owner và remediation action riêng cho từng kind.
3. Phân biệt “desired digest trong manifest” với “observed imageID trên Pod”.
4. Thiết kế query/inventory bao phủ namespace/cluster và init/sidecar containers.
5. Lập điều kiện closure không còn affected **running workload** hoặc có exception được duyệt.

**Đáp án:** Chưa hoàn tất; CronJob, Job, DR Deployment và sidecar còn digest cũ. Jobs đang chạy cần quyết định checkpoint/retry/idempotency; update CronJob không làm Job đã tạo tự đổi image. Đừng chỉ nhìn một Deployment.

### Lab B — Gate kiểm tra artifact trước khi rollout

**Bối cảnh giả định:**

~~~text
Release X:
  source reviewed: YES
  digest pinned: YES
  SBOM: YES
  signature valid: YES
  signer matches trusted CI identity: YES
  scanner CVE fixed: YES
  security negative tests: PASS

Release Y:
  source reviewed: YES
  digest pinned: NO, uses mutable tag
  SBOM: UNKNOWN
  signature valid: YES (for a different digest)
  signer matches trusted CI identity: NO
  scanner CVE fixed: UNKNOWN
  security negative tests: NOT RUN
~~~

**Nhiệm vụ:**

1. Chọn release nào đủ điều kiện chuyển vào canary.
2. Liệt kê bằng chứng còn thiếu của Y.
3. Giải thích vì sao signature valid cho digest khác không cấp trust cho Y.
4. Phân biệt scanner “CVE not found” và chứng minh runtime đã thay image.
5. Tạo release manifest ghi source commit, digest, SBOM và approver.

**Đáp án:** X có thể đi tiếp nếu các gate runtime/capacity/compatibility khác đạt; Y phải HOLD/FAIL, không chuyển canary. Không ép pass bằng cách tắt signature/admission.

### Lab C — Tính `maxSurge` và `maxUnavailable`

Cho 4 cấu hình:

| Case | Replicas | maxSurge | maxUnavailable |
|---|---:|---:|---:|
| A | 10 | 25% | 25% |
| B | 6 | 1 | 0 |
| C | 3 | 0 | 33% |
| D | 1 | 1 | 0 |

**Nhiệm vụ:**

1. Tính max non-terminating Pods và min available theo rolling constraints.
2. Xác định cấu hình không hợp lệ hoặc không tiến triển.
3. Nêu vì sao terminating Pods có thể làm tiêu thụ resource vượt ngân sách tính danh nghĩa.
4. Với B, cần kiểm tra quota/node capacity gì trước rollout?
5. Một node chết trong lúc rollout thì công thức có bảo đảm availability không?

**Đáp án định hướng:** A surge=ceil(2.5)=3, unavailable=floor(2.5)=2, max danh nghĩa=13/min available=8. B max=7/min=6 nếu conditions tốt. C floor(3 × 0.33)=0, cả surge/unavailable bằng 0 nên cấu hình RollingUpdate **không hợp lệ**. D có thể overlap tới 2 Pods/min=1 nhưng không đảm bảo zero downtime vì app/state/network. Node failure ngoài update có thể phá availability.

### Lab D — Review Deployment YAML trước rolling update

Sử dụng manifest Mục 7 như bài đọc, **không áp nguyên văn**.

**Nhiệm vụ:**

1. Liệt kê namespace, KSA, app labels, container name, digest placeholder.
2. Giải thích `minReadySeconds`, `progressDeadlineSeconds` và ba probes.
3. Đánh giá `runAsNonRoot`, RuntimeDefault seccomp, drop capabilities, read-only rootfs.
4. Nêu missing prerequisites để Pod có thể start thực sự.
5. Giải thích vì sao `progressDeadlineSeconds` không tự rollback.
6. Trong cluster lab, có thể dùng lệnh validation không persist:

~~~bash
# Thay placeholder và đường dẫn manifest bằng tệp đã chuẩn bị trong lab.
kubectl -n rollout-lab apply --dry-run=server -f APPROVED_LAB_MANIFEST.yaml
kubectl -n rollout-lab diff -f APPROVED_LAB_MANIFEST.yaml
~~~

**PASS:** Manifest hợp schema/admission, có chênh lệch được review, không có policy bypass; nếu thiếu cluster/admission, ghi `NOT TESTED`. `kubectl diff` có thể trả exit code 1 khi có differences, không tự nghĩa validation fail.

### Lab E — Readiness và graceful termination

**Bối cảnh:** App startup mất 80 giây, gửi HTTP 200 từ `/live` sau 3 giây nhưng DB pool/cache chưa sẵn sàng; có requests streaming tối đa 25 giây.

**Nhiệm vụ:**

1. Thiết kế startupProbe đủ startup window, readiness chỉ PASS khi phục vụ an toàn.
2. Không để liveness restart Pod ở giây 15 khi startup đang bình thường.
3. Chọn termination grace đủ drain với headroom theo đo thực tế.
4. Kiểm tra idempotency cho requests bị retry.
5. Nêu kết quả mong đợi khi Pod được đánh dấu terminating và EndpointSlices đổi.

**Đáp án:** Ví dụ startupProbe periodSeconds 5, failureThreshold 24 tạo khoảng ~120s; readiness phản ánh app dependencies cần thiết; liveness không phụ thuộc DB shared outage. Grace/draining được đo, không suy một con số đủ cho mọi hệ thống.

### Lab F — Canary xấp xỉ vs traffic-weighted

**Bối cảnh:** Stable có 19 Ready Pods, canary 1 Ready Pod; một Service chọn cả hai. Một client gRPC tạo hai long-lived connections và gửi gần toàn bộ requests qua một connection.

**Nhiệm vụ:**

1. Tính tỷ lệ endpoints canary: 1/20 = 5%.
2. Có thể kết luận 5% requests hay 5% users không?
3. Nếu muốn 5% HTTP requests, cần những routing components và telemetry nào?
4. Nếu 1/20 canary bị NotReady, traffic canary còn khoảng bao nhiêu qua Service?
5. Nếu HPA tăng stable lên 39 Pods, endpoint ratio còn bao nhiêu?

**Đáp án:** 5% endpoints không bảo đảm request share. Nếu canary NotReady, thường không còn endpoint Ready canary; khi stable 39 + canary 1, ratio ≈ 2.5%. Dùng hỗ trợ weighted routing/cohort/observability để kiểm soát blast radius thực.

### Lab G — SLO canary: PASS, FAIL hay INCONCLUSIVE?

Cho các windows:

| Window | Stable customer requests | Stable 5xx | Canary requests | Canary 5xx | Security test |
|---|---:|---:|---:|---:|---|
| 1 | 18.000 | 36 | 1.000 | 15 | PASS |
| 2 | 18.000 | 36 | 6 | 0 | PASS |
| 3 | 18.000 | 36 | 2.000 | 6 | Cross-tenant DENY test **FAIL** |

**Nhiệm vụ:**

1. Tính ratio 5xx cho stable/canary ở từng window.
2. Window nào không đủ sample size để kết luận?
3. Window nào cần stop dù 5xx ratio chấp nhận được?
4. Nếu canary và stable nhận khác request classes, cần thêm phân nhóm nào?
5. Thiết kế policy gate có ba trạng thái PASS/FAIL/INCONCLUSIVE.

**Đáp án:** Stable 0.20%; window 1 canary 1.50% (regression cần so với guardrail); window 2 là INCONCLUSIVE vì chỉ 6 requests; window 3 canary 0.30% nhưng **security hard fail**, phải ABORT/CONTAIN. Không bỏ qua hard fail chỉ vì availability tốt.

### Lab H — Đối chiếu digest Docker artifact với Pod imageID

**Mục tiêu:** Phân biệt image reference, tag, OCI index và observed image manifest.

Trong lab có quyền đọc image:

~~~bash
# Read-only: Docker metadata local, tùy image đã pull.
docker image inspect APPROVED_IMAGE_REFERENCE \
  --format '{{.Id}} {{json .RepoDigests}}'

# Read-only: Pod image reference và observed runtime image IDs.
kubectl -n rollout-lab get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,ID:.status.containerStatuses[0].imageID'
~~~

**Nhiệm vụ:**

1. Phân biệt image ID trong Docker local store với registry RepoDigest và Pod CRI imageID.
2. Xác định node OS/arch và OCI index/manifest mapping khi là multi-arch image.
3. Liệt kê init/sidecar containers chưa được lệnh cột đơn kiểm kê.
4. Giải thích vì sao image tag `release-current` không đủ làm immutable evidence.
5. Thiết kế bảng expected/observed digest per Pod.

**PASS:** Có mapping Pod UID → node → container → observed image ID → approved release artifact; không đánh dấu false negative do khác format digest trên multi-arch.

### Lab I — HPA, PDB và update availability

**Bối cảnh:** Deployment có 6 replicas; strategy `maxSurge=1, maxUnavailable=0`; HPA có thể tăng tới 12 replicas; PDB yêu cầu `minAvailable=5`; node quota chỉ còn chỗ cho 0 Pods.

**Nhiệm vụ:**

1. Vì sao rollout có thể kẹt dù `maxUnavailable=0`?
2. PDB có bắt buộc Deployment rolling controller tôn trọng `minAvailable=5` không?
3. HPA thay đổi desired replicas trong lúc rollout ảnh hưởng capacity calculation thế nào?
4. Liệt kê steps kiểm tra quota, affinity, events, Pod Pending và autoscaler.
5. Đề xuất sửa capacity trong sandbox mà không giảm security policy.

**Đáp án:** Không đủ chỗ cho surge Pod nên rollout có thể không tiến triển. PDB chủ yếu áp cho voluntary Eviction API, không thay thế RollingUpdate strategy. Cần reserve headroom/node pool và hiểu HPA/PDB targets.

### Lab J — Security negative tests trước promote

**Bối cảnh:** Image mới đã vá CVE, `/ready` PASS. Team đã dựng hai synthetic tenants `tenant-a-lab` và `tenant-b-lab`, hai test object storage prefixes.

**Nhiệm vụ:**

1. Test user A đọc tài nguyên A → ALLOW.
2. Test user A đọc tài nguyên B → DENY.
3. Test Pod với sai KSA/cloud principal đọc approved resource → DENY.
4. Test NetworkPolicy chặn egress ngoài allowlist → DENY.
5. Test Pod có privileged/hostPath ngoài policy được admission reject.
6. Xác nhận không có JWT/cloud token hoặc PII trong logs.
7. Viết bảng test ID, expected, observed, timestamp, evidence owner.

**PASS:** Tất cả negative cases trả DENY như policy; nếu test bị block do thiếu permission của người kiểm thử, ghi INCONCLUSIVE chứ không tự khẳng định hệ thống an toàn. Không truy cập dữ liệu nhạy cảm thật.

### Lab K — Tabletop: rollback sẽ phục hồi CVE RCE

**Timeline hư cấu:**

~~~text
09:00 Stable v1 đang chạy, có critical RCE chưa patch.
09:15 Bản v2 đã patch RCE và qua supply-chain gate.
09:30 Canary v2 phát hiện 5xx tăng và DB schema incompatibility.
09:35 SRE đề xuất "kubectl rollout undo" ngay về v1.
09:40 Security báo có indicators of exploitation ở v1.
~~~

**Nhiệm vụ:**

1. Vì sao undo vô điều kiện có thể là sai?
2. Phương án contain giảm exposure tới endpoint có CVE là gì?
3. Làm sao giữ service khả dụng trong khi forward fix v2.1?
4. Cần data backup/compensation/schema strategy nào?
5. Ghi quyết định, approver, residual risk và verification gates.

**Đáp án định hướng:** Không auto quay về v1 còn exploitable. Incident commander cân bằng availability và exposure, áp authorized mitigation/traffic restriction, vá forward, kiểm tra dữ liệu, audit và có thể dùng maintenance mode. Nếu vẫn rollback vì business continuity, phải có explicit risk acceptance/containment/expiry, không ghi PASS bảo mật.

### Lab L — Expand/contract database và rollback

**Bối cảnh:** V2 thêm cột `new_status`, V1 chỉ biết `old_status`. Release engineer muốn xóa `old_status` ngay khi canary đạt 5%.

**Nhiệm vụ:**

1. Vẽ schema compatibility matrix cho V1 và V2.
2. Thiết kế expand → readers/writers transition → backfill → contract.
3. Quy định khi nào được drop old field.
4. Thử rollback binary giả lập sau migrate: phần nào có thể hỏng?
5. Thiết kế dữ liệu synthetic có duplicate events và idempotency keys.

**PASS:** Không drop old field khi V1 còn phục vụ hoặc có thể được dùng làm rollback; nếu rollback không khả thi, ghi forward-only recovery plan rõ.

### Lab M — Node patching và unattended workloads

**Bối cảnh:** Base image API đã vá nhưng vulnerability nằm trong node kernel ở một node pool; đồng thời có DaemonSet agent và một CronJob dùng digest cũ.

**Nhiệm vụ:**

1. Giải thích vì sao cập nhật Deployment image không sửa kernel CVE.
2. Lập node canary → drain/eviction/PDB → node replacement → health verification plan.
3. Đánh giá DaemonSet CNI/security agent continuity khi patch nodes.
4. Inventory CronJob template và Jobs hiện có, đề xuất remediation idempotent.
5. Ghi node OS/kernel/CRI versions, Pod placement và old-node retirement evidence.

**PASS:** Có scope đủ image/host/kinds và plan không làm hỏng quorum; lab tabletop, không drain node production.

### Lab N — Capstone: release remediation hoàn chỉnh

Bạn phụ trách một dịch vụ có 12 Pods, Redis cache, external object storage, một CronJob và HPA. Một base image CVE có bản vá nhưng library update đổi TLS behavior.

**Nhiệm vụ thiết kế:**

1. Scope finding: base image, sidecar, CronJob, DR regions và node dependencies.
2. Tạo target artifact theo digest, SBOM, scan/triage, signature/provenance.
3. Review Kubernetes securityContext, KSA/IAM, NetworkPolicy, probes và resource quotas.
4. Lập RollingUpdate strategy với số `maxSurge`/`maxUnavailable` được tính đúng.
5. Nếu cần canary 5% requests, chọn traffic router và xác định method đo observed weight.
6. Đặt synthetic TLS/authz tests cùng SLI/SLO threshold, sample floor, window và manual gate.
7. Thiết kế stable/new schema, cache keys, data compatibility và rollback safety.
8. Lập bảng Pod UID/imageID/cluster/node/arch để đối chiếu runtime.
9. Diễn tập abort, roll back có điều kiện hoặc forward fix khi CVE cũ vẫn critical.
10. Triển khai canary→promote trong sandbox có phê duyệt, hoặc ghi tabletop execution plan.
11. Fleet-wide query gồm Deployment, CronJob, Jobs, sidecar và DR cluster.
12. Viết closure report với `PASS/FAIL/INCONCLUSIVE` và exception owner/expiry.

**Đầu ra yêu cầu:** Change plan, manifest/revision diff, traffic map, dependency matrix, gate matrix, rollback decision tree, security test evidence và observed artifact inventory. **Không được** đánh dấu remediation hoàn thành chỉ dựa vào CI green hoặc Deployment Available.

## 24. Những ngộ nhận dễ gây thất bại khi khắc phục

| Ngộ nhận | Sự thật cần ghi nhớ |
|---|---|
| “Scanner đã không còn CVE nên remediation hoàn thành.” | Scanner chỉ đánh giá artifact theo feeds/coverage; cần xác minh affected workloads đang chạy digest mới. |
| “Build mới đã đẩy lên registry nên cluster đã được vá.” | Registry artifact và Pod runtime là hai trạng thái khác nhau. |
| “Đổi tag release-current luôn tải bytes mới.” | Mutable tag/cache/pull policies có thể gây khác biệt; dùng immutable digest. |
| “ImagePullPolicy Always xác minh nguồn gốc image.” | Nó không thay signature/provenance policy và không chứng minh patched image có hiệu lực. |
| “Deployment 6/6 Available chứng minh mọi thứ an toàn.” | Availability không bao gồm authz, CVE, data integrity hay workload khác trong scope. |
| “Một lần rollout restart tự vá base image.” | Nếu digest không đổi, image có thể vẫn vulnerable. |
| “Một Deployment update đủ để khắc phục mọi Job/DaemonSet.” | CronJob/Jobs/StatefulSets/DaemonSets và clusters khác phải được inventoried riêng. |
| “Canary 1 Pod trong 20 Pods nghĩa chỉ 5% khách hàng bị tác động.” | Chỉ xấp xỉ endpoints; traffic/user share phụ thuộc router, connection và sessions. |
| “Kubernetes Service có field canary traffic weight chuẩn.” | Service selector không có weighted request routing; dùng Gateway/mesh/ingress/controller hỗ trợ. |
| “Argo Rollouts được cài mặc định theo Kubernetes.” | Đây là controller/CRD bổ sung, cần config và lifecycle riêng. |
| “setWeight 5 luôn tạo đúng 5% requests.” | Nếu không có traffic router, xấp xỉ theo replicas; có router vẫn phải đo observed traffic. |
| “pause step của Argo tự kiểm tra metrics.” | Pause chỉ dừng tiến độ; analysis/metric gate cần cấu hình riêng. |
| “Một canary không có lỗi trong 5 requests đủ PASS.” | Không đủ sample, phải HOLD/INCONCLUSIVE. |
| “500 error giảm nên có thể bỏ qua tenant authz regression.” | Authz bypass là security hard fail; dừng ngay. |
| “Nếu Canary 5% có P99 tốt thì 100% chắc ổn.” | Load/performance không tuyến tính; phải kiểm tra saturation, peaks và capacity. |
| “maxUnavailable 0 bảo đảm zero downtime.” | Readiness/draining/node failures/app semantics còn có thể gây gián đoạn. |
| “maxSurge 1 nghĩa tổng Pod không bao giờ vượt desired + 1.” | Terminating Pods có thể còn tồn tại/tiêu tốn tài nguyên ngoài số surge danh nghĩa. |
| “Các tỷ lệ maxSurge/unavailable luôn làm tròn giống nhau.” | Surge làm tròn lên, unavailable làm tròn xuống. |
| “Nếu maxSurge=0 thì maxUnavailable cũng có thể bằng 0.” | Cả hai bằng 0 là cấu hình RollingUpdate không hợp lệ. |
| “progressDeadlineSeconds tự undo bản lỗi.” | Deployment chỉ đánh dấu failure condition; automation/owner phải quyết định. |
| “rollout status PASS nghĩa lỗ hổng đã hết trên tất cả nodes.” | Chỉ báo rollout controller theo object; phải kiểm observed imageID toàn scope. |
| “readiness 200 nghĩa authorization hoạt động đúng.” | Readiness không thay negative security tests. |
| “liveness probe càng nhiều dependency càng tốt.” | Nó có thể tạo restart storm khi backend chung lỗi. |
| “Old Pods bị terminate thì connections tự hết ngay.” | Connection draining, retries, EndpointSlice propagation và streaming còn cần xử lý. |
| “PDB sẽ chặn Deployment RollingUpdate làm giảm availability.” | PDB quản lý Eviction API, không điều phối trực tiếp app rolling upgrade. |
| “HPA không tác động đến canary ratio.” | Replicas thay đổi làm replica-based approximation biến động. |
| “Undo Deployment cũng undo database schema.” | Pod template rollback không đảo data/schema/queue/secret side effects. |
| “Rollback luôn là phương án an toàn nhất.” | Revision cũ có thể chứa CVE bị khai thác; cần safe-target decision. |
| “Trả traffic về stable là hết sự cố canary.” | Data writes, logs, caches, credentials, rollout routes và mixed versions có thể còn ảnh hưởng. |
| “GitOps sẽ tôn trọng mọi undo thủ công.” | Reconciler có thể phục hồi desired manifest chứa bản lỗi. |
| “Node kernel CVE có thể sửa chỉ bằng rebuild app image.” | Cần node/host/runtime patch và xác minh old nodes đã retired. |
| “Cập nhật image của CronJob cũng thay image trong Jobs đã chạy.” | Job template/running Jobs có lifecycle riêng. |
| “Một pod với nhiều containers chỉ cần kiểm app image.” | Sidecar/init/ephemeral images cũng có thể chứa affected dependency. |
| “OCI multi-arch image luôn có cùng imageID trên mọi node.” | Index digest và platform manifests có thể khác; cần mapping. |
| “Không thấy alert nghĩa là canary khỏe.” | Có thể telemetry thiếu hoặc sample quá ít; tình trạng UNKNOWN không phải PASS. |
| “Feature flag tắt endpoint chứng minh package CVE đã biến mất.” | Mitigation tạm thời không thay rebuilt artifact và inventory. |
| “Xóa vulnerable image digest là cách tốt nhất để đóng finding.” | Có thể phá forensic evidence/rollback; ưu tiên deny-deploy/quarantine theo retention. |
| “Run exploit trong production là cách xác nhận patch hiệu quả nhất.” | Dùng advisory/SBOM/regression lab và runtime inventory; không thử exploit production. |
| “Quyết định rollout chỉ thuộc developer.” | Cần phối hợp App, Security, SRE, Platform, IAM/Data owners theo impact. |
| “Rollback script luôn chạy được dù revisionHistoryLimit đã dọn lịch sử.” | Revision cũ có thể không còn; phải có safe artifact/release plan từ trước. |

## 25. Checklist trước, trong và sau bản vá

### 25.1. Triage và scope

- [ ] Có finding ID, mức độ nghiêm trọng, impacted component/OS layer và căn cứ vendor advisory.
- [ ] Xác định exploitability và threat model trong môi trường đang chạy.
- [ ] Inventory mọi workload kind, namespace, cluster, region, node architecture trong scope.
- [ ] Xác định sidecars/init containers, batch Jobs, CronJobs, DR/fallback workloads.
- [ ] Ghi old digest, base image, SBOM và release owner.
- [ ] Biết có lỗ hổng host kernel/CRI/CNI nào cần node patch riêng.
- [ ] Có containment tạm thời nếu không thể patch ngay.
- [ ] Có risk owner và deadline cho mọi exception.

### 25.2. Artifact và policy preflight

- [ ] Rebuild từ source commit review và builder được tin cậy.
- [ ] Base image/dependency patch đúng version/CVE.
- [ ] Có SBOM và scanner hỗ trợ hệ điều hành/package thực tế.
- [ ] Quét lại/triage finding, không đánh dấu không còn CVE chỉ vì feeds thiếu.
- [ ] Image được pin digest (kể cả OCI index/platform mapping khi cần).
- [ ] Signature/provenance đúng artifact và trusted release identity.
- [ ] Không nhúng credential vào image layers, ARG/ENV/log.
- [ ] Admission/enforcement không bị tắt hoặc nới ngoài change.
- [ ] Pod security context, Linux capabilities/seccomp/LSM và RBAC đúng baseline.
- [ ] KSA/cloud IAM, Secret rotation và NetworkPolicy được kiểm thử.

### 25.3. Chọn chiến lược và capacity

- [ ] Chọn RollingUpdate, canary, blue/green, recreate phù hợp threat model.
- [ ] Tính maxSurge làm tròn lên và maxUnavailable làm tròn xuống.
- [ ] minReadySeconds, startup/readiness/liveness probes và progress deadline phù hợp.
- [ ] Có termination/draining/idempotency và health check cho long requests.
- [ ] Node capacity, quota, HPA, PDB, topology và scheduling đã review.
- [ ] Nếu cần traffic percent, có router hỗ trợ và observed-traffic telemetry.
- [ ] Stable và canary Services/routes/labels không bị nhầm.
- [ ] Mọi entry points (HTTP, gRPC, queue, cron, internal calls) được inventory.
- [ ] Stable/new schema, cache, queue, DB migration/backfill tương thích.
- [ ] Safe rollback target có được xác định; forward-fix plan nếu không.

### 25.4. Canary gates

- [ ] Synthetic positive tests cho các luồng kinh doanh quan trọng đạt.
- [ ] Negative authz tests (cross-tenant/resource outside scope) trả DENY.
- [ ] Không có secret/token/PII leak vào logs hay egress ngoài scope.
- [ ] Pod canary observed imageID đúng approved artifact.
- [ ] Runtime security policy, KSA/IAM và NetworkPolicy không drift.
- [ ] Canary/stable metrics phân tách theo track, route, environment và request class.
- [ ] Error rate, tail latency, restarts/OOM, queue lag và business metrics được đo.
- [ ] Minimum sample/window phù hợp; thiếu dữ liệu phải INCONCLUSIVE/HOLD.
- [ ] Security hard fail tự abort/contain theo incident plan.
- [ ] Có người trực, quyền pause/rollback và ngưỡng dừng phê duyệt từ trước.

### 25.5. Sau promote

- [ ] Deployment rollout condition và observed Ready/Available khớp expectation.
- [ ] Tất cả Pods trong scope đã chạy approved digest/platform manifest.
- [ ] Old ReplicaSet không còn serving; standalone/Job/CronJob/sidecar đã được xử lý.
- [ ] Không còn route/header/sticky cohort tới bản canary ngoài kế hoạch.
- [ ] Node patches/host runtime đã xác minh nếu CVE thuộc host layer.
- [ ] Data schema/backfill, business writes và cache consistency đã kiểm.
- [ ] GitOps desired state khớp trạng thái chạy, không tự khôi phục image lỗi.
- [ ] SLO được quan sát đủ peak/background windows đã định.
- [ ] Re-scan/inventory không còn affected running digest hoặc có exception được duyệt.
- [ ] Bảo toàn forensic evidence, SBOM, signatures, change logs và audit.
- [ ] Registry deny-deploy/quarantine và retention xử lý artifact cũ phù hợp.
- [ ] Closure report PASS/FAIL/INCONCLUSIVE, owner, timestamp và evidence links hoàn chỉnh.

### 25.6. Duy trì sau bản vá

- [ ] Có recurring registry/cluster rescan khi CVE feeds/advisories thay đổi.
- [ ] Theo dõi image provenance drift, policy drift và vulnerable image reintroduction.
- [ ] Test rollback/forward-fix và DR theo lịch trên môi trường an toàn.
- [ ] Canary metrics queries, AnalysisTemplate và alert pipeline được test khi thay version/provider.
- [ ] CI/CD identities không có quyền vô hạn; emergency changes có audit và expiry.
- [ ] Tracing/log retention bảo vệ dữ liệu và đủ phục vụ incident investigation.
- [ ] Phân tích postmortem nếu rollout thất bại hoặc finding tái xuất hiện.

## 26. Tổng kết và mô hình quyết định

**Canary, RollingUpdate và hậu kiểm không chỉ là cách giảm downtime khi phát hành ứng dụng; trong DevSecOps chúng là cơ chế chuyển một bản vá đã kiểm tra thành trạng thái runtime có thể chứng minh được.**

1. **Nhận diện đúng phạm vi:** Lỗ hổng có thể nằm trong image, dependency, kernel/CRI, network policy, IAM hoặc secret; không dùng cùng một thao tác rollout để chữa mọi nguyên nhân.
2. **Cố định artifact:** Source commit → trusted builder → digest → SBOM/scan → signature/provenance phải nối tới đúng bản runtime.
3. **RollingUpdate kiểm soát Pods:** `maxSurge`, `maxUnavailable` và readiness hỗ trợ thay dần replica, không kiểm soát chính xác tỷ lệ người dùng và không tuyệt đối bảo đảm zero downtime.
4. **Canary kiểm soát rủi ro theo traffic/cohort:** Replica split chỉ xấp xỉ; dùng router/analysis controller khi cần weight/metrics đáng tin, và đo traffic thực tế.
5. **Không dùng HTTP 200 thay thế security gates:** Cross-tenant DENY, IAM/KSA, NetworkPolicy, secrets, image trust, hardening và data integrity phải được kiểm tra riêng.
6. **HPA/PDB/topology/capacity tác động quá trình rollout:** PDB không trực tiếp điều phối Deployment RollingUpdate, surge cần headroom, node updates có playbook riêng.
7. **Mixed versions và dữ liệu là điểm khó:** Old/new cùng chạy đòi compatibility; rollback binary không tự hoàn nguyên schema, queues, writes hay credentials.
8. **Rollback phải xét độ an toàn của bản cũ:** Khi old revision còn critical CVE, cần containment/forward fix và quyết định risk rõ, không tự undo mù.
9. **Hậu kiểm phải nhìn observed state:** Pod imageID theo node/architecture, ReplicaSets, Job/CronJob, sidecars, regions và các workloads bị bỏ quên.
10. **Đóng remediation theo bằng chứng:** SLO windows, positive/negative tests, audit, vulnerability scope, old digest prevention, exceptions và owner — không chỉ pipeline xanh.

### Mẫu quyết định ngắn cho người trực

~~~text
Is release artifact trusted and patched?
  NO -> HOLD.

Are all runtime security gates satisfied?
  NO -> ABORT / CONTAIN.

Is canary data sufficient and SLO within guardrail?
  NO / UNKNOWN -> HOLD, gather evidence.

Is it safe to run old and new versions together?
  NO -> redesign migration or choose controlled cutover.

Can we safely rollback if new version fails?
  YES -> prepare tested rollback.
  NO -> prepare containment + forward-fix path.

After promotion, are all affected workloads on approved digests?
  NO / UNKNOWN -> remediation remains OPEN.
  YES + security/SLO/data checks PASS -> submit closure evidence.
~~~

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi nghiệm thu phải là: **“Bản sửa nào đã được ký và kiểm chứng; có đúng các Pods/nodes/workloads đang chạy bản sửa đó; canary/rolling có giới hạn được tác động; các kiểm thử bảo mật và dữ liệu có đạt; và nếu phải dừng hoặc hoàn nguyên, chúng ta có vô tình khôi phục lỗ hổng cũ không?”**

## Tài liệu tham khảo chính thức

1. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): ReplicaSets, rolling strategy, pause/resume, status conditions, revision và rollback.
2. [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): update, maxSurge/maxUnavailable, rollout status, progress deadline.
3. [Kubernetes — Deployment API reference](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/): semantics `minReadySeconds`, `progressDeadlineSeconds`, rolling fields.
4. [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): probes và lifecycle.
5. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination, conditions và shutdown.
6. [Kubernetes — Disruptions and PDBs](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary evictions và giới hạn PDB trong rolling updates.
7. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): autoscaling workload replicas.
8. [Kubernetes — Container Images](https://kubernetes.io/docs/concepts/containers/images/): digests và imagePullPolicy.
9. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits và scheduling.
10. [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): phân bổ Pods giữa domains.
11. [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): rolling updates cho stateful workloads.
12. [Kubernetes — DaemonSets](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): rollout node agents.
13. [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): Job templates và lịch chạy.
14. [Kubernetes — kubectl rollout undo](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_undo/): rollback revisions.
15. [Kubernetes — kubectl rollout status](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_status/): revision-specific rollout watch.
16. [Argo Rollouts — Canary](https://argoproj.github.io/argo-rollouts/features/canary/): setWeight, pause, replica-based approximations.
17. [Argo Rollouts — Traffic Management](https://argo-rollouts.readthedocs.io/en/latest/features/traffic-management/): weighted traffic routing, service mesh, ingress và Gateway integration.
18. [Argo Rollouts — Analysis and Progressive Delivery](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/): AnalysisTemplate và metric gates.
19. [Gateway API — HTTPRoute](https://gateway-api.sigs.k8s.io/api-types/httproute/): backendRefs và weighted route semantics.
20. [Sigstore Documentation](https://docs.sigstore.dev/): cryptographic signatures/provenance cho software artifacts.
21. [SLSA](https://slsa.dev/): build integrity/provenance.
22. [CycloneDX](https://cyclonedx.org/): SBOM format và dependency inventory.
23. [OpenGitOps Principles](https://opengitops.dev/): desired state, declarative reconciliation và audit.
24. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container runtime, image, registry và host protections.

> **Lưu ý áp dụng:** Kubernetes, Argo Rollouts, Gateway API, CNI, image admission và observability có phiên bản, feature gates và vendor-specific behavior khác nhau. Các ngưỡng SLO, CIDR, tenant names, image digests, release tickets, manifest templates và commands trong bài là ví dụ; không áp dụng nguyên văn vào production. Người học cần kiểm tra đúng tài liệu/version, artifact đã ký, quyền thao tác, node capacity, schema compatibility và phương án rollback/forward fix trước rollout. **Không coi deployment success là remediation complete; không tự rollback về image còn critical CVE và không thử exploit production để xác minh bản vá.**
