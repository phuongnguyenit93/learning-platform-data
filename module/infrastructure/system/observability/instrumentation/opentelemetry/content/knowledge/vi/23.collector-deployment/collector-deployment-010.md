# Khởi động lại, nâng cấp lần lượt và dừng có kiểm soát

OpenTelemetry Collector nằm trên đường vận chuyển telemetry giữa ứng dụng và backend. Restart hoặc nâng cấp Collector không đúng cách có thể làm mất các batch đang nằm trong bộ nhớ, làm gián đoạn scrape, đọc lại log file hoặc chia một trace qua nhiều tail-sampling instances. Vì vậy, cần chuẩn bị đường nhận thay thế, cho Collector thời gian dừng, hiểu trạng thái nào được lưu bền vững và xác minh dữ liệu sau khi tiến trình khởi động lại.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot gửi traces, metrics và logs qua OTLP đến Collector. Bài này hướng dẫn quy trình restart, rolling upgrade và controlled shutdown cho Collector agent, sidecar và gateway; cách drain traffic, flush/retry, dùng persistent queue và filelog checkpoint; cấu hình Kubernetes rollout; quản lý tail-sampling state; và chuẩn bị rollback an toàn.

## 1. Vì sao cần dừng Collector có kiểm soát?

Collector có thể đang giữ dữ liệu ở nhiều vị trí:

- Receiver đang xử lý request hoặc scrape response.
- Processor đang giữ batch hoặc state, ví dụ `batch` và `tail_sampling`.
- Exporter đang gửi dữ liệu hoặc chờ retry.
- Sending queue đang giữ batch trong RAM hoặc persistent storage.
- `filelog` receiver đang theo dõi offset của các file nguồn.
- `k8sattributes` và các component khác giữ cache/state tạm thời.

Nếu tiến trình bị kill ngay, dữ liệu chỉ nằm trong RAM có thể mất. Persistent queue có thể giữ batch đã ghi bền vững nếu exporter và storage extension được cấu hình đúng. Filelog checkpoint giúp receiver tiếp tục từ offset đã lưu, nhưng checkpoint không thay thế exporter queue. Tail-sampling state thường nằm trong bộ nhớ và có thể mất khi Collector restart.

Mục tiêu của controlled shutdown là giảm lượng dữ liệu đang bay, ngừng nhận thêm traffic vào instance sắp dừng, cho các component thực hiện lifecycle shutdown, và bảo toàn phần dữ liệu chưa export bằng cơ chế đã kiểm chứng.

## 2. Phân biệt restart, rolling upgrade và controlled stop

| Hoạt động | Mục đích | Phạm vi ảnh hưởng |
|---|---|---|
| Restart | Khởi động lại cùng phiên bản/cấu hình để khôi phục tiến trình hoặc áp dụng thay đổi | Một instance hoặc một nhóm instance |
| Rolling upgrade | Thay phiên bản từng instance, giữ một phần capacity phục vụ traffic | Toàn bộ deployment/DaemonSet theo từng đợt |
| Controlled stop | Dừng Collector khi không còn cần nhận telemetry | Một instance hoặc toàn bộ hệ thống |

Các hoạt động đều cần kiểm tra cấu hình trước khi thực hiện và xác minh sau khi hoàn tất. Rolling upgrade còn cần tương thích giữa các phiên bản chạy đồng thời, routing và trạng thái lưu trữ.

## 3. Chuẩn bị trước khi restart hoặc nâng cấp

Trước khi dừng một Collector, xác định vai trò và topology của nó:

- **Agent/DaemonSet:** nhận telemetry từ workloads trên node và có thể đọc file local.
- **Sidecar:** nhận telemetry từ một pod hoặc ứng dụng cụ thể.
- **Gateway:** nhận traffic từ nhiều services, có thể enrich, route hoặc tail sample.
- **Collector đơn lẻ:** có thể là điểm nhận duy nhất; cần một endpoint thay thế hoặc cửa sổ gián đoạn được chấp thuận.

Checklist trước thao tác:

