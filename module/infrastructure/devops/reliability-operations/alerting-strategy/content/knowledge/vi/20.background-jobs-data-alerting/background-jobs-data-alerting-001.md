# Cảnh báo khả dụng và thời gian phản hồi của cơ sở dữ liệu

Cơ sở dữ liệu có thể trở thành điểm nghẽn của cả dịch vụ dù ứng dụng vẫn chạy và endpoint vẫn trả HTTP 200. Kết nối tới database có thể thất bại theo từng vùng; connection pool có thể cạn; truy vấn có thể chậm vì lock hoặc I/O; replica có thể trễ; và một thao tác ghi có thể timeout dù database vẫn chấp nhận các truy vấn đọc. Nếu chỉ theo dõi trạng thái process hoặc tỷ lệ HTTP 5xx, đội trực có thể phát hiện sự cố muộn hoặc không xác định được nguyên nhân.

Trong `DEVOPS_ALERTING_STRATEGY`, cảnh báo database cần kết hợp khả dụng từ góc nhìn người dùng, thời gian phản hồi, trạng thái kết nối và các tín hiệu bão hòa bên trong database. Bài học này trình bày cách xác định SLI, xây probe an toàn, đo latency ở đúng ranh giới, dùng metric cho connection pool và truy vấn, thiết kế PromQL alert, phân biệt mất dữ liệu với database khỏe mạnh và kiểm thử đường truyền tới đội trực.

## 1. Phân biệt database process, khả dụng và khả năng phục vụ nghiệp vụ

Một database process đang chạy chưa đủ để kết luận database khả dụng. Process có thể còn sống nhưng không nhận kết nối mới, hết connection slot, bị chặn bởi lock, chỉ đọc do failover hoặc không truy cập được từ vùng ứng dụng.

Hãy phân biệt các lớp:

- **Process/host health:** máy chủ hoặc container còn chạy, exporter có thể scrape.
- **Connection availability:** ứng dụng hoặc probe có thể phân giải endpoint, mở kết nối, xác thực và hoàn tất handshake.
- **Query availability:** một truy vấn nhẹ, có quyền phù hợp, có thể hoàn thành trong thời gian cho phép.
- **Read/write capability:** thao tác đọc hoặc ghi cần thiết cho nghiệp vụ có thể hoàn thành theo vai trò primary/replica.
- **User-facing availability:** luồng nghiệp vụ dùng database hoàn tất thành công và đáp ứng SLO.

Các lớp này có liên quan nhưng không tương đương. `up == 1` trong Prometheus thường chỉ cho biết Prometheus scrape được target exporter. Nó không chứng minh ứng dụng có thể kết nối database hoặc thực hiện giao dịch đúng. Tương tự, một truy vấn `SELECT 1` thành công chứng minh kết nối và thực thi truy vấn cơ bản, nhưng không kiểm tra quyền truy cập bảng nghiệp vụ, tính đúng của dữ liệu hay khả năng ghi.

## 2. Xác định phạm vi database cần giám sát

Trước khi viết alert, lập danh sách thành phần và vai trò:

| Thành phần | Điều cần xác minh | Phạm vi cảnh báo |
|---|---|---|
| Primary/writer | Nhận kết nối và ghi theo contract | Cluster, primary, region |
| Read replica | Phục vụ truy vấn đọc và đáp ứng freshness | Replica, region hoặc read pool |
| Connection pool/proxy | Cấp connection cho ứng dụng | Service, pool, database endpoint |
| Database node | CPU, memory, disk, network và process | Node/instance |
| Replication | Replica nhận và áp dụng thay đổi đủ nhanh | Primary-to-replica, cluster |
| Backup/restore path | Backup hoàn tất và có thể khôi phục | Cluster, backup job |
| Exporter/probe | Metric và kiểm tra còn được cập nhật | Target, job, probe location |

Không gộp primary và replica thành một trạng thái “database up” duy nhất nếu hành động xử lý khác nhau. Một replica lỗi có thể không ảnh hưởng ghi hoặc các replica khác; primary lỗi có thể ảnh hưởng toàn bộ write path và kích hoạt failover. Giữ các label có ý nghĩa như `cluster`, `role`, `region`, `service` và `instance` theo nhu cầu điều tra, nhưng không đưa ID request hoặc tên truy vấn động vào metric label.

