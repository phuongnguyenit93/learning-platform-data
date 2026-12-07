# Cửa sổ theo số lượng bản ghi và theo thời gian

## Mục tiêu bài học

Trong **Dataflow Programming**, nhiều phép tính cần tổng hợp dữ liệu theo một nhóm có ranh giới rõ ràng. **Window (cửa sổ)** xác định tập bản ghi nào cùng tham gia một phép tính, ví dụ tổng doanh thu trong 5 phút gần nhất, số request trong 1.000 request liên tiếp hoặc trung bình nhiệt độ trong mỗi phút.

Hai cách xác định cửa sổ phổ biến là:

- **Count-based window:** nhóm theo số lượng bản ghi trong thứ tự mà operator nhận được.
- **Time-based window:** nhóm theo khoảng thời gian của timestamp, thường là event time hoặc processing time.

Hai loại này trả lời hai câu hỏi khác nhau. Count window bảo đảm mỗi nhóm có số bản ghi xác định; time window bảo đảm mỗi nhóm đại diện cho một khoảng thời gian xác định. Khi tốc độ dữ liệu thay đổi, số bản ghi trong một time window sẽ thay đổi; khi nguồn im lặng, count window có thể chưa đủ dữ liệu để tạo kết quả mới.

Sau bài học, người học có thể:

- Giải thích ranh giới và cách gán bản ghi vào count window và time window.
- Phân biệt tumbling, sliding và session windows.
- Tính số lượng bản ghi và độ chồng lấp giữa các cửa sổ.
- Phân biệt event time, processing time và ingestion time.
- Giải thích watermark, late event, allowed lateness và window cleanup.
- Chọn window phù hợp với yêu cầu nghiệp vụ và latency.
- Hiện thực cửa sổ count trượt và time window trong Java 17.
- Thiết kế state, checkpoint và kiểm thử các trường hợp biên của window.

## 1. Window dùng để làm gì?

Một stream có thể chứa các event đến liên tục:

~~~text
order-1, order-2, order-3, order-4, ...
~~~

Nếu cần tính tổng giá trị đơn hàng theo từng nhóm, operator phải xác định event nào thuộc cùng nhóm. Window tạo ranh giới để phép tổng hợp biết khi nào cần cập nhật hoặc phát kết quả.

~~~mermaid
flowchart LR
    S["Event stream"] --> W["Window assigner"]
    W --> A["Window state / aggregate"]
    A --> O["Window result"]
~~~

Ví dụ:

- Cứ 100 đơn hàng thì tính giá trị trung bình của nhóm đó.
- Mỗi 1 phút tính tổng số request.
- Mỗi 10 phút tính số người dùng duy nhất đã hoạt động.
- Trong 5 phút gần nhất, tính số lần lỗi của từng service.

Window không nhất thiết phải tạo một bản sao vật lý của mọi event. Runtime có thể giữ state tổng hợp, tham chiếu hoặc buffer tùy operator và yêu cầu khả năng cập nhật kết quả.

### Window khác micro-batch như thế nào?

Micro-batch gom dữ liệu để quyết định **khi nào xử lý một lô**. Window xác định **bản ghi nào thuộc cùng một nhóm tính toán**. Một micro-batch có thể chứa nhiều window hoặc một phần của nhiều window; một window event-time cũng có thể nhận event qua nhiều micro-batch.

Ví dụ một micro-batch chạy mỗi giây có thể chứa event thuộc các cửa sổ event-time 10:00–10:05 và 10:05–10:10. Ranh giới micro-batch không thay thế ranh giới nghiệp vụ của window.

## 2. Cửa sổ theo số lượng bản ghi (count-based window)

Count window nhóm dữ liệu theo thứ tự record mà operator quan sát được. Nó không cần đồng hồ để quyết định một nhóm đã đủ dữ liệu hay chưa.

### Tumbling count window

**Tumbling count window** có kích thước N và bước trượt bằng N. Các cửa sổ không chồng lấp:

~~~text
N = 3

Window 1: [r1, r2, r3]
Window 2: [r4, r5, r6]
Window 3: [r7, r8, r9]
~~~

