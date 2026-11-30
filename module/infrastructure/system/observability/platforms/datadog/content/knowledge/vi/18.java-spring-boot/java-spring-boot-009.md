# Quan sát Executor, CompletableFuture và reactive context

## 1. Mục tiêu học tập

Trong Java, một yêu cầu có thể bắt đầu ở thread HTTP, đưa việc vào Executor, tiếp tục qua nhiều CompletableFuture rồi gọi một thư viện reactive. Tên thread thay đổi nhưng công việc vẫn thuộc cùng một hành trình nghiệp vụ. Ngược lại, một thread trong pool có thể lần lượt phục vụ hàng nghìn yêu cầu không liên quan. Quan sát đúng đòi hỏi phân biệt hai điều đó.

Sau bài này, bạn có thể:

- Mô tả các ranh giới cần truyền ngữ cảnh trong Executor, chuỗi CompletableFuture và pipeline reactive.
- Phân biệt span đang active trên một thread với quan hệ nhân quả giữa các span trong trace.
- Tách thời gian chờ tài nguyên, thời gian chạy tác vụ và thời gian chờ toàn bộ kết quả.
- Giải thích Reactor Context theo subscription và sự khác biệt với ThreadLocal hoặc MDC.
- Điều tra trace bị tách, log thiếu liên kết, thread pool đầy và reactive pipeline chưa thực sự chạy.
- Thiết kế bài kiểm chứng có lỗi, timeout, hủy và tái sử dụng thread; kiểm soát dữ liệu cùng chi phí thu thập.

Phạm vi là ứng dụng Java hoặc Spring Boot được quan sát bằng Datadog. Khả năng tự truyền context phụ thuộc tổ hợp JDK, tracer, framework và thư viện thực tế. Các ví dụ chỉ ra điều cần kiểm chứng; chúng không khẳng định một phiên bản tracer tự hỗ trợ mọi Executor hoặc reactive publisher.

## 2. Thread, tác vụ và trace là ba cách nhìn khác nhau

Một thread là nơi chạy mã tại một thời điểm. Một tác vụ là đơn vị công việc được ứng dụng lập lịch. Một trace mô tả quan hệ giữa các hoạt động có liên quan trong một lần xử lý. Ba khái niệm này không có quan hệ một đối một.

Ví dụ, yêu cầu tính báo giá có thể tạo hai tác vụ chạy song song: đọc chính sách và lấy giá. Chúng có thể chạy trên hai worker của cùng pool. Sau đó một callback tổng hợp kết quả chạy trên worker vừa hoàn tất tác vụ cuối cùng. Cả ba hoạt động có thể thuộc một trace, dù không dùng cùng thread.

| Khái niệm | Nó giúp trả lời | Điều không nên suy ra |
|---|---|---|
| Thread và stack | Mã nào đang chạy hoặc đang chờ ở thời điểm lấy mẫu? | Một thread luôn thuộc một request |
| Executor task | Công việc nào được đưa vào hàng đợi và chạy khi nào? | Mỗi task tự động tạo một span riêng |
| CompletableFuture | Kết quả nào hoàn tất, phụ thuộc kết quả nào? | Mỗi future tương ứng một thread mới |
| Span | Một hoạt động được đo trong khoảng thời gian nào? | Span tồn tại nghĩa là nó active trên mọi thread |
| Trace context | Định danh và thông tin cần để liên kết hoạt động | Toàn bộ dữ liệu request cần được sao chép |
| Reactor Context | Dữ liệu theo subscription mà operator có thể truy cập | Một bản đồ ThreadLocal chung cho cả ứng dụng |

Đừng dùng tên thread làm khóa liên kết chính giữa logs và traces. Tên thread có ích để điều tra pool hoặc scheduler, nhưng trace ID và span ID phải đến từ ngữ cảnh đúng của lần thực thi.

## 3. Nhìn thấy các ranh giới bất đồng bộ

```mermaid
flowchart LR
    H[HTTP request] --> S[Submit task]
    S --> Q[Hàng đợi Executor]
    Q --> W[Worker thực thi]
    W --> F[Future hoàn tất]
    F --> C[Callback hoặc bước phụ thuộc]
    C --> R[Hoàn tất kết quả request]
    H -. quan hệ nhân quả .-> W
    W -. ngữ cảnh cần tiếp nối .-> C
```

Sơ đồ mô tả một hướng xử lý, không quy định mọi thành phần phải có span. HTTP instrumentation có thể tạo entry span; JDBC hoặc HTTP client instrumentation có thể tạo dependency span bên trong worker. Việc lập lịch tác vụ có thể được tracer xử lý để duy trì context mà không hiển thị một span mới cho từng task.

