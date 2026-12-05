# Chọn MeterRegistry phù hợp với hệ thống giám sát

`MeterRegistry` là nơi Micrometer đăng ký và quản lý các phép đo như `Counter`, `Timer`, `Gauge` và `DistributionSummary`. Registry cũng quyết định cách những phép đo đó được biểu diễn để đưa tới hệ thống giám sát.

Trong ứng dụng Spring Boot Actuator, chọn registry cần bắt đầu từ đường tiếp nhận dữ liệu của hệ thống vận hành. Một backend có tên quen thuộc chưa đủ để xác định cấu hình: nó có thể nhận dữ liệu qua một collector, giao thức OTLP, StatsD hoặc một pipeline Prometheus. Registry phù hợp phải khớp với đường tiếp nhận thực sự được triển khai.

Bài học này hướng dẫn lựa chọn theo giao thức, mô hình pull/push, khả năng biểu diễn phân phối và đặc điểm vòng đời ứng dụng; sau đó kiểm chứng dữ liệu đi qua toàn bộ luồng quan sát.

## 1. Phân biệt bốn thành phần

```mermaid
flowchart LR
    A[Mã ứng dụng và instrumentation] --> B[MeterRegistry]
    B --> C[Endpoint scrape hoặc exporter]
    C --> D[Collector hoặc hệ thống tiếp nhận]
    D --> E[Backend lưu trữ và truy vấn]
```

Không phải mọi kiến trúc đều có collector trung gian. Với Prometheus pull, Prometheus chủ động đọc endpoint; với exporter push, ứng dụng hoặc thành phần trung gian chủ động gửi dữ liệu.

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Instrumentation | Xác định hoạt động và đại lượng cần đo | Ghi thời gian xử lý đơn hàng |
| MeterRegistry | Quản lý meter và ánh xạ sang mô hình export | Registry Prometheus hoặc OTLP |
| Collector/agent | Nhận, xử lý, định tuyến dữ liệu theo pipeline | Collector nhận OTLP trong mạng nội bộ |
| Backend | Lưu trữ, truy vấn, dashboard và cảnh báo tương ứng | Hệ thống time series của tổ chức |

Actuator cung cấp các endpoint quản trị và tích hợp tự cấu hình. Nó không biến mọi registry thành một kho lưu trữ lịch sử. Dữ liệu JSON từ `/actuator/metrics` hữu ích cho chẩn đoán, nhưng không thay thế giao thức export mà backend yêu cầu.

## 2. Những câu hỏi cần trả lời trước khi chọn

Trước khi thêm dependency, xác định:

1. **Điểm tiếp nhận là gì?** Một Prometheus scraper, collector OTLP, agent StatsD hay API riêng của nhà cung cấp?
2. **Ai chủ động kết nối?** Hệ thống giám sát được phép truy cập endpoint của ứng dụng, hay ứng dụng chỉ được phép kết nối ra ngoài?
3. **Ứng dụng sống bao lâu?** Dịch vụ chạy liên tục, worker chạy vài phút hay job rất ngắn?
4. **Cần loại dữ liệu nào?** Chỉ count/gauge, thời gian trung bình, tỷ lệ SLO hay percentile tổng hợp toàn cụm?
5. **Chu kỳ nào có ý nghĩa?** Scrape interval, chu kỳ publish và cửa sổ đánh giá cần phối hợp ra sao?
6. **Thông tin định danh được quản lý ở đâu?** Tên service, môi trường, instance, cluster do ứng dụng hay collector bổ sung?
7. **Chi phí nào cần kiểm soát?** Cardinality, bucket, bộ nhớ ứng dụng, network và lượng dữ liệu backend?

Kết quả nên là một mô tả cụ thể, chẳng hạn: “Ứng dụng chạy liên tục; Prometheus nội bộ truy cập management port; cần tỷ lệ HTTP 5xx và p95 tổng hợp theo service; scrape mỗi 15 giây”. Mô tả này đủ để quyết định kiến trúc hơn câu “chúng ta dùng Grafana”. Grafana có thể truy vấn nhiều loại nguồn dữ liệu và không tự xác định registry của ứng dụng.

## 3. So sánh các nhóm registry

