# Epsilon cho thí nghiệm cấp phát không thu hồi bộ nhớ

## 1. Epsilon giải quyết bài toán gì?

Epsilon là một garbage collector kiểu no-op của HotSpot: JVM vẫn cấp phát object trên Java heap, nhưng collector không thực hiện thu hồi bộ nhớ. Object đã trở nên unreachable vẫn chiếm chỗ cho đến khi process kết thúc. Khi heap không còn đủ chỗ cho allocation mới, ứng dụng có thể gặp OutOfMemoryError.

Điểm đặc biệt này khiến Epsilon hữu ích cho những thí nghiệm có thời lượng và ngân sách bộ nhớ được kiểm soát. Ta có thể quan sát chi phí cấp phát của ứng dụng khi không có công việc thu gom định kỳ, đo tốc độ tiêu thụ heap, kiểm tra hành vi khi heap cạn hoặc tạo một baseline để so sánh với collector có reclamation.

Epsilon không phải collector tổng quát cho service chạy lâu dài. Nó không tự giải phóng object chết, không chuyển chúng sang vùng khác để tạo chỗ trống và không tự chuyển sang một collector khác khi heap đầy.

## 2. Epsilon hoạt động như thế nào?

### 2.1. Cấp phát vẫn diễn ra bình thường

Ứng dụng Java vẫn dùng new, array, collection và các API thông thường. JVM vẫn quản lý object layout, header, field, TLAB và đường cấp phát phù hợp với runtime.

Trên HotSpot, nhiều object nhỏ vẫn có thể được cấp phát qua Thread-Local Allocation Buffer (TLAB). Đường fast path thường cập nhật con trỏ cấp phát trong vùng dành riêng cho thread. Khi TLAB hết chỗ hoặc allocation cần xử lý đặc biệt, runtime đi qua slow path.

Epsilon bỏ phần thu hồi object sau khi chúng không còn reachable. Nó vẫn cần thực hiện công việc cấp phát và quản lý heap. Vì vậy, không nên diễn giải Epsilon là “không có chi phí bộ nhớ” hoặc “mọi allocation đều chỉ là một phép cộng con trỏ”.

### 2.2. Object chết vẫn chiếm heap

Với collector thông thường, object không còn reachable có thể được thu hồi trong một chu kỳ GC. Với Epsilon, việc object trở thành unreachable không tạo ra dung lượng cấp phát mới.

Ví dụ:

~~~java
static void allocateTemporaryData() {
    byte[] data = new byte[1024 * 1024];
    // Dùng data rồi thoát khỏi method.
}
~~~

Sau khi method kết thúc, array có thể không còn reachable. Với collector có reclamation, vùng nhớ của nó có thể được tái sử dụng sau collection. Với Epsilon, vùng heap đó vẫn bị tiêu thụ cho đến khi process kết thúc.

Điều này đúng cả với object graph lớn. Một object cha có thể bị bỏ reference, nhưng Epsilon không quét graph để thu hồi toàn bộ object con.

### 2.3. Không có chu kỳ thu gom để lấy lại heap

Epsilon được gọi là no-op vì không thực hiện công việc reclamation như tracing, sweeping hoặc evacuation nhằm thu hồi object chết. Không có một chu kỳ GC thông thường để tạo lại dung lượng heap có thể cấp phát.

Ứng dụng vì vậy không thể dựa vào việc “đợi GC chạy” để giải phóng chỗ. Khi heap exhaustion xảy ra, không có fallback collector tự động dọn heap thay Epsilon.

### 2.4. Không có GC pause không đồng nghĩa không có pause

Epsilon tránh các pause thu gom do collector thực hiện, nhưng ứng dụng vẫn có thể gặp độ trễ từ:

- TLAB refill hoặc allocation slow path.
- Page fault, memory commit và hoạt động của hệ điều hành.
- Scheduler, CPU throttling và context switch.
- Lock, I/O, safepoint phục vụ các thao tác runtime khác.
- JIT compilation, class loading hoặc các hoạt động JVM khác.

Vì vậy, Epsilon có thể giúp tách riêng chi phí GC reclamation khỏi một số phép đo, nhưng không bảo đảm latency bằng không hoặc thời gian thực cứng.

