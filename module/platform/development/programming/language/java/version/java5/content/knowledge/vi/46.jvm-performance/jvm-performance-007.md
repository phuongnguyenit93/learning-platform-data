# Phân biệt nanoTime với đồng hồ ngày giờ

## 1. Bối cảnh và mục tiêu

Khi đo thời gian thực thi, đặt timeout hoặc ghi timestamp cho log, Java cung cấp hai nguồn thời gian có mục đích khác nhau:

- **System.currentTimeMillis()** trả về thời gian đồng hồ hệ thống theo milliseconds kể từ epoch Unix (00:00:00 UTC ngày 1/1/1970). Đây là thời gian lịch, phù hợp để tạo timestamp và hiển thị ngày giờ.
- **System.nanoTime()** trả về giá trị từ nguồn đo thời gian đơn điệu có độ phân giải cao của runtime. Mốc gốc không được xác định theo epoch; chỉ hiệu giữa hai lần đọc trong cùng một tiến trình mới có ý nghĩa để đo khoảng thời gian.

Hai phương thức cùng trả về long, nhưng không thể thay thế cho nhau. Dùng đồng hồ ngày giờ để đo duration có thể cho kết quả sai khi đồng hồ hệ thống được điều chỉnh. Dùng nanoTime() làm timestamp sẽ tạo ra một con số không thể diễn giải thành ngày giờ.

System.nanoTime() được đưa vào từ Java 5 và vẫn là lựa chọn chuẩn để đo elapsed time trong Java hiện đại. Bài học này phân biệt thời gian lịch với thời gian đơn điệu, cách tính duration an toàn, cách xây dựng timeout và các giới hạn khi benchmark.

Sau bài học, bạn có thể:

- Chọn đúng API cho timestamp, duration và timeout.
- Hiểu vì sao nanoTime() không phải timestamp epoch.
- Tính hiệu thời gian bằng phép trừ an toàn trước khi đổi đơn vị.
- Tránh lỗi khi đồng hồ hệ thống nhảy tiến hoặc lùi.
- Viết timeout có khả năng chịu overflow của bộ đếm.
- Phân biệt đơn vị nanosecond với độ chính xác thực tế của clock.
- Thiết kế phép đo hiệu năng có warm-up và nhiều mẫu.
- Không so sánh hoặc truyền giá trị nanoTime() giữa các JVM/máy khác nhau.

## 2. Hai loại thời gian giải quyết hai bài toán khác nhau

| Nhu cầu | API phù hợp | Lý do |
| --- | --- | --- |
| Ghi thời điểm sự kiện xảy ra | System.currentTimeMillis() | Giá trị quy chiếu epoch, có thể đổi thành ngày giờ. |
| Hiển thị ngày giờ cho người dùng | API ngày giờ dựa trên wall clock | Cần thời gian lịch và múi giờ hiển thị. |
| Đo thời gian một thao tác chạy | System.nanoTime() | Dùng hiệu giữa hai lần đọc từ clock đơn điệu. |
| Đo thời gian chờ hoặc timeout | System.nanoTime() | Không bị ảnh hưởng trực tiếp bởi việc chỉnh đồng hồ lịch. |
| Đo khoảng thời gian trong cùng JVM | System.nanoTime() | Không cần biết mốc gốc của bộ đếm. |
| Đồng bộ timestamp giữa các hệ thống | Wall-clock timestamp và cơ chế đồng bộ clock | nanoTime() không phải mốc thời gian dùng chung giữa các máy. |

Có thể nhớ ngắn gọn:

- **Wall clock** trả lời: “Sự kiện xảy ra lúc mấy giờ?”
- **Monotonic clock** trả lời: “Đã trôi qua bao lâu?”

Không dùng currentTimeMillis() để đo duration chỉ vì kết quả dễ đọc. Không dùng nanoTime() để tạo ngày giờ chỉ vì đơn vị của nó nhỏ hơn.

## 3. currentTimeMillis(): đồng hồ ngày giờ

System.currentTimeMillis() trả về số milliseconds kể từ epoch Unix:

~~~java
long timestampMillis = System.currentTimeMillis();
System.out.println("Epoch milliseconds: " + timestampMillis);
~~~

Giá trị này là timestamp tuyệt đối theo epoch, không phải thời gian địa phương. Múi giờ chỉ được áp dụng khi chuyển timestamp thành chuỗi ngày giờ để hiển thị.

Ví dụ:

~~~java
import java.text.SimpleDateFormat;
import java.util.Date;

