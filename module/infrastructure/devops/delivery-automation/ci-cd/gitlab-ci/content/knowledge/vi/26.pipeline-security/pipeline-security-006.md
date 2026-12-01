# Cô lập Docker socket, tài nguyên máy chủ và mạng nội bộ

Bài học thuộc chương **Bảo mật pipeline** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

GitLab Runner thường chạy job trong container để cung cấp môi trường build nhất quán. Tuy nhiên, container không tự động tạo ra một ranh giới bảo mật tuyệt đối. Nếu job được gắn Docker socket của máy chủ, chạy ở chế độ privileged, mount thư mục host hoặc có thể truy cập mạng nội bộ, mã lệnh trong pipeline có thể vượt khỏi phạm vi dự kiến và tác động đến máy chủ, dữ liệu hoặc dịch vụ khác.

Cô lập pipeline cần kiểm soát đồng thời ba mặt: quyền điều khiển container runtime, tài nguyên máy chủ và kết nối mạng. Mức cô lập phải phù hợp với độ tin cậy của mã nguồn, đặc biệt với pipeline chạy từ merge request hoặc fork không được kiểm soát.

## 1. Ranh giới bảo mật của một job CI

Một job CI có thể tương tác với nhiều lớp hạ tầng:

1. **Tiến trình trong job:** script, compiler, test runner và công cụ build.
2. **Container runtime:** Docker Engine, containerd hoặc runtime mà executor sử dụng.
3. **Máy chủ Runner:** kernel, filesystem, CPU, RAM, thiết bị và các container khác.
4. **Mạng:** GitLab, registry, dịch vụ test, API nội bộ, database và endpoint cloud.
5. **Thông tin xác thực:** token, credential registry, SSH key và secret được cấp cho job.

Khi một job chạy mã không đáng tin cậy, cần giả định mã đó có thể cố đọc file, dò mạng, chiếm tài nguyên hoặc khai thác quyền mà môi trường cung cấp. Mục tiêu của cô lập là giới hạn tác động của job vào đúng workspace và dịch vụ được phép.

```mermaid
flowchart TD
    A[GitLab pipeline job] --> B[Container hoặc executor]
    B --> C[Docker socket / runtime API]
    B --> D[Host kernel và filesystem]
    B --> E[CPU RAM PID và disk]
    B --> F[Mạng và dịch vụ nội bộ]
    C --> G[Container khác hoặc host]
    D --> H[File và credential trên Runner]
    F --> I[Registry database API metadata]
```

Sơ đồ cho thấy container job vẫn có thể ảnh hưởng đến các lớp bên ngoài nếu được cấp đường truy cập tương ứng. Cô lập không chỉ là chọn `image:` trong `.gitlab-ci.yml`; còn phải cấu hình Runner, executor, host và network.

## 2. Vì sao Docker socket là quyền rất nhạy cảm?

Docker daemon thường lắng nghe qua Unix socket `/var/run/docker.sock`. Docker CLI kết nối socket để yêu cầu daemon tạo, chạy, dừng hoặc xóa container, network, volume và image.

Khi cấu hình Runner mount socket của host vào container job:

```toml
[runners.docker]
  volumes = ["/var/run/docker.sock:/var/run/docker.sock", "/cache"]
```

Đây là cấu hình Runner không an toàn cho job không tin cậy; `volumes` được khai báo trong `config.toml` của Runner, không phải keyword của từng job trong `.gitlab-ci.yml`. Job có thể gửi lệnh tới Docker daemon của host. Người có quyền điều khiển daemon thường có thể tạo container mới với quyền cao, mount filesystem của host và truy cập dữ liệu ngoài workspace. Vì vậy, quyền truy cập Docker socket thường tương đương quyền quản trị rất cao trên máy chủ Runner.

Những rủi ro chính:

