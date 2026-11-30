# Promote cùng artifact giữa các môi trường

> **Chương:** CI/CD và GitOps  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Xây dựng, triển khai và vận hành ứng dụng trên Alibaba Cloud với RAM, VPC, ECS, OSS, RDS, ACK và những dịch vụ container/serverless; áp dụng tự động hóa, bảo mật, giám sát và kiểm soát chi phí trong quy trình phát hành.

## 1. Mục tiêu học tập

Sau khi học bài này, người học có thể:

1. Giải thích **build once, deploy many** và phân biệt **artifact bất biến** với **cấu hình theo môi trường**.
2. Xác định phiên bản phát hành bằng **digest/checksum**, commit nguồn, metadata, kết quả kiểm thử và thông tin provenance thay vì chỉ tin nhãn `latest`.
3. Thiết kế quy trình chuyển cùng artifact từ **dev → staging → production**, có điều kiện chấp nhận, người phê duyệt, nhật ký và khả năng rollback.
4. Sử dụng **Alibaba Cloud Container Registry (ACR)** làm nơi lưu image, **ACK** làm đích triển khai và **ACK One GitOps/Argo CD** làm bộ đồng bộ trạng thái ứng dụng khi phù hợp.
5. Thiết kế biến môi trường, ConfigMap, Secret, KMS và các overlay Helm/Kustomize mà **không phải build lại** vì khác cấu hình.
6. Nhận biết sự khác nhau giữa **promote artifact**, **promote deployment configuration**, **replicate image** và **rebuild ứng dụng**.
7. Kiểm tra image thực sự đang chạy, trạng thái health/rollout, tương thích migration cơ sở dữ liệu và hồ sơ triển khai.
8. Xử lý tình huống image tag bị ghi đè, deployment dùng sai artifact, GitOps tự động cập nhật nhầm production hoặc rollback thất bại.

**Tình huống xuyên suốt:** Một nhóm xây ứng dụng Spring Boot `shop-api`, sử dụng ACR lưu OCI image, ACK chạy workload và RDS lưu đơn hàng. Nhóm muốn kiểm thử chính xác image đã qua staging trước khi đưa vào production. Khi production lỗi, nhóm phải chỉ ra **commit nào, image digest nào, bộ cấu hình nào** đã được triển khai và khôi phục có kiểm soát.

## 2. Promote cùng artifact có nghĩa là gì?

Trong quy trình CI/CD, **artifact** là đầu ra có thể triển khai của lần build đã xác định, chẳng hạn JAR, ZIP hoặc OCI container image. **Promotion** là việc cho phép **cùng đầu ra đó** được dùng ở môi trường tiếp theo sau khi qua những bước đánh giá phù hợp.

Ví dụ đúng:

~~~text
Commit abc123
  → Build một lần
  → shop-api:git-abc123
  → sha256:0123...789a (digest của image)
  → triển khai digest này lên Dev
  → kiểm thử Dev
  → triển khai cùng digest lên Staging
  → kiểm thử Staging + phê duyệt
  → triển khai cùng digest lên Production
~~~

Ví dụ dễ gây sai lệch:

~~~text
Dev:     build từ nhánh develop → shop-api:dev
Staging: checkout nhánh staging rồi build lại → shop-api:staging
Prod:    checkout main, build lần ba → shop-api:prod
~~~

Ba lần build có thể tạo **ba bộ byte khác nhau**, ngay cả khi code nhìn qua giống nhau, vì khác dependency, base image, thời gian build, toolchain hoặc tham số. Khi production lỗi, một lần chạy staging trước đó chưa chắc đã kiểm thử đúng artifact production.

**Nguyên tắc cốt lõi:** Chỉ có **một lần tạo release candidate**. Các môi trường xác nhận và triển khai cùng release candidate đó; cấu hình runtime/triển khai được tách riêng và kiểm soát độc lập.

### 2.1. Vì sao không chỉ dựa vào tag?

| Định danh | Ý nghĩa | Có đảm bảo nội dung bất biến? |
| --- | --- | --- |
| Git branch `main` | Nhánh mã nguồn hiện tại | **Không**: nhánh tiếp tục thay đổi |
| Git commit SHA | Một revision của mã nguồn | Xác định nguồn, chưa đủ để xác định binary nếu build không tái lập |
| Image tag `latest` | Nhãn có thể đổi sang manifest khác | **Không** |
| Image tag `v1.8.2` | Nhãn phát hành dễ đọc | Chỉ ổn định nếu registry ngăn ghi đè và quy trình tuân thủ |
| OCI image digest `sha256:...` | Hash của image manifest được tham chiếu | **Có** đối với đúng nội dung manifest được băm |
| JAR checksum `SHA-256` | Hash byte của JAR | **Có** đối với tệp được kiểm tra |

Tag có ích cho con người, nhưng **digest** thích hợp hơn để xác nhận chính xác image đã qua kiểm thử. Một digest có thể đại diện image manifest hoặc **multi-platform manifest index**; khi kiểm tra runtime, cần hiểu digest nào thuộc chỉ mục chung và digest nào thuộc image theo kiến trúc.

### 2.2. Build một lần không đồng nghĩa cấu hình giống nhau

Trong cùng image, ứng dụng có thể kết nối vào RDS dev hoặc RDS production tùy **configuration** và **secret** được truyền lúc chạy.

| Thành phần | Giữ nguyên khi promote | Thay đổi được theo môi trường |
| --- | --- | --- |
| JAR/code đã đóng gói | Có | Không |
| OCI image và digest | Có | Không |
| SBOM, chữ ký, báo cáo scan theo digest | Gắn với cùng artifact | Chính sách chấp nhận có thể khác |
| RDS endpoint, VPC, namespace | Không | Có |
| Resource requests/limits, replica | Không | Có, theo GitOps config |
| Secret/token/DB password | Không nằm trong image | Từ nguồn secret riêng từng môi trường |
| Feature flag | Code hỗ trợ chung | Giá trị runtime khác nếu đã phê duyệt |
| Cấu hình traffic/ingress/canary | Không | Theo môi trường và chính sách rollout |

**Không đóng gói URL production, mật khẩu hoặc AccessKey vào JAR/image.** Làm vậy buộc phải build lại khi đổi môi trường và có thể làm lộ bí mật trong registry.

## 3. Mô hình CI/CD với artifact được promote

~~~mermaid
flowchart LR
    A["Git commit + pull request"] --> B["CI: test, build, scan"]
    B --> C["ACR: release candidate theo digest"]
    C --> D["Dev deploy: digest D"]
    D --> E{"Gate Dev PASS?"}
    E -->|"Có"| F["Staging deploy: cùng digest D"]
    E -->|"Không"| X["Dừng / sửa code, build release candidate mới"]
    F --> G{"Gate staging + approval PASS?"}
    G -->|"Có"| H["Production deploy: cùng digest D"]
    G -->|"Không"| Y["Dừng / điều tra"]
    H --> I["Health, metrics, rollout và audit"]
    I --> J{"Ổn định?"}
    J -->|"Có"| K["Hoàn tất phát hành"]
    J -->|"Không"| R["Rollback/mitigate bằng digest đã biết tốt"]
