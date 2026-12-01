# Xử lý dữ liệu trùng lặp và tín hiệu không nhất quán

Hệ thống cảnh báo chỉ đáng tin cậy khi dữ liệu đầu vào phản ánh đúng những gì đang xảy ra với dịch vụ. Một sự kiện bị ghi nhận nhiều lần có thể làm tỷ lệ lỗi hoặc lưu lượng tăng giả tạo. Hai nguồn cùng mô tả một dịch vụ nhưng dùng đơn vị, nhãn hoặc trạng thái khác nhau có thể khiến truy vấn bỏ sót sự cố hoặc phát cảnh báo sai. Vì vậy, chiến lược cảnh báo vận hành cần kiểm soát chất lượng dữ liệu trước khi dùng dữ liệu để tính SLI, theo dõi SLO và đánh thức đội trực.

Trong `DEVOPS_ALERTING_STRATEGY`, xử lý dữ liệu trùng lặp và tín hiệu không nhất quán là một phần của việc tạo cảnh báo có thể hành động. Mục tiêu không phải xóa mọi bản ghi giống nhau, mà là xác định bản ghi nào đại diện cho cùng một sự kiện, chuẩn hóa ý nghĩa của tín hiệu và phát hiện khi dữ liệu không đủ tin cậy để đưa ra kết luận.

## 1. Nhận diện các vấn đề chất lượng dữ liệu

Trước khi viết quy tắc cảnh báo, hãy xem xét ít nhất bốn thuộc tính của dữ liệu quan sát:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Tính duy nhất (uniqueness) | Một sự kiện logic có bị ghi nhận nhiều lần không? | Một giao dịch được gửi lại ba lần sau khi producer timeout |
| Tính nhất quán (consistency) | Các nguồn có dùng cùng định nghĩa, đơn vị và danh tính không? | Một exporter ghi độ trễ bằng mili giây, nguồn khác ghi bằng giây nhưng cùng tên metric |
| Tính đầy đủ (completeness) | Có thiếu nguồn, trường hoặc mẫu dữ liệu bắt buộc không? | Một vùng triển khai ngừng gửi metric nhưng dashboard vẫn hiển thị dữ liệu vùng khác |
| Tính kịp thời (timeliness) | Dữ liệu có đến đủ sớm để cảnh báo còn hữu ích không? | Sự kiện xảy ra lúc 10:00 nhưng đến hệ thống giám sát lúc 10:12 |

Ngoài ra, cần kiểm tra tính hợp lệ (validity): kiểu dữ liệu, miền giá trị, định dạng timestamp và các trường bắt buộc có tuân thủ hợp đồng dữ liệu hay không. Một giá trị `latency = -4` hoặc trạng thái nằm ngoài tập giá trị đã quy định không nên được âm thầm đưa vào phép tính SLI.

Các vấn đề này có thể tác động trực tiếp tới cảnh báo:

- Bản ghi trùng làm tăng số yêu cầu, số lỗi hoặc số giao dịch, khiến tỷ lệ và error budget bị tính sai.
- Bản ghi thiếu hoặc đến muộn tạo ra khoảng trống trong biểu đồ, khiến hệ thống tưởng dịch vụ im lặng hoặc khỏe mạnh.
- Nhãn không thống nhất chia một dịch vụ thành nhiều nhóm time series, làm truy vấn tổng hợp thiếu dữ liệu hoặc định tuyến sai owner.
- Hai nguồn mâu thuẫn khiến đội trực không biết tín hiệu nào đáng tin cậy.
- Dữ liệu lỗi làm cảnh báo dao động liên tục, gây nhiễu và giảm niềm tin vào hệ thống.

## 2. Vì sao dữ liệu bị trùng lặp?

Trùng lặp thường xuất hiện do cách các thành phần giao tiếp và phục hồi sau lỗi:

1. **Gửi lại khi timeout:** producer không nhận được xác nhận nên gửi lại cùng sự kiện, dù lần gửi đầu có thể đã được xử lý.
2. **Giao nhận ít nhất một lần (at-least-once):** message broker hoặc consumer có thể giao lại thông điệp sau khi consumer chưa kịp xác nhận offset.
3. **Retry ở nhiều tầng:** ứng dụng, SDK, gateway và collector đều thử lại, tạo nhiều bản ghi cho cùng một thao tác logic.
4. **Thu thập trùng từ nhiều replica:** nhiều scraper hoặc collector cùng lấy một nguồn dữ liệu. Với hệ thống giám sát HA, dữ liệu từ các replica cần được nhận diện và xử lý theo cơ chế deduplication phù hợp.
5. **Replay dữ liệu:** backfill hoặc phát lại log để khôi phục pipeline có thể đưa các sự kiện cũ vào luồng xử lý lần nữa.

