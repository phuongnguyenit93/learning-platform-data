# Phân biệt mẫu thống kê với số đếm đầy đủ của thao tác

JFR có thể ghi dữ liệu bằng nhiều cách. Một số event được lấy mẫu định kỳ để ước lượng nơi tiêu thụ CPU hoặc nơi phát sinh allocation; một số event được phát ra mỗi khi một sự kiện runtime xảy ra; một số event chỉ được ghi nếu thời lượng vượt ngưỡng. Vì vậy, số event nhìn thấy trong file JFR không mặc nhiên bằng số lần thao tác thực tế trong ứng dụng.

Sự khác biệt này quyết định cách đọc kết quả profiling. Nếu `jdk.ExecutionSample` xuất hiện 2.000 lần, điều đó không có nghĩa method tương ứng được gọi đúng 2.000 lần. Đây là số mẫu stack được thu thập, dùng để ước lượng phân bố thời gian thực thi. Tương tự, `jdk.ObjectAllocationSample` là dữ liệu lấy mẫu allocation; số sample không phải số object được tạo. Ngược lại, một event được thiết kế để ghi nhận mỗi lần một thao tác hoàn tất có thể hỗ trợ đếm số lần phát sinh, nhưng chỉ khi event được bật, không bị lọc bởi threshold/throttle, recording không mất dữ liệu và instrumentation thực sự phát ra đúng một event cho mỗi thao tác.

Bài học này phân biệt ba nhóm dữ liệu: mẫu thống kê, event theo lần xảy ra và event có điều kiện lọc theo thời lượng. Bạn sẽ học cách diễn giải sample/weight, kiểm tra threshold và recording settings, tạo event ứng dụng khi cần đếm thao tác, đối chiếu với metrics counter và tránh biến số event trong JFR thành một con số chính xác sai lệch.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa statistical sampling và event counting.
2. Hiểu vì sao số lượng execution samples không phải số lần gọi method.
3. Diễn giải allocation sample và trường weight theo đúng ý nghĩa ước lượng.
4. Nhận diện event occurrence và event duration/threshold trong JFR.
5. Hiểu cách enabled, threshold, period, throttle và data loss ảnh hưởng dữ liệu.
6. Phân biệt số event đã ghi với số thao tác thực tế của ứng dụng.
7. Thiết kế custom JFR event để quan sát một thao tác nghiệp vụ.
8. Chọn metrics counter khi cần số đếm chính xác và ổn định.
9. Kết hợp JFR, application metrics và trace để giải thích hiệu năng.
10. Đánh giá giới hạn, sai số và overhead trước khi kết luận từ recording.

## 1. Ba cách JFR biểu diễn hoạt động

### 1.1. Mẫu thống kê (statistical sample)

Sampling là kỹ thuật quan sát một phần hoạt động theo thời điểm hoặc xác suất. Thay vì ghi mọi lần thực thi, profiler lấy mẫu định kỳ hoặc theo cơ chế sampling để ước lượng hoạt động của chương trình.

Ví dụ, execution sampler có thể lấy stack của các thread đang chạy theo chu kỳ. Nếu một method xuất hiện trong nhiều mẫu, đó là dấu hiệu method hoặc phần code bên dưới nó chiếm một phần đáng kể thời gian CPU trong cửa sổ đo.

Sample trả lời câu hỏi kiểu:

- Thread thường đang chạy ở đâu?
- Stack nào chiếm nhiều mẫu CPU?
- Khu vực nào có allocation pressure lớn?
- Phân bố hoạt động có thay đổi giữa hai giai đoạn không?

Sample không tự trả lời chính xác:

- Method được gọi bao nhiêu lần?
- Có bao nhiêu request nghiệp vụ đã hoàn tất?
- Chính xác bao nhiêu object đã được cấp phát?
- Một thao tác có latency bao nhiêu nếu event chỉ lấy mẫu stack CPU?

### 1.2. Event theo lần xảy ra (occurrence event)

Một occurrence event được phát ra khi một sự kiện xác định xảy ra, ví dụ thread bắt đầu, class được load hoặc một event ứng dụng được commit.

Nếu event được bật và không bị lọc, số bản ghi của event có thể đại diện cho số lần JVM phát ra event trong recording. Tuy nhiên, phải hiểu event đó đại diện cho điều gì.

Ví dụ:

- Đếm event `jdk.ThreadStart` cho biết số lần event thread start được ghi.
- Đếm event `jdk.ClassLoad` cho biết số class-load event được ghi theo định nghĩa của JVM.
- Đếm một custom event `com.example.OperationCompleted` có thể cho biết số lần instrumentation phát event hoàn tất thao tác.

