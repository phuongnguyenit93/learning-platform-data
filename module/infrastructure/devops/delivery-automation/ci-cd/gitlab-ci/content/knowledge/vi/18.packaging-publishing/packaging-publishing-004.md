# Docker-in-Docker và các yêu cầu cô lập, quyền đặc biệt

Khi pipeline cần build Docker image, kiểm thử image hoặc chạy container lồng nhau, job cần một Docker daemon để thực hiện các lệnh như `docker build`, `docker run` và `docker push`. Docker-in-Docker (DinD) cung cấp một daemon riêng dưới dạng service container để job sử dụng. Cách này giúp mỗi job có môi trường Docker riêng, nhưng yêu cầu cấu hình runner ở chế độ đặc quyền và làm tăng rủi ro đối với máy chủ chạy runner.

Bài học thuộc chương **Đóng gói và xuất bản** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ hiểu kiến trúc Docker client/daemon trong DinD, các yêu cầu của Docker và Kubernetes executor, cấu hình TLS, ý nghĩa của `privileged`, giới hạn cô lập, cách thu hẹp quyền cho rootless DinD và những phương án build image không cần daemon đặc quyền.

## 1. Docker-in-Docker hoạt động như thế nào?

Trong pipeline thông thường, GitLab Runner tạo container để chạy job. Container job có Docker CLI nhưng không nhất thiết có Docker daemon. Với DinD, runner còn khởi chạy một service container chứa Docker daemon. Docker CLI trong job gửi yêu cầu tới daemon của service qua mạng nội bộ của job.

```mermaid
flowchart TD
    A[GitLab Runner trên máy chủ] --> B[Container chạy job]
    A --> C[Service container docker:dind]
    B --> D[Docker CLI]
    D -->|TLS qua mạng nội bộ| E[Docker daemon trong service]
    E --> F[Container build hoặc test lồng nhau]
    E --> G[Image và layer của job]
    F --> H[Registry]
    G --> H
```

Hai thành phần có vai trò khác nhau:

- **Job image** chứa Docker CLI và các công cụ mà script cần. Ví dụ: `docker:27.5.1-cli`.
- **DinD service image** chạy Docker daemon. Ví dụ: `docker:27.5.1-dind`.
- **Docker CLI** gửi lệnh tới daemon qua hostname của service, thường đặt alias là `docker`.
- **Docker daemon lồng nhau** tạo container, image, network và volume phục vụ job.

Daemon trong service là một Docker Engine riêng cho job. Các job chạy đồng thời không dùng chung danh sách container và image của cùng daemon như khi tất cả cùng điều khiển một Docker host. Tuy nhiên, sự tách biệt này không đồng nghĩa máy chủ runner được bảo vệ khỏi job chạy trong container đặc quyền.

## 2. Những điều kiện cần để dùng DinD

DinD thường được triển khai với Docker executor hoặc Kubernetes executor của GitLab Runner. Trước khi cấu hình .gitlab-ci.yml, cần xác nhận các điều kiện sau:

| Thành phần | Yêu cầu |
|---|---|
| GitLab Runner | Dùng Docker executor hoặc Kubernetes executor có hỗ trợ chạy service container |
| Runner configuration | Cho phép chế độ privileged theo cấu hình của executor |
| Job image | Có Docker CLI tương thích với daemon |
| Service image | Dùng image Docker-in-Docker, thường có hậu tố `-dind` |
| Networking | Job truy cập service bằng hostname hoặc alias và cổng daemon |
| TLS | Có certificate directory dùng chung giữa service và job nếu bật TLS |
| Storage | Runner có đủ dung lượng cho image layer, build context và container lồng nhau |
| Registry | Có quyền xác thực và push image nếu pipeline cần xuất bản |

Hãy ghim phiên bản Docker CLI và DinD service cụ thể, đồng thời giữ chúng tương thích. Ví dụ `docker:27.5.1-cli` đi cùng `docker:27.5.1-dind`. Tránh dùng tag di động như `latest` vì hai image có thể thay đổi độc lập, gây lỗi tương thích hoặc thay đổi hành vi build giữa các lần chạy.

