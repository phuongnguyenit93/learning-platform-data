# ZGC phân thế hệ và thay đổi chế độ hỗ trợ theo JDK

ZGC là bộ thu gom rác của HotSpot được thiết kế cho heap lớn và độ trễ dừng ứng dụng thấp. Phần lớn công việc đánh dấu và di chuyển object được thực hiện đồng thời với ứng dụng; các pha cần dừng thread được giữ ngắn bằng những cơ chế như colored pointers, load barriers và phối hợp thread tại các điểm thích hợp.

Ban đầu, ZGC chỉ có một thế hệ (non-generational). Từ JDK 21, HotSpot bổ sung **Generational ZGC**, chia heap thành young generation và old generation để tận dụng đặc điểm nhiều object mới tạo thường chết sớm. Qua các bản JDK, chế độ này chuyển từ thử nghiệm sang mặc định, rồi trở thành chế độ duy nhất được hỗ trợ.

Khi lựa chọn ZGC, cần xem cả hai khía cạnh: workload có phù hợp với collector độ trễ thấp hay không, và JDK đang chạy hỗ trợ chế độ ZGC nào. Một cấu hình từng hợp lệ trên JDK 21 có thể không còn ý nghĩa trên JDK 24 trở lên.

## 1. ZGC giải quyết bài toán gì?

GC truyền thống thường cần một hoặc nhiều khoảng stop-the-world (STW) để đánh dấu, sao chép hoặc compact object. Với heap lớn, nếu phần lớn công việc phải chờ tất cả application thread dừng, pause có thể tăng và làm tail latency của dịch vụ bị ảnh hưởng.

ZGC hướng tới:

- Pause time rất ngắn và ít phụ thuộc trực tiếp vào dung lượng heap.
- Thu gom và di chuyển object đồng thời với application threads ở phần lớn chu kỳ.
- Hỗ trợ heap lớn.
- Giảm tác động của GC pause tới ứng dụng nhạy latency.

ZGC không loại bỏ hoàn toàn STW. Một số thao tác như xử lý root hoặc chuyển pha cần phối hợp thread vẫn có thể dừng ứng dụng trong khoảng ngắn. ZGC cũng tiêu thụ CPU và bộ nhớ để thực hiện concurrent work. Nếu CPU quota thiếu hoặc allocation rate vượt khả năng thu gom, ứng dụng vẫn có thể gặp áp lực bộ nhớ và độ trễ.

### 1.1. Khi nào nên đánh giá ZGC?

ZGC đáng được thử nghiệm khi:

- Dịch vụ có heap lớn và yêu cầu p99/p999 latency chặt.
- Pause của collector hiện tại là một phần đáng kể trong latency budget.
- Workload tạo nhiều object nhưng vẫn cần duy trì throughput tốt.
- Có đủ CPU headroom cho concurrent GC.
- Đội vận hành có khả năng quan sát GC log, JFR và heap occupancy.

ZGC không mặc nhiên là lựa chọn tốt nhất cho mọi ứng dụng. Với heap nhỏ, throughput là ưu tiên chính hoặc CPU bị giới hạn chặt, G1 hoặc Parallel GC có thể phù hợp hơn. Cần benchmark theo tải thật và SLA thay vì chọn collector theo tên gọi.

## 2. Cách ZGC thực hiện công việc đồng thời

ZGC là concurrent, compacting collector. Nó có thể đánh dấu object sống và di chuyển object sang vị trí mới trong khi application threads tiếp tục chạy.

Một chu kỳ ở mức khái niệm gồm:

1. Xác định roots và bắt đầu marking.
2. Đánh dấu các object reachable.
3. Chọn vùng/page có thể thu hồi và lập kế hoạch relocation.
4. Copy object sống sang vị trí mới trong khi ứng dụng tiếp tục hoạt động.
5. Cập nhật hoặc xử lý các reference để chúng trỏ tới object hợp lệ.
6. Thu hồi vùng cũ khi không còn reference cần dùng.

Tên phase và thứ tự cụ thể thay đổi theo phiên bản và chế độ ZGC. Không nên dùng sơ đồ khái niệm này để suy ra một log line chính xác của mọi JDK.

### 2.1. Colored pointers

ZGC dùng các bit metadata trong object reference, thường được mô tả là **colored pointers**, để mã hóa trạng thái liên quan tới marking và relocation. Nhờ vậy, runtime có thể nhận biết reference đang ở trạng thái nào và cần xử lý ra sao khi truy cập.

