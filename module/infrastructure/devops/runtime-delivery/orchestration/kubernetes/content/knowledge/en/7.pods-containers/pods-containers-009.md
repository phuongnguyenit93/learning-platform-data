# Sidecar theo mẫu nhiều container và sidecar có cơ chế vòng đời riêng của Kubernetes

## Mục tiêu học tập

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và **vận hành an toàn**. Ở chương **Pod và container**, bài này làm rõ cách triển khai một thành phần phụ trợ chạy cùng ứng dụng và, đặc biệt, sự khác nhau giữa hai kiểu sidecar trong Kubernetes.

Sau bài học, bạn có thể:

1. Giải thích sidecar là **một vai trò kiến trúc**, trong khi Kubernetes có nhiều cách biểu diễn vai trò đó trong Pod.
2. Phân biệt sidecar truyền thống khai báo trong `spec.containers` với **native sidecar** khai báo trong `spec.initContainers` và có `restartPolicy: Always`.
3. Dự đoán thứ tự khởi động, readiness, hành vi restart, thứ tự kết thúc và tác động của hai cách triển khai đối với **Job**.
4. Viết manifest Pod/Deployment/Job gồm nhiều container có dùng chung volume, phân bổ tài nguyên và probe phù hợp.
5. Dùng `kubectl` để đọc trạng thái từng container, kiểm tra log, sự kiện và chẩn đoán Pod chờ khởi tạo hoặc Job không hoàn thành.

> **Bối cảnh phiên bản:** Cơ chế **sidecar containers** dạng init container có `restartPolicy: Always` trở thành tính năng ổn định từ Kubernetes **v1.33**. Khi làm việc với cluster cũ hoặc một bản phân phối có chính sách tính năng riêng, cần xác nhận phiên bản **API server và kubelet** thực sự hỗ trợ trước khi áp manifest. Các ví dụ dùng cluster lab có quyền tạo Pod, Deployment, Job và namespace.

## 1. Từ Pod nhiều container đến sidecar

**Pod** là đơn vị triển khai nhỏ nhất thường được scheduler gán lên một node. Một Pod có thể chứa nhiều container phối hợp để phục vụ **cùng một đơn vị ứng dụng**. Các container trong Pod:

- Được gán vào **cùng một node**, chia sẻ vòng đời của Pod và thường có cùng địa chỉ IP cùng không gian cổng mạng. Chúng có thể giao tiếp qua `localhost`; không thể cùng lắng nghe trên một địa chỉ/cổng trùng nhau theo cách thông thường.
- Có thể dùng chung dữ liệu qua `volumeMounts` trỏ tới cùng một volume được khai báo trong `spec.volumes`.
- Có **image, command/args, biến môi trường, probes, resources, securityContext, trạng thái và log riêng**.
- Không tự động chia sẻ filesystem riêng của image; để trao đổi file cần mount volume chung hoặc dùng cơ chế khác được thiết kế có chủ đích.
- Không mặc định chia sẻ *process namespace*: khả năng nhìn thấy PID giữa các container phụ thuộc cấu hình, ví dụ `shareProcessNamespace`, và chính sách bảo mật.

### 1.1. Sidecar là vai trò, không nhất thiết là loại tài nguyên riêng

Một **sidecar** là container phụ trợ chạy cạnh container ứng dụng chính trong cùng Pod. Nó không trực tiếp cung cấp chức năng nghiệp vụ chính, nhưng bổ sung một trách nhiệm như:

- Đọc log ứng dụng từ volume rồi chuyển tới nơi thu thập log.
- Làm proxy mạng, mTLS, traffic routing hoặc observability khi mô hình vận hành thực sự cần.
- Cập nhật file cấu hình/chứng chỉ trong volume dùng chung từ nguồn được phép.
- Xuất metrics, chuyển đổi protocol hoặc cung cấp tác vụ hỗ trợ có vòng đời gắn với ứng dụng.

Ví dụ sơ đồ logic:

```mermaid
flowchart LR
    subgraph Pod["Một Pod, một node"]
        App["Container ứng dụng"]
        Side["Sidecar: log/proxy/metrics"]
        Vol[("Volume dùng chung")]
        App <-->|"localhost, nếu có endpoint mạng"| Side
        App <-->|"đọc/ghi"| Vol
        Side <-->|"đọc/ghi"| Vol
    end
    Side --> Sink["Đích log/metrics hoặc upstream"]
```

