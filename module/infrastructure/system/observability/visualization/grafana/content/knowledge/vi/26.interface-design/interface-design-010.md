# Dùng văn bản và hướng dẫn xử lý khi panel không có dữ liệu

Trong Grafana, **panel không có dữ liệu** không đồng nghĩa **ứng dụng khỏe**, cũng không luôn có nghĩa **ứng dụng hỏng**. Cùng một khoảng trống có thể bắt nguồn từ traffic bằng không, truy vấn sai, bộ lọc không khớp, datasource mất kết nối, telemetry ngừng gửi, thiếu quyền, sampling hoặc retention. Nếu không có lời hướng dẫn, người trực dễ đưa ra kết luận sai giữa sự cố.

Bài thuộc chương **Thiết kế giao diện** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard để truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Trọng tâm là **văn bản hỗ trợ (Text panel, mô tả, tiêu đề, liên kết, chú thích) và hướng dẫn hành động** khi panel trống.

> **Nguyên tắc:** Trạng thái trống tốt phải trả lời ba câu hỏi: **đang thiếu gì, có thể vì sao, và cần làm gì tiếp theo**. Không đổi No data thành 0/OK chỉ để dashboard trông xanh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **zero**, **null**, **No data**, **Error**, **Loading**, **Stale** và **Not applicable**.
2. Giải thích khi nào panel trống là kết quả hợp lệ và khi nào là mất observability.
3. Viết microcopy ngắn, có ngữ cảnh, không khẳng định nguyên nhân khi thiếu bằng chứng.
4. Tạo Text panel, panel description, value mappings và links tới runbook.
5. Hiểu rằng Text panel Markdown thường tĩnh, không tự phát hiện No data của panel khác.
6. Kiểm tra time range, variables, query, transformations, visualization và quyền truy cập.
7. Dùng Prometheus để phân biệt 0, missing series và scrape failures.
8. Dùng Loki/Tempo để kiểm tra sự vắng mặt của logs/traces, sampling và retention.
9. Phân biệt **service health** và **telemetry health**.
10. Thiết kế trải nghiệm No data có tính truy cập (accessibility), bảo mật, RBAC và provisioning.
11. Kiểm thử các tình huống telemetry vắng, không có traffic và query errors.
12. Xây quy trình xử lý, tiêu chí nghiệm thu và checklist bàn giao.

## 2. “Không có dữ liệu” thực sự là trạng thái gì?

Cần phân biệt **dữ liệu gốc** với **cách panel hiển thị**. Hai panel đều trống nhưng nguyên nhân có thể khác nhau.

| Trạng thái | Định nghĩa | Ví dụ | Câu nên hiển thị |
|---|---|---|---|
| **Giá trị 0 hợp lệ** | Đã đo được giá trị bằng 0 | Queue length = 0 | “Không có message đang chờ” |
| **Null/gap** | Series có khoảng thiếu mẫu hoặc field null | Scrape đứt quãng | “Thiếu mẫu trong khoảng này” |
| **No data / empty result** | Query không trả series/rows phù hợp | Nhãn service không match | “Chưa có dữ liệu phù hợp” |
| **Query/datasource error** | Query không chạy thành công | Timeout, syntax error, 403 | “Không thể tải dữ liệu từ nguồn” |
| **Loading** | Query chưa hoàn tất | Panel đang truy vấn | “Đang tải dữ liệu…” |
| **Stale/outdated** | Có mẫu cũ nhưng không còn đủ mới | Exporter ngừng gửi | “Dữ liệu có thể đã cũ” |
| **Not applicable** | Metric không có ý nghĩa với workload | Service không có queue | “Không áp dụng cho service này” |
| **Unknown** | Chưa đủ bằng chứng xác nhận khỏe/lỗi | Không có cả app metric và health probe | “Chưa xác định — cần kiểm tra nguồn” |

**Zero** là một quan sát hợp lệ; **No data** là thiếu kết quả; **Error** là truy vấn không thành công. **Stale** có thể là dữ liệu từng tồn tại nhưng không còn cập nhật. Không gộp chúng thành một trạng thái.

### 2.1. Traffic thật sự bằng 0

Một job chạy mỗi đêm có thể không nhận request ban ngày. Nếu request counter vẫn có series và `rate()` tính được 0, đây có thể là kết quả đúng. Hướng dẫn:

> “Không ghi nhận request trong 5 phút. Có thể bình thường với workload theo lịch; hãy đối chiếu lịch chạy.”

Không khẳng định service hỏng chỉ vì không có traffic.

### 2.2. Không có metric series

Service mới deploy có thể chưa có scrape target hoặc label trong query sai. Grafana không nhận series, chưa đủ căn cứ kết luận RPS bằng 0. Hướng dẫn:

> “Chưa tìm thấy metric cho service/khoảng thời gian đã chọn. Kiểm tra nhãn, trạng thái scrape và tên metric trong Explore.”

### 2.3. Backend trả lỗi

Prometheus timeout, Loki sai tenant hoặc Tempo trả lỗi truy vấn là **Error**, không phải giá trị 0 hay No data hợp lệ. Hướng dẫn mở Query inspector, xem quyền truy cập và tình trạng datasource.

### 2.4. Mất observability là sự cố riêng

Ứng dụng vẫn có thể phục vụ request khi exporter hỏng. Ingress metrics còn traffic nhưng RPS ứng dụng trống. Nếu tự biến null thành 0, dashboard che mất tình trạng mất telemetry. Với service quan trọng, nên hiển thị **scrape health, freshness hoặc heartbeat** cạnh health metrics.

## 3. Tìm nguyên nhân theo tầng

```mermaid
flowchart TD
    A["Panel thiếu dữ liệu"] --> B{"Query có báo lỗi?"}
    B -->|Có| C["Datasource / query / quyền / timeout"]
    B -->|Không| D{"Query trả series hoặc rows?"}
    D -->|Không| E["Time range / labels / ingest / retention"]
    D -->|Có| F{"Frame có giá trị hợp lệ?"}
    F -->|Không| G["Null / stale / transform / field type"]
    F -->|Có| H["Visualization / reduce / mappings"]
    C --> I["Explore + Query inspector + Inspect Data"]
    E --> I
    G --> I
    H --> I
```

Kiểm tra tuần tự:

1. **Instrumentation:** SDK, application, exporter có phát metrics/logs/traces không?
2. **Pipeline:** Prometheus scrape, Alloy/OTel Collector, relabel, remote write, sampling/drop.
3. **Backend:** Prometheus/Mimir, Loki, Tempo; kết nối, retention, tenant, quyền và query limits.
4. **Query:** Tên metric, LogQL/TraceQL, label matcher, time range, rate interval, aggregation.
5. **Data frames & transformations:** Field names/types, filter, join, reduce, field selection.
6. **Visualization:** Panel type, reduction và cách xử lý null/no value.
7. **UX:** Title, unit, color, description và hướng dẫn điều tra.

Không chữa lỗi ingest bằng value mapping; không đổ lỗi backend nếu một transformation đang loại bỏ mọi rows.

## 4. Viết thông điệp empty state có ích

### 4.1. Công thức ba phần

Một thông điệp tốt gồm:

1. **Điều biết chắc:** “Không có kết quả với service=checkout trong 15 phút.”
2. **Khả năng hợp lý:** “Có thể không có request, filter sai hoặc metric chưa được gửi.”
3. **Hành động:** “Mở Explore, kiểm tra scrape health hoặc chuyển sang dashboard nguồn.”

Nếu không có bằng chứng xác định nguyên nhân, dùng “có thể” hoặc “cần kiểm tra” thay vì “do X”. Không nhận xét người dùng đã thao tác sai trừ khi UI xác minh được điều đó.

### 4.2. Microcopy theo kịch bản

