# Thu thập chỉ số Tomcat qua JMX

Apache Tomcat không chỉ phục vụ HTTP request, quản lý Servlet/Filter và triển khai WAR. Trong vận hành production, cần quan sát tình trạng **HTTP Connector, Executor/thread pool, request processor, session manager, DataSource, classloader và JVM** để biết vì sao một dịch vụ chậm, nhiều lỗi hoặc tiêu thụ bộ nhớ bất thường. **JMX (Java Management Extensions)** là cơ chế Java cho phép Tomcat và JVM công bố trạng thái thông qua **MBean**; các công cụ quản trị hoặc giám sát có thể truy vấn những dữ liệu này.

Tuy nhiên, JMX **không phải** một hệ thống monitoring hoàn chỉnh và cũng không chỉ dành cho metrics. Một số MBean có **operation thay đổi trạng thái runtime**, vì vậy mở JMX remote không kiểm soát có thể gây rủi ro bảo mật. Khi đưa dữ liệu JMX vào Prometheus/Grafana hay hệ thống tương đương, cần hiểu đúng đơn vị, phân loại gauge/counter, xử lý counter reset, chọn lọc các MBean cần thiết và bảo vệ endpoint thu thập.

Bài học thuộc chương **Giám sát** của mô-đun Apache Tomcat, tập trung vào việc **thu thập chỉ số Tomcat qua JMX** từ nguyên lý đến cấu hình, kiểm chứng, lập dashboard, cảnh báo và xử lý sự cố thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `MBean`, `MBeanServer`, `ObjectName`, attribute và operation.
2. Phân biệt JMX của JVM với các MBean container của Tomcat.
3. Tìm ThreadPool, GlobalRequestProcessor, Manager, Executor và JDBC pool MBeans.
4. Xác định số worker đang bận, throughput, error count, session count và heap/GC metrics.
5. Phân biệt **gauge** với **counter tích lũy**, tính rate theo thời gian.
6. Dùng JConsole và JMX API để xác minh MBean thực có.
7. Thiết lập JMX Exporter Java agent và kết nối hệ thống thu thập metrics.
8. Phân biệt local JMX với remote JMX RMI và bảo vệ các cổng quản trị.
9. Thiết kế dashboard/cảnh báo theo instance, Connector, Context và version.
10. Troubleshoot exporter thiếu metrics, connection error, metric reset và cardinality cao.

## 2. JMX gồm những thành phần nào?

**MBean** là đối tượng quản lý được đăng ký trên một `MBeanServer` trong JVM. Mỗi MBean có một định danh `ObjectName`, gồm **domain** và các thuộc tính khóa.

```text
ObjectName: Catalina:type=ThreadPool,name="http-nio-8080"

domain = Catalina
type   = ThreadPool
name   = http-nio-8080
```

Các khái niệm quan trọng:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| `MBean` | Thành phần công bố dữ liệu/quản trị | Tomcat HTTP ThreadPool |
| `MBeanServer` | Nơi đăng ký, liệt kê và phục vụ MBeans | Platform MBeanServer |
| `ObjectName` | Định danh MBean | `java.lang:type=Memory` |
| `Attribute` | Giá trị đọc hoặc đôi khi ghi được | `currentThreadsBusy` |
| `Operation` | Hành động có thể được gọi | Operation của MBean quản trị |
| JMX client | Công cụ truy vấn MBean | JConsole, VisualVM, exporter |
| Monitoring backend | Lưu lịch sử và chạy truy vấn/cảnh báo | Prometheus, hệ TSDB khác |

**Đọc metrics** và **có quyền gọi operations** không phải cùng một mức quyền. Một account monitor nên được giới hạn đọc các thông tin cần thiết, không có quyền tùy ý gọi các thao tác ảnh hưởng deployment/runtime.

## 3. JMX là nguồn dữ liệu, không phải dashboard

```mermaid
flowchart LR
    T[Tomcat JVM] --> M[JVM và Catalina MBeans]
    M --> E[JMX Exporter / Agent]
    E -->|Scrape từ mạng tin cậy| P[Prometheus / Collector]
    P --> G[Grafana Dashboard]
    P --> A[Alerting]
    B[Business application metrics] --> P
    N[Reverse proxy / DB metrics] --> P
```

Chu trình thông thường:

1. Tomcat/JVM cập nhật MBean attributes khi xử lý request.
2. Agent/exporter đọc attribute theo một chu kỳ.
3. Collector nhận dữ liệu và lưu thành time series.
4. Dashboard hiển thị throughput, saturation, memory và session.
5. Alerting phát hiện tình trạng kéo dài vượt ngưỡng SLO.
6. Kỹ sư đối chiếu JMX với proxy, application tracing, log và database để tìm nguyên nhân.

Một biểu đồ JMX đơn lẻ thường **không giải thích trọn vẹn lỗi nghiệp vụ**. Ví dụ `requestCount` không cho biết một đơn hàng đã thanh toán thành công hay chưa.

## 4. JVM MBeans và Tomcat MBeans

Các MBean **chuẩn JVM** thường nằm trong `java.lang`:

- `java.lang:type=Memory`: heap, non-heap.
- `java.lang:type=Threading`: thread count, peak threads.
- `java.lang:type=GarbageCollector,name=*`: số lần/thời gian GC theo collector.
- `java.lang:type=MemoryPool,name=*`: từng vùng heap/non-heap.
- `java.lang:type=ClassLoading`: class được nạp/gỡ.
- `java.lang:type=Runtime`: uptime/start time và thông tin runtime.
- `java.lang:type=OperatingSystem`: các thuộc tính chuẩn, với một số phần mở rộng tùy JDK.

Các MBean **Tomcat** thường có domain mặc định `Catalina`:

- `Catalina:type=ThreadPool,*`: mức sử dụng thread pool của Connector.
- `Catalina:type=GlobalRequestProcessor,*`: request, error, bytes, processing time.
- `Catalina:type=Manager,*`: thống kê HttpSession theo Context.
- `Catalina:type=Executor,*`: Executor dùng chung nếu được tạo/đăng ký.
- Các MBean về Context, Host, Connector, DataSource/JDBC pool tùy implementation.

Domain có thể thay đổi khi Tomcat Service/Engine được đặt tên khác hoặc MBean registration được tùy chỉnh. Dùng wildcard/query MBean thực tế trước khi viết dashboard cố định.