Có ba câu hỏi riêng ở mỗi cạnh:

1. Công việc đã được lập lịch hoặc được subscribe chưa?
2. Khi công việc chạy, nó có nhận đúng context của lần xử lý không?
3. Các hoạt động có ý nghĩa bên trong có được đo và gửi về Datadog không?

Nếu tác vụ không bao giờ chạy vì bị từ chối, bạn sẽ không tìm được span của phần thân tác vụ. Nếu tác vụ chạy nhưng không có dependency nào được instrument và bạn không tạo span nghiệp vụ, việc không thấy span riêng cũng chưa chứng minh mất context.

## 4. Xác định tổ hợp đang quan sát

Trước khi giải thích một trace, ghi lại cấu hình của môi trường:

| Thành phần | Thông tin cần ghi nhận |
|---|---|
| Runtime | JDK, bản phân phối, tham số JVM |
| Ứng dụng | Spring Boot, Spring MVC hay WebFlux, cách đóng gói |
| Tracer | Phiên bản Java tracer, cách nạp agent, cấu hình bật hoặc tắt integration |
| Concurrency | Loại Executor, wrapper riêng, common pool, scheduler |
| Reactive | Reactor hoặc thư viện khác, phiên bản và client sử dụng |
| Telemetry khác | MDC, logging framework, Micrometer, integration giám sát JVM |
| Định danh | `service`, `env`, `version` và môi trường thử nghiệm |

Spring Boot là nền tảng cấu hình ứng dụng; nó không bảo đảm mọi thư viện bất đồng bộ đều có cùng cơ chế truyền context. Spring MVC cũng có thể dùng CompletableFuture hoặc task nền. WebFlux có thể gặp mã blocking bị đặt trên scheduler không phù hợp. Cần quan sát đường chạy cụ thể.

Đặc biệt, wrapper nội bộ, custom publisher hoặc cơ chế chạy tác vụ ngoài integration được hỗ trợ có thể thay đổi khả năng tự tiếp nối context. Chưa nên thêm mã truyền context thủ công khi chưa biết integration hiện tại đã làm gì.

## 5. Executor: đo cả thời gian chờ lẫn thời gian thực thi

Với một tác vụ được chấp nhận, đặt các mốc:

- `t_submit`: ứng dụng gửi tác vụ.
- `t_start`: worker bắt đầu chạy phần thân tác vụ.
- `t_end`: phần thân tác vụ kết thúc.
- `t_observed`: bên chờ hoặc callback xử lý được kết quả.

Khi dùng cùng một đồng hồ đơn điệu trong JVM để đo khoảng thời gian:

```text
submit_to_start = t_start - t_submit
execution_time = t_end - t_start
submit_to_end  = t_end - t_submit
```

`submit_to_start` là thời gian từ lúc gửi đến lúc bắt đầu chạy. Nó có thể gồm chờ hàng đợi, chi phí lập lịch và các trì hoãn trước thực thi. Đừng gọi toàn bộ khoảng này là thời gian CPU hoặc suy ra nó chỉ phản ánh độ dài hàng đợi.

Ví dụ:

```text
0 ms       submit
600 ms     task bắt đầu
680 ms     JDBC query kết thúc
700 ms     task kết thúc
710 ms     callback tổng hợp được kết quả
```

JDBC span 80 ms có thể hoàn toàn chính xác, trong khi người dùng chờ hơn 700 ms. Nếu chỉ tối ưu câu SQL, bạn có thể bỏ qua 600 ms chờ worker. Khoảng 10 ms cuối cũng có thể liên quan đến lập lịch callback hoặc công việc tổng hợp, tùy code.

Các mốc của nhiều tác vụ chạy song song không cộng tuyến tính thành thời gian request. Hai tác vụ mỗi tác vụ 400 ms có thể chồng lấn gần hết; request thường chờ đường phụ thuộc dài nhất cùng phần điều phối. Hãy xem waterfall và dependency thay vì cộng mọi duration.

## 6. Metrics cần có quanh thread pool

Các số đo sau là tên khái niệm. Chúng không phải cam kết tên metric hoặc khẳng định Java tracer tự xuất mọi metric đó. Cần xác định nguồn thu thập từ ứng dụng, Micrometer/JMX hoặc integration phù hợp.

| Số đo | Giá trị điều tra |
|---|---|
| Số worker active | Pool đang sử dụng bao nhiêu worker |
| Kích thước pool và giới hạn | Pool còn khả năng mở rộng theo cấu hình không |
| Số task đang chờ | Áp lực tích lũy trong queue |
| Thời gian submit đến start | Người dùng chịu bao nhiêu trì hoãn trước thực thi |
| Thời gian chạy task | Công việc bên trong thực sự kéo dài bao lâu |
| Task completed và submitted | Tốc độ công việc đi vào và đi ra |
| Task rejected | Công việc bị từ chối do chính sách hoặc shutdown |
| Timeout và cancellation | Bên gọi bỏ chờ hoặc yêu cầu dừng bao nhiêu lần |

