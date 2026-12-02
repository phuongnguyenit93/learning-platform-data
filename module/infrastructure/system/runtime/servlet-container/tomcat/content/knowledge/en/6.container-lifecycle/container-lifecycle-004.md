# LifecycleListener và mở rộng hành vi vòng đời

Apache Tomcat quản lý vòng đời của nhiều thành phần từ Server, Service, Connector, Engine, Host, Context đến Wrapper. Mỗi thành phần được khởi tạo, bắt đầu, dừng và hủy theo những giai đoạn có thứ tự. Tomcat cung cấp cơ chế **Lifecycle** để biểu diễn các giai đoạn đó và phát sự kiện khi trạng thái thay đổi.

LifecycleListener là điểm mở rộng cho phép một thành phần khác quan sát các sự kiện vòng đời. Nhờ listener, quản trị viên hoặc nhà phát triển có thể ghi nhận thời điểm khởi động, chuẩn bị tài nguyên phụ trợ, theo dõi việc dừng ứng dụng hoặc tích hợp hành vi quản trị phù hợp với từng giai đoạn.

Cần hiểu đúng phạm vi của cơ chế này: LifecycleListener thuộc API riêng của Tomcat, hoạt động ở cấp thành phần container và không thay thế các listener chuẩn Jakarta Servlet dùng trong ứng dụng web.

## 1. Vòng đời của một thành phần Tomcat

### 1.1. Lifecycle là gì?

Trong Tomcat, các thành phần quản lý vòng đời triển khai giao diện org.apache.catalina.Lifecycle. Giao diện này định nghĩa các thao tác và hợp đồng cơ bản như:

- init(): khởi tạo thành phần và tài nguyên cần thiết trước khi chạy.
- start(): đưa thành phần vào trạng thái hoạt động.
- stop(): dừng hoạt động và giải phóng tài nguyên runtime.
- destroy(): hủy thành phần sau khi đã dừng.
- getState() và getStateName(): đọc trạng thái hiện tại.
- addLifecycleListener(): đăng ký một listener nhận sự kiện.
- removeLifecycleListener(): gỡ listener đã đăng ký.
- findLifecycleListeners(): liệt kê các listener đang được đăng ký.

Lifecycle là một cơ chế của Tomcat. Nó không phải một phần của Jakarta Servlet API và không phải mọi class Java trong ứng dụng đều tự động có vòng đời Tomcat.

### 1.2. Những thành phần có vòng đời

Nhiều thành phần trong cây Catalina triển khai Lifecycle. Ví dụ:

| Thành phần | Phạm vi | Ví dụ hoạt động |
|---|---|---|
| Server | Toàn bộ tiến trình Tomcat | Khởi tạo và dừng các Service |
| Service | Nhóm Connector và Engine | Quản lý các thành phần thuộc Service |
| Connector | Điểm tiếp nhận kết nối | Mở và đóng endpoint mạng |
| Engine | Bộ xử lý request cấp máy chủ | Định tuyến request tới Host |
| Host | Máy chủ ảo | Quản lý các Context thuộc Host |
| Context | Một ứng dụng web | Triển khai và dừng một WAR |
| Wrapper | Một servlet trong ứng dụng | Quản lý cấu hình và instance servlet |

Không phải mọi loại thành phần đều phát cùng một tập sự kiện hoặc có cùng thời điểm chuyển trạng thái. Hành vi cụ thể phụ thuộc vào implementation và phiên bản Tomcat.

### 1.3. Các trạng thái phổ biến

Một thành phần thường đi qua những trạng thái chính sau:

| Trạng thái | Ý nghĩa |
|---|---|
| NEW | Đối tượng vừa được tạo, chưa khởi tạo |
| INITIALIZING | Đang thực hiện khởi tạo |
| INITIALIZED | Đã khởi tạo |
| STARTING_PREP | Đang chuẩn bị bắt đầu |
| STARTING | Đang khởi động |
| STARTED | Đã bắt đầu và sẵn sàng theo phạm vi của thành phần |
| STOPPING_PREP | Đang chuẩn bị dừng |
| STOPPING | Đang dừng |
| STOPPED | Đã dừng |
| DESTROYING | Đang hủy |
| DESTROYED | Đã hủy |
| FAILED | Quá trình lifecycle gặp lỗi và thành phần ở trạng thái lỗi |

Sơ đồ khái quát:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> INITIALIZING
    INITIALIZING --> INITIALIZED
    INITIALIZED --> STARTING_PREP
    STARTING_PREP --> STARTING
    STARTING --> STARTED
    STARTED --> STOPPING_PREP
    STOPPING_PREP --> STOPPING
    STOPPING --> STOPPED
    STOPPED --> DESTROYING
    DESTROYING --> DESTROYED
    STARTING --> FAILED
    STOPPING --> FAILED
~~~

