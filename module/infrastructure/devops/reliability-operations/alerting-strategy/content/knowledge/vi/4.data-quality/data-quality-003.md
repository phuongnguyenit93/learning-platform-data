# Phát hiện dữ liệu cũ, gián đoạn thu thập và độ trễ tiếp nhận

Một hệ thống cảnh báo chỉ đáng tin cậy khi dữ liệu dùng để đánh giá cảnh báo còn mới, được thu thập liên tục và đến nơi xử lý trong thời gian cho phép. Khi telemetry bị cũ hoặc pipeline bị gián đoạn, rule có thể tiếp tục hiển thị trạng thái bình thường dù dịch vụ đã gặp sự cố. Ngược lại, dữ liệu đến muộn hoặc được phát lại có thể khiến cảnh báo xuất hiện sai thời điểm, lặp lại hoặc mô tả một tình trạng đã kết thúc.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, chất lượng dữ liệu là điều kiện nền để thiết kế cảnh báo có thể hành động dựa trên sức khỏe dịch vụ, SLO và tác động tới người dùng. Bài này tập trung vào ba vấn đề thường gặp: dữ liệu cũ, gián đoạn thu thập và độ trễ tiếp nhận. Mục tiêu là giúp người vận hành nhận biết nơi dữ liệu bị chậm hoặc mất, đặt ngưỡng theo yêu cầu dịch vụ và định tuyến thông báo đến đúng người để xử lý.

## 1. Phân biệt ba vấn đề dữ liệu

Ba hiện tượng này có liên quan nhưng không giống nhau. Nếu dùng chung một cảnh báo hoặc chỉ nhìn vào số lượng bản ghi, đội trực có thể bỏ sót nguyên nhân.

| Hiện tượng | Ý nghĩa | Ví dụ | Rủi ro đối với cảnh báo |
|---|---|---|---|
| Dữ liệu cũ (stale data) | Giá trị mới nhất không phản ánh trạng thái hiện tại hoặc đã quá thời hạn cho phép | Heartbeat cuối cùng của dịch vụ đã cách đây 15 phút | Rule đánh giá một trạng thái cũ như thể nó vẫn còn đúng |
| Gián đoạn thu thập (collection gap) | Một hoặc nhiều bước lấy dữ liệu không còn nhận được mẫu mới | Exporter không phản hồi, scrape thất bại hoặc collector ngừng chạy | Không có dữ liệu để phát hiện sự cố; “không có cảnh báo” bị hiểu nhầm là khỏe mạnh |
| Độ trễ tiếp nhận (ingestion lag) | Dữ liệu đã được tạo nhưng mất quá nhiều thời gian mới đến hệ thống đích hoặc có thể truy vấn | Sự kiện được tạo lúc 10:00 nhưng chỉ truy vấn được lúc 10:12 | Cảnh báo đến muộn, số liệu theo thời gian thực bị sai lệch |

Ví dụ: ứng dụng vẫn xuất metrics mỗi phút, nhưng một collector chuyển tiếp dữ liệu đang tồn đọng trong hàng đợi 20 phút. Đây là ingestion lag dù scrape có thể thành công. Một trường hợp khác là collector không gửi được mẫu mới và dashboard tiếp tục hiển thị điểm dữ liệu cuối cùng; đây là collection gap kèm dữ liệu cũ. Cần đo từng hiện tượng bằng tín hiệu phù hợp.

## 2. Mô hình thời gian của một luồng dữ liệu

Để phát hiện dữ liệu cũ và đến muộn, cần biết ít nhất hai mốc thời gian:

- **Event time:** thời điểm sự kiện thực sự xảy ra tại nguồn.
- **Ingestion time:** thời điểm hệ thống tiếp nhận sự kiện vào pipeline hoặc kho dữ liệu.

Trong pipeline nhiều chặng, có thể bổ sung thời điểm nhận tại collector, thời điểm xử lý xong và thời điểm dữ liệu sẵn sàng truy vấn. Mỗi mốc giúp khoanh vùng nơi phát sinh chậm trễ.

Hai phép đo quan trọng:

\[
\text{Ingestion latency} = \text{ingestion time} - \text{event time}
\]

\[
\text{Data age} = \text{current time} - \text{latest event time}
\]

