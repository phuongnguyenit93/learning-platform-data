# Đo GC pause, tần suất GC và áp lực thu hồi

## 1. Vì sao cần quan sát garbage collection?

Garbage collection (GC) thu hồi vùng nhớ heap mà ứng dụng không còn sử dụng. Quá trình này tiêu tốn CPU, băng thông bộ nhớ và đôi khi làm các thread ứng dụng tạm dừng.

Ứng dụng có thể gặp pause dài, GC chạy dày, old generation tăng sau mỗi chu kỳ, full GC lặp lại hoặc concurrent collector chiếm nhiều CPU. Container cũng có thể bị CPU throttling khiến GC hoàn tất chậm hơn và latency tăng.

Chỉ nhìn heap usage không đủ để hiểu các hiện tượng này. Cần quan sát ba nhóm tín hiệu: thời lượng từng GC pause và phân bố p50/p95/p99; tần suất collection/pause theo loại; và áp lực thu hồi thể hiện qua allocation rate, live set, promotion, old-generation occupancy cùng concurrent work.

Đối chiếu các số liệu với latency request, CPU, heap, native memory và trạng thái container để biết GC đang hoạt động bình thường, làm việc quá nhiều hay không theo kịp tốc độ cấp phát.

## 2. Phân biệt các khái niệm GC quan trọng

### 2.1. Collection, pause và concurrent cycle

Một GC collection là hoạt động thu gom theo cách collector định nghĩa. Một collection có thể gồm nhiều pha; không phải mọi pha đều dừng toàn bộ ứng dụng.

Stop-the-world (STW) pause là khoảng thời gian application thread bị dừng tại safepoint để JVM thực hiện công việc cần sự nhất quán toàn cục. Concurrent phase chạy đồng thời với application thread, vẫn tiêu tốn CPU và băng thông bộ nhớ nhưng không nhất thiết làm toàn bộ ứng dụng dừng.

Không đồng nhất số GC cycle với số STW pause, tổng thời gian concurrent cycle với thời gian ứng dụng bị dừng, hoặc GC pause với mọi safepoint.

### 2.2. Young, old và full collection

Trong collector phân thế hệ, young collection thường thu gom vùng chứa object mới tạo. Object sống lâu có thể được promotion sang old generation. Old/mixed collection xử lý thêm vùng nhớ chứa object sống lâu.

Full GC thường là hoạt động thu gom rộng hơn và có thể gây pause lớn tùy collector/JDK. Tên sự kiện và ý nghĩa chính xác phụ thuộc implementation; không suy luận chỉ từ tên MXBean mà không đọc GC log/JFR.

### 2.3. Allocation, reclamation và live set

- **Allocation rate**: tốc độ ứng dụng tạo object hoặc cấp phát vùng nhớ, thường đo bằng byte/giây.
- **Reclamation**: lượng bộ nhớ GC thu hồi hoặc làm sẵn sàng tái sử dụng.
- **Live set**: phần object còn sống và cần được giữ sau một chu kỳ thu gom phù hợp.
- **Promotion rate**: tốc độ object chuyển từ vùng trẻ sang vùng già trong collector có thế hệ.
- **Heap occupancy after GC**: mức heap còn sử dụng sau collection hoặc pha thu gom.

Allocation rate cao không tự động có nghĩa là leak. Ứng dụng có thể tạo nhiều object ngắn hạn nhưng GC thu hồi hiệu quả. Live set tăng dần qua nhiều chu kỳ có thể cho thấy object bị giữ lâu hơn, cache không giới hạn hoặc working set tăng.

### 2.4. Throughput và pause time

Một chỉ số pause fraction đơn giản:

\[
GC_{\text{pause ratio}} =
\frac{\text{Tổng STW pause trong khoảng đo}}
{\text{Thời gian thực của khoảng đo}}
\]

Ví dụ, tổng STW pause là 2 giây trong cửa sổ 60 giây thì pause ratio khoảng 3,3%. Chỉ số này không bao gồm toàn bộ CPU tiêu thụ bởi concurrent GC. Với ZGC hoặc Shenandoah, cần quan sát thêm concurrent CPU và allocation stall.

## 3. Nguồn dữ liệu để đo GC

