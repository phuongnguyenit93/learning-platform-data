# Phát hiện cạn hạn ngạch và giới hạn tài nguyên đám mây

Một workload có thể vẫn hoạt động bình thường khi mức sử dụng CPU, memory và disk còn thấp, nhưng đột ngột không tạo được tài nguyên mới vì đã chạm hạn ngạch của cloud account, project, region hoặc một dịch vụ cụ thể. Ví dụ, autoscaler muốn tạo thêm VM nhưng hết quota vCPU; Kubernetes cần cấp thêm load balancer nhưng tài khoản đã đạt giới hạn; ứng dụng nhận HTTP 429 vì vượt request quota; hoặc subnet không còn IP để cấp cho pod. Nếu chỉ theo dõi tài nguyên đang dùng, đội vận hành có thể không thấy trước điểm nghẽn này.

Trong `DEVOPS_ALERTING_STRATEGY`, phát hiện cạn hạn ngạch cần kết hợp mức sử dụng hiện tại, giới hạn được cấp, tốc độ tăng, thời gian cần để xin tăng quota và tác động tới dịch vụ. Bài học này trình bày cách lập danh mục quota, thu thập usage/limit, dự báo thời điểm cạn, thiết kế cảnh báo có thời gian hành động và chuẩn bị runbook khi giới hạn cloud hoặc nền tảng sắp bị chạm.

## 1. Phân biệt quota, capacity, rate limit và budget

Các khái niệm này liên quan nhưng không giống nhau. Nếu dùng một metric chung cho tất cả, cảnh báo có thể chỉ ra sai nguyên nhân và dẫn tới hành động không phù hợp.

| Khái niệm | Ý nghĩa | Ví dụ | Dấu hiệu cần theo dõi |
| --- | --- | --- | --- |
| Quota/service limit | Giới hạn tài nguyên hoặc số lượng cloud provider cấp cho account, project, region hay service | vCPU quota, số load balancer, số public IP, số disk | Usage so với quota, phần còn lại, thời gian xét duyệt tăng quota |
| Capacity | Khả năng thực tế của một cụm hoặc thành phần đang chạy | CPU node, memory, disk IOPS, connection pool, pod capacity | Headroom, saturation, queue, latency và khả năng scale |
| Rate limit | Giới hạn tốc độ request hoặc thao tác trong một cửa sổ thời gian | 1.000 API calls/phút, 100 write requests/giây | Request rate, 429/throttling, burst và quota reset |
| Budget | Mức chi phí hoặc ngân sách tài chính được phép | Ngân sách cloud theo tháng | Spend, forecast cost, burn rate tài chính |

Quota cạn có thể ngăn hệ thống tăng capacity; capacity cạn có thể xảy ra dù quota còn dư; rate limit có thể bị vượt trong vài giây dù quota tổng theo tháng còn nhiều; budget vượt không nhất thiết làm provider từ chối cấp tài nguyên. Cần giữ các loại tín hiệu riêng và liên kết chúng trong dashboard/runbook.

## 2. Lập danh mục quota theo đúng phạm vi

Quota thường được áp dụng ở nhiều cấp và mỗi dịch vụ có cách tính riêng. Trước khi tạo cảnh báo, hãy ghi lại quota nào giới hạn hành động nào và thuộc phạm vi nào.

| Nhóm quota | Ví dụ | Phạm vi thường gặp | Tác động khi cạn |
| --- | --- | --- | --- |
| Compute | vCPU theo họ máy, số VM, GPU, instance group | Account/project và region | Không tạo được instance hoặc không scale được workload |
| Network | Public IP, NAT gateway, IP address trong subnet, load balancer, forwarding rule | Region, VPC, subnet hoặc account | Không cấp được endpoint, pod hoặc đường kết nối mới |
| Storage | Số volume, tổng dung lượng, snapshot, throughput/IOPS | Account, region hoặc storage service | Không tạo/mở rộng volume hoặc giảm hiệu năng I/O |
| Managed services | Database instance, read replica, cluster, node, queue, topic | Account/project, region, service tier | Không mở rộng hoặc tạo được tài nguyên managed service |
| API/service request | Request quota, operation quota, concurrent operation | API, project, user, account hoặc cửa sổ thời gian | HTTP 429, operation bị từ chối hoặc trì hoãn |
| Kubernetes/platform | Pod density, node pool max, PVC, IPAM, namespace resource quota | Cluster, node pool, namespace hoặc subnet | Pod pending, không schedule được hoặc không cấp được IP |
| Identity/security | Secret, certificate, key, policy hoặc token issuance limits | Tenant/account, region, service | Không tạo credential hoặc không xác thực được workload mới |