Colored pointers là chi tiết triển khai của HotSpot. Ứng dụng Java không được phép tự giải mã reference hoặc giả định địa chỉ object có một bố cục cụ thể. Reference vẫn là giá trị opaque theo ngôn ngữ Java.

### 2.2. Load barriers

Khi application thread đọc một reference, ZGC có thể thực hiện load barrier để kiểm tra trạng thái reference. Nếu object đã được di chuyển, barrier có thể theo forwarding metadata tới vị trí mới và giúp ứng dụng tiếp tục dùng reference hợp lệ.

Load barrier là một phần quan trọng giúp ZGC di chuyển object đồng thời mà không buộc toàn bộ ứng dụng dừng trong suốt quá trình relocation.

Barrier có chi phí trên đường truy cập reference. HotSpot tối ưu fast path và slow path theo trạng thái object, nhưng không nên giả định load barrier hoàn toàn miễn phí. Khi đánh giá hiệu năng, hãy đo CPU, throughput, allocation và latency trên workload thực tế.

### 2.3. Concurrent không có nghĩa không cần CPU

ZGC chuyển nhiều công việc từ STW sang concurrent phases. Những phase đó chạy song song với ứng dụng và cần CPU. Nếu container chỉ có ít CPU hoặc application threads đã bão hòa CPU, collector có thể không theo kịp allocation rate.

Vì vậy, ZGC cần đủ CPU headroom. Tăng heap mà không bảo đảm CPU có thể chỉ trì hoãn thời điểm áp lực bộ nhớ xuất hiện.

## 3. ZGC non-generational và giới hạn của một thế hệ

Trong chế độ non-generational, ZGC quản lý heap như một thế hệ. Collector đánh dấu và thu gom object trong cùng không gian thế hệ, không tách riêng object mới tạo với object sống lâu.

Điều này vẫn có thể đáp ứng mục tiêu low-latency và heap lớn. Tuy nhiên, nhiều workload Java có đặc điểm:

- Rất nhiều object được tạo trong thời gian ngắn.
- Phần lớn object chết trước khi sống lâu.
- Một phần nhỏ object được giữ lâu qua nhiều chu kỳ.
- Object mới và object lâu năm có tần suất thay đổi khác nhau.

Nếu collector xử lý toàn heap theo cùng một chính sách, nó không tận dụng đầy đủ khác biệt về tuổi thọ. Đây là động lực chính cho Generational ZGC.

### 3.1. Vì sao generational hypothesis hữu ích?

Generational hypothesis quan sát rằng trong nhiều ứng dụng, đa số object mới tạo sẽ sớm không còn reachable, trong khi một nhóm nhỏ sống lâu hơn.

Nếu collector thu gom young generation thường xuyên hơn, nó có thể xử lý object ngắn hạn mà không phải thực hiện công việc tương đương trên toàn heap mỗi lần. Old generation được thu gom theo chu kỳ riêng phù hợp với object sống lâu.

Đây là xu hướng phổ biến, không phải quy luật cho mọi workload. Một ứng dụng giữ gần như tất cả object hoặc tạo object sống lâu ngay từ đầu có thể không nhận được lợi ích giống một dịch vụ có nhiều temporary objects.

## 4. Generational ZGC là gì?

Generational ZGC chia heap thành hai thế hệ logic:

- **Young generation:** nơi object mới thường được cấp phát và nơi các object ngắn hạn được thu hồi thường xuyên.
- **Old generation:** nơi object sống đủ lâu được giữ lại sau quá trình aging/promotion và được thu gom theo chu kỳ riêng.

Mỗi thế hệ có trạng thái marking và collection work phù hợp. Young collection thường diễn ra thường xuyên hơn; old generation collection thường ít thường xuyên hơn và xử lý phần object sống lâu.

~~~mermaid
flowchart TD
    A["Object mới được cấp phát"] --> B["Young generation"]
    B --> C{"Object còn reachable khi young collection?"}
    C -- "Không" --> D["Thu hồi object"]
    C -- "Có" --> E["Tiếp tục sống / aging"]
    E --> F{"Đủ điều kiện promotion?"}
    F -- "Chưa" --> B
    F -- "Rồi" --> G["Old generation"]
    G --> H["Old-generation marking và collection"]
    H --> I{"Object còn reachable?"}
    I -- "Không" --> J["Thu hồi object"]
    I -- "Có" --> K["Tiếp tục sống trong old generation"]
~~~