Việc dùng chung Pod giúp ứng dụng và helper **được đặt cạnh nhau**, nhưng cũng tạo ra liên kết chặt: một sự cố tài nguyên hoặc cấu hình của helper có thể ảnh hưởng readiness, tài nguyên hay khả năng khởi tạo Pod.

### 1.2. Không nhầm sidecar với init container thông thường

Một **init container thông thường** trong `spec.initContainers` thường chạy **đến khi hoàn thành thành công**, rồi kubelet mới cho phép chuyển sang init container tiếp theo hoặc các app container. Nó phù hợp với tác vụ một lần như tạo file cấu hình ban đầu, chờ một dependency theo tiêu chí hợp lý hoặc thực hiện bước chuẩn bị ngắn.

Sidecar có đặc tính khác: nó **tiếp tục chạy** đồng thời với ứng dụng. Trước khi có cơ chế native sidecar, cách phổ biến là khai báo helper như một container thông thường bên cạnh ứng dụng trong `spec.containers`. Cơ chế native sidecar bổ sung cách diễn đạt rõ thứ tự khởi động và kết thúc của helper.

## 2. Hai cách biểu diễn sidecar trong Pod

| Tiêu chí | Sidecar truyền thống (mẫu nhiều container) | Native sidecar (vòng đời chuyên biệt) |
| --- | --- | --- |
| Khai báo ở đâu? | `spec.containers[]`, cùng mảng với app container | `spec.initContainers[]`, với **`restartPolicy: Always`** trên container đó |
| Là container dài hạn? | Có, nếu command của nó tiếp tục chạy | Có, theo ngữ nghĩa restartable init container |
| Điều kiện trước khi app bắt đầu | Không có thứ tự khởi động bắt buộc chỉ vì thứ tự trong `containers` | Sidecar phải được đánh dấu **started** trước khi kubelet tiến tới các init container tiếp theo hoặc app |
| Chờ sidecar “sẵn sàng phục vụ”? | Phải thiết kế readiness/gating cho phù hợp | **`startupProbe`** có thể dùng làm điều kiện sidecar được xem là started; readiness probe đánh giá sẵn sàng của Pod |
| Restart | Theo cơ chế container thường và `Pod.spec.restartPolicy` | Container native sidecar được restart theo `Always` của chính nó, kể cả Pod đặt `restartPolicy: Never`/`OnFailure` |
| Thứ tự dừng | Không có bảo đảm “helper luôn dừng sau app” chỉ vì nó ở cuối mảng `containers` | Khi Pod kết thúc, kubelet cố gắng dừng các app container trước, rồi dừng native sidecar theo thứ tự ngược trong `initContainers` |
| Job chạy task ngắn | Helper chạy mãi trong `containers` thường làm Pod chưa hoàn thành | Job có thể hoàn thành khi các app container hoàn thành; sidecar không buộc phải tự kết thúc |
| Status ở đâu? | `status.containerStatuses` | `status.initContainerStatuses` |
| Tính tương thích | Mô hình Pod nhiều container có từ lâu | Cần cluster hỗ trợ cơ chế sidecar containers mới |

**Điểm quyết định:** Kubernetes không có một trường độc lập tên `spec.sidecars`. Native sidecar được khai báo dưới `initContainers`, nhưng **không** mang ngữ nghĩa “chạy xong rồi thoát” của init container thông thường; `restartPolicy: Always` là dấu hiệu phân biệt.

## 3. Vòng đời khi sử dụng native sidecar

### 3.1. Khởi động: init tuần tự, sidecar có thể tiếp tục chạy

Kubelet xử lý `initContainers` theo thứ tự khai báo. Với init container thông thường, phải hoàn thành thành công mới đi tiếp. Với native sidecar:

1. Kubelet khởi chạy container phụ trợ ở vị trí tương ứng trong `initContainers`.
2. Khi sidecar được ghi nhận **started**, kubelet có thể chạy init container tiếp theo hoặc bắt đầu các app container; sidecar **vẫn hoạt động song song**.
3. Nếu sidecar có `startupProbe`, probe phải thành công để nó được xem là started. Nếu không có startup probe, điều kiện started được xác định khi tiến trình container chạy theo cơ chế kubelet.
4. Nếu sidecar bị lỗi trong quá trình Pod đang hoạt động, kubelet tiếp tục áp dụng hành vi **Always restart** của sidecar.

Ví dụ thứ tự:

```yaml
spec:
  initContainers:
    - name: prepare-once
      image: busybox:1.36
      command: ["sh", "-c", "echo prepare && exit 0"]
    - name: proxy-sidecar
      image: busybox:1.36
      restartPolicy: Always
      command: ["sh", "-c", "echo sidecar-started; exec sleep 3600"]
    - name: verify-after-proxy
      image: busybox:1.36
      command: ["sh", "-c", "echo verification && exit 0"]
  containers:
    - name: application
      image: nginx:1.27-alpine
```