Đây là sơ đồ học tập của luồng phổ biến. Một số thành phần có thể có trạng thái trung gian hoặc chuyển trạng thái khác nhau; không nên giả định mọi thành phần đều đi qua toàn bộ chuỗi giống hệt nhau.

### 1.4. Vì sao cần phân biệt start và initialized?

Khởi tạo và bắt đầu là hai giai đoạn khác nhau.

- init thường chuẩn bị cấu trúc, đọc cấu hình và tạo các đối tượng cần thiết.
- start kích hoạt hoạt động runtime, ví dụ mở endpoint hoặc bắt đầu xử lý request.
- stop ngừng hoạt động runtime nhưng thành phần vẫn có thể còn tồn tại ở trạng thái STOPPED.
- destroy giải phóng các tài nguyên cuối cùng và kết thúc vòng đời đối tượng.

Sự phân biệt này hữu ích khi viết listener. Một thao tác chỉ cần thực hiện một lần khi tạo thành phần có thể phù hợp với giai đoạn init. Một thao tác chỉ nên diễn ra khi thành phần thực sự hoạt động phù hợp hơn với giai đoạn start. Tương tự, tài nguyên chỉ được dùng khi chạy cần được dừng trước hoặc trong quá trình stop.

## 2. Lifecycle event và LifecycleListener

### 2.1. Lifecycle event là gì?

Khi một thành phần chuyển qua các giai đoạn vòng đời, Tomcat có thể phát một LifecycleEvent. Sự kiện chứa thông tin về:

- Thành phần phát sự kiện, có thể lấy qua getLifecycle().
- Loại sự kiện, lấy qua getType().
- Dữ liệu bổ sung tùy sự kiện, lấy qua getData().

LifecycleEvent là đối tượng mang thông tin. LifecycleListener là giao diện nhận và xử lý thông tin đó.

### 2.2. Giao diện LifecycleListener

Một listener tùy chỉnh triển khai org.apache.catalina.LifecycleListener và cài đặt phương thức lifecycleEvent():

~~~java
public interface LifecycleListener {
    void lifecycleEvent(LifecycleEvent event);
}
~~~

Tomcat gọi phương thức này khi thành phần mà listener đăng ký phát sự kiện. Listener có thể kiểm tra loại event, xác định thành phần nguồn và thực hiện hành động tương ứng.

Ví dụ, cùng một listener được gắn ở cấp Server có thể nhận sự kiện từ Server. Nếu được cấu hình ở cấp Context, listener quan sát vòng đời của Context đó. Phạm vi quan sát phụ thuộc vào nơi đăng ký listener.

### 2.3. Các sự kiện thường gặp

Tên event được định nghĩa bằng các hằng trong Lifecycle. Một số loại thường gặp:

| Event | Thời điểm khái quát | Ứng dụng có thể thực hiện |
|---|---|---|
| BEFORE_INIT_EVENT | Trước khi init | Ghi nhận bắt đầu khởi tạo |
| AFTER_INIT_EVENT | Sau khi init | Ghi nhận thành phần đã khởi tạo |
| BEFORE_START_EVENT | Trước khi start | Kiểm tra điều kiện hoặc chuẩn bị phụ trợ |
| START_EVENT | Trong giai đoạn bắt đầu | Ghi nhận hoạt động start |
| AFTER_START_EVENT | Sau khi start | Ghi nhận thành phần đã bắt đầu |
| BEFORE_STOP_EVENT | Trước khi stop | Chuẩn bị dừng tác vụ phụ trợ |
| STOP_EVENT | Trong giai đoạn dừng | Ghi nhận hoạt động stop |
| AFTER_STOP_EVENT | Sau khi stop | Xác nhận thành phần đã dừng |
| BEFORE_DESTROY_EVENT | Trước khi destroy | Ghi nhận bắt đầu giải phóng |
| AFTER_DESTROY_EVENT | Sau khi destroy | Ghi nhận kết thúc vòng đời |
| PERIODIC_EVENT | Khi thành phần phát sự kiện định kỳ | Thực hiện kiểm tra nhẹ theo chu kỳ |

Một số phiên bản hoặc thành phần còn sử dụng các event như CONFIGURE_START_EVENT, CONFIGURE_STOP_EVENT, STARTING_EVENT, STOPPING_PREP_EVENT và STOPPING_EVENT. Hãy tham chiếu API của đúng phiên bản Tomcat đang chạy trước khi phụ thuộc vào một event cụ thể.

Không phải tất cả event đều xuất hiện cho mọi component. Listener nên xử lý các loại event mà nó thực sự cần và bỏ qua các event khác.

### 2.4. Một event có thể chứa thông tin gì?

Ví dụ, khi nhận event, listener có thể đọc:

~~~java
Lifecycle component = event.getLifecycle();
String eventType = event.getType();
Object eventData = event.getData();

String componentName = component.getClass().getName();
~~~