| Nhóm lựa chọn | Mô hình phổ biến | Phù hợp khi | Điểm cần kiểm tra |
|---|---|---|---|
| Prometheus registry | Pull qua endpoint exposition | Có Prometheus hoặc scraper tương thích tiếp cận ứng dụng | Discovery, scrape path, quyền truy cập, histogram |
| OTLP registry | Push theo chu kỳ tới receiver OTLP | Có collector hoặc backend tiếp nhận OTLP metrics | Đúng giao thức/endpoint, temporality, histogram, resource attributes |
| Registry API theo backend | Push tới API dịch vụ tương ứng | Tổ chức đã chuẩn hóa API và tài khoản của backend đó | Credentials, chu kỳ publish, giới hạn API và khả năng biểu diễn meter |
| StatsD registry | Gửi dữ liệu tới agent/receiver tương thích | Hạ tầng đã có đường StatsD và muốn agent xử lý tiếp | Flavor giao thức, transport, labels và mất dữ liệu |
| Simple registry | Giữ số đo trong tiến trình | Học, kiểm thử hoặc kiểm tra meter cục bộ | Không tự gửi dữ liệu tới backend |
| Composite registry | Phân phối phép đo tới nhiều registry con | Chuyển đổi backend hoặc xuất có chủ đích tới nhiều nơi | Chi phí, dữ liệu trùng, khác biệt ngữ nghĩa giữa các đích |

Các dòng trong bảng là định hướng, không phải cam kết mọi registry hỗ trợ cùng một tập tính năng. Cần đối chiếu với dependency và cấu hình của phiên bản Spring Boot/Micrometer trong dự án.

## 4. Chọn Prometheus registry cho luồng pull

Prometheus registry phù hợp khi hệ thống thu thập có thể khám phá và truy cập các instance của ứng dụng.

Luồng điển hình:

```text
Ứng dụng ghi meter
  → registry tạo dữ liệu exposition
  → Actuator công bố /actuator/prometheus
  → Prometheus chủ động scrape
  → dữ liệu được lưu và truy vấn
```

Ví dụ dependency Gradle, để bộ dependency của Spring Boot quản lý phiên bản:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Ví dụ cấu hình theo cấu trúc thuộc tính Spring Boot 3.x:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  prometheus:
    metrics:
      export:
        enabled: true
```

Cần dùng namespace cấu hình phù hợp với phiên bản dự án; không trộn thuộc tính của các thế hệ Spring Boot khác nhau rồi kỳ vọng chúng tương đương.

Cấu hình scrape local minh họa:

```yaml
scrape_configs:
  - job_name: checkout-service
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets: ['localhost:8080']
```

`localhost` phải được hiểu từ tiến trình Prometheus. Nếu Prometheus chạy trong container, đây là loopback của container đó, không mặc nhiên là máy hoặc container chạy Spring Boot.

Prometheus registry không đồng nghĩa ứng dụng đang gửi trực tiếp giao thức remote write. Exposition để scrape và remote write là các giao thức khác nhau. Nếu tổ chức dùng Prometheus hoặc một agent để scrape rồi remote write tới backend, việc remote write thuộc pipeline đó.

Ưu điểm của mô hình này là dễ kiểm tra output tại ứng dụng và trạng thái scrape tại Prometheus. Điểm cần giải quyết là discovery, kết nối vào ứng dụng và vòng đời target. Một job kết thúc trước lần scrape đầu tiên có thể không để lại dữ liệu được thu thập.

Exposure chỉ làm endpoint được công bố qua web. Authentication, management port, TLS và giới hạn mạng cần phù hợp với hệ thống thu thập. Chỉ mở endpoint cần dùng theo đường truy cập quản trị đã thiết kế.

## 5. Chọn OTLP registry khi có receiver phù hợp

OTLP registry phù hợp khi ứng dụng gửi metrics tới một collector hoặc backend có receiver OTLP tương thích. Collector có thể trở thành nơi quản lý routing, bổ sung metadata và chuyển tiếp tới các backend.

Ví dụ dependency:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-otlp'
```

Ví dụ cấu hình theo cấu trúc thuộc tính Spring Boot 3.x, với receiver OTLP HTTP metrics được môi trường cung cấp:

```yaml
management:
  otlp:
    metrics:
      export:
        enabled: true
        url: http://otel-collector:4318/v1/metrics
        step: 30s
```

`otel-collector` là hostname giả định; receiver phải tồn tại, có đường `/v1/metrics` và hỗ trợ định dạng mà exporter gửi. Không thay bằng một cổng chỉ nhận OTLP gRPC rồi cho rằng mọi dạng OTLP đều tương đương.

