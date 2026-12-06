# Cardinality của số đo và tổ hợp thuộc tính

Trong OpenTelemetry, một metric có thể được ghi với nhiều tổ hợp thuộc tính khác nhau. Mỗi tổ hợp giá trị tạo ra một data stream riêng; khi đưa sang backend dạng time series, mỗi stream thường trở thành một time series hoặc một tập chuỗi liên quan. Số lượng stream phân biệt được gọi là cardinality. Cardinality tăng nhanh khi metric mang các thuộc tính có nhiều giá trị, đặc biệt là ID thay đổi theo request như user ID, session ID, order ID hoặc URL đầy đủ.

Cardinality cao làm tăng bộ nhớ và công việc aggregation ở SDK, kích thước telemetry gửi qua mạng, tải xử lý của Collector, số series và chi phí lưu trữ/index ở backend. Nó cũng làm truy vấn và dashboard chậm hơn, khiến các metric quan trọng khó được giữ trong giới hạn chi phí. Vì vậy, thiết kế metric cần chọn thuộc tính có miền giá trị hữu hạn, ổn định và thực sự cần cho câu hỏi vận hành.

Bài này giải thích metric stream identity, cardinality của tổ hợp Resource và data point attributes, cách ước lượng số series, tác động của histogram, phân biệt cardinality metrics với traces/logs, cách thiết kế dimensions có giới hạn, dùng route template và exemplars, lọc/aggregate ở Java SDK hoặc Collector, cùng cách đo và kiểm soát cardinality trong production.

## Metric stream là gì?

Một metric mô tả một đại lượng như số request, thời gian xử lý, số lỗi hoặc mức sử dụng tài nguyên. Metric có thể được phát từ nhiều Resource và có nhiều data point attributes. Những yếu tố này xác định stream mà data point thuộc về.

Một cách hình dung metric stream identity gồm:

- Resource: service, instance, environment, region hoặc cluster phát dữ liệu.
- Instrumentation scope: tên và version của thư viện tạo metric.
- Metric descriptor: tên, loại dữ liệu, unit và aggregation semantics.
- Data point attributes: các dimensions của phép đo như method, route, status hoặc outcome.

Backend có thể chuyển một phần Resource attributes thành labels hoặc dimensions. Vì vậy, dù ứng dụng chỉ thêm vài thuộc tính vào data point, Resource attributes vẫn có thể làm số series tăng lên khi có nhiều service, instance hoặc môi trường.

~~~mermaid
flowchart TD
    A["Metric instrument"] --> B["Metric stream"]
    B --> C["Resource attributes"]
    B --> D["Instrumentation scope"]
    B --> E["Metric name / type / unit"]
    B --> F["Data point attributes"]
    C --> G["Distinct stream identity"]
    D --> G
    E --> G
    F --> G
    G --> H["Backend time series / aggregation"]
~~~

Ví dụ cùng metric http.server.request.duration có thể có các stream khác nhau:

| Resource | Data point attributes | Stream |
|---|---|---|
| service=orders, instance=pod-a | method=GET, route=/orders, status=200 | Stream A |
| service=orders, instance=pod-a | method=POST, route=/orders, status=201 | Stream B |
| service=orders, instance=pod-b | method=GET, route=/orders, status=200 | Stream C |

Ba tổ hợp khác nhau tạo ra ba stream khác nhau. Việc backend hiển thị một metric name không có nghĩa tất cả data point của metric đó nằm trong một chuỗi duy nhất.

## Cardinality là số tổ hợp khác nhau

Với một metric, cardinality thường được hiểu là số tổ hợp Resource và data point attributes thực sự xuất hiện trong một khoảng thời gian. Nếu một metric có các dimensions với số giá trị khác nhau, tích số các miền giá trị tạo ra một upper bound:

\[
\text{Cardinality}_{max} \approx \prod_{i=1}^{n} |\text{Values}(attribute_i)|
\]

