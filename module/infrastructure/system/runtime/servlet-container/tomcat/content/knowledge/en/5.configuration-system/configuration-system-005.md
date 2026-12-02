# logging.properties và cấu hình JULI

Apache Tomcat cần ghi lại những gì xảy ra trong container và trong từng ứng dụng web: quá trình khởi động, triển khai WAR, lỗi kết nối, exception của Servlet, thay đổi vòng đời và hoạt động của các thành phần nội bộ. Nếu log không được cấu hình đúng, người vận hành có thể thấy ứng dụng trả về lỗi nhưng không biết request dừng ở Connector, Catalina, Filter hay mã nghiệp vụ. Log quá nhiều cũng gây tốn dung lượng, làm tăng I/O và khiến tín hiệu quan trọng bị chìm trong dữ liệu nhiễu.

Tomcat sử dụng JULI làm hệ thống logging mặc định. JULI dựa trên API java.util.logging (JUL) của Java và bổ sung khả năng cấu hình theo classloader, phù hợp với môi trường có nhiều web application cùng chạy trong một JVM. File cấu hình toàn cục thường là CATALINA_BASE/conf/logging.properties. Hiểu logger, level, handler, formatter và cách JULI phân tách log giúp ta kiểm soát nơi ghi, định dạng, mức chi tiết và thời gian lưu log.

## 1. JULI là gì và giải quyết vấn đề nào?

JULI là hệ thống logging được đóng gói cùng Tomcat. Phần logging nội bộ của Tomcat sử dụng facade thuộc package org.apache.juli.logging và được nối với java.util.logging. Điều này cho phép Tomcat sử dụng một API logging ổn định trong khi vẫn có thể cấu hình nơi nhận và cách định dạng log.

Java cung cấp java.util.logging (JUL) với các thành phần cơ bản:

| Thành phần | Vai trò |
|---|---|
| Logger | Tạo log record theo tên category, ví dụ org.apache.catalina.startup |
| LogRecord | Chứa sự kiện log, level, message, thời gian, logger name và exception nếu có |
| Level | Xác định mức độ chi tiết hoặc nghiêm trọng |
| Handler | Nhận log record và ghi ra console, file hoặc đích khác |
| Formatter | Chuyển log record thành chuỗi hoặc định dạng đầu ra |
| Filter | Lọc log record theo điều kiện bổ sung |
| LogManager | Quản lý logger và cấu hình logging trong JVM |

JULI thay thế LogManager mặc định bằng org.apache.juli.ClassLoaderLogManager. Điểm quan trọng là LogManager này hiểu nhiều classloader trong cùng một Tomcat. Một web application có thể có cấu hình JUL riêng, còn Tomcat vẫn giữ cấu hình logging nội bộ của container. Khi ứng dụng bị undeploy, JULI được Tomcat thông báo để giải phóng các tham chiếu liên quan đến classloader của ứng dụng, giúp giảm nguy cơ giữ lại classloader cũ và gây memory leak khi redeploy.

JULI không có nghĩa mọi thư viện logging trong mọi ứng dụng đều tự động dùng chung cấu hình logging.properties. Ứng dụng có thể dùng Logback, Log4j hoặc framework khác. Nếu thư viện ứng dụng ghi trực tiếp hoặc gián tiếp qua java.util.logging thì một phần JUL được chia sẻ trong JVM và cần xem xét tương tác classloader. Cấu hình JULI không thay thế file cấu hình riêng của Logback hay Log4j.

## 2. Các lớp cấu hình logging trong Tomcat

Với cấu hình mặc định, JULI có thể đọc cấu hình ở hai phạm vi:

1. **Toàn cục:** file CATALINA_BASE/conf/logging.properties. Startup script của Tomcat đặt system property java.util.logging.config.file để chỉ đến file này.
2. **Theo web application:** file WEB-INF/classes/logging.properties nằm bên trong ứng dụng. JULI có thể nạp cấu hình riêng cho classloader của web application.

Khi không tìm thấy hoặc không đọc được file cấu hình toàn cục, Java có thể quay về file logging.properties mặc định trong Java runtime. Vì vậy, nếu log của Tomcat không xuất hiện ở vị trí dự kiến, cần xác minh đường dẫn cấu hình thực tế thay vì giả định Tomcat luôn đọc file trong CATALINA_HOME.

### Hai system property khởi tạo JULI

Các startup script chuẩn của Tomcat thiết lập hai thuộc tính quan trọng:

~~~text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=<CATALINA_BASE>/conf/logging.properties
~~~

