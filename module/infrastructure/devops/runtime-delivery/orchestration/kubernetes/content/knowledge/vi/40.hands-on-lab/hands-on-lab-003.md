# Cấp cấu hình cùng bí mật, thiết lập tài nguyên và probe phù hợp

> **Chương:** Thực hành tổng hợp
>
> **Bối cảnh:** Triển khai một ứng dụng HTTP nhỏ lên Kubernetes bằng Deployment và Service; cấp cấu hình qua ConfigMap, dữ liệu nhạy cảm qua Secret, định nghĩa CPU/memory/ephemeral-storage requests và limits, rồi dùng startup, readiness và liveness probes để điều khiển thời điểm nhận lưu lượng và phát hiện tiến trình hỏng. Bài thực hành chú trọng **trạng thái mong muốn**, khả năng kiểm chứng, RBAC, bảo mật và xử lý sự cố an toàn.

## 1. Đề bài và kết quả cần đạt

Nhóm phát triển cần đưa một dịch vụ **checkout-demo** lên cluster. Dịch vụ có ba yêu cầu vận hành:

1. Tên ứng dụng và thông báo hiển thị phải lấy từ **ConfigMap**, có thể đổi cấu hình không nhạy cảm mà không phải build lại container image.
2. Một giá trị **API_TOKEN** minh họa phải được cấp qua **Secret**, không hard-code vào image hoặc lưu trong nguồn ứng dụng. Bài lab **không sử dụng khóa thật**.
3. Pod chỉ nhận traffic khi đã khởi động, đọc được cấu hình hợp lệ và có token; đồng thời scheduler biết tài nguyên cần thiết và kubelet có giới hạn để tránh container dùng tài nguyên vô hạn.

Ứng dụng sẽ giả lập một tình huống rất thực tế: **tiến trình vẫn sống nhưng tạm thời chưa sẵn sàng phục vụ**. Chúng ta sẽ chỉnh cấu hình thành **mode = blocked**, quan sát readiness chuyển False, Service không còn backend đủ điều kiện, trong khi container **không bị restart chỉ vì readiness thất bại**. Khi cấu hình trở lại **mode = ready**, các Pod có thể phục vụ trở lại.

### Kỹ năng đạt được

Sau bài này, bạn có thể:

- Chọn đúng **ConfigMap/Secret**, **environment variable** hay **projected volume** cho mỗi loại cấu hình.
- Giải thích vì sao thay ConfigMap/Secret **không nhất thiết** làm environment variable trong container đang chạy đổi theo.
- Cấu hình **startupProbe, readinessProbe, livenessProbe** theo đúng mục tiêu, tránh vòng restart không cần thiết.
- Chọn requests và limits cho **CPU, memory, ephemeral-storage**, đọc điều kiện **Pending, OOMKilled, DiskPressure**.
- Triển khai nhiều bản sao qua **Deployment**, cho **Service** chọn Pod Ready và quan sát **EndpointSlice**.
- Kiểm chứng từ cả **kubectl**, luồng request HTTP và tình trạng controller; thực hiện rollback cấu hình và dọn lab trong phạm vi an toàn.

### Sơ đồ luồng thực hành

~~~mermaid
flowchart LR
    C["ConfigMap lab-settings"] -->|APP_NAME env| D["Deployment lab-api"]
    C -->|app.ini mounted file| D
    S["Secret lab-credentials"] -->|API_TOKEN env| D
    CODE["ConfigMap lab-code<br/>Python HTTP demo"] -->|app.py mounted file| D
    D --> P1["Pod 1: startup / readiness / liveness"]
    D --> P2["Pod 2: startup / readiness / liveness"]
    P1 --> E["EndpointSlice<br/>ready endpoints"]
    P2 --> E
    E --> SV["Service lab-api"]
    CLIENT["Pod lab-client"] --> SV
    SV --> P1
    SV --> P2
~~~

**Ranh giới quan trọng:** ConfigMap và Secret cấp dữ liệu cho workload; probes tạo ra tín hiệu cho kubelet; Kubernetes controllers và Service/EndpointSlice sử dụng trạng thái đó. Không có một thành phần duy nhất tự đảm nhiệm tất cả.

## 2. Điều kiện trước khi thực hành và giới hạn an toàn

**Môi trường phù hợp:** cluster lab hoặc staging; một namespace riêng không chứa workload của người khác. Có **kubectl** đúng context, quyền tạo namespace hoặc một namespace đã được giao riêng, cùng quyền tạo ConfigMap, Secret, Deployment, Service và Pod trong phạm vi lab.

Không áp dụng trực tiếp cấu hình này vào production. **Python HTTP server trong ví dụ chỉ là mã dạy học**, không thay thế app server production, quy trình TLS, authentication hay kiểm thử hiệu năng.

### Kiểm tra context và quyền

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n config-probe-lab
kubectl auth can-i create configmaps -n config-probe-lab
kubectl auth can-i create secrets -n config-probe-lab
kubectl auth can-i create services -n config-probe-lab
~~~

Các câu lệnh **kubectl auth can-i** chỉ kiểm tra quyền; kết quả có thể khác trước khi namespace được tạo. Nếu không có quyền tạo namespace, **chỉ sử dụng namespace riêng do đội platform cấp** sau khi điều chỉnh đồng nhất các tên namespace trong manifest/lệnh; không yêu cầu cluster-admin cho bài lab.

### Quy tắc bảo vệ dữ liệu

- **API_TOKEN chỉ là giá trị giả**, chẳng hạn **LAB_ONLY_NOT_A_REAL_SECRET**. Không đưa token thật vào bản mẫu, lịch sử shell hoặc repository.
- Không dùng **kubectl get secret -o yaml** để trình chiếu hoặc chép vào báo cáo; trường **data** được base64 hóa, **không phải mã hóa bảo mật**.
- Không in toàn bộ biến môi trường bằng **env** hay **printenv** vì có thể vô tình hiển thị token.
- Thực hành thay đổi readiness **chỉ trong namespace lab**; đừng sửa ConfigMap/Secret của dịch vụ đang phục vụ người dùng.
- Không thử làm đầy disk, ép OOM hoặc chặn CNI trên node dùng chung. Những kịch bản đó sẽ được phân tích bằng tín hiệu và ví dụ, không phá hạ tầng thật.

### Tài nguyên cần có

Chart hoặc operator **không bắt buộc** cho bài này. Dùng các manifest Kubernetes chuẩn để người học thấy rõ cơ chế bên dưới. Hai Pod Python minh họa có request mỗi Pod **100m CPU, 64Mi memory, 32Mi ephemeral-storage**. Cần thêm tài nguyên cho hệ thống, image, Pod client thử nghiệm và khả năng rollout có **maxSurge = 1**; không suy ra chỉ cần 128Mi RAM cho cả node.

**Các file ở máy thực hành:** **lab-stack.yaml**, **lab-settings-v2.yaml**, **lab-settings-blocked.yaml** và **lab-secret-v2.yaml** (file cuối dùng khi muốn thử rotation Secret giả). Chỉ **lab-stack.yaml** là bộ manifest khởi tạo đầy đủ.

## 3. Chọn ConfigMap, Secret và cách đưa vào container

### 3.1. ConfigMap cho dữ liệu không nhạy cảm

ConfigMap phù hợp với **tên ứng dụng, feature flag, địa chỉ không bí mật, cấu hình log, file JSON/INI/YAML** mà ứng dụng có thể đọc.

Có hai cách phổ biến:

| Phương thức | Cách dùng | Cập nhật khi resource thay đổi |
| --- | --- | --- |
| **configMapKeyRef / envFrom** | Ánh xạ một hoặc nhiều key thành environment variables khi tạo container | **Không tự cập nhật** giá trị trong process đang chạy; cần tạo container/Pod mới để lấy giá trị mới |
| **ConfigMap volume projection** | Mount key thành file trong container | Kubelet có thể làm mới file **sau một khoảng trễ**; ứng dụng phải đọc lại hoặc hỗ trợ reload mới nhìn thấy nội dung mới |

Lưu ý:

- **Không dùng subPath** nếu kỳ vọng file ConfigMap/Secret được cập nhật tự động: mount qua **subPath** không nhận thay đổi projected volume theo cơ chế thông thường.
- Một ConfigMap hoặc Secret được đánh dấu **immutable: true** không cho sửa trường data theo cách thường; cần version/replace và cập nhật tham chiếu, không thể dựa vào hot update.
- ConfigMap không bảo mật thông tin nhạy cảm; dữ liệu nằm trong Kubernetes API/etcd theo quyền truy cập tương ứng.
- Thay đổi file projected volume **không khiến ứng dụng tự reload** nếu ứng dụng chỉ đọc file lúc start. Trong lab này, HTTP handler đọc file ở **mỗi request** để dễ quan sát.
- Với resource bị xóa, key không tồn tại hoặc tham chiếu sai, hành vi khởi tạo/mount Pod phụ thuộc **optional** và kiểu tham chiếu; cần đọc Pod Events thay vì suy đoán.

### 3.2. Secret cho dữ liệu cần bảo vệ

Secret là API resource chuyên lưu dữ liệu nhạy cảm ở cấp Kubernetes, ví dụ token, mật khẩu hoặc chứng chỉ. **Secret không mặc nhiên là một hệ thống quản lý bí mật đầy đủ**.

| Mục tiêu | Cách tiếp cận | Rủi ro nếu làm sai |
| --- | --- | --- |
| Token ở runtime | **secretKeyRef** hoặc projected Secret volume | In giá trị ra log, truyền qua CLI/shell history |
| Tự động cấp/luân chuyển credential | Secret manager + workload identity / secret operator theo chính sách | Token tồn tại quá lâu, thiếu quyền thu hồi |
| Hạn chế người đọc | Kubernetes RBAC, giới hạn namespace và ServiceAccount | Quyền **get/list secrets** quá rộng |
| Bảo vệ khi lưu | Encryption at rest/KMS khi được cấu hình và kiểm chứng | Tưởng base64 là encryption |
| Token đang được process sử dụng | Ứng dụng hỗ trợ reload hoặc restart có kiểm soát | Thay Secret nhưng process vẫn dùng token cũ |

**Secret qua environment variable** được đọc khi container khởi tạo. Thay Secret sau đó **không cập nhật biến môi trường của container đang chạy**. Với projected Secret volume không dùng subPath, file có thể được kubelet làm mới, nhưng ứng dụng vẫn cần reload file và một chiến lược chuyển đổi credential tương thích.

**Không đặt token thật trực tiếp trong file values, ConfigMap, image, lệnh --from-literal hoặc manifest commit vào Git.** Manifest bài lab dùng giá trị giả để có thể chạy độc lập. Trong production, dùng công cụ quản lý Secret được phê duyệt và không lưu plain value trong nguồn.

### 3.3. Vì sao không hard-code cấu hình vào image?

Một image đã build nên giữ **artifact ứng dụng** tương đối bất biến: cùng digest có thể được dùng giữa staging và production, còn cấu hình được cấp từ môi trường theo quyền. Điều đó giúp quản lý release, audit và rollback. Tuy nhiên mọi cấu hình phải có **contract**: tên key, kiểu dữ liệu, default, bắt buộc/optional, tác động khi đổi và chiến lược reload.

ConfigMap chứa file **app.py** trong lab chỉ nhằm tạo môi trường học đơn giản. **Ứng dụng production nên được build thành image đã kiểm thử, pin digest và có kiểm soát nguồn gốc**, không phân phối code runtime bằng ConfigMap như giải pháp phát hành chính.

## 4. Requests, limits và điều kiện để Pod chạy ổn định

### 4.1. Request phục vụ scheduling; limit điều tiết runtime

| Tài nguyên | Request | Limit / cơ chế áp dụng | Rủi ro vận hành |
| --- | --- | --- | --- |
| **CPU** | Scheduler xét CPU đã yêu cầu so với Node Allocatable; mức chia sẻ CPU tương ứng | CPU quota có thể gây **throttling** khi vượt limit theo cgroup/runtime | p95/p99 latency tăng dù Pod vẫn Ready |
| **Memory** | Scheduler xét memory request; ảnh hưởng QoS/eviction | Memory limit được cgroup thực thi, vượt có thể gây **OOMKilled** | Container restart và mất endpoint |
| **Ephemeral-storage** | Scheduler tính local ephemeral-storage request theo hỗ trợ | Kubelet có thể **evict Pod** khi vượt hạn mức đo được | Pod Failed/Evicted, dữ liệu emptyDir mất |
| **Pod count / other resources** | Giới hạn theo node/cluster và resources mở rộng | Theo cơ chế resource/driver tương ứng | Pod Pending dù CPU/memory nhìn có vẻ trống |

**Scheduler chủ yếu dựa trên request, không dựa trên snapshot CPU/memory usage**. Một node có CPU usage thấp vẫn có thể từ chối Pod nếu các requests đã chiếm Node Allocatable hoặc topology/taint/quota không phù hợp.

### 4.2. Cách chọn điểm bắt đầu

Ví dụ mỗi Python Pod trong lab:

~~~yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
    ephemeral-storage: "32Mi"
  limits:
    cpu: "500m"
    memory: "128Mi"
    ephemeral-storage: "128Mi"
~~~

**Giải thích:**

- **100m CPU** tương đương request 0,1 CPU core theo đơn vị Kubernetes.
- **500m CPU** là quota tương ứng 0,5 core theo cách runtime/cgroup áp dụng; có thể bị throttling khi tải CPU cao, không phải “nửa CPU vật lý cố định”.
- **64Mi memory request** và **128Mi limit** là giả định học tập, không phải sizing cho ứng dụng nghiệp vụ thật.
- **32Mi ephemeral-storage request** dành cho dữ liệu local ephemeral theo cơ chế Kubernetes, không bao gồm bản image cache trên node như một phần quota riêng của Pod.
- Vì memory request nhỏ hơn limit và CPU request nhỏ hơn limit, Pod thường thuộc **QoS Burstable** nếu không có trường hợp đặc biệt khác; không phải Guaranteed.

**Trong production:** xác định resource từ metrics/benchmark trên cùng loại workload, tách cold-start khỏi steady-state, kiểm tra p95/p99 latency, GC/runtime overhead, memory peak, HPA signals và tải sau mất node/zone. Nếu thiếu CPU/memory, không tăng limit vô hạn mà chưa biết nguyên nhân.

### 4.3. ResourceQuota, LimitRange và Node Allocatable

Namespace có **ResourceQuota** hoặc **LimitRange** có thể yêu cầu khai báo requests/limits, chặn Pod vượt quota hoặc điền default khác. Vì vậy, khi một Pod Pending, kiểm tra cả:

~~~bash
kubectl -n config-probe-lab get resourcequota,limitrange
kubectl get nodes -o wide
kubectl describe node NODE_NAME
~~~

Thay **NODE_NAME** bằng tên node phù hợp. **kubectl top** (khi metrics-server khả dụng) cho CPU/memory usage, không thay thế thông tin **Allocated resources** trong **describe node** hoặc dự báo capacity khi rollout thêm Pod.

## 5. Ba loại probe: startup, readiness, liveness

Ba probe có cơ chế và hậu quả khác nhau. Chúng không nên cùng kiểm tra một dependency bên ngoài theo một cách không cân nhắc.

| Probe | Câu hỏi | Khi thất bại | Cách chọn |
| --- | --- | --- | --- |
| **startupProbe** | Ứng dụng **đã hoàn tất quá trình khởi động** để những probe khác có ý nghĩa chưa? | Khi vượt ngưỡng thất bại, kubelet có thể **restart container** | Dành ngân sách đủ cho cold start thực tế |
| **readinessProbe** | Pod **có nên nhận lưu lượng Service mới lúc này** không? | Container vẫn chạy; Pod chuyển **NotReady** và endpoint không được chọn để phục vụ theo cơ chế Service thông thường | Kiểm tra khả năng phục vụ request thực, kể cả phụ thuộc thiết yếu nếu có |
| **livenessProbe** | Tiến trình **đã bị kẹt hoặc rơi vào trạng thái phải restart** chưa? | Sau ngưỡng thất bại, kubelet **restart container** | Tránh cho restart khi lỗi chỉ là tạm thời ở dependency ngoài |

