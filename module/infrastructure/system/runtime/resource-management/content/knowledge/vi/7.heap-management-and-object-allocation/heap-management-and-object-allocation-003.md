# Vòng đời đối tượng ngắn hạn và dữ liệu giữ lâu dài

## 1. Vì sao cần phân biệt vòng đời object?

Trong ứng dụng Java, nhiều object chỉ tồn tại trong thời gian xử lý một request hoặc một bước tính toán. Ví dụ: object trung gian khi parse JSON, DTO dùng để ánh xạ một hàng dữ liệu, iterator, chuỗi tạm và buffer nhỏ. Một số object khác được giữ lâu hơn nhiều: cấu hình ứng dụng, cache, metadata, session, connection manager hoặc dữ liệu dùng chung giữa nhiều request.

Hai nhóm này tạo ra áp lực heap theo cách khác nhau:

- **Object ngắn hạn (short-lived object):** được tạo thường xuyên, chỉ cần trong một khoảng ngắn rồi trở nên unreachable. Chúng làm tăng allocation rate và có thể kích hoạt nhiều chu kỳ thu gom vùng trẻ.
- **Object sống lâu (long-lived object):** được giữ qua nhiều chu kỳ thu gom vì vẫn còn reachable và còn cần thiết. Chúng tạo nên live set của ứng dụng, chiếm dung lượng heap nền và có thể được chuyển/promote sang vùng hoặc thế hệ dành cho object sống lâu tùy collector.
- **Object bị giữ ngoài ý muốn (retained object):** vẫn reachable nhưng không còn cần thiết về mặt nghiệp vụ. Chúng làm live set tăng và có thể gây memory leak dù không còn hoạt động hữu ích.

Quản lý heap hiệu quả không có nghĩa là cố gắng giảm mọi lần `new`. Cần hiểu object nào có vòng đời tự nhiên ngắn, object nào cần chia sẻ lâu dài, và object nào đang bị giữ lâu hơn dự kiến. Với `RUNTIME_RESOURCE_MANAGEMENT`, mục tiêu là kiểm soát allocation, live set và khả năng thu hồi để ứng dụng duy trì mức sử dụng bộ nhớ ổn định dưới tải thực tế.

## 2. Vòng đời của một object Java

Một object thông thường trải qua các giai đoạn khái quát:

1. **Cấp phát:** JVM dành vùng nhớ cho object trên heap hoặc tối ưu việc biểu diễn object theo cách khác nếu runtime có thể chứng minh điều đó an toàn.
2. **Khởi tạo và sử dụng:** constructor và logic ứng dụng thiết lập trạng thái; các tham chiếu giữ object trong khi nó còn cần thiết.
3. **Mất khả năng truy cập:** không còn đường tham chiếu mạnh từ GC root tới object. Object trở thành eligible for collection.
4. **Thu gom:** GC thu hồi hoặc tái sử dụng vùng nhớ theo thuật toán của collector. Thời điểm cụ thể không được ứng dụng điều khiển chính xác.

```mermaid
flowchart TD
    A[Cấp phát object] --> B[Khởi tạo và sử dụng]
    B --> C{Còn được tham chiếu mạnh?}
    C -->|Có| B
    C -->|Không| D[Eligible for collection]
    D --> E[GC phát hiện và thu gom theo collector]
    E --> F[Vùng nhớ được tái sử dụng]
```

Trạng thái eligible for collection không đồng nghĩa object đã được thu hồi ngay. JVM có thể chưa chạy GC, object có thể nằm trong vùng chưa được thu gom ở chu kỳ hiện tại, hoặc collector có thể xử lý theo pha và chính sách riêng. Không nên dùng thời điểm GC như một mốc nghiệp vụ để kết thúc vòng đời tài nguyên bên ngoài heap.

### 2.1. GC root và reachability

GC xác định object còn sống dựa trên khả năng đi tới object từ các điểm gốc (GC roots). Những nguồn thường gặp gồm:

- Tham chiếu trong stack frame của thread đang hoạt động.
- Static field của class đang được nạp.
- Tham chiếu từ JNI hoặc một số handle nội bộ của JVM.
- Tham chiếu được runtime giữ trong các cấu trúc đặc biệt.

Nếu một object được giữ bởi static collection, listener, callback, `ThreadLocal` hoặc cache, nó có thể vẫn reachable dù request đã kết thúc. Khi điều tra memory leak, câu hỏi quan trọng không chỉ là “object được tạo ở đâu?” mà còn là “đường tham chiếu nào đang giữ object sống?”.

