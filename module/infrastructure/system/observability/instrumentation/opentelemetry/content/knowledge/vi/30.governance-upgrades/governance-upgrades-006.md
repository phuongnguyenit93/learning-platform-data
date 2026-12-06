# Nâng cấp semantic conventions mà không làm hỏng truy vấn đang dùng

Semantic conventions của OpenTelemetry định nghĩa tên, kiểu dữ liệu và ý nghĩa của attributes, metrics và các trường liên quan đến telemetry. Khi conventions thay đổi, một lần nâng Java agent, instrumentation library hoặc SDK có thể làm thay đổi tên attribute, metric name, unit hoặc cách biểu diễn dữ liệu. Trace vẫn được export thành công nhưng dashboard có thể không còn tìm thấy `http.method`; alert có thể truy vấn metric cũ; log correlation có thể mất một resource attribute mà hệ thống đang dùng.

Vì vậy, nâng semantic conventions là một thay đổi hợp đồng dữ liệu. Cần kiểm kê nơi đang phát và tiêu thụ telemetry, chọn cách chuyển đổi tương thích, thử nghiệm truy vấn trước rollout và giữ khả năng rollback. Phiên bản SDK, phiên bản instrumentation và phiên bản semantic schema có liên quan nhưng không phải cùng một khái niệm.

## 1. Semantic conventions là hợp đồng dữ liệu quan sát

Semantic conventions chuẩn hóa cách mô tả một hoạt động để nhiều thư viện, framework và backend hiểu cùng một ý nghĩa. Chúng bao gồm:

- Attribute names và types, ví dụ `http.request.method`, `server.address`, `db.system.name`.
- Metric names, units, instrument types và aggregation expectations.
- Resource attributes nhận diện service, process, host, container và deployment.
- Span names, span kinds và các thuộc tính theo operation.
- Log attributes và exception fields.

Nếu mỗi service tự đặt tên khác nhau cho cùng một khái niệm, truy vấn phải biết từng cách đặt tên. Semantic conventions giúp chuẩn hóa schema để dashboard và alert có thể dùng chung. Nhưng khi convention được cập nhật, consumer phải thích nghi với schema mới.

Ví dụ, một HTTP server span có thể dùng các thuộc tính mô tả method, route và response status. Nếu tên attribute thay đổi, trace vẫn có thể tồn tại nhưng query cũ không còn khớp. Với metrics, thay đổi metric name hoặc unit có thể làm query tính sai hoặc trả về rỗng.

## 2. Phân biệt các loại version

Khi điều tra thay đổi telemetry, ghi nhận ít nhất ba loại version:

| Loại version | Mô tả | Điều nó không đại diện |
|---|---|---|
| OpenTelemetry API/SDK version | Phiên bản API, SDK và runtime components | Không tự xác định toàn bộ semantic conventions mà instrumentation phát ra |
| Instrumentation version | Phiên bản Java agent, starter hoặc instrumentation library | Không đồng nghĩa với schema version |
| Semantic schema version | Phiên bản schema mô tả conventions và cách chuyển đổi schema | Không phải phiên bản ứng dụng hoặc backend |

Ví dụ, nâng Java agent có thể thay đổi instrumentation và conventions cùng lúc. Nâng SDK nhưng giữ instrumentation có thể không làm mọi attribute đổi tên. Một thư viện có thể phát dữ liệu theo convention Development/Alpha/Beta hoặc Stable tùy version và cấu hình opt-in.

Không suy luận schema version chỉ từ `service.version`. Ghi rõ artifact/version của agent, starter, SDK, Collector và backend trong release record để có thể đối chiếu khi query thay đổi.

## 3. Maturity của semantic conventions

Semantic conventions có thể ở các giai đoạn maturity khác nhau, thường được mô tả bằng các mức Development, Alpha, Beta, Stable và Deprecated. Convention ở giai đoạn sớm có thể đổi tên, kiểu hoặc semantics trong các release sau; convention Stable có kỳ vọng tương thích tốt hơn theo chính sách của dự án.

Khi lập kế hoạch nâng cấp:

- Ưu tiên conventions stable cho dashboard và alert quan trọng.
- Ghi nhận rõ nơi còn dùng conventions ở giai đoạn Development/Alpha/Beta.
- Không trộn hai semantics chỉ vì tên gần giống nhau.
- Đọc migration notes của đúng instrumentation release.
- Kiểm tra chế độ opt-in nếu instrumentation cung cấp lựa chọn convention cũ/mới hoặc chế độ phát cả hai.

