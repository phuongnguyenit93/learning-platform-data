# Viết sự kiện JFR riêng cho thao tác nghiệp vụ cần đo

Java Flight Recorder (JFR) có sẵn nhiều event mô tả hoạt động của JVM như garbage collection, allocation, thread scheduling, monitor contention, compilation và I/O. Tuy nhiên, các event built-in thường không biết một thao tác nghiệp vụ cụ thể của ứng dụng bắt đầu ở đâu, kết thúc khi nào, xử lý bao nhiêu mục dữ liệu hoặc thất bại theo loại nào.

**Custom JFR event** cho phép ứng dụng phát ra sự kiện mang ngữ nghĩa nghiệp vụ ngay trong tiến trình JVM. Thay vì chỉ thấy một chuỗi method call, người vận hành có thể quan sát thời gian xử lý một đơn hàng, độ trễ chờ queue, kết quả gọi downstream hoặc số byte của một payload. Các sự kiện này có thể được ghi cùng timeline với GC, CPU, thread và các event runtime để tìm mối liên hệ giữa hiệu năng ứng dụng với hoạt động JVM.

Một custom event tốt cần trả lời một câu hỏi điều tra cụ thể, có tên và schema ổn định, chi phí ghi nhận thấp, không chứa dữ liệu nhạy cảm và chỉ được bật khi cần. Bài học này hướng dẫn định nghĩa event bằng API JFR, đo duration và instant event, cấu hình recording, đọc file .jfr, xử lý event tần suất cao và thiết kế instrumentation cho thao tác nghiệp vụ.

## 1. Khi nào cần custom JFR event?

Event built-in cho biết JVM đang làm gì. Custom event bổ sung ngữ cảnh mà chỉ ứng dụng mới hiểu.

Ví dụ, JFR có thể cho thấy:

- Một thread dành nhiều thời gian trong socket read.
- Có monitor contention trong một class.
- G1 thực hiện remark hoặc evacuation.
- Một số method tiêu thụ CPU trong execution samples.
- Allocation rate tăng trong một khoảng thời gian.

Nhưng chỉ event ứng dụng mới có thể nói rõ:

- Một request checkout mất bao lâu từ lúc nhận tới lúc trả kết quả.
- Request đã chờ trong hàng đợi bao nhiêu thời gian.
- Một thao tác gọi dịch vụ thanh toán thành công, timeout hay bị từ chối.
- Một batch xử lý bao nhiêu bản ghi.
- Một lần cache refresh đã đọc bao nhiêu entry và cập nhật bao nhiêu entry.

Custom event giúp nối hai thế giới: sự kiện nghiệp vụ và hoạt động runtime.

### 1.1. Ví dụ câu hỏi cần đo

| Câu hỏi vận hành | Event hoặc field có ích |
|---|---|
| Vì sao checkout p99 tăng? | Duration event cho checkout và outcome |
| Queue có làm request chậm? | queueWaitNanos |
| Downstream nào thường timeout? | dependency, outcome, errorCode |
| Payload lớn có làm xử lý chậm? | payloadBytes, duration |
| Batch lớn có làm GC pressure tăng? | itemCount, duration, allocation/GC events |
| Retry có làm latency tăng? | attempt, outcome, dependency |

Không tạo custom event chỉ để lặp lại thông tin đã có sẵn trong JFR. Hãy xác định trước câu hỏi mà built-in events và application metrics chưa trả lời được.

## 2. JFR event hoạt động như thế nào?

JFR event là bản ghi có metadata và các field. Một event có thể là:

- **Duration event:** có thời điểm bắt đầu và kết thúc, phù hợp để đo một thao tác kéo dài.
- **Instant event:** ghi nhận một sự kiện xảy ra tại một thời điểm, không cần begin/end.
- **Periodic event:** được phát theo chu kỳ; thường dùng cho trạng thái lấy mẫu định kỳ hơn là một thao tác nghiệp vụ đơn lẻ.

Ứng dụng định nghĩa custom event bằng class kế thừa từ jdk.jfr.Event. Các annotation cung cấp tên, nhãn, category, mô tả và metadata cho công cụ phân tích.

Một event được ghi khi recording đang bật event đó và code gọi commit. Với duration event, ứng dụng gọi begin, thực hiện công việc, gọi end rồi commit. JFR tự ghi nhận timestamp, duration và thông tin thread theo cơ chế của event.

