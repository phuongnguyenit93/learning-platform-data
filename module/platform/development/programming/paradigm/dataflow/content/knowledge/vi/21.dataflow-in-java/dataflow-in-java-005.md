# Giới hạn của Stream so với bộ thực thi đồ thị tổng quát

Java Stream là API thuận tiện để mô tả một phép biến đổi dữ liệu theo chuỗi bước: lấy phần tử từ nguồn, lọc, ánh xạ, gom nhóm hoặc tổng hợp rồi tạo kết quả ở một terminal operation. Mô hình này rất phù hợp với các phép xử lý collection và nhiều pipeline batch trong một tiến trình.

Tuy nhiên, một pipeline Stream không phải là một dataflow graph tổng quát. Stream không cung cấp mô hình công khai để khai báo nhiều nhánh phụ thuộc, hợp nhất kết quả từ các nhánh chạy bất đồng bộ, lập lịch từng node, điều tiết tốc độ giữa producer và consumer, lưu state/checkpoint hay phục hồi một graph phân tán. Parallel Stream có thể chia một phép duyệt thành nhiều task, nhưng nó không biến API Stream thành một bộ điều phối đồ thị.

Điều quan trọng là chọn đúng abstraction. Dùng Stream khi công việc chủ yếu là một phép duyệt hữu hạn, có thể mô tả bằng chuỗi phép biến đổi và terminal operation. Khi computation có fan-out/fan-in, dependency bất đồng bộ, state dài hạn, backpressure, retry hoặc recovery, cần một mô hình thực thi khác như CompletableFuture, Flow/Reactive Streams hoặc một stream-processing engine.

Bài học thuộc chương **Dataflow trong Java** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào ranh giới của Stream API, lý do Parallel Stream không giải quyết mọi bài toán dataflow và cách chọn công cụ Java phù hợp với cấu trúc computation.

## 1. Java Stream giải quyết bài toán nào?

Stream API mô tả cách xử lý một chuỗi phần tử bằng các phép toán như:
- filter để loại phần tử không thỏa điều kiện.
- map để chuyển một phần tử sang giá trị khác.
- flatMap để ánh xạ một phần tử thành không, một hoặc nhiều phần tử rồi làm phẳng.
- sorted, distinct, limit và skip để áp dụng các phép biến đổi có trạng thái hoặc giới hạn.
- collect, reduce, count, min, max và forEach để kết thúc pipeline.

Ví dụ, một báo cáo doanh thu có thể lọc đơn đã thanh toán, lấy số tiền và cộng theo khu vực:

~~~java
Map<String, BigDecimal> revenueByRegion = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.mapping(
                        Order::total,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                BigDecimal::add
                        )
                )
        ));
~~~

Đây là cách viết khai báo: người đọc thấy các phép biến đổi và kết quả cần tạo mà không phải tự viết vòng lặp, bộ đếm hay accumulator.

Stream API phù hợp khi:
- Nguồn dữ liệu hữu hạn và có thể duyệt.
- Mỗi phần tử đi qua một chuỗi phép biến đổi.
- Kết quả cuối có thể biểu diễn bằng một terminal operation.
- State cần thiết chủ yếu nằm trong collector hoặc trong từng phép toán.
- Không cần điều phối nhiều node độc lập với vòng đời riêng.

## 2. Mô hình thực thi của một pipeline Stream

Một pipeline Stream thường có ba phần:

~~~mermaid
flowchart LR
    S["Source"] --> I1["Intermediate operation"]
    I1 --> I2["Intermediate operation"]
    I2 --> I3["Intermediate operation"]
    I3 --> T["Terminal operation"]
    T --> R["Result"]
~~~

- **Source:** collection, array, generator, file lines hoặc một nguồn khác.
- **Intermediate operations:** tạo pipeline mới, thường lazy và chưa xử lý dữ liệu ngay.
- **Terminal operation:** kích hoạt traversal và tạo kết quả hoặc side effect.

Ví dụ:

~~~java
List<String> names = users.stream()
        .filter(User::active)
        .map(User::displayName)
        .map(String::trim)
        .toList();
~~~

Các bước filter và map thường chỉ chạy khi terminal operation toList được gọi. Runtime có thể kết hợp nhiều bước để tránh tạo collection trung gian cho từng phép biến đổi.

Tính lazy giúp Stream xử lý từng phần tử qua nhiều bước mà không cần materialize toàn bộ kết quả sau mỗi operator. Nhưng lazy evaluation không đồng nghĩa với việc runtime đang xây dựng một DAG có thể lập lịch độc lập từng node. API chỉ cung cấp pipeline traversal với semantics được định nghĩa bởi Stream contract.

## 3. Stream là pipeline dùng một lần

Một đối tượng Stream chỉ được tiêu thụ một lần. Sau terminal operation, không thể tiếp tục dùng lại cùng đối tượng đó.

~~~java
Stream<String> pipeline = names.stream()
        .filter(name -> !name.isBlank());

List<String> selected = pipeline.toList();

// Không thể gọi pipeline.count() sau khi đã tiêu thụ.
~~~

