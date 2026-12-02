# Lập kế hoạch cập nhật engine, base image và khởi động lại dịch vụ

Trong chương **Bảo trì tài nguyên và giữ môi trường thực hành ổn định**, việc cập nhật Docker Engine, base image và khởi động lại dịch vụ cần được xem như một thay đổi có kế hoạch. Engine chạy trên host và quản lý vòng đời container; base image là nền tảng filesystem, runtime và thư viện của ứng dụng; còn restart dịch vụ tác động trực tiếp tới request, job, kết nối và dữ liệu đang được xử lý. Nếu thực hiện các thay đổi này tùy hứng, hệ thống có thể gặp lỗi tương thích, downtime ngoài dự kiến hoặc không thể rollback.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách lập kế hoạch bảo trì theo từng lớp, kiểm tra tương thích, chuẩn bị dữ liệu và cấu hình, cập nhật có kiểm soát, restart theo thứ tự phụ thuộc, rồi xác minh và rollback khi cần.

Sau bài học, người học có thể:

- Phân biệt phạm vi ảnh hưởng của Docker Engine, base image và ứng dụng đang chạy.
- Lập inventory host, container, image, volume, network và plugin trước bảo trì.
- Kiểm tra compatibility giữa Engine, kernel, runtime, storage/network driver và workload.
- Chọn phiên bản Engine và base image theo chính sách hỗ trợ, bảo mật và kiểm thử.
- Xây dựng kế hoạch backup, maintenance window, thông báo và rollback.
- Rebuild, scan, test và phát hành image mới theo digest.
- Restart service theo dependency và giới hạn downtime.
- Bảo toàn volume, database và job đang xử lý trong quá trình cập nhật.
- Xác minh trạng thái sau bảo trì bằng health, log, event và metrics.

## 1. Ba lớp thay đổi cần lập kế hoạch riêng

Một đợt bảo trì container có thể bao gồm ba loại thay đổi:

| Lớp | Thành phần | Phạm vi ảnh hưởng chính |
|---|---|---|
| Container engine | Docker Engine, containerd, runc, plugin, daemon configuration | Host và tất cả container được quản lý trên host |
| Base image | OS image, runtime image, package và thư viện nền | Image được rebuild và container được tạo từ image mới |
| Dịch vụ ứng dụng | Container instance, process, connection, request, job | Workload cụ thể và dependency của nó |

Docker Engine update thường cần thao tác ở cấp host và có thể ảnh hưởng mọi container trên host. Base image update cần rebuild image ứng dụng và triển khai artifact mới. Restart service có thể chỉ thay thế một container instance nhưng vẫn tác động tới request và state đang chạy.

Không nên gộp cả ba thành một thao tác duy nhất nếu chưa có kiểm thử và kế hoạch rollback cho từng lớp. Khi thay đổi đồng thời, nếu service lỗi sẽ khó xác định nguyên nhân đến từ Engine, base image hay ứng dụng.

Một kế hoạch rõ ràng ghi riêng:

- Engine version trước và sau.
- Base image reference/digest trước và sau.
- Application image reference/digest trước và sau.
- Service/container sẽ restart.
- Thứ tự thực hiện và tiêu chí dừng.
- Người chịu trách nhiệm và cửa sổ bảo trì.

## 2. Xác định mục tiêu và phạm vi bảo trì

Trước khi chọn phiên bản, cần xác định lý do cập nhật:

- Vá lỗ hổng bảo mật trong Engine hoặc package nền.
- Hỗ trợ kernel, runtime hoặc kiến trúc mới.
- Sửa lỗi daemon, storage driver hoặc network behavior.
- Cập nhật runtime như Java, Node.js, Python hoặc Go.
- Nâng phiên bản thư viện hệ thống hoặc CA certificates.
- Chuẩn hóa image theo chính sách lifecycle của tổ chức.
- Giảm dung lượng image hoặc loại bỏ package không còn cần.

Mục tiêu quyết định phạm vi kiểm thử. Ví dụ, cập nhật Docker Engine có thể yêu cầu kiểm tra daemon, plugin, volume và network; cập nhật base image có thể yêu cầu integration test, TLS test, locale, timezone và native library test.

Ghi rõ workload nào nằm trong phạm vi:

- Production, staging, development hay môi trường lab.
- Một host hay một nhóm node.
- Một service hay toàn bộ project Compose.
- Workload stateless hay stateful.
- Service có yêu cầu uptime, RTO hoặc RPO cụ thể không.

Không bắt đầu bằng việc restart tất cả container. Trước hết xác định thành phần nào cần thay đổi và vì sao.

## 3. Lập inventory trước khi thay đổi

Inventory giúp biết host đang chạy gì và những thành phần nào có thể bị ảnh hưởng.

### Thông tin host và Engine

~~~bash
uname -a
docker version
docker info
docker compose version
docker buildx version
~~~

