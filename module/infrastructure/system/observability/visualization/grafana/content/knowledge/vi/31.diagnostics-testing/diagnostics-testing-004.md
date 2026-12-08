# Kiểm tra thời gian, múi giờ và đơn vị khi số liệu hiển thị sai

## 1. Mục tiêu: xác định sai ở thời điểm, phép đo hay cách trình bày

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Chẩn đoán và kiểm thử**, bài này hướng dẫn **kiểm tra thời gian, múi giờ và đơn vị khi số liệu hiển thị sai**, nhằm phân biệt lỗi ở dữ liệu nguồn với lỗi ở query, dashboard hoặc formatter.

Một on-call mở dashboard Checkout và thấy đỉnh 5xx xuất hiện lúc 02:00 nhưng logs lại ghi 09:00; p95 hiển thị 250 ms ở một panel và 0.25 s ở panel khác; error ratio là 0.03 nhưng dashboard ghi 0.03% thay vì 3%; memory hiển thị 8.5 GB ở panel này và 8.5 Gb ở panel kia. Một trace có thể bắt đầu trước log vài phút dù cùng một request. Một SQL event có thể xảy ra trong ngày hôm qua nhưng dashboard lọc không ra khi chọn Today.

Những triệu chứng đó có thể đến từ các nguyên nhân rất khác nhau:
1. **Timestamp sai** ngay tại ứng dụng/collector hoặc ingest pipeline.
2. **Timezone bị diễn giải sai** khi lưu, query hoặc hiển thị.
3. **Clock skew** giữa các hosts.
4. **Đơn vị đo không thống nhất** giữa metric, query và panel.
5. **Field override/transform** làm đổi cách trình bày hoặc scale.
6. **Time range/step/window** khiến người xem hiểu sai khoảng dữ liệu.

Sau bài học, bạn có thể:
- Phân biệt event time, ingestion time, query evaluation time và display time.
- Hiểu UTC, Unix epoch, timezone của browser/dashboard và tác động của Daylight Saving Time (DST).
- Chẩn đoán timestamp của Prometheus, Loki, Tempo và SQL datasource.
- Kiểm tra seconds, milliseconds, microseconds, nanoseconds và các đơn vị bytes/bits/percent/rate.
- Phân biệt unit formatter với phép chuyển đổi giá trị thực trong query.
- Dùng Explore, Query Inspector, Inspect Data, field overrides và raw values để tìm sai lệch.
- Kiểm tra clock synchronization và timestamp parsing ở pipeline.
- Xây dựng quy trình kiểm thử có mốc thời gian và giá trị đã biết.

> **Phạm vi:** Tên field, macro, menu và loại unit tùy datasource/plugin/Grafana version. Các metric names và bảng SQL bên dưới là ví dụ. Trước khi sửa dashboard, xác minh schema thực tế và một vài mẫu dữ liệu có timestamp/value đã biết.

## 2. Bốn thời điểm cần phân biệt

Khi một event được quan sát trong Grafana, có ít nhất bốn khái niệm thời gian:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo clock của nguồn | Checkout ghi nhận HTTP 500 lúc 10:15:03 UTC |
| **Ingestion/received time** | Thời điểm collector/backend nhận dữ liệu | Loki nhận log lúc 10:15:05 UTC |
| **Query/evaluation time** | Timestamp mà query engine đánh giá biểu thức | Prometheus range query đánh giá tại mỗi step |
| **Display time** | Thời điểm được định dạng để hiển thị trên trục hoặc tooltip | Browser hiển thị 17:15:03 GMT+7 |

Một log đến trễ 2 phút có thể có event time là 10:15 nhưng ingestion time là 10:17. Một panel hiển thị 17:15 ở browser GMT+7 có thể hoàn toàn đúng nếu dữ liệu gốc là 10:15 UTC. Không nên “sửa timezone” chỉ vì hai mốc hiển thị khác nhau mà chưa xác định chúng đang biểu diễn thời điểm nào.

### 2.1. Luồng thời gian từ ứng dụng tới dashboard

```mermaid
flowchart LR
    A["Application event"] --> B["Timestamp tại producer"]
    B --> C["Collector / parser"]
    C --> D["Backend lưu event time"]
    D --> E["Grafana query range"]
    E --> F["Timezone + unit formatter"]
    F --> G["Browser axis / tooltip"]
```

Sai lệch có thể xuất hiện ở mỗi bước: producer dùng clock lệch hoặc timezone local không có offset; collector parse chuỗi timestamp theo timezone mặc định sai; backend dùng ingestion time thay event time; query lọc nhầm cột timestamp; Grafana dashboard chọn timezone khác kỳ vọng; panel format epoch seconds thành milliseconds hoặc đổi unit không đúng.

**Timezone của dashboard không sửa timestamp đã ghi sai tại nguồn.** Nó chỉ điều khiển cách thời điểm được diễn giải/hiển thị ở Grafana trong các trường hợp phù hợp.

## 3. UTC, Unix epoch và timezone

### 3.1. UTC là chuẩn để lưu và trao đổi thời điểm

UTC (Coordinated Universal Time) là mốc tham chiếu thống nhất. Hệ thống thường lưu hoặc truyền thời điểm dưới dạng:
- ISO 8601 có Z ở cuối: 2026-12-08T03:15:00Z.
- ISO 8601 có offset: 2026-12-08T10:15:00+07:00.
- Unix epoch: số lượng đơn vị thời gian tính từ 1970-01-01T00:00:00Z.

Hai chuỗi dưới đây chỉ cùng một instant nếu offset được hiểu đúng:

```text
2026-12-08T03:15:00Z
2026-12-08T10:15:00+07:00
```

Chúng khác cách biểu diễn, không khác thời điểm. Đừng tự cộng thêm 7 giờ vào timestamp đã có Z hoặc +07:00.

### 3.2. Epoch seconds, milliseconds, microseconds và nanoseconds

Một thời điểm có thể được biểu diễn ở các scale khác nhau:

```text
Unix seconds       1,700,000,000
Unix milliseconds  1,700,000,000,000
Unix microseconds  1,700,000,000,000,000
Unix nanoseconds   1,700,000,000,000,000,000
```

Các giá trị trên là ví dụ về scale, không phải timestamp của ngày hiện tại. Nếu một field milliseconds bị hiểu là seconds, thời điểm có thể nhảy tới tương lai rất xa. Nếu seconds bị hiểu là milliseconds, timestamp có thể rơi về năm 1970. Khi thấy log xuất hiện ở 1970 hoặc ở năm xa trong tương lai, hãy kiểm tra **scale của epoch** trước khi sửa timezone.

Không có một scale duy nhất áp dụng cho mọi giao thức:
- Grafana time range và nhiều HTTP APIs dùng epoch milliseconds hoặc timestamp ISO, tùy API.
- Prometheus sample timestamps và API có quy ước riêng; không suy scale chỉ từ một con số hiển thị.
- Loki lưu timestamps với độ phân giải cao; API/client có thể biểu diễn thời điểm ở các định dạng khác nhau.
- Tempo trace timestamps thường có độ chính xác cao; UI/query layer chuyển đổi theo backend/protocol.

