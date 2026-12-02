# Thu thập access log, JMX và thread dump khi có tải

Khi một ứng dụng chạy trên Apache Tomcat chậm bất thường, tăng lỗi 5xx hoặc không còn phản hồi, cần thu thập bằng chứng trong đúng khoảng thời gian sự cố xảy ra. Ba nguồn dữ liệu bổ sung cho nhau:

- **Access log** cho biết request đã hoàn tất, status, thời gian xử lý và thread phục vụ.
- **JMX** cho biết trạng thái hiện tại và bộ đếm tích lũy của connector, thread pool, JVM, bộ nhớ, garbage collector và session.
- **Thread dump** ghi lại stack trace, trạng thái và quan hệ khóa của các thread tại thời điểm chụp.

Không nguồn nào đủ để kết luận riêng lẻ. Access log chỉ ghi request sau khi xử lý xong; JMX thường cho số liệu tổng hợp; thread dump là ảnh chụp tức thời. Khi đặt chúng trên cùng trục thời gian, ta có thể lần theo request chậm đến thread đang xử lý, rồi xác định thread đó đang chạy CPU, chờ khóa, chờ database hay chờ dịch vụ bên ngoài.

## 1. Chuẩn bị trước khi có tải

Trước khi thử tải hoặc điều tra production, xác định đúng tiến trình Tomcat, instance, connector và thư mục log. Một máy có thể chạy nhiều Tomcat hoặc JVM Java; lấy nhầm PID sẽ tạo ra bằng chứng không liên quan.

Ghi lại các thông tin sau:

| Thông tin | Mục đích |
|---|---|
| Tên instance, hostname và PID | Xác định đúng JVM cần quan sát |
| Phiên bản Tomcat và Java | Đối chiếu tên MBean, thuộc tính và công cụ tương thích |
| Connector và port đang phục vụ | Ghép số liệu JMX với access log |
| Thời điểm bắt đầu, kết thúc tải và múi giờ | Đặt các nguồn dữ liệu trên cùng trục thời gian |
| Đường dẫn access log, catalina log và GC log | Thu thập đủ dữ liệu liên quan |
| Request ID hoặc correlation ID | Ghép request qua proxy, ứng dụng và log |
| Giới hạn thread, connection và pool database | So sánh số liệu quan sát với cấu hình |

Đồng bộ thời gian giữa máy Tomcat, reverse proxy, database và hệ thống giám sát bằng NTP hoặc cơ chế tương đương. Nếu các máy lệch đồng hồ, một request có thể xuất hiện sai thứ tự khi ghép log. Ghi rõ múi giờ khi lưu mốc thời gian.

Chuẩn bị dung lượng cho log và thread dump. Đặt quyền đọc phù hợp vì log có thể chứa địa chỉ IP, URL nội bộ, tên người dùng hoặc thông tin nghiệp vụ. Không đưa token, mật khẩu, cookie phiên hay dữ liệu cá nhân vào access log chỉ để thuận tiện chẩn đoán.

## 2. Bật và thiết kế access log

Tomcat cung cấp **AccessLogValve** để ghi một bản ghi cho mỗi request. Có thể đặt valve bên trong phần tử Host trong file cấu hình server.xml. Ví dụ sau ghi địa chỉ client, thời điểm, tên thread, method, đường dẫn, giao thức, status, kích thước response, thời gian xử lý và request ID:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="%a %t %I &quot;%m %U %H&quot; %s %b %D %{X-Request-ID}i"
           rotatable="true"
           fileDateFormat=".yyyy-MM-dd"
           buffered="true" />
</Host>
~~~

Đây là phần tử minh họa để tích hợp vào Host hiện có; không thay toàn bộ cấu hình Host đang chạy. Sau khi sửa cấu hình, kiểm tra XML và áp dụng theo quy trình triển khai của môi trường. Một số thay đổi valve có thể cần khởi động lại hoặc reload đúng thành phần; xác nhận bằng cách gửi request kiểm tra và đọc file log mới.

Các token trong pattern:

| Token | Ý nghĩa |
|---|---|
| **%a** | Địa chỉ IP của peer mà Tomcat nhìn thấy |
| **%t** | Thời điểm request được ghi log |
| **%I** | Tên thread xử lý request |
| **%m** | HTTP method |
| **%U** | Đường dẫn URL, không gồm query string |
| **%H** | Phiên bản giao thức |
| **%s** | HTTP status |
| **%b** | Số byte response body; giá trị dấu gạch biểu thị không có dữ liệu theo định dạng của valve |
| **%D** | Thời gian xử lý request, tính bằng microsecond |
| **%T** | Thời gian xử lý request, tính bằng giây |
| **%{X-Request-ID}i** | Giá trị request ID nhận từ request header |

Dùng **%U** thay cho **%r** khi không cần ghi toàn bộ request line. Request line thường chứa query string; query string có thể mang email, mã định danh, token hoặc dữ liệu nhạy cảm. Nếu hệ thống cần correlation ID, nên để reverse proxy đáng tin cậy tạo hoặc chuẩn hóa header đó. Không mặc định tin header do client gửi trực tiếp.

Nếu Tomcat đứng sau load balancer hoặc reverse proxy, **%a** có thể là địa chỉ của proxy. Có thể cấu hình RemoteIpValve để Tomcat nhận diện địa chỉ client từ header chuyển tiếp, nhưng chỉ tin các proxy nằm trong danh sách tin cậy. Không bật cơ chế tin X-Forwarded-For từ mọi nguồn vì client có thể tự giả mạo địa chỉ.

AccessLogValve ghi request sau khi request hoàn tất. Một request đang treo có thể chưa xuất hiện trong file, dù nó đang chiếm thread trong thread pool. Vì vậy, khi thấy một request không có dòng log, đừng kết luận rằng request chưa đến Tomcat; hãy kiểm tra thread dump và số liệu connector trong cùng khoảng thời gian.

Cần quản lý vòng đời file log. Dùng cơ chế xoay file theo ngày hoặc chính sách log rotation của hệ điều hành, đặt thời hạn lưu giữ phù hợp, theo dõi dung lượng đĩa và kiểm tra quyền ghi của tiến trình Tomcat. Nếu bật ghi log đồng bộ hoặc tắt buffer, cân nhắc tác động I/O lên máy đang chịu tải. Sau khi cấu hình, kiểm tra tên file, múi giờ, trường dữ liệu và việc xoay file thực tế.

## 3. Quan sát Tomcat và JVM bằng JMX

JMX cho phép đọc các MBean do JVM và Tomcat công bố. Có thể dùng JConsole hoặc công cụ giám sát JMX tương thích. Trên cùng máy, kết nối local thường đơn giản hơn: chạy công cụ bằng cùng tài khoản hệ điều hành với tiến trình Tomcat và chọn đúng JVM trong danh sách local process. Cách này không cần mở cổng JMX từ mạng bên ngoài.

Các MBean hữu ích thường gặp:

| MBean hoặc nhóm MBean | Thuộc tính cần quan sát | Cách diễn giải |
|---|---|---|
| **Catalina:type=ThreadPool,name="http-nio-8080"** | currentThreadCount, currentThreadsBusy, maxThreads | Số thread hiện có, số thread đang bận và giới hạn thread của connector |
| **Catalina:type=GlobalRequestProcessor,name="http-nio-8080"** | requestCount, errorCount, processingTime, maxTime, bytesReceived, bytesSent | Số request, lỗi, tổng thời gian xử lý, thời gian lớn nhất và lưu lượng |
| **java.lang:type=Memory** | HeapMemoryUsage, NonHeapMemoryUsage | Mức sử dụng heap và non-heap |
| **java.lang:type=GarbageCollector,\*** | Collection count và collection time | Tần suất và thời gian garbage collection |
| **java.lang:type=Threading** | ThreadCount, PeakThreadCount, DaemonThreadCount | Số thread JVM và mức đỉnh |
| MBean Manager của ứng dụng | activeSessions, sessionCounter, expiredSessions nếu được công bố | Tình hình session HTTP |

Tên MBean phụ thuộc phiên bản Tomcat, loại connector và tên connector được cấu hình. Hãy duyệt danh sách MBean trên chính instance đang điều tra thay vì giả định mọi môi trường đều có tên giống ví dụ. Với connector NIO, tên thường chứa **http-nio** và port tương ứng.

Phân biệt **gauge** và **counter** khi đọc số liệu:

- **currentThreadsBusy**, **currentThreadCount** và mức heap là giá trị tại thời điểm lấy mẫu.
- **requestCount**, **errorCount**, **processingTime** và số lần GC thường là bộ đếm tích lũy từ lúc JVM hoặc thành phần khởi động.

