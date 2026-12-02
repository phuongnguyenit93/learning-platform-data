# Alibaba Cloud Container Registry và kho image riêng cho ACK

## 1. Bối cảnh và mục tiêu

Một ứng dụng thương mại điện tử viết bằng Spring Boot được đóng gói thành container và triển khai lên **Alibaba Cloud Container Service for Kubernetes (ACK)**. Mỗi khi có phiên bản mới, pipeline build tạo container image, đưa image vào một registry để nhiều worker node của ACK tải về và chạy Pod. Nếu image nằm trong kho công khai không được kiểm soát, tổ chức có thể gặp rủi ro lộ mã nguồn, lộ thông tin cấu hình, image bị thay thế hoặc không thể pull khi deploy. Giải pháp là sử dụng **Alibaba Cloud Container Registry (ACR)** cùng cơ chế xác thực, kiểm soát mạng và vòng đời image.

Bài học **“Alibaba Cloud Container Registry và kho image riêng”** thuộc chương **Nền tảng container ACK** trong mô-đun **CLOUD_PROVIDERS_ALIBABA**. Kiến thức ở đây liên kết với ECS/VPC, RAM/STS, OSS, container, CI/CD, quản lý secret, theo dõi ứng dụng và tối ưu chi phí của toàn bộ hệ thống Alibaba Cloud.

Sau bài này, người học có thể:

1. Giải thích registry, image, repository, namespace, tag, digest và cách chúng liên quan đến ACK.
2. Phân biệt **ACR Personal Edition** và **Enterprise Edition**, chọn theo yêu cầu SLA, bảo mật, phân phối và ngân sách.
3. Tạo namespace/repository **private**, xác định chính xác registry endpoint, thực hiện Docker build/tag/login/push/pull.
4. Cấu hình Pod/Deployment trên ACK kéo private image bằng **imagePullSecrets** hoặc **aliyun-acr-credential-helper** khi đủ điều kiện.
5. Thiết kế mạng **VPC/private endpoint** cho môi trường production, tách luồng CI push và ACK pull.
6. Dùng image **digest** và quy trình CI/CD để bảo đảm phiên bản triển khai có thể truy xuất, rollback và kiểm toán.
7. Thiết kế quyền RAM, credentials, quét lỗ hổng, retention, replication, audit và chiến lược dự phòng.
8. Chẩn đoán **ImagePullBackOff**, **ErrImagePull**, 401/403, DNS, VPC access, tên image và quota.
9. Lập kế hoạch một bài thực hành an toàn có kiểm soát chi phí và thu hồi tài nguyên.

## 2. ACR nằm ở đâu trong kiến trúc ACK?

**Container Registry** là dịch vụ lưu trữ, quản lý và phân phối artifact tuân theo hệ sinh thái container, đặc biệt là **OCI/Docker images**. ACR không phải runtime để chạy container: **ACK/Kubernetes** quản lý Pod và Node; registry cung cấp nội dung image để runtime tải về khi tạo Pod.

~~~mermaid
flowchart LR
    DEV["Developer\nGit commit"] --> CI["CI/CD\nbuild, test, scan"]
    CI -->|"docker push"| ACR["Alibaba Cloud Container Registry\nprivate namespace/repository"]
    ACR -->|"image pull"| NODE["ACK worker node\ncontainer runtime"]
    NODE --> POD["Pod: shop-api"]
    POD --> DB["RDS / Redis"]
    POD --> OSS["OSS"]
    OBS["Logs / CloudMonitor\nsecurity, audit"] -.-> CI
    OBS -.-> ACR
    OBS -.-> POD
~~~

Trong một pipeline thường có **hai nhóm client**:

- **Build/push client**: máy developer hoặc CI runner có quyền push image, thường cần quyền ghi vào một số repository cụ thể.
- **Run/pull client**: worker node/pod của ACK có quyền pull image để chạy; không cần quyền push hoặc delete.

Khi Deployment yêu cầu image mới, Kubernetes scheduler chọn node phù hợp; kubelet/container runtime trên node lấy image nếu chưa có hoặc theo **imagePullPolicy**. Sau khi Pod chạy, registry không phục vụ từng request HTTP của ứng dụng; RDS, OSS, Service/Ingress và các dependency vẫn hoạt động độc lập.

### 2.1. ACR khác OSS và khác code repository

| Dịch vụ/khái niệm | Chứa gì? | Mục đích |
|---|---|---|
| Git repository | Source code, Dockerfile, manifest IaC | Quản lý thay đổi và review |
| Container Registry ACR | Container image, OCI artifact, Helm chart được hỗ trợ | Phân phối binary artifact đã build |
| OSS bucket | Object dữ liệu tùy ý, ảnh upload, log, backup | Lưu dữ liệu ứng dụng và file |
| ACK cluster | Pods, Deployments, Services, Jobs | Thực thi workload |
| CI/CD | Build/test/scan/tag/push/deploy | Tự động hóa release |
| RAM/STS | Danh tính và quyền trên Alibaba Cloud | Quy định ai có thể quản lý/pull/push |

ACR Enterprise Edition có hạ tầng lưu trữ phục vụ registry và phụ thuộc việc kích hoạt OSS theo hướng dẫn sản phẩm, nhưng **không nên tự thao tác/xóa dữ liệu image bằng cách quản lý một OSS bucket riêng** trừ khi tài liệu chức năng quy định. Việc xóa image, version, repository phải thực hiện theo vòng đời của ACR.

### 2.2. Tại sao gọi là “kho image riêng”?

**Private repository** chỉ cho principal được ủy quyền pull/push. Không đồng nghĩa dữ liệu hoàn toàn an toàn nếu tổ chức làm lộ registry password, cấp RAM policy quá rộng hoặc đặt image chứa API key, private key hay file cấu hình production.

**Public repository** có thể cho người khác pull theo khả năng của edition và cấu hình anonymous access; không phù hợp với ứng dụng nghiệp vụ nội bộ. Với ACR Enterprise, repository public không mặc nhiên đồng nghĩa anonymous pull được bật ở cấp instance. Luôn kiểm tra cả loại repository, quyền truy cập và cài đặt instance.

## 3. Cấu trúc tên image: Registry → Namespace → Repository → Tag/Digest

Với ACR, cấu trúc tham chiếu image thường là:

~~~text
<registry-endpoint>/<namespace>/<repository>:<tag>

Ví dụ minh họa Enterprise Edition:
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api:1.4.2

Cùng image nhưng định danh bằng digest:
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api@sha256:<DIGEST>
~~~

**Đây là endpoint mẫu, không phải hostname đã được cấp**. Khi thực hành phải sao chép domain thật từ **ACR Console → Instance → Access Control/Repository** để tránh dùng nhầm endpoint.

| Thành phần | Vai trò | Quy tắc đặt tên gợi ý |
|---|---|---|
| ACR instance | Đơn vị dịch vụ registry, edition/region/network | shop-registry-prod |
| Namespace | Nhóm repositories theo tổ chức/team | shop, data-team |
| Repository | Tập image cùng ứng dụng | shop-api, image-worker |
| Tag | Nhãn có thể trỏ tới image version | v1.4.2, commit-9fa121 |
| Digest | Định danh nội dung manifest/image theo SHA-256 | sha256:... |
| Artifact | Image, Helm chart/OCI artifact nếu edition hỗ trợ | shop-api image hoặc shop-chart |

ACR **Personal Edition** truyền thống thường dùng hostname dạng **registry.<region-id>.aliyuncs.com**; **Enterprise Edition** dùng hostname có tên instance và **.cr.aliyuncs.com**. Với Personal Edition tạo mới từ tháng 09/2024, hệ thống có thể cấp **endpoint riêng theo region**, không nên tự xây dựng hostname từ mẫu cũ. **Luôn lấy địa chỉ từ Console của instance thực tế**.

### 3.1. Tag khác digest như thế nào?

Một **tag** là tên logic có thể trỏ tới image manifest khác sau một lần push mới (nếu kho cho phép ghi đè). Ví dụ **shop-api:prod** hôm nay trỏ digest A, ngày mai có thể trỏ digest B. Cùng manifest có thể mang nhiều tag.

Một **digest** đại diện nội dung được hash. Deploy bằng **image@sha256:...** giúp giữ đúng phiên bản đã build; chỉ đổi image khi manifest tham chiếu đổi. Tuy nhiên digest không chứng minh image an toàn hoặc nguồn build đáng tin nếu pipeline và chữ ký artifact không được xác minh.

**Không dùng latest cho production** như cơ chế release duy nhất. Dùng semantic version hoặc commit SHA có nguồn gốc và lưu lại digest; sau khi kiểm thử, triển khai theo digest hoặc áp dụng tag-immutability được sản phẩm hỗ trợ.

### 3.2. Tag immutability và bảo vệ release

ACR Enterprise Edition có cấu hình **Immutable Image Tags** trong repository. Một tùy chọn được tài liệu mô tả là ngăn overwrite các tag khác **latest**. Vì vậy:

- Bật immutability khi muốn bảo đảm tag release không bị đổi.
- Không giả định tag **latest** cũng bất biến khi dùng tùy chọn loại trừ này.
- Cấm pipeline đẩy lại cùng version release nếu không có lý do và quy trình rõ ràng.
- Kiểm tra việc dọn tag có thể ảnh hưởng reference/manifest và rollback; không xóa version đang được Pod dùng hoặc cần khôi phục.

## 4. Chọn Personal hay Enterprise Edition?

Tài liệu sản phẩm năm 2026 mô tả ACR có **Personal Edition** và **Enterprise Edition** với các cấp hiệu năng/khả dụng. Quyết định edition dựa trên mức độ quan trọng của dịch vụ, không dựa vào cảm giác “miễn phí tốt hơn”.

