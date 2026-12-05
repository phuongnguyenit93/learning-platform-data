# Quản lý thời hạn phân bố, bộ đệm và ý nghĩa giá trị cực đại theo từng loại registry

Một request mất 8 giây đã kết thúc, nhưng vài phút sau metric `max` vẫn hiển thị 8 giây. Ở một thời điểm khác, `max` trở về 0 dù ứng dụng không khởi động lại. Hai hiện tượng này có thể đều phù hợp với cơ chế phân phối theo cửa sổ thời gian của Micrometer.

Khi vận hành Spring Boot Actuator, cần hiểu dữ liệu được giữ bao lâu trong ứng dụng, khi nào registry xuất dữ liệu và hệ thống giám sát diễn giải nó như thế nào. Nếu chỉ nhìn tên `max`, ta rất dễ nhầm cực đại của một cửa sổ cục bộ với request chậm nhất từ lúc ứng dụng khởi động, hoặc nhầm thời gian giữ phân phối với thời gian lưu dữ liệu của Prometheus.

Bài này tập trung vào `Timer`, `DistributionSummary`, cấu hình thời hạn phân phối và bộ đệm của Micrometer. Các phần về registry giải thích những mô hình phổ biến; một tên backend không thay thế việc kiểm tra registry, phiên bản, cấu hình và dữ liệu thực tế đang xuất.

## 1. Những khái niệm cần tách biệt

| Khái niệm | Nơi chi phối | Câu hỏi mà nó trả lời |
|---|---|---|
| `distributionStatisticExpiry` | Phân phối trong ứng dụng | Sau bao lâu một đoạn dữ liệu phân phối được luân chuyển hoặc hết hiệu lực? |
| `distributionStatisticBufferLength` | Phân phối trong ứng dụng | Có bao nhiêu đoạn trong bộ đệm vòng để giữ thông tin phân phối? |
| Registry step | Registry có cơ chế theo bước | Registry tổ chức, tổng hợp hoặc xuất dữ liệu theo khoảng nào? |
| Scrape interval | Hệ thống thu thập dạng pull | Bao lâu backend lấy một snapshot từ ứng dụng? |
| Publish interval | Registry hoặc bộ xuất dạng push | Bao lâu dữ liệu được gửi đi? |
| Query range | Truy vấn giám sát | Câu truy vấn đang dùng dữ liệu lịch sử trong khoảng nào? |
| Retention | Kho lưu trữ giám sát | Dữ liệu đã thu thập được giữ trên backend bao lâu? |

Những khoảng thời gian này có thể liên quan nhưng không đồng nhất. Đặt expiry là một phút không khiến Prometheus xóa dữ liệu sau một phút. Đổi truy vấn từ `[5m]` sang `[30m]` cũng không làm ứng dụng giữ histogram cục bộ lâu hơn.

## 2. Các thành phần của một phép đo phân phối

Một timer thông thường có thể cung cấp nhiều thành phần:

- **Count:** số lần ghi nhận.
- **Total time:** tổng thời gian của các lần ghi nhận.
- **Max:** một giá trị cực đại với ngữ nghĩa thời gian phụ thuộc triển khai meter và registry.
- **Percentile cục bộ:** các quantile được ứng dụng ước lượng nếu đã bật.
- **Histogram buckets:** số lượng quan sát theo ranh giới nếu registry hỗ trợ và cấu hình yêu cầu xuất.

`DistributionSummary` có mô hình tương tự cho những đại lượng không phải thời gian, chẳng hạn kích thước payload hoặc số phần tử trong một lô. Nó có count, tổng lượng ghi nhận, max và các thành phần phân phối tùy cấu hình.

Không phải tất cả thành phần đều có cùng thời hạn. Chẳng hạn, với mô hình histogram tích lũy của Prometheus, các bucket có thể tiếp tục tăng trong suốt vòng đời meter, còn gauge max có thể hết hạn theo cửa sổ cục bộ. Vì vậy, tình huống sau không nhất thiết là lỗi:

```text
count vẫn lớn hơn 0
sum vẫn lớn hơn 0
max đã về 0 sau một thời gian không có quan sát mới
```

Count và sum có thể đang mô tả lịch sử tích lũy, trong khi max đang mô tả cửa sổ giữ giá trị gần đây.

## 3. Bộ đệm vòng của phân phối theo thời gian

### 3.1. Ý nghĩa của expiry và buffer length