DinD không tự cài Docker CLI vào job image. Nếu job image không có lệnh `docker`, script sẽ báo không tìm thấy lệnh dù service daemon đã chạy.

## 3. Vì sao DinD thường cần privileged mode?

Docker daemon cần thao tác với namespace, cgroup, mount, network và các tính năng của kernel để tạo container. Khi daemon chạy bên trong một container thông thường, một số thao tác bị giới hạn bởi cơ chế cô lập của container bên ngoài. GitLab Runner vì vậy yêu cầu bật chế độ đặc quyền cho cấu hình DinD thông thường.

Với Docker executor, cấu hình nằm trong `config.toml` của runner:

```toml
[[runners]]
  executor = "docker"
  [runners.docker]
    privileged = true
```

Điểm quan trọng là `privileged = true` được áp dụng cho build container và service container do runner tạo. Cấu hình này không chỉ trao quyền cho riêng service `docker:dind`. Job container cũng nhận quyền đặc biệt.

Với Kubernetes executor, cấu hình privileged được đặt trong phần Kubernetes của runner:

```toml
[[runners]]
  [runners.kubernetes]
    privileged = true
```

Quyền này được cấu hình ở runner bởi người quản trị. Một project không thể tự bật privileged mode chỉ bằng cách thêm một thuộc tính vào job YAML. Nếu runner không được cấu hình tương ứng, DinD có thể khởi động thất bại hoặc daemon không thực hiện được các thao tác cần thiết.

### Rủi ro của privileged mode

Container chạy privileged có thể nhận các quyền rất rộng trên máy chủ VM/host. GitLab cảnh báo rằng chế độ này làm suy yếu hoặc vô hiệu hóa nhiều cơ chế bảo vệ container và có thể dẫn tới:

- Truy cập tài nguyên kernel và thiết bị của host với quyền cao.
- Mount hoặc tháo mount các filesystem mà container thông thường không được phép thao tác.
- Thoát khỏi ranh giới container (container breakout) nếu job khai thác được lỗ hổng hoặc cấu hình yếu.
- Truy cập mạng hoặc dữ liệu của môi trường runner.
- Đọc hoặc đánh cắp CI/CD variables và token được cấp cho job.
- Ảnh hưởng tới project khác nếu runner lâu dài được dùng chung.

TLS giữa Docker CLI và daemon chỉ bảo vệ kênh giao tiếp. TLS không loại bỏ rủi ro do container privileged gây ra đối với host.

## 4. Thiết kế ranh giới cô lập cho runner đặc quyền

Một runner chạy DinD thông thường nên được xem là môi trường thực thi mã có quyền cao. Cần giới hạn ai có thể gửi job tới runner và runner được phép truy cập tài nguyên nào.

Các biện pháp nên áp dụng:

1. **Dùng runner riêng cho build image.** Không dùng chung runner privileged với các job lint, tài liệu hoặc kiểm thử thông thường.
2. **Giới hạn project sử dụng runner.** Lock runner vào project hoặc group phù hợp; tránh biến runner đặc quyền thành instance runner công khai.
3. **Dùng protected runner và protected refs.** Chỉ cho pipeline từ branch/tag được bảo vệ sử dụng runner có quyền push image hoặc truy cập secret.
4. **Không chạy mã chưa tin cậy trên runner privileged.** Đặc biệt tránh cấp runner và secret cho merge request từ fork hoặc nhánh chưa được review.
5. **Ưu tiên môi trường dùng một lần.** VM hoặc máy thực thi nên được tạo mới cho job và loại bỏ sau khi hoàn tất.
6. **Giới hạn tài nguyên.** Đặt giới hạn CPU, memory, disk và concurrency để job không làm cạn tài nguyên host.
7. **Không mount tài nguyên host nhạy cảm.** Tránh mount Docker socket của host, thư mục hệ thống, credential của runner hoặc filesystem không cần thiết.
8. **Không chia sẻ PID namespace với host.** Không dùng `--pid=host` cho job build thông thường vì làm giảm ranh giới cô lập.
9. **Giữ runner và Docker Engine được cập nhật.** Vá lỗ hổng của kernel, Docker Engine, GitLab Runner và image DinD.
10. **Tách secret theo môi trường.** Không cấp deploy token production hoặc signing key cho job build chạy từ mã nguồn chưa được tin cậy.

