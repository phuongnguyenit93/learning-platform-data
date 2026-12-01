# Phát hiện dữ liệu thiếu, sai hoặc cập nhật chậm

Một pipeline có thể báo job thành công nhưng dữ liệu mà người dùng nhận được vẫn thiếu bản ghi, sai giá trị hoặc cũ hơn thời điểm cam kết. Job đồng bộ đơn hàng có thể kết thúc với exit code 0 nhưng bỏ qua một partition; luồng sự kiện vẫn chạy nhưng consumer lag khiến dashboard chậm 40 phút; hoặc bản ghi được nạp đủ nhưng sai currency, trùng khóa hay tham chiếu tới khách hàng không tồn tại.

Giám sát trạng thái job chỉ cho biết tiến trình có chạy và kết thúc hay không. Để bảo vệ chất lượng dữ liệu, cần theo dõi **completeness** (đầy đủ), **validity/correctness** (hợp lệ và đúng theo quy tắc), **freshness** (độ mới), cùng uniqueness, consistency và reconciliation. Các tín hiệu này cần gắn với dataset, partition, thời hạn cập nhật và mức ảnh hưởng tới người dùng.

Trong **DEVOPS_ALERTING_STRATEGY**, bài học này hướng dẫn biến yêu cầu chất lượng dữ liệu thành metric và cảnh báo có thể hành động cho batch job, stream và pipeline nhiều bước.

## 1. Ba vấn đề chính: thiếu, sai và chậm

| Vấn đề | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Dữ liệu thiếu (completeness)** | Có đủ bản ghi, partition, file hoặc sự kiện được mong đợi không? | Báo cáo doanh thu thiếu dữ liệu của một vùng |
| **Dữ liệu sai (validity/correctness)** | Giá trị có tuân thủ schema, miền hợp lệ và quy tắc nghiệp vụ không? | Đơn hàng có tổng tiền âm hoặc currency không được hỗ trợ |
| **Dữ liệu cập nhật chậm (freshness)** | Dữ liệu mới nhất có được công bố trước thời hạn cam kết không? | Bảng trạng thái giao hàng chậm 30 phút so với nguồn |

Một pipeline có thể gặp nhiều nhóm lỗi cùng lúc. Một partition đến muộn vừa làm dữ liệu thiếu trong báo cáo hiện tại, vừa khiến freshness SLI vi phạm. Khi phân loại alert, cần ghi nhận nguyên nhân gốc và tác động, tránh tạo nhiều page trùng nhau cho cùng một sự cố.

## 2. Định nghĩa hợp đồng chất lượng cho từng dataset

Không có một ngưỡng chung phù hợp với mọi bảng hoặc luồng dữ liệu. Trước khi tạo alert, hãy mô tả dataset như một sản phẩm có owner, người dùng và cam kết rõ ràng.

Một hợp đồng dữ liệu tối thiểu nên nêu:

- **Dataset và owner:** tên dữ liệu, nhóm chịu trách nhiệm nguồn hoặc pipeline.
- **Người tiêu thụ:** dashboard, API, báo cáo, mô hình hoặc hệ thống nghiệp vụ phụ thuộc.
- **Lịch cập nhật:** liên tục, mỗi 5 phút, hàng giờ, hằng ngày hay theo sự kiện.
- **Freshness objective:** dữ liệu phải mới tới thời điểm nào sau khi nguồn phát sinh.
- **Completeness expectation:** partition, file, số bản ghi hoặc control total nào được mong đợi.
- **Quy tắc validity:** schema, miền giá trị, khóa bắt buộc, quan hệ tham chiếu và invariant nghiệp vụ.
- **Chính sách late data:** thời gian chờ sự kiện đến muộn, watermark và quy trình backfill.
- **Hành động khi vi phạm:** ai được gọi, có cần dừng publish hay đánh dấu dữ liệu chưa hoàn chỉnh không.

Ví dụ hợp đồng:

| Thuộc tính | Dataset orders_daily |
|---|---|
| Owner | Data Platform / Orders |
| Người tiêu thụ | Báo cáo vận hành và API tra cứu đơn |
| Lịch | Mỗi ngày, partition theo ngày và region |
| Freshness | Partition ngày D phải được publish trước 06:30 ngày D+1 |
| Completeness | Có đủ partition của các region đang hoạt động và manifest nguồn |
| Validity | order_id duy nhất; amount không âm; currency thuộc danh mục cho phép |
| Late data | Chấp nhận cập nhật bổ sung trong 2 giờ, sau đó tạo correction record |
| Hành động | Chưa publish báo cáo hoàn chỉnh nếu thiếu partition hoặc reconciliation chưa đạt |

Lịch và ngưỡng trên chỉ là ví dụ. Hợp đồng cần phản ánh giờ vận hành, múi giờ, ngày nghỉ và cam kết thực tế của người dùng.

## 3. Completeness: phát hiện dữ liệu hoặc partition bị thiếu

Completeness không đơn giản là so sánh số dòng với ngày hôm qua. Khối lượng dữ liệu có thể thay đổi theo mùa vụ, ngày trong tuần, chiến dịch hoặc số lượng người dùng. Cần một nguồn xác định **điều gì đáng lẽ phải tồn tại**.

Các cách tạo kỳ vọng:

- Manifest từ nguồn liệt kê file, partition hoặc batch ID cần giao.
- Control total từ hệ thống nguồn, ví dụ số giao dịch hoặc tổng amount theo ngày.
- Sequence number hoặc offset để phát hiện khoảng bị khuyết.
- Danh sách partition dự kiến theo lịch và danh mục region/tenant đang hoạt động.
- Expected event count từ upstream hoặc lịch tác vụ.
- So sánh số lượng sau khi áp dụng điều kiện lọc đã được thống nhất.

### Đếm partition dự kiến và partition đã hoàn tất

Giả sử pipeline xuất hai metric:

- `data_partition_expected{dataset, partition}` bằng 1 khi partition phải được xử lý.
- `data_partition_completed{dataset, partition}` bằng 1 khi partition đã được kiểm tra và publish.

Có thể tìm partition dự kiến nhưng chưa hoàn tất bằng PromQL:

~~~promql
data_partition_expected == 1
unless on (dataset, partition)
data_partition_completed == 1
~~~

Kết quả giữ lại labels của partition còn thiếu. Có thể thêm `for` trong alert rule để tránh báo trong khoảng thời gian pipeline vẫn đang chạy hợp lệ.

Metric expected cần được tạo từ lịch hoặc manifest có thẩm quyền. Nếu pipeline chỉ phát metric cho partition đã nhận được, partition bị mất hoàn toàn sẽ không xuất hiện và không thể được phát hiện bằng cách đếm những gì đang có.

### So sánh expected count và observed count

Với nguồn có control total đáng tin cậy, có thể tính tỷ lệ completeness:

\[
\text{Completeness} =
\frac{\text{Observed eligible records}}
{\text{Expected eligible records}}
\]

Ví dụ metric `data_records_expected` và `data_records_observed` phải cùng dataset, cùng partition, cùng khoảng dữ liệu và cùng quy tắc lọc. Nếu expected bằng 0, tỷ lệ không xác định; không được coi phép chia thiếu mẫu số là 100%.

~~~promql
sum by (dataset, partition) (data_records_observed)
/
sum by (dataset, partition) (data_records_expected)
< 0.995
~~~

Ngưỡng 99,5% chỉ là ví dụ. Với dữ liệu tài chính, có thể yêu cầu reconciliation chính xác tuyệt đối; với telemetry hoặc dữ liệu thống kê, một sai số nhỏ có thể được chấp nhận theo hợp đồng.

### Không dùng volume hôm qua làm expected một cách máy móc

Nếu số đơn hàng hôm nay thấp hơn hôm qua, alert thiếu dữ liệu có thể là false positive. Ngược lại, một pipeline chỉ nạp được 20% dữ liệu vẫn có thể vượt ngưỡng nếu hôm qua là ngày thấp điểm. Baseline lịch sử hữu ích để phát hiện bất thường, nhưng nên kết hợp lịch nghiệp vụ, manifest, nguồn độc lập và dải biến động theo mùa.