## 5. Tìm MBean theo ObjectName thay vì đoán tên

ObjectName là một **định danh runtime**, không phải một chuỗi luôn giống nhau ở mọi hệ thống. Ví dụ Connector HTTP có thể được gọi `http-nio-8080`, trong khi HTTPS hoặc Connector ràng buộc IP sẽ có tên khác. GC cũng có tên khác giữa JDK/algorithm.

Bắt đầu từ các pattern:

```text
java.lang:type=Memory
java.lang:type=Threading
java.lang:type=GarbageCollector,name=*
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Manager,*
Catalina:type=Executor,*
```

Cách tiếp cận:

1. Kết nối vào **đúng JVM/node**.
2. Liệt kê domain và những MBeans đã đăng ký.
3. Lọc theo `ThreadPool`, `GlobalRequestProcessor`, `Manager`.
4. Đọc danh sách attribute và đơn vị thực tế.
5. Kiểm tra `ObjectName` thay đổi khi đổi Connector, Host hoặc WAR version.
6. Chỉ sau đó tạo rule exporter và dashboard.

Nếu dashboard không thấy `Catalina:type=ThreadPool,name="http-nio-8080"`, đừng kết luận Tomcat không có thread pool: có thể Connector tên khác hoặc đang dùng shared Executor.

## 6. ThreadPool: đo trạng thái xử lý request

Một số attribute thường gặp ở MBean ThreadPool của Tomcat:

| Attribute | Ý nghĩa |
|---|---|
| `currentThreadCount` | Số thread đang tồn tại theo pool hiện tại |
| `currentThreadsBusy` | Số thread đang bận xử lý |
| `maxThreads` | Giới hạn thread cấu hình ở pool/Connector phù hợp |

Ví dụ dữ liệu trong một thời điểm:

```text
Catalina:type=ThreadPool,name="http-nio-8080"

currentThreadCount = 80
currentThreadsBusy = 72
maxThreads         = 100

busy ratio = 72 / 100 = 72%
```

Đây là **một snapshot**, không phải 72 request/s. Để biết request bị nghẽn hay không cần xem cả request latency, thread dumps, backlog, CPU và upstream dependency.

**Đặc biệt:** khi Connector trỏ đến một **shared Executor**, số thread được dùng/chỉ số giới hạn có thể thuộc Executor chứ không phải một Connector đơn lẻ. Với một số mô hình concurrency/JDK mới, ý nghĩa “busy worker threads” cũng có thể khác. Phải xác minh bằng MBean thực và cấu hình Connector/Executor tương ứng.

Không tăng `maxThreads` chỉ vì thấy busy ratio cao: nếu mọi thread đang chờ database, tăng thread sẽ đẩy thêm áp lực lên DB.

## 7. GlobalRequestProcessor: lưu lượng và lỗi tổng hợp

MBean `GlobalRequestProcessor` của Tomcat thường có các chỉ số:

- `requestCount`: số request đã được xử lý/thống kê.
- `errorCount`: số lỗi theo semantics của Tomcat/processor.
- `bytesReceived` và `bytesSent`: dữ liệu nhận/gửi được thống kê.
- `processingTime`: tổng thời gian xử lý tích lũy.
- `maxTime`: request processing time lớn nhất được ghi nhận.

Ví dụ:

```text
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"

requestCount   = 120000
errorCount     = 650
bytesSent      = 480000000
processingTime = 9600000
```

Đây thường là các **counter tích lũy từ lúc processor bắt đầu**. Chúng không trực tiếp biểu diễn “request trong một phút”.

`errorCount` **không được mặc nhiên xem là số HTTP 5xx**: cách đếm và ý nghĩa lỗi có thể phụ thuộc phiên bản Tomcat. Muốn HTTP 2xx/4xx/5xx tách biệt, thu thêm metrics từ access log, application hoặc reverse proxy.

`maxTime` **không phải p99 latency**. `processingTime / requestCount` chỉ cho trung bình theo phạm vi và đơn vị tương ứng.

## 8. HttpSession metrics từ Manager MBean

MBean `Catalina:type=Manager,*` thường mô tả tình trạng quản lý session của một Context.

| Attribute có thể gặp | Ý nghĩa |
|---|---|
| `activeSessions` | Số HttpSession còn hoạt động trong Manager đó |
| `sessionCounter` | Số session đã tạo được thống kê từ thời điểm phù hợp |
| `expiredSessions` | Session hết hạn/được ghi nhận là expired |
| `maxActive` | Đỉnh session active hoặc thống kê tương tự, tùy version |
| `rejectedSessions` | Session bị từ chối khi chạm chính sách giới hạn nếu hỗ trợ |

Điểm cần nhớ:

1. **Active session không đồng nghĩa authenticated user**.
2. Một người dùng có thể mở nhiều browser/device và nhiều session.
3. Một session vẫn tồn tại sau khi tab đóng cho đến khi timeout hoặc invalidate.
4. Parallel deployment `app##version.war` có thể tạo **Manager riêng theo version**.
5. Cluster/replication đòi hỏi hiểu session count thuộc node hay đã được đồng bộ.
6. Reload/redeploy có thể làm Manager và counter khởi tạo lại.

Để đếm user đăng nhập thật, nên instrument ở tầng authentication/domain; `activeSessions` chủ yếu trả lời câu hỏi về tải và trạng thái Session Manager.

## 9. JVM HeapMemoryUsage và non-heap

MBean `java.lang:type=Memory` cung cấp những compound attributes như `HeapMemoryUsage`, `NonHeapMemoryUsage`. Một value thường chứa các trường:

| Field | Nghĩa |
|---|---|
| `used` | Dung lượng đang được sử dụng theo JVM |
| `committed` | Dung lượng đã cam kết cho JVM |
| `max` | Giới hạn tối đa nếu biết, có thể là `-1` |
| `init` | Dung lượng ban đầu nếu biết |

Ví dụ:

```text
HeapMemoryUsage:
  used      = 1,073,741,824 bytes
  committed = 2,147,483,648 bytes
  max       = 4,294,967,296 bytes
```

