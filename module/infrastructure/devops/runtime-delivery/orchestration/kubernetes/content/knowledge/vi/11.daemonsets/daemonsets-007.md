# Phân biệt DaemonSet với Deployment và static Pod

Trong Kubernetes, việc “chạy một container trên node” có thể được thực hiện bởi nhiều mô hình nhưng **mục đích và nơi giữ trạng thái mong muốn khác nhau**. Một Deployment thường bảo đảm **N replica của một ứng dụng** trên cluster; DaemonSet hướng tới **một Pod trên mỗi node đủ điều kiện**; còn static Pod do **kubelet của một node** trực tiếp quản lý từ cấu hình cục bộ, không có controller cluster-level điều phối.

Ví dụ: một dịch vụ web cần ba bản sao không nhất thiết dùng ba node khác nhau, nên Deployment thường phù hợp. Một agent thu thập log cần hoạt động trên mọi worker node, nên DaemonSet phù hợp hơn. Còn các thành phần control plane trên một cụm do `kubeadm` dựng có thể được kubelet khởi động dưới dạng static Pod, kể cả khi API server chưa sẵn sàng.

Bài học thuộc chương **DaemonSet** trong lộ trình thực hành Kubernetes từ Pod, Deployment, Service tới networking, scheduling, RBAC, giám sát và khắc phục sự cố workload. Mục tiêu là chọn **đúng mô hình quản lý Pod** và vận hành dựa trên trạng thái mong muốn, thay vì chỉ so sánh hình thức các file YAML.

Sau bài học, bạn có thể:

- Phân biệt DaemonSet, Deployment và static Pod theo **nguồn desired state**, đơn vị nhân bản, scheduling, ownership, cập nhật và sự cố.
- Giải thích vì sao DaemonSet tự phản ứng khi node được thêm/xóa, còn Deployment không tự tăng replica theo số node.
- Đọc các yếu tố xác định **node đủ điều kiện** cho DaemonSet: node selector, node affinity, taints, tolerations, scheduler và khả năng chạy Pod.
- Hiểu static Pod, file manifest cục bộ và **mirror Pod** trong Kubernetes API; biết giới hạn quản lý static Pod bằng `kubectl`.
- Quan sát và cập nhật DaemonSet bằng `kubectl get/describe/rollout`; phân tích chỉ số `desiredNumberScheduled`, `numberReady` và `numberMisscheduled`.
- Thực hành so sánh DaemonSet và Deployment trên một nhóm node được gắn nhãn riêng, đồng thời xử lý an toàn tình huống agent thiếu trên một node.

## 1. Bảng so sánh ba mô hình

| Khía cạnh | **DaemonSet** | **Deployment** | **Static Pod** |
| --- | --- | --- | --- |
| Mục tiêu | Chạy một bản Pod trên **mỗi node đủ điều kiện** ở trạng thái ổn định | Duy trì **số replica mong muốn** của workload | Chạy Pod do **kubelet trên một node** quản lý trực tiếp |
| Desired state ở đâu? | `DaemonSet` object trong Kubernetes API | `Deployment` object trong Kubernetes API | File manifest cục bộ hoặc nguồn static Pod do kubelet được cấu hình theo dõi |
| Thành phần quản lý | DaemonSet controller, các thành phần scheduling/kubelet | Deployment controller → ReplicaSet controller → kubelet | **Kubelet**; không có Deployment/DaemonSet controller quản lý static Pod |
| Cách quyết định số Pod | Từ tập node thỏa điều kiện | Từ `spec.replicas`, có thể do HPA điều chỉnh | Từ cấu hình riêng của từng node; không tự có quy tắc mỗi node một Pod |
| Khi thêm node phù hợp | Controller thường tạo thêm Pod cho node mới | Không tự tăng replicas chỉ vì node mới xuất hiện | Không tự tạo Pod trên node mới trừ khi node đó có manifest tương ứng |
| Khi node biến mất | Trạng thái scheduling/Pod thay đổi; controller điều hòa theo node còn phù hợp | Controller duy trì tổng replica mong muốn, có thể tạo Pod thay thế trên node khác | Kubelet của node đó không còn chạy static Pod; không có controller tự đặt nó trên node khác |
| Scheduling | DaemonSet controller xác định node đích; **default scheduler** thường bind Pod bằng node affinity | Scheduler chọn node theo constraints của Pod | Kubelet chạy Pod **tại node cục bộ**, không dùng lịch trình Deployment |
| Cập nhật | `RollingUpdate` hoặc `OnDelete` của DaemonSet | Deployment `RollingUpdate` hoặc `Recreate` | Sửa manifest theo dõi bởi kubelet trên từng node |
| API object dùng để quản lý? | Có, có thể `kubectl apply/edit/rollout` | Có, có thể `kubectl apply/edit/rollout` | **Mirror Pod** có thể hiện trong API nhưng không phải nguồn desired state của static Pod |
| Ví dụ phù hợp | Node log agent, metrics collector, CNI/node networking agent, một số storage node plugins | API server ứng dụng, web frontend, backend, workers stateless | Thành phần control plane do kubeadm cấu hình, một số dịch vụ khởi động cấp node |
| Rủi ro chọn sai | Agent chạy trên quá nhiều node, quyền host cao, thêm node là thêm Pod | Không phủ đủ tất cả node khi ứng dụng cần thu thập log/node metrics | Khó cập nhật đồng loạt, không có rollout API, cấu hình lệch giữa node |

**Điểm cốt lõi:** “mỗi node một Pod” là **mục tiêu ở trạng thái hội tụ** của DaemonSet trên các node thỏa điều kiện, không phải một bất biến tuyệt đối từng mili-giây. Trong rolling update hoặc khi Pod đang `Terminating`, số Pod quan sát trên một node có thể tạm khác một; khi node không phù hợp hoặc thiếu capacity, có thể không có Pod đang chạy.

## 2. Sơ đồ ownership và vòng điều khiển

~~~mermaid
flowchart TD
    API["Kubernetes API server"] --> DSC["DaemonSet controller"]
    API --> DEPC["Deployment controller"]
    DSC --> DSP["Pod do DaemonSet quản lý trên node phù hợp"]
    DEPC --> RS["ReplicaSet"]
    RS --> DP["Pod do ReplicaSet quản lý"]
    DSP --> SCH["Scheduler / kubelet / container runtime"]
    DP --> SCH
    FILE["File static Pod trên node"] --> KL["Kubelet của node đó"]
    KL --> SP["Static Pod đang chạy"]
    KL -.->|"tạo mirror Pod khi API khả dụng"| MIRROR["Mirror Pod trên API server"]
    MIRROR -.-> API
~~~

### 2.1. Ownership của Pod