Không phải mọi bản ghi có cùng giá trị đều là trùng. Hai người dùng có thể thực hiện hai giao dịch hợp lệ với cùng số tiền trong cùng một giây. Hai phép đo CPU có thể cùng bằng 70% nhưng thuộc hai máy chủ khác nhau. Vì vậy, không nên loại bỏ bản ghi chỉ vì payload hoặc giá trị đo giống nhau.

### Chọn khóa nhận diện sự kiện

Ưu tiên một mã định danh ổn định được tạo tại nguồn, chẳng hạn `event_id`, `request_id` hoặc idempotency key. Mã này phải được giữ nguyên qua các lần retry của cùng một thao tác logic. Nếu không có mã riêng, có thể xây khóa tổng hợp từ các trường có ý nghĩa nghiệp vụ ổn định, ví dụ `service + transaction_id + event_type`. Chỉ dùng timestamp và giá trị đo làm khóa khi hợp đồng dữ liệu bảo đảm chúng thực sự xác định duy nhất một phép đo.

Một bản ghi quan sát có thể mang các trường sau:

```json
{
  "event_id": "evt-8f31",
  "service": "checkout",
  "environment": "production",
  "event_type": "payment_failed",
  "event_time": "2026-12-01T09:58:12Z",
  "ingested_at": "2026-12-01T09:58:13Z",
  "source": "checkout-api",
  "schema_version": 2
}
```

`event_time` biểu thị lúc sự kiện xảy ra; `ingested_at` biểu thị lúc pipeline tiếp nhận. Hai mốc này giúp phân biệt sự kiện đến muộn với sự kiện mới. `schema_version` hỗ trợ kiểm tra thay đổi định dạng theo thời gian.

### Khử trùng lặp có kiểm soát

Một quy trình deduplication an toàn thường gồm các bước:

1. Xác định phạm vi sự kiện và khóa nhận diện ổn định.
2. Kiểm tra sự kiện đã được xử lý hay chưa trong một kho lưu idempotency hoặc trạng thái deduplication.
3. Nếu đã xử lý, ghi nhận số lượng bản sao và không lặp lại tác động nghiệp vụ.
4. Nếu chưa xử lý, thực hiện xử lý và lưu khóa trong cùng ranh giới nhất quán mà hệ thống hỗ trợ.
5. Đặt thời hạn lưu khóa phù hợp với thời gian retry, thời gian replay và yêu cầu nghiệp vụ.

Ví dụ, consumer nhận một `event_id` đã tồn tại thì có thể bỏ qua tác động lặp, đồng thời tăng metric `telemetry_duplicate_events_total`. Việc tăng metric giúp theo dõi chất lượng pipeline mà không làm sai số liệu nghiệp vụ.

Thời hạn deduplication cần được chọn theo thực tế. Nếu lưu khóa quá ngắn, một lần replay đến muộn có thể bị tính lại. Nếu lưu quá lâu mà khóa không có phạm vi rõ ràng, hệ thống có thể từ chối một sự kiện hợp lệ hoặc tiêu tốn quá nhiều bộ nhớ. Với sự kiện có thể được sửa đổi, cần phân biệt bản gửi lại nguyên trạng với phiên bản cập nhật hợp lệ; có thể dùng `event_id` cùng `event_version` hoặc quy tắc nghiệp vụ tương ứng.

## 3. Phát hiện và xử lý dữ liệu trùng

Đối với dữ liệu sự kiện trong kho phân tích, có thể bắt đầu bằng truy vấn tìm `event_id` xuất hiện nhiều lần. Ví dụ SQL sau dùng cú pháp tương thích PostgreSQL; tên bảng và cột cần thay theo hệ thống thực tế:

```sql
SELECT
    event_id,
    COUNT(*) AS copies,
    MIN(ingested_at) AS first_seen,
    MAX(ingested_at) AS last_seen
FROM telemetry_events
WHERE ingested_at >= NOW() - INTERVAL '1 hour'
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY copies DESC;
```

