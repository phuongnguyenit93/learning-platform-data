# Đánh giá cảnh báo theo vùng, trung tâm dữ liệu và nhà cung cấp

Một dịch vụ có thể vẫn trả lời request ở một region trong khi region khác đã mất khả năng phục vụ. Một trung tâm dữ liệu có thể mất kết nối nhưng các vùng còn lại vẫn hoạt động. Một cloud provider hoặc SaaS dependency có thể gặp sự cố làm nhiều service cùng suy giảm. Nếu chỉ theo dõi một health check tổng hợp, tín hiệu của failure domain nhỏ có thể bị che bởi traffic khỏe ở nơi khác; nếu cảnh báo từng thành phần mà không hiểu dependency, đội trực lại nhận hàng loạt page trùng nhau.

Trong `DEVOPS_ALERTING_STRATEGY`, cảnh báo đa vùng cần thể hiện rõ phạm vi ảnh hưởng, failure domain và dependency liên quan. Người trực phải phân biệt được lỗi cục bộ với lỗi toàn dịch vụ, lỗi của hạ tầng do mình vận hành với lỗi từ nhà cung cấp, và tín hiệu nguyên nhân với tác động người dùng. Bài này trình bày cách lập bản đồ phụ thuộc, đo SLI theo từng vùng và toàn cục, phát hiện lỗi trung tâm dữ liệu/provider, thiết kế routing và kiểm thử failover.

## 1. Vì sao cần đánh giá theo failure domain

Failure domain là phạm vi mà một lỗi có thể ảnh hưởng cùng lúc. Tùy kiến trúc, các phạm vi thường gặp gồm:

| Failure domain | Ví dụ | Phạm vi ảnh hưởng có thể có |
| --- | --- | --- |
| Instance/process | Một process hoặc pod bị crash | Một replica hoặc một phần request |
| Node/rack | Node, host, rack hoặc top-of-rack switch | Một nhóm workload cùng hạ tầng vật lý |
| Availability zone/data center | Một zone hoặc trung tâm dữ liệu mất điện, mạng hoặc storage | Một phần hoặc toàn bộ workload tại vị trí đó |
| Region | Control plane, network hoặc dịch vụ regional gặp sự cố | Nhiều zone và dịch vụ trong region |
| Provider/service | Cloud API, DNS, CDN, payment gateway hoặc identity provider bị lỗi | Nhiều region hoặc nhiều service cùng phụ thuộc |
| Global control plane | Identity, configuration, routing hoặc deployment control plane dùng chung | Có thể ảnh hưởng cả hệ thống đa vùng dù data plane từng vùng còn chạy |

Không phải mọi provider dùng cùng thuật ngữ. Một availability zone có thể tương ứng một hoặc nhiều trung tâm dữ liệu; khách hàng thường không biết ranh giới vật lý chính xác. Vì vậy, dùng tên failure domain mà nền tảng cung cấp và không suy đoán vị trí vật lý từ tên zone.

Mục tiêu của phân cấp là giúp alert trả lời ba câu hỏi: lỗi đang nằm ở đâu, ảnh hưởng tới thành phần nào và người nhận cần hành động ở phạm vi nào.

## 2. Lập bản đồ dependency giữa service, region và provider

Trước khi thiết kế rule, cần biết một request đi qua những thành phần nào và dependency nào được chia sẻ giữa các region. Một sơ đồ đơn giản có thể như sau:

```mermaid
flowchart TD
    U["Người dùng"] --> G["Global DNS / CDN"]
    G --> R1["Region A"]
    G --> R2["Region B"]
    subgraph A["Region A"]
      R1 --> A1["API / App A"]
      A1 --> ADB["Database replica A"]
      A1 --> AP["Payment provider"]
    end
    subgraph B["Region B"]
      R2 --> B1["API / App B"]
      B1 --> BDB["Database replica B"]
      B1 --> BP["Payment provider"]
    end
    ADB <--> BDB
    AP --> P["External provider"]
    BP --> P
```

Sơ đồ này chỉ minh họa. Khi lập bản đồ thực tế, ghi rõ:

- Service và owner chịu trách nhiệm ở từng region.
- Thành phần global dùng chung như DNS, CDN, identity, secrets, control plane và message bus.
- Dependency regional như database, cache, queue, NAT, load balancer và storage.
- Provider bên ngoài như payment gateway, email, SMS, SaaS identity, DNS hoặc observability backend.
- Replication path, failover mechanism, health check và điều kiện chuyển traffic.
- Điểm nào là single point of failure dù ứng dụng có nhiều region.

Một dependency được triển khai ở hai region nhưng dùng chung một account, credential, control plane hoặc vendor endpoint vẫn có thể là điểm lỗi chung. Không đánh giá mức độc lập chỉ dựa trên số lượng region.

## 3. Chuẩn hóa label để thể hiện phạm vi

Alert cần có tập label ổn định giúp người nhận xác định failure domain và route đúng. Một schema gợi ý:

| Label | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `service` | Dịch vụ nghiệp vụ hoặc thành phần được quản lý | `checkout`, `identity` |
| `environment` | Môi trường triển khai | `production`, `staging` |
| `provider` | Nhà cung cấp hoặc nền tảng sở hữu dependency | `cloud-a`, `payment-vendor` |
| `region` | Region cloud hoặc vùng phục vụ đã chuẩn hóa | `ap-southeast-1` |
| `zone` | Availability zone theo mã provider | `ap-southeast-1a` |
| `datacenter` | Mã trung tâm dữ liệu nội bộ nếu có và được phép dùng | `dc-sg-02` |
| `dependency` | Thành phần phụ thuộc đang được kiểm tra | `orders-db`, `payment-api` |
| `failure_domain` | Cấp phạm vi lỗi | `zone`, `region`, `provider`, `global` |
| `team` | Đội nhận cảnh báo | `platform`, `payments`, `network` |
| `severity` | Mức độ phản ứng | `critical`, `high`, `warning` |

Không phải alert nào cũng cần tất cả label. Chỉ gắn `datacenter` nếu nguồn dữ liệu thực sự cung cấp thông tin đó và đội vận hành có thể hành động theo trung tâm dữ liệu. Nếu provider không tiết lộ vị trí vật lý, giữ `zone`/`region` theo định nghĩa chính thức.

Không đưa resource ID, request ID, trace ID hoặc tên instance ngẫu nhiên vào label chỉ để thể hiện phạm vi; những trường đó có thể làm cardinality tăng mạnh. Đưa chi tiết instance vào annotation, log hoặc dashboard khi cần điều tra.

## 4. Đo SLI theo từng region và toàn cục

Một SLI tổng hợp có thể che sự cố cục bộ. Ví dụ, region A nhận 90% traffic và khỏe mạnh, region B nhận 10% traffic nhưng hoàn toàn lỗi. Tỷ lệ thành công toàn cục vẫn có thể là 90%, trong khi toàn bộ người dùng được định tuyến tới region B không thể sử dụng dịch vụ.

Nên xem đồng thời:

- **Per-region SLI:** availability, error ratio, latency và saturation theo từng region.
- **Per-zone/datacenter SLI:** khi có dữ liệu và hành động vận hành ở cấp zone/DC.
- **Global user SLI:** kết quả theo trải nghiệm người dùng trên toàn hệ thống, có trọng số phù hợp với request thật.
- **Dependency SLI:** availability, latency và lỗi của provider/dependency.
- **Failover SLI:** khả năng chuyển traffic và phục vụ tải tại vùng còn lại.

Không lấy trung bình đơn giản phần trăm thành công của các region nếu lượng traffic khác nhau. Với request-based SLI, tổng tỷ lệ thường cần tính bằng tổng request thành công chia tổng request hợp lệ; đồng thời giữ từng region riêng để phát hiện lỗi cục bộ.

Ví dụ truy vấn error ratio theo region:

```promql
sum by (service, environment, region) (
  rate(http_requests_total{outcome="error"}[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total[5m])
)
```

Tỷ lệ toàn cục có thể được tính từ tổng tử số và tổng mẫu số:

```promql
sum(rate(http_requests_total{outcome="error"}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Hai truy vấn trả lời hai câu hỏi khác nhau. Global SLI cho biết tổng thể, còn per-region SLI cho biết nơi đang có vấn đề. Nếu region không có traffic, phép chia có thể không có kết quả; cần phân biệt no-traffic với healthy bằng synthetic probe và telemetry availability.

## 5. Phân biệt lỗi một vùng với lỗi toàn cục

Một lỗi chỉ nên được gọi là global khi bằng chứng cho thấy nhiều failure domain độc lập cùng bị ảnh hưởng hoặc một dependency global bị lỗi. Không suy ra global outage chỉ từ một alert của một region.

| Bằng chứng | Cách diễn giải ban đầu | Kiểm tra tiếp theo |
| --- | --- | --- |
| Một region có error ratio tăng, vùng khác bình thường | Regional degradation | Kiểm tra ingress, dependency, quota và traffic tại region lỗi |
| Nhiều zone trong một region cùng mất kết nối | Region-level hoặc dependency chung của region | Kiểm tra network/control plane/provider regional |
| Nhiều region cùng lỗi ở một API bên ngoài | Provider hoặc dependency dùng chung có thể gặp sự cố | Kiểm tra probe độc lập, provider status, request error và credential/quota |
| Global DNS lỗi, endpoint từng region vẫn khỏe khi truy cập trực tiếp | Global routing/DNS issue | Kiểm tra resolver, authoritative DNS, CDN và cache propagation |
| Một synthetic probe fail nhưng RUM và traffic thật bình thường | Probe path/account/test data có thể lỗi | Kiểm tra runner, secret, network vantage và fixture |
| Nhiều nguồn độc lập cùng cho thấy user journey thất bại | Có bằng chứng mạnh về global impact | Xác nhận SLO, phạm vi người dùng và incident severity |

Provider status page là một nguồn tham khảo, không phải bằng chứng duy nhất. Trang trạng thái có thể cập nhật chậm hoặc không phản ánh đúng tenant/region cụ thể. Kết hợp telemetry của chính mình, synthetic probe từ nhiều mạng và thông tin nhà cung cấp.

## 6. Phát hiện sự cố tại trung tâm dữ liệu hoặc zone

Khi có dữ liệu theo zone/DC, hãy theo dõi những tín hiệu giúp phân biệt lỗi hạ tầng vật lý với lỗi ứng dụng:

- Node/host mất heartbeat hoặc đồng loạt NotReady.
- Network packet loss, connection reset, route flap hoặc mất kết nối east-west.
- Storage latency, IOPS, volume attach hoặc replication lag tăng.
- Load balancer/backend health giảm tập trung ở một zone.
- Nhiều service độc lập trong cùng failure domain cùng phát sinh lỗi.
- Synthetic probe từ bên ngoài vào endpoint zone đó thất bại trong khi các zone khác thành công.

Một node NotReady đơn lẻ chưa đủ kết luận cả DC gặp sự cố. Ngược lại, nhiều workload khác nhau cùng lỗi tại một zone có thể là tín hiệu hạ tầng dùng chung. Cần đối chiếu với topology, thời điểm và các nguồn quan sát độc lập.

Nếu provider che giấu vị trí trung tâm dữ liệu vật lý, không tạo alert giả định theo DC. Dùng zone hoặc region được provider công bố và giữ `failure_domain` theo phạm vi có bằng chứng.

## 7. Đánh giá lỗi từ nhà cung cấp và SaaS dependency

Dependency bên ngoài có thể gây lỗi theo nhiều cách: endpoint không truy cập được, latency tăng, quota/throttling, lỗi xác thực, chứng chỉ hết hạn, thay đổi API hoặc dữ liệu trả về sai. Một provider có thể phục vụ nhiều service và nhiều region nên lỗi của nó tạo ra tương quan trên diện rộng.

Với mỗi provider quan trọng, xác định:

1. API/operation nào được service sử dụng và mức độ quan trọng của chúng.
2. Timeout, retry, backoff, circuit breaker và giới hạn concurrency.
3. SLI cho availability/latency và tỷ lệ lỗi theo operation.
4. Phạm vi provider: global, regional, tenant-specific hoặc endpoint-specific.
5. Fallback hoặc degraded mode có thể dùng mà không làm sai dữ liệu nghiệp vụ.
6. Contact/escalation path và cách mở support case.
7. Cách xác minh provider đã phục hồi và request tồn đọng được xử lý.

Không page chỉ vì status page của provider báo degraded nếu service của mình chưa có tác động và không cần hành động ngay. Nhưng cũng không chờ status page xác nhận nếu telemetry nội bộ cho thấy giao dịch người dùng đang thất bại.

## 8. Correlation: tìm nguyên nhân chung mà không che mất triệu chứng

Khi nhiều alert cùng xuất hiện, hãy tìm các chiều chung:

- Cùng provider/dependency nhưng khác service.
- Cùng region/zone/DC nhưng khác dependency.
- Cùng thời điểm deploy hoặc thay đổi cấu hình.
- Cùng identity, DNS, certificate, network hoặc control plane.
- Cùng error code, timeout pattern hoặc latency distribution.

Correlation giúp người trực nhận ra một sự cố gốc có thể gây nhiều triệu chứng. Tuy nhiên, tương quan không tự chứng minh quan hệ nhân quả. Ví dụ nhiều service cùng timeout có thể do provider chung, nhưng cũng có thể do một network path nội bộ hoặc credential dùng chung.

Giữ các alert phản ánh tác động người dùng, SLO burn và dependency quan trọng. Có thể dùng grouping để gom notification theo `provider`, `region` hoặc `failure_domain`, nhưng không nên gộp các service có owner và hành động khác nhau vào một thông báo khó xử lý.

Inhibition có thể suppress cảnh báo phụ khi một root-cause alert đã được xác nhận, nhưng phải giới hạn bằng `service`, `environment`, `region` hoặc `provider` phù hợp. Một sự cố provider toàn cục có thể ức chế một số warning phụ thuộc đã biết; nó không nên che alert độc lập ở region không bị ảnh hưởng hoặc cảnh báo SLO critical cần thể hiện tác động.

## 9. Thiết kế alert rules theo vùng và provider

Một rule theo region nên giữ `region` trong phép tổng hợp để không gộp mất failure domain. Ví dụ:

```yaml
groups:
  - name: regional-service-alerts
    rules:
      - alert: ServiceRegionalErrorRateHigh
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{outcome="error"}[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          severity: high
          team: service-oncall
          failure_domain: region
        annotations:
          summary: "Tỷ lệ lỗi dịch vụ tăng tại {{ $labels.region }}"
          description: "Kiểm tra traffic, dependency và failover của region bị ảnh hưởng."

      - alert: ExternalProviderErrorRateHigh
        expr: |
          (
            sum by (provider, dependency, region) (
              rate(dependency_requests_total{result="error"}[5m])
            )
            /
            sum by (provider, dependency, region) (
              rate(dependency_requests_total[5m])
            )
          ) > 0.10
        for: 5m
        labels:
          severity: high
          team: platform
          failure_domain: provider
        annotations:
          summary: "Dependency bên ngoài có tỷ lệ lỗi cao"
          description: "Kiểm tra provider, operation và ảnh hưởng tới service phụ thuộc."
```

Các metric và ngưỡng chỉ minh họa. Cần định nghĩa chính xác `result`, bảo đảm numerator và denominator cùng label scope, xử lý trường hợp không có traffic và hiệu chỉnh `for` theo SLO. Nếu provider có quota riêng theo account hoặc operation, giữ dimension đó trong metric và alert khi cần phân biệt.

Để phát hiện nhiều region cùng suy giảm, có thể tạo rule tổng hợp từ các alert/recording rule regional. Nhưng cần xác định “nhiều” là bao nhiêu region và có trọng số theo traffic hay không; không dùng một biểu thức đơn giản để kết luận global outage nếu một region chiếm gần toàn bộ traffic.

## 10. Grouping và routing theo failure domain

Alertmanager route tree có thể định tuyến theo team, severity, provider hoặc region:

```yaml
route:
  receiver: platform-default
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - failure_domain="provider"
      receiver: platform-oncall

    - matchers:
        - failure_domain="region"
        - severity=~"high|critical"
      receiver: regional-oncall
```

Đây là cấu hình rút gọn; receiver cần được khai báo trong cấu hình đầy đủ và thứ tự route cần được kiểm tra. Nếu một provider alert ảnh hưởng nhiều service, có thể route tới platform/provider owner và đính kèm danh sách service bị ảnh hưởng. Nếu mỗi region có đội trực riêng, giữ `region` trong grouping và route.

Không group theo `provider` nếu alert của nhiều dependency có hành động khác nhau và không có owner chung. Ngược lại, nếu một provider incident là nguyên nhân gốc và central platform chịu trách nhiệm điều phối, một group provider-level có thể giúp giảm notification trùng.

Đảm bảo default receiver vẫn được giám sát. Alert thiếu `region`, `team` hoặc `provider` không nên biến mất vì không khớp route con; cần route fallback và kiểm tra chất lượng label.

## 11. Kiểm tra quorum, replication và failover

Với database, message broker hoặc hệ thống phân tán, mất một region không chỉ là lỗi endpoint. Nó có thể ảnh hưởng quorum, replication lag, write availability hoặc nguy cơ split-brain.

Theo dõi:

- Số thành viên/quorum voters khỏe mạnh và khả năng đạt quorum.
- Replication lag, replication queue và thời gian catch-up.
- Leader/primary hiện tại, số lần election và trạng thái failover.
- Read/write availability theo region và consistency mode.
- Fencing/lease hoặc cơ chế ngăn hai primary cùng ghi.
- Khả năng phục vụ tải sau failover, bao gồm quota và capacity ở vùng đích.

Không tự động failover chỉ vì một health check đơn lẻ thất bại. Network partition có thể làm hai phía không nhìn thấy nhau nhưng cả hai vẫn chạy; chuyển quyền ghi thiếu fencing có thể gây split-brain hoặc mất dữ liệu. Hãy dùng quorum, health signals độc lập và runbook đã được kiểm thử.

Một region còn sống chưa chắc đủ capacity nhận toàn bộ traffic. Trước failover, cần kiểm tra quota compute/network, database connection, cache, queue, provider limits và khả năng mở rộng của dependency ở vùng đích.

## 12. Phân biệt global control plane và regional data plane

Một hệ thống đa vùng thường có control plane và data plane với failure mode khác nhau:

- **Control plane:** quản lý cấu hình, deployment, identity, orchestration, routing hoặc provisioning.
- **Data plane:** xử lý request thực tế, truy cập dữ liệu và giao tiếp với dependency runtime.

Control plane lỗi không nhất thiết làm request hiện tại dừng ngay. Các workload đang chạy có thể tiếp tục phục vụ nhưng không thể deploy, scale, thay đổi route hoặc cấp credential mới. Ngược lại, data plane của một region có thể hỏng trong khi control plane toàn cục vẫn hoạt động.

Hãy tạo alert riêng cho control plane và data plane. Ví dụ:

- Không deploy được nhưng traffic hiện tại bình thường: control-plane degradation.
- Request checkout lỗi tại một region: regional data-plane impact.
- Không thể cấp token mới cho mọi region: global identity/control dependency.
- DNS update chậm nhưng cache hiện tại còn phục vụ: control-plane propagation risk.

Mức độ nghiêm trọng phụ thuộc khả năng duy trì hoạt động và thời gian chịu đựng. Nếu control plane lỗi khiến hệ thống không thể phục hồi sau một lỗi khác, rủi ro có thể cao dù SLI hiện tại vẫn tốt.

## 13. Dùng synthetic probe từ nhiều vantage point

Synthetic probe độc lập giúp xác nhận đường truy cập từ bên ngoài và phân biệt lỗi ứng dụng với lỗi mạng/edge. Có thể chạy probe:

- Từ mỗi region phục vụ người dùng.
- Từ một mạng bên ngoài cloud provider chính.
- Từ một mạng nội bộ/cluster để kiểm tra east-west dependency.
- Tới endpoint public, endpoint regional và dependency quan trọng.
- Theo hành trình người dùng như login, đọc dữ liệu hoặc giao dịch sandbox.

Nếu mọi probe trong cùng một cloud account dùng chung resolver hoặc egress gateway, chúng không độc lập hoàn toàn. Khi kiểm tra sự cố provider, cần hiểu các probe chia sẻ dependency nào. Một probe từ bên ngoài provider có thể giúp xác nhận DNS/public endpoint nhưng vẫn không thay thế RUM và request telemetry.

Ghi nhận `probe_location`, `region`, `target` và `journey` bằng label hữu hạn. Không dùng IP động, run ID hoặc URL chứa token làm label. Khi probe fail, đối chiếu với probe khác và traffic thật trước khi kết luận phạm vi.

## 14. Xử lý sự cố provider mà không tạo retry storm

Khi dependency bên ngoài lỗi, client retry đồng loạt có thể làm provider quá tải hơn và tăng latency cho các request còn có thể thành công. Hãy kiểm tra:

- Timeout và error code theo operation.
- Retry policy, exponential backoff và jitter.
- `Retry-After` hoặc quota reset khi provider throttling.
- Circuit breaker và bulkhead theo dependency.
- Queue depth, tuổi request chờ và deadline nghiệp vụ.
- Fallback/degraded mode và điều kiện dữ liệu được phép dùng.
- Idempotency để retry giao dịch không tạo side effect trùng.

Không retry vô hạn. Nếu provider lỗi kéo dài, cần giảm tải hoặc mở circuit theo chính sách, route alert tới provider owner và thông báo cho đội service. Fallback chỉ an toàn khi có semantics rõ; ví dụ cache dữ liệu đọc có thể chấp nhận stale trong một khoảng, nhưng không được tự giả lập payment success hoặc xác nhận giao dịch khi chưa có kết quả.

## 15. Runbook khi nhận cảnh báo đa vùng/provider

Người trực có thể đi theo trình tự:

1. Xác định alert name, service, environment, provider, region/zone/DC và failure domain.
2. Kiểm tra SLI per-region và global; xác định vùng nào đang mất traffic hoặc có error/latency tăng.
3. So sánh synthetic probe từ các vantage point độc lập với RUM và request telemetry.
4. Kiểm tra dependency map để tìm thành phần global hoặc provider được nhiều service dùng chung.
5. Xem deploy, configuration change, certificate, DNS, network, quota và provider status gần thời điểm bắt đầu.
6. Với database/broker, kiểm tra quorum, leader, replication lag và fencing trước khi failover.
7. Đánh giá capacity/quota ở vùng đích trước khi chuyển traffic.
8. Xác định hành động an toàn: giảm traffic, circuit break, chuyển route, bật degraded mode hoặc mở provider support case theo runbook.
9. Giữ alert SLO/user impact hoạt động để xác nhận tác động và phục hồi.
10. Ghi timeline, vùng bị ảnh hưởng, provider case ID, người điều phối và điều kiện kết thúc.

Không tắt cảnh báo regional chỉ vì global SLI còn tốt. Không chuyển traffic chỉ vì một provider status page báo sự cố nếu chưa xác nhận vùng đích đủ capacity và dữ liệu nhất quán.

## 16. Ví dụ tổng hợp: payment provider lỗi tại một vùng

Một hệ thống checkout active-active ở hai region dùng chung payment provider. Probe tại `ap-southeast-1` cho thấy payment authorization timeout tăng; `ap-northeast-1` vẫn hoạt động. Error ratio checkout ở vùng đầu tăng, trong khi global ratio chỉ tăng nhẹ do traffic vùng còn lại vẫn khỏe.

Đội trực thực hiện:

1. Kiểm tra alert `ExternalProviderErrorRateHigh` theo provider và region.
2. Xác nhận payment journey probe từ hai vantage point và kiểm tra request telemetry.
3. Xem lỗi tập trung ở operation authorization hay ở toàn bộ API provider.
4. Đối chiếu status page/support case nhưng không dựa duy nhất vào thông tin đó.
5. Kiểm tra retry, circuit breaker và queue để tránh retry storm.
6. Đánh giá liệu có thể chuyển traffic sang endpoint/provider dự phòng mà không vi phạm tính nhất quán giao dịch.
7. Nếu chỉ region A bị ảnh hưởng, giữ routing và cảnh báo ở phạm vi region; không suppress tín hiệu checkout SLO của vùng đó.
8. Khi provider phục hồi, xác nhận request tồn đọng, transaction state và SLI trở lại bình thường trước khi đóng incident.

Global SLI cho biết mức tác động tổng thể; regional SLI chỉ ra người dùng ở đâu đang gặp lỗi; provider alert giúp xác định dependency có khả năng là nguyên nhân. Ba tín hiệu cần được giữ cùng nhau để đội trực đưa ra quyết định đúng.

## 17. Các tình huống cần kiểm thử

| Tình huống | Kết quả mong đợi | Kiểm tra |
| --- | --- | --- |
| Một zone mất kết nối | Alert zone/DC phát, các zone khác không bị đánh dấu lỗi nếu vẫn khỏe | Scope label, probe và node/network telemetry |
| Một region lỗi nhưng global SLI còn tốt | Regional alert vẫn phát | Không để aggregate che lỗi cục bộ |
| Nhiều region cùng lỗi một provider | Provider/dependency alert tương quan phát | Dependency label, provider scope và routing |
| Global DNS lỗi, regional endpoint trực tiếp còn tốt | Alert DNS/control-plane tách biệt | Probe qua DNS và probe endpoint trực tiếp |
| Một probe fail do runner/secret | Alert probe health riêng, không kết luận global service outage | Runner, credential và vantage point |
| Provider throttling | 429 alert, backoff và circuit breaker hoạt động | Retry rate, Retry-After, queue age |
| Database mất một voter | Quorum và replication alerts phản ánh đúng trạng thái | Không failover nếu chưa đủ điều kiện |
| Network partition hai phía | Alert partition/quorum; tránh split-brain | Fencing, lease và write availability |
| Failover sang region khác | Traffic chuyển được và vùng đích đủ capacity/quota | Synthetic journey, SLI và capacity headroom |
| Provider status page chưa cập nhật | Telemetry nội bộ vẫn phát hiện tác động | Không phụ thuộc một nguồn trạng thái duy nhất |
| Inhibition của root cause provider | Chỉ symptom warning đúng scope bị suppress | SLO critical và lỗi độc lập vẫn được gửi |
| Region phục hồi | Alert resolved sau khi tín hiệu ổn định | Replication catch-up, SLI và synthetic probe |

Diễn tập bằng staging, game day hoặc fault injection được phê duyệt. Không gây mất kết nối DC/provider production để thử alert nếu chưa có kế hoạch, giới hạn blast radius và người điều phối.

## 18. Nguyên tắc cần ghi nhớ

- Phân tích theo failure domain: instance, zone/DC, region, provider và global control plane.
- Lập dependency map để nhận diện thành phần dùng chung giữa các vùng.
- Giữ SLI per-region bên cạnh global SLI; không để traffic khỏe che lỗi cục bộ.
- Chuẩn hóa label provider/region/zone/failure_domain để grouping và routing đúng phạm vi.
- Phân biệt provider outage, regional infrastructure failure, control-plane issue và lỗi riêng của probe.
- Dùng nhiều nguồn bằng chứng: metrics, logs, traces, synthetic probes, RUM và provider status.
- Giữ cảnh báo SLO/user impact quan trọng; chỉ inhibition symptom khi root cause và scope đã được xác nhận.
- Kiểm tra quorum, replication, fencing và capacity vùng đích trước failover.
- Theo dõi rate limit, retry, circuit breaker và fallback khi dependency bên ngoài suy giảm.
- Diễn tập lỗi zone, region, DNS, provider, partition và failover trong môi trường có kiểm soát.
