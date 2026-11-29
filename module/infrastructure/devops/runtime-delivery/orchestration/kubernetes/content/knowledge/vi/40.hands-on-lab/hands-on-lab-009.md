# Tạo tải để kiểm chứng HPA cùng giới hạn dung lượng node

Một HorizontalPodAutoscaler (HPA) có thể quyết định tăng số replica từ 1 lên 8, nhưng Kubernetes **không bảo đảm cả 8 Pod sẽ chạy** nếu các node không còn chỗ theo `requests`, nhãn vị trí hoặc giới hạn scheduling. HPA chịu trách nhiệm điều chỉnh **số replica mong muốn** của workload; Deployment tạo Pod theo replica đó; scheduler mới quyết định Pod nào đặt được lên node. Trong bài thực hành này, ta quan sát đủ ba mắt xích thay vì kết luận autoscaling thành công chỉ từ cột `REPLICAS` của HPA.

Bài thuộc chương **Thực hành tổng hợp** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Bài nối kiến thức Pod, Deployment, Service, networking, resource requests/limits, scheduling, RBAC, metrics và autoscaling với nguyên tắc **trạng thái mong muốn**. Người học triển khai một HTTP workload đơn giản, tạo tải có giới hạn, theo dõi CPU HPA, mô phỏng thiếu dung lượng node bằng các Pod đặt `requests.cpu` nhưng gần như không sử dụng CPU, rồi thu bằng chứng để chẩn đoán và khôi phục an toàn.

> **Phạm vi an toàn:** chỉ thực hiện trên cluster **lab riêng** hoặc node pool thử nghiệm đã được cấp phép. Bài có thao tác thay đổi nhãn node, tạo tải HTTP và đặt CPU requests có thể làm Pod khác khó schedule. Không chạy trên node production hoặc cluster dùng chung không có quyền điều phối. Các địa chỉ, tên cluster và chỉ số minh họa không phải kết quả đo thực tế.

## 1. Mục tiêu, kiến trúc và tiêu chí đạt bài

Sau khi hoàn thành, người học phải giải thích được:

1. Vì sao HPA dựa trên **CPU utilization so với `requests.cpu`**, không dựa trực tiếp trên node CPU đang rảnh.
2. Cách đọc số replica `spec.replicas`, `status.readyReplicas`/`availableReplicas`, điều kiện HPA và Pod events thay vì chỉ nhìn `kubectl get hpa`.
3. Vì sao tổng tài nguyên còn trống ở cluster không đồng nghĩa Pod phù hợp được với node đã chọn; scheduler xét **allocatable, tổng requests và constraints**.
4. Cách phân biệt Pod `Pending` do `Insufficient cpu` với `FailedCreate` do `ResourceQuota`, thiếu metrics hoặc HPA đã đạt `maxReplicas`.
5. Cách khôi phục năng lực sau khi bỏ giới hạn giả lập, dừng bộ tạo tải và dọn sạch tài nguyên bài thực hành.

```text
           loadgen (BusyBox, HTTP requests)
                         |
                         v
             Service php-apache:80
                         |
                  Deployment Pod(s)
                         |
                   CPU sử dụng
                         v
           Metrics Server / metrics.k8s.io
                         |
                         v
               HPA autoscaling/v2
                         |
               scale subresource
                         v
          Deployment.spec.replicas tăng
                         |
                         v
             Scheduler chọn worker
                 /            \
           Đủ chỗ           Thiếu CPU requests
             |                     |
       Running/Ready           Pending + Event
             |                 Insufficient cpu
             +----------+----------+
                        |
                  Bằng chứng lab
```

Ở giai đoạn giới hạn dung lượng, các Pod `cpu-reservation` (dùng image `pause`) sẽ chiếm **ngân sách scheduling bằng requests** nhưng gần như không tạo tải CPU thực. Cách này giúp chứng minh scheduler bảo vệ khả năng cấp phát theo requests, không chỉ phản ứng khi CPU utilization đạt 100%.

### Kết quả kỳ vọng theo ba pha

| Pha | Tải HTTP | CPU requests dành chỗ | Kết quả cần quan sát |
| --- | --- | --- | --- |
| A — HPA thông thường | Có | Không | CPU target vượt ngưỡng, HPA nâng desired replicas; nếu đủ tài nguyên, Pod mới trở thành Ready |
| B — HPA dưới giới hạn node | Có | Có, trên worker được chỉ định | HPA vẫn có thể yêu cầu thêm replica nhưng một số Pod `Pending` do không đủ requests CPU trên node hợp lệ |
| C — Phục hồi | Dừng tải, bỏ Pod dành chỗ | Không | Pod từng Pending có thể được schedule; HPA dần hạ replicas theo chính sách ổn định |

Số replica thực tế, độ trễ phản ứng và khả năng tạo Pod `Pending` phụ thuộc **allocatable của worker, requests của hệ thống, tốc độ tải và Metrics Server**. Phải điều chỉnh số Pod dành chỗ theo dữ liệu quan sát, không kỳ vọng một manifest tạo cùng kết quả trên mọi cluster.

