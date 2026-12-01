# Cảnh báo khi chuyển vùng thành công nhưng mất khả năng dự phòng

Trong hệ thống nhiều vùng, failover thành công thường được xem là một kết quả tốt: traffic đã chuyển sang vùng còn khỏe, request tiếp tục được phục vụ và SLI có thể trở lại bình thường. Tuy nhiên, trạng thái đó chưa có nghĩa hệ thống đã phục hồi khả năng chịu lỗi. Nếu vùng dự phòng cũ vẫn hỏng, dữ liệu chưa đồng bộ, hoặc vùng đang phục vụ phải gánh toàn bộ tải mà không còn capacity dự trữ, dịch vụ đang hoạt động trong trạng thái suy giảm khả năng dự phòng.

Đây là một trạng thái vận hành cần được cảnh báo riêng. Nếu chỉ theo dõi availability và error ratio, dashboard có thể xanh trong khi toàn bộ dịch vụ đang phụ thuộc vào một failure domain duy nhất. Một sự cố tiếp theo ở vùng đang hoạt động có thể gây outage hoàn toàn vì không còn vùng đủ điều kiện tiếp nhận traffic.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo sau failover cần phân biệt ba kết quả: traffic đã chuyển thành công, dịch vụ đang đáp ứng SLI, và khả năng dự phòng đã được khôi phục. Chúng là ba điều kiện riêng. Bài học thuộc chương **Nhiều vùng và phụ thuộc**, tập trung thiết kế tín hiệu để phát hiện trạng thái hoạt động bình thường về mặt người dùng nhưng đã mất dự phòng.

Sau bài học này, bạn có thể:

- Phân biệt failover thành công với phục hồi đầy đủ khả năng dự phòng.
- Xác định số vùng có thể tiếp nhận tải độc lập và đủ capacity.
- Theo dõi health, replication lag, capacity headroom và thời gian ở chế độ failover.
- Thiết kế alert cho active-passive và active-active.
- Đặt severity theo mức rủi ro còn lại và thời gian khôi phục dự phòng.
- Tránh alert giả do chuyển traffic đang diễn ra, maintenance hoặc telemetry thiếu.
- Kiểm thử cả đường failover lẫn đường khôi phục redundancy.
- Viết thông báo nêu rõ dịch vụ vẫn hoạt động nhưng đang dễ tổn thương trước lỗi tiếp theo.

## 1. Failover thành công không đồng nghĩa redundancy đã phục hồi

Failover là quá trình chuyển workload hoặc traffic khỏi một vùng không còn đáp ứng yêu cầu sang một vùng khác. Mục tiêu trước mắt là duy trì dịch vụ. Redundancy là khả năng tiếp tục phục vụ khi một failure domain khác gặp sự cố. Hai mục tiêu có liên quan nhưng khác nhau.

Ví dụ kiến trúc active-passive có hai vùng:

- Region A là primary, phục vụ traffic.
- Region B là standby, giữ bản sao dữ liệu và capacity sẵn sàng tiếp nhận traffic.

Khi Region A gặp sự cố, traffic chuyển sang Region B. Request thành công, error ratio giảm và người dùng tiếp tục sử dụng dịch vụ. Nhưng Region B hiện là vùng duy nhất đang phục vụ; Region A vẫn chưa khôi phục. Nếu Region B gặp lỗi, không còn standby thứ hai để tiếp nhận traffic.

| Trạng thái | Dịch vụ có thể phục vụ? | Có vùng dự phòng đủ điều kiện? | Ý nghĩa |
|---|---|---|---|
| Bình thường | Có | Có | Đáp ứng availability và redundancy objective |
| Failover đang diễn ra | Chưa ổn định hoặc gián đoạn một phần | Có thể chưa xác định | Cần theo dõi tiến trình chuyển traffic |
| Failover thành công | Có | Có thể không | SLI đã phục hồi nhưng redundancy có thể bị mất |
| Degraded redundancy | Có | Không đủ theo mục tiêu | Một lỗi tiếp theo có thể gây outage |
| Redundancy phục hồi | Có | Có | Có lại số vùng đủ điều kiện và capacity dự trữ |

Một dashboard chỉ hiển thị request success hoặc health check của endpoint có thể không phát hiện trạng thái degraded redundancy. Cần có tín hiệu riêng mô tả số failure domain đủ khả năng phục vụ.

### Availability và resilience trả lời hai câu hỏi

- Availability: người dùng có đang sử dụng được dịch vụ không?
- Resilience: nếu vùng đang hoạt động tiếp tục gặp lỗi, hệ thống có thể duy trì dịch vụ bằng một failure domain khác không?

