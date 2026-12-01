# Điều chỉnh ngưỡng theo loại dịch vụ và quy mô tải

Một ngưỡng cảnh báo phù hợp với API giao dịch có thể không phù hợp với một pipeline chạy theo lịch, một hệ thống xử lý sự kiện hay một nền tảng phục vụ nhiều tenant. Các dịch vụ có cách nhận tải, cách hoàn thành công việc và mức độ ảnh hưởng khác nhau. Cùng một giá trị CPU 80%, latency 1 giây hoặc queue depth 1.000 có thể bình thường ở hệ thống này nhưng báo hiệu rủi ro nghiêm trọng ở hệ thống khác.

Trong module `DEVOPS_ALERTING_STRATEGY`, ngưỡng cần phản ánh sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, thiết kế ngưỡng phải bắt đầu từ loại dịch vụ, mô hình tải và cách dịch vụ tạo ra kết quả có ý nghĩa. Sau đó mới chọn metric, cửa sổ đánh giá, ngưỡng số lượng hoặc tỷ lệ, thời gian duy trì và mức phản ứng.

## 1. Vì sao không thể dùng một bộ ngưỡng cho mọi dịch vụ?

Một dịch vụ tương tác trực tiếp với người dùng thường nhận request liên tục và cần phản hồi trong thời gian ngắn. Một batch job có thể chạy trong vài giờ nhưng vẫn hoàn thành đúng deadline. Một consumer xử lý sự kiện có thể chậm trong vài phút mà chưa gây tác động nếu còn đủ thời gian trước khi dữ liệu cần được sử dụng. Một cơ sở dữ liệu có thể dùng phần lớn bộ nhớ làm cache mà vẫn khỏe mạnh, trong khi replication lag tăng lại là dấu hiệu ảnh hưởng tới tính nhất quán.

Ngưỡng cần được điều chỉnh theo ít nhất năm yếu tố:

- **Mô hình xử lý:** request đồng bộ, batch, event-driven, streaming, tác vụ nền hay xử lý tương tác theo phiên.
- **Mức tải:** lưu lượng thấp, ổn định, biến động theo mùa vụ hoặc rất cao.
- **Hợp đồng chất lượng:** latency, availability, thời gian hoàn tất, freshness, correctness hay deadline.
- **Khả năng mở rộng:** scale ngang, scale dọc, giới hạn kết nối, giới hạn partition hoặc tài nguyên cố định.
- **Phạm vi ảnh hưởng:** một tenant, một vùng, một shard, một luồng nghiệp vụ hay toàn dịch vụ.

Ngưỡng không phải một thuộc tính chung của metric. Nó là một quyết định dựa trên ngữ cảnh của dịch vụ và hành động cần thực hiện khi điều kiện xảy ra.

## 2. Phân loại dịch vụ trước khi chọn metric

Bước đầu tiên là xác định cách dịch vụ nhận và hoàn thành công việc. Một dịch vụ có thể thuộc nhiều nhóm; ví dụ API thanh toán đồng bộ có thể gửi một phần công việc sang queue để xử lý sau. Khi đó cần thiết kế tín hiệu cho cả phản hồi API lẫn kết quả bất đồng bộ.

| Loại dịch vụ | Hành vi cần bảo vệ | Tín hiệu thường phù hợp |
|---|---|---|
| API tương tác / web | Request được trả lời nhanh và đúng | Availability, error ratio, p95/p99 latency, concurrency |
| Batch / scheduled job | Công việc hoàn tất đúng lịch và đúng deadline | Job success, duration, missed run, freshness, output validation |
| Queue worker / event-driven | Sự kiện được xử lý trước thời hạn | Queue age, consumer lag, completion rate, retry, dead-letter |
| Streaming | Dữ liệu được xử lý liên tục với độ trễ chấp nhận được | Processing lag, throughput, partition skew, late events |
| Database / stateful service | Dữ liệu sẵn sàng, đúng và có thể khôi phục | Availability, query latency, replication lag, storage headroom, backup |
| Nền tảng dùng chung / multi-tenant | Một tenant không làm suy giảm toàn hệ thống hoặc tenant khác | SLI tổng thể, SLI theo tenant/nhóm, quota, saturation, fairness |
| Edge / multi-region | Người dùng ở từng khu vực truy cập được | Success và latency theo region/edge, routing health, failover |