Một số instrumentation hỗ trợ cấu hình opt-in cho semantic conventions, chẳng hạn biến môi trường `OTEL_SEMCONV_STABILITY_OPT_IN`. Giá trị hỗ trợ và cách hoạt động phụ thuộc instrumentation và version; không giả định mọi module Java hỗ trợ cùng một tập giá trị. Kiểm tra tài liệu của đúng Java agent/starter trước khi triển khai.

Nếu có chế độ phát đồng thời convention cũ và mới (thường được mô tả bằng hậu tố như `/dup` trong một số instrumentation), nó hữu ích cho migration nhưng có thể làm tăng số attributes hoặc tạo metric families bổ sung. Xác minh chính xác dữ liệu được phát và cách backend xử lý trước khi bật trên diện rộng.

## 4. Schema URL và vai trò của nó

OpenTelemetry có thể gắn `schema_url` với Resource hoặc Instrumentation Scope để mô tả schema mà dữ liệu tuân theo. Schema URL thường trỏ đến một phiên bản schema đã công bố, giúp hệ thống downstream biết nguồn dữ liệu được tạo theo schema nào.

Schema URL hữu ích để:

- Nhận biết schema version gắn với Resource hoặc scope.
- Phân tích dữ liệu đến từ các instrumentation release khác nhau.
- Hỗ trợ công cụ có khả năng áp dụng schema transformation.
- Điều tra vì sao cùng một service phát attributes theo hai dạng.

Schema URL không tự động sửa dashboard hoặc đổi tên attribute trong backend. Nếu backend/Collector không hỗ trợ schema translation, việc ghi schema URL chỉ cung cấp metadata; consumer vẫn phải xử lý schema cũ và mới. Không coi schema URL là bằng chứng duy nhất rằng mọi attribute trong record đều đã được migrate.

## 5. Những thay đổi thường ảnh hưởng truy vấn

Semantic convention migration có thể tác động đến nhiều lớp:

| Thay đổi | Ví dụ minh họa | Tác động có thể có |
|---|---|---|
| Attribute rename | `http.method` → `http.request.method` | Trace query cũ không tìm thấy span theo method |
| Attribute split | Một URL cũ được biểu diễn thành các thuộc tính URL riêng | Query cần chọn field mới tương ứng |
| Attribute type change | Giá trị số được chuẩn hóa thành kiểu khác hoặc enum | Filter/comparison cũ không còn đúng |
| Metric rename | Metric duration cũ sang metric request duration mới | Dashboard/alert truy vấn metric cũ trả rỗng |
| Unit change | Milliseconds sang seconds | Threshold và phép tính phải đổi đơn vị |
| Resource attribute change | Tên resource field được chuẩn hóa | Group by service/environment có thể mất dữ liệu |
| Span name/semantics change | Tên operation hoặc span kind thay đổi | Query theo span name hoặc service map có thể đổi |
| Cardinality change | Attribute mới có nhiều giá trị hơn | Backend tăng số series và chi phí |

Tên ở bảng là ví dụ về loại thay đổi, không phải danh sách migration áp dụng cho mọi release. Luôn đối chiếu migration guide của convention và instrumentation version thực tế.

## 6. Ví dụ HTTP conventions: tên field và semantics

Một migration HTTP có thể thay đổi các thuộc tính cũ sang tên chuẩn hóa mới. Ví dụ minh họa:

| Convention cũ có thể gặp | Convention mới có thể dùng | Ý nghĩa cần giữ |
|---|---|---|
| `http.method` | `http.request.method` | HTTP method của request |
| `http.status_code` | `http.response.status_code` | Status code của response |
| `http.url` | `url.full` | URL đầy đủ theo convention tương ứng |
| `net.peer.name` | `server.address` hoặc `client.address` tùy vai trò | Endpoint ở phía server/client |
| `net.peer.port` | `server.port` hoặc `client.port` tùy vai trò | Port của endpoint |

Không thay thế theo tên một cách máy móc. Ví dụ `net.peer.name` có thể mô tả endpoint khác nhau tùy span kind và vai trò của kết nối. Trước khi đổi sang `server.address` hoặc `client.address`, xác định span là client hay server và kiểm tra mapping chính thức.

