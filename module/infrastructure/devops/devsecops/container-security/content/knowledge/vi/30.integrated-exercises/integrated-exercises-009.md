# Phát hiện, cô lập và điều tra container có hành vi bất thường

> **Module:** DEVSECOPS_CONTAINER_SECURITY — Bảo mật container xuyên suốt build, phân phối và vận hành workload.  
> **Chương:** Thực hành tổng hợp  
> **Trọng tâm:** Phát hiện hành vi bất thường trong container/Pod, đánh giá phạm vi, cô lập có kiểm soát, bảo toàn chứng cứ, điều tra nguyên nhân, loại bỏ nguồn xâm nhập, khôi phục và xác minh sau sự cố.

## 1. Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Nhận diện tín hiệu bất thường từ runtime, process, network, filesystem, Kubernetes API, IAM/secrets, image registry và CI/CD.
2. Phân biệt alert, suspicious activity, confirmed incident, policy violation và false positive bằng evidence.
3. Liên kết cluster, namespace, Pod UID, container ID, imageID/digest, node, controller, service owner và timestamps.
4. Đánh giá mức nghiêm trọng theo exploit evidence, privilege, ingress/egress, dữ liệu, credentials và blast radius.
5. Lập kế hoạch containment cho Pod/container/node/namespace/network/identity mà không phá hủy evidence hoặc gây outage ngoài kiểm soát.
6. Hiểu giới hạn của Kubernetes NetworkPolicy, CNI, cloud firewall, service mesh và provider-managed runtimes.
7. Thu metadata, logs, audit events, image provenance, runtime telemetry và snapshots theo chain of custody.
8. Điều tra process lạ, outbound connection, file drift, service-account token access, image mismatch và privilege escalation.
9. Phân biệt containment, eradication, rebuild, recovery và verified closure.
10. Rebuild từ trusted source, rotate credentials có phạm vi, deploy digest mới và xác minh toàn bộ workload liên quan.
11. Thực hành lab offline hoặc chỉ đọc; không chạy malware, không truy cập Secret payload và không thay đổi production.
12. Viết incident timeline, evidence inventory, decision log, owner/action/deadline và post-incident improvement.

## 2. Kịch bản tích hợp

Một dịch vụ payments-api chạy trên Kubernetes production. SOC nhận cảnh báo từ runtime sensor: một container có process tree khác baseline và outbound traffic tới destination chưa có trong allowlist. Cùng thời điểm:

- Pod đang dùng image digest không khớp release record.
- Container vừa restart; tên Pod giữ nguyên nhưng container ID đã đổi.
- Namespace có ServiceAccount được gán ClusterRole rộng hơn nhu cầu ứng dụng.
- Node agent cũng có quyền host-level và đang phát telemetry; cô lập node có thể ảnh hưởng nhiều dịch vụ.
- Deployment mới đã merge nhưng old ReplicaSet và CronJob template vẫn tham chiếu image cũ.

Đội ứng phó phải xác định alert có đúng workload không, hành vi có được giải thích bởi release hợp lệ không, có credential misuse/data access/persistence không, phạm vi tới đâu, cần cô lập gì, phải giữ evidence nào, có cần rotate credentials không, image/pipeline nào phải rebuild và điều kiện nào đủ để tuyên bố xử lý xong.

Dữ liệu và tên trong bài đều là **ví dụ giả lập**, không mô tả hệ thống thật.

## 3. Nguyên tắc ứng phó container

### 3.1. Ưu tiên an toàn, phạm vi và chứng cứ

- **Không xóa ngay Pod/container đáng ngờ** chỉ để làm dashboard sạch. Việc xóa có thể làm mất writable layer, process context, ephemeral state và runtime metadata.
- **Không chạy lại image nghi nhiễm** để tái hiện hành vi. Dùng evidence đã thu, static inspection và sandbox forensic được phê duyệt.
- **Không dùng kubectl exec vào container nghi bị xâm nhập** để “xem thử”. Lệnh exec có thể tạo process mới, thay đổi trạng thái và làm sai evidence.
- **Không dump Secret payload, token, private key hoặc environment chứa credentials** vào ticket/chat.
- **Không cordon, drain, delete hoặc scale production** khi chưa đánh giá blast radius và có quyền phê duyệt.
- **Không giả định NetworkPolicy mặc định chặn traffic**; phải kiểm CNI, policies đang tồn tại và đường đi ngoài cluster.
- **Không dùng tên Pod hoặc mutable tag làm identity lâu dài**; phải lưu Pod UID, container ID, digest type và timestamps.
- **Không coi Kubernetes Events là Kubernetes API Audit**; đây là hai nguồn khác nhau.
- **Không khẳng định đã vá khi mới build image**; cần runtime readback cho toàn bộ affected scope.

### 3.2. Trạng thái incident

| Trạng thái | Ý nghĩa | Bằng chứng tối thiểu |
|---|---|---|
| ALERT_OPEN | Tín hiệu được tạo, chưa triage | Alert ID, source, event time |
| TRIAGE | Đang xác định asset/hành vi | Pod/container identity, baseline, owner |
| SUSPECTED | Nhiều tín hiệu đáng tin, chưa xác nhận | Correlated telemetry và gaps |
| CONFIRMED | Đủ căn cứ theo incident policy | Incident lead decision + evidence |
| CONTAINMENT_IN_PROGRESS | Biện pháp giảm exposure đang triển khai | Change/approval, scope, monitoring |
| CONTAINED | Exposure được hạn chế và kiểm chứng | Effective network/identity/workload state |
| INVESTIGATING | Phân tích phạm vi và nguyên nhân | Evidence inventory, timeline, hypotheses |
| ERADICATING | Loại bỏ nguồn gốc/persistence | Trusted rebuild, identity remediation |
| RECOVERING | Phục hồi từng phần theo canary | Health, security and business validation |
| RESOLVED_VERIFIED | Scope đã xử lý và kiểm tra đạt | Runtime readback, residual risk approval |
| MONITORING | Theo dõi tái xuất hiện | Detection coverage, review window |
| CLOSED | IR/owner phê duyệt kết thúc | Closure report, actions, retention |

Một alert có thể đóng là false positive sau triage, nhưng cần ghi lý do và bằng chứng. Không biến suspected thành confirmed chỉ vì scanner severity là Critical.

## 4. Kiến trúc tín hiệu và nguồn phát hiện

### 4.1. Nguồn telemetry

| Nguồn | Dấu hiệu hữu ích | Giới hạn |
|---|---|---|
| Runtime sensor (eBPF/Falco/Tetragon hoặc tương đương) | Process execution, syscall, namespace/capability, file/network activity | Phụ thuộc kernel/runtime, rule coverage và event drops |
| Kubernetes API/Audit | Pod create/update/exec, RBAC changes, ServiceAccount, ephemeral containers | Audit policy/sink/retention quyết định coverage |
| Container runtime/CRI | Container ID, image reference/imageID, start/stop, exit reason | Raw imageID format tùy runtime |
| Node OS logs | systemd/journald, audit subsystem, kernel, kubelet, CRI | Cần quyền node và historical retention |
| CNI/network flow | DNS, ingress/egress, denied/allowed flows | Flow record không luôn có process identity |
| Cloud control plane | IAM, KMS, load balancer, security group, registry/API audit | Managed provider và customer access khác nhau |
| Registry | Push, tag mutation, delete, pull identity, signature/attestation | Tag hiện tại không cho biết mọi digest lịch sử |
| CI/CD | Source commit, builder, workflow, artifact digest, secrets access audit | CI success không chứng minh production đã rollout |
| Application telemetry | Authentication anomalies, errors, data access, business actions | Cần bảo vệ PII và phân quyền |
| Threat intel/advisories | Known exploited CVE, publisher/digest notices | Không tự chứng minh workload bị compromise |

### 4.2. Nhóm hành vi cần phát hiện

**Process bất thường**

- Process hoặc binary không thuộc baseline workload.
- Shell/interpreter xuất hiện trong image production vốn không cần shell.
- Package manager, download utility hoặc debug tool chạy bất thường.
- Process tree/parent-child relationship không phù hợp với entrypoint.
- CPU/memory/process count tăng đột biến, có thể là crypto-mining hoặc loop bất thường.
- Process cố truy host namespaces, devices, runtime socket hoặc metadata service.

**Network bất thường**

- Egress tới domain/IP/ASN mới, hiếm hoặc không liên quan chức năng.
- DNS query tăng mạnh hoặc pattern không phù hợp baseline.
- Kết nối tới destination bị policy cấm, port/protocol lạ, beacon-like periodicity.
- Workload không có nhu cầu outbound nhưng phát sinh kết nối Internet.
- Data transfer volume/timing khác thường từ service xử lý dữ liệu nhạy cảm.
- Pod gọi Kubernetes API bằng identity không phù hợp nhiệm vụ.

**Filesystem và cấu hình**

- Executable/file mới xuất hiện trong writable layer.
- Binary checksum thay đổi so với image filesystem baseline.
- File permission/setuid/capability hoặc mount thay đổi.
- Config/entrypoint/command khác GitOps desired state.
- Volume/hostPath/runtime socket xuất hiện ngoài approved template.
- Image reference hoặc runtime digest không khớp release evidence.

**Identity và Kubernetes API**

- ServiceAccount token được dùng từ workload không tương ứng.
- Tạo Role/ClusterRole/Binding mới hoặc thêm quyền wildcard.
- Pod/DaemonSet privileged hoặc hostPath được tạo ngoài change.
- Ephemeral debug container được thêm bất thường.
- Exec/attach/port-forward từ identity hoặc thời điểm không bình thường.
- Cloud IAM role hoặc registry token được dùng từ node/service không dự kiến.

### 4.3. Một alert riêng lẻ không phải kết luận

Shell trong container có thể là debug session được phê duyệt; outbound tới domain mới có thể là endpoint nhà cung cấp; CPU tăng có thể do batch job; image digest mismatch có thể do OCI index/manifest semantics hoặc mirror. Triage phải kiểm nhiều nguồn độc lập, thời gian, owner, change records và runtime identity.

