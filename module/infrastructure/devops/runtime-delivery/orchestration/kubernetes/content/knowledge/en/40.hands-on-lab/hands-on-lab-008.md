# Thực hiện rolling update, theo dõi rollout và xử lý phiên bản lỗi

## 1. Mục tiêu và kết quả cần đạt

Kubernetes Deployment quản lý các Pod qua ReplicaSet để đưa workload về **trạng thái mong muốn**. Khi thay đổi Pod template — thường là image của ứng dụng — Deployment có thể thực hiện **RollingUpdate**: bổ sung Pod phiên bản mới, đợi Pod đủ điều kiện phục vụ rồi giảm dần Pod phiên bản cũ. Tuy nhiên, rollout có thể mắc kẹt do thiếu tài nguyên, lỗi image, readiness probe, cấu hình hoặc dependency. Khi đó người vận hành cần đọc được tín hiệu, giới hạn ảnh hưởng và đưa workload về phiên bản an toàn.

Trong bài thực hành tổng hợp này, bạn sẽ:

1. Tạo một Deployment gồm **4 replicas** và một Service trong namespace cô lập.
2. Cấu hình `maxSurge: 1`, `maxUnavailable: 0`, readiness probe và thời hạn phát hiện rollout không tiến triển.
3. Triển khai image NGINX ban đầu, quan sát ReplicaSet, Pod, EndpointSlice và trạng thái available.
4. Cập nhật thành công sang image khác bằng `kubectl set image`, theo dõi chuyển đổi giữa ReplicaSet cũ và mới.
5. Cố ý phát hành một image tag không tồn tại, quan sát `ImagePullBackOff` hoặc `ErrImagePull` và trạng thái rollout bị chặn.
6. Điều tra nguyên nhân bằng `describe`, events, thông tin ReplicaSet và `rollout status`.
7. Dùng `kubectl rollout undo` để quay về template tốt gần nhất; kiểm tra kết quả thực tế và dọn môi trường lab.

**Đầu ra mong muốn:** không chỉ thấy `rollout status` báo thành công, mà còn giải thích được tại sao số Pod thay đổi, readiness quyết định lúc nào Pod mới được phục vụ, vì sao cấu hình rolling update không tự rollback và cách xác minh sau khi khôi phục.

Bài dùng image NGINX công khai để không cần xây dựng ứng dụng Java trước. Với workload Java/Spring Boot thực tế, các nguyên tắc giữ nguyên; chỉ cần thay image, cổng và health endpoint phù hợp.

## 2. Phạm vi, điều kiện và an toàn thực hành

**Chỉ thực hiện trên cluster thực hành hoặc namespace được phép thay đổi.** Ví dụ tạo namespace `rollout-lab` rồi xóa namespace đó ở bước cuối. Không chạy các lệnh thay image sai, rollback hoặc xóa namespace trên cluster production.

Điều kiện tối thiểu:

| Yêu cầu | Cách kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Có `kubectl` truy cập được API server | `kubectl version` và `kubectl cluster-info` | Client và server liên lạc được. |
| Có quyền tạo namespace hoặc được cấp namespace lab sẵn | `kubectl auth can-i create namespaces` | Không tự xin `cluster-admin` nếu thiếu quyền. |
| Có quyền quản lý Deployment/Service trong namespace lab | `kubectl auth can-i create deployments.apps -n rollout-lab` | Các lệnh ghi cần RBAC tương ứng. |
| Node có thể tải image từ registry | Kiểm tra môi trường mạng/registry theo quy định lab | Nếu image ban đầu không pull được thì không thể phân biệt lỗi thực hành và lỗi môi trường. |
| Có dung lượng chạy thêm Pod khi rolling update | `kubectl get nodes -o wide`, tài nguyên thực tế | `maxSurge: 1` cần vị trí cho Pod mới trước khi hạ Pod cũ. |
| Có shell hỗ trợ các lệnh mẫu | Bash, zsh hoặc shell tương đương | Lệnh trong bài minh họa cú pháp Unix-like shell. |

Kiểm tra context và trạng thái cluster **trước bất kỳ thao tác ghi nào**:

~~~bash
kubectl config current-context
kubectl version
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create namespaces
~~~

Nếu cluster có nhiều context, hãy đối chiếu context và endpoint với môi trường lab đã được phê duyệt. Nếu dùng cluster managed hoặc namespace đã cấp sẵn, có thể bỏ bước tạo namespace và thay `rollout-lab` trong toàn bộ bài bằng namespace được phép.

**Giả định chính:** cluster cho phép chạy NGINX với image được chỉ định. Nếu Pod Security Admission hoặc admission policy từ chối manifest, hãy dùng image và `securityContext` tuân thủ chính sách tổ chức, không tắt policy bảo mật chỉ để hoàn thành bài.

