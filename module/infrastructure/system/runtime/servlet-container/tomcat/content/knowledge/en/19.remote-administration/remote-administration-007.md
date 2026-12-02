# JMX và các MBean quản lý Tomcat

## 1. Mục tiêu bài học

Apache Tomcat là một Servlet container chạy trong JVM. Bên cạnh Connector, Engine, Host, Context, Servlet, Manager và ThreadPool xử lý request, Tomcat còn công bố nhiều thông tin quản trị dưới dạng Java Management Extensions (JMX). Nhờ JMX, người vận hành có thể quan sát số request, thời gian xử lý, mức sử dụng thread, số session, bộ nhớ JVM và một số trạng thái cấu hình mà không phải thêm endpoint vào từng ứng dụng WAR.

Tuy nhiên, JMX không chỉ là kênh metrics. Một số MBean có thuộc tính có thể ghi hoặc operation có thể thay đổi trạng thái hệ thống. Vì vậy, **quyền kết nối JMX, đặc biệt quyền ghi/invoke, phải được xem là quyền quản trị nhạy cảm**, không phải quyền truy cập dashboard thông thường.

Sau bài học, người học có thể:

- Giải thích JMX, MBean, MBeanServer, ObjectName, attribute và operation.
- Phân biệt MBean chuẩn của JVM với MBean thuộc Catalina/Tomcat.
- Truy vấn MBean của Connector, request processor, session Manager và JVM bằng công cụ phù hợp.
- Hiểu các counter tích lũy, gauge và đơn vị đo để xây alert không gây hiểu nhầm.
- Kết nối giám sát nội bộ bằng JConsole và nhận biết khi nào cần remote JMX/RMI.
- Cấu hình JMX remote với xác thực, TLS, giới hạn mạng và hai cổng RMI.
- Sử dụng JMX Proxy Servlet trong Tomcat Manager để đọc thông tin qua HTTP có kiểm soát.
- Biết vì sao manager-jmx khác manager-status và vì sao JMX Proxy có rủi ro CSRF/quyền cao.
- Viết chương trình Java truy vấn MBean qua JMXConnector theo hướng chỉ đọc.
- Xử lý lỗi firewall/RMI stub, authentication, SSL trust và MBean không tồn tại.
- Lập checklist giám sát, audit, rollback và bảo vệ management plane trong production.

Ví dụ áp dụng cho Tomcat 10.1 và JDK 17/21. Tên máy, cổng và ứng dụng trong bài chỉ là minh họa. Không sử dụng credential thật hoặc mở JMX ra Internet công cộng.

## 2. JMX nằm ở đâu trong kiến trúc Tomcat?

JMX là một tập API quản lý/giám sát của Java. Mỗi managed object có thể được biểu diễn thành **MBean (Managed Bean)**, đăng ký trong một **MBeanServer**. Một công cụ giám sát truy cập MBeanServer để lấy thông tin hoặc, nếu được cấp quyền, thực hiện operation.

~~~mermaid
flowchart TB
    subgraph JVM["JVM chạy Apache Tomcat"]
        T["Tomcat components: Connector, Engine, Host, Context, Manager"]
        M["MBeanServer / Platform MBeanServer"]
        J["JVM MXBeans: Memory, Threads, GC, Runtime"]
        T -->|"Đăng ký MBeans"| M
        J --> M
    end
    JC["JConsole / JMX client"] -->|"JMX RMI hoặc local attach"| M
    EX["Monitoring collector / exporter"] -->|"Read attributes"| M
    JP["Tomcat Manager JMXProxyServlet"] -->|"Truy vấn / thao tác MBeans"| M
~~~

Ở cấu hình JVM hiện đại, Tomcat đăng ký nhiều MBean trên platform MBeanServer, cùng môi trường với các MXBean chuẩn của JVM. Một công cụ JMX có thể hiển thị cả những đối tượng thuộc domain java.lang lẫn domain Catalina.

Những khái niệm không nên nhầm:

| Khái niệm | Ý nghĩa |
|---|---|
| MBean | Đối tượng được quản lý, cung cấp thuộc tính/operation/notification |
| MXBean | Dạng MBean chuẩn hóa việc ánh xạ kiểu dữ liệu giữa client và server; nhiều JVM management bean là MXBean |
| MBeanServer | Registry và điểm truy cập JMX MBeans bên trong JVM |
| ObjectName | Danh tính của một MBean theo cú pháp domain:key=value,... |
| Attribute | Dữ liệu đọc được, có thể ghi được nếu MBean cho phép |
| Operation | Phương thức quản trị được công bố, có thể chỉ đọc hoặc có tác dụng thay đổi |
| Notification | Sự kiện có thể được MBean phát ra cho listener |
| JMXConnector | Kênh kết nối client tới MBeanServer, có thể dùng RMI |
| JMXProxyServlet | HTTP interface trong Tomcat Manager, không phải JMX/RMI endpoint |

Tomcat cũng có ứng dụng Manager để deploy/reload WAR, và Host Manager để quản lý virtual Host. Các công cụ này có chức năng chồng lấp với một số MBean, nhưng **không đồng nhất** với JMX.

## 3. ObjectName: cách nhận diện MBean

Một ObjectName thường có dạng:

~~~text
domain:key1=value1,key2=value2
~~~

Ví dụ:

~~~text
java.lang:type=Memory
java.lang:type=Threading
java.lang:type=Runtime
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
Catalina:type=Manager,host=localhost,context=/shop
~~~

**Domain** chỉ không gian đặt tên, không phải domain DNS. java.lang đại diện nhiều MBean chuẩn của JVM; Catalina là domain JMX phổ biến của Tomcat khi Engine/Service dùng tên mặc định Catalina.

Các thuộc tính trong ObjectName như type, name, host, context được dùng để phân biệt từng đối tượng. Tên thực phụ thuộc:

- Tên Connector/protocol và port.
- Tên Engine và Service.
- Host, Context path và phiên bản web application.
- Việc Connector dùng internal thread pool hay shared Executor.
- Tomcat version, cấu hình MBean registry và tính năng được bật.

### 3.1. Query theo pattern trước khi lấy attribute

Không hardcode một ObjectName duy nhất rồi mặc định nó tồn tại ở mọi Tomcat. Trước tiên khám phá:

~~~text
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Manager,*
java.lang:type=GarbageCollector,*
java.lang:type=MemoryPool,*
~~~

JMX ObjectName hỗ trợ pattern với ký tự * trong vị trí hợp lệ. Khi truy vấn MBeanServer.queryNames, các pattern trên cho phép phát hiện các bean được đăng ký ở JVM đích.

Một số connector được đặt tên theo dạng http-nio-8080, https-jsse-nio-8443 hoặc tên khác tùy cấu hình. Nếu cần query một ObjectName đầy đủ có ký tự đặc biệt, sử dụng javax.management.ObjectName và quote đúng giá trị thay vì tự nối chuỗi tùy ý.

### 3.2. MBeanInfo để khám phá attribute

Đừng đoán rằng bean có attribute nào chỉ từ tên. JMX hỗ trợ MBeanInfo cho biết:

- Danh sách attributes, kiểu dữ liệu, có readable/writeable hay không.
- Danh sách operations, tham số và kiểu trả về.
- Notifications được hỗ trợ.
- Mô tả nếu được nhà cung cấp công bố.

Trước khi thay đổi một attribute, hãy kiểm tra chính xác writeable, kiểu dữ liệu, tác động và khả năng persistence. **Một thuộc tính ghi được qua JMX không đồng nghĩa thay đổi sẽ được ghi vào server.xml và tồn tại sau restart.**

## 4. Những MBean JVM nên biết

JDK cung cấp các MXBean chuẩn để giám sát JVM độc lập với Tomcat:

