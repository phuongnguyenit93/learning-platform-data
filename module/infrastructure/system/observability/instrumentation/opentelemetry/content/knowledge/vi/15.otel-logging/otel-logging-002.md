# Timestamp và observed timestamp

Một log record có thể được tạo ra tại một thời điểm nhưng chỉ được hệ thống quan sát nhìn thấy sau đó. Điều này thường xảy ra khi ứng dụng ghi log qua queue bất đồng bộ, agent gom log theo batch, Collector đọc file log cũ hoặc một pipeline bị nghẽn. OpenTelemetry phân biệt hai mốc thời gian để giữ được cả thời điểm sự kiện xảy ra lẫn thời điểm hệ thống thu thập quan sát được sự kiện đó: **Timestamp** và **ObservedTimestamp**.

`Timestamp` mô tả thời điểm sự kiện log thực sự xảy ra theo nguồn phát. `ObservedTimestamp` mô tả thời điểm hệ thống thu thập quan sát thấy log record. Hai giá trị có thể gần nhau, nhưng không nhất thiết trùng nhau. Giữ đúng cả hai giúp điều tra log đến trễ, sắp xếp sự kiện và đo độ trễ của pipeline mà không làm sai thời gian nghiệp vụ.

## 1. Hai mốc thời gian có ý nghĩa khác nhau

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `Timestamp` | Thời điểm sự kiện được ghi nhận là đã xảy ra | Ứng dụng xử lý thanh toán xong lúc 10:00:00.120 |
| `ObservedTimestamp` | Thời điểm thành phần thu thập nhìn thấy log record | Collector đọc được dòng log lúc 10:00:03.450 |

Ví dụ, ứng dụng phát log khi thanh toán hoàn tất lúc 10:00:00.120. Logback đưa record vào appender bất đồng bộ; queue bị chậm và Collector chỉ đọc được record sau hơn ba giây. Khi đó:

- `Timestamp` vẫn là 10:00:00.120, vì đó là thời điểm sự kiện thanh toán xảy ra.
- `ObservedTimestamp` là 10:00:03.450, vì đó là lúc pipeline quan sát được record.

Nếu thay `Timestamp` bằng thời điểm Collector đọc file, dashboard sẽ thể hiện sự kiện thanh toán xảy ra muộn hơn thực tế. Nếu chỉ giữ `Timestamp`, ta có thể mất thông tin về thời gian chờ trong quá trình thu thập. Hai trường bổ sung cho nhau.

```mermaid
sequenceDiagram
    participant A as Spring Boot application
    participant Q as Async appender / queue
    participant C as Collector
    participant B as Log backend
    A->>A: Sự kiện xảy ra, Timestamp = t1
    A->>Q: Ghi log record
    Note over Q: Record chờ trong queue
    Q->>C: Record được chuyển đến Collector
    Note over C: ObservedTimestamp = t2
    C->>B: Export log với cả hai mốc
```

## 2. Timestamp là event time

`Timestamp` trả lời câu hỏi: “Sự kiện được mô tả trong log đã xảy ra khi nào?” Giá trị này thường đến từ ứng dụng hoặc từ timestamp được parse trong log gốc.

Ví dụ:

- Một đơn hàng được tạo lúc nào?
- Một giao dịch chuyển sang trạng thái `FAILED` lúc nào?
- Một request bắt đầu hoặc hoàn tất lúc nào?
- Một batch job ghi nhận checkpoint lúc nào?

Với log ứng dụng, event time thường được lấy từ đồng hồ hệ thống tại nơi sự kiện xảy ra. Với log file cũ, event time có thể được trích từ timestamp nằm trong từng dòng log. Với message được xử lý trễ, event time có thể là thời điểm producer tạo sự kiện, trong khi consumer chỉ xử lý sau đó.

Không nên tự động thay timestamp nguồn bằng thời điểm log được flush hoặc export. Việc flush có thể xảy ra sau sự kiện do buffering, batch hoặc backpressure. Nếu cần thời điểm flush/ingest để đo pipeline, hãy giữ nó ở `ObservedTimestamp` hoặc một trường telemetry riêng phù hợp.

## 3. ObservedTimestamp là observation time