~~~

Phân tách trách nhiệm:

- **CI** tạo và kiểm tra release artifact. Hệ thống CI có thể là Alibaba Cloud DevOps Flow, ACR build hoặc nền tảng khác được tổ chức sử dụng.
- **Registry/artifact repository** lưu artifact, metadata và bằng chứng kiểm thử.
- **CD** triển khai artifact đã được chọn tới đúng môi trường. Với container có thể là ACK, EDAS hoặc Function Compute tùy runtime.
- **GitOps** biến Git thành nguồn trạng thái mong muốn của ứng dụng trên Kubernetes, đồng bộ bằng Argo CD/ACK One GitOps; đổi phiên bản bằng pull request và commit.
- **Release governance** quyết định lúc nào được promote, ai phê duyệt, điều kiện fail, cách rollback và cách xác minh chạy thật.

Luồng này không yêu cầu tất cả môi trường dùng chung một Kubernetes cluster. Dev, staging, production có thể nằm trên **cluster, namespace, account hoặc region riêng**, miễn có khả năng kéo **đúng artifact** và kiểm soát cấu hình.

## 4. Các dịch vụ Alibaba Cloud liên quan

| Sản phẩm | Vai trò trong quy trình | Chú ý triển khai |
| --- | --- | --- |
| **Alibaba Cloud DevOps Flow (Yunxiao)** | Chạy pipeline, chuyển artifacts giữa job, tạo manual confirmation | Cấu hình stage/host group theo môi trường, không giả định chọn environment tự do trong một VM Deploy job |
| **Container Registry (ACR)** | Lưu OCI image, tag, digest, phân quyền repo, scan và phân phối | Ưu tiên private repository; tag immutability tại phiên bản hỗ trợ |
| **Container Service for Kubernetes (ACK)** | Chạy Deployment/Service/Ingress; rolling update và health probe | Kiểm tra node có quyền kéo image từ registry ở đúng vùng |
| **ACK One GitOps / Argo CD** | Đồng bộ manifest từ Git tới nhiều ACK cluster | Tách quyền và auto-sync/manual-sync cho môi trường |
| **RAM / STS** | Danh tính ngắn hạn cho CI runner, pull image, GitOps controller | Quyền tối thiểu theo registry, cluster và vai trò |
| **KMS / Secrets Manager** | Quản lý secret/runtime credential | Không lưu secret trong image hoặc Git plaintext |
| **SLS / ARMS / CloudMonitor** | Log, trace, metric, health và quan sát sau phát hành | Theo dõi theo artifact version và environment |
| **RDS / OSS / VPC** | Thành phần mà ứng dụng phụ thuộc | Cấu hình endpoint, network, backup và chính sách khác nhau theo môi trường |

Theo tài liệu chính thức, **ACR** hỗ trợ quản lý digest, kiểm tra lỗ hổng và phân phối image. Một số tính năng như image signing hoặc threat blocking tùy **edition**; kiểm tra quyền sở hữu, chi phí và khả năng của ACR Personal/Enterprise tại thời điểm triển khai.

**ACK One GitOps** dựa trên Argo CD, hỗ trợ triển khai trên nhiều cluster và sync từ repository. Alibaba Cloud hướng dẫn quy trình Dev có thể tự cập nhật, còn Staging/Production yêu cầu phê duyệt hoặc thủ tục phát hành tùy cấu hình. Chính sách tự động thật sự cần do đội vận hành quyết định và kiểm chứng trên từng cluster.

## 5. Định nghĩa artifact bất biến và release record

Khi CI tạo image, cần ghi một **release record** gắn artifact với bằng chứng build và test:

| Trường | Ví dụ minh họa | Vai trò |
| --- | --- | --- |
| `release_id` | `shop-api-2026.11.29-abc123` | Tên phát hành nội bộ |
| `source_commit` | `abc123...` | Liên kết tới code được build |
| `build_run_id` | `ci-1842` | Bằng chứng quá trình build |
| `artifact_repository` | `registry.example.aliyuncs.com/shop/shop-api` | Nơi lưu image |
| `image_digest` | `sha256:<64 ký tự hex>` | Định danh chính xác image |
| `image_platforms` | `linux/amd64` hoặc danh sách multi-arch | Kiến trúc được hỗ trợ |
| `sbom_ref` | URI của SBOM theo artifact | Danh sách thành phần |
| `scan_result` | PASS theo chính sách CVE | Đánh giá security |
| `signature/provenance` | Vị trí bằng chứng ký/attestation nếu hỗ trợ | Xác minh nguồn gốc |
| `deploy_config_revision` | Commit GitOps cho từng môi trường | Cấu hình triển khai |
| `approvals` | Dev QA, release owner, security khi cần | Kiểm soát promotion |
| `postdeploy_evidence` | Health, smoke, metric, rollout | Bằng chứng phát hành |

**Checksum là điều kiện nhận dạng, không phải chứng nhận an toàn.** Một image digest cố định vẫn có thể chứa CVE hoặc cấu hình độc hại; cần kết hợp scan, signature/provenance khi được hỗ trợ, review và phân quyền.

### 5.1. Tag immutability ở ACR

Container Registry Enterprise Edition có thể bật **immutable tags** ở cấp repository. Theo tài liệu cập nhật 17/09/2026, tính năng này ngăn ghi đè **tag trừ `latest`**; `latest` vẫn có thể bị ghi đè. Vì vậy:

1. Không dùng `latest` làm định danh promotion.
2. Dùng tag dễ đọc theo commit/release cho tìm kiếm.
3. Lưu **digest chính thức** được registry trả về sau push.
4. Pin Deployment bằng `repository@sha256:...`.
5. Giữ chính sách dọn image tránh xóa artifact đang được production sử dụng.

Một tag bất biến giúp quản trị nhưng **không thay thế kiểm tra digest trong manifest và runtime**.

## 6. Ví dụ build một lần với Spring Boot

Giả định Maven build ứng dụng `shop-api`, đóng gói thành `target/shop-api.jar`. Thực hiện build/test **chỉ một lần** trong pipeline cho mỗi release candidate.

### 6.1. Tạo JAR và kiểm thử trước khi đóng gói

~~~bash
# Ví dụ chạy trong CI với JDK tương thích dự án.
./mvnw -B clean verify
cp target/shop-api-*.jar target/shop-api.jar
sha256sum target/shop-api.jar
~~~

Lệnh `cp` chỉ phù hợp nếu Maven sinh đúng một JAR đúng loại; cấu hình dự án thực tế phải xác định artifact name rõ ràng và tránh chọn nhầm original JAR, test JAR hoặc nhiều bản đóng gói. `sha256sum` là tiện ích shell thường có trên runner Linux; nếu không có, dùng công cụ hash được môi trường hỗ trợ.

Một Dockerfile minh họa:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/shop-api.jar /app/app.jar
EXPOSE 8080
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Cần xác nhận thư mục/permission và Java runtime đúng với dự án. Trong quy trình bảo mật cao hơn, **pin base image bằng digest** và dùng image base đã được kiểm soát.

