# Build container image, gắn version và đẩy lên ACR

> **Chương:** CI/CD và GitOps  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Phát triển, triển khai và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Bài học sử dụng Java 21/Spring Boot trên Container Service for Kubernetes (ACK), xây image với Docker và đẩy artifact vào Alibaba Cloud Container Registry (ACR).

## 1. Vì sao build và quản lý image là một phần của CI/CD?

Một ứng dụng chạy tốt trên laptop chưa chắc có thể triển khai đáng tin cậy lên ACK. Nếu mỗi môi trường tự build lại mã nguồn, base image hoặc dependency có thể thay đổi dù Git commit vẫn như cũ. Nếu dùng một tag **latest** có thể bị ghi đè, người trực vận hành cũng không thể xác định chính xác phiên bản đang chạy hay cần rollback về đâu.

Chuỗi phát hành nên tạo được bằng chứng liên kết:

**Git commit → kiểm thử → build container → version tag → image digest → ACR → manifest GitOps → ACK → giám sát.**

Các mục tiêu của bài:

1. Phân biệt Dockerfile, container image, registry repository, tag, digest và image architecture.
2. Tạo Dockerfile multi-stage cho ứng dụng Java/Spring Boot, giảm kích thước và không chạy root.
3. Chọn quy tắc version tag có thể truy vết từ Git commit/release.
4. Phân biệt ACR Personal Edition và Enterprise Edition, đặc biệt địa chỉ registry.
5. Đăng nhập, tag, push và xác minh image trên ACR mà không lộ thông tin xác thực.
6. Tích hợp build/push vào CI, quản lý dependency, image scan và SBOM.
7. Đưa digest vào GitOps, deploy trên ACK và rollback đúng artifact.
8. Xử lý các lỗi thường gặp về permission, mạng, tag, CPU architecture và bảo mật.

Trong module **CLOUD_PROVIDERS_ALIBABA**, image là cầu nối giữa mã nguồn của ứng dụng và hạ tầng cloud đã được thiết kế bằng VPC, ACK/ECS, RAM, cơ sở dữ liệu cùng các hệ thống giám sát. ACR là registry, không tự thay thế CI/CD hay GitOps controller.

## 2. Kiến trúc từ source đến production

~~~mermaid
flowchart LR
    G["Git commit / PR review"] --> CI["CI: Maven tests, SAST/SCA"]
    CI --> D["Docker/BuildKit build"]
    D --> S["Scan / SBOM / provenance"]
    S --> ACR["ACR: private image repository"]
    ACR --> HASH["Verify registry digest"]
    HASH --> PR["GitOps PR thay image digest"]
    PR --> ARGO["Argo CD / Flux"]
    ARGO --> ACK["Alibaba Cloud ACK"]
    ACK --> OBS["ARMS + SLS + Prometheus"]
    OBS --> GO["Go / rollback decision"]
~~~

Một release nên tuân theo nguyên tắc **build once, deploy many**: tạo một image đã kiểm thử, sau đó deploy cùng một **digest** sang staging và production. Không rebuild cùng Git commit trên một runner khác chỉ để tạo “bản production”, vì base tag, Maven dependency, build tool và timestamp có thể làm output thay đổi.

Các nhóm trách nhiệm:

| Hoạt động | Công cụ/vai trò | Kết quả |
|---|---|---|
| Source review | Git và CI | Commit được phê duyệt |
| Build/test | Maven, Docker/BuildKit | Executable JAR và image |
| Scan | SAST/SCA/image scanner | Findings gắn artifact |
| Publish | ACR với RAM/registry credential | Image manifest và digest |
| Approval | Release/security owner | Artifact được phép deploy |
| Desired state | GitOps repository | Manifest/Helm values chứa digest |
| Reconciliation | Argo CD, Flux hoặc CD controller | ACK chạy đúng cấu hình |
| Verification | ACK, ARMS, SLS, Managed Service for Prometheus | Readiness, logs, traces, SLO |

## 3. Container image, tag, digest và manifest

### 3.1. Các thành phần

| Thuật ngữ | Ý nghĩa | Lưu ý |
|---|---|---|
| Dockerfile | Công thức build image | Cần version control và code review |
| Image layer | Phần filesystem/metadata được đóng gói | Có thể cache và tái sử dụng |
| Local image ID | Định danh image trong Docker daemon | Không nhất thiết bằng registry digest |
| Namespace | Nhóm repository trên registry | Phân tách team hoặc sản phẩm |
| Repository | Tập image có cùng tên | Chứa nhiều version/tag |
| Tag | Nhãn như 1.4.2 hoặc git-7f3a21d0c482 | Có thể bị gán lại nếu không bị khóa |
| Digest | Hash nội dung manifest, thường sha256 | Tham chiếu bất biến tới manifest |
| OCI image index | Tập manifest theo platform | Dùng cho multi-architecture |
| SBOM | Danh mục thành phần/dependency | Phục vụ đánh giá lỗ hổng |
| Provenance | Bằng chứng nguồn và quy trình build | Hỗ trợ xác minh chuỗi cung ứng |

Ví dụ tên đầy đủ:

~~~text
demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api:1.4.2-g7f3a21d0c482
|____________ registry domain ____________|namespace/repository|_____ tag _____|
~~~

Ví dụ tham chiếu theo digest:

~~~text
demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api@sha256:<real-manifest-digest>
~~~

Chuỗi trong dấu ngoặc nhọn là **placeholder**, không phải digest có thể dùng. Sau push, phải lấy digest thật từ registry/build output.

**Tag không phải bằng chứng bất biến.** Có thể push một image khác vào cùng tag nếu chính sách ACR cho phép. GitOps sẽ khó kiểm soát khi nội dung image thay đổi nhưng manifest trong Git không đổi. Nên lưu tag để con người hiểu bản phát hành, **digest** để máy triển khai đúng artifact.

### 3.2. Digest khi build đa kiến trúc

Một image dành cho **linux/amd64** có thể không chạy trên node ACK **linux/arm64**. Image multi-platform có thể có một OCI index digest trỏ đến nhiều manifest cho từng kiến trúc. Digest của index và digest của từng platform khác nhau.

~~~bash
docker buildx imagetools inspect \
  demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api:1.4.2
~~~

Khi dùng multi-arch, nên lưu digest của image index nếu mục tiêu là hỗ trợ nhiều kiến trúc. Kiểm tra runtime và native libraries trên từng platform thực tế; có multi-arch manifest không tự đảm bảo ứng dụng chạy đúng.

## 4. ACR Personal Edition và Enterprise Edition

### 4.1. Chọn đúng địa chỉ

Alibaba Cloud Container Registry có **Personal Edition** và **Enterprise Edition**. Không nên đoán domain từ region rồi copy thẳng vào pipeline, vì endpoint khác giữa các edition và giữa các thế hệ instance Personal.

| Loại instance | Địa chỉ minh họa | Cách xác nhận |
|---|---|---|
| Enterprise Edition | demo-registry.cn-hangzhou.cr.aliyuncs.com | Trang domain/access control của ACR EE |
| Personal Edition mới | crpi-xxxx.cn-hangzhou.personal.cr.aliyuncs.com | Repository/Access Credentials của instance |
| Personal Edition cũ | registry.cn-hangzhou.aliyuncs.com | Repository/Access Credentials của instance |
| Custom domain EE | Domain được cấp/cấu hình riêng | Xác nhận DNS, TLS và policy |

Các chuỗi trên chỉ là ví dụ tại **China (Hangzhou)**. Mọi lệnh thực hành phải thay bằng **registry domain thật của instance tại region được chọn**.

Với Personal Edition, tài liệu Alibaba Cloud nêu khác biệt endpoint instance mới/cũ và hạn chế của cơ chế **GetAuthorizationToken** trên Personal Edition. Với Enterprise Edition có thể có lựa chọn credential tạm thời/tính năng quản trị phụ thuộc cấu hình. Không giả định cùng một phương án token áp dụng cho mọi instance.

### 4.2. Chuẩn bị repository

Trong ACR console:

1. Chọn tài khoản, region và instance đúng mục tiêu.
2. Tạo namespace, ví dụ **learning**, nếu chưa có.
3. Tạo repository, ví dụ **checkout-api**.
4. Đặt repository là **private** trừ khi được phép công khai.
5. Cấu hình quyền push/pull của RAM user/role hoặc registry principal.
6. Xem network access, Internet/VPC endpoint, allowlist và domain.
7. Xác định retention, vulnerability scanning và image lifecycle theo edition/gói dịch vụ.
8. Lưu URL repository để pipeline sử dụng, không viết URL theo phỏng đoán.

**Registry repository khác Git repository:** Git chứa mã nguồn; ACR chứa image. Một Git commit có thể tạo nhiều image và một image có thể có nhiều tags.

### 4.3. Khi nào dùng Personal, khi nào dùng Enterprise?

| Tiêu chí | Gợi ý |
|---|---|
| Lab cá nhân, bài học nhỏ | Personal có thể đáp ứng Docker push/pull cơ bản |
| Production nhiều team/namespace | Đánh giá Enterprise theo tính năng, quy mô và ngân sách |
| Quản trị network/credential chặt | Kiểm tra tính năng access control trên edition thực tế |
| Scan, lifecycle, phân phối qua region | Xác minh tính năng có được hỗ trợ/bật trong gói được chọn |
| Chi phí | Xem bảng giá instance, lưu trữ, băng thông và quota theo region |

Không coi “Enterprise” là bảo đảm an toàn tự động, hay “Personal” đồng nghĩa public. Cần kiểm tra cài đặt thực tế, quyền và các điều kiện sử dụng.

## 5. Điều kiện chuẩn bị cho project Java/Spring Boot

Giả sử project có:

~~~text
checkout-api/
  pom.xml
  src/
    main/
      java/
      resources/
    test/
      java/
  Dockerfile
  .dockerignore
~~~

Yêu cầu:

- Java 21, Spring Boot 3.x và Maven với executable JAR được cấu hình.
- Docker Engine hoặc Buildx/BuildKit.
- ACR instance và repository có quyền ghi.
- Build runner có đường mạng tới registry.
- Source revision đã được review.
- ACK cluster/namespace để thử pull và rollout nếu làm phần GitOps.

Với multi-module Maven hoặc Gradle, Dockerfile mẫu cần điều chỉnh, vì chỉ copy **pom.xml** và **src** là chưa đủ cho mọi repository.

### 5.1. Test trước khi đóng gói

