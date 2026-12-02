# Khởi tạo, start, stop và destroy của thành phần Tomcat

Apache Tomcat quản lý vòng đời của nhiều thành phần từ cấp server đến từng ứng dụng web. Các thao tác **init**, **start**, **stop** và **destroy** đưa thành phần qua những trạng thái xác định: khởi tạo tài nguyên, bắt đầu phục vụ, ngừng phục vụ và giải phóng tài nguyên. Tomcat phối hợp vòng đời của Server, Service, Engine, Host, Context, Wrapper, Connector và các thành phần liên quan để một request chỉ được nhận khi hạ tầng cần thiết đã sẵn sàng.

Vòng đời nội bộ của container có liên quan tới vòng đời Servlet nhưng hai khái niệm không đồng nhất. Tomcat khởi động Connector và container; khi một web application được khởi động, container mới khởi tạo listener, filter và servlet của ứng dụng theo quy tắc tương ứng. Hiểu ranh giới này giúp bạn phân tích lỗi startup, deploy, reload và shutdown mà không nhầm lẫn log của server với callback của ứng dụng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của init, start, stop và destroy trong Tomcat.
- Đọc các trạng thái chính của `Lifecycle` và nhận biết trạng thái `FAILED`.
- Mô tả cách vòng đời được phối hợp từ Server/Service xuống Engine/Host/Context/Wrapper và Connector.
- Phân biệt vòng đời container với vòng đời Servlet, Filter và ServletContext listener.
- Hiểu vai trò của `LifecycleListener`, sự kiện lifecycle và background processing.
- Phân tích log startup/shutdown, xử lý lỗi khởi tạo và thiết kế shutdown có trật tự.

## 1. Lifecycle là gì?

Trong Tomcat, nhiều thành phần nội bộ triển khai interface `org.apache.catalina.Lifecycle`. Interface này cung cấp các thao tác và trạng thái vòng đời chung, cho phép thành phần cha điều khiển thành phần con theo một quy trình nhất quán.

Các thao tác thường gặp:

| Thao tác | Ý nghĩa | Kết quả mong đợi |
|---|---|---|
| `init()` | Khởi tạo tài nguyên và cấu trúc nội bộ cần thiết | Thành phần sẵn sàng để start, nhưng chưa nhất thiết nhận request |
| `start()` | Kích hoạt thành phần và các hoạt động runtime | Thành phần chuyển sang trạng thái phục vụ hoặc sẵn sàng thực hiện nhiệm vụ |
| `stop()` | Ngừng hoạt động runtime theo quy trình | Thành phần không tiếp tục nhận công việc mới và giải phóng tài nguyên hoạt động |
| `destroy()` | Giải phóng tài nguyên còn lại và kết thúc vòng đời đối tượng | Thành phần được loại khỏi vòng đời; không dùng lại như một instance đang hoạt động |

Một thành phần có thể giữ lại cấu trúc sau `stop()` để được `start()` lại, tùy loại thành phần và trạng thái. `destroy()` là bước kết thúc vòng đời đối tượng; muốn tạo lại sau destroy, container phải tạo instance mới.

### 1.1. Bốn thao tác không có cùng mục đích

Ví dụ, một Connector có thể được `init()` để tạo và cấu hình ProtocolHandler/Endpoint, sau đó `start()` để mở cổng và bắt đầu nhận kết nối. Khi stop, Connector dừng tiếp nhận kết nối và giải phóng các tài nguyên hoạt động. Khi destroy, nó hoàn tất việc giải phóng những tài nguyên gắn với đối tượng Connector.

Tương tự, Context có thể được khởi tạo và start để triển khai ứng dụng; stop để ứng dụng ngừng phục vụ và giải phóng tài nguyên runtime; destroy khi Context bị loại bỏ hoàn toàn. Không nên xem `init()` là đồng nghĩa với `start()`, hoặc xem `stop()` là xóa toàn bộ cấu hình của ứng dụng.