### 6.2. Build và push một image lên ACR

Ví dụ lệnh tham khảo; các giá trị `registry...`, namespace và tag phải thay bằng tài khoản thực:

~~~bash
# CI build stage: một lần cho release candidate.
IMAGE_REPO="registry.example.aliyuncs.com/shop/shop-api"
RELEASE_TAG="git-abc123"

docker build -t "$IMAGE_REPO:$RELEASE_TAG" .
docker push "$IMAGE_REPO:$RELEASE_TAG"

# Xem digest/manifest mà registry đã nhận:
docker buildx imagetools inspect "$IMAGE_REPO:$RELEASE_TAG"
~~~

Đầu ra kiểm tra cho biết digest của manifest hoặc manifest index. Ghi lại **đầy đủ 64 ký tự hex** từ registry đã xác minh. Đường dẫn trong ví dụ là placeholder, không phải một endpoint có thể truy cập thật. Thực tế cần login ACR bằng credential tạm/quyền thích hợp trước push.

**Sai lầm:** CI stage dev build image `shop-api:dev`, rồi Staging stage chạy lại `docker build -t shop-api:staging`. Đó là **rebuild**, không phải promote cùng artifact.

### 6.3. Ghi manifest phát hành

~~~yaml
# Ví dụ hồ sơ phát hành do pipeline tự lưu; không phải cấu hình ACR trực tiếp.
releaseId: shop-api-2026-11-29-abc123
sourceCommit: "abc123...full-commit"
buildRun: ci-1842
image:
  repository: registry.example.aliyuncs.com/shop/shop-api
  tag: git-abc123
  digest: "sha256:<điền digest thật từ ACR>"
  platforms:
    - linux/amd64
checks:
  unitTests: passed
  integrationTests: passed
  securityScan: passed
  sbomGenerated: true
promotion:
  dev: pending
  staging: pending
  production: pending
~~~

Bản ghi này nên lưu cùng lịch sử pipeline hoặc artifact repository có quyền phù hợp, được liên kết tới commit và bằng chứng approval. Không lưu credential, token hay toàn bộ biến môi trường bí mật trong release record.

## 7. Tách cấu hình môi trường khỏi artifact

Cùng image có thể chạy với các tham số khác nhau do **deployment configuration** đưa vào lúc chạy.

### 7.1. Cấu hình Spring Boot

Spring Boot nhận cấu hình theo nguồn như file `application.yml`, environment variables hoặc config ngoài, với thứ tự ưu tiên được framework xác định. Ứng dụng nên **cài cơ chế lựa chọn**, còn giá trị mỗi môi trường cung cấp từ bên ngoài.

Ví dụ `application.yml` trong source:

~~~yaml
spring:
  application:
    name: shop-api
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Các giá trị phải được cung cấp qua runtime. Không đặt user/password thật trong Git hoặc image. Nếu nguồn KMS/Secret Manager được tích hợp qua sidecar/CSI/SDK, cần xác minh cách đồng bộ, xoay vòng và reload secret khi ứng dụng đang chạy.

**Phân biệt:**

- **Artifact version:** image digest.
- **Runtime config:** DB endpoint, biến môi trường, request timeout, replica, quota, feature flag.
- **Secret:** mật khẩu/token/credential; thường cần quy trình quản lý riêng.
- **Infrastructure version:** Terraform, Helm chart, Kustomize base hoặc manifest Git revision.

Khi triển khai, cần ghi cả artifact version **và** deploy config revision. Cùng image nhưng khác config vẫn có thể tạo hành vi khác.

### 7.2. Kubernetes Deployment sử dụng image digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-staging
  labels:
    app: shop-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: shop-api
          image: registry.example.aliyuncs.com/shop/shop-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: shop-api-config
            - secretRef:
                name: shop-api-db-credentials
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 15
~~~

**Digest toàn ký tự `a` chỉ là placeholder** để minh họa cú pháp; phải thay bằng giá trị thật từ ACR trước khi áp dụng. Tên namespace và endpoint cũng là ví dụ. Các probe chỉ thành công nếu Spring Boot Actuator và liveness/readiness đã cấu hình, ứng dụng thực sự mở cổng 8080 và có lifecycle phù hợp.

Khi dùng cùng image ở prod, triển khai container với **cùng digest**, thay namespace, replicas, ConfigMap/Secret, resource quota và ingress theo chính sách production.

### 7.3. ConfigMap và Secret

Ví dụ ConfigMap của staging:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-config
  namespace: shop-staging
data:
  SPRING_PROFILES_ACTIVE: "staging"
  CHECKOUT_FEATURE_ENABLED: "true"
  REQUEST_TIMEOUT_MS: "3000"
  SPRING_DATASOURCE_URL: "jdbc:mysql://rds-staging.example.internal:3306/shop"
~~~

Đây là giá trị không bí mật để minh họa. Trong thực tế, URL host nội bộ và tên database vẫn có thể cần hạn chế theo chính sách tổ chức. **Không lưu mật khẩu DB trong ConfigMap.** Kubernetes Secret có giá trị được mã hóa base64 trong YAML thông thường, **base64 không phải mã hóa bảo mật**. Bảo vệ Secret bằng quyền RBAC, encryption at rest và tích hợp dịch vụ quản lý secret nếu được hỗ trợ.

## 8. Cấu trúc GitOps cho Dev, Staging và Production

Tách **repo source ứng dụng** và **repo manifest/deployment** để promotion rõ ràng.

~~~text
shop-api-source/
  pom.xml
  src/
  Dockerfile
  .ci/

shop-api-deploy/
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
    production/
      kustomization.yaml
      configmap.yaml
  policies/
    promotion-rules.md
~~~

Trong `base/deployment.yaml` mô tả cấu trúc workload chung; trong từng `overlay` chỉ đặt những khác biệt có chủ đích như namespace, replica, ingress, config hoặc artifact digest được phê duyệt.

**Lưu ý:** Có thể dùng Helm values cho mỗi môi trường thay Kustomize. Chỉ dùng một phương án rõ ràng trong cùng phần triển khai để tránh nhiều lớp ghi đè khó hiểu.

### 8.1. Kustomize overlay pin digest