### Luồng khi Pod khởi động

~~~mermaid
flowchart TD
    A["Container process bắt đầu"] --> B{"startupProbe đạt?"}
    B -->|Chưa, còn ngân sách thử| B
    B -->|Quá ngưỡng| R["Kubelet restart container"]
    R --> A
    B -->|Đạt| C["Kích hoạt đánh giá readiness và liveness"]
    C --> D{"readinessProbe đạt?"}
    D -->|Có| E["Pod Ready; có thể vào Service endpoint"]
    D -->|Không| F["Pod NotReady; không nhận Service traffic mới thông thường"]
    F --> D
    E --> G{"livenessProbe thất bại quá ngưỡng?"}
    G -->|Có| R
    G -->|Không| D
~~~

Đây là sơ đồ hành vi logic; kubelet thực hiện probe theo chu kỳ và các trạng thái còn phụ thuộc thời gian đồng bộ EndpointSlice, datapath và các container khác trong Pod. Readiness False **không tự cắt ngay mọi kết nối đã tồn tại** hoặc bảo đảm mọi proxy đã ngừng gửi traffic ngay lập tức.

### Chọn ngưỡng hợp lý

Ở lab:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 2
  failureThreshold: 15
  timeoutSeconds: 1

readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 2
  timeoutSeconds: 1
  failureThreshold: 2

livenessProbe:
  httpGet:
    path: /healthz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

- **Startup budget** xấp xỉ **15 × 2 = 30 giây** dành cho ứng dụng khởi động, ngoài các chi tiết scheduling/runtime. Lab giả lập **6 giây warm-up**, đủ nằm trong ngân sách này trên cluster bình thường.
- **Readiness** kiểm tra thường xuyên vì nó điều khiển nhận traffic. Liveness chậm hơn để tránh restart trên một trục trặc thoáng qua.
- **timeoutSeconds** phải phản ánh độ trễ handler kiểm tra, không đặt quá nhỏ so với đặc điểm I/O của ứng dụng thật.
- Chọn **failureThreshold** và **successThreshold** dựa trên tải và mức flap; liveness/startup có quy tắc ngưỡng riêng. Chỉ dùng các field được API phiên bản hiện tại hỗ trợ.
- Không dùng endpoint có side effect, không ghi database và không chiếm lock lâu trong probe handler.

### Phân biệt lỗi phụ thuộc

Nếu database bên ngoài tạm unavailable, ứng dụng có thể cần **readiness=False** để không nhận thêm traffic, nhưng **liveness** thường vẫn phải True nếu process còn hoạt động và đang retry kết nối. Nếu mọi replica restart liên tục chỉ vì database chậm, hệ thống có thể trở nên khó phục hồi hơn.

Ngược lại, readiness cũng không nên tự động False chỉ vì một dependency phụ ít quan trọng (ví dụ analytics hoặc gửi email) bị lỗi nếu checkout vẫn có thể xử lý an toàn theo chế độ giảm chức năng. **Hợp đồng readiness phải dựa trên khả năng phục vụ endpoint quan trọng**.

## 6. Chuẩn bị manifest lab hoàn chỉnh

Tạo một file **lab-stack.yaml** trên máy thực hành với đúng nội dung sau. File có **5 tài nguyên**: ConfigMap cấu hình, Secret giả, ConfigMap mã HTTP thử nghiệm, Deployment và Service. Namespace được tạo ở bước tiếp theo.

### 6.1. File lab-stack.yaml

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: config-probe-lab
data:
  APP_NAME: "checkout-lab"
  app.ini: |
    [app]
    mode = ready
    message = Hello from ConfigMap v1
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: config-probe-lab
type: Opaque
stringData:
  API_TOKEN: "LAB_ONLY_NOT_A_REAL_SECRET"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-code
  namespace: config-probe-lab
data:
  app.py: |
    import os
    import time
    from configparser import ConfigParser
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    CONFIG_PATH = "/etc/lab-config/app.ini"

    def read_settings():
        parser = ConfigParser()
        try:
            if not parser.read(CONFIG_PATH, encoding="utf-8"):
                return "blocked", "configuration file missing"
            mode = parser.get("app", "mode", fallback="blocked")
            message = parser.get("app", "message", fallback="unset")
            return mode, message
        except Exception:
            return "blocked", "invalid configuration"

    class Handler(BaseHTTPRequestHandler):
        def send_text(self, status, message):
            payload = message.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == "/startupz":
                return self.send_text(200, "started\n")
            if self.path == "/healthz":
                return self.send_text(200, "process-alive\n")

            mode, message = read_settings()
            ready = mode == "ready" and bool(os.environ.get("API_TOKEN"))

            if self.path == "/readyz":
                return self.send_text(
                    200 if ready else 503,
                    "ready\n" if ready else "not-ready\n",
                )
            if self.path == "/":
                if not ready:
                    return self.send_text(503, "not ready\n")
                app = os.environ.get("APP_NAME", "unknown")
                return self.send_text(
                    200,
                    f"app={app}; message={message}\n",
                )
            return self.send_text(404, "not found\n")

    print("LAB: simulating startup work", flush=True)
    time.sleep(6)
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("LAB: listening on port 8080", flush=True)
    server.serve_forever()
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-api
  namespace: config-probe-lab
  labels:
    app: lab-api
spec:
  replicas: 2
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: lab-api
  template:
    metadata:
      labels:
        app: lab-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python", "-B", "-u", "/opt/app/app.py"]
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: APP_NAME
              valueFrom:
                configMapKeyRef:
                  name: lab-settings
                  key: APP_NAME
            - name: API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: lab-credentials
                  key: API_TOKEN
          volumeMounts:
            - name: settings
              mountPath: /etc/lab-config
              readOnly: true
            - name: app-code
              mountPath: /opt/app
              readOnly: true
            - name: tmp
              mountPath: /tmp
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
              ephemeral-storage: "32Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
              ephemeral-storage: "128Mi"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
      volumes:
        - name: settings
          configMap:
            name: lab-settings
            items:
              - key: app.ini
                path: app.ini
        - name: app-code
          configMap:
            name: lab-code
            items:
              - key: app.py
                path: app.py
        - name: tmp
          emptyDir:
            sizeLimit: "32Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: lab-api
  namespace: config-probe-lab
spec:
  type: ClusterIP
  selector:
    app: lab-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

### 6.2. Tại sao manifest chọn các cấu hình này?

| Đoạn manifest | Ý nghĩa |
| --- | --- |
| **ConfigMap lab-settings.APP_NAME** | Cấp một biến môi trường tại lúc khởi tạo container |
| **ConfigMap lab-settings.app.ini** | Mount file cấu hình; Python đọc lại mỗi request để thể hiện projection update |
| **Secret lab-credentials.API_TOKEN** | Giả lập bí mật bắt buộc để readiness thành True |
| **ConfigMap lab-code.app.py** | Tạo ứng dụng HTTP có ba endpoint probe mà không cần build image riêng cho lab |
| **replicas: 2** | Hai Pod giúp quan sát Deployment/Service và khả năng thay Pod |
| **minReadySeconds: 5** | Pod phải Ready ổn định đủ thời gian trước khi được tính Available cho Deployment |
| **maxSurge: 1, maxUnavailable: 0** | Khi rollout, cố tạo Pod mới trước khi giảm số Pod available; cần tài nguyên cho Pod surge |
| **runAsNonRoot / drop ALL / RuntimeDefault** | Giảm đặc quyền của process thử nghiệm; cần môi trường hỗ trợ Linux security context |
| **readOnlyRootFilesystem: true** | Ngăn ghi lên root filesystem container; dùng emptyDir riêng cho /tmp |
| **startupProbe** | Cho Python warm-up 6 giây mà không bị liveness/readiness kiểm tra quá sớm |
| **readinessProbe** | Chỉ Ready nếu **mode=ready** và API_TOKEN tồn tại |
| **livenessProbe** | Kiểm tra HTTP server vẫn đáp ứng, không phụ thuộc mode của cấu hình |
| **Service port 80 → Pod port 8080** | Cho client gọi tên **lab-api** mà không cần biết Pod IP |

