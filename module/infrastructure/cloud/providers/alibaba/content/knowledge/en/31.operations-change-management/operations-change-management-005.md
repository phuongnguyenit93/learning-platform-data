# Quản lý vòng đời phiên bản, image và cấu hình triển khai

> **Chương:** Vận hành và quản lý thay đổi  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Phạm vi:** Quản lý các bản phát hành và cấu hình ứng dụng chạy trên Alibaba Cloud với ECS, VPC, ACR, ACK, RDS, OSS, serverless, RAM, giám sát và kiểm soát chi phí.

## 1. Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt **phiên bản mã nguồn, artifact, container image, ECS image, manifest triển khai, cấu hình runtime và schema database**.
2. Thiết kế một **release record** có thể truy vết từ commit đến image digest, môi trường triển khai, cấu hình, người phê duyệt và kết quả vận hành.
3. Tổ chức **vòng đời tạo → kiểm thử → phát hành → vận hành → vá lỗi → ngừng hỗ trợ → lưu trữ/xóa** cho container image và ECS custom image.
4. Sử dụng đúng vai trò của **Alibaba Cloud Container Registry (ACR)**, **Elastic Compute Service (ECS)**, **CloudOps Orchestration Service (OOS)** và **ACK One GitOps** khi quản lý phiên bản.
5. Quản lý sự khác biệt cấu hình giữa dev, staging và production thông qua nguồn kiểm soát phiên bản và dịch vụ bí mật phù hợp.
6. Áp dụng nguyên tắc **bất biến của artifact**, kiểm tra bản đang chạy, chặn ghi đè tag, giữ bản rollback và kiểm soát chính sách dọn dẹp.
7. Lập kế hoạch triển khai, rollback, nâng cấp dependency/schema và xử lý một sự cố do sai phiên bản hoặc cấu hình.
8. Xây dựng bài thực hành quản lý release mà không cần gây thay đổi rủi ro cho production.

**Bối cảnh xuyên suốt:** Một cửa hàng điện tử có `shop-api` viết bằng Spring Boot, dùng ACR để chứa container image, ACK chạy backend, ALB tiếp nhận HTTP, RDS giữ đơn hàng và OSS lưu ảnh sản phẩm. Một phần batch chạy trên ECS. Ứng dụng được cập nhật định kỳ để sửa lỗi, nâng JDK, cập nhật base image và thay đổi cấu hình. Vận hành cần trả lời: **Phiên bản nào đang chạy, khác gì bản cũ, ai duyệt, có thể khôi phục an toàn không, và khi nào được xóa image?**

## 2. Những thành phần có “phiên bản” nhưng không giống nhau

Một bản phát hành thường gồm nhiều thành phần được quản lý độc lập.

| Thành phần | Định danh nên ghi | Thay đổi khi nào | Vị trí quản lý minh họa |
| --- | --- | --- | --- |
| Source code | Git commit SHA | Sửa code, dependency, build script | Git repository |
| Bản phát hành ứng dụng | Release ID/semver + commit | Phát hành chức năng hoặc vá lỗi | Release record/CI |
| JAR/ZIP artifact | SHA-256 của byte tệp | Build tạo artifact mới | Artifact repository |
| OCI container image | Registry/repository + **manifest digest** | Base image, code hoặc layer thay đổi | Alibaba Cloud ACR |
| ECS custom image | **Image ID**, region, source image/snapshot | Thay OS, middleware, patch hoặc cấu hình image | ECS Images / Image Builder / OOS |
| Deployment manifest | Git revision + rendered manifests | Thay image, replica, probe, affinity, resource limits | GitOps/Helm/Kustomize |
| Runtime configuration | Config revision, key values và secret reference | Đổi endpoint, timeout, feature flag | Git, ConfigMap, parameter/secret store |
| Database schema | Migration/version ID | DDL hoặc dữ liệu chuyển đổi | Migration history của Flyway/Liquibase |
| Hạ tầng | Terraform commit và state version/plan | VPC, ALB, ECS size, RDS class thay | IaC/terraform backend |
| Service operations | Thời điểm thay đổi, change ticket, audit ID | Deploy/rollback/scale/config change | Change log/ActionTrail |

**Không có một con số “v1.9” đại diện hoàn chỉnh cho tất cả.** Hai Pod đều chạy `shop-api:1.9.0` nhưng có thể khác secret, schema RDS, resource limit hoặc feature flag. Ngược lại, có thể thay timeout mà không thay image digest.

### 2.1. Bốn câu hỏi để tái hiện lỗi

Khi người dùng báo checkout chậm sau 10:00, ít nhất phải xác minh:

- **Code/artifact:** digest image chính xác và commit nguồn là gì?
- **Runtime/config:** manifest Git revision, ConfigMap, secret reference và flag nào đã áp dụng?
- **Infrastructure/dependency:** RDS/ALB/ECS/ACK thay đổi gì và DB schema ở phiên bản nào?
- **Time/scope:** cluster, namespace, region, nhóm người dùng nào bị tác động? Có rollout dở dang hay nhiều phiên bản cùng tồn tại không?

Thiếu một thành phần có thể dẫn đến suy luận sai, chẳng hạn rollback image nhưng giữ một schema đã xóa cột mà image cũ vẫn cần.

## 3. Vòng đời phát hành từ build đến ngừng sử dụng

Một mô hình trạng thái có thể dùng cho mọi release candidate:

~~~mermaid
flowchart LR
    A["Source / dependency change"] --> B["Build + test"]
    B --> C["Registry: candidate theo digest"]
    C --> D["Security scan + QA"]
    D --> E{"Đủ điều kiện?"}
    E -->|"Có"| F["Promote Dev → Staging → Production"]
    E -->|"Không"| X["Rework / build candidate mới"]
    F --> G["Quan sát và vận hành"]
    G --> H["Patch / thay thế bằng release mới"]
    H --> I["Deprecated / End of support"]
    I --> J["Retention review"]
    J --> K["Archive hoặc xóa có kiểm soát"]
    G --> R["Rollback đến phiên bản còn được giữ"]
~~~

**Các cổng kiểm soát:**

| Giai đoạn | Điều kiện chuyển tiếp | Bằng chứng |
| --- | --- | --- |
| Candidate | Build/test thành công, có digest/checksum | CI run + source commit + digest |
| Approved | Scan/policy, QA và review đạt | Signed-off release record |
| Deployed | Đích chạy đúng artifact và config | GitOps commit, Pod image, ECS image ID |
| Stable | Health và chỉ số nghiệp vụ đạt ngưỡng | Metrics, log, synthetic checks |
| Deprecated | Không nhận bản phát hành mới, có bản thay thế | Thông báo vòng đời và owner |
| Retained | Cần cho rollback, audit hoặc mục đích pháp lý | Retention policy/exception |
| Eligible for cleanup | Không còn runtime/DR/rollback phụ thuộc | Checklist và phê duyệt xóa |

**Versioning không đồng nghĩa patching.** Một image cũ vẫn có thể chạy ổn nhưng chứa CVE mới công bố. Chính sách vòng đời phải có cơ chế **quét lại, quyết định nâng cấp và thay thế** theo mức độ phơi bày rủi ro.

## 4. Chiến lược đặt tên và định danh phiên bản

### 4.1. Dùng Semantic Versioning cho API khi phù hợp

Với thư viện/ứng dụng tuân thủ SemVer, `MAJOR.MINOR.PATCH` gợi ý:

- **MAJOR:** thay đổi không tương thích hợp đồng API được kiểm soát.
- **MINOR:** thêm tính năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