### 2.1. Phân bổ tài nguyên dự kiến

Deployment đặt `replicas: 4`, CPU request `50m` và memory request `64Mi` cho mỗi Pod.

| Thời điểm | Số Pod NGINX tối đa dự kiến trong rollout thông thường | Tổng CPU requests | Tổng memory requests |
| --- | ---: | ---: | ---: |
| Trạng thái ổn định | 4 | 200m | 256Mi |
| Khi dùng `maxSurge: 1` | 5 | 250m | 320Mi |

Đây là **requests của container NGINX**, chưa tính kube-system, daemonset, overhead, resource quota hoặc các Pod đang `Terminating`. Nếu cluster không đủ sức chứa Pod thứ năm, rollout có thể đứng ở `Pending` dù image và probes hoàn toàn đúng.

## 3. RollingUpdate hoạt động như thế nào?

Deployment tạo ReplicaSet cho từng phiên bản **Pod template**. Khi template thay đổi, controller tăng số replicas ở ReplicaSet mới và giảm số replicas của ReplicaSet cũ theo chiến lược.

~~~mermaid
flowchart LR
    A["Deployment: desired 4"] --> B["ReplicaSet v1: Pods cũ"]
    A --> C["ReplicaSet v2: Pods mới"]
    C --> D["Startup/readiness probes"]
    D -->|"Ready và đủ minReadySeconds"| E["Pod được tính Available"]
    E --> F["Controller giảm replicas cũ"]
    B --> G["Service Endpoints"]
    C --> G
~~~

Các trường chính:

| Trường | Ý nghĩa ở bài lab | Giới hạn |
| --- | --- | --- |
| `replicas: 4` | Mong muốn có 4 bản sao khi ổn định. | HPA có thể thay đổi `spec.replicas` nếu được cài; bài này không sử dụng HPA. |
| `maxSurge: 1` | Có thể tạo tối đa 1 Pod bổ sung vượt số replicas mong muốn trong rollout. | Cần node capacity; Pod đang kết thúc có thể vẫn tạm tiêu thụ tài nguyên. |
| `maxUnavailable: 0` | Không chủ động giảm số Pod available dưới số mong muốn do chiến lược rollout. | Không bảo đảm zero downtime nếu node mất, Pod cũ hỏng hoặc dependency bên ngoài lỗi. |
| `minReadySeconds: 5` | Pod mới phải sẵn sàng liên tục ít nhất 5 giây trước khi được tính Available. | Readiness phải thực sự phản ánh khả năng xử lý request. |
| `progressDeadlineSeconds: 120` | Nếu Deployment không có tiến triển trong thời hạn, điều kiện `Progressing` có thể thành `False` với reason `ProgressDeadlineExceeded`. | **Không tự động rollback** hoặc dừng mọi hoạt động nền. |
| `revisionHistoryLimit: 5` | Giữ một số ReplicaSet cũ hỗ trợ xem lịch sử/rollback. | Nếu revision cần thiết đã bị dọn, không thể `undo` về revision đó. |

Ví dụ trình tự thuận lợi với 4 replicas:

1. Trước nâng cấp: **4 Pod v1** available.
2. Tạo thêm **1 Pod v2**; trong khi Pod v2 chưa Ready, **4 Pod v1** tiếp tục phục vụ.
3. Pod v2 Ready và đủ `minReadySeconds`; controller có thể giảm **1 Pod v1**.
4. Tiếp tục theo từng đợt cho đến khi **4 Pod v2** available, ReplicaSet cũ giảm về 0.

Không giả định luôn nhìn thấy đúng năm Pod tại mọi thời điểm. Controller, scheduler, kubelet, readiness, Pod termination và event timing chạy bất đồng bộ. Số Pod quan sát ở một thời điểm có thể khác nhau; điều cần theo dõi là **desired / updated / ready / available**, cùng nguyên nhân nếu tiến trình dừng.

## 4. Tạo Deployment và Service ban đầu

### 4.1. Tạo namespace cô lập

~~~bash
kubectl create namespace rollout-lab
kubectl get namespace rollout-lab
kubectl -n rollout-lab auth can-i create deployments.apps
kubectl -n rollout-lab auth can-i create services
kubectl -n rollout-lab auth can-i patch deployments.apps
kubectl -n rollout-lab auth can-i get deployments.apps
~~~

Nếu namespace đã tồn tại, **không tự xóa hoặc dùng lại** khi không rõ ai sở hữu. Trong lab mới, tạo một namespace có tên khác rồi thay đồng nhất trong các lệnh và manifest. Kết quả `auth can-i` là `yes/no`; các quyền ghi phải được cho phép mới tiếp tục.

### 4.2. Lưu manifest

