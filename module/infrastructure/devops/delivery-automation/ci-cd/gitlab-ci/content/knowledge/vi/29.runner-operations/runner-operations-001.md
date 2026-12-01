# Cấu hình GitLab Runner và quản lý thay đổi có kiểm soát

Bài học này thuộc chương **Vận hành runner** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

GitLab Runner là thành phần thực thi job được định nghĩa trong `.gitlab-ci.yml`. Khi số project, loại job và nhu cầu tài nguyên tăng lên, việc vận hành runner cần được quản lý như một hạ tầng CI riêng: chọn đúng phạm vi runner, executor, tags, concurrency, quyền truy cập, chứng thư kết nối, cache, giám sát và quy trình nâng cấp. Một thay đổi nhỏ như bật Docker privileged, tăng concurrency hoặc thay image mặc định có thể ảnh hưởng đến bảo mật và độ ổn định của nhiều pipeline.

Bài học này hướng dẫn cách thiết kế runner pool, đăng ký runner bằng authentication token, cấu hình `config.toml`, lựa chọn executor, giới hạn job được phép chạy, kiểm tra trạng thái và triển khai thay đổi theo từng bước có thể kiểm soát và quay lui.

## 1. GitLab Runner nằm ở đâu trong CI/CD?

GitLab quản lý repository, pipeline graph, job state và artifact metadata. GitLab Runner nhận job phù hợp, chuẩn bị môi trường thực thi, chạy script, thu thập log/artifact và báo kết quả về GitLab.

```mermaid
flowchart LR
    A[Developer push hoặc tạo MR] --> B[GitLab tạo pipeline]
    B --> C[Job chờ runner phù hợp]
    C --> D[Runner nhận job]
    D --> E[Executor tạo môi trường]
    E --> F[Checkout và chạy script]
    F --> G[Upload artifact và log]
    G --> H[GitLab cập nhật job state]
```

Runner không tự quyết định job nào được phép phát hành. Pipeline rules, ref protection, quyền project, protected environment và secrets policy vẫn phải được cấu hình trong GitLab. Runner cung cấp năng lực thực thi và ranh giới môi trường; cấu hình runner sai có thể làm yếu các lớp bảo vệ còn lại.

### Những thành phần cần quản lý

| Thành phần | Trách nhiệm | Câu hỏi vận hành |
| --- | --- | --- |
| GitLab instance/project | Lưu pipeline, job, runner assignment và quyền | Runner được phép phục vụ project/group nào? |
| Runner manager/service | Poll job, quản lý executor và process | Runner có khỏe, cập nhật và kết nối ổn định không? |
| Executor | Tạo môi trường chạy job | Shell, Docker hay Kubernetes phù hợp mức cô lập nào? |
| Runner configuration | Token, URL, tags liên quan cục bộ, concurrency, executor settings | Cấu hình có được backup, review và triển khai có kiểm soát không? |
| Runner host/cluster | CPU, RAM, disk, network và container/VM runtime | Tài nguyên có đủ và được cô lập không? |
| Cache/artifact backend | Lưu dependency cache và kết quả job | Có phân tách dữ liệu tin cậy và retention phù hợp không? |

## 2. Chọn phạm vi runner: instance, group và project

GitLab hỗ trợ runner ở các phạm vi khác nhau. Chọn phạm vi nhỏ nhất đáp ứng nhu cầu giúp giảm số project có thể gửi job tới runner.

| Phạm vi | Ai có thể sử dụng? | Trường hợp phù hợp |
| --- | --- | --- |
| Instance runner | Nhiều project trên GitLab instance, theo cấu hình quản trị | Hạ tầng CI dùng chung cho nhiều nhóm, cần chính sách vận hành tập trung |
| Group runner | Các project trong group hoặc subgroup được phép | Một đơn vị có runner pool và yêu cầu tài nguyên riêng |
| Project runner | Project được gắn runner | Job đặc thù, credential/network riêng hoặc workload cần cô lập |

Ví dụ:

- Runner Linux phổ thông có thể là group runner cho nhiều repository cùng chuẩn build.
- Runner có quyền truy cập hệ thống nội bộ nên được giới hạn ở group/project cần truy cập.
- Runner phát hành production nên tách khỏi runner xử lý merge request từ fork.
- Runner cần GPU hoặc kiến trúc ARM nên có pool riêng với tags thể hiện năng lực.

Không đăng ký một runner đặc quyền ở cấp instance nếu chỉ một project cần nó. Khi runner phục vụ nhiều project, mọi project có quyền gửi job tới runner có thể ảnh hưởng đến host và dữ liệu dùng chung theo executor/cấu hình thực tế.

### Runner locked to project và quyền sử dụng