Mỗi record thuộc đúng một cửa sổ nếu stream được xử lý liên tục và không có chính sách bỏ bản ghi. Khi đủ N record, operator có thể phát kết quả và bắt đầu nhóm kế tiếp.

### Sliding count window

**Sliding count window** có kích thước N và bước trượt S:

~~~text
N = 4, S = 2

Window 1: [r1, r2, r3, r4]
Window 2:       [r3, r4, r5, r6]
Window 3:             [r5, r6, r7, r8]
~~~

Khi S nhỏ hơn N, các cửa sổ chồng lấp. Một record có thể xuất hiện trong nhiều cửa sổ. Khi S bằng N, sliding count trở thành tumbling count. Khi S lớn hơn N, giữa các cửa sổ có khoảng record không thuộc cửa sổ nào.

### Công thức xác định cửa sổ

Đánh số record theo thứ tự từ 1. Với window size N và slide S, cửa sổ thứ k bắt đầu tại:

\[
start_k = 1 + (k-1)S
\]

và chứa các record:

\[
[start_k,\; start_k + N - 1]
\]

Cửa sổ đầu tiên được phát khi đã nhận đủ N record. Các cửa sổ tiếp theo được phát sau mỗi S record bổ sung.

### Ví dụ size và slide

| Size N | Slide S | Hành vi |
|---:|---:|---|
| 5 | 5 | Tumbling: nhóm 5 record không chồng lấp |
| 5 | 1 | Sliding: mỗi record mới tạo một cửa sổ 5 record gần nhất |
| 5 | 2 | Sliding: hai cửa sổ liên tiếp chia sẻ 3 record |
| 3 | 5 | Có khoảng trống: một số record không thuộc cửa sổ nào |

### Count window theo key

Trong pipeline nhiều khách hàng hoặc nhiều partition, window thường được tạo riêng cho từng key:

~~~text
key = customerId
size = 3

customer-A: [A1, A2, A3] -> window A-1
customer-B: [B1, B2, B3] -> window B-1
customer-A: [A4, A5, A6] -> window A-2
~~~

Mỗi key có bộ đếm và state riêng. Không được trộn record của các key khác nhau nếu phép tính yêu cầu tổng hợp độc lập theo key.

Count window cũng phụ thuộc vào thứ tự mà operator nhận record. Nếu nhiều producer hoặc partition được merge song song, thứ tự đến có thể khác nhau giữa các lần chạy. Nếu thứ tự nghiệp vụ quan trọng, cần sắp xếp hoặc tuần tự hóa theo key/sequence trước khi áp dụng count window.

## 3. Cửa sổ theo thời gian (time-based window)

Time window gán record vào một khoảng thời gian dựa trên timestamp. Khác với count window, số record trong mỗi cửa sổ phụ thuộc tốc độ đến của dữ liệu.

### Tumbling time window

**Tumbling time window** có độ dài T và bước trượt bằng T. Các cửa sổ liền nhau, không chồng lấp:

~~~text
T = 5 phút

[10:00, 10:05)
[10:05, 10:10)
[10:10, 10:15)
~~~

Ký hiệu [start, end) nghĩa là lấy mốc bắt đầu và loại mốc kết thúc. Một event có timestamp đúng 10:05 thuộc cửa sổ [10:05, 10:10), không thuộc cửa sổ [10:00, 10:05).

Các cửa sổ thường được căn theo một mốc (ví dụ epoch hoặc đầu phút/giờ), không nhất thiết bắt đầu tại thời điểm event đầu tiên đến.

### Sliding time window

**Sliding time window** có độ dài T và slide S:

~~~text
T = 10 phút, S = 5 phút

[10:00, 10:10)
       [10:05, 10:15)
              [10:10, 10:20)
~~~

Một event có thể thuộc nhiều cửa sổ. Với T=10 phút và S=5 phút, một event ở 10:07 thuộc cả [10:00, 10:10) và [10:05, 10:15).

Khi S nhỏ hơn T, các cửa sổ chồng lấp. Khi S bằng T, chúng trở thành tumbling windows. Khi S lớn hơn T, có khoảng thời gian không được cửa sổ nào bao phủ.

