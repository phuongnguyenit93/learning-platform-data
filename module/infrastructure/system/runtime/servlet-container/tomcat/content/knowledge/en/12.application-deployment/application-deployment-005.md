# Deploy, undeploy, reload và redeploy khác nhau như thế nào?

Trong Apache Tomcat, deploy, undeploy, reload và redeploy là các thao tác quản lý vòng đời web application, nhưng chúng không làm cùng một việc. **Deploy** đưa một ứng dụng vào Tomcat để tạo và khởi chạy Context; **undeploy** gỡ ứng dụng khỏi instance; **reload** dừng rồi khởi tạo lại cùng ứng dụng đã triển khai; còn **redeploy** thường chỉ việc thay phiên bản artifact hoặc cấu hình triển khai, về bản chất là gỡ phiên bản cũ rồi triển khai phiên bản mới.

Ngoài ra, Tomcat Manager còn có thao tác `start` và `stop`: chúng thay đổi trạng thái chạy của Context đã được triển khai mà không nhất thiết xóa định nghĩa hoặc artifact. Hiểu đúng các thao tác này giúp chọn cách phát hành phù hợp, hạn chế downtime, xử lý session và classloader đúng cách, đồng thời tránh nhầm việc restart ứng dụng với thay thế phiên bản.

## 1. Phân biệt nhanh các thao tác

| Thao tác | Điều gì xảy ra? | Artifact và cấu hình triển khai | Khi nào dùng? |
|---|---|---|---|
| Deploy | Tomcat đăng ký Context, nạp cấu hình, khởi tạo thành phần và đưa ứng dụng vào trạng thái chạy nếu deploy thành công | Sử dụng WAR, thư mục ứng dụng hoặc Context descriptor được chỉ định | Cài đặt ứng dụng lần đầu hoặc thêm Context mới |
| Start | Khởi chạy một Context đã được triển khai nhưng đang dừng | Giữ nguyên artifact và cấu hình đã deploy | Bật lại ứng dụng sau khi stop |
| Stop | Dừng Context đang chạy và giải phóng tài nguyên theo vòng đời ứng dụng | Giữ định nghĩa triển khai và artifact để có thể start lại | Tạm ngừng phục vụ mà chưa gỡ ứng dụng |
| Reload | Dừng rồi khởi tạo lại cùng Context từ cấu hình/artifact hiện có | Thông thường không thay WAR hoặc deployment descriptor | Làm mới ứng dụng sau thay đổi cần nạp lại class/config hoặc xử lý trạng thái runtime |
| Undeploy | Dừng và loại Context khỏi Host/instance | Có thể xóa artifact thuộc appBase tùy cơ chế và nguồn deploy; cần xác minh trước khi thao tác | Gỡ ứng dụng khỏi Tomcat |
| Redeploy | Thay phiên bản ứng dụng đang triển khai, thường bằng quy trình undeploy phiên bản cũ rồi deploy phiên bản mới | Thay WAR/thư mục hoặc deployment descriptor | Phát hành phiên bản mới |

`Redeploy` là cách gọi cho một quy trình phát hành, không phải lúc nào cũng là một lệnh độc lập có semantics giống nhau ở mọi công cụ. Tomcat Manager hỗ trợ triển khai cập nhật bằng tham số `update=true` trong một số lệnh deploy; pipeline cũng có thể thay WAR rồi để Host tự phát hiện. Cần biết công cụ đang dùng thực hiện chính xác những bước nào.

## 2. Context là đơn vị quản lý ứng dụng trong Tomcat

Tomcat quản lý mỗi web application thông qua một `Context`. Context đại diện cho ứng dụng dưới một Host và có context path riêng. Ví dụ:

```text
https://example.com/orders/       -> Context path /orders
https://example.com/catalog/      -> Context path /catalog
https://example.com/              -> Context path rỗng (ứng dụng ROOT)
```

Một Context được tạo từ WAR, thư mục ứng dụng đã giải nén hoặc Context descriptor theo cơ chế triển khai của Tomcat. Trong suốt vòng đời, Context quản lý Servlet, Filter, Listener, classloader, session manager và các tài nguyên gắn với ứng dụng.