## 3. Phiên bản JDK và cách bật Epsilon

Epsilon được đưa vào OpenJDK qua JEP 318 và xuất hiện trong JDK 11 dưới dạng tính năng experimental của HotSpot. Khả năng sử dụng và trạng thái flag phụ thuộc JDK vendor/build. Hãy xác nhận đúng runtime đang chạy thay vì giả định mọi JVM đều hỗ trợ.

Bật Epsilon trên HotSpot build có yêu cầu mở experimental options:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -version
~~~

Nếu lệnh không nhận diện flag hoặc báo collector không khả dụng, hãy kiểm tra vendor, version và build của JDK. Không bỏ qua lỗi khởi động bằng cách giả định JVM đã chọn Epsilon.

Chạy ứng dụng với Epsilon:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms2g -Xmx2g -Xlog:gc* -jar app.jar
~~~

Trong ví dụ, heap ban đầu và heap tối đa được đặt cùng mức 2 GiB để tạo một ngân sách dễ diễn giải. Đây chỉ là cấu hình minh họa; cần tính theo workload và memory limit thực tế.

Unified logging được hỗ trợ từ JDK 9. Nếu dùng JDK cũ hơn, cú pháp logging khác; Epsilon vốn được giới thiệu từ JDK 11 nên các môi trường thực tế thường dùng JDK có unified logging.

## 4. Lập ngân sách heap trước khi chạy

### 4.1. Vì sao phải tính tổng allocation theo thời gian?

Với collector có reclamation, tổng byte đã cấp phát trong suốt vòng đời process có thể lớn hơn nhiều lần heap max vì object chết được thu hồi và vùng nhớ được tái sử dụng.

Với Epsilon, tổng allocation tích lũy trong heap gần với lượng dung lượng heap đã tiêu thụ, kể cả object đã unreachable. Vì thế, thời gian chạy là một phần trực tiếp của ngân sách bộ nhớ.

Một phép ước lượng sơ bộ:

~~~text
required heap ≈ initial live data
                + allocation rate × run duration
                + safety margin
~~~

Công thức dùng để lập kế hoạch, không phải phép tính chính xác của heap layout. Cần tính thêm object header, alignment, array/object overhead, TLAB waste, allocation từ thư viện, JIT/runtime allocation và biến động workload. Nếu initial live data đã được tính trong tổng allocation từ lúc JVM bắt đầu, không cộng nó lần thứ hai.

### 4.2. Ví dụ tính dung lượng

Giả sử thí nghiệm có:

- Dữ liệu ban đầu cần giữ: 450 MiB.
- Allocation rate đo được: 35 MiB/s.
- Thời lượng tối đa: 90 giây.
- Safety margin: 25% trên phần dự kiến.

Allocation trong thời gian chạy:

~~~text
35 MiB/s × 90 s = 3,150 MiB
~~~

Tổng trước margin:

~~~text
450 MiB + 3,150 MiB = 3,600 MiB
~~~

Ngân sách sau margin:

~~~text
3,600 MiB × 1.25 = 4,500 MiB
~~~

Có thể chọn heap max lớn hơn mức 4.500 MiB nếu memory budget cho phép. Không được chỉ đặt heap max bằng đúng phép tính rồi coi đó là bảo đảm an toàn; hãy chạy thử với dữ liệu và thời lượng đại diện, đồng thời theo dõi process RSS.

### 4.3. Đo allocation rate

Allocation rate nên được đo trên cùng JDK, cùng code path và cùng phân bố input. Có thể dùng JFR allocation events/samples, profiler allocation hoặc benchmark harness để ước lượng byte cấp phát mỗi giây.

Nếu workload thay đổi theo thời gian, dùng rate ở giai đoạn cao điểm hoặc phân bố percentile phù hợp, không chỉ dùng trung bình toàn ngày. Một burst ngắn có thể làm heap cạn trước khi phép tính trung bình dự báo.

### 4.4. Tính headroom theo thời gian còn lại

Một ước lượng hữu ích:

~~~text
remaining runtime ≈ available heap headroom / observed allocation rate
~~~