eventData có thể là null hoặc chứa dữ liệu phụ thuộc vào event. Không nên ép kiểu eventData theo một giả định chung cho mọi event. Chỉ đọc dữ liệu khi tài liệu của event cụ thể xác định kiểu và ý nghĩa của nó.

## 3. LifecycleListener nằm ở đâu trong Tomcat?

### 3.1. Gắn listener vào các thành phần container

Tomcat cho phép khai báo listener bằng phần tử Listener trong cấu hình container. Ví dụ gắn một listener vào Server trong server.xml:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">

    <Listener
        className="com.example.tomcat.StartupAuditListener" />

    <Service name="Catalina">
        <!-- Connector và Engine -->
    </Service>

</Server>
~~~

Ví dụ này đăng ký listener ở cấp Server. Listener sẽ quan sát vòng đời của Server mà nó được gắn vào.

Tùy loại thành phần và cấu hình, listener cũng có thể được khai báo tại các phạm vi như Engine, Host hoặc Context. Chọn đúng phạm vi rất quan trọng:

- Server: quan sát vòng đời tổng thể của instance Tomcat.
- Engine: quan sát một Engine.
- Host: quan sát một virtual host.
- Context: quan sát một ứng dụng web cụ thể.

Không đặt listener ở phạm vi rộng hơn nhu cầu. Listener gắn vào Server quan sát vòng đời của Server; nó không tự động nhận event do Engine, Host hoặc Context phát ra. Nếu cần quan sát các thành phần đó, hãy đăng ký listener ở từng phạm vi tương ứng.

### 3.2. Listener class phải nằm trong classpath của Tomcat

Listener khai báo trong server.xml được Tomcat nạp trong quá trình cấu hình container. Vì vậy, class của listener phải có sẵn với class loader dùng để nạp thành phần container.

Một cách triển khai thông dụng là đóng gói listener thành JAR và đặt trong:

~~~text
$CATALINA_BASE/lib/
~~~

Tomcat cũng có thể nạp thư viện từ CATALINA_HOME/lib, nhưng thư viện đặt tại HOME có thể được chia sẻ bởi nhiều instance dùng chung bộ cài đặt. Nếu listener chỉ dành cho một instance, BASE/lib thường là phạm vi phù hợp hơn.

Không nên chỉ đặt JAR listener trong WEB-INF/lib của một WAR rồi mong đợi phần tử Listener trong server.xml tìm thấy class đó. WEB-INF/lib thuộc class loader của ứng dụng web; listener ở cấp container được nạp trước hoặc ngoài phạm vi class loader của ứng dụng.

Khi biên dịch listener tùy chỉnh, có thể khai báo dependency Tomcat Catalina ở scope provided để dùng API khi biên dịch nhưng không đóng gói lại các thư viện container vào JAR listener:

~~~xml
<dependency>
    <groupId>org.apache.tomcat</groupId>
    <artifactId>tomcat-catalina</artifactId>
    <version>11.0.x</version>
    <scope>provided</scope>
</dependency>
~~~

Thay version minh họa bằng phiên bản Tomcat mục tiêu. Vì LifecycleListener là API riêng của Tomcat, cần biên dịch và kiểm thử với phiên bản tương thích; không coi đây là API portable giữa mọi servlet container.

### 3.3. Listener cấu hình khác listener trong ứng dụng

Một listener cấu hình trong server.xml có thể chạy trước khi ứng dụng web được triển khai. Listener đó phục vụ hành vi ở cấp container.

Ngược lại, ServletContextListener được đăng ký trong ứng dụng web và chỉ nhận các callback trong vòng đời của web application. Nó thuộc Jakarta Servlet API và thường được khai báo bằng annotation hoặc web.xml.

Hai loại listener phục vụ hai phạm vi khác nhau. Chọn đúng loại giúp tránh phụ thuộc vào API riêng của Tomcat trong mã nguồn ứng dụng thông thường.

## 4. Viết một LifecycleListener tùy chỉnh

### 4.1. Mục tiêu ví dụ

Giả sử đội vận hành muốn ghi nhận thời điểm một thành phần Tomcat bắt đầu và dừng. Listener sẽ ghi tên class của thành phần cùng loại event vào Java Util Logging.

Listener chỉ quan sát và ghi log. Nó không thay đổi cấu hình Connector, không can thiệp request và không tạo thread nền.

### 4.2. Mã nguồn listener

~~~java
package com.example.tomcat;

import java.util.logging.Logger;

import org.apache.catalina.Lifecycle;
import org.apache.catalina.LifecycleEvent;
import org.apache.catalina.LifecycleListener;

public final class StartupAuditListener implements LifecycleListener {

    private static final Logger LOGGER =
            Logger.getLogger(StartupAuditListener.class.getName());

    public StartupAuditListener() {
        // Constructor không thực hiện công việc nặng.
    }

