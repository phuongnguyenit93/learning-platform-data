# Quản lý vòng đời dữ liệu theo request và theo phiên

## 1. Vì sao phải chọn đúng phạm vi sống của dữ liệu?

Một ứng dụng web xử lý nhiều request trong suốt vòng đời của một người dùng. Mỗi request tạo dữ liệu tạm thời như tham số đầu vào, object trung gian, kết quả truy vấn và response. Một số dữ liệu cần được giữ qua nhiều request, ví dụ ngôn ngữ hiển thị, lựa chọn giao diện, giỏ hàng hoặc trạng thái quy trình nhiều bước. Hai nhóm dữ liệu này có thời gian sống khác nhau và cần được quản lý theo phạm vi khác nhau.

Nếu giữ dữ liệu chỉ cần cho một request trong session, object có thể nằm trên heap lâu hơn nhiều so với nhu cầu. Nếu đặt dữ liệu cần dùng xuyên suốt phiên vào request scope, ứng dụng phải truy vấn hoặc tính toán lại ở mỗi request. Chọn sai phạm vi có thể gây tăng heap, tăng allocation, dữ liệu cũ, race condition và lỗi nhất quán giữa các request.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, quản lý heap và cấp phát đối tượng cần gắn với vòng đời nghiệp vụ. Bài này tập trung vào việc phân chia dữ liệu theo:

- **Request scope:** dữ liệu chỉ cần trong một lần xử lý request.
- **Session scope:** dữ liệu cần tồn tại qua nhiều request trong một phiên người dùng hoặc một phiên nghiệp vụ.
- **Application scope:** dữ liệu dùng chung cho nhiều người dùng trong toàn bộ vòng đời ứng dụng, chẳng hạn cấu hình bất biến hoặc cache có giới hạn.

Trọng tâm là request và session. Application scope được đề cập để làm rõ ranh giới: dữ liệu cần dùng nhiều lần không mặc nhiên phải được đưa vào session; có thể nó thuộc cache dùng chung hoặc kho dữ liệu bền vững.

## 2. Phân biệt request scope và session scope

### 2.1. Request scope

Request scope bắt đầu khi server tiếp nhận một request và kết thúc khi việc xử lý request hoàn tất. Dữ liệu phù hợp với phạm vi này gồm:

- Tham số, header và metadata của request.
- DTO đã parse từ payload.
- Kết quả kiểm tra quyền cho request hiện tại.
- Object trung gian phục vụ validation, mapping và serialization.
- Kết quả truy vấn chỉ dùng để tạo response hiện tại.
- Correlation ID, trace context và thông tin chẩn đoán của request.

Khi request kết thúc, các object chỉ thuộc request nên không còn reference sống từ thành phần dài hạn. Khi đó chúng trở thành eligible for garbage collection; GC thu hồi vào thời điểm phù hợp, không nhất thiết ngay lúc response được gửi.

Request scope giúp giới hạn thời gian giữ object. Nó cũng giúp giảm chia sẻ mutable state giữa các request và làm code dễ kiểm thử hơn.

### 2.2. Session scope

Session scope tồn tại qua nhiều request được gắn với cùng một phiên. Trong ứng dụng web, phiên thường được nhận diện qua session cookie hoặc token; server dùng định danh đó để tìm trạng thái phiên tương ứng.

Dữ liệu có thể phù hợp với session gồm:

- Ngôn ngữ hoặc tùy chọn giao diện do người dùng chọn.
- Một giỏ hàng nhỏ chưa được lưu thành đơn hàng.
- Trạng thái của một quy trình nhiều bước cần tiếp tục qua nhiều trang.
- Một số lựa chọn tạm thời mà người dùng cần giữ trong thời gian phiên hoạt động.

Session không phải nơi lưu mọi dữ liệu người dùng. Hồ sơ, đơn hàng, quyền truy cập và dữ liệu nghiệp vụ cần bền vững thường thuộc database hoặc kho dữ liệu chuyên dụng. Session có thể giữ ID hoặc một snapshot nhỏ để giảm số lần tra cứu, nhưng dữ liệu gốc vẫn phải được quản lý theo nguồn có thẩm quyền.

