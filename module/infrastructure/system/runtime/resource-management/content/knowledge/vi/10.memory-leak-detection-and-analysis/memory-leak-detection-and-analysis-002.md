# Thu thập class histogram và so sánh qua các thời điểm

Khi heap của JVM tăng, một class histogram giúp trả lời câu hỏi đầu tiên: **những loại object nào đang chiếm số lượng và dung lượng heap lớn nhất tại thời điểm đo?** Histogram thống kê số instance và tổng shallow size theo class. Khi thu thập nhiều snapshot theo một quy trình nhất quán, ta có thể nhận ra class nào tăng đều, class nào chỉ tăng trong lúc tải cao rồi giảm, và class nào không trở về mức nền sau khi công việc kết thúc.

Class histogram là công cụ sàng lọc nhanh trong điều tra memory leak. Nó không cho biết vì sao object còn sống, ai đang giữ tham chiếu hoặc object nào có retained size lớn. Vì vậy, cần đọc histogram theo thời gian, đối chiếu với workload và dùng heap dump khi cần tìm đường tham chiếu đến GC root.

Bài học này trình bày cách lấy histogram bằng công cụ JDK, hiểu các cột instance/bytes, so sánh snapshot, chuẩn hóa mức tăng theo số request và quyết định bước điều tra tiếp theo. Nội dung thuộc quản lý tài nguyên runtime: theo dõi heap, nhận diện object retention, phân biệt tăng allocation với leak và xử lý áp lực bộ nhớ trong JVM/container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích class histogram thống kê điều gì và giới hạn của shallow size.
- Thu thập histogram bằng jcmd hoặc jmap trên đúng JVM process.
- Phân biệt snapshot chỉ gồm object live với snapshot bao gồm cả object chưa được thu hồi.
- So sánh số instance và tổng bytes giữa nhiều thời điểm.
- Chuẩn hóa mức tăng theo thời gian, request hoàn thành hoặc đơn vị công việc.
- Nhận biết mẫu tăng tạm thời, tăng ổn định, cache tăng có chủ đích và dấu hiệu retention leak.
- Kết hợp histogram với GC metrics, JFR, heap dump, dominator tree và path to GC roots.
- Lập quy trình thu thập có kiểm soát để giảm ảnh hưởng lên production.

## 1. Class histogram là gì?

Class histogram là bảng tổng hợp object trên heap theo class. Với mỗi class, công cụ thường hiển thị:

- Số lượng instance.
- Tổng dung lượng shallow size của các instance.
- Tên class.

Ví dụ minh họa:

~~~text
 num     #instances         #bytes  class name
------------------------------------------------
   1:        120000       19200000  byte[]
   2:         85000        6800000  java.lang.String
   3:         42000        4032000  com.example.Order
   4:         30000        2400000  java.util.HashMap$Node
   5:         10000        1600000  com.example.RequestContext
------------------------------------------------
Total:       287000       44000000
~~~

Số liệu trên chỉ là ví dụ để giải thích cách đọc, không phải kết quả benchmark hay ngưỡng cảnh báo.

Class histogram giúp trả lời:

- Class nào có nhiều instance nhất?
- Class nào chiếm tổng shallow bytes lớn?
- Số instance của class nào tăng qua các snapshot?
- Mức tăng tập trung ở array, collection, domain object, proxy hay object nội bộ?
- Sau khi tải giảm hoặc request kết thúc, số object có trở lại gần mức nền không?

Histogram không trực tiếp trả lời:

- Object nào giữ các object khác sống?
- Một class chiếm retained size bao nhiêu?
- Object có còn cần thiết về mặt nghiệp vụ không?
- Allocation xảy ra ở stack trace nào?
- Một object được tạo nhiều rồi thu hồi nhanh hay được giữ lâu?

Vì vậy, histogram là công cụ quan sát phân bố object và xu hướng thay đổi, không phải bằng chứng độc lập để kết luận memory leak.