## 5. Chuỗi xử lý incident end-to-end

```mermaid
flowchart TD
  A["Detect: runtime, API, network, registry, app"] --> B["Triage: verify identity, timeline, baseline"]
  B --> C{"Credible security incident?"}
  C -- "No" --> FP["Document false positive / tuning action"]
  C -- "Yes / uncertain high risk" --> D["Declare incident and assign commander"]
  D --> E["Preserve volatile and durable evidence"]
  E --> F["Contain workload, network, node or identity"]
  F --> G["Investigate scope, persistence and data impact"]
  G --> H["Eradicate: revoke, rebuild, patch, policy fix"]
  H --> I["Recover with canary and security checks"]
  I --> J["Runtime readback and enhanced monitoring"]
  J --> K["Verified closure and post-incident review"]
```

Thứ tự có thể thay đổi. Nếu đang exfiltrate dữ liệu hoặc có known exploited behavior, containment có thể phải bắt đầu ngay trong lúc thu bằng chứng tối thiểu khả thi. IR lead cân bằng bảo toàn chứng cứ và giảm thiệt hại; không trì hoãn containment để hoàn thiện biểu mẫu.

## 6. Triage trong những phút đầu

### 6.1. Xác thực alert

Thu các trường:

- Alert ID, rule name/version, sensor/source, severity và confidence.
- Event occurrence time, sensor event time, SIEM ingest time và alert creation time.
- Cluster/account/project, region, node pool, namespace.
- Pod name và Pod UID, owner/controller UID.
- Container name/kind (regular/init/ephemeral), full container ID.
- Declared image reference, raw runtime imageID, digest type nếu đã resolve.
- Service ID, business owner, on-call và environment.
- Process identity/parent process, executable hash/path (nếu sensor thu được).
- Network source/destination metadata, protocol, bytes, DNS metadata theo policy.
- Related API audit, registry, CI/CD, cloud IAM events.
- Approved deployments, maintenance, autoscaling, debugging sessions trong time window.

### 6.2. Kiểm tra giả thuyết

1. **Change correlation:** Có deployment/rollout/config/feature flag/cron schedule hợp lệ ngay trước alert không?
2. **Image identity:** Runtime imageID có resolve tới release digest đã ký không? Đã xử lý multiarch index/manifest đúng chưa?
3. **Workload behavior:** Hành vi có phù hợp chức năng, startup script, health check, telemetry sidecar hoặc batch job không?
4. **Identity:** ServiceAccount/Cloud identity có quyền và activity đúng với workload không?
5. **Network:** Destination có thuộc approved dependency/proxy/observability endpoint không?
6. **Host exposure:** Pod có privileged, hostPID, hostNetwork, hostPath, device hoặc runtime socket không?
7. **Scope:** Cùng digest/service account/node/CI builder có xuất hiện ở cluster khác không?
8. **Evidence confidence:** Event có timestamp/Pod UID/containerID đầy đủ? Có nguồn độc lập xác nhận không?

### 6.3. Phân mức độ

| Mức | Tín hiệu điển hình | Hành động |
|---|---|---|
| P1/Critical | Credible active exploitation, sensitive data exfiltration, privileged host access hoặc nhiều services affected | Major incident, incident commander, containment khẩn theo runbook |
| P2/High | Runtime compromise nghi ngờ mạnh, credential misuse, unapproved privileged workload, egress đáng ngờ từ production | IR/SOC + Platform/App owner, ưu tiên containment và evidence |
| P3/Medium | Policy drift, suspicious behavior chưa xác nhận, scope hẹp/ít quyền | Triage có deadline, thu evidence và kiểm changes |
| P4/Low | Baseline deviation có khả năng benign, không có impact evidence | Owner review, tune detection nếu chứng minh false positive |

Đây là mô hình minh họa; severity policy của tổ chức có thể khác. Severity không quyết định chỉ từ CVSS hoặc một rule label.

## 7. Xác định phạm vi và blast radius

### 7.1. Từ container tới service

Lập identity graph:

**cluster → namespace → Pod UID → containerID → imageID/digest → controller UID → service ID → owner**

Mở rộng theo:

- Cùng image digest/index/platform manifest.
- Cùng base image/build run/source commit/builder identity.
- Cùng ServiceAccount/Role/ClusterRoleBinding hoặc cloud workload identity.
- Cùng node/node pool/runtime version.
- Cùng secret reference/KMS permission class (chỉ metadata, không payload).
- Cùng registry repository/push principal/signing identity.
- Cùng egress destination, ingress route, service mesh identity.
- Cùng deployment revision/old ReplicaSet/CronJob/Job/StatefulSet/DaemonSet.
- Các clusters/regions có mirror hoặc artifact digest giống nhau.

### 7.2. Declared, observed, historical và external scope

- **Declared:** GitOps, Helm/Kustomize, Deployment/StatefulSet/DaemonSet/CronJob templates.
- **Observed:** live PodSpec, Pod UID, per-container statuses, runtime imageID, node và network telemetry.
- **Historical:** events/logs/snapshots trước khi Pod restart/GC.
- **External:** registry, CI, cloud IAM, load balancer, vault, managed service revisions/tasks.

Chỉ dùng desired state sẽ bỏ sót drift/old Pods; chỉ dùng live API có thể bỏ sót Jobs đã hoàn thành; chỉ dùng registry tags không biết exact bytes runtime từng chạy.

### 7.3. Xác định service owner đáng tin

Pod label team có thể hữu ích nhưng không phải luôn authoritative. Join bằng controller UID, namespace ownership, service catalog, GitOps repository, release metadata và on-call registry. Nếu không resolve được owner, ghi OWNER_UNKNOWN và escalation tới Platform; không giao incident theo label tự khai.

## 8. Bảo toàn chứng cứ và chain of custody

### 8.1. Evidence nên giữ

| Evidence | Mục tiêu | Lưu ý |
|---|---|---|
| Alert/raw event | Rule, source, timestamp, confidence | Giữ event ID và raw source reference |
| Pod/Controller snapshot | UID, owner, spec, node, service account | Redact env/annotations có secrets |
| Container status | Container ID, image, imageID, restart count, state | Lưu từng container kind |
| Runtime process/network events | Process tree, file/network behavior | Giữ event time và sensor/rule version |
| Node/runtime logs | Kubelet/CRI/kernel/audit | Quyền node/provider và retention riêng |
| Kubernetes API Audit | Actor, verb, resource, response/time | Policy có thể redact/exclude fields |
| Registry/CI provenance | Digest, signer, builder, source commit, push actor | Không đưa signing private key vào evidence |
| Network/cloud flow logs | Source/destination/time/bytes/decision | Bảo vệ PII và customer metadata |
| Service/application logs | Business actions/errors/auth outcomes | Chỉ giữ dữ liệu cần thiết |
| Forensic snapshot | Approved volume/memory/runtime artifacts | Cần IR procedure, custody và privacy approval |

### 8.2. Mẫu evidence manifest

```yaml
# Mẫu hồ sơ, không phải Kubernetes resource.
incidentId: IR-LAB-009
evidence:
  - evidenceId: EV-001
    type: kubernetes-pod-metadata
    source: authorized-kubernetes-api-snapshot
    clusterId: lab-cluster-a
    namespace: payments
    podUid: pod-uid-placeholder
    collectedAtUtc: "2026-12-14T09:30:00Z"
    collector: incident-response-readonly
    toolVersion: "record-actual-version"
    rawEvidenceRef: "restricted-store://IR-LAB-009/EV-001"
    integrity:
      algorithm: SHA-256
      digest: "calculated-by-approved-evidence-pipeline"
    redaction: "secret-values-omitted"
    collectedBy: "authorized-responder"
    reviewer: "evidence-custodian"
```

Các giá trị là placeholder. Không ghi digest giả như thể đã hash thật; không lưu Secret data hoặc raw tokens vào ticket. Evidence store cần ACL, retention, immutable/versioned storage theo policy và log truy cập.

### 8.3. Chain of custody

1. Ghi ai thu, khi nào (UTC), từ source nào, công cụ/version/quyền gì.
2. Giữ raw source reference, không chỉ bản tóm tắt đã chỉnh sửa.
3. Hash evidence file bằng pipeline được duyệt; ghi algorithm và digest thực.
4. Ghi mọi lần chuyển giao, truy cập, redaction, parsing hoặc transformation.
5. Phân biệt bản gốc với bản đã lọc/ẩn dữ liệu.
6. Đồng bộ thời gian nguồn; ghi clock skew và event time vs ingest time.
7. Chỉ truy cập theo incident role; không copy evidence sang chat công khai.
8. Khi evidence thiếu, ghi gap và tác động lên kết luận, không tạo dữ liệu thay thế.

## 9. Thu thập Kubernetes metadata chỉ đọc

### 9.1. Preflight và quyền

Dùng đúng context/namespace/cluster mà responder được cấp. kubectl get là read-only ở cấp resource nhưng vẫn tạo API audit event và có thể bị rate-limit. Nếu bị Forbidden, ghi permission gap và nhờ người có quyền thu theo runbook; **không xin cluster-admin hoặc impersonate**.

```bash
kubectl config current-context
kubectl version -o yaml

ns="payments"
kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,SA:.spec.serviceAccountName'
```

Không đưa kubeconfig hoặc credential ra report. Current context cần được so với trusted cluster inventory để tránh điều tra nhầm cluster.

### 9.2. Snapshot per-container identity

```bash
ns="payments"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"_kind":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"_kind":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"_kind":"ephemeral"}))
    )[]
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._kind,
      .name,
      (.containerID // "UNKNOWN"),
      (.image // "UNKNOWN"),
      (.imageID // "UNKNOWN"),
      (.restartCount | tostring),
      (.state.running.startedAt // .state.terminated.finishedAt // "UNKNOWN")
    ] | @tsv
'
```

Diễn giải:

- Raw imageID phải được giữ nguyên; không tự cắt prefix để so với OCI digest trước khi biết CRI semantics.
- Container restart có thể đổi containerID; giữ từng lifecycle.
- Ephemeral container có thể cung cấp ngữ cảnh debug nhưng cũng là nguồn thay đổi runtime cần kiểm audit.
- Status list không nhất thiết đại diện mọi container đã từng chạy trong incident; cần historical evidence.
- Pod name có thể được tái sử dụng; Pod UID là định danh instance.

### 9.3. Snapshot PodSpec đã sanitize

```bash
kubectl -n "$ns" get pods -o json |
jq '
  .items[]
  | {
      namespace: .metadata.namespace,
      name: .metadata.name,
      uid: .metadata.uid,
      ownerReferences: .metadata.ownerReferences,
      nodeName: .spec.nodeName,
      serviceAccountName: .spec.serviceAccountName,
      hostNetwork: .spec.hostNetwork,
      hostPID: .spec.hostPID,
      hostIPC: .spec.hostIPC,
      containers: [
        .spec.containers[]?
        | {name, image, securityContext, volumeMounts}
      ],
      initContainers: [
        .spec.initContainers[]?
        | {name, image, securityContext, volumeMounts}
      ],
      volumes: [
        .spec.volumes[]?
        | {
            name,
            hostPath: (
              if .hostPath == null then null
              else {path: .hostPath.path, type: .hostPath.type}
              end
            )
          }
      ]
    }
'
```

Chỉ xuất các trường cần điều tra. Không serialize toàn bộ Pod object nếu annotation/env/Secret refs có dữ liệu nhạy cảm. Lệnh này không bao gồm mọi fields như ephemeral container spec; nếu incident liên quan ephemeral debug, thu đúng endpoint/resource theo API version và quyền được phép.

## 10. Cô lập workload: quyết định theo blast radius

### 10.1. Các lớp containment

| Phạm vi | Biện pháp có thể cân nhắc | Tác động/rủi ro |
|---|---|---|
| Process/workload | Stop/suspend chức năng qua approved control | Có thể mất volatile evidence hoặc gián đoạn |
| Pod | Quarantine Pod/replica, đổi routing | Controller có thể tự tạo Pod thay thế |
| Network | CNI-native policy, security group, firewall, service mesh deny | Có thể chặn telemetry, DNS, dependencies |
| Identity | Revoke/disable token/role/credential, rotate secrets | Ứng dụng khác dùng chung identity bị ảnh hưởng |
| Node | Cordon/isolated network/drain theo approval | Nhiều Pods/services cùng node bị ảnh hưởng |
| Namespace/cluster | Admission freeze, restrict API access | Blast radius rộng; cần incident commander |
| Registry/CI | Quarantine digest, block promotion/push identity | Có thể ảnh hưởng releases hợp lệ |

### 10.2. Cách chọn biện pháp

Trước mỗi hành động, trả lời: tín hiệu đủ tin cậy chưa; asset/identity chính xác là gì; cần giữ volatile evidence nào; có thể cô lập hẹp hơn không; logging/DNS/control-plane/storage có bị ảnh hưởng không; controller có tạo lại workload không; ai phê duyệt và quan sát hiệu lực; rollback/restore condition là gì?

### 10.3. NetworkPolicy: semantics phải hiểu trước khi gọi là cô lập

Kubernetes NetworkPolicy là **allow-list, additive** trong semantics chuẩn. Nếu Pod được chọn bởi nhiều policies, các rule allow từ những policy đó được cộng lại. Vì vậy:

- Một policy default-deny **không phải deny rule ưu tiên cao** có thể override policy allow khác.
- Nếu policy allow-all ingress/egress khác cũng chọn Pod, thêm default-deny policy không nhất thiết cô lập traffic.
- NetworkPolicy chỉ có hiệu lực nếu CNI hỗ trợ và enforce semantics cần dùng.
- HostNetwork Pods, node traffic, cloud load balancer, service mesh, eBPF CNI và external endpoints có thể khác behavior.
- Egress deny có thể làm mất DNS, telemetry, control-plane communication và dependencies.
- Policy chỉ áp Pods khớp selector; selector sai có thể để workload không được bảo vệ.

Khi cần deny/priority semantics hoặc quarantine bảo đảm, dùng cơ chế CNI-native policy/firewall/cloud security group/service mesh có semantics đã kiểm chứng theo kiến trúc nền tảng. Không tuyên bố isolated chỉ vì object YAML đã tạo.

### 10.4. Mẫu NetworkPolicy để phân tích offline

