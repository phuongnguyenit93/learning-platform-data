# Cập nhật image, công cụ và hệ điều hành của máy chạy

GitLab Runner chạy các job CI/CD trên máy chủ, container hoặc pod. Theo thời gian, runner cần được cập nhật để nhận bản vá bảo mật, tương thích với GitLab và runtime, đồng thời duy trì các công cụ build còn được hỗ trợ. Một runner có nhiều lớp phần mềm khác nhau. Nếu cập nhật nhầm lớp, job có thể vẫn dùng công cụ cũ, helper image không tương thích hoặc mất cấu hình sau khi thay container.

Bài học thuộc chương **Vận hành runner** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`**. Người học sẽ phân biệt runner manager, hệ điều hành host, executor, helper image và job image; lập kế hoạch cập nhật theo từng lớp; nâng cấp runner cài bằng package hoặc Docker; cập nhật hệ điều hành và toolchain; kiểm thử trên runner canary; và quay lui khi phiên bản mới gây lỗi.

## 1. Một runner có nhiều lớp cần cập nhật

Tên gọi “runner image” thường được dùng chung cho nhiều loại image, nhưng chúng có vai trò riêng.

| Lớp | Thành phần | Nhiệm vụ | Nơi cập nhật |
|---|---|---|---|
| Runner manager | Binary hoặc container `gitlab-runner` | Kết nối GitLab, nhận job, điều phối executor | Package manager, binary hoặc image `gitlab/gitlab-runner` |
| Host OS | Linux, Windows hoặc macOS trên máy chạy runner | Kernel, driver, thư viện hệ thống, service và runtime | Công cụ quản lý OS hoặc image VM |
| Executor/runtime | Docker Engine, Kubernetes, Shell, SSH | Tạo môi trường thực thi job | Host package, cluster hoặc cấu hình executor |
| Helper image | Image GitLab Runner dùng để clone source, cache và artifact | Thực hiện bước trước/sau script | Gói helper tương ứng hoặc image được cấu hình |
| Job image | Image khai báo trong `.gitlab-ci.yml` | Cung cấp shell, compiler, SDK và công cụ của job | Registry và Dockerfile của toolchain |
| Service image | Image database, cache hoặc dịch vụ phụ trợ | Cung cấp dịch vụ kèm job | Registry và cấu hình `services` |
| Machine image | Image VM hoặc template cho máy autoscale | Tạo máy chạy job mới | Packer, cloud image, autoscaler hoặc node template |

Ví dụ, một runner manager chạy trong container Ubuntu trên máy Linux. Nó dùng Docker executor để tạo job container Node.js và PostgreSQL service container. Khi cập nhật Node.js trong job image, Docker Engine và OS host vẫn giữ nguyên. Khi cập nhật runner manager container, image Node.js trong `.gitlab-ci.yml` cũng không tự đổi.

Với Shell executor, lệnh trong job chạy trực tiếp trên host. Compiler, SDK, Git, Node.js và các công cụ khác thường được cài trên hệ điều hành host. Cập nhật toolchain trên máy Shell executor có thể ảnh hưởng nhiều project cùng lúc.

Với Docker hoặc Kubernetes executor, job dùng userland của image riêng nhưng vẫn phụ thuộc kernel, runtime, network, filesystem và tài nguyên của host/node. Container không thay thế nhu cầu vá OS máy chạy.

## 2. Xác định phiên bản và phạm vi tương thích

GitLab khuyến nghị giữ phiên bản **major.minor** của GitLab Runner trùng với phiên bản major.minor của GitLab instance. Runner cũ hơn đôi khi vẫn kết nối được với GitLab mới, nhưng một số tính năng có thể không hoạt động. Hãy cài các bản patch mới nhất trong nhánh phù hợp để nhận bản sửa lỗi và bảo mật.

Ví dụ, nếu GitLab instance đang ở nhánh `19.2`, hãy duy trì Runner ở nhánh `19.2.x` và theo dõi các bản patch mới. Không nên tự động nhảy qua nhiều major version chỉ vì package repository đã phát hành bản mới hơn.

Nếu repository nằm trên GitLab.com, nền tảng được cập nhật liên tục. Self-managed runner cần được duy trì ở phiên bản hiện hành tương thích, thay vì để quá lâu rồi nâng cấp qua nhiều major version cùng lúc.

Trước khi cập nhật, lập bảng kiểm kê:

| Thông tin | Cần ghi nhận |
|---|---|
| Runner manager | Phiên bản, revision, cách cài đặt và trạng thái service |
| GitLab instance | Phiên bản hoặc offering GitLab.com |
| Executor | Shell, Docker, Kubernetes, SSH hoặc autoscaler |
| Host | OS, bản phát hành, kiến trúc CPU và kernel |
| Runtime | Docker Engine, containerd, Kubernetes version |
| Helper image | Version, architecture, OS variant và registry |
| Job images | Image/tag/digest, ngôn ngữ và toolchain |
| Cấu hình | `config.toml`, certificate, volume, cache và runner tags |
| Phạm vi job | Project, environment và loại workload |

Kiểm tra cả kiến trúc CPU. Image `amd64` không thể tự chạy trên host `arm64` nếu registry không cung cấp manifest đa kiến trúc hoặc runtime không hỗ trợ kiến trúc đó.

File `config.toml` có thể chứa runner authentication token và thông tin kết nối. Giới hạn quyền đọc file, mã hóa bản backup theo chính sách của tổ chức và không đưa token vào ticket, log hoặc repository.

### Kiểm tra phiên bản trên máy

Với runner cài bằng package hoặc binary:

```bash
gitlab-runner --version
gitlab-runner status
systemctl status gitlab-runner
```

Với runner chạy trong Docker:

```bash
docker exec gitlab-runner gitlab-runner --version
docker inspect gitlab-runner
docker logs --tail 100 gitlab-runner
```

Với job Docker executor, biến `CI_RUNNER_VERSION` cho biết phiên bản Runner đã thực thi job. Các lệnh `uname -a` hoặc đọc `/etc/os-release` bên trong job thường mô tả môi trường job container; chúng không nhất thiết mô tả OS host.

## 3. Pin version tag và image digest

Tag image giúp nhận diện phiên bản, nhưng một tag có thể được cập nhật để trỏ sang nội dung khác. Tag `latest` đặc biệt dễ thay đổi theo thời gian.

Trong production:

- Dùng tag có phiên bản cụ thể thay vì `latest`.
- Với image quan trọng, dùng digest để cố định chính xác nội dung đã kiểm thử.
- Nếu dùng tag phiên bản, cấu hình registry để không cho ghi đè tag đã phát hành.
- Ghi lại digest, nguồn build và thời điểm phát hành.
- Cập nhật runner image và job image theo các thay đổi riêng biệt.

Ví dụ trong `.gitlab-ci.yml`:

```yaml
build_application:
  image:
    name: registry.example.com/ci/node-toolchain:2026.12
  script:
    - node --version
    - npm --version
    - npm ci
    - npm run build
