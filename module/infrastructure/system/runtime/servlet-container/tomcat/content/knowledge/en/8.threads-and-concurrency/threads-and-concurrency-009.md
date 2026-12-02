# Virtual thread và điều kiện hỗ trợ của bộ phiên bản đang dùng

Virtual thread là một loại luồng nhẹ được JVM quản lý, được đưa vào Java dưới dạng tính năng chính thức từ JDK 21. Thay vì gắn một luồng Java với một luồng hệ điều hành trong suốt vòng đời, JVM có thể tạm tháo một virtual thread khỏi carrier thread khi tác vụ thực hiện thao tác chờ có khả năng nhường luồng. Nhờ đó, ứng dụng có thể xử lý nhiều tác vụ đồng thời theo phong cách lập trình tuần tự quen thuộc mà không cần duy trì số lượng lớn platform thread.

Apache Tomcat hỗ trợ xử lý request bằng virtual thread thông qua executor. Tuy nhiên, chỉ cài JDK 21 là chưa đủ: phiên bản Tomcat phải có triển khai executor tương ứng, cấu hình Connector phải sử dụng đúng executor và ứng dụng phải tương thích với mô hình đồng thời cao hơn. Khi đánh giá một bộ phiên bản, cần kiểm tra riêng phiên bản JDK, nhánh Tomcat, cách cấu hình Connector, framework và thư viện ứng dụng.

Bài học thuộc chương Luồng và đồng thời của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Mục tiêu là hiểu virtual thread hoạt động ra sao, xác định điều kiện hỗ trợ theo phiên bản, bật tính năng trong Tomcat, nhận diện giới hạn và kiểm thử trước khi áp dụng production.

## 1. Virtual thread giải quyết vấn đề gì?

Một request web thường đi qua nhiều bước: đọc request, xác thực, truy vấn database, gọi dịch vụ khác, chờ kết quả rồi tạo response. Nhiều bước có thể dành phần lớn thời gian để chờ I/O thay vì sử dụng CPU.

Với mô hình platform thread truyền thống, mỗi request đồng bộ thường chiếm một platform thread trong thời gian xử lý. Platform thread gắn với tài nguyên của hệ điều hành và có chi phí tạo, duy trì stack cũng như chuyển lịch cao hơn. Vì vậy, số lượng platform thread mà một process có thể vận hành hiệu quả là hữu hạn.

Khi số request đồng thời tăng, hệ thống thường phải lựa chọn giữa:

- Giới hạn số thread và để request chờ trong hàng đợi.
- Tăng thread pool, đồng thời chịu thêm chi phí bộ nhớ và scheduling.
- Chuyển một phần xử lý sang Servlet asynchronous API, callback hoặc reactive programming để giải phóng thread khi chờ I/O.

Virtual thread cho phép tiếp tục viết luồng xử lý theo phong cách blocking, nhưng JVM có thể quản lý số lượng lớn luồng nhẹ hơn. Khi virtual thread chờ ở một thao tác mà JVM có thể tháo nó khỏi carrier, carrier thread được trả về scheduler để chạy virtual thread khác.

Điều này đặc biệt hữu ích với ứng dụng có nhiều request đồng thời và thường xuyên chờ database, HTTP client, message broker hoặc I/O khác. Nó không tự làm cho một truy vấn SQL nhanh hơn, không tăng số lõi CPU và không biến một thuật toán CPU-bound thành xử lý song song miễn phí.

## 2. Platform thread, virtual thread và carrier thread

### 2.1. Platform thread

Platform thread là loại luồng Java truyền thống, được triển khai dựa trên một luồng hệ điều hành. Trong phần lớn thời gian thực thi, một platform thread chiếm một OS thread. OS thread có stack và tài nguyên hệ điều hành riêng, nên việc duy trì số lượng rất lớn platform thread có thể tốn tài nguyên.

### 2.2. Virtual thread

Virtual thread là đối tượng Thread do JVM quản lý. Nó có thể được tạo với chi phí thấp hơn platform thread và không cần một OS thread riêng trong toàn bộ vòng đời. Khi được chạy, virtual thread được mount lên một platform thread để thực thi; khi thực hiện một thao tác chờ có thể unmount, nó nhường carrier cho tác vụ khác.

### 2.3. Carrier thread

