# Một Servlet nhận nhiều request đồng thời

Trong Apache Tomcat, một Servlet thường được khởi tạo khi web application được triển khai, sau đó được container dùng để xử lý nhiều HTTP request. Khi nhiều client gửi request cùng lúc, Tomcat có thể gọi phương thức service() của cùng một Servlet instance trên nhiều worker thread. Vì vậy, một Servlet không nên được viết với giả định rằng mỗi request có một object Servlet riêng.

Đây là điểm quan trọng của mô hình đồng thời trong Servlet: **request và response thuộc từng lần gọi, còn instance Servlet và các field của nó thường được chia sẻ giữa nhiều request**. Nếu một request ghi vào field trong khi request khác cũng đọc hoặc ghi field đó, ứng dụng có thể gặp race condition, mất cập nhật, dữ liệu người dùng bị lẫn hoặc trạng thái không nhất quán.

Bài học này thuộc chương **Vòng đời Servlet** trong module học kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng web Java. Mục tiêu là hiểu cách Tomcat phân phối request đồng thời, viết Servlet an toàn với nhiều thread, quản lý session và tài nguyên dùng chung, đồng thời chẩn đoán các vấn đề concurrency trong production.

## 1. Một Servlet instance có thể phục vụ nhiều request

Với một servlet mapping thông thường, Tomcat tạo và quản lý Servlet instance trong Wrapper. Sau khi init() hoàn tất, nhiều request có thể đi vào cùng instance đó. Tomcat dùng các worker thread để thực thi các lần gọi service(); với HttpServlet, service() phân phối request tới doGet(), doPost() và các phương thức HTTP tương ứng.

~~~mermaid
flowchart TD
    C1[Client A] --> R1[HTTP request A]
    C2[Client B] --> R2[HTTP request B]
    C3[Client C] --> R3[HTTP request C]
    R1 --> P[Tomcat Connector / Executor]
    R2 --> P
    R3 --> P
    P --> T1[Worker thread 1]
    P --> T2[Worker thread 2]
    P --> T3[Worker thread 3]
    T1 --> S[Shared Servlet instance]
    T2 --> S
    T3 --> S
    S --> A1[Response A]
    S --> A2[Response B]
    S --> A3[Response C]
~~~

Sơ đồ thể hiện mô hình phổ biến: nhiều thread cùng gọi một instance Servlet. Thứ tự request đến, thứ tự thread được chạy và thứ tự response hoàn tất không nhất thiết giống nhau. Một request xử lý database lâu có thể hoàn tất sau request đến muộn hơn.

Không nên hiểu sơ đồ là mọi Servlet trên Tomcat đều luôn chỉ có đúng một instance trong mọi hoàn cảnh. Container quản lý instance theo khai báo và cấu hình; một số cơ chế đặc biệt hoặc ứng dụng phân tán có thể có hành vi khác. Tuy nhiên, khi viết Servlet thông thường, phải giả định các lần gọi service() có thể chạy đồng thời trên cùng instance và thiết kế state sao cho thread-safe.

## 2. Vòng đời Servlet và điểm bắt đầu của concurrency

Vòng đời cơ bản của một Servlet gồm:

1. Tomcat nạp class Servlet và tạo instance.
2. Container tạo ServletConfig rồi gọi init().
3. Sau khi khởi tạo thành công, Servlet sẵn sàng nhận request.
4. Container gọi service() cho mỗi request; nhiều lần gọi có thể chạy đồng thời.
5. Khi ứng dụng bị undeploy hoặc server dừng, container gọi destroy() để Servlet giải phóng tài nguyên.

~~~mermaid
flowchart TD
    A[Load servlet class] --> B[Create instance]
    B --> C[init]
    C --> D[Ready]
    D --> E1[service on thread 1]
    D --> E2[service on thread 2]
    D --> E3[service on thread 3]
    E1 --> D
    E2 --> D
    E3 --> D
    D --> F[destroy]
~~~

init() thường được gọi một lần cho mỗi instance Servlet trước khi instance nhận request. Đây là nơi phù hợp để đọc cấu hình bất biến hoặc chuẩn bị tài nguyên có vòng đời gắn với Servlet. service() là vùng có thể được gọi đồng thời. destroy() là nơi giải phóng tài nguyên mà Servlet sở hữu, chẳng hạn scheduler hoặc client pool do chính Servlet tạo.

