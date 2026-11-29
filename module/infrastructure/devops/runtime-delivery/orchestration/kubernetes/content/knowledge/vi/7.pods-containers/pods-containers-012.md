# Tài nguyên Pod có thể cập nhật và trường hợp phải tạo Pod thay thế

Kubernetes quản lý workload theo **trạng thái mong muốn** (*desired state*), nhưng điều đó không có nghĩa mọi trường trong một Pod đang tồn tại đều có thể được sửa tại chỗ. Một số metadata và một số trường cụ thể trong Pod spec cho phép cập nhật; phần lớn cấu trúc quyết định cách Pod được tạo, được lập lịch và kết nối với runtime có các ràng buộc **bất biến (immutable)**. Khi cần thay đổi những thuộc tính đó, cách làm thông thường là **tạo Pod mới**, thường thông qua Deployment, StatefulSet, DaemonSet hoặc Job.

Bài học thuộc chương **Pod và container** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Đây là nền tảng để triển khai, cập nhật, giám sát và khắc phục sự cố workload Kubernetes; kết nối việc quản lý Pod/Deployment/Service với networking, lưu trữ, scheduling, RBAC, autoscaling và vận hành an toàn.

**Tình huống mở đầu:** Một Pod mang tên **web-abc** đã chạy. Bạn muốn đổi image, bổ sung biến môi trường, chuyển Pod sang node khác hoặc tăng memory. Bốn mong muốn này không có cùng cơ chế thực hiện. Muốn tránh lỗi validation và gián đoạn không cần thiết, phải biết trường nào có thể cập nhật, trường nào chỉ thay được bằng Pod mới và cấp controller nào nên được sửa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Pod object**, **container instance**, **Pod template** và **workload controller**.
- Nhận diện các nhóm trường có thể cập nhật trực tiếp trên Pod, những trường phải giữ nguyên và các ngoại lệ phụ thuộc phiên bản/tính năng.
- Phân biệt **container restart**, **Pod update**, **Pod deletion/recreation** và **Deployment rollout** dựa trên UID, Pod IP, node, container ID và trạng thái.
- Biết vì sao chỉnh Pod trực tiếp thường không bền khi Pod do Deployment/ReplicaSet quản lý.
- Thay đổi image, command, env, volume, scheduling, resource request/limit và labels theo đúng cơ chế.
- Thực hành với kubectl để xác minh UID trước/sau cập nhật và quan sát lỗi immutable field bằng dry-run.
- Chẩn đoán các sự cố như **422 Unprocessable Entity**, **Forbidden**, rollout không thành công, Pod Terminating, không đủ capacity và container không Ready.

## 2. Pod là đơn vị được lập lịch, container là tiến trình bên trong Pod

Một Pod là một đối tượng Kubernetes API chứa một hoặc nhiều container cùng chia sẻ những tài nguyên nhất định như môi trường mạng và volume của Pod. Scheduler gán **Pod vào một node**; kubelet trên node đó phối hợp container runtime để tạo và giám sát các container.

~~~mermaid
flowchart TD
    D["Deployment: spec.template"] --> RS["ReplicaSet"]
    RS --> P1["Pod A: UID=P1, node=worker-1"]
    RS --> P2["Pod B: UID=P2, node=worker-2"]
    P1 --> C1["Container instance / process"]
    P2 --> C2["Container instance / process"]
    C1 -. "Restart" .-> C1N["Container instance mới, Pod UID=P1"]
    D -. "Đổi template" .-> RS2["ReplicaSet mới"]
    RS2 --> P3["Pod mới: UID=P3"]
~~~

Có ba tầng vòng đời:

| Tầng | Thay đổi điển hình | Điều cần quan sát |
| --- | --- | --- |
| **Pod object** | Metadata hoặc các trường spec được phép thay đổi | **metadata.uid**, **resourceVersion**, Pod status |
| **Container trong Pod** | Kubelet khởi động lại container khi process lỗi hoặc image đổi | **containerID**, **restartCount**, logs |
| **Workload controller** | Deployment đổi Pod template, tạo ReplicaSet/Pod mới | UID Pod mới, rollout revision, **readyReplicas** |

**Container restart không đồng nghĩa Pod được tạo lại.** Kubelet có thể khởi động một container instance mới bên trong cùng Pod; trong tình huống này **metadata.uid của Pod giữ nguyên**. Ngược lại, nếu Pod bị xóa rồi controller tạo Pod thay thế, Pod mới có **UID khác**, có thể có tên, IP và node khác.

**Pod không “di chuyển” từ node A sang node B.** Khi Pod đã được gán node, để chạy workload ở node khác, thường phải tạo Pod thay thế trên node mới thông qua controller/scheduling.

## 3. Vì sao Pod spec bị hạn chế cập nhật?

Pod spec có nhiều thuộc tính được runtime hoặc scheduler dùng lúc tạo Pod: node đích, volume, network namespace, container command, environment, security context, service account, Linux/Windows options... Thay đổi tùy ý các trường đó trên Pod đang chạy có thể làm API state không phản ánh được những gì runtime đã khởi tạo.

Do vậy, **Pod spec về cơ bản ít biến đổi sau khi tạo**, với một nhóm ngoại lệ được Kubernetes API định nghĩa rõ. Khi nhận request PATCH/UPDATE/APPLY, API server kiểm tra không chỉ quyền RBAC mà cả tính hợp lệ của thay đổi; nếu bạn cố sửa trường bất biến, yêu cầu bị từ chối.

Ví dụ sau khi Pod đã được tạo:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-demo
  namespace: pod-update-lab
spec:
  containers:
    - name: web
      image: nginx:1.27.5
      env:
        - name: APP_MODE
          value: stable
~~~

