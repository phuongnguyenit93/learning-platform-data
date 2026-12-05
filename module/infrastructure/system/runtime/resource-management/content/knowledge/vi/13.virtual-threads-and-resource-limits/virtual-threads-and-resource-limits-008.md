# ThreadLocal và chi phí dữ liệu theo số lượng virtual thread

## 1. Vì sao ThreadLocal trở thành vấn đề khi dùng virtual thread?

Virtual thread giúp một ứng dụng Java phục vụ nhiều tác vụ đồng thời mà không cần tạo một platform thread cho mỗi tác vụ đang chờ I/O. Tuy nhiên, khả năng tạo nhiều virtual thread không đồng nghĩa với việc mỗi tác vụ có thể giữ tài nguyên không giới hạn.

Một virtual thread vẫn là một đối tượng Thread của JVM. Nó có trạng thái thực thi, stack được quản lý theo cơ chế của virtual thread và có thể giữ tham chiếu tới các đối tượng Java. Khi mã ứng dụng hoặc thư viện đặt dữ liệu vào ThreadLocal, dữ liệu đó gắn với từng thread, không phải dùng chung cho tất cả virtual thread. Vì vậy, một mẫu thiết kế từng có vẻ rẻ khi chỉ có vài chục platform thread có thể trở nên rất tốn heap khi có hàng chục nghìn hoặc hàng trăm nghìn virtual thread đồng thời.

Bài học này tập trung vào mối quan hệ giữa ThreadLocal, vòng đời virtual thread và bộ nhớ heap. Mục tiêu không phải là loại bỏ ThreadLocal trong mọi trường hợp, mà là biết khi nào nó phù hợp, khi nào dữ liệu bị nhân lên theo số thread, cách quản lý vòng đời giá trị và cách đo tác động trong môi trường JVM/container.

> Nguyên tắc cốt lõi: virtual thread làm giảm chi phí chờ của thread, nhưng không làm cho dữ liệu gắn với từng thread trở nên miễn phí.

## 2. ThreadLocal lưu dữ liệu ở đâu?

### 2.1. Một khóa ThreadLocal, nhiều giá trị theo thread

Một đối tượng ThreadLocal thường được khai báo một lần và có thể được nhiều thread sử dụng. Tuy nhiên, mỗi thread có giá trị riêng cho khóa đó.

Ví dụ:

    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    void handle(String requestId) {
        REQUEST_ID.set(requestId);
        try {
            process();
        } finally {
            REQUEST_ID.remove();
        }
    }

Nếu hai thread gọi handle với hai request ID khác nhau, mỗi thread đọc được giá trị mà chính nó đã đặt. Giá trị không được chia sẻ như một biến static thông thường.

Về mặt khái niệm:

- Đối tượng ThreadLocal đóng vai trò khóa để truy cập dữ liệu.
- Mỗi Thread giữ một bảng ánh xạ riêng gọi là ThreadLocalMap.
- Bảng ánh xạ lưu các cặp khóa ThreadLocal và giá trị tương ứng của thread đó.
- Nhiều ThreadLocal khác nhau được sử dụng trên cùng một thread sẽ tạo nhiều entry trong bảng của thread đó.

ThreadLocalMap được khởi tạo khi thread thực sự cần lưu giá trị ThreadLocal; không nên giả định rằng mọi virtual thread đều lập tức có một bảng đầy đủ ngay khi được tạo. Chẳng hạn, nếu một virtual thread không bao giờ gọi get, set hoặc thao tác khác khiến local được khởi tạo, nó không cần giữ giá trị ứng với ThreadLocal đó.

### 2.2. ThreadLocal gắn với virtual thread, không gắn với carrier thread

Virtual thread có thể được JVM mount lên một platform thread (carrier), tạm unmount khi chờ và sau đó được mount lên carrier khác. Dữ liệu ThreadLocal của ứng dụng vẫn thuộc về virtual thread đó. Nó không chuyển thành ThreadLocal của carrier và cũng không tự chia sẻ với các virtual thread khác chạy lần lượt trên cùng carrier.

Điều này quan trọng khi chuyển một ứng dụng từ thread pool truyền thống sang mô hình virtual thread:

- Với platform thread pool, một worker thread thường được tái sử dụng cho nhiều tác vụ. Giá trị ThreadLocal có thể còn tồn tại sau khi một tác vụ kết thúc nếu mã không xóa nó.
- Với mô hình một virtual thread cho mỗi tác vụ, virtual thread thường kết thúc sau tác vụ. Giá trị ThreadLocal đi theo vòng đời của virtual thread và có thể được thu hồi khi thread cùng các tham chiếu liên quan không còn được giữ.
- Một virtual thread có thể sống lâu, ví dụ chờ một kết nối hoặc một sự kiện trong thời gian dài. Khi đó, giá trị ThreadLocal vẫn có thể được giữ trong suốt thời gian chờ.