Ingestion latency cho biết một sự kiện mất bao lâu để đi vào hệ thống. Data age cho biết dữ liệu mới nhất hiện có đã cũ đến mức nào. Hai phép đo trả lời hai câu hỏi khác nhau: một bản ghi có thể được tiếp nhận rất nhanh nhưng nguồn đã ngừng phát sự kiện; hoặc nguồn vẫn phát đều nhưng pipeline tiếp nhận đang bị chậm.

Ví dụ, một sự kiện phát sinh lúc 10:00 và được tiếp nhận lúc 10:02 có ingestion latency là 2 phút. Nếu lúc 10:10 sự kiện mới nhất vẫn là sự kiện lúc 10:00, data age là 10 phút. Nếu ứng dụng vốn không phát sinh nghiệp vụ trong khoảng đó, cần heartbeat hoặc tín hiệu hoạt động độc lập để phân biệt trạng thái yên lặng hợp lệ với pipeline bị kẹt.

### Đồng hồ và thứ tự sự kiện

Phép đo dựa trên timestamp chỉ đáng tin khi đồng hồ của nguồn và các thành phần pipeline được đồng bộ. Clock skew có thể làm event time nằm trong tương lai hoặc quá khứ, khiến latency âm hoặc phình lớn bất thường. Nên:

- Đồng bộ đồng hồ máy chủ bằng cơ chế thời gian chuẩn của nền tảng.
- Lưu timestamp theo UTC và giữ rõ đơn vị (giây, mili giây hoặc micro giây).
- Theo dõi sự kiện có timestamp tương lai vượt sai số cho phép.
- Phân biệt sự kiện đến muộn hợp lệ với sự kiện sai thứ tự.
- Không ghi đè event time bằng ingestion time nếu cần đo độ trễ đầu cuối.

## 3. Xác định kỳ vọng freshness theo loại nguồn

Không có một ngưỡng tuổi dữ liệu áp dụng cho mọi nguồn. Dữ liệu metrics của dịch vụ có thể cần cập nhật mỗi phút; dữ liệu batch chỉ dự kiến xuất hiện sau một lịch chạy; sự kiện nghiệp vụ có thể không phát sinh liên tục. Ngưỡng phải xuất phát từ cadence và yêu cầu sử dụng dữ liệu.

| Loại dữ liệu | Cách xác định kỳ vọng | Ví dụ minh họa |
|---|---|---|
| Metrics vận hành | Chu kỳ scrape hoặc chu kỳ cập nhật của exporter cộng khoảng dung sai | Scrape mỗi 30 giây, cho phép tối đa 2 phút không có mẫu |
| Heartbeat | Chu kỳ phát heartbeat cộng số chu kỳ mất cho phép | Gửi mỗi phút, cảnh báo khi quá 3 phút không có heartbeat mới |
| Stream/event | Độ trễ event-to-ingestion và tuổi của bản ghi cũ nhất còn chờ | 95% sự kiện có thể truy vấn trong 2 phút; bản ghi chờ lâu nhất không quá 5 phút |
| Batch | Lịch hoàn thành dự kiến, thời gian chạy thông thường và grace period | Báo cáo ngày phải sẵn sàng trước 02:15 UTC |
| Synthetic check | Chu kỳ chạy kiểm tra và số lần thất bại liên tiếp | Kiểm tra mỗi phút, báo khi thất bại liên tục trong 3 lần |

Nên ghi rõ freshness objective cho từng nguồn: nguồn nào phải cập nhật, chu kỳ dự kiến, độ trễ tối đa, thời gian grace, lịch nghỉ hoặc khoảng không có dữ liệu hợp lệ. Nếu chỉ dùng một ngưỡng chung, batch có lịch theo ngày có thể bị báo động liên tục trong 23 giờ còn lại, trong khi pipeline stream bị trễ nhiều phút lại không được phát hiện.

### Từ cadence đến ngưỡng cảnh báo

Với nguồn có chu kỳ đều, có thể ước lượng ngưỡng cảnh báo bằng:

\[
\text{Freshness threshold} = \text{expected interval} + \text{grace period}
\]