Không nên tạo dữ liệu riêng cho request trong init() rồi lưu vào field dùng chung. Ví dụ, không lưu HttpServletRequest, HttpServletResponse, người dùng hiện tại hoặc dữ liệu form vào field của Servlet. Các đối tượng đó chỉ có ý nghĩa trong vòng đời của request tương ứng.

## 3. Biến local và field instance khác nhau như thế nào?

Điểm phân biệt quan trọng nhất khi viết Servlet:

| Loại dữ liệu | Phạm vi | Có được chia sẻ giữa các lần gọi service()? |
|---|---|---|
| Biến local trong doGet()/doPost() | Một lần gọi method | Không; mỗi lần gọi có stack frame riêng |
| Tham số request và response | Một request | Không dùng chung cho request khác |
| Field instance của Servlet | Servlet instance | Có; nhiều worker thread có thể cùng truy cập |
| Field static | Class/classloader | Có thể được chia sẻ giữa các instance trong cùng classloader |
| Object lưu trong ServletContext | Web application | Có thể được nhiều Servlet và request truy cập đồng thời |
| Object lưu trong HttpSession | Một session người dùng | Có thể bị nhiều request/tab của cùng session truy cập đồng thời |

### 3.1. Biến local thường an toàn hơn

~~~java
import java.io.IOException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/greeting")
public class GreetingServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String name = request.getParameter("name");
        if (name == null || name.isBlank()) {
            name = "bạn";
        }

        String message = "Xin chào, " + name;
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write(message);
    }
}
~~~

name và message là biến local của lần gọi doGet() hiện tại. Request A và request B có biến local riêng, nên giá trị của chúng không ghi đè lẫn nhau. request và response cũng là đối tượng gắn với từng lần gọi; không lưu chúng vào field để dùng sau.

Biến local vẫn có thể trỏ tới object dùng chung. Ví dụ, nếu local variable nhận một List được lấy từ cache toàn cục, object List đó vẫn cần được bảo vệ theo quy tắc concurrency. Phạm vi biến local không tự làm object mà nó tham chiếu trở thành thread-safe.

### 3.2. Field instance có nguy cơ race condition

Đoạn Servlet sau không an toàn:

~~~java
import java.io.IOException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/counter")
public class UnsafeCounterServlet extends HttpServlet {
    private int count;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        count++;
        response.setContentType("text/plain");
        response.getWriter().write("count=" + count);
    }
}
~~~

count++ không phải một thao tác nguyên tử. Nó tương đương về ý tưởng với đọc giá trị, cộng một rồi ghi lại. Hai thread có thể cùng đọc count = 10, cùng tính 11, rồi cùng ghi lại 11. Kết quả cuối chỉ tăng một dù đã xử lý hai request.

Đây là **lost update**. Ngoài ra, nếu một thread ghi field và thread khác đọc mà không có cơ chế đồng bộ phù hợp, Java Memory Model không bảo đảm thread đọc sẽ quan sát được giá trị mới theo cách ứng dụng mong đợi.

### 3.3. Field chứa dữ liệu request gây rò rỉ chéo

~~~java
@WebServlet("/profile")
public class UnsafeProfileServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        currentUser = request.getParameter("user");
        response.getWriter().write("Profile: " + currentUser);
    }
}
~~~

Giả sử request A đặt currentUser = "alice" rồi bị tạm dừng. Request B đặt field thành "bob". Khi request A tiếp tục, nó có thể trả dữ liệu của Bob. Đây là lỗi nghiêm trọng vì có thể làm lẫn dữ liệu giữa người dùng.

Giữ dữ liệu request trong biến local. Không lưu user hiện tại, token, request ID, locale, tenant hoặc dữ liệu authorization vào field Servlet dùng chung.

## 4. Viết state dùng chung theo cách thread-safe

Nếu Servlet thực sự cần state dùng chung, phải chọn cơ chế đồng bộ phù hợp với thao tác và mức tải. Các lựa chọn thường gặp là immutable object, atomic variable, concurrent collection, lock hoặc chuyển state sang một service có cơ chế quản lý rõ ràng.

### 4.1. Ưu tiên dữ liệu bất biến

~~~java
import java.time.format.DateTimeFormatter;

public class ReportServlet extends HttpServlet {
    private final DateTimeFormatter formatter =
            DateTimeFormatter.ISO_OFFSET_DATE_TIME;
}
~~~