| ObjectName / nhóm | Dữ liệu có thể quan sát | Tác dụng |
|---|---|---|
| java.lang:type=Memory | HeapMemoryUsage, NonHeapMemoryUsage, ObjectPendingFinalizationCount | Nhìn mức sử dụng heap/non-heap |
| java.lang:type=Threading | ThreadCount, PeakThreadCount, DaemonThreadCount, deadlock detection | Theo dõi thread của toàn JVM |
| java.lang:type=Runtime | Uptime, StartTime, VmName, VmVersion | Nhận diện JVM và thời gian chạy |
| java.lang:type=ClassLoading | LoadedClassCount, TotalLoadedClassCount, UnloadedClassCount | Theo dõi classloading |
| java.lang:type=GarbageCollector,name=* | CollectionCount, CollectionTime | Theo dõi GC theo collector |
| java.lang:type=MemoryPool,name=* | Usage, PeakUsage, CollectionUsage nếu có | Xem pool heap/metaspace tương ứng |
| java.nio:type=BufferPool,name=* | Count, MemoryUsed, TotalCapacity | Theo dõi buffer pools như direct/mapped |

Đối với java.lang:type=Memory, HeapMemoryUsage là một CompositeData gồm các trường như init, used, committed và max. Mỗi giá trị thường là số byte, không phải phần trăm.

Ví dụ:

~~~text
HeapMemoryUsage:
  used      = 536870912
  committed = 805306368
  max       = 2147483648
~~~

Với ví dụ này, heap đang dùng 512 MiB, đã commit 768 MiB và giới hạn max 2048 MiB. Committed không đồng nghĩa tất cả là live objects; một lần GC có thể làm used giảm nhưng committed chưa giảm ngay.

### 4.1. Cần nhìn đồng thời JVM và Tomcat

Nếu CPU cao hoặc latency tăng, chỉ nhìn heap là chưa đủ. Phối hợp:

- GC count/time và allocation pressure.
- Thread count, blocked/waiting threads, deadlock.
- Connector busy threads và request rate.
- Session active và pool JDBC.
- CPU toàn process và load của máy.

JMX hữu ích để nối các triệu chứng, nhưng không thay thế tracing, profiling hay log ứng dụng.

## 5. MBeans đặc trưng của Tomcat

Tomcat cung cấp MBean cho các thành phần Catalina và Coyote. Một số nhóm thường gặp:

| Nhóm ObjectName | Dữ liệu quan trọng | Cách đọc |
|---|---|---|
| Catalina:type=ThreadPool,* | currentThreadCount, currentThreadsBusy, maxThreads khi Connector tự quản thread | Mức bận của Connector |
| Catalina:type=GlobalRequestProcessor,* | requestCount, errorCount, processingTime, maxTime, bytesReceived, bytesSent | Tổng request và lỗi ở Connector |
| Catalina:type=Manager,* | activeSessions và các counter session tùy implementation | Sức khỏe session manager của Context |
| Catalina:type=Connector,* | Một số thuộc tính Connector, protocol/port/config | Kiểm tra cấu hình Connector |
| Catalina:type=Executor,* | Thuộc tính shared Executor, nếu ứng dụng dùng | Thông số thread pool dùng chung |
| Catalina:type=Context,* | State/configuration của web application theo MBean được đăng ký | Quan sát trạng thái Context |
| Catalina:type=DataSource,* | Các chỉ số datasource/pool nếu MBean được công bố | Theo dõi JDBC pool, tùy implementation |

Không phải mọi MBean này đều có trên mọi instance. Chẳng hạn, datasource sử dụng HikariCP, Tomcat JDBC Pool hay Commons DBCP có tên ObjectName và attributes khác nhau; một ứng dụng không triển khai JNDI DataSource có thể không có bean thuộc nhóm đó.

### 5.1. ThreadPool: currentThreadsBusy và maxThreads

Với Connector dùng thread pool nội bộ, có thể thấy:

~~~text
ObjectName: Catalina:type=ThreadPool,name="http-nio-8080"
currentThreadCount = 80
currentThreadsBusy = 45
maxThreads         = 200
~~~

Số busy threads là gauge tại thời điểm lấy mẫu. Tỷ lệ 45/200 cho thấy mức chiếm dụng thread theo giới hạn cấu hình tại thời điểm này; nó không tự phản ánh tất cả nguyên nhân làm request chậm.

**Ngoại lệ quan trọng:** Khi Connector cấu hình một shared Executor, thuộc tính maxThreads của Connector có thể được báo qua JMX là -1 vì cấu hình đó không còn được dùng. Lúc đó phải xem MBean của Executor thay vì lấy busy/-1 để tính phần trăm.

Ngoài số thread, một Connector còn có giới hạn kết nối, accept queue, keep-alive và các thuộc tính khác. Mức busy thấp không đảm bảo không có socket backlog hoặc upstream đang bị nghẽn.

### 5.2. GlobalRequestProcessor: counters tích lũy

Giả sử một Connector có:

~~~text
requestCount    = 150000
errorCount      = 450
processingTime  = 7200000
maxTime         = 8000
bytesSent       = 1250000000
~~~

Các giá trị requestCount, errorCount, processingTime và bytes thường là counter tính từ khi processor/reset bắt đầu; maxTime là giá trị cao nhất đã thấy, tính bằng mili giây theo cài đặt phổ biến. **Không coi processingTime là thời gian của request hiện tại.**

Để đo throughput trên khoảng 60 giây:

~~~text
requestCount at t0 = 150000
requestCount at t1 = 153600
delta              = 3600 requests
request rate       = 3600 / 60 = 60 requests/second
~~~

Error rate cùng khoảng thời gian cần tính từ delta(errorCount) chia delta(requestCount), không dùng luôn tổng errorCount / tổng requestCount như tỉ lệ tức thời.

Nếu process restart hoặc counter bị reset, hiệu delta có thể âm. Dashboard phải phát hiện restart/reset và tránh tạo biểu đồ rate âm.

### 5.3. Manager: activeSessions

Tomcat session Manager của mỗi Context có thể công bố các chỉ số như:

- activeSessions: số session đang hoạt động được Manager theo dõi.
- sessionCounter: số session đã tạo trong vòng đời/cửa sổ thống kê.
- expiredSessions: số session đã hết hạn.
- rejectedSessions: số session bị từ chối vì giới hạn hoặc policy tương ứng.

ObjectName thường chứa host và context path. Với ứng dụng triển khai nhiều version song song, cần phân biệt context/version khi đọc số liệu; không gộp sai các MBean chỉ vì cùng base context path.

**activeSessions không đồng nghĩa số người dùng đã đăng nhập**. Có thể có session vô danh, nhiều session của một người dùng, session hết hạn chưa được dọn ngay và các phiên ứng dụng không dùng HttpSession.

### 5.4. DataSource: xác minh theo implementation

Nếu dùng Tomcat JDBC Pool, MBean có thể công bố active/idle connection và các counters liên quan. Nhưng tên JMX và attributes cần đọc từ MBeanInfo tương ứng.

Khi database timeout tăng, phối hợp mức sử dụng connection pool với request latency và thread busy. Một pool đầy có thể làm nhiều worker thread chờ connection, trong khi heap vẫn bình thường.

## 6. JConsole: kết nối JMX nội bộ trước

Nếu đang kiểm tra trực tiếp trên máy chạy Tomcat, phương án đơn giản nhất là kết nối JMX **local**, không mở cổng remote mới.

Ví dụ với JDK đầy đủ cài sẵn:

~~~sh
jconsole
~~~

Trong màn hình kết nối, chọn JVM có process Tomcat phù hợp. Nếu có nhiều Tomcat cùng chạy trên một máy, đối chiếu PID, command line, CATALINA_BASE và user hệ điều hành để tránh giám sát nhầm instance.

Trong JConsole:

1. **Overview**: sơ đồ heap, threads, classes, CPU theo khả năng JVM.
2. **Memory**: heap/non-heap và các memory pool.
3. **Threads**: trạng thái thread, stack và deadlock detection nếu JVM hỗ trợ.
4. **Classes**: số class loaded/unloaded.
5. **VM Summary**: thông tin JVM, arguments và môi trường runtime.
6. **MBeans**: danh sách java.lang, Catalina và những domain của thư viện ứng dụng.

Tại tab MBeans, chọn một ObjectName rồi đọc Attributes. Nếu một thuộc tính có thể ghi, JConsole có thể hỗ trợ thay đổi giá trị; **đừng sửa production chỉ vì ô nhập hiện ra**.

### 6.1. Local attach có điều kiện quyền

JConsole thường phát hiện JVM local khi cùng tài khoản hệ điều hành hoặc được cho phép qua cơ chế attach/JMX của JVM. Nếu Tomcat chạy như service account còn JConsole chạy bằng một tài khoản khác, tiến trình có thể không xuất hiện hoặc attach không thành công.