Việc thay **image** của container có thể được cho phép với ràng buộc API. Nhưng thêm một biến **APP_MODE_NEW** bằng cách PATCH Pod đang tồn tại thông thường không hợp lệ. Để áp dụng biến môi trường mới cho ứng dụng, cần tạo Pod thay thế có spec mới, lý tưởng là sửa Pod template của Deployment.

## 4. Những trường thường có thể cập nhật trực tiếp

Chính xác trường nào được chấp nhận phụ thuộc **phiên bản Kubernetes, API validation, subresource, feature gate và trạng thái Pod**. Bảng sau trình bày những nhóm cần nhớ và giới hạn vận hành.

| Nhóm / trường | Khả năng thay đổi | Lưu ý |
| --- | --- | --- |
| **metadata.labels** | Thường được phép cập nhật | Có thể khiến Service, NetworkPolicy, selector và các công cụ quan sát chọn tập Pod khác |
| **metadata.annotations** | Thường được phép cập nhật | Admission policy hoặc controller có thể bảo vệ một số annotation |
| **spec.containers[*].image** | Có thể cập nhật với những điều kiện API phù hợp | Kubelet xử lý image mới cho container; Pod UID vẫn giữ nguyên nếu không tái tạo |
| **spec.initContainers[*].image** | API có ngoại lệ cho cập nhật image | Không suy rằng init container đã chạy sẽ được chạy lại; hành vi thực tế phụ thuộc trạng thái và kiểu init container |
| **spec.activeDeadlineSeconds** | Có một số kiểu cập nhật hợp lệ | Bị giới hạn validation; có thể ảnh hưởng thời hạn sống của Pod |
| **spec.tolerations** | Thông thường **chỉ được thêm** phần tử | Không tự do xóa hoặc sửa các toleration hiện hữu trên Pod |
| **spec.schedulingGates** | Có thể **gỡ gate** khi dùng Pod Scheduling Readiness | Không phải danh sách tùy ý thêm/xóa sau khi Pod tạo |
| **resources requests/limits của container** | Có khả năng resize tại chỗ trên cluster có hỗ trợ tính năng tương ứng | Dùng cơ chế **Pod resize** và kiểm tra giới hạn/điều kiện; không giả định mọi phiên bản/runtime đều hỗ trợ |
| **metadata.finalizers** | Có thể sửa trong những giới hạn của lifecycle | Không tự xóa finalizer để ép kết thúc trước khi hiểu controller dọn dẹp |
| **ephemeral containers** | Có thể **thêm** thông qua subresource chuyên biệt nếu được hỗ trợ | Không chỉnh qua Pod spec thông thường; không xóa/sửa tùy ý ephemeral container đã thêm |
| **status của Pod** | Được thành phần thích hợp cập nhật qua **/status** | Người dùng không nên sửa trực tiếp để “làm Pod Ready” |

**Lưu ý về mức chính xác:** Đây không phải danh sách trao quyền thay đổi tất cả giá trị trong các trường trên. Chẳng hạn, **tolerations** bị giới hạn theo hướng bổ sung; **activeDeadlineSeconds** có ràng buộc khi cập nhật; tính năng resize CPU/memory có điều kiện riêng. Kubernetes còn có ngoại lệ validation hẹp cho một số trường đặc biệt hoặc Pod đang ở trạng thái nhất định. Khi làm việc với cluster cụ thể, phải đọc phản hồi validation của API server và kiểm tra tính năng hỗ trợ.

### 4.1. Đổi labels có thể hợp lệ nhưng gây hậu quả tức thì

~~~bash
kubectl -n pod-update-lab label pod web-demo purpose=diagnostics --overwrite
~~~

Lệnh cập nhật label của Pod. Nếu label là một phần của selector Service, Deployment/ReplicaSet hoặc NetworkPolicy, việc sửa này có thể ảnh hưởng định tuyến, quản lý và chính sách mạng sau khi các controller quan sát thay đổi.

**Khuyến nghị:** chỉnh labels dùng cho định tuyến và chính sách bằng nguồn manifest của workload controller, bảo đảm selector của Deployment/ReplicaSet và Pod template vẫn nhất quán. Chỉ dùng thao tác trực tiếp trên Pod khi bạn hiểu ảnh hưởng trong suốt vòng đời Pod đó.

### 4.2. Thay container image trên Pod hiện tại

Ví dụ Pod độc lập đang dùng image **nginx:1.27.5**:

~~~bash
kubectl -n pod-update-lab set image pod/web-demo web=nginx:1.27.5-alpine
~~~

Đây là cách yêu cầu API cập nhật image container **web** ngay trên Pod. Pod object có thể giữ nguyên UID trong khi kubelet đưa container về trạng thái tương thích với image mới. Cần kiểm tra lại container status và readiness, vì image mới có thể không kéo được hoặc ứng dụng khởi động thất bại.

Không nên dùng cách này làm chiến lược triển khai ứng dụng do Deployment quản lý. Controller vẫn có **Pod template** riêng và Pod mới được tạo trong tương lai sẽ lấy cấu hình từ template, không kế thừa thay đổi thủ công trên Pod cũ.

### 4.3. Thêm toleration không có nghĩa tự di chuyển Pod

Khi Pod đã schedule trên một node, thêm toleration hợp lệ không khiến scheduler chọn lại node. **Toleration** cho phép Pod được xem xét trên node có taint tương ứng khi scheduling; nó không phải lệnh chuyển Pod giữa node. Để thay đổi placement, hãy chỉnh Pod template hoặc controller và tạo Pod thay thế.

### 4.4. Pod scheduling gates

Pod có **spec.schedulingGates** được giữ chưa đi vào quá trình scheduling cho tới khi các gate liên quan được gỡ. Một hệ thống điều phối có thể gỡ scheduling gate qua cập nhật được API hỗ trợ. Điều này khác với việc sửa tùy tiện nodeSelector/affinity của một Pod đã schedule; cần xem trạng thái Pod và cơ chế phiên bản hiện hành.