```yaml
# CHỈ LÀ MẪU LAB ĐỂ REVIEW; KHÔNG APPLY LÊN PRODUCTION.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: quarantine-review-example
  namespace: incident-lab
spec:
  podSelector:
    matchLabels:
      incident-scope: IR-LAB-009
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Mẫu trên chọn Pods và không khai rule allow trong policy này. **Không bảo đảm cô lập tuyệt đối** nếu policies khác allow traffic hoặc CNI không enforce. Phải kiểm selector, tất cả policies, CNI behavior, cloud ingress/egress và out-of-band evidence channel. Trong bài này chỉ phân tích YAML offline.

### 10.5. Cordon/drain/delete không phải thao tác đầu tiên mặc định

- Cordon ngăn schedule Pod mới lên node, **không** chặn process/network đang chạy.
- Drain evict Pods theo policy/PDB và có thể gây downtime hoặc trigger replacement.
- Delete Pod có thể khiến controller tạo Pod mới từ cùng template/image/credentials chưa sửa.
- Stop container có thể làm mất volatile state và không xử lý token/CI/registry root cause.
- Node isolation cần phối hợp SRE/Cloud/IR và preservation plan.

Chỉ dùng thao tác thay đổi khi incident commander/owner phê duyệt, có blast-radius/rollback và evidence plan.

## 11. Bảo toàn điều tra trong lúc containment

Trước khi cắt egress, kiểm xem runtime sensors, log forwarder, DNS resolver, cloud control-plane logs và IR management channel có cần đường đi riêng không. Nếu không, containment có thể vô tình làm mất evidence/khả năng điều phối.

Một thứ tự thực dụng:

1. Ghi alert và asset identities/timestamp ngay.
2. Lấy snapshot metadata và event references bằng read-only API.
3. Bảo toàn logs/telemetry/registry/CI/cloud audit trong incident window.
4. Nếu cần volatile evidence, dùng forensic procedure và responder được phép; không exec thủ công.
5. Áp containment hẹp nhất có thể, hoặc rộng hơn nếu mức thiệt hại yêu cầu.
6. Xác minh containment từ nguồn độc lập: flow logs/traffic tests/identity deny/runtime status.
7. Tiếp tục thu event mới, ghi mọi evidence gap do isolation.
8. Giữ raw evidence và change/audit logs của containment.

Trong P1 đang có exfiltration, không chờ đủ 8 bước mới cô lập; thu evidence tối thiểu khả thi rồi hành động theo incident commander.

## 12. Điều tra process, network và filesystem

### 12.1. Process tree

Kiểm image entrypoint/command và expected parent process; binary hash/path, package provenance, runtime layers và writable-layer changes; process start time, UID/GID, capabilities và namespace context; unexpected shell/interpreter/package manager/download client/crypto-related CPU profile; process có thể đến từ init script, health check, debug session, sidecar hay operator không; sensor event có đúng container ID/Pod UID tại thời điểm đó không.

Không exec, attach debugger hoặc cài tool vào container nghi nhiễm để lấy process list. Dùng runtime sensor/node forensic interface theo procedure được duyệt.

### 12.2. Network activity

Kiểm DNS query names/timing/resolver; destination IP/domain/ASN/port/protocol/connection duration/bytes; ingress source/service/LB route/public exposure; egress policy/CNI/host firewall/cloud security group; service mesh identity/mTLS; correlation với application requests/release change/known dependencies; data classification và quyền truy cập dữ liệu của workload.

Không kết luận C2 chỉ từ domain mới hoặc port lạ. Cần reputation/source context, process correlation, behavior/time series và owner confirmation.

### 12.3. Filesystem và volume

- Phân biệt image read-only layers, writable container layer, tmpfs/emptyDir, PVC và hostPath.
- Ghi file metadata/hash/path/mtime/owner/mode theo forensic tool được duyệt.
- Xem executable mới, config/cron/service changes, startup scripts bất thường.
- Kiểm mount sources và permissions, nhưng không đọc Secret contents.
- Nếu PVC chứa dữ liệu nghiệp vụ, phối hợp Data Owner/Privacy/IR trước snapshot/copy.
- Container filesystem có thể biến mất khi Pod bị recreate; giữ snapshot trước khi xóa nếu cần và được phép.

File thay đổi trong writable layer có thể là runtime drift hoặc cache/temp/log bình thường. So baseline và process owner; không kết luận compromise từ mtime đơn lẻ.

## 13. Điều tra identity, secrets và Kubernetes API

### 13.1. ServiceAccount và RBAC

Thu metadata về Pod serviceAccountName, Pod/SA automountServiceAccountToken, RoleBindings/ClusterRoleBindings và subjects, rules/verbs/resources/API groups, wildcard/escalate/bind/impersonate/pods/exec/Secret read; API Audit actors/source IP/user-agent/verb/resource/time; cloud workload identity mapping và IAM policy changes.

kubectl auth can-i kiểm quyền identity hiện tại/context, không chứng minh mọi service accounts. Nếu không đủ quyền xem bindings, ghi RBAC_EVIDENCE_INCOMPLETE, không tự xin cluster-admin.

### 13.2. Secrets và credentials

- Xác định credential reference/identity liên quan: Secret object name/UID, vault path ID, cloud role, registry service account.
- Dùng audit metadata để biết ai đọc/rotate/modify, không dump payload.
- Nếu token/credential có thể bị lộ, incident commander + IAM/owner quyết định revoke/rotate scope.
- Xem credential có dùng chung giữa namespaces/services/CI runners không.
- Kiểm rotation completion, propagation, stale replicas, rollback và failed authentication.
- Không ghi token value/hash dễ suy đoán vào ticket; dùng secret version ID/credential ID theo policy.

Rotation có thể gây gián đoạn; cần mapping consumer và staged rollout. Credential có quyền cluster-wide/registry push đòi hỏi đánh giá blast radius trước khi thu hồi.

### 13.3. Kubernetes API Audit

API Audit giúp xác minh actor/verb/resource/time và request/response details tùy audit level/policy. Nhưng Kubernetes Events không thay Audit; policy có thể bỏ qua resources hoặc request body; RequestResponse có thể chứa dữ liệu nhạy cảm; managed control-plane audit có thể do provider lưu; sink outage phải ghi rõ forensic gap/time window.

## 14. Điều tra image, registry và CI/CD

Đối chiếu raw runtime imageID và CRI format; OCI index/manifest/config digest và platform membership; registry repository/push/pull principal; signature/attestation subject và signer; SBOM/package versions/scanner DB; build run/source commit/builder/workflow; base image digest/vendor advisory; release approval/GitOps revision.

Nếu digest mismatch, trước tiên kiểm OCI mapping/mirror/runtime semantics/time. Chỉ gọi tampering khi evidence cho thấy artifact không thuộc approved provenance hoặc có registry/CI compromise indicators.

Indicators gồm workflow thay đổi ngoài PR, runner/toolchain/builder identity bất thường, registry push từ identity lạ, tag overwrite/delete, signer misuse, image không provenance, dependency/base thay đổi bất thường, CI secret access lạ hoặc artifact promotion bypass.

**Không rotate tất cả credentials mù quáng.** Xác định principal/credential bị ảnh hưởng, privilege, consumer scope và sequencing; IAM/CI owner thực hiện rotation có kiểm soát.

## 15. Eradication: loại bỏ nguyên nhân, không chỉ container

### 15.1. Khi nào rebuild?

Nếu container/image bị sửa runtime, publisher/CI/registry bị compromise hoặc không thể chứng minh filesystem integrity, không tin container đang chạy làm nguồn tạo image mới. Rebuild từ source commit đã xác minh, base digest trusted, dependencies lockfile/vendor status, CI builder/workflow sạch, build secrets đúng scope và không nằm trong layer/log; generate SBOM, scan, sign, provenance; policy gate non-root/capabilities/seccomp/secrets/image source.

Không docker commit container nghi nhiễm, copy writable layer vào image hoặc retag artifact để “khắc phục”.

### 15.2. Credentials và policy

- Revoke/rotate identities nghi bị lộ theo approved change.
- Thu hẹp RBAC/ClusterRoleBinding và cloud IAM grants.
- Thay registry robot account/token, signing keys hoặc CI secrets nếu evidence liên quan.
- Rà admission/PSA/OPA/Kyverno policy và exceptions.
- Sửa NetworkPolicy/CNI/cloud firewall nếu root cause là network exposure.
- Cập nhật base image/dependencies và deploy digest mới.
- Kiểm persistence qua controllers, CronJobs, operators, admission webhooks và GitOps repositories.

### 15.3. Source of persistence

Pod bị xóa có thể quay lại nếu Deployment/CronJob/operator template còn sai. Tìm GitOps repo, Helm values, Kustomize overlays, operator CRDs, scheduled Jobs, CI deploy workflows, autoscaling controllers, admission mutation/injection, service mesh sidecars và cloud managed revisions/tasks.

Eradication chỉ đạt khi **nguồn khai báo và runtime instances** đã được sửa/xác minh.

## 16. Recovery và verified closure

### 16.1. Điều kiện phục hồi

- Trusted image digest được build/scan/sign/provenance verify.
- Required credentials đã rotate/revoke và app dùng version mới.
- RBAC/privilege/policy/network root cause đã sửa.
- Canary healthy: startup, readiness/liveness, TLS, DNS, DB/storage, egress, metrics, business transactions.
- No suspicious runtime events trong observation window đã thống nhất; sensor coverage đủ.
- Old ReplicaSets, Jobs, CronJobs, sidecars, regions/revisions/tasks đã được xử lý.
- Owners/SOC/Platform chấp thuận mở lại traffic theo change plan.

### 16.2. Trạng thái đóng

| State | Có nghĩa | Không có nghĩa |
|---|---|---|
| CONTAINED | Exposure đã hạn chế và verify | Root cause đã xóa |
| MITIGATED | Biện pháp bù trừ giảm rủi ro | Vulnerability/compromise đã patch |
| PATCHED | Fixed artifact/dependency đã phát hành | Tất cả runtime instances đã dùng |
| RUNTIME_VERIFIED | Active scope đã readback đúng | Không có historical data impact |
| RESOLVED_VERIFIED | Eradication/recovery/evidence review đạt | Không cần monitoring sau incident |
| CLOSED | IR/owner phê duyệt và actions tracked | Không có residual risk nếu report không nói |

### 16.3. Closure evidence

Timeline và source/time confidence; affected assets/containers/digests/nodes/services; root cause/entry vector/privilege/identity/network/data scope; evidence inventory/custody/gaps; containment changes and independent verification; rebuilt digests/SBOM/scanner/signature/provenance; credential rotation and RBAC/IAM readback; controller/Pod/Job/revision runtime imageID verification; health/canary/monitoring results; residual risk/exception/expiry/owner/approvals.
## 17. Thực hành A — Triage alert và dựng timeline từ dữ liệu giả

**Mục tiêu:** xác định alert, event time, ingest time và owner; không suy diễn compromise chỉ từ severity.

### 17.1. Dữ liệu lab

Lưu nội dung sau thành file incident-alerts.json trên máy học viên:

```json
[
  {
    "alertId": "ALERT-009-A",
    "rule": "unexpected-process-tree",
    "severity": "high",
    "confidence": "medium",
    "cluster": "lab-a",
    "namespace": "payments",
    "podUid": "POD-001",
    "containerId": "CID-001",
    "imageId": "sha256:LAB-A",
    "eventTime": "2026-12-14T09:00:00Z",
    "ingestTime": "2026-12-14T09:02:30Z",
    "owner": "payments-team"
  },
  {
    "alertId": "ALERT-009-B",
    "rule": "unexpected-egress",
    "severity": "high",
    "confidence": "high",
    "cluster": "lab-a",
    "namespace": "payments",
    "podUid": "POD-001",
    "containerId": "CID-001",
    "imageId": "sha256:LAB-A",
    "eventTime": "2026-12-14T09:01:00Z",
    "ingestTime": "2026-12-14T09:01:15Z",
    "owner": "payments-team"
  },
  {
    "alertId": "ALERT-009-C",
    "rule": "cpu-spike",
    "severity": "medium",
    "confidence": "low",
    "cluster": "lab-a",
    "namespace": "payments",
    "podUid": "POD-002",
    "containerId": "CID-009",
    "imageId": "sha256:LAB-B",
    "eventTime": "2026-12-14T09:01:30Z",
    "ingestTime": "2026-12-14T09:08:00Z",
    "owner": "payments-team"
  }
]
```

Đây là data giả, digest không phải OCI image thật.

### 17.2. Nhóm alert theo container identity

```bash
jq -r '
  sort_by(.cluster, .namespace, .podUid, .containerId, .eventTime)[]
  | [
      .alertId,
      .cluster,
      .namespace,
      .podUid,
      .containerId,
      .eventTime,
      .ingestTime,
      .severity,
      .confidence
    ] | @tsv
' incident-alerts.json
```

### 17.3. Câu hỏi triage

1. Alert A và B cùng container instance nào? Có thể correlate không?
2. Alert C có cùng Pod UID/container ID không? Vì sao không gộp vào một incident mà chưa kiểm?
3. Alert A có ingest lag bao lâu? Alert B thì sao?
4. Có thể tính MTTD từ dữ liệu này không? Chỉ nếu eventTime là mốc first observable đáng tin; nó không nhất thiết là lúc compromise bắt đầu.
5. Cần nguồn nào để xác minh owner, image digest và deployment change?

**Kết quả mong đợi:** nhóm A/B thành một candidate incident trên POD-001/CID-001; giữ C như candidate khác cho đến khi có evidence. Không dùng ingest time thay event time khi định nghĩa detection latency.

**PASS:** ghi được hypotheses, missing evidence và next action thay vì kết luận “đã bị hack” từ alert severity.

## 18. Thực hành B — Đối chiếu Pod UID, container ID và imageID (chỉ đọc)

**Mục tiêu:** kiểm tra đúng instance trước khi cô lập, tránh dùng Pod name hoặc image tag làm identity.

### 18.1. Preflight

Chỉ chạy trong namespace lab được cấp quyền:

```bash
kubectl config current-context
kubectl -n incident-lab get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

Nếu context sai hoặc API trả Forbidden, dừng và ghi permission gap. Không xin quyền rộng hơn để hoàn thành bài.

### 18.2. Liệt kê per-container status

```bash
kubectl -n incident-lab get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"kind":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"kind":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"kind":"ephemeral"}))
    )[]
  | [
      $p.metadata.uid,
      $p.metadata.name,
      .kind,
      .name,
      (.containerID // "UNKNOWN"),
      (.imageID // "UNKNOWN"),
      (.restartCount | tostring)
    ] | @tsv
'
```

**Diễn giải:** raw imageID phải giữ nguyên; CRI format có thể khác OCI index digest. Container restart có thể đổi containerID dù Pod UID giữ. Ephemeral containers có thể cung cấp ngữ cảnh debug nhưng cũng là thay đổi runtime cần audit. Status hiện tại không đại diện mọi container từng chạy; cần historical evidence. Pod name có thể tái sử dụng, Pod UID mới là instance identity.

### 18.3. Bảng đối chiếu

| Nguồn | Định danh | Dùng để |
|---|---|---|
| Alert | Full container ID + event time | Chỉ instance tại thời điểm alert |
| Kubernetes | Pod UID + containerStatuses | Pod lifecycle/current status |
| CRI/runtime | Container ID + imageID | Mapping artifact thực tế |
| Registry | OCI manifest/index digest | Content và platform |
| CI provenance | Subject digest + build ID | Nguồn artifact |

**PASS:** báo được raw imageID, Pod UID và full container ID của đúng thời điểm hoặc ghi UNKNOWN nếu không có historical record.

