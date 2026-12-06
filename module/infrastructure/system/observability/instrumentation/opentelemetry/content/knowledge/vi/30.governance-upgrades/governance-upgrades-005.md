# Schema telemetry và kiểm tra thay đổi tên hoặc đơn vị

Telemetry là một hợp đồng dữ liệu giữa ứng dụng, OpenTelemetry SDK/Agent, Collector, backend và các dashboard/alert đang tiêu thụ dữ liệu. Hợp đồng này bao gồm tên metric, đơn vị, kiểu dữ liệu, ý nghĩa, attributes, Resource, Instrumentation Scope, aggregation và temporality. Khi một thành phần đổi tên metric hoặc đơn vị mà không có kế hoạch tương thích, backend có thể tạo series mới, truy vấn trả kết quả sai hoặc alert ngừng hoạt động mà không có lỗi rõ ràng.

Vì vậy, thay đổi telemetry cần được quản trị như thay đổi API: xác định owner, ghi lại schema, phân loại mức độ tương thích, kiểm thử producer và consumer, triển khai chuyển tiếp theo giai đoạn rồi mới ngừng schema cũ. Không nên đổi đơn vị hoặc ý nghĩa của một metric ngay dưới cùng tên mà không kiểm tra tất cả hệ thống đang sử dụng nó.

## 1. Telemetry schema gồm những gì?

Với metrics, một schema contract nên mô tả ít nhất:

- Tên metric và ý nghĩa nghiệp vụ/kỹ thuật.
- Unit theo quy ước đơn vị thống nhất.
- Instrument type và metric data type.
- Aggregation và temporality phù hợp.
- Attributes được phép, kiểu dữ liệu và ý nghĩa của từng key.
- Resource identity và Instrumentation Scope.
- Histogram boundaries hoặc aggregation configuration nếu có.
- Owner, phiên bản schema, trạng thái và kế hoạch deprecation.

Ví dụ một contract rút gọn:

~~~yaml
metric:
  name: app.order.processing.duration
  description: Time spent processing an order
  unit: s
  instrument: histogram
  data_type: histogram
  temporality: cumulative
  attributes:
    - name: order.channel
      type: string
      allowed_values:
        - web
        - mobile
        - partner
    - name: result
      type: string
      allowed_values:
        - success
        - failure
  explicit_bucket_boundaries:
    - 0.01
    - 0.05
    - 0.1
    - 0.25
    - 0.5
    - 1
    - 2.5
  owner: commerce-platform
  schema_version: 2
~~~

Đây là ví dụ contract quản trị nội bộ, không phải cấu hình OTLP bắt buộc. Mục đích là để producer và consumer hiểu cùng một ý nghĩa trước khi metric được phát hành.

## 2. Phân biệt tên, unit và ý nghĩa

Tên metric xác định phép đo; unit cho biết cách diễn giải giá trị; description giải thích ý nghĩa. Ba yếu tố này phải nhất quán.

Ví dụ:

| Tên | Unit | Ý nghĩa |
| --- | --- | --- |
| app.order.processing.duration | s | Thời gian xử lý một đơn hàng |
| app.order.payload.size | By | Kích thước payload đơn hàng |
| app.orders.completed | {request} hoặc {order} theo semantics đã chọn | Số đơn hàng hoàn tất |
| app.worker.active | {worker} | Số worker đang hoạt động |

Không nên đưa unit vào tên metric nếu có thể mô tả bằng trường unit riêng. Cũng không nên đổi description để che việc metric đã đổi semantics. Nếu metric trước đo thời gian toàn bộ request nhưng sau chỉ đo thời gian xử lý nội bộ, đây là thay đổi ý nghĩa dù tên và unit vẫn giống nhau.

## 3. Unit nên theo quy ước UCUM

OpenTelemetry khuyến nghị unit theo UCUM để backend và công cụ có thể hiểu thống nhất. Một số unit thường gặp:

| Đại lượng | Unit ví dụ | Ý nghĩa |
| --- | --- | --- |
| Thời gian | s | giây |
| Thời gian mili giây | ms | millisecond |
| Dữ liệu | By | byte |
| Tốc độ dữ liệu | By/s | byte mỗi giây |
| Tỉ lệ | 1 | không thứ nguyên |
| Số request | {request} | số request |
| Số kết nối | {connection} | số kết nối |