| Nguồn | Dữ liệu chính | Giới hạn |
|---|---|---|
| GarbageCollectorMXBean | Collection count/time tích lũy theo collector | Không có phân bố từng pause; semantics phụ thuộc collector |
| MemoryPoolMXBean | Heap pool usage và collection usage nếu hỗ trợ | Không phải mọi pool đều có collection usage |
| GC unified logs | Pause, heap trước/sau, cause và các pha | Cần cấu hình log; format khác theo JDK/collector |
| Java Flight Recorder | GC events, pause phases, heap summary, allocation và thread context | Event set/field phụ thuộc JDK và recording settings |
| Metrics exporter | Histogram/counter cho dashboard và alert | Cần biết exporter ánh xạ sự kiện nào |
| Heap dump | Object graph và retained references | Không cung cấp lịch sử pause hoặc allocation rate |

Dùng MXBean để lấy counter rẻ và liên tục. Dùng GC logs/JFR khi cần từng pause, nguyên nhân và pha bên trong. Heap dump phù hợp khi live set tăng hoặc nghi ngờ object bị giữ lâu; nó không thay thế GC event telemetry.

## 4. Đo GC pause theo từng sự kiện

### 4.1. Vì sao cần histogram?

Một counter tổng thời gian GC không cho biết pause phân bố thế nào. Hai hệ thống có tổng pause 1 giây trong một phút có thể có trải nghiệm rất khác: hệ thống A có 100 pause khoảng 10 ms, còn hệ thống B có một pause kéo dài 1 giây. Hệ thống B có thể làm request timeout dù tổng thời gian pause bằng nhau.

Với từng STW pause, ghi nhận timestamp/uptime, duration, collector, loại pause, cause và heap occupancy trước/sau nếu nguồn dữ liệu cung cấp. Từ event duration, tính p50, p95, p99, p99.9 và max trong cửa sổ phù hợp. Với latency nhạy tail, p99 hoặc max có thể quan trọng hơn average.

### 4.2. Cách tính pause ratio

Trong một cửa sổ đo, cộng duration của các STW pause thuộc process:

\[
T_{\text{pause}} = \sum_{i=1}^{n} d_i
\]

Sau đó:

\[
R_{\text{pause}} = \frac{T_{\text{pause}}}{T_{\text{window}}}
\]

Nếu cửa sổ là 300 giây và tổng pause là 4,5 giây, pause ratio là 1,5%. Không cộng concurrent phase duration vào tử số. Nếu log có event pha con nằm trong pause cha, tránh cộng cả parent lẫn child vì sẽ đếm trùng.

### 4.3. Phân biệt GC pause và safepoint duration

Một STW GC pause thường diễn ra tại safepoint, nhưng không phải mọi safepoint đều là GC. JVM có thể dừng thread cho deoptimization, thread dump hoặc một số thao tác VM khác. Nếu request latency tăng nhưng GC pause log không giải thích được, xem safepoint log và JFR để tìm safepoint không liên quan GC.

### 4.4. Pause target không phải cam kết cứng

G1 có thể dùng MaxGCPauseMillis làm mục tiêu điều chỉnh công việc, không phải hard deadline được bảo đảm. Khi heap pressure, allocation rate, object graph hoặc CPU quota không thuận lợi, pause thực tế có thể vượt mục tiêu. Không tăng pause target chỉ để làm GC chạy ít lần mà chưa kiểm tra heap occupancy và nguy cơ full collection.

## 5. Đo tần suất GC và collection time bằng MXBean

### 5.1. GarbageCollectorMXBean

JVM cung cấp GarbageCollectorMXBean qua ManagementFactory. Mỗi bean đại diện cho một collector hoặc một phần collector theo cách implementation công bố. Hai counter thường dùng là getCollectionCount() và getCollectionTime(). Count là số collection tích lũy kể từ khi JVM khởi động nếu được hỗ trợ; time là tổng thời gian collection tích lũy, thường báo bằng millisecond và có tính ước lượng.

Cả hai có thể trả giá trị âm, thường là -1, nếu không hỗ trợ hoặc không có dữ liệu. Không coi -1 là zero.

Lấy hai mẫu cách nhau một khoảng Δt:

\[
f_{\text{collection}} = \frac{\Delta count}{\Delta t}
\]

Nếu count tăng 30 lần trong 60 giây, tần suất collection trung bình là 0,5 lần/giây. Giữ metric riêng theo từng bean/collector thay vì cộng tất cả một cách máy móc.

### 5.2. Thời gian collection trung bình