Thay vì mở JMX network ra Internet để khắc phục quyền attach local, hãy dùng đúng cơ chế quản trị OS/JDK, hoặc một collector được triển khai nội bộ với quyền hạn phù hợp.

Lưu ý JConsole có overhead; khi bật biểu đồ, thread inspector hoặc tính năng có tần suất lấy mẫu cao, lượng công việc của JVM tăng lên. Ở production, dùng công cụ quan sát có giới hạn và ưu tiên metrics collector lâu dài cho các lần đo định kỳ.

### 6.2. Không nhầm JConsole với lệnh jcmd

- JConsole dùng JMX để quan sát MBeans và đôi khi thực hiện operations.
- jcmd giao tiếp với JVM mục tiêu qua cơ chế chẩn đoán của JDK và có lệnh về thread dump, GC, JFR, VM.
- jstat dùng các thống kê JVM, không phải một remote JMX client tổng quát.
- Tomcat Manager /status hiển thị tập chỉ số status qua HTTP, không phải toàn bộ JMX MBean registry.

Chọn công cụ theo mục tiêu và độ nhạy của thông tin cần truy cập.

## 7. Khi nào cần JMX remote?

Remote JMX được dùng khi collector/JConsole ở máy khác cần truy cập MBeanServer của Tomcat. Trên các JDK phổ biến, agent quản lý tiêu chuẩn sử dụng **JMX over RMI**. Cách này không chạy cùng giao thức với HTTP Connector 8080 hay HTTPS Connector 8443.

~~~mermaid
flowchart LR
    O["JConsole / collector trong management network"]
    R["RMI registry: jmxrmi, port 9010"]
    C["RMI JMX connector: port 9011"]
    M["Tomcat JVM / MBeanServer"]
    O -->|"Bước 1: lấy connector stub"| R
    R -.->|"Stub chứa endpoint host:port"| O
    O -->|"Bước 2: JMX operations"| C
    C --> M
~~~

Thông thường có **hai endpoint RMI cần quan tâm**:

1. com.sun.management.jmxremote.port: cổng RMI registry để lấy tên jmxrmi.
2. com.sun.management.jmxremote.rmi.port: cổng RMI connector thực hiện giao tiếp JMX sau khi client lấy stub.

Nếu không đặt rmi.port, JMX connector có thể chọn cổng ngẫu nhiên; điều này làm firewall khó cấu hình và có thể khiến client kết nối được bước đầu nhưng thất bại ở bước sau.

Ngoài hai endpoint remote, một số JDK có cổng local management connector/attach riêng. Không nhầm local port đó với cổng remote phải mở trong management network.

### 7.1. Bốn quyết định thiết kế trước khi mở cổng

| Quyết định | Cần xác định |
|---|---|
| Ai được kết nối? | Monitoring service account, admin workstation, jump host nào |
| Kết nối từ mạng nào? | Quản trị nội bộ/VPN, network ACL, deny Internet |
| Xác thực, phân quyền thế nào? | Read-only hoặc read-write; TLS và client identity |
| Remote endpoint và routing? | RMI registry port, connector port, bind IP, advertised hostname |

Chỉ bật JMX remote khi có nhu cầu thật. Nếu collector có thể chạy trên cùng node và chỉ trích xuất vài metric cần thiết, phương án local exporter bị giới hạn mạng thường đơn giản hơn việc phân phối quyền RMI đến nhiều máy.

## 8. Ví dụ cấu hình remote JMX có TLS và xác thực

Ví dụ dưới đây minh họa **các thành phần cấu hình** trên một máy quản trị nội bộ. Thay địa chỉ, keystore/truststore, phương thức xác thực và tên host theo kiến trúc thật. Không sao chép nguyên cấu hình để đưa server ra Internet.

~~~properties
# JVM system properties, được truyền bằng -D khi khởi động Tomcat
com.sun.management.jmxremote.port=9010
com.sun.management.jmxremote.rmi.port=9011
com.sun.management.jmxremote.host=10.0.20.15
java.rmi.server.hostname=tomcat-mgmt.example.internal
com.sun.management.jmxremote.authenticate=true
com.sun.management.jmxremote.ssl=true
com.sun.management.jmxremote.registry.ssl=true
com.sun.management.jmxremote.ssl.need.client.auth=true
com.sun.management.jmxremote.password.file=/opt/tomcat/conf/jmxremote.password
com.sun.management.jmxremote.access.file=/opt/tomcat/conf/jmxremote.access
javax.net.ssl.keyStore=/opt/tomcat/conf/jmx-server-identity.p12
javax.net.ssl.keyStoreType=PKCS12
javax.net.ssl.trustStore=/opt/tomcat/conf/jmx-trusted-clients.p12
javax.net.ssl.trustStoreType=PKCS12
~~~

Đây là bản liệt kê **tên và giá trị system properties**, không phải một file mà JVM tự đọc chỉ vì lưu dưới dạng .properties. Khi cấu hình startup, thêm tiền tố -D cho từng dòng và đặt qua CATALINA_OPTS, service configuration, environment/secret management hoặc cơ chế phù hợp.

Các file keystore/truststore trên phải tồn tại, chứa chứng chỉ/CA đúng và được cấp password theo cơ chế bí mật được quản lý. Khi bật client certificate authentication, collector phải có certificate/private key của mình và tin server certificate. Một công cụ JMX không hỗ trợ registry TLS/mTLS cần được thay thế hoặc cấu hình thích hợp, không tắt TLS vì tiện kết nối.

**Lưu ý về JMX RMI registry:** Java Management Agent có tùy chọn bảo vệ RMI registry bằng TLS. Khi dùng registry SSL và client certificate authentication, client phải hỗ trợ socket factory/SSL handshake tương ứng. Cần kiểm thử từ chính công cụ collector/JConsole trước khi rollout; không cho rằng mọi JMX client đều tự tương thích với mọi dạng TLS/RMI registry.

### 8.1. Giải thích các system properties

| Thuộc tính | Chức năng |
|---|---|
| com.sun.management.jmxremote.port | Mở registry cho remote JMX |
| com.sun.management.jmxremote.rmi.port | Đặt cổng thực tế của JMX RMI connector |
| com.sun.management.jmxremote.host | Bind agent vào địa chỉ network cụ thể khi JDK hỗ trợ |
| java.rmi.server.hostname | Host/IP được đặt trong RMI stub để client kết nối ở bước hai |
| com.sun.management.jmxremote.authenticate | Bật xác thực remote JMX |
| com.sun.management.jmxremote.ssl | Bật SSL/TLS cho JMX connector |
| com.sun.management.jmxremote.registry.ssl | Bảo vệ RMI registry bằng SSL/TLS |
| com.sun.management.jmxremote.ssl.need.client.auth | Yêu cầu client certificate trong TLS |
| com.sun.management.jmxremote.access.file | Định nghĩa quyền đọc/ghi của các user JMX file-based |
| com.sun.management.jmxremote.password.file | File username/password của management agent |
| javax.net.ssl.keyStore / trustStore | JSSE identity/trust material cho kết nối TLS |

Tên Java system property phải được chuyển nguyên vẹn thành tham số -D; không viết như biến shell bất kỳ rồi kỳ vọng JVM tự nạp.

Ví dụ trong setenv.sh khi dịch vụ thật sự sử dụng script khởi động Tomcat:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS \
 -Dcom.sun.management.jmxremote.port=9010 \
 -Dcom.sun.management.jmxremote.rmi.port=9011 \
 -Dcom.sun.management.jmxremote.host=10.0.20.15 \
 -Djava.rmi.server.hostname=tomcat-mgmt.example.internal \
 -Dcom.sun.management.jmxremote.authenticate=true \
 -Dcom.sun.management.jmxremote.ssl=true \
 -Dcom.sun.management.jmxremote.registry.ssl=true \
 -Dcom.sun.management.jmxremote.ssl.need.client.auth=true \
 -Dcom.sun.management.jmxremote.password.file=/opt/tomcat/conf/jmxremote.password \
 -Dcom.sun.management.jmxremote.access.file=/opt/tomcat/conf/jmxremote.access"