Không tự đặt những chuỗi unit không theo quy ước nếu đã có unit chuẩn. Đặc biệt, không ghi duration bằng millisecond nhưng khai báo unit là second; dữ liệu vẫn có thể export thành công nhưng mọi biểu đồ và alert dùng đơn vị sẽ sai.

## 4. Metric name là một phần của contract

Metric name thường được dùng trong truy vấn backend, dashboard, recording rules, alert rules và báo cáo. Đổi tên metric có thể làm các consumer hiện tại không còn tìm thấy series.

Ví dụ thay đổi:

| Schema cũ | Schema mới | Tác động |
| --- | --- | --- |
| app.order.duration | app.order.processing.duration | Tên series thay đổi |
| app.http.requests | app.http.server.requests | Consumer cần cập nhật query |
| app.payload.bytes | app.payload.size | Cần xác nhận ý nghĩa mới có tương đương |
| app.orders.count | app.orders.completed | Có thể thay đổi phạm vi sự kiện được đếm |

Không đổi tên chỉ để làm đẹp. Trước khi đổi, xác nhận tên mới mô tả đúng phép đo và thống nhất với naming convention của module/service.

## 5. Đổi unit dưới cùng một metric name là breaking change

Giả sử metric cũ phát duration bằng millisecond:

~~~java
histogram.record(250); // unit: ms
~~~

Sau đó code được đổi để ghi giây:

~~~java
histogram.record(0.250); // unit: s
~~~

Nếu tên metric giữ nguyên nhưng unit và scale thay đổi, một số backend có thể tạo stream khác, một số query có thể đọc nhầm hoặc dashboard hiển thị giá trị lệch 1000 lần. Hành vi phụ thuộc backend và cách metric được ingest; không dựa vào việc backend có tự nhận ra unit mismatch hay không.

Cách an toàn là phát hành metric mới với contract rõ ràng, ví dụ:

| Metric | Unit | Giá trị cho cùng một phép đo |
| --- | --- | ---: |
| app.order.duration.ms | ms | 250 |
| app.order.processing.duration | s | 0.250 |

Tên có hậu tố unit ở ví dụ đầu chỉ minh họa schema cũ. Với schema mới, ưu tiên unit field và tên diễn tả phép đo. Không tiếp tục ghi hai scale khác nhau vào cùng metric identity.

## 6. Thay đổi metric type cũng là breaking change

Metric type quyết định semantics và phép toán downstream có thể thực hiện.

| Type | Ý nghĩa | Thay đổi cần cân nhắc |
| --- | --- | --- |
| Counter / Sum monotonic | Giá trị tích lũy chỉ tăng | Đổi thành Gauge làm thay đổi semantics |
| UpDownCounter | Giá trị có thể tăng hoặc giảm | Không tương đương Counter |
| Histogram | Phân phối các observation | Đổi thành Gauge làm mất phân phối |
| Gauge | Giá trị quan sát tại thời điểm collection | Không thể cộng như Counter |

Ví dụ số worker đang hoạt động là giá trị có thể tăng/giảm, không nên biểu diễn bằng monotonic Counter. Nếu metric cũ đã được sử dụng sai type và cần sửa, phát hành contract mới và cập nhật consumer; không âm thầm đổi type tại cùng metric name.

## 7. Attributes là một phần của schema

Attributes xác định dimensions để phân biệt data point. Thay đổi attribute key, type hoặc semantics có thể làm backend tạo series mới hoặc query không còn khớp.

Ví dụ:

| Cũ | Mới | Rủi ro |
| --- | --- | --- |
| http.method | http.request.method | Dashboard cũ không tìm thấy dimension |
| route với URL đầy đủ | http.route dạng route template | Giá trị và cardinality thay đổi |
| status dạng string | status code dạng integer | Query/label matching thay đổi |
| region lấy từ request | region lấy từ Resource detector | Nguồn và phạm vi dữ liệu thay đổi |

Không chỉ đổi tên key. Cần xác nhận value semantics, kiểu dữ liệu, tập giá trị, cardinality và phạm vi Resource hay data point. Một attribute chuyển từ Resource sang data point cũng là thay đổi schema vì cách grouping và truy vấn thay đổi.

## 8. Histogram boundaries là contract cần quản trị

Histogram explicit bucket boundaries ảnh hưởng cách backend tính phân phối và percentile. Nếu đổi boundaries, dữ liệu trước và sau có thể không còn so sánh trực tiếp trong cùng cách truy vấn.

