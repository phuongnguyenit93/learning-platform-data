# Triển khai Pod theo chuẩn Restricted cùng chính sách mạng

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container từ thiết kế image, build, registry, SBOM và quét lỗ hổng đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Thực hành tổng hợp.  
> **Bài thực hành:** Triển khai một ứng dụng Linux ít đặc quyền trong Kubernetes namespace áp dụng **Pod Security Admission (PSA) với Pod Security Standards (PSS) Restricted**, sau đó cô lập mạng bằng **default-deny NetworkPolicy** và chỉ mở đúng các luồng DNS, ingress từ gateway và egress tới database cần thiết.  
> **Phạm vi:** Thực hành trong cluster sandbox được cấp quyền. Tên namespace, registry, image digest, labels và số liệu là ví dụ. Không áp dụng default-deny, đổi PSA labels hoặc thay NetworkPolicy production khi chưa có approval và kế hoạch khôi phục. Không cần privileged Pod, hostPath, Docker socket, cluster-admin hay dữ liệu/Secrets thật để hoàn thành lab.

## 1. Bối cảnh: một Pod khỏe chưa chắc đã được bảo vệ

Nhóm phát triển triển khai dịch vụ `orders-api` trên Kubernetes. Image đã được build và scan, nhưng Pod đang chạy dưới UID 0, tự mount ServiceAccount token dù không gọi Kubernetes API, và có thể kết nối tới mọi địa chỉ qua egress. NetworkPolicy chưa được kiểm chứng nên nhóm không biết CNI có thực thi rule hay không.

Mục tiêu là đưa dịch vụ vào trạng thái có thể kiểm chứng:

- Namespace áp dụng PSS Restricted theo phiên bản Kubernetes được duyệt.
- Pod dùng image từ registry tin cậy, pin digest, chạy non-root và giảm Linux capabilities.
- Root filesystem read-only khi ứng dụng hỗ trợ; writable paths có giới hạn.
- Không tự mount Kubernetes API token nếu không cần.
- CPU/memory có request/limit, probes phù hợp, không dùng host namespaces/hostPath.
- Network ingress/egress mặc định bị cô lập.
- Chỉ mở DNS, gateway và database đúng theo dependency map.
- CNI thực sự enforce NetworkPolicy; positive và negative connectivity tests có kết quả.
- CI/admission/runtime có evidence liên kết source, image digest, Pod UID, Node và container imageID.

### 1.1. Bốn kết quả độc lập

1. **Admission compliant:** Kubernetes chấp nhận PodSpec theo PSS Restricted và policy bổ sung.
2. **Runtime hardened:** container thực sự chạy với identity, capabilities, seccomp, filesystem và resource controls dự kiến.
3. **Network isolated:** traffic được phép hoạt động; traffic ngoài allowlist bị chặn bởi CNI.
4. **Supply-chain verified:** image được duyệt, scan/SBOM/signature gắn đúng digest và runtime imageID khớp artifact đã kiểm.

Nếu một lớp chưa được xác minh, ghi `UNKNOWN` hoặc `NOT VERIFIED`; không tự kết luận toàn bộ lab PASS.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt PSS Restricted, PSA admission và NetworkPolicy.
2. Tạo namespace lab với labels enforce/warn/audit phù hợp và version pin.
3. Chuẩn bị image Linux chạy non-root, UID rõ ràng và writable paths tối thiểu.
4. Viết Deployment/Service tuân thủ Restricted cho ứng dụng stateless.
5. Dùng `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` và seccomp RuntimeDefault.
6. Tạo default-deny ingress/egress rồi mở luồng DNS, gateway và database theo selectors.
7. Giải thích vì sao DNS cần rule riêng khi egress default-deny.
8. Hiểu giới hạn NetworkPolicy chuẩn với FQDN, hostNetwork, node traffic và CNI behavior.
9. Kiểm positive connectivity và negative connectivity trong sandbox.
10. Phân biệt API admission PASS với network enforcement thực tế.
11. Đọc effective PodSpec, Pod UID, Node, container imageID và events.
12. Tạo CI policy tests cho PSS, image identity và NetworkPolicy manifests.
13. Xử lý PSA deny, DNS timeout, app không ghi được filesystem và egress bị chặn.
14. Thu evidence có timestamp, policy version, image digest và test outcome.
15. Thiết kế rollback/mitigation mà không mở toàn bộ network hoặc bỏ chuẩn Restricted.

## 3. Kiến trúc lab và luồng dữ liệu

Ta dùng ba namespace logic trong cùng cluster sandbox:

| Namespace | Thành phần | Vai trò |
|---|---|---|
| `baseline-lab` | orders-api Deployment/Pods/Service | Ứng dụng được bảo vệ |
| `edge-lab` | gateway Pods | Nguồn ingress được cho phép |
| `data-lab` | database Pods/Service | Đích egress được cho phép |

Các namespace labels là ví dụ; trước khi dùng selectors cần xác minh labels thật từ namespace/Pod đã được platform cấp.

### 3.1. Sơ đồ luồng

```mermaid
flowchart LR
    Client["Client / test source"]
    GW["Gateway Pods\nedge-lab"]
    API["orders-api Pods\nbaseline-lab\nPSS Restricted"]
    DB["Database Pods\ndata-lab"]
    DNS["Cluster DNS"]
    Ext["External partner API"]
    Client --> GW
    GW -->|"Ingress allow"| API
    API -->|"Egress allow"| DB
    API -->|"DNS allow"| DNS
    API -.->|"Blocked by default"| Ext
```

Trong lab cơ bản, external partner API bị chặn. Nếu ứng dụng cần external API, thiết kế egress gateway hoặc CNI extension có khả năng lọc đích theo domain; không giả định NetworkPolicy chuẩn hỗ trợ FQDN selectors.

### 3.2. Trust boundaries và threat model

- Gateway là nguồn ingress được tin cậy theo selector/policy; cần xác minh ai được tạo Pod mang labels đó.
- Orders API không có quyền truy cập mọi Pod trong cluster.
- Database chỉ nhận traffic từ app selector và port đã định.
- DNS chỉ được mở tới CoreDNS/NodeLocal DNS theo kiến trúc cluster thực.
- Các workload khác không tự động có quyền truy cập orders-api.

| Threat | Tác động | Control chính |
|---|---|---|
| Container compromise qua request | Attacker chạy code trong process | Patch image, non-root, seccomp, capabilities |
| Lateral movement | Pivot tới database/cluster services | Default-deny NetworkPolicy, scoped identity |
| Token theft | Dùng Kubernetes API sau compromise | Tắt automount khi không cần, RBAC least privilege |
| Malicious/unsigned image | Code không được duyệt chạy trong cluster | Digest pin, signature/provenance, scanner |
| DNS/egress abuse | C2, exfiltration hoặc truy cập nội bộ | DNS allow, egress allowlist, monitoring |
| Resource exhaustion | DoS/noisy neighbor | Requests/limits, quotas, probes |
| Policy false assurance | Manifest trông an toàn nhưng CNI không enforce | Connectivity tests, runtime evidence |

## 4. Chuẩn bị môi trường và quy tắc an toàn

### 4.1. Yêu cầu tối thiểu

- Kubernetes cluster sandbox hỗ trợ PSA và có CNI hỗ trợ NetworkPolicy.
- Quyền thao tác giới hạn trong namespace lab do platform owner cấp.
- Registry có image Linux mẫu được duyệt, có digest bất biến.
- Image ứng dụng lắng nghe cổng 8080 và chạy bằng UID non-root.
- Gateway, database và CoreDNS/NodeLocal DNS được platform xác định.
- Công cụ đọc Kubernetes objects và kiểm tra kết nối phù hợp môi trường.
- CI/policy fixtures hoặc validator offline để chạy positive/negative tests.

### 4.2. Xác minh context trước mọi lệnh

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n baseline-lab
```

Các lệnh đầu là read-only; auth can-i chỉ kiểm tra quyền. Nếu context hoặc quyền không đúng, dừng lab và yêu cầu platform owner cấp sandbox. Không đổi sang context production để thử.

### 4.3. Không đưa dữ liệu nhạy cảm vào lab

Dùng test credentials hoặc fake values. Không dump Kubernetes Secret, không in environment variables hoặc /proc environ, không đưa production token vào manifests/CI logs. Nếu cần mô phỏng authentication, dùng mock endpoint và dữ liệu tổng hợp.

### 4.4. Phân biệt dry-run và triển khai thật

`kubectl apply --dry-run=server` gửi request kiểm tra tới API server/admission phù hợp; nó không tạo Pod, không pull image, không chứng minh CNI đã chặn traffic. Connectivity tests cần workload test thật trong namespace lab được cấp phép.

## 5. PSS Restricted, PSA và NetworkPolicy giải quyết ba vấn đề khác nhau

| Cơ chế | Kiểm soát | Không thay thế |
|---|---|---|
| PSS Restricted | Một tập cấu hình Pod giảm đặc quyền | Image scanning, IAM, network isolation |
| PSA | Enforce/warn/audit PSS khi API nhận Pod requests | Runtime vulnerability scan, CNI policy |
| NetworkPolicy | Ingress/egress theo selectors, IP blocks và ports trong phạm vi API | PSS, signature verification, app-layer authorization |
| Admission policy bổ sung | Quy tắc tổ chức như digest pin, signer, read-only root, resources | Runtime health/actual network tests |
| Runtime monitoring | Quan sát Pod/process/network behavior | Prevention toàn diện hoặc thay patching |

### 5.1. PSS Restricted không phải “container an toàn tuyệt đối”

Một Pod có thể đạt Restricted nhưng vẫn chạy image chứa CVE, gọi database với credential quá rộng, gửi dữ liệu ra ngoài qua egress chưa kiểm soát hoặc ghi log secrets. Cần kết hợp supply-chain, identity, network và monitoring.

### 5.2. Restricted có OS-specific behavior

Bài lab tập trung vào Linux Pods. Một số PSS controls là Linux-specific và có ngoại lệ applicability cho Windows theo phiên bản tiêu chuẩn. Không áp seccomp/capabilities Linux cho Windows Pod rồi tự đánh FAIL; Windows cần profile riêng.

### 5.3. readOnlyRootFilesystem là hardening bổ sung

PSS Restricted không bắt buộc mọi tổ chức phải dùng `readOnlyRootFilesystem: true`. Bài lab đưa nó vào baseline bổ sung để giảm ghi lên root layer; nếu app chưa tương thích, tìm writable path có giới hạn và test, không tuyên bố field này là điều kiện cốt lõi của PSS.

## 6. Những yêu cầu quan trọng của PSS Restricted cho Linux Pods

Đọc tài liệu đúng Kubernetes version đang chạy; chi tiết PSS có thể thay đổi theo version.

Các nhóm yêu cầu Linux thường cần kiểm:

- Không chạy privileged container.
- Không dùng hostPID, hostIPC và hostNetwork trái profile.
- Không mount hostPath.
- Không cho privilege escalation.
- Chạy non-root và khai báo user/group phù hợp.
- Dùng seccomp RuntimeDefault hoặc Localhost profile được duyệt.
- Drop Linux capabilities; Restricted chỉ cho phép add rất hạn chế, thường NET_BIND_SERVICE khi thật sự cần.
- Không dùng volume types bị cấm theo PSS.
- Hạn unsafe sysctls và các trường host-level khác.

### 6.1. Restricted không kiểm những gì?

PSS không xác nhận image có chữ ký, SBOM, CVE state, ServiceAccount RBAC, NetworkPolicy/CNI, resource budgets, logging redaction hoặc data classification. Những controls này cần policy/tests riêng.

### 6.2. Không thêm capability nếu app không cần

Ứng dụng trong lab lắng nghe cổng 8080 nên không cần NET_BIND_SERVICE. Không add capability chỉ vì một manifest mẫu có sẵn.

### 6.3. UID trong image phải tương thích

Nếu Pod đặt runAsNonRoot true nhưng image metadata thiếu user hoặc entrypoint cần root, container có thể bị runtime từ chối hoặc app crash. Ưu tiên build image với UID numeric rõ ràng, test filesystem permissions trước deploy.

## 7. Gắn PSA labels cho namespace lab

### 7.1. Kiểm tra namespace tồn tại và owner

Namespace baseline-lab là tên giả định. Tạo/chỉnh namespace chỉ khi đây là sandbox mới do người học được cấp quyền; không thêm labels vào namespace chia sẻ hoặc production.

### 7.2. Manifest minh họa

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: baseline-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.32
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.32
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.32
```

