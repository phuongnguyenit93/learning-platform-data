# Đối tượng tồn tại ngắn, đối tượng sống lâu và áp lực lên GC

Trong một ứng dụng Java, object được tạo liên tục: request tạo DTO, parser tạo token, vòng lặp tạo iterator, serializer tạo buffer và framework tạo wrapper. Phần lớn object tạm thời có thể trở nên không còn reachable rất nhanh. Một số object khác được giữ trong cache, session, queue hoặc registry và sống qua nhiều chu kỳ garbage collection (GC).

GC được thiết kế để xử lý các kiểu vòng đời này, đặc biệt thông qua giả thuyết generational: nhiều object chết trẻ, còn một phần nhỏ sống lâu. Tuy nhiên, **object tồn tại ngắn không đồng nghĩa không gây chi phí**, và **object sống lâu không tự động là memory leak**. Để hiểu áp lực GC, cần phân biệt tốc độ cấp phát (allocation rate), lượng dữ liệu còn sống (live set), lượng heap bị giữ lại (retained heap), tỷ lệ promotion và chi phí quét/di chuyển object.

## 1. Vòng đời object và hai nhóm thời gian sống

### 1.1 Object tồn tại ngắn

Object tồn tại ngắn thường chỉ phục vụ một thao tác hoặc một giai đoạn nhỏ trong request:

- DTO tạm dùng để chuyển dữ liệu giữa các lớp.
- String, builder, token và buffer trung gian khi parse hoặc serialize.
- Iterator, lambda capture, wrapper và collection tạm.
- Kết quả tính toán chỉ được dùng trong một method.
- Object request-scoped được giải phóng tham chiếu sau khi request hoàn tất.

Ví dụ:

```java
Response handle(Request request) {
    ParsedInput parsed = parser.parse(request.body());
    ValidationResult validation = validator.validate(parsed);
    return renderer.render(validation);
}
```

`ParsedInput` và `ValidationResult` có thể chỉ cần trong thời gian xử lý request. Khi các frame kết thúc và không còn reference nào giữ chúng, chúng trở thành ứng viên để GC thu hồi. Thời điểm thu hồi thực tế do collector quyết định; JVM không nhất thiết thu hồi ngay sau khi method trả về.

### 1.2 Object sống lâu

Object sống lâu thường được giữ bởi thành phần có vòng đời dài hơn request hoặc task:

- Singleton, application context hoặc service registry.
- Cache, session store và dữ liệu cấu hình.
- Connection pool, thread pool và queue.
- Metadata, schema, template hoặc cấu trúc được tái sử dụng.
- Listener, callback, scheduled task và ThreadLocal.

Object sống lâu có thể hoàn toàn hợp lệ nếu số lượng và kích thước được kiểm soát. Ví dụ, cache có giới hạn dung lượng và eviction policy là một cách giữ object lâu có chủ đích. Vấn đề xuất hiện khi object được giữ ngoài dự kiến, tăng không giới hạn hoặc giữ theo cả một đồ thị object lớn.

### 1.3 Vòng đời không phải thuộc tính cố định của class

Một class không tự quyết định object của nó sống ngắn hay sống lâu. Cùng một kiểu `User`, một instance có thể chỉ tồn tại trong một request, instance khác có thể được giữ trong session nhiều giờ. Thời gian sống phụ thuộc đường tham chiếu reachable từ GC roots, không chỉ phụ thuộc tên class hoặc nơi gọi `new`.

```mermaid
flowchart TD
    A[Object được cấp phát] --> B{Còn reachable?}
    B -- Không --> C[Ứng viên thu gom]
    C --> D[GC thu hồi ở chu kỳ phù hợp]
    B -- Có --> E[Tiếp tục sống]
    E --> F{Reference được giải phóng?}
    F -- Có --> C
    F -- Không --> E
```

Object không còn reachable có thể được thu gom, nhưng GC không cam kết thời điểm chính xác. Nếu object còn reachable từ stack, static field, JNI handle hoặc một GC root khác, GC phải giữ nó.

## 2. Các đại lượng cần phân biệt khi nói về GC pressure

### 2.1 Allocation rate

**Allocation rate** là lượng bộ nhớ object được cấp phát trong một đơn vị thời gian, thường biểu diễn bằng MB/s hoặc GB/s. Đây là tổng lượng cấp phát, không phải lượng heap đang được sử dụng tại một thời điểm.