Nếu còn 700 MiB và tốc độ cấp phát hiện tại là 50 MiB/s, thời gian còn lại theo ước lượng chỉ khoảng 14 giây. Tốc độ thực tế có thể tăng/giảm, nên dùng metric này như tín hiệu dừng thí nghiệm sớm, không phải đồng hồ đếm ngược chính xác.

## 5. Heap max, RSS và giới hạn container

### 5.1. -Xmx không phải ngân sách memory của toàn process

Java process còn dùng metaspace, code cache, thread stack, direct buffer, JNI/native allocation, GC/runtime structures và memory mapping. Epsilon không thu hồi heap object, nhưng không loại bỏ các khoản native memory này.

Trong container, memory limit áp dụng cho toàn cgroup/process scope theo cấu hình runtime. Nếu đặt -Xmx sát memory limit, process có thể bị OOM-kill do native memory hoặc page commitment trước khi Java heap chạm giới hạn.

### 5.2. Giữ headroom cho native memory

Khi lập cấu hình, phải xem đồng thời:

- Java heap max và heap committed.
- Native memory và direct buffer.
- Thread count cùng stack size.
- Metaspace và JIT code cache.
- RSS và memory cgroup current/max.
- Memory của tiến trình phụ nếu cùng cgroup.

Không dùng toàn bộ memory limit cho heap. Tỷ lệ headroom phụ thuộc ứng dụng, số thread, thư viện native, direct buffer và hành vi commit của OS.

### 5.3. Fixed heap cho thí nghiệm dễ lặp lại

Đặt -Xms bằng -Xmx có thể làm ngân sách heap rõ hơn và giảm biến động do heap resizing trong thí nghiệm. Tuy nhiên, fixed heap có thể làm JVM commit/reserve nhiều memory sớm hơn tùy runtime/OS. Hãy kiểm tra RSS và memory commitment, không chỉ nhìn giá trị flag.

Tùy môi trường, có thể dùng AlwaysPreTouch để chạm trước các trang heap khi khởi động, giúp một số chi phí page fault xuất hiện sớm thay vì xen vào lúc đo. Đây là lựa chọn thí nghiệm riêng, không phải mặc định bắt buộc; nó làm thời gian khởi động và memory commitment thay đổi.

## 6. Các trường hợp sử dụng Epsilon

### 6.1. Benchmark để tách chi phí reclamation

Epsilon có thể dùng làm baseline để xem workload vận hành ra sao khi không có công việc thu gom object chết. So sánh với collector khác có thể giúp ước lượng phần chi phí liên quan GC reclamation.

Đây không phải phép đo “hiệu năng production tốt nhất”. Epsilon cho phép heap tích lũy object chết và có thể cần heap lớn hơn nhiều so với collector có reclamation. Khi so sánh, phải giữ workload, JDK, CPU, heap budget, thời lượng và cách đo nhất quán; báo rõ Epsilon không có reclamation.

### 6.2. Ứng dụng ngắn hạn, có giới hạn bộ nhớ rõ

Một tiến trình chạy ngắn, biết trước khối lượng dữ liệu tối đa và kết thúc trước khi heap cạn có thể là ứng viên thí nghiệm. Ví dụ một tác vụ batch nhỏ hoặc công cụ xử lý dữ liệu một lần có thể hoàn tất trước khi cần thu hồi object.

Điều kiện quan trọng là tổng allocation phải có giới hạn đáng tin cậy và có đủ headroom. Nếu input không giới hạn hoặc thời gian chạy không xác định, Epsilon có thể biến một lần tăng tải thành heap exhaustion.

### 6.3. Kiểm tra memory pressure và hành vi khi heap cạn

Epsilon hữu ích để tạo một môi trường có quy luật rõ: allocation tiếp tục tiêu thụ heap cho tới khi không thể cấp phát. Có thể dùng để kiểm tra:

- Ứng dụng phản ứng thế nào khi nhận OutOfMemoryError.
- Logging và exit policy khi heap cạn.
- Cơ chế supervisor/restart.
- Alerting dựa trên heap usage và allocation rate.
- Ước lượng thời gian tới heap exhaustion.