1. Xác định instance, version, image digest và cấu hình hiện hành.
2. Kiểm tra backend và Collector upstream/downstream đang hoạt động.
3. Ghi nhận throughput, exporter failures, retry rate, queue utilization, refused/dropped data và memory.
4. Xác định queue nào nằm trong RAM, queue nào dùng persistent storage.
5. Xác nhận filelog checkpoint và source log files có được giữ qua restart không.
6. Kiểm tra `tail_sampling` có state đang chờ quyết định hay không.
7. Xác nhận ứng dụng có endpoint Collector dự phòng, retry hoặc buffering phù hợp.
8. Kiểm tra version mới hỗ trợ component/configuration hiện tại và validate bằng đúng binary mới.
9. Chuẩn bị cách rollback image và cấu hình.
10. Chọn một instance canary hoặc một nhóm nhỏ để nâng cấp trước.

Không bắt đầu rollout khi queue đang tăng liên tục, backend đang lỗi kéo dài hoặc Collector đã chạm giới hạn memory/disk. Trước tiên cần hiểu và xử lý backlog hiện tại.

## 4. Drain traffic trước khi dừng một instance

Drain là ngừng đưa traffic mới đến instance sắp dừng trong khi cho các kết nối hoặc công việc hiện tại có cơ hội hoàn tất.

Với gateway sau load balancer hoặc Kubernetes Service:

1. Đánh dấu instance không còn sẵn sàng nhận traffic mới hoặc loại nó khỏi upstream pool.
2. Chờ thay đổi endpoint/routing được áp dụng.
3. Theo dõi số kết nối và tốc độ receiver nhận dữ liệu để xác nhận traffic mới đã giảm.
4. Chờ các request đang xử lý hoàn tất trong giới hạn thời gian.
5. Gửi tín hiệu shutdown.

Với agent/DaemonSet, ứng dụng thường gửi đến agent local. Khi agent dừng, exporter của ứng dụng có thể gặp lỗi tạm thời và retry theo cấu hình. Cần xác nhận Java agent/Spring Boot SDK có retry/buffering phù hợp và không giả định dữ liệu luôn được giữ bền vững ở phía ứng dụng.

Với sidecar, việc dừng sidecar cùng pod có thể làm mất đường export của ứng dụng. Phải điều phối vòng đời app và sidecar theo nền tảng; nếu app tiếp tục ghi telemetry trong lúc sidecar đã dừng, các batch có thể bị giữ ở SDK hoặc bị mất tùy cấu hình.

## 5. SIGTERM và graceful shutdown

Trong môi trường Linux/container, cách phổ biến là gửi `SIGTERM` để yêu cầu Collector dừng có kiểm soát. Runtime Collector sẽ thực hiện lifecycle shutdown của các component theo phiên bản đang chạy. Sau khi hết thời gian chờ, orchestrator hoặc process manager có thể gửi `SIGKILL`, khi đó tiến trình không còn cơ hội flush hoặc đóng state theo cách bình thường.

Một số nguyên tắc:

- Dùng `SIGTERM` hoặc cơ chế stop chính thức của process manager.
- Cấp đủ thời gian shutdown cho workload và exporter queue.
- Theo dõi log shutdown để biết component nào hoàn tất hoặc gặp lỗi.
- Không xem việc process thoát với exit code thành công là bằng chứng mọi telemetry đã đến backend.
- Kiểm tra semantics shutdown/flush của Collector version và exporter components thực tế.

Graceful shutdown không đồng nghĩa bảo đảm gửi hết mọi dữ liệu. Batch đang nằm trong RAM, queue chưa persistent, retry chưa hoàn tất hoặc tail-sampling state có thể không được khôi phục sau restart. Hãy dùng persistent queue khi cần bảo toàn batch đã được ghi bền vững và kiểm thử hành vi restart với đúng exporter/storage version.

## 6. Flush, retry và persistent sending queue

Exporter thường có cơ chế retry cho lỗi tạm thời và có thể có sending queue. Queue trong RAM giúp hấp thụ backend chậm trong lúc Collector còn chạy; nó không tự tồn tại qua process restart.