## 3. Định nghĩa availability SLI cho database

Availability SLI cần phản ánh thao tác mà ứng dụng cần hoàn thành. Một probe có thể đo số lần kiểm tra thành công trên tổng số lần kiểm tra:

\[
\text{Availability} = \frac{\text{Số lần probe thành công}}{\text{Tổng số lần probe hợp lệ}}
\]

Probe thành công nên có định nghĩa rõ. Ví dụ, một lần kiểm tra writer thành công khi probe từ mạng ứng dụng có thể phân giải endpoint, xác thực bằng tài khoản chỉ có quyền cần thiết, mở kết nối và hoàn tất truy vấn nhẹ trong deadline.

Với hệ thống cần phân biệt read và write, có thể có các SLI riêng:

- **Connection availability:** kết nối và xác thực thành công.
- **Read availability:** truy vấn đọc đại diện hoàn tất đúng.
- **Write availability:** giao dịch ghi thử nghiệm an toàn hoàn tất theo contract.
- **Application database availability:** request nghiệp vụ thực tế dùng database hoàn tất đúng.

Không dùng một probe ghi dữ liệu thật vào bảng nghiệp vụ trên mỗi chu kỳ. Nếu cần kiểm tra write path, dùng schema/tenant thử nghiệm riêng, khóa idempotency, dữ liệu có thể dọn dẹp và transaction rollback khi phù hợp. Với database hoặc engine không bảo đảm rollback mọi side effect, hãy dùng bảng probe chuyên dụng và quy trình cleanup rõ ràng.

## 4. Thiết kế probe từ góc nhìn ứng dụng

Một probe hữu ích chạy từ mạng và danh tính gần với ứng dụng thực tế. Probe từ máy exporter trong cùng subnet database có thể thành công trong khi ứng dụng ở vùng khác không kết nối được.

Một probe cơ bản có thể thực hiện:

1. Phân giải hostname hoặc endpoint.
2. Mở TCP/TLS connection tới đúng endpoint.
3. Xác thực bằng secret được quản lý an toàn.
4. Chạy truy vấn nhẹ như `SELECT 1`.
5. Đo tổng thời gian và ghi kết quả.
6. Đóng connection đúng cách.

`SELECT 1` không kiểm tra đầy đủ nghiệp vụ. Với read path, có thể đọc một bản ghi fixture không nhạy cảm. Với write path, chỉ thực hiện transaction probe được thiết kế riêng và có thể xác minh/hoàn tác an toàn.

Nên chạy probe từ một hoặc nhiều vị trí đại diện cho các vùng ứng dụng. Nếu probe từ mọi pod tạo quá nhiều traffic, dùng một số probe canary có kiểm soát và bổ sung metric từ client thực tế. Đặt timeout rõ ràng; probe không được treo vô hạn hoặc tạo connection storm khi database suy giảm.

Metric minh họa:

```text
db_probe_attempts_total{
  cluster="orders-prod",
  role="writer",
  region="ap-southeast-1",
  result="success"
} 1

db_probe_duration_seconds_bucket{
  cluster="orders-prod",
  role="writer",
  region="ap-southeast-1",
  le="0.1"
} 42
```

Tên metric là ví dụ. `result` chỉ nên có tập giá trị giới hạn như `success`, `connect_error`, `auth_error`, `query_timeout` và `query_error`.

## 5. Đo khả dụng và phát hiện probe/exporter mất dữ liệu

Nếu `db_probe_attempts_total` là counter tăng một lần cho mỗi probe, tỷ lệ probe thành công có thể tính:

```promql
sum by (cluster, role, region) (
  rate(db_probe_attempts_total{result="success"}[5m])
)
/
clamp_min(
  sum by (cluster, role, region) (
    rate(db_probe_attempts_total[5m])
  ),
  0.000001
)
```

Ví dụ alert khi tỷ lệ thấp kéo dài:

```yaml
groups:
  - name: database-availability
    rules:
      - alert: DatabaseProbeAvailabilityLow
        expr: |
          (
            sum by (cluster, role, region) (
              rate(db_probe_attempts_total{result="success"}[5m])
            )
            /
            clamp_min(
              sum by (cluster, role, region) (
                rate(db_probe_attempts_total[5m])
              ),
              0.000001
            )
          ) < 0.99
        for: 3m
        labels:
          severity: page
          team: database-platform
          signal_type: availability
        annotations:
          summary: "Database probe availability thấp"
          description: "Probe thành công dưới 99% tại {{ $labels.cluster }}/{{ $labels.role }}/{{ $labels.region }}. Kiểm tra kết nối, xác thực và query path."
          runbook: "/runbooks/database/availability"
```

Ngưỡng 99% và `for: 3m` chỉ là ví dụ. Nếu counter không có sample trong cửa sổ, phép chia có thể không tạo kết quả; đừng coi thiếu series là availability 100%. Cần alert riêng cho probe không chạy hoặc metric biến mất.

Nếu exporter được scrape bởi Prometheus, `up{job="database-exporter"} == 0` phát hiện scrape thất bại. Biểu thức này chỉ nói exporter không scrape được. Nó không thay thế probe kết nối database từ mạng ứng dụng. Có thể dùng `absent_over_time(db_probe_attempts_total[5m])` hoặc cơ chế inventory/target discovery để phát hiện probe biến mất, tùy cách triển khai và yêu cầu về series mong đợi.

## 6. Đo thời gian phản hồi theo đúng ranh giới

Thời gian một request chờ database thường gồm nhiều phần:

- Chờ lấy connection từ pool.
- DNS, TCP/TLS và authentication khi mở connection mới.
- Network round trip.
- Thời gian database lập kế hoạch và thực thi query.
- Chờ lock, I/O hoặc resource khác.
- Truyền dữ liệu về client và decode kết quả.
- Thời gian transaction commit.

Nếu chỉ đo thời gian query bên trong database, có thể bỏ qua thời gian chờ connection pool. Nếu chỉ đo tổng thời gian ở ứng dụng, khó xác định database engine hay pool/network là nút thắt. Hãy instrument các span hoặc histogram riêng để tách các giai đoạn cần thiết.

Metric ví dụ:

```text
db_client_operation_duration_seconds_bucket{service,operation,cluster,le}
db_pool_wait_duration_seconds_bucket{service,pool,cluster,le}
db_connection_establish_duration_seconds_bucket{service,cluster,le}
db_transaction_duration_seconds_bucket{service,operation,cluster,le}
```

`operation` phải là nhóm ổn định như `read`, `write`, `transaction` hoặc tên use case giới hạn. Không dùng raw SQL, query string, parameter, customer ID hoặc request ID làm label.

## 7. Tính p95/p99 latency bằng histogram

Với histogram Prometheus, cộng bucket theo các chiều cần giữ và `le`, sau đó tính quantile:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, role, le) (
    rate(db_client_operation_duration_seconds_bucket[5m])
  )
)
```

Truy vấn trên ước tính p95 theo cluster và role trong cửa sổ 5 phút. Để so sánh từng service hoặc region, thêm label tương ứng vào cả metric và `sum by`. Không tính trung bình p95 của từng pod để tạo p95 toàn cluster; hãy tổng hợp histogram bucket trước rồi mới tính quantile.

Ví dụ p99 cho thời gian chờ pool:

```promql
histogram_quantile(
  0.99,
  sum by (service, pool, le) (
    rate(db_pool_wait_duration_seconds_bucket[5m])
  )
)
```

Percentile cho biết phần đuôi latency nhưng có thể dao động khi số quan sát ít. Hãy xem cùng request rate, số lượng sample và lỗi timeout. Với luồng ít traffic, synthetic probe hoặc histogram theo chu kỳ có thể bổ sung góc nhìn.

## 8. Đặt ngưỡng latency theo SLO và hành động

Ngưỡng nên xuất phát từ ngân sách latency của user journey. Ví dụ nếu API cần đáp ứng p95 dưới 300 ms, database không thể sử dụng toàn bộ 300 ms vì còn thời gian cho ứng dụng, network và các dependency khác.

Hãy xác định:

- SLO latency của API hoặc transaction.
- Phần ngân sách latency dành cho database.
- Phân phối bình thường theo operation, thời gian trong ngày và vùng.
- Ngưỡng p95/p99 hoặc timeout có ý nghĩa vận hành.
- Thời gian duy trì trước khi page và mức độ ảnh hưởng cần thiết.
- Điều kiện traffic tối thiểu và cách xử lý khi không có dữ liệu.

Ví dụ alert p95 database operation vượt 200 ms trong 10 phút:

```yaml
- alert: DatabaseOperationLatencyHigh
  expr: |
    histogram_quantile(
      0.95,
      sum by (cluster, role, le) (
        rate(db_client_operation_duration_seconds_bucket[5m])
      )
    ) > 0.2
  for: 10m
  labels:
    severity: warning
    team: database-platform
    signal_type: latency
  annotations:
    summary: "Thời gian phản hồi database tăng cao"
    description: "p95 operation latency vượt 200 ms tại {{ $labels.cluster }}/{{ $labels.role }}. Kiểm tra pool wait, query, lock và I/O."
    runbook: "/runbooks/database/latency"