Mỗi mục trong danh mục nên có tối thiểu: tên quota, provider/service, account hoặc project, region, dimension hoặc resource family, đơn vị, giới hạn hiện tại, cách lấy usage, mức có thể điều chỉnh, owner, thời gian xét duyệt và liên kết tài liệu/quy trình yêu cầu tăng.

Không giả định quota có cùng giới hạn giữa các region hoặc account. Một quota có thể là global, regional, per-resource-family, per-project hoặc per-user. Nếu metric chỉ có label `service` mà bỏ mất dimension quota, số liệu tổng hợp có thể che việc một region cụ thể đã gần cạn.

## 3. Hiểu loại giới hạn và hành vi khi chạm ngưỡng

Trước khi cảnh báo, cần xác định giới hạn là:

- **Hard limit:** provider từ chối thao tác khi đạt giới hạn.
- **Soft/adjustable quota:** có thể yêu cầu tăng hoặc thay đổi theo chính sách, nhưng việc tăng có thể cần phê duyệt.
- **Fixed limit:** không thể tăng trực tiếp; cần thay đổi kiến trúc, tier, region hoặc cách sử dụng.
- **Burst limit:** cho phép vượt mức cơ bản trong thời gian ngắn hoặc tiêu thụ một lượng token tích lũy.
- **Sustained rate limit:** giới hạn tốc độ dài hạn trong cửa sổ thời gian.
- **Concurrent limit:** giới hạn số thao tác hoặc kết nối đồng thời.

Một quota request-per-minute và một quota tổng số VM cần cách đo khác nhau. Quota đếm tài nguyên có thể được so sánh bằng usage/limit tại một thời điểm. Rate limit cần đo request rate trong cửa sổ, burst và số lần bị throttling. Concurrent limit cần đo số thao tác đang hoạt động, thời gian giữ slot và hàng đợi.

Không dùng phần trăm usage cho mọi loại giới hạn. Với quota nhỏ, số còn lại tuyệt đối có thể quan trọng hơn phần trăm. Ví dụ còn 2 public IP trong quota 10 có thể là rủi ro cao nếu mỗi lần triển khai cần 3 IP; ngược lại 90% quota lưu trữ lớn có thể vẫn còn nhiều năm sử dụng.

## 4. Tính mức sử dụng, phần còn lại và headroom

Với quota dạng số lượng, các đại lượng cơ bản là:

\[
UsageRatio = \frac{Usage}{Limit}
\]

\[
Remaining = Limit - Usage
\]

\[
HeadroomRatio = \frac{Limit - Usage}{Limit}
\]

Ví dụ account có quota 200 vCPU cho một họ máy và đang dùng 150 vCPU:

- Usage ratio = 150/200 = 75%.
- Remaining = 50 vCPU.
- Headroom ratio = 25%.

Nếu một đợt scale cần thêm 60 vCPU, hệ thống có thể không thực hiện được dù dashboard hiện còn 25% headroom. Vì vậy, cảnh báo nên kết hợp tỷ lệ sử dụng, phần còn lại tuyệt đối, nhu cầu scale dự kiến và tốc độ tăng.

