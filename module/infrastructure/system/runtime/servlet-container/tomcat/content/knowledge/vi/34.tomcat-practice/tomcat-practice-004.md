# Thử nghiệm request đồng thời và trạng thái dùng chung

Một Servlet trên Apache Tomcat có thể được nhiều request gọi gần như cùng lúc. Nếu các request cùng sửa một biến int, cập nhật một HashMap hoặc đọc rồi ghi một đối tượng dùng chung, kết quả có thể sai dù từng request chạy đúng khi thử tuần tự. Một bài kiểm tra chỉ gửi một request rồi nhận HTTP 200 không chứng minh ứng dụng an toàn khi có tải đồng thời.

Bài thuộc chương **Thực hành Tomcat** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Module học kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng Java web, bao gồm Connector, vòng đời Servlet, classloader, WAR, session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài này xây một phòng thực nghiệm để tạo **nhiều request đồng thời**, quan sát cách Tomcat phân phối công việc, phát hiện race condition, sửa trạng thái dùng chung, rồi đo lại throughput/latency và giới hạn thread pool.

Các ví dụ dùng Jakarta Servlet (phù hợp Tomcat 10.1 và hệ sinh thái tương ứng). Với Tomcat 9, đổi import jakarta.servlet.* sang javax.servlet.* và chọn dependency/API tương thích. Các con số tải, thời gian và cấu hình trong bài là giá trị thử nghiệm; phải đo trên máy, JDK, Tomcat, workload và giới hạn tài nguyên thực tế trước khi dùng cho production.

## 1. Mục tiêu của phòng thực nghiệm

Sau bài này, người học có thể:

1. Giải thích một Servlet/Filter được nhiều thread gọi đồng thời như thế nào.
2. Tái hiện lỗi lost update khi nhiều request tăng cùng một counter.
3. Phân biệt atomicity, visibility và thread safety.
4. Chọn AtomicLong, LongAdder, ConcurrentHashMap, lock hoặc thiết kế immutable phù hợp.
5. Nhận diện trạng thái theo request, theo session, theo JVM và trạng thái dùng chung giữa nhiều node.
6. Đo tác động của concurrency lên Tomcat worker threads, queue, CPU, connection và latency.
7. So sánh xử lý đồng bộ với Servlet asynchronous processing.
8. Thiết kế phép thử có thể lặp lại, có warm-up, giới hạn tải và tiêu chí dừng.

**Kết quả mong đợi:** cùng một workload được chạy trước và sau khi sửa lỗi; số phép tăng được xác nhận chính xác, không có dữ liệu bị mất, còn throughput và p95/p99 được đo trong cùng điều kiện.

## 2. Mô hình request đồng thời trong Tomcat

Tomcat không mặc định tạo một instance Servlet riêng cho từng request. Container thường khởi tạo một instance cho mỗi khai báo Servlet rồi có thể gọi service()/doGet()/doPost() trên instance đó từ **nhiều request threads**. Vì vậy field mutable của Servlet có thể được nhiều thread đọc/ghi cùng lúc.

~~~mermaid
flowchart TD
    C1["Client A"] --> K["Tomcat Connector"]
    C2["Client B"] --> K
    C3["Client C"] --> K
    K --> P["Protocol handler / socket processing"]
    P --> E["Worker Executor"]
    E --> T1["Request thread 1"]
    E --> T2["Request thread 2"]
    E --> T3["Request thread 3"]
    T1 --> S["Servlet instance dùng chung"]
    T2 --> S
    T3 --> S
    S --> D["Database / cache / external service"]
~~~

Với HTTP/1.1 keep-alive, socket có thể được giữ để tái sử dụng giữa nhiều request; điều đó không có nghĩa một worker thread phải bị giữ suốt thời gian idle của kết nối trong NIO connector. HTTP/2 có thể multiplex nhiều streams trên một connection. Cách xử lý socket và dispatch phụ thuộc Connector/protocol, nhưng **các request đang được xử lý vẫn có thể chạy đồng thời**.

### Các thành phần có thể được dùng chung

| Thành phần | Phạm vi chia sẻ thường gặp | Rủi ro |
|---|---|---|
| Servlet instance | Các request cùng Servlet declaration | Field mutable bị truy cập đồng thời |
| Filter instance | Các request đi qua Filter mapping | Field/cached state không thread-safe |
| Listener/singleton bean | Trong web application/JVM | Nhiều request cùng gọi method |
| ServletContext attributes | Toàn web application trong một JVM | Cập nhật và đọc đồng thời |
| HttpSession attributes | Các request dùng cùng session | Một session vẫn có thể có nhiều request đồng thời |
| Static fields | Các class trong cùng classloader/JVM | Chia sẻ rộng, khó reset và cô lập test |
| Database/Redis | Nhiều threads/processes/nodes | Cần transaction/atomic operation và consistency |

Không phải mọi object đều được dùng chung. Local variables trên stack của mỗi invocation thường thuộc riêng request thread, nhưng object được tham chiếu từ local variable vẫn có thể là object chia sẻ. **Phạm vi biến không quyết định phạm vi sở hữu object**.

## 3. Servlet không được giả định là single-threaded

Ví dụ sau có một field counter trong Servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/unsafe-counter")
public class CounterServlet extends HttpServlet {
    private volatile int count = 0;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        if ("read".equals(request.getParameter("op"))) {
            response.setContentType("text/plain; charset=UTF-8");
            response.getWriter().println(count);
            return;
        }
        count++;
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(count);
    }
}
~~~

Đây là ví dụ **cố ý có lỗi** để dùng trong phòng lab. Nhiều request có thể đồng thời thực hiện count++; phép toán này không phải một thao tác nguyên tử. Một request có thể đọc 10, request khác cũng đọc 10, rồi cả hai cùng ghi 11. Kết quả đúng lẽ ra là 12 nhưng counter chỉ tăng một lần.

### Không dùng SingleThreadModel để giải quyết

SingleThreadModel là cơ chế lịch sử để giới hạn việc gọi đồng thời trên instance Servlet, đã deprecated từ Servlet 2.4 và không nên dùng trong ứng dụng hiện đại. Nó không phải chiến lược thread safety cho state dùng chung, session hoặc nhiều instances/nodes. Dùng biến local, immutable state, concurrency primitives hoặc external storage theo đúng phạm vi dữ liệu.

### Filter cũng cần thread-safe

Một Filter thường được khởi tạo một lần và xử lý nhiều request. Không giữ request-specific data trong field của Filter:

~~~java
// Sai: request hiện tại của người dùng có thể bị ghi đè bởi request khác.
private HttpServletRequest currentRequest;
private String currentUser;
~~~

Hãy giữ các biến này trong local scope của doFilter, hoặc truyền dữ liệu qua request attributes/context phù hợp. Không lưu HttpServletRequest, HttpServletResponse hay object mutable của một request vào singleton/static field để dùng ở request khác.

## 4. Phân biệt atomicity, visibility và ordering

Một lỗi concurrency có thể thuộc một hoặc nhiều nhóm:

- **Atomicity:** thao tác phải xảy ra như một đơn vị không thể bị xen giữa. count++ gồm đọc, cộng và ghi; không atomic.
- **Visibility:** một thread ghi giá trị nhưng thread khác không nhất thiết nhìn thấy giá trị mới nếu thiếu quan hệ happens-before phù hợp.
- **Ordering:** compiler/JIT/CPU có thể sắp xếp một số thao tác khi không có ràng buộc đồng bộ, làm thread khác quan sát thứ tự khác dự định.

Trong Java Memory Model, synchronized, volatile, các lớp java.util.concurrent và những cơ chế đồng bộ khác tạo ra các quan hệ an toàn được định nghĩa. Một biến volatile int làm các lần đọc/ghi đơn lẻ có visibility và ordering phù hợp, **nhưng không biến count++ thành atomic**.

~~~java
private volatile int count;

void increment() {
    count++; // Vẫn là read-modify-write, có thể lost update.
}
~~~

