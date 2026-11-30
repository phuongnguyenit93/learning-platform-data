# Di chuyển container và cấu hình sang Alibaba Cloud ACK

## 1. Bối cảnh và mục tiêu bài học

Một ứng dụng có thể đang chạy bằng Docker Compose trên máy ảo, container trên ECS, một Kubernetes cluster tự quản hoặc một hệ thống triển khai nội bộ. Khi chuyển sang **Alibaba Cloud Container Service for Kubernetes (ACK)**, nhóm không chỉ thay nơi chạy image: còn phải chuyển **cấu hình, danh tính, kết nối mạng, dữ liệu bền vững, cách triển khai, giám sát và quy trình vận hành**. Nếu bỏ sót một phần, pod có thể báo `Running` nhưng khách hàng vẫn không truy cập được API, file người dùng bị mất hoặc một tác vụ nền chạy trùng.

Bài thuộc chương **Di chuyển hệ thống lên Alibaba Cloud** của module `CLOUD_PROVIDERS_ALIBABA`. Toàn bộ module giúp người học xây dựng, bảo vệ, vận hành và tối ưu ứng dụng trên Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu tới container, serverless, sự kiện, giám sát và chi phí. Trong bài này, ACK là môi trường đích cho workload container; **dịch chuyển an toàn** là kết quả cần đạt, không phải chỉ chứng minh có thể tạo Deployment.

Sau bài học, người học có thể:

1. Đánh giá khả năng di chuyển từ Docker/ECS/Compose hoặc Kubernetes tự quản sang ACK.
2. Tách và lập kế hoạch cho các lớp **container image, Kubernetes workload, configuration, secret, network/ingress, storage, dữ liệu và CI/CD**.
3. Chọn cách quản lý image trên Alibaba Cloud Container Registry (ACR), cấu hình cluster ACK, node pool, CNI, CSI, RAM/RBAC.
4. Chuyển biến môi trường và file cấu hình sang **ConfigMap**, quản lý bí mật riêng bằng Secret/secret manager và RAM role cho pod qua RRSA khi phù hợp.
5. Tạo manifest Deployment, Service và Ingress, kiểm tra probes, resource limits, mở rộng và phân quyền.
6. Thiết kế di chuyển dữ liệu RDS/OSS/PV với backup, đồng bộ tăng dần, kiểm tra tính nhất quán và rollback.
7. Lập kế hoạch cutover, đo RPO/RTO, kiểm thử trước/sau chuyển traffic, bảo vệ SLO và kiểm soát chi phí.

**Tình huống xuyên suốt:** hệ thống `commerce` có API Spring Boot `order-api` đang chạy trong Docker trên ECS; ứng dụng kết nối MySQL và lưu hóa đơn trên một thư mục của máy. Đích là ACK managed cluster, image ở ACR, dữ liệu có hệ thống quản lý riêng trên ApsaraDB RDS và OSS, API được công bố qua ALB Ingress. Tên tài nguyên, region và các ID trong bài là ví dụ; luôn thay theo môi trường được phép.

## 2. Hiểu phạm vi di chuyển và mức độ thay đổi

### 2.1. Container portability không đồng nghĩa application portability

OCI/Docker image có thể được đẩy sang ACR và kéo về ACK mà không đổi code trong nhiều trường hợp. Nhưng việc chạy được process trong container chưa chứng minh ứng dụng sẵn sàng vì những phụ thuộc ngoài image:

| Thành phần ở nguồn | Câu hỏi cần trả lời | Đích trên ACK/Alibaba Cloud |
| --- | --- | --- |
| Docker image | Kiến trúc CPU, runtime, tag, entrypoint có phù hợp? | ACR repository, image digest, ACK container |
| `docker-compose.yml` hoặc scripts | Bao nhiêu process, replicas, health check, startup order? | Deployment/StatefulSet/Job/CronJob, Service |
| Environment variables | Cái nào là config, cái nào là secret? | ConfigMap, Kubernetes Secret hoặc secret manager |
| Local bind mount | Thư mục chứa dữ liệu bắt buộc hay cache tạm? | CSI PV/PVC, NAS, OSS hoặc chuyển sang DB/object storage |
| MySQL container/DB cũ | RPO, schema, version, transaction, lượng dữ liệu? | ApsaraDB RDS hoặc DB riêng đã kiểm thử |
| Port publishing | Có reverse proxy, TLS, public IP, domain? | Service, Ingress/ALB, DNS, TLS |
| Docker network | Đường gọi tới DB/cache/payment API? | VPC/vSwitch, pod/service CIDR, security group, network policy |
| Cron trên host | Có job nền tạo side effect không? | Kubernetes CronJob/Job, scheduler có kiểm soát |
| Registry credential | ACK kéo private image bằng quyền nào? | ACR password-free helper hoặc `imagePullSecrets` |
| IAM/secret | Credential cloud có đang nằm trong image/host? | RAM/RRSA/STS, KMS hoặc secret manager |
| Logs và metrics | Trước đây đọc log file hoặc host metrics? | SLS, ARMS, CloudMonitor và ACK events |
| CI/CD | Lệnh SSH vào máy hoặc `docker-compose up`? | Build/push image, Helm/Kustomize, GitOps/rollout |

### 2.2. Ba nguồn di chuyển phổ biến

**A. Docker hoặc Docker Compose trên một/nhiều ECS.** Phải chuyển định nghĩa process sang Kubernetes resource, tìm dữ liệu nằm trong writable layer/bind mount, bỏ giả định một host có IP cố định. Thứ tự `depends_on` không tương đương readiness giữa các dịch vụ.

**B. Kubernetes tự quản/on-premises.** Có thể tái sử dụng nhiều manifest, Helm chart và policy. Nhưng phải đánh giá API versions, storage provisioner, ingress controller, CRDs, cloud load balancer integration, CNI, CSI, RBAC, namespace, cluster add-ons và khác biệt giữa các Kubernetes versions.

**C. Container platform khác hoặc nhiều cluster.** Cần export cấu hình theo phương pháp được hỗ trợ rồi chuyển sang biểu diễn Kubernetes khai báo. Không mặc định công cụ migration có thể chuyển toàn bộ features của nền tảng nguồn sang ACK một-một.

### 2.3. Chọn chiến lược

| Phương án | Khi phù hợp | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Rehost container** | Image đã phù hợp, app stateless, ít phụ thuộc host | Di chuyển nhanh, ít sửa code | Mang theo cấu hình lỗi/secret, phụ thuộc filesystem |
| **Replatform** | Muốn dùng ACK/RDS/OSS/ACR, app cần thay cách lưu config/data | Tăng vận hành tự động, tách trách nhiệm | Phải kiểm thử dependency và data migration |
| **Refactor một phần** | Ứng dụng cần externalize session, queue, local files | Giảm rủi ro khi scale/rollback | Thay đổi nghiệp vụ, cần contract tests |
| **Parallel run + cutover** | Cần rollback nhanh và kiểm thử traffic thực | Có môi trường đích sẵn sàng trước switch | Tốn tài nguyên đôi, phức tạp đồng bộ data |
| **Backup/restore cluster** | Kubernetes tự quản có khả năng backup/restore tương thích | Tận dụng Kubernetes resources/PV backups | Hạn chế CNI/CSI/version/add-on, phải kiểm tra restore |

Không cố “lift-and-shift” các dữ liệu ghi trên local disk sang một Deployment stateless rồi scale thành nhiều replica: các pod có thể ở node khác, dữ liệu không chia sẻ hoặc mất khi thay pod.

## 3. Kiến trúc đích tham chiếu

```mermaid
flowchart LR
    User[Client] --> DNS[DNS / WAF]
    DNS --> ALB[ALB Ingress]
    ALB --> SVC[Service order-api]
    subgraph ACK[ACK cluster trên VPC]
      SVC --> POD1[Spring Boot Pod A]
      SVC --> POD2[Spring Boot Pod B]
      CM[ConfigMap] -. config .-> POD1
      SEC[Secret / RAM RRSA] -. identity .-> POD1
      CM -. config .-> POD2
      SEC -. identity .-> POD2
    end
    POD1 --> RDS[(ApsaraDB RDS private)]
    POD2 --> RDS
    POD1 --> OSS[(OSS private endpoint)]
    POD2 --> OSS
    POD1 --> LOG[ARMS / SLS]
    POD2 --> LOG
    CI[CI/CD] --> ACR[ACR image registry]
    ACR --> POD1
    ACR --> POD2
    GIT[GitOps / Helm / Kustomize] --> ACK
```

Đây là **kiến trúc logic**: kết nối thật phụ thuộc VPC, vSwitch, CNI, region, RAM role, ingress add-ons, TLS và rule cụ thể. ALB Ingress cần **ALB Ingress Controller** và cấu hình `AlbConfig`/IngressClass tương ứng; không phải mọi ACK cluster mới đều có sẵn public ALB.