Chỉ thực hiện thí nghiệm này trong môi trường cô lập, với heap nhỏ được kiểm soát và không chứa dữ liệu production quan trọng.

### 6.4. Kiểm thử tích hợp JVM/runtime

Epsilon cũng có thể hữu ích trong các bài kiểm thử VM, allocation path, tooling hoặc framework cần một collector đơn giản để kiểm tra hành vi runtime. Phạm vi hỗ trợ cụ thể phụ thuộc JDK và test harness.

## 7. Khi nào không nên dùng Epsilon?

Không dùng Epsilon làm lựa chọn mặc định cho:

- Web service chạy lâu dài.
- Worker nhận task liên tục không có giới hạn tổng allocation.
- Ứng dụng có traffic hoặc input không dự đoán được.
- Process có heap budget sát memory limit.
- Hệ thống cần tự thu hồi object để duy trì hoạt động lâu dài.
- Workload mà object chết chiếm phần lớn allocation theo thời gian.
- Production service cần phục hồi sau allocation burst mà không restart.

Epsilon không có cơ chế tự lấy lại heap từ object unreachable. Tăng -Xmx chỉ kéo dài thời gian đến exhaustion; nó không biến Epsilon thành collector có reclamation.

## 8. Quan sát Epsilon trong lúc chạy

### 8.1. GC logging

Bật log:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms1g -Xmx1g -Xlog:gc*,gc+heap=debug -jar app.jar
~~~

Log giúp xác nhận collector được chọn và quan sát thông tin heap/allocation mà runtime công bố. Vì Epsilon không thực hiện reclamation, không mong đợi chuỗi young/mixed/full collection như các collector có thu hồi.

Tag, mức chi tiết và nội dung log phụ thuộc JDK. Đọc header log và xác nhận collector thực tế thay vì suy ra chỉ từ command line.

### 8.2. Xem heap qua jcmd

Một số lệnh chẩn đoán HotSpot:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Chúng giúp xem heap info, flags và command line của process. Cú pháp/khả năng chi tiết phụ thuộc JDK. Không có lệnh nào trong số này làm Epsilon thu hồi object.

### 8.3. Allocation profile và JFR

JFR có thể cung cấp allocation samples và execution context để tìm call path tạo nhiều object. Ví dụ:

~~~bash
jcmd <pid> JFR.start name=epsilon-allocation settings=profile duration=30s filename=epsilon-allocation.jfr
jfr summary epsilon-allocation.jfr
~~~

Nếu recording có event allocation phù hợp, có thể in chúng:

~~~bash
jfr print --events jdk.ObjectAllocationSample epsilon-allocation.jfr
~~~

ObjectAllocationSample là sampling, không phải bản ghi đầy đủ mọi allocation. Dùng nó để tìm class/call path nổi bật; cần counter hoặc benchmark phù hợp nếu muốn ước lượng tổng allocation chính xác.

### 8.4. Histogram và heap dump

Có thể dùng histogram để quan sát class instance và shallow size:

~~~bash
jcmd <pid> GC.class_histogram -all
~~~

Tùy phiên bản JDK, tùy chọn `-all` yêu cầu histogram tính cả object unreachable; kiểm tra cú pháp `GC.class_histogram` của runtime đang dùng. Với Epsilon, các object đó vẫn chiếm heap dù không còn reachable. Heap dump và Eclipse MAT có thể giúp phân biệt object còn reachable từ GC roots với object đã unreachable nhưng vẫn chiếm heap. Khi tạo heap dump, kiểm tra tùy chọn bao gồm toàn bộ object nếu mục tiêu là phân tích cả phần unreachable.

Điều này là điểm khác biệt quan trọng: “unreachable” không đồng nghĩa “đã được giải phóng” khi dùng Epsilon.

Heap dump/histogram có thể tốn thời gian và memory, đồng thời chứa dữ liệu nhạy cảm. Thực hiện trên môi trường thí nghiệm và bảo vệ artifact theo quy trình phù hợp.

## 9. Quan sát heap exhaustion và OutOfMemoryError

### 9.1. Không có reclamation sau allocation failure

Khi heap không còn đủ vùng nhớ cho allocation mới, Epsilon không thể chạy một chu kỳ GC để lấy lại object chết. JVM có thể ném OutOfMemoryError, thường với thông báo liên quan Java heap space.