Sơ đồ chỉ diễn tả vòng đời khái niệm. Quy tắc promotion, thời điểm collection và cách tổ chức page phụ thuộc implementation của Generational ZGC.

### 4.1. Young collection

Young collection tập trung vào object mới và object còn ở young generation. Vì nhiều object ngắn hạn đã chết, collector có thể thu hồi phần lớn vùng young mà không phải xử lý toàn bộ old generation ở mỗi lần.

Object còn sống có thể tiếp tục ở young hoặc được promote sang old theo chính sách tuổi thọ và collector. Không nên giả định một object được promote sau đúng một số lần collection cố định; đây là quyết định implementation.

### 4.2. Old collection

Old collection xử lý object đã sống lâu hơn và đang nằm trong old generation. Nó có thể diễn ra đồng thời với ứng dụng và có lịch hoạt động khác young collection.

Nếu old live set lớn, old collection vẫn cần CPU và thời gian concurrent work. Generational không làm cho old generation miễn phí hoặc không bao giờ gây áp lực bộ nhớ.

### 4.3. Theo dõi tham chiếu giữa hai thế hệ

Khi object ở old generation trỏ tới object ở young generation, young collection cần biết về incoming reference đó mà không phải quét toàn bộ old generation mỗi lần.

Collector cần duy trì thông tin tham chiếu liên thế hệ, thường thông qua remembered-set hoặc cơ chế barrier tương đương. Các phép ghi reference có thể kích hoạt store/write barrier để ghi nhận vùng hoặc cạnh cần được theo dõi.

Cơ chế cụ thể của ZGC khác với card table/remembered set của G1. Không nên giả định mọi collector dùng cùng cấu trúc hoặc cùng cách cập nhật.

## 5. Lợi ích và chi phí của Generational ZGC

### 5.1. Lợi ích kỳ vọng

- Young objects chết sớm có thể được thu hồi thường xuyên hơn.
- Công việc collection có thể tập trung vào thế hệ đang có nhiều garbage.
- Object sống lâu không nhất thiết bị xử lý lại trong mọi young collection.
- Workload allocation-heavy có thể đạt throughput tốt hơn so với non-generational ZGC.
- Vẫn giữ mục tiêu pause ngắn của ZGC.

Lợi ích thực tế phụ thuộc tỷ lệ object sống sót, allocation rate, live set, CPU headroom và pattern reference mutation.

### 5.2. Chi phí và trade-off

Generational ZGC cần duy trì trạng thái riêng cho các thế hệ và theo dõi reference giữa chúng. Điều đó có thể tạo thêm:

- Barrier work trên reference writes.
- Metadata và remembered-set tracking.
- Promotion work khi object sống lâu.
- Concurrent work cho cả young và old collection.
- Phức tạp hơn khi đọc log vì cần phân biệt generation và loại collection.

Nếu workload có ít object chết sớm hoặc hầu hết object sống lâu, lợi ích generational có thể nhỏ. Hãy dùng số liệu để đánh giá thay vì giả định generational luôn nhanh hơn.

## 6. Lịch sử hỗ trợ theo JDK

Chế độ ZGC đã thay đổi đáng kể qua các bản JDK. Các mốc quan trọng của HotSpot:

| JDK | Trạng thái ZGC |
|---|---|
| JDK 11 | ZGC xuất hiện dưới dạng experimental, non-generational |
| JDK 15 | ZGC trở thành tính năng production |
| JDK 21 | Generational ZGC được giới thiệu dưới dạng experimental; non-generational vẫn là chế độ mặc định |
| JDK 22 | Generational ZGC tiếp tục ở trạng thái experimental, có thể bật tường minh |
| JDK 23 | Generational ZGC trở thành mặc định; non-generational mode bị deprecated |
| JDK 24 | Non-generational mode bị loại bỏ; ZGC chỉ còn chế độ generational |

Các mốc này mô tả OpenJDK/HotSpot. Vendor có thể backport thay đổi, thêm bản vá hoặc thay đổi thời điểm hỗ trợ trong bản phân phối. Khi vận hành, cần ghi chính xác vendor, version và build number.

### 6.1. JDK 11: ZGC experimental

ZGC được đưa vào HotSpot ở JDK 11 dưới dạng experimental feature. Cấu hình thường cần mở khóa experimental VM options và bật ZGC:

~~~shell
java -XX:+UnlockExperimentalVMOptions -XX:+UseZGC -jar service.jar
~~~

Ở giai đoạn này, ZGC là non-generational. Không áp dụng các cờ Generational ZGC của JDK 21 cho JDK 11.

