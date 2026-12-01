# Phân biệt lỗi cục bộ với lỗi toàn hệ thống

Khi một API bắt đầu trả lỗi, đội trực cần biết sự cố chỉ nằm ở một pod, một availability zone (AZ), một region hay đã ảnh hưởng toàn bộ hệ thống. Phạm vi này quyết định cách phản ứng: cô lập một nhóm instance, chuyển traffic sang region dự phòng, bảo vệ dữ liệu và quorum, hay điều phối một incident diện rộng. Nếu coi lỗi cục bộ là lỗi toàn hệ thống, đội vận hành có thể chuyển traffic không cần thiết và làm tăng tải lên các vùng còn khỏe. Nếu coi lỗi toàn hệ thống là lỗi cục bộ, người dùng ở nhiều khu vực tiếp tục chịu ảnh hưởng trong khi đội trực chỉ xử lý một phần triệu chứng.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo cần kết hợp tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng với góc nhìn đa vùng và các phụ thuộc dùng chung. Phân biệt local và system-wide không chỉ là đếm số region có alert. Cần xác định failure domain, đo tỷ lệ lỗi theo từng vùng và toàn cục, kiểm tra đường đi của request, dependency, routing, control plane và chất lượng telemetry; sau đó xác nhận phạm vi bằng các nguồn độc lập trước khi failover hoặc mở rộng incident.

## 1. Định nghĩa phạm vi lỗi và failure domain

Một failure domain là một ranh giới mà sự cố có thể ảnh hưởng tới một nhóm thành phần nhưng không nhất thiết lan sang nhóm khác. Trong kiến trúc đa vùng, các ranh giới thường gặp là:

| Cấp | Ví dụ | Phạm vi ảnh hưởng thường thấy |
|---|---|---|
| Process/container | Một tiến trình, pod hoặc worker | Một số request được xử lý bởi instance đó |
| Node | Một VM hoặc máy vật lý | Các workload đặt trên node |
| AZ/failure zone | Một vùng hạ tầng độc lập trong region | Một phần capacity hoặc replica trong region |
| Region | Một vùng địa lý/cloud region | Người dùng được định tuyến tới region đó và workload đặt tại đó |
| Global service | API gateway, DNS, identity, control plane hoặc service dùng chung | Nhiều region có thể cùng bị ảnh hưởng |
| External dependency | Nhà cung cấp thanh toán, CDN, identity provider hoặc upstream API | Các request phụ thuộc nhà cung cấp đó, có thể ở nhiều region |
| Client/network path | ISP, thiết bị, mạng doanh nghiệp hoặc tuyến kết nối | Một nhóm người dùng hoặc một đường truy cập cụ thể |

**Lỗi cục bộ (local failure)** là lỗi được giới hạn trong một failure domain hoặc một nhóm người dùng/đường truy cập có thể khoanh vùng, trong khi các vùng độc lập khác vẫn đáp ứng bình thường. Ví dụ, một AZ có packet loss hoặc một pool database replica trong một region bị cạn kết nối.

**Lỗi toàn hệ thống (system-wide failure)** là tình trạng làm suy giảm hoặc mất khả năng phục vụ trên nhiều failure domain độc lập, thường do một thành phần dùng chung, thay đổi toàn cục hoặc nhiều vùng cùng mất khả năng đáp ứng. “Toàn hệ thống” cần được định nghĩa theo service: có dịch vụ toàn cầu, dịch vụ chỉ hoạt động ở một quốc gia, hoặc một hành trình nghiệp vụ phụ thuộc nhiều service.

Không đồng nhất “nhiều alert” với “system-wide”. Một lỗi trong một AZ có thể tạo hàng trăm alert pod; một lỗi DNS toàn cầu có thể chỉ tạo vài alert nhưng ảnh hưởng tất cả người dùng.

## 2. Bắt đầu từ trải nghiệm người dùng và SLI

Trước khi nhìn CPU hoặc số lượng instance lỗi, hãy xác định người dùng đang gặp vấn đề ở đâu:

- Success rate của API hoặc giao dịch có giảm không?
- p95/p99 latency có tăng ở một khu vực hay nhiều khu vực?
- Request rate giảm vì nhu cầu thấp, routing lỗi hay người dùng không thể truy cập?
- Tỷ lệ timeout, connection error hoặc business failure có thay đổi theo region, client type hoặc route không?
- SLI/SLO nào đang bị vi phạm và error budget burn rate tăng ở phạm vi nào?
- Synthetic probe từ các điểm độc lập có xác nhận cùng triệu chứng không?

Phân đoạn tối thiểu theo `service`, `environment`, `region` và thường thêm `route` hoặc `dependency`. Nếu hệ thống có nhiều tenant tier hoặc client platform, hãy dùng các chiều này khi chúng giúp xác định blast radius và có cardinality được kiểm soát.

Ví dụ, API có error ratio toàn cục 2% nhưng riêng `region-a` là 18%, trong khi `region-b` và `region-c` dưới 0,2%. Đây là dấu hiệu nghiêng về sự cố cục bộ. Nếu cả ba region đều tăng lên 15% cùng lúc, cần kiểm tra thành phần dùng chung như DNS, identity, global gateway, shared database hoặc một release được triển khai đồng thời.

## 3. Xác định blast radius theo nhiều chiều

Blast radius là tập người dùng, request, service và tài nguyên thực sự chịu tác động. Hãy đo theo nhiều chiều thay vì chỉ đếm region:

- **Địa lý:** quốc gia, region, AZ, edge point hoặc CDN point of presence.
- **Hành trình:** đăng nhập, thanh toán, tìm kiếm, upload, API read/write hoặc background job.
- **Đối tượng:** tất cả người dùng, một tenant tier, một cohort, một phiên bản client hoặc một nhóm khách hàng.
- **Đường truy cập:** public ingress, private link, VPN, service-to-service hoặc mạng đối tác.
- **Dependency:** database, cache, message broker, identity provider, payment gateway hoặc DNS.
- **Thời gian:** thời điểm bắt đầu, thời điểm lan rộng, thời điểm failover và thời điểm phục hồi.

Một sự cố có thể là local theo địa lý nhưng global theo chức năng. Ví dụ, một identity provider dùng chung đặt ở một region có thể làm đăng nhập lỗi trên mọi region. Ngược lại, một ISP trong một quốc gia có thể khiến người dùng tại đó gặp lỗi dù service ở mọi region vẫn khỏe.

Nên hiển thị cả số tuyệt đối và tỷ lệ. 100 lỗi trên 200 request là 50%; 100 lỗi trên 1 triệu request là 0,01%. Tỷ lệ không có mẫu số cũng dễ gây hiểu nhầm: một region ít traffic có thể có error ratio cao nhưng ảnh hưởng ít người dùng; một region lớn có thể tạo ra số lượng giao dịch lỗi rất lớn dù tỷ lệ thấp hơn.

## 4. So sánh từng region với toàn cục

Một dashboard multi-region cần hiển thị đồng thời:

1. Error ratio theo từng region.
2. Request volume theo từng region để hiểu mẫu số và tải.
3. Latency percentile theo từng region.
4. Success rate hoặc business completion theo từng region.
5. Error ratio toàn cục được tính từ tổng số sự kiện tốt/xấu.
6. SLO burn rate theo từng region và theo service toàn cục.
7. Synthetic probe từ các vị trí độc lập.

Không lấy trung bình đơn giản các error ratio của từng region để tính error ratio toàn hệ thống. Tỷ lệ toàn cục đúng phải được tính từ tổng số request lỗi chia tổng số request đủ điều kiện:

\[
\text{Global error ratio} = \frac{\sum_r \text{failed requests}_r}{\sum_r \text{eligible requests}_r}
\]

Nếu region A có 100 lỗi trên 200 request (50%) và region B có 100 lỗi trên 100.000 request (0,1%), trung bình hai tỷ lệ là 25,05%, nhưng tỷ lệ gộp chỉ khoảng 0,2%. Trung bình không trọng số làm sai mức độ ảnh hưởng toàn cục.

Ngược lại, chỉ nhìn global ratio có thể che một region nhỏ bị gián đoạn hoàn toàn. Vì vậy phải giữ cả view theo vùng và view tổng hợp.

