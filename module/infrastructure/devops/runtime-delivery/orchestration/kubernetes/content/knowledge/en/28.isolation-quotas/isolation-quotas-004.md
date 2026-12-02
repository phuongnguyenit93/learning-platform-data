# Quan hệ quota với requests, limits và việc chấp nhận tạo workload

Một nhóm tạo Deployment ba replica trong namespace Kubernetes. Lệnh `kubectl apply` trả về thành công, nhưng chỉ hai Pod xuất hiện. ReplicaSet báo `FailedCreate` với thông điệp `exceeded quota`. Ở môi trường khác, Pod đã được API server tạo nhưng vẫn `Pending` do `Insufficient cpu`. Lại có trường hợp Pod chạy được rồi bị `OOMKilled`. Cả ba đều liên quan đến tài nguyên, nhưng xuất hiện ở **ba giai đoạn hoàn toàn khác nhau**.

Để vận hành Kubernetes an toàn, cần hiểu:

- **ResourceQuota** giới hạn **tổng tài nguyên khai báo hoặc số lượng đối tượng trong namespace**, thường được xét khi **API server chấp nhận tạo/cập nhật** đối tượng.
- **LimitRange** đặt default requests/limits và kiểm tra **giới hạn cho từng container, Pod hoặc PVC** theo cấu hình.
- **`resources.requests`** mô tả nhu cầu tài nguyên để **scheduler** quyết định placement; requests còn ảnh hưởng QoS/HPA và quota accounting.
- **`resources.limits`** là mức giới hạn được runtime/kernel và các cơ chế liên quan thực thi tùy loại tài nguyên; chúng **không đồng nghĩa scheduler bảo đảm có sẵn mức limit**.
- **Node allocatable, quotas, admission policy, scheduling constraints và runtime** là các ranh giới khác nhau. Vượt quota thường khiến API **từ chối tạo Pod**; thiếu node capacity khiến Pod đã tạo **Pending**; vượt memory limit có thể khiến container **OOMKilled**.

Bài thuộc chương **Cách ly và hạn mức**, trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Phạm vi module là hiểu điều phối Kubernetes từ Pod, Deployment, Service đến networking, storage, scheduling, RBAC, autoscaling; thực hành triển khai/cập nhật/giám sát/khắc phục sự cố theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**. Ở đây, trọng tâm là quan hệ giữa **hạn mức namespace, yêu cầu/giới hạn tài nguyên và quyết định API server có chấp nhận workload mới hay không**.

**Mục tiêu học tập:**

1. Phân biệt ResourceQuota, LimitRange, requests, limits, scheduler, kubelet và container runtime.
2. Hiểu trình tự API/admission → lưu đối tượng → controller tạo Pods → scheduling → startup/runtime.
3. Tính quota `hard`, `used`, tài nguyên còn lại, hiệu ứng của sidecar và init container.
4. Nhận biết quota resource như `requests.cpu`, `limits.memory`, `pods`, `count/deployments.apps`, `requests.storage` và `persistentvolumeclaims`.
5. Hiểu vì sao thiếu requests/limits có thể bị **ResourceQuota** từ chối và cách **LimitRange defaulting** giúp workload có cấu hình hợp lệ.
6. Phân biệt `403 Forbidden: exceeded quota`, `FailedCreate` và `FailedScheduling: Insufficient cpu`.
7. Biết vì sao Deployment hoặc HPA có thể cập nhật `spec.replicas` nhưng **không tạo đủ Pod**.
8. Hiểu QoS Guaranteed/Burstable/BestEffort, CPU throttling, memory OOM và ephemeral-storage eviction.
9. Đánh giá interactions với VPA, HPA, admission mutation, RuntimeClass overhead, StatefulSet/PVC và storage quota.
10. Thực hành quota trong **namespace riêng**, kiểm tra defaulting và hai yêu cầu vượt quota **bằng server-side dry-run**, không phá tài nguyên dùng chung.
11. Thiết kế checklist capacity, quota budget, observability và quy trình xin nâng hạn mức dựa trên số liệu.

> **Ý chính:** quota quản lý **quyền tiêu thụ ngân sách tài nguyên trong namespace lúc chấp nhận đối tượng**; scheduler quản lý **vị trí chạy theo requests**; runtime quản lý **việc tiêu thụ thực**. Một tầng đạt điều kiện không chứng minh hai tầng kia cũng đạt.

## 1. Đường đi của một workload qua các lớp tài nguyên

~~~mermaid
flowchart TD
    U["Người dùng hoặc GitOps: apply Deployment"] --> AP["API server: authn/authz và admission"]
    AP --> L["LimitRange: default/validate từng object"]
    L --> Q{"ResourceQuota: dùng thêm có vượt hard?"}
    Q -->|Có| R["Reject create/update: exceeded quota"]
    Q -->|Không| ET["Lưu desired state vào API"]
    ET --> D["Deployment / ReplicaSet controller"]
    D --> P["Tạo Pod qua API admission/quota"]
    P --> C{"Pod create được chấp nhận?"}
    C -->|Không| FC["ReplicaSet FailedCreate, replicas thiếu"]
    C -->|Có| S["Scheduler xét requests và placement"]
    S --> N{"Node phù hợp còn capacity?"}
    N -->|Không| PE["Pod Pending / FailedScheduling"]
    N -->|Có| K["Kubelet / CRI: start containers"]
    K --> RT["Runtime: CPU throttling, OOM, storage eviction..."]
~~~

Đây là thứ tự **khái niệm**, không phải cam kết mọi webhook luôn được gọi đúng thứ tự trong mọi cluster. Mutating/validating admission, LimitRanger, ResourceQuota và các plugins có tương tác phụ thuộc cấu hình API server; khi điều tra phải xem **PodSpec cuối cùng sau defaulting/mutation** và thông báo thực tế.

### 1.1. Một `kubectl apply deployment` thành công chưa bảo đảm mọi Pod đã được tạo

Deployment là một **đối tượng API riêng**. API server có thể chấp nhận Deployment rồi controller tìm cách tạo ReplicaSet và các Pod **bất đồng bộ**. Nếu ResourceQuota giới hạn số Pods hoặc requests/limits, một số Pod creation requests sẽ bị từ chối, dù Deployment đã tồn tại.

~~~text
Deployment spec.replicas: 5
ReplicaSet desired replicas: 5
Quota chỉ còn đủ cho: 2 Pods

Kết quả có thể:
  Deployment API object: đã được tạo
  Pod objects: 2
  3 Pod creation attempts: Forbidden / exceeded quota
  Deployment readyReplicas: tối đa 2 (nếu hai Pod Ready)
~~~

Việc **ReplicaSet liên tục retry** không thể vượt qua một quota có hiệu lực. Phải giải phóng ngân sách, giảm desired replicas, sửa requests/limits hợp lệ hoặc nâng quota theo chính sách; không giải quyết bằng `kubectl delete pod` lặp đi lặp lại.

### 1.2. Một Pod `Pending` là vấn đề khác một Pod không được tạo

| Tình huống | API có Pod object không? | Tầng chính | Cách xác minh |
| --- | --- | --- | --- |
| API trả `exceeded quota` cho Pod create | **Không**, với lần tạo bị từ chối | ResourceQuota admission | ReplicaSet Events, admission error, `describe quota` |
| Pod tồn tại nhưng `Pending` với `Insufficient cpu` | **Có** | Scheduler/node allocatable | `describe pod`, scheduler events, node requests |
| Pod tồn tại nhưng image pull thất bại | **Có** | Kubelet/runtime/registry | `ImagePullBackOff`, Pod Events |
| Container bị `OOMKilled` | **Có** | Runtime/kernel memory enforcement | `lastState.terminated.reason`, metrics/events |
| Container CPU bị throttled | **Có** | Cgroup CPU limit | Throttling metrics, throughput/latency |
| Deployment replica count chưa hội tụ | Thay đổi theo giai đoạn | Controller + các tầng trên | Deployment/ReplicaSet status, Pods, Events |

Đừng dùng từ “thiếu quota” cho mọi `Pending` hoặc “thiếu node” cho mọi `FailedCreate`. **Đường đi của đối tượng** giúp xác định đúng nhóm sở hữu lỗi.

## 2. Requests và limits: khai báo nhu cầu và giới hạn thực thi

### 2.1. Ví dụ một container

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 250m
    memory: 128Mi
~~~

Ý nghĩa:

- CPU request `100m` tương đương **0,1 logical CPU** theo cách Kubernetes định nghĩa CPU resource.
- Memory request `64Mi` biểu thị 64 mebibytes, là cơ sở để scheduler tính tổng requests với node allocatable.
- CPU limit `250m` tương đương 0,25 CPU; khi CPU đang cạnh tranh hoặc cgroup quota được thực thi, process có thể bị **CPU throttling**.
- Memory limit `128Mi` là mức giới hạn cho container theo enforcement; vượt ngưỡng có thể dẫn tới **OOM kill**.
- Scheduler thông thường xếp Pod theo **requests**, không yêu cầu tổng CPU/memory `limits` của Pods phải nhỏ hơn node allocatable.
- ResourceQuota có thể tính **cả requests và limits**, nhưng đó là hai ngân sách khác nhau.

### 2.2. Vì sao requests quan trọng với scheduler?

Giả sử node allocatable cho Pods là `2000m` CPU. Scheduler đã ghi nhận tổng requests của những Pods được gán lên node là `1600m`. Một Pod mới yêu cầu `500m` không vừa theo CPU request:

~~~text
Node allocatable:         2000m
Requests đã được xét:    1600m
Phần còn theo requests:   400m
Pod mới request:          500m
Kết quả: Insufficient cpu (nếu không có node khác phù hợp)
~~~

Pod khác có thể **đang tiêu thụ rất ít CPU thực**, nhưng scheduler vẫn tính requests đã khai báo để quyết định placement. Ngược lại, nhiều Pods có limits lớn nhưng requests nhỏ có thể cùng đặt trên node và **tranh chấp CPU** khi chạy.

### 2.3. Quota đánh giá khai báo, không phải CPU/RAM đang dùng

Giả sử ResourceQuota còn `requests.cpu=500m`. Một Pod xin CPU request `600m` có thể bị admission từ chối **ngay cả khi `kubectl top nodes` cho thấy nodes gần như nhàn rỗi**. Ngược lại, một namespace đang dùng CPU thực 100% cũng có thể tạo thêm Pod nếu request/limit/đếm objects vẫn nằm trong quota và các admission rules khác cho phép.

~~~text
ResourceQuota.used.requests.cpu = tổng CPU requests thuộc quota
NOT = tổng CPU utilization từ metrics-server
~~~

`kubectl top` đo resource usage của các workloads/nodes theo metrics pipeline; `kubectl describe resourcequota` cho biết **hạn mức và mức sử dụng theo accounting của API server/quota controller**. Hai loại số liệu không được so sánh như cùng một đại lượng.

### 2.4. Đơn vị dễ nhầm

| Giá trị | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `cpu: 1` | 1 CPU | CPU là đơn vị tính tài nguyên, không nhất thiết một core vật lý cố định |
| `cpu: 500m` | 0,5 CPU | `m` là millicpu |
| `cpu: 100m` | 0,1 CPU | Tránh viết `500M` với ý định millicpu |
| `memory: 128Mi` | 128 × 2²⁰ bytes | `Mi` khác `M` thập phân |
| `memory: 1Gi` | 1024 MiB | Quy đổi theo nhị phân |
| `memory: 500M` | 500 × 10⁶ bytes | `M` là SI decimal |
| `memory: 400m` | 0,4 byte theo quantity syntax | Hầu như chắc chắn **sai ý định**; không dùng `m` như MiB |
| `ephemeral-storage: 1Gi` | Giới hạn/request storage tạm theo semantics hỗ trợ | Không đồng nhất với kích thước PVC |

Một lỗi nhỏ về unit có thể khiến LimitRange không hợp lệ, scheduler đặt sai capacity hoặc quota bị sử dụng khác dự kiến. Với JSON/YAML review, luôn kiểm hậu tố `m`, `Mi`, `Gi`, `M` theo loại resource.

## 3. ResourceQuota: ngân sách cộng dồn ở cấp namespace

`ResourceQuota` là Kubernetes API object **namespaced**, mô tả giới hạn `spec.hard` cho các loại tài nguyên hoặc số lượng đối tượng thuộc phạm vi tính. Hệ thống theo dõi `status.hard` và `status.used`; ResourceQuota admission thường từ chối yêu cầu khiến mức sử dụng vượt `hard`.

### 3.1. Ví dụ quota cho workload

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-compute-budget
  namespace: team-a
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
~~~

Quota này có những ràng buộc **độc lập và đồng thời**:

- Tối đa **10 Pods** đang được tính vào quota, theo semantics quota resource `pods`.
- Tổng CPU requests không vượt 2 CPU.
- Tổng memory requests không vượt 4Gi.
- Tổng CPU limits không vượt 4 CPU.
- Tổng memory limits không vượt 8Gi.

