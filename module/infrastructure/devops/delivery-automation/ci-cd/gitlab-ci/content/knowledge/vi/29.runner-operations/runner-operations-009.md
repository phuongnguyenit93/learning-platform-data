# Phục hồi sau mất runner và xử lý job còn treo

GitLab Runner là thành phần thực thi job CI/CD. Khi máy runner mất kết nối, service bị dừng, executor gặp lỗi hoặc không còn runner phù hợp, job có thể nằm chờ lâu, chuyển sang trạng thái không rõ ràng hoặc thất bại giữa chừng. Phục hồi đúng cách cần xác định runner manager nào bị ảnh hưởng, job đang ở trạng thái nào, nguyên nhân nằm ở GitLab, mạng, executor hay máy chủ, rồi mới khôi phục runner và quyết định retry job.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, runner là mắt xích nối cấu hình `.gitlab-ci.yml` với môi trường thực thi build, test, package và deploy. Mất runner không đồng nghĩa pipeline đã mất toàn bộ dữ liệu; tuy nhiên, một job đang chạy trên host bị mất có thể không thể tiếp tục từ điểm dừng. Job retry thường chạy lại từ đầu, vì vậy script cần có tính idempotent và artifact quan trọng phải được lưu sau khi hoàn tất.

## 1. Phân biệt runner, runner manager, executor và job

Các thành phần này liên quan nhưng có vòng đời khác nhau:

| Thành phần | Vai trò | Ví dụ sự cố |
|---|---|---|
| GitLab project/group/instance runner | Đối tượng runner được gán cho project, group hoặc instance; có tags và chính sách sử dụng. | Runner bị pause, bị khóa ở project khác hoặc không được phép chạy protected job. |
| Runner manager | Một tiến trình GitLab Runner đang kết nối GitLab để nhận job; mỗi manager có thể chạy trên một host hoặc pod riêng. | Service bị dừng, host mất mạng, process crash. |
| Executor | Cách manager tạo môi trường chạy job. | Docker daemon lỗi, Kubernetes API không truy cập được, shell workspace hết dung lượng. |
| Job | Một lần thực thi script của pipeline trên executor. | Job pending, running nhưng runner mất kết nối, timeout hoặc failed. |

Một runner object có thể được vận hành bởi một hoặc nhiều runner manager. Vì vậy, khi UI báo runner offline, cần kiểm tra manager cụ thể nào mất heartbeat. Một manager khác của cùng runner có thể vẫn nhận job mới, nhưng không có nghĩa nó sẽ tiếp quản tiến trình job đang chạy trên host đã mất.

## 2. Nhận biết trạng thái job và dấu hiệu runner lỗi

Từ **stuck job** thường mô tả triệu chứng vận hành: job nằm pending vì không tìm được runner phù hợp hoặc không có runner khả dụng. Đây không nhất thiết là một trạng thái job riêng trong mọi phiên bản GitLab.

| Trạng thái/triệu chứng | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|
| `pending` trong thời gian dài | Job đang đợi runner hoặc slot thực thi. | Runner online, tags, protected setting, project assignment và concurrency. |
| UI hiển thị cảnh báo stuck | Không có runner đủ điều kiện nhận job hoặc runner không khả dụng. | Tags, paused/offline, run untagged, runner scope và quyền project. |
| `running` nhưng log không cập nhật | Job đã được giao nhưng runner manager/executor có thể mất kết nối hoặc bị treo. | Runner service, host, executor, network và job timeout. |
| `canceling` kéo dài | GitLab đã yêu cầu hủy nhưng runner chưa xác nhận hoặc executor chưa dừng được tiến trình. | Runner connectivity, process/container/pod còn tồn tại và timeout. |
| `failed` với lỗi runner/system | Job thất bại do runner, executor, API hoặc môi trường thực thi. | Job trace và runner logs quanh thời điểm lỗi. |
| `waiting_for_resource` | Job đang chờ tài nguyên được khóa, thường do `resource_group`. | Job đang giữ resource group và thứ tự queue. |
| Runner `offline` | Runner manager không gửi heartbeat hoặc không thể kết nối GitLab. | Service/process, DNS, TLS, proxy và kết nối outbound. |
| Runner `paused` | Runner bị tạm dừng nhận job theo cấu hình. | Project/group runner settings và lịch bảo trì. |