SemVer có ích khi có hợp đồng phiên bản rõ ràng; **không bắt buộc mọi ứng dụng nội bộ dùng SemVer**. Với batch hoặc ứng dụng được phát hành nhiều lần/ngày, có thể dùng release ID theo thời gian cộng commit, ví dụ `shop-api-2026.11.29-abc123`, miễn là truy vết được.

### 4.2. Tag, digest và commit đóng vai trò khác nhau

| Ví dụ | Ý nghĩa | Bất biến? |
| --- | --- | --- |
| `main` | Nhánh code đang tiến hóa | Không |
| `abc123...` | Git commit nhất định | Xác định nguồn, không bảo đảm binary giống nếu build khác |
| `shop-api:latest` | Nhãn trỏ manifest | Không |
| `shop-api:v2.4.1` | Nhãn phiên bản dễ nhận | Chỉ ổn định nếu có cơ chế không cho ghi đè |
| `shop-api@sha256:<digest>` | Địa chỉ OCI manifest cụ thể | Hash gắn với nội dung manifest |
| `m-xxxxxxxx` | ECS Image ID minh họa | Định danh image trong phạm vi của ECS/region |
| `release/2.4.1` | Git tag hoặc release event | Cần quy tắc bảo vệ tag/quyền |

Ví dụ sử dụng cùng image đã phê duyệt:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-prod
spec:
  replicas: 3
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
~~~

**Chỉ là ví dụ:** digest gồm 64 chữ `a` và địa chỉ registry là placeholder, không phải image thực. Để deploy phải thay bằng repository/digest do ACR trả về và thêm probes, resources, auth phù hợp.

**Tách tag khỏi digest:** Tag giúp vận hành tra cứu; digest cung cấp bằng chứng chính xác về image. Với image đa kiến trúc, cần phân biệt **manifest index digest** và **platform-specific manifest digest** khi so sánh với runtime `imageID`.

## 5. Container Registry (ACR) quản lý vòng đời image

Một repository ACR thường chứa nhiều image tag/manifest tương ứng candidate, release ổn định và những bản còn giữ để rollback.

### 5.1. Sắp xếp repository, namespace và quyền

Ví dụ tổ chức:

~~~text
ACR instance: company-container-prod
  namespace: shop
    repository: shop-api
      tags:
        git-abc123
        v2.4.1
        v2.4.0
    repository: shop-worker
      tags:
        git-def456
        v1.7.0
~~~

**Tag không phải bản sao image độc lập**: nhiều tag có thể trỏ tới cùng manifest/digest. Quyền đọc/push, cách chia namespace và repository tùy ACR edition và chính sách IAM.

Với môi trường tách tài khoản/region, có thể dùng cơ chế sync/replication hoặc registry riêng. Chỉ coi image tại đích là cùng artifact khi **kiểm tra đúng digest/manifest hoặc xác minh provenance và nội dung tương đương** nếu quá trình phân phối có chuyển đổi manifest.

### 5.2. Immutable tags và ngoại lệ `latest`

Tài liệu Alibaba Cloud về ACR Enterprise Edition (09/2026) mô tả **tag immutability ở cấp repository**: tag hiện có và tag mới không thể bị ghi đè sau khi bật, **ngoại trừ tag `latest`**.

Vì vậy:

1. Không sử dụng `latest` cho production.
2. Dùng tag theo release/commit để dễ tìm, nhưng **pin digest** khi triển khai.
3. Hạn quyền **push** chỉ cho CI builder và các principal đáng tin cậy.
4. Theo dõi lịch sử push và quyền sửa chính sách repository.
5. Không xóa các manifest còn được workload hoặc quy trình rollback tham chiếu.

**Nếu tag bị ghi đè**, một Pod vừa restart có thể kéo image khác dù Deployment YAML không đổi khi dùng image tag và `imagePullPolicy` phù hợp. Dùng digest hạn chế rủi ro này.

### 5.3. Security scan, SBOM và phản ứng với CVE

Một chu trình bảo trì điển hình:

1. Kiểm thử dependency ở source; tạo release candidate.
2. Build image từ **base image được kiểm soát** và lưu digest.
3. Quét image bằng ACR/Security Center hoặc công cụ tổ chức chấp thuận.
4. Đánh giá CVE theo **severity, exploitability, phạm vi phơi bày và mức ảnh hưởng**; ghi ngoại lệ có thời hạn khi cần.
5. Gắn kết quả scan, SBOM và provenance với **digest**.
6. Khi có bản vá: **build image mới**, kiểm thử, phát hành digest mới và thay workload.
7. Tiếp tục giám sát image cũ nếu còn được giữ hoặc chạy ở môi trường khác.

Việc quét xong một lần **không làm image an toàn mãi mãi**. Bản vá OS/JDK/base image có thể yêu cầu rebuild ứng dụng. Một số tính năng scan/chặn rủi ro phụ thuộc edition và gói sản phẩm. Đừng mặc định tất cả repository miễn phí có đầy đủ chức năng.

### 5.4. Retention và dọn image

ACR Enterprise Edition hỗ trợ **tag retention policy** với scope theo instance/namespace/repository và điều kiện lọc. Tự động dọn tag giảm chi phí storage, nhưng phải xác định ranh giới vận hành:

| Nhóm image | Gợi ý quyết định |
| --- | --- |
| Đang chạy trên prod/staging/dev | Bảo vệ khỏi cleanup |
| Bản rollback “last known good” | Giữ đến khi hết cửa sổ rollback đã phê duyệt |
| Release được lưu để điều tra/audit | Giữ theo chính sách, kho lưu trữ và quyền riêng |
| Candidate bị từ chối | Có thể xóa sau khi lưu đủ bằng chứng cần thiết |
| Tag `latest` và build trung gian | Dọn theo chính sách nếu không còn runtime nào phụ thuộc |
| Base image cũ có CVE | Tách trường hợp cần giữ để truy vết khỏi trường hợp được phép xóa |

Trước khi bật retention tự động trên production:

- Kiểm kê **mọi cluster, namespace, region, tài khoản** có thể đang kéo image.
- Kiểm tra GitOps revision/Helm rollback history còn tham chiếu digest/tag nào.
- Đọc chính sách ACR về hậu quả khi xóa tag và cơ chế thu hồi layer/manifest; không suy đoán mọi delete đều xóa byte lập tức.
- Dùng danh sách ngoại lệ cho artifact cần giữ; thử trên repository dev/test.
- Ghi **policy owner, ngày rà soát, lịch dọn, chỉ số storage tiết kiệm và rủi ro rollback**.

**Chi phí nhỏ không đủ lý do xóa bản duy nhất có thể giúp khôi phục sự cố production.**

## 6. ECS custom image là một loại image khác

**Container image** đóng gói filesystem/metadata chạy qua runtime OCI; **ECS custom image** dùng làm nguồn hệ điều hành và phần mềm nền cho ECS instance/system disk. Hai loại image có **ID, cách quản lý, cách cập nhật và tác động khi xóa khác nhau**.

| Thuộc tính | ACR OCI image | ECS custom image |
| --- | --- | --- |
| Đối tượng tạo | Container/Pod | ECS instance/system disk |
| Định danh mạnh | Repository + manifest digest | Image ID, region, nguồn snapshot/image |
| Phân phối | Pull từ registry | Create/copy/share ECS image theo API |
| Phương pháp cập nhật | Build và push manifest mới, thay image ref | Tạo/cập nhật custom image, khởi tạo instance/disk mới theo kế hoạch |
| Triển khai | ACK/EDAS/runtime hỗ trợ | ECS, Auto Scaling và các dịch vụ tích hợp |
| Giữ bản cũ | Rollback ứng dụng | Thay/khôi phục OS image và phục vụ mở rộng VM |
| Rủi ro khi xóa | Không pull lại được image đã bị dọn khỏi registry | Không thể dùng image để tạo hoặc reinitialize instance tương ứng |