Lưu toàn bộ YAML sau vào file **`rollout-demo.yaml` trên máy thực hành**. Bài chỉ yêu cầu người học tạo file ở môi trường của mình; không cần tải một repository mẫu.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-demo
  namespace: rollout-lab
  labels:
    app: rollout-demo
  annotations:
    kubernetes.io/change-cause: "baseline nginx:1.27.5-alpine"
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-demo
  template:
    metadata:
      labels:
        app: rollout-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: web
          image: nginx:1.27.5-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
              name: http
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: rollout-demo
  namespace: rollout-lab
  labels:
    app: rollout-demo
spec:
  type: ClusterIP
  selector:
    app: rollout-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Giải thích manifest:**

- `Deployment.spec.selector.matchLabels` trùng với nhãn ở `spec.template.metadata.labels`, nên controller quản lý đúng Pod.
- `Service.spec.selector` chọn Pod có `app: rollout-demo`, bất kể Pod thuộc ReplicaSet v1 hay v2. Readiness ảnh hưởng tới việc Pod được coi là endpoint sẵn sàng.
- `startupProbe` cho container thời gian khởi động; `readinessProbe` quyết định Pod có đủ điều kiện nhận lưu lượng Service; `livenessProbe` giúp kubelet phát hiện container cần khởi động lại.
- `minReadySeconds` tránh coi Pod mới vừa vượt qua readiness tức thì là Available. Với ứng dụng Java thật, dùng đường health phù hợp như Spring Boot Actuator readiness và thời gian warm-up đủ.
- `kubernetes.io/change-cause` là annotation nhằm giúp diễn giải lịch sử thay đổi; không bắt buộc cho thuật toán rollout.

Hai tag `nginx:1.27.5-alpine` và `nginx:1.28.0-alpine` được dùng như **image ví dụ cho lab**, không phải khuyến nghị chạy production. Trong môi trường có private registry, mirror hoặc giới hạn truy cập Docker Hub, hãy thay bằng **hai image/digest hợp lệ đã kiểm chứng** và nhất quán khi theo dõi. Không dùng image đã biết có lỗ hổng trong ứng dụng thật chỉ để giữ giống bài lab.

### 4.3. Áp cấu hình và xác nhận trạng thái ban đầu

~~~bash
kubectl apply --dry-run=server -f rollout-demo.yaml
kubectl apply -f rollout-demo.yaml

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s

kubectl -n rollout-lab get deployments,replicasets,pods -o wide
kubectl -n rollout-lab get service rollout-demo
kubectl -n rollout-lab get endpointslices \
  -l kubernetes.io/service-name=rollout-demo
~~~

**Kết quả mong đợi:** Deployment có `READY 4/4`, `AVAILABLE 4`; có một ReplicaSet active với bốn Pod; Pod mang image v1; Service tồn tại và có endpoint phù hợp khi Pod Ready.

Lệnh kiểm tra các số liệu chính:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='desired={.spec.replicas} updated={.status.updatedReplicas} ready={.status.readyReplicas} available={.status.availableReplicas}{"\n"}'

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n rollout-lab rollout history deployment/rollout-demo
~~~

Nếu rollout ban đầu **chưa hoàn thành**, không tiếp tục gây lỗi có chủ đích. Kiểm tra Pod và events:

~~~bash
kubectl -n rollout-lab describe deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Một số nguyên nhân có thể là registry không truy cập được, chính sách bảo mật không cho Pod chạy, quota thấp, hoặc không đủ CPU/memory. Giải quyết môi trường cơ sở trước khi thử nâng cấp.

## 5. Kiểm tra đường phục vụ của Service trước rollout

Mở terminal thứ hai và chạy:

~~~bash
kubectl -n rollout-lab port-forward \
  service/rollout-demo 8080:80
~~~

Từ terminal khác:

~~~bash
curl -fsS http://127.0.0.1:8080/
~~~

Bạn sẽ thấy HTML trang mặc định của NGINX nếu Pod được chọn đang khỏe. Giữ cửa sổ port-forward mở để thử trong quá trình nâng cấp; có thể phải kết nối lại nếu Pod mà port-forward đang gắn bị thay thế.

**Điểm giới hạn của phép thử:** `kubectl port-forward service/...` lựa chọn một Pod phía sau Service để thiết lập đường chuyển tiếp, **không phải bài test load balancing hoặc traffic thực của người dùng**. Để đánh giá đúng khả dụng production, cần thêm request từ một client trong cluster hoặc qua Ingress/Gateway với metric lỗi và latency, kiểm tra EndpointSlice và retry khi Pod thay đổi.

Ghi nhận baseline:

| Chỉ số | Giá trị kỳ vọng ban đầu |
| --- | --- |
| Deployment desired | 4 |
| Deployment updated | 4 |
| Deployment available | 4 |
| Image | `nginx:1.27.5-alpine` (hoặc v1 bạn đã chọn) |
| Rollout revision | Thường là revision 1 ở lần tạo đầu |
| Service | ClusterIP và endpoints của Pod Ready |
| HTTP | Trả nội dung trang NGINX qua port-forward |

## 6. Thực hiện rolling update thành công

### 6.1. Mở cửa sổ quan sát

Trong terminal riêng, có thể chạy một trong các lệnh dưới để theo dõi liên tục, bấm `Ctrl+C` để dừng:

~~~bash
kubectl -n rollout-lab get pods \
  -l app=rollout-demo -w
~~~

Hoặc theo dõi ReplicaSet:

~~~bash
kubectl -n rollout-lab get replicasets \
  -l app=rollout-demo -w
~~~

Theo dõi thêm Deployment:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -w
~~~

### 6.2. Phát hành image hợp lệ v2

Trong terminal điều khiển, ghi nhận release và đổi image container `web`:

~~~bash
kubectl -n rollout-lab annotate deployment/rollout-demo \
  kubernetes.io/change-cause="release-v2 nginx:1.28.0-alpine" \
  --overwrite

kubectl -n rollout-lab set image deployment/rollout-demo \
  web=nginx:1.28.0-alpine

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

Nếu dùng registry/image nội bộ, phải thay tag trên theo image v2 hợp lệ có thể pull được. Lệnh `annotate` thay **metadata của Deployment** và không tự bắt đầu rollout; `set image` thay **Pod template**, tạo revision và ReplicaSet mới.

**Quan sát kỳ vọng:**

1. ReplicaSet v2 xuất hiện và bắt đầu có Pod mới.
2. Pod v2 lần lượt đi qua Pending → ContainerCreating → Running; sau startup/readiness thành công, Pod được tính Ready và sau `minReadySeconds` được tính Available.
3. ReplicaSet v1 giảm dần, v2 tăng dần.
4. Deployment đạt `UPDATED 4` và `AVAILABLE 4`; `rollout status` thoát thành công.

Có thể chụp “ảnh” trạng thái sau rollout:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -o wide
kubectl -n rollout-lab get replicasets -l app=rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab rollout history deployment/rollout-demo
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
~~~

Giá trị image phải là v2 vừa phát hành. Nếu trang NGINX mặc định vẫn giống v1, **đó không phải lỗi quan sát**: nội dung HTTP mẫu của hai bản có thể không khác nhau. Sử dụng thông tin image trong Deployment/Pod/ReplicaSet và số version ở log hoặc metric ứng dụng thật để xác nhận phiên bản.

### 6.3. Đọc điều kiện Deployment

~~~bash
kubectl -n rollout-lab describe deployment rollout-demo

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{" message="}{.message}{"\n"}{end}'
~~~

Các condition thường gặp:

- `Available=True`: Deployment đạt ngưỡng available theo chiến lược, không tự chứng minh toàn bộ nghiệp vụ khỏe.
- `Progressing=True` với reason như `NewReplicaSetAvailable`: ReplicaSet mới đã sẵn sàng hoặc rollout có tiến triển.
- `ReplicaFailure=True` khi lỗi tạo Pod xảy ra: xem nguyên nhân cụ thể trong events.

Đừng suy ra Deployment mới thành công chỉ vì **một** Pod v2 Running. Điều kiện hoàn tất cần số replicas updated/available phù hợp, Pod sẵn sàng và request thật hoạt động.

## 7. Cố tình tạo phiên bản lỗi để kiểm tra phản ứng

Đây là bước **fault injection chỉ dùng trong lab**. Giả định Deployment đang khỏe ở v2.

### 7.1. Đổi sang image tag không tồn tại

~~~bash
kubectl -n rollout-lab annotate deployment/rollout-demo \
  kubernetes.io/change-cause="fault-injection invalid-image" \
  --overwrite

kubectl -n rollout-lab set image deployment/rollout-demo \
  web=nginx:rollout-lab-image-does-not-exist-9999

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

Tag `nginx:rollout-lab-image-does-not-exist-9999` được chọn để thể hiện lỗi image không tồn tại; không có image hợp lệ cho tag này là **tiền đề của thử nghiệm**. Khi môi trường có registry mirror đặc biệt, dùng một tag chắc chắn không tồn tại trong registry thử nghiệm của bạn.

**Kết quả kỳ vọng:** lệnh `set image` thành công vì API server đã chấp nhận Pod template mới. Tuy nhiên, kubelet không thể pull image, Pod mới thường ở `ErrImagePull` rồi `ImagePullBackOff`. Do `maxUnavailable: 0`, Deployment cố giữ Pod v2 cũ available trong khi Pod v3 không thể trở thành Ready. Rollout cuối cùng không hoàn thành; `kubectl rollout status` có thể báo `ProgressDeadlineExceeded` khi vượt deadline hoặc thoát do timeout của lệnh.