Luồng logic:

```text
prepare-once:        [chạy xong]
proxy-sidecar:                     [started ────────────── chạy tiếp ──────>]
verify-after-proxy:                         [chạy xong]
application:                                             [chạy ───────────>]
```

**Lưu ý:** `started` của sidecar **không đồng nghĩa** dịch vụ mà sidecar cung cấp đã hoạt động đúng từ góc nhìn ứng dụng. Nếu app cần proxy/listener thực sự sẵn sàng mới khởi động, phải đặt `startupProbe` kiểm tra *đúng điều kiện cần* (ví dụ endpoint health phù hợp), thay vì chỉ kiểm tra process còn sống.

### 3.2. Probes: startup, readiness và liveness làm việc khác nhau

| Probe | Nói lên điều gì? | Tác động cần nhớ |
| --- | --- | --- |
| **startupProbe** | Sidecar đã khởi tạo đủ để coi là started? | Với native sidecar, có thể chặn việc tiến đến bước init/app tiếp theo cho đến khi thành công; nếu liên tục thất bại, container có thể bị restart |
| **readinessProbe** | Sidecar có đang sẵn sàng đáp ứng yêu cầu tại thời điểm kiểm tra? | Kết quả readiness của sidecar góp phần vào **Pod Ready**; thất bại có thể khiến Pod không được Service coi là endpoint Ready |
| **livenessProbe** | Sidecar còn hoạt động ở mức cần được giữ sống? | Thất bại lặp lại có thể khiến kubelet restart sidecar |

Probe phải phù hợp trách nhiệm thực tế. Sidecar chỉ đọc log không nhất thiết cần một HTTP readiness endpoint; proxy quyết định lưu lượng đi vào ứng dụng thường cần readiness rõ ràng. Probe quá nhạy gây restart liên tục; probe quá dễ dãi có thể khiến app khởi động khi dependency chưa sẵn sàng.

### 3.3. Kết thúc: app trước, native sidecar sau

Khi Pod bị chấm dứt hoặc toàn bộ app container của Pod hoàn thành, kubelet thực hiện quy trình kết thúc native sidecar:

- App container được dừng trước; điều này tạo cơ hội để nó hoàn tất xử lý và ghi log cuối cùng trong khi helper còn hoạt động.
- Các native sidecar được yêu cầu dừng **theo thứ tự ngược** so với vị trí của chúng trong danh sách `initContainers`.
- Mọi tiến trình vẫn chịu ngân sách `terminationGracePeriodSeconds`, việc bị buộc dừng, sự cố node và các giới hạn của runtime.

Đây là **ý định thứ tự vòng đời**; không phải cam kết helper luôn kịp đẩy hết log ra ngoài hay có vô hạn thời gian shutdown. Sidecar cần xử lý `SIGTERM`, flush dữ liệu đúng cách và bảo đảm hệ thống thu thập có phương án khi tiến trình bị kill.

### 3.4. Vì sao điều này quan trọng đối với Job?

**Job** là workload chạy đến khi hoàn tất nhiệm vụ, khác với Deployment chạy dịch vụ lâu dài.

- Với helper thông thường trong `spec.containers`, Job không thể xem Pod hoàn tất thành công khi **còn một container thường chạy mãi**, dù container tính toán chính đã exit 0.
- Với native sidecar ở `spec.initContainers` và `restartPolicy: Always`, Job có thể được đánh dấu hoàn thành khi **app container** đã hoàn tất thành công; kubelet sau đó kết thúc sidecar theo cơ chế riêng.

Không có nghĩa sidecar là yếu tố quyết định duy nhất của trạng thái Job: `backoffLimit`, `completions`, `parallelism`, `activeDeadlineSeconds`, container exit code và các chính sách Job vẫn áp dụng theo cấu hình.

## 4. Thực hành mẫu truyền thống: hai container cùng chạy lâu dài

Ví dụ đầu tiên cho thấy mô hình đơn giản có thể chạy trên nhiều phiên bản Kubernetes: ứng dụng tạo dòng log vào volume; một helper đọc volume và in ra stdout để ta quan sát. Đây là **mô phỏng log forwarding**, chưa phải agent gửi log đến hệ thống tập trung.

