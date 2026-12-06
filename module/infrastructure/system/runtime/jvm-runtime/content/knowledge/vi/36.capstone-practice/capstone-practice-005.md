# So sánh tải cấp phát, dữ liệu sống và các pha GC

Một ứng dụng Java có thể tạo ra hàng gigabyte object trong một phút nhưng chỉ giữ lại vài trăm megabyte sau garbage collection. Một ứng dụng khác có allocation rate thấp hơn nhưng live set lớn, khiến heap luôn gần giới hạn. Hai trường hợp này có hành vi GC, yêu cầu heap và rủi ro latency rất khác nhau. Vì vậy, chỉ nhìn heap used hoặc số lần GC không đủ để hiểu áp lực bộ nhớ.

Muốn đánh giá đúng, cần phân biệt ba khái niệm: **tải cấp phát** là tốc độ ứng dụng tạo object mới; **dữ liệu sống** là object còn reachable và cần được giữ lại; **các pha GC** là chuỗi công việc collector thực hiện để xác định, di chuyển, thu hồi hoặc tái sử dụng vùng nhớ. Các khái niệm có liên quan nhưng không thể thay thế cho nhau. Allocation rate cao có thể tạo nhiều object chết nhanh mà collector xử lý hiệu quả; live set lớn có thể làm giảm headroom dù allocation rate không cao; một collector concurrent có thể dùng CPU nhiều mà pause ngắn.

Bài học thuộc phần Thực hành tổng hợp của module RUNTIME_JVM_RUNTIME. Nội dung hướng dẫn đo allocation rate, live set, survival/promotion, đọc GC phases và JFR, so sánh workload có kiểm soát, nhận diện mẫu hành vi thường gặp và đưa ra quyết định tối ưu dựa trên dữ liệu.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt allocation volume, allocation rate, heap occupancy và live set.
- Giải thích vì sao heap used trước GC khác với dữ liệu sống sau GC.
- Đo allocation bằng JFR, GC logs và các công cụ JVM.
- Ước lượng live set qua các mốc sau collection phù hợp.
- Nhận diện object sống sót, promotion và old-generation growth.
- Đọc các pha GC của G1 và hiểu khác biệt khái niệm ở collector concurrent.
- Liên hệ allocation pressure với pause time, concurrent CPU và throughput.
- Thiết kế phép so sánh trước/sau với cùng workload.
- Phân biệt allocation churn, memory retention và collector overhead.
- Viết báo cáo có số liệu, timeline, giả thuyết và giới hạn kết luận.

## 1. Ba đại lượng cần tách biệt

### 1.1. Tải cấp phát (allocation load)

Allocation load mô tả lượng object mới mà ứng dụng tạo ra trong một khoảng thời gian. Có thể biểu diễn bằng:

\[
\text{Allocation rate} =
\frac{\text{Bytes allocated during interval}}
{\text{Interval duration}}
\]

Đơn vị thường dùng là MiB/s hoặc GiB/s. Có thể đo thêm số object được cấp phát mỗi giây, nhưng byte rate thường hữu ích hơn khi ước lượng tốc độ tiêu thụ heap.

Allocation rate cao không đồng nghĩa với memory leak. Một parser có thể tạo nhiều object tạm thời rồi bỏ chúng ngay sau request. Collector có thể thu hồi các object ngắn hạn này mà live set không tăng.

### 1.2. Dữ liệu sống (live data / live set)

Live data là object còn reachable từ GC roots tại một thời điểm và cần được giữ lại. Nó gồm các object còn được tham chiếu bởi thread stack, static fields, JNI references và các object khác.

Live set thường được ước lượng tốt hơn sau một chu kỳ collection phù hợp, khi object chết đã được thu hồi. Tuy nhiên, với collector concurrent hoặc incremental, không phải mọi snapshot đều tương đương một phép đo live set chính xác. Cần ghi rõ collector, pha GC và thời điểm lấy số liệu.

Live set lớn có thể đến từ:

- Cache hoặc registry giữ object lâu.
- Queue tích lũy công việc chưa xử lý.
- Session/request state có vòng đời dài.
- Static references hoặc listener không được unregister.
- JNI global references giữ object sống.
- Class loader hoặc object graph bị giữ ngoài dự kiến.

### 1.3. Các pha GC

GC phases là các giai đoạn collector thực hiện để thu hồi và quản lý vùng nhớ. Tên pha và mức độ stop-the-world/concurrent khác nhau theo collector.