Nếu cần một lần duyệt khác, tạo Stream mới từ nguồn có thể duyệt lại:

~~~java
long count = names.stream().filter(String::isBlank).count();
List<String> cleaned = names.stream()
        .filter(name -> !name.isBlank())
        .map(String::trim)
        .toList();
~~~

Hai pipeline trên đọc nguồn hai lần và tính các điều kiện riêng. Với collection trong memory, điều này thường chấp nhận được. Với file lớn, database cursor hoặc network source chỉ đọc được một lần, việc mở hai pipeline có thể tốn I/O, không nhất quán snapshot hoặc không khả thi.

Một dataflow graph tổng quát có thể biểu diễn một node upstream dùng chung cho nhiều consumer. Stream object không cung cấp cơ chế graph identity và fan-out như vậy. Muốn chia sẻ, ứng dụng phải chủ động materialize kết quả, dùng một collector phù hợp hoặc chọn abstraction khác.

## 4. Chuỗi phép biến đổi không phải đồ thị phụ thuộc tổng quát

Trong pipeline Stream, các intermediate operations được nối thành một chuỗi. Một phép map tạo giá trị cho bước kế tiếp; filter quyết định phần tử có đi tiếp hay không; terminal operation tiêu thụ pipeline.

Dataflow graph tổng quát có thể biểu diễn nhiều quan hệ hơn:

~~~mermaid
flowchart TD
    S["Order source"] --> N["Normalize"]
    N --> P["Calculate price"]
    N --> T["Calculate tax"]
    P --> J["Combine"]
    T --> J
    J --> O["Invoice output"]
~~~

Ở đây, Normalize là dependency dùng chung cho hai nhánh. Calculate price và Calculate tax có thể chạy độc lập sau khi Normalize hoàn tất. Combine chỉ chạy khi cả hai kết quả sẵn sàng.

Có thể mô phỏng một số trường hợp bằng cách duyệt Stream nhiều lần hoặc thu thập dữ liệu vào collection rồi xử lý từng nhánh. Nhưng đó là logic do ứng dụng tự tổ chức. Stream API không cung cấp node graph có thể tham chiếu, dependency edge, fan-out/fan-in scheduler hay graph rewrite.

## 5. Fan-out: một input đi tới nhiều nhánh

Fan-out xảy ra khi cùng một input được dùng cho nhiều phép tính độc lập. Ví dụ một đơn hàng cần tạo invoice, cập nhật thống kê và kiểm tra rủi ro.

Stream có thể tạo nhiều kết quả từ một lần xử lý bằng cách thu thập dữ liệu vào một cấu trúc kết quả. Collector teeing trong Java có thể gửi cùng luồng phần tử tới hai downstream collector và kết hợp kết quả cuối. Tuy vậy, đây là một phép gom kết quả được định nghĩa trước, không phải một graph runtime tổng quát với số nhánh và dependency tùy ý.

Nếu viết hai pipeline riêng trên cùng collection, nguồn có thể bị duyệt hai lần. Nếu materialize một danh sách trung gian để chia nhánh, ứng dụng phải trả chi phí bộ nhớ, cấp phát và thời gian tạo snapshot. Nếu nguồn là một stream vô hạn hoặc chỉ đọc một lần, chiến lược này còn cần thiết kế khác.

Một quyết định quan trọng là liệu các nhánh có cần cùng nhìn thấy đúng một snapshot dữ liệu hay không. Chia sẻ một collection mutable trong khi nhiều nhánh chạy song song có thể tạo race condition hoặc khiến mỗi nhánh quan sát trạng thái khác nhau.

## 6. Fan-in: hợp nhất kết quả từ nhiều nhánh

Fan-in xảy ra khi một bước downstream cần kết quả của nhiều dependency. Ví dụ tổng hóa đơn cần subtotal và tax; bước phát hành invoice chỉ được chạy khi cả hai đã sẵn sàng.

Stream có thể tính nhiều aggregate trong một collector hoặc gom dữ liệu rồi thực hiện một phép kết hợp. Nhưng API không có primitive tổng quát tương đương một node chờ nhiều future hoàn tất rồi kết hợp chúng theo dependency graph.

Các câu hỏi fan-in cần giải quyết:
- Có phải đợi tất cả nhánh hay có thể phát kết quả từng phần?
- Nếu một nhánh lỗi, nhánh còn lại có bị hủy không?
- Nhánh nào có thể chạy song song?
- Kết quả có cần giữ thứ tự theo input hay theo thời gian hoàn tất?
- Có timeout cho dependency chậm không?
- Có thể retry riêng nhánh lỗi hay phải chạy lại toàn computation?

Một phép reduce của Stream giải quyết việc kết hợp các phần tử của một traversal. Nó không thay thế một coordinator cho nhiều computation độc lập có thời gian hoàn tất, lỗi và vòng đời riêng.

## 7. Stateful operations không đồng nghĩa với stateful dataflow runtime

