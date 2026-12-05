# Heap capacity, heap used, committed memory và live set

Khi quan sát bộ nhớ JVM, bốn con số thường xuất hiện cùng nhau là heap capacity, heap used, committed memory và live set. Chúng mô tả các khía cạnh khác nhau của heap. Nếu coi chúng là một đại lượng, đội vận hành có thể kết luận sai rằng ứng dụng bị rò rỉ chỉ vì heap used tăng, hoặc cho rằng ứng dụng còn dư nhiều bộ nhớ trong khi live set đã tiến sát giới hạn heap.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, việc hiểu các số liệu này giúp kiểm soát heap và off-heap, vòng đời đối tượng, áp lực garbage collection (GC), giới hạn container và hiện tượng OutOfMemoryError. Mục tiêu là biết JVM đang dùng bao nhiêu heap, đã cam kết bao nhiêu, còn khả năng mở rộng đến đâu và lượng dữ liệu thực sự được giữ lại sau GC đang thay đổi như thế nào.

## 1. Bốn khái niệm mô tả bốn góc nhìn khác nhau

Một cách đọc cơ bản là:

- **Heap used:** lượng heap đang được sử dụng tại thời điểm lấy mẫu. Giá trị này có thể bao gồm cả đối tượng không còn được tham chiếu nhưng GC chưa thu hồi.
- **Committed memory:** lượng heap JVM đã cam kết và có thể dùng ngay theo quản lý bộ nhớ của JVM.
- **Heap max/capacity:** giới hạn heap tối đa mà JVM có thể sử dụng nếu giá trị này được xác định.
- **Live set:** lượng dữ liệu đối tượng còn sống, tức vẫn có thể truy cập được sau khi GC thu hồi các đối tượng không còn được tham chiếu. Trong vận hành, thường dùng mức heap sau GC làm đại diện gần đúng.

Ba giá trị từ `MemoryUsage` có quan hệ thông thường:

```
used <= committed <= max
```

Quan hệ với `max` chỉ có ý nghĩa khi JVM báo một giá trị max hợp lệ. Theo API `MemoryUsage`, `max = -1` có nghĩa là giới hạn không được xác định. Không nên diễn giải `-1` thành heap vô hạn.

| Đại lượng | Câu hỏi trả lời | Có thay đổi theo thời gian? |
|---|---|---|
| Heap used | Hiện tại heap đang bị chiếm bao nhiêu? | Có; thay đổi theo allocation và GC |
| Committed | JVM đã cam kết bao nhiêu heap để sử dụng? | Có thể tăng hoặc giảm tùy collector và cấu hình |
| Max | Heap có thể tăng tối đa đến đâu? | Thường ổn định theo cấu hình/runtime, nhưng cần đọc giá trị thực tế |
| Live set | Sau khi thu hồi garbage, còn bao nhiêu đối tượng được giữ lại? | Có; phụ thuộc dữ liệu sống, cache, session và trạng thái ứng dụng |

Ví dụ tại một thời điểm:

- Heap used: 5,2 GiB.
- Committed: 8 GiB.
- Max: 10 GiB.
- Mức heap sau GC gần nhất: 3,1 GiB.

Có thể diễn giải rằng JVM đang dùng 5,2 GiB tại thời điểm chụp; trong số đó, một phần có thể là garbage chưa được thu hồi. JVM đã cam kết 8 GiB và có thể mở rộng thêm trong giới hạn tối đa 10 GiB. Sau GC gần nhất, khoảng 3,1 GiB vẫn được giữ lại bởi các đối tượng còn sống. Con số 3,1 GiB là chỉ báo live set gần đúng, không phải phép đo chính xác tuyệt đối cho mọi collector.

## 2. Heap capacity không phải lúc nào cũng là một con số duy nhất

Trong tài liệu và dashboard, từ *heap capacity* đôi khi được dùng để chỉ max heap, đôi khi chỉ committed heap. Cần xác định metric cụ thể trước khi so sánh.

### Initial heap: -Xms

`-Xms` đặt kích thước heap ban đầu mà JVM yêu cầu khi khởi chạy. Nó ảnh hưởng đến mức heap ban đầu được cam kết và cách JVM mở rộng heap trong quá trình chạy.