Với quota theo nhiều dimension, hãy tính theo từng khóa như `provider`, `account`, `project`, `service`, `quota`, `region` và `resource_family`. Chỉ tổng hợp các dimension khi giới hạn thực sự áp dụng chung. Không cộng quota của hai region độc lập rồi chia usage tổng cho limit tổng nếu provider kiểm soát từng region riêng.

Nếu `Limit` bằng 0, chưa được cấp hoặc không lấy được, tỷ lệ không hợp lệ. Hãy coi đó là trạng thái cấu hình/telemetry cần điều tra; không thay mẫu số bằng 1 để tạo ra một phần trăm có vẻ hợp lệ.

## 5. Thu thập usage và limit từ cloud provider

Nguồn dữ liệu có thể đến từ quota API, service quota API, cloud monitoring metrics, resource inventory hoặc exporter nội bộ. Tên API và metric khác nhau giữa provider, dịch vụ và phiên bản.

Một pipeline thu thập nên:

1. Liệt kê các quota quan trọng từ service catalog và cloud inventory.
2. Lấy limit được cấp và dimension tương ứng từ API hoặc nguồn quản trị chính thức.
3. Thu thập usage hiện tại từ metrics, API usage hoặc inventory có độ tin cậy phù hợp.
4. Chuẩn hóa đơn vị, tên quota, account/project và region.
5. Gắn timestamp nguồn và thời điểm scrape để biết dữ liệu mới hay cũ.
6. Đẩy metric vào hệ thống quan sát với label hữu hạn.
7. Giám sát chính pipeline thu thập quota, bao gồm API error, rate limit, stale data và missing dimension.

Ví dụ các hệ sinh thái thường có công cụ quản lý quota riêng như AWS Service Quotas/CloudWatch, Google Cloud Quotas/Cloud Monitoring và Azure Quotas/Azure Monitor. Không phải quota nào cũng có metric usage liên tục; một số chỉ lấy được qua API polling hoặc báo cáo định kỳ. Cần xác nhận độ trễ, độ chính xác, quota polling của API và giới hạn request của chính API quota.

Đừng gọi quota API quá thường xuyên. Polling quá dày có thể tự tiêu thụ request quota và làm mất dữ liệu do throttling. Với quota thay đổi chậm, chu kỳ vài phút hoặc lâu hơn có thể phù hợp; với rate limit có cửa sổ ngắn, cần metric request thực tế hoặc telemetry gần thời gian thực.

## 6. Chuẩn hóa metric để tạo cảnh báo

Một exporter nội bộ có thể đưa các nguồn khác nhau về schema thống nhất. Ví dụ:

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| `cloud_quota_usage` | Gauge | Lượng quota đang được sử dụng |
| `cloud_quota_limit` | Gauge | Giới hạn hiện được cấp |
| `cloud_quota_remaining` | Gauge | Lượng còn lại nếu nguồn cung cấp trực tiếp |
| `cloud_quota_last_success_timestamp_seconds` | Gauge | Thời điểm gần nhất thu thập quota thành công |
| `cloud_quota_collection_errors_total` | Counter | Số lỗi khi lấy usage/limit |
| `cloud_api_requests_total` | Counter | Số request API theo kết quả/status |
| `cloud_api_throttled_requests_total` | Counter | Số request bị throttling |
| `cloud_resource_capacity` | Gauge | Capacity hoặc giới hạn thực tế của resource pool |

Label hữu hạn có thể gồm `provider`, `account`, `project`, `service`, `quota`, `region`, `resource_family` và `environment` nếu có ý nghĩa. Không đưa resource ID, request ID, user ID, operation ID hoặc tên instance ngẫu nhiên vào label nếu chúng làm cardinality tăng mạnh. Chi tiết từng resource có thể được giữ trong inventory/log và liên kết từ dashboard.

Metric usage và limit phải có cùng đơn vị và cùng label scope để phép chia ghép đúng. Nếu limit là 200 vCPU nhưng usage được ghi bằng số instance, tỷ lệ không có ý nghĩa. Với quota theo nhiều họ máy, không gộp vCPU của các họ khác nhau nếu provider cấp quota riêng.