## 5. Ví dụ PromQL để so sánh phạm vi lỗi

Giả sử ứng dụng phát `http_requests_total` với label `region`, `service`, `environment` và `code`. Tỷ lệ HTTP 5xx theo region có thể tính như sau:

```promql
sum by (region) (
  rate(http_requests_total{
    service="checkout",
    environment="production",
    code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(http_requests_total{
      service="checkout",
      environment="production"
    }[5m])
  ),
  1e-9
)
```

Tỷ lệ toàn cục phải bỏ chiều `region` khỏi phép tổng hợp:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production",
    code=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_requests_total{
      service="checkout",
      environment="production"
    }[5m])
  ),
  1e-9
)
```

Các truy vấn là ví dụ; cần xác minh label và cách định nghĩa request đủ điều kiện. Nếu metric đếm cả health check hoặc request nội bộ, hãy loại trừ chúng theo quy ước SLI. Nếu status code được ghi bằng label khác, điều chỉnh matcher tương ứng.

Để xem request rate theo region:

```promql
sum by (region) (
  rate(http_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
```

Đừng diễn giải error ratio khi denominator bằng 0 như lỗi 0%. Region không có request có thể đang không có traffic, bị routing bỏ qua hoặc mất telemetry; cần kiểm tra target availability và synthetic probe độc lập.

## 6. Dấu hiệu nghiêng về lỗi cục bộ

Những dấu hiệu sau thường gợi ý một failure domain bị ảnh hưởng:

- Error ratio hoặc latency tăng rõ rệt chỉ ở một region/AZ/cluster.
- Các region còn lại vẫn có traffic, success rate và latency gần baseline.
- Một nhóm node/pod có restart, throttling, memory pressure hoặc network error khác biệt.
- Synthetic probe từ một vị trí thất bại, nhưng probe từ các vị trí khác thành công.
- Một route hoặc dependency connection pool riêng của region bị lỗi.
- Sự cố bắt đầu sau một thay đổi chỉ được rollout tại một vùng.
- Traffic chuyển sang vùng khác có thể phục vụ bình thường và capacity còn đủ.

Ví dụ: `region-a` có packet loss giữa application và database; `region-b` và `region-c` vẫn truy cập database bình thường. Nếu database là cluster dùng chung, phải kiểm tra liệu đường mạng từ các vùng khác có thật sự độc lập hay đang dùng một endpoint/route chung.

Một dấu hiệu đơn lẻ không đủ kết luận. Traffic ở region còn khỏe có thể đang thấp vì global load balancer đã rút traffic; do đó cần xem cả request count, routing decision và synthetic probe.

## 7. Dấu hiệu nghiêng về lỗi toàn hệ thống

Các dấu hiệu sau gợi ý lỗi lan rộng hoặc thành phần dùng chung:

- Nhiều region độc lập cùng có error ratio tăng và latency xấu đi trong cùng khoảng thời gian.
- Public synthetic probes từ nhiều địa điểm thất bại với cùng một triệu chứng.
- Một dependency dùng chung, DNS, identity, global gateway, certificate chain hoặc control plane có lỗi.
- Một thay đổi cấu hình/release được áp dụng đồng thời trên nhiều vùng và triệu chứng bắt đầu sau đó.
- Traffic từ nhiều region cùng bị timeout tới một endpoint hoặc provider chung.
- Failover sang region khác không cải thiện vì vùng dự phòng phụ thuộc cùng thành phần lỗi.
- Nhiều service khác nhau bị ảnh hưởng nhưng có chung một lớp nền tảng.

System-wide không nhất thiết có nghĩa mọi request ở mọi nơi đều thất bại. Có thể chỉ một hành trình quan trọng hoặc một dependency dùng chung bị gián đoạn. Hãy nêu rõ “ảnh hưởng toàn bộ luồng đăng nhập” hoặc “nhiều region không gọi được payment provider” thay vì dùng nhãn “toàn hệ thống” mơ hồ.

## 8. Kiểm tra dependency dùng chung và dependency theo vùng

Một trong những nguyên nhân gây nhầm lẫn là dependency có topology khác với service gọi nó. Hãy lập bản đồ:

| Dependency | Câu hỏi cần xác minh |
|---|---|
| Database | Mỗi region có database riêng, read replica hay cùng một primary? Failover có cần quorum/replication lag không? |
| Cache | Cache local theo vùng hay cluster dùng chung? Một cache outage có làm mọi request chuyển tải sang database không? |
| Message broker | Cluster và partition có phân tán theo region? Producer/consumer có endpoint global không? |
| Identity provider | Token issuance/validation có local cache hay phụ thuộc endpoint toàn cầu? |
| DNS | Resolver, authoritative nameserver và record có cùng một điểm phụ thuộc không? |
| CDN/global load balancer | Control plane lỗi có ảnh hưởng data plane đang phục vụ không? Health check có rút nhầm region khỏe không? |
| External API | Provider có endpoint/region riêng? Rate limit hoặc outage có áp dụng toàn account không? |
| Secrets/configuration | Secret store hoặc control plane phân phối cấu hình có phải điểm lỗi dùng chung? |

Vẽ cả data path và control path. Control plane không hoạt động không đồng nghĩa data plane ngừng ngay; một số dịch vụ vẫn phục vụ với cấu hình hiện có nhưng không thể thay đổi routing hoặc scale. Ngược lại, một control plane dùng chung có thể làm nhiều region cùng không thể cập nhật credential, certificate hoặc route.

## 9. Phân biệt lỗi data plane với control plane

**Data plane** xử lý traffic thực tế: nhận request, thực thi business logic, truy cập dependency và trả kết quả. **Control plane** quản lý cấu hình, scheduling, provisioning, routing policy hoặc điều phối tài nguyên.

Ví dụ:

- API gateway vẫn xử lý request theo cấu hình hiện tại nhưng control plane không thể cập nhật route. Đây là sự cố control plane; tác động tức thời có thể thấp nhưng khả năng thay đổi/failover bị hạn chế.
- Control plane của Kubernetes không truy cập được nhưng pod đang chạy vẫn phục vụ. Cần đánh giá khả năng duy trì, reschedule, rollout và autoscaling trước khi kết luận data plane đã hỏng.
- DNS control plane không cập nhật record mới, nhưng resolver cache vẫn trả record cũ. Tác động có thể xuất hiện dần khi cache hết TTL.
- Global load balancer data plane không chuyển traffic, dù control plane API vẫn truy cập được. Người dùng vẫn có thể bị ảnh hưởng.

Alert nên chỉ rõ lớp nào bị lỗi và chức năng nào bị ảnh hưởng. Đừng gắn mọi lỗi control plane thành SEV1 nếu workload hiện tại vẫn phục vụ; nhưng phải đánh giá khả năng sự cố kéo dài hoặc không thể phục hồi khi control plane vắng mặt.

## 10. Kiểm tra routing và phân phối traffic

Một region không có request có thể khỏe nhưng không được nhận traffic, hoặc có thể mất kết nối với global entry point. Cần kiểm tra:

- DNS resolution và TTL từ nhiều resolver/region.
- Global load balancer/CDN routing decision, health check result và backend pool membership.
- Traffic shift, failover event, weight và policy mới nhất.
- Ingress/gateway request count so với application request count.
- Client retries, connection reuse và cache có làm traffic phân bố khác dự kiến không.
- Có một cohort hoặc ISP bị định tuyến tới endpoint lỗi không.

So sánh số request ở edge, gateway và application. Nếu edge nhận traffic nhưng application không nhận, lỗi có thể nằm ở gateway/network hoặc routing. Nếu application không có traffic nhưng synthetic probe nội bộ vẫn thành công, cần xem global routing và client path.

Không chuyển traffic chỉ dựa trên một probe lỗi. Health check cần đủ ổn định, đại diện cho hành trình người dùng và tránh bị ảnh hưởng bởi một dependency không thiết yếu. Nếu health check quá nhạy, load balancer có thể rút một region đang phục vụ được, dồn tải lên các vùng còn lại và tạo outage diện rộng do failover storm.

## 11. Quorum, replication và rủi ro failover

Failover giữa các region không phải lúc nào cũng an toàn hoặc tức thời. Với database, broker hoặc hệ thống có quorum, cần biết:

- Bao nhiêu replica/voter cần thiết để tiếp tục ghi hoặc bầu leader?
- Replication lag hiện tại và dữ liệu chưa đồng bộ là bao nhiêu?
- Region dự phòng có đủ capacity để nhận traffic chuyển tới không?
- Việc chuyển primary có nguy cơ split-brain hoặc hai writer cùng hoạt động không?
- Client có retry request không idempotent, gây giao dịch trùng không?
- Failback về region cũ cần điều kiện nào và ai phê duyệt?

Một region bị cô lập mạng có thể không truy cập quorum nhưng vẫn còn process đang chạy. Không tự ý promote replica hoặc ép quorum nếu chưa hiểu nguy cơ mất dữ liệu/split-brain. Làm theo runbook và quyền phê duyệt cho thao tác dữ liệu.

Khi lỗi chỉ cục bộ, có thể cô lập AZ hoặc rút traffic có kiểm soát. Khi lỗi toàn hệ thống do dependency dùng chung, failover sang region khác có thể không giúp gì và còn làm tăng tải lên dependency. Chỉ chuyển vùng sau khi xác nhận vùng đích độc lập đủ mức, khỏe và có headroom.

## 12. Dữ liệu telemetry có thể tạo ra kết luận sai

Một region không có metrics không nhất thiết không có lỗi; có thể scraper, remote write, network hoặc collector của chính region đó đang hỏng. Một dashboard toàn cục có thể chỉ hiển thị những vùng còn gửi telemetry, làm sự cố trông nhỏ hơn thực tế.

Kiểm tra các nguồn độc lập:

- Metrics của application và gateway.
- Blackbox/synthetic probe chạy từ ngoài region được giám sát.
- Logs/traces được lưu ở hệ thống độc lập hoặc remote collector.
- Cloud/provider status và routing event.
- DNS query từ resolver khác nhau.
- Client-side telemetry hoặc business transaction result nếu có.
- Scrape health, target count, remote-write lag và ingestion delay.

Hãy tạo alert riêng cho telemetry gap: expected target không xuất hiện, scrape fail, metric stale hoặc số lượng series giảm bất thường. Khi mất telemetry, trạng thái đúng có thể là `unknown`; không tự động diễn giải là `healthy` hoặc `0 errors`.

## 13. Ma trận quyết định local hay system-wide

Ma trận sau giúp chuẩn hóa cách phân loại trong incident:

| Bằng chứng | Phân loại tạm thời | Hành động ban đầu |
|---|---|---|
| Một pod lỗi, replica khác khỏe, SLI service không đổi | Component-local | Cô lập/restart theo runbook, kiểm tra node và rollout |
| Một AZ có lỗi, AZ khác trong cùng region khỏe | AZ-local | Xác minh capacity còn lại, giảm/rút traffic AZ có kiểm soát |
| Một region có SLI vi phạm, các region khác ổn định | Region-local | Page owner vùng, kiểm tra dependency và failover readiness |
| Nhiều region cùng lỗi một API/dependency | Cross-region/shared dependency | Mở incident đa vùng, gọi owner dependency và điều phối chung |
| Nhiều service/region lỗi sau thay đổi global config | Potential system-wide change | Dừng rollout/rollback theo quyền, xác minh phạm vi và điều phối incident |
| Metrics của một region biến mất, probe ngoài vẫn thành công | Observability-local | Xử lý telemetry pipeline; giữ trạng thái service là chưa xác định cho tới khi có bằng chứng |
| Probe ngoài nhiều vùng thất bại nhưng app metrics nội bộ bình thường | Edge/network/routing candidate | Kiểm tra DNS, CDN, global LB và client path |
| Một provider chung lỗi từ mọi region | Shared external dependency | Kích hoạt dependency runbook, circuit breaker/fallback nếu đã thiết kế |

Phân loại ban đầu có thể thay đổi khi có bằng chứng mới. Ghi `suspected_local`, `suspected_global` hoặc `scope_unknown` trong giai đoạn đầu; chỉ xác nhận sau khi đối chiếu các vùng và dependency liên quan.

## 14. Thiết kế alert theo region và toàn cục

Nên có các lớp cảnh báo bổ sung nhau:

1. **Regional symptom alert:** SLI của một region vượt ngưỡng; route tới đội sở hữu region/service.
2. **Global symptom alert:** SLI tổng hợp toàn hệ thống vi phạm; route tới service on-call hoặc incident commander.
3. **Dependency alert:** dependency dùng chung hoặc theo vùng có lỗi; route tới owner dependency.
4. **Telemetry/coverage alert:** không thu thập được dữ liệu ở một region hoặc probe mất kết nối; route tới monitoring/platform owner.
5. **Routing/failover alert:** traffic shift, health check hoặc backend membership thay đổi bất thường.

Không chỉ dùng `region` làm label để group mọi alert. Grouping nên giữ các dimension có ý nghĩa hành động như `service`, `environment`, `region`, `alertname` và `urgency`. Nếu nhiều alert trong cùng region có chung nguyên nhân, group lại; nếu hai region có owner/biện pháp khác nhau, giữ phân biệt. Inhibition có thể giảm cảnh báo con khi một alert cấp vùng đã xác nhận outage, nhưng không được che một triệu chứng độc lập ở vùng khác.

### Ví dụ Prometheus rule theo vùng

```yaml
groups:
  - name: multi-region-service-health
    rules:
      - alert: CheckoutRegionalErrorRateHigh
        expr: |
          (
            sum by (region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                code=~"5.."
              }[5m])
            )
            /
            clamp_min(
              sum by (region) (
                rate(http_requests_total{
                  service="checkout",
                  environment="production"
                }[5m])
              ), 1e-9
            )
          ) > 0.05
        for: 5m
        labels:
          severity: high
          scope: regional
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Tỷ lệ lỗi checkout cao tại {{ $labels.region }}"
          description: "So sánh request volume, SLI, dependency và probe từ các vùng khác."

      - alert: CheckoutGlobalErrorRateHigh
        expr: |
          (
            sum(
              rate(http_requests_total{
                service="checkout",
                environment="production",
                code=~"5.."
              }[5m])
            )
            /
            clamp_min(
              sum(
                rate(http_requests_total{
                  service="checkout",
                  environment="production"
                }[5m])
              ), 1e-9
            )
          ) > 0.05
        for: 5m
        labels:
          severity: critical
          scope: global
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Tỷ lệ lỗi checkout cao trên toàn hệ thống"
          description: "Kiểm tra từng region, global routing và dependency dùng chung."