```

Tag `2026.12` là tag do tổ chức quản lý. Để bảo đảm tính bất biến, hãy khóa tag trong registry hoặc dùng digest thực tế đã được xác minh.

Không nên thay tag `node:22` hoặc `docker:stable` trong toàn bộ repository mà không kiểm thử. Một major/minor toolchain mới có thể làm thay đổi compiler output, dependency resolution, TLS behavior hoặc định dạng artifact.

## 4. Lập kế hoạch cập nhật theo từng đợt

Cập nhật runner là thay đổi hạ tầng. Một bản cập nhật tốt cần có baseline, nhóm thử nghiệm, bước xác minh và đường quay lui.

Quy trình đề xuất:

1. **Kiểm kê fleet.** Phân loại runner theo OS, executor, kiến trúc, version, tag và project sử dụng.
2. **Xác định mục tiêu.** Chọn rõ cần cập nhật Runner, host OS, Docker Engine, helper image hay job toolchain.
3. **Đọc release notes và support policy.** Kiểm tra breaking changes, runtime, OS lifecycle và helper image.
4. **Chụp trạng thái hiện tại.** Lưu cấu hình, package version, image digest, certificate, volume mapping và thông số máy.
5. **Chọn runner canary.** Dùng runner thử nghiệm có tag riêng, không nhận production job.
6. **Drain runner.** Pause runner để không nhận job mới, chờ job đang chạy hoàn tất rồi mới thay phần mềm hoặc reboot.
7. **Cập nhật một lớp.** Tránh đồng thời thay Runner, OS, Docker Engine và job image nếu chưa có lý do rõ ràng.
8. **Chạy smoke test.** Kiểm tra clone source, shell, cache, artifact, service container, registry, certificate và network.
9. **Mở rộng theo đợt.** Cập nhật nhóm runner nhỏ, theo dõi rồi mới chuyển sang nhóm tiếp theo.
10. **Xác nhận.** Ghi phiên bản, digest, kết quả test và thời điểm triển khai.

```mermaid
flowchart TD
    A[Kiểm kê runner và phiên bản] --> B[Đọc release notes và support matrix]
    B --> C[Backup config, certificate, digest]
    C --> D[Pause runner canary]
    D --> E[Drain job đang chạy]
    E --> F[Cập nhật một lớp phần mềm]
    F --> G[Chạy smoke test]
    G --> H{Tất cả kiểm tra đạt?}
    H -- Không --> I[Quay lui phiên bản hoặc image]
    I --> J[Điều tra và sửa lỗi]
    H -- Có --> K[Mở lại runner canary]
    K --> L[Cập nhật từng nhóm runner]
    L --> M[Theo dõi và ghi nhận]
