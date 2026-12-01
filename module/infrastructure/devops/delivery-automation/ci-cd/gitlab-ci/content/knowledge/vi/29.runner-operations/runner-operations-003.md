# Thu thập log, chỉ số và tình trạng nhận job

GitLab Runner là thành phần thực thi job của pipeline. Khi job bị pending lâu, khởi động chậm, thường xuyên thất bại hoặc Runner biến mất khỏi danh sách, người vận hành cần biết vấn đề nằm ở đâu: dịch vụ Runner có đang chạy không, Runner có kết nối được GitLab không, GitLab có xem Runner là sẵn sàng không, Runner có nhận được job phù hợp không, hay máy thực thi đã hết tài nguyên.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thiết kế pipeline bằng `.gitlab-ci.yml` từ job, stage, rule và Runner đến build, kiểm thử, đóng gói và triển khai; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành. Việc vận hành Runner giúp các pipeline đó có năng lực thực thi ổn định và có thể chẩn đoán khi xảy ra sự cố.

Bài học này tập trung vào ba nguồn bằng chứng: log của tiến trình Runner, metrics để theo dõi xu hướng và trạng thái nhận job được GitLab hiển thị. Các nguồn này bổ sung cho nhau; một chỉ báo đơn lẻ không đủ để kết luận toàn bộ Runner đang hoạt động tốt.

## 1. Phân biệt các lớp trạng thái

Khi nói Runner “đang hoạt động”, cần xác định đang nói đến lớp nào:

| Lớp | Câu hỏi | Nguồn kiểm tra |
| --- | --- | --- |
| Tiến trình/dịch vụ | Process Runner có đang chạy trên máy hoặc trong container không? | Service manager, Docker/Kubernetes, `gitlab-runner status` |
| Kết nối GitLab | Runner đã đăng ký có xác thực và liên lạc được với GitLab không? | `gitlab-runner verify`, service log, API request metrics |
| Trạng thái trong GitLab | GitLab có nhận được contact gần đây không? Runner có bị pause không? | Build > Runners hoặc Admin > CI/CD > Runners |
| Khả năng nhận job | Runner có đúng scope, tag, protected setting và còn capacity để nhận job không? | Runner settings, job details, `config.toml`, metrics |
| Khả năng thực thi | Executor có tạo được container, pod, VM hoặc shell process và truy cập dependency không? | Runner log, executor log, host/cluster metrics |
| Chất lượng vận hành | Queue time, job duration, lỗi API và tài nguyên có nằm trong ngưỡng không? | Prometheus, Grafana, alerting |

Các trạng thái này có liên quan nhưng không đồng nghĩa. Dịch vụ có thể đang chạy trong khi token không còn hợp lệ. GitLab có thể hiển thị Runner online nhưng Runner đang bị pause. Runner có thể online và nhận job nhưng executor không tạo được pod vì thiếu quota. Một job có thể pending vì không có Runner phù hợp dù tất cả Runner khác đều khỏe.

Vì vậy, hãy bắt đầu từ triệu chứng cụ thể và đối chiếu log, status cùng metrics trong cùng khoảng thời gian.

## 2. Trạng thái Runner trong giao diện GitLab

Trong danh sách Runner, GitLab hiển thị trạng thái dựa trên lần Runner liên hệ gần nhất:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `online` | Runner đã liên hệ GitLab trong vòng 2 giờ gần nhất |
| `offline` | Runner không liên hệ GitLab trong hơn 2 giờ |
| `stale` | Runner không liên hệ GitLab trong hơn 7 ngày |
| `never_contacted` | Runner chưa từng liên hệ GitLab |

`offline` và `stale` là trạng thái liên lạc. Thuộc tính `paused` là điều khiển riêng: khi paused, Runner không nhận job mới dù tiến trình có thể vẫn đang chạy và vẫn có thể liên hệ GitLab. Vì thế, cần kiểm tra cả status lẫn trạng thái pause.

Trong giao diện dự án hoặc nhóm, mở Settings > CI/CD > Runners để xem Runner khả dụng cho phạm vi đó. Với Runner cấp instance, quản trị viên xem Admin > CI/CD > Runners. Kiểm tra các thông tin:

- Tên/description, loại Runner và scope (project, group hoặc instance).
- Status và thời điểm Last contact.
- Runner có bị pause không.
- Tags, tùy chọn nhận job không có tag và trạng thái protected.
- Phiên bản GitLab Runner và cảnh báo nâng cấp nếu có.
- Số job đã chạy và các Runner manager gắn với cấu hình đó.

`online` chỉ xác nhận GitLab nhận được contact gần đây. Nó không chứng minh executor còn đủ CPU, RAM, disk, network hoặc quota để chạy mọi loại job.

## 3. Phân biệt `status`, `verify` và `list` của CLI

Ba lệnh thường bị nhầm lẫn:

~~~bash
gitlab-runner status
gitlab-runner verify
gitlab-runner list
~~~

| Lệnh | Kiểm tra điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| `gitlab-runner status` | Trạng thái dịch vụ Runner trên máy; exit code 0 khi dịch vụ đang chạy, khác 0 khi không chạy | Không xác nhận Runner đang được GitLab cho phép nhận job |
| `gitlab-runner verify` | Các Runner đã đăng ký có thể kết nối đến GitLab hay không | Không xác nhận dịch vụ Runner đang sử dụng các cấu hình đó để chạy job |
| `gitlab-runner list` | Các Runner được lưu trong file cấu hình local | Không xác nhận kết nối hoặc trạng thái online trong GitLab |

Ví dụ, `verify` có thể báo Runner còn sống nhưng service chưa được khởi động. Ngược lại, `status` có thể trả về service đang chạy nhưng `verify` thất bại vì token, URL, DNS hoặc TLS có vấn đề.

Có thể kiểm tra thêm cấu hình trước khi restart:

~~~bash
gitlab-runner lint --config /etc/gitlab-runner/config.toml
gitlab-runner list
gitlab-runner verify
gitlab-runner status
~~~

`gitlab-runner lint` kiểm tra cú pháp TOML, một số lỗi ngữ nghĩa và key không hợp lệ/đánh vần sai. Kết quả lint tốt không thay thế việc kiểm tra kết nối và thử chạy job thực tế.

Trên Linux chạy service systemd, dùng quyền phù hợp với cách cài đặt:

~~~bash
sudo systemctl status gitlab-runner.service
sudo journalctl --unit=gitlab-runner.service -n 100 --no-pager
~~~

Trên Docker:

~~~bash
docker ps --filter name=gitlab-runner
docker logs --tail 100 gitlab-runner-container
~~~

Trên Kubernetes:

~~~bash
kubectl get pods -n gitlab-runner-system
kubectl logs -n gitlab-runner-system deployment/gitlab-runner --tail=100
~~~

Tên namespace, deployment hoặc container trong ví dụ cần thay bằng tên thực tế. Với Runner chạy dưới dạng Windows service, mở Event Viewer > Windows Logs > Application và lọc Source `gitlab-runner`.

## 4. Thu thập log có cấu trúc

Log Runner giúp giải thích sự kiện theo thời gian: bắt đầu polling, nhận job, chuẩn bị executor, lấy source, restore cache, tải artifact, chạy script và gửi trace/kết quả về GitLab.

Các mức log thường dùng:

| Mức | Khi sử dụng |
| --- | --- |
| `error` | Lỗi khiến một thao tác hoặc thành phần không thể tiếp tục |
| `warn` | Sự kiện bất thường cần theo dõi nhưng Runner có thể tiếp tục |
| `info` | Vận hành thông thường: khởi động, polling, job lifecycle và thay đổi trạng thái |
| `debug` | Chẩn đoán chi tiết khi log thông thường chưa đủ |

Có thể đặt mức log và định dạng trong phần global của `config.toml`:

~~~toml
log_level = "info"
log_format = "json"
check_interval = 3
~~~

`log_format = "json"` giúp hệ thống thu thập log phân tích từng trường, lọc theo `level`, `job`, `runner`, `system_id` hoặc `correlation_id`. Nếu dùng định dạng mặc định `runner`, log có thể chứa ANSI escape codes để tô màu; khi chuyển vào log aggregation, cân nhắc định dạng `json` hoặc `text`.