Thuộc tính thứ nhất chọn LogManager của JULI. Thuộc tính thứ hai chỉ định file cấu hình toàn cục. Khi khởi chạy Tomcat bằng công cụ khác, chẳng hạn jsvc, IDE, service wrapper tùy chỉnh hoặc một script riêng, cần bảo đảm các thuộc tính này được thiết lập trước khi Java khởi tạo logging system. Nếu LogManager mặc định đã được khởi tạo quá sớm, việc đặt property sau đó không bảo đảm JULI được kích hoạt đúng.

Với bản cài tiêu chuẩn, nên giữ startup script của Tomcat và cấu hình CATALINA_BASE đúng cách. Khi tự viết lệnh khởi chạy, hãy đối chiếu command line của tiến trình Java để xác minh hai property có mặt.

### Vị trí file và ý nghĩa CATALINA_BASE

Ví dụ một instance có:

~~~text
/opt/tomcat/
├── bin/
├── lib/
└── ...

/srv/tomcat/shop/
├── conf/
│   ├── server.xml
│   └── logging.properties
├── logs/
├── temp/
├── webapps/
└── work/
~~~

Trong ví dụ này, cấu hình logging toàn cục nằm ở /srv/tomcat/shop/conf/logging.properties và các handler có thể ghi vào /srv/tomcat/shop/logs. Nếu chạy nhiều instance bằng nhiều CATALINA_BASE, mỗi instance có thể có cấu hình và thư mục log riêng, dù cùng dùng một CATALINA_HOME.

## 3. Đọc cấu trúc của logging.properties

logging.properties là file Java Properties. Mỗi dòng thường có dạng:

~~~properties
ten-thuoc-tinh = gia-tri
~~~

Dòng bắt đầu bằng # là comment. Một giá trị dài có thể tiếp tục sang dòng sau bằng dấu gạch chéo ngược ở cuối dòng. Tên thuộc tính phải khớp chính xác; sai tên hoặc sai class handler có thể khiến handler không được tạo.

File mặc định của Tomcat thường có ba nhóm cấu hình:

- Danh sách handler sẽ được tạo.
- Thuộc tính riêng của từng handler.
- Cấu hình logger/category: level, handler và quan hệ với logger cha.

Ví dụ rút gọn:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2localhost.org.apache.juli.AsyncFileHandler.level = ALL
2localhost.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = WARNING
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8

org.apache.catalina.startup.Catalina.level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler
~~~

Đây là ví dụ minh họa cách tách log container và log Host localhost. Cần điều chỉnh theo tên Engine, Host, context, phiên bản Tomcat và chính sách lưu log của môi trường. Nếu dùng cấu hình mặc định được cung cấp trong bản phân phối, hãy chỉnh sửa có kiểm soát và lưu lại bản gốc để đối chiếu.

### handlers và .handlers

Thuộc tính handlers khai báo các handler được JULI khởi tạo từ cấu hình. Thuộc tính .handlers chỉ định danh sách handler gắn với root logger của classloader/cấu hình tương ứng. Vì vậy, hai thuộc tính này không hoàn toàn thay thế nhau.

Logger có thể có handler riêng. Một logger không có handler riêng có thể chuyển log lên logger cha theo quy tắc parent handlers. Trong JULI, mặc định logger đã có handler sẽ không chuyển tiếp lên logger cha; có thể điều chỉnh bằng thuộc tính loggerName.useParentHandlers. Cần hiểu quan hệ này để tránh ghi một message nhiều lần vào console và file.

### Prefix để tạo nhiều handler cùng loại

JULI mở rộng cú pháp JUL bằng cách cho phép đặt prefix bắt đầu bằng chữ số và kết thúc bằng dấu chấm trước tên class handler. Ví dụ:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
~~~

Ba tên này tạo ba instance handler độc lập của cùng một class. Nhờ vậy, Tomcat có thể ghi log Catalina, localhost và Manager vào các file riêng với prefix, retention và level khác nhau. Prefix là tên định danh trong file cấu hình; chữ số không phải priority hay log level.

## 4. Logger và tên category trong Tomcat

Logger nhận diện nguồn phát log bằng tên. Tên thường theo package hoặc category của thành phần. Ví dụ:

| Logger | Phạm vi log thường gặp |
|---|---|
| org.apache.catalina.startup.Catalina | Khởi tạo và điều phối startup/shutdown |
| org.apache.catalina.core | Thành phần lõi Catalina |
| org.apache.catalina.session | Quản lý session |
| org.apache.coyote | Xử lý giao thức và Connector |
| org.apache.tomcat.util.net | Lớp mạng và endpoint |
| org.apache.catalina.util.LifecycleBase | Chuyển trạng thái vòng đời của component |