### 6.2. JDK 15: ZGC production

JEP 377 đưa ZGC thành production feature trong JDK 15. Từ đây, có thể chọn bằng:

~~~shell
java -XX:+UseZGC -jar service.jar
~~~

ZGC vẫn non-generational trong các phiên bản trước khi Generational ZGC xuất hiện. Việc chuyển thành production không có nghĩa ZGC là collector mặc định hoặc phù hợp cho mọi ứng dụng.

### 6.3. JDK 21 và JDK 22: Generational ZGC experimental

JEP 439 giới thiệu Generational ZGC trong JDK 21. Trong giai đoạn experimental, có thể bật bằng cờ:

~~~shell
java -XX:+UseZGC -XX:+ZGenerational -jar service.jar
~~~

Trên một số build hoặc vendor, trạng thái cờ experimental có thể yêu cầu tùy chọn mở khóa experimental VM options. Hãy đọc thông báo khởi động và kiểm tra flags của chính JDK đang dùng.

Nếu không bật ZGenerational, ZGC vẫn chạy ở chế độ non-generational trong JDK 21/22. Đây là giai đoạn thích hợp để benchmark hai chế độ trên workload đại diện, nhưng không nên coi experimental mode là cấu hình production mặc định nếu chưa đánh giá rủi ro và hỗ trợ vendor.

### 6.4. JDK 23: Generational ZGC trở thành mặc định

JEP 474 chuyển Generational ZGC thành chế độ mặc định trong JDK 23 và deprecated non-generational mode.

Trong cấu hình thông thường, chỉ cần:

~~~shell
java -XX:+UseZGC -jar service.jar
~~~

Không cần thêm ZGenerational để bật chế độ mặc định. Trong giai đoạn chuyển tiếp, JDK 23 còn cung cấp cách chọn non-generational mode bằng cờ tắt generational trên build hỗ trợ:

~~~shell
java -XX:+UseZGC -XX:-ZGenerational -jar service.jar
~~~

Đây là chế độ đã deprecated, chỉ nên dùng khi cần so sánh hoặc migration có kiểm soát. Không nên giữ cờ này trong cấu hình dài hạn mà không có lý do rõ ràng.

### 6.5. JDK 24: loại bỏ non-generational mode

JEP 490 loại bỏ non-generational ZGC trong JDK 24. Từ phiên bản này, ZGC chỉ còn generational mode.

Vì vậy:

- Không dùng -XX:-ZGenerational để yêu cầu non-generational mode.
- Loại bỏ cờ chuyển tiếp cũ khỏi script khởi động.
- Dùng -XX:+UseZGC để chọn ZGC; chế độ generational là hành vi duy nhất.
- Kiểm tra startup log và VM flags nếu một cấu hình cũ vẫn truyền cờ đã obsolete hoặc bị loại bỏ.

Khi nâng cấp lên JDK 24+, không nên cố tái tạo non-generational mode bằng cách kết hợp các cờ cũ. Hãy benchmark Generational ZGC và đánh giá lại heap sizing, CPU headroom cùng latency.

## 7. Bảng chọn cờ theo phiên bản

| Phiên bản HotSpot | Cấu hình khởi đầu | Lưu ý |
|---|---|---|
| JDK 11 | -XX:+UnlockExperimentalVMOptions -XX:+UseZGC | ZGC experimental, non-generational |
| JDK 15–20 | -XX:+UseZGC | ZGC production, non-generational |
| JDK 21–22 | -XX:+UseZGC -XX:+ZGenerational | Bật Generational ZGC experimental |
| JDK 23 | -XX:+UseZGC | Generational là mặc định; non-generational deprecated |
| JDK 24+ | -XX:+UseZGC | Chỉ còn Generational ZGC |

Cờ có thể thay đổi theo vendor hoặc build. Xác nhận bằng:

~~~shell
java -version
java -XX:+PrintFlagsFinal -version
~~~

Với tiến trình đang chạy:

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

Không nên suy ra chế độ đang chạy chỉ từ file cấu hình. Một launcher có thể bỏ qua cờ, container có thể dùng JDK khác hoặc vendor build có hành vi khác. Hãy xác minh runtime thực tế.

## 8. Cấu hình ZGC cơ bản

Một cấu hình tối thiểu trên JDK hiện đại:

~~~shell
java -XX:+UseZGC -Xms4g -Xmx4g -jar service.jar
~~~