Ví dụ `overlays/staging/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: shop-staging
resources:
  - ../../base
  - configmap.yaml
images:
  - name: registry.example.aliyuncs.com/shop/shop-api
    digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
replicas:
  - name: shop-api
    count: 2
~~~

Trong thực tế, thay digest bằng bản được CI xác minh. Khi promote từ staging sang production, tạo pull request **chỉ cập nhật digest đích tới digest đã PASS staging**, cộng những thay đổi cấu hình production được xem xét riêng.

Điểm kiểm soát là: **CI build artifact**, còn **GitOps manifest ghi đích đang chạy**. ACK One GitOps/Argo CD đọc revision Git và đồng bộ cluster; không bắt buộc image updater tự chọn tag “mới nhất” cho production.

### 8.2. Pull request promotion mẫu

~~~text
PR: Promote shop-api release abc123 to production

Image:
  registry.example.aliyuncs.com/shop/shop-api@sha256:0123...789a

Bằng chứng:
  - Build CI #1842 PASS
  - Tests Dev PASS
  - Tests Staging PASS
  - ACR scan PASS theo policy
  - Staging deployment giữ đúng digest và Healthy
  - RDS migration đã đánh giá tương thích
  - Owner phê duyệt

Thay đổi Git:
  overlays/production/kustomization.yaml:
    image digest: old → new

Kế hoạch sau deploy:
  - kiểm tra readiness/rollout
  - smoke test checkout
  - quan sát p95/5xx/đơn hàng
  - rollback về old digest nếu vượt ngưỡng
~~~

PR mô tả phải tham chiếu **digest thật đầy đủ**, không chỉ phiên bản viết tắt.

## 9. Quy trình promote từng môi trường

### 9.1. Dev: phản hồi nhanh cho nhà phát triển

- CI chạy unit/integration tests, static checks, scan artifact.
- Tạo một image duy nhất, push lên ACR và lưu digest.
- Cập nhật manifest Dev dùng digest đó; có thể auto-sync khi chính sách Dev cho phép.
- Chạy smoke test: ứng dụng sẵn sàng, một request API cơ bản, kết nối DB test.
- Kết quả thất bại thì **chặn promotion**; sửa code và tạo **release candidate mới**.

Tại Dev, tính năng thử nghiệm và dữ liệu giả có thể linh hoạt hơn nhưng credential, tài nguyên và dữ liệu nhạy cảm vẫn cần được quản lý.

### 9.2. Staging: xác nhận ứng viên phát hành

- Kiểm tra artifact digest hiện ở Dev và release record hợp lệ.
- Tạo PR/cập nhật manifest Staging, **không chạy lại `docker build`**.
- Đồng bộ Staging bằng ACK One GitOps/Argo CD hoặc CD job tương đương.
- Chạy integration, API contract, end-to-end checkout giả lập, kiểm tra migration và hiệu năng trong tải cho phép.
- Kiểm tra hệ thống phụ thuộc như RDS, Redis/Tair, OSS và WAF/ALB theo điều kiện staging.
- Ghi evidence: **digest staging chạy thật**, revision Git, tests và thời gian.

Staging không nhất thiết giống hoàn toàn production về quy mô, nhưng cần tương đồng về **đường thực thi quan trọng**, cấu hình liên quan đến nghiệp vụ, data schema và tích hợp để kết quả có ý nghĩa.

### 9.3. Production: thay đúng phiên bản đã qua gate

- Chỉ nhận release candidate đã PASS staging và còn nằm trong registry.
- Xác nhận operator, account, cluster, namespace, region và image pull permission.
- Kiểm tra kế hoạch cập nhật Deployment, số replica, rollout strategy và trạng thái dependency.
- Phê duyệt PR/Manual Confirmation theo chính sách.
- Đồng bộ manifest Production tới digest đã chọn; theo dõi rollout và chỉ số trải nghiệm thực tế.
- Lưu release record và kết quả vận hành, thông báo phát hành nếu quy trình yêu cầu.

**Một digest đã thành công ở staging không bảo đảm production sẽ không lỗi**: dữ liệu, tải, secret, hạn mức, network policy và quy mô khác nhau. Vì vậy production cần post-deploy verification và phương án rollback.

## 10. Phân biệt promotion với rebuild và replication

Ba thao tác thường bị gọi chung là “đưa image lên production”, nhưng ý nghĩa khác nhau:

| Thao tác | Điều thay đổi | Có giữ nguyên artifact không? |
| --- | --- | --- |
| **Promote** | Trạng thái phê duyệt và manifest của môi trường đích | Có, nếu digest không đổi |
| **Retag** | Nhãn gắn vào cùng manifest image | Có thể giữ, nhưng **phải kiểm tra digest** |
| **Replicate/copy registry** | Vị trí lưu image ở repo, account hoặc region khác | Chỉ kết luận “cùng artifact” sau khi kiểm tra digest/manifest và provenance |
| **Rebuild** | Chạy lại compile/package/docker build | Không được giả định cùng byte |
| **Change config** | ConfigMap, Secret reference, replica hoặc Helm values | Image không đổi, hành vi runtime có thể khác |
| **Database migration** | Schema/dữ liệu DB | Không thuộc image; phải quản lý rollout tương thích |

### 10.1. Khi Dev và Production ở các region khác nhau

ACR Enterprise Edition có hỗ trợ phân phối/sync image liên vùng theo tính năng và gói. Có thể dùng registry gần ACK cluster để giảm độ trễ kéo image, nhưng phải đảm bảo:

1. Source và destination repository được ủy quyền.
2. Đích có đúng artifact/manifest sau đồng bộ.
3. **Digest theo image manifest** khớp khi cơ chế copy giữ nguyên manifest; nếu hệ thống chuyển đổi manifest, phải có kiểm chứng provenance và sự tương đương của payload, không tuyên bố hash phải giống trong mọi trường hợp.
4. Manifest production tham chiếu **đúng địa chỉ registry đích và digest đã xác minh tại đích**.
5. Thời điểm artifact sẵn sàng, quota/chi phí network và retention phù hợp.

Đừng coi copy một **tag** là đủ: nếu tag bị ghi đè sau khi Dev chạy, staging hoặc production có thể kéo một manifest khác.

### 10.2. Khác biệt giữa image digest và runtime imageID

Kubernetes Deployment spec có thể lưu `repository@sha256:...`; sau khi Pod chạy, runtime có trường `imageID`. Tùy runtime và multi-platform image, digest trong `imageID` có thể trỏ tới manifest theo kiến trúc, không nhất thiết đúng chuỗi của manifest list mà CI ghi. Khi đối chiếu, phải phân biệt **image index**, **platform manifest** và **image config digest**.

Điều quan trọng là triển khai đã resolve tới **đúng nội dung đã phê duyệt**, không phải ép mọi trường hiển thị một chuỗi hash giống nhau nếu chúng biểu diễn các đối tượng OCI khác nhau.

## 11. Thực hành GitOps với ACK One/Argo CD

Theo tài liệu Alibaba Cloud 2026, **ACK One GitOps** được triển khai trên Fleet instance và dựa trên Argo CD để quản lý ứng dụng nhiều cluster. Tùy tình huống, đội vận hành cấu hình Application/ApplicationSet trỏ tới đường dẫn GitOps cho từng môi trường.

### 11.1. Tạo Application theo môi trường

Một ví dụ **Argo CD Application** cho staging, rút gọn để học:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: shop-api-staging
  namespace: argocd
spec:
  project: shop-staging
  source:
    repoURL: https://git.example.com/platform/shop-api-deploy.git
    targetRevision: main
    path: overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: shop-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

**YAML minh họa**: URL repository, tên Argo CD namespace, project và cluster server phải thay bằng môi trường thật. Với ACK One Fleet quản lý nhiều cluster, `destination.server` và quyền deploy phụ thuộc cluster đã đăng ký, không mặc định tất cả dùng `https://kubernetes.default.svc`.

