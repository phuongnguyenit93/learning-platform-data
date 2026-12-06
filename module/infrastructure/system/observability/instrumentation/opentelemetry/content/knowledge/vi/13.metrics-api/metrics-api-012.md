# Yêu cầu callback nhanh, an toàn và không gây lỗi ứng dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách callback của asynchronous instruments được gọi trong quá trình thu thập metrics.
- Phân biệt callback metric với xử lý nghiệp vụ, background job và listener của ứng dụng.
- Thiết kế callback ngắn, không chặn, an toàn khi truy cập trạng thái dùng chung.
- Chọn ObservableGauge, ObservableCounter hoặc ObservableUpDownCounter theo ngữ nghĩa dữ liệu.
- Tránh I/O, truy vấn mạng, khóa lâu, tính toán nặng và cardinality cao trong callback.
- Xử lý lỗi khi đọc snapshot mà không làm gián đoạn request hoặc pipeline metrics.
- Quản lý vòng đời đăng ký callback trong ứng dụng Java/Spring Boot.
- Kiểm thử callback, dữ liệu đo và hành vi khi nguồn trạng thái không sẵn sàng.

## 1. Callback trong Metrics API là gì?

OpenTelemetry Metrics API có hai nhóm instrument chính:

- **Synchronous instruments:** ứng dụng ghi measurement ngay tại điểm xảy ra sự kiện hoặc thao tác, ví dụ tăng số request, cộng số byte hoặc ghi thời gian xử lý.
- **Asynchronous instruments:** ứng dụng đăng ký callback để SDK đọc một giá trị tại thời điểm thu thập metrics, ví dụ độ sâu hàng đợi, số kết nối hiện tại hoặc dung lượng bộ nhớ đang sử dụng.

Callback là hàm được đăng ký cùng một asynchronous instrument. Khi MetricReader yêu cầu thu thập dữ liệu, SDK gọi callback để instrument ghi một hoặc nhiều measurement vào đối tượng measurement được cung cấp.

Ví dụ, ứng dụng cần quan sát số message đang chờ trong hàng đợi. Thay vì ghi lại giá trị mỗi khi queue thay đổi, ứng dụng có thể duy trì một snapshot an toàn trong bộ nhớ. Callback đọc snapshot đó và ghi giá trị hiện tại khi SDK thu thập metrics.

~~~text
Sự kiện ứng dụng
  |
  | cập nhật trạng thái trong bộ nhớ
  v
Snapshot an toàn
  |
  | callback đọc snapshot
  v
Observable instrument
  |
  | MetricReader thu thập
  v
Metric pipeline -> Exporter -> Collector
~~~

Callback phục vụ việc quan sát trạng thái. Nó không phải nơi thực hiện công việc nghiệp vụ, không phải cơ chế lên lịch tác vụ và không nên trở thành điểm phụ thuộc của luồng request.

## 2. Callback chạy khi nào?

Callback được SDK gọi trong quá trình collection của metrics. Collection có thể được kích hoạt bởi PeriodicMetricReader theo lịch, hoặc bởi reader khác trong kiểm thử và tích hợp. Vì vậy, callback thường chạy theo nhịp thu thập metrics, không phải mỗi khi ứng dụng cập nhật trạng thái.

Không nên giả định:

- Callback được gọi chính xác mỗi giây hoặc theo một chu kỳ tuyệt đối.
- Callback luôn chạy trên một thread cố định.
- Callback chạy trên thread xử lý request.
- Callback được gọi ngay sau mỗi thay đổi trạng thái.
- Hai lần callback luôn cách nhau một khoảng thời gian cố định.

Hãy xem callback là một phần của quá trình collection. Nó cần hoàn thành nhanh để không kéo dài thời gian thu thập và ảnh hưởng các instrument khác.

Nếu cần phản ánh mọi sự kiện xảy ra, chẳng hạn số request được xử lý hoặc tổng số byte đã gửi, hãy dùng synchronous Counter hoặc Histogram tại điểm phát sinh sự kiện. Callback phù hợp với việc đọc trạng thái hiện tại hoặc một giá trị tích lũy được duy trì sẵn.