Một yêu cầu có thể bị từ chối nếu **chỉ một trong năm** giới hạn bị vượt; tổng requests hợp lệ không bù cho `pods` vượt hard. Không cần tất cả quota keys xuất hiện; quota chỉ kiểm những resource keys/scope được cấu hình, kết hợp các ResourceQuotas khác trong namespace nếu có.

### 3.2. `hard`, `used` và ngân sách còn lại

~~~bash
kubectl -n team-a get resourcequotas
kubectl -n team-a describe resourcequota team-compute-budget
kubectl -n team-a get resourcequota team-compute-budget -o yaml
~~~

Ví dụ một snapshot:

| Resource | Used | Hard | Còn lại theo số học |
| --- | ---: | ---: | ---: |
| `pods` | 7 | 10 | 3 Pods |
| `requests.cpu` | 1500m | 2 | 500m |
| `requests.memory` | 3Gi | 4Gi | 1Gi |
| `limits.cpu` | 3 | 4 | 1 CPU |
| `limits.memory` | 6Gi | 8Gi | 2Gi |

Nếu Pod mới khai báo:

~~~yaml
resources:
  requests:
    cpu: 600m
    memory: 256Mi
  limits:
    cpu: 800m
    memory: 512Mi
~~~

thì quota CPU requests còn `500m` bị vượt; **admission có thể từ chối**, dù tất cả các dòng khác còn đủ budget. Trong môi trường có mutating admission, quantity cuối cùng cần tính cả sidecar/init/runtime overhead phù hợp, không chỉ một container trong manifest nguồn.

### 3.3. Quota không phải tài nguyên được “đặt chỗ vật lý”

`requests.cpu: "2"` trong ResourceQuota **không cung cấp hai CPU riêng** cho namespace, không thay reserved node capacity, không bảo đảm scheduler luôn tìm được nodes. ResourceQuota là **ranh giới tiêu thụ yêu cầu API**, không là một node pool hoặc lớp isolation tenant tuyệt đối.

Ví dụ cluster chỉ còn 100m CPU allocatable thực khả dụng theo scheduler, nhưng namespace còn 500m CPU quota. Pod request 400m có thể được **API chấp nhận** rồi nằm Pending do node không đủ chỗ.

### 3.4. Quota theo số object khác quota theo tài nguyên

ResourceQuota cũng có thể giới hạn:

~~~yaml
spec:
  hard:
    pods: "30"
    persistentvolumeclaims: "10"
    services: "20"
    services.loadbalancers: "2"
    secrets: "30"
    configmaps: "50"
    count/deployments.apps: "8"
    count/jobs.batch: "15"
~~~

Đây là **ví dụ một cấu hình minh họa**, không mặc định áp vào namespace đang có tài nguyên. Các key `count/<resource>.<apiGroup>` dùng object-count quota cho resource thuộc API group tương ứng khi loại resource được hỗ trợ; phiên bản/API discovery của cluster có thể ảnh hưởng tài nguyên hỗ trợ.

**Điểm dễ nhầm:** `count/deployments.apps: "8"` giới hạn số **Deployment API objects**, **không phải tổng replicas** do các Deployments tạo. Muốn khống chế tổng số Pods và requests/limits, còn cần `pods` và các quota tính resources. Một Deployment có `replicas: 100` vẫn chỉ là một Deployment object.

### 3.5. Quota cho storage và PVC

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: team-a
spec:
  hard:
    persistentvolumeclaims: "5"
    requests.storage: 100Gi
~~~

Quota này giới hạn **số PVC và tổng storage requests trên PVCs** thuộc scope, không đo trực tiếp dung lượng byte ứng dụng đang ghi. Một PVC xin `50Gi` có thể tính 50Gi storage request dù hệ thống file mới ghi 1Gi.

Kubernetes hỗ trợ các quota keys liên quan StorageClass, ví dụ tổng `requests.storage` hoặc số PVC theo StorageClass, tùy API/version/driver. Khi dùng dynamic provisioning, quota PVC không **bảo đảm** cloud storage quota hay CSI driver còn capacity. PVC có thể được API chấp nhận nhưng vẫn Pending vì StorageClass/provisioner/topology hoặc cloud quota.

## 4. LimitRange: quy tắc theo từng đối tượng trước khi tính ngân sách

**ResourceQuota** giới hạn tổng lượng namespace có thể sử dụng; **LimitRange** giúp bảo đảm từng container/Pod/PVC có cấu hình tài nguyên phù hợp bằng cách đặt **defaults**, giới hạn **min/max** hoặc tỷ lệ **maxLimitRequestRatio**. Chúng bổ sung nhau, không thay nhau.

### 4.1. Ví dụ LimitRange cho container

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: per-container-policy
  namespace: team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 50m
        memory: 32Mi
      default:
        cpu: 100m
        memory: 64Mi
      min:
        cpu: 20m
        memory: 16Mi
      max:
        cpu: 500m
        memory: 256Mi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
~~~

Các giá trị ở đây có mục tiêu:

| Field LimitRange | Ý nghĩa |
| --- | --- |
| `defaultRequest` | Request mặc định cho container bỏ trống request tương ứng |
| `default` | Limit mặc định cho container không khai báo limit tương ứng |
| `min` | Giá trị tối thiểu được chấp nhận theo resource/type |
| `max` | Giá trị tối đa được chấp nhận theo resource/type |
| `maxLimitRequestRatio` | Tỷ số limit/request không vượt ngưỡng đã định |
| `type: Container` | Chính sách cho từng container thuộc workload |
| `type: Pod` | Loại policy áp trên tổng resources Pod theo các field được hỗ trợ |
| `type: PersistentVolumeClaim` | Chính sách min/max storage requests đối với PVC |

Ví dụ trên không phải nguồn chính sách chung cho mọi cluster; default 50m CPU có thể quá thấp với app nặng, còn limit 500m có thể gây throttling với API cần throughput cao. **Dựa vào workload measurements và SLO**, không áp các con số minh họa cho production.

### 4.2. LimitRange defaulting thay đổi PodSpec được tính quota

Giả sử Pod khai báo:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-resource-fields
  namespace: team-a
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

Nếu namespace có LimitRange ở mục 4.1 và admission mặc định hoạt động đúng, Pod có thể được **thêm**:

~~~yaml
resources:
  requests:
    cpu: 50m
    memory: 32Mi
  limits:
    cpu: 100m
    memory: 64Mi
~~~

Như vậy Pod **không còn mang requests/limits rỗng khi ResourceQuota xét**, dù manifest người dùng không ghi. Sau khi tạo, đọc PodSpec đã lưu:

~~~bash
kubectl -n team-a get pod no-resource-fields \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
~~~

Đây là minh họa tương tác policy; **không áp dụng Pod thử lên namespace sản xuất**. Nếu nhiều LimitRanges chồng chéo, defaulting có thể khó dự đoán hoặc tạo xung đột; cần quản trị chúng như một chính sách được review, không dựa vào thứ tự tình cờ.

### 4.3. Một request không có limit và một limit không có request

Các tình huống:

| PodSpec đầu vào | LimitRange có defaultRequest/default? | Khả năng sau admission |
| --- | --- | --- |
| Có requests và limits đầy đủ | Không cần default | Dùng values khai báo; vẫn kiểm min/max/ratio/quota |
| Không ghi requests/limits | Có defaultRequest và default | Có thể điền cả hai |
| Chỉ ghi limit CPU/memory | Không có default request tương ứng | Kubernetes có cơ chế default request bằng limit trong một số trường hợp, nhưng phụ thuộc admission defaulting |
| Chỉ ghi request | Có default limit | Limit có thể được điền; request/limit ratio cần hợp lệ |
| Không ghi request trong namespace có `requests.cpu` quota | Không có defaulting phù hợp | Admission có thể từ chối vì thiếu request phải khai báo |

Kubernetes có hành vi quan trọng: nếu có **limit** nhưng không có **request** cho CPU/memory và **không có cơ chế admission nào đặt request khác**, request có thể được sao từ limit. Vì thế đừng suy rằng chỉ khai báo `limits.cpu: 200m` là scheduler sẽ nhìn request bằng 0. Hãy kiểm **PodSpec thực tế sau admission**.

Đối với production, **khai báo cả requests và limits rõ ràng khi policy yêu cầu** để tránh defaulting âm thầm làm thay đổi scheduling, QoS và HPA. Nếu policy chỉ yêu cầu requests mà không khống chế limits, cần hiểu khả năng CPU bursting, memory contention và QoS thay vì cấp limit tràn lan.

### 4.4. LimitRange không “chia ngân sách” hay cấp tài nguyên vật lý

Nếu LimitRange cho phép mỗi container request tối đa `500m`, namespace có thể vẫn chỉ có `requests.cpu: 1` quota. Ba Pod mỗi Pod request 500m sẽ vượt quota ở Pod thứ ba, dù từng Pod tuân thủ LimitRange.

Ngược lại, namespace còn 10 CPU quota nhưng LimitRange giới hạn mỗi container `max.cpu: 500m`; một container yêu cầu 1 CPU bị từ chối vì **vượt per-container max**, mặc dù namespace còn nhiều quota.

### 4.5. Min/max và ratio dùng để bắt cấu hình bất hợp lý

Nếu `maxLimitRequestRatio.cpu=4`, một container request 50m CPU, limit 500m CPU có tỷ lệ 10:1 và có thể bị từ chối dù cả hai chưa vượt min/max. Tỷ lệ này hữu ích khi muốn hạn chế overcommit cực đoan, nhưng **không thay tối ưu request/limit dựa trên tải**.

Nếu defaultRequest/default không nhất quán với min/max/ratio, **Pod mặc định cũng có thể bị từ chối**. Ví dụ defaultRequest CPU=50m, default limit=500m trong khi ratio max=4: request sau default tạo tỷ lệ 10, không hợp lệ.

### 4.6. LimitRange không áp liên tục lên mọi Pod cũ

LimitRange admission chủ yếu kiểm/điền giá trị **khi một Pod hoặc resource liên quan được tạo**, và với các operation hỗ trợ. Thêm hoặc chỉnh LimitRange không tự quay lại sửa requests/limits của mọi Pod đang chạy. Đổi Deployment Pod template có thể tạo Pods mới và lúc đó nhận defaults/chính sách mới; hãy dự báo quota và scheduling trước rollout.

## 5. Quota + LimitRange + admission: vì sao Pod có thể bị từ chối?

### 5.1. Ví dụ không có default requests

Namespace có ResourceQuota:

~~~yaml
spec:
  hard:
    requests.cpu: 1
    requests.memory: 1Gi
    limits.cpu: 2
    limits.memory: 2Gi
~~~

Người dùng gửi Pod/container không khai báo tài nguyên tương ứng, và không có defaulting được cấu hình để bổ sung. Khi đó ResourceQuota admission không thể tính đầy đủ tài nguyên yêu cầu theo policy và có thể trả lỗi dạng:

~~~text
Error from server (Forbidden): pods "demo" is forbidden:
failed quota: team-budget:
must specify requests.cpu, requests.memory, limits.cpu, limits.memory
~~~

Thông báo cụ thể tùy resource/quota/version; ý nghĩa là **đối tượng chưa khai báo đủ resource fields để kiểm budget**, không phải scheduler thiếu node.

Giải pháp:

1. Khai báo requests/limits trong Pod template theo tiêu chuẩn vận hành.
2. Hoặc triển khai LimitRange defaultRequest/default phù hợp khi team cần chính sách mặc định.
3. Xác minh values sau mutation, min/max/ratio, quota `used/hard` và các sidecars.
4. Không xóa ResourceQuota hoặc cấp quyền namespace admin chỉ để vượt lỗi.

### 5.2. Ví dụ vượt hard sau khi đã có requests/limits

~~~text
ResourceQuota.requests.cpu:
  used: 900m
  hard: 1

Pod mới:
  requests.cpu: 200m

Đề xuất used mới: 1100m > 1000m
=> admission từ chối Pod create
~~~

Ngay cả khi Pod chỉ định `limits.cpu: 200m` và node đang nhàn, **resource request CPU đã vượt quota**. Nếu Pod có nhiều containers, request CPU tính toàn bộ các thành phần liên quan theo rules; không được chỉ nhìn container ứng dụng chính.

### 5.3. Namespace có nhiều ResourceQuota objects

Một namespace có thể có nhiều ResourceQuotas, bao gồm quota áp dụng riêng theo scope như BestEffort, NotBestEffort hoặc PriorityClass. **Mọi quota có hiệu lực đối với request đều phải thỏa**, không có quota “cho phép thêm” để ghi đè một quota thấp hơn.

~~~text
ResourceQuota A: pods <= 10
ResourceQuota B: requests.cpu <= 2
Pod mới: không vượt pods nhưng vượt requests.cpu
=> vẫn bị từ chối
~~~

Khi đọc `kubectl describe resourcequota`, **liệt kê tất cả quota** trong namespace trước khi kết luận. Đừng chỉ mở một quota có tên `team-default` rồi bỏ qua quota có scope theo PriorityClass.

### 5.4. Admission mutation xảy ra trước phép tính hiệu quả