**Vì sao dùng ConfigMap cho app.py chỉ trong lab?** Đây là cách tạo endpoint chạy được với Python standard library, không cần build/push image riêng. Khi triển khai thật, image phải có version/digest rõ, có kiểm thử, provenance và quy trình release. Một ConfigMap chứa mã Python không phải công cụ phát hành ứng dụng an toàn mặc định.

### 6.3. Các điểm chưa phải production-ready

- Ứng dụng không có TLS, authentication, logging/metrics chuẩn, tracing hoặc cơ chế graceful shutdown của dịch vụ thật.
- Health handler cố tình đơn giản và chưa kiểm tra dependency thật. Trong production, hãy xác định rõ khi nào phụ thuộc là thiết yếu.
- **Secret giả** nằm trong manifest chỉ để demo. Tuyệt đối không dùng cấu trúc chứa plaintext credential thật trong Git.
- Không đặt HPA, PDB, Ingress hay NetworkPolicy trong lab để tập trung vào ConfigMap/Secret/resources/probes. Ở môi trường production cần đánh giá từng thành phần theo SLO và môi trường.
- Một cluster chạy hệ điều hành hoặc chế độ quản lý không tương thích với các securityContext được khai báo có thể từ chối Pod. Khi đó kiểm tra chính sách cluster thay vì âm thầm bỏ kiểm soát bảo mật.

## 7. Triển khai và kiểm tra trạng thái đầu tiên

### Bước 1 — Tạo namespace riêng

~~~bash
kubectl create namespace config-probe-lab
kubectl get namespace config-probe-lab
~~~

Nếu namespace đã tồn tại, **đừng tiếp tục xóa/dọn namespace đó** trước khi kiểm tra chủ sở hữu. Khi dùng namespace khác do platform cấp, thay **mọi giá trị namespace** trong file/lệnh; không chỉ sửa cờ **-n**.

### Bước 2 — Validate trước khi tạo resource

~~~bash
kubectl apply --dry-run=client -f lab-stack.yaml
kubectl apply --dry-run=server -f lab-stack.yaml
~~~

**Client dry-run** có giá trị kiểm tra cú pháp/shape trong giới hạn công cụ; **server dry-run** có thể kiểm tra API schema/admission với cluster đích và cần quyền RBAC. Không phải mọi admission webhook đều cho phép dry-run; môi trường thử nghiệm vẫn cần tuân thủ quyền và an toàn.

### Bước 3 — Apply trạng thái mong muốn

~~~bash
kubectl apply -f lab-stack.yaml
kubectl -n config-probe-lab rollout status deployment/lab-api --timeout=180s
kubectl -n config-probe-lab get deployment,service,pods -o wide
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o wide
~~~

**Kỳ vọng:** Deployment có hai Pod Ready, số Available đạt hai khi đã qua minReadySeconds và EndpointSlice có backend phù hợp. Nếu image chưa có trên node, phải đợi pull; kết quả phụ thuộc registry, node capacity và quyền của cluster.

### Bước 4 — Kiểm tra riêng từng loại cấu hình

~~~bash
kubectl -n config-probe-lab get configmap lab-settings
kubectl -n config-probe-lab describe secret lab-credentials
kubectl -n config-probe-lab describe deployment lab-api
kubectl -n config-probe-lab get pods -l app=lab-api -o wide
~~~

**describe Secret** thường hiển thị tên key và kích thước dữ liệu mà không in giá trị; đây là cách minh họa tồn tại của Secret an toàn hơn việc xuất toàn bộ YAML. Tránh gửi output chứa metadata nhạy cảm vào hệ thống không được phân quyền.

### Bước 5 — Đọc status Pod và probe

~~~bash
kubectl -n config-probe-lab get pods -l app=lab-api
kubectl -n config-probe-lab describe deployment lab-api
kubectl -n config-probe-lab get events --sort-by=.lastTimestamp
kubectl -n config-probe-lab logs deployment/lab-api -c api --tail=40
~~~

Ngay khi Python chưa mở cổng trong sáu giây đầu, startupProbe có thể báo lỗi tạm thời. Khi khởi động xong, endpoint **/startupz** trả 200, rồi readiness/liveness bắt đầu hoạt động. Nếu Pod vẫn không Ready, đọc **describe Pod** để thấy probe failed, missing Secret/ConfigMap, scheduling hoặc image pull errors.

**Không kết luận từ một dòng warning startupProbe** khi container cuối cùng Ready ổn định; mục tiêu là các probe hoạt động theo ngưỡng mà không restart không cần thiết.

## 8. Kiểm thử từ một Pod client trong cùng namespace

Để tránh phụ thuộc vào truy cập từ máy cá nhân qua NodePort/Ingress, tạo một Pod client rất nhỏ chỉ dùng trong namespace lab:

~~~bash
kubectl -n config-probe-lab run lab-client \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sleep 3600

kubectl -n config-probe-lab wait \
  --for=condition=Ready pod/lab-client --timeout=120s
~~~

Nếu image BusyBox bị chặn bởi registry hoặc Pod không schedule được, đọc Events; dùng image debug đã được tổ chức phê duyệt thay vì sửa bảo mật cluster.

### Gọi Service theo DNS

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

Kỳ vọng body có dạng:

~~~text
app=checkout-lab; message=Hello from ConfigMap v1
~~~

Từ một Pod ở cùng namespace, tên rút gọn **lab-api** được resolver mở rộng theo cấu hình DNS Pod để tìm Service. Có thể gọi FQDN **lab-api.config-probe-lab.svc.cluster.local** nếu cluster dùng domain **cluster.local**; cluster domain có thể được cấu hình khác.

### Đối chiếu Service với endpoint

~~~bash
kubectl -n config-probe-lab get service lab-api -o yaml
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o yaml
kubectl -n config-probe-lab get pods -l app=lab-api -o wide
~~~

**Service có ClusterIP không có nghĩa đã có backend khỏe.** EndpointSlice mô tả các Pod endpoint và điều kiện của chúng; khi readiness thất bại, những endpoint đó không được chọn cho lưu lượng mới theo đường Service thông thường.

### Kiểm tra trực tiếp đường probe của một Pod

Lấy IP một Pod từ **kubectl get pods -o wide**. Từ Pod client, có thể dùng:

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/startupz

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/healthz

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/readyz
~~~

**POD_IP** là placeholder cần thay. Việc gọi trực tiếp Pod IP phục vụ so sánh, nhưng có thể bị chặn bởi NetworkPolicy hoặc cơ chế datapath của cluster. Nếu service DNS hoạt động mà direct IP không hoạt động, xác định chính sách mạng và topology trước khi quy cho probe.

## 9. Thí nghiệm 1 — ConfigMap volume đổi, env chưa đổi

Đây là phần quan trọng nhất để phân biệt **env injection** và **mounted file**.

### Bước 1 — Tạo file lab-settings-v2.yaml

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: config-probe-lab
data:
  APP_NAME: "checkout-lab-v2"
  app.ini: |
    [app]
    mode = ready
    message = Message updated via ConfigMap volume
~~~

Áp dụng:

~~~bash
kubectl apply -f lab-settings-v2.yaml
kubectl -n config-probe-lab get configmap lab-settings
~~~

### Bước 2 — Đợi file được projected, thử lại

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

Trong một khoảng thời gian ngắn, kết quả từ các Pod có thể chưa đồng nhất vì **kubelet cập nhật projected volume theo chu kỳ**, có độ trễ cache/sync và hai Pod chạy trên node khác nhau. Lặp lại phép thử một cách vừa phải, quan sát log/event hoặc xem file sau khi cập nhật. Không giả định thay đổi có hiệu lực ngay khi API server xác nhận ConfigMap được sửa.