Tạo file `classic-sidecar.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: classic-sidecar-demo
  labels:
    app: classic-sidecar-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: classic-sidecar-demo
  template:
    metadata:
      labels:
        app: classic-sidecar-demo
    spec:
      volumes:
        - name: shared-logs
          emptyDir: {}
      containers:
        - name: application
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "application heartbeat" >> /shared/app.log
                sleep 5
              done
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
        - name: log-reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              touch /shared/app.log
              exec tail -n +1 -f /shared/app.log
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Trong lab, áp dụng:

```bash
kubectl create namespace sidecar-lab
kubectl apply -n sidecar-lab -f classic-sidecar.yaml
kubectl rollout status deployment/classic-sidecar-demo \
  -n sidecar-lab --timeout=120s

kubectl get pods -n sidecar-lab -l app=classic-sidecar-demo
kubectl logs -n sidecar-lab deployment/classic-sidecar-demo \
  -c log-reader --follow
```

Ngắt việc xem log bằng **Ctrl+C**. Hai container đều nằm trong `spec.containers`, mỗi container có trạng thái và restart count riêng. Chúng được kubelet chạy như các app container trong cùng Pod; thứ tự xuất hiện trong YAML không tạo cơ chế “sidecar phải started trước application”.

**Chú ý đến volume:** `emptyDir` được tạo khi Pod được gán node, tồn tại trong vòng đời Pod, và dùng chung cho các container mount volume đó. Nó **không phải lưu trữ bền vững**: dữ liệu sẽ mất khi Pod bị loại khỏi node/xóa, nên không dùng làm kho lưu log duy nhất nếu cần lưu lâu dài.

## 5. Native sidecar: ví dụ Job hoàn thành dù helper còn chạy

Ví dụ tiếp theo làm rõ khác biệt quan trọng nhất của cơ chế native sidecar: **một Job có thể hoàn thành khi container task chính kết thúc, dù log reader sidecar được thiết kế chạy liên tục**.

Tạo file `native-sidecar-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: native-sidecar-job
spec:
  backoffLimit: 1
  template:
    metadata:
      labels:
        demo: native-sidecar-job
    spec:
      restartPolicy: Never
      volumes:
        - name: shared-logs
          emptyDir: {}
      initContainers:
        - name: log-reader
          image: busybox:1.36
          restartPolicy: Always
          command: ["/bin/sh", "-c"]
          args:
            - |
              touch /shared/job.log
              exec tail -n +1 -f /shared/job.log
          startupProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /shared/job.log"]
            periodSeconds: 1
            failureThreshold: 30
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "task started" >> /shared/job.log
              sleep 3
              echo "task completed" >> /shared/job.log
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Đọc ba chỗ cốt lõi:

1. `log-reader` nằm trong `spec.initContainers[]`, nhưng có **`restartPolicy: Always`** nên tiếp tục chạy sau khi khởi động.
2. `startupProbe` kiểm tra file log đã được tạo. Khi sidecar được đánh dấu started, kubelet có thể chạy container `task`. Trong lab này probe chỉ kiểm tra *file tồn tại*, không chứng minh một hệ thống log bên ngoài đã hoạt động.
3. `task` ghi hai dòng vào cùng `emptyDir` rồi kết thúc với exit code 0. **`spec.restartPolicy: Never`** áp dụng cho container task thông thường, không hủy quy tắc Always của native sidecar.

Chạy trên cluster lab **đã hỗ trợ native sidecar**:

```bash
kubectl apply -n sidecar-lab -f native-sidecar-job.yaml
kubectl get pods -n sidecar-lab -l demo=native-sidecar-job -w
```

Mở terminal thứ hai để chờ Job:

```bash
kubectl wait --for=condition=Complete job/native-sidecar-job \
  -n sidecar-lab --timeout=120s
kubectl describe job native-sidecar-job -n sidecar-lab
kubectl get pods -n sidecar-lab -l demo=native-sidecar-job -o wide
```

Ngắt `kubectl get ... -w` sau khi quan sát. Nếu Pod/Job vẫn còn (chưa bị TTL controller hoặc thao tác cleanup xóa), có thể đọc:

```bash
kubectl logs -n sidecar-lab job/native-sidecar-job -c task
kubectl logs -n sidecar-lab job/native-sidecar-job -c log-reader
```

Thông thường bạn thấy Job hoàn thành khi `task` kết thúc, và `log-reader` đã đọc được nội dung file trong thời gian chạy. Việc log của helper có đủ dòng cuối cùng hay không còn phụ thuộc scheduling, buffering và thời điểm kết thúc tiến trình.

### 5.1. So sánh với một Job dùng helper truyền thống

