# Nhận diện áp lực promotion và đối tượng có kích thước lớn

## Mục tiêu

Một ứng dụng Java có thể tạo object rất nhanh, nhưng không phải object nào cũng sống lâu. Object tạm thời thường được thu hồi ở vùng trẻ; object tồn tại qua nhiều chu kỳ thu gom có thể được chuyển sang vùng già. Khi tỷ lệ object sống lâu tăng, survivor space không đủ chỗ hoặc ứng dụng tạo nhiều object rất lớn, garbage collector (GC) phải làm việc nhiều hơn. Hệ quả có thể là pause dài, allocation chậm, old generation tăng nhanh hoặc Full GC.

Trong module quản lý tài nguyên runtime, kiểm soát heap cần gắn với tốc độ cấp phát, thời gian sống của object và giới hạn bộ nhớ. Bài học này tập trung vào hai hiện tượng thường gặp: **promotion pressure** (áp lực chuyển object từ vùng trẻ sang vùng già) và **large object allocation** (cấp phát object hoặc array có kích thước lớn).

Sau bài học, người học có thể:

- Mô tả vòng đời object trong generational garbage collection.
- Nhận diện dấu hiệu object bị promotion sớm hoặc promotion với tốc độ cao.
- Phân biệt allocation rate cao, survival rate cao, promotion pressure và old-generation leak.
- Giải thích tác động của object lớn, đặc biệt là humongous object trong G1 GC.
- Thu thập GC logs, jstat, JFR và heap metrics để kiểm tra giả thuyết.
- Chọn cách giảm allocation, điều chỉnh cấu trúc dữ liệu hoặc chia nhỏ dữ liệu mà vẫn giữ đúng yêu cầu nghiệp vụ.

## 1. Vòng đời object trong generational GC

Nhiều garbage collector của HotSpot JVM sử dụng cách quản lý bộ nhớ theo thế hệ (generational collection). Cách tiếp cận này dựa trên quan sát rằng phần lớn object được tạo ra chỉ tồn tại trong thời gian ngắn.

Một mô hình khái quát gồm:

- **Young generation**: nơi object mới được cấp phát, thường gồm Eden và một hoặc nhiều survivor spaces tùy collector.
- **Survivor space**: nơi giữ các object còn sống sau một lần young collection để tiếp tục được theo dõi.
- **Old generation**: nơi chứa object đã sống qua đủ số chu kỳ hoặc được chuyển sang vùng già theo chính sách của collector.

Sơ đồ khái quát:

~~~text
Allocation
    |
    v
  Eden
    |
    | Young GC: object còn sống
    v
 Survivor spaces
    |
    | sống qua nhiều lần GC hoặc survivor không đủ chỗ
    v
 Old generation
    |
    | object không còn reachable
    v
 Reclaim bởi collector phù hợp
~~~

Đây là mô hình để giải thích khái niệm, không phải bố cục vật lý giống hệt ở mọi collector. G1 chia heap thành các region và phân loại region theo mục đích; các collector khác có thể dùng cách tổ chức vùng nhớ khác. Một số collector như ZGC có cơ chế quản lý heap và relocation khác đáng kể so với sơ đồ Eden/Survivor/Old truyền thống.

### Vì sao object được promotion?

Object có thể được chuyển sang old generation khi:

1. Nó còn reachable qua nhiều chu kỳ young GC và đạt ngưỡng tuổi do collector áp dụng.
2. Survivor space không đủ chỗ cho tất cả object sống sót; collector có thể hạ ngưỡng tuổi và promotion object sớm hơn.
3. Một số object hoặc vùng cấp phát có kích thước lớn được xử lý theo đường riêng của collector.

Ngưỡng tuổi thường liên quan tới cấu hình tenuring, chẳng hạn MaxTenuringThreshold, nhưng không nên coi giá trị cấu hình là tuổi thực tế mà mọi object đều phải đạt. Collector có thể tự điều chỉnh ngưỡng dựa trên survivor occupancy và hành vi sống sót của object.

### Young GC không có nghĩa mọi object đều chết

Young GC xác định object nào còn reachable trong vùng trẻ. Object còn sống được giữ trong survivor hoặc được promotion. Nếu ứng dụng tạo rất nhiều object tạm thời nhưng phần lớn chết trước lần young GC tiếp theo, young collection có thể hiệu quả. Nếu nhiều object vẫn sống, collector phải sao chép hoặc di chuyển chúng, cập nhật metadata và có thể chuyển chúng sang old generation.

