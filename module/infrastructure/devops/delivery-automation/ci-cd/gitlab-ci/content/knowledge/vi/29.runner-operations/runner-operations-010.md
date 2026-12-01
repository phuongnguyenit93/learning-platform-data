# Kiểm tra dữ liệu hoặc thông tin xác thực còn sót sau job

Một CI/CD job có thể kết thúc thành công nhưng dữ liệu nó sử dụng vẫn còn ở runner, cache, artifact, container, volume, log hoặc máy chủ bên ngoài. Điều này đặc biệt quan trọng khi job xử lý token, khóa SSH, file cấu hình cloud, thông tin đăng nhập registry, dữ liệu kiểm thử hoặc bản sao cơ sở dữ liệu.

GitLab Runner thực hiện một số bước cleanup tự động, nhưng không thể suy ra rằng mọi dấu vết đều đã biến mất. Runner có thể dùng storage bền vững giữa các job; script có thể sao chép secret sang thư mục khác; cache và artifact được tải lên hệ thống lưu trữ; log được lưu trên GitLab; container image và build cache có vòng đời riêng. Vì vậy, người vận hành cần biết dữ liệu đi qua đâu, bước nào tự dọn, bước nào cần cấu hình và cách xác minh sau khi job kết thúc.

Bài học thuộc chương **Vận hành runner** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`**. Người học sẽ lập bản đồ dữ liệu còn sót theo executor, kiểm tra workspace, cache, artifact, log, container, volume và credential; thiết kế cleanup trong job; kiểm tra runner host; xử lý secret bị lộ; và chọn cách thu hồi dữ liệu phù hợp với loại storage.

## 1. Phân biệt kết thúc job và xóa dữ liệu

Khi GitLab Runner đánh dấu job hoàn tất, điều đó cho biết quy trình thực thi đã kết thúc theo trạng thái của GitLab. Nó không chứng minh rằng mọi file, bản sao hoặc credential do job tạo ra đã bị xóa khỏi tất cả nơi lưu trữ.

Hãy phân biệt bốn hoạt động:

| Hoạt động | Mục tiêu | Ví dụ |
|---|---|---|
| Cleanup của job | Xóa file tạm và dữ liệu job không cần giữ | Xóa file token được tạo trong workspace |
| Cleanup của executor | Thu hồi container, pod, network hoặc tài nguyên job | Xóa Docker container hoặc Kubernetes pod |
| Retention cleanup | Xóa dữ liệu được lưu ngoài runner theo thời hạn | Hết hạn artifact, xóa package tạm, dọn cache |
| Secure erasure / hủy môi trường | Ngăn dữ liệu còn truy cập được sau khi xử lý | Hủy VM dùng một lần và khóa mã hóa của volume |

Lệnh xóa file như `rm` hoặc `Remove-Item` thường chỉ gỡ tên file khỏi filesystem. Nó không bảo đảm dữ liệu đã bị ghi đè khỏi SSD, snapshot, bản sao lưu, filesystem copy-on-write hoặc storage phân tán. Khi cần bảo đảm mạnh hơn, hãy thiết kế môi trường dùng một lần, mã hóa storage và hủy khóa hoặc volume theo quy trình của nền tảng.

### Dữ liệu có thể còn ở đâu?

```mermaid
flowchart TD
    J[Job đang chạy] --> W[Workspace và thư mục tạm]
    J --> C[Cache và artifact]
    J --> E[Environment variables và secret files]
    J --> R[Container, volume và network]
    J --> L[Job trace và service logs]
    W --> H[Runner host hoặc persistent storage]
    C --> G[GitLab artifact/cache storage hoặc object storage]
    E --> H
    R --> H
    R --> K[Docker registry hoặc image layers]
    L --> G
    G --> P[Retention, access control và deletion policy]
    H --> X[Runner cleanup hoặc host cleanup]
    K --> I[Image retention và registry cleanup]
