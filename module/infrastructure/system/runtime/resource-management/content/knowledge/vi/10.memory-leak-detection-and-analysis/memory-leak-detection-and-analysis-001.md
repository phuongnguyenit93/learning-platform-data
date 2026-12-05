# Phân biệt rò rỉ heap với dữ liệu tăng theo tải hợp lệ

## 1. Heap tăng chưa chắc là memory leak

Khi ứng dụng nhận thêm request, xử lý nhiều message hơn hoặc nạp thêm dữ liệu, heap thường tăng. Các object phục vụ request đang chạy, kết quả truy vấn, cache, session, queue và buffer đều cần bộ nhớ. Vì vậy, một biểu đồ heap đi lên trong lúc tải tăng không đủ để kết luận có rò rỉ bộ nhớ.

Điều cần phân biệt là **tăng trưởng có quan hệ hợp lý với tải và có giới hạn** với **object tiếp tục được giữ lại lâu hơn vòng đời dự kiến**. Trường hợp thứ hai là dấu hiệu của heap leak hoặc lỗi quản lý retention.

Ví dụ:

- Một dịch vụ nhận gấp đôi số request đồng thời sẽ cần nhiều request context, DTO và buffer đang hoạt động hơn. Khi tải giảm và request hoàn tất, phần lớn object tạm sẽ trở nên unreachable và được GC thu hồi.
- Một cache được thiết kế để giữ tối đa 50.000 entry có thể tăng dần trong giai đoạn warm-up rồi đạt giới hạn. Đây là tăng trưởng hợp lệ nếu chính sách eviction hoạt động đúng và kích thước entry nằm trong ngân sách.
- Một `static Map` giữ mọi request object, listener không được gỡ hoặc queue không giới hạn có thể giữ object mãi dù công việc đã hoàn tất. Đây là retention không mong muốn và có thể biểu hiện như memory leak.

Rò rỉ heap trong Java thường không có nghĩa object bị mất khỏi GC. Object vẫn reachable qua một đường tham chiếu mạnh, nhưng ứng dụng không còn cần nó. GC làm đúng nhiệm vụ của mình; lỗi nằm ở việc chương trình giữ tham chiếu quá lâu hoặc không có giới hạn phù hợp.

## 2. Hiểu các đại lượng cần quan sát

### 2.1. Heap used, committed và max

- **Heap used:** lượng heap đang được object sử dụng tại thời điểm lấy mẫu.
- **Heap committed:** lượng heap JVM đã cam kết để có thể cấp phát object.
- **Heap max:** giới hạn heap tối đa JVM có thể sử dụng, thường chịu ảnh hưởng của `-Xmx`.

Heap used có thể tăng trong một đợt tải rồi giảm sau GC. Heap committed có thể giữ ở mức cao ngay cả khi used đã giảm, vì JVM có thể giữ vùng nhớ đã cam kết để tái sử dụng. Vì thế, committed không nhất thiết giảm ngay sau khi GC.

Không dùng riêng heap used tại một thời điểm để kết luận leak. Hãy quan sát xu hướng sau các chu kỳ GC tương đương và đối chiếu với tải, allocation rate, số request đang xử lý cùng các giới hạn của JVM/container.

### 2.2. Allocation rate và live set

**Allocation rate** là tốc độ cấp phát object, thường tính bằng MB/s hoặc bytes/request. Nó cho biết ứng dụng tạo dữ liệu nhanh đến đâu.

**Live set** là tập object còn reachable và phải được giữ lại sau khi GC xử lý các object không còn dùng. Trong thực tế, có thể ước lượng xu hướng live set bằng heap occupancy sau các chu kỳ thu gom tương đương, nhưng số đo cụ thể phụ thuộc collector và thời điểm lấy mẫu.

Hai tình huống có thể tạo biểu đồ heap giống nhau trong thời gian ngắn:

1. Allocation rate tăng vì traffic tăng, nhưng live set sau GC ổn định khi tải ổn định.
2. Object được giữ lại sau mỗi request, làm live set tăng dần dù traffic và workload không đổi.

Để phân biệt, cần đo cả tốc độ cấp phát và lượng object còn sống sau GC. Nếu allocation rate cao nhưng live set ổn định, vấn đề có thể là object churn và GC overhead chứ không phải leak. Nếu live set tăng liên tục trong cùng điều kiện tải, cần điều tra object retention.

### 2.3. Heap leak, memory bloat và backlog

Các khái niệm liên quan nhưng không hoàn toàn giống nhau:

| Hiện tượng | Đặc điểm | Cách nhận diện ban đầu |
|---|---|---|
| Heap leak | Object không còn cần thiết nhưng vẫn reachable và được giữ lâu dài | Live set sau GC tăng theo thời gian dưới workload ổn định; tìm đường tham chiếu giữ object |
| Memory bloat | Dữ liệu được giữ có chủ đích nhưng quá lớn hoặc chính sách giới hạn chưa phù hợp | Cache, session hoặc cấu trúc dữ liệu lớn hơn ngân sách; kiểm tra sizing và eviction |
| Backlog tăng | Công việc đến nhanh hơn tốc độ xử lý, nên queue giữ thêm message/task | Queue depth và số task pending tăng cùng arrival rate; kiểm tra năng lực xử lý và backpressure |
| Working set tăng theo tải | Nhiều request hoặc tác vụ đang chạy đồng thời nên cần thêm object tạm | Heap tăng cùng in-flight work rồi giảm khi tải hạ và công việc hoàn tất |
| Tăng trưởng dữ liệu nghiệp vụ | Ứng dụng chủ động lưu thêm dữ liệu lâu dài theo lượng người dùng hoặc lịch sử | Dung lượng tăng theo số bản ghi/tài khoản và có chính sách lưu trữ rõ ràng |

Backlog hoặc memory bloat vẫn có thể làm cạn heap và cần xử lý, dù không phải leak theo nghĩa object bị giữ ngoài ý muốn. Phân loại đúng giúp chọn biện pháp phù hợp: tăng năng lực hoặc backpressure cho backlog, eviction và quota cho cache, retention policy cho dữ liệu nghiệp vụ, sửa tham chiếu cho leak.

## 3. Mẫu hình tăng trưởng hợp lệ và mẫu hình đáng nghi

### 3.1. Tăng theo tải rồi đạt trạng thái ổn định

Một ứng dụng có thể tăng heap trong giai đoạn warm-up vì cache được nạp, class được load và connection pool được tạo. Khi cache đạt giới hạn, số connection ổn định và traffic không đổi, heap sau GC thường dao động quanh một mức tương đối ổn định.

Khi tải tăng, working set có thể tăng theo số request đồng thời. Nếu tải trở lại mức cũ và công việc hoàn tất, object tạm sẽ dần được thu hồi. Đây là hành vi có thể dự đoán nếu mức sử dụng nằm trong ngân sách.

### 3.2. Tăng liên tục dù tải không đổi

Một dấu hiệu đáng nghi là heap occupancy sau các chu kỳ GC tương đương tăng dần trong khi:

- Request rate và request mix gần như giữ nguyên.
- Số request đang xử lý, queue depth và số session không tăng tương ứng.
- Cache đã đạt giới hạn hoặc không có lý do hợp lệ để tiếp tục tăng.
- Thời gian chạy kéo dài làm số object được giữ lại tiếp tục tích lũy.

Ví dụ, sau warm-up, heap used sau GC lần lượt là 600 MiB, 720 MiB, 850 MiB và 1.000 MiB qua các cửa sổ đo có cùng tải. Nếu không có thay đổi về dataset, cache policy hoặc số request in-flight, cần kiểm tra object nào đang tăng và ai đang giữ chúng.