### 2.1. Vòng đời duration event

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Event as Custom JFR Event
    participant JFR as JFR Recording
    App->>Event: Tạo event và kiểm tra isEnabled()
    App->>Event: begin()
    App->>App: Thực hiện thao tác nghiệp vụ
    App->>Event: Gán outcome và field
    App->>Event: end()
    App->>Event: shouldCommit()
    alt Event đạt điều kiện ghi
        Event->>JFR: commit()
        JFR-->>Event: Lưu event vào recording
    else Không cần ghi
        Event-->>App: Bỏ qua commit
    end
~~~

Event class không phải logger thông thường. JFR lưu dữ liệu theo format recording có metadata, timestamp và cấu trúc event, nhờ đó có thể lọc và ghép timeline bằng JDK Mission Control hoặc command-line tools.

## 3. Định nghĩa custom event class

Giả sử cần đo thao tác checkout. Event sẽ ghi:

- Tên operation.
- Kết quả thành công/thất bại.
- Số item.
- Thời gian chờ queue.
- Kích thước payload.

Một event class:

~~~java
package com.example.observability;

import jdk.jfr.Category;
import jdk.jfr.DataAmount;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;
import jdk.jfr.Timespan;

@Name("com.example.checkout.Operation")
@Label("Checkout operation")
@Category({"Application", "Checkout"})
@Description("Measures one checkout operation.")
@StackTrace(false)
public final class CheckoutOperationEvent extends Event {

    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;

    @Label("Item count")
    public int itemCount;

    @Label("Queue wait")
    @Timespan(Timespan.NANOSECONDS)
    public long queueWaitNanos;

    @Label("Payload size")
    @DataAmount(DataAmount.BYTES)
    public long payloadBytes;
}
~~~

### 3.1. Các annotation quan trọng

| Annotation | Ý nghĩa |
|---|---|
| @Name | Tên kỹ thuật ổn định của event trong recording |
| @Label | Nhãn thân thiện hiển thị trong công cụ |
| @Category | Nhóm event để người phân tích dễ tìm |
| @Description | Mô tả mục đích event |
| @StackTrace | Cho phép hoặc tắt stack trace mặc định |
| @Timespan | Đơn vị của field biểu diễn khoảng thời gian |
| @DataAmount | Đơn vị của field biểu diễn lượng dữ liệu |
| @Unsigned | Đánh dấu field số có semantics unsigned |
| @Threshold | Ngưỡng duration mặc định cho event |

Tên event nên dùng dạng reverse-domain, ví dụ com.example.checkout.Operation. Tên kỹ thuật cần ổn định giữa các phiên bản ứng dụng; label có thể thay đổi để cải thiện cách hiển thị.

### 3.2. Chọn field có ích

Ưu tiên field có kiểu đơn giản như primitive và String, có ý nghĩa rõ ràng:

- outcome: success, timeout, rejected hoặc error.
- dependency: tên dịch vụ downstream đã chuẩn hóa.
- itemCount: số lượng phần tử.
- payloadBytes: kích thước dữ liệu.
- retryCount: số lần retry.
- queueWaitNanos: thời gian chờ queue.

Dùng annotation đơn vị khi field là duration hoặc data amount. Điều này giúp công cụ phân tích hiển thị và so sánh đúng đơn vị.

Không đưa cả request object, entity graph hoặc exception object vào event. Chỉ ghi các giá trị cần thiết để giải thích hiệu năng.

### 3.3. Tên và schema event cần ổn định

Một recording có thể được phân tích nhiều tháng sau khi phát hành. Nếu cùng event name nhưng ý nghĩa field thay đổi, dữ liệu lịch sử sẽ khó so sánh.

Hãy giữ:
- Tên event không thay đổi nếu semantics không đổi.
- Field có tên và đơn vị rõ ràng.
- Giá trị enum/category có tập giá trị hữu hạn.
- Mô tả event cập nhật khi semantics thay đổi.
- Thay đổi schema theo cách tương thích, tránh đổi đơn vị hoặc ý nghĩa âm thầm.

Nếu một event thực sự chuyển sang semantics khác, cân nhắc tên event mới thay vì tái sử dụng tên cũ cho một loại thao tác khác.