## 3. Vì sao callback phải nhanh và không chặn?

Callback được gọi trong đường thu thập metrics. Một callback chậm có thể kéo dài collection, làm trễ export và ảnh hưởng dữ liệu của các instrument khác trong cùng pipeline. Nếu callback chờ một dịch vụ bên ngoài hoặc giữ khóa lâu, hệ thống observability có thể trở thành nguồn gây tải cho chính ứng dụng.

Các thao tác nên tránh:

- Gọi HTTP, gRPC hoặc truy vấn dịch vụ từ xa.
- Truy vấn database hoặc gọi repository để lấy số liệu.
- Chờ Future, CompletableFuture hoặc semaphore.
- Dùng Thread.sleep hoặc chờ điều kiện.
- Giữ synchronized lock lâu hoặc chờ lock có thể bị tranh chấp.
- Duyệt cấu trúc dữ liệu lớn để tính tổng mỗi lần collection.
- Đọc file hoặc gọi hệ thống tệp.
- Thực hiện serialization hoặc xử lý dữ liệu nặng.
- Khởi tạo kết nối, client hoặc thread mới.

Ví dụ không nên làm:

~~~java
meter.gaugeBuilder("app.queue.depth")
    .ofLongs()
    .buildWithCallback(measurement -> {
        // Không nên truy vấn database trong callback.
        long depth = queueRepository.countPendingMessages();
        measurement.record(depth);
    });
~~~

Truy vấn database có thể chậm, timeout hoặc tranh chấp connection pool. Callback bị chậm khiến collection bị kéo dài; nếu database gặp sự cố, telemetry cũng có thể bị ảnh hưởng đúng lúc hệ thống đang cần quan sát.

Thay vào đó, cập nhật snapshot khi trạng thái nghiệp vụ thay đổi rồi để callback chỉ đọc giá trị đã có:

~~~java
private final AtomicLong pendingMessages = new AtomicLong();

public void onMessageEnqueued() {
    pendingMessages.incrementAndGet();
}

public void onMessageDequeued() {
    pendingMessages.decrementAndGet();
}

private void recordQueueDepth(ObservableLongMeasurement measurement) {
    measurement.record(pendingMessages.get());
}
~~~

Đây là ví dụ rút gọn. Trong ứng dụng thực tế, cần bảo đảm các điểm tăng/giảm tương ứng với thay đổi queue thật và không làm bộ đếm âm khi thao tác bị retry hoặc hủy.

## 4. Chọn đúng loại asynchronous instrument

Callback có thể gắn với các loại observable instrument khác nhau. Chọn instrument theo ý nghĩa dữ liệu, không chỉ theo cách lấy giá trị.

| Instrument | Ý nghĩa | Ví dụ |
|---|---|---|
| ObservableGauge | Giá trị có thể tăng hoặc giảm, được quan sát tại thời điểm collection | Queue depth, heap đang sử dụng |
| ObservableCounter | Giá trị tích lũy đơn điệu, không giảm | Tổng số lần hoàn tất từ bộ đếm tích lũy |
| ObservableUpDownCounter | Giá trị tích lũy có thể tăng và giảm | Số kết nối đang mở nếu được duy trì như bộ đếm |

Một số hướng dẫn lựa chọn:

- Dùng ObservableGauge khi cần chụp giá trị hiện tại, ví dụ số job đang chờ.
- Dùng Counter đồng bộ khi muốn đếm sự kiện xảy ra ngay tại nơi sự kiện phát sinh.
- Dùng ObservableCounter khi ứng dụng đã có sẵn một bộ đếm tích lũy đơn điệu và muốn đọc snapshot của nó.
- Dùng ObservableUpDownCounter khi có một bộ đếm tích lũy có thể tăng và giảm được duy trì sẵn.

Không dùng ObservableCounter cho queue depth vì queue depth có thể giảm. Không dùng callback để đếm từng sự kiện nếu có thể ghi Counter đồng bộ tại điểm sự kiện xảy ra.

## 5. Callback phải đọc snapshot an toàn