Vì vậy, hai ứng dụng có cùng allocation rate vẫn có thể tạo áp lực GC khác nhau nếu survival rate và kích thước object khác nhau.

## 2. Promotion pressure là gì?

**Promotion** là quá trình chuyển object sống từ vùng trẻ sang vùng già. **Promotion pressure** mô tả mức độ object sống sót được chuyển sang old generation và tác động của quá trình đó lên dung lượng, tốc độ tăng trưởng và hoạt động GC.

Promotion pressure có thể tăng khi:

- Nhiều object sống qua nhiều young GC.
- Object được giữ trong cache, session, queue hoặc collection lâu hơn dự kiến.
- Survivor spaces không đủ dung lượng cho tập object sống sót.
- Tenuring threshold bị hạ, khiến object được promotion sớm.
- Ứng dụng tạo nhiều object trung gian nhưng một số object bị giữ lại bởi callback, future, thread local hoặc cache.
- Old generation không thu hồi được object với tốc độ tương ứng do chúng vẫn reachable.

Promotion không phải lúc nào cũng là vấn đề. Object cấu hình, cache có giới hạn hoặc dữ liệu nghiệp vụ tồn tại lâu dài được promotion là hành vi bình thường. Vấn đề xuất hiện khi tốc độ promotion vượt khả năng thu hồi của old generation hoặc làm tăng chi phí collection và pause.

### Allocation rate và promotion rate khác nhau

**Allocation rate** là tốc độ cấp phát object mới, thường đo bằng byte/giây. **Promotion rate** là tốc độ object được chuyển sang old generation, cũng có thể biểu diễn bằng byte/giây. Hai chỉ số liên quan nhưng không đồng nhất.

~~~text
Allocation rate:
  Tổng byte object mới được cấp phát / thời gian

Promotion rate:
  Tổng byte object được chuyển sang old generation / thời gian
~~~

Ví dụ:

| Workload | Allocation rate | Survival/promotion | Hệ quả có thể có |
| --- | --- | --- | --- |
| Tạo nhiều object tạm và chúng chết nhanh | Cao | Thấp | Young GC thường xuyên nhưng old gen có thể ổn định |
| Tạo ít object nhưng giữ lâu | Thấp hoặc vừa | Tỷ lệ sống cao | Old gen tăng từ từ |
| Tạo nhiều object và giữ lâu | Cao | Cao | Promotion pressure mạnh, old gen tăng nhanh |
| Tạo object lớn theo từng request | Có thể dao động mạnh | Phụ thuộc lifetime và collector | Allocation pause, humongous region hoặc áp lực heap |

Đừng kết luận promotion pressure chỉ từ số lần young GC. Cần xem lượng object sống sót, tuổi object, old-generation occupancy và tốc độ thu hồi.

## 3. Tenuring, survivor space và promotion sớm

Sau young GC, object còn sống có thể được đưa vào survivor space. Collector theo dõi tuổi của object hoặc thông tin tương đương để quyết định khi nào promotion.

### Tenuring threshold

Tenuring threshold là ngưỡng tuổi được dùng trong quyết định promotion. Trên HotSpot, có các tùy chọn như:

~~~text
-XX:MaxTenuringThreshold=<n>
~~~

Giá trị này đặt giới hạn tối đa cho ngưỡng tuổi trong các collector hỗ trợ chính sách tương ứng. Ngưỡng thực tế có thể thấp hơn do collector điều chỉnh để survivor space không vượt mức mong muốn.

Không nên tăng MaxTenuringThreshold chỉ để trì hoãn promotion. Nếu survivor space không đủ lớn, object vẫn có thể bị promotion sớm; nếu object thực sự sống lâu, giữ chúng trong vùng trẻ lâu hơn có thể làm tăng chi phí copy và young collection.

### Survivor space overflow

Nếu lượng object sống sót sau young GC lớn hơn dung lượng survivor space có thể sử dụng, collector cần một cách xử lý khác. Một phần object có thể được promotion sớm. Điều này làm old generation tăng dù tuổi object chưa đạt ngưỡng cấu hình.

Dấu hiệu cần chú ý:

- Tenuring threshold thực tế giảm so với mức tối đa.
- Age table cho thấy nhiều byte sống sót ở các tuổi thấp.
- Old generation tăng sau các young collection.
- Promotion rate tăng trong lúc workload giữ nhiều object tạm thời.

Không phải mọi collector đều công bố cùng một thông tin survivor hoặc age table. Hãy đọc log theo collector và JDK thực tế.

### Object sống lâu do tham chiếu ngoài ý muốn