### 2.2. Object unreachable và object không còn cần thiết

Hai khái niệm này khác nhau. Object unreachable không còn được ứng dụng truy cập qua đường tham chiếu hợp lệ. Object không còn cần thiết về nghiệp vụ có thể vẫn reachable do một collection hoặc callback chưa được dọn. Trường hợp thứ hai thường là nguồn của retained memory.

Ví dụ, một map giữ DTO theo request ID. Request hoàn tất nhưng code quên xóa entry. DTO vẫn reachable từ map và GC phải xem nó là live. Việc tăng heap hoặc chạy GC nhiều hơn không sửa được đường tham chiếu còn tồn tại.

## 3. Object ngắn hạn và giả thuyết generational

Nhiều ứng dụng có đặc điểm phần lớn object được tạo ra chỉ sống trong thời gian ngắn. Đây là cơ sở của **generational hypothesis**: object mới thường có xác suất chết sớm cao hơn object đã sống qua nhiều chu kỳ thu gom.

Các collector generational tận dụng đặc điểm này bằng cách ưu tiên thu gom vùng chứa object mới. Mô hình truyền thống thường mô tả:

- **Young generation:** nơi object mới được cấp phát; thường gồm Eden và các Survivor spaces trong một số collector.
- **Old generation:** nơi object sống lâu được giữ lại sau khi vượt qua một số chu kỳ hoặc điều kiện promotion.

Mô hình này giúp giải thích hành vi của các collector generational như Parallel GC và cấu hình G1 generational trong các phiên bản hiện đại. Tuy nhiên, không phải mọi collector đều biểu diễn heap theo đúng sơ đồ Eden/Survivor/Old giống nhau. G1 quản lý heap bằng regions; ZGC và Shenandoah có cơ chế và cách tổ chức khác. Cần đọc metric theo collector đang dùng, không suy diễn một sơ đồ vật lý duy nhất cho mọi JVM.

### 3.1. Đường đi thường gặp của object ngắn hạn

Trong một collector generational, object mới có thể được cấp phát trong vùng trẻ. Nếu không còn reachable trước khi vùng đó được thu gom, bộ nhớ của nó được thu hồi mà không cần chuyển sang vùng dành cho object sống lâu. Điều này phù hợp với DTO tạm, object parse và các giá trị trung gian.

Object còn reachable qua nhiều chu kỳ có thể được giữ lại trong Survivor space hoặc được chuyển sang vùng/nhóm dành cho object sống lâu. Quy tắc promotion cụ thể phụ thuộc collector, tuổi object, áp lực vùng nhớ và heuristic của JVM.

### 3.2. Allocation rate cao không đồng nghĩa leak

Một request có thể tạo nhiều object tạm rồi giải phóng chúng nhanh. Allocation rate cao có thể làm GC chạy thường xuyên, nhưng nếu live set sau GC ổn định và latency vẫn trong SLO thì đó có thể là hành vi bình thường.

Ngược lại, allocation rate không quá cao nhưng object được giữ lâu có thể làm old/live set tăng dần. Khi điều tra, cần xem cả tốc độ cấp phát lẫn lượng object còn sống sau thu gom.

## 4. Object sống lâu và live set

Live set là lượng bộ nhớ được sử dụng bởi các object còn reachable tại thời điểm quan sát, thường được ước lượng rõ hơn sau một chu kỳ thu gom phù hợp. Live set tạo nên phần heap nền mà ứng dụng cần để duy trì trạng thái hiện tại.

Các object thường có vòng đời dài:

- Cấu hình đã parse và metadata được dùng trong suốt thời gian ứng dụng chạy.
- Cache chứa dữ liệu dùng chung giữa nhiều request.
- Registry, routing table, schema và bộ mô tả nghiệp vụ.
- Session hoặc state của người dùng nếu kiến trúc giữ chúng trong tiến trình.
- Pool, client, scheduler và cấu trúc điều phối dùng chung.
- Queue chứa tác vụ đang chờ xử lý.

Object sống lâu không tự động là vấn đề. Chúng có thể là dữ liệu cần thiết. Vấn đề xuất hiện khi kích thước không có giới hạn, thời gian giữ không rõ ràng hoặc tham chiếu không được xóa khi vòng đời nghiệp vụ kết thúc.