~~~

Đoạn này chỉ nêu các thuộc tính mạng/xác thực, **chưa cấu hình đủ keyStore/trustStore cho TLS** nên không dùng độc lập làm cấu hình production. Tùy chọn JVM cũng cần đặt đúng nơi service manager thực sự đọc: Windows service, systemd unit, Docker/Kubernetes hoặc CATALINA_OPTS. Đừng sửa setenv.sh rồi cho rằng cấu hình được áp dụng nếu Tomcat đang chạy bằng cơ chế khác.

### 8.2. Đặt read-only và read-write khác nhau

File jmxremote.access minh họa:

~~~text
monitorRole readonly
controlRole readwrite
~~~

File jmxremote.password minh họa cú pháp, **không có password dùng được**:

~~~text
monitorRole REPLACE_WITH_A_UNIQUE_SECRET
controlRole REPLACE_WITH_ANOTHER_UNIQUE_SECRET
~~~

Các tên role chỉ là ví dụ. File password truyền thống chứa secret dạng clear text nên Oracle cảnh báo không lý tưởng cho production; ưu tiên quản lý danh tính mạnh hơn (như TLS client certificate authentication, JAAS/LDAP theo chính sách JVM và tổ chức) khi có thể. Nếu dùng file-based, chỉ cấp quyền đọc cho user dịch vụ Tomcat, không commit file vào Git và không xuất mật khẩu ra CLI/process listing.

Read-only cho phép nhiều loại truy vấn, không biến mọi MBean thành dữ liệu không nhạy cảm. Read-write có thể thực hiện thay đổi mạnh và phải cấp cho rất ít tài khoản, sử dụng qua jump host/kênh quản trị riêng, có audit và quy trình thay đổi.

### 8.3. Hạn chế network: không chỉ dựa vào password

Nên:

- Bind listener vào interface quản trị nội bộ theo cơ chế JDK hỗ trợ.
- Firewall allowlist chính xác source IP của collector/jump host.
- Không public TCP 9010/9011 vào Internet; không mở dải cổng RMI rộng.
- Dùng TLS, quản lý CA, hostname verification và certificate lifecycle.
- Giám sát nỗ lực kết nối bất thường và account permissions.
- Bật JMX remote chỉ ở các instance có nhu cầu; tắt khi không dùng.

Tomcat Security Considerations nhấn mạnh quyền JMX có thể tương đương quyền quản trị mức rất cao đối với JVM; các kiểm soát mạng và danh tính phải tương ứng.

## 9. RMI host, NAT và firewall: lỗi hai bước

URL thường dùng cho JMX/RMI:

~~~text
service:jmx:rmi:///jndi/rmi://tomcat-mgmt.example.internal:9010/jmxrmi
~~~

Đây là URL truy cập RMI registry ở port 9010. Sau khi lấy stub, client có thể kết nối cổng 9011 (theo cấu hình ở trên). Nếu registry trả một hostname/IP mà client không tới được, bước đầu thành công nhưng JMX vẫn thất bại.

### 9.1. Các trường hợp hay gặp

| Biểu hiện | Nghi vấn chính |
|---|---|
| TCP 9010 mở nhưng JConsole báo Connection refused | RMI stub chứa host/port khác hoặc 9011 bị chặn |
| Kết nối registry thành công, sau đó timeout | Firewall/NAT ngăn tới connector port |
| Stub quảng bá 127.0.0.1 tới remote client | java.rmi.server.hostname đặt localhost trên server đích |
| Registry trả IP private không route được qua jump host | Advertised hostname không phù hợp đường quản trị |
| Lỗi TLS ngay khi lấy stub | Registry SSL/CA/client cert chưa khớp |
| Authentication failed sau khi có kết nối | User/password hoặc JAAS/cert mapping không hợp lệ |
| Local JConsole chạy được, remote không | Local attach không dùng cùng network endpoint/ACL |

### 9.2. Khác nhau giữa bind host và advertised hostname

- com.sun.management.jmxremote.host tác động tới địa chỉ interface mà management agent lắng nghe.
- java.rmi.server.hostname tác động tới địa chỉ được nhúng vào RMI stub để client quay lại kết nối.

Hai giá trị có thể khác nhau trong một topology proxy/NAT, nhưng phải có route và chính sách bảo mật nhất quán. Đừng đổi bừa java.rmi.server.hostname thành 0.0.0.0: đây là địa chỉ lắng nghe, không phải hostname có thể sử dụng làm đích kết nối của client.

### 9.3. SSH tunnel/VPN không tự sửa RMI stub

Nếu truy cập JMX qua SSH tunnel, cần tính tới cả registry port lẫn connector port và địa chỉ mà stub quảng bá. Một số cách tunnel chỉ forward registry port, nên JConsole sẽ thất bại ở bước thứ hai.

Khi không có quyền mở remote JMX qua mạng quản trị, phương án đơn giản hơn có thể là chạy JConsole tại jump host được phép, dùng local exporter và chỉ chuyển metrics ra ngoài, hoặc tạo cấu hình RMI/tunnel chuyên dụng đã kiểm thử. Không dùng JMX trên HTTP công khai không có xác thực làm “đường vòng” cho vấn đề firewall.

## 10. Tomcat Manager JMX Proxy Servlet

Tomcat Manager có thể cung cấp một giao diện HTTP tới JMX MBeanServer:

~~~text
/manager/jmxproxy/
~~~

JMX Proxy Servlet không sử dụng cùng giao thức với remote JMX/RMI. Nó chạy qua HTTP/HTTPS của Manager web application, nhận query parameters rồi đọc/ghi MBean hoặc thực thi operation theo chức năng Servlet hỗ trợ.

Các nhóm lệnh chính:

| Tham số chính | Chức năng | Mức rủi ro |
|---|---|---|
| qry | Liệt kê ObjectName/MBeans theo pattern | Đọc nhưng có thể lộ nội bộ |
| get + att + key tùy chọn | Đọc attribute, có thể đọc một key trong CompositeData | Đọc nhưng vẫn là dữ liệu nhạy cảm |
| set + att + val | Thay đổi attribute có thể ghi | Có tác dụng thay đổi trạng thái |
| invoke + op + ps | Gọi MBean operation | Có thể rất nguy hiểm, tùy operation |

### 10.1. Vai trò Manager: manager-jmx khác manager-status

Tomcat Manager phân biệt những role:

| Role | Phạm vi thường có |
|---|---|
| manager-gui | Giao diện HTML của Manager |
| manager-status | Chỉ trang trạng thái server |
| manager-script | Giao diện text dành cho automation và trang status |
| manager-jmx | JMX Proxy Servlet và trang status |

**manager-jmx không phải một quyền metrics chỉ đọc.** JMX Proxy có thể gọi set/invoke; quyền này được Tomcat đánh giá gần như một giao diện quản trị cấp thấp rất mạnh. Không cấp manager-jmx cho các user chỉ cần xem dashboard. Nếu chỉ cần xem server status, cân nhắc manager-status hoặc một exporter chỉ công bố metrics đã được lựa chọn.

Manager app yêu cầu xác thực và các role tương ứng; Tomcat mặc định không tạo tài khoản Manager có sẵn các quyền này. Ngoài auth, nên giới hạn Manager bằng network allowlist, VPN và HTTPS.

### 10.2. Rủi ro CSRF đối với interface script/JMX

Tài liệu Tomcat lưu ý giao diện text/JMX của Manager không có cùng lớp bảo vệ CSRF như giao diện HTML. Vì vậy:

- Dùng tài khoản riêng cho automation, không dùng chung với manager-gui.
- Không dùng browser đăng nhập manager-jmx rồi tiếp tục duyệt Internet không tin cậy.
- Đóng các cửa sổ browser sau khi phải kiểm tra giao diện text/JMX bằng browser; ưu tiên CLI được kiểm soát.
- Không đưa Manager ra mạng công cộng.
- Không nhúng credential Manager vào URL, script công khai hoặc tài khoản cá nhân dùng hằng ngày.

Việc URL có dạng HTTPS không loại bỏ CSRF và lạm dụng quyền: TLS bảo vệ đường truyền, không thay thế authorization và CSRF controls.

### 10.3. Ví dụ query MBean chỉ đọc