Ví dụ schema cũ:

~~~yaml
explicit_bucket_boundaries:
  - 0.1
  - 0.5
  - 1
  - 5
~~~

Schema mới:

~~~yaml
explicit_bucket_boundaries:
  - 0.01
  - 0.05
  - 0.1
  - 0.25
  - 0.5
  - 1
  - 2.5
~~~

Việc thêm bucket có thể cải thiện độ phân giải cho latency thấp, nhưng backend cần xử lý đúng các histogram stream và thời điểm thay đổi. Không trộn dữ liệu có boundaries khác nhau như thể chúng cùng một schema nếu backend không hỗ trợ chuyển đổi tương thích.

## 9. Temporality cũng ảnh hưởng cách diễn giải

Sum và Histogram có thể được export theo cumulative hoặc delta temporality. Đây là một phần của contract vì query và backend cần biết mỗi điểm đại diện cho khoảng nào.

- Cumulative: aggregation từ start time của chuỗi.
- Delta: aggregation của interval hiện tại.

Đổi temporality có thể làm các query rate/total thay đổi. Một dashboard giả định cumulative có thể tính sai khi nhận delta; một pipeline giả định delta có thể đếm lặp khi nhận cumulative.

Khi thay đổi temporality, kiểm tra SDK exporter preference, MetricReader, Collector processors, backend ingest semantics và toàn bộ query. Không đổi chỉ một phía.

## 10. Resource và Instrumentation Scope cũng cần ổn định

Resource mô tả nguồn phát telemetry, ví dụ service name, environment và instance. Instrumentation Scope mô tả thư viện hoặc module tạo metric.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Resource | service.name=order-service | Nhận diện service phát dữ liệu |
| Resource | deployment.environment.name=production | Nhận diện môi trường |
| Instrumentation Scope | com.example.orders | Nhận diện module tạo metric |
| Scope version | 2.1.0 | Phiên bản instrumentation library |
| Schema URL | URI của schema được áp dụng | Cho biết schema version/semantics liên quan |

Đổi service.name có thể tách series và ảnh hưởng dashboard theo service. Đổi Instrumentation Scope version không nhất thiết có nghĩa metric schema đổi, nhưng cần xem liệu tên, attributes hoặc semantics có thay đổi không.

Không dùng service.version thay cho schema version. Application version mô tả bản build; schema version mô tả hợp đồng telemetry.

## 11. Schema URL giúp nhận diện schema nhưng không tự migrate dữ liệu

OpenTelemetry có thể gắn schema URL với Resource hoặc Instrumentation Scope khi SDK/API hỗ trợ. URL này chỉ ra schema được dùng để diễn giải các thuộc tính hoặc telemetry tương ứng.

Schema URL hữu ích khi:

- Chuyển từ semantic convention cũ sang mới.
- Nhận diện Resource attributes theo schema version.
- Xác định scope metadata được tạo theo quy ước nào.
- Cho phép thành phần downstream biết dữ liệu thuộc schema nào.

Schema URL không tự động đổi mọi metric name, unit hoặc attribute trong backend. Cần component và schema mapping hỗ trợ chuyển đổi thực tế; nếu không, schema URL chỉ là metadata nhận diện.

Khi thay đổi schema URL, xác nhận các Resource/Scope được gộp hoặc chuyển đổi có semantics tương thích. Không gắn URL mới lên dữ liệu cũ nếu dữ liệu đó vẫn theo schema cũ.

## 12. Semantic conventions là nền tảng cho schema chung

Semantic conventions chuẩn hóa tên và ý nghĩa attributes, spans, metrics và events cho các công nghệ như HTTP, database, RPC và messaging.

Khi nâng cấp convention:

1. Đọc migration note của semantic convention liên quan.
2. Liệt kê key cũ và key mới.
3. Xác định key nào đổi tên, đổi ý nghĩa hoặc đổi kiểu.
4. Kiểm tra Java Agent/SDK instrumentation version.
5. Kiểm tra Collector transforms và backend mappings.
6. Cập nhật query, dashboard và alert.
7. Triển khai canary trước khi nâng cấp toàn bộ.

Không giả định mọi key cũ có mapping một-một sang key mới. Một key cũ có thể được tách thành nhiều key hoặc semantics mới có phạm vi khác.

## 13. Phân loại thay đổi tương thích

Một policy governance nên phân loại thay đổi trước khi merge:

| Loại thay đổi | Ví dụ | Mức độ |
| --- | --- | --- |
| Thêm metric mới | Thêm metric đo queue depth | Thường additive |
| Thêm attribute tùy chọn | Thêm result category có cardinality thấp | Additive nhưng cần xem cardinality |
| Sửa description | Làm rõ ý nghĩa mà không đổi semantics | Thường tương thích |
| Đổi metric name | Rename metric đang được sử dụng | Breaking với consumer |
| Đổi unit/scale | ms sang s | Breaking |
| Đổi metric type | Counter sang Gauge | Breaking |
| Đổi attribute key/type/meaning | string status sang integer code | Breaking với query |
| Đổi histogram boundaries | Thêm hoặc thay bucket | Cần migration và kiểm thử |
| Đổi temporality | cumulative sang delta | Breaking với consumer |
| Đổi Resource identity | service.name thay đổi | Có thể tách series và ownership |
| Giảm/đổi attribute values | Route hoặc status normalization | Có thể thay đổi grouping/cardinality |

“Additive” không đồng nghĩa không rủi ro. Thêm một attribute có giá trị động như user ID có thể gây cardinality explosion dù query cũ vẫn chạy.

## 14. Quy tắc đặt tên và đơn vị cho metric mới

Khi thiết kế metric mới:

- Dùng tên ổn định, dễ hiểu và theo convention của tổ chức.
- Dùng unit field thay vì nhúng đơn vị vào tên.
- Dùng unit UCUM phù hợp.
- Viết description mô tả chính xác đại lượng và phạm vi.
- Chọn instrument type đúng semantics.
- Giữ attributes có tập giá trị được kiểm soát.
- Không dùng request ID, trace ID hoặc user ID làm metric dimensions.
- Xác định aggregation và temporality cần cho backend.
- Ghi owner và consumer của metric.

Tên metric không nên chứa giá trị động, tenant cụ thể, phiên bản triển khai hoặc tên pod. Những thông tin đó thuộc Resource hoặc attributes phù hợp.

## 15. Version hóa schema telemetry

Tổ chức nên có nơi quản lý contract, ví dụ repository schema, catalog metrics hoặc manifest đi cùng module. Một contract cần owner và trạng thái vòng đời.

Trạng thái gợi ý:

- Draft: đang thiết kế.
- Active: producer phát và consumer được phép sử dụng.
- Deprecated: không khuyến nghị dùng cho consumer mới; có ngày dự kiến ngừng.
- Retired: producer đã ngừng phát và consumer cũ đã được chuyển đổi.

Schema version nên tăng khi có thay đổi theo policy nội bộ. Không nhất thiết gắn version vào mọi metric name; có thể quản lý version ở schema registry, manifest hoặc schema URL phù hợp. Điều quan trọng là producer/consumer có thể xác định contract đang dùng.

## 16. Lập inventory trước khi đổi metric

Trước khi rename hoặc đổi unit, tìm mọi nơi tiêu thụ metric:

- Dashboard và panel.
- Alert rules và recording rules.
- SLO calculations.
- Báo cáo vận hành và business metrics.
- Query trong runbook.
- Service khác đọc metrics API.
- ETL hoặc data warehouse pipeline.
- Exporter, Collector transform và relabel rules.

Ghi lại owner, mức độ sử dụng và deadline chuyển đổi. Nếu không biết ai đang dùng metric, không thể xác nhận thay đổi đã an toàn.

Không chỉ tìm metric name trong repository ứng dụng. Query có thể nằm trong Grafana, Prometheus rule files, Terraform, Helm values hoặc hệ thống quản trị dashboard riêng.

## 17. Quy trình migration khi đổi tên hoặc unit

Một migration an toàn thường có các giai đoạn:

1. **Inventory:** tìm producer và toàn bộ consumer của schema cũ.
2. **Contract:** định nghĩa metric mới, unit, type, attributes và semantics.
3. **Review:** owner ứng dụng, platform/observability và dashboard owner duyệt.
4. **Implement:** phát metric mới; nếu cần, tiếp tục phát metric cũ trong thời gian chuyển tiếp.
5. **Validate:** so sánh dữ liệu cũ/mới bằng workload giống nhau và kiểm tra quy đổi unit.
6. **Migrate consumers:** cập nhật dashboard, alert, recording rules và runbook.
7. **Observe:** chạy song song trong cửa sổ đủ dài để xác nhận dữ liệu và cảnh báo.
8. **Deprecate:** đánh dấu metric cũ và thông báo ngày ngừng.
9. **Retire:** ngừng metric cũ sau khi consumer đã chuyển và retention window đã qua.