Các lệnh này cung cấp thông tin kernel, Docker Client/Server, storage driver, cgroup, runtime, network, plugin và Compose. Không chia sẻ toàn bộ output ra ngoài nếu có hostname, registry, proxy hoặc thông tin nội bộ; trích đúng trường cần thiết.

### Container và image

~~~bash
docker ps -a
docker image ls --digests
docker volume ls
docker network ls
~~~

Ghi lại:

- Container ID, tên, trạng thái, restart policy.
- Image tag và digest đang dùng.
- Port mapping và network attachment cần thiết.
- Named volume và bind mount.
- Resource limits như memory, CPU và PIDs.
- Healthcheck và stop timeout.

### Compose project

~~~bash
docker compose ps --all
docker compose images
~~~

Compose có thể quản lý nhiều service phụ thuộc nhau. Ghi lại dependency, replica, profile và volume dùng chung. Cấu hình Compose đã resolve có thể chứa secret; không đưa output thô vào báo cáo bảo trì.

### Plugin và runtime phụ trợ

Kiểm tra các thành phần thực sự được host sử dụng:

- Volume plugin.
- Network plugin.
- Logging driver.
- Runtime tùy chỉnh.
- BuildKit builder.
- Registry mirror.
- Công cụ backup hoặc monitoring tích hợp với Docker socket.

Một Engine version mới có thể thay đổi compatibility hoặc yêu cầu cập nhật plugin. Inventory phải ghi cả phiên bản và chủ sở hữu của thành phần đó.

## 4. Kiểm tra tương thích trước khi nâng Docker Engine

Docker Engine không hoạt động độc lập. Nó phối hợp với kernel Linux, containerd, OCI runtime, cgroups, namespaces, storage driver, network driver và plugin.

Trước khi nâng cấp, kiểm tra:

| Thành phần | Câu hỏi |
|---|---|
| OS distribution | Phiên bản OS có nằm trong phạm vi hỗ trợ của Engine không? |
| Kernel | Kernel hiện tại có đáp ứng yêu cầu runtime và tính năng đang dùng không? |
| Architecture | Host là AMD64, ARM64 hay kiến trúc khác? |
| cgroups | Hệ thống dùng v1 hay v2; workload có phụ thuộc controller cụ thể không? |
| containerd/runc | Phiên bản và package có tương thích với Engine không? |
| Storage driver | Driver và filesystem hiện tại có được hỗ trợ không? |
| Network | Bridge, overlay, iptables/nftables hoặc plugin có tương thích không? |
| Compose/plugin | Plugin có hoạt động với CLI/Engine mới không? |
| Logging | Driver và log collector có tiếp tục nhận log không? |
| Registry | TLS, authentication và mirror có hoạt động sau cập nhật không? |

Không giả định một Engine version mới luôn tương thích với mọi host cũ. Kiểm tra release notes, tài liệu hỗ trợ của vendor và ma trận phiên bản trước khi chọn phiên bản đích.

### Kiểm tra API compatibility

Docker Client giao tiếp với daemon qua Engine API. Client cũ có thể không hiểu tính năng mới; daemon mới thường duy trì một phạm vi tương thích API, nhưng không nên dựa vào giả định chung.

Kiểm tra các công cụ automation, SDK và plugin đang dùng:

- Docker CLI và Compose plugin.
- CI runner và deployment agent.
- SDK hoặc API client.
- Script gọi trực tiếp Docker Engine API.
- Monitoring/backup agent kết nối Docker socket.

Thử nghiệm các thao tác quan trọng trên staging trước khi nâng production.

## 5. Chọn phiên bản Docker Engine

Chọn phiên bản đích theo:

- Chính sách hỗ trợ của Docker/vendor và OS distribution.
- Mức độ bảo mật và các bản vá cần thiết.
- Release notes và breaking changes.
- Yêu cầu kernel/runtime.
- Compatibility với plugin và công cụ hiện có.
- Khả năng rollback package và daemon configuration.

Không chỉ chọn số phiên bản cao nhất. Phiên bản phù hợp là phiên bản đã được đánh giá cho host, workload và chính sách vận hành.

### Ghi nhận phiên bản trước và sau

~~~bash
docker version --format 'client={{.Client.Version}} server={{.Server.Version}}'
containerd --version
runc --version
~~~

Một số bản phân phối đóng gói containerd/runc theo cách riêng. Lệnh kiểm tra và tên package có thể khác theo OS. Ghi lại package manager và nguồn repository để có thể cài lại đúng phiên bản khi rollback.

### Chọn cách cập nhật

Các cách thường gặp:

- Package manager của OS.
- Repository chính thức của Docker.
- Package được vendor OS duy trì.
- Cơ chế cập nhật có quản lý của nền tảng doanh nghiệp.

Không trộn nhiều nguồn package trên cùng host nếu chưa hiểu rõ dependency và chính sách version. Chọn một nguồn được tổ chức hỗ trợ và ghi lại nguồn đó trong kế hoạch.