Nếu T/S không phải tỷ lệ nguyên, số cửa sổ mà một event thuộc về có thể thay đổi theo vị trí của event so với ranh giới; cần dùng thuật toán assigner cụ thể thay vì ước lượng bằng mắt.

### Session window

**Session window** nhóm các event gần nhau theo một khoảng im lặng tối đa G. Một session kết thúc khi không có event mới trong khoảng gap đã định:

~~~text
gap G = 5 phút

Events: 10:00, 10:01, 10:03, 10:12, 10:14

Session 1: [10:00, 10:03]  (gap tiếp theo 9 phút > 5 phút)
Session 2: [10:12, 10:14]  (session còn chờ gap để đóng)
~~~

Session window có ranh giới động. Event đến muộn có thể nối hai session trước đó thành một session dài hơn nếu timestamp và chính sách late data cho phép.

### So sánh các dạng time window

| Loại | Ranh giới | Có chồng lấp? | Ví dụ |
|---|---|---|---|
| Tumbling | Khoảng thời gian cố định, slide = T | Không | Tổng request mỗi phút |
| Sliding | Độ dài T, bước S | Có nếu S < T | Trung bình 10 phút cập nhật mỗi phút |
| Session | Khoảng im lặng giữa event | Có thể merge session | Phiên hoạt động của người dùng |

## 4. Event time, processing time và ingestion time

Time window cần biết timestamp nào được dùng để gán event.

| Khái niệm | Mốc thời gian | Ý nghĩa |
|---|---|---|
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo dữ liệu nguồn | Phù hợp phân tích theo thời gian nghiệp vụ |
| **Processing time** | Thời điểm operator xử lý event | Dễ triển khai, phản ánh thời gian runtime nhìn thấy dữ liệu |
| **Ingestion time** | Thời điểm hệ thống tiếp nhận event | Hữu ích để đo trễ đầu vào và vận hành |

Ví dụ một giao dịch xảy ra lúc 10:04:58 nhưng do mạng chậm tới pipeline lúc 10:06:10:

- Event-time window 10:00–10:05 sẽ gán giao dịch vào cửa sổ 10:00–10:05.
- Processing-time window có thể gán nó vào cửa sổ 10:05–10:10.
- Ingestion-time window cũng có thể dùng thời điểm tiếp nhận 10:06:10.

Nếu báo cáo doanh thu theo thời điểm giao dịch, event time thường phản ánh đúng nghiệp vụ hơn. Nếu đo tải mà worker thực sự tiếp nhận, processing time có thể phù hợp hơn.

### Đồng hồ và timezone

Các cửa sổ theo phút/giờ thường được căn theo UTC hoặc một timezone được quy định. Với cửa sổ ngày/tháng theo lịch địa phương, phải chú ý:

- Một ngày địa phương có thể dài 23 hoặc 25 giờ khi chuyển đổi daylight saving time ở những timezone có DST.
- Timestamp nên được lưu ở dạng instant/UTC; timezone chỉ dùng để xác định ranh giới lịch nghiệp vụ.
- Ranh giới tuần/tháng cần quy định ngày bắt đầu và timezone.
- Không dùng chuỗi giờ địa phương không có offset làm timestamp duy nhất nếu dữ liệu đi qua nhiều vùng.

## 5. Watermark và event đến muộn

Event time không bảo đảm event đến theo đúng thứ tự timestamp. Một event cũ có thể đến sau event mới do mạng, retry, partition hoặc thiết bị offline.

**Watermark** là mốc tiến độ event time mà runtime dùng để ước lượng rằng các event trước mốc đó đã phần lớn được quan sát. Watermark giúp quyết định khi nào một window có thể được phát kết quả, nhưng không phải bằng chứng tuyệt đối rằng sẽ không còn event muộn.

~~~mermaid
flowchart LR
    E["Events không theo thứ tự"] --> A["Assign event-time window"]
    A --> W["Watermark"]
    W --> T["Trigger window"]
    T --> O["Emit / update result"]
    O --> L["Late event policy"]
~~~

### Ví dụ event đến sai thứ tự

Window [10:00, 10:05):

| Event | Event time | Processing time đến |
|---|---|---|
| e1 | 10:01 | 10:01:02 |
| e2 | 10:04 | 10:04:03 |
| e3 | 10:02 | 10:06:00 |

