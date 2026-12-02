# Giám sát sức khỏe dịch vụ sau khi IaC báo thành công

Một lần chạy Infrastructure as Code (IaC) thành công cho biết công cụ đã hoàn tất các thao tác mà provider và nền tảng chấp nhận theo kế hoạch. Điều đó chưa chứng minh ứng dụng đã sẵn sàng phục vụ người dùng, các phụ thuộc hoạt động bình thường hoặc trải nghiệm thực tế đáp ứng yêu cầu. Máy ảo có thể đã được tạo nhưng tiến trình ứng dụng chưa khởi động; load balancer có thể tồn tại nhưng không có target khỏe mạnh; database có thể đang chạy nhưng ứng dụng không xác thực được; DNS có thể đã cập nhật nhưng client vẫn truy cập địa chỉ cũ.

Vì vậy, sau khi IaC báo thành công, nhóm cần kiểm tra sức khỏe dịch vụ ở nhiều lớp. Kiểm tra tài nguyên xác nhận hạ tầng được tạo; health check xác nhận thành phần có thể phản hồi; smoke test xác nhận luồng nghiệp vụ cơ bản; metrics, logs và traces cho biết dịch vụ tiếp tục vận hành như thế nào. Những bằng chứng này giúp pipeline quyết định khi nào có thể hoàn tất phát hành, khi nào cần cảnh báo và khi nào phải dừng rollout hoặc kích hoạt quy trình khắc phục.

## 1. Phân biệt IaC apply thành công với dịch vụ khỏe mạnh

Terraform hoặc công cụ IaC làm việc chủ yếu với trạng thái tài nguyên và API của nền tảng. Khi `apply` trả về thành công, công cụ đã hoàn tất các thao tác theo kế hoạch trong phạm vi mà provider quản lý. Nó không tự kiểm tra toàn bộ ứng dụng, dữ liệu, luồng mạng hay trải nghiệm người dùng.

Có thể phân biệt các mức xác nhận:

| Mức | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Provisioning | Tài nguyên đã được tạo hoặc cập nhật chưa? | Terraform apply, resource ID, API operation result |
| Infrastructure health | Thành phần hạ tầng có trạng thái hoạt động phù hợp không? | Instance state, load balancer target health, database status |
| Application health | Ứng dụng có khởi động và sẵn sàng nhận yêu cầu không? | Readiness endpoint, process health, connection check |
| Service health | Luồng dịch vụ có hoạt động từ góc nhìn client không? | Synthetic check, smoke test, API transaction |
| User impact | Người dùng có nhận được chất lượng dịch vụ theo mục tiêu không? | Availability, latency, error rate, SLO |

Mỗi mức cung cấp một loại bằng chứng khác nhau. Không nên dùng trạng thái `apply succeeded` làm đại diện cho availability hoặc chất lượng dịch vụ.

## 2. Xác định điều cần quan sát trước khi triển khai

Trước khi viết health check, cần xác định dịch vụ phải làm gì và điều gì cho thấy nó đang khỏe mạnh. Một endpoint trả HTTP 200 có thể chỉ chứng minh web process đang phản hồi; nó chưa chắc chứng minh dịch vụ có thể truy cập database, xử lý giao dịch hoặc gọi các phụ thuộc quan trọng.

Với mỗi dịch vụ, nên xác định:

- Các thành phần chính: compute, network, load balancer, database, cache, queue và external API.
- Luồng quan trọng từ client đến dịch vụ và các phụ thuộc.
- Những chức năng phải hoạt động để dịch vụ được xem là sẵn sàng.
- Các chỉ số phản ánh độ sẵn sàng, lỗi, độ trễ và mức sử dụng.
- Mục tiêu dịch vụ (SLO) và ngưỡng cảnh báo.
- Chủ sở hữu, kênh nhận cảnh báo và hướng dẫn xử lý.
- Các bước xác minh bắt buộc sau thay đổi IaC.

Không phải mọi phụ thuộc đều phải được đưa vào một health endpoint duy nhất. Cần xác định phụ thuộc nào ảnh hưởng trực tiếp đến khả năng phục vụ yêu cầu và phụ thuộc nào có thể suy giảm mà dịch vụ vẫn cung cấp một phần chức năng.

