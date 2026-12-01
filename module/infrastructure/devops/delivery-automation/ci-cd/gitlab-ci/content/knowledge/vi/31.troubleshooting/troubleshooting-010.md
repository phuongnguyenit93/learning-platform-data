# Job timeout, hết bộ nhớ, đầy đĩa hoặc bị hủy ngoài dự kiến

## Mục tiêu

Sau bài này, bạn có thể phân loại các job thất bại do hết thời gian, thiếu bộ nhớ, hết dung lượng lưu trữ hoặc bị hủy; thu thập bằng chứng ở đúng lớp runner/executor; và chọn biện pháp khắc phục mà không che giấu lỗi hoặc làm mất dữ liệu cần điều tra. Bạn sẽ biết cách đặt timeout có dự phòng cho bước cleanup, theo dõi memory và disk, đọc trạng thái container/pod, và xử lý auto-cancel cùng retry có kiểm soát.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Một job bị dừng không phải lúc nào cũng do script sai. Nguyên nhân có thể nằm ở giới hạn thời gian, memory limit, disk của runner, eviction của Kubernetes, runner bị mất kết nối hoặc chính sách tự hủy pipeline.

## Phân loại triệu chứng trước khi sửa

Trước tiên, ghi lại trạng thái job, thời điểm bắt đầu/kết thúc, thông báo cuối trong trace, runner và executor, pipeline source, commit SHA và những thay đổi gần nhất. Phân biệt bốn nhóm chính:

| Nhóm | Dấu hiệu thường gặp | Nơi cần kiểm tra đầu tiên |
| --- | --- | --- |
| Timeout | Job chạy đến giới hạn thời gian; log báo execution timeout hoặc một command không kết thúc. | Job/project timeout, Runner maximum timeout, script và tiến trình con. |
| Out of memory (OOM) | Process bị `Killed`, exit code 137, container/pod có trạng thái `OOMKilled` hoặc kernel ghi nhận OOM. | Memory limit của Docker/Kubernetes, host memory và mức dùng của tiến trình. |
| Disk full | `No space left on device`, không tạo được file, cache/artifact upload lỗi hoặc container runtime không ghi được layer. | Filesystem và inode trên runner/node, workspace, Docker storage và ephemeral storage. |
| Unexpected cancellation | Job có trạng thái `canceled`, log bị cắt hoặc runner/pod dừng trước khi hoàn tất. | Người hoặc automation hủy job, auto-cancel, runner shutdown, pod eviction và sự kiện hạ tầng. |

Không kết luận OOM chỉ từ exit code 137: mã này thường tương ứng với SIGKILL nhưng tiến trình cũng có thể bị kill vì nguyên nhân khác. Tương tự, job `canceled` không chứng minh runner bị lỗi; có thể pipeline đã được người dùng hoặc chính sách GitLab chủ động hủy.

## Timeout có nhiều lớp

GitLab CI/CD và runner có một số giới hạn liên quan:

- **Project/job timeout:** giới hạn thời gian thực thi job được cấu hình trong project hoặc ghi đè ở job bằng keyword `timeout` nếu phiên bản GitLab hỗ trợ.
- **Runner maximum timeout:** giới hạn tối đa mà runner cho phép job sử dụng, được cấu hình trong runner settings hoặc `config.toml` tùy phiên bản.
- **Script timeout:** thời gian dành cho phần script của job; có thể đặt qua biến `RUNNER_SCRIPT_TIMEOUT` ở các phiên bản Runner hỗ trợ.
- **After-script timeout:** thời gian dành cho `after_script`; có thể đặt qua `RUNNER_AFTER_SCRIPT_TIMEOUT`.
- **Timeout của từng lệnh:** công cụ như `curl`, package manager, test runner hoặc lệnh `timeout` có thể có giới hạn riêng.

Timeout hiệu lực bị ràng buộc bởi cấu hình của GitLab và runner. Đặt `timeout` trong YAML cao hơn giới hạn project hoặc runner không làm job được chạy lâu hơn. Kiểm tra cấu hình thực tế của instance trước khi thay đổi.

Ví dụ đặt timeout cho job kiểm thử dài và dành thời gian cho cleanup:

```yaml
integration_tests:
  stage: test
  timeout: 50m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 42m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - timeout --signal=TERM --kill-after=20s 35m ./ci/run-integration-tests.sh
  after_script:
    - ./ci/collect-test-diagnostics.sh
```