Grace period cần tính đến biến động mạng, scrape, thời gian xử lý và độ lệch đồng hồ. Với batch, ngưỡng nên được tính từ thời điểm đến hạn thay vì từ lần cập nhật cuối cùng một cách máy móc. Với stream, nên xem xét phân vị độ trễ thường gặp, mức cam kết và tuổi của bản ghi cũ nhất đang chờ xử lý.

Không nên chọn ngưỡng chỉ dựa trên dữ liệu trung bình. Phân vị p95 hoặc p99 của ingestion latency trong điều kiện bình thường giúp hiểu độ trễ đuôi, nhưng ngưỡng cuối cùng còn phải dựa trên mức trễ mà người dùng hoặc SLO có thể chấp nhận. Nếu pipeline thường xuyên sát ngưỡng, cần tìm nguyên nhân năng lực thay vì tăng ngưỡng để che vấn đề.

## 4. Phát hiện dữ liệu cũ

Dữ liệu cũ có thể xuất hiện theo hai cách:

1. **Mẫu không còn được cập nhật:** metric hoặc heartbeat không xuất hiện trong khoảng thời gian dự kiến.
2. **Mẫu vẫn được gửi nhưng giá trị nghiệp vụ không đổi:** exporter vẫn scrape thành công, nhưng timestamp của lần xử lý hoặc sự kiện mới nhất đã quá cũ.

Phân biệt hai trường hợp này rất quan trọng. Một target vẫn được scrape không chứng minh dữ liệu nghiệp vụ bên trong nó đang mới. Ví dụ, exporter có thể trả về cùng giá trị `last_success_timestamp` trong nhiều giờ dù tiến trình scrape vẫn hoạt động bình thường.

### Đo tuổi sự kiện mới nhất

Nếu nguồn cung cấp metric là timestamp Unix của lần xử lý thành công cuối cùng, có thể tính tuổi của sự kiện bằng thời gian hiện tại trừ giá trị timestamp đó. Ví dụ PromQL:

```promql
time() - checkout_last_success_timestamp_seconds{environment="production"} > 600
```

Điều kiện trên chọn dịch vụ có lần xử lý thành công gần nhất cách hiện tại hơn 600 giây. Giá trị 600 giây chỉ là ví dụ; cần thay bằng freshness objective đã thống nhất. Nên bổ sung nhãn `service`, `team` và `environment` để thông báo có thể định tuyến và điều tra.

Một rule minh họa:

```yaml
groups:
  - name: telemetry-freshness
    rules:
      - alert: CheckoutDataStale
        expr: |
          time() - checkout_last_success_timestamp_seconds{
            environment="production"
          } > 600
        for: 2m
        labels:
          severity: ticket
          team: checkout
        annotations:
          summary: "Dữ liệu checkout đã cũ"
          description: "Lần xử lý thành công gần nhất đã quá 10 phút."
          runbook_url: "https://runbooks.example/telemetry/freshness"
```

Trong ví dụ, `for: 2m` yêu cầu điều kiện tồn tại liên tục thêm 2 phút trước khi alert firing. Cần xác minh metric thực sự mang timestamp của lần xử lý thành công, chứ không phải timestamp scrape hoặc thời điểm exporter đọc metric. Nếu metric biến mất hoàn toàn, biểu thức này không tạo ra chuỗi kết quả để cảnh báo; phải có rule riêng phát hiện dữ liệu không tồn tại.

### Phát hiện metric hoặc heartbeat không còn xuất hiện

Với Prometheus, `absent_over_time` có thể phát hiện không có mẫu nào trong một cửa sổ thời gian:

```promql
absent_over_time(
  checkout_pipeline_heartbeat_timestamp_seconds{
    environment="production"
  }[10m]
)
```

Nếu dùng `for: 2m` cho rule này, alert chỉ firing sau khi cửa sổ 10 phút không có mẫu và điều kiện tiếp tục tồn tại thêm 2 phút. Cần tính cả hai khoảng thời gian khi xác định mục tiêu phát hiện. Metric và label trong ví dụ phải được thay bằng heartbeat thực tế của hệ thống.

Với metric có giá trị timestamp nhưng vẫn được scrape đều, dùng phép đo tuổi giá trị như phần trước. Với metric biến mất khỏi tập dữ liệu, dùng phép kiểm tra absence hoặc đối chiếu inventory nguồn kỳ vọng. Không được diễn giải kết quả rỗng như giá trị bằng không.