Tag runner trong .gitlab-ci.yml giúp chọn đúng runner, nhưng tag không tự tạo ranh giới bảo mật. Quản trị viên vẫn cần cấu hình quyền runner, phạm vi project, trạng thái protected và chính sách pipeline.

Nếu dùng Docker Machine executor, GitLab khuyến nghị giới hạn mỗi VM chỉ xử lý một build trước khi bị loại bỏ bằng cấu hình `MaxBuilds = 1`. Điều này giảm khả năng một VM đã bị xâm nhập tiếp tục phục vụ job khác.

## 5. Kết nối Docker CLI với daemon qua TLS

Docker daemon trong service không dùng socket mặc định của host như `/var/run/docker.sock`. Job kết nối qua hostname service. Với alias `docker`, cấu hình TLS thông thường dùng:

- `DOCKER_HOST=tcp://docker:2376`: địa chỉ daemon.
- `DOCKER_TLS_CERTDIR=/certs`: nơi service tạo certificate.
- `DOCKER_TLS_VERIFY=1`: yêu cầu xác minh TLS.
- `DOCKER_CERT_PATH=/certs/client`: nơi Docker CLI đọc client certificate.
- `HEALTHCHECK_TCP_PORT=2376`: cổng để runner kiểm tra service readiness khi cần.

Cổng 2376 thường dùng cho kết nối TLS. Cổng 2375 là kết nối TCP không mã hóa và không xác thực TLS. Hãy ưu tiên TLS, đặc biệt khi daemon được truy cập qua mạng container dùng chung.

Certificate client phải được chia sẻ giữa service và job. Với Docker executor, runner có thể mount thư mục `/certs/client` vào cả hai container:

```toml
[[runners]]
  executor = "docker"
  [runners.docker]
    privileged = true
    volumes = ["/certs/client", "/cache"]
```

Đây là cấu hình đơn giản theo hướng dẫn GitLab. Cần lưu ý volume `/certs/client` có thể tồn tại qua nhiều build tùy cách runner quản lý volume. Nhiều job DinD chạy đồng thời có thể ghi certificate vào cùng vị trí và gây xung đột. Với runner có concurrency cao, hãy dùng volume tạm theo từng job hoặc cân nhắc Unix socket trên volume dùng chung chỉ trong phạm vi job.

### Vì sao không dùng localhost?

Trong container job, `localhost` trỏ về chính container job. Service DinD là container khác, do đó job cần kết nối tới hostname alias của service, ví dụ `docker`. Nếu alias không đúng hoặc runner không tạo mạng service phù hợp, Docker CLI sẽ không tìm thấy daemon.

## 6. Cấu hình runner cho Docker executor

Một cấu hình tối thiểu cho runner Docker executor có thể như sau:

```toml
[[runners]]
  name = "protected-dind-runner"
  executor = "docker"

  [runners.docker]
    image = "docker:27.5.1-cli"
    privileged = true
    volumes = ["/certs/client", "/cache"]
    pull_policy = "always"
```

Trong đó:

- `name` giúp quản trị viên nhận diện runner.
- `executor = "docker"` chọn Docker executor.
- `image` là image mặc định nếu job không khai báo image riêng.
- `privileged = true` cho phép job và service chạy với quyền đặc biệt cần cho DinD.
- `volumes` mount thư mục certificate và cache.
- `pull_policy = "always"` yêu cầu runner kiểm tra image từ registry khi tạo container, phù hợp với runner được nhiều project tin cậy dùng chung.

Cấu hình này chỉ là ví dụ cho runner chuyên dụng. Trong môi trường thực tế, cần bổ sung giới hạn project, protected status, tags, concurrency, resource limits và chính sách mạng. Không bật privileged trên runner dùng chung cho các project không cùng mức độ tin cậy.

Với Kubernetes executor, certificate directory có thể được mount bằng một `empty_dir` volume dùng chung cho job và service. Ví dụ phần cấu hình runner:

```toml
[[runners]]
  [runners.kubernetes]
    privileged = true

  [[runners.kubernetes.volumes.empty_dir]]
    name = "docker-certs"
    mount_path = "/certs/client"
    medium = "Memory"
```

Tên volume và mount path phải khớp với `DOCKER_TLS_CERTDIR` và `DOCKER_CERT_PATH` của job. Hãy kiểm tra cấu hình pod và quyền privileged theo chính sách Kubernetes cluster.

## 7. Ví dụ pipeline build image và push lên GitLab Container Registry

Ví dụ sau dùng Docker CLI trong job và Docker daemon trong service. Job chỉ chạy trên nhánh mặc định để minh họa một luồng xuất bản image từ mã nguồn đã được kiểm soát.

```yaml
stages:
  - package

build_container_image:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
      variables:
        HEALTHCHECK_TCP_PORT: "2376"
  tags:
    - privileged-dind
  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "/certs/client"
  before_script:
    - docker info
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Luồng chạy:

1. Runner tìm runner có tag `privileged-dind` và đủ điều kiện nhận job.
2. Runner tạo job container từ `docker:27.5.1-cli`.
3. Runner khởi chạy service `docker:27.5.1-dind` với alias `docker`.
4. Docker daemon tạo certificate trong thư mục được chia sẻ.
5. Job gọi `docker info` để kiểm tra kết nối tới daemon.
6. Job đăng nhập GitLab Container Registry bằng biến do GitLab cung cấp.
7. Job build image từ Dockerfile và gắn tag theo commit SHA.
8. Job push image lên registry.

Dùng commit SHA làm tag giúp liên kết image với source revision cụ thể. Nếu muốn có tag dễ đọc như `latest` hoặc tag phiên bản, hãy tạo thêm tag theo chính sách release; không nên chỉ dùng tag di động làm định danh duy nhất.

Các biến `CI_REGISTRY_USER` và `CI_REGISTRY_PASSWORD` là credentials do GitLab cung cấp cho job để xác thực với Container Registry của project. Không in password ra log và không chuyển credentials này vào image bằng Docker build arguments. Nếu Dockerfile cần secret trong lúc build, hãy sử dụng cơ chế BuildKit secret phù hợp.

Job mẫu chỉ push trên nhánh mặc định. Với pipeline merge request, có thể chạy lint hoặc build kiểm tra mà không push image hoặc cấp credentials phát hành. Hãy thiết kế rules và quyền runner để mã chưa được review không thể sử dụng runner privileged.

## 8. Thu hẹp quyền với rootless Docker-in-Docker

GitLab Runner hỗ trợ cấu hình privileged có giới hạn cho rootless DinD. Thay vì bật `privileged = true` cho mọi container do runner tạo, có thể chỉ cho phép các service image rootless được chỉ định chạy privileged.

Ví dụ cấu hình Docker executor:

```toml
[[runners]]
  executor = "docker"

  [runners.docker]
    privileged = false
    services_privileged = true
    allowed_privileged_services = [
      "docker.io/library/docker:*-dind-rootless",
      "docker.io/library/docker:dind-rootless",
      "docker:*-dind-rootless",
      "docker:dind-rootless"
    ]
