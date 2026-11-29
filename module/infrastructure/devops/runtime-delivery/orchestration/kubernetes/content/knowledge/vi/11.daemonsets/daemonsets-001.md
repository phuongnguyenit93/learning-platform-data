# Vai trò DaemonSet đối với tác vụ cần chạy trên các node phù hợp

Một cụm Kubernetes có nhiều worker node. Bạn cần một agent thu thập log hoặc metrics trên **mỗi node phù hợp**, kể cả những node vừa được thêm vào sau này. Nếu dùng Deployment với **replicas: 3**, ba Pod có thể được scheduler đặt trên ba node bất kỳ, hoặc nhiều Pod nằm cùng một node; khi cụm tăng lên năm node, Deployment không tự bảo đảm có một agent ở hai node mới. **DaemonSet** giải quyết bài toán khác: controller cố gắng duy trì **một Pod trên mỗi node đủ điều kiện**, và tự điều chỉnh số Pod khi tập node phù hợp thay đổi.

Bài học thuộc chương **DaemonSet** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Kiến thức này hỗ trợ vận hành Kubernetes từ Pod, Deployment và Service tới networking, lưu trữ, scheduling, RBAC và autoscaling. Trọng tâm là mô hình **trạng thái mong muốn (desired state)**, chọn node đúng phạm vi, cập nhật agent an toàn và chẩn đoán vì sao một số node có hoặc không có DaemonSet Pod.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Trình bày khác biệt giữa **DaemonSet**, **Deployment**, **StatefulSet** và **Job** theo đơn vị bảo đảm chạy workload.
- Giải thích DaemonSet controller xác định **node đủ điều kiện**, tạo Pod theo từng node và đối soát khi node được thêm, xóa hoặc đổi điều kiện phù hợp.
- Sử dụng **nodeSelector**, **nodeAffinity**, **tolerations** và ràng buộc hệ điều hành/kiến trúc để triển khai agent đúng nhóm node.
- Phân biệt tình huống node phù hợp về labels với node thực sự có thể **schedule và chạy Pod**.
- Đọc các trường status như **desiredNumberScheduled**, **currentNumberScheduled**, **numberReady**, **numberAvailable**, **updatedNumberScheduled** và **numberMisscheduled**.
- Hiểu chiến lược **RollingUpdate**, **OnDelete**, giới hạn **maxUnavailable/maxSurge** và lý do cần thận trọng khi cập nhật agent hạ tầng.
- Thiết kế agent theo nguyên tắc ít đặc quyền, đánh giá rủi ro **hostPath**, **hostNetwork**, service account, RBAC và tài nguyên node.
- Thực hành DaemonSet tối giản trên các node Linux đủ điều kiện; xác minh **mỗi node tối đa một Pod mong muốn** trong trạng thái ổn định và quan sát rollout.

## 2. DaemonSet là gì?

**DaemonSet** là tài nguyên Kubernetes ở API **apps/v1** điều khiển một tập Pod nhằm bảo đảm các node phù hợp có một bản sao của tác vụ. Không khai báo **spec.replicas** cho DaemonSet như Deployment. Số Pod mong muốn được suy ra từ **tập node đủ điều kiện**.

Một số tình huống điển hình:

- Agent thu thập **logs** ở node và chuyển tới hệ thống tập trung.
- Agent xuất **metrics** hoặc trạng thái host để theo dõi hạ tầng.
- Thành phần cần chạy ở node của một giải pháp **CNI** hoặc networking.
- Thành phần node-level của **CSI driver**, plugin thiết bị hoặc hệ thống quan sát.
- Daemon cục bộ phục vụ cache, vận hành hoặc bảo mật khi có lý do kỹ thuật rõ ràng.

Không phải mọi thành phần quan sát, logging hoặc network đều bắt buộc là DaemonSet. Một số collector, gateway, controller hoặc bộ lưu trữ trung tâm vẫn phù hợp với Deployment/StatefulSet. DaemonSet được chọn vì tác vụ **phải hiện diện gần từng node**, không đơn thuần vì nó “chạy ở nền”.

### 2.1. So sánh với các workload controller khác

| Controller | Desired state chính | Pod được bố trí thế nào? | Thường dùng cho |
| --- | --- | --- | --- |
| **Deployment** | Số replica mong muốn | Scheduler chọn node phù hợp cho từng Pod; không mặc định một Pod/node | API, web server, worker stateless |
| **DaemonSet** | Một Pod trên **mỗi node đủ điều kiện** | DaemonSet controller tạo Pod ứng với từng node; scheduler xử lý việc gán node | Logging, metrics, node agent, plugin |
| **StatefulSet** | Replica có danh tính/ordinal ổn định | Scheduler chọn node theo ràng buộc; danh tính Pod/PVC có quy tắc riêng | Workload có trạng thái và danh tính ổn định |
| **Job** | Hoàn thành một lượng công việc hữu hạn | Pod được tạo đến khi hoàn thành theo quy tắc Job | Batch task, migration một lần |
| **CronJob** | Chạy Job theo lịch | CronJob tạo Job, Job tạo Pod | Batch định kỳ |

Ví dụ: một API cần **ba bản sao để tăng throughput** nên thường dùng Deployment; một metrics exporter cần **một bản trên mỗi node Linux** thì phù hợp với DaemonSet.

### 2.2. “Một Pod trên mỗi node” có điều kiện

Phát biểu đầy đủ là **một Pod trên mỗi node phù hợp theo cấu hình và trạng thái hiện hành**, không phải mọi node trong cluster:

- Node có label/affinity đúng yêu cầu chưa?
- Node có được DaemonSet toleration các taint liên quan không?
- Node có thuộc OS/CPU architecture mà container image hỗ trợ không?
- Admission, resource quota, node capacity và runtime có cho Pod chạy không?
- Đang trong quá trình rolling update hoặc xóa/thay Pod không?

Trong rollout với **maxSurge** được cấu hình, một node có thể **tạm có nhiều hơn một Pod** của cùng DaemonSet. “Một Pod/node” mô tả desired coverage ở trạng thái ổn định, không phải ràng buộc bất biến mọi thời điểm.

## 3. DaemonSet controller đối soát như thế nào?

Khi node được thêm vào cluster, DaemonSet controller xem node đó có phù hợp với Pod template và các ràng buộc liên quan không. Nếu phù hợp và chưa có Pod DaemonSet cần thiết, controller tạo Pod. Khi node không còn đủ điều kiện hoặc Pod biến mất, controller cập nhật trạng thái và xử lý lại tập Pod.