Trong ví dụ, job timeout là 50 phút, script có giới hạn riêng và `after_script` có khoảng thời gian để thu thập chẩn đoán. Lệnh `timeout` ở trong script là một lớp bảo vệ bổ sung cho test process; nó không thay thế job timeout của GitLab. Cần bảo đảm tổng thời gian script, after_script và overhead còn nằm trong giới hạn job.

`after_script` chạy trong shell context riêng và không chia sẻ mọi thay đổi môi trường của `script`. Hãy ghi diagnostics vào đường dẫn trong workspace mà cả hai phần có thể truy cập. Nếu runner hoặc host bị kill đột ngột, không có bảo đảm `after_script` sẽ chạy.

## Điều tra job timeout

Khi job chạm timeout, hãy xác định nó đang:

1. Chờ một request mạng hoặc DNS.
2. Chờ package registry, container registry hay object storage.
3. Chạy test/build có thời lượng tăng theo kích thước đầu vào.
4. Bị deadlock hoặc chờ process con không thoát.
5. Chờ lock, resource group hoặc dịch vụ phụ trợ.
6. Upload artifact quá lớn hoặc bị nghẽn network.

Đối chiếu trace với thời điểm từng bước bắt đầu. Đừng chỉ tăng timeout nếu nguyên nhân là request không có timeout hoặc tiến trình treo vô hạn.

Ví dụ đặt timeout cho request mạng:

```sh
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 30 \
  https://packages.example.internal/health
```

Với test suite, đo thời lượng từng nhóm test, số worker và thời gian setup/teardown. Nếu thời gian tăng đột ngột, so sánh commit, dependency, cache hit/miss, runner load và dịch vụ test.

### Timeout job và timeout command

GNU `timeout` thường trả exit code 124 khi command vượt thời hạn; nếu command bị kill sau grace period, mã trả về có thể khác tùy cách kết thúc. Đây là trạng thái của command bên trong job. GitLab job timeout là giới hạn tổng thể do nền tảng/runner quản lý. Ghi rõ lớp timeout trong log để tránh nhầm lẫn.

Không tự động retry mọi job timeout. Nếu timeout do test suite vượt capacity hoặc endpoint bị treo, retry có thể tiêu tốn thêm runner minutes mà không giải quyết nguyên nhân. Chỉ retry lỗi hạ tầng được xác định là tạm thời và bảo đảm thao tác có thể chạy lại an toàn.

## Điều tra out of memory

OOM xảy ra khi một tiến trình hoặc container vượt giới hạn memory được cấp, hoặc host không còn đủ memory và kernel phải kết thúc tiến trình. Nguồn giới hạn có thể là:

- Memory limit của Docker container.
- Memory limit của Kubernetes pod/container.
- Cgroup limit trên runner host.
- RAM vật lý hoặc swap của máy runner.
- Nhiều job đồng thời tranh cùng tài nguyên.

### Dấu hiệu thường gặp

- Log đột ngột dừng ở một bước build/test và có `Killed`.
- Exit code 137 hoặc process nhận SIGKILL.
- Docker container báo `OOMKilled=true`.
- Kubernetes pod có `lastState.terminated.reason: OOMKilled` hoặc exit code 137.
- Kernel log có thông báo `Out of memory` hoặc `Killed process`.

Exit code 137 là dấu hiệu để điều tra, không phải bằng chứng đủ để kết luận OOM. Hãy kiểm tra container state, cgroup counters, pod events và kernel logs nếu có quyền.

### Kiểm tra Docker executor

Trên host Docker runner, administrator có thể kiểm tra container đã kết thúc:

```sh
docker inspect <container_id> --format '{{.State.OOMKilled}} {{.State.ExitCode}}'
docker stats --no-stream
journalctl -k --since '30 minutes ago' | grep -Ei 'oom|killed process'
```

Thay `<container_id>` bằng ID container liên quan. Runner có thể đã dọn container sau job; khi đó cần bật cơ chế quan sát phù hợp hoặc kiểm tra daemon/kernel logs trong thời gian sự cố. Không bật giữ container vô thời hạn chỉ để debug vì sẽ làm tăng disk usage và rủi ro dữ liệu còn sót.

Docker executor có thể áp dụng giới hạn CPU/memory qua cấu hình runner như `memory`, `memory_swap` hoặc CPU limits, tùy phiên bản và cấu hình. Tăng limit chỉ khi host còn capacity và workload thực sự cần; giới hạn quá cao cho nhiều job đồng thời có thể làm host OOM.

### Kiểm tra Kubernetes executor

Với Kubernetes executor, xem trạng thái pod và sự kiện:

```sh
kubectl describe pod <job-pod> -n <runner-namespace>
kubectl get pod <job-pod> -n <runner-namespace> -o wide
kubectl get pod <job-pod> -n <runner-namespace> -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
```

Kiểm tra `resources.requests` và `resources.limits` của container build/helper/service, namespace quota và node memory pressure. Pod có thể bị OOMKilled ở container build nhưng helper vẫn có trạng thái khác; cần xem từng container status.

Không nâng memory limit một cách máy móc. Nếu job có memory leak, tăng limit chỉ trì hoãn lỗi và tăng chi phí. Đo peak memory, phân tích heap/profile và giới hạn số worker song song trước.

### Giảm memory pressure

- Giảm số tiến trình build/test chạy song song.
- Chia test suite thành shard với giới hạn concurrency hợp lý.
- Đặt heap limit cho JVM hoặc runtime tương ứng với memory limit của container.
- Tránh giữ toàn bộ artifact hoặc test data lớn trong RAM.
- Dùng streaming thay vì đọc toàn bộ file vào bộ nhớ.
- Kiểm tra memory leak và tiến trình con không được thu hồi.
- Cấp runner size phù hợp theo workload và tránh đặt nhiều job nặng trên cùng host.

Ví dụ với Java, `-Xmx` cần thấp hơn memory limit của container để còn chỗ cho metaspace, thread stacks, direct buffers và tiến trình phụ. Nếu container limit là 4 GiB, đặt heap 4 GiB có thể vẫn khiến container bị OOM.

## Điều tra disk full

Disk full có thể xuất hiện ở nhiều filesystem khác nhau: workspace của runner, Docker image/layer storage, cache directory, temporary directory, Kubernetes node ephemeral storage hoặc volume của dịch vụ. Xác định đúng filesystem trước khi xóa dữ liệu.

### Kiểm tra dung lượng và inode

Trên Linux runner host:

```sh
df -h
df -i
du -xhd1 /var/lib/gitlab-runner 2>/dev/null | sort -h
du -xhd1 /var/lib/docker 2>/dev/null | sort -h
```

`df -h` kiểm tra block space; `df -i` kiểm tra inode. Một filesystem có thể còn nhiều GB nhưng hết inode do hàng triệu file nhỏ. `du` giúp tìm thư mục lớn nhưng không hiển thị file đã bị xóa mà tiến trình vẫn đang mở.

Kiểm tra file đã xóa nhưng còn được process giữ:

```sh
sudo lsof +L1
```

Nếu một log file bị xóa nhưng daemon vẫn giữ file descriptor, dung lượng chưa được giải phóng cho đến khi process đóng file hoặc restart theo quy trình.

### Kiểm tra Docker storage

```sh
docker system df
docker image ls
docker container ls -a
```

Docker layer, image cũ, container dở dang và build cache có thể chiếm disk. Trước khi cleanup, xác định runner có đang chạy job khác và image/layer nào đang được dùng.

Không chạy `docker system prune -a --volumes` một cách tùy tiện trên runner dùng chung. Lệnh này có thể xóa image, cache và volume mà job khác hoặc workload cần. Dùng cleanup theo chính sách, thời điểm ít tải và phạm vi đã kiểm tra.

### Kiểm tra Kubernetes ephemeral storage

Pod có thể bị eviction khi node thiếu ephemeral storage hoặc vượt giới hạn container. Kiểm tra pod events, node conditions (`DiskPressure`), requests/limits cho ephemeral storage và kích thước `emptyDir`/container writable layer.

```sh
kubectl describe pod <job-pod> -n <runner-namespace>
kubectl describe node <node-name>
```

Nếu pod bị `Evicted` do `DiskPressure`, tăng CPU/memory sẽ không giải quyết. Cần xem node filesystem, image cache, logs, emptyDir và ephemeral storage quota.

### Giảm disk usage trong pipeline

- Giới hạn file được lưu trong `artifacts:paths`; không upload cả workspace nếu chỉ cần `dist/` và report.
- Đặt `expire_in` theo nhu cầu debug, promotion và rollback.
- Dọn file tạm sau khi hoàn tất, nhưng không xóa trước khi artifact được upload.
- Giới hạn cache paths và dùng key ổn định theo lock file.
- Tránh tạo nhiều bản sao archive hoặc dependency trong các job liên tiếp.
- Dùng image gọn, loại bỏ package cache trong image build nếu phù hợp.
- Thiết lập cleanup cho registry và runner cache theo chính sách.