```

Sau đó, job dùng service rootless DinD đã được allowlist:

```yaml
build_rootless_dind:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind-rootless
      alias: docker
  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
  script:
    - docker info
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
```

Cần cấu hình certificate volume và TLS theo executor, phiên bản runner và image rootless được chọn. Chỉ những service image khớp allowlist mới được chạy privileged; job container và service khác vẫn chạy không privileged.

Rootless DinD giảm quyền của daemon và giúp thu hẹp phạm vi container cần đặc quyền. Tuy nhiên, đây không phải bảo đảm an toàn tuyệt đối. Runner vẫn phải cho phép các thao tác kernel cần thiết, image rootless phải được tin cậy và job vẫn cần được giới hạn theo project/branch. Hãy ghim image rootless cụ thể và kiểm thử với phiên bản GitLab Runner đang dùng.

## 9. Những phương án khác khi không muốn bật privileged mode

Không phải pipeline nào cũng cần một Docker daemon đầy đủ. GitLab hỗ trợ nhiều cách build container image với yêu cầu bảo mật khác nhau:

| Phương án | Cần privileged? | Đặc điểm | Khi phù hợp |
|---|---|---|---|
| Docker-in-Docker thông thường | Có | Docker CLI điều khiển daemon riêng của job; workflow Docker quen thuộc | Runner chuyên dụng, build tin cậy và cần Docker Engine |
| Rootless DinD giới hạn | Service rootless được allowlist chạy privileged | Thu hẹp container nhận quyền đặc biệt | Cần tương thích DinD nhưng muốn giới hạn quyền |
| BuildKit rootless | Không cần privileged container | Build image không cần Docker daemon; dùng `buildctl-daemonless.sh` | Ưu tiên giảm quyền và build image từ Dockerfile |
| Buildah rootless | Thường không cần privileged | Build/push OCI image với công cụ Buildah | Muốn thay Docker CLI bằng công cụ build rootless |
| Podman rootless | Thường không cần privileged | Runtime và build tool tương thích nhiều workflow OCI | Môi trường Linux hỗ trợ Podman |
| Docker socket binding | Không cần privileged flag cho job | Job điều khiển Docker daemon của host qua socket | Chỉ khi chấp nhận job có quyền rất cao trên host |

### BuildKit rootless

BuildKit rootless là lựa chọn đáng cân nhắc khi mục tiêu chỉ là build và push image. Nó không cần Docker daemon lồng nhau và không cần container privileged, nhưng runner phải cho phép các system call cần thiết để tạo user namespace và mount.

Ví dụ:

```yaml
build_image_rootless:
  stage: package
  image:
    name: moby/buildkit:rootless
    entrypoint: [""]
  variables:
    BUILDKITD_FLAGS: "--oci-worker-no-process-sandbox"
  before_script:
    - mkdir -p "$HOME/.docker"
    - echo "{\"auths\":{\"$CI_REGISTRY\":{\"username\":\"$CI_REGISTRY_USER\",\"password\":\"$CI_REGISTRY_PASSWORD\"}}}" > "$HOME/.docker/config.json"
  script:
    - |
      buildctl-daemonless.sh build \
        --frontend dockerfile.v0 \
        --local context=. \
        --local dockerfile=. \
        --output type=image,name=$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA,push=true
