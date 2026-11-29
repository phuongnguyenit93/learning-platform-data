# Diễn tập Pod lỗi, mất endpoint và drain node với PDB

> **Chương:** Thực hành tổng hợp
>
> **Mục tiêu:** Trên một môi trường Kubernetes thử nghiệm, tạo Deployment, Service và PodDisruptionBudget (PDB); chủ động gây lỗi readiness/liveness; quan sát sự thay đổi của Pod, EndpointSlice và Service; sau đó diễn tập Eviction API và, **chỉ trên cluster/node chuyên cho lab**, drain node để kiểm chứng ngân sách gián đoạn.
>
> **Nguyên tắc:** Đây là bài thực hành tạo thay đổi có chủ đích. Không thử trên production, cluster dùng chung hoặc node chứa workload người khác. Các lệnh `cordon`, `drain` và `delete` được giới hạn bằng điều kiện an toàn nêu trong từng phần.

## 1. Tình huống và kết quả cần đạt

Bạn đang vận hành dịch vụ web `web-demo` có ba replica trên Kubernetes. Ứng dụng thật có thể là Java/Spring Boot, nhưng để bài lab chạy độc lập với source code Java, ta dùng một container NGINX nhẹ với hai tệp làm công tắc mô phỏng probe:

- `/tmp/ready` tồn tại: readiness probe thành công, Pod có thể là endpoint Ready.
- Xóa `/tmp/ready`: container vẫn chạy, nhưng Pod chuyển sang NotReady và không còn được Service chọn như endpoint Ready.
- `/tmp/live` tồn tại: liveness probe thành công.
- Xóa `/tmp/live`: liveness probe thất bại đủ ngưỡng; kubelet khởi động lại container, và câu lệnh khởi động sẽ tạo lại hai tệp.
- PDB `minAvailable: 2`: khi đủ ba Pod healthy, thường còn ngân sách cho một voluntary eviction; khi chỉ hai Pod healthy, thường không cho evict thêm **Pod healthy**.

Các tình huống sẽ thực hiện:

1. Làm **một Pod NotReady**, xem EndpointSlice và ngân sách PDB giảm.
2. Làm **cả ba Pod NotReady**, quan sát Service không có backend Ready, rồi phục hồi.
3. Làm **liveness failure**, quan sát container restart thay vì tạo Pod mới.
4. Đọc và thử **PDB với Eviction API** trên đúng Pod lab, không đụng tới node khác.
5. Tùy chọn: **cordon/drain một worker node** trong cluster dùng riêng; thấy PDB chặn hoặc cho phép eviction, sau đó `uncordon`.

### 1.1. Kết quả học tập

Sau bài, bạn phải phân biệt được:

| Khái niệm | Điều quan sát được |
|---|---|
| Pod Running | Process/container đang chạy; **chưa chắc Pod Ready** |
| Pod Ready | Pod thỏa readiness condition, có thể nhận traffic qua Service theo EndpointSlice |
| EndpointSlice | Danh sách backend của Service và các điều kiện `ready`, `serving`, `terminating` |
| Liveness probe | Phát hiện container cần khởi động lại; không phải cơ chế chọn endpoint |
| Readiness probe | Kiểm soát Pod có được xem là sẵn sàng nhận lưu lượng mới không |
| ReplicaSet/Deployment | Duy trì số Pod mong muốn, tạo Pod mới khi Pod cũ bị xóa |
| PDB | Đặt ngân sách cho một số **voluntary evictions** qua Eviction API |
| `kubectl drain` | Cordon node và dùng eviction để đưa Pod có thể di dời ra khỏi node |
| `kubectl delete pod` | Thao tác xóa trực tiếp, **không dùng ngân sách PDB như Eviction API** |
| `kubectl uncordon` | Cho scheduler có thể đặt workload mới trở lại node |

Không có một lệnh `kubectl get` nào riêng lẻ chứng minh dịch vụ thực sự có khả dụng. Cần liên kết **Pod conditions → EndpointSlice → PDB → Service traffic → kết quả thực tế của client**.

## 2. Mô hình lab và những ranh giới an toàn

~~~mermaid
flowchart TB
    U["Client trong namespace lab"] --> S["Service web-demo<br/>ClusterIP"]
    S --> ES["EndpointSlice<br/>chọn các Pod Ready"]
    ES --> A["Pod web-demo-A<br/>readiness/liveness"]
    ES --> B["Pod web-demo-B<br/>readiness/liveness"]
    ES --> C["Pod web-demo-C<br/>readiness/liveness"]
    D["Deployment replicas=3"] --> R["ReplicaSet"]
    R --> A
    R --> B
    R --> C
    P["PDB minAvailable=2"] -.-> E["Eviction API"]
    E --> A
    E --> B
    E --> C
    K["kubelet trên node"] --> A
    K --> B
    K --> C
~~~

**Chú ý:** PDB tác động đến quyết định **evict** qua Eviction API, không phải bộ điều khiển readiness hay liveness. Service và EndpointSlice quản lý routing; PDB không trực tiếp tạo/sửa endpoint.

### 2.1. Các cấp độ thực hành

| Cấp | Thao tác | Tác động | Môi trường phù hợp |
|---|---|---|---|
| A — Bắt buộc | Tạo namespace, Deployment, Service, PDB; đọc đối tượng | Chỉ tài nguyên mới trong lab | Cluster sandbox được phép |
| B — Bắt buộc | Xóa/tạo lại file readiness, gây liveness failure | Chỉ Pod của lab | Cluster sandbox được phép |
| C — Có kiểm soát | Gửi Eviction API cho Pod lab | Pod lab có thể bị xóa/tạo lại; PDB có thể từ chối | Cluster sandbox có quyền `pods/eviction` |
| D — Tùy chọn nâng cao | `cordon`/`drain`/`uncordon` một worker node | **Ảnh hưởng mọi workload trên node đích** | Chỉ cluster/node dùng riêng, có xác nhận độc lập |

**Không làm cấp D nếu đang dùng cluster chia sẻ, managed cluster có node do tổ chức quản lý, node control plane hoặc node chứa dữ liệu ứng dụng cần giữ.** Bạn vẫn hoàn thành mục tiêu PDB ở cấp C.

### 2.2. Điều kiện tối thiểu

- Có `kubectl` truy cập được một cluster thực hành.
- Tài khoản có quyền tạo namespace, Deployment, Service và PDB trong cluster lab.
- Cluster có API `policy/v1` cho PDB, `apps/v1` cho Deployment và hỗ trợ EndpointSlice.
- Có thể pull image `nginx:stable-alpine` hoặc thay bằng image NGINX Alpine đã được môi trường phê duyệt.
- Có ít nhất một node có thể schedule ba Pod lab ở mức tài nguyên yêu cầu.
- Nếu chạy cấp D: **ít nhất hai worker node Ready và đủ capacity**, node mục tiêu dùng riêng cho lab, không có Pod ứng dụng không liên quan cần bảo vệ.

Bài dùng cú pháp shell **Bash/sh** cho biến và vòng lặp. Trên PowerShell, thay cách gán biến/quote cho phù hợp hoặc chạy từng lệnh với tên tài nguyên tường minh. Tránh copy nguyên các dòng chứa `<PLACEHOLDER>` mà chưa thay bằng giá trị thật.

### 2.3. Không làm những việc này trong bài lab

- Không `kubectl drain` node control plane, node shared hay node có ứng dụng production.
- Không dùng `--force`, `--disable-eviction` hoặc `--grace-period=0` để vượt qua PDB.
- Không xóa PDB chỉ để làm lệnh drain “thành công”.
- Không xóa Deployment/Service/ConfigMap của namespace ngoài lab.
- Không tạo sự cố mạng toàn cluster, sửa CNI hoặc restart kubelet.
- Không chạy tải cao lên API server, Ingress hay hệ thống storage.
- Không xóa Namespace trước khi khôi phục node đang cordon hoặc hoàn tất đánh giá hậu quả.

## 3. Kiểm tra môi trường trước khi dựng bài

Chọn tên namespace riêng. Trong những ví dụ sau:

~~~bash
NS=lab-k8s-resilience-010

kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources --api-group=policy
kubectl api-resources --api-group=discovery.k8s.io
~~~

Đọc context và danh sách node **trước khi chạy lệnh ghi**. Nếu context là production/shared hoặc không chắc mình đang thao tác cluster nào, dừng bài.

Kiểm tra quyền ở mức tối thiểu:

~~~bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n "$NS"
kubectl auth can-i create services -n "$NS"
kubectl auth can-i create poddisruptionbudgets -n "$NS"
kubectl auth can-i get endpointslices -n "$NS"
~~~

Quyền `can-i` có thể trả `no` vì namespace chưa tồn tại hoặc RBAC cố ý hạn chế. Không tìm cách vượt phân quyền; dùng một namespace sandbox được cấp sẵn và sửa manifest tương ứng nếu chính sách tổ chức yêu cầu.