## 6. Đánh giá tác động của Engine update

Engine update có thể yêu cầu restart Docker daemon. Khi daemon dừng hoặc khởi động lại:

- Một số container có thể tiếp tục chạy nếu live-restore được bật và điều kiện phù hợp.
- Container có thể bị dừng hoặc gián đoạn tùy cấu hình, phiên bản và cách cập nhật.
- Docker CLI và API có thể tạm thời không truy cập được.
- Network endpoint, logging hoặc plugin có thể cần khởi tạo lại.
- Container orchestration hoặc automation có thể phát hiện node không sẵn sàng.

Không mặc định live-restore loại bỏ mọi downtime. Nó có giới hạn và không thay thế kiểm thử ứng dụng, network, volume hoặc plugin sau khi daemon trở lại.

Kiểm tra cấu hình daemon hiện tại và chính sách live-restore nếu tổ chức sử dụng:

~~~json
{
  "live-restore": true
}
~~~

Đây là ví dụ cấu hình daemon. Thay đổi daemon configuration cần được review, kiểm tra cú pháp và lên lịch restart daemon theo quy trình của host.

## 7. Chuẩn bị backup và rollback trước khi cập nhật

Trước maintenance window, xác định những gì cần bảo vệ:

- Docker daemon configuration.
- Package version và repository source.
- Compose file và deployment manifest.
- Registry digest của image hiện tại.
- Secret/configuration reference và quyền truy cập.
- Named volume và bind mount chứa dữ liệu.
- Database backup và transaction log nếu cần.
- Network/plugin configuration.
- Logging, monitoring và alert configuration.

### Backup dữ liệu ứng dụng

Không phải mọi volume đều cần backup cùng cách. Với database, dùng công cụ backup nhất quán của database hoặc snapshot được hỗ trợ. Copy thô file dữ liệu khi database đang ghi có thể tạo bản backup không nhất quán.

Với volume thông thường, dừng ghi hoặc dùng snapshot/backup mechanism bảo đảm tính nhất quán theo yêu cầu của ứng dụng.

### Kiểm tra khả năng phục hồi

Một file backup chưa chứng minh có thể restore. Trước đợt bảo trì quan trọng:

1. Chọn một bản backup gần đây.
2. Restore vào môi trường thử nghiệm.
3. Kiểm tra dữ liệu và quyền truy cập.
4. Đo thời gian restore.
5. Ghi lại người thực hiện và kết quả.

### Rollback Engine và image là hai kế hoạch khác nhau

Rollback Engine có thể cần package version cũ, repository package và daemon configuration trước đó. Rollback image cần digest cũ, deployment manifest cũ và compatibility dữ liệu.

Nếu ứng dụng đã chạy migration schema không tương thích ngược, chỉ đổi image về phiên bản cũ có thể không đủ. Kế hoạch phải xử lý cả database migration và dữ liệu persistent.

## 8. Lập maintenance window và tiêu chí dừng

Maintenance window cần tính đủ thời gian cho:

- Preflight và backup.
- Drain traffic/job.
- Cập nhật package hoặc image.
- Restart daemon/service.
- Health check và smoke test.
- Xác minh log/metrics.
- Rollback nếu tiêu chí thất bại.

Thông báo cho các nhóm liên quan:

- Thời gian bắt đầu/kết thúc dự kiến.
- Service và môi trường bị ảnh hưởng.
- Mức downtime dự kiến.
- Hành vi retry của client.
- Người liên hệ và kênh incident.
- Tiêu chí kết thúc hoặc rollback.

### Đặt tiêu chí dừng trước khi bắt đầu

Ví dụ:

- Docker daemon không active sau thời gian khởi động cho phép.
- Container critical không thể start.
- Volume hoặc network không attach được.
- Error rate vượt ngưỡng.
- Healthcheck không healthy trong thời gian xác định.
- Database không phục hồi hoặc migration thất bại.
- Không xác minh được image digest đã triển khai.

Tiêu chí cần có ngưỡng đo được, người có quyền quyết định và hành động tiếp theo. Không tiếp tục rollout chỉ vì đã bắt đầu maintenance.

## 9. Cập nhật Docker Engine trên host Linux

Quy trình cụ thể phụ thuộc OS và nguồn package. Một quy trình tổng quát:

1. Kiểm tra OS, kernel, package source và phiên bản hiện tại.
2. Xác nhận backup, rollback package và maintenance window.
3. Drain workload khỏi host nếu có nhiều node.
4. Dừng hoặc chuẩn bị workload theo chính sách đã chọn.
5. Cập nhật package Docker Engine và dependency liên quan.
6. Restart Docker daemon hoặc host nếu package/kernel yêu cầu.
7. Kiểm tra daemon, runtime, network và storage.
8. Khởi động lại workload theo thứ tự.
9. Chạy smoke test và theo dõi metrics.