e3 đến sau e2 nhưng vẫn thuộc window 10:00–10:05 theo event time. Nếu window đã phát kết quả, runtime cần chính sách xử lý late event.

### Allowed lateness

**Allowed lateness** là khoảng thời gian hệ thống tiếp tục giữ state để chấp nhận event muộn sau khi watermark đã đi qua end của window.

Ví dụ:

~~~text
Window end:       10:05
Allowed lateness: 30 giây
Cleanup time:     10:05:30
~~~

Trong khoảng từ watermark 10:05 tới trước 10:05:30, event thuộc window có thể được chấp nhận và làm thay đổi kết quả. Sau cleanup time, state có thể bị xóa và event đến sau thường bị drop hoặc đưa sang nhánh late-data.

Các runtime có thể phát kết quả on-time tại 10:05 rồi phát correction khi có late event, hoặc chờ tới hết allowed lateness mới phát kết quả cuối. Đây là lựa chọn trigger/output semantics; cần ghi rõ để downstream biết một kết quả có thể được cập nhật hay không.

### Các chính sách late data

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Drop | Bỏ event đến sau cleanup | Chấp nhận bỏ dữ liệu ngoài SLA |
| Side output | Đưa event muộn sang nhánh riêng | Cần audit hoặc xử lý thủ công |
| Update window | Cập nhật kết quả đã phát | Sink hỗ trợ upsert/correction |
| Reopen window | Mở lại state window | Có thể quản lý state và kết quả sửa đổi |
| Replay | Chạy lại từ checkpoint/source log | Cần kết quả chính xác sau sự cố hoặc dữ liệu đến rất muộn |

Không nên đặt allowed lateness quá lớn mà không tính state retention. Nhiều window và key được giữ lâu sẽ làm tăng bộ nhớ hoặc dung lượng state backend.

## 6. Trigger và vòng đời window

Window assigner xác định event thuộc cửa sổ nào. Trigger quyết định khi nào runtime phát kết quả; hai trách nhiệm này khác nhau.

Một window có thể có các mốc:

1. **Create:** event đầu tiên làm state của window xuất hiện.
2. **Early firing:** phát kết quả tạm thời trước khi watermark tới end.
3. **On-time firing:** phát kết quả khi watermark vượt end theo quy tắc runtime.
4. **Late firing:** phát bản cập nhật khi late event tới trong allowed lateness.
5. **Cleanup:** xóa state sau khi hết thời gian giữ.

~~~mermaid
flowchart LR
    C["Create window"] --> E["Optional early result"]
    E --> O["On-time result"]
    O --> L["Optional late updates"]
    L --> X["Cleanup state"]
~~~

Không phải framework nào cũng dùng đúng tên hoặc đủ các pha này. Nhưng khi thiết kế pipeline, phải xác định rõ kết quả phát một lần hay nhiều lần và state tồn tại tới khi nào.

### Output có thể được cập nhật

Nếu window đã phát tổng doanh thu 1.000.000 đồng, rồi một event muộn trị giá 200.000 đồng được chấp nhận:

~~~text
on-time result: 1.000.000
late update:    1.200.000
~~~

Sink phải biết bản cập nhật này thay thế kết quả trước hay cộng thêm 200.000. Nếu cộng thêm một cách mù quáng trong khi runtime gửi lại tổng mới, kết quả sẽ bị nhân đôi. Có thể dùng window key + version/revision hoặc upsert theo window identity.

## 7. Count window và time window: chọn theo yêu cầu

| Yêu cầu | Count window | Time window |
|---|---|---|
| Mỗi nhóm có đúng N record | Phù hợp | Không bảo đảm |
| Tổng hợp theo phút/giờ/ngày | Không phản ánh thời gian | Phù hợp |
| Nguồn có tốc độ thay đổi lớn | Thời gian của nhóm thay đổi | Kích thước nhóm thay đổi |
| Nguồn tạm ngừng phát | Không đủ N thì không phát nhóm mới | Window thời gian vẫn trôi |
| Phát kết quả sau mỗi S record | Sliding count | Không cần đồng hồ |
| Tính doanh thu theo thời điểm giao dịch | Không phù hợp nếu chỉ dựa thứ tự | Event-time window |
| Lấy N mẫu gần nhất | Sliding count | Sliding time nếu cần khoảng thời gian |
| Đếm hoạt động trong phiên người dùng | Có thể không phản ánh khoảng im lặng | Session window |