Một object request đáng lẽ chỉ sống trong vài mili giây nhưng có thể bị giữ lâu bởi:

- Cache không có giới hạn hoặc eviction không hiệu quả.
- Static collection giữ dữ liệu theo key duy nhất.
- ThreadLocal không được remove trên thread pool dùng lại.
- Listener hoặc callback không được unregister.
- Future/task bị giữ trong queue dù đã hết hạn.
- Session hoặc subscription không được đóng.
- Một object lớn được giữ bởi log context hoặc diagnostic buffer.

Trong những trường hợp này, điều chỉnh GC không giải quyết nguyên nhân. Cần tìm đường tham chiếu giữ object và sửa lifecycle, giới hạn hoặc chính sách xóa dữ liệu.

## 4. Dấu hiệu nhận diện promotion pressure

Không có một metric đơn lẻ đủ để xác định promotion pressure. Hãy kết hợp GC logs, heap occupancy, allocation rate, tuổi object và hành vi ứng dụng.

| Dấu hiệu | Ý nghĩa có thể có | Cần xác minh |
| --- | --- | --- |
| Old generation tăng sau nhiều young GC | Nhiều object sống sót được promotion | Age table, survivor occupancy và promotion rate |
| Tenuring threshold thực tế thấp | Survivor space có thể chịu áp lực | Dung lượng survivor và phân bố tuổi object |
| Young GC thường xuyên, mỗi lần copy nhiều object | Survival rate cao hoặc tập object trẻ lớn | Allocation rate và lifetime của object |
| Old gen tăng liên tục sau khi tải kết thúc | Object có thể còn bị giữ hoặc chưa có chu kỳ thu hồi phù hợp | Heap dump, GC cycle và retained set |
| Mixed/old collection thường xuyên hoặc pause tăng | Old regions cần thu hồi nhiều hoặc heap gần giới hạn | Live data, marking, reclaimable regions và GC logs |
| Promotion failure hoặc allocation failure | Collector không đáp ứng được nhu cầu cấp phát/chuyển vùng | Heap headroom, fragmentation, object size và loại collector |

Với G1, young collections và mixed collections có cách quản lý region riêng. Một mixed collection có thể thu hồi các old regions được chọn sau marking; nó không đơn giản là một lần quét toàn bộ old generation. Với collector khác, thuật ngữ và chu kỳ thu gom có thể khác.

### Phân biệt promotion pressure và memory leak

Promotion pressure là áp lực phát sinh khi nhiều object sống sót được chuyển sang vùng già. Memory leak là tình trạng object không còn cần thiết nhưng vẫn reachable và tiếp tục bị giữ.

Một workload có thể có promotion pressure mà không có leak: object được giữ lâu theo nghiệp vụ và cuối cùng được giải phóng. Ngược lại, leak có thể phát triển chậm và không tạo pause ngay lập tức.

Hãy kiểm tra:

1. Old gen có ổn định sau khi workload kết thúc không?
2. Cache, queue hoặc session có nằm trong giới hạn thiết kế không?
3. Retained set của các object lớn có tăng qua nhiều snapshot không?
4. Có một nhóm object không còn cần thiết nhưng vẫn reachable từ root không?
5. Sau khi dữ liệu hết hạn, object có được loại khỏi collection hoặc reference owner không?

## 5. Đối tượng có kích thước lớn

Object lớn làm thay đổi đặc tính cấp phát và thu hồi. Một byte array vài chục MB có thể được tạo chỉ trong một thao tác, nhưng nó làm heap occupancy tăng đột ngột và có thể gây pause hoặc allocation failure nếu không còn vùng phù hợp.

Những nguồn thường tạo object lớn:

- Đọc toàn bộ file hoặc HTTP response vào byte array.
- Parse payload lớn thành một object graph đầy đủ.
- Serialize toàn bộ kết quả vào một buffer trước khi gửi.
- Nén hoặc giải nén toàn bộ nội dung trong bộ nhớ.
- Tạo ảnh, tài liệu, báo cáo hoặc bản sao dữ liệu lớn.
- Collection có capacity rất lớn hoặc giữ nhiều object con.
- Buffer direct hoặc native allocation ngoài heap.

### Shallow size và kích thước dữ liệu

Với primitive array như byte[], dữ liệu nằm trực tiếp trong vùng phần tử của array, nên shallow size của array gần với kích thước dữ liệu cộng header và padding. Với Object[], vùng phần tử chứa tham chiếu; các object được tham chiếu nằm riêng và phải được tính thêm nếu muốn biết tổng graph.