| Trường hợp | Nội dung ngắn | Hành động |
|---|---|---|
| Traffic bằng 0, có dữ liệu | “Không ghi nhận request trong khoảng chọn” | Kiểm tra lịch job và gateway traffic |
| Không có metric series | “Không tìm thấy metric phù hợp” | Kiểm tra service label và scrape |
| Query lỗi | “Không thể tải dữ liệu từ nguồn” | Query inspector, datasource/permissions |
| Không có log | “Chưa có log khớp bộ lọc” | Mở Explore, nới time range/filters |
| Không có trace | “Không tìm thấy trace khớp tìm kiếm” | TraceQL, sampling, retention |
| Dữ liệu cũ | “Mẫu mới nhất có thể đã quá cũ” | Kiểm tra exporter, collector |
| Thiếu quyền | “Không thể truy cập nguồn dữ liệu” | Liên hệ owner/quản trị |
| Không áp dụng | “Chỉ số này không áp dụng cho workload” | Xem metric khác |
| Zero hợp lệ | “Hàng đợi hiện không có phần tử chờ” | Không hành động khi đúng kỳ vọng |

Không dùng một mẫu “No data” cho mọi loại tín hiệu. Ví dụ không có ERROR logs có thể là tình huống bình thường; không có heartbeat trên một dịch vụ phải phát heartbeat liên tục có thể là sự cố.

### 4.3. Hướng dẫn phải thao tác được

Thông điệp kém: “Hãy kiểm tra cấu hình.”

Thông điệp tốt: “Mở **Explore → Prometheus**, thử query `up{job="checkout"}`, so label `job` với target, rồi kiểm tra scrape gần nhất.”

Nêu tên nơi kiểm tra, dấu hiệu cần tìm, bước tiếp theo nếu không có quyền và người sở hữu hệ thống. Một hướng dẫn chỉ nói “Liên hệ quản trị” nhưng không cho biết kênh/owner làm tăng thời gian xử lý.

### 4.4. Phân tầng độ dài

- **Trong chart hoặc Stat:** một trạng thái ngắn, không phải runbook.
- **Trong panel description:** 2–5 câu về phạm vi metric, cách đọc 0/No data, link.
- **Trong Text panel chung:** checklist 3–5 bước và link.
- **Trong runbook:** bảng chẩn đoán và lệnh/query chi tiết, owner, escalation, caveats.

Câu chữ phải có nghĩa khi đọc bằng screen reader hoặc khi màu sắc không hiển thị. Tránh ký hiệu chỉ có màu xanh/đỏ, chữ viết tắt khó hiểu và các tooltip không tìm được trên màn hình nhỏ.

## 5. Text panel, description và links

**Text visualization** trong Grafana phù hợp để đặt Markdown, tài liệu ngắn và liên kết. Dùng nó để diễn giải **cách đọc dashboard** và **cách xử lý panel trống**.

### 5.1. Cách tạo Text panel

Quy trình UI tổng quát; tên menu có thể khác theo phiên bản:

1. Mở dashboard với quyền Edit.
2. Thêm panel/visualization, chọn loại **Text**.
3. Đặt tiêu đề “Nếu panel không có dữ liệu”.
4. Chọn Markdown hoặc chế độ được phiên bản hỗ trợ.
5. Viết nội dung và liên kết chẩn đoán.
6. Đặt gần Overview hoặc ngay trước nhóm metrics cần hướng dẫn.
7. Save, reload và kiểm tra ở quyền Viewer.

Không cần tạo một Text panel lặp lại cạnh từng chart. Một khối hướng dẫn chung kết hợp mô tả riêng từng panel thường dễ dùng hơn.

### 5.2. Mẫu Markdown cho Text panel

```markdown
### Nếu panel chưa có dữ liệu

1. Kiểm tra **Time range** và **Environment / Service**.
2. Mở **Explore** từ panel để xem query và dữ liệu nguồn.
3. Với metrics: kiểm tra tên metric, scrape và độ mới.
4. Với logs/traces: kiểm tra filter, retention và sampling.

**Phân biệt:** 0 ≠ No data ≠ Query error.

[Runbook dịch vụ](https://example.invalid/runbooks/checkout)
[Quy ước dữ liệu](https://example.invalid/docs/observability)
```

Các địa chỉ `.invalid` chỉ để minh họa; phải thay bằng runbook/URL thực và kiểm tra quyền truy cập trước khi phát hành.

### 5.3. Hạn chế: Text panel thường là nội dung tĩnh

Trong Grafana tiêu chuẩn, Text panel Markdown **không tự phản ứng với tình trạng No data của một panel Time series khác** để tự ẩn/hiện lời hướng dẫn. Vì vậy không khẳng định “Text tự xuất hiện khi chart trống” nếu chưa có giải pháp và kiểm thử phiên bản tương ứng.

Thay vào đó:
- Đặt hướng dẫn “Nếu thiếu dữ liệu” luôn hiện nhưng gọn.
- Dùng **panel description** có nội dung ngữ cảnh riêng.
- Dùng một **Stat panel dựa trên query scrape/freshness** nếu muốn trạng thái động.
- Nếu có plugin render nội dung theo query, cần xác minh tính năng, bảo mật, edition/version và quyền trước khi phụ thuộc vào nó.

### 5.4. Công cụ văn bản khác nhau

| Thành phần | Phù hợp | Giới hạn |
|---|---|---|
| Text panel | Giải thích chung, legend, runbook | Thường tĩnh và tốn không gian |
| Panel description | Metric contract, lý do No data, unit | Người xem thường cần mở thông tin |
| Title | Câu hỏi vận hành, metric, phạm vi | Không chứa quy trình dài |
| Dashboard link | Runbook và dashboard điều tra | URL, variables và RBAC phải đúng |
| Data link | Truyền field/series value để drill-down | Cần dữ liệu và interpolation phù hợp |
| Annotations | Mốc deploy, sự cố trên trục thời gian | Không thay query hoặc tự xác nhận nguyên nhân |

### 5.5. Bảo mật Markdown/HTML

Text panel có các chế độ hiển thị Markdown/HTML tùy phiên bản và cấu hình. Grafana áp dụng sanitization để giảm XSS khi xử lý HTML. Không yêu cầu tắt tính năng sanitization toàn server chỉ để chạy script/iframe trong panel. Không để tokens, credentials, request payload, email cá nhân hoặc dữ liệu nhạy cảm trong Markdown hoặc link query parameters.

## 6. Đặt văn bản đúng chỗ

Một dashboard tốt phải cho người trực đọc trạng thái chính trước, rồi xem lý do và bước tiếp theo.

### 6.1. Ba tầng thông tin

- **Tầng Overview:** RPS, error, latency, freshness và một Text panel hướng dẫn ngắn.
- **Tầng panel:** title, unit, description và liên kết xử lý theo metric.
- **Tầng runbook:** decision tree, câu lệnh/query, owner, escalation và các caveats.

```text
┌─────────────────────────────────────────────────────────┐
│ Checkout / production               Time: Last 1 hour   │
├─────────────────────────────────────────────────────────┤
│ RPS         Error %      p95 latency     Data freshness  │
│ 120         0.4%         280 ms          Reporting       │
├─────────────────────────────────────────────────────────┤
│ Nếu panel trống: kiểm tra time range/filters và Explore. │
│ [Hướng dẫn điều tra] [Runbook] [Nguồn dữ liệu]            │
├─────────────────────────────────────────────────────────┤
│ Traffic by route           Errors by route              │
├─────────────────────────────────────────────────────────┤
│ Latency                    Logs / traces drill-down     │
└─────────────────────────────────────────────────────────┘
```

Giá trị trong sơ đồ chỉ minh họa bố cục, không phải số liệu production đã kiểm chứng.

### 6.2. Thông điệp phải khớp phạm vi lỗi

Nếu chỉ Logs panel không có dòng log, không đặt banner “Toàn bộ dashboard không có dữ liệu”. Phạm vi:
- Toàn dashboard: mất nhiều nguồn hoặc bộ lọc chung bất thường.
- Một nhóm: một datasource hoặc một vùng theo dõi lỗi.
- Một panel: query/field riêng không có giá trị.

### 6.3. Nhấn mạnh theo rủi ro thực tế

- Thông tin: batch job không chạy ngoài lịch.
- Cần kiểm tra: metric chưa có sau deploy.
- Cảnh báo: heartbeat/scrape biến mất nhiều phút.
- Lỗi: query timeout/permission denied.

Không biến mọi No data thành cảnh báo đỏ; cũng không hiển thị OK xanh khi mất telemetry.

