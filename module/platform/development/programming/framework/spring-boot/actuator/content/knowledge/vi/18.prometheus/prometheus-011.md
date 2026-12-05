# Nhận diện counter reset, nhãn không ổn định và dữ liệu gián đoạn

Một đường metrics đột ngột giảm, mất đoạn hoặc xuất hiện thêm nhiều chuỗi chưa chắc phản ánh thay đổi của nghiệp vụ. Nguyên nhân có thể là tiến trình khởi động lại, nhãn thay đổi, scrape thất bại, target bị loại khỏi discovery hoặc cấu hình truy vấn đang che giấu dữ liệu thiếu.

Trong chương **Prometheus** của Spring Boot Actuator, bài học này xây dựng cách phân biệt các tình huống đó. Mục tiêu là đọc đúng dữ liệu Micrometer, chọn PromQL phù hợp và biết giới hạn của những gì có thể suy ra từ các mẫu đã thu thập.

## 1. Ba câu hỏi cần tách riêng

Khi thấy đồ thị bất thường, bắt đầu bằng ba câu hỏi:

1. **Giá trị của cùng một series có thay đổi bất thường không?**
2. **Danh tính series có còn giống trước không?**
3. **Prometheus có tiếp tục nhận mẫu hay không?**

Ba nhóm sự cố tương ứng:

| Nhóm | Ví dụ | Điều cần kiểm tra trước |
|---|---|---|
| Counter reset | Giá trị 120 trở về 5 | Loại meter, restart, số lần giảm trong cùng series |
| Nhãn không ổn định | Mỗi request tạo một giá trị requestId mới | Toàn bộ tập label và số series |
| Dữ liệu gián đoạn | Không có mẫu trong vài phút | Target, scrape, discovery và pipeline lưu trữ |

Một lần triển khai có thể tạo cả ba: pod cũ dừng, pod mới có nhãn khác, khoảng chuyển tiếp không scrape được. Không ép mọi dấu hiệu thành một nguyên nhân duy nhất.

## 2. Counter là tổng lũy kế của một vòng đời đo

Counter dùng để đếm sự kiện và thường chỉ tăng trong một vòng đời tiến trình. Với Micrometer, counter nhận các lượng tăng dương. Tổng tuyệt đối phụ thuộc cả tốc độ xảy ra sự kiện và thời gian ứng dụng đã chạy, nên tốc độ tăng thường có giá trị vận hành hơn tổng từ lúc khởi động. Xem [Micrometer: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html).

Ví dụ counter nghiệp vụ:

```text
orders_processed_total{job="orders-service",instance="orders-1:8081",outcome="accepted"} 120
```

Các dữ liệu thường có tính counter trong ngữ cảnh này:

- Counter nghiệp vụ có hậu tố total.
- Count của Timer, như http_server_requests_seconds_count.
- Bucket lũy kế của classic histogram.
- Sum của timer ghi thời lượng không âm.

Không áp dụng cùng quy tắc cho gauge như bộ nhớ đang dùng, số tác vụ đang chạy hoặc mức sử dụng pool. Gauge giảm không phải counter reset.

Timer vốn đã có count. Không tạo thêm một counter chỉ để đếm lại chính những sự kiện timer đã đếm, trừ khi metric mới đo một sự kiện nghiệp vụ có ý nghĩa khác.

## 3. Counter reset trông như thế nào?

Giả sử Prometheus thu được các mẫu của **cùng một tên metric và cùng bộ nhãn**:

| Thời điểm | Counter |
|---|---:|
| 10:00:00 | 110 |
| 10:00:15 | 120 |
| 10:00:30 | 5 |
| 10:00:45 | 20 |

Chênh lệch hai đầu là:

```text
20 - 110 = -90
```

Số âm không có nghĩa hệ thống “xử lý âm 90 đơn hàng”. Có một lần giảm giữa 120 và 5. Một giả thuyết hợp lý là tiến trình đã khởi động lại và counter mới bắt đầu từ 0.

Các phần tăng suy ra từ mẫu là:

```text
(120 - 110) + 5 + (20 - 5) = 30
```

Đây chỉ là lượng tăng có thể suy từ những mẫu đã thấy. Nếu sau mẫu 120 có thêm mười sự kiện rồi tiến trình chết trước lần scrape tiếp theo, mười sự kiện đó không được khôi phục từ dữ liệu này.

Phép tính tay cũng chưa bao gồm ngoại suy ở biên cửa sổ của rate/increase. Không dùng số 30 ở trên như cam kết rằng mọi truy vấn increase với một range selector bất kỳ phải trả đúng 30.

