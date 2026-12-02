# Trạng thái dùng chung, thread safety và race condition

Tomcat có thể xử lý nhiều request đồng thời bằng một nhóm worker thread. Một servlet thường được khởi tạo một lần cho mỗi khai báo trong một web application, sau đó nhiều thread có thể cùng gọi servlet đó để phục vụ các request khác nhau. Vì vậy, một biến instance hoặc biến static có thể được nhiều request truy cập cùng lúc.

Nếu ứng dụng lưu dữ liệu thay đổi được trong các biến dùng chung mà không có cơ chế phối hợp phù hợp, kết quả có thể phụ thuộc vào thứ tự thực thi của thread. Những lỗi như mất cập nhật, đọc dữ liệu chưa nhất quán, ghi đè trạng thái hoặc phát sinh kết quả không thể tái hiện ổn định thường xuất phát từ **race condition**.

Trong môi trường Tomcat, thread safety là trách nhiệm của cả ứng dụng. Container quản lý thread và vòng đời Servlet, nhưng không tự động làm cho các object nghiệp vụ, collection, session attribute hoặc thư viện mà ứng dụng sử dụng trở nên an toàn khi truy cập đồng thời.

## 1. Vì sao một ứng dụng Tomcat cần thread safety?

### 1.1. Một servlet có thể phục vụ nhiều request cùng lúc

Trong mô hình Servlet thông thường, container tạo servlet instance theo khai báo và gọi phương thức xử lý request trên instance đó. Nhiều request có thể đi vào cùng một instance từ các worker thread khác nhau.

Ví dụ, hai người dùng cùng gọi:

~~~http
GET /shop/orders/1001
GET /shop/orders/1002
~~~

Tomcat có thể xử lý hai request trên hai thread riêng, nhưng cả hai vẫn đi qua cùng một instance của OrderServlet.

~~~mermaid
flowchart TB
    R1["Request A<br/>GET /orders/1001"] --> T1["Worker Thread 1"]
    R2["Request B<br/>GET /orders/1002"] --> T2["Worker Thread 2"]
    T1 --> S["Một OrderServlet instance"]
    T2 --> S
    S --> Service["OrderService"]
    Service --> DB["Database"]
~~~

Điều này có nghĩa:

- Biến local nằm trong stack của từng lần gọi phương thức thường thuộc riêng request/thread đó.
- Biến instance của servlet có thể được nhiều request cùng truy cập.
- Biến static có thể được mọi instance trong cùng classloader truy cập.
- Object được chia sẻ qua application context, singleton service, cache hoặc session có thể được nhiều thread truy cập.
- Dữ liệu trong database có thể bị cập nhật đồng thời bởi nhiều request, nhiều Tomcat instance hoặc tiến trình khác.

Không nên giả định mỗi request có một servlet instance riêng.

### 1.2. Servlet và Filter không tự động tuần tự hóa request

Tomcat không mặc định khóa một servlet để chỉ một request được chạy tại một thời điểm. Nếu servlet có nhiều request đồng thời, các lời gọi vào phương thức xử lý có thể xen kẽ.

Filter cũng có thể được dùng bởi nhiều request đồng thời. Vì vậy, các biến mutable nằm trong field của Filter cần được đánh giá giống field của Servlet.

Một số callback vòng đời như init và destroy có quy tắc gọi riêng, nhưng điều đó không biến toàn bộ object thành thread-safe trong thời gian phục vụ request.

### 1.3. Thread pool làm lỗi khó nhận biết

Worker thread của Tomcat được tái sử dụng. Một thread có thể xử lý request của người dùng A rồi tiếp tục xử lý request của người dùng B. Nếu ứng dụng giữ dữ liệu request trong field hoặc ThreadLocal mà không xóa đúng lúc, dữ liệu có thể rò sang request tiếp theo.

Lỗi concurrency còn khó tái hiện vì nó phụ thuộc vào:

- Thứ tự scheduler chạy thread.
- Số request đồng thời.
- Thời gian phản hồi của database hoặc dịch vụ bên ngoài.
- Tải CPU và I/O.
- Thời điểm GC, context switch hoặc timeout.
- Cách client retry request.

Ứng dụng có thể chạy ổn trong môi trường local với một người dùng nhưng sai khi production có hàng trăm request đồng thời.

## 2. Nhận diện phạm vi của trạng thái

Trước khi chọn synchronized, lock hoặc concurrent collection, cần xác định object nào đang sở hữu dữ liệu và ai có thể truy cập nó.