Một mutating webhook có thể thêm service-mesh proxy, init container, volume, sidecar hoặc chỉnh requests/limits. Tài nguyên thực tế phải phản ánh **Pod object mà API server đang kiểm sau những thay đổi liên quan**. Điều này có thể làm Pod vốn vừa đủ quota trong Git trở thành vượt quota khi tạo thật.

~~~text
Manifest nguồn:
  app CPU request = 150m

Sidecar injection:
  proxy CPU request = 100m

Pod request được tính:
  150m + 100m = 250m (đối với containers chạy cùng thời điểm,
                      chưa tính các yếu tố đặc biệt như init/overhead)
~~~

Nếu quota còn 200m, Pod có thể bị từ chối mặc dù app container ban đầu chỉ xin 150m. **Đừng tắt mesh/telemetry sidecar tùy tiện trên production** chỉ để quota pass; hãy phối hợp owner đánh giá request của tất cả containers và quota phù hợp.

### 5.5. Admission và các controllers là bất đồng bộ

Đường đi cho một Deployment gồm **nhiều request riêng**: tạo Deployment, tạo ReplicaSet, tạo Pods. Một số lệnh chỉ xác minh Deployment admission, không bảo đảm đã kiểm mọi Pod template với quota tại thời điểm controller thực tạo.

~~~bash
kubectl -n <NAMESPACE> get deployments,replicasets,pods
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT>
kubectl -n <NAMESPACE> describe replicaset <REPLICASET>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe resourcequota
~~~

**Quy tắc debug:** nếu Deployment tồn tại nhưng Pod không xuất hiện, **đọc ReplicaSet Events** trước khi chạy `kubectl top` hoặc xem scheduler. Pod chưa được tạo thì **không có Pod event `FailedScheduling`** cho lần tạo thất bại đó.

## 6. Tính tài nguyên Pod: nhiều containers, init containers và overhead

### 6.1. App + sidecar thường cộng requests/limits

Ví dụ Pod có hai containers chạy song song:

| Container | CPU request | CPU limit | Memory request | Memory limit |
| --- | ---: | ---: | ---: | ---: |
| App | 200m | 400m | 128Mi | 256Mi |
| Proxy sidecar | 50m | 100m | 32Mi | 64Mi |
| **Tổng containers chạy cùng nhau** | **250m** | **500m** | **160Mi** | **320Mi** |

Trên các loại quota và các phiên bản Kubernetes thông thường, những giá trị tổng tương ứng được dùng trong tính tài nguyên Pod. Việc sidecar dùng CPU thấp lúc nhàn **không loại request của sidecar khỏi quota**.

### 6.2. Init containers thông thường không cộng đơn giản vào tất cả containers

Init containers **thông thường, chạy tuần tự rồi kết thúc** có resource requests/limits riêng. Scheduling/effective Pod resource accounting dựa trên quy tắc kết hợp **tổng regular containers** và **max của init stages**, cùng đặc điểm init/restartable sidecars.

Ví dụ đơn giản **không có native sidecar init, không có Pod overhead**:

~~~text
Regular containers CPU requests:
  app 200m + proxy 50m = 250m

Init containers tuần tự CPU requests:
  init-a 400m
  init-b 100m

Effective Pod CPU request gần mức:
  max(250m, 400m, 100m) = 400m
~~~

Đừng dùng công thức ngây thơ `200+50+400+100=750m` cho mọi init containers tuần tự. Với **restartable init containers/native sidecars** được cấu hình `restartPolicy: Always` và các tính năng Pod-level resource mới, cách kết hợp có thể khác; cần đối chiếu Kubernetes version và Pod resource calculation docs. Limits, quota, scheduler và QoS có chi tiết riêng theo resource.

### 6.3. RuntimeClass Pod overhead

Sandbox runtimes hoặc các runtime handlers đặc biệt có thể khai báo Pod overhead:

~~~yaml
# Ví dụ minh họa khái niệm RuntimeClass overhead;
# KHÔNG tạo resource này nếu handler chưa được platform cài.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: example-sandbox
handler: REPLACE_WITH_INSTALLED_HANDLER
overhead:
  podFixed:
    cpu: 30m
    memory: 32Mi
~~~

**Pod overhead** được tính bổ sung trong các luồng scheduling/quota/resource accounting hỗ trợ. Nếu app và containers đã dùng hết quota, Pod dùng RuntimeClass có overhead có thể vượt hard dù manifest app chưa đổi. Không tạo RuntimeClass placeholder trong cluster thật; cấu hình handler, node support và overhead do platform owner quản lý.

### 6.4. Pod-level resources và các phiên bản mới

Một số Kubernetes versions/features hỗ trợ khai báo **Pod-level CPU/memory resources** ngoài per-container resources. Không áp công thức/syntax từ tutorial của phiên bản khác cho cluster chưa hỗ trợ; kiểm API docs, feature gates và hiệu lực LimitRange/ResourceQuota trên cluster đang dùng. Các bảng số học trong bài lấy **per-container resource requests/limits** truyền thống làm cơ sở để người học hiểu nguyên lý.

### 6.5. Quota usage có thể thay đổi khi Pod mới thay Pod cũ

Trong Deployment rolling update, `maxSurge` cho phép tồn tại Pods **tạm thời vượt `spec.replicas`**. Nếu quota chỉ đủ tài nguyên đúng bằng replicas mong muốn mà không có headroom, ReplicaSet mới có thể không tạo được surge Pods:

~~~text
Deployment replicas: 4
maxSurge: 1
Quota pods hard: 4
Đã có: 4 Pods cũ
Pod mới thứ 5: quota reject
~~~

Tùy `maxUnavailable` và chiến lược rollout, controller có thể thu bớt Pod cũ để giải phóng capacity hoặc rollout bị đình trệ. Cần dự trù **quota headroom** cho rolling updates, HPA scale-up, service mesh injection và failover, chứ không chỉ lấy `requests × desired replicas` ở trạng thái ổn định.

## 7. Scopes và scopeSelector: quota chỉ áp dụng cho tài nguyên phù hợp

Một ResourceQuota không nhất thiết áp dụng đồng đều cho mọi Pod trong namespace. Kubernetes hỗ trợ một số **quota scopes**, ví dụ **BestEffort/NotBestEffort**, **Terminating/NotTerminating**, **PriorityClass** và các điều kiện khác theo API/version.

### 7.1. BestEffort và NotBestEffort

Với Pod truyền thống không có requests/limits CPU/memory, QoS thường là **BestEffort**. Nếu Pod khai báo CPU/memory resources mà không đáp ứng Guaranteed, nó thường là **Burstable**; Guaranteed yêu cầu quy tắc đầy đủ ở mục 8.

Quota có thể tách ngân sách:

~~~yaml
# VÍ DỤ MỘT RESOURCEQUOTA — chỉ minh họa scope NotBestEffort.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: non-best-effort-budget
  namespace: team-a
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 2Gi
  scopes:
    - NotBestEffort
~~~

Quota này áp cho Pod có scope phù hợp; nó không tự quy định toàn namespace chỉ có tối đa mười Pods thuộc mọi loại. Nếu tổ chức muốn ngăn người dùng tạo không hạn chế BestEffort Pods, cần quota/count/policy phù hợp **bao phủ cả class đó**. Các tổ hợp scope/resource có quy tắc hợp lệ theo Kubernetes API, không được dùng mọi key với mọi scope tùy ý.

### 7.2. Terminating và NotTerminating không phải trạng thái “đang bị xóa”

Hai scope dễ bị hiểu sai:

- `Terminating` thường nhận diện Pod có `spec.activeDeadlineSeconds` (Pod có hạn chạy).
- `NotTerminating` thường áp cho Pod không có `activeDeadlineSeconds`.

Tên scope **không nên diễn giải đơn giản** là “Pod đang có `deletionTimestamp` hay không”. Đây là cách tách ngân sách giữa công việc có giới hạn lifetime với công việc không giới hạn theo định nghĩa scope; cần kiểm ngữ nghĩa theo phiên bản.

### 7.3. PriorityClass scopeSelector

Một namespace có thể muốn giới hạn Pods dùng PriorityClass cao, không phải cho mọi developer tự dùng priority cao không kiểm soát:

~~~yaml
# VÍ DỤ QUOTA cho Pods có PriorityClass tên 'high-priority'.
# PriorityClass phải tồn tại và quyền sử dụng cần được kiểm soát riêng.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: high-priority-budget
  namespace: team-a
spec:
  hard:
    pods: "3"
    requests.cpu: "1"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values: ["high-priority"]
~~~

Quota dành cho một PriorityClass **không tự là admission policy chỉ cho một nhóm người dùng sử dụng class đó**; thiết kế ownership của PriorityClass/PodSpec, permissions và tenant admission vẫn cần xem. Một priority class có thể ảnh hưởng scheduling/preemption; không nên coi nó chỉ là label để tính ngân sách.

### 7.4. Quota chồng lấn và scope combinations

Ví dụ quota A giới hạn mọi Pods, quota B giới hạn NotBestEffort, quota C giới hạn PriorityClass high:

~~~text
Pod NotBestEffort + priority high
  → phải thỏa quota A
  → phải thỏa quota B
  → phải thỏa quota C
~~~

Không có quota “dành riêng” cho priority cao giúp Pod **vượt qua quota A** nếu quota A vẫn áp dụng. Tránh cộng nhầm `hard` của nhiều quotas như ngân sách độc lập không có giao nhau. Phải xác định **quy tắc match scope** và actual `used/hard` của từng ResourceQuota.

## 8. QoS classes và runtime: mối liên hệ với requests/limits

### 8.1. Ba QoS classes

| QoS | Điều kiện khái quát cho CPU/memory của containers | Ý nghĩa vận hành |
| --- | --- | --- |
| **Guaranteed** | Mỗi container liên quan có CPU/memory requests và limits được đặt bằng nhau cho cả hai loại, theo Pod QoS rules | Ưu tiên tương đối khi eviction vì resource pressure; không phải VM/memory reservation tuyệt đối |
| **Burstable** | Không phải Guaranteed, nhưng có ít nhất một CPU/memory request hoặc limit liên quan | Có requests/limits một phần hoặc lệch nhau; mức bảo vệ phụ thuộc requests/usage |
| **BestEffort** | Không có CPU/memory requests/limits theo rules | Dễ bị ảnh hưởng khi node resource pressure, scheduling không reserve CPU/memory |

Đây là cách hiểu cho **container resource model truyền thống**; các tính năng Pod-level resources, init/sidecars và OS/version có thể ảnh hưởng chi tiết tính QoS. Dùng `kubectl get pod -o jsonpath='{.status.qosClass}'` để kiểm trạng thái cuối.

### 8.2. CPU limit có thể làm throttling dù node vẫn còn tài nguyên

Container request=100m, limit=200m có thể dùng CPU tới mức giới hạn cho phép. Khi process cần 500m trong thời gian ngắn, CFS bandwidth control có thể throttle, gây latency tăng ngay cả khi node còn CPU nhàn trong một số tình huống. Việc set limit quá thấp không phải giải pháp bảo mật phổ quát, mà là quyết định performance/cost/isolation cần đo đạc.

### 8.3. Memory limit và OOM khác quota rejection

Pod được API chấp nhận, có thể được scheduler đặt vào node và start bình thường, nhưng memory usage về sau vượt limit và container bị OOM kill:

~~~text
Container state:
  lastState.terminated.reason: OOMKilled
  lastState.terminated.exitCode: 137  # thường gặp, không phải độc nhất
~~~

Khi ấy tăng namespace `requests.memory` quota **không tự tăng** memory limit của container hoặc node capacity. Điều tra process heap/cache, limit, request, node pressure và deployment rollout. Không sửa quota để xử lý một lỗi runtime OOM khi chưa hiểu root cause.

### 8.4. BestEffort và quota có thể xung đột về yêu cầu

Nếu namespace có ResourceQuota yêu cầu tính `requests.cpu`/`limits.cpu` và không có defaults, Pod BestEffort không khai báo CPU/memory có thể bị admission từ chối. Nếu LimitRange điền requests/limits, Pod **không còn BestEffort** theo cấu hình cuối cùng.

Điều này là một cách policy thúc đẩy khai báo requests/limits, nhưng cần minh bạch cho người dùng: một manifest chỉ có image/command có thể nhận CPU/memory default không giống môi trường phát triển.

### 8.5. Eviction và QoS không phải hợp đồng SLA cứng

Kubelet có thể evict Pods khi node bị áp lực memory/ephemeral storage/inodes. QoS ảnh hưởng một phần thứ tự/điều kiện của eviction; priority và usage tương đối với requests cũng quan trọng. **Guaranteed không đồng nghĩa “không bao giờ bị evict”**, BestEffort không đồng nghĩa luôn bị giết trước mọi Pod khác trong mọi tình huống.

## 9. Controllers gặp quota: Deployment, HPA, Job, StatefulSet

### 9.1. Deployment không có quota preflight tổng cho mọi replicas