Ví dụ, một service có thể cấp phát 500 MB object trong một phút nhưng phần lớn object chết sau vài mili giây. Heap sau mỗi young GC vẫn có thể nhỏ. Ngược lại, service khác chỉ cấp phát 30 MB trong một phút nhưng giữ dần tất cả object trong static cache, làm live set tăng liên tục.

Allocation rate cao có thể gây:

- TLAB refill thường xuyên và tăng công việc cấp phát.
- Young GC xảy ra dày hơn.
- Tăng CPU dành cho GC và chi phí copy/scan object còn sống.
- Tăng biến động latency khi allocation burst kích hoạt collection.
- Tăng áp lực promotion nếu object sống qua nhiều young collection.

Allocation rate cao không tự động chứng minh memory leak. Cần xem object có chết nhanh hay được giữ lại.

### 2.2 Live set và retained heap

**Live set** là tập object còn reachable tại một thời điểm theo góc nhìn GC. **Retained heap** của một object hoặc dominator là lượng bộ nhớ có thể được giải phóng nếu object đó và các object chỉ được nó giữ tham chiếu trở nên không reachable.

Hai khái niệm này giúp trả lời câu hỏi khác nhau:

- Live set: sau khi GC xử lý, còn bao nhiêu dữ liệu cần giữ?
- Retained heap: object hoặc nhánh tham chiếu nào đang giữ bao nhiêu bộ nhớ?

Một object nhỏ có thể giữ retained heap rất lớn. Ví dụ, một entry trong static map chỉ chiếm vài chục byte nhưng tham chiếu đến một session chứa hàng nghìn object.

### 2.3 Heap used, committed và maximum

Ba số liệu này cũng không nên nhầm lẫn:

| Đại lượng | Ý nghĩa |
|---|---|
| Used heap | Lượng heap đang được sử dụng tại thời điểm đo. |
| Committed heap | Lượng heap JVM đã cam kết có thể sử dụng mà không cần xin thêm từ hệ điều hành. |
| Maximum heap | Giới hạn heap tối đa được cấu hình hoặc runtime báo cáo. |

Sau GC, used heap có thể giảm mạnh trong khi committed heap vẫn giữ ở mức cao để phục vụ cấp phát tiếp theo. Điều đó không tự động là leak. Hãy xem xu hướng used heap sau các collection tương đương, live set và retained object thay vì chỉ nhìn một snapshot.

### 2.4 Promotion rate và object age

Với collector generational, object sống qua các chu kỳ young collection có thể được chuyển sang vùng old generation. **Promotion rate** là tốc độ dữ liệu được promote, thường theo byte/s hoặc MB/s. Promotion rate cao có thể khiến old generation tăng nhanh và tạo áp lực cho mixed/old collection.

Tuổi object trong GC không nhất thiết là thời gian tính bằng giây. Với nhiều collector generational, age được tính theo số lần object sống sót qua young collection. Một object chỉ sống 100 ms nhưng đi qua nhiều chu kỳ GC có thể tăng age nhanh hơn một object sống vài phút trong workload có GC thưa.

## 3. Giả thuyết generational và cách GC tận dụng vòng đời object

### 3.1 Generational hypothesis

Generational hypothesis quan sát rằng trong nhiều workload, phần lớn object mới tạo sẽ sớm không còn được sử dụng; chỉ một phần nhỏ sống lâu. Collector generational tận dụng điều này bằng cách thu gom vùng chứa object trẻ thường xuyên hơn, trong khi vùng object già được thu gom theo lịch và điều kiện riêng.

Trong cách tổ chức phổ biến:

- **Young generation** chứa object mới hoặc còn trẻ.
- **Eden** là nơi phần lớn object mới được cấp phát.
- **Survivor spaces** giữ object sống sót qua một hoặc nhiều young collection.
- **Old generation** giữ object đã sống đủ lâu hoặc được cấp phát trực tiếp theo chính sách collector.

Không phải mọi collector hoặc mọi phiên bản JVM đều có cùng sơ đồ vật lý. G1 tổ chức heap theo region nhưng vẫn phân loại region theo vai trò Eden, Survivor và Old. Generational ZGC có phân thế hệ trong các JDK hiện đại. Một số chế độ/collector có mô hình khác; hãy đọc tài liệu đúng JDK và collector đang chạy.

### 3.2 Đường đi thường gặp của một object trẻ

```mermaid
flowchart TD
    A[Allocation] --> B[Eden]
    B --> C{Còn reachable ở young GC?}
    C -- Không --> D[Thu hồi vùng nhớ]
    C -- Có --> E[Survivor / tăng age]
    E --> F{Đủ điều kiện promote?}
    F -- Chưa --> C
    F -- Rồi --> G[Old generation]
    G --> H[Được giữ đến khi không còn reachable]
    H --> I[Old / mixed / concurrent collection theo collector]
```