Không bỏ qua bước inventory hoặc validation chỉ vì metric mới đã xuất hiện trong backend.

## 18. Dual-publish không có nghĩa cộng hai metric với nhau

Trong thời gian chuyển tiếp, producer có thể phát metric cũ và metric mới với tên riêng. Điều này giúp so sánh song song nhưng có nguy cơ đếm đôi nếu query cộng cả hai.

Ví dụ:

~~~java
oldDuration.record(durationMillis);
newDuration.record(durationMillis / 1000.0);
~~~

Hai histogram này biểu diễn cùng một sự kiện ở hai schema khác nhau. Không cộng count hoặc sum của cả hai vào cùng dashboard. Dùng panel so sánh riêng, hoặc query chỉ chọn một metric tại một thời điểm.

Nếu backend hỗ trợ recording rule chuẩn hóa về một tên/unit thống nhất, cần bảo đảm rule chỉ đọc một nguồn trong từng giai đoạn và không cộng dữ liệu trùng.

## 19. Quy đổi unit phải được kiểm thử bằng dữ liệu đã biết

Ví dụ chuyển milliseconds sang seconds:

~~~java
double durationSeconds = durationMillis / 1000.0;
newDuration.record(durationSeconds);
~~~

Các test nên dùng giá trị dễ xác nhận:

| Input cũ | Output mới mong đợi |
| ---: | ---: |
| 1 ms | 0.001 s |
| 250 ms | 0.25 s |
| 1000 ms | 1 s |
| 2500 ms | 2.5 s |

Kiểm tra không chỉ một sample mà cả phân phối histogram, count, sum và bucket assignment. Chia số nguyên có thể làm mất phần thập phân nếu dùng kiểu integer; dùng kiểu phù hợp với độ chính xác cần thiết.

Không chuyển đổi unit bằng cách chỉ sửa metadata. Nếu giá trị vẫn là 250 nhưng unit đổi từ ms sang s, dữ liệu bị sai 1000 lần.

## 20. Kiểm tra schema bằng InMemoryMetricReader

Java SDK testing cho phép thu MetricData trong bộ nhớ để kiểm tra tên, type, unit, description, attributes và aggregation trước khi export.

Ví dụ khung:

~~~java
InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = provider.get("com.example.orders", "2.0.0");

DoubleHistogram duration = meter.histogramBuilder(
        "app.order.processing.duration")
    .setDescription("Time spent processing an order")
    .setUnit("s")
    .build();

duration.record(0.25);

Collection<MetricData> data = reader.collectAllMetrics();
~~~

Test cần xác nhận metric mới có đúng name, unit, type và point values. Đóng provider sau test. Đồng bộ artifact SDK/testing bằng BOM; API cụ thể phụ thuộc phiên bản Java SDK.

## 21. Contract test cho attributes và temporality

Ngoài name/unit, cần kiểm tra:

- Data point có đúng attribute keys và value types.
- Không có dimension bị đổi semantics.
- Resource service identity đúng.
- Instrumentation Scope đúng module/version.
- Histogram boundaries đúng.
- Sum/Histogram temporality đúng với exporter/reader.
- Cardinality không tăng ngoài dự kiến.
- Schema URL đúng nếu contract sử dụng schema URL.

Một contract test nên thất bại khi một thay đổi vô tình đổi unit, metric type hoặc attribute key mà không cập nhật contract. Test không nên chỉ kiểm tra metric tồn tại.

## 22. Kiểm tra dashboard và alert trước khi retire schema cũ

Một metric có thể được phát đúng nhưng dashboard vẫn sai nếu query dùng tên cũ hoặc giả định unit cũ.

Kiểm tra:

- Panel query đã chuyển sang metric mới chưa?
- Unit hiển thị có khớp metric unit không?
- Threshold alert đã được quy đổi chưa?
- Recording rules có còn đọc metric cũ không?
- SLO calculation có thay đổi semantics không?
- Dashboard có vô tình cộng cả metric cũ và mới không?
- Runbook và annotation có mô tả tên/unit mới không?