DateTimeFormatter là immutable và thread-safe. Ngược lại, SimpleDateFormat là mutable và không thread-safe; không nên chia sẻ một instance SimpleDateFormat qua nhiều request nếu không có bảo vệ phù hợp.

final chỉ bảo đảm tham chiếu không bị gán lại sau khi khởi tạo. Nó không tự làm object mutable mà field trỏ tới trở thành thread-safe.

### 4.2. Dùng AtomicLong cho bộ đếm đơn giản

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicLong;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/counter")
public class SafeCounterServlet extends HttpServlet {
    private final AtomicLong count = new AtomicLong();

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        long current = count.incrementAndGet();
        response.setContentType("text/plain");
        response.getWriter().write("count=" + current);
    }
}
~~~

incrementAndGet() là thao tác nguyên tử. Các thread không làm mất lần tăng của nhau. Tuy nhiên, bộ đếm này chỉ có ý nghĩa trong một JVM và sẽ về giá trị ban đầu khi Tomcat restart hoặc khi chạy nhiều instance sau load balancer. Nếu cần số liệu toàn hệ thống, dùng metrics backend hoặc kho dữ liệu tập trung.

### 4.3. Dùng ConcurrentHashMap cho map chia sẻ

~~~java
private final ConcurrentMap<String, AtomicLong> counts =
        new ConcurrentHashMap<>();

private long increment(String key) {
    AtomicLong counter = counts.computeIfAbsent(
            key, ignored -> new AtomicLong());
    return counter.incrementAndGet();
}
~~~

ConcurrentHashMap hỗ trợ truy cập đồng thời và AtomicLong bảo đảm cập nhật bộ đếm nguyên tử. Dù vậy, cần giới hạn số key nếu key đến từ dữ liệu người dùng; map tăng vô hạn có thể gây memory leak hoặc làm heap tăng liên tục.

Concurrent collection chỉ bảo vệ các thao tác mà nó cung cấp. Nếu một nghiệp vụ cần kiểm tra nhiều điều kiện rồi cập nhật nhiều object như một transaction, cần thiết kế atomic operation, lock hoặc transaction ở tầng phù hợp.

### 4.4. Dùng synchronized khi cần thao tác ghép

~~~java
public class Inventory {
    private int available;