long eventTime = System.currentTimeMillis();
Date date = new Date(eventTime);
SimpleDateFormat formatter =
        new SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS");

System.out.println(formatter.format(date));
~~~

Đoạn ví dụ dùng API có trong Java 5 để minh họa hiển thị. SimpleDateFormat có trạng thái và không thread-safe; nếu dùng trong ứng dụng đa luồng, tạo formatter riêng theo thread/request hoặc đồng bộ hóa việc sử dụng. Trong Java hiện đại có thể dùng java.time (từ Java 8) với Instant và DateTimeFormatter; đây là API bổ sung sau Java 5.

### 3.1. Wall clock có thể thay đổi

currentTimeMillis() dựa trên đồng hồ hệ thống. Giá trị có thể nhảy tiến hoặc lùi do:

- Đồng bộ thời gian bằng NTP hoặc dịch vụ tương tự.
- Quản trị viên chỉnh đồng hồ.
- Máy ảo hoặc môi trường chạy điều chỉnh clock.
- Đồng hồ phần cứng hoặc hệ điều hành hiệu chỉnh sai lệch.

Ví dụ, ứng dụng đọc currentTimeMillis() lúc bắt đầu, sau đó đồng hồ hệ thống bị chỉnh lùi 5 giây. Lần đọc sau có thể nhỏ hơn lần đầu, khiến phép trừ duration âm dù thao tác thực tế vẫn chạy tiến về phía trước.

Ngược lại, nếu đồng hồ bị chỉnh tiến, phép đo có thể lớn hơn thời gian thực tế. Vì thế wall clock không phải lựa chọn phù hợp để đo thời gian trôi qua.

### 3.2. Timestamp không mang theo múi giờ

currentTimeMillis() biểu diễn một thời điểm theo epoch milliseconds. Nó không chứa timezone hoặc định dạng hiển thị. Hai máy ở hai múi giờ khác nhau vẫn có thể biểu diễn cùng một epoch timestamp; khác biệt chỉ xuất hiện khi chuyển sang giờ địa phương.

Khi lưu timestamp, nên lưu một giá trị thời điểm thống nhất như epoch milliseconds hoặc định dạng chuẩn UTC. Chỉ áp dụng múi giờ khi hiển thị cho người dùng hoặc xử lý quy tắc lịch.

## 4. nanoTime(): nguồn đo thời gian đơn điệu

System.nanoTime() trả về giá trị của nguồn thời gian có độ phân giải cao nhất mà JVM sử dụng để đo thời gian trôi qua:

~~~java
long start = System.nanoTime();

doWork();

long elapsed = System.nanoTime() - start;
System.out.println("Elapsed (ns): " + elapsed);
~~~

Mốc gốc của nanoTime() là tùy ý. Nó không phải 1/1/1970, không phải thời điểm JVM khởi động và không có ý nghĩa để chuyển trực tiếp thành ngày giờ. Giá trị có thể âm; không được giả định một lần đọc luôn lớn hơn 0.

Điều cần quan tâm là hiệu giữa hai lần đọc:

~~~java
long start = System.nanoTime();
// Thực hiện công việc
long elapsedNanos = System.nanoTime() - start;
~~~

Phép trừ này cho biết thời lượng đã trôi qua theo clock đơn điệu, miễn là khoảng đo nhỏ hơn giới hạn biểu diễn của hiệu long (xấp xỉ 292 năm). Với timeout và benchmark thông thường, điều kiện này được đáp ứng.

### 4.1. Đơn vị nanosecond không đồng nghĩa độ chính xác một nanosecond

Tên API và đơn vị trả về là nanosecond, nhưng điều đó không bảo đảm clock có độ phân giải hoặc độ chính xác thực tế là một nanosecond. Độ phân giải phụ thuộc hệ điều hành, phần cứng, JVM và môi trường ảo hóa.

Ví dụ, nhiều lần đọc liên tiếp có thể trả cùng giá trị; hoặc giá trị chỉ thay đổi theo bước lớn hơn một nanosecond. API cho phép biểu diễn kết quả bằng nanosecond, nhưng không hứa phép đo chính xác đến từng nanosecond.

Phân biệt:

- **Unit (đơn vị):** cách biểu diễn kết quả, ở đây là nanosecond.
- **Resolution (độ phân giải):** bước nhỏ nhất mà clock có thể phân biệt trong môi trường đó.
- **Accuracy (độ chính xác):** mức gần với thời gian thực tế.