Các con số trên chỉ minh họa mẫu hình. Không kết luận từ một vài điểm đo đơn lẻ; hãy dùng cửa sổ đủ dài, tải ổn định và xác nhận các chu kỳ GC có thể so sánh.

### 3.3. Tải giảm nhưng heap không giảm ngay

Sau khi tải giảm, heap used không nhất thiết lập tức giảm về mức ban đầu. GC không chạy theo một lịch cố định để thu gom ngay mọi object không còn reachable. JVM cũng có thể giữ heap committed để tái sử dụng. Một số cache hợp lệ có thể tiếp tục giữ dữ liệu cho request sau.

Điều cần quan sát là xu hướng sau các chu kỳ GC và hành vi qua nhiều lần tăng/giảm tải. Nếu live set quay về một plateau ổn định, đó có thể là working set hoặc cache hợp lệ. Nếu mỗi chu kỳ tải để lại thêm object và plateau tiếp theo cao hơn liên tục, cần điều tra retention.

## 4. Các nguồn tăng bộ nhớ hợp lệ cần loại trừ

### 4.1. Request và task đang hoạt động

Mỗi request có thể tạo request context, parsed payload, response buffer, DTO và dữ liệu trung gian. Khi concurrency tăng, số object tồn tại đồng thời cũng tăng. Tác vụ nền có thể tiếp tục sau khi request trả response và giữ dữ liệu riêng của nó.

Hãy đối chiếu heap với:

- Số request in-flight và số task đang chạy.
- Kích thước payload trung bình và phân phối kích thước.
- Queue depth, task pending và thời gian chờ.
- Thời gian xử lý request/task và số operation đồng thời.

Nếu số object tăng tỷ lệ với concurrency và giảm khi công việc hoàn tất, đó có thể là working set. Nếu task đã kết thúc nhưng object vẫn được giữ bởi registry, callback hoặc collection dùng chung, đó là vấn đề retention cần điều tra.

### 4.2. Cache và dữ liệu được giữ có chủ đích

Cache có thể tăng trong warm-up rồi ổn định. Cần biết rõ:

- Cache có giới hạn số entry, weight hoặc dung lượng không?
- Entry có TTL hoặc chính sách eviction không?
- Key/value có kích thước biến thiên không?
- Cache có giữ object graph lớn hơn dự kiến không?
- Cache có metric hit, miss, eviction và estimated size không?

Giới hạn theo số entry chưa chắc giới hạn được dung lượng nếu mỗi entry có kích thước rất khác nhau. Với dữ liệu lớn, nên dùng maximum weight/size dựa trên ước lượng dung lượng và có headroom cho overhead của object.

Cache không giới hạn có thể là memory bloat hoặc lỗi quản lý retention. Dù dữ liệu được giữ vì mục đích hiệu năng, ứng dụng vẫn cần quota và chính sách eviction để không chiếm hết heap.

### 4.3. Session, listener và registry

Session hợp lệ có thể tồn tại lâu hơn request. Listener, callback và registry cũng có thể giữ object trong suốt thời gian đăng ký. Cần phân biệt thời gian sống dự kiến với thời gian sống thực tế:

- Session có timeout idle và giới hạn số session không?
- Listener có được gỡ khi component dừng hoặc subscriber hủy đăng ký không?
- Registry có xóa entry khi client disconnect hoặc task kết thúc không?
- `ThreadLocal` có được `remove()` khi worker thread tái sử dụng không?

Một listener quên unregister hoặc một `ThreadLocal` giữ request context trên thread pool có thể giữ cả đồ thị object lớn sau khi request kết thúc.

### 4.4. Queue và dữ liệu đang chờ

Queue tăng khi tốc độ đến lớn hơn tốc độ xử lý. Nếu tải chỉ tăng trong thời gian ngắn, queue có thể tăng rồi giảm khi hệ thống xử lý hết backlog. Nếu tốc độ đến cao hơn năng lực xử lý trong thời gian dài, queue tiếp tục tăng và heap có thể cạn.