| Phạm vi trạng thái | Ví dụ | Khả năng chia sẻ |
|---|---|---|
| Local variable | Biến khai báo bên trong doGet hoặc service method | Thường chỉ thuộc một lần gọi phương thức |
| Request | Request attribute, dữ liệu đã parse cho một request | Gắn với request; cần chú ý khi async hoặc dispatch |
| Session | Giỏ hàng, lựa chọn người dùng, trạng thái đăng nhập | Có thể được nhiều request đồng thời của cùng session truy cập |
| ServletContext/application | Cache, registry, cấu hình runtime | Có thể được nhiều thread và nhiều request cùng truy cập |
| Servlet/Filter instance | Field của servlet hoặc filter | Có thể được nhiều request đồng thời truy cập |
| Static | Static mutable map hoặc counter | Chia sẻ giữa các instance cùng classloader |
| Database | Số dư, trạng thái đơn hàng, tồn kho | Có thể được nhiều thread, instance hoặc service cùng cập nhật |

### 2.1. Local variable thường an toàn hơn

Ví dụ:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response
) throws IOException {
    String orderId = request.getParameter("id");
    Order order = orderService.findById(orderId);

    response.setContentType("application/json");
    response.getWriter().write(toJson(order));
}
~~~

Biến orderId và order được khai báo trong lần gọi doGet. Nếu chúng không được đưa vào object dùng chung, mỗi lần gọi có bản sao biến local riêng.

Tuy nhiên, local variable không bảo đảm object mà nó tham chiếu là thread-safe. Nếu orderService trả về một object mutable được cache dùng chung, nhiều thread vẫn có thể cùng sửa object đó.

### 2.2. Field mutable trong Servlet là vùng cần chú ý

Ví dụ không an toàn:

~~~java
public class OrderServlet extends HttpServlet {
    private String currentUser;
    private int requestCount;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        currentUser = request.getUserPrincipal().getName(); // Giả sử request đã được xác thực.
        requestCount++;

        response.getWriter().write(currentUser);
    }
}
~~~

Hai request có thể ghi currentUser xen kẽ. Request A có thể đọc giá trị vừa bị request B ghi. Biến requestCount cũng có thể bị mất cập nhật.

Các field immutable được khởi tạo an toàn và chỉ đọc sau đó thường phù hợp để lưu dependency hoặc cấu hình. Field mutable cần có ownership và cơ chế đồng bộ rõ ràng.

## 3. Race condition và lost update

### 3.1. Race condition là gì?

Race condition xảy ra khi kết quả chương trình phụ thuộc vào thứ tự hoặc thời điểm các thread truy cập trạng thái dùng chung, trong khi chương trình không kiểm soát đúng quan hệ đó.

Một ví dụ điển hình là phép tăng counter:

~~~java
private int count = 0;

public void increment() {
    count++;
}
~~~

Nhiều người thường nghĩ count++ là một thao tác nguyên tử. Thực tế, phép tăng có thể được hiểu như ba bước:

1. Đọc giá trị hiện tại.
2. Cộng thêm một.
3. Ghi giá trị mới.

Hai thread có thể cùng đọc một giá trị rồi cùng ghi kết quả giống nhau.

### 3.2. Minh họa lost update

Giả sử count ban đầu bằng 10:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant M as Shared count
    participant B as Thread B

    A->>M: Đọc count = 10
    B->>M: Đọc count = 10
    A->>A: Tính 10 + 1 = 11
    B->>B: Tính 10 + 1 = 11
    A->>M: Ghi count = 11
    B->>M: Ghi count = 11
    Note over M: Kết quả = 11, kỳ vọng = 12
~~~

Một lần tăng đã bị mất. Khi số request tăng, sai lệch có thể xuất hiện không đều và khó phát hiện bằng kiểm thử tuần tự.

### 3.3. Sửa bằng AtomicLong

Với counter độc lập, có thể dùng AtomicLong:

~~~java
public class RequestMetrics {
    private final AtomicLong requestCount = new AtomicLong();

    public long recordRequest() {
        return requestCount.incrementAndGet();
    }

    public long getRequestCount() {
        return requestCount.get();
    }
}
~~~

incrementAndGet thực hiện cập nhật nguyên tử. Nhiều thread có thể gọi đồng thời mà không bị lost update cho phép tăng đơn lẻ.

Nếu counter chỉ dùng cho metrics có tần suất cập nhật rất cao, LongAdder có thể giảm contention:

~~~java
private final LongAdder requestCount = new LongAdder();

public void recordRequest() {
    requestCount.increment();
}

public long getRequestCount() {
    return requestCount.sum();
}
~~~

LongAdder phù hợp với thống kê tổng hợp có nhiều lần cập nhật. Giá trị sum trong lúc có cập nhật đồng thời không phải snapshot nguyên tử tuyệt đối; không dùng nó làm số thứ tự giao dịch hoặc nguồn quyết định nghiệp vụ cần tính chính xác từng thời điểm.

## 4. Các khái niệm cốt lõi của Java Memory Model

Để xử lý concurrency đúng, cần phân biệt ba thuộc tính.