Đọc các số đo cùng nhau. Queue đang tăng trong khi worker active chạm giới hạn gợi ý thiếu năng lực xử lý so với lưu lượng đến, nhưng nguyên nhân có thể là dependency chậm, blocking, khóa hoặc CPU. Thêm worker có thể chỉ làm database bị quá tải sớm hơn.

Với ThreadPoolExecutor, chính sách từ chối cũng thay đổi điều người dùng trải nghiệm. Một chính sách có thể báo lỗi; một chính sách khác có thể chạy công việc trên thread gọi. Trường hợp chạy trên thread gọi làm đường thực thi thay đổi, nên giả định “submit luôn trả về ngay” không còn đúng trong mọi tình huống.

Tránh coi hàng đợi không giới hạn là cách giải quyết tải. Nó có thể chuyển lỗi từ chối sớm thành độ trễ kéo dài, tăng bộ nhớ và công việc đã hết giá trị nhưng vẫn đang chờ.

## 7. Context được capture và activate ở hai thời điểm khác nhau

Có thể hình dung cơ chế tiếp nối context theo bốn bước:

```text
Khi lập lịch:
    chụp ngữ cảnh logic thích hợp của công việc

Khi tác vụ bắt đầu chạy:
    kích hoạt ngữ cảnh đó trong phạm vi thực thi
    chạy phần thân tác vụ

Khi tác vụ kết thúc, kể cả có lỗi:
    khôi phục ngữ cảnh trước đó của worker
```

Đây là mã giả mô tả nguyên tắc, không phải API Datadog để sao chép vào ứng dụng.

Capture không đồng nghĩa giữ một scope active từ thread gửi sang thread nhận. Scope gắn với phạm vi thực thi và cần được đóng đúng nơi. Việc kích hoạt context phải được dọn dẹp cả khi mã ném exception. Nếu không, worker tái sử dụng có thể mang context của request A vào request B.

Một lỗi khác là capture context quá sớm khi khởi tạo singleton hoặc khi dựng sẵn một task dùng lại. Context đó có thể rỗng hoặc thuộc một lần xử lý khác. Đơn vị cần xem xét là lần thực thi của công việc, không chỉ đối tượng Runnable được tạo ở đâu.

ThreadLocal thông thường chỉ lưu dữ liệu theo thread hiện tại. Nó không tự cung cấp quy tắc truyền ngữ cảnh qua pool hoặc publisher. InheritableThreadLocal cũng không giải quyết tổng quát việc pool tái sử dụng các thread đã tạo trước request.

Nếu cần instrumentation thủ công, dùng API và hướng dẫn phù hợp với tracer đang chạy, xác định rõ quyền sở hữu span, activation scope và cleanup. Không tự gắn lại trace ID hoặc span ID bằng chuỗi lấy từ log để “vá” cây trace.

## 8. Quan sát một tác vụ gửi vào Executor

Đoạn mã sau thể hiện vị trí lập lịch và vị trí công việc chạy. Các phương thức nghiệp vụ và xử lý lỗi là phần ứng dụng cần cung cấp; đây không phải một chương trình hoàn chỉnh.

```java
Future<OrderResult> future = orderExecutor.submit(() -> {
    return loadAndPriceOrder(orderId);
});
```

Cần kiểm chứng ít nhất ba kết quả:

1. Trong task, các JDBC hoặc HTTP client span được hỗ trợ có nối vào đúng trace của yêu cầu đã gửi task không?
2. Khi `loadAndPriceOrder` ném lỗi, thành phần nào nhận lỗi và biến nó thành kết quả mà người dùng nhìn thấy?
3. Sau khi task kết thúc, worker có bị dính context khi chạy task của request tiếp theo không?

Với `submit`, lỗi của Callable được phản ánh qua Future. Nếu ứng dụng bỏ qua Future và không có đường quan sát lỗi khác, lỗi nghiệp vụ có thể không đi tới nơi xử lý mong muốn. Không nên suy ra không có stack trace trong log nghĩa là task thành công.

Việc gọi `future.get()` tạo một điểm chờ blocking. Đặt nó ngay trên thread xử lý request có thể làm ứng dụng vẫn chờ toàn bộ tác vụ dù đã dùng pool khác. Khi điều tra, đo thread đang chờ, queue của pool nhận task và dependency bên trong. Chuyển việc sang một Executor không tự làm tổng thời gian biến mất.