Trên một management endpoint được bảo vệ, với user có role manager-jmx:

~~~sh
curl --user jmx-operator --get \
  --data-urlencode 'qry=Catalina:type=ThreadPool,*' \
  'https://admin.example.internal/manager/jmxproxy/'
~~~

Với cú pháp chỉ có username, curl có thể yêu cầu nhập password tương tác. Không truyền user:password trực tiếp trong command line, vì password có thể lộ qua history, process listing hoặc CI logs.

Trong lệnh trên, --data-urlencode giúp mã hóa dấu hai chấm, dấu phẩy và ký tự wildcard trong query string. Việc query trống có thể liệt kê toàn bộ registry MBeans, làm lộ nhiều chi tiết nội bộ. Chỉ truy vấn nhóm thật sự cần.

Đọc heap memory used:

~~~sh
curl --user jmx-operator --get \
  --data-urlencode 'get=java.lang:type=Memory' \
  --data-urlencode 'att=HeapMemoryUsage' \
  --data-urlencode 'key=used' \
  'https://admin.example.internal/manager/jmxproxy/'
~~~

Đây là ví dụ được Tomcat Manager hỗ trợ để lấy trường trong CompositeData. Khi chỉ đọc, nên ghi log danh mục ObjectName/attribute được phép nhưng không ghi credential.

### 10.4. Set và invoke phải được kiểm soát riêng

Các tham số set hoặc invoke có thể làm thay đổi thuộc tính hoặc gọi operation trên MBean, chẳng hạn thao tác với Context, Connector, pool, logging hay những thành phần khác. Không chạy các thao tác này trên production như một phần bài kiểm thử read-only.

Trước khi sử dụng set/invoke trong runbook:

1. Tìm ObjectName và MBeanInfo của bean thật ở instance đích.
2. Xác định operation có idempotent không, có gây gián đoạn request/session không.
3. Kiểm tra permission và thông qua quy trình change approval.
4. Ghi nhận giá trị cũ, thời điểm thay đổi, phương án rollback.
5. Thử trên staging rồi mới thực hiện trong maintenance window phù hợp.
6. Kiểm tra trạng thái mới và log sau thao tác.

Không xem JMX set là cách tự động lưu cấu hình bền vững. Nhiều thuộc tính runtime có thể quay về giá trị cấu hình ban đầu sau restart.

## 11. Nếu chỉ cần trạng thái: Manager /status

Tomcat Manager còn có các endpoint trạng thái để xem JVM, request processor và thread pool mà không phải cấp manager-jmx:

~~~text
/manager/status
/manager/status?JSON=true
/manager/status/all?JSON=true
~~~

Các endpoint này yêu cầu role Manager phù hợp, chẳng hạn manager-status, và quyền truy cập mạng an toàn.

So sánh:

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Xem trạng thái JVM/Connector tổng quan | Manager /status với manager-status hoặc metrics exporter |
| Đọc một attribute chi tiết của MBean | JMX client chỉ đọc nếu có thể, hoặc JMX Proxy trong mạng quản trị |
| Thu metrics định kỳ ở quy mô lớn | Local agent/exporter/pull collector, lưu chuỗi thời gian |
| Thay đổi runtime parameter có kiểm soát | JMX write operation qua tài khoản quản trị riêng |
| Deploy/reload WAR | Quản lý deployment theo pipeline/Manager, không cấp JMX tùy tiện |

Tomcat Manager JSON status có thể thuận tiện cho dashboard và ít quyền hơn JMX Proxy. Tuy nhiên, nó không thay thế toàn bộ JMX MBean registry và cần xác nhận tập chỉ số ở bản Tomcat đang chạy.

## 12. Ví dụ Java đọc MBean

Trong một công cụ chạy **bên trong cùng JVM được cấp quyền phù hợp**, có thể dùng platform MBeanServer:

~~~java
import java.lang.management.ManagementFactory;
import java.util.Set;
import javax.management.MBeanInfo;
import javax.management.MBeanServer;
import javax.management.ObjectName;

public final class LocalMBeanInspector {
    public static void main(String[] args) throws Exception {
        MBeanServer server =
                ManagementFactory.getPlatformMBeanServer();

        ObjectName pattern =
                new ObjectName("Catalina:type=ThreadPool,*");
        Set<ObjectName> names = server.queryNames(pattern, null);

        for (ObjectName name : names) {
            MBeanInfo info = server.getMBeanInfo(name);
            System.out.println("ObjectName = " + name);
            System.out.println("Class = " + info.getClassName());

            for (var attribute : info.getAttributes()) {
                if (attribute.isReadable()) {
                    System.out.println(
                            "Readable attribute: " + attribute.getName());
                }
            }

            try {
                Object busy =
                        server.getAttribute(name, "currentThreadsBusy");
                System.out.println("Busy threads = " + busy);
            } catch (javax.management.AttributeNotFoundException e) {
                System.out.println(
                        "This MBean has no currentThreadsBusy attribute");
            }
        }
    }
}
~~~

**Lưu ý:** Nếu biên dịch và chạy chương trình này như một Java process **độc lập**, nó sẽ đọc platform MBeanServer của process mới, **không tự kết nối vào Tomcat đang chạy**. Muốn đọc Tomcat mà không chạy code bên trong process đó, phải dùng remote JMX connector, local attach hoặc một agent/exporter đã được triển khai phù hợp.

Mã minh họa cơ chế queryNames/getMBeanInfo/getAttribute, không phải lời khuyên thêm một HTTP Servlet công khai để thực hiện tùy ý truy vấn JMX. Endpoint HTTP có quyền đọc mọi MBean có thể lộ configuration, credential hoặc thuộc tính nhạy cảm.

### 12.1. Tại sao cần bắt AttributeNotFoundException?

Một ObjectName pattern có thể trả nhiều MBean tương tự nhưng khác implementation. Một bean chỉ công bố một số attributes; cố lấy currentThreadsBusy trên bean không hỗ trợ sẽ gây lỗi.

Ứng dụng giám sát nên:

- Query danh sách MBean thật.
- Kiểm tra attribute có tồn tại/readable.
- Xử lý MBean biến mất sau redeploy/reconfigure.
- Không coi Null/AttributeNotFoundException là metric bằng 0.

### 12.2. Ví dụ remote Java JMX read-only client

Client chạy ở máy giám sát được phép có thể kết nối bằng JMXConnector:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public final class RemoteJmxRead {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Provide one approved JMX service URL");
        }

        String username = System.getenv("JMX_USER");
        String password = System.getenv("JMX_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalStateException(
                    "Configure credentials in a secure runtime");
        }

        JMXServiceURL url = new JMXServiceURL(args[0]);
        Map<String, Object> env = new HashMap<>();
        env.put(JMXConnector.CREDENTIALS,
                new String[] {username, password});

        try (JMXConnector connector =
                JMXConnectorFactory.connect(url, env)) {
            MBeanServerConnection server =
                    connector.getMBeanServerConnection();
            ObjectName heap =
                    new ObjectName("java.lang:type=Memory");
            Object value =
                    server.getAttribute(heap, "HeapMemoryUsage");
            System.out.println(value);
        }
    }
}
~~~

Ví dụ dùng environment variables để đơn giản hóa phần đọc credential; trong production, các secret trong environment cũng có thể bị lộ bởi người có quyền xem môi trường process. Ưu tiên giải pháp danh tính được tổ chức hỗ trợ, TLS/mTLS và secret manager; không hardcode user/password trong source. Client này cũng phải được cấu hình truststore/keystore thích hợp nếu JMX endpoint dùng TLS hoặc registry SSL. Khi endpoint yêu cầu xác thực bằng client certificate, chỉ username/password không đủ.

Với JMX remote URL, dạng thường gặp:

~~~text
service:jmx:rmi:///jndi/rmi://tomcat-mgmt.example.internal:9010/jmxrmi
~~~

Chương trình trên không gọi bất kỳ setAttribute hay invoke nào. Tuy nhiên, read-only trong code không thay thế server-side authorization. Phải đặt quyền read-only ngay phía JMX server.

## 13. Thu thập metrics định kỳ và dashboard