Tỷ lệ heap `used/max` trong ví dụ là 25%, nhưng điều đó **không bảo đảm tiến trình còn 75% tài nguyên tự do**. Direct buffers, thread stacks, Metaspace, native allocations, code cache và container memory limit không nhất thiết được phản ánh đầy đủ trong heap.

Giá trị heap `used` dao động theo chu kỳ GC. Khi điều tra memory leak, xem **heap sau GC qua nhiều chu kỳ**, promotion rate, GC time, allocation pressure và tình trạng classloader sau WAR redeploy.

## 10. GC metrics: số lần và thời gian dọn bộ nhớ

MBeans `java.lang:type=GarbageCollector,name=*` thường công bố:

- `CollectionCount`: số lần collection mà collector đã thống kê.
- `CollectionTime`: thời gian collection tích lũy, thường tính bằng **mili giây** theo Java API.

Ví dụ:

```text
java.lang:type=GarbageCollector,name=G1 Young Generation
CollectionCount = 1520
CollectionTime  = 23500
```

Để theo dõi, nên tính **chênh lệch** theo thời gian:

```text
GC collections/sec = delta(CollectionCount) / delta(seconds)
GC time/sec        = delta(CollectionTime in seconds) / delta(seconds)
```

Với GC hiện đại có concurrent phases, `CollectionTime` không phải lúc nào cũng tương đương stop-the-world pause time. Phân tích p95/p99 GC pause cần **GC logging/JFR** hoặc một nguồn telemetry chuyên biệt.

## 11. JVM Threading và ClassLoading

JVM Threading MBean (`java.lang:type=Threading`) thường có:

- `ThreadCount`: live thread count trên JVM.
- `PeakThreadCount`: đỉnh live threads.
- `DaemonThreadCount`: daemon threads.
- Thread info/dump operations theo quyền được cấp.

JVM ClassLoading MBean (`java.lang:type=ClassLoading`) thường có:

- `LoadedClassCount`.
- `TotalLoadedClassCount`.
- `UnloadedClassCount`.

Chỉ số này hữu ích khi Servlet container chạy nhiều Context, Listener, Executor và Webapp ClassLoader. Nếu sau nhiều lần redeploy, thread count và Metaspace tăng liên tục, cần điều tra khả năng **classloader/thread leak**.

Một chỉ số `LoadedClassCount` tăng trong giai đoạn warm-up **không chứng minh leak**. Cần đối chiếu lifecycle Context, GC, thread dump và heap/class histogram khi có quyền truy cập.

## 12. JDBC pool và Executor MBeans

Tomcat có thể dùng pool của **Tomcat JDBC Pool**, **Tomcat DBCP 2** hoặc pool thuộc framework như **HikariCP**. MBean ObjectName, thuộc tính và cách bật metrics **không giống nhau**.

Những dữ liệu cần thu nếu implementation cung cấp:

- Active connections đang được borrow.
- Idle connections có thể tái sử dụng.
- Pending/waiting requests chờ pool.
- Pool maximum/current size.
- Connection creation/validation failures.
- Borrow timeout hoặc acquisition latency.
- Số connection bị nghi leak/abandoned nếu có cơ chế tương ứng.

Với Tomcat JDBC Pool, một số tính năng JMX có thể được bật bằng cấu hình như `jmxEnabled` theo implementation. Với HikariCP, JMX/metrics cần được kích hoạt theo cơ chế của Hikari/framework. Đừng viết rule exporter theo tên DBCP rồi gắn cho Hikari và cho rằng thiếu metric nghĩa là pool không hoạt động.

Nếu đang dùng shared Executor, cần thu metrics của Executor thay vì chỉ gắn mọi alert lên ThreadPool MBean của một Connector.

## 13. Đọc trực tiếp MBean bằng JConsole

**JConsole** là công cụ JDK có thể xem local/remote JMX khi quyền truy cập cho phép.

Bài lab quan sát local:

1. Dựng Tomcat staging và deploy một WAR nhỏ có health endpoint.
2. Chạy `jconsole` từ máy có JDK/GUI và quyền attach tới JVM.
3. Chọn **đúng Tomcat Java process**.
4. Mở tab **MBeans**.
5. Duyệt `java.lang → Memory` và `GarbageCollector`.
6. Duyệt domain `Catalina` để tìm `ThreadPool`, `GlobalRequestProcessor`, `Manager`.
7. Ghi lại ObjectName, attribute type và đơn vị hiển thị.
8. Gửi vài request HTTP hợp lệ tới Tomcat staging.
9. Kiểm tra `requestCount` và `currentThreadsBusy` thay đổi phù hợp.
10. Đóng JConsole, không để remote management port mở ngoài nhu cầu.

JConsole thích hợp **debug tương tác**; nó không lưu time series dài hạn hoặc thay thế hệ thống cảnh báo tự động.

## 14. Đọc MBean từ Java trong cùng JVM

Có thể dùng Java Management API để kiểm tra MBean đã được Tomcat đăng ký trong **chính JVM**:

```java
import java.lang.management.ManagementFactory;
import java.util.Set;
import javax.management.MBeanServer;
import javax.management.ObjectName;

public final class TomcatMBeanInspector {
    public static void inspect() throws Exception {
        MBeanServer mbs = ManagementFactory.getPlatformMBeanServer();

        Set<ObjectName> names = mbs.queryNames(
                new ObjectName("Catalina:type=ThreadPool,*"), null);

        for (ObjectName name : names) {
            Object busy = mbs.getAttribute(name, "currentThreadsBusy");
            System.out.println(name + " busy=" + busy);
        }
    }
}
```

Code này phải chạy trong cùng JVM có MBeans Tomcat để nhìn thấy chúng. Nếu chạy ứng dụng Java riêng trên laptop, `getPlatformMBeanServer()` chỉ trỏ tới platform MBeanServer của **JVM laptop**, không tự kết nối tới Tomcat từ xa.

Trong production:

- Không mở Servlet cho phép user nhập tùy ý `ObjectName` hoặc gọi JMX operation.
- Không query mọi MBean mỗi lần có HTTP request.
- Xử lý `InstanceNotFoundException`/`AttributeNotFoundException` nếu MBean biến mất khi redeploy.
- Không in secret-bearing attributes, JDBC URL chứa credential hoặc dữ liệu người dùng.
- Định kỳ đọc những attribute cần thiết; giới hạn overhead.