Ví dụ:

```bash
java -Xms2g -Xmx8g -jar app.jar
```

JVM bắt đầu với heap ban đầu 2 GiB và có thể mở rộng đến giới hạn 8 GiB, theo cách quản lý của collector và runtime.

### Maximum heap: -Xmx

`-Xmx` đặt giới hạn heap tối đa của JVM. Đây là trần cho heap Java, không phải giới hạn tổng bộ nhớ process hoặc container.

Nếu live set và nhu cầu allocation khiến heap cần vượt giới hạn này nhưng không thể thu hồi đủ đối tượng, ứng dụng có thể gặp `OutOfMemoryError: Java heap space`.

### Committed heap

Committed là phần heap JVM đã cam kết để có thể sử dụng. Nó có thể thấp hơn max nếu JVM chưa cần mở rộng đến giới hạn, hoặc thay đổi khi collector điều chỉnh vùng heap đã cam kết.

Committed không đồng nghĩa với lượng RAM vật lý chắc chắn đang resident trong bộ nhớ. Việc reserve, commit và resident của vùng nhớ là các khái niệm khác nhau ở cấp JVM và hệ điều hành. Vì vậy, không nên lấy committed heap làm số đo RSS của process.

### Đọc cấu hình cùng số liệu runtime

Cấu hình `-Xms` và `-Xmx` cho biết ý định ban đầu; metric runtime cho biết JVM thực sự đang báo gì. Container limit, phiên bản JVM, collector và các tùy chọn khác có thể ảnh hưởng đến cấu hình hiệu dụng.

Hãy đọc giá trị runtime thay vì chỉ dựa vào file cấu hình hoặc manifest triển khai. Đặc biệt, khi ứng dụng chạy trong container, cần xác minh JVM có nhận biết giới hạn CPU và memory của container hay không.

## 3. Heap used có thể chứa cả garbage chưa được thu hồi

Một đối tượng trở thành garbage khi không còn đường tham chiếu mạnh từ các GC root, nhưng nó không nhất thiết được thu hồi ngay tại thời điểm không còn sử dụng.

Ví dụ:

1. Request tạo nhiều object trung gian để parse JSON.
2. Request hoàn tất và các object trung gian không còn được tham chiếu.
3. JVM chưa chạy GC để thu hồi chúng.
4. Heap used vẫn phản ánh phần vùng nhớ đã cấp phát cho đến khi GC xử lý.

Vì vậy, heap used tăng trong một khoảng thời gian không tự động chứng minh memory leak. Nó có thể phản ánh allocation bình thường giữa hai chu kỳ GC.

Ngược lại, heap used giảm sau GC cũng không chứng minh ứng dụng không có vấn đề. Nếu một cache giữ dữ liệu không giới hạn, live set sau GC vẫn có thể tăng qua từng chu kỳ. Một rò rỉ thường thể hiện qua xu hướng đối tượng sống hoặc retained heap tăng dần, chứ không chỉ qua một lần heap used cao.

Khi phân tích, hãy quan sát cả:

- Heap used trước GC.
- Heap used sau GC hoặc mức occupancy sau chu kỳ thu gom.
- Tốc độ allocation.
- Tốc độ thu hồi và thời gian GC.
- Xu hướng live set qua nhiều chu kỳ.
- Kích thước và tuổi của các nhóm đối tượng được giữ lại.

## 4. Live set là gì và vì sao cần quan sát?

Live set là tập đối tượng còn có thể truy cập được từ các GC root sau khi garbage đã được thu hồi. Nó có thể bao gồm:

- Singleton và object được giữ trong static field.
- Cache, map và collection dùng chung.
- Session, request đang hoạt động và dữ liệu người dùng đang được giữ.
- Queue chứa task chờ xử lý.
- Object được giữ bởi listener, callback hoặc thread-local.
- Buffer và cấu trúc dữ liệu của framework.
- Object đang được xử lý hoặc được tham chiếu bởi các luồng đang chạy.

