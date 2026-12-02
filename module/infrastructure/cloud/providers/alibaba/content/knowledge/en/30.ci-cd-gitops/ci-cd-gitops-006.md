# Triển khai ứng dụng lên ECS, ACK hoặc SAE từ pipeline

## 1. Mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học triển khai và vận hành ứng dụng trên Alibaba Cloud từ tài khoản và phân quyền RAM, mạng VPC, ECS, OSS, cơ sở dữ liệu, container đến serverless, giám sát và bảo mật. Bài này thuộc chương **CI/CD và GitOps** và tập trung vào việc đưa **một phiên bản ứng dụng đã kiểm thử** từ kho mã nguồn lên một trong ba nền tảng chạy: **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)** hoặc **Serverless App Engine (SAE)**.

Sau bài học, người học có thể:

1. Phân biệt các bước **CI, CD, release, deployment** và **GitOps**, xác định vị trí artifact, image registry, cấu hình và secrets trong pipeline.
2. Thiết kế một chuỗi build/test/scan/package/publish/deploy/verify cho ứng dụng Java Spring Boot chạy trên Alibaba Cloud.
3. Triển khai **JAR lên ECS** qua Alibaba Cloud DevOps Flow **VM Deploy** hoặc qua ECS Cloud Assistant khi phù hợp, kèm startup/health/rollback.
4. Triển khai **container image lên ACK** bằng Flow **Kubernetes apply** hoặc theo mô hình **ACK One GitOps** dùng Argo CD.
5. Triển khai **image/JAR lên SAE** qua **Kubectl SAE Publish**, tích hợp plugin SAE cho Jenkins hoặc một công cụ được hỗ trợ.
6. Quản lý quyền RAM, cluster RBAC, xác thực ACR, tách dev/staging/prod, phê duyệt production, giám sát rollout và khôi phục phiên bản.
7. Chẩn đoán các lỗi phổ biến như sai target, registry không truy cập được, readiness không đạt, artifact không chạy hoặc deployment báo thành công nhưng dịch vụ vẫn lỗi.

## 2. Bức tranh chung: từ commit đến phiên bản đang chạy

**CI (Continuous Integration)** xác thực mỗi thay đổi mã nguồn: lấy commit, build, chạy kiểm thử và các bước kiểm tra chất lượng. **CD (Continuous Delivery/Deployment)** làm cho artifact đủ điều kiện được đưa lên môi trường đích; delivery có thể cần bước phê duyệt thủ công trước production, còn continuous deployment tự đẩy khi cổng kiểm soát cho phép.

**Deployment** là thay đổi phiên bản thực thi trên hạ tầng. **Release** là quyết định cho người dùng tiếp cận tính năng/phiên bản; hai việc này có thể tách nhau bằng feature flag, canary hoặc quy tắc chuyển traffic.

Một pipeline tham chiếu:

~~~mermaid
flowchart LR
    G["Git commit + Pull request"] --> C["CI: kiểm tra và build"]
    C --> T["Unit/Integration tests<br/>SAST/Dependency scan"]
    T --> P["Artifact immutable<br/>JAR hoặc OCI image"]
    P --> R{"Target runtime"}
    R -->|ECS| H["Artifact repository / OSS<br/>Flow VM Deploy hoặc Cloud Assistant"]
    R -->|ACK| K["ACR image registry<br/>Flow Kubernetes apply hoặc Argo CD"]
    R -->|SAE| S["ACR image hoặc JAR/OSS<br/>Flow SAE Publish / SAE plugin"]
    H --> V["Health, smoke tests,<br/>metrics và audit"]
    K --> V
    S --> V
    V --> Q{"Đạt ngưỡng?"}
    Q -->|Có| O["Promote hoặc hoàn tất release"]
    Q -->|Không| B["Dừng mở rộng traffic,<br/>rollback/điều tra"]
~~~

**Một commit tạo ra một artifact** là nguyên tắc cốt lõi. Artifact đã qua test ở staging nên được **promote** sang production, không build lại từ cùng source nhưng với dependency/biến môi trường khác khiến binary khác nhau. Các cấu hình riêng môi trường được cấp lúc deploy.

| Thành phần | Trách nhiệm | Ví dụ trên Alibaba Cloud |
| --- | --- | --- |
| Nguồn mã | Lưu lịch sử thay đổi và PR | Codeup, GitHub, GitLab |
| Orchestrator | Chạy pipeline theo trigger, branch và approval | Alibaba Cloud DevOps **Flow**, Jenkins, GitLab CI |
| Build/package | Biên dịch, kiểm thử, tạo artifact | Maven/Gradle, Docker/BuildKit |
| Kho artifact | Lưu JAR/ZIP/tệp triển khai | Flow artifact repository, Packages, OSS |
| Kho image | Lưu container image | Alibaba Cloud Container Registry (**ACR**) |
| Đích ECS | Chạy JAR hoặc container trên máy ảo | ECS + systemd/Docker, Flow VM Deploy |
| Đích ACK | Chạy workload Kubernetes | ACK cluster, Deployment/Service/Ingress |
| Đích SAE | Chạy ứng dụng do nền tảng quản lý | SAE app, image/JAR/WAR |
| Secrets & access | Cấp quyền và cấu hình nhạy cảm | RAM role/STS, KMS Secrets Manager, Kubernetes Secret theo chính sách |
| Quan sát | Xác minh tác động release | SLS, CloudMonitor, Application Real-Time Monitoring Service (ARMS), log của từng nền tảng |

## 3. Chọn ECS, ACK hay SAE

| Tiêu chí | ECS | ACK | SAE |
| --- | --- | --- | --- |
| Đơn vị triển khai | JAR, service hoặc container trên host | Workload/container trong Kubernetes | Ứng dụng được quản lý qua SAE |
| Vận hành máy/cluster | Nhóm tự quản OS, runtime, tiến trình | Nhóm quản cluster, namespace và workload theo chế độ ACK | SAE quản phần lớn hạ tầng runtime |
| Đường pipeline điển hình | Flow **VM Deploy**, Cloud Assistant/API | Flow **Kubernetes apply**, **ACK One GitOps** | Flow **Kubectl SAE Publish**, SAE plugin/API |
| Artifact | JAR/ZIP, container | OCI container image | Image hoặc JAR/WAR/ZIP theo runtime hỗ trợ |
| Health/rollout | Script, systemd, ALB/SLB; nhóm tự thiết kế | Readiness, liveness, rollout, HPA, canary controller | Health, rollback và release strategy của SAE |
| Chi phí/vận hành | Kiểm soát host cao, phải bảo trì OS | Linh hoạt nhất cho workload Kubernetes, chi phí/quản trị cluster | Ít vận hành hạ tầng hơn, phụ thuộc các giới hạn SAE |
| Phù hợp | Hệ thống legacy, yêu cầu cài đặt host đặc thù | Nhiều microservices, chuẩn Kubernetes, đa cluster | Ứng dụng web/microservice cần triển khai nhanh |