```

Thuộc tính `entrypoint: [""]` cần thiết với image BuildKit rootless để runner chạy script job thay vì để entrypoint khởi chạy daemon ở chế độ chờ. `BUILDKITD_FLAGS` cấu hình BuildKit hoạt động rootless. Runner self-managed có thể cần điều chỉnh seccomp theo cách có chọn lọc để cho phép system call cần thiết; không nên đặt `seccomp:unconfined` chỉ để làm lỗi biến mất vì thao tác đó làm giảm bảo vệ kernel. Nếu không thể điều chỉnh runner, cân nhắc Buildah rootless.

### Docker socket binding

Socket binding mount Docker socket của host vào job, ví dụ `/var/run/docker.sock`. Job có thể gọi daemon của host trực tiếp mà không cần service DinD. Tuy nhiên, ai kiểm soát Docker socket thường có thể tạo container với quyền rất cao và truy cập tài nguyên host. Nhiều job còn dùng chung daemon, image, volume và network; một job có thể ảnh hưởng job khác.

Vì vậy, socket binding không phải phương án thay thế có mức cô lập tương đương DinD. Chỉ dùng nó trên runner chuyên dụng, cho mã nguồn tin cậy và khi tổ chức chấp nhận quyền điều khiển host Docker daemon.

## 10. Storage, cache và hiệu năng của DinD

Mỗi job DinD thường tạo một daemon mới. Điều này giảm xung đột giữa các job nhưng cũng có nghĩa layer cache trong daemon không tự tồn tại qua lần chạy tiếp theo. Các lần build có thể phải tải lại base image và dựng lại layer.

Một số điểm cần quản lý:

- **Dung lượng:** build image lớn tạo nhiều layer và container tạm; hãy theo dõi dung lượng đĩa của runner host và DinD service.
- **Layer cache:** nếu cần cache qua nhiều job, dùng BuildKit/Buildx với registry cache thay vì giả định daemon sẽ giữ layer.
- **Storage driver:** dùng storage driver được Docker hỗ trợ và phù hợp với kernel; theo dõi lỗi overlay filesystem và dung lượng.
- **Concurrency:** nhiều daemon đồng thời làm tăng CPU, memory và disk I/O; giới hạn số job song song.
- **Certificate volume:** tránh dùng một thư mục certificate có thể bị nhiều job ghi đồng thời nếu runner giữ volume qua các build.
- **Dọn dẹp:** ưu tiên VM dùng một lần; nếu dùng host lâu dài, cần quy trình dọn image/container/volume và giám sát dung lượng.
- **Build context:** dùng `.dockerignore` để loại `node_modules`, thư mục build cũ, file log và dữ liệu không cần thiết khỏi context.

Nếu runner sử dụng TLS certificate volume lâu dài và có nhiều job đồng thời, GitLab cũng mô tả cách dùng Unix socket trên một volume tạm được chia sẻ giữa job và DinD service. Cách này tránh việc các job cùng ghi vào một thư mục certificate persistent. Hãy triển khai theo đúng mẫu dành cho phiên bản runner và executor đang dùng.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `Cannot connect to the Docker daemon` | Sai `DOCKER_HOST`, service chưa sẵn sàng hoặc alias sai | Kiểm tra alias `docker`, cổng 2376/2375 và `docker info` |
| `x509: certificate` hoặc TLS handshake lỗi | Certificate không được chia sẻ hoặc biến TLS không khớp | Kiểm tra mount `/certs/client`, `DOCKER_TLS_CERTDIR`, `DOCKER_CERT_PATH` |
| `permission denied` khi daemon khởi động | Runner chưa bật privileged hoặc cấu hình rootless chưa đủ | Kiểm tra `config.toml`, allowlist service và log runner |
| `operation not permitted` với rootless BuildKit | Seccomp hoặc kernel chặn system call cần thiết | Kiểm tra `BUILDKITD_FLAGS`, chính sách seccomp và user namespace |
| Service health check timeout | Cổng health check sai hoặc daemon khởi động chậm | Khai báo `HEALTHCHECK_TCP_PORT` đúng cổng và xem service log |
| `no space left on device` | Image layer, build context hoặc container tạm chiếm hết dung lượng | Kiểm tra disk runner và giới hạn dung lượng |
| `unauthorized` khi push | Credentials hoặc quyền registry không hợp lệ | Kiểm tra `CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD` và quyền push |
| Docker CLI không tương thích daemon | Phiên bản CLI và DinD lệch nhau | Ghim hai image cùng phiên bản và kiểm tra `docker version` |

Khi điều tra, có thể thêm các lệnh không chứa secret:

```yaml
before_script:
  - docker version
  - docker info
  - echo "Docker host: $DOCKER_HOST"