### 2.3. So sánh vòng đời

| Tiêu chí | Request scope | Session scope |
|---|---|---|
| Bắt đầu | Khi server bắt đầu xử lý request | Khi tạo phiên hoặc lần đầu khởi tạo trạng thái phiên |
| Kết thúc | Khi request hoàn tất hoặc bị hủy | Khi hết hạn, logout, bị invalidate hoặc bị thu hồi |
| Phạm vi truy cập | Một lần xử lý request | Nhiều request cùng phiên |
| Thời gian giữ | Thường ngắn | Có thể kéo dài nhiều phút hoặc nhiều giờ |
| Chia sẻ | Không nên chia sẻ mutable state giữa request | Có thể được nhiều request đồng thời cùng truy cập |
| Rủi ro chính | Giữ object sau request hoặc async task kéo dài lifetime | Session phình to, stale data, race và memory retention |
| Nơi lưu phù hợp | Stack, request context và object tạm trên heap | Session store có TTL, có giới hạn và có cơ chế đồng bộ |

Một nguyên tắc thực tế là giữ dữ liệu ở phạm vi ngắn nhất đáp ứng được yêu cầu nghiệp vụ. Chỉ chuyển dữ liệu sang session khi có lý do rõ ràng là request tiếp theo cần nó.

## 3. Vòng đời dữ liệu theo request

Một request thường đi qua các giai đoạn sau:

    Nhận request
        |
        v
    Tạo request context và parse input
        |
        v
    Validate / authorize
        |
        v
    Truy vấn và xử lý nghiệp vụ
        |
        v
    Tạo response
        |
        v
    Hoàn tất request
        |
        v
    Bỏ tham chiếu tới dữ liệu tạm

Trong suốt quá trình, các object có thể được tạo trên heap. Một số biến cục bộ có thể nằm trong stack frame, nhưng object mà chúng tham chiếu thường được cấp phát trên heap. Khi stack frame kết thúc, reference cục bộ không còn tồn tại; tuy nhiên object chỉ có thể được thu hồi khi không còn đường tham chiếu reachable khác.

### 3.1. Tạo dữ liệu tạm trong request

Ví dụ một endpoint tìm kiếm sản phẩm:

    SearchResponse search(SearchRequest request) {
        SearchCriteria criteria = validateAndBuildCriteria(request);
        List<Product> products = repository.search(criteria);
        return mapper.toResponse(products);
    }

SearchCriteria và danh sách kết quả chỉ cần cho request hiện tại nếu không có component nào giữ lại chúng. Khi phương thức hoàn tất và các object không còn reachable, chúng có thể được GC thu hồi.

Đây là cách sử dụng heap bình thường. Allocation nhiều không tự động có nghĩa là memory leak. Cần phân biệt allocation rate cao với retained heap cao:

- Allocation rate cao: ứng dụng tạo nhiều object trong một đơn vị thời gian; GC có thể thu hồi nhanh nếu object có lifetime ngắn.
- Retained heap cao: object vẫn reachable và tiếp tục chiếm bộ nhớ sau khi request hoàn tất.

Một ứng dụng có thể có allocation rate cao nhưng heap sau GC ổn định. Ngược lại, chỉ một số ít object lớn bị giữ trong session hoặc cache cũng có thể làm retained heap tăng.

### 3.2. Kết thúc request không tự động giải phóng mọi object

Một object request có thể vẫn sống sau khi response được gửi nếu còn reference từ:

- Static field hoặc singleton service.
- Cache hoặc collection dùng chung.
- ThreadLocal chưa được xóa.
- Callback hoặc Future chưa hoàn tất.
- Tác vụ nền đã capture request object.
- Listener, event bus hoặc scheduler giữ closure.
- Log buffer hoặc queue bất đồng bộ lưu payload.

Ví dụ, một tác vụ nền capture toàn bộ request:

    executor.submit(() -> processLater(request));

Nếu request chứa payload lớn hoặc graph object phức tạp, các object đó có thể sống cho tới khi tác vụ hoàn tất. Nếu queue bị backlog, lifetime có thể kéo dài đáng kể.