Xms đặt heap ban đầu/tối thiểu theo semantics của JVM; Xmx đặt giới hạn heap tối đa. Chọn kích thước theo live set, allocation burst, headroom và giới hạn bộ nhớ của container.

ZGC cũng hỗ trợ soft maximum heap size qua:

~~~shell
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar service.jar
~~~

SoftMaxHeapSize là mục tiêu mềm mà collector cố gắng tôn trọng khi có thể; Xmx vẫn là giới hạn cứng. Không xem soft max là bảo đảm tiến trình sẽ không vượt mức đó.

### 8.1. Heap size và headroom

ZGC cần đủ không gian để allocation tiếp tục trong khi concurrent collection đang chạy. Nếu heap quá sát live set, collector có ít khoảng trống để di chuyển object và hấp thụ allocation burst.

Khi chọn heap, hãy tính:

- Live set ở steady state.
- Allocation rate trong giờ cao điểm.
- Tốc độ thu gom của collector.
- Dung lượng object tạm thời và buffer.
- CPU quota dành cho concurrent GC.
- Memory limit của container, bao gồm native memory và các thành phần ngoài Java heap.

Không đặt Xmx bằng toàn bộ container memory. Metaspace, thread stacks, direct buffers, code cache, native libraries và memory mapping cũng cần RAM.

### 8.2. Uncommit memory

ZGC có khả năng trả một phần heap memory không còn cần thiết về hệ điều hành trong các điều kiện phù hợp. Các cờ liên quan có thể gồm:

- ZUncommit: bật/tắt khả năng uncommit theo hỗ trợ của JDK.
- ZUncommitDelay: thời gian chờ trước khi uncommit các vùng đủ điều kiện.

Giá trị mặc định và trạng thái cờ phụ thuộc JDK. Nếu Xms bằng Xmx, khả năng giảm committed heap có thể bị giới hạn bởi minimum heap. Kiểm tra flags và GC log trước khi kết luận vì sao RSS không giảm ngay sau khi tải giảm.

Uncommit heap không đồng nghĩa toàn bộ process RSS sẽ giảm tương ứng. Native memory, page cache, thread stack và allocator có thể giữ memory riêng.

## 9. Đọc GC log của ZGC

Trên JDK 9 trở lên, dùng unified logging:

~~~shell
java -XX:+UseZGC -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Có thể thêm safepoint logging để đối chiếu các khoảng dừng:

~~~shell
java -XX:+UseZGC -Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags -jar service.jar
~~~

Tên phase và mức chi tiết thay đổi giữa non-generational và generational mode cũng như giữa các JDK. Với Generational ZGC, log có thể phân biệt hoạt động young và old generation.

### 9.1. Những thông tin cần tìm

- Chu kỳ GC bắt đầu và kết thúc lúc nào?
- Collection thuộc young hay old generation?
- Pause STW kéo dài bao lâu?
- Concurrent phase mất bao lâu?
- Heap occupancy trước/sau collection thay đổi ra sao?
- Allocation rate có tăng đột biến không?
- Collector có dấu hiệu không theo kịp allocation không?
- Có thời gian chờ safepoint đáng kể không?

Không chỉ nhìn một dòng pause. ZGC được thiết kế để phần lớn công việc chạy concurrent, nên CPU time và thời gian concurrent cycle cũng quan trọng.

### 9.2. Ví dụ log minh họa

~~~text
[info][gc] GC(12) Garbage Collection (Warmup)
[info][gc] GC(12) Pause Mark Start 0.120ms
[info][gc] GC(12) Concurrent Mark 18.400ms
[info][gc] GC(12) Pause Mark End 0.090ms
[info][gc] GC(12) Concurrent Relocate 7.800ms
~~~

Đây là ví dụ rút gọn để minh họa cách phân biệt pause với concurrent work, không phải output cố định cho mọi phiên bản ZGC. Tên phase thực tế phụ thuộc JDK và chế độ collector.

### 9.3. So sánh pause và cycle duration

- **Pause duration:** khoảng thời gian ứng dụng bị dừng ở pha STW.
- **Concurrent phase duration:** thời gian collector làm việc đồng thời với ứng dụng.
- **Cycle duration:** khoảng thời gian từ lúc bắt đầu đến khi hoàn tất chu kỳ theo cách log định nghĩa.

Một cycle dài không có nghĩa ứng dụng bị pause trong toàn bộ cycle. Ngược lại, pause ngắn không chứng minh collector có đủ throughput; nếu concurrent work không theo kịp allocation, heap pressure vẫn có thể tăng.