Sau khi tìm thấy bản sao, hãy kiểm tra xem chúng có cùng payload hay không. Cùng một `event_id` nhưng có nhiều `payload_hash` khác nhau có thể là xung đột dữ liệu hoặc một cập nhật hợp lệ chưa được mô hình hóa:

```sql
SELECT
    event_id,
    COUNT(*) AS copies,
    COUNT(DISTINCT payload_hash) AS distinct_payloads
FROM telemetry_events
GROUP BY event_id
HAVING COUNT(DISTINCT payload_hash) > 1;
```

Chỉ sau khi xác định quy tắc nghiệp vụ mới nên chọn bản ghi đại diện. Nếu hợp đồng quy định các lần gửi lại là bản sao bất biến, có thể giữ lần tiếp nhận đầu tiên hoặc lần có metadata hợp lệ nhất. Ví dụ chọn lần tiếp nhận đầu tiên:

```sql
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY ingested_at ASC
        ) AS row_number
    FROM telemetry_events
)
SELECT *
FROM ranked
WHERE row_number = 1;
```

Truy vấn này minh họa cách chọn một hàng cho mỗi `event_id`; nó không phải quy tắc đúng cho mọi pipeline. Nếu bản ghi mới hơn chứa trạng thái sửa đổi hợp lệ, chọn bản đầu tiên sẽ làm mất thông tin. Nếu hai bản ghi có payload mâu thuẫn, cần đưa chúng vào luồng kiểm tra hoặc quarantine thay vì âm thầm xóa một bản.

Với metric, cần phân biệt bản sao của cùng một phép đo với các time series độc lập. Danh tính time series Prometheus được xác định bởi tên metric và tập label. Hai series cùng tên nhưng khác `instance`, `replica` hoặc `region` có thể là hai nguồn hợp lệ. Trong môi trường HA, backend hỗ trợ deduplication cần được cấu hình đúng nhãn replica. Không xóa label tùy tiện vì có thể gộp hai máy chủ hoặc hai vùng thực sự khác nhau. Cũng không dùng Alertmanager grouping để thay thế deduplication dữ liệu: grouping chỉ gom thông báo, không sửa số liệu đầu vào.

## 4. Nhận diện tín hiệu không nhất quán

Tín hiệu không nhất quán xảy ra khi các bản ghi cùng mô tả một thực thể nhưng khác nhau về ý nghĩa hoặc cách biểu diễn. Những nguyên nhân phổ biến gồm:

- **Khác đơn vị:** nguồn A ghi latency theo giây, nguồn B ghi theo mili giây.
- **Khác tên hoặc giá trị label:** `prod`, `production` và `prd` cùng chỉ môi trường production; `checkout-api` và `checkout` cùng chỉ một dịch vụ.
- **Khác định nghĩa:** một nguồn tính tỷ lệ lỗi trên mọi request, nguồn khác chỉ tính request đã hoàn tất.
- **Khác miền trạng thái:** một hệ thống dùng `healthy/unhealthy`, hệ thống khác dùng `1/0` hoặc `UP/DOWN`.
- **Sai lệch thời gian:** đồng hồ máy chủ lệch, timezone không rõ hoặc sự kiện đến không đúng thứ tự.
- **Khác phạm vi tổng hợp:** metric một nguồn tính theo pod, nguồn khác đã tổng hợp theo service.
- **Thiếu dữ liệu một phía:** một nguồn dừng gửi nhưng nguồn còn lại vẫn cập nhật.

Ví dụ, nếu dashboard chia theo `environment`, một nhóm dùng `production` còn nhóm kia dùng `prod`, phép tổng hợp theo một giá trị duy nhất có thể bỏ sót một phần lưu lượng. Nếu hai metric cùng tên nhưng khác đơn vị, so sánh trực tiếp có thể tạo chênh lệch hàng nghìn lần.

### Chuẩn hóa hợp đồng dữ liệu

Hãy thống nhất một hợp đồng dữ liệu cho các tín hiệu dùng trong cảnh báo. Hợp đồng nên định nghĩa:

- Danh tính chuẩn của `service`, `environment`, `region`, `team` và các label dùng để định tuyến.
- Tên metric, loại metric (counter, gauge, histogram), đơn vị và ý nghĩa của từng trường.
- Miền giá trị hợp lệ, cách biểu diễn trạng thái và cách xử lý giá trị không xác định.
- Quy ước timestamp, timezone, event time và ingestion time.
- Trường bắt buộc, schema version và quy trình tương thích khi thay đổi schema.
- Phạm vi tổng hợp: theo instance, pod, endpoint, service hay toàn hệ thống.