Có thể tính gần đúng thời gian collection tăng thêm trên mỗi event:

\[
D_{\text{avg}} = \frac{\Delta collectionTime}{\Delta count}
\]

Ví dụ collection time tăng 900 ms trong 30 collection, trung bình khoảng 30 ms/collection. Chỉ số này không phải p95/p99 và không thay thế histogram event-level. Với collector có concurrent phases hoặc nhiều bean, getCollectionTime() có thể không tương đương tổng STW pause. Dùng nó như counter xu hướng; dùng GC log/JFR để đo pause theo event.

### 5.3. Code đọc MXBean

    import java.lang.management.GarbageCollectorMXBean;
    import java.lang.management.ManagementFactory;
    import java.lang.management.MemoryPoolMXBean;
    import java.lang.management.MemoryUsage;

    for (GarbageCollectorMXBean gc :
            ManagementFactory.getGarbageCollectorMXBeans()) {

        long count = gc.getCollectionCount();
        long timeMs = gc.getCollectionTime();

        System.out.printf(
            "collector=%s count=%d collectionTimeMs=%d%n",
            gc.getName(), count, timeMs
        );
    }

    for (MemoryPoolMXBean pool :
            ManagementFactory.getMemoryPoolMXBeans()) {

        MemoryUsage usage = pool.getUsage();
        MemoryUsage afterCollection = pool.getCollectionUsage();

        System.out.printf(
            "pool=%s used=%d max=%d afterGcUsed=%s%n",
            pool.getName(),
            usage == null ? -1 : usage.getUsed(),
            usage == null ? -1 : usage.getMax(),
            afterCollection == null
                ? "unsupported"
                : Long.toString(afterCollection.getUsed())
        );
    }

getCollectionUsage() có thể trả null nếu pool không hỗ trợ hoặc chưa có dữ liệu. Không phải pool nào cũng có một thời điểm collection tương ứng rõ ràng. getUsage() là snapshot hiện tại, không nhất thiết là mức sau GC.

### 5.4. Lấy delta an toàn

Khi xuất counter ra hệ thống metrics:

1. Lưu mẫu trước theo process/JVM identity và collector name.
2. Lấy mẫu mới và kiểm tra giá trị có hợp lệ không.
3. Nếu JVM restart hoặc counter giảm, bắt đầu baseline mới.
4. Chia delta cho elapsed time thực tế, không giả định scheduler chạy chính xác từng giây.
5. Giữ từng collector riêng để tránh cộng trùng hoặc mất ngữ nghĩa.

Counter tích lũy thường reset khi process restart. Nếu hệ thống metrics nối hai JVM incarnation vào cùng series mà không xử lý reset, rate có thể âm hoặc sai.

## 6. Đọc GC log theo phiên bản JDK

### 6.1. Unified logging trên JDK 9 trở lên

Từ JDK 9, HotSpot dùng unified logging. Một cấu hình khởi đầu để ghi GC và safepoint:

    -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M

Cấu hình này bật log các tag GC và safepoint, ghi timestamp/uptime và xoay vòng file theo kích thước cấu hình. Kiểm tra cú pháp và tag với đúng JDK vendor/build; một số môi trường dùng đường dẫn log riêng hoặc collector-specific tag.

Khi cần chi tiết heap hơn, có thể bổ sung selector như gc+heap=debug sau khi đo overhead và dung lượng log. Không bật mức trace quá chi tiết lâu dài trên production nếu chưa kiểm tra tác động.

### 6.2. Các trường cần trích xuất

Tùy collector và JDK, GC log có thể cung cấp loại collection/pause, cause kích hoạt, thời lượng pause, heap trước/sau, region/space occupancy, concurrent phase start/end, promotion, evacuation hoặc allocation failure, cùng safepoint time. Parser phải nhận diện format theo JDK/collector; không viết regex dựa trên một log mẫu rồi giả định dùng được cho mọi phiên bản.

### 6.3. JDK 8

HotSpot JDK 8 thường dùng các flag logging cũ, ví dụ:

    -Xloggc:gc.log
    -XX:+PrintGCDetails
    -XX:+PrintGCDateStamps
    -XX:+PrintGCTimeStamps
    -XX:+UseGCLogFileRotation
    -XX:NumberOfGCLogFiles=5
    -XX:GCLogFileSize=20M