Metric HTTP cũng có thể đổi tên và unit. Một ví dụ migration thường gặp là `http.server.duration` (unit `ms`) sang `http.server.request.duration` (unit `s`); phía client có thể gặp `http.client.duration` sang `http.client.request.duration` với thay đổi unit tương ứng. Tên metric khi đi qua Prometheus exporter có thể được chuẩn hóa thành dạng khác, vì vậy đối chiếu cả OTLP metric name lẫn tên thực tế trong backend. Khi đổi từ milliseconds sang seconds, giá trị và histogram bucket boundaries phải được hiểu theo unit mới; query/threshold cũ không thể giữ nguyên chỉ bằng cách thay tên metric. Kiểm tra temporality và aggregation nếu backend nhận OTLP metrics.

## 7. Inventory trước khi nâng cấp

Không bắt đầu bằng việc đổi toàn bộ Java agent. Trước hết lập inventory về schema hiện tại và các consumer phụ thuộc vào nó.

### Inventory nguồn telemetry

- Java agent, Spring Boot starter và instrumentation libraries đang dùng.
- Micrometer registry/bridge và Prometheus scrape jobs.
- SDK/provider tự cấu hình và các custom spans/metrics/logs.
- Collector receivers, processors, connectors và exporters.
- Backend/tenant/index và cơ chế lưu Resource/Instrumentation Scope.

### Inventory schema

- Attribute names, types, allowed values và nơi xuất hiện (span, event, log, resource).
- Metric names, units, type, temporality, aggregation và attributes.
- Span names/kinds và Resource attributes.
- Schema URL và instrumentation scope version nếu có.
- Attributes custom của ứng dụng có trùng tên hoặc xung đột semantics với convention mới không.

### Inventory query dependencies

- Dashboard variables và filters.
- Alert rules, SLO calculations và recording rules.
- Trace search templates và saved queries.
- Log parsing, routing và correlation rules.
- Service maps, derived metrics và automation đọc telemetry.
- Runbooks và tài liệu hỗ trợ sự cố.

Lưu lại query owner, mức độ quan trọng và cách kiểm tra kết quả. Dashboard không có owner vẫn là consumer; cần tìm người chịu trách nhiệm trước rollout.

## 8. Tạo compatibility matrix

Mỗi thay đổi nên có một hàng mapping từ convention cũ đến convention mới:

| Signal | Field cũ | Field mới | Thay đổi semantics/unit | Consumer cần sửa | Cách tương thích |
|---|---|---|---|---|---|
| Traces | `http.method` | `http.request.method` | Cùng ý nghĩa nếu mapping được xác nhận | Trace filters | Query đọc cả hai trong thời gian chuyển đổi |
| Traces | `http.status_code` | `http.response.status_code` | Cùng status response | Error dashboards | Chuẩn hóa ở ingest hoặc cập nhật query |
| Metrics | Metric duration cũ | Metric request duration mới | Có thể đổi unit ms → s | Latency dashboard/SLO | Tách query hoặc chuyển đổi unit có kiểm soát |
| Resource | Resource field cũ | Resource field mới | Cần xác nhận semantics | Service inventory | Dual-read/normalization |

Không đánh dấu “same meaning” chỉ dựa trên tên. Nếu semantics thay đổi, phải ghi rõ query mới cần thay đổi logic như thế nào. Mapping matrix là nguồn kiểm tra cho cả instrumentation, Collector transform và dashboard migration.

## 9. Chiến lược tương thích: dual-read, dual-emit hoặc normalize

Có ba hướng phổ biến. Chọn một hướng chính cho từng convention thay vì bật tất cả cùng lúc.

| Chiến lược | Cách làm | Ưu điểm | Rủi ro |
|---|---|---|---|
| Dual-read | Query chấp nhận cả tên cũ và mới | Ít thay đổi ở ingest; dễ rollout query dần | Query phức tạp; metric cũ/mới có thể cần unit conversion |
| Dual-emit | Instrumentation phát convention cũ và mới trong giai đoạn chuyển tiếp nếu hỗ trợ | Consumer có thời gian migrate | Tăng payload, cardinality, metric volume và nguy cơ double count |
| Normalize at ingest | Collector/backend chuyển schema cũ về canonical schema | Query downstream dùng một schema | Transform phải chính xác; mất thông tin nếu mapping sai; cần version-aware routing |

### Dual-read

Với span attributes có semantics tương đương, query có thể dùng fallback: đọc field mới nếu có, nếu không thì đọc field cũ. Với metric, cần xử lý riêng metric name và unit. Không cộng hai metric family cùng đại diện một measurement vì có thể double count.