Tên logger thường phân cấp theo dấu chấm. Cấu hình level cho org.apache.catalina có thể ảnh hưởng đến các logger con nếu chúng không đặt level riêng. Khi cần debug một vấn đề cụ thể, hãy cấu hình đúng category hẹp nhất có thể thay vì bật FINEST cho toàn bộ Tomcat.

### Logger của một web application

Tomcat có thể tạo category riêng cho Context. Ví dụ ứng dụng /shop trong Engine Catalina và Host localhost có logger dạng:

~~~properties
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].handlers = 2localhost.org.apache.juli.AsyncFileHandler
~~~

Tên category thực tế phụ thuộc tên Engine, Host và context path. Ứng dụng ROOT có context path rỗng nên tên category cũng khác ứng dụng có context path /shop.

Các lời gọi jakarta.servlet.ServletContext.log(...) được Tomcat chuyển vào category theo Engine, Host và Context. Trong triển khai Tomcat, log dạng chuỗi được ghi ở mức INFO; lời gọi có Throwable được ghi ở mức SEVERE. API này đơn giản và không cung cấp đầy đủ khả năng điều khiển level như java.util.logging.Logger.

## 5. Log level và cách lọc sự kiện

JUL có các mức logging sau, từ chi tiết nhất đến nghiêm trọng nhất:

| Level | Ý nghĩa sử dụng |
|---|---|
| ALL | Cho phép mọi mức log |
| FINEST | Chi tiết rất sâu, thường phục vụ debug nội bộ |
| FINER | Thông tin debug chi tiết |
| FINE | Debug thông thường |
| CONFIG | Thông tin cấu hình |
| INFO | Sự kiện vận hành bình thường |
| WARNING | Tình huống bất thường cần chú ý |
| SEVERE | Lỗi nghiêm trọng |
| OFF | Tắt log |

Một log record chỉ được ghi nếu vượt qua các điều kiện lọc liên quan. Cần phân biệt:

- Level ở logger quyết định logger có tạo/chấp nhận record ở mức đó hay không.
- Level ở handler quyết định handler có nhận record ở mức đó hay không.
- Filter có thể loại bỏ record theo điều kiện khác.

Ví dụ, nếu logger được đặt FINE nhưng handler chỉ nhận INFO, các log FINE không xuất hiện trong file. Muốn bật debug, cần kiểm tra cả logger và handler đích.

~~~properties
org.apache.catalina.session.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Không nên bật ALL hoặc FINEST trên toàn bộ hệ thống trong production lâu dài. Các logger nội bộ có thể phát ra lượng dữ liệu lớn, ghi nhiều thông tin nhạy cảm hoặc làm tăng I/O. Hãy bật trong phạm vi hẹp, tái hiện lỗi trong một khoảng thời gian ngắn rồi đưa level về mức bình thường.

## 6. Handler: nơi nhận và ghi log

Handler quyết định log record được đưa đến đâu. Tomcat sử dụng các handler JUL chuẩn và các handler bổ sung của JULI.

| Handler | Công dụng |
|---|---|
| java.util.logging.ConsoleHandler | Ghi log ra System.err/console |
| org.apache.juli.FileHandler | Ghi log vào file, hỗ trợ cấu hình buffer và xoay vòng theo ngày |
| org.apache.juli.AsyncFileHandler | Xếp log vào queue rồi ghi file ở luồng nền |
| java.util.logging.SocketHandler | Gửi log qua socket đến endpoint hỗ trợ JUL |
| java.util.logging.MemoryHandler | Giữ tạm record trong bộ nhớ trước khi chuyển cho handler đích |

Với cấu hình mặc định, Tomcat thường dùng AsyncFileHandler cho các file log nội bộ. AsyncFileHandler kế thừa thuộc tính của FileHandler và bổ sung cơ chế queue để luồng ứng dụng không phải trực tiếp thực hiện mọi thao tác ghi file.

### Thuộc tính thường dùng của FileHandler