Khi xét cả Resource dimensions:

\[
\text{Series}_{max} \approx
|\text{Resource combinations}| \times
|\text{Data point attribute combinations}|
\]

Đây là giới hạn lý thuyết. Số series thực tế thường thấp hơn vì không phải mọi tổ hợp đều xuất hiện. Tuy nhiên, khi hệ thống có nhiều service, region, instance và request dimensions, upper bound giúp phát hiện thiết kế có nguy cơ vượt ngân sách.

Ví dụ một metric request có các miền giá trị:

| Thuộc tính | Số giá trị tối đa giả định |
|---|---:|
| deployment environment | 3 |
| service name | 8 |
| cloud region | 4 |
| service instance | 12 |
| HTTP method | 6 |
| route template | 40 |
| response status | 6 |
| outcome | 3 |

Upper bound là:

\[
3 \times 8 \times 4 \times 12 \times 6 \times 40 \times 6 \times 3
= 4{,}976{,}640
\]

Không phải mọi metric đều dùng mọi thuộc tính trên, và không phải mọi tổ hợp đều hợp lệ. Nhưng phép tính cho thấy một metric có thể tạo ra hàng triệu series nếu dimensions được thêm thiếu kiểm soát.

Nếu bỏ một dimension có 12 giá trị, upper bound giảm tối đa 12 lần. Nếu thay route thô có hàng chục nghìn giá trị bằng 40 route template, số tổ hợp giảm mạnh mà vẫn giữ được phân loại theo endpoint nghiệp vụ.

## Bounded và unbounded attributes

Thuộc tính nên được đánh giá theo số giá trị có thể xuất hiện, khả năng tăng theo thời gian và giá trị phân tích mà nó mang lại.

| Nhóm | Ví dụ | Đặc điểm | Khuyến nghị |
|---|---|---|---|
| Bounded | HTTP method, outcome, protocol | Miền giá trị nhỏ và tương đối ổn định | Thường phù hợp làm metric dimensions |
| Bounded theo chuẩn | HTTP status code, error category | Số giá trị có giới hạn nhưng cần chuẩn hóa | Dùng giá trị chuẩn, tránh message tự do |
| Semi-bounded | service instance, pod, region, tenant tier | Có thể tăng khi scale hoặc thêm tenant | Đánh giá số lượng, churn và nhu cầu drill-down |
| Unbounded | user ID, session ID, request ID, order ID | Có thể tạo giá trị mới gần như mỗi request | Không dùng làm metric dimensions thông thường |
| High-cardinality text | URL đầy đủ, SQL, exception message | Nhiều chuỗi khác nhau, có thể chứa dữ liệu nhạy cảm | Chuẩn hóa hoặc loại bỏ khỏi metrics |

Một thuộc tính không tự động an toàn chỉ vì giá trị hiện tại ít. Ví dụ tenant ID có thể có vài chục tenant lúc đầu nhưng tăng lên hàng chục nghìn khi nền tảng mở rộng. Đánh giá cardinality theo kế hoạch tăng trưởng và số instance tối đa, không chỉ theo dữ liệu staging.

### Những thuộc tính thường gây nổ cardinality

Tránh gắn các giá trị sau vào metric data points nếu không có giới hạn rõ:

- User ID, customer ID, account ID, session ID.
- Request ID, trace ID, span ID.
- Order ID, payment ID, transaction ID.
- URL đầy đủ có path parameter hoặc query string.
- SQL statement, exception message hoặc error detail tự do.
- IP address, email hoặc tên người dùng.
- Timestamp, UUID ngẫu nhiên hoặc giá trị tạo mới theo từng request.

Các giá trị này có thể hữu ích trong traces hoặc logs để điều tra một request cụ thể, nhưng metrics được tổng hợp theo dimensions và cần số tổ hợp có giới hạn. Đưa trace ID vào metric label vừa làm cardinality tăng gần theo số request, vừa phá khả năng aggregate. Dùng exemplars để liên kết một phép đo với trace mẫu khi backend hỗ trợ.