Trong hệ thống tập trung, nên lưu các trường tối thiểu:

- Thời gian và mức log.
- Runner name/ID và `system_id`.
- Job ID hoặc pipeline ID khi có.
- Executor và host/pod/VM thực thi.
- `correlation_id` cho API request.
- Endpoint, HTTP status và số lần retry nếu là lỗi kết nối.
- Thông báo lỗi và giai đoạn job đang thực hiện.

Không ghi runner authentication token, CI job token, access key, private key hoặc giá trị secret vào log. Log nên được giữ theo thời hạn phù hợp với chính sách bảo mật và khả năng điều tra của tổ chức.

## 5. Dùng correlation ID để nối log Runner với GitLab

Runner tạo correlation ID cho từng API request. Khi response từ GitLab có header `X-Request-Id`, Runner ghi ID đó trong log; nếu không nhận được ID từ response, Runner dùng UUID do chính nó tạo.

Correlation ID giúp nối sự kiện ở nhiều lớp: Runner, proxy/WAF/load balancer, Workhorse và GitLab API. Khi job request hoặc upload trace thất bại, hãy ghi lại:

- `correlation_id`.
- Runner name/ID và `system_id`.
- Job ID nếu request gắn với job.
- Thời điểm và endpoint.
- HTTP status, ví dụ 401, 403, 429 hoặc 5xx.
- Host/proxy/network path liên quan.

Nếu correlation ID là UUID fallback do Runner tự tạo, request có thể đã không đến GitLab Workhorse; hãy kiểm tra hop trung gian như proxy, WAF, CDN hoặc load balancer. Nếu GitLab trả `X-Request-Id`, dùng ID đó để tìm sự kiện tương ứng trong log phía server.

Không kết luận từ một dòng `Checking for jobs...` riêng lẻ. Đọc chuỗi log trước và sau nó để biết Runner đang polling bình thường, bị rate limit, mất kết nối hay đã nhận job.

## 6. Debug logging: chỉ bật có kiểm soát

Có thể bật debug tạm thời trong `config.toml`:

~~~toml
log_level = "debug"
~~~

Sau khi điều tra, trả về `info` hoặc mức phù hợp và restart/reload theo cách triển khai. Debug logging có thể ghi nội dung biến và secrets mà job nhận được. Masked variables không bảo vệ secret khỏi mọi nơi, đặc biệt là log container hoặc dữ liệu được ứng dụng ghi riêng.

Không bật debug lâu dài trên Runner xử lý production secrets. Không gửi log debug chưa lọc đến dịch vụ bên thứ ba. Không chạy lệnh `gitlab-runner --debug run` tùy tiện trên Shell executor: cách chạy thủ công có thể thay đổi user/service context và khiến job chạy với quyền không mong muốn. Ưu tiên bật mức log trong cấu hình service hiện tại, thu thập một lần tái hiện ngắn, lọc dữ liệu nhạy cảm rồi tắt debug.

## 7. Bật Prometheus metrics cho GitLab Runner

GitLab Runner có metrics endpoint Prometheus tích hợp tại đường dẫn `/metrics`. Endpoint chỉ được mở khi cấu hình metrics HTTP server. Có thể khai báo `listen_address` trong phần global của `config.toml`:

~~~toml
listen_address = "127.0.0.1:9252"
~~~

Sau khi thêm hoặc thay đổi `listen_address`, cần restart tiến trình Runner để HTTP server lắng nghe địa chỉ mới. Kiểm tra từ chính host:

~~~bash
curl --fail http://127.0.0.1:9252/metrics
~~~

`127.0.0.1:9252` chỉ lắng nghe loopback trên máy Runner. Nếu Prometheus ở máy khác, cấu hình địa chỉ private phù hợp và giới hạn truy cập bằng firewall, security group hoặc network policy.

Ví dụ `:9252` lắng nghe trên mọi network interface. Không dùng cách này mà không có kiểm soát mạng. Metrics endpoint không có authentication mặc định; người truy cập được endpoint có thể đọc trạng thái nội bộ Runner. Các endpoint `pprof` trên cùng HTTP server cũng không có authentication và có thể lộ command line hoặc dữ liệu profile của tiến trình.

