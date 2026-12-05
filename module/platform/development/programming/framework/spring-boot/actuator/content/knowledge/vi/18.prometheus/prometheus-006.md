# Phân biệt chu kỳ scrape với thời gian thực hiện phép đo trong ứng dụng

Một ứng dụng Spring Boot được Prometheus scrape mỗi 15 giây vẫn có thể ghi nhận một request chỉ kéo dài 12 mili giây. Ngược lại, scrape mỗi giây không tự bảo đảm bạn nhìn thấy mọi đỉnh ngắn của một gauge. Hai nhận xét này cùng đúng vì thời điểm **ghi nhận phép đo** và thời điểm **thu thập số liệu** là hai lớp khác nhau.

Spring Boot Actuator cung cấp endpoint để xuất metrics; Micrometer ghi nhận và tổng hợp các phép đo trong tiến trình; Prometheus định kỳ lấy snapshot đã được xuất. Hiểu ranh giới giữa các lớp này giúp lựa chọn metric, thiết kế dashboard và chẩn đoán tình huống mất dữ liệu mà không làm sai nghĩa của độ trễ ứng dụng.

## 1. Các mốc thời gian trong một pipeline metrics

Một pipeline phổ biến có dạng:

```text
Tác vụ bắt đầu ---- tác vụ kết thúc
       |                  |
       +--- đo thời gian -+
                          |
                          v
              cập nhật Timer trong JVM
                          |
             chờ lần scrape tiếp theo
                          |
                          v
              /actuator/prometheus
                          |
                          v
                 Prometheus lưu sample
                          |
                          v
             truy vấn / dashboard / cảnh báo
```

Có ít nhất năm loại thời gian cần phân biệt:

| Thời gian | Ý nghĩa |
|---|---|
| Thời lượng tác vụ | Khoảng từ điểm bắt đầu đến điểm kết thúc của thao tác được đo. |
| Thời điểm cập nhật meter | Lúc timer, counter hoặc trạng thái nguồn được cập nhật. |
| Chu kỳ scrape | Khoảng giữa các lần Prometheus định kỳ thu thập một target. |
| Thời gian scrape | Khoảng thời gian một lần HTTP thu thập và xử lý dữ liệu mất để hoàn tất. |
| Cửa sổ truy vấn | Khoảng dữ liệu lịch sử mà `rate`, `increase`, percentile hoặc phép tổng hợp đang dùng. |

Ngoài ra còn có chu kỳ refresh của dashboard và chu kỳ đánh giá rule. Chúng ảnh hưởng lúc người vận hành thấy kết quả hoặc nhận cảnh báo, nhưng không phải thời lượng của request đã được ứng dụng đo.

## 2. Chu kỳ scrape không phải độ phân giải của Timer

### 2.1. Timer đo trong ứng dụng

Một `Timer` được cập nhật khi mã instrumentation ghi một thời lượng. Ví dụ, một thao tác bắt đầu tại 10:00:03.000 và kết thúc tại 10:00:03.400 có thời lượng 400 ms. Micrometer có thể ghi 400 ms ngay khi thao tác kết thúc, dù Prometheus chỉ scrape vào 10:00:00 và 10:00:15.

Khi scrape vào 10:00:15, backend thấy trạng thái tổng hợp đã chứa thao tác đó. Không có phép làm tròn thời lượng thành 15 giây chỉ vì scrape interval là 15 giây.

```text
10:00:00          10:00:03       10:00:03.400         10:00:15
   |                  |                |                  |
 scrape           bắt đầu          kết thúc             scrape
                      |<---400 ms----->|
                                       |
                              timer đã được cập nhật
```

Hai độ phân giải khác nhau đang tồn tại:

- Độ chính xác của thời lượng do clock và instrumentation trong ứng dụng quyết định.
- Độ chi tiết về thời điểm backend nhìn thấy trạng thái mới do lịch thu thập và pipeline quyết định.

Prometheus có thể biết tổng thời gian đã tăng thêm 400 ms giữa hai lần scrape, nhưng chỉ từ snapshot đó thì không biết request chính xác đã hoàn tất tại 10:00:03.400.

### 2.2. Không có một sample riêng cho mọi request