Stream có một số phép toán cần trạng thái khi duyệt:
- distinct theo dõi phần tử đã gặp.
- sorted thường phải giữ dữ liệu để sắp xếp.
- limit và skip theo dõi số phần tử đã xử lý.
- groupingBy và reduction duy trì accumulator trong terminal operation.

Đây là state phục vụ một lần thực thi pipeline. Stream API không tự cung cấp state store bền vững theo key, state TTL, checkpoint, snapshot/restore hay quản lý state qua nhiều lần chạy.

Ví dụ distinct có thể giữ tập giá trị đã gặp trong lần duyệt hiện tại. Nó không phải một dedup store có thể khôi phục sau process restart và áp dụng cho event đến trong nhiều ngày. Muốn có semantics đó, ứng dụng cần persistence và recovery protocol hoặc một stream-processing framework.

## 8. Parallel Stream không phải general-purpose scheduler

Gọi parallelStream hoặc parallel trên một Stream cho phép runtime chia việc duyệt nguồn thành nhiều phần và xử lý các phần đó song song khi source hỗ trợ splitting phù hợp.

~~~java
long total = orders.parallelStream()
        .filter(Order::isPaid)
        .mapToLong(Order::itemCount)
        .sum();
~~~

Parallel Stream hữu ích khi:
- Nguồn có thể chia thành các phần tương đối cân bằng.
- Phép tính trên từng phần tử đủ độc lập.
- Chi phí xử lý lớn hơn overhead chia task và hợp nhất kết quả.
- Collector/reduction có semantics phù hợp với parallel execution.

Nhưng parallelStream không cung cấp:
- Một scheduler công khai cho từng node của graph.
- Dependency graph tùy ý giữa các computation.
- Chính sách placement node lên executor hoặc máy khác nhau.
- Quản lý queue và capacity riêng cho từng cạnh.
- Điều phối retry, checkpoint và recovery theo node.
- Điều khiển backpressure giữa producer bất đồng bộ và consumer.

Parallel Stream song song hóa việc thực thi một pipeline traversal. Nó không phải hệ thống orchestration tổng quát.

## 9. Giới hạn về scheduler và executor

Parallel Stream thường sử dụng ForkJoinPool chung của JVM cho các task song song mặc định. Ứng dụng không có API chuẩn trên Stream object để chỉ định executor riêng cho từng operator, đặt priority, giới hạn concurrency theo node hoặc gán computation vào worker cụ thể.

Điều này có thể gây khó khăn khi pipeline trộn nhiều loại công việc:
- CPU-bound transformation cần tận dụng nhiều core.
- Blocking I/O chờ database hoặc HTTP.
- Tác vụ có SLA khác nhau.
- Nhiều tenant cần quota riêng.
- Một nhánh nặng có thể làm ảnh hưởng task khác dùng chung pool.

Đưa blocking I/O vào parallel stream có thể chiếm worker trong lúc chờ và làm giảm khả năng xử lý task khác. Nếu cần kiểm soát executor, concurrency, timeout và isolation, hãy biểu diễn công việc bằng CompletableFuture/Executor hoặc một runtime có scheduler rõ ràng.

## 10. Không có dependency scheduling bất đồng bộ tổng quát

Một dataflow graph có thể khai báo rằng node C phụ thuộc A và B. Khi A và B hoàn tất, C được kích hoạt. Nếu A lỗi, runtime có thể áp dụng chính sách retry riêng, còn B vẫn tiếp tục hoặc bị hủy tùy semantics.

Stream chủ yếu thực thi khi terminal operation kéo dữ liệu qua pipeline. Nó không cung cấp mô hình future dependency cho các node độc lập.

Ví dụ, ba bước sau có quan hệ khác nhau:
- Đọc thông tin khách hàng và đọc bảng giá có thể chạy đồng thời.
- Tính báo giá cần cả hai kết quả.
- Ghi báo giá chỉ được chạy sau khi phép tính thành công.

Nếu dùng Stream, ứng dụng thường phải tự điều phối I/O trước, đợi kết quả rồi mới tạo pipeline. Cách đó hợp lý cho một workflow nhỏ, nhưng khi graph có nhiều nhánh và nhiều dependency, code điều phối trở thành phần chính của ứng dụng.

## 11. Không có backpressure contract cho asynchronous flow

Backpressure là cơ chế consumer báo cho producer biết nó sẵn sàng nhận bao nhiêu phần tử. Cơ chế này quan trọng khi tốc độ phát dữ liệu có thể cao hơn tốc độ xử lý.

Stream API dùng mô hình traversal được terminal operation điều khiển, thường phù hợp với nguồn hữu hạn và xử lý đồng bộ theo lần duyệt. Nó không định nghĩa giao thức demand bất đồng bộ như Reactive Streams:
- Consumer yêu cầu một số phần tử.
- Publisher chỉ phát theo demand đã nhận.
- Consumer có thể yêu cầu thêm khi xử lý xong.
- Runtime có thể giới hạn lượng dữ liệu đang chờ.

Một pipeline Stream không cung cấp queue capacity, request(n), overflow policy hoặc giao thức phối hợp tốc độ giữa các stage bất đồng bộ. Việc terminal operation tiêu thụ dữ liệu không thay thế một backpressure protocol giữa các thành phần độc lập.