Chuẩn hóa ở biên ingest hoặc trong lớp chuyển đổi dữ liệu, nơi có thể ghi nhận nguồn gốc và phiên bản. Không nên sửa label theo cách làm mất danh tính nguồn. Giữ lại metadata như `source` hoặc `collector` để điều tra khi hai tín hiệu bất đồng; chỉ loại các label kỹ thuật khỏi truy vấn tổng hợp khi đã hiểu rõ tác dụng của chúng.

### Kiểm tra tín hiệu mâu thuẫn

Giả sử hệ thống xuất một gauge `service_health_status` đã được chuẩn hóa: `1` là khỏe, `0` là không khỏe. Có một series tổng hợp cho mỗi `service`, `environment` và `source`; nguồn `synthetic` là phép kiểm tra từ bên ngoài, nguồn `application` là tín hiệu do ứng dụng xuất ra. Có thể phát hiện khi hai nguồn hiện diện nhưng báo trạng thái khác nhau:

```promql
abs(
  service_health_status{source="synthetic"}
  - on (service, environment)
  service_health_status{source="application"}
) > 0
```

Ví dụ alert rule:

```yaml
groups:
  - name: telemetry-data-quality
    rules:
      - alert: ServiceHealthSignalsDisagree
        expr: |
          abs(
            service_health_status{source="synthetic"}
            - on (service, environment)
            service_health_status{source="application"}
          ) > 0
        for: 5m
        labels:
          alert_class: data_quality
          severity: warning
          team: observability
        annotations:
          summary: "Hai nguồn sức khỏe dịch vụ không nhất quán"
          description: "Kiểm tra nguồn synthetic và application cho cùng service/environment."
          runbook: "/runbooks/observability/health-signal-disagreement"
```

Quy tắc trên chỉ phù hợp khi hai nguồn dùng cùng quy ước giá trị và label đã được chuẩn hóa. Phép trừ vector cần có cặp series khớp theo `service` và `environment`; nếu một nguồn mất dữ liệu, biểu thức không tự báo bất đồng. Vì vậy, cần có quy tắc freshness hoặc missing-series riêng để phát hiện nguồn ngừng gửi. Nếu mỗi nguồn có nhiều series theo pod, hãy tổng hợp chúng theo chính sách rõ ràng trước khi so sánh; không tùy tiện dùng `max` hoặc `avg` vì có thể che giấu một nhóm instance đang lỗi.

## 5. Theo dõi chất lượng dữ liệu như một tín hiệu vận hành

Pipeline nên xuất metric riêng để đội vận hành biết dữ liệu có đáng tin cậy hay không. Một bộ metric minh họa gồm:

| Metric | Ý nghĩa |
|---|---|
| `telemetry_events_received_total` | Tổng số sự kiện pipeline tiếp nhận |
| `telemetry_duplicate_events_total` | Số sự kiện bị nhận diện là bản sao |
| `telemetry_invalid_events_total` | Số sự kiện không qua kiểm tra schema hoặc miền giá trị |
| `telemetry_events_quarantined_total` | Số sự kiện được cách ly để điều tra |
| `telemetry_source_lag_seconds` | Độ trễ từ lúc sự kiện xảy ra đến lúc được tiếp nhận |
| `telemetry_source_last_seen_timestamp_seconds` | Thời điểm cuối cùng một nguồn gửi dữ liệu |

Metric cần có label vừa đủ để xác định nguồn hoặc pipeline, chẳng hạn `service`, `environment`, `source`. Tránh đưa `event_id`, `request_id` hay user ID vào label Prometheus vì cardinality có thể tăng rất nhanh.

Ví dụ, nếu `telemetry_duplicate_events_total` đếm số bản sao bị loại và `telemetry_events_received_total` đếm tổng số sự kiện tiếp nhận, tỷ lệ bản sao trong cửa sổ năm phút có thể được ước tính như sau:

```promql
sum(rate(telemetry_duplicate_events_total[5m]))
/
clamp_min(sum(rate(telemetry_events_received_total[5m])), 1)
```

Có thể cảnh báo khi tỷ lệ này vượt ngưỡng trong một khoảng thời gian đủ dài:

```yaml
groups:
  - name: telemetry-data-quality
    rules:
      - alert: TelemetryDuplicateRateHigh
        expr: |
          (
            sum(rate(telemetry_duplicate_events_total[5m]))
            /
            clamp_min(sum(rate(telemetry_events_received_total[5m])), 1)
          ) > 0.01
        for: 10m
        labels:
          alert_class: data_quality
          severity: warning
          team: observability
        annotations:
          summary: "Tỷ lệ sự kiện telemetry trùng lặp cao"
          description: "Hơn 1% sự kiện tiếp nhận bị nhận diện là bản sao trong 10 phút."
          runbook: "/runbooks/observability/duplicate-telemetry"
```

Ngưỡng 1% và thời gian 10 phút chỉ là ví dụ. Hãy đo baseline theo từng nguồn và hiểu cách metric được tăng trước khi áp dụng. Nếu counter `received` đã loại bản sao trước khi tăng, mẫu số cần đổi sang số sự kiện đầu vào thô để tỷ lệ có ý nghĩa. Khi không có lưu lượng, phép chia với `clamp_min` tránh lỗi chia cho 0 nhưng không thay thế cảnh báo nguồn không hoạt động.

Nên có thêm kiểm tra freshness, completeness và validity. Ví dụ, cảnh báo nếu `telemetry_source_lag_seconds` vượt ngưỡng trong thời gian đủ lâu; hoặc so sánh timestamp hiện tại với `telemetry_source_last_seen_timestamp_seconds` để phát hiện nguồn im lặng. Ngưỡng cần tính theo lịch gửi, độ trễ mạng và thời gian xử lý bình thường của từng nguồn.

## 6. Phân biệt lỗi dữ liệu với sự cố dịch vụ

Khi dữ liệu đầu vào bị lỗi, đội trực có thể nhận một cảnh báo trông giống sự cố dịch vụ. Cần phân loại rõ hai trường hợp:

- **Dịch vụ thực sự suy giảm:** SLI hoặc kiểm tra độc lập xác nhận người dùng đang bị ảnh hưởng.
- **Tín hiệu giám sát không đáng tin cậy:** dữ liệu bị trùng, thiếu, cũ hoặc mâu thuẫn nên chưa thể kết luận trạng thái dịch vụ.

Không nên biến dữ liệu thiếu thành giá trị khỏe mạnh mặc định. Nếu metric biến mất, kết quả đúng có thể là “không xác định” thay vì `0` hoặc `1`. Tương tự, không nên tự động coi hai nguồn bất đồng là bằng chứng dịch vụ hỏng; hãy phát cảnh báo chất lượng dữ liệu, kiểm tra nguồn và dùng tín hiệu độc lập để xác nhận tác động.

Định tuyến cảnh báo chất lượng dữ liệu tới owner của pipeline, collector hoặc nền tảng observability. Cảnh báo tác động người dùng tiếp tục được định tuyến tới đội sở hữu dịch vụ. Nếu hai cảnh báo cùng thuộc một sự cố, có thể grouping theo `service`, `environment` và loại sự cố để đội trực thấy ngữ cảnh liên quan. Inhibition chỉ nên áp dụng khi quan hệ phụ thuộc đã rõ; đừng để cảnh báo chất lượng dữ liệu bị che bởi cảnh báo dịch vụ hoặc ngược lại, vì cả hai đều có thể cần hành động riêng.

Runbook cho cảnh báo chất lượng dữ liệu nên hướng dẫn kiểm tra nguồn phát, collector, hàng đợi, retry, schema version, timestamp và số liệu trước/sau deduplication. Sau khi sửa pipeline, xác minh dữ liệu mới đã ổn định và xác định có cần replay/backfill hay tính lại SLI trong khoảng thời gian bị ảnh hưởng không.

## 7. Quy trình điều tra và khắc phục

Khi phát hiện dữ liệu trùng hoặc tín hiệu mâu thuẫn, hãy đi theo trình tự có thể kiểm chứng:

1. **Khoanh vùng:** xác định service, environment, source, metric hoặc loại sự kiện bị ảnh hưởng và thời điểm bắt đầu.
2. **Đối chiếu dữ liệu gốc:** kiểm tra event ID, payload hash, event time, ingestion time, schema version và metadata của collector.
3. **Xác định cơ chế phát sinh:** retry, replay, consumer redelivery, nhiều scraper, thay đổi schema, sai đơn vị hay sai đồng hồ.
4. **Định lượng ảnh hưởng:** tính số bản sao, tỷ lệ bản ghi không hợp lệ, độ trễ và khoảng thời gian SLI/SLO có thể bị sai.
5. **Khắc phục ở đúng tầng:** sửa idempotency ở consumer, cấu hình deduplication cho replica, chuẩn hóa schema hoặc sửa nguồn phát. Tránh vá bằng cách xóa label hay lọc bỏ mọi giá trị giống nhau.
6. **Phục hồi số liệu:** quyết định có cần replay, backfill hoặc tính lại báo cáo SLO; lưu dấu vết thay đổi để có thể giải thích chênh lệch.
7. **Xác minh:** theo dõi metric chất lượng dữ liệu, kiểm tra lại truy vấn và xác nhận cảnh báo không còn báo sai.

Nếu dữ liệu lỗi đã ảnh hưởng đến báo cáo SLO hoặc quyết định sự cố, cần ghi rõ khoảng thời gian và mức độ không chắc chắn. Không nên âm thầm sửa lịch sử mà không để lại dấu vết, vì người xem sẽ không giải thích được vì sao số liệu trước và sau khác nhau.

## 8. Kiểm thử trước khi đưa vào vận hành

Kiểm thử chất lượng dữ liệu nên bao gồm cả trường hợp bình thường và tình huống lỗi có chủ đích:

- Gửi lại cùng `event_id` nhiều lần và xác nhận tác động nghiệp vụ chỉ được xử lý một lần.
- Gửi hai sự kiện hợp lệ có payload giống nhau nhưng ID khác nhau và xác nhận cả hai vẫn được giữ.
- Gửi cùng ID với payload khác nhau và xác nhận xung đột được phát hiện hoặc cách ly.
- Replay một khoảng dữ liệu cũ và kiểm tra deduplication hoạt động theo thời hạn đã chọn.
- Gửi sự kiện sai thứ tự hoặc đến muộn để kiểm tra cách xử lý event time và ingestion time.
- Gửi metric cùng ý nghĩa nhưng khác đơn vị, label hoặc schema version để xác nhận bước chuẩn hóa.
- Ngừng một nguồn dữ liệu và xác nhận freshness/missing-source alert hoạt động.
- Làm cho hai nguồn báo trạng thái khác nhau và xác nhận cảnh báo bất đồng được định tuyến tới đúng owner.
- Kiểm tra trường hợp lưu lượng bằng không để quy tắc tỷ lệ không phát cảnh báo giả hoặc bỏ qua tình trạng pipeline ngừng hoạt động.

Hãy kiểm thử cả đường truyền thông báo: điều kiện kích hoạt, nhãn định tuyến, grouping, inhibition, người nhận và liên kết runbook. Một truy vấn phát hiện đúng vấn đề nhưng không tới đúng đội vẫn chưa hoàn thành mục tiêu vận hành.

## 9. Danh sách kiểm tra khi thiết kế cảnh báo chất lượng dữ liệu

Với mỗi nguồn dữ liệu quan trọng, hãy xác nhận:

- Có khóa sự kiện hoặc quy tắc nhận diện bản ghi trùng được định nghĩa rõ ràng không?
- Retry, replay và giao nhận ít nhất một lần có thể gây tác động lặp không?
- Có phân biệt bản sao nguyên trạng với phiên bản cập nhật hợp lệ không?
- Đơn vị, tên label, danh tính service, environment, timestamp và schema có thống nhất không?
- Có theo dõi số bản sao, bản ghi không hợp lệ, độ trễ, tính đầy đủ và nguồn ngừng gửi không?
- Khi dữ liệu không đáng tin cậy, hệ thống biểu diễn trạng thái không xác định như thế nào?
- Cảnh báo chất lượng dữ liệu có owner, mức độ ưu tiên, runbook và đường định tuyến rõ ràng không?
- Các trường hợp retry, duplicate, conflict, late arrival và source outage đã được kiểm thử chưa?

Dữ liệu trùng lặp và tín hiệu không nhất quán có thể làm sai cả phát hiện sự cố lẫn quyết định phản ứng. Khi danh tính sự kiện được xác định đúng, dữ liệu được chuẩn hóa theo hợp đồng và chất lượng pipeline được giám sát như một phần của vận hành, các cảnh báo SLI/SLO sẽ phản ánh dịch vụ đáng tin cậy hơn và đội trực có cơ sở tốt hơn để hành động.