v1.32 là ví dụ. Chọn version phù hợp cluster và quy trình nâng cấp. Enforce/warn/audit version pin giúp kiểm soát thay đổi semantics; cần định kỳ nâng version sau test.

### 7.3. Lệnh kiểm tra

```bash
kubectl get namespace baseline-lab --show-labels
kubectl get namespace baseline-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\t"}{.metadata.labels.pod-security\.kubernetes\.io/enforce-version}{"\n"}'
```

### 7.4. Ý nghĩa ba chế độ

- enforce: API request tạo/cập nhật Pod vi phạm profile bị từ chối.
- warn: client nhận cảnh báo; warning không tự chặn request.
- audit: violation được thêm vào audit context nếu audit logging được cấu hình; không tự bảo đảm log được chuyển và giữ trong SIEM.
- Version pin: cố định PSS semantics trong chu kỳ nâng Kubernetes, nhưng cần review để nâng chuẩn sau test tương thích.

### 7.5. Không nhầm label với enforcement proof

Namespace có label Restricted chỉ chứng minh cấu hình được khai báo; phải tạo test Pod fixture vi phạm trong sandbox để xác nhận admission thực sự DENY. Không cần chạy privileged container thật; server-side dry-run là đủ để kiểm admission.

## 8. Chuẩn bị image ứng dụng chạy non-root

### 8.1. Yêu cầu image

- Từ registry/repository được duyệt.
- Pin base image và production output theo digest.
- Build bằng protected CI; không lấy script tùy ý từ Internet lúc startup.
- Có SBOM, vulnerability scan, signature và provenance gắn cùng output digest theo policy.
- User numeric không phải root, ví dụ UID/GID 10001.
- Không có shell/debug utilities không cần thiết nếu có thể giảm attack surface.
- Không chứa credentials/private keys trong image layers.
- Application chỉ cần writable paths được liệt kê.

### 8.2. Dockerfile minh họa

```dockerfile
# Ví dụ cấu trúc; thay placeholders bằng base digests đã duyệt.
FROM registry.example.invalid/build/runtime-builder@sha256:<approved-builder> AS build
WORKDIR /src
COPY . .
RUN ./build.sh --output /out/orders-api

FROM registry.example.invalid/runtime/minimal@sha256:<approved-runtime>
COPY --from=build --chown=10001:10001 /out/orders-api /app/orders-api
USER 10001:10001
WORKDIR /
ENTRYPOINT ["/app/orders-api"]
```

Đây là khung, không phải Dockerfile chạy được ngay: build command, binary path, CA certificates và base image phải phù hợp ứng dụng. Không copy source credentials hoặc file secrets vào build stage/final image.

### 8.3. Build args và secret mounts

Không truyền password/private key qua ARG/ENV hoặc shell echo. Dùng secret mechanism của builder với scope/thời hạn phù hợp, bảo đảm secret không bị copy sang final stage hoặc in ra logs. Sau build, chạy secret scan trên repository/layers/artifacts theo policy.

### 8.4. Xác minh UID trong image

Trong pipeline hoặc sandbox image scan, kiểm metadata user và smoke test bằng UID thực. Không suy từ USER trong Dockerfile nếu entrypoint wrapper hoặc script sau đó gọi sudo/setuid ngoài ý muốn.

## 9. Pod securityContext: giảm quyền ở cấp Pod và container

### 9.1. Cấp Pod

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  seccompProfile:
    type: RuntimeDefault
```

### 9.2. Cấp container

```yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
  readOnlyRootFilesystem: true
```

### 9.3. Tại sao cần cả hai?

Pod-level securityContext cung cấp defaults cho containers khi field được hỗ trợ; container-level có thể override một số thuộc tính. Vì vậy kiểm effective PodSpec của từng container, gồm init/sidecar, không chỉ top-level block.

### 9.4. Writable paths

Nếu app cần /tmp, mount emptyDir với sizeLimit. Nếu cần upload data, mount PVC hoặc object storage path theo data policy. Không mount rootfs writable chỉ để bỏ qua lỗi permission.

### 9.5. ServiceAccount token

App trong lab không gọi Kubernetes API, do đó đặt automountServiceAccountToken false. Nếu app cần API, tạo ServiceAccount riêng và RBAC tối thiểu, test quyền âm (ví dụ không được list Secrets).

## 10. Deployment và Service mẫu theo Restricted

Manifest minh họa Pod template. Thay registry placeholder, digest, namespace, labels, probes và resources bằng thông số lab thực tế.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: baseline-lab
  labels:
    app: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/name: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/orders/api@sha256:<approved-image-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 3
            failureThreshold: 20
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 15
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: baseline-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
```

### 10.1. Điều kiện để manifest hoạt động

- App thực sự listen trên 0.0.0.0:8080 trong Pod network namespace; nếu chỉ bind localhost, Service không truy cập được.
- Probe paths tồn tại và trả trạng thái phù hợp.
- App không cần write rootfs ngoài /tmp.
- Image UID 10001 có quyền đọc binary/cert và ghi đúng scratch directory.
- Digest là image approved, đúng architecture; placeholder không thể pull.
- Resource requests/limits phù hợp workload sizing và namespace quota.

### 10.2. Tại sao Service không mở ingress tự động?

Service ClusterIP tạo abstraction truy cập nội bộ, không tự bảo đảm NetworkPolicy allow/deny. NetworkPolicy selectors và CNI enforcement quyết định luồng IP/port; Service routing và NetworkPolicy cần được kiểm cùng nhau.

### 10.3. Không thêm NET_BIND_SERVICE

Ứng dụng dùng port 8080 nên không cần capability này. Nếu thiết kế app bind port thấp, cân nhắc chuyển port nội bộ cao hoặc add capability hẹp khi policy cho phép và có test.

### 10.4. Quyền ghi trên emptyDir và fsGroup

Pod template đặt `fsGroup: 10001` để nhóm process có thể ghi vào volume được hỗ trợ, trong đó có emptyDir theo Kubernetes volume ownership behavior. `fsGroupChangePolicy: OnRootMismatch` có thể tránh một số thao tác đổi ownership đệ quy không cần thiết khi volume đã đúng group; behavior còn phụ thuộc volume type/CSI driver và việc driver có tự xử lý fsGroup hay không. Kiểm UID/GID và quyền mount trong sandbox thực tế. Không dùng `chmod -R 777` để chữa lỗi permission.



## 11. Resource, probes và lifecycle cũng là một phần baseline

- **Requests:** scheduler dùng để placement/capacity planning.
- **Limits:** giới hạn tài nguyên theo semantics CPU/memory; memory limit có thể gây OOM kill.
- **Startup probe:** cho ứng dụng khởi động chậm thời gian hoàn tất trước khi liveness bắt đầu.
- **Readiness probe:** quyết định Pod có nhận traffic qua Service hay không.
- **Liveness probe:** quyết định kubelet có restart container khi health check thất bại hay không.
- **RollingUpdate:** cần đủ capacity và readiness để không gây downtime.
- **Termination:** app nên xử lý SIGTERM/graceful shutdown và drain connections.

Không dùng liveness probe kiểm dependency bên ngoài liên tục nếu database outage sẽ làm mọi Pod restart đồng loạt. Health endpoints phải đúng semantics và không tiết lộ stack traces, secrets hoặc internal diagnostics công khai.

## 12. Namespace selector và Pod selector: hiểu đúng trước khi viết NetworkPolicy

NetworkPolicy thường chọn Pods trong cùng namespace bằng `podSelector` và có thể kết hợp `namespaceSelector` để chọn namespace nguồn/đích.

- `from: - namespaceSelector: ... podSelector: ...` trong **cùng một peer object** thường là AND: Pod phải thuộc namespace và có labels.
- Hai peer objects tách biệt trong danh sách `from` thường là OR.
- `podSelector: {}` trong policy chọn mọi Pods thuộc namespace policy.
- `namespaceSelector: {}` chọn mọi namespaces; rất dễ tạo rule rộng.

### 12.1. Namespace labels phải được platform quản lý

Ví dụ gateway namespace có label `security.example.invalid/role: edge` và database namespace có `security.example.invalid/role: data`. Nếu tenant tự gán label trusted, selector không còn là trust boundary. Bảo vệ quyền sửa Namespace labels/RBAC.

### 12.2. Chọn labels ổn định

Dùng labels do platform quản trị và có lifecycle. Tránh selector quá rộng dựa tên namespace do người dùng có thể tạo lại, hoặc selector theo label dễ spoof.

### 12.3. Policy có tính cộng gộp

Các NetworkPolicies chọn cùng Pod có semantics additive cho phép traffic. Một policy allow không ghi đè mọi allow rule khác. Khi audit, inventory **tất cả** policies chọn Pod và kiểm kết quả hợp nhất.

## 13. Default-deny ingress và egress

Đây là lớp cô lập đầu tiên. Với Pod được chọn, không có ingress/egress nào được phép cho tới khi có policy allow phù hợp, giả sử CNI hỗ trợ và thực thi đúng.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-default-deny
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
    - Egress
```

### 13.1. Ý nghĩa

- Chỉ chọn Pods có label `app=orders-api` trong namespace `baseline-lab`.
- Không có ingress rules hoặc egress rules.
- Khi CNI enforce, traffic đến/đi từ Pods được chọn bị cô lập theo loại policy.
- DNS, gateway và database cũng bị chặn cho tới khi có allow policy tương ứng.

### 13.2. Tại sao tạo default-deny trước?

Nếu thêm allow rules trước, app có thể vẫn có kết nối không mong muốn trong lúc cấu hình chưa xong. Tuy nhiên, áp default-deny vào app đang chạy có thể làm gián đoạn ngay; triển khai trong sandbox hoặc theo rollout/change plan. Với production, map dependency/allow rules, thử staging và xác định rollback trước khi enforce.

### 13.3. Không dùng selector quá rộng

`podSelector: {}` trong namespace chọn toàn bộ Pods; đây có thể là cách làm default-deny namespace-wide, nhưng chỉ khi namespace boundary và workload dependencies đã được đánh giá. Bài lab giới hạn selector vào orders-api để tránh vô tình chặn gateway/database trong namespace khác.

### 13.4. Default-deny không phải ingress firewall toàn cluster

Policy chỉ chọn Pods ở namespace policy. Nó không tự cô lập mọi node process, hostNetwork traffic hay traffic ngoài phạm vi CNI enforcement. Xác nhận behavior với CNI cụ thể.

## 14. Cho phép DNS egress

Sau khi bật egress default-deny, ứng dụng thường không resolve được Service DNS nếu chưa mở DNS path. CoreDNS thường chạy trong `kube-system` với labels như `k8s-app=kube-dns`, nhưng labels/ports có thể khác cluster; NodeLocal DNSCache có thể làm traffic đi tới node-local address.

### 14.1. Ví dụ allow DNS UDP/TCP 53

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-dns
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

### 14.2. Placeholder labels phải được kiểm

Trước khi áp dụng, kiểm Pod/namespace DNS labels thật bằng quyền read-only. Nếu cluster dùng NodeLocal DNSCache, custom DNS namespace, service mesh DNS proxy hoặc CNI-specific DNS handling, rule mẫu có thể không đủ hoặc không đúng.

### 14.3. DNS TCP cũng cần cân nhắc

DNS thường dùng UDP nhưng có thể fallback/truncate/retry qua TCP. Nếu chỉ mở UDP, một số responses lớn có thể fail. Test cả hai protocol khi kiến trúc hỗ trợ.

### 14.4. DNS egress không có nghĩa Internet egress

Rule trên chỉ cho traffic tới DNS Pods/port 53 theo selector. Nó không cho app truy cập mọi domain/địa chỉ ngoài cluster. DNS resolution thành công không có nghĩa kết nối TCP tới partner API được phép.

## 15. Cho phép ingress từ gateway

Ví dụ gateway Pods trong namespace `edge-lab` có namespace label `security.example.invalid/role=edge` và Pod label `app=gateway`. Thay bằng labels đã xác minh trong lab thật.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-gateway
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              security.example.invalid/role: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

### 15.1. Selector trong cùng peer object

`namespaceSelector` và `podSelector` đặt chung trong một peer object biểu thị Pods mang label `app=gateway` trong namespace có role `edge`. Nếu tách chúng thành hai peer entries, rule có thể cho phép mọi Pods trong namespace edge **hoặc** mọi Pods có label gateway ở namespace bất kỳ — rộng hơn mong muốn.

### 15.2. Ingress source không tự xác thực ứng dụng

NetworkPolicy lọc network identity theo selectors/IP/ports. Nó không thay authentication/authorization, mTLS hoặc gateway route policy. Nếu attacker có thể tạo Pod label gateway trong namespace trusted, cần RBAC/namespace controls để bảo vệ trust label. Nếu gateway Pods cũng bị egress-isolated, gateway namespace cần rule egress cho phép tới orders-api TCP 8080; ingress allow ở phía orders-api không tự mở egress ở phía gateway.

### 15.3. Health probes và node-origin traffic

Kubelet/node-origin probes và CNI implementation có behavior cần kiểm theo nền tảng; không mặc định mọi probe path bị policy chặn hoặc được bypass. Nếu readiness probe fail sau NetworkPolicy, kiểm kubelet/CNI documentation và thực nghiệm sandbox trước khi mở allow rule rộng.

## 16. Cho phép egress tới database

Giả sử database Pods ở namespace `data-lab` có namespace label `security.example.invalid/role=data`, Pod label `app=orders-db` và lắng nghe TCP 5432.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-db
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              security.example.invalid/role: data
          podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
```