## 4. Đo một thao tác nghiệp vụ bằng duration event

Ví dụ instrumentation cho checkout:

~~~java
static Receipt checkout(Request request) throws Exception {
    CheckoutOperationEvent event = new CheckoutOperationEvent();
    boolean enabled = event.isEnabled();

    if (enabled) {
        event.operation = "checkout";
        event.itemCount = request.itemCount();
        event.queueWaitNanos = request.queueWaitNanos();
        event.payloadBytes = request.payloadBytes();
        event.outcome = "unknown";
        event.begin();
    }

    try {
        Receipt receipt = checkoutService.process(request);

        if (enabled) {
            event.outcome = "success";
        }
        return receipt;
    } catch (Exception ex) {
        if (enabled) {
            event.outcome = classifyFailure(ex);
        }
        throw ex;
    } finally {
        if (enabled) {
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }
}
~~~

Các điểm quan trọng:

1. Tạo event cho một lần thực thi nghiệp vụ.
2. Gọi isEnabled() trước khi tính các field hoặc thực hiện instrumentation tốn chi phí.
3. Gọi begin() ngay trước phần công việc cần đo.
4. Ghi outcome trong cả nhánh thành công và thất bại.
5. Gọi end() trong finally để event vẫn có duration khi code ném exception.
6. Gọi shouldCommit() sau end(); nếu recording không cần event hoặc duration không đạt threshold thì bỏ qua commit.
7. Không nuốt exception nghiệp vụ chỉ vì đang ghi JFR.

Ví dụ dùng classifyFailure để ánh xạ lỗi sang một mã ổn định như timeout, validation hoặc downstream-error. Không ghi nguyên exception message nếu nó có thể chứa URL, SQL, token hoặc dữ liệu người dùng.

### 4.1. isEnabled() và shouldCommit() khác nhau

- isEnabled() cho biết event có đang được bật trong recording hay không. Dùng nó để tránh tính field hoặc gọi helper tốn chi phí khi event không được ghi.
- shouldCommit() kiểm tra event đã kết thúc có nên được commit hay không, xét trạng thái ghi và các điều kiện như duration threshold.
- shouldCommit() cần được gọi sau end() đối với duration event để duration đã có giá trị.

Nếu event bị tắt, không cần begin/end/commit. Nếu event được bật nhưng duration ngắn hơn threshold, event có thể bị bỏ qua ở bước shouldCommit.

### 4.2. Vì sao phải end() trong finally?

Nếu chỉ gọi end() trên đường thành công, các request thất bại sẽ không có duration event. Khi đó recording có thể cho thấy latency thành công nhưng bỏ mất timeout hoặc downstream failure — thường chính là các trường hợp cần điều tra nhất.

Dùng finally để bảo đảm event kết thúc khi method thoát bình thường hoặc do exception. Hãy đặt outcome trước khi thoát để event mô tả được kết quả.

## 5. Instant event cho một thời điểm nghiệp vụ

Không phải mọi thứ đều cần duration. Một số sự kiện chỉ cần ghi nhận thời điểm xảy ra, ví dụ:

- Cache bị invalidate.
- Circuit breaker chuyển sang OPEN.
- Batch bắt đầu.
- Một retry được lên lịch.
- Một message bị từ chối.

Ví dụ:

~~~java
@Name("com.example.checkout.RetryScheduled")
@Label("Checkout retry scheduled")
@Category({"Application", "Checkout"})
public final class RetryScheduledEvent extends Event {
    @Label("Dependency")
    public String dependency;

    @Label("Attempt")
    public int attempt;

    @Label("Delay")
    @Timespan(Timespan.MILLISECONDS)
    public long delayMillis;
}
~~~

Phát instant event:

~~~java
RetryScheduledEvent event = new RetryScheduledEvent();

if (event.isEnabled()) {
    event.dependency = "payment-provider";
    event.attempt = attempt;
    event.delayMillis = delay.toMillis();
    event.commit();
}
~~~

Instant event không cần begin() và end(). Timestamp được ghi tại thời điểm commit. Nếu cần đo thời gian chờ retry, có thể ghi riêng duration event hoặc lưu thời điểm lên lịch và thời điểm thực thi trong các event có correlation key.

## 6. Ghi event theo từng giai đoạn của một request

Một request có thể trải qua nhiều giai đoạn:

~~~text
Received
   |
   v
Queue wait
   |
   v
Validation
   |
   v
Database
   |
   v
Downstream API
   |
   v
Response
~~~

Có thể ghi một event tổng thể cho request và các event con cho dependency quan trọng. Tuy nhiên, đừng instrument mọi method nhỏ. Chọn các ranh giới có ý nghĩa vận hành:

- request accepted / request completed.
- queue wait.
- database operation.
- downstream call.
- batch processing.
- retry hoặc fallback.

### 6.1. Event tổng thể và event con

Event tổng thể trả lời thời gian end-to-end. Event con giúp xác định phần nào chiếm thời gian. Khi phân tích, có thể so sánh:

| Event | Duration |
|---|---:|
| Request | 420 ms |
| Queue wait | 80 ms |
| Database | 40 ms |
| Payment API | 250 ms |
| Serialization | 15 ms |

Các số trên chỉ minh họa. Không cộng duration event con một cách máy móc nếu các thao tác chạy song song hoặc khoảng đo chồng lấp. Với concurrency, tổng thời gian con có thể lớn hơn duration request.

### 6.2. Correlation ID

Nếu cần ghép event tổng thể với event con, có thể ghi một correlation ID đã được thiết kế cho chẩn đoán. Dùng giá trị ngắn và không chứa dữ liệu định danh nhạy cảm.

Không đưa raw customer ID, email, access token hoặc session cookie vào JFR. Nếu correlation ID là giá trị có thể liên kết tới người dùng, hãy áp dụng chính sách bảo vệ dữ liệu và thời hạn lưu trữ tương ứng.

Với workload có cardinality rất cao, cân nhắc chỉ ghi correlation ID trong recording lấy mẫu hoặc recording điều tra có thời hạn ngắn. Một field String có giá trị duy nhất cho mọi request có thể làm recording lớn và khó phân tích.

## 7. Đo queue wait và thời gian nghiệp vụ đúng cách

Duration event đo khoảng từ begin() tới end(). Nếu muốn tách queue wait khỏi processing time, hãy ghi riêng thời điểm monotonic.

~~~java
long enqueuedAt = System.nanoTime();

// Sau khi worker lấy task:
long startedAt = System.nanoTime();
long queueWaitNanos = startedAt - enqueuedAt;

CheckoutOperationEvent event = new CheckoutOperationEvent();
if (event.isEnabled()) {
    event.queueWaitNanos = queueWaitNanos;
    event.begin();
}

try {
    processTask();
    if (event.isEnabled()) {
        event.outcome = "success";
    }
} finally {
    if (event.isEnabled()) {
        event.end();
        if (event.shouldCommit()) {
            event.commit();
        }
    }
}
~~~

System.nanoTime() phù hợp để đo elapsed time vì không phụ thuộc đồng hồ wall-clock bị chỉnh. Không dùng System.currentTimeMillis() để trừ thời gian duration cần độ chính xác và tính đơn điệu.

Nếu task được chuyển giữa nhiều thread, hãy truyền timestamp hoặc queue-wait value như dữ liệu task; không dựa vào ThreadLocal của thread submit để đọc ở thread xử lý.

## 8. Ghi recording bằng API

JFR cung cấp Recording để ứng dụng bật event và lưu recording. Ví dụ chạy một kịch bản đo có giới hạn:

~~~java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Recording;

try (Recording recording = new Recording()) {
    recording.setName("checkout-diagnosis");

    recording.enable(CheckoutOperationEvent.class)
        .withThreshold(Duration.ofMillis(10))
        .withoutStackTrace();

    recording.enable(RetryScheduledEvent.class);

    recording.start();

    try {
        runRepresentativeWorkload();
    } finally {
        recording.stop();
    }

    recording.dump(Path.of("checkout-diagnosis.jfr"));
}
~~~

Trong ví dụ:

- Recording tạo một recording độc lập.
- enable(Class) bật custom event.
- withThreshold đặt ngưỡng duration cho event kéo dài.
- withoutStackTrace tránh thu stack trace khi không cần.
- start() bắt đầu ghi.
- stop() dừng ghi.
- dump(Path) xuất file JFR đã dừng.

Recording API phù hợp cho diagnostic tool, test harness hoặc chế độ profiling được điều khiển bởi ứng dụng. Với service dài hạn, thường nên quản lý recording qua JFR/JMX/jcmd hoặc cấu hình triển khai, tránh tự tạo một recording mới cho mỗi request.

### 8.1. Cấu hình stack trace có chủ đích

Stack trace giúp xác định call site nhưng làm recording lớn hơn và có thể tăng overhead. Custom event có thể tắt stack trace mặc định bằng @StackTrace(false), rồi bật lại trong recording khi cần:

~~~java
recording.enable(CheckoutOperationEvent.class)
    .withThreshold(Duration.ofMillis(10))
    .withStackTrace();
~~~

Chỉ bật stack trace cho event cần tìm call site. Nếu event xuất hiện hàng chục nghìn lần mỗi giây, stack trace trên mọi event có thể làm file rất lớn.

### 8.2. Recording có threshold

Threshold phù hợp với duration event khi chỉ quan tâm thao tác chậm hơn một mốc. Ví dụ threshold 10 ms sẽ loại bỏ event ngắn hơn ngưỡng khỏi recording theo setting đó.

Threshold không làm cho instrumentation hoàn toàn miễn phí: code vẫn cần kiểm tra event, đo thời gian và gọi end/shouldCommit. Để giảm chi phí, hãy dùng isEnabled() trước các phép tính field tốn kém và tránh tạo event không cần thiết trong hot loop.

## 9. Bật custom event bằng file cấu hình JFC

Khi điều khiển JFR từ ngoài tiến trình, có thể bật custom event trong một JFR configuration file (.jfc). Trong file cấu hình, mỗi event có các setting như enabled, threshold và stackTrace.

Ví dụ fragment cho event checkout:

~~~xml
<event name="com.example.checkout.Operation">
  <setting name="enabled">true</setting>
  <setting name="threshold">10 ms</setting>
  <setting name="stackTrace">false</setting>
</event>
~~~

Đây là fragment để đặt bên trong cấu trúc configuration JFC đầy đủ, không phải toàn bộ file .jfc. Tên event phải khớp chính xác giá trị @Name trong class.

Sau khi chuẩn bị cấu hình, có thể bắt đầu recording cho tiến trình đang chạy:

~~~shell
jcmd <pid> JFR.start name=checkout settings=/path/to/checkout.jfc duration=120s filename=checkout.jfr
~~~

Kiểm tra recording:

~~~shell
jcmd <pid> JFR.check
~~~

Tùy JDK và cách triển khai, cú pháp có thể có khác biệt nhỏ. Dùng help của tiến trình nếu cần:

~~~shell
jcmd <pid> help JFR.start
~~~

Nếu custom event không xuất hiện trong file, kiểm tra event name, setting enabled, recording có dùng đúng file JFC và code có gọi commit hay không.

## 10. Đọc và lọc custom event

Sau khi có file recording, dùng công cụ JDK:

~~~shell
jfr summary checkout.jfr
jfr metadata checkout.jfr
~~~

Summary cho biết event types và số lượng event. Metadata cho biết schema, field và annotation được ghi nhận.

In custom event:

~~~shell
jfr print --events com.example.checkout.Operation checkout.jfr
~~~

Có thể lọc thêm built-in events liên quan:

~~~shell
jfr print --events com.example.checkout.Operation,jdk.GarbageCollection,jdk.JavaMonitorEnter checkout.jfr
~~~

Dùng JDK Mission Control (JMC) khi cần xem timeline, histogram, thread, stack trace và tương quan giữa nhiều event. Event custom có label/category tốt sẽ dễ tìm hơn trong giao diện.

### 10.1. Kiểm tra event có thực sự được ghi không

Nếu event không xuất hiện:

1. Kiểm tra code đã chạy nhánh tạo event.
2. Kiểm tra isEnabled() trả về true trong recording.
3. Kiểm tra custom event được bật trong Recording hoặc JFC.
4. Kiểm tra duration có vượt threshold không.
5. Kiểm tra code có gọi end() và commit().
6. Kiểm tra recording đã được start và chưa stop trước thao tác.
7. Kiểm tra event name trong lệnh jfr print có đúng không.
8. Kiểm tra event class có nằm trong runtime/module đang chạy và được nạp đúng version không.

Một event bị threshold loại bỏ không phải bằng chứng instrumentation chưa chạy. So sánh summary và settings để phân biệt event bị tắt với event không đạt điều kiện ghi.

## 11. Dùng JFR streaming để quan sát gần thời gian thực

JFR Event Streaming được bổ sung trong JDK 14. RecordingStream cho phép ứng dụng nhận event khi recording phát sinh, phù hợp với công cụ giám sát hoặc diagnostic service.

Ví dụ khái niệm:

~~~java
import jdk.jfr.consumer.RecordingStream;
import java.time.Duration;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("com.example.checkout.Operation")
        .withThreshold(Duration.ofMillis(10));

    stream.onEvent("com.example.checkout.Operation", event -> {
        String outcome = event.getString("outcome");
        long duration = event.getDuration().toNanos();
        System.out.println(outcome + " " + duration);
    });

    stream.start();
}
~~~