Không suy ra độ phân giải hoặc độ chính xác chỉ từ tên đơn vị.

## 5. Ví dụ sai: dùng currentTimeMillis để đo duration

Đoạn sau có thể cho kết quả sai khi wall clock bị điều chỉnh:

~~~java
long start = System.currentTimeMillis();

doWork();

long elapsedMillis = System.currentTimeMillis() - start;
~~~

Vấn đề không nằm ở phép trừ milliseconds, mà ở nguồn clock có thể nhảy tiến/lùi. Phép đo có thể âm hoặc tăng đột biến dù thao tác không có hành vi tương ứng.

Đối với duration, hãy dùng:

~~~java
long start = System.nanoTime();

doWork();

long elapsedNanos = System.nanoTime() - start;
long elapsedMillis = elapsedNanos / 1000000L;
~~~

Chỉ đổi sang milliseconds sau khi đã tính hiệu nanosecond. Nếu chia hai timestamp nanoTime() riêng lẻ rồi mới trừ, phép chia có thể làm mất phần lẻ và tạo sai số lớn hơn.

## 6. Đổi đơn vị bằng TimeUnit

Java 5 cung cấp java.util.concurrent.TimeUnit để chuyển đổi đơn vị và làm code dễ đọc:

~~~java
import java.util.concurrent.TimeUnit;

long elapsedNanos = System.nanoTime() - start;
long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

System.out.println("Elapsed ms: " + elapsedMillis);
~~~

Các đơn vị thường dùng:

| Đơn vị | Hằng số |
| --- | --- |
| Nanosecond | TimeUnit.NANOSECONDS |
| Microsecond | TimeUnit.MICROSECONDS |
| Millisecond | TimeUnit.MILLISECONDS |
| Second | TimeUnit.SECONDS |
| Minute | TimeUnit.MINUTES |

TimeUnit làm rõ đơn vị ở cả hai phía của phép chuyển đổi. Các phép chuyển đổi sang đơn vị lớn hơn thường bỏ phần lẻ; ví dụ 1.500.000 nanosecond đổi sang milliseconds cho kết quả 1 millisecond.

Không nhầm việc đổi đơn vị với tăng độ chính xác. Nếu clock chỉ phân giải được theo bước microsecond, chuyển kết quả sang nanosecond cũng không tạo thêm thông tin thời gian.

## 7. Đo một thao tác và báo cáo kết quả

Một mẫu đo đơn giản:

~~~java
long start = System.nanoTime();
long result = calculate();
long elapsed = System.nanoTime() - start;

System.out.println("Result: " + result);
System.out.println("Elapsed ns: " + elapsed);
~~~

Trong ứng dụng thực tế, nên tách việc đo khỏi logic nghiệp vụ:

~~~java
public long measureOperation() {
    long start = System.nanoTime();
    performOperation();
    return System.nanoTime() - start;
}
~~~

Hãy ghi rõ đơn vị trong tên biến và metric, ví dụ elapsedNanos, durationMillis hoặc timeoutNanos. Tránh tên mơ hồ như time hoặc duration nếu hệ thống có nhiều đơn vị.

### 7.1. Không đo nhầm phần việc nằm ngoài phạm vi

Đặt điểm bắt đầu và kết thúc quanh đúng phần cần đo. Nếu tạo dữ liệu đầu vào, mở file hoặc kết nối database nằm ngoài mục tiêu benchmark, hãy thực hiện chúng trước điểm bắt đầu. Nếu mục tiêu là đo toàn bộ request end-to-end, các bước đó có thể thuộc phạm vi và cần được giữ lại.

Không thêm logging, format chuỗi hoặc ghi file vào vùng đo nếu chúng không phải một phần của workload cần đánh giá. Những thao tác phụ có thể chi phối kết quả của tác vụ rất ngắn.

## 8. Viết timeout an toàn bằng nanoTime

Một cách phổ biến là ghi thời điểm bắt đầu và so sánh hiệu thời gian đã trôi qua với timeout:

~~~java
long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(500);
long start = System.nanoTime();

while (!conditionSatisfied()) {
    if (System.nanoTime() - start >= timeoutNanos) {
        throw new RuntimeException("Operation timed out");
    }

    doSmallStep();
}
~~~

So sánh now - start >= timeout an toàn hơn việc tạo một deadline tuyệt đối rồi so sánh now >= deadline. Bộ đếm nanoTime() có thể tràn qua biên long; phép trừ elapsed vẫn cho kết quả đúng khi thời lượng cần đo nhỏ hơn khoảng nửa miền long.