    public synchronized boolean reserve(int quantity) {
        if (quantity <= 0 || quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }
}
~~~

synchronized bảo đảm chỉ một thread tại một thời điểm thực thi vùng đồng bộ trên cùng monitor. Kiểm tra số lượng và trừ tồn kho nằm trong cùng critical section nên không có hai thread cùng đặt chỗ vượt quá số lượng hiện có.

Trong ứng dụng thực tế, tồn kho thường nằm trong database và phải được cập nhật bằng transaction hoặc câu lệnh có điều kiện để bảo vệ giữa nhiều JVM. synchronized chỉ đồng bộ trong một process; nó không bảo vệ dữ liệu khi có nhiều Tomcat instance.

Không bọc toàn bộ doGet() hoặc doPost() bằng synchronized nếu không cần. Cách đó có thể biến một Servlet thành điểm tuần tự hóa, khiến mọi request phải chờ nhau và làm throughput giảm mạnh.

## 5. Tránh lock quá rộng và deadlock

Lock giúp bảo vệ invariant nhưng cũng tạo ra điểm nghẽn. Khi một thread giữ lock trong lúc gọi database hoặc HTTP service, mọi thread cần cùng lock phải chờ trong toàn bộ thời gian I/O.

Nguyên tắc:

- Giữ critical section ngắn, chỉ bao quanh thao tác state cần bảo vệ.
- Không thực hiện network I/O, database query hoặc sleep khi đang giữ lock.
- Tránh gọi callback hoặc code bên ngoài khi giữ lock nếu không kiểm soát được hành vi.
- Nếu cần nhiều lock, xác định thứ tự lấy lock nhất quán để giảm nguy cơ deadlock.
- Dùng timeout hoặc cơ chế thử lấy lock khi nghiệp vụ cho phép.
- Không đồng bộ toàn bộ Servlet chỉ để sửa một field đơn giản; dùng atomic hoặc object thread-safe phù hợp hơn.

Ví dụ nguy cơ deadlock:

~~~java
// Thread 1
synchronized (accountA) {
    synchronized (accountB) {
        transfer();
    }
}

// Thread 2 có thể lấy lock theo thứ tự ngược
synchronized (accountB) {
    synchronized (accountA) {
        transfer();
    }
}
~~~

Nếu thread 1 giữ accountA và chờ accountB, trong khi thread 2 giữ accountB và chờ accountA, cả hai có thể chờ vô hạn. Nếu cần khóa nhiều object, hãy lấy theo một thứ tự toàn cục nhất quán hoặc dùng transaction ở tầng lưu trữ.

## 6. HttpSession cũng có thể được truy cập đồng thời

Một người dùng có thể mở nhiều tab, gửi nhiều AJAX request hoặc tải song song nhiều tài nguyên. Các request này thường mang cùng session cookie và cùng truy cập một HttpSession.

Ví dụ, hai request cùng cập nhật giỏ hàng:

~~~java
Cart cart = (Cart) request.getSession().getAttribute("cart");
cart.add(item);
~~~

Container quản lý cấu trúc và vòng đời session, nhưng object Cart do ứng dụng lưu vào session không tự trở thành thread-safe. Nếu Cart là ArrayList hoặc object mutable khác, hai request có thể sửa đồng thời và gây race condition.

### 6.1. Cách bảo vệ object trong session

Với state nhỏ và thao tác ghép cần nguyên tử, có thể đồng bộ trên object sở hữu state:

~~~java
Cart cart = (Cart) request.getSession().getAttribute("cart");

synchronized (cart) {
    cart.add(item);
    int itemCount = cart.size();
    response.getWriter().write("items=" + itemCount);
}
~~~

Ví dụ chỉ minh họa đồng bộ. Trong ứng dụng thật, không giữ lock session/cart khi thực hiện database query hoặc gọi dịch vụ ngoài. Nếu nhiều thao tác trên giỏ hàng phải nhất quán, nên đưa nghiệp vụ vào CartService và dùng cơ chế concurrency rõ ràng.

Không phải mọi thao tác session đều cần synchronized. Nếu mỗi request chỉ đọc một giá trị immutable và không có cập nhật đồng thời, có thể không cần lock. Hãy bảo vệ đúng invariant, tránh đồng bộ toàn bộ session một cách máy móc.

### 6.2. Không dùng session như kho dữ liệu lớn

Session thường được lưu trong heap của Tomcat hoặc được replicate/persist theo cấu hình. Lưu object lớn, object không serializable trong môi trường cần replication, hoặc cache không giới hạn vào session có thể làm tăng heap, thời gian replication và chi phí failover.

Chỉ lưu dữ liệu cần thiết để duy trì trạng thái người dùng. Dữ liệu nghiệp vụ quan trọng nên nằm ở database hoặc store phù hợp; session giữ định danh hoặc tham chiếu cần thiết.

## 7. ServletContext và object dùng chung toàn ứng dụng

ServletContext là phạm vi chung của web application. Nhiều Servlet có thể đọc/ghi attributes trên cùng context. Việc container cung cấp API getAttribute/setAttribute không có nghĩa object được lưu vào attribute tự động thread-safe.

Ví dụ không an toàn:

~~~java
List<String> recentUsers =
        (List<String>) getServletContext().getAttribute("recentUsers");
recentUsers.add(userName);
~~~

Nếu nhiều request cùng thêm phần tử vào ArrayList, cấu trúc có thể bị hỏng hoặc mất cập nhật. Có thể dùng ConcurrentLinkedQueue, CopyOnWriteArrayList hoặc một service quản lý state tùy workload. Với danh sách chỉ đọc sau khi khởi tạo, tạo immutable snapshot rồi công bố an toàn.

Không dùng ServletContext attribute làm database tạm hoặc cache không giới hạn. Khi Tomcat chạy nhiều instance, mỗi instance có ServletContext riêng; dữ liệu không tự đồng bộ giữa các node.

## 8. Filter, Listener và framework cũng chịu concurrency

Concurrency không chỉ áp dụng cho Servlet:

- Một Filter instance thường được dùng để xử lý nhiều request đồng thời. Field mutable của Filter cũng cần thread-safe.
- Listener có thể được gọi từ các thread khác nhau tùy loại sự kiện. Ví dụ request/session listener có thể chạy khi nhiều request/session hoạt động đồng thời.
- Framework như Spring thường quản lý singleton bean. Singleton bean được chia sẻ giữa nhiều request; bean có field mutable chứa dữ liệu request có thể gây lỗi tương tự Servlet.
- Một service được inject vào nhiều Servlet hoặc Controller cũng phải tuân thủ quy tắc thread safety.

Ví dụ một Filter không an toàn:

~~~java
public class UnsafeAuditFilter implements Filter {
    private String currentRequestId;

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain) throws IOException, ServletException {
        currentRequestId = UUID.randomUUID().toString();
        chain.doFilter(request, response);
        log(currentRequestId);
    }
}
~~~