Ví dụ, một byte[] có kích thước payload 40 MB có thể chiếm xấp xỉ 40 MB heap cộng phần overhead của array. Một Object[] có 1 triệu phần tử chỉ chứa 1 triệu tham chiếu; các object mà nó tham chiếu có thể làm tổng graph lớn hơn nhiều.

Không suy ra kích thước thực tế chỉ từ số byte nghiệp vụ. Hãy tính cả bản sao, buffer trung gian, encoding và object wrapper.

## 6. Humongous objects trong G1 GC

G1 chia heap thành các region. Trong G1, object có kích thước lớn hơn hoặc bằng một nửa kích thước region được xem là **humongous object**. Object như vậy được cấp phát trong các humongous regions liên tiếp thay vì theo đường cấp phát Eden thông thường.

Ví dụ khái quát:

~~~text
G1 heap gồm các region:

+------+ +------+ +------+ +------+ +------+
| Eden | | Eden | | Old  | |Free  | |Free  |
+------+ +------+ +------+ +------+ +------+

Một object lớn cần nhiều region liền kề:

+-----------+-----------+-----------+
| Humongous | Humongous | Humongous |
+-----------+-----------+-----------+
~~~

Kích thước region do JVM chọn hoặc cấu hình; không giả định một giá trị cố định. Ngưỡng humongous được tính theo một nửa region size của G1 đang chạy.

### Vì sao humongous allocation cần chú ý?

- Object có thể chiếm nhiều region liền kề và làm giảm số vùng trống có thể dùng cho cấp phát khác.
- Allocation có thể kích hoạt collection sớm nếu không tìm được vùng phù hợp.
- Các region liền kề cần thiết có thể khó tìm khi heap bị phân mảnh.
- Object lớn tồn tại lâu có thể giữ nhiều region trong old generation.
- Object lớn chết nhanh vẫn có thể làm tăng allocation pressure và tạo nhiều công việc thu hồi.

Trong G1, humongous objects được quản lý theo đường riêng và thường được xem là thuộc old generation. Việc thu hồi phụ thuộc chu kỳ GC và khả năng nhận diện object không còn sống. Chi tiết có thể thay đổi theo phiên bản JDK.

### Humongous không đồng nghĩa với leak

Một file tạm 80 MB được xử lý rồi giải phóng có thể tạo humongous allocation nhưng không phải leak. Ngược lại, một cache giữ nhiều byte array 5 MB có thể gây retained heap lớn dù từng array không vượt ngưỡng humongous của G1.

Do đó, cần xem cả kích thước từng object và tổng số object lớn:

- Histogram giúp tìm lớp array và số instance.
- Heap dump giúp xem object cụ thể và đường tham chiếu.
- GC logs giúp nhận diện humongous allocation/reclaim nếu collector ghi event tương ứng.
- JFR có thể cung cấp allocation samples và sự kiện GC.

## 7. Phân biệt object lớn với allocation lớn

Một object lớn có thể được cấp phát một lần. Một lượng lớn object nhỏ có thể tạo tổng allocation rate rất cao. Hai trường hợp tạo áp lực khác nhau.

| Kiểu workload | Ví dụ | Dấu hiệu |
| --- | --- | --- |
| Một object rất lớn | byte[] chứa toàn bộ file | Allocation spike, humongous allocation với G1 nếu vượt ngưỡng |
| Nhiều object nhỏ | DTO, String, map entry cho từng record | Allocation rate cao, young GC thường xuyên |
| Nhiều object sống lâu | Cache entry hoặc session | Promotion và old gen tăng |
| Nhiều bản sao của cùng payload | String, byte[], compressed buffer, ciphertext | Peak heap cao do dữ liệu tồn tại ở nhiều dạng cùng lúc |
| Buffer lớn được tái sử dụng | DirectByteBuffer hoặc pooled buffer | Heap có thể ổn định nhưng native/off-heap usage cao |

Một request xử lý file 50 MB có thể đồng thời giữ:

~~~text
Input byte[]
  -> decoded String
  -> parsed object graph
  -> serialized byte[]
  -> compressed byte[]
  -> encrypted byte[]
~~~

Nếu mỗi bước tạo bản sao mới và bước trước chưa được giải phóng, peak memory có thể lớn hơn nhiều lần kích thước file ban đầu. Đây là lý do nên đo allocation và lifetime của buffer trung gian, không chỉ đo kích thước payload.

## 8. Thu thập GC logs để quan sát promotion