~~~mermaid
flowchart TD
    A["DaemonSet apps/v1 tồn tại"] --> B["Theo dõi danh sách node"]
    B --> C{"Node đủ điều kiện theo lựa chọn và taints?"}
    C -->|Không| D["Không mong muốn Pod trên node này"]
    C -->|Có| E{"Đã có Pod của DaemonSet trên node?"}
    E -->|Chưa| F["DaemonSet controller tạo Pod cho node"]
    E -->|Có| G["Theo dõi Pod và trạng thái rollout"]
    F --> H["Scheduler/kubelet thực hiện lịch chạy và container"]
    H --> G
    G --> I["Đối soát Desired vs Current/Ready/Available"]
    I --> B
~~~

Kubernetes hiện đại thường dùng cách **DaemonSet controller chọn node đích và tạo Pod với node affinity ràng buộc tên node**, sau đó **default scheduler** bind Pod tới node đó. Vì vậy không nên diễn giải rằng DaemonSet luôn bypass scheduler hoặc tự chạy container trực tiếp trên node.

Việc có Pod object không bảo đảm container đang hoạt động:

~~~text
Node phù hợp -> Pod được tạo -> Scheduler bind -> Kubelet kéo image
             -> Container chạy -> Readiness phù hợp -> Pod Ready
~~~

Pod có thể Pending/ContainerCreating/ImagePullBackOff hoặc NotReady dù controller đã tính node đó cần một Pod. Đây là lý do phải phân biệt **desiredNumberScheduled**, **currentNumberScheduled** và **numberReady**.

### 3.1. Node được thêm hoặc bị loại

Giả sử có ba Linux worker node phù hợp:

~~~text
worker-a  -> agent-a
worker-b  -> agent-b
worker-c  -> agent-c
~~~

Khi thêm **worker-d** cũng đáp ứng điều kiện và có đủ tài nguyên, DaemonSet sẽ tạo thêm Pod phù hợp với **worker-d**. Nếu một node bị xóa khỏi cluster, số node mong muốn có thể giảm. Nếu nhãn hoặc taint của node thay đổi, node có thể ra/vào tập phù hợp, khiến controller phải điều chỉnh Pod.

Không có trường hợp DaemonSet “tăng replicas từ 3 lên 4” do người dùng scale thủ công như Deployment; số Pod mong muốn biến động theo tập node.

## 4. Manifest DaemonSet tối thiểu

Ví dụ DaemonSet chạy một reporter đơn giản trên những node Linux đủ điều kiện:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-reporter
  namespace: operations
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: node-reporter
  template:
    metadata:
      labels:
        app.kubernetes.io/name: node-reporter
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: reporter
          image: busybox:1.36
          command:
            - /bin/sh
            - -c
          args:
            - |
              while true; do
                echo "node agent is running"
                sleep 30
              done
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Các điểm quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| **apiVersion: apps/v1**, **kind: DaemonSet** | Khai báo workload controller theo node |
| **metadata.namespace** | DaemonSet và các Pod của nó thuộc namespace này |
| **spec.selector** | Chọn Pod do controller quản lý; phải khớp Pod template |
| **spec.template.metadata.labels** | Labels được đưa lên Pod tạo mới |
| **spec.template.spec.nodeSelector** | Giới hạn node đủ điều kiện bằng nhãn node |
| **spec.template.spec.containers** | Cấu hình tác vụ cần chạy trên mỗi node |
| **resources.requests/limits** | Giới hạn tác động đến capacity của node |

Với DaemonSet **apps/v1**, **spec.selector** là trường cần khai báo và không được thay tùy tiện sau khi DaemonSet đã tồn tại. Nhãn trong Pod template phải khớp selector; thêm nhãn ngoài selector thường được phép, nhưng không nên đổi những nhãn bắt buộc một cách không nhất quán.

Ví dụ này không dùng privileged, hostNetwork hay hostPath vì một reporter đơn giản không cần quyền truy cập sâu vào node. Agent production có thể cần thêm đặc quyền, nhưng phải chứng minh được từng quyền đó.

## 5. Node nào được xem là phù hợp?

Một DaemonSet có thể không cần chạy trên mọi node. Ví dụ các tác vụ sau có phạm vi khác nhau:

- Thu thập log ở mọi **Linux worker**.
- Export metrics chỉ trên node **GPU**.
- Chạy một network agent trên cả worker và một số control-plane node nếu được cho phép.
- Chạy agent đặc thù Windows trên **Windows worker**.
- Chạy plugin tương thích **amd64** trên node amd64, không chạy trên arm64 nếu thiếu image phù hợp.

Để xác định tập node, thường phối hợp **labels**, **nodeSelector**, **nodeAffinity** và **taints/tolerations**.

### 5.1. Dùng nodeSelector

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: amd64
~~~

Đoạn YAML trên yêu cầu **cả hai label** cùng khớp trên node. Node linux/arm64 sẽ không phù hợp. Nếu image có **multi-platform manifest** và agent hỗ trợ arm64, nên xem lại có thực sự cần khóa chặt kiến trúc hay không.

Không dùng tên hay vai trò node theo suy đoán; đọc node labels thật:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get nodes -l 'kubernetes.io/os=linux'
~~~

Node labels như **kubernetes.io/os** và **kubernetes.io/arch** mô tả OS/CPU architecture của node, không chứng minh mọi image/agent đều hỗ trợ platform đó.

### 5.2. Dùng required nodeAffinity

Nếu cần chọn một trong nhiều pool node:

~~~yaml
spec:
  template:
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: agent.example.com/pool
                    operator: In
                    values:
                      - monitoring
                      - observability
~~~

Đây là đoạn nằm trong **spec.template.spec** của DaemonSet. Nó yêu cầu node mang label pool tương ứng. Với nodeSelectorTerms, nhiều term có nghĩa OR giữa các term; bên trong một term, các requirement kết hợp theo AND.

**DaemonSet controller dùng ràng buộc node khi xác định node đủ điều kiện.** Khi tạo một Pod hướng tới node cụ thể, controller có thể thay đổi cách biểu diễn node affinity trên Pod được tạo để cố định tên node. Do đó, khi điều tra, nên đọc **nodeAffinity của DaemonSet template** cùng **Pod spec thực tế**, không ngạc nhiên khi chúng khác hình thức.

### 5.3. Preferred affinity và ranh giới “phù hợp”

**preferredDuringSchedulingIgnoredDuringExecution** là điều kiện ưu tiên dành cho scheduler, không phải cách bảo đảm chỉ một tập node được nhận DaemonSet Pod. Khi cần **loại node hoàn toàn**, dùng **nodeSelector** hoặc **required nodeAffinity** thích hợp.

Không dựa vào preferred affinity để tạo ranh giới bảo mật hoặc chắc chắn không chạy agent trên node ngoài ý định.

### 5.4. NodeSelector khác selector của Pod

Hai trường dưới đây chọn **những đối tượng khác nhau**:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: node-reporter
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
~~~

- **DaemonSet.spec.selector** chọn **Pod** theo labels.
- **Pod.spec.nodeSelector** chọn **Node** theo labels.

