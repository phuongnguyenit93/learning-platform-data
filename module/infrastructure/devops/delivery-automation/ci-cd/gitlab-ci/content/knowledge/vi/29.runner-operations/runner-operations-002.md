# Phiên bản runner, executor và tương thích với GitLab

GitLab Runner là thành phần thực thi job của pipeline. GitLab server lập lịch job và giao việc qua API; Runner nhận job, chuẩn bị môi trường, chạy script, tải artifact và gửi trạng thái về server. Một pipeline có thể hoạt động ổn định trong thời gian dài, nhưng việc nâng cấp GitLab, Runner, Docker Engine, Kubernetes hoặc hệ điều hành có thể làm thay đổi cách job được thực thi. Vì vậy, vận hành Runner cần quản lý phiên bản và executor như một tổ hợp tương thích.

Bài học thuộc chương **Vận hành runner** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào quan hệ giữa phiên bản GitLab, GitLab Runner, executor và các thành phần thực thi như helper image, Docker Engine hoặc Kubernetes.

## Mục tiêu

Sau bài học, bạn có thể:

- Mô tả vai trò của GitLab server, Runner manager, executor và job environment.
- Phân biệt phiên bản GitLab Runner với phiên bản executor, Docker/Kubernetes và helper image.
- Đọc phiên bản Runner và xác định tổ hợp cần kiểm tra tương thích.
- Chọn executor phù hợp với mức độ cô lập, hệ điều hành, workload và mô hình vận hành.
- Hiểu các khác biệt chính giữa Shell, Docker, Kubernetes và executor dùng máy ảo.
- Lập kế hoạch nâng cấp Runner theo từng nhóm, có kiểm tra và khả năng quay lui.
- Kiểm tra kết nối, đăng ký, cấu hình và thực thi job sau nâng cấp.
- Điều tra lỗi phát sinh do lệch phiên bản hoặc executor không hỗ trợ tính năng cần dùng.

## 1. Các thành phần trong đường đi của một job

Một job đi qua nhiều thành phần. Khi có lỗi, cần xác định thành phần nào chịu trách nhiệm thay vì quy tất cả cho `.gitlab-ci.yml`.

```text
Developer pushes code / starts pipeline
                |
                v
          GitLab server
     (pipeline, scheduler, API)
                |
        job request over HTTPS
                |
                v
        GitLab Runner manager
       (polls and accepts jobs)
                |
                v
             Executor
    (Shell / Docker / Kubernetes / VM)
                |
                v
       Job environment + helper
 (checkout, cache, artifacts, script)
                |
                v
      status and job output to GitLab
```

Các vai trò chính:

- **GitLab server:** phân tích `.gitlab-ci.yml`, tạo pipeline, lập lịch job, quản lý trạng thái và cung cấp API.
- **GitLab Runner:** dịch vụ hoặc tiến trình nhận job, chuẩn bị môi trường thực thi và gửi kết quả về GitLab.
- **Executor:** cơ chế Runner dùng để chạy job, ví dụ trên host, trong container hoặc trong Kubernetes pod.
- **Job image/runtime:** môi trường mà script chạy, phụ thuộc executor và cấu hình job.
- **Runner helper:** thành phần hỗ trợ một số thao tác như checkout source, tải/lưu cache và artifact; helper image phải tương thích với Runner sử dụng nó.
- **Host platform:** hệ điều hành, kiến trúc CPU, runtime container, kernel và tài nguyên nơi Runner/executor hoạt động.

Một job có thể được GitLab lập lịch thành công nhưng vẫn thất bại khi Runner chuẩn bị container, helper image không tải được, executor không hỗ trợ cấu hình hoặc host thiếu tài nguyên.

## 2. Phân biệt các phiên bản cần quản lý

Khi nói “nâng cấp Runner”, cần xác định rõ thành phần nào sẽ thay đổi.

| Thành phần | Phiên bản đại diện cho | Ví dụ kiểm tra |
| --- | --- | --- |
| GitLab server | Phiên bản instance tự quản lý hoặc GitLab.com đang cung cấp | Trang Help/About hoặc thông tin quản trị instance |
| GitLab Runner binary | Agent nhận job và điều phối executor | `gitlab-runner --version` |
| Runner Helm chart | Gói triển khai Runner manager trên Kubernetes | `helm list` và chart metadata |
| Executor/runtime | Docker Engine, Kubernetes API, autoscaler plugin hoặc môi trường VM | CLI/API version của nền tảng |
| Helper image | Image hỗ trợ thao tác checkout, cache và artifact trong executor cần image helper | Image tag được Runner chọn và log job hiển thị |
| Job image | Image được khai báo trong `.gitlab-ci.yml` bằng `image:` | Image name/tag/digest của job |
| Hệ điều hành/kiến trúc | Nền tảng host và môi trường job | OS release, `uname`, architecture |