### 6.1. Lifecycle ECS image

Alibaba Cloud cung cấp **public, custom, shared và community/Marketplace images** theo trường hợp sử dụng. Với **custom image**, vòng đời thường là:

~~~mermaid
flowchart LR
    A["Chọn base OS image đáng tin"] --> B["Tạo/cập nhật custom image"]
    B --> C["Patch, hardening, bỏ secret"]
    C --> D["Test boot + agent + ứng dụng"]
    D --> E["Gán Image ID, release metadata"]
    E --> F["Triển khai theo nhóm ECS"]
    F --> G["Giám sát và thay thế bằng image mới"]
    G --> H["Kiểm kê phụ thuộc"]
    H --> I["Xóa image/snapshot khi đủ điều kiện"]
~~~

Custom image có phạm vi **region**. Muốn dùng ở region khác thường cần **copy custom image**; public image và Marketplace image không phải lúc nào cũng copy được theo cách tương tự. Sharing/copy phải đánh giá bảo mật, điều kiện license và phí.

### 6.2. Cập nhật image bằng OOS/Image Builder

Theo tài liệu Alibaba Cloud, **CloudOps Orchestration Service (OOS)** hỗ trợ quy trình tạo/cập nhật custom image. Ví dụ mẫu `ACS-ECS-UpdateImage` có thể tạo ECS tạm, cài cập nhật qua Cloud Assistant, sinh custom image mới rồi kết thúc luồng.

Lưu ý:

- **Không vá trực tiếp image đang dùng bằng cách giả định image ID cũ đã “đổi nội dung”**. Hãy tạo/nhận diện phiên bản image mới và rollout theo kế hoạch.
- Kiểm thử khả năng boot, cloud-init, Cloud Assistant Agent, NetworkManager, security baseline, service account và ứng dụng.
- Nếu cập nhật OS/reboot ảnh hưởng workload, dùng nhóm ECS có health check, batch rollout và khả năng thay instance/disk.
- Template OOS có thể tạo ECS tạm và phát sinh **phí tài nguyên**; kiểm tra hạn mức và dọn tài nguyên.
- Kiểm tra lịch hỗ trợ của OS/JDK/middleware; image đã hết hỗ trợ cần kế hoạch thay thế.

### 6.3. Hậu quả khi xóa ECS image

Tài liệu ECS 2026 nêu: khi xóa một custom image, **instance đang chạy vẫn có thể tiếp tục hoạt động**, nhưng image đó không thể tiếp tục dùng để **tạo instance mới hoặc reinitialize system disk**; với image được share, bên nhận cũng bị ảnh hưởng. Xóa image có thể kéo theo câu hỏi giữ/xóa snapshot và phí snapshot liên quan.

Do đó, trước khi xóa image cần kiểm tra:

1. ECS instances nào được tạo từ image?
2. Launch template, Auto Scaling Configuration, DR runbook hoặc script bootstrap còn tham chiếu image ID không?
3. Image có được chia sẻ sang tài khoản khác và họ còn phụ thuộc không?
4. Có bản thay thế đã test và có sẵn ở đúng region không?
5. Cần giữ snapshot để khôi phục hay đang phải đáp ứng chính sách retention/audit?
6. Nếu xóa, phương án thay thế trong tình huống scale-out hoặc disaster recovery là gì?

**Đừng coi “instance hiện chạy tốt” là chứng cứ image đã được phép xóa.** Nhu cầu tạo thêm instance trong giờ cao điểm có thể bị hỏng về sau.

## 7. Cấu hình triển khai cũng có vòng đời

Cấu hình triển khai bao gồm môi trường, endpoint, replica, health probe, resource limit, timeout, feature flag, secret reference, domain/TLS và các chính sách vận hành.

Đây là những nội dung phải **version-control, review, áp dụng và rollback** độc lập với binary.

### 7.1. Tách thành ba nhóm

| Nhóm | Ví dụ | Nơi lưu/điều khiển |
| --- | --- | --- |
| **Non-secret runtime config** | `SPRING_PROFILES_ACTIVE`, timeout, flags, API URL không nhạy cảm | GitOps values/ConfigMap/parameter store |
| **Secret** | DB password, API token, signing key | KMS Secrets Manager / cơ chế secret được phê duyệt |
| **Infrastructure/deploy config** | replicas, HPA, storage, ALB, network policy, probes | Helm/Kustomize/ACK manifest, Terraform/ROS |

Mỗi thay đổi nên có **change ID** hoặc commit rõ ràng, môi trường áp dụng, người duyệt, tác động dự kiến và rollback plan.

### 7.2. Spring Boot external configuration

Một image Spring Boot nên đọc các giá trị động từ runtime. Ví dụ trong `application.yml`:

~~~yaml
spring:
  application:
    name: shop-api
  datasource:
    url: "${SPRING_DATASOURCE_URL}"
    username: "${SPRING_DATASOURCE_USERNAME}"
    password: "${SPRING_DATASOURCE_PASSWORD}"

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: "health,info"
~~~

**Lưu ý cú pháp:** trong file YAML thực tế phải là `${SPRING_DATASOURCE_URL}`, không thêm backslash trước ký tự `$`. Đây là mẫu cấu hình cho Spring Boot; biến phải được runtime cung cấp.

**Không hardcode password trong image, Git hoặc `application-prod.yml`.** Những giá trị nhạy cảm cần danh tính truy cập phù hợp và cơ chế xoay vòng/đổi quyền.

### 7.3. ConfigMap và Secret trên ACK

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-config
  namespace: shop-staging
data:
  SPRING_PROFILES_ACTIVE: "staging"
  API_TIMEOUT_MS: "3000"
  CHECKOUT_ENABLED: "true"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-staging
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
          envFrom:
            - configMapRef:
                name: shop-api-config
            - secretRef:
                name: shop-api-db
          ports:
            - containerPort: 8080
~~~

**Ví dụ minh họa:** Secret `shop-api-db` cần tồn tại và chứa đúng tên biến; digest chỉ là placeholder. Thêm readiness/liveness, requests/limits, RBAC và TLS theo yêu cầu workload thực.

**Hành vi thay đổi ConfigMap/Secret:**

- Container nhận giá trị qua **environment variables** thường chỉ thấy thay đổi sau khi **Pod được tạo lại**.
- Với volume mount, giá trị ConfigMap/Secret có thể được cập nhật theo cơ chế Kubernetes, nhưng **ứng dụng cần đọc lại** để thay đổi có hiệu lực; `subPath` có hạn chế riêng.
- Thay ConfigMap trong Git **không bảo đảm Pod tự restart** nếu Deployment pod template không đổi và chưa có cơ chế rollout/reloader.
- Cần kiểm thử **refresh strategy** cho từng cấu hình quan trọng; không mặc định sửa value là ứng dụng lập tức dùng giá trị mới.

### 7.4. Phân biệt cấu hình thời gian build và runtime

Nếu ứng dụng đóng `API_URL` vào frontend bundle ngay khi build, muốn đổi URL ở production có thể phải build lại và tạo artifact khác. Khi chủ đích là **promote cùng artifact**, nên thiết kế một runtime config có bảo vệ và kiểm soát cache hoặc chấp nhận rằng frontend bundle là artifact riêng cho mỗi môi trường với chính sách tương ứng.

Một thay đổi config runtime **cũng có thể gây downtime**: ví dụ sai RDS endpoint hoặc giới hạn connection pool, dù image không đổi.

## 8. GitOps và kiểm soát revision trên ACK

**ACK One GitOps** dựa trên Argo CD: Git chứa **desired state** của ứng dụng; controller so sánh với cluster và có thể sync để đưa trạng thái thực về trạng thái mong muốn.