## 7. No value, value mappings, thresholds và overrides

Grafana cho phép định dạng field, ánh xạ giá trị, đổi unit và ngưỡng. Tuy nhiên **định dạng không thay đổi sự thật dữ liệu**.

### 7.1. No value không phải query chữa lỗi

Trong các panel hỗ trợ Standard options, tùy chọn **No value** có thể đặt chuỗi thay thế khi field không có giá trị để hiển thị, ví dụ “Chưa có mẫu”. Nó **không tự khiến datasource trả series**, không giải quyết query errors và không nhất thiết thay thế được trạng thái No data ở cấp panel khi query trả hoàn toàn rỗng. Hành vi UI phụ thuộc loại visualization/version.

Quy trình kiểm tra:
1. Mở panel Edit.
2. Kiểm tra Standard options/No value nếu panel có hỗ trợ.
3. Đặt văn bản đúng semantics, ví dụ “Chưa có mẫu”.
4. Thử cả **field null trong một frame còn tồn tại** và **query trả 0 frames**.
5. So kết quả sau Save/reload; không mặc định hai trường hợp cùng cách hiển thị.

### 7.2. Value mappings dành cho giá trị có nghĩa

Ví dụ Stat panel biểu diễn kết quả scrape `up`:
- Giá trị `1`: “Scrape OK”.
- Giá trị `0`: “Scrape failed”.
- Không có giá trị: “Không xác định/Không có mẫu”.

Đây là **scrape health**, không phải application availability. Scrape OK không chứng minh API trả thành công; scrape failed không tự chứng minh service ngừng hoạt động.

Một ví dụ mapping khác cho queue length `0`: “Queue empty”. Không dùng mapping này cho No data; không có số đo queue không có nghĩa queue empty.

### 7.3. Threshold và màu sắc

- Chọn threshold theo ý nghĩa metric, không theo thẩm mỹ.
- Không tô xanh No data nếu chưa có bằng chứng tốt.
- Nếu một status panel trả 0/1/2 theo quy ước riêng, công bố đầy đủ ý nghĩa của cả ba mã.
- Dùng chữ và icon phù hợp kèm màu để người khó phân biệt màu vẫn đọc được.
- Xem panel preview với light/dark theme và nhiều kích thước.

### 7.4. Field overrides không giải quyết thiếu dữ liệu

Overrides hữu ích để đổi display name, unit, decimal và color cho series cụ thể. Nhưng nếu query không có field tương ứng, override không tạo field mới. Với nhiều series, kiểm tra override matcher đúng tên/label. Đừng làm một field không tồn tại “biến mất” khỏi sự chú ý chỉ bằng cách thay legend.

### 7.5. Null handling trong Time series

Time series có thể chọn cách nối hoặc thể hiện các khoảng trống. Nối qua null có thể làm đường liền mạch dù mẫu thực thiếu. Chỉ nối khi có lý do rõ và cách nội suy không làm sai ngữ nghĩa vận hành. Với dữ liệu gián đoạn quan trọng, thể hiện gap hoặc dùng freshness panel để người xem nhận thấy telemetry thiếu.

## 8. Phân biệt zero, missing series và scrape failure trong Prometheus

### 8.1. Request rate: zero khác empty vector

Giả sử ứng dụng phát Counter `http_requests_total` với labels `service` và `environment`:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
```

Có ba trường hợp:
1. **RPS = 0:** counter vẫn có series, đủ samples, không tăng trong cửa sổ.
2. **Không có kết quả:** thiếu series, thiếu samples cho `rate()`, target stale hoặc filter sai.
3. **Query error:** biểu thức không chạy được hoặc backend không trả kết quả hợp lệ.

Một counter không tăng chỉ nói rằng *số requests được ghi nhận theo metric đó* không tăng. Nó không tự chứng minh endpoint reachable hay không.

### 8.2. Kiểm tra scrape với `up`

Prometheus phát `up` cho scrape targets:

```promql
up{job="checkout"}
```

- `1`: lần scrape gần nhất được ghi nhận là thành công.
- `0`: lần scrape không thành công khi target còn được cấu hình.
- **Không có series:** target có thể không được discover, filter không match hoặc series đã stale/không có dữ liệu trong phạm vi truy vấn.

**Scrape OK khác application OK.** Exporter có thể trả metrics trong khi HTTP business endpoints đang trả lỗi.

### 8.3. Thiếu mẫu theo cửa sổ

```promql
absent_over_time(
  up{job="checkout"}[10m]
)
```

Hàm trả một vector có giá trị 1 **nếu không có bất kỳ mẫu nào** phù hợp trong 10 phút; nếu có mẫu, nó không trả series.

Caveats:
- `up=0` vẫn là một mẫu; không kích hoạt `absent_over_time`.
- Nếu có ba targets cho cùng job, một target mất nhưng hai target còn, query trên toàn job có thể không báo thiếu.
- Để phát hiện từng target mất, cần inventory/metadata của các target kỳ vọng; query chỉ dựa trên series hiện có không thể biết label values chưa từng xuất hiện.

Ví dụ kiểm tra metric ứng dụng không có mẫu:

```promql
absent_over_time(
  http_requests_total{
    service="checkout",
    environment="production"
  }[10m]
)
```

Kết quả 1 chỉ xác nhận **thiếu mẫu telemetry**, không khẳng định ứng dụng down.

### 8.4. Kiểm tra độ mới

Khi series còn hiện diện:

```promql
time() - timestamp(
  up{job="checkout"}
)
```

Query trả số giây kể từ timestamp của mẫu đang được chọn. Nếu series đã stale hoàn toàn, biểu thức có thể cũng không trả dữ liệu; cần thêm inventory/absence checking để bao phủ missing targets. Không dựa một freshness metric từ cùng backend khi chính backend đã mất kết nối.

### 8.5. Tránh fill zero vô điều kiện

Anti-pattern:

```promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
) or vector(0)
```

Phần `or vector(0)` có thể biến empty result thành 0. Đôi khi việc này hợp lý với một phép đếm báo cáo có contract “không hiện diện = không phát sinh”; nhưng trên dashboard health nó có thể che mất **mất scrape/ingestion** thành “không có requests”.

Ưu tiên:
- Panel đo traffic riêng.
- Panel đo scrape/freshness riêng.
- Để No data/Unknown khi thiếu nguồn.
- Chỉ fill 0 nếu có bằng chứng nguồn vẫn khỏe và contract định nghĩa như vậy.

### 8.6. Rate window và sample count

Với Counter, `rate()` cần nhiều mẫu trong một cửa sổ. Range quá ngắn so với scrape interval có thể trả empty dù metric được phát. Grafana hỗ trợ `$__rate_interval`:

```promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
```

Dùng cửa sổ phù hợp scrape interval, lưu lượng workload và mục tiêu cảnh báo. Cửa sổ dài giảm nhiễu nhưng làm spike ngắn bị làm mượt.

Đếm số mẫu:

```promql
count_over_time(up{job="checkout"}[10m])
```

Đây là **số mẫu scrape**, không phải số requests.

## 9. Khi Logs panel không thấy log từ Loki

Loki tìm log streams theo labels và log entries trong time range. **Không có dòng log** không có nghĩa không có request hoặc không có lỗi.

### 9.1. Nới bộ lọc có kiểm soát

```logql
{service_name="checkout", environment="production"}
|= "ERROR"
```

Nếu trống:
1. Bỏ bộ lọc `|= "ERROR"` để tìm bất kỳ log nào.
2. Xác nhận tên nhãn `service_name` và `environment` thực tế trong Loki.
3. Mở rộng time range tới lúc biết ứng dụng đã tạo logs.
4. Kiểm tra Alloy/collector/log shipper, tenant và retention.
5. Kiểm tra RBAC/permissions và Query inspector.
6. Nếu raw query có rows nhưng panel trống, kiểm tra transformations và field selection.

### 9.2. Log count không mặc định là failed requests

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
    |= "ERROR" [5m]
  )
)
```

Đây là số **log events** trong cửa sổ, không phải số request thất bại. Một request có thể ghi nhiều ERROR lines hoặc không ghi line nào. Nếu dashboard đang mô tả request availability, ưu tiên Counter HTTP/app metric có định nghĩa SLI rõ ràng.