Đừng retry ngay khi chỉ thấy job pending. Nếu nguyên nhân là tag không khớp hoặc runner bị pause, retry nhiều lần chỉ tạo thêm job chờ và làm queue khó theo dõi hơn.

## 3. Runbook phục hồi tổng quát

Thực hiện theo trình tự để tránh hủy nhầm job còn hoạt động hoặc làm mất bằng chứng chẩn đoán:

1. Xác định project, pipeline ID, job ID, runner ID/description và thời điểm job bắt đầu lỗi.
2. Phân loại job: pending/stuck, running không cập nhật, canceling, failed hay waiting for resource.
3. Kiểm tra trạng thái runner trong GitLab và manager tương ứng trên host.
4. Kiểm tra mạng, tài nguyên host và executor; lưu log cần thiết trước khi restart.
5. Khôi phục service/host hoặc thay runner manager nếu host đã mất hoàn toàn.
6. Xác minh runner có thể kết nối và nhận một job kiểm tra đơn giản.
7. Xử lý job cũ: chờ, cancel hoặc retry dựa trên trạng thái thực tế và side effect của script.
8. Theo dõi queue, job failures và tài nguyên sau khi runner hoạt động trở lại.

```mermaid
flowchart TD
    A["Job bị pending hoặc không cập nhật"] --> B{"Job đang ở trạng thái nào?"}
    B -->|"Pending / stuck"| C["Kiểm tra runner eligibility, tags, pause và capacity"]
    B -->|"Running / canceling"| D["Kiểm tra manager, host và executor"]
    B -->|"Failed"| E["Đọc job trace và runner logs"]
    C --> F{"Có runner phù hợp và online?"}
    F -->|"Không"| G["Khôi phục hoặc đăng ký runner manager"]
    F -->|"Có"| H["Kiểm tra slot, queue và cấu hình job"]
    D --> I{"Host/process còn hoạt động?"}
    I -->|"Có"| J["Khôi phục service/executor"]
    I -->|"Không"| G
    E --> K["Xác định lỗi transient hay lỗi script"]
    G --> L["Verify runner và chạy diagnostic job"]
    J --> L
    H --> L
    K --> M["Sửa nguyên nhân rồi quyết định retry"]
    L --> N["Kiểm tra job cũ và side effects"]
    M --> N
    N --> O["Cancel/retry có kiểm soát và theo dõi"]
```

## 4. Thu thập thông tin trước khi thay đổi runner

Trong GitLab, mở **Build > Jobs** hoặc pipeline chứa job lỗi để ghi lại:

- Project, pipeline ID, job ID và commit SHA.
- Tên job, stage, tags yêu cầu và `timeout`.
- Runner description/ID hiển thị trên job.
- Thời điểm log cuối cùng được cập nhật.
- Job trace, thông báo lỗi và trạng thái cuối cùng.
- Job có `resource_group`, `needs`, `retry`, `interruptible` hay không.
- Job có side effect như publish image, deploy, migration hoặc tạo tài nguyên ngoài hay không.

Trong **Settings > CI/CD > Runners**, kiểm tra runner được gán cho project/group, trạng thái manager, tags, paused, protected, locked và tùy chọn nhận job không tag. Tên mục có thể khác theo phiên bản GitLab.

Không chia sẻ runner authentication token, `CI_JOB_TOKEN`, deploy token hoặc secret trong ticket/log. Khi gửi log cho người khác, loại bỏ header xác thực, URL chứa token, biến môi trường và dữ liệu nhạy cảm.

## 5. Kiểm tra runner manager trên Linux

Nếu cài GitLab Runner như system service trên Linux, kiểm tra service và log:

```bash
sudo gitlab-runner status
sudo gitlab-runner list
sudo gitlab-runner verify
sudo systemctl status gitlab-runner
sudo journalctl -u gitlab-runner --since "30 minutes ago" --no-pager
```

