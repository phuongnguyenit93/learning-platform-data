# Liên kết sự kiện với Pod, image digest và chủ sở hữu

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Giám sát runtime  
> **Trọng tâm:** Chuyển sự kiện bảo mật từ tầng process, container runtime, kernel, mạng, Kubernetes và cloud thành một bản ghi có thể hành động: **Pod nào, container/image digest nào, workload/controller nào, nhóm nào chịu trách nhiệm, mức độ chắc chắn của bằng chứng là bao nhiêu**.

## 1. Mục tiêu học tập và tình huống thực tế

Sau bài học, người học có thể:

1. Giải thích vì sao một event như “process bất thường mở file” **chưa đủ** để tạo cảnh báo hữu ích nếu không gắn được Pod, image thực đang chạy và người phụ trách.
2. Phân biệt **Pod name, Pod UID, namespace, cluster identity, container name, runtime container ID, image reference và image digest**, chọn khóa đúng cho từng loại join.
3. Truy vết `ownerReferences` từ **Pod → ReplicaSet → Deployment**, **Pod → Job → CronJob**, hoặc Pod → StatefulSet/DaemonSet và phát hiện trường hợp owner trực tiếp, operator/CRD hoặc owner mất dấu.
4. So sánh image dự định triển khai trong `spec.containers[].image` với **imageID thực được runtime báo** trong `status.containerStatuses[]`, bao gồm init containers, sidecars và ephemeral debug containers.
5. Hiểu khác biệt giữa tag mutable, digest pin theo OCI image index, digest manifest theo nền tảng và format `imageID` của từng CRI.
6. Liên kết event từ Falco/eBPF/Tetragon/CRI/Kubernetes Audit/Kubernetes Events/CNI với metadata Pod **theo thời gian**, ngay cả khi Pod đã bị xóa hoặc container đã restart.
7. Thiết kế enrichment pipeline với nguồn tin cậy, provenance, confidence, deduplication, time window và chính sách xử lý metadata thiếu.
8. Ánh xạ workload sang **technical owner, service owner, on-call, risk owner** qua service catalog, GitOps/release metadata hoặc nhãn đã có kiểm soát, tránh tin mù quáng vào label do workload tự khai.
9. Làm các bài lab chỉ đọc và offline để kiểm Pod/container/image metadata, owner chain, tổng hợp security event và phát hiện các trường hợp join sai.
10. Xây runbook triage, SLO telemetry, checklist kiểm chứng và incident response có thể dùng trong DevSecOps.

**Tình huống:** một cảm biến runtime phát hiện container gọi tiến trình shell ngoài hành vi bình thường vào lúc 09:14:22 UTC. Event chỉ chứa `container_id=7f2...` và `node=worker-04`. Khi SOC kiểm tra thì Pod đã bị thay do rollout; lệnh `kubectl get pod old-name` trả NotFound. Một Pod mới cùng tên gần giống đang chạy image tag `stable`, nhưng tag đã được trỏ sang image digest khác sau thời điểm event. Nếu SOC lấy digest của Pod hiện tại hoặc nhìn tag trong Git để suy image lúc 09:14, nhóm có thể điều tra **sai artifact và sai bản triển khai**.

Vấn đề không phải thiếu log đơn lẻ mà là **thiếu chuỗi định danh và snapshot đúng thời điểm**. Hệ thống cần kết nối security event → container lifecycle → Pod UID → controller UID/release → image digest thực → ownership đáng tin → incident/ticket.

**Nguyên tắc:** *một cảnh báo runtime chỉ đủ để hành động khi có đường dẫn bằng chứng từ sự kiện tới workload, artifact và chủ sở hữu; khi một mắt xích chưa chắc chắn, phải giữ `UNKNOWN` thay vì đoán.*

## 2. Phân biệt sự kiện, cảnh báo và bằng chứng

### 2.1. Có nhiều loại “event”

| Nguồn | Ví dụ | Thường chứa | Không tự cung cấp |
|---|---|---|---|
| Host/runtime security sensor | Process execution, file access, syscall, network connect | Time, node/process/container ID, rule/severity | Owner business, release intent, image signer |
| Falco (theo rule/driver/version) | Rule triggered từ syscall/k8s/audit event | Rule, priority, output fields, Kubernetes metadata nếu enrichment có | Bảo đảm mọi event đều có Pod UID/digest |
| Tetragon hoặc eBPF sensor | Process/network/file observability hoặc policy event | Process context, namespace/container metadata tùy sensor | Trạng thái image signing, tenant owner |
| Kubernetes Audit | API create/update/delete/exec/patch/role change | User, resource, verb, object/response metadata theo audit level | Toàn bộ syscall trong container |
| Kubernetes Events | Scheduling, pulling image, crash, failed mount | Reason, regarding/involvedObject, timestamps/count | Bằng chứng mọi hành vi tấn công |
| Kubelet/CRI lifecycle | Container created/started/stopped, image ID | Pod/container identity, runtime timestamps | Owner service nếu chưa join controller |
| CNI/flow logs | Outbound destination, policy verdict | Pod/IP/cgroup/source network fields tùy CNI | Process syscall đầy đủ hoặc image provenance |
| Registry/build/CI | Image digest, signature, SBOM, scanner report | Artifact/build identity và release metadata | Pod nào đã thực sự chạy artifact đó |
| App/OTel tracing | Request, tenant, span, business transaction | Request ID, trace ID, service metadata | Kernel-level operation nếu không instrument |

**Kubernetes Event object** (API events) không đồng nghĩa **runtime security event**. Một reason `BackOff` có thể là dấu hiệu ứng dụng lỗi, không phải chứng cứ tấn công; một event Falco có thể là rule false positive. Hãy giữ trường `event.source`, `event.type` và `detection.rule` để không nhập nhằng.

### 2.2. Bốn trạng thái cần tách

- **Raw observation:** sensor thực sự ghi gì, tại đâu, khi nào? Giữ bản gốc có kiểm soát.
- **Enriched event:** thêm Pod UID, container/name, imageID, controller, release, owner từ nguồn khác; ghi nguồn, thời điểm và độ tin cậy.
- **Detection alert:** quy tắc phân tích chọn event/chuỗi event vượt ngưỡng; có severity, confidence và playbook.
- **Incident:** con người hoặc hệ thống có thẩm quyền xác nhận cần ứng phó, thu chứng cứ, containment, khôi phục và rút kinh nghiệm.

Không tạo ticket có gán chắc chắn “Team A xâm nhập” chỉ dựa vào một event thiếu Pod UID. Cũng không loại event chỉ vì metadata enrichment trả rỗng: thiếu join có thể chính là detection gap.

## 3. Chọn khóa định danh: Pod name không đủ

### 3.1. Các ID thường gặp

| Field | Được sinh/nguồn | Dùng cho | Rủi ro khi dùng sai |
|---|---|---|---|
| Cluster ID/identity | Cloud account + cluster UID hoặc nguồn định danh quản trị | Tránh nhầm nhiều cluster | Cluster display name có thể trùng/đổi |
| Namespace name/UID | Kubernetes API | Scope RBAC/service; namespace lifecycle | Namespace name có thể được tái tạo sau xóa |
| Pod name | Pod metadata | Hiển thị/triage | Pod thay thế hoặc tên tái sử dụng, không phải identity bất biến |
| **Pod UID** | Kubernetes API tại creation | Join lifetime của một Pod cụ thể | Pod mới là UID khác, kể cả tên giống |
| Container name | PodSpec | Xác định app/init/sidecar trong Pod | Tên lặp qua nhiều Pod và restarts |
| **Runtime container ID** | CRI/container runtime | Join sensor event với một lần tạo container | ID đổi khi container restart; khác format theo runtime |
| Container restart count | Kubelet/status | Thấy số lần restart | Không thay container ID, counter không phải global ID |
| Image reference | PodSpec, ví dụ `repo:tag` | Release intent | Tag có thể mutate; không xác thực artifact |
| **ImageID/raw image digest** | Pod status/CRI | Artifact runtime sử dụng | Format khác nhau, có thể là index/manifest/config digest |
| Controller UID | OwnerReferences/controller API | Join controller object phiên bản cụ thể | Controller được tạo lại có thể cùng tên nhưng UID mới |
| Deployment revision / release ID | Controller annotations, GitOps/CD | Truy trace rollout version | Annotations có thể user-set/missing |
| Team/service ID | Service catalog, org registry | Triage và gán on-call | Không suy chắc từ nhãn không được bảo vệ |

### 3.2. Khóa tương quan khuyến nghị

**Khóa Pod:** `cluster_identity + namespace_uid (nếu có) + pod_uid`. Trong một cluster, Pod UID duy nhất theo API object lifetime; thêm cluster giúp không trùng dữ liệu khi nhiều môi trường/restore/import.

**Khóa container instance:** `cluster_identity + runtime_container_id đầy đủ`, kiểm kèm Pod UID/node/time nếu có. Một app container restart có thể có **hai container IDs** dưới **cùng Pod UID và container name**.

**Khóa controller:** `cluster_identity + controller_api_group + kind + namespace + controller_uid`. Không join ngược một Deployment dựa vào tên ReplicaSet có suffix; dùng `ownerReferences`.

**Khóa artifact:** digest có thuật toán và media type/cấp độ rõ (OCI index/manifest/config), repository/source; không đơn giản biến chuỗi `sha256` bất kỳ thành một “signed release”.

**Khóa ownership:** service catalog ID/team ID đã được quản trị + thời điểm hiệu lực của mapping; không dùng email/username tự đặt trong annotation làm chứng cứ duy nhất.

### 3.3. Phản ví dụ: tên giống nhau, Pod khác

```text
09:14:22Z event:  cluster=lab-a, podUid=UID-OLD, containerID=CID-OLD
09:16:00Z delete: old Pod removed
09:16:05Z create: pod name service-0, podUid=UID-NEW, containerID=CID-NEW
09:20:00Z analyst queries service-0 -> UID-NEW, imageID=DIGEST-NEW
```

Nếu analyst gán event cũ vào UID-NEW chỉ vì `pod_name=service-0`, đó là một **false join**. Với StatefulSet, tên Pod có thể tái sử dụng qua recreate; với Deployment, Pod name thường đổi theo ReplicaSet/hash nhưng cũng không nên dùng làm identity chính.

**Quy tắc:** Pod UID và container ID đầy đủ là dữ liệu ưu tiên. Khi không có, dùng candidate join có giới hạn thời gian/node/namespace và giữ trạng thái **AMBIGUOUS/LOW_CONFIDENCE**.

## 4. Từ Pod tới workload: ownerReferences là một đồ thị

### 4.1. Những chuỗi thường gặp

```mermaid
flowchart TD
  D["Deployment UID"] --> R["ReplicaSet UID"]
  R --> P1["Pod UID"]
  S["StatefulSet UID"] --> P2["Pod UID"]
  DS["DaemonSet UID"] --> P3["Pod UID"]
  CJ["CronJob UID"] --> J["Job UID"]
  J --> P4["Pod UID"]
  O["Operator / custom controller UID"] --> P5["Pod UID"]
  NP["Direct Pod (no controller owner)"] --> C["Ownership fallback: service catalog / namespace policy"]
```

Trường `metadata.ownerReferences[]` thường chứa `apiVersion`, `kind`, `name`, `uid` và `controller`. Lấy phần tử `controller: true` khi cần biết controller sở hữu vòng đời object. OwnerReference có thể vắng mặt, đặc biệt với Pod tạo trực tiếp, resource được adopt theo quy trình riêng, hoặc một object/custom controller không tuân bố quan hệ như ví dụ.

### 4.2. Vì sao owner trực tiếp chưa phải owner dịch vụ?

Với Deployment:

1. Pod có `ownerReferences.kind=ReplicaSet`.
2. ReplicaSet có owner `Deployment`.
3. Deployment có thể gắn label service/team/part-of hoặc liên kết từ GitOps inventory.
4. Service catalog xác định **business owner/on-call** phù hợp workload và environment.

Với CronJob:

1. Pod → Job.
2. Job → CronJob (nếu được tạo từ CronJob; có Job tạo thủ công không có CronJob).
3. CronJob/release → owner.

Với DaemonSet: Pod có thể trỏ trực tiếp đến DaemonSet. Một node agent bị alert phải được chuyển cho **platform/on-call** thay vì mặc định gán App team từ namespace `kube-system`.

Với custom operator: Pod có thể thuộc custom resource qua controller, hoặc thuộc controller trung gian. Không giả định danh sách chính xác mọi CRD; cần hiểu CRD schema/ownership và service catalog.

### 4.3. Nguồn sở hữu và độ tin cậy

| Nguồn owner | Độ tin cậy điển hình | Kiểm tra bổ sung |
|---|---|---|
| Service catalog được quản lý, có ID immutable và lịch sử | Cao khi đồng bộ đúng | Mapping controller UID/service ID/cluster/namespace theo thời điểm |
| GitOps application + signed release manifest | Cao cho deploy intent | Repo/commit ownership, drift và người có quyền sửa |
| Namespace owner registry do Platform cấp | Trung bình–cao | Namespace có chia nhiều service/tenants không? |
| Workload labels/annotations enforced qua admission | Trung bình–cao nếu không tự sửa được | RBAC và policy quản labels |
| Label `team=abc` do developer tùy ý đặt | Thấp–trung bình | Có thể sai, giả mạo hoặc stale |
| Container image repository name | Thấp nếu dùng độc lập | Có thể trùng team hoặc shared image |
| Pod name prefix/regex | Thấp | Hash suffix, name reuse, operator naming |
| Last committer Git | Không đủ làm runtime owner | Committer khác service/on-call owner |