Metrics thường giữ dữ liệu tổng hợp. Một timer có thể tăng count, tổng thời gian và các bucket tương ứng cho hàng nghìn request giữa hai lần scrape, nhưng không xuất một bản ghi độc lập cho từng request.

Điều này giúp kiểm soát khối lượng dữ liệu, song cũng đặt giới hạn:

- Có thể biết số quan sát và phân phối tổng hợp của tập request.
- Không thể khôi phục thứ tự đầy đủ của mọi request chỉ từ count và sum.
- Không thể tìm request ID gây chậm nếu ID đó không được ghi ở một hệ thống khác.
- Không biết chính xác từng sự kiện xảy ra ở giây nào trong khoảng giữa hai snapshot.

Khi cần điều tra một request cụ thể, dùng trace hoặc log phù hợp. Không giải quyết bằng cách đưa request ID thành label của metric.

## 3. Counter, Timer và Gauge phản ứng khác nhau với scrape

### 3.1. Counter tích lũy: sự kiện có thể được giữ giữa các lần scrape

Giả sử counter đang ở 100. Có bảy sự kiện xảy ra rồi kết thúc trước lần scrape kế tiếp. Nếu counter và tiến trình vẫn tồn tại, lần scrape tiếp theo có thể đọc 107. Sự kiện không cần trùng đúng thời điểm scrape mới được tính.

```text
Scrape A: 100
     +1 +1 +1 +1 +1 +1 +1
Scrape B: 107
```

Nhưng nếu ứng dụng crash sau khi tăng counter mà trước khi scrape, những thay đổi chưa được thu thập có thể mất. Metrics trong bộ nhớ không phải nhật ký giao dịch có bảo đảm lưu bền.

### 3.2. Timer: giữ các thành phần tổng hợp

Trong mô hình Prometheus tích lũy thông thường, timer có thể xuất count và tổng thời gian tích lũy, cùng histogram nếu được cấu hình. Những request hoàn tất giữa hai lần scrape có thể được phản ánh trong phần tăng của các thành phần này.

Max và percentile cục bộ có thể có cơ chế cửa sổ hết hạn riêng. Vì thế, không khẳng định mọi thành phần của timer đều được giữ mãi tới khi backend scrape. Một đỉnh max có thể hết hiệu lực hoặc tiến trình có thể dừng trước khi thu thập.

### 3.3. Gauge: có thể bỏ lỡ đỉnh giữa hai lần scrape

Gauge thường biểu diễn trạng thái hiện tại như kích thước queue hoặc số công việc đang chạy. Với gauge đọc một nguồn trạng thái, registry có thể gọi hàm lấy giá trị tại lúc thu thập, thay vì lưu lịch sử mọi lần trạng thái thay đổi.

Ví dụ:

```text
10:00:00  scrape queue_size = 0
10:00:04  queue_size tăng lên 100
10:00:07  queue_size trở về 0
10:00:15  scrape queue_size = 0
```

Prometheus chỉ có hai sample bằng 0 và không thấy đỉnh 100. Scrape nhanh hơn có thể tăng khả năng nhìn thấy, nhưng vẫn không bảo đảm bắt được mọi biến động ngắn hơn chu kỳ lấy mẫu.

Nếu cần biết tổng số tác vụ đã đi vào queue, dùng counter phù hợp. Nếu cần phân phối thời gian chờ, đo bằng timer. Nếu cần cực đại của queue theo khoảng, cần một cơ chế giữ cực đại được định nghĩa rõ; gauge trạng thái tức thời không tự cung cấp thông tin đó.

### 3.4. Giá trị do tác vụ nền cập nhật: có thêm một chu kỳ nữa

Một gauge có thể đọc biến được cập nhật bởi tác vụ nền mỗi 60 giây. Scrape biến đó mỗi 5 giây chỉ đọc lại cùng một giá trị nhiều lần trong khoảng giữa hai lần cập nhật.

```text
Chu kỳ lấy phép đo nguồn: 60 giây
Chu kỳ scrape:             5 giây
```