Ý nghĩa:

- `status` cho biết service runner trên host có đang chạy hay không.
- `list` hiển thị runner được cấu hình cục bộ trong `config.toml`.
- `verify` kiểm tra runner đã đăng ký có thể liên hệ GitLab hay không; lệnh này không chứng minh executor hoặc mọi job đang khỏe.
- `systemctl status` và `journalctl` giúp xác định process exit, lỗi cấu hình, lỗi TLS/network và thời điểm restart.

Nếu đã lưu log và xác nhận process manager bị treo hoặc dừng, có thể khởi động lại service:

```bash
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
sudo gitlab-runner verify
```

Restart manager có thể làm job đang được manager/executor quản lý bị gián đoạn tùy executor và cách shutdown. Trước khi restart, xác định job đang chạy và mức độ an toàn khi bị ngắt. Không restart liên tục theo chu kỳ nếu chưa tìm nguyên nhân; việc đó có thể làm job thất bại lặp lại.

## 6. Kiểm tra runner chạy bằng Docker

Nếu runner manager chạy trong container Docker:

```bash
docker ps -a --filter name=gitlab-runner
docker logs --since 30m gitlab-runner
docker inspect gitlab-runner
docker stats --no-stream gitlab-runner
```

Kiểm tra:

- Container có đang chạy và có restart loop không.
- Mount chứa `config.toml` và runner system ID còn đúng không.
- Docker daemon có hoạt động và runner manager có thể gọi Docker API không.
- Disk, inode và Docker storage có đầy không.
- Network của container có resolve và kết nối GitLab coordinator không.

Chỉ sau khi lưu log và xác định manager container bị lỗi mới cân nhắc:

```bash
docker restart gitlab-runner
docker logs --since 5m gitlab-runner
```

Lệnh restart container chỉ khởi động lại runner manager container; nó không bảo đảm phục hồi một build container đã mất, cũng không tiếp tục job từ điểm dừng. Kiểm tra các container build còn sót và xử lý chúng theo chính sách executor trước khi xóa.

## 7. Kiểm tra runner trên Windows

Với GitLab Runner cài như Windows service, mở PowerShell có quyền phù hợp:

```powershell
Get-Service -Name gitlab-runner
Get-WinEvent -LogName Application -MaxEvents 100 |
  Where-Object { $_.ProviderName -match 'gitlab-runner' } |
  Select-Object TimeCreated, LevelDisplayName, Message
```

Nếu đã xác định service dừng hoặc lỗi process và lưu log cần thiết:

```powershell
Restart-Service -Name gitlab-runner
Get-Service -Name gitlab-runner
gitlab-runner.exe verify
```

Kiểm tra user chạy service, quyền truy cập thư mục build, biến proxy, certificate store và quyền truy cập executor. Một service chạy dưới tài khoản khác với phiên đăng nhập tương tác có thể không nhìn thấy cùng environment variables hoặc network drive.

## 8. Xác định runner offline hay job không có runner phù hợp

Runner online vẫn có thể không nhận job nếu cấu hình không khớp. Kiểm tra lần lượt:

| Cấu hình | Câu hỏi cần xác minh |
|---|---|
| Tags | Job yêu cầu các tag nào? Runner có đầy đủ các tag đó không? |
| Run untagged jobs | Job không có tag; runner có được phép nhận job không tag không? |
| Protected runner | Job đến từ protected branch/tag đủ điều kiện sử dụng runner không? |
| Paused | Runner có đang bị pause không? |
| Project/group assignment | Runner có được gán vào project/group chứa pipeline không? |
| Locked runner | Runner có bị khóa ở project khác hoặc phạm vi khác không? |
| Shared/group/project runner | Project đã bật loại runner tương ứng chưa? |
| Runner version | Phiên bản runner có tương thích với GitLab instance và executor không? |
| Capacity | Tất cả slot/concurrency có đang được sử dụng không? |

Nếu runner online nhưng tag sai, sửa runner tags hoặc job tags theo chính sách đã thống nhất. Không thêm tag production vào một runner không tin cậy chỉ để job hết pending.