Đối với fire-and-forget, cần có cơ chế ghi nhận hoàn tất và thất bại riêng. HTTP đã trả 202 hoặc 200 không chứng minh công việc nền đã hoàn tất. Nếu công việc phải tồn tại qua restart hoặc có cơ chế giao lại đáng tin cậy, một task trong bộ nhớ không tự cung cấp đặc tính đó.

## 9. CompletableFuture là đồ thị phụ thuộc kết quả

CompletableFuture giúp biểu diễn các bước phụ thuộc, không phải bản đồ cố định của thread. Đặc điểm quan trọng khi đọc code:

| Cách kết hợp | Ý nghĩa cần quan sát |
|---|---|
| `thenApply` | Biến đổi kết quả thành một giá trị mới |
| `thenCompose` | Nối một bước trả về CompletionStage khác |
| Biến thể `Async` | Có thêm ranh giới lập lịch bất đồng bộ |
| `thenCombine` | Kết hợp kết quả của hai nhánh |
| `allOf` | Future điều phối hoàn tất khi các future đầu vào đã hoàn tất |
| `whenComplete` | Quan sát kết quả hoặc lỗi của một stage |
| `handle` hoặc `exceptionally` | Có thể chuyển lỗi thành kết quả hoặc một nhánh phục hồi |

Callback không có hậu tố `Async` có thể chạy trên thread hoàn tất stage hoặc một thread gọi thao tác completion phù hợp với trạng thái và cách đăng ký. Đừng dựa vào tên thread cụ thể mà một lần chạy thử tình cờ cho thấy.

Với biến thể `Async` không truyền Executor, ứng dụng đang để implementation dùng cơ chế thực thi mặc định tương ứng. Không nên mặc định đó là pool dành riêng cho công việc I/O của dịch vụ. Khi cần kiểm soát tài nguyên và quan sát rõ tải, xem xét Executor tường minh cùng chính sách lifecycle phù hợp.

Chọn Executor tường minh không tự bảo đảm context tracing. Tracer vẫn cần hỗ trợ đường lập lịch đó, hoặc ứng dụng phải có cơ chế tiếp nối đúng theo integration được chọn.

## 10. Đọc một chuỗi CompletableFuture theo từng ranh giới

Ví dụ dưới đây nhấn mạnh các điểm chuyển giao. `fetchOrder`, `calculatePrice`, `renderResponse` và `recordOutcome` là phương thức nghiệp vụ của ứng dụng.

```java
CompletableFuture<Response> result =
    CompletableFuture
        .supplyAsync(() -> fetchOrder(orderId), ioExecutor)
        .thenCompose(order ->
            CompletableFuture.supplyAsync(
                () -> calculatePrice(order), pricingExecutor))
        .thenApply(price -> renderResponse(price))
        .whenComplete((response, error) ->
            recordOutcome(response, error));
```

Hãy đọc lần lượt:

- Việc gửi sang `ioExecutor` là ranh giới đầu tiên; queue wait có thể xảy ra trước `fetchOrder`.
- `thenCompose` đăng ký bước tiếp tục dựa trên kết quả. Phần tính giá lại được gửi sang `pricingExecutor`.
- `thenApply` không chỉ định pool riêng. Cần xem nó có công việc đáng kể hay thao tác blocking nào không.
- `whenComplete` cũng là một stage trong chuỗi trả về; nếu callback này tự ném exception, kết quả của chuỗi có thể thay đổi. Mã quan sát kết quả cần được thiết kế cẩn thận.

Nếu chỉ thấy span của `fetchOrder`, có nhiều khả năng: nhánh sau không chạy do lỗi, kết quả đã bị hủy, phần tính giá không tạo span, hoặc context bị mất. Trước hết hãy xác nhận stage đã chạy và có công việc được instrument, rồi mới kết luận tracer thiếu propagation.

Không bọc mọi dòng code vào span để ép cây trace trông đầy hơn. Chọn các bước nghiệp vụ đủ ý nghĩa hoặc ranh giới có thời gian chờ cần đo; giữ số lượng và tên operation ổn định.

## 11. Song song, lỗi, timeout và hủy

Hai nhánh song song có thể hoàn tất ở hai thời điểm khác nhau. Với `allOf`, việc một nhánh thất bại không nên được hiểu là các nhánh còn lại đã tự động ngừng hoạt động. Việc hủy future điều phối cũng không phải một cơ chế hủy tổng quát cho mọi I/O hoặc công việc downstream.