Đối với môi trường production, cần tách cụm/node pool hoặc namespace theo yêu cầu bảo mật, sử dụng private endpoint cho dịch vụ nội vùng khi hỗ trợ, IAM tối thiểu, quota, quan sát và cơ chế backup/DR.

## 4. Khảo sát nguồn trước khi tạo tài nguyên đích

### 4.1. Inventory kỹ thuật

Ghi nhận tối thiểu:

1. **Application:** mã nguồn, Java/JDK/Spring Boot version, cổng HTTP, liveness/readiness, startup time, shutdown, memory/GC, workload type.
2. **Containers:** image name, digest, base image, CPU architecture (ví dụ `linux/amd64`, `linux/arm64`), Entrypoint/CMD, người dùng trong container, writable directories.
3. **Dependencies:** MySQL/RDS, Redis/Tair, OSS/S3-compatible API, message broker, OAuth IdP, payment API, SMTP, DNS và private services.
4. **Configuration:** env vars, config files, startup args, feature flags, certificate/truststore; đánh dấu bí mật.
5. **Storage:** bind mounts, named volumes, database files, file uploads, retention, snapshot/backup, migration size, checksum.
6. **Network:** public entrypoint, domains, TLS certs, LB/reverse proxy, ports, firewall, CIDR, outgoing IP allowlists.
7. **Operations:** autoscaling, job schedules, alert, dashboards, backup, runbook, deploy/rollback, người chịu trách nhiệm.
8. **Business constraints:** RPO, RTO, downtime window, peak traffic, dữ liệu khu vực, hợp đồng/tuân thủ.

### 4.2. Lệnh kiểm tra nguồn Docker (chỉ đọc)

Trên máy chủ **được phép quản trị**:

```bash
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}'
docker images --digests
docker inspect order-api
docker volume ls
docker network ls
```

`docker inspect` có thể chứa environment variables/credential nhạy cảm. Không chép nguyên output vào ticket hoặc log chung. Với Docker Compose, đọc `docker compose config` trong môi trường hạn chế quyền và không publish dữ liệu chứa secret. Kiểm tra mount của mỗi container và các dữ liệu **được ghi thực tế**, không chỉ danh sách volumes được khai báo.

### 4.3. Lệnh kiểm tra nguồn Kubernetes (chỉ đọc)

Nếu nguồn là Kubernetes tự quản:

```bash
kubectl --context source-cluster get nodes -o wide
kubectl --context source-cluster get namespaces
kubectl --context source-cluster -n commerce get deploy,sts,ds,job,cronjob,svc,ingress
kubectl --context source-cluster -n commerce get pvc
kubectl --context source-cluster get storageclass
kubectl --context source-cluster api-resources
```

Lệnh xuất tất cả resource bằng `kubectl get -o yaml` có thể bao gồm Secret, endpoint và metadata nội bộ. Nếu cần lưu manifest để migration, bỏ các trường động như `status`, `resourceVersion`, `uid`, `managedFields` và những annotation/identity phụ thuộc cluster. **Không copy nguyên Secret YAML giữa môi trường**: giá trị có thể là base64 của thông tin nhạy cảm, không phải mã hóa an toàn.

### 4.4. Báo cáo chênh lệch nguồn → đích

| Thành phần | Nguồn | ACK đích | Việc cần xử lý |
| --- | --- | --- | --- |
| Image | Docker Hub/private registry | ACR private repository | Copy/rebuild, digest và quyền pull |
| Runtime | Docker Compose 1 host | Deployment nhiều pod | Remove host assumptions |
| Config | `.env` file | ConfigMap + Secret manager | Tách secret/config, version hóa |
| File upload | `/data/uploads` trên ECS | OSS bucket + DB object key | Copy + checksum + đổi code adapter |
| MySQL | Container/VM | RDS MySQL | Full + incremental sync/PITR và cutover |
| Nginx public | Host `:443` | ALB Ingress + TLS | Chuyển route/cert/DNS |
| Cron | Host cron | Kubernetes CronJob | Chống chạy đồng thời hai môi trường |
| Metrics/log | Host files | SLS/ARMS/CloudMonitor | Thay log pipeline, alert/dashboard |

## 5. Kiểm tra tính sẵn sàng của môi trường ACK

### 5.1. Region, VPC, vSwitch và IP

- Chọn **region** theo vị trí người dùng/dữ liệu, kết nối mạng, năng lực sản phẩm và yêu cầu tuân thủ.
- Chọn VPC/vSwitch đủ CIDR cho node, pod IP/ENI tùy CNI và khả năng mở rộng; tránh CIDR trùng với on-premises hoặc VPC sẽ kết nối qua CEN/VPN.
- Phân bố node pool ở nhiều AZ nếu mục tiêu HA yêu cầu; kiểm tra zone availability của ECS instance type, RDS và ALB.
- Dùng security group, NetworkPolicy và đường private tương ứng với dependency; **private route không thay authorization**.
- Nếu cần duy trì truy cập on-prem trong thời kỳ song song, chuẩn bị CEN, VPN Gateway/Express Connect hoặc tuyến khác đã phê duyệt và đo latency.

### 5.2. Node pool, Kubernetes version và runtime

Chọn ACK cluster/node pool và Kubernetes version được nhà cung cấp hỗ trợ cho workload và add-ons. Kubernetes từ nhánh 1.24 không còn Docker built-in runtime như `dockershim`; container image OCI thường vẫn có thể chạy trên containerd nếu image và runtime configuration phù hợp. Không gắn migration với việc copy `/var/lib/docker` từ host cũ vào node ACK.

Kiểm tra:

- Node allocatable CPU/RAM, reserved resources và quota ECS.
- Khả năng pull image từ ACR trong VPC, DNS và kết nối registry.
- CNI (ví dụ Terway hoặc Flannel) và giới hạn liên quan; cách ALB Ingress hoạt động với `ClusterIP`/`NodePort` phụ thuộc network plugin.
- CSI storage plugin và StorageClass, AZ binding, access modes, backup/restore PV.
- Metrics API/HPA, node scaling, SLS/ARMS/CloudMonitor add-ons.
- CoreDNS, NTP, registry, OIDC/RRSA, CSI/ALB controllers được cài và hoạt động.

### 5.3. RAM và RBAC là hai lớp khác nhau

Trong ACK, **RAM** kiểm soát việc truy cập OpenAPI và tài nguyên cloud; **Kubernetes RBAC** quyết định người dùng/role làm gì trên Deployment, Secret, Service, Ingress trong cluster. Người có RAM quyền xem cluster chưa chắc có RBAC tạo Deployment trong namespace.

Nên tách:

| Danh tính | Quyền được cấp | Không nên cấp |
| --- | --- | --- |
| CI build | Push image đúng ACR repository | Toàn quyền ACK và RDS production |
| GitOps deploy role | Cập nhật workload/resource trong namespace đã duyệt | Đọc mọi Secret hoặc sửa cluster-wide policy |
| ACK node role | Các API thiết yếu để node vận hành | Quyền truy cập mọi bucket dữ liệu |
| Pod `order-api` | Quyền OSS/KMS/Cloud API cần thiết thông qua RRSA nếu phù hợp | AccessKey lâu dài hoặc quyền RAM admin |
| DBA/migration operator | Quyền DTS/RDS và dữ liệu trong window | Truy cập production vô hạn sau cutover |
| Incident/on-call | Quyền xem metric/log và hành động rollback được phê duyệt | Thay đổi policy toàn account không kiểm soát |

## 6. Chuẩn bị image để di chuyển sang ACR

### 6.1. Kiểm tra khả năng chạy trong Kubernetes

Image tốt cho ACK nên:

1. **Không phụ thuộc host path cố định:** file bền vững ở PV/OSS/RDS; file tạm vào thư mục ghi được có giới hạn.
2. **Không hardcode cấu hình môi trường:** DB host, OSS endpoint, region và feature flag được inject khi deploy.
3. **Không đóng gói secret trong image:** AccessKey, DB password, private key và token không đưa vào Dockerfile/layer.
4. **Hỗ trợ SIGTERM:** Spring Boot server dừng nhận request mới và chờ request đang xử lý trong `terminationGracePeriodSeconds`.
5. **Có health endpoints:** readiness chỉ PASS khi có thể phục vụ traffic theo hợp đồng; liveness phản ánh process không thể phục hồi mà không gây restart storm.
6. **Có CPU/memory baseline:** dùng JVM container awareness, đặt requests/limits và kiểm thử OOM/GC.
7. **Chạy non-root** nếu app và thư viện hỗ trợ; không yêu cầu `privileged`, mount Docker socket hoặc host network.

### 6.2. Ví dụ Dockerfile multi-stage Spring Boot

Giả định repository có `pom.xml` và dùng Maven; thay version JDK theo dự án và base image đã được phê duyệt:

```dockerfile
# Ví dụ minh họa; pin digest trong môi trường có yêu cầu provenance cao.
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -B -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --uid 10001 app
COPY --from=build /workspace/target/*.jar /app/app.jar
RUN chown -R app:app /app
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70", "-jar", "/app/app.jar"]
```