### Dấu hiệu giảm chưa đủ chứng minh process restart

Những nguyên nhân khác có thể tạo hình dạng tương tự:

- Exporter đọc một nguồn số đếm đã bị reset.
- Counter được triển khai sai và thực chất có thể giảm.
- Cùng target luân phiên trả metrics của các tiến trình khác nhau qua load balancer.
- Tái tạo registry hoặc meter theo vòng đời không đúng.
- Cấu hình nhãn làm hai nguồn độc lập bị gộp thành một danh tính.

Vì vậy cần đối chiếu lịch triển khai, log khởi động, trạng thái container và metric tiến trình nếu có.

## 4. Dùng rate, increase và resets đúng mục đích

### 4.1. Tốc độ tăng

```promql
rate(orders_processed_total{job="orders-service"}[5m])
```

rate ước lượng tốc độ tăng trung bình mỗi giây trên cửa sổ và xử lý những lần giảm được nhận diện như reset. Nó không yêu cầu counter phải bắt đầu từ 0 trong cửa sổ đang xem.

Để cộng tốc độ của các replica:

```promql
sum by (job, outcome) (
  rate(orders_processed_total{job="orders-service"}[5m])
)
```

**Tính rate trên từng series rồi mới sum.** Nếu cộng counter trước, việc một instance reset có thể bị lượng tăng của instance khác che khuất.

### 4.2. Lượng tăng trong một cửa sổ

```promql
sum by (outcome) (
  increase(orders_processed_total{job="orders-service"}[1h])
)
```

increase hữu ích khi câu hỏi là “khoảng một giờ có bao nhiêu sự kiện được quan sát qua telemetry?”. Kết quả có thể là số thập phân vì thuật toán ngoại suy ở biên cửa sổ; nó không phải sổ đếm nghiệp vụ chính xác từng giao dịch.

### 4.3. Số lần giảm được nhận diện

```promql
resets(orders_processed_total{job="orders-service"}[1h])
```

Đối với float counter, resets đếm những lần giảm giữa các mẫu liên tiếp trong từng series. Nó không đếm trực tiếp mọi lần restart của một dịch vụ. Quy tắc của native histogram còn có những trường hợp reset liên quan tới cấu trúc histogram.

Các hàm này được mô tả trong [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/). Truy vấn ít hơn hai mẫu không đủ để tính một tốc độ có ý nghĩa; resets bằng 0 cũng không chứng minh tiến trình chưa từng restart.

### Các cách không nên dùng

- Lấy counter hiện tại trừ counter ở một thời điểm trước rồi bỏ qua reset.
- Dùng delta hoặc deriv như cách mặc định để tính tốc độ counter.
- Dùng rate cho gauge rồi diễn giải mọi lần gauge giảm là reset.
- Dùng sum(counter) như tổng nghiệp vụ tích lũy vĩnh viễn của toàn hệ thống.
- Dùng abs để “sửa” chênh lệch âm; phép đổi dấu không khôi phục ý nghĩa dữ liệu.

## 5. Tín hiệu bổ sung về vòng đời tiến trình

Nếu ứng dụng xuất process_start_time_seconds, có thể xem thời điểm khởi động:

```promql
process_start_time_seconds{job="orders-service"}
```

Hoặc xem số lần giá trị start time thay đổi trong một series:

```promql
changes(process_start_time_seconds{job="orders-service"}[1h])
```

Đây là gauge chứa thời điểm bắt đầu, nên dùng changes để xem thay đổi, không dùng resets như với counter.

Giới hạn:

- Tên metric có thể khác hoặc bị tắt tùy binder và runtime.
- Nếu pod mới có bộ nhãn mới, nó tạo series mới; changes trên mỗi series không nối hai pod với nhau.
- Nhiều restart giữa các scrape có thể không quan sát được.
- Metric uptime của ứng dụng không phải nguồn thay thế tuyệt đối cho sự kiện restart của orchestrator.