Live set không đồng nghĩa với dữ liệu nghiệp vụ hữu ích. Một object vẫn có thể reachable nhưng không còn cần thiết. Ví dụ, cache không có eviction giữ dữ liệu cũ vô thời hạn; về mặt GC, các object đó vẫn sống và thuộc live set dù nghiệp vụ không còn sử dụng.

### Ước lượng live set từ số liệu sau GC

Trong nhiều hệ thống, mức heap used ngay sau một chu kỳ GC phù hợp là một chỉ báo vận hành hữu ích cho live set. Tuy nhiên, cần hiểu giới hạn:

- Collector có thể chạy concurrent, incremental hoặc generational; không phải mọi chu kỳ đều tạo ra một điểm đo tương đương full collection.
- Số liệu có thể được lấy giữa chu kỳ hoặc khi GC chưa hoàn tất.
- Heap có thể có vùng trống, vùng đã commit hoặc cấu trúc vùng riêng của collector.
- Một số collector có thể giữ lại vùng nhớ hoặc trì hoãn việc trả vùng nhớ cho hệ điều hành.

Do đó, hãy so sánh các điểm sau GC tương đương theo cùng collector và cùng loại sự kiện GC. Không ép full GC chỉ để lấy một con số live set trong production.

### Live set và retained heap

Live set trả lời tổng lượng đối tượng còn reachable. Retained heap của một đối tượng hoặc nhóm đối tượng trả lời lượng bộ nhớ có thể được giải phóng nếu loại bỏ tham chiếu giữ chúng.

Ví dụ, một map cache có thể chỉ chiếm 300 MiB trực tiếp nhưng giữ tham chiếu đến hàng nghìn object khác với tổng retained heap 2 GiB. Heap dump và phân tích dominator tree giúp tìm đường tham chiếu đang giữ các đối tượng lớn.

## 5. Đọc các tỷ lệ heap một cách đúng đắn

Có một số tỷ lệ thường dùng:

**Mức sử dụng so với committed**

```
used / committed
```

Tỷ lệ này cho biết phần heap đã commit đang được sử dụng. Nếu gần 100%, JVM có ít vùng trống trong phần đã commit tại thời điểm lấy mẫu. JVM có thể mở rộng committed nếu còn khoảng trống đến max và collector cho phép.

**Mức sử dụng so với max**

```
used / max
```

Tỷ lệ này cho biết mức sử dụng hiện tại so với trần heap. Khi max hợp lệ, đây là một góc nhìn về headroom tối đa còn lại. Nó không cho biết JVM có thể cấp phát ngay toàn bộ phần chênh lệch mà không cần GC hoặc thay đổi committed hay không.

**Mức live set so với max**

```
post-GC used / max
```

Tỷ lệ này giúp đánh giá lượng dữ liệu còn sống so với trần heap. Nếu post-GC occupancy đã cao và tiếp tục tăng, khả năng mở rộng headroom sẽ giảm.

Ví dụ với max 10 GiB:

- Used trước GC: 7 GiB, tương đương 70% max.
- Post-GC used: 3 GiB, tương đương 30% max.
- Committed: 8 GiB, nên committed headroom tại thời điểm đó là khoảng 1 GiB.
- Max headroom so với used là khoảng 3 GiB.

Nếu dashboard chỉ hiển thị used/max, đội vận hành có thể thấy 70% và cho rằng ứng dụng đang gần đầy. Nếu chỉ hiển thị post-GC, họ có thể bỏ qua đỉnh allocation tạm thời. Cần quan sát cả hai cùng thời điểm GC.

Không nên đặt một ngưỡng cảnh báo duy nhất cho mọi ứng dụng. Ngưỡng cần xét collector, độ trễ GC, tốc độ allocation, thời gian mở rộng heap, memory limit của container và SLO của dịch vụ.

## 6. Allocation rate và live set là hai tín hiệu khác nhau

Allocation rate là tốc độ tạo object mới, thường tính bằng byte/giây hoặc MiB/giây. Live set là lượng object còn được giữ lại. Một ứng dụng có thể có allocation rate cao nhưng live set ổn định nếu object có vòng đời ngắn và được GC thu hồi đều đặn.

Ví dụ:

- Một API tạo 1 GiB object tạm mỗi phút, nhưng phần lớn được thu hồi sau request.
- Heap used tăng trong lúc xử lý batch, rồi giảm sau GC.
- Post-GC occupancy giữ quanh 2 GiB trong nhiều giờ.

Đây có thể là workload allocation cao nhưng không có xu hướng retention tăng. Vấn đề cần điều tra khi allocation rate gây GC quá thường xuyên, pause hoặc CPU overhead cao; chưa thể kết luận memory leak chỉ từ allocation rate.

Ngược lại, allocation rate vừa phải nhưng live set tăng đều có thể do cache, collection, listener hoặc queue giữ tham chiếu. Khi đó, giảm allocation tạm thời chưa chắc giải quyết được nguyên nhân.

Một số metric nên ghép cùng nhau:

| Metric | Ý nghĩa | Dùng để phát hiện |
|---|---|---|
| Allocation rate | Tốc độ tạo object | Áp lực cấp phát và GC |
| Heap used | Occupancy tại thời điểm lấy mẫu | Mức sử dụng hiện tại |
| Post-GC occupancy | Occupancy sau sự kiện GC tương đương | Xu hướng dữ liệu được giữ |
| GC frequency | Tần suất GC | Thu gom quá thường xuyên |
| GC pause/time | Thời gian dừng hoặc thời gian CPU cho GC | Ảnh hưởng latency và CPU |
| Promotion rate | Tốc độ object được đưa lên vùng sống lâu hơn | Object tồn tại lâu hoặc vòng đời thế hệ |
| Old-generation occupancy | Mức sử dụng vùng chứa object sống lâu | Áp lực lên vùng heap lâu đời |

Tên và cách tính metric cụ thể thay đổi theo collector và phiên bản JVM. Cần đọc mô tả metric của runtime đang dùng trước khi so sánh giữa các môi trường.

## 7. Young generation, old generation và vòng đời đối tượng

Nhiều collector phân chia heap thành các vùng hoặc thế hệ để tối ưu việc thu hồi object. Trong mô hình generational điển hình:

- Object mới thường được cấp phát ở vùng young generation.
- Object còn sống qua nhiều chu kỳ thu gom có thể được promote sang old generation.
- Object sống lâu như cache, session hoặc cấu trúc dùng chung thường chiếm phần đáng kể của vùng chứa object lâu đời.

Không phải mọi collector đều thể hiện heap theo cùng cách. G1 dùng region và có thể có humongous object; ZGC và Shenandoah có cách tổ chức và metric khác. Vì vậy, young/old là mô hình hữu ích để hiểu vòng đời nhưng không nên giả định mọi collector đều có layout giống nhau.

### Allocation tạm thời

Object tạm được tạo và bỏ tham chiếu nhanh. Chúng có thể làm heap used tăng mạnh giữa các lần GC nhưng không nhất thiết làm live set tăng.

### Object được promote

Object tồn tại qua nhiều lần thu gom có thể chuyển sang vùng quản lý object sống lâu. Nếu promotion rate tăng, hãy kiểm tra thời gian giữ object, cache, queue, session và workload có tạo nhiều object sống lâu hơn không.

### Humongous hoặc object lớn

Với collector có khái niệm vùng đặc biệt cho object lớn, một số allocation lớn có thể gây áp lực vùng heap và tạo phân mảnh hoặc khó bố trí vùng phù hợp. Nếu hệ thống có payload hoặc array lớn, cần xem metric riêng của collector và kiểm tra kích thước object.

## 8. Lấy số liệu heap từ Java Management API

Có thể đọc heap usage qua `MemoryMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

static void printHeapUsage() {
    MemoryUsage heap = ManagementFactory
            .getMemoryMXBean()
            .getHeapMemoryUsage();

    long used = heap.getUsed();
    long committed = heap.getCommitted();
    long max = heap.getMax();

    System.out.printf(
            "heap used=%.1f MiB, committed=%.1f MiB, max=%s%n",
            toMiB(used),
            toMiB(committed),
            max < 0 ? "undefined" : String.format("%.1f MiB", toMiB(max))
    );
}

static double toMiB(long bytes) {
    return bytes / (1024.0 * 1024.0);
}
```