    @Override
    public void lifecycleEvent(LifecycleEvent event) {
        String type = event.getType();
        Lifecycle component = event.getLifecycle();

        if (Lifecycle.BEFORE_START_EVENT.equals(type)
                || Lifecycle.AFTER_START_EVENT.equals(type)
                || Lifecycle.BEFORE_STOP_EVENT.equals(type)
                || Lifecycle.AFTER_STOP_EVENT.equals(type)) {

            LOGGER.info(() ->
                    "component=" + component.getClass().getName()
                    + ", lifecycleEvent=" + type);
        }
    }
}
~~~

Một số điểm trong ví dụ:

- Class triển khai LifecycleListener của Tomcat.
- lifecycleEvent là callback được Tomcat gọi.
- getType() cho biết loại sự kiện.
- getLifecycle() cho biết đối tượng phát sự kiện.
- Listener chỉ xử lý bốn event mà nó quan tâm.
- Logger ghi nhận event mà không phụ thuộc vào System.out.

Trong môi trường thực tế, có thể bổ sung mã định danh instance hoặc tên component nếu ứng dụng có cách lấy thông tin đó đáng tin cậy. Tránh ghi thông tin nhạy cảm hoặc toàn bộ cấu hình có secret vào log.

### 4.3. Đóng gói và triển khai

Quy trình triển khai cơ bản:

1. Tạo một dự án Java nhỏ chứa class listener.
2. Khai báo dependency tomcat-catalina đúng phiên bản mục tiêu với scope provided.
3. Biên dịch và đóng gói class thành JAR.
4. Đặt JAR vào CATALINA_BASE/lib của instance cần sử dụng.
5. Thêm phần tử Listener với className trùng tên đầy đủ của class vào server.xml.
6. Khởi động hoặc restart instance theo quy trình vận hành.
7. Kiểm tra log để xác nhận class được nạp và event được phát.

Nếu Tomcat báo không tìm thấy class, hãy kiểm tra package, tên class, vị trí JAR và quyền đọc file. Nếu xuất hiện lỗi liên kết class hoặc method, hãy kiểm tra JAR được biên dịch với phiên bản Tomcat nào và có đang nạp nhầm nhiều phiên bản API hay không.

### 4.4. Kết quả log minh họa

Khi Server bắt đầu, listener có thể ghi log tương tự:

~~~text
INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=before_start

INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=after_start
~~~

Khi dừng:

~~~text
INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=before_stop

INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=after_stop
~~~

Tên class và số lượng event thực tế phụ thuộc vào component, cấu hình và phiên bản. Nếu cùng một class listener được khai báo ở nhiều phạm vi, mỗi instance listener sẽ ghi event của component nơi nó được gắn; ví dụ log trên chỉ minh họa event của StandardServer.

## 5. Dùng LifecycleListener để mở rộng hành vi

### 5.1. Quan sát và audit vòng đời

Một trường hợp dùng phổ biến là ghi nhận các mốc:

- Instance bắt đầu khởi tạo.
- Server hoặc Context bắt đầu.
- Connector bắt đầu nhận kết nối.
- Ứng dụng được dừng để triển khai lại.
- Thành phần được hủy.

Thông tin này có thể hỗ trợ điều tra sự cố khởi động, đối chiếu thời điểm deploy và phân tích thứ tự dừng thành phần.

Nên ghi rõ loại component và event type. Chỉ ghi một dòng “Tomcat started” có thể không đủ khi một instance chứa nhiều Host và Context.

### 5.2. Chuẩn bị tài nguyên phụ trợ

Một listener có thể khởi tạo tài nguyên phụ trợ khi thành phần sắp hoạt động, nếu tài nguyên đó thực sự thuộc trách nhiệm của listener.

Ví dụ:

- Kiểm tra sự hiện diện của file cấu hình ngoài.
- Khởi tạo một adapter nội bộ nhẹ.
- Đăng ký trạng thái instance với một thành phần quản trị cục bộ.
- Chuẩn bị một tài nguyên chỉ được sử dụng trong thời gian component hoạt động.

Cần phân biệt kiểm tra điều kiện với thực hiện công việc nghiệp vụ. Listener không nên trở thành nơi khởi tạo toàn bộ dependency của mọi ứng dụng.

### 5.3. Dọn dẹp khi dừng

Khi thành phần dừng, listener có thể giải phóng tài nguyên mà chính listener đã tạo, chẳng hạn đóng một handle, hủy đăng ký cục bộ hoặc dừng một executor do nó sở hữu.

Quy tắc quan trọng là chỉ giải phóng tài nguyên do listener quản lý. Không tự đóng connection pool, executor hoặc resource mà ứng dụng hay container khác đang sở hữu.

Nếu tài nguyên cần được dọn dẹp ngay cả khi startup thất bại giữa chừng, hãy thiết kế logic cleanup có thể gọi an toàn nhiều lần và xử lý trạng thái khởi tạo một phần.