Persistent queue sử dụng storage extension, ví dụ `file_storage`, để giữ batch trên disk nếu exporter helper/component hỗ trợ:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
```

Đây là ví dụ cấu hình minh họa. Cần xác nhận exporter hỗ trợ persistent queue, schema đúng phiên bản, directory có quyền ghi và volume thực sự bền vững. Persistent queue giữ các batch đã được ghi vào storage; nó không bảo đảm lưu mọi dữ liệu đang nằm trong receiver, processor hoặc batch buffer.

### 6.1. Kiểm tra queue trước và sau shutdown

Trước khi dừng:

- Kiểm tra queue utilization và xu hướng tăng/giảm.
- Nếu backend đang khỏe, chờ queue giảm xuống mức thấp hoặc ổn định.
- Nếu backend đang lỗi, xác nhận persistent queue có đủ dung lượng và volume không có lỗi.
- Không restart nhiều replicas cùng lúc nếu queue đang gần đầy.

Sau khi khởi động lại:

- Kiểm tra exporter có đọc lại persistent queue không.
- Theo dõi queue drain rate và retry failures.
- Xác nhận backend nhận telemetry mới và backlog cũ.
- Kiểm tra dropped/refused counters và lỗi storage.

Queue đầy hoặc volume đầy vẫn có thể làm batch mới bị từ chối/mất. Persistent queue là một lớp bảo vệ, không phải cam kết exactly-once delivery.

## 7. Filelog checkpoint và log rotation trong lúc restart

Khi Collector dùng `filelog`, receiver lưu offset để biết đã đọc đến đâu. Nếu storage checkpoint được cấu hình và tồn tại qua restart, receiver có thể tiếp tục từ offset đã lưu. Nếu checkpoint mất, receiver có thể đọc lại hoặc bỏ qua dữ liệu cũ tùy `start_at`, trạng thái file và cách rotation.

Trước khi restart Collector đọc file:

1. Xác nhận source log files vẫn được giữ trong thời gian Collector dừng.
2. Xác nhận checkpoint directory nằm trên volume bền vững nếu cần resume.
3. Kiểm tra quyền truy cập và ownership của volume sau khi pod/container được tạo lại.
4. Kiểm tra ứng dụng không xóa/rotate file nhanh hơn tốc độ Collector có thể đọc.
5. Tránh chạy hai Collector cùng đọc một file/offset nếu chưa có thiết kế chia sẻ state được hỗ trợ.

Checkpoint và exporter queue có mục đích khác nhau. Checkpoint lưu vị trí đọc file; exporter queue lưu batch chờ gửi. Nếu receiver đã cập nhật checkpoint nhưng batch chưa được export và không có persistent queue, restart vẫn có thể làm mất phần dữ liệu đó tùy thời điểm và semantics của component.

## 8. Tail sampling và state mất khi restart

Tail sampling giữ spans của trace trong bộ nhớ để đợi đủ dữ liệu rồi mới áp dụng policy. Khi Collector restart, state đang chờ quyết định có thể mất hoặc trace có thể bị thiếu spans.

Với gateway có tail sampling:

- Dùng trace-aware routing để tất cả spans của một trace đến cùng sampling instance.
- Drain traffic mới trước khi dừng instance.
- Cho các trace đang được giữ có thời gian hoàn tất và qua `decision_wait` khi kiến trúc cho phép.
- Tránh nâng cấp đồng thời nhiều replicas khiến trace bị chia giữa phiên bản cũ và mới.
- Xác minh tail-sampling state/metrics và trace completeness sau rollout.

Không giả định persistent exporter queue bảo toàn tail-sampling state. Queue chỉ lưu batch đã được chuyển đến exporter; nó không thay thế bộ nhớ trace đang chờ policy.

## 9. Kubernetes rolling upgrade cho gateway Deployment

Với Collector gateway chạy bằng Deployment, `RollingUpdate` có thể tạo pod mới trước khi xóa pod cũ. `maxSurge` và `maxUnavailable` điều khiển số pod bổ sung và số pod có thể không sẵn sàng trong rollout.

Ví dụ cấu hình rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-gateway
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  selector:
    matchLabels:
      app: otel-gateway
  template:
    metadata:
      labels:
        app: otel-gateway
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: otel-collector
          image: otel/opentelemetry-collector-contrib:0.x.y
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: health
              containerPort: 13133
          readinessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            failureThreshold: 3
```

Các giá trị là ví dụ, cần thay bằng version/image đã kiểm thử và health endpoint đúng với cấu hình `health_check` của Collector. `maxUnavailable: 0` yêu cầu giữ số replicas sẵn sàng trong rollout nếu cluster còn capacity để tạo pod surge. `terminationGracePeriodSeconds` đặt thời gian tối đa cho quá trình kết thúc pod trước khi bị cưỡng chế dừng.

