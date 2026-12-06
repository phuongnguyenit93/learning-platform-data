# Phân biệt tốc độ cấp phát với lượng dữ liệu còn sống

## 1. Hai đại lượng trả lời hai câu hỏi khác nhau

Khi theo dõi bộ nhớ của một ứng dụng Java, cần tách hai câu hỏi: ứng dụng tạo ra bao nhiêu dữ liệu mới trong mỗi giây, và tại một thời điểm còn bao nhiêu object cần được giữ lại vì vẫn có thể truy cập?

Câu hỏi thứ nhất nói về **tốc độ cấp phát (allocation rate)**. Câu hỏi thứ hai nói về **lượng dữ liệu còn sống (live set hoặc live data set)**. Chúng liên quan nhưng không phải cùng một đại lượng.

Allocation rate là một dòng dữ liệu theo thời gian, thường đo bằng byte/giây hoặc object/giây. Live set là lượng dữ liệu tại một thời điểm, thường được ước lượng từ object còn reachable sau khi garbage collector (GC) xác định và thu hồi các object không còn sống.

Một ứng dụng có thể cấp phát hàng trăm MiB mỗi giây nhưng chỉ giữ lại vài chục MiB sau GC. Ứng dụng khác có thể cấp phát rất ít mỗi giây nhưng giữ một cache nhiều GiB trong thời gian dài. Hai ứng dụng này có hình dạng bộ nhớ và vấn đề vận hành rất khác nhau.

| Đại lượng | Câu hỏi | Đơn vị thường dùng | Điều nó phản ánh |
|---|---|---|---|
| Allocation rate | Tạo object nhanh đến đâu? | MiB/s, bytes/s, objects/s | Áp lực tạo dữ liệu mới |
| Live set | Bao nhiêu dữ liệu còn được giữ? | MiB, GiB, object count | Dung lượng object còn reachable |
| Heap used | Heap đang dùng bao nhiêu tại snapshot? | MiB, GiB | Dung lượng đã dùng nhưng chưa được thu hồi tại thời điểm đo |
| Heap committed | JVM đã cam kết bao nhiêu heap với hệ điều hành? | MiB, GiB | Dung lượng heap JVM đang có thể sử dụng |
| Heap max | Giới hạn heap tối đa được cấu hình/cho phép | MiB, GiB | Trần heap của JVM |
| Process RSS | Process đang chiếm bao nhiêu RAM resident? | MiB, GiB | Heap cùng native memory, thread stack, code cache và các vùng khác |

Để chẩn đoán GC hoặc memory leak, không nên lấy một chỉ số thay cho tất cả. Đặc biệt, heap used không đồng nghĩa với live set và tổng số byte đã cấp phát không đồng nghĩa với số byte còn được giữ.

## 2. Allocation rate là gì?

### 2.1. Định nghĩa

Allocation rate là lượng bộ nhớ mà ứng dụng cấp phát trong một đơn vị thời gian. Có thể đo theo hai cách:

- **Byte allocation rate:** tổng số byte được cấp phát mỗi giây.
- **Object allocation rate:** số object/array được cấp phát mỗi giây.

Byte allocation rate thường hữu ích hơn khi đánh giá áp lực bộ nhớ, vì một triệu object nhỏ và một triệu array lớn tạo ra lượng dữ liệu rất khác nhau.

Nếu một bộ đếm allocation tăng từ A₁ lên A₂ trong khoảng thời gian Δt, có thể ước lượng:

```text
allocation rate = (A₂ - A₁) / Δt
```

Ví dụ, một thread đã cấp phát thêm 600 MiB trong 20 giây:

```text
allocation rate = 600 MiB / 20 s = 30 MiB/s
```

Đây là tốc độ cấp phát trong khoảng đo. Nó không có nghĩa heap tăng thêm 30 MiB mỗi giây, vì GC có thể thu hồi phần lớn object được tạo trong khoảng đó.

### 2.2. Những thứ tạo ra allocation

Trong Java, allocation có thể đến từ:

- Tạo instance bằng toán tử new.
- Tạo array như new byte[...] hoặc new Object[...].
- Boxing có thể tạo wrapper object khi không được tối ưu.
- String concatenation và các thao tác xử lý chuỗi.
- Collection mở rộng backing array hoặc tạo node/entry.
- Stream, lambda, iterator, Optional và các abstraction khác khi thực sự tạo object.
- Serialization, JSON mapping, logging và framework tạo object trung gian.
- Thư viện tạo buffer, request/response wrapper hoặc object tạm thời.
- Các object phụ trợ do runtime hoặc thư viện tạo.

Không phải mọi biểu thức tạo object trong source đều nhất thiết dẫn đến allocation heap vật lý. JIT có thể dùng escape analysis, scalar replacement hoặc loại bỏ code không còn tác dụng. Ngược lại, một dòng source trông đơn giản có thể tạo nhiều object phụ trợ sau khi biên dịch.

Vì vậy, muốn biết allocation thực tế cần đo runtime thay vì chỉ đếm số lần xuất hiện của toán tử new trong source.

### 2.3. TLAB giúp cấp phát nhanh nhưng không làm allocation miễn phí