```

Không cập nhật đồng loạt toàn bộ runner nếu pipeline cần hoạt động liên tục. Duy trì đủ capacity trong khi drain từng nhóm. Nếu chỉ có một runner, hãy chọn cửa sổ bảo trì hoặc chuẩn bị runner thay thế.

## 5. Cập nhật GitLab Runner cài bằng package trên Linux

Với Debian hoặc Ubuntu, GitLab cung cấp package qua repository chính thức. Trước khi cập nhật, kiểm tra phiên bản hiện có và các phiên bản repository cung cấp.

```bash
sudo apt update
apt-cache madison gitlab-runner
gitlab-runner --version
```

Để cài một bản patch cụ thể, chọn version từ repository và cài đồng bộ package helper images nếu package version yêu cầu:

```bash
sudo apt install gitlab-runner=<VERSION>-1 gitlab-runner-helper-images=<VERSION>-1
```

Tên hậu tố package có thể thay đổi theo bản phát hành và repository. Hãy dùng đúng chuỗi phiên bản mà `apt-cache madison` hiển thị. Nếu không cần pin phiên bản cụ thể và đã kiểm tra compatibility:

```bash
sudo apt update
sudo apt install gitlab-runner
```

Với RHEL, Fedora hoặc Amazon Linux, dùng repository RPM chính thức và công cụ quản lý package tương ứng:

```bash
sudo dnf check-update
sudo dnf list gitlab-runner --showduplicates
sudo dnf install gitlab-runner
```

Với hệ thống dùng `yum`, dùng lệnh tương đương theo phiên bản distribution. Trong production, nên chỉ rõ package version và quản lý package lock theo chính sách hệ thống.

Khi cần pin một bản RPM cụ thể, chọn đúng package version mà repository liệt kê, ví dụ:

~~~bash
sudo dnf install gitlab-runner-<VERSION>
~~~

Sau khi cập nhật:

```bash
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
gitlab-runner --version
sudo journalctl -u gitlab-runner -n 100 --no-pager
```

Cập nhật Runner package không đồng nghĩa với nâng cấp toàn bộ OS. Hãy thực hiện OS patching trong một thay đổi riêng để dễ xác định nguyên nhân nếu job bắt đầu lỗi.

### Lưu ý về helper image package

Helper image được Runner sử dụng để clone/fetch repository, tải artifact, khôi phục cache và upload kết quả. Khi cài một phiên bản Runner cụ thể trên một số hệ thống Debian, package `gitlab-runner-helper-images` phải có cùng phiên bản. Nếu hai package lệch nhau, package manager có thể báo dependency conflict hoặc job lỗi ở bước pre-job/post-job.

Nếu dùng helper image tùy chỉnh, phải kiểm tra version, revision, architecture và OS variant tương thích với Runner. Đưa helper image mới lên registry trước khi chuyển Runner sang phiên bản cần image đó.

## 6. Cập nhật GitLab Runner chạy trong Docker

Khi Runner manager chạy trong container, cập nhật bằng cách thay container image. Dữ liệu cấu hình phải nằm trên persistent volume hoặc bind mount, không chỉ trong filesystem tạm của container.

Ví dụ cấu hình ban đầu:

```bash
docker run -d --name gitlab-runner --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:<VERSION_TAG>
```

Trong production, thay `<VERSION_TAG>` bằng tag cụ thể đã kiểm thử. Lưu lại chính xác volume mapping, certificate path, environment variables, port và mount khác của container hiện tại.

Mount `/var/run/docker.sock` cho runner container đồng nghĩa tiến trình Runner có thể điều khiển Docker daemon trên host. Chỉ dùng cấu hình này cho runner và project đáng tin cậy; tách runner chạy workload không tin cậy sang hạ tầng riêng và giới hạn quyền truy cập socket.

Quy trình nâng cấp:

```bash
docker pull gitlab/gitlab-runner:<NEW_VERSION_TAG>
docker stop gitlab-runner
docker rm gitlab-runner