Không nên chọn mọi metric trong bảng làm page. Hãy chọn một hoặc một vài SLI chính phản ánh hợp đồng dịch vụ; các metric khác giúp khoanh vùng, dự báo hoặc tạo cảnh báo mức thấp.

## 3. Điều chỉnh theo quy mô tải

Quy mô tải làm thay đổi độ tin cậy thống kê của metric và quy mô tác động tuyệt đối. Một tỷ lệ lỗi 1% ở dịch vụ có 10 request trong 5 phút có ý nghĩa khác với 1% ở dịch vụ có 100.000 request trong cùng khoảng thời gian.

### Dịch vụ lưu lượng thấp

Ở tải thấp, một hoặc hai lỗi có thể làm tỷ lệ lỗi tăng rất cao. Percentile latency cũng dao động mạnh khi số mẫu ít. Một ngưỡng tỷ lệ cứng trên cửa sổ ngắn có thể tạo page giả hoặc bỏ qua tình trạng vì không đủ chuỗi thời gian.

Cách thiết kế phù hợp:

- Dùng cửa sổ dài hơn nếu điều đó vẫn đáp ứng thời gian phát hiện đã cam kết.
- Kết hợp tỷ lệ với số mẫu tối thiểu để tránh kết luận từ vài request.
- Dùng synthetic check hoặc heartbeat để xác nhận hành trình quan trọng ngay cả khi không có người dùng thật.
- Theo dõi từng giao dịch quan trọng khi một lần thất bại đã có ý nghĩa lớn.
- Tạo cảnh báo riêng cho mất telemetry hoặc mất traffic bất thường.

Điều kiện số mẫu tối thiểu không nên chặn cảnh báo cho một giao dịch có hậu quả nghiêm trọng, ví dụ một thao tác ghi dữ liệu không thể phục hồi. Trong trường hợp đó, sự kiện nghiệp vụ quan trọng cần có đường cảnh báo độc lập.

### Dịch vụ lưu lượng trung bình và ổn định

Với tải tương đối đều, tỷ lệ lỗi và percentile latency trên cửa sổ ngắn đến trung bình thường có đủ mẫu để đánh giá. Có thể dùng ngưỡng gắn với SLO và kết hợp cửa sổ ngắn/dài để xác nhận mức suy giảm.

Cần kiểm tra ngày làm việc, cuối tuần, giờ cao điểm và các đợt deploy. Một baseline trung bình có thể che giấu đỉnh tải lặp lại hoặc khác biệt theo endpoint. Khi dịch vụ có nhiều luồng với độ quan trọng khác nhau, hãy đánh giá riêng luồng cốt lõi.

### Dịch vụ lưu lượng cao

Ở tải cao, tỷ lệ lỗi có thể ổn định về mặt thống kê ngay cả trên cửa sổ ngắn. Tuy nhiên, một tỷ lệ nhỏ vẫn có thể tương ứng với số lượng người dùng hoặc giao dịch thất bại rất lớn. Do đó, cần xem đồng thời:

- Tỷ lệ lỗi hoặc burn rate so với SLO.
- Số lỗi tuyệt đối trên một đơn vị thời gian.
- Phạm vi endpoint, region hoặc nhóm người dùng.
- Tốc độ tăng tải và khả năng phục vụ còn lại.
- Tác động tới các dependency dùng chung.

Một tỷ lệ lỗi 0,2% có thể có vẻ nhỏ, nhưng ở 50.000 request/giây nó tương ứng khoảng 100 lỗi mỗi giây. Nếu đó là giao dịch quan trọng, số lượng lỗi tuyệt đối có thể đủ lớn để page dù tỷ lệ chưa vượt một ngưỡng phần trăm quen thuộc.