Flag cụ thể và khả năng xoay log phụ thuộc vendor/build. Kiểm tra bằng java -XX:+PrintFlagsFinal -version và thử trên đúng runtime. Không đưa unified logging -Xlog vào JDK 8.

### 6.4. Log rotation và bảo vệ disk

GC log có thể tăng nhanh khi collection xảy ra liên tục hoặc log level quá chi tiết. Dùng file rotation, giới hạn dung lượng, volume phù hợp và thu thập log tập trung trước khi file bị xoay mất. Theo dõi disk usage, lỗi ghi log và quyền ghi của user chạy JVM. Log đầy disk cũng có thể gây thêm sự cố vận hành.

## 7. Dùng JFR để quan sát pause và các pha GC

### 7.1. Sự kiện hữu ích

Java Flight Recorder có thể cung cấp event như jdk.GarbageCollection, jdk.GCPhasePause, jdk.GCPhaseConcurrent, jdk.GCHeapSummary, jdk.GCReferenceStatistics và jdk.ObjectCountAfterGC khi JDK/recording settings hỗ trợ. Tên, field và mức detail có thể thay đổi theo JDK; xem event metadata của recording thực tế.

### 7.2. Ghi recording có thời hạn

Có thể bắt đầu recording bằng jcmd trên JVM đang chạy:

    jcmd <pid> JFR.start name=gc-observe settings=profile duration=5m filename=gc-observe.jfr

Sau khi recording hoàn tất, đọc event cần thiết:

    jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary gc-observe.jfr

Lệnh và option cụ thể phụ thuộc JDK đi kèm. Với production, ưu tiên recording có thời hạn hoặc continuous recording đã được đánh giá overhead và dung lượng. Không tạo recording dày đặc không giới hạn.

### 7.3. Khi nào dùng JFR thay cho GC log?

GC log phù hợp cho theo dõi event GC liên tục, tìm pause và xem heap/cause. JFR bổ sung tương quan với thread, allocation, CPU, lock và event runtime khác. Khi pause xuất hiện cùng allocation spike hoặc thread contention, JFR giúp tìm hoạt động xảy ra quanh thời điểm đó. Chỉ bật event set đủ trả lời câu hỏi và kiểm tra overhead/dung lượng trước khi áp dụng rộng.

## 8. Đánh giá áp lực thu hồi từ allocation và live set

### 8.1. Allocation rate

Allocation rate cho biết tốc độ ứng dụng tạo object. Có thể ước lượng bằng allocation events từ JFR hoặc công cụ profiler/metrics phù hợp:

\[
A_{\text{rate}} = \frac{\Delta \text{allocated bytes}}{\Delta t}
\]

Ví dụ, ứng dụng cấp phát 3 GiB trong 60 giây tương đương khoảng 51,2 MiB/s. Đây là tốc độ allocation, không phải lượng heap đang sống. Allocation rate tăng có thể đến từ request rate cao, object tạm, serialization, boxing, logging, buffer copy hoặc cache churn. So sánh theo request/operation để biết chi phí allocation trên mỗi đơn vị công việc.

Một số cấu hình JFR ghi allocation theo sampling hoặc event settings có thể giới hạn lượng dữ liệu thu thập. Khi đó allocation rate là ước lượng theo recording, không phải accounting chính xác tuyệt đối. Ghi rõ phương pháp đo và so sánh cùng cấu hình khi phân tích xu hướng.

### 8.2. Heap occupancy trước và sau GC

Heap used ngay trước GC thường tăng theo allocation. Giá trị sau GC phản ánh phần còn sống và cấu trúc heap tại thời điểm đo. Nếu after-GC live set ổn định nhưng before-GC occupancy dao động, collector có thể đang thu hồi object ngắn hạn hiệu quả.

Nếu after-GC occupancy tăng qua nhiều chu kỳ tương đương, kiểm tra cache không có eviction/TTL, collection hoặc static field giữ object, listener/callback/ThreadLocal chưa gỡ, queue giữ payload, session/connection context có lifetime dài hoặc working set nghiệp vụ thực sự tăng. Một lần after-GC tăng không đủ kết luận leak; so sánh cùng workload và concurrency.

After-GC pool usage là chỉ báo gần đúng cho live set, không phải phép đo chính xác mọi byte object còn sống. Fragmentation, region chưa được thu hồi, cách collector quản lý pool và thời điểm lấy mẫu có thể làm giá trị khác với retained size trong heap dump. Dùng xu hướng qua nhiều chu kỳ và heap analysis khi cần xác nhận.