Ví dụ, G1 có thể thực hiện Young GC, concurrent marking cycle, Remark, Cleanup và Mixed GC. ZGC hoặc Shenandoah dùng nhiều công việc concurrent để giữ pause ngắn; cách chia pha và log khác G1.

### 1.4. Bảng phân biệt

| Đại lượng | Câu hỏi trả lời | Công cụ thường dùng |
|---|---|---|
| Allocation rate | Ứng dụng tạo object nhanh đến mức nào? | JFR allocation events, profiler, workload metrics |
| Heap occupancy | Heap đang dùng/commit bao nhiêu tại snapshot? | MemoryMXBean, jcmd GC.heap_info, GC log |
| Live set | Sau collection còn bao nhiêu object cần giữ? | Post-GC occupancy, heap dump, collector metrics |
| Survival/promotion | Object sống qua young collections và chuyển vùng ra sao? | GC logs, age distribution, JFR/collector telemetry |
| GC phases | Collector đang làm việc gì và mất bao lâu? | GC logs, JFR GC events |
| GC overhead | Bao nhiêu CPU/time dành cho GC? | JFR, GC logs, process CPU metrics |

## 2. Heap used không phải live set

Heap used là lượng heap đang được sử dụng tại thời điểm quan sát. Trước GC, nó có thể chứa cả object đã không còn reachable nhưng chưa được thu hồi.

~~~text
Trước collection:
Heap used
|------------------------------|
| object sống | object chết chờ GC |
|------------------------------|

Sau collection:
Heap used
|--------------|
| object sống  |
|--------------|
~~~

Đây là mô hình đơn giản. Collector thực tế có thể di chuyển object, giữ region trống trong committed heap, thực hiện collection concurrent hoặc chưa hoàn tất chu kỳ marking.

### 2.1. Used, committed và max

- **Used:** dung lượng heap đang được sử dụng tại thời điểm lấy mẫu.
- **Committed:** dung lượng heap JVM đã commit để có thể sử dụng.
- **Max:** giới hạn heap tối đa được runtime báo cáo.

Quan hệ thường gặp:

\[
\text{used} \leq \text{committed} \leq \text{max}
\]

Max có thể không xác định trong một số môi trường; API có thể trả -1. Không diễn giải -1 thành zero.

### 2.2. Ví dụ occupancy trước và sau GC

Giả sử heap used trước Young GC là 700 MiB và sau GC là 250 MiB. Điều đó không có nghĩa allocation rate là 450 MiB. Nó chỉ cho biết tại snapshot này, occupancy đã giảm khoảng 450 MiB sau collection.

Muốn tính allocation rate, cần biết tổng bytes được cấp phát trong khoảng thời gian, không lấy chênh lệch heap used làm đại diện.

### 2.3. Post-GC occupancy có thể vẫn dao động

Sau một collection, heap used có thể vẫn khác nhau do:

- Một số vùng chưa được thu gom trong chu kỳ hiện tại.
- Collector đang concurrent hoặc incremental.
- Object được tạo trong lúc GC đang chạy.
- Humongous objects hoặc vùng đặc biệt có quy tắc xử lý riêng.
- Snapshot lấy trước khi pha collection hoàn tất.

Vì vậy, so sánh live set phải dùng cùng loại mốc và hiểu collector.

## 3. Đo allocation rate

### 3.1. Java Flight Recorder

JFR là nguồn dữ liệu hữu ích để quan sát allocation theo thời gian và theo stack trace. Tùy JDK/settings, các event có thể bao gồm allocation sampling, object allocation in TLAB/outside TLAB và thông tin liên quan GC.

Bắt đầu recording:

~~~bash
java -XX:StartFlightRecording=filename=/evidence/allocation.jfr,settings=profile,dumponexit=true -jar application.jar
~~~

Hoặc với JVM đang chạy:

~~~bash
jcmd <pid> JFR.start name=allocation settings=profile duration=5m filename=/evidence/allocation.jfr
~~~

Sau đó mở recording bằng Java Mission Control hoặc công cụ phân tích JFR phù hợp. Xem allocation by class, allocation by thread và stack trace để tìm nơi tạo object.

JFR profile settings thường dùng sampling cho một số allocation event. Vì vậy, số liệu sampling có thể là ước lượng chứ không phải phép đếm đầy đủ mọi allocation. Xác định event và recording settings trước khi tính rate.