**Không tự động cấp quyền containment hoặc gửi dữ liệu incident nhạy cảm cho owner chỉ suy từ label không được tin cậy.** Gán người trực ban qua hệ thống directory/on-call có xác thực; ghi nhãn nguồn và confidence.

## 5. Image reference, imageID và digest: tránh gán sai artifact

### 5.1. Ba giá trị thường bị trộn

```yaml
# Đoạn manifest minh họa: intent trong PodSpec.
containers:
  - name: api
    image: registry.example.invalid/team/api:stable
```

```json
{
  "specImage": "registry.example.invalid/team/api:stable",
  "statusImage": "registry.example.invalid/team/api:stable",
  "statusImageID": "registry.example.invalid/team/api@sha256:<resolved-digest>"
}
```

- **`spec.containers[].image`:** reference ứng dụng yêu cầu; nếu là tag mutable, cùng tag có thể trỏ artifact khác theo thời gian.
- **`status.containerStatuses[].image`:** reference runtime/kubelet báo theo trạng thái; có thể là tên/tag tương tự.
- **`status.containerStatuses[].imageID`:** định danh image runtime báo, thường có digest hoặc runtime prefix; là **bằng chứng quan trọng nhưng không phải tiêu chuẩn một format duy nhất**.

**Không lấy tag hiện tại từ registry để suy digest của một container đã chạy trong quá khứ.** Registry tag có thể chuyển, Pod bị xóa và cache/pull policy khác nhau. Phải giữ snapshot imageID và release record ở **thời điểm chạy**, có thể đối chiếu registry/OCI artifact metadata khi cần.

### 5.2. OCI image index, image manifest và image config

Một image multi-platform có thể có:

- **OCI image index/dockermanifest list digest:** trỏ tới manifest cho nhiều architectures.
- **Per-platform image manifest digest:** manifest cụ thể cho linux/amd64, linux/arm64...
- **Image config digest:** JSON cấu hình image, thường cũng là SHA256 nhưng **không phải cùng artifact** với manifest/index.

Do đó:

- Một release pin `repo@sha256:INDEX` có thể được runtime trên node amd64 resolve thành **manifest digest** khác chuỗi INDEX (vẫn thuộc cùng index).
- Một CRI `imageID` có thể chứa `docker-pullable://repo@sha256:...`, `repo@sha256:...`, hoặc format liên quan config digest/runtime local ID tùy engine/version.
- Không đánh đồng mọi giá trị bắt đầu `sha256:`. **Ghi raw imageID, normalized digest, digest type (nếu biết), evidence source và mức chắc chắn.**
- Để chứng minh manifest thuộc index, phải có registry/OCI index mapping đáng tin cậy; không tự suy bằng chuỗi/tên.
- Kiểm signature/provenance riêng dựa trên digest và policy signer/issuer/subject, không suy “đã ký” từ `imageID`.

### 5.3. Mọi container phải có image map riêng

Trong một Pod, có thể có:

- App chính `containers[]` với digest A.
- Proxy/logging sidecar với digest B.
- Init container hoặc restartable init sidecar với digest C.
- Ephemeral debug container được thêm sau với digest D.

Sự kiện process từ sidecar **không được gán** digest A của app. Join cần `container_id + container_name + Pod UID + event time` rồi đọc **status list tương ứng**: `containerStatuses`, `initContainerStatuses` hoặc `ephemeralContainerStatuses`.

### 5.4. Ghi release intent và runtime truth độc lập

Một record đúng nên có:

```text
declaredImage: registry/team/api@sha256:<approved-release-index>
runtimeImageIDRaw: registry/team/api@sha256:<actual-platform-manifest>
runtimeImageDigestType: manifest (VERIFIED by OCI index mapping)
signatureVerification: PASS (source: admission/CI policy attestation)
podUid: <immutable Pod UID>
containerID: <full CRI ID>
imageMatchDecision: MATCHED_BY_INDEX_MEMBERSHIP
```

Khi chưa xác minh được index membership, điền `imageMatchDecision: UNKNOWN`, không biến khác nhau giữa hai digest thành supply-chain compromise ngay.

## 6. Chuẩn hóa sự kiện: schema có provenance và confidence

### 6.1. Một event sau enrichment

```json
{
  "eventId": "runtime-lab-0008",
  "eventTimeUtc": "2026-12-14T09:14:22.093Z",
  "ingestTimeUtc": "2026-12-14T09:14:24.050Z",
  "source": {
    "system": "illustrative-runtime-sensor",
    "sensorVersion": "demo-1",
    "nodeName": "worker-04"
  },
  "detection": {
    "ruleId": "LAB_UNEXPECTED_SHELL",
    "severity": "medium",
    "observedAction": "process_start"
  },
  "cluster": {
    "identity": "lab-cluster-a"
  },
  "kubernetes": {
    "namespace": "payments",
    "namespaceUid": "namespace-uid-placeholder",
    "podName": "payments-api-old",
    "podUid": "pod-uid-placeholder",
    "containerName": "api"
  },
  "container": {
    "runtimeContainerId": "containerd://<full-container-id>",
    "runtimeImageIdRaw": "repo@sha256:<manifest-digest>",
    "runtimeImageDigestType": "UNKNOWN"
  },
  "workload": {
    "controllerKind": "Deployment",
    "controllerUid": "deployment-uid-placeholder",
    "serviceId": "svc-payments-api"
  },
  "ownership": {
    "teamId": "payments-platform",
    "onCallRoute": "approved-oncall-route",
    "source": "managed-service-catalog",
    "confidence": "high"
  },
  "enrichment": {
    "status": "PARTIAL",
    "sources": [
      "runtime-sensor",
      "historical-pod-snapshot",
      "controller-owner-graph",
      "service-catalog"
    ],
    "missing": ["index-manifest-verification"]
  }
}
```

**Chú ý:** toàn bộ IDs và nội dung trong khối trên là **dữ liệu giả**, không khẳng định format cố định của Falco/Tetragon hoặc một cloud provider. Triển khai thật cần JSON schema version, required/optional fields, enum types, event ID uniqueness, clocks, timezone, raw-event reference và privacy controls.

### 6.2. Các field bắt buộc tối thiểu cho điều tra

| Nhóm | Field | Vì sao |
|---|---|---|
| Observation | event ID, event timestamp, ingest timestamp, source/rule | Dedup, latency, source of truth |
| Node/runtime | node identity, runtime container ID/CRI type | Join process với container cụ thể |
| Kubernetes | cluster identity, Pod UID, namespace, container name | Loại bỏ nhầm namespace/Pod name |
| Artifact | declared image, raw imageID, digest type/confidence | Tìm release/vulnerabilities đúng |
| Owner | controller owner chain, service ID, team/on-call source | Chuyển đúng người và cấp quyền xử lý |
| Control | policy version, image signer verdict nếu có | Phân biệt runtime finding và release trust |
| Quality | enrichment status/confidence/missing fields | Không che metadata gap |
| Evidence | raw-event pointer, snapshot version/time | Truy lại chứng cứ khi Pod mất |

### 6.3. Sự kiện không đủ khóa vẫn cần giữ

Giữ được `eventTime` + `node` + `full containerID` đã có thể liên kết Pod qua cache CRI/metadata nếu timestamp phù hợp. Nếu chỉ có process name và Pod name, không thể khẳng định duy nhất; tạo candidate set, giới hạn thời gian, đánh dấu `LOW_CONFIDENCE` và yêu cầu thêm evidence.

Không điền các trường null bằng một Pod đang chạy ngẫu nhiên. Không gắn imageID từ container đầu tiên cho sự kiện của init/sidecar.

## 7. Kiến trúc correlation/enrichment có thể vận hành

```mermaid
flowchart TD
  A["Runtime/eBPF/Falco/Tetragon event"] --> N["Normalize event + clock + source"]
  K["K8s informer/watch + API snapshots"] --> CACHE["Time-aware Pod/container mapping"]
  CRI["CRI lifecycle and kubelet metadata"] --> CACHE
  OWN["OwnerReferences: controller graph"] --> CAT["Trusted service catalog / ownership history"]
  REG["OCI registry + CI signer/SBOM provenance"] --> IMG["Image digest resolution"]
  N --> JOIN["Join by cluster, container ID, Pod UID and event time"]
  CACHE --> JOIN
  CAT --> JOIN
  IMG --> JOIN
  JOIN --> QUAL{"Confidence and missing fields?"}
  QUAL -- "Sufficient" --> ALERT["Enriched security alert + runbook"]
  QUAL -- "Ambiguous" --> QUAR["Unresolved queue + enrichment retry"]
  ALERT --> SIEM["SIEM/SOC/on-call and incident evidence store"]
  QUAR --> SIEM
```

### 7.1. Một pipeline chuẩn thường có bảy bước

1. **Ingest:** đọc sensor events, API audit và lifecycle metadata theo kênh được cho phép; giữ raw-event immutable reference.
2. **Normalize:** timestamp UTC, event type, severity, node, full runtime container ID, source schema version; loại dữ liệu secrets/PII không cần.
3. **Enrich theo container:** tìm mapping `containerID → Pod UID + containerName + node + start/stop time` từ snapshot/cache thời gian.
4. **Enrich theo Pod:** metadata namespace, labels do admission bảo vệ, ownerReferences, Pod creation/deletion, node.
5. **Resolve workload:** đi lên controller owner graph (ReplicaSet → Deployment, Job → CronJob), liên kết release/service catalog.
6. **Resolve artifact:** lấy imageID thực tại container lifetime, đối chiếu CI release digest và OCI index mapping/signature nếu cần.
7. **Score, route, audit:** xác định confidence, dedup/suppress hợp lý, gán on-call, evidence link, giữ event chưa giải quyết để xử lý tiếp.

### 7.2. Nguồn dữ liệu không giống nhau về độ trễ

- Runtime event có thể tới gần thời gian thực, Kubernetes informer metadata đến sau.
- Controller owner chain có thể cần nhiều API snapshots/watch events.
- Registry/CI attestation có thể tồn tại trước deploy nhưng mapping release sang Pod xuất hiện sau.
- Ownership directory có thể đổi khi service được chuyển nhóm; cần lookup **as-of eventTime** hoặc ghi snapshot owner lúc alert.
- Khi Pod xóa, live Kubernetes API không còn object; historical cache/central logging phải giữ immutable UID mapping.
- Đồng hồ node, log collector, SIEM có thể lệch; dùng event time và ingest time riêng, có tolerance window.

### 7.3. Eventual consistency và kết quả enrichment

Không tạo chuỗi logic “nếu 1 lần không tìm thấy Pod thì chuyển ngay về Unknown team và bỏ qua”. Thay bằng:

- `MATCHED_VERIFIED`: full container ID và Pod UID khớp cùng lifetime, imageID snapshot có nguồn rõ.
- `MATCHED_PARTIAL`: Pod UID đúng nhưng image digest/controller/owner đang chờ.
- `AMBIGUOUS`: nhiều candidate Pod hoặc chỉ có tên trùng.
- `NOT_FOUND`: không có evidence sau thời hạn theo retention/SLO.
- `CONFLICT`: source fields không nhất quán, ví dụ sensor Pod UID khác CRI map; cần investigate.
- `STALE`: snapshot ngoài cửa sổ thời gian, không dùng làm bằng chứng cuối.

Không downgrade severity của một sự kiện nghiêm trọng chỉ vì metadata thiếu; routing tạm sang **SOC/platform triage** thay vì bỏ alert.

## 8. Thời gian là thành phần của khóa join

### 8.1. Pod lifecycle làm dữ liệu dễ sai

Một Pod có thể trải qua Pending → Running → Succeeded/Failed → Deleted. Container trong Pod có thể restart nhiều lần; trạng thái Kubernetes live chỉ phản ánh **container instance hiện tại và một số thông tin trước đó**, không phải toàn bộ lịch sử runtime.

Vì vậy lưu mapping theo khoảng:

```text
cluster=lab-a
podUid=U1
containerName=api
containerID=containerd://CID-1
firstObserved=2026-12-14T09:00:00Z
lastObserved=2026-12-14T09:12:10Z
imageIDRaw=repo@sha256:DIGEST-A

cluster=lab-a
podUid=U1
containerName=api
containerID=containerd://CID-2
firstObserved=2026-12-14T09:12:12Z
lastObserved=2026-12-14T09:30:00Z
imageIDRaw=repo@sha256:DIGEST-A
```

Nếu event xảy ra lúc 09:11 phải join CID-1; nếu lúc 09:15 join CID-2. Đây là **dữ liệu lab giả định**; trong thực tế CRI lifecycle/clock uncertainty cần ghi nhận.

### 8.2. Đừng dùng một timestamp nếu không biết clock source