Một dịch vụ có thể availability tốt trong vài giờ sau failover nhưng resilience thấp. Alerting cần làm rõ rủi ro này để đội trực khôi phục dự phòng trước khi có sự cố tiếp theo.

## 2. Mô hình hóa trạng thái failover và phục hồi

Nên mô tả vòng đời nhiều vùng bằng các trạng thái rõ ràng. Ví dụ:

    NORMAL
      |
      | primary region unhealthy
      v
    FAILOVER_IN_PROGRESS
      |
      | traffic shifted and SLI stable
      v
    FAILOVER_SUCCEEDED
      |
      | serving region healthy, standby unavailable
      v
    REDUNDANCY_DEGRADED
      |
      | failed region repaired and data/capacity ready
      v
    REDUNDANCY_RESTORED
      |
      | topology meets normal policy
      v
    NORMAL

Các trạng thái này cần được định nghĩa trong hệ thống điều phối hoặc telemetry của dịch vụ. Không nên suy ra failover thành công chỉ vì traffic ở region mới tăng. Cần xác nhận traffic đã được chuyển theo kế hoạch, request thành công, dependency quan trọng hoạt động và SLI đã ổn định qua cửa sổ xác nhận.

Tương tự, không nên coi region cũ đã online là redundancy đã phục hồi. Region đó phải sẵn sàng nhận tải trong điều kiện thực tế: dữ liệu nằm trong giới hạn RPO, phiên bản ứng dụng tương thích, secrets và cấu hình đầy đủ, network path hoạt động, quota đủ và capacity có thể mở rộng trong RTO.

Một cách đơn giản để biểu diễn trạng thái là dùng các gauge có giá trị 0/1:

- service_failover_completed: traffic đã chuyển thành công và dịch vụ đã ổn định trên topology failover.
- service_redundancy_restored: số failure domain và điều kiện dự phòng đã trở lại mục tiêu.
- service_failover_started_timestamp_seconds: thời điểm bắt đầu failover.
- service_healthy_failover_regions: số vùng độc lập đủ điều kiện tiếp nhận workload.
- service_required_failover_regions: số vùng tối thiểu theo redundancy objective.

Các metric trên là metric ứng dụng hoặc recording metric do tổ chức định nghĩa, không phải tên metric mặc định của Prometheus. Cần thống nhất ý nghĩa và cách cập nhật chúng với service owner.

## 3. Xác định thế nào là một vùng đủ điều kiện dự phòng

Không nên đếm mọi region đang báo healthy. Một vùng chỉ được tính là failover-capable khi có thể tiếp nhận phần tải dự kiến trong thời gian mục tiêu và không phụ thuộc vào cùng failure domain đã gặp sự cố.

Một vùng dự phòng đủ điều kiện cần kiểm tra:

1. **Application readiness:** phiên bản ứng dụng tương thích, health check sâu và dependency nội vùng hoạt động.
2. **Data readiness:** replication lag nằm trong giới hạn RPO, dữ liệu cần thiết đã sẵn sàng và không có trạng thái split-brain.
3. **Capacity readiness:** CPU, memory, connection pool, queue, database throughput và quota còn đủ headroom.
4. **Network readiness:** route, firewall, DNS, load balancer và kết nối tới dependency hoạt động.
5. **Identity and secrets:** quyền truy cập, certificate, secret và key cần thiết còn hợp lệ.
6. **Configuration parity:** feature flags, schema, runtime config và policy phù hợp với vùng đang phục vụ.
7. **Traffic steering:** hệ thống có thể chuyển traffic tới vùng đó trong RTO.
8. **Operational readiness:** có owner, dashboard, runbook và quyền thực hiện thao tác failover.
9. **Failure-domain independence:** vùng không cùng phụ thuộc vào một thành phần duy nhất đang lỗi, chẳng hạn global database, DNS provider hoặc control plane chung.

Một health endpoint đơn giản có thể trả HTTP 200 dù ứng dụng không thể phục vụ tải production. Cần synthetic readiness check hoặc kiểm tra định kỳ có kiểm soát để chứng minh vùng standby thực sự nhận được traffic và truy cập được dữ liệu cần thiết.

### Phân biệt healthy, ready và capacity-ready

- Healthy: thành phần đang phản hồi và không có lỗi quan sát được.
- Ready: thành phần đủ điều kiện tham gia phục vụ theo kiểm tra chức năng.
- Capacity-ready: thành phần có đủ tài nguyên để tiếp nhận tải dự kiến mà vẫn giữ SLO và headroom.