```

Ngưỡng 200 ms, cửa sổ 5 phút và `for: 10m` chỉ là giá trị minh họa. Với giao dịch tài chính hoặc luồng có deadline ngắn, ngưỡng có thể thấp hơn; với batch workload, ngưỡng khác có thể phù hợp. Cần so sánh với SLO thực tế và latency baseline trước khi page.

## 9. Theo dõi connection pool và nguy cơ cạn kết nối

Ứng dụng thường dùng connection pool để tái sử dụng kết nối. Khi số connection đang sử dụng tiến gần giới hạn, request mới phải chờ hoặc timeout dù database process vẫn khỏe.

Các tín hiệu nên có:

- Số connection đang dùng và giới hạn pool.
- Số connection idle và số connection đang chờ.
- Thời gian chờ lấy connection.
- Số lần acquire timeout hoặc connection creation failure.
- Số connection bị recycle, reset hoặc bị database đóng.

Ví dụ tỷ lệ pool đang sử dụng:

```promql
max by (service, pool) (
  db_pool_connections_in_use
  /
  clamp_min(db_pool_connections_max, 1)
)
```

Alert minh họa:

```yaml
- alert: DatabaseConnectionPoolNearLimit
  expr: |
    max by (service, pool) (
      db_pool_connections_in_use
      /
      clamp_min(db_pool_connections_max, 1)
    ) > 0.9
  for: 10m
  labels:
    severity: warning
    team: service-owner
  annotations:
    summary: "Connection pool gần đạt giới hạn"
    description: "Pool {{ $labels.pool }} của {{ $labels.service }} sử dụng trên 90%. Kiểm tra pool wait, leak và thời gian query."
```

Không page chỉ vì pool usage cao trong vài giây nếu không có tác động. Kết hợp với p95 pool wait, acquire timeout và request latency. Pool luôn đầy có thể là cấu hình nhỏ, connection leak, query kéo dài hoặc database không xử lý kịp; runbook cần hướng dẫn phân biệt các nguyên nhân này.

## 10. Theo dõi query chậm, lock và deadlock

Query latency tăng có thể do plan thay đổi, index thiếu, dữ liệu tăng, lock contention, transaction dài hoặc I/O chậm. Không phải mọi query chậm đều cần page; hãy nhóm theo loại thao tác hoặc query fingerprint có cardinality giới hạn.

Các tín hiệu thường hữu ích:

- Histogram query duration theo operation hoặc query class.
- Số query vượt ngưỡng thời gian.
- Số transaction đang chờ lock và thời gian chờ.
- Deadlock count/rate.
- Số transaction idle-in-transaction hoặc transaction quá lâu.
- Số connection active và số session đang chờ.

Với PostgreSQL, `pg_stat_activity` có thể giúp điều tra session, wait event và transaction. `pg_stat_statements` cung cấp thống kê tổng hợp theo normalized query; tên metric được exporter xuất ra phụ thuộc cấu hình và phiên bản. Với MySQL, có thể dùng Performance Schema và các metric từ exporter tương ứng. Không giả định tên metric giống nhau giữa các exporter.

Đừng đưa toàn bộ SQL text hoặc bind parameter vào Prometheus label. Dùng query fingerprint/normalized class có giới hạn hoặc lưu chi tiết trong database observability, log và trace được kiểm soát truy cập.

## 11. Theo dõi replication lag và read freshness

Read replica có thể vẫn nhận kết nối nhưng dữ liệu chưa theo kịp primary. Khi đó query thành công và latency thấp nhưng kết quả cũ. Đây là lỗi freshness/consistency, không phải connection availability.

Hãy đo replication lag bằng metric phù hợp với engine và topology, đồng thời xác định lag đang đo:

- Thời gian từ lúc commit ở primary tới khi replica nhận log.
- Thời gian tới khi replica apply log.
- Độ trễ timestamp/version của dữ liệu nghiệp vụ.

Các đại lượng này không giống nhau. Một replica có thể đã nhận WAL/binlog nhưng chưa apply; một metric chỉ đo receive lag có thể không phản ánh read visibility.

Ví dụ rule với metric minh họa:

```yaml
- alert: DatabaseReplicaLagHigh
  expr: db_replication_apply_lag_seconds > 30
  for: 5m
  labels:
    severity: warning
    team: database-platform
  annotations:
    summary: "Database replica apply lag cao"
    description: "Replica {{ $labels.instance }} chậm hơn primary trên 30 giây. Kiểm tra replication health và read routing."