Các số này không tự động bằng số request, transaction hay object allocation. Mối quan hệ phụ thuộc semantics của event.

### 1.3. Event có thời lượng và threshold

Một số event mô tả thao tác có thời lượng, chẳng hạn lock contention, socket read hoặc file I/O. Event có thể chỉ được ghi khi duration vượt một ngưỡng.

Ví dụ, nếu threshold của event socket read là 10 ms, các thao tác đọc nhanh hơn ngưỡng có thể không xuất hiện. Đếm event khi đó chỉ cho biết số thao tác vượt ngưỡng đã được ghi, không phải tổng số lần socket read.

Threshold hữu ích để giảm event volume và tập trung vào thao tác chậm. Nó không phù hợp nếu mục tiêu là đếm mọi lần xảy ra.

### 1.4. So sánh tổng quát

| Loại dữ liệu | Cơ chế | Ý nghĩa số lượng bản ghi | Câu hỏi phù hợp |
|---|---|---|---|
| Statistical sample | Lấy mẫu theo thời điểm/xác suất | Số mẫu thu được | Code path nào tiêu tốn CPU hoặc allocation? |
| Occurrence event | Phát event khi sự kiện xảy ra | Số event được ghi | Có bao nhiêu lần event cụ thể được phát? |
| Duration event có threshold | Phát event khi thao tác kết thúc và thỏa điều kiện | Số thao tác được ghi sau lọc | Có bao nhiêu thao tác chậm vượt ngưỡng? |
| Application counter | Tăng bộ đếm theo logic nghiệp vụ | Số thao tác theo định nghĩa của ứng dụng | Có bao nhiêu request/thanh toán/job đã xử lý? |

Một file JFR có thể chứa cả ba loại event. Phải xác định loại của từng event trước khi diễn giải con số.

## 2. Execution sampling không phải method invocation counting

### 2.1. jdk.ExecutionSample

`jdk.ExecutionSample` là event sampling phổ biến trong JFR để quan sát stack của thread Java đang thực thi. Các mẫu được thu thập theo chu kỳ hoặc cấu hình sampling của runtime.

Ví dụ, trong một recording, method `calculatePrice()` xuất hiện trong 35% execution samples. Có thể hiểu stack chứa method này chiếm tỷ lệ đáng kể trong các mẫu thực thi được thu thập. Đây là tín hiệu để điều tra CPU cost, không phải bằng chứng method được gọi trong 35% request hoặc được gọi đúng một số lần bằng 35% tổng sample.

### 2.2. Ví dụ về sample count

Giả sử recording thu được:

| Stack/method | Số execution samples |
|---|---:|
| `calculatePrice()` | 3.500 |
| `serializeResponse()` | 2.000 |
| `loadConfiguration()` | 500 |
| Tổng | 10.000 |

Nếu sampling tương đối đồng đều trong cùng khoảng thời gian và cùng tập thread, có thể dùng tỷ lệ mẫu để ước lượng phân bố thời gian CPU quan sát được:

- Stack chứa `calculatePrice()`: khoảng 35% mẫu.
- Stack chứa `serializeResponse()`: khoảng 20% mẫu.
- Stack chứa `loadConfiguration()`: khoảng 5% mẫu.

Không kết luận `calculatePrice()` được gọi 3.500 lần. Một lần gọi có thể chiếm nhiều mẫu nếu chạy lâu; hàng nghìn lần gọi rất nhanh có thể không xuất hiện trong nhiều mẫu.

### 2.3. Sampling có sai số

Sample là quan sát thống kê. Kết quả có thể biến động do:

- Recording ngắn.
- Tần suất sample thấp.
- Workload thay đổi trong thời gian đo.
- Burst ngắn xảy ra giữa hai lần sample.
- Số thread hoạt động thay đổi.
- Sampling bias hoặc giới hạn của cơ chế lấy mẫu.
- Stack trace không được ghi hoặc bị giới hạn.

Tăng thời gian recording hoặc số mẫu có thể làm ước lượng ổn định hơn, nhưng tăng event volume và có thể tăng overhead. Không có một thời lượng duy nhất phù hợp mọi workload.

### 2.4. Execution samples chủ yếu phản ánh thời gian đang chạy

Execution sampling giúp tìm code path tiêu thụ CPU. Một thread đang chờ network, ngủ hoặc bị block có thể không xuất hiện trong execution samples như một thread đang chạy CPU.

Nếu cần phân tích wall-clock latency hoặc thời gian chờ, hãy xem thêm:

- Thread state và thread park events.
- Java monitor contention.
- Socket/file I/O duration events.
- Application tracing/span duration.
- Request-level latency metrics.

Không dùng CPU sample distribution để suy ra trực tiếp thời gian chờ hoặc end-to-end latency.