Phiên bản Runner không đồng nghĩa với phiên bản Docker image mà job chạy. Ví dụ Runner có thể là `17.x`, job image là `node:22`, helper image có tag gắn với Runner và Docker Engine có phiên bản riêng. Nâng một thành phần không tự động nâng các thành phần còn lại.

## 3. Tương thích giữa GitLab server và Runner

GitLab Runner giao tiếp với GitLab qua API. GitLab và Runner được phát hành theo các dòng phiên bản liên quan, nhưng không nên tự suy ra rằng mọi tổ hợp phiên bản đều được hỗ trợ.

Nguyên tắc vận hành:

- Ưu tiên dùng GitLab Runner cùng phiên bản với GitLab server hoặc theo khuyến nghị tương thích chính thức cho phiên bản đang chạy.
- Kiểm tra chính sách tương thích và release notes của đúng phiên bản trước khi nâng cấp.
- Runner cũ có thể không hiểu hoặc không triển khai đầy đủ một số tính năng mới của server.
- Runner mới giao tiếp với server cũ có thể gặp khác biệt API hoặc hành vi; không coi “mới hơn” là bảo đảm tương thích.
- Nếu GitLab là dịch vụ SaaS, server được nhà cung cấp nâng cấp theo lịch của họ; nhóm vẫn phải theo dõi Runner của mình và kiểm tra ma trận tương thích hiện hành.
- Không trộn nhiều thế hệ Runner trong cùng pool mà không có lý do, nhãn và kế hoạch kiểm soát rõ ràng.

Không có một quy tắc duy nhất thay thế cho ma trận tương thích của GitLab. Với mỗi lần nâng cấp, ghi rõ phiên bản GitLab server hiện tại, phiên bản Runner hiện tại, phiên bản đích và các giới hạn đã công bố. Nếu server đang ở phiên bản mới hơn đáng kể so với Runner, hãy lập kế hoạch nâng Runner trước khi phụ thuộc vào tính năng mới của pipeline.

## 4. Những gì có thể thay đổi theo phiên bản Runner

Phiên bản Runner ảnh hưởng đến cách job được nhận, chuẩn bị và thực thi. Các thay đổi có thể liên quan đến:

- Hỗ trợ API và khả năng giao tiếp với GitLab server.
- Cấu hình trong `config.toml` và giá trị mặc định.
- Executor mới, executor bị deprecate hoặc thay đổi hành vi.
- Cách tạo container/pod, gắn volume và thiết lập network.
- Cách tải helper image và tương tác với cache/artifact.
- Feature flags và biến môi trường điều khiển hành vi Runner.
- Bảo mật, xác thực Runner, xử lý token và vá lỗi.
- Hỗ trợ hệ điều hành, kiến trúc CPU và runtime.

Một pipeline có thể không đổi nhưng kết quả khác sau khi Runner nâng cấp vì hành vi thực thi đã thay đổi. Do đó, cần kiểm tra các workload đại diện, không chỉ kiểm tra service Runner đã khởi động.

## 5. Helper image phải phù hợp với Runner

Một số executor, đặc biệt Docker và Kubernetes, sử dụng helper image để thực hiện các bước hỗ trợ như checkout repository, tải cache và artifact. Runner thường chọn helper image tương ứng với phiên bản và kiến trúc của Runner.

Các nguyên tắc:

- Để Runner chọn helper image mặc định trừ khi có yêu cầu đặc biệt đã được xác minh.
- Không tùy tiện thay helper image bằng image của một phiên bản khác.
- Kiểm tra registry mirror có lưu đúng tag và kiến trúc cần thiết.
- Nếu job báo không pull được helper image, kiểm tra tên image, tag, registry credentials, network và kiến trúc host.
- Nếu override helper image, kiểm tra tài liệu Runner của phiên bản đó và thử checkout, cache, artifact end-to-end.

Helper image không phải `image:` của job. `image:` quyết định môi trường chạy script; helper image hỗ trợ Runner thực hiện các bước phụ trợ. Một job image có thể hoạt động trong khi helper image không tương thích làm job thất bại trước khi script bắt đầu.

## 6. Executor quyết định job chạy ở đâu

Executor là cơ chế Runner dùng để cung cấp môi trường cho job. Mỗi executor có mức cô lập, chi phí vận hành và khả năng hỗ trợ khác nhau.