Khi projection đã tới Pod:

~~~text
app=checkout-lab; message=Message updated via ConfigMap volume
~~~

**Giải thích:** Python đọc **app.ini** từ mounted volume mỗi request, nên thấy thông báo mới. Nhưng **APP_NAME** được đưa vào environment lúc khởi tạo container, nên process đang chạy vẫn giữ giá trị **checkout-lab**. Thay ConfigMap **không tự tạo Deployment revision mới**, vì Pod template chưa đổi.

### Bước 3 — Kiểm tra giá trị env không nhạy cảm

Với một Pod được Deployment quản lý, có thể đọc **duy nhất APP_NAME** mà không in toàn bộ environment:

~~~bash
kubectl -n config-probe-lab exec deployment/lab-api -- \
  python -c 'import os; print(os.getenv("APP_NAME"))'
~~~

Lệnh **exec deployment/...** có thể chọn một trong các Pod; kết quả chỉ phản ánh Pod được chọn. Nếu vừa xảy ra rollout hoặc có Pod ở nhiều version, kiểm tra Pod name cụ thể.

**Không chạy printenv hay env không lọc** trong lab này vì container cũng có **API_TOKEN**.

### Bước 4 — Restart Deployment có kiểm soát để env cập nhật

~~~bash
kubectl -n config-probe-lab rollout restart deployment/lab-api
kubectl -n config-probe-lab rollout status deployment/lab-api --timeout=180s

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

Kỳ vọng sau rollout hoàn tất:

~~~text
app=checkout-lab-v2; message=Message updated via ConfigMap volume
~~~

**Bài học:** restart/rollout mới làm các container nhận lại env từ ConfigMap. Trong production nên quản lý việc kích hoạt rollout bằng **thay đổi Pod template có version, checksum annotation hoặc GitOps/controller có chủ đích**, không phụ thuộc vào người nhớ chạy restart thủ công. Đảm bảo capacity cho **maxSurge=1**, readiness và minReadySeconds khi rollout.

## 10. Thí nghiệm 2 — Readiness False nhưng liveness vẫn True

Mục tiêu là chứng minh khác biệt giữa **“ứng dụng còn sống”** và **“ứng dụng sẵn sàng nhận request”**.

### Bước 1 — Tạo file lab-settings-blocked.yaml

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: config-probe-lab
data:
  APP_NAME: "checkout-lab-v2"
  app.ini: |
    [app]
    mode = blocked
    message = Temporarily unavailable in lab
~~~

### Bước 2 — Chuyển mode thành blocked

~~~bash
kubectl apply -f lab-settings-blocked.yaml
kubectl -n config-probe-lab get pods -l app=lab-api -w
~~~

**Theo dõi và thoát lệnh -w** sau khi thu đủ bằng chứng. Vì file projected có thể cập nhật trễ, trạng thái không đổi tức thì. Khi cả hai Pod đã thấy **mode=blocked**, endpoint **/readyz** trả HTTP 503, dẫn đến readinessProbe thất bại sau ngưỡng cấu hình và Pod chuyển NotReady.

### Bước 3 — Xác nhận Service không còn backend Ready

~~~bash
kubectl -n config-probe-lab get deployment lab-api
kubectl -n config-probe-lab get pods -l app=lab-api -o wide

kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o yaml

kubectl -n config-probe-lab get events --sort-by=.lastTimestamp
~~~

Thử từ client:

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

**Kỳ vọng:** request qua Service thất bại khi không còn endpoint sẵn sàng. Thông báo có thể là connection refused, timeout hoặc lỗi từ datapath/proxy; **không có một HTTP status cố định do Service phải trả**.

### Bước 4 — Phân biệt với liveness

Dù các Pod bị đánh dấu **NotReady**, endpoint **/healthz** của tiến trình vẫn trả 200. Dùng một Pod IP thực đã ghi:

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/healthz
~~~

Đọc restart count:

~~~bash
kubectl -n config-probe-lab get pods -l app=lab-api \
  -o custom-columns='POD:.metadata.name,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount'
~~~

Không kỳ vọng restart count tăng **chỉ vì mode=blocked**. Nếu count tăng, đọc container lastState, Events và logs để tìm nguyên nhân khác. Tự động restart Pod trong lúc một phụ thuộc tạm lỗi có thể làm tăng tải và kéo dài khôi phục.

### Bước 5 — Khôi phục cấu hình ready

~~~bash
kubectl apply -f lab-settings-v2.yaml

kubectl -n config-probe-lab wait \
  --for=condition=Ready pod -l app=lab-api --timeout=240s

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

Sau khi projected volume cập nhật, **mode=ready** trở lại, Pod Ready và Service có endpoint khỏe. Lưu ý **kubectl rollout status** không phải phép kiểm tra duy nhất cho thay đổi ConfigMap không làm đổi Pod template/revision; trong thí nghiệm này **kubectl wait Pod Ready** và EndpointSlice phù hợp hơn.

**Bài học:** readiness điều khiển **tư cách tham gia phục vụ**, liveness điều khiển **restart container**, startup bảo vệ **giai đoạn khởi động**. Không dùng liveness để “thử khắc phục” mọi lỗi dependency.

## 11. Thí nghiệm 3 — Luân chuyển Secret giả và chiến lược cập nhật Pod

Trong sản phẩm thực, Secret nên đến từ một hệ thống quản lý bí mật với khả năng rotation, audit, phân tách quyền và phân phối an toàn. Thí nghiệm này chỉ dùng **token placeholder**, không phải phương pháp tạo/lưu credential thật.

### Bước 1 — Tạo file lab-secret-v2.yaml

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: config-probe-lab
type: Opaque
stringData:
  API_TOKEN: "LAB_ONLY_FAKE_TOKEN_V2"
~~~

**stringData** thuận tiện để viết demo nhưng là dữ liệu cleartext ở đầu vào và được chuyển thành dữ liệu Secret khi gửi API. Không lưu credential thật theo cách này trong repository, ticket hoặc terminal log. Với **server-side apply**, trường **stringData** có các hạn chế tương tác/ownership; dùng hệ thống secret management theo chuẩn của tổ chức.

### Bước 2 — Cập nhật Secret trong namespace lab

~~~bash
kubectl apply -f lab-secret-v2.yaml
kubectl -n config-probe-lab describe secret lab-credentials
~~~

Lệnh trên thay đổi API object Secret. **Các container đang chạy vẫn có giá trị API_TOKEN cũ** trong environment. Bởi ứng dụng demo chỉ kiểm tra token **có tồn tại** mà không hiển thị hoặc dùng giá trị token, kết quả HTTP trước/sau cập nhật **không thể chứng minh token đã được luân chuyển thành công**. Không thêm endpoint công khai để lộ token chỉ nhằm kiểm thử.

### Bước 3 — Làm mới process qua Deployment rollout

~~~bash
kubectl -n config-probe-lab rollout restart deployment/lab-api
kubectl -n config-probe-lab rollout status deployment/lab-api --timeout=180s

kubectl -n config-probe-lab get pods -l app=lab-api
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api
~~~

Các container mới được khởi tạo sẽ đọc lại Secret đã cập nhật theo tham chiếu **secretKeyRef**. Xác nhận bằng Pod start time, rollout và cơ chế kiểm tra credential với **dịch vụ test được cấp phép** nếu có; **không in token để đối chiếu**. Trong production, rotation còn cần thời gian credential cũ/mới cùng hợp lệ, readiness thực, rollback và khả năng thu hồi credential cũ sau khi toàn bộ workload đã chuyển đổi.

### Secret volume và subPath

Nếu thay vì env, Secret được mount qua volume không dùng **subPath**, kubelet có thể cập nhật file về sau. Ứng dụng phải đọc lại file hoặc có cơ chế reload. Nếu dùng **subPath**, không dựa vào khả năng hot projection. Trường hợp nào cũng cần xem consistency, quyền đọc, rotation window và thông báo lỗi khi Secret/secret manager không khả dụng.

### Vì sao không tự động xóa token cũ ngay?