## 19. Thực hành C — Phân tích process và network signals từ telemetry giả

**Mục tiêu:** phân biệt anomaly đáng điều tra với hành vi có thể hợp lệ, không chạy process/tool đáng ngờ.

### 19.1. File runtime-events.json

```json
[
  {
    "eventId": "EV-01",
    "containerId": "CID-001",
    "eventTime": "2026-12-14T09:00:00Z",
    "type": "process",
    "process": "unexpected-shell",
    "parent": "app-server",
    "baseline": "not-seen",
    "confidence": "medium"
  },
  {
    "eventId": "EV-02",
    "containerId": "CID-001",
    "eventTime": "2026-12-14T09:01:00Z",
    "type": "network",
    "destinationClass": "new-external-domain",
    "bytesOut": 25000000,
    "approvedDependency": false,
    "confidence": "high"
  },
  {
    "eventId": "EV-03",
    "containerId": "CID-001",
    "eventTime": "2026-12-14T09:02:00Z",
    "type": "filesystem",
    "pathClass": "writable-layer-executable",
    "baseline": "not-seen",
    "confidence": "medium"
  },
  {
    "eventId": "EV-04",
    "containerId": "CID-009",
    "eventTime": "2026-12-14T09:03:00Z",
    "type": "process",
    "process": "batch-worker",
    "parent": "approved-entrypoint",
    "baseline": "expected",
    "confidence": "low"
  }
]
```

### 19.2. Liệt kê tín hiệu theo container

```bash
jq -r '
  group_by(.containerId)[]
  | {
      containerId: .[0].containerId,
      eventCount: length,
      types: (map(.type) | unique),
      eventIds: (map(.eventId)),
      highConfidence: (map(select(.confidence == "high")) | length)
    }
' runtime-events.json
```

### 19.3. Phân tích

- CID-001 có process, network và filesystem anomalies cùng cửa sổ; cần correlate với approved change, image provenance và identity.
- CID-009 có process baseline expected, confidence thấp; không tự nâng thành confirmed incident.
- BytesOut cao cần so baseline/service behavior và data classification; không tự kết luận exfiltration.
- Binary mới trong writable layer cần hash/source evidence, nhưng cache/temp/update hợp lệ cũng có thể tạo file.

**PASS:** tạo hypothesis table gồm signal, benign explanation, evidence cần thêm, risk nếu đúng và owner xác minh.

## 20. Thực hành D — Xác định blast radius từ identity graph (offline)

**Mục tiêu:** mở rộng từ container sang workload dùng chung digest, ServiceAccount, node hoặc build pipeline.

### 20.1. File asset-graph.json

```json
{
  "workloads": [
    {
      "cluster": "cluster-a",
      "namespace": "payments",
      "podUid": "POD-001",
      "containerId": "CID-001",
      "digest": "DIGEST-A",
      "serviceAccount": "payments-sa",
      "node": "node-01",
      "service": "payments-api"
    },
    {
      "cluster": "cluster-a",
      "namespace": "payments",
      "podUid": "POD-002",
      "containerId": "CID-002",
      "digest": "DIGEST-A",
      "serviceAccount": "payments-sa",
      "node": "node-02",
      "service": "payments-api"
    },
    {
      "cluster": "cluster-b",
      "namespace": "settlement",
      "podUid": "POD-101",
      "containerId": "CID-101",
      "digest": "DIGEST-B",
      "serviceAccount": "payments-sa",
      "node": "node-11",
      "service": "settlement-job"
    },
    {
      "cluster": "cluster-b",
      "namespace": "reporting",
      "podUid": "POD-201",
      "containerId": "CID-201",
      "digest": "DIGEST-C",
      "serviceAccount": "reporting-sa",
      "node": "node-12",
      "service": "reporting"
    }
  ]
}
```

### 20.2. Tìm workload dùng cùng digest hoặc ServiceAccount

```bash
jq '
  .workloads
  | group_by(.digest)
  | map({
      digest: .[0].digest,
      instances: length,
      clusters: (map(.cluster) | unique),
      services: (map(.service) | unique)
    })
' asset-graph.json
```

```bash
jq '
  .workloads
  | group_by(.serviceAccount)
  | map({
      serviceAccount: .[0].serviceAccount,
      instances: length,
      clusters: (map(.cluster) | unique),
      services: (map(.service) | unique)
    })
' asset-graph.json
```

### 20.3. Câu hỏi

- Digest A chạy ở hai Pods cùng service; nếu image bị compromise, scope tối thiểu là gì?
- ServiceAccount payments-sa được dùng bởi workload khác cluster; có cùng identity issuer/trust domain không? Không thể kết luận chỉ từ tên.
- Node-01 có node agent khác tenant không? Cần node inventory để đánh giá.
- DIGEST-B dùng cùng ServiceAccount name nhưng cluster khác: verify identity UID/issuer/role mapping trước khi gộp.
- Service owner lấy từ trusted catalog, không chỉ field service trong JSON.

**PASS:** lập danh sách affected candidates và phân biệt confirmed affected với needs-investigation. Không quarantine tất cả chỉ vì trùng tên ServiceAccount.

## 21. Thực hành E — Đánh giá NetworkPolicy trước khi cô lập (offline)

**Mục tiêu:** phát hiện vì sao thêm một default-deny policy không nhất thiết tạo isolation.

### 21.1. Dữ liệu policy giả

```yaml
# POLICY EXISTING — chỉ để phân tích.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-egress
  namespace: incident-lab
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes: ["Egress"]
  egress:
    - to:
        - ipBlock:
            cidr: 0.0.0.0/0
```

```yaml
# POLICY QUARANTINE — chỉ để phân tích, không apply.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: quarantine
  namespace: incident-lab
spec:
  podSelector:
    matchLabels:
      incident-scope: IR-LAB-009
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
```

### 21.2. Câu hỏi

1. Pod có cả labels app=payments và incident-scope=IR-LAB-009 không?
2. Policy allow-egress có chọn cùng Pod không?
3. Nếu cả hai policies chọn Pod, các allowed egress rules được cộng thế nào theo Kubernetes NetworkPolicy semantics?
4. CNI có hỗ trợ và enforce NetworkPolicy không?
5. Có cloud firewall/security group hoặc service mesh policy ngoài cluster không?
6. Isolation có chặn DNS/logging/telemetry/IR channel không?

**Kết luận mong đợi:** nếu cả hai policy cùng chọn Pod, allow egress từ policy đầu vẫn có thể cho phép traffic; policy thứ hai không override nó bằng deny priority. Cần đánh giá CNI-native deny/priority policy hoặc firewall có semantics rõ ràng, rồi xác minh effective traffic bằng staging/approved tests.

**PASS:** không tuyên bố isolated chỉ từ việc tạo YAML policy.

## 22. Thực hành F — Evidence manifest và chain of custody (offline)

**Mục tiêu:** kiểm tra evidence record đủ nguồn/thời gian/hash/custodian mà không đính kèm bí mật.

### 22.1. Mẫu evidence register

```yaml
incidentId: IR-LAB-009
evidence:
  - id: EV-POD-001
    type: pod-metadata
    source: kubernetes-api
    cluster: lab-a
    namespace: payments
    podUid: POD-001
    collectedAtUtc: "2026-12-14T09:30:00Z"
    collector: responder-readonly
    toolVersion: "record-actual-version"
    rawReference: "restricted-evidence-store://IR-LAB-009/EV-POD-001"
    sha256: "placeholder-not-a-real-hash"
    redaction: "secret-values-omitted"
    collectedBy: "responder-id"
    custodyOwner: "evidence-custodian"
```

### 22.2. Kiểm tra record

- Hash đang là placeholder, do đó record chưa đủ integrity verification.
- Timestamp có timezone UTC và collector identity.
- Raw evidence reference ở restricted store, không phải đường dẫn public.
- Có redaction statement, nhưng phải lưu log transformation riêng.
- Cần reviewer/transfer/access history nếu evidence được chuyển giao.
- Nếu source chỉ là screenshot, cần raw export hoặc lý do không có.

### 22.3. Mẫu custody log

```text
Evidence ID: ...
Action: COLLECT / HASH / COPY / REDACT / TRANSFER / REVIEW
Actor and role: ...
Timestamp UTC: ...
Source and destination reference: ...
Tool/version: ...
Integrity before/after: ...
Reason and approval: ...
Reviewer: ...
```

**PASS:** phân biệt hash đã tính thật với placeholder và không tuyên bố chain-of-custody hoàn chỉnh khi thiếu custody events.

## 23. Thực hành G — Lập containment decision record

**Mục tiêu:** chọn hành động dựa trên severity, confidence, blast radius, evidence needs và business impact.

### 23.1. Dữ liệu quyết định giả

```text
Asset: cluster-a / payments / POD-001 / CID-001
Signals: unexpected process + unapproved egress + writable-layer executable
Confidence: medium-high after correlation
Privileges: ServiceAccount with broad API binding; no confirmed hostPath
Business criticality: Tier-1 payment service
Telemetry: runtime sensor and cloud flow logs available out-of-band
Possible action 1: isolate one workload through approved CNI-native quarantine
Possible action 2: cordon/drain node-01
Possible action 3: delete Pod immediately
```

### 23.2. Ma trận lựa chọn

| Hành động | Giảm exposure | Rủi ro evidence/availability | Điều kiện |
|---|---|---|---|
| CNI-native workload quarantine | Hẹp theo Pod/labels nếu policy đúng | Có thể cắt dependencies/telemetry | Review all policies and validate CNI |
| Cloud firewall/SG isolate | Có thể block external paths | Có thể ảnh hưởng nhiều workloads trên node/subnet | Network owner/incident commander |
| Revoke ServiceAccount/role | Chặn API access | Workload hợp lệ có thể ngừng hoạt động | Identity scope and consumers known |
| Cordon node | Ngăn scheduling mới | Không ngắt process đang chạy | Node action only as part of plan |
| Drain/delete Pod | Dừng instance/recreate | Mất volatile evidence; replacement may be vulnerable | Evidence preservation and fixed template |