Trong Kubernetes API:

- Pod thuộc DaemonSet thường có `metadata.ownerReferences[0].kind=DaemonSet` và UID tương ứng.
- Pod thuộc Deployment thường **không trỏ trực tiếp** tới Deployment; nó trỏ tới **ReplicaSet**, và ReplicaSet trỏ tới Deployment.
- Mirror Pod tương ứng với static Pod **không biến kubelet thành DaemonSet/Deployment controller**. Mirror Pod là bản thể hiện để quan sát thông qua API, không phải Pod template do các workload controller tạo.

Không dựa vào prefix tên để xác định owner. UID, `ownerReferences` và nguồn manifest mới là bằng chứng đáng tin cậy.

### 2.2. Reconciliation giải thích hành vi “Pod xuất hiện lại”

Khi xóa một Pod DaemonSet trong cluster còn hoạt động, DaemonSet controller vẫn thấy trên node phù hợp đang thiếu Pod mong muốn, nên có thể tạo lại Pod. Khi xóa một Pod Deployment, ReplicaSet controller thấy tổng replica giảm và có thể tạo Pod mới ở node bất kỳ đáp ứng scheduling constraints. Còn khi xóa **mirror Pod** của static Pod, kubelet vẫn có manifest nguồn nên có thể tạo lại mirror Pod sau đó; thao tác API ấy **không xóa file static Pod trên node**.

Để tắt một agent đúng cách:

- DaemonSet: cập nhật hoặc xóa **DaemonSet**, hoặc chủ động thay đổi điều kiện node eligibility theo kế hoạch.
- Deployment: cập nhật/scale **Deployment**.
- Static Pod: chỉnh nguồn manifest mà kubelet đang theo dõi **trên node liên quan**, theo runbook của bản phân phối.

## 3. DaemonSet hoạt động theo tập node đủ điều kiện

DaemonSet không có trường `spec.replicas` như Deployment. Số Pod mong muốn xuất phát từ tập node mà template có thể áp dụng.

Ví dụ cluster có:

~~~text
node-a: linux, worker, nhãn telemetry=enabled
node-b: linux, worker, nhãn telemetry=enabled
node-c: linux, worker, không có nhãn telemetry
node-d: control-plane, taint NoSchedule riêng
~~~

Một DaemonSet có `nodeSelector: telemetry=enabled` hướng tới node-a và node-b. Nó không tự tạo Pod cho node-c nếu selector không khớp; node-d cũng không được chọn nếu thiếu nhãn và có thể bị chặn bởi taint. Sau khi thêm node-e có nhãn và điều kiện phù hợp, DaemonSet controller thường tạo Pod cho node-e **mà không cần chỉnh số replicas**.

### 3.1. NodeSelector và nodeAffinity

Ví dụ chỉ chạy trên Linux node đã được phê duyệt:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        observability.example.com/enabled: "true"
~~~

Đây là **đoạn Pod template**, không phải một manifest DaemonSet độc lập. Tất cả điều kiện `nodeSelector` cần khớp. Có thể dùng `nodeAffinity` để mô tả điều kiện phức tạp hơn, chẳng hạn lựa chọn trong nhiều nhãn. Khi thiết kế eligibility:

- Chọn nhãn node do đội quản trị kiểm soát; không giả định mọi node đều giống nhau.
- Tránh sửa label trên node production chỉ để làm một lab nếu chưa được phê duyệt.
- Nếu muốn agent chạy **chỉ trên worker node**, phải hiểu nhãn, taint và cấu hình control-plane của cluster; tên nhãn role không phải một tiêu chuẩn cứng cho mọi bản phân phối.
- Node label thay đổi có thể làm DaemonSet điều chỉnh tập Pod cần có; kiểm tra status và node được chọn sau thay đổi.

### 3.2. Taint và toleration quyết định khả năng được đặt Pod

Ngay cả khi node có nhãn phù hợp, taint có `NoSchedule` có thể ngăn Pod nếu Pod không có toleration tương ứng. DaemonSet controller **tự thêm một số toleration** để agent có thể hoạt động trong những điều kiện node mà workload thông thường không thích hợp.

Các toleration tự động điển hình gồm những key liên quan:

- `node.kubernetes.io/not-ready` và `node.kubernetes.io/unreachable` với hiệu ứng `NoExecute` (thường không đặt `tolerationSeconds`).
- `node.kubernetes.io/memory-pressure`, `node.kubernetes.io/disk-pressure`, `node.kubernetes.io/pid-pressure` với `NoSchedule`.
- `node.kubernetes.io/unschedulable` với `NoSchedule`.
- `node.kubernetes.io/network-unavailable` với `NoSchedule` khi Pod dùng `hostNetwork: true`.

**Các toleration này không tương đương chấp nhận mọi taint.** Ví dụ taint `node-role.kubernetes.io/control-plane:NoSchedule` hoặc taint riêng của tổ chức có thể cần toleration tường minh nếu yêu cầu chạy agent trên node đó. Không thêm `tolerations: [{operator: Exists}]` cho mọi taint mà không đánh giá phạm vi an toàn.

Toleration giúp Pod **được phép** schedule trên node có taint, không tự buộc nó phải đến node đó; vẫn cần node affinity/selector, đủ requests, phù hợp topology và cấu hình runtime.

### 3.3. DaemonSet controller và scheduler phối hợp

Với cơ chế scheduling thông dụng hiện đại:

1. DaemonSet controller xác định node phải có Pod.
2. Nó tạo Pod với **node affinity hướng tới node đích**.
3. Scheduler bind Pod tới node sau khi kiểm tra các yêu cầu scheduling.
4. Kubelet trên node chạy Pod và báo tình trạng.

Đừng mặc định controller luôn đặt `spec.nodeName` trực tiếp như static Pod. Pod DaemonSet vẫn chịu ảnh hưởng của scheduler, quota, admission, requests, affinity, một số taint và storage constraints.

### 3.4. Có nhất thiết đúng một Pod trên mỗi node?

Ở trạng thái ổn định, **một Pod cho mỗi node đủ điều kiện** là mục tiêu cơ bản. Nhưng:

- Node mới có thể chưa có Pod do scheduler hoặc registry chậm.
- Trong DaemonSet RollingUpdate có `maxSurge > 0`, Pod cũ và mới có thể tạm cùng tồn tại trên một node.
- Pod đang `Terminating` có thể chưa giải phóng tài nguyên.
- Các node không còn thỏa điều kiện có thể có Pod cũ trong quá trình dọn.
- Pod mới có thể ở `Pending`, `ImagePullBackOff` hoặc `CrashLoopBackOff`, khiến số **Ready** thấp hơn số **Desired**.

