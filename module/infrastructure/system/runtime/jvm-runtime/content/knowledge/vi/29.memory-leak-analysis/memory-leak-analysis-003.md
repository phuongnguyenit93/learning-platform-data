# Class histogram và giới hạn khi chỉ nhìn số lượng, shallow size

Class histogram là bản tóm tắt heap theo class: mỗi dòng cho biết số instance và tổng shallow size của các instance thuộc class đó tại thời điểm chụp. Histogram hữu ích để phát hiện nhóm object có số lượng lớn, mảng byte tăng bất thường, wrapper/cache phình to hoặc một class ứng dụng có xu hướng tăng theo thời gian.

Tuy nhiên, histogram không cho biết object nào đang giữ object khác, đường tham chiếu bắt đầu từ GC root nào, hay bao nhiêu bộ nhớ sẽ được giải phóng nếu xóa một reference. Tổng shallow size của một class không phải retained size của class đó. Một class có hàng triệu instance nhỏ có thể ít đáng lo hơn một instance duy nhất đang giữ một object graph rất lớn.

Quy trình điều tra đúng là dùng histogram để định hướng, so sánh các snapshot trong điều kiện tương đương, rồi chuyển sang heap dump khi cần tìm retained memory, dominator và GC-root path. Không kết luận có memory leak chỉ từ một dòng histogram hoặc một snapshot đơn lẻ.

Bài học thuộc chương **Phân tích rò rỉ nhớ** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách tạo/đọc class histogram, ý nghĩa của count và shallow size, các giới hạn của phép tổng hợp và cách đi tiếp tới phân tích object graph.

## 1. Class histogram là gì?

### 1.1 Một bảng phân bố object theo class

Class histogram nhóm các object đang có trong heap theo class runtime. Output thường có các cột:

| Cột | Ý nghĩa |
|---|---|
| num | Thứ tự dòng trong bảng. |
| #instances | Số instance thuộc class đó. |
| #bytes | Tổng shallow size của các instance trong dòng. |
| class name | Tên class hoặc loại array. |

Ví dụ minh họa:

~~~text
 num     #instances       #bytes  class name