Readiness probe quyết định pod có được xem là sẵn sàng phục vụ theo cấu hình probe. Nó không tự chứng minh exporter đã gửi thành công hoặc queue đã drain. Có thể cần thêm kiểm tra vận hành dựa trên internal metrics và backend.

### 9.1. Readiness, liveness và startup probes

- **Readiness:** loại pod khỏi endpoint phục vụ khi chưa sẵn sàng; hữu ích khi Collector khởi động hoặc đang được drain.
- **Liveness:** phát hiện process bị treo và yêu cầu kubelet khởi động lại; cấu hình quá nhạy có thể gây restart loop khi Collector chỉ đang chịu tải cao.
- **Startup:** cho phép Collector có thời gian khởi động component/cache trước khi liveness bắt đầu kiểm tra.

Không dùng liveness để kiểm tra backend telemetry có sẵn hay không nếu backend gián đoạn sẽ làm Collector bị restart liên tục. Readiness cũng cần phản ánh mục tiêu phục vụ traffic, không nên phụ thuộc vào một backend ngoài phạm vi kiểm soát nếu điều đó khiến toàn bộ Collector bị rút khỏi service ngoài ý muốn.

### 9.2. PodDisruptionBudget không thay thế rollout strategy

PodDisruptionBudget (PDB) giúp giới hạn gián đoạn do các voluntary disruptions như node drain/eviction. PDB không thay thế `maxUnavailable`/`maxSurge` của Deployment rolling update. Hãy cấu hình cả rollout strategy lẫn PDB theo mục tiêu availability và số replicas thực tế.