Với hai replica có rolling update, một giai đoạn sẽ có **Pod cũ và Pod mới** chạy song song. Nếu token cũ bị thu hồi trước khi Pod cũ hoàn tất, các request đang xử lý có thể lỗi. Để tránh:

1. Phát hành token mới và bảo đảm phía dịch vụ phụ thuộc chấp nhận token mới.
2. Cập nhật Secret qua kênh được quản trị.
3. Rollout có kiểm soát, xác nhận Pod mới Ready và request thành công.
4. Đảm bảo toàn bộ replica đã rời token cũ.
5. Thu hồi token cũ theo chính sách, kiểm tra logs/metrics và cập nhật audit trail.

Nếu credential là token không thể dùng song song, thiết kế rotation cần quy trình riêng hoặc khả năng chấp nhận một cửa sổ gián đoạn; không suy đoán một lệnh **kubectl apply** là đủ.

## 12. Nâng độ khó: chọn requests/limits và probe theo workload thực

Mẫu lab dùng giá trị nhỏ để tiết kiệm capacity. Với ứng dụng thật, cần phân tích:

### 12.1. Tính từ hành vi tải

Giả sử backend có ba giai đoạn:

| Giai đoạn | Ví dụ đặc trưng | Ảnh hưởng đến cấu hình |
| --- | --- | --- |
| **Cold start** | Tải class, nạp cache, khởi tạo connection pool | Startup budget và readiness sau warm-up |
| **Steady state** | Request bình thường; CPU/memory ổn định | Requests phù hợp, giới hạn dựa trên load test |
| **Burst / failover** | Nhiều request khi mất một replica/node/zone | Headroom, HPA, giới hạn CPU, maxSurge và ngưỡng latency |

Requests quá thấp có thể cho phép scheduler **overcommit** tài nguyên so với mức dùng thực, dẫn tới contention. Limits quá thấp có thể tạo CPU throttling hoặc OOMKilled. Requests quá cao làm Pod Pending hoặc tăng chi phí dù ứng dụng dùng ít. Cần điều chỉnh theo metrics, load test và SLO, không sao chép giá trị từ bài lab vào production.

### 12.2. CPU limit và throttling

Khi một process muốn dùng nhiều CPU hơn quota trong chu kỳ CFS, cgroup có thể bị **CPU throttling**. Pod vẫn có thể Running/Ready nhưng request processing chậm, nhất là với workload latency-sensitive.

Chỉ số cần phối hợp:

- CPU usage theo core và so với request/limit.
- CFS throttling periods/time khi runtime/metrics có hỗ trợ.
- Request queue, p95/p99 latency, timeout và 5xx.
- HPA metric và số Pod đang Ready.

Không suy luận từ **một counter throttling** rằng toàn bộ dịch vụ suy giảm; so với SLI và phương án sizing. Một số tổ chức chọn không áp CPU limit cho workload cụ thể nhưng vẫn đặt requests và policy khác; quyết định phải xét multi-tenancy, fairness và yêu cầu platform.

### 12.3. Memory limit và OOMKilled

Memory limit nhỏ hơn working set/peak thực có thể dẫn tới kernel OOM kill ở cgroup container. Khi đó livenessProbe không phải nguyên nhân trực tiếp. Kiểm tra:

~~~bash
kubectl -n config-probe-lab describe pod POD_NAME
kubectl -n config-probe-lab get pod POD_NAME -o yaml
kubectl -n config-probe-lab logs POD_NAME -c api --previous --tail=100
~~~

Nếu container có **lastState.terminated.reason = OOMKilled**, phân tích memory usage, leak, cấu hình runtime và peak. **--previous** chỉ hữu dụng khi có instance container trước và log còn được giữ; không phải mọi lần restart đều còn đầy đủ lịch sử.

### 12.4. Ephemeral-storage và DiskPressure

Container image, logs, writable layer và emptyDir có lifecycle khác nhau. Trong manifest, **readOnlyRootFilesystem** và emptyDir nhỏ giúp hạn chế một số dạng ghi tạm, nhưng log vẫn tiêu thụ storage được node quản lý. Khi gặp **DiskPressure** hoặc Pod **Evicted**, kiểm tra **nodefs/imagefs/containerfs**, bytes/inodes, volume mountpoint và kubelet events; không tự xóa thư mục runtime/volume trên node.

### 12.5. Startup budget cho ứng dụng chậm

Với JVM, ứng dụng nạp model hoặc migration schema, startup có thể dài hơn nhiều so với Python demo. Nếu startupProbe quá gắt:

- Kubelet có thể restart container trước khi ứng dụng hoàn tất khởi động.
- Pod trở thành vòng CrashLoopBackOff do probe failure, dù ứng dụng có thể đã lên được nếu được chờ đủ lâu.
- Số replica Available giảm trong rollout, Service mất backend và Deployment có thể không tiến triển.

Cần đo cold-start trong điều kiện tài nguyên thật và đặt **failureThreshold × periodSeconds** theo ngân sách hợp lý, cộng thêm độ trễ probe và biến động runtime. Không tăng vô hạn: startup thật sự kẹt vẫn cần được phát hiện.

## 13. Chuỗi kiểm tra khi có sự cố

Thay vì thay toàn bộ probes, requests và Secret cùng lúc, dùng thứ tự giúp thu hẹp nguyên nhân.

~~~mermaid
flowchart TD
    A["Workload chưa phục vụ"] --> B{"Pod đã được schedule?"}
    B -->|Chưa| C["FailedScheduling: request, quota, taint, topology"]
    B -->|Rồi| D{"Container đã khởi tạo?"}
    D -->|Chưa| E["ImagePullBackOff / ConfigMap / Secret / volume errors"]
    D -->|Rồi| F{"startupProbe đạt?"}
    F -->|Không| G["Cold start, port/bind, timeout, startup budget"]
    F -->|Có| H{"readinessProbe đạt?"}
    H -->|Không| I["Mode/config/secret/dependency và HTTP response"]
    H -->|Có| J{"Service có endpoint và client gọi được?"}
    J -->|Không| K["Service selector, EndpointSlice, DNS, NetworkPolicy"]
    J -->|Có| L["Đo HTTP SLI, latency và throughput"]
    F --> M{"Container restart?"}
    M -->|Có| N["lastState, OOMKilled, liveness, process exit"]
~~~

### 13.1. Lệnh kiểm tra ban đầu

~~~bash
kubectl -n config-probe-lab get deploy,svc,pods -o wide
kubectl -n config-probe-lab get events --sort-by=.lastTimestamp
kubectl -n config-probe-lab describe deployment lab-api
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o yaml
kubectl -n config-probe-lab logs deployment/lab-api --tail=50
~~~

Chỉ chạy lệnh trên namespace lab. Nếu lỗi xảy ra trên một Pod cụ thể, **chọn đúng Pod name và container** khi đọc logs/events để đối chiếu mốc thời gian; đọc log một Deployment có nhiều replica có thể không cho toàn bộ bằng chứng.

### 13.2. Ma trận triệu chứng → giả thuyết

| Triệu chứng | Nguyên nhân ưu tiên | Bằng chứng |
| --- | --- | --- |
| **Pending** | CPU/memory/ephemeral-storage requests, quota, taint, topology | Pod Events, Node Allocatable |
| **CreateContainerConfigError** | Tham chiếu ConfigMap/Secret key sai hoặc thiếu | Describe Pod, env refs, namespace/key |
| **ContainerCreating kéo dài** | Image, volume, CNI sandbox hoặc runtime | Pod Events, node conditions |
| **ImagePullBackOff** | Registry, tag, credentials, DNS/TLS/egress, disk | Events và runtime messages |
| **Startup probe failed** | Ứng dụng chưa listen, sai port/path, budget ngắn | Events, logs, thời gian start |
| **Readiness False, container không restart** | Chưa đủ điều kiện phục vụ; lab mode=blocked | /readyz response, Pod Ready, EndpointSlice |
| **Liveness failed rồi restart** | Process không phản hồi/health path sai, timeout gắt | Events và restartCount |
| **OOMKilled** | Memory limit và footprint, leak/peak | lastState, metrics, kernel/runtime |
| **CPU cao, p99 chậm** | CPU throttling, thiếu capacity, ứng dụng nóng | CPU metrics, throttling, HTTP SLI |
| **Service DNS có IP nhưng timeout** | Không có backend Ready hoặc network policy/CNI | EndpointSlice, Service selector, direct Pod IP |
| **ConfigMap đã đổi nhưng APP_NAME cũ** | Env vars giữ giá trị lúc container tạo | ConfigMap new value, Pod start time, env key |
| **Secret đã đổi nhưng app vẫn dùng token cũ** | secretKeyRef qua env, chưa rollout/reload | Secret rotation timeline, Pod recreation, test auth an toàn |
| **Ứng dụng có log “started” nhưng 503** | /readyz 503, không nhất thiết liveness lỗi | Đọc config mode và condition, không in secrets |

