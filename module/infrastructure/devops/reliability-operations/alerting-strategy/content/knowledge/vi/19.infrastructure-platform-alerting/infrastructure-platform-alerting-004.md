# Cảnh báo thiếu năng lực phục vụ sau khi mất dự phòng

Một nền tảng có thể vẫn trả lời request sau khi mất một node, một pool hoặc cả một availability zone, nhưng điều đó không có nghĩa dịch vụ còn đủ năng lực để chịu tải bình thường. Khi mất dự phòng, capacity còn lại có thể đáp ứng traffic hiện tại nhưng không còn headroom cho giờ cao điểm, burst hoặc một lỗi tiếp theo. Nếu chỉ cảnh báo khi latency và error rate đã vượt SLO, đội trực có thể nhận tín hiệu quá muộn để scale, chuyển tải hoặc khôi phục failure domain đã mất.

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo thiếu năng lực phục vụ sau khi mất dự phòng phải kết hợp trạng thái redundancy với mô hình capacity và nhu cầu tải. Mục tiêu là phát hiện lúc dịch vụ vẫn hoạt động nhưng đã mất khả năng chịu lỗi hoặc sắp vượt giới hạn phục vụ. Alert cần cho biết năng lực còn lại, nhu cầu hiện tại/dự báo, headroom, SLO và hành động khôi phục dự phòng hoặc giảm tải.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mất dự phòng với thiếu năng lực phục vụ thực tế.
2. Ước lượng capacity hữu dụng sau khi một failure domain bị mất.
3. Tính mức sử dụng và headroom theo nhu cầu hiện tại hoặc dự báo.
4. Xác định bottleneck của service thay vì chỉ nhìn CPU hoặc số replica.
5. Thiết kế cảnh báo riêng cho redundancy degradation và serving-capacity risk.
6. Viết recording rule và alert rule minh họa bằng PromQL.
7. Định tuyến cảnh báo theo mức tác động, khả năng trì hoãn và hành động cần thực hiện.
8. Kiểm thử mô hình capacity bằng failure simulation và tải đại diện.

## 1. Mất dự phòng không đồng nghĩa dịch vụ đã hết năng lực

Redundancy và serving capacity là hai thuộc tính liên quan nhưng khác nhau:

- **Redundancy** cho biết hệ thống còn bao nhiêu bản sao hoặc failure domain độc lập để chịu thêm lỗi.
- **Serving capacity** cho biết phần tài nguyên còn khỏe có thể xử lý bao nhiêu tải trong khi vẫn đáp ứng mục tiêu latency, error rate và queueing.
- **Headroom** là phần năng lực còn dư sau khi phục vụ nhu cầu dự kiến.
- **Fault tolerance** là khả năng tiếp tục cung cấp dịch vụ khi một thành phần hoặc failure domain bị lỗi.

Ví dụ, một service chạy trên ba availability zones. Mỗi zone có thể xử lý 1.000 request/giây. Bình thường tổng capacity là 3.000 request/giây. Khi một zone mất, hai zone còn lại có 2.000 request/giây. Nếu nhu cầu giờ cao điểm là 1.400 request/giây, service còn 30% headroom so với capacity hiện có. Nếu nhu cầu tăng lên 1.850 request/giây, headroom chỉ còn 7,5%. Dịch vụ có thể chưa vi phạm SLO nhưng gần như không còn khoảng an toàn cho burst hoặc sự cố tiếp theo.

Cần phân biệt hai trạng thái:

1. **Redundancy degraded:** một bản sao/failure domain đã mất; dịch vụ vẫn đủ capacity cho tải dự kiến nhưng khả năng chịu lỗi giảm.
2. **Serving capacity at risk:** capacity còn khỏe không đủ đáp ứng tải cộng với reserve margin cần thiết, hoặc dự báo sẽ thiếu trước khi đội vận hành có thể phản ứng.