## 7. Cảnh báo theo ngưỡng và phần còn lại

Một cách đơn giản là cảnh báo khi usage ratio vượt các mức tăng dần. Ví dụ minh họa:

| Mức | Điều kiện gợi ý | Phản ứng |
| --- | --- | --- |
| Info | Vượt 60% và xu hướng tăng ổn định | Hiển thị dashboard, theo dõi forecast |
| Warning | Vượt 75% hoặc remaining thấp hơn nhu cầu scale dự kiến | Tạo ticket kiểm tra quota và kế hoạch tăng |
| High | Vượt 85–90%, thời gian cạn gần thời gian xử lý yêu cầu quota | Báo đội platform/service owner, bắt đầu yêu cầu tăng hoặc giảm tiêu thụ |
| Critical | Gần hard limit, thao tác cấp tài nguyên bị từ chối hoặc dịch vụ đã bị ảnh hưởng | Page theo tác động và thực hiện runbook giảm thiểu |

Các tỷ lệ này chỉ là điểm bắt đầu. Ngưỡng phù hợp phụ thuộc thời gian xét duyệt quota, tốc độ tăng, khả năng giảm tải và mức độ quan trọng. Một quota có thể tăng 20% trong vài ngày; quota khác cần nhiều tuần hoặc không thể tăng. Đặt ngưỡng dựa trên thời gian cần để hành động, không chỉ dựa trên một con số phần trăm chung.

Nên có cả cảnh báo theo phần trăm và số lượng còn lại. Ví dụ, `remaining < 10` có thể quan trọng với public IP, nhưng không phù hợp với quota storage tính bằng TiB. Mỗi loại quota cần một đơn vị và mức tối thiểu gắn với nhu cầu vận hành.

## 8. Dự báo thời điểm cạn quota

Cảnh báo ở mức 90% có thể quá muộn nếu yêu cầu tăng quota mất hai tuần. Hãy dự báo thời điểm usage chạm limit và so sánh với thời gian cần để xin tăng.

Nếu usage tăng gần tuyến tính trong một giai đoạn, có thể ước lượng:

\[
TimeToExhaustion = \frac{Limit - Usage}{GrowthRate}
\]

Trong đó `GrowthRate` có đơn vị quota trên đơn vị thời gian. Ví dụ usage tăng 4 vCPU mỗi ngày, hiện còn 40 vCPU thì thời gian cạn xấp xỉ 10 ngày nếu xu hướng giữ nguyên.

Một quy tắc lập kế hoạch nên bắt đầu yêu cầu tăng quota khi:

\[
TimeToExhaustion \le ApprovalLeadTime + SafetyBuffer
\]

Approval lead time gồm thời gian chuẩn bị, xét duyệt, provider xử lý, triển khai và xác minh quota mới. Safety buffer dành cho tăng trưởng bất ngờ, mùa cao điểm hoặc sự cố khiến workload cần scale nhanh.

Ví dụ quota vCPU đang dùng 75%, tăng trung bình 3 điểm phần trăm mỗi ngày và yêu cầu tăng quota cần 7 ngày. Nếu không thay đổi, usage có thể lên khoảng 96% trước khi quota mới được duyệt. Cần bắt đầu yêu cầu sớm hơn, ngay cả khi chưa chạm ngưỡng 85%.

Dự báo tuyến tính không phù hợp với mọi quota. Usage theo mùa, theo chiến dịch, batch hoặc burst có thể tăng không tuyến tính. Hãy dùng lịch deploy, kế hoạch capacity, lịch chiến dịch và baseline theo thời gian để bổ sung bối cảnh. Forecast chỉ là tín hiệu hỗ trợ quyết định, không phải cam kết rằng quota sẽ cạn đúng thời điểm dự đoán.

## 9. Ví dụ Prometheus rule cho quota usage cao

Giả sử exporter chuẩn hóa metric `cloud_quota_usage` và `cloud_quota_limit` với cùng labels. Rule minh họa:

```yaml
groups:
  - name: cloud-quota-alerts
    rules:
      - alert: CloudQuotaUsageHigh
        expr: |
          (
            100 *
            sum by (provider, account, project, service, quota, region) (
              cloud_quota_usage
            )
            /
            sum by (provider, account, project, service, quota, region) (
              cloud_quota_limit
            )
          ) > 85
        for: 15m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Quota cloud đã vượt 85%"
          description: "{{ $labels.quota }} tại {{ $labels.region }} đang có mức sử dụng cao. Kiểm tra headroom và thời gian xin tăng quota."
```

Metric và label trong ví dụ là schema nội bộ giả định. Nếu một quota có nhiều chuỗi theo `resource_family`, phải quyết định dimension đó có cần giữ trong `sum by` hay không. Không cộng các quota limit độc lập vào cùng một mẫu số.

Với quota nhỏ, thêm điều kiện remaining tuyệt đối. Ví dụ, một alert riêng cho quota IP có thể phát khi số IP còn lại dưới mức cần cho một lần triển khai. Không dùng chung ngưỡng `remaining < 10` cho mọi loại quota.

## 10. Cảnh báo dự báo cạn quota

Với gauge usage ổn định và có lịch sử đủ dài, PromQL `predict_linear()` có thể hỗ trợ dự báo xu hướng. Ví dụ:

```promql
predict_linear(cloud_quota_usage[6h], 4 * 3600)
  >= on (provider, account, project, service, quota, region)
cloud_quota_limit
```

Biểu thức dự báo usage sau 4 giờ từ xu hướng tuyến tính trong 6 giờ vừa qua và so sánh với limit cùng dimension. Cần có đủ sample, loại bỏ chuỗi stale và kiểm tra các đợt tăng/giảm đột biến. Không áp dụng forecast tuyến tính cho metric counter hoặc rate limit mà chưa chuyển sang đại lượng phù hợp.

Có thể dùng `deriv()` trên gauge để ước lượng tốc độ tăng, nhưng cần lọc trường hợp tốc độ bằng hoặc nhỏ hơn 0 và không chia cho giá trị không hợp lệ. Với dữ liệu quota được cập nhật mỗi 15 phút, cửa sổ dự báo cần dài hơn nhiều lần chu kỳ thu thập để tránh dự báo từ vài điểm dữ liệu.

Một cảnh báo forecast nên cho biết usage hiện tại, limit, tốc độ tăng, thời gian dự kiến chạm ngưỡng, thời gian xin tăng và độ mới của dữ liệu. Nếu không thể cung cấp các thông tin này, hãy route cảnh báo như tín hiệu cần điều tra thay vì khẳng định quota chắc chắn sẽ cạn.

## 11. Theo dõi rate limit và throttling

Quota theo tốc độ cần theo dõi request rate và phản hồi throttling. Ví dụ, nếu provider cho phép 1.000 API operations mỗi phút, usage ratio nên so sánh tốc độ request trong cửa sổ phù hợp với giới hạn tương ứng.

Các tín hiệu quan trọng:

- Request rate hiện tại và peak rate trong cửa sổ ngắn.
- Số HTTP 429 hoặc mã throttling riêng của provider.
- Retry count và retry delay từ client/SDK.
- Queue depth và tuổi request chờ xử lý.
- Burst capacity hoặc token bucket balance nếu provider cung cấp.
- Thời gian reset quota hoặc `Retry-After` nếu có.

Ví dụ truy vấn tỷ lệ request bị throttling:

```promql
sum by (provider, account, service, api) (
  rate(cloud_api_throttled_requests_total[5m])
)
/
clamp_min(
  sum by (provider, account, service, api) (
    rate(cloud_api_requests_total[5m])
  ),
  1e-9
)
```

Đây là tỷ lệ throttled trên tổng request theo cùng dimension. `clamp_min` ở đây chỉ bảo vệ phép chia rate trong truy vấn tỷ lệ lỗi khi traffic gần bằng không; không nên dùng nó để che trạng thái quota usage/limit không hợp lệ hoặc thay thế cảnh báo no-data. Nếu request rate bằng không, tỷ lệ này không cung cấp bằng chứng rằng quota đang khỏe; cần xem no-traffic và telemetry riêng.