JMX mạnh trong việc quan sát runtime nhưng không phải một hệ thống lưu metrics dài hạn. JMX attribute là một giá trị tại thời điểm đọc; muốn xem xu hướng một ngày, một tuần hoặc nhiều tháng, cần một collector và time-series backend.

Một pipeline điển hình:

~~~mermaid
flowchart LR
    T["Tomcat JVM / Catalina MBeans"]
    E["JMX collector / exporter"]
    P["Metrics backend"]
    G["Dashboard / alerts"]
    T -->|"Local JMX, RMI có kiểm soát hoặc agent"| E
    E -->|"Selected metric samples"| P
    P --> G
~~~

Một số giải pháp có Java agent JMX exporter chạy cùng JVM, ánh xạ MBean attributes thành metrics có nhãn; giải pháp khác dùng collector từ bên ngoài. Nếu exporter mở cổng HTTP /metrics, đây là **một endpoint mới cần bảo vệ**: giới hạn mạng, không lộ thông số nhạy cảm, quản lý certificate/credential tùy kiến trúc, tránh public Internet.

### 13.1. Loại dữ liệu gauge và counter

| MBean attribute minh họa | Loại thường dùng | Cách diễn giải |
|---|---|---|
| currentThreadsBusy | Gauge | Số thread bận tại thời điểm lấy mẫu |
| currentThreadCount | Gauge | Số thread hiện hữu trong pool |
| activeSessions | Gauge | Session đang được Manager quản lý |
| HeapMemoryUsage.used | Gauge | Byte heap đang dùng |
| requestCount | Counter | Tổng request được tính từ điểm khởi tạo/reset |
| errorCount | Counter | Tổng lỗi theo định nghĩa request processor |
| bytesSent | Counter | Tổng số byte gửi theo connector metrics |
| processingTime | Counter/tổng thời gian tích lũy | Tổng xử lý request, cần delta theo kỳ |
| maxTime | Max observed | Request processing time lớn nhất đã ghi nhận trong cửa sổ thống kê |

Giá trị processingTime trong Tomcat request processor thường đo bằng mili giây; khi chuyển sang hệ thống Prometheus convention có thể chuyển thành giây để dễ so sánh. Đừng trộn bytes, MiB, milliseconds và seconds trong cùng biểu đồ.

### 13.2. Ví dụ lấy mẫu và tính rate

Giả sử collector lấy:

~~~text
T0:
  requestCount = 100000
  errorCount   = 150

T1 sau 60 giây:
  requestCount = 103600
  errorCount   = 168
~~~

Kết quả:

~~~text
requestDelta = 103600 - 100000 = 3600
errorDelta   = 168 - 150       = 18
RPS          = 3600 / 60       = 60
errorRatio   = 18 / 3600       = 0.005 = 0.5%
~~~

Tỷ lệ lỗi trong cửa sổ này là 0,5%. Tuy nhiên cần xem định nghĩa errorCount của đúng Connector/Tomcat version; không suy diễn rằng nó luôn chính xác bằng tổng HTTP 5xx từ access logs. Có thể tồn tại khác biệt với proxy errors, aborted requests và những tình huống HTTP mà Connector không ghi theo cách mong đợi.

Khi process restart, counters trở về 0 hoặc MBean được tạo lại. Bộ tính rate cần phát hiện reset, không tạo giá trị âm hoặc spike khổng lồ.

### 13.3. Tránh độ lớn nhãn (label cardinality) quá cao

ObjectName có thể chứa tên Connector, Context, Host, session manager và những khóa động. Nếu exporter biến mọi thành phần tên thành label và xuất mỗi RequestProcessor/thread, số chuỗi metric có thể tăng mạnh.

Khuyến nghị:

- Chỉ xuất các MBean/attributes thực sự dùng để quan sát.
- Dùng nhãn ổn định như instance, connector, host, context.
- Không dùng session ID, username, request URI tùy ý hoặc email làm label.
- Tách metric có giá trị cao khỏi thông tin quản trị nhạy cảm.
- Giới hạn scrape interval và timeout để không tạo thêm tải đáng kể.
- Thử lại khi redeploy app, thay đổi Connector hoặc restart.

### 13.4. Alert theo nhiều tín hiệu

Một alert chỉ nhìn currentThreadsBusy có thể gây false positive khi traffic tăng bình thường. Nên kết hợp:

- Tỷ lệ busy/max trong khoảng nhiều phút **nếu** maxThreads đang có ý nghĩa.
- Error ratio tăng.
- Latency HTTP tăng từ instrumentation/proxy.
- Connection pool bão hòa, queue backlog hoặc dropped connections.
- JVM GC pause/heap pressure.
- Request rate và thời gian xử lý tăng bất thường.

Nếu Connector dùng shared Executor, cần lấy giới hạn và busy threads từ đúng Executor MBean; maxThreads=-1 trên Connector không phải dấu hiệu số thread âm.

## 14. MBean lifecycle và ứng dụng WAR

Các MBean thuộc Tomcat có vòng đời gắn với component:

- Connector có thể được tạo/hủy khi cấu hình thay đổi hoặc Tomcat restart.
- Context MBean xuất hiện khi ứng dụng deploy và có thể biến mất khi undeploy.
- Session Manager gắn với Context và có thể được tạo mới khi reload.
- Các Java Memory/GC MXBean thuộc JVM có vòng đời dài hơn nhưng tên/collector thay đổi theo JDK/GC algorithm.

### 14.1. Tại sao monitoring bị mất metric sau redeploy?

Khi WAR được redeploy, bean cũ có thể unregister và bean mới có tên/context version khác. Một collector hardcode tên bean cũ sẽ báo InstanceNotFoundException hoặc không lấy được metric.

Cách xử lý:

1. Query lại ObjectName pattern thay vì giữ handle vĩnh viễn.
2. Phân biệt metric tạm vắng mặt với giá trị 0.
3. Gắn label phiên bản deployment nếu có nhu cầu, nhưng giới hạn cardinality.
4. Cập nhật dashboard/alert để không báo sự cố giả trong khoảng ngắn redeploy đã được phê duyệt.

### 14.2. Custom MBeans của ứng dụng

Ứng dụng có thể đăng ký MBean với platform MBeanServer để công bố số liệu nghiệp vụ hoặc trạng thái nội bộ. Tomcat cũng dùng các mbeans-descriptors.xml để mô tả MBean cho các thành phần Catalina.

Khi ứng dụng tự đăng ký MBean:

- Chọn ObjectName có namespace/domain tránh trùng.
- Công bố dữ liệu tối thiểu, không lộ secret hay dữ liệu cá nhân.
- Đảm bảo read-only khi mục tiêu chỉ là quan sát.
- Unregister MBean khi ServletContext dừng để tránh rò rỉ classloader.
- Không dùng static registry ở classloader cấp container để giữ object của WAR đã undeploy.

Nếu custom MBean có operation thay đổi dữ liệu hoặc chạy shell command, việc cấp quyền remote JMX read-write có thể biến thành quyền rất lớn đối với ứng dụng. Thiết kế và review như một admin API thực thụ.

## 15. Bảo mật JMX: một phần của management plane

JMX là giao diện mạnh. Tài liệu Security Considerations của Tomcat nêu mức độ nhạy cảm của JMX gần với quyền quản trị cục bộ, và lưu ý nhiều JRE không có lockout/audit login đầy đủ cho JMX remote.

### 15.1. Những rủi ro chính

| Rủi ro | Tác động | Biện pháp |
|---|---|---|
| Port JMX mở ra Internet | Brute force, dò cấu hình, chiếm quyền runtime | Network isolation, allowlist, mTLS, VPN |
| authenticate=false | Bất kỳ client có đường mạng có thể truy cập JMX | Không dùng trên production |
| ssl=false | Credential/data không được TLS bảo vệ | Bật TLS và xác minh endpoint |
| RMI registry không bảo vệ | Có thể tạo rủi ro với stub giả mạo/tấn công registry | Registry SSL và client certificate theo hướng dẫn JDK |
| Password file lộ | Credential có thể bị tái sử dụng | Secret management, quyền file chặt, rotation |
| Cấp readwrite cho collector | Collector có thể sửa/invoke MBeans | Server-side read-only, phân tách quyền |
| manager-jmx cấp cho user thường | Truy cập JMX Proxy low-level | Không cấp nếu chỉ cần status/metrics |
| Proxy Servlet không có CSRF protections như GUI | Có thể bị lợi dụng qua phiên quản trị/browser | Không dùng browser cho script/JMX, tách account |
| ObjectName/attribute lộ secret | Rò rỉ cấu hình và dữ liệu runtime | Lọc metrics, hạn chế truy vấn và audit |
| Truststore/keystore cấu hình sai | Mất xác thực TLS hoặc kết nối thất bại | CA/trust chain, hostname, cert lifecycle |