HotSpot thường dành cho mỗi thread một vùng cấp phát nhỏ gọi là Thread-Local Allocation Buffer (TLAB). Khi object phù hợp với TLAB, thread có thể cấp phát bằng cách tăng con trỏ trong vùng nhớ riêng, giảm nhu cầu đồng bộ giữa nhiều thread trên đường cấp phát thông thường.

Khi TLAB không còn đủ chỗ, JVM cần cấp TLAB mới hoặc chuyển sang slow path. Object lớn cũng có thể được cấp phát ngoài TLAB theo chính sách của collector. Vì vậy, không phải mọi object đều đi qua cùng một đường cấp phát.

TLAB làm đường cấp phát phổ biến rẻ hơn, nhưng allocation vẫn tiêu thụ bộ nhớ, cần khởi tạo trạng thái object và tạo thêm công việc cho GC. Một ứng dụng có allocation rate rất cao vẫn có thể tiêu thụ đáng kể CPU và memory bandwidth dù phần lớn object chết rất nhanh.

### 2.4. Tốc độ cấp phát không phải tốc độ tăng heap

Giả sử một request tạo 5 MiB object tạm thời và xử lý 20 request mỗi giây. Allocation rate xấp xỉ:

```text
5 MiB/request × 20 request/s = 100 MiB/s
```

Nếu các object của request không còn được tham chiếu sau khi response hoàn tất, GC có thể thu hồi phần lớn dữ liệu đó ở các chu kỳ tiếp theo. Heap used sẽ tăng rồi giảm theo nhịp cấp phát và thu hồi.

Có thể hình dung:

```text
Heap used
  ^
  |       /|       /|       /|
  |      / |      / |      / |
  |_____/  |_____/  |_____/  |____> time
       GC       GC       GC

Allocation rate: dòng object mới đi vào heap
Live set:        phần còn lại sau khi object rác được thu hồi
```

Đường răng cưa là mô hình khái quát thường thấy ở workload có nhiều object ngắn hạn. Hình dạng thực tế tùy collector, kích thước heap, thời gian GC và đặc điểm workload.

## 3. Live set và object còn reachable

### 3.1. Live object là gì?

Một object được xem là còn sống nếu GC xác định nó vẫn có thể được truy cập từ các GC root theo quy tắc tham chiếu của Java và collector. Những root phổ biến gồm:

- Reference trong stack của thread đang hoạt động.
- Static field và trạng thái lớp đang được giữ.
- JNI reference và một số handle do JVM quản lý.
- Monitor, runtime structure và các root nội bộ khác.
- Reference từ object khác đã được xác định là sống.

Nếu một object không còn đường truy cập mạnh từ GC roots, nó có thể trở thành eligible for collection. Điều đó không có nghĩa nó bị thu hồi ngay tại thời điểm reference cuối cùng biến mất; collector sẽ thu hồi theo lịch và thuật toán của mình.

Các loại reference đặc biệt như weak, soft, phantom và cơ chế finalization có quy tắc riêng. Không nên giản lược mọi reference thành “có tham chiếu thì sống, không có thì chết” mà bỏ qua loại reference và quy tắc xử lý tương ứng.

### 3.2. Live set được đo tại thời điểm nào?

Trong thực tế, live set thường được ước lượng bằng lượng object còn lại sau một chu kỳ GC thích hợp hoặc bằng cách phân tích heap dump. Đây là phép đo tại một thời điểm, không phải tổng lượng object đã từng được tạo.

Cần lưu ý:

- Với collector có concurrent phase, heap có thể thay đổi trong khi GC đang chạy; số liệu log có thể phản ánh các thời điểm khác nhau trong chu kỳ.
- Heap sau GC vẫn có thể chứa vùng trống, padding, fragmentation hoặc metadata quản lý vùng nhớ.
- Một số collector có thể giữ object sống trong region/space chưa được thu hồi ngay ở cùng một thời điểm.
- Snapshot heap dump có thể làm thay đổi timing và có chi phí đáng kể.
- Object có thể được giữ tạm thời bởi local variable, stack frame, cache, queue hoặc thread đang chờ.

Vì vậy, live set là khái niệm về object còn được giữ, còn số heap used after GC là chỉ báo gần đúng phụ thuộc collector và thời điểm đo.

### 3.3. Retained size và shallow size

Khi phân tích heap dump, cần phân biệt:

- **Shallow size:** dung lượng object trực tiếp chiếm cho chính object đó, không tính toàn bộ object được tham chiếu.
- **Retained size:** lượng bộ nhớ có thể được giải phóng nếu object đó và phần object chỉ còn được giữ thông qua nó trở nên unreachable; thường được công cụ heap analyzer tính dựa trên dominator tree.

Ví dụ, một cache object có shallow size nhỏ nhưng giữ hàng triệu entry và byte array. Shallow size của cache có thể chỉ vài chục byte, trong khi retained size lên đến nhiều GiB.

Retained size giúp tìm object hoặc collection đang giữ bộ nhớ lớn. Để hiểu vì sao nó còn sống, tiếp tục lần theo đường tham chiếu đến GC root.

## 4. Heap used, committed, max và process memory

### 4.1. Heap used

Heap used là dung lượng heap đang được JVM báo là đã sử dụng tại snapshot. Con số này có thể bao gồm object còn sống và object đã trở thành rác nhưng chưa được GC thu hồi.

Ví dụ:

- Sau GC, heap used là 300 MiB.
- Trong một đợt xử lý, ứng dụng cấp phát thêm 400 MiB.
- Trước lần GC kế tiếp, heap used có thể lên gần 700 MiB.
- Sau GC, nếu phần lớn object mới đã chết, heap used có thể giảm gần về mức 300 MiB cộng phần dữ liệu còn sống mới.

Vì thế, heap used tại một thời điểm không đủ để kết luận memory leak.

### 4.2. Heap committed

Heap committed là dung lượng JVM đã cam kết cho heap và sẵn sàng sử dụng. Nó có thể lớn hơn nhiều so với lượng object đang sống.

JVM có thể tăng hoặc giảm committed heap theo collector và cấu hình. Committed heap cũng không nhất thiết tương ứng một-một với RAM vật lý resident tại mọi thời điểm.

### 4.3. Heap max

Heap max là giới hạn dung lượng heap mà JVM có thể sử dụng theo cấu hình và môi trường. Tùy chọn thường gặp:

```bash
java -Xms512m -Xmx4g -jar app.jar
```

- -Xms đặt heap ban đầu hoặc mức heap tối thiểu theo cấu hình.
- -Xmx đặt heap tối đa.

Nếu live set tiến sát heap max, JVM có ít không gian để hấp thụ allocation burst và ít dư địa cho collector. Tuy nhiên, tăng heap max không tự động sửa memory leak hoặc allocation churn; nó chỉ thay đổi ngân sách heap và có thể trì hoãn thời điểm vấn đề xuất hiện.

### 4.4. Process RSS không phải heap

Process RSS có thể bao gồm:

- Java heap resident.
- Metaspace và class metadata.
- JIT code cache.
- Thread stack của platform thread.
- Direct buffer và native allocation.
- JNI/native library.
- GC data structure, compiler và JVM internal memory.
- Memory-mapped file và các vùng khác.

Một process có heap used thấp nhưng RSS cao vẫn có thể đang tiêu thụ nhiều native memory. Khi RSS tăng mà heap live set ổn định, hãy mở rộng điều tra sang direct buffer, thread count/stack, metaspace, JNI và native library.

Với HotSpot, có thể bật Native Memory Tracking (NMT) ngay từ lúc khởi chạy để theo dõi một số nhóm bộ nhớ nội bộ của JVM:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT giúp phân loại các vùng như thread, class, code, GC và compiler. Công cụ này có overhead và không thay thế số liệu RSS của hệ điều hành; nó cũng không nhất thiết thống kê đầy đủ mọi allocation do thư viện native bên thứ ba tự quản lý.

## 5. Quan hệ giữa allocation rate, object lifetime và live set

### 5.1. Lifetime quyết định bao nhiêu allocation còn được giữ

Hai ứng dụng có cùng allocation rate vẫn có thể có live set rất khác nhau nếu object có thời gian tồn tại khác nhau.

Một mô hình ước lượng hữu ích trong workload ổn định là:

```text
average live data ≈ allocation rate × average object lifetime
```

Đây là cách áp dụng trực giác của Little’s Law cho dữ liệu được cấp phát. Để công thức có ý nghĩa, workload cần tương đối ổn định; lifetime phải được hiểu theo cách có trọng số theo byte nếu kích thước object khác nhau nhiều. Đây là ước lượng, không phải công thức chính xác cho mọi collector hoặc workload biến động.

Ví dụ với allocation rate 40 MiB/s:

| Lifetime trung bình | Live data ước lượng |
|---:|---:|
| 0,25 giây | 10 MiB |
| 2 giây | 80 MiB |
| 10 giây | 400 MiB |
| 30 giây | 1.200 MiB |

Cùng tốc độ cấp phát 40 MiB/s nhưng nếu object tồn tại lâu hơn, lượng dữ liệu cần giữ sẽ tăng đáng kể.

### 5.2. Không phải mọi object sống cùng một khoảng thời gian

Một workload thực tế thường có nhiều nhóm lifetime:

- Object chỉ tồn tại trong một method.
- Object tồn tại đến khi request hoàn tất.
- Object tồn tại trong queue chờ worker xử lý.
- Object tồn tại theo session hoặc transaction.
- Cache entry tồn tại theo TTL hoặc đến khi bị eviction.
- Object tồn tại suốt vòng đời application.
- Class metadata hoặc runtime object có vòng đời riêng.

Phân bố lifetime quan trọng hơn một con số trung bình đơn lẻ. Một nhóm nhỏ object lớn sống lâu có thể chi phối live set dù phần lớn object còn lại được thu hồi nhanh.

### 5.3. Retention path tạo ra live set

Object thường tồn tại vì còn đường tham chiếu từ một root. Một số đường giữ phổ biến:

- Static map hoặc singleton giữ cache.
- Collection toàn cục không xóa entry cũ.
- ThreadLocal giữ object theo vòng đời thread.
- Queue có backlog, consumer chậm hơn producer.
- Listener/observer đã đăng ký nhưng không được gỡ.
- Callback, future hoặc task giữ request context.
- ClassLoader hoặc plugin registry giữ class và object không còn cần.
- Session hoặc connection pool có cấu hình giới hạn không phù hợp.

Nếu object không còn cần về mặt nghiệp vụ nhưng vẫn reachable, GC không thể thu hồi nó. Đây là một dạng retention leak; nguyên nhân thường nằm ở quản lý vòng đời reference, không phải GC “không làm việc”.