### 5.4. Tác vụ định kỳ

Một số Lifecycle component có thể phát PERIODIC_EVENT trong quá trình hoạt động nền. Listener có thể dùng event này cho kiểm tra nhẹ như cập nhật một chỉ số hoặc xác minh trạng thái cục bộ.

Không nên coi PERIODIC_EVENT là một scheduler chính xác. Chu kỳ phát event phụ thuộc cơ chế background processing và cấu hình của component. Không dùng nó cho deadline, lịch nghiệp vụ hoặc tác vụ cần đảm bảo chạy đúng một lần.

Nếu cần scheduler riêng, phải quản lý đầy đủ vòng đời executor: tạo, dừng nhận việc mới, chờ hoặc hủy tác vụ đang chạy và giải phóng thread khi component dừng.

### 5.5. Giới hạn của listener

LifecycleListener nhận biết sự kiện và thực hiện callback. Nó không tự động:

- Thay thế logic nội bộ của StandardServer, StandardContext hoặc Connector.
- Chèn xử lý vào từng HTTP request.
- Thay thế Filter hoặc Valve.
- Quản lý vòng đời servlet theo Jakarta Servlet API.
- Tạo một cơ chế deploy ứng dụng mới.
- Đảm bảo một tác vụ bên ngoài hoàn thành thành công chỉ vì callback đã được gọi.

Nếu cần can thiệp request, hãy xem xét Filter hoặc Valve theo đúng phạm vi. Nếu cần triển khai xác thực, hãy xem xét Realm hoặc cơ chế bảo mật phù hợp. Nếu cần tích hợp logic ứng dụng, hãy dùng API của ứng dụng hoặc framework thay vì gắn mọi nghiệp vụ vào lifecycle listener.

## 6. Phân biệt các loại listener trong hệ sinh thái Tomcat

Tên gọi “listener” xuất hiện ở nhiều tầng. Chúng không cùng giao diện và không nhận cùng loại sự kiện.

| Loại | API | Phạm vi | Mục đích |
|---|---|---|---|
| LifecycleListener | org.apache.catalina.LifecycleListener | Thành phần Tomcat | Quan sát init/start/stop/destroy |
| ContainerListener | org.apache.catalina.ContainerListener | Cây Container Catalina | Nhận event về container hoặc child được thêm/xóa |
| ServletContextListener | jakarta.servlet.ServletContextListener | Một web application | Nhận callback khi ServletContext khởi tạo và hủy |
| ServletRequestListener | jakarta.servlet.ServletRequestListener | Một HTTP request | Nhận callback khi request bắt đầu và kết thúc trong web application |
| HttpSessionListener | jakarta.servlet.http.HttpSessionListener | Một HTTP session | Nhận callback khi session được tạo và hủy |
| ServletContextAttributeListener | jakarta.servlet.ServletContextAttributeListener | Attribute của ServletContext | Theo dõi thêm, thay đổi, xóa attribute |

### 6.1. LifecycleListener và ContainerListener

LifecycleListener quan sát chuyển trạng thái vòng đời của một thành phần. ContainerListener quan sát sự kiện của cây Container, ví dụ một child container được thêm hoặc xóa.

Ví dụ:

- Server bắt đầu hoạt động: LifecycleListener phù hợp.
- Một Context được thêm vào Host: ContainerListener có thể phù hợp.
- Một ứng dụng web khởi tạo ServletContext: ServletContextListener phù hợp.

Không nên dùng LifecycleListener để suy luận mọi thay đổi cấu trúc cây container nếu sự kiện cụ thể thuộc ContainerListener.

### 6.2. LifecycleListener và ServletContextListener

ServletContextListener là listener chuẩn Jakarta Servlet:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationStartupListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Chuẩn bị tài nguyên ở phạm vi ứng dụng web.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Giải phóng tài nguyên do ứng dụng quản lý.
    }
}
~~~

Listener này được đăng ký trong ứng dụng, ví dụ bằng @WebListener hoặc khai báo trong WEB-INF/web.xml. Nó phù hợp khi cần khởi tạo hoặc dọn dẹp tài nguyên thuộc riêng ứng dụng web.

Không cần dùng org.apache.catalina.LifecycleListener chỉ để biết ứng dụng đã khởi tạo ServletContext. ServletContextListener cung cấp callback chuẩn và ít phụ thuộc vào API riêng của Tomcat hơn.

### 6.3. Chọn đúng extension point

Có thể dùng bảng định hướng:

| Nhu cầu | Extension point phù hợp |
|---|---|
| Theo dõi Server/Context start và stop | LifecycleListener |
| Theo dõi child Container được thêm hoặc xóa | ContainerListener |
| Khởi tạo resource của một web application | ServletContextListener |
| Kiểm tra hoặc biến đổi HTTP request/response ở tầng ứng dụng | Servlet Filter |
| Can thiệp request tại tầng Catalina/container | Valve |
| Xác thực danh tính theo Realm | Realm và cấu hình bảo mật |
| Quản lý tài nguyên dùng chung theo JNDI | Naming Resource và cơ chế quản lý resource phù hợp |