### 4.1. Atomicity — tính nguyên tử

Một thao tác nguyên tử được quan sát như một đơn vị không bị xen giữa bởi thao tác khác theo cam kết của cơ chế đó.

Ví dụ:

- Đọc/ghi một biến int đơn lẻ có tính nguyên tử ở mức truy cập biến.
- Phép count++ không nguyên tử.
- AtomicInteger.incrementAndGet() là thao tác nguyên tử.
- Một chuỗi đọc, kiểm tra rồi ghi nhiều biến không tự động trở thành nguyên tử.

### 4.2. Visibility — tính nhìn thấy

Một thread ghi dữ liệu nhưng thread khác chưa chắc nhìn thấy giá trị mới nếu không có quan hệ đồng bộ phù hợp.

Ví dụ:

~~~java
private boolean running = true;

public void stop() {
    running = false;
}

public void runLoop() {
    while (running) {
        doWork();
    }
}
~~~

Nếu hai thread truy cập running mà không có cơ chế đồng bộ, thread chạy vòng lặp không có bảo đảm visibility phù hợp để quan sát thay đổi theo cách ứng dụng mong đợi.

Có thể dùng volatile cho cờ trạng thái đơn giản:

~~~java
private volatile boolean running = true;
~~~

volatile bảo đảm các lần đọc/ghi biến đó có quy tắc visibility và ordering theo Java Memory Model. Tuy nhiên, volatile không làm cho các thao tác compound như kiểm tra rồi tăng counter trở thành nguyên tử.

### 4.3. Ordering — thứ tự bộ nhớ

Compiler và CPU có thể tối ưu hoặc sắp xếp lại một số thao tác miễn là vẫn tuân thủ Java Memory Model. Khi thread phối hợp qua synchronized, volatile, Lock hoặc các cơ chế concurrency chuẩn, chúng tạo ra các quan hệ happens-before cần thiết.

Ví dụ, thao tác unlock một monitor happens-before lần lock tiếp theo trên cùng monitor. Ghi vào một volatile field happens-before lần đọc volatile field tiếp theo nhìn thấy lần ghi đó.

Khi không có quan hệ đồng bộ, không nên dựa vào thứ tự thực thi tình cờ quan sát được trong một lần chạy.

## 5. Chọn đúng cơ chế đồng bộ

| Cơ chế | Dùng khi | Lưu ý |
|---|---|---|
| Immutable object | Dữ liệu không cần thay đổi sau khi tạo | Thường là lựa chọn đơn giản nhất cho cấu hình và dữ liệu chia sẻ |
| Local variable / confinement | Mỗi request sở hữu bản dữ liệu riêng | Tránh chia sẻ mutable state |
| synchronized | Cần bảo vệ một vùng critical section hoặc invariant | Khóa monitor; giữ vùng khóa ngắn |
| volatile | Cần visibility cho một trạng thái đơn giản | Không bảo vệ compound operation |
| AtomicInteger/AtomicLong | Cập nhật nguyên tử một giá trị | Không tự bảo vệ invariant nhiều field |
| ConcurrentHashMap | Nhiều thread truy cập map đồng thời | Chuỗi thao tác nhiều bước cần API atomic hoặc lock bổ sung |
| ReentrantLock | Cần lock có tính năng như tryLock hoặc interruptible lock | Phải unlock trong finally |
| ReadWriteLock | Nhiều lượt đọc, ít lượt ghi và có lợi khi đo đạc | Chi phí quản lý lock có thể cao hơn lợi ích |
| Database transaction | Trạng thái nghiệp vụ được nhiều request/instance cập nhật | Cần isolation, constraint hoặc optimistic locking phù hợp |

### 5.1. synchronized bảo vệ critical section

Ví dụ counter:

~~~java
public class SafeCounter {
    private int count;

    public synchronized int incrementAndGet() {
        return ++count;
    }

    public synchronized int get() {
        return count;
    }
}
~~~

Hai phương thức cùng khóa trên monitor của instance. Nếu mọi thao tác đọc/ghi count đều tuân theo cùng cơ chế khóa, trạng thái được bảo vệ.

Nếu chỉ synchronized khi ghi nhưng đọc không đồng bộ và không dùng volatile, visibility vẫn có thể không đúng như mong muốn.

### 5.2. Khóa trên object riêng

Không nên dùng synchronized(this) nếu object có thể bị code bên ngoài truy cập và khóa ngoài ý muốn.

Có thể dùng lock object riêng:

~~~java
public class InventoryCache {
    private final Object lock = new Object();
    private int available = 100;

    public boolean reserveOne() {
        synchronized (lock) {
            if (available <= 0) {
                return false;
            }
            available--;
            return true;
        }
    }
}
~~~

Critical section chỉ chứa thao tác kiểm tra và cập nhật state. Không nên giữ lock trong lúc gọi database, HTTP service hoặc thực hiện I/O lâu vì thread khác sẽ phải chờ.