## 15. Gauge khác counter như thế nào?

| Metric | Phân loại thường gặp | Cách hiển thị |
|---|---|---|
| `currentThreadsBusy` | Gauge | Giá trị hiện tại, có thể lên/xuống |
| `currentThreadCount` | Gauge | Giá trị tại lúc scrape |
| `activeSessions` | Gauge | Số session hiện hành |
| `HeapMemoryUsage.used` | Gauge | Byte tại lúc scrape |
| `requestCount` | Counter | Tính tăng trưởng/rate |
| `errorCount` | Counter | Tính số lỗi tăng thêm/rate |
| `bytesSent` | Counter | Byte/s qua delta |
| `CollectionCount` | Counter | Events/s qua delta |
| `CollectionTime` | Counter | Thời gian GC tăng thêm |
| `maxTime` | Đỉnh/maximum theo lifecycle | Không phải latency percentile |

Ví dụ `requestCount`:

```text
10:00:00  requestCount = 10000
10:00:30  requestCount = 10900

delta = 900 requests
rate = 900 / 30 = 30 requests/second
```

Khi JVM/Connector restart, counter có thể trở về 0. **Không tính raw delta âm** và coi đó là traffic âm; hệ monitoring cần xử lý counter reset (ví dụ `rate()`/`increase()` trong Prometheus khi mapping counter đúng).

## 16. Tính average processing time, không nhầm p99

Từ GlobalRequestProcessor có thể ước lượng mức xử lý trung bình theo cửa sổ:

```text
average_processing_time =
    increase(processingTime) / increase(requestCount)
```

Nếu `processingTime` dùng **mili giây** trong implementation đang chạy, kết quả là ms/request. Cần xác minh đơn vị qua MBean/phiên bản rồi đổi sang giây khi cần.

**Average không phải p95/p99.** Một nhóm request 5 giây có thể bị che bởi nhiều request 5 ms. JMX GlobalRequestProcessor không tự cho histogram latency theo từng path. Hãy kết hợp Servlet/filter/framework metrics, ingress/NGINX response time, distributed tracing hoặc application timer/histogram.

Cần tách latency trước Tomcat (proxy queue), tại Tomcat (thread waiting/processing), trong DB, gọi downstream và gửi response tới client. Một giá trị container tổng hợp không giải thích tất cả.

## 17. JMX local và remote JMX RMI

Có hai cách truy cập:

**Local:** công cụ cùng host hoặc cùng JVM truy cập management interfaces nếu JDK/OS policy cho phép. Không cần mở cổng quản trị trên Internet.

**Remote JMX RMI:** JVM có thể mở RMI registry port và RMI server port. Client kết nối registry, sau đó dùng endpoint RMI do registry trả về. Nếu `java.rmi.server.hostname` hoặc RMI server port không reachable qua firewall/NAT, có thể thấy **registry kết nối được nhưng client vẫn timeout**.

Các thuộc tính JDK phổ biến:

| JVM property | Ý nghĩa |
|---|---|
| `com.sun.management.jmxremote.port` | Cổng management registry |
| `com.sun.management.jmxremote.rmi.port` | Cổng RMI server được cố định |
| `java.rmi.server.hostname` | Host/IP mà RMI client phải truy cập |
| `com.sun.management.jmxremote.authenticate` | Bật/tắt xác thực |
| `com.sun.management.jmxremote.ssl` | Bảo vệ TLS theo JDK management agent |
| `com.sun.management.jmxremote.password.file` | Credential file nếu dùng built-in auth |
| `com.sun.management.jmxremote.access.file` | Quy tắc quyền đọc/ghi nếu dùng built-in auth |

Remote JMX có thể lộ MBeans nhạy cảm và cho phép operations thay đổi runtime. **Không bật remote JMX không xác thực và không mã hóa trên interface public**.

## 18. JMX RMI: hạn chế an toàn theo từng môi trường

Cách an toàn nhất khi mục tiêu chỉ là metrics thường là **Java agent/exporter chạy trong cùng JVM**, không mở RMI. Nếu cần remote JMX vì tooling đặc thù:

1. Đặt JMX chỉ trong network quản trị hoặc qua bastion.
2. Cố định registry port, RMI server port và hostname phù hợp.
3. Bật authentication và phân quyền read-only cho monitoring.
4. Bật TLS/kênh bảo mật có xác minh danh tính theo policy.
5. Giới hạn source IP bằng firewall/NetworkPolicy.
6. Bảo vệ file password/access theo yêu cầu JDK.
7. Không đặt password trong URL, CLI args, Git hoặc log.
8. Kiểm tra thực tế từ vị trí client vì NAT/container có thể làm RMI hostname sai.
9. Thu hồi quyền và tắt listener khi không cần.
10. Giám sát access attempts bất thường.

**JMX access không phải quyền đọc vô hại.** Phân quyền phải hạn chế thao tác gọi operations chứ không chỉ bảo vệ socket.

## 19. Ví dụ JMX RMI chỉ dành cho lab cá nhân

Sau đây là một cấu hình **không an toàn nếu mở rộng mạng**, chỉ dùng trên máy lab cô lập; vô hiệu xác thực/TLS để đơn giản việc quan sát. Không sử dụng trên staging chung hay production:

```bash
# Ví dụ setenv.sh trong lab cô lập, không dùng ở production.
CATALINA_OPTS="$CATALINA_OPTS \
  -Dcom.sun.management.jmxremote \
  -Dcom.sun.management.jmxremote.port=9010 \
  -Dcom.sun.management.jmxremote.rmi.port=9011 \
  -Dcom.sun.management.jmxremote.host=127.0.0.1 \
  -Djava.rmi.server.hostname=127.0.0.1 \
  -Dcom.sun.management.jmxremote.authenticate=false \
  -Dcom.sun.management.jmxremote.ssl=false"
export CATALINA_OPTS
```

Ví dụ đặt registry cổng `9010` và RMI server cổng `9011`, đồng thời cấu hình loopback. Hành vi bind address và khả năng truy cập có thể phụ thuộc JDK; cần xác minh listener thực tế và không publish các cổng đó.

Một JMX service URL tiêu biểu:

```text
service:jmx:rmi:///jndi/rmi://127.0.0.1:9010/jmxrmi
```