Với Runner cài bằng Helm chart, cấu hình metrics trong `values.yaml` và expose port/service theo chart version đang dùng. Nếu chạy Runner trên Kubernetes, có thể dùng ServiceMonitor/PodMonitor của Prometheus Operator để scrape port metrics. Cần bảo đảm selector, namespace và port name khớp với Runner manager pods.

Ví dụ Prometheus scrape config cho các Runner cài trên VM:

~~~yaml
scrape_configs:
  - job_name: gitlab-runner
    metrics_path: /metrics
    scrape_interval: 30s
    static_configs:
      - targets:
          - runner-01.internal:9252
        labels:
          runner_name: linux-docker
      - targets:
          - runner-02.internal:9252
        labels:
          runner_name: windows-build
~~~

Tên host và label ở trên là ví dụ. Mỗi Runner nên có nhãn định danh ổn định để phân biệt metrics khi gom nhiều manager vào cùng Prometheus.

## 8. Những metrics nên theo dõi

GitLab Runner xuất metrics về hoạt động job, API request, concurrency, autoscaling và tài nguyên của tiến trình. Các metric có thể thay đổi theo phiên bản Runner; xem chính endpoint `/metrics` của bản đang chạy để xác nhận tên và label thực tế.

| Metric | Ý nghĩa vận hành |
| --- | --- |
| `gitlab_runner_jobs` | Số job đang thực thi, với các scope trong labels |
| `gitlab_runner_jobs_total` | Tổng số job đã thực thi |
| `gitlab_runner_job_duration_seconds` | Histogram thời lượng job |
| `gitlab_runner_job_queue_duration_seconds` | Histogram thời gian job chờ trong queue |
| `gitlab_runner_acceptable_job_queuing_duration_exceeded_total` | Số lần job vượt ngưỡng queue time đã cấu hình |
| `gitlab_runner_concurrent` | Giá trị cấu hình concurrency toàn cục |
| `gitlab_runner_limit` | Giới hạn job cho runner entry |
| `gitlab_runner_request_concurrency` | Số request đồng thời hiện tại để lấy job mới |
| `gitlab_runner_request_concurrency_exceeded_total` | Số lần vượt giới hạn request concurrency |
| `gitlab_runner_errors_total` | Bộ đếm log error/warning do Runner ghi nhận |
| `gitlab_runner_api_request_attempts_total` | Số lần thử API, có labels endpoint, method và status |
| `gitlab_runner_version_info` | Thông tin build/version Runner |
| `process_cpu_seconds_total` | CPU time của tiến trình Runner |
| `process_resident_memory_bytes` | RAM resident của tiến trình Runner |
| `process_open_fds` | Số file descriptor đang mở |

Với Runner autoscaling, theo dõi thêm các metric tạo máy, trạng thái máy, warm-up và số máy idle. Ví dụ `gitlab_runner_autoscaling_machine_creation_duration_seconds` giúp nhận biết thời gian provision VM tăng; `gitlab_runner_autoscaling_machine_states` cho biết số máy theo trạng thái như creating, idle, acquired, used hoặc removing.

Một dashboard hữu ích nên có các nhóm:

- Availability: Prometheus scrape target có `up=1`, Runner contact gần đây và Runner không bị pause.
- Queue: số job chờ, queue duration p50/p95/p99 và số lần vượt ngưỡng.
- Capacity: số job đang chạy so với `limit`/`concurrent`.
- Stability: tốc độ tăng `gitlab_runner_errors_total`, API status 429/5xx và lỗi kết nối.
- Host/manager: CPU, memory, file descriptors, disk, network và restart count.
- Autoscaling: thời gian tạo VM/pod, số máy idle và lỗi provision.

Đối với Kubernetes executor, job pods có thể được tạo rồi xóa liên tục. Cần theo dõi Runner manager pod và tài nguyên của cluster; metrics của manager không thay thế metrics của worker nodes, pod job hoặc Kubernetes API.

## 9. Đọc metrics để tìm điểm nghẽn

Một vài truy vấn PromQL minh họa:

~~~promql
# Tốc độ tăng lỗi/warning của Runner theo level
sum by (level) (rate(gitlab_runner_errors_total[5m]))

# P95 thời gian chờ queue của Runner
histogram_quantile(
  0.95,
  sum by (le) (rate(gitlab_runner_job_queue_duration_seconds_bucket[5m]))
)

# Số API request bị rate limit trong 10 phút
increase(gitlab_runner_api_request_attempts_total{status="429"}[10m])

# Kiểm tra Prometheus còn scrape được Runner
up{job="gitlab-runner"}
~~~

Các truy vấn cần điều chỉnh theo labels thực tế và cách scrape. Khi tính histogram trên nhiều Runner, giữ lại hoặc loại labels có chủ đích để không cộng nhầm các nhóm khác nhau. Với counter, dùng `rate()` hoặc `increase()` thay vì đọc giá trị tích lũy như một tốc độ.

Không bật high-cardinality metrics chỉ để có thêm chi tiết. Metric `gitlab_runner_job_stage_duration_seconds` có thể tạo rất nhiều time series và không được bật mặc định trong một số cấu hình. Chỉ bật khi có nhu cầu phân tích stage rõ ràng, sau đó giới hạn labels hoặc relabel/drop những series không cần thiết.

## 10. Hiểu tình trạng nhận job và capacity

Ba cấu hình quan trọng điều khiển số job và request:

| Cấu hình | Phạm vi | Tác dụng |
| --- | --- | --- |
| `concurrent` | Toàn bộ tiến trình Runner | Số job tối đa chạy đồng thời trên tất cả runner entries trong file cấu hình |
| `limit` | Một `[[runners]]` entry | Số job tối đa entry đó được phép chạy đồng thời; với autoscaling, ý nghĩa cụ thể tùy executor |
| `request_concurrency` | Một `[[runners]]` entry | Số request đồng thời gửi đến GitLab để xin job mới |

`check_interval` quy định khoảng thời gian Runner kiểm tra job mới; mặc định hiện hành là 3 giây. Long polling có thể giữ một request chờ job trong khoảng thời gian do GitLab Workhorse cấu hình. Khi bật long polling, cấu hình `concurrent`, `limit` và `request_concurrency` không cân đối có thể làm worker bị giữ trong request và khiến job khác khởi động chậm.

Ví dụ cấu hình minh họa:

~~~toml
concurrent = 6
check_interval = 3
log_level = "info"
log_format = "json"
listen_address = "127.0.0.1:9252"

[[runners]]
  name = "linux-docker"
  url = "https://gitlab.example.com"
  token = "<runner-authentication-token>"
  executor = "docker"
  limit = 4
  request_concurrency = 2
~~~

Token trong ví dụ là placeholder; không đưa token thật vào tài liệu hoặc chia sẻ log. Cấu hình thực tế cần cân đối theo số CPU/RAM, loại job, tốc độ provision, disk và giới hạn API. Không sao chép con số ví dụ nếu chưa đo tải.

Nếu `concurrent` nhỏ hơn số runner entries hoặc `request_concurrency` bị đặt bằng 1 trên Runner tải cao, long polling có thể tạo bottleneck. GitLab Runner có thể ghi cảnh báo `Long polling issues detected` và gợi ý cách khắc phục. Tăng concurrency không phải lúc nào cũng đúng: nếu host đã hết CPU/RAM hoặc disk I/O, tăng số job đồng thời sẽ làm job chậm hơn và tăng lỗi.

## 11. Vì sao job pending dù Runner có vẻ online?

Khi job không được nhận, kiểm tra theo thứ tự:

1. **Scope:** Runner có thuộc đúng project/group/instance và được bật cho project không?
2. **Pause:** Runner có đang paused không?
3. **Tags:** Job có tags nào? Runner có đủ tất cả tags mà job yêu cầu không?
4. **Untagged:** Nếu job không có tag, Runner có cho phép chạy untagged jobs không?
5. **Protected:** Job chạy trên protected branch/tag hay Runner chỉ nhận protected refs? Kiểm tra protected setting của Runner.
6. **Capacity:** `concurrent`, `limit` hoặc tài nguyên executor có đang đầy không?
7. **Polling:** Runner có request job không, `check_interval` và `request_concurrency` có hợp lý không?
8. **Connectivity:** Log có lỗi DNS, TLS, proxy, 401/403, 429 hoặc 5xx không?
9. **Executor:** Docker daemon, Kubernetes API, quota, image registry và storage có sẵn sàng không?
10. **Version:** Runner version có tương thích với GitLab và tính năng pipeline đang dùng không?