Trong một Job khác, nếu đặt một helper chạy liên tục vào **`spec.containers`**:

```yaml
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["sh", "-c", "echo finished"]
        - name: helper
          image: busybox:1.36
          command: ["sh", "-c", "while true; do sleep 30; done"]
```

Đây là **phần `spec` của một Job**, không phải manifest hoàn chỉnh. Container `task` sẽ kết thúc thành công rất nhanh, nhưng container `helper` vẫn chạy; Pod chưa thể hoàn tất như một Job thành công. Không nên kết luận `kubectl wait job --for=condition=Complete` bị lỗi: **mẫu vòng đời của helper không phù hợp với Job**. Có thể tự thiết kế cho helper thoát khi task xong, hoặc chọn native sidecar khi cluster hỗ trợ.

## 6. Tài nguyên, readiness và các ràng buộc vận hành

### 6.1. Tính tài nguyên cho cả app lẫn sidecar

Scheduler không chỉ đặt container chính. Trong một Pod có helper, phải dự trù **CPU, memory và các tài nguyên khác của mọi container cần đồng thời hoạt động**:

- Với sidecar truyền thống trong `spec.containers`, requests của nó được tính cùng với requests của app container.
- Với native sidecar ở `spec.initContainers`, scheduler và kubelet phải tính đến việc **sidecar chạy đồng thời** với init container theo sau và app container. Vì vậy không thể coi request của native sidecar như một init container một lần để chỉ lấy “giá trị lớn nhất” rồi bỏ qua phần tiêu thụ kéo dài của nó.
- Khi tính effective Pod requests/limits, Kubernetes còn xét thứ tự init, tổng requests chạy chồng lấn, Pod overhead và các quy tắc tài nguyên khác. Không suy công thức chung chỉ từ việc nhìn thấy khóa `initContainers`.

Ví dụ: nếu ứng dụng cần 200m CPU và helper chạy liên tục cần 100m CPU thì giai đoạn ứng dụng hoạt động cần đáp ứng ít nhất phần requests của **cả hai** (300m CPU), chưa kể các init container chạy chồng lấn hoặc Pod overhead. Requests quá thấp có thể làm container bị tranh chấp tài nguyên hoặc OOM ở runtime; quá cao có thể khiến Pod `Pending` vì không node nào đủ điều kiện.

### 6.2. Readiness của sidecar có thể chặn traffic

Với Pod phục vụ qua Service, một sidecar có readiness probe thất bại có thể khiến **Pod Ready=False**, ngay cả khi container ứng dụng trả HTTP thành công. Đây có thể là hành vi đúng khi proxy sidecar bắt buộc phải sẵn sàng trước khi nhận traffic, nhưng lại là thiết kế không mong muốn nếu helper chỉ dùng cho chức năng quan sát không thiết yếu.

Hãy trả lời:

1. Helper hỏng có khiến ứng dụng **không thể phục vụ an toàn** hay chỉ mất khả năng quan sát?
2. Có cần startup gate không? Probe sẽ kiểm tra file/process, port hay health endpoint nào?
3. Có nên để lỗi của helper ngăn Service nhận traffic, hay cần tách helper ra một DaemonSet/agent ở node nếu nó không phải phụ thuộc chặt với ứng dụng?

Đừng thêm readiness probe cho mọi sidecar theo thói quen, nhưng cũng đừng bỏ probe với proxy mà app phụ thuộc vào để hoạt động đúng.

### 6.3. Dùng chung Pod không làm mất ranh giới bảo mật

Container chính và sidecar thường chia sẻ Pod network và có thể chia sẻ volume. Khi chọn sidecar từ bên thứ ba:

- Xác thực nguồn image, ghim version/digest theo chính sách, quét lỗ hổng và đặt requests/limits hợp lý.
- Áp dụng `runAsNonRoot`, `allowPrivilegeEscalation: false`, giảm Linux capabilities, giới hạn filesystem ghi và seccomp khi workload hỗ trợ.
- Chỉ mount những volume/Secret thực sự cần thiết, giới hạn quyền ghi và bảo vệ endpoint trên `localhost`. **Localhost không phải ranh giới xác thực giữa các container trong cùng Pod**.
- Không tự động cấp ServiceAccount token hoặc RBAC rộng chỉ để helper “dễ hoạt động”; nếu Pod không cần Kubernetes API, cân nhắc `automountServiceAccountToken: false` ở cấp Pod.
- Tôn trọng Pod Security Admission, NetworkPolicy và policy của cluster; sidecar không phải cơ chế tự động tạo lớp cách ly mạng riêng.