```

Ngưỡng 30 giây và `for: 5m` chỉ là ví dụ. Nếu ứng dụng yêu cầu read-your-writes, một lag nhỏ cũng có thể gây sai kết quả; nếu workload cho phép eventual consistency vài phút, ngưỡng có thể cao hơn. Khi replica lag tăng, có thể cần chuyển read traffic theo chính sách, nhưng không tự động route sang replica khác nếu điều đó làm quá tải các node còn lại.

## 12. Theo dõi saturation và tài nguyên database

Availability và latency thường xấu đi trước khi process ngừng hoạt động. Các tín hiệu saturation giúp phát hiện sớm:

- CPU utilization và CPU throttling.
- Memory pressure, cache hit/miss và swapping.
- Disk utilization, IOPS, throughput và queue depth.
- Storage capacity và tốc độ tăng dữ liệu.
- Network throughput, retransmit và packet loss.
- Checkpoint, WAL/binlog generation và replication backlog.
- Connection count, worker/thread pool và queue/wait events.

Không page chỉ dựa trên một metric tài nguyên vượt ngưỡng nếu chưa liên hệ với tác động. CPU cao trong lúc batch có thể là bình thường; disk queue tăng kèm query p99 và pool wait tăng là bằng chứng mạnh hơn về ảnh hưởng tới người dùng.

Nên kết hợp tín hiệu theo chuỗi nguyên nhân:

```text
Disk I/O queue tăng
        ↓
Query execution latency tăng
        ↓
Connection giữ lâu hơn
        ↓
Pool wait và acquire timeout tăng
        ↓