volatile phù hợp cho trạng thái đơn giản khi một lần ghi/đọc độc lập là đủ, ví dụ cờ stop. Với counter nhiều writers, dùng AtomicInteger/AtomicLong, LongAdder hoặc lock tùy yêu cầu.

## 5. Tạo WAR thử nghiệm và dependency

Tạo một ứng dụng web tối giản có Servlet API được container cung cấp. Ví dụ Maven dependency cho Tomcat 10.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Đặt Servlet classes trong source tree Maven webapp chuẩn, build WAR bằng plugin tương thích, rồi deploy lên một Tomcat 10.1 riêng của phòng lab. Không đóng gói jakarta.servlet-api vào WEB-INF/lib; Tomcat cung cấp Servlet API lúc chạy.

Một cấu trúc ví dụ:

~~~text
tomcat-concurrency-lab/
  pom.xml
  src/main/java/lab/
    UnsafeCounterServlet.java
    SafeCounterServlet.java
    ResetCounterServlet.java
  src/main/webapp/WEB-INF/
    web.xml             # chỉ cần nếu cấu hình deployment bằng descriptor
~~~

Nếu dùng annotation @WebServlet, có thể không cần khai báo Servlet trong web.xml. Dùng context path riêng như /concurrency-lab để không nhầm endpoint lab với ứng dụng khác.

## 6. Thí nghiệm 1 — tái hiện lost update

Deploy Servlet lỗi ở mục 3 tại endpoint /unsafe-counter. Để mỗi request tăng counter đúng một lần, chạy workload đồng thời. Có thể đọc snapshot sau khi workload kết thúc bằng /unsafe-counter?op=read; reset counter bằng redeploy/restart lab hoặc tạo endpoint reset chỉ được truy cập ở môi trường cô lập.

Một cách thử với xargs và curl:

~~~bash
seq 1 2000 | xargs -P50 -I{} \
  curl -sS http://127.0.0.1:8080/concurrency-lab/unsafe-counter \
  -o /dev/null
~~~

Lệnh gửi 2.000 requests với tối đa 50 curl processes đồng thời. -P50 là mức concurrency phía client, không bảo đảm Tomcat có đúng 50 worker threads. Nếu shell hoặc curl version xử lý -n1 kết hợp -I khác nhau, bỏ -n1 hoặc dùng script client phù hợp. Đo trên localhost/staging, không gửi vào production.

Sau khi chạy xong, gửi một request đọc counter cuối hoặc dùng response của endpoint có snapshot. Kết quả có thể nhỏ hơn 2.000 do lost updates. Tuy nhiên, **không thể khẳng định chắc chắn sẽ tái hiện trên mọi máy**: race phụ thuộc timing, CPU, JIT, số worker và thời lượng đoạn critical section.

### Làm race dễ quan sát hơn trong lab

Có thể tạm thêm một khoảng delay giữa read và write để mở rộng cửa sổ race:

~~~java
int current = count;
try {
    Thread.sleep(2); // Chỉ dùng để minh họa race trong lab.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IOException(ex);
}
count = current + 1;
~~~

Không giữ sleep trong code production. Nó cố ý làm giảm throughput, giữ worker thread lâu hơn và chỉ phục vụ việc quan sát lost update.

### Ghi nhận kết quả

Lập bảng theo từng lần chạy:

| Lần chạy | Requests gửi | Concurrency client | Counter cuối | Sai lệch |
|---|---:|---:|---:|---:|
| 1 | 2.000 | 50 | Ghi kết quả thực | 2.000 trừ counter |
| 2 | 2.000 | 100 | Ghi kết quả thực | 2.000 trừ counter |
| 3 | 10.000 | 50 | Ghi kết quả thực | 10.000 trừ counter |

Không điền số giả định vào cột kết quả. Ghi lại số requests thành công HTTP, status codes, thời gian và counter. Nếu có request bị lỗi hoặc timeout, phải phân biệt lỗi tải với lost update.

## 7. Thí nghiệm 2 — sửa counter bằng AtomicLong

Nếu mỗi request chỉ cần tăng một số đếm độc lập, dùng AtomicLong:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicLong;

@WebServlet("/safe-counter")
public class SafeCounterServlet extends HttpServlet {
    private final AtomicLong count = new AtomicLong();

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        long current = "read".equals(request.getParameter("op"))
            ? count.get()
            : count.incrementAndGet();
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(current);
    }
}
~~~

incrementAndGet() là thao tác atomic. Với một JVM và một Servlet instance đang hoạt động, sau N lần gọi thành công vào endpoint, giá trị counter tăng N lần, miễn là không có reset/redeploy xen giữa. **Giá trị trả về của mỗi request có thể đến client không theo thứ tự**, vì response có thể hoàn tất khác thứ tự với lúc counter được tăng.

### Chạy lại đúng workload

Giữ nguyên client concurrency, số request, endpoint và thời gian warm-up. Thay /unsafe-counter bằng /safe-counter; sau khi mọi request hoàn tất, đọc snapshot bằng /safe-counter?op=read và so với số request thành công. Nếu endpoint chỉ tăng khi method GET, hãy lưu ý GET có semantics an toàn/idempotent theo HTTP; **một counter side effect qua GET chỉ dùng trong lab**, không nên thiết kế API nghiệp vụ production theo cách đó. Production nên dùng POST hoặc một operation phù hợp.

### Khi nào chọn AtomicLong?

- Cần số thứ tự duy nhất trong một JVM.
- Cần increment/decrement/CAS hoặc đọc/ghi atomic.
- Có mức contention vừa phải và muốn thao tác đơn giản.
- Giá trị counter là trạng thái cần snapshot nhất quán theo từng phép toán.

AtomicLong không tạo ra một counter toàn cluster. Nếu chạy 4 Tomcat nodes, mỗi JVM có một AtomicLong riêng; tổng số giữa nodes không tự hợp nhất.

## 8. Thí nghiệm 3 — LongAdder cho thống kê tần suất cao

Nếu mục đích là thống kê số request, throughput hoặc số sự kiện với nhiều writers, LongAdder thường giảm contention tốt hơn AtomicLong khi nhiều thread cùng cập nhật. Nó chia cập nhật qua các cells và tổng hợp khi gọi sum().

~~~java
import java.util.concurrent.atomic.LongAdder;

public final class RequestMetrics {
    private final LongAdder total = new LongAdder();

    public void recordRequest() {
        total.increment();
    }

    public long snapshot() {
        return total.sum();
    }
}
~~~

sum() là tổng hiện tại của các cells; trong lúc writers vẫn đang cập nhật, snapshot không phải một giao dịch nguyên tử duy nhất trên toàn bộ counter. Vì vậy:

- Dùng LongAdder cho telemetry, metrics, counters thống kê có thể chấp nhận snapshot gần thời điểm đọc.
- Dùng AtomicLong khi cần giá trị trả về chính xác theo một phép tăng nguyên tử hoặc cần compare-and-set.
- Không dùng LongAdder làm nguồn cấp ID duy nhất hoặc số dư tài khoản.

**Tối ưu contention không thay thế đúng semantics.** Chọn cấu trúc theo tính đúng đắn trước, rồi mới benchmark.

## 9. Thí nghiệm 4 — ConcurrentHashMap và thao tác compound

Một HashMap bình thường không an toàn khi nhiều threads cùng thay đổi cấu trúc map. ConcurrentHashMap hỗ trợ truy cập/cập nhật đồng thời, nhưng điều đó không làm mọi chuỗi thao tác gồm nhiều lệnh trở thành atomic.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public final class PerRouteMetrics {
    private final ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<>();

    public void record(String route) {
        counts.computeIfAbsent(route, key -> new LongAdder()).increment();
    }

    public long countFor(String route) {
        LongAdder value = counts.get(route);
        return value == null ? 0L : value.sum();
    }
}
~~~