Carrier thread là platform thread mà JVM dùng để thực thi virtual thread tại một thời điểm. Một carrier có thể lần lượt chạy nhiều virtual thread. Scheduler của JVM điều phối virtual thread lên các carrier; ứng dụng không cần tự tạo hoặc quản lý carrier.

~~~text
Request A -> Virtual thread A ----\
Request B -> Virtual thread B -----+--> JVM scheduler --> Carrier platform threads
Request C -> Virtual thread C ----/          |
                                              +--> mount virtual thread
                                              +--> unmount khi chờ I/O phù hợp
                                              +--> carrier chạy tác vụ khác
~~~

Sơ đồ mô tả ý tưởng điều phối, không phải ánh xạ cố định một virtual thread vào một carrier. Một virtual thread có thể chạy trên các carrier khác nhau ở các thời điểm khác nhau.

## 3. Điều kiện Java: virtual thread cần JDK 21 trở lên

Virtual thread được hoàn thiện thành tính năng chính thức trong JDK 21 qua JEP 444. Từ JDK 21, ứng dụng có thể dùng API như:

~~~java
Thread.startVirtualThread(() -> {
    System.out.println("Running on a virtual thread");
});
~~~

Hoặc tạo một ExecutorService tạo virtual thread cho từng task:

~~~java
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> {
        callRemoteService();
        return null;
    });
}
~~~

Các ví dụ trên cần chạy bằng JDK 21 trở lên. Virtual thread không còn là preview feature trong JDK 21, do đó không cần bật cờ preview như các bản thử nghiệm trước đó.

Hãy phân biệt ba phiên bản Java:

1. **JDK dùng để build:** compiler và API mà mã nguồn được biên dịch.
2. **Java target/release:** mức bytecode và API mà build tool cho phép sử dụng.
3. **JDK chạy Tomcat:** JVM thực tế khởi động tiến trình Tomcat trong staging/production.

Một project có thể được build trên JDK 21 nhưng chạy Tomcat bằng JDK 17. Trong trường hợp đó, ứng dụng không thể sử dụng API virtual thread của Java 21. Chỉ nâng phiên bản compiler hoặc đặt target không làm runtime cũ có thêm API và khả năng của JDK mới.

Kiểm tra runtime của đúng tiến trình Tomcat, không chỉ terminal phát triển:

~~~bash
java -version
~~~

Trên máy có nhiều JDK, service manager, container image hoặc script khởi động có thể dùng một đường dẫn Java khác với lệnh java trong shell. Cần xác minh JAVA_HOME và command line của process đang chạy.

## 4. Ma trận tương thích Tomcat và JDK

Apache Tomcat bổ sung StandardVirtualThreadExecutor trong các nhánh Tomcat 9 và 10.1 từ những bản phát hành được ghi trong changelog chính thức. Tomcat 11 cũng có triển khai này trong tài liệu cấu hình hiện hành.

| Nhánh Tomcat | Bản đầu tiên có StandardVirtualThreadExecutor | JDK tối thiểu của nhánh Tomcat | JDK tối thiểu để dùng virtual thread |
|---|---:|---:|---:|
| Tomcat 9.0.x | 9.0.76 | Java 8 | Java 21 |
| Tomcat 10.1.x | 10.1.10 | Java 11 | Java 21 |
| Tomcat 11.0.x | Có trong nhánh 11.0.x | Java 17 | Java 21 |

Bảng phân biệt yêu cầu chạy Tomcat nói chung với yêu cầu của tính năng virtual thread. Ví dụ, Tomcat 10.1 có thể chạy trên JDK 11, nhưng StandardVirtualThreadExecutor yêu cầu Java 21. Cấu hình executor này trên runtime Java 11 sẽ không hoạt động.

Tại thời điểm biên soạn (28-11-2026), trang Apache Tomcat Which Version liệt kê các nhánh stable 9.0.x, 10.1.x và 11.0.x; phiên bản phát hành mới nhất được liệt kê lần lượt là 9.0.124, 10.1.62 và 11.0.29. Hãy kiểm tra lại trang phát hành trước khi nâng cấp vì bản vá và trạng thái hỗ trợ tiếp tục thay đổi.

### 4.1. Điều kiện của từng nhánh