### 8.1. Ví dụ cấu trúc cấu hình

~~~text
deploy/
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
  releases/
    shop-api-2026.11.29-abc123.yaml
~~~

Trong mỗi overlay, ghi đúng **image digest đã được duyệt**, namespace, replicas và cấu hình khác nhau có chủ đích. Bộ thông tin cần lưu là:

~~~yaml
# Release record do tổ chức tự thiết kế, không phải API Alibaba Cloud.
releaseId: "shop-api-2026.11.29-abc123"
sourceCommit: "abc123...full_commit"
artifact:
  repository: "registry.example.aliyuncs.com/shop/shop-api"
  digest: "sha256:<full_digest_from_acr>"
deployment:
  gitRevision: "<full_gitops_commit>"
  environment: "production"
  cluster: "ack-prod"
  namespace: "shop-prod"
configuration:
  configRevision: "<config_commit>"
  secretVersionRefs:
    - "shop-api-db:approved-reference"
  databaseSchemaVersion: "V18"
checks:
  integrationTest: "PASS"
  imageScan: "PASS"
  stagingE2E: "PASS"
approval:
  changeTicket: "CHG-EXAMPLE"
  approvedBy: "release-owner-role"
status: "approved"
~~~

**Không đưa secret value vào release record**; chỉ lưu ID/version tham chiếu và nơi lấy bằng quyền phù hợp. Thông tin ở đây là placeholder, cần thay bằng giá trị thực và quyền truy cập được phê duyệt.

### 8.2. GitOps sync và trạng thái rollout

Hai trạng thái không đồng nghĩa:

- **Synced:** trạng thái khai báo của application có khớp với revision Git Argo CD đang theo dõi không?
- **Healthy:** tài nguyên có vượt qua health assessment của công cụ không?

Một application **Healthy** vẫn có thể trả HTTP 500 cho checkout; cần thêm synthetic transaction, error rate và APM/logs. Một application **OutOfSync** có thể do ai đó sửa resource bằng `kubectl` hoặc auto-sync chưa chạy.

Khi sửa thủ công trên cluster nhưng để Git giữ revision cũ, Argo CD có thể **reconcile lại** và hoàn tác thay đổi thủ công. Khi rollback, cập nhật cả desired state trong Git và vận hành theo quy trình; thao tác rollback trực tiếp trong Argo CD mà Git vẫn trỏ bản lỗi có thể tạo OutOfSync hoặc bị sync trở lại tùy cấu hình.

### 8.3. Helm chart version và appVersion

Helm thường có hai trường:

~~~yaml
apiVersion: v2
name: shop-api
version: 0.9.3
appVersion: "2.4.1"
description: "Chart triển khai shop-api"
~~~

- `version` là **phiên bản chart package**: thay khi template/values/defaults thay theo chính sách đóng gói.
- `appVersion` chỉ là **metadata mô tả phiên bản ứng dụng**, không tự bảo đảm image digest đúng.
- `image.repository` và `image.digest` hoặc `image.tag` trong values/template mới quyết định image được đưa vào Pod.

Nếu chỉ tăng `appVersion` từ `2.4.0` lên `2.4.1` nhưng image vẫn pin digest cũ, ứng dụng thực tế có thể **không đổi**.

## 9. Quản lý thay đổi giữa dev, staging và production

### 9.1. Duy trì một artifact có định danh

~~~mermaid
flowchart TD
    A["Git commit"] --> B["Build + test một lần"]
    B --> C["ACR image digest D"]
    C --> D["Deploy Dev bằng D"]
    D --> E{"Dev gate PASS?"}
    E -->|"Có"| F["Deploy Staging bằng D"]
    F --> G{"Staging gate và approval PASS?"}
    G -->|"Có"| H["Deploy Production bằng D"]
    G --> I["Dừng, sửa rồi tạo artifact mới"]
    E --> I
    H --> J["Quan sát và lưu release record"]
    J --> K["Kết thúc hoặc rollback phiên bản trước"]
~~~

Đừng để mỗi môi trường chạy lại Docker build từ code, vì có thể thay base image, dependency hoặc kết quả biên dịch. **Build once, promote same artifact** cho phép xác nhận Staging đã chạy đúng nội dung sắp đưa vào Production.

### 9.2. Gate cần khác nhau theo mức rủi ro

| Kiểm tra | Dev | Staging | Production |
| --- | --- | --- | --- |
| Unit/static tests | Bắt buộc theo dự án | Dùng kết quả CI | Dùng kết quả CI |
| Artifact digest + SBOM | Ghi nhận | Kiểm tra vẫn cùng digest | Kiểm tra digest trước/sau rollout |
| Security scan | Bắt đầu tại CI | Kiểm tra policy còn hiệu lực | Cân nhắc quét lại nếu CVE mới |
| API contract/E2E | Smoke cơ bản | Luồng checkout mô phỏng, DB/test services | Smoke ít tác động và giám sát người dùng |
| Migration RDS | Thử trên dữ liệu test | Diễn tập nâng/rollback | Phê duyệt tương thích trước deploy |
| Quyền triển khai | Dev CI role | QA/release role | Prod role độc lập, approval |
| Rollback | Có thể thử | Diễn tập | Giữ last known good, plan xử lý dữ liệu |

Môi trường staging có thể nhỏ hơn production về tài nguyên, nhưng cần **đủ tương đồng các tính năng quan trọng**. Phải ghi rõ khác biệt endpoint, feature flag, RDS size và network policy.

### 9.3. Kiểm chứng trước khi tuyên bố release hoàn tất

- **Desired:** GitOps commit và image digest/ConfigMap/Secret reference dự kiến.
- **Actual:** Deployment/Pod image, ECS image ID, runtime config revision và database migration hiện hành.
- **Health:** rollout, readiness/liveness và ALB backend health.
- **Business:** availability, tỷ lệ lỗi, p95/p99 latency, tỷ lệ checkout thành công.
- **Audit:** người duyệt, thời điểm, identity, change ticket, kết quả và rollback option.

Không chỉ dựa vào việc CI job hiển thị xanh; CI có thể push thành công nhưng một Pod cũ vẫn chưa bị thay trong rolling update.

## 10. Kiểm tra phiên bản thực tế trên ACK

Các lệnh **chỉ đọc** dưới đây áp dụng khi đã có `kubectl` và kubeconfig được cấp quyền cho cluster tương ứng.

~~~bash
# Kiểm tra image mà Deployment mong muốn sử dụng.
kubectl -n shop-prod get deployment shop-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

# Theo dõi thay đổi workload.
kubectl -n shop-prod rollout status deployment/shop-api --timeout=180s

# Xem ReplicaSet và trạng thái Pod trong quá trình rollout.
kubectl -n shop-prod get replicasets -l app=shop-api
kubectl -n shop-prod get pods -l app=shop-api -o wide

# So sánh tham chiếu image thực tế do container runtime báo.
kubectl -n shop-prod get pods -l app=shop-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

Giải thích:

1. `Deployment.spec.template.spec.containers[*].image` là **desired image reference**.
2. `Pod.status.containerStatuses[*].imageID` là **resolved image identity** từ runtime; với multi-arch image, digest này có thể ở mức platform manifest, khác OCI index digest.
3. Một Deployment có thể tạm thời có **hai ReplicaSet/two versions** trong rolling update; ghi tình trạng theo thời gian.
4. `rollout status` cho biết tiến độ rollout, **không chứng minh checkout thành công**.
5. Kubeconfig/namespace phải đúng; lệnh có vẻ thành công trên cluster dev không xác nhận production.

Đối chiếu thêm lịch sử GitOps/Argo CD, response của API `/actuator/info` nếu ứng dụng xuất thông tin build đã được thiết kế an toàn, và nhật ký mang `releaseId`.