Vì vậy hãy đánh giá đồng thời **desired, current, ready, available, updated, misscheduled** và events; không chỉ đếm tổng Pod.

## 4. Deployment là mô hình theo tổng replica, không theo từng node

Một Deployment khai báo:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: app
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: app
          image: docker.io/library/nginx:stable-alpine
~~~

Deployment muốn **ba Pod tổng cộng**. Scheduler có thể chọn nhiều node hoặc đặt nhiều Pod trên một node tùy requests, nodeSelector/affinity, taints, topology spread constraints và tài nguyên sẵn có. Không có điều kiện mặc định “mỗi worker node đúng một Pod”.

### 4.1. Thêm node: DaemonSet khác Deployment ra sao?

Giả sử ban đầu có hai worker node đủ điều kiện:

| Trạng thái cluster | DaemonSet (trên mọi worker node phù hợp) | Deployment (`replicas: 3`) |
| --- | --- | --- |
| 2 node phù hợp | Hướng tới 2 Pod, mỗi node một Pod | Hướng tới 3 Pod tổng cộng |
| Thêm node thứ ba phù hợp | Hướng tới 3 Pod | **Vẫn 3 Pod** nếu replicas không đổi |
| Thêm node thứ tư phù hợp | Hướng tới 4 Pod | **Vẫn 3 Pod** nếu replicas không đổi |
| Một node lỗi | Controller theo node còn phù hợp và tình trạng Pod/node | Controller cố duy trì 3 Pod, có thể tạo thay thế ở node khác |

Deployment có thể dùng `podAntiAffinity` hoặc `topologySpreadConstraints` để **phân bố** replicas giữa các node, nhưng điều đó vẫn không chuyển nó thành mô hình tự nhân bản theo số node. Với HPA, Deployment có thể tăng/giảm replicas theo metrics, nhưng không mặc nhiên lấy số node làm mục tiêu.

### 4.2. Vì sao không dùng Deployment cho log agent trên tất cả node?

Vì khi số node thay đổi:

- `replicas=N` có thể không bằng số node đủ điều kiện.
- Ngay cả khi replicas bằng số node, scheduler không mặc định đảm bảo một Pod/node.
- Nếu một node được thêm, agent không tự xuất hiện ở đó chỉ vì cluster đã mở rộng.
- Nếu hai Pod agent cùng chạy trên một node và node khác không có, log hoặc node metrics có thể bị thiếu/thu trùng.

DaemonSet giải bài toán này trực tiếp bằng quan hệ **node đủ điều kiện → Pod cần có**.

### 4.3. Khi nào Deployment vẫn tốt hơn?

Ứng dụng web, API, consumer có khả năng xử lý công việc ở bất cứ node nào và thường cần autoscaling theo tải. Chúng nên quản lý theo số replica và điều kiện availability/rollout, không bắt buộc một instance trên mỗi node. Chọn DaemonSet cho dịch vụ ứng dụng thông thường có thể khiến số Pod tăng theo autoscaler node không liên quan đến nhu cầu của ứng dụng.

## 5. Static Pod: nguồn trạng thái mong muốn ở kubelet của từng node

**Static Pod** được tạo và điều hành trực tiếp bởi kubelet thông qua cấu hình cục bộ (thường là thư mục manifest do kubelet theo dõi). Nó **không** được quản lý qua Deployment/ReplicaSet/DaemonSet và **không** được scheduler phân bổ tới node khác.

Trong cụm dựng bằng `kubeadm`, các thành phần control plane như `kube-apiserver`, `kube-controller-manager` hoặc `kube-scheduler` thường được chạy dưới dạng static Pod. Ví dụ đường dẫn manifest thường gặp là `/etc/kubernetes/manifests`, nhưng **không phải quy ước bắt buộc cho mọi cluster**; nó tùy cấu hình kubelet và bản phân phối. Trong managed Kubernetes, control plane có thể do nhà cung cấp quản lý và không hiển thị như các Pod mà bạn có thể thao tác.

### 5.1. Kubelet giám sát manifest cục bộ

Kubelet có thể được cấu hình qua `staticPodPath` hoặc cơ chế tương ứng để đọc các manifest Pod. Khi file thay đổi, kubelet cố đưa trạng thái container tương ứng về cấu hình mới. Nếu file bị xóa khỏi nguồn theo dõi, kubelet xử lý việc dừng static Pod tương ứng. Quy trình này khác hẳn việc `kubectl apply -f` tạo Pod trên API server.

Ví dụ một **tệp mô tả static Pod** tối giản (chỉ minh họa, **không đặt trên node sản xuất**):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: local-worker
  namespace: kube-system
spec:
  containers:
    - name: worker
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "while true; do echo heartbeat; sleep 60; done"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
~~~

File này chỉ trở thành **static Pod manifest** nếu được kubelet của node cấu hình theo dõi như nguồn static Pod. Tạo một tệp YAML bất kỳ trên laptop không tạo static Pod; ngược lại, gửi YAML qua `kubectl apply` tạo **API-managed Pod**, không phải static Pod.

### 5.2. Mirror Pod là gì?

Nếu kubelet có thể kết nối Kubernetes API server, nó thường tạo một **mirror Pod** để phản ánh static Pod trong API, giúp người vận hành xem trạng thái bằng `kubectl`. Mirror Pod có thể mang tên dạng:

~~~text
local-worker-<node-name>
kube-apiserver-<control-plane-node-name>
~~~

Mirror Pod thường có annotation `kubernetes.io/config.mirror` để nhận biết bản phản chiếu. **Mirror Pod không phải nơi cấu hình chính**: nó có thể bị xóa khỏi API, nhưng kubelet vẫn nhìn thấy manifest local và có thể tạo lại mirror Pod. Thay image bằng `kubectl set image deployment/...` không tác động được static Pod.

### 5.3. Giới hạn của static Pod

Static Pod có những giới hạn quan trọng:

- Nó gắn với **một kubelet/một node**; không tự failover sang node khác nếu node hỏng.
- Không được quản lý bằng rollout API của DaemonSet/Deployment; đồng bộ bản phát hành giữa nhiều node phải dựa vào cấu hình node và quy trình riêng.
- Không dùng được những tham chiếu phụ thuộc API object như **ServiceAccount, ConfigMap và Secret** theo cách Pod API-managed thông thường dùng; static Pod phải có đủ cấu hình không dựa vào các đối tượng đó.
- Nó không nhận ownership/lifecycle từ ReplicaSet/DaemonSet; khả năng quan sát thông qua mirror Pod phụ thuộc kết nối và trạng thái API server.
- Các thay đổi thủ công trên thư mục static Pod có thể ảnh hưởng trực tiếp tới control plane và yêu cầu quyền trên node; **không dùng như một bài lab ghi file nếu không có cụm thử nghiệm cô lập**.