Ví dụ threshold 500 ms tương đương 0.5 s. Nếu metric chuyển từ ms sang s mà alert threshold vẫn là 500, cảnh báo sẽ không còn ý nghĩa.

## 23. Theo dõi migration và quyết định ngừng metric cũ

Trong giai đoạn dual-publish, theo dõi:

- Tỉ lệ producer đã phát metric mới.
- Số service/instance còn phát metric cũ.
- Dashboard/alert còn query metric cũ.
- Chênh lệch count/sum sau quy đổi.
- Missing data và cardinality sau migration.
- Backend ingestion errors.
- Owner đã xác nhận chuyển đổi hay chưa.

Chỉ retire metric cũ khi producer coverage và consumer migration đạt tiêu chí đã thống nhất. Thời gian deprecation nên đủ dài để bao phủ chu kỳ deploy, dashboard review, retention và quy trình release của các đội.

## 24. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Dashboard giảm 1000 lần | Unit đổi ms sang s nhưng query/threshold chưa đổi | Cập nhật unit và threshold đồng bộ |
| Metric mới xuất hiện thành series khác | Metric name hoặc Resource identity đổi | Cập nhật consumer và migration plan |
| Backend có cùng tên nhưng unit không nhất quán | Producer versions phát scale khác nhau | Tách schema/metric mới, không trộn scale |
| Alert không kích hoạt | Query vẫn dùng tên cũ hoặc threshold cũ | Kiểm tra alert rule và recording rule |
| Histogram percentile thay đổi bất thường | Boundaries hoặc unit thay đổi | Kiểm tra bucket schema và quy đổi |
| Query không còn match attribute | Key/type/value semantics thay đổi | Cập nhật query và contract test |
| Cardinality tăng sau migration | Thêm attribute có nhiều giá trị động | Giới hạn dimensions và chuẩn hóa route |
| Metric cũ và mới bị cộng đôi | Dual-publish nhưng query cộng cả hai | Chỉ chọn một nguồn cho mỗi phép tính |
| Schema URL đổi nhưng dữ liệu không đổi | Mong URL tự động transform telemetry | Thêm mapping/transform có hỗ trợ hoặc sửa producer |
| Instrumentation Scope đổi bị hiểu là schema đổi | Nhầm scope version với metric contract | Kiểm tra metric schema độc lập |

## 25. Checklist governance cho thay đổi telemetry schema

- [ ] Có owner và contract cho metric.
- [ ] Ghi rõ name, description, unit, type và semantics.
- [ ] Dùng unit theo UCUM và kiểm tra scale thực tế.
- [ ] Khai báo attributes, kiểu dữ liệu và cardinality dự kiến.
- [ ] Ghi Resource, Instrumentation Scope, aggregation và temporality liên quan.
- [ ] Phân loại thay đổi additive hay breaking.
- [ ] Không đổi unit hoặc meaning dưới cùng metric identity mà không migration.
- [ ] Kiểm tra histogram boundaries và temporality.
- [ ] Dùng schema URL đúng vai trò; không coi nó là công cụ tự chuyển đổi.
- [ ] Tìm tất cả dashboard, alert, SLO, runbook và consumer.
- [ ] Phát hành contract mới và review với owner liên quan.
- [ ] Dual-publish có thời hạn nếu cần, tránh double count.
- [ ] Kiểm thử quy đổi unit bằng giá trị đã biết.
- [ ] Contract test name/type/unit/attributes/Resource/Scope.
- [ ] Kiểm tra query, threshold và unit hiển thị của dashboard.
- [ ] Theo dõi coverage và chênh lệch trong giai đoạn migration.
- [ ] Đánh dấu deprecated và thông báo ngày retire.
- [ ] Chỉ ngừng metric cũ sau khi consumer đã chuyển.

Schema telemetry là hợp đồng giữa producer và mọi hệ thống đang tiêu thụ dữ liệu. Đổi tên, unit, type, attributes, boundaries hoặc temporality đều có thể thay đổi cách backend diễn giải và cách dashboard/alert hoạt động. Khi quản lý contract có owner, phân loại breaking changes, kiểm thử MetricData và chuyển đổi theo giai đoạn, nhóm có thể nâng cấp instrumentation mà không làm mất khả năng so sánh hay âm thầm làm sai số liệu vận hành.

## Tài liệu tham khảo

- [OpenTelemetry Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [OpenTelemetry semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry schema URL and schema concepts](https://opentelemetry.io/docs/specs/otel/schemas/)