## 11. Cấu hình rollout, feature flag và thay đổi không cần rebuild

### 11.1. Rolling update

Với Kubernetes Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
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
          image: registry.example.aliyuncs.com/shop/shop-api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 10
~~~

Đây là cấu hình minh họa: digest `b...` chưa có thật, cần hoàn thiện namespace, security context, resources và probes. `maxUnavailable: 0` giúp giữ số Pod Ready mong muốn theo tính toán rollout, nhưng **không bảo đảm zero downtime** nếu application chưa chuẩn bị shutdown, HPA thiếu tài nguyên hoặc dependency lỗi.

### 11.2. Feature flag

Feature flag cho phép bật chức năng qua config mà không thay image. Tuy vậy:

- Có chủ sở hữu, mục đích, ngày hết hạn và phương án xóa cờ đã cũ.
- Thử cả trạng thái **ON/OFF**, đặc biệt với đường checkout.
- Flag không thay thế phân quyền bảo mật hoặc kiểm soát truy cập server-side.
- Ghi giá trị flag theo môi trường khi phát hành để tái hiện lỗi.
- Với cờ có tác động lớn, cần gate/approval và quan sát như một lần deploy.

**Một feature flag bị bật nhầm có thể có mức độ sự cố tương tự deploy nhầm image.**

## 12. Bảo trì base image, OS và dependency

### 12.1. Theo dõi tuổi phiên bản

Một inventory nên có:

| Asset | Phiên bản/nguồn | Thời điểm build/cập nhật | Trạng thái hỗ trợ | Chủ sở hữu |
| --- | --- | --- | --- | --- |
| Container image `shop-api` | Digest D, JDK 21 base digest | Build run của release | Supported/Needs patch | Backend team |
| ECS batch custom image | Image ID X, OS image lineage | Ngày tạo image | Supported/Outdated | Platform |
| Maven dependencies | SBOM với module/version | Build run | Quét CVE định kỳ | Backend team |
| ACK node OS/runtime | Node image/version | Ngày node pool cập nhật | Theo support matrix | Platform |
| Spring Boot | Phiên bản release | Ngày nâng | Theo lịch hỗ trợ upstream | Backend team |
| RDS engine | Engine/version/config | Ngày maintenance | Theo product lifecycle | DBA |

**Không nên sử dụng một image không còn được upstream vá** rồi chỉ giám sát CVE. Khi nền tảng hết hỗ trợ, cần kế hoạch chuyển phiên bản/bản phát hành và thử tương thích.

### 12.2. Patching container khác patching ECS VM

- Với **container**, cách nhất quán là tạo image mới từ base đã cập nhật, scan/test và rollout Pod dùng digest mới.
- Với **ECS VM**, có thể vá tại chỗ có bảo trì/backup; nhưng để quản lý **golden image**, cần tạo bản custom image mới và triển khai thay thế theo nhóm.
- OOS Patch Management có thể hỗ trợ quét/cập nhật patch trên ECS. Nếu dùng OOS cập nhật custom image, kiểm tra job và tài nguyên tạm.
- Việc cập nhật **node image trên ACK** phải tuân thủ kế hoạch node pool, drain, PodDisruptionBudget và khả năng workload di chuyển; thay application image không thay node OS.

### 12.3. Giảm rủi ro chuỗi cung ứng

- Pin base image theo digest nếu quy trình yêu cầu build tái lập.
- Chỉ cho phép registry/repository tin cậy và image đã kiểm thử.
- Không lưu RAM AccessKey, private key, file credential trong Docker build context hoặc ECS custom image.
- Dùng SBOM, scan/provenance/signing khi tính năng và chính sách hỗ trợ.
- Tách quyền **build/push image** với quyền **deploy Production**, giới hạn role/token theo thời hạn.
- Kiểm tra license và chính sách dùng lại các base images/OS.

## 13. Quản lý schema RDS và tương thích nhiều phiên bản

Image mới thường cần cột/bảng mới. Trong rolling update, Pod cũ và mới **cùng tồn tại**; cần quản lý schema để cả hai phiên bản hoạt động an toàn.

### 13.1. Expand → Migrate → Contract

Giả sử phiên bản mới dùng `customer_phone_e164` thay cho `customer_phone`:

1. **Expand:** thêm cột mới nhưng chưa xóa cột cũ; bản cũ vẫn chạy.
2. **Migrate:** backfill, cập nhật code hỗ trợ đọc/ghi chuyển tiếp, xác minh dữ liệu.
3. **Contract:** chỉ xóa cột cũ sau khi mọi ứng dụng và integration không còn tham chiếu.

### 13.2. Bảng quyết định trước rollout

| Thay đổi | Cần kiểm tra |
| --- | --- |
| Thêm cột nullable | Ứng dụng cũ có thể bỏ qua cột mới không? |
| Cột bắt buộc/not null | Dữ liệu cũ được backfill chưa? |
| Đổi kiểu dữ liệu | Có mất độ chính xác hoặc hỏng query không? |
| Tạo index lớn | Ảnh hưởng I/O/lock và thời gian chạy? |
| Xóa cột/constraint | Bản cũ, BI, batch, API còn dùng không? |
| Thêm dữ liệu tham chiếu | Idempotency nếu migration chạy lại? |
| Rollback ứng dụng | Schema hiện có còn tương thích không? |

**Rollback code không tự rollback database.** Nếu đã chuyển/xóa dữ liệu, cần runbook riêng và quyết định theo RPO/RTO; không tự khôi phục backup trên production chỉ để quay lại ứng dụng.

## 14. Rollback, hotfix và emergency change

### 14.1. Rollback khác với rebuild

Khi bản 2.4.1 lỗi, rollback chuẩn thường là **triển khai lại artifact/image digest đã biết tốt**, với cấu hình/schema tương thích. **Rebuild từ Git tag 2.4.0** có thể tạo bytes khác do toolchain/base image/dependency. Vì vậy cần giữ image cũ theo retention policy.

Một quy trình rollback ứng dụng:

1. Kích hoạt incident theo lỗi người dùng, SLO hoặc release guardrail.
2. Xác định **artifact mới D2, artifact tốt cũ D1**, revision config mới/cũ và schema DB.
3. Đánh giá có thể rollback code độc lập hay cần tắt feature flag/cấu hình.
4. Cập nhật desired state trong GitOps về **D1** hoặc cách rollback đã phê duyệt.
5. Đồng bộ, kiểm tra rollout, synthetic checkout và error rate.
6. Ghi lại thời điểm, người thực hiện, tác động và việc xử lý dữ liệu phát sinh trong khoảng release lỗi.

Tài liệu ACK One GitOps hướng dẫn **History and Rollback** trong Argo CD. Khi Git vẫn mô tả bản mới, rollback trực tiếp có thể làm application **OutOfSync**; với auto-sync, phải hiểu nguy cơ controller đưa cluster về desired state cũ trong Git. Phương án bền vững là **điều chỉnh Git revision/manifest theo bản cần chạy**.

### 14.2. Hotfix là một release mới

Nếu mã nguồn được vá khẩn cấp:

- Tạo commit/hotfix branch theo quy định.
- Build image mới, scan/test tối thiểu và ghi digest mới.
- Phê duyệt emergency change theo quyền đã định.
- Thực hiện smoke test, quan sát và cập nhật change record.
- Sau sự cố, bổ sung test/phòng ngừa và đồng bộ nhánh để tránh mất fix.

**Không ghi đè tag bản 2.4.1** bằng một image khác rồi giữ nguyên báo cáo đã kiểm thử. Nếu artifact đổi nội dung, cần **release ID/digest mới**.

### 14.3. Roll-forward khi rollback không an toàn