Khi đọc một nguồn lớn, có thể dùng Stream từ file hoặc iterator để xử lý theo kiểu pull và tránh nạp toàn bộ dữ liệu vào memory. Nhưng nếu producer và consumer chạy bất đồng bộ, có tốc độ độc lập và queue giữa chúng, cần một abstraction hỗ trợ flow control rõ ràng.

## 12. Stream vô hạn và vòng đời subscription

Stream có thể biểu diễn nguồn vô hạn bằng generate hoặc iterate. Ví dụ:

~~~java
Stream<Long> sequence = Stream.iterate(0L, n -> n + 1);
List<Long> firstTen = sequence.limit(10).toList();
~~~

limit làm cho lần duyệt này kết thúc sau mười phần tử. Nhưng Stream API không định nghĩa một subscription sống lâu với demand, cancellation signal, reconnect, retry policy hay lifecycle giữa producer và nhiều subscriber.

Một stream vô hạn không có terminal operation kết thúc tự nhiên sẽ tiếp tục được tiêu thụ cho tới khi điều kiện dừng bên ngoài hoặc short-circuit kết thúc traversal. Việc điều khiển vòng đời vẫn thuộc về code gọi.

Với event feed sống lâu, cần trả lời:
- Ai sở hữu subscription?
- Khi consumer chậm, producer phải dừng hay buffer?
- Khi client disconnect, công việc upstream có được hủy không?
- Khi process restart, bắt đầu đọc lại từ đâu?
- Có nhiều subscriber độc lập hay broadcast chung?
- Khi nguồn lỗi, reconnect từ cursor nào?

Đây là những trách nhiệm của một streaming runtime hoặc ứng dụng điều phối, không nằm trong Stream API.

## 13. Không có cycle và feedback loop trong pipeline thông thường

Một DAG có hướng không chứa cycle; mỗi node chạy khi dependency của nó sẵn sàng. Một số dataflow system tổng quát còn hỗ trợ feedback loop hoặc iterative computation với quy tắc dừng rõ ràng.

Stream pipeline thông thường là chuỗi phép biến đổi một chiều. Nó không có primitive để nối output của một stage trở lại input của stage trước, quản lý vòng lặp nhiều vòng, lưu trạng thái giữa vòng hoặc xác định convergence.

Có thể viết vòng lặp Java bên ngoài để lặp nhiều lần trên Stream mới, nhưng khi đó ứng dụng tự quản lý:
- Điều kiện hội tụ.
- State của vòng trước.
- Giới hạn số vòng.
- Phát hiện chu trình không hội tụ.
- Checkpoint giữa các vòng.
- Xử lý lỗi và resume.

Đối với iterative graph algorithms, feedback computation hoặc dataflow có vòng lặp, cần runtime được thiết kế cho mô hình đó hoặc một thuật toán vòng lặp tường minh với state lifecycle do ứng dụng kiểm soát.

## 14. Exception, retry và lỗi từng nhánh

Trong Stream, exception không checked phát sinh từ source, intermediate operation hoặc terminal operation thường thoát ra khỏi terminal operation và làm lần duyệt thất bại. API không tự cung cấp error channel riêng cho từng edge hoặc retry policy cho từng node.

Một ứng dụng có thể bắt exception trong lambda, chuyển thành kết quả lỗi hoặc ghi log. Tuy nhiên, đó là logic nghiệp vụ do ứng dụng định nghĩa. Cần cẩn thận khi bắt lỗi rồi trả null hoặc bỏ qua phần tử vì có thể biến lỗi dữ liệu thành kết quả thiếu mà không ai nhận ra.

Một graph runtime có thể cần:
- Retry node A nhưng không chạy lại node B đã thành công.
- Route record lỗi sang dead-letter queue.
- Giữ thứ tự trong partition khi một event bị lỗi.
- Timeout một dependency.
- Hủy các nhánh phụ thuộc khi computation không còn cần thiết.
- Lưu lỗi vào checkpoint để tiếp tục xử lý.

Stream không tự điều phối những chính sách này. Nếu retry một terminal operation bằng cách chạy lại toàn bộ pipeline, các phép tính và side effect trước đó có thể lặp.

## 15. Resource lifecycle và cancellation

Một Stream có thể gắn với resource như file hoặc channel. Với nguồn implement AutoCloseable, dùng try-with-resources để bảo đảm đóng đúng lúc:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    long errors = lines.filter(line -> line.contains("ERROR")).count();
}
~~~

Đây là quản lý resource cho một lần traversal. Nó không phải lifecycle manager cho một graph có nhiều node, queue, subscription và worker.

Một graph runtime cần xác định:
- Khi một node hoàn tất, resource nào được giải phóng?
- Khi một nhánh bị hủy, nhánh upstream dùng chung có còn consumer khác không?
- Khi job dừng, có drain queue hay hủy ngay?
- In-flight request được chờ, cancel hay để timeout?
- Khi restart, resource và state nào được khôi phục?