Nếu ứng dụng bắt OutOfMemoryError rồi tiếp tục, các allocation tiếp theo vẫn có thể thất bại vì nguyên nhân nền chưa thay đổi. Không nên coi catch OOME là cơ chế phục hồi chung.

### 9.2. Quy định hành vi kết thúc process

Trong thí nghiệm cần process kết thúc rõ ràng khi OOME, có thể cân nhắc:

~~~bash
-XX:+ExitOnOutOfMemoryError
~~~

Flag này yêu cầu JVM thoát khi gặp OutOfMemoryError trong các runtime hỗ trợ. Kiểm tra tài liệu và hành vi của JDK mục tiêu trước khi dùng. Có thể kết hợp heap dump/OOME logging nếu cần phân tích, nhưng hãy tính thêm memory và thời gian tạo artifact.

### 9.3. Phân biệt Java heap OOME với container OOM-kill

Hai tình huống khác nhau:

| Tình huống | Dấu hiệu |
|---|---|
| Java heap exhaustion | JVM ném OutOfMemoryError khi allocation trên heap thất bại |
| Container/host OOM-kill | OS hoặc cgroup chấm dứt process vì vượt memory limit; JVM có thể không kịp ghi Java exception |
| Native allocation failure | Native memory, direct buffer, thread stack hoặc thư viện native không cấp phát được |
| Heap còn chỗ nhưng task thất bại | Có thể là giới hạn tài nguyên khác, không nhất thiết do Epsilon heap exhaustion |

Theo dõi cả Java heap và RSS/cgroup memory để xác định process dừng vì lý do nào.

## 10. Thiết kế thí nghiệm có kiểm soát

### 10.1. Giới hạn số byte được cấp phát

Ví dụ một workload cấp phát tổng dung lượng xác định:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class BoundedAllocation {
    public static void main(String[] args) {
        int count = 200;
        int bytesPerArray = 1024 * 1024;
        List<byte[]> retained = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            retained.add(new byte[bytesPerArray]);
        }

        System.out.println("Allocated arrays: " + retained.size());
    }
}
~~~

Ví dụ giữ reference trong list để thể hiện live data. Nếu bỏ reference sau mỗi vòng lặp, Epsilon vẫn không thu hồi array đã cấp phát; vì vậy tổng allocation vẫn cần nằm trong heap budget.

Kích thước object thực tế lớn hơn hoặc bằng payload array do object header/alignment và các cấu trúc phụ. Cần để headroom thay vì giả định 200 array 1 MiB chỉ tiêu thụ đúng 200 MiB heap.

### 10.2. Chạy workload theo thời lượng cố định

Với workload tạo object liên tục, hãy đặt giới hạn thời gian hoặc số vòng lặp. Không để benchmark chạy vô hạn. Nếu thời lượng là 60 giây, dùng allocation rate ở giai đoạn tải cao để tính heap cần thiết trước khi bắt đầu.

Nên thêm điều kiện dừng sớm dựa trên heap headroom hoặc allocation budget khi harness cho phép. Việc dừng có kiểm soát tốt hơn để process chạm OOME rồi mới kết thúc.

### 10.3. Tách từng collector bằng process riêng

Mỗi collector nên chạy trong JVM process/fork riêng. Không thể đổi collector của một JVM đang chạy bằng cách sửa system property hoặc gọi API ứng dụng.

Khi so sánh Epsilon với G1/Parallel/ZGC:

- Giữ JDK vendor/version giống nhau.
- Giữ CPU, container quota và input giống nhau.
- Định nghĩa cùng throughput target hoặc cùng số lượng công việc.
- Ghi rõ heap max và memory budget.
- Dùng nhiều fork/iteration phù hợp.
- Không so sánh một Epsilon run kết thúc sớm do OOME với một collector khác chạy hết workload rồi kết luận Epsilon nhanh hơn.

### 10.4. Đọc kết quả theo đúng câu hỏi

Nếu mục tiêu là đo allocation throughput không có reclamation, Epsilon có thể cho một baseline hữu ích. Nếu mục tiêu là đo latency production, cần collector thực tế và workload chạy đủ lâu để bao gồm GC behavior.