```

Một lần kiểm tra chỉ trên thư mục project không thể xác minh dữ liệu đã được upload lên GitLab, ghi vào Docker layer, chuyển sang volume hoặc gửi tới dịch vụ bên ngoài.

## 2. Hiểu vòng đời cleanup của GitLab job

GitLab Runner xử lý job theo nhiều bước. Với cấu hình thông thường, luồng chính gồm:

1. Chuẩn bị source và tải repository.
2. Tải cache nếu job được cấu hình.
3. Tải artifact từ job trước nếu có.
4. Chạy `before_script` và `script`.
5. Chạy `after_script` nếu được cấu hình.
6. Upload cache.
7. Upload artifact.
8. Upload dữ liệu báo cáo bổ sung nếu có.
9. Thực hiện cleanup được cấu hình, bao gồm xóa file-type CI/CD variables trong working directory.

Điểm quan trọng là `after_script` chạy **trước** bước upload cache và artifact. Nếu một file secret vẫn nằm trong đường dẫn artifact/cache khi upload diễn ra, file đó có thể được lưu trên GitLab. Ngược lại, file được tạo trong `after_script` cũng có thể bị đưa vào artifact nếu nằm trong đường dẫn được khai báo.

GitLab Runner có cleanup cho file-type variables ở bước cuối. Tuy nhiên, nếu job sao chép nội dung file biến sang một file khác, đưa nó vào cache, ghi ra log hoặc đóng gói vào image, cleanup tự động không xóa các bản sao đó.

### Những giới hạn của after_script

`after_script` hữu ích để dọn file tạm, nhưng không phải cơ chế bảo đảm xóa trong mọi tình huống:

- Các lệnh chạy trong shell mới, tách biệt với `script`; biến shell được export trong `script` không tự có mặt ở đó.
- Job bị hủy khi `before_script` hoặc `script` đang chạy vẫn có thể chạy `after_script`.
- Khi job timeout, `after_script` mặc định không chạy nếu chưa cấu hình thời gian phù hợp.
- Force cancel có thể bỏ qua việc chờ cleanup.
- Lỗi trong `after_script` mặc định không làm job thất bại; cần quyết định rõ cách xử lý lỗi cleanup.
- `after_script` có timeout riêng, mặc định 5 phút.

Nếu cleanup là điều kiện bắt buộc, đặt timeout cho script và cleanup sao cho tổng thời gian không vượt timeout job. Bật cơ chế để lỗi cleanup được thể hiện rõ trong trạng thái job; đồng thời vẫn phải giữ đường dẫn secret ngoài cache/artifact để một lỗi cleanup không vô tình upload secret.

## 3. Phân loại dữ liệu và thông tin xác thực

Trước khi kiểm tra, lập danh sách những loại dữ liệu job có thể tạo hoặc sử dụng.

| Loại dữ liệu | Ví dụ | Nguy cơ còn sót |
|---|---|---|
| Source và build output | Repository checkout, binary, bundle, generated code | Workspace, artifact hoặc Docker layer |
| Dependency cache | npm, Maven, pip, Go modules | Cache có thể chứa config hoặc URL có credential |
| Secret file | SSH private key, kubeconfig, cloud credentials, certificate | Workspace, temp directory, volume hoặc image layer |
| Environment secret | Password, API key, deploy token | Process environment, debug log hoặc file được ghi ra |
| Registry credentials | `.docker/config.json`, token login | Home directory, Docker config, build log |
| Package manager config | `.npmrc`, `pip.conf`, Maven settings | Workspace, home directory hoặc cache |
| Service data | Database dump, test fixture, message queue | Service volume, pod log hoặc persistent storage |
| Container data | Writable layer, Docker volume, build cache | Docker host sau khi container kết thúc |
| Kubernetes data | Pod, `emptyDir`, PVC, Secret | Pod cleanup, volume hoặc cluster resource |
| Logs | Job trace, application log, service log, debug trace | GitLab, log aggregator, runner host |
| Runner credentials | Runner authentication token, certificate | `config.toml`, host filesystem, backup |

Không phải tất cả dữ liệu đều cần xóa. Build artifact có thể phải được giữ lại để phát hành; cache dependency có thể được giữ để tăng tốc; log có thể phải giữ theo chính sách kiểm toán. Mục tiêu là xác định rõ dữ liệu nào cần giữ, ai được truy cập và thời hạn lưu trữ.

## 4. Kiểm tra thông tin xác thực

### Phân biệt token ngắn hạn và secret dài hạn

`CI_JOB_TOKEN` là token do GitLab tạo cho mỗi job. Token này chỉ hợp lệ trong thời gian job chạy và quyền truy cập bị thu hồi khi job kết thúc. Điều đó giúp giới hạn thời gian sử dụng nếu token bị lộ, nhưng không xóa bản sao của token khỏi file, cache hoặc log. Token đã hết hạn vẫn có thể để lộ tên project, URL nội bộ hoặc dữ liệu khác nếu job đã ghi chúng ra.

Các credential khác có vòng đời riêng:

- Personal access token có thể tồn tại cho đến khi bị thu hồi hoặc hết hạn.
- Deploy token và deploy key có thể được dùng qua nhiều pipeline.
- SSH private key, cloud key và kubeconfig có thể không tự hết hạn.
- Credential do vault hoặc cloud identity cấp có thể có lease/TTL riêng.
- Runner authentication token dùng để xác thực runner manager với GitLab; nó không phải token của một job và được lưu trong cấu hình runner.

Nếu phát hiện một secret dài hạn đã được ghi vào nơi không đáng tin cậy, xóa file là chưa đủ. Hãy thu hồi hoặc rotate credential, kiểm tra log truy cập và xác minh các bản sao có thể đã được tạo.

### Masking không phải là xóa

Masked CI/CD variables giúp che giá trị khi được in trong job log theo điều kiện GitLab hỗ trợ. Masking không ngăn mã trong job đọc biến, gửi biến qua mạng, ghi biến vào file hoặc biến đổi giá trị theo cách không còn được mask.

Không dùng các lệnh sau trong pipeline xử lý secret:

```bash
env
printenv
set -x
export
```

Các lệnh trên có thể đưa giá trị biến vào log. Đặc biệt, `CI_DEBUG_TRACE` có thể làm lộ các biến và secret mà job được phép sử dụng. Bật debug trace chỉ trong điều tra có kiểm soát, giới hạn người xem log và xử lý log debug theo quy trình bảo mật trước khi chia sẻ rộng.

Không đưa token thật vào YAML, command-line argument, URL, Dockerfile `ARG`/`ENV`, commit, cache hoặc artifact. Ưu tiên file-type variable, external secrets hoặc cơ chế secret mount của nền tảng. Chỉ cấp quyền và thời hạn tối thiểu cần thiết cho job.

### Kiểm tra mà không in giá trị secret

Khi kiểm tra runner hoặc job, hãy xác minh tên file, quyền truy cập, thời điểm sửa và vị trí lưu. Không dùng `cat`, `type`, `Get-Content`, `env` hoặc `printenv` để dump nội dung có thể chứa credential.

Ví dụ liệt kê tên file có khả năng chứa secret trong workspace:

```bash
find "$CI_PROJECT_DIR" -type f \
  \( -name ".env" -o -name ".npmrc" -o -name "config.json" \
     -o -name "id_rsa" -o -name "id_ed25519" \
     -o -name "*.pem" -o -name "*.key" \) -print