Micrometer dùng các cấu trúc theo cửa sổ thời gian cho những phép đo như time-window max và percentile cục bộ. Thay vì duy trì một tập dữ liệu vô hạn, cấu trúc phân phối được chia thành các đoạn và luân chuyển theo thời gian.

Hai tham số quan trọng là:

```text
E = distributionStatisticExpiry
B = distributionStatisticBufferLength
```

Khoảng thời gian để thông tin cũ hết hiệu lực hoàn toàn thường được mô tả bằng:

```text
H = E × B
```

Ví dụ:

```text
expiry = 1 phút
bufferLength = 3

H = 3 phút
```

Đây là cách hiểu về vòng đời của bộ đệm phân phối. Nó không có nghĩa là ứng dụng lưu nguyên vẹn từng request trong một danh sách đúng ba phút, cũng không đảm bảo mọi phép đo đều được giữ chính xác 180 giây tính từ thời điểm phát sinh. Việc luân chuyển diễn ra theo ranh giới thời gian và thuật toán của cấu trúc đo; thời điểm quan sát cụ thể còn chịu ảnh hưởng bởi lúc ghi hoặc đọc dữ liệu.

### 3.2. Vì sao cần nhiều đoạn đệm?

Một cực đại lớn có thể xuất hiện ngay trước lúc hệ thống thu thập dữ liệu gặp chậm trễ. Nếu giá trị lập tức bị xóa ở lần chuyển cửa sổ kế tiếp, hệ thống giám sát có thể không bao giờ nhìn thấy nó. Việc giữ thông tin qua nhiều đoạn đệm giúp giảm nguy cơ mất dấu một sự kiện do lịch scrape, lịch publish hoặc khoảng ngừng ngắn.

Có thể hình dung đơn giản:

```text
Thời gian -------------------------------------------------------->
             đoạn 1          đoạn 2          đoạn 3
             [ dữ liệu ]     [ dữ liệu ]     [ dữ liệu ]

Sau mỗi chu kỳ expiry:
- một phần bộ đệm được luân chuyển;
- dữ liệu đã quá vòng giữ sẽ không còn tham gia kết quả;
- dữ liệu mới tiếp tục được ghi nhận.
```

Sơ đồ minh họa tư duy cửa sổ, không phải sơ đồ cấu trúc bộ nhớ cố định cho mọi loại registry. Các triển khai của max, percentile và histogram không nhất thiết giữ dữ liệu bằng cùng một cấu trúc.

### 3.3. Mặc định không phải hằng số dùng cho mọi registry

Trong các triển khai Micrometer thông dụng, expiry mặc định được liên hệ với step của registry và buffer length thường là 3. Khi thay registry hoặc đổi step, không nên giả định thời gian giữ phân phối vẫn giống trước. Một số registry hoặc kiểu histogram còn áp dụng cách quản lý riêng cho những thành phần phân phối.

Trong tài liệu vận hành, nên ghi rõ giá trị đã cấu hình thay vì chỉ ghi “dùng mặc định”. Nếu cần dựa vào hành vi mặc định, phải đối chiếu bộ phiên bản Spring Boot, Micrometer và registry thực sự được ứng dụng sử dụng.

## 4. Time-window max khác lifetime max như thế nào?

### 4.1. Time-window max

Đối với những timer và distribution summary tiêu chuẩn sử dụng time-window max, giá trị cực đại là kết quả của thông tin còn hiệu lực trong bộ đệm thời gian. Một quan sát lớn có thể được giữ qua nhiều lần đọc và không biến mất ngay khi request kết thúc.

Ví dụ:

```text
Cấu hình minh họa: expiry = 1 phút, bufferLength = 3

10:00:10  Ghi một request mất 8 giây
10:00:20  Đọc max: có thể thấy 8 giây
10:01:00  Không có request chậm hơn: max vẫn có thể là 8 giây
...       Các đoạn cũ tiếp tục được luân chuyển
Sau khi dữ liệu cũ hết hiệu lực:
           Nếu không còn quan sát mới, max có thể trở về 0
```

Không nên dùng ví dụ này để yêu cầu max phải đổi đúng ở một giây tuyệt đối nào đó. Ý nghĩa quan trọng là max có thời hạn, được giữ qua một khoảng và có thể về 0 mà không cần restart.

Nếu vẫn có request mới nhưng tất cả đều nhanh, sau khi giá trị 8 giây hết hiệu lực, max sẽ phản ánh những quan sát mới còn nằm trong cửa sổ. Nếu hoàn toàn không có quan sát mới, 0 có thể là giá trị do cửa sổ rỗng chứ không có nghĩa vừa có một request hoàn thành trong 0 giây.