Kết hợp metrics với log, lịch triển khai và trạng thái nền tảng. Spring Boot Actuator cung cấp các nhóm metrics tự cấu hình, nhưng cần kiểm tra meter thực tế trong ứng dụng. Xem [Spring Boot: Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

## 6. Danh tính series nằm ở toàn bộ tập nhãn

Prometheus nhận diện một time series bằng tên metric và tập nhãn. Thay đổi một giá trị nhãn, thêm nhãn hoặc bỏ một nhãn có ý nghĩa đều có thể tạo danh tính khác. Xem [Prometheus data model](https://prometheus.io/docs/concepts/data_model/).

Hai dòng sau là hai series:

```text
orders_processed_total{instance="orders-1:8081",outcome="accepted",version="1.2"} 900
orders_processed_total{instance="orders-1:8081",outcome="accepted",version="1.3"} 10
```

Đây không phải một lần reset trong cùng series chỉ vì dashboard gắn chúng dưới cùng một tiêu đề.

### Khi restart kèm đổi nhãn

- Cùng instance và nhãn giữ nguyên: counter giảm có thể được thấy trong cùng series.
- Pod mới có instance hoặc pod khác: series cũ kết thúc và series mới xuất hiện.
- Thêm release version làm common tag: mọi meter có tag đó có thể tạo series mới sau phát hành.

resets có thể bằng 0 trên cả hai series trong tình huống thứ hai và thứ ba. Đó không phải lỗi của hàm; dữ liệu đầu vào có hai danh tính riêng.

### Không ép mọi instance thành một tên duy nhất

Nhãn cấp dịch vụ nên ổn định để tổng hợp. Nhãn cấp tiến trình phải đủ phân biệt các tiến trình độc lập.

Nếu đổi instance của tất cả replica thành orders-service, các nguồn có thể va chạm. Không đánh đổi danh tính đúng để đồ thị trông liên tục hơn. Dùng sum(rate(...)) để tạo góc nhìn toàn dịch vụ.

## 7. Nhận diện nhãn không ổn định và series churn

Series churn là hiện tượng nhiều series liên tục được tạo mới rồi ngừng xuất hiện. Một phần churn do vòng đời pod là bình thường, nhưng tag động trong từng sự kiện có thể làm số series tăng không kiểm soát.

Ví dụ cấu hình sai về ý nghĩa:

```java
registry.counter(
        "orders.processed",
        "requestId", requestId,
        "customerId", customerId
).increment();
```

Mỗi requestId hoặc customerId mới tạo thêm tổ hợp nhãn. Nhiều series có thể chỉ mang giá trị 1 và không có đủ mẫu để tính rate trước khi biến mất khỏi việc sử dụng.

Các nhãn có rủi ro tương tự:

- URL thô chứa ID hoặc tham số.
- Timestamp.
- Nội dung lỗi hoặc thông báo exception.
- Session ID.
- Giá trị ngẫu nhiên.
- Chuỗi phiên bản được thay theo từng request thay vì theo bản phát hành.

Không phải mọi tag thay đổi đều sai. outcome với tập accepted/rejected là hữu hạn và có ý nghĩa. URI mẫu /orders/{id} phù hợp hơn từng URL /orders/12345.

Xem [khuyến nghị đặt tên và nhãn Prometheus](https://prometheus.io/docs/practices/naming/).

### Các truy vấn khoanh vùng

Số series đang có của một metric:

```promql
count(orders_processed_total{job="orders-service"})
```

Số series đã có mẫu trong một giờ:

```promql
count(
  count_over_time(orders_processed_total{job="orders-service"}[1h])
)
```

Nếu số series thấy trong giờ cao hơn nhiều số hiện hành, đó là tín hiệu cần đối chiếu churn và vòng triển khai; chưa đủ kết luận tag sai.

Đếm số giá trị uri hiện có:

```promql
count(
  count by (uri) (
    http_server_requests_seconds_count{job="orders-service"}
  )
)
```

Có thể xem scrape_series_added trên từng target để nhận diện các đợt thêm series. Đây là tín hiệu gần đúng về series mới trong scrape, không phải phép kiểm kê tuyệt đối mọi label của toàn bộ lịch sử.

## 8. Thiết kế metric ổn định từ ứng dụng

Ví dụ đăng ký một tập counter hữu hạn lúc khởi tạo:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter accepted;
    private final Counter rejected;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.processed")
                .tag("outcome", "accepted")
                .description("Number of processed orders")
                .register(registry);

        this.rejected = Counter.builder("orders.processed")
                .tag("outcome", "rejected")
                .description("Number of processed orders")
                .register(registry);
    }

    public void recordAccepted() {
        accepted.increment();
    }

    public void recordRejected() {
        rejected.increment();
    }
}
```

Cách này làm rõ:

- Metric đo sự kiện nghiệp vụ nào.
- Có hai kết quả hợp lệ.
- Không có danh tính cá nhân hoặc request ID trong tag.
- Các category hữu hạn đã được đăng ký trước khi có sự kiện đầu tiên.

Với registry hỗ trợ xuất counter đã đăng ký ở mức 0, khởi tạo trước giúp phân biệt “chưa có sự kiện” với “chưa từng tạo meter”. Vẫn phải kiểm tra dữ liệu xuất thực tế và các filter của ứng dụng.

Không lưu counter trong biến static hoặc cơ sở dữ liệu chỉ để che giấu restart. Nếu cần tổng nghiệp vụ chính xác, dùng dữ liệu nghiệp vụ bền vững hoặc luồng sự kiện được thiết kế cho yêu cầu đó; process-local metrics là dữ liệu quan sát.

### Không chữa cardinality bằng cách xóa nhãn tùy tiện

Nếu nhiều series chỉ khác requestId rồi bị bỏ nhãn này ở metric relabeling, chúng có thể va chạm thành cùng tập nhãn. Xóa label không tự cộng các giá trị lại.

Ưu tiên sửa instrumentation để không tạo dimension không phù hợp. Khi phải thay đổi schema metric, lập kế hoạch chuyển đổi và kiểm tra truy vấn, filter, recording rule liên quan.

## 9. Phân biệt số 0, NaN và không có series

| Trạng thái | Ví dụ | Ý nghĩa có thể |
|---|---|---|
| Giá trị 0 | Counter không tăng, rate bằng 0 | Có dữ liệu nhưng không có sự kiện trong cửa sổ |
| NaN | Tỷ lệ 0/0 | Biểu thức không xác định trên dữ liệu hiện có |
| Không có kết quả | Series vắng hoặc không đủ mẫu | Thiếu dữ liệu, sai filter hoặc meter chưa tồn tại |
| up bằng 0 | Scrape target thất bại | Có đánh giá scrape nhưng không lấy được dữ liệu thành công |
| Không có up | Target không còn được theo dõi hoặc đường thu thập bị gián đoạn | Cần kiểm tra discovery và chính Prometheus |

Không gộp tất cả thành số 0 trên dashboard.

Ví dụ tỷ lệ lỗi không có yêu cầu có thể thành NaN. Điều đó không đồng nghĩa không có lỗi với độ tin cậy 100%; nó cho biết không có mẫu số để đánh giá tỷ lệ.

rate không có kết quả ngay sau khi series mới xuất hiện thường khác với rate bằng 0 sau nhiều scrape không có lượt mới.

## 10. up và các metric của quá trình scrape

Kiểm tra:

```promql
up{job="orders-service"}
```

Prometheus sinh up cho từng target scrape. Khi target vẫn được quản lý nhưng scrape thất bại, up thể hiện 0. Dữ liệu này khác với health/readiness của ứng dụng: ứng dụng có thể trả health UP nhưng Prometheus không đọc được endpoint vì token hết hạn.

Các tín hiệu liên quan:

```promql
scrape_duration_seconds{job="orders-service"}
```

```promql
scrape_samples_scraped{job="orders-service"}
```

```promql
scrape_samples_post_metric_relabeling{job="orders-service"}
```

- Duration tăng gần timeout: kiểm tra endpoint, tải và mạng.
- Số mẫu scrape giảm: kiểm tra instrumentation hoặc dữ liệu xuất.
- Số mẫu sau relabeling giảm riêng: kiểm tra rule lọc.
- up vẫn 1 nhưng metric nghiệp vụ mất: kiểm tra meter, nhãn và filter trước khi kết luận scrape toàn bộ hỏng.

Ý nghĩa các metric này được mô tả trong [Prometheus: Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

## 11. Staleness và lookback không phải cơ chế điền số 0

Instant query cần chọn mẫu phù hợp tại thời điểm đánh giá. Prometheus có lookback; mặc định là 5 phút và có thể cấu hình. Tuy nhiên series được đánh dấu stale sẽ không tiếp tục xuất hiện như một giá trị hợp lệ chỉ vì mẫu cũ còn trong lookback.

Một series có thể stale khi exporter ngừng xuất nó hoặc target không còn tồn tại. Timing cụ thể còn liên quan tới đường thu thập và cách timestamp được cung cấp. Xem [Prometheus: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness).

Hệ quả:

- Không giả định mọi metric mất đều giữ giá trị cũ đúng 5 phút.
- Không giả định mọi lần lỗi scrape lập tức tạo một giá trị 0 cho metric ứng dụng.
- Một truy vấn theo range có thể vẫn thấy các mẫu lịch sử trong cửa sổ dù instant query hiện tại không trả series.
- Dashboard nối các điểm bằng đường thẳng không tạo thêm quan sát trong khoảng trống.

Khi chẩn đoán, xem mẫu thô, thời điểm scrape, trạng thái target và query step. Một đường đồ thị trông liên tục có thể là hiệu ứng trình bày hoặc phép tổng hợp các nguồn còn lại.

## 12. Khoảng trống có thể giữ lại tổng nhưng mất chi tiết thời gian

### Tình huống A: bỏ lỡ scrape, tiến trình vẫn sống

```text
10:00:00   counter = 100
10:00:15   không có mẫu
10:00:30   không có mẫu
10:00:45   counter = 160
```

Có thể biết counter tăng 60 giữa hai mẫu nếu không có reset. Nhưng không biết 60 sự kiện tập trung ở giây nào trong khoảng đó.

rate có thể ước lượng từ các mẫu còn lại trong cửa sổ đủ dài. Điều này không chứng minh mạng thu thập hoạt động liên tục hoặc tốc độ từng giây đúng bằng đường biểu diễn.

### Tình huống B: tiến trình reset trong khoảng mất mẫu

```text
10:00:00   counter = 100
10:00:15   không có mẫu
10:00:30   không có mẫu
10:00:45   counter = 20
```

Có dấu hiệu giảm, nhưng không biết trước restart counter đã tăng tới bao nhiêu. Những lượt không từng được scrape trước khi mất tiến trình không thể khôi phục bằng rate.

### Tình huống C: reset nhưng giá trị sau đã vượt mẫu trước

Nếu counter cũ là 100, tiến trình reset rồi xử lý 150 lượt trước scrape tiếp theo, hai mẫu 100 và 150 không chứa lần giảm. Không thể đảm bảo phát hiện reset chỉ từ hai giá trị đó.

Các ví dụ này giải thích vì sao metrics pull là quan sát theo mẫu, không phải nhật ký sự kiện đầy đủ.

## 13. Phát hiện dữ liệu vắng theo đúng phạm vi

Không có bất kỳ mẫu up nào của job trong 5 phút:

```promql
absent_over_time(up{job="orders-service"}[5m])
```

Truy vấn này kiểm tra **toàn bộ bộ chọn**. Nếu một target trong job vẫn có mẫu, nó không tự tạo cảnh báo cho mọi target khác đã mất.

Với một target tĩnh được kỳ vọng rõ ràng:

```promql
absent_over_time(
  up{
    job="orders-service",
    instance="orders-1.internal:8081"
  }[5m]
)
```

Không dùng danh tính một pod tạm thời làm target phải tồn tại vĩnh viễn. Với fleet động, cần nguồn mô tả các target hoặc replica đang được kỳ vọng, rồi so sánh với dữ liệu thu thập. absent không tự biết danh sách mong đợi.

Xem số mẫu up trong một khoảng:

```promql
count_over_time(up{job="orders-service"}[15m])
```

Nếu scrape mỗi 15 giây, có thể kỳ vọng số mẫu gần 60 khi target tồn tại suốt khoảng; không coi 60 là một hằng số tuyệt đối vì biên cửa sổ và jitter.

Lưu ý up = 0 cũng là một mẫu của up. Do đó count_over_time(up) đo sự hiện diện của đánh giá scrape, không đo số lần scrape thành công.

## 14. Cảnh báo scrape lỗi và cảnh báo dữ liệu mất

Một rule đơn giản cho scrape thất bại kéo dài:

```yaml
groups:
  - name: orders-telemetry
    rules:
      - alert: OrdersScrapeFailed
        expr: up{job="orders-service"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được target {{ $labels.instance }}"
```

Rule này không bao phủ mọi trường hợp target biến mất khỏi discovery. Cần rule riêng cho kỳ vọng target hoặc dữ liệu toàn job tùy kiến trúc.

Cửa sổ for giúp tránh cảnh báo do một lần chập chờn, nhưng giá trị 2 phút chỉ là minh họa. Phải chọn theo độ nhạy cần có và thời gian phục hồi bình thường của hệ thống.

Không dùng cảnh báo resets > 0 như báo lỗi bắt buộc: restart theo kế hoạch là bình thường. Có thể dùng nó làm thông tin tương quan hoặc cảnh báo khi tần suất vượt chính sách vận hành.

Quy tắc đánh giá và trạng thái pending/firing được mô tả trong [Prometheus: Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

## 15. Quy trình điều tra một đồ thị bất thường

1. **Chốt cửa sổ và thời điểm.** Ghi lại khoảng bất thường, timezone và bản phát hành liên quan.
2. **Xem raw counter theo từng instance.** Tạm bỏ sum để tránh che mất nguồn có vấn đề.
3. **So sánh bộ nhãn.** Tìm pod, instance, version, uri hoặc tag vừa thay đổi.
4. **Chạy resets.** Đối chiếu với log và sự kiện restart.
5. **Kiểm tra up.** Phân biệt scrape thất bại với target vắng.
6. **Xem target và last error.** Tìm timeout, DNS, TLS, 401, 403 hoặc lỗi định dạng.
7. **Đối chiếu endpoint trực tiếp.** Dùng đường truy cập được cấp từ môi trường scraper.
8. **Xem số series và số mẫu.** Tìm churn, filter hoặc nhãn không ổn định.
9. **Kiểm tra query.** Tính rate trước sum; xem cửa sổ có đủ mẫu không.
10. **Kiểm tra đường lưu trữ sau scrape.** Nếu local Prometheus có dữ liệu nhưng backend từ xa thiếu, điều tra remote write hoặc pipeline thay vì sửa instrumentation.

Không tự mở thêm endpoint nhạy cảm của Actuator để điều tra. Chọn metrics, log và quyền truy cập sẵn có phù hợp.

## 16. Những cách sửa làm mất bằng chứng

| Cách sửa vội | Vấn đề | Cách tiếp cận phù hợp hơn |
|---|---|---|
| Điền mọi khoảng trống bằng 0 | Biến thiếu dữ liệu thành không có sự kiện | Giữ trạng thái no data và giám sát thu thập |
| Lấy abs của chênh lệch counter | Đổi dấu không sửa reset | Dùng rate/increase đúng loại meter |
| Cộng counter trước rate | Che reset riêng từng nguồn | Tính rate trên từng series rồi tổng hợp |
| Bỏ nhãn instance của mọi replica | Gộp các tiến trình độc lập thành cùng danh tính | Giữ nguồn riêng, tổng hợp trong truy vấn |
| Xóa tag động ở cuối pipeline | Có thể tạo va chạm, không tự cộng giá trị | Sửa schema instrumentation |
| Tăng cửa sổ rất dài | Làm đồ thị mượt nhưng che mất sự cố ngắn | Dùng cửa sổ phù hợp và quan sát scrape |
| Giữ counter qua restart bằng mọi giá | Che vòng đời tiến trình, tăng độ phức tạp | Tách telemetry khỏi tổng nghiệp vụ bền vững |
| Coi up = 1 là nghiệp vụ tốt | Chỉ xác nhận scrape | Theo dõi thêm SLI và health theo mục đích |

## 17. Bài thực hành

Thực hiện trong môi trường kiểm thử:

1. Tạo counter orders.processed với hai outcome hữu hạn.
2. Ghi lưu lượng đều và xem raw counter cùng rate.
3. Restart ứng dụng trong khi giữ target và tag, quan sát resets.
4. Restart với một nhãn version mới, so sánh danh tính series.
5. Ngắt đường scrape ngắn hạn nhưng giữ tiến trình hoạt động; sau đó nối lại.
6. Lặp lại việc mất scrape, đồng thời restart ứng dụng, và giải thích dữ liệu nào không thể khôi phục.
7. Thử thêm requestId vào một metric thực hành trong thời gian rất ngắn, quan sát số series rồi loại bỏ thiết kế đó.
8. Kiểm tra sự khác nhau giữa up = 0, absent_over_time và rate = 0.

Cần giải thích được:

- Vì sao resets bằng 0 không chứng minh không có restart?
- Vì sao một phiên bản mới có thể tạo series mới thay vì reset series cũ?
- Vì sao thiếu một scrape có thể vẫn giữ được tổng tăng nhưng mất thông tin thời điểm?
- Vì sao count_over_time(up) không phải số scrape thành công?
- Vì sao xóa label không đồng nghĩa cộng các counter?
- Khi nào số 0 là kết luận hợp lệ, khi nào cần giữ no data?

Đọc đúng metrics bắt đầu từ việc biết nguồn dữ liệu có liên tục, danh tính có ổn định và loại meter có phù hợp hay không. Với Spring Boot Actuator và Prometheus, kết hợp các bằng chứng này giúp phân biệt thay đổi nghiệp vụ với thay đổi của chính đường thu thập dữ liệu.