## 2. Preflight: môi trường và quyền cần thiết

### 2.1. Điều kiện tối thiểu

- Một cluster Kubernetes lab có **ít nhất một worker node đủ khỏe**, tốt hơn có node riêng cho workload thử nghiệm. Ví dụ có thể là kind/k3d/minikube hoặc cluster test do tổ chức cung cấp; phải kiểm tra thực tế `Ready`, taints và tài nguyên.
- API `autoscaling/v2` được hỗ trợ và **Metrics Server/CPU resource metrics** hoạt động. `kubectl top` phải trả dữ liệu thực cho node/Pod khi workload đã chạy. Trên cluster local, Metrics Server có thể chưa được cài mặc định.
- Được phép tạo namespace, Deployment, Service, ResourceQuota và HPA trong lab; có quyền đọc Events, metrics; quyền thay **nhãn node** chỉ dành cho người quản trị cluster lab.
- Worker có thể pull image `registry.k8s.io/hpa-example`, `registry.k8s.io/pause:3.10` và `busybox:1.36`, hoặc dùng bản mirror tương đương đã được tổ chức phê duyệt. Các image minh họa phải được kiểm tra tính khả dụng/tương thích kiến trúc CPU trong môi trường học.
- Không có chính sách mặc định cấm traffic HTTP nội bộ từ Pod loadgen tới Service. Nếu cluster dùng NetworkPolicy default-deny, cần một ngoại lệ test hẹp do quản trị viên phê duyệt, không tắt chính sách toàn cluster.

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get --raw /apis/autoscaling/v2
kubectl top nodes
kubectl auth can-i create deployments -n default
kubectl auth can-i patch nodes
```

`kubectl auth can-i` chỉ là bước kiểm tra quyền trong context hiện tại; quyền thực sự ở namespace `hpa-capacity-lab` cần xác minh lại sau khi namespace được tạo. Lệnh `kubectl top nodes` lỗi **không chứng minh** cluster thiếu CPU; có thể metrics-server hoặc quyền `metrics.k8s.io` đang lỗi. Không khắc phục bằng cách vô hiệu hóa kiểm tra TLS của kubelet trên một cluster dùng chung. Hãy cấu hình/cài Metrics Server theo tài liệu và chính sách TLS của môi trường lab trước khi tiếp tục.

### 2.2. Chọn một worker làm đích scheduling

Chọn **node worker riêng** đã được cấp cho lab. Trong hướng dẫn, thay `<lab-worker>` bằng tên thật của worker; ký hiệu trong ngoặc nhọn là placeholder, không chạy nguyên văn.

```bash
kubectl get nodes --show-labels
kubectl describe node <lab-worker>
```

Xác nhận `Ready=True`, `SchedulingDisabled` không bật, node không có taint `NoSchedule` mà Pod test không tolerates, không giữ workload quan trọng. Sau khi xác minh chưa có nhãn đích và được quản trị viên cho phép:

```bash
kubectl label node <lab-worker> lab.example.com/hpa-target=true
kubectl get nodes -l lab.example.com/hpa-target=true -o wide
```

Chúng ta sẽ đặt `nodeSelector: lab.example.com/hpa-target: "true"` trên **ứng dụng và Pod dành chỗ**, để bài toán node capacity diễn ra trên cùng một worker. **Phải bảo đảm chỉ có node lab cần thử mang nhãn này.** Nếu có nhiều node cùng nhãn, scheduler có thể phân tán replica và không đạt kết quả thiếu dung lượng mong muốn.

Trên managed node pool hoặc cluster nhiều nhóm sở hữu, không tự thêm nhãn nếu đội vận hành chưa đồng ý. Với lab không có quyền gắn nhãn node, có thể chỉ hoàn thành pha A và phân tích mô phỏng pha B trên giấy; không được chạy Pod tiêu tốn resources bừa bãi để cố tạo lỗi.

### 2.3. Thu số liệu `Allocatable` và requests trước khi thay đổi

```bash
kubectl get node <lab-worker> \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods

kubectl describe node <lab-worker>
kubectl get pods -A --field-selector spec.nodeName=<lab-worker> -o wide
```

Trong `kubectl describe node`, phần **Allocated resources** hiển thị tổng requests/limits của Pod trên node. Scheduler dùng requests và constraints, không dùng `kubectl top` để quyết định đặt một Pod có `requests.cpu: 200m` hay không. `kubectl top` là usage ở thời điểm đo, phục vụ đánh giá tải thực và HPA.

Ghi vào phiếu lab: `Allocatable CPU (m)`, tổng requests CPU từ các Pod đã chạy, memory còn theo requests, số Pod còn được node chấp nhận và taints/labels. Giữ headroom cho DaemonSet và hệ thống; không cố đặt CPU requests bằng đúng 100% allocatable trên node có workload quan trọng.

## 3. Tạo ứng dụng HPA: Namespace, quota, Deployment, Service và HPA

Bộ manifest dưới đây tạo tất cả tài nguyên ở namespace **`hpa-capacity-lab`**. Hãy sao chép đoạn YAML vào file `hpa-base.yaml` **trong môi trường lab cá nhân**, không chỉnh sửa file cấu hình production. `registry.k8s.io/hpa-example` là image demo CPU-bound thường được dùng trong hướng dẫn HPA; đối với production cần tham chiếu bằng digest đã được kiểm tra.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: hpa-capacity-lab
  labels:
    lab.example.com/purpose: hpa-capacity
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
  namespace: hpa-capacity-lab
spec:
  hard:
    pods: "25"
    requests.cpu: "6"
    requests.memory: 4Gi
    limits.cpu: "12"
    limits.memory: 8Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: hpa-capacity-lab
  labels:
    app: php-apache
spec:
  replicas: 1
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      nodeSelector:
        lab.example.com/hpa-target: "true"
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: hpa-capacity-lab
spec:
  selector:
    app: php-apache
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: hpa-capacity-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 1
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 60
```

**Giải thích an toàn:** `ResourceQuota` giới hạn tổng tài nguyên **được khai báo** trong namespace; nó không tạo node mới và không phải cơ chế chính để tạo `Pending` trong bài. Các ngưỡng quota trên đây đủ cao cho tối đa 8 Pod ứng dụng, 1–2 Pod loadgen và một số Pod reservation minh họa; nếu có workload khác hoặc thay số reservation quá cao, quota có thể chặn `CREATE` trước scheduler. Để chứng minh **giới hạn node**, phải xem lỗi `Insufficient cpu` trong `FailedScheduling`, không nhầm với `exceeded quota`.

Áp dụng và xác minh:

```bash
kubectl apply -f hpa-base.yaml
kubectl -n hpa-capacity-lab get deployment,service,hpa,resourcequota
kubectl -n hpa-capacity-lab rollout status deployment/php-apache --timeout=120s
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab top pod
kubectl -n hpa-capacity-lab describe hpa php-apache
```

Trạng thái bắt đầu thường có `Deployment 1/1 Ready`, Pod chạy trên `<lab-worker>` và HPA ở mức `minReplicas: 1`. Nếu HPA hiển thị `<unknown>/50%`, hãy kiểm tra metrics pipeline, đợi có mẫu metric, đọc `describe hpa`; **không bắt đầu pha tạo tải** khi CPU metric của workload chưa khả dụng.

### 3.1. HPA tính toán từ requests như thế nào?

Với Pod mẫu: `requests.cpu: 200m`; HPA đặt CPU utilization target 50%, tức mục tiêu tiêu thụ trung bình **100m CPU trên mỗi Pod** nếu requests đều 200m. Nếu một Pod dùng trung bình 300m CPU, utilization là `300m/200m = 150%`; tỷ lệ so với mục tiêu 50% là `3`.

Mô hình tính cơ bản:

\[
N_{\mathrm{desired}} = \left\lceil N_{\mathrm{current}}\,\frac{U_{\mathrm{current}}}{U_{\mathrm{target}}}\right\rceil
\]

Ví dụ đang có 2 replica, metric trung bình 150% CPU so với requests và target 50%: `ceil(2 × 150/50) = 6` replica mong muốn, nếu không bị chặn bởi `maxReplicas`, chính sách scale và các yếu tố khác. Trong thực tế HPA còn áp dụng tolerance, stabilization, giới hạn tốc độ scale, xử lý Pod chưa ready và thiếu metric, nên cột replica **không nhất thiết** nhảy đúng như phép tính trong một lần quan sát.

**CPU `limits` khác CPU `requests`:** limit 500m giới hạn khả năng sử dụng CPU của container; CPU utilization target 50% được tính trên **request 200m**, không phải trên limit 500m. `requests` phục vụ scheduler, còn việc CPU dùng nhiều hay ít theo thời gian phục vụ HPA. HPA có thể tăng số Pod mong muốn ngay cả khi scheduler không còn node để đặt chúng.

## 4. Pha A — Tạo tải có giới hạn, quan sát HPA khi còn dung lượng

### 4.1. Triển khai load generator

Tạo file `hpa-loadgen.yaml` trong máy lab với Deployment ban đầu **0 replica**. Image BusyBox gọi HTTP tới Service nội bộ trong vòng lặp; không gọi endpoint ngoài Internet hoặc domain production.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: loadgen
  namespace: hpa-capacity-lab
spec:
  replicas: 0
  selector:
    matchLabels:
      app: loadgen
  template:
    metadata:
      labels:
        app: loadgen
    spec:
      containers:
        - name: loadgen
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                wget -q -O /dev/null http://php-apache.hpa-capacity-lab.svc.cluster.local/ || true
                sleep 0.05
              done
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 64Mi
```

`sleep 0.05` là mức giảm tần suất thử nghiệm; hiệu năng thực tế tùy BusyBox image, networking và HTTP server. Nếu image không hỗ trợ lệnh hoặc HTTPS/auth đang bật, phải dùng bộ tạo tải tương thích được phê duyệt. CPU limit của loadgen giới hạn tải mà **Pod tạo tải có thể tiêu thụ**, không bảo đảm tổng số request gửi đến ứng dụng ở mức nào; theo dõi hệ thống liên tục và dừng ngay khi xuất hiện triệu chứng bất thường ngoài phạm vi lab.

```bash
kubectl apply -f hpa-loadgen.yaml
kubectl -n hpa-capacity-lab get deployment loadgen