Stream có short-circuit operations như findFirst, anyMatch hoặc limit để dừng traversal sớm trong một số tình huống. Nhưng nó không cung cấp structured cancellation cho toàn bộ computation graph hoặc bảo đảm hủy một HTTP request đang chạy trong lambda.

## 16. Spliterator: cơ chế chia nguồn, không phải graph scheduler

Parallel Stream dựa nhiều vào khả năng chia nguồn của Spliterator. Spliterator có thể:
- tryAdvance để chuyển phần tử kế tiếp tới consumer.
- forEachRemaining để duyệt phần còn lại.
- trySplit để chia một phần dữ liệu thành Spliterator khác.
- characteristics để mô tả đặc tính như ORDERED, SIZED, SUBSIZED, IMMUTABLE hoặc DISTINCT.

Một source có thể chia đều thường giúp parallel execution hiệu quả hơn. ArrayList có thể chia theo vùng index khá tốt; một nguồn I/O hoặc iterator khó chia có thể không đạt hiệu quả tương tự.

Spliterator giải quyết việc phân chia traversal. Nó không mô tả dependency giữa các phép tính độc lập, không tạo edge queue, không lập lịch node theo topology và không cung cấp checkpoint cho graph. Đây là cơ chế hỗ trợ parallel traversal bên trong Stream implementation.

## 17. Parallel reduction cần phép kết hợp đúng

Khi xử lý song song, runtime có thể tính aggregate trên nhiều phần dữ liệu rồi kết hợp kết quả từng phần. Phép kết hợp cần thỏa các điều kiện về identity và associativity theo contract của reduction/collector.

Ví dụ cộng số nguyên trong miền không overflow có thể chia nhóm rồi cộng các subtotal. Nhưng phép nối chuỗi, cập nhật một ArrayList dùng chung hoặc thao tác trên mutable object không an toàn có thể tạo race condition hoặc kết quả sai.

Các nguyên tắc:
- Ưu tiên reduce và collector được thiết kế cho parallel execution.
- Không dùng shared mutable accumulator không có đồng bộ.
- Không giả định thứ tự xử lý trong parallel stream giống thứ tự nguồn.
- Chỉ dùng unordered khi nghiệp vụ cho phép bỏ encounter order.
- Đo overhead chia task và combine thay vì mặc định parallel nhanh hơn.

forEachOrdered có thể giữ encounter order của hành động terminal, nhưng không biến toàn bộ pipeline thành một graph có global ordering hoặc checkpoint. Nó có thể làm giảm mức song song ở bước phát kết quả.

## 18. Side effect trong Stream không phải effect orchestration

Các behavioral parameter của Stream nên không can thiệp nguồn và nên tránh stateful side effect. Việc ghi dữ liệu vào biến dùng chung từ map hoặc filter có thể tạo race condition khi chạy parallel.

peek thường hữu ích để quan sát pipeline khi debug, nhưng không nên dùng làm nơi thực hiện side effect bắt buộc. Stream implementation có thể tối ưu pipeline và không nhất thiết gọi behavioral parameter nếu việc gọi đó không ảnh hưởng kết quả terminal operation theo contract.

Nếu một thao tác bắt buộc như ghi audit hoặc publish message, hãy đặt nó ở ranh giới rõ ràng và xác định retry/idempotency. Không dùng peek để bảo đảm thao tác đó được thực hiện.

## 19. Có thể chia sẻ một lần duyệt bằng teeing collector

Không phải mọi fan-out đều cần graph runtime. Nếu một lần duyệt collection cần tạo một số aggregate cố định, Collectors.teeing có thể gửi từng phần tử tới hai collector rồi kết hợp kết quả.

~~~java
record PaidOrderStats(long count, BigDecimal revenue) {}

PaidOrderStats stats = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.teeing(
                Collectors.counting(),
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Order::total,
                        BigDecimal::add
                ),
                PaidOrderStats::new
        ));
~~~

Ví dụ này duyệt các đơn đã thanh toán một lần để tính cả số lượng và doanh thu. Đây là lựa chọn tốt hơn việc tạo hai pipeline độc lập nếu cả hai aggregate có thể được tính bằng một terminal collector.

Nhưng teeing vẫn là một cấu trúc kết hợp collector được khai báo trước. Nó không tạo các stage có executor riêng, không cho từng nhánh có retry/cancellation riêng, không phát luồng output độc lập và không hỗ trợ graph động tùy ý.

flatMap cũng không phải multicast. flatMap biến một phần tử thành một stream con rồi nối các phần tử con vào cùng pipeline downstream; nó không gửi cùng một phần tử tới nhiều consumer độc lập.

## 20. CompletableFuture phù hợp với dependency graph hữu hạn

CompletableFuture biểu diễn một kết quả bất đồng bộ sẽ hoàn tất trong tương lai. Các stage như thenApply, thenCompose, thenCombine và allOf cho phép mô tả dependency giữa các computation.

~~~mermaid
flowchart TD
    O["Load order"] --> P["Calculate subtotal"]
    O --> T["Calculate tax"]
    P --> J["Combine invoice"]
    T --> J
    J --> S["Save invoice"]