Ví dụ thu gọn artifact:

```yaml
build:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
      - reports/junit.xml
    expire_in: 7 days
```

Không giảm retention của release package hoặc evidence bắt buộc chỉ để giải quyết quota ngắn hạn. Xác định loại dữ liệu đang chiếm storage và owner trước khi xóa.

## Điều tra job bị hủy ngoài dự kiến

Job có thể bị hủy bởi nhiều nguồn:

- Người dùng bấm Cancel job hoặc Cancel pipeline.
- Pipeline mới làm pipeline cũ bị auto-cancel theo project/workflow policy.
- Job hoặc pipeline bị hủy bởi API hoặc automation.
- Runner bị restart, host bị shutdown hoặc autoscaler thu hồi máy.
- Kubernetes pod bị eviction, node mất kết nối hoặc bị xóa.
- Job bị hủy khi pipeline dừng vì failure ở một job khác theo chính sách.

Trước khi retry, kiểm tra trạng thái pipeline, audit/event log nếu có, commit mới hơn, runner service log và pod/node events. Nếu cancellation có chủ đích, chạy lại job có thể gây deploy hoặc publish lặp.

### `interruptible` và auto-cancel

`interruptible` cho biết job có thể bị hủy trong các tình huống auto-cancel pipeline theo chính sách GitLab hay không. Dùng cho công việc có thể chạy lại an toàn như lint, unit test hoặc build tạm. Với job có side effect khó đảo ngược như deploy, migration hoặc publish release, cần cân nhắc để job không bị auto-cancel giữa thao tác.

```yaml
unit_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/unit-tests.sh

deploy_production:
  stage: deploy
  interruptible: false
  environment:
    name: production
  script:
    - ./ci/deploy.sh production
```

`interruptible: false` không ngăn người có quyền hủy thủ công hoặc mọi loại sự cố hạ tầng. Nó chỉ ảnh hưởng hành vi auto-cancel trong các trường hợp được GitLab hỗ trợ. Kiểm tra `workflow:auto_cancel` và project settings để hiểu chính sách thực tế.

### Thiết kế job có thể dừng an toàn

Với job có thể bị hủy, hãy:

- Dùng thao tác idempotent hoặc có thể tiếp tục từ trạng thái đã ghi nhận.
- Ghi trạng thái trước/sau side effect vào hệ thống đích.
- Dùng lock như `resource_group` khi nhiều job có thể tác động cùng môi trường.
- Thiết kế deploy theo release ID/digest, không dựa vào tag mutable.
- Có cơ chế rollback hoặc reconcile nếu job bị dừng giữa chừng.
- Không dựa hoàn toàn vào `after_script` để hoàn tác side effect; nó có thể không chạy khi runner mất đột ngột.

`resource_group` tuần tự hóa job dùng cùng resource; nó không ngăn pipeline bị tạo, không thay thế idempotency và không tự khôi phục thao tác đã dở dang.

## Thu thập diagnostics khi job thất bại

Có thể dùng `after_script` và `artifacts:when: always` để giữ thông tin chẩn đoán trong những lỗi thông thường:

```yaml
diagnostic_build:
  stage: test
  timeout: 30m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 24m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 4m
  script:
    - mkdir -p diagnostics
    - ./ci/run-tests.sh
  after_script:
    - mkdir -p diagnostics
    - date -u +%Y-%m-%dT%H:%M:%SZ > diagnostics/collected-at.txt
    - df -h > diagnostics/disk.txt || true
    - df -i > diagnostics/inodes.txt || true
    - free -h > diagnostics/memory.txt || true
  artifacts:
    when: always
    paths:
      - diagnostics/
    expire_in: 7 days
```

Ví dụ này thu thập diagnostics trong container job. `free -h` có thể phản ánh view của container hoặc host tùy runtime; nó không thay thế số liệu cgroup/container metrics. Các lệnh cũng không thể chẩn đoán đầy đủ nếu runner host đã hết disk hoặc container bị kill trước khi `after_script` chạy.

Không đưa `env`, `.env`, credential files, raw request headers hoặc secrets vào diagnostics. Với runner dùng chung, dữ liệu memory/disk có thể tiết lộ thông tin về workload khác; chỉ thu thập thông tin được phép trong phạm vi job.

Để điều tra ở host, cần administrator hoặc monitoring của runner thu thập Docker daemon logs, kernel OOM logs, filesystem metrics và Kubernetes events. Không cố cấp quyền privileged cho job chỉ để job tự đọc host logs.

## Retry và recovery có kiểm soát