## 9. Kiểm tra concurrency và năng lực xử lý

Job có thể pending dù runner online vì runner hết slot hoặc host quá tải. Cấu hình thường liên quan:

- `concurrent`: số job tối đa mà một tiến trình GitLab Runner có thể xử lý đồng thời trên toàn bộ cấu hình runner của tiến trình đó.
- `limit`: giới hạn số job đồng thời cho một runner entry.
- `request_concurrency`: số request đồng thời runner gửi tới GitLab để lấy job.
- CPU, memory, disk, inode, network và quota của executor.

Ví dụ `config.toml` rút gọn:

```toml
concurrent = 4
check_interval = 3
shutdown_timeout = 30

[[runners]]
  name = "linux-docker-build"
  url = "https://gitlab.example.com"
  token = "glrt-REDACTED"
  executor = "docker"
  limit = 2
  request_concurrency = 2

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
```

Đây là cấu hình minh họa; không sao chép token mẫu hoặc đưa token thật vào tài liệu/log. `concurrent = 4` giới hạn tổng số job của tiến trình, còn `limit = 2` giới hạn runner entry này. Tăng các giá trị mà không đo CPU/memory/disk có thể làm job chậm hơn hoặc khiến executor cạn tài nguyên.

Nếu queue tăng, kiểm tra runner đang bận thật hay đang không nhận được job. Tăng concurrency chỉ hợp lý khi host và executor còn capacity; nếu thiếu host, cân nhắc thêm runner manager/worker hoặc autoscaling thay vì ép một máy chạy quá tải.

## 10. Kiểm tra network và kết nối GitLab coordinator

Runner manager cần kết nối outbound tới GitLab instance qua URL đã cấu hình. Các lỗi thường gặp:

- DNS không phân giải được hostname GitLab.
- Firewall/proxy chặn HTTPS hoặc WebSocket/long polling theo cấu hình instance.
- Certificate CA nội bộ chưa được cài trên host/container.
- Proxy environment variables không được truyền vào service.
- Đồng hồ hệ thống lệch làm xác thực TLS hoặc token gặp vấn đề.
- GitLab instance hoặc reverse proxy đang lỗi/giới hạn request.

Kiểm tra DNS và HTTPS từ chính môi trường chạy runner, không chỉ từ laptop quản trị:

```bash
getent hosts gitlab.example.com
curl --fail --silent --show-error --head https://gitlab.example.com/
timedatectl status
```

Nếu dùng CA nội bộ, cài CA theo cách GitLab Runner và hệ điều hành hỗ trợ. Không khắc phục bằng cách tắt xác minh TLS hoặc bỏ qua certificate validation. Kiểm tra proxy và firewall với quản trị mạng nếu runner không thể truy cập endpoint cần thiết.

## 11. Kiểm tra executor và tài nguyên host

### Docker executor

Kiểm tra Docker daemon, build container, image pull, storage driver, network và quyền truy cập socket. Các lỗi `Cannot connect to the Docker daemon`, image pull timeout hoặc `no space left on device` thường là vấn đề executor/host, không phải pipeline YAML.

### Kubernetes executor

Kiểm tra namespace, service account, RBAC, quota, node capacity và Pod được tạo cho job. Pod có thể pending do thiếu CPU/memory, image pull error, PVC không mount được hoặc admission policy từ chối.

Lệnh chẩn đoán ví dụ (thay `gitlab-runner` bằng namespace mà Kubernetes executor thực tế được cấu hình sử dụng):

```bash
kubectl get pods -n gitlab-runner
kubectl describe pod <job-pod> -n gitlab-runner
kubectl get events -n gitlab-runner --sort-by=.lastTimestamp
```

Thay `<job-pod>` bằng tên Pod thực tế. Không xóa Pod hoặc namespace trước khi thu thập events/logs và xác định job đã được GitLab đánh dấu kết thúc hay chưa.

### Shell executor

Shell executor chạy script trực tiếp trên host. Kiểm tra user service, quyền file, shell/path, toolchain và workspace. Không dùng shell runner dùng chung với các job không cùng mức tin cậy; workspace cũ có thể chứa file còn sót hoặc dữ liệu từ job trước.