docker run -d --name gitlab-runner --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:<NEW_VERSION_TAG>

docker exec gitlab-runner gitlab-runner --version
docker logs --tail 100 gitlab-runner
```

Các lệnh trên là mẫu. Giữ đúng cấu hình mount của runner hiện tại, bao gồm certificate, session server port hoặc storage cho autoscaler nếu có. Nếu quên mount `/etc/gitlab-runner`, container mới có thể khởi động mà không có cấu hình runner đã đăng ký.

Docker Engine version không cần trùng với version của Runner container. Tuy nhiên, cần duy trì Docker Engine ở bản ổn định được hỗ trợ và kiểm tra compatibility với host OS, executor và workload.

### Tạo custom Runner image để vá base OS

Tổ chức có thể cần cập nhật package của base OS trong Runner image trước khi GitLab phát hành image mới. Khi đó, hãy tạo image riêng dựa trên một tag Runner cố định:

```dockerfile
ARG RUNNER_IMAGE_TAG
FROM gitlab/gitlab-runner:$RUNNER_IMAGE_TAG

RUN apk update && apk upgrade --no-cache
```

Build image từ Runner version đã chọn, quét lỗ hổng, kiểm tra helper image tương ứng và đẩy lên registry nội bộ. Ví dụ lệnh build với tag đã pin:

~~~bash
docker build --build-arg RUNNER_IMAGE_TAG=<VERSION_TAG> \
  -t registry.example.com/infra/gitlab-runner:<VERSION_TAG> .
~~~

Nếu base image dùng Ubuntu thay vì Alpine, phải dùng package manager phù hợp như `apt-get`.

Không chỉ cập nhật `gitlab-runner` image mà bỏ qua helper image. Helper image là một phần của quy trình thực thi job. Nếu custom helper được cấu hình, cần build và publish helper tương ứng trước khi nâng cấp Runner manager.

## 7. Cập nhật hệ điều hành của máy chạy

OS patching có thể bao gồm bản vá bảo mật, kernel, thư viện hệ thống, driver, CA certificates, systemd và container runtime. Phân biệt cập nhật package thông thường với nâng cấp major OS release.

### Linux host

Với Debian/Ubuntu:

```bash
sudo apt update
sudo apt list --upgradable
sudo apt upgrade
```

Với RHEL/Fedora/Amazon Linux dùng DNF:

```bash
sudo dnf check-update
sudo dnf upgrade
```

Sau khi cập nhật kernel hoặc thành phần cần reboot:

1. Pause runner và đợi job đang chạy hoàn tất.
2. Ghi nhận kernel hiện tại bằng `uname -r`.
3. Cài bản cập nhật theo chính sách OS.
4. Reboot trong cửa sổ bảo trì.
5. Kiểm tra kernel mới, service Runner, Docker/container runtime và network.
6. Chạy smoke test trước khi mở runner nhận job.

Nếu OS đã hết vòng đời hỗ trợ, chỉ cài package mới không giải quyết được vấn đề. Hãy lập kế hoạch chuyển sang distribution/release còn được nhà cung cấp và GitLab Runner hỗ trợ.

### Windows host

GitLab Runner hỗ trợ các bản Windows Server theo lifecycle của Microsoft. Với Docker executor dùng Windows containers, phiên bản container image phải tương thích với host OS và isolation mode.

Theo danh sách hỗ trợ hiện hành của GitLab, các bản Windows Server LTSC thường gặp gồm:

| Host OS | Phiên bản |
|---|---|
| Windows Server 2019 | 1809 |
| Windows Server 2022 | 21H2 |
| Windows Server 2025 | 24H2 |

Không nâng cấp Windows host mà chưa kiểm tra helper image và job image tương ứng. Windows container có yêu cầu tương thích riêng; host mới có thể chạy image cũ trong một số cấu hình, nhưng không phải mọi tổ hợp đều hợp lệ.

Ví dụ, cập nhật binary Runner trên Windows theo cách có kiểm soát:

```powershell
Stop-Service gitlab-runner