### Dual-emit

Chỉ bật khi instrumentation hỗ trợ và đã hiểu chính xác cách phát. Nếu một metric được phát thành cả family cũ và mới, dashboard không được cộng hai family trong cùng biểu đồ/SLO. Theo dõi volume và cardinality tăng thêm trong thời gian dual-emit.

### Normalize at ingest

Collector transform hoặc backend ingest pipeline có thể chuẩn hóa field cũ thành canonical field mới. Cần tránh ghi đè nếu field mới đã tồn tại; nếu cả hai cùng có nhưng giá trị khác nhau, ghi metric/log diagnostic để phát hiện conflict thay vì âm thầm chọn một giá trị.

## 10. Ví dụ chuẩn hóa attribute trong Collector

Với span attribute có semantics tương đương và mapping đã được xác nhận, transform processor có thể copy giá trị cũ sang field mới rồi loại field cũ. Ví dụ minh họa OTTL:

```yaml
processors:
  transform/semconv:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.request.method"], attributes["http.method"]) where attributes["http.method"] != nil and attributes["http.request.method"] == nil
          - delete_key(attributes, "http.method") where attributes["http.request.method"] != nil

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [transform/semconv, batch]
      exporters: [otlp]
```

Đây là ví dụ cho một mapping attribute cụ thể. Xác nhận cú pháp OTTL và hỗ trợ transform theo Collector version đang triển khai. Không áp dụng quy tắc này cho mọi `net.peer.*` hoặc URL field nếu chưa phân biệt client/server role. Nếu field cũ và mới cùng tồn tại nhưng khác giá trị, cần xử lý conflict rõ ràng; ví dụ trên giữ field mới đã có và không ghi đè.

Không dùng cách copy/delete này để đổi metric duration unit. Đổi milliseconds sang seconds cần chuyển đổi giá trị và histogram boundaries theo đúng semantics, không chỉ rename metric. Metric migration nên được xử lý bằng instrumentation/version phù hợp hoặc pipeline transform được kiểm thử riêng.

## 11. Giữ tương thích dashboard và alert

Dashboard và alert thường là consumer dễ bị ảnh hưởng nhất vì chúng chứa query được viết trực tiếp theo field/metric name.

Trước rollout:

1. Export hoặc lưu snapshot query hiện tại.
2. Ghi rõ metric name, labels/attributes, unit và aggregation đang dùng.
3. Tạo query mới theo convention mới.
4. Chạy query cũ và mới trên cùng khoảng thời gian có dữ liệu tương ứng.
5. So sánh số series, request rate, error rate và latency distribution.
6. Với histogram, xác nhận bucket boundaries và unit trước khi so sánh percentile.
7. Cập nhật alert thresholds và SLO windows nếu unit hoặc aggregation thay đổi.
8. Giữ query cũ trong thời gian rollback window.

Một query trả kết quả không rỗng chưa đủ chứng minh đúng. Ví dụ metric cũ tính milliseconds còn metric mới tính seconds; hai giá trị tương đương cần được quy về cùng unit trước khi so sánh (milliseconds chia 1.000 để thành seconds). Với histogram, không chỉ đổi số ở query cuối: phải xác nhận bucket boundaries, sum và count được biểu diễn nhất quán trước khi tính percentile hoặc SLO. Kiểm tra đơn vị và phân phối trước khi thay dashboard.

## 12. Không double count trong thời gian dual-emit

Nếu instrumentation phát cả convention cũ và mới, hai metric family có thể mô tả cùng request. Cần chọn một family làm nguồn chuẩn cho mỗi dashboard hoặc SLO tại một thời điểm.

Ví dụ nguyên tắc:

- Dashboard cũ tiếp tục dùng metric cũ trong khi dashboard mới dùng metric mới.
- Không cộng hai family vào cùng một tổng request count.
- Không gộp histogram cũ và mới nếu unit/bucket layout khác nhau.
- Gắn rollout cohort/version để so sánh cùng nhóm service.
- Đặt mốc kết thúc dual-emit và owner chịu trách nhiệm tắt convention cũ.

Với traces, hai bộ attributes cũ/mới trên cùng span không nhất thiết tạo duplicate span, nhưng làm tăng kích thước record và có thể tạo query ambiguity. Với logs, hai keys tương đương có thể gây conflict khi parser hoặc backend chọn field khác nhau. Kiểm tra cả ba signals.