**Quyền tạo namespace thường mang tính cluster-scoped.** Nếu không có, quản trị viên có thể cấp trước namespace lab; người học chỉ thực hiện những thao tác trong namespace đó. Khi ấy không áp dụng/xóa phần Namespace trong YAML nếu không được phép.

### 3.1. Kiểm tra tên namespace có sẵn không

~~~bash
kubectl get namespace "$NS"
~~~

Nếu tên namespace đã tồn tại và không do bạn tạo cho lab này, **không sử dụng và không xóa nó**. Đổi tên namespace trong toàn bộ manifest/lệnh thành một tên riêng khác. Điều này đặc biệt quan trọng vì lệnh cleanup cuối bài xóa toàn bộ tài nguyên trong namespace.

## 4. Tạo manifest đầy đủ cho bài diễn tập

Lưu nội dung dưới đây thành `lab-resilience.yaml` trên máy thực hành:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-k8s-resilience-010
  labels:
    purpose: kubernetes-resilience-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: lab-k8s-resilience-010
spec:
  replicas: 3
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web-demo
      lab: resilience-010
  template:
    metadata:
      labels:
        app: web-demo
        lab: resilience-010
    spec:
      terminationGracePeriodSeconds: 20
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: web-demo
              lab: resilience-010
      containers:
        - name: nginx
          image: nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-ec"]
          args:
            - |
              touch /tmp/ready /tmp/live
              exec nginx -g 'daemon off;'
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -ec
                - test -f /tmp/ready
            periodSeconds: 3
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 2
          livenessProbe:
            exec:
              command:
                - /bin/sh
                - -ec
                - test -f /tmp/live
            initialDelaySeconds: 8
            periodSeconds: 5
            timeoutSeconds: 2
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
  name: web-demo
  namespace: lab-k8s-resilience-010
spec:
  type: ClusterIP
  selector:
    app: web-demo
    lab: resilience-010
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-demo-pdb
  namespace: lab-k8s-resilience-010
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web-demo
      lab: resilience-010
~~~

### 4.1. Vì sao chọn cấu hình này?

| Thành phần | Vai trò của cấu hình |
|---|---|
| Namespace riêng | Giới hạn phạm vi tài nguyên để quan sát và dọn dẹp |
| Deployment 3 replicas | Có đủ bản sao để xem một Pod lỗi và PDB giữ hai Pod healthy |
| `maxSurge: 1`, `maxUnavailable: 0` | Cho rollout có chỗ tạo Pod mới trước khi giảm available replicas nếu đủ capacity |
| Labels `app` và `lab` | Được dùng đồng nhất bởi Deployment selector, Service và PDB |
| `topologySpreadConstraints` | Khuyến khích phân bố Pod qua hostname nếu cluster nhiều node |
| `ScheduleAnyway` | Không bắt buộc phải có nhiều node trong phần lab A–C |
| Liveness/readiness bằng file | Cho phép mô phỏng hai kiểu lỗi mà không sửa image hay code ứng dụng |
| Image NGINX Alpine | Có shell và các lệnh cơ bản cho việc tạo/xóa file |
| ClusterIP Service | Quan sát routing nội bộ, không tạo LoadBalancer công khai |
| PDB `minAvailable: 2` | Cho tối đa một lần gián đoạn có chủ đích khi ba Pod healthy |

**Quan trọng về scheduling:** `ScheduleAnyway` là yêu cầu mềm, không bảo đảm mỗi Pod nằm trên node khác. Với một node duy nhất, cả ba Pod có thể cùng chạy trên node đó. Để làm bài drain, cần kiểm tra phân bố node và điều kiện riêng tại mục 13, không suy từ manifest.

**Quan trọng về lưu trữ:** các file `/tmp/ready` và `/tmp/live` chỉ là công tắc thử nghiệm nằm trong container writable layer, không đại diện dữ liệu nghiệp vụ. Khi container restart, lệnh khởi động tạo lại hai file, nên trạng thái phục hồi có thể quan sát được.

### 4.2. Xác thực cấu trúc trước apply

~~~bash
kubectl apply --dry-run=client -f lab-resilience.yaml
~~~

`--dry-run=client` giúp kiểm tra cục bộ ở mức `kubectl`, không bảo đảm admission, quota, registry, image hoặc scheduler thật sẽ thành công. Nếu có quyền và cluster hỗ trợ, có thể dùng `--dry-run=server` để kiểm tra phía API mà không lưu đối tượng, nhưng admission webhooks vẫn có thể tham gia vào đường kiểm tra.

### 4.3. Triển khai và chờ trạng thái ổn định

~~~bash
kubectl apply -f lab-resilience.yaml

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get service web-demo
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Kỳ vọng: Deployment `READY 3/3`, ba Pod Running/Ready, Service có ClusterIP và PDB có `ALLOWED DISRUPTIONS` bằng 1 khi mọi điều kiện đã hội tụ.

Nếu image không kéo được, Pod Pending hoặc PDB vẫn hiển thị 0 khi cả ba Pod chưa Ready, **không bắt đầu gây lỗi**. Hãy kiểm tra:

~~~bash
kubectl -n "$NS" describe deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo
kubectl -n "$NS" get events --sort-by=.lastTimestamp
~~~

Các giá trị minh họa trong bài phụ thuộc số Pod thực sự healthy, không phải chỉ phụ thuộc `replicas: 3`.

## 5. Chụp trạng thái ban đầu: Pod, EndpointSlice, PDB

### 5.1. Danh sách Pod và node phân công

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pods -l app=web-demo \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IP:.status.podIP,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount'
~~~

Bảng thứ hai hữu ích khi so sánh Pod name, node, IP, trạng thái container Ready và restart count. Nếu cách trình bày custom-columns không được shell/kubectl phiên bản đang dùng hỗ trợ, dùng lệnh `-o wide` và `-o yaml` thay thế.

Ghi lại:

- Tên từng Pod.
- Pod UID và Pod IP.
- Node mà Pod đang chạy.
- Container `restartCount` của từng Pod.
- Điều kiện `Ready` hiện tại.

Chọn một Pod lab để thực hành:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo
POD=<TEN_POD_WEB_DEMO>
kubectl -n "$NS" get pod "$POD" -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n "$NS" get pod "$POD" -o jsonpath='{.status.podIP}{"\n"}'
~~~

Thay `<TEN_POD_WEB_DEMO>` bằng tên thực tế, ví dụ một Pod bắt đầu bằng `web-demo-`; không chọn Pod thuộc workload khác.

### 5.2. Đọc EndpointSlice

~~~bash
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo

kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
~~~

Tìm:

~~~yaml
endpoints:
  - addresses:
      - 10.244.1.23
    conditions:
      ready: true
    targetRef:
      kind: Pod
      name: web-demo-example
~~~

Đoạn trên chỉ là hình dung; IP, tên Pod, trường điều kiện và thứ tự EndpointSlice trên cluster của bạn sẽ khác. Một Service có thể có nhiều EndpointSlice, và `endpoints[].conditions` có thể hiển thị `serving`, `terminating` nếu được hỗ trợ.

Điểm phải xác minh: **ba địa chỉ Pod sẵn sàng** được thể hiện thông qua những endpoint có `conditions.ready: true`, sau khi controller và routing đã hội tụ.

### 5.3. Đọc ngân sách PDB

~~~bash
kubectl -n "$NS" describe pdb web-demo-pdb
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Các trường `status` thường cần quan tâm:

| Trường PDB | Nghĩa |
|---|---|
| `currentHealthy` | Số Pod được tính healthy theo điều kiện của PDB |
| `desiredHealthy` | Số Pod healthy tối thiểu cần duy trì theo cấu hình |
| `expectedPods` | Số Pod được PDB dự kiến theo controller và selector |
| `disruptionsAllowed` | Số lần disruption có chủ đích hiện được cho phép theo tính toán của PDB |
| `observedGeneration` | Generation của PDB mà status đã quan sát |
| `disruptedPods` | Thông tin về những Pod đã được chấp nhận eviction và đang chờ hoàn tất trong những tình huống liên quan |

Ở trạng thái ổn định với ba Pod Ready và `minAvailable: 2`:

~~~text
expectedPods:       3
currentHealthy:     3
desiredHealthy:     2
disruptionsAllowed: 1
~~~

**Đây là kỳ vọng khi controller đã cập nhật trạng thái**, không phải giá trị phải xuất hiện lập tức sau mỗi lệnh. PDB controller và kubelet/EndpointSlice controller có độ trễ hội tụ.

### 5.4. Hiểu công thức mức cơ bản

Trong điều kiện lab đơn giản, không có eviction đang diễn ra:

~~~text
disruptionsAllowed ≈ max(0, currentHealthy - desiredHealthy)

3 healthy - 2 desired = 1 allowed
2 healthy - 2 desired = 0 allowed
1 healthy - 2 desired = 0 allowed
~~~