| Tiêu chí | Personal Edition | Enterprise Basic | Enterprise Advanced |
|---|---|---|---|
| Người dùng mục tiêu | Cá nhân, học tập, thử nghiệm | Team production | Production lớn, nhu cầu cao hơn |
| Nền tảng | Tài nguyên chia sẻ | Instance chuyên biệt | Instance chuyên biệt |
| SLA | **Không có** | **99,95%** theo điều kiện SLA | **99,95%** theo điều kiện SLA |
| Namespace quota tham khảo | **3** | **15** | **50** |
| Image repositories quota tham khảo | Giới hạn Personal, thường **300** | Tham khảo **1.000** | Tham khảo **5.000** |
| Hiệu năng image pull | Không bảo đảm | Pull QPS có giới hạn/cap theo tier | Giới hạn lớn hơn Basic |
| Network, security, distribution | Tính năng cơ bản, có giới hạn | Private VPC, kiểm soát, phân phối enterprise | Tăng quota/khả năng và tính năng enterprise |
| Chi phí | Miễn phí trong điều kiện Personal | Thuê instance theo gói | Chi phí cao hơn tùy cấu hình |

Các quota, SLA, giá, vùng hỗ trợ và tên tier ở bảng trên là **định hướng theo tài liệu tại thời điểm viết**. Khi đặt mua cần xem **bảng Specifications/Billing hiện hành và Console**. Không mặc định mọi Enterprise tier có tất cả tính năng security, signing, replication và scan trong một mức phí cố định.

### 4.1. Điều kiện đặc biệt với Personal Edition

- Dành cho **người dùng cá nhân**, không phù hợp một production workload cần SLA.
- Instance Personal mới có **ràng buộc vùng** và endpoint riêng theo cơ chế cập nhật từ 09/2024.
- Có giới hạn số instance, namespace, repositories, build/concurrency và không bảo đảm pull QPS.
- **Không hỗ trợ các API quản trị ACR tương tự Enterprise** theo mô tả tính năng; không tự thiết kế automation production phụ thuộc API Personal.
- Chế độ mạng **classic network** của ACR Personal đã dừng từ **10/02/2025**; dùng VPC hoặc Internet endpoint hiện còn hỗ trợ theo đúng instance.
- Khi nâng từ Personal lên Enterprise, cần **migrate images** và cập nhật image registry domain trong manifest/pipeline hoặc dùng cơ chế tương thích có điều kiện được sản phẩm hỗ trợ.

### 4.2. Quyết định thực tế

Một developer thử build một image cá nhân và chạy một Pod trong sandbox có thể chọn **Personal Edition nếu đủ điều kiện tạo instance**. Nhưng một dịch vụ thương mại điện tử dùng ACK ở production, cần pull liên tục trong rolling deployment, quét image, kiểm soát VPC và hỗ trợ SLA nên đánh giá **Enterprise Edition**.

**Không coi ACR Enterprise là giải pháp bảo đảm 100% deployment thành công**: vẫn phải giải quyết đúng IAM, networking, node disk, image size, image reference và Kubernetes rollout.
## 5. Chuẩn bị quyền, mạng và dữ liệu trước khi tạo kho riêng

Một ACR private repository chỉ sử dụng được khi **đồng thời** thỏa các điều kiện: registry tồn tại và reachable, client xác thực đúng, principal được cấp pull/push, image reference đúng và ACK node có khả năng chạy image.

### 5.1. Checklist phụ thuộc

| Thành phần | Cần chuẩn bị | Nếu thiếu |
|---|---|---|
| Alibaba Cloud account | Owner, phương thức thanh toán, RAM users/roles | Không thể tạo hoặc quản lý ACR |
| ACR instance | Đúng edition, region, tier, quota | Không có endpoint hoặc hết pull capacity |
| Namespace/repository | Tên và kiểu **Private** | Push/pull không đúng path hoặc không được phép |
| Access credentials | Username/password registry hoặc token/helper hỗ trợ | 401 Unauthorized |
| RAM permission | Quyền quản trị, push/pull đúng phạm vi | AccessDenied/403 |
| Network | Internet whitelist hoặc VPC binding/DNS | DNS timeout, connection refused, EOF |
| Build environment | Docker/BuildKit/OCI client, quyền build | Không tạo/tag/push image được |
| ACK | Cluster, node pool, namespace, workload identity/Secret | ImagePullBackOff khi deploy |
| Observability | Audit, log, dashboard và alert | Khó phân biệt auth và network |
| Budget | Enterprise subscription, PrivateZone, network/egress và cluster | Bất ngờ về phí vận hành |

### 5.2. Ba lớp quyền khác nhau

1. **Alibaba Cloud RAM:** ai được tạo/xem/sửa ACR, quản lý instance, namespace, repository và vai trò được phép pull/push khi dùng cơ chế phù hợp.
2. **Registry authentication/authorization:** Docker/OCI client dùng username/password, temporary token hoặc cơ chế credential helper được hỗ trợ để truy cập registry endpoint. Mật khẩu đăng nhập image repository **không phải** mật khẩu console Alibaba Cloud.
3. **Kubernetes RBAC:** ai được tạo Deployment, Secret, ServiceAccount trong ACK namespace. Kubernetes RBAC không tự cấp quyền truy cập ACR registry.

**Ví dụ phân tách nhiệm vụ:**

| Danh tính | Quyền cần | Không nên có |
|---|---|---|
| Platform admin | Quản trị ACR instance, VPC, retention | Tự ý cấp quyền toàn bộ cho mọi ứng dụng |
| CI build role | Push vào repository shop-api được chỉ định | Delete repo, quản lý toàn bộ instance nếu không cần |
| ACK image pull identity | Pull image trong đúng kho | Push/delete hoặc truy cập secret ứng dụng |
| Developer | Build thử nghiệm, push vào dev repo theo policy | Push đè image production |
| Security/auditor | Đọc metadata/scan/audit cần thiết | Thay image hoặc lấy credential của CI |

Không lưu **AccessKey** hoặc registry password trong Dockerfile, image layers, Kubernetes ConfigMap, code repository hay log pipeline. Với CI/CD, ưu tiên secret manager, ephemeral credentials, quyền tối thiểu và kế hoạch xoay vòng.

## 6. Mạng giữa CI, ACR và ACK: private và public endpoints

### 6.1. Hai đường đi cần thiết kế độc lập

~~~mermaid
flowchart TB
    EXT["CI runner ngoài Alibaba Cloud"] -->|"HTTPS:443\npublic access đã allowlist"| PUBLIC["ACR Internet endpoint"]
    CI["CI runner trong VPC"] -->|"HTTPS:443\nVPC endpoint"| PRIV["ACR VPC endpoint"]
    NODE["ACK nodes trong VPC"] -->|"HTTPS:443\nVPC endpoint"| PRIV
    PUBLIC --> REG["ACR Enterprise instance\nPrivate repositories"]
    PRIV --> REG
    REG --> STORE["Managed artifact storage"]
~~~

- **CI runner bên ngoài VPC** thường dùng public endpoint và Internet ACL hoặc kênh mạng riêng được thiết kế trước.
- **ACK nodes trong VPC** nên dùng VPC endpoint nếu region, edition và VPC binding đáp ứng điều kiện.
- Có thể dùng các endpoint khác nhau cho push và pull nhưng phải bảo đảm **cùng một image repository/digest**, tránh vô tình push sang instance/region khác.

### 6.2. ACR Enterprise mặc định chặn truy cập mạng

Theo tài liệu mạng năm 2026, Enterprise Edition instance mới **không mở inbound access mặc định**. Phải cấu hình một hoặc cả hai hình thức:

- **VPC access control:** liên kết ACR với VPC/vSwitch cùng region. ACR dùng **Alibaba Cloud DNS PrivateZone** để phân giải domain VPC tới IP nội bộ. Một VPC binding sử dụng IP trong vSwitch, vì vậy cần còn địa chỉ và quota VPC access. **PrivateZone có thể phát sinh phí**, và quyền thêm VPC có thể cần mua quota riêng.
- **Internet access control:** bật public access và thêm IP/CIDR được phép trong whitelist. Không tùy tiện đặt **0.0.0.0/0** hoặc mở toàn Internet để chữa lỗi CI pull.

Một hệ thống production thường ưu tiên **VPC-only pull cho ACK**; pipeline chạy trong VPC hoặc sử dụng runner có đường kết nối đã kiểm soát. Nếu muốn tắt public access sau chuyển đổi, xác minh trước mọi CI runner và đối tác đã có đường mới.

### 6.3. Domain VPC và DNS

Enterprise Edition có thể dùng domain dạng:

~~~text
Public endpoint (minh họa):
team-registry.ap-southeast-1.cr.aliyuncs.com

VPC endpoint (minh họa):
team-registry-vpc.ap-southeast-1.cr.aliyuncs.com
~~~

**Không tự ghép chuỗi ở production**: lấy endpoint được cấp trên Console. Khi bind VPC, ACR quản lý PrivateZone zone liên quan; **không sửa/xóa zone DNS do ACR tạo** vì có thể khiến node mất khả năng pull.

Các lỗi hay gặp:

- Node thuộc VPC chưa bind hoặc sai region → không phân giải registry VPC endpoint.
- DNS resolver trong Pod/node bị cấu hình sai → pull không tìm thấy domain.
- CI runner ngoài VPC dùng VPC endpoint → không route được.
- Public endpoint chưa mở whitelist với IP egress thực của CI → timeout/403 tùy đường đi.
- VPC quota bằng 0 hoặc hết địa chỉ vSwitch → bind không thành công.

**Lưu ý:** DNS của image pull thường cần hoạt động trên **node/container runtime**. Kiểm tra DNS từ một Pod bất kỳ có thể hữu ích nhưng chưa thay thế kiểm tra đường DNS thực của node khi kubelet đang kéo image.