# Khởi động một load generator; KHÔNG scale workload php-apache bằng tay.
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=1
kubectl -n hpa-capacity-lab get pods -l app=loadgen -o wide
```

Nếu tải chưa đủ vượt ngưỡng HPA, có thể tăng **loadgen** lên 2 replica trong cluster lab được kiểm soát, đồng thời đo CPU/latency để bảo đảm không gây quá tải không mong muốn. Không tăng vô hạn số Pod tải hoặc giảm vòng `sleep` về 0 trên cluster dùng chung.

### 4.2. Quan sát đồng thời bốn lớp

Nên mở các terminal quan sát riêng hoặc chạy lại các lệnh theo từng mốc UTC:

```bash
# 1. HPA: current/target metric, desired/current replicas và conditions.
kubectl -n hpa-capacity-lab get hpa php-apache -w
kubectl -n hpa-capacity-lab describe hpa php-apache

# 2. Deployment: desired/updated/ready/available.
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab get replicasets -l app=php-apache

# 3. Pod: số Pod thực sự chạy và node được chọn.
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab top pod

# 4. Node: usage và requests đã cấp phát.
kubectl top node <lab-worker>
kubectl describe node <lab-worker>
```

**Dữ liệu nên ghi:** thời điểm UTC; HPA `currentMetrics`/`desiredReplicas`; Deployment `spec.replicas`/`readyReplicas`/`availableReplicas`; số Pod `Running`, `Pending`; CPU usage từng Pod; tổng CPU requests trong phần `Allocated resources` của node. Sau một khoảng các vòng HPA và Metrics Server cập nhật, ta kỳ vọng desired replicas tăng lên nếu CPU utilization vượt ngưỡng, và các Pod được tạo trở nên Ready **khi còn đủ capacity**.

Một điều kiện quan trọng: `kubectl get hpa` hiển thị 5 replica **không có nghĩa** đủ 5 Pod `Ready`. Cần xem Deployment, Pod conditions và EndpointSlice:

```bash
kubectl -n hpa-capacity-lab get endpointslice \
  -l kubernetes.io/service-name=php-apache
kubectl -n hpa-capacity-lab describe deployment php-apache
```

### 4.3. Dừng tải để tạo baseline cho pha B

```bash
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=0
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab describe hpa php-apache
```

Sau khi dừng tải, HPA thường giảm replica **theo chính sách scale-down và thời gian ổn định**, không về 1 ngay tức thì. Bài dùng `stabilizationWindowSeconds: 60` để giảm thời gian chờ trong lab, nhưng vẫn phụ thuộc metrics/timing. Chỉ chuyển sang pha B khi số Pod ứng dụng đã trở về một mức baseline ổn định và có headroom để Pod reservation được schedule. **Không dùng `kubectl scale deployment/php-apache` để ép về 1** khi HPA đang quản lý replicas, vì HPA có thể ghi đè và kết quả đo khó diễn giải.

## 5. Pha B — Giới hạn capacity node bằng CPU requests, không đốt CPU thật

### 5.1. Hiểu bài toán trước khi tạo Pod reservation

Giả sử worker lab có `Allocatable CPU = 2000m`. Các Pod hệ thống/DaemonSet và workload nền đang request tổng `200m`. Một replica ứng dụng request `200m`. Nếu tạo 4 Pod reservation, mỗi Pod request `250m`, tổng requests dành chỗ là `1000m`:

| Thành phần | CPU requests trên worker |
| --- | ---: |
| Allocatable | 2000m |
| Hệ thống/workload nền (giả định) | 200m |
| 4 Pod reservation × 250m | 1000m |
| CPU request còn dành cho php-apache | 800m |
| Số replica php-apache tối đa theo riêng CPU, mỗi Pod 200m | 4 |

Nếu HPA mong muốn 8 replicas, tối đa **4 replica có thể khớp ngân sách CPU** trong ví dụ đơn giản này; những replica còn lại có thể thành `Pending`, dù Pod reservation thực tế gần như không dùng CPU. Số chính xác còn phụ thuộc các Pod khác (kể cả loadgen nếu nằm trên node), memory, giới hạn số Pod, taints/affinity và thứ tự scheduler xử lý. Đây là phép tính **sức chứa theo requests**, không phải dự báo HPA nhất định sẽ đạt 8.

Với một worker đích, số replica có thể xếp theo CPU có cận trên:

\[
N_{\mathrm{fit,cpu}} \leq \left\lfloor \frac{A_{\mathrm{cpu}} - R_{\mathrm{other}} - R_{\mathrm{reserve}}}{R_{\mathrm{app}}} \right\rfloor
\]

Trong đó `A_cpu` là CPU allocatable trên **node được chọn**, `R_other` bao gồm tất cả Pod requests khác trên node, `R_reserve` là tổng requests Pod reservation, và `R_app=200m`. Khi cần đặt Pod thực sự còn phải thỏa **từng node** và các ràng buộc khác; tổng CPU chưa đủ để kết luận nếu scheduler có anti-affinity, topology hoặc volume constraint.

### 5.2. Tạo CPU reservation có thể dừng dễ dàng

Tạo file `hpa-reservation.yaml` trong máy lab:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cpu-reservation
  namespace: hpa-capacity-lab
spec:
  replicas: 4
  selector:
    matchLabels:
      app: cpu-reservation
  template:
    metadata:
      labels:
        app: cpu-reservation
    spec:
      nodeSelector:
        lab.example.com/hpa-target: "true"
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: 250m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 64Mi
```