Ví dụ với hệ thống Debian/Ubuntu sử dụng apt:

~~~bash
apt-cache policy docker-ce docker-ce-cli containerd.io
sudo apt-get update
sudo apt-get install docker-ce=<TARGET_VERSION> docker-ce-cli=<TARGET_VERSION> containerd.io
~~~

Tên package và cú pháp version phụ thuộc repository. Placeholder TARGET_VERSION cần được thay bằng phiên bản package thực tế đã xác minh. Không chạy lệnh cài đặt trên production trước khi kiểm thử cùng repository và dependency trên staging.

Với hệ thống dùng package của vendor OS, sử dụng công cụ và repository được vendor hỗ trợ. Không thay thế package source giữa đợt bảo trì nếu chưa có kế hoạch chuyển đổi riêng.

### Xác minh sau khi cập nhật

~~~bash
sudo systemctl status docker
docker version
docker info
docker ps -a
~~~

Kiểm tra daemon active, version server đúng, container inventory hợp lý, storage driver và cgroup không có lỗi bất thường. Tiếp tục kiểm tra network, volume, logging và plugin trước khi đánh dấu host sẵn sàng.

## 10. Cập nhật Docker Engine trên Docker Desktop

Docker Desktop cung cấp môi trường Docker cho workstation thông qua VM/backend tùy hệ điều hành. Việc cập nhật Desktop có thể đồng thời thay đổi Docker Engine, BuildKit, Kubernetes tích hợp hoặc thành phần phụ trợ.

Trước khi cập nhật:

- Ghi phiên bản Docker Desktop và Engine hiện tại.
- Kiểm tra release notes và yêu cầu hệ điều hành.
- Xác định container/volume local nào chứa dữ liệu quan trọng.
- Backup dữ liệu phát triển cần giữ.
- Ghi lại context đang dùng và cấu hình resource.
- Xác định dự án cần kiểm thử sau update.

Sau cập nhật:

- Xác minh Desktop khởi động và engine running.
- Kiểm tra Docker context.
- Kiểm tra version client/server.
- Kiểm tra volume, network và bind mount.
- Build và chạy một workload đại diện.
- Kiểm tra Buildx builder và registry login nếu dùng.

Không mặc định dữ liệu trong VM/backend được giữ nguyên trong mọi phương thức cài đặt hoặc reset. Phân biệt update phiên bản với factory reset hoặc xóa dữ liệu; chỉ thực hiện thao tác xóa khi đã có backup và phê duyệt phù hợp.

## 11. Cập nhật base image

Base image cung cấp hệ điều hành tối thiểu, runtime, package và thư viện nền cho ứng dụng. Ví dụ:

~~~dockerfile
FROM debian:bookworm-slim
~~~

Hoặc:

~~~dockerfile
FROM eclipse-temurin:21-jre
~~~

Base image update có thể bao gồm:

- Security patch của OS package.
- Phiên bản libc, OpenSSL, CA certificates.
- Runtime như JRE, Node.js hoặc Python.
- Shell, timezone database và locale.
- Native library mà ứng dụng phụ thuộc.

Update base image có thể thay đổi behavior hoặc ABI. Image build thành công không bảo đảm ứng dụng chạy đúng; cần test trên image mới.

### Chọn tag và digest

Tag dễ đọc, ví dụ:

~~~dockerfile
FROM debian:bookworm-slim
~~~

Tag có thể được cập nhật để trỏ tới digest mới. Pin digest giúp cố định nội dung base image:

~~~dockerfile
FROM debian:bookworm-slim@sha256:<BASE_IMAGE_DIGEST>
~~~

Với base image đa nền tảng, digest có thể là digest của OCI index. Runtime/buildkit sẽ chọn manifest tương ứng với target platform từ index đó. Nếu pin digest của manifest đơn lẻ, chỉ platform tương ứng mới được mô tả.

### Chính sách cập nhật

Có thể dùng hai cách:

- Theo dõi tag ổn định và rebuild định kỳ để nhận patch mới.
- Pin digest và cập nhật digest qua pull request đã review.

Trong cả hai trường hợp, cần ghi lại digest thực tế đã dùng. Không chỉ ghi tên tag vì tag có thể di chuyển.

## 12. Quy trình rebuild image sau khi cập nhật base image

Một quy trình có kiểm soát:

1. Xác định CVE hoặc lý do cập nhật.
2. Chọn base image tag/version và digest mới.
3. Cập nhật Dockerfile hoặc build configuration.
4. Build image mới từ source commit xác định.
5. Scan OS package và application dependency.
6. Chạy unit/integration/smoke test.
7. Kiểm tra runtime, TLS, timezone, locale và native library.
8. Gắn metadata version/revision và lưu digest.
9. Phát hành lên registry.
10. Deploy staging và kiểm thử trên môi trường đại diện.