Backend nhận nhiều sample hơn nhưng không có 12 phép đo nguồn độc lập mỗi phút. Khi giá trị trông “đứng yên”, cần kiểm tra cả lịch cập nhật nguồn thay vì chỉ đổi scrape interval.

## 4. Ví dụ tính toán giữa hai snapshot

Xét cùng một timer và cùng tập label trên một instance:

| Mốc | Count | Tổng thời gian |
|---|---:|---:|
| Scrape lúc 10:00:00 | 100 | 20,0 giây |
| Scrape lúc 10:00:15 | 102 | 20,5 giây |

Giả sử không có reset và có hai request hoàn tất trong khoảng:

- Request A: 400 ms.
- Request B: 100 ms.

Ta có:

```text
Số lần đo tăng:        102 - 100 = 2
Tổng thời gian tăng:   20,5 - 20,0 = 0,5 giây
Trung bình của 2 lần:  0,5 / 2 = 0,25 giây = 250 ms
```

Nếu lấy chênh lệch đơn giản trên đúng khoảng 15 giây của ví dụ:

```text
Lưu lượng trung bình: 2 / 15 ≈ 0,133 request/giây
```

Không có bước nào biến hai thời lượng 400 ms và 100 ms thành hai thời lượng 15 giây. Khoảng 15 giây chỉ là khoảng quan sát giữa hai snapshot.

PromQL `rate()` còn có cách xử lý reset, mẫu ở biên và ngoại suy theo cửa sổ. Vì vậy, giá trị thực tế không nhất thiết bằng phép chia hai điểm đơn giản trong mọi tình huống. Ví dụ này dùng để phân biệt các đại lượng, không thay thế thuật toán truy vấn của Prometheus.

## 5. Tác vụ kéo dài qua nhiều lần scrape

Giả sử một tác vụ bắt đầu ở giây thứ 12 và kết thúc ở giây thứ 32. Prometheus scrape ở giây 0, 15, 30 và 45.

```text
Giây:     0       12   15          30  32            45
          |        |    |           |   |             |
        scrape   start scrape     scrape end         scrape
                   |<---- 20 giây ---->|
```

Với timer ghi thời lượng khi tác vụ hoàn tất:

- Tại giây 15 và 30, tác vụ vẫn đang chạy nên chưa đóng góp một lần hoàn tất vào timer đó.
- Tại giây 32, ứng dụng ghi một quan sát 20 giây.
- Tại giây 45, Prometheus mới nhìn thấy phần tăng count và tổng thời gian tương ứng.

Tác vụ không được đo thành 45 giây. Nó cũng không nhất thiết được chia thành những phần 3 giây, 15 giây và 2 giây để đưa dần vào count của timer hoàn tất.

Điều này có hệ quả khi quan sát một đợt tắc nghẽn: dashboard độ trễ của các request **đã hoàn tất** có thể phản ánh muộn trong lúc những request chậm nhất còn đang treo. Để nhìn phần công việc đang chạy, cần chỉ số bổ sung như active requests, queue depth hoặc `LongTaskTimer` phù hợp. Các chỉ số đó trả lời câu hỏi khác với timer hoàn tất.

Một request bắt đầu trong cửa sổ truy vấn nhưng kết thúc sau cửa sổ có thể chỉ được ghi ở thời điểm hoàn tất. Khi so sánh metrics với trace, hãy xác định bạn đang phân loại theo thời điểm bắt đầu hay kết thúc.

## 6. Đặt ranh giới phép đo đúng trong mã ứng dụng