## 6. Bốn kiểu workload khi kết hợp allocation rate và live set

Allocation rate và live set là hai trục độc lập. Có thể phân loại workload thành bốn nhóm:

| Allocation rate | Live set | Đặc điểm | Rủi ro thường gặp |
|---|---|---|---|
| Thấp | Thấp | Ít object được tạo và ít dữ liệu được giữ | Thường ít áp lực heap |
| Cao | Thấp | Nhiều object ngắn hạn, được thu hồi thường xuyên | Young GC dày, CPU và memory bandwidth tăng |
| Thấp | Cao | Ít object mới nhưng cache/graph lớn được giữ lâu | Heap nền lớn, old-gen pressure, retention leak |
| Cao | Cao | Throughput tạo object lớn và nhiều dữ liệu sống lâu | GC vừa phải xử lý allocation vừa phải giữ/di chuyển nhiều dữ liệu |

### 6.1. Allocation cao, live set thấp: allocation churn

Ví dụ: API nhận request JSON, tạo DTO, map, String và response object trung gian. Sau khi request hoàn tất, hầu hết object không còn được tham chiếu.

Dấu hiệu:

- Allocation bytes/s cao.
- Young GC xảy ra thường xuyên.
- Heap used tăng nhanh giữa các lần GC rồi giảm mạnh.
- Dung lượng sau GC tương đối ổn định.
- Object count trong heap dump sau GC không tăng đáng kể theo thời gian.

Đây có thể là workload hợp lệ nhưng tốn CPU do tạo và thu hồi quá nhiều object. Tối ưu có thể gồm giảm copy, tránh chuyển đổi dữ liệu lặp lại, giảm object trung gian, dùng API hiệu quả hơn hoặc tái sử dụng buffer có giới hạn và có chủ đích.

Không nên lập tức dùng object pool cho mọi object nhỏ. Pool có thể kéo dài lifetime, tăng retention, thêm synchronization và làm mất cơ hội tối ưu của JIT. Chỉ cân nhắc pooling khi profile chứng minh allocation cụ thể là bottleneck và chi phí quản lý pool thấp hơn lợi ích thu được.

### 6.2. Allocation thấp, live set cao: retained heap

Ví dụ: ứng dụng tải một catalog lớn lúc khởi động rồi giữ trong cache. Sau đó traffic thấp và allocation rate thấp, nhưng cache vẫn giữ hàng GiB.

Dấu hiệu:

- Allocation bytes/s thấp.
- Heap after-GC vẫn cao.
- Histogram cho thấy số lượng entry/object lớn.
- Dominator tree chỉ ra cache, static map hoặc một root giữ graph lớn.

Đây chưa chắc là memory leak. Cache có thể là thiết kế có chủ ý. Cần đánh giá dung lượng tối đa, TTL, eviction, hit rate và nhu cầu nghiệp vụ. Nếu object không còn cần nhưng vẫn reachable, hãy sửa retention path.

### 6.3. Allocation cao, live set cao: throughput và retention cùng lớn

Ví dụ: pipeline xử lý sự kiện tạo nhiều object mỗi giây, đồng thời queue và batch buffer giữ lại nhiều event chờ xử lý.

Dấu hiệu:

- Allocation bytes/s cao.
- Queue depth và số object còn sống tăng theo tải.
- Survivor/promotion hoặc old-gen occupancy tăng.
- GC tốn nhiều CPU hoặc pause dài hơn khi heap gần giới hạn.
- Khi producer nhanh hơn consumer, live set có thể tiếp tục tăng.

Cần đo cả producer rate, consumer throughput, queue depth, object size và lifetime. Giải pháp có thể là backpressure, giới hạn queue, giảm kích thước payload, tăng tốc consumer hoặc thay đổi cách giữ batch. Chỉ tăng heap có thể trì hoãn sự cố nếu queue vẫn tăng không giới hạn.

### 6.4. Allocation thấp, live set thấp

Đây thường là workload nhàn hoặc tác vụ ngắn. Nếu process RSS vẫn cao, hãy kiểm tra native memory, metaspace, thread stack, direct buffer hoặc memory mapping thay vì mặc định quy nguyên nhân cho heap object.

## 7. Generational GC: nơi allocation rate và survival rate gặp nhau

### 7.1. Giả thuyết generational

Nhiều collector dùng mô hình generational dựa trên quan sát rằng phần lớn object chết trẻ. Heap được tổ chức thành các vùng hoặc thế hệ có vai trò tương tự:

- Vùng cấp phát mới, thường gọi là Eden hoặc young generation.
- Vùng lưu object sống qua một số chu kỳ, thường gọi là Survivor.
- Vùng giữ object sống lâu hơn, thường gọi là Old generation hoặc Old region.

Chi tiết khác nhau theo collector. G1 dùng region; các collector khác có thể tổ chức heap theo cách khác. Không phải mọi collector đều có cùng cấu trúc generation hoặc cùng chính sách promotion.

### 7.2. Allocation rate cao làm young collection thường xuyên hơn

Nếu ứng dụng cấp phát nhanh, vùng dành cho object mới sẽ đầy nhanh hơn. Collector cần thu gom vùng này để tái sử dụng dung lượng.

Khi phần lớn object ngắn hạn, GC có thể thu hồi nhiều dữ liệu với chi phí tương đối thấp. Đây là lý do allocation rate cao không tự động đồng nghĩa live set cao hoặc memory leak.