### 3.2. Phân biệt sampling với exact accounting

Một số event JFR ghi nhận mẫu allocation thay vì mọi object. Sampling giảm overhead nhưng có sai số. Khi so sánh hai phiên bản, dùng cùng JDK, settings và duration; không so một recording sampled với một recording có cấu hình khác.

Nếu cần allocation profile chi tiết hơn, dùng profiler hỗ trợ instrument allocation và chấp nhận overhead phù hợp. Không bật instrumentation nặng trong phép đo latency chính nếu chưa đánh giá tác động.

### 3.3. Ước lượng allocation rate từ JFR

Nếu công cụ cung cấp tổng allocation bytes ước lượng trong cửa sổ 60 giây:

\[
\text{Rate (MiB/s)} =
\frac{\text{Allocated bytes}}{60 \times 1024^2}
\]

Ví dụ, 6 GiB allocation trong 60 giây tương đương khoảng 102.4 MiB/s. Đây là allocation volume, không phải heap growth hay live set growth.

### 3.4. Allocation theo thread và class

Phân tích:

- Thread nào tạo nhiều object nhất?
- Class nào chiếm nhiều allocation bytes?
- Allocation xuất hiện trong request path hay background worker?
- Object có vòng đời ngắn hay được giữ lại?
- Một thay đổi làm giảm số object nhưng tăng kích thước object không?

Chỉ nhìn số object có thể gây hiểu lầm: 1 triệu object 16 byte khác 1 triệu object 1 KiB.

## 4. Đo heap occupancy và live set

### 4.1. Dùng jcmd

Với HotSpot:

~~~bash
jcmd <pid> GC.heap_info
~~~

Lệnh này cung cấp thông tin heap theo collector và JDK. Output có thể khác giữa G1, Parallel, ZGC, Shenandoah và các bản phân phối.