**Không coi ba target là ba cú pháp giống nhau.** ACK cung cấp Kubernetes API chuẩn. SAE là nền tảng ứng dụng được quản lý; dù có cơ chế tiếp nhận một tập YAML qua công cụ **kubectl-sae** trong Flow, không có nghĩa đây là một Kubernetes cluster để chạy tùy ý Helm hoặc dùng cùng kubeconfig của ACK. Tài liệu SAE nêu rõ không hỗ trợ deploy Helm chart trực tiếp như ACK.

Trong hệ thống có nhiều dịch vụ, có thể dùng cả ba: một batch job trên ECS, API trên ACK và dịch vụ nhỏ trên SAE. Điều quan trọng là mỗi service có một **pipeline và target identity rõ ràng**, với quy trình build/test và khả năng truy vết thống nhất.

## 4. Mô hình pipeline tham chiếu cho ứng dụng Spring Boot

Ví dụ ứng dụng **orders-api** phục vụ endpoint `/actuator/health`, build bằng Maven, dùng Java 21. Repository tối thiểu:

~~~text
orders-api/
├── pom.xml
├── src/main/java/...
├── src/test/java/...
├── Dockerfile
├── deploy/
│   ├── ecs/
│   │   ├── orders-api.service
│   │   └── deploy.sh
│   ├── ack/
│   │   ├── deployment.yaml
│   │   └── service.yaml
│   └── sae/
│       └── README-deployment.md
└── docs/release-runbook.md
~~~

Các đường dẫn là ví dụ cấu trúc, không yêu cầu tạo thêm file trong bài học này.

### 4.1. Chuỗi stage gợi ý

| Stage | Đầu vào | Việc kiểm tra | Đầu ra / điều kiện qua gate |
| --- | --- | --- | --- |
| Trigger | PR/commit/tag có chữ ký hoặc branch cho phép | Kiểm tra branch, commit SHA, người tạo | Pipeline run gắn commit cụ thể |
| Build | Source tại commit đã chốt | Maven compile/test | JAR và test report |
| Quality/Security | Mã nguồn, dependencies, container | SAST, dependency scan, secrets scan, policy | Không có lỗi chặn theo ngưỡng |
| Package | JAR đã test | Đóng gói artifact/image, sinh checksum/SBOM theo khả năng | Artifact ID/image digest bất biến |
| Publish | Artifact đã qua gate | Đẩy lên Packages/OSS/ACR đúng vùng | Địa chỉ tải về hoặc OCI digest |
| Deploy to dev | Artifact + config dev | Quyền đích, network, migration tương thích | Service đạt health check |
| Promote staging | Cùng artifact | Integration/e2e, kiểm tra dữ liệu | Release candidate được duyệt |
| Prod approval | Artifact staging đã xác minh | Reviewer, change ticket, kế hoạch rollback | Cho phép triển khai theo đợt |
| Prod deploy | Cùng digest/JAR checksum | Rollout, smoke test, metrics | Release được chấp nhận hoặc rollback |

**Không dùng tag `latest` làm bằng chứng phiên bản.** Tag có thể bị gán lại; dùng commit SHA hoặc release version duy nhất và lưu **image digest**/artifact checksum. Với image production, deploy theo digest là lựa chọn dễ truy vết nhất khi nền tảng hỗ trợ.

### 4.2. Build JAR và kiểm thử

Một build step trong Flow hoặc bất kỳ CI runner dùng Maven:

~~~bash
# Chạy từ root repository ứng dụng
mvn -B -ntp clean verify

# Bản phát hành mẫu: tên tệp cố định của quá trình đóng gói
# Giả định cấu hình Maven tạo target/orders-api.jar.
test -s target/orders-api.jar
sha256sum target/orders-api.jar
~~~

Đây là **script minh họa**; tên JAR và bước Maven plugin phụ thuộc `pom.xml` thật. Không dùng `-DskipTests` trong gate phát hành mặc định. Lưu test reports và checksum cùng pipeline run để có bằng chứng.

### 4.3. Tạo image để dùng chung ACK và SAE

~~~dockerfile
# Dockerfile minh họa: CI đã build JAR, container không cần Maven.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/orders-api.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

CI tạo và đẩy image tới ACR:

~~~bash
# Các biến này được cấp trong runner qua cấu hình pipeline.
# IMAGE_URI ví dụ: registry.example.aliyuncs.com/team/orders-api:COMMIT_SHA
test -n "$IMAGE_URI"

docker build --pull -t "$IMAGE_URI" .
docker push "$IMAGE_URI"

# Ghi lại digest từ ACR/build output theo chức năng của runner.
# Không ghi registry credential ra log.
~~~

Trong Flow, ưu tiên step có sẵn **Build Image and Push to ACR (Personal/Enterprise Edition)** với service connection và biến đầu ra image để đỡ tự quản đăng nhập Docker. Ứng dụng trong ACK/SAE phải được cấp quyền **pull** image và có đường mạng tới registry; việc CI push thành công không chứng minh runtime pull được.

### 4.4. Cấu hình và bí mật theo môi trường

- **Không nhúng** DB password, AccessKey, token registry, API key vào JAR/Docker image hoặc `application.yml` trong repo.
- Config ít nhạy cảm (port, feature flag, domain) phân theo môi trường; secrets dùng nguồn được quản lý như KMS Secrets Manager, secret injection hoặc cơ chế tích hợp được phép.
- CI runner dùng RAM role/STS hay service connection được cấp quyền tối thiểu; không dùng credential của tài khoản Alibaba Cloud chủ.
- Mỗi lần deploy phải biết **account, region, namespace/host group, artifact ID, người duyệt và thay đổi DB schema**.

## 5. Chuẩn bị hạ tầng và phân quyền trước deployment

Trước khi tạo pipeline, chuẩn bị các đối tượng sau:

1. **Tài khoản và region:** xác định dev/staging/prod ở đâu; production có thể dùng Alibaba Cloud account riêng.
2. **VPC/vSwitch/security group:** ECS, ACK, SAE kết nối RDS, OSS và ACR theo luồng cần thiết. Không mở SSH/RDP 0.0.0.0/0 chỉ để CI thuận tiện.
3. **Artifact storage:** Packages/OSS cho JAR, ACR cho image; đặt retention đủ để rollback và kiểm tra chi phí lưu trữ.
4. **Đích deploy:** ECS đã cài JDK và service, ACK có namespace/quota/RBAC, SAE đã kích hoạt và có namespace/VPC/application theo phương pháp deploy được chọn.
5. **Pipeline credentials:** kết nối Git, artifact repository, ACR và target runtime; mỗi kết nối giới hạn scope.
6. **Health probes:** endpoint `/actuator/health` có phản ánh dependency cần thiết nhưng không in secrets; phân biệt liveness và readiness để tránh restart loop khi phụ thuộc tạm thời chậm.
7. **Quan sát và rollback:** dashboards, alert, bản release trước, thời gian xử lý khi lỗi và người sở hữu change.

### 5.1. Ma trận quyền theo giai đoạn