## 3. Các lớp health check

Health check là phép kiểm tra tự động để xác định một thành phần có đáp ứng điều kiện sức khỏe đã định nghĩa hay không. Có thể tổ chức theo nhiều lớp:

### Kiểm tra tiến trình

Xác nhận tiến trình hoặc container đã khởi động và còn hoạt động. Kiểm tra này hữu ích để phát hiện process crash hoặc startup failure, nhưng một process còn sống chưa chắc xử lý yêu cầu thành công.

### Kiểm tra readiness

Readiness xác định thành phần đã sẵn sàng nhận lưu lượng hay chưa. Một ứng dụng có thể chạy nhưng vẫn đang tải cấu hình, warm cache, khởi tạo connection pool hoặc chờ migration. Trong thời gian đó, nó chưa nên nhận traffic production.

### Kiểm tra liveness

Liveness xác định tiến trình có còn hoạt động theo cách cần thiết hay không. Trong nền tảng điều phối container, liveness failure có thể dẫn đến restart. Nếu kiểm tra quá nhiều phụ thuộc bên ngoài trong liveness probe, sự cố database có thể khiến mọi container đồng loạt restart, làm tình hình nghiêm trọng hơn.

### Kiểm tra startup

Startup check dành cho ứng dụng cần thời gian khởi động dài. Nó giúp tránh đánh dấu liveness failure quá sớm khi tiến trình vẫn đang khởi tạo bình thường.

### Kiểm tra từ góc nhìn bên ngoài

External health check hoặc synthetic monitoring gửi yêu cầu từ vị trí gần client để kiểm tra DNS, TLS, routing, load balancer và endpoint công khai. Đây là cách phát hiện những vấn đề mà kiểm tra nội bộ trong cùng subnet có thể không nhìn thấy.

## 4. Thiết kế endpoint health có ý nghĩa

Nhiều ứng dụng cung cấp endpoint như `/health/live` và `/health/ready`. Cần định nghĩa rõ hai endpoint trả lời câu hỏi nào.

- `/health/live`: tiến trình còn có khả năng tiếp tục chạy hay đã rơi vào trạng thái không thể tự phục hồi?
- `/health/ready`: ứng dụng đã hoàn tất khởi tạo và có thể nhận loại yêu cầu mà nó phục vụ chưa?

Readiness có thể kiểm tra các điều kiện thiết yếu như cấu hình đã tải, connection pool có thể sử dụng hoặc schema cần thiết đã sẵn sàng. Không nên đưa mọi hệ thống phụ trợ vào readiness nếu sự suy giảm của chúng không ngăn dịch vụ cung cấp chức năng chính.

Health endpoint nên phản hồi nhanh, có timeout ngắn và không tiết lộ thông tin nhạy cảm. Không trả về connection string, stack trace, hostname nội bộ, token hoặc chi tiết cấu hình. Nếu cần thông tin chẩn đoán sâu, hãy lưu trong log có kiểm soát truy cập.

Ví dụ phản hồi đơn giản:

```json
{
  "status": "ready",
  "checks": {
    "configuration": "ok",
    "database": "ok"
  }
}
```

Đây là cấu trúc minh họa. Endpoint công khai có thể chỉ trả trạng thái tổng quát, còn chi tiết kiểm tra nên giới hạn ở mạng nội bộ hoặc hệ thống quan sát được bảo vệ.

## 5. Cấu hình health check trong IaC

Health check của load balancer nên được mô tả bằng IaC để có thể review, tái tạo và kiểm soát cùng hạ tầng. Ví dụ Terraform cho AWS target group:

```hcl
resource "aws_lb_target_group" "application" {
  name        = "application-targets"
  port        = 8080
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = var.vpc_id

  health_check {
    enabled             = true
    path                = "/health/ready"
    protocol            = "HTTP"
    matcher             = "200-299"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }

  tags = var.common_tags
}
```

Đường dẫn và các giá trị cần phù hợp với ứng dụng, loại target và phiên bản provider. Health check cần dùng endpoint readiness thực sự, có timeout nhỏ hơn interval và không phụ thuộc vào một thao tác nghiệp vụ tốn kém.