Đây là **mẫu tham khảo**, không phải bằng chứng build đã chạy: nếu project có nhiều `*.jar`, Spring Boot repackage khác cấu trúc hoặc image base không có các Linux utilities tương ứng, cần sửa Dockerfile. CI nên chạy test và security scan trước khi build release; `-DskipTests` trong ví dụ giúp tách bước build image khỏi bước test đã thực hiện ở pipeline, không có nghĩa nên bỏ kiểm thử.

Nếu app dùng temp files mà container chạy `readOnlyRootFilesystem`, cần mount `emptyDir` vào vị trí ghi tương ứng. Không đổi người dùng từ root sang non-root mà chưa kiểm tra quyền đọc certificate/truststore và volume.

### 6.3. Đưa image sang ACR

Các bước khái niệm:

1. Tạo ACR instance/repository đúng region/account, thiết lập private access và lifecycle/retention.
2. Cấu hình quyền RAM cho CI push, quyền pull cho ACK; lựa chọn network path tới registry.
3. Build image theo kiến trúc node (`linux/amd64` hoặc `linux/arm64`), scan và ghi SBOM/provenance khi quy trình yêu cầu.
4. Tag bằng version hoặc commit SHA bất biến; **ghi image digest** được registry trả về.
5. Push image tới ACR và thử pull từ một workload test trên ACK.

Lệnh minh họa; domain ACR phải thay bằng endpoint **đúng instance/region của bạn**:

```bash
docker build -t order-api:2026.11.29 .

# Đăng nhập registry bằng credential ngắn hạn/cơ chế đã được phê duyệt.
# Không lưu password trực tiếp trong script hay CLI history.
docker tag order-api:2026.11.29 \
  registry.example.invalid/commerce/order-api:2026.11.29
docker push registry.example.invalid/commerce/order-api:2026.11.29
```

Không dùng `latest` như nguồn sự thật cho rollout/rollback. Có thể tham chiếu `image@sha256:<digest>` trong manifests, hoặc tag bất biến kèm policy ngăn ghi đè.

### 6.4. ACK kéo image private bằng cách nào?

Theo tài liệu ACR cập nhật tháng 11/2026, **password-free helper** có giới hạn theo phiên bản cluster và loại ACR instance. Với cross-account, cần cả network connectivity và phân quyền cross-account. Nếu phiên bản/edition không hỗ trợ password-free pull, sử dụng `imagePullSecrets` được quản lý/rotation an toàn:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: commerce
imagePullSecrets:
  - name: acr-pull
```

Đoạn này **không tạo** Secret `acr-pull`; Secret phải được cấp từ quy trình quản lý credential riêng. Không commit Docker registry password hoặc YAML Secret có base64 credential vào Git. Cơ chế **RRSA cho pod gọi Alibaba Cloud APIs** và cơ chế **kubelet/image-pull credential** là hai đường cần xác nhận riêng, dù một số thành phần credential-helper có thể hỗ trợ RRSA.

## 7. Chuyển Docker Compose sang Kubernetes resources

Compose giúp chạy nhiều container trên một host hoặc runtime riêng; Kubernetes đưa các workload vào scheduler, Service discovery và controllers. Không có ánh xạ 1:1 cho mọi directive.

| Docker/Compose | Cách chuyển phù hợp | Điểm cần lưu ý |
| --- | --- | --- |
| `services.order-api.image` | Deployment container image | Tag/digest và pull permission |
| `ports: "8080:8080"` | Container port + Service + Ingress | Không mở public NodePort theo thói quen |
| `environment` | ConfigMap/Secret hoặc external secret source | Không nhúng mật khẩu trong Git |
| `volumes: ./uploads:/data` | PVC/OSS/NAS hoặc bỏ state khỏi pod | StorageClass/AZ/access mode/data migration |
| `depends_on` | Readiness, startup probes, retry/backoff | Không bảo đảm mọi dependency luôn sẵn sàng |
| `restart: always` | Deployment controller và kubelet behavior | Chú ý crash loops, không thay liveness |
| `healthcheck` | Startup/readiness/liveness probes | Chia đúng loại probe |
| `deploy.replicas` | Deployment replicas/HPA | Check stateless + DB pool capacity |
| `networks` | Service DNS, namespace, NetworkPolicy, VPC/SG | Không cho rằng namespace chặn network mặc định |
| Cron/script `scheduler` | CronJob/Job hoặc dịch vụ scheduler khác | Chống trùng job trong migration |
| `secrets` | Secret/external secret/CSI | Base64 không phải encryption |
| `logging` | stdout/stderr + collector SLS | Rotate/index/retention và secret redaction |

### 7.1. Phân loại workload trước khi viết manifest

- **Deployment:** API stateless và worker có thể thay pod tương đối linh hoạt.
- **StatefulSet:** cần identity/network/storage bền vững theo pod; phù hợp với một số stateful systems, nhưng phải có storage/backup phù hợp.
- **Job:** công việc chạy một lần đến khi hoàn thành.
- **CronJob:** công việc theo lịch; đánh giá concurrency, deadline và idempotency.
- **DaemonSet:** agent cần chạy trên các node theo chính sách.

Không đưa MySQL container production vào một Deployment stateless chỉ vì trên Compose nó là một `service`. Với dữ liệu cần RPO/RTO, cân nhắc dịch vụ managed RDS hoặc stateful architecture có operator/backup được kiểm chứng.

## 8. ConfigMap, Secret và danh tính workload

### 8.1. Tách configuration theo độ nhạy

| Dữ liệu | Nên đặt ở đâu? | Vì sao |
| --- | --- | --- |
| `SPRING_PROFILES_ACTIVE`, log level, service port | ConfigMap/Helm values không nhạy cảm | Dễ version hóa theo môi trường |
| Feature flags không nhạy cảm | ConfigMap hoặc feature-flag service | Cho phép thay đổi có audit |
| RDS endpoint private, OSS bucket name | ConfigMap hoặc cấu hình quản lý tập trung | Không nhất thiết là secret nhưng cần đúng region/môi trường |
| RDS password, OAuth client secret, signing key | Secrets Manager/KMS và Kubernetes Secret được bảo vệ | Không lộ qua image/Git/log |
| Cloud API credential | RAM role + STS qua RRSA nếu phù hợp | Tránh AccessKey dài hạn |
| TLS private key | Secret hoặc certificate service phù hợp | Rotate và giới hạn ai đọc |

**Không lưu secret dưới dạng plaintext trong Git**. Kubernetes Secret mặc định chứa giá trị **base64-encoded**, không phải mã hóa đầu cuối; cần bật tính năng mã hóa/kiểm soát etcd và RBAC theo cấu hình cluster, đồng thời cân nhắc integration với Alibaba Cloud KMS/Secrets Manager.

### 8.2. ConfigMap Spring Boot ví dụ

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-api-config
  namespace: commerce
data:
  SPRING_PROFILES_ACTIVE: "prod"
  SERVER_PORT: "8080"
  MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
  APP_OSS_BUCKET: "commerce-private-prod"
  APP_OSS_REGION: "ap-southeast-1"
```

Các key `APP_OSS_BUCKET` và `APP_OSS_REGION` chỉ có tác dụng nếu ứng dụng của bạn đã được lập trình đọc chúng. Spring Boot tự đọc các biến cấu hình chuẩn như `SPRING_PROFILES_ACTIVE`; không nên giả định mọi tên `APP_*` đều tự ánh xạ vào client OSS.

### 8.3. Secret reference trong Deployment

Giả định controller/secret manager đã tạo Secret `order-api-db` trong namespace `commerce` với keys `username` và `password`. Pod có thể tham chiếu mà không đưa nội dung bí mật vào manifest:

```yaml
env:
  - name: SPRING_DATASOURCE_USERNAME
    valueFrom:
      secretKeyRef:
        name: order-api-db
        key: username
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: order-api-db
        key: password
```

Đây là **đoạn container spec**, không phải file resource đứng độc lập. Nếu Secret chưa tồn tại, pod có thể không start được. Khi cập nhật ConfigMap/Secret được inject qua env variables, **pod đang chạy không tự nhận giá trị env mới**; cần restart/rolling update theo runbook. Với ConfigMap mounted dưới dạng volume, cơ chế cập nhật file khác với env, nhưng ứng dụng cũng phải có cách reload nếu muốn thay đổi hiệu lực mà không restart.

Không dùng `kubectl create secret ... --from-literal=password=...` trong transcript chia sẻ nếu password dễ lọt vào shell history. Ưu tiên secret synchronization có RBAC/rotation và audit.

### 8.4. RRSA thay cho node-wide credentials

Alibaba Cloud ACK hỗ trợ **RAM Roles for Service Accounts (RRSA)** theo cluster/version đủ điều kiện. Workload ServiceAccount lấy OIDC token, gọi `AssumeRoleWithOIDC` để nhận STS credential scoped theo RAM role. Khác với dùng shared Worker RAM role, RRSA giúp phân quyền theo pod/service account và tránh để mọi pod trên node dùng cùng quyền cloud.