`ObservedTimestamp` trả lời câu hỏi: “Hệ thống thu thập đã nhìn thấy log record khi nào?” Điểm quan sát phụ thuộc đường đi của log:

- Với log được gửi trực tiếp qua OpenTelemetry Logs SDK, observation time thường được ghi nhận khi SDK tiếp nhận/phát log record.
- Với log file được Collector tail, observation time thường là lúc receiver đọc được record từ file.
- Với log đi qua agent hoặc queue, observation time có thể phản ánh thời điểm thành phần collection tương ứng nhận record.

Vì pipeline có nhiều tầng, cần xác định rõ thành phần nào tạo giá trị observed timestamp trong triển khai thực tế. Không mặc định nó luôn là thời điểm backend lưu dữ liệu hoặc thời điểm truy vấn nhìn thấy log.

Observed time đặc biệt hữu ích khi điều tra:

- Log bị trễ do queue hoặc appender bất đồng bộ.
- File log được đọc lại sau khi Collector khởi động lại.
- Dữ liệu được replay hoặc backfill từ nguồn lưu trữ.
- Pipeline bị nghẽn, retry hoặc batch quá lớn.
- Sự kiện từ nhiều máy đến backend không theo thứ tự event time.

## 4. Khi thiếu Timestamp thì dùng mốc nào?

Trong mô hình dữ liệu log OpenTelemetry, cả hai trường có thể không có mặt nếu nguồn không cung cấp. Khi `Timestamp` không có, `ObservedTimestamp` là mốc thay thế được khuyến nghị để hiển thị và sắp xếp log. Vì vậy, hệ thống thu thập nên cung cấp observed timestamp khi có thể xác định thời điểm nhận record.

Quy tắc thực hành:

1. Nếu nguồn biết thời điểm sự kiện, giữ nó trong `Timestamp`.
2. Ghi `ObservedTimestamp` tại điểm collection có thể xác định rõ thời điểm quan sát.
3. Nếu không biết event time, không bịa một timestamp lịch sử; dùng observed time làm mốc hiển thị.
4. Không ghi cùng một giá trị vào cả hai trường chỉ để lấp chỗ trống nếu hai mốc thực tế khác nhau.
5. Khi chuyển đổi từ định dạng log cũ, parse timestamp nguồn nếu có timezone và định dạng rõ ràng; nếu parse thất bại, giữ lại nội dung log và dùng observation time theo khả năng của receiver.

Một số backend có thể chỉ hiển thị một timestamp chính. Thông thường, event timestamp được ưu tiên nếu tồn tại; nếu không, observed timestamp được dùng làm fallback. Cách hiển thị cụ thể vẫn phụ thuộc backend và cấu hình ingest.

## 5. Định dạng thời gian và độ chính xác

Trong OpenTelemetry Log Data Model, hai trường thời gian được biểu diễn theo Unix epoch nanoseconds: số nanosecond kể từ `1970-01-01T00:00:00Z`. Đây là biểu diễn số, không phải chuỗi thời gian có timezone.

Trong Java, `java.time.Instant` là kiểu phù hợp để biểu diễn một thời điểm tuyệt đối:

```java
Instant eventTime = Instant.now();
long epochSeconds = eventTime.getEpochSecond();
int nanoAdjustment = eventTime.getNano();
```

`Instant` lưu giây và phần nanosecond, tránh nhập nhằng múi giờ. Nếu chuyển qua chuỗi để đọc hoặc debug, dùng ISO-8601 có hậu tố `Z` hoặc offset rõ ràng. Ví dụ:

```text
2026-12-05T08:15:30.123456789Z
```

Không nhầm epoch milliseconds với epoch nanoseconds. Một giá trị mili giây được diễn giải như nanosecond sẽ làm thời gian rơi về gần năm 1970; ngược lại, nhân nanosecond thêm một triệu có thể gây tràn số. Dùng API chuyển đổi có đơn vị rõ ràng của SDK và kiểm tra đúng đơn vị tại ranh giới OTLP.

Độ chính xác biểu diễn nanosecond không có nghĩa đồng hồ hệ điều hành hoặc phần cứng thật sự chính xác đến nanosecond. Độ phân giải đồng hồ và sai số đồng bộ có thể lớn hơn nhiều.