Với JDK 9 trở lên, unified logging cung cấp tùy chọn ghi GC logs. Ví dụ:

~~~bash
java -Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Tùy chọn này ghi nhiều thông tin GC và chi tiết tuổi object. File log có thể tăng nhanh; cần cấu hình rotation hoặc giới hạn lưu trữ phù hợp môi trường.

Các thông tin nên tìm:

- Young GC và thời gian pause.
- Dung lượng heap trước/sau collection.
- Eden và survivor occupancy.
- Age table hoặc tenuring threshold nếu collector cung cấp.
- Promotion hoặc old-generation growth.
- Mixed GC, Full GC và lý do khởi phát.
- Humongous allocation/reclaim nếu G1 ghi nhận.

Một dòng age table có thể cho biết số byte object sống sót ở từng tuổi và ngưỡng tenuring hiện tại. Cách trình bày cụ thể phụ thuộc collector và phiên bản JDK. Đọc nhiều chu kỳ liên tiếp để nhận diện xu hướng thay vì kết luận từ một dòng log.

### JDK 8

JDK 8 thường dùng các cờ GC logging cũ, ví dụ:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintTenuringDistribution -Xloggc:gc.log -jar app.jar
~~~

Tên và khả năng hỗ trợ cờ có thể phụ thuộc bản phân phối. Không áp dụng đồng thời cú pháp unified logging của JDK mới cho JDK 8. Hãy xác minh bằng tài liệu của bản JVM đang triển khai.

### Cách đọc xu hướng

Ví dụ giả định:

| Chu kỳ | Eden trước GC | Survivor sau GC | Old gen sau GC |
| --- | ---: | ---: | ---: |
| 1 | 300 MB | 40 MB | 500 MB |
| 2 | 300 MB | 55 MB | 560 MB |
| 3 | 300 MB | 60 MB | 630 MB |
| 4 | 300 MB | 62 MB | 700 MB |

Nếu old gen tăng sau mỗi chu kỳ trong khi tải và điều kiện tương đương, cần tìm object sống sót và promotion. Bảng trên chỉ là ví dụ minh họa; số liệu thực tế cần lấy từ log và metric của collector đang chạy.

Nếu old gen tăng rồi ổn định, có thể là cache warming hoặc object có lifetime dài theo thiết kế. Nếu old gen tiếp tục tăng sau khi tải giảm và không trở về mức nền, cần kiểm tra retained object và leak.

## 9. Dùng jstat, jcmd và JFR

### jstat

Lệnh jstat có thể quan sát thống kê GC theo chu kỳ:

~~~bash
jstat -gcutil <pid> 1000
~~~

Lệnh lấy mẫu mỗi 1.000 ms. Các cột thường gặp gồm mức sử dụng Eden, survivor, old generation, số lần young/full GC và thời gian GC tích lũy. Tên cột và ý nghĩa chi tiết có thể khác theo phiên bản JDK.

Có thể xem thống kê vùng trẻ chi tiết hơn:

~~~bash
jstat -gcnew <pid> 1000
~~~

jstat hữu ích để theo dõi xu hướng trong thời gian chạy, nhưng không chỉ ra object nào đang giữ bộ nhớ. Dùng nó cùng GC logs và heap dump khi cần tìm nguyên nhân.

### jcmd

Kiểm tra thông tin heap:

~~~bash
jcmd <pid> GC.heap_info
~~~

Xem cờ JVM đang chạy:

~~~bash
jcmd <pid> VM.flags
~~~

Lấy histogram theo class:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram giúp tìm class có số instance hoặc shallow bytes lớn. Nó không cho biết retained size của từng object và không thay thế heap dump.

Lưu ý: GC.class_histogram có impact cao và tùy JDK/cách gọi có thể yêu cầu Full GC để chỉ thống kê object còn sống. Việc này có thể gây pause đáng kể. Kiểm tra jcmd <pid> help GC.class_histogram trên đúng JDK, cân nhắc thời điểm thu thập và không chạy lặp lại trên production khi chưa đánh giá tác động.

### JFR

JFR có thể ghi sự kiện GC, heap summary và allocation samples. Một số event hữu ích:

| Event | Mục đích |
| --- | --- |
| jdk.GarbageCollection | Thông tin từng GC cycle |
| jdk.GCHeapSummary | Tóm tắt heap trước/sau các pha GC |
| jdk.ObjectAllocationSample | Mẫu allocation và stack liên quan, nếu được hỗ trợ/bật |
| jdk.ObjectAllocationInNewTLAB | Allocation gắn với việc cấp phát TLAB mới, nếu event được bật |
| jdk.ObjectAllocationOutsideTLAB | Allocation ngoài TLAB, nếu event được bật |