Hai request có thể ghi đè currentRequestId của nhau. Hãy giữ request ID trong biến local và truyền qua logging MDC với cleanup đúng cách, hoặc đặt trong request attribute.

## 9. ThreadLocal và MDC: phải dọn dẹp sau mỗi request

ThreadLocal đôi khi được dùng để gắn thông tin request vào worker thread, ví dụ correlation ID hoặc tenant context. Tuy nhiên, Tomcat tái sử dụng worker thread cho request khác. Nếu không xóa giá trị sau request, dữ liệu của request trước có thể rò sang request sau.

Ví dụ pattern an toàn:

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain) throws IOException, ServletException {
    String requestId = UUID.randomUUID().toString();
    REQUEST_ID.set(requestId);
    try {
        chain.doFilter(request, response);
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

Đoạn code là phần thân minh họa; cần đặt trong một Filter triển khai đầy đủ và import các kiểu tương ứng. Luôn dùng finally để cleanup ngay cả khi downstream ném exception.

Nếu dùng SLF4J MDC, gọi MDC.clear() hoặc xóa đúng key trong finally theo cách ứng dụng quản lý context. Không chỉ gọi remove khi response thành công.

ThreadLocal không phải nơi lưu dữ liệu cần tồn tại qua nhiều request hoặc qua async boundary. Với AsyncContext, callback có thể chạy trên thread khác; không giả định ThreadLocal từ thread ban đầu tự xuất hiện ở callback. Hãy truyền context tường minh hoặc dùng cơ chế context propagation của framework.

## 10. Async Servlet và concurrency

Với AsyncContext, request có thể tiếp tục xử lý sau khi phương thức Servlet ban đầu trả về. Tác vụ async có thể chạy trên thread do container quản lý hoặc executor của ứng dụng. Điều đó làm trạng thái request có thể được truy cập từ nhiều thread ở các thời điểm khác nhau.

Các nguyên tắc cần nhớ:

- Chỉ giữ và sử dụng request/response trong phạm vi async còn hiệu lực.
- Không gọi complete() rồi tiếp tục ghi response.
- Đồng bộ trạng thái nếu callback, timeout và tác vụ nền có thể cùng kết thúc request.
- Không giả định callback chạy trên cùng worker thread ban đầu.
- Dọn ThreadLocal/MDC trên từng thread nơi ứng dụng thiết lập chúng.
- Dừng producer và giải phóng tài nguyên khi client disconnect, timeout hoặc Context undeploy.

Ví dụ, nếu timeout callback và tác vụ nền cùng gọi complete(), ứng dụng cần một trạng thái kết thúc nguyên tử để chỉ một nhánh thắng:

~~~java
private final AtomicBoolean completed = new AtomicBoolean();

private void completeOnce(AsyncContext async) {
    if (completed.compareAndSet(false, true)) {
        async.complete();
    }
}
~~~

Trong thực tế, trạng thái này phải thuộc về từng async request, không phải field dùng chung của Servlet. Hãy tạo một request state object riêng và gắn nó vào AsyncContext hoặc request attribute; nếu đặt completed thành field instance, các request khác nhau sẽ dùng chung một cờ và gây lỗi.

## 11. Tài nguyên dùng chung: JDBC, HTTP client và cache

### 11.1. JDBC DataSource và Connection

Một DataSource/pool do Tomcat hoặc framework quản lý được thiết kế để nhiều request mượn connection theo giới hạn pool. Mỗi request nên mượn connection trong phạm vi nghiệp vụ rồi trả lại bằng try-with-resources:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "SELECT id, name FROM orders WHERE id = ?")) {
    statement.setLong(1, orderId);
    try (ResultSet resultSet = statement.executeQuery()) {
        // Đọc kết quả trong phạm vi request.
    }
}
~~~