Chọn extension point dựa trên nơi sự kiện xảy ra và quyền sở hữu tài nguyên. Điều này giúp giảm coupling và tránh dùng API riêng của Tomcat trong logic nghiệp vụ.

## 7. Các LifecycleListener có sẵn trong Tomcat

Tomcat cung cấp một số listener phục vụ vận hành. Ví dụ thường gặp trong tài liệu cấu hình:

| Listener | Vai trò khái quát |
|---|---|
| VersionLoggerListener | Ghi thông tin phiên bản và môi trường Tomcat khi khởi động |
| JreMemoryLeakPreventionListener | Thực hiện một số biện pháp phòng tránh memory leak liên quan đến JRE |
| GlobalResourcesLifecycleListener | Khởi tạo hoặc tích hợp các global JNDI resources |
| ThreadLocalLeakPreventionListener | Hỗ trợ giảm nguy cơ rò rỉ ThreadLocal khi ứng dụng được dừng và khởi động lại |

Ví dụ cấu hình listener có sẵn:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">

    <Listener
        className="org.apache.catalina.startup.VersionLoggerListener" />

    <Listener
        className="org.apache.catalina.core.JreMemoryLeakPreventionListener" />

    <Service name="Catalina">
        <!-- Các thành phần khác -->
    </Service>

</Server>
~~~

Ví dụ trên minh họa cách khai báo. Trước khi bật listener có sẵn, cần đọc tài liệu đúng phiên bản để biết vị trí cấu hình, thuộc tính hỗ trợ và tác động của nó. Không thêm tất cả listener vào mọi môi trường chỉ vì chúng có sẵn.

## 8. Thứ tự sự kiện và các lưu ý về vận hành

### 8.1. Thời điểm đăng ký quyết định event có thể nhận

Nếu listener được khai báo trong cấu hình trước khi component khởi tạo, nó có thể nhận những event sớm của component đó.

Nếu đăng ký listener bằng addLifecycleListener() sau khi component đã khởi tạo hoặc đã bắt đầu, listener không được phát lại các event quá khứ. Nó chỉ nhận các event tiếp theo sau thời điểm đăng ký.

Vì vậy, nếu cần quan sát BEFORE_INIT_EVENT hoặc BEFORE_START_EVENT, phải đăng ký listener đủ sớm. Với listener khai báo trong server.xml, hãy chọn đúng component và vị trí cấu hình.

### 8.2. Callback chạy đồng bộ trong luồng phát event

Lifecycle callback thường được gọi trong quá trình component thực hiện chuyển trạng thái. Vì vậy, listener có thể ảnh hưởng trực tiếp thời gian khởi động hoặc dừng.

Không nên thực hiện các việc sau trong callback:

- Gọi dịch vụ mạng có timeout dài.
- Chờ database hoặc message broker phản hồi không giới hạn.
- Chạy truy vấn lớn hoặc tác vụ batch.
- Chờ một thread khác có thể đang chờ lifecycle tiếp tục.
- Tạo thread nền không có cơ chế shutdown.
- Ghi log đồng bộ tới một hệ thống từ xa chậm.

Nếu callback mất nhiều thời gian, quá trình start hoặc stop của Tomcat có thể bị kéo dài. Nếu listener ném exception không được xử lý, quá trình chuyển trạng thái có thể bị ảnh hưởng tùy điểm phát event và implementation. Hãy xử lý lỗi dự kiến trong listener, ghi log đủ ngữ cảnh và thiết kế callback ngắn gọn.

### 8.3. Thiết kế idempotent

Một listener có thể nhận nhiều loại event trong cùng một vòng đời và có thể được sử dụng cho nhiều component. Không nên giả định callback chỉ được gọi một lần cho toàn bộ tiến trình.

Nếu listener tạo resource, hãy quản lý trạng thái rõ ràng:

- Chỉ tạo resource khi chưa tồn tại.
- Chỉ đóng resource do listener sở hữu.
- Cho phép cleanup chạy an toàn nếu resource chưa được tạo hoàn chỉnh.
- Xử lý tình huống một component stop rồi start lại nếu kiến trúc cho phép.
- Không dùng một biến static toàn cục để đại diện cho nhiều instance Tomcat.

Idempotency giúp listener tránh tạo trùng scheduler, đăng ký lặp hoặc đóng tài nguyên nhiều lần.

### 8.4. Tránh giữ tham chiếu gây memory leak

Listener có thể sống lâu hơn ứng dụng web nếu được đăng ký ở cấp Server hoặc Engine. Nếu listener giữ tham chiếu đến class loader, ServletContext, class của ứng dụng hoặc object của Context đã dừng, nó có thể ngăn garbage collector thu hồi class loader.