Không được suy luận rằng virtual thread chạy trên carrier nào thì sẽ dùng chung local của carrier đó. Ngữ nghĩa ThreadLocal nhìn từ mã ứng dụng vẫn theo thread hiện tại, bao gồm cả virtual thread.

## 3. Chi phí bộ nhớ tăng theo số virtual thread như thế nào?

### 3.1. Công thức ước lượng

Khi một ThreadLocal được sử dụng, chi phí không chỉ là kích thước của giá trị được lưu. Có thể hình dung tổng bộ nhớ giữ lại như sau:

\[
M_{\text{local}} \approx N_{\text{active}} \times
(M_{\text{map}} + M_{\text{entry}} + M_{\text{value}})
\]

Trong đó:

- \(N_{\text{active}}\) là số virtual thread đồng thời có sử dụng ThreadLocal đang xét.
- \(M_{\text{map}}\) là chi phí bảng ThreadLocalMap của mỗi thread đã khởi tạo local.
- \(M_{\text{entry}}\) là chi phí các entry và tham chiếu trong bảng.
- \(M_{\text{value}}\) là kích thước object graph mà giá trị ThreadLocal giữ tham chiếu tới.

Đây là mô hình ước lượng, không phải công thức tính chính xác byte của JVM. Kích thước thực tế phụ thuộc JDK, kiến trúc, object header, căn chỉnh bộ nhớ, số ThreadLocal được dùng và việc các giá trị có chia sẻ object với nhau hay không. Nếu giá trị là một tham chiếu tới object dùng chung thì không được tính toàn bộ object graph đó như một bản sao riêng cho mỗi thread; tuy vậy, từng thread vẫn có entry và có thể kéo dài thời gian sống của object được tham chiếu.

Điểm cần nhớ là số tác vụ đã chạy trong cả ngày không phải biến số trực tiếp của công thức. Mức sử dụng heap đỉnh thường phụ thuộc vào số tác vụ đồng thời và thời gian mỗi virtual thread giữ dữ liệu. Một tác vụ đang chờ I/O vẫn có thể giữ nguyên context, buffer hoặc object graph trong ThreadLocal.

### 3.2. Ví dụ: một buffer nhỏ trở thành một khoản chi lớn

Giả sử ứng dụng có ThreadLocal lưu một buffer 256 KiB cho mỗi virtual thread:

    private static final ThreadLocal<byte[]> SCRATCH =
        ThreadLocal.withInitial(() -> new byte[256 * 1024]);

    void serve(Request request) {
        byte[] buffer = SCRATCH.get();
        decodeAndProcess(request, buffer);
    }

Nếu có 100.000 virtual thread đồng thời đã gọi get, chỉ riêng payload của các buffer có thể xấp xỉ:

\[
100.000 \times 256\ \text{KiB} \approx 24,4\ \text{GiB}
\]

Con số trên chưa tính ThreadLocalMap, entry, Thread object, stack, các object request và những phần khác của heap. Một container có giới hạn bộ nhớ thấp hơn mức đó sẽ có nguy cơ tăng heap nhanh, GC hoạt động dày hoặc bị hệ điều hành/container kết thúc tiến trình.

Ngay cả giá trị nhỏ hơn cũng có thể đáng kể. Ví dụ 20.000 virtual thread, mỗi thread giữ 8 KiB dữ liệu riêng, tương đương khoảng 156,25 MiB payload. Vì vậy, khi đánh giá ThreadLocal phải nhân kích thước dữ liệu với mức đồng thời thực tế, không chỉ xem kích thước một object có vẻ nhỏ.

### 3.3. Không phải mọi ThreadLocal đều gây chi phí lớn

Một ThreadLocal chứa một mã request dạng chuỗi ngắn thường có chi phí nhỏ hơn một ThreadLocal giữ buffer, bản đồ thuộc tính, parser, bộ đệm hoặc một object graph lớn. Tuy nhiên, nhiều ThreadLocal nhỏ cùng xuất hiện trên mỗi virtual thread cũng có thể tạo ra nhiều entry và nhiều tham chiếu.

Đánh giá đúng cần trả lời ba câu hỏi:

1. Có bao nhiêu virtual thread đồng thời thực sự khởi tạo ThreadLocal này?
2. Giá trị giữ lại bao nhiêu object, và object đó có được chia sẻ hay là bản sao riêng?
3. Giá trị tồn tại bao lâu: chỉ trong một đoạn xử lý ngắn, trong toàn bộ request, hay cả thời gian virtual thread chờ I/O?