Công thức trực giác trên **không thay thế thuật toán thực tế** của PDB controller. Hệ thống còn tính disruptive pods đang chờ, unhealthy pod eviction policy, owner/controller replica counts và những trạng thái hội tụ. Khi điều tra sự cố, đọc trực tiếp `PDB.status.disruptionsAllowed`.

## 6. Bài diễn tập 1 — Một Pod mất readiness

### 6.1. Mục tiêu

Cho một container vẫn Running nhưng Pod NotReady, rồi xem:

- Deployment còn `replicas=3`, không tự tạo Pod thứ tư chỉ vì một Pod NotReady.
- EndpointSlice giữ endpoint trong danh sách hoặc thay đổi điều kiện, nhưng **Pod NotReady không được chọn làm backend Ready**.
- PDB `currentHealthy` có thể giảm từ 3 xuống 2; `disruptionsAllowed` giảm từ 1 xuống 0.
- Liveness vẫn thành công, nên container **không bị restart** chỉ vì readiness fail.

### 6.2. Gây lỗi readiness đúng Pod lab

Kiểm tra Pod đã chọn:

~~~bash
kubectl -n "$NS" get pod "$POD" -o wide
kubectl -n "$NS" exec "$POD" -c nginx -- ls -l /tmp/ready /tmp/live
~~~

Xóa **chỉ** công tắc readiness:

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- rm /tmp/ready
~~~

Không xóa `/tmp/live` ở bước này. Sau khoảng hai lần probe thất bại, Pod được kỳ vọng chuyển NotReady.

Quan sát:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" describe pod "$POD"
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
~~~

Đối chiếu Pod IP và `targetRef.name` với EndpointSlice: Pod được làm NotReady có thể vẫn nằm trong EndpointSlice với `ready: false`; **không kết luận “mất endpoint” có nghĩa EndpointSlice nhất thiết xóa hẳn entry**.

### 6.3. Kết quả kỳ vọng

| Đại lượng | Trước lỗi | Sau một Pod NotReady, khi đã hội tụ |
|---|---:|---:|
| Deployment desired replicas | 3 | 3 |
| Số Pod tồn tại | 3 | Thường vẫn 3 |
| Pod Ready | 3 | 2 |
| Service endpoints Ready | 3 | 2 |
| PDB `currentHealthy` | 3 | 2 |
| PDB `desiredHealthy` | 2 | 2 |
| PDB `disruptionsAllowed` | 1 | 0 |
| Restart count của Pod bị lỗi | Không đổi | Thường không đổi |

**Vì sao không có Pod mới tự xuất hiện?** ReplicaSet duy trì **số Pod còn tồn tại** theo desired replicas, không luôn tạo thêm Pod để thay một Pod NotReady đang chạy. Readiness là tín hiệu phục vụ traffic, còn liveness mới có thể kích hoạt restart container.

### 6.4. Phục hồi readiness

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- touch /tmp/ready

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pods -l app=web-demo
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Kỳ vọng: ba Pod Ready, `disruptionsAllowed=1` sau khi PDB cập nhật.

Nếu chưa khôi phục, kiểm tra probe Events, node health, image process, selector và nội dung tệp. Không chuyển sang bài drain khi PDB còn 0 mà không hiểu nguyên nhân.

## 7. Bài diễn tập 2 — Mất toàn bộ backend Ready của Service

### 7.1. Vì sao cần diễn tập tình huống này?

Một Service tồn tại và có ClusterIP không đồng nghĩa nó đang phục vụ được. Nếu tất cả Pod nằm sau Service không Ready, client có thể gặp lỗi kết nối, timeout hoặc phản hồi thất bại tùy đường dataplane.

Mục tiêu là cố ý tạo **0 endpoint Ready** trong namespace lab, rồi phục hồi. Điều này giúp phân biệt:

- `Service object tồn tại` với `Service có backend Ready`.
- `Pod Running` với `Pod nhận traffic`.
- `PDB bị cạn ngân sách` với `Service mất khả dụng`.

### 7.2. Xác nhận đây chỉ là Service lab

~~~bash
kubectl -n "$NS" get service web-demo -o yaml
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Tất cả ba Pod phải có label `app=web-demo` và `lab=resilience-010`. Không chạy vòng lặp xóa file với selector chỉ có `app` nếu cluster lab có workload khác trùng nhãn; ví dụ dưới đây dùng hai label.

### 7.3. Làm cả ba Pod NotReady

~~~bash
for p in $(kubectl -n "$NS" get pods \
  -l app=web-demo,lab=resilience-010 \
  -o jsonpath='{.items[*].metadata.name}'); do
  kubectl -n "$NS" exec "$p" -c nginx -- rm -f /tmp/ready
done
~~~

Trong Bash/sh, vòng lặp trên áp dụng cho **chỉ các Pod được chọn bởi hai label**. Nếu Pod đã bị thay thế hoặc lệnh exec lỗi giữa chừng, cần đọc lại danh sách và xử lý riêng; không suy rằng mọi bước đều thành công.

Sau khi readiness probes hội tụ:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get service web-demo
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Kỳ vọng:

~~~text
Pod Ready:           0/3
Service endpoints Ready: 0
PDB currentHealthy:  0
PDB desiredHealthy:  2
PDB disruptionsAllowed: 0
~~~

Điều đáng chú ý: các container NGINX vẫn có thể Running, vì `/tmp/live` chưa bị xóa. **Không có endpoint Ready là một sự cố khả dụng dù Pod và Service object vẫn tồn tại.**

### 7.4. Kiểm tra từ client trong cluster

Nếu NGINX Alpine image lab có BusyBox `wget`, một cách kiểm tra nhanh là exec trong một Pod web-demo vẫn Running:

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- \
  wget -T 3 -qO- http://web-demo/
~~~

Khi 0 endpoint Ready, request qua `web-demo` được kỳ vọng không có backend để phục vụ, nhưng dạng lỗi cụ thể có thể là connection refused, timeout hoặc phản hồi khác do network stack và proxy. Lệnh `exec` vào Pod NotReady vẫn có thể hoạt động nếu container còn chạy và kubelet/API có thể thực hiện exec.

**Không dùng `kubectl port-forward svc/web-demo` làm bằng chứng duy nhất** cho việc ClusterIP phân phối theo EndpointSlice: port-forward có đường chọn Pod khác cơ chế client nội bộ qua Service, và có thể hành xử khác khi Pod NotReady.

Nếu image thiếu `wget`, sử dụng một client Pod tạm thời trong chính namespace lab bằng image được phép; dọn client trước khi diễn tập node drain vì Pod tạo thủ công không có controller có thể khiến drain từ chối.

### 7.5. Phục hồi lần lượt để hiểu sự hội tụ

Phục hồi một Pod trước:

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- touch /tmp/ready
kubectl -n "$NS" get pods -l app=web-demo
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Kỳ vọng sau khi hội tụ: khoảng một endpoint Ready, nhưng `disruptionsAllowed=0` vì PDB yêu cầu ít nhất hai Pod healthy.

Phục hồi các Pod còn lại:

~~~bash
for p in $(kubectl -n "$NS" get pods \
  -l app=web-demo,lab=resilience-010 \
  -o jsonpath='{.items[*].metadata.name}'); do
  kubectl -n "$NS" exec "$p" -c nginx -- touch /tmp/ready
done

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Đừng tiếp tục khi số Pod Ready chưa trở về 3 hoặc PDB chưa hội tụ. Nếu Service vẫn không có endpoint Ready sau khi Pod Ready, kiểm tra Service selector và EndpointSlice label/controller trước khi quy lỗi cho PDB.

## 8. Bài diễn tập 3 — Liveness failure làm container restart

### 8.1. Mục tiêu và giới hạn

Liveness probe kiểm tra container còn đủ khỏe để tiếp tục chạy. Khi probe fail quá ngưỡng, kubelet có thể kết thúc và restart container theo Pod restart policy. Trong lab này, file `/tmp/live` biến mất khiến probe fail.

Khác với readiness:

- Readiness fail → Pod bị loại khỏi routing Ready, container chưa nhất thiết restart.
- Liveness fail → kubelet restart **container**, Pod UID thường giữ nguyên.
- Pod bị xóa/evict → ReplicaSet tạo **Pod mới với UID mới**, nếu cần để duy trì replicas.

### 8.2. Ghi lại trạng thái trước khi gây lỗi

~~~bash
kubectl -n "$NS" get pod "$POD" -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n "$NS" describe pod "$POD"
~~~

Bảo đảm Pod đang Ready, không phải Pod đã bị xóa ở một bước trước. Nếu tên `$POD` không còn tồn tại, lấy một tên Pod mới từ lệnh `get pods`.

### 8.3. Gây liveness failure

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- rm /tmp/live
~~~