Một điểm nổi bật: kubelet có thể khởi chạy static Pod cần thiết để dựng control plane **trước khi API server sẵn sàng**, miễn là kubelet/runtime/node đáp ứng các điều kiện của manifest. Đây là lý do mô hình này hữu ích cho bootstrapping. Tuy vậy, việc control plane có thể hoạt động khi mất API không có nghĩa mọi tính năng ứng dụng và lưu trữ đều hoạt động độc lập với API.

### 5.4. Không có “một static Pod trên mỗi node” nếu không tự phân phối manifest

Nếu bạn muốn cùng một local agent chạy trên tất cả node bằng static Pods, phải bảo đảm:

1. Manifest tương ứng có mặt trên từng node.
2. Image/credential/config được phân phối thống nhất tới từng node.
3. Node thêm mới cũng nhận manifest.
4. Update và rollback được phối hợp qua từng node.
5. Trạng thái và lỗi được thu thập tập trung.

DaemonSet đã giải quyết phần lớn bài toán đồng bộ node coverage đó ở tầng Kubernetes API; static Pod được dành cho những tình huống có lý do rõ ràng để kubelet tự khởi động độc lập.

## 6. Chọn mô hình theo tình huống

| Nhu cầu thực tế | Mô hình thường phù hợp | Lý do / rủi ro |
| --- | --- | --- |
| Thu thập log của mọi node Linux được gắn nhãn quản lý | **DaemonSet** | Tự phủ node mới phù hợp, có rollout và quan sát status |
| Node exporter cung cấp metrics máy chủ | **DaemonSet** | Một agent/node phù hợp; kiểm soát host permissions |
| Plugin mạng hoặc storage node plugin cần hiện diện trên các node | **DaemonSet** trong nhiều thiết kế | Phù hợp nhân bản theo node, nhưng thường cần quyền host cao và taint tolerations |
| Website hoặc API cần 3–20 replicas theo tải | **Deployment** | Replica count, HPA, availability và rollout theo workload |
| Queue consumer phân phối công việc, không cần mỗi node một bản | **Deployment** hoặc controller khác theo semantics ứng dụng | Tối ưu theo tải chứ không theo số node |
| Thành phần control plane cần bootstrapping trước API server | **Static Pod** trong cụm dùng kubelet control-plane manifests | Kubelet local có thể khởi chạy độc lập với API |
| Một tiến trình thử nghiệm chạy trên đúng một node, cần controller API | Pod/Deployment với node affinity tùy mục đích | Static Pod không tự là lựa chọn tốt chỉ vì “một node” |
| Mỗi node chỉ cần chạy tác vụ một lần rồi kết thúc | Cân nhắc **Job** hoặc operator chuyên dụng | DaemonSet được thiết kế cho Pod lâu dài, không phải batch “run once” bảo đảm hoàn tất |
| Database cần dữ liệu ổn định theo replica | Thường **StatefulSet** | DaemonSet không tự tạo PVC riêng/ordinal theo database replica |

**Tránh đồng nhất “system agent” với “bắt buộc privileged”.** Nhiều DaemonSet node-level cần `hostPath`, `hostNetwork` hoặc quyền cao, nhưng mức quyền phải xuất phát từ nhu cầu thật của agent. Pod thu thập metrics ở tầng ứng dụng có thể không cần truy cập host filesystem hay socket runtime.

## 7. Ví dụ manifest DaemonSet: một Pod trên mỗi node được chọn

Ví dụ này chỉ chạy trên node có nhãn `demo.example.com/daemonset-lab=enabled`. Container in timestamp để chứng minh nó hoạt động, không truy cập hostPath, không dùng quyền privileged và không cần gọi Kubernetes API:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-sampler
  namespace: ds-compare-lab
  labels:
    app: node-sampler
spec:
  selector:
    matchLabels:
      app: node-sampler
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  template:
    metadata:
      labels:
        app: node-sampler
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        demo.example.com/daemonset-lab: enabled
      terminationGracePeriodSeconds: 20
      containers:
        - name: sampler
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command:
            - sh
            - -c
            - 'while true; do date; sleep 60; done'
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

### Giải thích các trường

| Trường | Vai trò |
| --- | --- |
| `kind: DaemonSet` | Tạo controller điều hòa Pod theo node phù hợp |
| `spec.selector.matchLabels` | Chọn Pod thuộc DaemonSet; cần khớp label trong Pod template |
| `spec.template.metadata.labels` | Nhãn của Pod do controller tạo |
| `spec.template.spec.nodeSelector` | Giới hạn node đủ điều kiện |
| `updateStrategy` | Quy định cách thay Pod trên các node khi template đổi |
| `automountServiceAccountToken: false` | Không tự mount token API vào container không cần gọi Kubernetes API |
| `resources.requests` | Yêu cầu để scheduler xét dung lượng node |
| `resources.limits` | Giới hạn tài nguyên container theo cấu hình |

Không có `spec.replicas` vì DaemonSet tính desired từ node eligibility. Cũng không cần `Service` riêng cho agent chỉ in log: nó không lắng nghe một cổng dịch vụ. Nếu ứng dụng cần truy cập network tới agent theo node, thiết kế Service/hostNetwork/ports nên được phân tích riêng, không coi việc tạo DaemonSet tự sinh endpoint Service.

## 8. So sánh DaemonSet và Deployment trong cùng bài lab

Một Deployment tương đương dùng cùng image, nhưng đặt `replicas: 1`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: worker-sampler
  namespace: ds-compare-lab
  labels:
    app: worker-sampler
spec:
  replicas: 1
  selector:
    matchLabels:
      app: worker-sampler
  template:
    metadata:
      labels:
        app: worker-sampler
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        demo.example.com/daemonset-lab: enabled
      containers:
        - name: sampler
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "while true; do date; sleep 60; done"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Giả sử ban đầu **một** node được chọn, kết quả có thể là một Pod DaemonSet + một Pod Deployment trên node đó. Khi thêm nhãn cho **node thứ hai**, DaemonSet tăng `desiredNumberScheduled` từ 1 lên 2 và tạo Pod cho node thứ hai. Deployment vẫn duy trì **một replica**; nó không tự tăng thành hai vì số node đã thay đổi.

Đây là phép thử đơn giản nhất để phân biệt hai mô hình mà không cần chỉnh hạ tầng autoscaling hoặc Service.

## 9. Bài thực hành có kiểm soát: chọn node, triển khai và đối chiếu

### 9.1. Phạm vi an toàn