### 4.2. Lifetime max

Lifetime max là giá trị lớn nhất từ một mốc bắt đầu, chẳng hạn từ khi JVM chạy. Giá trị này không tự giảm khi ứng dụng hoạt động bình thường. Nó cần được đặt lại khi đối tượng giữ trạng thái được khởi tạo lại hoặc khi có hành động reset rõ ràng.

Không nên tự gán ý nghĩa này cho `Timer.max(...)`. Nếu thực sự cần “request chậm nhất từ lần deploy”, hãy định nghĩa yêu cầu riêng, đánh giá vòng đời instance và cách quan sát sự kiện đó. Một cực đại gắn với vòng đời tiến trình sẽ mất khi restart và không tự trở thành cực đại của toàn bộ dịch vụ qua nhiều đợt triển khai.

### 4.3. Max của các meter khác không nhất thiết cùng nghĩa

- `Timer` thông thường đo các công việc đã hoàn thành được ghi vào timer.
- `LongTaskTimer` theo dõi công việc đang chạy; thời gian của tác vụ còn hoạt động có ý nghĩa khác độ trễ của request đã kết thúc.
- `FunctionTimer` dựa trên các hàm cung cấp count và tổng thời gian, không cung cấp đầy đủ mô hình max và phân phối như một `Timer` thông thường.
- Một gauge do ứng dụng tự đặt tên chứa từ `max` có thể có bất kỳ ngữ nghĩa nào do mã ứng dụng định nghĩa.

Vì vậy, trước khi chẩn đoán “max bị reset”, hãy xác nhận loại meter thực tế, không chỉ tên series.

## 5. Ý nghĩa theo các mô hình registry

### 5.1. Registry tích lũy dạng pull: ví dụ Prometheus

Với classic histogram và timer thường gặp trong tích hợp Prometheus:

- `_count` và `_sum` có ngữ nghĩa counter tích lũy theo vòng đời chuỗi đo, có thể reset khi meter hoặc tiến trình được tạo lại.
- `_bucket` là các counter tích lũy theo ranh giới bucket.
- Series `_max`, khi được registry xuất, thường là gauge thể hiện time-window max trong ứng dụng.
- `rate()` hoặc `increase()` trên counter tạo góc nhìn theo cửa sổ truy vấn của backend.

Điều này dẫn tới một phân biệt quan trọng:

```text
expiry của phân phối cục bộ
không đồng nghĩa với
reset các bucket tích lũy đã xuất cho Prometheus
```

Bạn có thể thấy bucket vẫn ghi nhận một request chậm trong lịch sử tích lũy trong khi `_max` đã giảm hoặc về 0. Muốn hỏi “có bao nhiêu request chậm trong năm phút gần nhất”, dùng phần tăng của bucket phù hợp trong khoảng năm phút. Không cần làm count tích lũy tự hết hạn trong ứng dụng để trả lời câu hỏi đó.

Ví dụ quan sát dữ liệu xuất, với các nhãn được lược bớt:

```text
http_server_requests_seconds_count{...} 1200
http_server_requests_seconds_sum{...} 84.5
http_server_requests_seconds_max{...} 0.0
```

Dấu `...` chỉ các nhãn không được trình bày trong ví dụ. Bộ ba này có thể hợp lệ nếu đã có 1.200 request trong lịch sử nhưng cửa sổ max hiện không còn phép đo hữu hiệu. Tên series và các thành phần được xuất phải được xác nhận bằng dữ liệu scrape thực tế.

Scrape chỉ lấy snapshot. Nó không nhất thiết làm reset max và không đồng nghĩa với một thao tác “đọc rồi xóa”.

### 5.2. Registry tổng hợp theo step và xuất dạng push

Một số registry tổ chức dữ liệu theo các khoảng step, rồi xuất kết quả cho backend. Count, tổng, rate hoặc các thành phần khác có thể được biểu diễn theo khoảng hoàn tất thay vì là counter tích lũy cả đời tiến trình.

Tuy nhiên, không nên suy luận rằng mọi thành phần của meter đều reset giống nhau ở mỗi step. Time-window max có thể được giữ bằng bộ đệm nhiều đoạn; một giá trị lớn có thể xuất hiện trong nhiều lần publish liên tiếp. Backend cũng có thể tiếp tục tổng hợp các điểm này theo khoảng riêng.

Để diễn giải đúng, cần biết:

1. Step của registry là bao lâu?
2. Giá trị xuất đại diện cho khoảng hiện tại, khoảng vừa hoàn tất hay một cửa sổ giữ riêng?
3. Max có dùng bộ đệm thời gian của Micrometer hay được chuyển thành cấu trúc phân phối của backend?
4. Backend xem dữ liệu là sample, delta, rate hay số tích lũy?
5. Biểu đồ đang dùng phép tổng hợp nào trên các điểm đã nhận?

Không áp dụng máy móc một câu PromQL cho counter vào dữ liệu mà một registry push đã xuất theo step. Cần tuân theo ngữ nghĩa mà registry và backend thống nhất.

### 5.3. Registry hoặc bộ xuất hỗ trợ temporality khác nhau

Trong những hệ thống có khái niệm cumulative hoặc delta temporality, một histogram có thể mô tả tích lũy từ mốc bắt đầu hoặc chỉ phần thay đổi trong khoảng báo cáo. Một số đường xuất còn có thể mang thông tin min/max của khoảng tổng hợp, tùy định dạng và cấu hình.

Do đó, “backend nhận histogram” chưa đủ để kết luận max có cùng ngữ nghĩa với gauge `_max` của Prometheus. Cần xem kiểu dữ liệu trên đường xuất và cách backend tổng hợp. Nếu pipeline đi qua collector, việc chuyển temporality hoặc thay đổi khoảng tổng hợp có thể làm thay đổi cách diễn giải số liệu.

Không dùng các quy tắc của classic histogram để mặc định diễn giải native histogram, exponential histogram hoặc một distribution riêng của backend. Các dạng này có cách lưu bucket và quy tắc xử lý riêng.

### 5.4. Registry dùng để phát triển cục bộ

Registry đơn giản trong môi trường phát triển giúp đọc trực tiếp count, tổng và max từ meter. Nó không mô phỏng đầy đủ hành vi của backend sản xuất, đặc biệt là scrape, step, temporality và xử lý khoảng trống dữ liệu.

Nếu mã chạy với một registry kiểm thử cho kết quả max khác với dashboard sản xuất, cần so sánh registry và lịch quan sát trước khi kết luận mã đo sai. Một ảnh chụp giá trị từ Actuator cũng không chứng minh toàn bộ lịch sử của một series trong backend.

## 6. Cấu hình bằng thuộc tính Spring Boot

Ví dụ sau cấu hình phân phối của meter HTTP mặc định:

```yaml
management:
  metrics:
    distribution:
      expiry:
        http.server.requests: 1m
      buffer-length:
        http.server.requests: 3
      percentiles:
        http.server.requests: 0.95,0.99
```

Trong ví dụ này:

- `expiry` đặt khoảng thời gian luân chuyển của thông tin phân phối.
- `buffer-length` đặt số đoạn trong bộ đệm.
- `percentiles` yêu cầu các quantile cục bộ, nếu registry hỗ trợ.

Các thuộc tính phân phối không tự tạo toàn bộ meter hoặc tự bảo đảm backend xuất đúng loại dữ liệu bạn mong muốn. Cần có instrumentation tương ứng và registry thích hợp. Nếu ứng dụng đã tùy biến tên HTTP meter, dùng tên meter thật thay cho tên mặc định.

Đối với phương án xuất histogram cho backend, có thể dùng cấu hình riêng:

```yaml
management:
  metrics:
    distribution:
      expiry:
        http.server.requests: 1m
      buffer-length:
        http.server.requests: 3
      percentiles-histogram:
        http.server.requests: true
      minimum-expected-value:
        http.server.requests: 1ms
      maximum-expected-value:
        http.server.requests: 10s
      slo:
        http.server.requests: 100ms,300ms,1s,5s
```

Cấu hình này minh họa các tham số có thể cần khi xuất phân phối. Với registry tích lũy như Prometheus, không diễn giải expiry là thời hạn xóa count của bucket. Những cấu trúc phân phối khác nhau có thể sử dụng một phần cấu hình theo cách khác nhau.

`maximum-expected-value` giới hạn miền bucket kỳ vọng phục vụ quản lý phân phối; nó không phải timeout của request và không ép giá trị max không được vượt 10 giây. Tương tự, expiry không làm một tác vụ tự dừng sau một phút. Timeout phải được cấu hình ở thành phần thực hiện tác vụ hoặc giao tiếp mạng tương ứng.

## 7. Cấu hình trực tiếp cho timer nghiệp vụ