Khi tạo project runner, cấu hình phạm vi và trạng thái lock phù hợp để runner không bị gán ngoài ý muốn. Với group/instance runner, quản trị viên cần kiểm soát project nào được phép sử dụng. Hãy rà soát runner assignments định kỳ, đặc biệt sau khi chuyển project giữa group hoặc thay đổi quyền thành viên.

## 3. Chọn executor theo mức cô lập và loại workload

Executor quyết định job chạy ở đâu và cách môi trường được tạo. Không có executor tốt nhất cho mọi workload.

| Executor | Cách chạy | Ưu điểm | Hạn chế và lưu ý |
| --- | --- | --- | --- |
| Shell | Chạy lệnh trực tiếp trên host runner | Đơn giản, ít lớp trung gian, phù hợp công cụ nội bộ cố định | Cô lập yếu; job có thể truy cập file/process của user runner và host theo quyền được cấp |
| Docker | Tạo container cho job | Môi trường nhất quán, dễ pin image và dọn container sau job | Container không phải ranh giới bảo mật tuyệt đối; privileged và Docker socket làm tăng quyền rất lớn |
| Kubernetes | Tạo pod cho job trong cluster | Dễ scale, tận dụng quota/namespace và scheduling của Kubernetes | Cần quản lý RBAC, network policy, pod security, storage và cluster capacity |
| Instance / Docker Autoscaler | Cấp máy hoặc instance theo nhu cầu | Có thể tạo môi trường ephemeral và co giãn theo tải | Cần quản lý cloud IAM, image/template, lifecycle, chi phí và dọn máy lỗi |
| SSH | Chạy job trên host từ xa | Dùng được với hạ tầng đã có | Cô lập và quản lý trạng thái khó; cần kiểm soát credential và host chặt |
| Custom | Tích hợp executor theo logic riêng | Linh hoạt cho nền tảng đặc thù | Tổ chức phải tự chịu trách nhiệm triển khai, bảo trì và bảo mật executor |

### Chọn executor theo độ tin cậy của mã

- Shell executor chỉ nên chạy workload tin cậy, có quyền host được giới hạn và không dùng chung với mã từ fork.
- Docker executor phù hợp job phổ thông, nhưng cần tắt privileged nếu không có yêu cầu rõ ràng.
- Kubernetes executor phù hợp môi trường nhiều nhóm nếu namespace, service account, RBAC và network policy được thiết kế đúng.
- Runner ephemeral/autoscaled phù hợp workload không tin cậy hoặc cần cách ly theo job, nhưng image nền và quyền cloud vẫn phải được kiểm soát.
- Runner release/deploy có quyền truy cập production nên dùng pool riêng, tags riêng và project/ref policy chặt.

## 4. Tạo runner và đăng ký bằng authentication token

Quy trình thông thường là tạo runner trong giao diện GitLab hoặc qua API, chọn phạm vi, tags và tùy chọn như run untagged/protected. GitLab cung cấp runner authentication token để runner manager đăng ký và xác thực.

Trên host đã cài GitLab Runner, đăng ký runner bằng token được cấp:

```bash
sudo gitlab-runner register \
  --url "https://gitlab.example.com" \
  --token "$RUNNER_AUTH_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.20" \
  --description "linux-docker-build"
```

Trong ví dụ, `RUNNER_AUTH_TOKEN` được lấy từ quy trình tạo runner của GitLab và được truyền an toàn vào shell. Không ghi token trực tiếp vào script, command history dùng chung, ticket hoặc repository. Tên flag và các bước tương tác có thể khác theo phiên bản GitLab Runner; dùng `gitlab-runner register --help` trên bản đã cài để xác nhận.

### Authentication token và registration token

GitLab có quy trình tạo runner mới và runner authentication token. Các hướng dẫn cũ có thể dùng registration token ở cấp instance/group/project. Với triển khai mới, ưu tiên quy trình tạo runner và authentication token được GitLab hỗ trợ ở phiên bản đang vận hành; không thiết kế hệ thống mới dựa vào registration token legacy nếu instance đã chuyển sang workflow mới.

Authentication token là credential của runner manager. Người có token có thể đăng ký/kết nối runner tương ứng trong phạm vi được cấp. Bảo vệ token như secret: giới hạn người truy cập, không in vào log, không commit và rotate/revoke nếu nghi ngờ lộ.

### Xác minh sau đăng ký

```bash
sudo gitlab-runner list
sudo gitlab-runner verify
sudo gitlab-runner status
```

- `list` hiển thị runner được cấu hình trên host.
- `verify` kiểm tra runner đã đăng ký có thể kết nối với GitLab hay không.
- `status` cho biết trạng thái service runner trên host.