## 4. Validity và correctness: phát hiện dữ liệu sai

Dữ liệu sai có thể vẫn đầy đủ và cập nhật đúng giờ. Cần kiểm tra các quy tắc cấu trúc, miền giá trị và nghiệp vụ.

| Lớp kiểm tra | Ví dụ | Tín hiệu |
|---|---|---|
| Schema | Cột bắt buộc tồn tại, kiểu dữ liệu đúng | Schema validation failures |
| Nullability | order_id hoặc event_time không được null | Null ratio |
| Domain/range | amount >= 0; status thuộc tập giá trị cho phép | Invalid value count |
| Uniqueness | order_id duy nhất trong phạm vi khóa | Duplicate key ratio |
| Referential integrity | customer_id phải tồn tại trong dimension | Orphan record count |
| Consistency | total = subtotal + tax - discount theo quy tắc | Reconciliation mismatch |
| Temporal validity | event_time không ở tương lai bất hợp lý | Future/late timestamp count |
| Business invariant | Đơn đã hủy không được ghi nhận là đã giao | Business rule violations |

Một rule cần mô tả rõ phạm vi và ngoại lệ. Amount âm có thể không hợp lệ với đơn hàng bán ra nhưng hợp lệ với một loại refund hoặc adjustment. Nếu không phân biệt loại giao dịch, alert validity sẽ tạo nhiều nhiễu.

### Đo tỷ lệ bản ghi không hợp lệ

Giả sử pipeline xuất counter `data_records_checked_total` và `data_records_invalid_total` theo dataset và rule:

~~~promql
sum by (dataset, rule) (
  rate(data_records_invalid_total[15m])
)
/
sum by (dataset, rule) (
  rate(data_records_checked_total[15m])
)
~~~

Đây là tỷ lệ bản ghi không hợp lệ theo tốc độ trong cửa sổ. Với counter tăng đơn điệu, có thể dùng `increase()` nếu muốn đo tổng trong kỳ. Tử số và mẫu số phải đếm cùng tập bản ghi; không trộn số lỗi kiểm tra nhiều lần với số bản ghi duy nhất.

Với dữ liệu ít, tỷ lệ có thể cao do một vài bản ghi. Hãy kết hợp tỷ lệ với số lượng tối thiểu hoặc mức độ nghiêm trọng của rule. Một vi phạm khóa chính hoặc sai số dư tài chính có thể cần alert ngay cả khi chỉ có một bản ghi.

### Phát hiện duplicate và orphan

Các metric riêng giúp xác định hành động:

- `data_duplicate_keys_total`: số khóa trùng trong batch hoặc partition.
- `data_orphan_records_total`: số bản ghi tham chiếu không tồn tại.
- `data_schema_validation_failures_total`: số lần schema không tương thích.
- `data_business_rule_violations_total`: số vi phạm invariant nghiệp vụ.

Không nên chỉ gửi một alert chung “data quality failed”. Hãy gắn `dataset`, `rule`, `partition` và `owner_team` để owner biết kiểm tra nào thất bại và có cần chặn publish hay không.

## 5. Freshness: phát hiện dữ liệu cập nhật chậm

Freshness đo độ trễ giữa thời điểm dữ liệu đáng lẽ có thể được sử dụng và thời điểm nó thực sự sẵn sàng cho người tiêu thụ. Có nhiều timestamp khác nhau:

- **Event time:** thời điểm sự kiện xảy ra ở nguồn.
- **Ingestion time:** thời điểm hệ thống tiếp nhận sự kiện.
- **Processing time:** thời điểm pipeline xử lý bản ghi.
- **Publish time:** thời điểm dataset hoặc partition được công bố.
- **Observed time:** thời điểm metric hoặc hệ thống giám sát quan sát được cập nhật.

Không nhầm các mốc này. Pipeline có thể xử lý rất nhanh sau khi nhận dữ liệu nhưng nguồn phát sự kiện bị trễ. Hoặc event đến đúng giờ nhưng job xử lý chậm. Chọn timestamp phù hợp với cam kết người dùng.

