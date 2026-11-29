# RollingUpdate, maxSurge và maxUnavailable

Trong Kubernetes, thay đổi `Deployment.spec.template` không chỉ là thay một chuỗi image: Deployment controller cần chuyển dần từ các Pod thuộc **ReplicaSet cũ** sang các Pod thuộc **ReplicaSet mới**, trong khi ứng dụng vẫn đáp ứng mức độ sẵn sàng đã cam kết. Hai tham số quan trọng nhất điều chỉnh quá trình này là **`maxSurge`** (cho phép tăng thêm bao nhiêu Pod tạm thời) và **`maxUnavailable`** (cho phép thiếu bao nhiêu Pod khả dụng trong lúc cập nhật).

Bài học thuộc chương **ReplicaSet và Deployment**. Khi triển khai, cập nhật, giám sát và xử lý sự cố workload theo **trạng thái mong muốn**, bạn cần hiểu RollingUpdate để dự trù CPU/memory, xác định yêu cầu readiness, bảo vệ tính sẵn sàng của Service, đọc status rollout và biết khi nào nên dừng hoặc khôi phục.

Sau bài học, bạn có thể:

- Giải thích quan hệ Deployment → ReplicaSet → Pod trong một **RollingUpdate** và phân biệt chiến lược này với **Recreate**.
- Tính đúng giới hạn `maxSurge` và `maxUnavailable` khi khai báo số nguyên hoặc phần trăm, kể cả quy tắc làm tròn khác nhau.
- Mô tả trình tự tăng ReplicaSet mới và giảm ReplicaSet cũ, có xét readiness và `minReadySeconds`.
- Nhận biết việc Pod đang `Terminating` vẫn tiêu thụ tài nguyên và có thể làm số Pod quan sát được vượt giới hạn tính từ các replica không terminating.
- Thực hành cấu hình, kích hoạt, giám sát, tạm dừng, tiếp tục và khôi phục rollout bằng `kubectl`.
- Chẩn đoán rollout kẹt vì thiếu capacity, image lỗi, readiness không đạt, quota, scheduling hoặc cấu hình không tương thích.

## 1. RollingUpdate hoạt động trong hệ thống trạng thái mong muốn

Deployment mô tả số replica và Pod template cần duy trì. **Deployment controller** thường tạo hoặc điều chỉnh **ReplicaSet** ứng với các Pod template khác nhau; mỗi ReplicaSet lại duy trì các Pod của mình. Scheduler phân bổ Pod mới lên node; kubelet và runtime tạo container; Pod readiness giúp controller quyết định tiến độ.

~~~mermaid
flowchart TD
    DEV["Kỹ sư thay đổi Deployment.spec.template"] --> API["kube-apiserver"]
    API --> DC["Deployment controller"]
    DC --> OLD["ReplicaSet cũ: phiên bản A"]
    DC --> NEW["ReplicaSet mới: phiên bản B"]
    OLD --> P1["Các Pod A"]
    NEW --> P2["Các Pod B"]
    P2 --> S["Scheduler chọn node"]
    S --> K["Kubelet tải image, tạo container, chạy probes"]
    K --> STATUS["Pod conditions / readiness / availability"]
    STATUS --> DC
    STATUS --> ES["EndpointSlice / Service"]
~~~

Controller liên tục quan sát `spec` và `status` rồi **reconcile** cho tới khi đạt trạng thái mục tiêu hoặc gặp điều kiện cản trở. Một lần `kubectl apply` thành công chỉ chứng minh yêu cầu đã được API chấp nhận; không chứng minh rollout đã hoàn tất.

### Khi nào Deployment tạo ReplicaSet mới?

Thay đổi **`spec.template`** (chẳng hạn image, env, container resources, Pod labels, annotation hoặc probes) thường tạo một revision Pod template mới; Deployment điều phối ReplicaSet tương ứng. Nếu chỉ thay `spec.replicas`, controller thường **scale** các ReplicaSet phù hợp, không nhất thiết sinh ReplicaSet mới.

`kubectl rollout restart` cập nhật annotation trong Pod template để yêu cầu khởi tạo Pod mới, ngay cả khi chuỗi image không đổi. Tuy nhiên, **restart không chứng minh đã lấy image mới** nếu tag có thể thay đổi và cache/pull policy khác nhau.

| Thành phần | Trách nhiệm |
| --- | --- |
| **Deployment** | Khai báo replicas, strategy, Pod template và theo dõi tiến độ/availability |
| **Deployment controller** | Điều chỉnh replica của ReplicaSet cũ/mới theo RollingUpdate và status |
| **ReplicaSet controller** | Tạo/xóa Pod để đạt số replica mà ReplicaSet được giao |
| **Scheduler** | Chọn node phù hợp cho Pod mới, xét requests, affinity, taints, topology… |
| **Kubelet/runtime** | Kéo image, chạy container, thực hiện probes, báo trạng thái |
| **EndpointSlice/Service dataplane** | Duy trì endpoint và chuyển tiếp traffic theo cơ chế networking của cluster |

Chỉ RollingUpdate không tự tạo ra “zero downtime” ở tầng ứng dụng. Mức sẵn sàng thực tế còn phụ thuộc probes, số Pod, khả năng xử lý tải, kết nối đang mở, quá trình shutdown và hạ tầng bên ngoài.

## 2. Cấu hình RollingUpdate trong Deployment

Một Deployment có cấu hình minh bạch:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: rollout-lab
  labels:
    app: checkout
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 180
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
            failureThreshold: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