Sau khi verify, chạy một pipeline smoke test với job có tag phù hợp để xác nhận runner thực sự nhận job, tạo executor và upload log/artifact được.

## 5. Cấu hình `config.toml`

GitLab Runner lưu cấu hình local trong `config.toml`. Trên Linux cài bằng package, file thường nằm tại `/etc/gitlab-runner/config.toml`; đường dẫn có thể khác nếu runner được cài ở user mode hoặc truyền tham số `--config`.

Ví dụ cấu hình Docker runner:

```toml
concurrent = 4
check_interval = 3
log_level = "info"

[[runners]]
  name = "linux-docker-build"
  url = "https://gitlab.example.com"
  token = "REDACTED_RUNNER_AUTH_TOKEN"
  executor = "docker"
  limit = 4
  request_concurrency = 2

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    disable_cache = false
    volumes = ["/cache"]
    shm_size = 0
```

`REDACTED_RUNNER_AUTH_TOKEN` chỉ là placeholder để minh họa cấu trúc; file thực tế chứa credential runner và phải được bảo vệ quyền truy cập.

### Các tham số quan trọng

| Tham số | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `concurrent` | Toàn runner process | Tổng số job tối đa mà process runner có thể xử lý đồng thời qua các runner được cấu hình |
| `check_interval` | Toàn runner process | Khoảng thời gian chờ giữa các lần kiểm tra job khi không dùng cơ chế long polling tương ứng |
| `log_level` | Toàn runner process | Mức chi tiết log vận hành |
| `limit` | Một runner entry | Giới hạn số job đồng thời cho runner entry đó |
| `request_concurrency` | Một runner entry | Số request đồng thời dùng để lấy job từ GitLab; ảnh hưởng khả năng tận dụng long polling |
| `executor` | Một runner entry | Loại môi trường thực thi job |
| `image` | Docker executor | Image mặc định khi job không chỉ định image khác |
| `privileged` | Docker executor | Có cấp privileged mode cho container hay không |
| `volumes` | Docker executor | Mount volume vào container job/service |

`concurrent` là giới hạn toàn process, không phải số job cho mỗi runner. `limit` giới hạn riêng một runner entry. Nếu `concurrent` là 8 nhưng runner entry có `limit = 2`, entry đó không nhận quá hai job cùng lúc; các entry khác vẫn chịu giới hạn tổng `concurrent`.

### Không đặt token thật trong ví dụ hoặc repository

`config.toml` chứa runner authentication token. Không commit file thật lên Git, không đính kèm vào artifact và không gửi qua chat/ticket. Backup phải nằm trong kho bí mật có ACL; nếu cần lưu cấu hình trong hệ thống quản lý cấu hình, tách token ra khỏi phần cấu hình không nhạy cảm hoặc dùng cơ chế secret injection của nền tảng.

## 6. Tags, untagged jobs và protected runners

Runner tags xác định loại job mà runner có thể nhận. Job có khai báo `tags` cần một runner có đủ tất cả tag được liệt kê.

Ví dụ job:

```yaml
build-linux:
  stage: build
  tags:
    - linux
    - docker
  image: alpine:3.20
  script:
    - ./scripts/build.sh

deploy-production:
  stage: deploy
  tags:
    - release
    - protected
  script:
    - ./scripts/deploy-production.sh
```

Runner dành cho job build cần có cả `linux` và `docker`. Runner deploy cần có cả `release` và `protected`. Tags là điều kiện matching, không phải một cơ chế phân quyền đủ mạnh nếu người có quyền sửa pipeline có thể yêu cầu tags đó.

### Run untagged jobs

Runner có tùy chọn cho phép hoặc không cho phép job không khai báo tags. Nếu runner được bật `run untagged`, nó có thể nhận job không tag khi các điều kiện khác phù hợp. Với runner chuyên dụng hoặc runner đặc quyền, thường nên tắt nhận untagged để tránh job phổ thông bị điều phối nhầm.

### Protected runner

Protected runner được cấu hình để chỉ nhận job từ protected branches/tags theo chính sách GitLab. Đây là lớp bổ sung khi runner có quyền truy cập tài nguyên nhạy cảm. Hãy kết hợp:

- Protected runner chỉ phục vụ workload cần tin cậy.
- Protected branch/tag kiểm soát ref được cập nhật/tạo.
- Job rules giới hạn nguồn pipeline và loại ref.
- Protected environment giới hạn người deploy.
- Secrets chỉ được cấp cho job có nhu cầu.

Không dùng tag tên `protected` như bằng chứng ref được bảo vệ. Tag runner chỉ là nhãn điều phối; trạng thái protected phải được kiểm tra bằng cấu hình GitLab và, khi cần, `CI_COMMIT_REF_PROTECTED`.