Khi cần áp dụng chính sách rõ ràng cho một timer do ứng dụng tạo, có thể dùng builder:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public final class PaymentMetrics {

    private final Timer processing;

    public PaymentMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("payments.processing")
                .description("Thời gian xử lý thanh toán đã hoàn thành")
                .tag("operation", "authorize")
                .distributionStatisticExpiry(Duration.ofMinutes(1))
                .distributionStatisticBufferLength(3)
                .register(registry);
    }

    public void record(Runnable operation) {
        processing.record(operation);
    }
}
```

Ví dụ tập trung vào expiry và bộ đệm. Nếu cần percentile cục bộ hoặc histogram, thêm cấu hình tương ứng theo mục tiêu và khả năng registry. Max thông thường không yêu cầu phải bật cả p95 lẫn histogram mới tồn tại.

Meter nên được đăng ký một lần cho mỗi tổ hợp tag có chủ đích. Tránh tạo tên meter hoặc tag động cho mỗi lần thanh toán. Khi một meter cùng tên và cùng tập tag đã được đăng ký, việc gọi builder lần nữa với cấu hình khác không phải cơ chế đáng tin cậy để thay đổi động phân phối của meter đó. Hãy đặt cấu hình trước khi meter được tạo và áp dụng thay đổi theo vòng đời triển khai được quản lý.

Nếu cần dùng một chính sách chung cho nhiều meter được tự động tạo, có thể sử dụng `MeterFilter`:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration(proxyBeanMethods = false)
class DistributionWindowConfiguration {

    @Bean
    MeterFilter httpDistributionWindow() {
        return new MeterFilter() {
            @Override
            public DistributionStatisticConfig configure(
                    Meter.Id id,
                    DistributionStatisticConfig config) {
                if (id.getName().equals("http.server.requests")) {
                    return DistributionStatisticConfig.builder()
                            .expiry(Duration.ofMinutes(1))
                            .bufferLength(3)
                            .build()
                            .merge(config);
                }
                return config;
            }
        };
    }
}
```

Chỉ chọn một chính sách quản lý rõ ràng cho cùng thuộc tính của cùng meter. Nếu vừa dùng cấu hình ngoài ứng dụng, vừa dùng filter và builder, cần hiểu thứ tự áp dụng để tránh các giá trị mong muốn bị chồng lấn. Filter phải được thiết lập trước khi các meter liên quan được đăng ký.

## 8. Chọn expiry và bộ đệm theo mục tiêu vận hành

### 8.1. Bắt đầu từ câu hỏi cần trả lời

Một yêu cầu như “phải thấy request chậm sau một lần scrape bị trễ” khác với “muốn cửa sổ max phản ứng nhanh khi hệ thống phục hồi”. Tăng thời hạn giữ có thể giúp yêu cầu thứ nhất nhưng khiến chỉ số max giảm chậm hơn sau sự cố.

Ví dụ cân nhắc:

| Tình huống | Hướng cân nhắc | Đổi lại |
|---|---|---|
| Scrape đều 15 giây, cần thấy đột biến ngắn | Giữ dữ liệu đủ lâu qua nhiều lần scrape | Max cũ có thể xuất hiện ở nhiều snapshot. |
| Dịch vụ rất ít request | Giữ lâu hơn nếu cần quan sát sự kiện hiếm | Số liệu có thể cũ; phải xem thêm lưu lượng. |
| Cần biết hệ thống đã hồi phục nhanh hay chưa | Cửa sổ ngắn hơn hoặc thêm histogram theo cửa sổ truy vấn | Có thể dễ bỏ lỡ sự kiện khi thu thập chậm. |
| Nhiều route và tag | Hạn chế cấu trúc phân phối không cần thiết | Có thể phải chọn ít metric quan trọng hơn. |
| Backend đã tổng hợp theo khoảng riêng | Đồng bộ cách diễn giải khoảng và temporality | Không thể chỉ đổi một tham số trong ứng dụng. |

Không có một bộ giá trị tối ưu cho mọi hệ thống. Hãy ghi rõ mục đích giữ max và tránh dùng max như một bản ghi sự kiện có bảo đảm lưu trữ.

### 8.2. Quan hệ với scrape hoặc publish interval

Nếu thời gian giữ hữu hiệu quá ngắn so với khoảng giữa hai lần thu thập, một giá trị lớn có thể xuất hiện rồi hết hiệu lực trước khi backend nhìn thấy. Lịch thu thập bị trễ, mất mạng hoặc tiến trình bị ngừng càng làm rủi ro tăng.

Ngược lại, kéo dài thời gian giữ không bảo đảm mọi sự kiện được thu thập. Ứng dụng vẫn có thể crash trước scrape, mất dữ liệu trong bộ nhớ hoặc bị thay thế bởi instance mới. Nếu cần thông tin điều tra từng sự kiện, phải kết hợp log hoặc trace với chính sách lưu trữ thích hợp.