| Executor | Môi trường chạy job | Điểm mạnh | Hạn chế cần cân nhắc |
| --- | --- | --- | --- |
| Shell | Trực tiếp trên host Runner | Đơn giản, tận dụng tool cài sẵn, dễ bắt đầu | Job dùng chung host; phụ thuộc trạng thái máy và cần kiểm soát quyền chặt |
| Docker | Container trên Docker Engine | Môi trường nhất quán, image riêng cho từng job, dễ tái tạo | Cần quản lý Docker daemon, volume, network và quyền truy cập socket |
| Kubernetes | Pod trong Kubernetes cluster | Co giãn theo cluster, job có thể được cô lập theo pod | Cần quyền RBAC, quota, network, image pull và cấu hình cluster đúng |
| Instance | Máy ảo/instance được cấp phát theo job | Cô lập theo máy, phù hợp workload cần host riêng | Tốn thời gian khởi tạo và cần quản lý cloud/autoscaler |
| Docker Autoscaler | Docker workload trên instance được cấp phát theo nhu cầu | Kết hợp container với hạ tầng co giãn | Cần plugin/driver và cấu hình autoscaling tương thích |
| Custom | Môi trường do integration script tự chuẩn bị | Linh hoạt cho nền tảng đặc thù | Nhóm vận hành chịu trách nhiệm nhiều logic và bảo mật hơn |

Runner còn có các executor/driver khác tùy phiên bản và nền tảng. Một số lựa chọn cũ có thể đã bị deprecate hoặc cần kế hoạch di chuyển. Trước khi chọn, kiểm tra danh sách executor được hỗ trợ trong tài liệu của phiên bản Runner mục tiêu.

## 7. Chọn executor theo workload

Không có executor tốt nhất cho mọi job. Hãy bắt đầu từ yêu cầu thực thi:

| Yêu cầu | Lựa chọn thường phù hợp | Câu hỏi cần trả lời |
| --- | --- | --- |
| Build/test Linux tiêu chuẩn với dependency đóng gói | Docker | Image có đầy đủ tool? Có cần volume hoặc Docker-in-Docker? |
| Job cần nhiều tài nguyên hoặc môi trường riêng | Kubernetes hoặc instance-based | Có quota, autoscaling và giới hạn chi phí không? |
| Toolchain cố định trên host chuyên dụng | Shell | Job có thể truy cập file hoặc credential của job khác không? |
| Kiểm thử ứng dụng Windows | Shell trên Windows hoặc Docker Windows nếu được hỗ trợ | Host/container version có tương thích không? |
| Workload cần máy mới cho mỗi job | Instance hoặc Docker Autoscaler | Thời gian provisioning, cleanup và giới hạn cloud đã rõ chưa? |
| Nền tảng thực thi nội bộ đặc thù | Custom | Script chuẩn bị/cleanup có idempotent và an toàn không? |

Các tiêu chí quan trọng gồm:

- **Isolation:** job có thể đọc file, process, credential hoặc network của job khác không?
- **Reproducibility:** môi trường job có được định nghĩa bằng image/version rõ ràng không?
- **Performance:** thời gian chờ runner, thời gian provisioning và cache có đáp ứng không?
- **Compatibility:** executor có hỗ trợ OS, architecture, image và tính năng CI cần dùng không?
- **Operations:** ai cập nhật host, runtime, plugin, chart và xử lý sự cố?
- **Security:** job untrusted có thể truy cập Docker socket, host path hoặc metadata service không?
- **Cost:** cluster/VM có giới hạn concurrency và tự dọn tài nguyên không?

## 8. Shell executor

Shell executor chạy script trực tiếp trên máy cài Runner. Nó phù hợp với máy chuyên dụng có toolchain được quản lý và workload cần truy cập phần cứng hoặc công cụ host.

Ví dụ khai báo Runner trong `config.toml`:

```toml
[[runners]]
  name = "linux-shell-build"
  executor = "shell"
  shell = "bash"
```

Các job chạy dưới tài khoản hệ điều hành mà service Runner sử dụng. Nếu nhiều job dùng cùng host, cần xem xét:

- Quyền đọc/ghi workspace và thư mục tạm.
- File còn sót lại sau job.
- Process nền hoặc service do job khởi chạy.
- Credential trong home directory.
- Toolchain thay đổi giữa các job.
- Khả năng job độc hại đọc dữ liệu của job khác.

Không dùng một Shell Runner dùng chung cho code từ fork không tin cậy và deployment production. Nếu cần Shell executor, ưu tiên host chuyên dụng, tài khoản có quyền tối thiểu, workspace được dọn và nhóm job có cùng mức độ tin cậy.