Ở staging/prod, có thể **không bật `automated` sync**, để việc cập nhật yêu cầu thao tác/phê duyệt; hoặc bật sync tự động sau khi PR được phê duyệt và merge nếu tổ chức chấp nhận cơ chế đó. “Manual” và “automated” là chính sách phân phối, không phải bảo đảm bảo mật tự thân.

### 11.2. Image updater có thể phá nguyên tắc promotion như thế nào?

Một số pipeline GitOps dùng **Argo CD Image Updater** để tự tìm tag mới trong ACR và cập nhật Git. Nếu updater được cấu hình tự chọn image mới nhất ở cả dev, staging, production, production có thể lên một digest **chưa được Staging kiểm thử và duyệt**.

Giải pháp:

- Chỉ auto-update **Dev** theo điều kiện release candidate.
- Khi Dev PASS, promotion controller/người chịu trách nhiệm **đưa digest cụ thể** sang Staging.
- Khi Staging PASS và approval, **đưa đúng digest đó** sang Production.
- Tắt hoặc hạn chế updater tự thay giá trị Production nếu chính sách yêu cầu gate.
- Bảo vệ nhánh/cấu hình Production bằng code review, branch protection và quyền sửa.

Tài liệu ACK One có các ví dụ sử dụng chiến lược `semver`, `latest`, `name` hoặc `digest` cho image updater. Đây là chiến lược **chọn ứng viên từ registry**; để giữ “build once, promote approved digest”, cần thêm **release gate** và quyền ghi đúng môi trường.

### 11.3. Drift và source of truth

Argo CD so trạng thái cluster với manifest trong Git, có thể tự đồng bộ hoặc báo OutOfSync. Người vận hành không nên dùng `kubectl set image` trực tiếp trên production rồi quên cập nhật Git: controller có thể **đồng bộ lại** theo cấu hình cũ, khiến thay đổi thủ công mất hiệu lực.

Trong tình huống khẩn cấp:

1. Theo runbook ứng cứu đã phê duyệt, ghi rõ thay đổi trực tiếp nếu cần.
2. **Đưa desired state trong Git về đúng artifact** để không bị controller ghi đè.
3. Kiểm tra trạng thái sync/health và lưu audit.

GitOps giữ lịch sử desired state; **Git rollback không tự hồi phục database hoặc dữ liệu đã bị thay bởi phiên bản mới**.

## 12. CI/CD với DevOps Flow và artifact cho ECS

Không phải ứng dụng nào cũng chạy trên ACK. Với Spring Boot chạy trên **ECS VM**, có thể dùng Alibaba Cloud DevOps **Flow** để build JAR một lần, lưu artifact, rồi triển khai lại đúng JAR đó cho các host group.

Theo tài liệu Flow:

- **Artifacts** là kết quả được tạo trong pipeline, dùng lại bởi job/stage phía sau; chúng khác **cache** dùng để tái sử dụng dependency và tăng tốc build.
- Có thể tải artifact từ repository hoặc package source để triển khai host/ACK; khả năng ACR source phụ thuộc loại instance/đường tích hợp.
- Flow hỗ trợ **VM Deploy** cho ECS host được quản lý qua runner/agent, dùng host group riêng cho từng environment.
- Trong một pipeline triển khai host, **không thể chọn environment động lúc chạy** theo mô tả tài liệu. Cấu hình job riêng cho từng host group và chèn **Manual Confirmation** giữa các stage khi cần.

Một pipeline logic:

~~~text
Source commit abc123
  └─ Test + Build once → shop-api-abc123.jar + SHA-256
       └─ Upload vào artifact repository
            ├─ VM Deploy Dev: download đúng checksum
            ├─ Manual confirmation
            ├─ VM Deploy Staging: download đúng checksum
            ├─ Approval
            └─ VM Deploy Production: download đúng checksum
~~~

Mỗi VM Deploy job chỉ **tải artifact đã tạo trước đó**, thay đổi cấu hình môi trường bên ngoài JAR và kiểm tra checksum trước khi restart service. Nếu job chạy lại `mvn package`, quy trình đã chuyển thành rebuild.

**Cần lưu ý:** Quản trị process ở ECS phải có health check, rollback JAR, log, user chạy dịch vụ không đặc quyền và kế hoạch khởi động lại an toàn. Dùng cùng JAR không bù được cấu hình host khác nhau hoặc Java runtime không tương thích.

## 13. Điều kiện chấp nhận (promotion gates)

Promotion gate quyết định **bản phát hành có đủ bằng chứng để đi tiếp không**. Gate nên dựa trên rủi ro thay vì đặt một danh sách kiểm tra quá nặng cho mọi thay đổi.

| Gate | Dev | Staging | Production |
| --- | --- | --- | --- |
| Build và unit test | Bắt buộc | Dùng bằng chứng từ CI | Dùng bằng chứng từ CI |
| Dependency/image scan | Bắt buộc theo policy | Kiểm tra artifact không bị thay | Recheck nếu CVE mới hoặc policy yêu cầu |
| Image digest | Ghi nhận từ ACR | Phải trùng artifact được chọn | Phải trùng artifact Staging PASS |
| Integration/API contract | Smoke cơ bản | Đầy đủ theo luồng chính | Smoke an toàn |
| E2E/Synthetic journey | Có thể tự động | Checkout/test user | Kiểm tra ít gây tác động |
| Migration/DB compatibility | Kiểm thử trên DB test | Thử upgrade/rollback | Xác minh sẵn sàng trước release |
| Performance/SLO | Theo nhu cầu | Load test kiểm soát | Quan sát p95, error rate và availability |
| Manual approval | Tùy tổ chức | QA/release owner | Release owner, security khi cần |
| Rollback readiness | Có bản cũ | Thử được quy trình | Có digest cũ và phương án DB phù hợp |

**Không nhất thiết chạy lại toàn bộ bộ test đã gắn với binary** ở mỗi môi trường. Tuy nhiên các kiểm tra **tích hợp với cấu hình/mạng/DB của môi trường** phải chạy ở nơi tương ứng.

### 13.1. Promotion không có nghĩa promote mọi cấu hình

Giả sử Staging dùng `CHECKOUT_FEATURE_ENABLED=true` còn Production muốn tắt. **Cùng digest** vẫn được sử dụng, nhưng hành vi sẽ khác. Gate phải ghi rõ:

- Thay đổi nào do **artifact** gây ra?
- Thay đổi nào do **config/flag/secret** gây ra?
- Có feature flag hay schema mới làm hành vi khác nhau không?
- Có cần kiểm thử cả hai trạng thái hoặc một lần canary production không?

Vì vậy release record cần lưu cả **artifact digest** lẫn **config Git revision/feature flag snapshot**.

## 14. Database migration, compatibility và rollback

Đây là phần dễ khiến “promote cùng artifact” vẫn thất bại.

### 14.1. Quy tắc expand → migrate → contract

Với thay đổi database:

1. **Expand:** thêm cột/bảng/index theo cách phiên bản cũ vẫn chạy được.
2. **Migrate:** đổi ứng dụng và backfill dữ liệu, xác nhận cả phiên bản cũ và mới sử dụng được trong thời gian rollout.
3. **Contract:** xóa cột/đường cũ chỉ sau khi mọi instance và hệ thống phụ thuộc không còn dùng.

Ví dụ ứng dụng mới chuyển từ cột `phone` sang `phone_e164`. Nếu migration xóa `phone` ngay trước khi tất cả Pod mới Ready, các Pod cũ vẫn xử lý request có thể lỗi, canary cũng khó rollback. Giữ khả năng đọc/ghi tương thích qua giai đoạn chuyển tiếp.

### 14.2. Rollback phải phân biệt ba lớp

| Lớp | Cách quay lại | Giới hạn |
| --- | --- | --- |
| **Application image** | Đổi GitOps digest về bản trước đã biết tốt, sync lại | Không tự khôi phục schema hoặc dữ liệu |
| **Runtime config** | Revert commit ConfigMap/Helm values/feature flag | Secret/endpoint cần kiểm tra quyền và kết nối |
| **Database/data** | Theo kế hoạch migration/backup/restore được duyệt | Restore có thể làm mất thay đổi gần nhất và ảnh hưởng giao dịch |

**Không dựa hoàn toàn vào `kubectl rollout undo` khi Argo CD đang auto-sync.** Controller có thể reconcile trở lại desired state trong Git. Với GitOps, phương án lâu dài là **revert pull request/commit tới digest cũ** rồi để controller đồng bộ, đồng thời có đường ứng cứu khẩn cấp rõ ràng.

### 14.3. Canary và rollback dựa trên quan sát

Một quy trình progressive delivery ví dụ:

~~~mermaid
flowchart TD
    A["Production stable: digest A"] --> B["Triển khai digest B vào 5% traffic"]
    B --> C{"p95, 5xx, checkout success đạt?"}
    C -->|"Đạt"| D["Nâng 25% rồi kiểm tra"]
    C -->|"Không"| R["Dừng rollout, trở lại digest A"]
    D --> E{"Chỉ số tiếp tục đạt?"}
    E -->|"Đạt"| F["100% digest B"]
    E -->|"Không"| R
    F --> G["Theo dõi hậu triển khai và lưu release record"]
~~~

Các tỷ lệ là **ví dụ**, không phải mặc định của ACK. Canary cần cơ chế chia traffic được cấu hình thực tế (Argo Rollouts, Kruise Rollout, ALB/Ingress hoặc dịch vụ tương thích). Nếu chỉ dùng Kubernetes Deployment rolling update mặc định, nó **không tự tạo phép đo canary theo tỷ lệ người dùng chính xác**.

## 15. Kiểm tra đã triển khai đúng artifact chưa?

### 15.1. Kiểm tra desired state

Trước khi merge PR promotion, xác nhận:

- Môi trường production trỏ tới đúng repository và digest được phê duyệt.
- Kubernetes manifest được render từ đúng revision.
- Namespace, cluster, account và region khớp thông tin release.
- Secret/config không bị ghi đè vô tình trong cùng PR.
- Image tại registry đích vẫn còn và node có quyền pull.

Lệnh minh họa trên runner được cấp quyền:

~~~bash
# Kiểm tra manifest được Kustomize render (không in Secret thực).
kubectl kustomize deploy/overlays/production

# Hoặc kiểm tra thuộc tính image trong workload sau khi sync.
kubectl -n shop-prod get deployment shop-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
~~~

Thay `deploy/overlays/production` bằng đường dẫn repository thực; các lệnh mang tính đọc trạng thái. Nếu pipeline log đầu ra Kustomize chứa Secret đã được render, **không đưa toàn bộ YAML vào log công khai**.

### 15.2. Kiểm tra actual state và health

~~~bash
# Chỉ đọc thông tin rollout và trạng thái Pod.
kubectl -n shop-prod rollout status deployment/shop-api --timeout=180s
kubectl -n shop-prod get pods -l app=shop-api

# Có thể xem imageID do container runtime báo về.
kubectl -n shop-prod get pods -l app=shop-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

**Đừng coi `rollout status` PASS là đủ:** Pod Ready có thể vẫn lỗi luồng checkout hoặc tạo nhiều HTTP 5xx. Kết hợp synthetic transaction, RUM, ARMS traces, CloudMonitor/ALB metrics và log ứng dụng. Các tín hiệu phải gắn timestamp, release ID và môi trường.

### 15.3. Bằng chứng cần lưu sau mỗi promotion

| Dữ kiện | Giá trị cần giữ |
| --- | --- |
| Artifact | Repository + digest đầy đủ, tag tham khảo |
| Code | Commit nguồn, link PR, CI run |
| Build assurance | Test, scan, SBOM/provenance/signature khi có |
| GitOps | Commit/revision manifest, người duyệt, app sync state |
| Deployment | Cluster, namespace, resource, thời gian sync, image thực chạy |
| Verification | Health/smoke/E2E, p95, error rate, business success |
| Rollback | Digest cũ, điều kiện kích hoạt và kết quả nếu xảy ra |

Một hệ thống có thể nói **“Production đang chạy release abc123 đã qua staging”** khi có chứng cứ nối **commit → artifact → staging verification → approval → production runtime**, không chỉ vì tên tag giống nhau.

## 16. Bảo mật chuỗi cung ứng và phân quyền triển khai

### 16.1. Cấp quyền tối thiểu

- **CI builder** được push image vào repository ACR được phép; không mặc định có quyền triển khai production.
- **Dev deploy role** chỉ triển khai cluster/namespace Dev.
- **Staging/Production promotion role** có quyền cập nhật GitOps repo/đích thích hợp sau approval.
- **GitOps controller** dùng danh tính được cấp quyền tới đúng cluster; người viết source code không cần kubeconfig production.
- **Image pull identity** của ACK cần quyền đọc repository, ưu tiên cơ chế pull không cần secret theo edition/account hỗ trợ.
- **Secrets** nằm trong KMS/Secret Manager hoặc cơ chế bảo mật được duyệt; không đưa vào image, PR hay artifact manifest.

Nếu ACR ở region hoặc account khác ACK, kiểm tra đường mạng, DNS, endpoint registry, quyền RAM và phí truyền dữ liệu. Không tự mở repo public để giải quyết lỗi `ImagePullBackOff`.

### 16.2. Scan, SBOM, provenance và chữ ký

Quy trình tốt thường có:

1. Kiểm tra mã nguồn và dependency trước build.
2. Tạo SBOM và scan image **sau khi push** hoặc trong hệ thống quản trị image theo đúng digest.
3. Xác minh policy về mức độ nghiêm trọng CVE, ngày hết hạn ngoại lệ và package được chấp nhận.
4. Khi sản phẩm/edition hỗ trợ, ký image và buộc xác minh chữ ký/provenance trước deploy.
5. Chặn production nếu artifact không có thông tin nhận dạng hoặc kết quả gate bắt buộc.
6. Lưu bằng chứng cho auditor nhưng không đưa secret hoặc thông tin khách vào artifact.