| Danh tính | Quyền cần thiết | Không nên có mặc định |
| --- | --- | --- |
| Build runner | Đọc source, đọc dependency, đẩy artifact/image tới repo được giao | Sửa ECS/ACK/SAE production |
| ECS deploy runner/Flow host Runner | Đọc artifact, chạy script triển khai trên host group được chỉ định | Quản trị mọi ECS, thay hệ thống unrelated |
| ACK deploy identity | Update Deployment/ConfigMap/Service trong namespace cần thiết; pull image là quyền runtime riêng | Cluster-admin toàn tổ chức |
| SAE deploy identity | Deploy/release ứng dụng cụ thể trong region/namespace tương ứng, theo policy dịch vụ | Xóa mọi ứng dụng SAE |
| Production approver | Duyệt hoặc từ chối promotion/deployment | Đọc plaintext secrets nếu không cần |
| Application workload identity | Đọc đúng secret và dịch vụ runtime cần gọi | Ghi/xóa registry, quản lý KMS rộng |

RAM là lớp cấp quyền API Alibaba Cloud, còn **Kubernetes RBAC** điều khiển đối tượng trong cluster ACK. Với ACK, cần cả hai lớp khi cấp quyền kết nối cluster và triển khai. Kubeconfig của tài khoản có quyền `cluster-admin` không nên được đặt chung vào pipeline của mọi service.

### 5.2. Quy tắc target an toàn

Một pipeline production chỉ chạy khi kiểm tra những điều kiện đã chốt:

~~~text
Service:        orders-api
Git commit:     6d9f1b2...           (minh họa)
Artifact:       orders-api.jar SHA256 hoặc image@sha256:...
Environment:    prod
Alibaba account: prod-account-alias
Region:         ap-southeast-1
Target:         ECS host-group / ACK cluster+namespace / SAE app+namespace
Release gate:   approved change request
Rollback:       artifact/digest của phiên bản vừa chạy trước đó
~~~

Các chuỗi ID ở đây là placeholder. Nếu job kỳ vọng prod nhưng target thực là dev hoặc ngược lại, phải **fail closed** trước khi triển khai.

## 6. Triển khai JAR lên ECS bằng Alibaba Cloud DevOps Flow

### 6.1. Khi nào dùng VM Deploy?

Flow có pipeline template cho **Java · Test, Build, and Deploy to Alibaba Cloud ECS/Your Own Host**. Theo hướng dẫn hiện hành, sử dụng job **VM Deploy** cho host, nhóm máy (**Host Group**) và **Runner** đã kết nối. Runner nhận artifact và chạy script trên host.

Luồng:

~~~mermaid
sequenceDiagram
    participant C as Commit / CI
    participant F as Alibaba Cloud DevOps Flow
    participant A as Artifact repo
    participant R as Runner trên ECS
    participant E as systemd + Spring Boot
    C->>F: Trigger pipeline
    F->>F: Test / build JAR
    F->>A: Upload artifact
    F->>R: VM Deploy tới host group
    R->>A: Tải đúng artifact version
    R->>E: Chạy deploy.sh với quyền giới hạn
    E-->>R: Startup và health check
    R-->>F: Exit status + logs
    F->>F: Kiểm tra smoke test / metrics
~~~

### 6.2. Chuẩn bị ECS

Giả sử một host Linux trong host group `orders-dev-ecs`:

- JDK 21 được cài sẵn, service account `orders` có quyền đọc thư mục release.
- Ứng dụng chạy dưới **systemd**, không chạy bằng lệnh `nohup java -jar` trôi nổi.
- Cổng ứng dụng chỉ mở từ ALB/SLB hoặc mạng giám sát được phép.
- Runner được cài theo cơ chế Flow, đường outbound tới Flow/artifact repo hoạt động.
- Credential DB và các secrets được cấp ngoài artifact theo phương pháp được phê duyệt.
- Với production nhiều host, có kế hoạch **drain traffic → deploy một phần → health → đưa vào lại → tiếp tục**.

Ví dụ một unit service:

~~~ini
# /etc/systemd/system/orders-api.service — cấu hình minh họa
[Unit]
Description=Orders API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders-api
EnvironmentFile=-/etc/orders-api/runtime.env
ExecStart=/usr/bin/java -jar /opt/orders-api/current/orders-api.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=45
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

File `/etc/orders-api/runtime.env` nếu chứa secrets phải có owner/quyền file nghiêm ngặt và được phân phối từ kho bí mật; tuyệt đối không đóng vào artifact.

### 6.3. Script release có thể rollback

Ví dụ tối giản **deploy.sh** chạy bởi tài khoản deploy đã được phân quyền giới hạn để thao tác thư mục ứng dụng và restart đúng một service:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

ARTIFACT_PATH="$1"  # Đường dẫn tuyệt đối tới JAR do VM Deploy tải về
RELEASE_ID="$2"     # Ví dụ commit SHA ngắn, đã được pipeline xác minh
APP_HOME="/opt/orders-api"
RELEASE_DIR="$APP_HOME/releases/$RELEASE_ID"
CURRENT_LINK="$APP_HOME/current"

test -f "$ARTIFACT_PATH"
test -n "$RELEASE_ID"
# Tránh path traversal nếu release ID đến từ input pipeline.
case "$RELEASE_ID" in
  *[!a-zA-Z0-9._-]*|"") echo "invalid release id" >&2; exit 2 ;;
esac

mkdir -p "$RELEASE_DIR"
install -m 0644 "$ARTIFACT_PATH" "$RELEASE_DIR/orders-api.jar"

PREVIOUS_DIR=""
if test -L "$CURRENT_LINK"; then
  PREVIOUS_DIR="$(readlink -f "$CURRENT_LINK")"
fi

ln -s "$RELEASE_DIR" "$APP_HOME/.next-link"
mv -Tf "$APP_HOME/.next-link" "$CURRENT_LINK"

if ! sudo systemctl restart orders-api; then
  echo "startup failed" >&2
  if test -n "$PREVIOUS_DIR"; then
    ln -s "$PREVIOUS_DIR" "$APP_HOME/.rollback-link"
    mv -Tf "$APP_HOME/.rollback-link" "$CURRENT_LINK"
    sudo systemctl restart orders-api || true
  fi
  exit 1
fi

HEALTHY=0
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS --max-time 3 http://127.0.0.1:8080/actuator/health >/dev/null; then
    HEALTHY=1
    break
  fi
  sleep 2
done

if test "$HEALTHY" -ne 1; then
  echo "health check failed" >&2
  if test -n "$PREVIOUS_DIR"; then
    ln -s "$PREVIOUS_DIR" "$APP_HOME/.rollback-link"
    mv -Tf "$APP_HOME/.rollback-link" "$CURRENT_LINK"
    sudo systemctl restart orders-api || true
  fi
  exit 1
fi

echo "deployed release $RELEASE_ID"
~~~

**Giới hạn của ví dụ:** script cần được tích hợp thực tế với user/quyền `sudo`, đường dẫn artifact và các policy hệ thống của bạn; chưa có distributed lock giữa nhiều job và chưa có ALB drain/traffic switch. Trên **một ECS duy nhất**, lệnh restart thường gây thời gian ngắt dịch vụ. Muốn tránh gián đoạn, dùng tối thiểu nhiều instance sau load balancer và triển khai theo đợt có health gate.

Đừng rollback mù quáng về JAR cũ nếu migration database vừa chạy không tương thích ngược. Thay đổi schema phải theo chiến lược **expand → migrate → contract** hoặc có phương án rollback DB riêng.