Image `pause` chủ yếu đứng chờ, không tạo workload CPU đáng kể; tuy nhiên mỗi Pod đặt `requests.cpu=250m`, vì vậy scheduler phải cấp phát **250m CPU theo ngân sách requests** cho nó. Đừng nhầm `limit.cpu` ở đây với lượng CPU thực mà process sẽ tiêu thụ.

```bash
kubectl apply -f hpa-reservation.yaml
kubectl -n hpa-capacity-lab get deployment cpu-reservation
kubectl -n hpa-capacity-lab get pods -l app=cpu-reservation -o wide
kubectl describe node <lab-worker>
```

**Checkpoint bắt buộc:** các Pod reservation dự định dùng trong phép đo phải được schedule và `Ready`. Nếu chính reservation đã `Pending`, hãy giảm số replicas bằng `kubectl scale deployment/cpu-reservation --replicas=...`, không cố thêm cho đến khi node hết khả năng phục vụ. Nếu worker lớn hơn ví dụ và HPA vẫn có nhiều headroom, có thể tăng reservation **từng bước nhỏ**, nhưng phải giữ ít nhất một Pod ứng dụng khỏe, không vượt quota và không ảnh hưởng các Pod hệ thống. Nếu worker nhỏ hơn ví dụ, giảm reservation tương ứng. Ghi lại số replica reservation cuối cùng và CPU requests thực trên node.

### 5.3. Bật tải lại và quan sát triệu chứng thiếu node capacity

```bash
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=1

kubectl -n hpa-capacity-lab get hpa php-apache -w
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab get events --sort-by=.lastTimestamp
```

Nếu metrics hợp lệ và ứng dụng thực sự chịu đủ tải, HPA tiếp tục tăng desired replicas. Khi tổng requests của Pod trên worker đã chạm trần theo scheduler, Pod ứng dụng mới có thể vẫn ở pha `Pending` với `PodScheduled=False`. Chọn **Pod Pending** rồi xem sự kiện:

```bash
kubectl -n hpa-capacity-lab describe pod <pending-php-apache-pod>
kubectl -n hpa-capacity-lab describe deployment php-apache
kubectl -n hpa-capacity-lab describe hpa php-apache
kubectl describe node <lab-worker>
```

Ví dụ dấu hiệu mong đợi trong Pod Events (đây là **chuỗi minh họa**, nội dung thật phụ thuộc scheduler):

```text
Warning  FailedScheduling  ...  0/2 nodes are available:
1 Insufficient cpu, 1 node(s) didn't match Pod's node affinity/selector.
preemption: ... preemption is not helpful for scheduling.
```

`0/2 nodes` chỉ ví dụ cluster có hai node; nếu chỉ một worker hoặc nhiều node, sự kiện sẽ khác. Node khác không có label lab **không phải node hợp lệ** cho `php-apache`; chính worker lab có thể thiếu CPU requests. Chỉ kết luận thí nghiệm đã chứng minh **node capacity limit** khi thấy và giải thích được `FailedScheduling`/`Insufficient cpu` trên node hợp lệ; không kết luận chỉ từ việc `READY` nhỏ hơn desired.

### 5.4. Phân biệt ba con số replica

| Chỉ số | Ý nghĩa | Diễn giải khi node hết chỗ |
| --- | --- | --- |
| HPA `status.desiredReplicas` | Số replica HPA muốn scale target tới theo metric/chính sách | Có thể cao (ví dụ 8) dù node chưa cấp phát đủ |
| Deployment `spec.replicas` | Số replica Deployment được yêu cầu duy trì | Thường theo HPA nếu HPA cập nhật thành công scale subresource |
| Deployment `status.readyReplicas`/`availableReplicas` | Số Pod thực sự ready/available theo controller | Có thể thấp hơn desired vì Pod Pending, chưa ready hoặc lỗi image/volume |

HPA **không trực tiếp chọn node**, và khi scheduler thiếu chỗ, HPA không tự hạ replicas về số node đang chạy được. Nó có thể tiếp tục yêu cầu tăng dựa trên metric quan sát của các Pod đủ điều kiện và giới hạn `maxReplicas`; missing metrics/Pod chưa ready có thể làm HPA điều chỉnh độ mạnh của quyết định. Đọc `kubectl describe hpa`, Deployment conditions và events để kết luận.