Tuy vậy, mỗi lần collection vẫn có chi phí: dừng hoặc phối hợp thread ứng dụng, quét root, xử lý remembered set/card table tùy collector, copy/evacuate object sống và cập nhật reference.

### 7.3. Survival rate và promotion

Một object tồn tại qua nhiều chu kỳ young collection có thể được giữ lại trong Survivor hoặc được promote sang vùng dành cho object sống lâu, tùy collector và chính sách tuổi/khả năng chứa.

Các khái niệm:

- **Survival rate:** tỷ lệ byte hoặc object còn sống sau một lần collection.
- **Promotion rate:** tốc độ byte được chuyển sang vùng old/long-lived.
- **Promotion pressure:** áp lực lên vùng giữ object sống lâu do nhiều object sống sót.
- **Old-gen occupancy:** lượng dữ liệu đang chiếm vùng old/long-lived tại snapshot.

Allocation rate cao cùng survival rate cao có thể làm promotion rate tăng. Khi old region/old generation gần đầy, collector phải xử lý nhiều dữ liệu sống lâu hơn, có thể tăng công việc concurrent hoặc mixed/full collection tùy collector.

### 7.4. Object lớn và allocation đặc biệt

Một số collector có đường xử lý riêng cho object lớn. Ví dụ, G1 có khái niệm humongous object cho object có kích thước vượt ngưỡng theo region. Các array lớn có thể tạo áp lực region và fragmentation khác với nhiều object nhỏ.

Khi allocation rate tổng thể có vẻ vừa phải nhưng GC vẫn gặp khó, hãy xem phân bố kích thước object, array lớn, allocation failure và region occupancy thay vì chỉ xem tổng MiB/s.

## 8. Đo allocation rate trong Java

### 8.1. Đo bằng ThreadMXBean trên HotSpot/OpenJDK

HotSpot cung cấp extension com.sun.management.ThreadMXBean để đọc số byte đã được một thread cấp phát. Đây không phải API portable bắt buộc của mọi JVM, nhưng hữu ích khi cần đo một đoạn workload trên cùng thread.