computeIfAbsent tạo/đưa value cho key theo semantics của ConcurrentHashMap; LongAdder xử lý nhiều increments trên cùng value. Cần kiểm soát số lượng keys để tránh map tăng vô hạn khi route được lấy trực tiếp từ URL/user input.

### ConcurrentHashMap không tự bảo vệ value bên trong

Ví dụ sau vẫn sai nếu Counter mutable và không thread-safe:

~~~java
ConcurrentHashMap<String, Counter> map = new ConcurrentHashMap<>();
map.computeIfAbsent("orders", key -> new Counter()).increment();
~~~

Map bảo vệ các thao tác cấu trúc map; nó không tự đồng bộ mọi field/method của object Counter. Dùng value immutable, AtomicLong/LongAdder hoặc lock bên trong value.

### Compound operations cần atomic boundary

Chuỗi kiểu:

~~~java
if (!map.containsKey(key)) {
    map.put(key, value);
}
~~~

không atomic khi hai threads chạy cùng lúc. Dùng putIfAbsent, computeIfAbsent, compute, merge hoặc transaction/lock phù hợp. Chọn API theo semantics mong muốn; không gọi external service hoặc thực hiện công việc lâu bên trong mapping function nếu có thể tránh, vì nó có thể làm chậm các cập nhật liên quan.

## 10. Khi nào dùng synchronized hoặc Lock?

AtomicLong phù hợp với một giá trị độc lập. Nếu nhiều field phải thay đổi như **một invariant**, cần critical section bảo vệ toàn bộ thao tác.

~~~java
public final class Inventory {
    private int available;
    private int reserved;

    public synchronized boolean reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        available -= quantity;
        reserved += quantity;
        return true;
    }

    public synchronized int available() {
        return available;
    }
}
~~~

Invariant ở đây là available và reserved phải được cập nhật cùng nhau. Nếu dùng hai AtomicInteger riêng lẻ, từng field atomic nhưng cả giao dịch hai field vẫn có thể bị quan sát ở trạng thái trung gian.

### Quy tắc khi khóa

- Giữ critical section ngắn và chỉ bao quanh state cần bảo vệ.
- Không gọi HTTP/database/remote service trong synchronized block nếu có thể tránh.
- Tránh lấy nhiều locks theo thứ tự khác nhau ở các code paths, vì có thể deadlock.
- Không giữ lock trong khi chờ người dùng hoặc stream response.
- Nếu dùng ReentrantLock, luôn unlock trong finally.
- Đo lock contention và thời gian chờ trước khi tối ưu.

~~~java
import java.util.concurrent.locks.ReentrantLock;

public final class LockedState {
    private final ReentrantLock lock = new ReentrantLock();
    private long value;