Lưu ý: **một image được scan PASS ở thời điểm build vẫn có thể xuất hiện CVE mới** sau đó. Promotion gate ở production cần cân nhắc độ mới của kết quả scan và policy ngoại lệ. Scan không thay thế kiểm thử nghiệp vụ.

### 16.3. Bảo vệ GitOps repository

- Branch protection, review và quyền ghi theo môi trường.
- Không cho automation không có gate sửa overlay Production.
- Ghi audit mọi thay đổi digest, config và policy.
- Cấu hình GitOps reconcile sao cho người vận hành hiểu tác động tới thay đổi thủ công.
- Không commit `Secret.data` chứa thông tin thật kể cả đã base64; dùng cơ chế tham chiếu secret có mã hóa/quản trị phù hợp.
- Không in đầy đủ `kubectl describe pod` hay biến môi trường nếu có nguy cơ lộ credential vào log công cộng.

## 17. Chi phí và rủi ro vận hành của quy trình build once

Chi phí không chỉ nằm ở phút chạy CI:

| Thành phần | Nguồn phát sinh chi phí | Hướng tối ưu |
| --- | --- | --- |
| **CI/build** | CPU runner, dependency download, scan | Build release candidate một lần; cache dependency đã kiểm soát |
| **ACR** | Instance/edition, image storage, scan, nhân bản/liên vùng | Retention có kiểm soát, chỉ giữ artifact cần rollback |
| **Network** | Kéo image cross-region/cross-VPC, egress | Registry gần cluster, kiểm tra phân phối image |
| **ACK** | Node, Pod, ALB, storage, tài nguyên staging | Tối ưu replica và thời gian bật môi trường, không hy sinh kiểm thử bắt buộc |
| **SLS/ARMS** | Lưu log, traces, metric và tần suất thu thập | Retention, sampling, lọc dữ liệu nhạy cảm |
| **Manual approval** | Thời gian nhân sự và thời gian chờ phát hành | Gate theo rủi ro, tự động hóa kiểm tra lặp |
| **Sự cố/rollback** | Gián đoạn, phục hồi và data repair | Canary, immutable artifact, release evidence |

**Không xóa tất cả image cũ chỉ để tiết kiệm dung lượng.** Cần giữ ít nhất những digest đang chạy, phiên bản rollback đã duyệt và bản cần phục vụ điều tra/tuân thủ trong khoảng thời gian quy định.

## 18. Bài thực hành: promote một image Spring Boot

**Mục tiêu:** Chứng minh Dev, Staging và Production có thể dùng **cùng OCI image digest** với cấu hình riêng và quy trình phê duyệt rõ ràng.

**Điều kiện:** Có repo Spring Boot nhỏ, runner build được Docker/OCI image, tài khoản ACR và ít nhất môi trường ACK dev/test. Nếu không có production riêng, mô phỏng production bằng namespace/cluster test và chỉ thực hiện thao tác có quyền.

### Phần A — Tạo release candidate

1. Chọn một commit nguồn, ghi full SHA.
2. Chạy `./mvnw -B clean verify` rồi build/push **một image** lên ACR.
3. Lấy digest đã được registry xác minh, lưu record với commit, build ID, môi trường đích và kết quả test.
4. Không chạy thêm lệnh build ứng dụng ở các giai đoạn promote phía sau.
5. Kiểm tra repository private, tag immutability nếu edition hỗ trợ, quyền pull và scan phù hợp.

### Phần B — Promote qua ba overlay

1. Tạo `base` và `overlays/dev|staging|production` trong repository GitOps riêng.
2. Đặt **cùng digest** vào Dev và Staging; dùng ConfigMap/Secret riêng cho DB endpoint, namespace và feature flag.
3. Kiểm tra manifest render bằng Kustomize/Helm trước khi sync.
4. Cho Dev tự đồng bộ nếu phù hợp; Staging yêu cầu review.
5. Chạy API smoke test và một hành trình tạo đơn giả lập trên Staging.
6. Tạo PR production ghi rõ **digest, tests, approver và rollback digest**.
7. Sync Production (hoặc môi trường mô phỏng), kiểm tra `rollout status` và image thực tế.

### Phần C — Thử tình huống lỗi

- **Case 1:** Một người dùng đổi `latest` nhưng không đổi GitOps digest. Giải thích vì sao Production vẫn nên giữ artifact đã pin.
- **Case 2:** Namespace production không pull được image. Kiểm tra repo/region/RAM và image address trước khi mở quyền.
- **Case 3:** Thay `SPRING_DATASOURCE_URL` sai, nhưng image digest không đổi. Chứng minh vấn đề thuộc **runtime config**.
- **Case 4:** App mới yêu cầu cột DB đã xóa ở staging, nhưng prod chưa migration. Mô tả plan mở rộng schema và điều kiện dừng.
- **Case 5:** Image updater tự đổi Production overlay sang bản chưa qua staging. Tìm rule tự cập nhật và khôi phục gate.
- **Case 6:** Production có HTTP 5xx cao sau rollout. Xác định quy trình revert digest và cách tránh GitOps ghi đè rollback.

### Phần D — Bảng minh chứng

| Môi trường | GitOps revision | OCI digest | Kết quả rollout | Test/approval |
| --- | --- | --- | --- | --- |
| Dev | Điền commit | **D** | PASS/FAIL | Unit + smoke |
| Staging | Điền commit | **D** | PASS/FAIL | Integration + E2E |
| Production mô phỏng | Điền commit | **D** | PASS/FAIL | Approval + smoke |

**D** phải là **cùng một digest đầy đủ đã kiểm chứng**, nếu các môi trường tham chiếu cùng registry/manifest. Nếu dùng registry khác vùng và có chuyển đổi manifest, ghi riêng digest đích và bằng chứng liên kết nội dung; không tự nhận hash khác là “đã tương đương”.

**Tiêu chí đạt:** Người học trình bày được chuỗi chứng cứ từ commit đến runtime, không rebuild khi promote, dùng digest được kiểm chứng, phân biệt config/secret với image, có gate và có kế hoạch rollback tương thích với GitOps và database.