### 13.3. Cách ra quyết định

- Nếu **Pod chưa start**, sửa manifest reference/quota/image trước khi chỉnh probe.
- Nếu **startup fail**, kiểm tra server có bind **0.0.0.0:8080** và thời gian warm-up; không chỉ tăng failureThreshold theo cảm tính.
- Nếu **readiness fail**, kiểm tra điều kiện ứng dụng và tác động tới Service. Không sửa thành endpoint luôn trả 200 chỉ để biến Pod thành Ready.
- Nếu **liveness fail**, xác định process có bị kẹt thật hay chỉ dependency bên ngoài lỗi; không restart hàng loạt để che sự cố.
- Nếu **saturation**, đo metrics và SLO, xác minh request/limit/HPA/Node Allocatable trước khi scale.
- Nếu **Secret/ConfigMap update không có hiệu lực**, phân biệt env snapshot với volume projection, ứng dụng reload và Pod rollout.

## 14. Góc nhìn an toàn: ServiceAccount, RBAC, Secret và bảo trì

### 14.1. ServiceAccount token có cần thiết không?

Python demo **không gọi Kubernetes API**, vì vậy Pod đặt:

~~~yaml
automountServiceAccountToken: false
~~~

Điều này tránh tự động mount token ServiceAccount vào Pod theo cấu hình này, giảm một con đường lộ credential. Nó **không ngăn** các cơ chế khác cấp quyền cloud nếu được cấu hình; phải xét workload identity, node identity, IAM và network access theo nền tảng.

### 14.2. Phân quyền Secret

RBAC Kubernetes áp dụng cho API resource Secret, nhưng một Pod có quyền mount Secret theo PodSpec và quyền deploy Pod trong namespace cũng có thể tiếp cận dữ liệu Secret thông qua workload được tạo. Vì vậy, **quyền tạo Pod/Deployment trong namespace có Secret** cần được xem xét theo blast radius, không chỉ quyền **get secrets**.

Với production:

- Phân nhóm workload theo namespace và security boundary hợp lý.
- Dùng secret manager/workload identity và quyền tối thiểu; tránh chia sẻ token giữa nhiều dịch vụ.
- Không đưa Secret vào ConfigMap, log, image layer hoặc Helm values không được bảo vệ.
- Cấu hình **encryption at rest** khi nền tảng hỗ trợ và kiểm tra quyền truy cập key.
- Kiểm toán thao tác thay đổi/đọc Secret phù hợp chính sách.
- Tách quyền tạo/cập nhật Secret và quyền vận hành ứng dụng nếu mô hình bảo mật yêu cầu.

### 14.3. An toàn trong rollout và gián đoạn

Deployment dùng hai replica, **maxUnavailable:0**, **maxSurge:1** để ưu tiên duy trì số Pod Available trong rollout bình thường. Nhưng:

- Node/zone chết bất ngờ vẫn có thể làm mất cả hai replica nếu phân bố không phù hợp.
- Cluster cần capacity cho Pod surge; nếu không, rollout có thể Pending.
- Readiness probe sai có thể đưa Pod chưa phục vụ được vào Service.
- PodDisruptionBudget giúp hạn chế một số **voluntary disruptions** qua Eviction API, không bảo vệ mọi lần Pod bị xóa hoặc node chết.
- Với kết nối dài, gRPC hoặc transaction, cần **graceful termination, connection draining và retry/idempotency** phù hợp; Python lab chưa triển khai đầy đủ.

Nếu ứng dụng phục vụ dữ liệu bền vững, backup/PVC/database và kế hoạch khôi phục là trách nhiệm riêng, không được suy ra từ việc Deployment có nhiều replica.

## 15. Bảng kết quả dự kiến để người học tự đối chiếu

Ghi kết quả thực tế, không chỉ đánh dấu lệnh chạy “thành công”.

| Bước thử | Desired state | Quan sát mong đợi | Kết luận kỹ thuật |
| --- | --- | --- | --- |
| Apply lab-stack | Deployment 2 replica | 2 Pod Ready, Service có endpoint | Controller và probes hoạt động |
| Gọi Service | / trả HTTP 200 | app=checkout-lab; message v1 | DNS/Service/Pod pipeline hoạt động |
| Đổi sang ConfigMap v2 | APP_NAME v2, app.ini v2 | message v2, **APP_NAME còn v1** trước restart | Volume projection khác env snapshot |
| Rollout restart | Pod tạo lại từ template | APP_NAME v2, message v2 | Env được nạp lại khi container mới khởi tạo |
| Đổi ConfigMap blocked | mode=blocked | Pod NotReady, EndpointSlice không còn backend Ready | Readiness kiểm soát traffic |
| Thử /healthz direct | HTTP 200 | Restart count không tăng do riêng readiness | Liveness khác readiness |
| Khôi phục ready | mode=ready | Pod Ready, Service trả HTTP 200 | Khả năng phục hồi không cần restart |
| Cập nhật Secret giả | Token mới trong Secret object | Container cũ không tự nhận env mới | Cần reload/rollout có kiểm soát |
| Rollout sau Secret change | Container mới | Deployment Ready trở lại | Cơ chế cập nhật Pod hoạt động; không tự chứng minh auth token mới |
| Cleanup | Không còn tài nguyên lab | Namespace đã xóa nếu do mình tạo | Không ảnh hưởng workload khác |

### Mẫu ghi nhận bằng chứng

~~~text
Environment/context:
Namespace:
Test timestamp (timezone):
ConfigMap resourceVersion:
Deployment generation/observedGeneration:
Desired/Ready/Available replicas:
Pod names + node + start time:
EndpointSlice ready endpoints:
Client request -> status/body:
Restart count trước/sau readiness failure:
Secret rotation timeline (không ghi giá trị token):
Events nổi bật:
Kết luận và giải thích:
~~~

**Không đưa Secret value vào bảng bằng chứng.** Việc lưu request/response cũng chỉ dùng nội dung không nhạy cảm của ứng dụng lab; trong production cần lọc PII và token.

## 16. Case study: cập nhật cấu hình thành công nhưng dịch vụ mất backend

Một nhóm triển khai **checkout-api** có ba replica và dùng ConfigMap để điều khiển trạng thái kết nối database. Khi phát hành cấu hình mới, người vận hành thay ConfigMap, nhưng:

- **Readiness** đọc một file mới và chuyển False do thiếu một tham số bắt buộc.
- **Liveness** cũng kiểm tra kết nối database, nên khi database chậm nó bắt đầu fail và restart container hàng loạt.
- Biến môi trường từ ConfigMap được thay trong API nhưng tiến trình cũ vẫn dùng cấu hình trước đó; các Pod trả kết quả không đồng nhất.
- Service còn DNS/ClusterIP nhưng số endpoint Ready giảm về 0, tạo HTTP 503 ở ingress.

### Điều tra theo lớp