Tương tự, một timeout của Future có thể chỉ làm bên gọi dừng chờ hoặc làm stage hoàn tất theo đường timeout. Nó không bảo đảm câu SQL, HTTP call hay tác vụ nền đã dừng. Cần kiểm tra deadline và cancellation của từng client hoặc framework liên quan.

| Tình huống | Dữ liệu cần có |
|---|---|
| Một nhánh lỗi | Loại lỗi, stage phát sinh, nhánh phục hồi và kết quả cuối |
| Bên gọi timeout | Mốc bắt đầu chờ, giới hạn thời gian, việc downstream có tiếp tục không |
| Future bị cancel | Nơi yêu cầu hủy, trạng thái các công việc liên quan |
| Task bị rejected | Pool, chính sách từ chối, kết quả trả về cho người gọi |
| Retry thành công | Số lần thử, tổng thời gian và nguyên nhân lần thử trước |

`exceptionally` trả về một giá trị dự phòng có thể làm future cuối thành công dù một dependency đã lỗi. Khi đó cần phân biệt lỗi kỹ thuật của lần gọi dependency với trạng thái nghiệp vụ cuối cùng. Traces, logs và metrics nên cho phép nhận ra cả hai mà không đếm một lần lỗi thành nhiều sự cố độc lập.

Cũng cần theo dõi công việc còn chạy sau timeout. Chúng vẫn dùng kết nối, worker và CPU. Nhiều request hết hạn nhưng để lại công việc phía sau có thể làm pool tiếp tục đầy dù lưu lượng người dùng đã giảm.

## 12. Reactive: assembly khác execution

Trong Reactor, khai báo một chuỗi operator thường là dựng pipeline. Với nhiều nguồn lazy, công việc chỉ bắt đầu khi có subscription và demand phù hợp. Nguồn hot, cache hoặc side effect xảy ra ngay trong mã dựng pipeline có hành vi khác; cần biết publisher đang dùng thuộc loại nào.

```java
Mono<Order> pipeline = repository.findOrder(orderId)
    .map(this::normalizeOrder);
```

Chỉ nhìn đoạn gán biến chưa đủ để khẳng định truy vấn đã chạy. Trong WebFlux, framework thường quản lý subscription của giá trị trả về. Tự gọi `subscribe()` trong handler chỉ để “cho chắc nó chạy” có thể tạo một luồng xử lý riêng, lỗi riêng và vòng đời tách khỏi response.

Một publisher cũng có thể được subscribe nhiều lần. Retry hoặc repeat có thể tạo thêm lần thực thi, tùy operator và vị trí đặt. Vì vậy, đếm số lần assembly, số lần subscription, số lần gọi dependency và số request HTTP là các phép đếm khác nhau.

Khi thiếu span, hỏi trước: pipeline đã được subscribe chưa, có demand không, có hủy sớm không, có nhánh điều kiện nào khiến dependency không chạy không? Sau đó mới kiểm tra propagation và instrumentation.

## 13. Reactor Context thuộc subscription

Reactor Context là dữ liệu gắn với subscription mà các operator có thể truy cập theo quy tắc của Reactor. Nó không gắn cố định với một thread; scheduler có thể đổi thread trong khi cùng một subscription vẫn tiếp tục.

Ví dụ dùng API Reactor có `deferContextual`:

```java
Mono<String> message = Mono.deferContextual(context -> {
    String requestKey = context.getOrDefault("requestKey", "missing");
    return Mono.just("processing:" + requestKey);
}).contextWrite(context -> context.put("requestKey", "demo-a"));
```

Ví dụ minh họa dữ liệu ứng dụng; `requestKey` không phải trace context Datadog và không phải hướng dẫn đặt ID request thành metric tag.

Các điểm cần hiểu:

- Context được truyền theo quá trình subscription, nên vị trí `contextWrite` trong chuỗi có ý nghĩa đối với operator nhìn thấy giá trị.
- Context là bất biến theo thao tác cập nhật: cập nhật tạo ra context mới trong phạm vi tương ứng, không sửa một bản đồ toàn cục.
- `deferContextual` đọc context khi subscription diễn ra, giúp tránh đọc nhầm context lúc dựng pipeline.
- Các subscriber khác nhau có thể có context khác nhau dù dùng cùng đối tượng pipeline.

Không đặt một biến mutable dùng chung bên ngoài pipeline rồi coi đó là context theo request. Khi có nhiều subscription đồng thời, dữ liệu có thể bị ghi đè hoặc chia sẻ sai. Cũng không cất toàn bộ đối tượng HTTP request, body hoặc dữ liệu nhạy cảm vào context chỉ để liên kết trace.

## 14. Chuyển scheduler không có nghĩa là mất context