Không lưu tham chiếu ứng dụng vào static field của listener cấp Server nếu không có lý do rõ ràng. Khi ứng dụng dừng, hãy gỡ listener hoặc xóa dữ liệu tham chiếu nếu listener đã đăng ký callback động cho các đối tượng con.

### 8.5. Tách log theo trách nhiệm

Listener có thể dùng Java Util Logging hoặc hệ thống logging đã được cấu hình. Nên ghi:

- Loại event.
- Tên class của component.
- Tên instance hoặc context nếu có thể xác định an toàn.
- Thời điểm.
- Kết quả xử lý hoặc lỗi.

Không ghi password, token, private key hoặc toàn bộ cấu hình chứa secret. Tránh ghi một dòng log cho mọi event ở mức quá chi tiết trong production nếu nó tạo lượng log lớn.

## 9. Kiểm thử LifecycleListener

Một listener tùy chỉnh nên được kiểm thử theo cả hai khía cạnh: nhận đúng event và không làm hỏng lifecycle của container.

### 9.1. Kiểm tra cấu hình

- JAR có nằm trong CATALINA_BASE/lib hoặc vị trí classpath phù hợp không?
- Class có public no-argument constructor không?
- Giá trị className trong server.xml có đúng package và class không?
- Phiên bản Tomcat dùng để biên dịch có tương thích với runtime không?
- Có JAR Tomcat API bị đóng gói trùng vào listener JAR không?

### 9.2. Kiểm tra hành vi

1. Khởi động Tomcat và kiểm tra log event khởi động.
2. Xác nhận listener ghi đúng component nguồn.
3. Dừng Tomcat theo cách bình thường và kiểm tra event dừng.
4. Nếu listener gắn ở Context, triển khai lại ứng dụng và quan sát event của Context.
5. Thử khởi động lại ứng dụng để kiểm tra listener không tạo resource trùng.
6. Kiểm tra thời gian start/stop không tăng bất thường.
7. Kiểm tra lỗi class loading và lỗi callback trong log.

Không nên cố tình làm listener ném exception trên production để thử khả năng phục hồi. Nếu cần kiểm thử lỗi, hãy thực hiện trong môi trường thử nghiệm và xác định rõ tác động tới trạng thái component.

### 9.3. Chẩn đoán khi không thấy event

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
|---|---|---|
| ClassNotFoundException | JAR không ở classpath container | Kiểm tra BASE/lib và tên class |
| NoClassDefFoundError | Thiếu dependency hoặc phiên bản API không tương thích | Kiểm tra dependency và runtime version |
| Không có log event | Listener chưa được cấu hình hoặc gắn sai phạm vi | Kiểm tra server.xml và component nguồn |
| Chỉ thấy event stop, không thấy start | Listener được đăng ký sau khi component đã start | Đăng ký sớm hơn |
| Tomcat khởi động chậm | Callback thực hiện công việc blocking | Đo thời gian và rút gọn callback |
| Context reload gây tăng bộ nhớ | Listener giữ tham chiếu tới class loader hoặc tài nguyên ứng dụng | Kiểm tra static reference và cleanup |
| Event xuất hiện nhiều lần | Listener nhận event từ nhiều component hoặc nhiều lần start/stop | Ghi component class và event type |

## 10. Ví dụ thiết kế listener quản lý một tài nguyên

Giả sử listener cần tạo một adapter nhẹ khi Server bắt đầu và đóng adapter đó khi Server dừng. Đây là ví dụ minh họa nguyên tắc sở hữu tài nguyên; trong production, adapter phải có timeout và hành vi lỗi được xác định rõ.

~~~java
package com.example.tomcat;

import java.util.logging.Level;
import java.util.logging.Logger;

import org.apache.catalina.Lifecycle;
import org.apache.catalina.LifecycleEvent;
import org.apache.catalina.LifecycleListener;

public final class ResourceLifecycleListener
        implements LifecycleListener {

    private static final Logger LOGGER =
            Logger.getLogger(ResourceLifecycleListener.class.getName());

    private ResourceAdapter adapter;

    @Override
    public synchronized void lifecycleEvent(LifecycleEvent event) {
        String type = event.getType();

        if (Lifecycle.AFTER_START_EVENT.equals(type)) {
            startAdapter();
        } else if (Lifecycle.BEFORE_STOP_EVENT.equals(type)) {
            stopAdapter();
        } else if (Lifecycle.AFTER_DESTROY_EVENT.equals(type)) {
            stopAdapter();
        }
    }

    private void startAdapter() {
        if (adapter != null) {
            return;
        }

        ResourceAdapter candidate = null;
        try {
            candidate = new ResourceAdapter();
            candidate.start();
            adapter = candidate;
            LOGGER.info("Resource adapter started");
        } catch (Exception ex) {
            if (candidate != null) {
                try {
                    candidate.close();
                } catch (Exception cleanupException) {
                    ex.addSuppressed(cleanupException);
                }
            }
            adapter = null;
            LOGGER.log(Level.SEVERE,
                    "Unable to start resource adapter", ex);
        }
    }

    private void stopAdapter() {
        if (adapter == null) {
            return;
        }

        try {
            adapter.close();
            LOGGER.info("Resource adapter stopped");
        } catch (Exception ex) {
            LOGGER.log(Level.WARNING,
                    "Unable to stop resource adapter cleanly", ex);
        } finally {
            adapter = null;
        }
    }
}
~~~