~~~

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `spec.replicas` | Số Pod mong muốn sau khi hội tụ; có thể bị HPA điều chỉnh qua Scale API |
| `strategy.type: RollingUpdate` | Cập nhật từng đợt, xen kẽ ReplicaSet mới và cũ |
| `maxSurge` | Số Pod **vượt quá desired replicas** được phép tạo thêm trong khi rollout, tính theo số nguyên hoặc phần trăm |
| `maxUnavailable` | Số Pod **không khả dụng tối đa** được cho phép trong rollout so với desired replicas |
| `minReadySeconds` | Số giây Pod cần duy trì Ready liên tục (không crash) để được tính là Available |
| `progressDeadlineSeconds` | Giới hạn thời gian chờ tiến độ trước khi Deployment đánh dấu không đạt deadline |
| `revisionHistoryLimit` | Số ReplicaSet revision cũ được giữ phục vụ tra cứu/rollback, khi đã đủ điều kiện dọn |
| `readinessProbe` | Kiểm tra container có sẵn sàng nhận traffic; ảnh hưởng Pod Ready |
| `terminationGracePeriodSeconds` | Thời gian cho Pod dừng có kiểm soát sau yêu cầu xóa |

Nếu `strategy` không được khai báo, Deployment dùng **RollingUpdate** theo mặc định. Khi không khai báo các tham số RollingUpdate, giá trị mặc định phổ biến của **cả `maxSurge` và `maxUnavailable` đều là `25%`**. Để triển khai có thể dự đoán, hãy cấu hình tường minh theo đặc tính dịch vụ.

**Tính hợp lệ:** cả hai giá trị có thể là số nguyên không âm hoặc chuỗi phần trăm không âm; với RollingUpdate, không thể cấu hình đồng thời **`maxSurge: 0` và `maxUnavailable: 0`** vì không còn cách nào tiến hành cập nhật. Với `type: Recreate`, không cấu hình hai tham số RollingUpdate.

## 3. maxSurge và maxUnavailable thực sự giới hạn điều gì?

Gọi:

- **R** = `spec.replicas` của Deployment tại thời điểm tính toán.
- **S** = giá trị `maxSurge` sau quy đổi về số Pod.
- **U** = giá trị `maxUnavailable` sau quy đổi về số Pod.

Hai giới hạn quan trọng của RollingUpdate:

\[
\text{Số replica không terminating được tính vào rollout} \;\lesssim\; R + S
\]

\[
\text{Số Pod Available mục tiêu tối thiểu trong rollout} = R - U
\]

Ký hiệu `\lesssim` nhắc rằng công thức giới hạn số **replica do chiến lược điều phối**, không phải cam kết giới hạn số Pod vật lý quan sát ở mọi thời điểm: Pod đang `Terminating` có thể còn hiện diện, và các tình huống bất thường như controller/node chậm hội tụ cũng tạo độ trễ. `R-U` là ngưỡng availability controller cố duy trì khi điều phối theo chiến lược, **không phải lời hứa hạ tầng sẽ luôn giữ được ngưỡng đó** nếu Pod hoặc node đột ngột lỗi.

### 3.1. maxSurge quyết định chỗ trống cho phiên bản mới

Với `replicas: 3`, `maxSurge: 1`, trong quá trình rollout Deployment có thể tạm chạy **tối đa 4 replica được điều phối** (3 desired + 1 surge). ReplicaSet mới có thể tạo một Pod trước khi controller giảm bớt Pod cũ, nhờ đó có cơ hội giữ đủ capacity phục vụ.

Nếu đặt `maxSurge: 0`, controller không chủ động tạo vượt quá số replica mong muốn. Nó có thể cần giảm Pod cũ trước khi tạo Pod mới, nên `maxUnavailable` phải cho phép ít nhất một mức độ thiếu availability để rollout tiến lên.

**Surge là số Pod, không phải số CPU/memory dự phòng.** Pod mới vẫn cần được scheduler gán node và có đủ quota, IP, volume/attachment, registry và tài nguyên thực tế. Nếu cluster chỉ đủ chạy đúng ba Pod mà không có chỗ cho Pod thứ tư, cấu hình surge 1 có thể khiến rollout chờ.

### 3.2. maxUnavailable quyết định mức thiếu Pod khả dụng

Với `replicas: 3`, `maxUnavailable: 0`, controller tránh **chủ động giảm availability xuống dưới ba** trong rollout. Nó thường chờ Pod mới **Available** trước khi giảm Pod cũ đang Available.

Với `maxUnavailable: 1`, hệ thống cho phép trong quá trình cập nhật chỉ còn **hai Pod Available** theo ngưỡng chiến lược. Đối với dịch vụ cần ít nhất ba Pod để gánh tải, giá trị 1 có thể gây suy giảm phục vụ dù mọi thao tác Kubernetes đều hợp lệ.

“Unavailable” ở đây liên quan tính **Available** của workload, không đơn thuần là Pod thiếu ở API hoặc Pod có phase khác Running. Pod Running nhưng readiness thất bại vẫn có thể không Available.

### 3.3. Số nguyên và phần trăm

Có thể dùng:

~~~yaml
maxSurge: 2
maxUnavailable: 1
~~~

hoặc:

~~~yaml
maxSurge: 25%
maxUnavailable: 25%
~~~

Giá trị `25%` trong YAML là chuỗi và được chấp nhận như phần trăm; nếu muốn biểu thị rõ cũng có thể dùng `"25%"`. Trong những manifest được templating bởi Helm/Kustomize hoặc công cụ khác, cần đảm bảo dữ liệu cuối cùng là số nguyên hoặc chuỗi phần trăm theo API.

**Điểm dễ nhầm quan trọng nhất:** khi quy đổi phần trăm, Kubernetes làm tròn **`maxSurge` lên (ceil)** và làm tròn **`maxUnavailable` xuống (floor)**.

### 3.4. Ví dụ tính toán theo quy tắc làm tròn

Với cả hai giá trị đều `25%`:

| Desired replicas (R) | S = ceil(25% × R) | U = floor(25% × R) | Giới hạn rollout R + S | Mức Available tối thiểu R − U |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 2 | 1 |
| 2 | 1 | 0 | 3 | 2 |
| 3 | 1 | 0 | 4 | 3 |
| 4 | 1 | 1 | 5 | 3 |
| 5 | 2 | 1 | 7 | 4 |
| 10 | 3 | 2 | 13 | 8 |