Event allocation có thể có ngưỡng, sampling hoặc overhead khác nhau. Không coi recording JFR thông thường là bản đếm đầy đủ mọi allocation. Chọn cấu hình phù hợp, kiểm tra event thực tế và cân nhắc overhead trước khi thu trên production.

Ví dụ ghi một khoảng ngắn:

~~~bash
jcmd <pid> JFR.start name=HeapPressure settings=profile duration=60s filename=heap-pressure.jfr
~~~

Mở file trong Java Mission Control để xem GC pauses, allocation samples và stack trace. Đối chiếu với thời điểm old gen tăng hoặc humongous allocation xuất hiện trong GC logs.

## 10. Tìm object lớn bằng histogram và heap dump

Khi nghi ngờ object lớn hoặc dữ liệu bị giữ lâu, có thể bắt đầu bằng class histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Tìm các lớp thường liên quan tới dữ liệu lớn:

- byte[]
- char[]
- int[] hoặc long[]
- Object[]
- String
- Các collection như ArrayList, HashMap, ConcurrentHashMap
- Buffer và wrapper do thư viện tạo

Histogram cho biết tổng shallow bytes theo class và số instance. Một triệu byte array nhỏ có thể tạo tổng dung lượng lớn; một vài array rất lớn cũng có thể chiếm nhiều heap. Cần xem cả số lượng và tổng bytes.

Để biết object cụ thể đang được giữ bởi ai, tạo heap dump:

~~~bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
~~~

Đường dẫn là ví dụ; cần chọn nơi đủ dung lượng và có quyền ghi. Heap dump có thể gây pause đáng kể và chứa dữ liệu nhạy cảm như token, nội dung request hoặc thông tin cá nhân. Lưu trữ và chia sẻ theo chính sách bảo mật của tổ chức.

Mở heap dump trong Eclipse Memory Analyzer (MAT):

1. Xem Histogram và lọc các array hoặc collection lớn.
2. Mở Dominator Tree và sắp xếp theo Retained Heap.
3. Chọn object lớn hoặc collection giữ nhiều dữ liệu.
4. Dùng Paths to GC Roots để tìm đường tham chiếu giữ object.
5. Kiểm tra object có còn cần thiết theo lifecycle nghiệp vụ không.
6. So sánh các heap dump sau các chu kỳ tải tương đương.

Nếu byte array lớn được giữ bởi một request đang chạy, có thể đó là nhu cầu tạm thời. Nếu nhiều array vẫn nằm trong cache hoặc queue sau khi request hoàn tất, cần kiểm tra giới hạn và eviction.

## 11. Chiến lược giảm promotion pressure

Mục tiêu không phải là ngăn mọi object được promotion. Mục tiêu là để object có lifetime đúng với nhu cầu và không giữ object ngoài ý muốn.

### Giảm object sống sót không cần thiết

- Xóa tham chiếu tới dữ liệu request khi xử lý xong.
- Remove ThreadLocal trong finally nếu thread được tái sử dụng.
- Unregister listener và callback khi session hoặc component kết thúc.
- Giới hạn cache theo số entry, dung lượng hoặc TTL.
- Dùng bounded queue và từ chối/backpressure khi hàng đợi đầy.
- Hủy task hết hạn và bảo đảm task giải phóng dữ liệu sau khi kết thúc.

### Giảm allocation trung gian

- Tránh tạo String và byte array bản sao nếu API có thể xử lý trực tiếp từ stream hoặc buffer.
- Parse theo streaming khi không cần giữ toàn bộ object graph.
- Chỉ tạo DTO hoặc collection cần thiết.
- Tránh boxing/unboxing hoặc tạo wrapper không cần thiết trong đường chạy nóng khi profiling xác nhận chi phí đáng kể.
- Không chuyển dữ liệu qua nhiều representation nếu có thể giữ một dạng phù hợp.

### Kiểm soát concurrency

Nếu mỗi request giữ 20 MB trong lúc parse và 100 request chạy đồng thời, bộ nhớ tạm có thể lên tới khoảng 2 GB trước khi tính overhead và object khác. Giảm số request xử lý đồng thời hoặc dùng backpressure có thể làm giảm peak memory và survivor pressure.

Hãy giới hạn theo byte hoặc trọng lượng công việc khi request có kích thước khác nhau. Chỉ giới hạn số request không đủ nếu một request có thể lớn gấp hàng trăm lần request khác.