### 2.5. Method xuất hiện ít sample không có nghĩa ít được gọi

Một method rất nhanh có thể được gọi hàng triệu lần nhưng chiếm ít CPU, vì vậy hiếm khi xuất hiện trong execution samples. Nếu mục tiêu là đếm invocation, cần instrumentation hoặc counter tại điểm gọi.

## 3. Allocation sampling không phải object count

### 3.1. jdk.ObjectAllocationSample

`jdk.ObjectAllocationSample` là event lấy mẫu allocation. Nó giúp xác định class và stack có xu hướng tạo ra nhiều allocation, mà không cần ghi một event đầy đủ cho mọi object trong mọi tình huống.

Số sample không phải tổng số object được tạo. Một sample có thể đại diện cho một lượng allocation ước lượng theo cơ chế sampling.

### 3.2. Trường weight

Một số allocation sample có trường `weight` biểu diễn trọng số/ước lượng lượng byte allocation mà sample đại diện theo semantics của event và runtime.

Ví dụ minh họa:

| Class/stack | Sample count | Tổng weight minh họa |
|---|---:|---:|
| `byte[]` từ response encoder | 120 | 48 MiB |
| `String` từ parser | 80 | 12 MiB |
| `HashMap$Node` từ cache | 60 | 8 MiB |

Diễn giải phù hợp là allocation sample gợi ý `byte[]` từ response encoder đóng góp lượng byte allocation ước lượng lớn nhất trong mẫu quan sát. Không kết luận ứng dụng đã tạo đúng 120 mảng byte.

Cách JFR tính và hiển thị weight phụ thuộc loại event/JDK. Hãy đọc event metadata và tài liệu của runtime; không tự xem weight là kích thước object của sample hoặc số object.

### 3.3. Phân biệt allocation rate với live set

Allocation sample phản ánh hoạt động tạo object. Nó không nói object đó còn sống bao lâu.

- Allocation rate cao nhưng post-GC live set ổn định có thể là allocation churn.
- Live set tăng qua nhiều GC có thể là object retention hoặc workload tăng.
- Allocation sample nhiều không chứng minh memory leak.
- Heap dump và path to GC roots cần thiết khi muốn biết object nào đang được giữ.

### 3.4. Các event allocation khác

Một số JDK có các event allocation chi tiết khác, ví dụ event liên quan TLAB hoặc allocation ngoài TLAB. Semantics của chúng không giống nhau: event về TLAB có thể mô tả lần cấp phát/refill TLAB, trong khi event allocation sample dùng sampling để ước lượng hoạt động.

Không cộng số event của các loại allocation khác nhau như thể chúng cùng đếm một object một lần. Tra metadata và mô tả event cụ thể của JDK đang dùng.

## 4. Occurrence event và số đếm event

### 4.1. Một event không đồng nghĩa một thao tác nghiệp vụ

Occurrence event chỉ đại diện cho sự kiện mà JVM hoặc instrumentation định nghĩa. Ví dụ:

- Một request có thể tạo nhiều thread-related event.
- Một transaction có thể thực hiện nhiều I/O event.
- Một request có thể gây nhiều GC-related event hoặc không gây event GC nào.
- Một class load event không phải số lần class được sử dụng.
- Một GC event không phải số object đã được thu hồi.

Đếm event chỉ có ý nghĩa khi định nghĩa event khớp với đơn vị cần đo.

### 4.2. Khi nào event count có thể là đầy đủ?

Muốn xem event count là số lần xảy ra của một loại sự kiện, cần xác nhận:

1. Event được phát ra cho mỗi lần xảy ra theo định nghĩa đã chọn.
2. Event đã được bật trong recording.
3. Không có threshold loại bỏ một số trường hợp.
4. Không có throttle/rate limit làm giảm event.
5. Recording bao phủ toàn bộ khoảng thời gian cần đếm.
6. Không có data loss hoặc file bị cắt cụt.
7. Event không được phát nhiều lần cho một thao tác.
8. Event được gắn đúng operation identity nếu cần phân biệt request.

Ngay cả khi đủ điều kiện, kết luận chính xác chỉ áp dụng cho số lần event đó được phát và ghi. Nếu instrumentation bỏ sót một code path, event count vẫn không phản ánh toàn bộ thao tác nghiệp vụ.

### 4.3. Đếm event trong file

Công cụ `jfr` có thể in hoặc tóm tắt event từ file. Cú pháp lọc cụ thể phụ thuộc phiên bản:

~~~bash
jfr summary recording.jfr
jfr print --events jdk.ThreadStart recording.jfr
~~~

Summary có thể hiển thị số event theo loại. Đây là số event có trong recording file, không phải phép đếm tổng quát mọi hoạt động của ứng dụng.