## 5. Trường nào thường yêu cầu tạo Pod mới?

Các thay đổi sau trong **Pod spec đã tồn tại** thông thường không được phép cập nhật trực tiếp bằng PATCH/UPDATE:

| Nhóm cấu hình | Ví dụ thay đổi | Cách thực hiện thông thường |
| --- | --- | --- |
| **Số lượng và danh tính container chính** | Thêm/bỏ container hoặc đổi tên container | Sửa **Pod template**, tạo Pod mới |
| **Command và arguments** | Đổi **command**, **args**, workingDir | Tạo Pod mới từ template mới |
| **Biến môi trường** | Thêm/đổi **env**, **envFrom** | Tạo Pod mới; không kỳ vọng container restart tự đọc env mới |
| **Volume** | Thêm/bỏ volume, thay volumeMounts, loại nguồn volume | Tạo Pod mới; cân nhắc an toàn dữ liệu/PVC |
| **Scheduling/placement** | Đổi **nodeName**, nodeSelector, affinity, topology spread | Tạo Pod mới theo ràng buộc mới; ngoại lệ hẹp tùy feature/trạng thái không thay thế nguyên tắc này |
| **ServiceAccount** | Đổi **serviceAccountName** | Tạo Pod mới để nhận danh tính/cấu hình mới |
| **Container ports** | Đổi danh sách **ports** trong Pod spec | Tạo Pod mới; cần phối hợp Service port/targetPort |
| **Security và runtime** | Đổi securityContext, runtimeClassName, hostNetwork hoặc chính sách sandbox | Tạo Pod mới theo khả năng runtime và validation |
| **Restart policy và nhiều trường khởi tạo khác** | Đổi **restartPolicy**, shareProcessNamespace... | Tạo Pod mới |
| **Storage hoặc network identity theo Pod** | Muốn Pod chạy trên node khác, nhận IP mới/khác theo ý định | Không chuyển Pod tại chỗ; tạo Pod thay thế |

Có một số **ngoại lệ theo tính năng/phiên bản** đối với những Pod còn bị giữ ở khâu scheduling hoặc qua subresource chuyên biệt. Không nên áp dụng ngoại lệ đó thành quy tắc rằng một Pod đang chạy có thể sửa tự do mọi field.

**Điểm dễ nhầm:** *spec.containers[*].image* có thể được cập nhật, nhưng *spec.containers[*].env* và *spec.containers[*].command* không có cùng quyền thay đổi. Image là ngoại lệ, không phải bằng chứng rằng toàn bộ container spec có thể cập nhật.

### 5.1. Resource requests/limits và in-place Pod resize

Thay CPU/memory là một trường hợp cần xem **phiên bản cluster**. Cơ chế **in-place Pod resize** cho phép điều chỉnh một số tài nguyên container trên Pod hiện hữu khi cluster hỗ trợ và điều kiện phù hợp. Nó có thể sử dụng subresource **/resize** và trạng thái resize riêng; khả năng xử lý còn phụ thuộc kubelet, runtime, QoS, lượng tài nguyên node đang có và quy tắc tài nguyên.

Không suy luận rằng mọi field trong **resources** đều được resize hoặc mọi lần resize đều thành công ngay lập tức. Ví dụ tăng memory request có thể bị trì hoãn vì node thiếu capacity; một yêu cầu giảm memory cũng phải tuân thủ trạng thái sử dụng thực tế và giới hạn hệ thống.

Đối với workload do Deployment quản lý, cần thêm một quyết định **ở cấp controller**: nếu sửa **spec.template.spec.containers[*].resources** của Deployment, thay đổi Pod template thông thường kích hoạt **rollout tạo Pod mới**, ngay cả khi phiên bản Kubernetes có cơ chế resize Pod đang tồn tại. Chọn đúng cấp quản lý và chính sách thay đổi trước khi thao tác.

## 6. Ephemeral container và status là các đường cập nhật chuyên biệt

### 6.1. Ephemeral container dùng cho debug

Kubernetes có **ephemeral containers** để thêm một container tạm phục vụ điều tra Pod đang chạy, thường thông qua **kubectl debug** và subresource **pods/ephemeralcontainers**:

~~~bash
kubectl -n pod-update-lab debug -it pod/web-demo \
  --image=busybox:1.36 \
  --target=web \
  -- sh
~~~

Lệnh trên minh họa shell kiểu Bash. Khả năng tham gia process namespace của container đích phụ thuộc runtime và cấu hình Pod; **--target** không đảm bảo luôn nhìn được mọi tiến trình.

Ephemeral container có nhiều giới hạn so với container thông thường: không dùng cho traffic ứng dụng, không cung cấp cơ chế restart như container chính, không thể xóa hoặc sửa tùy ý sau khi thêm, và được tạo theo subresource chuyên biệt. Quyền RBAC để thao tác **pods/ephemeralcontainers** có thể khác với quyền sửa Pod.

**Thêm ephemeral container không phải cách thay Pod template** hoặc cập nhật image/command của ứng dụng.

### 6.2. Pod status không phải desired state do người dùng tự gán

Kubelet và các thành phần thích hợp cập nhật **Pod status** để phản ánh trạng thái thực tế:

~~~text
Pending -> Running -> Succeeded / Failed
               |
               +-- Container Waiting / Running / Terminated
               +-- Pod conditions (Ready, ContainersReady, ...)
~~~

Pod phase không phải sơ đồ đầy đủ của container lifecycle. Một Pod phase **Running** vẫn có thể có container đang lỗi, chưa Ready hoặc đang chờ khởi động lại. Trạng thái **CrashLoopBackOff** là lý do chờ khởi động lại container, không phải một giá trị Pod phase riêng.