Copy-Item .\gitlab-runner.exe .\gitlab-runner.exe.previous
# Thay binary bằng bản đã tải và xác minh checksum.

Start-Service gitlab-runner
Get-Service gitlab-runner
.\gitlab-runner.exe --version
```

Thao tác thay binary cần thực hiện bằng tài khoản có quyền phù hợp. Giới hạn quyền ghi vào thư mục và executable Runner để người dùng thông thường không thể thay binary chạy với quyền cao.

### Autoscaled runner và Kubernetes

Nếu runner tạo máy tạm từ autoscaler, cập nhật image/template dùng để tạo máy mới. Không nên chỉ sửa một máy đang chạy vì máy tiếp theo có thể vẫn được tạo từ image cũ.

Với Kubernetes executor, cần xem riêng:

- Image của Runner manager hoặc chart/operator.
- Image helper được Runner sử dụng.
- Image của job và service pod.
- OS/kernel của node pool.
- Kubernetes version, container runtime, CNI và storage driver.

Cập nhật node pool theo rolling strategy, giữ đủ capacity và xác nhận pod job có thể được lập lịch trên node mới. Việc thay image của Runner manager không tự cập nhật image của job pod.

## 8. Cập nhật image công cụ và toolchain cho job

Toolchain thường nằm trong image được khai báo ở `.gitlab-ci.yml` hoặc trong Dockerfile do nhóm phát triển quản lý. Image có thể cung cấp Node.js, Java, Go, .NET SDK, compiler, package manager, Git, Docker CLI hoặc công cụ kiểm thử.

Không nên cài lại công cụ mới nhất ở đầu mỗi job bằng các lệnh `apt-get install` hoặc `npm install -g` không khóa phiên bản. Cách này làm cùng một commit có thể chạy với môi trường khác nhau ở hai thời điểm.

Tạo một image toolchain có version rõ ràng:

```dockerfile
FROM node:<VERSION>-bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       git \
       curl \
    && rm -rf /var/lib/apt/lists/

WORKDIR /workspace
```

Quy trình cập nhật toolchain image:

1. Chọn version mới của runtime/compiler.
2. Cập nhật Dockerfile và lockfile.
3. Build image mới với tag riêng.
4. Quét CVE và kiểm tra nguồn base image.
5. Chạy test, build và packaging trong image mới.
6. Đẩy image lên registry nội bộ.
7. Chuyển một nhóm job sang tag mới.
8. Theo dõi rồi mới cập nhật các project còn lại.

Ví dụ dùng image toolchain mới:

```yaml
unit_tests:
  image: registry.example.com/ci/node-toolchain:2026.12
  script:
    - node --version
    - npm --version
    - npm ci
    - npm test

build_application:
  image: registry.example.com/ci/node-toolchain:2026.12
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Tag trong ví dụ chỉ minh họa cách đặt version. Hãy bảo đảm registry không cho ghi đè tag đã phát hành hoặc dùng digest của image đã kiểm thử.

### Cập nhật service image

Job có thể dùng database hoặc dịch vụ phụ trợ:

```yaml
integration_tests:
  image: registry.example.com/ci/test-toolchain:2026.12
  services:
    - name: postgres:<VERSION>
      alias: db
    - name: redis:<VERSION>
      alias: cache
  script:
    - ./ci/wait-for-services.sh
    - ./ci/integration-tests.sh
```

Service image cũng cần được pin version. Khi cập nhật PostgreSQL, Redis hoặc image khác, kiểm tra compatibility của schema, protocol, health check và client library. Không thay toolchain và service image cùng lúc nếu muốn dễ truy tìm nguyên nhân regression.

## 9. Kiểm tra image, công cụ và hệ điều hành sau cập nhật

Một runner có thể hiện trạng thái online nhưng vẫn không thực thi job đúng. Smoke test cần kiểm tra cả kết nối và chức năng thực tế.

Ví dụ job chẩn đoán:

```yaml
runner_smoke_test:
  stage: test
  image: registry.example.com/ci/diagnostic-tools:2026.12
  script:
    - echo "Runner version: $CI_RUNNER_VERSION"
    - echo "Architecture: $CI_RUNNER_EXECUTABLE_ARCH"
    - uname -a
    - cat /etc/os-release
    - git --version
    - curl --version
    - ./ci/check-registry-access.sh
    - ./ci/check-artifact-upload.sh
```

Đây là ví dụ cho Linux job image. Với Windows job, dùng PowerShell và các lệnh kiểm tra phiên bản tương ứng. Nếu dùng Shell executor, các lệnh hệ điều hành phản ánh host; nếu dùng Docker/Kubernetes executor, chúng thường phản ánh job container.

Checklist xác minh:

| Nhóm | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Runner manager | Phiên bản và service status | Đúng version, service hoạt động |
| GitLab connection | Runner nhận job và gửi trace | Không lỗi TLS, token hoặc network |
| Executor | Tạo được container/pod/shell | Job chạy đúng môi trường |
| Helper image | Clone source, tải cache và artifact | Không có lỗi helper image |
| Toolchain | Runtime/compiler/package manager | Version đúng với policy |
| Registry | Pull image và push nếu cần | Có quyền và kết nối |
| Artifact | Upload/download | Job downstream nhận đúng file |
| Cache | Restore và save | Không lỗi permission hoặc storage |
| OS/runtime | Kernel, Docker, Kubernetes, service | Phiên bản hỗ trợ và service khỏe |
| Security | CA, permission, secret masking | Không lộ token hoặc certificate |

Nên chạy ít nhất một job build, một job dùng cache/artifact, một job có service container và một job trên từng executor/architecture bị ảnh hưởng.

## 10. Những lỗi thường gặp sau khi cập nhật

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Runner online nhưng job fail ở pre-job | Helper image thiếu hoặc không tương thích | Kiểm tra runner log, helper image version, architecture và OS variant |
| Package update báo dependency conflict | Runner và helper image package lệch phiên bản | Cài đồng bộ package version |
| Container mới khởi động nhưng không nhận job | Mất `config.toml`, certificate hoặc mount | Kiểm tra persistent volume và log container |
| Job báo `shell not found` | Job image thiếu shell được Runner hỗ trợ | Bổ sung sh, bash hoặc PowerShell phù hợp |
| Docker executor không tạo được container | Docker Engine, socket, permission hoặc SELinux thay đổi | Kiểm tra Docker daemon, socket mount và policy SELinux |
| Image pull lỗi | Tag không tồn tại, registry auth hoặc pull policy | Kiểm tra image reference, credentials và log pull |
| Job không tương thích sau khi nâng OS | Runtime, kernel, thư viện hoặc architecture thay đổi | Đối chiếu support matrix và chạy canary |
| Windows job lỗi `unsupported Windows Version` | Host/container/helper image không tương thích | Kiểm tra Windows build, isolation mode và helper image |
| Shell job dùng tool version khác | Host package đã đổi hoặc PATH khác | Kiểm tra toolchain trên host và service account |
| Job không tin cậy certificate | CA bundle không được cập nhật hoặc không mount vào runner | Kiểm tra trusted certificate path và CA chain |
| Job mất cache/artifact | Volume, permission hoặc helper post-job lỗi | Kiểm tra log upload/download, storage và quyền thư mục |
| Máy autoscale mới vẫn dùng OS cũ | Template hoặc machine image chưa được thay | Kiểm tra image ID của máy mới và cập nhật template |