Hãy kiểm tra tài liệu datasource và **Query Inspector request/response** khi cần xác định đơn vị chính xác.

## 4. Timezone của browser và dashboard

Grafana có thể hiển thị thời gian theo:
- **Browser time:** timezone của trình duyệt/hệ điều hành người xem.
- **UTC:** hiển thị theo UTC.
- **Named timezone:** timezone được chọn trong dashboard/settings nếu phiên bản hỗ trợ, ví dụ Asia/Ho_Chi_Minh hoặc Europe/Berlin.

Tên menu có thể khác giữa các phiên bản. Thường cần xem dashboard time settings hoặc dashboard options.

### 4.1. Khi nào nên dùng Browser, UTC hoặc named timezone?

| Chế độ | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Browser** | Dashboard cá nhân hoặc người xem cần giờ địa phương | Hai người ở hai timezone có thể thấy trục giờ khác nhau |
| **UTC** | On-call đa quốc gia, incident timeline, logs/traces correlation | Người trực địa phương phải quy đổi giờ vận hành |
| **Named timezone** | Đội vận hành một khu vực cần cùng giờ nghiệp vụ | DST và quy tắc timezone phải được hiểu rõ |

Một dashboard dùng chung nhiều vùng thường chọn UTC hoặc một timezone cố định được ghi rõ. Nếu dùng Browser time, title/description nên nhắc rằng giờ hiển thị phụ thuộc máy người xem khi timeline được chia sẻ qua ảnh chụp.

### 4.2. Timezone không phải time range

Time range Last 1 hour biểu diễn một khoảng thời gian tương đối; timezone chủ yếu ảnh hưởng cách hiển thị các mốc. Chuỗi 2026-12-08 10:00 không có offset là một thời điểm **mơ hồ** nếu không biết timezone. Cùng chuỗi đó với Z hoặc +07:00 mới xác định instant.

Khi so sánh hai dashboard:
1. Dùng cùng absolute time range nếu có thể.
2. Ghi timezone của từng dashboard.
3. Kiểm tra from/to trong Query Inspector.
4. So raw timestamps ở datasource.
5. Không chỉ so nhãn trục x trên screenshot.

## 5. Daylight Saving Time (DST) và giờ bị lặp hoặc bỏ qua

Một số khu vực thay đổi đồng hồ theo mùa:
- Khi bắt đầu DST, một khoảng giờ địa phương có thể **không tồn tại**.
- Khi kết thúc DST, một khoảng giờ địa phương có thể **xuất hiện hai lần** với hai UTC offsets khác nhau.

Ví dụ khái niệm tại một timezone có DST:

```text
01:30 trước khi đổi offset -> 00:30 UTC
01:30 sau khi đổi offset  -> 01:30 UTC
```

Hai nhãn 01:30 không nhất thiết cùng một instant. Nếu log chỉ lưu chuỗi 01:30 mà không có timezone/offset hoặc metadata đủ để phân biệt, dữ liệu có thể không thể khôi phục duy nhất.

Khuyến nghị:
- Lưu timestamp UTC hoặc ISO 8601 kèm offset.
- Giữ timezone nghiệp vụ riêng nếu cần báo cáo theo giờ địa phương.
- Không dùng chuỗi local timestamp không offset làm khóa thời gian.
- Khi aggregate theo giờ, xác định bucket theo UTC hay local business timezone.
- Kiểm tra các ngày chuyển DST khi dashboard báo cáo theo ngày/giờ.

Việt Nam hiện không áp dụng DST; tuy nhiên hệ thống đa vùng, người dùng browser ở quốc gia khác hoặc datasource đặt ở timezone khác vẫn có thể gặp vấn đề này.

## 6. Kiểm tra timezone của dashboard trong Grafana

Quy trình:
1. Mở dashboard và ghi lại timezone hiện tại.
2. Kiểm tra time picker đang dùng relative hay absolute range.
3. Chuyển sang UTC trong sandbox hoặc bản sao dashboard.
4. So cùng một event ở tooltip/annotation/logs.
5. Chuyển sang Browser hoặc named timezone để xác nhận chênh lệch chỉ là cách hiển thị.
6. Mở cùng dashboard bằng hai browser có timezone khác nhau nếu đang dùng Browser mode.
7. Kiểm tra dashboard title/description có ghi timezone hay không.
8. Reload và xác minh setting được lưu đúng nếu bạn có quyền chỉnh.

Nếu một event có instant 03:15Z, browser UTC+7 hiển thị 10:15; browser UTC hiển thị 03:15. Hai kết quả có thể đều đúng. Không chỉnh query cộng/trừ 7 giờ chỉ để hai screenshot giống nhau.

### 6.1. Annotation và alert timestamps

Annotations/alert events có thể đến từ datasource hoặc được tạo trong Grafana. Khi so với log:
- Kiểm tra timestamp gốc của annotation.
- Xem timezone dashboard.
- Xem alert evaluation time và event time nếu có cả hai.
- Kiểm tra clock của Alertmanager/application.
- Đừng giả định timestamp hiển thị trong notification luôn cùng timezone với browser đang mở dashboard.

## 7. Prometheus: sample time, evaluation time và scrape interval

Prometheus thu thập samples theo scrape interval. Một sample thường có timestamp được gán bởi Prometheus tại lúc scrape, hoặc timestamp từ exporter nếu cấu hình cho phép dùng timestamp của target.

Trong PromQL:
- Instant query đánh giá biểu thức tại một thời điểm.
- Range query đánh giá lặp lại tại các timestamps theo step.
- Range selector như [5m] lấy samples trong cửa sổ nhìn lại.
- Step không phải scrape interval và không phải timezone.
- time() trả thời điểm evaluation theo Unix seconds.

Ví dụ kiểm tra thời gian hiện tại của query engine:

```promql
time()
```

Ví dụ metric giả định lưu Unix timestamp ở seconds:

```promql
app_last_success_timestamp_seconds
```

Nếu panel hiển thị giá trị này như một **duration**, unit sẽ sai ngữ nghĩa: đây là thời điểm tuyệt đối tính từ epoch, không phải số giây một công việc đã chạy. Để tính tuổi dữ liệu:

```promql
time() - app_last_success_timestamp_seconds
```

Kết quả thứ hai mới là **age/duration in seconds**. Có thể hiển thị bằng unit seconds hoặc duration phù hợp. Nếu exporter metric thật dùng milliseconds, phải scale đúng trước khi trừ.

### 7.1. Scrape interval và khoảng thời gian hiển thị

Nếu scrape interval là 30 giây, dashboard step 1 giây không tạo thêm 29 samples thật ở giữa hai lần scrape. PromQL có thể đánh giá biểu thức nhiều lần và dùng lookback/staleness semantics, nhưng dữ liệu quan sát gốc vẫn bị giới hạn bởi cadence thu thập.

Nếu panel có khoảng trống:
- Xem target scrape status và sample timestamps.
- Kiểm tra scrape interval, scrape timeout và missed scrapes.
- Kiểm tra staleness/lookback và query range.
- Kiểm tra timezone chỉ sau khi xác nhận timestamp đúng.
- Không lấp khoảng trống thành zero nếu ý nghĩa là **không có sample**.