### 8.3. Promotion rate và old generation

Với collector có thế hệ, promotion rate cao có thể làm old generation tăng nhanh. Nguyên nhân có thể là object thực sự sống lâu, queue giữ request quá lâu, cache churn hoặc tuổi object bị kéo dài do workload.

Theo dõi old-generation occupancy sau collection và số lần mixed/full collection. Nếu old gen tăng nhưng sau collection vẫn giảm về baseline, có thể chỉ là working set biến động. Nếu baseline tăng liên tục qua các chu kỳ cùng tải, điều tra retained references và cache/queue.

### 8.4. Dấu hiệu reclamation pressure

- Young GC xảy ra dày hơn trong khi throughput request không tăng tương ứng.
- Old gen tăng nhanh hoặc mixed/full GC xuất hiện thường xuyên.
- Allocation rate tiến gần khả năng thu hồi của collector.
- Concurrent cycle chạy gần như liên tục.
- Collector báo allocation stall, evacuation failure hoặc không đủ vùng trống.
- Heap after-GC tăng qua nhiều chu kỳ.
- GC CPU tăng cùng lúc application CPU bị thiếu headroom.
- Pause hoặc request latency tăng theo.

Không có một ngưỡng allocation rate chung cho mọi JVM. Khả năng thu hồi phụ thuộc collector, heap size, object lifetime, CPU, memory bandwidth và cấu hình container.

## 9. Diễn giải tín hiệu theo collector

### 9.1. G1

G1 chia heap thành region và thực hiện young/mixed collection. Một số tín hiệu cần theo dõi:

- Young pause frequency và duration.
- Mixed pause frequency và duration.
- Concurrent marking cycle duration.
- Old-region occupancy sau mixed collection.
- Humongous allocation/region usage.
- Evacuation failure hoặc to-space exhausted.
- Full GC xuất hiện và nguyên nhân.

G1 có thể điều chỉnh số region thu gom để hướng tới pause target, nhưng không bảo đảm mỗi pause nằm dưới MaxGCPauseMillis. Nếu mixed collection không thu hồi đủ region hoặc concurrent marking không theo kịp allocation, heap pressure có thể tăng.

### 9.2. ZGC

ZGC thực hiện phần lớn công việc thu gom đồng thời với ứng dụng và hướng tới pause ngắn. Vì vậy, chỉ nhìn pause count hoặc tổng pause có thể bỏ qua chi phí concurrent GC. Theo dõi pause duration/tail, concurrent cycle duration, CPU time dùng cho GC, allocation stall nếu event/log cung cấp, heap headroom và live set.

ZGC có nhiều thay đổi giữa các JDK release; cách triển khai generational và non-generational cũng phụ thuộc phiên bản. Đọc log và tài liệu đúng runtime đang chạy.

### 9.3. Shenandoah

Shenandoah cũng thực hiện phần lớn công việc thu gom đồng thời. Ngoài pause, cần theo dõi concurrent cycle, thời gian GC chiếm CPU, allocation pressure và trạng thái evacuation/relocation. Một pause ngắn không có nghĩa GC cost thấp: nếu concurrent GC chiếm nhiều CPU, throughput ứng dụng có thể giảm dù STW pause vẫn nằm trong mục tiêu.

### 9.4. Collector khác và tên event

Serial, Parallel, CMS ở JDK cũ và các collector khác có mô hình pause/cycle khác nhau. CMS đã bị loại bỏ khỏi các JDK mới, nên không dùng ví dụ cấu hình cũ mà không kiểm tra runtime.

Không viết dashboard dựa duy nhất vào tên collector. Xây metric theo khái niệm chung như pause duration, collection event, concurrent phase, allocation rate và post-GC occupancy, đồng thời giữ nhãn collector/event type để phân tích.

## 10. Thiết kế metric GC cho dashboard

### 10.1. Metric event và counter

Một bộ metric hữu ích có thể gồm:

| Metric khái niệm | Loại | Ý nghĩa |
|---|---|---|
| jvm_gc_pause_seconds | Histogram | Duration từng STW pause |
| jvm_gc_pause_events_total | Counter | Số pause theo collector/type |
| jvm_gc_collection_events_total | Counter | Số collection/cycle theo bean |
| jvm_gc_collection_time_seconds_total | Counter | Collection time tích lũy từ MXBean |
| jvm_gc_allocation_bytes_total | Counter | Byte allocation tích lũy nếu nguồn hỗ trợ |
| jvm_gc_live_bytes_after_collection | Gauge | Heap usage sau collection khi có dữ liệu |
| jvm_memory_used_bytes | Gauge | Heap pool usage hiện tại |
| jvm_gc_concurrent_phase_seconds | Histogram/counter | Thời gian pha concurrent nếu thu được |
| jvm_gc_overhead_ratio | Gauge | Tỷ lệ STW pause trong cửa sổ |
| jvm_gc_promotion_bytes_total | Counter | Promotion nếu collector/exporter hỗ trợ |

Tên metric tùy exporter. Một exporter có thể đặt tên theo Micrometer hoặc Prometheus convention. Ghi rõ nguồn và semantics trước khi dùng trong alert.

### 10.2. Labels và cardinality

Labels hữu ích có thể là gc (collector/bean), action hoặc phase (young, mixed, full, concurrent nếu mapping ổn định), cause đã chuẩn hóa, pool và instance/JVM identity theo chuẩn hệ thống giám sát.

Không dùng request ID, object class name không giới hạn hoặc payload value làm label. Cause cần được chuẩn hóa thành tập giá trị nhỏ; nếu dùng nguyên văn chuỗi từ log có thể tạo cardinality không kiểm soát.

### 10.3. Dashboard nên có các panel nào?

1. Pause duration p50/p95/p99/max.
2. Tổng pause time và pause ratio theo cửa sổ.
3. Pause/collection count trên phút theo collector.
4. Heap used và occupancy sau GC theo pool.
5. Allocation rate và promotion rate nếu có.
6. Old-gen/live-set trend.
7. Concurrent GC duration/CPU và allocation stalls.
8. Full GC, evacuation failure hoặc các sự kiện bất thường.
9. Request latency/error rate cùng trục thời gian.
10. CPU throttling, CPU usage và container memory headroom.

Không chỉ tạo một panel GC count. Count tăng có thể bình thường nếu pause ngắn và heap được thu hồi tốt.

## 11. Xây dựng cảnh báo có ý nghĩa

### 11.1. Alert theo SLO pause

Đặt ngưỡng pause theo ngân sách latency của dịch vụ. Nếu endpoint có latency SLO 200 ms, một pause 500 ms có thể làm nhiều request vi phạm SLO; một hệ thống batch có thể chấp nhận pause dài hơn.

Cảnh báo có thể dựa trên p99 pause vượt ngưỡng trong nhiều cửa sổ, một pause đơn lẻ vượt mức sự cố nghiêm trọng, pause ratio tăng kéo dài, tổng pause time tiêu thụ phần lớn latency budget hoặc pause tăng đồng thời với request p99/timeout. Không dùng một ngưỡng p99 cố định cho mọi ứng dụng.

### 11.2. Alert theo tần suất và xu hướng

GC frequency cao chỉ đáng báo động khi kết hợp với allocation, pause, CPU hoặc reclamation pressure. Có thể cảnh báo khi young GC rate tăng mạnh so với baseline ở cùng throughput, full GC xuất hiện lặp lại, concurrent cycles gần như liên tục, collection time tăng trong khi request throughput không tăng hoặc old-gen after-GC tăng qua nhiều cửa sổ.

Một burst ngắn có thể là hành vi bình thường sau batch. Dùng cửa sổ đủ dài và ngưỡng dựa trên baseline/SLO để tránh alert noise.

### 11.3. Alert theo memory pressure

- Heap after-GC tiến sát giới hạn và không giảm.
- Old generation tiếp tục tăng qua nhiều collection.
- Allocation stall hoặc evacuation failure.
- Full GC liên tục nhưng thu hồi rất ít.
- GC overhead cao cùng throughput ứng dụng giảm.
- Container memory headroom giảm dù heap không tăng tương ứng.

Nếu heap ổn định nhưng container memory tăng, điều tra direct/native memory và cgroup; không quy mọi memory pressure cho GC.

### 11.4. Phân cấp cảnh báo

- **Warning**: pause p99 hoặc GC rate tăng so với baseline nhưng SLO vẫn đạt.
- **Critical**: pause/GC overhead làm SLO miss, full GC lặp lại hoặc heap không còn headroom.
- **Emergency**: allocation failure, repeated evacuation failure, OOM risk hoặc container sắp chạm memory limit.