- **Tomcat 9.0.76 trở lên:** có StandardVirtualThreadExecutor và yêu cầu Java 21 để sử dụng executor này. Tomcat 9 dùng Servlet 4.0 và namespace javax.servlet.
- **Tomcat 10.1.10 trở lên:** có StandardVirtualThreadExecutor và yêu cầu Java 21. Tomcat 10.1 dùng Servlet 6.0 và namespace jakarta.servlet.
- **Tomcat 11.0.x:** tài liệu cấu hình nhánh 11 hiện hành có StandardVirtualThreadExecutor; virtual thread vẫn cần Java 21 trở lên. Tomcat 11 dùng Servlet 6.1 và namespace jakarta.servlet.

### 4.2. Nâng Tomcat để có virtual thread có thể kéo theo migration API

Virtual thread là tính năng của JDK và executor của Tomcat, độc lập với namespace Servlet. Tuy nhiên, nếu nâng từ Tomcat 9 lên Tomcat 10.1 hoặc 11 để đáp ứng một mục tiêu khác, ứng dụng có thể cần chuyển từ javax.servlet sang jakarta.servlet và nâng framework/dependency tương ứng.

Không nên gộp migration namespace, nâng JDK, nâng Tomcat và bật virtual thread vào một thay đổi không có giai đoạn kiểm chứng. Tách từng bước sẽ giúp tìm nguyên nhân khi ứng dụng hoặc thư viện chưa tương thích.

## 5. Hai cách bật virtual thread cho request trong Tomcat

Tomcat hỗ trợ hai cách cấu hình phổ biến:

1. Dùng StandardVirtualThreadExecutor như một Executor được khai báo trong Service và gắn vào một hoặc nhiều Connector.
2. Dùng thuộc tính useVirtualThreads của Connector để yêu cầu Connector sử dụng virtual thread với executor nội bộ.

Không cấu hình cả hai cách cho cùng một Connector. Nếu Connector đã tham chiếu một Executor riêng, thuộc tính useVirtualThreads bị bỏ qua.

### 5.1. Cách A: StandardVirtualThreadExecutor dùng chung

Ví dụ cấu hình trong server.xml:

~~~xml
<Service name="Catalina">
    <Executor
        name="tomcatVirtualThreadExecutor"
        className="org.apache.catalina.core.StandardVirtualThreadExecutor"
        namePrefix="tomcat-virt-" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatVirtualThreadExecutor"
        connectionTimeout="20000" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

Trong cấu hình này:

- Executor được khai báo bên trong Service.
- Executor phải xuất hiện trước Connector tham chiếu đến nó trong server.xml.
- className phải là org.apache.catalina.core.StandardVirtualThreadExecutor.
- Connector tham chiếu executor qua thuộc tính executor.
- Một Executor có thể được dùng bởi nhiều Connector trong cùng cấu hình phù hợp.
- namePrefix giúp nhận diện virtual thread trong log, thread dump và công cụ chẩn đoán.

StandardVirtualThreadExecutor tạo một virtual thread mới cho mỗi task được giao. Tài liệu Tomcat hiện hành chỉ liệt kê namePrefix là thuộc tính cấu hình của triển khai virtual thread này. Không giả định các thuộc tính maxThreads, minSpareThreads hoặc maxIdleTime của StandardThreadExecutor cũng áp dụng cho StandardVirtualThreadExecutor.

Khi Connector gắn Executor riêng, các thuộc tính thread pool nội bộ như maxThreads và minSpareThreads không còn điều khiển executor được tham chiếu. Cần quản lý giới hạn đồng thời ở các tầng phù hợp như connection pool, semaphore, rate limit và giới hạn dịch vụ phụ thuộc.

### 5.2. Cách B: useVirtualThreads trên Connector

Với các phiên bản Tomcat có thuộc tính này trong tài liệu Connector, có thể bật virtual thread cho executor nội bộ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    useVirtualThreads="true"
    connectionTimeout="20000" />
~~~

Thuộc tính useVirtualThreads có giá trị mặc định false. Khi đặt true, Connector sử dụng virtual thread với executor nội bộ. Nếu Connector có tham chiếu tới Executor riêng, thuộc tính này bị bỏ qua.

Ưu điểm của cách này là cấu hình gọn khi chỉ cần bật virtual thread cho một Connector. Nếu muốn dùng chung executor hoặc cần quản lý tên executor tập trung trong Service, dùng StandardVirtualThreadExecutor sẽ rõ ràng hơn.

### 5.3. Chọn cách nào?