### 6.4. Cấu hình job VM Deploy

Trong Flow:

1. Kết nối repository và tạo pipeline từ Java template hoặc thêm job test/build và upload artifact.
2. Vào **Global Settings → Host Group Management**, tạo host group theo môi trường; thêm ECS qua cơ chế kết nối hỗ trợ hoặc cài Runner.
3. Thêm job **VM Deploy**, chọn đúng **artifact name**, host group, download directory và execute user.
4. Đặt deployment script gọi `deploy.sh` của artifact với đường dẫn và release ID do pipeline cung cấp.
5. Đặt **deployment strategy** theo batch; với production, cấu hình tạm dừng sau batch đầu hoặc mỗi batch để kiểm tra.
6. Sau job, chạy smoke test từ đường truy cập của người dùng và xem số liệu tại ALB/ARMS/SLS.

Flow cho phép **host group riêng theo environment** và **Manual Confirmation** giữa các job. Theo tài liệu host deployment, không có tính năng chọn động một môi trường triển khai bất kỳ tại runtime của chính pipeline theo kiểu luôn chỉ một job; vì vậy nên bố trí job/host group và approval rõ ràng.

### 6.5. Phương án thay thế: ECS Cloud Assistant

Nếu không muốn cài Runner trên host hoặc cần thực hiện lệnh quản trị đã duyệt trên một nhóm ECS, pipeline có thể gọi **ECS Cloud Assistant** qua API `RunCommand` hoặc `InvokeCommand`. Điều kiện là instance đang chạy và **Cloud Assistant Agent** hoạt động.

Các API này có thể chạy lệnh từ xa và trả **invocation ID**; pipeline phải kiểm tra **DescribeInvocations/DescribeInvocationResults** để biết kết quả cuối, vì việc gửi yêu cầu thành công chưa chứng minh script đã chạy thành công. Dùng role có quyền thực thi lệnh trên đúng instance và chạy dưới user quyền tối thiểu theo cơ chế hỗ trợ.

Ưu điểm: thực thi lệnh không cần đăng nhập SSH trực tiếp. Nhưng Cloud Assistant không tự cung cấp cơ chế rollout ứng dụng, load balancer drain, transaction rollback hay kiểm tra nghiệp vụ. Cần viết các bước đó trong pipeline/runbook. Không dùng Cloud Assistant để chạy một lệnh từ xa thiếu kiểm soát nội dung hay bỏ qua audit.

## 7. Triển khai container lên ACK từ pipeline

### 7.1. Pipeline push image rồi deploy theo Kubernetes

Đường **push-based CD**:

~~~mermaid
flowchart LR
    CI["Flow/Jenkins CI<br/>Maven test + Docker build"] --> A["ACR repository<br/>image digest"]
    A --> D["Flow Kubernetes apply<br/>cluster connection"]
    D --> C["ACK API server"]
    C --> K["Deployment mới + ReplicaSet"]
    K --> P["Pod pull image từ ACR"]
    P --> H["Readiness/rollout health"]
~~~

Trong **Flow**, bước **Kubernetes apply** hỗ trợ lựa chọn cluster connection, namespace, kubectl version và YAML path; có thể thay biến image trong manifest bằng **đầu ra của bước build/push ACR**. Trước khi deploy, kết nối cluster phải có quyền trong namespace đích.

### 7.2. Manifest Deployment và Service