### 16.1. Policy là phía source Pod

Policy nằm trong namespace `baseline-lab` và chọn orders-api Pods, nên nó cho phép egress từ app tới DB. Nếu database cũng có ingress isolation, database namespace cần một ingress policy cho phép source app theo namespace/pod selectors.

### 16.2. Hai phía cần tương thích

Nếu DB ingress default-deny, chỉ egress allow từ app chưa đủ. Phải có ingress allow trong namespace DB. NetworkPolicy không phải stateful firewall rule đơn phương theo cách có thể bỏ qua policy ở phía peer: Pod đích cũng có thể đang bị ingress-isolated.

### 16.3. Không mở toàn bộ data namespace

Chỉ chọn app DB cần truy cập và port đã định. Không dùng namespaceSelector role=data không kèm podSelector nếu trong namespace có nhiều services nhạy cảm.

## 17. External egress: NetworkPolicy chuẩn không lọc FQDN

Kubernetes NetworkPolicy API cơ bản không có trường native để cho phép `api.partner.example` theo domain. Nó có thể chọn Pods/namespaces/IPBlocks/ports. Domain có thể resolve sang IP thay đổi; allowlist một IP tĩnh dễ sai hoặc quá rộng.

Các lựa chọn cần platform/security review:

- **Egress gateway/proxy:** app chỉ kết nối tới gateway nội bộ; gateway kiểm FQDN/TLS/auth và audit.
- **CNI extension:** dùng tính năng FQDN policy của CNI cụ thể nếu có; test version, DNS cache/TTL, IPv4/IPv6 và failure modes.
- **Service mesh egress gateway:** nếu mesh đã triển khai và policy/identity được quản trị.
- **Static IP allowlist:** chỉ khi endpoint/IP ranges được vendor công bố ổn định và có lifecycle update.

Không thêm `ipBlock: 0.0.0.0/0` hoặc allow all egress chỉ để chữa lỗi kết nối partner. Nếu cần external egress, tạo rule rõ về owner, destination scope, port, DNS behavior và evidence.

## 18. Database ingress policy: bảo vệ cả phía đích

Nếu database trong `data-lab` được cô lập ingress, có thể dùng policy chỉ nhận từ orders-api:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-db-allow-orders-api
  namespace: data-lab
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: baseline-lab
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
```

### 18.1. Cần policy egress riêng ở DB?

Nếu DB có egress default-deny, replication, backup, DNS hoặc metrics traffic có thể cần allow rules khác. Không copy default-deny toàn phần mà chưa lập dependency map. Bài lab chính chỉ cấu hình ingress DB; mở rộng egress DB là bài tập nâng cao.

### 18.2. Network path có thể khác Pod-to-Pod

Service mesh, node routing, external database endpoint, cloud security groups hoặc NAT có thể làm source identity/IP khác giả định. Test đúng đường traffic thật và đọc CNI/managed Kubernetes behavior. Không hardcode source CIDR từ cluster khác.

## 19. Áp dụng theo thứ tự và kiểm tra API admission

Trong sandbox mới, thứ tự thực hành:

1. Xác nhận context/namespace ownership.
2. Tạo namespace có PSA Restricted labels nếu được phép.
3. Server-side dry-run Deployment/Service.
4. Tạo default-deny policy cho orders-api.
5. Tạo DNS allow.
6. Tạo ingress allow gateway.
7. Tạo egress allow database.
8. Tạo DB ingress allow nếu DB cũng bị isolate.
9. Triển khai Deployment và kiểm Pod state.
10. Chạy positive/negative connectivity tests.
11. Thu image identity, effective securityContext, policy version và CNI evidence.

Nếu application đang chạy, đừng bật default-deny trước khi chuẩn bị DNS/DB/gateway allowlist và rollback plan. Có thể làm gián đoạn traffic.

### 19.1. Kiểm quyền và namespace trước

```bash
kubectl config current-context
kubectl get namespace baseline-lab edge-lab data-lab
kubectl auth can-i create networkpolicies -n baseline-lab
kubectl auth can-i create deployments -n baseline-lab
```

Không dùng lệnh tạo namespace hay apply trong production theo ví dụ này; chỉ tạo namespace mới nếu được cấp quyền sandbox.

### 19.2. Dry-run server-side

```bash
kubectl apply --dry-run=server -f namespace-baseline.yaml
kubectl apply --dry-run=server -f orders-api.yaml
kubectl apply --dry-run=server -f orders-network-policies.yaml
```

Dry-run cần API authorization và admission behavior đúng. Lưu ý server-side dry-run của Namespace không persist object; nếu namespace lab chưa tồn tại, hãy tạo/provision nó qua bước sandbox được duyệt trước khi dry-run các resources namespaced. Dry-run không phải runtime verification.

### 19.3. Kiểm PSA denial bằng fixture

Dùng PodSpec fixture không an toàn (ví dụ privileged hoặc hostPath) với server-side dry-run trong namespace lab enforce Restricted. Kỳ vọng API trả lỗi admission. **Không tạo Pod thật** và không sửa policy để fixture được thông qua.

### 19.4. Lưu policy identity

Ghi Kubernetes version, namespace labels, policy manifest revision, CNI name/version, cluster context, timestamp UTC và test fixture hash. Nếu thiếu thông tin CNI, trạng thái NetworkPolicy enforcement là UNKNOWN cho tới khi xác minh.

## 20. CNI là điều kiện để NetworkPolicy có hiệu lực

Kubernetes API cho phép lưu NetworkPolicy object, nhưng **việc enforce phụ thuộc CNI/network plugin**. Nếu CNI không hỗ trợ NetworkPolicy hoặc cấu hình sai, object có thể tồn tại nhưng traffic không bị lọc như mong đợi.

### 20.1. Câu hỏi phải hỏi platform owner

- CNI đang dùng là gì và version nào?
- Version đó hỗ trợ ingress/egress NetworkPolicy chuẩn không?
- Có hỗ trợ namespaceSelector/podSelector kết hợp và named ports không?
- NodeLocal DNSCache, hostNetwork, service mesh, kube-proxy replacement hoặc egress gateway làm thay đổi đường traffic thế nào?
- Có policy khác chọn cùng Pods không?
- Có logging/flow visibility hoặc connectivity test harness nào?
- Upgrade CNI có thay semantics, policy propagation delay hoặc failover behavior không?

### 20.2. CNI không hỗ trợ không được ghi PASS

Nếu cluster chỉ chấp nhận object nhưng không enforce, trạng thái control là `NOT_SUPPORTED` hoặc `UNKNOWN`. Không dùng sự tồn tại của YAML làm bằng chứng enforcement. Escalate để dùng CNI phù hợp, cloud firewall/egress gateway hoặc một control plane khác được platform phê duyệt.

### 20.3. Policy propagation và eventual behavior

Một số implementation cập nhật rules qua agent/dataplane; có thể có độ trễ khi apply, node join hoặc agent restart. Test ngay sau apply cần kiểm propagation/convergence và lặp lại theo node cohorts, không chỉ một Pod trên một node.

### 20.4. HostNetwork và node traffic

Pod dùng `hostNetwork` có behavior NetworkPolicy khác hoặc phụ thuộc implementation. PSS Restricted cũng hạn chế hostNetwork. Không dựa NetworkPolicy để bảo vệ host processes; node firewall, host security controls và CNI documentation là lớp riêng.

## 21. Connectivity test: kiểm positive và negative paths

### 21.1. Ma trận expected traffic

| Nguồn | Đích | Expected |
|---|---|---|
| Gateway Pod ở edge-lab | orders-api TCP 8080 | ALLOW |
| orders-api | CoreDNS UDP/TCP 53 | ALLOW |
| orders-api | orders-db TCP 5432 | ALLOW |
| Pod không thuộc gateway | orders-api TCP 8080 | DENY |
| Pod khác trong cluster | orders-db TCP 5432 | DENY nếu DB ingress policy chỉ allow app |
| orders-api | arbitrary external IP/domain | DENY trong lab cơ bản |
| orders-api | unrelated Pod/port | DENY |

### 21.2. Dùng image kiểm tra được duyệt

Nếu cluster có một network diagnostic image đã được scan/ký và cho phép trong sandbox, dùng digest đã pin để chạy test Pod theo PSS Restricted. Không pull image debug bất kỳ từ Internet hoặc tạo Pod privileged.

### 21.3. Ví dụ kiểm tra từ Pod ứng dụng

Nếu image app có health endpoint/client phù hợp, dùng lệnh read-only hoặc synthetic request đã được app owner duyệt. Tránh cài package/tool vào container production đang chạy chỉ để test.

```bash
# Ví dụ chỉ trong namespace sandbox và nếu binary đã có trong image.
kubectl -n baseline-lab exec deploy/orders-api -- \
  /app/orders-api --check-dependency dns

kubectl -n baseline-lab exec deploy/orders-api -- \
  /app/orders-api --check-dependency database
```

Các arguments trên là minh họa, không phải flag mặc định của Kubernetes. Nếu app không hỗ trợ, dùng diagnostic Pod được duyệt và ghi rõ source identity.

### 21.4. Negative test không phải khai thác

Để kiểm DENY, dùng một Pod test không thuộc gateway selector và thử kết nối tới service port trong lab. Kỳ vọng timeout/refused tùy CNI/route; cần đối chiếu CNI flow evidence hoặc controlled test result, không chỉ nhìn một client error.

### 21.5. Test DNS riêng

Kiểm resolve tên service nội bộ, UDP và nếu cần TCP DNS. Nếu DNS fail, phân biệt egress policy, CoreDNS readiness, NodeLocal DNS path, resolver config và cluster DNS health.

### 21.6. Không thử port scan diện rộng

Chỉ test destination/port đã nằm trong plan lab. Không scan toàn cluster, node subnets hay external networks để tìm đường bypass.

## 22. Kiểm trạng thái Pod, effective securityContext và imageID

### 22.1. Read-only inventory

```bash
kubectl -n baseline-lab get deploy,rs,pods,svc,networkpolicy -o wide
kubectl -n baseline-lab describe deployment orders-api
kubectl -n baseline-lab get pods -l app=orders-api -o wide
```

### 22.2. Pod identity và imageID

```bash
kubectl -n baseline-lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Đây là output tóm tắt; khi có nhiều containers phải join theo container name, phân biệt initContainerStatuses và sidecars. Pod template digest có thể là OCI index trong khi runtime imageID phản ánh platform child manifest/CRI format. Resolve mapping theo registry metadata.

### 22.3. Kiểm effective securityContext

Đọc Pod object thực tế sau admission mutation/defaulting, không chỉ Deployment source YAML. Kiểm từng container:

- runAsNonRoot/runAsUser/runAsGroup.
- allowPrivilegeEscalation/privileged.
- capabilities add/drop.
- seccompProfile và AppArmor nếu org policy áp dụng.
- volume mounts, hostPath/host namespaces.
- automountServiceAccountToken và ServiceAccount identity.
- resources, probes, writable volumes.
- injected init/sidecar containers.

### 22.4. Kiểm image trust

Gắn imageID/digest với scanner report, SBOM subject, signer identity và provenance. Nếu imageID rỗng do Pod chưa start hoặc ImagePullBackOff, trạng thái là `NOT VERIFIED`, không PASS.

## 23. Kiểm NetworkPolicy objects và selector coverage

### 23.1. Liệt kê policy

```bash
kubectl -n baseline-lab get networkpolicy
kubectl -n baseline-lab describe networkpolicy orders-api-default-deny
kubectl -n baseline-lab describe networkpolicy orders-api-allow-dns
kubectl -n baseline-lab describe networkpolicy orders-api-allow-gateway
kubectl -n baseline-lab describe networkpolicy orders-api-allow-db
```

### 23.2. Kiểm selectors có chọn đúng Pod không

- Deployment labels phải khớp `podSelector` của policy.
- Gateway namespace labels và Pod labels phải khớp peer.
- Database namespace/Pod labels phải khớp egress và ingress rules.
- Kiểm label ownership: ai có thể sửa Namespace/Pod labels?
- Kiểm các policy khác có thêm allow traffic không.

### 23.3. Service selectors và NetworkPolicy selectors là hai thứ khác

Service selector quyết định endpoint Pods; NetworkPolicy selector quyết định Pods bị policy chọn. Nếu hai selectors lệch nhau, request có thể không tới endpoint hoặc policy không áp đúng Pod. Kiểm cả hai.

### 23.4. Named ports

NetworkPolicy ports có thể dùng port number hoặc named port theo API semantics. Với ví dụ, dùng TCP 8080 và 5432 để tránh ambiguity; nếu dùng named port, kiểm tên/port trên container và CNI support.

## 24. CI policy gate: kiểm manifest trước khi deploy

Một pipeline tích hợp có thể chia các bước:

1. YAML/schema validation.
2. Render Helm/Kustomize overlays cho môi trường đích.
3. PSS Restricted compatibility tests cho Pod template.
4. Organization-specific securityContext tests.
5. Image digest/registry/signature/provenance/SBOM checks.
6. Vulnerability scan và policy triage.
7. NetworkPolicy selector/ports/expected flow tests.
8. Positive/negative test fixtures.
9. Server-side dry-run trên staging cluster.
10. Release approval và rollout canary.

### 24.1. Ví dụ quy tắc kiểm soát ở mức ý định

```yaml
# PSEUDOCODE, không phải schema của Kyverno/Gatekeeper.
required_controls:
  linux_application:
    run_as_non_root: true
    allow_privilege_escalation: false
    drop_capabilities_all: true
    seccomp: RuntimeDefault
    privileged: false
    host_path: false
    service_account_token: false
  image:
    require_digest: true
    require_approved_registry: true
    require_sbom_subject_match: true
    require_signature_and_provenance: true
  network:
    require_default_deny: true
    require_dns_allow: true
    require_declared_app_dependencies: true
    require_positive_and_negative_tests: true
```

### 24.2. Positive và negative fixtures

- App Pod theo Restricted + approved image digest → expected PASS.
- Privileged Pod hoặc hostPath → expected DENY.
- Image chỉ có mutable tag trong production release → expected FAIL theo org policy.
- NetworkPolicy không có default-deny → expected FAIL theo profile.
- Egress allow-all → expected DENY/review.
- Missing DNS allow khi egress isolated → manifest có thể qua API nhưng functional integration test FAIL.
- Missing CNI support → policy enforcement UNKNOWN/NOT SUPPORTED, không PASS.
- Scanner ERROR hoặc SBOM subject mismatch → HOLD/FAIL, không coi findings rỗng là sạch.

### 24.3. Tách PSA test và NetworkPolicy test

PSA kiểm admission của Pod. NetworkPolicy là API resource và enforcement behavior do CNI thực hiện; server-side dry-run không chứng minh traffic bị chặn. CI cần policy syntax/selector tests và một integration test network trong staging.

### 24.4. Kiểm rendered/admitted state

Mutating webhook hoặc sidecar injector có thể thêm container, volumes và capabilities sau render. CI source lint cần được bổ sung bằng admission integration/effective PodSpec checks và runtime inventory.

## 25. Supply-chain evidence phải gắn đúng image digest

- Source commit/reviewed PR.
- Builder identity và provenance.
- Base image digest và dependency lockfile.
- Output OCI digest/index và platform child digests.
- SBOM (SPDX/CycloneDX) có subject digest.
- Scanner version/database timestamp và findings triage.
- Signature verification và trusted signer identity.
- Registry promotion record.
- Deployment GitOps revision.
- Pod UID/Node/container imageID runtime mapping.

### 25.1. Vì sao image tag không đủ?

Tag có thể mutable. Scan `orders-api:stable` rồi deploy tag đó sau khi registry tag bị chuyển sang digest khác tạo TOCTOU gap. Pin digest và verify exact artifact trong CI/admission/runtime.

### 25.2. Re-scan theo thời gian

Image đã deploy hôm qua có thể có CVE mới được công bố hôm nay. Re-scan deployed digests, gắn finding tới workload owners, đặt SLA/exception và theo dõi patch rollout.

### 25.3. Không nhầm chữ ký với bảo mật nội dung

Signature/provenance giúp xác minh origin/integrity/build chain; không chứng minh image không có vulnerability hoặc runtime network policy đã enforce.

## 26. Case study 1 — PSA Restricted từ chối Pod vì image chạy root

**Tình huống:** Deployment được admission deny với thông báo vi phạm Restricted. Dockerfile không khai báo USER nên process mặc định chạy root. Developer đề xuất gắn namespace label sang Baseline hoặc Privileged để unblock.

### 26.1. Phân tích

- Root process là vấn đề của image/app design, không phải lý do để hạ policy cả namespace.
- Nếu app cần ghi cache, có thể dùng bounded emptyDir.
- Nếu file ownership không đúng, cần build image với UID/GID hoặc volume permission strategy đã kiểm.
- Cần kiểm cả init containers và injected sidecars.

### 26.2. Khắc phục đúng tầng

1. Sửa Dockerfile/image USER numeric non-root.
2. Sửa ownership chỉ cho binary và writable directories cần thiết.
3. Giữ runAsNonRoot, no escalation, drop ALL và seccomp.
4. Build lại image, scan/SBOM/sign exact digest.
5. Chạy smoke test non-root và filesystem read-only trong CI.
6. Dry-run manifest và test admission Restricted.
7. Canary trong sandbox/staging, verify actual UID và imageID.

### 26.3. Bài học

Policy denial là tín hiệu phát hiện technical debt. Không giải quyết bằng cách hạ security baseline cho tất cả Pods.

## 27. Case study 2 — Pod Ready nhưng DNS và database đều không truy cập được

**Tình huống:** Team áp default-deny egress vào orders-api. Deployment vẫn có hai Pods Ready nhưng API trả 500 khi truy vấn DB. DNS lookup thất bại.

### 27.1. Các nguyên nhân có thể

- Chưa allow UDP/TCP 53 tới CoreDNS.
- Cluster dùng NodeLocal DNSCache, selector tới CoreDNS không đúng đường traffic.
- Database egress allow có namespace/Pod selectors sai.
- DB namespace đã có ingress default-deny nhưng chưa allow orders-api.
- CNI chưa hỗ trợ/enforce policy hoặc policy chưa propagate.
- App dùng external dependency nhưng profile chưa có egress gateway.

### 27.2. Điều tra

1. Kiểm namespace labels, DNS Pods labels và Pod selectors bằng read-only commands.
2. Kiểm toàn bộ NetworkPolicies chọn source và destination Pods.
3. Xác nhận CNI/version và NetworkPolicy support với platform owner.
4. Kiểm DNS/DB connectivity từ sandbox diagnostic Pod được duyệt.
5. Kiểm Service endpoints/port và app logs đã sanitize.
6. Thêm allow rule đúng dependency/port rồi retest positive/negative flows.
7. Không thêm allow-all egress làm workaround.

### 27.3. Bài học

Readiness có thể chỉ phản ánh process đã start; nó không bảo đảm mọi downstream dependencies reachable. Health semantics và network tests phải thiết kế đúng.

## 28. Case study 3 — Gateway selector bị spoof do tenant tự sửa labels

**Tình huống:** NetworkPolicy chỉ allow ingress từ namespace có label role=edge và Pod label app=gateway. Một tenant có quyền patch Namespace labels và tự gán role=edge, sau đó Pod của tenant được phép truy cập orders-api.

### 28.1. Root cause

NetworkPolicy selectors phụ thuộc metadata; nếu actor không đáng tin có thể tự gán metadata trusted, boundary bị phá. Policy YAML vẫn hợp lệ nhưng trust source không được bảo vệ.

### 28.2. Khắc phục

- Namespace role labels chỉ do platform identity quản lý.
- RBAC/authorization tests chặn tenant sửa protected labels.
- Admission policy validate ownership/classification.
- Gateway namespace tách biệt tenant namespaces.
- Dùng mTLS/workload identity và app authorization cho dữ liệu nhạy cảm.
- Audit label changes và alert khi trust labels bị thay.
- Negative test: tenant cố gán role=edge phải bị DENY.

### 28.3. Bài học

Một selector chỉ đáng tin khi quyền quản trị labels cũng đáng tin.

## 29. Case study 4 — Default-deny NetworkPolicy có nhưng traffic vẫn đi ra ngoài

**Tình huống:** NetworkPolicy object tồn tại và chọn đúng orders-api. Tuy nhiên, test Pod vẫn truy cập được external endpoint.

### 29.1. Những khả năng cần kiểm

- CNI không hỗ trợ hoặc không enforce NetworkPolicy.
- Một policy khác chọn cùng Pods và cho phép egress rộng; policies có tính cộng gộp.
- Pod dùng hostNetwork hoặc đường traffic không thuộc policy path dự kiến.
- Traffic đi qua egress gateway/proxy hoặc node-level path.
- Test không thực sự chạy từ Pod được chọn.
- Policy selectors không match labels của Pod runtime.
- CNI-specific behavior/managed service networking khác giả định.

### 29.2. Khắc phục

1. Xác định Pod UID/labels/node và policy selectors.
2. Inventory toàn bộ policies áp vào Pod.
3. Kiểm CNI agent health/version và platform documentation.
4. Test từ một Pod lab được chọn và một Pod không được chọn để so sánh.
5. Thu CNI flow/policy logs nếu có.
6. Sửa policy hoặc CNI configuration qua platform owner.
7. Nếu không enforce được, đánh UNKNOWN/NOT SUPPORTED và dùng control thay thế đã duyệt.

### 29.3. Bài học

API object tồn tại không chứng minh dataplane đã thực thi. Connectivity evidence là điều kiện nghiệm thu.

## 30. Case study 5 — App compliant nhưng sidecar injected chưa được kiểm

**Tình huống:** CI scan image orders-api và manifest Restricted đều PASS. Sau admission mutation, Pod còn có mesh proxy sidecar và init container. Proxy image chứa CVE mới; policy inventory chỉ đếm app image.

### 30.1. Điều tra và sửa

- Đọc effective admitted PodSpec, liệt kê mọi containers/init containers.
- Map từng image reference và actual imageID tới registry artifact/SBOM/scanner.
- Xác định owner của sidecar injector và version release.
- Patch proxy image, verify signer/provenance, test mTLS/cert rotation và network flows.
- Kiểm tất cả Pods mới và CronJob templates dùng cùng injection.
- Cập nhật CI/admission/runtime inventory để tính mọi containers.

### 30.2. Bài học

PSS compliance ở cấp Pod và supply-chain compliance của từng image là hai loại evidence khác nhau. Một sidecar có thể làm toàn workload không đạt image baseline dù app image đã sạch.

## 31. Lab A — Namespace Restricted: kiểm positive và negative admission

> **Mục tiêu:** xác nhận namespace sandbox enforce PSS Restricted. Chỉ dùng server-side dry-run với fixtures; không tạo privileged Pod thật.

### 31.1. Chuẩn bị