Nếu được cấp quyền dùng SSH tunnel tới máy lab, đôi khi cần forward **cả hai port**:

```bash
ssh -L 9010:127.0.0.1:9010 \
    -L 9011:127.0.0.1:9011 \
    ops@tomcat-lab.internal
```

Sau lab, xóa cấu hình tắt auth/TLS. Production cần chính sách riêng với xác thực, TLS, truststore và quyền truy cập phù hợp. Không chữa lỗi JMX remote bằng cách mở firewall ra mọi nguồn.

## 20. Java agent JMX Exporter: mô hình thu thập dễ vận hành

**Prometheus JMX Exporter Java agent** có thể đọc MBeans từ trong cùng Tomcat JVM và xuất số liệu dưới dạng endpoint HTTP `/metrics`. Nhờ vậy không cần bật remote RMI connector chỉ để thu metrics.

```mermaid
flowchart LR
    T[Tomcat JVM / MBeanServer] --> J[JMX Exporter Java Agent]
    J -->|127.0.0.1:9404| S[Local Collector / Sidecar]
    S --> P[Prometheus]
    P --> G[Dashboard / Alert]
```

Ví dụ `setenv.sh` **chỉ dành cho môi trường mà exporter JAR và YAML đã được cài đặt đúng**:

```bash
# Appends Java agent options to Tomcat JVM startup configuration.
CATALINA_OPTS="$CATALINA_OPTS -javaagent:/opt/tomcat/agents/jmx_prometheus_javaagent.jar=127.0.0.1:9404:/etc/tomcat/jmx-exporter.yml"
export CATALINA_OPTS
```

Cú pháp agent argument, cách bind hostname và YAML schema **cần xác minh theo phiên bản JMX Exporter được pin**. Không dùng tên JAR/path này như thể file đã có sẵn. Nếu service chạy bằng Windows `setenv.bat`, cần dùng cú pháp tương ứng của Windows thay vì copy shell script Linux.

Cổng `9404` trong ví dụ là **HTTP không tự có TLS/auth**; chỉ bind loopback và cho local collector truy cập, hoặc bảo vệ bằng sidecar/TLS proxy/network policy nếu cần thu từ xa.

## 21. Chọn lọc MBeans trong cấu hình exporter

Một ví dụ YAML **minh họa phạm vi MBean cần thu**, chưa phải rules chuyển tên metric hoàn chỉnh cho mọi Tomcat/JMX Exporter version:

```yaml
startDelaySeconds: 5
lowercaseOutputName: true
lowercaseOutputLabelNames: true

includeObjectNames:
  - "Catalina:type=ThreadPool,*"
  - "Catalina:type=GlobalRequestProcessor,*"
  - "Catalina:type=Manager,*"
  - "java.lang:type=Memory"
  - "java.lang:type=Threading"
  - "java.lang:type=GarbageCollector,*"
```

Một số phiên bản exporter dùng tên property cũ hoặc quy tắc filter khác; xem schema đúng phiên bản. Tùy cách mapping, cần thêm `rules` để chuyển attribute sang tên metrics ổn định, labels và units mong muốn.

Quy tắc thiết kế:

- Chỉ xuất những MBean/attribute cần thiết.
- Tên metric thể hiện đơn vị, ví dụ `_bytes`, `_seconds` hoặc `_total` khi đúng.
- Phân biệt gauge/counter trong exporter mapping.
- Dùng labels `instance`, `connector`, `context` có số giá trị kiểm soát.
- Không xuất user ID, session ID, query string hoặc SQL thành label.
- Kiểm tra exporter **thực sự match MBean đang tồn tại**, không chỉ parse YAML thành công.
- Xem xét overhead khi số MBean/Context tăng sau parallel deployment.

## 22. Kiểm tra exporter trên loopback

Sau khi cài agent và khởi động Tomcat staging:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:9404/metrics
```

Cần xác minh:

1. Endpoint trả dữ liệu định dạng metrics, không chỉ mã HTTP 200.
2. Có JVM metrics như memory hoặc threads.
3. Có Catalina metrics cho **Connector đang chạy**.
4. Các giá trị thực sự thay đổi khi gửi request hợp lệ.
5. Không có exporter mapping errors trong startup log.
6. Số sample và kích thước response không bất thường.
7. Metric names/labels/units phù hợp policy của monitoring backend.
8. Endpoint không thể truy cập từ nơi ngoài trust boundary.

Nếu `/metrics` có dữ liệu JVM nhưng không có ThreadPool, nguyên nhân có thể là regex/rule không khớp, domain không phải `Catalina` hoặc exporter chưa lấy đúng instance. Hãy query wildcard MBean trước, không tự đoán “Tomcat không hỗ trợ JMX”.

## 23. Prometheus scrape cho collector cùng host

Ví dụ **chỉ đúng nếu Prometheus/collector chạy trong cùng network namespace** với exporter đang bind loopback:

```yaml
scrape_configs:
  - job_name: "tomcat-jmx"
    metrics_path: "/metrics"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "127.0.0.1:9404"
        labels:
          service: "tomcat"
          environment: "staging"
```

Nếu collector ở **một máy/container khác**, `127.0.0.1` chỉ là loopback của collector, không phải của Tomcat. Khi đó cần một local agent/sidecar thực hiện thu và chuyển tiếp, hoặc một endpoint exporter được bảo vệ đúng network policy/TLS/auth proxy.

Không scrape qua một hostname load balancer ngẫu nhiên trỏ tới nhiều Tomcat instances. Mỗi lần có thể đến **một JVM khác**, khiến counter reset giả hoặc gauge biến thiên không phải do tải thực.

Thu **mỗi JVM/node** như một target, sau đó aggregate và gắn labels ở monitoring backend.

## 24. Labels và cardinality: nhiều Context chưa phải vấn đề lớn nhất

Labels hữu ích:

| Label | Ví dụ | Ý nghĩa |
|---|---|---|
| `environment` | `production` | Phân tách môi trường |
| `cluster` | `orders-apac` | Gom các node cùng cluster |
| `instance` | Node/pod identity | Phân biệt JVM |
| `connector` | `http-nio-8080` | Phân biệt HTTP/HTTPS listeners |
| `context` | `/orders` | Session/Context-level metrics |
| `version` | Build ID nếu cần | Quan sát parallel deployment |
| `pool` | `jdbc/Orders` | Connection pool |

Labels cần tránh:

- `JSESSIONID`, user ID/email, access token.
- Full request URL có ID hoặc query.
- Tên file upload tùy người dùng.
- Raw SQL, stack trace, client IP per request.
- Arbitrary JMX ObjectName với giá trị động không kiểm soát.

Một exporter xuất quá nhiều MBeans hoặc gắn label động có thể tạo hàng triệu time series khi số Context/requests tăng, làm Prometheus chậm hoặc tốn storage. **Filter và kiểm soát labels là một biện pháp vận hành, đồng thời bảo vệ dữ liệu.**

## 25. Counter reset và cách suy luận qua time series

Một sample `requestCount=120000` không phải “120000 req/s”. Ví dụ:

```text
T0: 10:00:00, requestCount = 10000
T1: 10:00:30, requestCount = 10900