### Tải biến động hoặc có mùa vụ

Với dịch vụ có chiến dịch, giờ cao điểm hoặc mùa vụ, cần phân tích baseline theo chế độ hoạt động. Có thể sử dụng ngưỡng động hoặc profile theo lịch, nhưng vẫn cần kiểm tra tác động và SLO. Mô hình bất thường không tự xác định mức độ nghiêm trọng.

Trước một đợt tải dự kiến, hãy kiểm tra capacity plan và hành vi autoscaling. Trong đợt tải, theo dõi latency, error budget, queue age và giới hạn dependency. Sau đợt tải, đánh giá xem ngưỡng có tạo cảnh báo đúng lúc hay bị nhiễu bởi biến động đã biết.

## 4. Ngưỡng cho API tương tác và dịch vụ web

API tương tác thường có ngân sách thời gian rõ ràng. Người dùng chờ response và có thể thử lại, bỏ thao tác hoặc rời khỏi ứng dụng khi request quá chậm. Vì vậy, các SLI quan trọng thường gồm tỷ lệ request hợp lệ thành công và phân phối latency ở ranh giới người dùng.

Nên xem xét:

- Error ratio và burn rate so với SLO.
- p95 hoặc p99 latency theo endpoint hoặc route template.
- Request volume và số lỗi tuyệt đối.
- Timeout, saturation của worker/connections và dependency latency.
- Kết quả nghiệp vụ đầu-cuối nếu response chỉ xác nhận đã tiếp nhận yêu cầu.

Một ví dụ Prometheus minh họa cảnh báo tỷ lệ lỗi cao khi có đủ request. Ngưỡng và metric chỉ là ví dụ, phải thay bằng SLO và instrumentation thực tế:

```yaml
groups:
  - name: checkout-api
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum(rate(http_requests_total{
              service="checkout", outcome="bad"
            }[5m]))
            /
            clamp_min(sum(rate(http_requests_total{
              service="checkout", outcome=~"good|bad"
            }[5m])), 0.000001)
          ) > 0.01
          and
          sum(rate(http_requests_total{
            service="checkout", outcome=~"good|bad"
          }[5m])) > 20
        for: 3m
        labels:
          severity: page
          service: checkout
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
          description: "Error ratio vượt 1% khi lưu lượng lớn hơn 20 request/giây."
```

Điều kiện thứ hai yêu cầu tốc độ request tối thiểu để tránh tỷ lệ dao động ở mẫu nhỏ. Trong PromQL, hai vế được tổng hợp không còn nhãn nên có thể ghép theo cùng chuỗi thời gian rỗng; hãy xác thực biểu thức với phiên bản Prometheus và dữ liệu của môi trường triển khai. Nếu tải bình thường thấp hơn 20 request/giây, ngưỡng này sẽ bỏ sót sự cố và cần thiết kế khác.

Với API có nhiều endpoint, không nên gộp tất cả vào một percentile nếu endpoint có ngân sách thời gian khác nhau. Ví dụ, endpoint đọc cache có thể có SLO latency ngắn, trong khi endpoint tạo báo cáo có thể cho phép thời gian dài hơn. Phân tách theo route template có cardinality kiểm soát, tránh label URL chứa ID động.

## 5. Ngưỡng cho batch và scheduled job

Batch job thường được đánh giá theo lịch chạy và deadline. Một job kéo dài 40 phút có thể bình thường nếu hoàn tất trước 6 giờ sáng; một job chỉ mất 5 phút nhưng bắt đầu trễ khiến dữ liệu không sẵn sàng lúc 7 giờ vẫn là vấn đề.

Các tín hiệu quan trọng:

- **Schedule adherence:** job có bắt đầu đúng thời điểm hoặc trong khoảng cho phép không?
- **Completion status:** job kết thúc thành công hay thất bại?
- **Duration:** thời gian chạy có vượt baseline hoặc deadline không?
- **Freshness:** đầu ra đã sẵn sàng trước thời điểm hệ thống phụ thuộc cần chưa?
- **Output correctness:** số bản ghi, checksum hoặc kiểm tra nghiệp vụ có đạt yêu cầu không?
- **Retry và partial failure:** job có hoàn tất một phần, chạy lặp hoặc tạo dữ liệu trùng không?

Đặt ngưỡng dựa trên deadline đầu ra, không chỉ dựa trên thời lượng trung bình. Ví dụ, pipeline tổng hợp cần dữ liệu trước 06:00. Nếu job thường bắt đầu lúc 04:30 và chạy 45 phút, có thể tạo warning khi chưa bắt đầu sau một khoảng grace period, và page khi dự báo thời gian hoàn tất vượt 06:00 hoặc job thất bại mà không còn đủ thời gian chạy lại.

Với job dài, có thể phát heartbeat theo từng giai đoạn. Missing heartbeat sau thời hạn hợp lý giúp phát hiện job treo, ngay cả khi process vẫn tồn tại. Cần phân biệt job không chạy theo lịch với job chạy nhưng không tạo tiến triển.

## 6. Ngưỡng cho queue worker và hệ thống event-driven

Đối với queue, số lượng message đang chờ (queue depth) chỉ là một phần của bức tranh. Nếu worker có thể xử lý nhanh hơn tốc độ message đến, queue depth cao tạm thời chưa chắc ảnh hưởng. Ngược lại, queue depth thấp nhưng một message cũ bị kẹt có thể làm vi phạm deadline của một giao dịch quan trọng.

Nên theo dõi:

- Queue age hoặc tuổi message cũ nhất.
- Consumer lag và tốc độ tăng lag.
- Throughput đầu vào so với throughput xử lý.
- Completion ratio và thời gian xử lý đầu-cuối.
- Retry rate, poison message và dead-letter queue.
- Số worker hoạt động, thời gian chờ và giới hạn dependency.

Ngưỡng page nên dựa trên deadline công việc sau khi trừ thời gian xử lý backlog và biên an toàn. Với queue dùng để gửi email không khẩn cấp, vài phút trễ có thể phù hợp với ticket. Với queue xử lý xác nhận thanh toán hoặc kiểm soát an toàn, thời gian trễ có thể cần ngắn hơn nhiều.

Nếu worker tự động scale, hãy kiểm tra năng lực downstream trước khi tăng worker. Tăng concurrency có thể làm database, API đối tác hoặc connection pool quá tải. Ngưỡng cần chỉ rõ khi nào scale an toàn, khi nào cần rate limit hoặc chuyển sang xử lý suy giảm.

## 7. Ngưỡng cho streaming và pipeline dữ liệu liên tục

Streaming system thường cần giữ độ trễ xử lý ổn định trong khi lưu lượng có thể thay đổi. Một consumer lag tăng trong thời gian ngắn có thể tự phục hồi khi tải giảm. Tuy nhiên, lag tăng liên tục hoặc một partition bị chậm có thể khiến dữ liệu đến muộn dù throughput tổng thể trông bình thường.

Các tín hiệu nên xem xét:

- Consumer lag theo partition và tổng thể.
- Age of oldest unprocessed event.
- Processing latency và event-time lag.
- Throughput đầu vào/đầu ra.
- Partition skew và consumer rebalance.
- Tỷ lệ late, dropped hoặc duplicate event.
- Freshness của dữ liệu được cung cấp cho downstream.

Không chỉ đặt ngưỡng trên tổng lag. Một partition nóng có thể làm chậm một nhóm khóa trong khi các partition khác vẫn khỏe. Cần phân biệt vấn đề cục bộ với vấn đề toàn cụm và có thể hành động theo partition hoặc nhóm workload.