Không nên gộp hai trạng thái thành một alert chung. Alert redundancy degraded thường yêu cầu khôi phục dự phòng theo thời hạn. Alert capacity at risk có thể cần page ngay nếu tải sắp vượt năng lực hoặc SLO đang suy giảm.

## 2. Xác định failure domain và phạm vi mất dự phòng

Một failure domain là nhóm tài nguyên có thể cùng mất do một nguyên nhân chung. Tùy nền tảng, failure domain có thể là:

- Node hoặc host vật lý.
- Rack hoặc power domain.
- Kubernetes node pool.
- Availability zone hoặc region.
- Storage replica set hoặc shard group.
- Network path, load balancer hoặc gateway cluster.
- Một pool worker, database replica hoặc dependency tier.

Số replica không tự nói lên mức độ độc lập. Ba pod cùng nằm trên một node không tạo ra khả năng chịu lỗi tương đương ba pod phân bố trên ba node và ba zone khác nhau. Khi thiết kế metric và alert, cần biết topology thực tế và những thành phần nào có thể bị ảnh hưởng cùng lúc.

Với mô hình nhiều zone, capacity sau khi mất zone lớn nhất có thể được ước lượng bằng:

$$
C_{N-1} = C_{total} - \max(C_{zone_1}, C_{zone_2}, \ldots, C_{zone_n})
$$

Công thức này mô phỏng việc mất thêm một zone có capacity lớn nhất trong tập zone đang khỏe. Nó hữu ích để đánh giá khả năng chịu lỗi tiếp theo. Nếu một zone đã mất trong thực tế, capacity đang phục vụ phải được tính từ những zone còn khỏe; mô phỏng mất thêm zone là kịch bản nghiêm ngặt hơn và cần được gọi tên rõ ràng.

Đừng nhầm capacity sau lỗi đã xảy ra với capacity trong một kịch bản lỗi giả định tiếp theo. Dashboard và alert cần ghi rõ đang đo:

- Capacity hiện có sau các lỗi đã quan sát.
- Capacity còn lại nếu mất thêm một node/zone.
- Capacity có thể khôi phục trong một khoảng thời gian cụ thể nhờ autoscaling hoặc failover.

## 3. Tính capacity hữu dụng sau khi failure domain bị mất

Capacity danh nghĩa thường cao hơn capacity có thể phục vụ thực tế. Không phải mọi tài nguyên còn tồn tại đều sẵn sàng nhận traffic.

Khi tính capacity hữu dụng, chỉ tính tài nguyên:

- Đang healthy và ready.
- Đã qua readiness check và có thể nhận request.
- Có đủ CPU, memory, connection pool, network và I/O.
- Không bị giới hạn bởi quota, license hoặc giới hạn dịch vụ bên dưới.
- Có thể được đặt vào failure domain còn sống theo chính sách placement.
- Có dependency cần thiết đang sẵn sàng.
- Không phải warm spare chỉ tồn tại trên cấu hình nhưng chưa thể nhận tải trong thời gian cần thiết.

Capacity hữu dụng thường bị giới hạn bởi bottleneck nhỏ nhất trong đường phục vụ:

Các capacity thành phần trong phép so sánh này phải được benchmark hoặc quy đổi về cùng đơn vị throughput của service, chẳng hạn request/giây ở cùng latency và error objective. Không lấy trực tiếp CPU cores, số connection và Mbps để so sánh bằng phép min.

$$
C_{service} = \min(C_{compute}, C_{database}, C_{network}, C_{storage}, C_{dependency})
$$

Ví dụ, thêm pod có thể tăng compute capacity nhưng không tăng throughput nếu database connection pool đã đầy. CPU còn dư cũng không giúp ích nếu network egress hoặc IOPS đã chạm giới hạn.

Capacity nên được đo bằng đơn vị gần với công việc thực tế, chẳng hạn:

- Request/giây ở một mức latency và error rate mục tiêu.
- Số concurrent sessions được hỗ trợ.
- Số job/giây hoặc message/giây.
- Số giao dịch hoàn tất trong một khoảng thời gian.
- Throughput của database hoặc storage.
- Queue drain rate trong điều kiện tải đại diện.

Không quy đổi CPU percentage thành request/giây nếu chưa có benchmark hoặc mô hình đã được xác minh. Capacity phải được đo ở điều kiện chất lượng dịch vụ chấp nhận được, không phải mức tải tối đa khiến hệ thống vẫn chưa crash.

## 4. Tính utilization và headroom sau khi mất dự phòng

Gọi:

- `C_ready`: capacity hữu dụng của các thành phần còn khỏe sau lỗi đã xảy ra.
- `D_current`: nhu cầu tải hiện tại.
- `D_forecast`: nhu cầu dự báo trong khoảng thời gian đội vận hành cần để phản ứng.
- `U`: utilization so với capacity còn lại.
- `H`: headroom còn lại.

Công thức:

$$
U = \frac{D}{C_{ready}}
$$

$$
H = 1 - U
$$

Giả sử policy yêu cầu giữ tối thiểu 20% headroom, utilization mục tiêu tối đa là 80%. Nếu capacity còn lại là 2.000 request/giây và forecast demand là 1.700 request/giây:

$$
U = \frac{1700}{2000} = 85\%, \qquad H = 15\%
$$

Service vẫn có thể xử lý tải dự báo, nhưng reserve margin đã thấp hơn yêu cầu. Đây là tín hiệu cần khôi phục redundancy hoặc bổ sung capacity trước khi demand tăng.

Capacity cần thiết để giữ reserve margin `R` là:

$$
C_{required} = \frac{D_{forecast}}{1-R}
$$

Với demand 1.700 request/giây và reserve 20%, capacity cần có là 2.125 request/giây. Nếu hiện chỉ có 2.000, thiếu 125 request/giây so với mức capacity cần thiết.

Các ngưỡng 20%, 80% hoặc những giá trị khác phải dựa trên load test, biến động traffic, thời gian scale-up, business peak và mức độ quan trọng của service. Không áp một tỷ lệ headroom cho mọi loại workload.

## 5. Dự báo demand trong đúng khoảng thời gian cần phản ứng

Cảnh báo capacity hữu ích phải nhìn trước thời điểm thiếu năng lực, không chỉ mô tả utilization tại thời điểm hiện tại.

Forecast horizon nên bao phủ:

1. Thời gian phát hiện và xác nhận sự cố.
2. Thời gian người trực acknowledgement và bắt đầu hành động.
3. Thời gian cấp thêm capacity hoặc chuyển tải.
4. Thời gian workload mới khởi động, warm-up và vượt readiness.
5. Thời gian ổn định traffic sau thay đổi.

Nếu autoscaler cần 8 phút để tạo pod, thêm 3 phút để warm-up và người trực cần 5 phút để xác nhận, forecast horizon phải đủ dài để cảnh báo trước khi reserve cạn. Dự báo chỉ 1 phút sẽ quá muộn cho quy trình này.

Nên dùng peak forecast hoặc percentile phù hợp với biến động tải, thay vì chỉ dùng trung bình. Với traffic có mùa vụ, cần xem xét giờ cao điểm, ngày trong tuần, chiến dịch và sự kiện kinh doanh. Với queue, demand còn phụ thuộc arrival rate và khả năng drain backlog; chỉ nhìn số message hiện có sẽ không đủ.

Forecast cần có confidence hoặc error range. Nếu mô hình dự báo không đáng tin cậy, hãy kết hợp với ngưỡng hiện tại, trend và synthetic/load signal. Không được coi forecast thiếu dữ liệu là demand bằng 0.

## 6. Những tín hiệu cần kết hợp

Một alert về capacity sau khi mất dự phòng không nên chỉ dựa vào số pod hoặc CPU. Hãy kết hợp các nhóm tín hiệu:

| Nhóm tín hiệu | Ví dụ | Câu hỏi vận hành |
|---|---|---|
| Redundancy/topology | Số zone healthy, số replica ready, node pool available | Failure domain nào đã mất? Còn bao nhiêu miền độc lập? |
| Capacity | Ready RPS, worker throughput, connection slots, IOPS | Năng lực phục vụ thực tế còn bao nhiêu? |
| Demand | Request rate, concurrent sessions, queue arrival rate, forecast peak | Tải hiện tại và tải sắp tới là bao nhiêu? |
| Saturation | CPU throttling, memory pressure, pool exhaustion, network utilization | Bottleneck nào đang giới hạn throughput? |
| Service health | p95/p99 latency, error ratio, timeout, queue age | Người dùng đã bị ảnh hưởng chưa? |
| Recovery | Autoscaler desired/ready, quota, startup time, failover status | Có thể bổ sung capacity kịp thời không? |
| Dependency | Database, cache, DNS, storage, external provider | Capacity ở tầng dưới có làm mất tác dụng scale-up không? |

Các tín hiệu phải được gắn với cùng service, environment, region và failure domain. Tránh tổng hợp metric của production với staging hoặc cộng capacity của một pool không thể nhận traffic của service đang được cảnh báo.

## 7. Phân loại cảnh báo theo mức cần hành động

Một chính sách mẫu có thể phân biệt:

| Trạng thái | Điều kiện minh họa | Hành động |
|---|---|---|
| Redundancy degraded | Mất một replica/zone nhưng headroom còn trên reserve và SLI ổn định | Warning hoặc ticket khôi phục dự phòng, có owner và deadline |
| Reserve margin low | Headroom thấp hơn reserve policy trong một khoảng xác nhận | Ticket ưu tiên cao hoặc page tùy criticality và thời gian tới peak |
| Capacity at risk | Forecast demand sẽ vượt utilization mục tiêu trước khi scale/failover hoàn tất | Page service on-call |
| Capacity exhausted / SLO impacted | Demand bằng hoặc vượt capacity, latency/error/queue SLI suy giảm | Page khẩn và kích hoạt incident response |
| Recovery failed | Autoscaling, failover hoặc tạo replica không hoàn tất trong thời hạn | Page owner của platform/control plane và service owner |

Một service critical có thể cần page ngay khi mất failure domain dù headroom hiện tại còn đủ, nếu policy yêu cầu khôi phục N+1 trước một thời hạn ngắn. Một service batch có thể chấp nhận ticket nếu backlog vẫn nằm trong deadline. Quyết định cần dựa trên SLO, business impact và thời gian phục hồi, không chỉ tên metric.

Nên tách alert redundancy khỏi alert capacity. Alert đầu trả lời “khả năng chịu lỗi đã giảm chưa?” Alert thứ hai trả lời “capacity còn lại có đủ cho tải và reserve margin không?”. Khi cả hai firing, notification có thể group theo service và failure domain nhưng vẫn hiển thị từng tín hiệu.

## 8. Ví dụ tính toán sau khi mất một availability zone

Giả sử service checkout có ba zone:

| Zone | Capacity sẵn sàng trước sự cố |
|---|---:|
| zone-a | 1.000 RPS |
| zone-b | 1.000 RPS |
| zone-c | 1.000 RPS |
| Tổng | 3.000 RPS |

Nhu cầu forecast cho 15 phút tiếp theo là 1.700 RPS. Khi zone-a mất, capacity còn lại là 2.000 RPS.

- Utilization sau lỗi: 1.700 / 2.000 = 85%.
- Headroom: 15%.
- Reserve policy: 20%.
- Capacity cần có để giữ reserve: 1.700 / 0,8 = 2.125 RPS.
- Thiếu so với reserve target: 125 RPS.