Ở mô hình này, không cần công bố endpoint Prometheus chỉ để OTLP exporter gửi dữ liệu. Nếu vẫn công bố Prometheus, cần có mục đích sử dụng riêng rõ ràng.

Trước khi chọn, xác nhận với pipeline tiếp nhận:

- Loại và đơn vị metric được hỗ trợ.
- Cumulative hay delta temporality ở các giai đoạn pipeline.
- Cách histogram và các ranh giới được biểu diễn.
- Cách xác định service, instance và resource attributes.
- Authentication, TLS, timeout, giới hạn batch và hành vi khi gửi lỗi.

Không giả định tags của Micrometer tự trở thành mọi resource attribute mà backend yêu cầu. Thống nhất cách ánh xạ danh tính giữa ứng dụng, exporter và collector.

Cấu hình OTLP metrics cũng không tự cấu hình tracing hoặc logging. Nếu ứng dụng có OpenTelemetry agent hoặc một đường export metrics khác, kiểm tra có đang thu thập cùng phép đo hai lần hay không. Hai đường cùng gửi một tín hiệu tới một backend có thể gây dữ liệu trùng hoặc những series khó phân biệt.

## 6. Khi nào dùng registry dành riêng cho backend hoặc StatsD?

Registry dành riêng cho backend có thể phù hợp khi tổ chức đã có tài khoản, API ingestion và quy ước vận hành tương ứng. Lợi ích là dùng đường tích hợp trực tiếp; đổi lại, ứng dụng cần quản lý cấu hình endpoint, credentials và các giới hạn của API đó.

Các câu hỏi cần làm rõ:

- Exporter gửi định kỳ hay theo sự kiện?
- Metric được gửi là tích lũy hay giá trị theo một khoảng?
- Backend có hỗ trợ tags và histogram như ứng dụng mong muốn không?
- Khi publish lỗi, dữ liệu được thử lại, giữ tạm hay bỏ qua theo cơ chế nào?
- Credentials có thể xoay vòng và cấu hình theo môi trường ra sao?

Với StatsD, phải chọn flavor và receiver tương thích. Một số biến thể mở rộng khả năng tags hoặc cách xử lý distribution; không coi mọi server mang tên StatsD là có cùng ngữ nghĩa.

Transport cũng quan trọng. Một đường UDP có thể phù hợp cho telemetry chi phí thấp nhưng không có đảm bảo giao nhận như một hàng đợi bền vững. Đưa agent gần ứng dụng có thể giảm quãng đường mạng, nhưng không biến dữ liệu giám sát thành một sổ ghi sự kiện tuyệt đối chính xác.

Nên chọn các registry này khi đường tiếp nhận đó đã là một phần có chủ đích của kiến trúc, thay vì thêm nhiều exporter chỉ vì dependency dễ cài.

## 7. Khả năng biểu diễn phân phối là tiêu chí quan trọng

Counter và gauge tương đối dễ hình dung; histogram và percentile thường quyết định liệu registry có đáp ứng được dashboard/SLO hay không.

Giả sử cần p95 cho toàn bộ request của mười instance. Điều này yêu cầu dữ liệu phân phối có thể tổng hợp theo cách backend hiểu được. Không thể lấy trung bình mười giá trị p95 rồi coi đó là p95 toàn dịch vụ.

Với Prometheus classic histogram, ứng dụng có thể xuất các bucket, count và sum. Backend tính percentile từ các bucket đã tổng hợp. Với đường OTLP hoặc backend riêng, khả năng biểu diễn và tổng hợp histogram cần được kiểm tra theo pipeline tương ứng.

Một timer không tự có đầy đủ histogram chỉ vì registry đã được chọn. Chính sách phân phối vẫn cần được đặt cho meter thích hợp, ví dụ:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        checkout.processing: true
      minimum-expected-value:
        checkout.processing: 5ms
      maximum-expected-value:
        checkout.processing: 5s
      slo:
        checkout.processing: 200ms,1s,5s