## 19. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Build riêng cho Dev, Staging, Prod | Không biết staging đã kiểm tra đúng binary production | Build một release candidate; promote chính artifact |
| Dùng `latest` trên Production | Tag có thể đổi nội dung | Pin digest, record release ID |
| Có tag theo version nhưng registry cho overwrite | Cùng tag biểu diễn artifact khác | Tag immutability và verify digest |
| Ghi DB URL/secret vào Dockerfile/JAR | Phải rebuild và có rủi ro lộ secret | External config, KMS/Secret manager |
| Cùng digest nhưng quên config revision | Khó tái hiện khác biệt staging/prod | Record artifact + config + flags |
| Image updater tự kéo bản mới vào Prod | Bỏ qua gate staging | Giới hạn updater, protected branch và approval |
| Cho cả developers quyền deploy production | Rủi ro thay đổi thiếu kiểm soát | Tách RAM role và quyền sửa GitOps |
| Cho rằng Argo CD Healthy = checkout tốt | Bỏ sót lỗi nghiệp vụ | Synthetic transaction, metric, trace |
| Dùng `kubectl rollout undo` rồi bỏ qua Git | Argo CD có thể sync trở lại version lỗi | Revert desired state trong Git |
| Gỡ cột DB ngay khi rollout | Phiên bản cũ/canary hỏng, rollback không được | Expand–migrate–contract |
| Copy tag sang registry khác mà không verify | Không chứng minh nội dung giống nhau | Verify digest/provenance ở đích |
| Xóa hết image cũ khi dọn registry | Không có bản dùng rollback | Retention theo trạng thái triển khai và chính sách |
| Quyền pull lỗi thì chuyển repo public | Lộ artifact và tăng nguy cơ supply chain | Sửa RAM/registry network đúng phạm vi |
| Chỉ ghi tag trong incident | Không xác định được binary đã chạy | Ghi full digest, GitOps revision và runtime imageID |
| Rebuild để rollback | Có thể không tạo lại byte cũ | Re-deploy artifact cũ đã lưu và được xác minh |

## 20. Câu hỏi tự kiểm tra

1. Tại sao cùng một Git commit chưa đủ để khẳng định có cùng binary ở mọi môi trường?
2. Image `shop-api:v1.0` được tag lại và push lần nữa. Tại sao phải kiểm tra digest dù tag không đổi?
3. Điều gì được giữ nguyên khi promote artifact? Những cấu hình nào vẫn khác giữa Dev và Production?
4. Vì sao chỉ cho Dev tự động chọn tag mới, còn Production phải yêu cầu approval cụ thể?
5. Cách gì giúp chứng minh Production đang chạy đúng image đã qua Staging?
6. `kubectl rollout status` báo thành công nhưng checkout lỗi. Cần kiểm tra thêm những nguồn tín hiệu nào?
7. Khi rollback trong GitOps, vì sao phải sửa desired state trong Git?
8. Bật GitOps auto-sync có làm cơ chế phê duyệt production tự động an toàn hơn không? Phụ thuộc vào đâu?
9. Phân biệt copy image cross-region với rebuild từ code. Trường hợp nào digest có thể thay đổi?
10. Nếu image mới yêu cầu schema RDS khác bản cũ, bạn phải chuẩn bị gì trước khi triển khai?
11. Trong Alibaba Cloud DevOps Flow triển khai ECS, làm sao dùng lại cùng JAR ở nhiều host group?
12. Vì sao scan PASS ở lúc build không nhất thiết bảo đảm image còn an toàn vào ngày promote?
13. Những trường nào bắt buộc có trong release record để truy vết sự cố?
14. Có thể dùng cùng artifact trên cluster khác CPU architecture nếu image chỉ hỗ trợ `linux/amd64` không?
15. Kubernetes Secret lưu base64 đã đủ an toàn để commit toàn bộ secret vào Git chưa?

**Gợi ý:** (1) Dependency, toolchain và base image có thể khác; dùng artifact digest/checksum. (2) Tag có thể mutable. (3) Binary giữ nguyên, runtime config/secret/scale khác. (4) Chặn version chưa qua kiểm thử và gate. (5) Full digest tại registry, GitOps manifest và runtime imageID. (6) Synthetic/API E2E, error rate, logs, traces, DB. (7) Controller reconcile về Git. (8) Phụ thuộc branch protection, PR approval và policy. (9) Copy giữ nguyên manifest thường giữ digest; chuyển đổi manifest có thể đổi. (10) Backward-compatible migration, backup và rollback. (11) Một build artifact + checksum, VM Deploy job theo host group và manual confirmation. (12) Có CVE mới và policy thay đổi. (13) Commit, digest, build, tests, config revision, approvals, result. (14) Không nếu không có platform phù hợp. (15) Không; base64 không phải mã hóa.

## 21. Tài liệu tham khảo chính thức

Các tài liệu dưới đây thuộc **Alibaba Cloud Documentation Center** và hướng dẫn Kubernetes/Argo CD. Nội dung triển khai phải đối chiếu với edition ACR, ACK cluster, region, vai trò RAM và phiên bản sản phẩm đang dùng.

1. [Container Registry — What is ACR?](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry) — registry, digest, scan và các edition.
2. [ACR — Configure immutable image tags](https://www.alibabacloud.com/help/en/acr/user-guide/turn-on-immutable-image-version) — tag immutability và ngoại lệ `latest`.
3. [ACR — Main features of repositories](https://www.alibabacloud.com/help/en/acr/user-guide/main-features-of-a-repository) — quản lý image digest, push/pull và quyền.
4. [ACR — Deploy images to ACK, EDAS and Function Compute](https://www.alibabacloud.com/help/en/acr/getting-started/use-acr-images-to-deploy-applications-in-other-cloud-products) — sử dụng artifact trên các nền tảng runtime.
5. [ACK — Container Registry ACR integration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/container-registry) — khả năng phân phối image và pull.
6. [ACK One GitOps — Overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — Argo CD multi-cluster và Git làm nguồn cấu hình.
7. [ACK One GitOps — Build multi-cluster CD pipeline](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/fast-multi-cluster-cd-with-ack-one-gitops) — mô hình Dev/Staging/Production.
8. [ACK One GitOps — Best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — CI image build, updater, rollout và phân quyền.
9. [ACK One GitOps — Deploy applications](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops) — đồng bộ manifest và rollback với Argo CD.
10. [Alibaba Cloud DevOps Flow — Artifacts](https://www.alibabacloud.com/help/en/yunxiao/user-guide/step-product-artifacts) — artifact pipeline khác cache.
11. [Alibaba Cloud DevOps Flow — Deploy to hosts](https://www.alibabacloud.com/help/en/yunxiao/user-guide/host-deployment-1) — VM Deploy, host group và Manual Confirmation.
12. [Alibaba Cloud DevOps Flow — Download artifacts](https://help.aliyun.com/en/yunxiao/user-guide/download-general-products-warehouse) — dùng lại artifact để triển khai.
13. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image name, tag và digest.
14. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout, trạng thái và rollback.
15. [Argo CD — Declarative setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/) — Application/configuration theo GitOps.
16. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — tách cấu hình runtime khỏi ứng dụng.
17. [Spring Boot — Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) — liveness/readiness với Actuator.

---

**Điểm cần ghi nhớ:** **Build once, promote the same artifact** đảm bảo Dev, Staging và Production cùng nhận một release candidate đã có định danh nội dung rõ ràng. Với Alibaba Cloud, ACR lưu trữ và định danh image, ACK chạy ứng dụng, ACK One GitOps/Argo CD quản lý trạng thái khai báo, còn CI/CD gates kiểm soát khi nào artifact được phép đi tiếp. Mỗi lần phát hành phải chứng minh được **artifact nào đã chạy, cấu hình nào đã dùng, ai phê duyệt, kiểm thử gì đã PASS và quay lại phiên bản nào khi cần**.