```

Các ngưỡng 5% chỉ để minh họa; cần thay bằng SLI/SLO, lưu lượng tối thiểu và burn-rate policy của dịch vụ. Global alert trong ví dụ đo tỷ lệ gộp theo request, không phải trung bình tỷ lệ region. Cần thêm điều kiện sample volume để tránh cảnh báo do vài request hiếm ở thời điểm traffic thấp.

## 15. Chọn phản ứng: cô lập, failover hay điều phối toàn cục

Phản ứng cần dựa trên loại failure domain và mức độc lập của vùng đích:

**Cô lập một instance/AZ:** phù hợp khi có bằng chứng lỗi giới hạn, các replica khác khỏe và capacity còn lại đáp ứng được tải. Theo dõi tác động của việc rút instance để tránh quá tải phần còn lại.

**Failover một region:** chỉ thực hiện khi region đích khỏe, có đủ capacity, dependency cần thiết có thể truy cập, replication/quorum an toàn và routing đã được kiểm thử. Cần xem retry/idempotency và nguy cơ tăng tải lên shared dependency.

**Incident toàn hệ thống:** mở bridge/incident command khi nhiều region hoặc hành trình thiết yếu cùng bị ảnh hưởng; gọi các owner của dependency/global routing/security/platform; thống nhất thông điệp và cập nhật cho stakeholder theo chính sách.

**Không đủ bằng chứng:** giữ scope là unknown, tăng kiểm tra độc lập và gọi owner của telemetry/routing nếu thiếu quan sát. Tránh failover mù khi không biết vùng đích có khỏe hay không.

Mọi hành động có rủi ro dữ liệu, thay đổi primary, DNS, routing toàn cục hoặc tắt dependency cần theo runbook và quyền phê duyệt. Ghi thời điểm, người thực hiện, lý do và kết quả vào incident timeline.

## 16. Runbook chẩn đoán lỗi cục bộ

Runbook regional/local nên hướng dẫn người trực:

1. Xác định service, region, AZ, cluster, version và endpoint bị ảnh hưởng.
2. So sánh SLI, request volume và synthetic probe với các vùng còn lại.
3. Kiểm tra node/pod, network path, connection pool và dependency local.
4. Xem deployment/config/traffic change chỉ áp dụng ở vùng đó.
5. Kiểm tra headroom của các AZ/region còn lại trước khi rút traffic.
6. Thực hiện isolate hoặc traffic shift theo policy đã phê duyệt.
7. Theo dõi error ratio, latency, saturation, queue và replication lag sau thay đổi.
8. Xác minh vùng lỗi đã ổn định trước khi đưa traffic trở lại.
9. Ghi nhận nguyên nhân, blast radius và follow-up cần thiết.

Runbook phải nêu rõ điều kiện dừng. Nếu sau isolate, các vùng còn lại bắt đầu tăng lỗi hoặc chạm capacity, dừng chuyển traffic tiếp và chuyển sang điều phối incident lớn hơn.

## 17. Runbook chẩn đoán lỗi toàn hệ thống

Khi nhiều vùng cùng bị ảnh hưởng:

1. Xác nhận sự cố bằng SLI và probe từ nhiều điểm độc lập.
2. Lập danh sách service, region, hành trình và dependency bị ảnh hưởng.
3. Tìm thành phần dùng chung: DNS, identity, gateway, certificate, config, control plane hoặc external provider.
4. Kiểm tra thay đổi global gần nhất và dừng rollout nếu có bằng chứng liên quan.
5. Bảo vệ dữ liệu và quorum; tránh failover nhiều lần hoặc tạo split-brain.
6. Gọi incident commander và owner các dependency; phân công một người điều phối timeline.
7. Chọn workaround/fallback đã kiểm thử; công bố giới hạn và rủi ro.
8. Cập nhật phạm vi, SLI và trạng thái theo chu kỳ giao tiếp đã định.
9. Xác minh phục hồi ở từng region, không chỉ ở một global endpoint.
10. Sau khi ổn định, rà soát các cảnh báo bị inhibit/group, thời gian phát hiện và quyết định failover.

Một incident toàn hệ thống cần một timeline thống nhất. Các nhóm vẫn có thể xử lý workstream riêng, nhưng phải ghi rõ owner, giả thuyết, hành động và bằng chứng để tránh các thay đổi xung đột.

## 18. Những bẫy thường gặp khi phân loại phạm vi

- **Đếm alert thay vì đo tác động:** hàng trăm pod alert có thể chỉ là một AZ-local failure.
- **Chỉ nhìn global average:** một region nhỏ có thể outage hoàn toàn nhưng bị che bởi traffic vùng lớn.
- **Trung bình error ratio không trọng số:** làm sai tỷ lệ lỗi toàn cục.
- **Coi region không có metric là khỏe:** scrape hoặc remote-write có thể đã hỏng.
- **Coi nhiều region có cùng alert name là cùng nguyên nhân:** chúng có thể là sự cố độc lập.
- **Bỏ qua shared dependency:** mỗi app region có vẻ bình thường nhưng cùng chờ một identity/payment provider.
- **Failover quá sớm:** chuyển traffic làm quá tải region đích hoặc dependency dùng chung.
- **Health check quá nhạy:** load balancer rút nhầm backend và tạo failover storm.
- **Không tính replication lag/quorum:** chuyển primary gây mất dữ liệu hoặc split-brain.
- **Nhầm control plane với data plane:** mất API quản trị nhưng request hiện tại vẫn phục vụ, hoặc ngược lại.
- **Không phân đoạn client/ISP:** lỗi chỉ ảnh hưởng một mạng truy cập bị gắn nhãn global.
- **Inhibition quá rộng:** alert ở region khác bị chặn dù có triệu chứng độc lập.

## 19. Kiểm thử khả năng phân biệt local và system-wide

Kiểm thử cần tạo tình huống có blast radius khác nhau và xác nhận alert, dashboard, routing và runbook phản ánh đúng:

1. **Một pod lỗi:** xác nhận alert component-local, service SLI tổng thể vẫn được đánh giá đúng và không mở global incident.
2. **Một AZ mất kết nối:** xác nhận phân đoạn AZ, kiểm tra headroom và chỉ route tới owner liên quan.
3. **Một region lỗi:** làm synthetic probe và SLI region thất bại; xác nhận regional alert firing trong khi global ratio vẫn được tính đúng.
4. **Nhiều region lỗi:** mô phỏng shared dependency hoặc global config failure; xác nhận global incident và dependency owner được gọi.
5. **Một region mất telemetry:** dừng scraper/remote write; xác nhận scope chuyển thành unknown và telemetry alert phát hiện mất dữ liệu.
6. **DNS lỗi:** thử resolver/authoritative path riêng; xác nhận phân biệt DNS control/data path và ảnh hưởng theo client region.
7. **External provider outage:** mô phỏng provider lỗi từ nhiều region; xác nhận không thực hiện failover vô ích sang region khác nếu dependency vẫn chung.
8. **Routing sai:** thay đổi weight/health check trong môi trường thử; xác nhận dashboard cho thấy traffic shift và phát hiện rút nhầm backend.
9. **Capacity failover:** mô phỏng một region mất và chuyển tải; xác nhận vùng đích đủ headroom, queue và latency không vượt ngưỡng.
10. **Quorum/replication lag:** kiểm tra runbook không promote replica khi điều kiện an toàn chưa thỏa.
11. **Global ratio weighting:** dùng hai region có request volume khác biệt; xác nhận tỷ lệ gộp là tổng lỗi chia tổng request.
12. **Inhibition/grouping:** tạo alert global cùng alert regional; xác nhận chỉ cảnh báo phụ có quan hệ được inhibit, vùng có triệu chứng độc lập vẫn hiển thị.
13. **Client network fault:** mô phỏng lỗi từ một ISP/edge; xác nhận không gắn nhãn toàn hệ thống khi backend khỏe.
14. **Recovery/failback:** phục hồi region và chuyển traffic trở lại theo điều kiện; xác nhận không gây dao động hoặc failover lặp.

Sau diễn tập, đo thời gian xác định blast radius, tỷ lệ phân loại đúng, số lần failover không cần thiết, số incident global bị bỏ sót, thời gian phát hiện telemetry gap và mức SLO theo từng region. Rà soát false positive/false negative với đội trực và cập nhật ngưỡng, matcher, routing cùng runbook.

## 20. Mẫu ghi nhận phạm vi sự cố đa vùng

```text
Incident ID / service / environment:
Impact start và alert fired time:
Hành trình/SLI/SLO bị ảnh hưởng:
Global error ratio và request volume:
Regional error ratio và request volume:
Latency p95/p99 theo region:
Synthetic probe locations và kết quả:
Region/AZ/cluster/instance bị ảnh hưởng:
Region/AZ còn khỏe và capacity headroom:
Client/ISP/network path có liên quan:
Dependency dùng chung và dependency theo vùng:
Data plane/control plane status:
DNS/global routing/health check changes:
Replication lag/quorum/data risk:
Telemetry freshness và missing regions:
Phân loại hiện tại: local / regional / cross-region / global / unknown:
Bằng chứng xác nhận và bằng chứng phản bác:
Hành động isolate/failover đã thực hiện:
Người phê duyệt và owner:
Kết quả sau thay đổi và điều kiện failback:
Dashboard/runbook/query liên quan:
Follow-up và ngày review:
```

Trước khi kết luận lỗi cục bộ hay toàn hệ thống, hãy đối chiếu SLI theo từng vùng và tỷ lệ gộp có trọng số; xác nhận request volume, routing, synthetic probe và telemetry; kiểm tra dependency cùng control plane; đánh giá capacity, quorum và replication trước failover; rồi ghi rõ mức độ chắc chắn của phân loại. Khi blast radius được xác định bằng bằng chứng, đội trực có thể chọn đúng phạm vi điều phối và giảm nguy cơ một sự cố nhỏ biến thành outage lớn do phản ứng sai.