Queue không giới hạn là rủi ro ngay cả khi không có heap leak. Hãy giới hạn số phần tử hoặc tổng dung lượng payload, đặt backpressure và có chính sách từ chối hoặc trì hoãn công việc. Đo cả queue depth và bytes pending; số phần tử giống nhau có thể chiếm bộ nhớ rất khác nhau.

## 5. Thiết lập baseline để chẩn đoán

Trước khi lấy heap dump, cần tạo baseline có thể so sánh. Nếu không có baseline, khó biết heap tăng là do workload, warm-up, cache hay leak.

Quy trình:

1. Ghi lại JDK, JVM flags, `-Xms`, `-Xmx`, collector và giới hạn memory container.
2. Ghi request rate, request mix, concurrency, payload size, queue depth và cache size.
3. Khởi động ứng dụng và cho warm-up đến khi class loading, JIT, connection pool và cache đạt trạng thái phù hợp.
4. Chạy workload ổn định trong một khoảng thời gian xác định.
5. Thu thập heap used/committed, allocation rate, GC count/pause và live-set proxy sau các chu kỳ GC tương đương.
6. Lặp lại ở các mức tải khác nhau, đồng thời ghi thời điểm tăng/giảm tải.
7. So sánh plateau sau warm-up và sau khi tải giảm.

Nên đo ít nhất ba trạng thái: tải thấp ổn định, tải mục tiêu ổn định và tải cao có kiểm soát. Nếu heap tăng tương ứng với concurrency rồi trở lại plateau cũ, điều đó hỗ trợ giả thuyết working set. Nếu plateau tăng qua từng cửa sổ dù tải giống nhau, cần phân tích heap dump.

## 6. Dùng GC log và metrics để xác định xu hướng