Ví dụ với `R=3`:

\[
S = \lceil 0.25 \times 3 \rceil = \lceil 0.75 \rceil = 1
\]

\[
U = \lfloor 0.25 \times 3 \rfloor = \lfloor 0.75 \rfloor = 0
\]

Vì vậy cấu hình mặc định `25%`/`25%` với ba replicas thực tế cho phép **một Pod surge và không chủ động mất Pod Available nào**. Nhưng khi scale lên bốn replicas, cùng cấu hình có `U=1`, nghĩa là có thể giảm số Available xuống ba. Đừng suy diễn phần trăm thành cùng một số Pod cho mọi quy mô.

**Độ lệch theo HPA:** khi HPA thay `spec.replicas` từ 3 thành 10 trong lúc rollout, giới hạn tính từ **R mới**. Giới hạn surge/unavailable phụ thuộc desired replica hiện tại, không cố định ở những con số của lần bắt đầu rollout.

## 4. Đường đi của một RollingUpdate từng bước

Giả sử Deployment `checkout` đang có **ba Pod phiên bản A**, tất cả đều Available. Sau khi đổi Pod template sang phiên bản B:

~~~text
R = 3, maxSurge = 1, maxUnavailable = 0
Điều kiện availability: minReadySeconds = 10
~~~

Một quá trình hội tụ có thể diễn ra như sau:

| Giai đoạn | ReplicaSet A (cũ) | ReplicaSet B (mới) | Tổng replica đang điều phối | Available tối thiểu cần bảo vệ |
| --- | ---: | ---: | ---: | ---: |
| Trước rollout | 3 | 0 | 3 | 3 |
| Tạo Pod B đầu tiên | 3 | 1 | 4 | 3 |
| B đầu tiên đã Available, giảm A | 2 | 1 | 3 | 3 |
| Tạo Pod B tiếp theo | 2 | 2 | 4 | 3 |
| B tiếp theo Available, giảm A | 1 | 2 | 3 | 3 |
| Tạo Pod B cuối | 1 | 3 | 4 | 3 |
| B cuối Available, giảm A | 0 | 3 | 3 | 3 |

Đây là **một trình tự minh họa**. Deployment controller có thể thực hiện nhiều bước hoặc cập nhật status theo nhịp khác, tùy readiness, tải API, tốc độ scheduling và trạng thái ReplicaSet. Khi A đã được yêu cầu xóa, một số Pod A có thể còn `Terminating` nên tổng **đối tượng Pod quan sát** có lúc cao hơn cột tổng replica ở bảng.

~~~mermaid
flowchart TD
    A["3 Pod A Available, 0 Pod B"] --> B["Tạo 1 Pod B: 3 A + 1 B"]
    B --> C{"B đã Ready đủ minReadySeconds?"}
    C -->|"Chưa"| W["Đợi / xem events / status"]
    W --> C
    C -->|"Rồi"| D["Giảm 1 Pod A: 2 A + 1 B"]
    D --> E["Tạo Pod B tiếp theo"]
    E --> F["Lặp tới khi 0 A + 3 B Available"]
~~~

### Một trường hợp khác: không surge, cho phép một unavailable

Với:

~~~yaml
replicas: 3
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 0
    maxUnavailable: 1
~~~

Controller có thể giảm một Pod A trước, làm còn **2 Available** để có chỗ tạo Pod B. Khi B đạt Available, mới giảm tiếp A. Cấu hình này giúp cập nhật trên cluster không có slot cho Pod thứ tư, nhưng trong giai đoạn thay thế chỉ còn hai Pod Available nên phải cân nhắc năng lực xử lý tải và mức gián đoạn chấp nhận được.

### Khi Pod mới liên tục không Ready

Với `maxSurge=1`, `maxUnavailable=0` và ba Pod A Available, controller có thể tạo **một** Pod B. Nếu B mãi `Ready=False`, controller không thể chủ động xóa Pod A đang giữ đủ ba Available, đồng thời không thể tạo thêm Pod B vì đã dùng hết slot surge. Rollout **kẹt** dù các Pod A vẫn tiếp tục phục vụ. Đây là hành vi bảo vệ availability được thiết kế, không nhất thiết là lỗi Deployment controller.

## 5. Ready, Available và minReadySeconds

Các trường nhìn gần giống nhau nhưng khác ý nghĩa:

| Đối tượng/trường | Ý nghĩa |
| --- | --- |
| `Pod.status.phase=Running` | Container có thể đang chạy, **không bảo đảm Ready** |
| `Pod.status.conditions[Ready]=True` | Pod đạt điều kiện readiness ở cấp Pod |
| `Deployment.status.readyReplicas` | Số replica có Pod Ready |
| `Deployment.status.availableReplicas` | Số replica đã Ready đủ thời gian yêu cầu và đạt điều kiện Available |
| `Deployment.status.updatedReplicas` | Số replica thuộc Pod template đang được triển khai |
| `Deployment.status.replicas` | Số replica Pod thuộc Deployment đang được controller ghi nhận |

Nếu `minReadySeconds: 10`, Pod phải giữ điều kiện Ready **liên tục 10 giây** mà không bị crash để được tính Available. Khi Pod Ready một lúc rồi mất readiness, bộ đếm liên tục đó không còn được thỏa. Nếu không khai báo, `minReadySeconds` mặc định bằng 0; Available có thể được ghi nhận ngay khi Pod Ready.

Ví dụ:

~~~text
Pod B vừa chạy:       Running=True, Ready=False, Available=False
Readiness mới đạt:    Ready=True, Available vẫn chờ minReadySeconds
Ready ổn định >=10s:  Available=True
Sau đó có thể giảm replica A mà không vượt maxUnavailable
~~~