```

Không in toàn bộ environment hoặc certificate private key vào job log. Nếu cần xem log service, chỉ bật debug trong môi trường thử nghiệm và xác nhận service không ghi credentials ra log.

## 12. Bài thực hành: thiết lập DinD với runner riêng

Thực hiện trong project thử nghiệm. Không sử dụng runner production dùng chung và không cấp secret production cho bài thực hành.

**Bước 1 — Kiểm tra executor.**

Xác định runner đang dùng Docker executor hay Kubernetes executor. Kiểm tra quyền quản trị runner và khả năng cấu hình privileged mode.

**Bước 2 — Tạo runner thử nghiệm.**

Cấu hình runner chuyên dụng với tag `privileged-dind`. Giới hạn runner vào project thử nghiệm và chỉ cho branch được bảo vệ sử dụng. Bật privileged theo đúng executor và mount certificate directory.

**Bước 3 — Khai báo job image và service.**

Dùng Docker CLI image và DinD service có cùng phiên bản. Đặt alias `docker` và cấu hình `DOCKER_HOST` tới cổng TLS 2376.

**Bước 4 — Xác minh TLS.**

Chạy `docker version` và `docker info`. Xác nhận client kết nối được daemon. Thử đổi cổng hoặc bỏ certificate mount trong nhánh thử nghiệm để nhận diện lỗi kết nối.

**Bước 5 — Build image.**

Tạo Dockerfile nhỏ, build image với tag chứa commit SHA. Chạy container kiểm tra đơn giản và xác nhận lệnh kết thúc thành công.

**Bước 6 — Push lên registry thử nghiệm.**

Đăng nhập bằng CI/CD variables hoặc predefined variables. Push image vào Container Registry của project. Xác nhận tag xuất hiện và không in password ra log.

**Bước 7 — Kiểm tra ranh giới quyền.**

Tạo pipeline từ một nhánh chưa được bảo vệ hoặc merge request thử nghiệm. Xác nhận runner privileged không nhận job đó và secret phát hành không được cấp.

**Bước 8 — Thử phương án rootless.**

Cấu hình runner với `services_privileged` và `allowed_privileged_services`, chỉ cho phép image rootless DinD. Chạy lại bài build và so sánh khả năng tương thích, log và quyền runner.

**Bước 9 — Thử BuildKit rootless.**

Dùng `moby/buildkit:rootless` để build và push image. Quan sát yêu cầu system call của runner và so sánh mức cấu hình với DinD.

Khi hoàn thành, người học cần giải thích được:

1. Docker CLI và Docker daemon nằm ở những container nào trong DinD?
2. Vì sao Docker executor thường cần `privileged = true` để chạy DinD?
3. Privileged mode làm thay đổi ranh giới bảo mật của host như thế nào?
4. Vì sao TLS không loại bỏ rủi ro của privileged mode?
5. Tại sao phải dùng alias `docker` và `DOCKER_HOST` thay vì `localhost`?
6. `services_privileged` và `allowed_privileged_services` giúp thu hẹp quyền ra sao?
7. Khi nào nên chọn BuildKit rootless thay vì DinD?
8. Vì sao Docker socket binding không tương đương một daemon riêng cho từng job?

## 13. Nguyên tắc thiết kế

Hãy xem runner privileged là tài nguyên bảo mật cao. Chỉ bật quyền này khi pipeline thực sự cần Docker daemon lồng nhau; giới hạn runner vào project và nhánh tin cậy; ưu tiên VM dùng một lần; pin phiên bản image; dùng TLS; kiểm soát secret, network, volume và tài nguyên host.

Nếu chỉ cần build image từ Dockerfile, hãy đánh giá BuildKit rootless hoặc Buildah trước khi cấp privileged mode. Nếu cần workflow Docker đầy đủ, DinD vẫn là lựa chọn thực tế, nhưng cần quản trị runner và ranh giới cô lập như một phần của thiết kế CI/CD.

## 14. Kết luận

Docker-in-Docker cho phép job sử dụng một Docker daemon chạy trong service container riêng. Cấu hình thường cần Docker hoặc Kubernetes executor, privileged mode, kết nối service qua alias và TLS, cùng certificate volume được chia sẻ giữa client và daemon.

Privileged mode là yêu cầu kỹ thuật quan trọng nhưng làm tăng rủi ro đối với host. Hãy dành runner riêng cho mã nguồn tin cậy, bảo vệ branch và secret, ưu tiên môi trường dùng một lần, giới hạn service được privileged và cân nhắc rootless DinD hoặc BuildKit rootless khi phù hợp. Cấu hình đúng cả phần Docker lẫn quyền runner giúp pipeline đóng gói image ổn định mà vẫn kiểm soát được rủi ro cô lập.

## Tài liệu tham khảo

- [GitLab Docs: Use Docker-in-Docker](https://docs.gitlab.com/ci/docker/docker_in_docker/)
- [GitLab Docs: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Security for self-managed runners](https://docs.gitlab.com/runner/security/)
- [GitLab Docs: Build Docker images with BuildKit](https://docs.gitlab.com/ci/docker/using_buildkit/)
- [Docker Docs: Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities)