Ví dụ:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public final class AllocationRateProbe {
    public static void main(String[] args) {
        ThreadMXBean bean =
            (ThreadMXBean) ManagementFactory.getThreadMXBean();

        if (!bean.isThreadAllocatedMemorySupported()) {
            throw new UnsupportedOperationException(
                "Thread allocation measurement is not supported"
            );
        }

        if (!bean.isThreadAllocatedMemoryEnabled()) {
            bean.setThreadAllocatedMemoryEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long beforeBytes = bean.getThreadAllocatedBytes(threadId);
        long startNanos = System.nanoTime();

        runWorkload();

        long elapsedNanos = System.nanoTime() - startNanos;
        long afterBytes = bean.getThreadAllocatedBytes(threadId);

        if (beforeBytes < 0 || afterBytes < beforeBytes || elapsedNanos <= 0) {
            throw new IllegalStateException("Invalid allocation measurement");
        }

        long allocatedBytes = afterBytes - beforeBytes;
        double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
        double mibPerSecond =
            allocatedBytes / (1024.0 * 1024.0) / elapsedSeconds;

        System.out.printf(
            "Allocated: %.2f MiB, rate: %.2f MiB/s%n",
            allocatedBytes / (1024.0 * 1024.0),
            mibPerSecond
        );
    }

    private static void runWorkload() {
        // Gọi workload cần đo tại đây.
    }
}
```

Cách đọc kết quả:

- Lấy counter trước và sau cùng một đoạn workload.
- Dùng System.nanoTime() để đo thời lượng.
- Chia byte tăng thêm cho thời gian thực thi.
- Lặp lại nhiều lần với workload và mức tải đại diện.

Giới hạn:

- API này là extension của JDK, không phải hợp đồng portable cho mọi JVM.
- Đo thread hiện tại không bao gồm allocation của worker thread khác.
- Counter có thể không khả dụng hoặc trả giá trị âm nếu thread không còn hợp lệ/không được hỗ trợ.
- Bật instrumentation và chạy probe có thể có overhead; không dùng kết quả của một microbenchmark nhỏ làm đại diện cho production.
- Allocation đã được JIT loại bỏ sẽ không xuất hiện như một heap allocation thực tế theo cách đo của runtime.

Nếu workload dùng executor hoặc nhiều thread, cần đo các thread liên quan hoặc dùng JFR/profiler hỗ trợ tổng hợp allocation theo thread.

### 8.2. Đo heap usage bằng MemoryMXBean

Java Management API cung cấp snapshot heap usage:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapUsageProbe {
    public static void printHeapUsage() {
        MemoryUsage usage =
            ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.printf(
            "used=%d MiB, committed=%d MiB, max=%d MiB%n",
            toMiB(usage.getUsed()),
            toMiB(usage.getCommitted()),
            toMiB(usage.getMax())
        );
    }

    private static long toMiB(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024L * 1024L);
    }
}
```

getUsed() là heap usage tại thời điểm snapshot, không phải live set chính xác. getCommitted() và getMax() cũng không cho biết bao nhiêu object còn reachable. Hãy kết hợp snapshot này với GC logs và dữ liệu sau collection.

### 8.3. MemoryPoolMXBean và GarbageCollectorMXBean

MemoryPoolMXBean cung cấp usage theo pool/region được JVM công bố. Tên pool và cách phân chia phụ thuộc collector; không hardcode giả định mọi JVM đều có Eden Space, Survivor Space và Old Gen.

GarbageCollectorMXBean cung cấp số lần collection và thời gian collection tích lũy ở mức collector. Có thể lấy chênh lệch giữa hai snapshot để tính tần suất và thời gian GC trong khoảng đo. Các bộ đếm này không tự cho biết allocation rate hoặc live set.

## 9. Dùng GC log để phân biệt churn và retention

### 9.1. Bật GC log

Với JDK 9 trở lên, unified logging có thể được bật như sau:

```bash
java -Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags -jar app.jar
```

Với JDK 8, có thể dùng:

```bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
```

Cú pháp và mức chi tiết phù hợp phụ thuộc phiên bản JDK và collector. GC log có thể cung cấp:

- Thời điểm và loại collection.
- Heap/pool usage trước và sau collection.
- Pause duration.
- Thông tin Eden, Survivor, Old hoặc region tùy collector.
- Tuổi object/survivor và promotion ở mức collector hỗ trợ.
- Concurrent phase, allocation failure hoặc dấu hiệu áp lực bộ nhớ.

### 9.2. Đọc before/after GC

Một dòng log minh họa:

```text
Pause Young: 640M->180M(2048M), 0.025s
```

Có thể đọc khái quát:

- Trước collection, heap đang dùng khoảng 640 MiB.
- Sau collection, heap đang dùng khoảng 180 MiB.
- Dung lượng heap được báo trong ngoặc khoảng 2.048 MiB.
- Pause của collection trong ví dụ khoảng 25 ms.

180 MiB sau collection là chỉ báo về dữ liệu còn lại và trạng thái heap theo collector, không phải phép đo chính xác tuyệt đối của retained object graph. Hãy so sánh các lần GC tương đương trong cùng workload.

### 9.3. Nhận diện allocation churn

Dấu hiệu thường gặp:

- Young collection xảy ra dày.
- Heap used tăng nhanh giữa các collection.
- Heap used sau collection giảm mạnh.
- Mức sau GC ổn định qua nhiều chu kỳ.
- Promotion và old occupancy không tăng bất thường.

Điều này gợi ý nhiều object được tạo rồi chết sớm. Tiếp tục đo allocation theo class, method và thread để tìm nguồn churn.

### 9.4. Nhận diện live set tăng

Dấu hiệu đáng chú ý:

- Heap after-GC tăng qua các chu kỳ có workload tương đương.
- Old-gen/old-region occupancy tăng kéo dài.
- Promotion rate cao hoặc object sống qua nhiều collection.
- GC thu hồi ngày càng ít so với dung lượng heap trước collection.
- Heap tiến sát giới hạn dù traffic không tăng tương ứng.

Đây là dấu hiệu cần điều tra retention, nhưng chưa đủ để kết luận memory leak. Live set có thể tăng hợp lệ do cache warmup, số session, dữ liệu tải vào hoặc workload lớn dần. Cần so sánh ở cùng mức traffic, cùng thời gian warmup và cùng trạng thái nghiệp vụ.

## 10. Dùng JFR và heap dump để tìm nguồn cấp phát và giữ object

### 10.1. Java Flight Recorder

JFR hỗ trợ quan sát allocation theo sự kiện và mẫu. Trên các JDK có hỗ trợ, các event có thể gặp gồm:

- jdk.ObjectAllocationSample: mẫu allocation, hữu ích để tìm class/method tạo nhiều dữ liệu.
- jdk.ObjectAllocationInNewTLAB: sự kiện liên quan allocation làm phát sinh TLAB mới.
- jdk.ObjectAllocationOutsideTLAB: allocation diễn ra ngoài TLAB.
- Các event thread/allocation/GC khác tùy runtime và recording configuration.

Không phải mọi event đều bật mặc định hoặc tồn tại giống nhau ở mọi phiên bản. Allocation sample là dữ liệu lấy mẫu, không phải bản ghi chính xác từng object. Event chi tiết có thể có overhead lớn hơn; kiểm tra event metadata và cấu hình recording của đúng JDK.

Bắt đầu recording:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

Xem tổng quan:

```bash
jfr summary allocation.jfr
```

In allocation sample nếu event có trong recording:

```bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
```

JFR giúp trả lời class hoặc call path nào tạo allocation đáng chú ý. Để đo tổng allocation chính xác, hãy dùng counter phù hợp hoặc profiler có cơ chế đo allocation đã được xác minh; không cộng các sample rồi xem đó là tổng byte chính xác.

### 10.2. Heap histogram

Histogram cho biết số lượng object và tổng shallow size theo class tại thời điểm lấy mẫu. Với HotSpot, có thể dùng:

```bash
jcmd <pid> GC.class_histogram
```

Một histogram có thể cho thấy byte array, String, HashMap node hoặc DTO nào chiếm nhiều object/byte. Histogram không cho biết đầy đủ đường tham chiếu khiến object sống.

Lệnh histogram có thể gây tác động đáng kể tùy heap và tùy chọn. Hãy dùng có kiểm soát trên production và xem hướng dẫn của JDK đang chạy.

### 10.3. Heap dump và dominator tree

Có thể tạo heap dump bằng HotSpot:

```bash
jcmd <pid> GC.heap_dump filename=heap.hprof
```

Heap dump có thể được mở bằng Eclipse MAT hoặc công cụ tương thích để xem:

- Histogram theo class.
- Shallow size và retained size.
- Dominator tree.
- Paths to GC roots.
- Collection, map, queue hoặc object giữ graph lớn.

Heap dump có thể rất lớn, tốn thời gian và làm tăng pause/ảnh hưởng process. Nó cũng có thể chứa password, token, dữ liệu khách hàng và payload nhạy cảm. Hãy kiểm soát quyền truy cập, vị trí lưu và retention. Tạo dump theo quy trình vận hành đã được phê duyệt.

### 10.4. Phân biệt object tạo nhiều với object giữ nhiều

Hai câu hỏi cần công cụ khác nhau:

- Muốn biết **ai tạo object**, dùng JFR allocation event/sample hoặc allocation profiler để xem class, method và thread.
- Muốn biết **ai giữ object**, dùng heap dump, dominator tree và path to GC roots.

Một class có thể xuất hiện rất nhiều trong allocation profile nhưng hầu như không còn trong heap sau GC. Ngược lại, một cache entry có thể được tạo từ lâu, không xuất hiện trong allocation sample gần đây nhưng vẫn giữ hàng GiB.

## 11. Phân tích memory leak và allocation churn

### 11.1. Allocation churn không nhất thiết là leak

Allocation churn xảy ra khi ứng dụng tạo nhiều object tạm thời và GC phải thu hồi chúng liên tục. Heap after-GC có thể ổn định dù allocation rate rất cao.

Ví dụ:

```java
static byte[] buildResponse(byte[] request) {
    byte[] response = new byte[request.length * 2];
    // Điền dữ liệu response.
    return response;
}
```

Nếu response được gửi đi rồi không còn tham chiếu, object có thể được thu hồi. Nhưng nếu mỗi request tạo nhiều bản sao, String và buffer trung gian, allocation rate sẽ tăng dù live set ổn định.

### 11.2. Memory leak là retention ngoài ý muốn

Một memory leak trong Java thường là object không còn cần về mặt nghiệp vụ nhưng vẫn reachable qua một reference chain. Ví dụ:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class RequestRegistry {
    private static final Map<String, RequestContext> REQUESTS =
        new ConcurrentHashMap<>();

    public static void register(String id, RequestContext context) {
        REQUESTS.put(id, context);
    }

    // Nếu không có cơ chế remove/expiry, map có thể tăng mãi.
}
```

Nếu request hoàn tất nhưng entry không bị xóa, registry tiếp tục giữ RequestContext và toàn bộ object graph mà nó tham chiếu. Allocation rate có thể thấp sau giai đoạn đầu, nhưng live set vẫn tăng.

Cách điều tra:

1. So sánh heap after-GC tại các checkpoint có tải tương đương.
2. Chụp heap dump ở thời điểm live set cao.
3. Xem dominator tree để tìm root giữ nhiều retained bytes.
4. Theo paths to GC roots để xác định static field, thread, queue, listener hoặc cache nào giữ object.
5. Kiểm tra lifecycle: entry có được remove, expire, close hoặc deregister không?
6. Xác minh thay đổi sau khi sửa bằng cùng workload và cách đo.

### 11.3. Cache tăng không tự động là leak

Cache có thể làm live set tăng theo thời gian warmup rồi đạt trạng thái ổn định. Cần phân biệt:

- Cache có giới hạn kích thước/weight và eviction.
- Cache có TTL nhưng không đảm bảo dung lượng tối đa.
- Cache unbounded theo số key đầu vào.
- Cache giữ object có kích thước lớn hơn dự kiến.
- Cache giữ classloader hoặc object theo reference chain ngoài ý muốn.

Hãy xem cache size, hit/miss, eviction count, key cardinality và retained size. Nếu live set tăng mãi dưới workload ổn định mà không có giới hạn, cần đánh giá lại chính sách retention.

## 12. Quy trình đo và chẩn đoán có thể lặp lại

Một quy trình thực tế nên tách đo allocation khỏi đo live set:

### Bước 1: Ghi nhận baseline

Thu thập phiên bản JDK, collector, -Xms/-Xmx, container memory limit, số thread, traffic, throughput và latency. Ghi rõ thời gian warmup và workload.

### Bước 2: Đo allocation rate

Dùng ThreadMXBean extension, JFR hoặc allocation profiler. Đo theo khoảng thời gian đủ dài và theo workload đại diện. Nếu ứng dụng đa luồng, phân tích theo thread và tổng thể.

### Bước 3: Đo heap usage và GC behavior

Ghi heap used/committed/max, pool usage, GC count/time và GC log. Đối chiếu heap before/after collection, pause và promotion.

### Bước 4: Ước lượng live set

So sánh heap usage sau những collection tương đương trong điều kiện tải ổn định. Khi cần chính xác hơn về object graph, chụp heap dump và phân tích retained size.

### Bước 5: Phân loại workload

Đặt allocation rate và live set lên hai trục: churn, retention, cả hai cùng cao hay đều thấp. Không kết luận leak chỉ từ allocation rate hoặc RSS.

### Bước 6: Tìm nguồn tạo hoặc giữ

Dùng JFR/allocation profiler để tìm producer của object. Dùng heap dump/dominator/path to GC roots để tìm retention path.

### Bước 7: Thay đổi có mục tiêu

- Với churn: giảm object trung gian, copy, boxing, format/logging không cần thiết; đo lại.
- Với retention: sửa vòng đời cache, queue, listener, ThreadLocal hoặc registry; đặt giới hạn và eviction.
- Với cả hai: kiểm soát producer/consumer, payload và queue; giảm allocation đồng thời giới hạn dữ liệu chờ.
- Với RSS cao nhưng live heap thấp: điều tra native memory, metaspace, direct buffer và thread stack.

### Bước 8: Xác minh sau thay đổi

Chạy cùng workload, cùng thời gian warmup và khoảng đo. So sánh allocation bytes/s, heap after-GC, promotion, GC CPU/pause, retained size, throughput và latency. Một tối ưu chỉ giảm heap used tạm thời nhưng làm tăng CPU hoặc latency có thể không phải cải thiện thực sự.

## 13. Các chỉ số và công cụ cần đọc cùng nhau

| Chỉ số/công cụ | Có thể trả lời | Không tự trả lời được |
|---|---|---|
| Thread allocation bytes | Thread nào cấp phát bao nhiêu byte trong khoảng đo? | Object nào còn sống sau GC? |
| JFR allocation sample | Class/method nào có allocation đáng chú ý? | Tổng allocation chính xác nếu chỉ dùng sample |
| Heap usage MXBean | Heap used/committed/max hiện tại là bao nhiêu? | Live set chính xác |
| GC log | Collection diễn ra khi nào, pause và heap trước/sau ra sao? | Đường tham chiếu giữ object cụ thể |
| MemoryPoolMXBean | Pool/region usage theo runtime | Allocation call path |
| GarbageCollectorMXBean | Số lần và thời gian GC tích lũy | Allocation rate và retention path |
| Heap histogram | Class nào có nhiều object/shallow bytes? | Object nào giữ graph lớn |
| Heap dump + dominator | Object graph nào giữ nhiều retained bytes? | Method nào đã tạo từng object nếu không có allocation trace |
| OS RSS/native memory tools | Process và native memory đang dùng bao nhiêu? | Heap live set chỉ từ RSS |

Đọc các chỉ số theo cùng một timeline giúp phân biệt nguyên nhân. Ví dụ, allocation rate tăng cùng young GC nhưng after-GC ổn định thường gợi churn; after-GC tăng đều và retained size tập trung vào một registry gợi retention.

## 14. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| Allocation 1 GiB nghĩa là heap tăng 1 GiB | Phần lớn object có thể đã chết và được GC thu hồi. |
| Heap used là live set | Heap used còn có thể chứa garbage chưa được thu hồi. |
| Heap committed là lượng object đang sống | Committed là dung lượng heap JVM cam kết, không phải retained object bytes. |
| RSS cao chứng minh Java heap leak | RSS còn gồm native memory, metaspace, stacks, code cache và vùng khác. |
| Allocation rate cao luôn là memory leak | Có thể chỉ là nhiều object ngắn hạn và GC churn. |
| Allocation rate thấp chứng minh không có leak | Một cache hoặc registry có thể giữ object lâu dù ít allocation mới. |
| GC chạy thường xuyên chứng minh heap quá nhỏ | Có thể do allocation rate cao; cần xem survival, pause, live set và throughput. |
| Tăng -Xmx luôn sửa được vấn đề | Tăng heap có thể trì hoãn OOM nhưng không loại bỏ retention leak hoặc queue tăng không giới hạn. |
| Histogram cho biết object nào giữ bộ nhớ | Histogram chủ yếu cho biết count và shallow size; cần dominator/path to GC roots. |
| JFR allocation sample là tổng byte chính xác | Sample là dữ liệu lấy mẫu; phải hiểu event và cách ước lượng. |
| Object pool luôn giảm áp lực GC | Pool có thể kéo dài lifetime, tăng live set và thêm chi phí đồng bộ. |

## 15. Ghi nhớ

Allocation rate là tốc độ ứng dụng tạo object và array mới theo thời gian. Live set là lượng object còn reachable và cần được giữ tại một thời điểm. Một ứng dụng có thể có allocation rate cao nhưng live set thấp nếu object chết nhanh; ngược lại, ứng dụng có thể allocation rate thấp nhưng live set lớn do cache, queue, session hoặc reference chain giữ dữ liệu lâu.

Heap used, committed, max và process RSS là các chỉ số khác nhau. Heap used tại snapshot không đồng nghĩa live set; RSS còn chứa nhiều vùng native ngoài heap. Khi cần hiểu GC, hãy đọc heap before/after collection và xu hướng sau GC trong cùng workload. Khi cần tìm nguồn tạo object, dùng allocation profiling/JFR; khi cần tìm nguyên nhân object còn sống, dùng heap dump, dominator tree và path to GC roots.

Cách điều tra hiệu quả là đo hai trục độc lập: allocation bytes trên giây và retained/live data sau collection. Từ đó xác định vấn đề là allocation churn, retention leak, workload giữ dữ liệu lớn hay áp lực native memory. Chỉ tối ưu sau khi biết object được tạo ở đâu, sống bao lâu và ai đang giữ chúng.