Mỗi alert cần chỉ rõ metric, cửa sổ, instance/collector, ngưỡng và runbook đầu tiên. Alert không nên chỉ nói GC high.

## 12. Quy trình điều tra GC chậm hoặc quá thường xuyên

1. **Xác định ảnh hưởng tới người dùng**: đối chiếu pause event với request latency p95/p99, timeout/error rate, queue age, throughput, thread scheduling và CPU throttling.
2. **Xác định loại sự kiện**: từ GC log/JFR phân loại young, mixed/old, full, concurrent cycle, safepoint ngoài GC hoặc allocation stall/failure.
3. **Xem heap trước/sau GC**: nếu heap giảm nhiều sau young GC và old-gen ổn định, workload có thể tạo nhiều object ngắn hạn. Nếu old-gen sau collection tăng dần, lấy heap dump ở các thời điểm so sánh, xem dominator tree và path to GC roots.
4. **Kiểm tra allocation và promotion**: dùng JFR/profiler tìm allocation hot spots theo class, stack trace hoặc operation; kiểm tra payload copy, serialization, object churn, boxing, temporary collections và cache churn.
5. **Kiểm tra CPU và container**: đối chiếu CPU usage/throttling, quota/cpuset, GC thread count/CPU, host pressure và scheduling delay.
6. **Thay đổi từng biến và xác nhận**: sau khi có bằng chứng, thay đổi heap size, collector option, allocation path, cache policy hoặc worker concurrency; chạy cùng workload và so sánh pause distribution, frequency, live set, throughput, CPU và container memory.

Không dùng System.gc() làm biện pháp xử lý định kỳ hoặc cách chứng minh leak đã hết. Nó có thể gây pause và không sửa được object còn reachable.

## 13. Ví dụ chẩn đoán: pause tăng sau một đợt tải

Một API Java có request p99 tăng từ 180 ms lên 700 ms trong peak. Dashboard chỉ hiển thị heap usage khoảng 75%, nên ban đầu nhóm vận hành nghi ngờ database.

GC log cho thấy young pause tăng tần suất và p99 pause tăng. Heap sau young GC vẫn giảm về mức nền, còn old-gen occupancy ổn định. JFR cho thấy allocation rate tăng mạnh trong endpoint chuyển đổi JSON; mỗi request tạo nhiều bản sao byte array và object trung gian.

Nhóm kiểm tra CPU và thấy GC cùng application thread cạnh tranh trong container. Họ tối ưu đường serialize để giảm bản sao, giới hạn concurrency của endpoint nặng và giữ buffer reuse trong phạm vi ownership an toàn.

Sau thay đổi, allocation bytes trên mỗi request giảm, young GC rate giảm ở cùng throughput, pause p99 giảm, request p99 trở lại gần SLO và old-gen after-GC vẫn ổn định. Nguyên nhân chính là allocation churn dưới peak load, làm GC chạy thường xuyên hơn và cạnh tranh CPU với request.

## 14. Ví dụ chẩn đoán: old generation tăng qua nhiều chu kỳ

Một worker xử lý batch có heap used tăng dần. Young GC vẫn chạy đều nhưng old generation sau mixed collection không trở về mức nền. Full GC xuất hiện nhiều lần và thu hồi ít bộ nhớ.

Nhóm lấy heap dump ở hai thời điểm sau khi chạy cùng một batch size. So sánh dominator tree cho thấy một cache kết quả được giữ bởi static map và không có giới hạn số entry. Một số entry giữ cả payload lớn.

Nhóm đặt giới hạn cache, TTL/eviction, giảm số batch đồng thời và thêm byte budget cho kết quả đang chờ. Sau khi chạy lại cùng workload, old-gen after-GC ổn định và full GC không còn lặp lại.

Một live set tăng có thể phản ánh working set nghiệp vụ lớn hơn, không nhất thiết là leak. Bằng chứng quyết định đến từ object retention và đường tham chiếu, không chỉ từ heap graph theo thời gian.