`publishOn` và `subscribeOn` tác động đến cách thực thi pipeline ở các vị trí và giai đoạn khác nhau. Chúng không phải lệnh “tạo trace mới”. Việc đổi thread cũng không tự chứng minh context đã mất.

Điều cần kiểm tra là integration tracing có tiếp nối context qua các operator và client đang dùng không. Reactor Context của ứng dụng, trace context của tracer và MDC của logging là các cơ chế khác nhau; có cầu nối giữa chúng hay không phụ thuộc cấu hình và phiên bản cụ thể.

Một tình huống thường gặp:

```text
HTTP entry span liên kết đúng dependency spans
nhưng log trong callback thiếu trace ID
```

Trường hợp này có thể liên quan đến log injection, MDC, vị trí callback hoặc format log. Nó không đủ để kết luận toàn bộ reactive tracing bị hỏng. Ngược lại, log có cùng một chuỗi request ID do ứng dụng truyền tay cũng không chứng minh các span đã có quan hệ đúng.

Nếu phải gọi API blocking trong luồng reactive, cần cơ chế điều phối tài nguyên phù hợp với workload và framework. Chuyển nó sang scheduler khác có thể tránh chặn thread xử lý sự kiện, nhưng vẫn phải quản lý giới hạn worker, hàng đợi, deadline và dependency. Scheduler có tên dành cho blocking cũng không tạo ra tài nguyên vô hạn.

Tránh gọi `block()` hoặc `join()` ở vị trí có thể chặn thread cần thiết để công việc hoàn tất. Một pipeline phản ứng chậm có thể xuất phát từ thiếu tài nguyên hoặc deadlock do cách chờ, không phải lỗi context.

## 15. Vòng đời span khi công việc kéo dài hơn HTTP request

Một span có thời điểm bắt đầu và kết thúc. Context đã được truyền sang công việc khác không đồng nghĩa HTTP span phải giữ active đến khi mọi công việc nền kết thúc. Quan hệ nhân quả và thời gian tồn tại là hai khía cạnh riêng.

Ví dụ HTTP chấp nhận yêu cầu rồi trả kết quả trước khi task nền hoàn tất. Cần quyết định rõ điều gì được đo:

- Thời gian tiếp nhận yêu cầu HTTP.
- Thời gian xếp hàng và xử lý công việc nền.
- Thời gian đến khi trạng thái nghiệp vụ hoàn thành hoặc thất bại.

Không kéo dài entry span tùy tiện chỉ để bao mọi background task. Cũng không đánh dấu công việc hoàn tất ngay khi submit thành công. Nếu cần một span nghiệp vụ thủ công, ranh giới kết thúc phải khớp với mục tiêu đo và đường lỗi, hủy, từ chối đều cần được xử lý.

Đối với công việc chạy lâu hoặc giao qua hệ thống khác, lựa chọn quan hệ parent, link hoặc trace riêng cần theo ngữ nghĩa nghiệp vụ và khả năng được hỗ trợ. Không sửa ID để ép mọi thứ nằm trong một trace vô hạn.

Một trace được hiển thị không đầy đủ còn có thể chịu ảnh hưởng bởi sampling, giới hạn thu thập, thời gian tìm kiếm hoặc dữ liệu chưa tới. Hãy dùng trạng thái tác vụ, logs và metrics để xác nhận công việc thực sự chạy, thay vì dùng duy nhất việc “có thấy span trong Explorer hay không”.

## 16. Quy trình điều tra trace bị tách hoặc nối sai

Thực hiện với lưu lượng nhỏ, định danh môi trường rõ và cấu hình có thể đối chiếu:

1. Chọn một request có đường chạy biết trước, ghi nhận thời gian, service, env và version.
2. Xác nhận HTTP entry span tồn tại và dependency thật sự được gọi.
3. Đánh dấu ranh giới cuối còn liên kết đúng và ranh giới đầu mất liên kết: submit, callback, chuyển scheduler hay custom publisher.
4. Kiểm tra tracer được nạp từ lúc JVM khởi động, integration liên quan và tổ hợp phiên bản.
5. Tìm wrapper nội bộ, task được tái sử dụng, context capture quá sớm hoặc instrumentation thủ công trùng lặp.
6. Chạy hai request đồng thời với dữ liệu phân biệt được; xác nhận chúng không dùng nhầm context của nhau.
7. Chạy tiếp request khác trên pool đã tái sử dụng để phát hiện cleanup thiếu.
8. Đối chiếu logs của tracer, trạng thái ứng dụng, Agent và kết quả gửi telemetry trước khi kết luận.