Shell executor không cung cấp môi trường container riêng cho mỗi job. Vì vậy, khai báo `image:` trong job không tạo container khi dùng Shell executor.

## 9. Docker executor

Docker executor chạy job trong container được tạo bởi Docker Engine. Image được khai báo trong job hoặc cấu hình Runner.

Ví dụ job:

```yaml
unit_tests:
  image: node:22
  script:
    - npm ci
    - npm test
```

Ví dụ cấu hình Runner rút gọn:

```toml
[[runners]]
  name = "linux-docker"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.21"
    privileged = false
    volumes = ["/cache"]
```

`image` trong `config.toml` là image mặc định khi job không chỉ định image. `privileged` cần để `false` nếu workload không đòi hỏi quyền cao. Bật privileged mode có thể mở rộng đáng kể quyền của container; chỉ bật trên runner chuyên dụng, được bảo vệ và có đánh giá rủi ro.

Các thành phần cần kiểm tra:

- Docker Engine và API version được Runner hỗ trợ.
- Registry authentication và image pull policy.
- Helper image đúng phiên bản/kiến trúc.
- Volume mount không để lộ host path hoặc Docker socket ngoài nhu cầu.
- Network isolation và khả năng truy cập dịch vụ nội bộ.
- Dọn container, volume và image theo chính sách.
- Giới hạn CPU, memory, disk và concurrency.

Không mount `/var/run/docker.sock` cho job không tin cậy. Khi job có quyền điều khiển Docker daemon của host, ranh giới container có thể không còn bảo vệ được host.

## 10. Kubernetes executor

Kubernetes executor tạo pod cho job trong cluster. Runner manager giao tiếp với Kubernetes API để tạo pod, theo dõi trạng thái, lấy log và dọn tài nguyên.

Ví dụ cấu hình rút gọn:

```toml
[[runners]]
  name = "kubernetes-ci"
  executor = "kubernetes"
  [runners.kubernetes]
    namespace = "ci-jobs"
    image = "alpine:3.21"
    privileged = false
```

Đây chỉ là cấu hình minh họa; kết nối cluster, service account, RBAC, helper image, pod security context, volumes, node selectors và resource requests/limits cần được cấu hình theo môi trường thực tế.

Khi nâng cấp Runner hoặc Kubernetes, kiểm tra:

- Phiên bản Kubernetes API và các API mà Runner dùng.
- Quyền service account để tạo, theo dõi và xóa pod.
- Pod security admission, security context và policy của cluster.
- CNI/network policy và DNS.
- Storage class/PVC nếu job cần persistent volume.
- Image registry access từ node.
- Resource quota, limit range và node capacity.
- Helper image và architecture của node.

Runner manager và job pod là hai đối tượng khác nhau. Runner manager có thể hoạt động nhưng job pod vẫn không tạo được vì RBAC, quota hoặc image pull. Kiểm tra event của pod và log Runner để xác định đúng nguyên nhân.

## 11. Executor dùng máy ảo và autoscaling

Một số executor tạo instance hoặc máy ảo để chạy job, có thể kết hợp Docker trên instance. Cách này hữu ích khi cần môi trường mới cho mỗi job hoặc cần tránh chia sẻ host giữa workload có mức tin cậy khác nhau.

Trước khi triển khai, cần xác định:

- Cách cấp phát instance và danh tính cloud được sử dụng.
- Image nền, hệ điều hành và kiến trúc của instance.
- Phiên bản Docker hoặc runtime được cài trên instance.
- Cách tải Runner helper image và job image.
- Thời gian khởi tạo, giới hạn số instance và quota cloud.
- Chính sách shutdown/cleanup khi job hoàn tất hoặc bị hủy.
- Xử lý instance bị treo hoặc provisioning thất bại.
- Quyền network và metadata service của máy ảo.

Docker Autoscaler và Instance executor có thể cần plugin/driver riêng. Kiểm tra yêu cầu phiên bản Runner, plugin, cloud API và cấu hình `config.toml` theo tài liệu của đúng phiên bản. Nếu đang dùng cơ chế autoscaling cũ, xem lộ trình deprecation/migration trước khi nâng Runner.

## 12. Executor, job image và shell không phải cùng một khái niệm

Ba cấu hình thường bị nhầm:

- `executor` nằm trong cấu hình Runner và quyết định cách cấp môi trường job.
- `image:` trong `.gitlab-ci.yml` chọn image cho job khi executor hỗ trợ image.
- `shell` xác định shell dùng để chạy script, ví dụ Bash hoặc PowerShell.