```

Tên file chỉ là dấu hiệu để điều tra, không chứng minh file chứa secret. Một số secret có tên khác hoặc được lưu trong file cấu hình chung. Hãy dùng secret scanner được phê duyệt và cấu hình scanner để không đưa giá trị phát hiện vào log.

## 5. Kiểm tra workspace, cache và artifact

### Workspace

Workspace thường chứa repository checkout, file được tạo trong script, file tải từ job trước và file tạm. Kiểm tra:

- File cấu hình được tạo trong lúc chạy job.
- File secret được copy từ CI/CD variable.
- File dump database hoặc dữ liệu test.
- Thư mục ẩn như `.ssh`, `.aws`, `.kube`, `.docker`.
- File sinh ra ngoài thư mục build nhưng nằm trong home hoặc temp directory.

Không lưu công cụ hoặc secret lâu dài trong builds directory. Không giả định rằng việc job hoàn tất đồng nghĩa mọi file tùy ý mà script tạo trên host đã được xóa.

### Cache

Cache được thiết kế để tái sử dụng dữ liệu giữa các lần chạy. Vì vậy, bất cứ file nào đưa vào cache có thể được job sau khôi phục.

Cấu hình cache nên chỉ rõ dependency cần tái sử dụng:

```yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
```

Không cache toàn bộ home directory, thư mục cấu hình cloud, SSH, Docker credentials hoặc thư mục chứa file secret. Tránh cache cả workspace nếu không có lý do rõ ràng. Kiểm tra file được tạo bởi `after_script` vì chúng vẫn có thể được upload vào cache.

### Artifact

Artifact là output được lưu trên GitLab để chuyển giữa job hoặc tải về. Artifact có thể tồn tại sau khi runner đã dọn container và workspace.

Chỉ đưa output cần giữ vào artifact:

```yaml
build:
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Không khai báo artifact rộng như toàn bộ project hoặc `.`, vì có thể vô tình đóng gói file ẩn và secret. Dùng `expire_in` phù hợp với mục đích lưu trữ, sau đó xác minh chính sách retention của project/instance và object storage nếu có.

### Phân biệt dữ liệu local và dữ liệu server-side

| Vị trí | Ai quản lý cleanup? | Kiểm tra ở đâu? |
|---|---|---|
| Workspace local | Runner, job script hoặc host admin | Builds directory |
| Cache local | Runner và host admin | Cache directory, Docker volume |
| Cache remote | Cache backend/storage policy | Object storage hoặc cache backend |
| Artifact | GitLab retention và người có quyền xóa | Job artifacts, API và storage admin |
| Job log | GitLab job log retention/deletion policy | Job page và quản trị GitLab |
| Package/container registry | Registry retention/cleanup policy | Package hoặc container registry |
| Log tập trung | Hệ thống logging | Log aggregator và retention policy |

Xóa file local không xóa artifact hoặc job log đã upload. Ngược lại, xóa artifact trên GitLab không tự xóa một bản copy mà job đã lưu trong Docker volume hoặc host directory.

## 6. Kiểm tra phần còn lại theo executor

### Shell executor

Shell executor chạy script trực tiếp trên máy cài Runner và có mức cách ly giữa các job hạn chế. Source thường nằm dưới builds directory; cache nằm trong working directory của runner. Các thư mục home, temp, toolchain và file do script tạo có thể tồn tại ngoài workspace.