### 4.1. Dữ liệu lâu dài cần có chính sách vòng đời

Với mỗi cấu trúc dữ liệu giữ lâu, cần xác định:

1. **Owner:** thành phần nào tạo và quản lý dữ liệu?
2. **Scope:** dữ liệu sống theo request, session, tenant, component hay toàn ứng dụng?
3. **Bound:** số entry hoặc số byte tối đa là bao nhiêu?
4. **Expiry:** dữ liệu hết hạn theo TTL, thời điểm hoặc sự kiện nào?
5. **Eviction:** khi vượt giới hạn, entry nào được loại bỏ?
6. **Invalidation:** khi nguồn dữ liệu thay đổi, cache được cập nhật hoặc xóa thế nào?
7. **Shutdown:** dữ liệu hoặc listener nào cần được giải phóng khi component dừng?

Một cache không có giới hạn có thể biến lưu lượng bình thường thành tăng trưởng heap không kiểm soát. Một registry giữ reference tới plugin hoặc classloader đã ngừng dùng có thể ngăn cả một nhóm class và object được thu gom.

## 5. Allocation rate, live set và heap pressure

Ba đại lượng giúp phân tích heap theo ba góc nhìn khác nhau:

| Đại lượng | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Allocation rate | Số byte object được cấp phát mỗi giây | Tăng đột biến, tạo nhiều object tạm hoặc copy dữ liệu |
| Live set | Dung lượng object còn reachable | Tăng dần qua các chu kỳ tải tương đương |
| Heap occupancy | Mức heap đang dùng/đã commit so với giới hạn | Tiến sát giới hạn, GC thường xuyên hoặc allocation failure |

Ví dụ, một ứng dụng cấp phát 300 MB/s nhưng live set sau GC ổn định ở 700 MB. GC có thể phải thu gom vùng trẻ thường xuyên để tái sử dụng vùng nhớ, nhưng đây chưa đủ bằng chứng về leak. Nếu live set tăng từ 700 MB lên 1,4 GB qua các chu kỳ tải có cùng đặc điểm, cần tìm object đang được giữ thêm.

### 5.1. Heap occupancy trước và sau GC

Heap used ngay trước GC có thể gồm nhiều object tạm sắp được thu hồi. Heap used sau GC giúp ước lượng lượng object còn sống rõ hơn, dù không phải mọi collector hoặc mọi thời điểm đều cho phép lấy một con số “sau full GC” rẻ và an toàn.

Không nên gọi `System.gc()` định kỳ chỉ để lấy live set. Hãy dùng GC logs, JFR, JMX hoặc heap dump trong điều kiện phù hợp để quan sát xu hướng. Full GC chủ động có thể làm pause dài và thay đổi trạng thái hệ thống.

### 5.2. Promotion và áp lực vùng sống lâu

Nếu object sống lâu hơn dự kiến, chúng có thể được promotion hoặc được giữ trong vùng tương ứng với tuổi thọ dài. Tốc độ promotion cao có thể xuất hiện khi ứng dụng tạo nhiều object vẫn còn reachable sau các lần thu gom vùng trẻ.

Nguyên nhân có thể là cache tăng, queue tích tụ, request giữ dữ liệu quá lâu, hoặc một đợt tải khiến nhiều object sống lâu hơn. Cần phân biệt tăng trưởng hợp lệ do workload với retained object không còn cần thiết.

## 6. Thiết kế object ngắn hạn hiệu quả

Object tạm thời là phần tự nhiên của lập trình hướng đối tượng. Không nên tối ưu bằng cách giảm mọi lần cấp phát trước khi đo được chi phí thực tế.

### 6.1. Giữ phạm vi tham chiếu ngắn

Tạo biến trong phạm vi nhỏ và không đưa object tạm vào cấu trúc dùng chung nếu không cần. Sau khi request hoặc bước xử lý hoàn tất, không giữ tham chiếu tới DTO, payload hoặc buffer trong static field, cache hay callback.

```java
public Response handle(Request request) {
    ParsedCommand command = parser.parse(request.body());
    DomainResult result = service.execute(command);
    return mapper.toResponse(result);
}
```

Trong ví dụ, `ParsedCommand` và `DomainResult` có thể trở thành unreachable sau khi method kết thúc nếu không được giữ ở nơi khác. Không cần gán mọi biến thành `null` ở cuối method; điều quan trọng là không tạo thêm đường tham chiếu làm kéo dài vòng đời ngoài ý muốn.