Với bộ đếm tích lũy, lấy ít nhất hai mẫu và tính chênh lệch theo khoảng thời gian. Ví dụ, nếu requestCount tăng 12.000 trong 60 giây thì tốc độ trung bình trong khoảng đó là 200 request/giây. Nếu errorCount tăng 240 trong cùng khoảng, tỷ lệ lỗi xấp xỉ 2% trên số request mới, với điều kiện hai bộ đếm cùng phạm vi và không bị reset do restart. Không so sánh trực tiếp tổng processingTime giữa hai instance có thời gian chạy khác nhau.

Nên ghi mẫu JMX mỗi 10–30 giây trong một đợt điều tra thông thường, tùy mức tải và khả năng giám sát. Lấy mẫu quá dày không làm kết luận chính xác hơn nếu không có câu hỏi cụ thể, đồng thời có thể tạo thêm tải cho hệ thống quản lý.

### Kết nối JMX từ xa an toàn

Chỉ mở remote JMX khi thực sự cần kết nối từ máy quản trị. JMX có thể cho phép thao tác thay đổi trạng thái, vì vậy phải coi nó là giao diện quản trị có đặc quyền. Không phơi cổng JMX trực tiếp ra Internet hoặc mạng người dùng.

Có thể cấu hình các thuộc tính JVM trong CATALINA_OPTS của setenv.sh. Ví dụ dưới đây dùng một cổng RMI cố định và minh họa kết nối qua SSH tunnel:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Dcom.sun.management.jmxremote -Dcom.sun.management.jmxremote.port=9010 -Dcom.sun.management.jmxremote.rmi.port=9010 -Djava.rmi.server.hostname=127.0.0.1 -Dcom.sun.management.jmxremote.authenticate=true -Dcom.sun.management.jmxremote.ssl=true -Dcom.sun.management.jmxremote.password.file=/etc/tomcat/jmxremote.password -Dcom.sun.management.jmxremote.access.file=/etc/tomcat/jmxremote.access"
~~~

Trong ví dụ này, hostname loopback phù hợp khi client đi qua tunnel đến chính máy Tomcat. Nếu kết nối trực tiếp qua mạng quản trị, hostname RMI phải là địa chỉ mà client có thể truy cập; firewall chỉ cho phép máy quản trị cần thiết kết nối đến cổng đã chọn. RMI có thể trả địa chỉ và cổng cho client trong quá trình bắt tay, nên cấu hình hostname hoặc cổng không nhất quán thường khiến kết nối thất bại dù cổng đầu tiên đã mở.

Ví dụ file phân quyền:

~~~text
monitorRole readonly
operatorRole readwrite
~~~

File mật khẩu phải có một mật khẩu mạnh cho từng tài khoản tương ứng. Giới hạn quyền đọc file mật khẩu cho tài khoản chạy Tomcat và quản trị viên được phép. Trên Linux, thường đặt owner phù hợp và quyền chỉ owner đọc, chẳng hạn chmod 600. Không lưu mật khẩu thật trong repository, log, tài liệu dùng chung hoặc dòng lệnh có thể bị ghi lại.

Tạo SSH tunnel từ máy quản trị:

~~~sh
ssh -L 9010:127.0.0.1:9010 ops@tomcat-host
~~~

Sau đó cấu hình JConsole kết nối tới localhost:9010 và xác thực bằng tài khoản JMX. Cần chuẩn bị chứng thư và truststore phù hợp khi bật TLS; không tắt xác thực hoặc TLS để xử lý nhanh lỗi kết nối. Nếu tổ chức có hệ thống giám sát tập trung, ưu tiên dùng kênh quản trị và cơ chế quản lý bí mật đã được phê duyệt.

## 4. Thu thập thread dump khi hệ thống đang chịu tải

Thread dump là ảnh chụp các thread của JVM tại một thời điểm, gồm tên thread, trạng thái, stack trace và thông tin khóa khi có. Nó giúp xác định các thread đang thực thi, chờ monitor, chờ I/O hoặc mắc kẹt trong một lời gọi bên ngoài.

Tìm PID của đúng tiến trình Tomcat bằng công cụ quản lý tiến trình của hệ điều hành hoặc danh sách JVM. Sau đó dùng jcmd từ JDK tương thích, chạy dưới cùng tài khoản hệ điều hành với Tomcat:

~~~sh
PID=12345
for i in 1 2 3; do
  date -Is
  jcmd "$PID" Thread.print -l > "/var/tmp/tomcat-thread-$i.txt"
  sleep 10
done
~~~

Thay 12345 bằng PID thực tế. Lệnh tạo ba snapshot cách nhau 10 giây. Có thể dùng jstack với tùy chọn khóa nếu jcmd không có sẵn:

~~~sh
jstack -l 12345 > /var/tmp/tomcat-thread-01.txt
~~~

Trên Linux, gửi tín hiệu QUIT (kill -3) đến đúng PID JVM cũng yêu cầu JVM in thread dump ra standard output, thường được chuyển vào catalina.out hoặc journal tùy cách chạy service:

~~~sh
kill -3 12345
~~~

Tín hiệu này yêu cầu JVM xuất dump, không phải lệnh kill cưỡng bức. Tuy vậy, hãy xác nhận đích standard output và dung lượng log trước khi dùng vì dump có thể lớn. Không dùng kill -9 để lấy thread dump; tín hiệu đó kết thúc tiến trình và không tạo snapshot hữu ích.

Chụp nhiều dump trong lúc tải vẫn đang ổn định có giá trị hơn một snapshot đơn lẻ. Một thread ở trạng thái WAITING có thể hoàn toàn bình thường nếu nó đang chờ công việc. Nếu cùng một nhóm thread giữ nguyên stack trace qua ba lần chụp, trong khi request backlog và độ trễ tiếp tục tăng, khả năng có điểm nghẽn sẽ cao hơn. Ghi timestamp bên ngoài mỗi lần chụp để ghép với access log và JMX.

Lưu ý khi chạy trong container: PID nhìn thấy từ host có thể khác PID trong namespace của container. Chạy jcmd trong đúng container hoặc namespace, bảo đảm công cụ nhìn thấy JVM đích và có quyền attach. Nếu container chỉ chứa JRE tối giản, có thể cần dùng công cụ JDK từ môi trường chẩn đoán tương thích theo quy trình vận hành.

## 5. Đọc thread dump và tìm điểm nghẽn

Không đánh giá thread chỉ bằng trạng thái. Hãy đọc trạng thái cùng stack trace, monitor đang chờ và các snapshot kế tiếp.

| Trạng thái | Ý nghĩa thường gặp | Cách kiểm tra |
|---|---|---|
| **RUNNABLE** | Thread đang chạy hoặc đang ở trong lời gọi native/I/O | So sánh CPU của process, stack trace và các snapshot kế tiếp |
| **BLOCKED** | Thread chờ lấy intrinsic monitor đang bị thread khác giữ | Tìm dòng waiting to lock và thread đang giữ monitor |
| **WAITING** | Thread chờ vô thời hạn một điều kiện hoặc công việc | Xác định đây là worker rảnh bình thường hay chờ một thành phần không trả lời |
| **TIMED_WAITING** | Thread chờ có thời hạn, ví dụ sleep, timeout hoặc hàng đợi | Đọc stack trace và kiểm tra thời gian chờ có lặp lại bất thường không |

Một số mẫu stack trace thường gợi ý hướng điều tra:

- Nhiều thread Tomcat có tên dạng **http-nio-8080-exec-*** cùng dừng tại lời gọi JDBC hoặc **DataSource.getConnection**: kiểm tra pool database, số connection đang hoạt động, thời gian chờ lấy connection và tình trạng database.
- Nhiều thread dừng ở socket read hoặc HTTP client: kiểm tra dịch vụ đích, timeout, DNS, mạng và số kết nối đang chờ.
- Nhiều thread ở **BLOCKED** cùng chờ một monitor: tìm thread giữ khóa và đoạn mã đang giữ khóa quá lâu. Kiểm tra phần output deadlock nếu JVM phát hiện khóa vòng.
- Nhiều thread **RUNNABLE** có stack trace lặp lại trong cùng một vòng tính toán: đối chiếu CPU process và profile khi cần để xác định vòng lặp hoặc thao tác tốn CPU.
- Thread pool gần chạm **maxThreads**, còn request vẫn đến nhưng thời gian phản hồi tăng: kiểm tra các thread đang bận trong dump để tìm nguyên nhân khiến chúng không hoàn tất request.