Theo cấu hình mặc định, source được checkout dưới dạng `<working-directory>/builds/<short-token>/<concurrent-id>/<namespace>/<project-name>` và cache của project nằm dưới `<working-directory>/cache/<namespace>/<project-name>`. Đường dẫn thực tế có thể đổi theo `builds_dir`, `cache_dir` hoặc `GIT_CLONE_PATH` trong cấu hình.

Các vị trí nên kiểm tra trên Linux:

- Working directory của runner.
- Builds directory và cache directory.
- Home của tài khoản chạy service.
- `/tmp` và thư mục tạm do ứng dụng tạo.
- `.ssh`, `.aws`, `.kube`, `.docker`, `.config`.
- Process còn chạy sau job, socket, port hoặc background service.
- Log file và file core dump.

Trên Windows, kiểm tra profile của tài khoản chạy service, `%TEMP%`, thư mục build/cache, credential store và process còn chạy.

Không nên dùng một Shell runner lâu dài để chạy job từ project không tin cậy hoặc từ nhóm người dùng có quyền khác nhau. Nếu job A có thể đọc file mà job B để lại trên cùng host, token và source của B có thể bị lộ. Dùng runner riêng theo trust boundary hoặc môi trường dùng một lần cho workload không tin cậy.

Với runner host tĩnh, có thể cân nhắc feature flag `FF_ENABLE_JOB_CLEANUP` để dọn build directory sau mỗi build. Cơ chế này bổ sung cleanup cho build directory, không thay thế việc dọn cache, home directory, temp, credential store, log hoặc volume bên ngoài. Nếu dùng `GIT_STRATEGY: fetch` để tái sử dụng working copy, chỉ bật trên môi trường mà mọi người có quyền truy cập đều đáng tin cậy; dữ liệu repository/submodule cũ có thể còn trong local copy và reflog.

### Docker executor

Docker executor tạo build container và service container. Helper container thực hiện clone source, cache và artifact. Runner thường dọn các container và network thuộc job, nhưng storage được cấu hình persistent có thể còn lại.

Các vị trí cần kiểm tra:

- Builds directory và cache directory.
- Docker volumes khai báo trong `config.toml`.
- Host-bound mounts.
- Volume có `volume_keep = true`.
- Docker build cache và image layers.
- Container logs và daemon logs.
- Container chạy nền được tạo thủ công trong script.
- Docker credentials và file cấu hình được mount vào job.

Các thư mục trong `volumes = [...]` có thể tồn tại giữa các build. Đặc biệt, volume được giữ lại bằng `volume_keep` cần có quy trình dọn riêng. Runner không thể xóa dữ liệu trong host directory mà tổ chức cố ý mount và giữ lại nếu không có quy trình quản trị tương ứng.

Một số lệnh kiểm kê trên Docker host:

```bash
docker ps -a --filter "label=com.gitlab.gitlab-runner.managed=true"
docker volume ls
docker network ls
docker system df
clear-docker-cache space
```

`clear-docker-cache` giúp xóa container và volume không còn được sử dụng do Runner tạo. Mặc định, script dùng chế độ dọn volume. Script này không xóa Docker images. Để dọn image hoặc build cache, phải kiểm tra riêng những image nào còn được job khác sử dụng.

Không chạy `docker volume prune` hoặc `docker system prune -a` một cách tùy tiện trên Docker daemon dùng chung. Những lệnh prune có thể xóa volume hoặc image không còn được container đang chạy tham chiếu nhưng vẫn được quy trình khác cần đến. Kiểm tra trước, lọc theo label do Runner quản lý và lên lịch dọn theo chính sách storage.

Trên runner dùng chung nhiều project, pull policy `if-not-present` có thể cho phép job dùng lại private image đã được job khác tải xuống, dù job hiện tại không có credential để pull image đó. Hãy chọn pull policy theo trust boundary và chính sách registry; trên runner phục vụ nhiều người dùng, cân nhắc `always` hoặc chỉ cho phép image được quản trị viên tải sẵn với `never`.

Không giữ Docker credentials trong `~/.docker/config.json` hoặc `~/.dockercfg` của tài khoản chạy Runner trên host dùng chung, vì các credential đó có thể sẵn có cho mọi job chạy bằng tài khoản này. Credential helper được gọi trên runner manager host; chỉ cho phép helper và registry thực sự tin cậy.

### Docker-in-Docker và build image

Khi job chạy Docker-in-Docker, Docker daemon có thể có lifecycle riêng với build container. Nếu job sử dụng Docker socket của host, image, volume và build cache có thể nằm trên daemon dùng chung của host.

Không đưa credential vào Docker build context hoặc image layer. Tránh:

- Copy file `.npmrc`, `.docker/config.json` hoặc private key vào image.
- Đưa secret qua Dockerfile `ARG` hoặc `ENV`.
- Ghi token vào build log.
- Để secret trong thư mục build rồi chạy `docker build .`.

Dùng `.dockerignore` để loại file nhạy cảm khỏi build context:

```text
.env
.env.*
.npmrc
.docker/config.json
.ssh/
.aws/
.kube/
.ci-private/
*.pem
*.key
```

Nếu cần credential trong lúc build, sử dụng secret mount của BuildKit hoặc cơ chế tương đương để secret không trở thành một phần của layer cuối. Kiểm tra cả build cache và image history trước khi publish.

### Kubernetes executor

Kubernetes executor tạo một pod cho mỗi job. Pod có build container, helper container và service container nếu job khai báo service. Runner dọn pod sau khi job kết thúc, nhưng tài nguyên khác có thể tồn tại tùy cách cấu hình.

Kiểm tra:

- Pod job còn ở trạng thái running, failed hoặc terminating.
- `emptyDir` và dữ liệu gắn với pod.
- PersistentVolumeClaim (PVC) và PersistentVolume (PV).
- HostPath hoặc volume mount tùy chỉnh.
- Kubernetes Secret, ConfigMap và external secret object.
- Container logs, node logs và log aggregator.
- Tài nguyên được tạo bởi script nhưng không thuộc pod job.

`emptyDir` có vòng đời gắn với pod; PVC có thể tồn tại sau khi pod bị xóa. Việc xóa pod không đồng nghĩa volume backend, snapshot hoặc bản sao lưu đã bị xóa.

Runner có cấu hình `cleanup_resources_timeout` để giới hạn thời gian dọn tài nguyên Kubernetes sau job. Nếu API server hoặc cluster gặp sự cố, pod có thể không được xóa đúng hạn. Người vận hành cần giám sát tài nguyên tồn dư theo namespace và label, đồng thời tránh xóa nhầm pod hoặc PVC đang được workload khác sử dụng.

Giá trị mặc định của `cleanup_resources_timeout` là 5 phút. Nếu tăng thời gian chờ, hãy cân nhắc lượng tài nguyên có thể tồn tại tạm thời trong cluster; nếu giảm quá thấp, cleanup có thể không hoàn tất khi API server hoặc node chậm.

Với Kubernetes node dùng chung, pull policy `IfNotPresent` cũng có thể cho phép job dùng private image đã nằm trong cache node mà không cần credential pull riêng. Đánh giá rủi ro này khi runner phục vụ project có mức tin cậy khác nhau.

Lệnh kiểm kê chỉ hiển thị metadata, không in nội dung Secret:

```bash
kubectl get pods -n "$RUNNER_NAMESPACE" --show-labels
kubectl get pvc -n "$RUNNER_NAMESPACE"
kubectl get secrets -n "$RUNNER_NAMESPACE" \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
```

Không dùng `kubectl get secret -o yaml` trong log hoặc terminal được chia sẻ vì trường `data` có thể chứa giá trị đã base64-encode, không phải dữ liệu được mã hóa an toàn.

### SSH, Instance và Custom executor

Với SSH hoặc Instance executor, job có thể chạy trên máy từ xa. Workspace, home directory, temp directory và credential phụ thuộc tài khoản remote. Kiểm tra cả máy đích và máy Runner manager.

Custom executor có thể tạo VM, container, thư mục hoặc tài nguyên bằng script riêng. Runner không thể biết đầy đủ những tài nguyên ngoài lifecycle mà custom executor quản lý. Hãy thiết kế bước cleanup đối xứng với bước prepare, gắn nhãn tài nguyên theo job ID và có job/daemon quản trị để thu hồi tài nguyên mồ côi.

## 7. Thiết kế cleanup trong job

Dọn file secret do job tạo ngay khi không còn cần. Tạo thư mục riêng với quyền hạn chế, không ghi secret ra console và không đưa thư mục đó vào artifact/cache.

Ví dụ:

```yaml
deploy_test:
  stage: deploy
  variables:
    AFTER_SCRIPT_IGNORE_ERRORS: "false"
  script:
    - umask 077
    - mkdir -p "$CI_PROJECT_DIR/.ci-private"
    - chmod 700 "$CI_PROJECT_DIR/.ci-private"
    - printf '%s' "$DEPLOY_TOKEN" > "$CI_PROJECT_DIR/.ci-private/deploy-token"
    - ./ci/deploy-test.sh "$CI_PROJECT_DIR/.ci-private/deploy-token"
  after_script:
    - rm -f "$CI_PROJECT_DIR/.ci-private/deploy-token"
    - rmdir "$CI_PROJECT_DIR/.ci-private"
  artifacts:
    paths:
      - reports/
    expire_in: 7 days
```

Ví dụ này giả định job script tạo file token riêng trong workspace. `after_script` chạy ở shell mới, nhưng có thể dùng `CI_PROJECT_DIR` để tìm đúng file. Thư mục secret không nằm trong artifact path. `AFTER_SCRIPT_IGNORE_ERRORS: "false"` giúp lỗi cleanup được phản ánh thay vì bị bỏ qua.