### Một số câu hỏi để chọn

- Nghiệp vụ yêu cầu đủ N record hay yêu cầu đúng một khoảng thời gian?
- Timestamp nào là nguồn sự thật: event time, ingestion time hay processing time?
- Event có thể đến muộn hoặc sai thứ tự bao lâu?
- Kết quả cần phát ngay, định kỳ hay sau khi cửa sổ được chốt?
- Một event có thể thuộc nhiều cửa sổ không?
- Window state cần giữ bao lâu và có thể cập nhật sau khi phát không?
- Có cần tách window theo key, tenant hoặc partition không?

Có thể kết hợp count và time trong một policy trigger, ví dụ flush khi đủ 500 record hoặc sau 200 ms. Tuy nhiên đó là chính sách flush/micro-batch; cần phân biệt với việc gán event vào event-time windows.

## 8. State và tối ưu phép tổng hợp

Window operator thường cần state để tính kết quả. Cách lưu state phụ thuộc phép tổng hợp:

| Phép tính | State tối thiểu thường dùng | Cập nhật khi thêm event |
|---|---|---|
| Count | count | Tăng 1 |
| Sum | sum | Cộng giá trị mới |
| Average | sum và count | Cộng giá trị, tăng count |
| Min/Max | Cấu trúc dữ liệu có thứ tự hoặc multiset | Cập nhật cực trị và loại phần tử hết hạn |
| Distinct count | Set hoặc cấu trúc xác suất | Thêm khóa đã thấy |
| Percentile | Sketch/histogram hoặc dữ liệu có thứ tự | Cập nhật cấu trúc thống kê |

Với sliding window, event cũ sẽ rời khỏi cửa sổ. Sum và count có thể cập nhật bằng cách trừ/bớt event bị loại; min/max cần cấu trúc hỗ trợ xóa phần tử cũ hoặc tính lại.

### Ví dụ rolling average

Window gồm 3 giá trị gần nhất:

~~~text
Input:  10, 20, 30, 40

Window 1: [10, 20, 30] -> average = 20
Window 2: [20, 30, 40] -> average = 30
~~~

Có thể giữ sum:

~~~text
sum ban đầu = 10 + 20 + 30 = 60
nhận 40, loại 10:
sum mới = 60 - 10 + 40 = 90
average = 90 / 3 = 30
~~~

Không cần tính lại tổng từ đầu nếu operator biết chính xác phần tử vừa vào và vừa ra.

### Window theo key và state cardinality

Nếu có 1 triệu customer key và mỗi key có nhiều time window đang mở, state có thể rất lớn. Cần:

- Giới hạn số key/window đang hoạt động.
- Xóa state sau cleanup.
- Dùng TTL phù hợp với allowed lateness và yêu cầu replay.
- Theo dõi số window đang mở, state bytes và số late event.
- Chọn key có cardinality phù hợp; tránh partition theo field gần như duy nhất nếu không cần.

## 9. Java 17: sliding count window

Ví dụ sau tạo sliding count window với size N và slide S. Mỗi khi đủ dữ liệu cho một cửa sổ mới, chương trình phát một snapshot của các record trong cửa sổ.

~~~java
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

record Event(long id, Instant eventTime, long amount) {}

class SlidingCountWindow {
    private final int size;
    private final int slide;
    private long seen;
    private final Deque<Event> records = new ArrayDeque<>();

    SlidingCountWindow(int size, int slide) {
        if (size <= 0 || slide <= 0) {
            throw new IllegalArgumentException("size and slide must be positive");
        }
        this.size = size;
        this.slide = slide;
    }

    void accept(Event event) {
        seen++;
        records.addLast(event);

        while (records.size() > size) {
            records.removeFirst();
        }

        if (seen >= size && (seen - size) % slide == 0) {
            emit(List.copyOf(records));
        }
    }