Một Deployment create request thường chỉ tạo **Deployment object**, không “reserve” nguyên ngân sách cho tất cả replicas trước. ReplicaSet controller sẽ tạo Pods theo desired state; mỗi Pod phải qua API/admission riêng.

Ví dụ:

~~~text
Quota pods hard: 5
Pods đang được tính: 4
Deployment mới replicas: 3

Deployment object:
  → có thể được chấp nhận

ReplicaSet:
  → tạo được tối đa 1 Pod nếu không có tài nguyên khác giải phóng
  → 2 Pod create requests tiếp theo bị chặn vì pods quota
~~~

Kết quả Deployment `spec.replicas=3` không bảo đảm `status.readyReplicas=3`. Trong môi trường có quota count/deployments.apps hoặc các admission webhooks, chính Deployment object cũng có thể bị từ chối nếu vượt hạn mức số đối tượng hoặc policy.

### 9.2. HPA có thể tăng desired replicas nhưng không tăng capacity thực

~~~text
HPA:
  desiredReplicas=8
Deployment:
  spec.replicas=8
ReplicaSet:
  Pod creation failed: exceeded quota requests.cpu
Pods:
  Ready=4
~~~

**HPA điều khiển desired replicas**, không tự có quyền vượt ResourceQuota. HPA không tự tăng quota hoặc cấp thêm node; quota đủ cũng chưa bảo đảm scheduler có capacity. Khi xem HPA cần so:

~~~bash
kubectl -n <NAMESPACE> get hpa
kubectl -n <NAMESPACE> get deployment,replicaset,pods
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Đặt `maxReplicas` theo **đánh giá ngân sách quota, node capacity và downstream**, nhưng vẫn dành headroom cho rollout, sidecars, controllers khác. HPA maxReplicas không là hard ceiling cho toàn bộ Pods tồn tại tạm vì Deployment `maxSurge`.

### 9.3. Requests CPU ảnh hưởng cả HPA CPU utilization

HPA CPU utilization lấy **CPU usage so với requests.cpu**. Ví dụ container đang dùng 100m CPU:

~~~text
Request = 100m → utilization = 100%
Request = 200m → utilization = 50%
~~~

Nếu LimitRange hoặc VPA thay đổi CPU request, utilization metric HPA có thể thay đổi **dù throughput/CPU usage tuyệt đối không đổi**. Vì thế không tăng request tùy tiện để “làm HPA bớt scale”; hãy kiểm SLO/requests/target và chiến lược HPA/VPA phối hợp.

### 9.4. VPA và quota khi đổi requests

Vertical Pod Autoscaler (VPA), nếu được cài, có thể đề xuất hoặc áp requests/limits theo policy và mode. Một thay đổi requests có thể:

- Tăng/giảm quota `requests.cpu`/`requests.memory` used khi Pod thay thế được tạo hoặc resource được cập nhật theo khả năng/version.
- Khiến Pod mới **quota reject** hoặc **Pending** vì scheduler.
- Khiến HPA utilization denominator thay đổi nếu phối hợp không đúng.
- Yêu cầu recreate/evict Pods theo VPA update mode, gây availability risk.

VPA không mặc định là thành phần core luôn có; các chế độ update-in-place và API support thay đổi theo phiên bản và addon. Khi dùng VPA, kiểm manifest Pod mới thực tế và quota headroom trước rollout/eviction.

### 9.5. Job và CronJob có thể hết ngân sách do concurrent runs

Một CronJob có thể đồng thời tạo nhiều Job/Pods nếu policy/schedule/retries cho phép. Những Pods chưa terminal có thể tiếp tục tiêu thụ `pods` quota và resource requests; Job objects cũng có thể tính vào `count/jobs.batch` cho tới khi được xóa.

Thiết kế Job:

- `concurrencyPolicy` phù hợp cho CronJob, với hiểu biết nó điều phối Jobs của **cùng CronJob**, không phải lock business-wide.
- `parallelism`/`completions` được giới hạn theo capacity/quota của tenant.
- `activeDeadlineSeconds`/`backoffLimit` để tránh retry vô hạn.
- `ttlSecondsAfterFinished` hoặc history limits để dọn Jobs/Pods đã hoàn thành khi phù hợp.
- Giám sát `FailedCreate`/`FailedScheduling` và chồng chéo lịch.

Pod phase `Succeeded`/`Failed` không còn tính như Pod active đối với quota `pods` truyền thống, nhưng **object count quota** cho Jobs/CRDs có thể tiếp tục bị giữ cho tới khi đối tượng bị xóa. Không nhầm pod quota accounting với object retention.

### 9.6. StatefulSet và PVC là hai nguồn quota khác nhau

StatefulSet `volumeClaimTemplates` có thể tạo PVC **riêng cho từng ordinal Pod**. Quota có thể giới hạn:

- Pods/CPU/memory requests/limits.
- Số PVCs.
- Tổng `requests.storage`.
- Object count StatefulSets nếu cấu hình.

Ví dụ một StatefulSet tăng từ 3 lên 5 replicas, mỗi PVC request `20Gi`. Nếu quota storage chỉ còn `20Gi`, PVC cho một ordinal mới có thể được tạo, nhưng PVC tiếp theo bị từ chối — dẫn đến Pod tương ứng chưa chạy được. Ngay cả khi PVC được chấp nhận, storage provisioning có thể Pending vì CSI/cloud storage capacity hoặc topology.

**Không xóa PVC production để “giải phóng quota”** khi chưa đánh giá dữ liệu, reclaim policy và backup. Cần phân biệt quota requests.storage với PV/CSI và dữ liệu bền vững của StatefulSet.

## 10. Lab: LimitRange điền default, ResourceQuota xét việc tạo Pod

Lab này **không dùng workloads nguy hiểm**, không cấp ClusterRoleBinding hay chạy stress test. Mọi tài nguyên chỉ nằm trong namespace thử nghiệm `quota-admission-lab`, với tối đa **3 Pods** theo quota và container BusyBox chạy `sleep`. Các thử nghiệm bị từ chối sử dụng **`--dry-run=server`**, không tạo Pod thừa và không thay đổi chính sách ở namespace dùng chung.

### 10.1. Mục tiêu và ngân sách dự kiến

| ResourceQuota key | Hard |
| --- | ---: |
| `pods` | 3 |
| `requests.cpu` | 300m |
| `requests.memory` | 192Mi |
| `limits.cpu` | 600m |
| `limits.memory` | 384Mi |
| `count/deployments.apps` | 2 |

Các bước dự kiến:

1. Pod `defaulted` không ghi `resources` → LimitRange điền request/limit **50m/100m CPU** và **32Mi/64Mi memory**.
2. Một Pod thử nghiệm yêu cầu **300m CPU** trong khi quota đã dùng 50m → server dry-run bị từ chối vì nếu tạo thật sẽ thành 350m, lớn hơn hard 300m.
3. Deployment `two-workers` tạo hai Pods, mỗi Pod request **100m CPU/64Mi RAM**, limit **200m CPU/128Mi RAM**.
4. Tổng sau bước 3: **3 Pods, CPU requests 250m, memory requests 160Mi, CPU limits 500m, memory limits 320Mi**.
5. Pod thứ tư yêu cầu 50m/32Mi, limit 100m/64Mi. Các tổng resource đúng bằng hard, **nhưng Pod count sẽ là 4 > 3** → bị quota từ chối.
6. Xóa Pod `defaulted` trong lab để giải phóng ngân sách, quan sát quota used cập nhật, rồi tạo Pod `fourth` nếu muốn kiểm chứng việc tài nguyên được giải phóng.

**Lưu ý:** kết quả giả định namespace lab **không có các quotas/policies khác** áp thêm, admission hỗ trợ LimitRange/ResourceQuota và những container không được sidecar inject thêm. Trên cluster có default injected sidecar hoặc policy chặt, quantities có thể khác; phải dựa vào `describe quota`/PodSpec thực tế chứ không cố tăng quyền.

### 10.2. Preflight

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get namespace quota-admission-lab
kubectl get nodes
~~~

Chỉ tiếp tục khi context đúng **cluster thử nghiệm được phép sử dụng**. Lệnh `get namespace` có thể trả NotFound khi chưa tạo; đó là bình thường. Nếu namespace đã tồn tại hoặc do người khác sở hữu, **không ghi đè hoặc xóa**: xin một namespace test khác và đổi mọi references trong ví dụ.

### 10.3. Tạo namespace

~~~bash
kubectl create namespace quota-admission-lab
kubectl -n quota-admission-lab get resourcequotas,limitranges
~~~

Nếu bạn không được phép tạo namespaces, nhờ platform owner cấp namespace lab theo quy trình. Không tự xin cluster-admin để chạy bài này.

### 10.4. Áp ResourceQuota

Lưu `lab-quota.yaml`:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: sandbox-budget
  namespace: quota-admission-lab
spec:
  hard:
    pods: "3"
    requests.cpu: 300m
    requests.memory: 192Mi
    limits.cpu: 600m
    limits.memory: 384Mi
    count/deployments.apps: "2"
~~~

~~~bash
kubectl apply -f lab-quota.yaml
kubectl -n quota-admission-lab get resourcequotas
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Quota không đặt chỗ tài nguyên node cho bạn. Nó chỉ giới hạn requests/limits và số lượng trong namespace qua API. Nếu việc tạo quota bị denied theo policy tổ chức, dừng lab và hỏi owner; không cố sửa quotas ở namespace khác.

### 10.5. Áp LimitRange

Lưu `lab-limitrange.yaml`:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: quota-admission-lab
spec:
  limits:
    - type: Container
      min:
        cpu: 10m
        memory: 16Mi
      max:
        cpu: 500m
        memory: 256Mi
      defaultRequest:
        cpu: 50m
        memory: 32Mi
      default:
        cpu: 100m
        memory: 64Mi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
~~~

~~~bash
kubectl apply -f lab-limitrange.yaml
kubectl -n quota-admission-lab describe limitrange container-defaults
~~~

**Đừng đảo thứ tự lab một cách tùy tiện**: trước khi có LimitRange, ResourceQuota có thể từ chối Pods thiếu requests/limits. Các thao tác được chọn để thấy rõ tính liên hệ giữa mặc định và chấp nhận tạo đối tượng.

### 10.6. Tạo Pod không khai báo resources để thấy defaults

Lưu `lab-defaulted.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: defaulted
  namespace: quota-admission-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      # Cố ý không có resources: LimitRange sẽ đặt defaults.
~~~

Thử server-side dry-run trước, rồi tạo Pod thật nếu dry-run pass:

~~~bash
kubectl apply --dry-run=server -f lab-defaulted.yaml
kubectl apply -f lab-defaulted.yaml
kubectl -n quota-admission-lab get pod defaulted -o wide
kubectl -n quota-admission-lab get pod defaulted \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Kỳ vọng một container được thêm `requests.cpu=50m`, `requests.memory=32Mi`, `limits.cpu=100m`, `limits.memory=64Mi`. Lệnh `get pod -o jsonpath` quan sát **PodSpec cuối cùng sau admission**, không phải file nguồn.

Nếu quota `used` không cập nhật ngay, chờ các controllers hội tụ và chạy lại lệnh xem quota. Đừng giả định số liệu đồng bộ tuyệt đối ngay sau mỗi API write.

### 10.7. Negative test thứ nhất: CPU requests vượt quota dù còn chỗ cho Pod

Lưu `lab-too-much-cpu.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: too-much-cpu
  namespace: quota-admission-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 300m
          memory: 64Mi
        limits:
          cpu: 400m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Chỉ chạy:

~~~bash
kubectl apply --dry-run=server -f lab-too-much-cpu.yaml
~~~

Mong đợi ResourceQuota từ chối vì `requests.cpu` hiện used=50m, request mới thêm 300m → 350m > hard=300m; các chỉ số khác và Pod count vẫn có thể đủ. Đây là **admission quota rejection**, không phải `FailedScheduling`.

**Không chạy `kubectl apply -f lab-too-much-cpu.yaml` khi bỏ `--dry-run=server`.** Nếu dry-run bất ngờ pass hoặc trả lỗi khác, dừng kiểm thử và xác minh namespace quota used, admission mutation, cluster version và dry-run support; không cố tạo Pod quá mức thật.

### 10.8. Deployment hai replicas với resources rõ ràng