| Timestamp | Nguồn | Dùng để |
|---|---|---|
| Event occurred (sensor) | Kernel/runtime/app clock | Chọn lifetime container, incident chronology |
| Sensor emitted | Agent | Giám sát queue delay/drop |
| Collector received | Log pipeline | Detect ingestion lag |
| Kubernetes metadata observed | Informer/watch | Biết snapshot có thể đã stale |
| API object creation/deletion | Kubernetes API | Pod/controller lifecycle |
| CI build/sign/release | Pipeline | So artifact và release intent |

Đối với event out-of-order, cho phép **late-arriving enrichment** với watermark/window đã thiết kế. Ghi sai lệch đồng hồ/clock uncertainty; không join vào Pod hiện tại chỉ vì nó cùng tên và cùng node.

### 8.3. Các trường hợp cần negative test

- Pod name được tái sử dụng sau recreate, UID đổi.
- Container restart: container name giống, container ID mới.
- Hai clusters đều có namespace và Pod name giống nhau.
- Image tag mutate giữa hai lần deploy.
- Pod chứa app, init và sidecar sử dụng ba image khác nhau.
- Job do CronJob tạo, một Job khác tạo thủ công tên gần giống.
- Owner controller bị xóa/recreate, name giống nhưng UID đổi.
- Sự kiện đến sau khi Pod đã bị xóa.
- Registry không còn tag/repository nhưng historical digest/evidence vẫn cần.
- Host sensor gắn process với VM/Sentry thay vì guest container (RuntimeClass sandbox).

**Tiêu chí:** không có false join được báo với confidence cao trong các ca trên.

## 9. “Chủ sở hữu” phải là một bản ghi có thể kiểm toán

### 9.1. Phân biệt ba loại owner

| Vai trò | Trả lời câu hỏi | Ví dụ trách nhiệm |
|---|---|---|
| **Technical owner** | Ai sửa Pod manifest, securityContext, image build và pipeline? | Team duy trì repository, Helm chart, GitOps |
| **Service/business owner** | Ai chịu tác động/SLO/dữ liệu nghiệp vụ và quyết định dừng dịch vụ? | Service owner và data owner |
| **Security/on-call responder** | Ai nhận cảnh báo, phân loại và thực hiện containment được phép? | SOC/SRE, incident commander, platform owner |

Không đồng nhất `metadata.ownerReferences` với **con người chịu trách nhiệm**. Kubernetes `ownerReferences` mô tả quan hệ quản lý vòng đời giữa **API objects**, không cung cấp team/on-call. Muốn xác định con người phải join từ controller/release/service ID sang nguồn tổ chức đáng tin.

### 9.2. Gợi ý thứ tự nguồn ownership

1. **Managed service catalog:** service ID gắn với cluster/environment, controller UID hoặc release/application ID, nhóm kỹ thuật và on-call route theo thời điểm.
2. **GitOps/release record đã phê duyệt:** controller thuộc application/repository nào, commit/release artifact nào được triển khai.
3. **Nhãn chuẩn được enforce qua admission** tại namespace/workload, có RBAC giới hạn ai được sửa.
4. **Namespace ownership** do Platform quản lý nếu namespace dùng riêng một service/team.
5. **Untrusted hints:** labels tự do, image repo name, process name, Pod name prefix; chỉ dùng để gợi ý có xác minh.

Khi service được chuyển từ Team A sang Team B, điều tra event tháng trước có thể cần **owner tại thời điểm đó** lẫn **on-call hiện tại**. Hai trường nên tách:

```json
{
  "ownerAtEventTime": "team-a",
  "currentServiceOwner": "team-b",
  "incidentRoute": "team-b-primary-oncall",
  "ownershipChangeEvidence": "service-catalog-change-id",
  "ownerSource": "managed-service-catalog"
}
```

### 9.3. Chống giả mạo metadata

Kẻ kiểm soát CI hoặc quyền tạo Pod có thể đặt `metadata.labels.team=security` rồi tạo event nhằm đổ trách nhiệm sang nhóm khác, nếu hệ thống định tuyến tin nhãn đó. Bảo vệ bằng:

- Không cho nhãn tự khai quyết định **quyền xóa Pod/đọc log nhạy cảm**.
- Dùng admission validation/mutation có governance để bảo đảm các labels bắt buộc, không nhầm label hiện diện với label đáng tin.
- Giới hạn quyền sửa namespace, service catalog, GitOps release mapping và controller labels.
- Lưu raw owner evidence và normalized owner quyết định trong alert.
- Nếu sources xung đột, gắn `OWNERSHIP_CONFLICT` và route tới Platform/SOC thay vì gửi bí mật cho nguồn không xác minh.
- Ghi ngưỡng hồi đáp và fallback on-call rõ khi không tìm được team.

### 9.4. Ma trận phân công theo loại workload

| Loại workload | Owner nghiệp vụ/kỹ thuật thường gặp | Nhóm hỗ trợ |
|---|---|---|
| Deployment ứng dụng | App team/service catalog | SRE/Security |
| StatefulSet database do app sở hữu | App/Data team | Storage/SRE |
| CronJob billing | Batch/App/Data owner | SRE/IAM |
| DaemonSet CNI/CSI/log agent | Platform/Network/Storage owner | Security/SOC |
| Pod vận hành trực tiếp | Người tạo resource và namespace/service owner đã xác minh | Kubernetes Platform |
| Operator-managed Pods | Operator owner và service được CRD phục vụ | Platform/App/Security |
| Ephemeral debug container | Người được cấp quyền debug + owning service | SOC/Platform và auditor |

Không gán mọi DaemonSet cho namespace owner giống app: nhiều system agents có **blast radius node-wide** và cần escalations riêng.

## 10. Liên kết image digest tới CI, SBOM, chữ ký và sự cố CVE

### 10.1. Chuỗi chứng cứ artifact

```mermaid
flowchart LR
  SRC["Git commit / build ID"] --> BUILD["Build provenance + SBOM"]
  BUILD --> REG["Registry artifact digest (OCI index or manifest)"]
  REG --> SIGN["Signature / attestation verification"]
  REG --> REL["Approved release digest and config"]
  REL --> POD["Pod spec image reference"]
  POD --> CRI["CRI imageID for each container"]
  CRI --> EVT["Runtime event to imageID via containerID"]
  EVT --> ALERT["Finding + owner + remediation"]
```

Đường liên kết từ PodSpec tới CRI là một phần **phải kiểm trên runtime**, không chỉ tin Git. Một image đã ký vẫn có thể chạy với `privileged: true` hoặc IAM quá rộng; supply-chain trust và runtime hardening là các lớp khác nhau.

### 10.2. Khi có CVE mới: tìm workload thực bị ảnh hưởng

Một quy trình có kiểm soát:

1. Scanner/SBOM xác định **affected artifact digest hoặc component/package range**, kèm scan timestamp và confidence.
2. Registry/CI tạo tập các digests được xác định ảnh hưởng: OCI index và per-platform manifests được liên kết bằng evidence.
3. Runtime inventory tìm **Pod UID + container ID + raw imageID** đang hoặc đã chạy trong time window.
4. Resolve các Pod thành controller/release/service owner; kể cả init/sidecar, Job đã hoàn thành nếu rủi ro có hậu quả sau chạy.
5. Phân loại exposure: workload đang Running? Image đã bị thay/rebuild nhưng Pod cũ vẫn còn? Có network/data permissions nào?
6. App owner lên kế hoạch rebuild/redeploy; Platform theo dõi rollout và stale replicas; Security kiểm exception SLA.
7. Sau rollout, **readback per-container imageID** và CI signing verdict, không kết luận “tag mới” nghĩa mọi instance đã vá.
8. Giữ historical events/release data phục vụ điều tra vulnerability window.

### 10.3. Không đưa ra kết luận quá mức từ digest

| Dữ kiện | Được suy | Không được tự suy |
|---|---|---|
| PodSpec pin index digest | Intent chọn image index nhất định | Node đã pull đúng platform manifest nếu chưa quan sát |
| Status imageID có digest | Runtime báo image identity theo engine | Đó chắc là signed index digest |
| Chữ ký image PASS | Artifact đã thỏa chính sách trust kiểm | Mọi package không có CVE hoặc runtime privileged=false |
| SBOM của image A | Thành phần có thể có theo công cụ tạo SBOM | Sidecar image B cùng thành phần |
| Scanner PASS hôm qua | Artifact đạt rule ở thời điểm scan | Không có advisory mới hôm nay |
| Registry tag hiện tại là digest B | Tag đang resolve tới B lúc truy vấn | Event quá khứ chạy B |
| CI release sử dụng digest C | Deploy intent là C | Mọi Pod không còn digest cũ D |
| OCI index membership xác minh | Manifest thuộc index cho architecture đó | Không cần kiểm runtime securityContext |

**Câu hỏi điều tra hữu ích:** “Tại thời điểm event, **container instance nào** chạy **digest nào**, thuộc **release nào**, và **ai đã xác minh/approve artifact đó**?”

## 11. Cảm biến runtime có thể nhìn thấy gì?

### 11.1. Host kernel sensor không phải nguồn chân lý duy nhất

| Runtime/cấu hình | Nguồn event khả dụng | Khả năng bỏ sót |
|---|---|---|
| Linux container dùng kernel host | Kernel eBPF/audit, runtime sensor, kubelet/CRI metadata | Events bị drop, namespace/CRI mapping, syscall hooks không đủ |
| User-space kernel sandbox như gVisor | Runtime-native traces, host helper eBPF, app logs | Host eBPF không nhất thiết thấy nguyên syscall app trong Sentry |
| VM-backed sandbox như Kata | Guest agent/trace, host VMM telemetry, kubelet/CRI | Host sensor có thể thấy VMM thay vì process guest |
| Managed container serverless | App/cloud logs, control-plane audit, cloud network/IAM | Không có host-root sensor/CRI access cho customer |
| Kubernetes hostNetwork/debug | K8s audit/process/network metadata | Pod metadata có thể chưa được sensor gắn đúng |

Mẫu này là **mô hình**, không phải bảng cam kết cho mọi phiên bản. Một số sensor vendor có Kubernetes enrichment cho sandbox, nhưng phải kiểm **tài liệu runtime/version và test thực**. Không có event trong host detector không đồng nghĩa syscall/tiến trình đã bị chặn hoặc không tồn tại.

### 11.2. Các trường raw có thể đến theo nhiều format

Một sensor có thể xuất:

```json
{
  "time": "2026-12-14T09:14:22Z",
  "hostname": "worker-04",
  "container.id": "1234abcdef",
  "k8s.pod.name": "payments-api-xyz",
  "proc.name": "sh",
  "rule": "unexpected process",
  "priority": "Warning"
}
```

Đây là **event giả lập**, các keys phản ánh những cách đặt tên thường gặp chứ không cam kết chính xác schema của một phiên bản Falco/Tetragon. Hệ thống ingest phải adapter theo schema của sensor đang sử dụng và lưu raw payload. Đặc biệt:

- `container.id` có thể là short ID, không đủ độc nhất qua nhiều nodes/lifetimes; ưu tiên full ID/CRI metadata.
- `k8s.pod.name` thiếu UID; không tự gán Pod hiện tại theo tên.
- `proc.name=sh` chỉ là **hành vi**: maintenance, entrypoint và attacker đều có thể chạy shell.
- `priority=Warning` không tự có nghĩa severity production là high; cần xét allowlists, context và data classification.

### 11.3. Bật enrichment ở đúng nơi

Các kiểu triển khai có thể:

- Sensor trực tiếp nhận Kubernetes metadata qua integration và gắn Pod UID/container ID.
- Log processor nhận event raw rồi join cache Kubernetes informer.
- Sidecar/agent thu container metadata qua CRI/kubelet với quyền được giới hạn.
- Managed platform đưa deployment/revision/image metadata trong cloud audit.
- App/OTel SDK thêm resource attributes (namespace/Pod UID/container name) cho traces.

**Không yêu cầu gắn host runtime socket vào Pod ứng dụng** hoặc cấp `cluster-admin` cho agent chỉ để enrich. Telemetry agent phải có RBAC/CRI permissions tối thiểu, node placement và audit. Nếu một sensor chỉ hỗ trợ metadata theo name, ghi confidence thấp và thêm join/provenance layer.

## 12. Kubernetes Audit, Kubernetes Events và runtime event: join đúng đối tượng

### 12.1. Kubernetes Audit phù hợp cho control-plane actions

Kubernetes API audit, nếu được cluster admin bật và lưu đúng mức, có thể ghi:

- Ai gửi request CREATE/UPDATE/DELETE Pod/Deployment/ConfigMap/RBAC?
- Ai gọi `pods/exec`, `pods/attach` hoặc `pods/ephemeralcontainers` subresource?
- Ai sửa `serviceAccountName`, pod template, admission policy hoặc namespace labels?
- Request/response metadata, user/impersonation, source IP, requestURI, verb và result, tùy audit policy level/stage.

**Không nhầm:** Kubernetes Audit về request `pods/exec` cho thấy **API call được thực hiện** (và kết quả API), nhưng không tự ghi đủ các lệnh shell bên trong session. Muốn biết process runtime sau đó, join với runtime sensor và app/terminal logs nếu được phép.

### 12.2. Một Audit record có thể thiếu Pod UID