Không tự PATCH **status.phase: Running** để “sửa” lỗi ứng dụng. Cần tìm nguyên nhân ở container image, command, volume, scheduling, readiness, liveness, resource hoặc node.

## 7. Container restart khác gì Pod replacement?

Hai hoạt động có thể trông giống nhau khi quan sát ngắn, nhưng ảnh hưởng vận hành rất khác.

| Tình huống | Pod UID | Container ID | Pod IP/node | Cần controller tạo object mới? |
| --- | --- | --- | --- | --- |
| Container crash và được kubelet restart | **Thường giữ nguyên** | **Có thể đổi** | Thường giữ nguyên | Không |
| Liveness probe thất bại, container restart | **Giữ nguyên** | Thường đổi | Thường giữ nguyên | Không |
| Cập nhật image trực tiếp trên Pod được phép | **Giữ nguyên** nếu Pod không bị tạo lại | Có thể đổi khi kubelet thay container | Thường giữ nguyên | Không bắt buộc |
| Xóa Pod do ReplicaSet quản lý | Pod cũ mất; **Pod mới có UID khác** | Container mới | Có thể có IP/node mới | Có |
| Deployment thay đổi Pod template | Các Pod mới có **UID mới** | Container mới | Có thể thay đổi | Có |
| Pod bị eviction, node mất hoặc bị drain | Thường cần Pod thay thế nếu có controller | Container mới | Có thể thay đổi | Có, tùy controller |

**Pod IP không nên được dùng làm danh tính bền vững.** Khi Pod được thay thế, địa chỉ IP có thể thay đổi; Service và EndpointSlice giúp client tiếp cận tập backend động. Với StatefulSet, Pod name có thể ổn định theo ordinal, nhưng **UID vẫn thay đổi khi Pod bị tạo lại**.

### 7.1. Pod trần không có controller

Pod tạo trực tiếp bằng **kind: Pod** thường không tự tái tạo nếu bị xóa. Trong một số sự cố, kubelet có thể restart container theo **restartPolicy** khi Pod vẫn tồn tại; nhưng nếu object Pod bị xóa hẳn, không có Deployment/Job/ReplicaSet để khôi phục desired replica.

### 7.2. Pod do Deployment quản lý

Deployment sử dụng ReplicaSet để duy trì số replica. Khi bạn xóa một Pod, ReplicaSet controller quan sát thiếu replica và tạo Pod thay thế. Khi cập nhật **spec.template** của Deployment, controller có thể tạo **ReplicaSet mới** và thực hiện rolling update. Đây là cách thông thường để phát hành cấu hình ứng dụng thay đổi.

### 7.3. restartPolicy không phải cơ chế “thay Pod mới”

Các giá trị **Always**, **OnFailure**, **Never** ảnh hưởng đến việc kubelet có restart container trong phạm vi Pod hay không, tùy loại container và trường hợp cụ thể. Nó không tự tạo một object Pod có UID mới. Việc tạo lại Pod thuộc trách nhiệm của controller hoặc client.

## 8. Cập nhật đúng cấp: Pod hay Deployment?

Câu hỏi quan trọng không chỉ là “field có update được không?” mà là “**ai sở hữu desired state của field này?**”

~~~mermaid
flowchart TD
    A["Muốn thay đổi workload"] --> B{"Pod do Deployment / controller quản lý?"}
    B -->|Có| C["Chỉnh Pod template / nguồn GitOps hoặc Helm"]
    C --> D{"Có thay đổi spec.template?"}
    D -->|Có| E["Controller rollout, Pod mới được tạo"]
    D -->|Không| F["Có thể chỉ đổi replicas hoặc metadata controller"]
    B -->|Không| G{"Field Pod được API cho phép sửa?"}
    G -->|Có| H["Cập nhật có kiểm soát, kiểm tra UID và readiness"]
    G -->|Không| I["Tạo Pod mới và điều phối cắt chuyển"]
    E --> J["Theo dõi rollout, Pod Ready, endpoints và events"]
    H --> J
    I --> J
    F --> J
~~~

### 8.1. Deployment đổi image: Pod mới xuất hiện

~~~bash
kubectl -n production set image deployment/web web=registry.example.com/web:1.5.0
kubectl -n production rollout status deployment/web --timeout=180s
~~~

Lệnh thay **spec.template.spec.containers[*].image** ở Deployment. Controller tạo/điều chỉnh ReplicaSet rồi triển khai các Pod dùng image mới. Pod cũ sẽ được thay thế theo chiến lược rollout và readiness, thay vì sửa image của từng Pod cũ bằng tay.

Trước khi thực hiện production, phải xác minh image tồn tại, quyền registry, chiến lược rollout, capacity và nguồn GitOps/Helm. Nếu GitOps vẫn khai báo image cũ, controller đồng bộ có thể đưa Deployment về phiên bản cũ.

### 8.2. Thay replicas không phải thay tất cả Pod

~~~bash
kubectl -n production scale deployment/web --replicas=4
~~~

Thao tác trên thay desired replica count; controller có thể **tạo thêm hoặc giảm Pod** để đạt số lượng mới. Nó không đương nhiên tạo ReplicaSet revision mới và thay toàn bộ Pod hiện hữu. Nếu HPA đang quản lý replicas, số lượng có thể được điều chỉnh lại theo chính sách autoscaling.

### 8.3. Rollout restart khác container restart

~~~bash
kubectl -n production rollout restart deployment/web
kubectl -n production rollout status deployment/web --timeout=180s
~~~

Lệnh **rollout restart** thay annotation trong **Pod template** của Deployment để kích hoạt rollout. Các Pod được **tạo thay thế** theo chiến lược controller, mang UID mới. Đây không phải lệnh kubelet restart process ngay trong từng Pod giữ nguyên UID.