Ở nhiều implementation dựa trên `LifecycleBase`, nếu gọi `start()` khi đối tượng còn ở trạng thái `NEW`, lớp cơ sở sẽ thực hiện `init()` trước rồi mới start. Điều này giúp caller không phải luôn gọi hai phương thức riêng, nhưng hai giai đoạn vẫn có ý nghĩa khác nhau và có thể phát ra các lifecycle event riêng.

## 2. Các trạng thái Lifecycle

Tomcat biểu diễn tiến trình vòng đời bằng `org.apache.catalina.LifecycleState`. Các trạng thái thường gặp trong một chu trình thành công:

```text
NEW
  |
  v
INITIALIZING -> INITIALIZED
                   |
                   v
              STARTING_PREP
                   |
                   v
                STARTING
                   |
                   v
                 STARTED
                   |
                   v
              STOPPING_PREP
                   |
                   v
                STOPPING
                   |
                   v
                 STOPPED
                   |
                   v
               DESTROYING
                   |
                   v
                DESTROYED
```

Nếu một thao tác lifecycle gặp lỗi nghiêm trọng, thành phần có thể chuyển sang `FAILED`. Việc xử lý tiếp theo phụ thuộc trạng thái hiện tại và implementation; log phải được xem để biết thành phần nào lỗi và bước cleanup nào đã chạy.

| Trạng thái | Diễn giải |
|---|---|
| `NEW` | Đối tượng vừa được tạo, chưa init |
| `INITIALIZING` | Đang chạy logic khởi tạo |
| `INITIALIZED` | Đã init thành công |
| `STARTING_PREP` | Đang chuẩn bị start và phát sự kiện trước start |
| `STARTING` | Đang thực hiện logic start |
| `STARTED` | Đã start thành công |
| `STOPPING_PREP` | Đang chuẩn bị stop |
| `STOPPING` | Đang thực hiện logic stop |
| `STOPPED` | Đã stop; một số thành phần có thể được start lại |
| `DESTROYING` | Đang giải phóng tài nguyên cuối cùng |
| `DESTROYED` | Đã destroy |
| `FAILED` | Một thao tác lifecycle thất bại; cần xem log và trạng thái thành phần |

Các trạng thái trung gian như `STARTING_PREP` và `STOPPING_PREP` giúp listener quan sát được thời điểm trước khi logic chính chạy. Một số thành phần có thể bỏ qua hoặc không hiển thị mọi trạng thái trung gian trong log thông thường.

### 2.1. LifecycleBase và các phương thức nội bộ

Nhiều implementation Tomcat kế thừa `LifecycleBase`. Lớp cơ sở này cung cấp phần điều phối trạng thái, kiểm soát lời gọi lifecycle hợp lệ và phát sự kiện. Thành phần con thường triển khai các hook như:

- `initInternal()` để khởi tạo tài nguyên.
- `startInternal()` để bắt đầu hoạt động.
- `stopInternal()` để ngừng hoạt động.
- `destroyInternal()` để giải phóng tài nguyên.

Các phương thức hook này là chi tiết triển khai nội bộ; ứng dụng web thông thường không nên gọi trực tiếp. Người vận hành tương tác qua cấu hình Tomcat, lệnh quản trị, JMX hoặc service manager. Khi viết thành phần mở rộng Tomcat, cần tuân thủ hợp đồng Lifecycle và tài liệu của phiên bản đang dùng.

## 3. Vòng đời ở cấp Server và Service

Tomcat tổ chức các thành phần chính theo cây:

```text
Server
└── Service
    ├── Executor (nếu cấu hình)
    ├── Connector (một hoặc nhiều)
    └── Engine
        └── Host
            └── Context (web application)
                └── Wrapper (Servlet)
```

Server là đối tượng gốc của một tiến trình Tomcat. Server chứa một hoặc nhiều Service. Service kết hợp một Engine với các Connector để kết nối tầng giao thức với container. Engine quản lý định tuyến tới Host; Host quản lý các Context; Context đại diện cho một web application; Wrapper đại diện cho một servlet trong ứng dụng.