## 15. Những lỗi diễn giải GC thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Chỉ nhìn heap used | Không cho biết pause, allocation hay live set | Kết hợp GC events và after-GC occupancy |
| Coi collection count là pause count | Một cycle có nhiều pha hoặc semantics riêng | Đọc MXBean theo bean và event log |
| Coi collection time là tổng STW pause | Semantics phụ thuộc collector | Dùng GC log/JFR để tính pause |
| Dùng average pause thay p99 | Che giấu pause dài | Thu histogram theo event |
| Cộng cả parent và child GC phase | Có thể đếm duration trùng | Chỉ cộng event pause ở cùng cấp |
| Coi mọi safepoint là GC | Có safepoint không liên quan GC | Đối chiếu safepoint và GC logs |
| Coi concurrent GC là pause | Concurrent phase không dừng toàn bộ app | Theo dõi CPU và duration riêng |
| Báo động chỉ vì GC count cao | Nhiều collection ngắn có thể bình thường | Kết hợp pause, throughput và pressure |
| Kết luận leak từ một lần after-GC tăng | Có thể do workload/live set thay đổi | So sánh nhiều chu kỳ cùng workload |
| Đặt pause target như hard guarantee | Collector không thể bảo đảm mọi pause | Xem là target và đo kết quả |
| Tăng Xmx ngay khi Full GC xuất hiện | Có thể chỉ kéo dài thời gian tới OOM | Kiểm tra live set, allocation và retention |
| Dùng System.gc() để xử lý | Không sửa reference retention và có thể gây pause | Tìm nguyên nhân giữ object |
| Bỏ qua CPU throttling | GC có thể thiếu CPU để hoàn thành | Đối chiếu cgroup CPU và GC CPU |
| Dùng parser GC log cho mọi JDK | Format và tag thay đổi | Version parser theo JDK/collector |

## 16. Checklist triển khai GC observability

- [ ] Ghi nhận JDK vendor, version, build và collector đang chạy.
- [ ] Thu GarbageCollectorMXBean count/time theo từng bean.
- [ ] Xử lý giá trị -1, counter reset và JVM restart.
- [ ] Thu histogram duration từng STW pause từ GC log hoặc JFR.
- [ ] Tính pause ratio mà không cộng trùng pha con.
- [ ] Phân biệt collection cycle, STW pause và concurrent phase.
- [ ] Theo dõi young/mixed/full hoặc event tương ứng với collector.
- [ ] Thu heap usage và after-GC collection usage khi pool hỗ trợ.
- [ ] Theo dõi allocation rate, promotion và live-set trend nếu có.
- [ ] Đối chiếu GC với request latency, throughput, CPU và queue.
- [ ] Theo dõi concurrent GC CPU và allocation stall với ZGC/Shenandoah.
- [ ] Đối chiếu CPU throttling và container memory headroom.
- [ ] Cấu hình log rotation và giới hạn dung lượng GC log.
- [ ] Dùng JFR có thời hạn hoặc continuous recording đã đánh giá overhead.
- [ ] Đặt alert theo SLO, pause tail và xu hướng pressure.
- [ ] Không dùng một ngưỡng GC count chung cho mọi workload.
- [ ] Dùng heap dump để xác nhận object retention khi live set tăng.
- [ ] Kiểm thử dưới tải đại diện và so sánh trước/sau khi tuning.

## 17. Kết luận

Đo GC pause, tần suất GC và áp lực thu hồi cần ba góc nhìn riêng. GC logs/JFR cung cấp duration từng pause và các pha; MXBean cung cấp collection counters tích lũy; heap, allocation và after-GC occupancy cho biết collector có đang theo kịp workload hay không.

Khi quan sát:

1. Thu pause histogram và pause ratio từ event-level data.
2. Dùng MXBean count/time như counter xu hướng, giữ từng collector riêng.
3. Phân biệt STW pause với concurrent GC và safepoint không liên quan GC.
4. Theo dõi allocation rate, promotion, old-gen/live-set và dấu hiệu allocation stall.
5. Đối chiếu GC với request latency, CPU throttling và container memory.
6. Đặt alert theo SLO và xu hướng, không chỉ theo số lần collection.
7. Dùng JFR/heap dump để tìm allocation hot spot và object retention trước khi thay đổi cấu hình.

GC hoạt động hiệu quả khi pause nằm trong ngân sách latency, collector thu hồi đủ nhanh so với tốc độ cấp phát và live set ổn định theo workload. Chỉ số đúng phạm vi giúp phân biệt allocation churn, memory retention, CPU starvation và áp lực heap trước khi chúng gây lỗi phục vụ.

