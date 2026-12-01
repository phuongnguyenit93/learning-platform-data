# Các phương án dựng ảnh không cấp quyền đặc biệt theo môi trường

Pipeline thường cần dựng container image từ Dockerfile rồi đẩy image lên registry để triển khai. Cách quen thuộc là dùng Docker-in-Docker (DinD), nhưng mô hình này thường yêu cầu Runner bật chế độ `privileged`. Chế độ đó nới lỏng ranh giới cô lập của container và làm tăng tác động nếu mã trong job bị kiểm soát hoặc khai thác.

GitLab CI/CD có các cách dựng image không cần bật `privileged`, tiêu biểu là BuildKit rootless và Buildah. Một số môi trường còn có thể dùng Podman rootless hoặc Docker daemon trên host, nhưng quyền truy cập daemon cần được đánh giá như quyền kiểm soát host. Lựa chọn phù hợp phụ thuộc executor, chính sách kernel, khả năng user namespace, cách quản lý credentials và mức độ tin cậy của mã nguồn.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Đóng gói và xuất bản, người học sẽ so sánh các phương án dựng image theo môi trường, cấu hình builder, đẩy image lên registry và nhận diện những trường hợp không bật `privileged` nhưng vẫn có rủi ro quyền hạn cao.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao Docker-in-Docker thường cần `privileged` và rủi ro của quyền này.
- Phân biệt builder không cần Docker daemon với cách dùng Docker daemon trên host.
- Chọn BuildKit rootless, Buildah hoặc Podman theo executor và chính sách môi trường.
- Cấu hình job build và push image lên GitLab Container Registry.
- Nhận diện các yêu cầu về user namespace, seccomp, AppArmor và storage driver.
- Phân biệt `privileged: false` với một ranh giới bảo mật thực sự.
- Quản lý credentials, cache và Dockerfile để giảm nguy cơ lộ bí mật trong quá trình build.

## Hiểu đúng về privileged và Docker-in-Docker

Docker-in-Docker thường chạy một Docker daemon bên trong container của job. Để daemon này tạo container, quản lý namespace, mount filesystem và thiết bị, Runner thường phải cấp chế độ privileged cho service DinD. Cấu hình thường thấy:

~~~yaml
image: docker:cli
services:
  - name: docker:dind
    command: ["--tls=false"]
variables:
  DOCKER_HOST: tcp://docker:2375
  DOCKER_TLS_CERTDIR: ""
build_image:
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
~~~

Đoạn YAML trên chỉ minh họa mô hình DinD; để hoạt động, Runner phải được quản trị viên cấu hình cho phép privileged containers. Việc bật quyền này nằm trong cấu hình Runner, không phải một thuộc tính mà job có thể tự bật hoặc tắt bằng `.gitlab-ci.yml`.

`privileged` cấp cho container quyền gần với host hơn nhiều so với container thông thường. Một Dockerfile hoặc script độc hại có thể tìm cách khai thác daemon, kernel hoặc thiết bị được cấp. Vì vậy, không nên dùng Runner privileged dùng chung cho mã nguồn từ fork hoặc merge request không đáng tin cậy.

Không bật `privileged` cũng chưa chắc an toàn. Nếu job được mount Docker socket của host, job có thể yêu cầu daemon host tạo container với quyền cao hoặc mount filesystem host. Quyền truy cập Docker socket thường tương đương quyền kiểm soát host. Cần phân biệt:

- **Builder daemonless/rootless:** tự dựng image trong môi trường job bằng cơ chế không cần Docker daemon đặc quyền.
- **Docker socket binding:** job dùng Docker daemon của host qua socket; không cần bật privileged cho container job nhưng quyền kiểm soát daemon vẫn rất lớn.
- **Shell executor:** lệnh Docker chạy trực tiếp dưới tài khoản hệ điều hành của Runner; quyền của tài khoản đó quyết định khả năng kiểm soát daemon.

## Bản đồ lựa chọn theo môi trường