### 3.1. Khởi tạo và start Server

Khi Tomcat khởi động qua bootstrap script hoặc service manager, cấu hình được đọc và đối tượng Server cùng các thành phần con được tạo. Quá trình init chuẩn bị tài nguyên và cấu trúc nội bộ. Quá trình start kích hoạt các thành phần cần thiết để server phục vụ.

Ở mức khái niệm, quá trình này gồm:

1. Bootstrap tạo và cấu hình Server từ cấu hình hiệu lực.
2. Server khởi tạo các Service và các thành phần thuộc Service.
3. Service chuẩn bị Engine, Connector, Executor và các thành phần liên quan.
4. Engine/Host/Context khởi động container và các ứng dụng được triển khai.
5. Connector bắt đầu nhận kết nối khi các thành phần cần thiết đã sẵn sàng theo trình tự của implementation.
6. Server đi vào trạng thái hoạt động và cơ chế await chờ tín hiệu shutdown.

Đây là mô hình logic để hiểu quan hệ phụ thuộc. Thứ tự chi tiết giữa Executor, MapperListener, container, Connector và các listener có thể khác theo phiên bản Tomcat và cấu hình. Khi cần điều tra một bước cụ thể, hãy đối chiếu log startup và tài liệu đúng phiên bản.

### 3.2. Service phối hợp Connector và Engine

Service gắn Connector với Engine. Connector tiếp nhận giao thức từ client; Engine định tuyến request tới Host/Context tương ứng. Một Service có thể có nhiều Connector, ví dụ HTTP và HTTPS, cùng phục vụ một Engine.

Khi Service stop, Tomcat cần phối hợp việc dừng Connector và container. Mục tiêu vận hành là ngăn request mới đi vào trong khi các thành phần đang xử lý được dừng theo cơ chế của container. Connector có thể được pause trước khi dừng để hạn chế tiếp nhận request mới. Cách drain request đang chạy và timeout chờ phụ thuộc connector, phiên bản, cấu hình và cách triển khai shutdown.

## 4. Vòng đời của Engine, Host, Context và Wrapper

Các đối tượng container của Catalina cũng có vòng đời riêng. Thành phần cha quản lý các thành phần con và điều phối việc start/stop để cấu trúc định tuyến luôn nhất quán.

### 4.1. Engine và Host

Engine là container cấp cao xử lý request sau Connector/Adapter. Engine chọn Host dựa trên thông tin máy chủ của request và cấu hình virtual host. Host quản lý các ứng dụng web (Context) thuộc máy chủ ảo đó.

Khi Engine hoặc Host start, các thành phần con được khởi động theo cấu trúc container. Khi stop, chúng điều phối việc dừng các Context và tài nguyên liên quan. Một lỗi ở Host có thể ảnh hưởng nhiều ứng dụng trong Host đó; lỗi ở một Context thường giới hạn trong ứng dụng tương ứng, dù vẫn có thể ảnh hưởng tài nguyên chung của instance.

### 4.2. Context đại diện cho web application

Context quản lý một ứng dụng web, bao gồm class loader của ứng dụng, tài nguyên, session manager, pipeline, listener, filter và Wrapper. Khi Context start, Tomcat triển khai ứng dụng và chuẩn bị các thành phần cần thiết để nhận request.

Khi Context stop hoặc reload, ứng dụng ngừng nhận request mới theo cơ chế container; các thành phần ứng dụng được thông báo và giải phóng. Class loader của ứng dụng được dừng/loại bỏ để cho phép giải phóng lớp và tài nguyên thuộc ứng dụng. Nếu ứng dụng giữ thread, ThreadLocal, JDBC driver đăng ký toàn cục hoặc tài nguyên static mà không giải phóng, việc reload nhiều lần có thể gây rò rỉ bộ nhớ hoặc giữ tham chiếu tới class loader cũ.