    public long incrementAndGet() {
        lock.lock();
        try {
            return ++value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Không dùng synchronized(this) ở một object mà code ngoài ứng dụng có thể khóa tùy ý. Có thể dùng private final lock để giảm nguy cơ lock ngoài ý muốn; vẫn cần thiết kế thứ tự lock nhất quán.

## 11. Không giữ mutable state request-specific trong field

Một lỗi thường gặp là tái sử dụng một field làm buffer:

~~~java
// Sai: nhiều request cùng ghi đè.
private StringBuilder responseBuffer = new StringBuilder();
~~~

Đổi sang local variable:

~~~java
@Override
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response) throws IOException {
    StringBuilder buffer = new StringBuilder();
    buffer.append("requestId=").append(request.getAttribute("requestId"));
    response.getWriter().println(buffer);
}
~~~

Ví dụ dùng request attribute requestId do filter đáng tin cậy gán; đây là dữ liệu riêng của request. Trong code thật, không lưu HttpServletRequest, HttpServletResponse hay object mutable của một request vào singleton/static field để dùng ở request khác.

Những field có thể giữ trong Servlet thường là immutable configuration, logger hoặc thread-safe collaborator. Nếu giữ cache, map, counter hoặc state mutable, phải chỉ rõ **ai đọc/ghi, lifetime, synchronization và cleanup**.

## 12. HttpSession không bảo đảm một request tại một thời điểm

Một browser có thể mở nhiều tabs, gửi AJAX đồng thời, hoặc retry khi request trước chưa xong. Những request đó có thể cùng mang một session cookie và được xử lý đồng thời. Vì vậy HttpSession không phải một mutex cho mọi request của người dùng.

~~~java
// Không an toàn nếu nhiều request cùng sửa cùng một mutable object.
Cart cart = (Cart) request.getSession().getAttribute("cart");
cart.add(item);
~~~

Ngay cả khi container bảo vệ một số thao tác truy cập session attribute, object Cart được lưu bên trong vẫn do ứng dụng quản lý. Hai request có thể cùng lấy reference Cart rồi gọi add đồng thời.

### Các lựa chọn

1. Thiết kế Cart immutable và thay object bằng thao tác có kiểm soát.
2. Đồng bộ hóa các thay đổi trên Cart với lock phù hợp.
3. Dùng database transaction và ràng buộc dữ liệu để bảo vệ business invariants.
4. Dùng version/optimistic locking để phát hiện update xung đột.
5. Dùng per-session/per-cart lock nếu thật sự cần tuần tự hóa, đồng thời quản lý timeout/cleanup.

Không đồng bộ trên toàn bộ HttpSession trong một request dài có remote calls; nó có thể khiến các tab khác của người dùng bị chặn và giữ worker threads lâu hơn.

## 13. Phân loại trạng thái theo phạm vi và vòng đời

Trước khi chọn cơ chế đồng bộ, xác định trạng thái cần chia sẻ ở đâu và tồn tại bao lâu.

| Loại trạng thái | Ví dụ | Cơ chế phù hợp thường gặp |
|---|---|---|
| Theo request | Parsed DTO, validation result, buffer | Local variable, immutable object |
| Theo thread/task | Trace context, diagnostic context | Context propagation có cleanup; ThreadLocal có kiểm soát |
| Theo session | Giỏ hàng, wizard state | Immutable/versioned state, session store, transaction |
| Theo web application/JVM | Cache local, metrics, config snapshot | Concurrent collections, atomics, lock, immutable snapshot |
| Theo cluster | Rate limit, shared cache, distributed session | Redis/database/service có atomic operations |
| Theo nghiệp vụ bền vững | Số dư, tồn kho, đơn hàng | Database transaction, constraints, optimistic/pessimistic locking |

Một static ConcurrentHashMap có thể an toàn cho nhiều threads trong **một JVM**, nhưng không tự chia sẻ giữa hai Tomcat processes. Khi scale horizontal, mỗi node có classloader, heap và static state riêng.

### Static state và redeploy

Static field tồn tại theo class/classloader lifetime. Khi redeploy WAR, Tomcat tạo classloader mới cho web application; nếu thread, ThreadLocal, timer hoặc executor cũ còn giữ reference tới classloader cũ, có thể gây classloader leak và memory retention. Không dùng static state như storage lâu dài; đóng executor/listener/resource ở lifecycle phù hợp.

## 14. Database là ranh giới đồng bộ giữa nhiều request và nhiều node

Khi nhiều requests cùng cập nhật dữ liệu nghiệp vụ, bảo vệ bằng synchronized hoặc AtomicLong trong Servlet là không đủ. Những cơ chế đó chỉ bảo vệ state trong JVM hiện tại. Database transaction và constraints có thể áp dụng giữa nhiều threads/processes.

Ví dụ cập nhật tồn kho bằng một câu SQL có điều kiện:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

Ứng dụng kiểm tra số rows được cập nhật:

- 1 row: phép giữ chỗ đã được chấp nhận.
- 0 rows: SKU không tồn tại hoặc không đủ tồn kho theo điều kiện; phân biệt bằng truy vấn phù hợp nếu nghiệp vụ cần.

Đây là ví dụ SQL minh họa; cần chạy trong transaction và xử lý lỗi/commit/rollback theo database. Điều kiện trong UPDATE giúp thao tác kiểm tra-và-ghi nằm trong một câu lệnh có tính nguyên tử theo database semantics.

### Optimistic locking

Với entity có version column, hai request cùng đọc version 5. Request A ghi trước và tăng version lên 6. Request B cố ghi với version 5; update không còn match và ứng dụng phát hiện conflict thay vì ghi đè dữ liệu A.

### Idempotency cho request retry

Client/proxy có thể retry khi timeout dù server đã commit. Nếu request tạo đơn hàng được gửi hai lần, chỉ dùng synchronized counter trong một node không ngăn duplicate khi request đi tới node khác. Dùng idempotency key có unique constraint hoặc transaction protocol để phát hiện operation đã xử lý.

**Không biến mọi lỗi concurrency thành retry vô hạn.** Retry cần giới hạn số lần, backoff/jitter, phân loại lỗi transient/conflict và bảo đảm idempotency.

## 15. Distributed state: nhiều Tomcat nodes

Giả sử load balancer route requests tới ba Tomcat nodes:

~~~mermaid
flowchart TD
    U["Clients"] --> LB["Load balancer"]
    LB --> A["Tomcat node A<br/>JVM A / heap A"]
    LB --> B["Tomcat node B<br/>JVM B / heap B"]
    LB --> C["Tomcat node C<br/>JVM C / heap C"]
    A --> R["Shared Redis / database"]
    B --> R
    C --> R
~~~

Mỗi node có AtomicLong và ConcurrentHashMap riêng. Nếu request 1 vào A, request 2 vào B, hai local counters không tự biết nhau. Sticky session chỉ ảnh hưởng routing; nó không biến static field thành distributed state và không đảm bảo state sống qua node failure.

### Chọn nơi lưu trạng thái

- **Local cache:** cho dữ liệu có thể tái tạo, chấp nhận khác biệt giữa nodes và có TTL/invalidation rõ.
- **Redis hoặc distributed cache:** cho dữ liệu chia sẻ có atomic primitives/transactions phù hợp; đánh giá persistence, failover và consistency.
- **Database:** cho dữ liệu nghiệp vụ cần transaction, constraint và audit.
- **Message broker:** cho event/job processing; cần idempotent consumer và acknowledgment semantics.
- **Stateless token:** cho thông tin xác thực có thể xác minh; không nhồi state lớn/nhạy cảm vào client token.

Không lưu tiền, inventory, quota hoặc quyền truy cập quan trọng chỉ trong local memory của một Servlet.

## 16. ThreadLocal và context propagation

ThreadLocal thường được dùng cho correlation ID, security context hoặc logging MDC. Nhưng Tomcat worker threads được tái sử dụng giữa các requests; giá trị ThreadLocal **có thể còn lại trên thread sau khi request hoàn tất** nếu không được xóa.

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

try {
    REQUEST_ID.set(requestId);
    chain.doFilter(request, response);
} finally {
    REQUEST_ID.remove();
}
~~~

Đoạn trên là ý tưởng đặt trong Filter, với requestId đã được validate/được tạo an toàn. Dù có set giá trị mới ở request tiếp theo, việc không remove vẫn có thể giữ object lâu hơn cần thiết, gây rò rỉ context hoặc dữ liệu giữa requests.

### Async và executor làm context phức tạp hơn

ThreadLocal không tự truyền sang thread khác khi dùng CompletableFuture, ExecutorService hoặc Servlet async. Cần context propagation rõ ràng (ví dụ task decorator/MDC wrapper/security context integration), và luôn cleanup ở thread nhận. Không giữ request/response objects trong ThreadLocal rồi dùng sau khi container đã hoàn tất request.

## 17. Thí nghiệm 5 — quan sát worker thread và Connector

Tomcat Connector nhận connections và điều phối xử lý request qua protocol handler/executor. Với cấu hình dùng internal executor, các thuộc tính như minSpareThreads và maxThreads kiểm soát kích thước pool; khi dùng một Executor dùng chung, các thuộc tính thread của Connector có thể bị bỏ qua theo cấu hình và phiên bản.

Một Connector HTTP/1.1 minh họa:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="100"
    minSpareThreads="10"
    acceptCount="100"
    maxConnections="8192"
    connectionTimeout="20000" />
~~~

Đây là ví dụ phòng lab, không phải giá trị production khuyến nghị. Phải đọc tài liệu Tomcat đúng phiên bản và xác minh Connector thực tế. maxThreads không có nghĩa giới hạn tổng số connections; maxConnections và accept queue có vai trò khác. Khi dùng external Executor, đọc cấu hình Executor vì nó quyết định thread pool thực.

### Phân biệt các giới hạn

| Cấu hình | Vai trò khái quát | Điều không nên suy ra |
|---|---|---|
| maxThreads | Số worker threads tối đa của internal pool | Không phải tổng số socket/connections |
| minSpareThreads | Số thread nhàn rỗi mục tiêu để sẵn sàng xử lý | Không phải số request đồng thời cố định |
| maxConnections | Số connections mà Connector có thể quản lý theo protocol | Không phải số request đang chạy |
| acceptCount | Queue/backlog khi connections mới không thể được xử lý ngay theo điều kiện Connector/OS | Không phải hàng đợi công việc không giới hạn |
| connectionTimeout | Thời gian chờ/đọc theo semantics của Connector | Không phải timeout tổng của nghiệp vụ |
| keepAliveTimeout | Thời gian chờ request tiếp theo trên keep-alive connection | Không phải timeout của một request đang chạy |

Các thuộc tính có default, điều kiện áp dụng và interaction riêng theo NIO/NIO2/APR, HTTP/1.1/HTTP/2 và Tomcat release. Không dùng bảng này thay cho Connector reference.

## 18. Vì sao tăng maxThreads không luôn tăng throughput?

Khi worker threads tăng:

- CPU-bound workload có thể tranh CPU nhiều hơn số core thực.
- Database pool có thể trở thành bottleneck trước Tomcat.
- Downstream HTTP connection pool có thể cạn.
- Heap/native memory, stack và context switching tăng.
- Lock contention trên cache/counter có thể tăng mạnh.
- Nhiều requests đồng thời có thể tạo queue sâu hơn và latency tail dài hơn.

Một hệ thống có 100 worker threads nhưng chỉ có 20 DB connections có thể khiến phần lớn workers chờ connection. Tăng lên 300 workers đôi khi chỉ tạo thêm hàng chờ và tăng memory.

### Tính giới hạn theo bottleneck

Xác định:

1. CPU utilization và runnable threads.
2. Worker active/current/max, queue/backlog và rejected/timeout signals.
3. Database pool active/idle/pending wait và query latency.
4. Downstream HTTP pool, DNS/connect/read timeout.
5. Heap, GC pause, native memory, file descriptors.
6. Lock contention và thời gian critical section.

Điều chỉnh từng giới hạn một, chạy lại cùng workload và so p50/p95/p99, throughput, errors và resource usage. **Throughput tăng trong khi p99 vượt SLO vẫn có thể là một kết quả xấu**.

## 19. Thí nghiệm 6 — mô phỏng bottleneck do thread pool nhỏ

Tạo một endpoint chỉ trong lab, cố ý chờ 500 ms để mô phỏng downstream chậm:

~~~java
@WebServlet("/slow")
public class SlowServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        try {
            Thread.sleep(500);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }
        response.setContentType("text/plain");
        response.getWriter().println("done");
    }
}
~~~

Đo endpoint với concurrency tăng dần (ví dụ 5, 10, 25, 50, 100). Sleep giữ worker thread trong thời gian chờ và làm lộ giới hạn thread pool. Đây là **mô phỏng blocking**, không phải benchmark năng lực thực của Tomcat.

Quan sát:

- Số worker threads active có tăng tới mức cấu hình không?
- Request có bắt đầu xếp hàng, p95/p99 tăng hoặc timeout không?
- CPU thấp nhưng latency cao có thể cho thấy workers đang chờ I/O.
- Khi vượt năng lực, proxy/client có retry làm tải tăng thêm không?

Không tăng maxThreads liên tục chỉ để endpoint sleep phục vụ được nhiều clients hơn. Trong ứng dụng thật, xác định downstream latency, pool limits và backpressure.