Trong code production, cần xác thực timeout không âm và giới hạn timeout trong khoảng nhỏ hơn Long.MAX_VALUE nanosecond. Những timeout thực tế như milliseconds, seconds hoặc minutes nằm rất xa giới hạn này.

### 8.1. Hàm kiểm tra timeout có thể tái sử dụng

~~~java
public final class Deadline {
    private final long startNanos;
    private final long timeoutNanos;

    public Deadline(long timeout, TimeUnit unit) {
        if (timeout < 0) {
            throw new IllegalArgumentException("timeout must be non-negative");
        }
        if (unit == null) {
            throw new IllegalArgumentException("unit is required");
        }
        long converted = unit.toNanos(timeout);
        if (converted == Long.MAX_VALUE) {
            throw new IllegalArgumentException("timeout is too large");
        }
        this.startNanos = System.nanoTime();
        this.timeoutNanos = converted;
    }

    public boolean isExpired() {
        return System.nanoTime() - startNanos >= timeoutNanos;
    }
}
~~~

Ví dụ minh họa cách đóng gói timeout. Trong ứng dụng thực tế, kiểm tra unit khác null và quy định rõ ý nghĩa timeout bằng 0. TimeUnit có khả năng bão hòa khi chuyển giá trị quá lớn; nếu ứng dụng chấp nhận giá trị đầu vào không giới hạn, cần kiểm tra và áp dụng giới hạn nghiệp vụ trước khi tạo deadline.

Không dùng currentTimeMillis() cho timeout nội bộ vì chỉnh giờ hệ thống có thể làm timeout hết hạn quá sớm hoặc quá muộn.

## 9. Tránh lỗi overflow khi đo duration

nanoTime() trả về long; giá trị tăng theo thời gian nhưng cuối cùng có thể wrap quanh miền biểu diễn. Không viết:

~~~java
long deadline = System.nanoTime() + timeoutNanos;
if (System.nanoTime() >= deadline) {
    // ...
}
~~~

So sánh trực tiếp với deadline có thể sai khi phép cộng hoặc bộ đếm đi qua biên long.

Ưu tiên:

~~~java
long start = System.nanoTime();

// ...

if (System.nanoTime() - start >= timeoutNanos) {
    // Timeout đã hết.
}
~~~

Phép trừ này vẫn đúng qua overflow của bộ đếm nếu khoảng thời gian cần đo nhỏ hơn 2^63 nanosecond. 2^63 nanosecond tương đương khoảng 292 năm; một timeout ứng dụng nên nhỏ hơn giới hạn này rất nhiều.

Không dùng phép trừ này để so sánh hai giá trị đến từ hai nguồn clock khác nhau hoặc hai lần chạy JVM không liên quan.

## 10. nanoTime không phải CPU time

nanoTime() đo thời gian trôi qua (elapsed/wall duration) giữa hai điểm. Trong khoảng đó, thread có thể:

- Đang chạy trên CPU.
- Bị scheduler tạm dừng.
- Chờ lock hoặc I/O.
- Bị GC hoặc hoạt động hệ thống khác làm chậm.
- Chờ thread khác hoàn thành công việc.

Vì vậy, elapsed time không bằng CPU time mà thread thực sự tiêu thụ. Nếu câu hỏi là “thread dùng bao nhiêu CPU?”, cần một nguồn đo CPU time riêng, chẳng hạn ThreadMXBean khi VM hỗ trợ thread CPU-time monitoring. Đây là metric khác và cũng cần kiểm tra capability trước khi sử dụng.

Đối với latency người dùng, elapsed time thường chính là đại lượng cần đo. Đối với phân tích CPU, cần kết hợp CPU profiling hoặc thread CPU-time metric; không suy ra CPU utilization từ nanoTime().

## 11. Benchmark cần nhiều hơn một cặp nanoTime

nanoTime() là clock phù hợp để đo duration, nhưng việc gọi API đúng chưa đủ tạo thành benchmark đáng tin cậy. Kết quả một lần chạy có thể bị ảnh hưởng bởi:

- JIT compilation và warm-up.
- Class loading và khởi tạo lazy.
- Garbage collection.
- Scheduler, context switch và tiến trình khác.
- Cache CPU, cache dữ liệu và trạng thái hệ thống.
- Tối ưu hóa của compiler như dead-code elimination.
- Chi phí của chính harness đo.

Một phép đo tốt thường:

1. Chạy warm-up để JVM có cơ hội nạp lớp và biên dịch code thường dùng.
2. Thực hiện nhiều iteration và nhiều fork/process khi cần.
3. Đảm bảo kết quả được sử dụng để tránh dead-code elimination.
4. Đo riêng workload, không trộn setup không liên quan.
5. Báo cáo phân phối hoặc percentile, không chỉ một con số trung bình.
6. Giữ môi trường và cấu hình giống nhau khi so sánh.

Trong Java hiện đại, JMH là công cụ benchmark chuyên dụng thường được ưu tiên cho microbenchmark. JMH không thuộc Java 5; nó là công cụ bổ sung cho dự án chạy trên JDK phù hợp. Không tự viết một vòng lặp nanoTime() ngắn rồi kết luận một method nhanh hơn chỉ từ một lần chạy.

## 12. Lấy mẫu nhiều lần

Ví dụ đơn giản ghi nhiều mẫu duration:

~~~java
int iterations = 1000;
long totalNanos = 0L;

for (int i = 0; i < iterations; i++) {
    long start = System.nanoTime();
    performOperation();
    long elapsed = System.nanoTime() - start;
    totalNanos += elapsed;
}

double averageNanos =
        (double) totalNanos / (double) iterations;
System.out.println("Average ns: " + averageNanos);
~~~

Đây chỉ là minh họa phép tính trung bình, không phải benchmark hoàn chỉnh. Tổng duration có thể tràn long nếu số iteration hoặc thời lượng rất lớn; khi cần đo quy mô lớn, ghi từng mẫu hoặc dùng bộ tích lũy có kiểm tra overflow. Trung bình cũng che khuất outlier và độ phân tán, nên không nên là thống kê duy nhất.

Nếu performOperation() trả kết quả, hãy tiêu thụ kết quả một cách phù hợp. Nếu JVM có thể chứng minh kết quả không được sử dụng, nó có thể tối ưu hóa công việc khỏi vùng đo.

## 13. Không truyền nanoTime qua ranh giới hệ thống

Không lưu giá trị nanoTime() làm timestamp trong database hoặc gửi nó sang service khác để so sánh:

- Mốc gốc là tùy ý, không phải epoch.
- Không có hợp đồng để so sánh giá trị giữa các máy.
- Không có hợp đồng để dùng lại giá trị qua lần khởi động JVM khác.
- Giá trị tuyệt đối không thể chuyển thành ngày giờ.

Nếu cần đo thời gian xử lý qua nhiều service, mỗi service có thể đo duration nội bộ bằng monotonic clock rồi gửi duration có đơn vị rõ ràng. Nếu cần ghép các sự kiện trên timeline phân tán, dùng timestamp wall-clock có đồng bộ thời gian và chấp nhận sai số clock; tracing system thường kết hợp timestamp sự kiện với duration/span được ghi tại từng process.

## 14. Kiểm thử code phụ thuộc thời gian

Code gọi trực tiếp System.nanoTime() thường khó kiểm thử trường hợp timeout chính xác. Có thể bọc nguồn monotonic clock bằng một interface nhỏ:

~~~java
public interface NanoTicker {
    long read();
}

public final class SystemNanoTicker implements NanoTicker {
    public long read() {
        return System.nanoTime();
    }
}
~~~

Trong production, inject SystemNanoTicker. Trong unit test, inject implementation giả trả về các giá trị đã định trước để kiểm tra:

- Chưa hết timeout.
- Vừa chạm ngưỡng timeout.
- Bộ đếm đi qua biên long.
- Timeout bằng 0.
- Đầu vào timeout âm bị từ chối.

Không dùng Thread.sleep() làm cách duy nhất để kiểm tra timeout chính xác; sleep có thể kéo dài hơn yêu cầu do scheduler. Nếu cần kiểm thử logic, clock giả giúp kiểm soát thời gian mà không phải chờ thật.

Với wall clock trong Java 8 trở lên, java.time.Clock có thể được inject để kiểm thử timestamp và ngày giờ. API Clock không có trong Java 5; với source Java 5, có thể tạo một abstraction riêng cho wall clock nếu cần.