### Disk, memory và process

Kiểm tra dung lượng filesystem, inode, memory, process treo, container/pod cũ và log tăng bất thường. Dọn dữ liệu theo chính sách runner; không xóa toàn bộ build/cache directories khi job khác vẫn đang dùng chúng.

## 12. Phục hồi khi host runner mất hoàn toàn

Nếu VM/host bị hỏng hoặc bị xóa, runner manager trên host đó không thể tự phục hồi. Thực hiện:

1. Xác nhận host đã mất và không còn process/job nào hoạt động ở nơi khác.
2. Ghi nhận runner ID, project/group scope, tags, protected/locked settings và executor trước khi thay thế.
3. Tạo host/VM/container runner manager mới từ image hoặc cấu hình đã kiểm soát.
4. Cài phiên bản GitLab Runner tương thích và executor cần thiết.
5. Đăng ký runner manager bằng runner authentication token phù hợp hoặc khôi phục cấu hình theo quy trình nội bộ.
6. Tạo system ID riêng cho manager mới; không clone một system ID sang nhiều manager.
7. Áp dụng lại tags, protected flag, scope, concurrency và executor settings ở đúng nơi quản lý.
8. Chạy `gitlab-runner verify`, kiểm tra runner online và chạy diagnostic job không có side effect.
9. Chỉ sau khi xác minh capacity mới cho phép queue production nhận runner mới.
10. Dọn runner manager cũ/stale trong GitLab sau khi chắc chắn host cũ không thể quay lại hoạt động.

Ví dụ đăng ký manager bằng runner authentication token đã cấp trong GitLab:

```bash
sudo gitlab-runner register \
  --url "https://gitlab.example.com" \
  --token "$RUNNER_AUTH_TOKEN"
```

Lệnh có thể hỏi executor và các tham số cần thiết tùy phiên bản. Runner authentication token hiện đại thường có tiền tố `glrt-`; lấy token từ trang quản lý runner và lưu trong secret store. Không dùng registration token cũ nếu instance đã chuyển sang workflow runner authentication token. Không paste token vào shell history hoặc log.

Nếu host cũ chỉ tạm thời mất mạng, không tạo runner mới ngay. Khi cả manager cũ và manager mới cùng hoạt động, có thể phát sinh capacity hoặc quản trị trùng lặp khó theo dõi. Xác định rõ host cũ còn khả năng quay lại hay không trước khi thay thế.

## 13. Xử lý job pending hoặc stuck

Job pending thường cần khắc phục khả năng nhận job:

1. Mở job để xem thông báo không có runner phù hợp hoặc tag yêu cầu.
2. Kiểm tra runner online, không paused và được gán cho project.
3. Đối chiếu tag job với tag runner.
4. Kiểm tra protected runner/ref và tùy chọn run untagged.
5. Kiểm tra concurrency, `limit`, queue và executor capacity.
6. Sửa nguyên nhân cấu hình hoặc khôi phục runner.
7. Đợi job được schedule; chỉ cancel/retry nếu job đã ở trạng thái kết thúc hoặc cần tạo attempt mới theo quy trình.

Không xóa job pending để “làm sạch” queue nếu chưa xác định vì sao runner không nhận nó. Cần giữ lại pipeline/job ID để đối chiếu với thời điểm runner phục hồi.

## 14. Xử lý job running nhưng runner đã mất

Job running trên host mất có thể không tiếp tục cập nhật log. GitLab không tự checkpoint shell process, container hay workspace để chuyển job sang runner khác. Một runner manager khác thường chỉ nhận job mới; nó không tiếp quản process đang chạy dở.

Quy trình:

1. Xác nhận runner manager/host thực sự không còn hoạt động và không chỉ bị chậm log.
2. Kiểm tra executor xem container/Pod/process của job còn chạy không.
3. Nếu job vẫn chạy ở host còn sống, khôi phục kết nối hoặc chờ job hoàn tất; tránh tạo attempt thứ hai chạy song song.
4. Nếu host đã mất và job không thể hoàn tất, cancel job trong giao diện/API khi cần giải phóng pipeline.
5. Nếu job đang `canceling`, chờ runner xác nhận trong khoảng thời gian hợp lý; khi runner không thể quay lại, theo dõi timeout và trạng thái cuối.
6. Kiểm tra side effect trước khi retry: package đã publish chưa, deployment đã áp dụng một phần chưa, migration đã chạy chưa.
7. Retry job từ đầu chỉ khi script an toàn để chạy lại hoặc trạng thái bên ngoài đã được reconcile.

Job retry là một lần thực thi mới từ đầu, không phải resume từ lệnh cuối cùng. Nếu cần phục hồi tiến trình dài, ứng dụng phải tự lưu checkpoint bền vững hoặc chia công việc thành các job nhỏ với artifact/checkpoint có version.

## 15. Cancel, retry và timeout đúng cách

| Thao tác | Dùng khi nào | Lưu ý |
|---|---|---|
| Chờ runner khôi phục | Job pending và runner sắp hoạt động lại; hoặc job còn chạy trên host. | Theo dõi queue và job timeout. |
| Cancel | Job running/canceling đã mất khả năng hoàn tất hoặc cần dừng attempt cũ trước khi retry. | Cancel không bảo đảm script cleanup đã chạy nếu host mất. |
| Retry | Job đã failed/canceled và nguyên nhân transient đã được sửa. | Chạy lại từ đầu; kiểm tra idempotency và side effect. |
| Tăng timeout | Công việc hợp lệ cần thời gian lâu hơn giới hạn hiện tại. | Không tăng timeout để che job treo do runner/network. |
| Giảm timeout | Job có thể phát hiện treo sớm và không cần thời gian dài. | Chọn đủ thời gian cho trường hợp bình thường và thời gian cleanup. |

Ví dụ cấu hình retry có giới hạn cho lỗi hạ tầng:

```yaml
integration_tests:
  stage: test
  timeout: 30m
  retry:
    max: 1
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
  script:
    - ./ci/integration-tests.sh
```

Chỉ retry một lần trong ví dụ. Hãy kiểm tra các failure reason được hỗ trợ bởi phiên bản GitLab đang dùng. Không thêm `script_failure` vào danh sách retry nếu lỗi logic/test cần developer sửa; retry lỗi deterministic chỉ làm tăng chi phí và che dấu nguyên nhân.

## 16. Thiết kế job có thể phục hồi và chạy lặp an toàn

Runner có thể mất giữa chừng, vì vậy job tạo side effect cần được thiết kế để có thể kiểm tra và chạy lại:

- Dùng image/package digest hoặc release ID cố định thay vì tag mutable.
- Ghi lại bước đã hoàn thành vào hệ thống bền vững nếu job dài và có nhiều giai đoạn.
- Dùng idempotency key cho API tạo tài nguyên, phát hành hoặc deploy.
- Trước khi tạo tài nguyên, kiểm tra tài nguyên đã tồn tại chưa và có thuộc attempt hiện tại không.
- Dùng `resource_group` cho job GitLab cập nhật cùng môi trường; dùng lock ở hệ thống đích nếu có nhiều nguồn điều khiển.
- Chia job lớn thành bước nhỏ; truyền artifact/checkpoint có checksum và version.
- Đặt `timeout` hữu hạn và log tiến độ định kỳ để phân biệt job chậm với job treo.
- Có cơ chế TTL hoặc garbage collector cho tài nguyên test để xử lý trường hợp `after_script` không chạy.

Không dựa hoàn toàn vào `after_script` để dọn tài nguyên. Nếu host hoặc runner process bị mất, script cleanup có thể không được thực thi. Hãy có TTL ở môi trường tạm hoặc một job/scheduler độc lập để thu hồi tài nguyên cũ.

## 17. Runner manager dự phòng và autoscaling

Nhiều runner manager giúp tăng khả năng nhận job khi một host offline. Có thể triển khai:

- Nhiều manager cùng dùng một runner object theo mô hình GitLab hỗ trợ.
- Runner manager trên VM/instance ephemeral được autoscaling theo queue.
- Kubernetes executor tạo Pod riêng cho mỗi job.
- Pool runner tách theo workload và mức tin cậy: build, test, release, deploy.

Tuy nhiên, HA của runner manager chủ yếu bảo vệ **khả năng nhận job mới**. Nó không tự động chuyển một job đang chạy trên host bị mất sang host khác. Job đang chạy cần timeout/cancel/retry hoặc cơ chế checkpoint do ứng dụng tự thiết kế.

Khi dùng nhiều manager:

- Không chia sẻ cùng working directory có thể ghi giữa các manager.
- Đảm bảo mỗi manager có system ID riêng.
- Quản lý token và config bằng secret management.
- Đặt concurrency theo capacity thực tế của từng host.
- Tách runner pool production khỏi runner pool untrusted.
- Theo dõi manager offline, stale manager và runner token bị thu hồi.
- Thử nghiệm mất một manager trong môi trường staging trước khi áp dụng production.

## 18. Xử lý job treo do resource group hoặc executor queue

Không phải job pending lâu nào cũng do runner mất. Job có thể ở `waiting_for_resource` vì một job khác đang giữ `resource_group`, hoặc Pod/VM executor chưa được cấp phát.

Kiểm tra:

- Job nào đang giữ resource group và có đang chạy lâu bất thường không.
- Process mode của resource group có khiến job mới phải chờ job cũ không.
- Runner manager có slot rảnh nhưng executor không tạo được container/Pod không.
- Kubernetes namespace có quota, node capacity và PVC phù hợp không.
- Autoscaler có đang chờ cloud capacity hoặc bị lỗi quyền API không.

Không thay đổi process mode hoặc hủy job đang giữ resource group nếu chưa biết side effect của nó. Với deploy, nên ưu tiên tính đúng đắn và thứ tự release hơn việc giải phóng queue bằng cách hủy tùy tiện.

## 19. Bảo vệ dữ liệu và trạng thái sau sự cố

Sau khi runner mất, cần xác định dữ liệu nào đã được lưu và dữ liệu nào chỉ tồn tại trên host:

| Dữ liệu | Nơi lưu thường gặp | Sau khi host mất |
|---|---|---|
| Job trace/log | GitLab job trace | Thường còn phần log đã được upload trước khi mất kết nối. |
| Artifact | GitLab artifact storage sau khi job upload hoàn tất | Chỉ có nếu đã upload; file chỉ nằm trong workspace sẽ mất. |
| Cache | Cache backend/local runner cache | Có thể còn hoặc mất tùy backend; cache có thể tạo lại. |
| Workspace | Filesystem/container của executor | Thường mất cùng host/container. |
| Deployment state | Kubernetes/cloud/service đích | Phải kiểm tra trực tiếp ở hệ thống đích. |
| Release metadata | Registry, GitLab release hoặc hệ thống metadata | Kiểm tra digest/version và thời điểm publish. |

Không giả định job thất bại đồng nghĩa không có side effect. Ví dụ, image có thể đã push xong nhưng runner mất trước khi cập nhật job status; deployment có thể đã áp dụng nhưng log cuối không được gửi lên GitLab. Trước khi retry publish/deploy, kiểm tra registry và hệ thống đích để tránh tạo release hoặc thao tác trùng.

## 20. Theo dõi và cảnh báo để phát hiện sớm

Nên theo dõi các chỉ số theo runner manager, runner pool và project:

- Số runner manager online/offline và thời gian offline.
- Số job pending/stuck và tuổi của job pending lâu nhất.
- Thời gian từ pending đến running (queue wait time).
- Job failure theo runner, executor và failure reason.
- Tỷ lệ job bị retry/cancel/timeout.
- CPU, memory, disk, inode, network và số container/Pod còn tồn tại.
- Concurrency đang dùng so với `concurrent`/`limit`.
- Lỗi kết nối GitLab coordinator, DNS, TLS, proxy và executor API.
- Cache hit/miss và thời gian tải artifact/dependency.