> **Lưu ý về Cluster Autoscaler:** trong môi trường có node autoscaler, các Pod `Pending` có thể kích hoạt scale-up nếu node pool hỗ trợ và giới hạn cho phép. Để giữ hiện tượng quan sát được, bài dùng `nodeSelector` chỉ khớp worker lab đã gắn nhãn. Node mới không mang nhãn phù hợp sẽ không giải quyết Pod Pending, nhưng một node pool có template cùng nhãn vẫn có thể được autoscaler mở rộng. Nếu autoscaler đang chạy, hãy ghi nhận tác động của nó và dùng môi trường lab cố định; không vô hiệu hóa autoscaler của cluster dùng chung.

## 6. Pha C — Giải phóng requests và chứng minh Pod Pending hồi phục

Giữ tải trong một khoảng quan sát ngắn có kiểm soát để thấy tác động khi giải phóng chỗ; không cần làm node CPU thực đạt 100%. Trước khi xóa namespace, cho Pod đang Pending cơ hội được schedule lại:

```bash
# Giải phóng phần requests CPU giả lập.
kubectl -n hpa-capacity-lab scale deployment/cpu-reservation --replicas=0

# Quan sát Pod Pending chuyển sang Scheduled/Running/Ready nếu đủ capacity.
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab get events --sort-by=.lastTimestamp
kubectl describe node <lab-worker>

# Dừng nguồn tải khi đã có đủ bằng chứng.
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=0
kubectl -n hpa-capacity-lab describe hpa php-apache
```

Khi reservation bị xóa và scheduler thấy headroom, các Pod đang Pending có thể được gán node, bắt đầu kéo image và đạt readiness. Nếu vẫn Pending, kiểm tra events mới và những ràng buộc khác (taints, memory, Pod density, image pull). Khi loadgen về 0, HPA cuối cùng có xu hướng hạ replicas nhưng theo **scale-down stabilization** và thời gian metric cập nhật, không tức thì về 1.

**Bằng chứng phục hồi:** số `Pending` giảm, `readyReplicas`/`availableReplicas` tiến tới số mong muốn đang hiện hành, EndpointSlice có endpoint ready, CPU utilization giảm khi dừng tải, lỗi `FailedScheduling` không còn xuất hiện cho các Pod mới. Events cũ có thể còn trong lịch sử; không yêu cầu danh sách Events trống tuyệt đối.

## 7. Bộ kiểm tra lỗi thường gặp trong lab

| Hiện tượng | Nguồn chứng cứ | Cách xử lý an toàn |
| --- | --- | --- |
| HPA hiện `<unknown>/50%` | `describe hpa`, `kubectl top pod`, Metrics Server/metrics API | Sửa đường metric/permission, chờ mẫu metric; không suy ra HPA thất bại vì node thiếu CPU |
| HPA không tăng replica | CPU utilization chưa vượt target, metrics thiếu, HPA conditions, maxReplicas | Kiểm tra loadgen HTTP/Service, container CPU requests, CPU metrics và scale behavior |
| `ImagePullBackOff` | Pod events, registry access, image/architecture | Kiểm tra image mirror/quyền pull; không nhầm lỗi tải image với thiếu CPU |
| Pod `Pending` do `Insufficient cpu` | Pod `FailedScheduling`, node allocated requests | Giảm reservation hoặc bổ sung node hợp lệ; không chỉ tăng CPU limits của ứng dụng |
| Pod `Pending` do selector/taint | Events `didn't match Pod's node affinity/selector`, untolerated taint | Xác minh label test, taint, Node Ready; không bỏ policy bảo vệ node khác |
| ReplicaSet `FailedCreate` do `exceeded quota` | `describe replicaset`, ResourceQuota usage/hard | Phân biệt **admission** với **scheduler**; thu hẹp lab hoặc điều chỉnh quota test có kiểm soát |
| HPA đạt `maxReplicas=8`, vẫn CPU cao | HPA conditions, saturation và response time | Đây là giới hạn cấu hình scale; xem capacity/downstream, không mặc định thêm replica sẽ cải thiện |
| HPA muốn nhiều Pod, nhưng Ready ít | Deployment/Pod events, readiness, CPU/memory/node | Xác minh Pending vs startup/image errors; HPA desired khác khả dụng thực |
| Loadgen không gọi được Service | Pod logs, DNS, Service/EndpointSlice, NetworkPolicy | Kiểm tra đúng DNS namespace, selector và policy; không dùng URL production để thử |
| Sau dừng tải, HPA giảm chậm | HPA behavior, metric windows, stabilization | Quan sát đủ chu kỳ, không điều chỉnh scale thủ công đối nghịch HPA |

### 7.1. Phân biệt `Pending` với quota bị chặn trước khi có Pod