delta = 900 requests
rate  = 900 / 30 = 30 req/s
```

Khi JVM restart, `requestCount` có thể về 0. Trong Prometheus, nếu exporter mapping đúng thành **counter**, các hàm như `rate()`/`increase()` xử lý reset theo time series. Không dùng hiệu số raw tạo ra số âm rồi diễn giải thành traffic giảm.

Một số MBean/counter còn reset khi **Context** bị reload hoặc khi Connector được re-register, không chỉ khi JVM restart. Nếu Tomcat đang parallel deploy nhiều WAR versions, hãy giữ dimension riêng phù hợp và quan sát lifecycle của từng Manager MBean.

## 26. Dashboard nên trả lời bốn câu hỏi

**Traffic:** requests/s, bytes/s, error growth theo Connector/node là bao nhiêu?

**Saturation:** `currentThreadsBusy` gần mức tối đa không? Shared Executor có đầy không? JDBC pool có waiters không?

**Latency:** average processing time từ JMX có tăng không? p95/p99 từ app/proxy tăng cùng thời điểm không?

**Availability/errors:** Tomcat instance còn scrape được không? Session Manager có thay đổi đột ngột? DB connection acquisition timeout, proxy 502/503/504 hoặc JVM OOMKill có xảy ra không?

Một dashboard thực tế nên kết hợp:

1. Tomcat request/error/bytes rates theo instance.
2. ThreadPool/Executor busy và queue nếu có.
3. Heap/non-heap, GC time/event rates, JVM ThreadCount.
4. JDBC pool active/idle/pending và borrow latency.
5. Active HttpSessions theo Context/version.
6. 5xx, p95/p99 và backend connection errors tại proxy.
7. DB active sessions/lock wait/query latency.
8. Restart/deployment version và scrape health.

Chỉ quan sát heap mà không đo request/DB/Connector thường không đủ để chẩn đoán production.

## 27. Alert: tránh cảnh báo từ một tín hiệu đơn lẻ

| Tình huống | Điều kiện minh họa | Cần đối chiếu |
|---|---|---|
| Exporter down | Scrape fail nhiều chu kỳ | Tomcat down hay exporter/network lỗi? |
| Thread saturation | Busy ratio trên 85% trong 5 phút | Đúng Executor? Latency/queue? |
| JDBC pool exhausted | Active=max + waiters tăng | DB lock/SQL latency/leak |
| Error growth | `rate(errorCount)` tăng bất thường | HTTP status logs và app errors |
| Traffic collapse | Tomcat request rate giảm, LB vẫn nhận traffic | Proxy route, node down, drop/queue |
| GC pressure | GC overhead tăng, heap sau GC cao | Memory leak hay burst/load? |
| Session anomaly | ActiveSessions giảm mạnh hoặc tăng bất thường | Redeploy, timeout, login load |
| Restart anomaly | Uptime reset ngoài maintenance window | Crash, OOM, config update |
| Missing MBean | ThreadPool/Manager metric biến mất | Context/Connector changed? |

**85% trong 5 phút** là ví dụ, không phải giá trị chuẩn của Tomcat. Alert phải dựa trên SLO, baseline và nhiều tín hiệu. Với shared Executor, mẫu số `maxThreads` của Connector có thể không phản ánh đúng capacity.

Sự kiện `GlobalRequestProcessor.errorCount` không nên bị gắn nhãn “HTTP 5xx” nếu chưa xác minh semantics ở version đang chạy.

## 28. Ví dụ điều tra p99 latency tăng

Giả sử dashboard cho thấy:

```text
Request rate      200 req/s
Busy threads      195 / 200
HTTP p95          2.5 s (từ proxy/app metrics)
Heap used         ổn định
JDBC active       16 / 16
JDBC waiters      tăng
Database lock     tăng
```

Giả thuyết: request threads đang chờ DB connection hoặc SQL lock, khiến Connector bận và tail latency tăng.

Nhưng trước khi sửa:

1. Kiểm tra timeline deploy và SQL migration.
2. Xem thread dump trong cửa sổ sự cố.
3. Đo JDBC acquire latency và transaction duration.
4. Kiểm tra DB active queries, lock và CPU.
5. Đối chiếu trace chậm của endpoint thật.
6. Kiểm tra ứng dụng có giữ connection qua external API call không.
7. Thử fix trên staging và có rollout/rollback.

Tăng `maxThreads` ngay có thể chỉ đẩy thêm yêu cầu tới database đang quá tải. JMX hỗ trợ **thu hẹp giả thuyết**, không thay thế điều tra hệ thống.

## 29. JMX không tự cung cấp mọi SLO

Các nhu cầu sau thường cần nguồn dữ liệu khác:

| Yêu cầu | Vì sao JMX container chưa đủ | Nguồn bổ sung |
|---|---|---|
| p95/p99 latency theo REST route | Không có histogram per route mặc định | Servlet/framework metrics, proxy histogram |
| Tỷ lệ HTTP 5xx chính xác | `errorCount` có semantics riêng | Access log, proxy/app metrics |
| Business success rate | Tomcat không hiểu đơn hàng/thanh toán | Application metrics |
| DB SQL lock reason | Pool chỉ thấy acquire/active | Database telemetry |
| Request trace cross services | JMX là snapshot/aggregate | Distributed tracing |
| Client real-world latency | Tomcat không đo đầy đủ DNS/TLS/client network | RUM, synthetic checks |
| Số user đã xác thực | ActiveSessions không phản ánh hoàn toàn auth | Auth/business metrics |

Sử dụng JMX như **nền tảng quan sát container**, kết hợp với telemetry nghiệp vụ và hạ tầng.

## 30. Scrape interval, chi phí và retention

Một thời gian scrape khởi đầu cho nhiều workload có thể là **15–30 giây**, sau đó điều chỉnh theo SLO. Giá trị này không phải mặc định bắt buộc.

Cần cân đối:

- Số JVM/node/pod.
- Số MBeans và attribute mỗi target.
- Thời gian exporter truy vấn MBeanServer.
- Số labels/time series tạo ra.
- Scrape timeout và retry policy.
- Retention/storage cost.
- Khả năng metrics thay đổi nhanh/chậm.
- Tải tạo bởi MBean attributes có chi phí đọc cao.

Không invoke JMX operations nặng theo mỗi scrape. Chỉ đọc các attributes cần thiết. Trong fleet hàng nghìn node, một wildcard xuất toàn bộ MBeans có thể tạo overhead lớn. Khi sửa exporter rules, đo response size, scrape duration và số series **trước/sau thay đổi**.

## 31. Bảo vệ JMX và endpoint metrics

Rủi ro security thường đến từ hai bề mặt:

**Remote JMX control plane:** có thể truy cập operations/attributes nội bộ. Cần authentication, least privilege, TLS, firewall và audit.

**HTTP `/metrics` của exporter:** có thể tiết lộ topology, Context names, pools, ports, runtime version hoặc số lượng session. Dù endpoint chủ yếu read-only, vẫn không nên public.

Các biện pháp:

1. Chỉ bind exporter loopback/trusted network.
2. Nếu remote scrape, bảo vệ bằng network policy, TLS/auth proxy hoặc collector cùng host.
3. Không bật unauthenticated RMI ở public address.
4. Không đưa JDBC URL có password, `Authorization`, token, `JSESSIONID` vào metric.
5. Quy định retention, access control và secret rotation cho monitoring infrastructure.
6. Chỉ cấp JMX read-only nếu thực sự phải dùng remote connector.
7. Kiểm tra log truy cập metrics và những nguồn IP bất thường.
8. Dọn cổng/lab flags sau khi hoàn thành thử nghiệm.

Endpoint metric được bảo vệ đúng cũng giúp tránh khai thác thông tin vận hành khi server đang chịu tấn công.

## 32. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không có `Catalina` MBeans | Chọn sai JVM, domain khác hoặc Tomcat chưa đăng ký | PID, JConsole, domain list |
| Không thấy `http-nio-8080` | Connector name/port khác hoặc dùng Executor chung | Query `Catalina:type=ThreadPool,*`, `Executor,*` |
| `requestCount` đứng yên | Sai Connector/node, rules sai hoặc thực sự không có request | MBean trực tiếp và HTTP test |
| Counter đột ngột về 0 | JVM/Connector/Context restart | Uptime và deployment events |
| JConsole tới registry được nhưng MBeans timeout | RMI stub trỏ tới host/port khác | `rmi.port`, `server.hostname`, NAT/firewall |
| JMX remote Unauthorized | Authentication/access config không đúng | Role, file permission, TLS trust |
| Exporter không mở `9404` | Agent jar/config/port sai | Catalina startup log, bind address |
| `/metrics` trả 200 nhưng thiếu Catalina | includeObjectNames/rules không match | Kiểm tra domain/ObjectName thật |
| Metrics qua LB đổi số liên tục | Scrape node ngẫu nhiên | Scrape từng instance/pod |
| Nhiều series vượt mức | Labels động hoặc xuất quá nhiều ObjectNames | Cardinality audit và metric filtering |
| JDBC pool không có MBean | Pool chưa bật JMX hoặc implementation khác | Factory, classloader, metrics config |
| Session count không khớp user login | HttpSession khác authenticated users | App authentication metrics |
| GC bình thường nhưng p99 tăng | DB wait, proxy queue, downstream chậm | ThreadPool/JDBC/trace |
| Alert busy ratio không chính xác | Shared Executor khác ThreadPool Connector | Effective Executor/worker model |

Không mở cổng JMX public để sửa lỗi kết nối. Xử lý tại đúng tầng: networking, phiên bản agent, MBean registration, authorization hay dashboard query.

## 33. Lab: đo request rate và quan sát thread/GC

**Chỉ thực hiện trên Tomcat staging/lab có quyền quản trị.**

1. Chạy Tomcat với một WAR mẫu có endpoint HTTP đơn giản.
2. Mở JConsole local, truy vấn `Catalina:type=GlobalRequestProcessor,*`.
3. Ghi `requestCount` và `processingTime` tại T0.
4. Gửi vài chục GET hợp lệ tới endpoint lab.
5. Sau 30 giây, đọc lại tại T1 và tính req/s bằng delta.
6. Xem `currentThreadsBusy`, `maxThreads` và xác định có Executor chung không.
7. Kiểm tra `java.lang:type=Memory` và `GarbageCollector,*`.
8. So sánh GC counters và heap usage trong lúc tải nhỏ.
9. Khởi động lại **Tomcat lab** có kiểm soát để quan sát counter reset.
10. Ghi nhận ObjectName thật cùng version Tomcat/JDK và cách xác định đơn vị.

Kết quả cần chứng minh: gauge là giá trị thời điểm; counter phải tính rate; counter có thể reset; MBean identity có thể phụ thuộc Connector/Context.

## 34. Lab: JMX Exporter và Prometheus trên staging

1. Chọn bản JMX Exporter được phê duyệt, pin version và kiểm tra checksum.
2. Cài Java agent vào Tomcat staging, bind loopback `127.0.0.1:9404`.
3. Cấu hình includeObjectNames cho JVM Memory/GC và Catalina ThreadPool/GlobalRequestProcessor.
4. Restart Tomcat staging; xác nhận process khởi động bình thường.
5. Gọi `curl http://127.0.0.1:9404/metrics` từ cùng host.
6. Xác minh các MBean được export, metric name/units/labels đúng.
7. Cấu hình collector staging scrape đúng target (không qua LB ngẫu nhiên).
8. Gửi traffic lab, vẽ request rate, busy threads và heap.
9. Restart Tomcat lab và quan sát rate sau counter reset.
10. Tạo alert staging khi exporter down nhiều chu kỳ; kiểm tra notification.
11. Thử từ nguồn không được phép truy cập metrics endpoint; xác nhận bị chặn.
12. Dọn các endpoint/cấu hình không còn sử dụng, ghi runbook triển khai.