### 5.3. ReentrantLock

Khi cần tryLock hoặc khả năng chờ lock có thể bị interrupt, có thể dùng ReentrantLock:

~~~java
public class ProtectedState {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public int increment() {
        lock.lock();
        try {
            return ++value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Luôn đặt unlock trong finally. Nếu quên unlock ở một nhánh exception, các thread khác có thể bị chặn vô thời hạn.

### 5.4. Không khóa quá rộng

Đoạn code sau giữ lock trong khi gọi dịch vụ ngoài:

~~~java
synchronized (lock) {
    RemoteResult result = remoteClient.fetch();
    cache.put(result.id(), result);
}
~~~

Nếu remoteClient.fetch() mất vài giây, mọi thread cần lock đó đều phải chờ. Điều này có thể làm request latency tăng và worker thread bị giữ lâu.

Một cách thiết kế tốt hơn là tách phần I/O khỏi critical section, sau đó dùng cơ chế cập nhật atomic hoặc kiểm tra lại trạng thái khi đưa kết quả vào cache. Cách cụ thể phụ thuộc vào invariant cần bảo vệ; không phải lúc nào cũng có thể di chuyển I/O ra ngoài mà vẫn giữ đúng ngữ nghĩa.

## 6. Concurrent collection và thao tác nhiều bước

### 6.1. ConcurrentHashMap

Nếu nhiều thread cần đọc và ghi map, ConcurrentHashMap thường phù hợp hơn HashMap thông thường.

Ví dụ:

~~~java
private final ConcurrentMap<String, OrderStatus> statusByOrder =
        new ConcurrentHashMap<>();

public void updateStatus(String orderId, OrderStatus status) {
    statusByOrder.put(orderId, status);
}
~~~

ConcurrentHashMap bảo vệ các thao tác map theo hợp đồng của nó. Nhưng việc dùng nhiều lời gọi liên tiếp không tự động trở thành một transaction.

Ví dụ check-then-act không an toàn:

~~~java
if (!statusByOrder.containsKey(orderId)) {
    statusByOrder.put(orderId, OrderStatus.NEW);
}
~~~

Hai thread có thể cùng thấy key chưa tồn tại rồi cùng thực hiện nhánh ghi.

Có thể dùng putIfAbsent:

~~~java
statusByOrder.putIfAbsent(orderId, OrderStatus.NEW);
~~~

Hoặc computeIfAbsent khi cần tạo giá trị đúng một lần theo key trong phạm vi đồng bộ của map:

~~~java
OrderCache cache = caches.computeIfAbsent(
        customerId,
        id -> new OrderCache(id)
);
~~~

Hàm mapping nên ngắn, tránh gọi dịch vụ từ xa hoặc thực hiện I/O lâu bên trong callback của map.

### 6.2. Collection synchronized

Collections.synchronizedMap hoặc synchronizedList bọc collection bằng cơ chế đồng bộ cho từng thao tác được cung cấp. Tuy nhiên, khi duyệt collection, cần khóa theo hướng dẫn của API để bảo vệ toàn bộ quá trình iteration.

Ví dụ:

~~~java
Map<String, String> values =
        Collections.synchronizedMap(new HashMap<>());

synchronized (values) {
    for (Map.Entry<String, String> entry : values.entrySet()) {
        process(entry);
    }
}
~~~

Không nên nghĩ một collection synchronized tự động bảo vệ mọi invariant nghiệp vụ bên ngoài collection đó.

### 6.3. Immutable snapshot

Nếu nhiều thread đọc cấu hình trong khi cấu hình thỉnh thoảng thay đổi, có thể tạo object immutable rồi thay thế reference một cách an toàn.

~~~java
public final class AppSettings {
    private final int pageSize;
    private final boolean featureEnabled;

    public AppSettings(int pageSize, boolean featureEnabled) {
        this.pageSize = pageSize;
        this.featureEnabled = featureEnabled;
    }

    public int getPageSize() {
        return pageSize;
    }

    public boolean isFeatureEnabled() {
        return featureEnabled;
    }
}

public class SettingsHolder {
    private final AtomicReference<AppSettings> current =
            new AtomicReference<>(new AppSettings(50, false));

    public AppSettings get() {
        return current.get();
    }

    public void update(AppSettings next) {
        current.set(next);
    }
}
~~~

Mỗi request đọc một snapshot nhất quán. Không cần khóa từng field trong lúc đọc vì object được công bố là immutable.

## 7. Thread safety của HttpSession

### 7.1. Một session có thể có nhiều request đồng thời

Session gắn với người dùng, nhưng không có nghĩa chỉ có một request tại một thời điểm. Trình duyệt có thể gửi nhiều AJAX request, tải tài nguyên song song hoặc người dùng mở nhiều tab.

Ví dụ:

~~~text
Session S-100
  Request A: cập nhật giỏ hàng
  Request B: thay đổi số lượng sản phẩm
  Request C: xem tổng tiền
~~~

Cả ba request có thể cùng truy cập session attribute. Container quản lý cấu trúc session và các thao tác API của nó theo Servlet contract, nhưng object mà ứng dụng đặt trong session không tự động thread-safe.

### 7.2. Mutable object trong session có thể race

Ví dụ:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(product);
~~~

Nếu Cart dùng ArrayList thông thường và hai request cùng gọi add, dữ liệu có thể bị sai hoặc collection gặp trạng thái không mong muốn.

Ngay cả khi session.setAttribute và getAttribute được container bảo vệ ở mức cấu trúc attribute, điều đó không bảo vệ các thao tác trên object Cart sau khi lấy ra.

### 7.3. Bảo vệ state trong Cart

Một cách là đóng gói trạng thái và đồng bộ các thao tác liên quan:

~~~java
public class Cart {
    private final List<CartItem> items = new ArrayList<>();

    public synchronized void add(CartItem item) {
        items.add(item);
    }

    public synchronized List<CartItem> snapshot() {
        return Collections.unmodifiableList(new ArrayList<>(items));
    }

    public synchronized int itemCount() {
        return items.size();
    }
}
~~~

Nếu nghiệp vụ cần cập nhật nhiều field cùng nhau, hãy bảo vệ toàn bộ invariant trong cùng một critical section hoặc dùng object immutable thay thế.

Không nên trả trực tiếp collection mutable nội bộ cho code bên ngoài vì code đó có thể bỏ qua cơ chế đồng bộ.

Snapshot trên là bản sao nông: nếu CartItem cũng mutable, cần làm CartItem immutable hoặc tạo bản sao an toàn của từng phần tử trước khi trả ra.

### 7.4. Tránh khóa session quá lâu

Có thể dùng synchronized(session) để bảo vệ một thao tác nhỏ liên quan đến nhiều session attribute, nhưng không nên giữ khóa trong lúc gọi database, gửi email hoặc gọi HTTP service.

Nếu request A giữ khóa session để chờ dịch vụ ngoài, request B của cùng người dùng có thể bị chặn. Hãy giữ critical section ngắn và cân nhắc đưa công việc dài vào service có cơ chế concurrency riêng.

### 7.5. Session replication không thay thế thread safety

Trong cluster, Tomcat có thể sử dụng session persistence hoặc replication theo cấu hình. Những cơ chế đó liên quan đến lưu/chuyển trạng thái giữa instance. Chúng không tự giải quyết race condition giữa hai request cùng truy cập session trên một instance.

Nếu ứng dụng cần session có thể serialize, object lưu trong session còn phải tuân thủ yêu cầu serialization của cấu hình đang dùng. Trạng thái nghiệp vụ quan trọng nên được lưu trong database hoặc kho dùng chung có transaction và concurrency control phù hợp, thay vì chỉ dựa vào session.

## 8. Request scope và application scope

### 8.1. Request attribute

Request attribute thích hợp cho dữ liệu chỉ cần tồn tại trong một request:

~~~java
request.setAttribute("orderSummary", summary);
request.getRequestDispatcher("/WEB-INF/views/order.jsp")
        .forward(request, response);
~~~

Request attribute không phải vùng lưu trạng thái dùng chung giữa mọi request. Tuy nhiên, nếu ứng dụng gọi async hoặc chuyển request qua nhiều thread, cần tuân thủ quy tắc Servlet API và tránh nhiều thread đồng thời sửa cùng object attribute.

### 8.2. ServletContext attribute

ServletContext attribute thường được dùng cho cache hoặc registry cấp ứng dụng:

~~~java
servletContext.setAttribute("catalogCache", catalogCache);
~~~

Object được đặt ở đây có thể được nhiều servlet, filter và request truy cập. Nếu catalogCache mutable, bản thân object phải có cơ chế thread safety.

Việc gọi setAttribute không tự biến object thành immutable hoặc concurrent collection. Cần quyết định ownership, cách cập nhật và cách công bố object mới.

### 8.3. Static field và classloader

Static field được chia sẻ giữa các instance của class trong cùng classloader. Một web application thường có classloader riêng, vì vậy static field trong class của ứng dụng thường được chia sẻ trong phạm vi classloader ứng dụng đó.

Tuy nhiên, thư viện được nạp bởi classloader dùng chung có thể có static state được nhiều ứng dụng truy cập. Không nên dùng static mutable state để chia sẻ dữ liệu giữa các ứng dụng Tomcat trừ khi có thiết kế, đồng bộ và vòng đời rõ ràng.

Static cache cũng cần được dọn đúng lúc khi Context dừng để tránh giữ reference tới classloader cũ sau redeploy.

## 9. ThreadLocal và thread pool của Tomcat

### 9.1. ThreadLocal dùng để làm gì?

ThreadLocal cung cấp một giá trị riêng cho từng thread. Nó có thể hữu ích để gắn thông tin phục vụ một call stack đồng bộ, ví dụ correlation ID hoặc ngữ cảnh logging.

Ví dụ:

~~~java
public final class RequestContext {
    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();

    public static void setRequestId(String id) {
        REQUEST_ID.set(id);
    }

    public static String getRequestId() {
        return REQUEST_ID.get();
    }

    public static void clear() {
        REQUEST_ID.remove();
    }
}
~~~

### 9.2. Vì sao phải remove?

Tomcat tái sử dụng worker thread. Nếu request A đặt request ID vào ThreadLocal nhưng không xóa, request B chạy trên cùng thread có thể đọc nhầm dữ liệu cũ.

Filter có thể đặt và xóa context trong finally:

~~~java
public class RequestContextFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        String requestId = readOrCreateRequestId(request);
        RequestContext.setRequestId(requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            RequestContext.clear();
        }
    }
}
~~~

Dù ThreadLocal có cơ chế tham chiếu đặc biệt, việc không remove vẫn có thể gây rò dữ liệu logic và giữ object lâu hơn dự kiến trong thread pool.

### 9.3. ThreadLocal không phải request context phổ quát

Async Servlet có thể tiếp tục xử lý trên thread khác. ThreadLocal không tự động truyền sang thread mới hoặc callback async. Nếu cần truyền context qua executor, hãy capture dữ liệu cần thiết rồi truyền rõ ràng hoặc dùng cơ chế context propagation được framework hỗ trợ.

Không nên lưu object request/response hoặc dữ liệu nhạy cảm vào ThreadLocal lâu dài. Luôn xác định ai đặt, ai đọc và ai xóa giá trị.

## 10. Race condition ở tầng nghiệp vụ và database

Đồng bộ Java chỉ bảo vệ trạng thái trong phạm vi JVM và object được khóa. Nó không tự bảo vệ dữ liệu khi có nhiều Tomcat instance.

### 10.1. Ví dụ tồn kho

Giả sử tồn kho còn một sản phẩm. Hai request cùng đọc quantity = 1 rồi cùng quyết định cho phép đặt hàng. Nếu mỗi request cập nhật độc lập, hệ thống có thể bán vượt tồn kho.

~~~text
Request A đọc stock = 1
Request B đọc stock = 1
Request A kiểm tra đủ hàng
Request B kiểm tra đủ hàng
Request A trừ 1
Request B trừ 1
~~~

Nếu hai request chạy trên hai instance Tomcat khác nhau, synchronized trong Java không thể phối hợp giữa chúng.

### 10.2. Dùng transaction và cập nhật có điều kiện

Có thể dùng một câu SQL atomic update:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = ?
  AND quantity > 0;
~~~

Sau đó kiểm tra số dòng bị cập nhật:

- Một dòng: giữ chỗ thành công.
- Không dòng nào: không còn hàng hoặc product không tồn tại.

Transaction và constraint database là nơi phù hợp để bảo vệ invariant tồn kho trên nhiều instance.

### 10.3. Optimistic locking

Với dữ liệu được cập nhật qua ORM, có thể dùng version field:

~~~java
@Entity
public class Inventory {
    @Id
    private Long productId;