Lab yêu cầu cluster thử nghiệm có `kubectl`, quyền tạo namespace/DaemonSet/Deployment, có ít nhất một node worker sẵn sàng và image BusyBox kéo được. Nếu muốn chứng minh hành vi **node mới phù hợp → DaemonSet tăng Pod**, cần **hai node có thể schedule** và quyền thay đổi node labels được cấp phép.

**Không sửa nhãn node trên cluster production hoặc node dùng chung nếu chưa được phê duyệt.** Nếu bạn chỉ có quyền đọc node, có thể tham khảo phần quan sát DaemonSet hiện hữu và bỏ qua bước gắn nhãn. Bài lab không yêu cầu chỉnh kubelet, node filesystem, taints hay static Pod manifests.

Xác định context và node:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl describe node <NODE_A>
~~~

Thay `<NODE_A>` bằng **node worker được phép sửa**. Nếu cluster chỉ có control-plane node bị taint riêng, DaemonSet trong bài lab có thể không được schedule; cần worker thử nghiệm hoặc quy trình/permission phù hợp, **không tự thêm toleration cho mọi taint để lách**.

### 9.2. Gắn nhãn một node đã được phê duyệt

Trước hết bảo đảm khóa label `demo.example.com/daemonset-lab` **chưa thuộc cấu hình quan trọng nào**. Không dùng `--overwrite` đối với nhãn có sẵn của tổ chức.

~~~bash
kubectl label node <NODE_A> demo.example.com/daemonset-lab=enabled
kubectl get nodes -l demo.example.com/daemonset-lab=enabled
~~~

Ghi nhớ **node nào bạn đã thêm nhãn** để cuối bài gỡ đúng nhãn đó. Nếu không có quyền `patch` node, Kubernetes sẽ từ chối; điều đó không có nghĩa DaemonSet lỗi.

### 9.3. Tạo namespace và hai workload

~~~bash
kubectl create namespace ds-compare-lab
~~~

Lưu hai manifest ở mục 7 và 8 lần lượt thành `daemonset-demo.yaml` và `deployment-demo.yaml` trên máy quản trị, sau đó:

~~~bash
kubectl apply -f daemonset-demo.yaml
kubectl apply -f deployment-demo.yaml
kubectl -n ds-compare-lab get daemonset,deployment,pods -o wide
kubectl -n ds-compare-lab rollout status daemonset/node-sampler --timeout=180s
kubectl -n ds-compare-lab rollout status deployment/worker-sampler --timeout=180s
~~~

Kỳ vọng nếu node A không bị taint chặn và đủ capacity:

~~~text
DaemonSet node-sampler: desired=1, ready=1
Deployment worker-sampler: replicas=1, ready=1
Pod DaemonSet được đặt trên node A
Pod Deployment có thể được đặt trên node A
~~~

Nếu lệnh rollout timeout, kiểm tra scheduler, image registry và node conditions trước khi gán nguyên nhân cho controller.

### 9.4. Quan sát ownerReferences và node placement

~~~bash
kubectl -n ds-compare-lab get pods -o wide
kubectl -n ds-compare-lab get pods -l app=node-sampler \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,OWNER:.metadata.ownerReferences[*].kind,READY:.status.containerStatuses[*].ready'

kubectl -n ds-compare-lab get pods -l app=worker-sampler \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,OWNER:.metadata.ownerReferences[*].kind'
~~~

Trong kết quả, Pod của `node-sampler` có owner `DaemonSet`; Pod của `worker-sampler` có owner `ReplicaSet`. Xem UID và owner reference đầy đủ:

~~~bash
kubectl -n ds-compare-lab get pod <DAEMONSET_POD_NAME> -o yaml
kubectl -n ds-compare-lab get pod <DEPLOYMENT_POD_NAME> -o yaml
~~~

### 9.5. Tăng số node đủ điều kiện, không tăng replicas Deployment

Nếu có node thứ hai `<NODE_B>` được phép thay đổi nhãn:

~~~bash
kubectl label node <NODE_B> demo.example.com/daemonset-lab=enabled
kubectl get nodes -l demo.example.com/daemonset-lab=enabled
kubectl -n ds-compare-lab get daemonset node-sampler -o wide
kubectl -n ds-compare-lab get deployment worker-sampler
kubectl -n ds-compare-lab get pods -o wide
~~~

Kỳ vọng sau controller reconciliation:

| Workload | Với 1 node đủ điều kiện | Với 2 node đủ điều kiện |
| --- | ---: | ---: |
| DaemonSet `node-sampler` | Desired 1 | Desired 2 |
| Deployment `worker-sampler` | Replicas 1 | **Vẫn replicas 1** |

Pod DaemonSet thứ hai chỉ đạt Running/Ready nếu scheduler, runtime và node resources đáp ứng. Deployment có thể nằm trên A hoặc B tùy scheduling; việc thay node label không buộc nó chuyển Pod đang chạy ngay lập tức.

Theo dõi có thể dùng:

~~~bash
kubectl -n ds-compare-lab get daemonset node-sampler -w
~~~

Nhấn `Ctrl+C` khi đã thấy trạng thái hội tụ.

### 9.6. Đọc bộ chỉ số chuyên biệt của DaemonSet

~~~bash
kubectl -n ds-compare-lab get daemonset node-sampler \
  -o custom-columns='NAME:.metadata.name,DESIRED:.status.desiredNumberScheduled,CURRENT:.status.currentNumberScheduled,READY:.status.numberReady,AVAILABLE:.status.numberAvailable,UPDATED:.status.updatedNumberScheduled,MISSCHEDULED:.status.numberMisscheduled'

kubectl -n ds-compare-lab describe daemonset node-sampler
kubectl -n ds-compare-lab get events --sort-by=.lastTimestamp
~~~

Giải thích:

- `desiredNumberScheduled`: số node **nên có** Pod DaemonSet theo eligibility.
- `currentNumberScheduled`: số node đủ điều kiện hiện có ít nhất một Pod DaemonSet.
- `numberReady`: số node có Pod DaemonSet Ready.
- `numberAvailable`: số node có Pod Available, có xét `minReadySeconds` nếu được cấu hình.
- `updatedNumberScheduled`: số node có Pod chạy template mới.
- `numberMisscheduled`: số node có Pod DaemonSet **nhưng không còn nên chạy Pod đó** theo điều kiện hiện tại.

Các giá trị này có thể lệch tạm thời trong update, khi node đổi nhãn hoặc Pod đang bị xóa. Không chỉ đọc `READY` từ lệnh `get ds` rồi suy nguyên nhân; xem events và Pod/node cụ thể.

### 9.7. Tái tạo một Pod DaemonSet để quan sát reconciliation

Lấy tên một Pod DaemonSet trong lab:

~~~bash
kubectl -n ds-compare-lab get pods -l app=node-sampler -o wide
kubectl -n ds-compare-lab delete pod <DAEMONSET_POD_NAME>
kubectl -n ds-compare-lab get pods -l app=node-sampler -w
~~~

Nếu node còn đủ điều kiện, DaemonSet controller thường tạo Pod thay thế ở node đó. Đừng nhầm hoạt động này với việc `kubectl rollout restart` hoặc controller bất ngờ tăng số replicas; đó là **reconciliation** để bảo đảm node coverage. Nhấn `Ctrl+C` dừng watch.

### 9.8. Dọn bài lab và trả node labels về trạng thái cũ

Xóa **namespace lab** sau khi xác nhận không có dữ liệu cần giữ:

~~~bash
kubectl delete namespace ds-compare-lab
~~~

Chỉ gỡ những label do **chính bài lab này thêm**, và chỉ trên node được phê duyệt:

~~~bash
kubectl label node <NODE_A> demo.example.com/daemonset-lab-
kubectl label node <NODE_B> demo.example.com/daemonset-lab-
~~~

**Không chạy dòng node B nếu bạn chưa từng gắn nhãn node B.** Nếu nhãn đã có trước bài lab, phải khôi phục giá trị ban đầu chứ không xóa. Việc xóa namespace không tự xóa node labels vì Node là tài nguyên cấp cluster.

## 10. Quan sát static Pod an toàn, không sửa manifest trên node

Trên các cụm do `kubeadm` quản lý, có thể có mirror Pod của control plane trong namespace `kube-system`:

~~~bash
kubectl -n kube-system get pods -o wide
~~~

Khi gặp Pod như `kube-apiserver-<NODE_NAME>` hoặc `kube-scheduler-<NODE_NAME>`, không kết luận chỉ từ tên; cần đọc annotation:

~~~bash
kubectl -n kube-system get pod <POD_NAME> -o yaml

# Nếu shell hỗ trợ quoting như Bash:
kubectl -n kube-system get pod <POD_NAME> \
  -o jsonpath='{.metadata.annotations.kubernetes\.io/config\.mirror}{"\n"}'
~~~

Mirror Pod do kubelet tạo thường có `metadata.annotations["kubernetes.io/config.mirror"]`. Xác nhận không có `ownerReferences` dạng DaemonSet/ReplicaSet, xem `spec.nodeName` và `metadata.annotations`.

**Nếu không thấy static Pod**: có thể cluster managed dùng control plane bên ngoài quyền quan sát, không cho quyền đọc namespace `kube-system`, hoặc thành phần được triển khai theo mô hình khác. Đừng tự truy cập file kubelet trên node hoặc tạo static Pod chỉ để có một kết quả giống ví dụ.

### Vì sao không nên thực hành xóa mirror Pod của control plane?

Xóa mirror Pod không phải cách cập nhật static Pod. Tùy thời điểm kubelet có thể tạo lại mirror; thao tác nhầm các thành phần control plane còn có thể gây mất khả năng quan sát, nhiễu sự kiện hoặc gián đoạn ngoài ý muốn nếu người vận hành tiếp tục sửa tệp local. Trong bài này, **chỉ quan sát**; không `kubectl delete` Pod hệ thống và không sửa `/etc/kubernetes/manifests` trên cluster đang dùng.

Để quản lý static Pod, phải làm theo **runbook của nền tảng** về manifest local, thứ tự thay đổi các node control plane, health check và rollback. Cách cập nhật đó không được thay thế bằng `kubectl rollout undo`.

## 11. DaemonSet rolling update khác Deployment rolling update

Cả DaemonSet và Deployment đều có `updateStrategy`/`strategy`, nhưng **đơn vị bảo vệ tiến độ khác nhau**:

- **Deployment** điều phối tổng replica của workload, với `maxSurge` và `maxUnavailable` thường mặc định `25%`, và tính phần trăm theo `spec.replicas`.
- **DaemonSet** điều phối Pod trên các node đủ điều kiện. Với `RollingUpdate`, mặc định thông dụng là `maxUnavailable: 1` và `maxSurge: 0`; các giới hạn tính theo tập node/DaemonSet Pods cần cập nhật. DaemonSet không có `spec.replicas`.

### 11.1. Một cấu hình cập nhật DaemonSet

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
~~~

Khi đổi `spec.template`, controller thay Pod dần trên các node để tiến tới version mới. `maxUnavailable: 1` cho phép ở một thời điểm có tối đa một Pod DaemonSet không khả dụng do tiến độ cập nhật theo quy tắc controller; nó **không bảo đảm node/ứng dụng khác không hỏng bất ngờ**.

Trong phiên bản Kubernetes hỗ trợ, `maxSurge > 0` có thể cho phép Pod mới chạy song song với Pod cũ trên cùng node, giúp tránh khoảng gián đoạn của node agent nếu node đủ capacity và ứng dụng cho phép hai bản chạy đồng thời. Với plugin dùng `hostPort` hoặc lock tài nguyên host duy nhất, chạy song song có thể bị chặn hoặc gây xung đột; không tăng surge nếu agent không hỗ trợ hai instance/node.

**Quy tắc phần trăm khác Deployment:** DaemonSet tính phần trăm `maxUnavailable` và `maxSurge` dựa trên số Pod/nodes mong muốn, với cách làm tròn phù hợp semantics DaemonSet (thường **làm tròn lên** cho giới hạn phần trăm). Trong khi đó, Deployment làm tròn **`maxSurge` lên** nhưng **`maxUnavailable` xuống**. Không bê nguyên cách tính Deployment sang DaemonSet mà không tra tài liệu đúng phiên bản cluster.

### 11.2. OnDelete không cập nhật Pod ngay khi template thay đổi

~~~yaml
spec:
  updateStrategy:
    type: OnDelete
~~~

Với `OnDelete`, khi thay Pod template, DaemonSet controller không tự thay tất cả Pod cũ ngay; những Pod được xóa sẽ được tạo lại theo template mới. Mô hình này có thể cần vận hành có kiểm soát ở những node nhạy cảm, nhưng tăng công việc quản lý và rủi ro lệch version nếu bỏ sót node.

### 11.3. Các lệnh rollout

~~~bash
kubectl -n <NAMESPACE> rollout history daemonset/<NAME>
kubectl -n <NAMESPACE> rollout restart daemonset/<NAME>
kubectl -n <NAMESPACE> rollout status daemonset/<NAME> --timeout=180s
kubectl -n <NAMESPACE> describe daemonset <NAME>
~~~