Nếu health check quá nghiêm ngặt, target có thể bị loại khỏi load balancer dù ứng dụng vẫn phục vụ được phần lớn yêu cầu. Nếu quá lỏng, target lỗi vẫn được coi là healthy. Hãy kiểm tra chu kỳ, timeout, số lần thất bại liên tiếp, mã phản hồi và hành vi khi không có target nào khỏe mạnh.

## 6. Kubernetes probes và ý nghĩa vận hành

Với workload chạy trên Kubernetes, probes giúp nền tảng quyết định trạng thái container:

| Probe | Mục đích | Khi thất bại |
|---|---|---|
| Startup probe | Xác định ứng dụng đã khởi động xong chưa | Kubelet tiếp tục kiểm tra đến ngưỡng; sau đó container có thể bị restart |
| Readiness probe | Xác định Pod có nên nhận traffic không | Pod được đánh dấu not ready và thường bị loại khỏi endpoints phục vụ |
| Liveness probe | Xác định container có cần được khởi động lại không | Kubelet restart container sau ngưỡng thất bại |

Ví dụ cấu hình:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: application
spec:
  containers:
    - name: app
      image: example/application:1.0.0
      ports:
        - containerPort: 8080
      startupProbe:
        httpGet:
          path: /health/startup
          port: 8080
        periodSeconds: 5
        failureThreshold: 30
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
        failureThreshold: 3
      livenessProbe:
        httpGet:
          path: /health/live
          port: 8080
        periodSeconds: 10
        failureThreshold: 3
```

Startup probe giúp ứng dụng khởi động lâu không bị liveness probe restart quá sớm. Readiness và liveness cần kiểm tra mục đích khác nhau. Nếu cả hai cùng gọi một endpoint phụ thuộc database, database outage có thể làm mọi container bị restart liên tục thay vì chỉ ngừng nhận traffic.

## 7. Theo dõi metrics, logs và traces

Health check cho biết một điều kiện tại một thời điểm. Để hiểu dịch vụ theo thời gian, cần kết hợp ba dạng telemetry:

- **Metrics:** số liệu định lượng theo thời gian như request rate, error rate, latency, CPU, memory, queue depth và connection count.
- **Logs:** sự kiện có ngữ cảnh như startup, lỗi kết nối, timeout, retry, deployment version và lỗi nghiệp vụ.
- **Traces:** hành trình của một request qua nhiều service, giúp xác định thành phần gây chậm hoặc lỗi trong luồng phân tán.

Ba loại dữ liệu bổ sung cho nhau. Metrics phát hiện xu hướng và bất thường; logs giải thích sự kiện; traces cho thấy quan hệ giữa các bước trong một request.

Để liên kết telemetry với thay đổi IaC, nên đưa các thuộc tính như `service`, `environment`, `deployment_version`, `region` và `owner` vào metadata quan sát theo quy ước. Tránh dùng ID có cardinality rất cao như request ID làm nhãn metric, vì có thể làm tăng mạnh chi phí lưu trữ và truy vấn.

## 8. Chọn SLI và SLO phù hợp

Service Level Indicator (SLI) là chỉ số đo chất lượng dịch vụ; Service Level Objective (SLO) là mục tiêu đặt ra cho chỉ số đó trong một khoảng thời gian.

Ví dụ SLI:

- Availability: tỷ lệ yêu cầu hợp lệ nhận phản hồi thành công.
- Latency: tỷ lệ request hoàn tất dưới ngưỡng thời gian.
- Error rate: tỷ lệ yêu cầu thất bại.
- Freshness: độ trễ cập nhật dữ liệu.
- Durability hoặc correctness: tỷ lệ dữ liệu được lưu hoặc xử lý đúng, tùy loại dịch vụ.

Ví dụ mục tiêu: 99,9% request hợp lệ trong 30 ngày nhận phản hồi thành công; 95% request hoàn tất trong 300 ms. Các giá trị chỉ minh họa, cần xác định theo cam kết và nhu cầu người dùng.

Không nên dùng CPU dưới 80% làm đại diện duy nhất cho service health. CPU thấp không chứng minh dịch vụ có thể xử lý request; CPU cao có thể là bình thường trong một giai đoạn tải lớn nếu latency và error rate vẫn trong mục tiêu.

## 9. Cảnh báo dựa trên tác động dịch vụ

Cảnh báo nên giúp người trực vận hành xác định vấn đề cần hành động. Một hệ thống có thể tạo hàng nghìn cảnh báo tài nguyên nhưng không cảnh báo đúng lúc khi người dùng bị ảnh hưởng.

Ưu tiên cảnh báo theo:

- Tỷ lệ lỗi hoặc latency của request người dùng.
- Số lượng hoặc tỷ lệ target không khỏe mạnh.
- Khả năng truy cập endpoint từ bên ngoài.
- Queue backlog hoặc thời gian xử lý tăng bất thường.
- Database connection exhaustion hoặc replication lag.
- Mức tiêu thụ tài nguyên tiến gần giới hạn có thể ảnh hưởng dịch vụ.
- SLO burn rate hoặc error budget bị tiêu thụ nhanh.

Ví dụ Prometheus alert rule cho tỷ lệ lỗi HTTP 5xx:

```yaml
groups:
  - name: application-health
    rules:
      - alert: HighHttp5xxRate
        expr: |
          sum(rate(http_requests_total{status=~"5.."}[5m]))
          / clamp_min(sum(rate(http_requests_total[5m])), 1) > 0.05
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "Tỷ lệ HTTP 5xx tăng cao"
          description: "Tỷ lệ lỗi vượt 5% trong ít nhất 10 phút."
