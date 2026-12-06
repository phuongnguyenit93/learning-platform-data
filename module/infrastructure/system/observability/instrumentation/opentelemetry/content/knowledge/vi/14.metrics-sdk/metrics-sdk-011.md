# Số tổ hợp thuộc tính (cardinality) và giới hạn chuỗi số đo

Metrics giúp nhóm vận hành theo dõi xu hướng như số request, tỷ lệ lỗi, độ trễ và số tác vụ đang chờ. Nhưng một metric có thể tạo ra rất nhiều chuỗi số đo nếu mỗi phép đo mang các thuộc tính có quá nhiều giá trị khác nhau. Khi số tổ hợp thuộc tính tăng nhanh, bộ nhớ, dung lượng lưu trữ, chi phí truy vấn và chi phí export cũng tăng theo. Hiện tượng này thường được gọi là **high cardinality**.

Trong OpenTelemetry Java SDK, cardinality limit giới hạn số tập thuộc tính khác nhau được tổng hợp cho một metric stream. Khi vượt giới hạn, SDK dùng một tập thuộc tính overflow để gộp các phép đo vượt ngưỡng. Cơ chế này bảo vệ tài nguyên nhưng làm mất khả năng phân tích riêng theo những giá trị thuộc tính đã bị gộp. Vì vậy, thiết kế attributes và cấu hình giới hạn cần được thực hiện ngay từ lúc thiết kế metric.

## Cardinality là gì?

Mỗi lần ghi metric, ứng dụng có thể đính kèm một tập thuộc tính (attribute set). Các phép đo có cùng metric stream và cùng tập thuộc tính được tổng hợp vào cùng một data point trong chu kỳ thu thập. Mỗi tập thuộc tính khác nhau có thể tạo một chuỗi số đo riêng trong backend.

Ví dụ một counter `http.server.request.count` có hai thuộc tính:

```text
http.request.method = GET | POST
http.response.status_code = 200 | 400 | 500
```

Nếu chỉ xét hai thuộc tính này, có tối đa (2 \times 3 = 6) tổ hợp. Nếu thêm `http.route` với 40 route khác nhau, số tổ hợp tối đa tăng thành (2 \times 3 \times 40 = 240). Nếu thêm `user.id` với hàng trăm nghìn giá trị, số tổ hợp có thể tăng rất nhanh.

Cardinality không chỉ là số giá trị của một thuộc tính. Nó là số tổ hợp thuộc tính khác nhau xuất hiện trong một metric stream. Một metric có ba thuộc tính, mỗi thuộc tính chỉ có vài giá trị, vẫn có thể tạo nhiều tổ hợp khi các chiều được kết hợp với nhau.

## Chuỗi số đo và các chiều dữ liệu

Trong hệ thống metrics, một chuỗi số đo thường được nhận diện bởi tên metric cùng các chiều/labels của data point; backend có thể bổ sung Resource attributes và thông tin nguồn phát vào nhãn hoặc metadata riêng. Với OpenTelemetry, cần phân biệt:

- **Metric instrument:** định nghĩa phép đo, ví dụ counter `orders.created` hoặc histogram `http.server.request.duration`.
- **Data point attributes:** các chiều thay đổi theo lần ghi nhận, ví dụ `order.channel` hoặc `http.response.status_code`.
- **Resource attributes:** nhận diện thực thể phát telemetry, ví dụ `service.name`, `service.version` và `deployment.environment.name`.
- **Instrumentation scope:** nhận diện thư viện hoặc thành phần tạo metric.
- **Metric stream:** dữ liệu metric sau khi SDK áp dụng View, aggregation và Resource/scope tương ứng.

SDK cardinality limit áp dụng cho số tập thuộc tính được tổng hợp trong metric stream. Backend có thể áp dụng thêm giới hạn ingest hoặc giới hạn số chuỗi theo tenant, metric, project hay toàn hệ thống. Vì vậy, đạt giới hạn trong SDK không bảo đảm tổng số series ở backend luôn nằm dưới giới hạn của backend.

## Vì sao thuộc tính không giới hạn gây high cardinality?

Các thuộc tính sau thường có số giá trị rất lớn và thay đổi liên tục:

| Thuộc tính rủi ro | Vì sao cardinality cao | Cách thiết kế phù hợp hơn |
| --- | --- | --- |
| `user.id` | Mỗi người dùng có thể tạo một giá trị riêng. | Phân nhóm theo loại tài khoản hoặc kênh nếu cần phân tích tổng hợp. |
| `order.id` | Mỗi đơn hàng gần như là một giá trị mới. | Dùng metric tổng hợp theo trạng thái hoặc loại đơn. |
| `request.id` / `trace_id` | Mỗi request/trace có định danh riêng. | Dùng traces để điều tra từng request; không dùng làm metric dimension. |
| `session.id` | Phiên người dùng thay đổi liên tục. | Dùng nhóm phiên hoặc loại hành vi đã chuẩn hóa. |
| URL path thô | `/orders/123`, `/orders/124` tạo giá trị khác nhau. | Dùng route template như `/orders/{orderId}` theo Semantic Conventions. |
| `exception.message` | Thông điệp có thể chứa ID, nội dung đầu vào hoặc stack-specific text. | Dùng loại exception hoặc nhóm lỗi hữu hạn. |
| SQL query nguyên văn | Query có thể chứa literal hoặc tham số khác nhau. | Dùng operation/statement summary đã chuẩn hóa, theo chính sách dữ liệu. |

Metric nên trả lời câu hỏi tổng hợp như “tỷ lệ request lỗi theo route là bao nhiêu?” hoặc “độ trễ theo phương thức HTTP thay đổi thế nào?”. Traces và logs phù hợp hơn khi cần truy tìm một request, đơn hàng hoặc lỗi cụ thể. Không chuyển toàn bộ định danh của traces/logs thành metric attributes.

## Ước lượng cardinality trước khi instrument

Trước khi thêm thuộc tính vào một instrument, hãy liệt kê các giá trị có thể có của từng chiều. Nếu các chiều độc lập, tích số lượng giá trị là ước lượng trên của số tổ hợp:

```text
method:       4 giá trị
route:       25 giá trị
status_code:  6 giá trị
region:       5 giá trị

Ước lượng tối đa = 4 x 25 x 6 x 5 = 3.000 tổ hợp
```

Đây là ước lượng bảo thủ; một số tổ hợp có thể không xảy ra trong thực tế. Tuy nhiên, nó giúp nhận ra một metric có thể vượt ngưỡng mặc định trước khi triển khai. Nếu thêm một chiều `customer.id` có hàng chục nghìn giá trị, cardinality có thể tăng lên hàng chục triệu tổ hợp.

Khi đánh giá, hãy tính cả:

- Tập giá trị tối đa và giá trị thực tế của từng thuộc tính.
- Những chiều được kết hợp thường xuyên trên cùng một instrument.
- Số service/instance/environment đang phát metric.
- Số metric instrument và số histogram/aggregation backend phải lưu.
- Số môi trường và thời gian lưu trữ.

Resource attributes như `service.instance.id` có thể làm tăng tổng số chuỗi khi backend tách dữ liệu theo từng replica. Đây có thể là chiều vận hành cần thiết, nhưng nên được dùng có chủ đích. Không đưa cùng một thông tin vào cả Resource và data point attributes nếu không có nhu cầu truy vấn rõ ràng.

## Cardinality limit trong OpenTelemetry SDK

OpenTelemetry Metrics SDK quy định cardinality limit cho metric stream. Giới hạn mặc định theo SDK specification là **2.000 tập thuộc tính cho mỗi metric stream**, trừ khi SDK hoặc cấu hình View đặt giá trị khác. Đây là giới hạn theo từng metric stream, không phải ngân sách 2.000 chuỗi cho toàn bộ ứng dụng hoặc toàn bộ backend. OpenTelemetry Java SDK cho phép cấu hình giới hạn thông qua View.

Khi số tập thuộc tính vượt giới hạn, SDK không tạo vô hạn data point riêng. Các phép đo vượt ngưỡng được gộp vào một tập thuộc tính overflow có thuộc tính đặc biệt:

```text
otel.metric.overflow = true
```