| Nhu cầu | Cách nên đánh giá |
|---|---|
| Một Connector cần virtual thread và muốn cấu hình gọn | useVirtualThreads="true" |
| Nhiều Connector cần dùng chung executor | StandardVirtualThreadExecutor |
| Cần đặt tên executor rõ ràng trong server.xml | StandardVirtualThreadExecutor |
| Cần giữ platform thread pool hiện tại | Không bật virtual thread; tiếp tục dùng StandardThreadExecutor hoặc executor đang có |
| Runtime Java thấp hơn 21 | Không bật virtual thread; nâng JDK trước |

Hãy kiểm tra tài liệu đúng phiên bản Tomcat đang cài trước khi dùng thuộc tính hoặc class. Không lấy cấu hình từ nhánh Tomcat khác rồi mặc định mọi thuộc tính đều tồn tại.

## 6. Virtual thread thay đổi cách xử lý request như thế nào?

Với Connector dùng platform thread pool, request đồng bộ thường được xử lý trên một thread của pool trong thời gian thực thi. Khi ứng dụng chờ I/O blocking, platform thread đó có thể bị giữ lại.

Với virtual thread executor, Tomcat có thể giao task xử lý request cho virtual thread. Khi mã ứng dụng thực hiện thao tác blocking mà JVM có thể unmount virtual thread, carrier thread có thể chạy tác vụ khác trong thời gian chờ.

~~~text
Platform-thread model
Request A -> platform thread A -> chờ database -> thread A vẫn bị giữ
Request B -> platform thread B -> xử lý request
Request C -> chờ thread pool nếu đã hết thread khả dụng

Virtual-thread model
Request A -> virtual thread A -> chờ database -> unmount khỏi carrier
Request B -> virtual thread B -> chạy trên carrier
Request C -> virtual thread C -> chờ hoặc chạy tùy tài nguyên
Database trả kết quả -> virtual thread A được scheduler tiếp tục
~~~

Điểm quan trọng là thao tác blocking phải được triển khai theo cách JVM có thể nhường carrier. Một số thao tác native, thư viện cũ hoặc vùng mã bị pinning có thể giữ carrier thread lâu hơn dự kiến.

## 7. Workload phù hợp và workload ít hưởng lợi

### 7.1. Workload thường hưởng lợi

Virtual thread phù hợp để thử nghiệm với ứng dụng có nhiều request đồng thời và thời gian chờ I/O lớn:

- API gọi database bằng JDBC blocking.
- API gọi dịch vụ HTTP bên ngoài bằng client blocking tương thích.
- Ứng dụng thực hiện nhiều thao tác đọc/ghi I/O.
- Tác vụ request có thời gian chờ dài nhưng dùng CPU tương đối ít.
- Ứng dụng Servlet truyền thống muốn giữ code tuần tự thay vì chuyển toàn bộ sang callback.

Trong những trường hợp này, virtual thread có thể giảm nhu cầu duy trì số lượng lớn platform thread khi request đang chờ.

### 7.2. Workload không tự nhiên nhanh hơn

Virtual thread không phải cơ chế tăng năng lực CPU. Những workload sau có thể không cải thiện đáng kể:

- Mã tính toán CPU-bound chiếm phần lớn thời gian.
- Thuật toán xử lý ảnh, mã hóa hoặc nén nặng.
- Tác vụ không có thao tác chờ và đã sử dụng hết CPU.
- Ứng dụng bị giới hạn bởi database connection pool hoặc giới hạn rate của dịch vụ ngoài.
- Thư viện blocking giữ carrier thread do native call hoặc pinning.

Nếu mỗi request cần 100 ms CPU, virtual thread không biến 8 lõi CPU thành hàng trăm lõi. Nó giúp quản lý chờ I/O hiệu quả hơn; phần tính toán vẫn cần CPU thực tế.

## 8. Virtual thread không loại bỏ giới hạn tài nguyên

Một sai lầm phổ biến là nghĩ rằng vì virtual thread rẻ nên có thể tạo không giới hạn request. Virtual thread giảm chi phí của thread, nhưng mỗi request vẫn có thể tiêu thụ:

- Bộ nhớ cho stack và đối tượng gắn với request.
- Buffer, body upload/download và dữ liệu đã giải mã.
- Kết nối database, cache, message broker hoặc dịch vụ HTTP.
- File descriptor, socket và tài nguyên hệ điều hành.
- CPU khi xử lý logic.
- Lock, semaphore và vùng tài nguyên dùng chung.