Với migration đã thay đổi dữ liệu hoặc tích hợp bên ngoài không thể đảo ngược, có thể phải **roll-forward** bằng bản sửa mới thay vì rollback. Quyết định dựa trên tác động, dữ liệu và phương án đã diễn tập; không áp dụng cứng một quy tắc cho mọi sự cố.

## 15. Gắn giám sát với release và cấu hình

Một dashboard sản xuất cần làm rõ **tại thời điểm nào đã thay image/config/DB schema**. Gắn release metadata vào logs, metrics/traces hoặc hệ thống thay đổi nếu hỗ trợ và không chứa secret.

| Nguồn | Tín hiệu sau deploy |
| --- | --- |
| **ACK/Argo CD** | Synced/Healthy, rollout revision, Pod restart, imageID |
| **ACR** | Digest/tag, scan status, push event, repository retention |
| **CloudMonitor** | ECS CPU/memory/network, ALB backend health, RDS metrics |
| **ARMS** | Request rate, p95/p99 latency, trace, error rate |
| **SLS** | Exception, deployment marker, correlation ID |
| **ActionTrail/CI audit** | Ai thay cấu hình RAM/ECS/OSS và khi nào |
| **Synthetic monitoring** | Đăng nhập, tra cứu sản phẩm, checkout thử còn hoạt động không? |

### 15.1. Release marker gợi ý

~~~json
{
  "time": "2026-11-29T03:15:00Z",
  "service": "shop-api",
  "environment": "production",
  "cluster": "ack-prod",
  "releaseId": "shop-api-2026.11.29-abc123",
  "imageDigest": "sha256:<full_digest>",
  "configRevision": "<git_commit>",
  "databaseSchemaVersion": "V18",
  "changeTicket": "CHG-EXAMPLE",
  "event": "deployment_started"
}
~~~

**Đây là log mẫu** do ứng dụng/pipeline định nghĩa, không phải định dạng API mặc định của Alibaba Cloud. Không đưa password, token, AccessKey, PII hoặc nội dung secret vào marker.

### 15.2. Điều kiện chốt phát hành

Không tuyên bố `SUCCESS` chỉ vì lệnh sync kết thúc. Nên kiểm tra:

- **Rollout completed:** toàn bộ Pod mới Ready theo policy, không có ImagePullBackOff.
- **Service healthy:** ALB và endpoint readiness ổn định.
- **Business healthy:** smoke test và tỷ lệ checkout đạt ngưỡng.
- **No unexpected errors:** 5xx, latency, restart, pool RDS không vượt baseline.
- **Audit complete:** commit, digest, config revision, approval, thời gian và owner đầy đủ.

Nếu không có dữ liệu quan sát, trạng thái nên là **“chưa xác minh”**, không tự suy thành “không có lỗi”.

## 16. Kiểm soát lưu trữ image, snapshot và chi phí

### 16.1. ACR image retention

Tag retention có thể giúp giảm dung lượng registry nhưng cần kiểm kê:

- Image đang chạy ở **mọi môi trường**.
- Image có trong **GitOps history** và Helm release history còn dùng để rollback.
- Image đang phục vụ Auto Scaling hoặc hệ thống khởi động lại Pod.
- Phiên bản cần giữ cho kiểm toán, điều tra bảo mật hoặc yêu cầu hợp đồng.
- Image cần quét lại vì CVE và bản thay thế đã qua kiểm thử.

Một policy ví dụ **do tổ chức tự định nghĩa**, không phải config ACR có thể nhập trực tiếp:

~~~yaml
policy_name: shop-images
retain:
  currently_running: true
  last_known_good_releases: 3
  approved_rollback_window_days: 30
  incident_hold: true
  compliance_hold: true
candidate_cleanup:
  rejected_older_than_days: 14
  only_if_unreferenced: true
owner: "platform-release-team"
review: "monthly"
~~~

**Con số 3 release và 30 ngày chỉ để minh họa**; thay theo SLA, chu kỳ cập nhật và nhu cầu audit. Trước khi bật chính sách ACR thực tế, xác nhận chính xác syntax/phạm vi và hậu quả xóa tag trên instance đang dùng.

### 16.2. ECS image và snapshot

ECS custom image có thể dựa trên snapshot system disk và dữ liệu đĩa được chọn. **Xóa custom image không nhất thiết tự xóa tất cả snapshot**, nên chi phí snapshot có thể tiếp tục. Ngược lại, xóa image đang là nguồn tạo instance có thể làm hỏng quy trình scaling hoặc DR dù ECS cũ chưa dừng.

Một quy trình xóa an toàn:

1. Liệt kê image ID và các tài nguyên/scripts/launch templates phụ thuộc.
2. Xác nhận image thay thế đã triển khai/kiểm thử trong đúng region.
3. Gỡ liên kết hoặc cập nhật tài nguyên trước khi xóa image.
4. Xem ảnh hưởng với các tài khoản được share image và yêu cầu hồi phục system disk.
5. Quyết định **giữ/xóa snapshot** theo backup/retention, ghi khoản phí dự kiến.
6. Phê duyệt, ghi audit, kiểm tra sau dọn và cập nhật inventory.

### 16.3. Tối ưu storage nhưng vẫn an toàn

- Dọn candidate bị từ chối hoặc tag không còn tham chiếu theo chính sách.
- Duy trì **Golden Image** ECS được vá định kỳ và giới hạn bản quá cũ.
- Giữ đủ base image/artifact phục vụ debug và rollback.
- Kiểm tra lưu trữ cross-region: ACR image replication, ECS image copy và log/backup có thể phát sinh phí riêng.
- Không tối ưu bằng cách dùng tag mutable thay digest hoặc xóa bản tốt duy nhất.
- Với image chứa phần mềm bản quyền, xem phí OS image/license bên cạnh phí lưu trữ/snapshot.

## 17. Quy trình thay đổi cấu hình có kiểm soát

Một thay đổi được quản lý tốt cần kiểm tra trước, trong và sau khi áp dụng.

### 17.1. Phiếu thay đổi mẫu

~~~yaml
# Mẫu nội bộ, không phải tài liệu cấu hình Alibaba Cloud.
change_id: "CHG-EXAMPLE-205"
service: "shop-api"
environment: "production"
change_type: "runtime-config"
reason: "Tăng timeout kết nối database trong giới hạn chấp nhận"
owner: "platform-team"
reviewers:
  - "application-owner"
  - "sre-oncall"
target:
  cluster: "ack-prod"
  namespace: "shop-prod"
  deployment: "shop-api"
current:
  image_digest: "sha256:<current>"
  config_revision: "<current-commit>"
desired:
  image_digest: "sha256:<same-current>" # Không rebuild.
  config_revision: "<new-commit>"
validation:
  - "Manifest diff được review"
  - "Staging smoke test PASS"
  - "Production p95/error rate ổn định"
rollback:
  config_revision: "<current-commit>"
  prerequisites: "Không có thay đổi DB bất tương thích"
schedule: "Theo change window được duyệt"
~~~

### 17.2. Các bước thực hành

1. Ghi **before-state**: digest, config revision, schema, replica, HPA, traffic và dashboard.
2. Mô tả **diff** và mục tiêu thay đổi, đánh giá tác động tới phụ thuộc.
3. Đảm bảo rollback hoặc roll-forward có thể thực hiện trong giới hạn RTO.
4. Triển khai **dev/staging** trước nếu mức rủi ro cần; có review và automated checks.
5. Phê duyệt theo vai trò/giờ triển khai; tránh nhiều người cùng sửa cùng resource.
6. Áp dụng bằng pipeline/GitOps/OOS được ủy quyền và quan sát kết quả.
7. Xác minh cả **đúng cấu hình** và **đúng hành vi hệ thống**; ghi release marker.
8. Đóng change sau thời gian quan sát; nếu lỗi thì kích hoạt rollback/incident.