    private void emit(List<Event> window) {
        long sum = window.stream().mapToLong(Event::amount).sum();
        System.out.printf(
            "count window: ids=%s, sum=%d%n",
            window.stream().map(Event::id).toList(),
            sum
        );
    }
}

public class CountWindowDemo {
    public static void main(String[] args) {
        SlidingCountWindow window = new SlidingCountWindow(3, 1);
        for (int i = 1; i <= 5; i++) {
            window.accept(new Event(
                i, Instant.now(), i * 10L
            ));
        }
    }
}
~~~

Với size=3, slide=1, các cửa sổ lần lượt chứa [1,2,3], [2,3,4], [3,4,5]. Đổi slide=3 sẽ tạo các tumbling count windows. Đổi slide=2 sẽ phát cửa sổ đầu khi đủ 3 record rồi phát lại sau mỗi 2 record.

Ví dụ dùng một stream tuần tự. Trong hệ thống phân tán, nếu muốn count window toàn cục, cần định nghĩa cách sắp thứ tự và phối hợp giữa partition; nếu không, thường mỗi partition/key sẽ có count window riêng.

## 10. Java 17: tumbling event-time window có allowed lateness

Ví dụ sau gom tổng giá trị theo cửa sổ event-time có độ dài cố định. Watermark tăng đơn điệu; event muộn vẫn được chấp nhận trước cleanup time. Chỉ khi watermark qua end + allowed lateness, cửa sổ mới phát kết quả cuối và xóa state.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;

record TimedValue(Instant eventTime, long amount) {}

class EventTimeTumblingSum {
    private final long windowMillis;
    private final long allowedLatenessMillis;
    private final Map<Long, Long> sums = new HashMap<>();
    private long watermarkMillis = Long.MIN_VALUE;

    EventTimeTumblingSum(Duration window, Duration allowedLateness) {
        this.windowMillis = window.toMillis();
        this.allowedLatenessMillis = allowedLateness.toMillis();
        if (windowMillis <= 0 || allowedLatenessMillis < 0) {
            throw new IllegalArgumentException("Invalid window configuration");
        }
    }

    void onEvent(TimedValue event) {
        long timestamp = event.eventTime().toEpochMilli();
        long start = Math.multiplyExact(
            Math.floorDiv(timestamp, windowMillis), windowMillis
        );
        long end = Math.addExact(start, windowMillis);
        long cleanupAt = Math.addExact(end, allowedLatenessMillis);

        if (cleanupAt <= watermarkMillis) {
            System.out.println("Too late: " + event);
            return;
        }

        sums.merge(start, event.amount(),
            (left, right) -> Math.addExact(left, right));
    }

    void advanceWatermark(long newWatermarkMillis) {
        if (newWatermarkMillis < watermarkMillis) {
            throw new IllegalArgumentException("Watermark must not move backwards");
        }
        watermarkMillis = newWatermarkMillis;

        Iterator<Map.Entry<Long, Long>> iterator =
            sums.entrySet().iterator();
        while (iterator.hasNext()) {
            Map.Entry<Long, Long> entry = iterator.next();
            long start = entry.getKey();
            long end = Math.addExact(start, windowMillis);
            long cleanupAt = Math.addExact(end, allowedLatenessMillis);

            if (cleanupAt <= watermarkMillis) {
                System.out.printf(
                    "Final window [%s, %s): sum=%d%n",
                    Instant.ofEpochMilli(start),
                    Instant.ofEpochMilli(end),
                    entry.getValue()
                );
                iterator.remove();
            }
        }
    }
}

public class EventTimeWindowDemo {
    public static void main(String[] args) {
        EventTimeTumblingSum windows = new EventTimeTumblingSum(
            Duration.ofMinutes(5),
            Duration.ofSeconds(30)
        );

        windows.onEvent(new TimedValue(
            Instant.parse("2026-12-06T10:01:00Z"), 100
        ));
        windows.onEvent(new TimedValue(
            Instant.parse("2026-12-06T10:04:00Z"), 200
        ));

        // Watermark qua end 10:05 nhưng chưa qua cleanup 10:05:30.
        windows.advanceWatermark(
            Instant.parse("2026-12-06T10:05:10Z").toEpochMilli()
        );

        // Event đến muộn theo watermark nhưng vẫn trong allowed lateness.
        windows.onEvent(new TimedValue(
            Instant.parse("2026-12-06T10:02:00Z"), 50
        ));

        // Sau cleanup, phát tổng cuối cùng 350 và xóa state.
        windows.advanceWatermark(
            Instant.parse("2026-12-06T10:05:30Z").toEpochMilli()
        );
    }
}
~~~