Một job có nhiều tags cần Runner có đủ các tags đó. Runner chỉ có một phần tag sẽ không khớp. `run_untagged` là cấu hình riêng; việc Runner online không làm nó tự động nhận job không tag.

Runner status cũng không phải phép đo queue. Nếu Runner online nhưng queue time tăng, xem metrics `gitlab_runner_jobs`, `gitlab_runner_limit`, `gitlab_runner_job_queue_duration_seconds` và log polling để phân biệt hết capacity với không match job.

## 12. Cảnh báo và ngưỡng vận hành

Alert nên dựa trên thời gian kéo dài và baseline của tổ chức, không chỉ một mẫu lỗi đơn lẻ. Ví dụ các tín hiệu có thể cảnh báo:

| Tín hiệu | Điều cần điều tra |
| --- | --- |
| Prometheus target `up=0` liên tục | Metrics endpoint, process Runner, firewall hoặc service discovery |
| Runner chuyển `offline` | Service/host mất, token/network lỗi hoặc manager không liên hệ GitLab |
| Queue p95 vượt SLO | Thiếu capacity, job demand tăng, tag mismatch hoặc polling bottleneck |
| `gitlab_runner_errors_total` tăng nhanh | Lỗi API, executor, autoscaling hoặc cấu hình |
| API 429 tăng | Rate limiting; kiểm tra job request volume và chính sách GitLab |
| CPU/RAM/disk gần ngưỡng | Host bão hòa, workspace/cache lớn hoặc job concurrency quá cao |
| Machine creation duration tăng | Cloud quota, API provider, image provisioning hoặc warm pool thiếu |
| Pod manager restart/OOM | Resource requests/limits, log volume, concurrent hoặc memory leak |

Thiết lập cảnh báo theo runner name, `system_id`, môi trường và nhóm executor để người trực biết thành phần nào đang gặp sự cố. Với một fleet lớn, phân biệt lỗi một manager với lỗi toàn bộ GitLab hoặc lỗi network chung.

## 13. Quy trình điều tra một job không được Runner nhận

Giả sử job ở trạng thái pending lâu:

**Bước 1 — Xác định điều kiện job.** Mở job details, đọc thông báo pending, tags, branch/tag, protected status và project scope. Ghi lại pipeline ID, job ID và thời điểm bắt đầu chờ.

**Bước 2 — Kiểm tra GitLab Runner list.** Xác định Runner phù hợp có online không, last contact, paused, tags, untagged và protected setting. Nếu không có Runner nào khớp, sửa scope/tag hoặc cấu hình job theo chủ đích.

**Bước 3 — Kiểm tra tiến trình Runner.** Dùng `gitlab-runner status`, service manager hoặc trạng thái pod/container. Sau đó dùng `gitlab-runner verify` để kiểm tra registered runner có kết nối được GitLab không. Hai lệnh trả lời hai câu hỏi khác nhau.

**Bước 4 — Đọc log đúng thời điểm.** Tìm dòng polling, lỗi API, correlation ID, rate limit hoặc lỗi executor. So sánh với log GitLab/proxy nếu có.

**Bước 5 — Đọc metrics.** Nếu `gitlab_runner_jobs` đang bằng capacity, Runner có thể đang bận. Nếu queue duration cao nhưng job running thấp, kiểm tra polling, tag/scope và API connectivity. Nếu lỗi provision tăng, kiểm tra cloud/Kubernetes executor.

**Bước 6 — Kiểm tra hạ tầng thực thi.** Xem CPU, RAM, disk, Docker daemon, Kubernetes quota, node pressure, registry và network. Đối với autoscaling, kiểm tra thời gian tạo instance và trạng thái idle/creating/used.