- Đọc hoặc sửa file trên host thông qua container mới được tạo với bind mount.
- Truy cập filesystem, network hoặc container khác do cùng daemon quản lý.
- Xóa container, volume, image hoặc network dùng chung, gây gián đoạn job khác.
- Đọc dữ liệu cache, credential hoặc artifact còn lưu trên host nếu có đường truy cập.
- Tạo container privileged hoặc gắn thiết bị để mở rộng quyền trên host.

Thêm một job vào nhóm `docker` cũng có thể cấp quyền điều khiển daemon tương tự. Không nên xem socket là một file thông thường chỉ cần giới hạn quyền đọc/ghi; quyền gửi lệnh qua socket là quyền điều khiển runtime.

## 3. Tránh mount Docker socket vào job không tin cậy

Nguyên tắc an toàn là không mount `/var/run/docker.sock` vào job chạy mã nguồn không tin cậy. Đặc biệt, không cấp socket của Runner dùng chung cho pipeline merge request từ fork hoặc nhánh chưa được review.

Nếu một công cụ cần build container image, hãy chọn cách build không cần quyền điều khiển Docker daemon của host, ví dụ:

- BuildKit ở chế độ rootless.
- Buildah hoặc Podman ở chế độ rootless khi môi trường Runner hỗ trợ user namespace và storage driver tương ứng.
- Một builder từ xa riêng biệt, dùng credential giới hạn và chỉ nhận yêu cầu từ pipeline được phép.
- Dịch vụ build chuyên dụng, ephemeral, được xóa sau mỗi pipeline.

Việc chọn builder cần kiểm tra yêu cầu kernel, user namespace, storage, seccomp và quyền của executor. Rootless giảm phạm vi quyền của daemon/build process nhưng không loại bỏ mọi rủi ro; job vẫn cần giới hạn tài nguyên, mạng và credential.

### Ví dụ build image bằng BuildKit rootless

Ví dụ dưới đây tạo OCI image archive làm artifact, không cần gắn Docker socket của host:

```yaml
build_container_image:
  stage: build
  image:
    name: moby/buildkit:rootless
    entrypoint: [""]
  script:
    - |
      buildctl-daemonless.sh build \
        --frontend dockerfile.v0 \
        --local context=. \
        --local dockerfile=. \
        --output type=oci,dest=image.tar
  artifacts:
    paths:
      - image.tar
    expire_in: 1 day
```

Ví dụ giả định Runner hỗ trợ các yêu cầu của BuildKit rootless. Khi cần push lên registry, cấu hình xác thực bằng credential ngắn hạn hoặc file Docker config được tạo an toàn trong job; không đưa token vào Dockerfile, command line hiển thị hoặc artifact. Hãy pin image builder theo digest trong pipeline production và kiểm thử cấu hình với phiên bản GitLab Runner đang dùng.

## 4. Docker-in-Docker và chế độ privileged

Docker-in-Docker (DinD) chạy một Docker daemon riêng trong service container để job có thể gọi Docker CLI tới daemon đó. Cách cấu hình truyền thống thường yêu cầu service DinD chạy ở chế độ privileged:

```yaml
build_image_dind:
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  script:
    - docker info
    - docker build -t "$CI_PROJECT_PATH:$CI_COMMIT_SHA" .
```

Đoạn `.gitlab-ci.yml` này chỉ minh họa client kết nối service DinD. Để TLS hoạt động, Runner cần chia sẻ thư mục chứng chỉ client `/certs/client` theo cấu hình Docker executor. Runner cũng phải được cấu hình cho phép privileged service theo chính sách phù hợp; không nên bật `privileged = true` trên một Runner dùng chung cho mã nguồn không tin cậy.

Ví dụ phần volume cần có trong cấu hình Docker executor khi dùng cơ chế chứng chỉ client của DinD:

```toml
[runners.docker]
  volumes = ["/certs/client", "/cache"]
```

Đường dẫn `/certs/client` được chia sẻ giữa job container và service container để Docker CLI đọc chứng chỉ. Cấu hình này chỉ là một phần của thiết lập DinD; quyền privileged vẫn phải được giới hạn ở Runner/service được phê duyệt.