Trước khi dùng:

1. Bật RRSA/OIDC trên cluster được hỗ trợ.
2. Tạo RAM role có trust policy giới hạn OIDC provider, audience và subject `system:serviceaccount:commerce:order-api`.
3. Cấp OSS/KMS/Cloud API permissions tối thiểu cho role; không cho phép `oss:*` trên mọi bucket.
4. Liên kết role với đúng Kubernetes ServiceAccount theo tài liệu ACK, kiểm tra STS refresh.
5. Thử một pod có cùng role đọc object được phép và không đọc được bucket ngoài phạm vi.

Không ghi role ARN hoặc annotation template tùy ý mà không đối chiếu SDK/cluster addon: cách cấu hình liên kết RRSA có thể khác theo cách ACK được khởi tạo. Với ứng dụng Spring Boot, cần Alibaba Cloud SDK hỗ trợ credential provider chain/OIDC phù hợp; không tự cấp AccessKey thủ công từ RAM user.

## 9. Manifest mẫu: Deployment và Service cho `order-api`

Giả định trước khi chạy: namespace `commerce`, ServiceAccount `order-api`, ConfigMap `order-api-config`, Secret `order-api-db` và image private ACR đã tồn tại; cluster được cấu hình đúng mạng và quyền.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
  labels:
    app: order-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v2
    spec:
      serviceAccountName: order-api
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/commerce/order-api:2026.11.29
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: order-api-config
          env:
            - name: SPRING_DATASOURCE_URL
              value: "jdbc:mysql://rds-private.example.invalid:3306/orders"
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: order-api-db
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: order-api-db
                  key: password
          resources:
            requests:
              cpu: 300m
              memory: 512Mi
            limits:
              memory: 1Gi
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
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

### 9.1. Những điểm phải sửa trước khi dùng

- `registry.example.invalid` và `rds-private.example.invalid` là **placeholder không thể kết nối**, phải thay bằng endpoint thật.
- Kiểm tra namespace, database name, schema, feature flags, JWT issuer, TLS truststore, timezone và đường đi qua VPC.
- Bật Spring Boot Actuator probes theo version ứng dụng; không mở tất cả management endpoints công khai.
- `resources` là baseline minh họa, phải đo CPU/RAM/GC/connection pool bằng load test. `maxUnavailable: 0` chỉ hoạt động hiệu quả khi cluster có capacity cho `maxSurge: 1`.
- Không gắn `version: v2` trong template rồi quên đổi khi image thay; có thể dùng label theo commit/image digest để quan sát.
- Readiness phải phản ánh khả năng nhận traffic; liveness không nên tự restart toàn bộ pod khi DB có lỗi tạm thời.
- `Service` chỉ tạo endpoint nội bộ; public exposure cần Ingress/ALB và network policy phù hợp.

### 9.2. Lệnh áp dụng có kiểm soát

```bash
kubectl config get-contexts
kubectl --context ack-lab -n commerce get serviceaccount order-api
kubectl --context ack-lab -n commerce get configmap order-api-config
kubectl --context ack-lab -n commerce get secret order-api-db

# Chỉ validate schema/cấp quyền, không ghi tài nguyên thật.
kubectl --context ack-lab apply --dry-run=server -f ./manifests/

# Sau review và khi đã thay toàn bộ placeholder bằng giá trị lab:
kubectl --context ack-lab apply -f ./manifests/
kubectl --context ack-lab -n commerce rollout status deployment/order-api --timeout=10m
kubectl --context ack-lab -n commerce get deployment,pods,service -l app=order-api
```

**Lưu ý:** lệnh `get secret` ở trên chỉ đọc metadata/name theo dạng bảng; không in giá trị Secret ra log. Cẩn trọng với `kubectl get secret -o yaml` hoặc `kubectl describe pod` vì có thể để lộ metadata nhạy cảm. `kubectl --context ack-lab` chỉ đúng nếu context tồn tại trên máy; phải đối chiếu cluster/account/region trước mọi thao tác ghi.

## 10. Expose API bằng ALB Ingress

ACK hỗ trợ nhiều kiểu ingress/networking tùy cluster. **ALB Ingress Controller** sử dụng `AlbConfig` để liên kết cấu hình ALB, listeners và IngressClass. Controller quan sát Ingress rồi cập nhật rules/backend trên ALB. Để chạy ví dụ bên dưới, cluster phải có ALB Ingress Controller, resource `AlbConfig` và IngressClass `alb` tương ứng, cùng TLS secret hoặc certificate được cấu hình.

Ví dụ Ingress trỏ `order-api`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: order-api
  namespace: commerce
spec:
  ingressClassName: alb
  tls:
    - hosts:
        - api.example.invalid
      secretName: order-api-tls
  rules:
    - host: api.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  number: 80
```

Đây là manifest **tham khảo**, không có hiệu lực public nếu thiếu cấu hình ALB/listener/TLS. Tùy ALB Ingress Controller, TLS certificate có thể được quản lý qua AlbConfig/Certificate Management Service và Ingress annotations thay vì Secret TLS như controller khác; cần kiểm tra tài liệu **đúng controller/version** để không cấu hình nhầm. Domain `api.example.invalid` chỉ là placeholder.

Theo tài liệu ACK, khi dùng **Flannel** để làm network plugin, backend Service cho ALB Ingress có thể phải là `NodePort` hoặc `LoadBalancer`; ví dụ `ClusterIP` ở trên giả định môi trường hỗ trợ cách kết nối đó, như các cấu hình **Terway** tương thích. Không chuyển Service type tùy ý mà không xem CNI/ALB setup.

### 10.1. Những việc phải kiểm tra trước cutover

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| ALB/Ingress | AlbConfig, IngressClass, listeners, backend health và route đúng host/path |
| TLS | Certificate hợp lệ, domain/SNI, cipher policies và thời hạn |
| Network | VPC/vSwitch, security group, NetworkPolicy, WAF, CORS hợp lệ |
| App | Pod Ready, endpoint đúng, connection draining khi pod terminate |
| DNS | TTL, record hiện tại và cách chuyển/fallback |
| Auth | OAuth/JWT issuer/audience, cookies, trusted proxy headers |
| Cost | Phí ALB/LCU, EIP/CDT nếu public, WAF và SLS access logs |

Việc thay nginx container trên ECS bằng ALB **không bảo đảm hành vi HTTP giống hệt**. Hãy thử upload kích thước lớn, WebSocket/SSE, timeout, HTTP/2, header forwarding, IP nguồn `X-Forwarded-For` và rate limiting theo nhu cầu.

## 11. Di chuyển dữ liệu và Persistent Volumes

### 11.1. Không coi container image là nơi lưu dữ liệu

Dữ liệu trong writable layer của container sẽ không đi theo image khi build/push. Local volume trên host cũng không tự di chuyển khi chạy Deployment trên ACK.

| Dạng dữ liệu | Đích cân nhắc | Cách di chuyển |
| --- | --- | --- |
| Database MySQL/PostgreSQL | RDS hoặc DB stateful đã được bảo vệ | Dump/restore, DTS full + incremental, backup/PITR |
| File public/static | OSS + CDN nếu phù hợp | Sync/ossimport, checksum, metadata và URL migration |
| File riêng tư | OSS private bucket, quyền RAM/KMS | Copy có kiểm tra và giới hạn quyền |
| Volume có yêu cầu POSIX/shared filesystem | NAS/CPFS hoặc PVC tương thích | File-level migration, rsync, backup/restore |
| Disk block cho stateful workload | ACK CSI cloud disk PVC | Snapshot/restore/copy theo topology/AZ |
| Redis cache | Tair/Redis và warm-up | Nếu thật sự chỉ là cache có thể dựng lại; xem session |
| Queue/messages | Managed queue/broker hoặc service tương thích | Export/replay/dual-run theo schema và offset |
| Tệp tạm có thể xóa | `emptyDir` trong pod | Không cần migrate |

### 11.2. Kubernetes StorageClass/PVC trên ACK

ACK có các StorageClasses dùng **CSI** và cloud disk. Ví dụ PVC (tên StorageClass cần kiểm tra trên cluster đích):

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: order-attachments
  namespace: commerce
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: alicloud-disk-topology-alltype
  resources:
    requests:
      storage: 20Gi
```

Đây là ví dụ **provision volume trống**, không mang dữ liệu từ máy chủ nguồn. `ReadWriteOnce` và cloud disk có giới hạn topology/node/AZ, không phải shared filesystem cho mọi replica. Với app có 3 pod cần đọc chung file, kiến trúc cloud disk RWO có thể không phù hợp; cân nhắc OSS/NAS hoặc tách dữ liệu khỏi container. `alicloud-disk-topology-alltype` được tài liệu ACK mô tả có `WaitForFirstConsumer`, giúp cân nhắc placement của pod trước khi tạo disk để tránh sai zone; phải xác minh nó có trong cluster đích.