Không thay scrape interval chỉ để “làm max reset”. Scrape và luân chuyển dữ liệu phân phối là hai cơ chế khác nhau.

### 8.3. Chi phí bộ nhớ và công xử lý

Bộ đệm dài hơn có thể tăng lượng trạng thái phân phối trong ứng dụng, đặc biệt khi bật percentile cục bộ và có nhiều meter theo tag. Chi phí cụ thể phụ thuộc cấu trúc histogram, độ chính xác, số bucket và tối ưu hóa của registry; không nên áp dụng một công thức số byte duy nhất cho mọi loại meter.

Một cách ước lượng phạm vi rủi ro là:

```text
Số tổ hợp meter/tag
× số đoạn đệm hữu hiệu
× độ lớn cấu trúc phân phối của mỗi đoạn
```

Đây là cách suy nghĩ về xu hướng chi phí, không phải công thức bộ nhớ chính xác. Với một số histogram tích lũy, cách dùng bộ đệm có thể khác so với percentile cục bộ.

Expiry dài hơn cũng không tự làm số time series trên Prometheus giảm. Số series chủ yếu chịu ảnh hưởng bởi số tổ hợp nhãn, số bucket và các thành phần được xuất. Quản lý bộ đệm trong JVM và quản lý cardinality trên backend là hai công việc liên quan nhưng riêng biệt.

## 9. Đọc max trên dashboard cho đúng

### 9.1. Max trên các instance

Giả sử registry xuất `http_server_requests_seconds_max` và các nhãn phù hợp. Truy vấn minh họa sau lấy giá trị max gauge lớn nhất giữa các instance cho từng route:

```promql
max by (uri, method) (
  http_server_requests_seconds_max{job="payments-api"}
)
```

Truy vấn này chọn số lớn nhất trong các sample max hiện có của những instance được chọn. Nó không tự đồng bộ cửa sổ cục bộ, không lấy lại dữ liệu đã hết hạn và không đảm bảo đại diện cho một khoảng request chính xác giống nhau trên mọi replica.

Tên biểu đồ nên thể hiện rõ ý nghĩa, chẳng hạn “Max còn được giữ ở các instance”. Nếu mong muốn “request chậm nhất trong 15 phút”, cần kiểm tra có đủ dữ liệu để khẳng định câu đó hay không.

### 9.2. `max_over_time` không tái dựng thời điểm request

Ví dụ:

```promql
max_over_time(
  http_server_requests_seconds_max{job="payments-api"}[15m]
)
```

Kết quả là giá trị sample lớn nhất của series max mà Prometheus quan sát trong 15 phút. Nhưng một sample tại 10:05 có thể vẫn giữ cực đại của request xảy ra trước 10:05. Vì vậy, truy vấn có thể tiếp tục hiển thị giá trị đó sau khi request thực đã nằm ngoài 15 phút gần nhất.

Có hai lớp cửa sổ:

```text
Cửa sổ giữ max ở ứng dụng
              |
              v
Các sample được scrape
              |
              v
Cửa sổ 15 phút của max_over_time
```

Gộp hai lớp này không tạo ra một cửa sổ request chính xác 15 phút. Đồng thời, request mà Prometheus chưa từng scrape được cũng không thể được phục hồi bằng cách kéo dài query range.

### 9.3. Không dùng rate cho max gauge

`rate()` phù hợp với counter có ngữ nghĩa tích lũy, không phải một gauge max có thể tăng hoặc giảm do cửa sổ hết hạn. Dùng `rate(max[5m])` sẽ không cho biết “tốc độ request chậm nhất”.

Đối với thời gian trung bình trong mô hình Prometheus tích lũy, dùng phần tăng của tổng thời gian chia phần tăng của số lần đo:

```promql
sum(rate(http_server_requests_seconds_sum{job="payments-api"}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="payments-api"}[5m]))
```

Nếu mục tiêu là percentile gộp trên nhiều replica, dùng histogram có thể tổng hợp. Max, trung bình và percentile trả lời các câu hỏi khác nhau; không dùng một chỉ số để thay thế tùy tiện chỉ số còn lại.

## 10. Dịch vụ ít lưu lượng và ý nghĩa của số 0