Không nên kết luận chỉ dựa trên số lượng biến ThreadLocal được khai báo trong mã nguồn. Cần xác định chúng có được truy cập trong đường đi thực tế hay không và giá trị được khởi tạo lúc nào.

## 4. Các mẫu sử dụng dễ gây lãng phí

### 4.1. Dùng ThreadLocal làm cache hoặc object pool cho từng thread

Một mẫu thường gặp trong ứng dụng dùng platform thread pool là giữ một object đắt tiền trong ThreadLocal để worker tái sử dụng qua nhiều tác vụ. Khi chuyển sang virtual thread theo mô hình một thread cho mỗi tác vụ, lợi ích tái sử dụng có thể biến mất: mỗi tác vụ tạo virtual thread mới, khởi tạo local mới rồi kết thúc. Nếu mỗi tác vụ tạo một cache riêng, số cache có thể tăng gần bằng số tác vụ đồng thời.

Ví dụ không phù hợp:

    private static final ThreadLocal<ExpensiveParser> PARSER =
        ThreadLocal.withInitial(ExpensiveParser::new);

    void process(Input input) {
        PARSER.get().parse(input);
    }

Nếu parser lớn hoặc giữ buffer nội bộ, chi phí có thể tăng theo số virtual thread. Hơn nữa, parser được tạo trên virtual thread của request A không tự động được tái sử dụng cho request B chỉ vì hai virtual thread lần lượt chạy trên cùng carrier.

Các hướng thay thế:

- Nếu object bất biến và thread-safe, cân nhắc dùng một instance dùng chung.
- Nếu object có thể tạo theo từng thao tác với chi phí chấp nhận được, tạo trong phạm vi thao tác và để vòng đời của biến cục bộ rõ ràng.
- Nếu thật sự cần pool cho tài nguyên đắt và có giới hạn, dùng pool dùng chung có kích thước tối đa, timeout khi mượn và cơ chế trả tài nguyên rõ ràng.
- Nếu chỉ cần tái sử dụng một buffer nhỏ, hãy đo allocation và GC trước khi đưa vào thiết kế cache theo thread.

Không thay ThreadLocal bằng một pool không giới hạn. Pool dùng chung cũng phải có giới hạn số phần tử, giới hạn thời gian chờ và chính sách khi quá tải.

### 4.2. Giữ dữ liệu request lớn trong ThreadLocal quá lâu

Một request context có thể giữ nhiều tham chiếu: thông tin xác thực, metadata, payload, trace span, dữ liệu người dùng hoặc đối tượng xử lý. Nếu chỉ cần một request ID để ghi log nhưng lại lưu toàn bộ request context trong ThreadLocal, phạm vi giữ bộ nhớ rộng hơn nhu cầu.

Ví dụ:

    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    void handle(RequestContext context) {
        CURRENT.set(context);
        callSeveralServices();
        // Nếu không xóa, context còn được giữ đến cuối vòng đời thread.
    }

Trong virtual thread dài hạn, việc giữ context sau khi công việc cần nó đã xong làm tăng live set. Nên thu hẹp dữ liệu được lưu, thu hẹp thời gian binding và xóa local ở điểm kết thúc thích hợp.

### 4.3. Nhầm ThreadLocal với cơ chế giới hạn tài nguyên

ThreadLocal không giới hạn số tác vụ, số kết nối hay số buffer được tạo. Nếu 50.000 virtual thread cùng lấy một kết nối database hoặc cùng tạo buffer, ThreadLocal không tự tạo backpressure.

Các tài nguyên có giới hạn như connection pool, socket, file descriptor và buffer pool phải có cơ chế kiểm soát riêng:

- Pool có maximum size và timeout chờ mượn.
- Semaphore hoặc admission control giới hạn số tác vụ đồng thời đi vào vùng dùng tài nguyên.
- Queue phải có giới hạn hoặc chính sách từ chối tải.
- Tài nguyên phải được trả về bằng finally hoặc try-with-resources.
- Timeout và deadline phải truyền xuyên suốt các bước xử lý.

Virtual thread làm cho việc biểu diễn nhiều tác vụ đang chờ rẻ hơn, nhưng không làm tăng số kết nối database mà hệ thống có thể chịu được.

## 5. Vòng đời giá trị: set, get và remove

### 5.1. Xóa giá trị khi phạm vi sử dụng kết thúc