Chế độ privileged làm giảm đáng kể các lớp cô lập container, cấp thêm capabilities và quyền truy cập thiết bị. Nếu một job có thể kiểm soát service DinD privileged, rủi ro tới host tăng lên. DinD cũng cần cấu hình TLS hoặc mạng riêng phù hợp để tránh client ngoài ý muốn điều khiển daemon.

Nếu tổ chức buộc phải dùng DinD:

- Dùng Runner riêng, ephemeral và chỉ nhận job từ project/ref được tin cậy.
- Hạn chế privileged service theo danh sách image được phép nếu phiên bản Runner hỗ trợ `services_privileged` và `allowed_privileged_services`.
- Không dùng Runner đó cho merge request từ fork hoặc mã chưa review.
- Bật TLS cho kết nối client-daemon và không expose cổng daemon ra mạng ngoài.
- Xóa VM/host hoặc worker sau pipeline để loại bỏ trạng thái còn sót.
- Giới hạn quyền truy cập registry và secret theo job cần thiết.

DinD không nên là lựa chọn mặc định chỉ vì nó thuận tiện để chạy `docker build`. Hãy so sánh với builder rootless hoặc builder từ xa có phạm vi quyền hẹp hơn.

## 5. Không mount thư mục host và thiết bị không cần thiết

Docker bind mount cho phép container truy cập trực tiếp đường dẫn trên host. Ví dụ:

```toml
[runners.docker]
  volumes = ["/cache", "/:/host:ro"]
```

Ngay cả mount read-only cũng có thể làm lộ thông tin nhạy cảm như cấu hình hệ thống, tên người dùng, metadata hoặc file chứa credential. Mount read-write còn cho phép sửa dữ liệu host. Không mount root filesystem `/`, thư mục home của Runner, thư mục cấu hình Docker hoặc thư mục chứa private key vào job thông thường.

Chỉ mount các đường dẫn thật sự cần thiết, chẳng hạn cache được phân vùng riêng và không chứa secret. Workspace của job nên được quản lý bởi Runner, có quyền phù hợp và được dọn sau khi hoàn tất.

Tương tự, không cấp `/dev`, thiết bị host, `/proc` hoặc `/sys` ở chế độ rộng nếu job không có yêu cầu rõ ràng. Không bật `network_mode = "host"`, `pid_mode = "host"` hoặc chia sẻ namespace host cho pipeline thông thường. Các cấu hình này làm giảm ranh giới giữa container và máy chủ.

## 6. Cô lập tài nguyên máy chủ và giới hạn container

Nếu không giới hạn, một job có thể tiêu thụ CPU, RAM, process hoặc disk quá mức, khiến job khác trên cùng Runner bị chậm hoặc thất bại. Linux cgroups giúp giới hạn và đo lường CPU, memory và số process của nhóm tiến trình/container. Disk cần filesystem quota hoặc volume giới hạn; network cần firewall, network policy hoặc egress proxy. Các lớp kiểm soát này phối hợp để ngăn một job làm cạn tài nguyên host hoặc truy cập dịch vụ ngoài phạm vi.

Các nhóm giới hạn quan trọng:

| Tài nguyên | Rủi ro nếu không giới hạn | Biện pháp |
| --- | --- | --- |
| CPU | Vòng lặp hoặc compile song song chiếm CPU host | CPU quota/limit, giới hạn concurrency |
| Memory | OOM làm ảnh hưởng job khác hoặc host | Memory limit, swap policy và theo dõi OOM |
| Process/PID | Fork bomb hoặc tạo quá nhiều tiến trình | PID limit và giới hạn user/process |
| Disk và inode | Log, cache hoặc file tạm làm đầy filesystem | Ephemeral volume, quota, cleanup và giới hạn artifact |
| Network | Flood hoặc tải dữ liệu quá mức | Egress policy, rate limit và giới hạn concurrency |
| Shared memory | Tiêu thụ `/dev/shm` vượt nhu cầu | Đặt `shm_size` phù hợp |