### Freshness theo thời điểm publish gần nhất

Nếu exporter ghi gauge `data_last_successful_publish_timestamp_seconds` dưới dạng Unix timestamp, độ tuổi dữ liệu có thể tính:

~~~promql
time()
- max by (dataset) (
    data_last_successful_publish_timestamp_seconds
  )
~~~

Nếu dataset phải cập nhật mỗi 15 phút, alert có thể phát khi tuổi publish vượt 20 phút và kéo dài thêm một khoảng ngắn. Ngưỡng nên bao gồm lịch chạy, thời gian xử lý thông thường và biên cho late data.

Không dùng thời điểm job kết thúc thay cho thời điểm dữ liệu được publish nếu còn bước kiểm tra hoặc commit. Job xanh nhưng dữ liệu chưa xuất hiện ở nơi tiêu thụ thì freshness vẫn chưa đạt.

### Freshness theo event time và watermark

Với streaming, event có thể đến không đúng thứ tự. Watermark biểu thị mức độ hệ thống tin rằng phần lớn sự kiện trước một event time đã đến. Một watermark bị đứng có thể báo pipeline không tiến triển dù consumer vẫn nhận một số message mới.

Các tín hiệu nên theo dõi:

- Độ trễ giữa wall clock và watermark.
- Tuổi sự kiện cũ nhất còn trong buffer hoặc queue.
- Consumer lag theo partition.
- Thời điểm event cuối cùng được xử lý và publish.
- Số lượng sự kiện late hơn allowed lateness.

Nếu nguồn phát sự kiện không liên tục, freshness cần tính theo lịch nguồn hoặc theo thời điểm sự kiện được kỳ vọng, không đơn giản lấy now trừ event_time cho mọi dataset.

## 6. Phát hiện batch job không tạo dữ liệu mới

Batch job có thể kết thúc thành công nhưng không tạo output, tạo output rỗng hoặc publish partition cũ. Cần theo dõi cả job status và output contract.

Một bộ metric hữu ích:

- `batch_job_last_success_timestamp_seconds{job, dataset}`.
- `batch_job_last_expected_partition_timestamp_seconds{job, dataset}`.
- `data_last_successful_publish_timestamp_seconds{dataset}`.
- `data_output_records{job, dataset, partition}`.
- `data_partition_status{dataset, partition, status}`.
- `batch_job_duration_seconds` hoặc histogram tương ứng.

Ví dụ alert khi dataset chưa được publish trong 45 phút:

~~~yaml
groups:
  - name: data-freshness
    rules:
      - alert: DatasetPublishStale
        expr: |
          time()
          - data_last_successful_publish_timestamp_seconds
          > 2700
        for: 5m
        labels:
          severity: page
          owner_team: data-platform
        annotations:
          summary: "Dataset chưa được publish đúng hạn"
          description: "Thời điểm publish gần nhất đã cũ hơn 45 phút."
~~~

Ngưỡng 45 phút chỉ phù hợp với dataset có lịch cập nhật ngắn hơn mức đó. Với batch chạy hằng ngày, cần tính theo deadline cụ thể thay vì dùng cùng một ngưỡng phút.

### Kiểm tra cả trường hợp metric biến mất

Nếu exporter ngừng hoạt động, metric timestamp có thể biến mất. Biểu thức `time() - metric > 2700` không tạo alert cho series không tồn tại. Cần thêm cảnh báo telemetry hoặc heartbeat:

~~~promql
absent_over_time(
  data_last_successful_publish_timestamp_seconds{dataset="orders"}[10m]
)
~~~

Alert này báo không quan sát thấy metric trong 10 phút, không tự chứng minh dataset chưa được publish. Runbook cần đối chiếu exporter health, pipeline logs và catalog để phân biệt thiếu telemetry với dữ liệu thực sự cũ.

## 7. Phát hiện job thành công nhưng output thiếu hoặc rỗng

Exit code 0 chỉ xác nhận tiến trình kết thúc theo cách mà job định nghĩa. Nó không chứng minh output đúng. Các trường hợp cần theo dõi:

- Job chạy thành công nhưng không tìm thấy input.
- Job xử lý một phần partition rồi bỏ qua lỗi.
- Output được ghi vào staging nhưng không commit hoặc publish.
- Output rỗng do filter sai hoặc schema drift.
- Job ghi dữ liệu trùng do retry không idempotent.
- Job publish trước khi tất cả partition hoàn tất.

Hãy xuất metric về input count, output count, rejected count, skipped count và trạng thái publish. Với pipeline nhiều bước, ghi lại run ID và partition ID để liên kết log, metric và trace.

Ví dụ kiểm tra output rỗng trong một batch được kỳ vọng có dữ liệu:

~~~promql
data_output_records{dataset="orders"} == 0
~~~

Trong thực tế, cần kết hợp expected count từ manifest hoặc lịch nghiệp vụ. Không paging khi dataset hợp lệ có thể rỗng vào ngày nghỉ hoặc ngoài giờ hoạt động.

## 8. Phân biệt nguồn không có dữ liệu với pipeline bị lỗi

Không có bản ghi mới có thể do:

1. Nguồn thực sự không phát sinh sự kiện.
2. Nguồn phát nhưng kết nối hoặc ingestion bị lỗi.
3. Pipeline nhận dữ liệu nhưng không xử lý được.
4. Dữ liệu đã xử lý nhưng không publish.
5. Metric hoặc exporter giám sát không hoạt động.

Các trường hợp này cần tín hiệu độc lập:

| Điểm kiểm tra | Tín hiệu | Câu hỏi |
|---|---|---|
| Source | Source heartbeat, sequence, manifest hoặc control total | Nguồn có phát dữ liệu không? |
| Ingestion | Received event count, last received timestamp | Pipeline có nhận được dữ liệu không? |
| Processing | Consumer lag, processed count, failed count | Dữ liệu có được xử lý không? |
| Validation | Invalid, duplicate, orphan count | Dữ liệu xử lý có đạt quy tắc không? |
| Publish | Last publish timestamp, partition status | Người tiêu thụ đã thấy dữ liệu chưa? |
| Monitoring | Scrape health, exporter heartbeat | Có đang nhìn thấy đúng trạng thái không? |

Nếu source heartbeat vẫn tăng nhưng ingestion không tăng, điều tra kết nối hoặc connector. Nếu ingestion tăng mà processed không tăng, kiểm tra consumer và queue. Nếu processed tăng nhưng publish timestamp đứng yên, kiểm tra commit, catalog hoặc bước publish.

## 9. Thiết kế ngưỡng theo lịch và mức độ quan trọng

Một ngưỡng cố định có thể tạo false positive cho pipeline chạy theo lịch không đều. Hãy chọn mô hình phù hợp:

- **Deadline-based:** alert khi partition chưa hoàn tất sau thời hạn đã công bố.
- **Interval-based:** alert khi thời gian từ lần publish gần nhất vượt chu kỳ cập nhật cộng biên an toàn.
- **Volume-based:** alert khi observed count thấp hơn expected count hoặc baseline hợp lý.
- **Ratio-based:** alert khi tỷ lệ invalid, duplicate hoặc missing vượt ngưỡng.
- **Progress-based:** alert khi watermark, offset hoặc số partition hoàn tất không tiến triển.
- **Contract-based:** alert khi schema, invariant hoặc quan hệ tham chiếu bị vi phạm.

Nên tách mức độ:

| Mức | Ví dụ | Hành động |
|---|---|---|
| Warning | Freshness gần deadline; invalid ratio tăng nhưng chưa ảnh hưởng consumer | Theo dõi, kiểm tra trend và tạo ticket |
| Page | Dataset quan trọng vượt freshness SLO hoặc thiếu partition làm người dùng nhận dữ liệu sai | Gọi owner, dừng publish nếu cần, điều tra ngay |
| Critical / incident | Dữ liệu sai diện rộng, sai số tài chính hoặc có nguy cơ gây quyết định nghiệp vụ sai | Kích hoạt incident, cô lập output và thông báo các consumer liên quan |