Với thread được tái sử dụng, đặc biệt là platform thread trong executor, giá trị ThreadLocal có thể còn lại sau khi tác vụ kết thúc. Mẫu an toàn là đặt giá trị và xóa nó trong finally:

    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    void handle(RequestContext context) {
        CURRENT.set(context);
        try {
            callBusinessLogic();
        } finally {
            CURRENT.remove();
        }
    }

remove xóa entry của ThreadLocal hiện tại khỏi bảng local của thread hiện tại. Nếu lần sau gọi get với ThreadLocal có initialValue, giá trị có thể được khởi tạo lại.

Đối với virtual thread ngắn hạn theo từng tác vụ, khi thread kết thúc và không còn tham chiếu tới nó, bảng local cùng các giá trị chỉ được thread đó giữ có thể trở thành đối tượng đủ điều kiện để GC thu hồi. Điều này không có nghĩa là có thể bỏ qua vòng đời:

- Virtual thread có thể sống lâu hơn dự kiến do chờ I/O, retry hoặc chờ sự kiện.
- Một đoạn xử lý có thể kết thúc sớm hơn toàn bộ vòng đời virtual thread.
- Thư viện hoặc ứng dụng có thể chạy trên cả platform thread lẫn virtual thread.
- Dữ liệu nhạy cảm nên được xóa khỏi phạm vi truy cập ngay khi không còn cần thiết.

Do đó, finally/remove vẫn là mẫu tốt khi ThreadLocal có phạm vi theo request hoặc theo thao tác. Với ThreadLocal chỉ dùng trong toàn bộ một virtual thread ngắn hạn, cần đánh giá theo vòng đời thực tế thay vì thêm remove một cách máy móc ở mọi dòng mã.

### 5.2. ThreadLocalMap và stale entry

Trong triển khai Java thông dụng, key của ThreadLocalMap được giữ bằng weak reference, còn value được giữ bằng strong reference. Nếu đối tượng ThreadLocal làm key bị GC trong khi thread vẫn còn sống, entry có thể trở thành stale: key không còn nhưng value vẫn được giữ cho đến khi bảng thực hiện một đợt dọn dẹp phù hợp.

Điều này không nên được hiểu là mọi ThreadLocal đều tự động rò rỉ. Tuy nhiên, việc tạo ThreadLocal động, bỏ tham chiếu tới key và để thread sống lâu có thể làm value tồn tại lâu hơn mong đợi. Cách phòng ngừa:

- Ưu tiên ThreadLocal có vòng đời rõ ràng, thường là static final khi thật sự cần dùng chung một khóa.
- Gọi remove khi phạm vi sử dụng kết thúc.
- Tránh tạo ThreadLocal mới lặp đi lặp lại trong mỗi request.
- Không dùng việc key là weak reference như một cơ chế quản lý vòng đời value.

Static final giúp key có vòng đời rõ ràng, nhưng không thay thế việc xóa value khi cần. Một static ThreadLocal có thể vẫn giữ giá trị lớn trên từng thread còn sống.

## 6. InheritableThreadLocal: chú ý việc truyền dữ liệu sang virtual thread con

ThreadLocal thông thường không tự động truyền giá trị từ thread cha sang thread con. InheritableThreadLocal được thiết kế để truyền một giá trị khi tạo thread con.

Virtual thread có hỗ trợ cơ chế này. Theo mặc định, virtual thread được tạo bằng builder kế thừa các giá trị InheritableThreadLocal; có thể tắt hành vi kế thừa khi tạo thread nếu ứng dụng không cần nó.

Ví dụ:

    private static final InheritableThreadLocal<RequestContext> CONTEXT =
        new InheritableThreadLocal<>();

    void parentTask(RequestContext context) {
        CONTEXT.set(context);
        Thread child = Thread.ofVirtual().start(() -> {
            use(CONTEXT.get());
        });
    }

Mặc định, childValue của InheritableThreadLocal trả về chính tham chiếu giá trị từ thread cha. Đây không phải bản sao sâu của object. Vì thế:

- Nếu giá trị là object mutable, cha và con có thể cùng nhìn thấy một object và phát sinh race condition.
- Nếu ứng dụng tùy biến childValue để sao chép một context lớn, mỗi thread con có thể tạo thêm một bản sao, làm tăng heap.
- Nếu nhiều virtual thread con được tạo trong một request, việc truyền một object graph lớn có thể kéo dài thời gian sống của dữ liệu hoặc nhân bản nó.

Nếu không cần kế thừa, có thể tạo thread factory tắt tính năng này:

    ThreadFactory factory = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .factory();

    try (ExecutorService executor =
             Executors.newThreadPerTaskExecutor(factory)) {
        executor.submit(() -> processOneTask());
    }