Nếu DaemonSet không tạo Pod ở các node Windows, lỗi có thể nằm ở nodeSelector. Nếu Pod template không khớp spec.selector, manifest có thể bị API từ chối ngay từ đầu.

## 6. Taints và tolerations: node đủ nhãn vẫn chưa chắc chạy được

Node có thể mang **taint** để ngăn hoặc ảnh hưởng việc scheduling những Pod không có toleration phù hợp:

~~~text
node-role.kubernetes.io/control-plane:NoSchedule
dedicated=infra:NoSchedule
node.kubernetes.io/memory-pressure:NoSchedule
~~~

Một DaemonSet agent cần chạy trên node có taint **dedicated=infra:NoSchedule** có thể cần toleration cụ thể:

~~~yaml
spec:
  template:
    spec:
      tolerations:
        - key: dedicated
          operator: Equal
          value: infra
          effect: NoSchedule
~~~

Đoạn trên **không cho phép agent vượt qua mọi taint**; nó chỉ tolerates taint được chỉ định. Nếu node còn một taint NoSchedule khác mà Pod không tolerates, Pod vẫn có thể bị chặn.

### 6.1. Tolerations được DaemonSet thêm tự động

Kubernetes thêm một số tolerations đặc biệt vào DaemonSet Pods nhằm hỗ trợ hoạt động của agent hạ tầng, chẳng hạn cho các tình huống node NotReady, Unreachable và một số node-pressure taints, cũng như **node.kubernetes.io/unschedulable**. Tổ hợp cụ thể phụ thuộc cơ chế DaemonSet và phiên bản Kubernetes; cần xem Pod thực tế để xác nhận.

**Không suy ra rằng DaemonSet tự động tolerates mọi taint**. Chẳng hạn taint do tổ chức tạo như **dedicated=infra:NoSchedule** thường phải khai báo riêng. Taint trên control-plane node **node-role.kubernetes.io/control-plane:NoSchedule** cũng không nên mặc định là DaemonSet nào cũng vượt qua được.

Một số agent hạ tầng **cần** chạy trên control-plane nodes. Quyết định đó phải được phê duyệt theo kiến trúc và bảo mật, không thêm toleration toàn cục chỉ vì muốn status Desired bằng tổng số node.

### 6.2. Cordon, drain và DaemonSet

**kubectl cordon** đánh dấu node không nhận Pod thường mới. DaemonSet Pod có cơ chế toleration dành cho node unschedulable, nên nó **có thể vẫn được đặt trên node đã cordon** tùy các điều kiện khác.

**kubectl drain** thường yêu cầu xử lý riêng DaemonSet Pod vì controller sẽ tiếp tục bảo đảm agent hiện diện trên node phù hợp. Cờ **--ignore-daemonsets** bỏ qua các DaemonSet-managed Pods trong quy trình drain, chứ không có nghĩa xóa chúng.

**Không thực hiện cordon/drain trong bài lab này**. Đây là thao tác ảnh hưởng toàn node và nhiều workload, không cần thiết để học selector DaemonSet.

### 6.3. NoExecute không giống NoSchedule

- **NoSchedule:** chặn scheduling mới nếu Pod không có toleration phù hợp.
- **PreferNoSchedule:** scheduler cố tránh nhưng không phải ràng buộc tuyệt đối.
- **NoExecute:** có thể tác động cả Pod đang chạy, gây eviction nếu không tolerates theo quy tắc.

DaemonSet có các tolerations mặc định đặc biệt cho một số taint NoExecute liên quan node NotReady/Unreachable. Đây là một phần cơ chế cho phép agent node-level tồn tại qua một số sự cố node, không phải bảo đảm container sẽ hoạt động khi node thực sự mất kết nối.

## 7. Scheduling, Pod readiness và tài nguyên node

Sau khi DaemonSet controller quyết định node phù hợp, quá trình tạo và chạy Pod vẫn phải vượt qua các điều kiện:

1. Namespace, quota, admission và RBAC chấp nhận việc tạo Pod.
2. Scheduler có thể gán Pod tới node mục tiêu theo ràng buộc.
3. Node có đủ tài nguyên đáp ứng requests và các giới hạn tương thích.
4. Kubelet và container runtime có thể kéo image, tạo container và mount volume.
5. Agent thực sự Ready nếu có cấu hình readiness liên quan.

Một số lỗi điển hình:

| Triệu chứng | Giải thích có thể |
| --- | --- |
| **desiredNumberScheduled = 0** | Không node nào phù hợp selector/affinity/taints hoặc chưa có node đúng phạm vi |
| **desiredNumberScheduled > currentNumberScheduled** | Pod chưa được tạo/ghi nhận đầy đủ trên các node mong muốn, hoặc controller đang đối soát |
| **currentNumberScheduled > numberReady** | Có Pod hiện diện nhưng chưa Ready hoặc có lỗi startup/runtime |
| Pod **Pending** | Thiếu resource, scheduler constraint, quota hoặc volume topology |
| **ErrImagePull / ImagePullBackOff** | Image tag, registry, credential, network hoặc OS/arch không phù hợp |
| Container **CrashLoopBackOff** | Process khởi động lỗi, thiếu config/permission hoặc liveness sai |
| **numberMisscheduled > 0** | Có Pod DaemonSet ở node hiện không còn được xem là node nên chạy |

**DaemonSet không cung cấp capacity miễn phí.** Nếu mỗi agent yêu cầu 100 MiB memory và cụm tăng lên 100 node, tổng requests tăng cùng số node. Agent cần resource requests/limits phù hợp và phải được đánh giá ảnh hưởng đến workload khác.

### 7.1. Linux, Windows, amd64 và arm64

DaemonSet dành cho Linux thường dùng binary, capability, đường dẫn host và container image riêng cho Linux. Một image linux/amd64 không nhất thiết chạy trên node linux/arm64; một agent Linux không tự chạy được trên Windows node.

Khi cụm hỗn hợp platform:

- Dùng **nodeSelector kubernetes.io/os** để khoanh đúng hệ điều hành.
- Dùng **kubernetes.io/arch** nếu image/agent chỉ hỗ trợ một kiến trúc.
- Với image đa kiến trúc, kiểm tra manifest index và các phụ thuộc native.
- Nếu cần agent riêng cho Windows, cân nhắc **DaemonSet Windows riêng** với image/runtime/host compatibility thích hợp.
- Xem CNI, CSI, hostPath, securityContext và quyền hệ thống vì nhiều agent node-level có phụ thuộc OS rất sâu.

## 8. DaemonSet thường cần đặc quyền gì?

Một metrics collector chỉ cần đọc metric HTTP từ kubelet khác với CNI plugin cần chạm tới network namespace hoặc host filesystem. Không có lý do để mọi DaemonSet đều mặc định **privileged: true**, **hostNetwork: true** và mount toàn bộ node filesystem.