Nếu runner dùng custom helper image, GitLab Runner phải tìm được image tương ứng trước khi xử lý job. Khi nâng cấp Runner, hãy chuẩn bị image mới trong registry trước; nếu không, job có thể lỗi với thông báo không tìm thấy helper image.

## 11. Rollback khi phiên bản mới gây lỗi

Trước khi nâng cấp, phải biết cách quay lại phiên bản trước. Cách rollback tùy lớp đã thay đổi:

| Lớp | Cách quay lui |
|---|---|
| Runner package | Cài lại package version trước đó và helper package tương ứng |
| Runner container | Chạy lại image tag/digest cũ với cùng persistent volume |
| Job/toolchain image | Chuyển `.gitlab-ci.yml` về tag/digest trước |
| OS package patch | Khôi phục package theo quy trình OS; reboot nếu cần |
| OS major release | Dùng snapshot hoặc machine image trước cập nhật |
| Autoscale image | Khôi phục template/image ID cũ và tạo lại máy |
| Docker/Kubernetes runtime | Quay lại phiên bản runtime được hỗ trợ, sau khi xác minh tương thích |

Đừng xóa image cũ, package cũ hoặc snapshot trước khi canary và rollout hoàn tất. Với runner container, giữ persistent volume chứa cấu hình; rollback image không có ích nếu cấu hình hoặc certificate đã bị mất.

Nếu job image mới gây lỗi build nhưng runner manager vẫn hoạt động, hãy quay lại toolchain image trước. Không cần hạ cấp Runner manager trong trường hợp lỗi chỉ nằm ở compiler hoặc dependency của job.

Nếu OS major upgrade làm hỏng runtime, snapshot VM hoặc machine image thường là đường rollback đáng tin cậy hơn việc cố hạ từng package. Kiểm tra tính nhất quán của disk, cache và dữ liệu máy trước khi khôi phục snapshot.

## 12. Lập lịch cập nhật định kỳ

Không nên đợi đến khi runner hết hỗ trợ hoặc có lỗ hổng nghiêm trọng mới cập nhật. Thiết lập lịch kiểm tra định kỳ:

- Theo dõi GitLab Runner releases và security advisories.
- Theo dõi support lifecycle của distribution làm base image.
- Kiểm tra Docker Engine/Kubernetes support và compatibility.
- Cập nhật patch OS theo chính sách bảo mật của tổ chức.
- Rebuild toolchain image khi runtime/compiler có bản vá hoặc hết hỗ trợ.
- Quét image và lưu digest của bản đã phát hành.
- Rà soát runner canary và rollout theo từng nhóm.

Một lưu ý về lifecycle: GitLab Runner container image dựa trên Alpine, Ubuntu hoặc UBI và đi theo vòng đời của base distribution. Theo support matrix GitLab hiện hành tại thời điểm soạn bài, Alpine 3.21 đã qua mốc kết thúc phát hành image ngày 22/11/2026. Khi tạo image mới, hãy kiểm tra support matrix trực tiếp và chọn base OS còn được cập nhật bảo mật.

## 13. Bài thực hành: cập nhật một runner canary

Thực hiện trên runner thử nghiệm. Không nâng cấp đồng thời toàn bộ runner production.

**Bước 1 — Ghi nhận baseline.**

Ghi version GitLab Runner, OS, kernel, executor, Docker/Kubernetes version, helper image, toolchain image và runner tags. Lưu cấu hình cùng thông tin volume/certificate cần thiết theo quy định bảo mật.

**Bước 2 — Chọn thay đổi.**

Chọn một mục tiêu duy nhất, ví dụ nâng GitLab Runner patch version hoặc chuyển job sang toolchain image mới. Ghi rõ lý do cập nhật và phiên bản đích.

**Bước 3 — Kiểm tra tương thích.**

Đối chiếu GitLab major/minor, Runner version, OS support, architecture, executor, helper image và runtime. Xác nhận có phương án rollback.

**Bước 4 — Drain runner.**