## 5. Phát hiện gián đoạn thu thập

Collection gap có thể xảy ra ở nhiều tầng: ứng dụng không xuất metric, exporter ngừng hoạt động, service discovery không tìm thấy target, mạng chặn scrape, collector bị dừng hoặc cấu hình scrape sai. Cần có tín hiệu cho từng điểm quan trọng để người trực phân biệt lỗi ở nguồn với lỗi trên đường thu thập.

### Kiểm tra trạng thái scrape

Trong Prometheus, metric `up` thể hiện kết quả scrape gần nhất cho target. Giá trị 0 nghĩa là lần scrape gần nhất thất bại; có thể cảnh báo như sau:

```yaml
groups:
  - name: scrape-health
    rules:
      - alert: ScrapeTargetDown
        expr: up{job="checkout-exporter", environment="production"} == 0
        for: 3m
        labels:
          severity: page
          team: platform-observability
        annotations:
          summary: "Không scrape được checkout exporter"
          description: "Target đã thất bại liên tục trong ít nhất 3 phút."
```

Rule này chỉ phát hiện target đã được Prometheus nhận diện nhưng scrape thất bại. Nếu target biến mất khỏi service discovery, chuỗi `up` cũng có thể biến mất; cần giám sát số target kỳ vọng, inventory hoặc một rule absence riêng. Việc phát hiện một target biến mất phải dựa trên danh sách target dự kiến, tránh báo nhầm khi target được gỡ có chủ đích.

### Theo dõi heartbeat độc lập

Heartbeat nên phát ra theo chu kỳ ngay cả khi không có giao dịch nghiệp vụ. Điều đó giúp phân biệt “không có hoạt động hợp lệ” với “nguồn hoặc pipeline đã ngừng hoạt động”. Heartbeat nên đi qua các thành phần quan trọng của đường thu thập, hoặc được quan sát từ một hệ thống độc lập để tránh cùng một lỗi làm mất cả dữ liệu lẫn cảnh báo.

Không nên chỉ dùng metric `up` để chứng minh chất lượng dữ liệu. `up == 1` chỉ cho biết Prometheus scrape endpoint thành công; nó không chứng minh metric nghiệp vụ có mẫu mới, dữ liệu không bị sai timestamp hay pipeline phía sau đã nhận được dữ liệu.

### Phát hiện mất dữ liệu theo inventory

Với hệ thống có nhiều dịch vụ, cluster hoặc tenant, nên duy trì tập nguồn kỳ vọng. Đối chiếu nguồn đang phát dữ liệu với inventory giúp phát hiện trường hợp một nguồn mất hoàn toàn và không còn chuỗi metric để tự cảnh báo. Inventory cần phản ánh trạng thái triển khai, vòng đời dịch vụ và khoảng bảo trì để tránh cảnh báo cho nguồn đã ngừng hợp lệ.

## 6. Phát hiện độ trễ tiếp nhận trong pipeline

Ingestion lag là khoảng thời gian từ khi sự kiện được tạo đến khi nó sẵn sàng ở nơi tiêu thụ. Độ trễ có thể phát sinh khi mạng chậm, hàng đợi tăng, consumer thiếu năng lực, processor bị nghẽn, retry kéo dài hoặc kho dữ liệu không ghi kịp.

Một pipeline có thể được chia thành các điểm đo:

```mermaid
flowchart LR
    A[Producer<br/>event time] --> B[Collector<br/>received time]
    B --> C[Queue<br/>oldest event age]
    C --> D[Processor<br/>processed time]
    D --> E[Storage<br/>ingestion time]
    E --> F[Query/API<br/>available time]
```

Nên đo độ trễ tại từng chặng và độ trễ đầu cuối. Nếu chỉ đo thời gian ghi vào storage, có thể không biết sự kiện đã nằm trong collector hoặc queue bao lâu trước đó. Nếu có thể, gắn correlation ID hoặc một mã sự kiện thử nghiệm để đối chiếu thời điểm phát, nhận, xử lý và truy vấn.

### Đo tuổi của dữ liệu đang chờ