Không đưa thông tin người dùng thật hoặc secrets vào mẫu metrics. Mỗi bài test phải có giới hạn traffic và thời gian chạy.

## 35. Quy trình rollout monitoring trong production

1. **Inventory:** ghi Tomcat/JDK version, Connector/Executor, Context, JDBC pool implementation, node IDs.
2. **MBean discovery:** xác minh danh sách ObjectName thực trên staging tương đồng production.
3. **Choose collector:** local Java agent khi phù hợp; remote JMX nếu thật cần và có bảo vệ.
4. **Metric design:** chọn attributes, units, types, labels và filter rules.
5. **Security:** lockdown JMX RMI/metrics port, xác thực và quyền tối thiểu.
6. **Staging verification:** so output exporter với JConsole, test counter rate và reset.
7. **Canary rollout:** triển khai agent trên một Tomcat node rồi kiểm tra startup/CPU/memory.
8. **Fleet rollout:** scrape theo từng JVM/node, không để nhiều instance dùng một identity.
9. **Dashboard:** traffic/saturation/errors/latency, JVM/DB/proxy correlation.
10. **Alerting:** SLO, alert window, on-call owner và runbook rõ ràng.
11. **Observe:** đo scrape duration/series count/exporter overhead sau rollout.
12. **Rollback:** có cách gỡ Java agent/config và khôi phục Tomcat nhanh nếu lỗi.