| Môi trường Runner | Phương án thường cân nhắc | Điều kiện và điểm cần chú ý |
|---|---|---|
| Docker executor trên Linux | BuildKit rootless hoặc Buildah rootless | Không bật privileged; Runner vẫn phải cho phép các syscall/user namespace mà builder cần |
| Kubernetes executor trên Linux | BuildKit rootless hoặc Buildah rootless trong pod | Kiểm tra Pod Security, seccomp, AppArmor, user namespace, volume và storage |
| Shell executor trên Linux | BuildKit rootless, Podman rootless hoặc Buildah chạy trực tiếp | Cấu hình quyền user và storage trên host; tách Runner khỏi workload không tin cậy |
| Docker executor có Docker socket | Docker CLI kết nối daemon host | Không cần privileged flag nhưng socket cấp quyền rất cao; chỉ dùng trên Runner chuyên dụng, tin cậy |
| Windows Runner | Docker CLI qua named pipe của Docker Engine | Không dùng mô hình rootless Linux; quyền pipe cũng có thể cho phép kiểm soát daemon host |

Hai lựa chọn được GitLab hướng dẫn trực tiếp để dựng image không bật privileged là BuildKit rootless và Buildah. Podman rootless có thể phù hợp khi tổ chức đã dùng Podman, nhưng cần kiểm chứng cấu hình user namespace và storage trên Runner cụ thể.

## BuildKit rootless

BuildKit là engine dựng image được Docker sử dụng. Chế độ rootless chạy builder mà không cần Docker daemon và không yêu cầu bật privileged cho container job. Đây là lựa chọn phù hợp khi cần tiếp tục dùng Dockerfile, registry và cache theo quy trình hiện có.

### Điều kiện môi trường

BuildKit rootless cần kernel và chính sách bảo mật cho phép các tính năng mà rootless builder sử dụng, bao gồm user namespaces và một số thao tác mount. Trên Docker executor tự quản lý, profile seccomp hoặc AppArmor có thể chặn syscall cần thiết dù privileged đang tắt.

GitLab có ví dụ dùng image `moby/buildkit:rootless`, biến `BUILDKITD_FLAGS` và lệnh `buildctl-daemonless.sh`. Tùy môi trường, cờ `--oci-worker-no-process-sandbox` có thể cần để chạy builder bên trong container. Cờ này làm giảm một phần cô lập tiến trình của worker; chỉ dùng khi hiểu tác động và chỉ chạy mã nguồn phù hợp với mức tin cậy của Runner.

Nếu BuildKit báo `operation not permitted`, hãy kiểm tra syscall bị chặn, user namespace, cấu hình Runner và AppArmor. Không khắc phục bằng cách đặt `seccomp:unconfined` một cách rộng rãi; nên điều chỉnh profile có chọn lọc hoặc chọn builder tương thích với chính sách hiện tại.

### Ví dụ build và push lên GitLab Container Registry

GitLab cung cấp các biến `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER` và `CI_REGISTRY_PASSWORD` để job đăng nhập vào Container Registry của project. Ví dụ sau dùng BuildKit rootless:

~~~yaml
build_image:
  stage: build
  image:
    name: moby/buildkit:rootless
    entrypoint: [""]
  variables:
    BUILDKITD_FLAGS: --oci-worker-no-process-sandbox
  script:
    - |
      set +x
      mkdir -p "$HOME/.docker"
      auth="$(printf '%s:%s' "$CI_REGISTRY_USER" "$CI_REGISTRY_PASSWORD" | base64 | tr -d '\n')"
      printf '{"auths":{"%s":{"auth":"%s"}}}\n' "$CI_REGISTRY" "$auth" > "$HOME/.docker/config.json"

      buildctl-daemonless.sh build \
        --frontend dockerfile.v0 \
        --local context=. \
        --local dockerfile=. \
        --output "type=image,name=${CI_REGISTRY_IMAGE}:${CI_COMMIT_SHA},push=true"
~~~

Các bước chính:

1. Dùng image BuildKit rootless và bỏ entrypoint mặc định để GitLab Runner thực thi script của job.
2. Tạo Docker config trong home của job để BuildKit xác thực với registry.
3. Gọi `buildctl-daemonless.sh` để khởi chạy builder cho lần build rồi kết thúc.
4. Đọc Dockerfile và build context từ thư mục project.
5. Push image với tag commit SHA để mỗi commit có một định danh riêng.

`CI_REGISTRY_PASSWORD` là credential ngắn hạn gắn với job; không in giá trị hoặc file config ra log. Nếu dùng registry bên ngoài, lưu thông tin đăng nhập trong CI/CD variables được bảo vệ hoặc dùng cơ chế workload identity mà registry hỗ trợ. Với pipeline từ fork, không cấp credential push vào registry nội bộ nếu mã nguồn chưa được tin cậy.