Với JSON logs:

```logql
{service_name="checkout", environment="production"}
| json
| level="ERROR"
```

Cần kiểm chứng field `level` và giá trị `ERROR` được phát đúng, parser có chạy thành công, và nhãn có match.

### 9.3. Sự khác nhau giữa empty và error

Một stream có thể không tồn tại trong thời gian chọn hoặc chưa bao giờ có labels như query. Cả hai có thể trả empty result. Nhưng nếu Loki trả timeout, auth/tenant hoặc syntax error, cần hiển thị rõ **truy vấn lỗi**, không nói “không có logs”. Nên hướng dẫn chọn Explore, dùng Label browser và mở rộng time range trước khi kết luận.

## 10. Khi Traces panel không tìm thấy trace từ Tempo

Traces đại diện các requests được instrument và **được giữ sau sampling**. Có metrics RPS không đảm bảo luôn có trace cho một request cụ thể.

### 10.1. Query TraceQL đơn giản trước

```traceql
{ resource.service.name = "checkout" }
```

Khi có kết quả, thêm dần filter operation, duration, status. Nếu không có kết quả, kiểm tra resource service name, time range, ingest delay, tenant/permissions, sampling và retention.

### 10.2. Vì sao trace có thể vắng?

- Ứng dụng chưa instrument SDK hoặc chưa truyền trace context.
- Head/tail sampling loại nhiều requests.
- Collector không gửi spans hoặc Tempo ingest thất bại.
- Label service trong metrics khác attribute `resource.service.name` trong traces.
- Query limit, time range, filter hoặc retention không phù hợp.

Thông điệp phù hợp:

> “Không tìm thấy trace khớp bộ lọc. Hãy thử filter service đơn giản, mở rộng thời gian, kiểm tra sampling và Tempo ingestion nếu metrics vẫn ghi nhận traffic.”

### 10.3. Service Graph là nguồn metrics bổ sung

Service Graph view thường cần metrics sinh từ traces bằng Tempo metrics-generator hoặc Alloy/Collector, ghi vào backend Prometheus-compatible và được liên kết đúng trong Tempo datasource. Trace search hoạt động **không chứng minh** service graph metrics đã có. Không diễn giải graph trống là không tồn tại dependency.

### 10.4. Cùng một tình huống nhưng ba tín hiệu khác nhau

| Tín hiệu | Khi panel trống | Không được kết luận |
|---|---|---|
| Metrics | Mất scrape/series, thiếu samples hoặc query hẹp | “Traffic chắc chắn 0” |
| Logs | Không có event, log drop hoặc filter sai | “Service không có lỗi” |
| Traces | Sampling, instrumentation, ingest hoặc retention | “Request không xảy ra” |
| Service Graph | Chưa tạo metrics topology hoặc link sai | “Service không gọi dependency” |

Trong mỗi trường hợp, mô tả bằng chứng **chưa có**, không dùng một câu chung cho mọi nguồn.

## 11. Tách service health khỏi telemetry health

Một dashboard quan trọng cần trả lời **hai câu hỏi riêng**:

1. Dịch vụ có đáp ứng SLO, trả lời request với error/latency trong mức chấp nhận không?
2. Hệ thống thu thập và truy vấn telemetry có đang tạo dữ liệu đáng tin không?

| Service metrics | Telemetry metrics | Diễn giải an toàn |
|---|---|---|
| RPS/error/latency tốt | Scrape/ingest tốt | Có bằng chứng dịch vụ đang ổn trong phạm vi đo |
| RED xấu | Scrape/ingest tốt | Có bằng chứng người dùng bị ảnh hưởng |
| RED trống | Scrape/ingest lỗi | Chưa thể kết luận service; dùng nguồn độc lập |
| RED trống | Scrape tốt | Có thể thiếu request, metric name sai hoặc metric chưa được phát |
| Logs trống | HTTP metrics báo lỗi | Kiểm tra logging pipeline, không phủ nhận metric |
| Traces trống | HTTP metrics cho thấy traffic | Kiểm tra sampling, propagation và Tempo retention |

### 11.1. Telemetry health panels nên có gì?

- **Prometheus:** `up`, freshness, scrape failures, expected target coverage.
- **Collector/Alloy:** queue/backpressure, dropped telemetry, exporter errors nếu đã instrument.
- **Loki:** log shipper health, ingestion/rejection, khoảng mất log.
- **Tempo:** trace ingestion, processor/generator health và sampling configuration.
- **Backend:** query failures và latency, nếu có metrics của chính backend hoặc synthetic checks.

Điều quan trọng: nếu backend metrics mất kết nối, panel đo freshness từ cùng backend cũng có thể không chạy. Một dashboard không thể chứng minh độ sẵn sàng của chính nguồn đã mất chỉ bằng một query vào nguồn đó; cần fallback độc lập, chẳng hạn gateway metrics, synthetic probes hoặc status page.

### 11.2. Trạng thái tốt, xấu, không xác định và không áp dụng

Một status legend hiệu quả có thể là:
- **OK:** Có mẫu hợp lệ mới và đạt tiêu chí.
- **Degraded:** Có số đo nhưng vượt ngưỡng cảnh báo/thiếu một phần targets.
- **Critical:** Có số đo và chứng minh vượt ngưỡng nghiêm trọng.
- **Unknown:** Thiếu mẫu để đánh giá.
- **Not applicable:** Không có lý do đo metric đó trong workload.

Không ánh xạ Unknown sang OK. Nếu một group chứa nhiều service, cần giải thích phép aggregate: tất cả phải OK, một phần lỗi hay trung bình? Không cộng số lượng OK để che một instance quan trọng bị mất.

### 11.3. Định nghĩa mức mới có ý nghĩa

Freshness threshold cần gắn với:
- Scrape interval (ví dụ 15 giây hay 60 giây).
- Ingestion delay thường gặp.
- Tần suất workload tạo event (batch có thể chỉ phát mỗi giờ).
- Độ dài cửa sổ dashboard.
- Retention và query lookback.

Nếu log sự kiện chỉ xuất hiện khi lỗi, 10 phút không có log không phải dữ liệu cũ. Nếu heartbeat được cam kết mỗi phút, vắng 10 phút lại có ý nghĩa. Đừng dùng cùng một mốc stale cho mọi nguồn.

## 12. Quy trình kiểm tra trực tiếp trong Grafana

Khi người dùng báo “panel trống”, điều tra bằng dữ liệu thật thay vì sửa phần hiển thị trước.

### 12.1. Bước 1 — Xác minh scope

Ghi lại:
- Dashboard UID/tên, panel ID/title.
- Time range tuyệt đối với timezone.
- Environment, service, region, cluster, route variables.
- Datasource name/UID, tenant nếu có.
- Ảnh chụp hoặc câu lỗi nguyên văn nếu phù hợp, tránh lộ dữ liệu nhạy cảm.

Sau đó thử time range lớn hơn hoặc khoảng thời gian biết chắc đã có dữ liệu; kiểm tra panel có relative time override riêng không.

### 12.2. Bước 2 — Xem query thật

Dùng menu panel **Inspect → Query** hoặc **Query inspector** tùy Grafana version và quyền. Kiểm tra:
- Query sau khi nội suy variables.
- Datasource đã chọn.
- Response status và lỗi backend.
- Query duration, số series/frames trả về.
- Time range, interval/step, rate window.

Nếu PromQL có `service=~""` hoặc label không tồn tại, cần sửa variable selection. Nếu backend trả 403, không coi đây là no traffic.

### 12.3. Bước 3 — So query với dữ liệu trước transformations

Mở **Inspect → Data** nếu UI hỗ trợ và đối chiếu:
- Có frame hay rows không?
- Time field có kiểu time không?
- Value field có kiểu number/string đúng không?
- Có nhiều frames với schemas khác nhau không?
- Một transformation Filter/Join/Reduce có loại hết rows không?
- Field override/field selection có làm ẩn series không?

Nếu dữ liệu gốc có values nhưng panel không render, đừng đi khắc phục collector ngay. Xem loại visualization và transformation chain.

### 12.4. Bước 4 — Mở Explore

