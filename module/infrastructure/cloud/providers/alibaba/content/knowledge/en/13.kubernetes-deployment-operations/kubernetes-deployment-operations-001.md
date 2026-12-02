# Đóng gói ứng dụng thành Deployment và StatefulSet trên Alibaba Cloud ACK

Khi chuyển ứng dụng lên **Alibaba Cloud Container Service for Kubernetes (ACK)**, cần trả lời hai câu hỏi khác nhau: **đóng gói chương trình thành container image như thế nào** và **chọn Kubernetes workload controller nào để duy trì ứng dụng**. Một API Spring Boot thường phù hợp với **Deployment** vì các replica có thể thay thế cho nhau. Một ứng dụng cần danh tính mạng và volume riêng cho từng replica có thể cần **StatefulSet**. Chọn nhầm controller có thể gây gián đoạn khi rolling update hoặc làm mất quyền truy cập tới dữ liệu sau khi Pod được thay.

Bài thuộc chương **Triển khai và vận hành Kubernetes** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung kết nối việc xây dựng và vận hành ứng dụng trên Alibaba Cloud với **ACK Managed**, **ECS node pools**, **Container Registry (ACR)**, **VPC**, **RAM/RBAC**, **OSS**, **RDS**, load balancing, quan sát, an toàn dữ liệu và chi phí.

> **Phạm vi và giả định:** bài sử dụng ACK Managed với Kubernetes version được Alibaba Cloud hỗ trợ; ví dụ tạo namespace **orders-lab** ở region Singapore. Registry hostname, image digest, database và resource IDs là **placeholder** và phải được thay trước khi chạy. Các lệnh ghi/xóa tài nguyên chỉ thực hiện trong cluster lab có quyền; không áp dụng trực tiếp cho production. Hành vi StorageClass, CSI, feature gate và chính sách lưu PVC tùy version/region, cần kiểm tra thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây dựng và gắn phiên bản **OCI container image** từ ứng dụng, đẩy image lên ACR và cấu hình ACK kéo image an toàn.
2. Phân biệt **Pod**, **ReplicaSet**, **Deployment**, **StatefulSet**, **Service**, **PVC/PV** và **StorageClass**.
3. Viết Deployment cho API stateless có resources, probes, Service, rolling update, security context và phân bố replica.
4. Viết StatefulSet có headless Service, ordinal hostname, **volumeClaimTemplates** và StorageClass thích hợp với ACK.
5. Hiểu **RollingUpdate, Recreate, OnDelete, partition, readiness, PDB, HPA** và các thao tác rollout/rollback.
6. Phân biệt **Pod bị thay**, **PVC được giữ** và **dữ liệu đã được nhân bản/backup**; không đánh đồng StatefulSet với database HA.
7. Chẩn đoán Pending, ImagePullBackOff, CrashLoopBackOff, VolumeAttachment, lỗi zone và ứng dụng Unhealthy.
8. Lập checklist triển khai production gồm IAM/RAM, secrets, image supply chain, networking, observability, backup và kiểm soát chi phí.

## 2. Trước khi viết YAML: ứng dụng của bạn có state gì?

**Deployment** và **StatefulSet** đều quản lý **tập hợp Pod mong muốn**, nhưng mỗi controller bảo đảm những thuộc tính khác nhau.

| Câu hỏi | Deployment | StatefulSet |
| --- | --- | --- |
| Các replica có thể thay thế nhau hoàn toàn? | **Có**, đây là tình huống điển hình | Không bắt buộc; thường có danh tính riêng |
| Pod name ổn định sau khi thay Pod? | **Không**, tên Pod/ReplicaSet có thể đổi | **Có**, ví dụ web-0, web-1 |
| Mạng ổn định theo từng replica? | Dùng Service chung; Pod IP có thể đổi | Có thể có DNS cố định theo ordinal qua **headless Service** |
| Từng replica cần PVC riêng? | Không tự tạo PVC riêng cho mỗi replica từ template | **volumeClaimTemplates** tạo PVC riêng |
| Thứ tự tạo/xóa Pod? | Controller tối ưu duy trì replicas, không bảo đảm thứ tự | **OrderedReady** mặc định hoặc **Parallel** theo yêu cầu |
| Rolling update | Thay ReplicaSet và Pods theo maxSurge/maxUnavailable | Cập nhật theo ordinal, thường từ số lớn xuống nhỏ |
| Có tự cấu hình replication dữ liệu? | **Không** | **Không** |
| Trường hợp phù hợp | Stateless API, web frontend, stateless consumer | Replica cần identity/disk riêng: broker, database tự quản, shard, hệ thống stateful |

**Quy tắc chọn nhanh:** nếu trạng thái dài hạn được lưu ở **RDS, OSS, Redis managed, NAS** và Pod API có thể bị xóa/tạo lại mà không mất nghiệp vụ, hãy bắt đầu với **Deployment**. Chỉ chọn **StatefulSet** khi các replica thực sự cần **identity ổn định, lưu trữ gắn riêng hoặc thứ tự khởi động/cập nhật**.

### 2.1 Sơ đồ quan hệ điều khiển

~~~mermaid
flowchart TB
  BUILD["Source code → Dockerfile → OCI Image → ACR"] --> DEV["Deployment"]
  BUILD --> STS["StatefulSet"]
  DEV --> RS["ReplicaSet"]
  RS --> APODS["orders-api Pod A/B/C có thể thay thế"]
  APODS --> SVC["ClusterIP Service → ALB Ingress"]
  STS --> BPODS["web-state-0, web-state-1 ổn định theo ordinal"]
  BPODS --> HEAD["Headless Service → Pod DNS"]
  BPODS --> CLAIM["PVC per ordinal"]
  CLAIM --> CSI["ACK CSI → Cloud Disk / NAS PV"]
  SVC --> DB["RDS / OSS / data services"]
~~~

**Kubernetes control plane** tiếp nhận manifest, lưu trạng thái, controller điều hòa số Pod, scheduler chọn node, kubelet chạy container. **ACK Managed** vận hành control plane nhưng nhóm ứng dụng vẫn chịu trách nhiệm **image, resources, storage, Service, readiness, quyền và dữ liệu**.

## 3. Chuẩn bị môi trường ACK và ACR

### 3.1 Điều kiện cần có

- ACK Managed cluster đã ở trạng thái sử dụng được, Kubernetes version còn hỗ trợ.
- Truy cập **kubeconfig** đã được cấp theo **RAM + Kubernetes RBAC**; chỉ thao tác trong namespace được ủy quyền.
- Worker ECS node pools có capacity phù hợp; VPC/vSwitch, CNI, security group, DNS và route tới registry/DB hoạt động.
- ACR repository riêng tư; có quyền push image từ CI và pull image từ ACK.
- Nếu làm StatefulSet với Cloud Disk, đã cài/kiểm tra **CSI components**, có StorageClass và đủ quota/dung lượng tại zone.
- Có chính sách logs/monitoring, budget và quy trình xóa tài nguyên lab an toàn sau khi thực hành.

Các lệnh **chỉ đọc** ban đầu:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace
kubectl get storageclass
kubectl get csidrivers
kubectl auth can-i create deployments -n orders-lab
kubectl auth can-i create statefulsets -n orders-lab
kubectl auth can-i create persistentvolumeclaims -n orders-lab
~~~