Cần xác nhận phiên bản JDK và cách executor được cấu hình trong ứng dụng. Việc tắt kế thừa có thể làm mất context mà thư viện đang trông đợi; hãy thay bằng truyền tham số tường minh hoặc một cơ chế context phù hợp, không chỉ tắt để giảm bộ nhớ rồi bỏ qua lỗi chức năng.

Cũng cần phân biệt ThreadLocal với InheritableThreadLocal: chỉ loại thứ hai có hành vi kế thừa khi tạo thread. Việc virtual thread mount lên carrier không phải là sự kiện kế thừa context.

## 7. Chọn cách truyền context phù hợp

Không phải mọi dữ liệu theo request đều cần ThreadLocal. Chọn cơ chế theo mục đích và vòng đời.

| Nhu cầu | Lựa chọn thường phù hợp | Lưu ý |
|---|---|---|
| Truyền một vài tham số qua các lời gọi | Tham số tường minh | Dễ kiểm tra, dễ hiểu luồng dữ liệu |
| Context bất biến trong phạm vi lời gọi lồng nhau | ScopedValue trên JDK hỗ trợ | Binding có phạm vi, phù hợp với context chỉ đọc |
| Tích hợp API cũ yêu cầu trạng thái theo thread | ThreadLocal | Giới hạn dữ liệu và xóa đúng lúc |
| Tài nguyên có số lượng hữu hạn | Pool dùng chung có giới hạn hoặc Semaphore | Không tạo một bản riêng cho từng virtual thread |
| Cache dữ liệu bất biến | Cache dùng chung có giới hạn | Phải có chính sách eviction và giới hạn dung lượng |

### 7.1. Tham số tường minh

Khi một hàm chỉ cần request ID, tenant ID hoặc deadline, truyền chúng như tham số thường làm cho phụ thuộc trở nên rõ ràng:

    void handle(Request request, RequestContext context) {
        validate(request, context);
        service.execute(request, context);
    }

Cách này tránh trạng thái ẩn, dễ viết unit test và không tạo một bản context gắn với mỗi thread chỉ để chuyển dữ liệu qua vài lời gọi. Đổi lại, chữ ký hàm có thể dài hơn; có thể gom các giá trị liên quan vào một context nhỏ, bất biến.

### 7.2. ScopedValue cho context có phạm vi

ScopedValue được chuẩn hóa trong JDK 25. Ở các JDK trước đó, tính năng này từng ở trạng thái preview và cần kiểm tra đúng phiên bản cùng cờ chạy/biên dịch. ScopedValue phù hợp khi cần cung cấp một binding chỉ đọc trong một phạm vi thực thi, thay vì một biến có thể thay đổi tùy ý theo thread.

Ví dụ trên JDK 25:

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            service.execute();
        });
    }

    void logCurrentRequest() {
        logger.info("requestId=" + REQUEST_ID.get());
    }

Binding có hiệu lực trong phạm vi run và được khôi phục khi phạm vi đó kết thúc, kể cả khi có exception. Điều này làm rõ vòng đời context và tránh kiểu set/remove thủ công cho một số trường hợp truyền dữ liệu một chiều. Giá trị được bind vẫn có thể là một object mutable; ScopedValue không tự biến object đó thành immutable hoặc thread-safe.

ScopedValue không phải pool tài nguyên và không thay thế mọi ThreadLocal. Cần xem tài liệu của phiên bản JDK và mô hình structured concurrency đang dùng để hiểu chính xác cách context được truyền tới tác vụ con.

### 7.3. Các thư viện logging, tracing và security

Một số thư viện dùng ThreadLocal để lưu MDC, trace context hoặc security context. Khi bật virtual thread:

- Kiểm tra phiên bản thư viện có hỗ trợ virtual thread và cơ chế context propagation hay không.
- Xác minh context có được truyền qua executor, callback hoặc tác vụ bất đồng bộ khác không.
- Xóa MDC/security context tại điểm kết thúc request nếu thư viện yêu cầu.
- Tránh giữ toàn bộ object request trong local chỉ để ghi một vài trường log.
- Không giả định ThreadLocal của thread hiện tại tự xuất hiện trong mọi tác vụ được submit sang executor khác.

Đặc biệt, context propagation và resource pooling là hai vấn đề khác nhau. Truyền được request ID không có nghĩa là nên giữ một connection hoặc buffer riêng cho từng virtual thread.

## 8. Các ví dụ thiết kế tốt hơn

### 8.1. Dùng object bất biến, dùng chung thay vì tạo local theo thread