Thường nên chuyển dữ liệu cần thiết thành một command nhỏ, bất biến, rồi đưa command vào queue:

    ProcessCommand command = new ProcessCommand(
        request.orderId(),
        request.actorId()
    );

    executor.submit(() -> processLater(command));

Command chỉ giữ những field cần cho công việc nền. Nếu tác vụ cần dữ liệu lớn, có thể lưu payload vào object storage hoặc database rồi truyền ID thay vì giữ toàn bộ graph trong heap.

### 3.3. Async task và request context

Trong xử lý bất đồng bộ, request scope có thể kết thúc trước khi tác vụ con hoàn tất. Cần xác định rõ dữ liệu nào được phép sống lâu hơn request.

Không nên truyền nguyên request context vào tác vụ nền nếu nó chứa:

- Request/response object do framework quản lý.
- Servlet stream hoặc socket đã đóng khi request kết thúc.
- Security context có lifetime ngắn.
- ThreadLocal chỉ hợp lệ trên thread ban đầu.
- DTO lớn không cần thiết cho công việc nền.

Hãy tạo context riêng cho tác vụ, chứa correlation ID, actor ID hoặc deadline đã được chuyển đổi theo hợp đồng. Nếu tác vụ cần quyền truy cập hoặc dữ liệu nhạy cảm, phải xác định cách kiểm tra lại quyền và thời điểm hiệu lực.

### 3.4. Request timeout và cancellation

Khi request bị timeout hoặc client disconnect, tác vụ nền có thể vẫn chạy. Việc server ngừng chờ response không tự động hủy mọi công việc con.

Nếu nghiệp vụ yêu cầu dừng, truyền cancellation signal tới các bước con và đóng resource mà tác vụ sở hữu. Nếu công việc cần tiếp tục sau khi client ngắt kết nối, hãy tách nó thành background job có ID và trạng thái riêng; không dựa vào request object đã hết vòng đời.

## 4. Vòng đời dữ liệu theo session

Session bắt đầu khi server tạo trạng thái phiên và kết thúc khi phiên hết hạn hoặc bị invalidate. Khác với request scope, session state có thể được truy cập bởi nhiều request trong cùng một phiên và có thể tồn tại lâu hơn nhiều.

### 4.1. Dữ liệu nào nên được giữ trong session?

Một session nên giữ dữ liệu nhỏ, cần thiết cho trải nghiệm liên tục giữa các request. Ví dụ:

    session.setAttribute("locale", "vi");
    session.setAttribute("cartId", cartId);
    session.setAttribute("checkoutStep", "ADDRESS");

Các giá trị này nhỏ và mô tả trạng thái hiện tại. Với giỏ hàng lớn, nên lưu dữ liệu hàng hóa trong database hoặc cart store, còn session giữ cartId. Với quy trình thanh toán, session có thể giữ processId hoặc bước hiện tại; dữ liệu giao dịch và trạng thái thanh toán cần nằm trong hệ thống nghiệp vụ có tính bền vững và kiểm soát truy cập.

### 4.2. Tránh lưu cả object graph lớn

Một object được lưu vào session có thể giữ toàn bộ graph object mà nó tham chiếu. Ví dụ:

    session.setAttribute("user", fullUserEntity);

Nếu fullUserEntity chứa danh sách đơn hàng, quyền, profile, ảnh, quan hệ lazy-loaded hoặc cache nội bộ, toàn bộ graph có thể bị giữ trong heap suốt thời gian session tồn tại.

Một thiết kế gọn hơn:

    session.setAttribute("userId", userId);
    session.setAttribute("displayName", displayName);
    session.setAttribute("locale", locale);

Dữ liệu chi tiết được truy vấn khi cần và có thể được cache ở tầng phù hợp. Session nên giữ những giá trị nhỏ, ít thay đổi và cần cho nhiều request.

### 4.3. Không lưu tài nguyên runtime vào session

Không đặt các tài nguyên có vòng đời riêng vào session, ví dụ:

- JDBC Connection hoặc transaction.
- FileInputStream, OutputStream hoặc socket.
- Thread, ExecutorService hoặc Future đang chạy.
- Direct buffer hoặc buffer mượn từ pool.
- Lock, monitor hoặc object không thể serialize.
- Request/response object của framework.

Những tài nguyên này cần được đóng hoặc quản lý theo owner riêng. Nếu đặt chúng vào session, chúng có thể bị giữ qua nhiều request, không được release khi session bị replicate hoặc serialize, và không hoạt động khi session được chuyển sang node khác.

Session nên lưu dữ liệu mô tả trạng thái, không lưu handle tới tài nguyên hệ điều hành hoặc tài nguyên runtime đang mở.

## 5. Session memory budget: số phiên nhân với kích thước trạng thái

Session scope kéo dài nên tổng bộ nhớ phụ thuộc số phiên đang hoạt động và kích thước dữ liệu mỗi phiên.

Một mô hình ước lượng:

    Session heap usage
      ≈ số session đang sống
        × kích thước retained trung bình mỗi session
        + overhead của map, key, object và reference

Ví dụ, nếu có 40.000 session hoạt động và mỗi session giữ trung bình 12 KB dữ liệu, payload logic đã vào khoảng 480 MB. Con số thực tế còn tăng do object header, collection, String representation, alignment, reference và cấu trúc session manager.

Đây chỉ là ước lượng để lập ngân sách, không phải phép đo heap chính xác. Cần đo retained size bằng heap dump hoặc công cụ profiler.

### 5.1. Số phiên có thể tăng đột biến

Session thường tăng theo số người dùng đồng thời, nhưng cũng có thể tăng do:

- Session được tạo ngay cả với request không cần đăng nhập.
- Bot hoặc client tự động tạo nhiều session.
- TTL quá dài.
- Session không được invalidate khi logout.
- Cleanup/eviction không hoạt động hoặc không theo kịp.
- Sticky session giữ trạng thái lâu trên từng node.
- Session replication làm tăng bộ nhớ ở nhiều node.

Không phải mọi session đều có cùng kích thước hoặc hoạt động liên tục. Cần theo dõi số session active, idle, expired, tổng retained size và tốc độ tạo/hủy session.

### 5.2. Giới hạn kích thước session

Có thể đặt giới hạn ở nhiều tầng:

- Giới hạn số thuộc tính trong session.
- Giới hạn kích thước từng thuộc tính hoặc payload.
- Giới hạn tổng kích thước session.
- Giới hạn số session theo user hoặc tenant.
- Giới hạn số session đồng thời trên mỗi node.
- Giới hạn thời gian sống và thời gian idle.

Nếu session vượt giới hạn, ứng dụng cần có hành vi rõ ràng: từ chối dữ liệu mới, chuyển dữ liệu lớn sang store riêng hoặc loại bỏ dữ liệu có thể tái tạo. Không nên âm thầm cắt một object graph mà làm trạng thái nghiệp vụ sai lệch.

### 5.3. TTL và idle expiration

Session thường có idle timeout: nếu không có request trong một khoảng thời gian, session được xem là hết hạn. Một số hệ thống còn có absolute lifetime để giới hạn tổng thời gian sống bất kể hoạt động.

Hai loại thời hạn có mục đích khác nhau:

- Idle timeout giải phóng session không còn được sử dụng.
- Absolute lifetime giới hạn thời gian một phiên có thể tồn tại liên tục.

Khi session hết hạn, cần loại bỏ trạng thái khỏi store và giải phóng reference. Với distributed session store, TTL phải được áp dụng ở nơi lưu dữ liệu; việc chỉ đánh dấu hết hạn ở một node có thể không thu hồi dữ liệu ở các node khác.

## 6. Session expiration, logout và cleanup

### 6.1. Hết hạn tự động

Session store hoặc session manager cần cơ chế expiration và eviction. Một session đã hết hạn không nên tiếp tục được trả về như trạng thái hợp lệ.

Cleanup có thể diễn ra theo chu kỳ hoặc lazy expiration khi truy cập. Lazy expiration tiết kiệm công việc định kỳ nhưng session hết hạn có thể vẫn chiếm bộ nhớ cho tới khi được truy cập hoặc được sweep. Vì vậy, cần biết semantics của implementation đang dùng.