Nếu namespace chưa tồn tại, câu lệnh **can-i** có thể trả kết quả khác do quyền/namespace. Hãy xác minh context đúng cluster trước khi chạy bất kỳ lệnh **apply** nào.

### 3.2 Ảnh container và registry

**Alibaba Cloud Container Registry (ACR)** hỗ trợ lưu trữ và phân phối OCI images. Trình tự khuyến nghị:

1. Build từ **base image tin cậy**, phiên bản JDK tương thích.
2. Chạy test, kiểm tra software dependencies/CVEs và secret scan.
3. Gắn **version tag** và lưu **image digest sha256**; với production, pin digest trong release manifest.
4. Push lên ACR Enterprise Edition hoặc repository được tổ chức phê duyệt.
5. ACK kéo image qua **private VPC endpoint** nếu hỗ trợ, hoặc qua đường mạng được kiểm soát.
6. Lưu ImageId/digest, Git commit và manifest revision để audit/rollback.

Với **ACR Enterprise Edition**, ACK có **aliyun-acr-credential-helper** để kéo image bằng credentials tạm thời được quản lý, không cần tự nhập password cho từng Pod. Nếu không dùng được component, dùng **imagePullSecrets** được quản lý riêng. Không hardcode password registry/AccessKey vào Dockerfile hoặc Git.

**Lưu ý cập nhật 2026:** credential-free add-on có giới hạn về ACR Personal Edition cũ/mới và cross-region. Từ **28/05/2026**, cơ chế passwordless cho ACR Personal Edition yêu cầu cấu hình region khớp theo chính sách được công bố; không suy diễn rằng mọi registry ở mọi region đều có thể kéo không mật khẩu.

## 4. Đóng gói Spring Boot thành OCI image

Một container image nên có các thuộc tính: **reproducible build, ít dependency dư, chạy non-root, log ra stdout/stderr, nhận cấu hình từ môi trường**, không lưu trạng thái nghiệp vụ trên writable layer.

### 4.1 Ví dụ Dockerfile multi-stage

Giả sử project là Spring Boot dùng **Maven Wrapper**, Java 21 và có một executable JAR sau packaging.

~~~dockerfile
# Dockerfile minh họa, cần thay base image bằng digest đã phê duyệt.
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw && ./mvnw -B -ntp dependency:go-offline

