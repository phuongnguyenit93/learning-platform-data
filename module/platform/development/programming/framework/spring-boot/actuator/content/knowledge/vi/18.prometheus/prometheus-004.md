# Hiểu count, sum và bucket của Timer hoặc DistributionSummary

Khi xuất metrics từ Spring Boot Actuator sang Prometheus, một `Timer` hoặc `DistributionSummary` thường không xuất hiện dưới dạng một giá trị duy nhất. Registry có thể tạo các thành phần `_count`, `_sum`, `_bucket` và đôi khi thêm các thành phần khác tùy cấu hình.

Các thành phần này trả lời những câu hỏi khác nhau: có bao nhiêu quan sát, tổng đại lượng đo được là bao nhiêu và các quan sát phân bố ra sao. Đọc nhầm chúng có thể khiến dashboard hiển thị sai đơn vị, tính sai thời gian trung bình hoặc đưa ra percentile không có cơ sở.

Bài học tập trung vào dữ liệu xuất sang Prometheus, đặc biệt là classic histogram. Các registry theo cơ chế khác hoặc native histogram có thể biểu diễn dữ liệu khác với những dòng `_bucket` minh họa ở đây.

## 1. Timer và DistributionSummary đo gì?

`Timer` đo thời lượng và số lần hoạt động được quan sát. Ví dụ: thời gian xử lý HTTP, gọi đối tác hoặc thực thi một bước nghiệp vụ.

`DistributionSummary` đo phân phối của một đại lượng số không phải thời gian. Ví dụ: kích thước payload, số phần tử trong một lô hoặc dung lượng một bản tin.

| Loại meter | Một lần ghi đại diện cho | Count | Sum |
|---|---|---|---|
| `Timer` | Một hoạt động có thời lượng | Số hoạt động được ghi | Tổng thời lượng |
| `DistributionSummary` | Một quan sát số như kích thước payload | Số quan sát được ghi | Tổng các giá trị đã ghi |

Đối với summary đo kích thước payload, count là số payload, không phải số byte. Đối với timer, sum là tổng thời gian của các hoạt động được đo, không phải thời gian đồng hồ mà tiến trình đã chạy.

Tên lớp `DistributionSummary` của Micrometer không bảo đảm metric được xuất dưới kiểu `summary` của Prometheus trong mọi cấu hình. Khi bật histogram, registry có thể xuất cấu trúc histogram với các bucket. Cần đọc cấu hình và output thực tế thay vì suy ra toàn bộ định dạng từ tên lớp Java.

## 2. Ba thành phần cốt lõi

### 2.1. Count: đã ghi bao nhiêu quan sát?

Count tăng theo số lần ghi quan sát hợp lệ. Với một timer được ghi `5` lần, count là `5`, dù mỗi lần kéo dài `10 ms` hay `10 s`.

Trong Prometheus, ví dụ:

```text
checkout_processing_seconds_count{operation="place_order"} 5
```

Hậu tố `_seconds_count` không có nghĩa count mang đơn vị giây. Tên họ metric có đơn vị thời gian, còn giá trị count vẫn là số quan sát.

### 2.2. Sum: tổng đại lượng được đo là bao nhiêu?

Ví dụ:

```text
checkout_processing_seconds_sum{operation="place_order"} 2.82
```

Năm hoạt động đã tiêu tốn tổng cộng `2.82 s` theo thời lượng đo của timer. Từ hai giá trị này có thể tính trung bình:

```text
Trung bình = sum / count
           = 2.82 s / 5
           = 0.564 s
           = 564 ms
```

Đây là trung bình của các quan sát trong phạm vi mà sum và count đang đại diện. Với counter tích lũy từ lúc instance khởi động, phép chia trực tiếp thường là trung bình từ đầu vòng đời meter, không phải trung bình riêng năm phút gần nhất.

### 2.3. Bucket: có bao nhiêu quan sát không vượt một ngưỡng?

Classic histogram sử dụng nhãn `le`, viết tắt của “less than or equal”. Ví dụ:

```text
checkout_processing_seconds_bucket{operation="place_order",le="0.3"} 3
```

Nghĩa là có `3` quan sát nhỏ hơn hoặc bằng `0.3 s`. Nó không có nghĩa ba quan sát nằm trong khoảng từ `0.1 s` đến `0.3 s`, trừ khi đã trừ bucket trước đó.