Ví dụ cùng một job:

```yaml
build:
  image: alpine:3.21
  script:
    - echo "Build started"
```

Với Docker executor, job có thể chạy trong container Alpine. Với Shell executor, dòng `image:` không biến host thành container; script chạy trong shell của host theo cấu hình Runner. Với Kubernetes executor, Runner tạo pod với container image tương ứng.

Vì vậy, khi job báo `command not found`, hãy kiểm tra executor và image thực tế. Có thể image không được áp dụng, host Shell thiếu binary hoặc container image không chứa tool cần thiết.

## 13. Tương thích giữa Runner và helper image

Helper image được Runner sử dụng cho một số thao tác nội bộ. Với Docker/Kubernetes executor, helper image thường được chọn theo phiên bản Runner và kiến trúc phù hợp.

Khi nâng Runner:

1. Kiểm tra Runner có thể tải helper image đích từ registry hay mirror không.
2. Kiểm tra image có kiến trúc phù hợp với host/node.
3. Không ghim helper image cũ nếu Runner mới yêu cầu helper tương ứng.
4. Nếu dùng mirror, đồng bộ tag cần thiết trước khi chuyển traffic sang Runner mới.
5. Chạy job thử có checkout, cache restore/save và artifact upload/download.

Lỗi helper image có thể xuất hiện trước dòng `script` đầu tiên. Log job thường cho biết image nào được kéo và thao tác nào thất bại. Không xử lý bằng cách đổi job image nếu nguyên nhân nằm ở helper image.

## 14. Tương thích hệ điều hành và kiến trúc

Runner manager và job environment có thể chạy trên các nền tảng khác nhau, nhưng không phải mọi tổ hợp đều hỗ trợ mọi executor.

Ví dụ các yếu tố cần kiểm tra:

- Linux distribution và phiên bản libc.
- Windows Server version và loại Windows container.
- CPU architecture: `amd64`, `arm64` hoặc kiến trúc khác.
- Kernel capability, cgroup version và container runtime.
- Shell mặc định: Bash, PowerShell hoặc shell được hỗ trợ.
- Native dependency được compile trong cache.
- Helper image có được phát hành cho architecture đó không.

Cache chứa binary native cần tách theo OS, architecture và toolchain. Không chia sẻ compiler cache giữa Linux và Windows hoặc giữa `amd64` và `arm64` nếu công cụ không bảo đảm tương thích.

## 15. Tương thích cấu hình `config.toml`

`config.toml` lưu cấu hình Runner như tên, URL, executor, tags, concurrency, Docker/Kubernetes options và cache. Cấu hình có thể thay đổi theo phiên bản; một key cũ có thể bị deprecate, đổi mặc định hoặc không còn được hỗ trợ.

Ví dụ tối giản:

```toml
concurrent = 4
check_interval = 3

[[runners]]
  name = "linux-docker-ci"
  url = "https://gitlab.example.com"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.21"
    privileged = false
    volumes = ["/cache"]
```

Đây là cấu hình minh họa, không phải file production hoàn chỉnh. Không sao chép URL, token hoặc thông tin xác thực từ ví dụ. Token Runner được quản lý theo quy trình đăng ký và rotation của GitLab; không commit token vào repository.

Khi nâng cấp:

- Sao lưu `config.toml` và ghi lại quyền sở hữu/quyền file.
- Đọc release notes cho các key thay đổi hoặc deprecate.
- Kiểm tra cấu hình bằng Runner binary đích và log khởi động.
- Không tự động xóa key lạ chỉ vì phiên bản mới không nhận ra; xác định tác động trước.
- Kiểm tra service account, token file, certificate và credential helper.
- Giữ bản cấu hình trước nâng cấp để rollback có kiểm soát.

Không chia sẻ một `config.toml` có token giữa nhiều host nếu kiến trúc triển khai yêu cầu danh tính Runner riêng hoặc token riêng. Quản lý token và file cấu hình như secrets.

## 16. Theo dõi phiên bản Runner

Trước khi nâng cấp, cần biết chính xác Runner đang chạy trên từng host/manager. Có thể dùng các lệnh sau trên máy đã cài Runner:

```sh
gitlab-runner --version
gitlab-runner list
gitlab-runner verify
```

- `--version` in phiên bản binary đang gọi.
- `list` hiển thị Runner được cấu hình trên máy.
- `verify` kiểm tra khả năng xác minh Runner với GitLab theo cấu hình hiện có; kết quả cần được đọc cùng log và trạng thái service.

Trên Linux dùng systemd, có thể kiểm tra service và log bằng công cụ hệ thống:

```sh
sudo systemctl status gitlab-runner
sudo journalctl -u gitlab-runner --since "30 minutes ago"
```

Trên Windows, kiểm tra trạng thái service bằng Services hoặc PowerShell và xem log theo cách triển khai Runner của tổ chức. Lệnh quản trị phụ thuộc hệ điều hành và cách cài đặt; không giả định mọi Runner chạy như systemd service.

Không chỉ kiểm tra một host nếu có nhiều Runner manager. Hãy duy trì inventory gồm hostname, Runner ID/description, version, executor, OS/architecture, tags, protected status và owner.

## 17. Lập kế hoạch nâng cấp

Nâng cấp đồng loạt tất cả Runner có thể làm gián đoạn nhiều pipeline cùng lúc. Cách an toàn hơn là nâng theo nhóm và dùng một nhóm nhỏ làm canary.

Quy trình đề xuất:

1. **Inventory:** ghi lại phiên bản GitLab, Runner, executor/runtime, helper image, OS và cấu hình.
2. **Review:** đọc release notes, compatibility notes, deprecations và security fixes của phiên bản đích.
3. **Select canary:** chọn một Runner ít job quan trọng, có workload đại diện và có thể rollback.
4. **Prepare:** sao lưu cấu hình, pin image/package version, xác minh helper image và runtime.
5. **Upgrade canary:** nâng Runner binary hoặc image, kiểm tra service khởi động và đăng ký với GitLab.
6. **Test workloads:** chạy job đại diện cho checkout, cache, artifacts, services, variables, cancellation và executor đặc thù.
7. **Observe:** theo dõi job failure, queue time, provisioning, resource usage và log.
8. **Expand:** nâng từng nhóm Runner, giữ một pool cũ trong thời gian chuyển tiếp nếu ma trận tương thích cho phép.
9. **Close:** cập nhật inventory, tài liệu và lịch bảo trì; loại bỏ phiên bản cũ theo kế hoạch.

Không thay đổi GitLab server, Runner, Docker Engine và Kubernetes cùng lúc nếu có thể tách. Thay đổi từng lớp giúp xác định nguyên nhân khi có regression.

## 18. Cập nhật Runner cài bằng package

Với Runner cài từ package manager, quy trình thường gồm:

1. Kiểm tra package version hiện tại.
2. Sao lưu `config.toml` và xác nhận package repository cung cấp đúng phiên bản đích.
3. Kiểm tra thay đổi cấu hình/dependency trong release notes.
4. Đưa Runner vào trạng thái bảo trì hoặc ngừng nhận job mới theo quy trình của tổ chức.
5. Cập nhật package bằng package manager của hệ điều hành.
6. Khởi động lại service nếu package upgrade không tự thực hiện.
7. Kiểm tra phiên bản, trạng thái service, kết nối GitLab và job thử.

Không dùng lệnh package manager của một distro cho distro khác. Kiểm tra tài liệu cài đặt chính thức và kho package của nền tảng đang dùng.

## 19. Cập nhật Runner chạy bằng container

Với Runner manager chạy trong container, pin tag image thay vì dùng `latest` trong môi trường production. Khi nâng cấp:

- Chọn tag image tương ứng với phiên bản Runner đích và base image phù hợp.
- Sao lưu hoặc giữ nguyên volume chứa `config.toml` và dữ liệu cần thiết.
- Kiểm tra UID/GID, file permission và mount.
- Kéo image mới trước khi chuyển container.
- Khởi động container mới và kiểm tra log.
- Chạy job canary có checkout, cache và artifact.
- Giữ image trước đó để rollback nếu tương thích và policy cho phép.

Tag image cụ thể có thể có quy ước như Alpine hoặc Ubuntu variant. Chọn đúng tag được phát hành cho phiên bản Runner, không đoán tên tag. Không nhầm image Runner manager với image job và helper image.

## 20. Cập nhật Runner triển khai bằng Helm trên Kubernetes

Khi Runner manager được triển khai bằng Helm, cần phân biệt chart version và Runner application image version. Chart quản lý resource Kubernetes; image chứa Runner binary. Hai phiên bản có quan hệ nhưng không nhất thiết có cùng số phiên bản.

Trước khi upgrade:

- Đọc chart changelog và application image release notes.
- Kiểm tra giá trị hiện tại bằng `helm get values` và `helm get manifest`.
- Lưu values file và phiên bản release đang triển khai.
- Kiểm tra service account/RBAC, namespace, secrets và volume.
- Chọn image Runner đích rõ ràng và kiểm tra helper image.
- Kiểm tra Kubernetes version và API tương thích với chart.
- Thử trên namespace hoặc release canary nếu có thể.