Callback có thể được gọi trong khi ứng dụng đồng thời cập nhật trạng thái. Vì vậy, nguồn dữ liệu cần có cơ chế đồng bộ phù hợp.

Các lựa chọn thường dùng:

- AtomicLong hoặc AtomicInteger cho một giá trị đơn.
- LongAdder cho bộ đếm có nhiều luồng cập nhật khi cần throughput cao; cần hiểu rằng sum() là snapshot tổng hợp và không phải một giao dịch nguyên tử với nhiều biến khác.
- Immutable snapshot được thay thế nguyên tử khi có bản cập nhật mới.
- Cấu trúc concurrent khi cần nhiều khóa dữ liệu và đã kiểm soát cardinality.

Không nên đọc nhiều trường mutable riêng lẻ rồi giả định chúng tạo thành một snapshot nhất quán. Nếu cần đọc một nhóm giá trị có quan hệ, hãy tạo một immutable snapshot và thay thế nó bằng một thao tác atomic.

Ví dụ dùng immutable snapshot:

~~~java
import java.util.concurrent.atomic.AtomicReference;

public record QueueSnapshot(long depth, long capacity) {}

public final class QueueState {
    private final AtomicReference<QueueSnapshot> snapshot =
        new AtomicReference<>(new QueueSnapshot(0, 1000));

    public void update(long depth, long capacity) {
        snapshot.set(new QueueSnapshot(depth, capacity));
    }

    public QueueSnapshot currentSnapshot() {
        return snapshot.get();
    }
}
~~~

Callback chỉ đọc một tham chiếu:

~~~java
QueueSnapshot current = queueState.currentSnapshot();
measurement.record(
    current.depth(),
    Attributes.of(
        AttributeKey.stringKey("queue.name"), "orders"
    )
);
~~~

Vì snapshot là immutable, callback không quan sát một nửa trạng thái cũ và một nửa trạng thái mới. AtomicReference giúp việc thay snapshot có thể thực hiện nhanh mà không phải giữ khóa trong callback.

## 6. Ví dụ ObservableGauge trong Java

Ví dụ sau đăng ký một gauge để đọc độ sâu hàng đợi. Ứng dụng cập nhật AtomicLong khi enqueue/dequeue; callback chỉ lấy giá trị hiện tại và ghi measurement.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongGauge;
import io.opentelemetry.api.metrics.ObservableLongMeasurement;

import java.util.concurrent.atomic.AtomicLong;

public final class QueueMetrics implements AutoCloseable {
    private static final AttributeKey<String> QUEUE_NAME =
        AttributeKey.stringKey("queue.name");

    private static final Attributes QUEUE_ATTRIBUTES =
        Attributes.of(QUEUE_NAME, "orders");

    private final AtomicLong queueDepth = new AtomicLong();
    private final ObservableLongGauge queueDepthGauge;

    public QueueMetrics(Meter meter) {
        this.queueDepthGauge = meter
            .gaugeBuilder("app.queue.depth")
            .ofLongs()
            .setDescription("Current number of messages waiting in the queue")
            .setUnit("{item}")
            .buildWithCallback(this::recordQueueDepth);
    }

    public void onEnqueued() {
        queueDepth.incrementAndGet();
    }

    public void onDequeued() {
        queueDepth.updateAndGet(current -> Math.max(0, current - 1));
    }

    private void recordQueueDepth(ObservableLongMeasurement measurement) {
        measurement.record(queueDepth.get(), QUEUE_ATTRIBUTES);
    }

    @Override
    public void close() {
        queueDepthGauge.close();
    }
}
~~~

Callback không truy vấn queue hoặc database; nó chỉ đọc một AtomicLong và ghi một measurement với Attributes đã chuẩn bị sẵn. Các thuộc tính có giá trị ổn định, không chứa message ID hoặc request ID.

Trong ứng dụng thực tế, onEnqueued và onDequeued phải được gọi tại các điểm cập nhật queue thật. Nếu queue có nhiều consumer hoặc có thao tác requeue, cần xác định chính xác thời điểm tăng/giảm để tránh đếm trùng.