Nếu sidecar chiếm CPU/memory, bị crash loop hoặc bị xâm phạm, tác động có thể lan sang container khác trong Pod. “Khác container” không có nghĩa “khác vùng tin cậy”.

## 7. Quan sát trạng thái riêng của từng container

Một lỗi rất phổ biến khi chẩn đoán native sidecar là chỉ đọc `status.containerStatuses` rồi kết luận sidecar “biến mất”. Nó được báo trong **`status.initContainerStatuses`**.

Các lệnh kiểm tra:

```bash
# Ảnh trạng thái toàn Pod và sự kiện
kubectl get pods -n sidecar-lab -o wide
kubectl describe pod POD_NAME -n sidecar-lab
kubectl get pod POD_NAME -n sidecar-lab -o yaml

# Trạng thái init container và native sidecar
kubectl get pod POD_NAME -n sidecar-lab \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{"\t"}{.ready}{"\t"}{.started}{"\t"}{.restartCount}{"\n"}{end}'

# Trạng thái app container thông thường
kubectl get pod POD_NAME -n sidecar-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.ready}{"\t"}{.restartCount}{"\n"}{end}'
```

| Trường | Đọc như thế nào? |
| --- | --- |
| `spec.initContainers[*].restartPolicy` | Giá trị `Always` cho biết init container đó là native sidecar |
| `status.initContainerStatuses[*].started` | Kubelet đã đánh dấu init container bắt đầu theo ngữ nghĩa init/startup chưa |
| `status.initContainerStatuses[*].ready` | Trạng thái readiness hiện tại của native sidecar/init container theo cách kubelet báo |
| `status.initContainerStatuses[*].restartCount` | Số lần container đó đã restart |
| `status.containerStatuses[*]` | Các app container trong `spec.containers` |
| `status.conditions` | Tình trạng cấp Pod, ví dụ `Initialized`, `ContainersReady` và `Ready` |

Khi đọc logs, luôn chỉ định container để tránh mơ hồ:

```bash
kubectl logs POD_NAME -n sidecar-lab -c log-reader --tail=100
kubectl logs POD_NAME -n sidecar-lab -c task --tail=100

# Log lần chạy trước nếu container đã restart và còn dữ liệu log trước
kubectl logs POD_NAME -n sidecar-lab -c log-reader --previous

# Sự kiện và nguyên nhân kubelet báo
kubectl get events -n sidecar-lab \
  --sort-by=.metadata.creationTimestamp
```

Tên `task` trong ví dụ là container của Job native sidecar, không tồn tại trong Deployment classic; khi kiểm tra cần thay bằng tên container thực tế của Pod.

## 8. Troubleshooting: khoanh vùng theo giai đoạn vòng đời

### 8.1. Pod bị kẹt ở khởi tạo

Nếu Pod hiển thị `Init:0/2` hoặc chưa có app container:

1. `kubectl describe pod` để xem container nào đang chờ và sự kiện như image pull, volume mount hoặc probe thất bại.
2. `kubectl get pod -o yaml` để kiểm tra `initContainers` theo đúng thứ tự, `restartPolicy`, `startupProbe`, `status.initContainerStatuses`.
3. `kubectl logs POD -c SIDECAR` để xem tiến trình phụ trợ có start được không. Nếu chưa tạo container, đọc Events và log kubelet/runtime theo quy trình cluster.
4. Kiểm tra startup probe có đang phụ thuộc vào điều kiện **chỉ xuất hiện sau khi app container chạy** hay không. Đây là **vòng phụ thuộc không thể hoàn thành**: app chưa chạy vì sidecar chưa started; sidecar lại chờ app.
5. Xác định lệnh của init container thường có hoàn tất thành công hay không. Một init container thường chạy vô hạn mà **không có `restartPolicy: Always`** sẽ chặn app mãi.

### 8.2. Sidecar restart liên tục

`CrashLoopBackOff` hoặc `restartCount` tăng có thể do lệnh sai, permission của volume, file cấu hình lỗi, image không tương thích, probe quá chặt hoặc thiếu memory. Đọc:

```bash
kubectl describe pod POD_NAME -n sidecar-lab
kubectl logs POD_NAME -n sidecar-lab -c log-reader --previous
kubectl get pod POD_NAME -n sidecar-lab -o yaml
```

Đừng chỉ tăng restart delay/timeout. Sửa nguyên nhân gốc và xác định liệu helper có thật sự là điều kiện cần để Pod phục vụ.

### 8.3. Pod Running nhưng chưa Ready