### 6.2. Logout và invalidate

Logout thường phải invalidate session hoặc xóa trạng thái xác thực liên quan. Với servlet API, ví dụ:

    HttpSession session = request.getSession(false);

    if (session != null) {
        session.invalidate();
    }

invalidate() kết thúc session theo hợp đồng của container. Nó không thay thế việc đóng các tài nguyên mà ứng dụng đã gắn sai vào session. Đó là lý do không nên lưu connection, stream hoặc thread vào session.

Nếu session chứa listener hoặc object có cleanup callback, cần tuân thủ API của framework để cleanup chạy an toàn. Không giả định mọi object trong session đều được gọi close() tự động.

### 6.3. Logout không đồng nghĩa xóa mọi dữ liệu nghiệp vụ

Giỏ hàng, đơn hàng nháp hoặc trạng thái quy trình có thể cần tiếp tục tồn tại sau khi người dùng logout. Nếu dữ liệu cần tồn tại độc lập với phiên, hãy lưu nó vào kho dữ liệu nghiệp vụ và chỉ xóa session reference.

Tách session state khỏi dữ liệu bền vững giúp tránh mất dữ liệu khi session hết hạn hoặc người dùng đăng nhập từ thiết bị khác.

### 6.4. Cleanup khi ứng dụng shutdown

Khi ứng dụng dừng, session manager hoặc distributed store cần xử lý trạng thái theo cơ chế của nền tảng. Không nên dựa vào việc process kết thúc để bảo đảm mọi dữ liệu session được lưu hoặc xóa đúng cách.

Nếu session nằm trong heap của process, chúng sẽ biến mất khi process dừng, trừ khi có replication hoặc persistence. Nếu session nằm trong external store, TTL và quy trình cleanup thuộc về store đó. Cần xác định rõ yêu cầu: session mất khi restart hay phải được khôi phục.

## 7. Thread safety: nhiều request có thể cùng truy cập một session

Một người dùng có thể mở nhiều tab hoặc gửi request song song. Hai request cùng session có thể đọc và ghi trạng thái cùng lúc.

Ví dụ:

1. Request A đọc cart có 2 sản phẩm.
2. Request B cũng đọc cart có 2 sản phẩm.
3. A thêm sản phẩm thứ ba và ghi cart có 3 sản phẩm.
4. B thay đổi số lượng sản phẩm thứ hai rồi ghi cart dựa trên snapshot cũ.
5. Cập nhật của A có thể bị ghi đè.

Đây là lost update. Session tồn tại qua nhiều request không có nghĩa thao tác trên object trong session tự động thread-safe.

### 7.1. Mutable object trong session

Nếu session giữ một ArrayList hoặc HashMap và nhiều request cùng sửa, có thể xảy ra race condition hoặc cấu trúc dữ liệu không nhất quán.

Các lựa chọn gồm:

- Đồng bộ hóa thao tác đọc/ghi nếu critical section ngắn.
- Dùng immutable value và thay toàn bộ snapshot theo một thao tác atomic.
- Dùng ConcurrentHashMap cho cấu trúc phù hợp, nhưng nhớ rằng thao tác nhiều bước vẫn có thể không atomic.
- Dùng version number và optimistic locking ở store.
- Chuyển trạng thái nghiệp vụ sang database có transaction.

Không nên khóa toàn bộ session trong thời gian dài, đặc biệt khi bên trong lock có I/O. Một request chậm có thể chặn mọi request khác của cùng session.

### 7.2. Cập nhật session theo phiên bản

Một mô hình optimistic update:

    SessionState current = sessionStore.load(sessionId);

    SessionState updated = current.withPreference(newPreference);

    boolean saved = sessionStore.compareAndSet(
        sessionId,
        current.version(),
        updated
    );

    if (!saved) {
        retryOrReturnConflict();
    }