## 10. JFR và metrics vận hành

Java Flight Recorder giúp ghép GC phase với allocation, CPU và thread activity.

Bắt đầu recording:

~~~shell
jcmd <pid> JFR.start name=zgc-analysis settings=profile duration=120s filename=zgc-analysis.jfr
~~~

Đọc summary và metadata:

~~~shell
jfr summary zgc-analysis.jfr
jfr metadata zgc-analysis.jfr
~~~

Các event GC phổ biến có thể gồm jdk.GarbageCollection, jdk.GCPhasePause, jdk.GCPhaseConcurrent và event allocation. Danh sách event, tên phase và cấu hình mặc định phụ thuộc JDK. Hãy xem metadata trước khi viết lệnh lọc event.

Ví dụ:

~~~shell
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent zgc-analysis.jfr
~~~

Theo dõi cùng lúc:

- p50, p95, p99 và p999 latency.
- Throughput và error/timeout rate.
- Allocation rate và live set.
- Young/old collection frequency.
- Pause duration và concurrent cycle duration.
- CPU usage của application và GC.
- Heap committed/used và process RSS.
- Container CPU throttling và memory pressure.

ZGC có thể giảm pause nhưng tiêu thụ thêm CPU concurrent. Nếu chỉ đo pause mà bỏ qua throughput, CPU và tail latency, quyết định chọn collector có thể sai.

## 11. So sánh Generational ZGC với G1 và Shenandoah

| Tiêu chí | Generational ZGC | G1 | Shenandoah |
|---|---|---|---|
| Mục tiêu nổi bật | Low-latency với heap lớn, concurrent relocation | Cân bằng throughput và pause target | Low-pause concurrent compaction |
| Generational | Có young/old generations | Có young/old regions | Tùy JDK/build và chế độ hỗ trợ |
| Relocation | Concurrent, dùng colored pointers/load barriers | Chủ yếu evacuation trong các pause | Concurrent evacuation/compaction với barriers |
| Pause behavior | Thiết kế để pause rất ngắn | Pause được điều khiển bằng mục tiêu và workload | Thiết kế pause ngắn |
| CPU overhead | Cần CPU cho concurrent phases và barriers | Có GC worker và concurrent phases | Cần CPU cho concurrent phases |
| Phù hợp | Dịch vụ latency-sensitive, heap lớn, có CPU headroom | Workload phổ thông cần cân bằng | Dịch vụ low-latency cần đánh giá theo vendor/JDK |

Đây là so sánh định hướng, không phải xếp hạng hiệu năng tuyệt đối. G1 là lựa chọn mặc định của nhiều cấu hình HotSpot server; ZGC hoặc Shenandoah nên được chọn sau benchmark đại diện.

### 11.1. ZGC so với G1

G1 chia heap thành region và thường thực hiện evacuation trong các pause. Nó cố gắng đáp ứng pause-time goal bằng cách chọn lượng region cần thu gom. Generational ZGC thực hiện phần lớn marking và relocation concurrent, hướng tới pause rất ngắn.

Nếu ứng dụng cần pause thấp hơn mức G1 có thể đáp ứng, ZGC đáng được benchmark. Nếu G1 đã đáp ứng SLA với throughput tốt và cấu hình đơn giản, đổi collector có thể không mang lại lợi ích đủ lớn.

### 11.2. ZGC so với Shenandoah

Cả ZGC và Shenandoah đều hướng tới concurrent compaction và pause thấp. Chúng có kiến trúc barrier, cách quản lý heap và mức hỗ trợ khác nhau theo JDK/vendor.

Không nên chọn chỉ vì một collector có pause thấp hơn trong benchmark tổng hợp. Hãy dùng cùng JDK vendor/build, heap, CPU quota, allocation profile và workload thực tế.

## 12. Các workload hưởng lợi và không hưởng lợi

### 12.1. Workload có thể hưởng lợi

- API service có p99 latency chặt.
- Heap lớn với object graph nhiều.
- Allocation rate cao và nhiều object ngắn hạn.
- Ứng dụng cần giảm pause tail do GC.
- Có CPU headroom cho concurrent marking/relocation.

Generational mode đặc biệt đáng thử khi phần lớn object mới chết sớm và old live set tương đối ổn định.

### 12.2. Workload có thể ít hưởng lợi