### Không lạm dụng object pooling

Object pooling có thể giảm allocation cho một số object đắt để tạo, nhưng cũng kéo dài lifetime và giữ object trong pool. Với object nhỏ, chi phí quản lý pool và contention có thể cao hơn lợi ích.

Chỉ dùng pool khi profiling cho thấy lợi ích rõ ràng. Pool cần giới hạn kích thước, có chính sách reset trạng thái và không cho object được mượn tiếp tục sử dụng sau khi trả về pool.

## 12. Chiến lược xử lý object lớn

### Streaming thay vì đọc toàn bộ

Thay vì đọc toàn bộ file vào byte array, xử lý theo chunk:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileProcessor {
    public void process(Path path) throws IOException {
        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                processChunk(buffer, count);
            }
        }
    }

    private void processChunk(byte[] buffer, int length) {
        // Xử lý phần dữ liệu trong phạm vi lần đọc này.
    }
}
~~~

Buffer 64 KiB là giá trị minh họa, không phải kích thước tối ưu cho mọi workload. Chọn chunk size dựa trên benchmark, throughput, số bản sao và yêu cầu của thư viện. Nếu processChunk lưu lại tham chiếu tới buffer, không được tái sử dụng buffer cho chunk tiếp theo cho tới khi bên nhận hoàn tất.

### Giới hạn kích thước

- Giới hạn request body và file size trước khi đọc toàn bộ.
- Giới hạn kích thước sau giải nén.
- Giới hạn số record và độ sâu cấu trúc parse.
- Đặt deadline và giới hạn concurrency cho công việc nặng.
- Từ chối sớm dữ liệu vượt giới hạn đã công bố.

Kiểm tra Content-Length là chưa đủ nếu dữ liệu có thể được nén hoặc stream chunked. Cần đếm byte thực tế trong quá trình đọc.

### Chia nhỏ cấu trúc dữ liệu

Với báo cáo hoặc truy vấn lớn, có thể:

- Phân trang kết quả.
- Dùng cursor hoặc streaming result set.
- Ghi kết quả ra file hoặc object storage theo từng phần.
- Xử lý batch có kích thước giới hạn.
- Giải phóng từng phần dữ liệu sau khi ghi hoặc gửi xong.

Đảm bảo việc chia nhỏ không làm thay đổi thứ tự, tính toàn vẹn hoặc ngữ nghĩa giao dịch. Nếu nghiệp vụ cần snapshot nhất quán, hãy dùng cơ chế snapshot hoặc transaction phù hợp thay vì giữ toàn bộ kết quả trong heap một cách tùy tiện.

### G1 region size và humongous threshold

Có thể xem cấu hình JVM liên quan tới G1 bằng:

~~~bash
jcmd <pid> VM.flags
~~~

Tùy chọn G1HeapRegionSize có thể cho biết hoặc được cấu hình kích thước region. Nếu thay đổi region size, ngưỡng humongous cũng thay đổi theo, nhưng điều đó không tự làm giảm tổng byte object hoặc allocation rate.

Không tăng region size chỉ để làm object không còn được xem là humongous mà chưa đo tác động. Region lớn hơn có thể làm thay đổi granularity thu hồi, waste và hành vi heap. Trước tiên hãy giảm bản sao, chia nhỏ dữ liệu hoặc điều chỉnh lifetime nếu phù hợp.

## 13. Đọc kết quả và chọn hướng xử lý

| Kết quả quan sát | Giả thuyết ưu tiên | Hành động kiểm chứng |
| --- | --- | --- |
| Allocation rate cao, old gen ổn định, young GC thường xuyên | Nhiều object tạm thời | Profile allocation và giảm object trung gian nếu chi phí đáng kể |
| Old gen tăng sau mỗi young GC, age threshold thấp | Survivor pressure và promotion sớm | Đọc age table, survivor occupancy và stack allocation |
| Old gen tăng qua nhiều chu kỳ và không giảm sau tải | Object sống lâu hoặc leak | Heap dump, dominator tree và Paths to GC Roots |
| G1 log có humongous allocation thường xuyên | Nhiều array/object vượt ngưỡng region | Xác định class, kích thước, lifetime và số lượng object lớn |
| Heap còn trống nhưng allocation lớn vẫn thất bại | Có thể thiếu vùng liên tiếp hoặc vấn đề collector-specific | Kiểm tra G1 regions, humongous regions và log allocation failure |
| Heap ổn định nhưng container memory tăng | Off-heap/native hoặc memory mapping | Kiểm tra direct buffers, NMT, thread stack và RSS |
| Pause dài cùng với lượng object sống sót lớn | Copy/scan/reclaim tốn thời gian | Đối chiếu GC phases, live data và object graph |