**Bước 7 — Thử một job nhỏ có tag phù hợp.** Chạy job kiểm tra đơn giản, không dùng secret hoặc môi trường production. Nếu job nhỏ chạy được, so sánh executor, image, service và resource requirements với job bị pending.

Ghi lại kết quả, thời gian và correlation ID để có thể so sánh lần sau. Tránh restart hàng loạt Runner trước khi xác định nguyên nhân vì hành động đó có thể làm mất log tạm thời và gián đoạn các job đang chạy.

## 14. Bảo trì Runner mà không làm gián đoạn job đang chạy

Khi cần bảo trì, có thể yêu cầu Runner dừng nhận job mới và chờ job hiện tại hoàn tất bằng graceful shutdown. Trên Linux, tín hiệu `SIGQUIT` được dùng cho mục đích này:

~~~bash
sudo kill -SIGQUIT <runner-main-pid>
~~~

Với systemd, dùng quy trình service đã cấu hình để gửi graceful signal. Không dùng `pkill` hoặc `killall` một cách tùy tiện với Shell/Docker executor vì có thể giết cả tiến trình con xử lý job, upload artifact hoặc cache.

`SIGINT`/`SIGTERM` yêu cầu Runner dừng các build đang chạy và thoát sớm hơn; gửi hai lần có thể force shutdown ngay. Chọn tín hiệu theo mục tiêu bảo trì. Trước khi thay đổi cấu hình, sao lưu `config.toml`, chạy `gitlab-runner lint`, triển khai theo từng nhóm Runner và quan sát metrics sau khi service hoạt động trở lại.

## 15. Bài thực hành

Tạo một Runner lab riêng, không xử lý production secrets. Kiểm tra `gitlab-runner status`, `gitlab-runner list` và `gitlab-runner verify`; ghi lại câu hỏi mà từng lệnh trả lời. Mở GitLab Runner list, so sánh trạng thái online/offline với thuộc tính paused và last contact.

Cấu hình log ở mức `info` với JSON format. Chạy một pipeline nhỏ có tag khớp Runner, sau đó tìm job ID, runner name và correlation ID trong log. Thu thập log trên hệ điều hành hoặc executor đang dùng. Bật debug trong thời gian ngắn trên môi trường lab để so sánh độ chi tiết, sau đó tắt debug và xác nhận log không chứa credential.

Bật metrics endpoint trên loopback port 9252. Dùng `curl` đọc `/metrics`, tìm các metric về jobs, queue duration, concurrency, API attempts và errors. Cấu hình Prometheus scrape endpoint, thêm nhãn Runner và dựng một dashboard có queue p95, jobs running, errors rate, API 429 và CPU/RAM của manager.

Tạo một job có tag không khớp để quan sát trạng thái pending. Sửa tag hoặc Runner scope, sau đó tạo thêm job không tag khi Runner không nhận untagged jobs. Xác nhận khác biệt giữa lỗi matching và lỗi service. Thử giới hạn concurrency trong môi trường lab để quan sát queue time tăng; khôi phục cấu hình ban đầu sau bài thử.

Cuối cùng, mô phỏng một sự cố kết nối hoặc executor trong môi trường thử nghiệm, thu thập log, metrics và correlation ID, xác định lớp bị lỗi và ghi lại cách khắc phục. Hoàn thành bài thực hành bằng một runbook ngắn gồm lệnh kiểm tra, dashboard, ngưỡng cảnh báo, người chịu trách nhiệm và bước phục hồi.

## Tài liệu tham khảo

- [GitLab Docs: Monitor GitLab Runner usage](https://docs.gitlab.com/runner/monitoring/)
- [GitLab Docs: Troubleshooting GitLab Runner](https://docs.gitlab.com/runner/faq/)
- [GitLab Docs: Advanced Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: GitLab Runner commands](https://docs.gitlab.com/runner/commands/)
- [GitLab Docs: Manage runners and runner statuses](https://docs.gitlab.com/ci/runners/runners_scope/)
- [GitLab Docs: Plan and operate a runner fleet](https://docs.gitlab.com/runner/fleet_scaling/)