**ReadinessProbe và minReadySeconds phải phản ánh đặc điểm ứng dụng.** Nếu readiness check trả 200 quá sớm, Pod có thể nhận traffic trước khi cache/warmup hoặc dependency đủ điều kiện. Nếu readiness quá chặt hoặc phụ thuộc vào dịch vụ ngoài không ổn định, rollout có thể bị chặn dù application process còn sống.

### Vì sao maxUnavailable=0 vẫn có thể có lỗi phục vụ?

`maxUnavailable=0` hạn chế **hành động của controller trong rollout**. Nó không bảo đảm ba Pod luôn khỏe nếu node hỏng đột ngột, Pod OOM, networking mất kết nối hoặc ứng dụng đột nhiên không Ready. Hơn nữa, Pod Ready theo probe vẫn có thể xử lý request lỗi nếu probe thiết kế chưa đúng. Mục tiêu vận hành phải kết hợp status Kubernetes với error rate, latency và SLO của dịch vụ.

## 6. Pod Terminating và tài nguyên cần dự phòng

Khi controller giảm replica của ReplicaSet cũ, Pod có thể chuyển sang `Terminating` và được kubelet dừng theo `terminationGracePeriodSeconds`, `preStop`, trạng thái node và quy trình cleanup. Trong thời gian này, container cũ **có thể vẫn tiêu thụ CPU/memory, IP, volume hoặc kết nối**, dù replica đang điều phối đã giảm.

Ví dụ `R=3` và `S=1`: bạn có thể nhìn thấy **nhiều hơn bốn đối tượng Pod** nếu một số Pod cũ chưa kết thúc mà các Pod mới đã được tạo trong rollout. Đây là điểm cần chú ý với quota, node allocatable và chi phí hạ tầng. Một số phiên bản/tính năng cung cấp thông tin riêng về terminating replicas; hãy kiểm tra API và feature gate thực tế trước khi dựa vào trường status đó.

Hậu quả vận hành:

- Dự trù **surge capacity** và thêm phần đệm nếu Pod shutdown chậm.
- Với image lớn, tải image kéo dài có thể khiến Pod surge chiếm CPU/memory/disk lâu hơn dự kiến.
- Với ứng dụng giữ kết nối, cần graceful shutdown, xử lý tín hiệu dừng và kết hợp Service endpoint draining.
- Với stateful workload hoặc volume giới hạn attach, thời gian detach/mount cũng có thể ảnh hưởng khả năng tạo Pod mới.

**RollingUpdate không phải thao tác tạo/xóa container tức thời.** Cấu hình số replica điều phối và thời gian Pod thật sự giải phóng tài nguyên là hai việc khác nhau.

## 7. Chọn chiến lược theo yêu cầu ứng dụng

| Yêu cầu | Cấu hình tham khảo | Đánh đổi |
| --- | --- | --- |
| Muốn giữ đủ số Pod Available trong lúc thay phiên bản | `maxSurge: 1`, `maxUnavailable: 0` | Cần dư khả năng schedule Pod mới; có thể kẹt khi thiếu slot |
| Cluster không đủ capacity để thêm Pod | `maxSurge: 0`, `maxUnavailable: 1` | Có lúc số Pod Available giảm; cần kiểm tra chịu tải |
| Workload nhiều replica và có dư capacity | `maxSurge: 25%`, `maxUnavailable: 25%` | Tốc độ cập nhật cao hơn nhưng có thể giảm availability; số lượng thay đổi theo R |
| Workload ít replica nhưng đòi hỏi phục vụ liên tục | `replicas >= 2`, `maxUnavailable: 0`, surge đủ | Chỉ hoạt động khi Pod Ready và hạ tầng có khả năng phục vụ; vẫn cần cân nhắc downtime ở tầng app |
| Ứng dụng không hỗ trợ hai phiên bản chạy song song | Cân nhắc `strategy.type: Recreate`, hoặc quy trình migration tương thích | Recreate thường tạo khoảng gián đoạn giữa phiên bản cũ và mới |

### Recreate khác RollingUpdate

`Recreate` hướng tới việc chấm dứt các Pod thuộc phiên bản cũ trước khi tạo Pod mới theo quy trình controller. Nó phù hợp với một số ứng dụng không thể chạy cùng lúc hai phiên bản, nhưng thường gây gián đoạn availability. Không cấu hình `maxSurge`/`maxUnavailable` khi dùng `Recreate`.

Đối với thay đổi database schema, giao thức hoặc event format, ngay cả RollingUpdate với `maxUnavailable=0` cũng không giúp nếu bản A và B **không tương thích khi chạy song song**. Cần thiết kế migration theo các giai đoạn có tính tương thích ngược hoặc chọn phương án triển khai phù hợp.

### maxUnavailable liên hệ với PDB thế nào?

**PodDisruptionBudget (PDB)** thường điều tiết **voluntary eviction** qua Eviction API (ví dụ thao tác `kubectl drain`), giúp kiểm soát mức gián đoạn trong bảo trì node. `maxUnavailable` trong Deployment là tham số **rolling update** của chính Deployment. PDB **không trực tiếp giới hạn việc Deployment controller xóa/điều chỉnh Pod khi rollout**, dù Pod bị unavailable trong rollout có thể ảnh hưởng cách PDB tính `disruptionsAllowed`.

Đừng dùng một PDB với kỳ vọng nó tự sửa cấu hình RollingUpdate rủi ro; cần kiểm tra cả hai cơ chế theo ngữ cảnh của chúng.

## 8. Thực hành: quan sát RollingUpdate với 3 replica

### 8.1. Điều kiện lab và manifest

Bạn cần cluster thử nghiệm có `kubectl`, quyền tạo namespace/Deployment/Service và đủ tài nguyên để chạy ít nhất bốn Pod Nginx nhỏ. Các bước dùng namespace **`rollout-lab`** riêng và không sửa ứng dụng production.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace rollout-lab
~~~