Kiểm tra readiness của **mọi container liên quan**. Sidecar proxy có thể chưa khởi động health endpoint, hoặc app container có probe sai cổng. Xem `status.conditions` và từng `containerStatuses/initContainerStatuses`; nếu ứng dụng có thể hoạt động mà helper chỉ mất chức năng ghi log, cân nhắc điều chỉnh thiết kế readiness theo yêu cầu nghiệp vụ.

### 8.4. Job không có condition Complete

Phân biệt ba trường hợp:

- Job dùng **helper truyền thống** trong `spec.containers`, helper chạy mãi: Pod chưa hoàn thành, cần đổi vòng đời của helper hoặc thiết kế native sidecar.
- Job có **native sidecar**, nhưng `task` vẫn đang chạy/chờ: chẩn đoán container chính (không quy trách nhiệm ngay cho sidecar).
- Job có native sidecar nhưng sidecar chưa started, khiến task không được khởi chạy: kiểm tra startup probe, image, volume và init container trước đó.

Không tự động dùng `kubectl delete pod` để ép Job Complete. Điều này có thể kích hoạt Job controller tạo Pod thay thế, tăng số lần chạy task hoặc làm mất dữ liệu đang xử lý.

### 8.5. Scheduler báo thiếu tài nguyên

Một native sidecar cũng cần CPU/memory khi app chạy; nếu có init container chạy sau sidecar, chúng còn có thể cùng hoạt động trong giai đoạn khởi tạo. So `requests` của tất cả container, `kubectl describe pod` (sự kiện `FailedScheduling`), `kubectl describe node` (`Allocatable` và `Allocated resources`). Không kết luận node dư tài nguyên chỉ từ biểu đồ sử dụng CPU tức thời.

### 8.6. Startup/shutdown không bảo đảm đồng bộ dữ liệu

Thứ tự khởi động/kết thúc giúp **phối hợp vòng đời**, nhưng không phải giao thức đồng bộ giao dịch:

- Sidecar có thể started nhưng chưa thật sự kết nối được upstream.
- Trong lúc Pod bị xóa, app có thể cần flush dữ liệu; sidecar cần tiếp tục xử lý log và hoàn tất trong grace period.
- Khi node chết đột ngột hoặc bị kill cứng, không có đảm bảo sidecar chạy hook kết thúc.

Với dữ liệu quan trọng, cần retry, xử lý idempotent, hàng đợi hoặc lưu trữ bền vững ở tầng ứng dụng; không dựa duy nhất vào thứ tự container.

## 9. Khi nào nên dùng sidecar và khi nào nên chọn thành phần khác?

| Nhu cầu | Cách cân nhắc | Lý do |
| --- | --- | --- |
| Proxy buộc phải chạy cạnh một app cụ thể | Sidecar trong Pod; cân nhắc native nếu cần startup/termination ordering | Cùng network namespace, localhost và cùng vòng đời Pod |
| Helper cho Job chạy ngắn, cần tồn tại khi task chạy | **Native sidecar** khi cluster hỗ trợ | Không chặn điều kiện Job hoàn thành vì helper chạy liên tục |
| Hai container cùng phục vụ một workload dài hạn, không cần thứ tự lifecycle riêng | Mẫu nhiều container truyền thống đủ dùng | Đơn giản, tương thích rộng |
| Thu thập log của **mọi Pod trên node** | Cân nhắc DaemonSet node-level agent | Tránh nhân bản agent nặng trong từng Pod và tiêu tốn tài nguyên |
| Xử lý nền độc lập, có replica/scale riêng | Deployment hoặc Job riêng và giao tiếp qua Service/queue | Giảm coupling giữa vòng đời helper và app |
| Bước chuẩn bị chỉ chạy một lần rồi thoát | Init container thông thường | Không cần tiến trình helper chạy suốt vòng đời Pod |

Sidecar không luôn là thiết kế tối ưu. Nếu helper cần scale độc lập, có failure domain khác, đòi quyền truy cập rất rộng hoặc tiêu thụ nhiều tài nguyên, việc đặt nó cạnh mọi app container có thể gây chi phí và rủi ro không cần thiết.

## 10. Dọn lab và vận hành an toàn

Chỉ chạy các lệnh sau nếu namespace `sidecar-lab` do chính bạn tạo riêng cho bài học:

```bash
kubectl delete -n sidecar-lab -f native-sidecar-job.yaml
kubectl delete -n sidecar-lab -f classic-sidecar.yaml
kubectl delete namespace sidecar-lab
```