```

Các key dùng tên Micrometer `checkout.processing`, không dùng tên đã chuyển đổi cho backend. Cấu hình này còn phải được registry/backend hỗ trợ theo ý nghĩa mong muốn.

Đặt các câu hỏi kiểm chứng:

1. Có thể tính tỷ lệ không quá `200 ms` từ dữ liệu đã nhận không?
2. Có thể tổng hợp cùng một histogram giữa các instance không?
3. Đơn vị của thời lượng là gì sau khi export?
4. Quan sát vượt cận trên hữu hạn được biểu diễn ra sao?
5. Số bucket và series tạo ra có nằm trong ngân sách không?

Nếu câu trả lời chưa rõ, thêm một dependency chưa phải là hoàn thành tích hợp.

## 8. SimpleMeterRegistry dùng cho quan sát cục bộ

`SimpleMeterRegistry` giữ dữ liệu trong tiến trình và hữu ích khi học hoặc kiểm tra instrumentation:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class LocalMetricsExample {
    public static void main(String[] args) {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter counter = registry.counter("orders.created", "channel", "web");
            counter.increment(3);

            System.out.println(counter.count());
        }
    }
}
```

Ví dụ in giá trị `3.0`, nhưng không có backend nào tự nhận được số đó. Việc `/actuator/metrics` nhìn thấy meter cũng không tự chứng minh một exporter đang gửi ra ngoài.

Simple registry phù hợp để kiểm tra tên, tags và hành vi ghi meter. Nó không đủ để xác nhận tên export, giao thức, histogram hoặc temporality của registry production. Những nội dung đó cần được kiểm chứng qua đúng registry và receiver được chọn.

Trong ứng dụng Spring Boot, ưu tiên sử dụng `MeterRegistry` được inject từ cấu hình ứng dụng. Không tạo một simple registry riêng trong mã nghiệp vụ rồi kỳ vọng các số đo ở đó tự xuất hiện trong registry Prometheus hoặc OTLP.

## 9. CompositeMeterRegistry khi cần nhiều đích xuất

Một composite registry cho phép mã instrumentation ghi một lần và chuyển phép đo tới nhiều registry con. Trường hợp hợp lý gồm:

- Chạy song song backend cũ và mới trong một giai đoạn chuyển đổi.
- Gửi tới hai hệ thống với vai trò đã được xác định rõ.
- So sánh pipeline mới bằng một phạm vi thử nghiệm hữu hạn.

Spring Boot có cơ chế phối hợp các registry được tự cấu hình; khi nhiều registry cùng có mặt, cần hiểu registry nào được inject và các registry con nào thực sự hoạt động.

Composite không chuyển đổi mọi backend thành một mô hình thống kê giống nhau. Cùng một timer có thể được hai registry biểu diễn với tên, đơn vị và cấu trúc export khác nhau.

Các lưu ý quan trọng:

- Mỗi đích có thể tăng chi phí bộ nhớ, mạng và backend.
- Nếu hai đường cùng kết thúc ở một backend, kiểm tra dữ liệu có bị gửi trùng không.
- Chính sách histogram nên được đánh giá cho từng registry thay vì giả định mọi đích cần cùng độ chi tiết.
- Việc thêm registry con không phải cơ chế phát lại mọi sự kiện đã xảy ra trước đó; không dùng composite như một bộ đệm bền vững.
- Khi kết thúc chuyển đổi, gỡ cấu hình exporter không còn dùng thay vì để nó tiếp tục gửi lâu dài ngoài dự kiến.

Đừng thêm registry thứ hai chỉ để “dự phòng” mà chưa xác định ai vận hành và truy vấn dữ liệu ở đích thứ hai.

## 10. Vòng đời ứng dụng và chu kỳ thu thập

| Đặc điểm workload | Điều cần xem xét |
|---|---|
| Dịch vụ chạy liên tục | Discovery, scrape/publish interval, reset khi restart và cửa sổ truy vấn |
| Worker có tải theo đợt | Giữ được tín hiệu sau khi hết tải; phân biệt zero với không có dữ liệu |
| Job rất ngắn | Có thể kết thúc trước lần scrape/publish; cần đường thu thập phù hợp với lifecycle |
| Instance thay đổi liên tục | Cardinality của instance, churn, cách dọn target và dữ liệu cũ |

Push không tự giải quyết mọi vấn đề của job ngắn. Nếu exporter publish mỗi `30 s` nhưng tiến trình sống `2 s`, dữ liệu vẫn có thể chưa được gửi. Nếu ứng dụng kết thúc đột ngột, cơ chế shutdown cũng có thể không chạy.

Với job ngắn, đánh giá một pipeline phù hợp như agent/collector, cơ chế publish hoàn tất được hỗ trợ hoặc một thành phần nhận kết quả job có vòng đời dài hơn. Nếu cân nhắc gateway lưu dữ liệu cho mô hình pull, phải thiết kế danh tính job và cách xử lý dữ liệu cũ để tránh cảnh báo từ kết quả đã hết hiệu lực.