Chỉ khi đáp ứng tiêu chí phù hợp mới được tính vùng đó vào số vùng dự phòng. Không dùng một tín hiệu heartbeat duy nhất để tuyên bố redundancy đã phục hồi.

## 4. Xác định redundancy objective theo kiến trúc

Số vùng cần có phụ thuộc mô hình triển khai và yêu cầu dịch vụ.

| Mô hình | Trạng thái bình thường | Sau failover một vùng | Tín hiệu cần theo dõi |
|---|---|---|---|
| Active-passive hai vùng | Một serving, một standby sẵn sàng | Một serving, không còn standby | Standby readiness, replication, capacity và thời gian degraded |
| Active-active hai vùng | Hai vùng cùng phục vụ | Một vùng còn phục vụ | Healthy serving regions, traffic distribution và capacity còn lại |
| Active-active ba vùng | Ba vùng cùng phục vụ | Hai vùng còn phục vụ | Số vùng khỏe, capacity N-1 và failure-domain independence |
| Pilot-light | Một vùng chính, vùng còn lại có hạ tầng tối thiểu | Phải scale và khởi động vùng dự phòng | Thời gian khởi động, quota, deployment và data restore |
| Warm-standby | Một vùng chính, vùng phụ đã chạy một phần workload | Vùng phụ được scale lên | Readiness, scale-up time và headroom sau khi nhận tải |

Không thể áp một ngưỡng số vùng chung cho mọi dịch vụ. Service owner cần định nghĩa:

- Số failure domain tối thiểu cần có ở trạng thái bình thường.
- Số vùng còn lại phải sẵn sàng sau một failure domain bị mất.
- Capacity tối thiểu mỗi vùng phải đáp ứng.
- RTO và RPO cho từng loại dữ liệu hoặc workload.
- Thời gian tối đa được phép ở chế độ degraded redundancy.
- Các phụ thuộc toàn cục có thể làm mất tính độc lập giữa vùng.

Một hệ thống active-passive hai vùng có thể phục vụ bình thường trên một vùng, nhưng redundancy objective vẫn yêu cầu một standby sẵn sàng. Alert cần phản ánh mục tiêu này, không chỉ kiểm tra số endpoint đang trả lời.

## 5. Những tín hiệu cần theo dõi sau failover

Một bộ tín hiệu tốt cần quan sát cả trạng thái dịch vụ và khả năng phục hồi.

| Nhóm tín hiệu | Ví dụ metric hoặc trạng thái | Câu hỏi vận hành |
|---|---|---|
| Failover state | Failover completed, operating mode | Traffic đã chuyển xong chưa? |
| SLI | Error ratio, latency, availability | Người dùng đã được phục vụ ổn định chưa? |
| Region health | Healthy serving regions, ready standby regions | Còn bao nhiêu vùng đủ điều kiện? |
| Capacity | Headroom, utilization, queue age | Vùng còn lại có chịu được tải không? |
| Replication | Lag, replication health, backlog | Dữ liệu standby có đủ mới để nhận tải không? |
| Traffic steering | DNS, load balancer, traffic share | Traffic có thực sự đi tới vùng dự kiến không? |
| Dependencies | Database, identity, secrets, network | Vùng dự phòng có độc lập và truy cập được dependency không? |
| Recovery progress | Time in degraded mode, recovery phase | Dự phòng đã mất bao lâu và khi nào phải khôi phục? |
| Telemetry health | Scrape success, exporter status, missing metrics | Có đang thiếu dữ liệu để đánh giá readiness không? |

Cần theo dõi đồng thời số vùng và khả năng thực tế của từng vùng. Một vùng khỏe nhưng chỉ có 20% capacity không tương đương một vùng đủ khả năng nhận toàn bộ tải.

### Capacity headroom

Capacity headroom là phần năng lực còn lại sau khi phục vụ tải hiện tại. Nếu một vùng đang chạy ở 92% CPU, connection pool gần giới hạn và queue age tăng, dịch vụ có thể vẫn trả request thành công nhưng không còn đủ headroom cho traffic spike hoặc retry storm.

Không nên chỉ dùng CPU. Tùy dịch vụ, cần xem:

- Request throughput so với tested capacity.
- CPU và memory saturation.
- Database connections và query throughput.
- Queue backlog và oldest message age.
- Network bandwidth và connection tracking.
- Autoscaling ceiling, quota và thời gian scale-up.
- Dependency rate limit hoặc capacity giới hạn ở vùng khác.

## 6. Metric và quy ước telemetry cho redundancy

Một bộ metric ứng dụng minh họa có thể gồm:

| Metric | Ý nghĩa | Nhãn gợi ý |
|---|---|---|
| service_failover_completed | 1 khi traffic đã chuyển và dịch vụ ổn định trên topology failover | service, environment |
| service_redundancy_restored | 1 khi redundancy objective đã được đáp ứng | service, environment |
| service_healthy_failover_regions | Số failure domain đủ điều kiện tiếp nhận workload | service, environment |
| service_required_failover_regions | Số vùng tối thiểu theo thiết kế | service, environment |
| service_capacity_headroom_ratio | Tỷ lệ capacity còn lại ở topology hiện tại | service, environment |
| service_standby_ready | 1 khi standby vượt qua readiness checks | service, environment, standby_region |
| service_replication_lag_seconds | Độ trễ replication hiện tại | service, environment, data_store, region |
| service_failover_started_timestamp_seconds | Unix timestamp bắt đầu failover | service, environment |
| service_recovery_deadline_seconds | Thời lượng tối đa được phép ở trạng thái degraded | service, environment |

Các tên metric là quy ước minh họa cần được triển khai trong instrumentation hoặc recording rules. Không giả định Prometheus tự cung cấp các metric này.

Giữ label ở miền giá trị được kiểm soát. Không đưa request ID, user ID hoặc trace ID vào metric. Region, service và environment nên lấy từ registry hoặc cấu hình chuẩn, tránh tên tùy ý làm tăng cardinality.

Với active-passive, healthy_failover_regions có thể đếm vùng đang phục vụ cộng với vùng standby đã sẵn sàng. Với active-active, metric có thể đếm các vùng đang phục vụ khỏe và có đủ capacity. Cách đếm phải được ghi rõ để so sánh với required_failover_regions có ý nghĩa.

## 7. Alert chính: failover thành công nhưng redundancy chưa đủ

Giả sử metric đã được định nghĩa như sau:

- service_failover_completed bằng 1 trong suốt thời gian dịch vụ vận hành trên topology failover.
- service_redundancy_restored bằng 1 chỉ sau khi đủ số vùng và readiness criteria đã phục hồi.
- service_healthy_failover_regions đếm vùng đủ điều kiện tiếp nhận workload.
- service_required_failover_regions là mục tiêu tối thiểu.

Một alert rule minh họa:

    groups:
      - name: multi-region-resilience
        rules:
          - alert: RedundancyReducedAfterFailover
            expr: |
              (service_failover_completed == 1)
              and on (service, environment)
              (
                service_healthy_failover_regions
                < service_required_failover_regions
              )
            for: 5m
            labels:
              severity: warning
              team: platform-oncall
            annotations:
              summary: Service is healthy after failover but redundancy is reduced
              description: |
                Traffic failover completed, but the number of healthy
                failover-capable regions is below the service objective.
                Verify standby health, capacity and replication.
              runbook_url: https://runbooks.example.invalid/multi-region/redundancy

Biểu thức chỉ phát cảnh báo khi failover đã hoàn tất nhưng số vùng đủ điều kiện thấp hơn mục tiêu. Dùng cùng service và environment để so sánh hai metric đếm. Điều kiện for giúp tránh firing trong một khoảng cập nhật ngắn khi control plane đang đồng bộ trạng thái.

Rule này không nên được dùng nguyên trạng nếu metric không có cùng label set hoặc semantics khác nhau. Cần kiểm tra series thực tế, recording rules và phiên bản Prometheus trước khi triển khai.

### Vì sao cần một metric riêng cho failover completed?

Nếu chỉ kiểm tra healthy region count thấp hơn mục tiêu, alert có thể firing trong lúc một vùng đang bảo trì có kế hoạch hoặc trong giai đoạn failover chuyển traffic. Một trạng thái rõ ràng cho biết dịch vụ đã ổn định trên topology mới giúp phân biệt:

- Chuyển vùng đang diễn ra.
- Chuyển vùng đã thành công nhưng redundancy chưa khôi phục.
- Dự phòng đã được khôi phục.

Không để metric failover completed giữ giá trị 1 mãi mãi sau khi hệ thống trở lại trạng thái bình thường. Cần quy định thời điểm reset khi redundancy objective đã đạt và được xác nhận.

## 8. Alert capacity và replication trong trạng thái degraded

Mất redundancy có thể trở nên nguy hiểm nhanh hơn nếu vùng đang phục vụ gần hết capacity hoặc dữ liệu standby không còn đáp ứng RPO.

### Capacity headroom thấp