Với pipeline cung cấp dữ liệu cho dashboard hoặc hệ thống ra quyết định, freshness thường gần với tác động hơn CPU hoặc số record chờ. Nếu dữ liệu phải mới trong vòng 5 phút, cảnh báo nên kích hoạt khi tuổi dữ liệu tiến gần giới hạn sau khi tính thời gian phục hồi.

## 8. Ngưỡng cho database và dịch vụ có trạng thái

Dịch vụ có trạng thái cần bảo vệ tính sẵn sàng, tính nhất quán và khả năng phục hồi. CPU, memory và disk vẫn hữu ích, nhưng một số tín hiệu đặc thù có thể quan trọng hơn:

- Query latency và tỷ lệ query lỗi.
- Connection pool exhaustion và thời gian chờ kết nối.
- Replication lag hoặc replication health.
- Quorum, leader election và trạng thái failover.
- Disk headroom, tốc độ tăng dữ liệu và thời gian tới khi đầy.
- Backup age, backup success và kết quả restore test.
- Transaction conflict, lock wait hoặc deadlock.

Ngưỡng replication lag cần dựa trên yêu cầu đọc dữ liệu mới và khả năng failover. Một lag nhỏ có thể chấp nhận ở replica dùng cho phân tích, nhưng không phù hợp với replica phục vụ luồng cần đọc sau ghi ngay lập tức.

Với dung lượng lưu trữ, hãy tính thời gian tới khi đầy theo tốc độ tăng và thời gian cần mở rộng. Với backup, cảnh báo nên dựa trên thời điểm bản backup hợp lệ gần nhất và mục tiêu RPO/RTO. Một job backup báo thành công nhưng file không thể restore không chứng minh khả năng khôi phục; cần kiểm tra restore định kỳ.

## 9. Ngưỡng cho nền tảng dùng chung và multi-tenant

Một nền tảng phục vụ nhiều tenant cần bảo vệ cả SLO tổng thể lẫn tính công bằng giữa tenant. Metric tổng hợp có thể che giấu một tenant bị ảnh hưởng nặng trong khi đa số tenant vẫn hoạt động bình thường. Ngược lại, một tenant lớn có thể làm metric toàn hệ thống xấu đi dù phần còn lại không gặp vấn đề.

Có thể thiết kế nhiều lớp:

1. **Platform-wide:** availability, latency và saturation của toàn nền tảng.
2. **Tenant cohort:** theo nhóm gói dịch vụ, vùng hoặc loại workload để phát hiện suy giảm có tính hệ thống.
3. **Per-tenant:** quota, error rate hoặc latency của tenant khi có khả năng hành động và có chính sách hỗ trợ tương ứng.

Không nên đưa tenant ID không giới hạn vào mọi metric label nếu số lượng tenant lớn. Có thể dùng nhóm tenant, top offender được tính ở hệ thống phân tích riêng hoặc logs/traces có kiểm soát để điều tra chi tiết. Cần tránh làm lộ dữ liệu giữa các tenant trong thông báo và dashboard.

Ngưỡng quota cần phân biệt mức sử dụng cao nhưng hợp lệ với tình trạng một tenant gây ảnh hưởng tới tenant khác. Ví dụ, khi một tenant dùng hết quota của chính họ, có thể gửi thông báo cho tenant hoặc tạo ticket vận hành. Khi workload của tenant đó làm cạn connection pool dùng chung và làm SLO của các tenant khác suy giảm, đội nền tảng cần page.

## 10. Ngưỡng cho dịch vụ multi-region và edge

Với dịch vụ chạy ở nhiều region, metric tổng hợp có thể che giấu sự cố cục bộ. Một region có thể mất khả năng phục vụ trong khi traffic tự chuyển sang region khác, khiến availability toàn hệ thống vẫn tốt nhưng latency hoặc capacity ở region còn lại bắt đầu xấu đi.

Nên theo dõi cả:

- SLI theo region hoặc edge location có ý nghĩa vận hành.
- Traffic shift và tỷ lệ request bị chuyển vùng.
- Latency, error ratio và saturation sau failover.
- Replication hoặc data freshness giữa các vùng.
- Health check từ nhiều vị trí độc lập.
- Dư địa capacity của vùng dự phòng.

Ngưỡng failover cần tính đến khả năng tiếp nhận tải của vùng đích. Một cảnh báo region down có thể cần page ngay; một cảnh báo capacity sau failover cũng quan trọng vì phần còn lại có thể quá tải nếu nhận toàn bộ traffic. Synthetic checks từ nhiều vùng giúp phân biệt lỗi ứng dụng với lỗi mạng hoặc định tuyến cục bộ.

## 11. Thiết kế cửa sổ và số mẫu theo loại tải

Cửa sổ đánh giá nên phù hợp với nhịp tạo dữ liệu và tốc độ tác động. Một API nhận hàng nghìn request mỗi giây có thể có đủ mẫu trong 1 phút. Một batch job chạy mỗi ngày cần đánh giá theo lịch và deadline, không thể dùng cửa sổ 5 phút như API. Một queue có thể cần theo dõi liên tục queue age nhưng đánh giá xu hướng backlog trong cửa sổ dài hơn.

| Mô hình tải | Cửa sổ thường cần xem xét | Điều kiện bổ sung |
|---|---|---|
| API tải cao, liên tục | Ngắn và trung bình | Error volume, burn rate, latency percentile |
| API tải thấp, không đều | Trung bình hoặc dài | Số mẫu, synthetic check, sự kiện nghiệp vụ |
| Batch theo lịch | Theo mốc lịch, duration và deadline | Grace period, heartbeat, output validation |
| Queue/event-driven | Liên tục cho age; cửa sổ cho throughput/lag | Deadline, retry, dead-letter |
| Streaming | Cửa sổ ngắn và trung bình | Lag theo partition, freshness |
| Database/stateful | Theo tốc độ thay đổi và giới hạn | Headroom, replication, backup/restore |
| Multi-tenant | Tổng thể và cohort | Quota, fairness, phạm vi ảnh hưởng |

Bảng này là điểm bắt đầu để thảo luận. Cửa sổ cuối cùng cần dựa trên dữ liệu, SLO, chu kỳ tải và thời gian phản ứng đã đo. Không nên sao chép các con số từ ví dụ sang môi trường khác mà chưa kiểm thử.

## 12. Quy trình hiệu chỉnh ngưỡng theo dịch vụ

Một quy trình nhất quán giúp tránh việc mỗi đội chọn ngưỡng theo cảm tính:

1. **Mô tả mô hình dịch vụ:** API, batch, queue, streaming, stateful, multi-tenant hay multi-region; ghi rõ các luồng đồng bộ và bất đồng bộ.
2. **Xác định hành vi cần bảo vệ:** người dùng hoặc hệ thống phụ thuộc cần kết quả gì và trong thời gian bao lâu?
3. **Chọn SLI chính:** success, latency, completion, freshness, correctness hoặc availability; xác định nguồn và mẫu số.
4. **Phân tích tải:** lưu lượng thấp/cao, mùa vụ, burst, số tenant, partition, replica và giới hạn capacity.
5. **Định nghĩa tác động:** số người dùng, giao dịch, dữ liệu hoặc vùng bị ảnh hưởng; phân biệt triệu chứng với nguyên nhân.
6. **Chọn ngưỡng và cửa sổ:** kết hợp SLO, burn rate, số mẫu tối thiểu, deadline và tốc độ suy giảm.
7. **Tính thời gian phản ứng:** phát hiện, thông báo, xác nhận, giảm thiểu và biên an toàn.
8. **Định tuyến và runbook:** xác định owner, severity, hành động, tuyến dự phòng và điều kiện escalation.
9. **Kiểm thử theo profile tải:** tải bình thường, cao điểm, thấp điểm, burst, batch, mất telemetry và dependency failure.
10. **Theo dõi sau triển khai:** false positive, false negative, detection delay, alert flapping và kết quả hành động.