Khi audit request `CREATE pods`, `requestObject` có thể chưa có server-assigned UID ở thời điểm RequestReceived; response object ở ResponseComplete có thể có UID nếu audit level/log config cho phép. Một `pods/exec` có thể chỉ chứa namespace và pod name trong URI/objectRef, **chưa chắc có Pod UID**. Vì vậy cần lookup Pod theo **thời điểm request**, không dựa vào live Pod khi name có thể tái sử dụng.

Không tùy tiện bật audit `RequestResponse` toàn bộ resources: có thể lộ **Secret data, tokens và payload nhạy cảm**, tăng chi phí/lưu trữ. Dùng Kubernetes audit policy theo phân loại dữ liệu và redaction/retention.

### 12.3. Kubernetes Event không thay raw security logs

Trên các Kubernetes versions, Kubernetes Events có thể xuất hiện ở `core/v1 Event` hoặc `events.k8s.io/v1 Event`:

- core Event thường liên kết đối tượng qua `involvedObject.kind/name/namespace/uid`.
- events.k8s.io Event thường dùng `regarding`, `eventTime` và `series`.
- Một Event có count/series và TTL; **không coi nó là immutable forensic ledger**.
- Reason `FailedCreate`/`BackOff` hữu ích để hiểu Pod lifecycle; không đủ chứng minh có malicious process.

Nếu event Kubernetes trỏ tới Pod UID U1 mà runtime event trỏ U2, không gộp chỉ vì tên giống. Giữ nguồn và điều tra bất nhất.

### 12.4. Ví dụ correlation có ba sự kiện

```text
09:10:00Z Kubernetes Audit: CREATE Deployment payments-api by release-bot
09:10:10Z Pod created: UID=P1, owner ReplicaSet=RS1, imageID=sha256:D1
09:14:22Z Runtime sensor: unexpected shell, containerID=C1 → Pod UID=P1
09:16:00Z Kubernetes Audit: pods/exec by user X to Pod name payments-api-...
```

**Không tự kết luận** runtime shell 09:14 do `exec` request lúc 09:16 gây ra (thứ tự thời gian không hợp lý). Đây là một lỗi attribution điển hình khi analyst thấy những sự kiện “cùng Pod” mà không phân tích chronology/time skew. Cần exact timestamps, action semantics và các alternative hypotheses.

## 13. Ưu tiên cảnh báo: thêm context nhưng không tạo “ảo giác chính xác”

### 13.1. Những yếu tố nâng/giảm ưu tiên

| Tín hiệu | Tác động điều tra | Giới hạn |
|---|---|---|
| Rule process suspicious trên production workload | Tăng chú ý | Có thể là shell hợp lệ sau maintenance |
| Image digest chưa từng được CI approve | Tăng rủi ro supply-chain | Cần xác minh digest type và provenance |
| Pod có `privileged` hoặc hostPath/runtime socket | Có thể tăng blast radius | Cần xem Pod thực, không chỉ label |
| Runtime identity có quyền đọc secrets rộng | Tăng tác động tiềm năng | Chưa chứng minh secrets đã bị truy cập |
| Outbound connection tới đích không thuộc baseline | Tăng nghi vấn egress | DNS/service mesh/CDN có thể tạo false positive |
| Pod nằm trong sandbox | Có thêm isolation layer | Không tự bảo đảm không lộ dữ liệu qua IAM/API |
| Event chỉ có Pod name/short CID | Giảm **confidence attribution** | Không nhất thiết giảm severity hành vi |
| Sensor có event loss cao | Đánh dấu visibility gap | Không thể suy “không có hoạt động khác” |
| Image thuộc signed release | Giúp kiểm provenance | Không chứng minh app không có RCE |

**Phân biệt Severity (tác động/hành vi), Confidence (độ chắc về gán nguồn/owner) và Priority (thứ tự xử lý).** Một high-severity event có metadata thiếu vẫn cần SOC triage; không giảm rủi ro bằng cách đặt confidence cao giả.

### 13.2. Mẫu scoring minh họa, không phải thuật toán chuẩn

```text
Observed behavior: unexpected process start
Behavior severity: MEDIUM (context-dependent)
Pod attribution: HIGH (full containerID + historical Pod UID match)
Image attribution: PARTIAL (imageID raw known, OCI type unverified)
Ownership: HIGH (controller UID + managed catalog)
Privilege exposure: UNKNOWN (snapshot absent)
Response priority: HUMAN_TRIAGE
Required next evidence: PodSpec snapshot, signer verdict, app maintenance ticket
```

Không dùng công thức như `severity*confidence` để tự động bỏ sự kiện high risk chỉ vì enrichment bị lỗi. Các risk thresholds phải được Security/SOC review, test false positives và có override/escalation policy.

## 14. Bảo vệ dữ liệu trong pipeline giám sát

### 14.1. Raw events có thể chứa secrets/PII

Syscall/file/network telemetry có thể ghi path chứa tài khoản, command-line arguments chứa password, HTTP URLs có token, environment hoặc file contents nếu sensor bị cấu hình quá mức. Kubernetes Audit mức RequestResponse đối với Secret có thể chứa payload nhạy cảm. Vì vậy:

- Chỉ thu fields cần cho detection; tránh lưu raw arguments hoặc env nếu không thật cần.
- Redact/tokenize identifiers/paths/URLs, tách quyền raw vs enriched/sanitized views.
- Không đưa Secret values hoặc private keys vào event enrichment, labels, annotations.
- Bảo vệ log transport, storage encryption, access controls, tamper-evidence và retention.
- Với multi-tenant cluster, alert routing phải không làm lộ Pod/namespace/team khác.
- SOC/IR cần quy trình legal hold khi incident thật, không xóa hoặc sửa evidence âm thầm.
- Giữ hash/signature hoặc immutable reference của raw event theo chuẩn nội bộ; không khẳng định một file log thông thường có tính chống sửa đổi nếu không có cơ chế.

### 14.2. Quyền tối thiểu cho enrichment agent

Một agent chỉ cần đọc Pod metadata không nên được cấp `list secrets`, `create pods` hay `pods/exec`. Watch/list Pod/ReplicaSet/Deployment/Job/CronJob có thể là cluster-wide capability, phải scope RBAC hợp lý và dùng metadata-only APIs khi khả dụng theo design.

Với DaemonSet cần host visibility, đánh giá seccomp, capabilities, mounts và runtime socket; **không mặc định mount Docker/containerd socket trong Pod chỉ để lấy imageID**. Một socket được mount `readOnly: true` vẫn có thể nhận API mutating nếu client đủ quyền.

### 14.3. Multi-cluster và data residency

- Namespace/name giống nhau trên hai clusters không có nghĩa cùng workload.
- Cluster name/display name có thể đổi; dùng identity quản trị ổn định và source account/region trong evidence.
- Cloud audit và security events có thể chịu yêu cầu lưu trữ dữ liệu theo vùng; kiểm routing và retention.
- Tách tenant trong event store, service catalog và on-call permissions.
- Nếu hệ thống không có stable cluster identity, gắn `CLUSTER_UNVERIFIED` và không join tự động cross-cluster.

## 15. Vận hành pipeline: dedup, lag, cache TTL, replay

### 15.1. Dedup không được xóa bối cảnh quan trọng

Một rule “process starts” có thể sinh nhiều events cho cùng command trong Pod. Dedup theo `rule + cluster + Pod UID + container ID + normalized behavior + time bucket` giúp giảm noise, **nhưng** cần lưu first/last seen, count, raw event refs và severity changes. Không gộp các events trên Pod UID khác hoặc container restart khác chỉ vì rule/Pod name giống.

### 15.2. Các SLI/SLO nên theo dõi

| Chỉ số | Cách hiểu |
|---|---|
| Metadata enrichment success | % runtime events có Pod UID + full CID xác minh, theo runtime/sensor |
| Image attribution coverage | % events có raw imageID và digest type/manifest mapping đủ |
| Ownership routing coverage | % alerts có team/on-call từ nguồn tin cậy |
| Ingest lag p50/p95/p99 | Event occurred → collector/alert received |
| Join lag p95 | Runtime event → Pod/controller metadata complete |
| Missing metadata queue size | Bao nhiêu events đang chờ join, tuổi cao nhất |
| Container lifecycle coverage | Tỉ lệ container starts/restarts/stops có metadata snapshots |
| Event drops/sampling | Agent/collector event loss, backpressure và filter coverage |
| Controller graph resolution | % Pod chains đi được tới workload owner hoặc clear fallback |
| False join rate | % audit mẫu bị gán sai UID/digest/owner |
| Unattributed critical alerts | Critical events thiếu owner nhưng đã route SOC/platform chưa |
| Incident time-to-owner | Thời gian từ detection tới on-call đáng tin |

Các SLO tùy hệ thống; đừng hứa “100% syscall events” nếu driver/sandbox/cloud không cho coverage. **SLO thấp không có nghĩa được vứt events mất metadata**: tạo fallback queue/triage và cảnh báo cho chính pipeline.

### 15.3. Retention và replay

Metadata cache chỉ giữ Pod hiện tại không đủ khi event đến muộn hoặc Pod ngắn hạn. Cần:

- K8s watch/informer + initial list, xử lý reconnect/relist/resourceVersion theo SDK.
- Append-only/historical snapshots cho Pod/containerID → imageID → ownerReferences theo vòng đời.
- TTL đủ qua event-ingestion delay và incident detection window theo retention policy.
- Late-event replay/re-enrichment khi controller/catalog record xuất hiện sau.
- Khi API watch mất events, phân biệt re-list là **state hiện tại** chứ không khôi phục lịch sử đã bị bỏ qua.
- Dedup cho event IDs source-specific; tránh gán cùng event vào hai Pod khi retry.
- Lưu mapping source/change timestamp để tái dựng kết luận trong postmortem.

## 16. Runbook triage: từ một cảnh báo tới đúng người chịu trách nhiệm

```mermaid
flowchart TD
  A["Runtime alert (eventTime, source, raw ID)"] --> B{"Full CID/Pod UID có không?"}
  B -- "Có" --> C["Join historical Pod/container lifecycle"]
  B -- "Không" --> D["Try trusted metadata cache, node/time; mark ambiguous"]
  C --> E["Identify exact container: app/init/sidecar/debug"]
  D --> F["SOC/Platform fallback; request evidence"]
  E --> G["Get raw imageID and verify digest type/release"]
  G --> H["Walk ownerReferences to controller UID"]
  H --> I["Trusted service catalog / on-call mapping as-of time"]
  I --> J{"Confidence đủ để route?"}
  J -- "Có" --> K["Create alert/ticket + evidence + owner"]
  J -- "Không" --> F
  K --> L["Triage impact, authorized containment, preserve evidence"]
```

### 16.1. Checklist của analyst trong 10 phút đầu

- Event là raw sensor, Kubernetes Event hay Audit? Có rule/version/time/source rõ?
- Sensor đang nhìn node, guest/Sentry hay application? Có known blind spots?
- Full container ID có không? Có Pod UID không? Namespace/cluster/node khớp không?
- Historical snapshot của container đó có cùng thời điểm event không?
- Event thuộc app/init/sidecar/ephemeral container nào? ImageID của **đúng container** là gì?
- Declared image có mutable tag không? Runtime image digest loại nào? Release/SBOM/signature matching?
- Controller UID/chains có đầy đủ không? Service catalog/on-call route có được xác minh?
- Workload có privileged/hostPath/IAM rộng hoặc data classification nhạy cảm không?
- Có change/release/exec/ephemeral debug audit gần đó không? Timestamp chronology có hợp lý?
- Cần containment theo quyền nào? Ai phê duyệt? Bằng chứng nào phải preserve?

### 16.2. Quyết định phản hồi theo evidence

| Tình trạng | Hành động phù hợp |
|---|---|
| ContainerID + Pod UID + imageID + owner đều xác minh | Chuyển alert đúng on-call; SOC đồng hành theo severity |
| Pod UID đúng nhưng container không còn tồn tại | Dùng historical snapshot/CRI/audit; không gán image mới |
| Pod name trùng, UID khác | Mark false-join risk, tìm evidence đúng thời điểm |
| ImageID khác release digest có thể do multi-arch | Verify OCI index mapping và CRI format trước kết luận compromise |
| Owner label khác service catalog | Mark conflict; triage qua Platform/SOC |
| Cảm biến có dropped events | Ghi coverage gap; không coi không có log là không có hành vi |
| Critical rule nhưng không biết Pod | SOC/Platform tiếp nhận, mở investigation; không suppress |
| Sự kiện từ system DaemonSet | Route Platform/security owner, cân nhắc blast radius node |
| Event gắn debug ephemeral container | Kiểm quyền `pods/ephemeralcontainers` và audit người dùng |
| Container thuộc Job đã hoàn tất | Dùng Job/CronJob historical mapping; kiểm dữ liệu/tác động sau khi kết thúc |

**Hành động xoá Pod/rollback/disable role** chỉ do on-call/incident commander có quyền thực hiện theo runbook. Metadata enrichment không được tự động hóa containment dựa trên labels chưa được xác minh.

## 17. Thực hành A — Kiểm kê Pod UID, container ID và imageID chỉ đọc