Đây là pseudo-code. API thực tế của session store có thể dùng version, ETag hoặc transaction. Ý tưởng là chỉ ghi nếu phiên bản hiện tại chưa bị request khác thay đổi. Khi xung đột, ứng dụng có thể tải lại, hợp nhất thay đổi hoặc trả lỗi conflict theo nghiệp vụ.

### 7.3. Session replication và nhiều node

Trong hệ thống nhiều replica, một session có thể được lưu trên một node, replicate sang node khác hoặc lưu trong external store. Cần hiểu:

- Sticky session có được bật không?
- Session có được replicate đồng bộ hay bất đồng bộ?
- Hai node có thể cùng ghi một session không?
- Serialization có giữ được kiểu dữ liệu và version không?
- TTL được tính theo node hay theo store?
- Khi node chết, session mới nhất có được khôi phục không?

Sticky session giảm số lần chuyển node nhưng không giải quyết race giữa các request cùng session trên một node. External store hỗ trợ chia sẻ trạng thái giữa replica nhưng cần xử lý latency, consistency và failure của store.

## 8. Request context, ThreadLocal và dữ liệu theo phiên

Một số framework đặt request context hoặc security context vào ThreadLocal để code có thể truy cập mà không truyền tham số qua mọi hàm. Cách này thuận tiện với xử lý đồng bộ, nhưng dễ sai khi thread được tái sử dụng hoặc công việc chuyển sang executor khác.

### 8.1. ThreadLocal có thể giữ dữ liệu sau request

Thread pool thường tái sử dụng worker thread. Nếu ThreadLocal chứa request object mà không được xóa ở cuối request, worker có thể giữ object đó qua nhiều request.

Ví dụ:

    try {
        requestContext.set(context);
        processRequest();
    } finally {
        requestContext.remove();
    }

remove() cần chạy ở mọi nhánh, kể cả exception và cancellation. Chỉ set giá trị mới ở request tiếp theo không đủ để bảo đảm reference cũ được giải phóng đúng thời điểm.

### 8.2. Async boundary không tự mang context sang thread khác

Nếu code submit một tác vụ sang executor, ThreadLocal của thread ban đầu không tự động xuất hiện trên worker thread. Framework có thể cung cấp context propagation, nhưng cần hiểu dữ liệu nào được copy, dữ liệu nào được tham chiếu chung và thời điểm context được dọn.

Nên truyền context nhỏ và bất biến hoặc dùng cơ chế propagation có phạm vi rõ. Không truyền cả HttpServletRequest hoặc object session mutable vào thread nền.

### 8.3. Không dùng ThreadLocal thay cho session store

ThreadLocal gắn với thread, không gắn với người dùng hoặc phiên. Một request tiếp theo của cùng người dùng có thể chạy trên thread khác; một thread có thể xử lý request của nhiều người dùng theo thời gian.

Dữ liệu cần tồn tại qua nhiều request phải được lưu ở session store hoặc nguồn dữ liệu phù hợp, không được để trong ThreadLocal.

## 9. Request scope, session scope và application scope

Ngoài request và session, application scope cũng thường được dùng trong ứng dụng.

| Scope | Ví dụ phù hợp | Rủi ro nếu dùng sai |
|---|---|---|
| Request | DTO, validation result, response builder | Giữ request object trong cache hoặc tác vụ nền |
| Session | Locale, cartId, bước quy trình | Session phình to, stale state, race giữa request |
| Application | Cấu hình bất biến, cache có giới hạn, HTTP client dùng chung | Static mutable state, cache không giới hạn, rò rỉ reference |

Một cấu hình có thể được đọc ở application scope thay vì sao chép toàn bộ vào mọi session. Một HTTP client dùng chung thuộc application scope và được đóng khi service shutdown. Một connection pool cũng thuộc lifecycle của application/service, trong khi mỗi request chỉ mượn connection lease trong thời gian ngắn.

Đừng chọn scope chỉ vì framework cung cấp annotation hoặc container thuận tiện. Hãy chọn dựa trên yêu cầu lifetime, ownership, chia sẻ và giới hạn bộ nhớ.

## 10. Quan sát heap và phát hiện dữ liệu bị giữ sai scope

### 10.1. Allocation rate và retained heap