Nếu thiếu node CPU, API server **đã tạo Pod**, nhưng scheduler không gán được node; Pod xuất hiện với `status.phase: Pending` và event `FailedScheduling`. Nếu ResourceQuota không cho phép tạo Pod, có thể **không có Pod tương ứng** vì ReplicaSet controller nhận `FailedCreate`/`exceeded quota` ở bước admission. Kiểm tra:

```bash
kubectl -n hpa-capacity-lab get resourcequota lab-budget -o yaml
kubectl -n hpa-capacity-lab get replicaset -l app=php-apache
kubectl -n hpa-capacity-lab describe deployment php-apache
kubectl -n hpa-capacity-lab get events --sort-by=.lastTimestamp
```

Tăng `ResourceQuota` không tạo năng lực node mới. Ngược lại, thêm node không tự nâng quota namespace. Với HPA trên resource CPU, nếu Pod ứng dụng không khai báo CPU requests phù hợp, CPU utilization metric có thể không tính được và HPA không scale đúng; chỉ đặt CPU limit không thay thế request.

### 7.2. Phân biệt thiếu node với CPU throttling của container

Khi scheduler báo `Insufficient cpu`, nó so **requests** với allocatable và requests của các Pod khác. Pod `pause` chiếm requests mà thực tế tiêu thụ gần như bằng 0; vì vậy `kubectl top node` có thể thấy CPU còn thấp. Còn CPU throttling xảy ra khi một container **đang chạy** bị giới hạn bởi CPU quota/limit, thường được phát hiện qua metric cgroup/Prometheus chứ không qua `FailedScheduling`.

Hai vấn đề có thể xảy ra đồng thời nhưng nguyên nhân và cách xử lý khác nhau:

- `Insufficient cpu`: tăng số worker phù hợp, giải phóng requests hoặc xem lại profile requests đã được chứng minh bằng dữ liệu.
- CPU throttling: điều tra CPU limits, burst workload, node contention, performance và downstream; có thể cần tuning/scale có kiểm soát.

Không hạ `requests.cpu` xuống mức quá thấp chỉ để scheduler chấp nhận Pod, vì điều đó làm sai lệch ngân sách vận hành và tăng nguy cơ quá tải khi lưu lượng thực tăng.

## 8. Ghi chép bằng chứng và cách chấm lab

Để một người khác có thể tái hiện thí nghiệm, không chỉ gửi ảnh chụp `kubectl get hpa`. Tạo bảng kết quả, ghi **mốc UTC** và nguồn từng con số; có thể kèm output đã lọc các lệnh quan sát. Không sao chép kubeconfig/token hoặc thông tin nhạy cảm từ `describe node`/events vào tài liệu công khai.

| Trường bằng chứng | Pha A | Pha B | Pha C |
| --- | --- | --- | --- |
| Context/namespace, tên worker và CPU allocatable | … | … | … |
| Tổng CPU requests đang allocated trên worker | … | … | … |
| Số Pod reservation Ready | 0 | … | 0 |
| Số Pod loadgen đang chạy | … | … | 0 |
| HPA metric current / target | … | … | … |
| HPA desired replicas | … | … | … |
| Deployment spec / ready / available replicas | … | … | … |
| Số Pod Pending và lỗi Events liên quan | … | … | … |
| Pod placement và EndpointSlice ready | … | … | … |
| Kết luận và điều kiện còn thiếu | … | … | … |

### Các mốc chấp nhận

1. **Preflight đạt:** cluster là lab, node đích đúng nhãn, có CPU metrics và quota không vô tình chặn tạo Pod.
2. **Pha A đạt:** chứng minh HPA thay desired replica theo CPU metric, Pod mới được Deployment/scheduler xử lý; có số liệu `readyReplicas` và endpoint.
3. **Pha B đạt:** chứng minh trên một worker có giới hạn allocatable và requests khiến ít nhất một Pod ứng dụng không schedule được, kèm `FailedScheduling` hoặc trình bày rõ vì sao môi trường không thể tạo trạng thái đó an toàn.
4. **Pha C đạt:** giải phóng reservation và quan sát năng lực schedule/ready hồi phục; dừng tải và xác nhận HPA dần scale down.
5. **Cleanup đạt:** tài nguyên namespace lab được xóa, nhãn node được khôi phục đúng trạng thái ban đầu; workload ngoài lab không bị thay đổi.

### Bài tập tính tay

**Bài 1.** Worker có allocatable 2500m CPU. Pod hệ thống và loadgen trên node request tổng 350m. Có 5 Pod reservation × 300m, mỗi replica ứng dụng request 200m. Theo riêng ngân sách CPU, tối đa bao nhiêu replica ứng dụng có thể được xếp? Nếu HPA desired 7, có nhất thiết đủ 7 Pod Ready không?

**Gợi ý:** còn `2500 - 350 - 1500 = 650m`, tối đa `floor(650/200)=3` replica theo CPU. Các điều kiện memory, topology, image readiness và quota có thể làm số thực tế nhỏ hơn.