Khi ứng dụng cần nạp lại cấu hình, hãy chọn rõ giữa khả năng **reload tại chỗ** của ứng dụng và **rollout restart**; tránh cho rằng container restart và rollout có cùng tác động.

### 8.4. Metadata trên Deployment khác metadata trong Pod template

Thay:

~~~yaml
metadata:
  annotations:
    change-ticket: "OPS-123"
~~~

trên **object Deployment** không tự tạo rollout Pod mới. Nhưng khi thay:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        change-ticket: "OPS-123"
~~~

Pod template được thay đổi và Deployment thường triển khai revision mới. Tương tự, sửa labels của Deployment object không tự cập nhật labels của các Pod đã được tạo.

## 9. ConfigMap và Secret: dữ liệu thay đổi không đồng nghĩa Pod spec thay đổi

Đây là tình huống rất hay gặp: bạn đổi dữ liệu ConfigMap hoặc Secret, rồi muốn ứng dụng dùng giá trị mới.

### 9.1. Giá trị được đưa vào biến môi trường

~~~yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: web-config
        key: mode
~~~

Container nhận giá trị env khi tiến trình được khởi tạo. **Sửa ConfigMap sau đó không tự thay đổi biến môi trường của process đang chạy.** Để dùng giá trị mới, thường cần tạo container mới; với Deployment, dùng rollout restart hoặc rollout thay Pod template theo chính sách của hệ thống.

Nếu thay **env/envFrom** ngay trong Pod spec đang tồn tại, API thường từ chối vì đây không phải nhóm trường Pod có thể sửa trực tiếp.

### 9.2. ConfigMap/Secret được mount thành volume

Các volume ConfigMap/Secret được mount theo cơ chế hỗ trợ có thể được kubelet cập nhật nội dung theo thời gian, nhưng **không ngay lập tức**, và ứng dụng còn phải đọc lại file hoặc hỗ trợ reload. Mount qua **subPath** có những hạn chế quan trọng: nội dung ConfigMap/Secret trong một subPath mount thường không nhận cập nhật tự động.

**Thay nội dung ConfigMap/Secret** khác với **thay danh sách volumes hoặc volumeMounts trong Pod spec**. Đổi tên volume, thêm volume mount hoặc chuyển loại volume cho Pod đang tồn tại thường đòi tạo Pod mới.

### 9.3. PVC và dữ liệu lưu trữ

Khi Pod bị thay thế, dữ liệu trên container filesystem tạm thời có thể bị mất. Với PersistentVolumeClaim, khả năng tái sử dụng dữ liệu phụ thuộc PVC/PV, access modes, CSI driver, node/zone constraints và cách controller quản lý claim. Không xóa và tạo lại Pod một cách mù quáng khi ứng dụng đang ghi dữ liệu quan trọng.

## 10. Scheduling, networking và autoscaling khi Pod được tạo thay thế

### 10.1. Đổi nodeSelector hoặc affinity

Nếu muốn chuyển workload sang node pool ARM64 hoặc node có GPU, hãy cập nhật ràng buộc scheduling của **Pod template trong controller** và để các Pod mới được schedule. Pod đã chạy trên node cũ không được di chuyển tại chỗ; Pod mới cần image/runtime tương thích với node mới.

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: arm64
~~~

Đây là **đoạn nằm trong Deployment spec**, không phải manifest hoàn chỉnh. Phải xác minh image có biến thể **linux/arm64**, capacity node, taints/tolerations, volumes và network plugin phù hợp.

### 10.2. Service và EndpointSlice trong rollout

Service thường chọn backend bằng labels của Pod. Khi Deployment tạo Pod mới và xóa Pod cũ, EndpointSlice controller phản ánh các endpoint thay đổi và trạng thái readiness/termination. Nếu Pod template đổi labels nhưng **không còn khớp selector Service**, rollout có thể hoàn tất ở cấp Deployment mà Service không còn backend đúng.

Kiểm tra trước/sau rollout:

~~~bash
kubectl -n production get deployment web -o yaml
kubectl -n production get pods -l app=web -o wide
kubectl -n production get service web -o yaml
kubectl -n production get endpointslices -l 'kubernetes.io/service-name=web'
~~~

Việc endpoint phản ánh Pod Ready còn phụ thuộc readiness probe, CNI và dataplane. **API update thành công không đảm bảo người dùng đã truy cập được ứng dụng.**

### 10.3. HPA, PDB, requests và capacity

HPA có thể thay đổi replicas mà không sửa Pod template, còn thay đổi template có thể kích hoạt rollout trong lúc autoscaler cũng hoạt động. Khi Pod mới cần request CPU/memory lớn hơn, scheduler có thể không tìm được node đủ capacity, dẫn tới Pending.

**PodDisruptionBudget (PDB)** điều chỉnh một số gián đoạn tự nguyện qua cơ chế eviction; không nên coi nó là cơ chế bảo đảm mọi kiểu rollout của Deployment sẽ đợi theo đúng ngân sách PDB. Đối với rolling update, cần xem **maxSurge**, **maxUnavailable**, readiness và tính sẵn sàng thực tế.

## 11. Ví dụ cập nhật an toàn cho một Deployment

Manifest mẫu:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: web-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
~~~

Khi thay **spec.template.spec.containers[0].image** thành một image mới, Deployment tạo Pod mới theo chiến lược **RollingUpdate**. Với **maxUnavailable: 0**, controller hướng tới duy trì số lượng available replicas mong muốn trong quá trình cập nhật, nhưng điều kiện thực tế còn phụ thuộc capacity, readiness, quota và các lỗi có thể xảy ra. **maxSurge: 1** cho phép số Pod vượt số replicas mong muốn thêm tối đa một Pod trong quá trình rollout theo semantics của Deployment.