Ví dụ PDB:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: otel-gateway
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: otel-gateway
```

Với ba replicas, `minAvailable: 2` cho phép tối đa một pod bị voluntary disruption tại một thời điểm. Giá trị phải phù hợp với capacity còn lại; nếu hai replicas không đủ xử lý tải, PDB chỉ giữ số pod chứ không bảo đảm throughput.

## 10. Rolling upgrade cho DaemonSet và sidecar

### 10.1. DaemonSet agent

Collector DaemonSet thường có một pod trên mỗi node. Khi nâng cấp:

- Chọn `RollingUpdate` và giới hạn số node/pod được cập nhật đồng thời.
- Kiểm tra workload trên node có thể retry OTLP trong khoảng agent restart không.
- Giữ filelog source files và checkpoint storage theo đúng node/volume lifecycle.
- Theo dõi số node còn agent sẵn sàng và receiver/exporter errors trong rollout.
- Không nâng cấp tất cả node cùng lúc nếu agent là đường telemetry duy nhất.

DaemonSet rolling update có thể dùng `maxUnavailable` hoặc `maxSurge` tùy phiên bản Kubernetes và chiến lược được hỗ trợ. Chọn thông số phù hợp với khả năng cluster và yêu cầu mỗi node luôn có agent.

### 10.2. Sidecar Collector

Sidecar thường được nâng cấp cùng pod ứng dụng. Việc thay đổi sidecar image có thể tạo rollout cho toàn bộ application pods, vì vậy cần tính cả tác động lên ứng dụng và telemetry pipeline.

- Dùng readiness của pod để tránh nhận traffic ứng dụng khi các container cần thiết chưa sẵn sàng.
- Cấu hình shutdown order/lifecycle phù hợp với nền tảng và cách app export telemetry.
- Xác nhận app không tiếp tục export đến sidecar đã dừng.
- Cân nhắc persistent queue hoặc agent/gateway ngoài pod nếu cần bảo toàn dữ liệu qua việc pod bị thay thế.

Không giả định Kubernetes luôn dừng sidecar theo thứ tự mà ứng dụng mong muốn trong mọi cấu hình. Kiểm tra hành vi thực tế với phiên bản cluster và cơ chế sidecar lifecycle đang sử dụng.

## 11. Nâng cấp phiên bản và tương thích cấu hình

Trước khi đổi Collector image:

1. Pin version cụ thể hoặc image digest; tránh dùng `latest` trong production.
2. Đọc release notes và migration notes giữa phiên bản hiện tại và phiên bản đích.
3. Kiểm tra component receivers/processors/exporters/connectors/extensions có còn được hỗ trợ không.
4. Kiểm tra config fields bị đổi, deprecated hoặc bị xóa.
5. Validate file cấu hình bằng binary của phiên bản mới.
6. Chạy staging với payload traces/metrics/logs đại diện.
7. Kiểm tra persistent queue/checkpoint compatibility trước khi dùng lại storage state.
8. Chuẩn bị cấu hình và image cũ để rollback.

Một file YAML validate được với Collector cũ chưa chắc hợp lệ với Collector mới. Ngược lại, version mới có thể chấp nhận cấu hình nhưng thay đổi hành vi component hoặc default. Cần đọc release notes và kiểm tra dữ liệu thực tế.

### 11.1. Không để hai phiên bản cùng ghi một state directory

Nếu dùng `file_storage`, mỗi Collector replica cần storage riêng hoặc mô hình chia sẻ được component hỗ trợ rõ ràng. Không mount cùng một state directory cho hai process cùng ghi nếu storage implementation không hỗ trợ multi-writer. Khi nâng cấp, không để pod cũ và pod mới cùng mở một queue/checkpoint directory.

Trước khi reuse persistent queue sau upgrade hoặc rollback, kiểm tra định dạng storage và khả năng tương thích phiên bản. Nếu chưa chắc, giữ bản sao volume/state theo quy trình backup đã kiểm thử; không xóa state cũ ngay khi rollout hoàn tất.

## 12. Canary upgrade và xác minh trước khi rollout toàn bộ

Với gateway, có thể triển khai một canary instance chạy phiên bản mới, gửi một phần traffic thử nghiệm đến đó và so sánh với phiên bản hiện tại.

Canary nên kiểm tra:

- Collector khởi động với cấu hình mới và component đầy đủ.
- OTLP receiver nhận đủ traces, metrics và logs.
- Exporter gửi thành công đến backend.
- CPU/RAM/disk và queue utilization nằm trong giới hạn.
- Resource attributes, semantic conventions và sampling behavior không đổi ngoài dự kiến.
- Tail sampling nhận đủ spans theo trace-aware routing.
- Không xuất hiện duplicate telemetry do gửi cùng một nguồn đến hai phiên bản.

Khi canary đạt tiêu chí, tăng dần tỷ lệ traffic hoặc tiếp tục rollout theo từng nhóm. Nếu có lỗi, dừng rollout và chuyển traffic về phiên bản ổn định.

## 13. Rollback

Rollback cần khôi phục cả binary và cấu hình tương thích. Không chỉ đổi image tag nếu config đã dùng fields mới mà phiên bản cũ không hiểu.

Quy trình rollback:

1. Dừng rollout tiếp theo.
2. Loại các canary lỗi khỏi traffic.
3. Chọn image và config version cuối cùng đã xác minh.
4. Khôi phục endpoint/routing nếu traffic đã chuyển.
5. Kiểm tra queue và storage state trước khi khởi động lại phiên bản cũ.
6. Xác nhận exporter/receiver hoạt động và backlog được xử lý.
7. Kiểm tra dropped/refused telemetry và duplicate sau rollback.
8. Giữ log, metrics và cấu hình lỗi để phân tích nguyên nhân.

Nếu phiên bản mới đã ghi persistent queue theo format không tương thích ngược, rollback trực tiếp trên cùng state directory có thể không an toàn. Cần kiểm tra compatibility trước, hoặc dùng snapshot/backup và quy trình chuyển state đã thử nghiệm.

## 14. Dừng toàn bộ Collector có kiểm soát

Khi cần dừng cả hệ thống Collector, thứ tự phụ thuộc topology:

1. Chuyển ứng dụng sang endpoint thay thế hoặc chấp nhận cửa sổ ngừng nhận telemetry có kiểm soát.
2. Dừng gửi traffic mới đến gateway/agent sắp tắt.
3. Chờ in-flight requests và exporter queues được drain trong thời gian cho phép.
4. Xác nhận persistent queue còn nguyên nếu backend chưa nhận hết dữ liệu.
5. Gửi SIGTERM hoặc dùng lệnh stop của process manager.
6. Chờ process thoát trước deadline; không gửi SIGKILL trừ khi cần kết thúc process bị treo hoặc đã hết grace period.
7. Kiểm tra backend, queue state, filelog checkpoint và log shutdown.
8. Dừng ứng dụng phát telemetry sau khi Collector không còn là đích nhận.

Nếu dừng Collector trước khi chuyển endpoint của ứng dụng, Java SDK/agent có thể tiếp tục retry hoặc buffer trong giới hạn cấu hình. Khi buffer đầy hoặc retry hết hạn, telemetry có thể bị mất. Hãy kiểm thử behavior của exporter ứng dụng, không dựa vào giả định rằng client sẽ giữ dữ liệu vô hạn.

## 15. Cấu hình thời gian dừng trong các môi trường

### 15.1. Docker Compose

Compose cho phép đặt `stop_grace_period` để chỉ định thời gian chờ container dừng sau khi gửi tín hiệu stop:

```yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:0.x.y
    stop_grace_period: 90s