Sơ đồ thể hiện đường đi khái quát, không phải lịch trình bắt buộc cho mọi object. Collector có thể điều chỉnh tuổi promotion, dùng age threshold thích ứng, hoặc cấp phát một số object trực tiếp vào vùng khác.

### 3.3 Young collection

Young collection tập trung vào vùng chứa object trẻ. Collector xác định object còn reachable, giữ lại object sống và thu hồi phần không còn reachable. Với collector copy/evacuation như G1, object sống có thể được di chuyển sang Survivor hoặc Old region; reference được cập nhật theo cơ chế collector.

Nếu phần lớn object trong Eden chết nhanh, lượng dữ liệu cần giữ sau young GC nhỏ và collection có thể hiệu quả. Nếu nhiều object sống qua các chu kỳ, collector phải scan/copy nhiều dữ liệu hơn, Survivor có thể chịu áp lực và promotion tăng.

### 3.4 Promotion và old generation pressure

Object có thể được promote khi age đạt ngưỡng, khi Survivor không đủ chỗ hoặc theo chính sách riêng của collector. Khi old generation tích lũy quá nhiều object sống, GC phải làm nhiều việc hơn để xác định reachability và thu hồi vùng nhớ. Với G1, mixed collection có thể thu gom một số old regions cùng young regions; chu kỳ concurrent marking giúp xác định vùng old có thể thu hồi.

Promotion rate tăng bất thường có thể đến từ:

- Request/task kéo dài khiến object tạm sống qua nhiều young GC.
- Queue tích tụ, giữ task và payload chưa xử lý.
- Cache hoặc session tăng không giới hạn.
- Buffer lớn được giữ qua nhiều giai đoạn.
- Tỷ lệ sống sót tăng do workload thay đổi hoặc do GC quá thường xuyên so với vòng đời object.

## 4. Cấp phát object: TLAB và đường đi nhanh

### 4.1 Thread-local allocation buffer

HotSpot thường dùng **Thread-Local Allocation Buffer (TLAB)** để giảm tranh chấp khi nhiều thread cùng cấp phát object. Mỗi platform thread có thể được cấp một vùng nhỏ trong Eden. Khi cấp phát object vừa trong TLAB, thread thường chỉ cần kiểm tra giới hạn và tăng con trỏ cấp phát (bump pointer), không phải khóa một cấu trúc heap dùng chung cho từng object.

```mermaid
flowchart LR
    T[Thread cấp phát object] --> Q{Còn chỗ trong TLAB?}
    Q -- Có --> F[Bump pointer trong TLAB]
    Q -- Không --> R[Refill TLAB hoặc slow path]
    R --> E[Nhận vùng mới từ Eden]
    E --> F
    F --> O[Object được khởi tạo]
```

TLAB là chi tiết triển khai HotSpot, không phải yêu cầu bắt buộc của đặc tả Java. Không phải mọi allocation đều đi qua TLAB: object quá lớn so với vùng còn lại, TLAB không phù hợp hoặc một số đường cấp phát đặc biệt có thể dùng slow path.

### 4.2 Vì sao allocation thường rẻ nhưng không miễn phí?

Đường cấp phát nhanh thường rất ngắn, nhưng vẫn có chi phí:

- Khởi tạo header và field mặc định của object.
- Cập nhật con trỏ cấp phát.
- Refill TLAB hoặc đồng bộ khi đi vào slow path.
- Tạo áp lực lên young generation và kích hoạt GC.
- Scan/copy object còn sống trong collection.
- Tăng write barrier/card marking khi ghi reference theo yêu cầu collector.

Một ứng dụng tạo nhiều object nhỏ có thể đạt throughput tốt nếu chúng chết trẻ. Nhưng khi allocation rate rất cao, GC vẫn phải chạy thường xuyên và tiêu thụ CPU đáng kể.

### 4.3 Object lớn và humongous allocation

Một số collector xử lý object lớn theo đường riêng. Ví dụ, trong G1, object có kích thước ít nhất khoảng một nửa region được xem là humongous object và được cấp phát vào một hoặc nhiều humongous regions liên tiếp. Các object này có thể làm tăng phân mảnh hoặc gây khó khăn khi tìm vùng liên tiếp đủ lớn.

Ngưỡng và cách xử lý phụ thuộc collector. Không nên áp dụng khái niệm humongous của G1 cho mọi JVM. Khi thấy log có `Humongous regions`, hãy kiểm tra kích thước array/buffer lớn, số lượng cấp phát và thời gian giữ reference.