    private int quantity;

    @Version
    private long version;
}
~~~

ORM dùng version để phát hiện cập nhật cạnh tranh. Nếu một transaction khác đã cập nhật trước, transaction hiện tại có thể nhận optimistic locking exception và cần retry hoặc trả lỗi nghiệp vụ phù hợp.

### 10.4. Idempotency và retry

Client hoặc proxy có thể retry khi timeout dù server đã thực hiện một phần công việc. Một request tạo đơn hàng hoặc trừ tiền cần idempotency key hoặc cơ chế chống xử lý trùng.

Thread safety không giải quyết duplicate request ở tầng nghiệp vụ. Hãy kết hợp:

- Transaction.
- Unique constraint.
- Idempotency key.
- Optimistic hoặc pessimistic locking phù hợp.
- Retry có giới hạn và backoff.
- Ghi nhận trạng thái xử lý để có thể phục hồi.

## 11. Singleton service và dependency injection

Trong nhiều ứng dụng Java, service bean được cấu hình singleton, ví dụ Spring singleton scope. Một instance service có thể được nhiều request gọi đồng thời.

Singleton không đồng nghĩa thread-safe.

Ví dụ service stateless:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Order findOrder(String id) {
        return repository.findById(id)
                .orElseThrow(() -> new NoSuchElementException("Order not found"));
    }
}
~~~