------------------------------------------------
   1       900000      21600000  java.lang.String
   2       700000      28000000  [B
   3       250000      12000000  com.example.Order
   4       180000       5760000  java.util.HashMap$Node
   5        50000       2400000  java.util.HashMap
~~~

Các con số trên chỉ minh họa cách đọc, không phải kích thước chuẩn cho mọi JVM. Shallow size phụ thuộc object layout, compressed references, alignment, kiến trúc và phiên bản runtime.

### 1.2 Histogram là snapshot, không phải lịch sử

Một histogram mô tả heap ở một thời điểm. Nó không cho biết object được tạo lúc nào, allocation rate, object tồn tại bao lâu, object có đang được sử dụng nghiệp vụ hay không, object nào đang giữ nó hoặc object có thể được thu hồi ở GC tiếp theo hay không.

Để xem xu hướng, cần nhiều snapshot được chụp ở các thời điểm có thể so sánh. Để tìm nguyên nhân retention, cần thông tin về reference graph.

### 1.3 Class name không phải object owner

Histogram nhóm theo class, không phải theo component nghiệp vụ. Một dòng com.example.Session có thể gồm instance do nhiều request, cache, queue hoặc class loader tạo ra. Histogram không tự chỉ ra instance thuộc tenant, request hay service nào.

Muốn biết owner cần truy vết object graph, GC roots, dominator tree hoặc bổ sung instrumentation/metrics ở tầng ứng dụng.

## 2. Tạo histogram bằng jcmd

### 2.1 Liệt kê JVM process

~~~bash
jcmd -l
~~~

Chọn đúng PID trong namespace của tiến trình cần điều tra. Trong container, PID nhìn từ host có thể khác PID bên trong container.

### 2.2 Chạy GC.class_histogram

~~~bash
jcmd <pid> GC.class_histogram
~~~

GC.class_histogram yêu cầu JVM kiểm tra heap và tạo thống kê theo class. Đây là thao tác có thể tốn CPU, quét lượng lớn object và gây ảnh hưởng latency; mức tác động phụ thuộc heap size, JDK và tùy chọn. Không chạy lặp dày đặc trên production chỉ để quan sát thường xuyên.

### 2.3 Chế độ live và all objects

Trên HotSpot, GC.class_histogram có tùy chọn -all để bao gồm cả object unreachable nhưng chưa được thu hồi:

~~~bash
jcmd <pid> GC.class_histogram -all
~~~

Không có -all, histogram thường tập trung vào live objects theo semantics của lệnh/JDK; quá trình xác định live objects có thể liên quan tới GC hoặc heap inspection có tác động lớn. Với -all, các object không còn reachable nhưng vẫn chiếm chỗ trước khi được GC thu hồi có thể xuất hiện.

“All” không có nghĩa là mọi object từng được cấp phát từ khi JVM khởi động. Nó là các object còn hiện diện trong heap tại thời điểm kiểm tra, kể cả một số object đã unreachable nhưng chưa được thu hồi.

Tên option, mức độ tác động và output có thể thay đổi theo JDK. Xác minh trên đúng runtime:

~~~bash
jcmd <pid> help GC.class_histogram
~~~

### 2.4 Ý nghĩa khi chọn live hoặc all

| Chế độ | Dùng khi | Giới hạn |
|---|---|---|
| Live-oriented/default | Muốn tập trung object còn được giữ sau quá trình xác định live set. | Có thể kích hoạt GC/heap inspection và gây pause. |
| -all | Muốn xem cả object unreachable nhưng chưa được thu hồi. | Count/bytes có thể chứa garbage sắp được thu hồi, không phải live retained memory. |

Không so sánh trực tiếp hai histogram nếu chế độ khác nhau. Chênh lệch có thể đến từ việc một snapshot bao gồm garbage còn tồn tại còn snapshot kia chỉ tập trung live objects.

## 3. Dùng jmap như một lựa chọn khác

Trên các JDK có công cụ jmap:

~~~bash
jmap -histo <pid>
jmap -histo:live <pid>
~~~

Tùy phiên bản, cú pháp hỗ trợ có thể khác. Dạng :live yêu cầu histogram của live objects và có thể gây full GC hoặc tác động lớn. Kiểm tra trợ giúp của chính JDK:

~~~bash
jmap -h
~~~

Trong vận hành hiện đại, jcmd thường là giao diện diagnostic command được ưu tiên. jmap có thể hữu ích trong môi trường tương thích hoặc quy trình cũ, nhưng không nên giả định mọi option hoạt động giống nhau trên mọi vendor/JDK.

## 4. Hiểu #instances

### 4.1 Số lượng instance

#instances là số object của class được thống kê trong snapshot. Số lượng lớn có thể phản ánh workload tạo nhiều object ngắn hạn, cache giữ nhiều entry, queue/backlog tăng, collection chứa quá nhiều phần tử, wrapper được tạo cho mỗi request/message hoặc class loader giữ object lâu hơn dự kiến.

Số lượng lớn tự nó không chứng minh memory leak. Một service xử lý một triệu request trong một khoảng thời gian có thể tạo hàng triệu object tạm thời nhưng GC thu hồi chúng bình thường.

### 4.2 Count tăng có thể là churn

Nếu histogram all-objects cho thấy số String hoặc byte[] cao, có thể ứng dụng đang tạo nhiều object nhưng chúng sắp được thu hồi. Nếu live histogram sau GC vẫn tăng qua nhiều snapshot, khả năng retention đáng quan tâm hơn.

Phân biệt:

- **Allocation churn:** object được tạo nhanh và thu hồi nhanh.
- **Retention growth:** object còn reachable và tích lũy qua thời gian.
- **Leak:** object không còn cần thiết về mặt nghiệp vụ nhưng vẫn reachable hoặc không được giải phóng theo vòng đời mong muốn.

Histogram đơn lẻ không phân loại chắc chắn ba tình huống này.

### 4.3 Class name và class loader

Trong JVM, hai class có cùng tên nhị phân nhưng được định nghĩa bởi class loader khác nhau là hai class runtime khác nhau. Một histogram tổng hợp theo tên hiển thị có thể không cung cấp đủ ngữ cảnh để phân biệt loader hoặc module trong mọi format.

Nếu nghi ngờ class loader leak:

- Theo dõi số class được load/unload.
- Xem class loader instances trong histogram/heap dump.
- Dùng heap analyzer để nhóm class theo defining class loader.
- Kiểm tra thread context class loader, static registry, ThreadLocal và callback giữ loader.

Không kết luận class loader leak chỉ từ số dòng class tăng; cần xác định loader nào còn reachable và reference nào giữ nó.

## 5. Hiểu #bytes và shallow size

### 5.1 Shallow size là kích thước của chính object

Shallow size là bộ nhớ heap mà một object tự chiếm, gồm object header, field storage, array elements nếu là array và phần padding/alignment theo object layout.

Shallow size của một object không cộng kích thước các object được nó tham chiếu.

Ví dụ:

~~~text
Order object
+-----------------------------+
| header                      |
| id                          |
| reference -> customer       |
| reference -> items list     |
| reference -> metadata map   |
+-----------------------------+

Customer, items list, metadata map và các object phía sau
được tính shallow size riêng trong histogram.
~~~

Nếu một Order giữ reference tới một List lớn, shallow size của Order chỉ tính object Order và các slot reference của nó. Nó không bao gồm List, các phần tử của List hoặc object mà phần tử tiếp tục tham chiếu.

### 5.2 Tổng #bytes trong một dòng

#bytes của một class là tổng shallow size của các instance thuộc class đó trong histogram. Có thể hiểu gần đúng:

\[
Bytes_{\text{class}} = Instances_{\text{class}} \times AverageShallowSize_{\text{class}}
\]

Ví dụ 100.000 instance với shallow size trung bình 64 byte tạo tổng khoảng 6,4 MB. Con số thực tế trong histogram do JVM tính; không tự suy ra từ một kích thước object cố định nếu chưa biết layout.

### 5.3 Object header và alignment

Shallow size có thể thay đổi theo 32-bit hay 64-bit VM, compressed ordinary object pointers, compressed class pointers, object alignment, field layout/padding, array length/element type, JVM implementation và build flags.

Do đó không dùng một bảng kích thước object từ máy developer để tính chính xác heap production. Hãy dùng số liệu từ đúng JVM đang chạy.

### 5.4 Array được hiển thị riêng

Histogram thường biểu diễn array class bằng tên đặc biệt:

| Tên hiển thị | Ý nghĩa |
|---|---|
| [B | byte[] |
| [C | char[] |
| [I | int[] |
| [J | long[] |
| [Ljava.lang.Object; | Object[] |
| [Ljava.lang.String; | String[] |

Một String thường tham chiếu tới backing array hoặc representation nội bộ khác tùy JDK. Histogram có thể có dòng java.lang.String và dòng [B/[C riêng. Không cộng backing array vào shallow size của String; mỗi object được thống kê ở class của chính nó.

## 6. Shallow size không phải retained size

### 6.1 Retained size trả lời câu hỏi khác

Retained size ước lượng tổng bộ nhớ sẽ trở nên có thể thu hồi nếu một object hoặc một dominator bị loại khỏi object graph, xét theo các đường tham chiếu từ GC roots.

Shallow size hỏi: object này tự chiếm bao nhiêu byte?

Retained size hỏi: nếu object này không còn giữ graph phía sau, có bao nhiêu byte có thể được giải phóng?

Hai đại lượng có thể rất khác nhau. Một object quản lý cache có shallow size vài chục byte nhưng có thể dominate hàng trăm MB object phía sau.

### 6.2 Ví dụ một cache nhỏ giữ graph lớn

~~~text
GC Root
   |
   v
CacheRegistry
   |
   v
HashMap
   |
   +----> CacheEntry
              |
              +----> Large byte[]
              |
              +----> List
                        |
                        +----> nhiều DTO
~~~

Histogram có thể cho thấy CacheEntry có count không lớn và shallow bytes nhỏ, HashMap có shallow bytes tương đối nhỏ, byte[] có tổng shallow bytes rất lớn và DTO có hàng trăm nghìn instance.

Histogram không nói rằng CacheRegistry giữ byte[] hoặc DTO. Heap dump và reference graph mới cho thấy đường đi từ root tới các object.

### 6.3 Shared references làm retained size khác tổng shallow size

Giả sử hai object A và B cùng tham chiếu X. Nếu bỏ A nhưng B vẫn giữ X, X chưa thể được thu hồi. Vì vậy không thể gán toàn bộ shallow bytes của X vào retained size của A.

Retained size phụ thuộc quan hệ dominator trong graph, không phải phép cộng mọi object có thể đi tới từ một node.

## 7. Dominator tree và GC-root path

### 7.1 GC roots

GC root là các điểm bắt đầu mà garbage collector dùng để xác định object reachable. Các nhóm root thường gặp gồm local reference đang sống trên stack của thread, static field, JNI global reference, thread object và một số runtime roots/monitor references tùy implementation.

Nếu một object còn được nối tới root bằng đường tham chiếu mạnh, GC không thể thu hồi object đó.

### 7.2 Dominator

Trong object graph, node A dominate node B nếu mọi đường đi từ GC roots tới B đều đi qua A. Khi A được loại bỏ khỏi graph, các node chỉ có thể tới qua A có thể trở thành unreachable.

Dominator tree tổ chức quan hệ này để công cụ heap analysis tính retained size và tìm object/container đang giữ phần lớn heap.

### 7.3 Retained heap trong công cụ phân tích

Các công cụ như Eclipse Memory Analyzer (MAT), JDK Mission Control hoặc VisualVM tùy loại dữ liệu có thể hỗ trợ xem object graph, dominators và GC roots ở mức độ khác nhau. Với heap dump HPROF, MAT thường được dùng để:

- Xem histogram.
- Xem dominator tree.
- Chạy Leak Suspects report.
- Tìm path to GC roots.
- Nhóm object theo class loader.
- Tìm collection/map giữ object ngoài dự kiến.

Tên menu và cách tính có thể khác theo phiên bản công cụ. Luôn xem retained size trong ngữ cảnh graph và cách tool định nghĩa metric.

## 8. Vì sao chỉ nhìn top classes dễ dẫn tới kết luận sai?

### 8.1 Top class có thể chỉ là triệu chứng

Nếu byte[] đứng đầu histogram, nó chỉ nói heap đang có nhiều byte array. Nguồn giữ chúng có thể là response body được cache, message queue, network buffers, serialization/deserialization, image/document processing, temporary buffers chưa được GC hoặc một leak trong registry/map.

Histogram không phân biệt được các trường hợp này.

### 8.2 Class nhỏ có thể giữ object lớn

Một class application có vài trăm instance nhưng mỗi instance giữ graph lớn có thể quan trọng hơn class có hàng triệu instance nhỏ. Xem #bytes chỉ giúp xếp hạng shallow footprint, không xếp hạng khả năng giải phóng heap.

### 8.3 Class tổng hợp che giấu phân bố theo owner

Một dòng java.util.HashMap có thể gồm map của cache, session, framework, thư viện và request context. Cần heap dump để phân biệt instance và xem field/reference owner.

### 8.4 Class loader và metadata

Histogram object không đại diện đầy đủ toàn bộ memory của class metadata trong Metaspace. Một class loader leak có thể làm class metadata không được unload, trong khi chỉ nhìn shallow bytes của java.lang.Class hoặc ClassLoader không phản ánh toàn bộ phần Metaspace bị giữ.

Đối chiếu class loading/unloading logs, Metaspace metrics và heap dump khi điều tra class loader retention.

## 9. So sánh histogram theo thời gian

### 9.1 Chụp ở các mốc tương đương

Một cách sử dụng histogram hiệu quả:

1. Khởi động ứng dụng và hoàn tất warm-up.
2. Chụp baseline trong trạng thái tải ổn định.
3. Chạy workload đại diện với request volume tương đương.
4. Chờ GC ổn định hoặc dùng cùng chế độ live histogram nếu chấp nhận tác động.
5. Chụp snapshot thứ hai.
6. So sánh count và shallow bytes theo class.
7. Lặp lại qua nhiều chu kỳ để xem xu hướng.

Không so sánh snapshot chụp trước GC với snapshot live sau GC như thể cùng một điều kiện.

### 9.2 Dùng delta

Ví dụ:

| Class | Baseline count | Sau tải count | Delta |
|---|---:|---:|---:|
| com.example.Session | 10.000 | 80.000 | +70.000 |
| byte[] | 100.000 | 420.000 | +320.000 |
| java.lang.String | 300.000 | 600.000 | +300.000 |
| com.example.Request | 40.000 | 42.000 | +2.000 |

Các con số này chỉ minh họa. Delta tăng có thể là cache/backlog hợp lệ hoặc retention bất thường. Cần chuẩn hóa theo số request, thời gian, cache capacity và GC state.

### 9.3 Theo dõi slope và plateau

Nếu count/bytes tăng sau mỗi chu kỳ tải rồi giảm về plateau, có thể đó là cache warming hoặc workload churn. Nếu live count và retained heap tăng gần tuyến tính theo thời gian hoặc số request mà không plateau, cần điều tra leak/retention.

Không kết luận chỉ từ hai điểm. Dùng nhiều snapshot và quan sát sau khi workload ngừng để xem object có được thu hồi.

### 9.4 Tính delta shallow bytes

Có thể tính chênh lệch #bytes theo class giữa hai histogram. Delta này cho biết class đó đang chiếm thêm bao nhiêu shallow heap trong snapshot sau so với trước. Nó vẫn không cho biết object nào dominate phần heap tăng thêm.

## 10. Từ histogram sang heap dump

### 10.1 Khi nào cần heap dump?

Chuyển sang heap dump khi:

- Một class có count/bytes tăng liên tục qua các snapshot live.
- Một class application có shallow size nhỏ nhưng nghi giữ object graph lớn.
- Cần tìm collection/cache/ThreadLocal/static field giữ object.
- Cần xác định GC-root path.
- Cần phân biệt nhiều instance cùng class nhưng thuộc owner khác nhau.
- Cần xem dominator tree và retained size.

### 10.2 Tạo heap dump bằng jcmd

~~~bash
jcmd <pid> GC.heap_dump /var/dumps/heap-incident.hprof
~~~

Tùy JDK, lệnh có thể hỗ trợ option như -all, -gz hoặc -overwrite. Xem:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

Heap dump có thể gây pause đáng kể, cần dung lượng gần với quy mô heap và chứa dữ liệu nhạy cảm. Lập kế hoạch storage và quyền truy cập trước khi dump production.

### 10.3 Phân tích bằng MAT

Quy trình tổng quát:

1. Mở HPROF trong Eclipse MAT.
2. Chạy Leak Suspects report để tìm vùng đáng chú ý.
3. Mở Histogram và sắp theo retained heap.
4. Mở Dominator Tree để xem object/container dominate heap.
5. Chọn object đáng nghi và xem Path to GC Roots.
6. Loại trừ weak/soft/phantom references theo semantics phù hợp.
7. Xác định field, cache, queue, ThreadLocal hoặc static registry giữ object.
8. Đối chiếu với code và lifecycle nghiệp vụ.

Leak Suspects là heuristic hỗ trợ định hướng, không phải kết luận tự động. Cần xác minh bằng reference path và hành vi ứng dụng.

## 11. Giới hạn của histogram khi điều tra memory leak

| Histogram cho biết | Histogram không cho biết |
|---|---|
| Số instance theo class tại snapshot | Allocation rate theo thời gian |
| Tổng shallow bytes theo class | Retained size do class/instance giữ |
| Class/array chiếm shallow footprint lớn | GC-root path hoặc dominator |
| Nhóm class tăng/giảm giữa các snapshot | Tăng đó là leak hay cache hợp lệ |
| Một số dấu hiệu class loader/object proliferation | Loader nào giữ object graph và vì sao |
| Tổng quan heap object population | Native memory, RSS, Metaspace đầy đủ |

Histogram chỉ thống kê object heap theo class. Nó không thay thế heap dump để xem instance/reference graph, GC logs để xem collection/occupancy/allocation, JFR để xem allocation/CPU theo thời gian, Native Memory Tracking để xem một số nhóm native memory của HotSpot hoặc OS metrics để xem RSS/cgroup memory.

## 12. Tác động khi chạy histogram

### 12.1 Heap inspection có thể gây pause

Việc duyệt heap và tổng hợp class statistics có thể cần phối hợp với JVM ở safepoint hoặc thực hiện thao tác có tác động lớn. Một số mode có thể kích hoạt full GC trước khi thống kê live objects. Tác động thực tế phụ thuộc command, option, JDK và kích thước heap.

Trên production:

- Chọn cửa sổ tải thấp nếu có thể.
- Không chạy histogram liên tục theo chu kỳ ngắn.
- Ghi lại thời điểm và mode live/all.
- Theo dõi pause/latency trước và sau lệnh.
- Có quyền và PID đúng process.
- Thử trên staging có heap/workload tương tự.

### 12.2 Bảo vệ dữ liệu dump

Heap dump và histogram có thể tiết lộ class names, object graph, session data, token, payload, đường dẫn hoặc thông tin người dùng. Hạn chế quyền truy cập, mã hóa khi truyền/lưu theo policy và xóa theo retention đã định.

### 12.3 Dung lượng và thời gian phân tích

Heap dump có thể rất lớn và cần thêm dung lượng tạm cho phân tích. MAT có thể cần heap riêng đáng kể để mở dump lớn. Không ghi dump vào volume đã gần đầy hoặc nơi chứa dữ liệu quan trọng mà không có quota.

## 13. Ví dụ điều tra: byte[] tăng bất thường

Một service sau mỗi đợt traffic có histogram:

~~~text
class name                 #instances       #bytes
--------------------------------------------------
[B                            900000     180000000
java.lang.String              700000      28000000
com.example.UploadSession      50000       3200000
~~~

Không thể kết luận byte[] là leak chỉ vì đứng đầu. Hãy đặt giả thuyết:

1. UploadSession có giữ payload byte[] sau khi request hoàn tất không?
2. Queue có giữ message body khi consumer chậm không?
3. Cache có giới hạn size/TTL không?
4. Có bản copy buffer được giữ trong retry registry không?
5. Count có giảm sau khi traffic ngừng và GC chạy không?

Chụp live histogram ở các mốc tương đương. Nếu UploadSession và byte[] cùng tăng và không giảm sau idle/GC, tạo heap dump. Trong MAT, tìm dominator và path to GC roots của các byte[] lớn. Nếu đường đi là static retry map -> UploadSession -> byte[], kiểm tra cleanup khi success/failure/timeout.

Nếu byte[] tăng trong histogram all nhưng giảm mạnh trong live histogram, có thể workload tạo nhiều buffer tạm thời và GC thu hồi chúng; cần tối ưu allocation/churn thay vì gọi đó là retention leak.

## 14. Ví dụ: count lớn nhưng retained heap nhỏ

Một class RequestContext có hàng trăm nghìn instance, mỗi instance shallow size nhỏ. Histogram xếp class này cao theo count. Nhưng mỗi context có thể chỉ giữ vài reference ngắn hạn và được thu hồi bình thường.

Ngược lại, một singleton Registry chỉ có một instance và shallow size rất nhỏ nhưng giữ một map chứa hàng triệu entry. Histogram cho thấy Registry không đáng kể về #bytes; dominator tree có thể cho thấy Registry dominate phần lớn heap.

Vì vậy, xếp hạng theo #instances và #bytes trả lời hai câu hỏi về số lượng và shallow footprint. Để biết object nào chịu trách nhiệm cho retained heap, cần object graph.

## 15. Quy trình điều tra khuyến nghị

1. **Ghi baseline:** JDK, collector, heap size, workload, uptime và GC state.
2. **Chụp histogram:** dùng jcmd GC.class_histogram và ghi rõ mode.
3. **Xếp theo count:** tìm class có số instance bất thường.
4. **Xếp theo shallow bytes:** tìm class/array chiếm nhiều shallow heap.
5. **So sánh snapshot:** dùng cùng workload, cùng mode và thời điểm tương đương sau GC.
6. **Kiểm tra xu hướng:** object count/bytes có tăng liên tục hay đạt plateau?
7. **Tách churn và retention:** so sánh all/live, GC logs và allocation rate.
8. **Tạo heap dump:** khi cần biết instance và reference graph.
9. **Phân tích dominator:** xác định retained heap và GC-root path.
10. **Tìm owner trong code:** cache, map, queue, listener, ThreadLocal, static registry hoặc class loader.
11. **Sửa lifecycle:** giới hạn cache/queue, unregister listener, clear ThreadLocal hoặc loại reference khi hết hạn.
12. **Xác minh lại:** lặp cùng workload và so sánh histogram/heap dump/metrics sau thay đổi.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Class có nhiều instance nhất chắc chắn gây leak. | Count cao có thể chỉ là workload churn hoặc object tạm thời. |
| #bytes là retained size. | #bytes trong histogram là tổng shallow size của instance class đó. |
| Object có shallow size nhỏ thì không đáng lo. | Nó có thể dominate một object graph rất lớn. |
| byte[] đứng đầu nghĩa là byte[] class là owner. | Histogram không cho biết object nào đang giữ các array. |
| Snapshot all và live có thể so trực tiếp. | Chúng có population semantics khác nhau. |
| Histogram cho biết allocation rate. | Nó chỉ là snapshot; cần JFR/allocation profiling hoặc metrics theo thời gian. |
| Tăng count qua hai snapshot chứng minh leak. | Cần nhiều mốc, workload tương đương, GC state và kiểm tra plateau/retention. |
| Tổng shallow bytes bằng toàn bộ process memory. | Nó chỉ phản ánh object heap được thống kê, không bao gồm toàn bộ native/RSS/Metaspace. |
| Class loader leak luôn hiện rõ trong histogram. | Cần phân biệt defining loader và xem object graph/class unloading. |
| GC.class_histogram luôn an toàn khi chạy liên tục. | Heap inspection có thể gây pause và tác động đáng kể. |
| Heap dump chỉ chứa dữ liệu kỹ thuật vô hại. | Nó có thể chứa payload, token, session và dữ liệu nhạy cảm. |
| Leak Suspects report là kết luận cuối cùng. | Đây là heuristic; cần xác minh dominator và GC-root path. |

## 17. Checklist khi đọc histogram

- Xác định PID, JDK vendor/version và heap configuration.
- Ghi rõ histogram là live-oriented hay -all.
- Ghi timestamp, uptime, workload và GC state.
- Đọc cả #instances và #bytes; không chỉ nhìn top một cột.
- Hiểu #bytes là shallow size, không phải retained size.
- Xem riêng array classes như byte[], char[] và Object[].
- Không cộng kích thước backing object vào shallow size của wrapper.
- So sánh snapshot cùng mode và điều kiện tương đương.
- Dùng nhiều snapshot để phân biệt churn, cache warming và retention.
- Chuyển sang heap dump khi cần owner, dominator hoặc GC-root path.
- Bảo vệ histogram/heap dump như dữ liệu có thể nhạy cảm.
- Đánh giá pause, CPU, dung lượng và chi phí công cụ trước khi chạy production.

## 18. Những điểm cần ghi nhớ

- Class histogram nhóm object theo class và cho biết #instances cùng tổng #bytes tại một snapshot.
- #bytes là tổng shallow size: kích thước của chính các object trong class, không cộng object được tham chiếu.
- Shallow size khác retained size; một object nhỏ có thể giữ một graph rất lớn.
- Histogram không cung cấp allocation rate, object owner, GC-root path hay dominator.
- Live-oriented và -all histogram có semantics khác nhau; -all có thể chứa object unreachable nhưng chưa được thu hồi.
- Count tăng có thể là allocation churn, cache warming hoặc retention; cần nhiều snapshot cùng điều kiện để phân biệt.
- Array classes như [B và [C được thống kê riêng; wrapper và backing array có shallow size riêng.
- Dùng jcmd GC.class_histogram để định hướng; xác minh option bằng help trên JDK thực tế và lưu ý tác động heap inspection.
- Dùng heap dump và dominator tree/path to GC roots để tìm object giữ retained heap.
- Histogram không đại diện toàn bộ RSS, native memory hoặc Metaspace.
- Heap dump có thể chứa dữ liệu nhạy cảm và cần kế hoạch dung lượng, quyền truy cập, retention.
- Kết luận leak phải dựa trên retention/object graph và hành vi sau GC, không chỉ top class hoặc một snapshot.