Severity phải phản ánh tác động và khả năng gây hại. Một partition thiếu của bảng báo cáo phụ có thể là warning; một partition thiếu trong ledger hoặc dữ liệu định giá có thể là incident ngay cả khi số bản ghi ít.

## 10. Alert rule ví dụ cho dữ liệu sai và completeness

### Invalid ratio vượt ngưỡng

~~~yaml
groups:
  - name: data-quality
    rules:
      - alert: DatasetInvalidRecordRatioHigh
        expr: |
          (
            sum by (dataset) (
              rate(data_records_invalid_total[15m])
            )
            /
            sum by (dataset) (
              rate(data_records_checked_total[15m])
            )
          ) > 0.01
        for: 5m
        labels:
          severity: warning
          owner_team: data-platform
        annotations:
          summary: "Tỷ lệ bản ghi không hợp lệ tăng"
          description: "Hơn 1% bản ghi được kiểm tra vi phạm rule trong 15 phút."
~~~

Ngưỡng 1% chỉ là ví dụ. Với rule về uniqueness hoặc tính toàn vẹn tài chính, một vi phạm có thể cần page. Cũng cần bảo đảm metric checked lớn hơn 0 và metric invalid/checked có cùng phạm vi.

### Partition dự kiến chưa hoàn tất

~~~yaml
groups:
  - name: data-completeness
    rules:
      - alert: ExpectedPartitionNotCompleted
        expr: |
          data_partition_expected == 1
          unless on (dataset, partition)
          data_partition_completed == 1
        for: 10m
        labels:
          severity: page
          owner_team: data-platform
        annotations:
          summary: "Partition dữ liệu dự kiến chưa hoàn tất"
          description: "Kiểm tra manifest, ingestion, processing và publish cho partition này."
~~~

Đặt for theo thời gian xử lý bình thường. Nếu expected metric chỉ được tạo ngay trước lúc job chạy, alert cần có grace period tương ứng. Khi dataset có nhiều ngày hoặc region, bổ sung labels partition/date/region để không gộp các phần độc lập.

## 11. Dùng grouping để gom triệu chứng nhưng giữ dataset và partition

Một lần upstream outage có thể khiến nhiều dataset cùng thiếu hoặc stale. Grouping giúp giảm thông báo trùng, nhưng khóa nhóm phải giữ thông tin cần cho hành động.

Các labels thường cần:

- `dataset`: dataset hoặc data product.
- `pipeline`: pipeline chịu trách nhiệm.
- `owner_team`: đội nhận alert.
- `environment`: production, staging hoặc môi trường khác.
- `region` hoặc `partition`: phạm vi bị ảnh hưởng.
- `rule`: kiểm tra completeness, validity hay freshness nào thất bại.

Nếu gộp mọi dataset vào một alert group chỉ theo owner_team, người trực có thể không biết dataset nào bị ảnh hưởng. Nếu thêm partition_id có cardinality rất cao vào mọi group, notification có thể bị chia nhỏ quá mức. Hãy giữ dataset và phạm vi có ý nghĩa vận hành; chi tiết partition có thể nằm trong alert instance và dashboard.

Khi một nguồn chung gây lỗi nhiều dataset, có thể correlation chúng vào một incident. Nhưng vẫn giữ alert nguồn và từng dataset để xác minh dữ liệu đã được khôi phục đầy đủ.

## 12. Runbook khi phát hiện dữ liệu thiếu, sai hoặc chậm

Alert tốt cần chỉ rõ kiểm tra đầu tiên. Một runbook tổng quát có thể theo trình tự:

1. **Xác định phạm vi:** dataset, partition, ngày dữ liệu, region, tenant và người tiêu thụ bị ảnh hưởng.
2. **Kiểm tra hợp đồng:** lịch publish, expected partition, freshness objective và allowed lateness.
3. **Kiểm tra source:** manifest, heartbeat, sequence, control total và thay đổi schema.
4. **Kiểm tra ingestion:** kết nối, connector, queue, consumer lag và số bản ghi nhận.
5. **Kiểm tra processing:** job run ID, retry, skipped/rejected records, checkpoint và watermark.
6. **Kiểm tra validity:** rule thất bại, mẫu bản ghi lỗi, null, duplicate, orphan và business invariant.
7. **Kiểm tra publish:** commit, partition visibility, catalog và timestamp cuối cùng người tiêu thụ thấy.
8. **Đánh giá tác động:** dashboard, API hoặc quyết định nghiệp vụ nào đang dùng dữ liệu lỗi/cũ.
9. **Cô lập nếu cần:** đánh dấu dataset chưa hoàn chỉnh, dừng publish hoặc chuyển consumer sang snapshot an toàn theo quy trình.
10. **Khôi phục và đối soát:** chạy lại partition, backfill, deduplicate hoặc correction; so sánh control total trước khi mở lại.
11. **Xác nhận phục hồi:** freshness, completeness và validity cùng đạt tiêu chí; consumer xác nhận dữ liệu có thể dùng.

Không tự động xóa dữ liệu sai hoặc chạy backfill lặp lại nếu chưa hiểu tính idempotent. Một thao tác sửa dữ liệu có thể tạo duplicate hoặc ghi đè bản đúng.

## 13. Backfill, late data và cảnh báo lặp

Backfill là một phần bình thường của vận hành dữ liệu nhưng có thể làm metric thay đổi mạnh:

- Backfill làm tăng input và output count đột ngột.
- Late data có thể làm freshness theo event time trông xấu dù publish gần đây.
- Reprocessing có thể tạo duplicate nếu job không idempotent.
- Một partition đang được sửa có thể vẫn chưa đạt completeness dù job mới chạy thành công.

Hãy phân biệt:

- Thời điểm dữ liệu gốc phát sinh.
- Thời điểm dữ liệu đến hệ thống.
- Thời điểm được xử lý lần đầu.
- Thời điểm được publish hoặc correction.

Nếu có late-arrival window, alert freshness cần xét watermark hoặc deadline cuối cùng thay vì báo page ngay khi event cũ xuất hiện. Khi backfill đã được phê duyệt, có thể điều chỉnh kỳ vọng cho đúng partition và thời gian cụ thể; không silence toàn bộ dataset hoặc vô thời hạn.

Sau khi backfill, kiểm tra cả số lượng và chất lượng. “Đã chạy lại thành công” không chứng minh dữ liệu không trùng, không thiếu và đã được người tiêu thụ nhìn thấy.

## 14. Tránh các lỗi thiết kế cảnh báo dữ liệu

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ alert theo job exit code | Job xanh nhưng output thiếu hoặc sai | Theo dõi output, publish, completeness và validity |
| Dùng volume hôm qua làm expected | False positive theo mùa vụ hoặc ngày nghỉ | Dùng manifest, control total và baseline theo lịch |
| Không có expected partition metric | Partition mất hoàn toàn không được phát hiện | Tạo expected set từ lịch hoặc nguồn có thẩm quyền |
| Chỉ đo event time | Nguồn không phát sự kiện có thể bị nhầm với pipeline chậm | Theo dõi source heartbeat và ingestion timestamp |
| Chỉ đo processing time | Dữ liệu đến trễ nhưng xử lý nhanh vẫn trông khỏe | So sánh event time, ingestion và publish time |
| Gộp mọi lỗi thành data quality failed | Không biết rule nào và dữ liệu nào cần xử lý | Gắn dataset, rule, partition và owner |
| Dùng tỷ lệ mà không xét volume | Một bản ghi lỗi tạo tỷ lệ 100% hoặc lỗi hiếm bị bỏ qua | Kết hợp count, severity và business impact |
| Không xử lý metric biến mất | Exporter chết nhưng alert freshness không firing | Có heartbeat, absent check và telemetry alert riêng |
| Đóng alert khi job thành công | Dữ liệu chưa publish hoặc chưa reconcile | Xác nhận trạng thái consumer-facing |
| Backfill không idempotent | Tạo duplicate hoặc ghi đè dữ liệu | Kiểm tra khóa, checkpoint và reconciliation |

## 15. Checklist thiết kế và vận hành

### Hợp đồng dữ liệu