Trong ví dụ:

- Timestamp được căn theo epoch và window là khoảng nửa mở [start, end).
- Event 10:02 đến sau khi watermark đã qua 10:05 vẫn được chấp nhận vì cleanup chưa tới.
- Khi watermark đạt 10:05:30, window phát tổng cuối 350 và state bị xóa.
- Code chỉ phát kết quả cuối; nó không phát on-time result hoặc correction trước cleanup.

Đây là ví dụ minh họa cho một luồng đơn giản, không phải implementation đầy đủ của một framework phân tán. Watermark production thường được tạo từ tiến độ của source/partition và cần quy tắc xử lý idle partition, checkpoint, restart và out-of-order data.

## 11. Kiểm thử và quan sát window

### Các trường hợp cần kiểm thử

1. Count window vừa đủ N record và record thứ N+1.
2. Sliding count với S=1, S=N và S>N.
3. Count window theo nhiều key và nhiều partition.
4. Event time đúng tại start và đúng tại end của time window.
5. Event đến đúng thứ tự và sai thứ tự timestamp.
6. Event tới trước, đúng và sau cleanup time.
7. Watermark không tăng, tăng đều và nhảy qua nhiều window.
8. Window không có event trong một khoảng thời gian.
9. Session window được nối bởi event đến muộn.
10. Restart khi window state chưa được phát kết quả cuối.
11. Duplicate event được gửi lại trong cùng window.
12. Payload có kích thước lớn và số lượng key/window tăng cao.

### Invariant cần kiểm tra

- Count window có đúng size và slide đã cấu hình.
- Tumbling windows không chồng lấp; sliding windows chồng lấp đúng theo slide.
- Time window dùng đúng timestamp và quy tắc [start, end).
- Watermark không đi lùi.
- Event sau cleanup được xử lý theo late-data policy.
- Window state chỉ bị xóa sau thời điểm cleanup đã định nghĩa.
- Kết quả cập nhật không bị cộng trùng khi retry/replay.
- State và checkpoint được phục hồi nhất quán.

### Metrics nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| `windows_open` | Số window đang giữ state |
| `window_records` | Số record trong window |
| `window_bytes` | Dung lượng state/payload của window |
| `window_emit_total` | Số kết quả window đã phát |
| `window_latency_seconds` | Thời gian từ event tới khi window phát |
| `watermark_lag_seconds` | Khoảng cách giữa processing progress và event-time watermark |
| `late_events_total` | Số event đến muộn |
| `dropped_late_events_total` | Số late event bị loại |
| `window_cleanup_total` | Số window state đã được dọn |
| `duplicate_events_total` | Số event trùng bị phát hiện |

Với window theo key có cardinality lớn, không dùng key riêng lẻ làm metric label. Dùng metric theo operator, partition hoặc nhóm kết quả; key cụ thể có thể ghi trong log/tracing có kiểm soát.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng count window để báo cáo theo phút | Thời lượng thực của mỗi nhóm thay đổi theo tốc độ nguồn | Dùng event-time hoặc processing-time window đúng nghiệp vụ |
| Dùng time window khi yêu cầu đủ N record | Một số cửa sổ thiếu hoặc thừa record | Dùng count window |
| Nhầm event time với processing time | Event muộn bị gán sai cửa sổ nghiệp vụ | Giữ timestamp nguồn và chọn time semantics |
| Không quy định timezone | Báo cáo ngày/giờ lệch giữa môi trường | Căn UTC hoặc timezone nghiệp vụ rõ ràng |
| Coi watermark là bảo đảm tuyệt đối | Late event bị bỏ qua ngoài dự kiến | Định nghĩa allowed lateness và late-data policy |
| Giữ state quá lâu | State backend và memory tăng | Cleanup/TTL theo contract |
| Phát correction nhưng sink cộng dồn | Kết quả bị nhân đôi | Upsert theo window key/version |
| Sliding window sao chép mọi record | Tốn bộ nhớ theo mức chồng lấp | Incremental aggregation hoặc chia sẻ state |
| Không tách state theo key | Dữ liệu khách hàng/tenant bị trộn | Keyed window |
| Không checkpoint window state | Restart làm mất hoặc tính lại sai kết quả | Snapshot state cùng source position |