**Mục tiêu:** lấy đúng các khóa nhận diện từ Kubernetes API mà không cần truy cập host, CRI socket hoặc quyền sửa Pod. Đây là bước xuất phát của runtime event correlation.

**Điều kiện:** `kubectl` và `jq`, quyền `get/list pods` trên **namespace lab hoặc môi trường được ủy quyền**. Không dùng token production có quyền admin chỉ để làm bài.

### 17.1. Xem Pods và UID trong namespace được phép

```bash
ns="runtime-lab"

kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

Nếu namespace không tồn tại, kết quả là lỗi. Không tạo namespace hoặc deploy Pod production để “có dữ liệu”. Chọn namespace lab đã được cấp quyền hoặc dùng dữ liệu giả lập ở mục 22.

### 17.2. In từng container status (regular, init, ephemeral)

```bash
ns="runtime-lab"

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
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._kind,
      .name,
      (.containerID // "NO_CONTAINER_ID"),
      (.image // "UNKNOWN_IMAGE"),
      (.imageID // "UNKNOWN_IMAGE_ID"),
      (.restartCount | tostring)
    ] | @tsv
'
```

**Giải thích:**

- `.items[] as $p` giữ Pod context khi chuyển qua danh sách container statuses.
- `containerStatuses` và `initContainerStatuses` khác nhau; với restartable init sidecar, status thường ở nhóm init theo Pod API.
- `ephemeralContainerStatuses` có thể không tồn tại nếu Pod chưa được debug.
- Một Pod Pending hoặc chưa được pull image có thể chưa có status/imageID; ghi `UNKNOWN`, không gán image theo `spec.containers[0]`.
- `restartCount` cho biết số restart, **không cho lịch sử tất cả containerID trước đó**.
- Kết quả hiện tại không bảo đảm Pod/image tồn tại tại thời điểm của một event trong quá khứ. Lưu snapshot có timestamp trong hệ thống được duyệt nếu cần historical correlation.

### 17.3. Đọc một Pod riêng và nhãn nguồn

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq '{
  namespace: .metadata.namespace,
  name: .metadata.name,
  uid: .metadata.uid,
  createdAt: .metadata.creationTimestamp,
  owners: .metadata.ownerReferences,
  labels: .metadata.labels,
  node: .spec.nodeName,
  specContainers: [.spec.containers[]? | {name, image}],
  statusContainers: [.status.containerStatuses[]?
    | {name, image, imageID, containerID, restartCount}]
}'
```

Không chia sẻ toàn bộ annotations/env/volumes vào ticket công khai. Trong PodSpec có thể có host paths, secret names và internal endpoints. Với finding thực, giữ raw snapshot ở evidence store có phân quyền, cung cấp cho ticket bản đã redact.

### 17.4. PASS / FAIL

| Điều kiện | PASS khi | FAIL/UNKNOWN khi |
|---|---|---|
| Pod UID | Có field UID riêng, không dùng name làm key | Chỉ ghi Pod name |
| Full container ID | Có từ status/CRI hoặc ghi thiếu | Sensor short ID bị gán full ID tùy tiện |
| Per-container imageID | Ghi đúng dòng app/init/sidecar | Lấy imageID container đầu tiên áp mọi dòng |
| Node/cluster source | Có namespace, node, cluster context | Trộn Pod giữa hai clusters |
| Metadata freshness | Ghi thời điểm thu snapshot | Kết luận event quá khứ từ trạng thái live |
| RBAC | Chỉ dùng quyền get/list cần thiết | Xin host root/cluster-admin không cần thiết |

## 18. Thực hành B — Đi theo ownerReferences tới Deployment hoặc CronJob

**Mục tiêu:** chuyển một Pod UID thành **controller** đáng tin cậy, không đoán từ tên Pod. Lab chỉ dùng `kubectl get` và `jq`; không thay workload.

### 18.1. Lấy controller trực tiếp của Pod

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  (.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [.apiVersion, .kind, .name, .uid] | @tsv
'
```

Nếu không có output, Pod có thể không có owner controller (Pod tạo trực tiếp), hoặc metadata chưa sẵn/historical record bị mất. **Không tự viết “Deployment” từ Pod name suffix**. Nếu nhiều ownerReferences tồn tại, `controller: true` là ràng buộc trực tiếp cần chú ý; còn owners không có controller flag có mục đích metadata khác.

### 18.2. Pod → ReplicaSet → Deployment

Nếu output có `kind=ReplicaSet`, thay `YOUR_REPLICASET` bằng đúng giá trị:

```bash
ns="runtime-lab"
rs="YOUR_REPLICASET"

kubectl -n "$ns" get rs "$rs" -o json |
jq '{
  replicaSetUid: .metadata.uid,
  replicaSetName: .metadata.name,
  controllerOwner: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {apiVersion, kind, name, uid}
  ]
}'
```

Nếu `controllerOwner.kind=Deployment`, đọc Deployment với tên tương ứng:

```bash
ns="runtime-lab"
dep="YOUR_DEPLOYMENT"

kubectl -n "$ns" get deployment "$dep" -o json |
jq '{
  deploymentUid: .metadata.uid,
  name: .metadata.name,
  labels: .metadata.labels,
  templateLabels: .spec.template.metadata.labels,
  templateImages: [.spec.template.spec.containers[]? | {name, image}]
}'
```

**Quan trọng:** so `ownerReferences.uid` với `metadata.uid` của resource lấy được, không chỉ so tên. ReplicaSet/Deployment có thể bị xóa rồi tạo mới cùng tên. Không lấy Deployment template hiện tại làm bằng chứng image mà Pod cũ đã chạy; imageID ở historical Pod/container snapshot vẫn cần thiết.

### 18.3. Pod → Job → CronJob

Nếu Pod owner là Job:

```bash
ns="runtime-lab"
job="YOUR_JOB"

kubectl -n "$ns" get job "$job" -o json |
jq '{
  jobUid: .metadata.uid,
  jobName: .metadata.name,
  controllerOwner: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {kind, name, uid}
  ],
  jobImages: [.spec.template.spec.containers[]? | {name, image}]
}'
```

Một Job có thể được tạo **thủ công**, không có CronJob owner. Một CronJob có thể chưa có Job/Pod hiện tại nhưng vẫn có future execution risk; static template review/CI thuộc release controls, không thay runtime event join.

### 18.4. Khi controller đã bị xóa

Không coi lỗi `NotFound` là bằng chứng ownerReferences giả. Historical controller graph/snapshots có thể cần để resolve event cũ. Nếu không có, ghi `OWNER_CHAIN_UNRESOLVED` kèm ownerRef UID gốc và route SOC/Platform fallback.

### 18.5. Bảng bàn giao cho service catalog

```text
cluster: <cluster identity>
namespace: <namespace>
podUid: <Pod UID>
directOwner: <kind/name/UID>
topLevelController: <kind/name/UID or UNKNOWN>
gitOpsReleaseId: <release or UNKNOWN>
serviceCatalogId: <id or UNKNOWN>
onCallRoute: <verified route or SOC/Platform fallback>
ownershipSource: <catalog, enforced label, namespace registry, hint>
confidence: HIGH / MEDIUM / LOW / UNKNOWN
```

**PASS:** người học giải thích được vì sao Pod owner “ReplicaSet” thường chưa phải business owner và vì sao cần kiểm exact controller UID.

## 19. Thực hành C — Kiểm imageID của đúng container và xử lý tag mutable

**Mục tiêu:** phân biệt **image yêu cầu** trong PodSpec và **image thực** được status report, bao gồm init/sidecar. Không kéo image mới, không truy vấn registry production và không đổi Pod.

### 19.1. In spec image của mọi loại container

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  . as $p
  | (
      (($p.spec.containers // [])
        | map(. + {"_kind":"regular"}))
      + (($p.spec.initContainers // [])
        | map(. + {"_kind":"init"}))
      + (($p.spec.ephemeralContainers // [])
        | map(. + {"_kind":"ephemeral"}))
    )[]
  | [._kind, .name, .image] | @tsv
'
```

So với lab A, nơi in `status...imageID`. Một container có `spec.image=registry/app:stable` nhưng `status.imageID` chứa resolved digest; đó không phải bằng chứng bất thường tự thân. Phải kiểm release record.

### 19.2. Trích digest một cách bảo thủ

Phép trích dưới đây **chỉ nhận digest có dạng `@sha256:64-hex`** khi hiện diện trong `imageID`. Các format còn lại được giữ nguyên là UNKNOWN; không tự “sửa” Docker/containerd IDs thành image manifest digest.

```bash
kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  (.status.containerStatuses // [])[]
  | . as $s
  | (
      try (.imageID | capture("@(?<digest>sha256:[0-9a-fA-F]{64})").digest)
      catch "UNKNOWN"
    ) as $digest
  | [
      $s.name,
      ($s.imageID // "NO_IMAGE_ID"),
      $digest
    ] | @tsv
'
```

**Giới hạn:** một số runtime imageID không có `@sha256` hoặc trả digest **image config** thay vì manifest/index; kết quả trích được vẫn phải ghi `digestType=UNKNOWN` trừ khi có OCI/CRI evidence. `try/catch` chỉ tránh lỗi parse; không phải xác thực signature.

### 19.3. Bảng đối chiếu artifact

| Giá trị | Nguồn | Cách sử dụng |
|---|---|---|
| `spec.image` | PodSpec | Deployment intent, tag/digest reference |
| `status.imageID` | Pod status | Runtime image identity raw |
| Release digest | CI/CD artifact record | Digest đã được approve trước deploy |
| OCI index → manifest | Registry manifest metadata | Giải thích khác biệt multi-arch nếu có |
| Signature/provenance verdict | Trusted release/admission system | Chứng minh signer/trust policy theo thời điểm |
| Scanner/SBOM | CI/scanner database | Xác định components/CVEs theo artifact |
| Container ID | CRI/status/sensor | Đúng container instance tại event |

**Không dùng raw field imageID làm proof signer hợp lệ.** Nếu image bị pull theo digest đã duyệt nhưng runtime report một ID format khác, cần kiểm registry mapping và platform architecture trước khi đóng finding.

## 20. Thực hành D — Phân biệt Kubernetes Events và runtime security alerts

**Mục tiêu:** dùng API read-only tìm Kubernetes Events liên quan tới **đúng Pod UID**, không gom events dựa vào tên. Bài thực hành không truy cập host security sensor.

### 20.1. Query Kubernetes Events

```bash
ns="runtime-lab"

kubectl -n "$ns" get events -o json |
jq -r '
  .items[]
  | [
      (.metadata.namespace // "-"),
      (.involvedObject.kind // .regarding.kind // "-"),
      (.involvedObject.name // .regarding.name // "-"),
      (.involvedObject.uid // .regarding.uid // "UNKNOWN_UID"),
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // .metadata.creationTimestamp // "-")
    ] | @tsv
'
```

Lệnh xử lý phổ biến cả field của core/v1 Event và events.k8s.io/v1 khi có; `kubectl get events` thường trả dạng API mà server/kubectl đang chọn. Không bảo đảm mọi phiên bản Event chứa đầy đủ những field này; dùng output source-specific nếu cần.

### 20.2. Lọc theo UID cụ thể

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

pod_uid="$(kubectl -n "$ns" get pod "$pod" -o jsonpath='{.metadata.uid}')"