**RUNNABLE** không đồng nghĩa chắc chắn đang tiêu thụ CPU; một số lời gọi native hoặc I/O có thể vẫn hiện trạng thái này. Ngược lại, **WAITING** không tự động là lỗi. Cần kiểm tra xu hướng qua nhiều snapshot và ghép với số liệu CPU, request rate, thread pool và thời gian xử lý.

Thread dump thường không chứa request ID của từng request. Tên thread trong access log nhờ token **%I** có thể giúp nối một request đã hoàn tất với tên thread trong dump. Với request còn treo, dòng access log có thể chưa được ghi; khi đó hãy dùng tên thread, stack trace, mốc thời gian và log ứng dụng để khoanh vùng. Không suy luận rằng một thread đang xử lý đúng một URL chỉ từ tên thread.

## 6. Ghép ba nguồn dữ liệu để chẩn đoán

Dùng một khoảng thời gian đủ rõ, chẳng hạn 2 phút trước khi tăng tải, toàn bộ giai đoạn tải cao và 2 phút sau khi tải giảm. Lập bảng mốc thời gian:

| Mốc | Access log | JMX | Thread dump |
|---|---|---|---|
| Trước tải | Status và thời gian phản hồi bình thường | Thread bận, request rate và heap làm baseline | Snapshot baseline nếu cần |
| Khi tải tăng | Request rate, status và thời gian xử lý thay đổi | currentThreadsBusy, request counter, lỗi và GC thay đổi | Chụp 3 snapshot cách nhau khoảng 10 giây |
| Khi tải giảm | Request hoàn tất muộn có thể xuất hiện | Thread bận và queue có giảm không | Chụp thêm nếu sự cố còn tiếp diễn |

Một số tình huống minh họa:

**Thread pool cạn:** access log cho thấy thời gian xử lý tăng mạnh; JMX cho thấy currentThreadsBusy duy trì sát maxThreads; thread dump cho thấy phần lớn thread đang chờ cùng một pool database hoặc một dịch vụ HTTP. Hướng xử lý là tìm nguyên nhân chờ ở pool hoặc dịch vụ đó, kiểm tra timeout và giới hạn kết nối. Tăng maxThreads ngay có thể chỉ chuyển áp lực sang database hoặc dịch vụ đích.

**Ứng dụng tiêu thụ CPU:** CPU của JVM tăng cao, nhiều thread RUNNABLE có stack trace lặp lại ở cùng một đoạn xử lý; access log cho thấy một nhóm endpoint có thời gian xử lý dài. Khoanh vùng endpoint và luồng nghiệp vụ, sau đó dùng profiler trong môi trường phù hợp để tìm phương thức tốn CPU. Thread dump giúp định hướng nhưng không thay thế profiling.

**Chờ database:** số thread bận tăng, nhiều stack trace dừng ở thao tác lấy connection hoặc thực thi truy vấn; số connection đang dùng chạm giới hạn. Đối chiếu thời gian chờ pool, slow query, lock và tải database. Nếu chỉ tăng kích thước pool ứng dụng, database có thể nhận thêm truy vấn đồng thời và chậm hơn.

**GC gây gián đoạn:** JMX cho thấy thời gian GC tăng hoặc heap thường xuyên sát ngưỡng; access log xuất hiện các đợt latency tăng cùng thời điểm. Đối chiếu GC log để phân biệt pause dài, allocation pressure và rò rỉ bộ nhớ. Thread dump đơn lẻ không đủ để kết luận nguyên nhân là GC.

Khi phân tích access log, nhóm theo endpoint, status và khoảng thời gian xử lý. Không chỉ nhìn giá trị trung bình: một số ít request rất chậm có thể bị che khuất bởi nhiều request nhanh. Nếu pipeline log hỗ trợ, tính percentile như p50, p95 và p99 theo từng endpoint và theo cửa sổ thời gian. Khi dùng JMX, tính tốc độ tăng của counter theo cùng cửa sổ; khi dùng thread dump, so sánh stack trace giữa các snapshot.

## 7. Quy trình thực hành có kiểm soát

Có thể thực hành trên một Tomcat thử nghiệm với một ứng dụng không chứa dữ liệu thật:

1. Bật AccessLogValve với pattern có **%I**, **%D** và đường dẫn **%U**; gửi một request kiểm tra và xác nhận file log có dòng mới.
2. Kết nối JConsole local, tìm MBean ThreadPool và GlobalRequestProcessor của connector đang phục vụ ứng dụng. Ghi lại currentThreadsBusy, maxThreads, requestCount và errorCount.
3. Dùng công cụ tạo tải đã được cài đặt trong môi trường thử nghiệm, bắt đầu với concurrency thấp rồi tăng dần trong giới hạn an toàn. Ghi lại chính xác thời điểm bắt đầu và kết thúc.
4. Trong khi tải ổn định, lấy JMX theo chu kỳ và chụp ba thread dump cách nhau 10 giây. Không chụp liên tục trong thời gian dài.
5. Đọc access log sau khi request hoàn tất, lọc các dòng có thời gian xử lý cao, đối chiếu tên thread và request ID nếu có.
6. Tìm các thread lặp lại cùng stack trace, kiểm tra trạng thái khóa, pool database và lời gọi mạng. Ghi lại giả thuyết cùng bằng chứng hỗ trợ hoặc bác bỏ.
7. Dừng tải, kiểm tra thread pool có trở về baseline không, lưu log và dump vào vị trí có quyền truy cập hạn chế, rồi xóa dữ liệu thử nghiệm theo chính sách lưu giữ.

Không chạy thử tải trên production nếu chưa có kế hoạch, giới hạn tải, cửa sổ thực hiện và người chịu trách nhiệm. Trong production, ưu tiên thu thập thụ động khi có sự cố; nếu cần tạo tải tái hiện, dùng môi trường staging có cấu hình gần tương đương.

## 8. Sai lầm thường gặp

- **Chỉ xem một thread dump:** một snapshot không cho biết thread đã mắc kẹt bao lâu. Lấy một chuỗi snapshot có timestamp để quan sát trạng thái lặp lại.
- **Đọc counter như tốc độ tức thời:** counter JMX thường tích lũy từ lúc khởi động. Tính delta theo thời gian và ghi nhận nếu JVM restart.
- **Mở JMX không xác thực:** cổng quản trị có thể cho phép truy cập thông tin và thao tác nhạy cảm. Dùng xác thực, TLS, firewall và tunnel hoặc mạng quản trị riêng.
- **Ghi toàn bộ query string và header nhạy cảm:** access log có thể trở thành nơi lưu token hoặc dữ liệu cá nhân. Chỉ ghi trường thật sự cần cho điều tra.
- **Tăng maxThreads khi chưa tìm nguyên nhân:** nhiều thread hơn có thể làm tăng số truy vấn đồng thời tới database hoặc dịch vụ ngoài và khiến điểm nghẽn nặng hơn.
- **Dựa vào access log để tìm request còn treo:** valve thường ghi khi request kết thúc. Dùng JMX và thread dump để thấy tình trạng đang diễn ra.
- **Không ghép múi giờ và request ID:** log từ nhiều máy có thể không khớp. Đồng bộ thời gian và chuẩn hóa correlation ID từ đầu.
- **Để log đầy đĩa:** cấu hình xoay file, thời hạn lưu giữ, cảnh báo dung lượng và quyền ghi trước khi bật log chi tiết.

## 9. Checklist thu thập sự cố

Trước khi kết thúc một lần điều tra, xác nhận đã có:

- Access log bao phủ đúng khoảng thời gian, có status, thời gian xử lý và tên thread.
- Request ID được ghi nhận nếu hệ thống có cơ chế correlation.
- JMX có ít nhất hai mẫu để tính delta cho counter và có số liệu gauge tại thời điểm tải cao.
- Ba thread dump trở lên có timestamp, lấy trong cùng giai đoạn sự cố.
- PID, phiên bản Java/Tomcat, connector, múi giờ và cấu hình giới hạn được ghi lại.
- Các file được lưu ở vị trí hạn chế quyền truy cập, không lộ bí mật và có thời hạn lưu giữ.
- Kết luận nêu rõ bằng chứng, giả thuyết còn mở và bước kiểm tra tiếp theo.

Khi báo cáo, mô tả sự cố bằng mốc thời gian và số liệu cụ thể: endpoint nào chậm, status nào tăng, thread pool bận đến mức nào, counter thay đổi ra sao và những stack trace nào lặp lại. Một kết luận tốt chỉ ra bằng chứng nối các hiện tượng với nhau, đồng thời phân biệt điều đã quan sát được với nguyên nhân vẫn cần xác minh.