### 6.4. Cross-region hoặc cross-account

Nếu ACK cluster và ACR nằm ở hai account/VPC khác nhau, cần **cả connectivity và authorization**. Khả năng kết nối có thể qua Internet với allowlist, VPC peering, CEN/Transit Router hoặc giải pháp mạng được sản phẩm hỗ trợ. Phải xử lý DNS, routing hai chiều, firewall, quota và chi phí truyền tải.

Không giải quyết bằng cách cho mọi account pull public image nếu image chứa tài sản nội bộ. Với cross-account Enterprise Edition, cân nhắc **RRSA và credential-helper** để cấp quyền theo workload; nếu không đủ điều kiện, dùng Secret an toàn với vòng đời credential rõ ràng.

## 7. Tạo kho image private trong ACR Console

Thao tác minh họa theo giao diện ACR Console hiện hành:

1. Chọn **region** muốn triển khai. Với ACK production, ưu tiên ACR cùng region và có kết nối VPC ổn định.
2. Vào **Container Registry → Instances**.
3. Nếu dùng production, tạo **ACR Enterprise Edition instance** với tier, số lượng namespace/repo và tính năng được duyệt; kích hoạt OSS theo điều kiện dịch vụ.
4. Vào instance vừa tạo, cấu hình **Access Control**: bind VPC/vSwitch, đợi trạng thái Running; nếu cần public access, tạo Internet whitelist cho CI.
5. Trong instance, chọn **Repository → Namespace → Create Namespace**, ví dụ **shop**. Xác định có tự tạo repository khi push hay không.
6. Chọn **Repository → Repositories → Create Repository**, đặt tên **shop-api**, chọn visibility **Private**; cấu hình tự động build, immutable tags và các rule khác nếu đáp ứng yêu cầu.
7. Thiết lập **access credentials** hoặc cơ chế xác thực được hỗ trợ cho bên build/push. Mật khẩu image repository tách biệt với password console.
8. Lấy **exact registry address**, username, namespace/repository path từ Console; không tự suy ra host.
9. Phân quyền cho CI và ACK pull identity, xác nhận chỉ có quyền cần thiết.
10. Thử pull/push image không nhạy cảm để xác minh network, credentials và repository.

### 7.1. Namespace và repository cần quy hoạch trước

Một quy ước thực tế:

~~~text
ACR instance: shop-registry-prod
Namespace: commerce
Repositories:
  - shop-api
  - admin-api
  - image-worker
  - order-worker

Tags trong shop-api:
  - 1.4.2
  - commit-9fa121
  - release-20261129
~~~

**Không dùng namespace ACK và namespace ACR như cùng một đối tượng.** Kubernetes namespace **commerce-prod** là phạm vi tài nguyên cluster; ACR namespace **commerce** nhóm các repository image. Chúng có thể mang tên giống nhau nhưng không tự liên kết quyền.

Tài liệu ACR khuyến nghị nhóm các repositories của cùng tổ chức/team thành một namespace. Với doanh nghiệp lớn, có thể tách namespace theo team hoặc boundary quyền, và dùng registry instance riêng theo môi trường (dev/prod) để giảm nguy cơ CI thử nghiệm ghi đè image production.

### 7.2. Chọn chế độ tự tạo repository

Bật **Automatically Create Repository** giúp developer push một image vào repository chưa có mà không cần tạo trước. Tuy nhiên trong production:

- CI có quyền push quá rộng có thể tạo repositories không được phê duyệt.
- Namespace/repository auto-created có thể có visibility hoặc cấu hình immutability khác kỳ vọng.
- Artifact không được gắn owner, retention hoặc scanning policy.

Đối với hệ thống cần quản trị chặt, ưu tiên **tạo repository có kiểm soát**, đặt mặc định **Private** và quản lý thay đổi qua quy trình platform.

## 8. Đóng gói ứng dụng và đẩy image lên ACR

Giả sử mã Spring Boot đã build thành **target/shop-api.jar**. Dockerfile sau là mẫu đơn giản để tập trung vào registry, không phải Dockerfile production hoàn chỉnh cho mọi ứng dụng.

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /opt/shop

# Jar đã được build và kiểm thử trong CI.
COPY target/shop-api.jar app.jar

# Chạy không dùng root nếu filesystem/app cho phép.
USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/opt/shop/app.jar"]
~~~

Trong môi trường thực tế, cần kiểm tra JDK version, image digest, license, CVE, filesystem permission, runtime flags, memory limit và sức khỏe ứng dụng. Không copy **application-prod.yml** chứa password hoặc file **.env** vào image. Secret chạy runtime phải được cấp qua cơ chế secret an toàn.

### 8.1. Build, tag và push

Ví dụ các lệnh trên máy **có Docker** và được phép push:

~~~bash
# Các biến là ví dụ, điền giá trị từ Console của ACR instance.
REGISTRY="team-registry.ap-southeast-1.cr.aliyuncs.com"
NAMESPACE="shop"
REPOSITORY="shop-api"
TAG="1.4.2"

# Không tự dựng endpoint registry từ những biến này.
IMAGE="$REGISTRY/$NAMESPACE/$REPOSITORY:$TAG"

# Tạo image từ Dockerfile.
docker build -t shop-api:1.4.2 .

# Gắn nhãn đích ACR; image chưa truyền đi cho tới khi push.
docker tag shop-api:1.4.2 "$IMAGE"

# Username/password cần được lấy an toàn từ secret manager ở môi trường build.
printf '%s' "$ACR_PASSWORD" |
  docker login "$REGISTRY" --username "$ACR_USER" --password-stdin

docker push "$IMAGE"
docker pull "$IMAGE"

# Xem image và digest Docker ghi nhận.
docker image inspect "$IMAGE" --format '{{json .RepoDigests}}'
~~~

**Chú ý:** biến **ACR_PASSWORD** và **ACR_USER** ở ví dụ phải được truyền từ môi trường/secret manager có kiểm soát. **--password-stdin** tránh ghi trực tiếp password vào tham số Docker login, nhưng không tự bảo vệ file **~/.docker/config.json**, biến môi trường hay CI logs. CI nên chạy cô lập và dọn credential sau job.

### 8.2. Chọn tag hoặc digest khi triển khai

~~~text
Image theo tag:
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api:1.4.2

Image theo digest (giả định):
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api@sha256:abcdef...
~~~

**Không ghi digest giả ngắn như trên vào manifest thật.** Digest SHA-256 đúng phải lấy từ bản image thực, đủ 64 chữ số hex sau sha256:. Khi cùng tag bị thay nội dung, rollout ở những node khác nhau có thể dùng image khác nhau nếu chính sách pull/cache và registry không được kiểm soát. Pin digest hoặc immutable tag giúp deploy nhất quán.

### 8.3. Kiểm tra thành công

Một lần **docker push** hoàn tất cần được kiểm tra ở các lớp:

1. Docker CLI không báo lỗi và tag có trong repository trên ACR Console.
2. Registry metadata hiển thị digest/size/architecture phù hợp.
3. Từ môi trường tương đương ACK node, **docker pull** hoặc container runtime pull được image theo endpoint đã chọn.
4. Image khởi động, có đúng entrypoint, cổng, quyền và health endpoint.
5. Quét bảo mật và kiểm tra nguồn gốc image trước khi promotion.

Không cho rằng image push thành công là đủ để ACK deploy thành công, vì ACK có các điều kiện mạng, credential, architecture và Pod scheduling khác.
## 9. Cho ACK kéo private image: hai phương pháp chính

Một **private image** trong ACR không thể được một node ACK kéo thành công chỉ vì tên image đúng. Kubelet/container runtime phải có credential hoặc helper được cấu hình hỗ trợ.

Có hai hướng triển khai:

1. **Kubernetes imagePullSecrets**: cơ chế chuẩn, hỗ trợ nhiều loại OCI registry; đội vận hành phải tạo/rotate Secret.
2. **aliyun-acr-credential-helper**: addon của Alibaba Cloud ACK giúp lấy và làm mới credential phục vụ image pull mà không phải khai báo password thủ công cho mỗi Pod; **có điều kiện edition, phiên bản cluster và ngày tạo instance**.

**Không cấu hình cả hai một cách tùy tiện cho cùng luồng**: tài liệu credential-helper của ACK lưu ý không hỗ trợ Pod tự chỉ định imagePullSecrets thủ công cho trường hợp helper áp dụng. Chọn một con đường rõ ràng và kiểm tra add-on hiện có.

### 9.1. Cách A — imagePullSecrets trong Kubernetes

Nếu chưa dùng credential-helper, tạo **Docker registry Secret** ở **cùng Kubernetes namespace với Deployment**:

~~~bash
# Namespace ACK dành cho ứng dụng; không phải ACR namespace.
kubectl create namespace shop-prod

# Minh họa cú pháp. KHÔNG đặt mật khẩu thật trong shell history.
# Trong production dùng secret manager, automation được bảo vệ hoặc
# công cụ đồng bộ Secret; tránh truyền password thật trên dòng lệnh.
kubectl -n shop-prod create secret docker-registry acr-pull \
  --docker-server="<ACR_REGISTRY_ENDPOINT>" \
  --docker-username="<ACR_USERNAME>" \
  --docker-password="<ACR_REGISTRY_PASSWORD>"

# Kiểm tra Secret tồn tại và đúng loại; không in nội dung Secret.
kubectl -n shop-prod get secret acr-pull -o jsonpath='{.type}'
~~~

Secret nên có type **kubernetes.io/dockerconfigjson** và registry hostname phải **khớp endpoint** trong trường image của workload. Nếu image dùng VPC endpoint nhưng Secret được tạo cho hostname public khác, authentication có thể không được runtime áp dụng đúng.