## Route template thay cho URL thô

Một lỗi phổ biến là dùng URL thực tế làm dimension. Hai request:

- /orders/10001
- /orders/10002

có thể cùng thuộc route template /orders/{orderId}. Nếu metric dùng URL thô, mỗi order ID tạo thêm series. Nếu dùng route template, các request được gom theo một endpoint ổn định.

| Không nên dùng | Nên dùng | Lý do |
|---|---|---|
| /users/8f1... | /users/{userId} | Loại ID biến thiên theo request |
| /orders/10001/items/2 | /orders/{orderId}/items/{itemId} | Giữ cấu trúc endpoint |
| /search?q=phone | /search | Không đưa query string vào dimension |
| JDBC URL có database/session cụ thể | Tên database hoặc pool đã chuẩn hóa | Tránh endpoint có giá trị thay đổi |
| Exception message đầy đủ | error.type hoặc error.category | Nhóm lỗi theo loại ổn định |

Trong HTTP semantic conventions, http.route biểu diễn route template nếu framework cung cấp. Ưu tiên route đã chuẩn hóa từ instrumentation thay vì tự phân tích raw URL. Với Spring MVC, route template có thể đến từ framework instrumentation; kiểm tra metric và tag thực tế để chắc chắn dimension không chứa path parameter.

Không thay raw URL bằng một chuỗi rút gọn tùy ý mà vẫn giữ query parameter hoặc identifier. Chuẩn hóa ở nơi biết cấu trúc route, sau đó kiểm tra giá trị đã xuất ở backend.

## Resource attributes cũng góp phần tạo cardinality

Resource attributes mô tả nguồn phát telemetry. Các thuộc tính như service.name, deployment.environment.name, cloud.region và service.instance.id thường có ích để phân tích vận hành. Tuy nhiên, mỗi giá trị Resource mới có thể tạo thêm series cho các metric được phát từ Resource đó.

Một số lưu ý:

- service.name nên ổn định theo service logic, không đổi theo từng request.
- service.instance.id cần phân biệt instance đang chạy đồng thời, nhưng instance churn cao làm tăng series churn.
- deployment.environment.name nên dùng tập giá trị chuẩn như production, staging, development.
- cloud.region và cluster nên dùng mã ổn định, tránh hostname tùy ý hoặc tên node có vòng đời rất ngắn nếu không cần.
- Không đưa tenant theo request vào Resource của JVM phục vụ nhiều tenant; Resource được dùng chung cho telemetry của tiến trình.

Không loại bỏ mọi Resource attributes để giảm series. Thiếu service/instance identity có thể khiến backend gộp các nguồn độc lập vào cùng một chuỗi, gây xung đột hoặc làm mất khả năng phân tích theo instance. Chọn dimensions có chủ đích và xác minh cách exporter/backend chuyển Resource attributes thành labels.

## Histogram làm tăng số chuỗi như thế nào?

Histogram ghi phân phối giá trị thay vì chỉ ghi một số trung bình. Trong OTLP, một Histogram data point có thể chứa bucket counts, sum và count cho một tổ hợp attributes. Khi chuyển sang Prometheus classic histogram, mỗi bucket thường trở thành một series riêng, cộng thêm series cho sum và count.

Nếu histogram có B finite bucket boundaries, Prometheus classic histogram thường có B + 1 bucket series vì có thêm bucket +Inf, cộng thêm series cho sum và count. Tổng là khoảng B + 3 chuỗi cho mỗi tổ hợp labels. Ví dụ 10 finite boundaries có thể tạo 13 chuỗi, tùy cách exporter/backend biểu diễn.

Nếu metric duration có 1.000 tổ hợp dimensions và 13 chuỗi cho mỗi tổ hợp, số series classic histogram có thể xấp xỉ 13.000. Vì vậy, histogram cần được tính riêng trong ngân sách cardinality.