## 2. Shallow size và retained size

Cột **#bytes** trong histogram là tổng shallow size của các instance thuộc class. Shallow size là dung lượng của chính object, bao gồm header, field và phần căn chỉnh theo cách JVM biểu diễn object. Nó không cộng dung lượng của những object được tham chiếu.

Ví dụ, một RequestContext có thể chỉ chiếm vài trăm byte shallow size nhưng giữ tham chiếu đến một byte array lớn, một danh sách item và nhiều object khác. Histogram có thể xếp RequestContext ở mức dung lượng nhỏ, trong khi byte array xuất hiện ở đầu bảng.

**Retained size** là lượng bộ nhớ có thể được thu hồi nếu object đó cùng phần object graph chỉ phụ thuộc vào nó được giải phóng. Retained size thường được phân tích bằng heap dump và dominator tree, không thể suy ra trực tiếp từ cột #bytes của class histogram.

| Chỉ số | Ý nghĩa | Dùng để làm gì |
|---|---|---|
| Instance count | Số object của class | Tìm class tăng số lượng |
| Shallow bytes | Tổng dung lượng trực tiếp của object thuộc class | Tìm class/array chiếm nhiều heap trực tiếp |
| Retained size | Dung lượng object graph có thể được thu hồi nếu một dominator bị bỏ | Tìm object giữ heap lớn |
| Allocation rate | Số bytes hoặc object được tạo trong một đơn vị thời gian | Tìm nơi tạo nhiều object |
| Live set | Object còn sống sau một chu kỳ thu hồi phù hợp | Theo dõi bộ nhớ thực sự còn được giữ |

Không nên dùng số instance làm đại diện cho dung lượng. Một class có hàng triệu object nhỏ có thể có tổng bytes thấp hơn một class có ít instance nhưng mỗi object chứa array lớn. Cũng không nên dùng shallow bytes để kết luận object đó là nguyên nhân gốc: một collection nhỏ có thể giữ một object graph rất lớn.

## 3. Thu thập class histogram bằng jcmd

jcmd là công cụ JDK gửi diagnostic command đến JVM đang chạy. Để lấy histogram, trước hết xác định đúng PID của JVM và dùng cùng tài khoản/quyền phù hợp với process đích.

Liệt kê JVM process mà công cụ nhìn thấy:

~~~bash
jcmd -l
~~~

Kiểm tra cú pháp command mà đúng JDK đang chạy hỗ trợ:

~~~bash
jcmd <PID> help GC.class_histogram
~~~

Lấy histogram:

~~~bash
jcmd <PID> GC.class_histogram
~~~

Trong HotSpot, command này thường báo cáo các object live; việc xác định object live có thể yêu cầu GC và có tác động đáng kể đến ứng dụng. Cú pháp, tùy chọn và hành vi có thể khác theo phiên bản JDK. Luôn kiểm tra help của đúng runtime trước khi đưa vào quy trình vận hành.

Một số phiên bản hỗ trợ tùy chọn -all để bao gồm cả object chưa được xác định là live:

~~~bash
jcmd <PID> GC.class_histogram -all
~~~

Histogram có cả object chưa thu hồi có thể hữu ích khi xem tổng object đang hiện diện tại thời điểm lấy mẫu, nhưng nó dễ bị ảnh hưởng bởi object tạm thời đã trở nên unreachable mà GC chưa dọn. Không so sánh trực tiếp snapshot live-only với snapshot -all như thể chúng cùng một loại dữ liệu.

### Tác động khi lấy histogram

Class histogram có thể là thao tác tốn kém, nhất là khi heap lớn và số lượng object cao. Snapshot live-only có thể kích hoạt hoặc yêu cầu một chu kỳ GC tùy implementation. Tác động có thể gồm:

- Stop-the-world pause hoặc thời gian xử lý diagnostic kéo dài.
- CPU tăng trong lúc duyệt heap hoặc thực hiện GC.
- Latency tăng và request bị trễ.
- Ảnh hưởng đến throughput trong lúc thu thập.
- Diagnostic command chậm hoặc timeout khi process đang quá tải.

Không nên chạy histogram live-only liên tục ở tần suất cao trên production. Hãy chọn thời điểm, tần suất và phương thức thu thập phù hợp; bắt đầu ở môi trường staging hoặc một instance canary nếu chưa biết tác động.

## 4. Thu thập bằng jmap

jmap cũng có thể in class histogram trên một số JDK:

~~~bash
jmap -histo <PID>
~~~

Chế độ live thường được gọi như sau:

~~~bash
jmap -histo:live <PID>
~~~

-histo:live chỉ thống kê object live và có thể yêu cầu full GC trước khi lập histogram. Tùy chọn, khả năng hỗ trợ và mức tác động thay đổi theo JDK. jcmd thường là giao diện diagnostic được ưu tiên trong các môi trường HotSpot hiện đại; không nên giả định mọi bản JDK hoặc runtime vendor đều cung cấp cùng tùy chọn jmap.

Dùng cùng một công cụ, cùng tùy chọn và cùng cách xác định live/all cho mọi snapshot trong một phép so sánh. Nếu thay công cụ hoặc tùy chọn giữa chừng, hãy ghi rõ khác biệt và không coi các con số là hoàn toàn tương đương.

## 5. Lưu snapshot cùng metadata

Histogram chỉ có ý nghĩa khi biết nó được lấy ở đâu và trong điều kiện nào. Mỗi snapshot nên đi kèm metadata tối thiểu:

- Thời điểm thu thập và múi giờ.
- Host, container/pod và PID hoặc định danh instance.
- JDK vendor/version và cấu hình JVM liên quan.
- Heap used, committed, max và trạng thái GC gần thời điểm đo.
- Uptime của process.
- Request rate, số request đã hoàn tất và loại workload.
- Thời gian chạy tải, số user/worker và concurrency.
- Histogram là live-only hay -all.
- Diagnostic command mất bao lâu và có gây pause/GC hay không.

Ví dụ lưu kết quả trên Linux:

~~~bash
date -Is > histo-t0.meta
jcmd <PID> VM.version >> histo-t0.meta
jcmd <PID> GC.heap_info >> histo-t0.meta
jcmd <PID> GC.class_histogram > histo-t0.txt
~~~

Các command cần được chạy với PID của JVM đích. GC.heap_info và GC.class_histogram cũng có thể có chi phí riêng; không nên mặc định chúng hoàn toàn miễn phí.

Tên file nên thể hiện instance và mốc thời gian, tránh ghi đè snapshot cũ. Không lưu heap dump hoặc histogram có dữ liệu nhạy cảm ở vị trí công khai. Quyền truy cập và thời gian lưu phải tuân theo chính sách bảo mật của hệ thống.

## 6. Quy trình chụp nhiều snapshot

Một phép so sánh hữu ích cần ít nhất hai snapshot; ba hoặc nhiều hơn thường giúp phân biệt xu hướng tốt hơn.

Một quy trình tham khảo:

1. **Baseline:** khởi động ứng dụng, hoàn tất warm-up và đưa hệ thống về tải nền ổn định. Thu thập histogram T0.
2. **Sau workload:** chạy một workload xác định với số request hoặc số tác vụ đã biết. Thu thập T1.
3. **Sau khi tải giảm:** ngừng workload hoặc chờ các request đang chạy hoàn tất; chờ một chu kỳ GC tự nhiên phù hợp rồi thu thập T2.
4. **Lặp lại:** chạy lại cùng workload và thu thập T3 để kiểm tra mẫu có lặp lại không.
5. **Đối chiếu:** so số instance và bytes của từng class, heap usage sau GC, GC activity và số request hoàn tất.