Khi nhận 429, ứng dụng cần tôn trọng `Retry-After` nếu provider cung cấp, dùng exponential backoff và jitter, giới hạn retry budget và tránh retry storm. Cảnh báo throttling nên đi kèm thông tin API, account, region, client và mức độ ảnh hưởng tới request quan trọng.

## 12. Phát hiện quota telemetry bị thiếu hoặc cũ

Không có metric usage không đồng nghĩa usage bằng 0. Có thể quota API bị lỗi, exporter ngừng chạy, quyền đọc quota bị thu hồi, dimension mới chưa được thêm hoặc provider thay đổi schema.

Theo dõi:

- Timestamp lần lấy quota thành công gần nhất.
- Tuổi của metric usage và limit.
- Lỗi API, HTTP 429/5xx và thời gian retry.
- Số quota/dimension dự kiến so với số quota đang được scrape.
- Quyền IAM/service account đọc quota.
- Thay đổi tên quota, region hoặc resource family.

Ví dụ metric `cloud_quota_last_success_timestamp_seconds` có thể dùng để phát hiện dữ liệu cũ:

```promql
time() - cloud_quota_last_success_timestamp_seconds > 900
```

Ngưỡng 15 phút chỉ là ví dụ và cần phù hợp với chu kỳ polling. Cần có alert cho exporter/target missing và collection error. Nếu không có series timestamp ngay từ đầu, dùng kiểm tra target hoặc danh mục quota kỳ vọng để phát hiện mất metric; không thể dựa vào phép trừ trên một chuỗi chưa từng tồn tại.

Nên phân biệt ba trạng thái trong dashboard: quota usage thấp, quota usage không xác định vì dữ liệu stale/missing, và quota limit chưa được cấu hình/không đọc được. Chỉ trạng thái đầu tiên mới cho biết có thể còn headroom.

## 13. Liên kết quota với capacity và autoscaling

Quota và capacity thường tạo thành một chuỗi phụ thuộc. Ví dụ HPA muốn tăng pod, cluster autoscaler cần thêm node, cloud provider cần cấp VM, nhưng vCPU quota đã hết. HPA có thể hiển thị desired replicas cao trong khi pod vẫn pending.

Hãy quan sát cả chuỗi:

1. Workload demand: desired replicas, queue depth, request rate hoặc CPU/memory pressure.
2. Scheduler: pod pending, unschedulable reason và resource requests.
3. Node pool: current/max nodes, autoscaler events và node capacity.
4. Cloud quota: vCPU, instance family, IP, disk hoặc load balancer còn lại.
5. Service impact: latency, error rate, SLO burn và số request bị từ chối.

Một cảnh báo quota 80% có thể là warning nếu workload còn headroom; nhưng nếu node pool đã đạt max và pod pending do quota vCPU, mức độ có thể cao hơn vì khả năng scale đã bị chặn. Ngược lại, quota gần đầy nhưng workload đã giảm và không cần scale có thể chưa tạo tác động tức thời.

Không chỉ dựa vào CPU thấp để kết luận còn khả năng mở rộng. Scale-out cần quota cloud, IP subnet, node pool capacity, disk, load balancer và các dependency khác. Hãy kiểm tra bottleneck nhỏ nhất trong chuỗi cấp phát.

## 14. Dự báo headroom và chuẩn bị tăng quota

Yêu cầu tăng quota có thể cần nhiều ngày và không phải lúc nào cũng được duyệt. Đội platform nên phối hợp với service owner để dự báo:

- Tốc độ tăng workload bình thường và peak.
- Kế hoạch release, campaign, batch hoặc migration sắp tới.
- Số tài nguyên cần cho một lần scale/failover.
- Thời gian phê duyệt và provider xử lý.
- Headroom cần giữ cho sự cố, rolling deployment và capacity dự phòng.
- Region/account thay thế có đủ quota và capacity hay không.