## 7. Cấu hình Docker executor an toàn

Docker executor tạo container để chạy job. Một số cấu hình làm tăng đáng kể quyền của job:

- `privileged = true` cho container nhiều quyền hơn, thường cần cho một số workflow Docker-in-Docker.
- Mount `/var/run/docker.sock` cho phép container điều khiển Docker daemon của host.
- Mount thư mục host chứa credential, source hoặc socket có thể làm lộ dữ liệu giữa job.
- Dùng image `latest` khiến môi trường build thay đổi theo thời gian.

Ví dụ cấu hình tối thiểu hơn cho job không cần privileged:

```toml
[[runners]]
  name = "docker-unprivileged"
  url = "https://gitlab.example.com"
  token = "REDACTED_RUNNER_AUTH_TOKEN"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
    pull_policy = ["if-not-present"]
```

Pin image theo version hoặc digest để có môi trường tái lập. `if-not-present` có thể dùng image đã cache trên host; với yêu cầu kiểm soát chặt, cân nhắc pull policy và registry trust phù hợp để tránh chạy image cũ hoặc bị thay đổi ngoài dự kiến.

### Docker-in-Docker

Một số job cần build container image bằng Docker-in-Docker (DinD). DinD thường cần cấu hình service và runner tương thích; một số thiết lập yêu cầu privileged mode. Không bật privileged cho toàn bộ runner pool nếu chỉ một nhóm job cần nó.

Tạo runner riêng cho DinD, giới hạn project/ref, không dùng cho untrusted MR và kiểm soát image/service version. Nếu tổ chức có builder không cần privileged, cân nhắc dùng thay thế để giảm quyền host.

### Container không phải ranh giới bảo mật tuyệt đối

Docker container chia sẻ kernel host. Một cấu hình sai, kernel vulnerability, privileged mode hoặc socket mount có thể cho phép job tác động đến host hay container khác. Với mã không tin cậy, runner ephemeral/VM isolation hoặc Kubernetes node pool chuyên biệt có thể phù hợp hơn container chia sẻ trên một host lâu dài.

## 8. Kubernetes executor và runner pool theo workload

Kubernetes executor tạo pod cho job trong cluster. Mô hình này hỗ trợ scheduling và giới hạn tài nguyên theo Kubernetes, nhưng cần thiết kế quyền và network riêng.

Các yếu tố cần kiểm soát:

- Namespace riêng cho runner hoặc nhóm workload.
- Service account chỉ có RBAC tối thiểu cần thiết.
- Pod security context, runAsNonRoot và capability phù hợp.
- Resource requests/limits cho CPU và memory.
- Network policy giới hạn truy cập tới GitLab, registry, artifact store và dịch vụ cần thiết.
- Storage class và lifecycle của workspace/cache.
- Không mount service account token nếu job không cần gọi Kubernetes API.
- Tách node pool cho workload tin cậy và không tin cậy khi yêu cầu bảo mật khác nhau.

Runner pool nên được thiết kế theo đặc tính workload thay vì chỉ theo team:

| Pool | Tags gợi ý | Executor | Phạm vi sử dụng |
| --- | --- | --- | --- |
| Linux build phổ thông | `linux`, `docker` | Docker unprivileged | Lint, unit test, build thông thường |
| Windows build | `windows`, `build` | Shell/VM phù hợp | Build .NET hoặc công cụ Windows |
| Container build | `image-build`, `release` | Builder chuyên dụng | Build/push image trên protected ref |
| Production deploy | `deploy`, `production`, `protected` | VM/agent chuyên biệt | Deploy vào môi trường nhạy cảm |
| Untrusted MR | `mr`, `ephemeral` | VM/container ephemeral | Chạy code chưa được tin cậy, không có production secrets |

Không cho pool MR dùng chung credential, cache hoặc filesystem với pool production. Nếu phải chia sẻ hạ tầng vật lý, cần ranh giới ảo hóa và IAM đủ mạnh để ngăn job đọc dữ liệu của workload khác.

## 9. Concurrency, throughput và long polling

Runner capacity ảnh hưởng trực tiếp thời gian chờ pipeline. Tăng concurrency không phải lúc nào cũng làm pipeline nhanh hơn: CPU, RAM, disk I/O, network và registry có thể trở thành nút thắt.

### Phân biệt ba giới hạn

- `concurrent`: tổng số job mà runner process xử lý cùng lúc.
- `limit`: số job tối đa cho một runner entry.
- `request_concurrency`: số request đồng thời của runner entry để lấy job từ GitLab.

Ví dụ:

```toml
concurrent = 8

[[runners]]
  name = "docker-small"
  url = "https://gitlab.example.com"
  token = "REDACTED_TOKEN_A"
  executor = "docker"
  limit = 4
  request_concurrency = 2

[[runners]]
  name = "docker-large"
  url = "https://gitlab.example.com"
  token = "REDACTED_TOKEN_B"
  executor = "docker"
  limit = 4
  request_concurrency = 2
```

Process có thể chạy tối đa tám job tổng cộng; mỗi runner entry tối đa bốn. Request concurrency điều khiển khả năng lấy job, không phải giới hạn CPU hay số job đang thực thi.

### Điều chỉnh theo số liệu

Theo dõi:

- Thời gian job ở trạng thái pending trước khi runner nhận.
- Số job chạy đồng thời và tỷ lệ runner bận.
- CPU, RAM, disk space, disk I/O và network.
- Thời gian pull image, clone source, tải dependency và upload artifact.
- Cache hit/miss và dung lượng cache.
- Job failure do timeout, out-of-memory hoặc executor unavailable.
- Long polling warning và request queue nếu có.

Tăng concurrency từng bước, quan sát tải host và thời gian pending. Nếu runner thường xuyên hết RAM, tăng concurrency sẽ làm lỗi nhiều hơn. Nếu CPU còn trống nhưng job pending, có thể cần tăng số runner, request concurrency hoặc sửa tags/scope thay vì tăng concurrency một cách mù quáng.

### Tối ưu cache và disk

Cache giảm thời gian tải dependency nhưng không phải nơi lưu sản phẩm phát hành. Dùng distributed cache khi nhiều runner host cần dùng chung cache; phân vùng cache theo project/branch/trust boundary nếu cần. Dọn cache theo chính sách để tránh disk đầy, nhưng không xóa cache đang được job sử dụng.

Không chia sẻ cache ghi được giữa pipeline untrusted và protected nếu cache có thể chứa script/binary được thực thi ở lần sau. Với dữ liệu cần tính đúng đắn và truy vết, dùng artifact/package registry thay vì cache.

## 10. Mạng, TLS và quyền truy cập

Runner manager cần kết nối tới GitLab để nhận job và gửi trạng thái. Executor có thể cần truy cập thêm registry, artifact storage, dependency repository, cloud API hoặc dịch vụ nội bộ.

Checklist network:

- DNS phân giải đúng GitLab URL và endpoint registry/artifact.
- Outbound HTTPS được cho phép tới các endpoint cần thiết.
- Proxy được cấu hình nhất quán cho runner manager và job container khi cần.
- CA certificate của GitLab/self-managed registry được cài ở đúng thành phần cần tin cậy.
- Firewall không mở inbound rộng chỉ để runner nhận job nếu kiến trúc không yêu cầu.
- Job untrusted không được truy cập metadata endpoint, production network hoặc internal control plane ngoài nhu cầu.
- Egress được giới hạn theo workload và môi trường.

### TLS certificate

Với GitLab self-managed dùng CA nội bộ, runner manager và executor image có thể cần trust chain tương ứng. Cài CA ở host runner không tự động có nghĩa mọi container job đều tin cậy CA đó; cần cấu hình certificate vào nơi phù hợp theo executor và image. Không tắt TLS verification để xử lý tạm lỗi chứng thư.

### Quyền hệ điều hành

Chạy runner service bằng user chuyên dụng, không dùng root nếu executor/kiến trúc cho phép. Giới hạn quyền đọc thư mục config, token, SSH key, cloud credential và socket. Không mount thư mục home của host vào job nếu không có lý do rõ ràng.

## 11. Bảo vệ runner token và credential

Runner authentication token xác định runner manager với GitLab. Nếu token bị lộ, người khác có thể cố gắng sử dụng credential đó để kết nối runner theo quyền được cấp.

Thực hành tốt:

- Lưu `config.toml` với quyền file hạn chế, ví dụ chỉ root và user runner được đọc theo cách cài đặt.
- Không đưa token vào source control, Docker image, log, issue hoặc artifact.
- Hạn chế quyền quản trị host và quyền đọc file cấu hình.
- Dùng runner scope nhỏ và protected runner cho workload đặc quyền.
- Rotate/revoke token khi nghi ngờ lộ hoặc khi thay đổi chủ sở hữu theo policy.
- Không dùng một token chung cho nhiều runner manager nếu workflow cho phép tạo runner độc lập.
- Không chia sẻ SSH key, cloud key hoặc deploy credential giữa pool không tin cậy và pool phát hành.
- Ưu tiên OIDC/short-lived credentials cho job khi hệ thống đích hỗ trợ.

Nếu runner host bị xâm nhập, cần coi credential có thể đọc được trên host là đã lộ. Dừng runner, thu hồi/rotate token và các credential có thể truy cập, kiểm tra job/log/audit, sau đó tạo host sạch và đăng ký runner mới theo quy trình kiểm soát.