- Heap nhỏ và GC pause hiện tại đã rất ngắn.
- CPU-bound service bị giới hạn quota.
- Phần lớn object sống lâu, tỷ lệ garbage thấp.
- Ứng dụng bị giới hạn bởi I/O hoặc lock contention, không phải GC.
- Native memory hoặc downstream latency mới là bottleneck.

Nếu ứng dụng giữ quá nhiều object, ZGC không giải quyết memory leak. Nếu CPU thiếu, concurrent collector có thể cạnh tranh CPU với application threads.

## 13. Các dấu hiệu cần điều tra

| Dấu hiệu | Câu hỏi tiếp theo |
|---|---|
| Pause ngắn nhưng p99 vẫn cao | Latency có đến từ CPU, I/O, lock, safepoint sync hay downstream? |
| Concurrent cycle kéo dài | GC có đủ CPU và heap headroom không? |
| Old generation tăng liên tục | Live set tăng thật, leak hay workload giữ object lâu? |
| Young collection rất thường xuyên | Allocation rate cao hay young capacity nhỏ so với churn? |
| Promotion tăng | Object sống lâu hơn, cache tăng hoặc workload thay đổi? |
| Process RSS cao dù heap used thấp | Native memory, committed heap, uncommit delay hay allocator giữ page? |
| CPU tăng sau khi đổi ZGC | Concurrent GC và barrier work có đang cạnh tranh CPU? |
| OutOfMemoryError | Heap max, native memory, allocation burst và GC progress cần được phân tích riêng |

Không nên quy mọi OOM cho heap. ZGC có thể gặp Java heap exhaustion, native memory exhaustion hoặc các giới hạn container khác nhau. Đọc loại lỗi, GC log và process metrics trước khi thay đổi Xmx.

## 14. Quy trình thử nghiệm và nâng cấp JDK

Khi chuyển từ non-generational ZGC sang Generational ZGC hoặc nâng cấp JDK:

1. **Ghi nhận baseline:** JDK vendor/version, collector, heap flags, CPU quota, memory limit và workload.
2. **Đo baseline:** throughput, p95/p99/p999, GC pause, cycle duration, allocation rate và CPU.
3. **Xác nhận chế độ hiện tại:** đọc startup log và jcmd <pid> VM.flags -all.
4. **Kiểm tra mốc JDK:** JDK 21/22 cần bật generational mode; JDK 23 mặc định generational; JDK 24+ không còn non-generational mode.
5. **Loại bỏ cờ cũ:** không giữ -XX:-ZGenerational khi nâng lên JDK 24+.
6. **Chọn heap và CPU headroom:** bảo đảm đủ dung lượng cho live set, allocation burst và concurrent work.
7. **Chạy workload đại diện:** gồm giờ cao điểm, burst và tình huống downstream chậm.
8. **Thu GC log/JFR:** ghép young/old cycle, pause, CPU, allocation và latency.
9. **Kiểm tra native memory/RSS:** tránh cấp toàn bộ container memory cho Java heap.
10. **So sánh trước/sau:** dùng cùng dữ liệu và điều kiện, kiểm tra cả throughput lẫn tail latency.
11. **Triển khai theo giai đoạn:** canary hoặc một nhóm instance trước, theo dõi OOM, timeout và downstream saturation.
12. **Lưu cấu hình:** ghi rõ JDK build, flags và lý do lựa chọn để lần nâng cấp sau có thể tái lập.

### 14.1. Không dùng cờ cũ như một cách rollback lâu dài

Trên JDK 23, non-generational mode đã deprecated. Trên JDK 24, mode đó bị loại bỏ. Nếu Generational ZGC có regression trong một ứng dụng, hãy kiểm tra bản vá/vendor, workload, heap sizing và GC configuration; không giả định có thể quay lại non-generational bằng cờ cũ trên JDK mới.

Nếu cần so sánh non-generational và generational, hãy dùng một JDK còn hỗ trợ cả hai chế độ, thường là JDK 21/22 hoặc giai đoạn chuyển tiếp JDK 23, rồi ghi rõ trạng thái thử nghiệm/deprecation.

## 15. Cấu hình mẫu theo mục đích

### 15.1. JDK 21/22: thử Generational ZGC

~~~shell
java -XX:+UseZGC -XX:+ZGenerational -Xms4g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

Đây là cấu hình thử nghiệm. Kiểm tra trạng thái experimental và flags theo vendor/build. Không dùng một cấu hình thử nghiệm mà không xác minh support policy của môi trường production.

### 15.2. JDK 23: dùng Generational ZGC mặc định

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