Các giá trị này là snapshot tại thời điểm gọi. Chúng không phải phép đo live set sau GC. Để theo dõi xu hướng, hãy lấy mẫu định kỳ và ghép với sự kiện GC hoặc metric post-GC do collector cung cấp.

Có thể xem các memory pool riêng:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;

static void printHeapPools() {
    for (MemoryPoolMXBean pool :
            ManagementFactory.getMemoryPoolMXBeans()) {
        if (!pool.getType().equals(MemoryType.HEAP)) {
            continue;
        }

        MemoryUsage usage = pool.getUsage();
        if (usage == null) {
            continue;
        }

        System.out.printf(
                "%s: used=%d, committed=%d, max=%d%n",
                pool.getName(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax()
        );
    }
}
```

Tên pool và số lượng pool phụ thuộc collector và phiên bản JVM. Không nên hardcode tên như `PS Eden Space` hoặc `G1 Old Gen` nếu ứng dụng có thể chạy với collector khác.

Để lấy số liệu hữu ích hơn, có thể kết hợp:

- `MemoryMXBean` và `MemoryPoolMXBean` cho heap/pool usage.
- GarbageCollectorMXBean để theo dõi số lần và thời gian GC ở mức tổng quát.
- GC log để xem occupancy trước/sau GC và hành vi collector.
- Java Flight Recorder (JFR) để phân tích allocation, object, GC và thread.
- Heap dump khi cần tìm retained object và đường tham chiếu.

Việc thu thập heap dump hoặc class histogram có thể tạo overhead, dùng dung lượng đĩa và ảnh hưởng đến tiến trình. Hãy chọn thời điểm, giới hạn lưu trữ và cách bảo vệ dữ liệu heap dump phù hợp với môi trường.

## 9. Theo dõi GC mà không làm sai số liệu

GC log giúp nối các điểm heap used với sự kiện thu gom. Với Java hiện đại hỗ trợ unified logging, có thể bật log GC bằng cấu hình tương tự:

```bash
-Xlog:gc*,gc+heap=info
```

Cú pháp và mức chi tiết cần kiểm tra theo phiên bản JVM. Log quá chi tiết có thể tạo lượng log lớn; cần cấu hình rotation và retention.

Khi đọc GC log, hãy tìm:

- Heap occupancy trước và sau sự kiện GC.
- Loại sự kiện GC và vùng heap liên quan.
- Thời gian pause và thời gian chu kỳ concurrent nếu collector có.
- Allocation failure hoặc humongous allocation nếu có.
- Promotion và old-generation occupancy.
- Sự kiện Full GC và nguyên nhân kích hoạt.

Không nên gọi `System.gc()` trong ứng dụng để tạo mốc đo live set định kỳ. JVM có thể bỏ qua yêu cầu hoặc thực hiện một chu kỳ GC gây pause lớn, làm thay đổi hành vi đang cần quan sát. Hãy dựa vào log, JFR và metric của collector.

## 10. Phân biệt heap pressure, leak và thiếu capacity

Ba vấn đề này có thể tạo biểu đồ heap used giống nhau trong một khoảng ngắn, nhưng nguyên nhân và cách xử lý khác nhau.

| Tình trạng | Dấu hiệu thường thấy | Hướng điều tra |
|---|---|---|
| Allocation pressure | Used tăng giữa GC rồi giảm; allocation rate cao; post-GC tương đối ổn định | Tối ưu allocation, giảm object tạm, xem GC cost |
| Live set tăng/rò rỉ retention | Post-GC occupancy tăng dần qua nhiều chu kỳ; object còn reachable tăng | Heap dump, dominator tree, cache, queue, listener, ThreadLocal |
| Thiếu heap capacity | Live set ổn định nhưng đã gần max; workload bình thường vẫn gây GC dày hoặc OOM | Xác minh sizing, dữ liệu cần giữ, giới hạn container và cấu hình heap |
| Spike hợp lệ | Used tăng nhanh theo concurrency rồi giảm sau khi tải hạ/GC | Kiểm tra peak concurrency, buffer/request size và headroom |
| Native/off-heap pressure | Heap ổn định nhưng process/container memory tăng | Direct buffer, metaspace, thread stack, JNI, code cache và native memory |

### Ví dụ 1: Used tăng nhưng live set ổn định

Một batch xử lý nhiều record và tạo object trung gian. Heap used tăng từ 2 GiB lên 6 GiB. Sau GC, occupancy trở về khoảng 2,2 GiB và duy trì ổn định qua nhiều lần chạy.

Đây có thể là allocation burst. Cần xem GC CPU và pause có ảnh hưởng SLO không; không nên kết luận rò rỉ chỉ vì đỉnh used cao.

### Ví dụ 2: Post-GC occupancy tăng đều

Sau mỗi chu kỳ GC, heap occupancy lần lượt là 2,0 GiB, 2,4 GiB, 2,9 GiB và 3,5 GiB dưới tải tương đương. Nếu xu hướng này tiếp tục, cần tìm đối tượng được giữ lại. Các nguồn thường gặp gồm cache thiếu eviction, map lưu dữ liệu theo request, listener không được unregister, queue backlog và ThreadLocal giữ tham chiếu.

### Ví dụ 3: Live set ổn định nhưng gần max

Post-GC occupancy ổn định ở 7,5 GiB trong khi max heap là 8 GiB. Hệ thống có ít khoảng trống cho allocation burst và biến động workload. Nếu GC phải chạy liên tục để duy trì heap, cần xem lại capacity, cấu trúc dữ liệu và cách xử lý tải. Tăng Xmx chỉ hợp lý khi container còn đủ memory cho non-heap/native và có bằng chứng live set đó là dữ liệu cần giữ.

### Ví dụ 4: Heap không tăng nhưng container OOM

Heap used vẫn quanh 3 GiB, trong khi container memory tăng gần limit. Điều này gợi ý áp lực nằm ngoài heap hoặc ở tổng process memory. Kiểm tra direct memory, metaspace, thread stack, native library, memory-mapped file và các vùng nhớ khác. Heap max không đại diện cho tổng bộ nhớ container.

## 11. Heap sizing phải nằm trong ngân sách container

Container memory limit áp dụng cho tổng bộ nhớ process/container theo cơ chế runtime, không chỉ Java heap. Ngân sách tổng có thể gồm:

- Java heap.
- Metaspace và class metadata.
- Code cache.
- Thread stack của platform thread.
- Direct/off-heap buffer.
- Native memory của JVM, GC và thư viện JNI.
- Memory-mapped file và các vùng nhớ khác.
- Thành phần phụ trợ trong cùng container nếu có.

Vì vậy, không nên đặt `-Xmx` bằng toàn bộ container memory limit. Cần dành khoảng trống cho non-heap, native, thread stack, biến động tải và các tiến trình phụ trợ. Tỷ lệ dự phòng phụ thuộc workload, collector, số thread, thư viện native và cấu hình triển khai; hãy đo thay vì dùng một tỷ lệ cố định cho mọi service.

Một cách lập ngân sách:

1. Đo RSS/container memory trong steady-state và peak.
2. Đo heap committed, max và post-GC occupancy.
3. Đo metaspace, direct memory, thread count và native memory khi có công cụ hỗ trợ.
4. Tính headroom đến container limit ở thời điểm peak.
5. Chạy spike và soak test để xem tổng memory có ổn định không.
6. Điều chỉnh Xmx và concurrency dựa trên cả heap lẫn memory container.

Nếu tăng Xmx, ứng dụng có thể trì hoãn OOM do heap nhưng làm giảm headroom dành cho native memory. Khi container chạm memory limit, hệ điều hành hoặc orchestrator có thể kết thúc process trước khi JVM báo `OutOfMemoryError: Java heap space`.

## 12. Chọn cảnh báo dựa trên xu hướng và SLO

Một cảnh báo tốt nên kết hợp tỷ lệ, xu hướng và ảnh hưởng người dùng. Chỉ cảnh báo khi heap used vượt một ngưỡng cố định có thể gây nhiễu vì used dao động theo chu kỳ GC.

Nên kết hợp các tín hiệu:

- Heap used/max và committed/max.
- Post-GC occupancy hoặc old-gen occupancy sau GC tương đương.
- Tốc độ tăng live set trong cửa sổ thời gian.
- Allocation rate và GC overhead.
- Số lần Full GC, pause dài hoặc allocation failure.
- Container memory/RSS so với limit.
- OutOfMemoryError và lỗi cấp phát.
- Request latency, throughput và tỷ lệ lỗi.

Ví dụ, cảnh báo điều tra có thể được kích hoạt khi post-GC occupancy tăng liên tục trong nhiều chu kỳ và đồng thời tiến gần max, hoặc khi GC overhead tăng trong khi p99 latency vi phạm SLO. Ngưỡng cụ thể cần được hiệu chỉnh bằng dữ liệu thực tế.

Đối với hệ thống có tải theo mùa hoặc batch, nên so sánh cùng khung giờ, cùng loại workload và cùng giai đoạn warm-up. Một live set tăng trong lúc batch đang chạy có thể là hợp lệ; điều cần xác minh là nó có giảm hoặc ổn định sau khi batch hoàn tất hay không.

## 13. Quy trình chẩn đoán khi heap tăng

Khi dashboard báo heap tăng, hãy làm theo trình tự:

1. **Xác nhận metric:** dashboard đang hiển thị used, committed, max hay post-GC occupancy? Kiểm tra đơn vị và phạm vi pool.
2. **Đối chiếu thời gian:** xem heap tăng trước, trong hay sau GC; so sánh với traffic, batch và deploy.
3. **Đo allocation:** xác định allocation rate có tăng do workload hoặc code path mới không.
4. **Đọc GC log:** kiểm tra occupancy sau GC, tần suất GC, pause, promotion và collector event.
5. **Kiểm tra live set:** nếu post-GC tăng liên tục, dùng JFR hoặc heap dump để tìm loại object và đường tham chiếu giữ chúng.
6. **Kiểm tra container:** nếu heap ổn định nhưng memory tổng tăng, điều tra off-heap/native.
7. **Đối chiếu SLO:** xem latency, throughput, error và CPU GC có suy giảm không.
8. **Thử nghiệm có kiểm soát:** thay đổi một yếu tố như cache bound, queue capacity, batch size hoặc Xmx rồi đo lại trên cùng workload.

Tránh thay đổi đồng thời Xmx, collector, concurrency và cache size vì sẽ khó xác định nguyên nhân khiến biểu đồ thay đổi. Lưu lại cấu hình, workload và thời điểm thử nghiệm để có thể so sánh.

## 14. Checklist review và vận hành

- [ ] Dashboard phân biệt rõ heap used, committed và max.
- [ ] Metric max không xác định được xử lý đúng, không diễn giải -1 thành vô hạn.
- [ ] Có số liệu sau GC hoặc chỉ báo live set phù hợp với collector.
- [ ] Theo dõi allocation rate cùng với post-GC occupancy.
- [ ] Phân biệt allocation pressure với retained object tăng.
- [ ] Đọc GC log/JFR khi cần giải thích xu hướng heap.
- [ ] Không dùng `System.gc()` như cách đo live set định kỳ.
- [ ] Xmx nằm trong ngân sách tổng memory của container.
- [ ] Có metric off-heap/native, metaspace và thread stack khi cần chẩn đoán process memory.
- [ ] Cảnh báo kết hợp xu hướng heap, GC overhead, container memory và SLO.
- [ ] Heap dump và class histogram được thu thập có kiểm soát.
- [ ] Kiểm thử steady-state, spike và soak để xác minh headroom.

Heap used cho biết mức chiếm dụng tại một thời điểm; committed cho biết phần heap JVM đã cam kết; max cho biết trần heap; live set cho biết lượng dữ liệu còn được giữ sau thu gom. Khi đọc chúng cùng allocation rate, GC và container memory, đội vận hành có thể phân biệt đỉnh cấp phát bình thường, retention tăng, thiếu heap capacity và áp lực bộ nhớ ngoài heap. Đây là cơ sở để đặt Xmx, giới hạn tải và cảnh báo phù hợp với vòng đời thực tế của ứng dụng.