Ví dụ `deploy/ack/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-dev
  labels:
    app: orders-api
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
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          # Flow thay giá trị image bằng output build theo cấu hình step.
          image: registry.example.aliyuncs.com/team/orders-api:sha-from-ci
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 15
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 768Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders-dev
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Manifest minh họa giả định Spring Boot đã bật **Actuator readiness/liveness probes** ở đúng path; nhiều cấu hình ứng dụng chỉ có `/actuator/health`, nên phải xác minh endpoint thật trước khi deploy. Ngoài ra cần tạo namespace `orders-dev`, policy truy cập image, cấu hình môi trường và quyền workload tương ứng.

**Tại sao cần readiness?** Pod có thể ở trạng thái Running nhưng ứng dụng chưa sẵn sàng tiếp nhận traffic (đang khởi động JVM, kết nối database). Readiness không đạt sẽ giữ pod khỏi endpoints của Service và khiến rollout chưa được xem là thành công. Liveness dùng phát hiện tiến trình cần restart; cấu hình quá nghiêm ngặt có thể gây vòng lặp restart không cần thiết.

### 7.3. Bước deploy và xác minh ACK

Với luồng CI deploy trực tiếp:

~~~bash
# Chạy tại runner đã được cấp kubeconfig/RBAC cho đúng ACK namespace.
kubectl -n orders-dev apply -f deploy/ack/
kubectl -n orders-dev rollout status deployment/orders-api --timeout=5m
kubectl -n orders-dev get deployment orders-api
kubectl -n orders-dev get pods -l app=orders-api
~~~

Ở bước build của Flow, cần truyền **image URI** mới vào manifest (qua template variables của Kubernetes apply) trước khi apply; nếu luôn giữ image cũ trong Git, câu lệnh `kubectl apply` có thể không tạo ra lần rollout mới. Với CLI tự viết, một lựa chọn là `kubectl set image deployment/orders-api orders-api="$IMAGE_URI"`, nhưng không chạy song song cơ chế này với một controller GitOps đang đồng bộ cùng workload.

**Phân biệt:** `kubectl apply` thành công chỉ chứng minh API server nhận manifest; phải chạy `kubectl rollout status`, smoke test và theo dõi metrics mới xác nhận release phục vụ được.

### 7.4. Quyền pull image từ ACR

Một pod không pull được image thường hiển thị `ImagePullBackOff`. Hãy kiểm tra:

- Đường dẫn registry, namespace/repository, tag hoặc digest thực sự tồn tại.
- VPC/region, DNS, route và địa chỉ registry có thể truy cập từ node/pod.
- Quyền pull trên ACR và cơ chế xác thực runtime.
- **imagePullSecrets** (Kubernetes Secret) nếu dùng cơ chế thông thường, hoặc add-on **aliyun-acr-credential-helper** khi phiên bản, loại ACR và cluster cho phép.

ACR Enterprise Edition có khả năng dùng credential helper để tránh tự phân phối thông tin đăng nhập dài hạn. Tài liệu có các giới hạn riêng với Personal Edition và thời điểm tạo instance, đặc biệt với truy cập khác region; không được giả định mọi cluster/ACR đều hỗ trợ image pull không mật khẩu.

## 8. ACK One GitOps: pipeline xây artifact, Git quyết định phiên bản triển khai

**GitOps** dùng Git repository chứa *desired state* của ứng dụng làm nguồn sự thật. Với ACK One GitOps, **Argo CD** theo dõi repository và đồng bộ trạng thái cluster để khớp cấu hình đã duyệt.

Khác biệt hai mô hình:

| Khía cạnh | Push CD bằng pipeline | Pull GitOps với Argo CD |
| --- | --- | --- |
| Ai gọi apply vào cluster? | Job CI/CD dùng kubeconfig/cluster connection | Argo CD controller có quyền đồng bộ |
| Cái gì là trạng thái mong muốn? | Manifest/artifact mà job chuyển vào khi chạy | Commit trong GitOps deployment repository |
| Cách promote phiên bản | Chạy job deploy tới target khác | PR/commit thay image digest/config cho môi trường đích |
| Drift | Phải có job/kiểm tra riêng | Controller phát hiện khác biệt và có thể đồng bộ theo policy |
| Quyền developer | Có thể cần qua pipeline deploy | Có thể chỉ cần quyền thay đổi Git/review |
| Rủi ro | Pipeline có quyền API cluster trực tiếp | Controller có quyền điều khiển cluster; Git repo và policy sync phải bảo vệ |

Ví dụ tách hai repository:

~~~text
app-source/
  src/
  pom.xml
  Dockerfile

app-deploy/
  environments/
    dev/orders-api/deployment.yaml
    staging/orders-api/deployment.yaml
    prod/orders-api/deployment.yaml
  argocd/
    applications/
~~~

Luồng ACK One:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant CI as CI pipeline
    participant ACR as Container Registry
    participant Git as Deployment Git Repo
    participant CD as ACK One Argo CD
    participant ACK as ACK cluster
    Dev->>CI: Commit source
    CI->>CI: Test, scan, build
    CI->>ACR: Push immutable image
    CI->>Git: PR cập nhật digest ở dev
    Dev->>Git: Review/merge
    Git-->>CD: Đã có revision mới
    CD->>ACK: Reconcile manifest
    ACK-->>CD: Health/sync status
    Note over Git,ACK: Staging/Prod promote qua PR + approval riêng
~~~

ACK One GitOps có tài liệu thực hành dùng **ACR Enterprise Edition** với **image updater** để ghi image mới vào deployment repo và Argo CD đồng bộ Dev. Tùy chính sách, Staging/Production cần người vận hành promote và có thể sử dụng Argo Rollouts hoặc Kruise Rollout cho canary. Cần cấu hình đúng **sync mode**, **target cluster**, **branch/repo access** và **image updater**; không mặc định cứ push image thì production tự triển khai.

**Quy tắc nhất quán:** một workload chỉ có một hệ thống chịu trách nhiệm cập nhật desired state tại một thời điểm. Nếu Argo CD bật self-heal mà pipeline ngoài luồng chạy `kubectl set image`, controller có thể đưa cluster về image ghi trong Git. Muốn rollback GitOps, revert hoặc tạo commit có chủ đích trỏ lại digest hợp lệ, rồi để Argo CD sync; không chỉ đổi pod trực tiếp.

## 9. Triển khai ứng dụng lên SAE từ pipeline

### 9.1. Đặc điểm SAE

**Serverless App Engine (SAE)** quản lý vòng đời ứng dụng trên nền tảng serverless; ứng dụng có thể nhận **container image** hoặc **JAR/WAR/ZIP** tùy runtime. Nhóm phát triển chủ yếu quản application, cấu hình môi trường, resource, release strategy và health, thay vì tự quản ECS/cluster.

Trước khi chạy:

1. Kích hoạt SAE ở region được hỗ trợ.
2. Chuẩn bị VPC/vSwitch, namespace và ứng dụng phù hợp.
3. Chọn deployment method từ lúc tạo ứng dụng: image hay code package theo hỗ trợ. Một số luồng update yêu cầu phương thức deploy trùng với phương thức khi tạo app.
4. Gắn quyền RAM/service connection để pipeline chỉ deploy app được phép.
5. Nếu dùng image, xác nhận SAE có thể pull ảnh từ ACR và thiết lập kết nối mạng cần thiết.
6. Xác định release strategy: single batch, phased hoặc canary tùy bản/edition và tính năng.

**Cẩn trọng:** redeploy một ứng dụng với một instance và chiến lược thay toàn bộ có thể làm gián đoạn dịch vụ. Muốn hạn chế downtime cần đủ replica/capacity, health check, lộ trình rollout phù hợp và kiểm thử.

### 9.2. Đường triển khai A: Apsara DevOps Flow + Kubectl SAE Publish

Alibaba Cloud công bố một workflow cho SAE như sau:

~~~text
Git (orders-api)
   -> CI test/build
   -> Build Image and Push to ACR
   -> Job "Kubectl SAE Publish"
      Region      : region SAE đã chọn
      Namespace   : namespace SAE của môi trường
      YAML Path   : manifests dành cho SAE
      IMAGE       : output image URL của build step
   -> Xem logs thay đổi / ứng dụng trong SAE console
   -> Smoke test và health gate
~~~

Trong Flow, bước publish chuyên dụng có tên **Kubectl SAE Publish** và công cụ thực thi phía sau là **kubectl-sae**. Nó **không** tương đương với việc đăng nhập một ACK cluster rồi chạy kubectl chuẩn. Dù sử dụng cú pháp manifest Kubernetes tương thích theo tài liệu SAE, phải đối chiếu danh sách tài nguyên/thuộc tính được **SAE hỗ trợ**. Đây không phải đường để triển khai Helm trực tiếp.

Các bước theo trình tự:

1. Tạo pipeline, kết nối source repo; dùng bước Maven test/build.
2. Thêm bước **Build Image and Push to ACR** theo edition registry. Tạo tag chứa commit hoặc phiên bản và lưu image URI/digest.
3. Thêm job **Kubectl SAE Publish**, chọn region + namespace, cấu hình YAML Path.
4. Gán biến image trong mẫu YAML với output của build step, không nhập tag thủ công có thể lệch.
5. Kiểm tra service connections tới Git, ACR và SAE, đồng thời quyền và địa chỉ mạng.
6. Chạy pipeline; theo dõi thay đổi, kết quả job và trạng thái ứng dụng trong SAE console.
7. Đợi ứng dụng hoàn tất cập nhật rồi chạy smoke tests từ endpoint thực.

**Điểm dễ nhầm:** log có dòng biểu thị manifest đã được áp dụng nhưng trạng thái ứng dụng vẫn đang `PUBLISHING`. Khi đó pipeline chưa nên tuyên bố nghiệp vụ đã sẵn sàng cho người dùng. Cần xác minh **READY/AVAILABLE**, trạng thái phiên bản và health/business endpoint.

Nếu có nhiều manifest SAE và cần thứ tự cứng giữa các thao tác, không dựa vào thứ tự file trong một thư mục: hướng dẫn SAE lưu ý thứ tự xử lý nhiều YAML không bảo đảm. Hãy chia thành nhiều stage có dependency và gate tường minh.

### 9.3. Đường triển khai B: Jenkins + SAE plugin

Nếu tổ chức đang dùng Jenkins, tài liệu Alibaba Cloud có **sae-jenkins-plugin**. Plugin hỗ trợ deploy image hoặc package theo cấu hình app, region, namespace, Target Object và update strategy. Với pipeline Jenkins, công cụ **Snippet Generator** có step **saeClient: Deploy into SAE** để sinh syntax đúng cho phiên bản plugin.

Quy trình:

1. Cài và cấu hình plugin tương thích Jenkins.
2. Thêm credentials vào Jenkins Credentials hoặc cơ chế secret quản lý tập trung, cấp theo quyền tối thiểu; không ghi AccessKey trong `Jenkinsfile`.
3. Ở stage build, tạo JAR hoặc image, lưu artifact URI.
4. Ở stage release, sinh invocation `saeClient` từ Snippet Generator, điền namespace, app ID, Target Object và release strategy.
5. Theo dõi plugin job rồi kiểm tra SAE console/endpoint; tách approval cho production.

Không nên copy một snippet plugin từ phiên bản khác mà không kiểm chứng tham số, vì API/plugin có thể thay đổi. Nếu pipeline dùng API OpenAPI trực tiếp, cần polling trạng thái **change order/deployment** thay vì chỉ kiểm tra lệnh gọi API đã nhận request.

## 10. Cấu trúc nhiều môi trường và promotion

Một tổ chức thường cần ba môi trường:

| Môi trường | Trigger | Gate | Quyền thực thi | Mục tiêu |
| --- | --- | --- | --- | --- |
| dev | Merge vào nhánh tích hợp | Test + scan cơ bản | Role dev, namespace/host group dev | Phản hồi nhanh |
| staging | Release candidate/PR hoặc promote từ dev | Integration, e2e, smoke, kiểm thử migration | Role staging riêng | Xác minh đủ điều kiện release |
| prod | Tag/release được duyệt | Approval, security/quality gate, maintenance policy | Role prod giới hạn | Release an toàn và có audit |

**Promotion đúng:** ở staging, lưu `artifact checksum / image digest` đã kiểm thử; khi deploy prod dùng **chính artifact đó**. Chỉ thay các config/environment references, không build lại thành một binary khác.

Các phương án production:

- **ECS:** host group prod riêng, từng batch qua ALB/SLB, tạm dừng sau batch đầu và kiểm tra metrics.
- **ACK push CD:** namespace/cluster production riêng, rolling update với readiness; có thể canary qua controller tương thích nếu đã được cài.
- **ACK GitOps:** PR thay desired-state Git ở overlay prod; Argo CD sync sau approval, theo dõi health.
- **SAE:** chọn strategy hỗ trợ ở bản/edition đang dùng, theo dõi app change order/health trước khi tăng traffic.

Đừng coi namespace là ranh giới bảo mật đầy đủ: một tài khoản có quyền quản trị cluster hoặc cloud account rộng vẫn có thể thao tác ra ngoài namespace. Dùng **RAM, Kubernetes RBAC, namespace policies và role deployment** phối hợp.

### 10.1. Data migration trong pipeline

Triển khai ứng dụng thường đi kèm migration schema. Nếu chạy migration trước deployment:

1. Kiểm tra thay đổi có **tương thích ngược** với phiên bản cũ đang phục vụ không.
2. Dùng công cụ như Flyway/Liquibase ở stage riêng có owner/quyền giới hạn, không cho mọi pod cùng chạy migration không điều phối.
3. Đảm bảo transaction và backup/restore DB phù hợp.
4. Chỉ chuyển traffic sau khi schema và ứng dụng đạt validation.
5. Khi rollback binary, xác nhận schema mới vẫn tương thích; nếu không cần kế hoạch forward-fix hoặc rollback DB chuyên biệt.

Đây là lý do một nút "rollback image" không đủ để phục hồi mọi lỗi dữ liệu.

## 11. Health gate, rollout và rollback

### 11.1. Phân biệt ba mức thành công

| Mức | Ví dụ tín hiệu | Chưa bảo đảm |
| --- | --- | --- |
| Lệnh deploy thành công | VM Deploy exit 0, kubectl apply trả 0, SAE publish request accepted | Ứng dụng đã khởi động |
| Runtime sẵn sàng | systemd active; ACK Deployment Available; SAE READY | Request nghiệp vụ hoạt động |
| Release đạt mục tiêu | Smoke test, error rate, p95 latency, DB success, traffic/routing | Không có lỗi dài hạn ở mọi use case |

Đừng đặt pipeline thành công ở mức đầu tiên. Production nên có ít nhất health gate và một bài kiểm tra nghiệp vụ chỉ đọc/không gây tác dụng phụ nguy hiểm.

### 11.2. Rollback theo nền tảng

| Nền tảng | Cách phục hồi thường gặp | Điều kiện |
| --- | --- | --- |
| ECS | Tái triển khai artifact cũ qua VM Deploy hoặc đổi current symlink và restart; phục hồi host batch | Artifact cũ còn lưu; schema/config vẫn tương thích |
| ACK push | Rollout undo khi revision cũ còn, hoặc apply manifest/image digest đã duyệt | RevisionHistory và registry còn image; policy không chặn |
| ACK GitOps | Revert PR/commit ở deployment repo, để Argo CD sync về digest hợp lệ | Git chứa desired-state đúng, controller healthy |
| SAE | Dùng release history/rollback hỗ trợ hoặc redeploy artifact/image phiên bản cũ qua pipeline | Edition/method hỗ trợ, artifact còn sẵn và app state hợp lệ |

Với Flow **VM Deploy**, một rollback theo lịch sử thực chất **chạy lại artifact + deploy script cũ**, không phải khôi phục trạng thái hệ điều hành hay database. Tài liệu Flow nêu package lịch sử chỉ giữ **30 ngày** trong cơ chế đó; cần lưu artifact release đủ lâu ở kho chính nếu yêu cầu rollback dài hơn.

### 11.3. Quy trình tự động dừng khi xấu đi

~~~mermaid
flowchart TD
    A["Triển khai 1 batch / canary"] --> B["Chờ READY và chạy smoke"]
    B --> C{"Health + SLO đạt?"}
    C -->|Có| D["Mở rộng tới batch kế tiếp"]
    C -->|Không| E["Dừng promotion / chuyển traffic an toàn"]
    D --> F{"Đã hết batch?"}
    F -->|Chưa| B
    F -->|Rồi| G["Đóng release, ghi audit"]
    E --> H["Rollback artifact/config phù hợp"]
    H --> I["Điều tra log, metrics, DB migration"]
~~~

Metric gợi ý: tỷ lệ HTTP 5xx, p95/p99 latency, tỷ lệ request thành công, JVM heap/GC, pod restart, liveness/readiness failure, tỷ lệ kết nối RDS lỗi, SLB target health và tỷ lệ timeout. Đặt ngưỡng theo baseline thực, không dùng một ngưỡng cứng cho mọi ứng dụng.

## 12. Bảo mật chuỗi cung ứng và vận hành pipeline

### 12.1. Các điểm kiểm soát

- **Source:** branch protection, PR review, commit traceability, yêu cầu người duyệt riêng cho production và các thay đổi pipeline.
- **Dependencies:** khóa version phù hợp, dùng kho Maven được kiểm soát, theo dõi CVE, nguồn image nền đáng tin cậy.
- **Build:** runner tách quyền build/deploy, log có che bí mật, artifact chứa checksum/SBOM/signature nếu tổ chức hỗ trợ.
- **Registry:** ACR private repository, phân quyền push/pull tách biệt; quản lý image immutability/lifecycle theo gói.
- **Runtime:** image chạy non-root khi có thể, filesystem/egress hợp lý, quota CPU/memory, network policy phù hợp.
- **Credential:** IAM/RAM role/STS và service connection ngắn hạn; không nhúng AccessKey vào `Dockerfile`, manifest Git hoặc pipeline log.
- **Audit:** lưu source SHA, artifact digest, target và người phê duyệt trong release record; liên hệ ActionTrail với CI job và thay đổi cloud khi hỗ trợ.
- **Environment:** production tách quyền và approval; kiểm soát ai có thể chạy pipeline ở branch không tin cậy.

### 12.2. Đặc biệt với pull request từ nguồn không tin cậy

PR từ fork có thể chứa lệnh build/script do người đóng góp kiểm soát. **Không chạy PR không tin cậy trong runner có production secret hoặc quyền triển khai.** Dùng runner sandbox chỉ đủ quyền test, không cấp production credential và chỉ có quyền publish artifact đã được duyệt theo quy trình.

### 12.3. Phân biệt deploy identity và workload identity

Ví dụ ACK pipeline có quyền cập nhật Deployment trong `orders-dev`; ứng dụng khi chạy có quyền đọc một KMS secret hoặc truy cập OSS bucket. **Hai quyền không nên dùng chung một danh tính**. SAE/ECS cũng tương tự: quyền deploy service khác quyền runtime gọi RDS/OSS. Điều này giúp giới hạn tác động nếu một pod hoặc pipeline bị chiếm quyền.

## 13. Xử lý sự cố theo từng target

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| CI compile thành công nhưng JAR deploy không chạy | Sai tên artifact, thiếu JDK trên ECS, unit systemd sai | `jar` thật, đường dẫn download, `systemctl status`, `journalctl -u` |
| Flow VM Deploy xanh nhưng ứng dụng không chạy | Chỉ download artifact, thiếu script restart | Deployment script field, exit code, process, health endpoint |
| ECS Runner offline | Runner chưa cài/không kết nối Flow, DNS/egress bị chặn | Host Group Management, runner status, mạng outbound |
| Pipeline ECS kết thúc quá sớm, chưa biết kết quả | Gọi Cloud Assistant API bất đồng bộ | Poll `DescribeInvocations/DescribeInvocationResults` theo invocation ID |
| ACK `ImagePullBackOff` | Sai image URI, thiếu quyền ACR, kết nối mạng | `kubectl describe pod`, registry credentials/credential helper, VPC |
| ACK `CrashLoopBackOff` | JVM startup lỗi, config/secrets sai, OOM | Pod logs, `kubectl describe`, resource limits, startup config |
| ACK rollout timeout | Readiness không đạt, thiếu capacity, quota, pending pod | `kubectl rollout status`, events, scheduler/quota, readiness |
| ACK deploy bị Argo CD sửa ngược | Push CD và GitOps cùng quản một workload | Reconcile desired-state trong Git, bỏ thao tác ngoài luồng |
| SAE publish accepted nhưng API lỗi | App đang `PUBLISHING`, health/config sai | SAE application/change status, logs, endpoints, smoke |
| SAE không nhận Helm chart | SAE không phải cluster Helm đích | Dùng image/JAR, Kubectl SAE Publish hoặc plugin/API hỗ trợ |
| Image push ACR thành công, deploy không pull được | ACR Enterprise network ACL hoặc quyền runtime khác quyền CI | Build cluster egress whitelist, ACR endpoint và pull identity |
| Deploy prod nhầm namespace/account | Target env được cấu hình rộng hoặc thiếu preflight | Dừng job, xác minh role/region/cluster/app, giới hạn pipeline |
| Rollback binary xong vẫn lỗi DB | Migration không tương thích, schema đã thay đổi | Kiểm tra migration history, chạy phương án forward-fix/DB recovery |

Khi lỗi xảy ra, thu thập **pipeline run ID, commit, artifact digest, target, timestamp, deployment event, logs và metrics**. Không sao chép credential hoặc toàn bộ tệp môi trường có secrets vào issue tracker.

## 14. Bài thực hành: cùng một ứng dụng, ba nhánh triển khai

### 14.1. Mục tiêu và phạm vi

Tạo một Spring Boot **orders-api** nhỏ có endpoint `/actuator/health` hoặc `/health` và một endpoint `/version` trả về commit SHA đã build. Môi trường lab cần đủ quyền để tạo các tài nguyên thử nghiệm. **Không dùng production thật** và không triển khai đồng loạt lên cả ba target nếu ngân sách không cho phép.

Bài lab có thể triển khai một target chính và phân tích hai target còn lại; để đạt toàn bộ mục tiêu, người học thử từng môi trường có đủ điều kiện.

### 14.2. Chuẩn bị chung

1. Tạo repo Git, CI pipeline và một Java test đơn giản.
2. Cấu hình build với `mvn clean verify`; CI fail nếu test sai.
3. Lưu JAR trên artifact repository/OSS hoặc image trên ACR theo target.
4. Gắn release version bằng Git SHA; lưu artifact checksum/digest.
5. Cấp quyền pipeline theo môi trường, không dùng credential tài khoản chủ.
6. Tạo một health endpoint và xuất version/commit trong log và response **không nhạy cảm**.

### 14.3. Nhánh A — ECS

1. Tạo ECS lab, cài JDK và service user; mở chỉ cổng ứng dụng cần thiết từ nguồn thử nghiệm/SLB.
2. Cài Runner và thêm host vào host group `orders-dev-ecs`.
3. Trong Flow, tạo VM Deploy lấy artifact JAR và script `deploy.sh`.
4. Release version `v1`, xác minh `/health` và `/version`.
5. Release `v2`, quan sát log/startup/health. Dùng artifact `v1` để thử rollback.
6. Với nhiều host, thực hành batch và pause; nếu chỉ một host, ghi nhận downtime khi restart.

**Tiêu chí:** sau job, systemd active, endpoint trả version đúng, artifact SHA khớp commit; rollback dùng JAR cũ thực sự.

### 14.4. Nhánh B — ACK

1. Tạo namespace lab, deploy identity có RBAC đúng namespace và quyền pull ACR.
2. CI build/push image lên ACR với tag SHA.
3. Dùng Flow Kubernetes apply và truyền image output vào manifest Deployment/Service.
4. Chạy `kubectl rollout status` và kiểm tra ba replicas Ready.
5. Cố ý deploy image có tag không tồn tại trong namespace lab; quan sát `ImagePullBackOff`, sửa tag và kiểm tra hồi phục.
6. Nếu dùng GitOps, chuyển sang overlay GitOps riêng, để Argo CD là chủ thể duy nhất sync, cập nhật image qua PR.

**Tiêu chí:** `Ready` đạt, endpoint version đúng, image digest được ghi nhận; kết quả thay đổi GitOps không bị job push ngoài luồng ghi đè.

### 14.5. Nhánh C — SAE

1. Kích hoạt SAE, tạo namespace và app thử nghiệm theo image deployment.
2. CI build/push image ACR.
3. Thêm **Kubectl SAE Publish** vào Flow, chỉ định đúng region, namespace, YAML path và biến image theo output build.
4. Chạy pipeline; kiểm tra trạng thái app đã hoàn tất `PUBLISHING` và endpoint sẵn sàng.
5. Deploy bản `v2`; kiểm tra cập nhật version, chọn release strategy hỗ trợ. Sau đó dùng cơ chế release/rollback được phiên bản SAE hỗ trợ để thử đưa về `v1`.

**Tiêu chí:** pipeline publish đúng app và namespace; runtime phục vụ đúng image, health đạt; có bản ghi change/release.

### 14.6. Bảng thu thập bằng chứng

| Thông tin | ECS | ACK | SAE |
| --- | --- | --- | --- |
| Commit SHA | Ghi ở VM Deploy | Image/manifest annotation | Image/SAE release info |
| Artifact | JAR checksum | Image digest | Image digest hoặc package checksum |
| Target | Host group/instance | Cluster + namespace | Region + namespace + app |
| Rollout status | Runner/systemd + health | Deployment rollout/Ready | App/change order/health |
| Smoke test | HTTP endpoint | HTTP qua Service/Ingress | HTTP qua SAE endpoint/SLB |
| Rollback thử nghiệm | Artifact cũ | Manifest/digest cũ | Release history hoặc redeploy |
| Audit | Pipeline + host logs | Pipeline/Argo + Kubernetes events | Pipeline + SAE logs |

### 14.7. Nghiệm thu

- [ ] CI có test fail thì không publish/deploy artifact.
- [ ] Một Git SHA tạo một artifact và có checksum/digest truy vết được.
- [ ] Các môi trường dùng role, host group/namespace/app target rõ ràng.
- [ ] Không có plaintext AccessKey/password trong repo, image, logs hay artifact.
- [ ] Deployment được xác minh bằng readiness/health và smoke test.
- [ ] Rollback được thử, biết rõ giới hạn với migration dữ liệu.
- [ ] Pipeline ghi lại commit, release, target, người duyệt và kết quả theo thời gian.
- [ ] Hệ thống có người sở hữu cảnh báo khi rollout lỗi hoặc request 5xx tăng.

## 15. Câu hỏi tự kiểm tra

1. Vì sao pipeline báo "upload image thành công" chưa đồng nghĩa với việc pod ACK có thể chạy?
2. Sự khác biệt giữa **VM Deploy** và **Cloud Assistant RunCommand** khi triển khai ứng dụng lên ECS là gì?
3. Vì sao nên dùng image digest/artifact checksum thay cho việc deploy mọi môi trường bằng tag `latest`?
4. Một ứng dụng ACK đang được Argo CD quản lý. Điều gì có thể xảy ra nếu CI đồng thời chạy `kubectl set image`?
5. SAE có hỗ trợ một bước chuyên dụng nhận YAML trong Flow. Vì sao không thể vì thế mà coi SAE là ACK cluster?
6. Khi nào rollout báo thành công nhưng người dùng vẫn gặp lỗi? Cần thêm gate nào?
7. Vì sao rollback binary cũ có thể thất bại khi database đã được migration?
8. Làm thế nào để CI của PR từ fork không sử dụng được production secret?
9. Một ECS production đang có một instance duy nhất. Vì sao systemd restart có thể làm gián đoạn dù script `deploy.sh` trả 0?
10. Cần ghi những dữ liệu nào để tìm lại chính xác bản release và sự kiện xảy ra khi rollback?

**Gợi ý trả lời:** (1) Runtime còn phụ thuộc mạng, registry credentials và image digest/tag đúng. (2) VM Deploy xử lý artifact/host group/script; Cloud Assistant thực thi lệnh từ xa và phải tự xây rollout/polling. (3) Digest/checksum định danh artifact đã test, tránh tag bị ghi đè. (4) Argo CD có thể reconcile về Git. (5) Kubectl SAE Publish dùng API/công cụ chuyên dụng và giới hạn của SAE, không phải Kubernetes API tiêu chuẩn toàn quyền. (6) Dùng runtime health, smoke và SLO/error-rate gate. (7) Schema mới có thể không tương thích với app cũ. (8) Tách runner/test identity với deploy identity. (9) Không có replica để nhận traffic khi process dừng. (10) Commit, checksum/digest, target, pipeline ID, người phê duyệt, health/metrics và change logs.

## 16. Tài liệu tham khảo

Ưu tiên tài liệu Alibaba Cloud chính thức. Tên step trên Flow, phiên bản SDK/CLI, hỗ trợ ACR và SAE có thể thay đổi theo thời điểm, vùng và edition; đối chiếu giao diện hiện hành trước khi vận hành production.

1. [Alibaba Cloud DevOps Flow — Create your first pipeline](https://www.alibabacloud.com/help/en/yunxiao/user-guide/create-the-first-pipeline) — tạo pipeline build/test và artifact.
2. [Alibaba Cloud DevOps Flow — Deploy artifacts to hosts](https://www.alibabacloud.com/help/en/yunxiao/user-guide/host-deployment-1) — Host Group, Runner, VM Deploy, release batching và rollback.
3. [Alibaba Cloud DevOps — Implement CI/CD in a VPC](https://www.alibabacloud.com/help/en/yunxiao/getting-started/how-to-implement-ci-cd-in-a-vpc-network-environment) — đường build runner, artifact, ACR và target.
4. [Alibaba Cloud DevOps Flow — Use Kubernetes kubectl to release applications](https://www.alibabacloud.com/help/en/yunxiao/user-guide/kubernetes-kubectl-released-1) — Kubernetes apply, cluster connection, namespace, image variables.
5. [Container Service ACK One — GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — ACR image updater, Argo CD, canary và promote theo môi trường.
6. [Container Service ACK One — Get started with GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops) — kích hoạt GitOps và kết nối repository/cluster.
7. [Alibaba Cloud Container Registry — Configure access credentials](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-credentials) — push/pull image bằng credential và quyền ACR.
8. [ACR — Credential-free image pulling](https://www.alibabacloud.com/help/en/acr/user-guide/non-secret-pulling-container-image) — điều kiện và lưu ý dùng credential helper.
9. [SAE — Deploy applications](https://www.alibabacloud.com/help/en/sae/sae-application-deployment/) — image/package deployment và giới hạn Helm.
10. [SAE — Deploy applications from Apsara DevOps with Kubernetes YAML](https://www.alibabacloud.com/help/en/sae/create-an-apsara-devops-pipeline-to-deploy-applications-by-using-kubernetes-yaml-files) — Kubectl SAE Publish và biến image.
11. [SAE — Build a deployment job with Jenkins plugin](https://www.alibabacloud.com/help/en/sae/use-an-sae-plug-in-in-jenkins-to-build-a-job-for-application-deployment) — Jenkins saeClient, image/JAR và rollback strategy.
12. [SAE — Deploy an application in a single batch](https://www.alibabacloud.com/help/en/sae/single-batch-release-for-an-application) — lưu ý restart và tác động tới dịch vụ.
13. [ECS — Cloud Assistant overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10) — thực thi lệnh trên ECS và điều kiện sử dụng.
14. [ECS — RunCommand API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runcommand) — lệnh bất đồng bộ, invocation và kiểm tra kết quả.
15. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling update, readiness và rollback của Deployment.