### 23.3. Record bắt buộc

```text
Decision ID: ...
Incident commander / approver: ...
Evidence supporting incident level: ...
Exact affected Pod UID/containerID/digest: ...
Containment method and policy/change ID: ...
What remains reachable: ...
Telemetry path preserved: ...
Business impact/availability owner: ...
Evidence captured before action: ...
Validation source and result: ...
Rollback/release condition: ...
Next review time UTC: ...
```

**PASS:** có quyết định và người phê duyệt, xác định chính xác asset, đánh giá side effects và có nguồn kiểm tra hiệu lực. Không thực thi containment trên production trong lab này.

## 24. Thực hành H — Rebuild và xác minh khôi phục (offline)

**Mục tiêu:** nối incident findings với trusted rebuild và runtime closure.

### 24.1. Các cổng release

| Gate | Evidence | Trạng thái không đủ |
|---|---|---|
| Source trust | Approved commit/review and clean workflow | “Repo vẫn tồn tại” |
| Builder trust | Runner/builder identity verified | “CI job xanh” |
| Base/package | Approved base digest + vendor fix status | “Tag base mới nhất” |
| Artifact | New final digest + SBOM subject | “Image tag đổi” |
| Scan | Scanner version/DB/time and findings | “Không có output” |
| Signature/provenance | Verified signer/subject/materials | “Có file signature” |
| Policy | Non-root/capabilities/seccomp/secrets checks | “Manifest được merge” |
| Deployment | Approved digest in controller/revision | “GitOps sync thành công” |
| Runtime | Every affected container imageID readback | “Một Pod mới healthy” |
| Impact | Credentials/data/network scope assessed | “Không còn alert” |

### 24.2. Mẫu verification record

```text
Incident ID: ...
Old affected digest(s): ...
New approved index/manifest digest(s): ...
Platform/architecture mapping: ...
SBOM and scanner evidence refs: ...
Signature/provenance verdict: ...
Service/controller revision: ...
Pods/Jobs/tasks included: ...
Per-container runtime imageID readback: ...
Credential rotation and RBAC/IAM checks: ...
Network/privilege policy verification: ...
Canary/business validation: ...
Observation window and sensor coverage: ...
Residual risk / exception / owner: ...
Closure state: PATCHED_VERIFIED / MITIGATED / PARTIAL / UNKNOWN
```

**PASS:** affected active instances đã readback; future templates đã sửa; platform manifests được kiểm; residual risk và historical impact được ghi riêng.

## 25. Thực hành I — Xác minh owner và escalation

**Mục tiêu:** không để incident treo vì label sai hoặc owner không rõ.

### 25.1. Tập metadata giả

```json
{
  "pod": {
    "namespace": "payments",
    "name": "api-7f8c",
    "uid": "POD-001",
    "labels": {"team": "payments"},
    "ownerReferences": [
      {"kind": "ReplicaSet", "uid": "RS-001"}
    ]
  },
  "trustedCatalog": {
    "serviceId": "SVC-PAY-01",
    "controllerUid": "DEPLOY-001",
    "owner": "payments-platform",
    "onCall": "rotation-payments",
    "criticality": "tier-1"
  }
}
```

### 25.2. Câu hỏi

- Pod label team và trusted catalog có trùng nhau không?
- OwnerReference chỉ ra ReplicaSet; cần resolve parent Deployment và release metadata.
- Escalation theo on-call rotation hay label do Pod tự khai?
- Nếu catalog không có record, ghi OWNER_UNKNOWN và escalation Platform.
- Có data owner/privacy contact nếu nghi data exfiltration không?

**PASS:** dùng trusted service catalog/controller mapping, ghi owner source và fallback escalation.

## 26. Thực hành J — Viết incident timeline và closure report

**Mục tiêu:** chuyển nhiều nguồn rời rạc thành timeline có evidence refs và confidence.

### 26.1. Mẫu timeline

```text
Incident: IR-LAB-009
09:00Z — Runtime event EV-01; source=runtime-sensor; container=CID-001
09:01Z — Network event EV-02; source=flow-logs; same container identity
09:03Z — Alert created; alertId=ALERT-009-A
09:10Z — Triage; release record mismatch identified; confidence=medium
09:18Z — Evidence snapshot EV-POD-001 collected
09:25Z — Incident commander approves scoped quarantine
09:28Z — Quarantine policy/change applied by authorized operator
09:31Z — Independent flow evidence confirms blocked destination
10:00Z — CI/source/builder review completed
11:00Z — Trusted rebuild digest created and verified
11:45Z — Canary runtime imageIDs verified
12:15Z — All affected instances/templates reviewed
12:30Z — Residual risk review and closure decision
```

Tất cả thời điểm là ví dụ giả. Timeline production phải lấy từ source records thực, không copy timestamps trong mẫu.

### 26.2. Closure summary

```text
Incident ID / severity / commander: ...
Summary and business impact: ...
Detection sources and confidence: ...
Affected services/clusters/Pods/containers/digests: ...
Root cause and initial access hypothesis: ...
Evidence references and custody gaps: ...
Containment decisions and verification: ...
Identity/secret rotation scope: ...
Image rebuild/scan/sign/provenance: ...
Runtime and future-template verification: ...
Recovery/canary/monitoring: ...
Residual risk/exceptions and owners: ...
Lessons learned/root-cause actions: ...
Closure approval and date UTC: ...
```

**PASS:** mỗi kết luận quan trọng có evidence reference; UNKNOWN và historical gaps được nêu rõ.

## 27. Diễn tập sự cố A — Hành vi process/network bất thường

Một runtime sensor báo process tree mới trong payments-api và flow logs ghi nhận egress volume tăng. App team cho rằng đó là batch operation hợp lệ. Đội cần correlate event time/Pod UID/container ID/imageID; kiểm approved release, startup/sidecar behavior và batch schedule; so destination với dependency inventory/flow baseline/data classification; kiểm process/file events từ runtime sensor, không exec vào container; xác định ServiceAccount/API privileges và host access; quyết định false positive/suspected/confirmed dựa trên evidence; nếu cần containment, chọn policy/firewall có semantics đã kiểm chứng và phê duyệt; giữ evidence trước restart/delete nếu tình huống cho phép; ghi timeline và điều chưa thể xác nhận.

**Điều kiện đạt:** không kết luận exfiltration chỉ từ bytesOut, cũng không dismiss alert chỉ vì owner nói expected.

## 28. Diễn tập sự cố B — Image identity mismatch và credential risk

Một Pod chạy digest không resolve được về release record. Registry audit có push từ principal ít dùng; ServiceAccount có quyền API rộng. Đội cần:

- Xác định digest type và multiarch mapping trước khi kết luận tampering.
- Đối chiếu registry push identity, CI run, builder, source commit và signer.
- Kiểm API Audit cho ServiceAccount activity, không truy Secret payload.
- Xác định credential có thể bị lộ, consumers và blast radius.
- Incident commander/IAM owner quyết định revoke/rotate có kiểm soát.
- Quarantine digest/promotion nếu policy và evidence hỗ trợ.
- Rebuild từ trusted source/builder, scan/SBOM/sign/provenance.
- Deploy digest mới và readback mọi affected containers/revisions.

**Điều kiện đạt:** không rotate mọi secrets mù quáng, không gọi mismatch là compromise khi chưa giải thích OCI/CRI semantics, và không đóng khi chỉ có image mới trong registry.

## 29. Diễn tập sự cố C — Privileged DaemonSet và nguy cơ mất telemetry

Một node monitoring agent có privileged/hostPath và exception sắp hết hạn. Runtime alert cho thấy agent có process bất thường; node chứa nhiều workloads. Đội cần xác minh agent publisher/digest/provenance; Pod UID/container ID/node placement/exception scope/expiry; hostPath/runtime socket/capabilities/ServiceAccount/RBAC/cloud IAM; sensor/log forwarder health; không drain/delete node agent trước preservation/availability plan; chọn quarantine theo incident commander/platform owner; dựng phương án thay agent hoặc rebuild trusted; retest detection coverage/event drops/node health/tenant isolation; xử lý exception theo evidence, không tự gia hạn.

**Điều kiện đạt:** containment không làm mất telemetry mà không có bù trừ, và privileged exception vẫn được báo như residual risk.

## 30. Checklist thực hành incident response container

### 30.1. Detection và triage

- [ ] Alert có source/rule/version/event time/ingest time/confidence.
- [ ] Cluster/account/region/namespace/node/service được xác minh.
- [ ] Pod UID, full container ID, container kind và raw imageID được giữ.
- [ ] Event correlate với release/change/maintenance/batch schedule.
- [ ] Process/network/filesystem/identity signals được đánh giá bằng nhiều nguồn.
- [ ] Service owner/on-call lấy từ trusted catalog hoặc ghi OWNER_UNKNOWN.
- [ ] Severity và incident state có decision owner.
- [ ] Không kết luận compromise từ một alert hoặc CVSS đơn lẻ.

### 30.2. Scope và evidence

- [ ] Affected image digests/index/manifests và platform mapping được xác định.
- [ ] Regular/init/sidecar/ephemeral containers được xét.
- [ ] Old ReplicaSets, Jobs, CronJobs, DaemonSets và managed revisions/tasks được rà.
- [ ] Shared ServiceAccounts, RBAC, cloud IAM, registry/CI principals được đánh giá.
- [ ] Node/namespace/cluster blast radius và data classification được xác định.
- [ ] Raw alerts, API Audit, runtime/network/registry/CI evidence được giữ.
- [ ] Timestamp UTC, collector/tool version, evidence hash và custody log có đủ.
- [ ] Secret payloads/tokens/private keys không bị dump vào report.
- [ ] Historical gaps/GC/telemetry loss được ghi.

### 30.3. Containment