Ví dụ sau tạo một timer nghiệp vụ và đo đúng phạm vi thực thi của một thao tác đồng bộ:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class PaymentMeasurement {

    private final MeterRegistry registry;
    private final Timer completed;

    public PaymentMeasurement(MeterRegistry registry) {
        this.registry = registry;
        this.completed = Timer.builder("payments.processing")
                .description("Thời gian xử lý thanh toán đã kết thúc")
                .tag("operation", "authorize")
                .register(registry);
    }

    public void execute(Runnable operation) {
        Timer.Sample sample = Timer.start(registry);
        try {
            operation.run();
        } finally {
            sample.stop(completed);
        }
    }
}
```

Ở đây, phép đo bắt đầu trước `operation.run()` và kết thúc ở `finally`. Việc scrape không quyết định thời điểm start hoặc stop. Phạm vi này cũng ghi nhận thời lượng khi thao tác ném exception, vì `finally` vẫn chạy trong diễn tiến Java thông thường.

Muốn tách thành công và thất bại, cần thiết kế tag hoặc meter cho outcome với tập giá trị hữu hạn, đồng thời bảo đảm mỗi thao tác chỉ được ghi đúng số lần mong muốn. Một lần dừng sample hoặc một lớp instrumentation bổ sung không nên vô tình tạo đếm kép.

### Thao tác bất đồng bộ cần ranh giới hoàn tất khác

Nếu `operation.run()` chỉ khởi tạo một tác vụ nền rồi trả về, timer ở ví dụ chỉ đo thời gian khởi tạo hoặc gửi tác vụ. Nó không tự theo dõi tới lúc tác vụ nền hoàn thành.

Với `CompletableFuture`, reactive pipeline hoặc callback, cần gắn điểm kết thúc phép đo vào completion, error hoặc cancellation theo hợp đồng cần quan sát. Một phương thức trả về `Future` rất nhanh không có nghĩa công việc phía sau chỉ mất vài microsecond.

Đổi scrape interval không sửa được lỗi đặt điểm kết thúc timer. Đây là lỗi phạm vi instrumentation trong ứng dụng.

## 7. Cấu hình scrape, timeout và endpoint Actuator

Một cấu hình ứng dụng tối giản để xuất Prometheus có thể gồm:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Ví dụ này giả định ứng dụng có Actuator và Prometheus registry tương thích. Việc expose endpoint không tự cấu hình network policy hoặc cấp quyền truy cập qua Spring Security; phải đặt cơ chế truy cập phù hợp với môi trường.

Cấu hình Prometheus minh họa:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: orders-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-a.internal:8080
          - orders-b.internal:8080
```

Ý nghĩa:

| Thuộc tính | Điều khiển |
|---|---|
| `scrape_interval: 15s` | Lịch định kỳ thu thập từng target. |
| `scrape_timeout: 5s` | Giới hạn thời gian dành cho một lần scrape. |
| `evaluation_interval: 30s` | Lịch đánh giá rule theo cấu hình toàn cục. |
| `metrics_path` | Đường dẫn HTTP dùng để lấy metrics. |
| `targets` | Những instance được thu thập. |

Scrape timeout không được lớn hơn scrape interval theo ràng buộc cấu hình Prometheus. Timeout này cũng không phải timeout xử lý đơn hàng, timeout truy vấn cơ sở dữ liệu hay giới hạn tối đa của timer nghiệp vụ.

Một thao tác nghiệp vụ kéo dài 20 giây vẫn có thể được timer ghi đúng trong ứng dụng có scrape timeout 5 giây. Chỉ khi việc trả metrics hoặc đường kết nối scrape mất quá giới hạn thì lần thu thập đó mới có vấn đề.

## 8. Không nhầm thời gian scrape với độ trễ request

Prometheus có thể xuất các chỉ số về chính hoạt động thu thập, chẳng hạn:

- `up`: lần scrape có thành công hay không.
- `scrape_duration_seconds`: thời gian của lần scrape.
- `scrape_samples_scraped`: số sample được đọc trong lần scrape.

Chúng khác với `http_server_requests_seconds...` do ứng dụng xuất cho HTTP instrumentation.

Ví dụ:

```text
scrape_duration_seconds = 0,08
```

có thể nghĩa việc lấy metrics mất khoảng 80 ms. Nó không nói rằng mọi request của ứng dụng đều có độ trễ 80 ms.

Tương tự:

```text
up = 1
```

cho biết Prometheus thu thập target thành công theo lần scrape tương ứng. Nó không chứng minh database hoạt động, readiness tốt hoặc mọi API nghiệp vụ trả về thành công. Health và readiness của Actuator phục vụ câu hỏi về khả năng hoạt động khác với trạng thái của pipeline thu thập metrics.