Lưu manifest sau thành `web-rollout.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rollout-lab
  labels:
    app: rollout-web
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 120
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-web
  template:
    metadata:
      labels:
        app: rollout-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 3
            failureThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rollout-lab
spec:
  selector:
    app: rollout-web
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

`nginx:stable-alpine` là tag thuận tiện cho lab, **không phải image pin digest**. Production nên xác minh artifact và pin image bằng digest, cùng chính sách registry phù hợp.

Triển khai, chờ ban đầu:

~~~bash
kubectl apply -f web-rollout.yaml
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get deployments,replicasets,pods -l app=rollout-web -o wide
kubectl -n rollout-lab get service web
~~~

Kỳ vọng Deployment có ba Pod Ready, sau đó Available khi qua `minReadySeconds=10`. Nếu timeout do registry, thiếu node capacity hoặc quota, kiểm tra `describe deployment/pod` trước khi thực hiện bước tiếp theo.

### 8.2. Ghi lại desired state, status và chiến lược

~~~bash
kubectl -n rollout-lab get deployment web -o yaml
kubectl -n rollout-lab describe deployment web
kubectl -n rollout-lab get deployment web \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,REPLICAS:.status.replicas,UPDATED:.status.updatedReplicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
~~~

Đọc `spec.strategy`, `spec.minReadySeconds`, `spec.progressDeadlineSeconds`, `metadata.generation`, `status.observedGeneration` và `status.conditions`.

### 8.3. Kích hoạt RollingUpdate và theo dõi ReplicaSet cũ/mới

Ở terminal thứ nhất, quan sát:

~~~bash
kubectl -n rollout-lab get deployments,replicasets,pods -l app=rollout-web -w
~~~

Ở terminal thứ hai:

~~~bash
kubectl -n rollout-lab rollout restart deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab get replicasets -l app=rollout-web
~~~

Lệnh `rollout restart` làm thay đổi annotation trong `spec.template`, vì thế Deployment tạo/điều chỉnh ReplicaSet revision mới. Bạn có thể thấy Pod mới xuất hiện, đạt Ready, chờ đủ `minReadySeconds`, rồi Pod cũ giảm dần. Ở terminal watch, nhấn `Ctrl+C` khi kết thúc.

**Quan sát cần ghi lại:**

1. ReplicaSet cũ và mới đều tồn tại trong lúc rollout.
2. Tổng replica không terminating được điều phối thường không vượt `R + maxSurge = 4`.
3. Controller cố duy trì ít nhất `R − maxUnavailable = 3` Pod Available.
4. Pod đã yêu cầu xóa có thể vẫn `Terminating` và xuất hiện trong danh sách, nên tổng đối tượng Pod ở một thời điểm có thể vượt 4.
5. Khi rollout hoàn tất, ReplicaSet mới có ba replica và ReplicaSet cũ thường về 0 replica; ReplicaSet cũ có thể được giữ vì `revisionHistoryLimit`.

### 8.4. Kiểm tra tiến độ bằng JSONPath và events

~~~bash
kubectl -n rollout-lab get deployment web \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\t"}{.status.updatedReplicas}{"\t"}{.status.readyReplicas}{"\t"}{.status.availableReplicas}{"\n"}'

kubectl -n rollout-lab get events --sort-by=.lastTimestamp
kubectl -n rollout-lab get endpointslices -l kubernetes.io/service-name=web
~~~

`observedGeneration` bắt kịp `generation` cho biết controller đã quan sát cấu hình mới; **chưa chứng minh Pod mới đã Available**. Để kết luận phải đọc số replica, conditions và trạng thái rollout. EndpointSlice cho biết endpoint sẵn sàng theo logic Service, không tự đo được tỷ lệ request thành công.

## 9. Bài lab mở rộng: cố ý làm rollout bị kẹt vì readiness

Mục đích là chứng minh `maxSurge=1` và `maxUnavailable=0` bảo vệ Pod cũ trong khi Pod mới không Ready. Chỉ làm trong namespace `rollout-lab` vừa tạo.

### 9.1. Tạo template mới với readiness probe sai

Sau khi Deployment đã ổn định, dùng **JSON Patch** thay đường dẫn probe từ `/` sang một đường dẫn Nginx không có:

~~~bash
# Cú pháp Bash/Unix shell; lệnh cố ý tạo rollout lỗi để quan sát.
kubectl -n rollout-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/not-found-for-training"}]'
~~~

Đây là thay đổi `spec.template` nên sẽ sinh revision/ReplicaSet tương ứng. Những Pod mới thường có `phase=Running`, nhưng `Ready=False` vì readinessProbe nhận HTTP 404. Controller chỉ có thể tạo một Pod mới trong surge slot và không được chủ động giảm Pod cũ đang giữ ba Available theo `maxUnavailable=0`.

### 9.2. Theo dõi biểu hiện kẹt

~~~bash
kubectl -n rollout-lab get deployment,replicaset,pods -l app=rollout-web -o wide
kubectl -n rollout-lab describe deployment web
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
kubectl -n rollout-lab rollout status deployment/web --timeout=45s
~~~

Lệnh `rollout status --timeout=45s` có thể thoát với lỗi timeout **ở phía client** vì rollout chưa hoàn tất. Điều đó khác với **`progressDeadlineSeconds: 120`**: khi không có tiến triển đủ lâu theo cơ chế controller, Deployment có thể đặt condition `Progressing=False` với reason **`ProgressDeadlineExceeded`**. Tùy lúc chạy và các sự kiện khác, bạn có thể chưa thấy condition deadline ngay trong 45 giây đầu.

**Deployment không tự rollback chỉ vì báo `ProgressDeadlineExceeded`**. Controller vẫn tiếp tục cố điều hòa và hệ thống vận hành cần có cảnh báo hoặc automation phù hợp nếu muốn tự quyết định rollback.

### 9.3. Khôi phục bằng cách sửa desired state

Khôi phục đường dẫn readiness probe của Pod template:

~~~bash
kubectl -n rollout-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/"}]'

kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get deployments,replicasets,pods -l app=rollout-web
~~~

Sau khi Pod mới có readiness hợp lệ, controller tiếp tục hội tụ theo template hiện hành. Nếu đã có một revision trùng template được khôi phục, Deployment có thể dùng lại ReplicaSet phù hợp thay vì luôn tạo một ReplicaSet hoàn toàn mới. Nếu còn lỗi capacity/image/network, phải xử lý nguyên nhân đó; sửa probe đơn độc sẽ không giúp.

**Không xóa các Pod cũ đang phục vụ chỉ để “đẩy nhanh” rollout lỗi**. Với `maxUnavailable=0`, mục tiêu chính là bảo vệ availability trong lúc bạn sửa template.

### 9.4. Dọn môi trường thực hành

~~~bash
kubectl delete namespace rollout-lab
~~~

Chỉ thực hiện khi chắc chắn namespace này được tạo riêng cho lab và không chứa tài nguyên/dữ liệu cần giữ. Lệnh xóa toàn bộ tài nguyên namespaced bên trong.

## 10. Điều khiển rollout: pause, resume, undo và scaling

### 10.1. Pause và resume

Khi cần gom nhiều thay đổi template thành một revision hoặc tạm dừng rollout trong lúc phân tích:

~~~bash
kubectl -n <NAMESPACE> rollout pause deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> -o yaml
kubectl -n <NAMESPACE> rollout resume deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

Pause khiến Deployment controller tạm ngừng tiến hành các cập nhật template tiếp theo; thao tác scale `spec.replicas` có thể vẫn được xử lý. Không coi pause là hành động đóng băng toàn bộ Pod hoặc chặn node failure, image pull, kubelet restart hay thay đổi từ controller khác.

### 10.2. Undo và giới hạn rollback

~~~bash
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout undo deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

`rollout undo` đưa Deployment về một Pod template của revision trước nếu lịch sử còn. Nó **không** tự đảo ngược migration database, external side effects, queue message hoặc API compatibility. Nếu image dùng mutable tag, revision cũ cũng không chắc tạo đúng binary cũ; nên dùng image digest được xác minh và giữ artifact đủ lâu.

Nếu Deployment đang pause, cần cân nhắc resume trước khi chờ tiến độ/undo theo workflow thực tế. Tình trạng rollback còn phụ thuộc lịch sử ReplicaSet và chính sách `revisionHistoryLimit`.

### 10.3. Scale trong lúc rollout

Khi thay số replica giữa rollout, Deployment có thể phân bổ mức scale giữa ReplicaSet đang hoạt động theo cơ chế **proportional scaling** để duy trì tương quan giữa phiên bản cũ và mới. Vì vậy việc HPA hoặc `kubectl scale` thay `spec.replicas` có thể làm tổng Pod và ngưỡng `maxSurge`/`maxUnavailable` thay đổi ngay giữa quá trình cập nhật.

~~~bash
kubectl -n <NAMESPACE> get hpa
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> \
  -o jsonpath='{.spec.replicas}{"\n"}'
~~~

Nếu Deployment có HPA, scale thủ công có thể sớm bị HPA điều chỉnh lại theo metrics. Trong production nên làm rõ chủ thể chịu trách nhiệm replicas trước khi can thiệp.

## 11. Theo dõi trạng thái và điều kiện hoàn tất rollout

Lệnh đọc nhanh:

~~~bash
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,REPLICAS:.status.replicas,UPDATED:.status.updatedReplicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'

kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

| Trường/condition | Cần hiểu |
| --- | --- |
| `metadata.generation` | Thế hệ thay đổi spec của đối tượng |
| `status.observedGeneration` | Thế hệ Deployment controller đã quan sát |
| `status.updatedReplicas` | Số replica chạy Pod template mới |
| `status.readyReplicas` | Số replica Pod đã Ready |
| `status.availableReplicas` | Số replica đã Available theo readiness và minReadySeconds |
| `status.unavailableReplicas` | Số replica đang thiếu availability theo trạng thái controller báo |
| `Progressing` | Deployment có tiến độ rollout hoặc đã gặp deadline tiến độ |
| `Available` | Mức availability thỏa yêu cầu theo logic Deployment |

Một Deployment thường được xem rollout hoàn thành khi controller đã quan sát spec mới, số replica cập nhật đạt desired, không còn replica cũ đang được tính là hoạt động và các replica cần thiết đã Available. Lệnh `kubectl rollout status` giúp chờ đánh giá từ Kubernetes; **không nên chỉ dựa trên `updatedReplicas=replicas`** nếu Pod mới chưa Ready/Available.

### progressDeadlineSeconds không phải cơ chế tự rollback

Với `progressDeadlineSeconds`, Kubernetes đánh dấu trạng thái khi rollout không có tiến độ đủ lâu. Reason `ProgressDeadlineExceeded` cho phép monitoring/automation phát hiện kẹt. Bản thân Deployment controller **không tự động rollback** theo điều kiện này. Cần có runbook quy định khi nào tiếp tục chờ, khi nào sửa manifest, khi nào `rollout undo` hoặc can thiệp hạ tầng.

### revisionHistoryLimit cũng có giới hạn

`revisionHistoryLimit` kiểm soát số ReplicaSet cũ được giữ để xem/rollback, nhưng việc dọn revision có thể phải chờ các ReplicaSet đủ điều kiện và rollout hoàn tất. Giá trị thấp làm giảm số phiên bản có thể quay lại; giá trị cao giữ nhiều metadata. Quyết định dựa trên nhu cầu rollback và công cụ GitOps/CI/CD.

## 12. Xử lý sự cố RollingUpdate theo chuỗi phụ thuộc

Đừng chỉ nhìn cột `READY` trong bảng Pod rồi kết luận controller lỗi. Đi từ **Deployment desired state → ReplicaSet → Pod → node/runtime/network/volume**:

~~~bash
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> get replicasets -o wide
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

| Triệu chứng | Khâu cần kiểm tra | Gợi ý khắc phục |
| --- | --- | --- |
| ReplicaSet mới không tạo Pod dù còn surge | Controller events, quota, admission, RBAC, `spec.selector` | Xử lý lỗi tạo Pod, quota hoặc admission; không sửa trực tiếp ReplicaSet thuộc Deployment khi chưa rõ nguyên nhân |
| Pod mới `Pending`, `FailedScheduling` | CPU/memory requests, nodes, taints, affinity, PV topology | Bổ sung capacity hoặc chỉnh scheduling constraints có căn cứ |
| Pod mới `ImagePullBackOff` | Image tag/digest, registry credentials, node→registry network | Sửa image/Secret/CA/registry policy tại nguồn cấu hình |
| Pod mới `Running` nhưng chưa Ready | Readiness probe, ứng dụng, dependency, custom readiness gates | Sửa endpoint/port/config; xem log container |
| Pod Ready nhưng chưa Available | `minReadySeconds` và thời gian Ready liên tục | Chờ đủ khoảng hợp lệ hoặc điều chỉnh giá trị theo yêu cầu thực tế |
| Pod mới `CrashLoopBackOff` | `lastState.terminated`, logs `--previous`, startup/liveness, OOM | Sửa lỗi ứng dụng/image/config/resources |
| Pod mới không tạo được vì thiếu capacity khi surge | `maxSurge`, requests, quota/node allocatable | Thêm node/capacity hoặc cân nhắc surge 0 và unavailable phù hợp |
| Rollout đứng ở 3 Pod cũ + 1 Pod mới chưa Ready | `maxUnavailable=0`, surge đã hết, readiness B lỗi | Giữ Pod cũ, sửa template của phiên bản mới |
| `ProgressDeadlineExceeded` | Deployment conditions, readiness/scheduling/events | Sửa lỗi hoặc rollback theo runbook; Kubernetes không rollback tự động |
| Số Pod thấy lớn hơn `R+S` | Có Pod `Terminating`? Cleanup/grace period dài? | Đối chiếu deletionTimestamp và terminating Pod; đo resource usage thực |
| HPA điều chỉnh replicas khi đang rollout | HPA target/metrics và `spec.replicas` | Phối hợp autoscaling và kiểm tra capacity theo R mới |
| Service có ít endpoint dù Pod tồn tại | Pod Ready, Service selector, EndpointSlices, dataplane | Kiểm tra readiness và routing; không chỉ dựa số Pod |

### Quy trình chẩn đoán thực tế

1. **Xác nhận context/namespace**, lưu tên Deployment, template image/digest và R/S/U.
2. **Tính giới hạn theo desired replicas hiện tại**, kể cả làm tròn phần trăm.
3. **Đọc `updatedReplicas`, `readyReplicas`, `availableReplicas`** và conditions, so sánh với `metadata.generation`.
4. **Quan sát ReplicaSet cũ/mới** để xem đã scale đến đâu, không đoán từ tên Pod.
5. **Kiểm tra Pod mới**: Pending, waiting reason, readiness, imageID, node và Events.
6. **Kiểm tra capacity và terminating Pods**, bao gồm requests, quota, PodDisruptionBudget với tác vụ drain và thời gian shutdown.
7. **Sửa desired state từ Deployment/GitOps**, không sửa Pod riêng lẻ rồi chờ thay đổi tồn tại lâu dài.
8. **Xác nhận đã hội tụ** bằng rollout status, endpoint readiness và metrics của ứng dụng.

### Trường hợp readiness không đáng tin

Nếu một Pod báo Ready quá sớm rồi liên tục trả HTTP 5xx, controller có thể giảm Pod cũ theo đánh giá readiness, gây lỗi traffic dù `maxUnavailable=0`. Cần thiết kế readiness phản ánh khả năng phục vụ thực tế, kết hợp `minReadySeconds` với warmup, đồng thời theo dõi SLO và kế hoạch rollback. Đây là lý do cấu hình RollingUpdate và cơ chế kiểm tra sức khỏe cần được thiết kế cùng nhau.

## 13. Nguyên tắc vận hành an toàn

1. **Dự trù dung lượng rollout:** tính `R + ceil(maxSurge%)`, xét resource requests/limits, quota, IP, volume và overhead của Pod Terminating.
2. **Chọn ngưỡng availability từ yêu cầu tải:** quyết định số replica tối thiểu có thể gánh request trước khi đặt `maxUnavailable`. Một giá trị phần trăm có thể cho ra số Pod khác nhau khi scale.
3. **Dùng image digest trong production:** tag có thể bị ghi đè; rollout từ template cụ thể vẫn cần artifact xác định và còn được registry lưu.
4. **Viết probes sát hành vi ứng dụng:** readiness giúp tách Pod chưa sẵn sàng khỏi traffic; `minReadySeconds` tránh coi một thời điểm Ready ngắn là Available ổn định.
5. **Triển khai thay đổi schema tương thích:** RollingUpdate cho phép A và B chạy xen kẽ; khi hai phiên bản không tương thích, cần migration/chiến lược khác.
6. **Theo dõi ngoài Kubernetes:** error rate, latency, saturation, throughput và dependency health quyết định dịch vụ có thật sự ổn không.
7. **Có runbook dừng/khôi phục:** `ProgressDeadlineExceeded` chỉ là tín hiệu; rollback cần quyết định hoặc automation riêng, bảo vệ dữ liệu và khả năng tương thích.
8. **Phân biệt nhiệm vụ PDB và RollingUpdate:** PDB điều chỉnh eviction; `maxUnavailable` điều chỉnh tiến độ Deployment; HPA có thể làm R thay đổi giữa rollout.
9. **Điều chỉnh ở nguồn quản lý:** với GitOps/Helm, thay đổi trong repository/values thay vì liên tục `kubectl patch` trên cluster sản xuất rồi bị đồng bộ ghi đè.
10. **Giới hạn quyền:** người quan sát chỉ cần RBAC đọc Deployment/ReplicaSet/Pod/Events; quyền cập nhật/xóa namespace/workload chỉ dành cho vai trò phù hợp.

## 14. Câu hỏi tự kiểm tra

**1. Deployment có 3 replicas, `maxSurge=25%`, `maxUnavailable=25%`. Giới hạn là bao nhiêu?**  
Surge `ceil(0.25×3)=1`, unavailable `floor(0.25×3)=0`. Controller có thể điều phối tối đa 4 replica không terminating và cố bảo vệ 3 Available trong lúc rollout.

**2. Deployment có 10 replicas với cả hai thông số là 25%.**  
Surge `ceil(2.5)=3`; unavailable `floor(2.5)=2`. Giới hạn rollout là 13 replica và tối thiểu 8 Available theo chiến lược.

**3. `maxSurge: 0`, `maxUnavailable: 0` có hợp lệ không?**  
Không. Cả hai cùng 0 khiến RollingUpdate không còn cách nào tạo Pod mới hoặc giảm Pod cũ để tiến lên.

**4. `replicas=3`, `maxSurge=1`, `maxUnavailable=0`; Pod B mới Running nhưng readiness liên tục thất bại. Vì sao Pod A chưa bị giảm?**  
Vì B chưa Available và controller cố không giảm dưới ba Pod Available. Surge slot đã dùng hết; cần sửa readiness hoặc nguyên nhân Pod mới chưa sẵn sàng.

**5. Pod mới Ready=True nhưng `availableReplicas` chưa tăng có thể do đâu?**  
Do `minReadySeconds` chưa đủ thời gian Ready liên tục; cũng có thể controller chưa cập nhật status kịp.

**6. Vì sao thấy 5 Pod trong khi `replicas=3` và `maxSurge=1`?**  
Một hoặc nhiều Pod cũ có thể đang Terminating và còn hiển thị; giới hạn chiến lược không phải trần tuyệt đối cho mọi object Pod đang tồn tại.

**7. Deployment báo `ProgressDeadlineExceeded` có tự rollback không?**  
Không. Đó là condition cho biết không đạt deadline tiến độ. Cần runbook/automation và quyết định sửa hay rollback.

**8. Khi HPA scale R từ 3 lên 8 giữa rollout, có còn dùng mức surge=1 từ đầu không?**  
Không nhất thiết. Với `maxSurge` là phần trăm, Kubernetes tính theo `spec.replicas` hiện tại; R thay đổi làm giới hạn thay đổi.

**9. PDB `minAvailable` có ngăn Deployment rollout làm số Pod giảm xuống không?**  
PDB chủ yếu kiểm soát voluntary eviction qua Eviction API; nó không trực tiếp giới hạn hành vi rollout của Deployment controller. Cần cấu hình `maxUnavailable` và readiness riêng.

**10. Vì sao rollout status thành công vẫn chưa bảo đảm người dùng không gặp lỗi?**  
Kubernetes đánh giá replicas và conditions dựa trên probes/status; probe có thể chưa phản ánh lỗi request, dependency hoặc latency. Cần kiểm tra SLO và metrics thực tế.

## 15. Bảng ghi nhớ và tài liệu tham khảo

| Cần nhớ | Nội dung |
| --- | --- |
| Mặc định RollingUpdate | `maxSurge=25%`, `maxUnavailable=25%` |
| Quy đổi maxSurge phần trăm | **Làm tròn lên** |
| Quy đổi maxUnavailable phần trăm | **Làm tròn xuống** |
| Số replica surge có thể điều phối | `R + S`, không tính Pod Terminating như trần vật lý tuyệt đối |
| Pod Available tối thiểu theo chiến lược | `R − U` |
| Đọc image/template hiện tại | `kubectl get deployment <NAME> -o yaml` |
| Xem ReplicaSet cũ/mới | `kubectl get rs -l app=<LABEL>` |
| Quan sát rollout | `kubectl rollout status deployment/<NAME>` |
| Xem revision | `kubectl rollout history deployment/<NAME>` |
| Restart có chủ ý | `kubectl rollout restart deployment/<NAME>` |
| Tạm dừng/tiếp tục | `kubectl rollout pause` / `kubectl rollout resume` |
| Khôi phục Pod template cũ | `kubectl rollout undo deployment/<NAME>` |
| Xem lỗi | `kubectl describe deployment`, `describe pod`, `get events` |

Tài liệu tham khảo chính thức để đối chiếu với phiên bản cluster:

- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — RollingUpdate, maxSurge, maxUnavailable, rollout và conditions.
- [Update a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment) — cơ chế chuyển giữa ReplicaSet cũ và mới.
- [Performing a Rolling Update](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/) — thực hành cập nhật ứng dụng.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — tín hiệu readiness quyết định tiến độ.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod Ready, termination và status.
- [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — phân biệt voluntary eviction/PDB với hành vi rollout.

**Điều cần ghi nhớ:** RollingUpdate phân phối tiến độ giữa ReplicaSet cũ và mới. `maxSurge` quy định bao nhiêu Pod tạm thời có thể thêm, `maxUnavailable` quy định mức thiếu availability controller được phép gây ra, còn `readinessProbe` và `minReadySeconds` quyết định Pod mới được tính là Available khi nào. Muốn rollout an toàn, cần tính đúng phần trăm và capacity, hiểu Pod Terminating, theo dõi conditions và kết hợp tín hiệu Kubernetes với chất lượng phục vụ thực tế.