### 6.2. Tránh copy dữ liệu lớn không cần thiết

Một payload lớn có thể bị sao chép qua nhiều lớp: byte array đầu vào, chuỗi đã decode, object parse, DTO trung gian và buffer đầu ra. Nhiều bản sao đồng thời làm tăng allocation rate và peak heap.

Có thể giảm copy bằng cách:

- Dùng streaming parser khi payload lớn và nghiệp vụ không cần giữ toàn bộ cây object.
- Chỉ ánh xạ các field thực sự cần dùng.
- Tránh chuyển đổi qua lại giữa `byte[]`, `String` và buffer nếu không cần.
- Xử lý theo chunk có giới hạn thay vì nạp toàn bộ dữ liệu vào collection.
- Giới hạn kích thước payload và số request đang xử lý đồng thời.

Không đánh đổi tính rõ ràng hoặc tính đúng đắn của code để tránh một bản sao nhỏ chưa được chứng minh là bottleneck.

### 6.3. Immutable object và chia sẻ an toàn

Object bất biến (immutable) có thể được chia sẻ giữa nhiều request mà không cần đồng bộ hóa cho từng lần đọc, miễn là quá trình khởi tạo và công bố tham chiếu an toàn. Cấu hình, bảng tra cứu hoặc metadata bất biến thường phù hợp với vòng đời dài của component.

Không biến mọi dữ liệu thành singleton hoặc static chỉ để tránh cấp phát. Nếu dữ liệu phụ thuộc request hoặc tenant, giữ nó toàn cục có thể gây rò rỉ dữ liệu và kéo dài vòng đời không cần thiết. Scope của object phải phù hợp với scope nghiệp vụ.

## 7. Thiết kế dữ liệu sống lâu có giới hạn

### 7.1. Cache có capacity và eviction

Cache cần giới hạn theo số entry hoặc dung lượng byte. Khi đạt giới hạn, áp dụng eviction policy như LRU, LFU hoặc policy dựa trên tần suất/chi phí truy cập tùy workload.

TTL giới hạn thời gian một entry được xem là hợp lệ, nhưng TTL một mình không luôn giới hạn memory ngay lập tức. Một implementation có thể chỉ xóa entry hết hạn khi có truy cập hoặc khi một maintenance task chạy. Vì vậy, cần hiểu semantics của cache library và theo dõi cả entry count lẫn estimated size.

### 7.2. Queue và backlog

Queue chứa các object chưa xử lý. Nếu producer nhanh hơn consumer trong thời gian dài, queue giữ ngày càng nhiều payload và object liên quan. Dùng queue có giới hạn, backpressure hoặc từ chối sớm để giới hạn heap bị chiếm bởi công việc đang chờ.

Giới hạn queue nên dựa trên kích thước trung bình và tối đa của mỗi task, thời gian chờ chấp nhận được, tốc độ tiêu thụ và deadline nghiệp vụ. Một queue 10.000 phần tử có thể nhỏ nếu mỗi task chỉ giữ vài byte, nhưng có thể rất lớn nếu mỗi phần tử giữ payload nhiều MiB.

### 7.3. Session và dữ liệu theo tenant

Session hoặc state theo tenant cần expiry và giới hạn rõ ràng. Khi logout, hết hạn hoặc tenant bị xóa, phải gỡ tham chiếu từ mọi registry liên quan. Tránh giữ toàn bộ request context, security principal hoặc payload lớn trong session nếu chỉ cần một vài trường nhỏ.

Nếu dùng cache theo tenant, theo dõi phân bố kích thước theo tenant để một tenant có dữ liệu lớn không chiếm hết heap dùng chung. Có thể áp dụng quota hoặc eviction công bằng theo tenant khi yêu cầu sản phẩm cần cách ly tài nguyên.

## 8. Vì sao object pooling không phải lúc nào cũng tốt?

Object pooling tái sử dụng object thay vì cấp phát object mới cho mỗi thao tác. Cách này có thể hữu ích với tài nguyên đắt tiền, có giới hạn hoặc cần quản lý vòng đời rõ ràng, như connection pool, thread pool hoặc buffer lớn được tái sử dụng có kiểm soát.

Với object Java nhỏ, rẻ và ngắn hạn, pooling có thể gây hại:

- Object được giữ reachable lâu hơn, làm tăng live set và có thể bị promotion.
- Pool cần cấu trúc quản lý, đồng bộ hóa, reset trạng thái và eviction.
- Object tái sử dụng có thể giữ reference tới payload cũ nếu reset không đầy đủ.
- Pool dùng chung có thể tạo contention và làm tăng chi phí CPU.
- Kích thước pool quá lớn giữ nhiều object nhàn rỗi trong heap.
- Code trở nên phức tạp hơn và dễ phát sinh lỗi sử dụng đồng thời.

Generational GC thường được tối ưu cho việc cấp phát object ngắn hạn. Do đó, giảm số lần `new` không mặc nhiên làm giảm CPU hoặc latency. Hãy đo allocation rate, GC cost và live set trước khi đưa pooling vào.

### 8.1. Khi nào tái sử dụng hợp lý?

Tái sử dụng có thể đáng cân nhắc khi:

- Tài nguyên có chi phí khởi tạo hoặc cấp phát đáng kể đã được profiler xác nhận.
- Kích thước tài nguyên lớn và việc cấp phát/thu hồi liên tục gây áp lực rõ ràng.
- API hoặc thư viện thiết kế resource theo mô hình acquire/release.
- Có giới hạn pool, ownership, reset và quy tắc concurrency rõ ràng.

Ví dụ, tái sử dụng một buffer I/O lớn trong một worker có thể giảm allocation lớn nếu worker sở hữu buffer trong suốt vòng đời. Cần bảo đảm không chia sẻ buffer đồng thời giữa các tác vụ nếu API không hỗ trợ.

### 8.2. Reset object trước khi trả pool

Nếu object chứa tham chiếu tới dữ liệu request, cần xóa những tham chiếu đó khi trả object về pool. Nếu không, pool có thể giữ cả đồ thị object lớn dù tác vụ đã hoàn tất.

```java
final class RequestBuffer {
    private byte[] payload;
    private Object parsedState;

    void reset() {
        payload = null;
        parsedState = null;
    }
}
```

Ví dụ chỉ minh họa việc xóa reference; trong implementation thật, cần reset toàn bộ trạng thái có thể ảnh hưởng lần sử dụng sau. Nếu reset không đầy đủ, có thể xuất hiện lỗi dữ liệu cũ hoặc rò rỉ thông tin giữa các request.

## 9. Những nguồn giữ object lâu ngoài ý muốn

Một số cấu trúc thường gây retained memory:

- **Static collection:** map hoặc list toàn cục không có giới hạn hoặc không xóa entry.
- **Listener và callback:** đăng ký listener nhưng không hủy khi component kết thúc.
- **ThreadLocal:** thread pool tái sử dụng worker; giá trị trong `ThreadLocal` có thể sống theo vòng đời thread nếu không gọi `remove()`.
- **Queue và future:** task hoàn tất nhưng vẫn được giữ trong queue, completion registry hoặc callback list.
- **Cache không bounded:** dữ liệu mới được thêm liên tục nhưng không có eviction thực sự.
- **Classloader:** plugin hoặc ứng dụng con đã dừng nhưng class, thread, static field hoặc thread context classloader vẫn được tham chiếu.
- **Collection giữ view:** một subList hoặc view có thể giữ collection nền lớn hơn phần dữ liệu caller thực sự cần.
- **Inner class/callback:** object bên trong giữ tham chiếu ngầm tới object bao ngoài, kéo cả đồ thị lớn sống lâu.

### 9.1. ThreadLocal trong thread pool

Thread pool giữ worker thread lâu dài. Nếu mỗi request đặt một object lớn vào `ThreadLocal` mà không xóa, object có thể được giữ suốt vòng đời worker.