COPY src/ src/
RUN ./mvnw -B -ntp package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/*.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**Điều kiện quan trọng:** wildcard JAR phải **chọn đúng một executable JAR**. Nếu Maven tạo nhiều file JAR, cấu hình artifact output cụ thể; bản thực hành này không giả định mọi Maven project tự build được. Nên có **.dockerignore** loại trừ .git, target, secret files và artifact không cần thiết. Trong production, pin base-image digest đã quét, kiểm soát quyền tải dependency và ưu tiên không ghi file vào system root.

### 4.2 Spring Boot health probes

Nếu dùng Spring Boot Actuator, triển khai các endpoint:

~~~properties
server.port=8080
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
management.endpoint.health.show-details=never
~~~

Các đường dẫn mặc định nếu không cấu hình management context path khác:

~~~text
GET /actuator/health/liveness   → 200 nếu JVM/app còn vận hành
GET /actuator/health/readiness  → 200 nếu app đã sẵn sàng nhận request
~~~

- **Liveness** dùng phát hiện process cần restart; tránh gắn phụ thuộc chung như RDS vào liveness khiến toàn bộ API restart theo khi DB tạm lỗi.
- **Readiness** phản ánh khả năng thực tế nhận request; nên có startup delay, kiểm soát dependency thiết yếu và không công khai chi tiết nội bộ.
- **Startup probe** cho ứng dụng Java cần warm-up: tránh liveness giết container khi còn build cache/migrate schema.

### 4.3 Build và push (các lệnh thay placeholder)

~~~bash
# Chạy trên workstation/CI đã được cấp quyền repo và daemon Docker.
docker build -t orders-api:1.0.0 .
docker run --rm -p 8080:8080 orders-api:1.0.0

# Đăng nhập ACR bằng phương thức tổ chức cho phép.
# Không đặt mật khẩu trực tiếp trong shell history.
# docker login <real-acr-registry>

docker tag orders-api:1.0.0 <real-acr-registry>/orders/orders-api:1.0.0
docker push <real-acr-registry>/orders/orders-api:1.0.0

# Trước production, kiểm tra digest và lưu release manifest.
docker image inspect <real-acr-registry>/orders/orders-api:1.0.0
~~~

Các hostname đặt trong dấu **<...>** chỉ là **placeholder**, không phải lệnh chạy nguyên xi. Hãy dùng địa chỉ ACR trả về trong Console và xác nhận repository/namespace đúng region. Một image đã push thành công không đảm bảo Pod sẽ pull được nếu **VPC network, RAM, registry authentication hoặc architecture mismatch**.

## 5. Deployment: chạy API không lưu state trên mỗi replica

**Deployment** là controller quản lý **ReplicaSets** và các Pods có thể thay thế, phù hợp cho Spring Boot API với session/data được tách sang Redis, RDS, OSS hoặc dịch vụ lưu trữ phù hợp.

Ví dụ đặt **orders-api** sau Service nội bộ, rồi ALB/Ingress kết nối tới Service. Không tạo public IP riêng cho từng Pod.

### 5.1 Namespace và ServiceAccount

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-lab
  labels:
    app.kubernetes.io/part-of: orders
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-lab
automountServiceAccountToken: false
~~~

ServiceAccount ở trên **không được quyền gọi Kubernetes API** theo mặc định, và **không tự cấp RAM quyền OSS**. Nếu ứng dụng cần truy cập OSS từ Pod, tích hợp **RRSA/workload identity** theo hướng dẫn ACK rồi điều chỉnh việc mount token cần thiết; không cấp role cluster-admin cho Pod.

### 5.2 Deployment manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-lab
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/version: "1.0.0"
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: api
          image: <real-acr-registry>/orders/orders-api:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "ack"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: password
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 512Mi
~~~

Đây là manifest **sát production nhưng cần điều chỉnh**: thay registry, chuẩn bị **Secret orders-db** bằng hệ thống secrets được duyệt trước khi deploy, cấu hình đúng kết nối DB, xác minh image có thể chạy non-root và quyền ghi /tmp. Có thể bỏ **DB_PASSWORD** nếu service không dùng RDS trong lab. **Không đưa mật khẩu thật vào Markdown/Git**. Nếu không có hai zone khả dụng, topology spread trong ví dụ là best-effort (**ScheduleAnyway**), không cam kết replica được phân bố 2 zone.

### 5.3 Service: một địa chỉ ổn định trước nhiều Pod

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders-lab
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Service **ClusterIP** cho tên DNS nội bộ:

~~~text
orders-api.orders-lab.svc.cluster.local:80
          → các endpoint Pod Ready
          → containerPort 8080
~~~

**Service không tự tạo endpoint public.** Để expose HTTP(S) ra Internet qua ACK, tích hợp **ALB Ingress Controller**, IngressClass/AlbConfig hoặc load balancer/service phù hợp theo tài liệu ACK; phải có certificate/TLS, security group, DNS và policy ingress. Đừng gắn NodePort/LoadBalancer vào mọi workload khi chỉ cần traffic nội bộ.

### 5.4 Tại sao không lưu file upload trong Deployment Pod?

Deployment có thể thay **orders-api Pod** bất kỳ lúc nào. Writable filesystem của container hoặc emptyDir **không bền vững sau Pod bị xóa**. Với ảnh, hóa đơn và file người dùng, lưu trên **OSS**; dữ liệu giao dịch trên **RDS**; session nếu cần dùng **Redis/managed cache**. Thêm PVC chung vào Deployment không tự giải quyết RWO, concurrency hoặc consistency, đặc biệt khi replicas ở nhiều node/zone.

## 6. Tạo, quan sát và rollback một Deployment

Sau khi đã thay placeholder và provision dependencies, triển khai trong cluster **lab**:

~~~bash
# Chạy khi đã xác nhận đúng kubeconfig context và namespace lab.
kubectl apply -f orders-namespace.yaml
kubectl apply -f orders-deployment.yaml
kubectl apply -f orders-service.yaml

kubectl -n orders-lab get deploy,rs,pods,svc -o wide
kubectl -n orders-lab rollout status deployment/orders-api --timeout=10m
kubectl -n orders-lab describe deployment orders-api
kubectl -n orders-lab get events --sort-by=.metadata.creationTimestamp
~~~

Kubernetes báo apply thành công chỉ có nghĩa **desired state được chấp nhận**, không bảo đảm image được pull, readiness thành công, ALB route đúng hoặc database hoạt động.

### 6.1 Cập nhật image và chiến lược RollingUpdate

Trong Deployment ví dụ:

- **replicas = 3**
- **maxUnavailable = 0:** không tự cho phép giảm số Pod Available dưới 3 trong quá trình rollout bình thường do controller.
- **maxSurge = 1:** được tạo thêm 1 Pod tạm thời, nên cần đủ capacity cho tối đa **4 Pods** trong lúc thay.
- **minReadySeconds = 10:** Pod Ready đủ 10 giây mới được tính Available.
- **progressDeadlineSeconds = 600:** nếu rollout không tiến triển trong 600 giây, Deployment có condition ProgressDeadlineExceeded; controller **không tự rollback** chỉ vì condition này.

Ví dụ chuỗi:

~~~text
v1: 3 Pods Available
      │ update image v2
      ▼
v2 Pod mới được tạo (surge 1)
      │ startup + readiness + minReadySeconds đạt
      ▼
1 Pod v1 cũ bị xóa có kiểm soát
      │ lặp 3 lần
      ▼
v2: 3 Pods Available
~~~

Nếu cluster **không còn quota/IP/vCPU**, v2 Pod có thể Pending, rollout tạm dừng. Hãy xử lý capacity đúng cách, không đơn giản hạ maxUnavailable hoặc bỏ readiness để chạy nhanh.

### 6.2 Rollout và rollback

~~~bash
# Những lệnh xem trạng thái (chỉ đọc).
kubectl -n orders-lab rollout history deployment/orders-api
kubectl -n orders-lab rollout status deployment/orders-api --timeout=10m
kubectl -n orders-lab get pods -l app=orders-api -o wide

# Thao tác thay đổi tài nguyên: chỉ dùng trong lab hoặc change được duyệt.
kubectl -n orders-lab set image deployment/orders-api \
  api=<real-acr-registry>/orders/orders-api:1.0.1

# Nếu bản phát hành lỗi, quay về template revision trước (nếu còn).
kubectl -n orders-lab rollout undo deployment/orders-api
~~~

Trong production, ưu tiên thay **manifest trong Git/Helm/GitOps** rồi rollout đồng bộ; nếu người vận hành dùng **kubectl set image** trực tiếp, lần GitOps reconcile tiếp theo có thể ghi đè. Rollback Deployment **chỉ khôi phục Pod template** trong lịch sử còn giữ, **không rollback schema/database migration**, object OSS hoặc side effects.

### 6.3 HPA và PDB có vai trò gì?

HPA theo CPU hoặc metric khác thay **replica count** của Deployment, trong khi node autoscaler cấp thêm ECS nodes khi scheduler thiếu capacity. HPA không tự tạo vCPU trên node.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api-hpa
  namespace: orders-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

**HPA** cần CPU metrics/metrics-server và requests. **PDB** giới hạn các **voluntary evictions** (ví dụ drain node) nhưng **không chặn mọi dạng lỗi bất ngờ và không phải bộ điều khiển của RollingUpdate**. Không để replica count trong GitOps liên tục đấu với HPA; cần thống nhất owner của trường replicas.

## 7. StatefulSet: danh tính, thứ tự và lưu trữ bền vững

**StatefulSet** quản lý các Pod có **ordinal** trong tên, ví dụ **web-state-0**, **web-state-1**. Khi Pod bị xóa và controller tạo lại, nó được gắn với **cùng ordinal và PVC tương ứng** thay vì nhận danh tính hoàn toàn mới như Deployment.

Ba đặc tính cốt lõi:

1. **Stable network identity:** Pod có tên ổn định và được nhận diện qua DNS từ một **headless Service**.
2. **Stable storage:** khai báo **volumeClaimTemplates** để tạo **một PVC riêng cho từng Pod** và mount lại PVC đó khi Pod được tạo lại.
3. **Ordered operations:** chế độ **OrderedReady** mặc định kiểm soát thứ tự tạo/xóa và cập nhật Pod; có lựa chọn **Parallel** cho một số trường hợp scale, nhưng không làm thay đổi bản chất dữ liệu.

**StatefulSet không tự thực hiện replication, leader election, failover database, quorum hoặc backup.** Nếu chạy hai database replicas mà không cấu hình giao thức replication/consistency của chính database thì vẫn có thể là **hai kho dữ liệu tách biệt**, không phải hệ thống HA.

### 7.1 Headless Service là gì?

Với Service thường có **ClusterIP**, người dùng ứng dụng truy cập một virtual IP và Kubernetes phân phối tới endpoints. **Headless Service** đặt **clusterIP: None** để DNS có thể trả các địa chỉ Pod tương ứng thay vì một địa chỉ ảo điều phối chung.

~~~text
StatefulSet: web-state
Headless Service: web-state
Namespace: orders-lab

Pod 0:
  Name: web-state-0
  DNS: web-state-0.web-state.orders-lab.svc.cluster.local

Pod 1:
  Name: web-state-1
  DNS: web-state-1.web-state.orders-lab.svc.cluster.local
~~~

Headless Service giúp một node tìm **peer cụ thể**, ví dụ replica database cần nói chuyện với một ordinal xác định. DNS record có thể chỉ được công bố khi Pod **Ready**, trừ khi dùng tùy chọn **publishNotReadyAddresses** theo nhu cầu bootstrap peer discovery. **Tên DNS ổn định không có nghĩa IP Pod bất biến**; Pod được tái tạo vẫn có thể nhận IP mới.

### 7.2 Đọc một StatefulSet manifest theo lớp

| Field | Mục đích | Hệ quả nếu sai |
| --- | --- | --- |
| **spec.serviceName** | Liên kết tới headless Service cho network identity | Tên DNS ordinal không đúng mong đợi |
| **spec.replicas** | Số Pod mong muốn | Số volume/PVC và chi phí có thể tăng |
| **spec.podManagementPolicy** | OrderedReady (mặc định) hoặc Parallel cho scale | Sai kỳ vọng về thứ tự khởi tạo |
| **spec.selector** | Nhận diện đúng các Pod thuộc StatefulSet | Selector/labels không khớp, controller không quản lý đúng |
| **spec.updateStrategy** | RollingUpdate hoặc OnDelete | Thay đổi image bị rollout ngoài ý muốn |
| **spec.volumeClaimTemplates** | PVC mẫu riêng cho mỗi ordinal | Không có disk bền vững hoặc không bind được |
| **storageClassName** | Chọn provisioner/disk tier, zone semantics | Pending, thiếu disk, lỗi attach |
| **accessModes** | Cách Pod/node sử dụng volume | Mount conflict, chọn sai sharing model |

## 8. Triển khai StatefulSet với Cloud Disk trên ACK

Để quan sát **PVC riêng và danh tính ổn định**, ta tạo **Nginx StatefulSet lab**. Đây là **demo cơ chế lưu trữ**, không phải database production hoặc hệ thống nhân bản nội dung. Mỗi Pod có một file index khác nhau trên ESSD; StatefulSet thay Pod thì file vẫn được giữ qua PVC của ordinal.

### 8.1 Chọn StorageClass trước khi tạo volume

Trong ACK, cloud disk được quản lý qua **CSI**. Một số StorageClasses thường thấy:

| StorageClass | Cơ chế điển hình | Lưu ý |
| --- | --- | --- |
| **alicloud-disk-topology-alltype** | Ưu tiên disk phù hợp với topology, dùng **WaitForFirstConsumer** | Thích hợp khi cluster có nhiều zone và cần giảm mismatch |
| **alicloud-disk-essd** | ESSD, thường PL1 | Cần kiểm tra disk inventory, dung lượng tối thiểu và zone |
| **StorageClass tự tạo** | Cho phép chọn type, zone policy, reclaimPolicy, binding mode | Phải xác minh cấu hình CSI/provisioner theo ACK version |

Theo tài liệu ACK ngày **27/08/2026**, **alicloud-disk-topology-alltype** là lựa chọn khuyến nghị trong tình huống đa zone vì cân nhắc placement trước khi cấp disk. ESSD mặc định có thể yêu cầu dung lượng tối thiểu **20 GiB**. Không lấy tên StorageClass mặc định trong ví dụ làm đảm bảo rằng nó tồn tại trên mọi cluster; chạy **kubectl get sc** trước.

Hai khái niệm thường bị nhầm:

- **VolumeBindingMode = WaitForFirstConsumer:** PVC có thể ở trạng thái **Pending trước khi Pod được schedule**; chưa chắc là lỗi. Scheduler chọn vị trí rồi CSI provision disk ở zone tương thích.
- **ReclaimPolicy = Delete/Retain:** quyết định điều gì xảy ra với PV/disk **khi PVC bị xóa**, không phải khi người dùng xóa Pod đơn lẻ. Cần kiểm tra PV thực tế.

**Cloud Disk thường có tính địa phương theo zone**. Nếu Pod từ zone A được xếp lại sang node zone B trong khi disk vẫn thuộc zone A, attach có thể thất bại. WaitForFirstConsumer giúp tránh mismatch lúc **tạo ban đầu**, nhưng không biến zonal disk thành volume có thể mount ở mọi zone sau sự cố. Muốn HA xuyên zone của dữ liệu, phải thiết kế **replication của ứng dụng hoặc storage có khả năng phù hợp**, không chỉ tăng replicas.

### 8.2 Headless Service và StatefulSet YAML

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-state
  namespace: orders-lab
spec:
  clusterIP: None
  selector:
    app: web-state
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web-state
  namespace: orders-lab
spec:
  serviceName: web-state
  replicas: 2
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: RollingUpdate
  selector:
    matchLabels:
      app: web-state
  template:
    metadata:
      labels:
        app: web-state
    spec:
      initContainers:
        - name: initialize-index
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              if [ ! -f /data/index.html ]; then
                printf 'Stateful pod %s\n' "$HOSTNAME" > /data/index.html
              fi
          volumeMounts:
            - name: data
              mountPath: /data
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          volumeMounts:
            - name: data
              mountPath: /usr/share/nginx/html
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: alicloud-disk-topology-alltype
        resources:
          requests:
            storage: 20Gi
~~~

**Giới hạn của manifest lab:**

- **busybox** và **nginx** image có thể phải tải qua Internet; cần NAT/registry mirror hoặc đẩy image đã kiểm thử lên ACR rồi thay tên. Pin digest và dùng non-root hardened image khi triển khai production.
- Init container chỉ tạo **index.html nếu file chưa tồn tại**, để minh họa tính bền vững. Mỗi Pod có **file/volume riêng**, không đồng bộ nội dung với Pod còn lại.
- Nginx demo dùng các quyền container mặc định để tránh đưa quá nhiều yêu cầu filesystem vào bài thử; **không lấy security context này làm chuẩn production**.
- Hai PVC cloud disk có thể phát sinh phí dù các Pod đang dừng. Mỗi PVC yêu cầu **20 GiB**, nên cần tối thiểu capacity lưu trữ cho **40 GiB** chưa tính snapshot và metadata.
- Nếu StorageClass nêu trên không tồn tại hoặc CSI không hỗ trợ trong cluster, phải sửa cho đúng StorageClass đã được quản trị viên phê duyệt.

### 8.3 Quan sát Pod, PVC và DNS

~~~bash
# Chỉ chạy ở namespace lab sau khi review manifest và chi phí disk.
kubectl apply -f web-statefulset.yaml

# Các lệnh chỉ đọc.
kubectl -n orders-lab get statefulset,services,pods,pvc -o wide
kubectl -n orders-lab get pod web-state-0 -o wide
kubectl -n orders-lab get pod web-state-1 -o wide
kubectl -n orders-lab get pvc
kubectl get pv
kubectl get storageclass alicloud-disk-topology-alltype -o yaml
kubectl -n orders-lab describe pod web-state-0
~~~

Nếu mọi thứ thành công, bạn sẽ thấy:

~~~text
web-state-0                  -> PVC data-web-state-0 -> một PV/cloud disk
web-state-1                  -> PVC data-web-state-1 -> một PV/cloud disk khác
Headless Service web-state   -> DNS tới các Pod được công bố
~~~

### 8.4 Chứng minh dữ liệu không mất khi Pod được thay

**Chỉ trong lab, có quyền thay đổi Pod:**

~~~bash
# Ghi dữ liệu vào volume của replica 0.
kubectl -n orders-lab exec web-state-0 -- \
  sh -c 'printf "Giá trị từ Pod 0 sau khi chạy\n" > /usr/share/nginx/html/index.html'

# Đọc lại dữ liệu.
kubectl -n orders-lab exec web-state-0 -- \
  cat /usr/share/nginx/html/index.html

# Xóa DUY NHẤT một Pod trong lab, StatefulSet controller sẽ tái tạo.
kubectl -n orders-lab delete pod web-state-0

# Đợi Pod mới cùng ordinal xuất hiện và Ready, rồi đọc lại.
kubectl -n orders-lab get pods -l app=web-state -w
kubectl -n orders-lab exec web-state-0 -- \
  cat /usr/share/nginx/html/index.html
~~~

Kết quả mong đợi: **Pod web-state-0 mới mount lại PVC data-web-state-0**, nội dung sửa vẫn còn nếu disk/PVC và việc attach hoạt động. Nếu script init luôn ghi đè index.html thì bài thử sẽ không chứng minh được persistence, vì vậy manifest đã tránh ghi lại file khi tồn tại.

**Đây không phải bài kiểm thử disaster recovery.** Nếu cloud disk bị xóa do chính sách ReclaimPolicy hoặc toàn zone mất khả năng phục vụ, việc tạo lại Pod có thể không cứu được dữ liệu. Muốn kiểm tra DR phải có snapshot/backup, replica ứng dụng ở zone khác và restore drill.

## 9. StatefulSet update, scale và lưu giữ PVC

### 9.1 RollingUpdate và OnDelete

| Chiến lược | Điều xảy ra | Khi nên dùng |
| --- | --- | --- |
| **RollingUpdate** (mặc định) | Controller thay Pod theo ordinal **từ lớn xuống nhỏ**, đợi Pod mới Running/Ready trước khi tiếp tục | Workload có thể cập nhật có kiểm soát và peer protocol hỗ trợ |
| **OnDelete** | Sửa Pod template **không tự thay Pod cũ**; người vận hành chủ động xóa từng Pod để nhận template mới | Cần quyết định thủ công thứ tự và thời điểm thay từng member |
| **Partitioned RollingUpdate** | Chỉ Pod có ordinal **≥ partition** nhận template mới | Canary ở một phần thành viên |

Ví dụ: StatefulSet có 3 Pod ordinal **0, 1, 2**, đặt **partition = 2** thì khi đổi image, chỉ Pod **2** được cập nhật; ordinal 0/1 vẫn dùng bản cũ. Để triển khai rộng hơn, sau khi kiểm thử chỉnh partition từng bước theo quy trình có phê duyệt. Nếu StatefulSet bị kẹt vì Pod mới không Ready, **việc chỉ sửa Pod template về phiên bản cũ có thể chưa tự cứu được Pod hỏng**; đôi khi cần xóa Pod ở trạng thái lỗi có kiểm soát sau khi sửa lỗi, theo hướng dẫn Kubernetes.

### 9.2 Scale-in không mặc định xóa PVC

~~~text
StatefulSet có 3 replica:
  web-state-0 -> data-web-state-0
  web-state-1 -> data-web-state-1
  web-state-2 -> data-web-state-2

Scale từ 3 xuống 2 (mặc định Retain):
  Pod web-state-2 bị xóa
  PVC data-web-state-2 vẫn được giữ

Scale trở lại 3:
  Pod web-state-2 có thể tái sử dụng PVC cũ.
~~~

**Mặc định, xóa StatefulSet hoặc scale-in không tự xóa PVC tạo từ volumeClaimTemplates.** Điều này bảo vệ dữ liệu nhưng cũng khiến **cloud disk tiếp tục tính phí** nếu không dọn dẹp.

Kubernetes hiện có **persistentVolumeClaimRetentionPolicy** để quy định khi **StatefulSet bị xóa** hoặc **scale-in**, PVC sẽ được **Retain/Delete**. Trường này ổn định ở Kubernetes **1.32+**, nhưng phải kiểm tra version/feature support của ACK. **Không tự bật Delete trong môi trường dữ liệu nghiệp vụ**; nếu PVC bị xóa và PV có ReclaimPolicy=Delete, underlying cloud disk có thể bị xóa không thể khôi phục nếu thiếu snapshot.

### 9.3 ReadWriteOnce khác ReadWriteMany

- **ReadWriteOnce (RWO):** volume có thể được mount read-write bởi **một node** tại một thời điểm; không phải bảo đảm chỉ có một Pod toàn cluster truy cập nếu các Pods nằm trên cùng node.
- **ReadWriteOncePod (RWOP):** giới hạn read-write theo **một Pod**, đòi hỏi version Kubernetes/CSI phù hợp; không mặc định thay RWO khi chưa kiểm tra hỗ trợ.
- **ReadWriteMany (RWX):** phù hợp với một số shared filesystems như **NAS** khi cần nhiều Pods mount; không coi ESSD Cloud Disk RWO tự hỗ trợ RWX.
- **emptyDir:** dữ liệu tồn tại theo **vòng đời Pod**, không bền vững khi Pod bị thay.
- **OSS:** object storage, không thay thế filesystem POSIX hoặc database transactional; sử dụng SDK hoặc CSI/mount theo tính năng và giới hạn thực tế.

**StatefulSet là cơ chế điều phối identity + volumes, không thay thế logic consistency của database**. Với MySQL/PostgreSQL/Redis production, ưu tiên dịch vụ **RDS/managed Redis** khi phù hợp; nếu tự chạy trên ACK phải có operator/replication, leader election, backup và DR.

## 10. Security, data và scheduling trong ACK

### 10.1 Container image và runtime

1. Dùng ACR repository private, scan CVEs, pin image digest; tránh dùng image tag **latest** trong production.
2. Ưu tiên image tối giản, chạy non-root, không yêu cầu privileged/hostPath nếu không cần.
3. Gán requests/limits hợp lý để tránh **OOMKilled** hoặc bị CPU throttling quá mức.
4. Gắn ServiceAccount theo workload, **RBAC tối thiểu**; runtime thường không cần quyền sửa Deployments/Secrets.
5. Tránh log password, token, signed URLs, thông tin khách hàng ra stdout; phân loại SLS logstore và retention.

### 10.2 Quyền truy cập OSS/RDS và secrets

| Nhu cầu | Cách tiếp cận | Không nên làm |
| --- | --- | --- |
| Pull private ACR image | Credential-free component/managed pull hoặc imagePullSecret được quản lý | Hardcode registry password trong Pod manifest |
| Truy cập OSS API | **RRSA/STS** hoặc workload identity phù hợp của ACK, RAM policy hẹp | Cấp AdministratorAccess cho node role của cả cluster |
| Mật khẩu RDS | Secret management/KMS/CSI integration hoặc Secret đã khóa RBAC | Đưa mật khẩu vào ConfigMap hoặc Dockerfile |
| Cấu hình không nhạy cảm | ConfigMap hoặc env vars | Gói URL môi trường production cố định vào base image |
| Kubernetes API | Namespace Role/RoleBinding, ServiceAccount | Gắn cluster-admin cho mọi Pod |

**Kubernetes Secret trong YAML không tự được mã hóa an toàn vì dùng Base64**; Base64 chỉ là encoding. Hãy dùng cơ chế quản lý secrets, encryption at rest, RBAC và audit theo cluster policy. Với RRSA, **không tắt service account token projection một cách máy móc**; cấu hình phải theo hướng dẫn add-on để ứng dụng nhận được danh tính tạm thời.

### 10.3 Network, zone và khả năng phục hồi

- Deployment ở **nhiều zone**: dùng topologySpreadConstraints/anti-affinity, node pools nhiều vSwitch; cần đủ resources mỗi zone.
- StatefulSet dùng **zonal disk**: Pod nên ở zone của disk; dùng StorageClass topology-aware; đánh giá **VolumeAttachment** và scheduler events khi reschedule.
- **RDS/OSS/NAS**: kiểm tra private endpoint, security group, DNS và egress; không mở public DB chỉ để giải quyết Pod kết nối lỗi.
- **NetworkPolicy** phụ thuộc CNI/ACK mode; không giả định mọi cluster đã kích hoạt enforcement.
- **ALB Ingress** là thành phần riêng; Service ClusterIP/headless không tự tạo public LB.

## 11. Vận hành: quy trình phát hành an toàn

### 11.1 Từ code tới production

~~~mermaid
flowchart LR
    G["Git commit"] --> B["CI build + tests"]
    B --> S["Image scan + sign"]
    S --> A["Push ACR + save digest"]
    A --> M["GitOps / Helm manifest update"]
    M --> R{"Workload type"}
    R -->|Stateless| D["Deployment RollingUpdate"]
    R -->|Stable identity/storage| ST["StatefulSet controlled rollout"]
    D --> O["Readiness + ALB + app monitoring"]
    ST --> P["PVC/peer state + backups + monitoring"]
    O --> V["SLO gates + finalize"]
    P --> V
~~~

### 11.2 Deployment release checklist

- [ ] Image được pin bằng digest hoặc tag phiên bản bất biến kèm attestation.
- [ ] CI tests, SAST/dependency scan, image vulnerability scan PASS.
- [ ] Manifest có resources, probes, ServiceAccount/RBAC và PDB khi phù hợp.
- [ ] Network/ACR pull/RDS/OSS connectivity đã kiểm tra.
- [ ] ALB health, CPU/memory, request success/p95/p99 và log alerts sẵn sàng.
- [ ] maxSurge có đủ capacity; maxUnavailable phù hợp SLO.
- [ ] Schema migration **backward compatible** với cả old/new app trong cửa sổ rolling update.
- [ ] Có bản manifest/image cũ để rollback và mục tiêu RTO đã thống nhất.

### 11.3 StatefulSet release checklist

- [ ] Có headless Service với **serviceName** trùng; Pod identity theo ordinal đúng.
- [ ] StorageClass, zone, binding mode, reclaim policy và CSI hoạt động.
- [ ] volumeClaimTemplates dùng size/accessModes đúng; kiểm tra phí disk/snapshot.
- [ ] Đã backup/restore thử dữ liệu, không chỉ export manifest.
- [ ] Rollout theo thứ tự không phá quorum/replication.
- [ ] Có runbook khi member mới không Ready và khi PVC không thể attach.
- [ ] Scale-in có quy tắc xử lý dữ liệu member bị giảm, tránh orphaned members hoặc mất shard.
- [ ] Không tự động xóa PVC sau scale-in khi chưa có approval.

### 11.4 Rollback không phải phép đảo ngược dữ liệu

**Rollback Deployment/StatefulSet** đưa image/template về trước, nhưng không đảo ngược:

- Database schema migration không tương thích.
- Dữ liệu đã viết theo schema hoặc định dạng mới.
- Các sự kiện đã gửi lên MQ, email đã gửi và giao dịch bên ngoài.
- PVC bị xóa, cloud disk đã bị reclaim.

Để rollback đáng tin cậy, chọn **expand-and-contract migrations**, backward compatibility, feature flags, data backup/restore và kế hoạch recovery riêng.

## 12. Giám sát, cảnh báo và xử lý lỗi

### 12.1 Dấu hiệu theo từng lớp

| Lớp | Tín hiệu quan sát | Hệ thống tham khảo |
| --- | --- | --- |
| Build và registry | Image digest, pull latency, vulnerability alerts | ACR, image scan, CI |
| Kubernetes scheduler | Pending, FailedScheduling, insufficient cpu/memory, taints | kubectl events, ACK console |
| Pod/containers | Waiting/Running/Terminated, OOMKilled, restart count | kubectl describe, kubelet, Prometheus |
| Deployment controller | desired/updated/available, ProgressDeadlineExceeded | kubectl rollout, Deployment conditions |
| StatefulSet controller | readyReplicas, currentRevision/updateRevision, ordinal progress | kubectl get/describe sts |
| CSI/Storage | PVC Pending/Bound, PV reclaim, attach/mount errors | CSI controller/node plugin, disk console |
| Networking | EndpointSlice, Service resolution, CNI, ALB/Ingress health | kubectl, ALB logs, DNS |
| Application | p95/p99 latency, HTTP 5xx, queue depth, DB errors | Managed Prometheus, SLS, APM |
| Billing | ECS nodes, ESSD GiB, snapshots, CLB/ALB, NAT, egress | Expenses and Costs, Cost Insights |

### 12.2 Lệnh chẩn đoán chỉ đọc

~~~bash
kubectl -n orders-lab get deploy,sts,rs,pods,svc,pvc -o wide
kubectl -n orders-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n orders-lab describe pod web-state-0
kubectl -n orders-lab describe deployment orders-api
kubectl -n orders-lab describe statefulset web-state
kubectl -n orders-lab logs deployment/orders-api --all-containers --tail=100
kubectl -n orders-lab rollout status deployment/orders-api --timeout=120s
kubectl -n orders-lab get pvc -o wide
kubectl get pv
kubectl get storageclasses
kubectl -n orders-lab get endpointslices
~~~

**Lưu ý:** đọc logs có thể làm lộ dữ liệu người dùng nếu ứng dụng log sai; không đưa logs/Secrets lên kênh công khai khi hỗ trợ sự cố. Lệnh xem PVC/PV có thể cần cluster-level RBAC.

### 12.3 Ma trận chẩn đoán thường gặp

| Lỗi | Nguyên nhân điển hình | Cách kiểm tra và xử lý |
| --- | --- | --- |
| **ImagePullBackOff** | Registry auth, sai image, không có NAT/private endpoint | Pod events, ACR permissions, image digest và node route |
| **CreateContainerConfigError** | Secret/ConfigMap thiếu key, env không hợp lệ | Describe Pod, tên Secret và namespace |
| **CrashLoopBackOff** | App crash, thiếu env, JVM OOM, liveness sai | Container logs, previous logs, exit code, heap |
| **Deployment ProgressDeadlineExceeded** | Pod mới Pending hoặc không đạt readiness | Describe Deployment/Pod, CPU/zone, readiness |
| **HPA không scale** | Thiếu CPU metrics/requests, metrics-server lỗi | Describe HPA, metrics adapter |
| **Pods Pending** | Node không đủ CPU/RAM, quota, taints, topology | FailedScheduling events, node allocatable |
| **PVC Pending** | StorageClass sai, chưa có consumer khi WaitForFirstConsumer | Get SC, describe PVC, scheduler |
| **FailedAttachVolume / Multi-Attach** | Disk gắn node khác hoặc zone không tương thích | Pod/PVC/PV topology, CSI events, ECS disk state |
| **StatefulSet update bị kẹt** | Pod ordinal cao lỗi readiness, peer cần quorum | Status CurrentRevision/UpdateRevision, logs, quy trình rollback theo thứ tự |
| **web-state-0 không resolve** | Headless Service/selector sai, Pod chưa Ready, DNS | Service name, EndpointSlice, CoreDNS, readiness |
| **Service có ClusterIP nhưng không có endpoints** | Selector/labels sai, Pods unready | Get pods --show-labels, get endpointslices |
| **Nội dung mất sau khi Pod bị thay** | Lưu vào emptyDir/container layer, PVC khác, init ghi đè | Kiểm tra mountPath, volume claim, init scripts |
| **Xóa StatefulSet nhưng tiền disk vẫn tăng** | PVC/PV giữ lại mặc định | Get PVC/PV, PV reclaim policy và hóa đơn ESSD |
| **Xóa PVC làm mất cloud disk** | PV có ReclaimPolicy Delete | Restore từ snapshot/backup nếu có; không retry delete khi chưa kiểm tra |

## 13. HA và Disaster Recovery: tách trách nhiệm workload với dữ liệu

**Deployment nhiều replica** tăng khả năng chịu lỗi ứng dụng khi có đủ node/zone. Nhưng DB/OSS nếu cùng region hỏng vẫn có thể ảnh hưởng toàn bộ API. **StatefulSet nhiều replica** chỉ tạo các Pod có identity/PVC riêng, không tự đảm bảo đồng bộ dữ liệu.

### 13.1 Những lớp cần dự phòng

~~~mermaid
flowchart TB
    Client["Client"] --> LB["ALB"]
    LB --> A["API Deployment Pod A - Zone A"]
    LB --> B["API Deployment Pod B - Zone B"]
    A --> RDS["RDS Managed HA"]
    B --> RDS
    JOB["StatefulSet member 0"] --> VOL1["PVC/Disk 0 Zone A"]
    JOB2["StatefulSet member 1"] --> VOL2["PVC/Disk 1 Zone B"]
    JOB <-. "Chỉ khi app có replication" .-> JOB2
    RDS --> BK["Backup/DR policy"]
    VOL1 --> SNAP["Snapshots / restore tests"]
    VOL2 --> SNAP
~~~

- **Application HA:** Deployment replicas, spread zone, readiness, graceful termination.
- **Storage HA:** RDS/managed storage theo SLA và backup; nếu tự chạy replicated database cần protocol/quorum.
- **Disk snapshots:** bảo vệ khỏi một số mất dữ liệu, **không thay application-consistent backup** nếu dữ liệu đang ghi liên tục.
- **Disaster recovery:** region dự phòng, image/manifests có thể tái tạo, dữ liệu nhân bản/restore và kế hoạch DNS failover với RPO/RTO đo được.

### 13.2 Chiến lược PVC và backup

1. Xác định dữ liệu cần giữ và **RPO/RTO**.
2. Chọn StorageClass với **reclaimPolicy** có chủ đích; backup snapshot đúng disk và lịch.
3. Khi app cần consistency, phối hợp **quiesce/application-level backup** thay vì chỉ snapshot giữa transaction.
4. Lưu manifests, phiên bản image, chart/values, secrets references và restore instructions trong Git/secret manager thích hợp.
5. Diễn tập restore một PVC vào **cluster lab riêng**; đo thời gian mount, recovery và kiểm chứng dữ liệu.

## 14. Mô hình chi phí và hạn mức mở rộng

Một số khoản bị bỏ quên khi chuyển từ một ECS đơn lẻ sang ACK:

| Hạng mục | Deployment | StatefulSet |
| --- | --- | --- |
| ACK cluster fee | Theo edition (ví dụ ACK Managed Pro) | Tương tự |
| Worker compute | ECS node hours hoặc ECI/ACS compute tùy mode | Tương tự |
| Image registry | ACR repository/storage/pull theo gói | Tương tự |
| Data disk | Có thể không cần PVC cho stateless API | **PVC riêng/ordinal** có thể cấp ESSD mới và tính phí |
| Load balancer | ALB/CLB/NLB, listeners, traffic | Có thể cần Service/Ingress riêng |
| Network | NAT/EIP/public egress/cross-zone/region | Tương tự, có thể phát sinh replication |
| Observability | Managed Prometheus, SLS, tracing | Metrics cho disk/quorum/replication tăng |
| Backup | RDS/OSS/snapshots theo data services | PVC snapshots/application backup |

### 14.1 Dự toán minh họa

~~~text
Group Deployment:
  3 replica requests × 250m CPU = 750m CPU đã request
  3 replica requests × 512 MiB = 1,5 GiB memory đã request

StatefulSet lab:
  2 replicas × 20 GiB ESSD PVC = 40 GiB disk đã provision

Không thể tính tiền worker ECS bằng cách nhân requests với một đơn giá Pod:
  ECS node pool được tính theo instance type/hours,
  hoặc container serverless theo quy tắc vCPU-memory của ECI/ACS.

TCO_month ≈ ACK management + worker compute + disk/PVC/snapshot
          + ACR + ALB/NAT/EIP + egress + logs/monitoring
          + các dịch vụ RDS/OSS phụ trợ.
~~~

**40 GiB PVC không có nghĩa 40 GiB dữ liệu đã thực sự ghi**. Cloud disk được provision theo dung lượng yêu cầu và tính phí theo chính sách loại disk. StatefulSet scale xuống 0 **không mặc định xóa PVC**, nên chi phí lưu trữ có thể còn. Giám sát **PVC requests, actual filesystem usage, PV reclaim policy, snapshot retention và orphaned disks**.

### 14.2 Quota/capacity

- ECS instance inventory theo zone/instance family; không phải node nào cũng đủ disk/ENI.
- VPC/vSwitch IP và Pod IP quota (Terway/CNI mode).
- ESSD storage inventory và disk attach limits.
- Namespace ResourceQuota, LimitRange và scheduler resources.
- ACR image pull throughput, public NAT/egress và image caches.
- Kubernetes API quota/ACK control-plane throughput, rất nhiều Pod/PVC mới có thể tăng load controllers.

## 15. Bài thực hành tổng hợp

**Bối cảnh:** nhóm xây API đơn hàng **orders-api** trên ACK Managed tại Singapore; API dùng **RDS** để lưu giao dịch và **OSS** để lưu hóa đơn. Nhóm còn một worker ghi dữ liệu cục bộ cần identity và cloud disk riêng từng replica. Các bài lab được thực hiện trên account/cluster đã được phê duyệt.

### Phần A — Containerize và Deploy

1. Từ project Spring Boot Java 21, tạo image bằng Dockerfile multi-stage; bảo đảm chỉ có **một executable JAR**, không có secrets.
2. Test container locally ở port 8080, kiểm tra **liveness/readiness**.
3. Push version image lên ACR; lưu **tag, digest, commit**.
4. Chuẩn bị **Namespace, ServiceAccount, Secret** và manifest Deployment 3 replica.
5. Chạy apply trong **orders-lab**, xác nhận 3 Pods Ready, Service ClusterIP có endpoints và app giao tiếp được RDS (nếu dùng).
6. Tạo version 1.0.1 và RollingUpdate. Ghi số Pod Available khi maxSurge=1/maxUnavailable=0.
7. Mô phỏng readiness fail ở một Pod trong lab; quan sát rollout condition, sau đó rollback image theo quy trình.

### Phần B — StatefulSet và Persistent Storage

8. Kiểm tra **StorageClass CSI** có hỗ trợ topology-aware dynamic provisioning và phí.
9. Tạo headless Service + StatefulSet hai replica và quan sát tên **web-state-0, web-state-1**.
10. Xác minh PVC **data-web-state-0** và **data-web-state-1** gắn với hai PV/disk riêng.
11. Ghi một giá trị vào file trên PVC của web-state-0; xóa **chỉ Pod 0 ở lab**, rồi đọc lại file.
12. Giải thích vì sao **cùng ordinal + PVC** được giữ nhưng **Pod IP** có thể đổi.
13. Chuyển image StatefulSet theo RollingUpdate; quan sát thứ tự ordinal lớn → nhỏ và trạng thái khi một Pod không Ready.
14. **Không xóa PVC thật** để làm thí nghiệm nếu chưa có snapshot/backup và quyền phê duyệt. Mô tả hiệu lực của Retain/Delete và ReclaimPolicy trên giấy.

### Phần C — Thiết kế production

15. Thiết kế HA cho Deployment ở hai zone với PDB, readiness, ALB, RDS HA và OSS private.
16. Với StatefulSet mang dữ liệu giao dịch, nêu thêm replication/quorum, leader election, backup và DR; không nói “2 PVC = database HA”.
17. Lập ma trận lỗi **ImagePullBackOff, Pending, FailedAttachVolume, CrashLoopBackOff, 502 từ ALB**, gắn từng lỗi với tầng điều tra.
18. Lập dự toán chi phí bao gồm **ACK, ECS/ECI, ACR, 2×20 GiB ESSD, snapshots, ALB, NAT, SLS**.

### Đáp án kiểm tra nhanh

- **Deployment** phù hợp API stateless; data phải nằm ở RDS/OSS/managed storage.
- **StatefulSet** cho stable Pod names và PVC per ordinal; dữ liệu giữa các PVC độc lập trừ khi ứng dụng có cơ chế replication.
- **maxSurge=1**, 3 replica nghĩa là có thể tăng tạm lên tối đa 4 Pods trong rollout; **maxUnavailable=0** yêu cầu duy trì ít nhất 3 Available Pods khi rollout có điều kiện bình thường.
- **Pod Ready** không đồng nghĩa end-to-end transactions thành công; cần ALB/app metrics và kiểm tra DB.
- **RWO** giới hạn theo node; không tự biến Cloud Disk thành shared RWX.
- **Deleting StatefulSet/scale-in** mặc định giữ PVC. **Deleting PVC + PV ReclaimPolicy=Delete** có thể xóa cloud disk.
- **WaitForFirstConsumer** giúp chọn disk theo zone của Pod lúc scheduling đầu tiên, không bảo đảm disk di chuyển qua mọi zone.
- **Rollback image** không rollback schema/data đã ghi; cần phương án migration và backup độc lập.

## 16. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Deployment phù hợp cho mọi ứng dụng.” | Workload cần stable identity/per-Pod PVC hoặc startup order có thể cần StatefulSet |
| “StatefulSet tự bảo đảm database HA.” | Không tự cấu hình replication/quorum/backups |
| “Pod có tên cố định thì IP cũng cố định.” | Pod IP có thể đổi; DNS ordinal trỏ tới endpoint phù hợp |
| “Headless Service cung cấp load balancing giống ClusterIP.” | Nó hỗ trợ DNS theo Pod; cần Service/LB khác nếu muốn phân tải client |
| “PVC Pending luôn là lỗi.” | Với WaitForFirstConsumer, Pending trước khi Pod scheduled có thể là kỳ vọng |
| “RWO có nghĩa chính xác một Pod được mount.” | RWO là ràng buộc node; RWOP là cơ chế per-Pod tùy CSI/version |
| “Tăng replica StatefulSet tự đồng bộ dữ liệu.” | Mỗi ordinal có PVC riêng; đồng bộ là trách nhiệm của ứng dụng |
| “Xóa Pod sẽ xóa dữ liệu cloud disk.” | PVC thường được giữ, trừ các trường hợp xóa/retention policy khác |
| “Xóa StatefulSet sẽ tiết kiệm phí disk.” | PVC/PV/cloud disk có thể còn tồn tại và tiếp tục thu phí |
| “Bỏ readiness giúp deploy ổn định.” | Trái lại, có thể đưa Pod lỗi vào Service/ALB |
| “Kubernetes Rollout undo cứu được mọi migration.” | Chỉ xử lý workload template, không hoàn tác thay đổi dữ liệu |
| “HPA tăng replicas là đã tăng compute.” | Pod cần node/virtual compute thực; có thể Pending vì thiếu resources |

## 17. Tài liệu chính thức và phạm vi kiểm chứng

Những tài liệu sau hỗ trợ lựa chọn controller, storage, pull image và vận hành đến **11/2026**. Tham số YAML, version Kubernetes/CSI, giá và feature support phải được đối chiếu với cluster/region của bài thực hành.

- [Alibaba Cloud ACK — Workload types](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/deploying-workloads/) — lựa chọn Deployment/StatefulSet/DaemonSet/Job/CronJob.
- [Alibaba Cloud ACK — Create a stateless Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment) — Console, kubectl, image, probes và resources.
- [Alibaba Cloud ACK — Create a stateful application with StatefulSet](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-a-statefulset-to-create-a-stateful-application-1) — Headless Service, StatefulSet.
- [Alibaba Cloud ACK — Configure cloud disk persistent storage for StatefulSets](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-a-statefulset-to-support-persistent-storage) — volumeClaimTemplates, PVC per ordinal, persistent data.
- [Alibaba Cloud ACK — Use dynamic volumes and Cloud Disk](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-dynamically-provisioned-disk-volumes) — CSI, WaitForFirstConsumer, reclaimPolicy, cleanup.
- [Alibaba Cloud ACR — Deploy container images to ACK](https://www.alibabacloud.com/help/en/acr/getting-started/use-acr-images-to-deploy-applications-in-other-cloud-products) — ACR image lifecycle và ACK.
- [Alibaba Cloud ACK — Password-free ACR image pulling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image) — aliyun-acr-credential-helper, imagePullSecrets.
- [Alibaba Cloud ACR — Cross-account image pulling](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts) — identity và network khi image/ACK khác account.
- [Alibaba Cloud ACR — Change to Personal Edition cross-region passwordless pulls](https://www.alibabacloud.com/help/en/acr/product-overview/product-change-announcement-on-change-of-personal-edition-secret-free-function-mechanism-of-container-mirroring-service) — hiệu lực 28/05/2026.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) và [RollingUpdate](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/) — ReplicaSets, maxSurge/maxUnavailable, rollout.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — ordinal, OrderedReady, headless, retention policy và partitioned updates.
- [Kubernetes — PersistentVolumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) và [StorageClasses](https://kubernetes.io/docs/concepts/storage/storage-classes/) — PVC binding/access modes, reclaim.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/), [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) và [PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/) — readiness, availability và capacity.