Số lượng bản ghi trong queue hữu ích nhưng không phải lúc nào cũng phản ánh thời gian chờ. Một queue có một triệu bản ghi có thể được xử lý nhanh nếu năng lực cao; một queue chỉ có vài bản ghi vẫn có thể chứa một bản ghi quan trọng bị kẹt nhiều giờ. Vì vậy nên theo dõi:

- Queue depth hoặc số lượng bản ghi chờ.
- Tuổi của bản ghi cũ nhất chưa được xử lý.
- Tốc độ vào và tốc độ ra của queue.
- Consumer lag theo partition hoặc shard nếu hệ thống có phân vùng.
- Tỷ lệ retry, lỗi xử lý, dead-letter và thời gian ghi vào storage.

Ví dụ rule dựa trên tuổi bản ghi cũ nhất:

```yaml
groups:
  - name: ingestion-lag
    rules:
      - alert: EventIngestionLagHigh
        expr: |
          pipeline_oldest_unprocessed_event_age_seconds{
            pipeline="orders", environment="production"
          } > 300
        for: 5m
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Pipeline orders đang tiếp nhận sự kiện chậm"
          description: "Bản ghi chờ lâu nhất đã quá 5 phút."
          runbook_url: "https://runbooks.example/pipelines/orders-lag"
```

Metric `pipeline_oldest_unprocessed_event_age_seconds` là tên minh họa cho metric do pipeline xuất ra. Hệ thống thực tế có thể cung cấp consumer lag theo offset hoặc watermark; cần chuyển đổi thành tuổi sự kiện hoặc đo event-to-ingestion latency để đặt ngưỡng có ý nghĩa. `for: 5m` giúp tránh page do một đợt chậm ngắn, nhưng phải được điều chỉnh theo freshness objective.

### Phân biệt backlog và nguồn không phát dữ liệu

Nếu queue depth bằng không, pipeline có thể đang khỏe mạnh hoặc producer đã ngừng gửi. Nếu queue depth tăng, có thể producer đang gửi nhiều hơn năng lực xử lý hoặc consumer bị lỗi. Do đó, hãy đọc queue depth cùng heartbeat, throughput đầu vào, throughput đầu ra và tuổi bản ghi cũ nhất.

| Quan sát | Diễn giải có thể có | Hướng điều tra |
|---|---|---|
| Input giảm về 0, output giảm về 0, heartbeat mất | Nguồn hoặc đường thu thập bị gián đoạn | Kiểm tra producer, scrape và kết nối |
| Input tăng, output thấp, queue tăng | Consumer hoặc processor không theo kịp | Kiểm tra consumer, lỗi xử lý và năng lực |
| Input và output đều bình thường nhưng event age cao | Sự kiện đến trễ từ nguồn hoặc timestamp sai | Kiểm tra event time, clock skew và upstream |
| Queue thấp nhưng oldest age cao | Có thể một partition hoặc bản ghi bị kẹt | Kiểm tra theo partition, retry và dead-letter |
| Storage nhận nhanh nhưng query thấy dữ liệu muộn | Chậm ở indexing, compaction hoặc lớp truy vấn | Kiểm tra thời điểm available và độ trễ đọc |

## 7. Chọn mức cảnh báo theo tác động và SLO

Không phải mọi trường hợp dữ liệu cũ đều cần page. Severity cần phản ánh việc dữ liệu chậm có ảnh hưởng tới người dùng hoặc quyết định vận hành trong thời gian nào.

| Mức | Ví dụ | Phản hồi phù hợp |
|---|---|---|
| `page` | Telemetry cần cho phát hiện sự cố production đã mất; pipeline quan trọng trễ đến mức che khuất SLO hoặc giao dịch | Đánh thức đội on-call và kiểm tra ngay đường thu thập/tiếp nhận |
| `ticket` | Dữ liệu báo cáo hoặc pipeline ít khẩn cấp vượt freshness objective nhưng chưa gây tác động tức thời | Tạo việc cho đội sở hữu, theo dõi thời hạn khôi phục |
| `info` | Độ trễ tăng nhẹ trong giới hạn hoặc một nguồn batch chưa đến giờ dự kiến | Ghi nhận hoặc theo dõi xu hướng |