```mermaid
flowchart TD
    HOST[Tomcat Host] --> CONTEXT[Context /orders]
    CONTEXT --> CONFIG[Context descriptor và web.xml]
    CONTEXT --> CLASSLOADER[Web application classloader]
    CONTEXT --> COMPONENTS[Servlet, Filter, Listener]
    CONTEXT --> RESOURCES[JNDI resource, session và tài nguyên ứng dụng]
    CONTEXT --> STATE[Started / Stopped]
```

Các thao tác deploy, start, stop, reload và undeploy tác động trực tiếp đến Context. Restart toàn bộ Tomcat tác động rộng hơn: tất cả Service, Host và Context trong instance đều chịu ảnh hưởng.

## 3. Deploy: đưa ứng dụng vào Tomcat

Deploy là quá trình Tomcat nhận định nghĩa ứng dụng và tạo Context tương ứng. Tùy cách triển khai, đầu vào có thể là:

- WAR file, ví dụ `orders.war`.
- Thư mục ứng dụng đã giải nén, ví dụ `webapps/orders/`.
- Context descriptor riêng, ví dụ `conf/Catalina/localhost/orders.xml`, tham chiếu tới `docBase`.
- Artifact được đưa vào bằng Tomcat Manager hoặc deployment automation.

Khi deploy, Tomcat đọc deployment descriptor, tạo Context, xây dựng classloader, khởi tạo tài nguyên, đăng ký Servlet/Filter/Listener và thực hiện các bước startup. Nếu có lỗi cấu hình, thiếu class, thiếu quyền file hoặc lỗi `ServletContextListener`, Context có thể không khởi động thành công.

Ví dụ cấu trúc `appBase`:

```text
$CATALINA_BASE/webapps/
├── orders.war
├── catalog.war
└── ROOT.war
```

Theo quy tắc triển khai mặc định, `orders.war` thường tạo Context `/orders`, `catalog.war` tạo `/catalog`, còn `ROOT.war` tạo ứng dụng ở context path rỗng. Tên và cách ánh xạ có thể được điều khiển bằng Context descriptor hoặc cơ chế deploy cụ thể.

Deploy thành công cần được xác minh bằng trạng thái Context, log và health endpoint. Việc WAR xuất hiện trong `webapps` chưa chứng minh ứng dụng đã chạy thành công.

## 4. Start và stop: thay đổi trạng thái chạy, không gỡ artifact

`stop` yêu cầu Tomcat dừng một Context đang chạy. Các thành phần ứng dụng đi qua vòng đời dừng: Servlet có thể nhận `destroy()`, listener nhận sự kiện context destruction, tài nguyên được giải phóng theo implementation và cấu hình. Context vẫn còn trong cấu hình triển khai nên có thể được `start` lại.

`start` khởi chạy lại Context đã được deploy và đang ở trạng thái stopped. Tomcat nạp lại thành phần ứng dụng theo vòng đời Context. Tùy trạng thái và implementation, classloader/tài nguyên ứng dụng được tạo lại khi Context start.

Hai thao tác này hữu ích khi cần tạm ngừng ứng dụng hoặc bật lại sau bảo trì. Chúng không có nghĩa là thay WAR bằng phiên bản mới. Nếu WAR trên đĩa bị thay đổi trong khi Context đã deploy, thao tác start đơn thuần không phải cách đảm bảo Tomcat nạp artifact mới; hãy dùng quy trình reload/redeploy phù hợp và xác minh nguồn artifact đang được sử dụng.

## 5. Reload: khởi tạo lại cùng ứng dụng đã deploy

Reload là quá trình dừng rồi khởi tạo lại một Context hiện có, thường dùng cùng deployment definition và artifact. Tomcat đóng các thành phần runtime của ứng dụng rồi khởi động Context trở lại. Việc này có thể tạo lại Servlet instance, Filter, Listener, application classloader, connection pool và các tài nguyên do ứng dụng khởi tạo.