**Cảnh báo bảo mật:** lệnh có **--docker-password** như ví dụ có thể làm lộ password trong shell history hoặc danh sách process. Ví dụ chỉ dùng placeholder để giải thích cấu trúc; ở hệ thống thật nên dùng secret manager/external secret integration hoặc công cụ bootstrap không lộ mật khẩu, đồng thời bật **encryption at rest cho Kubernetes Secrets** nếu khả năng cluster hỗ trợ. Base64 trong Kubernetes Secret **không phải mã hóa**.

### 9.2. Khai báo imagePullSecrets ở Pod

Đây là Deployment minh họa sau khi Secret được tạo:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-prod
  labels:
    app: shop-api
spec:
  replicas: 2
  revisionHistoryLimit: 5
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
      imagePullSecrets:
        - name: acr-pull
      containers:
        - name: shop-api
          # Thay bằng digest đầy đủ trên ACR thật.
          image: team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api:1.4.2
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Điều kiện: ứng dụng phải có Spring Boot Actuator readiness/liveness endpoints đúng như đã khai báo; nếu không, probe sẽ lỗi. Các giá trị resources, replicas, timings là minh họa, phải đo theo workload. Trong thực tế nên triển khai bằng **digest bất biến** thay vì tag khi có pipeline release hoàn chỉnh.

Thực thi:

~~~bash
kubectl apply -f shop-api-deployment.yaml
kubectl -n shop-prod rollout status deployment/shop-api --timeout=300s
kubectl -n shop-prod get pods -l app=shop-api -o wide
kubectl -n shop-prod describe pod <POD_NAME>
~~~

Nếu dùng **ServiceAccount** thay vì imagePullSecrets trực tiếp, có thể gắn pull secret cho ServiceAccount tương ứng:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: shop-api-sa
  namespace: shop-prod
imagePullSecrets:
  - name: acr-pull
~~~

Khi đó Pod phải khai báo **serviceAccountName: shop-api-sa**; không tự động áp dụng cho mọi workload nếu chưa gắn ServiceAccount. Không nhầm ServiceAccount này với **RAM role**; Kubernetes ServiceAccount riêng không tạo quyền ACR nếu không có cấu hình helper/identity bổ sung.

### 9.3. Vì sao imagePullSecrets có chi phí vận hành?

- Docker registry password có thể hết hạn hoặc bị xoay, khiến Pod mới lỗi **ImagePullBackOff** dù các Pod cũ vẫn đang chạy.
- Secret phải nằm đúng Kubernetes namespace, không thể dùng Secret từ namespace khác bằng tham chiếu trực tiếp.
- Phải kiểm soát quyền **get/list/watch Secret** theo Kubernetes RBAC, tránh để tất cả developer đọc private registry credentials.
- CI/CD hoặc quản trị viên cần quy trình rotate đồng thời credential gốc và Secret trong các namespace.
- Container runtime có thể cache image; Pod chạy ổn không chứng minh credential pull còn hợp lệ cho lần scale-out/rollout tiếp theo.

**Khuyến nghị:** dùng Secret có vòng đời/rotation rõ ràng hoặc addon passwordless phù hợp. Kiểm tra bằng một **Pod mới** khi cần xác minh thực sự có thể pull.

## 10. Cách B — aliyun-acr-credential-helper

### 10.1. Cơ chế

ACK cung cấp addon **aliyun-acr-credential-helper** theo phương thức **managed** hoặc **self-managed** (tùy loại/version cluster). Addon lấy temporary registry credentials theo quyền đã cấp và tự quản lý Secret phục vụ image pull, giảm thao tác quản trị fixed password.

~~~mermaid
sequenceDiagram
    participant ADMIN as Platform admin
    participant IAM as RAM / STS
    participant HELPER as aliyun-acr-credential-helper
    participant K8S as ACK Pod / kubelet
    participant ACR as ACR private registry

    ADMIN->>IAM: Cấp RAM role / policy cho helper
    ADMIN->>HELPER: Cài và cấu hình addon
    HELPER->>IAM: Lấy temporary credentials
    IAM-->>HELPER: Credential đủ quyền pull
    HELPER->>K8S: Tạo/cập nhật Secret liên quan
    K8S->>ACR: Pull image qua endpoint đúng
    ACR-->>K8S: OCI layers và manifest
    K8S-->>ADMIN: Pod Running (sau khi app healthy)
~~~

Addon quản lý credential **chứ không thay network**. Nếu ACK không truy cập được registry VPC endpoint hoặc RAM role không được phép, image pull vẫn thất bại.

### 10.2. Điều kiện hỗ trợ quan trọng năm 2026

Theo tài liệu ACK/ACR cập nhật:

| Điều kiện | Cần kiểm tra |
|---|---|
| **ACR Enterprise Edition** | Được hỗ trợ theo điều kiện tính năng |
| **ACR Personal Edition** | Passwordless helper chỉ hỗ trợ Personal instances tạo **trước hoặc vào 08/09/2024** |
| Personal tạo **từ 09/09/2024** | **Không dùng helper này**; chọn imagePullSecrets hoặc giải pháp được hỗ trợ |
| Managed helper | ACK managed, serverless hoặc Edge cluster version phù hợp (tài liệu nêu v1.22+) |
| Self-managed helper | ACK managed/dedicated với version phù hợp (tài liệu nêu v1.20+) |
| Cross-account | Cần network + role/trust/policy phù hợp |
| Network | VPC/public endpoint cùng DNS và ACL tương ứng |
| Kubernetes scope | Cấu hình watchNamespace và ServiceAccount được áp dụng |

Các version trong bảng là **mốc điều kiện theo tài liệu tham khảo**, không phải lời bảo đảm mọi cluster cùng version đều kích hoạt được helper. Phải xem add-on hiện có, phiên bản plugin và điều kiện trong ACK Console của cluster thực tế.

### 10.3. Cấu hình managed helper ở mức khái quát

1. Vào **ACK Console → Cluster → Add-ons** (vị trí có thể đổi), tìm **aliyun-acr-credential-helper**.
2. Xem cluster type/version và chọn phiên bản managed/self-managed được hỗ trợ; không cài đồng thời cả hai bản.
3. Xác minh ACR Enterprise Edition có VPC binding, hostname và điều kiện RAM permissions.
4. Chọn **watchNamespace** chỉ gồm namespace ứng dụng, chẳng hạn **shop-prod**, thay vì cho addon ảnh hưởng toàn cluster.
5. Chọn **ServiceAccount** đúng mà workload sử dụng; bảo đảm helper được áp dụng theo quy tắc.
6. Với cross-account, thiết lập **RRSA trust, role ARN, OIDC provider/role policy** theo hướng dẫn hiện hành.
7. Tạo Deployment chỉ định **serviceAccountName** nếu addon yêu cầu; **không thêm imagePullSecrets thủ công theo hướng dẫn helper**.
8. Tạo Pod mới, quan sát event, addon logs và xác nhận image pull thành công.
9. Theo dõi credential rotation và cập nhật phiên bản helper khi cần.

### 10.4. RRSA, worker RAM role và static AccessKey

| Cách cấp identity cho helper | Ưu điểm | Rủi ro |
|---|---|---|
| **RRSA (RAM Roles for Service Accounts)** | Quyền fine-grained theo workload/ServiceAccount, STS tạm | Cấu hình OIDC/trust/permission phức tạp hơn |
| **Worker RAM role** | Quản trị đơn giản hơn khi nhiều workloads cùng quyền | Quyền ở mức node/cluster dễ quá rộng |
| **RAM user AccessKey** | Dễ thử nghiệm ban đầu | Khóa dài hạn dễ lộ, phải rotate và bảo vệ |

Với production cross-account hoặc nhiều team, thường ưu tiên **RRSA** trong phạm vi được helper hỗ trợ. **Không đồng nhất RRSA của ứng dụng (truy cập OSS/RDS) với pull identity của helper**: cần kiểm tra chính xác component nào dùng role nào để gọi ACR.

### 10.5. Đề phòng thay đổi tên/endpoint

Nếu CI push image qua public hostname còn ACK pull qua VPC hostname, tham chiếu image trên Deployment phải là hostname **thực sự ACK có thể resolve và truy cập**. Addon cũng phải biết địa chỉ ACR tương ứng. Xác nhận cùng image digest đã đẩy lên ACR, tránh tạo bản sao tag trùng nhưng nội dung khác giữa registry instances.

## 11. Triển khai theo digest và kiểm soát rollout

### 11.1. Workflow khuyến nghị

~~~mermaid
flowchart LR
    COMMIT["Git commit + reviewed PR"] --> BUILD["CI build\nunit/integration tests"]
    BUILD --> SCAN["Image scan / SBOM / policy gate"]
    SCAN --> PUSH["Push private ACR"]
    PUSH --> DIGEST["Read digest\nstore build provenance"]
    DIGEST --> DEPLOY["Deploy ACK by digest"]
    DEPLOY --> VERIFY["Rollout status\nreadiness + smoke test"]
    VERIFY -->|PASS| PROMOTE["Mark release approved"]
    VERIFY -->|FAIL| ROLLBACK["Rollback to known-good digest"]
~~~

Cách này tránh dùng **latest** làm căn cứ triển khai. Một release record nên có:

| Trường | Giá trị mẫu |
|---|---|
| Source commit | 9fa121... |
| Build pipeline run | ci-20261129-1402 |
| Image repository | shop/shop-api |
| Tag dùng để truy xuất | 1.4.2 |
| **Image digest** | sha256:... (64 hex khi thực tế) |
| Base image digest | sha256:... |
| SBOM / scan result | Link report nội bộ |
| Release approval | Change ticket hoặc người duyệt |
| Kubernetes namespace | shop-prod |
| Deployment revision | Bản rollout trong ACK |
| Rollback reference | Digest trước đó đã chạy thành công |

### 11.2. Pull policy