Không lưu một Connection, Statement hoặc ResultSet vào field Servlet để dùng chung cho nhiều request. Những đối tượng này có trạng thái mutable và vòng đời gắn với thao tác database. Trả connection về pool càng sớm càng tốt sau khi hoàn tất transaction.

### 11.2. HTTP client và connection pool

HTTP client có thể được chia sẻ giữa các request nếu implementation hỗ trợ thread-safe và được cấu hình pool hợp lý. Không tạo một client/pool mới cho mỗi request nếu chi phí khởi tạo lớn. Đồng thời, không chia sẻ một request builder mutable giữa nhiều thread.

Giới hạn connection pool, timeout và số request đồng thời tới downstream. Nếu Tomcat có 200 worker thread nhưng downstream chỉ cho phép 20 connection, các request còn lại có thể chờ ở pool; cần quan sát queue và timeout thay vì chỉ tăng maxThreads.

### 11.3. Cache

Cache dùng chung cần xác định:

- Cơ chế đọc/ghi đồng thời.
- Chính sách hết hạn và eviction.
- Giới hạn dung lượng.
- Cách invalidation khi dữ liệu thay đổi.
- Cache có cục bộ theo JVM hay chia sẻ giữa nhiều node.

Một HashMap mutable được ghi từ nhiều request không phải cache thread-safe. Dùng thư viện cache phù hợp hoặc concurrent collection, nhưng vẫn phải thiết kế nhất quán dữ liệu và giới hạn memory.

## 12. Tomcat thread pool và mức độ đồng thời

Tomcat Connector dùng Executor để thực thi các tác vụ request. Với cấu hình pool riêng, các thuộc tính như maxThreads, minSpareThreads và maxConnections ảnh hưởng khả năng xử lý đồng thời. Nếu Connector dùng shared Executor, giới hạn thread nằm ở Executor dùng chung.

Các khái niệm không giống nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| TCP connections | Số kết nối mạng đang mở hoặc được quản lý |
| Concurrent requests | Số request đang được xử lý tại cùng thời điểm |
| Worker threads | Số thread có thể thực thi tác vụ |
| maxThreads | Giới hạn thread của pool liên quan tới Connector/Executor |
| maxConnections | Giới hạn connection đồng thời theo Endpoint |
| acceptCount | Hàng đợi kết nối chờ accept khi server đạt giới hạn hoặc chưa nhận kịp |

Một connection keep-alive đang idle có thể không chiếm worker thread liên tục. Nhưng khi Servlet xử lý request đồng bộ, worker thread thường bị giữ cho tới khi method hoàn tất. Nếu code thực hiện JDBC hoặc HTTP blocking, thread vẫn bị giữ trong thời gian chờ.

Tăng maxThreads không phải giải pháp mặc định cho mọi tình trạng nghẽn. Nếu database hoặc dịch vụ ngoài đã quá tải, tăng concurrency có thể làm số request chờ downstream tăng và kéo dài latency.

## 13. Lỗi concurrency thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Bộ đếm thiếu giá trị | count++ trên field dùng chung không atomic | Dùng AtomicLong hoặc đồng bộ thao tác |
| Người dùng thấy dữ liệu của người khác | Lưu user/request data vào field Servlet hoặc Filter | Chuyển dữ liệu sang biến local/request attribute |
| Giỏ hàng mất item | Nhiều request cập nhật object session mutable đồng thời | Bảo vệ invariant trong service hoặc dùng cấu trúc thread-safe |
| Request treo dù CPU thấp | Worker chờ lock, JDBC pool hoặc HTTP client pool | Thread dump, lock analysis và pool metrics |
| Throughput giảm mạnh khi tăng tải | Critical section quá rộng hoặc synchronized toàn Servlet | Thu hẹp lock, dùng atomic/concurrent data structure |
| Deadlock | Nhiều lock được lấy theo thứ tự khác nhau | Chuẩn hóa thứ tự lock, giảm số lock |
| Dữ liệu request ID bị lẫn | ThreadLocal/MDC không cleanup hoặc field dùng chung | Dùng request-scoped context và finally cleanup |
| Heap tăng sau redeploy | Thread nền, ThreadLocal hoặc static reference giữ WebappClassLoader | Dọn thread/executor/listener và tham chiếu khi undeploy |
| Chỉ lỗi khi chạy nhiều Tomcat node | Dùng synchronized/Atomic để bảo vệ dữ liệu cần chia sẻ toàn cụm | Dùng database transaction, distributed lock hoặc shared store phù hợp |