### 7.2. Counter, gauge và rate có đơn vị khác nhau

| Metric | Dữ liệu raw | Query/ý nghĩa | Unit nên cân nhắc |
| --- | --- | --- | --- |
| http_requests_total | Counter requests | rate(...[5m]) | requests/s |
| process_cpu_seconds_total | Counter CPU time | rate(...[5m]) | CPU-seconds/s, thường diễn giải cores |
| process_resident_memory_bytes | Gauge memory | Giá trị trực tiếp | bytes |
| http_request_duration_seconds_sum | Counter tổng latency | rate(sum)/rate(count) | seconds/request |
| app_last_success_timestamp_seconds | Epoch timestamp | time() - metric | seconds ago |

Một lỗi thường gặp là đặt unit requests cho rate(http_requests_total[5m]), dù kết quả là requests/second. Tên panel và unit phải nói đúng **đại lượng đang query**, không chỉ tên metric gốc.

## 8. Loki: timestamp của log line và thời điểm ingest

Log thường có ít nhất:
- Timestamp do ứng dụng ghi vào message/structured field.
- Timestamp mà collector/parser gán cho log entry.
- Timestamp backend nhận và lưu entry.
- Timestamp hiển thị ở Logs panel/Explore.

Nếu pipeline không parse đúng timestamp từ log, hệ thống có thể dùng timestamp nhận/ingest theo cấu hình. Khi log đến trễ, dashboard có thể đặt event ở thời điểm ingest thay vì lúc sự kiện thực sự xảy ra.

### 8.1. Ví dụ log timestamp có timezone rõ

```json
{
  "timestamp": "2026-12-08T03:15:00.125Z",
  "level": "error",
  "service": "checkout",
  "message": "payment dependency timeout"
}
```

Chuỗi ISO trên là UTC. Nếu log ghi 2026-12-08 10:15:00 mà không có offset, pipeline phải có **quy ước rõ** rằng chuỗi đó thuộc timezone nào. Không để các collector khác nhau tự diễn giải theo timezone của máy chạy.

### 8.2. Chẩn đoán log lệch giờ

1. Lấy một log entry có thời gian xảy ra đã biết.
2. Đọc raw timestamp trong log body.
3. Kiểm tra pipeline stage/parser đang chọn field nào làm timestamp.
4. Xem timezone/format được khai báo trong parser.
5. So timestamp entry mà Loki lưu/trả về với ingestion time.
6. Kiểm tra Grafana timezone đang hiển thị.
7. Xác minh cùng một log bằng API/Explore nếu được phép.

Nếu raw body đúng UTC nhưng Loki timestamp lệch 7 giờ, lỗi nhiều khả năng nằm ở parser/collector hoặc quy ước timestamp. Nếu timestamp backend đúng mà trục Grafana khác 7 giờ, kiểm tra display timezone trước.

### 8.3. LogQL range và rate không thay đổi timezone dữ liệu

```logql
sum by (service_name) (
  rate({environment="prod", service_name="checkout"} |= "timeout" [5m])
)
```

Query trên tính log lines/second trong cửa sổ 5 phút. Nó không chuyển timezone event và cũng không tự đổi log lines thành request rate. Nếu thời điểm log bị parse sai, thay rate window không sửa được gốc vấn đề.

## 9. Tempo: trace start time, span duration và clock skew

Một trace có:
- **Trace start time:** thời điểm bắt đầu trace.
- **Span start time:** thời điểm một operation bắt đầu.
- **Span duration:** khoảng thời gian operation tồn tại.
- **Parent/child relationship:** quan hệ nhân quả trong trace tree.
- **Ingestion time:** thời điểm backend nhận span/trace.

Nếu hai services có clock không đồng bộ, child span có thể hiển thị bắt đầu trước parent span hoặc nằm ngoài khoảng dự kiến. Cũng có thể do instrumentation tạo span timestamps không nhất quán, exporter buffering hoặc trace context bị nối sai.

### 9.1. Timestamp và duration là hai đại lượng khác nhau

Trace start time là một instant. Span duration là khoảng thời gian. Không gán cùng unit/format:
- Start time: datetime/timezone.
- Duration: milliseconds, microseconds hoặc seconds theo raw value và panel.
- Trace ID: định danh, không phải số thời gian.
- Span count: số lượng, không phải duration.

Nếu duration raw là 0.025 seconds, hiển thị 25 ms cần phép chuyển đổi/format đúng. Nếu raw đã là 25 milliseconds mà lại nhân 1.000, sẽ thành 25.000 ms sai.

### 9.2. Correlate metrics, logs và traces

Khi cùng incident xuất hiện:
- Prometheus metric spike.
- Loki log error.
- Tempo trace latency.

Hãy so chúng trên cùng **absolute time range**, thống nhất timezone display, rồi so event timestamps thực tế. Nếu lệch đều 7 giờ, nghi vấn timezone parsing/display. Nếu lệch vài giây và biến động theo host, kiểm tra clock skew. Nếu log timestamp đúng nhưng trace đến trễ, phân biệt event time và ingestion time.

## 10. Clock skew: timezone đúng nhưng đồng hồ host vẫn sai

Timezone chỉ là cách biểu diễn local time. **Clock skew** là đồng hồ hệ thống thực sự nhanh/chậm so với mốc chuẩn.

Nguồn sai lệch:
- Host/VM/container node không đồng bộ NTP.
- Máy ảo bị suspend/resume hoặc clock source bất ổn.
- Collector và application dùng clocks khác nhau.
- Instrumentation tạo timestamp từ clock wall time không phù hợp.
- Network/exporter buffering làm thời gian ingest cách event time.

Cách kiểm tra:
1. So clock host với nguồn NTP/chrony được tổ chức tin cậy.
2. Kiểm tra chronyc tracking, timedatectl hoặc công cụ quản trị tương đương **trên máy được phép**.
3. Xem metric clock offset nếu hạ tầng đã export và metric name đã được xác minh.
4. So cùng một request có trace context ở nhiều services.
5. Kiểm tra log event timestamp so với collector receive time.
6. Xác định clock skew có cố định hay tăng theo thời gian.

Không đưa lệnh chỉnh thời gian host vào dashboard runbook cho Viewer. Việc thay đổi system clock là thao tác quản trị hạ tầng, cần thực hiện qua quy trình của platform team.

### 10.1. Dấu hiệu phân biệt

| Dấu hiệu | Khả năng cao |
| --- | --- |
| Mọi panel lệch đúng một số giờ, raw UTC đúng | Display timezone |
| Chỉ logs của một service lệch 7 giờ | Parser/producer timezone của service |
| Một host lệch vài phút so với các hosts | Clock skew trên host |
| Log event đúng, ingestion muộn | Buffering/transport/ingest delay |
| Trace child bắt đầu trước parent vài giây | Clock skew hoặc instrumentation/context issue |
| SQL rows chỉ sai khi dùng Today | Timezone/session/boundary của SQL query |

## 11. Seconds, milliseconds, microseconds và nanoseconds

Đây là nhóm lỗi unit/time phổ biến nhất khi kết nối nhiều nguồn.