**Quan trọng:** API chấp nhận Deployment **không đồng nghĩa** image có thật hoặc Pod đã chạy được. `progressDeadlineSeconds` chỉ giúp nhận biết rollout dừng tiến triển, **không tự rollback**. Bốn Pod cũ có thể vẫn phục vụ, nhưng đừng khẳng định zero downtime tuyệt đối: node, workload, routing hoặc tài nguyên bên ngoài có thể hỏng độc lập.

### 7.2. Điều tra như khi trực ca

Chạy theo thứ tự, ưu tiên thao tác chỉ đọc:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -o wide

kubectl -n rollout-lab get replicasets \
  -l app=rollout-demo -o wide

kubectl -n rollout-lab get pods \
  -l app=rollout-demo -o wide

kubectl -n rollout-lab describe deployment rollout-demo

kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Chọn một Pod mới bị lỗi (thay tên thật):

~~~bash
kubectl -n rollout-lab describe pod <ten-pod-bi-loi>
~~~

Lưu ý: khi image **chưa được pull**, container có thể chưa khởi động nên `kubectl logs` không có log ứng dụng hữu ích. `describe pod` và events của kubelet thường có thông tin chính xác hơn, ví dụ `Failed to pull image` hoặc `manifest unknown`.

Đọc condition và generation:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='generation={.metadata.generation} observed={.status.observedGeneration} updated={.status.updatedReplicas} available={.status.availableReplicas}{"\n"}'

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{"\n"}{end}'
~~~

Nếu `metadata.generation` lớn hơn `status.observedGeneration`, Deployment controller có thể chưa xử lý hết spec mới; chưa nên quy mọi lỗi cho image. Khi condition `Progressing=False` và reason `ProgressDeadlineExceeded`, nghĩa là rollout không đạt tiến triển trong khoảng đã cấu hình, **không có nghĩa Kubernetes đã quay về bản cũ**.

### 7.3. Bảng phân biệt lỗi

| Triệu chứng | Lớp có khả năng liên quan | Bằng chứng cần tìm | Hướng sửa |
| --- | --- | --- | --- |
| `ErrImagePull` / `ImagePullBackOff` | Image registry, tag/digest, quyền hoặc mạng | Pod events và image reference | Khôi phục image hợp lệ, registry credentials/route nếu cần. |
| `Pending`, `FailedScheduling` | Thiếu CPU/memory hoặc taint/affinity/quota | `describe pod`, scheduler events, node capacity | Bổ sung capacity hoặc điều chỉnh requests/constraint phù hợp. |
| Container Running nhưng `0/1 Ready` | Readiness/startup, cổng, đường health, dependency | Pod conditions/probe events/log | Sửa probe hoặc ứng dụng, không xóa probe tùy tiện. |
| `CrashLoopBackOff` | Tiến trình ứng dụng crash, config/Secret/runtime | `kubectl logs --previous`, exit code, events | Điều tra crash và cấu hình của phiên bản mới. |
| `ProgressDeadlineExceeded` | Rollout không đủ tiến triển | Deployment conditions và Pod/ReplicaSet events | Tìm **nguyên nhân gốc**, lựa chọn sửa-forward hoặc rollback. |
| Pod v2/v3 Ready nhưng lỗi HTTP thực | Ứng dụng, Service selector, Ingress, dependency | EndpointSlice, request test, 5xx/latency | Dừng phát hành; kiểm tra routing và SLO. |

**Không sửa chữa bằng cách xóa thủ công tất cả Pod cũ**. Với `maxUnavailable: 0`, chính Pod cũ đang giúp giữ khả dụng khi phiên bản mới không đủ Ready. Xóa chúng có thể gây gián đoạn không đáng có.

## 8. Rollback về phiên bản tốt gần nhất

Sau khi chụp log/events và biết v3 lỗi do tag, thực hiện:

~~~bash
kubectl -n rollout-lab rollout history \
  deployment/rollout-demo

kubectl -n rollout-lab rollout undo \
  deployment/rollout-demo

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

Với trình tự của bài:

- **Revision ban đầu**: image v1.
- **Revision thành công tiếp theo**: image v2.
- **Revision lỗi**: image v3 không tồn tại.
- `rollout undo` quay lại **Pod template ở revision trước**, tức v2 trong ví dụ, và Kubernetes có thể ghi một revision lịch sử mới cho thao tác rollback.

Xác minh bằng chứng, không chỉ đọc dòng `rolled back`:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -o wide

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n rollout-lab get replicasets \
  -l app=rollout-demo