Nếu cần đếm chính xác, hãy xác minh event semantics, settings, thời gian recording và tình trạng mất dữ liệu trước khi dùng số trong summary làm số đếm vận hành.

## 5. Duration event và threshold filtering

### 5.1. Event duration

Duration event ghi lại một thao tác có điểm bắt đầu và kết thúc, ví dụ thời gian chờ monitor hoặc thời gian I/O. JFR có thể chỉ lưu event khi duration thỏa threshold.

Một event có thể có:

- Start time.
- Duration.
- Thread.
- Stack trace.
- Resource/operation fields.
- Các field riêng theo event.

### 5.2. Threshold loại bỏ event ngắn

Giả sử `jdk.SocketRead` có threshold 10 ms. Nếu trong khoảng recording có 1.000 lần socket read:

- 20 lần kéo dài ít nhất 10 ms.
- 980 lần ngắn hơn 10 ms.

Recording có thể chỉ lưu 20 event vượt threshold. Summary count 20 không phải tổng số socket read; nó là số event đủ điều kiện được ghi.

Threshold giúp tập trung vào thao tác chậm và giảm overhead. Nhưng nó làm số lượng event không còn là tổng count.

### 5.3. Đặt threshold thấp hoặc bằng zero

Nếu cần ghi mọi event duration thuộc loại đã instrument, có thể cân nhắc giảm threshold, thậm chí về zero khi event/configuration cho phép. Tuy nhiên:

- Event volume có thể tăng rất mạnh.
- CPU và disk overhead tăng.
- File recording lớn hơn.
- Các event cực ngắn có thể tạo nhiều dữ liệu ít giá trị.
- Runtime hoặc event cụ thể có thể có giới hạn/semantics riêng.

Chỉ thay threshold khi có câu hỏi rõ ràng và đã đánh giá overhead. Xác nhận cấu hình thực tế trong JMC/JFC hoặc bằng công cụ cấu hình JFR của JDK đang dùng.

### 5.4. Threshold khác sampling period

Hai cấu hình thường bị nhầm:

- Sampling period quyết định tần suất lấy mẫu theo thời gian.
- Duration threshold quyết định event duration tối thiểu để được ghi.

Giảm threshold không làm execution sampler lấy mẫu thường xuyên hơn. Tăng sampling frequency cũng không bảo đảm event duration ngắn được ghi đầy đủ.

### 5.5. Event throttle

Một số event/configuration có thể áp dụng throttle để giới hạn tốc độ ghi. Nếu throttle được bật, số event trong file có thể thấp hơn số lần event phát sinh.

Hãy kiểm tra settings thực tế thay vì chỉ đọc tên template. Khi cần count đầy đủ, phải xác minh cả threshold lẫn throttle.

## 6. Periodic event và counter

### 6.1. Periodic sampling

Một số event được phát theo chu kỳ, ví dụ CPU load hoặc các mẫu execution. Mỗi bản ghi phản ánh một lần quan sát, không phải một lần nghiệp vụ xảy ra.

Nếu một event periodic xuất hiện 60 lần trong recording một phút, điều đó thường nói rằng có khoảng 60 lần sample/measurement được ghi, không phải ứng dụng có 60 request.

### 6.2. Counter khác sample

Counter là giá trị tích lũy hoặc số lần xảy ra được đo tại điểm instrumentation. Ví dụ:

- Số request hoàn tất.
- Số message được consume.
- Số transaction commit.
- Số lỗi theo loại.
- Số cache hit/miss.

Counter thường phù hợp hơn JFR sampling khi câu hỏi là "đã có bao nhiêu thao tác?". JFR phù hợp hơn khi câu hỏi là "thao tác tiêu tốn thời gian ở đâu và vì sao?".

### 6.3. Delta của counter

Nếu counter là monotonic counter, số thao tác trong một cửa sổ có thể tính bằng:

\[
\text{count}_{window} = C_{end} - C_{start}
\]

Phải xử lý reset process, counter reset, rollover hoặc label cardinality. Với counter phân theo status/endpoint, định nghĩa nhãn ổn định để tránh cardinality bùng nổ.

### 6.4. Counter không thay thế trace

Counter cho biết tổng số lần và rate, nhưng không cho biết stack/latency của từng thao tác. Trace/span hoặc custom JFR event có thể cung cấp thời lượng và ngữ cảnh cho một phần thao tác.

Kết hợp:

- Counter để đếm.
- Histogram để đo phân bố latency.
- JFR sampling để tìm CPU/allocation hotspots.
- Trace để theo dõi một request qua nhiều component.

## 7. Tạo custom JFR event cho thao tác ứng dụng

### 7.1. Khi nào cần custom event?