### 11.1. Trình tự trước khi apply

~~~bash
kubectl config current-context
kubectl -n web-lab get deployment web -o yaml
kubectl diff -f deployment.yaml
kubectl apply --dry-run=server -f deployment.yaml
~~~

Lệnh **kubectl diff** có thể trả mã thoát 1 để báo có khác biệt; hãy phân biệt với lỗi xử lý. Server dry-run kiểm tra request qua API mà không lưu thay đổi, nhưng không tạo Pod mới và không kiểm nghiệm runtime.

### 11.2. Theo dõi rollout

~~~bash
kubectl apply -f deployment.yaml
kubectl -n web-lab rollout status deployment/web --timeout=180s
kubectl -n web-lab get deployments,replicasets,pods -l app=web -o wide
kubectl -n web-lab get events --sort-by=.metadata.creationTimestamp
~~~

Nếu rollout không hoàn tất, xem Pod Pending, ErrImagePull, CrashLoopBackOff, readiness failures hoặc thiếu capacity. **Không mặc định lặp lại apply** khi chưa biết vấn đề.

### 11.3. Rollback

~~~bash
kubectl -n web-lab rollout history deployment/web
kubectl -n web-lab rollout undo deployment/web
~~~

**rollout undo** chỉ có tác dụng khi còn revision tương ứng và lịch sử rollout được giữ; vẫn phải kiểm tra rollout status và kết quả thực tế. Với GitOps, cần cập nhật hoặc hoàn nguyên nguồn cấu hình chính để tránh đồng bộ lại một phiên bản không mong muốn.

## 12. Lab: chứng minh Pod update giữ UID, còn tạo lại thì UID đổi

Lab sử dụng một Pod độc lập để quan sát cách Kubernetes API áp dụng giới hạn cập nhật. **Chỉ chạy trên cluster thử nghiệm**, không làm trên workload production.

**Yêu cầu:** Có kubectl, quyền tạo namespace/Pod trong cluster thử nghiệm hoặc namespace lab được cấp trước, cluster có node và khả năng kéo image demo.

### Bước 1 — Xác nhận context và chuẩn bị namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace pod-update-lab
kubectl auth can-i create pods -n pod-update-lab
kubectl auth can-i patch pods -n pod-update-lab
~~~

Nếu namespace đã tồn tại, hãy xác nhận nó thuộc phạm vi lab của bạn. Nếu không có quyền tạo namespace, dùng namespace được cấp và sửa tất cả trường **metadata.namespace** cùng các lệnh **-n** cho khớp.

### Bước 2 — Tạo Pod mẫu

Lưu file **pod-demo.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-demo
  namespace: pod-update-lab
  labels:
    app: pod-update-demo
spec:
  restartPolicy: Always
  containers:
    - name: web
      image: nginx:1.27.5
      ports:
        - containerPort: 80
      env:
        - name: APP_MODE
          value: stable
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
~~~

Kiểm tra rồi tạo:

~~~bash
kubectl apply --dry-run=server -f pod-demo.yaml
kubectl apply -f pod-demo.yaml
kubectl -n pod-update-lab wait --for=condition=Ready pod/web-demo --timeout=120s
kubectl -n pod-update-lab get pod web-demo -o yaml
~~~

Đọc **metadata.uid**, **spec.containers[0].image**, **status.containerStatuses**, **spec.nodeName** và **status.podIP**. Không cần sửa UID bằng tay.

### Bước 3 — Sửa label hợp lệ và xem UID

~~~bash
kubectl -n pod-update-lab label pod web-demo purpose=observability --overwrite
kubectl -n pod-update-lab get pod web-demo \
  -o jsonpath='{.metadata.name}{" UID="}{.metadata.uid}{" LABEL="}{.metadata.labels.purpose}{"\n"}'
~~~

Pod object được cập nhật nhưng **UID không đổi**. Nếu label không được sử dụng trong selector quan trọng, thao tác không đòi tạo Pod mới; tuy nhiên ảnh hưởng thực tế của label phụ thuộc các resource đang chọn Pod đó.

### Bước 4 — Đổi image trực tiếp trong cùng Pod

~~~bash
kubectl -n pod-update-lab set image pod/web-demo web=nginx:1.27.5-alpine
kubectl -n pod-update-lab get pod web-demo -o wide
kubectl -n pod-update-lab get pod web-demo \
  -o jsonpath='{.metadata.uid}{" IMAGE="}{.spec.containers[0].image}{"\n"}'
~~~

Khi API chấp nhận cập nhật image, **Pod UID vẫn như bước 2**. Quan sát container status, readiness và events để xác minh kubelet thực sự sử dụng image mới; một Pod có image trong spec được cập nhật chưa chắc container mới đã chạy thành công.

### Bước 5 — Thử thay env bằng dry-run (kỳ vọng bị từ chối)

Lệnh sau dùng cú pháp quoting của **Bash**, cố bổ sung env vào container hiện hữu:

~~~bash
kubectl -n pod-update-lab patch pod web-demo \
  --type=strategic \
  --dry-run=server \
  -p '{"spec":{"containers":[{"name":"web","env":[{"name":"APP_MODE","value":"changed"}]}]}}'
~~~

Với một Pod đã tạo theo ví dụ, thay **spec.containers[*].env** không nằm trong nhóm cập nhật Pod thông thường. API dự kiến từ chối với lỗi xác thực thay đổi bất biến, thường là **422**. **--dry-run=server** giúp kiểm nghiệm mà không lưu thay đổi nếu phép thử được chấp nhận; thông điệp lỗi thực tế phụ thuộc phiên bản và admission policy.