start() chạy stream theo cách đồng bộ và giữ luồng gọi trong vòng đời streaming. Với ứng dụng cần tiếp tục công việc khác, có thể dùng startAsync() và quản lý close/shutdown rõ ràng.

Không thực hiện xử lý nặng hoặc blocking trong callback event. Callback chậm có thể làm chậm việc tiêu thụ event hoặc gây backlog. Thường nên chuyển dữ liệu cần thiết sang queue có giới hạn và xử lý ở worker riêng.

## 12. Thiết kế custom event có chi phí thấp

Event instrumentation có overhead. Chi phí gồm tạo event object, kiểm tra trạng thái, lấy timestamp, ghi field, xử lý threshold và commit vào recording.

Các nguyên tắc:

- Chỉ tạo event tại ranh giới nghiệp vụ có giá trị.
- Gọi isEnabled() trước khi tính field tốn chi phí.
- Dùng primitive hoặc String ngắn, có semantics rõ.
- Không serialize toàn bộ object hoặc payload để ghi event.
- Không ghi stack trace nếu không cần.
- Dùng threshold cho duration event để tập trung vào thao tác chậm.
- Không phát event trong mỗi vòng lặp nóng nếu không có lý do.
- Với tần suất rất cao, cân nhắc sampling hoặc aggregation ở tầng ứng dụng.
- Đo overhead trước/sau khi bật event trong workload đại diện.