```

Giá trị là ví dụ. Nếu Collector không thoát trong khoảng grace period, runtime có thể buộc dừng container. Hãy đặt thời gian dựa trên queue, throughput và hành vi shutdown đã kiểm thử.

### 15.2. Kubernetes

`terminationGracePeriodSeconds` xác định thời gian Kubernetes chờ pod kết thúc sau khi bắt đầu termination. Hook `preStop`, nếu có, cũng tiêu thụ thời gian trong grace period. Không đặt một khoảng `sleep` dài tùy tiện mà không tính vào tổng thời gian dành cho Collector shutdown.

Ví dụ:

```yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: otel-collector
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

Đoạn `preStop` chỉ minh họa khoảng chờ để routing/load balancer cập nhật trong một số topology. Không phải Collector-specific drain command. Nếu image không có shell hoặc môi trường không cần chờ này, bỏ hook. Thời gian còn lại sau hook phải đủ cho process nhận SIGTERM và hoàn tất shutdown.

### 15.3. systemd hoặc process manager

Với Collector chạy trực tiếp trên VM/bare metal, dùng service manager để gửi tín hiệu dừng và đặt timeout phù hợp. Đảm bảo Collector chạy foreground dưới service manager, log shutdown được lưu và service không bị restart tự động ngoài ý muốn trong quá trình bảo trì.

## 16. Kiểm tra sau restart hoặc upgrade

Sau mỗi instance hoặc đợt rollout, kiểm tra theo các nhóm sau:

| Nhóm | Bằng chứng cần xác minh |
|---|---|
| Process | Pod/process mới chạy đúng image/version và không restart loop |
| Receiver | OTLP requests, Prometheus scrape hoặc filelog ingestion hoạt động |
| Processor | Không tăng bất thường refused/dropped/error counts |
| Exporter | Send success, retry failures và queue utilization ổn định |
| Storage | Persistent queue/checkpoint mount đúng, quyền ghi và dung lượng đủ |
| Resource | CPU, RAM, disk I/O nằm trong budget |
| Traces | Trace liên dịch vụ không bị đứt hoặc thiếu spans ngoài dự kiến |
| Metrics | Không có gap kéo dài hoặc duplicate series ngoài dự kiến |
| Logs | Không có khoảng mất log hoặc replay trùng ngoài chính sách |
| Availability | Số replicas ready và service endpoints đúng |

Không chỉ dựa vào readiness hoặc health endpoint. Một Collector có thể healthy nhưng exporter queue đang tăng hoặc backend từ chối dữ liệu.

## 17. Runbook restart một Collector gateway

Một quy trình thao tác tham khảo:

1. Ghi nhận version, config revision, queue size, export failures và throughput.
2. Validate config bằng đúng Collector binary/version sắp chạy.
3. Xác nhận backend và các gateway peers đang khỏe.
4. Drain gateway khỏi load balancer/Service endpoint.
5. Chờ receiver traffic giảm và in-flight requests hoàn tất.
6. Chờ exporter queue giảm; nếu không thể drain, xác nhận persistent queue đã hoạt động.
7. Gửi SIGTERM hoặc để Kubernetes kết thúc pod theo grace period.
8. Chờ pod/process thoát và kiểm tra log shutdown.
9. Khởi động lại instance với config/version dự kiến.
10. Chờ readiness và xác nhận OTLP receiver/exporter hoạt động.
11. Kiểm tra queue drain, telemetry backend và internal metrics.
12. Chỉ sau khi instance ổn định mới tiếp tục với replica kế tiếp.