- [ ] Incident commander/authorized owner phê duyệt.
- [ ] Hành động chọn đúng asset UID/container ID/digest, không chỉ Pod name/tag.
- [ ] NetworkPolicy/CNI/additive rules/selectors được review.
- [ ] Cloud firewall/security group/service mesh paths được xét.
- [ ] DNS, logging, runtime sensor và out-of-band IR channel được bảo toàn hoặc có phương án.
- [ ] Cordon/drain/delete không được xem là isolation tự động.
- [ ] Controller không tự recreate workload vulnerable.
- [ ] Hiệu quả containment được xác minh từ source độc lập.
- [ ] Rollback/restore criteria và thời gian review có ghi.

### 30.4. Investigation, eradication và recovery

- [ ] Process tree, filesystem drift, network egress, data access và API activity được phân tích.
- [ ] Image provenance/SBOM/scanner/signature/registry/CI chain được đối chiếu.
- [ ] Credential rotation có scope/consumer/owner và staged validation.
- [ ] Root cause/persistence trong GitOps/Helm/CRDs/CronJobs/operators được sửa.
- [ ] Rebuild từ trusted source/base/builder; không commit container nghi nhiễm.
- [ ] Fixed digest được scan/sign/attest và policy gate.
- [ ] Canary/health/business/DNS/storage/egress/logging tests đạt.
- [ ] Runtime imageID/readback của toàn bộ affected scope đạt.
- [ ] Residual risk/exception/expiry/historical impact được phê duyệt.
- [ ] Post-incident actions có owner/deadline và kiểm chứng hoàn thành.

## 31. Những sai lầm thường gặp

- **Pod bị xóa là incident đã xử lý:** sai; controller có thể tạo lại Pod, credentials vẫn còn và root cause chưa sửa.
- **NetworkPolicy default-deny luôn chặn mọi egress:** sai; policy allow khác có thể cộng thêm; CNI/host/cloud paths có semantics riêng.
- **Cordon node là cô lập container:** sai; chỉ ngăn scheduling mới, không chặn process/traffic đang chạy.
- **Drain là thao tác an toàn để giữ evidence:** sai; drain evict workloads, có thể mất volatile state hoặc gây downtime.
- **Runtime image tag giống release tag nên không cần digest:** sai; tag mutable, cần imageID/digest mapping.
- **Một Pod có một image:** sai; init/sidecar/ephemeral containers có image riêng.
- **kubectl get events chứng minh ai đã exec vào Pod:** không; cần API Audit hoặc nguồn audit tương ứng.
- **Không đọc Secret payload thì không điều tra được credential exposure:** sai; audit metadata, identity mapping và secret version metadata thường đủ.
- **Image có signature là an toàn:** sai; signature xác minh nguồn/identity theo trust policy, không chứng minh code không có CVE.
- **CI build thành công nghĩa production đã patched:** sai; phải rollout và runtime readback.
- **Pod mới healthy nghĩa old Pods đã biến mất:** sai; kiểm ReplicaSets, Jobs, CronJobs, sidecars và regions.
- **Agent privileged là system nên bỏ khỏi scope:** sai; có thể exception nhưng cần inventory, owner, expiry và compensating controls.
- **Alert không còn xuất hiện nghĩa incident resolved:** sai; sensor có thể mất coverage hoặc telemetry bị cô lập.
- **Một domain mới chứng minh C2:** sai; cần process correlation, threat context và network evidence.
- **File mới trong writable layer chắc chắn là malware:** sai; cache/temp/update có thể hợp lệ.
- **Rotate toàn bộ credentials ngay lập tức luôn an toàn:** không; xác định scope/consumers và phối hợp IAM.
- **Chỉ rebuild image, không sửa GitOps/CRD:** sai; source of persistence có thể tạo lại cấu hình vulnerable.
- **Thiếu historical logs nghĩa chưa từng có impact:** sai; ghi forensic gap và giới hạn kết luận.

## 32. Câu hỏi ôn tập và đáp án

1. **Vì sao không xóa Pod đáng ngờ ngay?** Có thể mất writable layer, process context, runtime metadata và volatile evidence.
2. **Pod name có phải identity bền vững?** Không; dùng Pod UID và container ID/lifecycle.
3. **ImageID có luôn là OCI index digest?** Không; CRI/runtime có thể báo manifest/config identity.
4. **Một alert high severity đủ xác nhận compromise?** Không; cần correlate evidence, baseline, owner và change records.
5. **Nguồn telemetry nào hữu ích?** Runtime sensor, API Audit, CRI/node, CNI/cloud flow, registry/CI và application telemetry.
6. **Kubernetes Events thay API Audit được không?** Không.
7. **Cordon node có chặn traffic container đang chạy?** Không; chỉ ảnh hưởng scheduling mới.
8. **Drain có thể gây tác động gì?** Evict workloads, trigger replacements, downtime và mất volatile evidence.
9. **NetworkPolicy có deny precedence không?** Không trong semantics chuẩn; allowed rules được cộng lại cho Pod được chọn.
10. **Policy default-deny có chắc cô lập Pod không?** Không; xét policies khác, CNI và cloud/host paths.
11. **Vì sao phải kiểm selector?** Pod không match selector không chịu policy đó.
12. **Vì sao cần giữ out-of-band telemetry?** Cắt egress có thể làm mất sensor/log/IR communication.
13. **Exec vào container nghi nhiễm có rủi ro gì?** Tạo process mới, thay trạng thái và làm sai evidence.
14. **Cần giữ identity fields nào?** Cluster, namespace, Pod UID, full container ID, imageID/digest, node, controller và timestamps.
15. **Init container có cần điều tra không?** Có; nó có thể chạy code/quyền riêng và để lại tác động.
16. **ServiceAccount name có đủ xác định identity?** Không; cần UID, issuer/namespace, bindings và cloud mapping.
17. **Có nên dump Secret data vào incident ticket?** Không; dùng metadata/audit/secret version references.
18. **Khi nào rotate credential?** Khi evidence/risk cho thấy có thể lộ hoặc bị lạm dụng, theo owner/IR/IAM scope.
19. **Image digest mismatch chứng minh tampering?** Không; kiểm OCI index/manifest, CRI, mirror và timestamp trước.
20. **Signature có chứng minh image sạch CVE?** Không; signing/provenance và vulnerability status khác nhau.
21. **Tại sao không docker commit container nghi nhiễm?** Writable layer có thể chứa persistence/tampering; rebuild từ trusted source.
22. **Rebuild đã đủ eradication chưa?** Không; sửa credentials, RBAC, GitOps, controllers và persistence.
23. **PATCHED khác RUNTIME_VERIFIED thế nào?** Fixed artifact phát hành khác việc active instances thực sự dùng nó.
24. **Deployment mới có bảo đảm CronJob đã đổi?** Không; kiểm future templates và old jobs.
25. **Evidence manifest cần fields nào?** Source, asset identity, collection UTC, collector/tool, raw ref, integrity, redaction và custodian.
26. **Thiếu historical logs phải làm gì?** Ghi forensic gap và giới hạn kết luận.
27. **False positive có cần record?** Có; ghi evidence, rationale, reviewer và detection tuning.
28. **Ai phê duyệt containment?** Incident commander/authorized owners theo runbook.
29. **Khi nào mở lại traffic?** Sau containment/root cause/remediation, canary, health/security checks và owner approval.
30. **Khi nào đóng incident?** Khi scope, evidence, remediation, runtime verification, residual risk và follow-up đã được duyệt.

## 33. Tài liệu tham khảo

- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, container status và lifecycle.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image tags, digests và pull policy.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Semantics additive, selectors và CNI implementation.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policy và event records.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, bindings và authorization.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Linux capabilities, seccomp và Pod/container settings.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identity và tokens.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image index, manifest, config và digest.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Image signing và verification.
- [SLSA Framework](https://slsa.dev/) — Provenance và build integrity.
- [Falco Documentation](https://falco.org/docs/) — Runtime detection.
- [Tetragon Documentation](https://tetragon.io/docs/) — eBPF runtime observability.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response recommendations.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [CISA Incident Response Resources](https://www.cisa.gov/resources-tools/resources/incident-response) — Incident response guidance.

Dùng tài liệu theo đúng phiên bản Kubernetes/runtime/provider đang vận hành. Hướng dẫn tổng quát không thay runbook, quyền truy cập và policy đã được tổ chức phê duyệt.

## 34. Kết luận

Ứng phó container có hành vi bất thường là chuỗi công việc có liên kết:

**Detect → Triage → Scope → Preserve → Contain → Investigate → Eradicate → Recover → Verify → Learn.**

- **Detect:** nhiều nguồn runtime/API/network/registry/app giúp giảm blind spots.
- **Triage:** xác minh Pod UID, container ID, imageID, owner, event time và approved changes.
- **Scope:** mở rộng theo digest, ServiceAccount, node, CI builder, controller, region và business service.
- **Preserve:** giữ raw evidence, timestamps, custody và privacy.
- **Contain:** chọn đúng lớp, xác minh semantics của CNI/NetworkPolicy và không phá evidence ngoài kế hoạch.
- **Investigate:** kiểm process, network, filesystem, API identity, registry và build provenance.
- **Eradicate/Recover:** rebuild trusted artifacts, rotate credentials có phạm vi, sửa nguồn persistence và canary.
- **Verify:** readback mọi active containers/templates/revisions và đánh giá historical impact/residual risk.
- **Learn:** cập nhật detection, policy, ownership, CI gates, runbooks và post-incident actions.

**Ghi nhớ:** *Không có containment đáng tin nếu chưa xác minh hiệu lực; không có eradication nếu nguồn tạo lại workload vẫn còn; không có closure nếu runtime identity và residual risk chưa được đọc lại.* Mục tiêu là giảm thiệt hại, bảo toàn chứng cứ và khôi phục dịch vụ có thể kiểm toán trong phạm vi DEVSECOPS_CONTAINER_SECURITY.

## 35. Worked example — Một incident từ alert đến verified recovery

Phần này ghép các quy trình thành một case duy nhất. Mọi timestamps/IDs đều là giả lập để luyện cách suy luận, không phải evidence của production.

### 35.1. Tóm tắt dữ liệu ban đầu

| Nguồn | Observation | Confidence ban đầu |
|---|---|---|
| Runtime sensor | Process tree khác baseline trong CID-001 | Medium |
| Network flow | Egress tới destination chưa có trong dependency inventory | High |
| Kubernetes API | Pod UID POD-001 dùng ServiceAccount payments-sa | High |
| Runtime status | CID-001 có raw imageID không khớp release record đang lưu | Medium; cần OCI/CRI mapping |
| Registry audit | Push artifact từ principal ít dùng trong cùng time window | Medium; chưa kết luận compromise |
| CI provenance | Thiếu attestation cho digest đang chạy | High đối với provenance gap |
| Business owner | Có batch release cùng cửa sổ nhưng không xác nhận shell process | Medium |

### 35.2. Timeline và quyết định

| Thời gian giả UTC | Hành động/quan sát | Quyết định |
|---|---|---|
| 09:00 | Runtime event EV-01 | Tạo candidate alert |
| 09:01 | Flow event EV-02 từ cùng CID-001 | Correlate, nâng confidence |
| 09:03 | SIEM tạo incident candidate | Gán SOC triage owner |
| 09:10 | Xác minh Pod UID, containerID, node, controller và service | Scope ban đầu là payments-api/POD-001 |
| 09:18 | Thu Pod metadata, container status, event refs, registry/CI refs | Bảo toàn evidence tối thiểu |
| 09:22 | Kiểm approved change; batch release không giải thích process/egress | Chuyển SUSPECTED, yêu cầu incident lead |
| 09:25 | Incident commander declare incident | Phân công IR, Platform, App, IAM, Registry |
| 09:30 | Review all NetworkPolicies/CNI/cloud paths; xác định scoped quarantine option | Không dựa trên default-deny đơn lẻ |
| 09:35 | Authorized operator áp containment theo change/incident approval | Giữ out-of-band logs/IR channel |
| 09:40 | Flow source độc lập xác nhận destination không còn reachable từ scope | CONTAINED theo network objective |
| 10:00 | API Audit/registry/CI review phát hiện ServiceAccount activity ngoài expected profile | Mở rộng identity/artifact scope |
| 10:20 | IAM owner xác định credential liên quan và staged revoke/rotate | Không rotate credentials không liên quan |
| 11:00 | Trusted CI build tạo final digest mới, SBOM/scan/sign/provenance được verify | ERADICATING |
| 11:30 | Canary deploy và health/security checks | RECOVERING |
| 12:00 | Runtime readback all affected containers/controllers/revisions | RUNTIME_VERIFIED nếu scope đầy đủ |
| 12:30 | Owner/IR review data impact, evidence gaps, exceptions | RESOLVED_VERIFIED hoặc PARTIAL theo kết quả |

### 35.3. Evidence để chuyển trạng thái

- ALERT_OPEN → TRIAGE: alert ID/source/event time và asset identity.
- TRIAGE → SUSPECTED: correlated process + network evidence, approved-change mismatch.
- SUSPECTED → CONFIRMED: incident commander quyết định theo policy và evidence đủ tin cậy; không dựa duy nhất vào digest mismatch.
- CONTAINMENT_IN_PROGRESS → CONTAINED: independent flow/identity/runtime evidence cho thấy exposure đã giảm.
- INVESTIGATING → ERADICATING: root cause/hypothesis được xác nhận đủ để thực hiện rebuild/credential remediation.
- RECOVERING → RUNTIME_VERIFIED: tất cả affected active instances và future templates đã được readback.
- RESOLVED_VERIFIED → CLOSED: historical impact/residual risk/evidence custody/approvals/actions được ghi.

Nếu không có historical Pod/flow logs cho một phần window, ghi FORENSIC_GAP. Không suy ra “không có exfiltration”.

### 35.4. Quyết định kết thúc mẫu

Giả sử runtime readback đầy đủ cho tất cả active instances, nhưng historical audit window có 20 phút thiếu log. Kết luận có thể là:

- Active exposure: CONTAINED và RUNTIME_VERIFIED.
- Image: PATCHED_VERIFIED trong phạm vi active workloads.
- Credentials: rotated theo exact principal scope.
- Historical data impact: UNKNOWN trong khoảng log gap; Data Owner/IR tiếp tục review.
- Incident state: RESOLVED_VERIFIED_WITH_RESIDUAL_GAP hoặc PARTIAL theo policy.
- Follow-up: khôi phục audit delivery, thêm synthetic test cho telemetry loss, owner/deadline cụ thể.

**Không gọi toàn bộ sự cố “không có impact”** chỉ vì workload hiện đã sạch.

## 36. Rubric đánh giá bài thực hành và deliverables

### 36.1. Rubric học thuật

| Năng lực | Trọng số gợi ý | Tiêu chí đạt |
|---|---:|---|
| Detection/triage | 15% | Phân biệt event/ingest time, alert/incident, false positive và confidence |
| Identity/scope | 15% | Dùng cluster/Pod UID/containerID/imageID/controller/service owner đúng |
| Evidence/custody | 15% | Raw refs, timestamps, tool/version, integrity, redaction và gaps |
| Containment | 15% | Blast radius, CNI/NetworkPolicy semantics, approval và independent validation |
| Investigation | 15% | Process/network/filesystem/identity/registry/CI correlation |
| Eradication/recovery | 15% | Trusted rebuild, scoped credential changes, canary và runtime readback |
| Reporting/learning | 10% | Timeline, owner, residual risk, post-incident action và clear closure state |

Đây là rubric học tập, không phải chuẩn severity hoặc SLA bắt buộc. Người học phải giải thích **vì sao** chọn hành động, evidence nào hỗ trợ và giới hạn nào còn lại.

### 36.2. Deliverables bắt buộc

1. Alert triage sheet: alert IDs, source, event/ingest time, confidence, Pod/container identity.
2. Scope graph: clusters/namespaces/Pods/digests/ServiceAccounts/nodes/controllers/services/owners.
3. Evidence manifest và custody log đã redacted.
4. Hypothesis matrix: observed signal, benign explanation, evidence needed, risk if true, reviewer.
5. Containment decision record: exact scope, approver, action, side effects, validation and rollback.
6. Investigation timeline và data/credential impact assessment.
7. Eradication plan: trusted source/base/builder, image/SBOM/scan/signature/provenance, IAM/RBAC fixes.
8. Recovery validation: canary, service health, runtime imageID, policy and sensor coverage.
9. Closure summary: state, residual gaps, exception, owner, deadlines and approvals.
10. Post-incident improvement tickets: detection, data quality, CI policy, runtime hardening and training.

### 36.3. Điều kiện không đạt

Bài thực hành không đạt nếu:

- Dùng Pod name hoặc image tag làm identity duy nhất.
- Kết luận compromise chỉ từ một alert hoặc CVE severity.
- Gọi default-deny NetworkPolicy là isolation mà không kiểm policies/CNI.
- Xóa/restart workload trước khi đánh giá evidence/approval.
- Dump Secret payload hoặc token vào evidence/report.
- Xem CI build hoặc GitOps merge là runtime remediation.
- Bỏ init/sidecar/ephemeral containers, CronJobs hoặc old revisions khỏi scope.
- Gọi incident CLOSED dù historical evidence gap/residual risk chưa được ghi.
- Không có owner/approver cho containment hoặc credential rotation.

## 37. Chỉ số sau sự cố và cải tiến liên tục

### 37.1. Metrics nên review

| Metric | Định nghĩa cần công bố | Câu hỏi |
|---|---|---|
| Alert enrichment coverage | Alerts có cluster/Pod UID/containerID/imageID/owner / eligible alerts | Có xác định đúng workload không? |
| Detection-to-acknowledgment | AcknowledgedAt - detectedAt | On-call có nhận kịp không? |
| Detection-to-containment | Verified containment time - detection time | Exposure giảm nhanh đến đâu? |
| Detection-to-runtime-verified | Full runtime readback time - detection time | Mất bao lâu để chứng minh scope active đã xử lý? |
| Evidence completeness | Evidence items có source/time/custody/owner / required items | Điều tra có thể kiểm toán không? |
| Historical gap count | Time windows/assets không còn telemetry | Có vùng mù nào cần sửa? |
| Credential rotation coverage | Affected credentials đã revoke/rotate/verified / affected credentials | Identity risk còn không? |
| Recurrence rate | Same root-cause class trong review window | Root cause đã được loại bỏ chưa? |
| Exception aging | Open/expired incident-related exceptions by age | Residual risk có owner không? |
| Corrective action on-time | Actions completed by approved due date / due actions | Bài học có chuyển thành thay đổi không? |

### 37.2. Không dùng metric để che sự cố

- MTTA nhanh không đồng nghĩa containment nhanh.
- Không có alert không đồng nghĩa không có anomaly nếu sensor coverage giảm.
- Không có active Pod không đồng nghĩa không có historical data impact.
- Image digest mới không đồng nghĩa mọi workload đã dùng.
- Một exception được phê duyệt không đồng nghĩa risk đã biến mất.
- Số incident tăng có thể do detection/enrichment tốt hơn, không nhất thiết security suy giảm.

### 37.3. Post-incident review

Trong retrospective, hỏi:

1. Detection rule có signal/noise phù hợp không? Có missed signals?
2. Alert enrichment có đủ cluster/Pod UID/containerID/digest/owner không?
3. Sensor, API Audit, CNI flow, registry và CI evidence có gaps/drops?
4. Scope expansion có bỏ sót sidecars, Jobs, CronJobs, nodes, clusters hoặc cloud identities?
5. Containment có hiệu quả và giữ được telemetry/evidence không?
6. Credential rotation có đúng scope và tránh shared-secret outage?
7. GitOps/CRD/CI pipeline nào có thể tái tạo workload vulnerable?
8. Recovery tests có kiểm DNS, storage, network, IAM, secrets và business transaction?
9. Exceptions và ownership có rõ, còn quá hạn không?
10. Action nào cần thêm vào CI gate, admission, runtime detection, inventory hoặc training?

Mỗi action cần owner, due date, success evidence và reviewer. “Đã họp retrospective” không phải bằng chứng root cause đã được sửa.