## 6. Đặt event timestamp trong Java Logs API

Khi mã ứng dụng tạo log record trực tiếp qua OpenTelemetry Logs API, có thể đặt timestamp sự kiện đã biết bằng API của phiên bản đang dùng. Ví dụ minh họa với `Instant`:

```java
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.api.common.AttributeKey;

import java.time.Instant;
import java.util.concurrent.TimeUnit;

public void recordPaymentCompleted(
        Logger logger,
        Instant paymentCompletedAt,
        String paymentId) {

    logger.logRecordBuilder()
            .setTimestamp(paymentCompletedAt.toEpochMilli(), TimeUnit.MILLISECONDS)
            .setSeverity(Severity.INFO)
            .setBody("Payment completed")
            .setAttribute(
                    AttributeKey.stringKey("payment.id"), paymentId)
            .emit();
}
```

Ví dụ dùng `setTimestamp` để cung cấp event time. Tên overload và khả năng đặt trực tiếp observed timestamp có thể phụ thuộc phiên bản Logs API; trong nhiều pipeline, SDK hoặc receiver chịu trách nhiệm ghi nhận observation time. Kiểm tra API của dependency đang sử dụng thay vì tự đặt timestamp bằng cách sửa OTLP payload sau khi phát.

Trong ứng dụng dùng SLF4J/Logback/Log4j, log bridge hoặc appender OpenTelemetry có thể chuyển log framework thành OpenTelemetry LogRecord. Khi đó, timestamp thường được lấy từ timestamp của logging event. Nếu dùng appender bất đồng bộ, xác định timestamp được chụp lúc tạo logging event hay lúc appender xử lý record; thiết kế đúng cần giữ event time ban đầu.

## 7. Log file, agent và Collector

Một tình huống phổ biến là ứng dụng Spring Boot ghi log JSON vào file và Collector dùng filelog receiver để đọc. Mỗi dòng có thể chứa timestamp do ứng dụng tạo:

```json
{
  "timestamp": "2026-12-05T08:15:30.123Z",
  "level": "INFO",
  "message": "Payment completed",
  "payment_id": "p-123"
}
```

Receiver/parser có thể chuyển trường `timestamp` thành log record `Timestamp`. Thời điểm Collector đọc dòng log được dùng làm `ObservedTimestamp` theo khả năng và cấu hình của receiver. Nếu Collector khởi động lại và đọc các dòng cũ, hai thời điểm có thể cách nhau nhiều phút hoặc nhiều giờ.

Khi cấu hình parsing:

- Khai báo rõ field nào là event timestamp.
- Khai báo timezone nếu chuỗi nguồn không có offset; tránh giả định mọi log đều UTC.
- Giữ nguyên timestamp nguồn khi parse thành công.
- Kiểm tra hành vi khi timestamp thiếu hoặc sai định dạng.
- Không parse một trường nghiệp vụ như `created_at` thành timestamp log nếu nó không phải thời điểm của sự kiện được ghi.

Không phải mọi receiver hoặc parser đều tự động ánh xạ đúng trường thời gian. Cần xác minh cấu hình pipeline bằng một record thử có event time cũ hơn thời điểm hiện tại.

## 8. Log đến trễ và thứ tự sự kiện

Thời điểm log đến backend không nhất thiết là thứ tự sự kiện xảy ra. Một số nguyên nhân phổ biến:

- Async appender gom log trong queue rồi mới ghi hoặc gửi.
- Thread pool xử lý callback theo thứ tự khác nhau.
- Collector batch và retry khi exporter/backend chậm.
- Filelog receiver đọc lại nội dung cũ sau restart.
- Message broker giao message trễ hoặc consumer xử lý song song.
- Đồng hồ giữa các máy không đồng bộ.

Vì vậy, khi dựng timeline, event time thường là mốc chính để hiểu trình tự nghiệp vụ. Observed time giúp nhận ra record nào đến muộn. Nếu chỉ sắp xếp theo observed time, một log cũ được replay có thể xuất hiện như sự kiện mới nhất dù nghiệp vụ đã xảy ra từ trước.