| Thuộc tính | Ý nghĩa |
|---|---|
| directory | Thư mục ghi log; Tomcat thường dùng ${catalina.base}/logs |
| prefix | Phần đầu tên file, ví dụ catalina. hoặc localhost. |
| suffix | Phần cuối tên file, thường là .log |
| rotatable | Nếu true, chuyển sang file ngày mới ở lần ghi đầu tiên sau nửa đêm |
| maxDays | Số ngày giữ file; giá trị nhỏ hơn hoặc bằng 0 giữ vô thời hạn |
| encoding | Charset dùng để ghi log, thường chọn UTF-8 |
| level | Ngưỡng level mà handler nhận |
| formatter | Class chuyển record thành nội dung file |
| filter | Class lọc record |
| bufferSize | Cấu hình buffer ghi file |

Khi rotatable=true, tên file thường theo mẫu prefix + ngày yyyy-MM-dd + suffix. Ví dụ:

~~~text
catalina.2026-11-28.log
localhost.2026-11-28.log
manager.2026-11-28.log
~~~

Xoay vòng của FileHandler là theo ngày, không phải theo kích thước file. Một ngày có lượng request rất lớn vẫn có thể tạo file lớn. maxDays kiểm soát số ngày giữ file do handler quản lý, không phải giới hạn dung lượng tổng theo GB. Nếu yêu cầu retention theo dung lượng hoặc theo chính sách tập trung, cần phối hợp hệ thống log bên ngoài và giám sát dung lượng đĩa.

### FileHandler và AsyncFileHandler

FileHandler ghi log qua writer và có thể cấu hình buffer. bufferSize=0 sử dụng buffering mặc định của hệ thống; giá trị âm buộc flush sau mỗi lần ghi; giá trị dương chỉ định buffer bổ sung. Flush mỗi lần ghi giảm độ trễ trước khi log xuất hiện trên đĩa nhưng làm tăng I/O.

AsyncFileHandler đưa log record vào queue và ghi file bất đồng bộ. Cách này giảm công việc I/O trên thread ghi log, nhưng tạo ra một giới hạn bộ nhớ và hành vi khi queue đầy. Trong Tomcat 11, thuộc tính hệ thống org.apache.juli.AsyncMaxRecordCount mặc định là 10000 record trên toàn hệ thống JULI; org.apache.juli.AsyncOverflowDropType quyết định cách xử lý khi queue đầy. Mặc định, record mới có thể bị loại bỏ khi queue quá tải. Chế độ chặn thread ghi log có thể giảm mất log nhưng cũng có thể làm chậm request hoặc thread ứng dụng.

Vì vậy, async không có nghĩa log luôn được ghi ngay lập tức hoặc không bao giờ mất. Nếu hệ thống ghi log chậm hơn tốc độ sinh log trong thời gian dài, cần xử lý nguyên nhân như đĩa chậm, dung lượng đầy, handler quá tải hoặc log level quá chi tiết. Chỉ thay đổi chính sách queue sau khi hiểu tác động lên latency và độ đầy đủ của log.

## 7. Formatter: định dạng bản ghi

Formatter chuyển LogRecord thành nội dung mà người vận hành đọc hoặc hệ thống thu thập có thể phân tích. Một số formatter của JULI:

- OneLineFormatter: ghi thông tin trên một dòng, thuận tiện grep và đọc trong terminal.
- VerbatimFormatter: ghi nội dung message gần như nguyên văn, không thêm nhiều trường phụ.
- JdkLoggerFormatter: định dạng gọn theo phong cách JUL.
- JsonFormatter: tạo đầu ra JSON trong các phiên bản Tomcat có cung cấp formatter này.

Ví dụ cấu hình ConsoleHandler:

~~~properties
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
~~~

Với log JSON, cần xác minh formatter có trong đúng phiên bản Tomcat đang chạy và kiểm thử đầu ra với hệ thống thu thập log. Không giả định mọi formatter có sẵn ở mọi nhánh Tomcat. Khi tích hợp log aggregator, nên thống nhất timestamp, timezone, tên service, môi trường, logger, level, thread và correlation ID để việc tìm kiếm thuận tiện.

## 8. Cấu hình log toàn cục cho Tomcat

File CATALINA_BASE/conf/logging.properties thường chứa cấu hình cho Catalina, Host, Manager và Host Manager. Cần xác định ứng dụng nào thực sự được cài trên instance để không tạo handler thừa.

### Phân tách log Catalina và localhost

Trong cấu hình mặc định, catalina handler nhận log ở phạm vi container. Handler localhost thường nhận log liên quan đến Host localhost và các Context bên dưới. Các handler manager và host-manager có thể tách riêng log của hai ứng dụng quản trị.

Ví dụ:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           3manager.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1catalina.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

2localhost.org.apache.juli.AsyncFileHandler.level = ALL
2localhost.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