Mỗi ranh giới bucket tạo một series riêng cho mỗi tổ hợp nhãn. Các ranh giới cụ thể phụ thuộc chính sách phân phối và registry.

## 3. Ví dụ đầy đủ với Timer

Giả sử lần lượt ghi năm thời lượng:

```text
50 ms, 120 ms, 250 ms, 800 ms, 1.600 ms
```

Đổi sang giây:

```text
0.05 s, 0.12 s, 0.25 s, 0.8 s, 1.6 s
```

Tổng:

```text
0.05 + 0.12 + 0.25 + 0.8 + 1.6 = 2.82 s
```

Nếu histogram có các ranh giới `0.1 s`, `0.3 s`, `1 s` và `2 s`, dữ liệu tương ứng là:

| Ranh giới | Các quan sát không vượt ranh giới | Count tích lũy |
|---|---|---:|
| `0.1 s` | `0.05` | 1 |
| `0.3 s` | `0.05`, `0.12`, `0.25` | 3 |
| `1 s` | Thêm `0.8` | 4 |
| `2 s` | Thêm `1.6` | 5 |
| `+Inf` | Mọi quan sát | 5 |

Một phần exposition:

```text
checkout_processing_seconds_bucket{operation="place_order",le="0.1"} 1
checkout_processing_seconds_bucket{operation="place_order",le="0.3"} 3
checkout_processing_seconds_bucket{operation="place_order",le="1.0"} 4
checkout_processing_seconds_bucket{operation="place_order",le="2.0"} 5
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 5
checkout_processing_seconds_count{operation="place_order"} 5
checkout_processing_seconds_sum{operation="place_order"} 2.82
```

Đây là tập ranh giới minh họa. Khi bật tập bucket tự sinh của Micrometer, output có thể chứa nhiều ranh giới hơn.

Không cộng `1 + 3 + 4 + 5 + 5` để tính số request. Vì bucket tích lũy, một quan sát có thể được tính trong nhiều bucket. Count tổng là `5`, cũng được phản ánh bởi bucket `+Inf` của cùng histogram.

Nếu muốn biết số quan sát trong khoảng `(0.1 s, 0.3 s]`, lấy:

```text
bucket(0.3) - bucket(0.1) = 3 - 1 = 2
```

Dấu ngoặc quan trọng: quan sát đúng `0.1 s` đã thuộc bucket dưới và bị loại khi trừ; quan sát đúng `0.3 s` vẫn thuộc khoảng kết quả.

## 4. Ví dụ với DistributionSummary đo payload

Giả sử ghi bốn kích thước payload:

```text
1 KiB, 2 KiB, 3 KiB, 8 KiB
```

Ứng dụng ghi dữ liệu theo byte:

```text
1.024, 2.048, 3.072, 8.192 byte
```

Khi đó:

```text
count = 4
sum   = 14.336 byte
mean  = 14.336 / 4 = 3.584 byte = 3.5 KiB
```

Với meter tên `upload.payload.size` có base unit là byte, tên export thường có dạng:

```text
upload_payload_size_bytes_count 4
upload_payload_size_bytes_sum 14336
upload_payload_size_bytes_bucket{le="1024.0"} 1
upload_payload_size_bytes_bucket{le="4096.0"} 3
upload_payload_size_bytes_bucket{le="8192.0"} 4
upload_payload_size_bytes_bucket{le="+Inf"} 4
```

Nhãn, cách biểu diễn số và toàn bộ danh sách bucket cần được xác nhận từ output thực tế của registry.

Hai lỗi đơn vị thường gặp:

- Đọc `_count = 4` thành `4 byte`, trong khi đó là bốn payload.
- Ghi số `8` nhưng khai báo `baseUnit("bytes")` rồi kỳ vọng registry hiểu là `8 KiB`.

Base unit mô tả đơn vị của giá trị đã ghi; nó không tự đoán đơn vị đầu vào để chuyển đổi. Nếu chọn byte làm đơn vị, mọi nơi ghi số đo phải dùng byte.

## 5. Cấu hình và ghi dữ liệu trong Spring Boot

Dự án cần Spring Boot Actuator và registry Prometheus. Ví dụ dependency Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Công bố endpoint cần thiết theo quyền truy cập quản trị của môi trường:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