Nếu dữ liệu là đầu vào của alert khác, mất dữ liệu có thể làm giảm khả năng phát hiện toàn hệ thống. Một collection gap ở pipeline giám sát production có thể cần severity cao hơn một batch báo cáo nội bộ bị trễ. Cần xác định dependency và tác động trước khi đặt severity.

### Kết nối với SLO dữ liệu

Có thể định nghĩa mục tiêu freshness theo tỷ lệ sự kiện đến đích trong một giới hạn thời gian. Ví dụ: 99% sự kiện production phải sẵn sàng truy vấn trong vòng 2 phút kể từ event time. Từ mục tiêu này, theo dõi:

- Tỷ lệ sự kiện đáp ứng freshness objective.
- p50, p95 và p99 của ingestion latency.
- Tuổi của dữ liệu mới nhất và bản ghi cũ nhất còn chờ.
- Thời gian pipeline ở trạng thái không có heartbeat hoặc không có tiến triển.

Alert nên kích hoạt trước khi vi phạm SLO kéo dài đến mức không thể phục hồi trong cửa sổ mục tiêu. Với mục tiêu theo tỷ lệ, có thể dùng burn rate hoặc cửa sổ ngắn/dài để phát hiện cả sự cố nghiêm trọng lẫn xu hướng suy giảm. Ngưỡng phải tính đến lưu lượng và cách tính mẫu; không nên để một nguồn ít sự kiện làm sai lệch tỷ lệ toàn pipeline.

## 8. Giảm nhiễu và định tuyến cảnh báo chất lượng dữ liệu

Một pipeline lớn có thể có nhiều source, topic, partition, collector và consumer. Khi một collector trung tâm dừng, hàng trăm nguồn phía sau có thể đồng thời báo stale hoặc missing. Nếu gửi từng alert riêng lẻ, người trực khó nhận ra nguyên nhân gốc.

Để giảm nhiễu:

- Group theo `pipeline`, `environment`, `region` hoặc thành phần chịu trách nhiệm chung.
- Giữ nhãn `source` hoặc `partition` ở mức đủ chi tiết để điều tra nhưng không tạo cardinality không kiểm soát.
- Deduplicate các lần gửi lại cùng một trạng thái lỗi.
- Inhibit alert thứ cấp khi đã có alert gốc xác nhận thành phần trung tâm ngừng hoạt động, với điều kiện so khớp đủ chặt.
- Không ức chế cảnh báo về tác động người dùng hoặc SLO chỉ vì một cảnh báo hạ tầng đang firing.
- Dùng silence có thời hạn cho bảo trì đã lên lịch; không silence kéo dài để che pipeline thường xuyên lỗi.

Nhãn định tuyến nên xác định rõ `team`, `pipeline`, `environment` và `severity`. Nếu collection agent do platform team quản lý nhưng pipeline nghiệp vụ do data team sở hữu, cần quy định ai nhận alert đầu tiên và khi nào chuyển cấp. Receiver phải có fallback khi thiếu nhãn hoặc khi đội sở hữu chưa được khai báo.

## 9. Runbook xử lý dữ liệu cũ hoặc đến muộn

Runbook nên giúp người trực xác định vấn đề nằm ở nguồn, khâu thu thập, queue, xử lý hay lưu trữ. Trình tự dưới đây là khung điều tra; lệnh và hành động cụ thể cần theo công cụ cũng như quyền hạn của môi trường.

1. **Xác nhận phạm vi:** kiểm tra alert name, source, pipeline, environment, region và thời điểm bắt đầu.
2. **Kiểm tra tín hiệu nguồn:** xem heartbeat, timestamp sự kiện mới nhất, throughput và trạng thái ứng dụng hoặc exporter.
3. **Kiểm tra thu thập:** xem scrape success, collector health, lỗi kết nối, retry và service discovery.
4. **Kiểm tra hàng đợi:** xem queue depth, oldest event age, consumer lag, partition bị kẹt và dead-letter.
5. **Kiểm tra xử lý/lưu trữ:** so sánh thời điểm nhận, xử lý, ghi và truy vấn; tìm lỗi processor hoặc indexing.
6. **Khoanh vùng thay đổi:** đối chiếu triển khai, thay đổi cấu hình, tăng tải, quota, credential hoặc sự cố mạng.
7. **Khôi phục có kiểm soát:** thực hiện hành động được phép như khôi phục collector, điều chỉnh consumer hoặc xử lý dead-letter theo quy trình; tránh bỏ dữ liệu hoặc phát lại không kiểm soát.
8. **Xác minh:** xác nhận heartbeat trở lại, backlog giảm, event age nằm trong mục tiêu và dữ liệu mới truy vấn được.
9. **Đóng và ghi nhận:** cập nhật incident, thời điểm phục hồi, phạm vi dữ liệu bị ảnh hưởng và việc cần làm để ngăn tái diễn.