| Đại lượng | Ví dụ raw | Ý nghĩa |
| --- | ---: | --- |
| 1 second | 1 | Một giây |
| 1 millisecond | 1 | Một mili giây; 1/1.000 giây |
| 1 microsecond | 1 | Một micro giây; 1/1.000.000 giây |
| 1 nanosecond | 1 | Một nano giây; 1/1.000.000.000 giây |

Các con số raw trong bảng giống nhau nhưng đơn vị khác nhau. Không thể suy đơn vị từ con số đơn lẻ.

Ví dụ:
- 0.25 seconds = 250 milliseconds.
- 25 milliseconds = 0.025 seconds.
- 25000 microseconds = 25 milliseconds.
- 120000000 nanoseconds = 120 milliseconds.

Công thức chuyển đổi:

```text
milliseconds = seconds × 1,000
microseconds = seconds × 1,000,000
nanoseconds  = seconds × 1,000,000,000

seconds = milliseconds / 1,000
seconds = microseconds / 1,000,000
seconds = nanoseconds / 1,000,000,000
```

### 11.1. P95 latency: kiểm tra từ metric gốc

Nếu histogram metric là _seconds_bucket, kết quả histogram_quantile được tính bằng seconds. Ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

Khi panel hiển thị milliseconds, có hai cách rõ ràng:
- Giữ raw result seconds và chọn unit/formatter phù hợp với seconds, để người xem hiểu 0.25 s.
- Nhân kết quả với 1.000 trong query và chọn unit milliseconds, để giá trị raw là 250.

Không vừa nhân 1.000 trong PromQL vừa dùng một formatter/cấu hình đã tự scale theo quy ước khác mà không kiểm tra. Hãy xác minh **raw value** và **formatted value**.

### 11.2. Counter duration không phải timestamp

Metric process_cpu_seconds_total là counter tổng CPU time; rate(...[5m]) có đơn vị CPU-seconds/second, không phải thời điểm. Metric app_last_success_timestamp_seconds là Unix timestamp; lấy time() - metric mới tạo age. Cả hai tên đều chứa _seconds nhưng ngữ nghĩa khác nhau.

## 12. Percent: 0–1 khác 0–100

Giả sử error ratio là:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Kết quả raw 0.03 tương đương 3%. Có hai quy ước phổ biến:
- Fraction: 0.03 biểu diễn 3%.
- Percent points: 3 biểu diễn 3%.

Grafana có các lựa chọn unit percent tương ứng, ví dụ kiểu **Percent (0.0–1.0)** và **Percent (0–100)** tùy version. Chọn đúng kiểu raw:
- Raw 0.03 → percent formatter nhận fraction.
- Raw 3 → percent formatter nhận giá trị 0–100.

Nếu query đã nhân 100:

```promql
100 *
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

thì không dùng formatter dành cho fraction theo cách khiến giá trị bị nhân lần nữa. Một dashboard hiển thị 300% thường có thể do scale ×100 bị áp hai lần; hiển thị 0.03% khi raw 0.03 có thể do chọn unit 0–100 cho dữ liệu fraction.

**Không dùng percent unit để che một công thức ratio sai.** Numerator và denominator vẫn phải cùng scope/time window và xử lý No data đúng.

## 13. Bytes, bits, bytes/s và bits/s

Các unit dễ nhầm:
- **Byte (B)**: thường 8 bits.
- **bit (b)**: đơn vị truyền dữ liệu.
- **bytes/s**: tốc độ byte mỗi giây.
- **bits/s**: tốc độ bit mỗi giây.
- **KiB/MiB/GiB**: bội số nhị phân (1 KiB = 1.024 bytes).
- **KB/MB/GB**: bội số thập phân (1 kB = 1.000 bytes), tùy formatter/quy ước.

Ví dụ:
- process_resident_memory_bytes là bytes, không phải bits.
- rate(network_receive_bytes_total[5m]) là bytes/second.
- Nếu cần Mbps từ bytes/s: nhân 8 để ra bits/s, sau đó chia 1.000.000 để ra megabits/s theo hệ thập phân.

```promql
rate(network_receive_bytes_total[5m]) * 8
```

Nếu panel chọn unit bits/sec, raw value phải là bits/s. Nếu query raw bytes/s mà chọn bits/s nhưng không nhân 8, tốc độ hiển thị nhỏ hơn 8 lần. Ngược lại, nhân 8 rồi chọn bytes/s làm số lớn hơn 8 lần.

Không nhầm MB với MiB khi đối chiếu dashboard và hệ thống billing/network.

## 14. Rate, count, ratio và average: unit phải phản ánh query cuối

| Query/metric | Đại lượng | Unit/label phù hợp |
| --- | --- | --- |
| http_requests_total | Tổng requests tích lũy | requests |
| rate(http_requests_total[5m]) | Tốc độ requests | requests/s |
| increase(http_requests_total[5m]) | Requests tăng trong window | requests trong window |
| rate(errors_total[5m]) | Tốc độ lỗi | errors/s |
| errors / requests | Fraction | percent 0–1 hoặc ratio |
| 100 * errors / requests | Percent points | percent 0–100 |
| avg latency seconds | Thời gian trung bình | seconds hoặc ms sau conversion |
| histogram_quantile(...) với _seconds_bucket | Quantile latency | seconds |
| rate(bytes_total[5m]) | Throughput | bytes/s |

Đừng lấy unit từ metric name gốc rồi áp vào query đã biến đổi. Mỗi phép toán có thể làm thay đổi thứ nguyên:
- Counter → rate: count chuyển thành count/time.
- Byte counter → rate: byte/time.
- Duration sum / request count: time/request.
- Error count / total count: ratio.
- Timestamp trừ timestamp: duration.

### 14.1. Dimensional analysis trước khi đặt unit

Một cách kiểm tra:
1. Viết đơn vị của từng input.
2. Theo dõi đơn vị qua phép cộng/trừ/nhân/chia.
3. Kiểm tra denominator không có unit hoặc có unit phù hợp.
4. Xác định query có trả per-second, per-request hay total.
5. Chọn field unit theo **đầu ra cuối**.

Ví dụ average latency:

```promql
sum(rate(http_request_duration_seconds_sum[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
```

Tử số có seconds/second, mẫu số có requests/second; kết quả là seconds/request. Nó không phải seconds/second và cũng không phải request rate.

## 15. Field unit, Standard options và overrides trong Grafana

Trong panel editor, các khu vực **Standard options** và **Field overrides** có thể điều khiển:
- Unit.
- Decimals.
- Min/Max.
- Display name.
- Thresholds.
- Color/field display.

Những cài đặt này có thể làm một field hiển thị khác field còn lại dù cùng raw value. Khi một panel sai:
1. Mở Edit panel.
2. Xem query và Inspect Data để lấy raw values.
3. Xem Unit ở Standard options.
4. Xem Overrides có áp riêng cho field/series không.
5. Xem Transformations có nhân/chia/rename/Reduce không.
6. Kiểm tra panel có nhiều fields với units khác nhau không.
7. Đối chiếu với panel khác bằng cùng query và raw value.
8. Sửa đúng lớp gây sai rồi Save.

### 15.1. Unit formatter không thay thế conversion có chủ đích

Ví dụ raw value 0.25 seconds:
- Muốn hiển thị 0.25 s, dùng unit seconds.
- Muốn raw/output là 250 ms, nhân 1000 trong query/transform rồi dùng unit milliseconds.
- Không chỉ đổi tên field thành ms mà giữ raw seconds rồi tuyên bố dữ liệu đã đổi.

Một số formatters có thể tự chọn prefix/scale để trình bày; điều đó vẫn là **formatting** dựa trên unit. Hãy xác nhận raw values để tránh chuyển đổi hai lần.

### 15.2. Panel có nhiều units

Không đặt RPS, p95 seconds và memory bytes vào cùng một trục số như thể cùng đơn vị. Tách panels hoặc dùng visualization hỗ trợ nhiều axes có nhãn rõ. Dual-axis có thể dùng trong trường hợp hợp lý, nhưng dễ làm người xem so sánh sai độ dốc; ghi unit ở axis/title.
## 16. SQL datasource: timestamp with time zone và timestamp without time zone

Với PostgreSQL, hai kiểu dữ liệu thường gặp:
- `timestamp with time zone` (`timestamptz`): biểu diễn một instant; PostgreSQL chuẩn hóa và hiển thị theo timezone của session/client.
- `timestamp without time zone`: chỉ là date/time fields, không mang offset/timezone. Ý nghĩa phụ thuộc quy ước ứng dụng.

Nếu ứng dụng ghi UTC vào `timestamp without time zone`, đội vận hành phải ghi rõ convention đó. Một query/connection diễn giải cột theo local session timezone có thể làm sai khoảng lọc.

### 16.1. Khuyến nghị

- Ưu tiên kiểu lưu thời điểm có instant rõ (ví dụ `timestamptz`) khi schema phù hợp.
- Nếu schema cũ dùng timestamp-naive, xác nhận timezone convention và chuẩn hóa tại ingestion/query.
- Kiểm tra PostgreSQL session timezone và datasource configuration.
- Dùng macro Grafana như `$__timeFilter(event_time)` và `$__timeGroupAlias(event_time, '5m')` theo đúng datasource/plugin.
- Xem SQL thực tế trong Query Inspector, không giả định macro mở rộng theo timezone mong muốn.
- Khi dùng `AT TIME ZONE`, hiểu kiểu đầu vào/đầu ra của PostgreSQL và tránh áp dụng conversion hai lần.

Ví dụ truy vấn theo cột `timestamptz`:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  service,
  COUNT(*) AS requests
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY 1, service
ORDER BY 1, service;
```

Ví dụ kiểm tra session timezone (PostgreSQL):

```sql
SHOW TIME ZONE;
```

Không áp dụng `AT TIME ZONE 'UTC'` một cách máy móc lên `timestamptz` và `timestamp without time zone`; kết quả semantics khác nhau. Hãy thử bằng một instant đã biết, kiểm tra type và kết quả trước khi chỉnh production query.

### 16.2. Lỗi boundary tại nửa đêm

Dashboard chọn “Today” theo Browser timezone nhưng SQL lọc theo UTC day boundary có thể trả khác số hàng. Ví dụ ngày địa phương GMT+7 bắt đầu lúc 17:00 UTC ngày trước đó. Nếu báo cáo kinh doanh theo local day, hãy xác định **business timezone** và tạo boundary rõ ràng, không dựa vào nhãn “Today” mà không kiểm tra `from`/`to`.

## 17. Date picker, absolute range và query macros

Khi hai panel không khớp:
- Xem dashboard time picker.
- Xem panel time override/relative time.
- Kiểm tra time shift.
- Kiểm tra query sử dụng `$__timeFilter`, `$__range`, `$__from`, `$__to` hoặc macro riêng datasource.
- Xem Query Inspector để biết `from`, `to`, `interval`, `intervalMs`/step và query đã interpolate.
- Kiểm tra panel có cache/time shift hoặc query offset không.
- Đối chiếu cùng absolute range thay vì hai relative ranges mở ở thời điểm khác nhau.

Ví dụ một panel dùng Last 15m và panel khác override Last 1h; cả hai cùng hiển thị trên dashboard nhưng không cùng khoảng thời gian. Nếu compare số tổng, chúng không thể khớp.

### 17.1. Timezone trong SQL và browser có thể cùng tham gia

Một event có thể:
1. Lưu thành UTC instant trong PostgreSQL.
2. Query lọc bằng epoch `from/to` từ Grafana.
3. Database session hiển thị timestamp theo timezone session.
4. Grafana nhận timestamp và format theo dashboard/browser timezone.

Nếu cả database và Grafana đều convert thủ công, dữ liệu có thể bị cộng/trừ offset hai lần. Xác định rõ mỗi lớp đang trả về **instant hay local wall-clock text**.

## 18. Kiểm tra unit ở Prometheus, Loki và Tempo

### 18.1. Prometheus

- Đọc HELP/TYPE và metric name convention nếu có.
- Kiểm tra raw sample trong Explore.
- Kiểm tra query có `rate`, `increase`, `histogram_quantile` hoặc phép nhân/chia.
- Xem field unit/override và raw data.
- Xác minh scrape interval và histogram schema.

### 18.2. Loki

- Log timestamps là event timestamps theo pipeline/backend; body có thể chứa timestamp khác.
- `rate(log selector [5m])` biểu diễn log entries per second.
- `count_over_time` biểu diễn số log entries trong range.
- Không tự gọi các giá trị đó là HTTP requests/s hoặc error rate.
- Nếu parse JSON field duration, kiểm tra đơn vị field trước khi tính/format.

### 18.3. Tempo

- Trace/span start timestamps là instants.
- Span duration là khoảng thời gian.
- Sampling có thể khiến traces thiếu so với request counters.
- TraceQL filters trên duration cần unit/semantics phù hợp.
- Data links phải truyền đúng trace ID và time context khi cần.

Một dashboard tốt có thể hiển thị cùng incident bằng:
- Prometheus: 5xx requests/s.
- Loki: error log lines/s.
- Tempo: một trace duration 250 ms.

Ba con số có thể không bằng nhau vì chúng đo **ba loại sự kiện khác nhau**. Correlate bằng service/time/trace ID, không ép các giá trị thành cùng một unit.

## 19. Quy trình chẩn đoán tổng hợp

```mermaid
flowchart TD
    A["Số liệu hiển thị sai"] --> B{"Lệch trục thời gian?"}
    B -->|Có| C["So raw timestamp, epoch scale, event/ingest time"]
    C --> D["Kiểm tra browser/dashboard timezone và DST"]
    D --> E["Kiểm tra producer/collector clocks"]
    B -->|Không| F{"Sai magnitude hoặc unit?"}
    F -->|Có| G["Đọc raw value và unit metric"]
    G --> H["Theo dõi phép tính query/transform"]
    H --> I["Kiểm tra field unit/override/format"]
    F -->|Không| J["Kiểm tra time range, step, filters và data shape"]
    E --> K["Đối chiếu cùng một event ở source và Grafana"]
    I --> K
    J --> K
```

Thứ tự khuyến nghị:
1. Chọn một event/sample có giá trị và thời điểm đã biết.
2. Xác định nguồn và schema.
3. Đọc raw value + raw timestamp.
4. Kiểm tra query expression, time range và units của phép toán.
5. Kiểm tra transformations và field overrides.
6. Kiểm tra timezone hiển thị.
7. Kiểm tra clock sync/parser nếu sai lệch vẫn còn.
8. Sửa ở đúng lớp, test lại bằng cùng mẫu.
## 20. Kiểm tra transformations và field overrides theo thứ tự

Một panel có thể hiển thị sai dù datasource trả đúng dữ liệu. Ví dụ query trả 0.25 seconds, transformation nhân field với 1.000, field override lại dùng unit seconds và Display name ghi p95 ms. Kết quả cuối cùng vừa sai số vừa sai nhãn.

Quy trình kiểm tra:
1. Mở panel menu và chọn Inspect → Data.
2. Xác định frame/field nào chứa raw query result.
3. Mở Query Inspector để xem query đã interpolate và response.
4. Tắt lần lượt transformations trong bản sao dashboard để tìm phép biến đổi làm sai.
5. Xem Standard options và Field overrides theo từng field.
6. Kiểm tra Reduce/Join/Calculate field có thay đổi scale hoặc grain không.
7. So sánh raw value, transformed value và formatted value.
8. Chỉ sửa một lớp mỗi lần, lưu lại bằng chứng trước/sau.

### 20.1. Không dùng Display name để sửa unit

Đổi tên field từ latency_seconds thành latency_ms không làm giá trị seconds biến thành milliseconds. Tương tự, đổi tên requests thành requests/s không tạo ra phép rate. Tên field, description và unit cần phản ánh phép tính thực tế.

### 20.2. Thresholds cũng cần đúng scale

Nếu error ratio raw là 0.03 (3%) mà threshold đặt ở 5 theo thang 0–100, cảnh báo có thể không bao giờ chuyển màu như mong muốn. Nếu raw đã nhân 100, threshold 0.05 sẽ có nghĩa 0.05%, không phải 5%.

Đặt threshold theo cùng thang với raw/output field. Ghi rõ scale trong panel description hoặc alert rule description khi có nguy cơ nhầm.

## 21. So sánh cùng một sự kiện qua metrics, logs và traces

Khi kiểm tra correlation:
1. Chọn một event có timestamp rõ ràng.
2. Ghi UTC instant và local display time.
3. Xác định service, environment, trace ID nếu có.
4. Tìm metrics ở cùng time range.
5. Mở Loki logs bằng selector phù hợp.
6. Mở Tempo trace bằng trace ID.
7. Đối chiếu event time, ingestion time và span duration.

Ví dụ một request giả định:
- Request bắt đầu lúc 03:15:00.000 UTC.
- Prometheus ghi nhận counter ở scrape kế tiếp lúc 03:15:00.800 UTC.
- Application log ghi event time 03:15:00.100 UTC nhưng Loki nhận lúc 03:15:02 UTC.
- Trace span duration là 250 ms.

Những mốc này không cần trùng nhau tuyệt đối: Prometheus scrape có cadence, logs có transport delay, traces có span timing. Hãy so đúng loại thời gian và sai số mong đợi, thay vì ép mọi panel có cùng timestamp.

### 21.1. Data links và time context

Một data link từ metric sang Loki/Tempo nên truyền:
- Service/environment đã chọn.
- Time range đủ hẹp quanh event.
- Trace ID nếu metric/log có liên kết phù hợp.
- Dashboard UID/target đúng môi trường.

Nếu link truyền local wall-clock text nhưng đích hiểu UTC, thời gian có thể lệch. Ưu tiên tham số thời gian có instant rõ (epoch hoặc ISO có offset) theo cú pháp mà dashboard đích hỗ trợ. Kiểm tra URL thực tế trước khi dùng trong production.

## 22. Quy trình kiểm thử có timestamp và unit đã biết

Một phép kiểm thử tốt cần **test vector**: dữ liệu mẫu có thời điểm, giá trị và đơn vị đã biết trước. Không dùng cảm giác nhìn chart để kết luận.

### 22.1. Test vector thời gian

Dùng một sự kiện sandbox có thời điểm ISO rõ:

```text
Event ID:       diag-001
Event time:     2026-12-08T03:15:00Z
Local GMT+7:    2026-12-08T10:15:00+07:00
Ingestion time: 2026-12-08T03:15:02Z
Expected delay: 2 seconds
```

Khi dashboard dùng UTC, event phải nằm ở 03:15. Khi dùng Browser time GMT+7, event phải nằm ở 10:15. Thời gian ingest chậm 2 giây không nên làm mất event time nếu pipeline đã parse và lưu đúng timestamp.

### 22.2. Test vector unit

```text
latency raw:         0.25 seconds
expected display:    250 ms

error ratio raw:     0.03
expected display:    3%

memory raw:          8,589,934,592 bytes
expected display:    8 GiB (binary unit) hoặc giá trị tương đương theo formatter

network raw:         1,000,000 bytes/second
expected throughput: 8,000,000 bits/second = 8 Mbit/s
```

Các expected values phải được xác định theo unit formatter đang chọn. Ví dụ memory có thể được hiển thị theo đơn vị nhị phân hoặc thập phân; panel phải ghi rõ quy ước nếu đối chiếu billing hoặc capacity.

### 22.3. Test bằng synthetic metrics

Trong sandbox Prometheus, có thể tạo metric thử bằng exporter/test fixture được quản lý. Không cố ghi samples giả vào production. Ví dụ query minh họa khi fixture đã có metric:

```promql
diagnostics_latency_seconds
```

Đọc raw sample trong Explore, sau đó cấu hình panel unit seconds và milliseconds theo hai cách có kiểm soát. Xác minh một phép conversion duy nhất được áp dụng.

## 23. Case study: Checkout p95 và logs lệch giờ 7 tiếng

### 23.1. Triệu chứng

Một dashboard Checkout hiển thị:
- P95 latency tăng lúc 02:00.
- Loki Logs ghi lỗi payment timeout lúc 09:00.
- Tempo trace cho thấy span duration khoảng 250 ms.
- Panel p95 hiển thị 0.25 ms, trong khi trace hiển thị 250 ms.

On-call nghi ngờ lỗi pipeline observability và định chỉnh timezone toàn dashboard.

### 23.2. Kiểm tra từng lớp

| Kiểm tra | Kết quả giả định | Kết luận |
| --- | --- | --- |
| Dashboard timezone | UTC | Không tự giải thích log +7h |
| Browser timezone | Asia/Ho_Chi_Minh | 02:00 UTC tương ứng 09:00 local |
| Raw Prometheus query | 0.25 seconds | Query đang trả seconds |
| Field unit p95 | milliseconds nhưng query không nhân 1.000 | Formatter hiển thị 0.25 ms sai |
| Raw Loki timestamp | 2026-12-08T02:00:10Z | Timestamp backend đúng UTC |
| Log body timestamp | Có Z ở cuối | Không phải chuỗi local mơ hồ |
| Tempo span duration | 250 ms | Khớp 0.25 seconds |
| Clock offset | Trong ngưỡng vận hành | Chưa có bằng chứng clock skew |

### 23.3. Sửa đúng hai vấn đề riêng biệt

**Vấn đề thời gian:** dashboard UTC hiển thị 02:00; browser GMT+7 hiển thị 09:00. Đây là cùng một instant, không cần cộng 7 giờ vào PromQL hoặc LogQL.

**Vấn đề latency:** raw Prometheus p95 là 0.25 seconds. Chọn unit seconds để hiển thị 0.25 s, hoặc nhân 1.000 trong query và chọn milliseconds để hiển thị 250 ms. Không làm cả hai.

### 23.4. Kiểm chứng sau sửa

- Dùng cùng absolute time range.
- Mở Inspect Data và xác nhận raw p95.
- So tooltip/axis theo UTC và Browser timezone.
- Mở Loki log theo cùng instant.
- Mở Tempo trace và kiểm tra span duration.
- Kiểm tra title/description có ghi timezone và unit.
- Reload dashboard bằng Viewer.

**Bài học:** một dashboard có thể đồng thời có một khác biệt timezone hoàn toàn hợp lệ và một lỗi unit thực sự. Không sửa cả hai bằng một thao tác đổi timezone.

## 24. Bài thực hành: chẩn đoán thời gian và đơn vị trong sandbox

Thực hiện trên Grafana sandbox hoặc dashboard bản sao có quyền chỉnh. Không sửa timestamp hệ thống hoặc pipeline production chỉ để thử nghiệm.

### Bước 1 — Chọn một panel có timestamp

Chọn panel Time series hoặc Logs có một event test đã biết. Ghi time range, dashboard timezone, browser timezone và timestamp raw nếu có.

### Bước 2 — So UTC và Browser time

Chuyển dashboard sang UTC trong bản sao. Ghi thời điểm hiển thị. Chuyển sang Browser time GMT+7 hoặc timezone test khác. Xác nhận chênh lệch là cách hiển thị của cùng instant.

### Bước 3 — Kiểm tra Query Inspector

Ghi các tham số:
- from/to.
- interval/step.
- Query đã interpolate.
- Timestamp/value trong response.
- Errors hoặc warnings.

Không chia sẻ request chứa credentials hoặc internal identifiers ngoài nơi được phép.

### Bước 4 — Kiểm tra Prometheus timestamp semantics

Dùng query time() trong Explore. Đối chiếu metric timestamp kiểu epoch seconds với time() - metric để phân biệt absolute timestamp và age/duration. Nếu metric thực dùng milliseconds, ghi rõ phép scale trước khi trừ.

### Bước 5 — Kiểm tra unit latency

Dùng metric histogram seconds trong sandbox. So:
- Raw p95 = seconds.
- Panel unit seconds.
- Query nhân 1.000 và panel unit milliseconds.

Hai panel phải cho kết quả tương đương, ví dụ 0.25 s và 250 ms. Chỉ một phép conversion được áp dụng trên mỗi đường.

### Bước 6 — Kiểm tra percent scale

Tạo một error ratio raw 0.03. So unit Percent (0.0–1.0) với output đã nhân 100 và unit Percent (0–100). Xác nhận cả hai cách đều biểu diễn 3%, không phải 0.03% hoặc 300%.

### Bước 7 — Kiểm tra bytes và throughput

Dùng fixture memory/network có raw unit được biết. So bytes với bits/s. Ghi rõ conversion ×8 và phân biệt MB/GB với MiB/GiB.

### Bước 8 — Kiểm tra SQL timestamp

Nếu có PostgreSQL sandbox, kiểm tra SHOW TIME ZONE, kiểu cột event_time và một row test có instant biết trước. So kết quả với Grafana time picker theo UTC và local timezone. Không thay schema production.

### Bước 9 — Kiểm tra Loki timestamp parsing

Chọn một log JSON test có ISO timestamp kèm Z. So raw body timestamp, Loki entry timestamp và browser display time. Nếu khác, kiểm tra parser stage và ingestion delay.

### Bước 10 — Kiểm tra Tempo trace

Mở trace ID của event test. Ghi trace start time, span start time và duration. So duration với unit panel và event time của logs. Xem xét sampling/retention nếu trace không tìm thấy.

### Bước 11 — Kiểm tra transformations và overrides

Mở Inspect Data, kiểm tra raw/transformed/formatted values. Tắt từng transformation trong bản sao để xác định phép biến đổi gây scale sai. Kiểm tra thresholds cùng thang raw values.

### Bước 12 — Viết kết quả

Báo cáo gồm:
- Dashboard UID và panel.
- Browser/dashboard timezone.
- Raw event timestamp, ingestion timestamp và expected display time.
- Raw value/unit, query expression và formatted value/unit.
- Query Inspector evidence.
- Root cause theo lớp.
- Thay đổi đã thử và kết quả.
- Regression checks trên Viewer, Logs và Traces.

## 25. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Log xuất hiện năm 1970 | Epoch milliseconds bị hiểu là seconds hoặc ngược lại | Kiểm tra timestamp scale |
| Event lệch đúng 7 giờ | Browser/dashboard timezone hoặc parser local time | So raw UTC và timezone display |
| Chỉ một service lệch giờ | Producer/parser của service | Kiểm tra log format và collector |
| Trace child trước parent | Clock skew hoặc instrumentation | So host clocks và span timestamps |
| SQL Today thiếu dữ liệu | Browser local day khác UTC day boundary | Kiểm tra from/to và session timezone |
| p95 0.25 hiển thị 0.25 ms | Raw seconds nhưng unit milliseconds | Chọn seconds hoặc nhân 1.000 |
| p95 thành 250.000 ms | Conversion ×1.000 bị áp hai lần | Kiểm tra query và transform |
| Error ratio 0.03% thay vì 3% | Chọn percent 0–100 cho raw fraction | Chọn unit fraction |
| Error ratio 300% | Raw đã nhân 100 nhưng formatter nhân tiếp | Xem raw value và unit |
| Memory nhỏ hơn 8 lần | Bytes bị hiểu là bits hoặc ngược lại | Kiểm tra unit B/b và conversion |
| Network throughput sai 8 lần | Thiếu hoặc thừa phép nhân 8 | Kiểm tra bytes/s và bits/s |
| Metric timestamp hiển thị như duration | Dùng epoch timestamp trực tiếp | Trừ time() để tính age |
| Rate hiển thị requests thay vì requests/s | Unit lấy từ counter gốc | Kiểm tra query rate |
| Panel này và panel kia lệch giờ | Timezone/time override khác nhau | So dashboard timezone và absolute range |
| Tooltip đúng nhưng trục giờ khác kỳ vọng | Browser time hoặc named timezone | Xem dashboard timezone |
| Log body đúng giờ nhưng Logs panel sai | Parser dùng field/timezone khác | Kiểm tra timestamp stage |
| Log tới trễ nhưng event time đúng | Ingestion delay | So event time với received time |
| No data sau đổi timezone | Query range/time boundary hoặc timezone conversion SQL | Inspect from/to và query |
| Percent threshold không kích hoạt | Threshold scale khác raw field scale | Đặt threshold cùng scale |
| Unit đúng nhưng số vẫn sai | Query semantics hoặc transformation sai | Đọc raw value và query |
| Datasource trả dữ liệu đúng, panel sai | Field override/transform/display config | Inspect Data và overrides |
| Screenshot khác giữa hai người | Browser timezone khác nhau | Dùng UTC/named timezone cố định |

## 26. Checklist trước khi phát hành dashboard

- [ ] Tôi phân biệt event time, ingestion time, evaluation time và display time.
- [ ] Timestamp được lưu/truyền với UTC hoặc offset rõ ràng.
- [ ] Tôi biết epoch field đang dùng seconds, milliseconds, microseconds hay nanoseconds.
- [ ] Dashboard timezone (Browser/UTC/named) được xác định và ghi rõ khi cần.
- [ ] Time range và panel override đã được kiểm tra bằng absolute range.
- [ ] Tôi đã xem DST nếu dashboard báo cáo ở timezone có thay đổi giờ.
- [ ] Clock synchronization của host/collector được kiểm tra khi nghi clock skew.
- [ ] Log parser chọn đúng timestamp field và timezone.
- [ ] SQL timestamp column type và session timezone đã được xác minh.
- [ ] Tôi phân biệt absolute timestamp với duration/age.
- [ ] Counter, rate, increase, ratio và quantile có unit đúng ngữ nghĩa.
- [ ] p95 seconds không bị format thành ms khi chưa conversion.
- [ ] Percent fraction 0–1 và percent points 0–100 không bị nhầm.
- [ ] Bytes/bits và bytes/s/bits/s được phân biệt.
- [ ] MB/GB và MiB/GiB được ghi đúng quy ước.
- [ ] Field units, Standard options và overrides được kiểm tra.
- [ ] Transformations không nhân/chia hoặc đổi field sai.
- [ ] Thresholds cùng thang với raw values.
- [ ] Prometheus, Loki và Tempo được so trên cùng absolute time range.
- [ ] Logs/metrics/traces không bị ép thành cùng một loại event count.
- [ ] Data links giữ đúng instant/time context và service/trace ID.
- [ ] Query Inspector/Inspect Data được dùng để kiểm tra raw values và timestamps.
- [ ] Đã test bằng synthetic event/value đã biết.
- [ ] Đã kiểm tra Viewer và reload dashboard.
- [ ] Có mô tả timezone, unit và nguồn dữ liệu đủ rõ cho người trực.

## 27. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — timezone:** Một event có timestamp 03:15Z. Vì sao browser GMT+7 hiển thị 10:15 mà không phải lỗi dữ liệu?

**Câu hỏi 2 — event vs ingestion:** Loki nhận log lúc 10:17 nhưng log body ghi event time 10:15. Hai thời điểm có ý nghĩa gì?

**Câu hỏi 3 — epoch:** Vì sao epoch milliseconds bị hiểu là seconds có thể đưa timestamp tới tương lai rất xa?

**Câu hỏi 4 — DST:** Vì sao một local time như 01:30 có thể xuất hiện hai lần vào ngày kết thúc DST?

**Câu hỏi 5 — Prometheus:** Metric app_last_success_timestamp_seconds là timestamp hay duration? Làm sao tính tuổi dữ liệu?

**Câu hỏi 6 — latency:** Histogram _seconds_bucket cho p95 raw 0.25. Muốn hiển thị 250 ms cần làm gì?

**Câu hỏi 7 — percent:** Raw ratio 0.03 có nghĩa gì? Khi nào dùng percent 0–1 và khi nào dùng percent 0–100?

**Câu hỏi 8 — bytes/bits:** 1.000.000 bytes/s tương đương bao nhiêu bits/s theo hệ thập phân?

**Câu hỏi 9 — SQL:** Vì sao timestamp without time zone có thể tạo sai lệch khi session timezone thay đổi?

**Câu hỏi 10 — traces:** Trace span duration và trace start time khác nhau ở điểm nào?

**Câu hỏi 11 — field overrides:** Đổi display name từ latency_seconds sang latency_ms có chuyển đổi số liệu không?

**Câu hỏi 12 — chẩn đoán:** Dashboard metrics và logs lệch 7 giờ, nhưng raw timestamps cùng là UTC. Cần kiểm tra lớp nào trước?

### 27.1. Đáp án định hướng

1. 03:15 UTC và 10:15 GMT+7 là cùng một instant; dashboard/browser đang định dạng theo timezone khác.
2. Event time là lúc sự kiện xảy ra; ingestion time là lúc backend nhận. Chênh 2 phút có thể do buffering/transport.
3. Giá trị milliseconds lớn hơn seconds 1.000 lần; diễn giải sai scale làm epoch vượt xa khoảng thời gian đúng.
4. Khi đồng hồ lùi một giờ, khoảng giờ local có thể lặp lại với hai UTC offsets.
5. Đây là Unix timestamp ở seconds. Tuổi dữ liệu là time() trừ timestamp, kết quả là duration seconds.
6. Giữ raw seconds và dùng unit seconds để hiển thị 0.25 s, hoặc nhân 1.000 rồi dùng unit milliseconds để hiển thị 250 ms.
7. 0.03 là fraction tương đương 3%. Dùng formatter nhận fraction cho raw 0–1; dùng percent 0–100 khi query đã nhân 100.
8. Nhân 8: 8.000.000 bits/s = 8 Mbit/s.
9. Timestamp-naive không chứa timezone; database/session có thể diễn giải theo local timezone khác nhau. Cần convention rõ hoặc lưu instant có offset.
10. Start time là một instant; duration là khoảng thời gian giữa start và end.
11. Không. Display name chỉ đổi nhãn; muốn chuyển đổi phải thực hiện phép tính và đặt unit đúng.
12. So dashboard/browser timezone và display formatter trước. Nếu raw backend timestamp đúng UTC, không chỉnh query cộng/trừ 7 giờ.

## 28. Tổng kết: sửa đúng lớp và giữ một mốc thời gian thống nhất

Khi số liệu Grafana hiển thị sai, hãy lần theo dữ liệu từ nguồn đến panel:
- **Thời gian:** phân biệt event, ingestion, evaluation và display time; lưu instant theo UTC/offset; kiểm tra timezone và DST.
- **Đồng hồ:** kiểm tra NTP/clock skew khi host timestamps thực sự lệch.
- **Metrics:** hiểu scrape time, query step, counter/gauge và timestamp metrics.
- **Logs:** xác minh timestamp parser và phân biệt event time với ingestion time.
- **Traces:** phân biệt span start time với duration và kiểm tra clock skew giữa services.
- **Đơn vị:** theo dõi thứ nguyên qua query; phân biệt seconds/ms, fraction/percent, bytes/bits và count/rate.
- **Grafana panel:** kiểm tra raw values, field units, overrides, transformations và thresholds.
- **Kiểm thử:** dùng event/value đã biết, cùng absolute range, Query Inspector và positive evidence.

**Ghi nhớ:** **timezone quyết định cách hiển thị một instant; unit quyết định cách diễn giải một giá trị; query quyết định đại lượng được tính.** Chỉ sửa đúng lớp sau khi đã xem raw timestamp, raw value và phép biến đổi. Một dashboard đáng tin cậy phải giúp hai người ở hai múi giờ hiểu cùng một sự kiện và đọc cùng một đơn vị, không cần đoán.