API latency / error rate tăng
```

Dashboard nên đặt các tín hiệu theo cùng timeline để người trực xác định điểm bắt đầu thay vì xử lý riêng lẻ từng metric.

## 13. Phân biệt database failure với exporter/probe failure

Khi metric biến mất, không được kết luận database đang khỏe hoặc đang down nếu chưa xác định nguồn mất dữ liệu.

Các tình huống:

- `up{job="database-exporter"} == 0`: Prometheus không scrape được exporter.
- `up == 1` nhưng probe connection thất bại: exporter có thể sống trong khi database không phục vụ kết nối.
- Probe không có series: probe job có thể dừng, target bị xóa hoặc label thay đổi.
- Exporter scrape timeout do query nội bộ quá nặng: exporter có thể bị quá tải hoặc database phản hồi chậm.
- Probe thành công từ một vùng nhưng thất bại từ vùng khác: lỗi mạng, routing hoặc firewall theo vị trí.

Hãy tạo alert cho mất telemetry riêng với alert database unavailable. Ví dụ:

```promql
absent_over_time(db_probe_attempts_total{cluster="orders-prod",role="writer"}[5m])
```

Biểu thức này chỉ phát hiện series mong đợi biến mất nếu label selector và target được xác định ổn định. Với nhiều cluster hoặc target động, dùng inventory/target discovery để xác định tập probe kỳ vọng. Nếu không có nguồn inventory, alert absence có thể không biết một target mới cần được giám sát.

## 14. Phân biệt lỗi đọc và lỗi ghi

Database có thể tiếp tục phục vụ read trong khi write bị lỗi, hoặc ngược lại. Một probe chung có thể bỏ lỡ khác biệt này.

Hãy cân nhắc SLI riêng:

- `db_read_probe_success`: truy vấn đọc đại diện hoàn tất.
- `db_write_probe_success`: transaction ghi thử nghiệm hoàn tất.
- `db_primary_role`: node hiện tại có vai trò primary/writer theo topology.
- `db_replica_read_probe_success`: replica phục vụ đọc.
- `db_replication_apply_lag_seconds`: độ trễ apply.

Không dùng một tài khoản admin để probe mọi chức năng. Dùng danh tính tối thiểu cần thiết và quyền riêng cho read/write check. Write probe phải được thiết kế để không tạo side effect thật, không chạm dữ liệu khách hàng và không gây lock lâu.

Khi failover xảy ra, một số probe có thể thất bại trong khoảng chuyển vai trò. Hãy xác định thời gian failover mục tiêu, trạng thái primary mới và điều kiện hệ thống ổn định trước khi page lặp lại. Không silence toàn bộ database alert trong quá trình failover; vẫn cần giữ tín hiệu cho lỗi ngoài phạm vi dự kiến.

## 15. Ví dụ kết hợp latency và availability trong rule

Một cảnh báo database quan trọng có thể dựa trên nhiều tín hiệu: probe thất bại liên tục hoặc p95 latency vượt ngưỡng trong khi có traffic. Hãy giữ các alert riêng nếu hành động xử lý khác nhau; chỉ kết hợp khi cùng dẫn tới một phản ứng.

Ví dụ rule availability và latency:

```yaml
groups:
  - name: database-service-alerts
    rules:
      - alert: DatabaseWriterUnavailable
        expr: min_over_time(db_probe_success{role="writer"}[2m]) == 0
        for: 1m
        labels:
          severity: page
          team: database-platform
        annotations:
          summary: "Database writer không phục vụ probe"
          description: "Kiểm tra kết nối từ ứng dụng, trạng thái primary, authentication và failover."
          runbook: "/runbooks/database/writer-unavailable"

      - alert: DatabaseClientLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (cluster, role, le) (
              rate(db_client_operation_duration_seconds_bucket[5m])
            )
          ) > 0.2
        for: 10m
        labels:
          severity: warning
          team: database-platform
        annotations:
          summary: "p95 database client latency cao"
          description: "Kiểm tra pool wait, query latency, lock và I/O trước khi nâng mức."
          runbook: "/runbooks/database/latency"
```

Các metric trong ví dụ là tên quy ước cần được ánh xạ tới exporter và instrumentation thực tế. `db_probe_success` phải được cập nhật định kỳ; nếu series biến mất, alert `min_over_time` không thay thế được cảnh báo missing telemetry. Ngưỡng 200 ms và thời gian duy trì chỉ là ví dụ. Hãy kiểm tra p95 theo từng role/cluster và volume trước khi quyết định severity.

## 16. Chọn ngưỡng bằng SLO và burn rate

Nếu database là dependency của API, SLO chính thường nên được đo ở user journey hoặc API, không chỉ tại database. Database-specific SLI giúp xác định nguyên nhân; user-facing SLI cho biết người dùng thực sự bị ảnh hưởng.

Ví dụ:

- API availability giảm và database probe fail: có bằng chứng mạnh database đang gây tác động.
- API latency tăng, pool wait tăng, database query latency bình thường: có thể pool hoặc connection management là nguyên nhân.
- Database p99 tăng nhưng API SLO vẫn tốt: có thể là warning để điều tra capacity, chưa cần page.
- Replica lag tăng nhưng luồng đọc không yêu cầu dữ liệu mới: có thể ticket hoặc cảnh báo theo dõi.

Với SLO latency, có thể dùng multi-window để phát hiện suy giảm nhanh và kéo dài. Ngưỡng burn rate cần dựa trên mục tiêu dịch vụ và error budget, không lấy một con số áp dụng cho mọi database. Tránh tạo page chỉ vì p99 tăng trong một phút nếu traffic thấp và user-facing SLI vẫn ổn định; nhưng cũng không chờ quá lâu khi giao dịch quan trọng đã timeout.

## 17. Routing và nội dung cảnh báo

Alert labels nên hỗ trợ định tuyến và grouping:

```yaml
labels:
  service: orders
  cluster: orders-prod
  role: writer
  region: ap-southeast-1
  severity: page
  team: database-platform
  signal_type: availability