Hai metric cần phân biệt:

- Allocation rate: tốc độ tạo object, thường biểu diễn bằng byte/giây.
- Retained heap: lượng bộ nhớ sẽ được giải phóng nếu một object hoặc nhóm object không còn reachable.

Nếu allocation rate cao nhưng live set sau GC ổn định, có thể ứng dụng đang tạo nhiều object ngắn hạn. Khi đó, tối ưu có thể tập trung vào giảm allocation hoặc cải thiện throughput GC nếu thực sự cần.

Nếu retained heap tăng theo số session hoặc theo thời gian hoạt động, hãy tìm object bị giữ trong session, cache, static collection hoặc ThreadLocal.

### 10.2. Heap dump và dominator tree

Heap dump cho phép xem object graph và reference path. Dominator tree giúp tìm object hoặc collection đang giữ phần lớn retained heap.

Khi điều tra session retention:

1. Chụp heap dump khi số session đã tăng hoặc sau một đợt tải.
2. Tìm các object session manager hoặc session store.
3. Xem số lượng session và retained size của từng loại attribute.
4. Mở reference path từ GC root tới object lớn.
5. Xác định dữ liệu nào thuộc request nhưng bị giữ trong session hoặc component dài hạn.
6. Kiểm tra session TTL, logout invalidation và eviction.
7. Đo lại sau thay đổi để xác nhận retained heap giảm.

Heap dump có thể chứa dữ liệu cá nhân, token hoặc payload. Cần bảo vệ file dump, giới hạn quyền truy cập và xóa theo chính sách lưu trữ.

### 10.3. Theo dõi số session và kích thước

Nên có metric:

- Tổng số session active.
- Session được tạo và bị invalidate mỗi phút.
- Số session idle và expired.
- Kích thước session trung bình và percentile cao.
- Số attribute theo session.
- Eviction count và expiration lag.
- Heap retained theo session manager hoặc session store.
- Số request đồng thời trên cùng session nếu có thể đo.

Nếu số session tăng nhưng heap tăng nhanh hơn tỷ lệ dự kiến, kiểm tra attribute graph và object được giữ gián tiếp. Nếu session count ổn định nhưng retained heap tăng, có thể một attribute ngày càng lớn hoặc cache bên trong session tiếp tục tích lũy.

### 10.4. Kết hợp GC log, JFR và tracing

GC log cho biết allocation pressure, heap occupancy và pause. JFR có thể ghi allocation sample, object allocation, thread activity và các event runtime khác. Tracing giúp nối request với session hoặc user context bằng ID không nhạy cảm.

Không ghi session ID nguyên bản hoặc token vào log metric có phạm vi rộng. Nếu cần liên kết, dùng một định danh đã được bảo vệ hoặc hash theo chính sách bảo mật của hệ thống.

## 11. Các lỗi thiết kế thường gặp

1. **Lưu DTO của request vào session.** Payload có thể lớn và giữ cả graph object không cần thiết.
2. **Lưu full entity vào session.** Entity có thể kéo theo quan hệ, collection hoặc proxy lazy-loaded.
3. **Không invalidate session khi logout.** Trạng thái xác thực và object tiếp tục sống tới khi TTL hết.
4. **TTL quá dài.** Session idle vẫn chiếm heap hoặc external store.
5. **Không giới hạn kích thước.** Một session có thể chứa dữ liệu tăng không kiểm soát.
6. **Lưu connection, stream hoặc thread trong session.** Resource có lifetime khác và không thể được cleanup an toàn theo session serialization.
7. **Giữ request context trong ThreadLocal.** Worker thread tái sử dụng và giữ reference qua request.
8. **Đưa request object vào async queue.** Queue backlog kéo dài lifetime của payload và object graph.
9. **Giả định session chỉ được một request truy cập.** Nhiều tab và retry có thể tạo request song song.
10. **Dùng session như database.** Session mất khi expire, restart hoặc failover nếu không có persistence; dữ liệu nghiệp vụ cần nguồn lưu bền vững.
11. **Dùng cache không giới hạn để thay session.** Application cache có thể giữ dữ liệu lâu hơn và ảnh hưởng tất cả người dùng.
12. **Chỉ nhìn heap used.** Cần phân biệt allocation, retained heap, GC và object graph thực tế.