## 13. Bài tập vận dụng

### Bài 1 — Tumbling count

Có 17 record và tumbling count window size 5. Có bao nhiêu cửa sổ đầy đủ? Còn bao nhiêu record chưa đủ thành một cửa sổ? Đề xuất cách xử lý phần dư khi source kết thúc.

**Gợi ý:** có 3 cửa sổ đầy đủ và 2 record còn lại. Có thể flush partial window, lưu chờ batch tiếp theo hoặc bỏ theo contract; cần nêu rõ chính sách.

### Bài 2 — Sliding count

Window size N=4, slide S=2. Viết ba cửa sổ đầu tiên và cho biết mỗi record nằm trong bao nhiêu cửa sổ. Điều gì thay đổi nếu S=5?

**Gợi ý:** [1,2,3,4], [3,4,5,6], [5,6,7,8]; các record ở vùng chồng lấp có thể thuộc hai cửa sổ. Với S=5, có một record gap giữa các cửa sổ.

### Bài 3 — Tumbling time

Một event có timestamp đúng 12:15:00. Với cửa sổ 5 phút dạng [start,end), event thuộc window nào? Nếu timezone nghiệp vụ là Asia/Ho_Chi_Minh, hệ thống nên lưu timestamp và căn cửa sổ ra sao?

### Bài 4 — Late event

Window kết thúc 10:05, watermark hiện tại là 10:05:10, allowed lateness là 30 giây. Một event có event time 10:02 đến lúc 10:05:20. Event được chấp nhận hay bị loại? Điều gì xảy ra khi watermark đạt 10:05:30?

**Gợi ý:** event còn trong allowed lateness nên được chấp nhận; tại cleanup, phát kết quả cuối theo semantics đã chọn rồi xóa state.

### Bài 5 — Count hay time?

Thiết kế hai phép đo cho hệ thống API: (a) tính tỷ lệ lỗi trong mỗi 1.000 request, (b) cảnh báo nếu có hơn 100 lỗi trong một phút. Chọn loại window và timestamp phù hợp cho từng phép đo.

### Bài 6 — Window theo key

Một hệ thống tính tổng giao dịch theo merchantId mỗi 5 phút. Hãy xác định key, window type, timestamp, watermark/allowed lateness, sink update semantics và cách cleanup state. Phân tích tác động khi số merchant tăng gấp 10 lần.

### Checklist trước khi triển khai window

- Window được xác định theo số record hay theo thời gian?
- Tumbling, sliding hay session phù hợp với yêu cầu?
- Size và slide có đúng với định nghĩa nghiệp vụ không?
- Record được gán theo thứ tự đến hay theo event timestamp?
- Timezone và ranh giới [start,end) đã rõ chưa?
- Watermark được tạo từ đâu và xử lý idle partition thế nào?
- Allowed lateness và late-data policy là gì?
- Kết quả phát một lần hay có thể được cập nhật?
- Sink có upsert/version để tránh cộng trùng correction không?
- State có được partition theo key và cleanup đúng hạn không?
- Checkpoint có giữ window state cùng source position không?
- Metrics có theo dõi open windows, watermark lag, late event và state size không?

Count window phù hợp khi nghiệp vụ định nghĩa nhóm bằng **số lượng bản ghi**. Time window phù hợp khi nghiệp vụ định nghĩa nhóm bằng **khoảng thời gian**. Tumbling, sliding và session xác định hình dạng cửa sổ; event time, processing time, watermark và allowed lateness xác định cách xử lý dữ liệu theo thời gian thực tế. Khi chọn đúng các semantics này và quản lý state theo vòng đời cửa sổ, pipeline có thể tổng hợp dữ liệu liên tục mà vẫn kiểm soát được độ trễ, bộ nhớ và kết quả khi event đến muộn.