Nếu `up = 0`, ứng dụng có thể đã dừng, nhưng cũng có thể do DNS, mạng, chứng chỉ, xác thực, đường dẫn, timeout hoặc định dạng dữ liệu không hợp lệ. Đừng chuyển thẳng một lỗi scrape thành kết luận nghiệp vụ cụ thể khi chưa kiểm tra.

## 9. Cửa sổ truy vấn là lớp thời gian tiếp theo

### 9.1. Rate cần nhiều sample

Ví dụ:

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Cửa sổ `[5m]` không yêu cầu ứng dụng chờ năm phút mới ghi request. Prometheus sử dụng những sample đã thu thập trong cửa sổ này để ước lượng tốc độ tăng.

Để tính rate, cần đủ sample của từng chuỗi. Một cửa sổ quá ngắn so với scrape interval hoặc có nhiều lần scrape thất bại có thể cho kết quả trống, không ổn định hoặc khó diễn giải. Thường cần một cửa sổ chứa nhiều lần thu thập, rồi chọn độ dài phù hợp giữa phản ứng nhanh và độ ổn định.

Không đặt cửa sổ rất ngắn chỉ vì mỗi request kéo dài vài mili giây. Thời lượng request và mật độ sample counter không phải cùng một đại lượng.

### 9.2. Trung bình theo phần tăng