Ví dụ Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/service.jar /app/service.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Khi cập nhật base image, giữ các thuộc tính bảo mật như non-root user, read-only filesystem compatibility và healthcheck nếu ứng dụng cần. Không vô tình bỏ các cấu hình này trong quá trình chỉnh Dockerfile.

### Kiểm tra dependency native

Ứng dụng có thể phụ thuộc:

- OpenSSL hoặc TLS provider.
- libc hoặc musl.
- JNI/native library.
- Package hệ thống được cài trong build stage.
- CA bundle và trust store.

Kiểm tra bằng smoke test và integration test. Với Java, kiểm tra trust store và native library; với Node/Python, kiểm tra native module và ABI; với C/C++, kiểm tra dynamic linker và shared library.

## 13. Bảo đảm multi-platform khi cập nhật base image

Nếu image phát hành cho AMD64 và ARM64, base image mới phải hỗ trợ cả hai platform.

Kiểm tra:

~~~bash
docker buildx imagetools inspect debian:bookworm-slim
~~~

Build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/service:2.5.0 \
  --push \
  .
~~~

Kiểm tra index:

~~~bash
docker buildx imagetools inspect registry.example.com/team/service:2.5.0
~~~

Không chỉ kiểm tra rằng index có đủ manifest. Chạy test trên native runner hoặc môi trường emulation được đánh giá phù hợp cho từng platform quan trọng. Một base image mới có thể thay đổi package availability hoặc native dependency theo kiến trúc.

## 14. Lập kế hoạch restart service

Restart service có thể cần thiết sau khi:

- Docker daemon được cập nhật.
- Image mới được phát hành.
- Configuration hoặc secret được thay đổi.
- Runtime dependency được nâng cấp.
- Host kernel hoặc network stack được cập nhật.

Trước khi restart, xác định:

- Service stateless hay stateful.
- Có bao nhiêu replica và capacity dự phòng.
- Request/job nào đang chạy.
- Dependency cần khởi động trước.
- Readiness/healthcheck hiện tại.
- Graceful shutdown signal và timeout.
- Cách rollback container/image.

Với service một replica, restart có thể tạo downtime. Với nhiều replica, có thể rollout từng instance nếu load balancer và ứng dụng hỗ trợ.

## 15. Drain traffic và xử lý công việc đang dở

Trước khi dừng container:

1. Đánh dấu instance không sẵn sàng nhận traffic mới.
2. Chờ load balancer/service discovery cập nhật.
3. Ngừng accept request mới.
4. Cho request đang chạy hoàn tất trong giới hạn.
5. Worker dừng polling message mới.
6. Hoàn tất hoặc checkpoint job đang dở.
7. Đóng connection pool và flush telemetry.
8. Thoát trước stop timeout.

Docker thường gửi SIGTERM khi stop, sau đó có thể gửi SIGKILL khi hết grace period. Ứng dụng cần xử lý signal và deadline nội bộ.

Ví dụ cấu hình Compose:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.5.0
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped
~~~

Stop grace period cần lớn hơn thời gian drain và cleanup, đồng thời có buffer. Không đặt timeout quá dài để che ứng dụng bị treo.

## 16. Thứ tự restart theo dependency

Một ứng dụng nhiều service thường có thứ tự khởi động phụ thuộc:

~~~mermaid
flowchart TD
    DB["Database"] --> MIGRATE["Migration / schema check"]
    MIGRATE --> API["API service"]
    API --> WORKER["Background worker"]
    API --> PROXY["Reverse proxy / ingress"]
    WORKER --> QUEUE["Message broker"]
~~~

Sơ đồ minh họa quan hệ phụ thuộc phổ biến; thứ tự thật phải theo kiến trúc ứng dụng. Một số hệ thống cần broker trước worker, database trước API và migration hoàn tất trước khi bật traffic.

Khi restart:

- Khởi động dependency trước consumer.
- Xác nhận database và broker sẵn sàng.
- Chạy migration theo quy trình tương thích.
- Khởi động API và kiểm tra readiness.
- Khởi động worker sau khi schema và queue sẵn sàng.
- Mở traffic khi đủ capacity.

Khi dừng:

- Ngừng nhận traffic hoặc job mới.
- Drain API và worker.
- Dừng consumer trước dependency nếu cần.
- Giữ database và broker hoạt động cho tới khi workload đã đóng kết nối.

Không dựa duy nhất vào thứ tự start của Compose để chứng minh dependency đã sẵn sàng. Ứng dụng vẫn cần retry có giới hạn và readiness check.

## 17. Restart service bằng Docker Compose

Restart một service:

~~~bash
docker compose restart api
~~~

Lệnh restart dùng container hiện có và không tự build image mới. Nếu Dockerfile hoặc base image đã thay đổi, cần build image mới và recreate container để sử dụng image đó.

Build lại image:

~~~bash
docker compose build api
~~~

Recreate service:

~~~bash
docker compose up -d --no-deps api
~~~