Theo cấu hình lab, sau hai lần liveness probe thất bại cách nhau khoảng 5 giây, kubelet dự kiến restart container. Cần chờ đủ thời gian cho probe và termination; không chạy lệnh kill cưỡng bức.

Quan sát:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -w
~~~

Nhấn Ctrl+C để kết thúc theo dõi. Sau đó:

~~~bash
kubectl -n "$NS" get pod "$POD" -o wide
kubectl -n "$NS" describe pod "$POD"
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Kỳ vọng:

1. Có Event liveness probe failed/kubelet restart nếu Events còn được giữ.
2. Container restart count tăng.
3. Pod UID thường **không đổi**, bởi container được restart bên trong cùng Pod.
4. Lệnh khởi động tạo lại `/tmp/live` và `/tmp/ready`, Pod dần Ready trở lại.
5. Trong lúc restart, Service mất một endpoint Ready; PDB có thể giảm ngân sách tạm thời.

**PDB không ngăn liveness restart**. Đây không phải voluntary eviction qua Eviction API.

### 8.4. Nếu không quan sát được restart

Kiểm tra:

- Lệnh đã chạy đúng container `nginx` và đúng Pod chưa?
- Probe `exec test -f /tmp/live` có trong Pod spec thực tế không?
- File `/tmp/live` có bị tiến trình nào tái tạo trước khi probe fail không?
- Probe có bị chặn bởi container đang terminating hoặc node không khỏe không?
- Kubelet có ghi Event probe failed không?

Nếu Pod chưa Ready trở lại sau vài lần restart, xem `kubectl describe pod` và container logs; không tăng failureThreshold hoặc restart Pod thủ công trước khi hiểu nguyên nhân.

## 9. Ba kiểu lỗi không thể đánh đồng

| Sự kiện | Đối tượng nào thay đổi? | Controller chịu trách nhiệm | PDB có chặn không? |
|---|---|---|---|
| Xóa `/tmp/ready` | Pod Ready chuyển False; EndpointSlice cập nhật | Kubelet, EndpointSlice controller | Không chặn readiness fail |
| Xóa `/tmp/live` | Container có thể restart; Pod UID vẫn giữ | Kubelet | Không chặn liveness restart |
| `kubectl delete pod` trực tiếp | Pod bị xóa; ReplicaSet tạo Pod thay thế | Kubelet, ReplicaSet/Deployment | Không bảo vệ thao tác DELETE trực tiếp như Eviction API |
| Eviction API | Pod được yêu cầu eviction nếu budget/policy cho phép | API/PDB + kubelet/controller | **Có**, với request áp dụng PDB |
| `kubectl drain` | Node unschedulable, Pod được eviction theo chính sách | kubectl, Eviction API, controllers | **Có**, trừ các chế độ bypass không dùng trong lab |
| Node crash/mất điện | Pod/process biến mất ngoài kế hoạch | Node controller/kubelet khi có thể | Không thể ngăn sự cố ngoài kế hoạch |

Như vậy, PDB và readiness phục vụ **hai mục tiêu khác nhau**. Readiness bảo vệ routing từ Service tới backend sẵn sàng; PDB bảo vệ mức khả dụng tối thiểu trong một số hoạt động vận hành có thể điều phối. Cả hai không thay thế backup, HA topology hoặc idempotent transaction.

## 10. PodDisruptionBudget: cách tính và giới hạn

### 10.1. Vì sao minAvailable=2?

Với ba Pod ban đầu:

~~~text
Tổng số Pod mong muốn:  3
PDB minAvailable:      2
Ngân sách khi 3 Ready:  1 eviction
Ngân sách khi 2 Ready:  0 eviction
Ngân sách khi 1 Ready:  0 eviction
~~~

Nếu muốn bảo đảm không có downtime khi cả node bị mất, chỉ PDB là không đủ. Cần replica phân bố trên failure domains khác nhau, capacity dự phòng, readiness chính xác và routing/connection draining.

### 10.2. PDB áp dụng cho eviction có chủ đích

Các trường hợp điển hình PDB có tác dụng:

- `kubectl drain` dùng Eviction API.
- Công cụ vận hành node gọi Eviction API để đưa workload khỏi một node.
- Một số quy trình bảo trì cluster chủ động và tôn trọng PDB.

Các trường hợp PDB **không đảm bảo bảo vệ**:

- Node mất điện hoặc kernel panic.
- Container OOMKilled hay liveness probe fail.
- Pod bị xóa trực tiếp không qua Eviction API.
- Replica bị scale down trực tiếp bằng Deployment/ReplicaSet controller.
- Deployment rolling update theo strategy của Deployment (PDB không giới hạn trực tiếp các xóa Pod của rollout).
- Dữ liệu trong `emptyDir` hoặc local PV bị mất khi Pod/node hỏng.

Khi cần giới hạn update của Deployment, xem `strategy.rollingUpdate.maxUnavailable` và `maxSurge`. Khi cần giới hạn voluntary eviction, xem PDB. Hai cơ chế nên được thiết kế phối hợp nhưng không đồng nhất.

### 10.3. PDB minAvailable và maxUnavailable

PDB có thể khai báo **một trong hai**:

~~~yaml
spec:
  minAvailable: 2
~~~

hoặc:

~~~yaml
spec:
  maxUnavailable: 1
~~~

Không khai báo cả hai trong một PDB. Với workload có controller và số replica xác định, `maxUnavailable: 1` thể hiện số Pod được phép gián đoạn có chủ đích theo công thức của PDB controller. `minAvailable: 2` nhấn mạnh số Pod healthy cần duy trì. Khi dùng phần trăm, việc làm tròn có thể làm kết quả khác trực giác: phải kiểm tra status thực tế.

### 10.4. Unhealthy pod eviction policy

Một số phiên bản Kubernetes hỗ trợ `spec.unhealthyPodEvictionPolicy` với các giá trị như:

- `IfHealthyBudget`: chính sách mặc định trong ngữ cảnh được hỗ trợ; eviction của Pod không healthy còn phụ thuộc ứng dụng có đủ Pod healthy theo budget hay không.
- `AlwaysAllow`: cho phép evict Pod đang Running nhưng không healthy ngay cả khi không còn budget, giúp drain node tránh kẹt vì Pod đã hỏng.

Bài lab **không đặt** trường này để dùng hành vi mặc định của cluster. Nếu gặp Pod NotReady cản drain, không bật `AlwaysAllow` một cách vô điều kiện trên production; cần hiểu liệu Pod đang unhealthy có dữ liệu cần giữ, controller có tạo lại được và storage có ràng buộc node hay không.

**Chi tiết quan trọng cho diễn tập:** muốn chứng minh PDB từ chối khi `disruptionsAllowed=0`, hãy thử evict một Pod **healthy** còn lại, không dựa vào hành vi evict Pod đang unhealthy vì policy có thể khác nhau.

## 11. Bài diễn tập 4 — Thử Eviction API ngay trong namespace lab

Phần này tùy chọn nếu tài khoản không có quyền `create pods/eviction`. Nó cho phép quan sát PDB mà **không cần cordon hoặc drain node**.

### 11.1. Kiểm tra quyền

~~~bash
kubectl auth can-i create pods/eviction -n "$NS"
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get pods -l app=web-demo -o wide
~~~

Nếu không có quyền, bỏ qua bài 11; không xin `cluster-admin` chỉ để thử eviction.

### 11.2. Tạo lại trạng thái 3 Ready rồi làm một Pod NotReady

Trước tiên bảo đảm tất cả Pod trở về Ready bằng vòng lặp từ mục 7.5. Chờ PDB `disruptionsAllowed=1`.

Sau đó chọn hai **Pod khác nhau**:

- `UNREADY_POD`: Pod bạn sẽ làm readiness fail.
- `HEALTHY_POD`: Pod vẫn Ready, được dùng làm mục tiêu Eviction API.

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
UNREADY_POD=<TEN_POD_1>
HEALTHY_POD=<TEN_POD_2>

kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- rm /tmp/ready
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Chờ đến khi `currentHealthy=2` và `disruptionsAllowed=0`, rồi mới thử eviction. Nếu chưa hội tụ, đừng suy kết quả từ thời điểm quá sớm.

### 11.3. Gửi Eviction API cho Pod healthy

Lưu file `lab-eviction.json`, thay `<TEN_POD_2>` bằng tên thật của `HEALTHY_POD`:

~~~json
{
  "apiVersion": "policy/v1",
  "kind": "Eviction",
  "metadata": {
    "name": "<TEN_POD_2>",
    "namespace": "lab-k8s-resilience-010"
  }
}
~~~

Gửi request vào đúng endpoint của **Pod lab**:

~~~bash
kubectl create --raw \
  "/api/v1/namespaces/lab-k8s-resilience-010/pods/$HEALTHY_POD/eviction" \
  -f lab-eviction.json
~~~