Lưu `lab-deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: two-workers
  namespace: quota-admission-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: two-workers
  template:
    metadata:
      labels:
        app: two-workers
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

~~~bash
kubectl apply --dry-run=server -f lab-deployment.yaml
kubectl apply -f lab-deployment.yaml
kubectl -n quota-admission-lab rollout status deployment/two-workers --timeout=180s
kubectl -n quota-admission-lab get deployment,replicaset,pods -o wide
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Nếu cluster có đủ node CPU/memory và image được phép kéo, hai Pods có thể Ready. Nếu Pod `Pending`, **chưa chắc quota là vấn đề**: đọc Pod Events/scheduler và phân biệt nó với ReplicaSet `FailedCreate`.

### 10.9. Tính `used` sau Deployment

Giả sử có một Pod `defaulted` cùng hai Pods từ Deployment, và không có sidecar injection hoặc workloads khác:

| Quota key | Defaulted Pod | 2 Deployment Pods | Used | Hard |
| --- | ---: | ---: | ---: | ---: |
| `pods` | 1 | 2 | 3 | 3 |
| `requests.cpu` | 50m | 200m | 250m | 300m |
| `requests.memory` | 32Mi | 128Mi | 160Mi | 192Mi |
| `limits.cpu` | 100m | 400m | 500m | 600m |
| `limits.memory` | 64Mi | 256Mi | 320Mi | 384Mi |

**Giới hạn đầu tiên đã chạm hard là `pods:3/3`**; các resource requests/limits vẫn còn một phần. `count/deployments.apps` hiện thường là 1/2, vì Deployment này chỉ là một object mặc dù tạo hai Pods.

### 10.10. Negative test thứ hai: đủ CPU/memory nhưng quá số Pod

Lưu `lab-fourth.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: fourth
  namespace: quota-admission-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Chỉ chạy dry-run trong tình trạng ba Pods đã tồn tại:

~~~bash
kubectl apply --dry-run=server -f lab-fourth.yaml
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Kết quả mong đợi: quota **`pods`** không cho Pod thứ tư. Nếu chỉ xét requests/limits:

~~~text
CPU requests:    250m + 50m = 300m  (đúng hard)
Memory requests: 160Mi + 32Mi = 192Mi (đúng hard)
CPU limits:      500m + 100m = 600m  (đúng hard)
Memory limits:   320Mi + 64Mi = 384Mi (đúng hard)
Pod count:       3 + 1 = 4 > 3        (KHÔNG đạt)
~~~

Đây là bằng chứng rằng **nhiều chiều quota được xét đồng thời**. Đừng tăng CPU/memory quota nếu rào cản thật là `pods` hard, và ngược lại.

### 10.11. Giải phóng quota trong lab

Chỉ với namespace lab riêng, có thể xóa Pod `defaulted` để kiểm quota capacity được giải phóng:

~~~bash
kubectl -n quota-admission-lab delete pod defaulted --ignore-not-found=true
kubectl -n quota-admission-lab get pods
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Sau khi Pod bị xóa và quota `used` đã phản ánh thay đổi, có thể **tùy chọn** tạo Pod `fourth`:

~~~bash
kubectl apply --dry-run=server -f lab-fourth.yaml
kubectl apply -f lab-fourth.yaml
kubectl -n quota-admission-lab get pods -o wide
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Với các điều kiện lab đúng như dự kiến, Pod fourth sẽ chiếm chỗ thứ ba và requests/limits tổng là `250m/160Mi` và `500m/320Mi`, không vượt hard. Nếu fail vì quota chưa cập nhật hoặc có admission khác, đọc Events/quota và **không liên tục xóa Pods của Deployment** chỉ để ép quota.

### 10.12. Cleanup

Chỉ khi xác nhận namespace `quota-admission-lab` do chính bạn tạo và không có tài nguyên của người khác:

~~~bash
kubectl -n quota-admission-lab get pods,deployments,resourcequotas,limitranges
kubectl delete namespace quota-admission-lab
~~~

Xóa namespace sẽ xóa toàn bộ resources namespaced của lab. Lab không tạo PersistentVolumeClaims, LoadBalancer Service hay cluster-scoped objects, nhưng image pulls và Pod scheduling vẫn có thể sử dụng tài nguyên node/cloud trong lúc chạy; quan sát quota và cluster costs theo chính sách trước khi thực hành.

## 11. Troubleshooting theo đường API → controller → scheduler → runtime

### 11.1. Bắt đầu từ đúng object và đúng namespace

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get resourcequotas,limitranges
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> describe limitrange
kubectl -n <NAMESPACE> get deployments,replicasets,pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Không lấy `kubectl top` làm điểm xuất phát nếu lỗi là **admission không tạo Pod**. Hãy xem message chính xác từ API/ReplicaSet; `top` chỉ cho usage của Pods/nodes đã tồn tại và pipeline có metric.

### 11.2. Đọc ReplicaSet Events khi Deployment không đủ Pod

~~~bash
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT>
kubectl -n <NAMESPACE> get replicasets
kubectl -n <NAMESPACE> describe replicaset <REPLICASET>
~~~

Ví dụ thông điệp có thể gặp:

~~~text
Warning  FailedCreate  replicaset-controller
Error creating: pods "web-..." is forbidden:
exceeded quota: team-budget,
requested: requests.cpu=200m,
used: requests.cpu=900m,
limited: requests.cpu=1
~~~

Đây là **admission quota rejection cho Pod**. Deployment có thể đã tạo thành công. Hướng xử lý: xác nhận quota used/hard, tính resource request cuối cùng và số Pods đang dùng; không cho rằng Deployment controller bị lỗi chỉ vì desired≠ready.

### 11.3. Nếu Pod đã tồn tại, kiểm scheduler

~~~bash
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl describe node <NODE_NAME>
~~~

Ví dụ:

~~~text
Warning FailedScheduling
0/4 nodes are available: 4 Insufficient cpu.
~~~

Pod đã vượt qua API admission và có object, nhưng scheduler không đặt được do node allocatable theo requests. Có thể phải:

- Chỉnh requests theo đo đạc thực tế, không cố tình khai thấp hơn nhu cầu để “lách” scheduler.
- Scale node pool theo quy trình của platform nếu có autoscaler.
- Xem taints/tolerations, node affinity, topology spread, pod affinity/anti-affinity, PVC topology.
- Kiểm node reserved capacity, DaemonSet overhead, quota cloud và maximum node count.

**Tăng ResourceQuota không tạo thêm CPU vật lý trên node**. Ngược lại, tăng node pool không làm ResourceQuota tự rộng thêm.

### 11.4. Nếu Pod chạy rồi OOM/CPU throttling

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.containerStatuses[*].lastState}{"\n"}'
kubectl -n <NAMESPACE> top pod <POD_NAME> --containers
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].resources}{"\n"}'
~~~

Lỗi này thuộc **runtime consumption/limits** chứ không phải ResourceQuota trực tiếp. Đo container memory usage, cgroup metrics, heap/cache, CPU throttling và application SLO. Điều chỉnh requests/limits trong manifest theo change process; nếu nhu cầu mới vượt quota, lên kế hoạch sửa quota **và** capacity node riêng biệt.

### 11.5. Bảng chẩn đoán

| Triệu chứng | Tầng chính | Khả năng nguyên nhân | Kiểm tra |
| --- | --- | --- | --- |
| `must specify requests.cpu` | ResourceQuota/admission | Quota yêu cầu request nhưng Pod không khai báo/default | LimitRange, PodSpec after mutation |
| `must specify limits.memory` | ResourceQuota/admission | Thiếu memory limit với quota limit | LimitRange `default`, container resources |
| `exceeded quota: requests.cpu` | ResourceQuota/admission | Tổng CPU requests lớn hơn hard | `describe quota`, sum containers/init/overhead |
| `exceeded quota: pods` | ResourceQuota/admission | Số Pods đang tính đã đạt hard | `get pods`, quota used, terminating Pods |
| `exceeded quota: count/deployments.apps` | Object-count quota | Quá số Deployment objects | `get deployments`, quota spec |
| `exceeded quota: requests.storage` | Storage quota | PVC request/resize vượt hạn mức | `get pvc`, quota storage |
| `maximum cpu usage per Container is ...` | LimitRange validation | Request/limit vượt max | `describe limitrange`, Pod resources |
| `minimum memory usage per Container is ...` | LimitRange validation | Value thấp hơn min | LimitRange, defaulting |
| `max limit to request ratio` | LimitRange validation | Limit/request ratio vượt ngưỡng | Requests/limits từng container |
| Deployment có object nhưng `readyReplicas` thiếu | Controller/Pod creation/scheduling/readiness | Quota reject, Pod Pending, image/startup | ReplicaSet Events, Pods |
| HPA desired tăng nhưng `readyReplicas` đứng yên | HPA + quota/scheduler | Max replicas tạo vượt budget, scheduler thiếu nodes | HPA, quota, ReplicaSet, node |
| Pod Pending với `Insufficient memory` | Scheduler | Node requests/affinity không phù hợp | Pod Events, node allocatable |
| Pod `OOMKilled` | Kubelet/runtime | Actual memory vượt limit/node OOM | Container states, metrics |
| CPU throttling dù namespace còn quota | Runtime | CPU limit quá chặt | CPU throttling metrics, latency |
| PVC Pending dù `requests.storage` còn | CSI/provisioner/topology | StorageClass/cloud quota/topology/driver | PVC Events, StorageClass, CSI status |
| Rollout tắc khi maxSurge>0 | Quota hoặc scheduler | Thiếu headroom cho Pod tạm | Deployment strategy, quota, ReplicaSet |
| Pod bị chặn khi sidecar được inject | Mutating admission + quota/LimitRange | Effective resources tăng | Final PodSpec, webhook owners |
| Quota `used` chưa giảm ngay sau delete | Async quota accounting/object lifecycle | Xóa chưa hoàn tất hoặc status chưa cập nhật | DeletionTimestamp, quota watch |
| Pod BestEffort bất ngờ có requests | LimitRange/defaulting | DefaultRequest được thêm | PodSpec resources, LimitRange |
| Controller có thể tạo Job nhưng không tạo Pod | Object quota khác Pod quota | Job object đạt quota, Pod create quota reject | Job/Pod events, multiple quotas |

### 11.6. Đọc `status.used` thận trọng

`status.used` phản ánh accounting của Kubernetes. Nó có thể **không thay đổi ngay lập tức** vì controllers/admission cache và resource lifecycle; vì vậy:

- Không ước tính budget bằng cách đếm YAML files trong Git.
- Không suy từ `kubectl top` rằng quota used đáng lẽ phải giảm.
- Kiểm objects thực tế, `deletionTimestamp` và các quota objects chồng lấn.
- Khi đã xóa Pod/Job, có thể cần chờ reconciliation trước khi quota được giải phóng.
- Không thực hiện nhiều lệnh create chạy song song theo giả định mọi request đều đọc một snapshot cố định; Kubernetes admission xử lý concurrency và quota updates theo semantics riêng.

### 11.7. Namespace có quyền không bằng nhau

ResourceQuota/LimitRange có thể được **platform owner** quản lý; developer chỉ có quyền tạo Pod/Deployment mà không được thay quota. Đây là thiết kế hợp lý cho multi-tenant clusters. Nếu gặp `Forbidden` khi `kubectl apply resourcequota`, không chuyển sang cluster-admin kubeconfig dùng chung; lập yêu cầu điều chỉnh ngân sách kèm số liệu Pod requests, replicas, peak và rollout headroom.

## 12. Capacity planning: từ một Pod đến Deployment và HPA max

### 12.1. Tính footprint hiệu quả của một Pod

Đối với Pod có regular containers chạy cùng lúc, bắt đầu bằng:

\[
R_{cpu,pod}\approx\sum_{i=1}^{n}R_{cpu,container_i}
\]

\[
R_{mem,pod}\approx\sum_{i=1}^{n}R_{mem,container_i}
\]

Sau đó xét **init containers (theo effective resource rules), restartable sidecars, Pod overhead và những tính năng version-specific**. Công thức tổng đơn giản **chỉ phù hợp** cho regular containers, không phải một mô tả đủ cho mọi Pod.

Ví dụ:

~~~text
App:
  requests.cpu = 200m
  requests.memory = 128Mi

Sidecar:
  requests.cpu = 50m
  requests.memory = 32Mi

Pod dự kiến (chưa tính init/overhead):
  requests.cpu = 250m
  requests.memory = 160Mi
~~~

### 12.2. Tính số replicas theo quota hiện có

Giả sử namespace không có workloads khác:

~~~text
ResourceQuota.requests.cpu    hard=2
ResourceQuota.requests.memory hard=2Gi
ResourceQuota.pods            hard=10

Mỗi Pod requests.cpu=250m, requests.memory=160Mi

Theo CPU requests:  floor(2000m / 250m) = 8 Pods
Theo memory:        floor(2048Mi / 160Mi) = 12 Pods
Theo pods count:    10 Pods

Giới hạn thực theo ba quota keys này: min(8, 12, 10) = 8 Pods
~~~

Đây là **ước lượng giới hạn quota**, chưa xét CPU/memory **limits quota**, workloads khác, init/overhead, namespace quota scopes, rolling update/headroom, scheduler/node capacity hay application SLO. Nếu `limits.cpu` đã hết ở 6 Pods, capacity theo quota chỉ còn 6 Pods dù requests cho phép 8.

### 12.3. Tính surge khi rolling update

Với Deployment replicas `N` và `maxSurge: S` (số tuyệt đối), trong rolling update số Pods có thể tăng tạm tới khoảng `N+S` theo Deployment semantics. Với `maxSurge` phần trăm, Kubernetes tính từ desired replicas theo quy tắc **làm tròn lên** số surge Pods cho phép.

Ví dụ:

~~~text
Deployment replicas: 6
maxSurge: 25% → ceil(6 × 0.25) = 2