Một kế hoạch quota nên có ngưỡng bắt đầu yêu cầu, người chịu trách nhiệm, bằng chứng usage/forecast, mức tăng đề xuất và phương án nếu yêu cầu bị từ chối. Không đợi tới khi thao tác tạo tài nguyên bị provider từ chối mới bắt đầu xin tăng.

Yêu cầu quota tăng không phải giải pháp duy nhất. Có thể tối ưu request/limit, giảm tài nguyên không dùng, dọn snapshot/volume/IP cũ, chuyển workload sang loại tài nguyên khác, phân bổ lại traffic hoặc điều chỉnh lịch batch. Mọi thay đổi cần đánh giá chi phí, hiệu năng và rủi ro.

## 15. Runbook khi quota gần cạn hoặc đã chạm giới hạn

Khi nhận cảnh báo, người trực nên đi theo thứ tự để tránh hành động làm tăng tác động:

1. Xác nhận quota name, provider, account/project, region, resource family, usage, limit và timestamp dữ liệu.
2. Xác định giới hạn là hard/soft, adjustable/fixed, burst/rate/concurrent hay quota tổng.
3. Kiểm tra lỗi tạo tài nguyên, HTTP 429, API error, pod pending, autoscaler event hoặc thao tác bị từ chối.
4. Đối chiếu nhu cầu workload và headroom thực tế; xác định resource nào cần cho dịch vụ cốt lõi.
5. Kiểm tra kế hoạch deploy, failover, batch và thay đổi gần đây có thể làm usage tăng.
6. Nếu có thể tăng quota, mở request với provider theo quy trình, cung cấp dimension và mức đề xuất.
7. Trong lúc chờ, giảm tiêu thụ không thiết yếu, dọn tài nguyên bỏ quên hoặc giới hạn tác vụ nền theo runbook đã phê duyệt.
8. Nếu cần chuyển traffic, xác minh region đích có đủ quota/capacity trước khi failover.
9. Theo dõi SLI/SLO và xác nhận việc giảm tải hoặc tăng quota đã khôi phục khả năng cấp phát.
10. Cập nhật incident, owner, thời gian dự kiến và rủi ro còn lại; sau sự cố điều chỉnh ngưỡng/forecast.

Không tự ý xóa tài nguyên production, giảm replica dưới mức an toàn hoặc chuyển traffic sang region chưa xác minh. Một thao tác giải phóng quota có thể làm mất dữ liệu hoặc khiến workload khác ngừng hoạt động. Dùng quyền và quy trình thay đổi đã được phê duyệt.

## 16. Ví dụ Prometheus rule cho forecast và throttling

Ví dụ dưới đây giả định exporter đã chuẩn hóa metric và các labels trong phép so sánh khớp nhau:

```yaml
groups:
  - name: cloud-quota-forecast
    rules:
      - alert: CloudQuotaLikelyToExhaustSoon
        expr: |
          predict_linear(cloud_quota_usage[6h], 24 * 3600)
          >= on (provider, account, project, service, quota, region)
          cloud_quota_limit
        for: 15m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Quota có thể cạn trong 24 giờ theo xu hướng hiện tại"
          description: "Kiểm tra growth rate, dữ liệu nguồn và thời gian yêu cầu tăng quota."

      - alert: CloudApiThrottlingHigh
        expr: |
          sum by (provider, account, service, api, region) (
            rate(cloud_api_throttled_requests_total[5m])
          ) > 1
        for: 5m
        labels:
          severity: high
          team: platform
        annotations:
          summary: "API cloud đang bị throttling liên tục"
          description: "Kiểm tra quota request, retry và ảnh hưởng tới thao tác cấp phát."
```