## 12. Cài đặt, khởi động và kiểm tra service

Trên Linux dùng systemd, service thường được quản lý bằng `gitlab-runner`:

```bash
sudo gitlab-runner status
sudo gitlab-runner verify
sudo systemctl status gitlab-runner
sudo journalctl -u gitlab-runner -n 100 --no-pager
```

Khi cấu hình đã được thay đổi và cần restart:

```bash
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
sudo gitlab-runner verify
```

Tên service, cách cài và lệnh quản lý có thể khác trên Windows, macOS hoặc cài đặt user-mode. Với Windows service, dùng Service Control Manager/PowerShell theo cách cài đặt. Trước khi restart runner đang xử lý job, hãy kiểm tra job active và lên kế hoạch pause/drain để tránh gián đoạn.

### Xem log khi runner không nhận job

```bash
sudo journalctl -u gitlab-runner --since "30 minutes ago" --no-pager
```

Tìm các dấu hiệu như authentication failure, TLS certificate error, DNS/network failure, long polling, executor unavailable, Docker daemon unreachable hoặc không đủ disk. Không chia sẻ log nguyên bản nếu có thể chứa URL nội bộ, token hoặc dữ liệu nhạy cảm; lọc và che thông tin trước khi gửi.

## 13. Quản lý thay đổi runner theo quy trình

Runner là hạ tầng dùng chung, vì vậy thay đổi cấu hình nên có người sở hữu, lý do, phạm vi ảnh hưởng, bước kiểm chứng và phương án rollback. Không chỉnh đồng thời nhiều tham số trên toàn bộ runner pool rồi mới quan sát.

### Quy trình change management

```mermaid
flowchart TD
    A[Đề xuất thay đổi] --> B[Đánh giá ảnh hưởng và rủi ro]
    B --> C[Backup cấu hình hiện tại]
    C --> D[Thử trên runner canary]
    D --> E{Smoke test và metrics đạt?}
    E -- Không --> F[Rollback canary]
    E -- Có --> G[Rollout theo từng pool]
    G --> H[Theo dõi queue, lỗi và tài nguyên]
    H --> I{Ổn định?}
    I -- Không --> J[Pause rollout và rollback]
    I -- Có --> K[Cập nhật inventory và change record]
```

### W1: Ghi nhận trạng thái hiện tại

Trước thay đổi, lưu lại:

- Runner ID/name, scope project/group/instance và tags.
- Executor, image mặc định, privileged, volume mounts và network settings.
- `concurrent`, `limit`, `request_concurrency`.
- Runner version và host/cluster image version.
- Cache backend, disk usage, certificate và proxy settings.
- Protected/run-untagged/locked settings trên GitLab.
- Job/pipeline đang chạy và queue time hiện tại.

Không đưa runner token vào change record. Có thể lưu bản backup `config.toml` trong kho bí mật với ACL phù hợp; không đính kèm file chứa token vào ticket thông thường.

### W2: Đánh giá và phê duyệt thay đổi

Mô tả rõ:

- Vấn đề cần giải quyết và lý do thay đổi.
- Runner/project/pool bị ảnh hưởng.
- Tham số thay đổi và giá trị trước/sau.
- Ảnh hưởng đến bảo mật, capacity, chi phí và job đang chạy.
- Cách test thành công và điều kiện dừng rollout.
- Người triển khai và người phê duyệt theo quy trình tổ chức.
- Cách rollback và thời gian dự kiến.

Ví dụ: tăng `concurrent` từ 4 lên 6 cần có số liệu CPU/RAM và queue time chứng minh host còn capacity; không tăng chỉ vì thấy job pending trong một thời điểm ngắn.

### W3: Backup và chuẩn bị rollback

Trước khi sửa:

- Backup config hiện tại và file service override cần thiết.
- Ghi lại runner version và package/container image digest.
- Ghi lại certificate, proxy và autoscaler settings cần phục hồi.
- Xác nhận backup có thể đọc bởi người có trách nhiệm và không bị lộ token.
- Chuẩn bị lệnh khôi phục và restart.

Ví dụ backup trên Linux:

```bash
sudo cp -a /etc/gitlab-runner/config.toml \
  "/etc/gitlab-runner/config.toml.backup-$(date +%Y%m%d-%H%M%S)"
```

File backup vẫn chứa token; giữ quyền truy cập chặt như file gốc và không commit nó vào repository.

### W4: Thử trên canary runner

Tạo hoặc chọn một runner canary có tags riêng, chẳng hạn `ci-canary`. Thử các job đại diện:

- Job nhỏ để xác nhận runner nhận job và thực thi script.
- Job build có tải dependency và tạo artifact.
- Job container/service nếu executor cần hỗ trợ.
- Job có cache để xác nhận cache backend hoạt động.
- Job timeout/cancel nếu thay đổi ảnh hưởng lifecycle.
- Job trên protected ref nếu thay đổi liên quan runner protection.

Không dùng canary có quyền production chỉ để kiểm tra thay đổi executor phổ thông. Giữ canary tách quyền và tài nguyên phù hợp với mục tiêu test.

### W5: Rollout theo từng pool

Sau khi canary đạt:

1. Pause runner hoặc pool mục tiêu để ngừng nhận job mới.
2. Chờ job đang chạy hoàn tất hoặc xử lý theo maintenance window.
3. Triển khai thay đổi lên một runner/pool nhỏ.
4. Verify kết nối và chạy smoke pipeline.
5. Theo dõi queue time, failure rate, tài nguyên và log.
6. Tiếp tục rollout sang pool tiếp theo nếu tiêu chí vẫn đạt.

Pause runner thường ngăn nhận job mới nhưng không nhất thiết dừng job đang chạy. Hãy xác nhận trạng thái active jobs trước khi restart hoặc thay host.

### W6: Rollback khi không đạt

Rollback nếu runner không kết nối, job failure tăng, isolation bị suy giảm, queue time xấu đi hoặc tài nguyên vượt ngưỡng. Khôi phục cấu hình/version đã backup, restart service nếu cần, verify lại và chạy smoke pipeline. Ghi rõ thay đổi đã rollback và nguyên nhân để lần thử sau có dữ liệu.

## 14. Nâng cấp GitLab Runner có kiểm soát

Runner version ảnh hưởng khả năng tương thích với GitLab server, executor, helper image và các tính năng CI mới. Không nâng cấp toàn bộ pool cùng lúc nếu có thể triển khai theo canary.

Quy trình gợi ý:

1. Kiểm tra phiên bản GitLab server, runner hiện tại và compatibility notes.
2. Đọc release notes cho các thay đổi ảnh hưởng executor, config và security.
3. Chọn canary runner không giữ workload production quan trọng.
4. Backup config, package version và host image.
5. Nâng cấp canary, restart service và chạy verify/smoke jobs.
6. Theo dõi helper image, Docker/Kubernetes compatibility, artifact upload và cache.
7. Rollout từng pool, giữ khả năng quay lại version trước theo policy.
8. Cập nhật inventory và thời điểm kết thúc hỗ trợ version cũ.

Không nâng cấp bằng cách thay binary trong lúc runner đang xử lý job mà không có kế hoạch. Với autoscaled/ephemeral runner, cập nhật image/template nguồn rồi tạo instance mới, xác minh trước khi loại template cũ.

## 15. Giám sát và vận hành hằng ngày

Một runner pool khỏe cần được theo dõi cả kết nối, năng lực và chất lượng thực thi.

| Chỉ số/tín hiệu | Dấu hiệu cần chú ý | Hành động |
| --- | --- | --- |
| Runner online/offline | Runner mất kết nối kéo dài | Kiểm tra service, token, DNS, TLS và outbound network |
| Pending duration | Job chờ lâu dù pipeline đã tạo | Kiểm tra tags, scope, concurrency, runner capacity và protected status |
| Job failure rate | Tăng lỗi executor, timeout, OOM | Kiểm tra version, tài nguyên, image và service dependencies |
| CPU/RAM | Saturation hoặc OOM kill | Giảm concurrency, tăng host capacity hoặc tách workload |
| Disk usage | Workspace/cache/log tăng liên tục | Kiểm tra cleanup, cache retention và dung lượng volume |
| Artifact/cache latency | Upload/download chậm hoặc lỗi | Kiểm tra network, object storage, credentials và backend |
| Runner version drift | Pool có version không đồng nhất ngoài dự kiến | Chuẩn hóa rollout và inventory |
| Security events | Token misuse, runner host access bất thường | Pause/disable runner, rotate credential và điều tra audit |

### Runner không nhận job: kiểm tra theo thứ tự

1. Runner có online trên GitLab và service trên host đang chạy không?
2. Runner có thuộc đúng project/group/instance scope không?
3. Job tags có khớp tất cả tags runner không?
4. Job có phải untagged trong khi runner tắt run untagged không?
5. Ref có protected trong khi runner chỉ nhận protected jobs hoặc ngược lại không?
6. Runner có bị paused, locked hoặc vượt limit không?
7. `concurrent`, `limit` và request concurrency có làm runner hết khả năng nhận job không?
8. Có lỗi authentication, TLS, DNS, proxy hoặc long polling không?
9. Executor có thể tạo môi trường không, ví dụ Docker daemon hoặc Kubernetes API có sẵn không?