Chỉ dùng `rollout restart` trên DaemonSet thật khi hiểu ảnh hưởng: nếu đó là CNI, storage plugin hoặc agent thiết yếu, việc thay các Pod theo node có thể tác động networking/logging/storage. Với DaemonSet của hạ tầng, hãy tuân theo runbook và lịch bảo trì của cluster.

### 11.4. Static Pod không có rollout controller

Static Pod không có Deployment/DaemonSet controller đánh giá `maxSurge`/`maxUnavailable` trên toàn cluster. Việc thay manifest local trên nhiều node cần được lên kế hoạch bên ngoài, bao gồm kiểm tra health control plane, tránh thay đồng thời các thành phần tạo quorum hoặc API availability.

## 12. Troubleshooting: vì sao DaemonSet thiếu Pod trên một node?

Quy trình kiểm tra có thể bắt đầu hoàn toàn bằng lệnh đọc:

~~~bash
kubectl -n <NAMESPACE> get daemonset <NAME> -o wide
kubectl -n <NAMESPACE> describe daemonset <NAME>
kubectl -n <NAMESPACE> get pods -l app=<LABEL> -o wide
kubectl get nodes --show-labels
kubectl describe node <NODE_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

| Triệu chứng | Khả năng nguyên nhân | Cần kiểm tra |
| --- | --- | --- |
| `desiredNumberScheduled` thấp hơn số node | Node selector/affinity không khớp; node không được tính đủ điều kiện | `spec.template.spec.nodeSelector`, affinity, node labels và taints |
| Node có nhãn đúng nhưng không có Pod | Taint riêng không có toleration, admission/quota hoặc controller chưa reconcile | Node taints, `describe daemonset`, events |
| Pod được tạo nhưng `Pending` | Scheduler không bind do resource requests, affinity, taint hoặc quota | `describe pod`, `FailedScheduling`, node allocatable |
| Pod ở `ImagePullBackOff` | Image reference/registry auth/network từ node lỗi | Pod Events, imagePullSecrets, registry và runtime |
| Pod `Running` nhưng `Ready=False` | Readiness probe, config ứng dụng hoặc dependency | Conditions, logs, probe failures |
| Pod `CrashLoopBackOff` | App exit, permission, liveness, OOM hoặc cấu hình host | `lastState.terminated`, `logs --previous`, securityContext |
| `numberMisscheduled > 0` | Node trước đây phù hợp nay đổi nhãn/taint; Pod cũ chưa được dọn | Pod/node hiện tại, ownerReferences, deletionTimestamp |
| Chỉ thiếu trên control-plane node | Taint `node-role.kubernetes.io/control-plane:NoSchedule` hoặc policy riêng | Node taints và tolerations, không mặc định DaemonSet chạy mọi node |
| Pod agent không truy cập được `/var/log` | Không mount hostPath hoặc quyền filesystem/SELinux | volumeMounts, securityContext và quyền host |
| Cập nhật DaemonSet đứng giữa chừng | Pod mới chưa Ready, image/hostPort conflict, thiếu capacity, maxUnavailable | Status updated/ready, events, tài nguyên và port |
| Pod static hiện trong API nhưng không có ownerRefs | Có thể là mirror Pod, không phải Pod “mồ côi” của Deployment | `kubernetes.io/config.mirror` và cấu hình kubelet |
| Xóa mirror Pod nhưng nó xuất hiện lại | Kubelet vẫn giữ static Pod manifest | Kiểm tra nguồn local theo runbook, không xóa API lặp lại |
| Deployment Pod không phủ đủ các node | `replicas` cố định, scheduler không bảo đảm một Pod/node | Cân nhắc DaemonSet nếu mục tiêu thực là per-node agent |

### 12.1. Đừng nhầm Desired với Ready

Nếu DaemonSet `DESIRED=5`, `CURRENT=5`, `READY=4`, controller đã có Pod ở năm node phù hợp nhưng **một Pod chưa Ready**. Cần xác định Pod/node nào lỗi; tăng số node không tự giải quyết agent chưa Ready trên node cũ.

Nếu `DESIRED=4` nhưng bạn nhìn thấy 5 node, trước tiên xem node thứ năm có bị selector/taint loại trừ hay không. Không thể chỉ đếm node cluster rồi kết luận controller bị lỗi.

### 12.2. Static Pod và API server mất kết nối

Nếu một static Pod chạy trên node nhưng mirror Pod không có trên API, kubelet có thể không kết nối được API server hoặc không tạo được mirror do lỗi giao tiếp. Ngược lại, một mirror Pod hiển thị ở API không bảo đảm tiến trình tại node vẫn đang chạy nếu status đã cũ. Cần đối chiếu tình trạng kubelet/runtime, node và hệ thống log của bản phân phối.

Khi kiểm tra control-plane static Pods, tránh thao tác file manifest kiểu “copy/move tạm trong chính thư mục kubelet đang theo dõi” nếu không có runbook: kubelet có thể xử lý cả các file phù hợp trong thư mục và tạo hành vi ngoài ý muốn.

## 13. An toàn vận hành: node agent có quyền rất nhạy cảm

DaemonSet dùng để thu thập log, quản lý mạng hoặc storage thường phải tiếp cận máy chủ:

- `hostPath` mount thư mục host, ví dụ thư mục log, có thể đưa dữ liệu/credential từ node vào container.
- `hostNetwork` dùng network namespace của node, ảnh hưởng port binding và cách kiểm soát traffic.
- `privileged`, Linux capabilities và các socket của runtime có thể mở rộng quyền rất lớn.
- Tolerations toàn bộ taints có thể khiến agent chạy trên node hạ tầng nhạy cảm.
- Thay đổi agent trên toàn cluster có thể gây sự cố đồng loạt về networking, storage hoặc observability.

Vì vậy:

1. **Principle of least privilege:** chỉ cấp host access, capabilities và ServiceAccount RBAC thực sự cần thiết.
2. **Chọn node có chủ đích:** dùng labels, affinity và tolerations tường minh; không thêm toleration wildcard mặc định.
3. **Giới hạn tài nguyên:** Pod request/limit phù hợp để một agent/node không gây memory pressure trên tất cả node.
4. **Rollout có kiểm soát:** cấu hình maxUnavailable/maxSurge dựa trên mức độ quan trọng của agent; theo dõi per-node Ready.
5. **Xác minh image:** dùng registry tin cậy, digest được kiểm chứng và quy trình cập nhật an toàn.
6. **Giám sát node churn:** khi cluster autoscaler thêm node, DaemonSet tạo thêm Pod và tiêu thụ một phần capacity của node; tính chi phí agent khi sizing.
7. **Không sửa static Pod control-plane tùy tiện:** các manifest tại node là đầu vào bootstrap và có thể làm API mất khả dụng khi chỉnh sai.
8. **Phân quyền:** quyền `update/delete` DaemonSet hoặc thay node labels/taints có tác động rộng hơn một Pod thông thường; dùng RBAC và quy trình phê duyệt phù hợp.