Ví dụ, nếu database chỉ cho phép 40 kết nối, việc tạo 2.000 virtual thread cùng gọi JDBC không tạo ra 2.000 kết nối database. Phần lớn request sẽ phải chờ pool, làm tăng số tác vụ tồn tại và thời gian phản hồi. Nếu retry không kiểm soát, tải có thể tăng thêm khi database đang chậm.

### 8.1. Đặt giới hạn ở đúng tầng

Khi bật virtual thread, hãy giữ hoặc thiết kế rõ các giới hạn:

| Tài nguyên | Cơ chế kiểm soát |
|---|---|
| Kết nối database | Max pool size, timeout lấy connection, query timeout |
| Dịch vụ HTTP ngoài | Connection pool, request timeout, concurrency limit, rate limit |
| Message broker | Giới hạn consumer, prefetch và số message đang xử lý |
| CPU-bound task | Executor platform thread có giới hạn, semaphore hoặc worker pool |
| Upload/file processing | Giới hạn body, số file, dung lượng, queue và dung lượng đĩa |
| Endpoint nhạy cảm | Rate limit, bulkhead, circuit breaker và admission control |

Virtual thread phù hợp với mô hình tạo một thread cho mỗi task. Điều đó không đồng nghĩa phải bỏ mọi giới hạn của ứng dụng. Hãy dùng pool cho tài nguyên có giới hạn, không dùng pool platform thread chỉ để giới hạn số virtual thread một cách máy móc.

### 8.2. Tránh dùng virtual thread như một hàng đợi không giới hạn

Nếu hệ thống nhận request nhanh hơn tốc độ xử lý của database hoặc dịch vụ ngoài, số virtual thread chờ có thể tăng rất lớn. Hãy đặt giới hạn concurrency trước khi gọi dependency, trả trạng thái quá tải có kiểm soát hoặc xếp hàng ở một thành phần có giới hạn.

## 9. Tác động đến code ứng dụng và thư viện

Tomcat chuyển task request sang virtual thread không có nghĩa toàn bộ mã ứng dụng tự động trở nên an toàn khi chạy đồng thời. Servlet specification vốn yêu cầu ứng dụng xử lý nhiều request đồng thời. Việc tăng khả năng tạo tác vụ đồng thời làm các lỗi chia sẻ trạng thái có thể xuất hiện thường xuyên hơn.

### 9.1. Kiểm tra biến dùng chung

Các đối tượng Servlet, Filter, Listener và Spring singleton thường được nhiều request sử dụng đồng thời. Không lưu dữ liệu request vào field mutable dùng chung nếu không có đồng bộ phù hợp.

Ví dụ không an toàn:

~~~java
public class ReportServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        currentUser = request.getUserPrincipal().getName();
        generateReport(currentUser);
    }
}
~~~

Hai request có thể ghi đè currentUser của nhau. Dùng biến local hoặc truyền dữ liệu qua tham số:

~~~java
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        String user = request.getUserPrincipal().getName();
        generateReport(user);
    }
}
~~~

### 9.2. ThreadLocal và InheritableThreadLocal

Virtual thread là một thread Java riêng cho task, nên ThreadLocal vẫn có thể hoạt động theo mô hình của Java. Tuy nhiên, cần rà soát:

- Không dùng ThreadLocal như kho lưu trữ vô hạn cho dữ liệu lớn.
- Không giữ connection, request hoặc tài nguyên cần đóng trong ThreadLocal mà thiếu cleanup.
- Đánh giá chi phí sao chép giá trị qua InheritableThreadLocal.
- Kiểm tra thư viện giả định thread được tái sử dụng từ pool platform thread.
- Đảm bảo context như tracing, security principal và transaction được truyền qua executor đúng cách.

Với platform thread pool, ThreadLocal có thể tồn tại qua nhiều request nếu không được dọn đúng. Với virtual thread thường tạo mới cho mỗi task, vòng đời giá trị khác đi, nhưng dữ liệu lớn vẫn tiêu tốn bộ nhớ trong suốt vòng đời virtual thread.

### 9.3. Session và dữ liệu người dùng

Hai request đồng thời của cùng một người dùng có thể cùng đọc hoặc sửa session. Virtual thread không tự tuần tự hóa thao tác trên HttpSession. Hãy bảo đảm cấu trúc dữ liệu trong session an toàn khi truy cập đồng thời và không dùng session như một vùng khóa toàn cục nếu không có thiết kế rõ ràng.

### 9.4. Thư viện blocking và native code

Một thư viện cũ có thể:

- Giữ lock trong thời gian dài.
- Thực hiện I/O qua native method.
- Dùng synchronized bao quanh thao tác chờ.
- Dựa vào giả định mỗi request có một thread pool thread cố định.

Các hành vi này có thể làm giảm lợi ích của virtual thread hoặc gây pinning. Kiểm tra tài liệu thư viện, cập nhật phiên bản và đo thực tế trước khi triển khai.

## 10. Pinning và khác biệt giữa JDK 21-23 với JDK 24+

Virtual thread chạy trên carrier thread. Trong một số tình huống, virtual thread có thể bị pin vào carrier trong lúc thực hiện thao tác blocking. Khi đó carrier không được trả về scheduler như mong đợi, làm giảm khả năng mở rộng.

### 10.1. JDK 21 đến JDK 23

Ở các phiên bản này, blocking operation bên trong synchronized block/method có thể pin virtual thread vào carrier. Blocking trong native method hoặc foreign function cũng có thể pin.

Nếu ứng dụng có nhiều đoạn synchronized bao quanh JDBC, file I/O hoặc gọi dịch vụ ngoài, cần kiểm tra kỹ trước khi bật virtual thread ở tải lớn.

### 10.2. JDK 24 trở lên

JEP 491 trong JDK 24 cải thiện cách virtual thread tương tác với synchronized method và block. Khi virtual thread bị block trong các cấu trúc synchronized thông thường, JVM có thể giải phóng carrier cho virtual thread khác. Điều này loại bỏ phần lớn trường hợp pinning do monitor.

JDK 24 không loại bỏ mọi khả năng pinning. Native code, một số tương tác với class loading hoặc các đường I/O đặc thù vẫn cần được quan sát theo JDK và thư viện thực tế.

### 10.3. Quan sát pinning

Java Flight Recorder có sự kiện jdk.VirtualThreadPinned để giúp phát hiện virtual thread bị pin trong thời gian đáng kể. Với JDK 21-23, có thể dùng tùy chọn chẩn đoán:

~~~bash
java -Djdk.tracePinnedThreads=full -jar application.jar
~~~

Tùy chọn và chi tiết sự kiện cần đối chiếu với JDK đang dùng. Trong production, ưu tiên JFR có kiểm soát để thu thập dữ liệu và phân tích thời gian pinning, thay vì bật trace quá chi tiết lâu dài gây thêm log.

## 11. Cấu hình và giới hạn khi dùng Tomcat

Virtual thread executor của Tomcat xử lý task được Connector giao cho nó. Nó không tự động chuyển mọi thread do ứng dụng tự tạo, scheduler, background job hoặc thư viện khác sang virtual thread.

Khi dùng StandardVirtualThreadExecutor, tài liệu Tomcat mô tả triển khai này tạo một virtual thread mới cho mỗi task. Nó không phải StandardThreadExecutor có một pool giới hạn số thread platform. Vì vậy, các giới hạn tài nguyên của ứng dụng và Connector vẫn cần được tính toán.

Khi dùng useVirtualThreads trên Connector, giá trị mặc định là false. Nếu Connector đã gắn một executor riêng, thuộc tính này không có hiệu lực. Hãy tránh đặt hai cơ chế cùng lúc rồi suy đoán cơ chế nào đang chạy.

Với cấu hình nhiều Connector, xác định Connector nào nhận traffic ứng dụng cần virtual thread. Một Connector không được cấu hình không tự động sử dụng executor của Connector khác trừ khi chúng cùng tham chiếu một Executor được khai báo trong Service.

## 12. Kiểm tra cấu hình sau khi bật

Không nên kết luận virtual thread đang hoạt động chỉ vì Tomcat start thành công. Hãy kiểm tra theo nhiều lớp:

1. **Runtime:** process Tomcat thực sự chạy bằng JDK 21+.
2. **Tomcat:** phiên bản có StandardVirtualThreadExecutor hoặc thuộc tính Connector tương ứng.
3. **Configuration:** Executor được đặt đúng trong Service, xuất hiện trước Connector và Connector tham chiếu đúng tên.
4. **Startup log:** không có lỗi class not found, unsupported class version hoặc lỗi khởi tạo Executor.
5. **Runtime behavior:** quan sát tên thread, JFR, thread dump hoặc MBean phù hợp.
6. **Workload:** thử tải đồng thời với dependency thật và kiểm tra tài nguyên phía sau.