## 5. Object churn: cấp phát nhiều nhưng object chết nhanh

### 5.1 Churn là gì?

Object churn là hiện tượng ứng dụng tạo và bỏ nhiều object trong thời gian ngắn. Ví dụ một endpoint tạo hàng trăm DTO, String, map và buffer trung gian cho mỗi request. Nếu request rate cao, tổng allocation rate có thể rất lớn dù live set ổn định.

```java
Response handle(List<Row> rows) {
    List<String> formatted = new ArrayList<>();
    for (Row row : rows) {
        formatted.add(row.id() + ":" + row.value());
    }
    return new Response(String.join(",", formatted));
}
```

Các String và collection trung gian có thể sống ngắn, nhưng nếu mỗi request xử lý nhiều row và có nhiều request đồng thời, tổng allocation vẫn đáng kể.

### 5.2 Dấu hiệu của allocation churn

- Allocation rate cao nhưng heap sau GC thường quay về mức tương đối ổn định.
- Young GC xảy ra thường xuyên, trong khi old generation/live set không tăng liên tục.
- JFR cho thấy nhiều allocation site lặp lại ở các đường xử lý nóng.
- CPU profile cho thấy chi phí format, copy, boxing, serialization hoặc collection tạo object đáng kể.
- GC CPU tăng theo request rate dù không có dấu hiệu retained heap tăng tương ứng.

Churn chủ yếu là vấn đề throughput/CPU và latency do collection, không nhất thiết là leak. Tối ưu đúng thường là giảm allocation không cần thiết, giảm copy và tránh tạo object trung gian ở hot path sau khi đo.

### 5.3 Cách giảm churn có chọn lọc

- Dùng streaming API thay vì đọc toàn bộ payload rồi tạo nhiều bản sao.
- Chọn cấu trúc dữ liệu phù hợp và tránh boxing không cần thiết trong vòng lặp nóng.
- Tránh serialize/deserialize lặp lại cùng dữ liệu nếu có thể tái sử dụng biểu diễn hợp lệ.
- Giảm việc tạo String trung gian trong hot path; dùng API builder phù hợp khi đo đạc chứng minh có lợi.
- Batch thao tác nhỏ để giảm wrapper, task và buffer lặp lại.
- Để JIT thực hiện escape analysis và scalar replacement; tránh thêm object pool trước khi có bằng chứng.

Không nên tối ưu mọi allocation nhỏ. Object allocation thường được JVM tối ưu tốt; thay code đơn giản bằng mutable state dùng chung hoặc pool phức tạp có thể tạo contention, bug concurrency và giữ object lâu hơn.

## 6. Object sống lâu: promotion, retained heap và leak

### 6.1 Object sống lâu là bình thường khi có chủ đích

Các object như cấu hình, service singleton, connection pool hoặc cache có thể sống suốt vòng đời ứng dụng. Chúng không gây leak nếu dung lượng và vòng đời được kiểm soát. Cần đánh giá live set theo yêu cầu nghiệp vụ, không cố ép mọi object phải chết trẻ.

### 6.2 Memory leak trong Java là giữ reference ngoài dự kiến

Java có GC nên leak thường không phải quên `free()` mà là object vẫn reachable từ một GC root dù ứng dụng không còn cần nó. Ví dụ:

```java
final class SessionRegistry {
    private static final Map<String, Session> SESSIONS = new HashMap<>();

    static void add(Session session) {
        SESSIONS.put(session.id(), session);
    }

    // Không có remove/expiration khi session kết thúc.
}
```

Static map giữ `Session`; mỗi session có thể giữ user profile, request history và buffer. Nếu entry không bao giờ bị xóa, retained heap tăng theo số session đã từng tạo.

### 6.3 Các cấu trúc thường vô tình kéo dài vòng đời

| Nguồn giữ reference | Rủi ro | Biện pháp quản lý |
|---|---|---|
| Static map/cache | Dữ liệu tăng không giới hạn. | Giới hạn size/weight, TTL, eviction và metric hit/miss/size. |
| Queue không giới hạn | Payload và task chờ giữ object sống. | Bounded queue, backpressure, timeout và giới hạn concurrency. |
| Listener/callback registry | Component đã dừng vẫn được giữ. | Unregister khi lifecycle kết thúc. |
| ThreadLocal | Thread pool sống lâu giữ value của request cũ. | Gọi `remove()` trong `finally` khi dùng ThreadLocal theo request. |
| Scheduled task/future | Closure giữ context và object graph. | Cancel task, xóa khỏi scheduler/registry khi không còn cần. |
| Cache chứa byte[]/buffer | Một entry nhỏ giữ payload lớn. | Theo dõi retained weight thay vì chỉ đếm số entry. |
| Class loader/plugin registry | Class, instance hoặc thread giữ loader cũ. | Dừng plugin, xóa reference, khôi phục TCCL và đóng loader. |