kubectl -n "$ns" get events -o json |
jq -r --arg uid "$pod_uid" '
  .items[]
  | select((.involvedObject.uid // .regarding.uid // "") == $uid)
  | [
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // "-")
    ] | @tsv
'
```

Đây là lệnh chỉ đọc; Pod có thể không còn hoặc Events đã hết TTL. Không lấy việc **không có output** làm bằng chứng Pod không từng restart, không có security event hay chưa từng bị tạo/xóa. Tìm historical log/CRI/container status snapshots nếu cần.

### 20.3. Điều có thể kết luận

- `FailedScheduling` hoặc `FailedMount` giúp giải thích Pod không khởi chạy theo release intent.
- `BackOff` cho thấy restart/startup issue; cần logs/sensor cụ thể để xét nguyên nhân.
- `Pulled`/`Pulling` cho biết image lifecycle event; **không xác nhận image đã ký hoặc không bị CVE**.
- Event `regarding.uid=PodUID` là join mạnh hơn Event chỉ gắn name.
- Event Kubernetes và runtime sensor có **hai nguồn dữ liệu khác nhau**; không đổi tên “Warning” thành “security compromise” một cách máy móc.

## 21. Thực hành E — Offline join event với snapshot theo container ID và thời gian

**Mục tiêu:** tự thực hiện một phép join **chỉ trên JSON giả lập**, chứng minh không được gán event từ container cũ vào Pod mới, hoặc gán image mới cho event trước restart.

**Điều kiện:** `jq` trên máy lab cá nhân. Chỉ tạo hai file JSON **trong thư mục thực hành của chính người học**, không ghi vào Kubernetes hay repository module. Các trường `start/end/t` là **tick thời gian giả** cùng hệ quy chiếu; không phải Unix epoch.

### 21.1. File `snapshots.json`

```json
[
  {
    "cluster": "lab-a",
    "containerId": "CID-001",
    "podUid": "POD-OLD",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-OLD",
    "start": 100,
    "end": 199,
    "ownerUid": "DEPLOYMENT-1"
  },
  {
    "cluster": "lab-a",
    "containerId": "CID-002",
    "podUid": "POD-OLD",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-OLD",
    "start": 200,
    "end": 299,
    "ownerUid": "DEPLOYMENT-1"
  },
  {
    "cluster": "lab-a",
    "containerId": "CID-003",
    "podUid": "POD-NEW",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-NEW",
    "start": 300,
    "end": 399,
    "ownerUid": "DEPLOYMENT-2"
  },
  {
    "cluster": "lab-b",
    "containerId": "CID-001",
    "podUid": "POD-OTHER-CLUSTER",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-OTHER",
    "start": 100,
    "end": 399,
    "ownerUid": "DEPLOYMENT-B"
  }
]
```

Chuỗi `DIGEST-OLD` là **placeholder mang tính khái niệm**, không phải digest sha256 hợp lệ; ví dụ chỉ dạy join logic, không dạy OCI digest verification.

### 21.2. File `events.json`

```json
[
  {
    "eventId": "EVT-01",
    "cluster": "lab-a",
    "containerId": "CID-001",
    "t": 150,
    "type": "process_start"
  },
  {
    "eventId": "EVT-02",
    "cluster": "lab-a",
    "containerId": "CID-002",
    "t": 225,
    "type": "process_start"
  },
  {
    "eventId": "EVT-03",
    "cluster": "lab-a",
    "containerId": "CID-003",
    "t": 325,
    "type": "process_start"
  },
  {
    "eventId": "EVT-04",
    "cluster": "lab-a",
    "containerId": "CID-UNKNOWN",
    "t": 230,
    "type": "process_start"
  },
  {
    "eventId": "EVT-05",
    "cluster": "lab-b",
    "containerId": "CID-001",
    "t": 150,
    "type": "process_start"
  }
]
```

### 21.3. Phép join bảo thủ với jq

```bash
# Chạy trong thư mục lab cá nhân chứa events.json và snapshots.json.
jq -n \
  --slurpfile events events.json \
  --slurpfile snapshots snapshots.json '
  $events[0][] as $e
  | [
      $snapshots[0][]
      | select(
          .cluster == $e.cluster
          and .containerId == $e.containerId
          and .start <= $e.t
          and .end >= $e.t
        )
    ] as $matches
  | {
      eventId: $e.eventId,
      matchCount: ($matches | length),
      podUid: (
        if ($matches | length) == 1
        then $matches[0].podUid
        else "UNKNOWN_OR_AMBIGUOUS"
        end
      ),
      imageId: (
        if ($matches | length) == 1
        then $matches[0].imageId
        else "UNKNOWN"
        end
      )
    }
'
```

**Kỳ vọng:**

| Event | Match | Pod UID | Image |
|---|---:|---|---|
| EVT-01 | 1 | POD-OLD | DIGEST-OLD |
| EVT-02 | 1 | POD-OLD | DIGEST-OLD |
| EVT-03 | 1 | POD-NEW | DIGEST-NEW |
| EVT-04 | 0 | UNKNOWN_OR_AMBIGUOUS | UNKNOWN |
| EVT-05 | 1 | POD-OTHER-CLUSTER | DIGEST-OTHER |

Phép join cố ý dùng **cluster + containerId + time window**, không dùng Pod name. Nếu bỏ điều kiện cluster, `EVT-01` và `EVT-05` có thể match bản ghi ở cluster khác. Nếu bỏ time window và containerId, tên `web-0` có thể gán nhầm image mới.

### 21.4. Bài mở rộng

- Thêm một snapshot có cùng CID/cluster/time để tạo **matchCount=2**; kết quả phải **UNKNOWN_OR_AMBIGUOUS**, không chọn hàng đầu tiên.
- Đổi `event.t` sang 401 (sau mọi lifetime) → matchCount=0.
- Thêm trường `sourceConfidence`/`snapshotObservedAt` và phân loại stale.
- Mô phỏng event đến SIEM muộn nhưng `t` vẫn đúng; kết quả phải dựa vào event time, không phải thời điểm analyst chạy `kubectl`.
- Thêm input event từ sidecar với container ID khác; image phải trỏ sidecar, không phải app.

**PASS:** 5 kết quả kỳ vọng chính xác; ca không match/trùng match không bị tự điền Pod/image.

## 22. Thực hành F — Tìm owner trực tiếp và phát hiện metadata thiếu

**Mục tiêu:** viết một báo cáo chỉ đọc cho **tất cả Pods trong namespace lab**, dùng Pod UID và ownerReferences làm chìa khóa triage. Không tìm trên mọi namespace khi không có quyền.

### 22.1. In các Pod không có controller owner

```bash
ns="runtime-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[]
  | select(
      ([.metadata.ownerReferences[]? | select(.controller == true)]
       | length) == 0
    )
  | [.metadata.name, .metadata.uid, "NO_CONTROLLER_OWNER"] | @tsv
'
```

Kết quả không đồng nghĩa Pod “mồ côi tấn công”. Có Pod chủ ý tạo trực tiếp. Cần kiểm service catalog/namespace owner và API audit về người tạo (nếu được bật).

### 22.2. In Pod với ownerRef dạng UID

```bash
kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | ($p.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [
      $p.metadata.name,
      $p.metadata.uid,
      .kind,
      .name,
      .uid
    ] | @tsv
'
```

Đây mới là **controller trực tiếp**; để tìm top-level Deployment/CronJob cần thêm bước `kubectl get rs/job` hoặc historical graph như mục 18.

### 22.3. Khi service catalog chưa có

Dùng bảng:

| Trường | Giá trị |
|---|---|
| Cluster/namespace/Pod UID | Từ Kubernetes |
| Direct owner kind/name/UID | Từ ownerReferences |
| Top-level controller | Qua owner chain hoặc UNKNOWN |
| Labels team/app | Chỉ là gợi ý nếu không enforced |
| Namespace owner | Platform registry hoặc UNKNOWN |
| Technical team | Trusted catalog hoặc UNKNOWN |
| On-call | Verified on-call registry hoặc SOC/Platform fallback |
| Missing evidence | Danh sách rõ |
| Confidence | HIGH/MEDIUM/LOW/UNKNOWN |

**PASS:** không xuất email/nhóm dự đoán từ image name nếu không có catalog xác thực; giữ được ownerRef UID để nối lại khi nguồn metadata xuất hiện.

## 23. Thực hành G — Phân loại đúng nguồn sự kiện và độ chắc chắn

**Mục tiêu:** dùng các ca giả lập để luyện triage, tránh nhầm “cùng Pod name” thành “cùng event owner”, và tránh coi log absence là an toàn.

| Case | Dữ kiện | Kết luận đúng |
|---|---|---|
| A | Falco-like event có full CID, cache có Pod UID, imageID | Có thể gán Pod/container với confidence cao nếu time window khớp |
| B | Event chỉ có Pod name và team label | Owner attribution chưa xác minh |
| C | Pod đã xóa, historical snapshot có CID/UID/imageID | Dùng historical mapping, không lấy live Pod |
| D | ImageID status không giống release index digest | Kiểm OCI multi-arch mapping, chưa kết luận compromise |
| E | Host eBPF thiếu app syscall khi Pod dùng gVisor | Visibility gap có thể do sandbox, cần runtime-native evidence |
| F | Kubernetes Audit có `pods/exec` nhưng không ghi shell commands | Không tự suy exact command executed |
| G | Kubernetes Event `BackOff` không có runtime alert | Có restart/startup issue, chưa có security finding |
| H | Sidecar image digest B gây event, app image digest A sạch | Gán finding B, không gộp vào A |
| I | Service catalog xác nhận Team A, label nói Team B | Ownership conflict; route SOC/Platform để xác minh |
| J | Sensor chỉ có short CID trên hai nodes | Không match nếu chưa có full ID/node/time evidence |
| K | Một CronJob có nhiều Job runs, cùng tên batch gần giống | Join Pod→Job UID→CronJob UID, phân biệt run |
| L | Alert nghiêm trọng không tìm Pod metadata | Giữ alert và route SOC, không suppress |

### 23.1. Mẫu báo cáo mini

```text
Case ID: H
Event source: runtime sensor
Observed process/action: unexpected shell in sidecar
Container attribution: full CID + matching Pod UID + event time
Container name: proxy-sidecar
Runtime imageID: digest B (raw evidence ref)
App imageID: digest A (not the observed container)
Controller: Deployment UID (via ReplicaSet owner UID)
Service owner: trusted catalog record (as-of event time)
Decision: INVESTIGATE SIDECAR B
Confidence: HIGH attribution, UNKNOWN intent
Next steps: check sidecar release provenance, Pod securityContext, audit, approved maintenance
```

**PASS:** mỗi case có *observed fact*, *inference*, *evidence gap* và *next action*; không trộn sự kiện thành kết luận đã compromise.

## 24. Thực hành H — Kiểm nguyên tắc “same Pod name, different UID” offline

**Mục tiêu:** củng cố một lỗi correlation gây sai nghiêm trọng trong môi trường StatefulSet/Job và Pod recreation.

### 24.1. Dữ liệu minh họa

```text
Record 1: cluster=lab-a, namespace=payments, name=cache-0,
          uid=U-001, created=09:00, deleted=09:05,
          imageID=DIGEST-OLD
Record 2: cluster=lab-a, namespace=payments, name=cache-0,
          uid=U-002, created=09:06, deleted=09:30,
          imageID=DIGEST-NEW
Event A:  eventTime=09:03, podName=cache-0, podUid=U-001
Event B:  eventTime=09:12, podName=cache-0, podUid=U-002
Event C:  eventTime=09:04, podName=cache-0, podUid=UNKNOWN
```

### 24.2. Bài tập suy luận

- Event A liên kết **U-001** và DIGEST-OLD.
- Event B liên kết **U-002** và DIGEST-NEW.
- Event C có thể có **ứng viên U-001** dựa trên time window nếu metadata đáng tin, nhưng nếu nguồn đồng hồ không xác minh, kết luận chỉ là **candidate, chưa phải verified**.
- Nếu nhiều cluster có cùng name/time, phải thêm cluster identity.
- Không ghi “StatefulSet cache-0 là một Pod bất biến” vì ordinal/name tồn tại qua Pod replacement.

### 24.3. Tình huống nâng cao

Giả sử ownerReferences của U-001 trỏ StatefulSet UID S1, sau đó StatefulSet cũng bị xóa/recreate thành UID S2 cùng tên. Nếu analyst chỉ lấy StatefulSet live theo name, có thể gán event cũ vào owner/release mới. Cần historical owner graph và catalog mapping theo thời điểm.

**PASS:** hiểu “name”, “UID” và “controller UID” có lifetime khác nhau; chỉ dùng name để hiển thị khi cần.

## 25. Diễn tập sự cố A — Shell bất thường trong sidecar của Deployment

### 25.1. Bối cảnh giả định

Service `payments-api` chạy trong Kubernetes. Pod có container ứng dụng `api` và sidecar `proxy`, hai image khác nhau. Lúc 09:14 UTC, Falco-like sensor sinh một event `unexpected process start` với full container ID trỏ tới `proxy`. CI release record cho image `api` có signature PASS, nhưng inventory chưa ghi signer verdict của image `proxy`. SOC ban đầu định đóng alert vì “image ứng dụng đã ký”.

**Vấn đề:** kiểm image app chính không đủ để kết luận về event ở sidecar. Process shell có thể hợp lệ (debug/maintenance) hoặc bất thường; phải xác định đúng container và hành vi theo bối cảnh.

### 25.2. Chuỗi xác minh

| Bước | Cần chứng minh | Nguồn |
|---|---|---|
| 1 | Raw event có eventID, time, rule, host sensor và full CID? | Sensor raw log |
| 2 | CID thuộc Pod UID nào và container name nào lúc 09:14? | Historical CRI/K8s mapping |
| 3 | Container `proxy` đang/chạy imageID nào? | `init/regular containerStatuses` snapshot |
| 4 | Controller path là Pod → ReplicaSet → Deployment UID nào? | Owner graph lịch sử |
| 5 | Release nào bổ sung sidecar/proxy image? | GitOps/Helm values/CI |
| 6 | Image `proxy` được ký/scan/approve chưa? | Signer/registry/SBOM |
| 7 | Có Kubernetes Audit `pods/exec` hoặc debug events gần lúc đó? | K8s Audit, RBAC context |
| 8 | Proxy có quyền Linux/volume/IAM/network nào? | PodSpec snapshot, cloud roles |
| 9 | On-call proxy/Platform/App ai chịu trách nhiệm? | Managed service catalog |
| 10 | Có dấu process/file/network tiếp nối nghiêm trọng? | Runtime/CNI/app logs |

### 25.3. Quyết định theo bằng chứng

- Nếu full CID/Pod UID match và chỉ image `proxy` có process bất thường, **finding phải gắn digest proxy**, không digest app.
- Nếu `pods/exec` request từ nhân sự được ủy quyền và có change ticket khớp, có thể là false positive/authorized action; vẫn phải kiểm command/time/identity và chính sách debug.
- Nếu không có Audit `pods/exec`, không tự kết luận attacker đã bypass Kubernetes API: process có thể do ứng dụng/entrypoint/sidecar khởi chạy; audit có thể thiếu do retention hoặc ingestion.
- Nếu proxy mount runtime socket hoặc privileged, tăng impact assessment và phối hợp Platform/Security; **không tự kết luận host compromise**.
- Nếu owner chỉ từ label có thể tự sửa, route SOC/Platform trước khi chia sẻ evidence nhạy cảm.

### 25.4. Runbook xử lý

1. Tạo incident/ticket ID, giữ raw alert, full CID, Pod UID, imageID, node, sensor source, timestamp.
2. Ghi trạng thái Pod/controller/service trước khi rollout/xóa; xác định retention và khả năng bảo tồn chứng cứ.
3. Nếu threat đang hoạt động và severity cao, incident commander cân nhắc network isolation/revoke credentials/rollout theo quy trình; tránh cleanup trước khi lấy evidence thiết yếu nếu tình huống cho phép.
4. Kiểm signer/SBOM/vulnerability của **proxy image**, review changes sidecar injection và Helm values.
5. Đối chiếu identity của người gọi exec/debug với Kubernetes Audit, IAM và on-call change.
6. Xác định owner của sidecar (có thể là Platform vendor agent), đồng thời thông báo service owner có rủi ro dữ liệu.
7. Fix image/config/privileges, canary và readback imageID trên Pod mới; không chỉ cập nhật tag.
8. Kiểm lại rule/alert routing, detection gaps và incident timeline trong postmortem.

**Kết quả bài tập:** viết một câu phân biệt *observed behavior*, *artifact identity*, *possible causes*, *owner*, *missing evidence* mà không tuyên bố chắc chắn “đã bị tấn công” khi chưa có dữ kiện.

## 26. Diễn tập sự cố B — CVE mới và Job đã hoàn thành

### 26.1. Bối cảnh giả định

Một CVE nghiêm trọng được công bố trong thư viện nén của image `monthly-export:stable`. CI phát hiện digest `D-OLD` có thành phần bị ảnh hưởng; tag `stable` hiện đã trỏ sang `D-NEW` được vá. Một CronJob `monthly-export` chạy tuần trước đã tạo Job `monthly-export-abc` rồi Pod ngắn hạn; Job/Pod bị xóa theo TTL trước lúc Security tìm kiếm.

Nhóm chỉ chạy `kubectl get pods -A | grep monthly-export` và thấy **không có Pod** nên đề xuất đóng finding.

**Điểm sai:** trạng thái “không có Pod hiện tại” không chứng minh digest D-OLD chưa từng chạy, chưa xử lý dữ liệu nhạy cảm hoặc không có hậu quả còn tồn tại.

### 26.2. Chuỗi điều tra đúng

1. Từ SBOM/scanner, xác nhận digest D-OLD và phạm vi lỗ hổng; kiểm digest type (index vs manifest).
2. Truy registry/CI release archive và snapshot historical imageID → container ID → Pod UID ở thời điểm CronJob chạy.
3. Theo historical owner graph: Pod UID → Job UID → CronJob UID; phân biệt một Job tạo thủ công nếu có.
4. Liên kết batch execution ID, output objects, storage/DB changes và runtime IAM theo thời gian.
5. Xác định workload có thực sự invoke vulnerable code path không; không lấy “package present” làm bằng chứng exploit đã xảy ra.
6. App/Data owner đánh giá hậu quả có thể còn tồn tại (file đã tạo, dữ liệu đã xuất) dù Pod đã xóa.
7. Rebuild ký image/đổi **digest pin** trong CronJob template, kiểm lần chạy kế tiếp, không chỉ cập nhật tag mutable.
8. SRE/Security kiểm scheduled execution, retry/idempotency, imageID của Pod mới và xoá stale references.
9. Nếu cần thông báo/incident, dựa trên impact evidence và change history, không khẳng định data exfil khi chưa có.
10. Giữ record rằng historical Pod có thể không còn khôi phục trực tiếp được nếu hệ thống chưa thu lifecycle snapshots; đánh dấu giới hạn forensic.

### 26.3. Cách phân công

| Control/finding | Primary owner | Vai trò khác |
|---|---|---|
| Image dependency CVE | App/Release | Security/scanner |
| CronJob chart/release digest | Batch team | SRE |
| Historical Pod/container mapping | Platform/Telemetry | SOC |
| Dữ liệu xuất ra và RPO/RTO | Data owner | App |
| Vulnerability exploit assessment | Security/IR | App |
| Job/Pod evidence retention | Platform/SRE | Security compliance |

**Bài học:** image tag hiện tại, Pod list hiện tại và business owner hiện tại là **ba dữ liệu có thể thay đổi**. Historical correlation phải giữ digest, Pod/controller UIDs và ownership as-of time.

## 27. Diễn tập sự cố C — Metadata pipeline mất quan sát lúc cluster nâng cấp

### 27.1. Tín hiệu

- Runtime sensor vẫn báo nhiều event trên node, nhưng tỷ lệ enrich Pod UID giảm từ baseline xuống thấp.
- Container IDs trong events bị rút thành short ID, trong khi CRI mappings lưu full IDs.
- Kubernetes informer bị reconnect/relist liên tục; cache thiếu Pod đã hoàn thành nhanh.
- Một số alerts bị gán Team “unknown” và hệ thống định suppress vì “noise”.

Đây có thể là **sự cố bảo mật của nền tảng giám sát**, không chỉ vấn đề mỹ thuật của dashboard: SOC có thể không xác định đúng workload khi xử lý incident.

### 27.2. Triaging không mở quyền host quá mức

| Kiểm tra | Câu hỏi |
|---|---|
| Sensor version/format | Có đổi schema/containerID prefix sau upgrade? |
| CRI/kubelet status | Có đổi runtime hoặc format container IDs không? |
| Pod metadata cache | Watch/relist/RBAC/field selectors có vấn đề? |
| Namespace scope | Agent đã bị thay ServiceAccount hoặc RoleBinding chưa? |
| Time synchronization | Event time và metadata observed time có lệch? |
| Agent health | Dropped events, buffer pressure, memory/CPU saturation? |
| Sandbox runtime | Event host gắn VMM/helper thay app? |
| Controller graph | OwnerRefs vẫn có nhưng cache ReplicaSet/Job bị thiếu? |
| On-call mapping | Catalog credentials/sync/expiry có lỗi không? |
| Data privacy | Log source đã bị redact quá mức làm mất join key? |

### 27.3. Runbook

1. Gắn incident/platform ticket với thời điểm, số event không enrich và các cluster/node/runtimes ảnh hưởng.
2. Giữ **raw events**; không lọc bỏ chỉ vì thiếu Pod metadata.
3. Route critical alerts sang SOC/platform fallback ngay, kể cả khi owner unknown.
4. Khôi phục adapter/schema cache/watch/RBAC với quyền tối thiểu; không cấp `cluster-admin` vô thời hạn.
5. Replay historical snapshots và events khi pipeline sửa xong; ghi rõ dữ liệu không thể khôi phục do gaps.
6. Dùng positive/negative test cases và số đo false join rate trước khi tuyên bố phục hồi.
7. Kiểm các alerts bị trì hoãn, severity cao, và whether containment decisions bị ảnh hưởng.
8. Cập nhật contract version giữa sensor/CRI/K8s, SLO, rollback và release gates.

**PASS:** pipeline có thể nói “độ phủ metadata đã phục hồi ở runtime X, cluster Y, window Z” với evidence, không nói “mọi sự kiện đã được bảo vệ” khi một số khoảng lịch sử đã mất.

## 28. Kế hoạch triển khai giám sát và correlation vào CI/CD

### 28.1. Kiểm ngay từ lúc build/release

- Build tạo image digest có provenance, SBOM và scanner results; lưu release ID/commit/signer.
- Registry IAM bảo vệ digest và audit push/retag/delete; không cấp write role cho ứng dụng runtime.
- CI render Pod template, liệt kê **mọi container** và image reference/digest.
- GitOps/deployment record gắn service ID, environment, controller identity và on-call route qua catalog đáng tin.
- Admission policy/PSA/công cụ phù hợp xác minh phần có thể kiểm trước deploy; không giả định admission đã đánh giá runtime behavior.
- Controller rollout và imageID readback cung cấp evidence **runtime truth**.
- Telemetry pipeline kiểm sensor↔K8s metadata compatibility bằng test workload không đặc quyền.
- Có negative test: Pod recreated, short CID, Job gone, OCI index/manifest digest khác và owner label không tin cậy.
- CI gate của dashboard/enrichment không nên làm lộ service catalog private data hoặc Kubernetes secrets.

### 28.2. Post-release validation

| Stage | Bằng chứng |
|---|---|
| Release approved | Git SHA, image digest/type, signer/SBOM verdict |
| Pod created | Pod UID, node, controller ownerReferences, container image refs |
| Container started | Full runtime container IDs + raw imageIDs + start times |
| Runtime event test | Event ID/time, sensor/source, exact container mapping |
| Owner resolution | Service catalog ID, team/on-call, source + as-of time |
| Severity/context | SecurityContext, identity, data classification, network exposure |
| Alert delivery | SIEM/ticket with raw evidence reference and correlation confidence |
| Retry/dedup | No double incident for duplicated raw event, no false join |
| Teardown | Deleted Pod still resolvable in historical event cache |
| Upgrades | K8s/CRI/sensor schema compatibility tests and metrics |

**Đừng bỏ qua startup/restart lifecycle:** một controller có thể tạo nhiều container instances trong thời gian ngắn. Chỉ kiểm một Pod Running vào cuối rollout chưa chứng minh toàn bộ mapping.

### 28.3. Acceptance metrics theo sản phẩm

Ví dụ policy nội bộ (không phải chuẩn chung):

```text
Runtime event enrichment:
  critical_alert_without_owner: must route to SOC within defined SLO
  verified_pod_uid_coverage: monitor by cluster/runtime/sensor
  imageid_digest_type_resolution: measured separately from CID matching
  false_join_rate: must not exceed approved threshold
  historical_event_replay: must support deleted/short-lived Pods
  oncall_mapping: trusted service catalog, fallback if missing
  sensor_drop_rate: alert on elevated loss
  evidence_retention: defined by security/privacy policy
```

Không công bố ngưỡng giả như “99.99%” khi chưa đo thực tế. Security/SRE/SOC cùng phê duyệt SLO, retention và hướng giải quyết UNKNOWN.

## 29. Checklist production: liên kết runtime event với Pod, digest và owner

### 29.1. Nguồn sự kiện và định danh

- [ ] Phân biệt raw runtime security event, Kubernetes Audit và Kubernetes Events.
- [ ] Có event ID, eventTime UTC, ingestTime, sensor source/version, rule ID và severity.
- [ ] Cluster identity ổn định, không chỉ display name; namespace và node được ghi đúng.
- [ ] Có Pod UID khi nguồn cho phép, không join mặc định chỉ bằng Pod name.
- [ ] Runtime container ID full và CRI prefix được giữ nguyên khi có.
- [ ] Có mapping containerID → Pod UID + container name + node + lifetime.
- [ ] Restart tạo container ID mới được lưu vào lịch sử, không overwrite chỉ vì cùng container name.
- [ ] Init/restartable sidecar/regular/ephemeral container được phân biệt.
- [ ] Cảm biến ở host/guest/sandbox có bảng coverage thực và time sync.
- [ ] Missing metadata được xử lý theo trạng thái PARTIAL/AMBIGUOUS/CONFLICT, không tự sửa bằng guess.

### 29.2. Workload ownership

- [ ] Pod ownerReferences được đọc đúng `controller: true` và UID.
- [ ] Có đường Pod → ReplicaSet → Deployment khi phù hợp.
- [ ] Có đường Pod → Job → CronJob khi có; Job tạo trực tiếp được xử lý riêng.
- [ ] StatefulSet/DaemonSet/Operator/CRD/Pod trực tiếp có owner resolution fallback.
- [ ] Controller UID được xác minh, không chỉ tên có thể tái sử dụng.
- [ ] Service catalog/managed source có owner, on-call và lịch sử thay đổi.
- [ ] Nhãn tự khai không trở thành nguồn xác thực duy nhất cho containment/IR.
- [ ] Mapping team theo as-of eventTime và current owner được tách khi cần.
- [ ] System agents/DaemonSets route Platform owner, không mặc định App owner.
- [ ] Không có owner → route SOC/Platform fallback; không suppress critical events.

### 29.3. Artifact và release provenance

- [ ] Declared image reference, status image và raw imageID được lưu riêng.
- [ ] Có imageID cho **đúng** container gây event, không dùng app image cho sidecar.
- [ ] Phân biệt OCI index, platform manifest và image config digest.
- [ ] Digest normalization không loại bỏ raw value hoặc gán sai digest type.
- [ ] Release record gắn CI commit/build/signing/SBOM/scanner evidence.
- [ ] Có thể tìm historical Pods/Jobs chạy digest bị CVE ngay cả khi Pod đã xóa.
- [ ] Mutable tags không được dùng làm identity artifact của event quá khứ.
- [ ] Registry/CI image signing và K8s admission/runtime readback được kiểm riêng.
- [ ] Khi release imageID không khớp, đã xem multi-platform mapping trước khi kết luận compromise.
- [ ] Rollout/redeploy được xác nhận bằng imageID mới, không chỉ cập nhật Git.

### 29.4. Chất lượng pipeline và xử lý sự cố

- [ ] Có K8s watch/informer + historical lifecycle snapshots, xử lý delete/relist/gaps.
- [ ] Events đến muộn vẫn có thể join bằng event time, không chỉ ingestion time.
- [ ] Có dedup theo full identity và time, giữ first/last/count/raw refs.
- [ ] Monitor event drops, enrichment lag, cache TTL, false join rate và owner latency.
- [ ] Có fallback khi K8s API, registry, catalog hoặc sensor integration unavailable.
- [ ] Critical alerts thiếu owner vẫn được triage bằng SOC/Platform route.
- [ ] Raw events/evidence có retention, access control, tamper-evidence và redaction đúng.
- [ ] Kubernetes Audit policy không thu thừa Secret/token payload.
- [ ] Agent có RBAC/CRI permissions tối thiểu, không mount runtime socket tùy tiện.
- [ ] Có post-upgrade test cho CRI IDs, metadata keys và sandbox telemetry.
- [ ] Có runbook containment/rollback, evidence preservation và incident commander approval.
- [ ] Các findings được đóng bằng PASS/FAIL/UNKNOWN/EXCEPTION theo bằng chứng, không bằng nhãn chung chung.

## 30. Các hiểu lầm phổ biến

**“Tên Pod là khóa định danh bất biến.”** Sai. Pod có UID riêng; tên có thể được tái sử dụng hoặc gần giống.

**“Container ID sẽ giữ nguyên khi container restart.”** Không. Container instance mới thường có ID mới; Pod UID có thể vẫn giữ.

**“Mỗi Pod có đúng một image digest.”** Sai. Có thể nhiều regular, init, sidecar và ephemeral containers với images khác nhau.

**“Tag stable/latest cho biết image nào chạy lúc event.”** Không. Tag có thể đã đổi; cần historical imageID.

**“Bất kỳ sha256 trong imageID cũng là OCI image index digest.”** Không. Có thể là manifest/config/runtime ID, phải xác minh format/type.

**“ImageID chứng minh image đã ký.”** Không. Signature/provenance verification là nguồn độc lập.

**“Deployment name đủ để biết chính xác owner.”** Không. Cần controller UID, ownerReferences và service catalog.

**“Pod thuộc ReplicaSet, vậy ReplicaSet chính là team chịu trách nhiệm.”** Không. OwnerReferences mô tả Kubernetes object lifecycle, không phải on-call.

**“Label team do Pod khai báo luôn là sự thật.”** Không nếu không có admission/RBAC governance.

**“Pod không còn trên API thì security event liên quan vô nghĩa.”** Sai. Historical logs/snapshots và tác động dữ liệu có thể còn.

**“Job không chạy nữa thì CVE không cần điều tra.”** Sai. Job có thể đã xử lý/ghi dữ liệu, bằng chứng historical rất quan trọng.

**“Kubernetes Event Warning là bằng chứng tấn công.”** Không. Nó có thể phản ánh scheduling/restart; cần context.

**“Kubernetes Audit pods/exec cho biết toàn bộ lệnh shell đã thực hiện.”** Không. Audit chủ yếu ghi API request/outcome; runtime/terminal logs là lớp khác.

**“Falco/Tetragon/eBPF event luôn có đủ Pod UID/owner.”** Không. Tùy driver/runtime/integration/version; cần kiểm field coverage.

**“Host eBPF không thấy syscall tức process không thực hiện.”** Không, nhất là sandbox VM/user-space kernel hoặc sensor event drops.

**“Đếm match bằng Pod name đủ trên multi-cluster.”** Không. Cluster, Pod UID, container ID và time đều quan trọng.

**“Một matchCount=2 có thể chọn bản ghi đầu tiên.”** Không. Kết quả là AMBIGUOUS/CONFLICT trừ khi có evidence phân giải.

**“Tỷ lệ enrich thấp thì tắt alert cho đỡ nhiễu.”** Không. Đây có thể là blind spot nghiêm trọng; cần fallback SOC.

**“Ảnh ứng dụng đã ký thì sidecar vô can.”** Không. Event thuộc container nào phải tra imageID của container đó.

**“Cứ mount containerd socket RO để lấy imageID là an toàn.”** Sai. Unix socket có thể nhận API thay đổi khi client đủ quyền.

**“Severity và confidence là cùng một chỉ số.”** Không. Hành vi nguy hiểm có thể vẫn high severity dù owner attribution low confidence.

**“Dedupe bằng rule+Pod name là đủ.”** Không. Có thể gộp nhầm Pods khác UID hoặc container restarts.

**“Readback Pod hiện tại đủ điều tra mọi event cũ.”** Không. Need historical snapshots, time-aware mapping và retention.

## 31. Câu hỏi tự kiểm tra và đáp án

1. Vì sao `podName` không là khóa bền vững của security event?  
   **Vì** tên có thể được dùng lại sau Pod recreation; `podUid` định danh một lifetime cụ thể.
2. Container restart có tạo Pod UID mới không?  
   **Không nhất thiết.** Pod UID có thể giữ, nhưng runtime container ID thường đổi.
3. Tại sao phải có cluster identity trong khóa join?  
   **Vì** nhiều clusters có thể có namespace/Pod name tương tự và source IDs khác phạm vi.
4. Source nào lưu `ownerReferences` của Pod?  
   **Kubernetes API metadata**, không phải registry.
5. Đường đi từ Pod thuộc Deployment thường là gì?  
   **Pod → ReplicaSet → Deployment**.
6. Đường đi từ Pod CronJob thường là gì?  
   **Pod → Job → CronJob**.
7. Pod direct có nhất thiết là Pod “lạ” không?  
   **Không.** Có thể được tạo chủ ý; cần tìm owner bằng catalog/namespace policy.
8. OwnerReferences có luôn cho biết con người chịu trách nhiệm?  
   **Không.** Nó chỉ mô tả quan hệ Kubernetes API objects.
9. Có nên tin `team=security` trong Pod label chưa được bảo vệ không?  
   **Không.** Cần verified catalog/admission and RBAC.
10. Image reference và imageID khác nhau như thế nào?  
    **Reference là intent**, imageID là runtime-reported identity.
11. Mutable tag có cho biết digest của image chạy tuần trước không?  
    **Không.** Phải lưu historical imageID.
12. OCI index digest và manifest digest có thể khác khi multi-platform không?  
    **Có.** Runtime có thể dùng per-platform manifest thuộc index.
13. Chỉ có `sha256` đủ kết luận signed image không?  
    **Không.** Cần trust policy/signature provenance.
14. Trong Pod có hai containers, nên join imageID theo gì?  
    **Container ID/name + Pod UID + status list** của container gây event.
15. Ephemeral debug container được kê ở đâu?  
    **`spec.ephemeralContainers`** và runtime status **`ephemeralContainerStatuses`** khi có.
16. `pods/exec` API Audit có ghi tất cả shell commands không?  
    **Không.** Cần runtime/app/session logs nếu được phép.
17. Core Kubernetes Event dùng field nào liên hệ object?  
    **`involvedObject.uid`**; events.k8s.io có `regarding.uid`.
18. Event `BackOff` chứng minh attacker đang khai thác không?  
    **Không.** Nó nói về workload lifecycle, cần evidence khác.
19. Vì sao event time quan trọng hơn thời điểm analyst chạy lệnh?  
    **Vì** Pod/container/image/owner có thể đã đổi hoặc bị xóa.
20. Một event full CID match được hai snapshots cùng time, nên làm gì?  
    **Mark AMBIGUOUS/CONFLICT**, tìm thêm node/source evidence.
21. Nếu runtime event chỉ có short CID thì làm sao?  
    **Không ép match.** Thu full CID qua trusted lifecycle/CRI mapping hoặc giữ LOW_CONFIDENCE.
22. Khi sensor không thấy process của gVisor/Kata, suy gì?  
    **Có thể là visibility gap**, không kết luận process không tồn tại.
23. Vì sao phân biệt ownerAtEvent và currentOwner?  
    **Vì** service có thể đổi team theo thời gian; on-call xử lý hiện tại khác owner lịch sử.
24. Khi Pod bị xóa, lấy imageID từ đâu?  
    **Historical lifecycle snapshots/logs/CRI/release evidence** nếu đã được thu.
25. Falco-like event có rule priority Warning nghĩa compromise chắc chắn không?  
    **Không.** Cần detection context, confidence và triage.
26. Khi critical alert thiếu metadata nên suppress không?  
    **Không.** Route SOC/Platform fallback và xử lý enrichment gap.
27. Vì sao không mount container runtime socket vào app để enrich?  
    **Vì** socket có thể cấp quyền thao tác quản lý node/container.
28. Vì sao không thu Kubernetes Audit RequestResponse cho mọi Secret?  
    **Vì** có nguy cơ lưu payload nhạy cảm, tạo rủi ro bảo mật và tuân thủ.
29. Metric nào giúp phát hiện schema/CRI drift sau upgrade?  
    **Metadata enrichment success, false join rate, missing queue, sensor drops** theo runtime/version.
30. Khi nào nói một alert đã được liên kết đúng owner?  
    **Khi** Pod/container/time, controller UID, trusted service catalog/on-call source và confidence được xác minh.

## 32. Tài liệu tham khảo và bài tập kết thúc

Các nguồn sau giúp đối chiếu API, thuật ngữ và khả năng của **phiên bản Kubernetes/runtime/sensor đang triển khai**. Tài liệu không giả định mọi sensor có cùng tên field hoặc mọi cluster cung cấp host telemetry.

### 32.1. Kubernetes identities, lifecycle và audit

- [Kubernetes — Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) — Namespace, object names và UIDs.
- [Kubernetes — Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences` và garbage collection.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, container lifecycle, statuses.
- [Kubernetes — Workload Resources](https://kubernetes.io/docs/concepts/workloads/controllers/) — Deployment/ReplicaSet/StatefulSet/DaemonSet/Job/CronJob.
- [Kubernetes — Kubernetes API Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Audit policy, event stages và privacy.
- [Kubernetes — Event API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/) — Kubernetes Events fields.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Hạn chế permissions của telemetry agents.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Debug container metadata/permissions.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image IDs, digests và pull semantics.

### 32.2. Runtime sensors và telemetry

- [Falco Documentation](https://falco.org/docs/) — Runtime security rules/events, Kubernetes metadata và output fields theo version.
- [Falco Rules](https://falco.org/docs/concepts/rules/) — Rule engine, priorities và output format.
- [Tetragon Documentation](https://tetragon.io/docs/) — Process/runtime observability and Kubernetes enrichment.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — Resource attributes, containers/Kubernetes và log correlation.
- [Cilium Documentation](https://docs.cilium.io/en/stable/) — CNI/network visibility theo deployment.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet, CRI runtime và container lifecycle.
- [gVisor Documentation](https://gvisor.dev/docs/) — Syscall interception và runtime visibility boundaries.
- [Kata Containers](https://katacontainers.io/) — Guest/VM-backed isolation và observability boundaries.

### 32.3. Artifact, provenance và bảo mật

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image index/manifest/config digests.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Signature và attestation verification.
- [SLSA Framework](https://slsa.dev/) — Build provenance và supply-chain controls.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Multi-layer security posture.

### 32.4. Bài tập kết thúc theo đúng quy trình DevSecOps

Chọn **một Pod giả lập** (hoặc Pod namespace lab được phép) và xây hồ sơ triage:

```text
Event ID / eventTime UTC / ingestTime: ...
Raw event source, sensor version, rule ID: ...
Cluster identity / namespace / Pod UID: ...
Node / full containerID / container name: ...
Historical start/stop window: ...
Spec image / raw runtime imageID / digest type: ...
CI release digest / OCI index membership / signer/SBOM: ...
Direct ownerRef kind/name/UID: ...
Top-level controller kind/name/UID: ...
Managed service catalog ID / owner at event: ...
Current owner / verified on-call route: ...
Observed behavior vs inferred cause: ...
Enrichment confidence/status and missing fields: ...
Security risk and data/privilege exposure: ...
Evidence references / redaction and retention: ...
Next authorized action / incident route: ...
Decision: PASS / FAIL / UNKNOWN / EXCEPTION
```

**Tiêu chí đạt:** chứng minh được *sự kiện gắn với container instance nào*, *Pod UID nào*, *image digest nào được runtime báo* và *owner nào đã xác minh*. Đồng thời phải giải thích rành mạch khi nào **không được join** vì thiếu UID, digest type chưa rõ, owner label không đáng tin hoặc metadata đã stale.

**Ghi nhớ:** “Runtime monitoring tốt” không chỉ là thấy một process lạ. Một hệ thống DevSecOps có thể ứng phó cần **event time + container ID + Pod UID + imageID/digest + controller owner graph + nguồn owner đáng tin + confidence**. Khi Pod bị xóa, image tag thay đổi hoặc telemetry bị mất, **giữ lịch sử, lưu raw evidence, không đoán và có fallback on-call** chính là phần quyết định giá trị của giám sát runtime.