Potential Pods during rollout ≈ 8
Pod request.cpu: 250m

Steady CPU request ≈ 6 × 250m = 1500m
Surge CPU request ≈ 8 × 250m = 2000m
~~~

Nếu ResourceQuota CPU requests hard=1600m, steady state còn chạy được nhưng **surge Pod đầu tiên có thể quota reject**. Cách khắc phục có thể là tăng quota/node headroom, giảm maxSurge, hoặc đổi rollout strategy có kiểm soát `maxUnavailable` và availability SLO. Không xóa Pod đang phục vụ traffic thủ công để “giải phóng quota” trước khi đánh giá downtime.

### 12.4. Tính budget cho HPA maxReplicas

Nếu HPA có `minReplicas=3, maxReplicas=12`, Pod request 250m CPU:

~~~text
Steady ở minReplicas: 3 × 250m = 750m
Scale tới maxReplicas: 12 × 250m = 3000m
Vừa max HPA vừa rollout có thể cần thêm maxSurge headroom
~~~

Namespace requests.cpu hard=2 sẽ **không đủ** cho HPA max=12 ngay cả khi không có workload khác. Quota nên phản ánh budget thực được phê duyệt; nếu team không được cấp 3 CPU requests vì cluster/node cost, thiết kế lại HPA max, per-Pod footprint, autoscaling signal hoặc ứng dụng trước khi triển khai.

### 12.5. Kiểm đủ cả bốn ngân sách tính resources

Với CPU/memory quotas, bảng planning tối thiểu:

| Chỉ số | Per Pod | Peak Pods dự kiến | Budget cần trước headroom |
| --- | ---: | ---: | ---: |
| CPU requests | 250m | 8 | 2000m |
| Memory requests | 160Mi | 8 | 1280Mi |
| CPU limits | 500m | 8 | 4000m |
| Memory limits | 320Mi | 8 | 2560Mi |
| Pod count | 1 | 8 | 8 |

Đây là ví dụ số học, không là recommendation mặc định. Nếu có init containers/overhead/sidecar injection hoặc workloads khác cùng namespace, **tính lại từ effective PodSpec**, không lấy số trên bảng điền vào production.

### 12.6. Quota và scheduler là hai bảng capacity riêng

Một quyết định scale phải kiểm **hai cấp**:

1. Namespace quota: tổng số objects, requests/limits, storage requests còn budget không?
2. Cluster capacity: scheduler có nodes phù hợp với node affinity, taints, topology, resources, storage/network requirements không?

Thậm chí cả hai đạt, app còn có thể bị giới hạn bởi database, cache, queue, readiness, startup time hoặc network. **Quotas đủ ≠ throughput tăng; node đủ ≠ dữ liệu an toàn hoặc SLO đạt**.

## 13. Những ranh giới ResourceQuota không thay thế

### 13.1. ResourceQuota chỉ theo namespace, không tự chia cứng node

ResourceQuota mặc định là **namespaced policy**. Hai namespaces có requests.cpu quota 4 CPU mỗi namespace không có nghĩa cluster có 8 CPU sẵn sàng hoặc mỗi namespace được node riêng. Nếu cluster chỉ có 4 CPU allocatable cho workloads, cả hai namespace có thể cùng tạo Pods tới mức quota riêng, nhưng scheduler phải chọn những Pod có thể chạy trên nodes.

Muốn tenant isolation mạnh hơn có thể cần node pools, taints/affinity, admission, PriorityClass/preemption, quotas theo tenant ở hệ thống quản trị hoặc cluster riêng. Quota không phải security boundary cho network, Secrets hay Linux kernel.

### 13.2. Quota không ngăn mọi DoS

Giới hạn Pods/CPU/memory chưa đủ nếu workloads còn có thể:

- Tạo quá nhiều Kubernetes API requests hoặc liên tục thay đổi objects.
- Ghi stdout/stderr quá lớn gây áp lực log storage.
- Tạo lượng lớn connections/DNS requests, bão hòa downstream services.
- Chiếm network bandwidth hoặc storage IOPS mà Pod resources không giới hạn trực tiếp.
- Dùng `hostPath`, GPU/devices, cloud IAM/network egress sai policy.

Cần thêm **RBAC, Pod Security Standards, NetworkPolicy, API Priority and Fairness, workload concurrency controls, network policies, runtime/node resource monitoring và cloud budgets**. Quota là một thành phần trong mô hình multi-tenancy, không phải chính sách phòng thủ duy nhất.

### 13.3. Quota không đảm bảo fair sharing khi nhiều Pods đồng thời chạy

Requests/limits, cgroup shares/quota, Pod priority, QoS, node allocation và cluster contention mới quyết định hiệu quả runtime. ResourceQuota chủ yếu chặn API objects/resource budgets vượt hạn mức; nó **không liên tục re-throttle tất cả processes** để bảo đảm tổng CPU thực của namespace đúng bằng `requests.cpu hard`.

Một namespace có quota CPU requests=1 có thể đặt Pods requests tổng 1 nhưng CPU limits tổng 2 hoặc không có limits (nếu policy cho phép). CPU usage thực có thể vượt requests trong lúc node còn capacity. Đây **không tự là lỗi quota**.

### 13.4. Quota không tự cập nhật theo thời gian hoặc số nodes

Node pool scale out từ 3 lên 8 nodes **không tự tăng** quota namespace. Namespace vượt quota vẫn bị từ chối. Ngược lại, giảm node pool hoặc mất một Availability Zone không tự giảm hard trong ResourceQuota, nên API vẫn có thể nhận Pods không có chỗ chạy.

### 13.5. Quota không tự đảm bảo chi phí cloud

Ngay cả khi Pod CPU/memory quota giới hạn tổng requests, các thành phần khác có thể phát sinh chi phí: LoadBalancer Services, PVC/cloud disks, object storage, network egress, log retention, autoscaled nodes hoặc managed control plane. Cần quota theo đối tượng/storage phù hợp và billing budget alerts ở bên ngoài Kubernetes.

### 13.6. Quota không phải admission policy theo field tùy ý

ResourceQuota có thể đếm/tính những tài nguyên được hỗ trợ nhưng không mặc định diễn đạt:

~~~text
Chỉ cho dùng image từ registry nội bộ
Chỉ cho phép Service type ClusterIP
Cấm Pod mount Secret X
Bắt buộc runtimeClassName=sandboxed
Chỉ cho phép containers không privileged
Chỉ cho patch một field trong Deployment
~~~

Những yêu cầu đó cần Pod Security Admission, ValidatingAdmissionPolicy/webhooks và policy tooling theo platform. ResourceQuota chỉ là một lớp trong **admission policy stack**.

## 14. Case study 1 — Deployment áp dụng thành công nhưng một số replicas không xuất hiện

**Bối cảnh:** team có namespace quota `pods=6` và `requests.cpu=2`. Đang có bốn Pods khác với CPU requests tổng 1,2 CPU. Deployment mới cấu hình bốn replicas, mỗi Pod request 300m CPU.

### Tính toán

~~~text
Ban đầu:
  pods used = 4 / 6
  requests.cpu used = 1200m / 2000m

Pod #1 của Deployment:
  pods = 5, CPU requests = 1500m → trong quota

Pod #2:
  pods = 6, CPU requests = 1800m → trong quota

Pod #3:
  pods = 7 > 6 và CPU requests = 2100m > 2000m
  → quota reject (cả hai ngưỡng có thể cùng là nguyên nhân)

Pod #4:
  nếu chưa có Pod nào giải phóng thì cũng quota reject
~~~

Một Kubernetes controller có thể thử nhiều API requests theo thứ tự khác do concurrency; số học trên minh họa nguyên lý. **Kết quả** là Deployment object tồn tại, `spec.replicas=4` nhưng chỉ một phần Pods có thể được tạo do quota.

### Hướng xử lý

1. Đọc `ReplicaSet FailedCreate` và `describe quota`.
2. Phân biệt quota `pods` với `requests.cpu`; ở đây Pod thứ ba **vượt cả hai ngưỡng**. Không dự đoán chỉ một key bị báo trong error message; đọc thông báo thật.
3. Xác định bốn Pods hiện có thuộc owner nào, có thể thu hồi hợp lệ không.
4. Nếu cần cả bốn replicas, dự toán quota mới **ít nhất 8 Pods và CPU requests 2,4 CPU**, chưa tính rollout headroom/sidecars.
5. Kiểm node capacity/scheduler; quota mới không bảo đảm có nodes.
6. Triển khai điều chỉnh qua owner/GitOps sau approval, giám sát readiness và SLO.

**Bài học:** đừng coi `kubectl apply deployment successful` là bằng chứng quota đã chấp nhận **tất cả Pod replicas**.

## 15. Case study 2 — LimitRange mặc định làm requests lớn hơn dự kiến

**Bối cảnh:** ở môi trường local, một Pod không khai báo `resources` chạy ổn. Cluster shared có LimitRange điền CPU request=250m, memory request=256Mi mỗi container. Pod có main app và sidecar được mutating webhook thêm.

~~~text
Expected từ YAML main app: "không khai báo requests"
Actual sau admission:
  app:    cpu 250m, memory 256Mi
  proxy:  cpu 250m, memory 256Mi (nếu sidecar cũng nhận defaults)
Pod:     cpu 500m, memory 512Mi
~~~

Team tạo bốn Pods và gặp ResourceQuota `requests.cpu=1`:

~~~text
2 Pods × 500m = 1000m (hết quota)
Pods tiếp theo → ResourceQuota rejection
~~~

**Không phải scheduler hoặc runtime sử dụng quá CPU**; vấn đề là request mặc định cộng với sidecar khiến ngân sách khai báo tăng. Cách xử lý:

- Đọc **Final PodSpec** (nếu Pod được tạo), hoặc server-side dry-run/đánh giá admission nếu request bị chặn.
- Đặt requests phù hợp với workload đo được, đồng thời giữ yêu cầu min/max/ratio của LimitRange.
- Cấu hình sidecar requests/limits được duyệt, không tắt injection trái chính sách.
- Điều chỉnh quota có lý do nếu thực sự cần thêm capacity, kiểm cluster.

**Bài học:** defaulting làm cấu hình tài nguyên hiệu quả khác YAML do developer viết; quota tính **giá trị sau khi các cơ chế admission liên quan đã chạy**.

## 16. Case study 3 — Quota còn, nhưng Pod Pending vì nodes thiếu tài nguyên

**Bối cảnh:** namespace `analytics` có quota `requests.memory=16Gi`, `used=4Gi`. Một Pod mới request 8Gi RAM; tổng 12Gi nằm trong quota. Tuy nhiên cluster nodes chỉ còn tối đa 4Gi allocatable chưa được requests chiếm trên từng node phù hợp.

~~~text
ResourceQuota: 12Gi / 16Gi → Pod được API chấp nhận
Scheduler: không node nào còn 8Gi theo requests
Pod: Pending
Event: FailedScheduling / Insufficient memory
~~~

### Hướng xử lý

1. Không tăng quota memory vì hiện tại **không phải bottleneck**.
2. Kiểm Node allocatable, existing requests, node affinity/taints, storage topology.
3. Chọn node instance type phù hợp hoặc giảm memory request **nếu benchmark chứng minh hợp lý**.
4. Nếu cluster dùng node autoscaler, kiểm max pool/cloud quota/instance availability.
5. Theo dõi Pod scheduling và startup; chỉ sau khi Pod Ready mới có thêm application capacity.

**Bài học:** quota là điều kiện **cần ở API admission**, không phải bảo đảm **đủ chỗ trên một node**.

## 17. Case study 4 — HPA tăng replicas và bị quota ngăn

**Bối cảnh:** API service có HPA CPU target 60%, `maxReplicas=10`. Namespace quota CPU requests=2 CPU. App+sidecar request 250m mỗi Pod. Ban đầu sáu Pods dùng 1500m; traffic tăng, HPA đề xuất 10 Pods.

~~~text
HPA desired=10
Quota max theo requests.cpu: floor(2000m/250m)=8 Pods
Deployment spec.replicas có thể tăng 10
ReplicaSet chỉ có thể tạo tối đa 8 Pods nếu không có workload khác
~~~

Nếu còn workloads khác trong namespace, số HPA Pods có thể ít hơn 8. Nếu `pods`/limits quota thấp hơn, rào cản còn đến sớm hơn.

### Bài học

HPA không tự đặt trước quota theo `maxReplicas`. Khi thiết kế, quota cần budget cho peak và rollout; còn HPA target/behavior phải xét node capacity, workload readiness, database bottleneck và chi phí. Không nâng `maxReplicas` hoặc quotas không giới hạn chỉ để vượt peak chưa có capacity planning.

## 18. Case study 5 — StatefulSet không tăng được replicas vì PVC storage quota

**Bối cảnh:** StatefulSet có mỗi Pod một PVC 50Gi. Hiện có hai replicas, tổng `requests.storage=100Gi`. Namespace quota storage hard=150Gi. Team scale từ hai lên bốn.