Không nên chỉ đóng alert khi queue depth giảm. Cần kiểm tra dữ liệu đã đến đúng nơi tiêu thụ và không có khoảng trống hoặc trùng lặp ngoài chính sách. Nếu pipeline hỗ trợ replay, phải xác định cách xử lý idempotency và thứ tự sự kiện trước khi phát lại.

## 10. Kiểm thử khả năng phát hiện dữ liệu cũ và ingestion lag

Kiểm thử phải chứng minh hệ thống phát hiện đúng tình huống và không báo nhầm khi nguồn hợp lệ không có sự kiện mới. Có thể dùng staging, dữ liệu giả lập hoặc receiver thử nghiệm để tránh tạo sự cố thật trên production.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Ngừng phát heartbeat | Alert stale/missing firing sau ngưỡng đã định | Thời gian phát hiện và nhãn nguồn |
| Exporter vẫn scrape nhưng last-success timestamp đứng yên | Alert phát hiện dữ liệu nghiệp vụ cũ | Không nhầm timestamp scrape với timestamp sự kiện |
| Scrape target trả lỗi | Alert collection failure firing | `up` hoặc tín hiệu tương đương và route đúng |
| Target biến mất khỏi discovery | Inventory/absence alert phát hiện nguồn mất | Không báo nhầm target đã được gỡ hợp lệ |
| Tạm dừng consumer | Oldest event age hoặc consumer lag tăng | Alert đúng pipeline/partition và severity |
| Tăng độ trễ giữa event và ingestion | Ingestion latency vượt objective | Đo đúng hai mốc event time và ingestion time |
| Đồng hồ nguồn lệch | Cảnh báo clock skew hoặc dữ liệu timestamp bất thường | Không tạo latency âm hoặc dương giả |
| Batch chưa đến lịch | Không phát cảnh báo sớm | Lịch chạy và grace period được áp dụng |
| Pipeline phục hồi | Alert resolved và số liệu freshness trở lại mục tiêu | Backlog, dữ liệu truy vấn và thông báo resolved |

Một phép thử đầu cuối hữu ích là phát một sự kiện canary có mã nhận diện riêng, ghi thời điểm phát, rồi kiểm tra khi nào nó xuất hiện ở hệ thống truy vấn. Phép thử này xác nhận cả đường đi của dữ liệu, kể cả khi từng metric thành phần vẫn báo khỏe. Canary phải được lọc hoặc gắn nhãn rõ để không làm sai số liệu nghiệp vụ.

Nên kiểm tra cả trường hợp không có hoạt động nghiệp vụ hợp lệ. Nếu không có request trong một khoảng thời gian, pipeline vẫn có thể khỏe mạnh khi heartbeat và scrape hoạt động. Ngược lại, heartbeat vẫn chạy nhưng event time không tiến triển có thể cho thấy producer hoặc luồng nghiệp vụ bị kẹt. Hai tín hiệu cần được diễn giải cùng nhau.

## 11. Chỉ số theo dõi chất lượng dữ liệu

Đội vận hành nên theo dõi một tập chỉ số đủ để nhận biết sự cố, xác định nơi bị chậm và đánh giá xu hướng.