Tập overflow giữ phép tổng hợp của những phép đo vượt giới hạn, thay vì giữ riêng từng tổ hợp thuộc tính gốc. Điều này giúp giới hạn số data point nhưng làm mất khả năng phân tích theo các giá trị cụ thể đã bị gộp. Backend có thể hiển thị một chuỗi overflow thay cho nhiều chuỗi riêng.

Overflow không phải một lỗi export. Nó là cơ chế bảo vệ cardinality ở SDK. Nếu thường xuyên xuất hiện, cần xem lại attributes, instrument và giới hạn thay vì chỉ tăng limit để giữ tất cả chuỗi.

## Cấu hình giới hạn bằng View trong Java SDK

View cho phép cấu hình cách SDK tạo metric stream từ instrument. Có thể đặt cardinality limit cho một instrument cụ thể bằng `InstrumentSelector` và `View`:

```java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.View;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerView(
                InstrumentSelector.builder()
                        .setInstrumentName("http.server.request.duration")
                        .build(),
                View.builder()
                        .setCardinalityLimit(500)
                        .build())
        .build();
```

Ví dụ đặt giới hạn 500 tập thuộc tính cho metric được chọn. Tên instrument phải khớp với tên thực tế do ứng dụng hoặc instrumentation thư viện tạo. Trong hệ thống production, nên cấu hình View ở nơi khởi tạo `SdkMeterProvider`, trước khi ứng dụng phát metrics.

Có thể dùng selector rộng hơn nếu muốn áp dụng một quy tắc cho nhóm instrument. Tuy nhiên, giới hạn quá thấp có thể khiến các chiều hữu ích bị gộp vào overflow; giới hạn quá cao có thể làm mất tác dụng bảo vệ bộ nhớ và backend. Chọn giá trị dựa trên ước lượng thuộc tính, tải thực tế và giới hạn tiếp nhận của hệ thống.

## Giảm cardinality bằng cách thiết kế attributes

Giải pháp đầu tiên thường là thay đổi tập thuộc tính, không phải tăng giới hạn. Một số cách thực tế:

1. **Dùng giá trị có miền hữu hạn:** `order.channel=web|mobile|store` thay vì `customer.id`.
2. **Dùng route template:** `/orders/{orderId}` thay vì URL path chứa ID thật.
3. **Chuẩn hóa lỗi:** dùng `exception.type` hoặc `error.category` thay cho thông điệp lỗi tự do.
4. **Không đưa định danh request vào metric:** trace ID và request ID thuộc traces/logs.
5. **Giữ số chiều vừa đủ:** chỉ thêm thuộc tính nếu có câu hỏi vận hành cụ thể cần trả lời.
6. **Dùng View để giới hạn hoặc loại bỏ chiều không cần:** cấu hình stream theo nhu cầu truy vấn, đồng thời kiểm tra các phiên bản SDK hỗ trợ API tương ứng.
7. **Tách metric có mục tiêu khác nhau:** không cố nhồi mọi chiều phân tích vào một instrument.

Ví dụ, thay vì ghi metric theo `user.id`, có thể phân loại request theo `user.tier` với một số giá trị cố định như `free`, `standard`, `enterprise`. Chỉ làm điều này nếu phân nhóm có ý nghĩa và được phép dùng cho mục tiêu quan sát.

## Cardinality với các loại instrument

Cardinality có thể ảnh hưởng mọi loại instrument vì data point được phân biệt bằng attributes:

| Instrument | Ví dụ | Rủi ro cardinality |
| --- | --- | --- |
| Counter | `orders.created` | Mỗi `order.id` tạo một tổ hợp mới. |
| Histogram | `http.server.request.duration` | Kết hợp route, method, status, tenant có thể tạo nhiều stream/series. |
| UpDownCounter | `worker.active_tasks` | Gắn task ID hoặc worker request ID làm chiều sẽ tạo nhiều tổ hợp. |
| ObservableGauge | `queue.depth` | Gắn queue name tùy ý hoặc tenant không giới hạn làm cardinality tăng. |
| ObservableCounter | `cache.evictions` | Nhãn cache key hoặc item key có thể tạo quá nhiều chuỗi. |