### 12.1. Tránh event quá chi tiết

Một event cho mỗi lần đọc field hoặc mỗi item trong một batch có thể tạo hàng triệu event. Recording sẽ tăng nhanh, việc phân tích khó và chi phí instrumentation có thể ảnh hưởng chính workload đang đo.

Thay vì ghi từng item, hãy ghi một event cho batch với itemCount, duration, failureCount và payloadBytes. Nếu cần điều tra một item cụ thể, bật một recording lấy mẫu ngắn có correlation ID giới hạn.

### 12.2. Tránh tính field không cần thiết

Ví dụ không tốt:

~~~java
event.payloadSummary = serializeEntireRequest(request);
~~~

Serialize request có thể tốn CPU, tạo object tạm và vô tình ghi dữ liệu nhạy cảm. Nên ghi payloadBytes, contentType đã chuẩn hóa hoặc một loại request bounded.

Dùng isEnabled() để bỏ qua việc tính field khi không có recording bật event. Nếu event được bật nhưng threshold loại bỏ phần lớn event, vẫn cần cân nhắc liệu field có thể được tính sau khi shouldCommit() hay không.

## 13. Cardinality, dữ liệu nhạy cảm và bảo mật recording

JFR file có thể chứa nhiều thông tin nội bộ: event field, thread name, class name, stack trace, URL hoặc correlation identifier. Recording cần được xem như một artifact chẩn đoán có kiểm soát.