kubectl -n rollout-lab get pods \
  -l app=rollout-demo -o wide

kubectl -n rollout-lab rollout history deployment/rollout-demo

kubectl -n rollout-lab get endpointslices \
  -l kubernetes.io/service-name=rollout-demo
~~~

Image mong đợi là `nginx:1.28.0-alpine` (hoặc v2 hợp lệ bạn đã chọn). Sau khi ổn định, Deployment thường đạt `READY 4/4` và `AVAILABLE 4`; không còn Pod dùng image lỗi đang được mong muốn trong ReplicaSet active.

**Nếu trước khi thử lỗi đã có nhiều revision**, đừng giả định `undo` luôn quay về bản bạn muốn. Kiểm tra `rollout history` và manifest/đường release đã chốt. Có thể dùng `kubectl rollout undo deployment/rollout-demo --to-revision=<so-revision>` khi lịch sử còn lưu và bạn đã xác minh revision đó là bản an toàn.

### 8.1. Khi nào sửa-forward thay vì rollback?

| Tình huống | Lựa chọn thường hợp lý | Cân nhắc |
| --- | --- | --- |
| Tag image bị gõ sai, biết digest đúng | Sửa image sang digest hợp lệ hoặc undo. | Giữ lịch sử có thể kiểm toán và xác minh Pod mới. |
| ConfigMap/Secret khiến Pod mới crash | Khôi phục cấu hình hoặc rollback Pod template theo runbook. | Rollback Deployment không nhất thiết hoàn tác ConfigMap/Secret được sửa ngoài Pod template. |
| Readiness endpoint đổi trong phiên bản mới | Sửa probe theo API mới hoặc rollback. | Đừng tắt readiness chỉ để báo xanh nếu ứng dụng chưa phục vụ được. |
| Migration schema đã chạy và không tương thích bản cũ | Cần phương án phát hành đã chuẩn bị, có thể fix-forward. | `rollout undo` **không hoàn nguyên database schema/data**. |
| GitOps vẫn trỏ vào v3 lỗi | Sửa/revert revision trong Git rồi cho controller sync. | Rollback thủ công có thể bị GitOps ghi đè ở lần reconcile sau. |

**Quy tắc:** rollback phải trả workload về trạng thái **đủ an toàn và tương thích với dữ liệu, cấu hình, Service và dependency hiện tại**, không chỉ thay lại nhãn image.

## 9. Bài thử mở rộng: lỗi readiness thay vì image pull

Để hiểu vì sao Pod Running chưa chắc available, có thể thử trên lab **sau khi rollback v2 đã khỏe**. Kịch bản này không cần image mới: chỉ thay readiness probe của container NGINX sang đường trả HTTP 404.

~~~bash
kubectl -n rollout-lab annotate deployment/rollout-demo \
  kubernetes.io/change-cause="fault-injection readiness-404" \
  --overwrite

kubectl -n rollout-lab patch deployment rollout-demo \
  --type=strategic \
  -p '{"spec":{"template":{"spec":{"containers":[{"name":"web","readinessProbe":{"httpGet":{"path":"/not-found-lab","port":"http"},"periodSeconds":3,"failureThreshold":2}}]}}}}'

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

**Dự kiến:** image vẫn kéo được, container NGINX chạy, nhưng readiness probe nhận 404; Pod mới chưa Ready. ReplicaSet mới không đạt số available cần thiết và rollout đứng lại. Bài thực hành cho thấy chỉ kiểm tra `status.phase=Running` là thiếu.

Điều tra:

~~~bash
kubectl -n rollout-lab get pods -l app=rollout-demo
kubectl -n rollout-lab describe deployment rollout-demo
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Chọn một Pod v3 của revision readiness lỗi và xem `describe pod` để thấy `Readiness probe failed`. Kết thúc thử nghiệm bằng:

~~~bash
kubectl -n rollout-lab rollout undo deployment/rollout-demo
kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

**Không** dùng `kubectl patch` có đường probe sai ở môi trường khác. Nếu bản cũ cũng bị thay cấu hình global hoặc Service selector, rollback image/Pod template có thể chưa đủ; phải xác minh nguyên nhân cụ thể.

## 10. Cách áp dụng vào Spring Boot hoặc dịch vụ Java thật

Đối với ứng dụng Java, lộ trình rolling update tương tự nhưng thường có thêm startup lâu, JIT warm-up, connection pool và dependency như database/message broker. Một Deployment thực tế nên cân nhắc:

- **Startup probe:** ngăn liveness giết container quá sớm trong thời gian JVM khởi động.
- **Readiness probe:** chỉ trả Ready khi instance có thể nhận request; không nên dùng một check quá rộng khiến sự cố phụ thuộc ngắn hạn loại bỏ mọi instance khỏi Service đồng thời.
- **Liveness probe:** phát hiện ứng dụng không hồi phục được bằng cơ chế khác; tránh lạm dụng liveness làm check dependency bên ngoài.
- **`minReadySeconds`:** giảm nguy cơ Pod được coi là available quá sớm sau lúc mở HTTP port.
- **SIGTERM/graceful shutdown:** dừng nhận request mới, hoàn tất in-flight work và đóng connection; phối hợp `terminationGracePeriodSeconds` với proxy/Ingress và thời gian xử lý thực tế.
- **Resource requests/limits:** tính cho JVM heap, non-heap, native memory, sidecar và surge capacity; tránh OOMKilled trong lúc rollout.
- **Tương thích schema:** nếu migration đã chạy, phải kiểm tra bản cũ còn tương thích trước khi undo. Rolling update có khoảng cũ/mới chạy đồng thời.
- **PDB và disruption:** PodDisruptionBudget điều phối một số voluntary eviction qua Eviction API; **không phải ràng buộc thay thế** cho `maxUnavailable` của Deployment rolling update.

Ví dụ probe nếu ứng dụng Spring Boot đã bật đúng Actuator readiness/liveness endpoint:

~~~yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 5
  failureThreshold: 24
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  periodSeconds: 5
  failureThreshold: 2
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 10
  failureThreshold: 3
~~~

Các URL trên là ví dụ phụ thuộc **Spring Boot Actuator và cấu hình exposure/probe**. Không sao chép nguyên mà chưa xác minh port, HTTP status, bảo mật của endpoint và logic health của ứng dụng.

## 11. Checklist xử lý rollout trong quy trình CI/CD

Một pipeline triển khai hợp lý nên làm tuần tự:

~~~mermaid
flowchart TD
    A["Build/test và khóa image digest"] --> B["Validate manifest + quyền deploy"]
    B --> C["Server dry-run / diff"]
    C --> D["Apply bản mới"]
    D --> E["Theo dõi rollout và metrics"]
    E --> F{"Pod Ready, Available và smoke test đạt?"}
    F -->|"Đạt"| G["Ghi release: commit, digest, revision"]
    F -->|"Không"| H["Thu thập events/logs + xác định nguyên nhân"]
    H --> I{"Rollback tương thích và an toàn?"}
    I -->|"Có"| J["Undo hoặc revert revision nguồn"]
    I -->|"Không"| K["Dừng và fix-forward theo runbook"]
~~~

Kiểm tra cốt lõi:

| Bước | Bằng chứng |
| --- | --- |
| Trước rollout | Context/namespace đúng, quyền RBAC tối thiểu, image/digest đã có, headroom cho surge. |
| Áp cấu hình | API chấp nhận manifest, revision mới được tạo, không lỗi admission. |
| Trong rollout | ReplicaSet cũ/mới thay đổi hợp lý, Pod v2 Ready, events không báo lỗi kéo dài. |
| Hoàn tất | `updatedReplicas=4`, `availableReplicas=4`, rollout status exit 0, smoke test/metrics đạt. |
| Khi lỗi | Job/pipeline dừng, lưu events/conditions/logs, có quyết định sửa-forward hay rollback. |
| Sau khôi phục | Image/config đúng revision an toàn, request thực hoạt động, GitOps/source of truth nhất quán. |

**Lưu ý:** `kubectl apply` hoặc `kubectl set image` có exit code 0 chỉ nói API **đã nhận thay đổi**, không có nghĩa rollout hoàn tất. `kubectl rollout status` giúp chờ điều kiện Deployment, nhưng vẫn cần smoke test, lỗi HTTP, latency và dữ liệu nghiệp vụ.

## 12. Bảng lỗi nhanh để trực ca

| Hiện tượng | Lệnh nên dùng đầu tiên | Câu hỏi cần trả lời |
| --- | --- | --- |
| Rollout đứng, Pod mới Pending | `kubectl describe pod` | Thiếu capacity, quota hay constraint? |
| Pod mới không pull được image | `kubectl describe pod`, events | Tag/digest, registry, credentials hay mạng? |
| Pod Running nhưng không Ready | `kubectl describe pod`, `kubectl logs` | Probe sai hay ứng dụng/dependency chưa khỏe? |
| Deployment Progressing=False | `kubectl describe deployment` | Lỗi gốc làm controller không có tiến triển là gì? |
| ReplicaSet cũ vẫn còn Pod | `kubectl get rs` và `get pods` | Có phải controller đang bảo vệ availability theo `maxUnavailable`? |
| Service không có endpoint Ready | `kubectl get endpointslices` | Selector, readiness hoặc mạng Pod có lỗi? |
| Undo xong nhưng release lỗi quay lại | Kiểm tra GitOps revision và audit | Có controller/pipeline khác đang đồng bộ bản lỗi? |
| Undo xong nhưng app vẫn lỗi | App logs, ConfigMap/Secret, DB schema | Rollback template có tương thích dependency còn lại? |