~~~text
PVC ordinal #2 xin thêm 50Gi → tổng 150Gi, được chấp nhận
PVC ordinal #3 xin thêm 50Gi → tổng 200Gi, bị quota từ chối
~~~

StatefulSet có thể tạo thiếu Pod/PVC; ngay cả PVC được nhận cũng phải qua storage provisioning và binding. Không xóa PVC của ordinal cũ để giải phóng budget khi chưa có backup/retention plan; PVC data có thể là database state.

**Bài học:** quota CPU/memory không phải mọi thứ. Stateful workload có thêm **PVC object count và storage request budgets**, và dữ liệu bền vững phải được quản lý riêng.

## 19. Case study 6 — Quota vừa đủ lúc bình thường nhưng chặn rolling update

**Bối cảnh:** Deployment `replicas=4`, mỗi Pod request CPU 300m, quota CPU requests hard=1200m. Bốn Pods đang dùng đủ 1200m. Team thay image, Deployment `maxSurge=1`.

~~~text
Steady 4 Pods: 4 × 300m = 1200m / 1200m
Rolling update muốn tạo Pod thứ 5:
  5 × 300m = 1500m > 1200m
=> Pod mới có thể bị quota reject
~~~

Nếu strategy có `maxUnavailable` cho phép giảm bớt Pod cũ, rollout có thể tiến triển bằng cách giải phóng quota. Nhưng giảm old replicas có thể gây downtime nếu availability không đủ.

### Phương án

- Dự phòng quota cho surge và node capacity tương ứng.
- Hoặc chọn strategy phù hợp yêu cầu availability và giới hạn tài nguyên.
- Xác minh `progressDeadlineSeconds`, ReplicaSet Events, ready/available replicas.
- Không giải quyết bằng xóa thủ công ngẫu nhiên Pods trên production.

**Bài học:** capacity planning phải tính **đỉnh tạm thời do controller tạo trong rollout**, không chỉ steady-state.

## 20. Runbook vận hành quota và xử lý yêu cầu nâng hạn mức

### Bước 1 — Xác định triệu chứng thuộc giai đoạn nào

Phân biệt:

~~~text
API create/update bị từ chối?
  → Admission, ResourceQuota, LimitRange, RBAC, validating policy.

Deployment tồn tại nhưng thiếu Pods?
  → Xem ReplicaSet FailedCreate, quota, admission.

Pod tồn tại nhưng Pending?
  → Xem scheduler/node/storage constraints.

Pod Running nhưng crash/OOM/throttling?
  → Runtime limits, requests, app behavior.
~~~

Không chẩn đoán một lỗi `Forbidden: exceeded quota` bằng cách restart kubelet hoặc tăng node pool. Tương tự, đừng tăng namespace quota để chữa container `OOMKilled` nếu limit của container vẫn quá thấp.

### Bước 2 — Đọc mọi quota và LimitRange có hiệu lực

~~~bash
kubectl -n <NAMESPACE> get resourcequotas,limitranges
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> describe limitrange
~~~

Ghi từng `hard/used`, scopes/scopeSelectors, các giá trị defaultRequest/default/min/max/ratio và tài nguyên count objects. Kiểm không có quotas chồng nhau mà một quota khác vẫn chặn sau khi đã nới quota thứ nhất.

### Bước 3 — Đọc effective PodSpec và nguồn mutation

Kiểm app, sidecars, init containers, RuntimeClass overhead, Pod-level resources nếu version hỗ trợ, resource requests/limits của từng container, LimitRange defaulting và admission injections. Nếu Pod bị quota chặn trước khi object tồn tại, dùng **server-side dry-run trên cluster test** và thông báo từ API/ReplicaSet để suy footprint; không cần tạo một Pod độc hại hay tháo security controls.

### Bước 4 — Xác định tài nguyên nào chạm ngưỡng trước

Lập bảng:

| Quota key | Used hiện tại | Delta do workload | Used dự kiến | Hard | Đạt? |
| --- | ---: | ---: | ---: | ---: | --- |
| `pods` | 8 | +3 | 11 | 10 | Không |
| `requests.cpu` | 1600m | +600m | 2200m | 3 | Có |
| `requests.memory` | 3Gi | +768Mi | 3.75Gi | 4Gi | Có |
| `limits.cpu` | 3 | +1200m | 4.2 | 5 | Có |
| `limits.memory` | 5Gi | +1536Mi | 6.5Gi | 8Gi | Có |

Ở ví dụ này, **pods** là rào cản mặc dù CPU/memory budgets còn đủ. Số liệu minh họa không phản ánh một cluster cụ thể. Nếu có sidecar/init, lấy **delta hiệu quả** thay vì nhân sai `requests` của main container.

### Bước 5 — Kiểm downstream và scheduler capacity

Ngay cả khi cần nới quota, xác nhận scheduler/node capacity, PVC/StorageClass provisioning, pod placement, node autoscaler/quota cloud, app readiness và downstream saturation. Không cấp 100 CPU quota chỉ vì HPA đề xuất 100 Pods nếu cluster chỉ có vài node và database không xử lý được tải đó.

### Bước 6 — Tính cả surge, HPA peak và jobs đồng thời

Ngân sách nên có:

~~~text
Nhu cầu steady-state của ứng dụng
+ Đỉnh HPA/peak traffic được phê duyệt
+ Rollout surge / migration Pod tạm thời
+ Sidecars / RuntimeClass overhead / init stages
+ CronJob/Job concurrency, retries, terminal retention
+ Những workloads khác trong namespace
+ Một khoảng headroom nhỏ theo risk và cost policy
~~~

Đừng chỉ nhân replicas hiện tại rồi cộng 0% dự phòng. Nếu quota quá nhỏ, rollout thiếu capacity; nếu quá lớn, tenant có thể tiêu thụ tài nguyên vượt ngân sách mong muốn.

### Bước 7 — Quyết định thay workload hay thay quota

Lựa chọn phù hợp có thể là:

- **Sửa requests quá cao** theo benchmark và CPU/memory usage thực; đừng cố tình khai thấp hơn để “lách quota”.
- **Điều chỉnh limits** nếu đang làm app bị throttling/OOM, nhưng đánh giá quota, QoS và cost.
- **Sửa rollout strategy** để giảm surge nếu availability cho phép.
- **Giới hạn Job concurrency** hoặc cleanup Jobs/PVCs không còn cần thiết, nhưng không xóa dữ liệu production bừa bãi.
- **Nâng quota một hoặc vài keys chính xác** theo nhu cầu và tenant policy.
- **Tăng node/storage capacity** nếu quota không phải bottleneck; có thể phải làm cả hai.

### Bước 8 — Quản lý thay đổi qua nguồn trạng thái mong muốn

ResourceQuota/LimitRange thường được quản lý bằng platform IaC/GitOps. Sửa nguồn cấu hình, có owner/approval/rollout/rollback. `kubectl patch resourcequota` tạm thời có thể bị GitOps controller ghi đè hoặc gây drift; khi incident cần phối hợp owner trước khi chỉnh trực tiếp.

### Bước 9 — Quan sát sau khi thay đổi

~~~bash
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> get deployments,replicasets,pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> top pods --containers
~~~

Kiểm không còn quota rejection, Pods có thể được tạo, scheduler đặt được và Pods Ready; sau đó mới xem latency/error SLO. Nếu Pod Ready đủ nhưng application vẫn lỗi, không tiếp tục tăng quota theo cảm tính.

### Bước 10 — Hạ quota cẩn thận

Giảm `spec.hard` xuống thấp hơn `used` hiện tại **không đồng nghĩa Kubernetes sẽ tự xóa hoặc evict những Pod đang chạy**. Trong các cơ chế quota thông thường, các objects đã có có thể tiếp tục tồn tại, còn những lần tạo/tăng usage tiếp theo bị chặn cho tới khi used giảm đủ. Đừng coi giảm quota là công cụ kill switch hoặc reclaim CPU/memory runtime ngay lập tức.

Nếu cần thu hồi tài nguyên, làm theo lifecycle của owner (scale down, drain, cleanup Job/PVC hợp lệ) và đánh giá availability/data retention. Khi quota used/hard đã quá sát, một rollout/update vô hại cũng có thể gặp rejection.

### Bước 11 — Theo dõi permission và trách nhiệm tenant

Quyền sửa ResourceQuota/LimitRange hoặc namespace policy thuộc các admin/platform roles được kiểm soát. Team workload có thể xem quota/LimitRange (theo RBAC) và xin điều chỉnh qua ticket với bảng tính capacity. Không dùng “nâng quyền Kubernetes” như giải pháp cho ngân sách resource.

### Bước 12 — Đánh giá định kỳ

Rà soát quota mỗi khi:

- Triển khai HPA/VPA hoặc đổi CPU/memory requests.
- Thêm service mesh/telemetry/security sidecars.
- Đổi RuntimeClass, kernel/runtime overhead hoặc các tính năng Pod-level resources.
- Rollout thay strategy `maxSurge/maxUnavailable`.
- Tăng StatefulSet replicas/resize PVC hoặc chuyển StorageClass.
- Bổ sung Job/CronJob, tăng parallelism.
- Node pool capacity/cost/tenant count thay đổi.
- Các quotas/scopeSelectors mới hoặc GitOps policy được cập nhật.

## 21. Dashboard và cảnh báo hữu ích

| Nhóm | Tín hiệu cần quan sát | Mục đích |
| --- | --- | --- |
| Quota | `used/hard` theo từng resource | Biết key nào sắp hết ngân sách |
| Quota | Used/Hard ratio và headroom | Cảnh báo trước khi rollout/scale |
| Admission | `exceeded quota` và missing resource-field rejections | Phát hiện API creation failure |
| LimitRange | Defaulting/validation errors | Phát hiện manifest thiếu requests/limits hoặc vượt min/max/ratio |
| Controller | Deployment `spec.replicas` vs `readyReplicas` | Biết desired state chưa hội tụ |
| Controller | ReplicaSet `FailedCreate` events | Phát hiện Pods không được tạo |
| Scheduler | Pod `Pending`/`FailedScheduling` | Phân biệt node capacity/placement bottleneck |
| Kubelet/runtime | OOMKilled, CPU throttling, memory/ephemeral pressure | Tìm runtime/resource limit vấn đề |
| HPA | Desired/current replicas, scaling conditions | Kiểm autoscaling có đạt capacity thực không |
| Storage | PVC requests, Pending PVC, CSI errors | Kiểm storage quota khác capacity backend |
| Workload | CPU/memory actual usage và SLO | Hiệu chỉnh requests/limits đúng mức |
| Chi phí | Node hours, cloud storage, LoadBalancer, egress | Quota không phải toàn bộ billing budget |

Một mức cảnh báo `80% used/hard` chỉ có ý nghĩa khi xem **delta sắp tới**. Với quota hard=3 Pods, khi used=2 tức 66,7% nhưng Deployment mới muốn thêm hai replicas đã không đủ; với quota 100 Pods và delta +1, 80% có thể chưa khẩn. Thiết kế alert dựa trên **dự kiến peak/rollout + policy lead time** thay vì một ngưỡng số học chung.

### 21.1. Giám sát điều kiện “quota còn nhưng replica không tăng”

~~~text
HPA desiredReplicas tăng?
  ↓
Deployment spec.replicas tăng?
  ↓
ReplicaSet tạo Pod objects đủ?
  Không → Events admission/quota.
  Có
  ↓
Pods Scheduled/Running/Ready?
  Không → Scheduler, image, CSI, readiness.
  Có
  ↓
Service endpoints và application SLO đã cải thiện?
  Không → networking, traffic distribution, downstream bottleneck.
~~~

Đừng theo dõi chỉ quota `used/hard` mà bỏ qua `FailedCreate`. Một workload có thể đang **chạm quota liên tục**, controller retry và gây alarm, trong khi người vận hành chỉ thấy “namespace còn CPU thực tế”.

## 22. Câu hỏi tự kiểm tra

**1. ResourceQuota và LimitRange khác nhau thế nào?**  
ResourceQuota giới hạn **tổng ngân sách namespace** theo các key/scope đã đặt; LimitRange đặt default/min/max/tỷ lệ cho **từng container, Pod hoặc PVC** theo policy.

**2. Namespace còn 1 CPU quota requests, nhưng nodes còn 0 CPU theo scheduler. Tạo Pod request 500m có được không?**  
Pod có thể được API chấp nhận nếu quota và các admission khác cho phép, nhưng **Pending** nếu scheduler không tìm được node có capacity phù hợp.

**3. Node còn 10 CPU rảnh thực tế, quota requests.cpu còn 200m. Pod request 500m có thể được tạo không?**  
Thông thường bị **ResourceQuota admission từ chối**, vì request mới vượt quota, dù node có CPU nhàn.

**4. `requests.cpu=100m` có nghĩa container bị khóa ở tối đa 100m CPU không?**  
Không. Request là nhu cầu được scheduler/accounting xét; container có thể dùng CPU vượt request khi available và policy/limit cho phép.

**5. `limits.cpu=200m` có phải scheduler luôn reserve 200m CPU không?**  
Không. Scheduler thông thường dùng **requests**, còn limit liên quan enforcement runtime.