### DaemonSet overhead khi autoscaling

Scheduler tính requests của các Pod DaemonSet có thể chạy trên node vào bài toán capacity; node autoscaler/provisioner cũng cần cân nhắc overhead của agent trên node mới. Ví dụ node có 2 GiB RAM allocatable không nên được coi toàn bộ 2 GiB dành cho Pod ứng dụng nếu còn CNI, log agent và kubelet/system daemons.

**HPA thông thường không scale DaemonSet theo replicas**, vì DaemonSet không có `spec.replicas` để điều chỉnh như Deployment. Nếu nhu cầu CPU/node agent thay đổi, cân nhắc scale tài nguyên node hoặc điều chỉnh thiết kế agent, thay vì cố “tăng replicas DaemonSet” trên mỗi node.

## 14. Câu hỏi tự kiểm tra

**1. Cluster có năm node phù hợp và thêm node thứ sáu. DaemonSet và Deployment 3 replica phản ứng thế nào?**  
DaemonSet thường tăng số Pod mong muốn từ năm lên sáu khi node mới đủ điều kiện; Deployment vẫn muốn ba replica nếu không có controller khác thay `spec.replicas`.

**2. Một Deployment có `replicas=4` chạy trên bốn node. Có bảo đảm mỗi node một Pod không?**  
Không. Đó là kết quả scheduling hiện tại, không phải invariant của Deployment. Muốn per-node coverage dùng DaemonSet.

**3. Vì sao DaemonSet có thể không chạy trên control-plane node?**  
Node có thể không khớp selector/affinity hoặc có taint riêng như `node-role.kubernetes.io/control-plane:NoSchedule` mà Pod không tolerate.

**4. DaemonSet Pod có `ownerReferences` tới đối tượng nào?**  
Thông thường tới DaemonSet. Pod Deployment thông thường trỏ tới ReplicaSet, không trực tiếp tới Deployment.

**5. DaemonSet có dùng kube-scheduler không?**  
Trong cơ chế thông dụng hiện đại, có. DaemonSet controller chỉ định node đích bằng node affinity và default scheduler thực hiện binding sau kiểm tra scheduling.

**6. Xóa một Pod DaemonSet nhưng DaemonSet còn tồn tại; chuyện gì xảy ra?**  
Controller sẽ cố tạo Pod thay thế cho node phù hợp để khôi phục trạng thái mong muốn.

**7. Static Pod có thể được sửa bằng `kubectl rollout restart daemonset/...` không?**  
Không. Nó được kubelet quản lý từ manifest cục bộ, không phải do DaemonSet controller điều phối.

**8. Mirror Pod là bản sao cấu hình để cập nhật static Pod không?**  
Không. Mirror Pod phục vụ quan sát qua API; nguồn desired state là cấu hình kubelet theo dõi trên node.

**9. Xóa mirror Pod rồi nó lại hiện ra; vì sao?**  
Kubelet vẫn quản lý static Pod từ nguồn local và có thể tạo lại mirror Pod khi API khả dụng.

**10. DaemonSet `desiredNumberScheduled=6` nhưng `numberReady=4` có phải chỉ bốn node phù hợp?**  
Không. Có sáu node cần Pod, nhưng chỉ bốn node có Pod Ready. Cần tìm Pod đang Pending/CrashLoop/Unready.

**11. Có nên dùng `maxSurge: 1` cho DaemonSet có cùng `hostPort: 9100` trên mọi node không?**  
Không nên mặc định. Hai Pod cùng node cùng dùng hostPort có thể xung đột; phải đánh giá khả năng song song của agent và update strategy.

**12. Một static Pod có thể tự chạy trên node B nếu node A hỏng không?**  
Không nhờ static Pod cơ bản. Nó gắn với kubelet của node A; để chạy trên node B cần manifest/automation tương ứng trên B.

**13. Vì sao `kubectl get daemonsets -A` có thể không thấy agent dù node có process đang chạy?**  
Agent có thể là static Pod, system daemon ngoài Kubernetes hoặc DaemonSet ở cluster/context khác. Cần kiểm tra kubeconfig/context và nguồn quản lý thực tế.

## 15. Bảng ghi nhớ và tài liệu tham khảo

| Nhu cầu | Công cụ / nơi xem |
| --- | --- |
| Một Pod/node đủ điều kiện | **DaemonSet** |
| N replica toàn cluster | **Deployment** |
| Pod do kubelet khởi động từ manifest local | **Static Pod** |
| Xem DaemonSet | `kubectl get daemonset -A` |
| Xem coverage/node placement | `kubectl get pods -n <NS> -o wide` |
| Xem trạng thái DaemonSet | `.status.desiredNumberScheduled`, `numberReady`, `numberMisscheduled` |
| Xem nguyên nhân thiếu Pod | `kubectl describe daemonset`, `kubectl describe pod`, `kubectl describe node` |
| Cập nhật DaemonSet | `kubectl rollout restart/status daemonset/<NAME>` |
| Xác định owner Pod | `.metadata.ownerReferences` |
| Nhận biết static mirror Pod | Annotation `kubernetes.io/config.mirror` |
| Nguồn static Pod | Cấu hình kubelet, thường là một thư mục manifest local |
| Thêm node → tự có agent | DaemonSet điều hòa khi node phù hợp |
| Ngăn một loại node chạy agent | Node selector, affinity và taints/tolerations phù hợp |

Tài liệu tham khảo chính thức:

- [DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — node eligibility, tolerations, scheduling và update strategy.
- [Perform a Rolling Update on a DaemonSet](https://kubernetes.io/docs/tasks/manage-daemon/update-daemon-set/) — thao tác cập nhật DaemonSet an toàn.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — replicas, ReplicaSet và rolling update.
- [Create Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/) — kubelet local manifest và mirror Pods.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — nodeSelector, node affinity.
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — giới hạn Pod placement và tolerations.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod status, termination và readiness.

**Tổng kết:** chọn **DaemonSet** khi số instance phải bám theo **node đủ điều kiện**; chọn **Deployment** khi cần **số replica workload theo tải và availability**; dùng **static Pod** cho trường hợp kubelet phải tự chạy một Pod từ cấu hình trên node, nhất là khởi động thành phần nền tảng. Mỗi mô hình có chủ sở hữu desired state khác nhau, nên cách cập nhật, chẩn đoán, khôi phục và giới hạn bảo mật cũng khác. Chọn đúng controller trước khi viết YAML là bước đầu tiên để vận hành Kubernetes an toàn và có thể giải thích.