Với file-type variable, GitLab Runner tự xóa file biến ở bước cleanup của job. Nếu script copy file đó sang nơi khác, hãy xóa bản sao. Không đưa file-type variable hoặc bản copy vào cache/artifact.

### Dọn dữ liệu tạm bằng trap

Trong Bash, có thể đăng ký cleanup khi shell thoát bình thường hoặc nhận tín hiệu có thể xử lý:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

SECRET_DIR="$CI_PROJECT_DIR/.ci-private"

cleanup() {
  rm -f "$SECRET_DIR/deploy-token"
  rmdir "$SECRET_DIR" 2>/dev/null || true
}

mkdir -p "$SECRET_DIR"
chmod 700 "$SECRET_DIR"
trap cleanup EXIT HUP INT TERM

printf '%s' "$DEPLOY_TOKEN" > "$SECRET_DIR/deploy-token"
./ci/deploy-test.sh "$SECRET_DIR/deploy-token"
```

Trap là lớp bảo vệ bổ sung, không thay thế cleanup ở runner host. Nếu tiến trình bị kill cưỡng bức, máy bị mất điện hoặc container runtime gặp lỗi, trap có thể không chạy. Giữ thêm `after_script` cho các tình huống GitLab hỗ trợ, và dùng môi trường dùng một lần khi dữ liệu nhạy cảm có yêu cầu xóa nghiêm ngặt.

## 8. Kiểm tra job log, service log và dữ liệu debug

Job log có thể chứa nhiều dữ liệu hơn output mà script chủ động in. Ví dụ:

- Command line được echo trong lúc chạy.
- URL có username/password.
- Nội dung exception chứa request header.
- Debug trace liệt kê environment variable.
- Service log ghi connection string hoặc dữ liệu test.
- Build tool ghi registry credential hoặc package URL.
- Shell trace in từng lệnh đã expand biến.

Không bật `CI_DEBUG_TRACE` hoặc `CI_DEBUG_SERVICES` trong pipeline thường ngày. Nếu cần điều tra, giới hạn quyền xem log, chỉ bật trong thời gian ngắn, tránh chạy với credential có quyền rộng và xử lý log sau khi hoàn tất.

Khi secret xuất hiện trong log:

1. Xác định credential nào bị lộ và thời điểm log được tạo.
2. Thu hồi hoặc rotate credential nếu nó còn hiệu lực.
3. Kiểm tra ai có thể xem job log và log aggregator.
4. Xóa hoặc hạn chế log/artifact theo quyền và retention policy.
5. Kiểm tra các bản sao trong cache, package registry, container image và backup.
6. Ghi lại incident và xác minh credential cũ không còn sử dụng được.

Không chỉ dựa vào việc log hiển thị chuỗi `[MASKED]`. Masking có thể không áp dụng khi secret bị biến đổi hoặc được mã hóa/format lại trước khi in.

## 9. Dọn runner host và tài nguyên tồn dư

Host administrator cần có quy trình kiểm tra định kỳ, tách biệt với cleanup trong job.

### Linux host

Xác định chính xác builds/cache directory trong `config.toml` và working directory của runner. Sau đó kiểm tra file cũ theo thời gian, dung lượng và quyền truy cập:

```bash
find "$RUNNER_BUILDS_DIR" -type f \
  \( -name ".env" -o -name ".npmrc" -o -name "id_rsa" \
     -o -name "*.pem" -o -name "*.key" \) -print

find "$RUNNER_TEMP_DIR" -type f -mtime +1 -print
du -sh "$RUNNER_BUILDS_DIR" "$RUNNER_CACHE_DIR"
```

`RUNNER_BUILDS_DIR`, `RUNNER_TEMP_DIR` và `RUNNER_CACHE_DIR` là biến do administrator tự đặt cho script kiểm tra, không phải predefined CI/CD variables. Hãy thay bằng đường dẫn thực tế đã xác minh.

Không xóa toàn bộ builds/cache directory khi runner đang có job hoạt động. Hãy pause/drain runner, đối chiếu thư mục với job đang chạy, rồi mới dọn theo tuổi và ownership. Tránh dùng pattern quá rộng có thể xóa dữ liệu của project khác.

### Windows host

Dùng PowerShell để liệt kê metadata mà không đọc nội dung file:

```powershell
Get-ChildItem -LiteralPath $RunnerBuildsDir -Force -Recurse -File |
  Where-Object {
    $_.Name -match '(^\\.env$|\\.npmrc$|id_rsa|id_ed25519|\\.pem$|\\.key$)'
  } |
  Select-Object FullName, Length, LastWriteTime