Một lệnh reload WAR có thể không áp lại các tham số `-javaagent` của JVM; thay startup flags thường cần **khởi động lại process** theo quy trình.

## 36. Checklist production

- [ ] Xác nhận MBeans thực có theo Tomcat/JDK version; không đoán tên.
- [ ] Thu JVM heap/non-heap, GC, Threading và các chỉ số liên quan.
- [ ] Thu Catalina ThreadPool hoặc Executor đúng concurrency model.
- [ ] Thu GlobalRequestProcessor request/error/bytes/processingTime.
- [ ] Hiểu `errorCount` không mặc định là số HTTP 5xx.
- [ ] Thu Manager activeSessions theo Context/version nếu cần.
- [ ] Thu JDBC pool active/idle/waiters theo implementation thực.
- [ ] Tách counter/gauge và chuẩn hóa millis/bytes/seconds.
- [ ] Xử lý counter reset khi JVM/Connector/Context restart.
- [ ] Không gọi average hoặc `maxTime` là p95/p99 latency.
- [ ] Exporter rules được xác minh từ `/metrics` thật.
- [ ] Mỗi JVM/pod là một target riêng biệt.
- [ ] Labels không mang ID người dùng, session cookie hoặc query strings.
- [ ] Scrape interval, cardinality và retention được kiểm soát.
- [ ] JMX remote nếu bật có authentication, TLS, read-only và network ACL.
- [ ] Metrics endpoint được bind loopback hoặc bảo vệ bằng mạng/proxy.
- [ ] Dashboard đối chiếu với proxy, application, database và GC logs.
- [ ] Alert dùng nhiều tín hiệu, cửa sổ thời gian và runbook.
- [ ] Monitoring agent đã staging-test, có đường rollback khi startup lỗi.

## 37. Câu hỏi tự kiểm tra

1. JMX, MBean, MBeanServer và ObjectName là gì?
2. MBean `java.lang:type=Memory` và `Catalina:type=ThreadPool,*` khác nhau thế nào?
3. Vì sao không thể hard-code `http-nio-8080` cho mọi Tomcat?
4. `currentThreadsBusy` là gauge hay counter?
5. Làm sao tính request/s từ hai lần đọc `requestCount` cách nhau 30 giây?
6. Vì sao phải xử lý counter reset khi Tomcat restart?
7. `errorCount` có phải luôn bằng HTTP 5xx không?
8. Vì sao `processingTime / requestCount` không phải p95/p99?
9. `activeSessions` có phải số người dùng đăng nhập đồng thời không?
10. Parallel deployment có thể ảnh hưởng session MBeans như thế nào?
11. Với shared Executor, phải xem thêm những metrics nào ngoài Connector ThreadPool?
12. Vì sao RMI registry port có thể kết nối được trong khi remote JMX vẫn timeout?
13. Vì sao không nên bật unauthenticated remote JMX trên Internet?
14. JMX Exporter Java agent tránh cần remote JMX RMI thế nào?
15. Nếu exporter bind `127.0.0.1`, Prometheus trên node khác có scrape trực tiếp địa chỉ đó được không?
16. Làm sao tránh để một scrape target LB ngẫu nhiên trộn số liệu nhiều JVM?
17. Metric labels nào gây high cardinality và lộ dữ liệu?
18. Những metric nào giúp phân biệt nghẽn thread với DB connection pool exhausted?
19. Vì sao alert busy ratio cần hiệu chỉnh theo Executor/SLO?
20. Tại sao dashboard Tomcat nên kết hợp metrics proxy, app và DB?

## 38. Kết luận

**JMX là nền tảng quan trọng để quan sát Tomcat**, cung cấp MBeans về HTTP Connector, request processors, thread/Executor, Session Manager, JDBC pool và JVM heap/GC. Để sử dụng đúng trong production, phải **xác minh ObjectName và attributes thực**, phân biệt **counter với gauge**, tính rate, hiểu đơn vị và xử lý reset khi restart/redeploy. Dữ liệu JMX giúp nhận diện tình trạng bận thread, tăng lỗi hoặc áp lực bộ nhớ, nhưng **không tự thay thế p95/p99 application latency, tracing, access logs hoặc database metrics**. Java agent **JMX Exporter** cho phép thu thập time series mà thường không cần mở remote RMI; cả JMX control plane và metrics HTTP endpoint vẫn phải được bảo vệ bằng least privilege và network isolation. Kết hợp scrape theo JVM, dashboard đa tín hiệu, alert có runbook và kiểm thử staging sẽ giúp vận hành Apache Tomcat an toàn và có căn cứ hơn.