Rule forecast dự báo usage sau 24 giờ từ xu hướng 6 giờ. Nó có thể báo sớm khi xu hướng tăng ổn định, nhưng dễ sai khi usage theo batch hoặc có spike. Cần kết hợp với ngưỡng usage hiện tại, độ mới của dữ liệu và kế hoạch capacity. Rule throttling dùng tốc độ số request bị từ chối; ngưỡng `> 1` request/giây chỉ minh họa, cần hiệu chỉnh theo API và mức ảnh hưởng.

Trong thực tế, có thể thêm `for`, minimum sample, giới hạn theo production và route riêng theo quota critical. Tránh gộp tất cả API vào một alert nếu đội xử lý khác nhau hoặc một API có quota độc lập.

## 17. Các tình huống cần kiểm thử

Trước khi bật cảnh báo production, hãy kiểm tra cả dữ liệu quota và hành vi khi chạm giới hạn:

| Tình huống | Kết quả mong đợi | Cảnh báo/kiểm tra |
| --- | --- | --- |
| Usage tăng đều từ thấp tới ngưỡng warning | Alert phát trước thời điểm cần xin tăng quota | Usage ratio, forecast và lead time |
| Quota nhỏ còn ít đơn vị tuyệt đối | Alert theo remaining dù tỷ lệ chưa quá cao | Absolute headroom và nhu cầu một lần scale |
| Một region cạn quota, region khác còn dư | Alert chỉ ra đúng region bị giới hạn | Label scope không gộp mất region |
| Provider trả quota exceeded khi tạo VM | Tín hiệu hard-limit failure phát | API error và service impact |
| API trả 429 | Rate-limit alert và retry policy hoạt động | Throttling rate, Retry-After và queue |
| Quota API bị 403/credential hết hạn | Collection error và stale-data alert phát | Không diễn giải missing usage thành 0 |
| Quota API trả 429 do polling quá dày | Collector giảm tốc và backoff | Không làm pipeline quota tự gây throttling |
| Limit thay đổi sau khi provider duyệt tăng | Metric limit cập nhật và alert được đánh giá lại | Xác nhận timestamp/approval và headroom mới |
| Exporter ngừng chạy | Missing-target/collection alert phát | Pipeline telemetry độc lập |
| Scale-out trong failover | Destination quota/capacity được kiểm tra trước | Không chuyển tải sang vùng đã gần cạn |
| Usage tăng theo batch rồi giảm | Forecast không tạo page kéo dài sai | Baseline theo chu kỳ và độ bền của điều kiện |
| Capacity thấp dù quota còn dư | Capacity alert chỉ đúng bottleneck thực tế | CPU/memory/disk/connection/queue metrics |

Nên diễn tập bằng dữ liệu mô phỏng hoặc sandbox. Không cố tình tiêu thụ quota production, tạo hàng loạt tài nguyên hoặc gây throttling provider để thử cảnh báo.

## 18. Nguyên tắc cần ghi nhớ

- Phân biệt quota, capacity, rate limit và budget; mỗi loại cần metric và runbook riêng.
- Ghi rõ quota scope, đơn vị, dimension, owner, khả năng điều chỉnh và lead time.
- Theo dõi cả usage ratio, remaining tuyệt đối, tốc độ tăng và thời điểm dữ liệu được cập nhật.
- Không cộng quota của các account/region/dimension độc lập thành một giới hạn tổng giả.
- Dự báo cạn quota phải so với thời gian xin tăng và safety buffer, không chỉ một ngưỡng phần trăm.
- Giám sát quota collector/API để missing hoặc stale data không bị hiểu thành usage bằng không.
- Theo dõi 429/throttling, burst, concurrency, retry và `Retry-After` cho quota theo tốc độ.
- Liên kết quota cloud với autoscaling, node pool, IP, storage, load balancer và SLI/SLO của dịch vụ.
- Có runbook yêu cầu tăng quota, giảm tiêu thụ, dọn tài nguyên và xác minh capacity trước failover.
- Kiểm thử forecast, hard-limit, rate-limit, stale telemetry, regional exhaustion và phục hồi bằng sandbox hoặc dữ liệu mô phỏng.