Với nhiều event có cùng timestamp hoặc độ phân giải đồng hồ thấp, timestamp không đủ để suy ra thứ tự nhân quả tuyệt đối. Dùng trace/span context, sequence number hoặc metadata nghiệp vụ phù hợp để xác định quan hệ khi cần. Không dựa vào thứ tự dòng log ở backend như bằng chứng duy nhất về thứ tự thực thi.

## 9. Clock skew và đo độ trễ thu thập

Có thể tính chênh lệch gần đúng giữa observed time và event time:

\[
\text{observation delay} = \text{ObservedTimestamp} - \text{Timestamp}
\]

Ví dụ, event time là 10:00:00.120 và observed time là 10:00:03.450, chênh lệch là khoảng 3,33 giây. Đây có thể là thời gian record nằm trong appender/queue hoặc pipeline trước khi được quan sát.

Tuy nhiên, phép trừ chỉ có ý nghĩa khi đồng hồ tạo hai timestamp đủ đồng bộ. Nếu ứng dụng chạy trên máy có clock nhanh hơn Collector 2 giây, kết quả có thể âm dù log không thực sự đến trước khi xảy ra. Nếu Collector và ứng dụng dùng NTP/PTP với sai số đáng kể, cần xem độ lệch đồng hồ trước khi kết luận pipeline có vấn đề.

Các lưu ý:

- Đồng bộ đồng hồ giữa node bằng NTP hoặc PTP theo tiêu chuẩn vận hành của hệ thống.
- Đo duration trong cùng tiến trình bằng đồng hồ đơn điệu như `System.nanoTime()`, không lấy hiệu hai wall-clock timestamp làm phép đo duration chính xác.
- Không dùng `ObservedTimestamp - Timestamp` như latency nghiệp vụ nếu hai mốc thuộc các đồng hồ hoặc điểm quan sát khác nhau.
- Theo dõi phân bố độ trễ ingest theo nguồn và theo Collector để phát hiện queue/backpressure.

## 10. Timestamp của log và timestamp của trace

Log record có thể mang trace ID và span ID để liên kết với trace. Tuy nhiên, timestamp của log và thời điểm bắt đầu/kết thúc span là những thông tin khác nhau:

- Span có thời điểm bắt đầu và thời lượng thao tác.
- Log `Timestamp` ghi thời điểm sự kiện cụ thể trong thao tác.
- Log `ObservedTimestamp` ghi thời điểm pipeline quan sát log.

Ví dụ, span `payment.authorize` kéo dài 500 ms. Bên trong span có log `authorization.requested` tại thời điểm bắt đầu và log `authorization.approved` gần thời điểm kết thúc. Nếu log thứ hai bị appender giữ trong queue một giây, `Timestamp` vẫn nằm trong khoảng span nhưng `ObservedTimestamp` có thể nằm sau khi span đã kết thúc.

Không ghi đè log timestamp bằng span start time hoặc span end time. Hãy giữ thời điểm riêng của từng event và dùng trace context để liên kết record với span tương ứng.

## 11. Timestamp trong Collector và backend

Pipeline có thể gồm receiver, processor và exporter. Một processor có thể parse timestamp từ body/attribute, chuẩn hóa hoặc thay đổi timestamp theo cấu hình. Mỗi lần thay đổi cần có mục đích rõ ràng:

- Parse timestamp từ log gốc khi đó là event time đáng tin cậy.
- Chuẩn hóa timezone và định dạng về một thời điểm tuyệt đối.
- Giữ observed timestamp để phân tích thời gian collection.
- Tránh processor vô tình thay event timestamp bằng thời điểm xử lý batch.
- Tránh ghi timestamp vào attribute dạng chuỗi rồi để backend hiểu nhầm đó là timestamp chính.

Backend có thể hiển thị `Timestamp` nếu có, hoặc dùng `ObservedTimestamp` khi event timestamp không tồn tại. Một số backend lưu thêm ingestion timestamp riêng. Không mặc định ingestion timestamp của backend chính là `ObservedTimestamp` trong OpenTelemetry; hãy kiểm tra mapping cụ thể.