Scrape interval, publish step và cửa sổ dashboard là các khái niệm khác nhau. Không giả định thay `step` của một exporter sẽ làm Prometheus scrape nhanh hơn, hoặc refresh dashboard nhanh hơn sẽ tạo thêm samples.

## 11. Giữ mã instrumentation ít phụ thuộc backend

Ví dụ mã nghiệp vụ sử dụng abstraction của Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer processing;

    public CheckoutMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("checkout.processing")
                .description("Time spent processing checkout")
                .tag("operation", "place_order")
                .register(registry);
    }

    public void observe(Runnable action) {
        processing.record(action);
    }
}
```

Mã này không import lớp registry cụ thể. Chính sách backend, endpoint và credentials thuộc cấu hình tích hợp.

Tính độc lập ở mã nguồn không có nghĩa chuyển backend sẽ giữ nguyên tất cả dashboard. Khi chuyển registry, vẫn cần đối chiếu:

- Tên metric và quy ước đơn vị.
- Tags/attributes và danh tính instance.
- Cách count, sum, max và histogram được biểu diễn.
- Chu kỳ, temporality và cửa sổ tổng hợp.
- Truy vấn, recording rules, dashboard và alert đang phụ thuộc dữ liệu cũ.

Không sử dụng một registry tĩnh hoặc tạo mới tùy ý trong nhiều lớp nếu ứng dụng đã có registry được quản lý. Điều đó dễ làm meter ghi vào một nơi khác với đường export đang kiểm tra.

## 12. Kiểm soát cardinality trước khi tăng số đích export

Registry không thể tự làm chi phí của một thiết kế tags không giới hạn trở nên nhỏ. Một meter có tags `user_id`, `order_id` hoặc URL động có thể tạo rất nhiều series dù chỉ gửi tới một backend.

Nếu histogram có `B` bucket đã tính `+Inf`, phần dữ liệu chính của classic histogram thường vào khoảng:

```text
(B + 2) × số tổ hợp tags thực tế × số instance
```

Hai thành phần bổ sung là count và sum; các series phụ có thể làm tổng tăng thêm. Nếu số tổ hợp đã bao gồm mọi instance, không nhân instance thêm lần nữa.

Khi xuất tới hai đích, chi phí backend và mạng cần tính riêng cho từng đích; không giả định composite chỉ tăng một lượng hằng số rất nhỏ.

Dùng các tags ổn định như service, môi trường, loại thao tác hoặc route chuẩn hóa. Thông tin chi tiết của từng request nên được đưa vào trace hoặc log theo chính sách dữ liệu phù hợp, thay vì làm nhãn metrics không giới hạn.

## 13. Quy trình kiểm chứng registry đã chọn

### 13.1. Xác nhận cấu hình và registry đang nhận meter

Kiểm tra dependency dự kiến, cấu hình exporter có được bật trong đúng môi trường không và mã đang dùng registry được quản lý. Cùng một ứng dụng có thể khởi động thành công nhưng chỉ ghi số đo trong bộ nhớ nếu chưa có đường export đúng.

### 13.2. Tạo một tín hiệu dễ đối chiếu

Chọn một counter hoặc timer có tags hữu hạn. Ghi một lượng hoạt động đại diện trong môi trường thử nghiệm, bao gồm cả quan sát chậm hoặc vượt SLO nếu cần kiểm tra phân phối.

Không dùng request ID ngẫu nhiên để “đánh dấu” metric thử; có thể chọn một tên metric thử nghiệm và tag nhỏ được quản lý.

### 13.3. Kiểm tra ở ranh giới ứng dụng

- Với Prometheus: đọc exposition qua endpoint quản trị được phép.
- Với OTLP/API push: xem trạng thái exporter, lỗi gửi và phía receiver tương ứng.
- Với StatsD: kiểm tra agent/receiver đang nhận đúng transport và flavor.

Một log “đã khởi tạo exporter” không chứng minh backend đã lưu được dữ liệu.

### 13.4. Kiểm tra ở backend

Tìm metric bằng tên đã export, chọn đúng service/instance và khoảng thời gian. Đối chiếu đơn vị, tags, count và phân phối. Nếu counter được scrape hoặc publish theo chu kỳ, cho phép đủ thời gian để có mẫu trước khi tính rate.

### 13.5. Thử vòng đời và tình huống mất đường truyền

Trong môi trường thử nghiệm, quan sát restart, scale và mất kết nối có kiểm soát. Xác định dữ liệu nào có thể mất, thiếu tín hiệu được phát hiện bằng gì và khôi phục có làm đếm trùng hay không.

Registry và exporter thông thường không phải một hàng đợi bền vững đảm bảo phát lại mọi phép đo. Nếu kiến trúc cần buffer/retry bền hơn, đó là một yêu cầu cần được giải quyết và kiểm chứng trong pipeline thu thập.

## 14. Tình huống lựa chọn

### Tình huống A: Dịch vụ HTTP trên một cụm đã có Prometheus

Prometheus có discovery và truy cập management endpoint. Đội vận hành cần RPS, tỷ lệ lỗi và p95 tổng hợp. Chọn Prometheus registry, bật histogram có chủ đích, kiểm tra scrape và truy vấn theo cùng phạm vi labels.

Không thêm OTLP chỉ vì tracing đã dùng OTLP nếu chưa có nhu cầu xuất metrics theo đường đó.

### Tình huống B: Chính sách mạng chỉ cho ứng dụng gửi ra collector

Đội nền tảng cung cấp receiver OTLP HTTP metrics và chịu trách nhiệm chuyển tiếp tới backend. OTLP registry là lựa chọn phù hợp để đánh giá, với điều kiện xác nhận endpoint, credentials, temporality, histogram và định danh service.

Không mở một endpoint scrape công khai để vượt qua thiết kế mạng đã thống nhất.

### Tình huống C: Chuyển backend nhưng cần so sánh số liệu

Chạy hai registry trong một khoảng chuyển đổi có giới hạn. Dùng cùng instrumentation, đối chiếu đơn vị và cửa sổ thay vì yêu cầu mọi điểm dữ liệu phải giống tuyệt đối giữa hai mô hình export. Gỡ exporter cũ sau khi hoàn thành kiểm chứng và chuyển truy vấn.

### Tình huống D: Job kết thúc trong vài giây

Đừng quyết định chỉ từ việc backend có Prometheus. Đánh giá khả năng scraper nhìn thấy job hoặc khả năng exporter gửi trước khi kết thúc. Chọn pipeline phù hợp với lifecycle và có cách biểu diễn kết quả job không gây stale data.

## 15. Bài thực hành

Chọn một ứng dụng Spring Boot với counter và timer nghiệp vụ:

1. Viết mô tả đường tiếp nhận mà môi trường thực sự cung cấp.
2. Chọn một registry, ghi rõ lý do theo mô hình kết nối và lifecycle.
3. Khai báo dependency và cấu hình bằng namespace phù hợp với phiên bản dự án.
4. Tạo tags hữu hạn và giữ mã nghiệp vụ sử dụng `MeterRegistry` được inject.
5. Ghi số đo, xác nhận tại ứng dụng/receiver rồi tìm lại trong backend.
6. Kiểm tra count, sum, đơn vị và một ranh giới SLO của timer.
7. Khởi động lại ứng dụng thử nghiệm, quan sát reset và trạng thái thiếu dữ liệu.
8. Ước lượng series và lượng gửi trước khi cân nhắc registry thứ hai.

Bản ghi kết quả nên nêu registry, giao thức, endpoint nhận, interval/step, chính sách histogram, tags và cách phát hiện exporter không hoạt động. Không ghi credentials vào báo cáo hoặc nhãn metric.

## 16. Tiêu chí hoàn thành

Một lựa chọn MeterRegistry đạt yêu cầu khi:

- Khớp với giao thức và receiver thực tế của hệ thống giám sát.
- Phù hợp với chiều kết nối mạng và vòng đời ứng dụng.
- Đáp ứng nhu cầu count, gauge, SLO và percentile theo cách backend hỗ trợ.
- Có quy ước tên, đơn vị và danh tính service/instance rõ ràng.
- Chi phí cardinality, bucket và số đích export nằm trong phạm vi đã đánh giá.
- Số đo được xác nhận ở backend, không chỉ xuất hiện trong bộ nhớ ứng dụng.
- Có cách phát hiện thiếu dữ liệu, lỗi export và các tác động khi restart.

Registry là cầu nối giữa phép đo trong mã và mô hình dữ liệu của hệ thống giám sát. Chọn theo đường tiếp nhận và câu hỏi vận hành sẽ giúp integration có thể kiểm chứng, thay vì chỉ có một dependency xuất metrics được cài đặt.