GC log cho biết loại collection, thời gian pause, heap trước/sau và một số thông tin về chu kỳ thu gom. Với JDK hiện đại, có thể bật unified logging bằng tùy chọn tương tự:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
```

Định dạng và tag phụ thuộc JDK/collector; cần xác minh với runtime thực tế và cấu hình rotation để tránh log chiếm đĩa.

Metrics nên theo dõi cùng một trục thời gian:

| Nhóm | Metrics | Ý nghĩa |
|---|---|---|
| Heap | Used, committed, max; occupancy sau GC | Xem heap tăng do object tạm hay live set tăng |
| Allocation | Bytes/s, bytes/request | Phát hiện object churn hoặc workload thay đổi |
| GC | Collection count, pause, concurrent cycle | Biết GC có theo kịp allocation không |
| Load | Request rate, in-flight, payload size | Liên hệ bộ nhớ với tải thực tế |
| Queue | Depth, pending bytes, wait time | Phát hiện backlog giữ object |
| Cache/session | Entry count, weight, eviction, active session | Xác định tăng trưởng có giới hạn không |
| Container | RSS/working set, cgroup memory, OOM event | Phát hiện native memory hoặc footprint ngoài heap |

Nếu heap occupancy sau GC tăng nhưng allocation rate ổn định, khả năng object retention tăng đáng chú ý. Nếu allocation rate tăng mạnh trong khi live set ổn định, có thể vấn đề chính là allocation churn. Nếu heap ổn định nhưng RSS tăng, hãy điều tra direct/native memory, thread stack, metaspace và memory mapping thay vì kết luận heap leak.

## 7. Phân tích heap dump

### 7.1. Khi nào nên chụp heap dump?

Heap dump hữu ích khi metrics cho thấy live set tăng bất thường hoặc cần xác định object nào chiếm phần lớn heap. Một cách tiếp cận hiệu quả là chụp hai dump ở hai thời điểm có cùng workload và so sánh histogram/retained heap.

Trước khi chụp:

- Xác định PID và đúng instance đang gặp vấn đề.
- Kiểm tra dung lượng đĩa và nơi lưu file.
- Đánh giá tác động pause và dung lượng dump; heap dump có thể tạo file rất lớn và ảnh hưởng latency.
- Bảo vệ file dump vì nó có thể chứa token, thông tin cá nhân, payload, session và dữ liệu nhạy cảm.
- Ưu tiên môi trường staging hoặc một instance canary nếu có thể tái hiện vấn đề.

Với HotSpot, có thể dùng:

```bash
jcmd 24680 GC.heap_dump /var/tmp/heap-before.hprof
```

Thay PID và đường dẫn theo môi trường thực tế. Lệnh heap dump mặc định có thể yêu cầu full GC trước khi ghi dump; tùy chọn `-all` có thể thay đổi việc bao gồm cả object unreachable. Hành vi và option cần được kiểm tra theo phiên bản JDK. Đây là thao tác có thể gây pause lớn, không nên chạy lặp lại tùy tiện trên production.

### 7.2. Histogram lớp

Class histogram cho biết số lượng instance và tổng dung lượng theo lớp. Ví dụ:

```bash
jcmd 24680 GC.class_histogram
```

Đây cũng là thao tác có thể có impact cao và, tùy option/JDK, có thể yêu cầu full GC. Kiểm tra help của đúng JVM và cân nhắc pause trước khi chạy trên production. Histogram giúp phát hiện loại object tăng nhanh như `byte[]`, `char[]`, `String`, `HashMap$Node`, DTO hoặc entry của cache. Tuy nhiên, histogram không chỉ ra ai đang giữ object. Một lớp có số instance lớn có thể là dữ liệu hợp lệ của workload.

So sánh histogram ở hai thời điểm cùng tải. Tìm lớp có delta instance/bytes lớn nhất, sau đó dùng heap dump và dominator tree để truy ngược chủ sở hữu.

### 7.3. Dominator tree và retained heap

Trong Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

1. Mở heap dump và xem histogram theo class.
2. Chạy dominator tree để tìm object giữ phần lớn heap phía dưới nó.
3. Kiểm tra retained heap của các object/container lớn.
4. Mở đường dẫn tới GC roots để tìm tham chiếu mạnh giữ object.
5. So sánh object graph với thiết kế ownership và vòng đời nghiệp vụ.

**Shallow heap** là dung lượng bản thân object, không tính các object mà nó tham chiếu. **Retained heap** là lượng bộ nhớ có thể được thu hồi nếu object đó và phần object chỉ còn được giữ thông qua nó không còn reachable. Một `HashMap` có shallow heap nhỏ nhưng retained heap rất lớn nếu nó giữ hàng trăm nghìn entry và payload.

Dominator không tự chứng minh leak. Nó chỉ cho biết object nào chi phối khả năng giữ lại một vùng heap. Cần xác minh object đó có còn hợp lệ theo nghiệp vụ, cache policy và vòng đời hay không.

### 7.4. Path to GC roots

Path to GC roots cho biết vì sao object vẫn reachable. Các đường tham chiếu thường gặp:

- Static field giữ cache hoặc registry.
- Thread đang sống giữ `ThreadLocal` hoặc context trong stack.
- Queue hoặc collection dùng chung giữ task/message đã lỗi thời.
- Listener, callback hoặc future giữ subscriber và object graph.
- Session hoặc map giữ dữ liệu sau khi người dùng đã hết phiên.
- ClassLoader giữ class và static state sau khi module/redeployment kết thúc.

Khi tìm thấy đường tham chiếu, hãy xác định thành phần nào tạo tham chiếu, thời điểm đáng lẽ phải xóa và ai chịu trách nhiệm cleanup. Sửa đúng ownership/lifecycle thường bền vững hơn việc chỉ tăng heap.

## 8. So sánh hai heap dump đúng cách

Để phân biệt tăng trưởng hợp lệ với leak, hai dump nên được lấy trong điều kiện tương đương:

- Cùng build, cấu hình JVM và collector.
- Cùng mức request rate, request mix và concurrency.
- Cache đã warm-up ở cả hai lần.
- Cùng trạng thái queue, session và dataset nếu có thể.
- Cùng thời điểm tương đối sau một loại GC cycle phù hợp.

So sánh histogram để xem lớp nào tăng instance/bytes. Sau đó so sánh dominator tree và retained heap để xem object giữ dữ liệu có thay đổi không.

Ví dụ giả định:

| Lớp | Dump A | Dump B | Diễn giải ban đầu |
|---|---:|---:|---|
| `RequestContext` | 8.000 | 8.200 | Có thể tương ứng concurrency tương đương |
| `byte[]` | 120.000 | 122.000 | Tăng nhẹ, cần xét kích thước và chủ sở hữu |
| `CacheEntry` | 40.000 | 40.100 | Gần plateau, phù hợp cache có giới hạn |
| `ListenerRegistration` | 2.000 | 18.000 | Tăng mạnh; cần kiểm tra unregister và GC roots |

Nếu `ListenerRegistration` tăng sau mỗi chu kỳ tải trong khi số subscriber hoạt động không đổi, đó là ứng viên leak. Mở path to GC roots để xem registry nào đang giữ registration. Nếu số listener tăng đúng theo số subscriber hợp lệ và giảm khi subscriber đóng, tăng trưởng đó có thể là hợp lệ.

Không chỉ so sánh số lượng instance. Kích thước payload có thể thay đổi; một số ít object lớn có thể chiếm nhiều heap hơn hàng nghìn object nhỏ. Xem cả shallow/retained heap, kích thước backing array và quan hệ tham chiếu.

## 9. Các nguyên nhân heap leak phổ biến

### 9.1. Static collection không có giới hạn

Một collection tĩnh có thể sống cùng ClassLoader và giữ mọi object được thêm vào. Nếu không có eviction hoặc xóa entry, dữ liệu tăng theo thời gian:

```java
final class RequestRegistry {
    private static final Map<String, RequestContext> ALL_REQUESTS =
            new ConcurrentHashMap<>();