| imagePullPolicy | Ý nghĩa | Lưu ý |
|---|---|---|
| **Always** | Kubelet kiểm tra registry khi tạo container | Không mặc định kéo lại toàn bộ layers nếu chúng đã cache |
| **IfNotPresent** | Chỉ pull khi image chưa có trên node | Rủi ro dùng tag đã cache nếu tag bị thay nội dung |
| **Never** | Chỉ dùng image sẵn trên node | Thường không phù hợp triển khai mới của ACK |

Khi image tag là **latest**, Kubernetes thường mặc định imagePullPolicy **Always** nếu không khai báo, nhưng việc đổi tag/chính sách sau khi object đã tạo có thể không thay đổi default hiện hữu như kỳ vọng. **Khai báo pull policy tường minh**; với production nên pin digest và kiểm tra rollout thực thay vì dựa vào latest.

### 11.3. Update/rollback

Sau khi CI lấy được digest thật, cập nhật manifest hoặc dùng lệnh triển khai có kiểm soát:

~~~bash
# Ví dụ minh họa: biến IMAGE_BY_DIGEST phải là
# registry/namespace/repo@sha256:<digest_64_hex> thật.
kubectl -n shop-prod set image deployment/shop-api \
  shop-api="$IMAGE_BY_DIGEST"

kubectl -n shop-prod rollout status deployment/shop-api --timeout=300s
kubectl -n shop-prod get deploy shop-api -o wide

# Khi có lỗi, có thể quay về revision trước đó nếu image còn truy cập được.
kubectl -n shop-prod rollout history deployment/shop-api
kubectl -n shop-prod rollout undo deployment/shop-api
~~~

**Rollout undo** phụ thuộc lịch sử revision và image cũ vẫn tồn tại. Nếu retention policy xóa digest cũ, Pod rollback không pull được. Nếu database migration không backward-compatible, rollback image chưa chắc khôi phục được ứng dụng: phải thiết kế schema migration/rollback riêng.

## 12. Quy trình CI/CD push image an toàn

Một pipeline chuẩn không nên để developer sửa tag image trong ACK bằng tay. Mỗi lần merge vào nhánh release:

1. Kiểm tra source code, dependency và secrets.
2. Build artifact ứng dụng, chạy unit/integration tests.
3. Build container image bằng Dockerfile đã review; pin base image nếu yêu cầu reproducibility.
4. Quét secret trong image và filesystem, tạo SBOM, scan CVE theo policy.
5. Login vào ACR bằng identity của CI có quyền push đúng repository, ưu tiên temporary credentials khi được hỗ trợ.
6. Push tag **commit SHA** hoặc version không trùng, không lạm dụng latest.
7. Xác minh digest trên ACR, lưu provenance và kết quả kiểm thử.
8. Promote digest đã được duyệt sang môi trường staging rồi production (có thể qua repository/instance riêng hoặc thay manifest).
9. Kiểm tra ACK rollout/readiness, health logs và business smoke tests.
10. Nếu có lỗi, rollback về digest đã ghi trong release record; rotate/thu hồi CI credentials khi nghi ngờ lộ.

### 12.1. Bảo vệ CI credential

- Không đặt fixed registry password trong Dockerfile, source code hoặc Jenkinsfile/GitHub workflow text.
- Nếu dùng CI runner self-hosted, giới hạn quyền truy cập máy và **~/.docker/config.json**.
- Dùng **--password-stdin** và mask secret trong logs; tránh debug in full environment.
- Chia credential theo môi trường và repository; không dùng quyền delete all chỉ để push.
- Không cho CI chạy từ fork/untrusted PR lấy secret production.
- Xem xét auto-rotate credentials, secret store và audit logs sau sự cố.
- Không đưa AccessKey vào image build arguments vì chúng có thể xuất hiện trong build history/layers.

### 12.2. Build một lần, deploy nhiều môi trường

Với sản phẩm cần tuân thủ chặt, nên **build một image đã qua kiểm thử rồi promotion cùng digest** qua staging và production. Không rebuild cùng commit riêng cho prod nếu mục tiêu là chạy **đúng artifact** đã test: dependency/base image có thể thay đổi giữa hai lần build và sinh digest khác.

Nếu môi trường dùng registry instance riêng, promotion có thể là **copy/replicate/import artifact** được sản phẩm hỗ trợ, kèm verify digest và scan. Tránh chỉ gắn cùng tag ở hai registry rồi coi nội dung giống nhau.
## 13. Bảo mật kho image và chuỗi cung ứng phần mềm

Một image private được pull bằng credential hợp lệ **chưa chắc an toàn**. Image có thể chứa CVE, binary độc hại, secret lộ, base image bị thay thế hoặc dependency không được kiểm soát. Vì vậy phải bảo vệ cả **nguồn tạo artifact → registry → deployment**.

### 13.1. Các lớp kiểm soát

| Lớp | Kiểm soát gợi ý | Kết quả cần chứng minh |
|---|---|---|
| Source code | Branch protection, code review, SAST, secret scanning | Không đưa mã chưa duyệt vào pipeline |
| Base image | Chọn nguồn tin cậy, pin digest, cập nhật bản vá | Có provenance cho image nền |
| Build | CI runner cô lập, giới hạn secret, không chạy privileged tùy tiện | Image không chứa credential hoặc công cụ thừa |
| Artifact | Digest, SBOM, chữ ký nếu giải pháp hỗ trợ | Biết image đã build từ commit nào |
| Registry | Private repository, RAM least privilege, VPC ACL | Chỉ nhóm hợp lệ có thể push/pull |
| Scan | Quét CVE/malware/license theo policy | Không promote image vượt ngưỡng rủi ro |
| Deploy | Allowed registries, digest allowlist, admission policy | ACK chỉ chạy artifact được phê duyệt |
| Runtime | Non-root, resource limits, network policy, secrets | Giảm hậu quả khi container bị tấn công |
| Audit | ACR/RAM/ActionTrail/SLS theo khả năng | Truy vết push, pull và policy changes |

**Alibaba Cloud Security Center** có khả năng kết nối nguồn image từ ACR và kiểm tra bảo mật trong phạm vi sản phẩm/phiên bản được hỗ trợ. Tài liệu năm 2026 nêu **quét image qua Security Center chỉ hỗ trợ ACR Enterprise Edition**, dù có thể đăng ký metadata từ cả Personal và Enterprise. Không mặc định gói ACR Enterprise đã bao gồm toàn bộ khả năng scan/malware analysis miễn phí; cần đối chiếu tính năng và chi phí Security Center.

### 13.2. Vì sao không dùng tag latest cho production?

Ví dụ một Deployment khai báo **shop-api:latest**. Vào thứ Hai tag chứa code đã kiểm thử; thứ Ba CI push image khác lên cùng tag. Hai Pod mới được tạo ở những thời điểm khác nhau có thể resolve tag thành hai digest khác nhau, tùy pull policy và cache. Khi xảy ra sự cố, không thể kết luận “đều chạy latest” là cùng version.

Biện pháp:

- Build image một lần, đặt tag theo **commit SHA hoặc version bất biến**.
- Lưu và kiểm tra **manifest digest** của image đã push.
- Ghi image reference theo digest trong release manifest nếu quy trình yêu cầu khả năng tái lập chặt.
- Bật **Immutable Image Tags** nếu tier/repository hỗ trợ, nhưng hiểu quy tắc áp dụng cho tag latest.
- Giữ image cũ trong retention period đủ để rollback; không xóa tự động các release vẫn đang chạy.

### 13.3. Quét lỗ hổng cần có chính sách ứng xử

Không chỉ bật scan rồi bỏ qua kết quả. Định nghĩa **policy gate** ví dụ:

1. Block release nếu có CVE critical có bản vá và ảnh hưởng gói thực sự được dùng.
2. Ghi exception có owner, deadline và risk acceptance khi chưa có bản vá.
3. Quét lại image tồn tại khi CVE database cập nhật; image “sạch hôm qua” có thể bị cảnh báo hôm nay.
4. Phân biệt CVE của OS package và ứng dụng; kiểm tra false positive/exploitability.
5. Thường xuyên **rebuild với base image đã cập nhật** và triển khai digest mới có kiểm chứng.
6. Theo dõi artifact/SBOM của cả production và rollback version.

Ví dụ lệnh quét hoặc tạo SBOM sẽ tùy công cụ như Trivy, Syft, Security Center và CI platform; phải dùng đúng phiên bản và phạm vi license. **ACR lưu artifact** không có nghĩa mọi tính năng ký và xác minh chữ ký đều tự bật trong ACK.

### 13.4. Chữ ký và admission policy

Một digest giúp biết nội dung artifact **không thay đổi**; chữ ký artifact và provenance giúp biết **ai/CI nào đã tạo và chấp thuận** image. Với môi trường kiểm soát cao, cân nhắc OCI signature/SBOM attestation qua giải pháp được ACR/ACK hỗ trợ và admission policy của Kubernetes.

Điều kiện thành công không phải chỉ là một file signature tồn tại trong registry; Pod deployment phải bị từ chối khi image **không có chữ ký hợp lệ**, **không thuộc allowlist registry** hoặc không đạt policy. Kiểm thử này trong staging trước khi áp dụng production để tránh khóa nhầm toàn bộ việc scale-out.

## 14. Vòng đời image: retention, cleanup và khả năng khôi phục

ACR repository có thể tăng dung lượng nhanh vì mỗi commit/release tạo tag và nhiều layers. Xóa thiếu kiểm soát lại khiến rolling update hoặc rollback thất bại do image cũ không còn.

### 14.1. Cần lưu lại những gì?