Service này chỉ giữ dependency ổn định và dùng biến local cho mỗi lần gọi. Đây thường là cấu trúc dễ đảm bảo thread safety hơn.

Ngược lại, service giữ mutable field làm dữ liệu request:

~~~java
@Service
public class UnsafeOrderService {
    private String currentOrderId;

    public Order load(String orderId) {
        currentOrderId = orderId;
        return find(currentOrderId);
    }
}
~~~

Hai request có thể ghi đè currentOrderId của nhau.

Nguyên tắc thiết kế:

- Ưu tiên service stateless.
- Dùng final cho dependency không thay đổi.
- Không lưu user, request, entity đang xử lý hoặc dữ liệu tạm vào field singleton.
- Nếu cần cache dùng chung, chọn concurrent structure hoặc cache library có concurrency contract rõ ràng.
- Transaction boundary phải được xác định ở tầng nghiệp vụ phù hợp.

## 12. Async Servlet và dữ liệu dùng chung

Khi Servlet gọi startAsync(), request có thể tiếp tục sống sau khi thread ban đầu được trả về pool. Callback hoặc tác vụ nền có thể chạy trên thread khác.

Điều này tạo thêm yêu cầu:

- Không giả định ThreadLocal của request thread còn hiện diện ở thread async.
- Không chia sẻ mutable object giữa callback và request thread nếu chưa có đồng bộ.
- Không ghi response đồng thời từ nhiều thread.
- Tuân thủ lifecycle của AsyncContext và các quy tắc về complete/dispatch.
- Đảm bảo dữ liệu cần thiết được capture trước khi request thread kết thúc.