~~~mermaid
flowchart TD
    A[Khởi động và warm-up] --> B[Snapshot T0: baseline]
    B --> C[Chạy workload có kiểm soát]
    C --> D[Snapshot T1: sau tải]
    D --> E[Ngừng tải và chờ request kết thúc]
    E --> F[Chờ GC tự nhiên phù hợp]
    F --> G[Snapshot T2: sau tải]
    G --> H[Chạy lại cùng workload]
    H --> I[Snapshot T3: kiểm tra khả năng lặp]
    I --> J[So sánh count, bytes và xu hướng]
~~~

Nếu snapshot T2 được lấy ngay sau T1 mà không có thời gian cho request hoàn tất hoặc GC phù hợp, object tạm thời có thể vẫn còn trong heap. Điều đó không tự chứng minh leak.

Cũng cần lưu ý rằng ép full GC giữa mọi snapshot làm thay đổi hành vi hệ thống và có thể ảnh hưởng latency. Nếu mục tiêu là theo dõi live set, dùng một chế độ nhất quán và ghi rõ các lần lấy mẫu có yêu cầu GC hay không. Nếu mục tiêu là quan sát object allocation/retention trong vận hành tự nhiên, hãy kết hợp GC logs, JFR và các snapshot ít xâm lấn hơn.

## 7. So sánh histogram theo class

Một class histogram thường có các cột:

- #instances: số instance.
- #bytes: tổng shallow bytes.
- class name: tên class.

Khi so sánh T0 và T1, tính:

**Delta instances = instances(T1) − instances(T0)**

**Delta bytes = bytes(T1) − bytes(T0)**

Nếu delta dương, class có nhiều instance hoặc shallow bytes hơn ở T1. Nếu delta âm, số lượng hoặc dung lượng trực tiếp đã giảm. Delta bằng 0 không có nghĩa object không được tạo; có thể số object được tạo và thu hồi cân bằng nhau.

Ví dụ minh họa:

| Class | T0 instances | T1 instances | Delta | T0 bytes | T1 bytes | Delta bytes |
|---|---:|---:|---:|---:|---:|---:|
| byte[] | 20.000 | 35.000 | +15.000 | 8 MiB | 18 MiB | +10 MiB |
| Order | 5.000 | 10.000 | +5.000 | 0,8 MiB | 1,6 MiB | +0,8 MiB |
| RequestContext | 1.000 | 9.000 | +8.000 | 0,2 MiB | 1,8 MiB | +1,6 MiB |
| HashMap$Node | 12.000 | 25.000 | +13.000 | 0,4 MiB | 0,9 MiB | +0,5 MiB |

Bảng là dữ liệu giả định. Nó cho thấy RequestContext và byte[] tăng cùng lúc, gợi ý nên kiểm tra object graph của request context. Tuy nhiên, chưa thể kết luận RequestContext là nguyên nhân giữ 10 MiB byte[]; cần heap dump để xem quan hệ tham chiếu.

### Delta âm cũng có ý nghĩa

Nếu số instance giảm sau khi tải kết thúc, điều đó có thể cho thấy object tạm thời đã được thu hồi. Nếu class tăng ở T1 nhưng giảm gần mức T0 ở T2, đó là mẫu tăng tạm thời thường gặp trong workload tạo nhiều object.

Nếu class tiếp tục tăng ở T2, T3 sau khi workload tương tự lặp lại, cần điều tra xem có tham chiếu dài hạn, cache không giới hạn hoặc backlog chưa được giải phóng hay không.

## 8. Chuẩn hóa mức tăng theo workload

Hai snapshot chỉ có thể so sánh trực tiếp khi điều kiện đủ tương đồng. Nếu T1 được chụp sau 10.000 request và T2 sau 100.000 request, delta tuyệt đối không nói lên hiệu quả giữ object.

Có thể chuẩn hóa:

**Bytes tăng trên mỗi 1.000 request = (bytes sau − bytes trước) / số request hoàn tất × 1.000**

Tương tự, chuẩn hóa instance count:

**Instance tăng trên mỗi 1.000 request = (instances sau − instances trước) / số request hoàn tất × 1.000**

Ví dụ, một class tăng 4 MiB sau 20.000 request:

**4 MiB / 20.000 × 1.000 = 0,2 MiB trên mỗi 1.000 request**

Nếu lần chạy tiếp theo tăng 8 MiB sau 40.000 request, tỷ lệ vẫn là 0,2 MiB/1.000 request. Điều này cho thấy mức tăng tỷ lệ với số request; cần tìm xem đó là cache có chủ đích, dữ liệu tồn tại theo user/session hay leak theo request.

Nếu mức tăng sau mỗi đợt workload không giảm khi hệ thống idle và baseline tiếp tục dịch lên, rủi ro retention cao hơn.

Đối với workload nền, có thể chuẩn hóa theo thời gian:

**Tốc độ tăng bytes = delta bytes / khoảng thời gian**

Tuy nhiên, request count thường hữu ích hơn nếu workload thay đổi theo lưu lượng. Chọn đơn vị chuẩn hóa phản ánh lượng công việc thực tế.

## 9. Phân biệt tăng tạm thời, cache và memory leak

Không phải mọi class tăng đều là leak. Hãy xem xu hướng qua nhiều thời điểm và hành vi sau khi tải giảm.

| Mẫu quan sát | Diễn giải có thể có | Bước kiểm tra |
|---|---|---|
| T0 thấp, T1 tăng, T2 trở lại gần T0 | Object tạm thời được tạo trong workload rồi thu hồi | Kiểm tra allocation rate và GC |
| T0 thấp, T1 tăng, T2 vẫn cao nhưng ổn định | Cache, pool hoặc live set đã đạt mức mới | Kiểm tra giới hạn và eviction policy |
| T0 < T1 < T2 < T3 dù workload tương đương | Có thể có object bị giữ tăng dần | Tìm path to GC roots và retained size |
| Instance tăng nhưng bytes tăng ít | Nhiều object nhỏ hoặc node/entry | Kiểm tra collection và object count |
| Bytes tăng mạnh nhưng instance tăng ít | Object lớn hoặc array lớn | Tìm array holder và retained graph |
| Heap histogram ổn định nhưng process RSS tăng | Native/direct/mapped memory hoặc allocator | Dùng BufferPoolMXBean, NMT và OS metrics |
| Một class proxy/generated tăng sau redeploy | Classloader hoặc registry có thể bị giữ | Kiểm tra classloader stats và heap dump |

Một cache có thể tăng hợp lệ đến maximum size rồi ổn định. Một pool có thể giữ buffer rảnh để tái sử dụng, khiến live set không giảm về mức ban đầu. Điều quan trọng là object retention có phù hợp với thiết kế và có giới hạn hay không.

### Câu hỏi kiểm tra trước khi kết luận leak

- Workload đã kết thúc hoàn toàn chưa?
- Request, task nền và callback đã hoàn tất chưa?
- Snapshot được lấy sau cùng một chế độ GC hay không?
- Cache/pool có được thiết kế để giữ object lại không?
- Có eviction, TTL hoặc maximum size không?
- Số request và thời gian chạy giữa các snapshot có tương đương không?
- Có deployment, warm-up hoặc thay đổi cấu hình giữa các snapshot không?
- Class tăng có thực sự giữ nhiều heap hay chỉ có shallow size nhỏ?

## 10. Đọc các class thường xuất hiện ở đầu histogram

### Array: byte[], char[], object array

Array thường chiếm nhiều bytes vì chứa payload trực tiếp. byte[] có thể là nội dung response, buffer, dữ liệu nén, file, serialization hoặc network payload. Object array có thể là backing array của collection.

Nếu byte[] tăng, hãy tìm object giữ array bằng heap dump. Histogram không chỉ ra array thuộc request nào, cache nào hoặc pool nào.

### String và các cấu trúc dữ liệu