3manager.org.apache.juli.AsyncFileHandler.level = ALL
3manager.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
3manager.org.apache.juli.AsyncFileHandler.prefix = manager.
3manager.org.apache.juli.AsyncFileHandler.maxDays = 14
3manager.org.apache.juli.AsyncFileHandler.encoding = UTF-8

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].handlers = \
    3manager.org.apache.juli.AsyncFileHandler
~~~

Ví dụ trên lược bỏ một số logger và handler thường có trong file mặc định. Khi sử dụng, hãy xác nhận tên Host/Engine thực tế và giữ cấu hình cho các ứng dụng quản trị cần thiết. Đặt .handlers chỉ có catalina handler nghĩa là root logger không tự ghi thêm một bản vào ConsoleHandler. ConsoleHandler vẫn có thể được khai báo để logger khác gắn trực tiếp, nếu cần.

### Bật log chi tiết cho một thành phần

Nếu cần xem chuyển trạng thái lifecycle:

~~~properties
org.apache.catalina.util.LifecycleBase.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Nếu cần điều tra session:

~~~properties
org.apache.catalina.session.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Không nên thêm các dòng này vĩnh viễn khi không còn điều tra. Sau khi thu thập đủ dữ liệu, khôi phục INFO hoặc level phù hợp với chính sách.

## 9. Cấu hình JULI riêng cho web application

Một ứng dụng có thể đặt logging.properties trong WEB-INF/classes. JULI sử dụng classloader của ứng dụng để nạp cấu hình này. Nhờ vậy, các ứng dụng khác trong cùng Tomcat có thể giữ mức log và handler riêng.

Ví dụ cấu hình cho một ứng dụng:

~~~properties
handlers = org.apache.juli.AsyncFileHandler

org.apache.juli.AsyncFileHandler.level = ALL
org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
org.apache.juli.AsyncFileHandler.prefix = ${classloader.webappName}.
org.apache.juli.AsyncFileHandler.maxDays = 14
org.apache.juli.AsyncFileHandler.encoding = UTF-8
org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

.level = INFO
~~~

Trong ví dụ, property ${classloader.webappName} được JULI thay bằng tên web application. JULI còn hỗ trợ các placeholder ${classloader.hostName} và ${classloader.serviceName}. Các placeholder này có ý nghĩa khi classloader hỗ trợ interface WebappProperties, như web application classloader của Tomcat.

Không phải mọi framework logging đều đọc WEB-INF/classes/logging.properties. Cấu hình này áp dụng cho JULI/JUL của classloader tương ứng. Nếu ứng dụng dùng Logback, cần cấu hình logback.xml; nếu dùng Log4j2, cần cấu hình log4j2.xml hoặc cơ chế tương ứng của thư viện.

### Ví dụ dùng java.util.logging trong mã ứng dụng

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

public class OrderService {
    private static final Logger LOG =
            Logger.getLogger(OrderService.class.getName());

    public void processOrder(String orderId) {
        LOG.info(() -> "Start processing order " + orderId);

        try {
            // Thực hiện xử lý đơn hàng.
        } catch (RuntimeException ex) {
            LOG.log(Level.SEVERE,
                    "Unable to process order " + orderId, ex);
            throw ex;
        }
    }
}
~~~

Logger lấy tên từ class để cấu hình package/class có thể áp dụng theo phân cấp. Dùng lambda cho message tốn chi phí tạo chuỗi khi level INFO bị tắt. Khi ghi exception, truyền Throwable vào log method để formatter có thể ghi stack trace; không chỉ nối ex.getMessage() vào message.

### Chọn giữa JUL, ServletContext.log và framework ứng dụng

| Cách ghi log | Điểm phù hợp | Giới hạn cần biết |
|---|---|---|
| java.util.logging.Logger | Ứng dụng nhỏ hoặc cần dùng trực tiếp JULI | Cấu hình theo classloader cần được kiểm tra; API và handler theo JUL |
| ServletContext.log | Thông báo đơn giản gắn với Context | Ít khả năng tùy chỉnh level và định tuyến |
| Logback/Log4j2 | Ứng dụng cần structured logging, filter, rolling policy hoặc tích hợp framework | Có cấu hình, dependency và vòng đời riêng; phải quản lý classloader và appender |

Không nên cấu hình nhiều framework bridge chồng chéo mà không kiểm soát. Ví dụ, nếu SLF4J bridge sang JUL và JUL lại được chuyển ngược về SLF4J, có thể tạo vòng lặp logging. Kiểm tra dependency tree và kiến trúc bridge trước khi triển khai.