~~~

Đây là mô hình gần với DAG hơn Stream:
- Một future có thể được dùng làm dependency cho nhiều stage.
- Các nhánh độc lập có thể chạy đồng thời.
- thenCombine chờ hai kết quả để tạo kết quả tiếp theo.
- Executor có thể được chỉ định cho các async stage.
- Exception có thể được xử lý bằng exceptionally, handle hoặc whenComplete.

CompletableFuture phù hợp với workflow hữu hạn, request/response hoặc graph dependency nhỏ trong một process. Nó không tự cung cấp stream vô hạn, backpressure theo demand, durable state, checkpoint, replay hay phân tán computation qua nhiều máy.

## 21. Flow API và Reactive Streams dành cho asynchronous stream

Java có các interface trong java.util.concurrent.Flow: Publisher, Subscriber, Subscription và Processor. Chúng tương ứng với mô hình Reactive Streams và hỗ trợ demand thông qua Subscription.request(n).

Consumer có thể yêu cầu số phần tử mà nó sẵn sàng nhận. Publisher phải tuân theo demand và phát dữ liệu theo protocol. Đây là nền tảng để phối hợp tốc độ giữa các thành phần bất đồng bộ.

Tuy nhiên, Flow là bộ interface và protocol của JDK, không phải một bộ operator phong phú hay một distributed graph engine hoàn chỉnh. SubmissionPublisher cung cấp một implementation publisher bất đồng bộ cơ bản trong JDK, còn các thư viện như Reactor hoặc RxJava cung cấp nhiều operator và runtime hơn.

Khi chọn Reactive Streams, vẫn cần xem xét:
- Buffer size và overflow strategy.
- Error propagation và retry policy.
- Scheduler/executor và thread boundary.
- Resource lifecycle và cancellation.
- Durability, replay và checkpoint có được cung cấp hay phải tích hợp thêm.

Backpressure giải quyết demand giữa publisher/subscriber; nó không tự động cung cấp distributed recovery hoặc exactly-once sink.

## 22. Bảng so sánh các abstraction trong Java

| Nhu cầu | Stream API | CompletableFuture | Flow / Reactive Streams | Distributed stream engine |
|---|---|---|---|---|
| Xử lý collection hữu hạn | Rất phù hợp | Có thể nhưng không phải mục tiêu chính | Có thể nhưng thường dư abstraction | Có thể, thường dành cho workload lớn |
| Chuỗi map/filter/reduce | Có sẵn | Tự nối stage | Có operator qua implementation | Có operator theo engine |
| Fan-out/fan-in dependency | Hạn chế, chủ yếu qua collector/materialization | Có cho kết quả bất đồng bộ hữu hạn | Có thể qua operator và graph của thư viện | Có |
| Chọn executor/scheduler | Hạn chế với parallel stream | Có thể chỉ định executor cho async stage | Thường có scheduler theo implementation | Có scheduler/parallelism của engine |
| Backpressure bất đồng bộ | Không có protocol demand | Không | Có theo Reactive Streams protocol | Thường có flow control riêng |
| Stream vô hạn sống lâu | Có thể tạo và duyệt nhưng lifecycle thủ công | Không phù hợp với luồng phần tử vô hạn | Phù hợp | Phù hợp |
| State bền vững/checkpoint | Không | Không tự có | Tùy implementation và tích hợp | Thường là năng lực cốt lõi |
| Replay/recovery | Không | Không tự có | Tùy source/runtime | Có thể có source offsets và checkpoint |
| Phân tán qua nhiều máy | Không | Không | Không tự có | Có |
| Retry theo node/partition | Tự viết | Xử lý future failure, không có durable retry graph | Tùy implementation | Có chính sách runtime |

Không có abstraction nào tốt nhất cho mọi bài toán. Chọn dựa trên semantics cần có và chi phí vận hành mà hệ thống chấp nhận.

## 23. Ví dụ Java 17: biểu diễn fan-out và fan-in bằng CompletableFuture

Ví dụ dưới đây tải một đơn hàng, sau đó tính subtotal và tax trên hai nhánh độc lập. Khi cả hai kết quả sẵn sàng, node Combine tạo invoice và node Save ghi kết quả.

~~~mermaid
flowchart TD
    O["Load order"] --> P["Calculate subtotal"]
    O --> T["Calculate tax"]
    P --> J["Combine invoice"]
    T --> J
    J --> S["Save invoice"]