Thiết lập cảnh báo khi runner pool production không còn manager online, pending age vượt SLA, disk gần đầy hoặc tỷ lệ runner system failure tăng đột biến. Cảnh báo nên chứa runner ID/description, project, job ID và link log, không chứa token hoặc secret.

## 21. Bảng xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Job pending và báo không có runner phù hợp | Tags, protected setting, runner scope hoặc runner bị pause. | Đối chiếu job tags và runner configuration; không gán runner production cho job không tin cậy. |
| Runner offline trong GitLab | Service dừng, host mất mạng hoặc manager không liên hệ coordinator. | Kiểm tra service/log, DNS/TLS/proxy và outbound connection. |
| Runner online nhưng job không chạy | Hết concurrency, runner không nhận untagged hoặc project chưa bật runner. | Kiểm tra `concurrent`, `limit`, tags và runner assignment. |
| Job running nhưng trace không cập nhật | Manager/executor treo hoặc host mất. | Kiểm tra process, container/Pod và timeout; cancel/retry sau khi đánh giá side effect. |
| Job stuck ở canceling | Runner không nhận được yêu cầu hủy hoặc executor không dừng process. | Khôi phục kết nối, kiểm tra process còn tồn tại và chờ timeout có kiểm soát. |
| `gitlab-runner verify` thất bại | Token/URL sai, runner bị xóa/thu hồi hoặc network/TLS lỗi. | Kiểm tra config và token scope; đăng ký lại chỉ khi cần và được phê duyệt. |
| Docker executor không tạo container | Docker daemon, permission, storage hoặc image registry lỗi. | Kiểm tra daemon logs, socket permission, disk và image pull. |
| Kubernetes executor tạo Pod pending | Thiếu capacity, quota, RBAC, PVC hoặc image pull secret. | `describe pod`, events, quota, node và service account. |
| Job timeout lặp lại | Job thực sự chậm, runner quá tải hoặc có deadlock/network issue. | So sánh thời gian bình thường, logs, tài nguyên và timeout policy. |
| Retry tạo publish/deploy trùng | Script không idempotent hoặc side effect đã hoàn tất trước khi runner mất. | Kiểm tra release/digest ở hệ thống đích và dùng idempotency key/guard. |

## 22. Checklist phục hồi sau mất runner

- Ghi lại project, pipeline ID, job ID, runner ID và thời điểm sự cố.
- Phân biệt runner offline với runner paused và job pending không có runner phù hợp.
- Kiểm tra trạng thái runner manager trên đúng host.
- Lưu log trước khi restart hoặc thay host.
- Kiểm tra network, TLS, proxy, disk, memory và executor.
- Xác nhận tags, protected flag, runner scope và concurrency.
- Nếu host mất, tạo manager mới với system ID riêng và token được quản lý an toàn.
- Chạy `gitlab-runner verify` và diagnostic job trước khi nhận workload quan trọng.
- Kiểm tra job cũ còn chạy hay có side effect chưa được ghi nhận.
- Cancel/retry có kiểm soát; nhớ retry chạy job từ đầu.
- Xác minh artifact, image digest, deployment và migration ở hệ thống đích.
- Theo dõi pending queue và failure rate sau phục hồi.
- Dọn runner manager stale và tài nguyên executor còn sót sau khi xác nhận an toàn.

## 23. Ghi nhớ

Phục hồi runner bắt đầu bằng việc phân biệt runner object, runner manager, executor và job. Job pending/stuck thường cần kiểm tra runner eligibility, tags, protected setting và capacity; job running không cập nhật cần kiểm tra manager, host và executor. `gitlab-runner verify` giúp kiểm tra kết nối đăng ký nhưng không chứng minh job đang chạy khỏe. Khi host mất hoàn toàn, tạo runner manager mới và xác minh trước khi nhận job; không kỳ vọng manager khác tiếp tục job cũ. Cancel/retry phải dựa trên trạng thái thực tế và side effect, vì retry chạy lại từ đầu. Thiết kế job idempotent, timeout hữu hạn, checkpoint/artifact bền vững, runner manager dự phòng và monitoring giúp pipeline phục hồi có kiểm soát sau sự cố.