Không giảm số bucket một cách tùy tiện nếu việc đó làm mất độ phân giải ở vùng latency quan trọng. Hãy chọn boundaries dựa trên SLO và phân phối thực tế, loại bỏ dimensions ít giá trị trước, rồi đánh giá chi phí histogram sau khi quy đổi sang backend.

Native histogram hoặc OTLP-native backend có thể biểu diễn histogram khác classic Prometheus series. Xác minh semantics của backend/exporter thay vì áp dụng hệ số B + 2 cho mọi hệ thống.

## Cardinality khác gì volume và số lượng metric?

Ba khái niệm thường bị nhầm:

| Khái niệm | Đo điều gì | Ví dụ |
|---|---|---|
| Metric count | Số tên metric/instrument khác nhau | 80 metric names |
| Cardinality | Số stream/series khác nhau của từng metric hoặc tổng series | Một metric có 50.000 series |
| Data point volume | Số điểm được gửi trong một đơn vị thời gian | 2 triệu data points/giờ |

Một metric có cardinality thấp vẫn có thể tạo lượng dữ liệu lớn nếu collection interval rất ngắn. Ngược lại, một metric được ghi thưa nhưng có hàng trăm nghìn dimensions vẫn tạo chi phí index và metadata đáng kể. Cần theo dõi cả active series, series churn, samples/data points và ingest bytes.

Cardinality của traces và logs có ý nghĩa khác. Trace attributes hoặc log attributes có nhiều giá trị không tự động tạo metric time series, nhưng có thể làm tăng bytes lưu trữ, index size, chi phí tìm kiếm và nguy cơ lộ PII. Không dùng thuật ngữ metric cardinality để mô tả mọi loại telemetry.

## Cardinality tác động đến chi phí ở đâu?

~~~mermaid
flowchart TD
    A["Nhiều attribute combinations"] --> B["Nhiều metric streams"]
    B --> C["SDK aggregation state"]
    B --> D["OTLP payload / network"]
    B --> E["Collector memory and CPU"]
    B --> F["Backend active series"]
    F --> G["Index / storage / query cost"]
    F --> H["Dashboard and alert complexity"]
~~~

Chi phí xuất hiện ở nhiều lớp:

1. **Java SDK hoặc MeterRegistry:** giữ aggregation state cho từng stream, tạo data point và quản lý attribute sets.
2. **Mạng:** nhiều stream làm payload lớn hơn, tăng bandwidth và số request/export.
3. **Collector:** decode, transform, batch và export nhiều data points; memory và CPU tăng.
4. **Backend ingestion:** tạo và quản lý nhiều series, metadata và index entries.
5. **Lưu trữ:** samples, labels và index chiếm dung lượng; series churn tạo thêm công việc compaction/retention.
6. **Query và dashboard:** truy vấn phải quét nhiều series; biểu đồ có thể có quá nhiều legend hoặc dimensions khó đọc.
7. **Chi phí thương mại:** một số backend tính phí theo active series, samples, ingest bytes hoặc retention.

Giảm cardinality ở Collector có thể giảm dữ liệu đến backend, nhưng SDK vẫn có thể đã tạo và giữ các stream trước đó. Giải pháp hiệu quả nhất thường bắt đầu từ instrumentation/SDK hoặc MeterRegistry, sau đó dùng Collector như lớp kiểm soát bổ sung.

## Thiết kế metric dimensions theo câu hỏi vận hành

Trước khi thêm một attribute, hãy trả lời:

- Người vận hành sẽ dùng nó để lọc, nhóm hoặc so sánh điều gì?
- Miền giá trị tối đa là bao nhiêu ở quy mô production?
- Giá trị có ổn định qua thời gian hay thay đổi theo từng request?
- Có thể thay bằng một nhóm chuẩn hóa hoặc route template không?
- Dimension có thể được giữ trong traces/logs thay vì metrics không?
- Backend có tính phí hoặc giới hạn theo series không?