Ví dụ tạo hai meter có histogram và ranh giới SLO riêng:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class WorkloadMetrics {
    private final Timer processing;
    private final DistributionSummary payloadSize;

    public WorkloadMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("checkout.processing")
                .description("Time spent processing checkout")
                .tag("operation", "place_order")
                .minimumExpectedValue(Duration.ofMillis(10))
                .maximumExpectedValue(Duration.ofSeconds(2))
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1),
                        Duration.ofSeconds(2))
                .publishPercentileHistogram()
                .register(registry);

        this.payloadSize = DistributionSummary.builder("upload.payload.size")
                .description("Size of an uploaded payload")
                .baseUnit("bytes")
                .minimumExpectedValue(1_024)
                .maximumExpectedValue(8_192)
                .serviceLevelObjectives(1_024, 4_096, 8_192)
                .publishPercentileHistogram()
                .register(registry);
    }

    public void recordProcessing(Duration duration) {
        processing.record(duration);
    }

    public void recordPayload(long byteCount) {
        payloadSize.record(byteCount);
    }
}
```

Ghi trực tiếp `Duration` phù hợp để kiểm tra một phân phối giả lập có kiểm soát. Trong nghiệp vụ thực tế có thể dùng `Timer.record(...)` hoặc `Timer.Sample` để đo thời gian thực thi thay vì tự truyền một thời lượng phỏng đoán.

Builder ở đây chủ động bật histogram. Không phải mọi timer hoặc summary mặc định đều xuất `_bucket`. Count và sum có thể có mặt dù chưa có bucket histogram.

Nếu chính sách phân phối được quản lý trong `application.yml` hoặc `MeterFilter`, nên chọn một nơi chịu trách nhiệm rõ ràng để tránh nhiều lớp cùng đặt SLO và miền kỳ vọng.

## 6. Từ giá trị tích lũy sang tốc độ trong một cửa sổ

Trong Prometheus, count, sum của các quan sát không âm và bucket classic thường là các đại lượng tích lũy trong vòng đời instance. Để xem hành vi gần đây, dùng tốc độ tăng theo cửa sổ thay vì đọc trực tiếp tổng tích lũy.

### 6.1. Số hoạt động mỗi giây

```promql
sum by (operation) (
  rate(checkout_processing_seconds_count{job="checkout-service"}[5m])
)
```

Kết quả có đơn vị hoạt động/giây. Cửa sổ phải có đủ mẫu scrape để ước lượng tốc độ; ngay sau khởi động hoặc khi scrape gián đoạn, dữ liệu có thể chưa đủ.

### 6.2. Tổng thời lượng đo được mỗi giây

```promql
sum by (operation) (
  rate(checkout_processing_seconds_sum{job="checkout-service"}[5m])
)
```

Kết quả có ý nghĩa giây thời lượng xử lý được ghi trên mỗi giây thời gian thực. Nó có thể lớn hơn `1` khi nhiều hoạt động diễn ra đồng thời.

Ví dụ mười request chạy song song trong một giây và mỗi request kéo dài một giây tạo tổng mười giây thời lượng. Đây không phải bằng chứng ứng dụng sử dụng `1.000%` CPU; timer có thể bao gồm thời gian chờ I/O và các công việc chồng lấn.

### 6.3. Thời lượng trung bình gần đây

```promql
sum by (operation) (
  rate(checkout_processing_seconds_sum{job="checkout-service"}[5m])
)
/
sum by (operation) (
  rate(checkout_processing_seconds_count{job="checkout-service"}[5m])
)
```

Đơn vị kết quả là giây/hoạt động. Nhân `1000` nếu dashboard cần mili giây, hoặc để dashboard chuyển đơn vị theo cấu hình hiển thị.

Khi không có hoạt động, mẫu số có thể bằng `0`. Cần hiển thị hoặc xử lý trường hợp không lưu lượng theo chính sách của dashboard/alert; không tự coi thiếu dữ liệu là độ trễ bằng `0`.

Với summary đo byte, phép chia tương tự cho kích thước trung bình trên mỗi quan sát. Tốc độ tăng của `_sum` cho biết số byte được ghi mỗi giây, còn tốc độ tăng của `_count` cho biết số payload mỗi giây.

## 7. Tổng hợp nhiều instance phải có trọng số

Giả sử trong cùng một khoảng thời gian:

| Instance | Số quan sát | Tổng thời gian | Trung bình |
|---|---:|---:|---:|
| A | 100 | 10 s | 100 ms |
| B | 10 | 10 s | 1.000 ms |

Trung bình toàn cụm là:

```text
(10 s + 10 s) / (100 + 10)
= 20 / 110 s
≈ 181.8 ms
```

Lấy trung bình đơn giản của `100 ms` và `1.000 ms` cho `550 ms`, sai vì hai instance có lượng quan sát khác nhau.

Vì vậy hãy cộng sum và count theo cùng phạm vi rồi chia. Khi dùng các counter tích lũy, tính `rate` trên từng series trước khi cộng để xử lý reset của từng instance.

Cũng cần giữ cùng các chiều nhóm ở tử số và mẫu số. Nếu tử số nhóm theo operation nhưng mẫu số chỉ có tổng của toàn dịch vụ, kết quả không còn là thời gian trung bình riêng từng operation như dự định.

## 8. Dùng bucket để đánh giá SLO

Giả sử yêu cầu là “ít nhất 95% checkout hoàn thành không quá 300 ms”. Với bucket `0.3 s`, tỷ lệ đạt ngưỡng có thể tính:

```promql
sum by (operation) (
  rate(checkout_processing_seconds_bucket{
    job="checkout-service",
    le="0.3"
  }[5m])
)
/
sum by (operation) (
  rate(checkout_processing_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Tỷ lệ nằm trong khoảng từ `0` đến `1` khi dữ liệu và phạm vi nhất quán. Với bảng năm quan sát ở trên, tỷ lệ không quá `300 ms` là `3/5 = 60%`.

Tỷ lệ vượt ngưỡng bằng `1 - tỷ lệ đạt ngưỡng`. Điều kiện “không quá” tương ứng với `<=`; nếu yêu cầu nghiệp vụ dùng bất đẳng thức khác, cần chú ý cách ánh xạ sang ranh giới bucket.

Selector `le` phải đúng với cách registry xuất giá trị. Ví dụ `1 s` có thể xuất dưới chuỗi `"1.0"` trong một định dạng; kiểm tra output thật trước khi chép selector.

Nếu histogram không có bucket chính xác tại `300 ms`, không thể đọc chính xác tỷ lệ dưới `300 ms` chỉ bằng một bucket gần đó. Có thể thay đổi ranh giới phục vụ SLO hoặc chấp nhận một phép ước lượng đã được giải thích rõ.

Để lấy tốc độ quan sát trong khoảng `(100 ms, 300 ms]`, trừ tốc độ hai bucket có cùng các nhãn còn lại:

```promql
sum by (operation) (
  rate(checkout_processing_seconds_bucket{
    job="checkout-service", le="0.3"
  }[5m])
)
-
sum by (operation) (
  rate(checkout_processing_seconds_bucket{
    job="checkout-service", le="0.1"
  }[5m])
)
```

Không cộng các bucket tích lũy để tạo một tổng số request mới.

## 9. Dùng histogram để ước lượng percentile

Count và sum đủ để tính trung bình, nhưng không mô tả đầy đủ hình dạng phân phối. Hai tập thời lượng có thể cùng count và sum trong khi một tập có phần đuôi rất chậm.

Với classic histogram, truy vấn p95 có dạng:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(checkout_processing_seconds_bucket{
      job="checkout-service"
    }[5m])
  )
)
```

Giữ nhãn `le` khi tổng hợp là bắt buộc để các ranh giới còn được phân biệt. Giữ `operation` nếu cần một percentile riêng cho từng operation. Dùng bộ lọc dịch vụ, môi trường hoặc job phù hợp để tránh gộp các phân phối không liên quan.

Percentile từ histogram là **ước lượng theo bucket**, không phải việc Prometheus nhận lại từng thời lượng gốc. Với một cửa sổ có đúng các count như bảng minh họa, vị trí 95% nằm trong bucket `(1 s, 2 s]`. Nội suy tuyến tính của classic histogram có thể cho xấp xỉ `1.75 s`:

```text
Vị trí mục tiêu = 0.95 × 5 = 4.75
Bucket dưới có 4 quan sát, bucket trên có 5
Ước lượng = 1 + (4.75 - 4) / (5 - 4) × (2 - 1)
          = 1.75 s