**6. `memory: 200m` có nghĩa 200MiB không?**  
Không. `m` là mili-unit theo quantity syntax; dùng `200Mi` hoặc `200M` theo mục tiêu bộ nhớ.

**7. `ResourceQuota.used.requests.cpu` có phải tổng CPU metric `kubectl top` không?**  
Không. Used là **resource requests đã được tính quota**, không phải utilization đo từ metrics pipeline.

**8. Tại sao Pod không ghi `resources` đôi khi vẫn có requests/limits?**  
LimitRange defaulting hoặc cơ chế admission/defaulting có thể điền giá trị. Kiểm PodSpec sau admission.

**9. Namespace có quota `requests.cpu` nhưng Pod không có request và không được default. Điều gì xảy ra?**  
Admission có thể từ chối vì thiếu `requests.cpu` để tính quota.

**10. LimitRange max.cpu=500m, quota requests.cpu còn 2 CPU. Container request 1 CPU có được tạo không?**  
Không nếu policy LimitRange áp đúng và max.cpu=500m, dù tổng quota còn đủ.

**11. LimitRange cho default limit 500m và defaultRequest 50m với maxLimitRequestRatio=4. Điều gì bất ổn?**  
Default values tạo ratio 10:1, vượt 4; Pod có thể bị policy từ chối khi defaults áp.

**12. `count/deployments.apps=3` có giới hạn tổng Pod replicas bằng 3 không?**  
Không. Nó đếm **Deployment API objects**, không phải replicas; cần thêm quota Pods/CPU/memory.

**13. Một Deployment `kubectl apply` thành công, sao chỉ có 2/5 Pods?**  
Deployment object được chấp nhận trước, còn ReplicaSet tạo Pods bất đồng bộ. Pod creations có thể bị quota/admission từ chối hoặc Pods không schedule/start/Ready; đọc ReplicaSet Events.

**14. Quota `pods` có tính mọi Pod đã Succeeded/Failed mãi mãi không?**  
Quota `pods` truyền thống tính Pods **chưa ở terminal phase**; object-count quotas cho Job/loại object khác có semantics riêng, cần dọn lifecycle phù hợp.

**15. Có thể lấy số CPU request từ một container chính khi Pod có sidecar không?**  
Không. Tính cả regular containers, init container semantics, runtime overhead và admission injection phù hợp.

**16. Init containers tuần tự có đơn giản cộng vào tất cả regular containers không?**  
Không. Effective resource accounting thường xét max giữa regular sum và từng init stage, với điều chỉnh cho native sidecars/overhead và version.

**17. Quota `requests.cpu=1` cho phép tổng CPU limits bằng 2 CPU không?**  
Có thể nếu không bị `limits.cpu` quota, LimitRange hay policy khác chặn; requests và limits là hai ngân sách khác nhau.

**18. HPA tự tăng ResourceQuota khi thấy CPU cao không?**  
Không. HPA đổi desired replicas qua Scale API; Pod creations vẫn chịu quota và scheduler.

**19. Vì sao sửa requests.cpu có thể khiến HPA CPU utilization thay đổi dù CPU usage không đổi?**  
HPA CPU utilization dùng CPU usage chia **CPU request**, nên thay mẫu số làm thay tỷ lệ.

**20. VPA tăng CPU requests có thể tạo tác động nào?**  
Pod replacement/resource update có thể vượt quota hoặc không fit node; tương tác HPA và availability cũng cần được kiểm.

**21. Vì sao phải dành quota headroom cho `maxSurge`?**  
Deployment có thể cần tạo Pods mới trước khi xóa Pods cũ; resource requests và Pod count tăng tạm.

**22. ResourceQuota còn budget nhưng PVC Pending. Nguyên nhân có thể là gì?**  
StorageClass/CSI provisioner/backend capacity/cloud quota/topology hoặc mount constraints; quota requests.storage chỉ là một tầng.

**23. `requests.storage` quota đo dung lượng file đang dùng trong PVC không?**  
Không trực tiếp. Nó thường tính **storage requested** bởi PVC, không phải số bytes ứng dụng đã ghi.

**24. `pods` quota còn 0, CPU quota còn 500m. Pod mới request 50m có được tạo không?**  
Không nếu Pod count đã đạt hard và scope áp dụng; tất cả quota keys liên quan phải thỏa.

**25. Hai ResourceQuota objects cùng namespace, một quota cho phép nhưng quota kia từ chối, request có được không?**  
Không. Yêu cầu phải thỏa **tất cả quota objects áp dụng**.

**26. `scope: Terminating` trong ResourceQuota có nghĩa Pod đã mang deletionTimestamp không?**  
Không nên hiểu như vậy. Scope này liên quan **Pod có `activeDeadlineSeconds`** theo semantics quota.

**27. BestEffort Pod có requests.cpu không?**  
Theo phân loại QoS truyền thống, BestEffort không có CPU/memory requests/limits. Defaulting requests/limits có thể biến nó thành Burstable.

**28. Guaranteed QoS có bảo đảm Pod không bao giờ bị evict không?**  
Không. Node pressure và những yếu tố khác vẫn có thể dẫn đến eviction/disruption.

**29. Quota CPU requests=2 CPU có nghĩa node pool đã dành riêng 2 CPU cho namespace không?**  
Không. ResourceQuota không cung cấp tài nguyên vật lý hoặc isolation node.

**30. Khi Pod báo `OOMKilled`, tăng ResourceQuota là giải pháp trực tiếp không?**  
Không. Phải xem runtime memory limit/usage/app behavior và node pressure; tăng quota chỉ giúp khi cần thay requests/limits mà quota cũ là rào cản.

**31. Khi ReplicaSet báo `FailedCreate: exceeded quota`, có nên debug `FailedScheduling` trước không?**  
Không. Pod chưa được tạo thì scheduler chưa có Pod đó để xếp; đọc quota/admission error trước.

**32. Quota `hard` giảm xuống dưới `used` có tự xóa Pod đang chạy không?**  
Không. Quota không là công cụ tự evict các objects đã tồn tại; những tạo/thay đổi làm tăng mức sử dụng tiếp theo có thể bị chặn.

**33. `ResourceQuota` có giới hạn hết các nguồn DoS/network/billing không?**  
Không. Cần network/egress controls, API rate controls, storage policies, cloud budgets, quotas ở tầng platform và monitoring.

**34. Tại sao `kubectl apply --dry-run=server` hữu ích trước khi tạo Pod?**  
Nó kiểm validation/admission phía API theo hỗ trợ mà **không lưu object**, giúp phát hiện nhiều lỗi quota/LimitRange an toàn; nhưng không reserve quota hay bảo đảm controller sẽ tạo toàn bộ future replicas.

**35. Nếu dry-run pass, Pod thật chắc chắn được tạo và Ready không?**  
Không. Quota/node capacity có thể thay đổi giữa dry-run và create; controller/scheduler/registry/CSI/readiness vẫn có thể thất bại.

**36. Vì sao một Namespace chứa cả CronJob và Deployment dễ chạm quota lúc cao điểm?**  
Job concurrency/retries có thể tạo Pods đồng thời với Deployment rollout/HPA scale; chúng dùng chung ngân sách quota cùng scope.

**37. Cần làm gì trước khi nâng quota cho một service mới?**  
Tính effective resource per Pod, max replicas/concurrency/surge, existing used, PVC storage, node capacity, cost/SLO; review và thay đổi qua owner/GitOps.

**38. Có nên giảm requests xuống rất thấp chỉ để thêm được Pods?**  
Không nếu không phù hợp usage thực. Làm vậy có thể khiến scheduler overpack nodes, thay HPA utilization và tăng latency/OOM/evictions.

**39. Việc xóa Pod của Deployment có luôn giải phóng quota lâu dài không?**  
Không. Deployment/ReplicaSet controller có thể tạo Pod thay thế theo desired state, tiếp tục sử dụng ngân sách; cần đổi desired workload theo quy trình.

**40. Vì sao phải quan sát cả `quota.used/hard` lẫn `readyReplicas`?**  
Quota cho biết room ở admission; readyReplicas cho biết capacity thực đã sẵn sàng. Hai chỉ số trả lời câu hỏi khác nhau.

## 23. Checklist cuối bài và tài liệu tham khảo

| Hạng mục | Câu hỏi hoặc điểm kiểm chứng |
| --- | --- |
| Đúng context/namespace? | `kubectl config current-context`, namespace đã xác minh |
| ResourceQuota đầy đủ? | Liệt kê **mọi** quota objects, `spec.hard`, `status.used`, scopes |
| LimitRange được hiểu? | `defaultRequest`, `default`, `min`, `max`, `maxLimitRequestRatio` |
| Requests rõ ràng? | CPU/memory requests phù hợp scheduler và HPA |
| Limits phù hợp? | CPU throttling và memory OOM được đánh giá theo SLO |
| Sidecar/init được tính? | Tổng regular containers, init stages, Pod overhead nếu có |
| Defaulting được xác minh? | PodSpec cuối cùng hoặc server-side dry-run |
| Pod count quota? | Phân biệt `pods` với `count/deployments.apps`/`count/jobs.batch` |
| Scope/quota overlap? | BestEffort/NotBestEffort, Terminating, PriorityClass và quotas chồng lấn |
| QoS được hiểu? | Guaranteed, Burstable, BestEffort, không coi là bảo đảm availability |
| Deployment có đủ budget? | Desired replicas + maxSurge + update/retry headroom |
| HPA có chỗ scale? | maxReplicas × resource footprint, quota và scheduler |
| VPA tương thích? | Request changes, quota/scheduler/HPA effects |
| Job/CronJob concurrency? | parallelism, retries, deadlines và history/TTL |
| StatefulSet storage? | volumeClaimTemplates, số PVC, requests.storage quota, CSI |
| Node capacity? | Scheduler allocatable, taints/affinity/topology, node autoscaler |
| Multi-tenant risk? | Không nhầm quota với security/network/kernel isolation |
| Admission errors? | `must specify`, `exceeded quota`, LimitRange validation |
| Controller errors? | ReplicaSet `FailedCreate`, Deployment spec vs ready |
| Scheduling errors? | Pod Pending, FailedScheduling, node fit |
| Runtime errors? | OOMKilled, CPU throttling, ephemeral storage evictions |
| Safe test? | Namespace riêng, `--dry-run=server` cho rejection cases |
| Change management? | Owner, GitOps, quota headroom, staged rollout, rollback |
| Monitoring? | Used/Hard + FailedCreate + Pending + Ready + SLO + costs |
| Cleanup an toàn? | Không xóa Pods/PVCs/namespace dùng chung để giải phóng quota |

Tài liệu tham khảo chính thức, cần đối chiếu với **Kubernetes version, admission plugins, runtime, StorageClass và cấu hình cluster thực tế**:

- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quota resources, object counts, scopes, admission behavior.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — defaulting, min/max và policy tương tác ResourceQuota.
- [Configure CPU and Memory Quotas for a Namespace](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/quota-memory-cpu-namespace/) — thực hành quota CPU/memory.
- [Configure Default CPU Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/cpu-default-namespace/) — LimitRange defaulting CPU.
- [Configure Default Memory Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/memory-default-namespace/) — LimitRange defaulting memory.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, scheduler và runtime.
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed/Burstable/BestEffort.
- [Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — RuntimeClass overhead và resource accounting.
- [Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/) — runtime handler và overhead.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSet, rolling update, maxSurge/maxUnavailable.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — requests CPU, HPA replicas và metrics.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — scheduler constraints ngoài quota.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — eviction khi tài nguyên node bị áp lực.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/PV, storage requests và provisioning.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — dynamic provisioning và topology.
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — parallelism, deadlines, retries và cleanup.
- [Priority and Preemption](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/) — PriorityClass và scheduling effects.
- [API Dry Run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) — server-side admission validation không persist objects.

**Kết luận:** ResourceQuota xét **ngân sách tổng của namespace theo các keys/scope**, còn LimitRange có thể **mặc định hóa và kiểm giá trị từng đối tượng** trước khi Pod được xét quota. CPU/memory `requests` ảnh hưởng cả scheduler, HPA và quota accounting; `limits` ảnh hưởng ngân sách quota và việc thực thi runtime, không phải phần CPU/RAM mà scheduler tự dành riêng theo limit. Một Deployment/HPA có thể đặt desired replicas thành công nhưng ReplicaSet bị **quota từ chối tạo Pod**, trong khi một Pod đã tạo có thể `Pending` vì thiếu node hoặc `OOMKilled` vì memory limit. Muốn workload mở rộng và cập nhật an toàn, cần tính **tổng effective resources của app/sidecar/init/overhead, tất cả quota hard/used, HPA peak, rollout surge, Job concurrency, PVC storage và node capacity**; kiểm bằng lab/dry-run, triển khai theo GitOps có owner và quan sát từ admission tới Pods Ready/SLO. **Nới quota đúng chỗ chỉ khi đã xác định chính xác quota là nút thắt, không dùng quota thay cho capacity planning hay bảo mật multi-tenant.**