Một số hướng dẫn mẫu trên Internet cấu hình ssl=false và authenticate=false để thử nhanh JConsole. **Đó không phải cấu hình an toàn để mở cho remote production.** Ngay cả read-only vẫn có thể lộ thông số JVM và topology không nên công khai.

### 15.2. Phân quyền theo mục tiêu

Thiết kế ba nhóm quyền khác nhau:

1. **Monitoring reader:** chỉ cần các metrics đã chọn, ưu tiên exporter/Manager status hoặc JMX readonly.
2. **Incident investigator:** cần xem MBeans chi tiết trong mạng quản trị, có danh tính riêng và logging phù hợp.
3. **Administrator/change operator:** có thể ghi attribute hoặc invoke MBean operation, phải qua change approval và audit.

Không dùng tài khoản controlRole readwrite cho một dashboard chỉ cần heap, requestCount và currentThreadsBusy.

### 15.3. Secrets và truy cập vào runtime

JMX có thể công bố runtime properties hoặc operation liên quan đến hệ thống. Cần thận trọng với:

- JVM command line arguments có thể chứa sensitive system properties.
- MBean của datasource hoặc application config có thể giữ URL/username/secret.
- User-defined MBean có thể cung cấp object nhạy cảm qua attribute.
- Log automation có thể in toàn bộ JMX query response và lộ thông tin không cần thiết.

Trước khi cấp quyền truy vấn mọi MBean cho monitoring vendor hoặc nhân sự mới, hãy đánh giá dữ liệu nào có thể đọc được và cơ chế lưu trữ/logging của client.

## 16. Troubleshooting kết nối JMX

| Triệu chứng | Nguyên nhân cần xem | Cách xử lý |
|---|---|---|
| Local JConsole không thấy Tomcat | Khác user, quyền attach, thiếu JDK tools | Kiểm tra PID và user chạy JVM; dùng JDK/JConsole phù hợp |
| java.rmi.ConnectException: Connection refused | Registry hoặc connector port chưa listen | Kiểm tra jmxremote.port, rmi.port và service |
| Registry kết nối được nhưng JConsole vẫn timeout | Stub chứa hostname/port không tới được | Kiểm tra java.rmi.server.hostname, firewall/NAT và 2 port |
| Host trong stub là localhost hoặc private IP sai | Advertised address sai | Đặt hostname có thể route từ collector |
| Authentication failed | Credential sai, thiếu permission hoặc JAAS setup sai | Kiểm tra account/trust, quyền file và JMX authentication |
| Access denied khi set/invoke | Account readonly hoặc policy chặn | Xác định có thật cần thao tác ghi không |
| SSLHandshakeException: PKIX path building failed | Client không tin CA của JMX TLS endpoint | Sửa truststore của đúng client |
| bad_certificate / certificate_required | mTLS client cert thiếu hoặc bị từ chối | Kiểm tra client keystore, EKU, CA và truststore |
| RMI registry SSL lỗi | Client không hỗ trợ registry SSL hoặc cert config sai | Đối chiếu JMX TLS config và client socket factories |
| InstanceNotFoundException | ObjectName sai hoặc bean đã unregister | QueryNames lại, kiểm tra Context/Connector đã redeploy |
| AttributeNotFoundException | Tên attribute sai hoặc bean implementation khác | Xem MBeanInfo trước khi get |
| MBean currentThreadsBusy không xuất hiện | Sai tên Connector/Executor hoặc không dùng pool như dự kiến | Query ThreadPool/Executor và cấu hình thực |
| maxThreads=-1 | Connector dùng shared Executor | Lấy giới hạn thực từ Executor MBean |
| activeSessions không khớp số user online | Session vô danh, nhiều session, clustering hoặc metric khác | Kiểm tra Session Manager và định nghĩa metric |
| JMX Proxy trả 401/403 | Không có credential hoặc thiếu role manager-jmx | Kiểm tra Manager Realm/roles và network restrictions |
| JMX Proxy trả lỗi khi get | ObjectName/att/key không khớp | Query trước, đọc MBeanInfo và CompositeData keys |
| Metrics tăng đột biến sau restart | Collector tính sai delta counter reset | Detect restart và reset counter |
| Thu metrics làm CPU tăng | Poll quá dày, queryNames rộng, dump quá nhiều MBeans | Giảm tần suất và tập MBean quan sát |

### 16.1. Quy trình triage 10 bước

1. Xác nhận Tomcat PID/instance/host và Java version đúng.
2. Kiểm tra local JMX trước nếu có quyền vào host.
3. Nếu dùng remote, xác định registry port và connector port.
4. Kiểm tra bind IP, advertised hostname và đường route từ collector.
5. Kiểm tra firewall ACL và chỉ những nguồn được cấp phép.
6. Đối chiếu TLS/mTLS, truststore và authentication.
7. Khi kết nối được, query ObjectName pattern thay vì đoán tên.
8. Đọc MBeanInfo và attribute trước khi thiết lập dashboard/alert.
9. Kiểm tra metric sau deploy/restart và theo thời gian.
10. Tắt debug không cần thiết, rà soát log/secret và ghi lại root cause.

### 16.2. Nếu không có MBean cần tìm

Đừng tự kết luận Tomcat không có chức năng đó. Có thể:

- Service/Engine domain không phải Catalina.
- Connector dùng giao thức/tên khác.
- Component chưa được kích hoạt.
- MBean được đăng ký dưới type/name khác bởi phiên bản Tomcat.
- App đã undeploy hoặc Context đã được đổi version.
- JDBC pool dùng implementation khác không công bố MBean như bạn dự đoán.

Dùng queryNames("*:*") trong một công cụ được kiểm soát để khám phá khi thật sự cần, nhưng tránh xuất toàn bộ kết quả ra HTTP/log công khai. Sau khi tìm đúng bean, thay bằng pattern cụ thể trong collector.

## 17. Ba tình huống thực hành

### 17.1. Thread busy tăng và HTTP latency tăng

Giả sử dashboard hiển thị:

~~~text
Connector: http-nio-8080
currentThreadsBusy: 180
currentThreadCount: 200
maxThreads: 200
request rate: 40 request/s
error ratio: tăng từ 0.2% lên 3%
~~~

Hãy:

1. Xác nhận MBean ThreadPool đúng Connector và không sử dụng shared Executor.
2. Kiểm tra busy threads theo nhiều mẫu liên tiếp để tránh nhiễu.
3. So sánh request rate với thời gian xử lý; thread bận cao trong khi RPS thấp có thể là blocked I/O.
4. Kiểm tra connection pool, database latency và các call tới dịch vụ ngoài.
5. Lấy thread dump theo quy trình chẩn đoán được phép, tìm WAITING/BLOCKED/stack liên quan.
6. Đọc lỗi HTTP cùng ứng dụng để nhận diện nguyên nhân.

Không vội tăng maxThreads từ 200 lên 1000. Nếu nhiều request đang chờ database pool 20 connections, tăng số thread có thể làm queue dài hơn, tăng memory và giảm hiệu năng. JMX giúp nhìn thấy triệu chứng, không tự xác định được giải pháp tối ưu.

### 17.2. Session tăng nhanh sau một đợt deploy

Giả sử Manager MBean của /shop hiển thị activeSessions tăng từ 1000 lên 5000 trong ít phút.

Các bước:

1. Xác định đây là Context/version nào; có parallel deployment không?
2. Kiểm tra sessionCounter và expiredSessions cùng activeSessions.
3. Đối chiếu traffic/new clients, login errors và cookie policy.
4. Kiểm tra ứng dụng có tạo session mới vô điều kiện qua request.getSession(true) ở mọi request không.
5. Kiểm tra session cookie Path, Domain, Secure, SameSite và proxy headers nếu browser liên tục làm mất cookie.
6. Đánh giá session timeout, session size và heap usage.