Khi xử lý sự cố trong production, luôn ghi lại **thời điểm, deployment revision, image digest, số replica và events** trước khi sửa. Tránh dùng `kubectl delete pod --all` hoặc tự giảm replicas về 0 như phản xạ vì có thể làm mất khả dụng của chính phiên bản đang khỏe.

## 13. Câu hỏi tự kiểm tra sau thực hành

1. Với `replicas=4`, `maxSurge=1` và `maxUnavailable=0`, tại sao Deployment có thể tạo Pod thứ năm trong lúc cập nhật?
2. Nếu Pod mới có trạng thái `Running` nhưng readiness trả 404, Deployment có thể coi Pod đó là `Available` không? Vì sao?
3. Nếu image tag v3 không tồn tại, tại sao `kubectl set image` vẫn trả thành công?
4. `ProgressDeadlineExceeded` có tự động rollback không? Làm sao xác minh revision đã quay về image tốt?
5. Vì sao vẫn có thể gián đoạn khi đặt `maxUnavailable=0`?
6. Nếu sau rollback Deployment khỏe nhưng ứng dụng Java vẫn lỗi schema, thành phần nào ngoài Deployment cần kiểm tra?
7. Nếu cụm không đủ capacity cho surge, dấu hiệu khác gì với lỗi image pull?
8. Khi GitOps quản lý Deployment, vì sao `kubectl rollout undo` không đủ để khôi phục bền vững?

**Gợi ý đáp án ngắn:** (1) Pod surge duy trì số replica available khi đưa bản mới vào; (2) không, readiness và thời gian `minReadySeconds` quyết định available; (3) API chỉ lưu Pod template, kubelet mới pull image; (4) không, phải dùng undo/revert và kiểm tra image/revision/status; (5) lỗi node/app/network và Pod termination độc lập rollout; (6) schema, migration, Secret/ConfigMap và dependency; (7) `FailedScheduling/Pending` so với `ErrImagePull/ImagePullBackOff`; (8) GitOps tiếp tục áp revision trong Git nếu chưa sửa source.

## 14. Thu dọn môi trường và nghiệm thu

Chỉ xóa namespace khi **chắc chắn chính bạn đã tạo namespace này cho bài lab và không có tài nguyên của người khác**:

~~~bash
kubectl get namespace rollout-lab
kubectl -n rollout-lab get all
kubectl delete namespace rollout-lab
~~~

Nếu dùng namespace do người khác cung cấp, **không xóa namespace**; chỉ xóa Deployment và Service của riêng lab theo quy trình được phép:

~~~bash
kubectl -n rollout-lab delete deployment rollout-demo
kubectl -n rollout-lab delete service rollout-demo
~~~

Các lệnh `delete` là thao tác ghi có thể gây gián đoạn; phải kiểm tra context/namespace trước khi chạy. Đóng cửa sổ port-forward bằng `Ctrl+C`.

Bài thực hành đạt yêu cầu khi có đủ bằng chứng sau:

- [ ] Deployment ban đầu lên `4/4` Ready, Service có endpoint phù hợp.
- [ ] Đã thấy ReplicaSet mới được tạo và ReplicaSet cũ giảm dần khi cập nhật v1 → v2.
- [ ] Đã đọc được các trường desired/updated/available, events và điều kiện Deployment.
- [ ] Đã tái hiện image pull lỗi bằng một Pod mới, phân biệt lỗi với `Pending` hoặc readiness.
- [ ] Đã quan sát `rollout status` không thành công và biết `progressDeadlineSeconds` không tự rollback.
- [ ] Đã `rollout undo`, xác minh image v2 trở lại, Pod available, Service phục vụ và lịch sử revision hợp lý.
- [ ] Nếu làm bài mở rộng, đã tái hiện probe trả 404 và khôi phục bằng rollback.
- [ ] Đã nêu các giới hạn của rolling update: capacity, dependency, schema migration, GitOps và ảnh hưởng ngoài Kubernetes.
- [ ] Đã thu dọn an toàn, không xóa resource ngoài phạm vi lab.

**Ghi nhớ:** rolling update không phải thao tác đổi image một lần, mà là vòng điều phối giữa Deployment, ReplicaSet, Pod readiness và Service. Hãy **quan sát tiến triển, xác định nguyên nhân gốc khi rollout lỗi, giữ bản cũ sẵn sàng và chỉ rollback khi biết bản cũ còn tương thích**. Thành công được xác nhận bằng **available replicas và hoạt động thực tế của ứng dụng**, không chỉ bằng việc API server chấp nhận manifest.