```promql
sum(
  rate(http_server_requests_seconds_sum{job="orders-api"}[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Công thức ước lượng độ trễ trung bình của tập request đã được timer ghi nhận trong cửa sổ quan sát. Kết quả tính bằng giây với họ timer này.

Cần áp dụng bộ lọc nhất quán giữa hai vế. Nếu tử số chỉ lấy request thành công nhưng mẫu số lấy cả lỗi, kết quả không còn là trung bình của cùng một tập quan sát.

### 9.3. Gộp sau khi xử lý từng chuỗi

Khi có nhiều instance, nên tính `rate()` trên từng counter rồi mới cộng. Một instance có thể reset trong khi instance khác tiếp tục chạy. Cộng snapshot trước có thể che mất hoặc làm sai việc nhận biết reset từng chuỗi.

Scrape từng instance có danh tính ổn định cũng rất quan trọng. Nếu một target là load balancer phân phối mỗi lần scrape tới một replica khác nhau, backend có thể tưởng đang đọc cùng chuỗi trong khi thực chất nhìn các trạng thái counter của nhiều tiến trình. Đó là vấn đề nhận diện target, không phải request được đo quá nhanh.

## 10. Độ trễ nhìn thấy trên dashboard đến từ đâu?

Một request đã hoàn tất chưa chắc xuất hiện ngay trên biểu đồ. Những thành phần sau có thể góp phần:

```text
Độ trễ tới lần scrape tiếp theo
+ thời gian scrape và xử lý thu thập
+ độ trễ lưu trữ hoặc chuyển tiếp
+ lịch đánh giá rule nếu có
+ chu kỳ refresh của dashboard
```

Các thành phần không nhất thiết luôn cộng theo một công thức cố định vì lịch chạy có thể chồng lấn, có jitter hoặc bị trễ. Nhưng mô hình này giúp xác định đúng nơi cần kiểm tra.

Nếu request được ghi ngay sau một lần scrape, phải chờ gần một chu kỳ mới có cơ hội xuất hiện trong sample tiếp theo. Một rule đánh giá 30 giây một lần có thể thêm độ trễ trước khi kết quả rule đổi. Nếu cảnh báo có điều kiện giữ liên tục qua `for`, thời gian xác nhận cảnh báo còn dài hơn.

Vì vậy, việc dashboard phản ánh chậm 20 giây không chứng minh timer đã đo thêm 20 giây vào độ trễ request. Một bên là thời gian truyền thông tin quan sát, bên kia là đại lượng được đo.

## 11. Scrape nhanh hơn mang lại gì và tốn gì?

### Lợi ích có thể có

- Nhiều điểm dữ liệu hơn để nhận biết thay đổi theo thời gian.
- Tăng khả năng nhìn thấy biến động ngắn của gauge.
- Giảm thời gian chờ tới snapshot tiếp theo.
- Có thêm sample cho các cửa sổ truy vấn ngắn, nếu pipeline ổn định.

### Chi phí và giới hạn

- Tăng số request vào endpoint quản trị.
- Tăng chi phí đọc, định dạng và truyền metrics từ ứng dụng.
- Tăng lượng sample nhập, lưu trữ và xử lý trên backend.
- Có thể làm endpoint metrics nặng hơn khi số series hoặc bucket lớn.
- Không khôi phục dữ liệu đã mất trước scrape và không sửa lỗi instrumentation.
- Không tạo lịch sử cho gauge ở những thời điểm chưa từng lấy mẫu.

Ước lượng đơn giản, nếu mỗi lần scrape có 10.000 sample:

```text
Scrape 15 giây/lần: khoảng 4 × 10.000 = 40.000 sample/phút/target
Scrape 5 giây/lần:  khoảng 12 × 10.000 = 120.000 sample/phút/target
```

Đây là ước lượng trong điều kiện lịch thu thập đều và số sample không đổi, chưa tính chi phí bổ sung của toàn pipeline. Với nhiều replica, mức tăng cần được nhân theo số target.

Trước khi tăng tần suất, hãy xác định bạn thiếu độ chi tiết về thời điểm, đang bỏ lỡ đỉnh gauge, hay chỉ đang dùng sai công thức. Ba vấn đề này không có cùng cách giải quyết.

## 12. Endpoint metrics cần nhanh và ít phụ thuộc

Nếu một gauge thực hiện truy vấn database hoặc gọi HTTP mỗi khi được đọc, scrape có thể trở thành một tác vụ nghiệp vụ tốn thời gian. Tăng tần suất scrape lúc này có thể tạo thêm tải lên dependency và làm chính hệ thống quan sát kém ổn định.

Một thiết kế tốt thường ưu tiên:

- Đọc trạng thái đã có sẵn hoặc các bộ đếm nhẹ trong tiến trình.
- Thu thập giá trị tốn kém bằng cơ chế nền có giới hạn, nếu nhu cầu thực sự cần.
- Quan sát tuổi dữ liệu nguồn khi dùng cache hoặc cập nhật định kỳ.
- Giữ cardinality và số bucket ở mức có mục tiêu.
- Tách việc kiểm tra sức khỏe dependency theo thiết kế health phù hợp, thay vì tùy tiện thực hiện trong mọi gauge callback.

Nếu dùng tác vụ nền để đo, hãy ghi rõ tần suất nguồn. Một gauge cập nhật mỗi phút nhưng scrape mỗi 10 giây cần được diễn giải là dữ liệu nguồn theo phút, không phải sáu phép đo mới độc lập mỗi phút.

## 13. Những tình huống dễ gây hiểu nhầm

| Nhận xét | Đánh giá và cách kiểm tra |
|---|---|
| “Scrape 15 giây nên không đo được request 20 ms.” | Timer đo thời lượng trong ứng dụng; kiểm tra cách ghi timer và dữ liệu tổng hợp. |
| “Đã tăng scrape lên mỗi giây nên không thể mất spike.” | Gauge vẫn có thể tăng rồi giảm giữa hai lần đọc; cân nhắc metric giữ thông tin phù hợp. |
| “Request mất 30 giây nhưng scrape timeout chỉ 5 giây nên timer sai.” | Timeout scrape áp dụng cho thu thập endpoint, không giới hạn thời lượng request được timer ghi. |
| “Rate bằng 0 nghĩa không có request nào đang chạy.” | Có thể chưa có request hoàn tất; cần chỉ số active hoặc queue. |
| “Dashboard chậm đổi nên request được đo thêm thời gian chờ scrape.” | Độ trễ quan sát và thời lượng phép đo khác nhau. |
| “Counter giữ mọi sự kiện nên không bao giờ mất.” | Crash hoặc thay thế instance trước scrape có thể làm mất phần chưa thu thập. |
| “Đọc gauge nhiều lần làm dữ liệu nguồn mới hơn.” | Nếu nguồn chỉ cập nhật định kỳ, scrape nhanh hơn có thể chỉ lặp giá trị cũ. |
| “Up bằng 1 nghĩa readiness tốt.” | Up nói về scrape thành công, không xác nhận sức khỏe nghiệp vụ. |
| “Đặt target là load balancer vẫn giống scrape từng replica.” | Counter có thể bị trộn giữa các tiến trình; cần danh tính target phù hợp. |

## 14. Thực hành phân biệt ba lớp thời gian

Trong môi trường phát triển, có thể thực hiện một thí nghiệm quan sát như sau:

1. Chọn timer HTTP hoặc timer nghiệp vụ có tên và tag cố định.
2. Đặt scrape interval 15 giây và xác nhận target được thu thập thành công.
3. Ghi một thao tác ngắn giữa hai lần scrape. Ghi nhận thời điểm bắt đầu, kết thúc và độ trễ thực tế bằng thông tin cục bộ phù hợp.
4. Quan sát rằng count và tổng thời gian chỉ xuất hiện ở snapshot tiếp theo nhưng thời lượng không bị làm tròn thành 15 giây.
5. Thực hiện một tác vụ dài hơn 15 giây. Xem count của timer hoàn tất trước và sau khi tác vụ kết thúc.
6. Tạo hoặc chọn một gauge thay đổi ngắn giữa hai lần scrape. So sánh trạng thái cục bộ với lịch sử backend để thấy giới hạn lấy mẫu.
7. Đổi cửa sổ truy vấn mà giữ nguyên scrape interval. Quan sát mức độ mượt của rate thay đổi dù ranh giới ghi nhận tác vụ không đổi.
8. Nếu cần thử scrape nhanh hơn, thay có kiểm soát và theo dõi `scrape_duration_seconds`, số sample cùng tải của ứng dụng.

Không cần mở endpoint metrics ra Internet để làm thí nghiệm. Chỉ cho phép Prometheus hoặc nguồn quản trị được kiểm soát truy cập endpoint cần dùng. Khi tạo tải, sử dụng môi trường thích hợp và lượng thao tác đã được giới hạn.

## 15. Tự kiểm tra cách hiểu

**Một request hoàn tất trong 50 ms giữa hai lần scrape cách nhau 30 giây. Prometheus có thể ghi nhận nó không?**

Có, nếu timer hoặc counter đã giữ phần cập nhật tới khi được scrape và tiến trình vẫn tồn tại. Độ trễ được ghi có thể là 50 ms; backend nhìn thấy nó muộn hơn theo lịch thu thập.

**Một gauge tăng từ 0 lên 500 rồi về 0 trong hai giây. Scrape mỗi 15 giây có chắc nhìn thấy 500 không?**

Không. Gauge trạng thái tức thời có thể bỏ lỡ toàn bộ đỉnh. Cần xác định câu hỏi cần đo rồi chọn lấy mẫu nhanh hơn hoặc một metric giữ thông tin về sự kiện, cực đại hay phân phối phù hợp.

**Một tác vụ kéo dài một phút, timer thông thường được stop khi kết thúc. Trong 45 giây đầu, count không tăng có bất thường không?**

Không nhất thiết. Timer hoàn tất chưa ghi tác vụ đang chạy. Cần chỉ số active, queue hoặc long task nếu muốn biết công việc còn hoạt động.

**Đổi cửa sổ `rate` thành một giờ có làm mỗi phép đo ứng dụng mất một giờ mới xuất hiện không?**

Không. Cửa sổ truy vấn chỉ chọn lịch sử sample mà backend dùng để tính kết quả. Nó không thay đổi điểm bắt đầu và kết thúc instrumentation.

**Tại sao scrape thành công vẫn chưa đủ để kết luận metrics đúng?**

Endpoint có thể được thu thập bình thường nhưng timer đặt sai ranh giới, label sai phạm vi, đơn vị sai hoặc gauge chỉ phản ánh cache cũ. Cần kiểm tra hợp đồng phép đo cùng đường đi của dữ liệu.

Trong một hệ thống quan sát bằng Spring Boot Actuator và Prometheus, hãy mô tả riêng thời lượng công việc, thời điểm cập nhật meter và lịch thu thập. Việc phân biệt ba lớp này giúp bạn chọn đúng công cụ cho request ngắn, tác vụ dài, đỉnh trạng thái và yêu cầu phản ứng của dashboard.