```java
private static final ThreadLocal<RequestContext> CONTEXT =
    new ThreadLocal<>();

public void handle(Request request) {
    try {
        CONTEXT.set(buildContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

Đặt `remove()` trong `finally` để đường đi exception cũng dọn giá trị. Điều này đặc biệt quan trọng với thread pool vì worker không kết thúc sau mỗi request.

### 9.2. Listener và lifecycle component

Nếu component đăng ký listener vào một event bus sống lâu hơn, event bus sẽ giữ tham chiếu tới listener và có thể giữ cả component. Khi component dừng, hãy unsubscribe listener và hủy scheduler/callback liên quan. Mỗi thao tác đăng ký nên có đường unregister tương ứng.

## 10. Escape analysis và tối ưu cấp phát của JIT

HotSpot JIT có thể thực hiện escape analysis để xác định object có thoát khỏi phạm vi method hoặc thread hay không. Trong một số trường hợp, compiler có thể loại bỏ việc cấp phát object thực tế và thay các field bằng scalar values (scalar replacement), hoặc loại bỏ một số chi phí đồng bộ hóa liên quan.

Ví dụ khái niệm:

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

Nếu JIT chứng minh `Point` không thoát khỏi method và không cần tồn tại như object quan sát được, compiler có thể tối ưu biểu diễn. Đây là tối ưu phụ thuộc runtime, compiler, profile và code shape; không phải bảo đảm của ngôn ngữ Java rằng mọi object cục bộ đều không cấp phát heap.

Đừng viết code khó đọc chỉ để né `new` với kỳ vọng JIT sẽ tối ưu. Hãy benchmark trong JVM mục tiêu và kiểm tra allocation bằng profiler hoặc JFR. Nếu object thoát ra ngoài qua return, field, collection, callback hoặc thread khác, khả năng tối ưu scalar replacement thường bị hạn chế.

## 11. Đo allocation và retained memory

Để biết object ngắn hạn hay dài hạn đang tạo áp lực, cần kết hợp nhiều công cụ:

| Công cụ/metric | Thông tin cung cấp | Khi nên dùng |
|---|---|---|
| JFR allocation events | Loại object, nơi cấp phát và lượng allocation theo thời gian | Tìm hot allocation sites và allocation rate |
| GC logs | Young/mixed/full collection, pause, occupancy và promotion tùy collector | Xem nhịp GC và xu hướng heap |
| Heap histogram | Số lượng và tổng shallow size theo class | Tìm class chiếm số lượng hoặc dung lượng lớn |
| Heap dump | Đồ thị object và reference tại một thời điểm | Điều tra retained object và memory leak |
| Dominator tree | Object giữ phần lớn đồ thị bộ nhớ phía dưới | Tìm root cause của retained heap |
| Path to GC roots | Đường tham chiếu giữ object sống | Xác định collection, listener, static field hoặc thread giữ object |
| JMX/JVM metrics | Heap used/committed/max, pool usage và GC count/time | Theo dõi xu hướng vận hành |

### 11.1. Shallow size và retained size

**Shallow size** là kích thước bộ nhớ trực tiếp của một object, không tính toàn bộ object mà nó tham chiếu. **Retained size** là lượng bộ nhớ có thể được giải phóng nếu object hoặc nhóm object đó không còn được giữ bởi các đường tham chiếu khác, theo phân tích đồ thị của công cụ.

Một `HashMap` có shallow size tương đối nhỏ nhưng có thể giữ hàng triệu entry và toàn bộ key/value. Khi điều tra leak, retained size và dominator tree thường hữu ích hơn việc chỉ sắp xếp class theo shallow size.

### 11.2. Theo dõi xu hướng sau các chu kỳ tải

Hãy so sánh heap sau GC hoặc live-set estimate tại các thời điểm có workload tương đương. Nếu mức nền tăng qua mỗi chu kỳ và không giảm sau khi request hoàn tất, hãy tìm đường tham chiếu còn giữ object.

Không kết luận leak từ một heap dump duy nhất nếu không biết trạng thái tải, cache warm-up và số request đang hoạt động. Một cache có thể tăng hợp lệ đến capacity rồi ổn định. Điều cần tìm là tăng trưởng không có giới hạn hoặc không tương xứng với workload.

### 11.3. Heap dump trong production

Heap dump có thể tiêu tốn I/O, dung lượng đĩa và thời gian xử lý đáng kể; trong một số môi trường, thao tác này ảnh hưởng tới latency hoặc làm tăng áp lực tài nguyên. Thu thập theo quy trình vận hành, bảo đảm đủ dung lượng và xử lý file dump như dữ liệu có thể chứa thông tin nhạy cảm. Khi có thể, bắt đầu bằng JFR, histogram hoặc metric ít tốn kém hơn để khoanh vùng.

## 12. Ví dụ: phân biệt allocation cao với retained memory tăng

Giả sử một API parse JSON và tạo nhiều DTO tạm. Sau mỗi request, các DTO không còn được tham chiếu. JFR cho thấy allocation rate cao, nhưng heap sau GC ổn định quanh 600 MB. GC chạy thường xuyên ở vùng trẻ nhưng pause thấp và latency đạt SLO.

Đây có thể là allocation churn. Có thể tối ưu parse/copy nếu profiler chỉ ra chi phí CPU hoặc GC đáng kể, nhưng không có bằng chứng về leak chỉ từ allocation rate.

Trong một tình huống khác, API lưu `RequestContext` vào static map theo request ID nhưng không xóa khi hoàn tất. Heap histogram cho thấy số `RequestContext` và object payload tăng theo số request. Heap dump chỉ ra đường tham chiếu từ static map tới các context cũ. Đây là retained memory do vòng đời collection sai.

| Quan sát | Allocation churn | Retained memory/leak |
|---|---|---|
| Allocation rate | Có thể cao | Có thể cao hoặc bình thường |
| Heap sau GC | Thường ổn định | Có xu hướng tăng theo thời gian |
| Object tạm | Nhiều object chết sớm | Object vẫn reachable ngoài dự kiến |
| Bằng chứng chính | Allocation profile/JFR | Dominator tree và path to GC roots |
| Hướng xử lý | Giảm copy hoặc allocation nếu có lợi ích đo được | Sửa ownership, xóa reference, bounded cache/queue hoặc lifecycle |

## 13. Ví dụ thiết kế cache có vòng đời rõ ràng

Một cache theo mã sản phẩm có thể được giới hạn số entry và thời gian lưu. Ví dụ dưới đây dùng cấu trúc đơn giản để minh họa nguyên tắc; ứng dụng thực tế thường nên dùng cache library đã được kiểm chứng về concurrency, eviction và thống kê.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;

final class ProductCache {
    private record Entry(Product value, Instant expiresAt) {}

    private final int maxEntries;
    private final Duration ttl;
    private final LinkedHashMap<String, Entry> entries =
        new LinkedHashMap<>(16, 0.75f, true);

    ProductCache(int maxEntries, Duration ttl) {
        if (maxEntries <= 0) throw new IllegalArgumentException();
        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("ttl must be positive");
        }
        this.maxEntries = maxEntries;
        this.ttl = ttl;
    }

    synchronized Product get(String key) {
        Entry entry = entries.get(key);
        if (entry == null) return null;
        if (Instant.now().isAfter(entry.expiresAt())) {
            entries.remove(key);
            return null;
        }
        return entry.value();
    }

    synchronized void put(String key, Product value) {
        entries.put(key, new Entry(value, Instant.now().plus(ttl)));
        while (entries.size() > maxEntries) {
            String eldest = entries.keySet().iterator().next();
            entries.remove(eldest);
        }
    }
}
```