Mỗi ngưỡng cần có người sở hữu và lý do lựa chọn. Khi dịch vụ đổi kiến trúc, SLO, mô hình tải hoặc khả năng mở rộng, phải xem lại metric và cửa sổ. Một ngưỡng từng phù hợp ở 10 replica có thể không còn phản ánh đúng khi dịch vụ chạy ở 200 replica hoặc chuyển sang queue-based processing.

## 13. Ví dụ tổng hợp: cùng một chỉ số, ngưỡng khác theo dịch vụ

Giả sử ba dịch vụ đều theo dõi CPU utilization:

| Dịch vụ | CPU tăng có thể là bình thường khi | Tín hiệu cần nâng mức cảnh báo |
|---|---|---|
| API tương tác | Traffic tăng nhưng latency và error ratio vẫn trong SLO, autoscaling còn dư địa | CPU throttling, p95 vượt SLO, timeout tăng và không còn capacity |
| Batch job | Giai đoạn transform/aggregate đang chạy theo lịch và vẫn kịp deadline | Job tiến gần deadline, throughput giảm, heartbeat mất hoặc output không hoàn chỉnh |
| Queue worker | Backlog tăng tạm thời nhưng queue age vẫn thấp và tốc độ xử lý đang bắt kịp | Queue age tiến gần deadline, consumer lag tăng kéo dài, dead-letter tăng |

CPU là cùng một metric nhưng ý nghĩa phụ thuộc vào cách dịch vụ sử dụng tài nguyên và kết quả cần bảo vệ. Vì vậy, dashboard có thể hiển thị cùng metric cho nhiều dịch vụ, nhưng alert rule phải dựa trên SLI, profile tải và hành động phù hợp với từng loại.

## 14. Kiểm chứng và duy trì ngưỡng

Trước khi đưa cảnh báo vào lịch trực, hãy thử với các profile đại diện:

- **Tải thấp:** một vài lỗi, không có request, synthetic check thất bại.
- **Tải bình thường:** traffic và tài nguyên biến động theo baseline.
- **Tải cao:** traffic tăng nhanh, autoscaling và dependency đạt giới hạn.
- **Burst:** tải tăng đột ngột rồi giảm nhanh.
- **Batch hoặc backlog:** job kéo dài, worker chậm, retry và dead-letter tăng.
- **Mất telemetry:** scrape lỗi, heartbeat mất hoặc dữ liệu đến trễ.
- **Lỗi theo phạm vi:** một tenant, partition, region hoặc endpoint bị ảnh hưởng.

Xác nhận alert firing đúng lúc, resolved khi điều kiện phục hồi, định tuyến tới đúng owner và runbook chỉ dẫn được hành động. Với hành động tự động, kiểm tra giới hạn scale, cooldown, điều kiện rollback và nguy cơ gây quá tải dependency.

Sau khi vận hành, so sánh timeline sự cố với thời điểm vượt ngưỡng, thời điểm page, lúc xác nhận và lúc phục hồi SLI. Nếu cảnh báo quá nhạy ở tải thấp, xem lại số mẫu và synthetic check. Nếu cảnh báo quá muộn ở tải cao, xem lại cửa sổ, burn rate và error volume. Nếu batch job thường hoàn tất sát deadline, cần điều chỉnh capacity hoặc lịch chạy thay vì chỉ tăng ngưỡng duration.

Ngưỡng tốt là ngưỡng phản ánh đúng cách dịch vụ hoạt động và cho đội vận hành đủ thời gian bảo vệ kết quả mà người dùng phụ thuộc. Điều chỉnh theo loại dịch vụ và quy mô tải giúp cảnh báo có ý nghĩa hơn, giảm nhiễu và giữ được khả năng phát hiện sự cố trong những điều kiện khác nhau.