1. Kiểm tra **kubectl get Deployment/Pod/EndpointSlice**: số replica tồn tại nhưng Ready thấp.
2. Đọc **Pod Events**: readiness failed hay liveness failed? Có OOMKilled hoặc image pull problem không?
3. Đối chiếu phương thức cấp cấu hình: **env snapshot** hay **volume projection**; ứng dụng có reload không?
4. Kiểm tra **kubelet probe budget**: startup đủ, liveness có đang phụ thuộc vào database chung và tạo restart storm không?
5. Xem **kubectl rollout history** và GitOps manifest: cấu hình mới có tạo Pod template revision hay chỉ sửa ConfigMap?
6. Chọn mitigation phù hợp: khôi phục ConfigMap/Secret key đúng, giảm điều kiện liveness không phù hợp, rollout có kiểm soát để đồng bộ env; không gỡ mọi probe để làm Pod Ready giả.
7. Xác minh **HTTP SLI, số endpoint Ready, database latency và restart count** trở lại ổn định.

### Hậu kiểm

- Định nghĩa schema và validation cho cấu hình bắt buộc; không apply file sai format vào production.
- Thiết lập **checksum/version annotation** trên Pod template hoặc cơ chế reload chuyên dụng đã kiểm thử.
- Đặt rõ **liveness không phụ thuộc mù quáng vào dependency ngoài**, readiness phản ánh khả năng phục vụ.
- Kiểm tra resource requests/limits và capacity cho rolling update, HPA, node failure.
- Bổ sung cảnh báo **endpoint Ready = 0**, HTTP 5xx, Deployment unavailable và probe failures với runbook liên kết.
- Dùng deployment staging hoặc canary để phát hiện cấu hình lỗi trước khi ảnh hưởng toàn bộ replica.

Sự cố này minh họa rằng **ConfigMap update hợp lệ ở API không đồng nghĩa ứng dụng đã áp dụng cấu hình đúng và phục vụ thành công**.

## 17. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
| --- | --- | --- |
| Đặt token thật vào ConfigMap hoặc Git YAML | Lộ credential, khó kiểm soát truy cập | Secret manager + Kubernetes Secret references, RBAC, encryption |
| Tưởng base64 trong Secret là encryption | Hiểu sai rủi ro lộ dữ liệu | Bảo vệ at rest/in transit và quyền đọc |
| Dùng **envFrom** rồi chờ thay ConfigMap tự cập nhật biến env | Process dùng cấu hình cũ | Rollout/restart hoặc chuyển sang reload từ volume khi phù hợp |
| Mount file qua **subPath** rồi chờ hot update | File không được làm mới như expected | Mount projected volume thông thường và ứng dụng reload |
| Không kiểm tra key bắt buộc của ConfigMap/Secret | Pod không start/không Ready | Validate schema, kiểm tra Events và reference |
| Dùng readiness làm liveness | Restart liên tục khi dependency lỗi | Tách khả năng nhận request khỏi sức khỏe process |
| Không có startupProbe cho app cold start dài | Bị liveness kill trước khi startup hoàn tất | Đo thời gian khởi động và đặt startup budget |
| Đặt readiness luôn trả 200 | Service có backend không phục vụ được | Readiness dựa trên khả năng xử lý request thật |
| Chọn liveness timeout quá ngắn | Restart do node tạm chậm | Chọn ngưỡng theo latency và điều kiện thực |
| Đặt memory limit quá thấp | OOMKilled và giảm backend | Đo working set/peak, phân tích memory |
| Đặt CPU limit quá chặt | CPU throttling làm latency xấu | So CPU throttle với SLI, sizing và policy |
| Đặt requests quá thấp | Node overcommit, Pod bị tranh chấp tài nguyên | Đo và đặt request thực tế |
| Đặt requests quá cao | Pending dù node usage thấp | Đọc Allocatable và requests đã đặt |
| Xem Pod Running là đủ | Pod có thể NotReady và không vào EndpointSlice | Kiểm tra Ready/Available và Service endpoints |
| Chỉ xem HTTP qua Service khi bị NotReady | Không tách được ứng dụng còn sống hay Service hết backend | Thử direct Pod IP/probe và đọc EndpointSlice |
| Cập nhật Secret rồi thu hồi token cũ ngay | Pod đang chạy vẫn dùng token cũ và có thể lỗi | Rotation window + rollout + kiểm chứng |
| Restart mọi Pod production để thử probe | Gây gián đoạn không cần thiết | Test trong namespace riêng và quan sát có kiểm soát |
| Chỉ kiểm tra kubectl rollout status | Không chứng minh SLO hoặc consistency | HTTP synthetic, metrics và kiểm chứng business flow |

## 18. Checklist hoàn thành bài thực hành

**Cấu hình và Secret**

- Đã phân biệt dữ liệu **không bí mật** và **bí mật**, không đưa token thật vào nguồn hoặc log.
- ConfigMap cấp được một env var và một file; đã chứng minh cập nhật projected volume có thể khác cập nhật env.
- Secret được tham chiếu bằng **secretKeyRef**, Pod không phải có quyền đọc Kubernetes API để truy xuất Secret thông qua kubelet.
- Biết khi nào phải dùng rollout/reload để cấp giá trị Secret mới và cách giữ rotation an toàn.

**Tài nguyên và scheduler**

- Deployment có CPU/memory/ephemeral-storage **requests và limits** hợp lý cho lab.
- Hiểu requests ảnh hưởng scheduling, còn limits ảnh hưởng throttling/OOM/eviction theo từng tài nguyên.
- Biết xem Node Allocatable, namespace quota và FailedScheduling trước khi tăng giới hạn.
- Hiểu vì sao cần capacity cho **hai replica + maxSurge** và ranh giới của autoscaling.

**Probe và Service**

- StartupProbe không restart app trong warm-up hợp lệ.
- ReadinessProbe chuyển NotReady khi cấu hình mode=blocked và trở lại Ready khi cấu hình được khôi phục.
- LivenessProbe tiếp tục thành công khi process sống; readiness failure đơn độc không bắt buộc restart container.
- Đã xem EndpointSlice và thử request từ Pod client, không chỉ nhìn Pod Running.
- Đã hiểu việc chuyển endpoints có độ trễ và không tự xử lý mọi kết nối đang tồn tại.

**Vận hành an toàn**

- Đã có output/bằng chứng cho từng thí nghiệm và giải thích đúng nguyên nhân.
- Đã thực hành thay đổi trong namespace riêng, không chỉnh sửa workload của người khác.
- Đã kiểm tra không in API_TOKEN ra log/báo cáo.
- Đã khôi phục readiness và kiểm chứng request thành công trước khi kết thúc.
- Đã ghi cách vận dụng vào production: image bất biến, secret manager, GitOps/versioned config, SLO, graceful shutdown, RBAC và backup khi có dữ liệu bền vững.

### Dọn dẹp lab

Khi đã hoàn tất, **chỉ xóa namespace nếu bạn là người đã tạo riêng namespace đó cho bài lab và xác nhận không còn tài nguyên cần giữ**:

~~~bash
kubectl -n config-probe-lab get all
kubectl -n config-probe-lab get configmaps,secrets

# Chỉ chạy khi chắc chắn toàn bộ namespace thuộc lab:
kubectl delete namespace config-probe-lab
~~~

Lệnh **kubectl get all** không liệt kê mọi loại resource (ví dụ ConfigMap, Secret, PVC hoặc CRD/CR), nên có lệnh bổ sung ở trên và cần hiểu quyền sở hữu namespace trước khi xóa. Các file YAML trên máy thực hành chỉ là artifact học tập; dọn hoặc lưu chúng theo quy định nội bộ, **không đưa Secret thật vào repository**.

**Kết luận:** một workload Kubernetes đáng tin cậy không chỉ cần chạy được container. Nó phải nhận **cấu hình đúng và bí mật an toàn**, có **requests/limits** phù hợp để được schedule và vận hành ổn định, đồng thời dùng **startup/readiness/liveness probes** để phản ánh chính xác lúc nào khởi động xong, lúc nào nhận traffic và lúc nào thực sự cần restart. Khi kiểm chứng cả trạng thái API, EndpointSlice, HTTP response và hành vi rollout, người vận hành có thể đưa ứng dụng về trạng thái mong muốn một cách an toàn, thay vì chỉ làm cho Pod có màu xanh.