Ví dụ dùng `record` cho `Entry`, nên cần Java 16 trở lên; `Product` là kiểu dữ liệu nghiệp vụ do ứng dụng định nghĩa. Ví dụ này minh họa giới hạn số entry và TTL khi đọc. Nó chưa phải implementation production hoàn chỉnh: entry hết hạn chỉ được xóa khi key đó được đọc lại hoặc bị eviction; không có cleanup định kỳ; phương thức đồng bộ có thể tạo contention; và giới hạn số entry không đảm bảo giới hạn byte nếu kích thước `Product` biến động lớn. Trong hệ thống thật, cân nhắc maximum weight/size, expiry policy, invalidation và metric của cache. Nên inject `Clock` hoặc ticker để kiểm thử thời gian hết hạn một cách xác định và tránh gắn logic kiểm thử với đồng hồ hệ thống.

## 14. Ngân sách heap và concurrency

Số object sống cùng lúc phụ thuộc concurrency. Nếu mỗi request giữ trung bình 1,5 MiB dữ liệu tạm và có 200 request đồng thời, riêng phần dữ liệu theo request có thể chiếm khoảng:

\[
200 \times 1.5\text{ MiB} = 300\text{ MiB}
\]

Con số này chưa gồm object header, collection overhead, bản sao, thread stack, cache và live set nền. Payload lớn hoặc request chờ lâu có thể làm mức sử dụng đỉnh tăng đáng kể.

Để lập ngân sách heap:

1. Đo live set nền sau warm-up với cache ở trạng thái đại diện.
2. Đo allocation và retained memory trung bình theo request hoặc task.
3. Ước lượng số request đồng thời tối đa và các payload lớn.
4. Tính overhead của collection, object graph và bản sao dữ liệu.
5. Dành headroom cho burst, GC evacuation/copying và biến động workload.
6. Kiểm chứng bằng load test ở concurrency mục tiêu và quan sát p95/p99, GC và heap occupancy.