ObservableGauge phù hợp vì queue depth là giá trị hiện tại có thể tăng hoặc giảm. Nếu cần đếm tổng số message đã nhận, hãy dùng Counter riêng tại điểm nhận message.

## 7. Giữ callback đơn giản và tránh tính toán lặp

Một callback nên có số thao tác nhỏ và chi phí gần như cố định. Hãy chuẩn bị trước những gì không thay đổi:

- AttributeKey và Attributes có giá trị cố định.
- Tên instrument, description và unit.
- Các tham chiếu đến snapshot hoặc bộ đếm.
- Hàm đọc trạng thái có chi phí thấp.

Không tạo một Attributes mới với nhiều trường động ở mỗi lần callback nếu có thể tái sử dụng Attributes bất biến. Không tạo danh sách lớn, map tạm hoặc chuỗi chẩn đoán chỉ để ghi một giá trị.

Ví dụ tốt:

~~~java
private static final Attributes ATTRIBUTES =
    Attributes.of(
        AttributeKey.stringKey("pool.name"), "primary"
    );

private void recordActiveConnections(
        ObservableLongMeasurement measurement) {
    measurement.record(activeConnections.get(), ATTRIBUTES);
}
~~~

Nếu có nhiều pool cố định, có thể ghi một measurement cho mỗi pool với một bộ Attributes ổn định. Nếu pool hoặc tenant được tạo động với số lượng không giới hạn, không đưa mỗi ID vào attribute; hãy chọn một tập nhãn được kiểm soát.

## 8. Cardinality và dữ liệu không nên đưa vào attributes

Mỗi tổ hợp attribute có thể tạo một time series riêng. Nếu callback ghi thuộc tính thay đổi theo từng request, user hoặc message, số time series có thể tăng rất nhanh.

Không dùng các giá trị sau làm metric attributes:

- request ID, trace ID hoặc span ID.
- user ID, email hoặc số điện thoại.
- order ID, payment ID hoặc message ID.
- URL đầy đủ có query string.
- exception message hoặc stack trace.
- dữ liệu tự do do người dùng gửi.

Ưu tiên các giá trị có tập hữu hạn và ổn định như:

- queue.name = orders hoặc notifications.
- pool.name = primary hoặc reporting.
- operation.type = read hoặc write.
- result = success hoặc failure, nếu phù hợp với semantics của metric.

Không tạo một callback riêng cho từng request hoặc từng message. Callback thuộc vòng đời của instrument, không thuộc vòng đời của một thao tác nghiệp vụ.

## 9. Callback không được làm thay đổi hành vi ứng dụng

Callback chỉ thu thập dữ liệu quan sát. Nếu callback lỗi, request đang xử lý, message consumer hoặc nghiệp vụ thanh toán không được phụ thuộc vào kết quả đó.

Các nguyên tắc:

- Không gọi callback trực tiếp từ luồng nghiệp vụ như một bước bắt buộc trước khi trả response.
- Không dùng kết quả metric để quyết định quyền truy cập hoặc tính hợp lệ của giao dịch.
- Không để lỗi đọc snapshot làm request thất bại.
- Không giữ khóa nghiệp vụ trong lúc ghi measurement.
- Không gọi exporter hoặc tự gửi OTLP từ callback.
- Không khởi chạy background task mới mỗi lần callback được gọi.

SDK thực hiện callback trong quá trình collection và có thể ghi nhận lỗi callback theo cơ chế của implementation. Tuy nhiên, không nên dựa vào chi tiết xử lý lỗi của một phiên bản SDK để bảo vệ nghiệp vụ. Callback phải được thiết kế sao cho lỗi có thể dự đoán được xử lý tại chỗ và không thoát ra làm gián đoạn đường thu thập.

## 10. Xử lý lỗi khi đọc nguồn dữ liệu

Nguồn snapshot đôi khi có thể không sẵn sàng. Ví dụ, adapter đọc trạng thái của một thư viện bên ngoài có thể ném RuntimeException. Hãy xác định cách xử lý phù hợp:

- Nếu có snapshot gần nhất hợp lệ, có thể tiếp tục ghi snapshot đó và cung cấp một metric riêng về tuổi dữ liệu nếu thiết kế cho phép.
- Nếu không có giá trị đáng tin cậy, bỏ qua measurement của lần collection đó thay vì ghi số 0 giả.
- Ghi diagnostic log có kiểm soát hoặc dùng telemetry nội bộ của SDK/Collector để phát hiện lỗi callback.
- Tránh log cùng một lỗi ở mọi chu kỳ collection; dùng rate limit hoặc cơ chế giảm lặp.
- Không catch Error hoặc mọi Throwable một cách tùy tiện để che lỗi nghiêm trọng của JVM.

Ví dụ callback có nguồn snapshot có thể lỗi:

~~~java
private void recordDepth(ObservableLongMeasurement measurement) {
    try {
        long depth = queueSnapshotReader.readDepth();
        measurement.record(depth, QUEUE_ATTRIBUTES);
    } catch (RuntimeException exception) {
        logger.warn("Unable to read queue depth for metrics", exception);
        // Bỏ qua measurement của lần collection này.
    }
}
~~~

Ví dụ chỉ phù hợp khi queueSnapshotReader là thao tác đọc cục bộ, nhanh và không chặn. Nếu reader có thể gọi database hoặc mạng, hãy chuyển việc đọc đó ra khỏi callback, cập nhật snapshot ở một thành phần riêng và để callback đọc snapshot trong bộ nhớ.

Không ghi 0 khi không đọc được dữ liệu nếu 0 có nghĩa là queue thực sự rỗng. Giá trị giả có thể khiến dashboard và cảnh báo kết luận sai.

## 11. Không gọi Metrics API lồng nhau trong callback

Callback được cung cấp một measurement để ghi dữ liệu cho asynchronous instrument tương ứng. Không dùng callback để tăng Counter khác, gọi callback khác hoặc kích hoạt collection lồng nhau.

Ví dụ không nên làm:

~~~java
meter.gaugeBuilder("app.queue.depth")
    .ofLongs()
    .buildWithCallback(measurement -> {
        long depth = queueDepth.get();
        measurement.record(depth);

        // Không nên tạo side effect metric khác tại đây.
        callbackInvocations.add(1);
    });
~~~

Nếu cần biết callback có lỗi hoặc mất khả năng đọc snapshot, hãy ghi nhận điều đó ở thành phần cập nhật snapshot, diagnostic logging có giới hạn hoặc một cơ chế giám sát riêng không tạo vòng gọi lại metrics. Tránh tạo chu trình giữa callback và chính pipeline collection.

## 12. Callback phải an toàn khi truy cập đồng thời

SDK có thể thu thập metrics trong lúc nhiều thread của ứng dụng cập nhật trạng thái. Thiết kế callback cần an toàn với truy cập đồng thời và không dựa trên giả định về một thread cụ thể.

Hãy:

- Dùng AtomicLong, AtomicReference hoặc cấu trúc concurrent phù hợp.
- Chỉ đọc snapshot immutable khi có nhiều trường liên quan.
- Không sửa cấu trúc dữ liệu nghiệp vụ từ callback.
- Không trả về tham chiếu đến collection mutable rồi duyệt trong callback.
- Không giả định callback luôn được gọi tuần tự nếu implementation hoặc reader không bảo đảm điều đó.
- Không chia sẻ một biến tạm mutable giữa nhiều lần callback.

Nếu callback phải đọc nhiều nguồn, hãy tạo một snapshot tổng hợp ở luồng cập nhật riêng. Callback chỉ lấy snapshot mới nhất và ghi các giá trị cần thiết.

## 13. Quản lý vòng đời đăng ký callback

Callback thường được đăng ký một lần khi thành phần metrics được khởi tạo. Không đăng ký lại trong mỗi request, mỗi lần xử lý message hoặc mỗi lần cập nhật queue.

Một số lưu ý:

- Giữ tham chiếu đến Observable instrument trả về từ buildWithCallback.
- Đóng instrument khi thành phần sở hữu nó dừng hoạt động để hủy đăng ký callback.
- Không tạo callback trong vòng lặp hoặc mỗi lần controller được gọi.
- Không giữ tham chiếu đến request-scoped object trong callback sống lâu.
- Nếu component có vòng đời ngắn, phải bảo đảm callback được unregister khi component kết thúc.