## 10. Phân biệt log nội bộ, console và access log

Tomcat có nhiều nguồn log khác nhau. Không phải tất cả đều được điều khiển bởi logging.properties.

| Nguồn log | Nội dung | Cơ chế cấu hình |
|---|---|---|
| catalina log | Startup, shutdown, lỗi và hoạt động container | JULI trong logging.properties |
| localhost log | Log của Host/Context theo cấu hình logger | JULI trong logging.properties |
| manager/host-manager log | Hoạt động ứng dụng quản trị | JULI trong logging.properties |
| catalina.out trên Unix-like | Nội dung stdout/stderr của tiến trình Tomcat | Startup script, service manager hoặc container runtime |
| Access log | Method, URI, status, bytes, thời gian xử lý | AccessLogValve trong server.xml/Context |
| Log framework ứng dụng | Log nghiệp vụ từ Logback, Log4j2 hoặc framework khác | File cấu hình riêng của framework |

### catalina.out không phải catalina.YYYY-MM-DD.log

Trên Unix-like, stdout và stderr của Tomcat thường được startup script chuyển vào catalina.out. File này có thể chứa System.out, System.err, uncaught exception hoặc thread dump. Trong khi đó, catalina.YYYY-MM-DD.log là file do handler JULI ghi theo cấu hình.

Nếu cấu hình JULI ghi cùng message ra ConsoleHandler và AsyncFileHandler, message có thể xuất hiện ở cả catalina.out và catalina log. Khi vận hành production, hãy xem xét bỏ ConsoleHandler nếu stdout đã được thu thập theo cách khác để tránh lưu hai bản giống nhau.

### Access log là AccessLogValve

Access log ghi một dòng cho mỗi HTTP request hoặc theo cấu hình Valve. Nó thường chứa client address, method, request URI, status code, response bytes và thời gian xử lý. AccessLogValve có cấu hình riêng, không phải logger của JULI.

Ví dụ cấu hình AccessLogValve trong Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
~~~

Pattern phải được chọn theo yêu cầu điều tra và quyền riêng tư. Nếu ghi query string, cookie hoặc header tùy chỉnh, cần đánh giá nguy cơ lộ token và dữ liệu cá nhân. Access log giúp trả lời request nào đã đến server và phản hồi ra sao; application log giải thích logic nghiệp vụ bên trong request.

## 11. Cấu hình logging cho production

Mục tiêu của cấu hình production là giữ được sự kiện cần điều tra, giới hạn chi phí ghi log và bảo vệ dữ liệu. Một baseline có thể gồm:

1. Đặt log directory dưới CATALINA_BASE hoặc mount volume riêng có quyền phù hợp.
2. Dùng UTF-8 để tránh lỗi encoding khi có tiếng Việt hoặc dữ liệu đa ngôn ngữ.
3. Chọn INFO cho logger thông thường; bật WARNING/SEVERE khi cần tập trung lỗi.
4. Dùng FINE có thời hạn và trong phạm vi logger cụ thể khi điều tra.
5. Thiết lập maxDays theo yêu cầu lưu trữ và quy định của tổ chức.
6. Giám sát dung lượng đĩa, tốc độ tăng log và lỗi ghi file.
7. Chỉ giữ handler cho những ứng dụng thực sự triển khai trên instance.
8. Tránh ghi trùng console và file nếu hệ thống thu thập log đã lưu cả hai.
9. Đồng bộ timestamp/timezone và thêm request/correlation ID ở tầng ứng dụng hoặc proxy.
10. Thu thập log ra hệ thống tập trung nếu cần tìm kiếm xuyên nhiều instance.

### Ví dụ chính sách retention

Giả sử hệ thống yêu cầu giữ log nội bộ 30 ngày:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
~~~

Nếu file log chứa dữ liệu cần lưu lâu hơn theo quy định, không nên chỉ tăng maxDays vô hạn trên máy ứng dụng. Hãy chuyển log cần thiết sang kho lưu trữ tập trung có kiểm soát quyền truy cập, mã hóa, retention và audit.

### Quyền truy cập và dữ liệu nhạy cảm

Thư mục logs cần cho phép tài khoản chạy Tomcat tạo và ghi file. Người dùng không liên quan không nên có quyền đọc rộng rãi. Quyền quá rộng có thể làm lộ thông tin nội bộ; quyền quá chặt khiến handler không mở được file và log bị mất.