Với gateway duy nhất, cần endpoint dự phòng hoặc kế hoạch cửa sổ bảo trì. Với tail sampling, thêm bước bảo đảm trace routing và xử lý state đang chờ trước khi dừng.

## 18. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Telemetry mất sau restart | Queue chỉ nằm trong RAM hoặc process bị SIGKILL | Dùng persistent queue phù hợp và tăng grace period sau khi đo |
| Queue còn backlog sau khi pod mới chạy | Backend chậm, retry lỗi hoặc queue state không được mount lại | Kiểm tra storage, endpoint và exporter logs |
| Filelog đọc lại nhiều dòng cũ | Checkpoint không persistent hoặc `start_at: beginning` | Giữ checkpoint storage và kiểm tra rotation |
| Filelog bỏ sót đoạn log | Source file bị rotate/xóa khi Collector dừng | Tăng retention và drain/khôi phục trước khi xóa file |
| Tail-sampled traces thiếu spans | State in-memory mất hoặc trace bị route sang instance khác | Drain có kiểm soát, giữ trace affinity và kiểm tra decision wait |
| Rolling upgrade gây gián đoạn | `maxUnavailable` quá lớn hoặc readiness không đúng | Điều chỉnh rollout strategy và probes |
| Pod bị SIGKILL | Shutdown vượt `terminationGracePeriodSeconds` | Đo thời gian drain, tăng grace period hợp lý hoặc giảm backlog |
| Rollback không khởi động | Config/image cũ không tương thích state/config mới | Khôi phục cặp image-config đã kiểm chứng và kiểm tra storage format |
| Duplicate telemetry sau rollout | Cùng nguồn gửi đồng thời đến hai pipeline/Collector | Kiểm tra routing, endpoint và ownership của từng stream |
| Collector healthy nhưng backend thiếu dữ liệu | Health check không theo dõi exporter delivery | Theo dõi queue, send failures và backend ingest |

## 19. Quy trình nâng cấp Collector an toàn

1. Chốt version đích và pin image digest.
2. Đọc release notes, migration notes và component compatibility.
3. Validate config bằng binary mới.
4. Backup config và state quan trọng theo chính sách storage.
5. Kiểm tra persistent queue/checkpoint compatibility và quyền volume.
6. Canary một instance với traffic có kiểm soát.
7. Xác minh receiver, processors, exporters, Resource, sampling và backend data.
8. Drain và nâng cấp từng instance theo rollout strategy.
9. Giữ đủ thời gian termination grace để shutdown.
10. Theo dõi queue, dropped/refused data, resource usage và trace completeness.
11. Dừng rollout nếu tiêu chí canary/health không đạt.
12. Rollback bằng cặp image-config tương thích nếu phát sinh lỗi.
13. Sau rollout, xác nhận mọi replicas cùng version/config mong muốn và backlog đã ổn định.

## 20. Những điểm cần ghi nhớ

- Drain traffic trước khi dừng gateway hoặc instance đang nhận telemetry.
- SIGTERM cho Collector cơ hội thực hiện lifecycle shutdown; SIGKILL có thể làm mất dữ liệu trong bộ nhớ.
- Graceful shutdown không bảo đảm mọi batch đã đến backend; kiểm tra exporter và storage semantics theo version.
- Persistent sending queue giữ batch đã ghi bền vững; batch buffer trong RAM và tail-sampling state không tự được bảo toàn.
- Filelog checkpoint lưu offset đọc file, khác exporter queue và source log retention.
- Kubernetes `terminationGracePeriodSeconds` phải đủ cho drain/shutdown; `preStop` tiêu thụ thời gian trong grace period.
- Readiness giúp điều khiển traffic; liveness không nên biến backend outage thành restart loop.
- PDB bảo vệ voluntary disruptions; Deployment/DaemonSet rollout strategy điều khiển rolling update.
- Nâng cấp lần lượt, pin version, validate config bằng binary mới và kiểm tra state compatibility.
- Canary, trace-aware routing và rollback plan đặc biệt quan trọng khi dùng tail sampling hoặc persistent queue.
- Xác minh receiver, processor, exporter, queue, storage và dữ liệu backend sau mỗi đợt restart/upgrade.