## 14. Kiểm thử Servlet với nhiều request đồng thời

Một Servlet có thể chạy đúng khi thử tuần tự nhưng sai khi nhiều request đụng vào cùng state. Cần kiểm thử cả correctness lẫn khả năng chịu tải.

### 14.1. Kiểm thử đồng thời bằng ApacheBench

Trong môi trường test, có thể gửi 10.000 request với concurrency 100:

~~~bash
ab -n 10000 -c 100 http://127.0.0.1:8080/counter
~~~

Lệnh trên tạo tải đồng thời nhưng không tự xác nhận bộ đếm có đúng hay không. Nếu endpoint có side effect, cần ghi nhận kết quả cuối và so sánh với số thao tác thành công. Không chạy benchmark tải lớn trên production khi chưa có kế hoạch và giới hạn phù hợp.

### 14.2. Kiểm thử race condition

Với bộ đếm, gửi N request đồng thời và xác nhận giá trị cuối tăng đúng N nếu không có request lỗi. Với thao tác đặt chỗ, tạo số lượng request lớn hơn tồn kho và xác minh tổng reservation không vượt số lượng cho phép.

Với session, mở nhiều request đồng thời cùng cookie session để kiểm tra cập nhật giỏ hàng hoặc state. Với dữ liệu người dùng, gửi request từ nhiều tài khoản cùng lúc và xác minh không có response nào chứa dữ liệu của tài khoản khác.

### 14.3. Dùng thread dump khi lỗi chỉ xuất hiện dưới tải

Khi latency tăng hoặc request treo:

1. Lấy nhiều thread dump cách nhau vài giây.
2. Tìm worker thread ở trạng thái BLOCKED, WAITING hoặc RUNNABLE kéo dài.
3. Xác định chúng đang chờ monitor, JDBC connection, HTTP pool hay I/O.
4. Đối chiếu busy threads, queue size, connection pool và latency downstream.
5. Kiểm tra lock owner và deadlock report của JVM.

Một thread dump đơn lẻ chỉ là ảnh chụp tại một thời điểm. Nhiều bản dump giúp phân biệt chờ bình thường với trạng thái bị kẹt.

## 15. Checklist viết Servlet an toàn với nhiều request

- Không lưu HttpServletRequest, HttpServletResponse, user hiện tại hoặc dữ liệu request vào field instance/static.
- Dùng biến local cho dữ liệu thuộc một lần gọi method.
- Ưu tiên field final và object immutable cho cấu hình dùng chung.
- Dùng AtomicLong, concurrent collection hoặc lock đúng phạm vi khi cần mutable shared state.
- Không dựa vào volatile để thay thế thao tác compound atomic như check-then-act hoặc increment.
- Không đồng bộ toàn bộ service() nếu không có lý do rõ ràng.
- Bảo vệ object mutable trong HttpSession và ServletContext theo invariant thực tế.
- Không chia sẻ JDBC Connection/Statement/ResultSet giữa các request.
- Giới hạn pool và timeout cho database/HTTP client.
- Dọn ThreadLocal và MDC trong finally.
- Với AsyncContext, quản lý state theo từng request và xử lý complete/timeout/error idempotent.
- Dừng executor, scheduler và thread nền khi Servlet hoặc Context bị destroy.
- Kiểm thử nhiều request đồng thời và kiểm tra dữ liệu chéo giữa người dùng.

## 16. Ghi nhớ

Tomcat có thể dùng nhiều worker thread để gọi service() đồng thời trên cùng Servlet instance. Vì vậy, Servlet phải được thiết kế theo mô hình **một instance, nhiều lần gọi đồng thời**: biến local và request/response thuộc từng lần gọi; field instance, static field, ServletContext attribute và object trong HttpSession có thể được chia sẻ.

Không để state của request trong field dùng chung. Với state cần chia sẻ, chọn immutable object, atomic, concurrent collection, lock hoặc transaction ở tầng lưu trữ tùy invariant. Đồng thời, kiểm soát pool database/HTTP, cleanup ThreadLocal và tài nguyên nền, và kiểm thử nhiều request cùng lúc. Khi sự cố chỉ xuất hiện dưới tải, thread dump cùng metrics của Connector và downstream là bằng chứng quan trọng để tìm đúng điểm nghẽn.