Nếu dùng StandardVirtualThreadExecutor nhưng class không tồn tại, thường là Tomcat quá cũ hoặc classpath/runtime đang dùng không đúng bộ cài. Nếu báo unsupported class version, kiểm tra JDK chạy Tomcat. Nếu Tomcat chạy nhưng không thấy virtual thread, kiểm tra Connector có thực sự tham chiếu executor hoặc có đang dùng useVirtualThreads đúng chỗ không.

## 13. Ví dụ kiểm thử trước và sau khi bật virtual thread

Giả sử một API có các bước:

1. Đọc thông tin request.
2. Gọi database qua JDBC.
3. Gọi một HTTP service nội bộ.
4. Tổng hợp kết quả và trả JSON.

Tạo hai cấu hình staging tương đương:

- Cấu hình A dùng StandardThreadExecutor với platform thread.
- Cấu hình B dùng StandardVirtualThreadExecutor với JDK 21 hoặc mới hơn.

Giữ nguyên phiên bản ứng dụng, database, số instance, dữ liệu kiểm thử và giới hạn của dịch vụ ngoài. Thay đổi duy nhất là executor xử lý request.

Đo các chỉ số:

| Chỉ số | Mục đích |
|---|---|
| Throughput (request/giây) | Xác định năng lực xử lý tổng thể |
| p50, p95, p99 latency | Đánh giá trải nghiệm và đuôi độ trễ |
| CPU utilization | Xác định workload có bị giới hạn CPU |
| Heap và GC | Theo dõi lượng request/object tồn tại đồng thời |
| Số virtual thread và carrier | Hiểu mức đồng thời và scheduler |
| JDBC pool active/idle/wait | Xác định database pool có trở thành nút thắt |
| HTTP client pool và downstream latency | Xác định giới hạn dịch vụ ngoài |
| JFR pinning events | Phát hiện carrier bị giữ lâu |
| Error, timeout, rejected task | Đánh giá độ ổn định khi tải tăng |

Tăng tải theo từng nấc và giữ mỗi nấc đủ lâu để hệ thống ổn định. Không chỉ so sánh request/giây ở một thời điểm ngắn. Nếu throughput tăng nhưng p99 latency, pool wait hoặc lỗi timeout tăng mạnh, cấu hình chưa đạt mục tiêu.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tomcat báo không tìm thấy StandardVirtualThreadExecutor | Tomcat thấp hơn bản hỗ trợ hoặc runtime dùng sai bộ cài | Kiểm tra phiên bản Tomcat và class có trong catalina.jar |
| UnsupportedClassVersionError | Tomcat chạy bằng JDK thấp hơn 21 | Kiểm tra Java của service process, JAVA_HOME và startup script |
| Tomcat start nhưng vẫn dùng platform thread | Connector không tham chiếu executor, useVirtualThreads chưa bật hoặc bị executor riêng ghi đè | Đối chiếu server.xml và cấu hình thực tế của từng Connector |
| Virtual thread nhiều nhưng request chậm | Database pool, downstream, CPU hoặc rate limit bị nghẽn | Đo thời gian chờ ở dependency và giới hạn concurrency |
| CPU tăng cao sau khi bật | Workload CPU-bound hoặc số request đồng thời tăng làm backend quá tải | Profile CPU, giảm admission/concurrency và kiểm tra thuật toán |
| Carrier thread bị pin | Blocking trong synchronized trên JDK cũ, native call hoặc thư viện không tương thích | Dùng JFR và cập nhật JDK/thư viện, rút ngắn vùng lock |
| OutOfMemoryError hoặc GC pressure | Quá nhiều request tồn tại đồng thời, body/buffer/context lớn | Đặt giới hạn request, upload, queue và dependency |
| Session hoặc dữ liệu dùng chung sai lệch | Race condition trong shared mutable state | Rà soát servlet singleton, session attributes và ThreadLocal |
| Dừng Tomcat lâu | Task không kết thúc, blocking call không có timeout hoặc background task không được quản lý | Kiểm tra shutdown, timeout và vòng đời executor |

## 15. Lộ trình áp dụng production

Một kế hoạch nâng cấp có thể chia thành các bước:

1. **Kiểm kê phiên bản:** ghi nhận Tomcat, JDK runtime, framework, thư viện JDBC/HTTP client và loại Connector.
2. **Xác nhận điều kiện:** bảo đảm Tomcat có executor hỗ trợ và runtime là Java 21+.
3. **Rà soát ứng dụng:** kiểm tra synchronized, ThreadLocal, shared mutable state, native library và dependency có giới hạn.
4. **Tạo baseline:** đo tải hiện tại với platform thread, lưu throughput, p95/p99, CPU, memory và pool wait.
5. **Bật trong staging:** cấu hình một Connector hoặc một nhóm instance thử nghiệm.
6. **Kiểm thử tải và lỗi:** thử dependency chậm, database pool cạn, timeout, burst traffic và shutdown.
7. **Canary:** chỉ chuyển một phần traffic, theo dõi JFR, metrics và log.
8. **Mở rộng:** tăng tỷ lệ khi các chỉ số đạt mục tiêu.
9. **Rollback:** giữ cấu hình platform thread có thể khôi phục nhanh nếu phát sinh pinning, resource exhaustion hoặc lỗi tương thích.

Không nên đồng thời nâng JDK, đổi major Tomcat, đổi framework và bật virtual thread nếu chưa có bộ kiểm thử đủ tốt. Nếu bắt buộc thay đổi nhiều thành phần, hãy tách thành các release nhỏ và ghi rõ điều kiện quay lại.

## 16. Checklist xác định bộ phiên bản có hỗ trợ

Trước khi bật virtual thread, hãy xác nhận:

- [ ] JDK runtime của Tomcat là Java 21 trở lên.
- [ ] Tomcat 9 đang dùng ít nhất 9.0.76 nếu cần StandardVirtualThreadExecutor.
- [ ] Tomcat 10.1 đang dùng ít nhất 10.1.10 nếu cần StandardVirtualThreadExecutor.
- [ ] Tomcat 11 thuộc nhánh có StandardVirtualThreadExecutor theo tài liệu phiên bản.
- [ ] Đã kiểm tra tài liệu Connector và Executor của đúng bản Tomcat đang cài.
- [ ] Executor được khai báo đúng vị trí trong Service và trước Connector tham chiếu.
- [ ] Connector không cấu hình xung đột giữa executor riêng và useVirtualThreads.
- [ ] Ứng dụng an toàn với xử lý request đồng thời và không dựa vào thread pool reuse.
- [ ] ThreadLocal, session, lock và thư viện native đã được đánh giá.
- [ ] Database, HTTP client, message broker và dependency khác có giới hạn concurrency rõ ràng.
- [ ] Đã kiểm tra JFR/pinning và đo tải staging.
- [ ] Có canary, dashboard, tiêu chí dừng rollout và phương án rollback.

## 17. Tài liệu tham khảo chính thức

- [JEP 444 - Virtual Threads](https://openjdk.org/jeps/444): thiết kế virtual thread được hoàn thiện trong JDK 21.
- [Apache Tomcat 9 - Executor Configuration](https://tomcat.apache.org/tomcat-9.0-doc/config/executor.html): StandardVirtualThreadExecutor và yêu cầu Java 21.
- [Apache Tomcat 10.1 - Executor Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): cấu hình Executor và virtual thread implementation.
- [Apache Tomcat 11 - Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): executor trong nhánh Tomcat 11.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): thuộc tính useVirtualThreads và cách Connector tham chiếu Executor.
- [Apache Tomcat 9.0.76 Changelog](https://tomcat.apache.org/tomcat-9.0-doc/changelog.html): mốc bổ sung StandardVirtualThreadExecutor cho Tomcat 9.
- [Apache Tomcat 10.1.10 Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): mốc bổ sung StandardVirtualThreadExecutor cho Tomcat 10.1.
- [Apache Tomcat - Which Version Do I Want?](https://tomcat.apache.org/whichversion): phiên bản stable và ma trận Java được hỗ trợ.
- [JEP 491 - Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): cải thiện pinning liên quan đến synchronized trong JDK 24.

Virtual thread là một công cụ để tăng khả năng quản lý tác vụ đồng thời, đặc biệt với request chờ I/O. Để dùng trong Tomcat, phải đồng thời đáp ứng phiên bản Tomcat có executor hỗ trợ và JDK runtime từ Java 21. Sau khi bật, ứng dụng vẫn cần giới hạn database, dịch vụ ngoài, bộ nhớ và các tài nguyên hữu hạn. Hãy đo tải, quan sát pinning, kiểm tra tính an toàn đồng thời và rollout theo từng bước thay vì xem virtual thread như cách tăng tài nguyên vô hạn.