Một số object vốn đã thread-safe hoặc immutable không cần ThreadLocal:

    private static final DateTimeFormatter FORMATTER =
        DateTimeFormatter.ISO_OFFSET_DATE_TIME;

    String format(Instant instant) {
        return FORMATTER.format(instant.atOffset(ZoneOffset.UTC));
    }

DateTimeFormatter là immutable và thread-safe, nên có thể dùng chung. Không cần tạo một formatter riêng trong mỗi virtual thread chỉ để tránh đồng bộ.

Với thư viện cũ dùng object mutable như SimpleDateFormat, không nên tự động kết luận rằng ThreadLocal là lựa chọn tốt nhất. Hãy ưu tiên API hiện đại, object theo phạm vi thao tác hoặc một giải pháp đồng bộ có đo đạc.

### 8.2. Dùng buffer có giới hạn thay vì cache vô hạn theo thread

Nếu một bộ xử lý thực sự cần tái sử dụng buffer lớn, hãy cân nhắc pool dùng chung với giới hạn. Ví dụ minh họa:

    final class BoundedBufferPool {
        private final BlockingQueue<byte[]> buffers;

        BoundedBufferPool(int count, int bufferSize) {
            this.buffers = new ArrayBlockingQueue<>(count);
            for (int i = 0; i < count; i++) {
                buffers.add(new byte[bufferSize]);
            }
        }

        byte[] borrow(long timeout, TimeUnit unit)
                throws InterruptedException {
            return buffers.poll(timeout, unit);
        }

        void release(byte[] buffer) {
            if (buffer != null) {
                buffers.offer(buffer);
            }
        }
    }

Cách dùng:

    byte[] buffer = pool.borrow(200, TimeUnit.MILLISECONDS);
    if (buffer == null) {
        throw new ServiceOverloadedException();
    }

    try {
        decodeAndProcess(request, buffer);
    } finally {
        pool.release(buffer);
    }

Pool trên chỉ minh họa ý tưởng. Trong mã thực tế cần xác nhận buffer trả về đúng pool, không trả hai lần, không dùng sau khi trả và xử lý an toàn khi tác vụ bị hủy. Nếu buffer không có trạng thái riêng cần tái sử dụng, cấp phát cục bộ có thể đơn giản và an toàn hơn. Chỉ dùng pool khi phép đo chứng minh lợi ích.

### 8.3. Giới hạn số tác vụ đi vào vùng tài nguyên đắt

Nếu mỗi tác vụ cần một kết nối tới hệ thống bên ngoài, hãy giới hạn số tác vụ đồng thời sử dụng kết nối bằng pool có maximum size hoặc Semaphore. Virtual thread có thể chờ permit mà không cần chiếm một platform thread trong suốt thời gian chờ.

Ví dụ:

    private final Semaphore permits = new Semaphore(40);

    void callRemoteService() throws InterruptedException {
        if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new ServiceOverloadedException();
        }
        try {
            useBoundedConnectionPool();
        } finally {
            permits.release();
        }
    }

Giá trị 40 chỉ là ví dụ, không phải khuyến nghị mặc định. Số permit phải dựa trên giới hạn dịch vụ downstream, kích thước connection pool, thời gian xử lý, timeout và tải đo được. Nếu đã có connection pool quản lý giới hạn phù hợp, tránh thêm một lớp semaphore dư thừa mà không có lý do rõ ràng.

## 9. Đo và chẩn đoán chi phí ThreadLocal

### 9.1. Phân biệt allocation với retained heap

Hai hiện tượng thường bị nhầm:

- Allocation rate cao: ứng dụng tạo nhiều object trong một đơn vị thời gian. Có thể dẫn đến GC thường xuyên dù object sớm được thu hồi.
- Retained heap cao: object vẫn còn được tham chiếu và không thể thu hồi. ThreadLocal có thể góp phần giữ object graph sống lâu hơn.

Một ThreadLocal cache theo virtual thread có thể vừa làm tăng allocation khi mỗi thread khởi tạo giá trị, vừa làm tăng retained heap trong suốt thời gian các thread đó còn hoạt động. Cần đo cả hai thay vì chỉ xem số lần GC.

### 9.2. Các chỉ số nên theo dõi