## 12. Quy trình thiết kế và review vòng đời dữ liệu

Khi thêm một field hoặc object vào request context, session hoặc cache, hãy thực hiện:

1. Xác định dữ liệu phục vụ một request hay nhiều request.
2. Xác định nguồn dữ liệu có thẩm quyền: request payload, database, session store hay cache.
3. Ghi rõ owner và thời điểm dữ liệu được tạo.
4. Xác định điều kiện kết thúc: request complete, session idle timeout, logout, absolute expiry hoặc application shutdown.
5. Ước lượng kích thước object và số lượng bản sao đồng thời.
6. Kiểm tra object có reference tới resource, request context hoặc graph lớn không.
7. Kiểm tra dữ liệu có thể serialize/replicate nếu session được phân tán không.
8. Xác định cách xử lý request đồng thời cùng session.
9. Thiết lập TTL, giới hạn kích thước và eviction policy.
10. Định nghĩa metric để phát hiện session tăng, retained heap tăng hoặc expiration chậm.
11. Kiểm thử request thành công, exception, timeout, logout, expiry, restart và concurrent update.
12. Đọc heap dump hoặc profiler sau tải để xác minh lifetime thực tế.

Một bảng review có thể dùng:

| Dữ liệu | Scope đề xuất | Lý do | Khi nào bỏ |
|---|---|---|---|
| SearchCriteria | Request | Chỉ dùng cho một lần tìm kiếm | Request hoàn tất |
| ValidationErrors | Request | Chỉ hiển thị trong response hiện tại | Response được tạo |
| Locale | Session hoặc profile | Cần giữ qua nhiều request | Logout/expiry hoặc người dùng đổi |
| cartId | Session | Chỉ cần định danh giỏ hàng hiện tại | Checkout hoàn tất hoặc session hết hạn |
| Cart items | Cart store/database | Có thể lớn và cần nhất quán | Theo lifecycle của giỏ hàng |
| JDBC connection | Connection pool lease | Tài nguyên có giới hạn, không thuộc user session | Sau transaction/query |
| HTTP client | Application | Dùng chung và tái sử dụng | Application shutdown |
| Request correlation ID | Request/trace context | Dùng để nối log và trace | Request/trace hoàn tất |

## 13. Checklist vận hành

- Request object không bị giữ trong static collection, session hoặc async queue ngoài nhu cầu.
- Session chỉ giữ dữ liệu nhỏ, có lý do nghiệp vụ và có giới hạn kích thước.
- Dữ liệu lớn hoặc bền vững được lưu ở database/object store, session chỉ giữ ID khi phù hợp.
- Session có idle TTL và absolute lifetime theo chính sách.
- Logout hoặc invalidate kết thúc session đúng cách.
- Session store thực hiện expiration/eviction trên đúng node hoặc external store.
- Nhiều request cùng session có cơ chế chống lost update.
- ThreadLocal được remove trong finally.
- Async task nhận command/context nhỏ, không giữ nguyên request object.
- Không đặt JDBC connection, socket, stream, thread hoặc buffer mượn vào session.
- Heap metrics phân biệt allocation rate, live set và retained heap.
- Có metric về session count, size, expiration và eviction.
- Heap dump và JFR được bảo vệ vì có thể chứa dữ liệu nhạy cảm.
- Có kiểm thử session expiry, logout, concurrent requests, failover và restart.

Quản lý vòng đời dữ liệu theo request và theo phiên là cách kiểm soát trực tiếp retained heap. Dữ liệu request nên kết thúc cùng request; dữ liệu session chỉ nên tồn tại khi phiên còn nhu cầu; dữ liệu dùng chung hoặc bền vững cần nằm ở scope và store phù hợp. Khi mỗi object có phạm vi sống, owner, giới hạn kích thước và điều kiện thu hồi rõ ràng, ứng dụng giảm được memory retention và tránh để trạng thái của một người dùng ảnh hưởng ngoài phạm vi cần thiết.