Không cần chỉ định ZGenerational trong cấu hình thông thường. Tránh -XX:-ZGenerational trừ khi đang thực hiện phép so sánh có kiểm soát trên JDK còn hỗ trợ non-generational.

### 15.3. JDK 24 trở lên

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

ZGC chỉ còn generational mode. Loại bỏ cờ chọn non-generational từ cấu hình cũ và xác minh startup log sau nâng cấp.

Các kích thước heap trong ví dụ chỉ minh họa cú pháp. Hãy chọn theo live set, allocation rate, memory limit và CPU quota của dịch vụ.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| ZGC không bao giờ dừng ứng dụng | ZGC vẫn có các pha STW ngắn |
| Pause thấp nghĩa là không cần CPU | Concurrent marking/relocation cần CPU headroom |
| Generational ZGC chỉ là một cờ tuning | Nó thay đổi mô hình quản lý heap thành young/old generations |
| JDK 21 đã mặc định generational | JDK 21 giới thiệu generational dưới dạng experimental; non-generational vẫn là mặc định |
| JDK 23 vẫn mặc định non-generational | JDK 23 chuyển generational thành mặc định và deprecated non-generational |
| JDK 24 vẫn có thể bật non-generational bằng -XX:-ZGenerational | JDK 24 loại bỏ non-generational mode |
| Young collection không bao giờ đụng tới old generation metadata | Collector vẫn phải xử lý thông tin tham chiếu liên thế hệ theo protocol |
| Generational ZGC luôn nhanh hơn non-generational | Lợi ích phụ thuộc object lifetime, allocation và workload |
| Pause ngắn chứng minh GC không phải bottleneck | Concurrent CPU work, allocation pressure và old-generation cycle vẫn có thể ảnh hưởng |
| RSS bằng heap used | Process memory còn gồm native memory, committed heap và các vùng khác |
| ZGC chữa được memory leak | Object còn reachable không thể bị GC thu hồi chỉ vì dùng ZGC |
| Cùng một cờ có cùng ý nghĩa ở mọi vendor/JDK | Cần kiểm tra version, build và release notes của runtime cụ thể |

## 17. Ghi nhớ

- ZGC là concurrent compacting collector hướng tới pause rất ngắn và heap lớn.
- Colored pointers và load barriers hỗ trợ marking, relocation và truy cập object khi heap thay đổi vị trí.
- Concurrent work vẫn tiêu thụ CPU; ZGC cần CPU headroom và heap headroom.
- Generational ZGC chia heap thành young và old generation để tận dụng đặc điểm object ngắn hạn.
- Young collection thường xuyên xử lý object mới; old collection xử lý object sống lâu theo chu kỳ riêng.
- Reference giữa các thế hệ cần được theo dõi bằng barrier/metadata phù hợp.
- JDK 11: ZGC experimental, non-generational.
- JDK 15: ZGC production.
- JDK 21–22: Generational ZGC experimental, bật bằng -XX:+ZGenerational.
- JDK 23: Generational ZGC mặc định; non-generational deprecated.
- JDK 24: non-generational mode bị loại bỏ; ZGC chỉ còn generational.
- Đọc GC log, JFR, heap metrics, CPU quota và RSS cùng nhau; pause time không phải chỉ số duy nhất.
- Chọn ZGC theo latency SLA, heap size, allocation profile và tài nguyên thực tế; benchmark trước khi triển khai rộng.

Khi đánh giá ZGC, hãy bắt đầu từ yêu cầu latency và đặc điểm tuổi thọ object. Generational ZGC tận dụng việc nhiều object mới chết sớm, trong khi concurrent relocation giúp giữ pause ngắn. Lịch sử JDK từ experimental mode ở JDK 21 đến mặc định ở JDK 23 và loại bỏ non-generational ở JDK 24 khiến việc kiểm tra cờ theo đúng runtime trở thành một phần bắt buộc của quy trình nâng cấp.

## Tài liệu phiên bản tham khảo

- JEP 333 — ZGC: A Scalable Low-Latency Garbage Collector: https://openjdk.org/jeps/333
- JEP 377 — ZGC: A Scalable Low-Latency Garbage Collector (Production): https://openjdk.org/jeps/377
- JEP 439 — Generational ZGC: https://openjdk.org/jeps/439
- JEP 474 — ZGC: Generational Mode by Default: https://openjdk.org/jeps/474
- JEP 490 — ZGC: Remove the Non-Generational Mode: https://openjdk.org/jeps/490