Nhiều String, map node, list node hoặc entry có thể cho thấy cache, registry, collection hoặc dữ liệu nghiệp vụ tăng. String có thể chia sẻ backing storage theo implementation JDK; không suy ra chính xác bộ nhớ chỉ bằng cách nhân count với một kích thước cố định.

### Domain object và request context

Các class như Order, Session, RequestContext, UserProfile có thể tăng khi tải tăng. Nếu chúng vẫn còn sau khi request kết thúc, cần kiểm tra static field, listener, callback, ThreadLocal, queue và cache.

### Class nội bộ của framework

Proxy, lambda, reflection metadata và object nội bộ có thể tăng do warm-up, dynamic class generation hoặc classloader churn. Cần phân biệt mức tăng hữu hạn lúc khởi động với mức tăng liên tục sau mỗi redeploy.

### Class có tên giống nhau từ nhiều classloader

Histogram có thể trình bày theo tên class và không luôn đủ để phân biệt các định nghĩa cùng tên từ các classloader khác nhau. Khi nghi ngờ classloader leak, dùng heap dump, classloader statistics và path to GC roots để xác định loader nào còn sống.

## 11. Công cụ bổ trợ khi histogram cho thấy class tăng

Histogram cho biết class nào tăng; các công cụ khác giúp xác định vì sao.

### Heap dump và dominator tree

Chụp heap dump khi xu hướng đã được tái hiện:

~~~bash
jcmd <PID> GC.heap_dump /path/to/heap-after-load.hprof
~~~

Heap dump có thể tạo pause, tốn I/O và cần dung lượng đĩa lớn. Thực hiện theo quy trình vận hành, kiểm tra disk space và bảo vệ file vì heap dump có thể chứa dữ liệu nhạy cảm.

Trong Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

1. Mở histogram để tìm class tăng.
2. Xem số instance và retained heap.
3. Dùng dominator tree để tìm object giữ phần lớn graph.
4. Chọn một instance đại diện và xem Path to GC Roots.
5. Xác định static field, thread, ThreadLocal, listener, executor, cache hoặc queue đang giữ object.
6. Đối chiếu với owner và vòng đời nghiệp vụ.

### JFR và allocation profiling

JFR giúp xác định object được tạo ở đâu, thread nào tạo và allocation rate biến động ra sao. Nếu histogram tăng nhưng không rõ nguồn tạo, dùng allocation profiling để tìm stack trace nóng.

Cần phân biệt:

- Histogram: số object hiện diện tại snapshot.
- Allocation profile: object được tạo trong một khoảng thời gian.
- Heap dump: object còn reachable và đường tham chiếu.
- GC logs/metrics: thời điểm và mức độ thu hồi.

Kết hợp các nguồn giúp phân biệt allocation churn với retention leak.

### Class histogram lặp lại qua thời gian

Có thể tự động hóa việc lưu histogram theo lịch thưa hoặc theo sự kiện điều tra. Tuy nhiên, lệnh live-only có thể gây GC và pause; không nên chạy mỗi vài giây chỉ để tạo biểu đồ. Với giám sát thường xuyên, ưu tiên metrics ít xâm lấn như heap usage, GC, allocation rate và số lượng đối tượng từ instrumentation phù hợp; chỉ lấy histogram khi có dấu hiệu cần điều tra.

## 12. So sánh bằng công cụ hoặc bảng tính

Một file histogram có thể được phân tích bằng script hoặc bảng tính. Dù công cụ nào, cần chuẩn hóa class name và ghép hai snapshot theo class.

Các bước:

1. Đọc cột class name, instances và bytes của T0.
2. Đọc cùng ba cột của T1.
3. Ghép theo class name; class chỉ xuất hiện ở một snapshot có giá trị snapshot còn lại bằng 0.
4. Tính delta instances và delta bytes.
5. Sắp xếp theo delta bytes giảm dần để tìm class đóng góp nhiều vào mức tăng shallow bytes.
6. Sắp xếp riêng theo delta instances để tìm class tăng số lượng nhanh.
7. Tính tỷ lệ tăng và mức tăng trên mỗi 1.000 request nếu workload khác nhau.
8. Lặp lại với T2/T3 để xác định xu hướng có tiếp diễn không.