```

Ví dụ nhỏ chỉ minh họa nội suy, không phải lượng dữ liệu đủ để đánh giá p95 trong vận hành. Kết quả phụ thuộc ranh giới bucket và phân bố được giả định bên trong khoảng; histogram không biết chính xác vị trí của mọi quan sát.

Muốn tăng độ phân giải ở vùng quan trọng, đặt thêm bucket hoặc chọn miền phù hợp. Bật nhiều bucket khắp mọi miền có thể tăng chi phí đáng kể mà không cải thiện những quyết định cần đưa ra.

Nếu xuất các percentile tính sẵn ở phía ứng dụng với nhãn `quantile`, không lấy trung bình p95 của các instance để suy ra p95 toàn cụm. Histogram bucket có thể tổng hợp khi ranh giới và ý nghĩa phép đo nhất quán; các quantile tính sẵn không có tính chất cộng tương tự.

## 10. Hiểu bucket +Inf và quan sát ngoài miền

Bucket `+Inf` bao phủ mọi quan sát của histogram. Với cùng bộ nhãn và cùng dữ liệu quan sát, count của nó phải phản ánh tổng count.

Giả sử cận trên hữu hạn là `2 s`, nhưng có thêm một lần xử lý `8 s`:

```text
checkout_processing_seconds_bucket{operation="place_order",le="2.0"} 5
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 6
checkout_processing_seconds_count{operation="place_order"} 6
checkout_processing_seconds_sum{operation="place_order"} 10.82
```

Quan sát `8 s` vẫn được ghi. Miền kỳ vọng hoặc bucket cuối không cắt thời lượng xuống `2 s`.

Tuy nhiên, nếu không có bucket hữu hạn lớn hơn `2 s`, dữ liệu histogram không cho biết quan sát vượt miền là `3 s`, `8 s` hay `30 s`. Khi quantile rơi vào bucket `+Inf`, kết quả bị giới hạn bởi cách hàm xử lý bucket vô hạn và không còn mô tả chính xác phần đuôi vượt miền.

Vì vậy cần kiểm tra thêm tỷ lệ vượt ngưỡng hữu hạn cuối, log hoặc trace cho các hoạt động chậm. Không diễn giải một đường p99 nằm sát cận trên thành bằng chứng rằng không có request vượt cận đó.

So sánh các endpoint ở hai thời điểm khác nhau trong khi hệ thống đang có lưu lượng có thể thấy count lệch nhau. Khi kiểm tra quan hệ giữa count và `+Inf`, dùng cùng phạm vi nhãn và cùng lần đọc hoặc cùng cửa sổ truy vấn.

## 11. Phân biệt count, sum, max và các giá trị suy ra

| Thành phần | Câu hỏi trả lời | Không tự trả lời được |
|---|---|---|
| `_count` | Có bao nhiêu quan sát? | Mỗi quan sát lớn/chậm bao nhiêu? |
| `_sum` | Tổng đại lượng đã ghi là bao nhiêu? | Hình dạng phân phối có phần đuôi ra sao? |
| `_sum / _count` | Trung bình trong phạm vi tương ứng là bao nhiêu? | p95, p99 hoặc giá trị lớn nhất là bao nhiêu? |
| `_bucket{le="x"}` | Bao nhiêu quan sát không vượt `x`? | Giá trị chính xác của từng quan sát trong bucket? |
| `_max` nếu được xuất | Cực đại theo cơ chế cửa sổ của meter | Cực đại vĩnh viễn hoặc một percentile toàn cụm? |
| `histogram_quantile(...)` | Percentile ước lượng từ các bucket | Phân vị chính xác từ dữ liệu thô? |

Không lấy bucket hữu hạn cuối làm max: ranh giới bucket là cấu hình, còn max là kết quả quan sát. Không lấy sum làm độ trễ của “request gần nhất”: đó là tổng của nhiều hoạt động.

## 12. Reset, cửa sổ truy vấn và tính nhất quán

Khi instance khởi động lại, các counter tích lũy của meter có thể bắt đầu lại từ giá trị nhỏ. Đây là reset bình thường, không có nghĩa ứng dụng ghi số request âm.

Dùng `rate` hoặc `increase` trên từng series phù hợp giúp xử lý reset. `increase` có cơ chế ngoại suy theo cửa sổ nên kết quả có thể là số thập phân; không mặc định đó là một bản kiểm đếm nguyên tuyệt đối của mọi sự kiện nghiệp vụ.

Khi rolling deployment thay đổi ranh giới bucket, một số instance có thể xuất tập bucket cũ và những instance khác xuất tập mới. Nếu cộng ngay tất cả, một ranh giới có thể chỉ đại diện cho một phần lưu lượng. Đối chiếu tính nhất quán của bucket và chờ cửa sổ truy vấn ổn định trước khi kết luận percentile thay đổi do hiệu năng.

Bộ tags cũng cần nhất quán về ý nghĩa. Không tổng hợp một timer đo thời gian gọi downstream với một timer đo toàn bộ request chỉ vì hai metric đã bị đổi tên về cùng một chuỗi.

## 13. Chi phí của bucket và cách chọn mức chi tiết

Nếu một histogram có `B` series bucket, đã bao gồm `+Inf`, phần dữ liệu chính thường có khoảng `B + 2` series cho mỗi tổ hợp nhãn: các bucket, count và sum. Các thành phần phụ có thể làm tổng tăng thêm.

Ước lượng đơn giản:

```text
Series ≈ (B + 2) × số tổ hợp nhãn thực tế × số instance
```

Không nhân instance lần nữa nếu số tổ hợp nhãn đã bao gồm toàn bộ target. Không giả định mọi phép kết hợp lý thuyết đều xuất hiện.

Để kiểm soát chi phí:

- Chỉ bật histogram cho các phép đo cần phân phối hoặc percentile.
- Đặt bucket SLO đúng ngưỡng cần đánh giá.
- Chọn miền kỳ vọng phù hợp với đơn vị và đặc điểm tải.
- Giữ tags hữu hạn; tránh request ID, user ID hoặc URL chứa tham số động.
- Đếm bucket và series từ output thật trước khi suy rộng ra toàn cụm.

Nếu chỉ cần vài tỷ lệ SLO cố định, một tập bucket SLO có chủ đích có thể đủ. Nếu cần phân tích p95/p99 linh hoạt, phải giữ độ phân giải phù hợp quanh vùng cần quan sát.

## 14. Bài thực hành

Trong môi trường thử nghiệm, sử dụng hai meter ở ví dụ:

1. Ghi năm thời lượng `50`, `120`, `250`, `800`, `1.600 ms` vào timer.
2. Ghi bốn payload `1.024`, `2.048`, `3.072`, `8.192 byte` vào summary.
3. Đọc `/actuator/prometheus` qua đường quản trị được phép, tìm count, sum và các bucket SLO.
4. Kiểm tra timer có count `5`, sum tương ứng `2.82 s`; summary có count `4`, sum `14.336 byte`.
5. Tính tỷ lệ timer không quá `300 ms` và số quan sát trong khoảng `(100 ms, 300 ms]`.
6. Ghi thêm thời lượng `8 s`, kiểm tra count, sum, bucket hữu hạn cuối và `+Inf`.
7. Đưa dữ liệu vào Prometheus, tạo thêm hoạt động theo thời gian rồi so sánh giá trị tích lũy với `rate` trong một cửa sổ có đủ scrape.
8. Tính trung bình và p95; giải thích vì sao chúng không phải cùng một đại lượng.

Khi so sánh kết quả, dùng cùng instance và bộ tags. Một ứng dụng đã có các quan sát trước đó sẽ không còn đúng các tổng của một lần chạy sạch.

## 15. Tiêu chí hoàn thành

Sau bài học, cần làm được:

- Phân biệt số quan sát với tổng thời gian hoặc tổng dung lượng.
- Đọc đúng đơn vị của Timer và DistributionSummary khi export.
- Giải thích bucket tích lũy, ranh giới `le` và vai trò của `+Inf`.
- Tính trung bình có trọng số từ sum và count của cùng phạm vi.
- Dùng bucket cho tỷ lệ dưới ngưỡng và histogram cho percentile ước lượng.
- Nhận diện ảnh hưởng của reset, cửa sổ truy vấn, tags và ranh giới không đồng nhất.
- Chọn số bucket đủ phục vụ vận hành và kiểm soát chi phí series.

Count và sum cho biết khối lượng cùng giá trị trung bình; bucket bổ sung thông tin phân phối. Khi đọc đúng từng thành phần và tổng hợp đúng phạm vi, metrics mới phản ánh đáng tin cậy cách ứng dụng hoạt động dưới tải.