Đây là một thao tác ghi thật; chỉ chạy khi đã xác nhận tên Pod và namespace. Nếu PDB có `disruptionsAllowed=0` và Pod mục tiêu healthy, kỳ vọng API từ chối eviction, thường là **HTTP 429 Too Many Requests** hoặc thông báo liên quan PodDisruptionBudget.

**Không đảm bảo mọi cụm xuất chính xác cùng một thông báo lỗi.** Nếu Pod được evict thành công, lập tức kiểm tra xem PDB đã hội tụ trước request hay chưa, Pod có bị chọn bởi PDB không, policy hiện tại và quyền/đường gọi. Không gửi lặp liên tục để tạo tải.

### 11.4. Khôi phục rồi thử một eviction hợp lệ

~~~bash
kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- touch /tmp/ready
kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Khi mọi Pod healthy và `disruptionsAllowed=1`, có thể thử lại request eviction đối với một Pod Ready còn tồn tại, **chỉ khi bạn chấp nhận Pod lab được xóa và tạo lại**.

Sau eviction thành công:

- Pod cũ bắt đầu termination.
- ReplicaSet tạo Pod thay thế có tên và UID mới.
- `currentHealthy` có thể giảm tạm thời.
- Sau Pod mới Ready và PDB controller hội tụ, budget trở lại 1.

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -w
kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Nhấn Ctrl+C để kết thúc watch. Nếu Pod cũ đã bị xóa, biến `$HEALTHY_POD` có thể không còn hợp lệ; chọn lại tên Pod trước các thao tác tiếp theo.

### 11.5. Phân biệt với kubectl delete pod

Nếu thay request Eviction API bằng:

~~~bash
kubectl -n "$NS" delete pod <TEN_POD_LAB>
~~~

thao tác DELETE trực tiếp **không tôn trọng ngân sách PDB như Eviction API**. Ví dụ chỉ dành cho hiểu biết: không chạy lệnh này để “vượt” PDB trên cluster thực tế. Controller có thể tạo Pod mới nhưng vẫn có cửa sổ ít hơn hai Pod healthy.

Mục đích PDB chính là làm cho **công cụ bảo trì chủ động** hợp tác với mức khả dụng mong muốn, không phải cơ chế ngăn mọi cách xóa Pod.

## 12. Trước khi drain node: điều kiện an toàn bắt buộc

`kubectl drain <NODE>` tác động **toàn bộ Pod có thể evict trên node**, không chỉ Pod trong namespace của bài lab. Vì vậy phần này yêu cầu một **cluster hoặc node worker dành riêng cho diễn tập**.

### 12.1. Cổng kiểm tra GO/NO-GO

Chỉ tiếp tục khi **tất cả** điều kiện sau đúng:

- [ ] Đây là cluster sandbox có thể gián đoạn, không phải production/staging dùng chung.
- [ ] Bạn có quyền và đã được giao bảo trì node mục tiêu.
- [ ] Có ít nhất **hai worker node Ready**, node còn lại đủ CPU/RAM/ephemeral storage.
- [ ] Node mục tiêu là **worker**, không chứa static Pod/control-plane/etcd member.
- [ ] Danh sách Pod trên node chỉ có workload lab được phép di dời và những DaemonSet hệ thống đã được đánh giá.
- [ ] Không có StatefulSet/local PV/Job quan trọng, Pod tạo thủ công hoặc dữ liệu cần giữ trên node.
- [ ] Tất cả Pod web-demo đã Ready và PDB `disruptionsAllowed=1`.
- [ ] Có quyền `uncordon` và khả năng xử lý sự cố nếu drain bị timeout.
- [ ] Có người giám sát Service/Pod/PDB/Node sau khi drain.

**Bất kỳ điều kiện nào không đạt → NO-GO.** Bỏ phần drain và dùng Eviction API cấp namespace ở mục 11.

### 12.2. Kiểm kê node, không suy đoán

~~~bash
kubectl get nodes -o wide
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl get pdb -A
~~~

Chọn một node đã xác minh dành cho lab và có ít nhất một Pod `web-demo`:

~~~bash
DRAIN_NODE=<TEN_WORKER_NODE_CHUYEN_CHO_LAB>

kubectl get node "$DRAIN_NODE" -o wide
kubectl describe node "$DRAIN_NODE"
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

Đọc **tất cả Pod trên node**, không chỉ Pod trong lab. Nếu thấy CoreDNS, metrics server, ingress, database, operator hoặc workload khác không được phép gián đoạn, hãy dừng. Một node đang Running/Ready chưa chắc là node an toàn để drain.

### 12.3. Đánh giá capacity và topology

~~~bash
kubectl get nodes -o wide
kubectl -n "$NS" describe deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo -o wide
~~~

Nếu trên toàn cluster chỉ có một worker schedulable, sau cordon không có chỗ cho Pod thay thế. PDB có thể giữ ngân sách ở 0 và drain chờ mãi. Thêm node, giải phóng capacity hoặc bỏ phần drain. Không dùng `--force` để vượt qua thiếu capacity.

### 12.4. Khi drain không thể làm rỗng node

Một số Pod được thiết kế để ở lại node:

- **DaemonSet Pod** (CNI, CSI, logging...) thường bị `kubectl drain` bỏ qua khi dùng `--ignore-daemonsets`.
- **Static Pod/mirror Pod** không thể di chuyển/xóa bằng Eviction API từ `kubectl drain`.
- Pod có `emptyDir` có thể khiến drain yêu cầu chấp nhận mất dữ liệu bằng `--delete-emptydir-data`, nhưng không nên thêm cờ này nếu chưa đánh giá.
- Pod không có controller có thể khiến drain từ chối; không thêm `--force` khi chưa biết hậu quả.
- Local PV có thể khiến Pod thay thế không thể schedule ở node khác.

Trong lab có manifest `web-demo` ở mục 4, **không khai báo `emptyDir`**. Các file giả lập tồn tại trong container writable layer và được phép mất khi container/Pod thay thế. Nếu bất kỳ Pod khác trên node có `emptyDir`, quay lại bước kiểm kê; đừng dùng cờ xóa dữ liệu tạm chỉ để qua lỗi.

## 13. Bài diễn tập 5 — Drain node bị PDB chặn rồi được phép

**Chỉ chạy mục này khi toàn bộ checklist mục 12 đạt.** Thực hiện hai lượt: thử drain lúc PDB không có ngân sách và drain sau khi đã khôi phục đủ healthy replicas.

### 13.1. Chọn đúng một Pod ngoài node mục tiêu để làm NotReady

Ý tưởng:

- Node A (mục tiêu drain) có ít nhất một Pod web-demo **healthy**.
- Node B khác A có một Pod web-demo được làm **NotReady**.
- Khi chỉ còn hai Pod healthy, PDB `minAvailable: 2` có `disruptionsAllowed=0`.
- Drain node A cố evict một Pod healthy và phải chờ/từ chối theo PDB.

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
DRAIN_NODE=<TEN_WORKER_NODE_CHUYEN_CHO_LAB>
UNREADY_POD=<TEN_POD_WEB_DEMO_TREN_NODE_KHAC>
~~~

**Cực kỳ quan trọng:** xác minh `UNREADY_POD` ở node khác với `DRAIN_NODE`. Nếu làm NotReady Pod ngay trên node drain, policy eviction của unhealthy Pod có thể khiến kết quả khác mục đích thử nghiệm.

~~~bash
kubectl -n "$NS" get pod "$UNREADY_POD" -o wide
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

Nếu không có Pod web-demo nằm trên node khác, không thực hiện nhánh này. Có thể dùng Eviction API ở mục 11 để kiểm tra PDB mà không drain node.

### 13.2. Làm một Pod không healthy

~~~bash
kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- rm /tmp/ready

kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Đợi status hội tụ tới:

~~~text
currentHealthy: 2
desiredHealthy: 2
disruptionsAllowed: 0
~~~

### 13.3. Cordon node đích

~~~bash
kubectl cordon "$DRAIN_NODE"
kubectl get node "$DRAIN_NODE"
~~~

Node thường hiển thị `SchedulingDisabled` nhưng vẫn có thể `Ready`. **Cordon chỉ ngăn scheduler đặt Pod mới bình thường lên node, không xóa Pod hiện có**, và không thay thế drain.

### 13.4. Thử drain với timeout ngắn

~~~bash
kubectl drain "$DRAIN_NODE" \
  --ignore-daemonsets \
  --timeout=30s
~~~

Nếu chỉ có Pod lab và DaemonSet được kiểm kê trên node, kỳ vọng một Pod web-demo healthy không thể được evict vì PDB không còn ngân sách. Lệnh có thể lặp retry theo thời gian rồi hết `--timeout`.

**Không lấy một lỗi timeout làm bằng chứng duy nhất rằng PDB hoạt động:** lệnh còn có thể bị chặn bởi Pod unmanaged, local storage, API error, webhook, storage hoặc node không phản hồi. Đọc thông báo cụ thể và so PDB status:

~~~bash
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

Nếu drain đã evict một Pod khác, ghi nhận tác động thật. **Drain không phải transaction có rollback**; node vẫn cordon và một số Pod có thể đã thay đổi ngay cả khi lệnh trả lỗi.

### 13.5. Khôi phục readiness và cho phép drain lại

~~~bash
kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- touch /tmp/ready

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Đợi ba Pod healthy, `disruptionsAllowed=1`. Nếu `UNREADY_POD` đã bị xóa/thay thế, không chạy exec theo tên cũ; xem Pod hiện tại và xác định nguyên nhân trước.

Khi đạt điều kiện:

~~~bash
kubectl drain "$DRAIN_NODE" \
  --ignore-daemonsets \
  --timeout=10m
~~~

Điều mong đợi trong cluster lab có đủ capacity:

1. Eviction API cho phép từng Pod healthy bị evict theo ngân sách.
2. Deployment/ReplicaSet tạo Pod thay thế.
3. Scheduler đặt Pod thay thế trên worker **khác node đã cordon**.
4. Khi Pod mới Ready, PDB budget có thể phục hồi, cho phép eviction tiếp theo.
5. Drain hoàn tất sau khi những Pod có thể di dời ra khỏi node.

Nếu node chỉ có một Pod web-demo và đủ healthy replicas, drain có thể kết thúc khá nhanh. Nếu có nhiều Pod web-demo trên node, PDB có thể làm eviction diễn ra tuần tự theo khả năng hồi phục.

**Không được dùng `--disable-eviction` hoặc `--force` nếu lệnh bị chặn**. Điều đó phá mục tiêu bài diễn tập PDB và có thể ảnh hưởng workload khác.

### 13.6. Quan sát Pod mới và trạng thái node

~~~bash
kubectl get node "$DRAIN_NODE"
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

Kỳ vọng: node vẫn `SchedulingDisabled`; Pod web-demo mới chạy trên node còn schedulable; Service có lại ba endpoint Ready sau khi hội tụ. Những DaemonSet Pod có thể vẫn hiện diện trên node vì `--ignore-daemonsets` **không xóa chúng**.

### 13.7. Kết thúc bảo trì và uncordon

**Chỉ uncordon khi node thực sự Ready và được phép nhận workload.** Trong lab không reboot node, việc quay lại scheduler có thể thực hiện sau khi xác minh node khỏe:

~~~bash
kubectl get node "$DRAIN_NODE" -o wide
kubectl uncordon "$DRAIN_NODE"
kubectl get node "$DRAIN_NODE" -o wide
~~~

Kết quả kỳ vọng: node không còn `SchedulingDisabled`. Các Pod đã được di dời **không tự động quay về node cũ**; Kubernetes không di chuyển ngược Pod chỉ vì node được uncordon.

Nếu node bị NotReady hoặc cần bảo trì thật, không uncordon vội. Liên hệ chủ sở hữu cluster và dùng runbook node recovery tương ứng.

### 13.8. Tình huống drain lỗi phải hủy bài

Nếu phải dừng khi node đã cordon:

1. Ghi lại lý do và danh sách Pod còn lại.
2. Nếu chỉ do PDB chưa hồi phục, khôi phục `/tmp/ready` và đợi Pod Ready.
3. Không thay `minAvailable` hoặc xóa PDB để ép drain.
4. Nếu **không tiếp tục bảo trì**, đánh giá node Ready và workload đã ổn định, rồi `kubectl uncordon "$DRAIN_NODE"`.
5. Kiểm tra Deployment, EndpointSlice, PDB, client và các tài nguyên khác trên node.
6. Báo sự cố hoặc hậu quả phát sinh cho người quản lý môi trường lab nếu cần.

**Luôn xử lý trạng thái cordon trước khi kết thúc lab.** Không để một node dùng chung bị SchedulingDisabled vì thử nghiệm dở dang.

## 14. Đọc kết quả drain theo thời gian

~~~mermaid
flowchart TD
    A["Node worker được cordon"] --> B["kubectl drain chọn Pod cần eviction"]
    B --> C{"PDB disruptionsAllowed > 0<br/>cho Pod healthy?"}
    C -- "Không" --> D["Eviction bị từ chối/chờ<br/>hoặc drain timeout"]
    D --> E["Khôi phục healthy replicas<br/>hoặc thêm capacity"]
    E --> C
    C -- "Có" --> F["Eviction API chấp nhận"]
    F --> G["Pod cũ Terminating;<br/>ReplicaSet tạo Pod thay thế"]
    G --> H{"Pod mới Ready trên node khác?"}
    H -- "Chưa" --> I["Kiểm tra Pending, quota,<br/>taints, resources, PVC"]
    I --> H
    H -- "Rồi" --> J["PDB budget có thể phục hồi"]
    J --> K{"Node còn Pod cần evict?"}
    K -- "Có" --> B
    K -- "Không" --> L["Drain xong;<br/>xác minh rồi uncordon"]
~~~

**Lưu ý:** điều kiện có budget dương là cách hình dung với Pod healthy trong bài. PDB controller có xử lý đặc biệt cho Pod unhealthy và trạng thái eviction đang tiến hành; phải xem chính sách và thông báo API cụ thể của phiên bản Kubernetes khi phân tích một case thật.

### 14.1. Cùng là “không truy cập được”, nhưng nơi lỗi khác nhau

| Triệu chứng | Nên quan sát ở đâu trước? | Ví dụ nguyên nhân |
|---|---|---|
| Pod Ready False, container Running | Readiness probe, Pod Events | File readiness mất, dependency lỗi |
| Pod restartCount tăng | Liveness, container lastState, kubelet Events | Probe fail, OOMKilled, crash |
| Pod Ready nhưng Service không có endpoint phù hợp | Service selector, EndpointSlice | Selector không khớp, endpoint propagation |
| Service có endpoint Ready nhưng request thất bại | App logs, networking, NetworkPolicy, proxy | App lỗi, route lỗi, connection draining |
| PDB `disruptionsAllowed=0` | PDB status và healthy pods | Mất readiness, thiếu replicas |
| Drain chờ mãi | Pod/Events, PDB, storage, node capacity | PDB block, Pending replacement, local PV |
| Drain hoàn tất nhưng node còn DaemonSet | Pod ownerReferences, DaemonSet | Hành vi dự kiến của `--ignore-daemonsets` |
| Node sau drain vẫn SchedulingDisabled | Node spec.unschedulable | Chưa uncordon |
| Pod mới Pending | FailedScheduling Events | Node taint, CPU/RAM, affinity, PVC |
| EndpointSlice vẫn chứa Pod NotReady | `endpoints[].conditions.ready` | Entry tồn tại nhưng `ready=false` |

### 14.2. Events không phải nhật ký bất biến

Events có TTL và có thể bị gộp hoặc mất sau một thời gian. Nếu cần phân tích chi tiết:

- Ghi timestamp bắt đầu/kết thúc từng bước.
- Lưu snapshot trạng thái trước/sau.
- Dùng log/metrics cluster đã được cấu hình.
- Đối chiếu kết quả request của client.
- Không chỉ dựa vào một dòng Event đã hết hạn.

## 15. Sổ quan sát: ghi bằng chứng trước và sau từng bài

Tạo một bảng ghi nhận (không nhất thiết sinh file) để rút ra kết luận dựa trên số liệu:

| Mốc | Pod Ready | Endpoint Ready | PDB healthy/desired | Allowed | RestartCount | Node |
|---|---|---|---|---|---|---|
| T0 — Baseline | 3/3 | 3 | 3/2 | 1 | Ghi giá trị đầu | Schedulable |
| T1 — Một Pod NotReady | 2/3 | 2 | 2/2 | 0 | Thường không đổi | Không đổi |
| T2 — Khôi phục | 3/3 | 3 | 3/2 | 1 | Không đổi | Không đổi |
| T3 — Cả ba NotReady | 0/3 | 0 | 0/2 | 0 | Thường không đổi | Không đổi |
| T4 — Khôi phục | 3/3 | 3 | 3/2 | 1 | Không đổi | Không đổi |
| T5 — Liveness restart | Có thể 2/3 rồi 3/3 | Tương ứng | Giảm rồi phục hồi | 0 rồi 1 | Tăng trên Pod mục tiêu | Không đổi |
| T6 — Eviction/Drain | Biến động có kiểm soát | Biến động | Tùy Pod replacement | Tùy thời điểm | Pod mới thường về 0 | Có thể cordon |
| T7 — Hoàn tất | 3/3 | 3 | 3/2 | 1 | Ghi giá trị cuối | Uncordon nếu đã drain |

Các giá trị ở bảng là **kỳ vọng mô hình** cho cluster ổn định, không phải số liệu quan sát thật. Người học cần tự điền kết quả theo timestamps; nếu không khớp, phải giải thích bằng sự kiện, controller delay, selector hoặc điều kiện tài nguyên.