## 20. Servlet asynchronous processing giải phóng worker như thế nào?

Với request xử lý đồng bộ, worker thread thường bị giữ trong suốt thời gian Servlet thực thi, kể cả lúc chờ I/O blocking. Servlet asynchronous processing cho phép Servlet bắt đầu xử lý bất đồng bộ, trả worker thread ban đầu về container trong khi request vẫn mở. Công việc tiếp theo phải chạy trên executor phù hợp; **async không có nghĩa tự động tạo thêm năng lực CPU hoặc biến mọi I/O thành non-blocking**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat worker
    participant S as Servlet
    participant E as Application executor
    participant D as Downstream
    C->>T: HTTP request
    T->>S: service/doGet
    S->>S: startAsync()
    S->>E: submit bounded task
    S-->>T: return from service
    T-->>C: worker available for next request
    E->>D: perform work
    D-->>E: result
    E->>S: write response and complete
    S-->>C: HTTP response
~~~

Ví dụ minh họa tối giản (executor phải được quản lý ở application lifecycle, không tạo mới cho từng request):

~~~java
@WebServlet(urlPatterns = "/async-demo", asyncSupported = true)
public class AsyncDemoServlet extends HttpServlet {
    private ExecutorService executor;

    @Override
    public void init() {
        executor = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(5000);
        try {
            executor.execute(() -> {
                try {
                    String result = performBoundedWork();
                    HttpServletResponse asyncResponse =
                        (HttpServletResponse) async.getResponse();
                    asyncResponse.setContentType("text/plain; charset=UTF-8");
                    asyncResponse.getWriter().write(result);
                } catch (Exception ex) {
                    try {
                        ((HttpServletResponse) async.getResponse())
                            .sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                    } catch (IOException ignored) {
                        // Client có thể đã disconnect hoặc response đã commit.
                    }
                } finally {
                    async.complete();
                }
            });
        } catch (RejectedExecutionException ex) {
            ((HttpServletResponse) async.getResponse())
                .setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            async.complete();
        }
    }

    @Override
    public void destroy() {
        executor.shutdown();
    }

    private String performBoundedWork() {
        return "done";
    }
}
~~~

Đây là **khung thực hành**, không phải mã production hoàn chỉnh. Cần import các lớp Java concurrency và Servlet API tương ứng; xử lý rejection, timeout, disconnect, race giữa complete/error/timeout và shutdown executor đầy đủ. async.complete() phải chỉ được gọi đúng một lần theo lifecycle; trong ứng dụng thực, nên dùng AsyncListener để quan sát timeout/error và tránh ghi response sau khi request đã complete.

### Điểm cần nhớ

- Tất cả Filter trong chuỗi async phải khai báo asyncSupported phù hợp nếu request đi qua async dispatch.
- Dùng executor có giới hạn thread và queue; queue không giới hạn có thể tích tụ latency và memory.
- Xử lý rejection bằng backpressure hoặc 503/429 theo contract, không âm thầm tạo thread mới.
- Thiết lập timeout ở async context và ở từng downstream call.
- Không giữ request/response sau khi complete; không ghi response từ nhiều threads cùng lúc.
- Dừng executor trong lifecycle, đợi tasks trong thời hạn rồi hủy theo policy.
- Với I/O thực sự non-blocking, dùng API phù hợp và kiểm thử protocol/runtime; chỉ gọi CompletableFuture không tự biến blocking call thành non-blocking.

## 21. Tomcat Executor dùng chung cho nhiều Connector

Tomcat có thể khai báo một Executor ở mức Service rồi gắn vào một hoặc nhiều Connectors. Khi Connector tham chiếu Executor này, pool đó là nơi thực thi request tasks theo cấu hình; các thuộc tính thread pool của Connector có thể không còn là nguồn điều khiển chính.

Ví dụ cấu hình minh họa:

~~~xml
<Executor
    name="sharedHttpExecutor"
    namePrefix="http-worker-"
    maxThreads="120"
    minSpareThreads="10"
    maxQueueSize="200" />

<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    executor="sharedHttpExecutor"
    acceptCount="100" />
~~~

Các con số chỉ dành cho lab. Xác nhận tên class/attributes và semantics trong Tomcat version đang dùng. Khi nhiều Connectors chia sẻ một Executor, traffic từ một Connector có thể chiếm capacity của Connector còn lại; cần đo và cân nhắc tách pool nếu workload hoặc trust boundary khác nhau.

### Queue không phải bộ nhớ vô hạn

Queue lớn có thể làm requests chờ lâu trước khi xử lý, tăng response latency và giữ state/buffers lâu hơn. Queue nhỏ có thể từ chối nhanh khi quá tải. Chọn queue size theo **thời gian chờ tối đa có ích**, request arrival rate và khả năng xử lý downstream. Backlog lớn không sửa được một hệ thống có throughput thấp hơn arrival rate lâu dài.

## 22. Thiết kế workload kiểm thử có thể so sánh

Để so sánh unsafe counter với AtomicLong, hoặc maxThreads 50 với 100, mọi yếu tố khác phải giống nhau.

### Ghi lại môi trường

- CPU, RAM, OS, container limits và JDK version.
- Tomcat version, Connector/protocol, executor config và JVM options.
- WAR checksum, application configuration và database/downstream dependencies.
- Load generator chạy ở đâu, số CPU và network capacity.
- Client protocol, keep-alive, TLS và request payload.
- Số request, concurrency, thời lượng, warm-up và think time.

### Tách warm-up khỏi measurement

JVM có JIT compilation, class loading, cache initialization và connection pool warm-up. Nếu đo ngay từ request đầu tiên, kết quả có thể không đại diện steady state. Chạy warm-up cố định, sau đó chạy measurement trong khoảng thời gian đủ dài và lặp ít nhất vài lần.

### Open-loop và closed-loop

- **Closed-loop:** client gửi request tiếp theo khi request trước hoàn thành. Khi server chậm, arrival rate tự giảm; dễ che overload.
- **Open-loop:** client phát request theo tốc độ định trước bất kể latency. Phù hợp để xem hệ thống chịu arrival rate nào, nhưng cần giới hạn queue phía generator và tránh tạo load vô hạn.

Một bài test chỉ ghi concurrency mà không ghi arrival rate có thể khó diễn giải. Với closed-loop, 100 clients và latency 1 giây chỉ có thể tạo một mức request rate giới hạn bởi response time. Với open-loop, tốc độ gửi được kiểm soát độc lập và có thể làm queue tăng nhanh nếu server không theo kịp.

## 23. Công cụ tạo tải và lệnh mẫu

Chọn công cụ theo protocol, loại workload và độ tin cậy của kết quả:

| Công cụ | Phù hợp | Lưu ý |
|---|---|---|
| curl + xargs | Smoke/concurrency nhỏ, tái hiện endpoint đơn giản | Process spawn overhead; không phải benchmark chính |
| ApacheBench (ab) | HTTP request đơn giản | Hỗ trợ workload hạn chế; kiểm tra build/protocol |
| wrk | HTTP throughput với threads/connections | Script Lua và TLS/protocol cần cấu hình rõ |
| hey | HTTP load test đơn giản | Đọc rõ số requests, concurrency và error report |
| Apache JMeter | Scenario nhiều bước, cookies, auth, CSV, assertions | GUI không nên dùng làm load generator nặng; chạy non-GUI |
| Gatling/k6 | Scenario có script, metrics và workload profile | Kiểm tra client resource và protocol support |

Ví dụ với wrk trong staging:

~~~bash
wrk -t4 -c50 -d60s --latency \
  http://127.0.0.1:8080/concurrency-lab/slow
~~~

Lệnh tạo 4 generator threads, tối đa 50 connections trong 60 giây và báo latency distribution. Nó không bảo đảm đúng 50 requests đồng thời ở mọi thời điểm; đọc errors, actual requests/sec và latency.

Ví dụ với ApacheBench:

~~~bash
ab -n 5000 -c 50 \
  http://127.0.0.1:8080/concurrency-lab/safe-counter
~~~

Đây là GET workload chỉ dành cho lab. Với POST hoặc payload phức tạp, cần cấu hình body/headers và xác minh client không trở thành bottleneck.

### Kiểm tra load generator

Nếu CPU load generator chạm 100%, network saturation hoặc open file limit, kết quả đo có thể phản ánh client chứ không phải Tomcat. Chạy generator trên máy khác với server nếu có thể, quan sát cả hai phía và tăng tải theo bậc nhỏ.

## 24. Đo kết quả: throughput, latency và errors

Ít nhất ghi:

- **Throughput:** requests/second thực sự hoàn tất thành công.
- **Latency:** p50, p90, p95, p99 và max; không chỉ average.
- **Error rate:** status 4xx/5xx, connection errors, timeout và rejected tasks.
- **Concurrency:** client in-flight requests và server active worker threads.
- **Resource:** CPU, heap, GC, RSS/native memory, file descriptors.
- **Dependencies:** DB pool wait, query latency, downstream connection pool/timeout.
- **Correctness:** counter cuối, số bản ghi tạo, duplicate/lost update và invariants.

### Vì sao average latency chưa đủ?

Một hệ thống có p50 30 ms nhưng p99 5 giây vẫn có thể gây trải nghiệm xấu và retry storm. Khi concurrency tăng, queueing thường làm tail latency tăng nhanh trước khi average thể hiện đầy đủ. Ghi histogram/percentiles thay vì chỉ một trung bình.

### Kiểm tra Little's Law

Trong hệ thống ổn định, Little's Law biểu diễn quan hệ:

\[
L = \lambda W
\]

Trong đó L là số request trung bình đang ở trong hệ thống, lambda là throughput (requests/second) và W là thời gian trung bình trong hệ thống (seconds). Ví dụ nếu hoàn tất 100 requests/s và thời gian trung bình 0,2 s, trung bình có khoảng 20 requests đang được xử lý/chờ. Đây là quan hệ trung bình trong điều kiện ổn định, **không phải công thức chọn maxThreads trực tiếp**; phải tính cả queue, downstream và thời gian không ổn định.

## 25. Giám sát Tomcat bằng JMX và metrics

JMX cung cấp thông tin runtime của Tomcat. Tên MBean và thuộc tính có thể thay đổi theo version/protocol, nhưng các nhóm quan sát quan trọng gồm:

- **Thread pool:** current thread count, current busy threads, max threads.
- **Connector:** connection count, request processing, bytes sent/received và error signals theo MBean hỗ trợ.
- **Request processing:** max/processing time, request count và error count nếu AccessLog/GlobalRequestProcessor cung cấp.
- **Application:** request rate, status code, endpoint latency, queue depth và business correctness.
- **JVM:** heap/non-heap, GC, threads, class loading, direct buffers và process RSS.

### JMX không tự là dashboard an toàn

JMX remote có thể cung cấp quyền điều khiển sâu lên JVM. Không mở JMX port công khai hoặc không xác thực. Ưu tiên monitoring agent/collector được bảo vệ trong network quản trị; bật TLS/authentication và giới hạn nguồn truy cập nếu cần remote JMX.

### Metrics ứng dụng nên bổ sung

Một Servlet container không biết ý nghĩa nghiệp vụ của counter trong ứng dụng. Export thêm:

| Metric | Ý nghĩa |
|---|---|
| request_total theo route/status | Số request hoàn tất theo nhóm |
| request_duration histogram | p50/p95/p99 và tail latency |
| active_requests | Request đang xử lý |
| executor_active_threads | Thread đang chạy |
| executor_queue_depth | Task đang chờ |
| executor_rejected_total | Task bị từ chối |
| db_pool_active/pending | Tình trạng connection pool |
| downstream_latency | Thời gian gọi dependency |
| lost_update/test_invariant_failures | Kết quả correctness trong lab/test |

Không gắn metric label bằng raw URL, session ID, user ID hoặc query value có cardinality vô hạn. Dùng route template và nhóm status; giữ chi tiết nhạy cảm trong trace/log đã kiểm soát.

## 26. Thread dump để nhận diện thread đang chờ ở đâu

Khi latency tăng mà CPU không cao, thread dump giúp xem worker threads đang:

- Chờ lấy database connection.
- Chờ HTTP downstream response.
- BLOCKED trên monitor/lock.
- WAITING/TIMED_WAITING trên queue, semaphore hoặc sleep.
- Chạy CPU-bound code trong trạng thái RUNNABLE.

Ví dụ lấy thread dump từ JVM local trong môi trường được phép:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc dùng công cụ JDK phù hợp với môi trường. Trên container, PID và quyền attach phụ thuộc namespace, user và JDK image. Không cài thêm quyền ptrace rộng trong production chỉ để lấy một dump.

### Đọc thread dump có hệ thống

1. Lấy 3-5 dumps cách nhau vài giây trong lúc sự cố còn xảy ra.
2. Tìm các Tomcat worker thread names và stack frames lặp lại.
3. So sánh cùng thread qua nhiều dumps: stack có tiến triển hay mắc kẹt ở cùng call?
4. Tìm BLOCKED threads và monitor owner; kiểm tra lock cycle nếu có.
5. Đối chiếu pool metrics: worker bận, DB pool pending, downstream active connections.
6. Che dữ liệu nhạy cảm trước khi lưu/chia sẻ dump.

Một thread ở WAITING không tự chứng minh deadlock; nó có thể đang chờ queue bình thường. Một thread ở RUNNABLE cũng có thể đang thực hiện native I/O hoặc bị scheduling. Kết hợp nhiều dumps và metrics.

## 27. Java Flight Recorder và lock contention

JFR có thể ghi nhận thread states, monitor contention, allocation, GC, socket/file I/O và các event runtime khác tùy JDK/config. Nó hữu ích khi cần xác định **thời gian bị khóa**, allocation pressure hoặc downstream waits.

Ví dụ ghi một recording ngắn trong lab:

~~~bash
jcmd <pid> JFR.start name=concurrency-lab settings=profile duration=60s filename=/tmp/concurrency-lab.jfr
~~~

Cú pháp options và quyền ghi file phụ thuộc JDK. Đảm bảo /tmp đủ dung lượng, recording có giới hạn thời gian và file được bảo vệ; JFR có thể chứa thông tin về class names, paths, URLs hoặc dữ liệu ứng dụng tùy event.

### Dấu hiệu nên tìm

- Monitor enter/block time tăng trên cùng lock.
- Thread park/queue wait kéo dài.
- Allocation rate tăng theo số request đồng thời.
- GC pauses tăng cùng với queue/backlog.
- Socket read/write latency tăng khi downstream chậm.
- Thread count tăng bất thường do executor không bounded hoặc thread leak.

Không bật mọi JFR event ở mức verbose vô thời hạn trên production. Chọn profile, duration và retention phù hợp, rồi so sánh trước/sau thay đổi.

## 28. Thực hành session: hai request cùng cập nhật giỏ hàng

Tạo hai request đồng thời cùng thêm item vào một Cart object được lưu trong HttpSession. Một implementation đơn giản có thể dùng ArrayList:

~~~java
public final class Cart {
    private final List<String> items = new ArrayList<>();

    public void add(String item) {
        items.add(item);
    }

    public int size() {
        return items.size();
    }
}
~~~

ArrayList không thread-safe. Hai request gọi add đồng thời có thể làm mất cập nhật hoặc làm hỏng trạng thái nội bộ. Dùng synchronized quanh method add/size là một cách bảo vệ object trong một JVM:

~~~java
public final class SynchronizedCart {
    private final List<String> items = new ArrayList<>();

    public synchronized void add(String item) {
        items.add(item);
    }

    public synchronized int size() {
        return items.size();
    }
}
~~~