```

Kiểm tra profile của service account, thư mục TEMP, credential store và process còn chạy. Chỉ xóa file sau khi xác nhận không còn job sử dụng và đúng owner/path.

### Docker host

Kiểm tra dung lượng và tài nguyên do Runner quản lý trước khi prune:

```bash
docker system df
docker ps -a --filter "label=com.gitlab.gitlab-runner.managed=true"
docker volume ls
clear-docker-cache space
```

Lên lịch `clear-docker-cache` để thu hồi container và volume không sử dụng. Nếu runner dùng rootless Podman, chạy lệnh bằng đúng user sở hữu storage. Không chạy cleanup bằng root nếu Podman data thuộc một user khác; lệnh có thể nhìn thấy storage trống và bỏ sót dữ liệu thật.

Docker images và build cache cần quy trình dọn riêng. Giữ các image được dùng thường xuyên để tránh pull/build lặp, nhưng đặt giới hạn dung lượng và retention. Với Docker daemon dùng chung, chỉ dọn tài nguyên có thể xác định chắc chắn thuộc runner/job mục tiêu.

### Kubernetes cluster

Giám sát pod job tồn dư, PVC, Secret và log trong namespace runner. Dùng label hoặc owner reference để xác định resource thuộc job nào. Không xóa tất cả PVC hoặc Secret trong namespace chỉ vì một job đã hoàn tất; namespace có thể chứa cấu hình và tài nguyên dùng chung.

Nếu pod ở trạng thái terminating lâu, kiểm tra finalizer, node availability, API permissions và log Runner trước khi xóa cưỡng bức. Việc xóa cưỡng bức có thể để lại process hoặc mount chưa được thu hồi ở node.

## 10. Bảo vệ runner authentication và cấu hình

Runner authentication token khác với `CI_JOB_TOKEN`. Runner token được lưu trong cấu hình runner manager và dùng để runner kết nối GitLab. Nó có thể tồn tại lâu hơn một job và không tự bị thu hồi khi job kết thúc.

Các nguyên tắc:

- Chỉ tài khoản quản trị runner được đọc `config.toml` và file certificate.
- Không mount `config.toml` hoặc runner token vào build container.
- Không cho job đọc Docker socket hoặc host credential store nếu không cần thiết.
- Không dùng chung home directory chứa credential giữa job không cùng trust boundary.
- Dùng runner riêng hoặc runner ephemeral cho project không tin cậy.
- Thu hồi và thay runner token nếu file cấu hình bị lộ.
- Bảo vệ backup của runner config như một secret store.

Người có quyền truy cập host runner có thể đọc source code đã checkout và thông tin xác thực runner. Hạn chế quyền truy cập hệ điều hành, log và backup tương ứng.

## 11. Xử lý khi phát hiện dữ liệu hoặc credential còn sót

Khi phát hiện file bất thường sau job, không xóa ngay trước khi hiểu nguồn gốc nếu có thể cần điều tra. Ghi nhận metadata an toàn, xác định job ID, project, runner, executor và loại storage. Tránh sao chép nội dung secret vào ticket hoặc log điều tra.

### Runbook xử lý

1. **Khoanh vùng.** Pause runner hoặc ngăn job mới chạy trên máy bị nghi ngờ; giữ các job hợp lệ khác trên runner fleet.
2. **Xác định dữ liệu.** Phân loại file là source, artifact, cache, secret, log hay runner credential.
3. **Xác định bản sao.** Kiểm tra workspace, home, temp, volume, image layer, cache backend, artifact, registry và log aggregator.
4. **Đánh giá hiệu lực credential.** Phân biệt token ngắn hạn với secret dài hạn; xác định quyền và thời điểm có thể bị truy cập.
5. **Thu hồi hoặc rotate.** Thu hồi PAT, deploy token, SSH key, cloud key, kubeconfig hoặc runner token nếu bị lộ.
6. **Xóa bản sao theo chính sách.** Xóa artifact/cache/log/package hoặc volume ở đúng hệ thống sở hữu chúng; xử lý snapshot và backup theo retention.
7. **Làm sạch hoặc thay runner.** Nếu không thể xác minh trạng thái host, tái tạo máy từ image sạch và cấp credential mới.
8. **Xác minh.** Chạy một job kiểm tra không dùng secret thật; xác nhận file cũ không còn ở vị trí quản lý và credential cũ không còn hiệu lực.
9. **Ghi nhận.** Lưu thời gian, phạm vi, nguyên nhân, hành động và người phê duyệt theo quy trình incident.

Nếu secret chỉ tồn tại trong một file local đã được xác minh và chưa được upload, có thể xóa file theo quy trình host. Nếu secret từng được ghi vào log, artifact, cache hoặc image layer, hãy xử lý tất cả bản sao đó và rotate credential. Không thể chứng minh an toàn chỉ bằng một lệnh xóa ở runner.

## 12. Bài thực hành: kiểm tra dữ liệu còn sót sau job

Thực hiện trên project thử nghiệm với runner riêng. Dùng token giả, không dùng credential production.

**Bước 1 — Tạo dữ liệu kiểm thử.**

Tạo một file giả lập secret trong thư mục tạm, một file build output, một file cache và một báo cáo artifact.

**Bước 2 — Quan sát trước cleanup.**

Ghi lại tên file và vị trí, quyền truy cập và thời điểm tạo. Không in giá trị secret ra job log.

**Bước 3 — Thêm after_script.**

Cấu hình cleanup xóa file secret tạm. Kiểm tra rằng script cleanup tìm đúng đường dẫn dù chạy trong shell mới.

**Bước 4 — Kiểm tra artifact và cache.**

Chỉ upload thư mục báo cáo/output. Xác nhận file secret không xuất hiện trong artifact hoặc cache được khôi phục bởi job tiếp theo.

**Bước 5 — Kiểm tra job token.**

Dùng `CI_JOB_TOKEN` để gọi endpoint được phép trong job thử nghiệm. Sau khi job hoàn tất, thử lại bằng một môi trường kiểm soát và xác nhận token không còn được chấp nhận.

**Bước 6 — Kiểm tra Docker executor.**

Quan sát container, volume, network và image sau job. Xác định tài nguyên nào Runner đã xóa, tài nguyên nào còn do persistent volume hoặc build cache.

**Bước 7 — Kiểm tra Kubernetes executor nếu có.**

Quan sát pod, PVC và Secret metadata trong namespace runner. Xác nhận pod job đã được dọn và volume bền vững tuân theo retention riêng.

**Bước 8 — Thử tình huống cleanup lỗi.**

Cho lệnh cleanup thất bại trên một file giả lập. Quan sát job status và xác nhận pipeline không upload file nhạy cảm ngoài ý muốn.

**Bước 9 — Thử tình huống hủy.**

Hủy job trong lúc script đang chạy. Kiểm tra `after_script` có thực thi hay không; thử timeout riêng để nhận biết trường hợp cleanup mặc định không chạy.

**Bước 10 — Viết runbook.**

Ghi vị trí dữ liệu theo executor, người chịu trách nhiệm cleanup, lệnh kiểm tra an toàn, retention và cách rotate credential.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao job hoàn tất không có nghĩa mọi dữ liệu đã biến mất?
2. `CI_JOB_TOKEN` khác runner authentication token và PAT như thế nào?
3. Vì sao masked variable vẫn có thể bị lộ?
4. `after_script` chạy ở bước nào so với upload artifact/cache?
5. Vì sao timeout hoặc force cancel có thể làm cleanup không hoàn tất?
6. Vì sao cache và artifact cần được kiểm tra riêng?
7. Volume nào có thể tồn tại sau khi Docker container kết thúc?
8. Vì sao xóa Kubernetes pod không đồng nghĩa xóa PVC?
9. Vì sao Shell executor có rủi ro dữ liệu chéo giữa các job?
10. Khi nào cần rotate credential và tái tạo runner thay vì chỉ xóa file?

## 13. Nguyên tắc vận hành

Biết rõ dữ liệu nào được tạo, nơi lưu, ai sở hữu và thời hạn giữ. Dùng workspace và temp directory có phạm vi theo job; chỉ cache dependency cần tái sử dụng; chỉ artifact output cần lưu. Không dump environment, không bật debug trace tùy tiện và không đưa secret vào image layer hoặc build context.

Dùng `after_script` và cleanup hook cho file tạm, nhưng xác minh cleanup ở runner host và storage backend. Docker volumes, host mounts, Kubernetes PVC, logs, cache và artifacts cần retention riêng. Nếu credential bị lộ, thu hồi hoặc rotate credential, kiểm tra mọi bản sao và xác minh token cũ không còn hiệu lực.

Với workload không tin cậy hoặc yêu cầu xóa dữ liệu nghiêm ngặt, ưu tiên runner dùng một lần, storage mã hóa và hủy môi trường sau job. Không coi lệnh xóa file thông thường là bằng chứng secure erasure.

## 14. Kết luận

Dữ liệu còn sót sau job có thể nằm trong workspace, cache, artifact, log, container, volume, image layer hoặc máy chủ bên ngoài. GitLab Runner có cleanup tự động cho một số tài nguyên và file-type variables, nhưng dữ liệu do script sao chép hoặc đưa sang storage bền vững cần được quản lý riêng.

Kiểm tra theo executor, giới hạn phạm vi cache/artifact, dọn secret file trước upload, bảo vệ runner config và kiểm soát retention. Khi phát hiện secret bị lộ, hãy xử lý cả credential lẫn các bản sao của nó. Một quy trình cleanup tốt kết hợp job script, runner host, storage backend và vòng đời credential.

## Tài liệu tham khảo

- [GitLab Docs: Job execution flow](https://docs.gitlab.com/ci/jobs/job_execution/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: CI/CD variables and security](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Troubleshooting CI/CD variables and debug logging](https://docs.gitlab.com/ci/variables/variables_troubleshooting/)
- [GitLab Docs: CI/CD YAML syntax — after_script](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Docker executor, cache cleanup and persistent storage](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Runner advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: Shell executor](https://docs.gitlab.com/runner/executors/shell/)
- [GitLab Docs: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Docs: Runner security considerations](https://docs.gitlab.com/runner/security/)