**Không sao chép nguyên PV/PVC manifest có `volumeHandle`, CSI driver cũ, `claimRef` hoặc AZ affinity của cluster nguồn sang ACK rồi mong dữ liệu xuất hiện.** Cần lựa chọn restore/migration tương thích với storage backend và plugin của cluster đích.

### 11.3. Backup Center và Kubernetes migration

Với Kubernetes nguồn tự quản được kết nối qua **ACK One registered cluster**, Alibaba Cloud có quy trình **Backup Center** để sao lưu application resources và PV data rồi restore vào ACK đích. Tài liệu cập nhật tháng 5–9/2026 mô tả:

- Registered source cluster, ACK destination và OSS backup bucket trong một số quy trình phải cùng region.
- Cluster đích cần dùng **CSI**; đường migration cụ thể không hỗ trợ khôi phục vào cluster dùng **FlexVolume** hoặc csi-compatible-controller với plugin không phù hợp.
- Các component dùng ở destination như **ACR credential helper, ALB Ingress/AlbConfig, CSI driver** cần được cài/cấu hình **trước** restore.
- `migrate-controller` dựa trên Velero có thể backup Kubernetes resources và PV data qua snapshot/cloud backup theo phương thức hỗ trợ.
- Kubernetes resource backup **không tự thay thế** migration của external DB, IAM/credentials, network infrastructure hay DNS.

Các điều kiện này áp dụng cho **quy trình cụ thể**, không phải mọi loại cluster/region đều hỗ trợ đúng một cách. Khi chuyển **cross-region**, dùng hướng dẫn cross-region riêng và kiểm tra replication, storage restore và network/permission. Không giả định Restore Job Success đồng nghĩa app đã usable.

### 11.4. Di chuyển RDS MySQL/DB

Nếu MySQL nguồn đang chạy trên ECS hoặc on-premises, có thể dùng:

1. **Backup/dump + restore** khi dataset nhỏ hoặc có downtime đủ dài.
2. **Data Transmission Service (DTS)** với initial full migration và incremental sync khi engine/version/network/permission hỗ trợ.
3. **Application-level dual-write/CDC** nếu có thiết kế nghiệp vụ rõ, nhưng đây là phương án phức tạp, cần kiểm soát order, idempotency, conflict và cutover.

Runbook khái niệm cho DTS:

1. Xác định engine/version, schema, charset/collation, timezone, SQL modes và bảng lớn.
2. Chuẩn bị kết nối nguồn → DTS → RDS đích, VPC/security whitelist, tài khoản có quyền tối thiểu; kiểm tra latency và băng thông.
3. Tạo backup nguồn và **điểm phục hồi**; xác minh restore trước khi migration.
4. Chạy full migration theo tài liệu dịch vụ, sau đó incremental sync; theo dõi replication lag và lỗi.
5. So table count, checksum theo lô, critical orders, constraints, secondary indexes và stored routines khi có.
6. Khi cắt chuyển, **đóng/freeze các nguồn ghi** theo kế hoạch, chờ incremental lag về mức chấp nhận, ghi last committed transaction checkpoint.
7. Chuyển ứng dụng ACK sang RDS đích, mở traffic sau khi kiểm thử; **không cho hai hệ thống cùng ghi độc lập** nếu chưa có phương án conflict resolution.
8. Giữ nguồn ở trạng thái phù hợp rollback window; không xóa source DB/backup ngay khi ACK bắt đầu trả 200.

Các điều kiện DTS có thể khác theo source engine/target edition và region. Một số objects/tables/DDL không được đồng bộ theo cùng cách; phải xem báo cáo precheck và điều kiện hỗ trợ của job thật. **Lag bằng 0 chỉ cho biết job đồng bộ bắt kịp tại thời điểm đó**, không chứng minh toàn bộ giao dịch nghiệp vụ đã nhất quán.

### 11.5. Chuyển file sang OSS

Từ một thư mục local `/data/invoices`, có thể dùng tool đồng bộ file hoặc **ossimport** theo hỗ trợ nguồn/đích. Cần:

- Lập inventory key/path, size, checksum trusted, MIME type, metadata, ACL, encryption và quyền truy cập.
- Chọn convention object key thay vì absolute path cũ; tránh nguy cơ path traversal hoặc key collision.
- Copy theo lô, retry có backoff, theo dõi file mới trong lúc copy.
- Đối soát số lượng, kích thước và hash mẫu/tổng thể theo policy.
- Nếu app cần đọc ngay file vừa ghi, xác nhận cách ứng dụng mapping DB record → object key và xử lý eventual workflows.
- Với file riêng tư, OSS bucket private và policy RAM theo prefix; không chuyển thành public-read chỉ để đơn giản hóa URL.

Nếu bắt buộc có write freeze, ghi rõ thời gian freeze và last modified checkpoint; không kết luận “đã copy xong” khi người dùng vẫn tạo file mới trên nguồn. Thay đường dẫn local trong database/ứng dụng phải được thiết kế tương thích hoặc có lớp chuyển đổi.

## 12. CronJob, worker, session và dependency ngoài cluster

### 12.1. Tránh chạy trùng tác vụ khi parallel run

Một sai lầm lớn trong migration là để **hai môi trường nguồn và ACK cùng chạy scheduler/consumer**:

- Cron gửi email thông báo hai lần;
- hai consumer cùng lấy job không thiết kế cạnh tranh;
- tác vụ thanh toán được gọi lại;
- batch job ghi bản tổng hợp đè dữ liệu.

Khi chạy song song để kiểm thử, có thể tắt `CronJob` hoặc feature flags gây side effect ở đích; bật lại **đúng thời điểm cutover** sau khi có owner xác nhận. Với Kubernetes CronJob:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-refresh
  namespace: commerce
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: worker
              image: registry.example.invalid/commerce/report-worker:2026.11.29
```

`suspend: true` ngăn CronJob tạo job theo lịch trong giai đoạn validation; khi mở lại, cần lưu ý hành vi các missed schedules và `startingDeadlineSeconds` trong Kubernetes. `concurrencyPolicy: Forbid` chỉ ngăn chồng job **của cùng CronJob trong cùng cluster**, không bảo vệ khỏi cron host nguồn hoặc workflow bên ngoài. Idempotency vẫn là yêu cầu quan trọng.

### 12.2. Session và tính stateless

Trước khi tăng replicas, chuyển session từ memory local sang cơ chế phù hợp như Redis/Tair hoặc token-based sessions theo kiến trúc. Khi rolling/cutover, nếu user login state chỉ có trên ECS nguồn, người dùng có thể bị đăng xuất hoặc request chạy lỗi. Sticky session tại load balancer có thể là giải pháp tạm nhưng không thay thế state management khi muốn HA thực sự.

### 12.3. Dependency và DNS

Liệt kê callback URLs/webhook, certificate chains, outbound IP allowlists, NAT/EIP, DNS resolution, proxy, mTLS và SSO redirect URIs. Khi ACK dùng IP egress mới, đối tác chỉ cho phép EIP cũ có thể từ chối request. **Đường outbound** và **đường inbound** là hai vấn đề riêng trong cutover.

## 13. CI/CD và GitOps sau di chuyển

Quy trình vận hành cũ thường là `ssh host && docker compose pull && docker compose up -d`. Khi chuyển ACK, nên dùng artifact và cấu hình versioned:

```mermaid
flowchart LR
    SRC[Git application source] --> CI[CI test / build / scan]
    CI --> ACR[ACR image digest]
    ACR --> PR[PR cập nhật image manifest]
    CONFIG[Git Helm/Kustomize overlays] --> PR
    PR --> REVIEW[Review + policy checks]
    REVIEW --> GITOPS[Argo CD / Flux]
    GITOPS --> ACK[ACK Deployment / Ingress]
    ACK --> OBS[ARMS/SLS/CloudMonitor]
    OBS --> DECIDE[SLO approve / rollback]
    DECIDE -. Revert Git .-> PR
```

### 13.1. Môi trường nên được tách cấu hình

Ví dụ Kustomize:

```text
k8s/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
      kustomization.yaml
      configmap.yaml
    staging/
      kustomization.yaml
      configmap.yaml
    prod/
      kustomization.yaml
      configmap.yaml