Dịch vụ chưa nhất thiết lỗi ngay, nhưng đã không còn đạt reserve policy. Nếu traffic tăng thêm 20%, demand sẽ thành 2.040 RPS, gần chạm giới hạn 2.000 RPS. Nếu zone còn lại gặp lỗi hoặc database pool bị giảm, service có thể nhanh chóng vi phạm SLO.

Thông báo nên nêu rõ zone-a đã mất, capacity còn 2.000 RPS, forecast demand 1.700 RPS, utilization 85%, headroom 15% và reserve target 20%. Người trực có thể quyết định khôi phục zone, scale hai zone còn lại, giảm tải non-critical hoặc chuyển traffic theo runbook.

## 9. Recording rule và alert rule minh họa bằng PromQL

Ví dụ dưới giả định nền tảng đã xuất các metric sau:

- `platform_ready_capacity_rps`: capacity đo được của tài nguyên ready, có labels `service` và `zone`.
- `platform_demand_forecast_rps`: demand forecast trong response horizon đã chọn, có labels `service` và `horizon`.
- `platform_redundancy_lost`: gauge bằng 1 khi service đang ở trạng thái mất một failure domain theo policy.
- `service:slo_burn_rate`: burn rate của SLO cấp service.

Tên metric là quy ước minh họa, không phải metric chuẩn có sẵn trong Prometheus. Cần xây instrumentation và recording rules phù hợp với nền tảng.

~~~yaml
groups:
  - name: serving-capacity-recording
    rules:
      - record: service:ready_capacity_rps
        expr: |
          sum by (service) (
            platform_ready_capacity_rps
          )

      - record: service:demand_forecast_rps
        expr: |
          max by (service) (
            platform_demand_forecast_rps{
              horizon="response_window"
            }
          )

      - record: service:post_loss_utilization:ratio
        expr: |
          service:demand_forecast_rps
          /
          service:ready_capacity_rps
~~~

Recording rule đầu tiên cộng capacity của các tài nguyên ready sau khi failure domain đã bị loại khỏi pool. Rule thứ hai lấy forecast đúng response horizon. Rule thứ ba tính utilization dự kiến trên capacity còn lại.

Alert cho reserve margin thấp:

~~~yaml
groups:
  - name: serving-capacity-alerts
    rules:
      - alert: ServingCapacityReserveLowAfterRedundancyLoss
        expr: |
          (
            service:post_loss_utilization:ratio > 0.80
          )
          and on (service)
          (
            platform_redundancy_lost == 1
          )
        for: 10m
        labels:
          severity: ticket
          team: platform-oncall
        annotations:
          summary: "Headroom phục vụ thấp sau khi mất dự phòng: {{ $labels.service }}"
          description: >-
            Forecast utilization vượt 80% trên capacity ready còn lại.
            Xác minh failure domain đã mất, demand forecast, reserve target
            và thời gian khôi phục redundancy.
          runbook_url: "<serving-capacity-runbook>"
~~~

Alert khi demand forecast vượt capacity còn lại:

~~~yaml
groups:
  - name: serving-capacity-alerts
    rules:
      - alert: ServingCapacityInsufficientAfterRedundancyLoss
        expr: |
          (
            service:post_loss_utilization:ratio > 1
          )
          and on (service)
          (
            platform_redundancy_lost == 1
          )
        for: 2m
        labels:
          severity: page
          team: platform-oncall
        annotations:
          summary: 'Demand dự báo vượt capacity còn lại: {{ $labels.service }}'
          description: >-
            Forecast demand lớn hơn ready serving capacity sau khi mất
            dự phòng. Kiểm tra SLI, saturation, autoscaler và phương án
            giảm tải hoặc chuyển traffic theo runbook.
          runbook_url: '<serving-capacity-runbook>'
~~~