Ví dụ metric service_capacity_headroom_ratio biểu diễn phần capacity còn lại từ 0 đến 1:

    - alert: FailoverCapacityHeadroomLow
      expr: |
        (service_failover_completed == 1)
        and on (service, environment)
        (service_capacity_headroom_ratio < 0.15)
      for: 3m
      labels:
        severity: page
        team: platform-oncall
      annotations:
        summary: Remaining region has insufficient capacity headroom
        description: |
          Service is still operating after failover, but remaining
          capacity headroom is below the safe threshold.
          Check saturation, queue growth and scale limits.

Ngưỡng 15% chỉ là ví dụ. Cần xác định từ load test, peak traffic, autoscaling delay và khả năng chịu lỗi. Với một service có traffic biến động lớn, headroom an toàn có thể cần cao hơn.

### Replication lag vượt RPO

Ví dụ:

    - alert: StandbyReplicationLagHigh
      expr: |
        service_replication_lag_seconds
        > service_replication_rpo_seconds
      for: 2m
      labels:
        severity: page
        team: data-platform-oncall
      annotations:
        summary: Standby replication lag exceeds the recovery point objective
        description: |
          Standby data is outside the approved recovery point objective.
          Check replication health and data consistency before restoring
          the region to failover-ready status.

Metric service_replication_rpo_seconds là mục tiêu do service/data owner định nghĩa. Không dùng một ngưỡng giây chung cho mọi datastore. Một hệ thống cho phép RPO bằng 5 phút có thể chấp nhận lag mà hệ thống giao dịch yêu cầu gần zero không thể chấp nhận.

### Standby readiness bị mất

Nếu standby trở nên unhealthy sau khi failover hoàn tất, cần cảnh báo theo service và standby region. Ví dụ:

    - alert: StandbyRegionNotReady
      expr: |
        (service_standby_ready == 0)
        and on (service, environment)
        (service_failover_completed == 1)
      for: 3m
      labels:
        severity: warning
        team: platform-oncall
      annotations:
        summary: Standby region is not ready for another failover
        description: Verify application readiness, data replication,
          network path, secrets, quota and available capacity.

Nếu kiến trúc không có standby region riêng hoặc metric không mang standby_region, cần điều chỉnh nhãn và biểu thức theo mô hình thực tế. Không tạo một label standby_region có giá trị động tùy tiện.

## 9. Cảnh báo thời gian ở chế độ degraded

Một dịch vụ có thể chấp nhận mất redundancy trong thời gian ngắn khi đội đang sửa vùng lỗi. Nhưng nếu kéo dài, rủi ro tích lũy: vùng đang hoạt động có thể gặp sự cố thứ hai, capacity có thể suy giảm hoặc dữ liệu standby có thể vượt giới hạn phục hồi.

Dùng timestamp bắt đầu failover để đo thời gian ở trạng thái degraded:

    - alert: RedundancyRecoveryOverdue
      expr: |
        (service_failover_completed == 1)
        and on (service, environment)
        (
          time() - service_failover_started_timestamp_seconds
          > service_redundancy_recovery_target_seconds
        )
      for: 5m
      labels:
        severity: page
        team: platform-oncall
      annotations:
        summary: Redundancy recovery target has been exceeded
        description: The service remains on a reduced redundancy topology.
          Review the recovery plan and escalate to the service owner.

service_redundancy_recovery_target_seconds là mục tiêu riêng của service. Nó có thể khác RTO: RTO đo thời gian khôi phục dịch vụ sau outage, còn mục tiêu khôi phục redundancy đo thời gian để lấy lại khả năng chịu lỗi sau khi failover đã giữ dịch vụ hoạt động.

Nên phân biệt:

- RTO: thời gian tối đa để khôi phục dịch vụ hoặc chức năng theo định nghĩa nghiệp vụ.
- RPO: mức mất dữ liệu tối đa có thể chấp nhận theo thời gian hoặc điểm dữ liệu.
- Redundancy recovery target: thời gian tối đa được phép vận hành với số failure domain thấp hơn mục tiêu.

Không dùng một metric elapsed time duy nhất để thay thế ba mục tiêu này.

## 10. Thiết kế severity theo rủi ro còn lại

Mất redundancy không nhất thiết có cùng severity trong mọi dịch vụ. Nếu dịch vụ đang khỏe, còn nhiều capacity và có thể khôi phục standby trong vài phút, cảnh báo có thể là warning hoặc ticket ưu tiên. Nếu vùng duy nhất còn lại gần saturation, replication vượt RPO hoặc không có đường failover thứ hai, cần page.