```

Annotations cần cho người trực biết phạm vi, tác động và bước đầu tiên:

```yaml
annotations:
  summary: "Database writer không khả dụng cho Orders"
  description: "Probe từ ap-southeast-1 thất bại liên tục. Xác minh primary, network, connection limit và trạng thái failover."
  runbook: "/runbooks/database/writer-unavailable"
  dashboard: "/d/database/orders-prod"
```

Không đưa connection string, username/password, query text có dữ liệu nhạy cảm hoặc request ID vào label/notification. Link dashboard nên mở đúng cluster, role và khoảng thời gian. Nếu lỗi chỉ xảy ra ở một vùng, giữ `region` trong alert identity hoặc notification grouping để người nhận không nhầm phạm vi.

## 18. Xây runbook theo loại triệu chứng

Runbook nên hướng dẫn người trực phân biệt các nguyên nhân thường gặp:

**Database unavailable:**

1. Kiểm tra probe từ nhiều vùng và exporter scrape status.
2. Xác định primary/replica role và trạng thái failover.
3. Kiểm tra DNS, network, TLS, authentication và connection limit.
4. Xác minh ứng dụng có thể kết nối bằng danh tính phù hợp.
5. Thực hiện failover hoặc khôi phục theo quy trình được phê duyệt; không tự promote replica nếu chưa xác nhận topology và fencing.

**Latency cao:**

1. So sánh application operation latency với pool wait và database query latency.
2. Kiểm tra query class, lock wait, deadlock và transaction kéo dài.
3. Đối chiếu CPU, memory, disk queue, I/O và network.
4. Xác định deploy, migration, batch hoặc traffic spike gần thời điểm bắt đầu.
5. Chọn hành động giảm thiểu theo runbook; không kill session hoặc query tùy tiện nếu chưa đánh giá transaction và tác động.

**Replica lag:**

1. Xác định receive lag và apply lag.
2. Kiểm tra replication health, network và write volume.
3. Xem ứng dụng có đang đọc từ replica bị trễ không.
4. Điều chỉnh read routing theo chính sách và capacity còn lại.
5. Xác nhận freshness phục hồi trước khi đóng incident.

Runbook cần chỉ rõ lệnh chỉ đọc, quyền cần thiết, người phê duyệt cho thao tác thay đổi và điều kiện rollback.

## 19. Kiểm thử cảnh báo database an toàn

Kiểm thử nên xác minh cả metric, rule và receiver mà không gây rủi ro dữ liệu:

1. **Probe thành công:** kết nối và query nhẹ hoàn tất; không firing availability alert.
2. **Connection refused/timeout:** probe ghi đúng result và alert firing theo ngưỡng.
3. **Exporter down:** `up` hoặc exporter health alert phát hiện riêng; không nhầm với database down.
4. **Probe mất series:** missing telemetry alert phát hiện target không còn gửi metric.
5. **Latency tăng:** histogram phản ánh p95/p99 và alert đúng cửa sổ.
6. **Pool gần cạn:** pool usage và wait latency tăng; người nhận được hướng dẫn kiểm tra pool.
7. **Lock contention:** query/transaction wait tăng và alert không phụ thuộc raw SQL label.
8. **Replica lag:** receive/apply lag được phân biệt; alert giữ đúng region/instance.
9. **Failover:** probe nhận biết writer role thay đổi; không tạo page trùng ngoài dự kiến.
10. **Resolved:** probe phục hồi và resolved notification tới đúng receiver.
11. **Receiver failure:** webhook hoặc paging provider lỗi được ghi nhận và có đường xử lý.
12. **Không có traffic:** hệ thống không kết luận database healthy chỉ vì không có lỗi; probe độc lập vẫn chạy.

Dùng staging, database test hoặc fault injection được phê duyệt. Không làm cạn connection pool, giữ lock dài, kill primary hoặc tạo tải nặng trên production chỉ để thử alert. Nếu cần diễn tập failover, thực hiện theo kế hoạch riêng với owner, cửa sổ và phương án phục hồi.

## 20. Cardinality và chi phí telemetry

Database telemetry có thể tạo cardinality cao nếu gắn label theo SQL text, table động, tenant, user hoặc transaction ID. Hãy giới hạn label ở các chiều cần cho điều tra và routing:

- `cluster`, `role`, `region`, `service`, `pool`.
- `operation` hoặc `query_class` có tập giá trị hữu hạn.
- `result` hoặc `error_class` được chuẩn hóa.
- `instance` khi cần xử lý node cụ thể và số node có giới hạn.

Đưa query fingerprint chi tiết, session ID, transaction ID và SQL text vào log/trace hoặc hệ thống database observability. Dùng sampling, retention và quyền truy cập phù hợp. Không tăng scrape frequency quá cao nếu exporter query chính nó gây tải đáng kể lên database.

## 21. Những lỗi thường gặp

- **Dùng `up` làm database availability:** `up` thường chỉ đo scrape target exporter.
- **Chỉ chạy `SELECT 1`:** probe không kiểm tra read/write permission hoặc business path.
- **Đo query time nhưng bỏ pool wait:** người dùng vẫn chờ lâu dù database execution nhanh.
- **Chỉ dùng average latency:** tail latency p95/p99 có thể xấu trong khi trung bình vẫn thấp.
- **Page chỉ vì CPU cao:** cần liên hệ với latency, error rate hoặc saturation có tác động.
- **Không tách primary và replica:** một node lỗi có thể bị che trong tổng hợp cluster.
- **Không phát hiện missing metrics:** probe/exporter dừng có thể tạo cảm giác khỏe giả.
- **Dùng cùng ngưỡng cho read và write:** hai luồng có SLO và hành động khác nhau.
- **Bỏ qua replication apply lag:** replica có thể nhận log nhưng chưa hiển thị dữ liệu mới.
- **Dùng SQL text làm label:** cardinality và nguy cơ lộ dữ liệu tăng mạnh.
- **Tự động failover khi chỉ một probe lỗi:** có thể tạo split-brain hoặc chuyển vai trò sai nếu chưa xác minh topology.
- **Silence mọi alert trong maintenance:** có thể che sự cố ngoài phạm vi bảo trì.

## 22. Danh sách kiểm tra trước khi phát hành

Với mỗi database cluster và role, hãy xác nhận:

- Availability được đo từ góc nhìn ứng dụng và phân biệt process, exporter, connection, query, read/write chưa?
- Probe có timeout, credential tối thiểu và truy vấn an toàn không?
- Probe được chạy từ các vùng ứng dụng cần bảo vệ không?
- SLI có mẫu số rõ và có alert riêng cho missing telemetry không?
- Latency được tách pool wait, connection, query và transaction ở mức cần thiết không?
- p95/p99 được tính từ histogram bucket đã tổng hợp đúng không?
- Threshold được gắn với SLO, baseline, traffic và mức độ tác động không?
- Connection pool, lock, deadlock, replication lag và resource saturation có tín hiệu phù hợp không?
- Primary và replica có alert/route riêng khi hành động khác nhau không?
- Labels có cardinality giới hạn và không chứa SQL text hoặc ID động không?
- Runbook có bước điều tra, quyền thao tác và điều kiện failover an toàn không?
- Probe, rule, resolved notification và receiver đã được kiểm thử end-to-end chưa?

Cảnh báo khả dụng và thời gian phản hồi của cơ sở dữ liệu cần phản ánh cả khả năng kết nối lẫn thời gian hoàn tất thao tác mà ứng dụng phụ thuộc. Khi probe được chạy từ góc nhìn phù hợp, latency được tách theo pool và query, các tín hiệu saturation/replication được đặt trong ngữ cảnh SLO và missing telemetry được phát hiện riêng, đội trực có thể phân biệt database thực sự không phục vụ với lỗi của exporter hoặc một điểm nghẽn cục bộ, rồi hành động đúng phạm vi.