Ví dụ cấu hình Docker executor trong `config.toml`:

```toml
[[runners]]
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
    cpus = "2"
    memory = "2g"
    pids_limit = 256
```

Đây là cấu hình minh họa; tên và kiểu giá trị cần đối chiếu với phiên bản GitLab Runner. Giới hạn container không thay thế giới hạn toàn host. Cần đặt concurrency của Runner phù hợp tổng CPU/RAM, theo dõi disk, và không để nhiều job cùng tranh chấp một dịch vụ test có tài nguyên nhỏ.

### Hạn chế filesystem và quyền tiến trình

Nếu công cụ build cho phép, có thể chạy container bằng user không phải root, filesystem read-only và chỉ cấp thư mục tạm ghi được. Ví dụ với Docker CLI khi tự quản lý container:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 2g \
  --cpus 2 \
  --pids-limit 256 \
  my-build-image@sha256:${APPROVED_IMAGE_DIGEST}
```

Các tùy chọn này là ví dụ về nguyên tắc hardening; chúng phải được điều chỉnh theo yêu cầu ghi file, user ID, thư mục cache và capability của ứng dụng. `APPROVED_IMAGE_DIGEST` phải chứa digest đã được xác minh của image, không phải tag có thể thay đổi. Không sao chép cấu hình mà chưa thử vì một số công cụ cần ghi vào thư mục ngoài `/tmp` hoặc cần capability cụ thể.

## 7. Phân biệt executor và mức cô lập

Executor quyết định cách Runner thực thi job. Mức cô lập khác nhau tùy loại:

| Executor | Mô hình | Lưu ý bảo mật |
| --- | --- | --- |
| Shell | Script chạy trực tiếp trên host Runner | Mức cô lập thấp; job có thể truy cập tài nguyên theo quyền user Runner |
| Docker | Mỗi job chạy trong container | Có namespace/cgroups nhưng vẫn chia sẻ kernel host; cần giới hạn mount, privileged và socket |
| Kubernetes | Job chạy trong Pod | Có thể dùng namespace, securityContext, resource quota và NetworkPolicy; cần cấu hình cluster đúng |
| Instance/VM executor | Job chạy trong máy ảo riêng | Có thể tạo ranh giới mạnh hơn nếu VM ephemeral và không chia sẻ credential/volume |

Docker executor không có nghĩa job đã an toàn tuyệt đối. Container chia sẻ kernel với host; lỗ hổng kernel/runtime hoặc cấu hình mount/privileged sai có thể làm vượt ranh giới. Với pipeline từ nguồn không tin cậy, VM ephemeral hoặc runner tách biệt thường phù hợp hơn container chia sẻ trên host quan trọng.

Shell executor cần đặc biệt thận trọng: một job có thể đọc hoặc sửa file mà user Runner có quyền truy cập. Không chạy job từ fork hoặc mã chưa review trên Shell Runner có credential, source checkout hoặc quyền truy cập hệ thống nội bộ.

## 8. Phân nhóm Runner theo mức độ tin cậy

Không nên dùng cùng một Runner có quyền cao cho mọi loại pipeline. Có thể tách theo mục đích:

- **Untrusted validation runner:** chạy lint/test cho merge request chưa được tin cậy; không có secret production, không Docker socket, không privileged và chỉ có egress cần thiết.
- **Trusted build runner:** chạy build từ branch đã review/protected, có quyền push package hoặc image theo scope hẹp.
- **Deployment runner:** chỉ nhận job triển khai đã được phê duyệt, có kết nối tới môi trường đích và credential tương ứng.

Ví dụ dùng tags để định tuyến job:

```yaml
lint_untrusted:
  stage: test
  tags:
    - untrusted-docker
  script:
    - ./scripts/lint.sh