**Cách làm đúng với Deployment:** sửa env trong **Deployment.spec.template.spec.containers[*].env** rồi theo dõi rollout tạo Pod thay thế.

### Bước 6 — Xóa hẳn Pod trần và tạo lại từ manifest

Lưu ý file **pod-demo.yaml** vẫn mô tả **image nginx:1.27.5**; ví dụ này cố ý để thấy lần tạo mới dùng lại manifest gốc.

~~~bash
kubectl -n pod-update-lab delete pod web-demo --wait=true
kubectl apply -f pod-demo.yaml
kubectl -n pod-update-lab get pod web-demo \
  -o jsonpath='{.metadata.name}{" UID="}{.metadata.uid}{" IMAGE="}{.spec.containers[0].image}{"\n"}'
~~~

Kết quả kỳ vọng:

- **name** vẫn là **web-demo** vì bạn tái sử dụng tên.
- **UID** mới khác UID trước khi xóa.
- Image lấy theo manifest tạo mới, không tự giữ sửa đổi image thủ công trước đó.
- Pod có thể nhận IP, node và container ID khác, tùy scheduler/runtime.

Nếu xóa chưa hoàn tất hoặc có finalizer bất thường, không ép tạo lại hay bỏ qua thông báo; hãy đọc **deletionTimestamp**, finalizers và events trước.

### Bước 7 — Dọn bài lab

~~~bash
kubectl -n pod-update-lab delete pod web-demo --ignore-not-found
~~~

Chỉ xóa namespace nếu bạn tạo riêng cho lab và đã xác nhận không có tài nguyên của người khác bên trong.

## 13. Bảng lựa chọn thao tác theo nhu cầu

| Mong muốn | Có nên sửa trực tiếp Pod đang chạy? | Cách thường dùng với workload do Deployment quản lý |
| --- | --- | --- |
| Gắn label/annotation phục vụ quan sát | Có thể, nếu không ảnh hưởng selector/policy | Cập nhật Pod template nếu muốn duy trì cho các Pod tương lai |
| Thay image ứng dụng | Có ngoại lệ API cho Pod hiện hữu | **kubectl set image deployment/...** hoặc sửa GitOps/manifest để rollout |
| Thay env/command/args | Thông thường không | Sửa **spec.template**, rollout Pod mới |
| Thêm sidecar chính | Thông thường không | Sửa Pod template, rollout Pod mới |
| Thêm container debug tạm | Qua **ephemeralcontainers** nếu được phép | Dùng kubectl debug đúng mục đích; không đổi template ứng dụng |
| Đổi node/pool, affinity | Không chuyển Pod đã schedule tại chỗ | Sửa Pod template, để scheduler chọn node cho Pod mới |
| Đổi volumeMounts/volume source | Thông thường không | Rollout cẩn thận với PVC và consistency |
| Tăng số replicas | Không sửa từng Pod | Đổi **Deployment.spec.replicas** hoặc HPA |
| Đổi CPU/memory | Có thể có cơ chế in-place resize tùy cluster | Kiểm tra resize support; sửa Pod template nếu muốn rollout định nghĩa resource mới |
| Nạp lại ConfigMap vào env | Không tự cập nhật env của process | Restart/rollout ứng dụng hoặc quy trình reload phù hợp |
| Khởi động lại một container lỗi | Kubelet có thể restart theo policy/liveness | Khắc phục nguyên nhân trước; không dùng delete Pod để che lỗi |
| Thay Pod hoàn toàn | Không phải in-place update | Controller tạo Pod mới, theo dõi availability và rollout |

## 14. Xử lý lỗi khi thay đổi Pod

| Dấu hiệu | Khả năng liên quan | Hướng kiểm tra |
| --- | --- | --- |
| **422 Unprocessable Entity**: Pod updates may not change fields... | Đã cố sửa trường Pod spec bất biến | Đọc chi tiết field bị từ chối; sửa template ở controller hoặc tạo Pod mới |
| **403 Forbidden** | RBAC hoặc admission policy không cho thao tác | Xem identity, context, namespace, resource/subresource, verb |
| **409 Conflict** | ResourceVersion hoặc field ownership không phù hợp | Đọc object mới nhất, phân tích managedFields/desired state, retry an toàn |
| Pod spec đã có image mới nhưng container cũ vẫn còn hoặc Pod chưa Ready | Kubelet chưa xử lý xong, image lỗi hoặc ứng dụng không Ready | Xem describe Pod, container status, events và logs |
| ImagePullBackOff/ErrImagePull sau cập nhật | Tag sai, thiếu image platform, quyền registry hoặc mạng | Kiểm tra registry, image pull secret, OS/architecture và node connectivity |
| Pod mới Pending sau thay scheduling/resource | Không node nào phù hợp, thiếu capacity, taints/affinity | Kiểm tra requests, node labels, taints, PV topology, scheduler events |
| Pod mới Running nhưng Service không có backend | Selector Service không khớp Pod labels hoặc Pod chưa Ready | Kiểm tra Service, Pod labels, EndpointSlice và readiness |
| Đổi env qua ConfigMap nhưng ứng dụng vẫn dùng giá trị cũ | Env được snapshot lúc container start | Rollout/restart có kiểm soát hoặc ứng dụng reload nếu dùng volume |
| Pod Terminating lâu | Graceful shutdown, finalizer, node unreachable, volume unmount | Kiểm tra deletionTimestamp, finalizers, events, kubelet/storage |
| Sửa Pod chạy được nhưng sau đó thay đổi biến mất | Pod bị controller tái tạo từ template cũ | Kiểm tra ownerReferences, Deployment template và GitOps source |
| Rollout mới không hoàn tất | Image, readiness, quota, capacity hoặc cấu hình mới lỗi | rollout status, describe Deployment/Pod, events, logs |