Một kết quả Epsilon nhanh hơn có thể phản ánh phần reclamation đã được loại khỏi phép đo. Nó không chứng minh ứng dụng sẽ có throughput/latency tốt hơn khi triển khai Epsilon lâu dài.

## 11. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| Epsilon không cấp phát object | JVM vẫn cấp phát object bình thường |
| Object unreachable sẽ được giải phóng ngay | Object chết vẫn chiếm heap cho đến khi process kết thúc |
| Epsilon không có chi phí runtime | TLAB, allocation slow path, page fault, JIT và OS vẫn có chi phí |
| Không có GC pause nghĩa là không có latency spike | I/O, scheduler, safepoint và memory pressure vẫn có thể gây trễ |
| Tăng -Xmx là giải pháp lâu dài | Nó chỉ kéo dài thời gian tới heap exhaustion |
| Epsilon tự chuyển sang G1 khi heap đầy | Không có fallback collector tự động |
| Heap histogram chỉ chứa object reachable | Object unreachable vẫn có thể tồn tại trong heap vì chưa được reclaim |
| Allocation rate bằng live set | Allocation rate là dòng byte theo thời gian; live set là dữ liệu còn được giữ tại một thời điểm |
| Epsilon phù hợp với mọi low-latency service | Service chạy lâu dài vẫn cần quản lý vòng đời heap; không reclaim có thể làm process cạn heap |
| Benchmark Epsilon đại diện cho production GC | Nó loại bỏ reclamation cost và chỉ phù hợp với câu hỏi đo lường được xác định rõ |

## 12. Quy trình thực hành Epsilon

1. **Xác nhận runtime:** ghi JDK vendor, version, OS, CPU và xác nhận flag Epsilon được hỗ trợ.
2. **Xác định câu hỏi thí nghiệm:** đo allocation path, memory pressure, heap exhaustion hay so sánh GC overhead.
3. **Đo workload:** xác định allocation rate theo thời gian, initial live data và burst peak.
4. **Lập heap budget:** tính allocation tích lũy theo thời lượng, cộng safety margin và native-memory headroom.
5. **Giới hạn workload:** đặt số vòng lặp/thời lượng tối đa và điều kiện dừng sớm.
6. **Khởi chạy process riêng:** bật Epsilon, đặt -Xms/-Xmx phù hợp và bật logging cần thiết.
7. **Quan sát:** theo dõi heap info, RSS, allocation profile, JFR và cgroup memory.
8. **Kết thúc an toàn:** dừng trước heap exhaustion hoặc kiểm thử OOME trong môi trường cô lập.
9. **So sánh:** chạy collector khác trong process riêng với workload và điều kiện tương đương.
10. **Diễn giải:** nêu rõ reclamation đã bị loại bỏ khỏi thí nghiệm và không khái quát kết quả sang production nếu chưa đo lại.

## 13. Ghi nhớ

Epsilon là collector no-op: JVM vẫn cấp phát object, nhưng không thu hồi object chết. Tổng allocation tích lũy theo thời gian vì thế trở thành phần cốt lõi của heap budget. Khi heap cạn, không có chu kỳ GC để lấy lại chỗ; ứng dụng có thể gặp OutOfMemoryError hoặc process bị hệ điều hành/container kết thúc nếu memory limit bị vượt trước.

Dùng Epsilon cho benchmark có câu hỏi rõ, workload ngắn và giới hạn allocation xác định, memory-pressure test hoặc kiểm thử runtime. Không dùng nó như lựa chọn mặc định cho service chạy lâu dài hay workload không giới hạn. Không có GC pause cũng không có nghĩa không có latency, không có memory pressure hoặc không có chi phí allocation.

Hãy xác nhận JDK hỗ trợ Epsilon, tính heap theo allocation rate và thời lượng, giữ headroom cho native memory, giới hạn workload và quan sát bằng GC logging, jcmd, JFR, histogram/heap dump cùng OS/container metrics. Khi so sánh collector, chạy process riêng và giải thích rõ rằng Epsilon loại bỏ reclamation khỏi phép đo.