Pause runner canary, đợi job đang chạy hoàn tất và kiểm tra không còn job đang sử dụng máy. Ghi lại thời điểm bắt đầu bảo trì.

**Bước 5 — Cập nhật.**

Thay package, binary, container image, OS package hoặc job image theo đúng mục tiêu. Giữ nguyên cấu hình runner, certificate, volume và quyền truy cập cần thiết.

**Bước 6 — Chạy smoke test.**

Kiểm tra clone repository, shell, runtime version, pull image, service container, cache, artifact, registry và TLS.

**Bước 7 — Chạy workload đại diện.**

Chạy một pipeline build/test có dependency, một job dùng artifact và một job cần runtime hoặc service đặc thù. Kiểm tra output và thời gian thực thi.

**Bước 8 — Đánh giá.**

So sánh thời lượng job, lỗi, queue time, resource utilization và log với baseline. Nếu kết quả đạt, mở lại runner canary.

**Bước 9 — Rollout theo nhóm.**

Cập nhật một nhóm runner nhỏ, giữ capacity dự phòng và quan sát trước khi cập nhật nhóm tiếp theo.

**Bước 10 — Ghi nhận.**

Lưu version, image digest, OS build, thời điểm cập nhật, kết quả smoke test và phương án rollback.

Khi hoàn thành, người học cần giải thích được:

1. Runner manager image khác job image và helper image ở điểm nào?
2. Vì sao Runner major/minor nên tương thích với GitLab instance?
3. Vì sao cập nhật Runner package không tự cập nhật OS host?
4. Shell executor khác Docker executor về vị trí cài toolchain như thế nào?
5. Vì sao helper image cần tương thích với Runner version, revision và architecture?
6. Vì sao nên pause và drain runner trước khi reboot hoặc thay image?
7. Vì sao không nên dùng `latest` cho runner image production?
8. Khi nào cần cập nhật machine image của autoscaler?
9. Những kiểm tra nào cần có trong smoke test?
10. Khi nào nên rollback toolchain image thay vì rollback Runner manager?

## 14. Nguyên tắc vận hành

Quản lý riêng phiên bản Runner, host OS, runtime, helper image và job toolchain. Giữ Runner major/minor tương thích với GitLab; cập nhật patch có kiểm soát. Pin image và ghi lại digest, tránh tag di động trong production. Với Shell executor, quản lý toolchain trên host; với Docker/Kubernetes executor, quản lý job image và helper image cùng các phụ thuộc của host.

Cập nhật theo canary và rolling batches. Pause, drain, thay một lớp, chạy smoke test rồi mới mở rộng. Duy trì cấu hình, certificate, helper image và image cũ để có thể quay lui. Định kỳ kiểm tra OS lifecycle, runtime compatibility và lỗ hổng của toolchain để runner fleet luôn được hỗ trợ.

## 15. Kết luận

Cập nhật máy chạy GitLab CI/CD không chỉ là thay phiên bản GitLab Runner. Runner manager, host OS, executor/runtime, helper image, job image, service image và machine template có vòng đời và cách cập nhật khác nhau. Xác định đúng lớp giúp tránh thay đổi ngoài ý muốn và tìm nguyên nhân nhanh hơn khi job lỗi.

Giữ Runner tương thích với GitLab, pin image, vá OS theo lifecycle, cập nhật toolchain có kiểm thử và rollout theo canary. Khi có lỗi, quay lui đúng lớp đã thay đổi. Cách vận hành này giúp runner ổn định, bảo mật và duy trì môi trường build có thể tái lập.

## Tài liệu tham khảo

- [GitLab Docs: GitLab Runner versions](https://docs.gitlab.com/runner/)
- [GitLab Docs: Install GitLab Runner using official repositories](https://docs.gitlab.com/runner/install/linux-repository/)
- [GitLab Docs: Run GitLab Runner in a container](https://docs.gitlab.com/runner/install/docker/)
- [GitLab Docs: GitLab Runner support policy](https://docs.gitlab.com/runner/install/support-policy/)
- [GitLab Docs: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Advanced Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: Install GitLab Runner on Windows](https://docs.gitlab.com/runner/install/windows/)