### 4.3. Wrapper đại diện cho Servlet

Wrapper quản lý một servlet cụ thể trong Context. Wrapper điều phối việc tạo instance servlet, gọi `init()`, đưa request vào `service()` và gọi `destroy()` khi servlet bị dỡ bỏ theo vòng đời ứng dụng.

Không phải servlet nào cũng được tạo ngay khi Context start. Servlet có `load-on-startup` có thể được khởi tạo khi ứng dụng khởi động; servlet lazy-load có thể chỉ được tạo khi request đầu tiên tới mapping tương ứng. Vì vậy, một ứng dụng có thể deploy thành công nhưng lỗi khởi tạo servlet chỉ xuất hiện ở request đầu tiên.

## 5. Vòng đời Servlet khác vòng đời container

Servlet API định nghĩa vòng đời của một servlet instance. Một servlet thường được tạo một instance cho mapping/cấu hình tương ứng trong ứng dụng, sau đó xử lý nhiều request; nó không được tạo mới cho mỗi request.

```text
Context khởi động
      |
      v
Wrapper chuẩn bị Servlet
      |
      v
Tạo instance Servlet
      |
      v
init(ServletConfig)       gọi một lần cho instance
      |
      v
service(request,response) gọi cho từng request
      |
      v
destroy()                 gọi trước khi instance bị loại bỏ
      |
      v
Instance Servlet kết thúc
```

### 5.1. `init()`

Container tạo servlet instance rồi gọi `init(ServletConfig)`. Đây là nơi servlet đọc cấu hình khởi tạo và chuẩn bị tài nguyên cần thiết. Nếu init thất bại, ví dụ ném `ServletException` hoặc báo `UnavailableException`, servlet có thể không sẵn sàng phục vụ request. Lỗi thường xuất hiện trong log Context/Wrapper hoặc log ứng dụng.

### 5.2. `service()`

Container gọi `service()` cho mỗi request. Với `HttpServlet`, phương thức này phân phối tới `doGet`, `doPost`, `doPut`, `doDelete` và các phương thức HTTP tương ứng. Nhiều request có thể được xử lý đồng thời trên cùng servlet instance bởi nhiều worker thread.

Vì vậy, servlet phải được thiết kế an toàn khi truy cập đồng thời. Không lưu dữ liệu riêng của một request trong field mutable dùng chung nếu không có đồng bộ phù hợp. Dữ liệu request nên nằm trong biến cục bộ hoặc đối tượng request-scoped; các tài nguyên chia sẻ cần cơ chế đồng bộ hoặc pool thích hợp.

### 5.3. `destroy()`

Khi servlet được dỡ bỏ do Context stop, reload hoặc shutdown, container gọi `destroy()` để servlet giải phóng tài nguyên do nó sở hữu. Ví dụ, servlet có thể đóng executor do chính nó tạo, dừng scheduler, đóng file handle hoặc giải phóng client kết nối ngoài.

`destroy()` không nên chờ vô hạn. Một ứng dụng cần có timeout cho tác vụ nền và cơ chế dừng hợp tác. Container không thể bảo đảm giải phóng mọi tài nguyên do ứng dụng tạo nếu ứng dụng không quản lý vòng đời của chúng.

### 5.4. Filter và ServletContext listener

Filter cũng có vòng đời khởi tạo, xử lý và hủy: `init(FilterConfig)`, `doFilter()` và `destroy()`. Listener của ứng dụng nhận callback theo các sự kiện Servlet, ví dụ:

- `ServletContextListener.contextInitialized()` khi web application được khởi tạo.
- `ServletContextListener.contextDestroyed()` khi web application sắp kết thúc.
- `ServletRequestListener` nhận sự kiện bắt đầu/kết thúc request nếu được đăng ký.
- `HttpSessionListener` nhận sự kiện tạo/hủy session.