| Nhóm artifact | Chính sách gợi ý | Lý do |
|---|---|---|
| Production images đang được dùng | **Giữ** | Node mới vẫn cần pull khi scale-out |
| Một số release gần nhất | Giữ trong rollback window | Khôi phục khi rollout lỗi |
| Staging images đang test | Giữ đến khi test/promotion hoàn tất | Truy vết và so sánh kết quả |
| PR/feature branch image | TTL ngắn hơn khi không còn dùng | Giảm kho tích lũy |
| Vulnerable/compromised image | Quarantine/chặn deployment, giữ evidence nếu cần | Điều tra trước khi xóa |
| SBOM, signature, provenance | Theo yêu cầu audit và retention | Bằng chứng nguồn gốc artifact |
| OCI Helm charts | Giữ chart versions tương ứng release | Tái tạo manifest nếu rollback |

Khi một tag bị xóa, cần hiểu registry có thể vẫn lưu manifest/layer nếu còn reference khác; lượng storage được giải phóng phụ thuộc chính sách GC/retention của edition. Không dùng số lượng tag đã xóa để suy ra ngay tiền lưu trữ được giảm bao nhiêu.

### 14.2. Thiết kế retention có kiểm soát

1. Liệt kê digest đang chạy trong **ACK tất cả namespaces/clusters** liên quan.
2. Liệt kê digest cần cho rollback và disaster recovery.
3. Xây dựng rule giữ các version/release quan trọng, chỉ xóa artifact không còn dependency.
4. Thử retention ở repository staging; kiểm tra tác động đến tag immutability và policy.
5. Giám sát quota/dung lượng image, số repository và các bản duplicate.
6. Đặt owner phê duyệt trước khi xóa image production hoặc cả namespace/repository.
7. Giữ **manifest backup/release record** ngoài registry nếu cần khôi phục được quy trình.

**Xóa namespace hoặc repository có thể là thao tác không phục hồi** theo điều kiện sản phẩm. Không dùng lệnh xóa hàng loạt để “dọn” vì có thể ảnh hưởng nhiều dịch vụ dùng chung một registry.

### 14.3. Cross-region replication và phân phối

Một ACK cluster ở Singapore không nên luôn pull qua Internet từ image registry ở region xa nếu cần rollout nhanh, lưu lượng lớn và yêu cầu phục hồi. ACR Enterprise có khả năng replication/synchronization theo gói/tính năng được hỗ trợ để phân phối images giữa instances/regions.

~~~mermaid
flowchart LR
    CI["Trusted CI build"] --> SRC["ACR primary\nRegion A"]
    SRC -->|"replication/sync có cấu hình"| DST["ACR secondary\nRegion B"]
    SRC --> ACKA["ACK cluster\nRegion A"]
    DST --> ACKB["ACK cluster\nRegion B"]
    SRC -. "digest, release metadata" .-> AUD["Release inventory"]
    DST -. "verify digest" .-> AUD
~~~

**Replication không tự động là active-active deployment hoặc database DR**. Phải xác minh image digest, registry endpoint, pull permissions, DNS/VPC binding, quota và thời gian replica xuất hiện. Nếu ứng dụng kết nối RDS/OSS, khả năng DR còn phụ thuộc dữ liệu và mạng của các dịch vụ đó.

### 14.4. Migrate Personal → Enterprise

Khi một môi trường thử nghiệm phát triển thành production:

1. Tạo Enterprise instance phù hợp region, edition, VPC và quota.
2. Thiết lập namespace/repository/visibility và quyền trên đích.
3. Dùng **import/migration** tính năng ACR hoặc push lại image đã verify từ registry nguồn.
4. Kiểm tra **digest/architecture** của từng release và khả năng pull ở mạng ACK.
5. Đổi image registry endpoint trong Helm values/Deployment/IaC, không chỉ đổi tag.
6. Rollout staging, smoke test, rồi production có kế hoạch rollback.
7. Khi không còn cluster dùng Personal, thu hồi credential và cleanup có kiểm soát.

Alibaba Cloud có cơ chế **dùng Personal Edition domain để truy cập Enterprise** dành cho trường hợp được whitelisted, nhưng không nên coi là tính năng mặc định. Kế hoạch bình thường phải dự liệu **đổi hostname**.

## 15. ACR còn lưu Helm charts và OCI artifacts

Ngoài Docker image, ACR Enterprise có thể lưu **Helm charts và custom OCI artifacts** theo tính năng hiện hành. Điều này giúp nhóm platform quản lý cả container binary và gói triển khai bằng một hệ sinh thái artifact.

### 15.1. Đóng gói Helm chart vào ACR

Với **Helm 3.8+**, hỗ trợ OCI đã ổn định. Ví dụ khái niệm:

~~~bash
# Helm chart trong thư mục ./chart/shop-api
helm package ./chart/shop-api

# Registry host đúng theo ACR Console, không thêm https:// cho helm registry login.
helm registry login "$REGISTRY" --username "$ACR_USER"

# Giả sử chart version = 1.4.2 tạo shop-api-1.4.2.tgz.
helm push shop-api-1.4.2.tgz "oci://$REGISTRY/shop"

# ACK triển khai chart, sau đó image vẫn phải có quyền pull riêng.
helm upgrade --install shop-api \
  "oci://$REGISTRY/shop/shop-api" \
  --version 1.4.2 \
  --namespace shop-prod \
  --create-namespace
~~~

**Chú ý:** quyền pull chart khi chạy Helm CLI trên CI/operator **khác với quyền kubelet pull image sau khi Deployment được tạo**. Một lệnh Helm pull/install thành công không chứng minh imagePullSecrets hoặc credential-helper trong ACK đã hoạt động.

Các thao tác với OCI artifact khác có thể dùng client **ORAS** theo tài liệu. Không tự đẩy secrets hoặc dữ liệu khách hàng vào chart/artifact; artifact registry cũng có quyền và audit riêng.

### 15.2. Những điểm cần kiểm tra với Helm

- **Repository path** của Helm chart và image có thể khác; không mặc định cùng repo/tên tag.
- Chart version và app image version cần được quản lý tường minh trong values.
- Chart có thể chạy nhiều image sidecars/init containers: **tất cả** private image refs đều cần pull permissions.
- Nếu dùng chart digest/verification, ghi lại bằng chứng và đảm bảo client hỗ trợ đúng cú pháp.
- Không dùng Helm chart như một “hộp bí mật” chứa registry password; dùng cơ chế secret quản lý riêng.

## 16. Danh mục lỗi thường gặp khi ACK kéo image

| Triệu chứng | Lớp nguyên nhân | Hướng kiểm tra |
|---|---|---|
| **ErrImagePull / ImagePullBackOff** | Trạng thái Kubernetes tổng quát | Xem Events chi tiết, đừng chỉ đọc Pod phase |
| **401 Unauthorized** | Thiếu/sai registry credential | ImagePullSecret, helper, password/token expiry |
| **403 Forbidden** | Quyền không đủ hoặc network ACL chặn | IAM/repository ACL, Internet whitelist/VPC binding |
| **manifest unknown / not found** | Repository/tag/digest không tồn tại | Copy exact image ref từ ACR Console |
| **no such host / lookup timeout** | DNS, PrivateZone hoặc sai hostname | Kiểm tra từ node, bind VPC, domain public/VPC |
| **i/o timeout / connection refused** | Network, SG, route, Internet ACL | Kiểm tra HTTPS:443 và outbound network |
| **EOF khi push/pull** | VPC endpoint dùng sai mạng hoặc mất kết nối | So endpoint đúng VPC, DNS và quota VPC binding |
| **Secret not found** | Secret khác namespace/khác tên | Secret phải cùng namespace workload |
| **helper không tạo credential** | Instance/cluster unsupported hoặc role sai | Kiểm tra Personal creation date, add-on logs, RAM |
| **x509 certificate error** | TLS chain/hostname/trust store | Đúng hostname, CA và đồng hồ; không tắt TLS verify |
| **no matching manifest for architecture** | Image chỉ build amd64 nhưng node arm64 hoặc ngược lại | Build multi-arch hoặc chọn node architecture phù hợp |
| **failed to unpack layer / disk full** | Node ephemeral storage/image cache cạn | Kiểm tra disk usage, image GC và node capacity |
| **Pod Running nhưng app 503** | Ứng dụng/health/dependency lỗi | Đọc logs/probes/RDS, không tiếp tục sửa registry |
| **chỉ fail sau scale-out** | Node mới thiếu network/secret hoặc rate/pull limits | So node pool/zone, helper, ACR pull QPS |
| **rollback image không pull được** | Retention đã xóa digest/tag | Giữ known-good release images, sửa retention |
| **public repo vẫn yêu cầu login** | Enterprise instance chưa bật anonymous pull hoặc policy khác | Kiểm tra instance + repository access policy |

### 16.1. Quy trình chẩn đoán ImagePullBackOff

~~~bash
kubectl -n shop-prod get pods -l app=shop-api -o wide
kubectl -n shop-prod describe pod <POD_NAME>

# Xem các Event mới nhất liên quan Pod/namespace.
kubectl -n shop-prod get events --sort-by=.lastTimestamp

# Xác minh workload khai báo image và pull secret đúng.
kubectl -n shop-prod get deployment shop-api -o yaml

# Chỉ kiểm tra metadata Secret; KHÔNG đọc/in .dockerconfigjson.
kubectl -n shop-prod get secret acr-pull \
  -o jsonpath='{.type}'
~~~

Sau đó phân loại:

1. **Event nói authentication failed / unauthorized:** kiểm tra credentials, expiration, Secret namespace hoặc helper role.
2. **Event nói cannot resolve / timeout:** kiểm tra registry hostname, VPC access, DNS PrivateZone và network từ node.
3. **Event nói image manifest unknown:** so exact repository path, tag/digest và architecture.
4. **Event nói disk/oom/unpack:** kiểm tra worker node storage/runtime.
5. **Pod đã pull thành công rồi nhưng CrashLoopBackOff:** chuyển sang điều tra ứng dụng, readiness, secret/config/RDS; **không còn là lỗi image pull**.