Retry chỉ phù hợp khi nguyên nhân tạm thời và thao tác có thể chạy lại. Trước khi cấu hình retry:

1. Phân loại lỗi là script/application, runner system, network, timeout, OOM hay cancellation.
2. Xác định job có side effect hay không.
3. Kiểm tra job có idempotent và có thể tiếp tục an toàn không.
4. Giới hạn số lần retry và chỉ áp dụng cho failure type phù hợp.
5. Ghi nhận attempt number để tránh che lấp lỗi lặp lại.

Ví dụ chỉ retry một lần cho lỗi hạ tầng runner:

```yaml
build:
  stage: build
  retry:
    max: 1
    when:
      - runner_system_failure
  script:
    - ./ci/build.sh
```

Không retry OOM hoặc disk full trước khi xử lý capacity; lần chạy tiếp theo có thể gặp lại cùng lỗi. Không retry deploy nếu chưa biết thao tác trước đó đã hoàn tất một phần hay chưa.

## Bảng quyết định nhanh

| Log hoặc trạng thái | Bằng chứng cần tìm | Hướng xử lý đầu tiên |
| --- | --- | --- |
| `Job execution took longer than...` | Job/project/runner timeout và thời gian từng command. | Tìm bước chậm hoặc treo; đặt timeout ở đúng lớp và thêm request deadline. |
| Exit code `124` | Command được bọc bởi GNU `timeout`. | Xác định command vượt giới hạn; xem lại timeout và tiến độ. |
| Exit code `137` hoặc `Killed` | Docker `OOMKilled`, cgroup memory events, kernel logs hoặc pod state. | Xác nhận OOM trước khi tăng memory; giảm concurrency hoặc sửa memory use. |
| `No space left on device` | `df -h`, `df -i`, Docker storage, workspace và ephemeral storage. | Xác định filesystem đầy; cleanup đúng owner hoặc tăng capacity. |
| Pod `Evicted` | Pod/node events, `DiskPressure`, memory pressure và resource limits. | Xử lý node resource hoặc pod requests/limits theo nguyên nhân. |
| Job `canceled` ngay sau commit mới | Auto-cancel policy và pipeline mới hơn. | Xác nhận hành vi mong muốn; điều chỉnh `interruptible`/auto-cancel nếu cần. |
| Job dừng khi runner restart | Runner service log, host event, autoscaler hoặc node lifecycle. | Ổn định runner/host và thiết kế job có thể chạy lại. |
| Job canceled khi deploy đang chạy | Audit/event log, deployment state và lock/resource group. | Kiểm tra trạng thái hệ thống đích trước khi retry hoặc rollback. |

## Bài thực hành

1. Tạo job test có timeout ngắn trong project thử nghiệm; quan sát thông báo timeout và phân biệt job timeout với timeout của command.
2. Thêm `RUNNER_SCRIPT_TIMEOUT` và `RUNNER_AFTER_SCRIPT_TIMEOUT`; xác nhận diagnostics có thời gian chạy khi script timeout thông thường.
3. Chạy một workload memory nặng trong container thử nghiệm với limit thấp; quan sát exit code và xác minh `OOMKilled` hoặc cgroup evidence.
4. Tạo nhiều file tạm trong workspace thử nghiệm để quan sát block space và inode; xóa đúng thư mục sau khi hoàn thành.
5. Trên runner Docker thử nghiệm, xem `docker system df` và xác định image/layer/cache có thể cleanup theo chính sách.
6. Với Kubernetes executor thử nghiệm, xem pod events và phân biệt OOMKilled với eviction do DiskPressure.
7. Bật auto-cancel cho pipeline cũ trong project thử nghiệm; dùng `interruptible` cho test job và giữ deploy job không interruptible.
8. Mô phỏng job bị hủy giữa một thao tác có side effect; kiểm tra khả năng phát hiện trạng thái dở dang và recovery.
9. Chỉ retry một lỗi runner system failure có thể tái chạy an toàn; so sánh với việc retry OOM/disk full chưa xử lý.
10. Viết runbook gồm triệu chứng, bằng chứng cần thu, owner của runner/hạ tầng và điều kiện an toàn trước khi retry.

Khi hoàn thành, bạn có thể phân biệt timeout, OOM, disk exhaustion và cancellation bằng bằng chứng từ job, runner và executor. Chẩn đoán đúng lớp, giới hạn retry và thiết kế cleanup/recovery an toàn giúp pipeline ổn định mà không che giấu lỗi hoặc làm phát sinh side effect trùng.