Sau khi upgrade, kiểm tra pod Runner manager Ready, log không có lỗi xác thực/API, runner được GitLab nhận diện và job pod được tạo/xóa thành công.

Không nâng chart và thay đổi toàn bộ values cùng lúc nếu chưa cần. Lưu lại cấu hình đã render để có thể so sánh khi hành vi thay đổi.

## 21. Bảo trì và nâng cấp mà không làm mất job

Trước khi dừng hoặc thay Runner, cần hiểu job đang chạy và cách Runner xử lý khi service restart. Việc dừng manager có thể làm gián đoạn job hoặc khiến job phải được retry tùy thời điểm và executor.

Một quy trình bảo trì có kiểm soát:

1. Giảm hoặc tắt khả năng nhận job mới theo cơ chế pause/maintenance phù hợp.
2. Chờ job đang chạy hoàn tất nếu có thể.
3. Kiểm tra queue và trạng thái job đang thực thi.
4. Thực hiện backup cấu hình và dữ liệu cần giữ.
5. Nâng cấp một manager hoặc một nhóm nhỏ.
6. Kiểm tra job mới và quan sát trước khi đưa toàn bộ capacity trở lại.

Nếu dùng autoscaling, kiểm tra cả instance đang được cấp phát. Nâng manager không đảm bảo mọi VM/job image đã được cập nhật; có thể cần cập nhật image nền hoặc plugin riêng.

## 22. Kiểm tra sau nâng cấp

Một Runner được coi là hoạt động sau nâng cấp khi không chỉ service chạy mà còn thực thi đúng workload cần thiết.

Checklist kiểm tra:

- Runner binary báo đúng version đích.
- Service hoặc pod ở trạng thái healthy.
- Runner xác thực được với GitLab và nhận job.
- Tags, protected status, scope và concurrency đúng.
- Executor tạo đúng môi trường job.
- Helper image tải được và tương thích.
- Checkout repository thành công.
- Cache restore và save hoạt động.
- Artifact upload/download hoạt động.
- Job variables, services và cancellation hoạt động.
- Network/DNS và registry access đúng chính sách.
- Resource limit và cleanup không để lại container/pod/instance.
- Không có regression về thời gian chờ, thời lượng job hoặc tỷ lệ thất bại.

Job smoke test tối thiểu có thể kiểm tra runtime:

```yaml
runner_smoke_test:
  stage: test
  script:
    - echo "runner smoke test"
    - uname -a
    - id
    - echo "$CI_RUNNER_DESCRIPTION"
  tags:
    - runner-canary
```

Đây chỉ là smoke test cơ bản. Không in toàn bộ environment vì có thể chứa secrets. Bổ sung các job riêng để kiểm tra cache, artifact, service container và executor-specific behavior mà pipeline thực tế sử dụng.

## 23. Rollback khi nâng cấp gây lỗi

Nếu Runner mới gây lỗi, cần khôi phục theo một quy trình có kiểm soát:

1. Ngừng chuyển thêm Runner sang phiên bản mới.
2. Xác định lỗi thuộc Runner binary, helper image, executor/runtime, config hay GitLab server.
3. Thu thập log và thông tin phiên bản trước khi thay đổi thêm.
4. Khôi phục package/image Runner và cấu hình trước đó nếu tổ hợp này vẫn tương thích với GitLab server.
5. Khởi động lại và xác minh Runner nhận job.
6. Chạy lại smoke test và workload đại diện.
7. Ghi nhận nguyên nhân và mở kế hoạch sửa lỗi trước khi thử lại.

Rollback Runner không phải lúc nào cũng an toàn nếu GitLab server đã nâng cấp và yêu cầu API/tính năng mới. Kiểm tra compatibility matrix trước khi hạ version. Giữ image/package cũ giúp thao tác nhanh nhưng không thay thế bước xác minh tương thích.