### 4.2. Dùng MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapUsageReport {
    public static void print() {
        MemoryUsage usage =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        System.out.printf(
                "used=%d committed=%d max=%d%n",
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

Đoạn code cho snapshot heap usage, không tự xác định live set. Để ước lượng live set, đối chiếu các snapshot sau collection phù hợp và GC logs.

### 4.3. Không ép GC trong phép đo chính

System.gc() hoặc jcmd GC.run có thể yêu cầu JVM thực hiện collection, nhưng hành vi phụ thuộc collector và flags. Ép GC:

- Thay đổi trạng thái đang đo.
- Có thể gây pause hoặc chi phí lớn.
- Không bảo đảm tạo ra một phép đo live set tương đương giữa mọi collector.
- Có thể làm sai workload production.

Ưu tiên quan sát các chu kỳ GC tự nhiên. Nếu cần thí nghiệm forced collection, tách thành experiment riêng và ghi rõ phương pháp.

### 4.4. Heap histogram và heap dump

Histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Heap dump:

~~~bash
jcmd <pid> GC.heap_dump /evidence/heap.hprof
~~~

Histogram giúp xem số lượng và shallow size theo class. Heap dump cho phép phân tích object graph, dominator tree và path to GC roots. Cả hai có thể tốn thời gian hoặc ảnh hưởng tiến trình; heap dump cần dung lượng lớn và có thể chứa dữ liệu nhạy cảm.

## 5. Survival rate và promotion

Object mới thường được cấp phát ở vùng dành cho object trẻ trong collector generational. Object chết sớm được thu hồi ở young collection. Object sống qua nhiều lần collection có thể được promote sang old generation hoặc được giữ trong vùng tương ứng của collector.

### 5.1. Survival rate

Survival rate mô tả tỷ lệ object/bytes được cấp phát còn sống sau một hoặc nhiều lần young collection. Có thể ước lượng theo bytes:

\[
\text{Survival rate} =
\frac{\text{Bytes sống sót sau collection}}
{\text{Bytes trước collection}}
\times 100\%
\]

Đây là công thức khái niệm. Để tính chính xác, cần chọn cùng phạm vi vùng nhớ và cùng semantics của collector; không lấy hai heap occupancy snapshot bất kỳ để thay thế.

### 5.2. Promotion

Promotion là quá trình object sống sót được chuyển sang old generation trong collector generational. Promotion rate cao có thể khiến old generation tăng nhanh, dẫn đến marking/mixed/old collections thường xuyên hơn.

Nguyên nhân có thể:

- Object thực sự có vòng đời dài.
- Cache hoặc session state tăng.
- Queue backlog giữ object.
- Object tạm thời sống lâu hơn do request/worker chậm.
- Young collection xảy ra thường xuyên khiến object sống qua nhiều lần.

### 5.3. Allocation cao nhưng promotion thấp

Đây thường là mẫu allocation churn: ứng dụng tạo nhiều object ngắn hạn nhưng phần lớn chết trong young generation. Tác động chủ yếu có thể là young GC frequency và CPU copy/scan, không nhất thiết là old-gen growth.

### 5.4. Allocation vừa phải nhưng promotion cao

Trường hợp này có thể gây áp lực old generation dù allocation rate không quá cao. Hãy tìm object retention, cache growth, queue backlog hoặc tuổi thọ request.

### 5.5. Age distribution

G1 có thể theo dõi tuổi object và quyết định survivor/tenuring dựa trên occupancy và policy. Log hoặc telemetry về age distribution có thể giúp hiểu object sống qua bao nhiêu young collections. Không giả định một threshold cố định áp dụng cho mọi collector hoặc mọi phiên bản JDK.

## 6. Các pha GC trong G1

G1 chia heap thành regions và thu gom theo mục tiêu pause. Các pha phổ biến giúp giải thích allocation, live data và công việc collector.

### 6.1. Young GC

Young GC thu gom các vùng chứa object trẻ. Đây thường là stop-the-world pause. G1 xác định object sống, copy object còn sống sang survivor regions hoặc promote sang old regions, rồi tái sử dụng regions đã thu gom.

Nếu allocation rate cao, Eden có thể đầy nhanh và Young GC diễn ra thường xuyên. Nếu survival rate cao, lượng object phải copy/promote tăng và pause/cost có thể tăng.

### 6.2. Concurrent marking cycle

Khi old-generation occupancy đạt ngưỡng kích hoạt, G1 có thể bắt đầu concurrent marking cycle. Mục tiêu là xác định object nào còn sống trong old generation để chọn vùng thu gom hiệu quả.

Các pha thường được thấy:

- Initial Mark: thường gắn với một STW pause và đánh dấu các root cần thiết.
- Concurrent Mark: đánh dấu object graph trong khi ứng dụng tiếp tục chạy.
- Remark: hoàn tất xử lý một số thay đổi/reference và kết thúc marking trong một STW pause.
- Cleanup: tổng hợp thông tin vùng nhớ và chuẩn bị bước tiếp theo.

Tên log và cách hiển thị thay đổi theo JDK. Concurrent marking tiêu thụ CPU song song với application threads.

### 6.3. Mixed GC

Sau marking cycle, G1 có thể thực hiện Mixed GC, thu gom young regions cùng một số old regions được chọn. Mục tiêu là thu hồi old-generation garbage mà vẫn giữ pause trong mục tiêu.

Nếu live data trong old regions lớn, lượng memory thu hồi có thể nhỏ. Nếu có nhiều garbage và vùng phù hợp, Mixed GC có thể thu hồi đáng kể.

### 6.4. Full GC

Full GC thường là dấu hiệu áp lực nghiêm trọng hoặc không đạt mục tiêu collection thông thường. Nó có thể gây pause lớn. Nguyên nhân cần điều tra tùy collector/JDK, chẳng hạn allocation không kịp thu hồi, evacuation failure, humongous allocation pressure hoặc heap quá nhỏ so với live set.

Không kết luận mọi Full GC đều do memory leak. Đọc log nguyên nhân và diễn biến trước đó.

## 7. Collector khác nhau có pha khác nhau

Không áp một sơ đồ G1 cho mọi collector.

### 7.1. Parallel GC

Parallel GC thường thực hiện các collection stop-the-world và dùng nhiều GC worker song song. Phân tích tập trung vào:

- Young/Minor collection frequency.
- Old/Full collection frequency.
- Pause duration.
- Allocation pressure.
- Heap occupancy trước/sau collection.

### 7.2. ZGC

ZGC thực hiện nhiều công việc concurrent nhằm giữ pause ngắn. Các phiên bản ZGC khác nhau về generational mode và chi tiết implementation. Đọc log của đúng JDK, xem allocation stalls, concurrent cycle, relocation và heap capacity/occupancy theo telemetry được cung cấp.

### 7.3. Shenandoah

Shenandoah cũng dùng concurrent work và có các pha như concurrent marking, evacuation và update references tùy phiên bản. Cần đọc event/phase logs của đúng runtime thay vì áp tên pha G1.

### 7.4. Nguyên tắc chung

Với bất kỳ collector nào, hãy trả lời:

- Khi nào cycle bắt đầu và vì sao?
- Công việc nào stop-the-world?
- Công việc nào concurrent?
- Bao nhiêu object/bytes được cấp phát trong cycle?
- Bao nhiêu dữ liệu còn sống?
- Bao nhiêu vùng được thu hồi/tái sử dụng?
- Pause và concurrent CPU cost là bao nhiêu?
- Có allocation stall, evacuation failure hoặc fallback không?

## 8. Đọc GC logs

Unified logging của HotSpot có thể ghi GC events:

~~~bash
java -Xlog:gc*=info:file=/evidence/gc.log:time,uptime,level,tags -jar application.jar
~~~

Có thể thêm chi tiết:

~~~bash
-Xlog:gc+heap=debug
-Xlog:gc+age=trace
-Xlog:safepoint=info
~~~

Tag và mức log cần kiểm tra bằng:

~~~bash
java -Xlog:help
~~~

Không bật trace/debug cho mọi tag trong production nếu chưa đánh giá overhead và dung lượng log.

### 8.1. Mỗi event cần đọc gì?

- Timestamp wall-clock và uptime.
- Loại collection/pha.
- Nguyên nhân bắt đầu nếu có.
- Heap occupancy trước và sau.
- Eden/survivor/old region hoặc generation stats.
- Pause duration.
- Concurrent phase duration.
- Worker count và CPU behavior nếu được ghi.
- Dấu hiệu allocation failure hoặc fallback.

### 8.2. So sánh các event cùng loại

Không so một Young GC với một Mixed GC như thể chúng có cùng khối lượng công việc. Nhóm event theo loại, workload và phase. So sánh pause median/p95, bytes reclaimed, allocation interval và post-GC occupancy.

### 8.3. Tính allocation rate từ GC logs có điều kiện

Nếu log có hai snapshot occupancy liên tiếp, có thể ước lượng tốc độ tăng heap occupancy giữa hai thời điểm, nhưng đó không phải allocation rate chính xác vì trong khoảng đó có thể có GC, object death, promotion và concurrent work.

Muốn tính allocation rate, ưu tiên JFR/profiler hoặc collector telemetry cung cấp allocated bytes. Nếu chỉ có GC logs, ghi rõ đây là ước lượng dựa trên occupancy delta và không diễn giải như tổng allocation.

## 9. JFR để nối allocation với GC

JFR cho phép đặt allocation events, GC events, thread activity và CPU samples lên cùng timeline.

### 9.1. Các câu hỏi JFR giúp trả lời

- Allocation bytes đến từ class/thread nào?
- Allocation hotspot xuất hiện trong giai đoạn nào?
- Young GC xảy ra sau burst allocation nào?
- Object allocation có liên hệ với request path cụ thể không?
- GC worker và application thread dùng CPU ra sao?
- Thread nào bị pause hoặc chờ trong thời gian GC?

### 9.2. Bắt đầu recording

~~~bash
jcmd <pid> JFR.start name=gc-study settings=profile duration=10m filename=/evidence/gc-study.jfr
~~~

Kiểm tra recording:

~~~bash
jcmd <pid> JFR.check
~~~

Dump recording đang chạy:

~~~bash
jcmd <pid> JFR.dump name=gc-study filename=/evidence/gc-study-snapshot.jfr
~~~

### 9.3. Event settings và sampling

JFR event set phụ thuộc JDK và recording settings. Một số allocation events được sample. Xem event metadata và sampling interval trước khi suy ra tổng bytes. Dùng cùng settings giữa baseline và candidate.

### 9.4. Overhead

JFR profile có overhead. Đối với benchmark latency, có thể tách:

- Run đo hiệu năng với instrumentation tối thiểu.
- Run chẩn đoán với JFR/GC logs để giải thích cơ chế.

Không so kết quả của hai run có instrumentation khác nhau mà không tính đến overhead.

## 10. Thiết kế thí nghiệm so sánh

Mục tiêu là phân biệt allocation churn với live-data growth và thay đổi GC behavior.

### 10.1. Giữ cố định workload

Giữa baseline và candidate, cố định:

- JDK vendor/version/build.
- GC collector và JVM flags, trừ biến đang thử.
- Heap size và container memory limit.
- Application build hoặc thay đổi duy nhất đang nghiên cứu.
- Request mix, payload và concurrency.
- Thời lượng warmup và đo.
- Host/CPU quota và dependency state.

### 10.2. Chọn các giai đoạn đo

Một bài thử có thể gồm:

1. Startup và warmup.
2. Steady-state load.
3. Burst load.
4. Idle/recovery.
5. Lặp lại burst.

Ghi allocation rate, heap occupancy, post-GC occupancy, old-gen growth, GC frequency, pause và CPU cho từng giai đoạn.

### 10.3. Lặp lại và giữ dữ liệu thô

Chạy nhiều lần, ghi run ID, timestamp và điều kiện. Không chỉ lưu một average. Dùng median và percentile cho pause/latency, đồng thời giữ từng GC event để phân tích.

### 10.4. Không đổi nhiều biến cùng lúc

Nếu vừa đổi collector, heap size và code allocation, không thể biết yếu tố nào tạo ra kết quả. Thay một biến mỗi lần hoặc thiết kế factorial experiment có kế hoạch phân tích rõ.

## 11. Ví dụ ba mẫu hành vi

### 11.1. Allocation cao, live set thấp

Giả sử service cấp phát 500 MiB/s, nhưng sau các Young GC, post-GC occupancy ổn định quanh 300 MiB và old generation không tăng dài hạn.

Diễn giải:

- Có allocation churn đáng kể.
- Phần lớn object chết trẻ.
- Young GC có thể diễn ra thường xuyên.
- Chưa có bằng chứng live-data leak.

Hướng điều tra:

- JFR allocation by class/stack.
- Object tạm thời trong serialization, logging, collection conversion.
- Young GC frequency và pause.
- CPU time của GC so với application.

Tối ưu có thể là giảm temporary object hoặc tăng hiệu quả batching, nhưng cần benchmark vì allocation churn đôi khi rẻ hơn việc viết code phức tạp.

### 11.2. Allocation vừa phải, live set tăng

Giả sử allocation rate chỉ 80 MiB/s nhưng post-GC occupancy tăng sau mỗi batch và old generation tăng liên tục.

Diễn giải:

- Object được giữ sống lâu hơn.
- Cache, queue hoặc session state có thể tăng.
- Promotion có thể làm old generation tăng.
- Có thể xuất hiện memory leak hoặc workload growth hợp lệ.

Hướng điều tra:

- Heap dump và dominator tree.
- Path to GC roots.
- Cache size, queue depth, session count.
- Class loader và JNI global reference.
- So sánh live set sau cùng một loại collection.

### 11.3. Allocation và live set ổn định, GC CPU tăng

Nếu allocation rate và post-GC live set ổn định nhưng GC CPU tăng, hãy xem:

- CPU quota/throttling.
- Collector worker count.
- Heap/region geometry.
- Concurrent marking duration.
- Reference processing hoặc humongous regions.
- Tải nền và số core hiệu dụng.

Có thể workload CPU-bound hoặc container bị throttling khiến GC mất nhiều thời gian hơn dù lượng dữ liệu tương tự.

## 12. Ví dụ timeline phân tích

Bảng sau là số liệu giả định để minh họa:

| Giai đoạn | Allocation rate | Post-GC live set | GC behavior |
|---|---:|---:|---|
| Warmup | 220 MiB/s | 260 MiB | Young GC thường xuyên, class loading tăng |
| Steady load | 140 MiB/s | 280 MiB | Young GC ổn định, old-gen gần như phẳng |
| Burst | 420 MiB/s | 310 MiB | Young GC dày hơn, pause tăng nhẹ |
| Sau burst | 65 MiB/s | 305 MiB | Occupancy giảm chậm, concurrent marking hoàn tất |
| Idle | 8 MiB/s | 300 MiB | Ít GC, live set ổn định |

Diễn giải:

- Burst tạo allocation rate cao nhưng live set chỉ tăng khoảng 30 MiB.
- Phần lớn allocation có thể là object ngắn hạn.
- Live set sau burst vẫn cao hơn baseline steady load; cần xem đó là cache/warm state hợp lệ hay retention.
- GC frequency tăng trong burst không tự chứng minh collector cấu hình sai.

Để kết luận, cần xem cùng workload qua nhiều lần và heap root paths khi live set tiếp tục tăng.

## 13. Phân biệt allocation churn và memory retention

### 13.1. Allocation churn

Đặc điểm thường gặp:

- Allocation rate cao.
- Young GC thường xuyên.
- Post-GC live set tương đối ổn định.
- Old generation không tăng dài hạn.
- Object allocation tập trung ở các temporary classes.

Tối ưu hướng đến giảm object không cần thiết, giảm copy/boxing, tái sử dụng buffer khi hợp lý hoặc cải thiện data structure. Tránh object pooling tràn lan vì pool có thể giữ object sống lâu hơn và làm tăng live set.

### 13.2. Memory retention

Đặc điểm thường gặp:

- Post-GC occupancy tăng qua các chu kỳ tương đương.
- Old generation tăng.
- Object graph có dominator lớn.
- Cache/queue/listener/session count tăng.
- Object không được giải phóng sau khi nghiệp vụ kết thúc.

Tối ưu hướng đến lifecycle, eviction, unregister, giới hạn queue, weak/soft reference chỉ khi semantics phù hợp và sửa root path không mong muốn.

### 13.3. Không suy ra leak chỉ từ live set lớn

Live set lớn có thể là thiết kế hợp lệ nếu ứng dụng cần giữ cache hoặc dữ liệu đang phục vụ. Cần so với workload, giới hạn bộ nhớ, expected cardinality và xu hướng theo thời gian.

## 14. Tác động của live set và allocation đến GC

### 14.1. Headroom

Heap capacity trừ live set là một phần headroom để hấp thụ allocation trước khi cần thu gom hoặc mở rộng heap. Khi live set chiếm tỷ lệ lớn, headroom nhỏ và GC có thể phải chạy thường xuyên hơn.

### 14.2. Copy/evacuation cost

Collector di chuyển object sống cần đọc/ghi dữ liệu và cập nhật reference. Survival rate cao có thể làm lượng bytes copy tăng, khiến Young GC hoặc evacuation phases tốn công hơn.

### 14.3. Concurrent marking cost

Live object graph lớn có thể làm marking tốn CPU và kéo dài cycle. Mutator application vẫn chạy trong concurrent phase, nên tổng CPU demand tăng.

### 14.4. Pause và throughput

Giảm pause không nhất thiết giảm tổng GC CPU. Collector concurrent có thể giữ pause ngắn bằng cách dùng CPU trong nền. Đánh giá:

- Pause distribution.
- Total GC CPU.
- Application throughput.
- Allocation stalls.
- Tail latency.
- Memory footprint.

### 14.5. Promotion và old-generation pressure

Promotion rate cao làm old generation tăng nhanh. Nếu marking/old collection không thu hồi đủ hoặc không kịp tốc độ tăng, JVM có thể tiến gần Full GC hoặc allocation failure tùy collector.

## 15. Đọc log theo collector

### 15.1. G1

Trong G1, theo dõi:

- Young GC frequency và pause.
- Eden/survivor/old region occupancy.
- Concurrent marking start, Remark và Cleanup.
- Mixed GC count và old regions reclaimed.
- Humongous allocation/regions.
- Evacuation failure hoặc Full GC.

Không coi mọi concurrent phase là pause. Phân biệt STW pause với concurrent duration.

### 15.2. Parallel

Theo dõi:

- Young collection frequency.
- Old/Full collection duration.
- Heap before/after.
- GC worker CPU và pause.
- Allocation rate trong khoảng giữa các collection.

Parallel GC thường ưu tiên throughput bằng các collection STW song song; pause có thể dài hơn collector concurrent.

### 15.3. ZGC và Shenandoah

Với collector concurrent, xem:

- Cycle start/end.
- Marking/relocation/evacuation phases theo log của version.
- Allocation stalls hoặc failure.
- Concurrent CPU usage.
- Heap occupancy và headroom.
- Pause duration và tail latency.

Không so tên pha hoặc số event giữa collector khác nhau mà không hiểu semantics.

## 16. Các lỗi diễn giải thường gặp

1. **“Heap used là live set.”** Không đúng. Trước GC, heap used có thể chứa object chết chưa được thu hồi.
2. **“Allocation rate bằng tốc độ heap tăng.”** Không đúng. Object có thể chết và được thu hồi trong cùng khoảng thời gian.
3. **“Allocation cao nghĩa là leak.”** Không đúng. Nhiều object có thể chết trẻ.
4. **“Live set lớn nghĩa là leak.”** Không đủ. Cache hoặc working set có thể lớn hợp lệ.
5. **“Promotion rate cao luôn là lỗi.”** Không đúng. Object sống lâu có thể là dữ liệu nghiệp vụ cần thiết.
6. **“Young GC nhiều chứng minh heap quá nhỏ.”** Không đủ. Allocation rate và Eden sizing cũng ảnh hưởng tần suất.
7. **“Concurrent GC không dùng CPU.”** Không đúng. Concurrent work tiêu thụ CPU trong khi application tiếp tục chạy.
8. **“Pause ngắn nghĩa GC overhead thấp.”** Không đúng. Tổng concurrent CPU có thể cao dù pause ngắn.
9. **“Forced GC cho live set chính xác ở mọi collector.”** Không đúng. Semantics và tác động phụ thuộc collector/runtime.
10. **“JFR allocation bytes luôn là exact.”** Không đúng. Một số event dùng sampling; cần xem recording settings.
11. **“GC log occupancy delta là allocation rate.”** Không đúng. Trong khoảng đó có thể có allocation, death, promotion và collection.
12. **“Một Full GC chắc chắn do memory leak.”** Không đúng. Cần đọc nguyên nhân, heap sizing và collector behavior.
13. **“Object pooling luôn giảm GC.”** Không đúng. Pool có thể tăng live set và giữ object lâu.
14. **“So sánh hai GC event bất kỳ là hợp lệ.”** Không đúng. Cần cùng loại pha, collector, workload và điều kiện.

## 17. Mẫu báo cáo so sánh

~~~text
Service / build:
JDK vendor/version/build:
Collector và flags:
Heap max / container memory:
Workload và concurrency:
Thời lượng warmup / measurement:
Run ID:

Allocation:
  Allocated bytes:
  Allocation rate:
  Top classes/stacks:
  Top allocating threads:
  Event sampling/settings:

Live data:
  Heap used before collection:
  Post-collection occupancy:
  Old-generation trend:
  Survivor/age/promotion evidence:
  Heap dump/root path nếu có:

GC:
  Collection counts by type:
  Pause median/p95/max:
  Concurrent phase duration:
  Total GC CPU:
  Bytes/regions reclaimed:
  Allocation stalls/failures:

Interpretation:
  Allocation churn or retention:
  Evidence:
  Uncertainty:
  Next experiment:
~~~

Ghi đơn vị rõ ràng, timestamp và collector. Không điền giá trị suy đoán khi không có telemetry; ghi N/A.

## 18. Checklist thực hành

- Đã xác nhận JDK, collector, flags và heap limits.
- Đã cố định workload, payload, concurrency và thời lượng.
- Đã tách warmup, steady load, burst và idle.
- Đã đo allocation rate bằng JFR/profiler phù hợp.
- Đã ghi event settings và sampling semantics.
- Đã lấy heap used/committed/max.
- Đã phân biệt snapshot trước GC với post-GC occupancy.
- Đã theo dõi old-generation growth và promotion.
- Đã đọc GC phases theo đúng collector.
- Đã phân biệt STW pause với concurrent work.
- Đã đo pause distribution và GC CPU.
- Đã giữ recording/log cho cùng một timeline.
- Đã dùng heap histogram/dump khi cần tìm retention.
- Đã lặp lại workload và lưu dữ liệu thô.
- Đã tránh forced GC trong phép đo chính.
- Đã phân biệt allocation churn với live-data growth.
- Đã ghi giới hạn của JFR sampling và collector telemetry.

## Kết luận

Allocation rate, live set và GC phases mô tả ba mặt khác nhau của memory behavior. Allocation rate cho biết ứng dụng tạo object nhanh đến đâu; live set cho biết lượng object cần tiếp tục được giữ; GC phases cho biết collector xử lý object chết và quản lý vùng nhớ bằng cách nào. Allocation cao có thể chỉ tạo churn nếu object chết trẻ, trong khi allocation thấp vẫn có thể gây áp lực nếu object được giữ lại và old generation tăng.

Để so sánh có ý nghĩa, hãy đo allocation bằng JFR/profiler với settings rõ ràng, theo dõi heap occupancy và post-GC trend, đọc GC logs theo đúng collector, rồi nối các sự kiện trên cùng timeline workload. Đánh giá đồng thời pause, concurrent CPU, throughput, promotion và live-set growth. Chỉ kết luận leak hoặc cần đổi collector khi xu hướng lặp lại và object/root-path evidence hỗ trợ giả thuyết; một snapshot heap used hay một lần GC không đủ để đưa ra quyết định.