Ví dụ pseudo-code:

~~~text
for each class_name in union(T0.classes, T1.classes):
    old_count = T0[class_name].instances or 0
    new_count = T1[class_name].instances or 0
    old_bytes = T0[class_name].bytes or 0
    new_bytes = T1[class_name].bytes or 0

    delta_count = new_count - old_count
    delta_bytes = new_bytes - old_bytes

    report(class_name, delta_count, delta_bytes)
~~~

Nếu class name xuất hiện nhiều lần do định dạng hoặc classloader, không gộp tùy tiện khi mục tiêu là điều tra classloader. Giữ metadata và chuyển sang heap dump khi cần phân biệt class definition.

Không nên chỉ xem top 10 class theo tổng bytes. Một class có delta bytes nhỏ hơn nhưng tăng đều ở mỗi chu kỳ có thể là tín hiệu sớm. Hãy xem cả top absolute size, top delta bytes, top delta count và xu hướng nhiều snapshot.

## 13. Ví dụ điều tra qua ba snapshot

Giả sử một service xử lý upload và tạo RequestContext cho mỗi request. Thu thập histogram sau warm-up, sau 50.000 request và sau khi tải giảm:

| Class | T0 count | T1 count | T2 count | Nhận xét |
|---|---:|---:|---:|---|
| RequestContext | 500 | 50.500 | 50.400 | Gần như không giảm sau tải |
| byte[] | 8.000 | 58.000 | 57.800 | Array vẫn còn nhiều |
| Order | 2.000 | 4.000 | 2.100 | Gần mức nền sau khi tải giảm |
| HashMap$Node | 5.000 | 40.000 | 39.900 | Có thể liên quan registry/cache |

Mẫu này đáng điều tra vì RequestContext, byte[] và HashMap node không giảm đáng kể ở T2, trong khi Order giảm gần mức nền. Tuy nhiên, vẫn chưa đủ bằng chứng để kết luận leak: service có thể giữ request context trong một cache hoặc queue hợp lệ.

Bước tiếp theo:

1. Lấy heap dump ở T2.
2. Chọn RequestContext và xem dominator/path to GC roots.
3. Nếu đường tham chiếu đi từ static map hoặc listener registry, xác định ai thêm entry và ai phải xóa.
4. Kiểm tra số entry và giới hạn của map.
5. Sau khi sửa, chạy lại cùng workload và chụp T0/T1/T2.
6. Xác nhận RequestContext và byte[] giảm về mức nền hoặc đạt plateau có giới hạn.

Ví dụ này cũng cho thấy class histogram giúp khoanh vùng class đáng chú ý, còn heap dump mới xác định quan hệ giữ tham chiếu.

## 14. Các yếu tố làm phép so sánh sai lệch

**Khác JDK hoặc cấu hình JVM.** Object header, compressed oops, alignment và implementation có thể làm shallow size khác nhau. Không so sánh bytes giữa hai runtime khác cấu hình như thể chúng tương đương tuyệt đối.

**Khác chế độ live/all.** Snapshot live-only và all-object có tập object khác nhau. Ghi rõ tùy chọn và dùng nhất quán.

**Khác giai đoạn workload.** Warm-up, cache population, traffic burst, background compaction và batch job làm số object khác nhau.

**Khác thời điểm GC.** Snapshot trước GC có thể chứa nhiều object unreachable chưa được thu hồi; snapshot sau GC thể hiện live set khác.

**Khác số request hoặc throughput.** Delta tuyệt đối không thể so sánh nếu lượng công việc khác nhau mà không chuẩn hóa.