**Thay đổi cấu hình có thể cần restart** ứng dụng. Mọi change record phải nói rõ khả năng restart và thời gian tác động dự kiến.

## 18. Tình huống lỗi thực tế và cách điều tra

### 18.1. Tag giống nhau, image khác nhau

**Hiện tượng:** Prod dùng `shop-api:latest`. Staging kiểm thử sáng thứ Hai, nhưng build mới push cùng tag vào buổi chiều. Khi một Pod restart, production kéo bản mới chưa được QA.

**Nguyên nhân:** tag mutable, pipeline và deployment không pin digest; `imagePullPolicy` cùng các yếu tố runtime khiến image được resolve lại.

**Cách khắc phục:** dừng tự động chọn `latest`, tìm digest last-known-good, sửa manifest production sang digest có bằng chứng, kiểm tra rollout và ghi lại các Pod đang chạy. Tăng bảo vệ repository với tag immutability ở edition hỗ trợ, lưu release record và quyền push.

### 18.2. ConfigMap đổi nhưng ứng dụng vẫn giữ giá trị cũ

**Hiện tượng:** Operator sửa `API_TIMEOUT_MS` trong ConfigMap, ACK cho thấy ConfigMap đã cập nhật nhưng Spring Boot vẫn dùng giá trị cũ.

**Nguyên nhân:** Pod đã nhận biến môi trường tại lúc tạo; cập nhật ConfigMap không tự làm process đọc lại.

**Cách xử lý:** kiểm tra cách injection/config reload, render Deployment diff, thực hiện controlled rollout/restart khi được phê duyệt, rồi kiểm tra giá trị hiệu lực qua endpoint an toàn hoặc hành vi có thể quan sát. Không bật API trả toàn bộ environment variables.

### 18.3. Argo CD rollback nhưng production trở lại bản lỗi

**Hiện tượng:** On-call rollback qua Argo CD History, image cũ chạy ngắn rồi image mới lại xuất hiện.

**Giả thuyết:** Git desired state hoặc image updater vẫn trỏ digest mới, auto-sync tiếp tục reconcile.

**Khắc phục:** ghi nhận incident, khóa/điều chỉnh automation nếu quy trình cho phép, revert manifest Git về digest tốt đã phê duyệt và kiểm tra sync/health. Không chỉ dựa vào lịch sử ReplicaSet nếu controller luôn áp trạng thái Git hiện tại.

### 18.4. Xóa ECS image rồi Auto Scaling không tạo được máy

**Hiện tượng:** ECS hiện tại vẫn chạy, nhưng khi traffic tăng, nhóm mở rộng không tạo được instance mới từ custom image ID trong launch configuration.

**Nguyên nhân:** image bị xóa trong đợt dọn snapshot dù Auto Scaling còn tham chiếu.

**Khắc phục:** xác minh image thay thế đã sẵn tại region, cập nhật cấu hình mở rộng theo quy trình, kiểm thử tạo instance thử, sau đó xử lý ảnh hưởng tới backup/DR. Cập nhật kiểm kê dependency trước mỗi lần dọn image.

### 18.5. Cùng image, production checkout lỗi sau database migration

**Hiện tượng:** image digest đã qua staging nhưng prod trả HTTP 500 sau rollout. Sự cố chỉ xảy ra ở prod.

**Giả thuyết:** schema RDS, dữ liệu, feature flag, secret reference hoặc pool cấu hình prod khác staging.

**Xử lý:** so sánh **artifact digest + config revision + schema version + runtime telemetry**; không kết luận CI build sai nếu image giống nhau. Nếu schema đã thay đổi không tương thích, xem kế hoạch roll-forward/DB recovery thay vì rollback image một cách máy móc.

## 19. Bài thực hành: kiểm kê vòng đời và diễn tập release

**Mục tiêu:** Tạo hồ sơ phiên bản và thay đổi của `shop-api` trong môi trường lab/dev, xác nhận có thể trả lời “đang chạy bản nào” và mô tả quy trình dọn image an toàn.

**Điều kiện:** Có ít nhất repository source/manifest mẫu, quyền đọc ACR/ACK/ECS hoặc sử dụng dữ liệu giả. Các bước đọc thông tin không cần tạo tài nguyên. Nếu triển khai thực tế, chỉ dùng môi trường dev/test được ủy quyền.

### Phần A — Xây release inventory

Chọn một dịch vụ, lập bảng tối thiểu:

| Trường | Ví dụ cần điền |
| --- | --- |
| Service/owner | `shop-api` / application team |
| Source | Full Git commit |
| App release | `2.4.1` hoặc release ID |
| OCI image | Full repository + digest |
| ECS image (nếu có) | Image ID + region + snapshot source |
| Deployment | Cluster, namespace, GitOps revision hoặc ECS launch template |
| Runtime config | Config revision + secret **reference** |
| DB | Schema migration version |
| Status | Candidate/Approved/Deployed/Deprecated |
| Retention | Khi nào có thể dọn, ai duyệt |
| Rollback | Last-known-good digest/image ID và điều kiện |

### Phần B — Kiểm tra thực tế (read-only)

1. Tại ACR, ghi tag, digest và scan status của một image lab.
2. Với ACK, xem Deployment image ref, Pod imageID, số ReplicaSet và trạng thái rollout.
3. Xem lịch sử GitOps/commit cho overlay dev/staging/prod, xác định digest và config revision từng môi trường.
4. Với ECS, xem custom image ID, region, thời điểm tạo và các instance đang dùng.
5. Nếu có thể, kiểm tra **tên/ID secret**, tuyệt đối không in secret value.
6. Đối chiếu release record với trạng thái thực tế; ghi những điểm lệch hoặc chưa xác minh.

### Phần C — Diễn tập thay đổi trên giấy hoặc dev/test

**Tình huống:** Đã có bản 2.4.0 ổn định, chuẩn bị phát hành 2.4.1 với timeout mới và migration RDS thêm cột.

1. Thiết kế một **release candidate** theo digest D2 (giả định).
2. Ghi kế hoạch expand schema, staging E2E, production gate, health và rollback.
3. Giả lập sau rollout p95 tăng 3 lần: chỉ ra dữ liệu cần xem để phân biệt image, config hay DB.
4. Lựa chọn rollback về D1 nếu schema tương thích hoặc roll-forward nếu không an toàn.
5. Xác định ba image **chưa được phép xóa**: bản đang chạy, bản rollback, bản dùng trong DR/Auto Scaling.
6. Lập chính sách giữ candidate cũ, với owner và cơ chế ngoại lệ.
7. Viết change record và một đoạn thông báo sự cố ngắn chỉ nêu bằng chứng đã kiểm chứng.

### Phần D — Tiêu chí đạt

Người học đạt khi:

- Phân biệt được **source commit, image tag/digest, ECS Image ID, Helm chart version, config Git revision**.
- Giải thích vì sao **pin digest** hỗ trợ tính bất biến.
- Biết kiểm tra Pod thực chạy và hiểu giới hạn của `Healthy`/`rollout status`.
- Mô tả được vòng đời custom image ECS và hậu quả xóa.
- Có cơ chế **review, scan, retention, rollback**, xác nhận tương thích schema RDS.
- Chỉ rõ những secret/config không được đóng trong artifact.
- Nêu được một phương án giảm chi phí registry/snapshot **không cắt đường khôi phục**.