~~~bash
mvn -B -ntp clean verify
~~~

Lệnh **verify** chạy các kiểm tra được dự án cấu hình; nó không tự động thay thế SAST, SCA, container image scan hay test phân quyền nghiệp vụ.

Nếu dùng **spring-boot-maven-plugin**, build cần tạo executable JAR. Hãy xác nhận file JAR thật trước khi viết Dockerfile, nhất là khi Maven có thể sinh nhiều artifact JAR.

### 5.2. Pipeline tách vai trò

CI build/push chỉ cần quyền repository được chỉ định. ACK pull chỉ cần quyền **read/pull**. GitOps automation chỉ cần quyền sửa config repository hoặc tạo PR. Tránh cấp quyền quản trị toàn bộ Alibaba Cloud cho một credential dùng chung.

## 6. Dockerfile multi-stage cho Spring Boot

Ví dụ sau giả định project Maven đơn module sinh **một** executable JAR trong target.

~~~dockerfile
# Stage build: Maven + JDK
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml ./
RUN mvn -B -ntp dependency:go-offline

COPY src ./src
RUN mvn -B -ntp -DskipTests package

# Stage runtime: chỉ JRE và ứng dụng
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --from=build --chown=10001:10001 \
    /workspace/target/*.jar /app/app.jar

USER 10001:10001
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75.0 -XX:+ExitOnOutOfMemoryError"

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Giải thích:

- Stage **build** có Maven/JDK và mã nguồn để tạo JAR.
- Stage **runtime** chỉ dùng JRE và JAR, không đóng gói toàn bộ toolchain Maven.
- **USER 10001:10001** chạy ứng dụng không dùng root.
- **EXPOSE 8080** chỉ là metadata, không tự mở Internet.
- **JAVA_TOOL_OPTIONS** giới hạn tương đối mức heap theo bộ nhớ container; cần benchmark/điều chỉnh JVM thực tế.
- **-DskipTests** dùng vì tests đã chạy ở CI trước đó. Nếu build Docker độc lập, phải chạy test trong stage hoặc bỏ tùy chọn để không bỏ qua xác minh.
- **COPY target/*.jar** chỉ đúng khi có duy nhất một file JAR hợp lệ. Nếu multi-module, có JAR phụ, hoặc nhiều artifact, cần cố định tên JAR ở Maven hoặc chọn artifact cụ thể.
- Base tags ở đây phục vụ giảng dạy; production nên **pin base image theo digest được kiểm tra**, quản lý cập nhật định kỳ và quét CVE.

### 6.1. Vì sao multi-stage an toàn hơn?

~~~mermaid
flowchart LR
  SRC["pom.xml + Java source"] --> BUILDER["Maven/JDK build stage"]
  BUILDER --> JAR["Executable JAR"]
  JAR --> RUNTIME["Runtime JRE, user không phải root"]
  RUNTIME --> IMAGE["checkout-api OCI image"]
~~~

Giảm bề mặt tấn công vì không cần Maven, compiler hay source code trong image runtime. Tuy vậy base image/JRE vẫn chứa thư viện OS và có thể có CVE, cần scan và cập nhật.

### 6.2. .dockerignore

~~~text
.git
.github
.idea
.vscode
target
*.log
.env
.env.*
*.pem
*.key
**/secrets/**
~~~

Mục tiêu là không gửi Git history, keys và file thừa vào Docker build context. Không dùng pattern quá rộng làm build thiếu file thật. Với Dockerfile đã dùng COPY cụ thể, vẫn cần kiểm soát các stage hoặc thay đổi Dockerfile về sau.

**Nếu secret từng bị commit**, .dockerignore không sửa được tình trạng đã lộ: phải thu hồi/rotate secret và rà lại các bản image, artifact hoặc logs đã sinh.

### 6.3. Tận dụng cache đúng cách

Trong Dockerfile, copy pom.xml trước src giúp cache Maven dependencies khi source thay đổi nhưng dependency chưa đổi. Với BuildKit có thể dùng cache mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp dependency:go-offline
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp -DskipTests package
~~~

Đây là **đoạn thay thế riêng cho stage build**. Muốn dùng phải bật BuildKit phù hợp và không ghép hai stage build trùng tên. Cache giảm thời gian build nhưng không thay thế quản lý dependencies và nguồn tin cậy.

## 7. Build và chạy image cục bộ

### 7.1. Build

~~~bash
docker build --progress=plain -t checkout-api:build .
~~~

Kiểm tra:

~~~bash
docker images checkout-api
docker image inspect checkout-api:build
~~~

### 7.2. Chạy trên loopback

~~~bash
docker run --rm --name checkout-local \
  -p 127.0.0.1:8080:8080 \
  checkout-api:build
~~~

Nếu ứng dụng có Spring Boot Actuator và health endpoint:

~~~bash
curl -f http://127.0.0.1:8080/actuator/health
~~~

Nếu không có Actuator, sử dụng API smoke test khác do dự án định nghĩa. Chỉ bind **127.0.0.1** trong bài lab để tránh vô tình mở cổng local ra mạng bên ngoài.

### 7.3. Kiểm tra user không phải root

~~~bash
docker image inspect checkout-api:build --format '{{.Config.User}}'
~~~

Kỳ vọng image có user **10001:10001**. Điều này không tự bảo đảm toàn bộ Kubernetes Pod an toàn; khi deploy cần thêm securityContext, resource limits, NetworkPolicy và chính sách quyền truy cập.

## 8. Gắn version từ Git commit và release

### 8.1. Quy tắc đặt tag

Một chính sách đề xuất:

~~~text
Git commit: 7f3a21d0c482
Release: 1.4.2

Image tag: 1.4.2-g7f3a21d0c482
Secondary tag: git-7f3a21d0c482
Dành cho dev, nếu thực sự cần: dev-20261129-7f3a21d0c482
~~~

Mỗi build release nên có tag duy nhất và không ghi đè tag đã phát hành. Sử dụng Git SHA đủ dài để hạn chế trùng và kiểm tra tag theo cú pháp hợp lệ của registry.

| Địa chỉ image | Đặc điểm | Khuyến nghị |
|---|---|---|
| checkout-api:latest | Tag mutable, thiếu ý nghĩa | Không làm nguồn production |
| checkout-api:develop | Có thể ghi đè liên tục | Chỉ dev/test theo chính sách |
| checkout-api:1.4.2 | Dễ đọc theo release | Nên ngăn ghi đè |
| checkout-api:1.4.2-g7f3a21d0c482 | Biết version và commit | Tốt cho truy vết |
| checkout-api@sha256:... | Chỉ manifest xác định | Ưu tiên trong GitOps/prod |

### 8.2. Nhiều tag, cùng image

~~~bash
docker build -t checkout-api:build .

docker tag checkout-api:build checkout-api:1.4.2
docker tag checkout-api:build checkout-api:git-7f3a21d0c482

docker image inspect checkout-api:1.4.2 --format '{{.Id}}'
docker image inspect checkout-api:git-7f3a21d0c482 --format '{{.Id}}'
~~~

Hai tag có thể trỏ cùng một local image ID. Khi push nhiều tags, hãy kiểm tra digest remote. Với multi-arch image, index digest cần được lưu riêng.

### 8.3. Tag có commit chưa phải bằng chứng nguồn gốc

Bất kỳ actor có quyền push cũng có thể đặt một tag trông giống commit SHA. Để tăng tin cậy cần:

- Protected branch/tag và code review.
- CI builder được quản lý, không chạy untrusted pull request với credentials production.
- Ghi OCI labels về source/revision/build ID.
- Scan output và SBOM gắn với digest.
- Image signing/provenance khi chính sách yêu cầu.

**Build once, deploy many:** staging và production lấy cùng digest đã kiểm thử. Đừng rebuild cùng commit ở production vì output có thể khác.

## 9. Docker login vào ACR an toàn

### 9.1. Đăng nhập Enterprise Edition

Ví dụ với instance Enterprise:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
docker login "$REGISTRY"
~~~

Nhập username/password khi được Docker yêu cầu. **Registry password không phải mật khẩu Alibaba Cloud console**. Thông tin và cách cấp credential cần lấy từ **Access Credentials** của ACR instance thực tế.

### 9.2. Trong CI: dùng password-stdin

Khi runner được nạp ACR_USERNAME và ACR_PASSWORD từ secret store:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"

printf '%s' "$ACR_PASSWORD" \
  | docker login "$REGISTRY" \
      --username "$ACR_USERNAME" \
      --password-stdin
~~~

Không echo password hoặc bật shell tracing **set -x**. Bảo vệ credential store của runner và logout/xóa credential sau job. Ưu tiên credential có thời hạn ngắn khi edition và cơ chế tích hợp hỗ trợ.

### 9.3. Quyền mạng và RAM

Đăng nhập thất bại không nhất thiết do password:

- Sai edition, instance, domain hoặc region.
- DNS, firewall, Internet whitelist hoặc VPC routing.
- Registry endpoint không cho phép kết nối từ runner.
- Tài khoản thiếu repository permission.
- Sai registry password/username hoặc credential hết hạn.
- TLS/proxy/CA configuration chưa đúng.

Không bật public Internet không giới hạn hoặc gán AdministratorAccess chỉ để bỏ qua lỗi permission. Kiểm tra access path và quyền cụ thể.

## 10. Docker tag, push và xác minh ACR

### 10.1. Lệnh hoàn chỉnh trên ACR Enterprise

Các lệnh dùng registry mẫu và giả định namespace **learning**, repository **checkout-api** đã tạo:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
REPOSITORY="$REGISTRY/learning/checkout-api"
TAG="1.4.2-g7f3a21d0c482"
IMAGE_REF="$REPOSITORY:$TAG"

docker build -t checkout-api:build .

docker login "$REGISTRY"
docker tag checkout-api:build "$IMAGE_REF"
docker push "$IMAGE_REF"

docker buildx imagetools inspect "$IMAGE_REF"
~~~

Thay REGISTRY, repository và tag bằng giá trị thật. Docker push sẽ gửi các layers cần thiết và manifest lên ACR. Trong ACR console, chọn repository rồi xem phần **Image Versions** để kiểm tra tag xuất hiện.

### 10.2. Lấy digest thật

Thông tin push/inspect sẽ cho digest của manifest hoặc index. **Không tự tạo chuỗi sha256 giả rồi dùng deploy.** Một hệ thống CI nên lấy output digest theo phương pháp có cấu trúc của builder/registry API và lưu vào release record.

Thử pull lại:

~~~bash
docker pull "$IMAGE_REF"
docker images
docker image inspect "$IMAGE_REF"
~~~

Việc build runner pull thành công không đồng nghĩa ACK có thể pull: node cluster có thể dùng một network path và identity khác.

### 10.3. Triển khai theo digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: "demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api@sha256:<real-digest>"
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
~~~

**<real-digest> là placeholder, phải thay bằng registry digest thật.** Deployment mẫu chưa có readiness/liveness probes, resources, Secret, volume và network controls cần thiết cho production.

### 10.4. Vì sao tag không nên bị ghi đè?

Nếu tag 1.4.2-g7f3a21d0c482 bị ghi đè bằng image mới, rollback hoặc tái lập release không còn rõ ràng. Với registry cho phép immutable tags, bật policy thích hợp; nếu không, áp quy trình CI từ chối push khi tag đã tồn tại và kiểm soát quyền push. Nhưng ngay cả tag bất biến cũng cần **retention policy** để không xóa image đang chạy hoặc dự kiến rollback.

## 11. Multi-architecture: AMD64 và ARM64

Với node ACK hỗn hợp, sử dụng Docker Buildx multi-platform:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
IMAGE_REF="$REGISTRY/learning/checkout-api:1.4.2-g7f3a21d0c482"

docker buildx ls
docker buildx inspect --bootstrap

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t "$IMAGE_REF" \
  --push \
  .

docker buildx imagetools inspect "$IMAGE_REF"
~~~

Chỉ dùng khi builder và base image hỗ trợ các platform đó. Một số dependency native/JNI hoặc image layer không tương thích ARM64, nên cần smoke test trên từng platform dự kiến.

Với **--push**, builder có thể gửi multi-arch index trực tiếp lên registry mà không load toàn bộ vào Docker daemon local. Vì vậy không dùng **docker images** làm tiêu chí duy nhất để xác minh multi-arch publish.

## 12. CI pipeline mẫu cho build–version–push

### 12.1. Các stage được khuyến nghị

~~~mermaid
flowchart LR
    C["Checkout pinned commit"] --> T["Maven verify"]
    T --> SC["SAST, SCA, secret scan"]
    SC --> B["Build container"]
    B --> IM["Image scan + SBOM"]
    IM --> P["ACR push"]
    P --> DG["Verify digest"]
    DG --> PR["PR GitOps"]
    PR --> R["ACK rollout + SLO check"]
~~~

CI nên lưu kết quả test, build ID, commit SHA, image tag, image digest và scan report. Nếu scan diễn ra sau push, sử dụng cơ chế quarantine/release approval trước khi cho production dùng image đó.

### 12.2. Script Bash minh họa

~~~bash
#!/usr/bin/env bash
set -euo pipefail

test -n "$ACR_USERNAME"
test -n "$ACR_PASSWORD"
test -n "$RELEASE_VERSION"

REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
REPOSITORY="$REGISTRY/learning/checkout-api"

SHORT_SHA="$(git rev-parse --short=12 HEAD)"
TAG="$RELEASE_VERSION-g$SHORT_SHA"
IMAGE_REF="$REPOSITORY:$TAG"

mvn -B -ntp clean verify
docker build -t "$IMAGE_REF" .

printf '%s' "$ACR_PASSWORD" \
  | docker login "$REGISTRY" \
      --username "$ACR_USERNAME" --password-stdin

docker push "$IMAGE_REF"
docker buildx imagetools inspect "$IMAGE_REF"
docker logout "$REGISTRY"

printf 'Published: %s\n' "$IMAGE_REF"
~~~

Giả định **ACR_USERNAME**, **ACR_PASSWORD** và **RELEASE_VERSION** được inject an toàn bởi CI. Đây là script mẫu, chưa có mã xử lý tất cả nhánh lỗi hoặc scan và chưa ghi digest thành artifact machine-readable.

Trong production cần bổ sung:

1. Protected release branch/tag và kiểm tra format của RELEASE_VERSION.
2. Ngăn ghi đè tag đã phát hành.
3. Maven artifact/test result gắn với đúng Git SHA.
4. Quét dependency, image, secret; đánh giá findings trước deploy.
5. Lưu digest từ builder/registry API vào release artifact bất biến.
6. Kiểm tra base digest, image architecture và provenance.
7. Giới hạn quyền của CI; không cung cấp credential production cho untrusted PR.
8. Tạo pull request cập nhật GitOps theo digest, thay vì tự sửa live Deployment.

### 12.3. GitHub Actions, GitLab CI, Jenkins và Alibaba Cloud build service

Các công cụ orchestration khác nhau nhưng cùng nguyên tắc:

| Stage | Chính sách |
|---|---|
| Source checkout | Revision được bảo vệ |
| Test | Fail fast nếu unit/integration test hỏng |
| Credentials | Secret store; quyền push tối thiểu |
| Build | Base/JDK version được kiểm soát |
| Publish | ACR repo/namespace đúng môi trường |
| Metadata | Commit, build ID, tag, digest, SBOM |
| Approval | Quét bảo mật và reviewer |
| GitOps | PR/merge đổi digest |
| Deploy | Controller reconciles desired state |
| Verify | ACK readiness và SLI/SLO |
| Rollback | Revert digest, không rebuild |

ACR Enterprise cũng có khả năng **build image từ source repository** tùy tính năng được hỗ trợ; dù build trên ACR hay runner bên ngoài, vẫn phải có traceability và security gates tương ứng.

## 13. GitOps: từ image digest đến ACK

### 13.1. Vì sao phải thay manifest Git?

GitOps dựa trên Git làm nguồn chân lý cho cấu hình được mong muốn. CI không nên âm thầm chạy lệnh cập nhật Deployment production và bỏ qua Git. Thay vào đó CI tạo PR để thay image reference từ digest A sang digest B.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI Runner
    participant R as ACR
    participant Git as GitOps Repo
    participant CD as Argo CD / Flux
    participant K as ACK Cluster
    Dev->>CI: Merge approved commit
    CI->>CI: Test, build, scan
    CI->>R: Push tag and image
    R-->>CI: Manifest digest B
    CI->>Git: Create PR with digest B
    Git-->>CI: Approved / merged
    CD->>Git: Reconcile desired state
    CD->>K: Update Deployment
    K->>R: Pull image by digest B
    K-->>CD: Rollout/readiness result
~~~

### 13.2. Helm values

~~~yaml
image:
  repository: demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api
  digest: "sha256:<real-digest>"
  pullPolicy: IfNotPresent
~~~

Helm chart phải thật sự hỗ trợ trường **digest** và render thành **repository@sha256:...**; không phải mọi chart có cấu trúc này. Kiểm tra manifest đã render trước khi merge.

### 13.3. Rollback

Nếu release gây tăng 5xx hoặc lỗi nghiệp vụ:

1. Xác định digest của bản đã ổn định trước đó.
2. Revert GitOps commit hoặc tạo PR thay image về digest cũ.
3. Để Argo CD/Flux đồng bộ theo quy trình.
4. Kiểm tra ACK Pods, readiness, logs, traces, error rate và SLO.
5. Ghi incident, nguyên nhân và quyết định cuối.

**Rollback image không tự rollback schema hoặc dữ liệu RDS.** Cần chiến lược migration tương thích, backup và dữ liệu rollback riêng.

## 14. ACK pull image private từ ACR

Push được lên ACR chưa có nghĩa ACK kéo được image. Kiểm tra:

- Registry domain/DNS có thể truy cập từ node/cluster.
- Repository private có pull permission phù hợp.
- Identity cho Pod/node hoặc imagePullSecret hoạt động đúng.
- VPC endpoint/Internet route/whitelist tương ứng với edition và region.
- Image digest còn tồn tại và chưa bị retention xóa.
- Architecture tương thích node, entrypoint và app config đúng.

### 14.1. ImagePullSecret

Khi cluster không có ACR pull integration phù hợp, có thể dùng Kubernetes imagePullSecret. Ví dụ minh họa:

~~~yaml
spec:
  imagePullSecrets:
    - name: acr-pull
  containers:
    - name: checkout-api
      image: "demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api@sha256:<real-digest>"
~~~

Trong production, provision Secret qua phương án được tổ chức phê duyệt, giới hạn quyền đọc, rotation và tránh commit plaintext/base64 secret vào Git. **Base64 của Kubernetes Secret không phải mã hóa an toàn.**

### 14.2. Xem nguyên nhân lỗi pull

~~~bash
kubectl -n checkout get deployment checkout-api
kubectl -n checkout get pods -o wide
kubectl -n checkout get events --sort-by=.lastTimestamp
kubectl -n checkout describe pod <pod-name>
~~~

Các lệnh mang tính chẩn đoán cho cluster có quyền; dữ liệu in ra cần được redacted trước khi chia sẻ. **ImagePullBackOff**, **ErrImagePull** có thể do authorization, DNS, TLS, registry network, sai digest hoặc retention.

## 15. Bảo mật chuỗi cung ứng container

| Mắt xích | Nguy cơ | Biện pháp |
|---|---|---|
| Git | Commit không review, source nhúng secrets | Branch protection, review, secret scan |
| Maven dependencies | Package dễ tổn thương hoặc không tin cậy | SCA, quản lý BOM, pin version |
| Base image | OS/JRE có CVE, tag mutable | Image scan, pin base digest, patch cadence |
| CI runner | Lộ AccessKey/registry password | Isolated runner, least privilege, secret store |
| Dockerfile | Root runtime, secret bị lưu vào layer | Multi-stage, USER non-root, BuildKit secrets |
| ACR | Repo public nhầm, tag bị ghi đè | Private repositories, permission, immutable policy |
| ACK | Pull nhầm image hoặc chưa scan | Pin digest, policy, admission control nếu dùng |
| Runtime | Container quyền quá rộng | SecurityContext, RBAC, NetworkPolicy, logs/metrics |

### 15.1. Không đưa secret qua Docker ARG

Ví dụ cần tránh:

~~~dockerfile
ARG PRIVATE_REPO_PASSWORD
RUN some-command --password="$PRIVATE_REPO_PASSWORD"
~~~

ARG hoặc lệnh RUN có thể làm lộ giá trị trong build history/metadata/logs. Nếu Maven cần credential private repository, dùng BuildKit secret mount với cơ chế cấp bí mật an toàn:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=maven_settings,target=/root/.m2/settings.xml \
    mvn -B -ntp -DskipTests package
~~~

Đây chỉ là **đoạn RUN minh họa**, cần cấu hình BuildKit/secret provider thích hợp. Không COPY settings.xml chứa password vào image hoặc Git.

### 15.2. SBOM và image scan

- SCA cho Maven dependencies và lỗ hổng transitive.
- Container scan cho OS/JRE/packages của image.
- Secret scanning cho repository và build artifacts.
- SBOM liệt kê packages để hỗ trợ triage.
- Scan report phải gắn với **digest thực tế** đã publish.
- Findings được đánh giá theo mức độ khai thác, phạm vi và chính sách release.

Một scanner không tìm thấy lỗi không chứng minh API Java không có lỗ hổng BOLA/IDOR hoặc logic nghiệp vụ. Cần kiểm thử ứng dụng riêng.

### 15.3. Signature và provenance

Digest giúp nhận diện nội dung, **không tự chứng minh ai build**. Đối với hệ thống nhạy cảm, có thể thêm ký image/attestation, provenance từ CI được bảo vệ và admission policy trên ACK. Kiểm soát khóa ký và quyền phê duyệt riêng với quyền push image khi rủi ro yêu cầu.

## 16. Tối ưu kích thước, cache và chi phí

Một image Java lớn khiến pull chậm, rollout lâu và tăng băng thông. Những cách cải thiện:

- Multi-stage chỉ copy artifact runtime.
- Dùng JRE phù hợp thay vì full build toolchain.
- Giữ Docker context nhỏ với .dockerignore.
- Xây Maven cache/BuildKit cache nhưng cô lập credentials.
- Cân nhắc Spring Boot layered JAR hoặc buildpacks khi có lợi.
- Tránh base image cũ không còn được vá để đổi lấy vài MB.
- Chọn image architecture đúng, tránh kéo image không dùng được.
- Giữ các CA certificates/native libraries thực sự cần.

Nguồn chi phí: ACR instance, lưu trữ nhiều tags/images, build runners, image scan, cross-region egress, băng thông và I/O của ACK nodes. Cấu hình retention để dọn image không còn cần, nhưng **không xóa các digests đang chạy hoặc cần rollback**.

## 17. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| docker login unauthorized | Sai username hoặc registry password | Kiểm tra Access Credentials |
| docker push denied | Thiếu quyền push/repo không tồn tại | Kiểm tra namespace/repository permission |
| no basic auth credentials | Chưa login đúng domain | Đăng nhập đúng ACR endpoint |
| x509 certificate error | DNS/TLS/CA hoặc proxy sai | Xác minh chuỗi TLS, không tắt verification |
| Push timeout | Runner không tới registry/whitelist | Kiểm tra Internet/VPC route và firewall |
| manifest unknown | Tag/digest không tồn tại hoặc đã bị xóa | Xem Image Versions và retention |
| ImagePullBackOff | ACK thiếu pull credentials hoặc network | Xem Pod events, imagePullSecrets và domain |
| exec format error | Image CPU architecture sai | Xem buildx platforms và node |
| CrashLoopBackOff | Java config/DB/runtime permission | Xem logs, readiness, resource limits |
| Java version mismatch | Runtime JRE cũ hơn compile target | Dùng JRE phù hợp bytecode |
| Tag đã đổi nhưng Pod không đổi | Mutable tag/GitOps không đổi | Dùng digest và cập nhật manifest Git |
| Image scan PASS nhưng digest deploy khác | Scan sai artifact | Gắn scan report theo digest |
| Rollback vẫn hỏng | Database migration không tương thích | Kế hoạch data/schema rollback riêng |

Không sửa các lỗi auth bằng cách bật anonymous pull trên repository private hoặc cấp AdministratorAccess. Cần tìm nguyên nhân theo thứ tự **endpoint → network → auth → authorization → manifest → platform → runtime**.

## 18. Bài thực hành end-to-end

**Tình huống:** một Spring Boot checkout-api chuẩn bị triển khai lab lên ACK. Dùng ACR instance có quyền, không tác động production.

### Bước 1 — Xác định source

Ghi Git commit SHA, phiên bản Java/Maven, tên image, region, ACR namespace, repository và owner.

### Bước 2 — Chạy test

~~~bash
mvn -B -ntp clean verify
~~~

### Bước 3 — Build và smoke test

~~~bash
docker build -t checkout-api:build .
docker run --rm -p 127.0.0.1:8080:8080 checkout-api:build
~~~

Xác minh ứng dụng chạy được, không chạy root và không có secret trong image.

### Bước 4 — Chọn version tag

Ví dụ release 1.4.2 và Git SHA 7f3a21d0c482 cho tag **1.4.2-g7f3a21d0c482**. Ghi quy tắc không tái sử dụng tag.

### Bước 5 — Chuẩn bị ACR

Tạo repository **private** đúng region và lấy registry domain/Access Credentials từ console. Kiểm tra quyền push theo principal của lab.

### Bước 6 — Push

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
IMAGE_REF="$REGISTRY/learning/checkout-api:1.4.2-g7f3a21d0c482"

docker login "$REGISTRY"
docker tag checkout-api:build "$IMAGE_REF"
docker push "$IMAGE_REF"
docker buildx imagetools inspect "$IMAGE_REF"
~~~

Thay placeholder bằng thông tin thật, lưu digest và xác nhận tag có trong trang Image Versions.

### Bước 7 — Pull và kiểm tra platform

Pull image bằng identity có quyền, kiểm tra amd64/arm64. Nếu dùng ACK, xác minh Pod có thể pull từ ACR private và hoạt động đúng sau rollout.

### Bước 8 — GitOps pull request

Cập nhật manifest/Helm values lab từ digest cũ sang digest mới; ghi commit, scan result, owner và kế hoạch rollback trong PR.

### Bước 9 — Theo dõi release

Quan sát Pod readiness, logs, traces, HTTP error rate và SLI nghiệp vụ trên ACK/ARMS/SLS/Prometheus. Đừng kết luận release thành công chỉ vì Deployment Available.

### Bước 10 — Rollback

Trong lab, revert image digest trong GitOps repository về bản trước đã được kiểm chứng. Giải thích vì sao DB migrations phải có chiến lược riêng.

**Nghiệm thu:** Maven verify PASS; image build/run PASS; tag có Git SHA; repository private và push thành công; digest thật được lưu; pull/CPU platform đúng; GitOps PR theo digest; không lộ credential; có kiểm tra bảo mật và phương án rollback.

## 19. Câu hỏi tự kiểm tra

1. Container image khác với container đang chạy ở điểm nào?
2. Vì sao nên dùng multi-stage Dockerfile cho Java/Spring Boot?
3. Lệnh EXPOSE có tự tạo public Internet listener không?
4. Tag 1.4.2 có phải luôn bất biến không? Digest giúp gì?
5. Build lại cùng commit có chắc chắn tạo cùng digest không?
6. Vì sao không thể tự đoán registry domain cho mọi ACR Personal Edition?
7. Registry password khác gì Alibaba Cloud console password?
8. Quyền push của CI và quyền pull của ACK cần tách biệt ra sao?
9. Vì sao Docker ARG không nên mang API Key hoặc mật khẩu?
10. Tag chứa Git SHA có chứng minh đầy đủ provenance không?
11. Kiểm tra image hỗ trợ ARM64 và AMD64 như thế nào?
12. Vì sao push thành công không đảm bảo ACK có thể pull?
13. Nếu GitOps dùng tag mutable, những tình huống lệch trạng thái nào có thể xảy ra?
14. Vì sao không commit imagePullSecret chứa credential vào Git?
15. Scan report cần gắn với tag hay digest?
16. Retention xóa manifest đang dùng sẽ ảnh hưởng rollout/rollback ra sao?
17. Image rollback có tự đưa RDS schema về phiên bản trước không?
18. Khi docker login trả x509 error, vì sao không nên tắt TLS verification?
19. Digest và image signature bảo vệ hai khía cạnh nào khác nhau?
20. Những metric nào chứng minh người dùng không bị ảnh hưởng sau release?

## 20. Tổng kết

~~~mermaid
flowchart TD
    A["Review Git commit"] --> B["Maven tests"]
    B --> C["Multi-stage image build"]
    C --> D["Version tag + metadata"]
    D --> E["Private ACR push"]
    E --> F["Verify digest, architecture, scan"]
    F --> G["GitOps PR theo digest"]
    G --> H["ACK pull và rollout"]
    H --> I["Business health / SLO verification"]
    I --> J["Release evidence và rollback target"]
~~~

Năm nguyên tắc cốt lõi: **build từ source đáng tin, gắn version có thể truy vết, publish với quyền tối thiểu, deploy bằng digest đã xác minh, và dùng GitOps cùng observability để điều hành rollout/rollback.**

## Tài liệu tham khảo

- [Alibaba Cloud ACR — Enterprise Edition push/pull](https://www.alibabacloud.com/help/en/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images): quy trình repository, login, tag, push và pull.
- [Alibaba Cloud ACR — Personal Edition push/pull](https://www.alibabacloud.com/help/en/acr/user-guide/use-a-container-registry-personal-edition-instance-to-push-and-pull-images): khác biệt endpoint instance cũ/mới.
- [Alibaba Cloud ACR — Basic Docker operations](https://www.alibabacloud.com/help/en/acr/getting-started/basic-operations-on-docker): Docker login, push và pull.
- [Alibaba Cloud ACR — Access credentials](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-credentials): registry password và phương án authentication.
- [Alibaba Cloud ACR — Build images with Enterprise Edition](https://www.alibabacloud.com/help/en/acr/user-guide/build-images-on-container-registry-enterprise-edition-instances): build theo source repository.
- [Alibaba Cloud ACR — Login/push/pull troubleshooting](https://www.alibabacloud.com/help/en/acr/support/faq-about-errors-of-docker-login-docker-push-and-docker-pull): lỗi thường gặp.
- [Alibaba Cloud ACR — Terms and concepts](https://www.alibabacloud.com/help/en/acr/product-overview/terms): repository, tag, registry address.
- [Alibaba Cloud ACK](https://www.alibabacloud.com/help/en/ack/): triển khai và vận hành Kubernetes trên Alibaba Cloud.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách builder và runtime.
- [Docker — Multi-platform images](https://docs.docker.com/build/building/multi-platform/): buildx và manifest đa kiến trúc.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, descriptor và index.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): imagePullPolicy và image digests.
- [Spring Boot — Container Images](https://docs.spring.io/spring-boot/reference/packaging/container-images/index.html): đóng gói ứng dụng Spring Boot.