Tùy chọn --no-deps bỏ qua việc khởi động dependency. Chỉ dùng khi dependency đang healthy và không cần recreate.

Để áp dụng image/configuration mới cho project:

~~~bash
docker compose up -d
~~~

Compose sẽ xác định service cần tạo hoặc recreate theo image/configuration hiện tại. Trước khi chạy, kiểm tra image reference, profile, project name và các thay đổi cấu hình.

### Phân biệt restart với recreate

| Thao tác | Ý nghĩa |
|---|---|
| restart | Dừng rồi chạy lại container hiện có |
| build | Tạo image từ build context |
| pull | Tải image từ registry |
| up -d | Tạo hoặc recreate container khi cần theo cấu hình |
| down | Dừng và xóa container/network thuộc project |

Restart container cũ không thay thế image bằng base image mới. Sau khi build/pull image mới, cần recreate container để dùng image đó.

## 18. Rolling restart cho nhiều replica

Nếu service có nhiều replica và load balancer hỗ trợ, có thể thay thế từng instance:

1. Xác nhận replica mới có thể phục vụ tải.
2. Drain một replica cũ.
3. Stop và recreate replica đó bằng image mới.
4. Chờ readiness/health.
5. Thêm replica mới vào traffic.
6. Tiếp tục với replica tiếp theo.

Giữ đủ capacity trong suốt rollout. Nếu chỉ có hai replica và một replica đang drain, replica còn lại phải chịu được tải tăng.

Với Docker Compose standalone, việc rollout nhiều replica không tự động có đầy đủ semantics của một orchestrator. Cần tự quản lý thứ tự và health gate hoặc dùng nền tảng orchestration phù hợp.

### Giới hạn song song

Không restart tất cả replica cùng lúc nếu yêu cầu uptime cần capacity liên tục. Xác định số instance tối đa được phép unavailable, thời gian startup và ngưỡng rollback.

## 19. Bảo toàn volume và database

Container có thể được recreate nhưng dữ liệu cần tồn tại ngoài writable layer:

- Named volume.
- Bind mount.
- Storage backend/plugin.
- Database service độc lập.

Không dùng docker compose down -v trong quy trình cập nhật thông thường nếu không có chủ đích xóa volume. Tùy chọn đó có thể xóa dữ liệu persistent do Compose quản lý.

Trước khi cập nhật database hoặc ứng dụng có schema change:

1. Backup database theo phương thức nhất quán.
2. Kiểm tra restore.
3. Đánh giá migration có tương thích ngược không.
4. Xác định thứ tự migrate và deploy.
5. Xác định rollback schema/data.
6. Đảm bảo ứng dụng cũ và mới có thể cùng hoạt động trong giai đoạn rolling nếu cần.

### Expand-and-contract migration

Với thay đổi schema không tương thích trực tiếp, dùng chiến lược nhiều bước:

1. Expand: thêm cột/bảng mới mà ứng dụng cũ vẫn chạy được.
2. Deploy ứng dụng mới có thể đọc/ghi cấu trúc mới.
3. Migrate dữ liệu và chuyển traffic.
4. Contract: chỉ xóa cấu trúc cũ sau khi mọi phiên bản cũ không còn dùng.

Nếu migration phá vỡ khả năng chạy của phiên bản cũ, rollback image có thể không khôi phục được dịch vụ. Cần kế hoạch dữ liệu riêng.

## 20. Kế hoạch rollback

Rollback cần xác định rõ điều kiện và thao tác:

| Thành phần | Thông tin rollback |
|---|---|
| Docker Engine | Package version cũ, package source, daemon config và quy trình restart |
| Base image | Dockerfile trước, base image digest cũ |
| Application image | Registry digest đã chạy ổn định |
| Compose/config | Deployment manifest và biến cấu hình trước |
| Database | Backup, migration rollback hoặc forward-fix |
| Plugin/network/storage | Version và cấu hình tương thích trước |

Ưu tiên rollback theo artifact digest thay vì tag di động:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<PREVIOUS_DIGEST>
~~~

Rollback Engine cần thận trọng hơn rollback image. Package downgrade có thể không được hỗ trợ trực tiếp hoặc không tương thích với state/metadata do version mới tạo. Kiểm tra tài liệu vendor và thử quy trình downgrade trên staging trước.

Nếu không thể downgrade an toàn, có thể cần restore host snapshot hoặc rebuild host từ image/automation đã biết. Kế hoạch phải nêu rõ phương án thực tế, không chỉ ghi "rollback nếu lỗi".

## 21. Theo dõi và xác minh sau bảo trì

Sau mỗi bước, kiểm tra:

### Engine và host

~~~bash
systemctl is-active docker
docker version
docker info
~~~

### Container và service

~~~bash
docker ps -a
docker compose ps --all
docker compose logs --since 10m
~~~

### Image thực tế

~~~bash
docker inspect --format 'image={{.Config.Image}} image_id={{.Image}} state={{.State.Status}}' CONTAINER
~~~