**Bài 2.** HPA đang quản lý 3 Pod, CPU utilization trung bình 120% so với requests, target 60% và `maxReplicas=8`. Bỏ qua tolerance/stabilization/thiếu metrics, phép tính cơ bản cho số replica mong muốn là bao nhiêu? Tại sao Deployment vẫn có thể chỉ `readyReplicas=4`?

**Gợi ý:** `ceil(3 × 120/60)=6`; 6 là desired, không phải số Pod chắc chắn schedule/ready.

**Bài 3.** `kubectl get hpa` báo 8 replicas, không có Pod Pending nhưng `Deployment.status.availableReplicas=5`. Hãy liệt kê các nguyên nhân cần kiểm tra **ngoài** node CPU, ví dụ image, readiness, startup time, volume, networking và lỗi ứng dụng.

**Bài 4.** ReplicaSet báo `exceeded quota: requests.cpu`, trong khi `kubectl top nodes` cho thấy nhiều CPU nhàn rỗi. Đây là loại giới hạn nào, vì sao tăng node có thể không sửa được, và cần thu bằng chứng từ đâu?

**Bài 5.** Tại sao Pod `pause` với request 250m vẫn ảnh hưởng tới scheduler dù `kubectl top` thấy chỉ dùng vài millicore? Trình bày sự khác nhau giữa CPU `requests`, CPU `limits`, CPU utilization và HPA CPU target.

## 9. Dọn lab và trả trạng thái cluster

Sau khi ghi đủ bằng chứng, dừng bộ tạo tải và reservation trước, rồi xóa namespace lab. Xác nhận tên namespace **đúng là `hpa-capacity-lab`** và không có tài nguyên của nhóm khác ở đó.

```bash
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=0
kubectl -n hpa-capacity-lab scale deployment/cpu-reservation --replicas=0
kubectl -n hpa-capacity-lab get all

# Chỉ xóa namespace chuyên dụng đã tạo cho bài này.
kubectl delete namespace hpa-capacity-lab
```

Khi namespace đã xóa và các Pod lab không còn, nếu **chính bài lab đã tạo nhãn** trên node và trước đó node chưa mang nhãn đó, gỡ lại nhãn:

```bash
kubectl label node <lab-worker> lab.example.com/hpa-target-
kubectl get nodes -l lab.example.com/hpa-target=true
kubectl describe node <lab-worker>
```

Không gỡ nhãn nếu nó đã tồn tại trước bài lab hoặc thuộc cấu hình node pool do controller hạ tầng quản lý; phải trả trạng thái ban đầu đúng theo dữ liệu preflight. Nếu namespace mắc kẹt ở `Terminating`, điều tra finalizer/resource thực tế; không ép xóa finalizer hoặc xóa resource cấp cluster không liên quan để hoàn thành bài.

## 10. Câu hỏi tổng kết và tài liệu tham chiếu

1. HPA có thể nâng `Deployment.spec.replicas` nhưng Pod vẫn `Pending` không? Hãy giải thích quyền hạn của HPA, Deployment controller và scheduler.
2. Khi đọc `kubectl describe hpa` thấy `AbleToScale=True` nhưng Deployment không đủ Ready replicas, cần kiểm tra những thành phần nào và vì sao không kết luận HPA đã đảm bảo capacity?
3. Đặt CPU requests của mọi Pod xuống thấp để tránh `FailedScheduling` có thể gây rủi ro nào đối với tính sẵn sàng khi tải tăng thật?
4. Trong thí nghiệm này, đâu là bằng chứng cho `ResourceQuota` admission failure, đâu là bằng chứng cho node scheduling failure, và đâu là bằng chứng cho metrics failure?
5. Nếu autoscaler tự thêm node trong lúc thử, làm thế nào giải thích kết quả và điều chỉnh môi trường lab mà không gây rủi ro cho cluster dùng chung?
6. Khi dừng tải mà HPA chưa giảm replica, cần xem những yếu tố nào về metrics và `scaleDown.stabilizationWindowSeconds` trước khi can thiệp?

### Tài liệu tham khảo

- [Kubernetes: Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — cơ chế, công thức, độ trễ và chính sách HPA.
- [Kubernetes: HPA Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — ví dụ `php-apache` và tải CPU.
- [Kubernetes: Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests/limits và scheduling.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — giới hạn admission ở namespace.
- [Kubernetes: Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — cách Pod được xếp lên node.
- [Kubernetes: Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — node selectors, affinity và taints liên quan.

**Kết luận:** HPA là vòng điều khiển **số replica mong muốn theo tín hiệu tải**, không phải bộ tạo CPU hoặc node mới. Một hệ thống autoscaling an toàn cần đồng thời có metric chính xác, requests hợp lý, quota phù hợp, node có khả năng schedule, readiness đáng tin và khả năng quan sát toàn đường đi request. Bài lab hoàn tất khi người học trình bày được **HPA muốn bao nhiêu Pod, Deployment tạo ra sao, scheduler đặt được bao nhiêu và vì sao**, rồi chủ động dừng tải và trả cluster về trạng thái trước thử nghiệm.