Ví dụ cho metric HTTP request:

| Dimension | Quyết định | Lý do |
|---|---|---|
| http.request.method | Giữ | Miền giá trị nhỏ |
| http.route | Giữ sau chuẩn hóa | Cho phép phân tích theo endpoint |
| http.response.status_code | Giữ hoặc nhóm theo status class nếu cần | Miền giá trị có giới hạn |
| error.type | Giữ nếu dùng taxonomy ổn định | Hỗ trợ phân tích lỗi |
| user.id | Loại khỏi metrics | Gần như không giới hạn |
| request.id | Loại khỏi metrics | Mỗi request có giá trị riêng |
| url.query | Loại | Có thể chứa dữ liệu nhạy cảm và cardinality cao |
| service.instance.id | Giữ khi cần chẩn đoán instance | Đánh giá số replica và churn |

Một thiết kế tốt thường dùng dimensions đủ để trả lời câu hỏi cấp service/route/region, còn điều tra từng request dùng Trace ID và log correlation.

## Tenant và cardinality

Tenant ID có thể là dimension hợp lệ trong một số nền tảng, nhưng cần đánh giá quy mô và mục đích:

- Nếu chỉ có vài tenant lớn và cần dashboard riêng, tenant dimension có thể khả thi với ngân sách được kiểm soát.
- Nếu có hàng chục nghìn tenant, tạo series cho mọi tenant trên mọi metric có thể rất tốn kém.
- Nếu tenant tăng liên tục, series churn và retention metadata có thể trở thành vấn đề.
- Nếu chỉ cần phân tích theo nhóm khách hàng, tenant tier, plan hoặc region có thể cung cấp thông tin với cardinality thấp hơn.
- Nếu cần điều tra một tenant cụ thể, traces/logs có thể phù hợp hơn metrics, với quyền truy cập và chính sách dữ liệu riêng.

Không đưa tenant ID chưa xác thực vào metric attributes. Không dùng metric labels làm ranh giới authorization; backend phải áp dụng access control độc lập. Với workload multi-tenant, tenant theo request thường là span/log attribute sau authentication, không phải Resource attribute của cả JVM.

## Dùng exemplars để nối metrics với traces

Một lý do nhóm phát triển thêm trace ID vào metric labels là muốn mở từ metric spike sang trace cụ thể. Cách đó tạo một series gần như cho mỗi trace và làm cardinality tăng theo request.

Exemplars cho phép metric data point tham chiếu một trace mẫu mà không biến Trace ID thành dimension của mọi series. Khi SDK, exporter và backend hỗ trợ exemplars:

- Giữ metric dimensions ổn định và có giới hạn.
- Gắn trace context vào exemplar theo cơ chế hỗ trợ.
- Từ dashboard metric, mở trace đại diện để điều tra request.
- Kiểm tra sampling và exemplar retention để hiểu vì sao không phải mọi data point đều có trace link.

Exemplar không thay thế traces và không bảo đảm mỗi metric sample có một trace. Nó là cầu nối chọn lọc giữa metric aggregate và trace data.

## Giới hạn ở Java SDK và Micrometer

Nên ngăn cardinality không cần thiết càng gần nơi tạo metric càng tốt.

Với OpenTelemetry SDK, có thể dùng View để chọn aggregation và tập attribute được giữ cho một instrument. Cách đăng ký View và API attribute filter phụ thuộc Java SDK version; hãy cấu hình theo version thực tế và kiểm tra output OTLP sau khi áp dụng.

SDK metrics có thể áp dụng cardinality limit cho số tổ hợp attribute của từng instrument và xử lý các điểm vượt giới hạn bằng overflow aggregation theo implementation/spec version. Không dựa vào giới hạn mặc định như một chính sách thiết kế; xác minh giới hạn của Java SDK đang chạy, số điểm overflow và cách Reader/exporter xử lý.