## 16. Xử lý sự cố và bảo trì an toàn

### Runner offline

- Kiểm tra service status và process.
- Kiểm tra kết nối outbound tới GitLab.
- Xác minh token còn hợp lệ và runner chưa bị xóa/disable.
- Kiểm tra clock/time sync, TLS certificate và proxy.
- Đọc log service, che token và thông tin nhạy cảm trước khi chia sẻ.

### Job pending dù runner online

- So sánh job tags với runner tags.
- Kiểm tra project assignment và runner scope.
- Kiểm tra run untagged/protected settings.
- Kiểm tra runner paused, `limit`, `concurrent` và tài nguyên host.
- Kiểm tra job đang yêu cầu executor/image/architecture mà pool không hỗ trợ.

### Executor tạo job thất bại

- Docker: daemon, disk, image pull, registry credentials, privileged/cgroup và volume mount.
- Kubernetes: API connectivity, RBAC, namespace quota, pod scheduling, image pull và storage.
- Shell: quyền user, path, dependency trên host và process còn sót.
- Autoscaler: cloud IAM, quota, image template, instance startup và cleanup.

### Token bị lộ hoặc runner host bị xâm nhập

1. Pause/disable runner để ngăn nhận job mới.
2. Thu hồi/rotate runner authentication token theo quy trình GitLab.
3. Rotate các credential mà host/job có thể đọc: deploy token, cloud key, registry secret, SSH key.
4. Kiểm tra job gần đây, log, audit events và artifact/cache có thể bị truy cập.
5. Tạo host/instance sạch từ image tin cậy; không chỉ xóa một file nghi ngờ.
6. Đăng ký runner mới, kiểm tra tags/scope/protection và chạy smoke test.
7. Ghi nhận sự cố và cập nhật policy để ngăn tái diễn.

Không tiếp tục dùng host bị xâm nhập cho job phát hành chỉ vì runner đã online lại. Host có thể còn persistence hoặc credential khác chưa được thu hồi.

## 17. Ví dụ job kiểm tra runner pool bằng tags

Một pipeline có thể chứa job smoke test chạy trên từng pool sau khi thay đổi cấu hình:

```yaml
stages:
  - runner-check

smoke-linux-canary:
  stage: runner-check
  tags:
    - ci-canary
    - linux
  image: alpine:3.20
  script:
    - echo "Runner smoke test"
    - uname -a
    - df -h
    - ./scripts/runner-smoke-test.sh
  artifacts:
    when: always
    paths:
      - runner-smoke.log
    expire_in: 3 days
```

Script `runner-smoke-test.sh` là công cụ của project; cần kiểm tra các khả năng thật sự cần thiết như DNS, registry access hoặc cache. Không đưa secret vào log artifact. Với production runner, chỉ chạy smoke job từ protected ref và không dùng job này để thử quyền vượt policy.

## 18. Checklist quản lý runner có kiểm soát

- Runner có owner, scope và mục đích sử dụng rõ ràng.
- Executor phù hợp mức tin cậy của mã và workload.
- Runner đặc quyền được tách khỏi pool xử lý untrusted MR.
- Authentication token được bảo vệ, không commit hoặc log.
- Tags mô tả năng lực; protected runner và ref protection được cấu hình riêng.
- Run untagged được bật/tắt theo đúng mục tiêu pool.
- Docker privileged, socket và host volume chỉ bật khi có lý do được duyệt.
- Kubernetes RBAC, namespace, pod security và network policy ở mức tối thiểu.
- `concurrent`, `limit` và `request_concurrency` được điều chỉnh bằng số liệu.
- Cache tách theo trust boundary; artifact/package registry dùng cho dữ liệu cần truy vết.
- TLS, proxy, DNS và egress được kiểm soát.
- Config backup không làm lộ token; rollback command đã được chuẩn bị.
- Thay đổi được thử trên canary trước khi rollout.
- Runner được pause/drain phù hợp trước maintenance.
- Nâng cấp theo từng pool và có smoke test/metrics sau nâng cấp.
- Có giám sát offline, pending duration, failure rate, CPU/RAM/disk và security events.
- Có quy trình xử lý token lộ, host compromise và runner bị bỏ quên.

Vận hành GitLab Runner hiệu quả cần kết hợp cấu hình kỹ thuật với kỷ luật thay đổi. Runner pool được phân phạm vi và mức tin cậy rõ ràng, executor có quyền tối thiểu, concurrency dựa trên số liệu và mọi thay đổi đi qua canary, giám sát cùng phương án rollback sẽ giúp pipeline ổn định mà vẫn bảo vệ được source, secrets và môi trường phát hành.