Đối chiếu image ID/digest với release manifest. Không chỉ nhìn tag hiển thị.

### Health và ứng dụng

- Healthcheck chuyển healthy.
- Readiness endpoint trả trạng thái đúng.
- Smoke test API thành công.
- Worker nhận và hoàn tất một job thử nghiệm.
- Database query và transaction thử nghiệm thành công.
- Không có restart count tăng bất thường.

### Metrics

Theo dõi:

- Error rate và request latency.
- CPU, memory và PIDs.
- Container restart rate.
- Disk usage và volume I/O.
- Network error và connection count.
- Queue depth và job failure.
- Daemon error, plugin error và kernel event.

Đặt khoảng quan sát sau restart phù hợp với traffic và chu kỳ workload. Một smoke test tức thời không đủ chứng minh service ổn định lâu dài.

## 22. Kế hoạch bảo trì mẫu

Ví dụ kế hoạch cập nhật Engine và base image cho một service API:

| Giai đoạn | Công việc | Điều kiện hoàn tất |
|---|---|---|
| T-7 ngày | Inventory, đọc release notes, chọn phiên bản | Compatibility được review |
| T-5 ngày | Cập nhật Dockerfile và build image mới | Build, scan và unit test đạt |
| T-3 ngày | Deploy staging | Integration test và load test đạt |
| T-1 ngày | Backup/restore check, xác nhận rollback | Backup có thể phục hồi |
| T-0 | Maintenance window, drain và cập nhật Engine | Daemon active, host healthy |
| T-0 | Rebuild/pull image đã phát hành và recreate service | Digest đúng, service healthy |
| T+30 phút | Theo dõi metrics và log | Không vượt ngưỡng cảnh báo |
| T+1 ngày | Review kết quả và đóng maintenance | Không còn lỗi tồn đọng |

Mốc thời gian là ví dụ. Hệ thống quan trọng có thể cần thời gian staging dài hơn và một đợt canary riêng.

### Checklist trước khi bắt đầu

- [ ] Mục tiêu và phạm vi thay đổi đã được xác định.
- [ ] Engine/OS/kernel/plugin compatibility đã được kiểm tra.
- [ ] Base image mới hỗ trợ mọi platform mục tiêu.
- [ ] Image mới đã build, scan và test.
- [ ] Digest mới và digest rollback đã được ghi nhận.
- [ ] Backup dữ liệu và cấu hình đã hoàn tất.
- [ ] Restore test đã đạt theo yêu cầu.
- [ ] Maintenance window và người chịu trách nhiệm đã được xác nhận.
- [ ] Traffic/job drain và stop timeout đã được thử.
- [ ] Tiêu chí dừng và rollback đã được thống nhất.

### Checklist sau khi hoàn tất

- [ ] Engine server version đúng và daemon active.
- [ ] Runtime, storage, network và plugin hoạt động.
- [ ] Container dùng đúng image digest.
- [ ] Health/readiness đạt.
- [ ] API, worker và dependency hoạt động.
- [ ] Volume và dữ liệu persistent còn nguyên.
- [ ] Error rate, latency và resource trong ngưỡng.
- [ ] Không có restart loop hoặc OOM mới.
- [ ] Log và event không có lỗi mới chưa xử lý.
- [ ] Release manifest và biên bản bảo trì đã cập nhật.

## 23. Những lỗi thường gặp khi cập nhật

**Nâng Engine mà không kiểm tra plugin.** Volume/network plugin có thể không tương thích. Lập inventory và thử trên staging.

**Cập nhật daemon cùng lúc với base image và ứng dụng.** Khi lỗi xảy ra khó khoanh vùng. Tách các thay đổi thành bước có checkpoint.

**Chỉ chạy docker compose restart sau khi sửa Dockerfile.** Restart dùng container hiện có và không tự build image mới. Build/pull rồi recreate service.

**Dùng tag latest để triển khai.** Tag có thể di chuyển. Ghi digest và triển khai theo digest đã kiểm thử.

**Bỏ qua restore test.** Backup có thể không sử dụng được. Kiểm tra khả năng restore trước maintenance quan trọng.

**Restart database cùng mọi service.** Có thể làm mất transaction hoặc gây lỗi phụ thuộc. Drain ứng dụng và restart theo thứ tự.

**Xóa volume để "làm sạch".** Có thể mất dữ liệu persistent. Chỉ xóa volume khi có yêu cầu rõ ràng và backup/approval phù hợp.

**Đặt stop timeout quá ngắn.** Request/job đang dở bị kill. Đo drain duration và đặt grace period có buffer.

**Coi container running là service khỏe.** Process có thể chạy nhưng không phục vụ được. Kiểm tra readiness, dependency và synthetic request.

**Rollback image nhưng bỏ qua schema migration.** Phiên bản cũ có thể không đọc được schema mới. Dùng migration tương thích ngược hoặc kế hoạch phục hồi dữ liệu.