publish_image:
  stage: publish
  tags:
    - protected-builder
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-image.sh
```

Tags chỉ chọn Runner phù hợp; chúng không tự bảo vệ job. Cần cấu hình Runner là protected khi phù hợp, giới hạn project được phép dùng, tắt quyền untagged jobs nếu không cần và kiểm tra ai có quyền sửa pipeline/runner settings. Không cho pipeline không tin cậy tự chọn tag để chuyển sang Runner có quyền cao.

## 9. Cô lập mạng nội bộ

Job CI thường cần truy cập GitLab, registry, package repository và một số dịch vụ test. Nhưng nếu Runner có kết nối mạng rộng, mã trong job có thể dò hoặc gọi các dịch vụ nội bộ khác như database production, control plane, metadata endpoint hoặc dịch vụ quản trị.

Nguyên tắc:

- Chỉ cho phép job kết nối tới các endpoint cần thiết.
- Không đặt Runner untrusted trong cùng mạng phẳng với production database hoặc control plane.
- Dùng firewall, security group, Kubernetes NetworkPolicy hoặc proxy egress để giới hạn outbound.
- Không bật host network hoặc mount socket chỉ để đơn giản hóa kết nối.
- Tách network cho từng build/job nếu executor hỗ trợ.
- Hạn chế truy cập tới cloud metadata service và endpoint quản trị từ job không tin cậy.
- Dùng DNS và TLS phù hợp; không tắt kiểm tra chứng chỉ để khắc phục lỗi kết nối.

### Ví dụ luồng mạng được phép

```mermaid
flowchart LR
    A[Untrusted Runner] -->|HTTPS allowlist| B[GitLab và dependency registry]
    A -->|DNS và TCP test port| C[Ephemeral test service]
    A -.->|Blocked| D[Production database]
    A -.->|Blocked| E[Cloud metadata/control plane]
    F[Protected deploy Runner] -->|Policy controlled| G[Deployment target]
```

Runner dùng cho merge request chỉ cần truy cập registry và dịch vụ test tạm. Kết nối production được dành cho deploy runner có bảo vệ, theo policy và credential riêng.

## 10. Dịch vụ test trong GitLab CI

GitLab CI có thể khai báo `services` để chạy database, Redis hoặc dịch vụ phụ trợ cho job. Các service container thường được đặt trong mạng của job theo cấu hình Runner và có thể được truy cập qua alias.

Ví dụ:

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
    - name: redis:7-alpine
      alias: cache
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: test_user
    POSTGRES_PASSWORD: test-only-password
    DB_HOST: db
    REDIS_HOST: cache
  script:
    - ./scripts/integration-tests.sh
```

Đây là ví dụ service alias; `test-only-password` chỉ dành cho database tạm trong pipeline và cần khớp với cấu hình ứng dụng test. Service dùng cho test phải là dữ liệu tạm, không trỏ tới database production. Không truyền credential production vào biến job chỉ để integration test có thể kết nối.

Đối với Docker executor, có thể bật network-per-build để các container của một job có mạng riêng. Cần kiểm tra hỗ trợ và cấu hình DNS/network của Runner. Không dùng chung network chứa các container tin cậy và untrusted job nếu job có thể dò cổng hoặc truy cập service ngoài phạm vi.

## 11. Quản lý egress và endpoint nhạy cảm

Ngay cả khi job không thể kết nối trực tiếp production database, nó vẫn có thể thử truy cập dịch vụ nhạy cảm qua outbound internet hoặc private network. Hãy xác định rõ danh sách đích cần thiết:

- GitLab API và GitLab Container Registry.
- Package registry hoặc dependency mirror.
- Dịch vụ test tạm thời.
- Endpoint triển khai chỉ dành cho deploy runner.
- Secret manager hoặc identity provider khi có nhu cầu xác thực.

Nếu dùng proxy egress, cấu hình allowlist theo hostname/IP và port, ghi log truy cập và giới hạn DNS resolution để tránh bypass. IP của dịch vụ cloud có thể thay đổi; nên ưu tiên private endpoint, service tag hoặc cơ chế policy do nền tảng hỗ trợ thay vì hard-code dải IP thiếu cập nhật.