Không ghi password, access token, session ID, private key, authorization header hoặc toàn bộ dữ liệu request nếu không có nhu cầu được phê duyệt. Dữ liệu trong exception message cũng có thể chứa thông tin nhạy cảm. Hãy log định danh kỹ thuật đã được kiểm soát, không log bí mật.

### Container và stdout/stderr

Trong container, nhiều nền tảng thu thập stdout/stderr của process. Có thể chọn ConsoleHandler và cấu hình formatter phù hợp để đẩy log ra luồng chuẩn, sau đó để runtime hoặc agent thu thập. Nếu đồng thời ghi file trong container, cần quyết định file có được mount ra volume hay không; nếu không, log có thể mất khi container bị thay thế.

Nếu triển khai trên Kubernetes hoặc nền tảng tương tự, nên ưu tiên quy ước logging của nền tảng: log ra stdout/stderr, metadata môi trường/service được thêm bởi collector, retention được quản lý ở backend. Đừng mặc định mọi file trong container sẽ tồn tại sau khi pod bị xóa.

## 12. Chẩn đoán lỗi logging.properties và JULI

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không có catalina log | File cấu hình không đọc được, handler sai class hoặc không có quyền ghi | Kiểm tra startup log, property config.file, thư mục logs và quyền service |
| Log chỉ xuất hiện trong catalina.out | ConsoleHandler hoạt động nhưng file handler không khởi tạo hoặc không ghi được | Kiểm tra handler class, directory, permission và lỗi mở file |
| Log bị ghi hai lần | Console và file cùng nhận record; logger vừa có handler riêng vừa propagate lên parent | Kiểm tra handlers, .handlers và useParentHandlers |
| Không thấy FINE/FINEST | Logger hoặc handler vẫn đặt INFO trở lên | Kiểm tra cả logger.level và handler.level |
| Log ứng dụng không dùng cấu hình mong muốn | Ứng dụng dùng Logback/Log4j2 thay vì JUL hoặc file đặt sai vị trí | Xác định logging API/framework thực tế và file config tương ứng |
| Không có log riêng theo webapp | JULI chưa được bật hoặc WEB-INF/classes/logging.properties không được nạp | Kiểm tra system properties, classloader và tên file |
| File log tăng quá nhanh | Bật level quá chi tiết hoặc ứng dụng log trong vòng lặp/request dày | Thu hẹp logger, giảm level, kiểm tra tần suất và retention |
| Không xóa file cũ | maxDays không đặt đúng, handler không quản lý file đó hoặc retention do hệ thống khác quản lý | Kiểm tra tên handler, maxDays và cơ chế rotation thực tế |
| Log bị trễ hoặc thiếu khi tải cao | Async queue quá tải, I/O chậm hoặc ổ đĩa đầy | Kiểm tra queue policy, tốc độ ghi, dung lượng và lỗi handler |
| Tiếng Việt bị lỗi ký tự | Encoding của handler/collector không thống nhất | Đặt encoding UTF-8 và kiểm tra toàn tuyến thu thập |

### Bật debug của ClassLoaderLogManager

Để điều tra việc JULI đọc cấu hình theo classloader, có thể bật property:

~~~text
-Dorg.apache.juli.ClassLoaderLogManager.debug=true
~~~

Thông tin debug ngắn được gửi ra System.err. Chỉ bật khi cần chẩn đoán và tắt sau khi đã xác định vấn đề; thông tin này không thay thế log ứng dụng thông thường.

### Kiểm tra system properties của tiến trình

Khi Tomcat chạy, cần xem đúng tiến trình Java đang phục vụ ứng dụng. Dùng công cụ phù hợp với môi trường để kiểm tra command line hoặc JVM system properties, chẳng hạn jcmd khi được cài và có quyền truy cập.

~~~bash
jcmd <PID> VM.system_properties
~~~

Tìm hai property:

~~~text
java.util.logging.manager
java.util.logging.config.file
~~~

Nếu Tomcat được chạy bằng service manager, hãy kiểm tra cấu hình service và tiến trình service. Biến môi trường của một terminal khác không chứng minh tiến trình Tomcat đang dùng cùng giá trị.

## 13. Thay đổi cấu hình và xác minh sau khi triển khai

logging.properties được đọc khi logging system khởi tạo. Đối với thay đổi handler, đường dẫn file hoặc cấu hình classloader, cách triển khai dễ dự đoán nhất là cập nhật file theo quy trình kiểm soát và khởi động lại Tomcat trong cửa sổ bảo trì phù hợp. Không giả định mọi thay đổi trong file sẽ tự động được nạp ngay khi lưu.

Quy trình kiểm tra:

1. Sao lưu file logging.properties hiện tại.
2. Thay đổi một nhóm cấu hình nhỏ, ghi rõ mục tiêu và handler/logger bị tác động.
3. Kiểm tra cú pháp properties, tên class handler, directory và quyền ghi.
4. Khởi động lại Tomcat nếu thay đổi yêu cầu nạp lại LogManager/handler.
5. Kiểm tra startup log để phát hiện lỗi tạo handler hoặc lỗi mở file.
6. Tạo một sự kiện kiểm thử có chủ đích ở level phù hợp.
7. Xác nhận record xuất hiện đúng file, đúng định dạng và không bị ghi trùng.
8. Kiểm tra access log riêng nếu mục tiêu là theo dõi HTTP request.
9. Theo dõi dung lượng file và CPU/I/O sau thay đổi.
10. Nếu có vấn đề, khôi phục bản cấu hình trước đó và xác minh lại.

Ví dụ kiểm tra đơn giản bằng Java:

~~~java
import java.util.logging.Logger;

public class LoggingCheck {
    private static final Logger LOG =
            Logger.getLogger(LoggingCheck.class.getName());

    public static void main(String[] args) {
        LOG.info("JULI configuration check");
    }
}
~~~

Đoạn mã này chỉ kiểm tra JUL trong JVM nơi nó chạy. Để xác minh cấu hình của Tomcat, cần tạo log từ đúng ứng dụng hoặc thành phần chạy bên trong Tomcat, vì classloader và cấu hình có thể khác một chương trình Java độc lập.

## 14. Thực hành: tách log cho một web application

Giả sử Tomcat có Host localhost và ứng dụng /shop. Yêu cầu là:

- Log nội bộ Catalina tiếp tục ghi vào catalina log.
- Log category của Context /shop được ghi vào file riêng.
- File log ứng dụng giữ 14 ngày.
- Log dùng UTF-8 và một dòng để dễ tìm kiếm.

Có thể cấu hình handler trong CATALINA_BASE/conf/logging.properties:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2shop.org.apache.juli.AsyncFileHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2shop.org.apache.juli.AsyncFileHandler.level = ALL
2shop.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2shop.org.apache.juli.AsyncFileHandler.prefix = shop.
2shop.org.apache.juli.AsyncFileHandler.maxDays = 14
2shop.org.apache.juli.AsyncFileHandler.encoding = UTF-8
2shop.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].handlers = \
    2shop.org.apache.juli.AsyncFileHandler
~~~

Sau khi áp dụng, kiểm tra tên Engine và Host khớp cấu hình thực tế. Gọi endpoint thử nghiệm trong /shop và kiểm tra file shop.YYYY-MM-DD.log. Nếu ứng dụng ghi qua Logback hoặc Log4j2, cấu hình JULI này không tự chuyển các record của framework sang file shop; khi đó phải cấu hình appender tương ứng hoặc dùng cơ chế bridge có kiểm soát.

## 15. Những nguyên tắc cần nhớ

- JULI là logging mặc định của Tomcat, dựa trên java.util.logging và có ClassLoaderLogManager để hỗ trợ cấu hình theo web application.
- Cấu hình toàn cục thường nằm trong CATALINA_BASE/conf/logging.properties; cấu hình JUL của web application có thể nằm trong WEB-INF/classes/logging.properties.
- Logger xác định category và level; handler xác định đích ghi; formatter xác định định dạng record.
- Cả logger level và handler level đều ảnh hưởng việc record có xuất hiện hay không.
- AsyncFileHandler ghi bất đồng bộ qua queue; queue quá tải có thể làm mất record theo overflow policy.
- FileHandler hỗ trợ xoay vòng theo ngày và retention theo số ngày; đây không phải cơ chế giới hạn kích thước file.
- AccessLogValve là cơ chế riêng cho HTTP access log, không được điều khiển bằng logging.properties.
- Console output/catalina.out khác file catalina log do JULI ghi.
- Cấu hình production cần giới hạn dữ liệu nhạy cảm, quyền file, retention, dung lượng và log duplication.
- Khi thay đổi cấu hình, phải xác minh bằng log phát ra từ đúng JVM và classloader của Tomcat.

## Tài liệu tham khảo

- [Apache Tomcat 11 - Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 - FileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/FileHandler.html)
- [Apache Tomcat 11 - AsyncFileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/AsyncFileHandler.html)
- [Apache Tomcat 11 - ClassLoaderLogManager Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/ClassLoaderLogManager.html)
- [Apache Tomcat 11 - System Properties](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