ResourceAdapter là class minh họa do ứng dụng tự định nghĩa, không phải class có sẵn trong Tomcat. Ví dụ này thể hiện một số nguyên tắc:

- Chỉ tạo adapter khi chưa có.
- Đồng bộ hóa các thao tác trên trạng thái nội bộ.
- Dọn dẹp khi component bắt đầu dừng và khi bị destroy.
- Không để exception dự kiến thoát khỏi callback mà không được ghi nhận.
- Không tạo tài nguyên mà listener không sở hữu.

Trong hệ thống thật, cần cân nhắc liệu tài nguyên này nên thuộc về Server, Service hay một ứng dụng web. Nếu tài nguyên chỉ phục vụ một ứng dụng, ServletContextListener hoặc lifecycle của framework ứng dụng thường là lựa chọn tự nhiên hơn.

Ví dụ đóng tài nguyên tạm trong nhánh lỗi để tránh rò rỉ nếu start thất bại giữa chừng. Trong hệ thống thật, cần bảo đảm close() an toàn sau khi khởi tạo một phần và không che mất exception gốc. Mọi thao tác cleanup nên an toàn khi được gọi nhiều lần.

## 11. Quy trình chọn và triển khai LifecycleListener

Có thể áp dụng quy trình sau khi muốn mở rộng hành vi vòng đời Tomcat:

1. **Xác định sự kiện cần quan sát.** Là khởi tạo Server, start Connector, deploy Context hay destroy ứng dụng?
2. **Chọn đúng extension point.** LifecycleListener cho vòng đời container; ServletContextListener cho vòng đời ứng dụng; ContainerListener cho thay đổi cây container.
3. **Chọn phạm vi đăng ký.** Server, Engine, Host hay Context tùy mục tiêu.
4. **Xác định quyền sở hữu tài nguyên.** Listener chịu trách nhiệm tạo và giải phóng những gì?
5. **Thiết kế callback ngắn.** Tránh mạng, database, chờ đồng bộ và tác vụ nặng trong lifecycle thread.
6. **Đóng gói đúng classpath.** Đặt JAR ở BASE/lib và dùng API tương thích.
7. **Cấu hình Listener.** Khai báo className trong cấu hình của component phù hợp.
8. **Kiểm thử start/stop/reload.** Xác nhận event, cleanup, idempotency và thời gian phản hồi.
9. **Giám sát production.** Theo dõi log, lỗi callback, thời gian khởi động và tài nguyên còn sót sau redeploy.

## 12. Kết luận

Lifecycle là hợp đồng vòng đời của các thành phần Tomcat. Nó biểu diễn các giai đoạn init, start, stop và destroy, đồng thời phát sự kiện để thành phần mở rộng có thể quan sát những thay đổi đó.

LifecycleListener là extension point cấp container của Tomcat. Nó hữu ích cho audit, quan sát, chuẩn bị tài nguyên phụ trợ và cleanup theo vòng đời. Listener cần được đăng ký ở đúng phạm vi, đặt trong classpath của container, tương thích với phiên bản Tomcat và có callback ngắn, an toàn khi chạy nhiều lần.

Khi xử lý vòng đời của một web application, hãy cân nhắc ServletContextListener. Khi theo dõi thay đổi trong cây Catalina, hãy cân nhắc ContainerListener. Khi xử lý HTTP request, hãy dùng Filter hoặc Valve phù hợp. Chọn đúng cơ chế giúp phần mở rộng dễ vận hành và giảm phụ thuộc vào implementation riêng của Tomcat khi không cần thiết.

## Tài liệu tham khảo

- [Apache Tomcat 11 API – Lifecycle](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Lifecycle.html): giao diện vòng đời, trạng thái và các hằng sự kiện.
- [Apache Tomcat 11 API – LifecycleListener](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/LifecycleListener.html): hợp đồng callback của listener.
- [Apache Tomcat 11 API – LifecycleEvent](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/LifecycleEvent.html): dữ liệu và loại sự kiện vòng đời.
- [Apache Tomcat 11 – Listeners Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html): các listener có sẵn và cách cấu hình.
- [Jakarta Servlet API – ServletContextListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener): listener chuẩn cho vòng đời ServletContext.