Nếu ứng dụng dùng Micrometer, MeterFilter có thể giới hạn số giá trị tag hoặc từ chối meter khi vượt ngưỡng. Ví dụ:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsConfiguration {

    @Bean
    MeterFilter httpRouteCardinalityLimit() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        );
    }
}
~~~

Ví dụ dùng tên meter và tag phổ biến ở một số cấu hình Spring/Micrometer. Tên thực tế có thể khác theo phiên bản và instrumentation; kiểm tra meter name/tag trong ứng dụng. Ngưỡng 100 chỉ là ví dụ, cần chọn theo số route hợp lệ. Filter deny có thể khiến meter mới bị loại sau khi đạt ngưỡng; phải theo dõi để không vô tình bỏ metric quan trọng.

Không thêm tag có giá trị động vào mỗi lần gọi MeterRegistry. Tránh tạo meter name có chứa ID hoặc path cụ thể; meter name cũng cần ổn định.

## Lọc và biến đổi ở Collector

Collector có thể là lớp bảo vệ bổ sung để loại bỏ dimensions không mong muốn trước khi export. Transform processor hỗ trợ xử lý metric data point attributes qua OTTL trong các phiên bản có component tương ứng.

Ví dụ loại bỏ hai attribute không nên tồn tại trên metrics:

~~~yaml
processors:
  transform/drop_unbounded:
    metric_statements:
      - context: datapoint
        statements:
          - delete_key(attributes, "user.id")
          - delete_key(attributes, "session.id")

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [transform/drop_unbounded, batch]
      exporters: [otlp]
~~~

Đây là ví dụ minh họa; xác minh transform processor, OTTL context và cú pháp với Collector distribution/version đang chạy. Nếu attributes đã được chuyển thành Resource attributes hoặc nằm ở scope khác, câu lệnh datapoint sẽ không xóa chúng.

**Cảnh báo quan trọng:** xóa một dimension có thể khiến nhiều data point trước đây thuộc các stream khác nhau trở thành cùng một tổ hợp attributes. Điều đó không tự động cộng hoặc aggregate các giá trị đúng semantics. Với Sum, Histogram hoặc Gauge, việc gộp cần một phép aggregation phù hợp và phải giữ temporality, timestamp, start time cùng các thuộc tính còn lại. Nếu chỉ xóa key rồi gửi các điểm trùng identity, backend có thể ghi đè, báo out-of-order hoặc xử lý không như mong muốn.

Khi cần gộp series, thực hiện aggregation có chủ đích ở SDK View, MeterRegistry hoặc metric transform processor hỗ trợ aggregation labels. Kiểm tra metric type, temporality và cách xử lý histogram trước khi triển khai.

Filter processor có thể loại metric hoặc data point theo điều kiện; nó hữu ích khi một metric không cần thiết ở backend. Nhưng filter không thay thế phép aggregate nếu mục tiêu là giữ tổng số đo sau khi bỏ dimension.

## Không giải quyết cardinality bằng sampling traces

Head sampling hoặc tail sampling giảm số traces được lưu, nhưng không tự giảm số metric streams. Metrics thường được aggregate độc lập với quyết định sampling của traces. Giảm tỷ lệ trace sampling không làm user ID hoặc request ID trong metric attributes trở nên an toàn.

Các cách xử lý đúng theo signal:

| Signal | Cách kiểm soát chi phí/cardinality |
|---|---|
| Metrics | Giới hạn dimensions, SDK views, MeterFilter, aggregation, filter |
| Traces | Sampling, giới hạn span attributes/events/links, giảm payload |
| Logs | Log level, filtering, redaction, giới hạn fields và index policy |

Không bỏ metric quan trọng chỉ vì traces đang được sample thấp. Hãy quản lý từng signal theo mục tiêu quan sát và ngân sách riêng.

## Xây dựng ngân sách cardinality

Đặt ngân sách theo từng metric quan trọng thay vì chỉ đặt một giới hạn tổng:

1. Liệt kê metric name và nơi phát.
2. Liệt kê Resource attributes và data point attributes.
3. Ước lượng số giá trị tối đa ở quy mô production.
4. Tính upper bound cho từng metric.
5. Xác định dimensions bắt buộc và dimensions có thể bỏ/chuẩn hóa.
6. Ước lượng riêng histogram bucket expansion.
7. So sánh với giới hạn active series, ingest và chi phí của backend.
8. Đặt cảnh báo cho active series, series churn và metric vượt ngân sách.

Ví dụ một ngân sách khởi đầu:

| Nhóm metric | Dimensions chính | Mục tiêu cardinality |
|---|---|---|
| HTTP request count | service, route template, method, status class | Thấp đến trung bình, theo số route có giới hạn |
| JVM memory | service, instance, memory area | Theo số instance và loại vùng nhớ |
| Database pool | service, pool name, outcome | Theo số pool được khai báo |
| Business order count | service, operation, outcome | Theo taxonomy nghiệp vụ ổn định |
| Per-user activity | Không tạo metric theo user ID | Dùng traces/logs hoặc aggregate theo nhóm |

Ngưỡng cụ thể phụ thuộc backend, retention, tần suất scrape/collection và số tenant. Không dùng một con số mặc định cho mọi metric.

## Theo dõi cardinality trong production

Theo dõi các tín hiệu sau:

- Active series theo metric name và service.
- Số series mới mỗi giờ/ngày và tỷ lệ series churn.
- Số data points bị loại do SDK cardinality limit hoặc overflow.
- Số metric streams sau Collector transform/filter.
- Ingest bytes, samples/data points và exporter payload size.
- Collector CPU, memory, queue và export latency.
- Backend index size, query latency và giới hạn active series.
- Metric có dimension value tăng liên tục hoặc có giá trị giống UUID/path.

Tên metric nội bộ và dashboard của backend khác nhau. Dùng API/usage dashboard của backend và internal telemetry của Collector/SDK tương ứng; không sao chép tên metric giám sát từ một phiên bản khác mà chưa xác minh.

Khi cardinality tăng đột biến, tìm metric có số series tăng nhanh, sau đó phân rã theo attribute key/value. Một dimension có nhiều giá trị bất thường thường chỉ ra raw path, ID hoặc tag mới bị thêm vào instrumentation.

## Kiểm thử trước production

Tạo dữ liệu thử với các giá trị đại diện và cả trường hợp xấu:

| Trường hợp | Dữ liệu thử | Kết quả mong đợi |
|---|---|---|
| Route chuẩn | /orders/{orderId} | Các request cùng route dùng chung dimension |
| Path chứa ID | /orders/10001, /orders/10002 | Không tạo hai route label riêng |
| User ID | Hàng nghìn ID khác nhau | Không xuất thành metric dimension |
| Status code | Các mã HTTP hợp lệ | Miền giá trị hữu hạn |
| Tenant | Số tenant tăng theo dự báo | Vẫn nằm trong ngân sách hoặc không dùng tenant ID làm dimension |
| Histogram | Nhiều route/status combinations | Số chuỗi sau backend conversion nằm trong ngân sách |
| Instance churn | Pod restart/scale | Series mới và series cũ được theo dõi, không tăng vô hạn |
| Collector transform | Xóa dimension thử nghiệm | Aggregation semantics vẫn đúng, không tạo duplicate stream |

Các bước kiểm thử:

1. Ghi nhận baseline active series, data point rate và ingest bytes.
2. Phát metric với route template và các dimensions bounded.
3. Thử đưa ID động vào test instrumentation để xác nhận guardrail từ chối hoặc loại bỏ.
4. So sánh số stream ở SDK, Collector và backend.
5. Kiểm tra histogram expansion và query latency.
6. Kiểm tra exemplars liên kết trace mà không tạo Trace ID label.
7. Scale số instance và tenant giả lập đến quy mô dự kiến.
8. Xác nhận cảnh báo cardinality và overflow hoạt động.
9. Kiểm tra metric value sau aggregation/filter để phát hiện dữ liệu bị gộp sai.