### 16.2. Kiểm tra mạng mà không làm lộ secret

Ví dụ chỉ kiểm tra DNS/TLS từ một máy trong **cùng VPC** với ACK node:

~~~bash
# Trên máy kiểm tra có quyền và network tương ứng.
nslookup team-registry-vpc.ap-southeast-1.cr.aliyuncs.com

# Endpoint /v2/ của OCI registry có thể trả 401 khi chưa auth;
# 401 ở đây đôi khi chứng minh network/TLS đã đến registry.
curl -Iv --connect-timeout 5 --max-time 15 \
  "https://team-registry-vpc.ap-southeast-1.cr.aliyuncs.com/v2/"
~~~

Nếu endpoint trả 401 trong bài kiểm tra chưa login, **không kết luận mạng lỗi**; cần so với 401 xảy ra trong **image pull có credential**. Không tắt SSL verification để “sửa nhanh” x509. Không chạy test bằng root quyền rộng trên production trừ khi có quy trình bảo trì.
## 17. Vận hành, giám sát và kiểm soát chi phí registry

### 17.1. Chỉ số cần theo dõi

| Nhóm | Chỉ số/tín hiệu | Mục đích |
|---|---|---|
| Image delivery | Pull/push success rate, HTTP 401/403/5xx | Phát hiện hỏng pipeline và xác thực |
| Registry performance | Pull QPS, latency, bytes transferred | Đánh giá khả năng scale-out |
| Network | DNS resolution, VPC endpoint health, Internet whitelist | Phân biệt lỗi mạng với lỗi IAM |
| Repository | Số namespace/repo/tag/digest, dung lượng artifact | Quota và retention |
| Build/release | CI build status, scan gate, provenance, release digest | Kiểm soát artifact được chạy |
| Security | Critical CVEs, image signature/approval failures | Không chạy image không đủ điều kiện |
| ACK deployment | ImagePullBackOff, ErrImagePull, rollout latency, unavailable replicas | Đo tác động tới người dùng |
| Audit | Credential rotation, RAM changes, repo visibility changes | Truy vết sự cố |
| Chi phí | Instance subscription, network/egress, add-ons, DNS PrivateZone | Kiểm soát ngân sách |
| DR | Replication lag, khả năng pull ở region dự phòng | Bảo đảm có thể phục hồi |

Theo dõi cả **một lần kéo image lạnh** khi tạo node mới, không chỉ Pod đã chạy trên node có image cache sẵn. Khi scale từ 2 lên 200 replicas, đồng thời pull image lớn có thể làm tăng tải registry, network, tốc độ khởi động và dung lượng node.

### 17.2. Chi phí ACR và chi phí liên quan

Tùy edition, có các hạng mục:

- **Personal Edition:** miễn phí theo phạm vi/quota dịch vụ, nhưng **không có SLA** và không phải lựa chọn production.
- **Enterprise Edition:** thường tính phí **subscription instance/tier**, cộng các chức năng hoặc quota mở rộng theo bảng giá.
- **VPC access quota/PrivateZone:** có thể có chi phí hoặc yêu cầu mua quota khi sử dụng VPC binding.
- **Internet/EIP/băng thông giữa region hoặc account:** phát sinh tùy kiến trúc và chính sách data transfer.
- **OSS/Storage/Security Center/SLS:** các dịch vụ phụ trợ hoặc tính năng quét, audit có thể tính phí riêng.
- **ACK/ECS/ECI:** số lượng node, ổ đĩa, network dùng khi pull và chạy Pod không biến mất chỉ vì ACR quản lý registry.

Để so sánh, lập dự toán:

\[
C_{\mathrm{release}} =
C_{\mathrm{ACR}}+
C_{\mathrm{VPC/DNS/network}}+
C_{\mathrm{scan/logging}}+
C_{\mathrm{ACK\ nodes}}+
C_{\mathrm{data\ transfer}}
\]

Đây là mô hình định tính, **không phải công thức đơn giá chính thức**. Hãy đối chiếu region, edition/tier, gói mua, số lượng pulls, layer cache, image size và bảng giá ngay trước khi đặt hàng. **Giữ image lớn và nhiều tag** còn ảnh hưởng tốc độ triển khai và lưu trữ, không chỉ phí.

### 17.3. Runbook xử lý sự cố cấp phát image

1. Xác nhận tầm ảnh hưởng: chỉ một Pod, một node pool, tất cả cluster hay chỉ CI push.
2. Tạm dừng rollout tự động nếu lỗi ảnh hưởng production.
3. Đọc Kubernetes Events, ACR health, audit, IAM và DNS/network; phân loại 401/403/404/timeout/architecture.
4. Giữ **known-good digest** và image cache trên node đang phục vụ; tránh xóa hàng loạt.
5. Nếu lỗi do credential, sửa quyền/rotate rồi thử Pod mới trong namespace thử nghiệm.
6. Nếu lỗi do registry network, khôi phục VPC binding/PrivateZone/ACL có kiểm soát; không mở toàn Internet.
7. Nếu registry ở một region không hoạt động, dùng registry replica đã verify và đổi image references theo quy trình DR.
8. Kiểm tra application readiness/rollout, error rate và capacity; đóng incident với nguyên nhân và phương án phòng ngừa.

## 18. Bài thực hành: kho image riêng ACR → ACK

**Đầu bài:** triển khai **shop-api** từ một image đã build vào ACK namespace **shop-lab**. Chọn **ACR Enterprise** trong sandbox có ngân sách hoặc **Personal Edition** khi tài khoản cá nhân đủ điều kiện; không tạo dịch vụ có phí nếu chưa được cấp quyền.

### 18.1. Phần A — Thiết kế

1. Chọn edition và giải thích vì sao nó phù hợp sandbox hoặc production.
2. Ghi region/zone ACK, VPC/vSwitch, registry endpoint public/VPC và chi phí/quota liên quan.
3. Xác định ACR namespace **shop**, repository **shop-api**, visibility **Private**.
4. Chọn quyền **push** riêng cho CI và **pull** riêng cho ACK, không dùng root account key.
5. Quyết định dùng **imagePullSecrets** hoặc **aliyun-acr-credential-helper** và giải thích điều kiện hỗ trợ.
6. Chọn tag version và cách lấy digest thực tế trước deployment.

**Sản phẩm cần nộp:** sơ đồ CI → ACR → ACK có luồng network/credential, bảng phân quyền và đánh giá chi phí.

### 18.2. Phần B — Push một image thử nghiệm

1. Kiểm tra Docker trên máy build, có Dockerfile và JAR mẫu hoặc một demo image không nhạy cảm.
2. Tạo ACR namespace/repo private trong tài khoản sandbox được giao.
3. Thiết lập network access cho CI: whitelist public IP nếu CI ở ngoài VPC hoặc VPC binding nếu CI ở trong VPC.
4. Build/tag image và login bằng password/token được cấp qua kênh an toàn.
5. Push image **shop-api:lab-001**; kiểm tra trên Console rằng image tồn tại.
6. Ghi digest thật, bytes, architecture và trạng thái scan nếu tính năng có sẵn.
7. Thử pull image từ môi trường có network tương đương ACK để tách lỗi registry khỏi lỗi Kubernetes.

**Ca kiểm thử âm tính:** thử truy cập private repo từ một client **không có credential** và ghi nhận bị từ chối; không mở public repository để vượt bài kiểm tra.

### 18.3. Phần C — Deploy trên ACK

1. Tạo namespace Kubernetes **shop-lab** và resource quota cơ bản theo ngân sách.
2. Nếu dùng **imagePullSecrets**, tạo Secret trong **shop-lab** rồi khai báo imagePullSecrets tại Pod/ServiceAccount; không ghi password thật trong manifest.
3. Nếu dùng **credential-helper**, xác nhận ACR/cluster version hỗ trợ, addon có quyền và chọn watchNamespace/ServiceAccount phù hợp.
4. Tạo Deployment 1 replica dùng đúng ACR hostname, image tag/digest, readiness probe và resource requests/limits.
5. Kiểm tra:

~~~bash
kubectl -n shop-lab get deploy,pods -o wide
kubectl -n shop-lab describe pod <POD_NAME>
kubectl -n shop-lab rollout status deployment/shop-api --timeout=300s
~~~

6. Nếu Pod vào **ImagePullBackOff**, ghi Event cụ thể và xử lý theo ma trận mục 16; không bỏ qua bằng cách đổi repo thành public.
7. Khi Pod Running và ready, ghi nhận image digest thực tế, app health và thời gian rollout.
8. Thử thay tag/release mới có digest khác, thực hiện rolling update, sau đó rollback về known-good digest.

**Bằng chứng:** ảnh hoặc log redacted về ACR private repository, namespace, digest, Pod Events, health/status, giới hạn quyền đã sử dụng. Không cung cấp registry password, RAM AccessKey hay token trong báo cáo.

### 18.4. Phần D — Kiểm tra tính tái lập

1. Tạo Pod mới hoặc dùng node khác trong sandbox để kiểm tra image pull khi không có cache.
2. Xoay credential thử nghiệm theo quy trình rồi xác minh Pod mới vẫn pull được sau cập nhật Secret/helper.
3. Thử sai image tag để quan sát **manifest unknown**; phục hồi image reference đúng.
4. Với Enterprise VPC, thử kiểm tra DNS endpoint từ máy trong VPC, ghi nhận đường truy cập private.
5. Xác minh CI chỉ có push vào repository được giao, ACK chỉ có pull.

**Không cố tình làm gián đoạn shared registry, xóa image production hay vô hiệu hóa PrivateZone trên VPC dùng chung.** Các ca lỗi phải diễn ra trong lab riêng, an toàn.

### 18.5. Phần E — Cleanup và billing