```

Hoặc Helm chart có `values-dev.yaml`, `values-staging.yaml` và `values-prod.yaml`, nhưng **không** lưu secret plaintext vào Helm values được commit. Dùng secret manager integration hoặc secret reference; thay đổi liên quan RAM, storage, ALBConfig và CSI cần review riêng.

### 13.2. Các quality gates

- **Trước deploy:** unit/integration tests, image scan, SAST/IaC/security checks, schema compatibility, secret scanning.
- **Trước promote:** manifest validation (schema, RBAC, quotas, NetworkPolicy), image pull test, smoke test, API contract, DB/OSS permissions.
- **Trong rollout:** readiness, p95/5xx theo version, RDS connections, queue lag, ALB healthy targets và autoscaling.
- **Sau cutover:** synthetic business transactions, error budget, log/traces, reconciliation data, chi phí.

GitOps controller có thể ghi đè `kubectl patch`/`rollout undo` nếu Git vẫn chứa cấu hình lỗi. Cơ chế rollback bền vững cần **revert commit hoặc cập nhật desired state trong Git**, đồng thời xử lý dữ liệu nếu đã có thay đổi schema hoặc side effect không thể đảo ngược.

## 14. Kế hoạch thực hiện migration theo pha

### Pha 0 — Assessment và phê duyệt

1. Hoàn thành inventory, sơ đồ nguồn/đích, dependency graph và data classification.
2. Định nghĩa RPO/RTO/SLO, tolerance downtime, mốc chốt dữ liệu và fallback.
3. Chọn phương pháp migration phù hợp cho Docker/Compose hoặc Kubernetes tự quản.
4. Tính sơ bộ chi phí chạy **hai môi trường song song** và phí migration (ECS/ACK, ALB, RDS, OSS, DTS, NAT, SLS, ARMS).
5. Có owner cho app, DB, network, IAM, security, QA và incident command.

### Pha 1 — Build landing zone ACK

1. Tạo VPC/vSwitch/node pools và ACK cluster theo chuẩn tổ chức, không dùng quyền root/main account thường trực.
2. Cài và kiểm tra CSI/CNI, ALB Ingress Controller nếu cần, monitoring/logging, autoscaler và cluster backup component.
3. Cấp RAM/RBAC, ServiceAccount, RRSA hoặc image-pull credentials đúng workload.
4. Chuẩn bị RDS/OSS/queue/network private và secrets, chưa cho public traffic production.
5. Chạy tests cơ bản về DNS, registry pull, storage provisioning, ingress health và error visibility.

### Pha 2 — Container/image/config migration

1. Rebuild/copy image sang ACR, quét lỗ hổng và cố định image digest.
2. Chuyển Compose/manifest sang Deployment/Service/Ingress/ConfigMap/Secret references.
3. Chuyển config theo environment, bỏ `localhost`, host filesystem path và container-to-host network assumptions.
4. Triển khai staging/preview trên ACK, kiểm tra readiness, graceful shutdown, RBAC, RAM và app logging.
5. Thử HPA/scale, workload dưới tải thực tế, node/AZ placement và DB connection budget.

### Pha 3 — Data migration và integrity

1. Chọn backup/restore và chiến lược dữ liệu theo RPO/RTO.
2. Chạy full copy/import cho DB và file; bật incremental sync nếu được hỗ trợ và cần downtime ngắn.
3. Đối soát số lượng, checksum và invariant nghiệp vụ; kiểm tra quyền truy cập đối với data đích.
4. Với stateful Kubernetes, xác minh CSI/StorageClass/restore paths; không giả định PV backup là DB consistency.
5. Thử restoration/rollback từ dữ liệu backup trước cutover.

### Pha 4 — Parallel validation

1. Cho ACK nhận traffic test hoặc traffic canary có kiểm soát, chỉ khi đã bảo vệ side effects.
2. So status codes, response schema, latency, DB/OSS results, queue, tenant isolation và logs giữa nguồn/đích.
3. Chạy performance test và smoke checkout/order creation; quan sát SLO từng revision.
4. Xác nhận outbound IP allowlists, OAuth redirect URI, webhook callback và certificate.
5. Sửa khác biệt, ghi change log và đóng các blockers trước cửa sổ cutover.

### Pha 5 — Cutover và theo dõi

1. Công bố maintenance/cutover window, đóng băng những thay đổi không liên quan.
2. Xác định **người điều phối duy nhất** và người thực thi từng tác vụ.
3. Giảm DNS TTL trước thời điểm cutover theo quy trình (nếu DNS là cơ chế chuyển tuyến).
4. Khi cần, dừng hoặc hạn chế write trên nguồn; đợi đồng bộ tăng dần và ghi checkpoint.
5. Chuyển DB/OSS references, mở worker có chủ đích và route phần traffic sang ACK.
6. Quan sát SLO, business transactions, data consistency và dependency health; mở rộng traffic theo từng đợt nếu kiến trúc cho phép.
7. Tuyên bố recovered/cutover complete khi các tiêu chí kỹ thuật **và nghiệp vụ** đều đạt.
8. Giữ nguồn ở trạng thái rollback có kiểm soát cho tới hết cửa sổ đã phê duyệt; không hủy ngay.

### Pha 6 — Stabilize và decommission

1. So hóa đơn/vận hành và SLO sau 1–2 chu kỳ tải phù hợp.
2. Chạy backup/drill cho ACK/RDS/OSS mới, cập nhật runbook, alert và dashboard.
3. Thu hồi secrets và quyền tạm, dọn NAT/EIP/ALB/host/registry resources không còn dùng sau khi đã kiểm tra phụ thuộc.
4. Có văn bản xác nhận từ business/data owner trước khi xóa nguồn theo retention và chính sách pháp lý.
5. Tạo post-migration review ghi action items, owner và chi phí phát sinh thực tế.

## 15. Cutover, RPO/RTO và rollback thực tế

### 15.1. RPO/RTO không chỉ nằm ở backup

| Chỉ số | Định nghĩa trong migration | Cách đo |
| --- | --- | --- |
| **RPO** | Mức dữ liệu có thể mất khi chuyển hoặc rollback | So last committed transaction/source checkpoint với dữ liệu đích |
| **RTO** | Thời gian khôi phục dịch vụ tới mức hoạt động được chấp nhận khi xảy ra sự cố | Từ lúc bắt đầu tác động tới business API thành công và SLO đạt |
| **Cutover duration** | Thời gian từ bắt đầu window tới khi hệ thống đích phục vụ | Timeline của DNS, sync, validation |
| **Rollback duration** | Thời gian đưa về trạng thái được phép phục vụ ở nguồn | Đo từ quyết định rollback tới khi giao dịch test PASS |
| **Data consistency** | Tính chính xác RDS/OSS/events theo checkpoint | Query, hash, invariant, reconcile |

Nếu giữ nguồn và đích cùng mở ghi trong lúc canary, cần một mô hình data consistency rõ ràng; “rollback traffic bằng DNS” không thể tự động đảo ngược dữ liệu mà đích đã ghi. Với hệ thống đặt hàng, cách an toàn thường là **một nguồn ghi duy nhất** và chuyển đổi theo transaction checkpoint, hoặc một cơ chế dual-write đã được thiết kế/kiểm chứng đặc biệt.

### 15.2. DNS cutover có độ trễ

DNS TTL thấp không đảm bảo mọi client lập tức chuyển IP vì resolver/cache và kết nối HTTP keep-alive. ALB canary/weighted routing nếu hỗ trợ có thể kiểm soát traffic tốt hơn, nhưng phải kiểm tra controller/region và cần telemetry theo version. Khi chuyển DNS, thử từ nhiều resolver/region/client và kiểm tra certificate/SNI, IPv4/IPv6 theo cấu hình.

### 15.3. Bảng quyết định rollback

| Tình huống | Hành động cân nhắc | Giới hạn |
| --- | --- | --- |
| `v2` crash/5xx tăng, data vẫn tương thích | Giảm traffic ACK, quay về nguồn hoặc release cũ | DNS/LB propagation và in-flight requests |
| RDS đích chưa đồng bộ hoàn toàn | Giữ write freeze/rollback cutover theo runbook | Dữ liệu mới đã ghi ở đích có thể cần reconcile |
| Cấu hình RAM/OSS sai | Sửa role/policy đúng phạm vi hoặc revert release | Không mở quyền toàn bucket vì cần cứu nhanh |
| PV restore lỗi | Dừng activate stateful app, chọn backup/restore khác | Khôi phục PV không tự rollback external DB |
| Dữ liệu đích đã được ghi theo schema mới | Chỉ rollback khi schema/app nguồn còn đọc được hoặc có plan chuyển đổi ngược | Nguy cơ mất/đổi dữ liệu không thể đảo ngược |
| Queue/worker chạy trùng | Tạm dừng consumer/jobs có chủ đích, kiểm tra idempotency | Cần đối soát side effects đã xảy ra |

Mọi rollback phải có **owner, trigger/threshold, bước thực hiện, bằng chứng và tiêu chí thành công**. Không để phương án khôi phục tồn tại duy nhất trong trí nhớ người triển khai.

## 16. Kiểm thử trước và sau khi chuyển sang ACK

### 16.1. Ma trận nghiệm thu

| Nhóm | Kiểm thử | PASS khi nào? |
| --- | --- | --- |
| Image | Pull ACR, startup, arch compat | Pod Ready, không ImagePullBackOff, digest đúng |
| Config | ConfigMap/env/secret references | App đọc đúng config không nhạy cảm, không lộ secret |
| IAM | ServiceAccount/RRSA/STS | App chỉ đọc/ghi tài nguyên được cấp, AccessDenied ngoài scope |
| Network | ALB, TLS, DNS, RDS/OSS endpoints | Ingress/egress có kiểm soát, no public DB |
| Application | API contract, authentication, checkout | Kết quả nghiệp vụ nhất quán nguồn/đích |
| Data | RDS count/invariants, OSS hashes, queue offsets | Đạt consistency theo checkpoint đã định |
| Resilience | Rolling update, pod termination, node failure | Không vi phạm SLO trong điều kiện thử cho phép |
| Performance | p95/p99, 5xx, RPS, memory/GC | Đạt SLO với tải đại diện |
| Scaling | HPA và node scaling | Không Pending kéo dài, DB pool còn headroom |
| Observability | Traces/logs/metrics/alerts | Điều tra được request và revision lỗi |
| Disaster recovery | Backup/restore sample, key và RAM | Restore thử PASS, có owner/runbook |
| Cost | ACK/ECS/RDS/OSS/ALB/NAT/SLS/ACR | Có baseline và dự báo/đo chi phí mới |

### 16.2. Đo throughput có ý nghĩa

Không chỉ test `/actuator/health`. Với `order-api`, cần kiểm tra danh sách/chi tiết đơn hàng, tạo đơn với write DB, file attachment, cache miss, transaction rollback khi lỗi và idempotent retry. Tỷ lệ request 5xx dưới 1% nhưng ghi đơn bị trùng vẫn là migration **không đạt**.

### 16.3. An toàn thông tin và dữ liệu

- Không dùng dữ liệu production nhạy cảm ở staging không được phê duyệt.
- Không commit credential vào Git/Kubernetes manifests; bảo vệ snapshot, backup, SQL dump và logs.
- Không để RDS/OSS public-read/public network chỉ vì muốn kết nối từ cluster.
- Kiểm tra Kubernetes RBAC/NetworkPolicy, pod security, image vulnerabilities, KMS/Secrets Manager permissions.
- Dọn credential/source account sau cutover có kiểm soát; tránh thu hồi khi rollback window chưa hết.

## 17. Giám sát và khắc phục các lỗi migration thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `ImagePullBackOff` | ACR domain/credentials, repository/tag không tồn tại, network lỗi | Kiểm tra image digest, permission và password-free helper/imagePullSecret |
| `CrashLoopBackOff` | Entrypoint sai, config thiếu, JVM OOM, incompatible runtime | Logs, events, startup cmd, resources và app health |
| `CreateContainerConfigError` | Secret/ConfigMap key không tồn tại | Kiểm tra refs trong namespace, secret synchronization |
| `Pending` | Thiếu node quota/IP, affinity/taints, PVC chưa bind | Scheduler events, node pool, StorageClass |
| `0/1 Ready` | Probe path sai, port mismatch, app chưa khởi tạo | Spring Actuator config, readiness logs |
| ALB trả 502/503 | Backend không healthy, Ingress/AlbConfig, CNI hoặc Service type sai | Controller logs, endpoints, targets, SG/TLS |
| App không tới RDS | Sai private endpoint, SG whitelist, VPC route, DB credential | Test DNS/route/SG, DB connection và RAM |
| OSS báo `AccessDenied` | RAM/RRSA hoặc bucket policy sai; KMS thiếu | Kiểm tra exact role, token, bucket/prefix, KMS |
| ConfigMap mới không có hiệu lực | Env vars không tự cập nhật trong pod | Rolling restart theo GitOps sau change |
| File mới mất khi đổi pod | Ghi vào writable layer/`emptyDir` thay vì OSS/PVC | Externalize storage, backup và data migration |
| Job chạy hai lần | Source cron và ACK CronJob cùng hoạt động | Tắt một nguồn scheduler, đối soát idempotency |
| DB count lệch | Incremental sync lag, write vẫn mở, table filtering | Freeze/checkpoint và reconcile dữ liệu |
| Giá tăng mạnh | Chạy song song hai cluster/RDS/ALB, SLS log quá nhiều | Cost Analysis, tag, xác nhận decommission plan |
| `kubectl forbidden` | Thiếu RAM hoặc Kubernetes RBAC | Kiểm tra cả hai lớp quyền |
| GitOps đổi lại bản lỗi | Sửa thủ công chưa cập nhật Git desired state | Revert commit/sync và kiểm soát controller |

Khi debug, phân loại theo lớp **image → Pod → Service/DNS → Ingress → dependency → data → identity → metrics**. Đừng sửa bằng cách cấp `cluster-admin`/RAM AdministratorAccess rộng hoặc bỏ TLS và network controls.

## 18. Bài thực hành: di chuyển `order-api` từ Docker/ECS sang ACK

**Môi trường lab:** một ứng dụng Spring Boot mẫu, image hiện có trên Docker/ECS, MySQL và file test, ACK cluster ở Alibaba Cloud cùng tài khoản/region đã phê duyệt. Nếu không có quyền tạo ACK/RDS/ALB, phần thiết kế có thể làm dưới dạng manifest, sơ đồ, runbook và bằng chứng `dry-run` thay cho tạo tài nguyên trả phí.

### Phần A — Inventory và đánh giá

1. Liệt kê 1–2 container dịch vụ, environment variables (che secret), image version, port, mounts và dependency.
2. Phân loại biến nào đưa vào ConfigMap, Secret, RRSA; dữ liệu nào đưa vào RDS/OSS/PVC.
3. Xác định region/VPC/vSwitch/CNI/CSI/node pools và quota/chi phí trong môi trường đích.
4. Ghi RPO/RTO/SLO lab: ví dụ **RPO = 5 phút**, **RTO = 30 phút**, HTTP 5xx < 1%, p95 dưới 400 ms trong test; số liệu này là mục tiêu do nhóm tự đặt.

### Phần B — Container và manifest

1. Rebuild/push image vào ACR với tag bất biến và ghi digest.
2. Tạo namespace `commerce` theo quyền và chuẩn của nhóm.
3. Cài/cấp ConfigMap `order-api-config` và Secret `order-api-db` qua nguồn quản lý đã phê duyệt.
4. Tạo/kiểm tra ServiceAccount và RAM role/RRSA hoặc cơ chế cloud credential phù hợp.
5. Tạo Deployment/Service, validate manifest và apply trên ACK lab.
6. Kiểm tra startup/readiness/liveness, graceful shutdown, logs và metrics.

### Phần C — Dữ liệu và ingress

1. Dùng dataset test MySQL, chạy backup/restore hoặc migration phù hợp vào RDS test; đối soát counts/invariants.
2. Chuyển file mẫu sang OSS private, kiểm tra object keys, metadata, checksum và quyền.
3. Cài đặt ALB Ingress Controller/AlbConfig/IngressClass **nếu môi trường hỗ trợ và được phê duyệt**.
4. Route API lab qua hostname test/TLS; kiểm tra `Host` header, health, TLS, response code.
5. Tắt tác vụ có side effect thật, thử read/write bằng dữ liệu lab và kiểm tra queue/worker không chạy trùng.

### Phần D — Cutover diễn tập và rollback

1. Chuẩn bị source `v1` và ACK `v2` chạy song song với tập dữ liệu test.
2. Đặt checkpoint giao dịch cuối, mô phỏng write freeze và data catch-up.
3. Chuyển traffic test từ source sang ACK, đo mốc bắt đầu/hoàn tất.
4. Sinh lỗi readiness/Ingress trong lab, rollback tới nguồn hoặc image v1 theo runbook; quan sát thời gian phục hồi.
5. Kiểm tra tính nhất quán DB/OSS, xác minh GitOps desired state không tái triển khai bản lỗi.

### Phần E — Báo cáo nghiệm thu

```text
SERVICE_NAME:          CLOUD_PROVIDERS_ALIBABA
Lesson:                Di chuyển container và cấu hình sang ACK
Source runtime:        <Docker Compose / ECS / self-managed Kubernetes>
Destination:           <ACK cluster, region, namespace>
Owners:                <App / DB / Platform / Security>
RPO / RTO / SLO:       <mục tiêu>
Image source → ACR:   <repo, tag, digest>
Workloads:             <Deployment/StatefulSet/Job/CronJob>
Config/Secrets:        <ConfigMap/Secret manager/RRSA>
Ingress/network:       <ALBConfig/IngressClass, DNS, TLS, SG>
Storage/data:          <RDS, OSS, PVC, migration checkpoint>
Validation:            <dry-run, rollout, smoke, load, security>
Cutover plan:          <time UTC, write freeze, traffic switch>
Rollback plan:         <triggers, owners, steps and limits>
Observed RPO/RTO:      <measured/unknown with reason>
Cost:                  <parallel run and target steady state>
Evidence:              <logs, checksums, dashboards, Git PRs>
Outcome:               <PASS / PARTIAL / FAIL>
Open risks/actions:    <owner, deadline, acceptance criteria>
```

**Tiêu chí đạt:** image chạy ổn trên ACK với config/secret đúng; Service/Ingress hoạt động; RDS/OSS hoặc PV được di chuyển và kiểm chứng, ứng dụng xử lý giao dịch thật trong lab; có bằng chứng ngăn duplicate jobs và xác thực IAM tối thiểu; cutover/rollback được diễn tập, có RPO/RTO và chi phí ước tính theo phạm vi.

## 19. Danh sách kiểm tra trước production cutover

- [ ] Inventory workload, dependency, secret và storage đã được chủ sở hữu xác nhận.
- [ ] ACK region/VPC/vSwitch/CNI/CSI/node pool/quotas đúng thiết kế.
- [ ] Image ACR được pin version/digest và quét lỗ hổng.
- [ ] RAM/RBAC, ServiceAccount/RRSA, pull credentials được kiểm tra với least privilege.
- [ ] ConfigMap/Secret không lộ plaintext vào Git, CI logs hoặc image.
- [ ] Database/file backups có thể restore; incremental sync và checksum/invariant đạt.
- [ ] Không có workload giữ business state quan trọng trong writable container filesystem.
- [ ] Ingress/ALBConfig/TLS/DNS/callback/outbound allowlists được thử đầy đủ.
- [ ] Readiness, graceful shutdown, HPA/node capacity và monitoring sẵn sàng.
- [ ] SLO test đạt ở traffic representative, không chỉ health endpoint.
- [ ] Cron/consumer/webhook không gây tác vụ trùng khi nguồn và ACK cùng tồn tại.
- [ ] Có owner, change freeze, timeline UTC, truyền thông và rollback triggers.
- [ ] GitOps desired state nhất quán với trạng thái phục vụ, không có drift vô ý.
- [ ] Dự toán chi phí giai đoạn chạy song song và ngày dừng tính phí môi trường cũ.
- [ ] Đã quy định thời điểm decommission, retention/backups và thu hồi credential nguồn.

## 20. Các sai lầm cần tránh

1. **Chuyển image là xong migration:** ứng dụng còn phụ thuộc cấu hình, dữ liệu và network.
2. **Đưa toàn bộ `.env` vào ConfigMap:** lộ DB password/AccessKey hoặc secret qua Git.
3. **Dùng Secret base64 như mã hóa an toàn:** giá trị dễ giải mã nếu người đọc được Secret.
4. **Dùng một Worker RAM role cho mọi pod:** cloud credentials có phạm vi quá rộng khi bị lộ.
5. **Copy Kubernetes YAML có metadata động và PV source:** bị lỗi schema, claim binding hoặc data không đi theo.
6. **Không kiểm tra CNI trước khi dùng ALB Ingress:** ClusterIP/NodePort behavior có thể không phù hợp.
7. **Dùng `localhost` của Docker Compose cho database:** trong pod, localhost là chính pod đó.
8. **Ghi upload vào `emptyDir` hoặc container filesystem:** dữ liệu mất khi reschedule.
9. **Chạy source cron và ACK CronJob cùng lúc:** thao tác nghiệp vụ bị thực hiện hai lần.
10. **Chuyển DNS mà không freeze writes/kiểm tra sync lag:** dữ liệu nguồn/đích phân kỳ.
11. **Coi rollback traffic = rollback database:** schema và giao dịch đã ghi ở đích có thể không chuyển ngược được.
12. **Không thử quota hoặc image pull từ node ACK:** rollout có thể Pending/ImagePullBackOff.
13. **Không kiểm tra private endpoint/egress NAT:** application không tới OSS/RDS/payment API hoặc tăng chi phí.
14. **GitOps liên tục sync về phiên bản lỗi sau rollback thủ công:** không sửa desired state.
15. **Bỏ qua observability:** không thấy tỷ lệ lỗi theo revision, RDS pool, ALB target health.
16. **Xóa môi trường cũ ngay khi nhận 200 OK:** thiếu rollback window, backup và đánh giá giao dịch.
17. **Không tính chi phí song song:** ACK, ECS, ALB, RDS, OSS và logs cùng tính phí trong thời kỳ migration.
18. **Không kiểm thử dữ liệu theo nghiệp vụ:** COUNT(*) tương đương không chứng minh đơn hàng/tệp hóa đơn đúng.

## 21. Câu hỏi tự kiểm tra

1. Vì sao image có thể chạy trên ACK nhưng ứng dụng vẫn bị coi là migration thất bại?
2. Những thành phần nào trong Compose không thể chuyển 1:1 sang Kubernetes Deployment?
3. Khi nào nên dùng Deployment, StatefulSet, Job và CronJob trên ACK?
4. Vì sao `depends_on` trong Compose khác readiness/liveness của Kubernetes?
5. Docker `volumes: ./uploads:/data` cần được xử lý thế nào khi nhiều pod ACK chạy trên các node khác nhau?
6. ConfigMap khác Secret ra sao? Kubernetes Secret base64 có tự bảo vệ được credential không?
7. RRSA giảm rủi ro gì so với dùng Worker RAM role chung cho tất cả pod?
8. Vì sao RAM permission và Kubernetes RBAC đều cần được xem xét khi cấp quyền ACK?
9. Điều kiện nào cần đáp ứng để pod pull được image từ ACR instance ở account khác?
10. Tại sao ALB Ingress cần AlbConfig/controller và vì sao Service type có thể khác giữa Terway và Flannel?
11. Vì sao copy PVC manifest không làm dữ liệu cloud disk trên cluster nguồn tự xuất hiện ở cluster đích?
12. DTS full + incremental migration giúp giảm downtime thế nào, và vì sao vẫn cần checkpoint/freeze writes?
13. Trong migration có hai CronJob nguồn/đích, `concurrencyPolicy: Forbid` có chặn được job ở cluster nguồn không?
14. Nếu đã chuyển DNS sang ACK rồi phát hiện thiếu 100 đơn hàng, rollback route có tự bù các bản ghi đó không?
15. Làm sao đo RPO và RTO thực tế khi di chuyển ứng dụng có RDS và OSS?
16. Những khoản chi phí nào phát sinh trong thời gian hai môi trường chạy song song?
17. Vì sao sửa `kubectl rollout undo` trong lúc GitOps đang auto-sync có thể không giữ được rollback?

## 22. Tài liệu tham khảo chính thức

Các tài liệu sau cần được đọc theo **Kubernetes version, ACK edition, CNI/CSI và region** đang triển khai. Một số bước trên ACK One/Backup Center có điều kiện riêng; không mặc định phù hợp mọi cluster.

- [Alibaba Cloud ACK — Overview of Kubernetes migration solutions](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/migration-scheme-overview): công cụ image-syncer, DTS và OSS migration.
- [Alibaba Cloud ACK — Migrate self-managed Kubernetes clusters to ACK](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-from-self-managed-kubernetes-clusters-to-ack-clusters): ACK One registered cluster, source/destination prerequisites và Backup Center.
- [Alibaba Cloud ACK — Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/): Velero, backup/restore Kubernetes resources và PV.
- [Alibaba Cloud ACK — Migrate applications across clusters in same region](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-across-clusters-in-the-same-region): hạn chế CSI, add-ons và khả năng restore.
- [Alibaba Cloud ACK — RBAC authorization for cluster resources](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles): khác biệt RAM và Kubernetes RBAC.
- [Alibaba Cloud ACK — Use RRSA for pod-level RAM permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): cấp credential cloud tạm qua ServiceAccount.
- [Alibaba Cloud ACR — Cross-account password-free image pulling](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts): các điều kiện edition/version và network/RAM.
- [Alibaba Cloud ACK — Expose services with ALB Ingress](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-and-use-alb-ingress-to-expose-services-to-the-public): controller, AlbConfig/IngressClass, Service type.
- [Alibaba Cloud ACK — Configure ALB with AlbConfig](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-albconfigs-to-configure-alb-instances): VPC/vSwitch/TLS/listener requirements.
- [Alibaba Cloud ACK — Use dynamically provisioned disk volumes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-dynamically-provisioned-disk-volumes): CSI PVC và StorageClass.
- [Alibaba Cloud Data Transmission Service](https://www.alibabacloud.com/help/en/dts/): full/incremental database migration và precheck.
- [Alibaba Cloud OSS](https://www.alibabacloud.com/help/en/oss/): object storage, data migration và quyền truy cập.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/), [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/), [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) và [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): khái niệm và cú pháp Kubernetes nền tảng.

**Điểm cần ghi nhớ:** di chuyển container sang ACK là một **chương trình migration theo lớp**. Đưa image vào ACR chỉ là bước đầu; cần chuyển các giả định Docker/host sang Kubernetes, tách config và secret, thiết kế RAM/RBAC/RRSA, Ingress và CSI, đồng bộ RDS/OSS/PV, kiểm soát job song song, vận hành GitOps và có runbook cutover/rollback được diễn tập. Chỉ tuyên bố hoàn thành khi **application, dữ liệu, bảo mật, SLO và chi phí** đã được kiểm chứng bằng bằng chứng thực tế.