| Tình trạng | Severity gợi ý | Hành động |
|---|---|---|
| Failover thành công, SLI ổn định, redundancy giảm trong thời gian ngắn, capacity còn nhiều | Warning | Thông báo owner và bắt đầu recovery plan |
| Redundancy giảm quá mục tiêu hoặc standby readiness không đạt | High / Page theo chính sách | Page primary on-call và service owner |
| Vùng còn lại thiếu headroom, queue tăng hoặc dependency sắp quá tải | Page | Kích hoạt capacity mitigation và escalation |
| Replication lag vượt RPO hoặc dữ liệu standby không an toàn | Page / Critical theo rủi ro dữ liệu | Gọi data owner; không đưa standby vào phục vụ trước khi xác minh |
| Vùng duy nhất còn lại có dấu hiệu lỗi hoặc không còn đường failover | Critical | Kích hoạt incident process và điều phối liên đội |

Severity cần phản ánh tác động và xác suất/rủi ro của lỗi tiếp theo, không chỉ tên trạng thái failover. Alert message cần nêu rõ dịch vụ hiện vẫn hoạt động hay đang suy giảm, số vùng đủ điều kiện hiện tại, mục tiêu, headroom và bước tiếp theo.

Không nên page tất cả đội chỉ vì một failover thành công. Định tuyến tới service owner và platform/data owner liên quan theo phần rủi ro họ chịu trách nhiệm.

## 11. Tránh false positive và alert flapping

Failover tạo ra nhiều chuyển trạng thái hợp lệ. Nếu alert không phân biệt giai đoạn chuyển vùng với trạng thái degraded ổn định, có thể tạo page không cần thiết.

Các biện pháp:

- Chỉ đánh giá alert redundancy sau khi traffic shift được xác nhận hoàn tất.
- Dùng for phù hợp để bỏ qua thời gian telemetry hoặc control plane hội tụ ngắn.
- Tách metric health, readiness và capacity thay vì gộp thành một boolean khó giải thích.
- Dùng hysteresis cho capacity threshold nếu giá trị dao động quanh ngưỡng.
- Xác định rõ trạng thái maintenance và cách suppress alert có thời hạn.
- Không coi missing metric là trạng thái healthy; tạo alert telemetry missing riêng.
- Chỉ reset failover state sau khi redundancy đã được xác minh phục hồi.

Nếu dùng maintenance silence, cần owner, lý do và thời điểm hết hạn. Không để silence che cảnh báo capacity hoặc data integrity ngoài phạm vi bảo trì.

### Phân biệt failover đang chạy và failover đã xong

Một chuyển vùng có thể mất vài phút. Trong thời gian đó, traffic distribution, region health và replica role thay đổi liên tục. Có thể dùng một alert riêng cho failover operation hoặc thông báo event không page, sau đó chỉ phát cảnh báo degraded redundancy khi trạng thái chuyển vùng đã ổn định mà redundancy vẫn thấp hơn mục tiêu.

Điều kiện xác nhận nên kết hợp trạng thái điều phối với SLI thực tế. Không chỉ dựa vào một cờ control plane có thể đã được cập nhật trước khi request path thật sự khỏe.

## 12. Kiểm tra các phụ thuộc chung giữa các vùng

Hai region khác nhau chưa chắc là hai failure domain độc lập. Chúng có thể dùng chung:

- Global DNS hoặc traffic manager.
- Identity provider hoặc secret management.
- Control plane hoặc deployment pipeline.
- Database global hoặc replication coordinator.
- Message broker hoặc event bus dùng chung.
- KMS, certificate authority hoặc quota toàn tài khoản.
- Network egress hoặc provider service cùng vùng lỗi.

Nếu dependency chung gặp sự cố, cả hai vùng có thể mất khả năng phục vụ dù region health riêng lẻ vẫn xanh. Cần lập dependency map và xác định thành phần nào thực sự nằm ngoài failure domain của vùng.

Một region chỉ nên được tính vào redundancy objective nếu các dependency bắt buộc cũng sẵn sàng hoặc có phương án thay thế được kiểm chứng. Cảnh báo cần theo dõi health của dependency dùng chung, không chỉ đếm số region.

## 13. Xác nhận redundancy đã phục hồi

Không tự động đóng cảnh báo chỉ vì region cũ đã bật lại hoặc traffic quay về. Quy trình phục hồi cần có các điều kiện kiểm chứng:

1. Region cũ vượt qua health và readiness checks.
2. Replication lag và data consistency nằm trong RPO.
3. Ứng dụng và schema tương thích với phiên bản đang phục vụ.
4. Capacity đủ để nhận traffic theo redundancy objective.
5. Network, DNS, load balancer và dependency path hoạt động.
6. Secrets, certificates, IAM và quota hợp lệ.
7. Synthetic transaction hoặc canary request thành công.
8. Traffic steering có thể chuyển tải theo kế hoạch.
9. SLI ổn định qua cửa sổ xác nhận.
10. Số failure domain đủ điều kiện đạt mục tiêu.