Số session tăng không đồng nghĩa lượng người dùng thực tăng. Một bug tạo session mới trên mỗi request cũng có thể tạo đồ thị tương tự.

### 17.3. Remote JMX kết nối registry được nhưng không vào MBean

Giả sử:

~~~text
JConsole -> tomcat-mgmt.example.internal:9010: OK tới registry
JConsole -> remote MBean server: timeout
Tomcat startup options:
  jmxremote.port=9010
  rmi.port=9011
  java.rmi.server.hostname=127.0.0.1
~~~

Nguyên nhân có khả năng cao: registry trả stub quảng bá 127.0.0.1:9011 cho remote client. Từ máy JConsole, 127.0.0.1 là chính máy JConsole, không phải Tomcat server.

Hướng xử lý:

1. Xác nhận advertised host trong RMI stub.
2. Chọn hostname/IP mà management client có thể route đến.
3. Bind JMX vào interface nội bộ theo chính sách.
4. Chỉ cho phép collector truy cập registry và connector ports cần thiết.
5. Giữ TLS/auth/mTLS và kiểm tra lại toàn bộ hai bước.

Không đặt java.rmi.server.hostname thành địa chỉ public và mở firewall rộng chỉ để thử sửa timeout. Làm vậy biến management plane thành một bề mặt tấn công đáng kể.

## 18. Checklist trước khi triển khai JMX production

### 18.1. Phạm vi truy cập

1. Có lý do rõ ràng cần dùng JMX, thay vì chỉ dùng Manager status hoặc exporter tối giản.
2. Đã xác định collector, jump host và nhóm vận hành được phép.
3. Remote JMX chỉ listen trên mạng quản trị, không lộ ra Internet.
4. Network ACL chỉ cho phép source IP cần thiết và các port RMI cần thiết.
5. Không có cấu hình authenticate=false hoặc ssl=false cho remote production.
6. Nếu dùng JMX Proxy, Manager được giới hạn IP/TLS và role manager-jmx chỉ dành cho quản trị được phê duyệt.
7. User manager-jmx không dùng chung với manager-gui hoặc tài khoản duyệt web thường ngày.

### 18.2. Danh tính và bảo vệ TLS

8. TLS certificate/CA đúng, client xác minh hostname và chain.
9. Với mTLS, client key/certificate và server truststore phù hợp.
10. RMI registry TLS được bảo vệ phù hợp và client hỗ trợ cấu hình đó.
11. Password file nếu dùng có quyền chỉ service account đọc, không lưu trong Git; ưu tiên authentication mạnh hơn ở production.
12. Phân tách quyền read-only cho collector và read-write cho admin.
13. Có quy trình xoay credential, certificate và thu hồi quyền.

### 18.3. Thu thập và diễn giải metrics

14. Đã khám phá ObjectName thật bằng queryNames/MBeanInfo, không hardcode tên không tồn tại.
15. Đã phân biệt ThreadPool nội bộ với shared Executor.
16. Đã xác định counter/gauge, đơn vị đo và reset behavior.
17. Dashboard nhận diện restart, redeploy và Context version.
18. Không xuất secret, token, username hay session ID ra metrics label.
19. Scrape interval và query pattern không tạo overhead không cần thiết.
20. Alert dựa trên nhiều tín hiệu và được kiểm thử với tình huống bão hòa thật.

### 18.4. Vận hành và thay đổi

21. Không gọi set/invoke trong quy trình read-only check.
22. Có tài liệu về operation được phép, hậu quả, maintenance window và rollback.
23. Có audit/log theo khả năng của hệ thống và network monitoring bổ sung.
24. Có runbook khi RMI registry port kết nối được nhưng connector port không được.
25. Sau restart hoặc nâng cấp Tomcat/JDK, xác minh kết nối, ObjectName, attributes và exporter mapping.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** JConsole kết nối được port 9010 nhưng fail sau đó. Nguyên nhân có thể nằm ở đâu?

**Đáp án gợi ý:** JMX/RMI kết nối hai bước; port của RMI connector có thể bị firewall chặn hoặc java.rmi.server.hostname trong stub trỏ sai địa chỉ. Phải kiểm tra cả registry và connector port, bind host và advertised hostname.

**Câu 2.** Tại sao manager-jmx không phù hợp cho người chỉ cần dashboard requestCount?

**Đáp án gợi ý:** Quyền manager-jmx cho phép truy cập JMX Proxy có thể set attribute và invoke MBean operation. Dùng manager-status hoặc metrics exporter chỉ đọc sẽ có phạm vi quyền hẹp hơn.

**Câu 3.** Nếu Connector maxThreads trong JMX bằng -1, có phải Tomcat bị lỗi không?

**Đáp án gợi ý:** Không nhất thiết. Connector dùng shared Executor có thể báo maxThreads=-1 vì thuộc tính maxThreads nội bộ không còn hiệu lực. Hãy xem Executor MBean và cấu hình Connector.

**Câu 4.** Một biểu đồ requestCount tăng từ 100000 lên 106000 trong 60 giây. RPS là bao nhiêu?

**Đáp án gợi ý:** Delta=6000, RPS=6000/60=100. Nếu process restart giữa hai mẫu, phải xử lý counter reset thay vì lấy hiệu bình thường.

**Câu 5.** Tại sao chạy LocalMBeanInspector bằng lệnh java ở một process mới không thấy Catalina MBeans của Tomcat?

**Đáp án gợi ý:** ManagementFactory.getPlatformMBeanServer trả MBeanServer của JVM hiện tại. Muốn truy cập Tomcat khác process phải dùng JMXConnector/attach hoặc một agent/exporter đã chạy cùng Tomcat.

**Câu 6.** JMX được bật SSL nhưng tài khoản dùng password file yếu. Có an toàn chưa?

**Đáp án gợi ý:** Chưa. TLS chỉ bảo vệ kênh truyền; còn cần authentication mạnh, quyền file, access control, network isolation, password rotation, registry SSL/mTLS và kiểm tra audit.

## 20. Kết luận

JMX cung cấp bức tranh chi tiết về JVM và nội bộ Tomcat thông qua các MBean. Những nhóm quan trọng gồm java.lang (Memory, Threading, Runtime, GC) và Catalina (ThreadPool, GlobalRequestProcessor, Manager, Connector, Executor). Đọc đúng ObjectName và attribute cho phép người vận hành phân tích thread saturation, request errors, session activity và trạng thái runtime.

Remote JMX trên JVM thông thường dựa vào RMI registry và một RMI connector, nên cần cấu hình hai cổng, bind host, advertised hostname và firewall hợp lý. Không mở management interface ra Internet; phải dùng TLS, xác thực, phân quyền và mạng quản trị. JMX Proxy Servlet trong Manager thuận tiện qua HTTP nhưng có khả năng thao tác rất mạnh, vì vậy manager-jmx không thể được coi là quyền read-only.

Khi xây giám sát, hãy đọc MBeanInfo thay vì đoán tên, phân biệt gauge/counter, phát hiện counter reset và giới hạn dữ liệu được xuất. **JMX giúp chẩn đoán và kiểm soát Tomcat; chính vì có thể kiểm soát được, nó phải được bảo vệ như một cổng quản trị quan trọng.**

## 21. Tài liệu tham khảo

- Apache Tomcat 10.1 - Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 - Manager App How-To, JMX Proxy Servlet: https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 - Security Considerations, JMX: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat 10.1 - MBeans Descriptors How-To: https://tomcat.apache.org/tomcat-10.1-doc/mbeans-descriptors-howto.html
- Apache Tomcat 10.1 - The HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - The Manager Component (HTTP sessions): https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Oracle Java 21 - Monitoring and Management Using JMX Technology: https://docs.oracle.com/en/java/javase/21/management/monitoring-and-management-using-jmx-technology.html
- Oracle Java 21 - Java SE Monitoring and Management Guide: https://docs.oracle.com/en/java/javase/21/management/
- Java SE - JMX API javax.management: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/javax/management/package-summary.html
- Java SE - JMX Remote API: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/javax/management/remote/package-summary.html
- Prometheus JMX Exporter (upstream project): https://github.com/prometheus/jmx_exporter