Không ghi:
- Password, access token, API key hoặc cookie.
- Raw authorization header.
- Email, số điện thoại hoặc thông tin định danh cá nhân.
- Request/response body.
- SQL có literal chứa dữ liệu người dùng.
- Raw exception message nếu có thể chứa dữ liệu nhạy cảm.
- Tên tenant/customer không cần thiết cho điều tra.

Nên ghi:
- Dependency name đã chuẩn hóa.
- Outcome code có tập giá trị hữu hạn.
- HTTP status class hoặc error category.
- Kích thước payload.
- Số lần retry.
- Correlation ID đã được chính sách bảo mật cho phép.

### 13.1. High-cardinality fields

Field như request ID có thể khác nhau trên mỗi event. Nó hữu ích để nối các event, nhưng làm tăng độ đa dạng dữ liệu và có thể khiến recording khó tổng hợp.

Chỉ dùng correlation ID khi có câu hỏi điều tra cần nối event. Không dùng user ID hoặc order ID làm dimension tổng hợp mặc định. Đặt thời hạn lưu recording, phân quyền truy cập và xóa file theo chính sách của tổ chức.

## 14. Custom event trong module Java

JFR API nằm trong module jdk.jfr. Nếu ứng dụng dùng Java module system và code trực tiếp tham chiếu Event, Recording hoặc annotation, khai báo dependency:

~~~java
module com.example.application {
    requires jdk.jfr;
}
~~~

Nếu ứng dụng chạy trên classpath, module được resolve theo cách runtime thông thường và không cần module-info chỉ để import API.

Với build tool, JDK compiler cần dùng đúng JDK chứa module jdk.jfr. Không nhầm API JFR với thư viện bên thứ ba cần thêm dependency Maven riêng.

## 15. Event cho thao tác bất đồng bộ

Một thao tác có thể bắt đầu trên một thread, được đưa vào queue rồi hoàn tất trên thread khác. Trong trường hợp đó, đừng giả định một event object được begin trên thread này và kết thúc trên thread khác sẽ thể hiện đúng quan hệ nghiệp vụ mong muốn.

Cách dễ phân tích hơn là phát các event riêng:

- OperationSubmitted: ghi thời điểm submit và correlation key.
- OperationStarted: ghi thời điểm worker bắt đầu.
- OperationCompleted: ghi kết quả và thời gian xử lý.
- QueueWait: có thể ghi duration riêng nếu được đo bằng timestamp monotonic.

Mỗi event ghi correlation key đã được cho phép và các field bounded. Khi phân tích, ghép các event theo key thay vì dựa vào thread identity.

Nếu một event duration được dùng trong một thread duy nhất, begin/end thường là lựa chọn đơn giản nhất. Với workflow đi qua nhiều thread, cần thiết kế schema rõ ràng và kiểm tra cách công cụ hiển thị thread của từng event.

## 16. Kết hợp custom event với built-in events

Custom event chỉ cho biết nghiệp vụ; built-in event cho biết JVM và hệ thống đang làm gì trong cùng khoảng thời gian.

Ví dụ một checkout duration tăng:

1. Custom event cho thấy duration và outcome.
2. jdk.GarbageCollection cho biết có GC cycle cùng thời điểm không.
3. jdk.JavaMonitorEnter có thể cho thấy monitor contention.
4. Execution samples cho biết code path tiêu thụ CPU.
5. Socket/I/O events giúp kiểm tra downstream wait.
6. Thread CPU load và OS metrics giúp phân biệt CPU saturation với I/O wait.

Không phải mọi event đều được bật trong profile mặc định. Kiểm tra JFR metadata và settings của recording trước khi kết luận rằng không có event tương ứng.

### 16.1. Ví dụ diễn giải

Giả sử custom event ghi checkout p99 900 ms. Cùng thời điểm:

- GC pause tối đa chỉ 4 ms.
- Event gọi payment API có duration 760 ms.
- Thread không tiêu thụ nhiều CPU trong khoảng chờ.
- Không có monitor contention đáng kể.

Bằng chứng này hướng điều tra tới payment API/network wait hơn là GC. Nếu payment API event ngắn nhưng checkout dài và queueWaitNanos cao, cần kiểm tra worker saturation hoặc queue depth.

Các số trên chỉ minh họa cách kết hợp event. Luôn đối chiếu timestamp, duration và event semantics; các khoảng thời gian có thể chồng lấp.

## 17. Quy trình triển khai custom JFR event