## 20. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Đồng nhất Git commit với binary | Build khác thời điểm có thể ra image khác | Lưu digest/checksum và build provenance |
| Dùng `latest` tại production | Tag trỏ nội dung khác theo thời gian | Pin digest và hạn quyền push |
| Chỉ tăng `appVersion` Helm | Pod vẫn có thể dùng image cũ | Kiểm tra `image` trong rendered manifests |
| Tạo image mới nhưng quên ghi mapping release | Không biết bản nào đang chạy | Release record và deployment marker |
| Xóa image ACR ngay sau deploy | Mất rollback/pull lại | Policy giữ bản đang chạy và last-known-good |
| Xóa ECS custom image chỉ vì VM đang chạy | Auto Scaling/DR không tạo instance, không reinitialize | Kiểm kê launch template, share và snapshot |
| Coi rollback image là rollback database | Schema/data còn thay đổi | Expand–migrate–contract và DB runbook |
| Sửa ConfigMap rồi nghĩ Pod tự nhận env mới | Process vẫn dùng config cũ | Kiểm thử reload/controlled rollout |
| Đưa secret vào image/Git | Rò khóa, khó rotate | Secrets Manager/KMS và quyền tối thiểu |
| Dùng Argo rollback nhưng giữ Git bản lỗi | Controller sync trở lại bản lỗi | Cập nhật desired state Git |
| Cho developer dùng RAM Admin để deploy | Thiếu kiểm soát production | Tách quyền CI, CD, auditor, prod approver |
| Bỏ qua CVE của image đã chạy lâu | Rủi ro bảo mật tăng dần | Scan định kỳ, rebuild và rollout |
| Gộp config và image change trong một PR lớn | Khó tìm nguyên nhân/rollback | Tách diff, release record, đánh giá tác động |
| Chỉ nhìn Pod Ready | Không thấy lỗi checkout/RDS | Synthetic/API checks và business metrics |
| Cho rằng dọn tag là xóa sạch chi phí snapshot ECS | Hai dịch vụ có vòng đời khác nhau | Quản lý ACR và ECS snapshots riêng |
| Đổi image ở nhiều region không kiểm tra | Đích thiếu bản hoặc khác manifest | Verify registry destination và digest/provenance |

## 21. Câu hỏi tự kiểm tra

1. Vì sao `shop-api:latest` không phải định danh đủ tin cậy cho phiên bản production?
2. Khi một Git commit đã biết, cần thêm bằng chứng gì để xác định chính xác OCI image đã chạy?
3. ECS custom image và ACR container image có điểm nào khác về đối tượng chạy, phạm vi và cách xóa?
4. Vì sao xóa ECS custom image có thể không làm tắt instance hiện tại nhưng vẫn phá Auto Scaling?
5. Một Helm chart tăng `appVersion`, còn Deployment vẫn giữ digest cũ. Code thực tế đã đổi chưa?
6. ConfigMap đã cập nhật nhưng Spring Boot không đổi `API_TIMEOUT_MS`. Nguyên nhân khả dĩ và cách xác minh là gì?
7. Một image được scan PASS hôm qua; hôm nay có CVE nghiêm trọng mới. Phải làm gì?
8. Vì sao cần giữ image rollback sau khi bản mới deploy thành công?
9. Khi rollback với Argo CD auto-sync, tại sao cần kiểm tra desired state trong Git?
10. Vì sao một lần rollback image không đủ nếu migration đã xóa cột RDS?
11. Khi điều tra lỗi sau release, tối thiểu cần lưu những revision nào?
12. Trong ACR, bật immutable tags có bảo đảm tag `latest` không thể ghi đè không?
13. Có thể giảm chi phí ACR/snapshot bằng cách nào mà vẫn duy trì đường DR/rollback?
14. Vì sao cùng digest nhưng Dev PASS và Prod FAIL không tự động chứng minh image hỏng?
15. Khi nào một bản image được phép chuyển từ `Retained` sang `Eligible for cleanup`?

**Gợi ý trả lời:** (1) Tag có thể đổi nội dung. (2) Full digest, build/run và runtime imageID. (3) OCI cho container, ECS image cho VM/system disk. (4) Image còn được launch template/DR cần để tạo máy. (5) Không nếu image ref không đổi. (6) Env chỉ được nạp khi Pod tạo; cần reload hoặc rollout. (7) Đánh giá rủi ro, quét lại và build/rollout bản vá. (8) Để quay lại artifact đã kiểm thử. (9) Controller có thể reconcile bản Git. (10) DB/schema độc lập. (11) Code commit, digest, deploy/config revision và schema version. (12) Không, tài liệu nêu ngoại lệ. (13) Dọn bản không còn tham chiếu sau kiểm kê. (14) Runtime/config/data khác nhau. (15) Sau khi hết phụ thuộc, retention và có phê duyệt.

## 22. Tài liệu tham khảo chính thức

Các tài liệu dưới đây thuộc **Alibaba Cloud Documentation Center** và tài liệu Kubernetes/Helm. Khi áp dụng cần kiểm tra edition, region, tài khoản, giá, SDK/CLI và phiên bản sản phẩm đang sử dụng.

1. [ACR — Enable image tag immutability](https://www.alibabacloud.com/help/en/acr/user-guide/turn-on-immutable-image-version) — tag bất biến ở repository và ngoại lệ `latest`.
2. [ACR — Delete image tags using a retention policy](https://www.alibabacloud.com/help/en/acr/user-guide/delete-image-tags) — phạm vi dọn tag và điều kiện áp dụng.
3. [ACR — Container image security scanning](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images) — scan image và kết quả lỗ hổng.
4. [Security Center — Container image scanning overview](https://www.alibabacloud.com/help/en/security-center/user-guide/overview-8) — rủi ro container images, điều kiện dịch vụ và phí.
5. [ECS — Custom images](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-36) — tạo, dùng, copy, share, quản lý và xóa custom image.
6. [ECS — Image lifecycle FAQ](https://www.alibabacloud.com/help/en/ecs/faq-about-image-lifecycle) — giới hạn copy/share, hậu quả xóa, snapshot.
7. [ECS — Delete a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/delete-a-custom-image) — tác động lên instance và snapshots.
8. [OOS — Create and update custom images](https://www.alibabacloud.com/help/en/oos/use-cases/use-oos-to-create-or-update-a-custom-image) — tự động cập nhật image.
9. [OOS — Update ECS instances with images](https://www.alibabacloud.com/help/en/oos/use-cases/use-images-to-update-ecs-instances) — rollout image trên nhóm ECS.
10. [OOS — Patch management](https://www.alibabacloud.com/help/en/ecs/user-guide/update-patches-to-improve-ecs-system-security) — quản lý patch OS.
11. [ACK One GitOps — Overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — Git làm nguồn desired state.
12. [ACK One GitOps — Deploy and rollback an application](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops) — sync và rollback, ảnh hưởng OutOfSync.
13. [ACK One GitOps — Best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — phát hành và rollback.
14. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tag/digest, pull policy.
15. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout và trạng thái.
16. [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — config injection và cập nhật giá trị.
17. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — lưu trữ và sử dụng secret.
18. [Helm — Chart specification](https://helm.sh/docs/topics/charts/) — chart `version` và `appVersion`.
19. [Spring Boot — Externalized configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — nạp cấu hình theo runtime.
20. [Semantic Versioning 2.0.0](https://semver.org/) — cách diễn giải MAJOR.MINOR.PATCH theo API.

---

**Điểm cần nhớ:** Quản lý vòng đời phiên bản trên Alibaba Cloud là quản lý **cùng lúc artifact, image, cấu hình và phụ thuộc**, từ khi tạo đến khi ngừng dùng. Mỗi lần thay đổi cần xác định **nội dung chính xác, môi trường áp dụng, bằng chứng kiểm thử, quyền phê duyệt, khả năng rollback và chính sách dọn dẹp**, để tiết kiệm tài nguyên mà không phá khả năng vận hành và khôi phục.