### 8.1. SecurityContext theo nhu cầu tối thiểu

Ví dụ cho agent đơn giản chỉ cần ghi log stdout:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
~~~

Đây là **securityContext ở cấp container** trong Pod template. Với agent thực tế, các cài đặt phải phù hợp image và cách chương trình ghi dữ liệu. Một số node agent đòi thêm quyền hệ điều hành, nhưng cần review riêng thay vì cấp tất cả.

### 8.2. hostPath

Agent đọc log của kubelet có thể cần mount một đường dẫn từ host:

~~~yaml
volumes:
  - name: node-logs
    hostPath:
      path: /var/log
      type: Directory
containers:
  - name: collector
    volumeMounts:
      - name: node-logs
        mountPath: /host/var/log
        readOnly: true
~~~

Đoạn này **chỉ minh họa cấu trúc**, không phải manifest đầy đủ để áp dụng trực tiếp. **hostPath** tạo đường truy cập tới filesystem node; ngay cả mount readOnly cũng có thể tiết lộ dữ liệu nhạy cảm. Đường dẫn thực tế, permissions, policy và tiêu chuẩn bảo mật phụ thuộc loại collector, hệ điều hành và runtime.

Đặc biệt tránh **hostPath: /** với mount ghi hoặc **privileged** nếu không thật sự bắt buộc. Cần review theo Pod Security Admission, policy tổ chức và threat model.

### 8.3. hostNetwork, hostPID, hostPort

Một số agent hệ thống cần **hostNetwork** hoặc **hostPID** để quan sát node. Các khả năng này gia tăng phạm vi truy cập, nguy cơ xung đột port và tác động bảo mật. Nếu dùng **hostPort**, một Pod khác đã chiếm port trên cùng node có thể khiến agent không chạy được. Mục tiêu DaemonSet là phủ node, nhưng điều đó không loại bỏ xung đột port/runtime.

### 8.4. ServiceAccount và RBAC

Agent chỉ thu log từ hostPath có thể không cần quyền truy cập Kubernetes API. Nếu cần LIST/WATCH Pod/Node/Namespace để bổ sung metadata, dùng **ServiceAccount riêng** với RBAC vừa đủ:

- Chỉ cấp **get/list/watch** cho resource cần đọc.
- Không cấp **cluster-admin** chỉ vì đây là DaemonSet.
- Nếu cần **ClusterRole/ClusterRoleBinding** để đọc thông tin cluster-scoped, giới hạn verbs và resource chặt chẽ.
- Không tự động mount service account token nếu agent không cần API.

Những quyết định này tách biệt với node scheduling. Một DaemonSet đủ điều kiện trên node không tự có quyền truy cập API hay filesystem host.

## 9. DaemonSet không mặc định cần Service

Deployment web thường được đặt phía sau một Service để client không phải biết Pod IP. Trong khi đó, nhiều DaemonSet agent **chủ động đẩy logs/metrics ra ngoài**, không cần Service inbound. Một số exporter nhận request từ Prometheus và có thể cần cơ chế service discovery; DaemonSet có thể được chọn backend qua Service hoặc cơ chế discovery khác.

Những điểm cần nhớ:

- **Service.spec.selector** chọn Pod theo nhãn trong namespace, không đảm bảo một Pod/node.
- DaemonSet quản lý vị trí tồn tại của Pod; **Service** cung cấp địa chỉ và chọn tập endpoint, là trách nhiệm khác.
- Nếu collector muốn tiếp cận từng node riêng, cần cách discovery trả về địa chỉ Pod/node phù hợp, thay vì trông chờ một ClusterIP phân phối ổn định theo node.
- Khi Pod không Ready, EndpointSlice có thể báo **ready=false** và Service routing thông thường tránh endpoint đó.
- Các agent dùng **hostNetwork** không đồng nghĩa Service tự thay đổi thành NodePort hay HostPort.

DaemonSet phù hợp vận hành node-level, không phải một cơ chế thay thế mọi chức năng networking của Kubernetes.

## 10. Chiến lược cập nhật DaemonSet

DaemonSet có trường **spec.updateStrategy** với hai nhóm hành vi chính:

| Chiến lược | Khi Pod template thay đổi | Phù hợp khi |
| --- | --- | --- |
| **RollingUpdate** | Controller thay Pod dần theo giới hạn cập nhật | Muốn tự động rollout agent có kiểm soát |
| **OnDelete** | Pod cũ không tự được thay ngay do template đổi; Pod mới dùng template hiện hành khi được tạo | Cần chủ động chọn thời điểm xóa từng Pod để cập nhật |

**RollingUpdate** là chiến lược phổ biến. Các field như **rollingUpdate.maxUnavailable** (mặc định thường 1) và **rollingUpdate.maxSurge** (mặc định 0 khi hỗ trợ) giúp điều khiển độ phủ và năng lực node khi thay Pod.

### 10.1. RollingUpdate và maxUnavailable

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
~~~

Với **maxUnavailable: 1**, chiến lược hướng tới giới hạn số node mong muốn có Pod DaemonSet không sẵn sàng trong quá trình cập nhật. Tuy nhiên, sự cố độc lập như node mất kết nối, pull image lỗi hoặc readiness failure có thể làm trạng thái thực tế kém hơn mong muốn; không coi maxUnavailable là một bảo đảm tuyệt đối về health toàn cluster.

Với agent rất quan trọng như networking hoặc log ingestion, giới hạn này là một quyết định availability cần kiểm thử và quan sát chặt chẽ. Một Pod mới vừa Running chưa chắc đã hoạt động đúng, vì vậy agent có thể cần readinessProbe có ý nghĩa và **minReadySeconds**.

### 10.2. maxSurge và thời gian chạy trùng

Một số phiên bản Kubernetes hỗ trợ **maxSurge** cho DaemonSet RollingUpdate. Nếu cấu hình maxSurge dương và maxUnavailable bằng 0 theo validation tương ứng, controller có thể tạo Pod mới trước khi xóa Pod cũ. Điều này giúp giảm khoảng trống coverage nhưng có thể dẫn đến **hai Pod cùng DaemonSet trên một node trong giai đoạn chuyển tiếp**.

Rủi ro:

- Hai agent cùng đọc/ghi hoặc giữ lock một nguồn node.
- Tranh chấp **hostPort** hoặc file socket.
- Cùng ghi logs/metrics dẫn tới dữ liệu trùng.
- Cần capacity bổ sung trên node vốn đã đầy tài nguyên.

Không mặc định dùng maxSurge cho mọi agent. Nếu agent không chịu được hai bản chạy song song, chiến lược xóa Pod cũ trước khi tạo Pod mới có thể phù hợp hơn, kèm theo kế hoạch chấp nhận một khoảng downtime ngắn trên mỗi node.

### 10.3. minReadySeconds

~~~yaml
spec:
  minReadySeconds: 10
~~~

DaemonSet có thể yêu cầu Pod Ready liên tục trong một khoảng thời gian tối thiểu trước khi được xem là **Available**. Đây là cách tránh controller đánh giá quá sớm rằng một agent vừa khởi động đã ổn định. Giá trị phải tương xứng với thời gian agent thực sự sẵn sàng.

### 10.4. OnDelete

~~~yaml
spec:
  updateStrategy:
    type: OnDelete
~~~

Khi sửa Pod template, các Pod hiện hữu không tự bị thay chỉ vì update. Người vận hành có thể chọn thời điểm xóa Pod thuộc DaemonSet để controller tạo lại với cấu hình mới.

**OnDelete không cho phép sửa image/env/volume của Pod cũ tại chỗ**. Nó chỉ thay đổi cơ chế **khi nào Pod cũ được thay thế**. Cần kế hoạch rollout thủ công, theo dõi coverage và tránh xóa hàng loạt agent node-critical.

### 10.5. Rollback

Có thể xem lịch sử rollout và dùng **kubectl rollout undo daemonset/...** khi revision phù hợp còn tồn tại, nhưng phải kiểm tra lịch sử và nguồn quản lý cấu hình. Với GitOps/Helm/operator, rollback trên cluster mà không cập nhật nguồn desired state có thể bị đồng bộ ngược lại.

## 11. Đọc trạng thái DaemonSet đúng cách

Lệnh cơ bản:

~~~bash
kubectl -n operations get daemonsets
kubectl -n operations describe daemonset node-reporter
kubectl -n operations get daemonset node-reporter -o yaml
~~~

Các trường **status** quan trọng:

| Field | Ý nghĩa vận hành |
| --- | --- |
| **desiredNumberScheduled** | Số node DaemonSet xác định nên có Pod |
| **currentNumberScheduled** | Số node mong muốn đang có ít nhất một Pod của DaemonSet |
| **numberReady** | Số node mong muốn có Pod của DaemonSet ở trạng thái Ready |
| **numberAvailable** | Số node có Pod được xem là Available theo điều kiện readiness và minReadySeconds |
| **updatedNumberScheduled** | Số node đã có Pod phù hợp template mới được controller theo dõi |
| **numberUnavailable** | Số node mong muốn hiện chưa có Pod Available |
| **numberMisscheduled** | Số node đang có Pod DaemonSet nhưng hiện không được xem là node nên chạy |
| **observedGeneration** | Thế hệ spec mà controller đã quan sát, khi status có trường tương ứng |

Có thể đọc gọn:

~~~bash
kubectl -n operations get daemonset node-reporter \
  -o jsonpath='{.status.desiredNumberScheduled}{" desired; "}{.status.currentNumberScheduled}{" current; "}{.status.numberReady}{" ready; "}{.status.numberAvailable}{" available; "}{.status.numberMisscheduled}{" misscheduled\n"}'
~~~

**Desired không nhất thiết bằng tổng node cluster**. Nếu selector chỉ cho Linux worker, số node Windows, control-plane bị taint hoặc node thuộc pool khác không nên bị đếm như lỗi DaemonSet.

Khi đọc status, đặt câu hỏi:

1. Có bao nhiêu node thực sự **đủ điều kiện** theo nhãn, taint và template?
2. Số node **desired** có đúng với ý định triển khai không?
3. Pod nào đã được tạo nhưng còn Pending/NotReady?
4. Có node nào mang Pod agent dù hiện không còn phù hợp?
5. Controller đã quan sát generation mới chưa, và Pod đã cập nhật template mới chưa?

### 11.1. Ready và Available khác nhau

**Ready** phản ánh điều kiện Pod có thể phục vụ theo readiness hiện hành. **Available** có thể yêu cầu Pod đã Ready liên tục ít nhất **minReadySeconds**. Một agent vừa sẵn sàng trong 1 giây có thể Ready nhưng chưa Available nếu minReadySeconds là 10 giây.

**Container Running** không chứng minh agent thu thập đúng logs/metrics. Bên cạnh Pod readiness cần quan sát metrics nghiệp vụ của agent như số bản ghi đã xuất, scrape success, lag và lỗi permission.

## 12. Lab: chạy một reporter trên mỗi node Linux phù hợp

Lab dùng container **BusyBox** in tên node và Pod định kỳ. Nó không cần hostPath, hostNetwork, privileged hay RBAC đọc cluster. Mục tiêu là quan sát cơ chế **mỗi node đủ điều kiện một Pod**, không tạo agent hạ tầng thực sự.

**Điều kiện:** cluster thử nghiệm, kubectl đã cấu hình, quyền tạo Namespace/DaemonSet trong namespace lab hoặc namespace được cấp sẵn, có ít nhất một Linux node cho phép chạy Pod theo chính sách. Phải xem capacity và image pull trước khi tạo.

### Bước 1 — Xác nhận context và node

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get nodes -l 'kubernetes.io/os=linux' -o wide
kubectl auth can-i create namespaces
~~~

Không suy ra mọi node Linux sẽ chạy được reporter: control-plane taints, node custom taints hoặc policy có thể làm một số node không đủ điều kiện. Nếu không có Linux node phù hợp, lab cần một cluster hoặc node pool khác; **không gỡ taint hệ thống chỉ để ép kết quả**.

### Bước 2 — Tạo namespace riêng

~~~bash
kubectl create namespace daemonset-lab
kubectl auth can-i create daemonsets -n daemonset-lab
kubectl auth can-i get pods -n daemonset-lab
~~~

Nếu namespace đã tồn tại, xác minh đó là môi trường dành riêng cho lab của bạn. Nếu không có quyền tạo Namespace, dùng namespace thử nghiệm được cấp và thay mọi **metadata.namespace** cùng lệnh **-n** trong bài.

### Bước 3 — Lưu file daemonset-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-heartbeat
  namespace: daemonset-lab
  labels:
    app.kubernetes.io/name: node-heartbeat
spec:
  minReadySeconds: 5
  selector:
    matchLabels:
      app.kubernetes.io/name: node-heartbeat
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: node-heartbeat
      annotations:
        exercise.example.com/revision: "v1"
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: reporter
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command:
            - /bin/sh
            - -c
          args:
            - |
              while true; do
                echo "node=$NODE_NAME pod=$POD_NAME utc=$(date -u)"
                sleep 30
              done
          env:
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
~~~

**Vì sao cấu hình an toàn hơn cho lab?**

- Chỉ chạy trên **Linux node**, không đụng tới Windows worker.
- Không mount filesystem node, không dùng hostNetwork hoặc privileged.
- Pod chạy với UID không phải root và giới hạn CPU/memory nhỏ.
- Không có ServiceAccount permission bổ sung.
- Lệnh chỉ in stdout, không chỉnh sửa host hay các tài nguyên khác.
- **revision annotation trong spec.template** giúp minh họa rollout sau này.

**Giới hạn:** BusyBox image/runtime vẫn phải tương thích node, admission policy và hệ thống filesystem. Đây là cấu hình học tập, không chứng minh một image bất kỳ chạy được dưới mọi policy. Một số cluster nghiêm ngặt có thể yêu cầu chính sách image hoặc securityContext bổ sung.

### Bước 4 — Kiểm tra với API server và áp dụng

~~~bash
kubectl apply --dry-run=server -f daemonset-demo.yaml
kubectl apply -f daemonset-demo.yaml
kubectl -n daemonset-lab rollout status daemonset/node-heartbeat --timeout=180s
kubectl -n daemonset-lab get daemonsets -o wide
~~~

**--dry-run=server** có thể phát hiện lỗi validation/admission và kiểm tra quyền tương ứng mà không lưu tài nguyên. Nó không kéo image, không chạy container, không đảm bảo node có capacity. Một lệnh rollout status thành công cũng cần được đối chiếu số **Desired**: nếu Desired bằng 0, không có Pod nào có thể được coi là đã phủ node theo mục tiêu lab.

### Bước 5 — Đếm Pod theo node

~~~bash
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' \
  -o wide

kubectl -n daemonset-lab get daemonset node-heartbeat \
  -o jsonpath='{.status.desiredNumberScheduled}{" desired; "}{.status.currentNumberScheduled}{" current; "}{.status.numberReady}{" ready\n"}'
~~~

Dự kiến khi cluster có nhiều Linux worker phù hợp và Pod chạy thành công: mỗi node phù hợp có một Pod tên khác nhau, **NODE** trong **-o wide** là node tương ứng. Khi đang rollout hoặc có lỗi scheduling, số Pod sẵn sàng có thể chưa bằng desired.

Kiểm tra Pod và node đích rõ hơn:

~~~bash
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,UID:.metadata.uid,PHASE:.status.phase

kubectl -n daemonset-lab describe daemonset node-heartbeat
~~~

Xem **Desired**, **Current**, **Ready**, Events. Nếu một node không có Pod, cần kiểm tra node label/taint/capacity, không mặc định DaemonSet controller bị lỗi.

### Bước 6 — Xem log cho từng node

~~~bash
kubectl -n daemonset-lab logs \
  -l 'app.kubernetes.io/name=node-heartbeat' \
  --all-containers=true --prefix=true --tail=5
~~~

Vì agent dùng **Downward API** để đọc **spec.nodeName** và **metadata.name**, log mỗi Pod cho biết nó đang ở node nào, không cần cấp RBAC đọc Node API. Đây là cách nhẹ để minh họa node-local execution.

### Bước 7 — Thử thay Pod template và quan sát rollout

Trong file **daemonset-demo.yaml**, đổi:

~~~yaml
annotations:
  exercise.example.com/revision: "v1"
~~~

thành:

~~~yaml
annotations:
  exercise.example.com/revision: "v2"
~~~

Chỉ sửa annotation **bên trong spec.template.metadata.annotations**, không sửa **metadata.annotations** của chính DaemonSet nếu mục tiêu là tạo Pod mới.

Áp dụng và quan sát:

~~~bash
kubectl diff -f daemonset-demo.yaml
kubectl apply --dry-run=server -f daemonset-demo.yaml
kubectl apply -f daemonset-demo.yaml
kubectl -n daemonset-lab rollout status daemonset/node-heartbeat --timeout=180s
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' -o wide
~~~

Khi Pod được thay thế, **Pod UID mới khác UID trước rollout**, dù mỗi node vẫn là mục tiêu phủ node của cùng DaemonSet. **kubectl diff** trả mã thoát 1 khi có khác biệt, không nhất thiết có lỗi.

Lưu ý: nếu một Pod bị xóa rồi tạo lại trong RollingUpdate, tên Pod và container ID cũng thay đổi; DaemonSet object và UID của nó không phải tạo lại.

### Bước 8 — Khắc phục khi một node không có Pod

Nếu **Desired > Ready**, kiểm tra:

~~~bash
kubectl -n daemonset-lab describe daemonset node-heartbeat
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' -o wide
kubectl -n daemonset-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes --show-labels
~~~

Nếu một Pod **Pending**, đọc:

~~~bash
kubectl -n daemonset-lab describe pod <pod-name>
~~~

Đối chiếu taints/tolerations, CPU/memory, node selector, admission và image. Không xóa taint control-plane hoặc tăng quyền container một cách tùy tiện để “đạt đủ node”.

### Bước 9 — Dọn lab

Chỉ xóa DaemonSet do chính lab tạo:

~~~bash
kubectl -n daemonset-lab delete daemonset node-heartbeat --ignore-not-found
~~~

Chỉ xóa namespace **daemonset-lab** nếu bạn tạo riêng và đã xác nhận nó không chứa tài nguyên của người khác. Việc xóa DaemonSet thường khiến controller-owned Pods bị dọn theo propagation policy và garbage collection; kiểm tra trạng thái trước khi tái sử dụng tên.

## 13. Lab nâng cao theo điều kiện: giới hạn node pool

Không cần sửa nhãn của node đang vận hành production để học DaemonSet. Nếu cluster **đã có node pool dành riêng** với label được tổ chức quản lý, có thể chỉnh DaemonSet template:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        agent.example.com/pool: observability
~~~

Chỉ các node có đủ hai label được xem là phù hợp theo nodeSelector. Nếu lab chuyển từ “mọi Linux node” sang “một pool nhỏ hơn”, Desired có thể giảm; controller sẽ điều chỉnh Pod theo tập node mới.

**Nếu node không có label đó**, DaemonSet có thể không tạo Pod nào. Trước khi deploy, dùng:

~~~bash
kubectl get nodes -l 'agent.example.com/pool=observability' \
  -L kubernetes.io/os,kubernetes.io/arch
~~~

Tránh tự sửa node labels/taints trong bài thực hành này. Việc thay nhãn node ảnh hưởng các workload khác sử dụng nodeSelector, affinity hoặc scheduling policy.

## 14. DaemonSet và lifecycle khi node gặp sự cố

### 14.1. Container của agent crash

Nếu container trong DaemonSet Pod crash, kubelet có thể restart container theo restartPolicy. **Pod UID thường giữ nguyên** trong kiểu restart này; **restartCount** tăng. Controller không cần tạo Pod mới chỉ vì một container instance vừa restart.

Nếu Pod bị xóa hoặc bị thay qua rollout, controller tạo Pod mới cho node phù hợp; Pod mới có **UID riêng**. Phân biệt hai trường hợp để hiểu đúng log, alert và số lần restart.

### 14.2. Node NotReady hoặc Unreachable

Khi node mất kết nối, agent trên node đó có thể không hoạt động/không báo metrics. DaemonSet có một số tolerations mặc định liên quan node NotReady/Unreachable; vì vậy không được cho rằng controller sẽ lập tức tạo bản sao agent “thay thế” trên node khác. Mục tiêu DaemonSet là **mỗi node phù hợp**, không phải giữ tổng replica cố định bằng cách chuyển agent từ node lỗi sang node khỏe.

Khi node phục hồi, cần kiểm tra kubelet, container runtime, Pod status, events và log agent. Không dùng DaemonSet để thay thế cơ chế HA cho một dịch vụ trung tâm.

### 14.3. Node đổi taint hoặc label

Nếu node bị chuyển sang pool không còn khớp selector, controller có thể giảm Desired và loại Pod đã không còn mong muốn. Nếu node có taint mới mà Pod không tolerates, scheduling hoặc khả năng tồn tại của Pod có thể thay đổi tùy effect.

**numberMisscheduled** giúp nhận biết có Pod trên node hiện không còn được tính là node nên chạy. Tuy nhiên, không tự xóa Pod production trước khi xác nhận lý do node đổi điều kiện.

## 15. Ảnh hưởng đến HPA, cluster autoscaler và capacity

**HPA** thường thay đổi **spec.replicas** của workload hỗ trợ scale subresource, ví dụ Deployment. DaemonSet không có **replicas** theo kiểu đó; một cách scale DaemonSet chính là thay đổi **số node đủ điều kiện**, không phải đặt một số replica tùy ý bằng kubectl scale.

Khi cluster thêm node, số Pod DaemonSet có thể tăng tương ứng, dẫn đến tăng mức resource requests mà node phải dành cho system agents. Cluster autoscaler và các cơ chế quản lý node pool cần tính tới resource overhead của các DaemonSet phù hợp; nếu overhead lớn, capacity còn lại cho ứng dụng có thể ít hơn dự kiến.

Ví dụ:

~~~text
5 node phù hợp
Mỗi agent request: 100m CPU + 128Mi memory
=> Tổng mức requests của agent theo 5 node: 500m CPU + 640Mi memory
~~~

Đây là phép cộng minh họa; requests của các container khác trên node vẫn phải được tính. Không giả định mọi daemon chạy trên mọi node: node selector, taints và OS/arch có thể khiến số agent khác với tổng số node.

### 15.1. Khi nào nên chia nhiều DaemonSet?

Một cluster hỗn hợp Linux và Windows, hay một phần node có GPU, có thể cần **nhiều DaemonSet riêng** vì:

- Image và binary agent khác platform.
- SecurityContext, hostPath, CNI/CSI driver hoặc node capabilities khác nhau.
- Chu kỳ nâng cấp và policy khác nhau giữa các pool.
- Một agent chỉ cần thu thập dữ liệu trên GPU nodes, không nên tiêu tốn CPU ở mọi node.

Tách DaemonSet theo nhóm node có khả năng hỗ trợ và policy giống nhau thường dễ kiểm soát hơn việc cố tạo một DaemonSet bao phủ mọi platform bằng điều kiện phức tạp.

## 16. Khắc phục sự cố DaemonSet

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| **DESIRED = 0** | Không node nào khớp nodeSelector/affinity hoặc taints không được tolerates | Xem node labels, taints, template và desired scope |
| Có node phù hợp nhưng không có Pod | Controller chưa đối soát, admission/quota hoặc điều kiện tạo Pod lỗi | Describe DaemonSet, Events, permissions |
| Pod Pending với **Insufficient cpu/memory** | Node không đủ capacity cho requests | Giảm overhead đúng nhu cầu hoặc mở rộng capacity |
| Pod Pending do taint | Thiếu toleration tương ứng | Chỉ thêm toleration đã được phép theo kiến trúc |
| ImagePullBackOff | Registry, tag, secret, network hoặc OS/arch không tương thích | Xem events, image manifest và node platform |
| Pod Running nhưng NotReady | ReadinessProbe sai, agent chưa warmup hoặc lỗi runtime | Xem logs, Pod conditions, readiness |
| **numberMisscheduled > 0** | Pod còn trên node không thuộc desired set hiện tại | So node labels/taints, controller reconciliation |
| Rollout cập nhật bị kẹt | Pod mới chưa Ready/Available, resource, hostPort hoặc agent lỗi | Rollout status, minReadySeconds, Events, metrics |
| Trùng log/metrics khi update | Hai phiên bản agent cùng đọc dữ liệu, có thể do maxSurge | Xem updateStrategy và dedup/lock |
| Không thấy agent trên control-plane | Control-plane taint chưa có toleration được duyệt | Xem node taints; không thêm toleration tràn lan |
| Agent chạy được nhưng thiếu metadata | ServiceAccount/RBAC thiếu get/list/watch cần thiết | Kiểm tra 403, token mount và ClusterRole |
| Host mount bị từ chối | Pod Security Admission, policy, permissions | Xem securityContext/hostPath và quy trình phê duyệt |
| Cordon node mà DaemonSet Pod vẫn có | DaemonSet tolerates unschedulable theo cơ chế hệ thống | Phân biệt cordon/drain với xóa DaemonSet |
| Xóa Pod rồi một Pod khác xuất hiện | DaemonSet controller duy trì Pod trên node phù hợp | Kiểm tra ownerReferences và desired state |
| Pod agent restart nhiều lần | Container crash, liveness, OOMKilled, host dependency | Xem restartCount, lastState, logs --previous |

### 16.1. Quy trình chẩn đoán theo lớp

**Lớp 1 — Desired scope.** Node nào lẽ ra phải có agent? Đối chiếu **nodeSelector**, required affinity và taints.

**Lớp 2 — API/controller.** DaemonSet **desired/current/updated** thế nào? Pod đã được tạo chưa? Controller có event lỗi không?

**Lớp 3 — Scheduler/runtime.** Pod đã bind node chưa? Có thiếu CPU/memory, không tương thích image platform, thiếu volume hoặc bị admission từ chối không?

**Lớp 4 — Ứng dụng.** Container Ready không? Agent thu thập đúng log/metrics không? Có lỗi permission, timeout hoặc config không?

**Lớp 5 — Nền tảng.** Khi nhiều node cùng lỗi, kiểm tra registry, DNS, CNI, CSI, proxy, kubelet và policy chung; tránh restart hàng loạt khi chưa biết nguyên nhân.

Một lệnh kiểm tra nhanh theo thứ tự:

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl -n operations get daemonsets -o wide
kubectl -n operations describe daemonset node-reporter
kubectl -n operations get pods -l 'app.kubernetes.io/name=node-reporter' -o wide
kubectl -n operations get events --sort-by=.metadata.creationTimestamp
~~~

**Chú ý namespace:** Namespace của DaemonSet là namespace của **Pod object**, không phải namespace của node. Node là tài nguyên cluster-scoped; khi dùng DaemonSet, selector node vẫn có thể nhìn những node thuộc cluster, miễn đủ điều kiện/policy.

## 17. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “DaemonSet có replicas như Deployment” | Desired Pod count được suy ra từ node đủ điều kiện |
| “Mọi node đều phải có một DaemonSet Pod” | Chỉ các node khớp selector/affinity và các điều kiện khác |
| “Khai báo nodeSelector ở DaemonSet là chọn Pod” | nodeSelector chọn **Node**; spec.selector chọn **Pod** |
| “DaemonSet bỏ qua scheduler” | Cơ chế hiện đại vẫn có scheduler bind Pod tới node đã được controller nhắm tới |
| “Một node luôn chỉ có đúng một Pod trong mọi thời điểm” | Khi rollout với maxSurge, có thể tạm chạy nhiều Pod trên cùng node |
| “DaemonSet tự tolerates mọi taint” | Chỉ có các tolerations mặc định đặc biệt; custom taints có thể cần khai báo |
| “Cordon node sẽ tự làm DaemonSet biến mất” | DaemonSet có thể tolerates unschedulable; cordon không tương đương xóa Pod |
| “Desired bằng tổng node cluster” | Desired chỉ tính node nên chạy agent |
| “Pod Running nghĩa agent đã thu thập log đúng” | Cần readiness và metrics nghiệp vụ |
| “DaemonSet không cần security review vì là agent hệ thống” | hostPath, hostNetwork, privileged và RBAC có thể có quyền rất lớn |
| “Đổi template trong OnDelete lập tức tạo Pod mới” | Pod cũ không tự thay do template thay đổi; cần xóa có kiểm soát |
| “Deployment với replicas bằng số node là DaemonSet” | Deployment không bảo đảm mỗi node một Pod chỉ bằng replica count |
| “HPA scale DaemonSet giống Deployment” | DaemonSet không dùng replicas scale subresource theo cách đó |
| “Daemons tự dịch chuyển sang node khỏe khi node lỗi” | DaemonSet theo coverage từng node, không phải pool replica HA trung tâm |
| “Thêm nhãn OS đủ để image chạy trên mọi CPU” | Cần kiểm tra image platform, runtime, native dependencies và policy |

## 18. Checklist thiết kế DaemonSet production

Trước khi triển khai agent node-level, hãy xác nhận:

1. **Tác vụ thực sự cần một bản trên từng node hay không?** Có phù hợp hơn với Deployment/Job không?
2. **Phạm vi node:** Linux/Windows, amd64/arm64, node pool, GPU, worker/control-plane — được định nghĩa rõ chưa?
3. **Taints/tolerations:** Đã lý giải từng toleration, đặc biệt node control-plane và custom dedicated taints chưa?
4. **Image platform:** Có đúng runtime/OS/architecture, có version pinning và quy trình kiểm thử không?
5. **Security:** Agent có thể chạy non-root, bỏ capabilities, read-only filesystem hay không? Có cần hostPath/hostNetwork không?
6. **RBAC:** ServiceAccount có ít quyền nhất, và có cần mount API token hay không?
7. **Resource overhead:** Requests/limits đã được tính vào capacity của mọi node phù hợp chưa?
8. **Rollout:** Agent có chịu được surge hai Pod/node không? maxUnavailable, minReadySeconds có hợp lý không?
9. **Health:** Readiness/liveness có phản ánh đúng trạng thái agent mà không gây restart loop vì dependency ngoài không?
10. **Network/storage:** HostPort, CNI, CSI, filesystem permissions và data paths có tương thích node không?
11. **Observability:** Có dashboard Desired/Ready/Available/Misscheduled và metrics agent thực tế không?
12. **Rollback:** Có image cũ, revision history và phương án khôi phục cấu hình GitOps/Helm không?
13. **Môi trường thử nghiệm:** Đã xác minh deploy trên một node pool trước khi mở rộng toàn cluster chưa?
14. **An toàn vận hành:** Có maintenance window, giới hạn ảnh hưởng và kế hoạch nếu agent làm node quá tải không?

## 19. Câu hỏi tự kiểm tra

1. Vì sao Deployment với **replicas bằng số node** chưa bảo đảm mỗi node có đúng một agent?
2. DaemonSet xác định số Pod mong muốn bằng trường **replicas** hay bằng cách nào?
3. **spec.selector** và **spec.template.spec.nodeSelector** của DaemonSet chọn những đối tượng gì?
4. Một node có **kubernetes.io/os=linux** nhưng không có DaemonSet Pod. Bạn cần kiểm tra thêm những gì?
5. Vì sao DaemonSet Pod có thể chạy trên node cordoned, trong khi Pod Deployment mới thường không được schedule vào đó?
6. **Toleration** khác **node affinity** thế nào? Vì sao chỉ có đúng label chưa bảo đảm Pod chạy được?
7. Trong DaemonSet status, **desiredNumberScheduled**, **currentNumberScheduled**, **numberReady** và **numberMisscheduled** khác nhau thế nào?
8. Khi sửa **spec.template.metadata.annotations**, DaemonSet RollingUpdate làm gì? Vì sao UID Pod có thể đổi?
9. Sự khác biệt giữa **RollingUpdate** và **OnDelete** đối với cập nhật image agent là gì?
10. Tại sao DaemonSet agent với **hostPath: /** hoặc **privileged: true** cần được đánh giá bảo mật riêng?
11. Khi nào **maxSurge** gây hai agent trên một node, và rủi ro với file/socket/hostPort là gì?
12. DaemonSet agent có bắt buộc cần một Service để chạy không? Khi nào cần service discovery riêng?
13. Nếu cluster có node **linux/amd64**, **linux/arm64** và **windows/amd64**, bạn sẽ thiết kế DaemonSet và image thế nào?
14. Nếu DaemonSet có đủ Ready Pods nhưng logs không đến hệ thống tập trung, nên kiểm tra gì ngoài trạng thái Kubernetes?
15. Tại sao HPA và DaemonSet giải quyết hai bài toán scale khác nhau?

**Ghi nhớ:** **DaemonSet quản lý độ phủ theo node, không quản lý số replica tùy ý như Deployment.** Muốn chạy một agent trên mỗi node phù hợp, cần chọn đúng node bằng labels/affinity, xét taints/tolerations, tài nguyên và platform, đồng thời vận hành với quyền tối thiểu. Hãy kiểm tra **Desired → Current → Ready/Available**, quan sát Pod theo từng node và rollout có kiểm soát, thay vì chỉ đếm tổng Pod hoặc mặc định mọi node phải có agent.