## 15. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| nanoTime() là số nanosecond kể từ epoch. | Mốc gốc tùy ý; chỉ hiệu giữa hai lần đọc mới có ý nghĩa. |
| nanoTime() luôn trả số dương. | Không được giả định dấu của giá trị tuyệt đối. |
| Đơn vị nanosecond bảo đảm chính xác 1 ns. | Resolution và accuracy phụ thuộc nền tảng/runtime. |
| currentTimeMillis() phù hợp để đo timeout. | Wall clock có thể bị chỉnh tiến/lùi; dùng monotonic clock. |
| nanoTime() phù hợp để ghi timestamp log. | Không thể đổi giá trị tuyệt đối thành ngày giờ; dùng wall clock. |
| Phải đổi từng lần đọc nanoTime sang milliseconds rồi mới trừ. | Trừ trước, đổi đơn vị sau để tránh mất phần lẻ. |
| Có thể so sánh now >= start + timeout. | Cộng và so sánh deadline tuyệt đối có thể sai khi overflow; so sánh now - start. |
| Elapsed time là CPU time. | Elapsed time bao gồm thời gian chờ và bị scheduler tạm dừng. |
| Một lần chạy đủ để kết luận benchmark. | Cần warm-up, nhiều mẫu, kiểm soát dead-code elimination và nhiễu môi trường. |
| Có thể so sánh nanoTime từ hai JVM. | Mốc gốc không phải mốc thời gian liên tiến trình; không so sánh giá trị tuyệt đối. |
| Thread.sleep() luôn ngủ đúng số milliseconds. | Scheduler và hệ điều hành có thể làm thời gian thực tế dài hơn. |

## 16. Bài tập tự kiểm tra

**Câu 1.** API nào phù hợp để ghi timestamp cho sự kiện?

**Đáp án:** System.currentTimeMillis() vì trả thời gian epoch milliseconds có thể chuyển thành ngày giờ.

**Câu 2.** API nào phù hợp để đo thời gian thực thi một method?

**Đáp án:** System.nanoTime(), lấy hiệu giữa thời điểm bắt đầu và kết thúc.

**Câu 3.** Có thể chuyển trực tiếp giá trị nanoTime() thành ngày giờ không?

**Đáp án:** Không. Mốc gốc của nó tùy ý và không phải epoch.

**Câu 4.** Vì sao currentTimeMillis() có thể làm timeout sai?

**Đáp án:** Đồng hồ hệ thống có thể bị chỉnh tiến hoặc lùi trong lúc thao tác đang chạy.

**Câu 5.** Vì sao nên trừ hai giá trị nanoTime trước khi đổi đơn vị?

**Đáp án:** Để giữ phần lẻ nanosecond và tránh sai số do làm tròn từng timestamp trước phép trừ.

**Câu 6.** Cách so sánh timeout nào an toàn hơn khi bộ đếm overflow?

**Đáp án:** Kiểm tra System.nanoTime() - start >= timeoutNanos, với timeout nhỏ hơn 2^63 nanosecond.

**Câu 7.** nanoTime đo CPU time của thread hay elapsed time?

**Đáp án:** Elapsed time. Thread có thể chạy, chờ I/O, chờ lock hoặc bị scheduler tạm dừng trong khoảng đó.

**Câu 8.** Đơn vị trả về là nanosecond có bảo đảm clock chính xác từng nanosecond không?

**Đáp án:** Không. Đơn vị biểu diễn khác với độ phân giải và độ chính xác thực tế.

## Ghi nhớ

currentTimeMillis() dùng cho timestamp theo epoch và hiển thị ngày giờ; đồng hồ này có thể bị điều chỉnh nên không phù hợp để đo duration. nanoTime() dùng cho elapsed time và timeout; mốc gốc tùy ý, chỉ hiệu giữa hai lần đọc mới có ý nghĩa. Tính hiệu trước rồi mới đổi đơn vị bằng TimeUnit. Viết timeout theo now - start >= timeout, không dựa vào deadline tuyệt đối có thể overflow. Đơn vị nanosecond không bảo đảm độ phân giải một nanosecond; benchmark cần warm-up, nhiều mẫu và kiểm soát nhiễu. Không lưu hoặc so sánh giá trị nanoTime tuyệt đối giữa các JVM hay máy khác nhau.

### Tài liệu tham khảo

- [Java SE API — System.nanoTime()](https://docs.oracle.com/javase/8/docs/api/java/lang/System.html#nanoTime--): nguồn thời gian đơn điệu, mốc gốc tùy ý và cách tính hiệu.
- [Java SE API — System.currentTimeMillis()](https://docs.oracle.com/javase/8/docs/api/java/lang/System.html#currentTimeMillis--): epoch milliseconds và wall-clock timestamp.
- [Java SE API — TimeUnit](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeUnit.html): chuyển đổi đơn vị thời gian.
- [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/): công cụ benchmark Java chuyên dụng cho Java hiện đại.