Nếu failback về primary là cần thiết, hãy thực hiện theo runbook và kiểm soát tải. Không tự động chuyển traffic về ngay khi region cũ khỏe; có thể cần giữ traffic ở vùng hiện tại trong khi xác minh dữ liệu và capacity.

Khi redundancy được khôi phục, cập nhật metric service_redundancy_restored và reset trạng thái failover theo quy ước. Alert resolved cần ghi rõ số vùng đủ điều kiện, thời điểm xác nhận và các điều kiện đã đạt.

## 14. Nội dung thông báo phải nói rõ dịch vụ vẫn chạy nhưng dễ tổn thương

Thông báo cần giúp người trực hiểu rủi ro còn lại mà không tạo cảm giác toàn bộ dịch vụ đã outage.

Ví dụ:

    [WARNING] Checkout đang hoạt động sau failover nhưng đã mất dự phòng
    Service: checkout
    Environment: production
    Serving region: ap-southeast-1
    Healthy failover-capable regions: 1
    Required regions: 2
    Capacity headroom: 38%
    Replication status: standby region unavailable
    Failover completed: 10:12 UTC
    Degraded duration: 18 minutes

    Impact:
    Request hiện vẫn đáp ứng SLI. Dịch vụ đang phụ thuộc vào
    một failure domain; lỗi tiếp theo có thể gây gián đoạn toàn bộ.

    Next action:
    1. Xác minh trạng thái và nguyên nhân Region A chưa sẵn sàng.
    2. Kiểm tra replication, capacity, network và dependency.
    3. Thực hiện runbook khôi phục redundancy.
    4. Escalate nếu vượt recovery target.

    Dashboard: <dashboard-link>
    Runbook: <runbook-link>
    Incident: <incident-link>

Không ghi capacity headroom hoặc số vùng nếu telemetry chưa đủ tin cậy. Hãy ghi rõ unknown hoặc telemetry unavailable thay vì đưa giá trị cũ thành dữ liệu hiện tại.

## 15. Ví dụ tình huống: failover tốt nhưng vùng còn lại thiếu capacity

Một dịch vụ checkout chạy active-active ở Region A và Region B. Khi Region A gặp lỗi mạng, traffic được chuyển sang Region B. Trong vài phút, error ratio giảm về baseline và p95 latency ổn định. Dashboard availability xanh.

Tuy nhiên, Region B hiện nhận 100% traffic. CPU đã lên 82%, database connection pool còn 12% headroom và autoscaling đã gần giới hạn. Region A vẫn chưa sẵn sàng vì replication lag vượt RPO.

Đánh giá:

- Failover thành công: traffic đã chuyển và SLI phục hồi.
- Redundancy chưa phục hồi: chỉ còn một region đủ điều kiện phục vụ.
- Capacity risk tăng: Region B còn ít headroom.
- Data risk: Region A chưa thể được đưa lại vào failover pool.
- Hành động: page platform và data owner, giảm tải không thiết yếu nếu runbook cho phép, sửa replication và capacity, giữ traffic ổn định ở Region B cho tới khi có bằng chứng sẵn sàng.

Nếu chỉ dựa vào error ratio, đội trực có thể đóng incident quá sớm. Cảnh báo redundancy và capacity giữ sự chú ý vào nguy cơ lỗi tiếp theo.

## 16. Kiểm thử alert và runbook

Cần kiểm thử cả trạng thái thành công lẫn trạng thái phục hồi thất bại:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Primary region down, traffic chuyển thành công | SLI phục hồi; trạng thái failover completed được xác nhận |
| Failover thành công, chỉ còn một vùng đủ điều kiện | RedundancyReducedAfterFailover firing |
| Standby health check xanh nhưng replication vượt RPO | Standby không được tính là failover-capable; replication alert firing |
| Vùng đang phục vụ gần hết capacity | Capacity headroom alert page đúng owner |
| Failover đang diễn ra | Không phát alert degraded ổn định quá sớm |
| Failover hoàn tất, SLI vẫn lỗi | Alert service availability vẫn firing; không chỉ có redundancy alert |
| Region cũ online nhưng thiếu quota | Redundancy chưa được đánh dấu restored |
| Dependency global lỗi | Alert dependency chung phát hiện rủi ro nhiều vùng |
| Redundancy phục hồi đủ điều kiện | Alert resolved sau cửa sổ xác nhận |
| Telemetry vùng dự phòng mất | Alert telemetry missing; không coi missing data là healthy |
| Maintenance được phê duyệt | Chỉ suppress tín hiệu thuộc phạm vi và thời hạn maintenance |
| Thời gian degraded vượt recovery target | Escalation/page theo chính sách |