**Khác instance hoặc replica.** Một pod có traffic, cache hoặc cấu hình khác có thể có histogram khác. Không so sánh PID của instance cũ với instance mới mà không ghi rõ deployment.

**Object size không phải retained size.** Class có shallow bytes thấp có thể giữ graph lớn; class có bytes cao có thể chỉ là payload hợp lệ.

**Classloader không được phân biệt rõ.** Cùng tên class có thể được nạp bởi các loader khác nhau; histogram không phải lúc nào cũng cung cấp đủ ngữ cảnh để kết luận.

## 15. Quy trình vận hành an toàn

Trước khi lấy histogram trên production:

- Xác định PID và đúng instance.
- Kiểm tra phiên bản JDK và command options.
- Xem heap size, tải hiện tại, latency và tình trạng GC.
- Chọn thời điểm ít tải hoặc instance canary.
- Kiểm tra quyền, dung lượng đĩa và vị trí lưu kết quả.
- Thông báo cho người vận hành nếu lệnh có khả năng gây pause đáng kể.
- Ghi timestamp và metadata cho mọi snapshot.
- Không lặp lệnh live-only với tần suất cao.
- Dừng thu thập nếu latency, CPU hoặc GC bị ảnh hưởng vượt ngưỡng vận hành.
- Bảo vệ histogram/heap dump theo chính sách dữ liệu nội bộ.

Nếu cần điều tra một leak đang gây sự cố, ưu tiên thu thập đủ bằng chứng để chẩn đoán mà không làm tình trạng tệ hơn. Heap dump lớn có thể làm đầy disk; histogram có thể gây pause; JFR có thể có overhead tùy cấu hình. Chọn công cụ theo mức độ ảnh hưởng và thông tin cần thu được.

## 16. Checklist thu thập và so sánh histogram

- [ ] Đã xác định đúng PID, container và JVM instance.
- [ ] Đã ghi JDK vendor/version và cấu hình liên quan.
- [ ] Đã kiểm tra help của GC.class_histogram trên đúng runtime.
- [ ] Đã ghi rõ histogram là live-only hay -all.
- [ ] Đã ghi timestamp, heap metrics, GC state và workload metadata.
- [ ] Snapshot baseline được lấy sau warm-up phù hợp.
- [ ] Các snapshot sau dùng cùng cách thu thập và điều kiện tương đương.
- [ ] Đã so sánh cả instance count và shallow bytes.
- [ ] Đã tính delta và chuẩn hóa theo số request hoặc thời gian.
- [ ] Đã kiểm tra xu hướng sau khi tải giảm và qua nhiều lần lặp.
- [ ] Không kết luận leak chỉ từ một snapshot hoặc một class tăng.
- [ ] Đã phân biệt shallow size với retained size.
- [ ] Đã dùng heap dump/dominator/path to GC roots khi cần tìm owner.
- [ ] Đã kết hợp JFR/allocation profiling để tìm nguồn tạo object.
- [ ] Đã đánh giá tác động pause, CPU, I/O và dung lượng lưu trữ.
- [ ] Histogram và heap dump được lưu với quyền truy cập phù hợp.

## Kết luận

Class histogram là cách nhanh để nhìn phân bố object theo class tại một thời điểm. Hai cột quan trọng là instance count và tổng shallow bytes. So sánh nhiều snapshot theo cùng chế độ thu thập, cùng workload và có metadata giúp nhận diện class tăng tạm thời, class đạt mức cache ổn định hoặc class tiếp tục tăng sau khi tải kết thúc.

Histogram không cho biết đường tham chiếu giữ object và không cung cấp retained size. Khi xu hướng cho thấy một class có thể bị giữ lại, hãy dùng heap dump, dominator tree và path to GC roots để tìm owner; kết hợp JFR để xác định nơi object được tạo. Thu thập có kiểm soát và chuẩn hóa theo request giúp điều tra memory leak có bằng chứng, giảm kết luận sai và hạn chế tác động lên production.