## 13. Nâng cấp Java instrumentation theo cohort

Nâng cấp theo cohort giúp phát hiện vấn đề trước khi toàn bộ fleet đổi schema:

1. Chọn một service canary có traffic đại diện nhưng blast radius nhỏ.
2. Pin Java agent/starter/SDK versions; ghi lại semantic opt-in properties.
3. Nâng instrumentation trong môi trường test và xác nhận attribute/metric output.
4. Chạy query contract tests và dashboard comparison.
5. Rollout cho canary, theo dõi telemetry volume, cardinality và query success.
6. Mở rộng sang một nhóm service tương tự.
7. Nâng các service còn lại theo dependency order.
8. Tắt compatibility mode/old conventions sau khi consumer đã migrate.

Không nâng đồng thời agent, SDK, Collector và backend nếu không cần thiết. Nếu có nhiều thay đổi cùng lúc, rất khó xác định tầng nào gây schema drift. Khi có thể, chia thành các release nhỏ có thể rollback độc lập.

## 14. Quản lý schema giữa các service không nâng cùng lúc

Trong một hệ thống phân tán, các service có thể chạy nhiều instrumentation version cùng lúc. Backend vì thế có thể nhận cả schema cũ và mới trong cùng một trace hoặc cùng một service name.

Để giữ truy vấn ổn định:

- Gắn `service.version`, deployment environment và instrumentation scope version.
- Giữ Resource identity nhất quán giữa các replica cùng service.
- Ghi schema URL khi SDK/instrumentation hỗ trợ và kiểm tra giá trị thực tế.
- Duy trì query tương thích trong thời gian fleet migration.
- Tránh normalize một field dựa trên service name nếu cùng service name có nhiều instrumentation version; dùng scope/schema metadata hoặc rollout label đáng tin cậy.
- Theo dõi tỷ lệ record theo schema cohort để biết còn bao nhiêu producer dùng convention cũ.

Không giả định tất cả spans trong một trace đều được tạo bởi cùng một version. Request có thể đi qua service A đã nâng cấp và service B chưa nâng cấp; query cần xử lý cả hai schema.

## 15. Semantic conventions cho logs và Resource

Nâng cấp không chỉ ảnh hưởng HTTP spans và metrics. Logs và Resource attributes cũng có thể được chuẩn hóa theo convention mới.

Kiểm tra:

- Resource keys như `service.name`, `service.version`, `service.instance.id` và deployment environment.
- Exception fields và exception event attributes.
- Log severity, body và structured attributes.
- Instrumentation Scope name/version để xác định thư viện tạo record.
- Mapping giữa MDC fields, log attributes và Resource attributes.

Không đưa request-specific fields vào Resource chỉ để giữ query cũ. Resource mô tả nguồn phát; log/span attributes mô tả event hoặc operation. Nếu convention đổi tên resource field, cần migrate dashboard group-by và service inventory cùng lúc.

## 16. Query contract tests

Thay vì chỉ kiểm tra telemetry có được export, tạo contract tests cho schema và các truy vấn quan trọng.

Một test suite có thể kiểm tra:

- Span có các attribute bắt buộc theo convention mới.
- Attribute type và allowed values đúng.
- Metric name, unit, instrument type và aggregation đúng.
- Resource có `service.name` và environment đúng.
- Schema URL/Instrumentation Scope version được ghi nhận nếu runtime hỗ trợ.
- Log severity/body/trace correlation không thay đổi ngoài dự kiến.
- Query dashboard/alert trả kết quả tương đương trong migration window.
- Không double count khi cả schema cũ và mới cùng xuất hiện.

Ví dụ test dữ liệu span bằng in-memory exporter:

```java
SpanData span = spanExporter.getFinishedSpanItems().get(0);

assertThat(span.getAttributes().get(AttributeKey.stringKey("http.request.method")))
        .isEqualTo("GET");
assertThat(span.getAttributes().get(AttributeKey.longKey("http.response.status_code")))
        .isEqualTo(200L);
```

Đoạn test minh họa contract cho schema mục tiêu. Các attribute và kiểu dữ liệu thực tế phải khớp semantic convention và instrumentation version đang dùng; không tự thêm attribute chuẩn bằng tay nếu instrumentation đã phát nó. Nếu API exporter/test thay đổi theo SDK version, đồng bộ test dependency với runtime.

## 17. Quy trình rollout và rollback