### 13.1. Vòng đời trong Spring Boot

Trong Spring Boot, có thể đăng ký callback trong constructor hoặc một bước khởi tạo một lần của bean singleton. Khi application context đóng, bean sở hữu observable instrument cần gọi close().

Ví dụ:

~~~java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongGauge;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public final class QueueMetricsLifecycle {
    private final ObservableLongGauge gauge;

    public QueueMetricsLifecycle(Meter meter, QueueState queueState) {
        this.gauge = meter.gaugeBuilder("app.queue.depth")
            .ofLongs()
            .buildWithCallback(measurement ->
                measurement.record(queueState.depth())
            );
    }

    @PreDestroy
    public void close() {
        gauge.close();
    }
}
~~~

Ví dụ dùng Jakarta PreDestroy trong các phiên bản Spring Boot hiện đại. Với ứng dụng dùng namespace Java EE cũ, package annotation có thể khác. Có thể thay bằng destroy method của Spring bean hoặc triển khai AutoCloseable theo cấu hình bean.

Không để callback truy cập bean đã bị hủy. Trình tự shutdown cần unregister callback trước khi nguồn snapshot và các tài nguyên mà callback phụ thuộc bị giải phóng.

## 14. Chọn callback hay synchronous instrument?

Không phải dữ liệu nào cũng cần callback. Hãy chọn theo bản chất dữ liệu:

| Nhu cầu | Cách phù hợp | Lý do |
|---|---|---|
| Đếm số request hoàn tất | Counter đồng bộ | Measurement phát sinh ngay tại sự kiện |
| Đo thời gian xử lý request | Histogram đồng bộ | Ghi duration tại điểm kết thúc thao tác |
| Số message đang chờ | ObservableGauge hoặc gauge phù hợp | Đọc trạng thái hiện tại |
| Tổng số byte đã gửi tích lũy | Counter đồng bộ hoặc ObservableCounter từ bộ đếm có sẵn | Giá trị đơn điệu |
| Số connection đang mở | ObservableGauge hoặc ObservableUpDownCounter tùy semantics | Trạng thái hiện tại hoặc bộ đếm đang mở |
| Heap đang sử dụng | ObservableGauge | Snapshot giá trị tại collection |
| Đếm số lần callback chạy | Không ghi bằng một metric callback lồng nhau | Tránh vòng lặp collection; dùng diagnostic khác nếu thật sự cần |

Nếu ứng dụng tự kiểm soát điểm tăng/giảm, synchronous UpDownCounter có thể phản ánh số thao tác đang hoạt động bằng add(+1) lúc bắt đầu và add(-1) lúc kết thúc. Nếu hệ thống đã có một snapshot trạng thái hiện tại, ObservableGauge có thể phù hợp hơn.

## 15. Kiểm thử callback

Kiểm thử nên xác nhận giá trị, thuộc tính, vòng đời và khả năng chịu lỗi. Không chỉ kiểm tra callback đã được đăng ký.

Các trường hợp nên có:

1. Đọc snapshot bình thường và xác nhận measurement đúng.
2. Cập nhật trạng thái đồng thời với collection và xác nhận không có lỗi race hoặc giá trị bất hợp lệ.
3. Nguồn snapshot lỗi và xác nhận callback bỏ qua measurement hoặc dùng snapshot gần nhất theo chính sách.
4. Callback không thực hiện I/O, chờ Future hoặc khóa dài.
5. Instrument được đăng ký một lần dù bean được sử dụng bởi nhiều request.
6. Khi bean dừng, callback được unregister bằng close().
7. Attributes có tập giá trị giới hạn và không chứa định danh động.
8. Lỗi callback không làm thay đổi kết quả xử lý nghiệp vụ.

Với OpenTelemetry Java SDK, có thể dùng metric reader kiểm thử như InMemoryMetricReader hoặc ManualReader tương thích với phiên bản SDK để chủ động thu thập và kiểm tra MetricData. Tên API và cách khởi tạo reader phụ thuộc phiên bản artifact đang dùng; hãy dùng đúng dependency và tài liệu của phiên bản dự án.