| Nhóm | Chỉ số hoặc dấu hiệu | Câu hỏi cần trả lời |
|---|---|---|
| Concurrency | Số tác vụ/virtual thread đang hoạt động, số tác vụ chờ | Có bao nhiêu thread đồng thời giữ context? |
| Heap | Heap used, live set sau GC, old-generation occupancy | Bộ nhớ có giảm sau khi tải kết thúc không? |
| Allocation | Allocation rate, lớp object được tạo nhiều | ThreadLocal có khởi tạo nhiều buffer/context không? |
| GC | Tần suất GC, thời gian pause, promotion | Object sống lâu có đẩy áp lực sang old generation không? |
| Tài nguyên | Connection đang mượn, số waiter, timeout | Nghẽn nằm ở heap hay ở pool/downstream? |
| Container | RSS, giới hạn memory, OOM kill | Bộ nhớ ngoài heap có góp phần làm container vượt giới hạn không? |

Không có một metric JVM tiêu chuẩn duy nhất cho biết tổng byte đang được giữ bởi mọi ThreadLocal của ứng dụng. Cần kết hợp số tác vụ đồng thời, heap profile, heap dump và hiểu biết về các lớp dữ liệu mà ứng dụng lưu.

### 9.3. Quy trình kiểm tra khi heap tăng theo tải

1. Ghi nhận mức concurrency, request rate và thời gian xử lý khi heap bắt đầu tăng.
2. So sánh heap sau GC ở trạng thái nhàn rỗi, tải ổn định và sau khi tải kết thúc.
3. Dùng Java Flight Recorder hoặc công cụ profiling tương đương để xem allocation theo lớp và theo giai đoạn tải.
4. Khi cần xác định object bị giữ, lấy heap dump trong môi trường phù hợp và xem dominator tree, đường tham chiếu tới object.
5. Tìm các entry ThreadLocalMap và object graph được giữ bởi chúng. Tên lớp nội bộ có thể khác theo JDK; không phụ thuộc vào một chi tiết triển khai duy nhất.
6. Kiểm tra mã ứng dụng và thư viện: ThreadLocal nào được khởi tạo, giá trị nào được lưu, có remove không, virtual thread có sống lâu không.
7. Chạy lại tải với thay đổi nhỏ, ví dụ bỏ cache ThreadLocal, giảm payload context hoặc giới hạn concurrency, rồi so sánh live set và latency.

Có thể dùng các lệnh chẩn đoán JDK như sau, tùy quyền truy cập và môi trường chạy:

    jcmd <pid> GC.class_histogram
    jcmd <pid> GC.heap_dump /path/to/heap.hprof

Class histogram cho thấy lớp nào có nhiều instance hoặc chiếm nhiều bộ nhớ ước tính, nhưng không tự chứng minh object nào bị ThreadLocal giữ. Heap dump và đường tham chiếu mới giúp xác định quan hệ giữ object. JFR hữu ích để xem allocation theo thời gian; heap dump hữu ích để xem object còn sống và vì sao nó còn sống.

Nếu RSS của container tăng nhưng heap không tăng tương ứng, cần kiểm tra thêm direct buffer, native memory, metaspace, thread stack, thư viện native và giới hạn container. Không nên quy mọi mức tăng RSS cho ThreadLocal.

### 9.4. Thiết kế thử nghiệm tải có kiểm soát

Một thử nghiệm hữu ích nên so sánh ít nhất ba biến thể:

- Không lưu dữ liệu theo thread; truyền context tường minh.
- Lưu một giá trị nhỏ trong ThreadLocal.
- Lưu object/buffer lớn trong ThreadLocal để kiểm tra giới hạn xấu nhất.

Giữ nguyên số request, payload, thời gian chờ I/O và concurrency giữa các lần chạy. Đo:

- Heap live set và peak heap.
- Allocation rate và số lần GC.
- Latency p50/p95/p99.
- Số virtual thread đồng thời.
- Số buffer/context được tạo và thời gian chúng còn được giữ.
- Tỷ lệ timeout, reject và queue wait.

Không nên chỉ dùng microbenchmark để kết luận về toàn hệ thống. Kết quả cần được xác nhận bằng tải gần với production, có tính đến giới hạn CPU, heap và memory của container.

## 10. Checklist thiết kế trước khi đưa lên production

