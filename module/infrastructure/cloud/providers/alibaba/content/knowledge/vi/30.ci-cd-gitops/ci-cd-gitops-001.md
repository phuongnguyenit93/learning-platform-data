# Thiết kế pipeline build, kiểm thử và triển khai lên Alibaba Cloud

> **Chương:** CI/CD và GitOps  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` – xây dựng và vận hành ứng dụng trên Alibaba Cloud với RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, tích hợp sự kiện; đồng thời bảo đảm an toàn, mở rộng, giám sát và kiểm soát chi phí.  
> **Phạm vi:** Xây dựng pipeline cho một ứng dụng Java/Spring Boot, sử dụng Alibaba Cloud DevOps (Flow), Container Registry (ACR), Container Service for Kubernetes (ACK), và lựa chọn GitOps bằng ACK One/Argo CD; so sánh đường triển khai ECS và Serverless App Engine (SAE). Các tên dịch vụ, miền, phiên bản và ngưỡng đều mang tính minh họa.

Một pipeline chỉ chạy `mvn package` rồi đẩy bản mới lên máy chủ chưa đủ bảo đảm phát hành có thể tin cậy. Thay đổi mã nguồn có thể vượt qua unit test nhưng thất bại khi kết nối RDS, image có lỗ hổng chưa vá, hoặc cấu hình Kubernetes xóa mất replica đang nhận traffic. Một pipeline tốt phải nối được **mã nguồn → bằng chứng kiểm thử → artifact bất biến → cấu hình triển khai → trạng thái ứng dụng thực tế**, đồng thời biết dừng khi một cổng chất lượng không đạt.

## 1. Mục tiêu và tình huống thực tế

Sau bài học, người học có thể:

1. Phân biệt **CI**, **continuous delivery**, **continuous deployment** và **GitOps**; xác định lúc nào thay đổi được tự động phát hành và lúc nào cần phê duyệt.
2. Thiết kế chuỗi build, test, kiểm tra bảo mật, đóng gói, publish, triển khai staging, smoke test, quảng bá production và hậu kiểm.
3. Tổ chức artifact bằng **JAR checksum** và **container image digest**, bảo đảm đúng bản đã kiểm thử được đưa qua các môi trường.
4. Chọn công cụ phù hợp: Alibaba Cloud DevOps Flow/Codeup, ACR, ACK, SAE, ECS, ROS, ActionTrail, SLS, ARMS và CloudMonitor.
5. Định nghĩa quyền pipeline bằng RAM/STS/OIDC hoặc service connection có kiểm soát, tách trách nhiệm build và production deploy.
6. Sử dụng Kubernetes readiness/rolling update và Argo CD GitOps để phát hành, theo dõi cấu hình lệch và rollback đúng nguồn sự thật.
7. Đặt quality gates, theo dõi DORA/SLO, điều tra pipeline lỗi và quản lý chi phí runner, registry, cluster và traffic dự phòng.

**Tình huống:** Dịch vụ `orders-api` dùng Java 21 và Spring Boot, kết nối ApsaraDB RDS qua VPC, xử lý đơn hàng và chạy 3 replica trong ACK. Trước đây kỹ sư build JAR trên máy cá nhân, đẩy image mang tag `latest` rồi sửa Deployment bằng tay. Khi version mới gây lỗi, không ai biết image chính xác, unit test nào đã chạy và bản nào đang ở production. Đội chuyển sang CI/CD có release ID gắn với Git commit và image digest, kiểm thử staging, xác nhận từ metric rồi mới cập nhật GitOps repo production.

## 2. Thiết kế tổng thể của pipeline

### 2.1. Luồng từ code tới người dùng

~~~mermaid
flowchart LR
    D["Developer / Pull Request"] --> G["Git / Codeup"]
    G --> CI["Flow / CI runner: build + unit/integration tests"]
    CI --> Q{"Quality & security gates?"}
    Q -- "Không đạt" --> X["Dừng, lưu báo cáo"]
    Q -- "Đạt" --> I["Đóng gói và push ACR"]
    I --> S["Staging deploy"]
    S --> T["Smoke / E2E / load checks"]
    T --> P{"Release approval?"}
    P -- "Không" --> X
    P -- "Có" --> C["Quảng bá release manifest"]
    C --> O["ACK / SAE / ECS production"]
    O --> M["SLS / ARMS / CloudMonitor / SLO"]
    M --> R{"Regression?"}
    R -- "Có" --> B["Rollback version/config/traffic"]
    R -- "Không" --> V["Release accepted"]
~~~

Với **GitOps**, khối `Quảng bá release manifest` không cần cấp quyền `kubectl apply` cho CI runner lên production: CI tạo artifact và PR sửa repository khai báo; **Argo CD** đồng bộ phiên bản đã được duyệt từ Git tới cluster. Với **push-based CD**, Flow/Jenkins/GitLab CI trực tiếp gọi API triển khai sau khi quality gate và approval. Hai kiểu phát hành có thể tồn tại nhưng phải chọn **một nguồn sự thật** cho mỗi ứng dụng/môi trường.

### 2.2. Các thành phần Alibaba Cloud

| Nhu cầu | Dịch vụ/công cụ | Vai trò |
| --- | --- | --- |
| Source control, PR, code review | Alibaba Cloud DevOps **Codeup** hoặc Git provider khác | Lưu source, trigger CI, quản lý quyền nhánh |
| Orchestration CI/CD | Alibaba Cloud DevOps **Flow** (Pipeline Flow) hoặc Jenkins/GitHub Actions | Điều phối jobs, runner, test, scan, approvals, release |
| Dependency/JAR artifacts | Alibaba Cloud DevOps **Packages**, Maven repository hoặc OSS có quản lý phiên bản | Giữ JAR, checksum, SBOM, test reports |
| Container image | **Container Registry (ACR)** | Lưu image, tag, digest, scan/sign (tùy edition), quyền pull/push |
| Container deployment | **ACK** | Deployment, Service, Ingress, probes, HPA, rollout |
| GitOps đa cluster | **ACK One GitOps/Argo CD** hoặc Argo CD tự vận hành | Theo dõi Git, reconcile trạng thái thực, cảnh báo drift |
| Quản lý ứng dụng serverless | **SAE** | Chạy Java JAR/WAR hoặc container image theo loại ứng dụng |
| VM-based hosting | **ECS**, Cloud Assistant, Flow Runner hoặc công cụ phát hành tương ứng | Triển khai JAR/container với service manager, load balancer |
| IaC cho môi trường | **Resource Orchestration Service (ROS)** hoặc Terraform | Tạo VPC, ECS, RDS, ACK và chính sách hạ tầng |
| Quyền thực thi | **RAM roles/STS**, OIDC federation và service connections | Cấp quyền tạm thời hoặc ủy quyền có giới hạn |
| Giám sát/kiểm toán | **SLS**, **ARMS**, **CloudMonitor**, **ActionTrail** | Logs, traces, SLO/metrics, audit thay đổi |

Alibaba Cloud DevOps Flow cung cấp các template/steps cho Java, Maven, kiểm thử, image build và triển khai Kubernetes. Pipeline có thể chạy trong managed build cluster hoặc môi trường build đặt trong **user VPC**. Khi ACR/ACK API chỉ có private endpoint, cần cấu hình kết nối mạng và quyền từ build runner tới ACR/ACK theo VPC; không mở public endpoint tùy tiện chỉ để job có thể chạy.

### 2.3. CI, CD và GitOps khác nhau như thế nào?

| Mô hình | Trigger và output | Ai thay production? | Điều đáng chú ý |
| --- | --- | --- | --- |
| **Continuous integration (CI)** | Commit/PR → build, test, kiểm tra → artifact | Chưa nhất thiết có production deploy | Chặn lỗi sớm, chạy lặp lại |
| **Continuous delivery** | Artifact sẵn sàng sau gate và staging, có **approval** | Pipeline/nhà vận hành theo phê duyệt | Sẵn sàng phát hành theo yêu cầu |
| **Continuous deployment** | Mỗi thay đổi qua gates được triển khai tự động | Pipeline triển khai không cần người duyệt từng release | Yêu cầu test và rollback đủ mạnh |
| **GitOps** | Desired state trong Git được controller reconcile | Argo CD/Flux có quyền tới cluster | Git là nguồn sự thật cho cấu hình; CI không đẩy trực tiếp manifest vào production |

GitOps **không thay thế CI**: Argo CD không tự biên dịch Java, chạy unit tests hay tạo image nếu chưa nối công cụ phù hợp. Nó thay phần điều phối **trạng thái triển khai** và tạo khả năng thấy, so sánh và đồng bộ desired state với cluster.

## 3. Xác lập hợp đồng của một release

Trước khi chọn plugin pipeline, cần thống nhất một bản phát hành được định danh thế nào.

### 3.1. Source, artifact, manifest và environment

Ví dụ release manifest **nội bộ**:

~~~yaml
release_id: orders-api-r20261129-02
service: orders-api
source:
  git_commit: 9fd0abcf1234567890abcdef1234567890abcdef
  git_tag: v1.8.0
build:
  java: "21"
  maven: "3.9.x"
  tests_report: "reports/orders-api-1.8.0"
artifact:
  jar_sha256: "REPLACE_WITH_REAL_SHA256"
  image: "registry.cn-hangzhou.aliyuncs.com/example/orders-api"
  image_digest: "sha256:REPLACE_WITH_REAL_IMAGE_DIGEST"
  sbom_ref: "sbom/orders-api-r20261129-02"
deployment:
  manifest_git_commit: "REPLACE_WITH_DEPLOY_REPO_COMMIT"
  staging: "approved"
  production: "pending"
observability:
  dashboard: "INTERNAL_DASHBOARD_LINK"
  rollback_release_id: orders-api-r20261122-01
~~~

Đây là **schema quản trị release do đội tự thiết kế**, không phải YAML nhập trực tiếp vào Flow/ACK. Các giá trị có chữ `REPLACE_WITH` cần được điền từ pipeline. Mục tiêu là từ một Pod trong production hoặc một incident ID có thể truy ra source commit, Dockerfile/base image, test, image digest, manifest và người phê duyệt.

**Định danh artifact:**

- **JAR:** lưu version, checksum SHA-256 và metadata build; không thay file JAR của release cũ bằng artifact mới cùng đường dẫn.
- **Image:** tag theo commit SHA hoặc release ID để dễ tìm, nhưng **digest** mới xác định nội dung bất biến. Không dùng mỗi `latest` để kết luận đang chạy mã nào.
- **Deployment:** lưu bản manifest/Kustomize/Helm chart có commit riêng, danh sách biến môi trường và thông tin thay đổi. Không để script ghép image tag bằng tay mà không ghi lại.
- **Config/secret:** tách cấu hình không nhạy cảm và bí mật; secret references nằm trong manifest, giá trị secret được quản lý theo giải pháp được phê duyệt, không commit vào Git.
- **Database migration:** version bằng công cụ như Flyway/Liquibase; cần kế hoạch tiến/lùi riêng do rollback container không đảo ngược schema/data.

### 3.2. Bản đã test cần là bản được promote

Thiết kế **build once, deploy many**: CI build một image, quét/kiểm tra nó và tạo digest. Sau đó staging, canary và production **dùng lại cùng digest**; các môi trường có thể khác về replica, external endpoints, RAM role, quota, config/feature flag. Nếu mỗi môi trường build lại Dockerfile từ source, có thể kéo base image/dependency khác, làm kết quả staging không đại diện cho production.

Với ACR, giữ chính sách retention không xóa digest còn trong cửa sổ rollback; nếu cần sao chép đa region hoặc đa tài khoản, theo dõi **digest đích** sau sync và xác nhận artifact tương đương trước khi đổi manifest.

## 4. Chiến lược trigger, branch và promotion

### 4.1. Trigger theo loại thay đổi

| Sự kiện | Việc chạy | Kết quả dự kiến |
| --- | --- | --- |
| Mở/cập nhật Pull Request | Validate style, build, unit tests, static analysis, dependency scan, policy checks | Báo trạng thái về PR; **chưa** ghi image vào production |
| Merge vào `main` | Build sạch, integration tests, tạo SBOM/checksum, publish ACR, deploy dev/staging | Bản candidate có release ID |
| Tag release đã được duyệt | Reuse digest đã publish, review manifests, deploy staging/prod theo policy | Có thể truy vết và đảo ngược |
| Thay đổi thư mục `deploy/` | Validate Kubernetes/Helm/Kustomize, policy/schema/security checks | Manifest hợp lệ, preview diff |
| Scheduled/nightly | Deep integration, SAST/DAST, regression, load/chaos có giới hạn | Phát hiện lỗi chậm, chi phí vừa sức |
| Sự kiện bảo mật/dependency advisory | Rebuild/re-scan có kiểm soát | Candidate mới và kết quả scan |

Không chạy production deploy chỉ vì có PR mới. Các thay đổi nhạy cảm cần branch protection, code owners, kiểm tra CI bắt buộc, phê duyệt riêng production và lịch sử người thực thi. Pipeline workflow definition cũng là code cần review, vì người sửa pipeline có thể tác động quyền truy cập môi trường.

### 4.2. Tách hai repository trong GitOps

Ví dụ thiết kế:

~~~text
orders-api-source/
  pom.xml
  src/
  Dockerfile
  ci/
    pipeline.example.yaml
  docs/
    release-runbook.md

orders-api-deployment/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
    staging/
    production/
  policies/
  environments.md
~~~

Với GitOps, **source repo** sở hữu code/test/Dockerfile, **deployment repo** sở hữu desired state của ứng dụng và tham số môi trường. CI tạo PR cập nhật image digest hoặc release manifest trong deployment repo, còn Argo CD có quyền read repository và reconcile cluster.

Có thể dùng mono-repo nếu quy mô phù hợp; sự tách biệt quan trọng là **trách nhiệm/permission và lịch sử thay đổi**, không phải bắt buộc phải có hai Git repositories.

## 5. Các cổng chất lượng từ build đến deploy

### 5.1. Ma trận kiểm thử và ngưỡng chặn

| Giai đoạn | Kiểm tra | Khi không đạt |
| --- | --- | --- |
| Source validation | Format, compile, linter, commit/license rules | Chặn merge |
| Unit tests | Logic Java, validation, xử lý lỗi, boundary cases | Chặn merge/build candidate |
| Integration tests | Spring context, HTTP API, DB/queue với môi trường test | Chặn publish/triển khai |
| Contract tests | REST/async events, schema tương thích | Chặn phá hợp đồng với consumer |
| Security checks | SAST, dependency/CVE scan, secret scan, container/Dockerfile scan | Chặn theo policy rủi ro đã được duyệt |
| Artifact checks | JAR reproducibility khi áp dụng, checksum, image digest, SBOM, ký image nếu hỗ trợ | Không chấp nhận artifact không có nguồn |
| Staging tests | Smoke, E2E, migration, performance, synthetic transactions | Không promote |
| Deployment verification | Readiness/rollout status, ALB backend health, runtime logs | Dừng phát hành, triage |
| Production observation | 5xx, p95, lỗi đơn hàng, saturation, error budget | Giữ/cắt traffic hoặc rollback |

**Không đồng nhất coverage với chất lượng.** Một ngưỡng như “unit test coverage trên 80%” không tự bảo đảm không có bug nghiêm trọng; cần tập test kiểm tra đúng business invariants. SAST và image scan cần phân loại exploitability, thời điểm fix, exception có hạn và người phê duyệt. Không đơn giản bỏ qua mọi cảnh báo high/critical để pipeline “xanh”.

### 5.2. Pipeline Maven cho Java/Spring Boot

Một build cơ bản từ source đã checkout, dùng Java 21/Maven phù hợp với project:

~~~bash
# CI runner có JDK 21 và Maven đã cài.
mvn -B -ntp clean verify

# Kiểm tra artifact được sinh ra theo cấu hình của dự án.
ls -lh target/

# Tạo checksum của JAR thực dùng để deploy.
sha256sum target/orders-api.jar
~~~

`target/orders-api.jar` là ví dụ: trong project thật cần cấu hình Maven `finalName` hoặc dùng đường dẫn artifact do build tạo ra. Lệnh `verify` có thể chạy cả unit và integration tests **nếu** dự án cấu hình Surefire/Failsafe phù hợp; không mặc định mọi project tự có integration tests. Build phải fail khi test fail, tránh `-DskipTests` trong pipeline phát hành production.

Với test phụ thuộc RDS/Redis/Message Queue, có thể dùng container test, test database riêng hoặc service sandbox cô lập. Không chạy integration test phá dữ liệu trên RDS production. Cần quản lý schema seed/migration, timeout, retry chỉ cho sự cố hạ tầng tạm thời, giữ log/test reports khi lỗi.

### 5.3. Đóng gói image có thể kiểm tra

Ví dụ `Dockerfile` cho JAR đã được CI build:

~~~dockerfile
# Pin digest của base image trong môi trường production nếu có thể.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/orders-api.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong CI:

~~~bash
# Ví dụ sử dụng image repository đã tạo ở ACR.
IMAGE_REPO=registry.cn-hangzhou.aliyuncs.com/example/orders-api
RELEASE_TAG=9fd0abcf

docker build --pull -t "$IMAGE_REPO:$RELEASE_TAG" .

# Đăng nhập ACR bằng service connection / credential tạm thời phù hợp.
# Không echo mật khẩu hoặc đưa token vào dòng lệnh được ghi log.
docker push "$IMAGE_REPO:$RELEASE_TAG"

# Lấy digest chính xác từ registry hoặc API ACR và lưu vào release manifest.
docker buildx imagetools inspect "$IMAGE_REPO:$RELEASE_TAG"
~~~

Ví dụ trên giả định builder đã xác thực và có quyền push; lệnh inspect chỉ có ý nghĩa khi `docker buildx` khả dụng trên runner. Không nhầm **Docker local image ID** với registry digest. Tập lệnh của Flow nên dùng bước **Docker login ACR** và image build/push tích hợp khi có, hoặc script có secrets masking. ACR Enterprise Edition cung cấp các khả năng scan/sign/threat blocking tùy edition, không áp đặt rằng mọi edition đều có chính sách ký image tự động.

**Một số bước tăng cường supply chain:** pin base image digest, kiểm tra license và CVE, dùng SBOM có định dạng xác định, attest nguồn build nếu hạ tầng hỗ trợ, scan container image sau khi push, ký và kiểm tra chữ ký khi áp dụng. Tách tài khoản builder/registry và production runtime. Với ACK, runtime chỉ cần quyền pull image theo cơ chế phù hợp; không cấp quyền push cho workload.

## 6. Thiết lập pipeline bằng Alibaba Cloud DevOps Flow

### 6.1. Luồng thao tác qua giao diện

Theo tài liệu Alibaba Cloud DevOps, **Flow** có các template cho Java, kiểm thử, build image và **Kubernetes apply deployment**. Một quy trình có thể triển khai:

1. Tạo project/pipeline và chọn **source repository** Codeup hoặc Git provider được hỗ trợ; cấu hình webhook/trigger cho PR và merge.
2. Chọn template Java phù hợp hoặc tạo pipeline trong **Visual Orchestration**, tách stage `Build & Test`, `Security`, `Package`, `Deploy Staging`, `Verify` và `Promote Production`.
3. Tạo **service connection** tới ACR, ACK/ECS/SAE. Cấu hình RAM identity theo quyền tối thiểu, region đúng và secret masking.
4. Chọn **build cluster/runner**: nếu registry/ACK API chỉ truy cập qua VPC, chạy runner trong vùng kết nối phù hợp, dùng địa chỉ VPC của ACR và API server có thể truy cập, thay vì mở endpoint public.
5. Build/test Java, lưu test reports và artifact. Đóng gói image và push ACR sau khi đạt các quality gates.
6. Thêm bước deploy **staging**, ví dụ Kubernetes apply trong Flow hoặc cập nhật GitOps repo; chờ rollout và kiểm tra smoke test từ tuyến truy cập thực.
7. Cấu hình **approval gate** trước production theo chính sách team; chỉ cho phép artifact digest đã qua staging.
8. Chạy production release, theo dõi rollout/metric, gửi kết quả và release metadata; nếu thất bại, kích hoạt runbook rollback.

**Lưu ý mạng:** Một build job có thể thành công khi tải Maven dependencies nhưng thất bại khi push ACR do dùng public hostname thay vì private endpoint, hoặc thất bại ở `kubectl` do API server whitelist. Trong môi trường VPC-only, kiểm tra đường kết nối **runner → source/dependency → ACR → ACK API** theo từng bước; cổng và quyền phụ thuộc kiến trúc thực tế.

### 6.2. Pseudo-pipeline để kiểm tra thiết kế

Tệp dưới đây là **mô hình logic độc lập nhà cung cấp**, không phải cấu hình YAML import trực tiếp vào Flow:

~~~yaml
pipeline: orders-api
triggers:
  - pull_request
  - merge_to_main

stages:
  - name: validate
    commands: [format-check, compile, unit-tests, secret-scan]

  - name: integration_test
    commands: [start-isolated-dependencies, integration-tests, contract-tests]

  - name: package
    when: merge_to_main
    commands: [build-jar, checksum, build-image, generate-sbom, scan-image]
    outputs: [release-id, image-digest, test-report, scan-report]

  - name: publish
    when: quality_gates_passed
    commands: [push-acr, verify-digest]

  - name: staging
    commands: [deploy-digest-to-staging, wait-readiness, smoke-tests]

  - name: production
    when: approved_and_staging_passed
    commands: [promote-same-digest, verify-prod]

  - name: observe
    commands: [evaluate-slo, record-release, notify-owner]
~~~

Trên Flow thật, triển khai bằng các stages/jobs/tasks tương ứng với service connections, variables, templates và approval gates của account. Không cố nhập pseudo-YAML trên như file hợp lệ rồi coi pipeline sẽ chạy.

### 6.3. Nếu dùng ECS hoặc SAE thay ACK

**ECS:** CI build JAR hoặc image, lưu trên Packages/OSS/ACR; CD dùng Flow Runner, Cloud Assistant, SSH qua kênh kiểm soát hoặc hệ phát hành phù hợp để đưa artifact tới instance group. Tạo versioned release directories, health endpoint, systemd restart/graceful shutdown, ALB target group/cutover và cleanup version cũ. Nếu chỉ copy JAR rồi restart mọi ECS instance cùng lúc, có thể làm dịch vụ ngừng hoạt động.

**SAE:** SAE hỗ trợ deploy Java qua JAR/WAR (theo runtime) hoặc container image. Có thể tích hợp CI/CD qua Flow/Jenkins và dùng ACR image. Trong SAE, đặt health check, namespace, VPC/vSwitch, autoscaling và deployment policy phù hợp. **Không dùng Helm chart trực tiếp như với ACK**; theo tài liệu SAE, đây không phải Kubernetes cluster tiêu chuẩn cho Helm. Nếu dùng API/YAML deployment do SAE hỗ trợ, phải làm theo định dạng riêng của SAE, không suy ra một ACK Deployment manifest bất kỳ chạy nguyên trạng.

**Function Compute:** Với workload event-driven/serverless, CI build artifact hoặc container image rồi deploy theo phiên bản dịch vụ/function và trigger tương ứng. Phát hành cần test event, quyền truy cập OSS/queue/event bus, concurrency và log; cách canary/rollback phụ thuộc phiên bản dịch vụ và phương thức deploy hiện có.

## 7. Triển khai vào ACK: workload, health và rollout

### 7.1. Kubernetes Deployment mẫu

Ví dụ manifest triển khai `orders-api` sau khi build image:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 8
  minReadySeconds: 10
  progressDeadlineSeconds: 600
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
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: registry.cn-hangzhou.aliyuncs.com/example/orders-api:9fd0abcf
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Đây là Deployment minh họa **staging**, chứa image tag dễ đọc; trong production nên **pin digest** trong release manifest/deployment thực tế. Các probe giả định ứng dụng Spring Boot Actuator có `/livez` và `/readyz`; cần cấu hình Actuator để chúng thực sự tồn tại trên cổng chính.

- `startupProbe` cho thời gian JVM khởi động/làm nóng trước khi liveness/readiness vận hành; cần đo startup thực tế.
- `readinessProbe` quyết định Pod nào đủ điều kiện nhận traffic mới. Một ứng dụng vẫn trả 200 ở `/livez` có thể chưa sẵn sàng.
- `maxSurge: 1` cho phép thêm Pod tạm; `maxUnavailable: 0` cố duy trì số Pod khả dụng nhưng cần đủ tài nguyên/Quota.
- `minReadySeconds` yêu cầu Pod giữ trạng thái Ready đủ lâu trước khi được tính Available. `progressDeadlineSeconds` khiến Deployment báo tiến độ lỗi khi không hoàn thành, **không tự rollback**.
- `terminationGracePeriodSeconds` phải phối hợp với thời gian graceful shutdown và **connection draining** của ALB/SLB; nếu ACK dùng readiness gates, phải cấu hình đúng backend controller/service theo hướng dẫn.

### 7.2. Lệnh theo dõi rollout

~~~bash
# Kiểm tra context trước khi thao tác.
kubectl config current-context
kubectl -n staging get deployment orders-api
kubectl -n staging get pods -l app=orders-api -o wide

# Chờ rollout kết thúc và báo lỗi nếu không đạt deadline.
kubectl -n staging rollout status deployment/orders-api --timeout=15m

# Điều tra nếu không có Pod sẵn sàng.
kubectl -n staging describe deployment orders-api
kubectl -n staging get events --sort-by=.lastTimestamp
kubectl -n staging logs deployment/orders-api --tail=100
~~~

Không coi `rollout status` thành công là đã kiểm thử nghiệp vụ: chạy smoke test từ đường vào thật (Ingress/ALB), xác nhận truy cập RDS, xử lý một yêu cầu đơn hàng mẫu an toàn và đo HTTP 5xx/p95. Nếu release canary, phải phân nhóm logs/metrics theo version để so sánh với stable.
## 8. GitOps với ACK One và Argo CD

### 8.1. Controller reconcile Git với cluster

Với mô hình GitOps, **Git chứa desired state**: manifest Kubernetes hoặc cấu hình Helm/Kustomize mô tả version image, replica, resources, Service và config references. **Argo CD** định kỳ hoặc khi có webhook so sánh Git với trạng thái thực của Kubernetes, hiển thị `Synced/OutOfSync` và `Healthy/Degraded/Progressing` theo tài nguyên, sau đó đồng bộ theo chính sách.

**ACK One GitOps** do Alibaba Cloud cung cấp, dựa trên Argo CD, phục vụ quản lý ứng dụng qua fleet/đa cluster. Bài hướng dẫn chính thức yêu cầu có **fleet management**, các cluster được liên kết với fleet và quyền truy cập GitOps/kubeconfig phù hợp. Bật GitOps có thể tạo các tài nguyên tính phí như SLB và ECI; cần tính chi phí và kiểm soát quyền truy cập Argo CD.

~~~mermaid
flowchart LR
    A["CI: commit được duyệt"] --> B["Build/test/scan"]
    B --> C["ACR image digest + SBOM"]
    C --> D["PR sửa deployment repo"]
    D --> E["Review & merge"]
    E --> F["ACK One GitOps / Argo CD"]
    F --> G["Reconcile ACK cluster"]
    G --> H["Readiness + ALB health + SLO"]
    H --> I["Ghi release status"]
~~~

**Không để hai hệ cùng điều khiển một resource.** Nếu Flow vừa gọi `kubectl set image` vào production, còn Argo CD được cấu hình `selfHeal` trên cùng Deployment, Argo CD có thể ghi đè lại image theo Git. Cách phù hợp là chọn Git làm nguồn sự thật cho workload GitOps và để Flow thực hiện PR/promotion, hoặc tách rõ các resource do hệ push-based CD quản lý.

### 8.2. Ví dụ Argo CD Application

Manifest dưới đây là ví dụ **Argo CD cùng cluster**, dùng để hiểu cấu trúc Application. Với **ACK One GitOps đa cluster**, phải thay `destination.server` bằng API endpoint/cluster name đã được đăng ký trong Argo CD và làm theo hướng dẫn kết nối fleet, namespaces và quyền của tổ chức.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.invalid/platform/orders-api-deployment.git
    targetRevision: main
    path: overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: staging
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=false
~~~

`git.example.invalid` là địa chỉ minh họa, không phải repository thật. `namespace: argocd` giả định Argo CD được cài tại namespace đó; ở ACK One console/hosted Argo CD, thao tác và vị trí quản lý Application có thể khác. `selfHeal: true` khiến Argo CD có thể sửa những thay đổi ngoài Git về desired state. `prune: false` không tự xóa resource khi bị loại khỏi Git; thay đổi `prune` cần cân nhắc resource có dữ liệu và chính sách phê duyệt.

Đối với production, có thể sử dụng **manual sync** hoặc automated sync được bảo vệ bởi Pull Request policy và các điều kiện phù hợp; không mặc định dùng automatic prune/auto-sync cho resource chứa dữ liệu. Việc sync không phải kiểm thử nghiệp vụ, nên vẫn cần smoke test và SLO gates bên ngoài.

### 8.3. Kustomize để promote chính xác image digest

Ví dụ cấu trúc:

~~~text
orders-api-deployment/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
      kustomization.yaml
    staging/
      kustomization.yaml
    production/
      kustomization.yaml
~~~

Một overlay minh họa cho `staging`:

~~~yaml
# overlays/staging/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: staging

resources:
  - ../../base

images:
  - name: registry.cn-hangzhou.aliyuncs.com/example/orders-api
    digest: sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST

replicas:
  - name: orders-api
    count: 3
~~~

Lưu ý `digest` phải là chuỗi SHA-256 thật từ ACR; placeholder cố ý không hợp lệ để tránh sao chép chạy nhầm. Khi build candidate thành công, CI tạo PR thay duy nhất digest (và thông tin release liên quan) cho staging. Sau test, một PR khác đưa **cùng digest** vào production. Git commit của overlay phải gắn với release manifest.

Khi dùng Helm thay Kustomize, pin chart version, values và digest trong Git. Không ghi secrets nguyên văn vào values.yaml; dùng cơ chế Secret được bảo vệ và policy phù hợp.

### 8.4. Theo dõi drift và đồng bộ

Một ứng dụng có thể `Synced` nhưng không `Healthy`: desired manifest đã được apply nhưng Pod CrashLoopBackOff. Ngược lại, `OutOfSync` chưa chắc outage đang xảy ra; có thể là thay đổi ngoài Git hoặc cluster controller cập nhật field được quản lý khác.

Khi Argo CD báo drift:

1. Xem **Diff** theo resource/field; kiểm tra owner, thời điểm và có change ticket hay không.
2. Với thay đổi có rủi ro bảo mật, đối chiếu ActionTrail/Kubernetes audit events và bảo toàn sự an toàn trước.
3. Nếu thay đổi ngoài Git là hợp lệ, cập nhật repository và review để desired state phản ánh thực tế.
4. Nếu không hợp lệ, cho phép Argo CD sửa theo Git sau khi đánh giá tác động, nhất là `prune`/resource replacement.
5. Xác nhận Synced, Healthy, SLO và kết quả nghiệp vụ.

Không bật auto-heal trên những resource do controller khác cố ý cập nhật cùng field mà chưa cấu hình ignore differences/ownership. Hai controller tranh chấp có thể gây cập nhật liên tục và khó điều tra.

## 9. Phát hành dần, canary và rollback

### 9.1. Chọn chiến lược triển khai

| Chiến lược | Cách triển khai | Phù hợp | Rủi ro và điều kiện |
| --- | --- | --- | --- |
| **Rolling update** | Thay dần Pod trong cùng Deployment | Bản thay đổi tương thích, workload stateless | Phải có readiness, capacity và graceful shutdown |
| **Blue/green** | Hai nhóm production-like, chuyển traffic qua ALB/Service | Cần cutover và rollback nhanh | Tốn tài nguyên đôi, cần dữ liệu/schema tương thích |
| **Canary** | Chỉ một tỷ lệ request sang version mới rồi tăng dần | Rủi ro cao, cần đo chất lượng theo version | Cần traffic split/metric version; replica ratio không đồng nghĩa phần trăm request |
| **Feature flag** | Mã có sẵn nhưng chức năng bật từng nhóm | Giảm rủi ro nghiệp vụ không cần đổi hạ tầng | Cần quản lý flag/config và vòng đời dọn cờ |

ACK Kubernetes Deployment rolling update mặc định **không thực hiện traffic splitting theo tỷ lệ canary chính xác**. Cần ALB/Ingress/service mesh hoặc rollout controller được hỗ trợ nếu muốn phân bổ traffic 5%, 20%, 50%. Các tài liệu ACK One GitOps có ví dụ phối hợp release và canary nhưng cấu hình thực tế phụ thuộc service/controller và version.

### 9.2. Cổng dừng phát hành và tiêu chí chấp nhận

Ví dụ quy định minh họa, phải hiệu chỉnh theo baseline và SLO:

| Tín hiệu sau phát hành | Cổng quyết định |
| --- | --- |
| Pod không Ready, rollout `ProgressDeadlineExceeded` | Dừng tăng traffic; kiểm tra probe, image pull, capacity; rollback khi do release |
| HTTP 5xx vượt 2% trong 5 phút với đủ số request | Kiểm tra phân đoạn theo version, có thể rollback candidate |
| p95 tăng > 50% so với baseline cùng loại traffic | Dừng rollout, đối chiếu CPU/GC/DB/queue |
| Thất bại luồng đặt hàng hoặc schema/API contract | Rollback ngay nếu làm hỏng giao dịch quan trọng |
| Cả bản mới và cũ lỗi do DB/VPC/quota chung | Xử lý nguyên nhân chung; rollback image có thể vô ích |
| Image scan phát hiện lỗ hổng không chấp nhận được | Chặn promotion, ưu tiên bản vá và phát hành lại |

Nếu canary ít traffic, tỷ lệ phần trăm có thể nhiễu vì mẫu số thấp. Kết hợp **số lượng request tối thiểu**, synthetic requests, absolute errors, mức tác động và đánh giá nghiệp vụ. Những sự cố an toàn nghiêm trọng không cần chờ đủ mẫu mới dừng.

### 9.3. Rollback với push-based Kubernetes deployment

Nếu Flow trực tiếp deploy vào ACK và không có GitOps controller ghi đè:

~~~bash
# Xem revision history và xác minh revision đích.
kubectl -n production rollout history deployment/orders-api

# Trở về ReplicaSet revision trước (chỉ sau khi xác nhận phù hợp).
kubectl -n production rollout undo deployment/orders-api

# Hoặc chọn revision cụ thể đã xác minh:
kubectl -n production rollout undo deployment/orders-api --to-revision=12

# Kiểm tra hồi phục:
kubectl -n production rollout status deployment/orders-api --timeout=15m
kubectl -n production get pods -l app=orders-api -o wide
~~~

`--to-revision=12` chỉ là ví dụ; revision đúng phải đọc từ cluster thực. `rollout undo` khôi phục Pod template đã lưu trong ReplicaSet **nếu còn lịch sử và image có thể pull**, nhưng **không tự đảo ngược** migration DB, Secret/ConfigMap ngoài template, external service hoặc code đã thay đổi dữ liệu.

### 9.4. Rollback với GitOps

Khi Argo CD quản lý Deployment, **rollback bền vững cần khôi phục desired state trong Git**. Một lệnh `kubectl rollout undo` được chạy thủ công có thể bị Argo CD auto-sync/self-heal ghi đè theo commit hiện tại.

Quy trình:

1. Dừng pipeline tiếp tục quảng bá digest lỗi hoặc tạm giữ promotion.
2. Xác định release đã ổn định: image digest, manifest commit, config/index/schema/feature flag tương ứng.
3. Revert commit triển khai hoặc tạo PR đưa `overlays/production` trở về digest/version đã kiểm chứng; review theo quyền production.
4. Đợi Argo CD đồng bộ và xác minh trạng thái Synced/Healthy, Deployment rollout, ALB backend và smoke tests.
5. So sánh SLO/metrics với baseline và lưu quyết định incident.
6. Chặn tự động quảng bá lại candidate chưa sửa.

Argo CD có history/rollback UI/CLI tùy cách quản lý application, nhưng với GitOps lâu dài, **source repo phải phản ánh trạng thái đã phục hồi**, nhất là khi automated sync vẫn bật. Không xóa image cũ khỏi ACR trước khi kết thúc cửa sổ rollback.

### 9.5. Database và message contract phải tương thích

Một lỗi phổ biến: bản Java 1.8 đổi tên cột trong RDS, bản Java 1.7 còn sử dụng cột cũ. Rollback image chỉ đưa code cũ về, nhưng DB schema không còn tương thích. Áp dụng kỹ thuật **expand–migrate–contract**:

1. Thêm cấu trúc mới tương thích mà bản cũ vẫn hoạt động.
2. Deploy bản đọc cả cấu trúc cũ/mới hoặc có fallback; chạy migration dữ liệu có kiểm soát.
3. Chuyển traffic/feature flags, kiểm chứng dữ liệu và message consumer.
4. Chỉ xóa cấu trúc cũ sau khi hết cửa sổ rollback và mọi consumer đã nâng cấp.

Tương tự, thay đổi event schema/queue payload cần giữ compatibility với worker cũ, tránh replay tạo đơn hàng trùng; dùng idempotency key, DLQ, versioned contracts và kế hoạch bù trừ khi có side effect.

## 10. Bảo mật pipeline và nguồn cung ứng phần mềm

### 10.1. Phân tách quyền

Không trao cùng một credential quyền push image, xóa cluster và quản trị database cho mọi CI job. Thiết kế tối thiểu:

| Principal | Quyền cần có | Không nên có |
| --- | --- | --- |
| PR validation runner | Read source, tải dependency/cache, ghi kết quả kiểm thử | Credentials production, quyền deploy, secret có thể bị leak bởi PR |
| Main branch build runner | Read source, push đúng ACR repository và artifact registry | Quyền trực tiếp sửa production workloads |
| Staging deploy identity | Deploy trong namespace/account staging, đọc image | Xóa tài nguyên production |
| Production promotion identity | Tạo PR cấu hình hoặc quyền update giới hạn | Quyền IAM/RAM administrator, xóa cơ sở dữ liệu |
| GitOps Argo CD controller | Read Git và reconcile trong cluster/namespace được cấp | Quyền cross-account vô hạn |
| Runtime workload identity | Pull image, đọc những secret/dịch vụ cần thiết | Quyền push registry và quyền deploy |

**Ưu tiên RAM role và credential tạm thời từ STS**. Alibaba Cloud hỗ trợ `AssumeRole` và `AssumeRoleWithOIDC`; với CI provider phát hành OIDC token, cấu hình trust policy gắn chặt repository, branch/environment và audience theo khả năng IdP/RAM. Không ghi AccessKey dài hạn trong repository, pipeline variables dễ lộ hoặc Docker build args.

### 10.2. Đường an toàn cho PR không tin cậy

Code từ fork hoặc PR bên ngoài có thể chạy tùy ý trong bước test/build. Vì vậy:

- Chạy PR validation trong runner cô lập, **không** cấp cloud deploy credentials hay quyền vào private network production.
- Không đưa secrets vào build logs, test reports, image layers, cache hoặc artifact names; có secret scan và masking.
- Giới hạn network egress, thời gian job, CPU/memory và quyền filesystem của runner.
- Chỉ merge sau review/CI; production gate chỉ tin build artifact từ commit/branch đã được phép và được ký/xác minh khi hỗ trợ.
- Kiểm tra Dockerfile và base image/dependencies; pin version/digest, tạo SBOM, scan image và lưu kết quả theo release.
- Khi dùng ACR Enterprise Edition, xác minh edition/tính năng scan/sign/threat blocking thực tế; **không giả định** Personal Edition có toàn bộ tính năng.

### 10.3. Secret và cấu hình nhiều môi trường

Không nhúng password RDS, private keys, RAM AccessKey hoặc token chatbot trong Dockerfile/Helm values/Git. Có thể dùng Alibaba Cloud Key Management Service (KMS) Secrets Manager hoặc hệ quản lý secrets được phép và cơ chế inject vào runtime. Phân tách quyền đọc secret ở CI và workload; pipeline thường chỉ cần **tham chiếu** secret, ít khi cần giá trị.

Với Kubernetes Secrets, cần kiểm soát encryption at rest, RBAC, namespace, audit, rotation và quyền debug. Base image và image registry không phải nơi lưu thông tin bí mật. Các biến môi trường không nhạy cảm (feature flags, endpoint RDS, log level) có thể quản lý theo overlay, nhưng không lộ nội dung cấu hình nhạy cảm vào log.

## 11. Quan sát pipeline và release trên Alibaba Cloud

### 11.1. Tập tín hiệu cần giữ

| Lớp | Dữ liệu | Dùng để làm gì |
| --- | --- | --- |
| CI pipeline | Commit SHA, build ID, duration, job retries, test success rate | Xác định bản build và chất lượng |
| Artifact | JAR checksum, image digest, scan/SBOM/sign result | Bảo đảm artifact nào đã phát hành |
| Deployment | Manifest commit, environment, rollout events, resource status | Tìm nguyên nhân update/rollback lỗi |
| Application | HTTP 5xx, latency p95/p99, JVM heap/GC, DB pool, business success | Xác nhận người dùng còn được phục vụ |
| Registry/runtime | ACR push/pull, image pull errors, Pod restart, OOMKilled | Điều tra image, node và permission |
| Audit | RAM/ActionTrail API change, người approval, Git audit | Truy vết hoạt động có tác động production |
| Cost | Build minutes, ACR storage/traffic/scan, ACK/SAE/ECS resources | Hiểu chi phí một release và tối ưu |

Với Spring Boot, dùng Actuator + metrics/trace qua công cụ phù hợp. Alibaba Cloud **ARMS** hỗ trợ application monitoring/tracing; **SLS** thu logs; **CloudMonitor** cung cấp metric và cảnh báo cho cloud resources. Khi Pod không Ready, xem cả Kubernetes events, log Java và trạng thái ALB/SLB backend. Không chỉ xem console pipeline xanh mà cho rằng release đã thành công.

### 11.2. Đặt một release marker

Mỗi lần triển khai nên có ít nhất một marker gồm `release_id`, `git_sha`, `image_digest`, `deployment_repo_commit`, `environment` và `deployed_at`. Ghi marker vào release log hoặc dashboard có quyền kiểm soát. Ở ứng dụng, gắn nhãn `app_version` có cardinality giới hạn để phân tích tỷ lệ lỗi theo release; không đưa request IDs hoặc user IDs vào metric labels.

Ví dụ log sự kiện đã loại thông tin nhạy cảm:

~~~json
{
  "timestamp": "2026-11-29T06:20:00Z",
  "event": "deployment_completed",
  "service": "orders-api",
  "environment": "production",
  "release_id": "orders-api-r20261129-02",
  "git_sha": "9fd0abcf",
  "image_digest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "manifest_commit": "abc1234",
  "strategy": "rolling",
  "result": "healthy",
  "approved_by": "release-review"
}
~~~

Giá trị trên chỉ là ví dụ, không phải bằng chứng một release thực đã diễn ra.

### 11.3. Các chỉ số cải tiến pipeline

- **Deployment frequency:** số lần phát hành production trong một khoảng thời gian.
- **Lead time for changes:** từ commit code đến khi thay đổi được phát hành.
- **Change failure rate:** tỷ lệ release gây incident hoặc cần khôi phục.
- **Time to restore service:** thời gian khôi phục khi thay đổi gây sự cố.
- **CI pass rate / flaky-test rate:** tỷ lệ build đạt, test chập chờn cần phân loại.
- **Pipeline duration:** thời gian build, test, scan, staging, approval, deploy theo stage.
- **Failed rollback rate:** số lần rollback không đưa hệ thống về trạng thái phục vụ được.

Không tối ưu số release/ngày bằng cách bỏ quality gates; nên đo thời gian phát hành cùng tỷ lệ lỗi, độ tin cậy và impact người dùng.

## 12. Tối ưu hiệu năng và chi phí pipeline

Một pipeline chạy nhiều lần mỗi giờ có thể gây chi phí runner và registry đáng kể. Điều chỉnh theo bằng chứng:

1. **Cache dependency Maven** và Docker layers theo key gắn với lockfile/pom; cache cần được phân quyền để không bị PR không tin cậy poisoning.
2. Chạy **unit tests song song**, còn integration/E2E tốn tài nguyên chạy theo scope hoặc định kỳ; không bỏ kiểm thử bắt buộc trước production.
3. Tạo **một image** dùng qua môi trường, tránh rebuild dev/staging/prod. Dùng digest và retention phù hợp.
4. Bật **test report và artifact retention** theo nhu cầu debug/tuân thủ, giới hạn lưu log quá lâu hoặc chứa secret.
5. Dùng runner build cluster/VPC phù hợp; tránh mọi job đều phải bật ECS/ECI lớn khi không cần.
6. Tối ưu base image và dependency; giảm image size để pull nhanh trên ACK/ECS/SAE.
7. Theo dõi scan/sign pricing và khả năng hỗ trợ theo ACR edition; tính cả network egress và storage đa region.
8. Giữ **surge capacity** cho rolling update và budget của canary/blue-green. Giảm replica trước khi deploy có thể làm giảm độ tin cậy dù tiết kiệm chi phí.
9. Xóa namespace/demo environment theo chính sách TTL khi đã bảo toàn dữ liệu và quyền, không xóa resource production qua cleanup job dùng chung.

Một số tài nguyên phục vụ ACK One GitOps như SLB/ECI cũng có thể tính phí độc lập với số application được quản lý; đưa chúng vào dự toán TCO.

## 13. Lỗi thường gặp và runbook xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Maven compile/test fail | JDK/dependency khác local, test code lỗi | Kiểm tra toolchain, `pom.xml`, test reports và dependency version |
| Integration test timeout | Test DB/Redis chưa Ready, VPC không thông | Kiểm tra health, network, test data và timeout có giới hạn |
| Docker build fail | Thiếu JAR, Dockerfile COPY sai, base image không kéo được | Xem artifact build, file path, mạng và Docker daemon |
| ACR push bị 401/403 | Service connection/RAM thiếu quyền, credential hết hạn | Kiểm tra STS, repository, region và quyền push |
| ACR push timeout | Runner không tới registry VPC endpoint hoặc mất mạng | Kiểm tra VPC, DNS, route, whitelist và endpoint |
| Image scan gate fail | CVE/secret/malware/không đạt policy | Phân loại rủi ro, sửa dependency/base image hoặc exception được duyệt |
| ACK image pull fail | Sai image URI/digest, thiếu imagePullSecret/quyền pull | Xác nhận ACR region/digest, pull policy và runtime permissions |
| Pod CrashLoopBackOff | Startup error, thiếu env/secret, DB chưa tới | Đọc logs/events, không chỉ tăng restart threshold |
| Rollout đứng ở Pod NotReady | Readiness sai, tài nguyên thiếu, ALB backend trễ | Kiểm tra `/readyz`, capacity, readiness gates và deployment |
| Pipeline báo thành công nhưng 5xx tăng | Thiếu smoke/SLO gate, lỗi nghiệp vụ | Triage theo release, giảm traffic/rollback và bổ sung test |
| Argo CD OutOfSync liên tục | Pipeline sửa trực tiếp cluster, controller tranh chấp fields | Chốt source of truth, kiểm tra diff/ownership |
| GitOps rollback bị ghi đè | Chỉ chạy `kubectl rollout undo`, Git vẫn trỏ image lỗi | Revert/promote commit Git về release ổn định |
| RDS schema không tương thích bản cũ | Migration không backward-compatible | Kế hoạch expand–migrate–contract, phục hồi dữ liệu riêng |
| Chi phí tăng sau release | Surge/canary giữ song song, replica/scan/storage tăng | Theo dõi budget, cleanup tài nguyên đúng quy trình |

### 13.1. Runbook sự cố production sau release

**Tình huống:** Sau khi promote release `orders-api-r20261129-02`, HTTP 5xx tăng và ALB trả nhiều 502/503.

1. **Dừng promotion tiếp:** Khóa pipeline quảng bá hoặc giữ PR/auto-sync tùy mô hình; ghi lại thời điểm, Git commit, image digest và SLO.
2. **Đánh giá ảnh hưởng:** Đọc p95, 5xx, số lỗi đặt hàng, trạng thái ALB backend, readiness/replicas, logs và traces theo version; xác minh lỗi xuất hiện sau release.
3. **Chọn lớp rollback:** Nếu lỗi do image/prompt/config, revert image/manifest tương ứng; nếu DB/hạ tầng chung lỗi, phối hợp đội phụ thuộc. Không mặc định rollback application luôn giải quyết được.
4. **Thực hiện qua nguồn sự thật:** GitOps → revert/pr manifest và sync; push-based → rollback revision đã xác minh; SAE/ECS → chuyển về artifact/target group ổn định theo cơ chế của nền tảng.
5. **Kiểm chứng phục hồi:** Cùng tuyến người dùng, smoke tests, p95/5xx, DB/queue, error budget; lưu lại kết quả và thời gian.
6. **Ngăn tái phát:** Gắn cờ candidate lỗi, dừng tự động promotion, bổ sung regression test và ghi post-incident review.

## 14. Bài thực hành: Java CI/CD lên ACK với ACR và GitOps

**Đề bài:** Tạo pipeline mẫu cho `orders-api` Spring Boot. Mục tiêu là build/test, tạo image trong ACR, triển khai staging ACK và quảng bá bản đó tới production bằng GitOps hoặc push-based CD có kiểm soát. Có thể sử dụng sandbox hoặc diễn giải pipeline trên giấy nếu chưa có tài khoản quyền deploy.

### 14.1. Chuẩn bị môi trường

- Một source repository Java có `pom.xml`, ít nhất 5 unit tests và một health endpoint `/readyz`.
- ACR namespace/repository với quyền push/pull được quản lý. Lựa chọn Personal/Enterprise Edition phù hợp yêu cầu scan, network và chi phí.
- ACK cluster và namespace `staging`; môi trường production có thể là sandbox khác để tránh ảnh hưởng tài nguyên thật.
- Flow pipeline hoặc CI system tương đương, service connection/STS có quyền phù hợp; RAM identity của PR build không có quyền production.
- Nếu thực hành GitOps: ACK One fleet/GitOps hoặc Argo CD đã cài và kết nối Git repo; deployment repo có overlay staging/production.
- Bảng SLO và tiêu chí smoke test, người phê duyệt và thời gian duy trì môi trường demo.

### 14.2. Các bước thực hiện

**Bước 1 — Source và CI.** Commit thay đổi nhỏ vào branch, tạo PR, chạy `mvn -B -ntp clean verify`. Chứng minh unit/integration/contract tests thực thi đúng; ghi thời gian build và test report. Một test cố ý thất bại phải khiến pipeline dừng.

**Bước 2 — Artifact.** Merge PR đã được duyệt, build JAR và container image bằng Dockerfile đã review. Lưu release ID, Git SHA, JAR checksum và registry image digest; thực hiện scan image và lưu report/SBOM nếu khả dụng. Thử kiểm tra image pull từ môi trường staging.

**Bước 3 — Staging.** Deploy image digest vào namespace staging. Cấu hình probes và rolling update; chờ `kubectl rollout status`, kiểm tra Pod/ALB, health endpoint và smoke test đặt hàng mẫu. Ghi nhận chi phí/replicas tạm thời.

**Bước 4 — Promotion.** Mở PR đổi digest trong `overlays/production` sang **đúng digest đã qua staging**. Có người review, ghi release manifest, merge/sync bằng Argo CD hoặc thực hiện Flow approval rồi deploy theo mô hình đã chọn.

**Bước 5 — Quan sát.** Đặt release marker, theo dõi 5xx, p95, replica readiness, JVM/DB và error budget trong cửa sổ 10–30 phút minh họa. Lưu dashboard/query/log không chứa dữ liệu nhạy cảm.

**Bước 6 — Diễn tập rollback.** Trong sandbox, giả lập image không đạt readiness hoặc lỗi business test; thực hiện rollback qua commit Git đối với GitOps hoặc Kubernetes revision đối với push-based CD. Chứng minh image digest trở về bản cũ, API hoạt động và pipeline không tự tái phát hành bản lỗi.

**Bước 7 — Dọn dẹp.** Kiểm tra namespace/ACR image/lịch sử artifact, chi phí và data retention; xóa tài nguyên lab chỉ sau khi đã bảo toàn bằng chứng và không còn dependency.

### 14.3. Test matrix

| ID | Điều kiện thử | Kết quả mong đợi |
| --- | --- | --- |
| T01 | PR có test fail | Pipeline đỏ, không deploy |
| T02 | PR thử đọc production secret | Không được cấp quyền/biến bí mật |
| T03 | Build thành công | Có JAR checksum, image digest, release ID |
| T04 | ACR scan không đạt policy | Candidate không được promote |
| T05 | Runner không tới ACR private endpoint | Pipeline fail rõ ở network/registry; không báo success |
| T06 | Pod staging không đạt readiness | Rollout không hoàn tất; có events/log |
| T07 | Staging đạt smoke test | Có bản ghi chất lượng và approval gate |
| T08 | Production promotion | Cùng digest với staging, có Git commit/approval |
| T09 | Người sửa trực tiếp Deployment GitOps | Controller báo OutOfSync và xử lý theo policy |
| T10 | Regression sau production | Có signal 5xx/business, rollback và xác nhận phục hồi |
| T11 | Có migration không tương thích | Pipeline chặn hoặc yêu cầu kế hoạch migration/rollback riêng |
| T12 | Dọn lab | Tài nguyên không còn phát sinh phí ngoài dự kiến |

### 14.4. Tiêu chí nghiệm thu

1. Không có credentials production trong job chạy từ PR không tin cậy; RAM role/service connection đúng phạm vi.
2. **Một build artifact** được tạo và được promote qua staging/production bằng digest có thể kiểm chứng.
3. Có report cho test, scan, build, image digest và review; test hoặc quality gate fail chặn phát hành.
4. Staging và production có probes/rollout strategy, smoke test và SLO gates.
5. GitOps (nếu chọn) có Application/manifest quản lý bằng Git, biết phân biệt Synced và Healthy.
6. Rollback đưa traffic và hành vi ứng dụng về đúng bản đã ổn định; source of truth được cập nhật.
7. Có mô tả cách xử lý migration DB, giữ retention image cũ và kiểm soát chi phí runner/registry.
8. Toàn bộ bước có thể truy vết bằng release ID, Git SHA, deployment commit, actor và timestamp.

## 15. Những lỗi thiết kế cần tránh

1. **Chỉ chạy build không chạy test:** Tạo image nhanh nhưng không có bảo đảm chất lượng.
2. **Dùng tag mutable `latest` ở production:** Không xác định được bytes của bản đã phát hành.
3. **Build riêng mỗi môi trường:** Không chứng minh production sử dụng đúng artifact đã được staging kiểm thử.
4. **Cấp deploy credentials cho mọi PR:** Code không tin cậy có thể lạm dụng quyền cloud.
5. **Bật auto-deploy trên ACR push cho production không qua gate:** Bỏ qua approval, smoke/SLO và policy scan.
6. **Để CI và Argo CD cùng sửa Deployment:** Drift và ghi đè qua lại.
7. **Tin rằng rollout success đồng nghĩa ứng dụng thành công:** HTTP 200 health không chứng minh nghiệp vụ.
8. **Tăng timeout vô hạn để che readiness lỗi:** Che nguyên nhân gốc và làm phát hành chậm.
9. **Chạy migration phá tương thích trước khi hết cửa sổ rollback:** Bản cũ không thể hoạt động khi phải phục hồi.
10. **Xóa image/JAR cũ quá sớm:** Không còn artifact để rollback.
11. **Không kiểm tra registry/VPC endpoint trước:** Pipeline chỉ lỗi ở giai đoạn phát hành production.
12. **Tắt hoàn toàn scan vì false positive:** Mất kiểm soát supply chain; cần quy trình exception có hạn.
13. **Không ghi release marker:** Khó liên kết thay đổi với incidents và metrics.
14. **Không dự trù surge/canary resources:** Rollout thiếu capacity hoặc tạo phí bất ngờ.
15. **Coi rollback GitOps là `kubectl undo` thủ công:** Auto-sync có thể đưa image lỗi trở lại.
16. **Không đo chất lượng pipeline:** Flaky test và sự cố production lặp lại mà không có cải tiến.

## 16. Tài liệu Alibaba Cloud và Kubernetes tham khảo

Các liên kết dùng để kiểm tra khả năng sản phẩm. Luôn đối chiếu region, edition, IAM policy và phiên bản console trước khi cấu hình:

- [Alibaba Cloud DevOps – What is Pipeline Flow](https://www.alibabacloud.com/help/en/yunxiao/user-guide/what-is-the-pipeline): pipeline Java, Docker, quality gates và các mục tiêu ECS/ACK/SAE.
- [Alibaba Cloud DevOps – Kubernetes kubectl deployment](https://www.alibabacloud.com/help/en/yunxiao/user-guide/kubernetes-kubectl-released-1): Flow template Java, Kubernetes apply và deployment logs.
- [Alibaba Cloud DevOps – CI/CD trong môi trường VPC](https://www.alibabacloud.com/help/en/yunxiao/getting-started/how-to-implement-ci-cd-in-a-vpc-network-environment): runner, ACR private endpoint và ACK API.
- [Container Registry – Product overview](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry): registry editions, security capabilities, build và replication.
- [Container Registry – Build repositories and images](https://www.alibabacloud.com/help/en/acr/user-guide/create-a-repository-and-build-images): nguồn code, rules và automated image builds.
- [Container Registry – Scan container images](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images): image CVE scanning và security blocking.
- [ACK One GitOps – Best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): source repo, ACR, multi-cluster deployment và rollback.
- [ACK One GitOps – Get started](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops): fleet, Argo CD, Git repo và prerequisites.
- [ACK One GitOps – Deploy and roll back applications](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops): update image từ Git và trạng thái ứng dụng.
- [ACK – Zero-downtime rolling updates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments): readiness, connection draining và giới hạn rollout.
- [SAE – Application deployment overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview): JAR/WAR, image deploy, runtime và CI/CD integration.
- [SAE – Deploy applications](https://www.alibabacloud.com/help/en/sae/sae-application-deployment/): image/code package và giới hạn Helm.
- [RAM – Assume a role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role): STS, AssumeRole và OIDC federation cho pipeline.
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling update, status, revision history và cách xử lý tiến trình.
- [Argo CD – Core concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/): Application, sync, health và desired state.