Các callback này thuộc Servlet API và vòng đời ứng dụng. Chúng không phải `LifecycleListener` của Tomcat.

## 6. LifecycleListener và Lifecycle event

Tomcat cung cấp `LifecycleListener` để thành phần mở rộng hoặc listener cấu hình nhận thông báo khi một đối tượng Lifecycle thay đổi trạng thái. Listener nhận một `LifecycleEvent`, trong đó có đối tượng nguồn và loại sự kiện.

Một số loại sự kiện thường gặp:

| Event | Thời điểm |
|---|---|
| `before_init` | Trước khi thành phần init |
| `after_init` | Sau khi init hoàn tất |
| `before_start` | Trước logic start |
| `start` | Trong quá trình start, khi thành phần phát sự kiện start |
| `after_start` | Sau khi start hoàn tất |
| `before_stop` | Trước logic stop |
| `stop` | Trong quá trình stop |
| `after_stop` | Sau khi stop hoàn tất |
| `before_destroy` | Trước khi destroy |
| `after_destroy` | Sau khi destroy hoàn tất |
| `periodic` | Sự kiện định kỳ từ thành phần có hỗ trợ |

Tên event được thể hiện bằng các hằng số trong `Lifecycle`; khi viết listener nên dùng hằng số tương ứng thay vì tự gõ chuỗi để tránh sai chính tả. Không phải mọi loại thành phần đều phát mọi event trong mọi phiên bản.

Ví dụ listener Java ở mức minh họa:

```java
import org.apache.catalina.Lifecycle;
import org.apache.catalina.LifecycleEvent;
import org.apache.catalina.LifecycleListener;

public final class AuditLifecycleListener implements LifecycleListener {
    @Override
    public void lifecycleEvent(LifecycleEvent event) {
        Lifecycle source = event.getLifecycle();
        String component = source.getClass().getSimpleName();
        String state = source.getStateName();
        String eventType = event.getType();

        // Ghi metadata vòng đời; tránh ghi secret hoặc dữ liệu nhạy cảm.
        System.out.printf("component=%s event=%s state=%s%n",
                component, eventType, state);
    }
}
```

Listener cấu hình ở cấp Server có thể được khai báo trong `server.xml`:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <Listener className="org.apache.catalina.startup.VersionLoggerListener" />
    <!-- Các Service và thành phần khác -->