Mở query trong Explore, dùng cùng datasource và time range. Có thể thử:
1. Bỏ lần lượt điều kiện lọc.
2. Chạy selector metric/log stream đơn giản.
3. Kiểm tra labels/attributes gốc.
4. Mở rộng thời gian.
5. Xem raw records/samples trước aggregation.
6. So với nguồn độc lập.

Trong một môi trường nhiều tenant, query Explore bằng user khác có thể có quyền khác. Chỉ so sánh sau khi xác nhận quyền và tenant.

### 12.5. Bước 5 — Viết kết luận đúng mức

Kết luận mẫu:

> “Query tới Prometheus chạy thành công nhưng không có samples của http_requests_total cho service checkout trong 10 phút. Scrape target vẫn có up=1. Chưa thể xác nhận không có traffic; bước tiếp theo là kiểm tra instrumentation và so với gateway request counter.”

Mẫu này tách **sự kiện đã kiểm chứng** (query rỗng, up=1) khỏi **giả thuyết** (instrumentation/traffic). Không gán nguyên nhân khi chưa có bằng chứng.

## 13. Variables, time range và liên kết hành động

### 13.1. Variable không match là nguyên nhân thường gặp

Dashboard dùng `$service`, `$environment` hoặc `$cluster` có thể trả No data khi:
- Chọn giá trị đã bị xóa sau deployment.
- Variable options stale hoặc phụ thuộc variable khác.
- Multi-value được dùng với equality matcher.
- Label name trong Prometheus khác Loki/Tempo.
- Regex All value không khớp dự kiến.

Ví dụ PromQL dùng biến có Multi-value:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Nếu chỉ cho phép chọn một service và matcher exact được đảm bảo, `service="$service"` có thể phù hợp. Đừng trộn hai kiểu mà không kiểm tra Preview values và query sau interpolation.

### 13.2. Không giả định nhãn liên tín hiệu giống nhau

| Khái niệm | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` | Có thể `service_name` | `resource.service.name` |
| Environment | `environment` | Có thể `env` | Resource attribute |
| Cluster | `cluster` | `cluster` nếu pipeline đặt | Resource attribute |
| Trace ID | Thường không là metric label | Log field nếu instrument | Thuộc trace |

Dùng mapping chuẩn trong datasource/correlation configuration. Tránh copy thẳng matcher Prometheus sang LogQL/TraceQL mà chưa kiểm tra.

### 13.3. Link giữ bộ lọc và time range

Ví dụ URL tới dashboard dịch vụ chi tiết:

```text
/d/service-detail-uid/service-details?var-service=${service:percentencode}&var-environment=${environment:percentencode}&from=${__from}&to=${__to}
```

Đây chỉ là **mẫu**; UID và slug phải thay bằng dashboard thật. Kiểm tra time range được truyền đúng, URL-encode giá trị biến chứa ký tự đặc biệt, và người xem có quyền mở đích. Với Data link dựa trên row/field, chọn built-in field variable từ UI và preview URL, không tự giả định field tên `service` luôn có.

### 13.4. Link khi không có data field

Một điểm quan trọng: **Data link gắn với series/row có thể không có gì để bấm khi panel trả 0 rows**. Vì vậy, hướng dẫn xử lý No data nên có **dashboard link hoặc link trong Text panel luôn hiện**. Không dựa vào click một điểm trên chart đang rỗng.

### 13.5. Links tới Explore và runbook

Link nên có tên mô tả hành động:
- “Mở metric trong Explore”.
- “Kiểm tra trạng thái scrape”.
- “Mở logs cho service này”.
- “Xem traces cùng khoảng thời gian”.
- “Xem runbook khi thiếu telemetry”.

Không dùng “Click here” không rõ đích. Cân nhắc quyền Viewer và trường hợp người dùng không có quyền vào Settings/Connections: chỉ dẫn cách liên hệ team phụ trách thay vì bảo họ sửa datasource trực tiếp.

## 14. Runbook ngắn gắn với panel trống

Một runbook nên được viết theo trình tự quan sát → giả thuyết → kiểm tra → hành động → escalation.

### 14.1. Mẫu runbook

```markdown
# Panel [tên] không có dữ liệu

**Phạm vi:** Dashboard, panel, datasource, service và time range.
**Kỳ vọng:** Metric/log/trace có cần luôn hiện không?
**Dấu hiệu:** Zero / No data / Query error / Stale.

1. Xác minh time range và variables.
2. Mở Query inspector; ghi lại query và lỗi.
3. Chạy query trong Explore.
4. Kiểm tra scrape/ingest/retention và nguồn độc lập.
5. Nếu thiếu quyền, liên hệ owner thay vì thay config.

**Không kết luận:** No data không mặc định là 0 hoặc OK.
**Owner:** [nhóm chịu trách nhiệm]
**Escalation:** [kênh/đầu mối đã xác minh]
```

Các trường trong ngoặc vuông phải được tổ chức điền trước khi phát hành. Đừng gán địa chỉ/kênh giả rồi khiến người đọc liên hệ sai.

### 14.2. Decision tree thực hành

```mermaid
flowchart TD
  A["Panel trống"] --> B{"Lỗi truy vấn?"}
  B -->|Có| C["Xem Query inspector / quyền / backend"]
  B -->|Không| D{"Có series/rows trong Explore?"}
  D -->|Có| E["Kiểm tra frame, transform, field, panel type"]
  D -->|Không| F{"Có dấu hiệu telemetry đang gửi?"}
  F -->|Không/không rõ| G["Kiểm tra collector, scrape, ingestion, inventory"]
  F -->|Có| H["Kiểm tra time range, label, sampling, retention"]
  C --> I["Ghi bằng chứng và escalation"]
  E --> I
  G --> I
  H --> I