Một quy trình điều tra dễ áp dụng:

~~~bash
kubectl config current-context
kubectl -n pod-update-lab get pod web-demo -o yaml
kubectl -n pod-update-lab describe pod web-demo
kubectl -n pod-update-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n pod-update-lab logs pod/web-demo -c web --previous
~~~

**--previous** chỉ có log khi từng tồn tại một instance container trước đó; nếu container chưa khởi động hoặc image chưa kéo được thì không có previous logs là bình thường.

### Tình huống A: muốn đổi APP_MODE nhưng PATCH Pod báo immutable field

Đừng thêm quyền RBAC bừa bãi hoặc dùng force delete ngay. Kiểm tra Pod có owner không; nếu do Deployment quản lý, sửa **env** trong Pod template ở nguồn cấu hình, xem diff, áp dụng rồi theo dõi rollout. Nếu là Pod trần, cần thiết kế bước thay Pod mới và cân nhắc gián đoạn.

### Tình huống B: đã đổi Pod image thành công nhưng không giữ được ở lần tiếp theo

Nếu Pod do ReplicaSet quản lý, Pod mới được tạo từ **Deployment.spec.template**. Sửa image đúng nguồn cấu hình của Deployment/GitOps để lần tạo mới tiếp tục dùng image mong muốn.

### Tình huống C: đổi nodeSelector nhưng Pod vẫn chạy ở node cũ

Pod được gán node không tự động schedule lại. Đối với Deployment, thay ràng buộc trong Pod template rồi rollout. Kiểm tra capacity, nodeSelector/affinity và taints trước khi thay đổi, đặc biệt khi chuyển giữa amd64/arm64 hoặc Linux/Windows.

### Tình huống D: scale tăng nhưng Pod không Ready

Scale tăng số Pod mong muốn mà không nhất thiết thay Pod cũ. Pod mới có thể Pending vì thiếu node, CrashLoopBackOff vì ứng dụng, hoặc không được Service chọn vì label sai. HPA cũng không tự tạo capacity hay sửa image lỗi. Cần phân biệt lỗi scheduling, runtime và networking.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Pod là object YAML nên field nào cũng PATCH được” | Pod spec bị giới hạn update; chỉ có một số ngoại lệ được API cho phép |
| “Đổi image của Pod tương đương Deployment rollout” | Pod image update giữ Pod UID nếu không tạo lại; Deployment rollout tạo Pod mới |
| “Restart container làm đổi Pod UID” | Container ID có thể đổi nhưng Pod UID thường giữ nguyên |
| “Pod mới cùng tên nghĩa là vẫn cùng Pod cũ” | UID mới phân biệt lần tồn tại mới |
| “Đổi nodeSelector là chuyển Pod sang node khác” | Pod đang schedule không tự chuyển; thường cần Pod thay thế |
| “Thêm env vào ConfigMap là process tự có env mới” | Env được truyền khi container start; cần reload/restart theo cách phù hợp |
| “Thay resources trong Deployment sẽ resize toàn bộ Pod tại chỗ” | Đổi Pod template của Deployment thường tạo rollout, khác in-place Pod resize |
| “Rollout restart chỉ restart process trong Pod” | Đây là thay Pod template và triển khai Pod thay thế |
| “Đổi metadata.annotations của Deployment luôn rollout” | Chỉ thay **spec.template** mới kích hoạt rollout theo cơ chế Deployment |
| “kubectl delete pod luôn có Pod thay thế” | Chỉ khi controller quản lý desired replicas hoặc có cơ chế tái tạo khác |
| “API apply thành công nghĩa ứng dụng đã Ready” | Cần kiểm tra controller status, Pod conditions, EndpointSlice và traffic |
| “Force delete giải quyết mọi Pod Terminating” | Có thể gây rủi ro dữ liệu/tài nguyên; cần tìm nguyên nhân trước |

## 16. Câu hỏi tự kiểm tra

1. Tại sao Pod object có thể giữ UID khi container restart nhưng lại có UID mới khi Deployment rollout?
2. Có thể cập nhật trực tiếp field **image** và **env** của container trong Pod đang tồn tại theo cùng cách không? Vì sao?
3. Với Pod do Deployment quản lý, vì sao việc sửa trực tiếp image có thể không bền qua lần tạo Pod tiếp theo?
4. Nếu muốn chuyển workload từ node amd64 sang arm64, bạn phải kiểm tra những điều kiện nào ngoài nodeSelector?
5. Sửa **metadata.annotations** của Deployment và sửa **spec.template.metadata.annotations** khác nhau thế nào?
6. Thay dữ liệu ConfigMap dùng qua **env** và qua **volume mount** có thể ảnh hưởng process theo hai cách nào?
7. Tính năng in-place Pod resize khác việc sửa CPU/memory trong Deployment Pod template ra sao?
8. Khi API từ chối cập nhật Pod vì immutable field, bạn nên xác định owner/controller và thiết kế thay đổi như thế nào?
9. Tại sao lệnh **kubectl rollout restart** có thể làm Pod UID thay đổi trong khi lệnh **kubectl label pod** thường không?
10. Một Pod mới chạy được nhưng Service không có endpoint Ready. Cần kiểm tra label selector, port, readiness và những thành phần nào?

**Ghi nhớ:** **Pod là đơn vị có nhiều ràng buộc bất biến sau khi tạo**. Hãy dùng cập nhật trực tiếp cho đúng nhóm field được phép, hiểu rõ các subresource/feature như ephemeral container và resize, đồng thời sửa **Pod template của workload controller** khi cần đổi cấu hình ứng dụng bền vững. Luôn xác minh **UID, rollout, Pod readiness, events và Service endpoints** để phân biệt API cập nhật thành công với workload thực sự đã sẵn sàng.