## 12. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng thời điểm Collector đọc log làm event time | Sự kiện lịch sử bị hiển thị như vừa xảy ra | Parse và giữ timestamp gốc trong `Timestamp` |
| Bỏ `ObservedTimestamp` | Khó phát hiện log đến trễ hoặc pipeline bị nghẽn | Ghi nhận observation time tại điểm collection |
| Gán cùng một giá trị cho cả hai trường dù có queue delay | Mất thông tin về độ trễ thu thập | Giữ event time và observation time độc lập |
| Nhầm milliseconds với nanoseconds | Log xuất hiện sai thời điểm, thường rơi về epoch hoặc năm xa | Dùng API có đơn vị rõ ràng và kiểm tra payload |
| Parse timestamp không có timezone theo timezone máy Collector | Cùng log có thể bị diễn giải khác nhau ở các môi trường | Định nghĩa timezone nguồn hoặc yêu cầu offset rõ ràng |
| Sắp xếp log chỉ theo observed time | Replay và batch làm sai thứ tự sự kiện | Ưu tiên event time; dùng trace/sequence để xác định quan hệ |
| Clock skew giữa application và Collector | Observation delay âm hoặc sai lệch | Đồng bộ clock và đánh giá sai số trước khi tính delay |
| Processor ghi đè event timestamp | Mất thời điểm nghiệp vụ ban đầu | Review transform và kiểm tra record trước/sau processor |
| Cho rằng backend ingest time là ObservedTimestamp | Diễn giải sai điểm đo của pipeline | Kiểm tra mapping receiver, Collector và backend |

## 13. Kiểm thử Timestamp và ObservedTimestamp

Một kiểm thử hữu ích cần tạo log record có event time khác thời điểm thu thập:

1. Tạo record với `Timestamp` cố định trong quá khứ, ví dụ trước hiện tại 5 giây.
2. Gửi record qua Logs SDK hoặc receiver thử nghiệm.
3. Xác nhận `ObservedTimestamp` được gán ở điểm quan sát theo pipeline.
4. Kiểm tra cả hai trường được giữ qua processor và OTLP exporter.
5. Xác nhận backend hiển thị theo event time khi có, đồng thời vẫn có thể truy vấn observation time nếu cần.
6. Lặp lại với timestamp thiếu, sai định dạng và có timezone offset khác UTC.
7. Kiểm tra log đến không theo thứ tự và trường hợp replay file cũ.

Không chỉ kiểm tra chuỗi thời gian trên giao diện. Nếu có thể, kiểm tra OTLP LogRecord trước và sau Collector để biết chính xác processor nào thay đổi trường thời gian.

## Checklist triển khai

- [ ] `Timestamp` biểu diễn thời điểm sự kiện thực sự xảy ra.
- [ ] `ObservedTimestamp` biểu diễn thời điểm thành phần collection nhìn thấy record.
- [ ] Giữ timestamp nguồn khi parse log file hoặc chuyển log framework.
- [ ] Khi không có event time, dùng observed time làm fallback hiển thị theo mô hình dữ liệu.
- [ ] Dùng Unix epoch nanoseconds đúng đơn vị ở ranh giới OTLP.
- [ ] Dùng `Instant` hoặc định dạng ISO-8601 có timezone rõ ràng trong Java/log source.
- [ ] Không nhầm observed time với backend ingestion time nếu pipeline định nghĩa khác.
- [ ] Kiểm soát timezone và đồng bộ đồng hồ giữa các node.
- [ ] Không suy ra thứ tự nhân quả chỉ từ timestamp hoặc thứ tự ingest.
- [ ] Kiểm tra processor không ghi đè event timestamp ngoài chủ đích.
- [ ] Kiểm thử log trễ, replay, timestamp thiếu và timestamp sai định dạng.

`Timestamp` giữ lại thời điểm nghiệp vụ của sự kiện; `ObservedTimestamp` cho biết khi nào pipeline thu thập nhìn thấy record. Khi lưu đúng cả hai, ứng dụng Java/Spring Boot có thể hiển thị timeline theo thời gian sự kiện và đồng thời đo được độ trễ quan sát. Điều này đặc biệt quan trọng với logging bất đồng bộ, Collector đọc file, batch/replay và các hệ thống phân tán có nhiều đồng hồ.