Không đặt `-Xmx` bằng toàn bộ memory limit của container. Tiến trình còn cần metaspace, code cache, thread stack, direct buffer, JNI/native memory và các vùng native khác. Heap budget phải nằm trong tổng memory budget của container với headroom phù hợp.

## 15. Quy trình điều tra khi heap tăng dần

1. **Xác định workload:** so sánh cùng endpoint, payload, concurrency và thời gian chạy.
2. **Đọc heap metrics:** heap used/committed/max, live-set estimate, allocation rate và GC activity.
3. **Phân biệt trước/sau GC:** xác định tăng trưởng đến từ object tạm hay object còn sống.
4. **Tìm class nổi bật:** dùng JFR allocation hoặc histogram để tìm loại object tăng nhanh.
5. **Tìm owner:** dùng heap dump, dominator tree và path to GC roots để xác định ai đang giữ object.
6. **Kiểm tra vòng đời:** cache, queue, listener, static collection, session, ThreadLocal và callback.
7. **Sửa điểm giữ reference:** thêm eviction/expiry, remove/unregister, bounded queue hoặc kết thúc scope đúng lúc.
8. **Kiểm chứng:** chạy lại workload tương đương và xác nhận live set trở về mức dự kiến, không chỉ heap used giảm tức thời.

Nếu heap tăng do allocation churn, hãy profile CPU và GC trước khi tối ưu. Nếu heap tăng do retained memory, tăng heap chỉ trì hoãn thời điểm cạn bộ nhớ mà không giải quyết nguyên nhân.

## 16. Những sai lầm thường gặp

- **Cố giảm mọi object allocation:** có thể làm code phức tạp hơn trong khi generational GC xử lý object ngắn hạn hiệu quả.
- **Đồng nhất allocation rate với leak:** allocation cao có thể đi cùng live set ổn định.
- **Đồng nhất object reachable với object còn cần:** static map, listener hoặc ThreadLocal có thể giữ object quá lâu.
- **Dùng cache không giới hạn:** số entry tăng theo thời gian và chiếm heap nền.
- **Tăng queue để hấp thụ tải:** backlog giữ payload và object graph lâu hơn, làm heap tăng.
- **Pool mọi object nhỏ:** pooling có thể tăng retained memory, contention và chi phí reset.
- **Chỉ xem shallow size:** object nhỏ có thể giữ một đồ thị lớn.
- **Dùng `System.gc()` để kiểm tra leak:** full GC không thay thế phân tích reference và có thể làm nhiễu hệ thống.
- **Gán biến cục bộ thành `null` hàng loạt:** không thay thế việc sửa collection hoặc owner đang giữ reference.
- **Không xóa ThreadLocal trong worker pool:** giá trị có thể tồn tại qua nhiều request.
- **Chỉ đo một lần:** cache warm-up và tải không đại diện có thể tạo kết luận sai.

## 17. Nguyên tắc áp dụng

- Xem vòng đời object theo scope nghiệp vụ: request, task, session, tenant, component hoặc ứng dụng.
- Dùng allocation rate để hiểu tốc độ tạo object và live set để hiểu lượng object còn được giữ.
- Không coi GC eligible là đã được thu hồi; không dùng GC làm tín hiệu kết thúc nghiệp vụ.
- Cho dữ liệu sống lâu một owner, bound, expiry, eviction và invalidation rõ ràng.
- Giữ tham chiếu của object tạm trong phạm vi cần thiết; tránh copy payload lớn không cần.
- Chỉ dùng object pooling khi profiling cho thấy lợi ích và có quy tắc reset/ownership/concurrency rõ ràng.
- Xóa ThreadLocal, listener và registry entry khi scope kết thúc.
- Dùng JFR, GC logs, histogram, heap dump và path to GC roots theo đúng mục tiêu điều tra.
- Tính heap budget cùng concurrency, payload, live set và memory limit container.
- Kiểm chứng thay đổi bằng workload đại diện và xu hướng sau nhiều chu kỳ tải.

Phân biệt object ngắn hạn, dữ liệu sống lâu và object bị giữ ngoài ý muốn giúp tối ưu heap đúng nguyên nhân. Khi allocation rate, live set và vòng đời tham chiếu được quan sát cùng nhau, ứng dụng có thể tận dụng GC cho object tạm, giữ dữ liệu cần thiết trong giới hạn và tránh để heap tăng không kiểm soát.