| Chỉ số | Ý nghĩa | Dùng để phát hiện |
|---|---|---|
| Source heartbeat age | Tuổi heartbeat mới nhất từ nguồn | Nguồn hoặc đường thu thập ngừng tiến triển |
| Scrape success rate | Tỷ lệ scrape thành công | Exporter, mạng hoặc cấu hình scrape lỗi |
| Collection gap duration | Thời gian không nhận được mẫu | Gián đoạn thu thập |
| Event-to-ingestion latency | Thời gian từ event time đến ingestion time | Dữ liệu đến muộn |
| Oldest unprocessed event age | Tuổi sự kiện cũ nhất còn chờ | Backlog hoặc partition bị kẹt |
| Queue depth and throughput | Lượng chờ và tốc độ vào/ra | Consumer không theo kịp producer |
| Freshness objective compliance | Tỷ lệ dữ liệu sẵn sàng trong thời hạn | Mức đáp ứng SLO dữ liệu |
| Canary end-to-end latency | Thời gian sự kiện thử nghiệm đến nơi truy vấn | Độ tin cậy toàn đường truyền |

Không nên tối ưu một chỉ số riêng lẻ. Queue depth thấp không chứng minh freshness tốt; scrape success cao không chứng minh dữ liệu nghiệp vụ mới; ingestion latency thấp không chứng minh nguồn vẫn phát dữ liệu. Cần đọc các chỉ số cùng bối cảnh và xác định rõ ranh giới đo.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng `up == 1` làm bằng chứng dữ liệu mới | Scrape thành công nhưng giá trị nghiệp vụ có thể cũ | Theo dõi timestamp của lần xử lý/sự kiện mới nhất |
| Coi không có mẫu là giá trị 0 | Sự cố thu thập bị che khuất | Có alert absence và heartbeat riêng |
| Chỉ đo queue depth | Không phát hiện một bản ghi bị kẹt lâu | Đo oldest event age và lag theo partition |
| Dùng ingestion time thay event time | Không thấy thời gian sự kiện chờ trước khi tiếp nhận | Lưu cả hai timestamp và đo chênh lệch |
| Dùng một freshness threshold cho mọi nguồn | Batch hoặc stream bị báo sai | Xác định cadence và SLA riêng từng nguồn |
| Không đồng bộ đồng hồ | Latency âm hoặc tăng giả | Đồng bộ thời gian và cảnh báo clock skew |
| Không có inventory nguồn kỳ vọng | Target biến mất mà không tạo alert | Đối chiếu nguồn đang hoạt động với inventory |
| Alert cho từng partition mà không grouping | Bão thông báo khi một consumer lỗi | Group theo pipeline/cluster và giữ ngữ cảnh partition |
| Chỉ kiểm tra metric nội bộ | Không phát hiện lỗi ở đường truy vấn cuối | Dùng canary end-to-end độc lập |

## 13. Checklist trước khi đưa cảnh báo chất lượng dữ liệu vào vận hành

- [ ] Nguồn dữ liệu, owner, môi trường và cadence dự kiến đã được xác định.
- [ ] Phân biệt event time, ingestion time và thời điểm dữ liệu sẵn sàng truy vấn.
- [ ] Freshness objective hoặc lịch batch có ngưỡng và grace period rõ ràng.
- [ ] Có tín hiệu phát hiện dữ liệu cũ ngay cả khi scrape vẫn thành công.
- [ ] Có cách phát hiện collection gap và target biến mất khỏi inventory.
- [ ] Có phép đo ingestion latency, oldest event age hoặc consumer lag phù hợp.
- [ ] Có xử lý no data, nguồn yên lặng hợp lệ, timestamp sai và clock skew.
- [ ] Severity gắn với tác động tới người dùng, SLO hoặc năng lực phát hiện sự cố.
- [ ] Grouping, deduplication, inhibition và routing đã được kiểm thử.
- [ ] Runbook hướng dẫn điều tra theo từng chặng và xác minh phục hồi.
- [ ] Đã thử tình huống mất heartbeat, scrape lỗi, backlog tăng, batch trễ và pipeline phục hồi.
- [ ] Có canary hoặc cơ chế kiểm tra end-to-end khi phù hợp.

Một cảnh báo chất lượng dữ liệu đạt yêu cầu khi nó phân biệt được dữ liệu mới với dữ liệu cũ, phát hiện được nguồn hoặc pipeline ngừng tiến triển, đo được độ trễ đến nơi tiêu thụ và đưa thông tin đến đúng đội. Khi các phép đo thời gian, freshness objective, heartbeat và kiểm thử đầu cuối được thiết kế nhất quán, đội vận hành có thể tin cậy hơn vào những quyết định được đưa ra từ telemetry.