Một bài kiểm thử tích hợp nên cập nhật queue state, kích hoạt collection, rồi kiểm tra gauge có đúng giá trị và Attributes mong đợi. Sau đó đóng observable instrument và xác nhận lần collection tiếp theo không còn nhận measurement từ callback đó.

## 16. Chẩn đoán lỗi callback thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Collection kéo dài bất thường | Callback truy vấn mạng/database hoặc tính toán nặng | Chuyển công việc ra ngoài và đọc snapshot |
| Metric queue depth thỉnh thoảng âm | Tăng/giảm không cân bằng hoặc retry cập nhật trùng | Kiểm tra điểm thay đổi trạng thái và invariant |
| Metric không xuất hiện | Callback chưa đăng ký, instrument đã close hoặc reader chưa collect | Kiểm tra vòng đời bean và reader |
| Có nhiều series gần giống nhau | Attribute chứa ID động hoặc callback tạo giá trị không ổn định | Giới hạn attributes theo allowlist |
| Dashboard ghi 0 khi nguồn lỗi | Callback dùng 0 làm giá trị mặc định cho lỗi đọc | Bỏ measurement hoặc dùng snapshot gần nhất |
| Callback gây log lặp liên tục | Ghi log mỗi chu kỳ khi nguồn lỗi | Rate limit hoặc log khi trạng thái lỗi thay đổi |
| Request bị ảnh hưởng khi metrics lỗi | Callback hoặc logic metric được gọi trực tiếp trong luồng nghiệp vụ | Tách callback khỏi request path |
| Số liệu không nhất quán giữa các trường | Đọc nhiều biến mutable riêng lẻ | Dùng immutable snapshot và AtomicReference |
| Callback tiếp tục chạy sau shutdown | Không unregister observable instrument | Gọi close() theo lifecycle |

## 17. Nguyên tắc thiết kế callback trong Java/Spring Boot

Callback tốt chỉ thực hiện một việc: đọc trạng thái đã được chuẩn bị an toàn và ghi measurement. Nó không truy vấn hệ thống bên ngoài, không chờ tác vụ khác, không giữ khóa lâu và không điều khiển luồng nghiệp vụ.

Hãy cập nhật snapshot tại các điểm ứng dụng thay đổi trạng thái. Dùng atomic hoặc immutable snapshot để callback đọc nhanh và nhất quán. Chuẩn bị Attributes cố định, kiểm soát cardinality và chọn đúng loại asynchronous instrument. Nếu nguồn dữ liệu có thể lỗi, bỏ qua measurement hoặc dùng snapshot gần nhất theo chính sách; không biến lỗi quan sát thành giá trị nghiệp vụ giả.

Trong Spring Boot, đăng ký callback một lần trong bean có vòng đời rõ ràng và đóng observable instrument khi context dừng. Kiểm thử collection, đồng thời, lỗi nguồn dữ liệu và shutdown. Cách làm này giúp metrics phản ánh trạng thái ứng dụng mà không làm chậm request hoặc gây lỗi cho chức năng chính.

## Tài liệu tham khảo

- [OpenTelemetry Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Java — Metrics](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Metrics concepts](https://opentelemetry.io/docs/concepts/signals/metrics/)

## Kết luận

Callback của asynchronous instruments được SDK gọi trong quá trình thu thập metrics để đọc trạng thái hiện tại hoặc giá trị tích lũy đã có. Callback cần ngắn, không chặn, an toàn khi truy cập đồng thời và không phụ thuộc vào request hoặc dịch vụ bên ngoài. Hãy duy trì snapshot trong bộ nhớ, để callback chỉ đọc và ghi measurement, xử lý lỗi mà không tạo giá trị giả, giới hạn cardinality và quản lý unregister theo vòng đời bean. Khi cần đếm sự kiện hoặc đo duration, dùng synchronous instruments tại điểm phát sinh thay vì biến callback thành một đường xử lý nghiệp vụ thứ hai.