1. **Nêu câu hỏi đo:** xác định thao tác hoặc giai đoạn cần giải thích.
2. **Chọn ranh giới:** duration event cho operation; instant event cho trạng thái hoặc mốc sự kiện.
3. **Đặt tên event:** dùng reverse-domain name ổn định.
4. **Thiết kế schema:** chọn field primitive/String, đơn vị và category có ý nghĩa.
5. **Kiểm tra dữ liệu:** loại bỏ PII, secret, raw payload và dimension không cần thiết.
6. **Viết event class:** kế thừa Event và thêm metadata annotations.
7. **Instrument code:** dùng isEnabled(), begin/end, outcome và shouldCommit() đúng thứ tự.
8. **Bật event:** qua Recording API hoặc JFC configuration.
9. **Tạo recording ngắn:** dùng workload đại diện và threshold phù hợp.
10. **Đọc recording:** jfr summary, metadata, print hoặc JDK Mission Control.
11. **Đối chiếu built-in events:** GC, thread, CPU, monitor và I/O.
12. **Đo overhead:** so sánh throughput, latency, CPU và file size khi bật/tắt event.
13. **Triển khai có kiểm soát:** giới hạn thời gian, dung lượng, quyền truy cập và retention.
14. **Duy trì schema:** giữ semantics ổn định và ghi rõ thay đổi giữa các phiên bản ứng dụng.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Custom event tự xuất hiện trong mọi recording | Event cần được bật trong recording settings và code phải commit |
| isEnabled() giống shouldCommit() | isEnabled kiểm tra event có bật; shouldCommit xét event đã kết thúc có nên ghi |
| shouldCommit() gọi trước end() | Với duration event, gọi sau end() để duration đã hoàn tất |
| Event duration tự đo toàn bộ request | Duration chỉ bao phủ khoảng giữa begin() và end() |
| Instant event cần begin/end | Instant event có thể gán field rồi commit trực tiếp |
| Threshold làm instrumentation miễn phí | Threshold lọc event commit; code vẫn có chi phí đo và chuẩn bị field |
| Stack trace luôn cần thiết | Stack trace tăng kích thước và overhead; chỉ bật khi cần call site |
| Ghi toàn bộ request giúp điều tra tốt hơn | Payload và object graph tạo overhead, cardinality cao và rủi ro lộ dữ liệu |
| Event class thay thế built-in events | Custom event bổ sung ngữ nghĩa nghiệp vụ; nên ghép với built-in events |
| Một event duration phù hợp cho workflow nhiều thread | Workflow async thường cần event riêng và correlation key |
| JFR chỉ dùng cho JVM team | Ứng dụng có thể định nghĩa event nghiệp vụ để vận hành và điều tra latency |
| Không thấy custom event nghĩa là code không chạy | Event có thể bị tắt, threshold loại bỏ hoặc recording dùng sai settings |

## 19. Ghi nhớ

- Custom JFR event bổ sung ngữ nghĩa nghiệp vụ vào timeline runtime.
- Kế thừa jdk.jfr.Event và dùng @Name, @Label, @Category, @Description để định nghĩa metadata.
- Duration event dùng begin(), end() và commit(); instant event có thể commit trực tiếp.
- Dùng isEnabled() trước khi tính field tốn chi phí; gọi shouldCommit() sau end().
- Dùng @Timespan và @DataAmount để mô tả đơn vị field.
- Bật custom event qua Recording API hoặc JFC configuration; không giả định profile mặc định đã bật event riêng.
- Threshold giúp lọc duration event nhưng không xóa hết overhead instrumentation.
- Stack trace chỉ nên bật khi cần xác định call site.
- Thiết kế field bounded, schema ổn định và không chứa secret/PII/raw payload.
- Với workflow bất đồng bộ, dùng event riêng và correlation key được kiểm soát.
- Ghép custom event với GC, thread, CPU, monitor và I/O events để giải thích nguyên nhân.
- Đo overhead, recording size và latency trước khi triển khai rộng.

Khi cần giải thích một thao tác nghiệp vụ chậm, hãy tạo event tại ranh giới có ý nghĩa, ghi duration, outcome và vài field định lượng cần thiết. Một schema nhỏ, bật có chủ đích và được ghép với built-in JFR events thường cung cấp bằng chứng tốt hơn một lượng lớn log rời rạc, đồng thời giữ chi phí ghi nhận và rủi ro dữ liệu trong tầm kiểm soát.

## Tài liệu tham khảo

- JEP 328 — Flight Recorder: https://openjdk.org/jeps/328
- JEP 349 — JFR Event Streaming: https://openjdk.org/jeps/349
- JDK Flight Recorder API, package jdk.jfr: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- Recording API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/Recording.html
- Event API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/Event.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- JDK Mission Control: https://www.oracle.com/java/technologies/jdk-mission-control.html