### 6.4 ThreadLocal trong thread pool

ThreadLocal có thể hữu ích để giữ context theo thread, nhưng thread pool tái sử dụng worker qua nhiều request. Nếu không xóa giá trị, object có thể sống đến khi thread kết thúc hoặc key/value được xử lý theo cơ chế nội bộ:

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

void handle(Request request) {
    try {
        CONTEXT.set(new RequestContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

Gọi `remove()` ở ranh giới task giúp tránh giữ context cũ qua các request. Không nên dựa vào việc key ThreadLocal yếu sẽ tự giải phóng value đúng thời điểm; value có thể tiếp tục được giữ trong thread map cho đến khi entry được dọn.

## 7. Reference types và vòng đời object

Java cung cấp các loại reference khác nhau để biểu đạt mức độ giữ object:

| Loại reference | Hành vi khái quát | Trường hợp dùng |
|---|---|---|
| Strong reference | Giữ object reachable bình thường. | Biến, field, collection và cache thông thường. |
| Soft reference | GC có thể xóa khi cần bộ nhớ theo chính sách collector. | Một số cache có thể tái tạo; không phù hợp làm cơ chế cache có giới hạn chính xác. |
| Weak reference | Không giữ object sống khi chỉ còn weakly reachable; được xử lý trong quá trình GC. | Metadata gắn với object, canonicalization và một số registry đặc biệt. |
| Phantom reference | Cho phép nhận biết object đã trở nên phantom-reachable để phối hợp cleanup sau khi reachability kết thúc. | Theo dõi cleanup và `Cleaner`/`ReferenceQueue`. |

Soft/weak/phantom reference có quy tắc riêng và không thay thế quản lý vòng đời tường minh. Nếu cần cache, thường nên dùng cache có giới hạn dung lượng và eviction rõ ràng. Nếu cần đóng file/socket/native resource, hãy đóng tường minh bằng `try-with-resources` hoặc lifecycle API; không chờ GC quyết định thời điểm cleanup.

## 8. Escape analysis và tác động đến allocation

### 8.1 Object không thoát khỏi phạm vi method

JIT có thể phân tích object reference có thoát khỏi method hoặc thread hay không. Nếu object không thoát và các điều kiện tối ưu phù hợp, compiler có thể loại bỏ allocation hoặc thay object bằng các giá trị scalar (scalar replacement).

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

Nếu JIT chứng minh `Point` không thoát và có thể thay các field bằng giá trị scalar, object vật lý có thể không cần được cấp phát như mã nguồn mô tả. Tối ưu cụ thể phụ thuộc compiler, profile và phiên bản JVM.

### 8.2 Không đồng nghĩa mọi object local nằm trên stack

Escape analysis không phải lời hứa rằng object không thoát sẽ được “chuyển lên stack”. JVM có thể loại bỏ allocation hoặc scalar-replace object. Khi object không thể tối ưu, nó vẫn được quản lý theo cơ chế heap thông thường.

### 8.3 Tái sử dụng object có thể làm vòng đời dài hơn

Object pool có thể giảm allocation trong một số trường hợp đặc biệt, nhưng nó cũng giữ object sống lâu hơn, tăng live set và có thể cần đồng bộ. Một pool không giới hạn còn có thể biến object vốn chết trẻ thành object sống lâu. Chỉ nên pool khi object có chi phí khởi tạo/tài nguyên thực sự cao, benchmark chứng minh lợi ích và có giới hạn vòng đời rõ ràng.

## 9. Áp lực GC không chỉ phụ thuộc số byte đã cấp phát

GC pressure chịu ảnh hưởng của nhiều yếu tố:

1. **Allocation rate:** object mới được tạo nhanh đến mức nào.
2. **Live set:** bao nhiêu object còn reachable sau collection.
3. **Object graph:** số lượng object và reference cần scan, không chỉ tổng byte.
4. **Survivor/promotion:** bao nhiêu object sống qua young collection và chuyển sang old.
5. **Object size distribution:** object nhỏ, array lớn và humongous allocation có đặc tính khác nhau.
6. **Reference processing:** weak/soft/phantom reference, finalization legacy và các cấu trúc liên quan có thể tạo thêm công việc.
7. **Collector và heap layout:** G1, Parallel, Serial, ZGC và Shenandoah có chiến lược/chi phí khác nhau.
8. **Latency target:** collector phải cân bằng throughput, pause time và CPU overhead theo mục tiêu ứng dụng.

Một workload tạo nhiều object nhỏ chết ngay có thể tạo young GC thường xuyên nhưng live set ổn định. Một workload tạo ít object nhưng giữ một đồ thị lớn và phức tạp có thể tốn chi phí scan, tăng old occupancy và kéo dài thời gian collection. Vì thế, chỉ nhìn tổng byte allocation hoặc chỉ nhìn heap used là chưa đủ.

## 10. Collector và cách xử lý object sống ngắn/sống lâu

### 10.1 Collector generational

Serial GC, Parallel GC và G1 trong cấu hình generational phân biệt object trẻ và già để tối ưu theo giả thuyết generational. G1 dùng region thay vì chia heap thành một Eden liên tục cố định, nhưng vẫn có region mang vai trò Eden, Survivor và Old.

Với G1, young evacuation copy object còn sống sang region khác. Mixed collection có thể thu gom young regions và một tập old regions sau concurrent marking. Object lớn có thể trở thành humongous và được xử lý theo đường riêng.

### 10.2 Collector concurrent/low-pause

ZGC và Shenandoah tập trung giảm pause bằng cách thực hiện nhiều công việc đồng thời với ứng dụng. Các phiên bản JDK hiện đại có thể cung cấp chế độ generational cho một số collector, nhưng chi tiết hỗ trợ và mặc định phụ thuộc JDK. Collector concurrent vẫn phải xử lý allocation rate, live set và object graph; mục tiêu pause thấp không có nghĩa allocation miễn phí hoặc không thể gặp memory pressure.

### 10.3 Không chọn collector chỉ vì object sống ngắn hay dài

Việc chọn collector cần dựa trên:

- Throughput và tail latency mục tiêu.
- Kích thước heap và live set.
- Allocation rate và promotion rate.
- Số core/CPU quota và giới hạn container.
- Thời gian pause quan sát được và mức CPU GC.
- Phiên bản JDK, collector khả dụng và đặc điểm workload.

Trước khi đổi collector, hãy xác định áp lực đến từ churn, retained heap, promotion, humongous allocation hay native memory. Chuyển collector không sửa được cache không giới hạn hoặc object bị giữ bởi listener.

## 11. Đọc GC log để nhận ra churn và object sống lâu

### 11.1 Bật Unified Logging trên JDK hiện đại

Trên JDK 9 trở lên, có thể bật GC log bằng:

```bash
java \
  -Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags \
  -jar app.jar
```

Trên Windows PowerShell/CMD, có thể viết lệnh trên một dòng hoặc dùng dấu xuống dòng phù hợp với shell. Kiểm tra tag hỗ trợ bằng `java -Xlog:help` trên đúng runtime.

### 11.2 Dấu hiệu cần quan sát

| Thông tin trong log | Câu hỏi cần trả lời |
|---|---|
| Tần suất và thời gian Young GC | Allocation rate có quá cao hoặc burst không? |
| Heap used trước/sau collection | Có nhiều object chết trẻ hay live set lớn? |
| Eden/Survivor regions | Object sống sót có làm Survivor chịu áp lực không? |
| Age table / tenuring threshold | Object sống qua bao nhiêu young collection trước khi promote? |
| Old regions/old occupancy | Old generation có tăng liên tục sau collection không? |
| Humongous regions (G1) | Có nhiều array/buffer lớn hoặc giữ lâu không? |
| Mixed/Full GC | Collector đang chịu áp lực gì và có thu hồi được old data không? |
| GC CPU và pause distribution | Chi phí collection ảnh hưởng throughput/latency ra sao? |

### 11.3 Cách đọc xu hướng

- Nếu allocation rate cao, Young GC dày nhưng heap sau GC ổn định, có thể là allocation churn.
- Nếu old occupancy sau các chu kỳ collection tương đương tăng dần, cần điều tra promotion hoặc retained object.
- Nếu Survivor tăng và promotion rate cao, xem object nào sống qua nhiều request/task hoặc bị queue/cache giữ.
- Nếu humongous regions tăng, xem kích thước và vòng đời `byte[]`, `char[]` hoặc buffer lớn.
- Nếu Full GC liên tiếp nhưng live set vẫn cao, kiểm tra heap dump và GC roots để tìm object thực sự còn reachable.

Không kết luận leak từ một lần GC hoặc một điểm heap used. Hãy so sánh nhiều chu kỳ ở workload tương đương, cùng thời gian uptime và cùng cấu hình.

## 12. Dùng JFR để tìm allocation hot spots

### 12.1 Ghi profile

Java Flight Recorder (JFR) có thể ghi nhận allocation event, CPU sample, GC event, thread park và monitor contention. Ví dụ khởi động một recording ngắn trên JVM đang chạy:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

Tên sự kiện và mức lấy mẫu phụ thuộc JDK/settings. Allocation profiling có thể lấy mẫu thay vì ghi mọi allocation; dùng kết quả để xác định hot spot và xác nhận bằng benchmark hoặc instrumentation phù hợp.

### 12.2 Câu hỏi JFR có thể giúp trả lời

- Method nào tạo nhiều object trong workload thực tế?
- Loại object nào được cấp phát thường xuyên?
- Allocation tập trung ở request path, serializer, parser hay framework?
- GC event và allocation burst có trùng với latency spike không?
- Thread nào tạo nhiều object hoặc có contention trong vùng xử lý?

JFR cho biết nơi phát sinh allocation và các sự kiện liên quan theo thời gian. Nó không tự chứng minh object bị leak; để tìm object bị giữ, cần xem heap dump/reference chain.

## 13. Dùng histogram và heap dump để tìm object sống lâu

### 13.1 Class histogram

Có thể lấy histogram trên HotSpot:

```bash
jcmd <pid> GC.class_histogram
```

Histogram cho biết số instance và tổng byte theo class. Nó hữu ích để tìm loại object chiếm nhiều bộ nhớ, nhưng không chỉ ra đầy đủ object nào giữ chúng sống. Tùy lệnh và tùy chọn, thao tác có thể gây ảnh hưởng đến ứng dụng; hãy xem tài liệu JDK trước khi dùng trên production.

### 13.2 Heap dump

```bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

Heap dump có thể được phân tích bằng Eclipse MAT hoặc công cụ tương đương. Các góc nhìn hữu ích:

- Dominator tree: object/nhánh nào giữ nhiều retained heap.
- Paths to GC roots: vì sao object vẫn reachable.
- Histogram: class nào có nhiều instance hoặc tổng shallow heap lớn.
- Leak suspects: các nhóm object tăng bất thường hoặc bị giữ bởi collection/static field.

### 13.3 Shallow heap và retained heap

Shallow heap là kích thước bản thân object; retained heap là lượng bộ nhớ có thể được giải phóng nếu object đó không còn reachable và các object chỉ được nó giữ cũng không còn reachable qua đường khác. Một `HashMap` nhỏ có thể có retained heap rất lớn nếu nó là dominator của hàng triệu entry.

Khi điều tra, không chỉ sắp xếp theo shallow heap. Hãy tìm dominator, GC root path và xem liệu reference đó còn cần thiết theo lifecycle nghiệp vụ hay không.

## 14. Quy trình phân tích áp lực GC

1. Ghi nhận triệu chứng: pause dài, CPU GC cao, throughput giảm, heap tăng hay Full GC lặp lại.
2. Thu thập GC log trong một khoảng workload đại diện.
3. Ước lượng allocation rate, tần suất Young GC, promotion rate và live set sau GC.
4. Nếu churn chiếm ưu thế, dùng JFR để tìm allocation hot spots và giảm object/copy không cần thiết.
5. Nếu live set/old occupancy tăng, lấy histogram và heap dump để tìm dominator cùng paths to GC roots.
6. Kiểm tra cache, queue, session, ThreadLocal, listener, static registry và buffer lớn.
7. Xác nhận thay đổi bằng cùng workload: allocation rate, retained heap, promotion, GC CPU, pause và tail latency.
8. Chỉ sau khi hiểu nguyên nhân mới cân nhắc thay đổi heap size, collector hoặc GC tuning flags.

## 15. Các tình huống thường gặp

| Hiện tượng | Nguyên nhân có thể | Bằng chứng cần tìm |
|---|---|---|
| Young GC xảy ra liên tục nhưng heap sau GC ổn định | Allocation churn cao. | JFR allocation profile, allocation rate, CPU profile. |
| Old generation tăng qua mỗi chu kỳ | Object sống lâu, promotion cao hoặc retention tăng. | GC age/promotion log, heap dump, dominator tree. |
| Full GC xong heap vẫn gần đầy | Live set lớn hoặc object bị giữ reachable. | Heap dump và paths to GC roots. |
| Heap tăng theo số request đã xử lý | Cache/session/registry không có eviction hoặc cleanup. | Histogram theo thời gian, retained heap, static roots. |
| Sau mỗi lần reload plugin, Metaspace tăng | Class loader cũ còn reachable. | Class unload log, loader stats, thread/TCCL và heap dump. |
| Pause tăng khi xử lý file lớn | Array/buffer lớn, humongous allocation hoặc live object lớn. | GC log, humongous regions, JFR allocation size. |
| Pool object làm throughput giảm | Lock contention, reset cost hoặc object bị giữ lâu. | JFR contention, allocation profile, retained heap và benchmark. |

## 16. Các cách thiết kế giảm áp lực GC

### 16.1 Kiểm soát dữ liệu sống lâu

- Đặt giới hạn size hoặc weight cho cache; xác định TTL và eviction policy.
- Dùng bounded queue để tạo backpressure thay vì tích tụ task/payload vô hạn.
- Xóa session, listener và registry entry khi vòng đời kết thúc.
- Dọn ThreadLocal ở ranh giới task khi thread được tái sử dụng.
- Không giữ request/response hoặc buffer lớn trong log, callback và async closure lâu hơn cần thiết.

### 16.2 Giảm allocation không cần thiết

- Tránh tạo nhiều bản sao payload; dùng streaming hoặc slice/view phù hợp khi an toàn.
- Chọn kiểu dữ liệu tránh boxing không cần thiết trong hot path.
- Batch công việc nhỏ khi giảm được wrapper/task/buffer mà không làm latency xấu hơn.
- Tối ưu formatter/parser/serializer dựa trên allocation profile.
- Để JIT tối ưu object không escape; không thay đổi code chỉ để “đưa object lên stack”.

### 16.3 Tái sử dụng có giới hạn

Tái sử dụng buffer hoặc object có thể có lợi khi chi phí cấp phát/khởi tạo lớn và kích thước có thể kiểm soát. Nhưng cần:

- Giới hạn số lượng và dung lượng pool.
- Reset trạng thái đầy đủ trước khi tái sử dụng.
- Tránh chia sẻ mutable object giữa thread nếu không có giao thức an toàn.
- Không giữ buffer rất lớn chỉ vì một request hiếm khi cần.
- Benchmark so sánh với allocation thông thường trước khi triển khai.

## 17. Những điểm cần ghi nhớ

- Object tồn tại ngắn thường chết trong young generation; object sống lâu có thể được promote, nhưng thời điểm thu gom do collector quyết định.
- Allocation rate là tốc độ tạo object; live set là dữ liệu còn reachable; retained heap cho biết một object/nhánh đang giữ bao nhiêu bộ nhớ.
- Heap used, committed và maximum là các số liệu khác nhau. Used giảm sau GC không có nghĩa committed phải giảm ngay.
- Generational hypothesis dựa trên quan sát nhiều object chết trẻ; Eden, Survivor và Old là mô hình phổ biến, nhưng chi tiết phụ thuộc collector/JDK.
- TLAB giúp cấp phát nhanh theo thread trong HotSpot; allocation rate cao vẫn có thể làm young GC và GC CPU tăng.
- Promotion rate cao có thể đến từ queue, cache, task kéo dài hoặc object sống qua nhiều young collection.
- Object churn có thể gây áp lực CPU/GC dù live set ổn định; memory leak thường là object còn reachable ngoài dự kiến.
- Static map, cache, queue, ThreadLocal, listener và callback là các nguồn retention phổ biến.
- Object pool không mặc nhiên tốt: nó có thể tăng live set, contention và giữ object lâu hơn.
- Escape analysis có thể loại bỏ allocation hoặc scalar-replace object; không nên hiểu là mọi object local được cấp phát trên stack.
- Dùng GC log và JFR để hiểu allocation/collection; dùng histogram, heap dump, dominator tree và GC root path để tìm object sống lâu.
- Chỉ tuning heap/collector sau khi hiểu allocation rate, live set, promotion và nguyên nhân retention.

Khi thấy GC pressure, hãy tách hai câu hỏi: **ứng dụng đang tạo object nhanh đến mức nào?** và **sau khi không còn cần thiết, object nào vẫn bị giữ lại?** Câu hỏi đầu dẫn đến allocation profile và object churn; câu hỏi thứ hai dẫn đến live set, retained heap và GC roots. Phân biệt được hai trường hợp giúp chọn đúng biện pháp: giảm cấp phát ở hot path hoặc sửa vòng đời reference đang giữ object ngoài dự kiến.