Các ví dụ giả định recording rules và metric trạng thái có cùng label `service`. Trong triển khai thật, cần kiểm tra vector matching, trường hợp thiếu series, capacity bằng 0 và dữ liệu forecast stale. Nếu mẫu số bằng 0 hoặc metric biến mất, hãy tạo alert telemetry/no-data riêng; không để phép chia thiếu dữ liệu bị hiểu thành capacity an toàn.

Ngưỡng 80%, thời gian `for` và severity chỉ là ví dụ. Nếu service critical cần page ngay khi headroom dưới 20%, hãy điều chỉnh policy. Nếu ticket 10 phút không được xử lý kịp trước peak, dùng page hoặc escalation theo thời gian phản ứng đã đo.

## 10. Đánh giá kịch bản mất thêm một failure domain

Khi một failure domain đã mất, việc service còn đủ capacity cho demand hiện tại không chứng minh hệ thống chịu được một lỗi tiếp theo. Với service critical, nên đo thêm capacity nếu mất thêm một domain trong tập còn khỏe.

Nếu capacity ready theo zone hiện tại là \(C_1, C_2, \ldots, C_n\), capacity còn lại sau khi mất thêm zone lớn nhất là:

$$
C_{next\ loss} = \sum_i C_i - \max_i(C_i)
$$

So sánh demand forecast với `C_next_loss` để biết service có còn chịu được một lỗi zone nữa hay không. Đây là một kịch bản dự phòng bổ sung, không phải capacity đang phục vụ sau lỗi đã xảy ra.

Không phải mọi workload đều cần duy trì khả năng chịu hai failure domain cùng lúc. Nhưng với dịch vụ critical, payment, identity hoặc control plane, đây có thể là yêu cầu thiết kế. Cần ghi rõ policy là N+1, N+2 hay chỉ yêu cầu phục hồi redundancy trong một thời hạn.

## 11. Các bẫy khi đo capacity và đặt ngưỡng

Những sai lầm phổ biến gồm:

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Dùng số replica thay cho capacity | Replica có thể có kích thước hoặc throughput khác nhau | Đo capacity theo workload và chất lượng dịch vụ |
| Chỉ nhìn CPU utilization | Bottleneck có thể là database, network, memory, IOPS hoặc quota | Theo dõi các tầng trong request path |
| Dùng average demand | Peak hoặc burst có thể làm cạn headroom | Dùng percentile/forecast theo response horizon |
| Cộng capacity của tài nguyên chưa ready | Tài nguyên chưa thể nhận traffic | Chỉ tính ready/eligible capacity |
| Cộng capacity giữa các pool không thể chia sẻ traffic | Load balancer hoặc placement không thể chuyển request sang pool đó | Tính theo traffic routing và constraint thực tế |
| Không tính thời gian warm-up | Capacity mới có thể đến quá muộn | Đo scale-up và stabilization time |
| Coi mất redundancy là capacity shortage | Service có thể còn nhiều headroom | Dùng hai alert riêng cho redundancy và capacity |
| Coi SLI bình thường là đủ an toàn | Headroom có thể cạn trước khi SLO xấu | Cảnh báo dựa trên forecast và reserve margin |
| Thay no-data bằng 0 | Thiếu metric có thể tạo trạng thái khỏe giả | Alert freshness/no-data độc lập |
| Không tính dependency | Scale ứng dụng không giúp khi database đã bão hòa | Đánh giá bottleneck toàn đường phục vụ |

Capacity benchmark phải được chạy với traffic đại diện và mục tiêu latency/error đã định. Nếu capacity metric được đo ở mức overload, con số đó không phù hợp làm serving capacity an toàn.

## 12. Runbook khi cảnh báo capacity sau mất dự phòng firing

Người trực nên làm theo trình tự:

1. **Xác nhận failure domain:** zone, node pool, replica set hay dependency nào đã mất; thời điểm và trạng thái recovery.
2. **Kiểm tra capacity còn lại:** số tài nguyên ready, throughput benchmark, quota và placement constraints.
3. **So sánh demand:** current traffic, peak forecast, arrival rate và queue drain rate trong response horizon.
4. **Xác định bottleneck:** CPU throttling, memory, database connections, network, storage IOPS hoặc downstream dependency.
5. **Kiểm tra SLI/SLO:** p95/p99, error ratio, timeout, queue age và burn rate.
6. **Đánh giá autoscaling/failover:** desired so với ready, thời gian khởi động, quota và lỗi provisioning.
7. **Chọn hành động an toàn:** khôi phục failure domain, scale capacity, chuyển traffic, giảm concurrency hoặc shed non-critical load theo runbook.
8. **Theo dõi sau thay đổi:** xác nhận utilization/headroom cải thiện, SLI ổn định và không tạo bottleneck mới.
9. **Khôi phục redundancy:** đưa replica/zone dự phòng về trạng thái healthy; không đóng follow-up chỉ vì service đã đủ capacity tạm thời.
10. **Ghi nhận timeline:** thời điểm mất redundancy, alert firing, page/ack, hành động và lúc headroom trở lại mức policy.

Không tự động scale hoặc chuyển traffic vượt quota hay sang failure domain không đủ capacity. Không shed traffic quan trọng nếu chưa có policy và phê duyệt phù hợp. Runbook phải chỉ rõ quyền thực hiện, điều kiện rollback và bước gọi incident commander.

## 13. Nội dung notification phải cho thấy vì sao capacity đang nguy hiểm

Thông báo cần giúp người trực hiểu tình trạng sau khi mất dự phòng mà không phải tự ghép nhiều dashboard.

Nên có các trường:

- Service và environment.
- Failure domain đã mất và thời điểm phát hiện.
- Ready capacity còn lại cùng đơn vị.
- Current demand và forecast demand.
- Utilization và headroom hiện tại/dự báo.
- Reserve target theo policy.
- Thời gian scale-up/failover ước tính.
- SLI/SLO liên quan và tình trạng người dùng.
- Autoscaler/quota/dependency có đang giới hạn recovery không.
- Owner, severity, runbook và dashboard.

Ví dụ:

~~~text
[PAGE] Serving capacity insufficient after redundancy loss
Service: checkout / production
Failure domain: zone-a unavailable since 02:14 UTC
Ready capacity: 2,000 RPS
Forecast demand (15 min): 2,050 RPS
Forecast utilization: 102.5%
Required reserve: 20%
SLO: checkout error ratio increasing; p95 above objective
Recovery: autoscaler at max; database pool is near its connection limit
Next action: inspect database bottleneck and follow capacity recovery runbook
Owner: Platform On-call + Checkout Service Owner
~~~

Thông báo không nên chỉ ghi “CPU high” hoặc “replica missing”. Cần nêu rõ năng lực phục vụ còn lại so với demand và hành động đầu tiên.

## 14. Hysteresis, no-data và trạng thái phục hồi

Capacity forecast có thể dao động theo traffic. Nếu alert bật/tắt liên tục quanh một ngưỡng, người trực nhận nhiều notification và khó biết khi nào tình hình thật sự ổn định.

Các biện pháp:

- Dùng `for` đủ ngắn để lọc spike nhưng không trì hoãn cảnh báo trước peak.
- Dùng ngưỡng firing và recovery khác nhau nếu hệ thống hỗ trợ hysteresis.
- Yêu cầu utilization/headroom ổn định qua một khoảng trước khi resolved.
- Theo dõi forecast freshness và model error.
- Alert riêng khi capacity metric, demand metric hoặc redundancy state biến mất.
- Không coi việc zone trở lại healthy là đủ; cần xác nhận capacity đã ready và nhận traffic.
- Tạo follow-up ticket để khôi phục N+1 nếu page capacity đã resolved nhưng redundancy vẫn degraded.