| Hiện tượng | Hướng kiểm tra đầu tiên |
|---|---|
| Worker không có span riêng | Task có tạo hoạt động được instrument hoặc custom span không |
| Dependency thành trace rời | Integration, propagation qua ranh giới thực thi, manual instrumentation |
| Request B dính ID request A | Scope cleanup, MDC lifecycle, mutable context dùng chung |
| Chỉ lỗi sau khi thêm wrapper | Wrapper thay đổi loại task, thời điểm capture hoặc cách delegate |
| Span kết thúc sớm | Vị trí finish, completion stage đang được theo dõi, công việc còn chạy |
| Không thấy span khi timeout | Task có bắt đầu không, có bị hủy trước không, sampling và delivery |
| Chỉ log mất liên kết | Log injection, MDC, format log, vị trí thực thi callback |

Đừng sửa bằng cách lưu một span active vào static field hoặc dùng một global ThreadLocal cho mọi công việc. Những cách này có thể làm một lần thử đơn giản trông đúng nhưng tạo rò ngữ cảnh khi có concurrency.

## 17. Tình huống: latency tăng nhưng JDBC vẫn nhanh

Một dịch vụ báo giá có P95 HTTP tăng từ 200 ms lên 1,5 giây. JDBC spans vẫn khoảng 40–70 ms. Đội vận hành ban đầu nghi rằng Datadog đo thiếu thời gian database.

Dữ liệu bổ sung cho thấy:

- HTTP request gửi việc vào một Executor dùng chung với một tác vụ đồng bộ dữ liệu.
- Worker active thường xuyên đạt giới hạn.
- Số task chờ và thời gian submit đến start cùng tăng.
- JDBC duration trong những task đã bắt đầu không tăng tương ứng.
- Một số request timeout, nhưng task của chúng vẫn tiếp tục chạy.

Giả thuyết phù hợp hơn là công việc đang chờ tài nguyên thực thi, cộng với công việc quá hạn chưa được dừng. Vẫn cần điều tra vì sao worker bị chiếm lâu: đồng bộ dữ liệu, I/O, khóa hay CPU. Không thể chỉ từ queue tăng mà kết luận phải tăng pool.

Hướng xử lý có thể gồm tách workload theo mục tiêu tài nguyên, giới hạn hàng đợi, áp dụng deadline và kiểm soát tải. Mỗi thay đổi cần theo dõi cả lỗi, throughput, queue wait, dependency và kết quả nghiệp vụ. P95 HTTP giảm do hệ thống từ chối nhiều request hơn chưa phải bằng chứng mọi mục tiêu đã cải thiện.

## 18. Bài thực hành có kiểm soát

Dùng môi trường thử nghiệm, dữ liệu giả và giới hạn tải nhỏ. Chuẩn bị một endpoint hoặc luồng nghiệp vụ cho từng trường hợp; chưa cần gắn span vào mọi task.

| Trường hợp | Hành vi tạo ra | Bằng chứng cần quan sát |
|---|---|---|
| Executor bình thường | Task gọi một dependency có instrumentation | Trace liên kết đúng và task hoàn tất |
| Hàng đợi có chờ | Một ít task chậm chiếm worker | Submit-to-start tăng, không gán nhầm thành query time |
| Task lỗi | Ném lỗi trong Callable hoặc supplier | Future/stage phản ánh lỗi, ứng dụng xử lý đúng |
| Callback Async | Chuyển một bước sang Executor khác | Quan hệ trace và pool thực thi được xác nhận |
| Hai nhánh song song | Hai dependency có độ trễ khác nhau | Span chồng lấn và thời gian request phù hợp |
| Phục hồi lỗi | Một stage trả fallback | Dependency lỗi nhưng kết quả cuối có ngữ nghĩa rõ |
| Timeout | Bên gọi dừng chờ trước downstream | Biết downstream đã dừng hay còn chạy |
| Reactor đổi scheduler | Pipeline chạy qua một scheduler boundary | Đúng subscription, không nối nhầm request |
| Nhiều request | Hai context chạy đồng thời rồi tái sử dụng pool | Không dính context hoặc MDC giữa các request |

Không tăng tải vô hạn để làm queue đầy. Có thể dùng ít worker và số tác vụ giới hạn trong cấu hình lab, đồng thời có thời hạn chờ và cách dọn tài nguyên. Executor do ứng dụng tạo cần được quản lý shutdown; tài nguyên do framework quản lý phải theo lifecycle tương ứng.

Ghi kết quả bằng mốc thời gian và kết quả quan sát được. Đừng ghi “tracing hoạt động” chỉ vì thấy một trace của một request đơn lẻ. Những lỗi context thường xuất hiện khi có nhiều request, callback lỗi hoặc worker tái sử dụng.

## 19. Tag, log correlation và chi phí