### Cache và build đa nền tảng

BuildKit hỗ trợ cache và build đa nền tảng. Có thể xuất cache ra registry hoặc dùng cache backend phù hợp với môi trường. Cần đặt cache key theo project, branch hoặc mục đích, tránh chia sẻ dữ liệu build không tương thích giữa các workload có mức độ tin cậy khác nhau.

Build đa nền tảng có thể cần QEMU/binfmt hoặc builder hỗ trợ kiến trúc đích. Các thành phần này đôi khi cần cấu hình ở host hoặc cluster. Không giả định chỉ cần thêm `--platform` là mọi Runner đều có thể build cho kiến trúc khác.

## Buildah rootless

Buildah tạo image OCI/Docker mà không cần Docker daemon. Có thể dùng Buildah trong Docker executor hoặc Kubernetes executor, miễn môi trường cho phép user namespace và các thao tác storage cần thiết.

Với Runner container lồng nhau, storage driver `vfs` thường dễ tương thích hơn overlay trên overlay. `vfs` có thể tốn dung lượng và chậm hơn, nhưng tránh một số vấn đề khi filesystem của builder nằm trên filesystem overlay của host. Nếu môi trường hỗ trợ `fuse-overlayfs` hoặc rootless overlay phù hợp, có thể đánh giá để cải thiện hiệu năng.

### Ví dụ build và push

~~~yaml
build_with_buildah:
  stage: build
  image: quay.io/buildah/stable
  variables:
    STORAGE_DRIVER: vfs
    BUILDAH_FORMAT: docker
  script:
    - |
      set +x
      image_tag="$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
      printf '%s' "$CI_REGISTRY_PASSWORD" |
        buildah login --username "$CI_REGISTRY_USER" --password-stdin "$CI_REGISTRY"
      buildah bud --format "$BUILDAH_FORMAT" -t "$image_tag" .
      buildah push "$image_tag"
~~~

Job đăng nhập registry bằng password qua stdin, build image từ Dockerfile ở gốc repository và push image lên registry. Trong môi trường production, nên pin image builder theo version hoặc digest đã kiểm thử thay vì phụ thuộc một tag mutable.

### Khi nào chọn Buildah?

Buildah phù hợp nếu nhóm muốn một công cụ daemonless, làm việc trực tiếp với OCI image và có thể dùng cùng hệ sinh thái Podman. Cần kiểm tra cấu hình rootless của host hoặc pod, mapping UID/GID, storage driver và quyền truy cập thư mục lưu trữ. Nếu môi trường không hỗ trợ user namespace hoặc mount cần thiết, build có thể lỗi dù job không bật privileged.

## Podman rootless

Podman có thể build và push image mà không cần daemon trung tâm. Ở chế độ rootless, Podman dùng user namespace và storage riêng của người dùng. Đây là lựa chọn tự nhiên nếu đội vận hành đã chuẩn hóa Podman trên máy phát triển hoặc máy build.

Ví dụ lệnh trong job khi image builder đã có Podman và host đã được chuẩn bị cho rootless:

~~~sh
set +x
printf '%s' "$CI_REGISTRY_PASSWORD" |
  podman login --username "$CI_REGISTRY_USER" --password-stdin "$CI_REGISTRY"
podman build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
podman push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

Podman rootless cần user namespace, vùng UID/GID phụ (subuid/subgid) và storage driver phù hợp. Trong container executor, cấu hình này không tự có chỉ vì image chứa lệnh `podman`. Quản trị viên cần chuẩn bị Runner và host; thử build một Dockerfile đại diện trước khi áp dụng cho mọi project.

## Dùng Docker socket hoặc Shell executor

Một số tổ chức muốn giữ nguyên lệnh `docker build` và dùng Docker daemon đã cài trên host. Có thể làm theo hai cách:

- **Docker socket binding:** mount `/var/run/docker.sock` từ host vào container job, sau đó dùng Docker CLI để gửi lệnh đến daemon.
- **Shell executor:** cài Docker CLI trên host Runner và cấp quyền cho tài khoản `gitlab-runner` gọi Docker daemon.

Ví dụ cấu hình Runner cho socket binding (được quản trị viên đặt trong `config.toml`, không đặt trong `.gitlab-ci.yml`):