- [ ] Xác định ThreadLocal nào thực sự được truy cập trên đường đi của request.
- [ ] Ước lượng số virtual thread đồng thời có khởi tạo local, không chỉ số thread tối đa được tạo trong cả ngày.
- [ ] Ước lượng kích thước object graph của từng giá trị, bao gồm buffer, collection và tham chiếu gián tiếp.
- [ ] Không dùng ThreadLocal như object pool theo thread nếu virtual thread được tạo mới cho mỗi tác vụ và không có cơ hội tái sử dụng.
- [ ] Ưu tiên object immutable/thread-safe dùng chung khi phù hợp.
- [ ] Dùng tham số tường minh hoặc ScopedValue cho context có phạm vi khi phù hợp với phiên bản JDK.
- [ ] Kiểm tra InheritableThreadLocal và quyết định có cần kế thừa context sang virtual thread con hay không.
- [ ] Xóa ThreadLocal tại điểm kết thúc phạm vi nếu thread có thể sống lâu hoặc được tái sử dụng.
- [ ] Giữ connection pool, buffer pool, queue và semaphore có giới hạn độc lập với số virtual thread.
- [ ] Đặt timeout, deadline và chính sách overload/reject cho tài nguyên có giới hạn.
- [ ] Đo heap live set, allocation, GC và RSS dưới tải đồng thời đại diện.
- [ ] Kiểm tra thư viện logging, tracing, security và driver có dùng ThreadLocal ẩn hay không.

## 11. Tình huống minh họa

Một API nhận 30.000 request đồng thời. Mỗi request chạy trên một virtual thread và thực hiện hai việc:

1. Gọi một dịch vụ HTTP bên ngoài, có thể chờ vài trăm mili giây.
2. Xử lý payload bằng parser và buffer.

Ban đầu, nhóm phát triển dùng ThreadLocal để giữ một parser cùng buffer 64 KiB cho mỗi thread. Trong lúc request chờ HTTP, virtual thread vẫn giữ parser, buffer và request context. Nếu 30.000 request đều đã khởi tạo local, riêng buffer có thể chiếm:

\[
30.000 \times 64\ \text{KiB} \approx 1,83\ \text{GiB}
\]

Đây mới là phần buffer, chưa tính parser, context, object request, map và các thành phần khác. Tăng số virtual thread làm heap tăng dù CPU chưa bận nhiều, bởi nhiều tác vụ đang chờ I/O nhưng vẫn giữ dữ liệu.

Một hướng thiết kế lại có thể là:

- Dùng parser dùng chung nếu parser thread-safe; nếu không, tạo parser trong phạm vi xử lý hoặc dùng pool có giới hạn đã đo đạc.
- Không giữ buffer lớn trong ThreadLocal suốt thời gian chờ HTTP. Chỉ cấp phát/mượn buffer ở đoạn xử lý cần nó và trả về ngay sau đó.
- Giữ request context tối thiểu; dùng tham số tường minh hoặc ScopedValue cho request ID và metadata bất biến.
- Giới hạn số request đồng thời đi vào giai đoạn dùng tài nguyên downstream theo capacity thực tế.
- Đặt timeout cho HTTP và cho việc mượn buffer/connection; khi quá giới hạn, trả lỗi overload có kiểm soát thay vì tiếp tục tích lũy tác vụ.
- Đo lại peak heap, live set sau GC, latency và tỷ lệ timeout dưới cùng tải thử nghiệm.

Bài học không phải là virtual thread gây rò rỉ bộ nhớ. Vấn đề là một mô hình đồng thời lớn làm lộ rõ chi phí của dữ liệu được nhân theo thread. Khi thiết kế đúng vòng đời và giới hạn tài nguyên, virtual thread vẫn có thể mang lại khả năng mở rộng tốt mà không phải trả chi phí heap không kiểm soát.

## 12. Kết luận

ThreadLocal là cơ chế lưu trạng thái theo từng thread. Với virtual thread, trạng thái đó vẫn gắn với từng virtual thread chứ không được gom vào carrier thread. Vì có thể tồn tại rất nhiều virtual thread đồng thời, một giá trị nhỏ hoặc một cache từng hợp lý trong platform thread pool có thể trở thành khoản tiêu thụ heap lớn.

Khi dùng ThreadLocal trong ứng dụng virtual thread:

1. Tính chi phí theo số virtual thread đồng thời thực sự sử dụng local.
2. Tránh giữ buffer, parser, cache hoặc request context lớn theo từng virtual thread nếu không có lý do đo đạc rõ ràng.
3. Quản lý vòng đời bằng phạm vi hẹp và remove khi cần.
4. Kiểm soát InheritableThreadLocal để không vô tình truyền hoặc nhân bản context lớn.
5. Chọn tham số tường minh, ScopedValue, object dùng chung hoặc pool có giới hạn theo đúng loại dữ liệu.
6. Xác minh bằng profiling, heap dump và thử nghiệm tải; không suy đoán chỉ từ số lượng thread.

Quản lý ThreadLocal đúng cách là một phần của quản lý heap và vòng đời tài nguyên runtime. Khả năng tạo nhiều virtual thread chỉ hữu ích khi dữ liệu, kết nối, buffer và các tài nguyên mà chúng sử dụng cũng được giới hạn và quan sát có chủ đích.