## 24. Thực hành: cập nhật Engine và service Compose trong maintenance window

Giả sử một host Linux chạy project Compose gồm API, worker và database. Nhóm cần cập nhật Docker Engine, rebuild API từ base image mới và restart các service liên quan.

### Bước 1: Ghi trạng thái trước thay đổi

~~~bash
docker version
docker info
docker compose ps --all
docker image ls --digests
docker volume ls
~~~

Ghi Engine version, image digest, container state và volume liên quan vào change record.

### Bước 2: Kiểm tra tương thích

Đọc release notes của Engine và base image. Kiểm tra OS/kernel, cgroup, runtime, storage driver, network plugin và platform của host. Xác minh base image mới hỗ trợ AMD64/ARM64 nếu workload phát hành đa kiến trúc.

### Bước 3: Backup và chuẩn bị rollback

Backup database bằng công cụ database, lưu daemon config và Compose manifest, ghi digest image hiện tại. Restore thử vào môi trường riêng nếu đây là hệ thống quan trọng.

### Bước 4: Build image mới

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/team/api:2.5.0 \
  --push \
  .
~~~

Chạy scan, unit test và integration test trên staging. Ghi digest trả về từ registry.

### Bước 5: Drain ứng dụng

Đưa API khỏi traffic, chờ request đang chạy hoàn tất; yêu cầu worker dừng nhận job mới và hoàn tất hoặc checkpoint job hiện tại. Xác nhận database không còn transaction cần giữ trước khi dừng dependency.

### Bước 6: Cập nhật Engine

Thực hiện package update theo quy trình của OS đã được thử nghiệm. Restart daemon/host nếu cần. Xác minh Docker daemon, containerd, runc, network, volume và plugin.

### Bước 7: Recreate service với digest mới

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<NEW_IMAGE_DIGEST>
    stop_grace_period: 45s
    restart: unless-stopped
~~~

~~~bash
docker compose up -d --no-deps api
~~~

Chỉ dùng --no-deps khi dependency đã sẵn sàng và không cần thay đổi.

### Bước 8: Xác minh

Kiểm tra container state, image digest, readiness, log, API smoke test, worker queue và database. Theo dõi error rate, latency, CPU, memory, restart count và OOM events.

### Bước 9: Quyết định tiếp tục hoặc rollback

Nếu mọi tiêu chí đạt, mở lại traffic và tiếp tục rollout. Nếu tiêu chí dừng bị vi phạm, giữ traffic ở trạng thái an toàn, triển khai digest cũ hoặc thực hiện rollback Engine theo runbook đã kiểm thử.

## 25. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Phân biệt ảnh hưởng của Docker Engine update, base image update và container restart.
2. Vì sao cần inventory plugin, runtime và storage driver trước khi nâng Engine?
3. Live-restore có loại bỏ mọi downtime khi daemon restart không?
4. Vì sao phải ghi digest của image trước và sau bảo trì?
5. Tag base image khác digest ở điểm nào?
6. Một base image mới build thành công nhưng ứng dụng lỗi TLS. Cần kiểm tra những thành phần nào?
7. Vì sao restart container cũ không áp dụng Dockerfile đã thay đổi?
8. Khi nào cần recreate service thay vì restart?
9. Vì sao database backup phải nhất quán và cần restore test?
10. Một migration schema không tương thích ngược ảnh hưởng rollback image ra sao?
11. Cần drain API và worker theo thứ tự nào trước khi restart dependency?
12. Tiêu chí nào khiến maintenance phải dừng và rollback?
13. Làm thế nào xác minh host đang chạy đúng Engine version và service đúng image digest?
14. Vì sao cần theo dõi error rate và restart count sau khi smoke test đã đạt?

## 26. Ghi nhớ

- Lập kế hoạch riêng cho Engine, base image và service lifecycle vì phạm vi ảnh hưởng khác nhau.
- Inventory host, runtime, plugin, container, image, volume, network và resource trước khi thay đổi.
- Kiểm tra OS/kernel, cgroups, storage/network driver, API client và plugin compatibility trước khi nâng Engine.
- Ghi phiên bản package và nguồn cài đặt để có thể khôi phục host.
- Backup phải phù hợp loại dữ liệu; database cần backup nhất quán và restore test.
- Base image update cần rebuild, scan, test và ghi digest mới.
- Với image đa nền tảng, kiểm tra base image và output index cho mọi platform mục tiêu.
- Docker compose restart không build image mới; cần build/pull rồi recreate container để dùng artifact mới.
- Drain traffic và job, dùng graceful shutdown và stop timeout có buffer.
- Restart service theo dependency, bảo toàn volume và tránh xóa dữ liệu persistent.
- Rollback phải bao gồm Engine, image, config và schema/data khi cần.
- Sau bảo trì, xác minh daemon, digest, health, log, event, metrics và hành vi ứng dụng.