Xóa namespace là thao tác làm mất **mọi tài nguyên namespaced bên trong**, vì vậy không xóa namespace dùng chung. Nếu chỉ muốn dọn đúng hai ví dụ, bỏ lệnh cuối cùng.

Trước khi áp dụng mô hình sidecar vào production, xác nhận những điểm sau:

- [ ] Phiên bản Kubernetes/kubelet hỗ trợ cách khai báo sidecar đang dùng; manifest không vô tình bị loại bởi validation/admission.
- [ ] Xác định sidecar là phụ trợ **bắt buộc** hay **không bắt buộc** cho tính sẵn sàng của ứng dụng; thiết kế startup/readiness/liveness theo kết quả đó.
- [ ] Dự trù requests/limits của toàn Pod, nhất là tài nguyên sidecar dùng **chồng lấn** với init và app container.
- [ ] Kiểm tra cách dùng shared volume, quyền ghi file, log buffering và vòng đời dữ liệu khi Pod bị xóa.
- [ ] Thử startup trên node lạnh, lỗi image, mất dependency, Pod termination và rollout/drain trong môi trường kiểm thử.
- [ ] Với Job, xác minh rõ task kết thúc đúng và Job được đánh dấu Complete mà không phụ thuộc helper thoát vô thời hạn.
- [ ] Đặt securityContext, Secret/ServiceAccount/RBAC và NetworkPolicy theo nguyên tắc quyền tối thiểu.
- [ ] Theo dõi từng container và log tương ứng; không chỉ nhìn `Pod phase` hoặc tình trạng container ứng dụng.

## 11. Câu hỏi tự kiểm tra

1. Tại sao hai container trong cùng Pod có thể gọi nhau qua `localhost` nhưng không tự động chia sẻ filesystem của image?
2. Việc gọi một container là “sidecar” có buộc YAML phải chứa trường `sidecar` không?
3. Native sidecar khác init container thông thường ở trường nào và hành vi nào?
4. Một Job có `restartPolicy: Never` có thể chứa native sidecar với `restartPolicy: Always` không?
5. Vì sao helper truyền thống chạy vô hạn có thể khiến Job không hoàn tất dù task chính exit 0?
6. Với native sidecar, startup probe và readiness probe giải quyết hai vấn đề khác nhau ra sao?
7. Muốn đọc trạng thái native sidecar, cần tìm ở `containerStatuses` hay `initContainerStatuses`?
8. Nếu sidecar đã started nhưng app vẫn bị chặn bởi phụ thuộc mạng, bạn nên kiểm tra điều gì?
9. Vì sao native sidecar được dừng sau app vẫn không đảm bảo đẩy hết mọi bản ghi log khi node lỗi đột ngột?
10. Khi nào DaemonSet thu thập log trên node hợp lý hơn việc chạy một sidecar trong từng Pod?

**Gợi ý:** (1) Pod chia sẻ network và volume được khai báo, không chia sẻ root filesystem mặc định; (2) không; (3) `initContainers[].restartPolicy: Always`, tiếp tục chạy; (4) có; (5) Job cần app container thông thường hoàn tất; (6) startup quyết định sidecar đã đủ điều kiện cho bước kế tiếp, readiness ảnh hưởng Pod Ready; (7) `initContainerStatuses`; (8) probe, endpoint, CNI/policy và thực sự sẵn sàng của upstream; (9) grace period/node failure có giới hạn; (10) khi cần một agent chung cho nhiều Pod trên cùng node.

## Tổng kết

Sidecar là cách bổ sung chức năng phụ trợ ngay cạnh ứng dụng **trong cùng Pod**: chia sẻ IP, có thể chia sẻ volume, được đặt trên cùng node nhưng vẫn có image, resources, probes và log riêng. Trong mẫu truyền thống, helper nằm trong `spec.containers` và được quản lý như app container thông thường. **Native sidecar** được khai báo ở `spec.initContainers` với **`restartPolicy: Always`**; kubelet điều phối thời điểm sidecar được started, cho phép nó tiếp tục chạy cùng app, rồi kết thúc sidecar sau app khi Pod dừng.

Sự khác biệt đặc biệt quan trọng với **Job**, vì native sidecar chạy dài hạn không chặn task chính kết thúc thành công. Khi thiết kế workload an toàn, cần xem xét cả thứ tự startup, điều kiện readiness, tài nguyên chạy đồng thời, cách chia sẻ dữ liệu và giới hạn của quy trình shutdown. Việc hiểu đúng vòng đời giúp triển khai, giám sát và xử lý sự cố Pod/Job có nhiều container theo nguyên tắc trạng thái mong muốn của Kubernetes.