Reload thường phù hợp khi:

- Ứng dụng cần nạp lại trạng thái hoặc cấu hình mà nó chỉ đọc khi khởi động.
- Cần giải phóng tài nguyên runtime hoặc tái tạo application classloader.
- Muốn khởi động lại một Context mà không restart toàn bộ Tomcat.
- Có thay đổi nội dung mà quy trình triển khai yêu cầu Context phải được nạp lại.

Reload không đồng nghĩa với cập nhật phiên bản WAR. Nếu artifact trên đĩa không đổi, reload thường khởi chạy lại cùng phiên bản. Nếu WAR đã bị thay thế, kết quả phụ thuộc cơ chế deploy, file descriptor, autoDeploy và cách Tomcat đang quản lý docBase; trong trường hợp cần phát hành phiên bản mới, nên thực hiện quy trình redeploy rõ ràng thay vì dựa vào reload.

### 5.1. Reload không giống restart toàn bộ Tomcat

Reload một Context giới hạn phạm vi tới ứng dụng đó và tài nguyên trực thuộc. Restart Tomcat dừng rồi khởi động lại toàn bộ instance, tác động tới tất cả ứng dụng trên các Host của instance.

| Tiêu chí | Reload một Context | Restart Tomcat instance |
|---|---|---|
| Phạm vi | Một web application | Tất cả Context trong instance |
| Connector | Thông thường vẫn hoạt động | Dừng và khởi động lại theo vòng đời instance |
| Ứng dụng khác | Thường tiếp tục phục vụ | Bị gián đoạn trong quá trình restart |
| Cấu hình server cấp instance | Không phải mục tiêu của reload Context | Được nạp lại khi Tomcat khởi động |
| Tác động vận hành | Nhỏ hơn nếu ứng dụng độc lập | Rộng hơn, cần kế hoạch cho toàn instance |

Nếu thay đổi `server.xml`, Connector, Service hoặc cấu trúc Engine/Host, reload một Context không thay thế cho việc áp dụng cấu hình cấp instance. Cần xác định cấu hình nào yêu cầu restart Tomcat.

## 6. Undeploy: gỡ ứng dụng khỏi Tomcat

Undeploy dừng và loại Context khỏi Host. Sau thao tác này, Tomcat không còn phục vụ ứng dụng ở context path đó. Các tài nguyên runtime của ứng dụng được giải phóng theo vòng đời dừng.

Undeploy không đồng nghĩa với xóa mọi dữ liệu nghiệp vụ của ứng dụng. Cần phân biệt:

- **Artifact triển khai:** WAR, thư mục ứng dụng hoặc Context descriptor.
- **Runtime state:** Servlet instance, classloader, thread, connection pool, session trong bộ nhớ.
- **Dữ liệu bền vững:** database, object storage, file upload và dữ liệu nghiệp vụ bên ngoài artifact.

Với Tomcat Manager, hành vi xóa WAR hoặc thư mục phụ thuộc cách ứng dụng được deploy và vị trí `docBase`. Với artifact nằm trong `appBase`, Manager có thể loại bỏ artifact liên quan theo cơ chế undeploy; với `docBase` bên ngoài hoặc cấu hình đặc biệt, không nên giả định dữ liệu nguồn sẽ bị xóa. Hãy kiểm tra đúng phiên bản và deployment method trước khi thực hiện.

Trước khi undeploy, xác minh ứng dụng không còn nhận traffic, request đang xử lý đã drain, dữ liệu cần giữ đã nằm ngoài thư mục artifact và có bản sao/khả năng khôi phục nếu cần. Không dùng undeploy để dọn một thư mục dữ liệu nghiệp vụ nếu chưa xác định chính xác đường dẫn bị tác động.

## 7. Redeploy: thay phiên bản ứng dụng

Redeploy thường gồm các bước:

1. Chuẩn bị WAR hoặc thư mục phiên bản mới.
2. Kiểm tra artifact, checksum, cấu hình và tương thích Java/Servlet API.
3. Đưa phiên bản cũ ra khỏi trạng thái phục vụ hoặc thực hiện cập nhật theo cơ chế hỗ trợ.
4. Thay artifact hoặc Context descriptor.
5. Deploy phiên bản mới và khởi động Context.
6. Kiểm tra log, health endpoint và luồng nghiệp vụ quan trọng.
7. Chuyển traffic trở lại ứng dụng mới.
8. Giữ artifact cũ để rollback theo chính sách phát hành.

Redeploy có thể gây gián đoạn nếu chỉ có một instance và traffic được gửi trực tiếp vào Context đang thay thế. Với production, nên kết hợp rolling deployment, blue-green deployment hoặc nhiều Tomcat instance sau load balancer để giảm downtime.

### 7.1. Redeploy không phải chỉ là copy đè WAR

Nếu copy đè trực tiếp WAR đang được Tomcat sử dụng, có thể xảy ra race condition: Tomcat hoặc watcher đọc file khi nội dung đang được ghi, hệ điều hành giữ file lock, hoặc artifact ở trạng thái không hoàn chỉnh. Một số filesystem và Windows còn có hành vi khóa file khác nhau.

Nên upload vào staging, kiểm tra checksum rồi đưa artifact hoàn chỉnh vào vị trí deploy bằng thao tác rename phù hợp trên cùng filesystem nếu cơ chế hỗ trợ. Với pipeline phức tạp, hãy dùng thư mục/version riêng hoặc cơ chế deploy của nền tảng để đảm bảo Tomcat chỉ nhìn thấy artifact đã hoàn chỉnh.

## 8. Tomcat Manager: các lệnh quản lý Context

Tomcat Manager cung cấp giao diện HTML và text API. Text API phù hợp với script hoặc CI/CD; tài khoản gọi API thường cần role `manager-script`. Không nên cấp role quản trị rộng hơn mức tác vụ yêu cầu và cần giới hạn Manager trong mạng quản trị.

Các lệnh text thường gặp:

| Lệnh | Mục đích | Tham số chính |
|---|---|---|
| `/manager/text/list` | Liệt kê Context và trạng thái | Không cần `path` |
| `/manager/text/deploy` | Deploy Context mới hoặc cập nhật theo tham số | `path`, `war` hoặc upload body; có thể có `update=true` |
| `/manager/text/undeploy` | Gỡ Context | `path` |
| `/manager/text/reload` | Reload Context đã triển khai | `path` |
| `/manager/text/start` | Start Context đang dừng | `path` |
| `/manager/text/stop` | Stop Context đang chạy | `path` |

Ví dụ kiểm tra danh sách Context:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/list"
```

Ví dụ reload ứng dụng `/orders`:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/reload?path=/orders"
```

Ví dụ stop và start Context:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/stop?path=/orders"

curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/start?path=/orders"
```

Ví dụ deploy WAR đã nằm trên filesystem của máy Tomcat:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&war=file:/srv/releases/orders.war"
```