## 24. Điều tra lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân có thể có | Hướng kiểm tra |
| --- | --- | --- |
| Runner không nhận job | Runner offline, token lỗi, network/API hoặc scope/tag không khớp | Kiểm tra `verify`, service log, token và tags |
| Job pending dù Runner online | Runner không có tag phù hợp, protected ref không khớp hoặc concurrency đầy | Kiểm tra job tags, Runner scope/protected và capacity |
| Job lỗi trước khi chạy script | Helper image không tải được hoặc executor không tạo môi trường | Đọc phần chuẩn bị job, helper image, registry và executor log |
| `image:` bị bỏ qua | Executor không hỗ trợ job image như kỳ vọng, thường gặp với Shell | Xác nhận executor và log job environment |
| Docker executor không tạo container | Docker Engine/API không tương thích, daemon không sẵn sàng hoặc quyền socket | Kiểm tra Docker version, daemon, permission và Runner log |
| Kubernetes job pod không được tạo | RBAC, quota, admission policy hoặc API incompatibility | Kiểm tra pod events, service account và Kubernetes API |
| Checkout/cache/artifact lỗi sau nâng cấp | Helper image, object storage, network hoặc config thay đổi | Kiểm tra helper version, credential, endpoint và log transfer |
| Job chạy nhưng thiếu tool | Job image khác trước hoặc Shell host đã thay đổi | Kiểm tra image digest và môi trường thực tế |
| Windows job không khởi động | Windows host/container version, shell hoặc image không tương thích | Kiểm tra OS build, container mode và shell |
| Runner mới không đọc config | Key bị deprecate, sai cấu trúc hoặc quyền file | Đọc log parse config và release notes |
| Autoscaling không tạo máy | Plugin/driver, cloud credential, quota hoặc API lỗi | Kiểm tra plugin version, cloud logs và provisioning limits |

Khi điều tra, ghi lại ít nhất: GitLab version, Runner version, executor, helper image, job image, OS/architecture, runtime version và thời điểm lỗi bắt đầu. Thông tin này giúp phân biệt lỗi do nâng cấp với lỗi của source code hoặc dependency.

## 25. Ma trận inventory và kế hoạch nâng cấp mẫu

Một bảng inventory đơn giản có thể giúp nhóm nhìn thấy các tổ hợp khác nhau:

| Pool | Runner version | Executor | Host/runtime | Workload chính | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| linux-docker-canary | Version đích | Docker | Linux + Docker | Smoke/build/test | Canary |
| linux-docker-main | Version hiện tại | Docker | Linux + Docker | CI thông thường | Chờ nâng |
| k8s-ci | Version hiện tại | Kubernetes | Kubernetes cluster | Test song song | Chờ kiểm tra API |
| windows-build | Version hiện tại | Shell/Windows | Windows Server | Build Windows | Chờ kiểm thử riêng |
| production-deploy | Version được phê duyệt | Shell hoặc executor chuyên dụng | Host cô lập | Deployment | Protected |

Thay các giá trị minh họa bằng inventory thực tế. Không đưa token, URL chứa credential hoặc thông tin bí mật vào bảng quản lý phiên bản.

## 26. Quy tắc vận hành dài hạn

- Theo dõi release notes và security advisories của GitLab Runner.
- Duy trì một lịch nâng cấp định kỳ thay vì để Runner lệch phiên bản quá lâu.
- Pin phiên bản Runner manager và job image cần ổn định; nâng cấp có kiểm thử.
- Kiểm soát helper image và registry mirror.
- Tách Runner theo executor, trust level và loại workload.
- Không cho job không tin cậy dùng Runner privileged hoặc Runner deployment.
- Giữ concurrency và resource limits phù hợp với host/cluster.
- Theo dõi tỷ lệ job failure, pending time, provisioning time và runner availability.
- Xóa hoặc rotate Runner không còn sử dụng theo quy trình quản lý token.
- Ghi nhận phiên bản và thay đổi cấu hình để hỗ trợ audit và rollback.

## Checklist hoàn thành

- [ ] Mô tả được luồng GitLab server → Runner → executor → job environment.
- [ ] Phân biệt phiên bản server, Runner, chart, runtime, helper image và job image.
- [ ] Kiểm tra compatibility notes trước khi chọn phiên bản Runner.
- [ ] Chọn executor dựa trên isolation, platform, workload và chi phí.
- [ ] Hiểu khác biệt giữa Shell, Docker, Kubernetes và executor dùng instance.
- [ ] Sao lưu `config.toml` và inventory trước khi nâng cấp.
- [ ] Nâng Runner qua canary và kiểm tra workload đại diện.
- [ ] Kiểm tra helper image, checkout, cache, artifact và network.
- [ ] Xác minh trạng thái service, token, tags, protected status và concurrency.
- [ ] Có kế hoạch rollback đã kiểm tra tính tương thích với GitLab server.
- [ ] Ghi lại phiên bản và cấu hình để điều tra lỗi sau nâng cấp.

Khi quản lý phiên bản GitLab Runner cùng executor và runtime, nhóm có thể nâng cấp theo từng bước, phát hiện sớm lỗi tương thích và giữ cho pipeline thực thi nhất quán trên các pool runner khác nhau.