Không cho phép toàn bộ dải mạng nội bộ chỉ vì một job cần truy cập một API. Nếu cần truy cập database test, tạo database/service riêng và chỉ mở port từ runner/job network tương ứng.

## 12. Kết hợp bảo mật socket, tài nguyên và network trong GitLab CI/CD

Một pipeline an toàn cần cả cấu hình job và cấu hình hạ tầng Runner. Ví dụ:

```yaml
stages:
  - validate
  - test
  - build

default:
  image: alpine:3.20
  tags:
    - untrusted-docker

lint:
  stage: validate
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  script:
    - ./scripts/unit-tests.sh

build_archive:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day
```

Đoạn YAML không mount Docker socket, không yêu cầu privileged service và không đưa credential triển khai vào job validate/test. Runner tag `untrusted-docker` phải được cấu hình riêng với volume tối thiểu, resource limit và network policy phù hợp. Nếu job build cần tạo container image, dùng builder rootless hoặc chuyển sang runner chuyên dụng có quyền giới hạn.

Đối với pipeline production, tạo job deploy riêng dùng protected Runner, protected environment và credential chỉ có quyền trên môi trường đích. Không dùng `default` để đưa secret production vào mọi job.

## 13. Xử lý cache, workspace và dữ liệu còn sót

Cache và workspace có thể chứa source code, dependency, file build và đôi khi cả credential nếu script xử lý sai. Khi Runner dùng chung, cần tránh để job sau đọc dữ liệu nhạy cảm của job trước.

- Dùng workspace và volume tạm cho mỗi job; dọn sau khi job hoàn tất.
- Không cache thư mục chứa `.docker/config.json`, `settings.xml` có password, SSH key hoặc file secret.
- Cache dependency theo key có kiểm soát; không dùng cache có thể bị pipeline không tin cậy ghi rồi job release tin cậy sử dụng.
- Tách cache theo project/ref hoặc mức độ tin cậy khi phù hợp.
- Giới hạn dung lượng cache và artifact; đặt expiration và cleanup policy.
- Dùng artifact để chuyển đầu ra đã xác minh giữa job thay vì dựa vào workspace dùng chung.

Cache poisoning có thể xảy ra khi job không tin cậy ghi nội dung mà job tin cậy khôi phục và thực thi. Vì vậy, cache không chỉ là tối ưu hiệu năng; nó còn là một kênh dữ liệu cần ranh giới tin cậy.

## 14. Checklist kiểm tra cấu hình Runner

Khi review một Runner dùng cho pipeline, hãy xác minh:

1. Executor có phù hợp với mức độ tin cậy của mã nguồn không?
2. `privileged` có tắt nếu không thật sự cần không?
3. Có mount Docker socket, root filesystem, home directory hoặc credential host không?
4. Volume được mount có đúng phạm vi và quyền tối thiểu không?
5. Có giới hạn CPU, memory, PID, disk và concurrency không?
6. Container có chạy bằng user không phải root khi khả thi không?
7. Có tránh host network, host PID và thiết bị host không cần thiết không?
8. Runner untrusted có bị chặn truy cập production network và metadata endpoint không?
9. Runner protected có chỉ nhận job từ ref/project được phép không?
10. Workspace, cache và volume có được dọn sau job không?
11. Image và builder có được pin phiên bản/digest và cập nhật bảo mật không?
12. Có log/audit để điều tra truy cập socket, network và resource bất thường không?