Không chỉ nhìn số series cuối cùng. Kiểm tra metric semantics sau mọi bước aggregation để bảo đảm tổng, count, histogram và temporality vẫn phản ánh đúng dữ liệu nguồn.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Active series tăng gần theo request volume | Request ID, trace ID hoặc user ID đang là dimension | Loại attribute khỏi metrics; dùng traces/logs và exemplars |
| HTTP metric có hàng nghìn URI | Raw path hoặc query string được dùng thay route template | Chuẩn hóa theo framework route |
| Histogram tạo nhiều series hơn counter | Mỗi tổ hợp labels mở rộng theo bucket/sum/count | Rà soát dimensions và bucket boundaries |
| SDK memory tăng khi số tag tăng | Nhiều metric aggregation streams được giữ trong SDK | Giới hạn attributes bằng View/MeterFilter và kiểm tra cardinality limit |
| Collector transform xong backend báo duplicate | Xóa dimension làm nhiều stream trùng identity nhưng không aggregate | Thêm aggregation có chủ đích trước khi export |
| Dashboard query chậm | Backend phải đọc quá nhiều series hoặc label values | Giảm dimensions, rút gọn time range và dùng aggregate phù hợp |
| Series churn cao sau rollout | Instance identity thay đổi liên tục hoặc pod churn | Kiểm tra lifecycle, Resource attributes và retention |
| Tenant metric vượt ngân sách | Dùng tenant ID cho mọi metric | Dùng tenant tier/region hoặc chỉ phân tích tenant trong traces/logs |
| Không thấy trace từ metric | Backend/exporter chưa hỗ trợ exemplars hoặc sampling không giữ trace | Kiểm tra exemplar pipeline và trace sampling |
| Metric bị thiếu sau khi đạt giới hạn SDK | Cardinality limit/overflow hoặc filter deny đã kích hoạt | Theo dõi overflow/drop và chuẩn hóa dimensions |

## Checklist thiết kế và vận hành

- Xác định metric stream identity gồm Resource, scope, metric descriptor và data point attributes.
- Ước lượng upper bound từ số giá trị của từng dimension.
- Phân loại attributes thành bounded, semi-bounded và unbounded.
- Dùng route template thay raw URL/path/query string.
- Không dùng user ID, session ID, request ID, trace ID hoặc order ID làm metric dimensions.
- Đánh giá Resource attributes như service instance, region và environment trong ngân sách.
- Tính riêng tác động bucket của histogram theo backend representation.
- Dùng exemplars thay Trace ID labels khi cần liên kết metrics với traces.
- Giới hạn attributes tại Java SDK View hoặc Micrometer MeterFilter.
- Dùng Collector transform/filter như lớp bảo vệ bổ sung.
- Aggregate đúng semantics trước khi xóa dimension làm các stream trùng identity.
- Theo dõi active series, series churn, overflow, ingest bytes và query latency.
- Kiểm thử tenant growth, instance churn, histogram và giá trị động trước production.
- Quản lý cardinality metrics độc lập với trace sampling và log filtering.

Cardinality của metrics tăng theo số tổ hợp Resource và data point attributes thực sự xuất hiện, vì vậy chỉ một dimension không giới hạn cũng có thể làm số series tăng gần theo lượng request. Thiết kế dimensions có miền giá trị ổn định, chuẩn hóa route, giữ ID chi tiết trong traces/logs và dùng exemplars để liên kết dữ liệu giúp metrics vẫn hữu ích cho dashboard/SLO mà không tạo chi phí series ngoài kiểm soát. Kiểm soát từ Java SDK hoặc MeterRegistry, sau đó xác minh ở Collector và backend, giúp phát hiện sớm cả cardinality tăng cao lẫn lỗi do gộp series sai semantics.