Histogram có thể được backend biểu diễn thành nhiều chuỗi nội bộ như bucket, sum và count. Vì vậy, chi phí thực tế của một histogram có thể cao hơn một counter có cùng số tổ hợp attributes, tùy định dạng export và backend. Cardinality limit của SDK kiểm soát số tập thuộc tính được tổng hợp cho metric stream, không phải một cam kết về tổng số series cuối cùng mà backend sẽ lưu.

## Theo dõi overflow và giới hạn backend

Khi `otel.metric.overflow=true` xuất hiện trong data point, đó là dấu hiệu SDK đã gộp phép đo do chạm cardinality limit. Cần tìm instrument nào tạo overflow và xác định thuộc tính nào có miền giá trị quá rộng.

Quy trình điều tra:

1. Tìm metric stream có data point overflow.
2. Xem instrument name, loại instrument, Resource và instrumentation scope.
3. Liệt kê attributes của metric và ước lượng số giá trị mỗi chiều.
4. Xác định thuộc tính có giá trị không giới hạn hoặc tổ hợp tạo ra cardinality lớn.
5. Chuẩn hóa/loại bỏ chiều không cần hoặc áp dụng View phù hợp.
6. Chạy lại với lưu lượng đại diện và kiểm tra số data point/series ở Collector và backend.

Nếu backend báo vượt giới hạn nhưng SDK không có overflow, nguyên nhân có thể nằm ở tổng số service instances, nhiều metric streams, Resource dimensions hoặc chính sách backend. Không giả định cardinality limit của SDK là giới hạn toàn cục cho toàn hệ thống.

## Kiểm thử cardinality trong Java/Spring Boot

Có thể kiểm tra trong môi trường test bằng một metric và tập giá trị có kiểm soát. Ví dụ tạo counter với thuộc tính `tenant` có nhiều giá trị hơn limit được cấu hình:

```java
LongCounter requests = meter.counterBuilder("app.requests")
        .build();

for (int i = 0; i < 1000; i++) {
    requests.add(1, Attributes.of(
            AttributeKey.stringKey("tenant"), "tenant-" + i));
}
```

Nếu View đặt cardinality limit thấp hơn số tổ hợp phát sinh, SDK sẽ giữ tối đa số tập thuộc tính trong giới hạn và gộp phép đo vượt ngưỡng vào overflow aggregation. Bài kiểm thử nên xác nhận tổng phép đo vẫn được bảo toàn theo aggregation, đồng thời các giá trị thuộc tính riêng lẻ vượt ngưỡng không còn được phân tách.

Khi kiểm tra, dùng reader/exporter dành cho test hoặc Collector debug exporter. Không tạo hàng triệu chuỗi số đo trong production để thử giới hạn. Hãy theo dõi bộ nhớ, thời gian collection và số data point thực tế.

## Checklist thiết kế metric có cardinality an toàn

- Xác định câu hỏi vận hành mà metric cần trả lời.
- Ước lượng số giá trị và tổ hợp của từng attribute set.
- Không dùng user ID, order ID, request ID, trace ID hoặc session ID làm metric dimensions.
- Dùng route template và nhóm lỗi chuẩn hóa thay cho chuỗi tự do.
- Phân biệt Resource attributes với data point attributes.
- Đặt cardinality limit bằng View ở SDK khi cần bảo vệ metric stream.
- Theo dõi `otel.metric.overflow=true` và điều tra instrument gây overflow.
- Kiểm tra thêm giới hạn ingest/series của Collector và backend.
- Đánh giá tác động của histogram, số instance và thời gian lưu trữ.
- Kiểm thử bằng dữ liệu đại diện trước khi triển khai rộng.

Cardinality là một quyết định thiết kế dữ liệu, không chỉ là một tham số cấu hình. Với ứng dụng Java/Spring Boot, hãy ưu tiên attributes có miền giá trị hữu hạn, dùng traces/logs cho định danh từng request và đặt cardinality limit phù hợp bằng View. Cơ chế overflow giúp SDK giữ giới hạn tài nguyên khi số tổ hợp vượt ngưỡng, nhưng dữ liệu đã gộp không thể phân tích lại theo từng giá trị ban đầu. Thiết kế tốt ngay từ đầu giúp metrics hữu ích, ổn định và có chi phí vận hành dự đoán được.