    static void register(String id, RequestContext context) {
        ALL_REQUESTS.put(id, context);
    }
}
```

Ví dụ trên thiếu thao tác unregister khi request hoàn tất. Nếu `RequestContext` giữ payload, user data hoặc buffer, toàn bộ object graph có thể tồn tại lâu hơn request.

Giải pháp là xác định rõ mục đích registry, xóa entry theo lifecycle, đặt giới hạn và chỉ giữ dữ liệu tối thiểu cần thiết. Không lưu request object đầy đủ nếu chỉ cần trạng thái hoặc ID.

### 9.2. Listener và callback không được gỡ

Một event source giữ listener; listener giữ service hoặc object graph; object graph tiếp tục sống dù màn hình, session hoặc component đã kết thúc. Cần cung cấp API đăng ký/hủy đăng ký rõ ràng và gọi unsubscribe trong `close()` hoặc lifecycle tương ứng.

Với callback bất đồng bộ, kiểm tra cả future hoàn tất, cancellation và các callback đã được đăng ký nhưng không còn cần thiết.

### 9.3. ThreadLocal trên worker thread

Thread pool tái sử dụng thread trong thời gian dài. Nếu code đặt request context vào `ThreadLocal` mà không gọi `remove()` trong `finally`, worker thread có thể giữ context của request cũ sau khi xử lý xong.

```java
try {
    CURRENT_CONTEXT.set(context);
    handleRequest();
} finally {
    CURRENT_CONTEXT.remove();
}
```

`remove()` nên được gọi trong mọi đường kết thúc, bao gồm exception và cancellation. Cần đặc biệt cẩn trọng khi dùng thư viện tạo ThreadLocal nội bộ hoặc truyền context qua executor.

### 9.4. Queue và task bị giữ lại

Task có thể giữ payload, closure và request context. Nếu executor có queue không giới hạn hoặc task bị treo do dependency, heap tăng theo backlog. Hãy đặt queue capacity, timeout, cancellation và chính sách từ chối; đo cả số task lẫn tổng bytes pending.

### 9.5. ClassLoader và redeployment

Trong ứng dụng có hot redeploy, static reference, thread, ThreadLocal, JDBC driver hoặc listener có thể giữ ClassLoader cũ. Khi ClassLoader không được thu hồi, toàn bộ class metadata và object liên quan có thể còn reachable. Cần đóng executor, unregister listener/driver và xóa thread context class loader nếu thành phần sở hữu yêu cầu.

## 10. Quy trình điều tra từ triệu chứng đến nguyên nhân

1. **Xác nhận triệu chứng:** heap used, occupancy sau GC, RSS, OOM event và thời điểm bắt đầu tăng.
2. **Đối chiếu tải:** request rate, concurrency, payload, queue, cache, session và deployment.
3. **Ổn định workload:** chạy một mức tải cố định đủ lâu để quan sát plateau.
4. **Thu thập baseline:** GC log, allocation rate, class histogram và metrics theo thời gian.
5. **Chụp heap dump:** lấy hai dump ở các thời điểm tương đương nếu cần phân tích retention.
6. **Tìm lớp tăng:** so sánh histogram và retained heap để xác định nhóm object nổi bật.
7. **Truy đường giữ:** dùng dominator tree và path to GC roots để tìm owner.
8. **Xác minh nghiệp vụ:** hỏi object còn cần tồn tại không, thời gian sống dự kiến là bao lâu và giới hạn ở đâu.
9. **Sửa nguyên nhân:** unregister, remove, eviction, bound queue, rút ngắn retention hoặc sửa lifecycle.
10. **Kiểm chứng:** chạy lại cùng workload, quan sát live set sau GC và xác nhận không còn xu hướng tăng không giới hạn.

Nếu heap dump không giải thích được RSS tăng, chuyển sang điều tra direct/native memory, metaspace, thread stack, memory mapping và thư viện native. Heap dump chỉ mô tả Java heap; nó không bao gồm toàn bộ native allocation.

## 11. Khắc phục mà không che giấu vấn đề

Các biện pháp thường dùng:

- Xóa tham chiếu khi request/task/session kết thúc.
- Unregister listener và callback trong lifecycle shutdown.
- Gọi `ThreadLocal.remove()` trong `finally` trên worker thread.
- Đặt giới hạn cache theo entry hoặc weight, TTL và eviction policy.
- Giới hạn queue theo số phần tử và tổng dung lượng payload.
- Đặt timeout và cancellation cho task bị chờ lâu.
- Tránh lưu toàn bộ request/response object trong registry nếu chỉ cần metadata nhỏ.
- Dùng weak reference chỉ khi semantics thật sự phù hợp; không dùng weak reference để thay thế ownership hoặc eviction rõ ràng.
- Giới hạn số session và thời gian lưu dữ liệu theo yêu cầu nghiệp vụ.

Tăng `-Xmx` có thể tạo thêm thời gian để điều tra hoặc giảm áp lực tạm thời, nhưng không sửa được đường tham chiếu giữ object vô hạn. Nếu nguyên nhân là backlog, tăng heap mà không giới hạn tải có thể chỉ cho phép queue tích lũy lâu hơn.

## 12. Kiểm chứng sau khi sửa

Sau khi thay đổi, chạy lại cùng workload và so sánh:

- Heap occupancy sau GC trước và sau.
- Số instance và retained heap của lớp nghi ngờ.
- Allocation rate và GC frequency.
- Cache entry/weight, queue depth và pending bytes.
- Số listener/session/task sau khi hoàn tất workload.
- RSS/cgroup memory nếu có ảnh hưởng native.

Một bản sửa tốt thường cho thấy object liên quan được thu hồi hoặc đạt giới hạn dự kiến; live set sau GC ổn định ở cùng tải; cache/queue không vượt ngân sách; latency và error rate vẫn đáp ứng yêu cầu.

Kiểm thử thêm tình huống exception, timeout, cancellation, client disconnect và shutdown để chắc chắn mọi đường kết thúc đều dọn tham chiếu. Một leak chỉ xuất hiện khi task lỗi hoặc người dùng ngắt kết nối có thể không lộ ra trong bài tải thành công thông thường.

## 13. Những sai lầm thường gặp

- **Kết luận leak từ heap tăng khi traffic tăng:** working set tăng là bình thường. Chuẩn hóa theo tải và quan sát sau GC.
- **Coi heap committed không giảm là leak:** JVM có thể giữ vùng đã cam kết để tái sử dụng. Xem heap used và live set.
- **Chỉ nhìn allocation rate:** allocation cao có thể là object churn. Xem cả live set sau GC.
- **Chỉ nhìn histogram:** histogram không cho biết ai giữ object. Dùng dominator tree và path to GC roots.
- **Gọi mọi backlog là leak:** backlog có thể do năng lực xử lý thấp hơn tốc độ đến. Đo arrival rate, service rate và queue bytes.
- **Tăng heap để chữa retention:** chỉ trì hoãn OOM. Tìm đường tham chiếu và giới hạn dữ liệu.
- **Chụp heap dump liên tục trên production:** dump có thể pause JVM và chứa dữ liệu nhạy cảm. Đánh giá tác động, dung lượng và quyền truy cập.
- **Dùng WeakReference thay cho cache policy:** hành vi thu hồi không xác định và không kiểm soát được dung lượng. Dùng cache có giới hạn rõ ràng.
- **Bỏ qua native memory:** heap ổn định không có nghĩa RSS ổn định. Dùng BufferPoolMXBean, Native Memory Tracking và metrics hệ điều hành khi phù hợp.

## 14. Checklist phân biệt leak với tăng trưởng hợp lệ

- Heap tăng có đi cùng request rate, concurrency hoặc payload size không?
- Sau warm-up và các chu kỳ GC tương đương, live set có đạt plateau không?
- Khi tải giảm, object tạm có được thu hồi sau các chu kỳ GC tiếp theo không?
- Cache, session, listener và registry có giới hạn hoặc lifecycle rõ ràng không?
- Queue có tăng vì arrival rate vượt service rate không?
- Allocation rate tăng nhưng live set ổn định, hay cả hai cùng tăng?
- Lớp nào tăng instance và retained heap qua hai dump tương đương?
- Dominator tree/path to GC roots chỉ ra thành phần nào giữ object?
- Object còn hợp lệ theo nghiệp vụ hay đã quá thời gian sống dự kiến?
- Sau khi sửa, live set và số object nghi ngờ có ổn định dưới cùng workload không?
- RSS tăng có đến từ direct/native memory thay vì heap không?

## 15. Kết luận

Heap tăng theo tải có thể là hành vi bình thường khi request, task, cache hoặc working set tăng. Dấu hiệu đáng nghi của heap leak là object tiếp tục được giữ lại ngoài vòng đời cần thiết, khiến live set sau GC tăng dần trong điều kiện workload tương đương và không đạt plateau hợp lý.

Hãy kết hợp metrics tải, allocation rate, GC log, heap occupancy sau GC và hai heap dump có điều kiện tương đương. Histogram giúp tìm lớp tăng, dominator tree cho biết object giữ phần heap lớn và path to GC roots chỉ ra đường tham chiếu. Khi xác định được owner và vòng đời, sửa việc unregister/remove/eviction hoặc giới hạn queue sẽ giải quyết nguyên nhân. Tăng heap chỉ nên là biện pháp tạm thời có kiểm soát, không thay thế việc sửa retention.