Ví dụ, nếu một callback async và một worker cùng cập nhật một object result, object đó cần immutable hoặc có cơ chế phối hợp. Chỉ vì cả hai cùng thuộc một request không có nghĩa chúng chạy tuần tự.

## 13. Deadlock và contention

### 13.1. Deadlock

Deadlock có thể xảy ra khi các thread giữ lock theo thứ tự khác nhau.

Ví dụ:

~~~text
Thread A:
  giữ Lock 1
  chờ Lock 2

Thread B:
  giữ Lock 2
  chờ Lock 1
~~~

Không thread nào tiếp tục được.

Cách giảm rủi ro:

- Quy định thứ tự lấy nhiều lock và tuân thủ thống nhất.
- Giữ critical section ngắn.
- Tránh gọi code bên ngoài khi đang giữ lock.
- Dùng tryLock với timeout khi phù hợp.
- Không khóa object có thể bị code không kiểm soát truy cập.

### 13.2. Lock contention

Ngay cả khi không deadlock, một lock dùng chung có thể khiến nhiều worker thread xếp hàng. Khi đó CPU có thể thấp nhưng request latency cao vì thread chờ lock.

Cần xem thread dump để xác định các thread BLOCKED hoặc WAITING, xác định monitor/lock liên quan và tìm critical section gây nghẽn.

### 13.3. Không sửa race bằng cách khóa toàn bộ Servlet

Khóa toàn bộ doGet hoặc service method có thể tuần tự hóa request của servlet đó. Cách này có thể che race condition nhưng làm mất khả năng xử lý đồng thời và tạo hàng đợi thread.

Chỉ dùng khóa ở phạm vi nhỏ nhất đủ bảo vệ invariant. Nếu trạng thái thuộc từng request, hãy chuyển về local/request scope thay vì khóa toàn servlet.

## 14. Kiểm thử concurrency

Kiểm thử tuần tự không phát hiện đầy đủ race condition. Cần tạo nhiều thread cùng thực hiện thao tác trên trạng thái dùng chung.

Ví dụ kiểm thử counter với CountDownLatch:

~~~java
@Test
void atomicCounterKeepsAllIncrements() throws Exception {
    int workers = 20;
    int incrementsPerWorker = 5_000;

    AtomicLong counter = new AtomicLong();
    ExecutorService pool = Executors.newFixedThreadPool(workers);
    CountDownLatch ready = new CountDownLatch(workers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch done = new CountDownLatch(workers);

    for (int i = 0; i < workers; i++) {
        pool.submit(() -> {
            ready.countDown();
            try {
                start.await();
                for (int j = 0; j < incrementsPerWorker; j++) {
                    counter.incrementAndGet();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } finally {
                done.countDown();
            }
        });
    }

    ready.await();
    start.countDown();
    done.await();
    pool.shutdown();

    assertEquals(
        (long) workers * incrementsPerWorker,
        counter.get()
    );
}
~~~

Latch giúp các worker bắt đầu gần cùng thời điểm để tăng khả năng tạo contention. Trong test thực tế, cần có timeout cho await, xử lý exception từ Future và đảm bảo executor được shutdown trong finally để tránh test treo.

### 14.1. Các loại kiểm thử cần có

- Unit test cho class quản lý state.
- Stress test với nhiều request đồng thời.
- Integration test chạy qua Tomcat embedded hoặc môi trường test tương đương.
- Kiểm thử cùng session gửi nhiều request song song.
- Kiểm thử nhiều instance cập nhật cùng dữ liệu database.
- Kiểm thử retry và idempotency.
- Kiểm thử async callback và lifecycle.
- Dùng công cụ chuyên biệt như jcstress cho các trường hợp Java Memory Model khó kiểm tra.

Một lần stress test thành công không chứng minh code hoàn toàn thread-safe. Hãy kết hợp review invariant, API concurrency và thiết kế ownership.

## 15. Quan sát concurrency trong Tomcat production

Khi lỗi chỉ xuất hiện lúc tải cao, hãy thu thập bằng chứng ở nhiều lớp:

| Công cụ / dữ liệu | Điều cần quan sát |
|---|---|
| Thread dump | BLOCKED, WAITING, deadlock, thread giữ lock và stack trace |
| JMX Connector/Executor | Số thread bận, thread hiện tại, queue và giới hạn pool |
| JFR | Lock contention, thread park, CPU hot path và allocation |
| Application metrics | Request latency, error rate, retry, số thao tác đồng thời |
| Database metrics | Lock wait, deadlock, transaction duration, connection pool |
| Distributed tracing | Thời gian ở từng dependency và request trùng lặp |
| Correlation ID | Ghép log của cùng request qua Filter, service và downstream |

Một số dấu hiệu:

- CPU cao và throughput thấp: có thể do contention, spin hoặc xử lý lặp.
- CPU thấp nhưng latency cao: có thể do lock wait, database, network hoặc thread pool queue.
- Thread pool đầy: request có thể bị chờ dù ứng dụng chưa dùng hết CPU.
- Database deadlock: kiểm tra thứ tự cập nhật row và transaction.
- Kết quả nghiệp vụ trùng hoặc mất cập nhật: kiểm tra race condition, retry và transaction boundary.

Không log toàn bộ object session hoặc dữ liệu nhạy cảm chỉ để điều tra concurrency. Hãy ghi request ID, entity key đã được phép ghi nhận, thời gian, trạng thái và các chỉ số cần thiết.

## 16. Checklist thiết kế thread-safe cho ứng dụng Tomcat

Trước khi đưa một component vào production, hãy trả lời:

1. Object này được tạo một lần hay tạo mới cho mỗi request?
2. Ai có thể truy cập object: một thread, nhiều request, nhiều session hay nhiều instance?
3. State có mutable không? Nếu có, ai sở hữu và ai được phép cập nhật?
4. Có thể chuyển state thành immutable hoặc local/request scope không?
5. Nếu cần chia sẻ, invariant nào phải được bảo vệ?
6. Dùng synchronized, atomic, concurrent collection hay transaction database nào?
7. Các thao tác nhiều bước có được bảo vệ như một đơn vị không?
8. Có gọi network, database hoặc I/O khi đang giữ lock không?
9. ThreadLocal có được remove trong finally không?
10. Async callback có chạy trên thread khác và có chia sẻ mutable state không?
11. Retry có thể tạo duplicate operation không?
12. Có test đồng thời, metrics và cách thu thread dump khi sự cố xảy ra không?

## 17. Ghi nhớ

Trong Tomcat, nhiều request có thể cùng đi qua một servlet hoặc Filter instance. Vì vậy, mọi mutable state được chia sẻ giữa các request phải có chiến lược thread safety rõ ràng.

- Ưu tiên local state, request scope và immutable object.
- Không đặt dữ liệu riêng của request vào field mutable của Servlet hoặc singleton service.
- Dùng Atomic class cho thao tác đơn trên một giá trị; dùng lock/transaction cho invariant nhiều bước.
- ConcurrentHashMap bảo vệ thao tác map nhưng không tự biến toàn bộ logic nghiệp vụ thành atomic.
- HttpSession có thể được nhiều request đồng thời truy cập; object lưu trong session phải tự bảo vệ.
- ThreadLocal phải được dọn vì Tomcat tái sử dụng worker thread.
- Synchronized trong một JVM không bảo vệ dữ liệu giữa nhiều Tomcat instance; dùng transaction và cơ chế concurrency ở database hoặc kho dùng chung.
- Async processing có thể chuyển công việc sang thread khác; cần quản lý việc chia sẻ dữ liệu và context rõ ràng.

Thread safety bắt đầu từ việc xác định ai sở hữu trạng thái, ai có thể thay đổi nó và invariant nào phải luôn đúng. Khi những điều này được thiết kế rõ, việc chọn cơ chế đồng bộ trở nên đơn giản hơn và ứng dụng Tomcat có thể xử lý request đồng thời mà vẫn giữ kết quả nhất quán.