Đây vẫn là trạng thái local của một session trong một JVM. Nếu session replication hoặc external session store serialize object, cần kiểm tra serialization/versioning và semantics; synchronized không bảo vệ object sau khi deserialize ở node khác.

### Bài thử

1. Tạo một session và lưu một Cart.
2. Mở hai client requests cùng session cookie.
3. Gửi 100 lần add từ mỗi client đồng thời.
4. Đọc size cuối; kỳ vọng 200 nếu tất cả requests được chấp nhận.
5. Lặp lại với ArrayList không đồng bộ và implementation có đồng bộ.
6. Lặp lại qua hai Tomcat nodes nếu môi trường có cluster.

Khi chạy nhiều nodes, local synchronized Cart trên từng node không tự khóa cùng một object ở node khác. Cần external store/transaction hoặc optimistic version check.

## 29. Thực hành database: hai request cùng giữ chỗ tồn kho

Một phép thử nghiệp vụ tốt hơn counter là **không cho số lượng giữ chỗ vượt tồn kho**.

Giả sử SKU A có available = 10. Gửi 100 requests, mỗi request cố reserve 1 unit. Kết quả hợp lệ phải có:

- Tổng reserve thành công không vượt 10.
- available không âm.
- Tổng số reservation thành công bằng số records reservation đã commit.
- Retry cùng idempotency key không tạo reservation trùng.

### Cách thực hiện

1. Reset fixture trong database lab về available = 10.
2. Gửi 100 POST requests đồng thời với các request IDs khác nhau.
3. Trong service, thực hiện UPDATE có điều kiện và kiểm tra rows affected.
4. Insert reservation trong cùng transaction khi update thành công.
5. Đọc lại available và số reservation sau khi mọi transactions kết thúc.
6. Chạy lại với optimistic/pessimistic locking nếu nghiệp vụ cần.

**Không mô phỏng số dư/tồn kho chỉ bằng AtomicInteger trong Servlet** nếu ứng dụng production có nhiều instances. Database phải là nguồn sự thật; kiểm thử phải xác minh transaction commit/rollback và duplicate handling.

## 30. Lập kế hoạch benchmark theo bậc tải

Một test plan có thể tăng tải theo từng bước:

| Giai đoạn | Concurrency mục tiêu | Thời gian | Mục đích |
|---|---:|---:|---|
| Smoke | 1-5 | 1-2 phút | Xác nhận endpoint và dữ liệu nền |
| Warm-up | 5-10 | 2-5 phút | JIT, class loading, pool warm-up |
| Baseline | 10-25 | 5 phút | Đo hiệu năng ổn định ban đầu |
| Load | 50 | 5-10 phút | Tìm xu hướng latency/throughput |
| Stress | 100, 200... | Từng bậc ngắn | Xác định bottleneck có kiểm soát |
| Soak | Tải dự kiến | 30-60 phút hoặc theo mục tiêu | Leak, pool exhaustion, state drift |
| Recovery | Giảm tải về baseline | 5 phút | Queue có drain, latency có hồi phục? |

Đây là mẫu khởi đầu, không phải lịch bắt buộc. Dừng test khi error rate, p99, CPU, heap, DB pool, queue hoặc downstream vượt ngưỡng an toàn đã thống nhất. Không tăng tải tiếp chỉ để tìm giới hạn tuyệt đối khi hệ thống đã có dấu hiệu mất ổn định.

### Giữ phép so sánh công bằng

- Dùng cùng WAR/config/database fixture.
- Reset state trước mỗi lần chạy và xác minh reset thành công.
- Giữ nguyên máy tạo tải, protocol, TLS, connection reuse và payload.
- Không chạy các test khác song song trên cùng server.
- Lặp lại phép đo; ghi median/range và outliers thay vì chọn lần tốt nhất.
- Tách correctness test khỏi performance test nếu logging/assertions làm thay đổi tải, nhưng vẫn có ít nhất một test kiểm tra business invariants dưới concurrency.

## 31. Backpressure, timeout và giới hạn hàng đợi

Khi arrival rate lớn hơn khả năng xử lý trong một khoảng thời gian, queue tăng. Nếu không giới hạn, latency và memory có thể tăng cho tới khi hệ thống không còn phục vụ được request hữu ích. **Backpressure** là cách làm chậm, giới hạn hoặc từ chối công việc mới để bảo vệ phần hệ thống còn lại.

Các cơ chế thường phối hợp:

- Bounded thread pool và bounded queue.
- Giới hạn concurrency theo endpoint/tenant.
- Connection pool có max size và acquisition timeout.
- Downstream connect/read/response timeout.
- Rate limiting và admission control ở gateway/application.
- Circuit breaker cho dependency lỗi kéo dài.
- Bulkhead tách pool cho workload quan trọng và workload nặng.
- 429 hoặc 503 với retry guidance phù hợp khi không nhận thêm được việc.

### Vì sao queue vô hạn nguy hiểm?

Queue chỉ trì hoãn việc từ chối. Nếu server hoàn tất 100 requests/s nhưng nhận 200 requests/s trong thời gian dài, backlog tăng trung bình 100 requests mỗi giây. Requests chờ quá lâu có thể hết deadline ở client/proxy, rồi retry tạo thêm tải. Khi worker bắt đầu xử lý các request đã hết hạn, tài nguyên tiếp tục bị lãng phí.

### Timeout phải có tổng ngân sách

Thiết kế timeout theo chuỗi:

~~~text
Client deadline
  > Gateway/proxy timeout
    > Tomcat/application request budget
      > DB/downstream call budgets
~~~

Thứ tự cụ thể phụ thuộc kiến trúc, nhưng phải có **deadline tổng** và timeout con ngắn hơn phần thời gian còn lại. Một request không nên chờ DB 30 giây nếu gateway sẽ đóng kết nối sau 10 giây.

Không chỉ đặt socket timeout. Một task trong application executor cũng cần deadline/cancellation; khi client disconnect, cân nhắc hủy công việc chưa cần thiết và bảo đảm transaction/resource được đóng.

## 32. Các tình huống lỗi thường gặp khi tăng concurrency

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng cần tìm |
|---|---|---|
| Counter thấp hơn request thành công | Lost update trên field mutable | Counter cuối, race window, thread dump |
| HashMap hỏng hoặc thiếu entries | Concurrent structural mutation | Stack traces, map operations |
| p99 tăng mạnh nhưng CPU thấp | Workers chờ DB/downstream/lock | Pool pending, thread dump |
| CPU 100%, throughput không tăng | CPU saturation, contention, context switching | CPU profiles, runnable threads, JFR |
| 503/rejected tasks | Executor queue/pool đã đạt giới hạn | Active threads, queue depth, rejection count |
| DB pool timeout | Worker concurrency vượt capacity DB | Active/pending connections, query latency |
| Nhiều request cùng session làm mất item | Session attribute object không thread-safe | Session ID đã hash, concurrent calls |
| Memory tăng theo thời gian | Queue/cache/thread/ThreadLocal leak | Heap histogram, queue size, thread count |
| Redeploy làm metaspace tăng | Thread/executor giữ classloader cũ | Thread dump, leak warnings, classloader refs |
| Request xử lý hai lần | Client retry sau timeout, operation không idempotent | Idempotency key, transaction/audit records |
| Async request không kết thúc | Thiếu complete hoặc callback bị race | Async timeout/error metrics |
| Queue drain rất chậm sau peak | Downstream bottleneck hoặc queue quá sâu | Queue age, arrival/completion rate |

### Không chữa mọi triệu chứng bằng maxThreads

Nếu DB pool hết connections, tăng Tomcat maxThreads có thể làm số worker chờ DB tăng. Nếu một lock đang serialize toàn bộ requests, tăng threads làm nhiều thread cùng chờ lock hơn. Nếu CPU đã bão hòa, thêm threads làm scheduling overhead lớn hơn. **Tìm bottleneck bằng metrics và thread dump trước khi điều chỉnh pool**.

## 33. Runbook khi Tomcat quá tải trong bài thực hành

### Bước 1 — Bảo vệ hệ thống