Không đổi heap size, collector hoặc tenuring threshold chỉ dựa trên một triệu chứng. Trước hết xác định liệu vấn đề đến từ allocation rate, survival rate, object lớn, retained object hay giới hạn container.

## 14. Ví dụ điều tra promotion pressure

Một API xử lý batch 5.000 bản ghi. Mỗi bản ghi được parse thành DTO, thêm vào ArrayList, sau đó batch được gửi sang dịch vụ khác. Trong lúc xử lý, old generation tăng và young GC xảy ra thường xuyên.

Quy trình điều tra:

1. Dùng GC logs để kiểm tra old gen tăng sau các young collections hay không.
2. Xem age table để biết object sống sót tập trung ở tuổi nào.
3. Dùng JFR allocation samples để tìm stack tạo DTO, String và collection entry.
4. Dùng heap histogram hoặc heap dump để xác định batch list đang giữ bao nhiêu object.
5. Kiểm tra batch list có bị giữ trong queue, future hoặc retry registry sau khi gửi không.
6. Đo lại khi giảm batch size hoặc chuyển sang streaming.

Nếu batch list được giải phóng sau khi gửi và old gen trở về mức nền, vấn đề có thể là peak survivor pressure do batch quá lớn. Nếu batch vẫn được giữ trong retry queue vô hạn, cần sửa lifecycle và giới hạn queue.

## 15. Ví dụ điều tra humongous allocation

Một dịch vụ nhận file lớn và chuyển toàn bộ nội dung thành byte array. GC logs của G1 cho thấy humongous allocation xuất hiện thường xuyên và pause tăng khi nhiều upload chạy đồng thời.

Quy trình điều tra:

1. Ghi kích thước file, concurrency và thời gian mỗi upload.
2. Đối chiếu G1 region size và ngưỡng humongous của JVM đang chạy.
3. Dùng JFR allocation sample hoặc histogram để xác định byte[] và stack tạo array.
4. Kiểm tra code có giữ đồng thời input array, decoded content và output buffer không.
5. Thử xử lý stream theo chunk với giới hạn upload và concurrency.
6. So sánh peak heap, humongous regions, pause time và throughput.

Nếu streaming giảm peak heap và số humongous allocation mà vẫn giữ đúng nội dung, đó là bằng chứng cho thấy cách xử lý toàn bộ file trong bộ nhớ là nguyên nhân. Nếu humongous object vẫn xuất hiện, kiểm tra các buffer khác trong thư viện hoặc framework.

## 16. Checklist nhận diện promotion và object lớn

- [ ] Đã ghi nhận allocation rate và promotion/old-generation growth.
- [ ] Đã kiểm tra young GC, survivor occupancy và age/tenuring information.
- [ ] Đã phân biệt promotion bình thường với object bị giữ ngoài ý muốn.
- [ ] Đã kiểm tra cache, queue, ThreadLocal, callback và task lifecycle.
- [ ] Đã xác định lớp và kích thước object/array lớn.
- [ ] Nếu dùng G1, đã kiểm tra region size và humongous allocation.
- [ ] Đã đọc GC logs trong cùng khoảng thời gian với tải và latency.
- [ ] Đã dùng jstat hoặc metric tương đương để xem xu hướng.
- [ ] Đã dùng JFR allocation/GC events hoặc profiler phù hợp khi cần stack tạo object.
- [ ] Đã dùng heap dump và MAT khi cần tìm retained set và GC roots.
- [ ] Đã giới hạn payload, output sau giải nén, batch size và concurrency.
- [ ] Đã cân nhắc streaming/chunking để giảm peak memory.
- [ ] Đã kiểm tra off-heap và container memory khi heap không giải thích được RSS.
- [ ] Đã benchmark lại trong workload tương đương sau khi thay đổi.

Promotion pressure phản ánh lượng object sống sót được chuyển sang vùng già; object lớn có thể tạo áp lực cấp phát và thu hồi riêng, đặc biệt với humongous allocation của G1. Kết hợp GC logs, JFR, jstat, histogram và heap dump giúp phân biệt object tạm thời, object sống lâu hợp lệ và dữ liệu bị giữ ngoài ý muốn. Tối ưu đúng nguyên nhân thường bắt đầu từ lifetime, kích thước dữ liệu, số bản sao và mức đồng thời của công việc.