Dùng `service`, `env`, `version` nhất quán để lọc cùng phiên bản triển khai. Với pool hoặc loại công việc, chọn giá trị có tập hữu hạn và tên ổn định, chẳng hạn loại workload hoặc tên pool do ứng dụng quản lý.

Tránh dùng task ID, future ID, request ID, user ID hoặc tên thread chứa chuỗi biến thiên làm tag cho mọi metric. Chúng có thể tạo cardinality lớn. Khi cần tìm một lần xử lý cụ thể, chọn trường log hoặc thuộc tính trace thích hợp theo chính sách dữ liệu, thay vì biến mọi định danh thành chiều tổng hợp.

Không đưa token, cookie, request body hoặc đối tượng chứa dữ liệu cá nhân vào context chỉ để tiện chuyển qua thread. Context có thể bị giữ lâu hơn dự kiến khi task ở queue, future chưa hoàn tất hoặc subscription chưa được giải phóng. Chọn dữ liệu tối thiểu cần thiết và xác định vòng đời.

Tạo thêm custom span cho từng callback rất nhỏ có thể tăng overhead, dữ liệu và độ khó đọc. Ưu tiên điểm có giá trị điều tra: công đoạn nghiệp vụ, hàng đợi quan trọng, dependency và lỗi. Đo ảnh hưởng lên CPU, bộ nhớ, throughput, latency và lượng telemetry trong workload đại diện.

Không suy ra cơ chế tính phí từ số thread hoặc số future. Chi phí phụ thuộc sản phẩm, lượng dữ liệu được thu thập và cấu hình đang áp dụng. Mục tiêu là có đủ bằng chứng để điều tra, cùng giới hạn thu thập được đo và hiểu rõ.

## 20. Mẫu ghi nhận vận hành

```text
Luồng nghiệp vụ:
Service / env / version:
JDK / Spring / tracer / Reactor:
Entry point và kết quả trả cho người dùng:

Ranh giới async:
Executor hoặc scheduler:
Loại queue và chính sách từ chối:
Điểm capture context / điểm thực thi:
Hoạt động được instrument bên trong:

Đo thời gian:
Submit-to-start:
Execution:
Thời gian toàn bộ kết quả:
Các nhánh chạy song song:

Lỗi và vòng đời:
Lỗi được quan sát ở stage nào:
Timeout/cancel có dừng downstream không:
Công việc còn chạy sau response:
Cleanup và lifecycle tài nguyên:

Bằng chứng:
Trace hoặc khoảng thời gian điều tra:
Metrics pool / scheduler / dependency:
Logs có liên kết:
Kết quả thử nhiều request và tái sử dụng worker:
Giới hạn quan sát còn lại:
```

Mẫu này giúp chuyển từ nhận xét “context bị mất ở async” sang một ranh giới cụ thể có thể kiểm chứng. Không cần lưu dữ liệu nhạy cảm để mô tả hiện tượng.

## 21. Câu hỏi tự kiểm tra

1. Vì sao cùng một thread name không chứng minh hai log thuộc cùng request?
2. Một JDBC span 50 ms có mâu thuẫn với task hoàn tất sau 900 ms không? Cần đo thêm khoảng nào?
3. Capture context và activate context khác nhau thế nào? Vì sao cleanup cần chạy cả khi có lỗi?
4. Vì sao không thể kết luận `thenApply` luôn chạy trên một thread cụ thể?
5. `thenCompose` giúp biểu diễn loại phụ thuộc nào trong chuỗi future?
6. Timeout hoặc cancel của một future có bảo đảm mọi I/O downstream dừng không?
7. Assembly và subscription khác nhau thế nào? Tự gọi `subscribe()` trong handler có thể thay đổi điều gì?
8. Vì sao Reactor Context không nên được hiểu là ThreadLocal dùng chung?
9. Khi traces nối đúng nhưng log thiếu trace ID, cần tách những giả thuyết nào?
10. Một task không có span riêng có đủ để chứng minh tracer không truyền context không?
11. Bạn sẽ phát hiện rò context giữa hai request dùng lại cùng worker bằng cách nào?
12. Cần quan sát gì để biết giảm latency không chỉ do tăng tỷ lệ từ chối hoặc trả fallback?

Hãy giải thích bằng một luồng xử lý cụ thể, chỉ rõ tác vụ được lập lịch ở đâu, context cần tồn tại trong phạm vi nào và kết quả nghiệp vụ được xác nhận lúc nào. Quan sát bất đồng bộ có giá trị khi bạn nối đúng hành trình công việc, đo được thời gian chờ và nhận ra cả phần việc vẫn chạy sau khi người gọi đã ngừng chờ.