</Server>
```

`VersionLoggerListener` là listener có sẵn dùng để ghi thông tin phiên bản/runtime khi khởi động. Nếu tự viết listener, lớp phải nằm trong phạm vi class loader có thể được Tomcat dùng để nạp listener; cách đóng gói phụ thuộc phạm vi cấu hình. Listener nên chạy nhanh, không block startup/shutdown và không ném lỗi không được xử lý trong callback.

### 6.1. Phân biệt hai loại listener

| Loại listener | API | Phạm vi |
|---|---|---|
| Lifecycle listener | `org.apache.catalina.LifecycleListener` | Thành phần nội bộ Tomcat như Server, Connector hoặc container |
| Servlet context listener | `jakarta.servlet.ServletContextListener` (hoặc `javax.servlet` ở các phiên bản cũ) | Một web application |
| Servlet request listener | `jakarta.servlet.ServletRequestListener` | Vòng đời request trong web application |
| Session listener | `jakarta.servlet.http.HttpSessionListener` | Tạo/hủy session trong web application |

Một `LifecycleListener` có thể quan sát việc Context start/stop, còn `ServletContextListener` chạy theo vòng đời ứng dụng web. Chọn đúng API theo mục tiêu: theo dõi container hay khởi tạo tài nguyên của ứng dụng.

### 6.2. Background processing và sự kiện định kỳ

Một số container có cơ chế chạy công việc nền định kỳ thông qua `backgroundProcess()`. Cơ chế này được dùng cho những tác vụ bảo trì không cần thực hiện trên từng request, chẳng hạn kiểm tra trạng thái hoặc xử lý công việc định kỳ của thành phần quản lý tài nguyên. Với các container hỗ trợ, `backgroundProcessorDelay` điều khiển khoảng thời gian giữa các lần chạy background processor; giá trị và phạm vi kế thừa cần được kiểm tra theo loại container và phiên bản Tomcat.

Trong quá trình background processing, thành phần có thể phát `PERIODIC_EVENT` để LifecycleListener quan sát. Không nên dùng callback định kỳ cho tác vụ nặng hoặc blocking vì nó có thể ảnh hưởng tới hoạt động bảo trì của container. Tác vụ nghiệp vụ dài hạn nên được quản lý bởi scheduler riêng của ứng dụng, có cơ chế dừng rõ ràng trong vòng đời Context.

## 7. Start, stop và reload một ứng dụng

Một Context có thể được start khi Tomcat khởi động, khi auto deployment phát hiện ứng dụng mới, hoặc khi ứng dụng được triển khai qua công cụ quản trị. Context cũng có thể được stop/reload độc lập mà không cần dừng toàn bộ Server, tùy cách quản trị và cấu hình.

Reload thường có nghĩa là dừng Context hiện tại và tạo lại hoặc khởi động lại ứng dụng theo cấu hình/artifact đang có. Điều này có thể tạo class loader mới. Reload hữu ích khi thay đổi ứng dụng trong môi trường phù hợp, nhưng không thay thế quy trình release có kiểm soát cho production; reload có thể làm mất session trong bộ nhớ, ngắt request và tạo khoảng thời gian ứng dụng không sẵn sàng.

Trước khi reload, cần cân nhắc:

- Có request dài hoặc tác vụ nền đang chạy không?
- Session được lưu trong bộ nhớ, persistent manager hay hệ thống bên ngoài?
- Ứng dụng đã đóng pool, scheduler, thread và tài nguyên trong callback hủy chưa?
- Artifact mới đã được kiểm thử và có bản rollback chưa?
- Health check và load balancer có loại instance khỏi traffic trong thời gian reload không?

## 8. Shutdown Tomcat có trật tự

Shutdown đúng cách giúp hạn chế request bị cắt giữa chừng, giảm lỗi ghi dữ liệu và cho phép ứng dụng giải phóng tài nguyên. Tomcat có thể được dừng bằng script, service manager hoặc cơ chế quản trị tương ứng.

Với bản cài đặt tiêu chuẩn, `shutdown.sh`/`shutdown.bat` gửi lệnh tới shutdown port được cấu hình trong phần tử `Server`. Cơ chế này khác với cổng HTTP/HTTPS của Connector. Nếu shutdown port bị tắt hoặc không thể truy cập, lệnh shutdown script có thể không hoạt động; khi đó hãy dùng service manager hoặc quy trình quản lý tiến trình phù hợp. Không gửi chuỗi shutdown tùy tiện tới cổng đang mở trên mạng không tin cậy.

Một quy trình shutdown logic thường gồm:

1. Nhận lệnh dừng từ quản trị viên hoặc service manager.
2. Ngừng nhận request mới hoặc pause Connector theo cơ chế phù hợp.
3. Cho request đang xử lý hoàn tất trong giới hạn thời gian được cấu hình ở proxy/container/orchestrator.
4. Dừng Connector và các thành phần runtime theo lifecycle của Service/Server.
5. Dừng Context, gọi callback hủy của ứng dụng, đóng tài nguyên và dừng các thành phần con.
6. Giải phóng tài nguyên cuối cùng và kết thúc tiến trình JVM.

Trình tự nội bộ chính xác có thể khác theo phiên bản và cách dừng. Đặc biệt, một tín hiệu hệ điều hành buộc tiến trình kết thúc (ví dụ kill cưỡng bức) không tương đương với `stop()`/`destroy()` có trật tự. Khi triển khai production, cần đặt timeout shutdown phù hợp và chỉ cưỡng bức kết thúc sau khi đã đánh giá ảnh hưởng.

### 8.1. Graceful shutdown và request đang chạy

Graceful shutdown thường là phối hợp giữa load balancer/orchestrator và Tomcat: trước hết loại instance khỏi danh sách nhận traffic mới; sau đó yêu cầu Tomcat dừng; chờ request đang chạy hoàn tất trong một khoảng thời gian; cuối cùng mới kết thúc JVM. Tomcat không thể tự bảo đảm drain mọi request vô hạn, đặc biệt khi client giữ kết nối lâu, WebSocket mở lâu hoặc ứng dụng chạy tác vụ không có timeout.

Với WebSocket, SSE, streaming response hoặc request dài, cần có chính sách riêng: thông báo cho client, giới hạn thời gian drain, chuyển kết nối hoặc cho phép client reconnect. `stop()` không thay thế giao thức ứng dụng để bàn giao các phiên đang hoạt động.

## 9. Lỗi lifecycle và cách chẩn đoán

### 9.1. Connector không start

Triệu chứng: Tomcat khởi động nhưng cổng mong muốn không lắng nghe, hoặc startup báo lỗi ProtocolHandler.

Kiểm tra:

- Log startup để tìm lỗi bind cổng, địa chỉ bind hoặc cổng bị chiếm.
- Cấu hình `server.xml`, TLS keystore, chứng thư và thuộc tính Connector.
- Java runtime, thư viện native và khả năng tương thích của ProtocolHandler.
- Trạng thái Connector/ProtocolHandler qua log hoặc JMX nếu được bật.

### 9.2. Context hoặc ứng dụng không start

Triệu chứng: Tomcat process hoạt động và Connector nhận kết nối, nhưng một ứng dụng trả 404/503 hoặc không xuất hiện trong danh sách ứng dụng.

Kiểm tra:

- Log deploy của Host/Context và stack trace của ứng dụng.
- WAR có đúng cấu trúc, phiên bản Servlet/Jakarta tương thích và dependency đầy đủ không.
- `web.xml`, Context descriptor, listener, filter, servlet init và JNDI Resource.
- Quyền đọc artifact, ghi `work`/`temp` và kết nối tới database/dịch vụ phụ thuộc.

### 9.3. Stop bị treo hoặc JVM không thoát

Triệu chứng: script stop đã gửi yêu cầu nhưng tiến trình vẫn tồn tại.

Kiểm tra:

- Log cuối cùng cho biết thành phần nào đang dừng.
- Thread dump để tìm thread ứng dụng, scheduler, executor hoặc thư viện bên thứ ba còn sống.
- Callback `contextDestroyed()`, `destroy()` và listener có block vô hạn không.
- Tác vụ nền có cơ chế cancel, interrupt và timeout không.
- JDBC driver, logging appender, HTTP client và resource pool có được đóng không.

Không xóa PID file hoặc kill tiến trình chỉ để làm mất dấu hiệu. Trước tiên xác định JVM còn chạy và tài nguyên nào giữ nó sống; nếu buộc phải kết thúc cưỡng bức, ghi nhận nguyên nhân và kiểm tra tính toàn vẹn dữ liệu sau đó.

### 9.4. Reload nhiều lần gây rò rỉ bộ nhớ

Triệu chứng: mỗi lần reload, heap hoặc số class loader tăng, xuất hiện cảnh báo memory leak.

Kiểm tra:

- Thread do ứng dụng tự tạo có được dừng không.
- ThreadLocal có được remove không.
- JDBC driver đăng ký toàn cục có được deregister khi ứng dụng stop không.
- Logging framework, timer, cache và thư viện native có giữ tham chiếu tới class loader cũ không.
- Listener và callback destroy có thực sự giải phóng resource không.

Tomcat có thể phát hiện và cảnh báo một số tình huống rò rỉ phổ biến, nhưng không thể sửa mọi lỗi giữ tham chiếu do ứng dụng hoặc thư viện gây ra.

## 10. Theo dõi lifecycle trong vận hành

Một số nguồn thông tin giúp quan sát vòng đời:

| Nguồn | Dùng để xác minh |
|---|---|
| Log Catalina | Thời điểm Server/Service/Connector start/stop, lỗi khởi tạo và lỗi deploy |
| Log Host/Context | Ứng dụng nào start/stop/reload và lý do thất bại |
| JMX | Trạng thái và thuộc tính của MBean khi Tomcat bật JMX; phạm vi phụ thuộc MBean và phiên bản |
| Service manager | Tiến trình có chạy, dừng, restart hoặc timeout khi shutdown không |
| Health check/load balancer | Instance có nhận traffic và ứng dụng có thực sự sẵn sàng không |
| Thread dump/JVM metrics | Thread nào giữ JVM sống, deadlock, pool bị cạn hoặc tác vụ nền chưa dừng |

Đừng chỉ dựa vào việc process Java còn tồn tại để kết luận ứng dụng đã sẵn sàng. Server có thể chạy nhưng một Context đang failed; ngược lại, một ứng dụng có thể hoạt động trong khi một thành phần phụ trợ chưa được dùng. Health check nên kiểm tra endpoint có ý nghĩa nghiệp vụ và các phụ thuộc quan trọng ở mức phù hợp.

## 11. Ví dụ quy trình triển khai và dừng an toàn

Giả sử một ứng dụng `catalog` đang chạy sau load balancer và cần thay phiên bản WAR:

1. Build và kiểm thử WAR mới; lưu artifact hiện tại để rollback.
2. Đưa instance vào trạng thái không nhận traffic mới tại load balancer.
3. Chờ request ngắn hoàn tất; áp dụng giới hạn drain cho request dài và kết nối streaming.
4. Thực hiện deploy/reload theo cơ chế đã chọn, hoặc stop instance theo quy trình release.
5. Theo dõi log Context: class loader, listener, filter và servlet phải khởi tạo thành công.
6. Kiểm tra health endpoint, kết nối database, session và một luồng nghiệp vụ quan trọng.
7. Chỉ đưa instance trở lại load balancer sau khi ứng dụng sẵn sàng.
8. Nếu start thất bại, giữ instance ngoài traffic, thu thập log và rollback artifact/cấu hình theo kế hoạch.

Quy trình này cho thấy lifecycle là một phần của vận hành release. Start thành công ở cấp Server chưa đủ; cần xác minh Context và chức năng ứng dụng. Stop thành công ở cấp JVM cũng cần được kiểm tra cùng dữ liệu và kết nối ngoài mà ứng dụng sử dụng.

## 12. Những điểm cần nhớ

- `init()` chuẩn bị tài nguyên; `start()` kích hoạt hoạt động; `stop()` ngừng hoạt động theo trật tự; `destroy()` giải phóng vòng đời đối tượng.
- `LifecycleState` giúp nhận biết thành phần đang ở giai đoạn nào; `FAILED` cần được điều tra qua log và trạng thái cụ thể.
- Server/Service/Engine/Host/Context/Wrapper và Connector có vòng đời phối hợp theo quan hệ sở hữu/phụ thuộc.
- Vòng đời Servlet (`init`, `service`, `destroy`) và callback ServletContext là vòng đời ứng dụng, khác với Lifecycle nội bộ của Tomcat.
- Graceful shutdown cần phối hợp ngừng traffic mới, drain request, dừng ứng dụng và giải phóng tài nguyên; kill cưỡng bức không thay thế shutdown có trật tự.
- Ứng dụng phải tự quản lý thread, timer, pool và tài nguyên mà nó tạo để stop/reload không làm rò rỉ bộ nhớ hoặc giữ JVM sống.

Khi nắm được vòng đời ở cả cấp container và cấp ứng dụng, bạn có thể đọc log đúng thời điểm, xác định thành phần gây lỗi startup/shutdown và thiết kế triển khai Tomcat an toàn hơn trong production.