### 15.1. Lệnh theo dõi ngắn, dễ lặp

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n "$NS" get events --sort-by=.lastTimestamp
~~~

Nếu cụm có Prometheus, có thể kết hợp các metric Kubernetes object status, Pod restarts, kube-state-metrics và request success/latency. Tên metric phụ thuộc hệ thống quan sát đang dùng; bài lab không yêu cầu triển khai Prometheus hoặc tạo tải lớn.

## 16. Thực hành điều tra lỗi khi kết quả khác kỳ vọng

### 16.1. Deployment không đạt 3/3 Ready sau apply

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" describe deployment web-demo
kubectl -n "$NS" get events --sort-by=.lastTimestamp
~~~

Đọc lần lượt:

- `ImagePullBackOff`: image/registry/network/secret pull lỗi.
- `Pending`/`FailedScheduling`: thiếu CPU/RAM, node taint, quota hoặc affinity.
- `CrashLoopBackOff`: command NGINX lỗi, port/config hoặc permission.
- `Readiness probe failed`: file không tồn tại, container chưa khởi động xong hoặc lệnh test không chạy.
- `OOMKilled`: giới hạn memory quá thấp hoặc tài nguyên node không đủ.

Đừng chỉnh PDB để sửa lỗi pull image. PDB không có quyền thay image hoặc cấp thêm node capacity.

### 16.2. Readiness fail nhưng EndpointSlice vẫn hiển thị IP

Không phải bug. EndpointSlice có thể giữ entry và chuyển `conditions.ready` sang `false`. Kiểm tra Service routing qua `ready`, không chỉ đếm `addresses` thô.

Nếu `ready=true` vẫn giữ quá lâu, đọc Pod readiness condition, Service selector, EndpointSlice owner/service-name label, log controller và thời gian đồng bộ. Không dùng một ảnh chụp tức thì để kết luận propagation bị lỗi.

### 16.3. PDB còn 0 sau khi ba Pod Ready

Kiểm tra:

~~~bash
kubectl -n "$NS" describe pdb web-demo-pdb
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
kubectl -n "$NS" get deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo,lab=resilience-010
~~~

Khả năng:

- PDB controller chưa cập nhật, xem `observedGeneration` và đợi hội tụ.
- Selector PDB không khớp đúng Pod hoặc khớp nhiều Pod ngoài dự kiến.
- Một Pod Ready ở mức container nhưng Pod condition chưa Ready.
- Eviction đã được chấp nhận và đang chờ Pod kết thúc.
- Replica/controller count hoặc health status khác dự đoán.
- Nhiều PDB chồng lấn selectors có thể khiến eviction gặp vấn đề.

Không tăng `minAvailable` lên 3 rồi kỳ vọng `disruptionsAllowed` tăng; làm vậy thường giảm ngân sách.

### 16.4. PDB cho phép 1 nhưng drain vẫn không xong

PDB cho phép một eviction tại một thời điểm **không đảm bảo Pod thay thế trở nên Ready**. Nếu target node đã cordon và các worker còn lại thiếu capacity, Pod mới có thể Pending; ngân sách tiếp theo không phục hồi, khiến drain chờ.

Kiểm tra scheduler Events, available resources, taints/tolerations, topology constraints và storage. Không dùng `--force` hoặc disable eviction để vượt qua một quyết định PDB hợp lệ.

### 16.5. Drain báo cần --delete-emptydir-data

Nghĩa là có một số Pod được chọn để xử lý sử dụng `emptyDir`, có thể mất dữ liệu khi Pod bị xóa. Trong manifest bài lab `web-demo` không dùng emptyDir; vì vậy phải kiểm tra liệu **có Pod khác** trên node hay không. Nếu có, điều kiện an toàn có thể đã không đạt; dừng, điều tra dữ liệu, không thêm cờ tự động.

### 16.6. Drain báo unmanaged Pod

Pod không có controller có thể không được tự tạo lại sau xóa. Không thêm `--force` khi chưa xác định chủ sở hữu. Có thể là client Pod tạm từ bước kiểm tra Service; xóa client lab có kiểm soát **trước** khi drain, nhưng không được xóa Pod không thuộc lab.

### 16.7. Node bị cordon sau khi người học đóng terminal

`kubectl drain` hoặc `kubectl cordon` có thể thay đổi `spec.unschedulable` của Node. Đóng terminal không tự rollback. Kiểm tra:

~~~bash
kubectl get node "$DRAIN_NODE"
kubectl get node "$DRAIN_NODE" \
  -o jsonpath='{.spec.unschedulable}{"\n"}'
~~~

Khi quyết định hủy lab và node thật sự khỏe, có quyền:

~~~bash
kubectl uncordon "$DRAIN_NODE"
~~~

Không uncordon một node đang bị bảo trì thật hay NotReady. Phải phối hợp với quản trị viên nếu trạng thái ngoài dự kiến.

## 17. Liên hệ với ứng dụng Java thực tế

Trong Java/Spring Boot, việc mô phỏng bằng file `/tmp/ready` chỉ giúp thấy cơ chế của Kubernetes. Ứng dụng thật cần:

- **Readiness:** endpoint trả trạng thái phản ánh ứng dụng đã khởi động và có thể xử lý request, thường qua Spring Boot Actuator `/actuator/health/readiness`.
- **Liveness:** xác định process còn khả năng tự phục hồi; tránh phụ thuộc trực tiếp mọi external service làm JVM restart hàng loạt.
- **Startup probe:** dành đủ thời gian cho warm-up JVM, class loading, cache hoặc migration khi cần.
- **Graceful termination:** khi nhận SIGTERM, ngừng nhận việc mới, hoàn tất request đang xử lý trong `terminationGracePeriodSeconds`.
- **Idempotency:** retry an toàn nếu client mất phản hồi khi Pod bị evict giữa chừng.
- **Durable work:** job/queue/database state quan trọng phải có checkpoint/transaction/ack phù hợp, không chỉ nằm trong RAM hoặc `emptyDir`.

Ví dụ cấu hình Spring Boot minh họa:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Giá trị `25s` chỉ minh họa, phải phù hợp tổng ngân sách shutdown Kubernetes và thời gian request thực. Dùng Actuator và web server có hỗ trợ phiên bản tương ứng.

**PDB `minAvailable: 2` không bảo đảm người dùng không thấy HTTP 503.** Nếu readiness quá lạc quan, router chưa rút connection cũ hoặc client không retry an toàn, lỗi vẫn có thể xảy ra dù PDB đang giữ số replica khỏe.

## 18. Những anti-pattern cần tránh

| Anti-pattern | Vì sao sai | Phương án phù hợp |
|---|---|---|
| “Có 3 Pod Running là Service luôn có 3 endpoint.” | Running khác Ready | Xem Pod conditions và EndpointSlice |
| “Pod NotReady sẽ tự được ReplicaSet thay ngay.” | ReplicaSet thường duy trì số Pod, không thay Pod chỉ vì NotReady | Chẩn đoán readiness/liveness; thiết kế probes đúng |
| “PDB ngăn mọi Pod crash.” | PDB chủ yếu kiểm soát voluntary eviction | HA topology, readiness, retry, durable state |
| “PDB đang 0 thì sửa bằng kubectl delete Pod.” | DELETE trực tiếp bypass bảo vệ PDB | Khôi phục Pod healthy hoặc giải quyết capacity |
| “Để drain nhanh, dùng --disable-eviction.” | Bỏ qua PDB, có thể mất khả dụng | Dùng Eviction API và chờ hội tụ |
| “--ignore-daemonsets sẽ xóa DaemonSet.” | Cờ chỉ bỏ qua chúng trong drain | Quản lý DaemonSet riêng khi node reboot |
| “EndpointSlice còn IP nghĩa là vẫn route traffic.” | Endpoint có thể `ready=false` | Xem conditions, kiểm tra Service traffic |
| “Service có ClusterIP nghĩa là khỏe.” | Không có endpoint Ready vẫn có thể thất bại | Kiểm tra endpoint và request thực |
| “Drain timeout thì node trở về trạng thái cũ.” | Cordon/eviction có thể đã thực hiện một phần | Kiểm tra/khôi phục có chủ đích, uncordon khi an toàn |
| “Uncordon sẽ kéo Pod cũ quay về node.” | Scheduler không tự chuyển ngược Pod khỏe | Không chờ rebalancing tự động |
| “minAvailable=2 luôn cho 1 disruption.” | Khi chỉ 2 Pod healthy, allowed=0 | Tính theo healthy status hiện tại |
| “PDB thay thế Deployment rolling strategy.” | Hai cơ chế điều khiển khác nhau | Thiết kế `maxUnavailable` và PDB riêng |
| “Tăng replicas trên một node là HA.” | Cùng failure domain có thể chết đồng loạt | Topology spread/anti-affinity và đa node |
| “Gây sự cố trên node shared chỉ để học.” | Tác động những Pod không liên quan | Dùng namespace lab hoặc cluster dedicated |