Nếu cần quan sát một đơn vị nghiệp vụ không có event JVM tương ứng, ứng dụng có thể định nghĩa custom JFR event. Ví dụ:

- Một lần xử lý đơn hàng hoàn tất.
- Một lần chạy batch partition.
- Một lần gọi downstream service.
- Một lần tính toán pricing.
- Một lần retry hoặc cache refresh.

Event nên có semantics rõ ràng: một event đại diện cho một thao tác nào, ở thời điểm nào, và field nào cần ghi.

### 7.2. Ví dụ event đo một operation

~~~java
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.Operation")
@Label("Application operation")
@Category({"Application", "Service"})
@Description("One completed application operation")
public final class OperationEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Succeeded")
    public boolean succeeded;

    @Label("Items")
    public long itemCount;
}
~~~

### 7.3. Commit event cho mỗi lần hoàn tất

~~~java
void processOrder(Order order) {
    OperationEvent event = new OperationEvent();

    if (event.isEnabled()) {
        event.operation = "process-order";
        event.begin();
    }

    try {
        performOrderWork(order);
        if (event.isEnabled()) {
            event.succeeded = true;
        }
    } catch (RuntimeException failure) {
        if (event.isEnabled()) {
            event.succeeded = false;
        }
        throw failure;
    } finally {
        if (event.isEnabled()) {
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }
}
~~~

Ví dụ này minh họa một event cho mỗi lần đi qua wrapper, nhưng vẫn cần kiểm tra semantics của instrumentation. Nếu event bị disable hoặc threshold lọc, không có bản ghi cho lần gọi đó. Nếu code có nhiều đường thoát không đi qua wrapper, chúng không được đếm.

Đối với event duration muốn ghi mọi lần, cấu hình event để không lọc theo duration (threshold phù hợp, thường là zero) và xác nhận event được enable. Nếu chỉ muốn các thao tác chậm, giữ threshold có chủ đích và không gọi số event là tổng operation count.

### 7.4. Không đặt dữ liệu nhạy cảm vào event

Custom event có thể được lưu trong file JFR và chia sẻ để phân tích. Tránh ghi:

- Password, token, API key.
- Nội dung request đầy đủ.
- Dữ liệu cá nhân không cần thiết.
- SQL có giá trị nhạy cảm.
- ID có cardinality rất cao nếu không cần.

Dùng operation type, kết quả, bucket, kích thước hoặc correlation ID đã được xử lý theo chính sách dữ liệu.

### 7.5. Chi phí của event mỗi thao tác

Event cho mỗi request có thể tạo lượng dữ liệu lớn trong hệ thống throughput cao. Đo overhead, event rate, recording size và CPU. Có thể chỉ ghi event cho một tập operation, dùng sampling có chủ đích hoặc ghi event chi tiết khi phát hiện điều kiện bất thường.

Nếu yêu cầu là số đếm đầy đủ, sampling không phù hợp để thay thế counter. Dùng metric counter nhẹ và JFR sampling để phân tích nguyên nhân.

## 8. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ phù hợp | Cách diễn giải |
|---|---|---|
| Code path nào chiếm CPU? | JFR execution sampling | Tỷ lệ sample là ước lượng phân bố CPU |
| Allocation đến từ đâu? | JFR allocation sample | Sample/weight ước lượng allocation pressure |
| Có bao nhiêu request hoàn tất? | Application counter | Delta counter theo cửa sổ |
| Bao nhiêu thao tác vượt 100 ms? | Duration event với threshold phù hợp hoặc latency histogram | Count sau lọc; xác nhận threshold |
| Request nào chậm và tại sao? | Trace/span, custom event, JFR | Kết hợp duration với stack/runtime context |
| Bao nhiêu lần thread bắt đầu? | Occurrence event nếu được bật đầy đủ | Đếm event đã ghi, không đồng nhất với request |
| Heap còn giữ object nào? | Heap dump | Object graph/retention, không phải sampling |
| GC pause xảy ra khi nào? | JFR GC events và GC log | Timeline event/pause, kiểm tra recording coverage |

Không chọn công cụ chỉ vì nó có thể xuất ra một con số. Hãy chọn nguồn có semantics khớp với câu hỏi.

## 9. Đánh giá độ tin cậy của sample

### 9.1. Recording đủ dài

Recording cần bao phủ các chu kỳ workload có tính đại diện. Một recording vài giây có thể bỏ lỡ batch, periodic task hoặc burst xảy ra ít thường xuyên.

### 9.2. Workload ổn định hoặc phân đoạn rõ

Nếu tải thay đổi mạnh, không gộp mọi sample thành một tỷ lệ duy nhất. Chia recording theo giai đoạn: warm-up, steady state, peak, recovery hoặc incident.

### 9.3. Số mẫu đủ lớn

Với sample ít, một vài stack event có thể làm tỷ lệ thay đổi mạnh. Tăng duration hoặc sample frequency khi cần, nhưng cân nhắc overhead. Báo cáo số sample và khoảng thời gian cùng tỷ lệ phần trăm.

### 9.4. Đọc weight đúng event

Không áp dụng một cách diễn giải weight cho mọi event. Đọc metadata và tài liệu event trong JDK đang dùng. Một weight có thể biểu diễn lượng byte allocation ước lượng; event khác có thể không có weight hoặc có field cùng tên với ý nghĩa khác.

### 9.5. Kiểm tra data loss và recording gaps

Recording có thể thiếu event do buffer pressure, disk I/O, giới hạn hoặc recording bị dừng/cắt. Kiểm tra warning/data-loss event nếu runtime ghi nhận, trạng thái recording, thời gian bắt đầu/kết thúc và tính toàn vẹn file.

Không kết luận "đã đếm đủ" nếu có dấu hiệu data loss hoặc recording không bao phủ hết khoảng cần đo.

### 9.6. Sampling không đảm bảo bắt được burst rất ngắn

Một thao tác CPU-intensive chỉ diễn ra trong một khoảng rất ngắn có thể không trùng thời điểm sample. Lặp nhiều lần có thể làm tăng xác suất xuất hiện, nhưng sample count vẫn không trở thành invocation count.

## 10. Quy trình phân tích một recording JFR

### Bước 1 — Xác định câu hỏi

Viết rõ mục tiêu là CPU hotspot, allocation pressure, latency, số lần nghiệp vụ hay thao tác vượt threshold. Một recording có thể hỗ trợ nhiều câu hỏi nhưng mỗi loại cần cách diễn giải riêng.

### Bước 2 — Kiểm tra settings

Xác nhận event nào enabled, sampling period, threshold, throttle, stack trace và duration. Không suy ra settings chỉ từ tên `default` hoặc `profile`.

### Bước 3 — Xem summary và event types

Dùng công cụ `jfr` hoặc JMC để xem loại event và số bản ghi. Phân loại từng event là sample, occurrence hay duration event.

### Bước 4 — Phân tích sample

Với execution sample, xem tỷ lệ stack và thời gian recording. Với allocation sample, xem class, stack và weight theo semantics event. Không gọi sample count là số lần gọi hoặc số object.

### Bước 5 — Phân tích event count

Với occurrence event, xác nhận event được phát một lần cho mỗi sự kiện cần đếm. Kiểm tra threshold/throttle và data loss. Nếu là custom event, kiểm tra code path instrumentation.

### Bước 6 — Đối chiếu counter và histogram

So sánh số request hoàn tất, error counter và latency histogram với khoảng recording. Nếu custom event count khác metrics counter, kiểm tra sampling/threshold, event enablement, recording gaps và logic instrument.

### Bước 7 — Đối chiếu trace và log

Dùng trace để xem từng request, log để hiểu trạng thái nghiệp vụ và JFR để hiểu hoạt động JVM. Đảm bảo timestamp/timezone và correlation context phù hợp.

### Bước 8 — Ghi giới hạn kết luận

Báo cáo nên nêu rõ số liệu là count đầy đủ theo event contract, count sau threshold hay statistical estimate. Ghi JDK version, settings, thời lượng, số sample, data loss và workload.

## 11. Ví dụ diễn giải số liệu

### 11.1. CPU sample không phải invocation count

Recording 60 giây có 12.000 execution samples. Stack của `compressPayload()` xuất hiện 3.000 lần.

Kết luận phù hợp: stack này chiếm khoảng 25% execution samples quan sát được trong recording, là ứng viên hotspot CPU.

Kết luận không phù hợp: `compressPayload()` được gọi 3.000 lần. Một invocation dài có thể xuất hiện trong nhiều sample; nhiều invocation ngắn có thể chỉ xuất hiện trong ít sample.

### 11.2. Allocation sample weight

JFR hiển thị 200 allocation samples của `byte[]` với tổng weight 80 MiB.

Kết luận phù hợp: theo cơ chế weight của event/runtime, các sample gợi ý khoảng allocation bytes được đại diện lớn nhất nằm ở các stack tạo `byte[]`.

Kết luận không phù hợp: ứng dụng chỉ tạo 200 mảng byte hoặc đã tạo chính xác 80 MiB object payload. Cần đọc semantics weight và đối chiếu với allocation metrics.

### 11.3. Duration threshold làm count thấp hơn tổng

Ứng dụng thực hiện 50.000 socket read trong recording. Event threshold đặt 20 ms và chỉ có 120 event được ghi.

Kết luận phù hợp: 120 socket read event vượt ngưỡng và được ghi theo cấu hình.

Kết luận không phù hợp: ứng dụng chỉ thực hiện 120 socket read. Các thao tác ngắn hơn threshold có thể không xuất hiện.

### 11.4. Custom event đối chiếu counter

Application metrics ghi nhận 10.000 đơn hàng hoàn tất. Custom JFR event có 9.850 bản ghi.

Trước khi kết luận có 150 thao tác mất, kiểm tra:

- Recording có bắt đầu trước khi traffic chạy và kết thúc sau khi traffic dừng không?
- Event có enabled trong toàn bộ recording không?
- Threshold có lọc các operation ngắn không?
- Có event throttle hoặc data loss không?
- Có code path hoàn tất không đi qua instrumentation không?
- Counter và JFR có cùng định nghĩa "hoàn tất" không?

Nếu đã loại trừ các nguyên nhân trên, điều tra logic instrumentation. Không tự động xem chênh lệch là lỗi JFR.

### 11.5. Event count cao nhưng business count thấp

Một request có thể tạo nhiều event I/O, lock hoặc allocation. Event count cao phản ánh hoạt động runtime chi tiết, không có nghĩa số request cao tương ứng.

Phải phân biệt đơn vị: request, operation, database query, socket read, allocation sample hay GC event.

## 12. Tối ưu recording cho mục tiêu đo

### 12.1. Muốn tìm hotspot CPU

Dùng execution sampling trong khoảng thời gian có tải đại diện. Đảm bảo sampling event được bật và stack trace đủ để phân biệt code path. Xem tỷ lệ sample cùng tổng số mẫu và thời gian.

Không cố chuyển sampling thành exact invocation count bằng cách nhân số sample với chu kỳ.

### 12.2. Muốn tìm allocation pressure

Dùng allocation sampling và xem weight/class/stack theo event metadata. Nếu cần exact object count, dùng instrumentation chuyên biệt hoặc benchmark allocation trong môi trường kiểm soát; đừng suy ra từ số allocation samples.

### 12.3. Muốn đếm mọi thao tác

Ưu tiên application metrics counter có định nghĩa rõ. Nếu cần context JFR theo thao tác, dùng custom event một lần mỗi operation và cấu hình không lọc event đó. Kiểm tra overhead, event loss và coverage.

### 12.4. Muốn đếm thao tác chậm

Duration event có threshold là lựa chọn phù hợp. Ghi rõ count có nghĩa là số thao tác vượt ngưỡng, không phải tổng thao tác. Đặt threshold dựa trên SLA hoặc phân vị cần điều tra.

### 12.5. Muốn đo latency distribution

Dùng histogram/summary từ metrics hoặc tracing. JFR duration events có thể bổ sung stack/runtime context nhưng nếu threshold lọc event thì không đại diện toàn bộ phân bố.

## 13. Các lỗi diễn giải và cách khắc phục

### 13.1. Dùng sample count như call count

Khắc phục: kiểm tra event type; nếu là sample, báo tỷ lệ mẫu hoặc weight estimate. Dùng counter/instrumentation để đếm invocation.

### 13.2. Cộng sample weight của event khác semantics

Khắc phục: đọc event metadata, đơn vị và định nghĩa weight. Chỉ cộng các weight có cùng ý nghĩa và cùng phạm vi.

### 13.3. Đếm duration event mà quên threshold

Khắc phục: ghi threshold và throttle trong báo cáo; gọi đó là count event vượt điều kiện lọc.

### 13.4. So sánh hai recording có settings khác nhau

Khắc phục: giữ cùng JDK, settings, threshold, sampling period, workload và duration khi so sánh. Nếu khác, ghi rõ và không xem tỷ lệ là so sánh trực tiếp.

### 13.5. So sánh recording có thời lượng khác nhau

Khắc phục: chuẩn hóa theo thời gian chỉ khi event stream và workload đủ tương đồng. Với sample, so sánh tỷ lệ/phân bố và sample count; với counter, dùng delta trên cửa sổ tương đương.

### 13.6. Không kiểm tra data loss

Khắc phục: xem recording warnings, data-loss event nếu có, file integrity và buffer/disk pressure. Ghi rõ giới hạn nếu không thể xác minh.

### 13.7. Instrumentation không bao phủ mọi code path

Khắc phục: đặt event tại boundary thống nhất, test success/failure/retry/cancel paths và đối chiếu với business counter.

## 14. Checklist đọc JFR sample và event count

- [ ] Đã xác định event đang đọc là sample, occurrence hay duration event?
- [ ] Sample period/frequency và recording duration đã được ghi?
- [ ] Execution sample được hiểu là phân bố hoạt động CPU, không phải call count?
- [ ] Allocation sample và weight được diễn giải theo metadata event?
- [ ] Threshold của duration event đã được xác nhận?
- [ ] Event throttle/rate limit đã được kiểm tra?
- [ ] Event có enabled trong toàn bộ recording không?
- [ ] Recording có bao phủ đủ khoảng thời gian cần đo?
- [ ] Có data loss, gap hoặc file bị cắt không?
- [ ] Event semantics có khớp với đơn vị nghiệp vụ cần đếm?
- [ ] Custom event có phát đúng một lần trên mọi code path cần đo?
- [ ] Counter/histogram có cùng định nghĩa và cùng cửa sổ thời gian?
- [ ] Overhead của sampling/instrumentation có được đánh giá?
- [ ] Báo cáo phân biệt rõ exact count và statistical estimate?

## 15. Những nhầm lẫn cần tránh

1. **Cho rằng execution sample count là method invocation count.** Một invocation dài có thể xuất hiện trong nhiều sample.
2. **Cho rằng method ít sample được gọi ít lần.** Method nhanh có thể được gọi rất nhiều nhưng chiếm ít CPU.
3. **Cho rằng allocation sample count là số object đã cấp phát.** Đây là mẫu allocation, không phải event cho mọi object.
4. **Cho rằng weight luôn là object size.** Weight có semantics riêng theo event và runtime, thường dùng làm trọng số ước lượng.
5. **Cho rằng event count trong JFR luôn là tổng thao tác thực tế.** Event có thể bị disable, threshold, throttle hoặc data loss.
6. **Cho rằng duration event count bao gồm mọi duration.** Threshold có thể loại bỏ thao tác ngắn.
7. **Cho rằng đặt threshold bằng zero giải quyết mọi thiếu hụt.** Event vẫn phải enabled, recording phải bao phủ và không mất dữ liệu.
8. **Cho rằng sampling period và duration threshold là một.** Một cái điều khiển tần suất lấy mẫu, cái kia lọc theo thời lượng.
9. **Cho rằng một occurrence event đại diện một request.** Chỉ đúng nếu semantics và instrumentation được thiết kế như vậy.
10. **Cho rằng số GC event là số object đã thu hồi.** Một GC event biểu diễn collection theo định nghĩa runtime.
11. **Cho rằng CPU samples phản ánh wall-clock latency.** Thread đang chờ có thể không xuất hiện như thread đang chạy CPU.
12. **Cho rằng sample tỷ lệ cao chứng minh method gây latency cho mọi request.** Cần đối chiếu trace và request metrics.
13. **Cho rằng tăng sample frequency luôn tốt.** Nó có thể tăng overhead và event volume.
14. **Cho rằng recording ngắn đủ đại diện workload.** Burst, batch và periodic task có thể bị bỏ lỡ.
15. **Cho rằng custom JFR event tự động tạo exact count.** Phải bật event, kiểm soát threshold/throttle, coverage và instrumentation.
16. **Cho rằng JFR thay thế metrics counter.** Counter phù hợp hơn cho số đếm nghiệp vụ ổn định.
17. **Cho rằng metrics counter giải thích được CPU hotspot.** Cần profiler/sample và trace để hiểu nguyên nhân.
18. **Cho rằng có thể cộng event count của các loại khác nhau.** Các event có đơn vị và semantics khác nhau.
19. **Cho rằng hai recording có thể so sánh dù settings khác nhau.** Sampling period, threshold và event set làm kết quả thay đổi.
20. **Cho rằng số event đã ghi luôn đầy đủ nếu file mở được.** Cần kiểm tra recording coverage và dấu hiệu data loss.

## Kết luận

JFR chứa cả mẫu thống kê, occurrence event và duration event có thể bị lọc bởi threshold. Execution samples giúp ước lượng phân bố CPU; allocation samples và weight giúp ước lượng allocation pressure. Số sample không phải số lần method được gọi hoặc số object đã tạo.

Event count chỉ có thể đại diện cho số lần một sự kiện xác định xảy ra khi semantics event khớp với điều cần đo, event được bật, không bị threshold/throttle loại bỏ, recording bao phủ đủ thời gian và không có data loss. Duration event có threshold chỉ đếm những thao tác vượt điều kiện ghi.

Khi cần số đếm nghiệp vụ đầy đủ, dùng application counter hoặc custom event có instrumentation được kiểm chứng. Dùng JFR sampling để tìm hotspot, allocation event để hiểu memory pressure, duration event để tìm thao tác chậm và trace/histogram để phân tích latency. Báo cáo luôn phải ghi rõ đâu là số đếm event, đâu là count sau lọc và đâu là ước lượng thống kê.