Một migration an toàn cần điều kiện rõ để đi tiếp hoặc quay lui:

| Giai đoạn | Điều kiện đi tiếp | Điều kiện rollback |
|---|---|---|
| Lab/test | Attribute/metric schema đúng; tests pass | Missing field, sai unit hoặc instrumentation lỗi |
| Canary | Query mới và cũ đều hoạt động; volume/cardinality trong budget | Alert mất dữ liệu, duplicate hoặc query sai |
| Partial rollout | Các cohort có thể phân biệt; dashboards tương thích | Tỷ lệ lỗi hoặc telemetry cost vượt ngưỡng |
| Fleet rollout | Query contracts pass trên toàn fleet | Service quan trọng không tương thích hoặc backend quá tải |
| Remove legacy | Không còn producer/consumer dùng schema cũ | Vẫn có traffic/query phụ thuộc convention cũ |

Rollback không chỉ là hạ Java agent version. Có thể cần khôi phục query/dashboard, Collector transform và opt-in property. Giữ artifact, configuration và query snapshot cũ trong thời gian rollback window. Nếu backend đã nhận dữ liệu theo schema mới, rollback producer không xóa dữ liệu mới; query cần tiếp tục đọc được cả hai schema trong giai đoạn chuyển tiếp.

## 18. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nâng Java agent nhưng không kiểm tra conventions | Attribute/metric name đổi làm dashboard trống | Đọc migration notes và chạy schema tests trước rollout |
| Coi SDK version là schema version | Không xác định được producer nào phát schema cũ/mới | Ghi riêng SDK, instrumentation và schema metadata |
| Chỉ đổi attribute name trong query | Bỏ qua type, unit hoặc semantics đã đổi | Kiểm tra toàn bộ contract, không chỉ tên |
| Cộng metric cũ và mới trong dual-emit | Double count request/latency | Chọn một family làm nguồn chuẩn cho từng query |
| Đổi milliseconds thành seconds nhưng giữ threshold | Alert/SLO sai hàng nghìn lần | Chuyển unit và hiệu chỉnh threshold |
| Transform mọi `net.peer.*` giống nhau | Client/server endpoint bị ánh xạ sai | Mapping theo span role và convention migration guide |
| Normalize ở Collector mà không version-aware | Field mới bị ghi đè hoặc record mới bị xử lý sai | Guard khi field mới đã tồn tại và xác định schema cohort |
| Nâng toàn fleet cùng lúc | Blast radius lớn, khó rollback | Canary và rollout theo cohort |
| Xóa query cũ quá sớm | Không điều tra được service chưa migrate | Đợi producer và consumer cũ hết vòng đời |
| Chỉ kiểm tra traces, bỏ qua logs/metrics | Dashboard hoặc alert vẫn hỏng | Test đủ ba signals và Resource |

## Checklist nâng cấp

- [ ] Ghi lại Java agent, starter, SDK, Collector và schema versions.
- [ ] Inventory semantic attributes, metric names, units, types và Resource fields.
- [ ] Inventory dashboards, alerts, SLOs, saved queries và runbooks.
- [ ] Lập compatibility matrix old → new, gồm semantics và unit.
- [ ] Xác minh maturity Development/Alpha/Beta/Stable/Deprecated và opt-in options của đúng version.
- [ ] Kiểm tra schema URL và instrumentation scope metadata nếu có.
- [ ] Chọn dual-read, dual-emit hoặc normalization cho từng migration.
- [ ] Không cộng metric families cũ/mới cùng semantics.
- [ ] Viết schema/query contract tests cho traces, metrics, logs và Resource.
- [ ] Rollout canary theo cohort, theo dõi volume/cardinality/query health.
- [ ] Chuẩn bị rollback cho instrumentation, Collector transform và dashboards.
- [ ] Chỉ xóa compatibility logic khi producer và consumer cũ đã được loại bỏ.

Semantic convention upgrade là thay đổi hợp đồng giữa producer telemetry và các consumer như dashboard, alert, SLO và automation. Hãy xác định chính xác version instrumentation/schema, lập mapping old-to-new có xét cả semantics và unit, rồi chuyển đổi bằng dual-read, dual-emit hoặc normalization phù hợp. Kiểm thử query cùng dữ liệu trước/sau và rollout theo cohort giúp Java/Spring Boot services có thể nâng conventions mà vẫn giữ truy vấn đang dùng hoạt động trong suốt thời gian migration.