- Namespace baseline-lab mới hoặc được platform owner dành riêng.
- Kubernetes version và PSA support đã xác nhận.
- Quyền read namespace và gửi dry-run request.
- File namespace manifest ở mục 7 và Pod fixture app hợp lệ.

### 31.2. Positive test

Namespace baseline-lab phải tồn tại và đã được gắn PSA labels trong sandbox. Server-side dry-run của một Namespace mới chỉ kiểm request, không tạo namespace để các Pod/Deployment dry-run tiếp theo sử dụng.

Dùng Deployment/PodSpec ở mục 10 với digest approved thật trong môi trường lab. Chạy:

```bash
kubectl config current-context
kubectl apply --dry-run=server -f namespace-baseline.yaml
kubectl apply --dry-run=server -f orders-api.yaml
```

Kỳ vọng: API request được chấp nhận nếu schema, PSA và các admission policies khác đều đạt. Nếu namespace đã tồn tại, dùng quy trình update được platform duyệt.

### 31.3. Negative test

Tạo một file fixture PodSpec có `privileged: true` hoặc `hostPath`. Chạy server-side dry-run trong namespace enforce Restricted; kỳ vọng admission deny. Không apply Pod thật.

### 31.4. Bằng chứng

- Cluster context/Kubernetes version.
- Namespace PSA labels và version pin.
- Fixture hash và dry-run outputs đã sanitize.
- Policy/admission denial reason.
- Positive/negative result và timestamp UTC.

### 31.5. PASS/FAIL

**PASS:** positive fixture được nhận, negative fixture bị PSA deny đúng lý do.  
**FAIL:** negative fixture được nhận trong namespace được cho là enforce Restricted; cần kiểm PSA labels/admission config.  
**SETUP_FAIL:** thiếu quyền/namespace/API backend; không ghi PASS.

## 32. Lab B — Xây dựng NetworkPolicy default-deny và đọc phạm vi selector

> **Mục tiêu:** kiểm policy chỉ chọn orders-api trong baseline-lab, không ảnh hưởng gateway/database namespaces.

### 32.1. Nhiệm vụ

1. Đọc policy ở mục 13.
2. Giải thích Pod nào được chọn bởi selector app=orders-api.
3. Nếu bỏ matchLabels và đặt podSelector rỗng, phạm vi đổi thế nào?
4. Kiểm policyTypes có cả Ingress và Egress.
5. Nêu luồng nào bị chặn ngay khi policy bắt đầu enforce.
6. Kiểm tra các policy khác có cùng chọn orders-api không.
7. Viết expected results cho DNS/gateway/DB/external API.
8. Xác định rollback/cleanup trong namespace sandbox.

### 32.2. Lệnh kiểm tra

```bash
kubectl -n baseline-lab get networkpolicy
kubectl -n baseline-lab describe networkpolicy orders-api-default-deny
kubectl -n baseline-lab get pods -l app=orders-api --show-labels
```

### 32.3. Đáp án

Policy chỉ chọn Pod app=orders-api trong namespace baseline-lab; traffic ingress/egress của các Pods được chọn bị isolate theo CNI. Pod khác không tự bị policy này chọn. Các allow policies khác có thể cộng thêm quyền.

### 32.4. PASS

Có selector scope, policyTypes, expected traffic matrix và inventory policies khác. Không ghi PASS nếu CNI chưa được xác minh.

## 33. Lab C — Mở DNS và kiểm tra resolver path

> **Mục tiêu:** chứng minh DNS hoạt động qua đường đã được phép và không mở Internet egress.

### 33.1. Chuẩn bị

Platform owner xác nhận DNS architecture: CoreDNS service/Pods hay NodeLocal DNSCache, namespace, labels, UDP/TCP ports. Không suy từ ví dụ k8s-app=kube-dns nếu cluster không dùng labels đó.

### 33.2. Nhiệm vụ

1. Đọc DNS allow policy ở mục 14.
2. Kiểm namespaceSelector và podSelector trong cùng peer object.
3. Xác định app cần DNS UDP/TCP 53.
4. Test resolve Service name trong sandbox.
5. Test resolve một external domain nếu DNS recursion được cluster cho phép; ghi rõ kết quả không chứng minh external TCP được phép.
6. Kiểm kết nối tới external IP/port bị chặn bởi egress policy.
7. Nếu dùng NodeLocal DNS, thiết kế policy phù hợp implementation thay vì mở mọi node IP.
8. Ghi resolver configuration, CNI version và evidence.

### 33.3. Đáp án

DNS allow tới CoreDNS Pod selectors không tự cấp external egress. Nếu NodeLocal DNSCache được dùng, packet path có thể khác; cần platform-specific verification.

### 33.4. PASS/FAIL

**PASS:** Service DNS resolution thành công, rule chỉ cho DNS endpoint/port đã duyệt và external connections vẫn bị chặn.  
**HOLD:** DNS path/labels/CNI chưa xác minh.

## 34. Lab D — Allow ingress từ gateway và kiểm selector AND/OR

> **Mục tiêu:** chỉ gateway Pods trong trusted edge namespace được kết nối orders-api TCP 8080.

### 34.1. Fixture logic

```text
Trusted namespace label: security.example.invalid/role=edge
Trusted gateway Pod label: app=gateway

Expected:
  edge-lab + app=gateway -> ALLOW
  edge-lab + app=debugger -> DENY
  untrusted-lab + app=gateway -> DENY
  baseline-lab + app=orders-api -> not treated as gateway source
```

### 34.2. Nhiệm vụ

1. Giải thích namespaceSelector + podSelector trong một peer object là AND.
2. Tách thành hai peer entries sẽ mở rộng OR như thế nào?
3. Ai có quyền sửa trusted namespace label?
4. Tạo positive/negative test từ source Pods đã được cấp phép.
5. Kiểm TCP port 8080 là container target port thực.
6. Test mTLS/application authorization riêng với NetworkPolicy.
7. Kiểm ingress policy khác có mở rộng traffic không.

### 34.3. Đáp án

Chỉ Pods app=gateway thuộc namespace role=edge được chọn làm peer trong ví dụ. Bảo vệ namespace labels và Pod labels là một phần của trust boundary. NetworkPolicy không thay app auth.

### 34.4. PASS

Trusted source kết nối thành công, hai negative sources bị chặn, selectors và label ownership có evidence.

## 35. Lab E — Allow egress tới database và xác minh hai phía

> **Mục tiêu:** app truy cập đúng database TCP 5432, không mở các Pods/ports khác trong data namespace.

### 35.1. Nhiệm vụ

1. Đọc orders-api-allow-db ở mục 16.
2. Xác minh DB namespace label role=data và Pod label app=orders-db.
3. Kiểm app egress TCP 5432.
4. Nếu DB ingress default-deny, kiểm policy orders-db-allow-orders-api.
5. Thử positive connection từ orders-api tới database service.
6. Thử negative connection từ Pod không được allow.
7. Thử app kết nối database Pod port khác; expected DENY.
8. Xác minh database Service targetPort và Pod listener.
9. Ghi data owner approval và port dependency.
10. Không dùng database credentials thật; dùng synthetic account nếu cần authentication test.

### 35.2. Đáp án

Source egress allow và destination ingress allow đều có thể cần. NetworkPolicy chỉ kiểm IP/port path; DB auth, TLS, RBAC ở ứng dụng/database vẫn cần.

### 35.3. PASS

App tới DB port được phép hoạt động; source khác hoặc port khác bị chặn; CNI enforcement đã được test.

## 36. Lab F — Tìm hiểu giới hạn FQDN và thiết kế egress gateway

> **Mục tiêu:** xử lý external dependency mà không mở allow-all egress.

### 36.1. Kịch bản

Orders API cần gọi `api.partner.example` qua HTTPS. DNS có thể trả nhiều IP và thay đổi theo thời gian. NetworkPolicy chuẩn chỉ hỗ trợ peer selectors/IPBlocks/ports, không có FQDN selector.

### 36.2. Bài tập

1. Vì sao allowlist một IP resolve hôm nay có thể gây outage hoặc mở sai đích ngày mai?
2. Thiết kế app chỉ được egress tới một gateway nội bộ.
3. Gateway enforce FQDN/TLS/auth, logging và policy owner như thế nào?
4. Nếu dùng CNI FQDN extension, cần kiểm TTL/cache/IPv4/IPv6/version gì?
5. Tại sao allow-all egress làm mất mục tiêu least privilege?
6. Kiểm proxy bypass/direct egress bằng negative test trong sandbox.
7. Ghi exception/destination scope và monitoring.
8. Xác định behavior khi egress gateway unavailable.

### 36.3. Đáp án

Ưu tiên egress gateway/proxy hoặc CNI extension được platform hỗ trợ, có integration tests và failure behavior rõ. Không tuyên bố vanilla NetworkPolicy kiểm FQDN.

### 36.4. PASS

Có destination control được enforce, direct egress negative test bị chặn và monitoring/audit evidence.

## 37. Lab G — Đối chiếu PodSpec, runtime identity và image evidence

> **Mục tiêu:** nối admission decision tới container đang chạy thật.

### 37.1. Read-only commands