~~~toml
[runners.docker]
  privileged = false
  volumes = ["/var/run/docker.sock:/var/run/docker.sock", "/cache"]
~~~

Job có thể chạy `docker build` và `docker push` bằng CLI. Dù `privileged = false`, socket cho phép job điều khiển daemon host. Một job có quyền này có thể yêu cầu daemon mount filesystem host hoặc tạo container với cấu hình nguy hiểm. Vì vậy, socket binding không phải phương án rootless và không phù hợp với Runner nhận mã nguồn không tin cậy.

Với Shell executor, tài khoản Runner thường cần quyền truy cập Docker socket hoặc thuộc nhóm `docker`. Quyền nhóm này thường tương đương quyền root trên host. Chỉ dùng trên máy chuyên dụng, tách project theo mức độ tin cậy, không chạy merge request từ nguồn không tin cậy và thường xuyên làm sạch workspace.

## Kubernetes executor

Kubernetes executor tạo pod cho từng job. Pod có thể chạy BuildKit rootless hoặc Buildah mà không yêu cầu pod privileged, nhưng cluster phải cho phép builder thực hiện các thao tác cần thiết.

Trước khi triển khai, cần kiểm tra:

- Pod Security Admission hoặc chính sách tương đương có cho phép user namespace và cấu hình security context cần thiết không.
- Seccomp và AppArmor có chặn syscall hoặc mount mà builder yêu cầu không.
- `runAsNonRoot`, `runAsUser`, `allowPrivilegeEscalation` và capabilities có tương thích với image builder không.
- Volume và storage có đủ dung lượng, quyền ghi và khả năng dọn sau job không.
- Network policy cho phép tải base image và push đến registry cần thiết không.

Không giải quyết lỗi bằng cách đặt pod `privileged: true` hoặc bỏ toàn bộ profile bảo vệ mà chưa đánh giá. Nếu chính sách cluster không thể đáp ứng yêu cầu của builder, hãy chọn builder tương thích hoặc một nhóm Runner chuyên dụng có ranh giới bảo mật phù hợp.

## Windows Runner

Trên Windows, cách tiếp cận thường dùng là Docker CLI kết nối Docker Engine qua named pipe. Đây là cơ chế khác với rootless BuildKit trên Linux. Job có thể không cần `privileged` theo mô hình Linux, nhưng quyền truy cập pipe vẫn có thể cho phép điều khiển daemon trên host Windows.

Nếu cần build Windows container image, dùng Windows Runner và Docker Engine tương thích với loại container đích. Chỉ cấp quyền pipe cho Runner chuyên dụng và project đáng tin cậy; không xem việc không bật privileged flag là bảo đảm cô lập.

## So sánh các builder

| Phương án | Docker daemon | Có cần privileged cho job? | Điểm mạnh | Giới hạn cần kiểm tra |
|---|---|---|---|---|
| BuildKit rootless | Không | Không | Hỗ trợ Dockerfile, cache, build đa nền tảng | User namespace, syscall, seccomp/AppArmor; cờ no-process-sandbox làm giảm cô lập tiến trình |
| Buildah rootless | Không | Không | Daemonless, hỗ trợ OCI image, hợp với hệ sinh thái Podman | UID/GID mapping, storage driver; `vfs` có thể chậm và tốn dung lượng |
| Podman rootless | Không cần daemon trung tâm | Không | CLI build/push quen thuộc, phù hợp hệ sinh thái Podman | Cần chuẩn bị user namespace và storage trên host hoặc pod |
| Docker socket binding | Có, daemon host | Không cần bật flag privileged | Giữ workflow Docker CLI hiện có | Socket cấp quyền rất cao lên host; không dành cho workload không tin cậy |
| Shell executor + Docker | Có, daemon host | Không có container job để bật privileged | Đơn giản nếu host đã có Docker | Quyền Docker của tài khoản Runner gần tương đương root |
| Docker-in-Docker | Daemon trong service container | Thường có | Workflow Docker quen thuộc, daemon riêng theo job | Cần privileged trên Runner; bề mặt tấn công lớn hơn |

Không có builder nào tự động an toàn trong mọi cấu hình. Ranh giới bảo mật còn phụ thuộc Runner host, kernel, user namespace, profile syscall, quyền truy cập registry, nội dung Dockerfile và mức độ tin cậy của commit.