## 19. Checklist hoàn thành và cleanup an toàn

### 19.1. Xác minh trạng thái cuối của workload

~~~bash
kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get service web-demo
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
~~~

Kỳ vọng ba Pod Ready, ba endpoint Ready và PDB có một disruption được phép trong trạng thái ổn định. Nếu có Pod còn NotReady, phục hồi `/tmp/ready` như đã hướng dẫn trước khi dọn dẹp; có thể Pod đang dở quá trình thay thế, cần chờ.

### 19.2. Nếu đã cordon/drain node

Bảo đảm:

- Node không còn ở trạng thái bảo trì chưa kết thúc.
- Node Ready, được phê duyệt nhận workload.
- `spec.unschedulable` được đưa về trạng thái mong muốn, thường là `false` sau uncordon.
- Không có workload ngoài lab bị ảnh hưởng hoặc bị bỏ lại.
- Service và PDB đã hội tụ.

~~~bash
kubectl get nodes -o wide
kubectl get node "$DRAIN_NODE"
~~~

Chỉ nếu đã xác nhận node khỏe và muốn đưa nó trở lại scheduler:

~~~bash
kubectl uncordon "$DRAIN_NODE"
~~~

Nếu có sự cố node thật, hãy dừng và thực hiện quy trình phục hồi node; không cố uncordon chỉ để kết thúc checklist.

### 19.3. Xóa đúng namespace do bài lab tạo

Khi chắc chắn bạn sở hữu namespace và trong đó **chỉ có resource lab**:

~~~bash
kubectl -n "$NS" get all
kubectl -n "$NS" get pdb
kubectl delete namespace "$NS"
~~~

**Cảnh báo:** `kubectl get all` không liệt kê mọi loại resource; dùng nó để nhìn nhanh chứ không làm bằng chứng namespace không chứa dữ liệu/Secret/PVC khác. Trong bài này manifest chỉ tạo Deployment/Service/PDB, không tạo PVC hoặc Secret. Nếu có tài nguyên khác do người khác thêm, không xóa namespace; phối hợp chủ sở hữu.

Xác minh dọn dẹp:

~~~bash
kubectl get namespace "$NS"
~~~

Kỳ vọng `NotFound` sau khi deletion hoàn tất. Nếu namespace kẹt Terminating, đọc lý do/finalizer, không xóa finalizer cưỡng bức khi chưa hiểu tác động.

### 19.4. Lưu kết quả theo tiêu chí

Bạn hoàn thành bài khi có thể giải thích:

- [ ] Tại sao Pod Running nhưng readiness False không được xem là backend Ready.
- [ ] EndpointSlice biểu diễn endpoint NotReady ra sao.
- [ ] Readiness failure và liveness restart khác nhau thế nào.
- [ ] Khi có 3/2/1 Pod healthy, PDB `minAvailable: 2` cho phép bao nhiêu eviction.
- [ ] Eviction API khác DELETE trực tiếp như thế nào.
- [ ] Vì sao `kubectl drain` bị PDB chặn và không thể giải quyết bằng force.
- [ ] Pod thay thế được scheduler đặt ở đâu khi node đã cordon.
- [ ] Vì sao drain có thể để lại DaemonSet, và vì sao cần uncordon.
- [ ] Những bằng chứng nào chứng minh Service thực sự phục vụ trở lại.
- [ ] Những thao tác nào bắt buộc chỉ chạy trong cluster dedicated.

## 20. Câu hỏi tự đánh giá

**Câu 1.** Một Pod có `status.phase=Running` và container liveness pass, nhưng readiness fail. Service có bắt buộc route request mới tới Pod đó không?

**Giải thích:** Không. Pod có thể Running nhưng NotReady. EndpointSlice có thể còn entry với `ready=false`, và Service nên chọn backend Ready theo cơ chế routing tương ứng.

**Câu 2.** Có ba Pod, PDB `minAvailable: 2`. Một Pod NotReady, còn hai Ready. `disruptionsAllowed` nên là bao nhiêu khi trạng thái đã hội tụ?

**Giải thích:** Thường là 0; cần giữ ít nhất hai Pod healthy. Không được evict thêm một Pod healthy qua Eviction API theo budget.

**Câu 3.** Xóa `/tmp/live` khiến kubelet restart container. Tên và UID Pod có nhất thiết thay đổi?

**Giải thích:** Thường không; liveness restart container trong cùng Pod. ReplicaSet tạo Pod mới khi Pod bị xóa/thiếu, không phải cho mọi container restart.

**Câu 4.** Vì sao `kubectl delete pod` có thể làm số Pod healthy giảm dưới PDB, nhưng `kubectl drain` thường bị PDB từ chối?

**Giải thích:** DELETE trực tiếp không dùng Eviction API theo cơ chế bảo vệ của PDB. Drain sử dụng Eviction API mặc định và tôn trọng ngân sách với Pod được chọn.

**Câu 5.** Node đã cordon, Pod mới của Deployment Pending. PDB không cho eviction tiếp. Nên dùng `--disable-eviction` không?

**Giải thích:** Không. Phải xử lý capacity, taints, affinity, topology hoặc storage để Pod mới có thể Ready; không bypass PDB.

**Câu 6.** Sau `kubectl drain node-a --ignore-daemonsets`, CNI Pod do DaemonSet quản lý vẫn chạy trên node-a. Đây có phải drain lỗi?

**Giải thích:** Không nhất thiết. Cờ `--ignore-daemonsets` bỏ qua DaemonSet Pod, không xóa hoặc di chuyển chúng.

**Câu 7.** Một Service còn ClusterIP nhưng mọi backend NotReady. Người dùng có thể bị lỗi không?

**Giải thích:** Có. Service object chỉ là cấu hình, không tạo backend healthy khi Pod không Ready.

**Câu 8.** Người vận hành drain nhầm node shared rồi Ctrl+C khi lệnh timeout. Các Pod và trạng thái scheduling có tự rollback không?

**Giải thích:** Không. Node có thể vẫn SchedulingDisabled, một số Pod đã evict; phải kiểm tra hiện trạng và phục hồi có chủ đích, phối hợp chủ sở hữu.

**Câu 9.** Vì sao PDB không thay thế multi-node topology?

**Giải thích:** PDB không bảo vệ node crash. Nếu cả ba replica cùng node, một node failure có thể làm mất cả ba dù PDB `minAvailable: 2`.

**Câu 10.** Một ứng dụng Java đã có ba endpoint Ready nhưng khi rolling update vẫn xuất hiện lỗi 502 trong vài giây. Cần điều tra gì?

**Giải thích:** Ingress/service mesh connection draining, readiness transition, EndpointSlice propagation, HTTP keep-alive/gRPC, SIGTERM graceful shutdown, client retry và SLI. Endpoint Ready chưa đủ chứng minh không có kết nối cũ bị cắt.

## 21. Tổng kết và quy trình tư duy

Bài diễn tập kết nối các cơ chế thường bị học tách rời:

1. **Readiness/liveness** phản ánh khả năng phục vụ hoặc nhu cầu restart của container.
2. **EndpointSlice** là lớp liên kết Service với các Pod backend và điều kiện sẵn sàng.
3. **Deployment/ReplicaSet** duy trì desired number of Pods, nhưng không luôn thay một Pod chỉ vì NotReady.
4. **PDB** hạn chế một số eviction có chủ đích để bảo vệ mức healthy tối thiểu.
5. **Eviction API** là đường thay Pod có kiểm soát; DELETE trực tiếp không mang cùng bảo đảm.
6. **Cordon/drain/uncordon** là quy trình bảo trì node, ảnh hưởng mọi workload trên node và phải được giới hạn về an toàn.
7. **Khả dụng thật** phải được kiểm chứng bằng endpoint, routing, dữ liệu và hành vi client, không chỉ trạng thái một đối tượng.

Luồng tư duy khi ứng dụng không phục vụ:

~~~text
Client gặp lỗi
    ↓
Service có endpoint Ready không?
    ↓
Pod conditions: Ready/ContainersReady có đúng không?
    ↓
Probe failure, image, config, network, storage, capacity?
    ↓
Deployment desired state có hội tụ không?
    ↓
Nếu đang drain: PDB budget/eviction/node scheduling thế nào?
    ↓
Khôi phục Pod healthy, endpoint và request thành công
    ↓
Đánh giá nguyên nhân, dữ liệu và SLI sau phục hồi
~~~

**Kết luận quan trọng nhất:** Đừng “chữa” một PDB chặn drain bằng cách xóa Pod cưỡng bức, cũng đừng coi một Service tồn tại là dấu hiệu backend còn phục vụ. Hãy đọc đúng trạng thái của từng lớp, chỉ tác động trong phạm vi được phép và xác minh lại khả dụng sau mỗi thay đổi.