```bash
kubectl -n baseline-lab get pods -l app=orders-api -o wide
kubectl -n baseline-lab describe pods -l app=orders-api
kubectl -n baseline-lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

### 37.2. Nhiệm vụ

- Đối chiếu Deployment desired image digest và runtime imageID.
- Resolve OCI index→child digest theo Node architecture.
- Kiểm từng container, init container và injected sidecar.
- Xác nhận Pod UID, namespace, node, phase, Ready condition.
- Đọc effective securityContext và ServiceAccount token automount.
- Xác nhận scanner/SBOM/signature/provenance có subject đúng artifact.
- Nếu imageID trống vì Pod Pending/ImagePullBackOff, ghi NOT VERIFIED.
- Kiểm events/logs đã sanitize; không dump environment/Secrets.

### 37.3. Đáp án

Admission PASS không đảm bảo image đã pull/chạy; desired spec và actual runtime identity là evidence khác nhau. Một Pod Ready nhưng imageID không map tới approved digest là UNKNOWN.

### 37.4. PASS

Mọi containers trong scope có Pod UID, Node/architecture, desired/actual image identity, image trust evidence và effective securityContext.

## 38. Lab H — Kiểm positive/negative NetworkPolicy end-to-end

> **Mục tiêu:** chứng minh allowlist đúng và các luồng ngoài policy bị chặn. Chỉ chạy trong sandbox có CNI hỗ trợ NetworkPolicy.

### 38.1. Test matrix

| ID | Source | Destination | Expected |
|---|---|---|---|
| NET-01 | edge-lab/gateway | baseline-lab/orders-api:8080 | ALLOW |
| NET-02 | baseline-lab/orders-api | kube-system/CoreDNS:53 UDP | ALLOW |
| NET-03 | baseline-lab/orders-api | kube-system/CoreDNS:53 TCP | ALLOW khi DNS path hỗ trợ |
| NET-04 | baseline-lab/orders-api | data-lab/orders-db:5432 | ALLOW |
| NET-05 | untrusted-lab/debugger | baseline-lab/orders-api:8080 | DENY |
| NET-06 | untrusted-lab/debugger | data-lab/orders-db:5432 | DENY nếu DB ingress isolated |
| NET-07 | baseline-lab/orders-api | unrelated Pod:arbitrary-port | DENY |
| NET-08 | baseline-lab/orders-api | arbitrary external IP:443 | DENY trong profile lab cơ bản |

### 38.2. Cách chạy

1. Dùng test source Pod có image approved digest, non-root và resource limits.
2. Ghi source Pod UID/namespace/labels/node trước test.
3. Thử từng flow trong bảng, không scan dải IP hoặc cluster subnets.
4. Thu result từ client, CNI flow logs/policy observability nếu có và destination logs đã sanitize.
5. Chạy lại sau khi policy propagate và trên nhiều node cohorts.
6. Kiểm một Pod không thuộc selector để xác nhận policy không vô tình áp sang workload khác.
7. Lưu timestamp, CNI version, policy revision và test IDs.

### 38.3. Diễn giải kết quả

- Positive flow thất bại: có thể policy quá chặt, selector/port sai, service/endpoint lỗi hoặc app không listen.
- Negative flow thành công: policy chưa enforce, selector sai, policy khác allow, đường traffic bypass hoặc test source không đúng.
- Cả positive và negative đều thất bại: có thể CNI/network/namespace/service infrastructure lỗi; không kết luận policy an toàn.
- Kết quả không ổn định theo node: kiểm policy propagation, CNI agent health và routing differences.

### 38.4. PASS

Tất cả positive flows hoạt động, negative flows bị chặn, kết quả nhất quán theo cohorts và CNI evidence chứng minh enforcement. Không dùng một lần timeout đơn lẻ làm bằng chứng duy nhất.

## 39. Lab I — Troubleshoot tích hợp khi Pod bị deny hoặc mất kết nối

> **Mục tiêu:** phân biệt admission, image, runtime, DNS, Service và CNI issues. Chỉ đọc/kiểm trong namespace lab.

### 39.1. Kịch bản 1: PSA deny

Pod request bị từ chối do privileged hoặc runAsNonRoot không phù hợp.

**Nhiệm vụ:** đọc denial reason; xác định field; sửa Dockerfile/PodSpec hoặc UID; giữ Restricted enforce; chạy positive/negative dry-run lại.

### 39.2. Kịch bản 2: Pod ImagePullBackOff

Image digest placeholder/registry credentials sai hoặc signer/admission policy deny.

**Nhiệm vụ:** kiểm Pod events, registry access, image digest/platform, pull identity và signature verification. Không đổi sang mutable tag hoặc registry public không duyệt để bypass.

### 39.3. Kịch bản 3: Pod Ready nhưng Service timeout

**Nhiệm vụ:** kiểm app bind address/port, Service selector/endpoints, NetworkPolicy ingress allow, gateway namespace labels và CNI enforcement.

### 39.4. Kịch bản 4: DNS timeout

**Nhiệm vụ:** kiểm resolver config, DNS namespace/Pod labels, UDP/TCP 53, NodeLocal DNSCache, CNI policy logs và CoreDNS health. Không mở toàn bộ egress.

### 39.5. Kịch bản 5: DB egress timeout

**Nhiệm vụ:** kiểm app egress allow, DB ingress allow, namespace/Pod selectors, TCP 5432, Service targetPort, database listener, TLS/auth và CNI route. NetworkPolicy allow không thay DB credentials.

### 39.6. Kịch bản 6: Policy YAML tồn tại nhưng external traffic vẫn đi

**Nhiệm vụ:** inventory all policies, selectors, hostNetwork/egress gateway path, CNI support/version và source Pod identity. Ghi NOT SUPPORTED/UNKNOWN nếu chưa có proof.

### 39.7. Kịch bản 7: Read-only root filesystem làm app crash

**Nhiệm vụ:** xác định writable path từ app logs đã sanitize; thêm emptyDir sizeLimit/PVC đúng mục đích; không bật rootfs writable toàn bộ nếu không cần.

### 39.8. Kịch bản 8: Sidecar có CVE

**Nhiệm vụ:** đọc effective PodSpec, scan exact sidecar digest, xác định injector owner và patch image; không chỉ nhìn main app.

### 39.9. PASS

Mỗi symptom được map tới đúng layer, có read-only evidence và cách sửa hẹp; không sử dụng privileged, cluster-admin, secret dumps hoặc allow-all network làm shortcut.

## 40. Lab J — Thực hành tích hợp từ source tới runtime

> **Loại:** bài tổng hợp trong sandbox được cấp quyền. Nếu không có cluster sandbox, thực hiện phần manifest/policy offline và đánh dấu runtime tests NOT RUN. Không dùng production.

### 40.1. Bối cảnh

Team cần triển khai `orders-api` nhận traffic từ gateway, gọi database và DNS. External egress không cần trong profile cơ bản. Cluster dùng Linux nodes, PSA hỗ trợ Restricted và CNI hỗ trợ NetworkPolicy.

### 40.2. Nhiệm vụ theo thứ tự

1. Ghi context, Kubernetes version, CNI/version và namespace ownership.
2. Phân loại workload, data sensitivity, ingress/egress dependencies và owner.
3. Chọn approved base/runtime image digest.
4. Build image non-root; scan secrets/dependencies, tạo SBOM, provenance và signature.
5. Kiểm final image UID/GID, writable paths, CA bundle và app listen port.
6. Tạo namespace lab với PSA Restricted enforce/warn/audit và version pin.
7. Tạo Deployment/Service mẫu, token automount false, resource requests/limits, probes.
8. Server-side dry-run manifest; negative dry-run privileged/hostPath fixture phải DENY.
9. Tạo default-deny ingress/egress chọn orders-api.
10. Mở DNS UDP/TCP 53 tới đúng DNS path.
11. Mở ingress TCP 8080 từ gateway namespace+Pod selector.
12. Mở egress TCP 5432 tới database namespace+Pod selector.
13. Nếu DB ingress isolated, mở ingress DB chỉ từ orders-api.
14. Kiểm all policies cùng chọn Pod và không có allow-all.
15. Kiểm admission-mutated effective PodSpec, init/sidecars.
16. Deploy/canary trong sandbox và kiểm Pod readiness/events.
17. Chạy NET-01..NET-08 positive/negative tests.
18. Kiểm Pod UID/Node/architecture/container imageID.
19. Map imageID về OCI digest/child manifest và SBOM/scanner/signature.
20. Kiểm runtime monitor/alert canary và lưu evidence.
21. Đánh giá availability/data integrity sau NetworkPolicy.
22. Thu cleanup plan cho resources sandbox và evidence retention.
23. Ghi PASS/FAIL/UNKNOWN/NOT RUN cho từng control.
24. Reviewer độc lập xác nhận evidence và quyết định nghiệm thu.

### 40.3. Expected deliverables

- Source commit/PR và Dockerfile.
- Output image digest + platform child digests.
- SBOM, scanner report, signature/provenance verification.
- Namespace PSA labels/version và admission outputs.
- Deployment/Service manifests và effective PodSpec.
- Default-deny + DNS + gateway + DB NetworkPolicies.
- CNI name/version và connectivity test matrix.
- Pod UID/Node/imageID inventory.
- SLO/readiness/events và runtime monitor canary.
- Cleanup/change record, reviewer và residual risks.

### 40.4. Tiêu chí nghiệm thu

**PASS:** applicable controls đều có evidence; PSA positive/negative tests đúng; CNI thực enforce; mọi positive/negative network flows đúng; runtime imageID map artifact approved; không có unknown critical gaps.

**HOLD:** thiếu CNI evidence, DNS path chưa rõ, imageID chưa có, scanner error, DB ingress chưa được kiểm hoặc một negative flow vẫn thành công.

**FAIL:** Pod privileged/hostPath trái policy, unsigned/unapproved image được deploy, egress/ingress ngoài allowlist được chứng minh hoạt động hoặc secrets xuất hiện trong image/logs.

**NOT RUN:** không có sandbox/permission hoặc không có diagnostic image. Không đánh đồng NOT RUN với PASS.

### 40.5. Câu hỏi phản tư

- Nếu đổi gateway namespace label, ai có quyền và policy test nào phát hiện?
- Nếu CoreDNS chuyển sang NodeLocal DNS, rule nào cần cập nhật?
- Nếu app bắt đầu gọi payment partner API, profile egress thay đổi ra sao?
- Nếu sidecar được inject sau CI render, nguồn nào chứng minh image trust?
- Nếu CNI upgrade, connectivity suite nào chạy lại?
- Nếu PSA version pin cũ hơn cluster, kế hoạch nâng version và test thế nào?

## 41. Runbook xử lý lỗi theo thứ tự từ API tới dataplane

Khi một flow fail, không sửa đồng thời nhiều lớp. Thu evidence trước, phân loại tầng, thay đổi một yếu tố và chạy lại cùng test ID.

### 41.1. PSA/admission deny

1. Đọc error/warning từ API server.
2. Xác định PSS version, namespace labels và Pod field vi phạm.
3. Kiểm effective PodSpec gồm mutation/defaulting.
4. Sửa image UID/securityContext/volume đúng nguyên nhân.
5. Chạy lại positive/negative dry-run.
6. Không đổi namespace sang Privileged để bỏ lỗi.

### 41.2. Image pull hoặc signature deny

1. Kiểm exact digest, registry/repository và platform child.
2. Kiểm Pod events và registry authentication metadata.
3. Verify SBOM/scanner/signature/provenance subject.
4. Xác định deny đến từ registry IAM, admission, TLS trust hay image availability.
5. Không dùng tag mutable hoặc image public không duyệt làm workaround.

### 41.3. Pod start nhưng readiness fail

1. Kiểm container logs đã sanitize và probe definitions.
2. Kiểm UID/GID, writable paths, filesystem permissions.
3. Kiểm Service port/targetPort, app bind address và endpoint.
4. Kiểm DNS/DB connectivity trong sandbox.
5. Kiểm CPU/memory throttling/OOM và startup timing.
6. Không nới privileges trước khi xác định root cause.

### 41.4. NetworkPolicy không như mong đợi

1. Kiểm Pod labels/namespace labels được policy chọn.
2. Kiểm policyTypes và rules/ports/protocols.
3. Inventory mọi NetworkPolicies chọn source/destination.
4. Xác nhận CNI/version/enforcement support.
5. Kiểm service routing, node path, hostNetwork và mesh/egress gateway.
6. Thu connectivity evidence theo source Pod UID và destination.
7. Sửa rule hẹp, lặp positive/negative tests.

### 41.5. Không có đủ evidence

Ghi `UNKNOWN`/`NOT VERIFIED` và tạo follow-up cho platform owner. Không điền giả tên CNI, Pod imageID, signer hoặc DNS labels. Một test setup failure không phải security control PASS.

## 42. Rollback và cleanup an toàn trong sandbox

### 42.1. Trước khi apply

- Lưu manifest/revision hiện tại của đúng namespace lab.
- Ghi những resources do bài lab tạo và owner.
- Đảm bảo không chọn namespace production/chia sẻ.
- Kiểm Service dependencies và traffic không đi qua workload thật.
- Xác định cách revert policy/manifests và người có quyền.

### 42.2. Nếu NetworkPolicy chặn luồng cần thiết

- Giữ nguyên default-deny trong sandbox nếu test đang kiểm.
- Đối chiếu dependency map và CNI flow evidence.
- Sửa allow rule đúng source/destination/port.
- Nếu cần phục hồi service sandbox, revert đúng policy resource được lab tạo, không xóa toàn bộ NetworkPolicies.
- Re-run positive/negative suite sau rollback.
- Ghi rõ policy test chưa đạt; không xóa finding chỉ vì traffic hoạt động lại.

### 42.3. Cleanup

Chỉ cleanup resources được lab tạo trong namespace được cấp phép. Xác minh context và file manifest trước khi dùng lệnh delete theo file cụ thể. Không xóa Namespace dùng chung, PVC, registry artifact, Secrets hoặc resources không thuộc lab.

### 42.4. Production change khác lab

Production rollout cần change record, owner, staged rollout, SLO/abort criteria, communication và rollback strategy. Không copy nguyên manifest sample vào prod; thay selectors/ports/digest/labels theo architecture được review.

## 43. Monitoring và runtime verification sau khi áp chuẩn

### 43.1. Signals cần quan sát

- Pod UID, namespace, workload owner, Node/architecture.
- Container desired image, actual imageID và OCI child mapping.
- Effective securityContext và ServiceAccount identity.
- Pod phase, readiness, restart/OOM, admission denials.
- NetworkPolicy/CNI drops, allowed/denied flow observations nếu CNI cung cấp.
- DNS errors, DB connection failures, ingress error rate.
- Unexpected egress destinations và traffic spikes.
- Runtime events như exec, privilege changes hoặc suspicious process behavior theo sensor capabilities.
- Scanner findings mới trên deployed digest.

### 43.2. Runtime monitor không thay connectivity test

Một DaemonSet Ready không chứng minh NetworkPolicy đúng. Dùng synthetic positive/negative tests định kỳ, policy audit và CNI observability để phát hiện drift.

### 43.3. Alert examples

- Pod mới xuất hiện với image digest ngoài approved registry.
- Container chạy UID 0 trong Linux app profile.
- Privileged/hostPath Pod được tạo trái policy.
- Orders-api egress tới destination ngoài allowlist.
- DNS/DB allow flow đột ngột fail trên một node cohort.
- CNI agent mất health hoặc policy enforcement telemetry ngừng.
- NetworkPolicy bị xóa/sửa hoặc trusted namespace label thay đổi.
- Sidecar image digest thay đổi ngoài approved release.
- Pod imageID không xác minh được sau startup.

### 43.4. Tách alert khỏi kết luận incident

Một deny event có thể là test/legitimate traffic; correlate với change window, source identity, policy revision và request context. Không log secrets hoặc raw customer payload để giải thích event.

## 44. Evidence pack và chain-of-verification

Mỗi control cần có **đối tượng được kiểm, nguồn bằng chứng, timestamp, expected result, observed result, reviewer và trạng thái**.

### 44.1. Evidence mẫu

```text
LAB-ID:
Service/workload:
Cluster context and Kubernetes version:
Namespace and PSA enforce/warn/audit labels:
PSS profile and pinned version:
CNI name/version and policy support:
Namespace/Pod labels and label owner:
Source commit and manifest revision:
Dockerfile/base image digest:
Final image/index digest and platform children:
SBOM subject/checksum:
Scanner/version/database timestamp/findings:
Signature/provenance verification:
Pod UID / Node / architecture:
Container name / desired image / actual imageID:
Effective runAsUser/runAsNonRoot:
privileged/allowPrivilegeEscalation/capabilities:
seccompProfile/readOnlyRootFilesystem:
ServiceAccount/automount token/RBAC evidence:
NetworkPolicy names/revisions/selectors/ports:
Positive test IDs and observed outcomes:
Negative test IDs and observed outcomes:
DNS resolver path and results:
Gateway ingress source identity and result:
Database egress/ingress results:
CNI flow/policy evidence:
Pod Ready/SLO/restarts/events:
Runtime monitoring canary and alert result:
Unknowns/exceptions/residual risks:
Owner/reviewer/approval:
Timestamp UTC and evidence references:
Overall status: PASS / FAIL / HOLD / UNKNOWN / NOT RUN
```

### 44.2. Không thu thập dữ liệu nhạy cảm

Evidence không cần chứa Kubernetes Secret values, service tokens, private keys, customer payloads, full process environments hoặc unredacted traces. Lưu references tới evidence store có RBAC/retention và access audit.

### 44.3. Bằng chứng phải gắn đúng version

Ghi Kubernetes version, PSS version pin, CNI/version, admission policy revision, image digest và scanner DB timestamp. Nếu một thành phần thay đổi, test evidence cũ có thể không còn đại diện.

### 44.4. Chain từ source tới runtime

`source commit → build identity → image digest → SBOM/scan/signature → deployment manifest → admission → Pod UID/imageID → connectivity/runtime tests`. Mất một liên kết phải được báo là evidence gap, không suy đoán.

## 45. Checklist nghiệm thu Pod Restricted

### 45.1. Namespace và admission

- [ ] Đúng cluster context/namespace owner, không phải production ngoài change scope.
- [ ] PSA enforce/warn/audit labels đúng profile và version pin.
- [ ] Positive PodSpec fixture được admission chấp nhận.
- [ ] Privileged/hostPath fixture bị admission deny trong namespace Restricted.
- [ ] Effective PodSpec sau admission mutation được kiểm.
- [ ] Init/sidecar images và securityContext không bị bỏ sót.
- [ ] Không có namespace/subject exemption ngoài approved scope.

### 45.2. Image và runtime

- [ ] Image từ registry được duyệt, pin digest.
- [ ] SBOM subject digest khớp output artifact.
- [ ] Scanner report có version/DB timestamp và findings triage.
- [ ] Signature/provenance verified theo trust policy.
- [ ] UID numeric non-root phù hợp image.
- [ ] Privileged false, allowPrivilegeEscalation false.
- [ ] Capabilities drop ALL, không add thừa.
- [ ] Seccomp RuntimeDefault/Localhost profile được kiểm.
- [ ] Read-only rootfs theo org baseline; writable paths có giới hạn.
- [ ] ServiceAccount token tắt nếu không cần Kubernetes API.
- [ ] Resources/probes phù hợp app, Pod Ready và SLO đạt.
- [ ] Actual imageID map được tới approved digest/platform child.

### 45.3. Không tính PASS khi

- Scanner error hoặc thiếu SBOM.
- ImageID trống/không map.
- Namespace chỉ có label nhưng chưa kiểm admission.
- Chưa kiểm injected sidecars.
- Có Pod chạy root hoặc privileged ngoài exception.
- Có unknown control chưa review.

## 46. Checklist nghiệm thu NetworkPolicy và CNI

### 46.1. Dependency map

- [ ] Có sơ đồ ingress/egress theo source namespace/Pod, destination, protocol và port.
- [ ] DNS architecture xác định: CoreDNS, NodeLocal DNSCache hoặc custom resolver.
- [ ] Gateway selectors và trusted namespace labels được platform quản trị.
- [ ] Database selectors/ports đúng Service và Pod listener.
- [ ] External egress có gateway/CNI extension hoặc IP allowlist được review.
- [ ] Health probes, service mesh, node traffic và hostNetwork behavior được xét.
- [ ] Tất cả policies chọn source/destination Pods đã được inventory.

### 46.2. Policy và enforcement

- [ ] Default-deny policy chọn đúng Pod scope và policyTypes.
- [ ] DNS UDP/TCP allow chỉ tới resolver path cần thiết.
- [ ] Ingress allow chỉ từ gateway selector và app port.
- [ ] Egress allow chỉ tới database selector/port.
- [ ] DB ingress policy phù hợp nếu DB cũng ingress-isolated.
- [ ] Không có allow-all rule ngoài risk approval.
- [ ] CNI name/version và NetworkPolicy support được xác minh.
- [ ] Policy propagation/convergence được test trên nhiều node cohorts.
- [ ] Positive flows hoạt động.
- [ ] Negative flows bị chặn.
- [ ] CNI logs/flow evidence hoặc test evidence đủ để chứng minh enforcement.
- [ ] Trusted labels không thể bị tenant spoof.

### 46.3. Runtime và vận hành

- [ ] Pod UID/Node/container/imageID map đúng artifact.
- [ ] Runtime monitoring và alert canary hoạt động.
- [ ] DNS/DB/ingress SLO không regress.
- [ ] CNI upgrade có regression suite.
- [ ] Policy changes có owner, change record, rollout/rollback plan.
- [ ] Cleanup chỉ xóa resources thuộc sandbox.
- [ ] Unknown/NOT RUN không bị gán PASS.

## 47. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| PSS Restricted nghĩa container không còn CVE | PSS kiểm Pod security fields, không quét image |
| PSA labels có nghĩa mọi Pod cũ đã được kiểm | Admission chủ yếu xử lý API requests mới/cập nhật; inventory runtime riêng |
| NetworkPolicy object tồn tại nghĩa CNI enforce | Phải xác minh CNI support và connectivity tests |
| Default-deny vẫn cho DNS | Egress bị isolate; cần DNS allow path |
| DNS allow nghĩa Internet egress allow | DNS và TCP tới external endpoint là flows khác nhau |
| Một ingress allow có thể ghi đè deny rule | NetworkPolicies có semantics additive |
| namespaceSelector + podSelector tách peer giống cùng peer | Cùng peer là AND; peer entries riêng thường là OR |
| Service selector quyết định NetworkPolicy scope | Hai selectors có mục đích khác nhau |
| NetworkPolicy chuẩn hỗ trợ FQDN | API cơ bản không có native FQDN selector |
| NetworkPolicy thay authentication | Cần app auth/mTLS/workload identity riêng |
| Readiness PASS nghĩa database reachable | Probe có thể chỉ kiểm process/endpoint cục bộ |
| runAsNonRoot tự sửa image USER | Image UID/filesystem permissions vẫn phải tương thích |
| ReadOnlyRootFilesystem thuộc PSS Restricted mặc định | Đây thường là hardening bổ sung của tổ chức |
| drop ALL capabilities làm image không có quyền nào | Vẫn cần xét identity, syscalls, mounts, kernel và runtime |
| ServiceAccount token tắt nghĩa RBAC đã xóa | RBAC grants vẫn tồn tại; token mount là một đường credential |
| Signed image nghĩa image an toàn | Signature không thay vulnerability scan/provenance review |
| Scan tag rồi deploy tag là an toàn | Tag mutable; pin digest và verify exact subject |
| Một Pod có một image | Init/sidecars/injected containers có image riêng |
| Admission dry-run kiểm CNI | Dry-run không tạo Pod/traffic |
| Pod Ready chứng minh imageID approved | Phải map actual imageID tới registry artifact |
| NetworkPolicy deny tất cả node traffic | Host/node paths phụ thuộc CNI và kiến trúc |
| Một test trên một node đủ cho mọi cluster | Cần cohorts, architectures và policy propagation checks |
| Allow egress 0.0.0.0/0 là cách fix nhanh hợp lý | Mất least privilege, cần egress gateway hoặc scoped rule |
| Xóa policy là rollback vô hại | Có thể mở lại toàn bộ traffic; cần change approval |
| Không có log deny nghĩa policy không có traffic vi phạm | Logging/telemetry có thể không được bật hoặc bị drop |
| UNKNOWN có thể tính compliant | Unknown là thiếu bằng chứng, không phải PASS |

## 48. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** PSS và PSA khác nhau thế nào?  
**Đáp án:** PSS định nghĩa các mức Pod security; PSA là admission mechanism áp dụng enforce/warn/audit theo cấu hình namespace.

**Câu 2.** PSS Restricted có quét CVE trong image không?  
**Đáp án:** Không. Cần scanner/SBOM/advisory và supply-chain evidence.

**Câu 3.** Tại sao app port 8080 không cần NET_BIND_SERVICE?  
**Đáp án:** Đây là port không đặc quyền; capability không cần thiết nên không add.

**Câu 4.** readOnlyRootFilesystem có phải yêu cầu PSS Restricted bắt buộc không?  
**Đáp án:** Không phải yêu cầu cốt lõi của PSS; có thể là org-specific hardening.

**Câu 5.** Tại sao đặt automountServiceAccountToken false?  
**Đáp án:** Giảm credential trong Pod khi app không cần gọi Kubernetes API; không xóa RBAC grants.

**Câu 6.** Default-deny egress ảnh hưởng DNS thế nào?  
**Đáp án:** DNS traffic cũng có thể bị chặn; phải allow đúng resolver/port/protocol.

**Câu 7.** Tại sao cho phép UDP và TCP port 53?  
**Đáp án:** DNS thường dùng UDP nhưng có thể fallback/truncate/retry qua TCP.

**Câu 8.** namespaceSelector và podSelector trong cùng peer object có logic gì?  
**Đáp án:** Kết hợp AND: Pod phải match selector và thuộc namespace match.

**Câu 9.** Hai peer entries tách biệt trong from có logic gì?  
**Đáp án:** Thường là OR; có thể mở rộng nguồn được phép.

**Câu 10.** Vì sao labels trusted cần RBAC bảo vệ?  
**Đáp án:** Tenant có thể tự gán labels nếu được phép sửa, làm giả nguồn gateway/database trusted.

**Câu 11.** NetworkPolicy có tính cộng gộp không?  
**Đáp án:** Có. Nhiều policies chọn cùng Pod cộng dồn các traffic được phép.

**Câu 12.** Kubernetes NetworkPolicy chuẩn có FQDN selector không?  
**Đáp án:** Không; dùng egress gateway/proxy hoặc CNI extension có support.

**Câu 13.** CNI không hỗ trợ NetworkPolicy, object vẫn tồn tại. Có PASS không?  
**Đáp án:** Không; policy enforcement là NOT SUPPORTED/UNKNOWN.

**Câu 14.** Server-side dry-run chứng minh điều gì?  
**Đáp án:** API schema/authorization/admission behavior cho request; không tạo Pod hay kiểm network dataplane.

**Câu 15.** Vì sao DB ingress policy có thể cần dù app egress allow đã có?  
**Đáp án:** DB Pod có thể bị ingress-isolated; cần allow source app ở phía đích.

**Câu 16.** Service selector có giống NetworkPolicy selector không?  
**Đáp án:** Không. Service chọn endpoints; NetworkPolicy chọn Pods chịu policy.

**Câu 17.** App Ready nhưng DB connection fail, kiểm gì?  
**Đáp án:** Probe semantics, DNS, Service/endpoints, egress/ingress policies, CNI, port và database listener.

**Câu 18.** Image tag pinning có đủ ngăn TOCTOU không?  
**Đáp án:** Không nếu tag mutable; dùng immutable digest và map OCI index/child manifests.

**Câu 19.** ImageID runtime khác OCI index digest có thể hợp lệ không?  
**Đáp án:** Có; runtime có thể báo platform child digest/CRI-specific format, cần resolve mapping.

**Câu 20.** Sidecar được inject sau render có cần scan không?  
**Đáp án:** Có; kiểm effective PodSpec và actual imageID từng container.

**Câu 21.** Một policy default-deny được apply, traffic vẫn ra ngoài. Nguyên nhân có thể là gì?  
**Đáp án:** CNI không enforce, selector sai, policy khác allow, hostNetwork/node path hoặc egress gateway.

**Câu 22.** Vì sao không cho phép egress 0.0.0.0/0 để sửa partner timeout?  
**Đáp án:** Nó mở rộng egress quá mức; cần xác định destination và dùng gateway/CNI-specific control.

**Câu 23.** UID non-root có bảo đảm app ghi được emptyDir không?  
**Đáp án:** Không; phải kiểm volume ownership, permissions, fsGroup/CSI semantics và UID thực.

**Câu 24.** Khi scanner báo ERROR nhưng findings rỗng, trạng thái gì?  
**Đáp án:** UNKNOWN/FAIL theo gate; không được coi là zero vulnerabilities.

**Câu 25.** NetworkPolicy PASS nhưng app không có mTLS/auth, đã an toàn chưa?  
**Đáp án:** Chưa. NetworkPolicy lọc đường IP/port, không thay xác thực và phân quyền ở application layer.

**Câu 26.** Nếu NodeLocal DNSCache thay CoreDNS path, cần làm gì?  
**Đáp án:** Xác nhận DNS path/CNI behavior với platform, sửa policy hẹp và chạy lại DNS/negative tests.

**Câu 27.** Vì sao test phải chạy trên nhiều node cohorts?  
**Đáp án:** Policy propagation, routing, CNI agents, OS/architecture và node-local services có thể khác.

**Câu 28.** Nếu imageID rỗng do Pod Pending, có thể tính PASS không?  
**Đáp án:** Không; NOT VERIFIED cho đến khi runtime artifact identity được xác minh.

**Câu 29.** Khi NetworkPolicy mới làm outage, có nên xóa mọi policies không?  
**Đáp án:** Không. Xác định rule thiếu và sửa hẹp; production rollback cần approval và đánh giá exposure.

**Câu 30.** Điều kiện tổng hợp để kết luận lab PASS là gì?  
**Đáp án:** PSS positive/negative tests đúng, Pod runtime hardening đạt, image trust được xác minh, CNI enforce, positive/negative flows đúng, health/SLO đạt và evidence đầy đủ.

## 49. Thuật ngữ trọng tâm

- **Container image:** artifact chứa filesystem/config/metadata để runtime tạo container.
- **Image digest:** content-addressed identity của OCI manifest hoặc index.
- **OCI image index:** object tham chiếu nhiều platform manifests.
- **Platform child manifest:** image manifest cụ thể cho OS/architecture.
- **SBOM:** danh sách components của software artifact, thường theo SPDX hoặc CycloneDX.
- **Vulnerability scan:** đối chiếu packages/artifacts với advisory database tại thời điểm scan.
- **Provenance:** thông tin về source, builder, inputs và quá trình tạo artifact.
- **Signature/attestation:** bằng chứng integrity/issuer hoặc claim gắn với artifact subject.
- **PSS:** Pod Security Standards, định nghĩa các mức Privileged/Baseline/Restricted.
- **PSA:** Pod Security Admission, cơ chế enforce/warn/audit PSS.
- **Restricted:** profile PSS hạn chế cấu hình Pod mạnh hơn Baseline.
- **SecurityContext:** cấu hình user/group, capabilities, seccomp và các thuộc tính bảo mật của Pod/container.
- **runAsNonRoot:** yêu cầu container chạy với user không phải root.
- **allowPrivilegeEscalation:** kiểm soát một số đường tăng quyền của process.
- **Linux capability:** quyền nhỏ lẻ được tách từ quyền root truyền thống.
- **seccomp:** lọc system calls trên Linux theo profile.
- **readOnlyRootFilesystem:** root filesystem của container ở chế độ read-only.
- **NetworkPolicy:** API mô tả ingress/egress rules cho Pod traffic.
- **CNI:** plugin/network implementation kết nối Pods và có thể thực thi NetworkPolicy.
- **Default-deny:** policy cô lập traffic của Pod được chọn cho tới khi allow rule phù hợp.
- **podSelector:** chọn Pods theo labels trong namespace policy.
- **namespaceSelector:** chọn namespaces theo labels.
- **Peer:** nguồn/đích trong NetworkPolicy rule.
- **Additive semantics:** nhiều NetworkPolicies chọn cùng Pod cộng dồn traffic được phép.
- **Ingress:** traffic đi vào Pod.
- **Egress:** traffic đi ra từ Pod.
- **CoreDNS:** DNS service phổ biến trong Kubernetes clusters.
- **NodeLocal DNSCache:** DNS cache chạy trên node, có thể thay đổi network path.
- **FQDN:** fully qualified domain name, ví dụ api.partner.example.
- **Egress gateway:** proxy/gateway kiểm soát external destinations.
- **Service selector:** labels dùng để xác định Service endpoints.
- **ServiceAccount:** identity Kubernetes gắn với Pod/API requests.
- **RBAC:** phân quyền verbs/resources cho users/groups/service accounts.
- **Workload identity:** identity được cấp cho workload để truy cập dịch vụ ngoài cluster.
- **Admission:** giai đoạn API server xử lý request trước khi persist.
- **Effective PodSpec:** Pod configuration sau mutation/defaulting/admission.
- **Pod UID:** định danh duy nhất của một Pod instance.
- **imageID:** identity image mà container runtime báo cho Pod status.
- **TOCTOU:** chênh lệch giữa artifact được kiểm và artifact được sử dụng nếu reference thay đổi.
- **Positive test:** xác minh traffic/behavior hợp lệ được phép.
- **Negative test:** xác minh traffic/behavior trái policy bị chặn.
- **Runtime verification:** kiểm actual Pod/container identity và behavior.
- **Cohort:** nhóm node/workload theo OS, architecture, runtime hoặc trust tier.
- **UNKNOWN/NOT VERIFIED:** chưa có đủ bằng chứng để kết luận đạt.
- **Policy drift:** cấu hình live khác baseline/source-of-truth đã duyệt.
- **Defense in depth:** kết hợp nhiều lớp prevention, detection và response.

## 50. Tài liệu tham khảo chính thức

Các liên kết dưới đây giúp đối chiếu semantics theo Kubernetes, CNI, container runtime và công cụ thực tế. Luôn đọc phiên bản tương ứng với cluster đang chạy; không mặc định mọi managed Kubernetes/CNI có cùng behavior.

### 50.1. Pod Security Standards và Kubernetes security

- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Enforce Pod Security Standards by Namespace Labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Dynamic Admission Control: https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/

### 50.2. NetworkPolicy và networking

- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Services: https://kubernetes.io/docs/concepts/services-networking/service/
- Kubernetes — DNS for Services and Pods: https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/
- Kubernetes — Debugging DNS Resolution: https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/
- Cilium Network Policy: https://docs.cilium.io/en/stable/security/policy/
- Calico NetworkPolicy: https://docs.tigera.io/calico/latest/network-policy/
- Kubernetes — Network Plugins: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/

Cilium/Calico docs mô tả tính năng của implementation cụ thể; không chuyển selector/FQDN behavior từ một CNI sang cluster khác nếu chưa xác nhận version/support.

### 50.3. Workloads, probes và resources

- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — CronJobs: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
- Kubernetes — Init Containers: https://kubernetes.io/docs/concepts/workloads/pods/init-containers/
- Kubernetes — Sidecar Containers: https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/
- Kubernetes — Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Resource Management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/

### 50.4. Image, SBOM, scanner và provenance

- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- Dockerfile Best Practices: https://docs.docker.com/build/building/best-practices/
- Docker Build Secrets: https://docs.docker.com/build/building/secrets/
- SLSA Specification: https://slsa.dev/spec/
- in-toto: https://in-toto.io/
- Sigstore Cosign: https://docs.sigstore.dev/cosign/
- SPDX: https://spdx.dev/
- CycloneDX: https://cyclonedx.org/
- Trivy: https://trivy.dev/
- Grype: https://github.com/anchore/grype
- NIST SP 800-190 — Application Container Security Guide: https://csrc.nist.gov/pubs/sp/800/190/final
- CISA Kubernetes Hardening Guidance: https://www.cisa.gov/resources-tools/resources/kubernetes-hardening-guidance

## 51. Tổng kết: Restricted Pod chỉ là một nửa, NetworkPolicy phải được chứng minh

Bài thực hành đã nối hai nhóm kiểm soát thường bị làm rời rạc: **Pod security admission/runtime hardening** và **network isolation**. PSS Restricted giảm quyền của container; default-deny NetworkPolicy thu hẹp traffic; CNI connectivity tests chứng minh dataplane thực sự áp rule; supply-chain evidence chứng minh image chạy là artifact đã được duyệt.

Mười nguyên tắc cần nhớ:

1. **Đúng context trước khi thao tác:** xác nhận cluster/namespace sandbox, owner và quyền.
2. **Pin PSS version:** enforce/warn/audit phải gắn version và được nâng cấp có kiểm thử.
3. **Build image non-root:** UID/GID rõ ràng, dependency/base được scan và output digest được ký.
4. **Giảm quyền Pod/container:** no privileged, no escalation, drop capabilities, seccomp; writable paths có giới hạn.
5. **Không mount token thừa:** tắt ServiceAccount automount nếu app không gọi Kubernetes API; RBAC least privilege khi cần.
6. **Map traffic trước default-deny:** xác định DNS, gateway, database, probes, service mesh và external dependencies.
7. **Mở rule hẹp:** selectors/ports/protocols đúng, namespace labels được bảo vệ, không allow-all egress.
8. **Kiểm CNI thực thi:** NetworkPolicy object không phải bằng chứng dataplane; positive/negative tests là bắt buộc.
9. **Verify runtime:** effective PodSpec, Pod UID, Node, architecture và actual imageID từng container; map về SBOM/scanner/signature.
10. **Giữ trạng thái trung thực:** PASS chỉ khi evidence đủ; UNKNOWN/NOT RUN/HOLD phải được ghi và giao owner.

### 51.1. Chuỗi kiểm chứng end-to-end

```mermaid
flowchart LR
    Source["Reviewed source + Dockerfile"]
    Build["Trusted build + non-root image"]
    Artifact["Digest + SBOM + scan + provenance + signature"]
    Manifest["Deployment + PSA Restricted"]
    Policy["Default-deny + DNS/gateway/DB allow rules"]
    Admission["API admission positive/negative tests"]
    CNI["CNI connectivity positive/negative tests"]
    Runtime["Pod UID + Node + imageID + securityContext"]
    Evidence["SLO + monitoring + evidence review"]
    Source --> Build --> Artifact --> Manifest --> Policy --> Admission --> CNI --> Runtime --> Evidence
```

### 51.2. Câu hỏi cuối cùng

**Pod có được admission chấp nhận?** **Process có chạy non-root và đúng securityContext?** **Traffic nào được phép và traffic nào bị chặn?** **CNI có thực thi?** **Image thực tế đang chạy có đúng digest đã scan/ký?** **Có bằng chứng runtime và health?**

Nếu không trả lời được, trạng thái là UNKNOWN/NOT VERIFIED. Không dùng một nhãn Restricted, một NetworkPolicy object hoặc một Pod Ready condition để đại diện cho toàn bộ bảo mật.

**Thông điệp cốt lõi:** Một Pod Restricted chỉ có giá trị khi image và runtime identity đáng tin, còn NetworkPolicy chỉ có giá trị khi CNI thực sự enforce đúng luồng. Triển khai an toàn là một chuỗi có thể tái lập: **build đúng artifact → admission đúng profile → chỉ mở traffic cần thiết → kiểm chứng dataplane → xác minh runtime → lưu evidence và theo dõi drift**.