Có thể có hai vòng đời khác nhau: capacity risk đã hết vì demand giảm, trong khi redundancy vẫn chưa được phục hồi. Không để alert capacity resolved làm mất công việc khôi phục dự phòng.

## 15. Kịch bản kiểm thử end-to-end

Trước khi bật alert production, hãy kiểm thử:

1. **Mất một node:** capacity giảm nhưng vẫn trên reserve; redundancy alert phát, page không phát nếu policy cho phép.
2. **Mất một zone:** ready capacity được tính lại đúng; utilization và headroom phản ánh đúng capacity còn lại.
3. **Traffic tăng sau failover:** forecast vượt reserve target; alert capacity firing trước khi SLI vi phạm.
4. **Demand vượt capacity:** page được gửi đúng đội, notification có failure domain và runbook.
5. **Autoscaler chạm quota:** alert recovery failed hoặc capacity risk phát đúng; không giả định scale-up thành công.
6. **Database bottleneck:** thêm pod không làm capacity metric tăng sai; bottleneck được phản ánh ở tầng database.
7. **Metric stale/no-data:** hệ thống cảnh báo mất telemetry thay vì coi capacity là vô hạn hoặc demand bằng 0.
8. **Một zone nhỏ và một zone lớn:** mô hình failure-domain tính đúng capacity mất đi theo từng kịch bản.
9. **Khôi phục zone:** capacity chỉ được tính lại khi tài nguyên ready và đủ điều kiện nhận traffic.
10. **Capacity hồi phục nhưng redundancy chưa đủ:** alert capacity có thể resolved, nhưng redundancy follow-up vẫn mở.
11. **Notification route:** page tới primary/secondary đúng severity; ticket đi tới queue đúng owner.
12. **Load test:** so sánh capacity metric với throughput thực tế tại latency/error objective đã định.

Ghi lại capacity trước/sau lỗi, demand, headroom, SLI, thời gian scale-up, thời điểm alert và thời điểm người trực có thể hành động. Nếu kết quả mô phỏng khác xa production, cập nhật mô hình capacity và instrumentation trước khi tin vào ngưỡng.

## 16. Checklist trước khi phát hành

- [ ] Failure domain và topology được xác định rõ.
- [ ] Redundancy degradation và serving capacity risk có alert riêng.
- [ ] Capacity chỉ tính tài nguyên ready, healthy và có thể nhận traffic.
- [ ] Đã xác định bottleneck trên toàn request path.
- [ ] Demand forecast bao phủ detection, acknowledgement, scale-up và stabilization time.
- [ ] Headroom/reserve margin dựa trên load test và business peak.
- [ ] No-data, stale forecast và capacity bằng 0 được xử lý riêng.
- [ ] Ngưỡng page/ticket phản ánh SLO, tác động và thời gian có thể trì hoãn.
- [ ] Notification nêu failure domain, capacity, demand, utilization, reserve và runbook.
- [ ] Runbook có bước khôi phục redundancy, scale, chuyển tải và giới hạn an toàn.
- [ ] Alert recovery không đóng follow-up khôi phục N+1.
- [ ] Đã kiểm thử zone loss, capacity shortage, autoscaler failure, dependency bottleneck và recovery.

## Kết luận

Mất dự phòng làm giảm khả năng chịu lỗi; thiếu năng lực phục vụ xảy ra khi capacity còn khỏe không đáp ứng được demand và reserve margin cần thiết. Cảnh báo tốt phải đo capacity hữu dụng sau lỗi, so sánh với demand hiện tại/dự báo trong đúng thời gian phản ứng và theo dõi SLI/SLO cùng bottleneck của toàn đường phục vụ. Hãy tách alert redundancy degraded khỏi alert capacity at risk, định tuyến theo mức cần hành động và cung cấp runbook có bước khôi phục rõ ràng. Khi mô hình được kiểm thử bằng failure simulation và load test, đội vận hành có thể hành động trước khi headroom cạn và người dùng bắt đầu chịu ảnh hưởng.