## 15. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Job truy cập được container khác | Dùng chung Docker socket hoặc network của host | Bỏ socket mount, tách daemon/network và dùng runner riêng |
| Job có thể đọc file host | Bind mount thư mục rộng hoặc Shell executor dùng user có quyền lớn | Bỏ mount không cần thiết, dùng Docker/VM/Kubernetes executor với quyền hạn chế |
| DinD job có thể ảnh hưởng host | Runner bật privileged trên máy dùng chung | Chuyển sang builder rootless hoặc runner ephemeral chuyên dụng |
| Một job làm các job khác OOM | Thiếu memory limit hoặc concurrency quá cao | Đặt cgroups limit, giảm concurrency và giám sát memory |
| Runner hết disk | Cache, workspace, image hoặc artifact không được dọn | Dùng volume tạm, quota, expiration và cleanup |
| Job MR gọi được production database | Runner có route mạng nội bộ quá rộng | Tách network/runner, dùng egress allowlist và database test riêng |
| Job truy cập cloud metadata | Metadata endpoint không bị chặn | Áp dụng network policy và cấu hình metadata protection ở hạ tầng |
| Rootless builder không chạy | Kernel/user namespace/storage chưa đáp ứng | Kiểm tra cấu hình Runner, kernel và yêu cầu builder; không bật privileged đại trà để chữa lỗi |
| Job không tìm thấy service test | Network-per-build, alias hoặc service config sai | Kiểm tra alias, DNS và cấu hình service trong Runner |
| Cache chứa credential cũ | Cache nhầm thư mục settings hoặc Docker config | Thu hồi/rotate credential, xóa cache liên quan và loại file secret khỏi cache |

## 16. Tình huống tự kiểm tra

**Tình huống 1:** Một job Docker có quyền ghi vào `/var/run/docker.sock`. Vì sao quyền này có thể tương đương quyền quản trị host?

**Trả lời:** Job có thể điều khiển Docker daemon của host, tạo container với quyền cao và mount filesystem host. Vì vậy, quyền điều khiển socket có thể dẫn tới truy cập hoặc thay đổi dữ liệu trên máy chủ Runner.

**Tình huống 2:** Một team muốn dùng DinD cho mọi merge request, kể cả fork. Rủi ro lớn nhất là gì?

**Trả lời:** DinD truyền thống thường cần privileged service. Mã không tin cậy có thể khai thác quyền rộng và ảnh hưởng host hoặc tài nguyên khác. Nên dùng builder rootless hoặc Runner ephemeral riêng cho pipeline tin cậy.

**Tình huống 3:** Runner có 16 job đồng thời nhưng mỗi job không giới hạn memory. Một job chạy vòng lặp cấp phát bộ nhớ làm nhiều job khác bị OOM. Cần kiểm soát nào?

**Trả lời:** Đặt memory limit bằng cgroups cho từng container, giới hạn concurrency theo RAM host và theo dõi OOM. Có thể bổ sung PID và CPU limit để giảm các kiểu cạn tài nguyên khác.

**Tình huống 4:** Job lint từ merge request có thể kết nối tới production database qua private subnet. Cách thiết kế lại là gì?

**Trả lời:** Đưa job vào Runner/network untrusted riêng, chỉ cho egress tới GitLab, registry và dịch vụ test; chặn production subnet và metadata endpoint. Job test cần database tạm thay vì database production.

**Tình huống 5:** Rootless BuildKit không chạy do môi trường kernel thiếu user namespace. Có nên bật privileged cho toàn bộ Runner không?

**Trả lời:** Không. Hãy xác minh yêu cầu kernel và cấu hình executor, chọn builder hoặc VM riêng đáp ứng yêu cầu, và chỉ cấp privileged cho Runner chuyên dụng nếu thực sự cần. Không mở rộng quyền cho pipeline khác.

## Kết luận

Cô lập pipeline cần bảo vệ Docker socket, filesystem host, tài nguyên máy chủ và mạng nội bộ như những ranh giới riêng. Không mount Docker socket hoặc thư mục host rộng vào job không tin cậy; tránh privileged và DinD dùng chung; ưu tiên builder rootless hoặc Runner ephemeral. Dùng cgroups để giới hạn CPU, RAM, PID và disk, tách Runner theo mức độ tin cậy, giới hạn egress và cung cấp dịch vụ test tạm. Khi kết hợp cấu hình `.gitlab-ci.yml` với chính sách Runner và network ở hạ tầng, pipeline có thể thực thi build/test mà không trao quyền vượt quá nhu cầu.