Trong trường hợp upload WAR từ máy chạy pipeline, Tomcat Manager text API hỗ trợ PUT request với nội dung WAR:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  --upload-file build/libs/orders.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&update=true"
```

Các lệnh là ví dụ cho Manager text API; cần kiểm tra cú pháp và hành vi đúng phiên bản Tomcat. Biến môi trường `TOMCAT_USER` và `TOMCAT_PASSWORD` phải được cấp an toàn bởi CI/CD secret store, không hard-code mật khẩu trong script hoặc log. Không bật Manager ra Internet; dùng HTTPS và giới hạn IP/network quản trị.

## 9. `deployOnStartup` và `autoDeploy`

Tomcat Host có các thuộc tính quyết định thời điểm phát hiện và triển khai ứng dụng:

- `deployOnStartup`: Host triển khai các ứng dụng tìm thấy trong `appBase` khi khởi động.
- `autoDeploy`: Host theo dõi thay đổi và triển khai ứng dụng trong khi Tomcat đang chạy theo cơ chế deployment của Host.
- `unpackWARs`: quyết định WAR có được giải nén thành thư mục ứng dụng hay không.

Ví dụ:

```xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
```

Khi `autoDeploy` được bật, việc thêm, thay đổi hoặc xóa artifact trong `appBase` có thể kích hoạt hành động deploy, reload hoặc undeploy tùy thay đổi và trạng thái hiện tại. Vì vậy, không nên copy WAR từng phần vào thư mục được watcher theo dõi. Đưa artifact hoàn chỉnh vào staging rồi chuyển vào appBase theo cách an toàn.

`deployOnStartup` và `autoDeploy` không phải cùng một thứ: một thuộc tính điều khiển triển khai khi Host khởi động, thuộc tính kia điều khiển theo dõi thay đổi khi Tomcat đang chạy. Trong production, lựa chọn bật/tắt cần khớp quy trình phát hành để tránh tự động triển khai ngoài kế hoạch.

## 10. `reloadable` và reload khi thay đổi class

Context có thuộc tính `reloadable` để Tomcat theo dõi thay đổi trong `WEB-INF/classes` và `WEB-INF/lib`, rồi reload ứng dụng khi phát hiện thay đổi theo cơ chế hỗ trợ. Tính năng này hữu ích trong phát triển, nhưng thường không nên bật trong production vì việc theo dõi filesystem có thể tạo overhead và reload ngoài thời điểm triển khai dự kiến.

Ví dụ cấu hình:

```xml
<Context reloadable="false" />
```

`reloadable="false"` là lựa chọn phổ biến cho production khi pipeline đã kiểm soát việc phát hành. Tuy nhiên, tắt `reloadable` không ngăn mọi cơ chế deploy/redeploy khác như Manager, `autoDeploy` hoặc restart. `reloadable` cũng không phải điều kiện bắt buộc để gọi lệnh reload qua Manager; đó là hai cơ chế khác nhau.

## 11. Điều gì xảy ra với classloader và tài nguyên?

Khi Context được deploy hoặc reload, Tomcat tạo và quản lý web application classloader để nạp class trong `WEB-INF/classes` và thư viện `WEB-INF/lib`. Khi Context dừng, các thành phần ứng dụng được gọi qua vòng đời tương ứng; Tomcat cố gắng giải phóng classloader và tài nguyên của ứng dụng.

Nếu ứng dụng tạo thread riêng, đăng ký JDBC driver, giữ Timer, executor, ThreadLocal hoặc callback trong một thành phần sống lâu hơn Context, các tham chiếu đó có thể giữ classloader cũ sau reload/undeploy. Hậu quả là memory leak, thread leak hoặc lỗi khi deploy lại cùng ứng dụng nhiều lần.

Ứng dụng cần:

- Dừng executor, scheduler và thread do ứng dụng tạo trong lifecycle callback.
- Đóng datasource/client/resource do ứng dụng sở hữu; không đóng tài nguyên do container quản lý nếu không đúng contract.
- Gỡ listener, hook hoặc callback đã đăng ký toàn cục.
- Xóa ThreadLocal/MDC trong `finally` và không để worker thread container giữ object của classloader cũ.
- Tránh giữ static reference tới class hoặc object của ứng dụng trong thư viện cấp server.

Một lần reload thành công ở mức Context không chứng minh không có classloader leak. Cần theo dõi log Tomcat, số thread, heap và số lần redeploy trong môi trường chạy dài hạn.

## 12. Session và trạng thái người dùng khi reload/redeploy

`HttpSession` có thể được lưu trong bộ nhớ của Context, được persist hoặc được chia sẻ qua cơ chế clustering/external store tùy cấu hình. Reload hoặc redeploy có thể làm mất session nếu session không được lưu và khôi phục theo cơ chế đang dùng.

Không nên cam kết session luôn được giữ lại sau reload. Hành vi phụ thuộc:

- Session Manager đang dùng.
- Cấu hình persistence và khả năng serialize session attribute.
- Session replication hoặc external session store.
- Context path, tên ứng dụng và cách chuyển phiên bản.
- Phiên bản Tomcat và quy trình deploy cụ thể.

Các object lưu trong session cần tương thích với serialization nếu hệ thống dùng cơ chế persist/replicate yêu cầu serialization. Không lưu trực tiếp các object gắn với classloader hoặc resource runtime nếu chúng không thể khôi phục an toàn.

Để giảm ảnh hưởng tới người dùng:

- Lưu trạng thái nghiệp vụ quan trọng trong database hoặc storage bền vững, không chỉ trong session.
- Dùng external session store hoặc replication khi yêu cầu continuity qua nhiều instance.
- Dùng sticky session chỉ khi phù hợp và hiểu rằng nó không thay thế persistence/replication.
- Thiết kế client có thể đăng nhập lại hoặc khôi phục thao tác sau khi session hết hạn.
- Kiểm thử reload/redeploy trên đúng Manager/Session Manager đang chạy.

## 13. Context path, docBase và tên artifact

Context path là đường dẫn URL dùng để định tuyến request tới ứng dụng. `docBase` chỉ vị trí WAR hoặc thư mục ứng dụng. Hai khái niệm có liên quan nhưng không giống nhau.

Ví dụ Context descriptor:

```xml
<Context docBase="/srv/releases/orders" />
```

Nếu Context descriptor nằm trong thư mục cấu hình Host theo quy tắc đặt tên của Tomcat, tên file thường quyết định context path. Ví dụ `orders.xml` tương ứng Context `/orders`; `ROOT.xml` tương ứng context path rỗng. Không nên tùy tiện đặt `path` trong descriptor khi cơ chế triển khai đã suy ra path từ vị trí/tên file, vì hành vi có thể khác với mong muốn.

Với WAR nằm trong `appBase`, tên WAR thường xác định context path. Khi đổi tên WAR, có thể vô tình tạo Context mới thay vì cập nhật Context cũ. Pipeline cần giữ tên/context path ổn định hoặc chủ động cập nhật Context descriptor.

Tomcat còn hỗ trợ parallel deployment bằng WAR có version suffix, ví dụ:

```text
webapps/
├── orders##001.war
└── orders##002.war
```

Parallel deployment cho phép nhiều phiên bản cùng tồn tại dưới một context path để hỗ trợ chuyển tiếp request/session theo cơ chế của Tomcat. Đây là tính năng riêng của Tomcat và cần thiết kế quy trình retire phiên bản cũ, kiểm tra session và cleanup. Không nên dùng version suffix mà không hiểu cách Host chọn phiên bản ứng dụng cho request mới.

## 14. Chọn thao tác phù hợp theo tình huống

| Tình huống | Thao tác phù hợp | Lý do |
|---|---|---|
| Cài ứng dụng lần đầu | Deploy | Chưa có Context trong Host |
| Context đã deploy nhưng đang stopped | Start | Chỉ cần khởi chạy lại Context |
| Muốn tạm ngừng một ứng dụng nhưng giữ cấu hình | Stop | Không cần gỡ artifact |
| Cần khởi tạo lại cùng artifact | Reload | Dừng và start lại cùng Context |
| Phát hành WAR phiên bản mới | Redeploy hoặc deploy update theo công cụ | Cần thay artifact và nạp phiên bản mới |
| Gỡ ứng dụng khỏi instance | Undeploy | Loại Context khỏi Host |
| Thay đổi Connector hoặc `server.xml` | Restart Tomcat theo yêu cầu cấu hình | Đây là cấu hình cấp instance, không phải Context |
| Thay đổi file static được phục vụ trực tiếp | Theo dõi cơ chế deploy/cache; có thể không cần reload nếu tài nguyên được đọc trực tiếp | Xác minh cache và cơ chế resource trước khi reload |
| Sửa class trong `WEB-INF/classes` khi production | Redeploy có kiểm soát | Artifact nên được coi là bất biến sau phát hành |

Không dùng reload như cách chữa mọi lỗi. Nếu lỗi do cấu hình cấp Connector, database unavailable, permission hoặc dependency bên ngoài, reload có thể không giải quyết nguyên nhân và còn gây gián đoạn thêm.

## 15. Quy trình redeploy có kiểm soát

Một quy trình production cơ bản cho ứng dụng WAR:

1. **Build:** tạo WAR từ commit/version xác định và ghi lại build ID.
2. **Validate:** chạy test, kiểm tra dependency và xác nhận tương thích Java/Servlet/Tomcat.
3. **Stage:** đưa WAR vào thư mục staging, kiểm tra checksum và quyền truy cập.
4. **Drain:** loại instance khỏi load balancer hoặc đánh dấu readiness false; chờ request đang xử lý theo chính sách.
5. **Deploy:** thay artifact bằng cơ chế được chọn, chẳng hạn Manager update hoặc rollout instance mới.
6. **Start:** bảo đảm Context mới ở trạng thái running.
7. **Verify:** đọc log, kiểm tra trạng thái Context, health endpoint, database/JNDI và luồng nghiệp vụ.
8. **Route:** đưa instance mới trở lại pool traffic khi đạt readiness.
9. **Observe:** theo dõi error rate, latency, JVM, session và dependency sau phát hành.
10. **Rollback:** nếu lỗi vượt ngưỡng, triển khai lại artifact trước hoặc chuyển traffic về instance cũ.

Với nhiều instance, nên cập nhật từng nhóm nhỏ để giữ capacity phục vụ. Với blue-green, triển khai phiên bản mới trên pool riêng, kiểm tra rồi chuyển traffic; nếu có vấn đề, chuyển traffic về pool cũ. Với rolling deployment, mỗi lần chỉ drain và thay một số instance để tránh giảm capacity quá mức.

## 16. Rollback và tính tương thích dữ liệu

Rollback artifact không tự động rollback dữ liệu database. Nếu phiên bản mới đã chạy migration làm thay đổi schema hoặc ghi dữ liệu theo định dạng mới, phiên bản cũ có thể không đọc được dữ liệu đó.

Để rollback an toàn:

- Giữ artifact phiên bản trước và cấu hình tương ứng.
- Dùng migration tương thích ngược khi có thể, ví dụ expand-and-contract.
- Không xóa dữ liệu người dùng khi undeploy ứng dụng.
- Lưu session/queue/job state ở nơi có chính sách phục hồi rõ ràng.
- Xác định trước tiêu chí rollback: error rate, latency, health check, lỗi nghiệp vụ hoặc migration thất bại.
- Kiểm thử cả deploy mới và rollback trên staging.

Nếu migration phá vỡ tương thích, rollback code có thể làm hệ thống tệ hơn. Khi đó cần migration phục hồi hoặc forward fix theo kế hoạch dữ liệu; không chỉ copy WAR cũ trở lại.

## 17. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Deploy báo Context không khởi động | Lỗi `web.xml`, thiếu class, dependency xung đột hoặc listener init thất bại | Đọc log Catalina/Host/Context và stack trace đầu tiên |
| WAR có trong `webapps` nhưng ứng dụng không chạy | `deployOnStartup`/`autoDeploy` tắt, sai `appBase`, quyền file hoặc deploy lỗi | Kiểm tra Host config, file permission và Manager list |
| Reload xong vẫn chạy code cũ | Artifact không được thay, Context dùng `docBase` khác hoặc cache/resource cũ | Xác nhận docBase, checksum WAR, classloader và log deploy |
| Redeploy tạo Context path khác | Tên WAR hoặc Context descriptor thay đổi | Kiểm tra tên artifact, context path và Host deployment rules |
| Undeploy xong file vẫn còn | Artifact nằm ngoài appBase hoặc do deployment method không quản lý file nguồn | Kiểm tra docBase, Context descriptor và chính sách artifact cleanup |
| Không thể xóa/thay WAR trên Windows | File handle hoặc process còn giữ archive | Kiểm tra Context đã dừng, tiến trình, antivirus và file lock |
| Session mất sau reload | Session Manager không persist/replicate hoặc attribute không serialize được | Kiểm tra Manager, session persistence và log serialize |
| Tomcat tăng heap sau nhiều lần reload | Thread/resource/classloader leak | Kiểm tra thread, ThreadLocal, executor, JDBC driver và heap dump |
| `autoDeploy` triển khai file chưa hoàn chỉnh | Pipeline copy WAR trực tiếp vào appBase | Dùng staging và chuyển artifact hoàn chỉnh theo thao tác an toàn |
| Ứng dụng mới chạy nhưng lỗi database | JNDI/env/secret chưa đúng hoặc schema không tương thích | Kiểm tra resource binding, credentials, migration và health check |

Khi điều tra, ghi lại thời điểm thao tác, context path, artifact checksum, trạng thái Context trước/sau, log triển khai và request ID. Đừng chỉ dựa vào thông báo `OK` từ Manager; cần xác minh ứng dụng thực sự phục vụ đúng phiên bản.

## 18. Checklist trước và sau mỗi thao tác

### Trước khi deploy hoặc redeploy

- Đúng `CATALINA_BASE`, Host và context path.
- Artifact đúng phiên bản, checksum và nguồn build.
- Java, Servlet API và Tomcat tương thích.
- Quyền đọc WAR, quyền unpack vào appBase và quyền ghi work/temp/logs đã đúng.
- Cấu hình JNDI, secret, environment và TLS đã sẵn sàng.
- Có health check và rollback artifact.
- Đã drain traffic nếu thao tác có thể gây gián đoạn.

### Trước khi reload hoặc undeploy

- Đã xác định chính xác Context cần tác động.
- Request đang xử lý đã drain hoặc có timeout phù hợp.
- Dữ liệu nghiệp vụ không phụ thuộc duy nhất vào bộ nhớ Context.
- Đã đánh giá session, async task, background worker và connection pool.
- Artifact và Context descriptor cần giữ/xóa đã được xác định rõ.

### Sau thao tác

- Manager list cho thấy Context ở trạng thái mong muốn.
- Log không có lỗi deploy/startup hoặc resource binding.
- Health endpoint và luồng nghiệp vụ quan trọng hoạt động.
- Phiên bản trả về từ ứng dụng đúng build ID.
- Latency, error rate, JVM và dependency ổn định.
- Artifact cũ chỉ được dọn sau khi rollback window kết thúc.

## 19. Tự kiểm tra kiến thức

1. Deploy khác start ở điểm nào?
2. Stop có xóa WAR hoặc Context descriptor không?
3. Vì sao reload không đồng nghĩa với redeploy phiên bản mới?
4. Undeploy có luôn xóa mọi file dữ liệu mà ứng dụng từng sử dụng không?
5. `autoDeploy` và `deployOnStartup` khác nhau như thế nào?
6. Vì sao không nên copy WAR từng phần trực tiếp vào `appBase` khi `autoDeploy=true`?
7. Reload/redeploy có bảo đảm giữ nguyên `HttpSession` không? Những yếu tố nào quyết định?
8. Vì sao cần cleanup thread, ThreadLocal và executor khi Context reload hoặc undeploy?
9. Khi nào cần restart toàn bộ Tomcat thay vì reload một Context?
10. Thiết kế quy trình redeploy và rollback cho hai Tomcat instance sau load balancer.

## 20. Kết luận

Deploy tạo Context từ WAR, thư mục hoặc Context descriptor; start và stop thay đổi trạng thái chạy của Context; reload khởi tạo lại cùng ứng dụng đã deploy; undeploy gỡ Context khỏi Tomcat; còn redeploy thay phiên bản artifact hoặc cấu hình triển khai. Lựa chọn đúng thao tác giúp giới hạn phạm vi gián đoạn và tránh mất dữ liệu ngoài dự kiến. Trong production, hãy coi artifact là bất biến, dùng staging và quy trình drain/verify, theo dõi session cùng classloader, giữ khả năng rollback và luôn xác minh build đang thực sự được phục vụ sau mỗi lần phát hành.