~~~

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowDagDemo {
    record Order(String id, BigDecimal subtotal) {}

    record Invoice(
            String orderId,
            BigDecimal subtotal,
            BigDecimal tax) {}

    static Order loadOrder(String id) {
        return new Order(id, new BigDecimal("100.00"));
    }

    static BigDecimal calculateTax(Order order) {
        return order.subtotal().multiply(new BigDecimal("0.10"));
    }

    static void saveInvoice(Invoice invoice) {
        System.out.println(
                "saved order=" + invoice.orderId()
                        + " subtotal=" + invoice.subtotal()
                        + " tax=" + invoice.tax()
        );
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try {
            CompletableFuture<Order> order =
                    CompletableFuture.supplyAsync(
                            () -> loadOrder("O-100"),
                            executor
                    );

            // Fan-out: hai stage cùng phụ thuộc vào kết quả load order.
            CompletableFuture<BigDecimal> subtotal =
                    order.thenApplyAsync(Order::subtotal, executor);

            CompletableFuture<BigDecimal> tax =
                    order.thenApplyAsync(
                            DataflowDagDemo::calculateTax,
                            executor
                    );

            // Fan-in: chỉ tạo invoice khi cả subtotal và tax hoàn tất.
            CompletableFuture<Invoice> invoice =
                    subtotal.thenCombineAsync(
                            tax,
                            (subtotalValue, taxValue) ->
                                    new Invoice(
                                            "O-100",
                                            subtotalValue,
                                            taxValue
                                    ),
                            executor
                    );

            CompletableFuture<Void> saved =
                    invoice.thenAcceptAsync(
                            DataflowDagDemo::saveInvoice,
                            executor
                    );

            saved.join();
        } catch (CompletionException error) {
            Throwable cause = error.getCause();
            System.err.println(
                    "Invoice workflow failed: " + cause
            );
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Lưu thành **DataflowDagDemo.java**, biên dịch bằng **javac DataflowDagDemo.java** rồi chạy **java DataflowDagDemo** (Java 17 trở lên). Với dữ liệu mẫu, output có dạng:

~~~text
saved order=O-100 subtotal=100.00 tax=10.0000
~~~

Cách đọc graph:
- Load order là dependency chung.
- Calculate subtotal và Calculate tax có thể chạy đồng thời sau khi order hoàn tất.
- Combine invoice đợi cả hai nhánh.
- Save invoice chỉ chạy sau khi invoice được tạo.

CompletableFuture giúp mô tả dependency rõ hơn Stream, nhưng ví dụ này vẫn là một workflow hữu hạn trong một JVM. join chặn thread gọi cho tới khi kết quả hoàn tất. Nếu workflow có hàng triệu event liên tục, cần demand/backpressure và state bền vững. Nếu process crash, CompletableFuture không tự lưu graph để khôi phục. Nếu saveInvoice đã ghi side effect nhưng process lỗi trước khi caller nhận kết quả, cần idempotency hoặc transaction ở sink.

## 24. Các giới hạn còn lại của CompletableFuture

CompletableFuture là abstraction cho một kết quả hoàn tất trong tương lai, không phải một stream runtime đầy đủ.

Cần tự thiết kế:
- **Bounded concurrency:** tránh tạo quá nhiều future và task cùng lúc.
- **Backpressure:** giới hạn lượng công việc mới khi downstream chưa xử lý kịp.
- **Durability:** lưu progress và state để process restart không mất computation.
- **Replay:** đọc lại input từ cursor đã lưu.
- **Distributed execution:** định tuyến dependency qua nhiều process/máy.
- **Retry policy:** giới hạn lần thử, backoff, timeout và idempotency.
- **Cancellation:** phối hợp hủy các stage và resource liên quan.
- **Observability:** trace dependency, queue wait, task duration và failure theo node.

allOf có thể đợi nhiều future hoàn tất, nhưng nó không tự cung cấp chính sách fail-fast, retry riêng từng nhánh, giới hạn số task đang chạy hoặc lưu trạng thái để recovery. Những semantics đó phải được xây dựng thêm hoặc giao cho runtime chuyên dụng.

## 25. Quy trình chọn công cụ

Trước khi chọn API cho một pipeline, hãy trả lời:

1. **Dữ liệu là hữu hạn hay vô hạn?** Collection đã có sẵn khác với event feed sống lâu.
2. **Computation có cấu trúc gì?** Chuỗi tuyến tính, fan-out/fan-in, graph động hay feedback loop?
3. **Có cần bất đồng bộ không?** Một kết quả future hay nhiều phần tử phát liên tục?
4. **Ai điều tiết tốc độ?** Có cần demand, bounded queue và overflow policy không?
5. **State sống bao lâu?** Trong một lần duyệt, một request, một process hay qua nhiều ngày?
6. **Có cần replay không?** Source có cursor bền vững và retention đủ dài không?
7. **Failure boundary ở đâu?** Retry cả pipeline, từng stage, từng key hay từng partition?
8. **Có cần chạy phân tán không?** Một JVM hay nhiều worker trên cluster?
9. **Ordering nào cần giữ?** Encounter order, per-key order hay global order?
10. **Ai sở hữu resource và cancellation?** Đóng file, hủy request và dừng worker thế nào?
11. **Sink có idempotent/transactional không?** Replay có thể tạo side effect lặp không?
12. **Có thể quan sát và kiểm thử không?** Metrics, tracing, checkpoint age và failure injection được thiết kế ra sao?

Gợi ý chọn nhanh:
- Dùng Stream cho collection hữu hạn, chuỗi transform và aggregate.
- Dùng Parallel Stream khi phép tính độc lập, source chia tốt và benchmark chứng minh có lợi.
- Dùng CompletableFuture cho một số lượng hữu hạn các tác vụ bất đồng bộ có dependency.
- Dùng Flow/Reactive Streams khi cần luồng bất đồng bộ và backpressure giữa publisher/subscriber.
- Dùng stream-processing engine khi cần partitioning, stateful processing, checkpoint, replay và thực thi phân tán.

## 26. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi Stream pipeline là DAG tổng quát | Khó mô tả dependency và fan-out thực sự | Chọn abstraction có graph semantics |
| Dùng lại cùng Stream object | IllegalStateException sau terminal operation | Tạo pipeline mới từ source có thể duyệt lại |
| Duyệt source nhiều lần để tạo nhánh | Tốn I/O hoặc đọc snapshot khác nhau | Dùng collector teeing hoặc materialize có kiểm soát |
| Dùng parallelStream cho blocking I/O | Chiếm worker trong lúc chờ | Dùng executor phù hợp và giới hạn concurrency |
| Giả định parallelStream nhanh hơn | Overhead chia/combine có thể lớn hơn lợi ích | Benchmark với source và workload thật |
| Ghi shared mutable state trong map/filter | Race condition và kết quả không xác định | Dùng reduction/collector an toàn |
| Dùng peek cho side effect bắt buộc | Side effect có thể không được thực thi như mong đợi | Đặt effect ở terminal/boundary rõ ràng |
| Dùng flatMap như broadcast | Các nhánh độc lập không nhận cùng một input | Dùng multicast hoặc graph fan-out |
| Dùng CompletableFuture cho luồng vô hạn | Khó quản lý demand và số task | Dùng Reactive Streams |
| Nghĩ CompletableFuture có checkpoint | Process restart làm mất progress trong memory | Lưu state/cursor hoặc dùng engine bền vững |
| Nghĩ Flow tự cung cấp durability | Backpressure không đồng nghĩa replay | Tích hợp durable source và recovery protocol |
| Bỏ qua sink idempotency | Retry có thể ghi side effect lặp | Event ID, dedup hoặc transaction |

## 27. Bài tập vận dụng

Một dịch vụ xử lý đơn hàng cần thực hiện các bước:
- Nhận đơn hàng từ collection đã tải vào memory để tạo báo cáo cuối ngày.
- Với mỗi đơn, đọc thông tin khách hàng và bảng giá từ hai service độc lập.
- Sau khi cả hai kết quả về, tính giá cuối và ghi invoice.
- Trong giờ cao điểm, event đơn hàng đến liên tục; downstream có thể chậm.
- Worker có thể restart và phải tiếp tục từ vị trí đã xử lý.
- Một invoice có thể được gửi lại do timeout hoặc retry.

**Câu hỏi:**

1. Phần báo cáo cuối ngày phù hợp với Stream hay general graph runtime? Vì sao?
2. Hai lời gọi đọc khách hàng và bảng giá nên được điều phối bằng cơ chế nào?
3. Primitive nào hợp nhất hai kết quả bất đồng bộ?
4. Vì sao parallelStream không phải lựa chọn tốt để điều phối hai lời gọi service?
5. Khi event đến liên tục và consumer chậm, cần abstraction nào để điều tiết demand?
6. Cần bổ sung gì để restart có thể đọc lại từ vị trí đã xác nhận?
7. Làm sao tránh ghi invoice hai lần khi timeout khiến producer retry?
8. Nếu chỉ cần một workflow hữu hạn trong một JVM, có nhất thiết phải dùng distributed engine không?

**Đáp án gợi ý:**

1. Stream phù hợp cho báo cáo cuối ngày vì dữ liệu đã có trong memory, hữu hạn và chủ yếu cần filter/map/group/reduce.
2. Dùng CompletableFuture để hai lời gọi I/O chạy độc lập và có executor phù hợp.
3. thenCombine hoặc allOf kết hợp với bước đọc kết quả.
4. Parallel Stream chia traversal task; nó không mô tả dependency bất đồng bộ, timeout và failure policy riêng cho từng lời gọi.
5. Flow/Reactive Streams hoặc một implementation có backpressure để producer chỉ phát theo demand.
6. Durable source cursor/offset cùng checkpoint của operator state và progress.
7. Dùng event ID/idempotency key ổn định và sink có upsert/dedup hoặc transaction phù hợp.
8. Không. Chỉ dùng distributed engine khi cần state, scale, checkpoint/replay và vận hành trên nhiều worker ở mức đó.

### Ghi nhớ

**Java Stream là API cho một lần duyệt dữ liệu qua chuỗi phép biến đổi và terminal operation; Parallel Stream chủ yếu chia traversal thành task song song.** Chúng không cung cấp một graph runtime tổng quát với fan-out/fan-in dependency, scheduler theo node, backpressure bất đồng bộ, state bền vững, checkpoint và distributed recovery. Dùng CompletableFuture cho dependency graph hữu hạn, Flow/Reactive Streams cho asynchronous stream có demand, và một stream-processing engine khi cần stateful distributed execution. Chọn abstraction theo semantics cần bảo đảm, không chỉ theo cú pháp ngắn gọn.