```

Metric name và label phải phù hợp với instrumentation thực tế. Với lưu lượng thấp, cần cân nhắc số lượng request tối thiểu hoặc kết hợp synthetic check để tránh tỷ lệ phần trăm gây cảnh báo nhiễu. Cảnh báo nên có owner, severity, runbook và đường chuyển cấp.

## 10. Kiểm tra sau khi IaC apply thành công

Pipeline có thể thêm một giai đoạn post-deployment verification sau `terraform apply`. Một quy trình cơ bản:

1. Xác nhận apply hoàn tất và ghi nhận commit, run ID, environment.
2. Lấy endpoint hoặc resource ID từ output không nhạy cảm hoặc service discovery.
3. Chờ điều kiện hạ tầng sẵn sàng với timeout có giới hạn.
4. Kiểm tra target health, readiness endpoint và kết nối thiết yếu.
5. Chạy smoke test cho các luồng nghiệp vụ chính.
6. Kiểm tra error rate, latency và log lỗi trong một cửa sổ quan sát.
7. So sánh kết quả với ngưỡng chấp nhận đã định nghĩa.
8. Chỉ đánh dấu deployment hoàn tất khi các gate bắt buộc đạt yêu cầu.
9. Nếu thất bại, dừng rollout tiếp theo, cảnh báo owner và chạy quy trình ứng phó.

Không nên dùng một khoảng `sleep` cố định làm bằng chứng dịch vụ đã khỏe. Hãy polling điều kiện có ý nghĩa, áp dụng deadline và ghi nhận lý do timeout. Một lần kiểm tra thành công ngay sau startup cũng chưa đủ để chứng minh dịch vụ ổn định dưới tải.

## 11. Smoke test và synthetic monitoring

Smoke test là tập kiểm tra ngắn để xác nhận các chức năng quan trọng hoạt động sau thay đổi. Ví dụ:

- Gọi endpoint đăng nhập bằng tài khoản kiểm thử.
- Tạo một bản ghi thử nghiệm và đọc lại.
- Gọi API đọc dữ liệu quan trọng.
- Gửi một message vào queue thử nghiệm và xác nhận consumer xử lý.
- Kiểm tra kết nối database bằng truy vấn nhẹ.

Smoke test nên dùng dữ liệu thử nghiệm, có khả năng dọn dẹp và không tạo giao dịch thật. Không chạy thao tác destructive hoặc gửi email/thanh toán thực trong bài kiểm tra.

Synthetic monitoring chạy các giao dịch kiểm tra định kỳ từ một hoặc nhiều vị trí độc lập. Nó có thể phát hiện DNS, TLS, routing hoặc lỗi chỉ xuất hiện từ một khu vực. Cần giới hạn tần suất, dùng credential thử nghiệm và bảo vệ endpoint để tránh synthetic traffic làm tăng tải hoặc tạo cảnh báo giả.

## 12. Quan sát phụ thuộc và dịch vụ dùng chung

Một dịch vụ có thể khỏe ở lớp ứng dụng nhưng vẫn suy giảm do phụ thuộc bên ngoài. Cần xác định dependency map:

- Database: kết nối, query latency, connection pool, replication lag.
- Cache: hit ratio, evictions, timeout và fallback.
- Queue: backlog, oldest message age, consumer lag và dead-letter count.
- DNS và network: resolution, packet loss, connection timeout.
- External API: availability, latency, rate limit và lỗi xác thực.
- Identity provider: token issuance, authentication latency và permission failures.

Không nên biến mọi dependency thành điều kiện readiness bắt buộc. Nếu dịch vụ có chế độ degraded mode, có thể tiếp tục phục vụ một phần chức năng khi một dependency không sẵn sàng. Health model cần phản ánh khả năng thực tế và mức ảnh hưởng đến người dùng.

## 13. Giám sát như mã (Monitoring as Code)

Dashboard, alert rule, probe và monitor nên được quản lý có phiên bản khi công cụ hỗ trợ. Việc mô tả chúng bằng mã giúp review thay đổi, tái tạo cấu hình và phát hiện khi giám sát bị thiếu sau khi tạo dịch vụ mới.

Ví dụ một module IaC có thể tạo:

- Health check cho load balancer.
- Log group, retention và quyền ghi log.
- Metric alarm hoặc alert integration.
- Dashboard cơ bản.
- Synthetic monitor hoặc endpoint check.
- Notification route và liên kết runbook.

Không nên để mã hạ tầng tạo resource nhưng quên tạo các cấu hình giám sát cần thiết. Có thể đặt policy hoặc module contract yêu cầu mỗi dịch vụ production có owner, dashboard, alert và runbook.

Monitoring resources cũng có vòng đời và chi phí. Cần đặt retention, sampling, metric cardinality và tần suất synthetic check phù hợp; nếu thu thập quá nhiều dữ liệu không có mục đích, chi phí observability có thể tăng đáng kể.

## 14. Quy trình rollout và rollback

Health gate nên được gắn với chiến lược rollout. Với thay đổi có rủi ro, có thể triển khai theo canary hoặc từng nhóm nhỏ, quan sát kết quả trước khi mở rộng.

Một chu trình có thể gồm:

1. Tạo hạ tầng hoặc thay đổi cấu hình bằng IaC.
2. Kiểm tra health của nhóm tài nguyên mới.
3. Chuyển một phần traffic đến phiên bản mới.
4. Theo dõi error rate, latency, saturation và business checks.
5. Nếu đạt ngưỡng, tăng dần traffic hoặc tiếp tục rollout.
6. Nếu vượt ngưỡng lỗi, dừng rollout và chuyển sang quy trình rollback/mitigation.
7. Xác minh lại dịch vụ sau khi khắc phục.

Rollback IaC không phải lúc nào cũng an toàn. Thay đổi database schema, dữ liệu, resource replacement hoặc secret rotation có thể không đảo ngược đơn giản. Cần xác định trước hành động khôi phục, backup, compatibility window và người phê duyệt. Đôi khi forward fix hoặc giảm traffic an toàn hơn là chạy ngược một plan cũ.

## 15. Tình huống thực tế

Một nhóm triển khai phiên bản mới của API bằng IaC. Terraform tạo target group, cập nhật listener và mở rộng số instance. Apply trả về thành công. Tuy nhiên, các instance mới chưa tải xong cấu hình và readiness endpoint trả HTTP 503.

Nếu pipeline chỉ dựa vào kết quả Terraform, deployment có thể được đánh dấu hoàn tất và traffic được chuyển đến target chưa sẵn sàng. Với health gate, load balancer tiếp tục loại target chưa khỏe mạnh; pipeline chờ trong thời hạn cho phép và kiểm tra readiness. Sau khi target đạt healthy, smoke test gọi API đăng nhập và truy vấn dữ liệu thử nghiệm. Metrics trong cửa sổ quan sát cho thấy error rate và latency vẫn nằm trong ngưỡng.

Nếu readiness không đạt deadline hoặc error rate tăng, pipeline dừng rollout, gửi cảnh báo đến owner và giữ lại bằng chứng run. Nhóm điều tra log startup, dependency và target health trước khi quyết định sửa cấu hình, triển khai lại hoặc rollback.

Tình huống này cho thấy IaC hoàn tất là một điều kiện cần để chuyển sang xác minh dịch vụ, còn health gate cung cấp bằng chứng bổ sung trước khi công bố deployment hoàn tất.

## 16. Những sai lầm thường gặp

- **Coi apply thành công là dịch vụ khỏe:** provisioning không xác nhận ứng dụng và luồng nghiệp vụ.
- **Dùng một endpoint cho mọi probe:** readiness, liveness và startup có mục đích khác nhau.
- **Đưa mọi dependency vào liveness:** sự cố phụ thuộc có thể gây restart hàng loạt.
- **Health endpoint tiết lộ nội bộ:** phản hồi chứa secret, stack trace hoặc chi tiết mạng.
- **Chỉ kiểm tra từ bên trong:** bỏ sót DNS, TLS, routing hoặc vấn đề theo vùng của client.
- **Chỉ nhìn CPU và memory:** không phản ánh trực tiếp error rate, latency hoặc trải nghiệm.
- **Cảnh báo không có owner/runbook:** người trực không biết ai xử lý hoặc bắt đầu từ đâu.
- **Dùng sleep cố định:** không xác nhận điều kiện thực tế và làm pipeline chậm không cần thiết.
- **Smoke test tạo dữ liệu thật:** có thể gây giao dịch, gửi thông báo hoặc làm bẩn dữ liệu.
- **Rollback không được chuẩn bị:** một số thay đổi stateful không thể đảo ngược an toàn.

## 17. Checklist sau mỗi lần triển khai IaC

- Apply hoàn tất và đúng commit, environment, account, state scope.
- Tài nguyên chính có trạng thái hoạt động phù hợp.
- Load balancer hoặc orchestrator báo target/pod healthy.
- Readiness endpoint đạt yêu cầu trong thời hạn quy định.
- Smoke test xác nhận các luồng nghiệp vụ quan trọng.
- Metrics về availability, error rate, latency và saturation nằm trong ngưỡng.
- Logs không có lỗi startup, authentication hoặc dependency bất thường.
- Traces không cho thấy bottleneck mới trên luồng quan trọng.
- Alert route, dashboard, owner và runbook sẵn sàng.
- Không có cảnh báo nghiêm trọng hoặc SLO burn bất thường trong cửa sổ quan sát.
- Nếu kiểm tra thất bại, rollout dừng và quy trình ứng phó được kích hoạt.

## 18. Những điểm cần ghi nhớ

- `terraform apply` thành công xác nhận thao tác IaC trong phạm vi provider, không chứng minh dịch vụ khỏe mạnh.
- Đánh giá sức khỏe theo nhiều lớp: provisioning, infrastructure, application, service và user impact.
- Phân biệt startup, readiness và liveness; không dùng liveness để kiểm tra mọi phụ thuộc.
- Health endpoint cần nhanh, an toàn và phản ánh điều kiện thực sự cần thiết.
- Kết hợp metrics, logs, traces, synthetic checks và smoke tests.
- Chọn SLI/SLO dựa trên trải nghiệm và mục tiêu dịch vụ, không chỉ dựa trên CPU hoặc trạng thái máy.
- Đặt health gate sau apply, polling theo điều kiện với timeout rõ ràng.
- Quản lý dashboard, alert, probes và notification bằng mã khi phù hợp.
- Rollback cần được thiết kế theo khả năng đảo ngược của thay đổi và trạng thái dữ liệu.
- Mọi cảnh báo cần owner, severity, runbook và quy trình phản ứng.

Giám sát sức khỏe sau IaC giúp xác nhận rằng hạ tầng được tạo ra thực sự hỗ trợ dịch vụ vận hành như mong đợi. Khi health check, smoke test, telemetry và SLO được liên kết với pipeline triển khai, nhóm có thể phát hiện vấn đề trước khi mở rộng rollout, giảm thời gian điều tra và đưa ra quyết định dựa trên bằng chứng thay vì chỉ dựa vào trạng thái apply.