- [ ] Dataset có owner và danh sách consumer.
- [ ] Lịch cập nhật và freshness objective rõ ràng.
- [ ] Expected partition, manifest hoặc control total có nguồn tin cậy.
- [ ] Quy tắc validity và ngoại lệ nghiệp vụ được định nghĩa.
- [ ] Chính sách late data, watermark và backfill được công bố.

### Telemetry và cảnh báo

- [ ] Theo dõi expected/observed records và partition completion.
- [ ] Theo dõi invalid, duplicate, orphan và schema failures.
- [ ] Theo dõi last successful publish và event-time lag.
- [ ] Theo dõi source heartbeat, ingestion, processing và publish riêng.
- [ ] Metric có labels ổn định, tránh cardinality cao.
- [ ] No data được phân biệt với no telemetry.
- [ ] Threshold có xét lịch, volume, SLO và mức tác động.
- [ ] Alert có owner, dataset, partition, dashboard và runbook.

### Khôi phục

- [ ] Có quy trình cô lập hoặc ngăn consumer dùng dữ liệu chưa đạt.
- [ ] Backfill có kiểm tra idempotency và checkpoint.
- [ ] Có reconciliation sau khi chạy lại.
- [ ] Consumer được thông báo khi dữ liệu được xác nhận phục hồi.
- [ ] Incident chỉ đóng khi completeness, validity và freshness đạt tiêu chí.

## 16. Bài tập tự kiểm tra

Một pipeline orders chạy mỗi 15 phút. Lúc 10:30, dashboard vẫn hiển thị dữ liệu từ 09:45. Job gần nhất báo thành công lúc 10:20. Manifest của nguồn có 12 partition dự kiến, nhưng chỉ 10 partition được publish. Hai partition còn lại có file đầu vào; trong 10 partition đã publish, 0,8% bản ghi vi phạm rule currency.

**Câu hỏi 1:** Job thành công lúc 10:20 có chứng minh dataset mới không?

**Đáp án gợi ý:** Không. Cần kiểm tra timestamp publish mà consumer nhìn thấy. Job có thể kết thúc nhưng chưa publish đủ partition.

**Câu hỏi 2:** Có thể kết luận completeness đạt vì 10 trên 12 partition đã publish không?

**Đáp án gợi ý:** Không nếu hợp đồng yêu cầu đủ 12 partition. Completeness theo partition là 10/12, tương đương khoảng 83,3%; cần xác định hai partition chưa hoàn tất và ngăn consumer hiểu dữ liệu là đầy đủ.

**Câu hỏi 3:** Tỷ lệ invalid 0,8% có luôn là warning không?

**Đáp án gợi ý:** Không. Cần xem rule currency, số lượng bản ghi, loại giao dịch và mức tác động. Nếu currency sai làm sai số liệu tài chính, một tỷ lệ nhỏ vẫn có thể cần page hoặc chặn publish.

**Câu hỏi 4:** Nên kiểm tra đâu trước?

**Đáp án gợi ý:** Xác minh manifest và hai partition còn thiếu; kiểm tra source arrival, ingestion, processing, checkpoint và publish. Sau đó xem mẫu invalid để biết lỗi schema, mapping hay dữ liệu nguồn.

**Câu hỏi 5:** Khi backfill hai partition hoàn tất, có thể đóng incident ngay không?

**Đáp án gợi ý:** Chưa. Cần reconciliation số lượng, kiểm tra duplicate/validity, xác nhận publish và kiểm tra dashboard/API của consumer đã thấy dữ liệu đúng.

## Ghi nhớ

Muốn phát hiện dữ liệu thiếu, sai hoặc cập nhật chậm, hãy giám sát kết quả dữ liệu thay vì chỉ trạng thái job. Completeness cần biết dữ liệu nào đáng lẽ phải có; validity cần các quy tắc schema và nghiệp vụ; freshness cần timestamp và deadline đúng với cam kết người dùng. Theo dõi riêng source, ingestion, processing, validation và publish để khoanh vùng nguyên nhân. Khi khôi phục, backfill phải an toàn và có reconciliation; chỉ đóng incident sau khi dữ liệu đầy đủ, hợp lệ và đã sẵn sàng cho consumer.