Một endpoint quản trị chỉ được gọi vài lần mỗi giờ có thể có max về 0 giữa các lần gọi. Đó có thể là hành vi hết hạn bình thường. Nếu dashboard hiển thị “độ trễ = 0 ms”, người xem dễ hiểu nhầm rằng endpoint vẫn được gọi liên tục và luôn trả lời ngay lập tức.

Nên đặt cạnh max ít nhất một chỉ số về lưu lượng gần đây. Trong mô hình counter tích lũy, có thể kiểm tra:

```promql
increase(http_server_requests_seconds_count{job="payments-api"}[5m])
```

Nếu không có quan sát trong cửa sổ, hiển thị thông tin “không có request” hoặc trạng thái dữ liệu phù hợp thay vì diễn giải max bằng 0 như một kết quả hiệu năng. Khi tổng hợp theo route, phải giữ cùng bộ lọc và nhãn cần thiết ở cả hai biểu đồ.

Cần phân biệt:

- **Max bằng 0:** có thể là giá trị của một cửa sổ phân phối không còn quan sát.
- **Không có series:** có thể meter chưa được tạo, chưa có tổ hợp tag, scrape lỗi, instance đã biến mất hoặc dữ liệu bị lọc.
- **Count không tăng:** trong khoảng đang xét không có quan sát mới hoặc pipeline không cập nhật dữ liệu.
- **Scrape thất bại:** backend không nhận được snapshot mới, khác với việc ứng dụng nhận không request.

Không đặt quy tắc thay mọi giá trị thiếu thành 0 trước khi hiểu nguyên nhân. Việc đó có thể làm sự cố thu thập trông giống như hệ thống phục hồi hoàn toàn.

## 11. Quy trình chẩn đoán max giảm, đứng lâu hoặc khác giữa các nơi

### Trường hợp A: Max giảm dù không restart

1. Xác nhận đây là `Timer` hoặc `DistributionSummary` dùng time-window max.
2. Xem expiry và buffer length đang có hiệu lực.
3. Kiểm tra những quan sát cũ đã ra khỏi vòng giữ hay chưa.
4. Xem lưu lượng mới để phân biệt cửa sổ rỗng với các request nhanh hơn.

Một max giảm có thể là diễn biến bình thường, không phải bằng chứng dữ liệu bị ghi sai.

### Trường hợp B: Max lớn còn hiện quá lâu

1. Kiểm tra thời gian giữ `expiry × bufferLength` theo cấu hình và triển khai registry.
2. Kiểm tra có request chậm mới liên tục ghi lại cùng mức max hay không.
3. Xem truy vấn có dùng `max_over_time` hoặc backend có đang giữ cực đại theo một khoảng bổ sung hay không.
4. Kiểm tra dashboard có đang hiển thị dữ liệu cũ do scrape bị gián đoạn hay không.
5. Đối chiếu thời điểm request thực bằng trace hoặc log nếu cần.

### Trường hợp C: Actuator và dashboard hiển thị khác nhau

1. Xác định Actuator đang truy vấn meter nào và tổ hợp tag nào.
2. Xác định dashboard đang gộp bao nhiêu instance, URI, trạng thái hoặc môi trường.
3. Kiểm tra thời điểm scrape gần nhất và độ trễ publish.
4. Kiểm tra đơn vị: API có thể trả đơn vị khác cách dashboard đang định dạng.
5. Kiểm tra phép tổng hợp và cửa sổ truy vấn.

Hai số được quan sát khác thời điểm hoặc khác phạm vi không cần phải bằng nhau.

### Trường hợp D: Đổi cấu hình nhưng không thấy hiệu lực

1. Xác nhận tên meter trong cấu hình là tên Micrometer, không phải tên đã chuẩn hóa ở Prometheus.
2. Kiểm tra meter đã được đăng ký trước khi chính sách cấu hình được áp dụng hay chưa.
3. Kiểm tra builder, filter và cấu hình ngoài ứng dụng có chồng lấn cùng thuộc tính không.
4. Xác định registry có sử dụng thuộc tính đó cho thành phần đang quan sát không.
5. Xác nhận instance mới đã nhận cấu hình và dashboard không còn trộn dữ liệu với replica cũ.

## 12. Một thí nghiệm quan sát có kiểm soát

Có thể minh họa vòng đời max trong một môi trường phát triển như sau:

1. Tạo một timer nghiệp vụ có tên và tag cố định; cấu hình expiry 10 giây và buffer length 3 để rút ngắn thời gian quan sát.
2. Ghi một tác vụ chậm, sau đó ghi một số tác vụ nhanh hơn.
3. Quan sát max định kỳ qua meter hoặc dữ liệu registry xuất ra. Không chỉ đọc đúng một lần ở cuối.
4. Ngừng ghi nhận tác vụ và tiếp tục quan sát trong thời gian dài hơn vòng giữ cấu hình.
5. Ghi lại thời điểm max còn giữ giá trị chậm, thời điểm giảm và thời điểm về 0 nếu cửa sổ trở nên rỗng.
6. So sánh cùng hiện tượng với snapshot Prometheus: count, sum và bucket tích lũy không nhất thiết giảm cùng max.
7. Đặt một truy vấn lịch sử như `max_over_time` cạnh giá trị max hiện tại để thấy backend có thể còn giữ một sample cũ.

Mục đích của thí nghiệm là quan sát ngữ nghĩa thời gian. Không suy ra cam kết thời điểm reset chính xác đến từng giây từ một lần thử, vì ranh giới bộ đệm, lịch đọc và hoạt động của runtime đều có thể ảnh hưởng thời điểm thấy thay đổi.

Khi thực hiện qua Actuator, chỉ cho phép truy cập endpoint cần thiết từ nguồn được quản lý. Không cần công khai endpoint cấu hình hoặc endpoint quản trị nhạy cảm để xem một timer.

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Expiry là thời gian Prometheus giữ dữ liệu | Expiry thuộc phân phối trong ứng dụng; retention thuộc backend. |
| Scrape một lần làm max bị xóa | Scrape thường đọc snapshot; luân chuyển max theo cơ chế riêng. |
| Max bằng 0 chứng minh request cực nhanh | Cửa sổ có thể không còn quan sát; cần xem lưu lượng. |
| Mọi meter có chữ max đều là time-window max | Phải xác định loại meter và cách triển khai. |
| Đổi registry chỉ đổi giao thức xuất | Registry còn có thể đổi step, temporality và ngữ nghĩa tổng hợp. |
| Giữ max lâu hơn bảo đảm không mất sự kiện | Dữ liệu trong bộ nhớ vẫn có thể mất trước khi được thu thập. |
| Maximum expected value là giới hạn độ trễ request | Đây là tham số phân phối; timeout là chính sách khác. |
| Max lịch sử trên dashboard là request nằm đúng trong query range | Sample có thể giữ cực đại của một request cũ hơn. |
| Tăng buffer length giảm số series | Bộ đệm tác động trạng thái cục bộ; cardinality chủ yếu do meter, nhãn và bucket. |

## 14. Tự kiểm tra cách hiểu

**Một timer có count bằng 500 nhưng max bằng 0. Có chắc timer bị hỏng không?**

Không. Với registry tích lũy, count có thể giữ lịch sử 500 lần đo còn dữ liệu time-window max đã hết hiệu lực. Cần kiểm tra lưu lượng gần đây, expiry và bộ đệm.

**Đổi scrape interval từ 30 giây thành 10 giây có làm vòng giữ max từ ba phút thành một phút không?**

Không tự động. Scrape interval thuộc bộ thu thập. Thời hạn max được điều khiển bởi cấu hình và triển khai phân phối trong ứng dụng, trừ khi có một cấu hình khác chủ động liên kết chúng.

**Nếu expiry tăng gấp đôi, histogram bucket tích lũy của Prometheus có tự quên một request sau thời gian mới không?**

Không. Bucket tích lũy không phải danh sách request có thời gian hết hạn. Muốn quan sát một khoảng gần đây, truy vấn phần tăng của counter trong khoảng đó.

**Có nên dùng time-window max để kiểm tra SLO 99% request dưới 300 ms không?**

Max giúp phát hiện cực trị nhưng không cho biết tỷ lệ request đạt ngưỡng. Cần bucket tại 300 ms và tổng số request trên cùng tập quan sát, hoặc một cơ chế đo SLO tương đương.

**Khi chuyển registry, điều gì cần được ghi lại trong tài liệu vận hành?**

Loại meter, đơn vị, step, expiry, buffer length, các thành phần được xuất, temporality nếu có, lịch thu thập và công thức truy vấn. Những thông tin này giúp đội vận hành hiểu một max tăng hoặc giảm đang nói về khoảng dữ liệu nào.

Một dashboard đáng tin cậy cần mô tả được chuỗi thời gian từ lúc request được ghi nhận đến lúc người vận hành nhìn thấy số liệu. Với Spring Boot Actuator và Micrometer, hiểu expiry, bộ đệm và registry là điều kiện để diễn giải max đúng, thay vì xem nó như một cực đại có ý nghĩa cố định trong mọi hoàn cảnh.