Chỉ thực hiện trong lab/staging được cấp quyền. Dừng tăng tải nếu p99/error rate vượt ngưỡng, DB pool cạn, heap/GC bất thường hoặc node bắt đầu mất ổn định. Không thử “đánh sập để tìm giới hạn” trên production.

### Bước 2 — Phân loại bottleneck

1. CPU cao và threads RUNNABLE nhiều: xem CPU-bound code, serialization, regex, crypto hoặc contention.
2. CPU thấp, workers busy: xem DB/downstream waits, locks và socket I/O.
3. Executor queue tăng: arrival rate vượt service rate hoặc downstream chậm.
4. Rejections tăng: pool/queue đã chạm giới hạn; xem policy và retry.
5. Heap/GC tăng: kiểm tra queue, request buffers, cache cardinality và object retention.
6. DB pool pending tăng: xem connection acquisition, transaction duration và query plan.

### Bước 3 — Thu thập bằng chứng

- Snapshot Tomcat/JMX thread pool và Connector.
- Application metrics p50/p95/p99, requests/s và error counts.
- DB pool/downstream pool metrics.
- Thread dumps cách nhau vài giây.
- JFR ngắn có kiểm soát nếu cần.
- Logs có request/trace IDs đã redaction.
- Counter/business invariants và số requests thực sự thành công.

### Bước 4 — Mitigate có kiểm soát

- Giảm concurrency hoặc rate ở load generator/gateway.
- Tạm dừng workload nặng hoặc giới hạn endpoint tốn tài nguyên.
- Khôi phục dependency đang lỗi trước khi tăng worker pool.
- Điều chỉnh queue/timeouts theo deadline tổng.
- Từ chối sớm bằng 429/503 thay vì giữ requests vô hạn.
- Nếu cần restart, drain traffic và giữ dữ liệu/telemetry trước khi thực hiện.

### Bước 5 — Xác nhận phục hồi

Giảm tải về baseline; xác nhận queue drain, p99/error rate hồi phục, DB pool trở lại bình thường, không còn tasks treo và correctness checks vẫn đạt. Sau đó chạy lại test theo từng bậc, thay đổi một biến cấu hình mỗi lần.

## 34. Bài thực hành tổng hợp — so sánh ba chiến lược trạng thái

Chạy cùng một workload, cùng số requests và concurrency trên ba implementations:

| Phiên bản | Cách cập nhật | Kết quả cần quan sát |
|---|---|---|
| A | int field + count++ | Có thể lost updates |
| B | AtomicLong.incrementAndGet() | Mỗi lần gọi atomic trong một JVM |
| C | LongAdder.increment() | Thống kê nhiều writers; snapshot không linearizable |

Với mỗi phiên bản, ghi:

- Requests gửi, requests thành công và errors.
- Counter cuối sau khi tất cả requests hoàn tất.
- Throughput, p50/p95/p99.
- CPU, heap/GC, worker active/max và queue.
- Số lần chạy và điều kiện warm-up.

Không kết luận LongAdder “nhanh hơn” nếu test không đủ contention hoặc load generator bị nghẽn. Không so counter cuối của A/B/C nếu state chưa được reset hoặc có request thất bại. Đối với bài toán cần chính xác, correctness là điều kiện tiên quyết; performance chỉ so sau khi semantics giống nhau.

## 35. Checklist trước khi đưa code concurrent vào production

1. Xác định object nào được nhiều request/thread dùng chung.
2. Tách request-local data khỏi Servlet/Filter fields.
3. Không dựa vào một Servlet instance cho mỗi request.
4. Không dùng SingleThreadModel như giải pháp.
5. Phân biệt atomicity, visibility và ordering.
6. Không giả định volatile làm read-modify-write atomic.
7. Dùng immutable objects khi state không cần mutation.
8. Chọn AtomicLong/LongAdder theo semantics, không chỉ benchmark.
9. Dùng ConcurrentHashMap cho cấu trúc map; bảo vệ value mutable riêng.
10. Dùng compound operations như compute/merge/putIfAbsent thay check-then-act.
11. Dùng synchronized/Lock để bảo vệ invariant nhiều fields.
12. Giữ critical sections ngắn, tránh remote I/O trong lock.
13. Kiểm tra HttpSession có thể nhận nhiều requests đồng thời.
14. Không lưu request/response objects trong static/singleton/ThreadLocal lâu dài.
15. Remove ThreadLocal trong finally và propagate context qua async rõ ràng.
16. Dùng database transaction/constraints cho nghiệp vụ xuyên nhiều JVM.
17. Có idempotency key cho retry có side effects.
18. Không coi sticky session là distributed state.
19. Bounded executor và queue; có rejection/backpressure.
20. Đặt timeout/deadline cho request, DB, downstream và async tasks.
21. Không tạo thread/executor mới cho mỗi request.
22. Đóng executor/listener/cache resources trong lifecycle.
23. Kiểm tra thread/classloader leaks khi redeploy.
24. Theo dõi active/busy/max threads, queue, rejection và connection limits.
25. Theo dõi DB/downstream pool saturation cùng Tomcat.
26. Dùng thread dumps/JFR khi cần, có kiểm soát dữ liệu.
27. Load test trên staging, tăng tải theo bậc và có stop conditions.
28. Kiểm tra load generator không trở thành bottleneck.
29. Đo throughput, percentiles, errors và business correctness cùng lúc.
30. Lặp test với cùng artifact/config và reset state rõ ràng.
31. Test nhiều Tomcat nodes nếu production scale horizontal.
32. Xác nhận session/cache/message schema tương thích khi rolling upgrade.
33. Không chạy stress test phá hoại trên production.
34. Có runbook giảm tải, drain, rollback và recovery.

## 36. Tài liệu tham khảo

- Apache Tomcat 10.1 Configuration Reference — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1 Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Jakarta Servlet Specification (lifecycle, threading, async processing): https://jakarta.ee/specifications/servlet/
- Java Language Specification — Threads and Locks / Java Memory Model: https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html
- Java Concurrency Utilities: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html
- AtomicLong API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html
- LongAdder API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html
- ConcurrentHashMap API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- Java Flight Recorder and jcmd: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html
- Apache JMeter: https://jmeter.apache.org/
- wrk HTTP benchmarking tool: https://github.com/wg/wrk
- ApacheBench documentation: https://httpd.apache.org/docs/2.4/programs/ab.html

Các nguồn này là điểm bắt đầu để đối chiếu; dùng documentation đúng phiên bản JDK/Tomcat/Servlet API đang chạy. Các giá trị default của Connector, Executor, MBean names và behavior của protocol có thể thay đổi theo release và loại Connector.

## Kết luận

**Tomcat có thể xử lý nhiều request đồng thời trên cùng một Servlet/Filter instance, vì vậy mọi mutable state dùng chung phải có chiến lược thread safety rõ ràng.** Biến local không tự làm object được tham chiếu trở thành riêng; volatile không biến phép tăng thành atomic; ConcurrentHashMap không bảo vệ mutable value; synchronized trong một JVM không bảo vệ state trên nhiều nodes.

Phòng thực nghiệm nên bắt đầu bằng lost update có thể quan sát, sửa bằng AtomicLong/LongAdder hoặc lock theo semantics, rồi kiểm tra lại với cùng workload. Sau đó mở rộng sang session, database transaction, distributed state, Tomcat Executor và async processing. Đo cả throughput, p95/p99, errors, worker/queue, DB/downstream pools và correctness; tăng maxThreads không phải cách chữa mọi bottleneck.

Một ứng dụng production an toàn dưới tải đồng thời cần **state ownership rõ, atomic business operations, bounded queues, timeout/backpressure, context cleanup và kiểm thử lặp lại qua đúng Tomcat runtime**. Thành công không chỉ là nhận được nhiều HTTP 200, mà là mọi request được xử lý đúng một lần theo contract, dữ liệu không mất/corrupt và hệ thống vẫn phục hồi được khi tải vượt năng lực.