## Lưu ý về Kaniko

Kaniko từng là lựa chọn phổ biến để build image từ Dockerfile mà không cần Docker daemon hoặc privileged mode. Tuy nhiên, repository gốc `GoogleContainerTools/kaniko` đã được archive vào ngày 3 tháng 6 năm 2025 và ở trạng thái chỉ đọc. Vì vậy, không nên mặc định chọn image upstream cũ cho dự án mới mà không đánh giá tình trạng bảo trì và cập nhật bảo mật.

Hiện có các fork tiếp tục bảo trì, nhưng mỗi fork có lịch phát hành, nguồn image và chính sách hỗ trợ riêng. Nếu hệ thống đang dùng Kaniko, hãy kiểm kê phiên bản, nguồn image, bản vá bảo mật và kế hoạch chuyển đổi. Với triển khai mới, nên đánh giá BuildKit rootless hoặc Buildah theo tài liệu GitLab hiện hành.

## Quản lý credentials và nội dung build

Builder không cần privileged vẫn có thể làm lộ secret nếu Dockerfile, script hoặc log xử lý sai. Một số nguyên tắc:

- Dùng `CI_REGISTRY_USER` và `CI_REGISTRY_PASSWORD` hoặc credentials được bảo vệ để đăng nhập registry.
- Không ghi password, token hoặc nội dung file xác thực ra log.
- Không truyền secret bằng `ARG` hoặc `ENV` trong Dockerfile vì giá trị có thể xuất hiện trong image metadata hoặc layer.
- Với BuildKit, dùng secret mount cho dữ liệu chỉ cần trong một bước build, ví dụ file `.npmrc` hoặc credential tải dependency.
- Dùng `.dockerignore` để loại file `.env`, private key, thư mục `.git` và dữ liệu không cần khỏi build context.
- Pin base image theo digest hoặc version đã kiểm thử để giảm thay đổi ngoài dự kiến.
- Chỉ cho phép push tag phát hành từ protected branch hoặc protected tag.
- Quét image và kiểm tra thành phần trước khi đưa lên môi trường triển khai.

Ví dụ BuildKit secret mount trong Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
COPY . .
RUN npm run build
~~~

Lệnh build cần truyền secret file theo cú pháp của BuildKit, ví dụ `--secret id=npmrc,src="$NPMRC_FILE"`. Secret mount chỉ có trong bước `RUN` được chỉ định và không được lưu thành layer như một `COPY` thông thường. Dù vậy, script trong bước đó vẫn có thể in hoặc sao chép secret; cần tin cậy Dockerfile và giới hạn quyền job.

## Chọn phương án theo yêu cầu

Có thể dùng các câu hỏi sau để chọn builder:

1. **Runner có cho phép user namespace và syscall cần thiết không?** Nếu có, thử BuildKit rootless trước; nếu không, đánh giá Buildah rootless hoặc thay đổi Runner có kiểm soát.
2. **Dự án cần tương thích Dockerfile và cache nâng cao không?** BuildKit thường là lựa chọn phù hợp.
3. **Tổ chức đã dùng Podman/Buildah chưa?** Dùng chung công cụ có thể giảm khác biệt giữa máy phát triển và CI.
4. **Có yêu cầu Windows container không?** Dùng Windows Runner và Docker Engine phù hợp; kiểm soát quyền named pipe.
5. **Có mã nguồn không tin cậy trong pipeline không?** Không cấp Docker socket, Shell host daemon hoặc credentials push nhạy cảm cho job đó.
6. **Có bắt buộc giữ Docker CLI không?** Socket binding có thể đáp ứng workflow cũ nhưng chỉ trên Runner chuyên dụng và đáng tin cậy.

## Quy trình triển khai an toàn

Khi chuyển từ DinD privileged sang phương án khác, thực hiện theo thứ tự:

1. Ghi nhận executor, phiên bản Runner, hệ điều hành, kernel và cấu hình storage hiện tại.
2. Phân loại pipeline theo độ tin cậy của branch, merge request, fork và tag phát hành.
3. Chọn builder và kiểm tra yêu cầu user namespace, seccomp, AppArmor, UID/GID mapping và storage.
4. Tạo Runner thử nghiệm không bật privileged, giới hạn project và không gắn Docker socket.
5. Build một image đại diện, bao gồm các bước Dockerfile có mount, cache hoặc tải dependency.
6. Xác thực registry bằng credentials ngắn hạn; kiểm tra image tag và digest sau khi push.
7. Kiểm tra log, layer và image metadata để bảo đảm secret không bị ghi vào image.
8. Thử build thất bại, cache miss, build song song và build từ ref không được bảo vệ.
9. Đo thời gian build, mức sử dụng CPU/bộ nhớ/đĩa và tỷ lệ lỗi trước khi mở rộng.
10. Chuyển từng nhóm project, thu hồi cấu hình privileged cũ khi không còn job cần dùng.

## Lỗi thường gặp và cách khắc phục

### BuildKit rootless báo operation not permitted

Kiểm tra user namespace, seccomp, AppArmor và syscall cần thiết. Xác nhận cấu hình `BUILDKITD_FLAGS` theo môi trường. Không dùng `seccomp:unconfined` như cách sửa mặc định; hãy cho phép syscall cần thiết bằng profile có chọn lọc hoặc thử builder khác.

### Buildah lỗi storage hoặc overlay

Trong môi trường container lồng nhau, thử `STORAGE_DRIVER: vfs`. Kiểm tra dung lượng đĩa và quyền ghi. Nếu cần hiệu năng cao hơn, đánh giá `fuse-overlayfs` hoặc storage driver được host hỗ trợ.

### Không push được image

Kiểm tra `CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, quyền push của project và đường dẫn image. Đảm bảo registry config được tạo đúng định dạng và không bị in ra log.

### Image build thành công nhưng thiếu file

Kiểm tra build context, `COPY`, `.dockerignore` và thư mục làm việc. File nằm ngoài build context không thể được Dockerfile tham chiếu theo cách thông thường.

### Job không privileged nhưng vẫn có quyền host

Kiểm tra Runner có mount Docker socket, host path hoặc thiết bị nhạy cảm không. Kiểm tra quyền tài khoản Shell executor. Loại bỏ socket binding khỏi Runner dành cho workload không tin cậy.

### Secret xuất hiện trong image layer hoặc log

Không dùng `ARG`/`ENV` để truyền bí mật. Dùng BuildKit secret mount hoặc cơ chế secret phù hợp. Nếu credential đã bị lộ, thu hồi hoặc xoay vòng và rà soát image/tag/artifact có chứa bản sao.

## Ghi nhớ

- Docker-in-Docker thường cần Runner privileged; đây là quyền cấu hình ở Runner, không phải một tùy chọn job có thể tự bật.
- BuildKit rootless và Buildah có thể build/push image mà không cần Docker daemon đặc quyền.
- Rootless builder vẫn cần kernel, user namespace, storage và profile syscall tương thích.
- Docker socket binding không bật privileged flag nhưng cấp quyền rất cao lên daemon host; không dùng cho mã nguồn không tin cậy.
- Shell executor có quyền Docker gần tương đương root nếu tài khoản Runner điều khiển daemon.
- Kubernetes cần kiểm tra Pod Security, seccomp, AppArmor, volume và network policy.
- Upstream `GoogleContainerTools/kaniko` đã archive tháng 6 năm 2025; đánh giá trạng thái bảo trì trước khi tiếp tục dùng.
- Không truyền secrets bằng Dockerfile `ARG`/`ENV`; dùng secret mount, giới hạn build context và kiểm soát quyền push.

## Câu hỏi tự kiểm tra

1. Vì sao Docker-in-Docker thường yêu cầu privileged mode và rủi ro của cấu hình này là gì?
2. BuildKit rootless khác Docker socket binding ở ranh giới bảo mật như thế nào?
3. Khi BuildKit rootless báo `operation not permitted`, cần kiểm tra những lớp cấu hình nào?
4. Vì sao Buildah thường dùng `vfs` trong môi trường container lồng nhau và đánh đổi của lựa chọn này là gì?
5. Một job có `privileged: false` nhưng được mount Docker socket. Vì sao job đó vẫn có quyền rất cao trên host?

## Tài liệu tham khảo

- [GitLab: Build Docker images with BuildKit](https://docs.gitlab.com/ci/docker/using_buildkit/)
- [GitLab: Use Docker to build Docker images](https://docs.gitlab.com/ci/docker/using_docker_build/)
- [GoogleContainerTools/kaniko: repository archive notice](https://github.com/GoogleContainerTools/kaniko)