```

### 14.3. Mỗi bước phải có kết quả xác minh

Thay vì “Kiểm tra scrape” viết “Trong Explore, xem `up{job="checkout"}`: 1 = scrape thành công, 0 = scrape failed, không có series = cần xác minh discovery/time range; nếu thiếu target được kỳ vọng, mở hệ thống quản lý targets.”

Thay vì “Kiểm tra log” viết “Bỏ filter severity, chọn cùng service/environment, nới 30 phút; nếu vẫn không có dòng, kiểm tra log shipper và tenant.”

Thay vì “Kiểm tra trace” viết “Tìm resource.service.name, nới time range; xem sampling và Tempo retention trước khi kết luận không có request.”

## 15. Accessibility, RBAC và provisioning

### 15.1. Accessibility

- Viết trạng thái bằng chữ; không phụ thuộc chỉ vào đỏ/xanh hoặc biểu tượng.
- Bảo đảm contrast đủ với light/dark mode.
- Dùng title theo câu hỏi cụ thể: “Vì sao checkout RPS trống?” tốt hơn “Data”.
- Giữ cấu trúc heading/links trong Text panel rõ.
- Không dùng đoạn văn quá dài hoặc link không có nhãn.
- Thử dashboard trên màn hình nhỏ và khi trình duyệt phóng to.

### 15.2. Quyền xem và quyền khắc phục khác nhau

Viewer có thể xem dashboard nhưng không có quyền vào cấu hình datasource, Explore trong một số setup, hoặc không thể xem data source của tenant khác. Hướng dẫn phải có hai nhánh:
1. **Người xem được quyền query:** mở Explore/Query inspector và so dữ liệu gốc.
2. **Người xem thiếu quyền:** ghi lại dashboard, panel, time range và thông báo lỗi đã được phép chia sẻ; liên hệ owner/team điều hành.

Không hướng dẫn người dùng vô hiệu hóa RBAC hoặc sao chép credentials để “sửa” No data.

### 15.3. Text/links không phải nơi lưu secrets

Không đặt API key, bearer token, private datasource URL có credentials, user email, PII hoặc trace payload nhạy cảm trong Text panel, dashboard JSON, link URL hay screenshot. Markdown/HTML rendering cũng cần giữ sanitization an toàn. Nếu tài liệu nội bộ có quyền hạn riêng, dùng link tới trang đã phân quyền.

### 15.4. Provisioning và source of truth

Nếu dashboard được provision từ JSON/Terraform/API:
- Đưa nội dung Text panel và descriptions vào source of truth.
- Kiểm tra UI edit có bị override khi provisioning đồng bộ không.
- Giữ dashboard UID và folder permissions ổn định.
- Thử deploy sang staging/test trước khi áp dụng production.
- Reload dashboard và xác minh text, links, variables, panel mappings.
- Không trực tiếp sửa source JSON ngoài file được giao trong workflow bài học này; đây là hướng dẫn cho người học ở môi trường của họ.

### 15.5. Theo phiên bản/edition

Text visualization, field mappings, UI menu, RBAC và Alerting có thể khác theo Grafana release, OSS/Cloud/Enterprise và datasource plugin. Dạy theo **nguyên tắc và điểm cần xác minh** thay vì khẳng định mọi nút/cài đặt luôn ở cùng vị trí.

## 16. Alerting với No data/Error khác với văn bản trong panel

**Dashboard Text panel** giúp người đang xem dashboard hiểu và xử lý panel trống. **Grafana Alerting** đánh giá query/biểu thức theo lịch và có thể gửi notification. Việc thêm một đoạn hướng dẫn không có nghĩa hệ thống tự tạo alert khi metrics mất.

### 16.1. Đặt policy cho No Data và Error

Grafana-managed alert rule cần xử lý riêng các kết quả:
- Query hợp lệ và có samples để đánh giá ngưỡng.
- Query hợp lệ nhưng **No Data**.
- Query bị **Error** hoặc timeout.

Cách chuyển No Data/Error thành alert state và notification phụ thuộc phiên bản và cấu hình rule. Khi thiết kế:
1. Xác định metric có bắt buộc luôn xuất hiện không.
2. Quyết định No Data được chấp nhận theo lịch hay cần kiểm tra pipeline.
3. Đảm bảo query error không bị ép về Normal/OK.
4. Gắn owner, severity, contact point, runbook và context labels.
5. Thử tình huống mất scrape, backend timeout và service ít traffic trong môi trường test.
6. Tránh alert quá nhạy ở batch jobs vốn không phát dữ liệu liên tục.

### 16.2. Không đánh đồng zero traffic với No Data

Một public API luôn có traffic có thể cần alert nếu requests giảm bất thường. Nhưng cùng điều kiện sẽ gây false positive với job chạy mỗi đêm. Muốn phát hiện service unreachable, dùng synthetic probes, gateway metrics hoặc SLI availability đúng định nghĩa. `up=0` chỉ xác nhận scrape failed.

### 16.3. Khi backend bị lỗi, alert queries cũng có thể lỗi

Nếu alert chạy trên chính datasource đã outage, nó có thể chuyển Error/No Data. Thiết kế policy độc lập cho sức khỏe backend/notification pipeline theo mức độ quan trọng. Không thể dựa hoàn toàn vào một query từ backend đã mất kết nối để chứng minh backend vẫn khỏe.

### 16.4. Text bổ trợ alert, không thay notification

Text panel nên link tới “Runbook No data”, “Ý nghĩa các trạng thái” và trang chủ sở hữu dịch vụ. Nhưng người không mở dashboard sẽ không đọc được Text panel; cơ chế page/escalation thuộc Alerting và quy trình vận hành.

## 17. Ma trận troubleshooting nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
|---|---|---|
| RPS = 0, `up=1` | Không traffic hoặc counter không tăng | So gateway/counter khác |
| RPS No data, `up=1` | Sai metric/labels/time range hoặc instrumentation | Mở selector gốc trong Explore |
| RPS No data, `up=0` | Scrape thất bại | Kiểm tra target/exporter |
| RPS No data, `up` cũng không có | Target discovery/label sai hoặc datasource | Xem expected inventory |
| Có series với gap | Scrape/ingest không đều, null/step | Inspect Data, timestamp |
| Stat hiển thị gạch ngang | Null, reduce, No value hoặc empty frames | Test field null và empty query riêng |
| Text panel luôn hiện | Text Markdown là nội dung tĩnh | Giữ hướng dẫn gọn và luôn sẵn |
| Text không render HTML | Sanitization hoặc mode | Dùng Markdown an toàn |
| Value mapping không đổi No data | Không có field để map | Kiểm tra query có frame không |
| Time series che khoảng mất scrape | Connect nulls/nội suy | Giữ gap hoặc hiển thị freshness |
| Table trống dù Explore có rows | Join/Filter/Reduce sai | Kiểm tra từng transformation |
| Loki trống, HTTP metrics vẫn tốt | Không log, filter/shipper/retention | Bỏ severity filter |
| LogQL parser không ra rows | Field/JSON schema sai | Xem raw log |
| Tempo trống, RPS vẫn tăng | Sampling, tracing, ingest, retention | Query service đơn giản |
| Service Graph trống, trace vẫn có | Thiếu graph metrics/liên kết datasource | Xem generator và metrics backend |
| Chỉ service mới bị trống | Label rename/instrumentation | So service identity thực |
| Viewer thấy No data, Editor thấy data | RBAC/tenant khác nhau | Kiểm tra permissions |
| Last 5m trống, Last 1h có dữ liệu | Scrape thưa, job theo lịch, rate thiếu mẫu | Kiểm tra time range/window |
| Query timeout trên range dài | Too many series/expensive query | Thu hẹp labels/time, tối ưu |
| Tất cả trạng thái xanh khi datasource lỗi | Fill zero/No value sai nghĩa | Gỡ fallback che thiếu dữ liệu |
| Panel stale liên tục với job theo giờ | Freshness threshold không theo workload | Dùng lịch/heartbeat phù hợp |
| Link hướng dẫn không mở được | UID/URL/quyền sai | Kiểm tra bằng Viewer |

### 17.1. Quy trình chẩn đoán nhanh

1. Ghi time range tuyệt đối, service, environment và tên panel.
2. Xác định No Data hay query error.
3. Mở Explore với selector tối giản.
4. Xác nhận datasource, tenant, label names và time range.
5. Kiểm tra scrape/freshness hoặc pipeline logs/traces.
6. Nếu Explore có dữ liệu mà panel trống, kiểm tra transformation và visualization.
7. Ghi bằng chứng, giả thuyết, owner và bước tiếp theo.

### 17.2. Những “sửa chữa giao diện” dễ che giấu sự cố

- Ép No data thành 0 mà không xác minh nguồn.
- Tô xanh tất cả giá trị empty.
- Nối null khiến chart liên tục dù mất scrape.
- Chuyển time range sang Last 24h chỉ để có một mẫu cũ.
- Bỏ environment filter rồi vô tình trộn production và staging.
- Tắt HTML sanitization để chạy script.
- Cấp quyền rộng cho Viewer chỉ để đọc một datasource.

Một dashboard trung thực được ưu tiên hơn một dashboard luôn đẹp và xanh.

## 18. Case study: ba panel checkout trống sau triển khai

Giả sử dashboard `checkout / production` có các dấu hiệu sau:

| Quan sát | Giá trị |
|---|---|
| RPS ứng dụng | No data ở Last 15m |
| HTTP error percentage | No data |
| p95 latency | No data |
| Gateway request rate (nguồn độc lập) | 145 req/s |
| Grafana Query inspector | Query chạy thành công nhưng empty result |
| Nội dung Text panel | “Kiểm tra service labels và scrape trước khi kết luận mất traffic” |

Các giá trị là **dữ liệu tình huống giả lập** để luyện tư duy, không phải kết quả đã lấy từ production.

### 18.1. Điều tra đúng thứ tự

1. Chụp lại time range tuyệt đối, service và environment.
2. Mở Query inspector của RPS, kiểm tra response empty chứ không phải 403/timeout.
3. Chạy selector metric trong Explore, bỏ filter route/method.
4. Xem `up{job="checkout"}`; giả sử kết quả là 1 (scrape thành công).
5. Truy vấn labels có thực; giả sử service label mới là `checkout-api`, không còn `checkout`.
6. Kiểm tra biến dashboard đang gửi service=checkout.
7. Đối chiếu gateway RPS 145 req/s và deployment annotation.
8. Chỉnh lại metric contract/variable mapping có kiểm soát; không tự mở query thành mọi service.
9. Reload và xác nhận RPS, error và latency đúng trở lại cùng scope.
10. Cập nhật runbook và cách kiểm tra rename sau deploy.

### 18.2. Kết luận đúng mức

> “Các panel RED trả empty vì query vẫn chọn label checkout trong khi series mới có label checkout-api. Prometheus scrape thành công, gateway vẫn ghi nhận requests. Đây là lỗi scope/metric naming ở dashboard hoặc instrumentation; chưa có bằng chứng ứng dụng ngừng phục vụ request.”

Đây là kết luận dựa trên bằng chứng. Nó khác “Checkout down” vốn không được dữ liệu hỗ trợ.

### 18.3. Nếu bằng chứng khác đi

- `up=0`: kiểm tra target, exporter và scrape.
- Không có `up`: kiểm tra service discovery/inventory/labels và datasource.
- Gateway cũng không có RPS: cần so nguồn độc lập khác trước khi quyết định traffic thật bằng 0.
- Query trả 403: điều tra quyền/tenant, không sửa metric name.
- Explore có rows nhưng panel không hiển thị: kiểm tra frames, transforms, field type và reduction.
- Tempo trống trong khi metrics cho thấy traffic: kiểm tra sampling/propagation/retention riêng.

### 18.4. Vai trò của văn bản

Text panel không tự phát hiện label rename. Nó giúp người trực **không kết luận sai từ một chart trống**, biết mở Explore và xem nguồn độc lập. Một câu hướng dẫn đúng chỗ có thể làm giảm thời gian chẩn đoán dù nó không thay thế telemetry.

## 19. Bài thực hành: thiết kế empty-state có thể dùng trong vận hành

### 19.1. Chuẩn bị

Cần:
- Grafana với một dashboard có ít nhất một Time series/Stat và một Text panel.
- Prometheus datasource có một metric Counter hoặc Gauge.
- Có quyền Edit trên dashboard thử nghiệm, hoặc bản sao sandbox.
- Loki/Tempo nếu muốn thực hành đa tín hiệu; nếu không có, đánh dấu phần đó **NOT TESTED**.
- Không thay đổi production alert policies, permissions hoặc ingestion pipeline trong bài lab nếu chưa được phê duyệt.

### 19.2. Phần A — Tạo khối hướng dẫn chung

1. Tạo hoặc sao chép một dashboard thử nghiệm.
2. Thêm Text visualization với Markdown.
3. Ghi “Nếu panel không có dữ liệu” và ba bước: kiểm tra time range, variables, Explore.
4. Thêm link runbook placeholder trong sandbox, sau đó thay bằng trang nội bộ hợp lệ.
5. Save dashboard, reload.
6. Kiểm tra Text panel vẫn hiển thị và nội dung dễ đọc ở màn hình nhỏ.
7. Mở với quyền Viewer để xác nhận links không bị từ chối ngoài dự kiến.

### 19.3. Phần B — Phân biệt zero và missing

1. Trong Explore, chạy query metric còn xuất hiện và có giá trị 0 hợp lệ; ghi bằng chứng.
2. Tạo một query với label value chắc chắn không tồn tại trong dataset test.
3. Quan sát panel khi query trả empty vector.
4. So với trường hợp metric có value 0.
5. Thử Standard options **No value** (nếu visualization hỗ trợ).
6. Kiểm tra nó có áp dụng cả cho field null và query 0 frames không.
7. Không ép cả hai trường hợp thành “OK”.
8. Ghi lại cách hiển thị thực tế theo Grafana version.

### 19.4. Phần C — Kiểm tra scrape health

1. Truy vấn `up` với label thực của Prometheus target.
2. Giải thích kết quả 1, 0 hoặc không có series.
3. Thử `absent_over_time(up{job="example"}[10m])` với tên job phù hợp dataset test.
4. Ghi rõ giá trị 1 của absent nghĩa là thiếu samples, không đồng nghĩa service down.
5. Kiểm tra time range và target inventory nếu có.
6. Không cố tình tắt scrape production để tạo dữ liệu thử nghiệm.

### 19.5. Phần D — Kiểm tra transformation

1. Dùng một panel Table/Stat với query có dữ liệu.
2. Trong dashboard thử nghiệm, thêm một filter transformation loại rows theo giá trị cụ thể.
3. Kiểm tra panel trống dù Explore còn dữ liệu.
4. Mở Inspect Data và xem frames, fields, transform order.
5. Gỡ filter hoặc sửa điều kiện để dữ liệu xuất hiện.
6. Ghi rõ trường hợp này là lỗi presentation/transform, không phải ingest.

### 19.6. Phần E — Loki/Tempo nếu có

Với Loki:
1. Chạy log stream selector đơn giản.
2. Thêm filter ERROR và quan sát nếu không có rows.
3. Bỏ filter, mở rộng thời gian, xem labels thực.
4. Phân biệt không có log và query error.

Với Tempo:
1. Chạy TraceQL theo service đã xác minh.
2. Thu hẹp và mở rộng time range.
3. Thử thêm điều kiện duration/status rồi bỏ dần.
4. Ghi sampling/retention caveats, không suy không có request.

### 19.7. Phần F — Liên kết và quyền

1. Thêm dashboard link từ Text panel.
2. Truyền service/environment/time range nếu có.
3. Chọn một service có dấu gạch, khoảng trắng hoặc ký tự đặc biệt để thử URL encoding.
4. Kiểm tra Viewer mở được dashboard đích và nguồn dữ liệu tương ứng.
5. Nếu Viewer không có quyền, thêm đường hướng dẫn liên hệ owner.
6. Thử Save/reload; nếu dashboard provisioned, đối chiếu source-of-truth và readback.

### 19.8. Phần G — Kiểm thử tình huống biên

| Test | Kết quả kỳ vọng |
|---|---|
| Giá trị zero hợp lệ | Hiển thị 0 hoặc trạng thái có nghĩa, không gọi No data |
| Field null trong frame có dữ liệu | No value/mapping có thể hiện đúng theo panel |
| Query trả empty vector | Hướng dẫn không gán OK |
| Query syntax error | Hiển thị/giải thích Error, không nói không traffic |
| Rate window quá ngắn | Kiểm tra đủ samples và scrape interval |
| Multi-value variable | Query sau interpolation match đúng |
| Mất logs theo filter | Thử bỏ filter và xem raw stream |
| Traces không có sample | Kiểm tra sampling/retention, không khẳng định không có request |
| Transformation lọc hết rows | Xác định ở Inspect Data |
| Viewer không truy cập đích | Link/permissions được sửa hoặc có lối escalation |
| HTML bị sanitize | Chấp nhận Markdown an toàn, không tắt sanitization |
| Stale metric | Freshness/absence được phát hiện hoặc ghi Unknown |

### 19.9. Bàn giao bằng bằng chứng

Sản phẩm lab nên gồm:
- Dashboard với Text panel và ít nhất hai metric panels.
- Panel description có metric definition và ý nghĩa No data.
- Link runbook/Explore hợp lệ.
- Ảnh hoặc ghi chú cho bốn tình huống: zero, missing, error, stale hoặc chưa kiểm thử.
- Bảng query/filter đã kiểm tra và kết quả.
- Quyền Viewer đã kiểm tra hoặc đánh dấu NOT TESTED.
- Danh sách hành động còn chờ owner/phân quyền nếu cần.

## 20. Tiêu chí nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt đúng 0, null, No data, Error, Stale và N/A |
| **AC-02** | Text panel giải thích điều biết chắc, khả năng và bước xử lý |
| **AC-03** | Không khẳng định Text panel tự ẩn/hiện theo query khác |
| **AC-04** | Panel description nêu metric/unit/scope và ý nghĩa No data |
| **AC-05** | Value mapping không biến missing series thành OK |
| **AC-06** | Time series không tự nối qua gaps quan trọng |
| **AC-07** | Quy trình kiểm tra variables/time range và Explore rõ ràng |
| **AC-08** | Query inspector và Inspect Data được dùng để khoanh vùng |
| **AC-09** | `up` được hiểu là scrape health, không phải SLO |
| **AC-10** | `absent_over_time` được hiểu là thiếu samples |
| **AC-11** | Không dùng `or vector(0)` để che telemetry loss |
| **AC-12** | Loki empty được phân biệt với query errors |
| **AC-13** | Tempo empty được giải thích cùng sampling và retention |
| **AC-14** | Service Graph empty không được coi là không có dependency |
| **AC-15** | Dashboard links hoạt động khi không có field data |
| **AC-16** | Links truyền service/time range và đã thử bằng Viewer |
| **AC-17** | Quyền, sanitization, không chứa secrets/PII được kiểm tra |
| **AC-18** | Provisioning source-of-truth/readback được kiểm tra nếu áp dụng |
| **AC-19** | No Data/Error trong Alerting có policy, không mặc định thành OK |
| **AC-20** | Lab có ghi bằng chứng và mọi bước thiếu điều kiện là NOT TESTED |

## 21. Checklist trước khi phát hành dashboard

### 21.1. Ngữ nghĩa dữ liệu

- [ ] Dashboard có phân biệt zero, No data, error và stale.
- [ ] Giá trị No data không tự được chuyển thành 0/OK.
- [ ] Định nghĩa “không áp dụng” khác “không có telemetry”.
- [ ] Các labels service/environment/time range thống nhất.
- [ ] Metric `up` được giải thích đúng là scrape health.
- [ ] Với targets quan trọng, có cách so với expected inventory.
- [ ] Freshness thresholds bám vào scrape interval/workload.
- [ ] Log silence và trace sampling không bị coi là healthy evidence.

### 21.2. Văn bản và UX

- [ ] Text panel giải thích ngắn gọn cách xử lý khi chart trống.
- [ ] Thông điệp nêu điều biết chắc trước khi đưa giả thuyết.
- [ ] Có hành động trực tiếp: Explore, Query inspector, runbook hoặc owner.
- [ ] Không có câu chữ khẳng định root cause khi thiếu bằng chứng.
- [ ] Panel descriptions có tên metric, unit, scope và các caveats.
- [ ] Không hứa Text panel tự hiện theo query khác nếu chưa được hỗ trợ.
- [ ] Zero được hiển thị như một quan sát hợp lệ.
- [ ] Trạng thái Unknown không bị tô xanh như OK.
- [ ] Không nối qua null gây ẩn gaps quan trọng.
- [ ] Hướng dẫn đủ rõ khi xem bằng screen reader, light/dark theme hoặc mobile.

### 21.3. Liên kết và quản trị

- [ ] Link không dựa hoàn toàn vào row/point khi panel có thể trống.
- [ ] Dashboard/runbook links là địa chỉ thực, không còn URL minh họa.
- [ ] Variables và time range được truyền đúng khi điều tra.
- [ ] Viewer có quyền cần thiết hoặc có đường escalation thay thế.
- [ ] Không có tokens, secrets, PII hoặc HTML nguy hiểm trong text/URL.
- [ ] Provisioning source-of-truth lưu nội dung text/description đúng.
- [ ] Save/reload và quyền Viewer được đọc lại.
- [ ] Alert No Data/Error có policy riêng nếu áp dụng.
- [ ] Từng thử nghiệm đã có bằng chứng PASS/FAIL/NOT TESTED rõ ràng.

## 22. Câu hỏi tự kiểm tra

1. Vì sao No data không thể được hiểu mặc định là service khỏe?
2. Trạng thái zero khác null và No data thế nào?
3. Có thể xảy ra query error khi backend có dữ liệu không?
4. Khi nào “không có log” là kết quả mong đợi?
5. Sampling khiến một trace query trống theo những cách nào?
6. Text panel phù hợp hơn panel description trong hoàn cảnh nào?
7. Text panel Markdown có tự biết Time series khác đang No data không?
8. Vì sao hướng dẫn nên có ba phần: sự thật, khả năng, hành động?
9. Vì sao “Kiểm tra cấu hình” là chỉ dẫn kém?
10. Một thông điệp empty state nên chứa bao nhiêu bước chính?
11. Vì sao không gán green threshold cho missing data?
12. No value khác value mapping ra sao?
13. Khi query trả 0 frames, value mapping có field để áp dụng không?
14. Connect nulls có thể gây hiểu nhầm về telemetry ra sao?
15. Vì sao panel Table trống có thể do transformation?
16. Dùng Query inspector và Inspect Data để phân biệt những lớp lỗi nào?
17. Giá trị `up=1` nói gì, và không nói gì?
18. Khi `up=0` còn mẫu, `absent_over_time(up[10m])` có báo missing không?
19. Một target mất giữa nhiều targets cùng job có thể bị ẩn thế nào?
20. Vì sao query `or vector(0)` có thể làm dashboard giả vờ ổn?
21. Vì sao `rate()` có thể không trả kết quả khi time range quá ngắn?
22. Loki query không có rows cần được kiểm tra theo thứ tự nào?
23. Vì sao đếm ERROR logs không tương đương đếm failed requests?
24. Tempo có traces nhưng Service Graph trống có thể do điều gì?
25. Service health và telemetry health khác nhau thế nào?
26. Vì sao một panel đo backend health trên chính backend đó chưa đủ độc lập?
27. Vì sao cần link luôn hiện khi panel không có data point để click?
28. Multi-value variables có thể khiến query sai thế nào?
29. Vì sao phải giữ time range khi mở dashboard điều tra?
30. Khi Viewer không có quyền Explore, lời hướng dẫn nên thay đổi ra sao?
31. Vì sao không nên tắt HTML sanitization để thêm tương tác?
32. No Data và Error trong Grafana Alerting khác Text panel ở đâu?
33. Runbook nên có các trường thông tin nào?
34. Với checkout sau deploy bị đổi service label, cần bằng chứng gì?
35. Đâu là điều kiện để công bố một dashboard đã xử lý empty states an toàn?

## Ghi nhớ

**Panel trống không phải kết luận về ứng dụng.** Nó chỉ là biểu hiện cần kiểm tra ở nhiều lớp: telemetry emission, pipeline, backend, query, data frames, transformations, visualization và quyền. **Zero**, **No data**, **Error**, **Stale** và **Not applicable** là những trạng thái khác nhau và cần câu chữ khác nhau.

**Text panel và panel description** là nơi đặt thông điệp, ngữ cảnh, link và runbook. Trong Grafana tiêu chuẩn, Text panel Markdown không tự phát hiện trạng thái query ở panel khác. Muốn báo trạng thái động, sử dụng query có semantics rõ như scrape/freshness status và kiểm tra quy tắc No Data/Error riêng trong Alerting.

**Khi điều tra**, bắt đầu bằng time range/variables, mở Query inspector/Explore, so dữ liệu gốc với transformations và đối chiếu nguồn độc lập. Với Prometheus, phân biệt `up=0`, thiếu `up` và traffic rate bằng 0. Với Loki, xác minh labels/log pipeline; với Tempo, chú ý sampling, propagation và retention. Không dùng `or vector(0)` hoặc value mapping để che mất telemetry.

**Một empty state hữu ích** nói rõ điều biết chắc, khả năng hợp lý và bước tiếp theo; có link luôn hiển thị, phù hợp Viewer, an toàn bảo mật và được kiểm thử. Đây là phần cốt lõi của thiết kế dashboard đáng tin, không chỉ là trang trí giao diện.

## Tài liệu tham khảo

- [Grafana Docs — Text visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/text/): Text panel, Markdown và giới hạn hiển thị nội dung.
- [Grafana Docs — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/): unit, display name, no value và field formatting.
- [Grafana Docs — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): data links, variables và hướng drill-down.
- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): filter, join và các transformation ảnh hưởng dữ liệu hiển thị.
- [Grafana Docs — Explore](https://grafana.com/docs/grafana/latest/explore/): truy vấn dữ liệu gốc khi panel không hiển thị như mong đợi.
- [Grafana Docs — No Data and Error alert states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/): xử lý No Data/Error trong Grafana-managed alerts.
- [Grafana Docs — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): dashboard/data source source-of-truth và triển khai theo cấu hình.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `timestamp`, `absent_over_time`, `count_over_time`.
- [Prometheus Docs — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback và selectors.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): lọc log streams, parser và metric queries từ logs.
- [Grafana Tempo Docs — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): điều kiện truy vấn traces và giới hạn theo dataset.