- Gỡ Deployment/Secret/ServiceAccount chỉ **thuộc lab**; không xóa Secret của team khác.
- Xóa tag/repository test nếu không còn dùng hoặc cần audit; kiểm tra retention trước khi xóa.
- Nếu chỉ dùng ACR Enterprise instance chung, **không release instance** để dọn một repository lab.
- Nếu tạo Enterprise instance riêng cho lab, cần xác nhận khoản phí subscription/quota và quyền hủy theo hợp đồng trước khi thu hồi.
- Kiểm tra EIP/public whitelist, quota VPC binding, DNS PrivateZone và tài nguyên phụ trợ được tạo riêng cho lab.
- Đối soát chi phí thực và ghi rõ tài nguyên nào còn tồn tại theo retention.

**Tiêu chí đạt:** có private repo, Docker push/pull thành công, ACK Pod có thể kéo đúng image, biết phân biệt 401/403/DNS/manifest, triển khai được bằng digest và có phương án credential rotation, rollback, cleanup.

## 19. Tình huống thực tế: ứng dụng bán hàng nhiều môi trường

Một doanh nghiệp có **dev, staging, production**, chạy ba ACK clusters trong hai region, CI tự động build và triển khai **shop-api**.

### 19.1. Kiến trúc đề xuất

~~~mermaid
flowchart TB
    GIT["Git + code review"] --> CI["Trusted CI runner"]
    CI -->|"Build once + scan + sign/provenance"| ACRP["ACR private origin registry"]
    ACRP -->|"Promote digest"| STAGE["ACK staging"]
    ACRP -->|"Promote digest đã duyệt"| PROD["ACK production Region A"]
    ACRP -->|"Replicate/copy artifact"| DR["ACR secondary Region B"]
    DR -->|"Verified digest"| ACKDR["ACK disaster recovery"]
    IAM["RAM / RRSA / helper"] -. "pull role" .-> PROD
    IAM -. "pull role" .-> ACKDR
    MON["CloudMonitor / SLS / audit"] -.-> ACRP
    MON -.-> PROD
    MON -.-> ACKDR
~~~

- CI chỉ push khi code/tests/scan đã đạt; không dùng registry admin password trong script.
- Production images là private, tag release immutable và digest được ghi vào deployment manifest.
- ACK nodes dùng VPC endpoint, addon credential-helper nếu edition/version hỗ trợ, namespace/ServiceAccount được giới hạn.
- Artifact được replicate/copy sang region dự phòng và so digest trước khi thay image reference.
- Image rollback được giữ theo retention; deployment schema/DB migration cũng cần chiến lược backward compatibility.
- Cảnh báo bao gồm lỗi image pull trên Pod mới, scan critical, registry credential expiry và chênh lệch replication.

### 19.2. Khi nào nên tách ACR instances?

**Một instance dùng chung nhiều môi trường** đơn giản và dễ reuse layers, nhưng tăng blast radius khi quyền admin/push bị sai hoặc quota registry bị dùng hết. **Tách registry** theo production/non-production hoặc từng khu vực có thể cải thiện isolation nhưng tăng phí, vận hành, image sync và quản lý credentials.

Chọn dựa trên IAM boundaries, compliance, quota, latency, budget và khả năng DR; không nhân bản registry chỉ vì tên môi trường khác nhau nếu quyền và rủi ro cho phép chia sẻ.

## 20. Câu hỏi tự đánh giá

1. ACR làm nhiệm vụ gì, ACK làm nhiệm vụ gì trong vòng đời Pod?
2. Vì sao private repository không đồng nghĩa image chắc chắn an toàn?
3. Personal Edition khác Enterprise Edition ở đối tượng sử dụng và SLA như thế nào?
4. Namespace của ACR có liên quan tự động tới Kubernetes namespace không?
5. Tag khác digest ở đặc điểm nào? Vì sao nên pin digest cho production?
6. Việc Docker push thành công có bảo đảm Pod ACK Running không? Tại sao?
7. Cần phân biệt những quyền nào giữa CI build runner và ACK node?
8. Vì sao ACR Enterprise cần cấu hình VPC hoặc Internet ACL trước khi push/pull?
9. Vai trò của DNS PrivateZone trong ACR VPC endpoint là gì?
10. Vì sao một CI runner ngoài VPC không thể mặc định truy cập VPC endpoint?
11. Secret imagePullSecrets phải đặt ở đâu? Có phải secret này đã được mã hóa chỉ vì Base64?
12. Khi nào dùng aliyun-acr-credential-helper? Personal Edition tạo sau 08/09/2024 có gì đặc biệt?
13. RRSA khác worker RAM role ở phạm vi cấp quyền và rủi ro như thế nào?
14. ImagePullBackOff là triệu chứng hay nguyên nhân gốc? Nên đọc thông tin ở đâu?
15. Nếu nhận 401 unauthorized, cần kiểm tra gì? Nếu no such host, cần kiểm tra gì?
16. Tại sao phải giữ một số digest release cũ dù repository có chính sách dọn rác?
17. Chữ ký OCI artifact và digest giải quyết hai câu hỏi khác nhau như thế nào?
18. Helm chart đã được pull thành công có chứng minh container image sẽ pull được không?
19. Những hạng mục phí nào ngoài giá ACR instance có thể tồn tại?
20. Khi DR sang region khác, ngoài image replication còn phải chuẩn bị gì?

**Gợi ý:** (1) ACR lưu/phân phối image, ACK chạy workload; (2) vẫn có CVE/secret/lỗi quyền; (3) Personal thử nghiệm không SLA, Enterprise có SLA/feature theo tier; (4) không; (5) tag có thể đổi, digest định danh nội dung; (6) không, phụ thuộc IAM/network/Pod readiness; (7) CI push tối thiểu, ACK pull tối thiểu; (8) Enterprise chặn network mặc định; (9) phân giải registry VPC domain; (10) không có route/DNS private; (11) cùng namespace, Base64 không mã hóa; (12) phụ thuộc edition/version, Personal mới không hỗ trợ helper; (13) RRSA theo workload, worker role chia quyền rộng hơn; (14) triệu chứng, đọc Events và describe Pod; (15) auth/Secret/role so với DNS/VPC; (16) rollback và scale-out vẫn cần pull; (17) digest xác định byte, chữ ký/provenance xác định nguồn tin cậy; (18) không; (19) VPC/PrivateZone, data transfer, scan, logging, ACK; (20) IAM, VPC, DNS, registry host, RDS/OSS dữ liệu và rollout.

## 21. Tài liệu chính thức Alibaba Cloud

Các liên kết sau dùng để đối chiếu tính năng, giới hạn và thao tác với phiên bản dịch vụ hiện hành. Console, quota, region và pricing có thể thay đổi; khi vận hành thật phải kiểm tra chính xác instance của tổ chức.

- [What is Container Registry?](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry) — vai trò ACR, edition và khả năng lưu artifact.
- [Differences between Personal and Enterprise editions](https://www.alibabacloud.com/help/en/acr/product-overview/differences-between-personal-edition-instances-and-enterprise-edition-instances) — SLA, quota, tính năng và điều kiện sản phẩm.
- [Container Registry concepts](https://www.alibabacloud.com/help/en/acr/product-overview/terms) — namespace/repository/tag và địa chỉ image.
- [Push and pull images with ACR Enterprise](https://www.alibabacloud.com/help/en/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images) — Docker login/tag/push, private repo, immutable tags.
- [Create Personal Edition instance](https://www.alibabacloud.com/help/en/acr/user-guide/create-a-container-registry-personal-edition-instance) — ràng buộc tài khoản, instance mới và region.
- [Personal Edition instance endpoint limits](https://www.alibabacloud.com/help/en/acr/user-guide/individual-edition-instance-independent-domain-name-capacity-limit) — endpoint Personal tạo sau 09/2024.
- [ACR network access control overview](https://www.alibabacloud.com/help/en/acr/user-guide/network-access-control-overview) — private/public access và default network restrictions.
- [Configure VPC access](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-over-vpcs) — PrivateZone, IP address, VPC quota và DNS.
- [Configure Internet whitelist](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-over-the-internet) — public access control.
- [ImagePullSecrets in ACK](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-applications) — Secret cùng namespace với workload.
- [aliyun-acr-credential-helper](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper) — phạm vi hỗ trợ và cách kéo image private không cần password quản lý thủ công.
- [Pull ACR images across accounts with password-free component](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts) — RRSA, RAM role và network.
- [Container Registry billing](https://www.alibabacloud.com/help/en/acr/product-overview/billing-description) — edition/instance và phí.
- [Security Center image repositories](https://www.alibabacloud.com/help/en/security-center/add-image-repositories-to-security-center) — giới hạn quét bảo mật.
- [Import Personal images to Enterprise](https://www.alibabacloud.com/help/en/acr/user-guide/import-a-personal-edition-instance-image-to-an-enterprise-edition-instance) — migration.
- [Push and pull Helm charts as OCI artifacts](https://www.alibabacloud.com/help/en/acr/user-guide/push-and-pull-chart-using-oci-product-form/) — Helm 3.8+ và OCI registry.
- [Custom OCI artifacts](https://www.alibabacloud.com/help/en/acr/user-guide/push-and-pull-are-taken-from-the-definition-oci-artifacts) — sử dụng ORAS trên ACR Enterprise.

**Kết luận:** ACR là điểm trung tâm của quy trình phát hành container image lên ACK, nhưng thành công đòi hỏi **repository private, identity đúng, endpoint reachable, digest đáng tin, policy CI/CD, cơ chế image pull, scan, retention và giám sát**. Với sản phẩm quan trọng, ưu tiên Enterprise Edition và mạng private phù hợp, đồng thời thiết kế rollback/DR dựa trên **artifact đã xác minh** thay vì phụ thuộc tag có thể thay đổi.