Dùng môi trường thử hoặc game day có kiểm soát. Không cố ý tắt region production để kiểm tra alert nếu chưa có kế hoạch và phê duyệt vận hành phù hợp.

## 17. Những sai lầm thường gặp

- **Đóng incident ngay khi traffic chuyển thành công.** Dịch vụ có thể đang chạy trên một failure domain duy nhất.
- **Chỉ theo dõi availability.** SLI xanh không chứng minh còn vùng dự phòng.
- **Đếm region health check thay vì readiness.** Endpoint xanh không đảm bảo dữ liệu, capacity và dependency sẵn sàng.
- **Bỏ qua capacity headroom.** Vùng còn lại có thể quá tải khi nhận toàn bộ traffic.
- **Không theo dõi replication lag.** Standby có thể chứa dữ liệu quá cũ để tiếp nhận workload an toàn.
- **Nhầm RTO với thời gian khôi phục redundancy.** Dịch vụ đã phục hồi nhưng resilience có thể vẫn thấp.
- **Alert trong lúc failover chưa hoàn tất.** Gây nhiễu và khiến người trực khó phân biệt trạng thái chuyển tiếp.
- **Không cảnh báo telemetry missing.** Thiếu dữ liệu bị hiểu nhầm thành region healthy.
- **Bỏ qua dependency dùng chung.** Hai region có thể cùng phụ thuộc vào một điểm lỗi.
- **Tự động failback khi region cũ online.** Có thể gây thêm gián đoạn hoặc làm sai lệch dữ liệu.
- **Không có recovery owner.** Cảnh báo degraded kéo dài nhưng không ai chịu trách nhiệm khôi phục dự phòng.
- **Không xác nhận sau khắc phục.** Alert resolved dù capacity hoặc data readiness chưa đạt mục tiêu.

## 18. Tự kiểm tra

1. Vì sao failover thành công không chứng minh redundancy đã phục hồi?
2. Phân biệt availability, readiness và capacity readiness.
3. Một region cần đáp ứng điều kiện nào mới được tính là failover-capable?
4. Active-passive hai vùng sẽ mất dự phòng như thế nào sau khi primary failover sang standby?
5. Vì sao active-active cần theo dõi số vùng khỏe và capacity N-1?
6. RTO, RPO và redundancy recovery target khác nhau thế nào?
7. Vì sao cần metric riêng cho failover completed và redundancy restored?
8. Làm thế nào phát hiện standby khỏe về endpoint nhưng không sẵn sàng về dữ liệu?
9. Vì sao dependency global có thể làm mất tính độc lập giữa các region?
10. Những điều kiện nào cần đạt trước khi resolve cảnh báo redundancy degraded?

**Gợi ý trả lời:** Failover chỉ chứng minh traffic đã chuyển và dịch vụ tiếp tục phục vụ; vùng dự phòng có thể vẫn hỏng hoặc đã trở thành vùng đang phục vụ duy nhất. Availability mô tả khả năng sử dụng, readiness mô tả đủ điều kiện tham gia phục vụ, capacity readiness mô tả đủ năng lực nhận tải. Một vùng cần app, data, network, identity, configuration, quota và capacity sẵn sàng trong RTO/RPO. Active-passive hai vùng sau failover thường chỉ còn một serving region và không còn standby thứ hai. Active-active cần kiểm tra số vùng còn khỏe và tải có thể dồn sang các vùng còn lại hay không. RTO là thời gian khôi phục dịch vụ, RPO là mức mất dữ liệu chấp nhận, redundancy recovery target là thời gian được phép vận hành dưới mục tiêu dự phòng. Hai metric riêng giúp phân biệt chuyển traffic thành công với khôi phục khả năng chịu lỗi. Standby phải qua replication và consistency checks, không chỉ health endpoint. Dependency global có thể là failure domain chung. Chỉ resolve khi số vùng, capacity, replication, dependency và SLI đều đạt tiêu chí xác nhận.

Cảnh báo sau failover cần nói rõ hai sự thật cùng lúc: người dùng có thể đang được phục vụ bình thường, nhưng hệ thống chưa lấy lại khả năng chịu lỗi. Khi đo số vùng đủ điều kiện, capacity headroom, replication, dependency và thời gian degraded, đội trực có thể khôi phục redundancy có chủ đích trước khi một sự cố tiếp theo biến trạng thái suy giảm thành outage toàn dịch vụ.
