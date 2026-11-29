# deployOnStartup, autoDeploy và cơ chế phát hiện thay đổi

Tomcat có thể triển khai một web application khi Host khởi động, phát hiện artifact mới trong lúc server đang chạy hoặc nhận lệnh triển khai từ công cụ quản trị. Hai thuộc tính của `Host`, `deployOnStartup` và `autoDeploy`, quyết định hai thời điểm quét triển khai tự động khác nhau. Nếu hiểu nhầm chúng, ứng dụng có thể không được triển khai, tự reload ngoài ý muốn hoặc bị redeploy ngay lúc đang phục vụ request.

Bài học này giải thích cách Tomcat tìm WAR, thư mục ứng dụng và Context descriptor; phân biệt phát hiện lúc startup với lúc runtime; nhận diện thay đổi gây deploy, reload hoặc redeploy; và xây dựng cách phát hành có kiểm soát cho môi trường production.

## 1. Bức tranh chung về triển khai tự động

Một Tomcat instance có thể chứa nhiều `Host`. Mỗi Host có thư mục đặt ứng dụng (`appBase`), có thể có thư mục cấu hình Context riêng và dùng cơ chế triển khai để tạo các `Context` tương ứng với web application.

Có ba đường phổ biến để đưa ứng dụng vào Tomcat:

1. **Triển khai khi Host khởi động:** Tomcat quét những nguồn triển khai đã có sẵn; hành vi này do `deployOnStartup` kiểm soát.
2. **Triển khai tự động trong lúc Host chạy:** Tomcat định kỳ kiểm tra nguồn triển khai để phát hiện thêm, sửa, xóa; hành vi này do `autoDeploy` kiểm soát.
3. **Triển khai chủ động:** người vận hành hoặc pipeline dùng Tomcat Manager, API quản trị hoặc quy trình restart/deploy được kiểm soát.

`deployOnStartup` và `autoDeploy` không có nghĩa “Tomcat sẽ tự nạp lại mọi thay đổi cấu hình”. Chúng là cơ chế của Host deployer, chủ yếu theo dõi nguồn triển khai ứng dụng.

### 1.1. Những thành phần tham gia

| Thành phần | Vai trò |
|---|---|
| `Server` | Container cấp cao nhất của một Tomcat instance |
| `Service` | Nhóm Connector cùng Engine |
| `Engine` | Chọn Host phù hợp cho request |
| `Host` | Quản lý các web application/Context trong virtual host |
| `HostConfig` | Thành phần triển khai tự động gắn với lifecycle của Host |
| `Context` | Một web application đang được triển khai |
| `appBase` | Thư mục Host dùng để tìm WAR hoặc exploded application |
| Thư mục cấu hình Host | Chứa Context descriptor XML nằm ngoài WAR |
| Tomcat Manager | Giao diện/API thao tác deploy, reload, undeploy theo quyền quản trị |

Khi Host startup, cơ chế triển khai có thể đọc Context descriptor, WAR và thư mục ứng dụng. Trong thời gian Host đang chạy, nếu bật `autoDeploy`, Host tiếp tục kiểm tra thay đổi trong những nguồn này.

### 1.2. Sơ đồ thời điểm triển khai

~~~mermaid
flowchart TD
    A["Host bắt đầu khởi động"] --> B{"deployOnStartup?"}
    B -->|true| C["Quét nguồn triển khai ban đầu"]
    B -->|false| D["Bỏ qua lượt quét lúc startup"]
    C --> E["Tạo các Context tìm thấy"]
    D --> F["Host tiếp tục chạy"]
    E --> F
    F --> G{"autoDeploy?"}
    G -->|true| H["Kiểm tra định kỳ nguồn triển khai"]
    H --> I{"Có thêm / sửa / xóa?"}
    I -->|Có| J["Deploy, reload, redeploy hoặc undeploy tùy nguồn"]
    I -->|Không| H
    J --> H
    G -->|false| K["Không tự quét thay đổi runtime"]
    K --> L["Vẫn có thể dùng Manager / quy trình quản trị"]
~~~

Sơ đồ mô tả cơ chế ở mức vận hành. Thao tác cụ thể khi phát hiện một thay đổi còn phụ thuộc loại resource, cấu hình `Context`, trạng thái WAR/exploded directory và phiên bản Tomcat.

## 2. Host, appBase và thư mục cấu hình Context

Trước khi phân tích hai cờ, cần xác định Tomcat đang quét ở đâu.

### 2.1. appBase

`appBase` là thư mục gốc để Host tìm ứng dụng. Với cấu hình phổ biến:

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      deployOnStartup="true"
      autoDeploy="true">
</Host>
~~~

`appBase="webapps"` là đường dẫn tương đối đến `CATALINA_BASE` theo cấu hình thông thường. Nếu instance dùng `CATALINA_BASE=/srv/tomcat/shop`, thư mục ứng dụng thường là:

~~~text
/srv/tomcat/shop/webapps/
├── ROOT.war
├── orders.war
└── reports/
~~~

- `ROOT.war` biểu diễn ứng dụng root ở context path `/`.
- `orders.war` thường biểu diễn context path `/orders`.
- `reports/` là một exploded application, thường biểu diễn `/reports`.

Tomcat có thể sử dụng `appBase` tùy chỉnh; không mặc định mọi server đều dùng `$CATALINA_HOME/webapps`. Luôn xác định `CATALINA_BASE` và cấu hình Host thực tế.

### 2.2. Context descriptor ngoài WAR

Một ứng dụng cũng có thể được mô tả bằng XML bên ngoài WAR, đặt trong thư mục cấu hình Host, ví dụ:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Trong đó `Catalina` là tên Engine mặc định thường gặp và `localhost` là tên Host. Descriptor có thể tham chiếu tới artifact ở nơi khác:

~~~xml
<Context docBase="/opt/releases/orders-2.4.1.war">
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              maxActive="20" />
</Context>
~~~

Đây là ví dụ minh họa vị trí `docBase` và cách Context tham chiếu resource; để sử dụng thật cần đầy đủ cấu hình DataSource, driver và thông tin kết nối được cấp an toàn từ môi trường. Với Context descriptor tự động triển khai, context path thường được suy ra từ tên file XML, không đặt tùy tiện thuộc tính `path` trong XML.

Nếu WAR hoặc thư mục cũng có tên tương ứng trong `appBase`, phải hiểu quy tắc ưu tiên và quan hệ giữa descriptor với artifact để tránh trùng Context hoặc triển khai lại không mong muốn.

### 2.3. Các nguồn mà Host có thể nhận diện

| Nguồn | Vị trí điển hình | Ví dụ |
|---|---|---|
| Context descriptor XML | `conf/<Engine>/<Host>/` | `orders.xml` |
| WAR archive | `appBase` | `orders.war` |
| Exploded directory | `appBase` | `orders/` |
| Context XML nhúng | `META-INF/context.xml` bên trong WAR hoặc directory | Cấu hình riêng của artifact |
| Lệnh quản trị | Manager text API hoặc công cụ tương đương | Deploy artifact đến `/orders` |

Không phải tất cả các nguồn đều có tính ưu tiên và chính sách xử lý giống nhau. Hãy chọn một nguồn triển khai chính thức cho từng ứng dụng; các file còn lại phải nhất quán với nguồn đó.

## 3. deployOnStartup là gì?

`deployOnStartup` là thuộc tính của Host điều khiển việc tự động triển khai các ứng dụng tìm thấy trong lúc Host bắt đầu chạy.

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="false"
      unpackWARs="true" />
~~~

Trong ví dụ, khi Host khởi động, Tomcat vẫn quét các ứng dụng đã có sẵn trong `appBase` và nguồn cấu hình Host. Sau đó, vì `autoDeploy="false"`, Host không tiếp tục tự phát hiện các thay đổi trong lúc đang chạy.

### 3.1. Khi deployOnStartup=true

Nếu đã tồn tại:

~~~text
webapps/
├── ROOT.war
├── catalog.war
└── reports/
~~~

Tomcat có thể tạo các Context tương ứng trong quá trình startup mà không cần người vận hành gọi Manager cho từng ứng dụng.

Hệ quả:

- Thời gian Host startup có thể tăng theo số lượng và độ phức tạp của ứng dụng.
- Lỗi deploy thường xuất hiện sớm trong log startup.
- Ứng dụng eager-start Servlet, Filter hoặc Listener có thể làm startup chậm hơn.
- Source artifact và quyền file phải đúng ngay từ trước khi startup.

### 3.2. Khi deployOnStartup=false

Tomcat bỏ qua lượt triển khai tự động ban đầu của Host. Tuy vậy, các cơ chế triển khai rõ ràng bằng API/quản trị vẫn có thể được sử dụng.

Nếu đồng thời bật `autoDeploy=true`, các artifact đã có có thể được phát hiện ở chu kỳ quét sau khi Host chạy. Vì vậy `deployOnStartup=false` không đồng nghĩa với việc “ứng dụng sẽ không bao giờ tự deploy”.

### 3.3. deployOnStartup không điều khiển JVM bootstrap

Thuộc tính này không có tác dụng với:

- Thay đổi JVM arguments, heap hoặc Java runtime.
- Việc Tomcat đọc `server.xml` để tạo Server/Service/Connector.
- Cấu hình TLS cấp Connector.
- Cấu hình bootstrap trong `catalina.properties`.
- Những thành phần không phải nguồn deploy ứng dụng.

Với các thay đổi cấp bootstrap/Server, thường phải restart instance để cấu hình được nạp lại. Cơ chế triển khai tự động của Host không thay thế restart.

## 4. autoDeploy là gì?

`autoDeploy` là thuộc tính của Host cho biết Tomcat có tiếp tục kiểm tra nguồn triển khai khi Host đang chạy hay không.

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
~~~

Khi bật, Tomcat định kỳ xem xét các resource deployment. Nếu phát hiện thay đổi đáng kể, nó có thể deploy ứng dụng mới, redeploy ứng dụng đã thay đổi, reload một Context hoặc undeploy ứng dụng đã bị xóa, tùy loại resource và trạng thái liên quan.

### 4.1. autoDeploy không có nghĩa cập nhật tức thời

Khả năng phát hiện phụ thuộc chu kỳ xử lý nền của container, timestamp của file, cách filesystem đồng bộ và chính sách triển khai. Bởi vậy:

- Sửa file không bảo đảm Context đổi ngay tại thời điểm ghi file.
- Có thể có độ trễ trước khi log xuất hiện.
- Một lần copy WAR lớn có thể kéo dài qua nhiều chu kỳ kiểm tra.
- Timestamp giữ nguyên hoặc thay đổi không nhất quán có thể gây khó xác định chính xác lúc phát hiện.

Không dựa vào một khoảng chờ cố định như “5 giây chắc chắn sẽ redeploy”. Hãy quan sát log và trạng thái Context để xác nhận.

### 4.2. autoDeploy không theo dõi mọi file

Host deployer không phải một config watcher tổng quát. Ví dụ:

- Sửa `server.xml` không tự đổi Connector port đang chạy.
- Sửa JVM option không tự thay heap.
- Thay biến môi trường không tự cập nhật process hiện tại.
- Sửa file cấu hình nghiệp vụ nằm ngoài các watched resource không bảo đảm được nạp lại.
- Đổi giá trị đã được ứng dụng đọc trong `init()` thường cần lifecycle refresh của ứng dụng.

Chỉ những thay đổi thuộc nguồn triển khai hoặc resource mà Tomcat/framework được cấu hình theo dõi mới có thể kích hoạt hành vi tự động tương ứng.

### 4.3. Vì sao production thường hạn chế autoDeploy?

Khi `autoDeploy=true`, một tác động lên thư mục deployment có thể làm ứng dụng ngừng phục vụ ngoài thời điểm release đã lên kế hoạch:

- Công cụ đồng bộ đẩy WAR từng phần.
- Pipeline copy nhầm artifact cũ lên file hiện tại.
- Một script sửa Context descriptor trong lúc đang chạy.
- File timestamp bị cập nhật do backup, packaging hoặc thao tác thủ công.
- Nhiều người cùng quản lý `appBase` hoặc `configBase`.

Với production có quy trình CI/CD, nhiều đội chọn `autoDeploy=false` và dùng Manager hoặc rolling deployment có kiểm soát. Nếu cần giữ autoDeploy, phải bảo đảm upload hoàn chỉnh trước khi đặt artifact vào đường dẫn được quét và có monitoring cho mỗi sự kiện deploy.

## 5. Bốn tổ hợp deployOnStartup và autoDeploy

Hai thuộc tính độc lập nên tạo thành bốn cách vận hành.

| deployOnStartup | autoDeploy | Lúc Host startup | Sau khi Host đã chạy |
|---|---|---|---|
| `true` | `true` | Quét và deploy artifact hiện có | Tiếp tục quét, có thể phát hiện thêm/sửa/xóa |
| `true` | `false` | Quét và deploy artifact hiện có | Không tự quét thay đổi; triển khai chủ động |
| `false` | `true` | Bỏ lượt quét startup | Có thể deploy artifact ở lượt quét nền tiếp theo |
| `false` | `false` | Không tự quét khi startup | Không tự quét runtime; cần cơ chế deploy chủ động |

### 5.1. Tổ hợp cho development

Khi phát triển local, `deployOnStartup=true` và `autoDeploy=true` có thể thuận tiện vì thả WAR mới vào `appBase` và chờ Tomcat xử lý.

Hạn chế: việc tự redeploy có thể mất session hoặc làm đứt request; build tool tạo file trung gian ngay trong `appBase` có thể kích hoạt thay đổi chưa hoàn chỉnh.

### 5.2. Tổ hợp cho production dùng artifact có phiên bản

`deployOnStartup=true` và `autoDeploy=false` thường phù hợp khi artifact được chuẩn bị đầy đủ trước khi node start, ví dụ container image bất biến hoặc một instance được cấu hình trước khi restart.

Ứng dụng được triển khai lúc startup; thay đổi về sau phải đi qua pipeline, Manager hoặc restart có kiểm soát theo thiết kế.

### 5.3. Tổ hợp chỉ deploy khi có lệnh quản trị

`deployOnStartup=false` và `autoDeploy=false` phù hợp khi tổ chức muốn mọi ứng dụng được tạo bằng thao tác triển khai rõ ràng. Cần bảo đảm chính công cụ quản trị thực sự triển khai các Context bắt buộc và quy trình recovery sau restart không phụ thuộc vào quét tự động.

## 6. Cơ chế tìm nguồn và xác định tên Context

Tomcat cần quyết định một WAR, directory hoặc XML tương ứng với web application nào.

### 6.1. Suy context path từ tên artifact

| Tên trong appBase hoặc configBase | Context path thường gặp |
|---|---|
| `ROOT.war` hoặc `ROOT.xml` | `/` |
| `shop.war` hoặc `shop.xml` | `/shop` |
| `admin#metrics.war` | `/admin/metrics` |
| `shop##v2.war` | `/shop` với deployment version `v2` |

Cơ chế dấu `#` và `##` phục vụ nested context path và parallel deployment theo quy tắc đặt tên của Tomcat. Không tự đặt `path` tùy tiện trong Context descriptor cho ứng dụng auto-deploy và giả định nó sẽ ghi đè quy tắc tên.

### 6.2. Thứ tự nguồn deployment

Khi một Context có nhiều khả năng đại diện, Host deployer phải áp dụng quy tắc xử lý Context descriptor, WAR và exploded directory để tránh triển khai cùng Context nhiều lần. Về nguyên tắc, descriptor XML ngoài có thể xác định `docBase`, còn WAR và directory là các nguồn artifact.

Ví dụ một Host có:

~~~text
conf/Catalina/localhost/shop.xml
webapps/shop.war
webapps/shop/
~~~

Ba entry không mặc nhiên là ba ứng dụng độc lập. Chúng có thể thuộc cùng một Context và bị ảnh hưởng bởi cách Tomcat chọn nguồn chính, theo dõi thay đổi hoặc giải nén lại.

Trong production, xác định rõ:

1. Context có do XML ngoài quản lý không?
2. `docBase` thực sự nằm ở đâu?
3. WAR hay directory là nguồn artifact chính?
4. `unpackWARs` bật hay tắt?
5. Có file cũ để lại từ một lần deploy trước không?

Không sửa đồng thời WAR, exploded directory và XML của cùng ứng dụng khi chưa nắm rõ quan hệ giữa chúng.

## 7. WAR và exploded directory với unpackWARs

`unpackWARs` điều khiển việc Tomcat có giải nén WAR khi deploy hay không.

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      deployOnStartup="true"
      autoDeploy="true" />
~~~

### 7.1. unpackWARs=true

Một `shop.war` có thể được giải nén thành:

~~~text
webapps/
├── shop.war
└── shop/
    ├── index.html
    ├── WEB-INF/
    │   ├── classes/
    │   ├── lib/
    │   └── web.xml
    └── META-INF/
~~~

WAR vẫn có thể được coi là artifact gốc. Nếu WAR thay đổi, Tomcat có thể redeploy và giải nén lại directory, tùy quy tắc triển khai. Do đó không chỉnh sửa thủ công file trong exploded directory rồi kỳ vọng sửa đổi đó tồn tại sau lần deploy tiếp theo.

### 7.2. unpackWARs=false

Tomcat có thể phục vụ ứng dụng từ WAR mà không tạo exploded directory tương ứng theo cách thông thường. Hành vi cụ thể đối với JSP, static resource hoặc tài nguyên cần giải nén phụ thuộc implementation.

Thay `unpackWARs` không phải cách kích hoạt reload code đang chạy. Thuộc tính thuộc Host configuration, vì vậy khi thay cấu hình Host trong `server.xml`, cần restart để cấu hình mới được tạo và áp dụng nhất quán.

### 7.3. Directory không kèm WAR

Nếu chỉ có thư mục `webapps/shop/` chứa ứng dụng đã giải nén, nó có thể là nguồn deploy trực tiếp. Tuy nhiên, thay file bên trong directory không luôn đồng nghĩa redeploy toàn ứng dụng. Cần phân biệt những tài nguyên được Tomcat theo dõi riêng và những tài nguyên được đọc trực tiếp hoặc cache.

## 8. Phát hiện thêm, sửa và xóa artifact

Có ba lớp sự kiện chính: nguồn mới xuất hiện, nguồn hiện có thay đổi và nguồn bị loại bỏ.

| Sự kiện | Hành vi có thể xảy ra khi autoDeploy bật | Điều cần kiểm tra |
|---|---|---|
| WAR mới xuất hiện trong appBase | Deploy Context mới | Context path có trùng ứng dụng hiện có không |
| WAR đang là nguồn deploy được thay bằng bản khác | Redeploy Context | Có gián đoạn request/session và artifact có hoàn chỉnh không |
| Context descriptor XML mới xuất hiện | Deploy Context từ descriptor | `docBase`, resource và path |
| Context descriptor XML bị sửa | Redeploy hoặc tái tạo Context theo quy tắc phiên bản | Resource, classloader và log |
| WAR hoặc descriptor nguồn bị xóa | Có thể undeploy hoặc đổi nguồn deploy | Có exploded directory hoặc descriptor còn lại không |
| Thay watched resource | Có thể reload Context | Resource đó được theo dõi ở đâu và theo cơ chế nào |
| Thay static file trong exploded directory | Có thể phản ánh ở lần đọc sau | Cache Tomcat, proxy, CDN và browser |
| Thay class/JAR khi reloadable không bật | Không nên mặc định reload tự động | Cần redeploy/reload có kiểm soát |

Cột “có thể xảy ra” là chủ đích: hành vi phụ thuộc vào chính xác nguồn deployment được Host ghi nhận, quan hệ giữa WAR/descriptor/directory và phiên bản Tomcat. Không coi bảng này là cam kết về từng file bất kỳ.

### 8.1. Tại sao timestamp quan trọng?

Tomcat cần một tín hiệu để xác định resource đã đổi. Mốc sửa file và thông tin resource là một phần của quá trình phát hiện.

Các thao tác có thể làm kiểm tra trở nên khó hiểu:

- Copy đè file nhưng giữ nguyên timestamp.
- Đồng bộ file qua filesystem có độ phân giải thời gian thấp.
- Ghi WAR trong nhiều bước.
- Công cụ build thay file theo cách cập nhật metadata ngoài dự đoán.
- Nhiều nguồn deployment cùng chỉ vào một Context.

Khi nghi ngờ phát hiện sai, kiểm tra timestamp, kích thước, checksum của artifact cùng log HostConfig. Đừng chỉ xem tên file và cho rằng phiên bản mới đã chạy.

## 9. Phân biệt deploy, reload, redeploy và restart

Đây là các thao tác khác nhau về phạm vi và hệ quả.

| Thao tác | Ý nghĩa | Phạm vi thường ảnh hưởng |
|---|---|---|
| Deploy | Tạo và khởi động một Context từ nguồn ứng dụng | Một web application |
| Reload | Dừng và khởi động lại Context đang có, tạo lại vòng đời của web app | Một web application |
| Redeploy | Tháo bỏ và triển khai lại Context từ nguồn deployment | Một web application/artifact |
| Undeploy | Gỡ Context khỏi Host, có thể thay đổi file deployment tùy công cụ | Một web application |
| Restart Tomcat | Dừng và tạo lại JVM/server instance | Toàn bộ ứng dụng trong instance |

### 9.1. Reload khi cấu hình ứng dụng cần được nạp lại

Reload có thể khởi tạo lại các Servlet, Filter, Listener và classloader của Context, đồng thời đọc lại resource ứng dụng theo lifecycle. Nó có thể được kích hoạt bằng Manager hoặc qua resource mà Tomcat theo dõi cho reload.

Reload không thay thế việc triển khai một WAR mới nếu nguồn artifact và metadata deployment đã thay đổi và cần kiểm soát release.

### 9.2. Redeploy khi WAR hoặc descriptor thay đổi

Redeploy phù hợp khi thay artifact, Context descriptor hoặc metadata triển khai. Nó có thể tạo Context mới và bỏ Context cũ. Điều này ảnh hưởng đến session trong bộ nhớ, async task, WebSocket và resource riêng của web application.

### 9.3. Restart khi thay cấu hình Server

Thay các thành phần cấp `Server`, `Service`, `Connector`, `Engine` hoặc `Host` trong `server.xml` thường cần restart Tomcat. Việc thay `deployOnStartup` hoặc `autoDeploy` trong file này cũng cần startup/configuration lifecycle phù hợp để thay đổi được áp dụng.

Không kỳ vọng Host phát hiện sửa `server.xml` rồi tự cập nhật cờ đang chạy.

## 10. WatchedResource và cơ chế reload của Context

Tomcat có thể theo dõi những resource được chỉ định bởi Context. Ví dụ một Context descriptor có thể khai báo:

~~~xml
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
    <WatchedResource>WEB-INF/tomcat-web.xml</WatchedResource>
</Context>
~~~

Các đường dẫn trong ví dụ tương đối với web application. Khi cấu hình theo dõi phù hợp và Host đang xử lý kiểm tra tự động, thay đổi ở một watched resource có thể làm Context reload.

### 10.1. WatchedResource không phải file watcher tùy ý

Không thêm mọi file nghiệp vụ vào `WatchedResource` rồi mặc định sẽ có “hot refresh”. Reload có nghĩa dừng và khởi động lại Context, không có nghĩa thay trực tiếp giá trị trên object đang chạy.

Hãy phân biệt:

- Thay file và ứng dụng tự đọc lại qua API/config service: **runtime refresh** do ứng dụng thiết kế.
- Tomcat nhận thấy `WatchedResource` đổi và reload Context: **lifecycle reload**.
- WAR hoặc Context descriptor nguồn đổi: thường là **deployment/redeployment**.
- JVM/Server configuration đổi: thường cần **restart**.

### 10.2. Context reloadable

Thuộc tính `reloadable` có thể cho Tomcat theo dõi thay đổi class và JAR trong `WEB-INF/classes` và `WEB-INF/lib`:

~~~xml
<Context reloadable="true" />
~~~

Điều này hữu ích trong development, nhưng gây overhead và có thể reload Context ngoài dự kiến khi file thay đổi. Trên production, thông thường đặt `reloadable="false"` (hoặc để mặc định) và phát hành artifact có phiên bản.

`reloadable` không tương đương `autoDeploy`:

| Thuộc tính | Phạm vi | Mục đích |
|---|---|---|
| `autoDeploy` | Host | Theo dõi nguồn deployment khi Host chạy |
| `deployOnStartup` | Host | Quét nguồn deployment tại startup |
| `reloadable` | Context | Theo dõi một số class/JAR của ứng dụng |
| `WatchedResource` | Context | Xác định resource có thể kích hoạt reload |
| `unpackWARs` | Host | Quyết định cách giải nén WAR |

## 11. Context XML nhúng và deployXML/copyXML

Một WAR có thể chứa:

~~~text
shop.war
└── META-INF/
    └── context.xml
~~~

Tomcat có chính sách về việc chấp nhận descriptor nhúng trong artifact.

- `deployXML` liên quan đến việc Tomcat có sử dụng Context XML nhúng trong web application hay không.
- `copyXML` điều khiển hành vi sao chép descriptor XML nhúng sang vị trí cấu hình Host trong trường hợp phù hợp.

Hai thuộc tính này khác `autoDeploy` và `deployOnStartup`. Một Host có thể bật quét deployment nhưng áp dụng chính sách hạn chế descriptor XML nhúng.

### 11.1. Vì sao cần kiểm soát descriptor nhúng?

Context XML có thể tham chiếu tới JNDI resource, đường dẫn file, cấu hình Session Manager hoặc các thành phần ảnh hưởng đến ứng dụng. Nếu cho phép artifact tùy ý cung cấp những cấu hình này, người tạo WAR có thể tác động ngoài ý muốn đến môi trường server.

Vì vậy:

1. Xác định có cho phép Context XML nhúng không.
2. Đảm bảo mọi nguồn WAR được xây dựng và phê duyệt từ pipeline tin cậy.
3. Tách resource và secret phụ thuộc môi trường khỏi artifact khi phù hợp.
4. Hiểu quan hệ giữa bản XML nhúng và descriptor đã được copy ra `configBase`.
5. Kiểm tra log deploy để biết descriptor nào đang thực sự có hiệu lực.

Sửa `META-INF/context.xml` trong WAR không đảm bảo Tomcat dùng bản mới nếu Context bên ngoài hoặc bản đã copy đang là nguồn cấu hình chính thức.

## 12. Quy trình phát hành WAR khi autoDeploy=true

Cơ chế tự deploy thuận tiện nhưng tạo nguy cơ phát hiện file chưa hoàn tất. Quy trình cần ngăn Host quét phải artifact đang được ghi.

### 12.1. Không copy dở WAR vào appBase

Ví dụ nguy hiểm:

~~~bash
cp /build/orders.war /srv/tomcat/webapps/orders.war
~~~

Nếu `autoDeploy=true`, Tomcat có thể kiểm tra trong khi file đang được copy; tùy thời điểm và filesystem, deployment có thể bắt gặp artifact chưa hoàn chỉnh. Hệ quả có thể là lỗi ZIP, lỗi giải nén hoặc redeploy ngoài ý muốn.

### 12.2. Chuẩn bị ngoài thư mục được quét

Quy trình an toàn hơn:

1. Build WAR và chạy kiểm tra archive.
2. Tính SHA-256 của artifact đã phê duyệt.
3. Copy artifact đến khu vực staging không bị Host scan.
4. Xác minh checksum ở server đích.
5. Đưa node ra khỏi load balancer nếu cần.
6. Di chuyển/rename artifact hoàn chỉnh vào vị trí deployment bằng thao tác nguyên tử khi filesystem hỗ trợ.
7. Theo dõi log HostConfig, Context startup và application health.
8. Đưa node trở lại nhận traffic khi mọi kiểm tra đạt.

Rename nguyên tử chỉ được bảo đảm trong những điều kiện cụ thể, thường khi source và destination ở cùng filesystem. Không giả định thao tác copy qua network share hay giữa hai volume là nguyên tử.

### 12.3. Bản artifact có version

Khi sử dụng parallel deployment của Tomcat, tên WAR có thể chứa version, chẳng hạn `orders##20261128.war`. Cách này hỗ trợ nhiều phiên bản Context cùng context path và có thể giúp chuyển phiên bản cho request mới.

Nó không tự giải quyết mọi vấn đề migration database, session format hoặc client compatibility. Phải kiểm thử cách session được gắn với phiên bản và thời điểm loại bỏ bản cũ.

## 13. Quy trình phát hành khi autoDeploy=false

Trong môi trường kiểm soát chặt, pipeline có thể tắt auto-deploy trong lúc chạy và dùng deploy chủ động.

### 13.1. Manager text API

Nếu đã cài Tomcat Manager và có quyền phù hợp, API quản trị cho phép deploy WAR. Ví dụ endpoint:

~~~text
/manager/text/deploy?path=/orders&update=true
~~~

`update=true` cho phép thay ứng dụng hiện có theo cơ chế Manager. Cách dùng endpoint, quyền Manager và đường dẫn upload phải phù hợp Tomcat version cùng cấu hình bảo mật của instance.

Các thao tác khác thường gặp:

~~~text
/manager/text/list
/manager/text/reload?path=/orders
/manager/text/undeploy?path=/orders
~~~

- `list` quan sát ứng dụng đang triển khai.
- `reload` khởi động lại Context đã có.
- `undeploy` gỡ ứng dụng; tùy phương thức và nguồn deploy, có thể xóa file đã triển khai.

Không dùng `undeploy` như bước thử nghiệm tùy tiện trên production. Luôn biết rõ artifact nào do Manager quản lý và có bản rollback trước khi gỡ.

### 13.2. Giới hạn quyền Manager

Tomcat Manager là bề mặt quản trị mạnh. Cần:

- Giới hạn truy cập từ mạng quản trị.
- Dùng TLS và xác thực phù hợp.
- Cấp đúng role quản lý qua text API.
- Không lưu password quản trị vào shell history hoặc CI log.
- Audit người và pipeline đã triển khai phiên bản nào.
- Tránh hai pipeline cùng thao tác trên một Context.

Đặt `autoDeploy=false` không làm Manager mất khả năng deploy; đây là hai cơ chế khác nhau.

### 13.3. Startup-based deployment

Với instance được đóng gói bất biến, quy trình khác là tạo image hoặc thư mục ứng dụng hoàn chỉnh trước khi Tomcat start, bật `deployOnStartup=true` và cho instance startup. Khi cần release mới, tạo node mới rồi chuyển traffic theo rolling rollout.

Cách này giúp mỗi node chạy đúng bộ artifact gắn với phiên bản đã kiểm tra và tránh chỉnh sửa thư mục app đang phục vụ.

## 14. Hệ quả đối với request, session và tài nguyên

Mọi lần reload/redeploy đều có phạm vi ảnh hưởng đến ứng dụng, kể cả khi JVM Tomcat vẫn chạy.

### 14.1. Request đang chạy

Request đồng bộ đang được xử lý có thể bị gián đoạn hoặc thất bại. Kết nối WebSocket, long polling và asynchronous processing có thể bị đóng. Nếu deployment xảy ra tự động mà không drain traffic, client có thể thấy lỗi 5xx hoặc connection reset.

Nên:

- Ngừng gửi request mới đến node.
- Drain connection trong thời hạn được đo.
- Đặt timeout cho request và dependency.
- Triển khai từng node khi có nhiều replica.
- Xác minh health và error rate sau mỗi lần deploy.

### 14.2. Session

Session có thể bị mất hoặc được phục hồi tùy session manager, persistence/replication và khả năng serialize của attribute. Không mặc định auto-redeploy sẽ giữ nguyên session.

Nếu hệ thống cần zero-downtime ở cấp người dùng, hãy kiểm tra:

- Session cookie và route affinity.
- Khả năng khôi phục hoặc chia sẻ session.
- Session schema giữa hai phiên bản.
- WebSocket reconnect.
- Idempotency của request có thể được retry.
- Tính tương thích dữ liệu khi chạy nhiều phiên bản ứng dụng cùng lúc.

### 14.3. Classloader và thread leak

Reload/redeploy tạo vòng đời mới cho ứng dụng. Thread, scheduler, JDBC connection hoặc ThreadLocal không được dọn dẹp có thể giữ classloader cũ, gây memory leak khi deploy lặp lại.

Ứng dụng phải thực hiện cleanup qua `ServletContextListener.contextDestroyed()`, `Servlet.destroy()` hoặc lifecycle của framework và bảo đảm các task có thể nhận interrupt.

## 15. Kiểm tra cấu hình đang dùng trên server

Trước khi kết luận một thay đổi “không được auto-deploy”, phải xác minh cấu hình thực tế.

### 15.1. Xác định instance và Host

Ghi nhận:

- `CATALINA_HOME` và `CATALINA_BASE`.
- Engine/Host đang phục vụ request.
- `appBase` đang dùng, kể cả nếu không phải `webapps`.
- `deployOnStartup`, `autoDeploy` và `unpackWARs`.
- Nguồn chính của Context: XML ngoài, WAR hay directory.
- `docBase` và context path thực tế.
- Có Manager, pipeline hoặc operator nào cũng có quyền deploy không.

Một máy chủ có thể chạy nhiều Tomcat instance hoặc nhiều Host, nên sửa sai `appBase` sẽ không ảnh hưởng ứng dụng người dùng đang truy cập.

### 15.2. Kiểm tra log

Các log cần xem, tùy cấu hình logging:

- Catalina log hoặc stdout/stderr của service.
- Log deployment của HostConfig.
- Log ứng dụng khi Context start/stop.
- Lỗi Servlet, Filter, Listener hoặc JNDI.
- Lỗi unpack WAR, archive, classloading và tài nguyên.

Tìm những chuỗi sự kiện cho biết Tomcat đang deploy WAR, deploy directory, deploy descriptor, reload hoặc undeploy. Đối chiếu timestamp với lần sửa artifact và trạng thái request.

### 15.3. Xác minh đúng binary

Không chỉ nhìn tên `orders.war`. Kiểm tra SHA-256 của WAR, version được ứng dụng expose và build revision được ghi vào manifest hoặc metadata. Nếu Context được deploy từ exploded directory, xác định nguồn artifact tạo ra directory đó.

Nếu một WAR mới đã xuất hiện nhưng response vẫn ở version cũ, hãy kiểm tra Context thực tế, log, proxy cache, routing và liệu ứng dụng có chạy ở node khác không.

## 16. Troubleshooting các tình huống phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách xác minh / xử lý |
|---|---|---|
| WAR có sẵn lúc start nhưng không deploy | `deployOnStartup=false`, sai `appBase`, artifact lỗi | Kiểm tra Host thực tế, Manager list và startup log |
| Copy WAR mới mà không có thay đổi | `autoDeploy=false` hoặc nguồn deploy không được quét | Kiểm tra cờ Host, vị trí artifact và lệnh deploy chủ động |
| deployOnStartup=false nhưng app vẫn tự xuất hiện | `autoDeploy=true` đã quét sau startup | Kiểm tra log thời điểm deploy và hai cờ |
| App tự restart lúc đang chạy | Thay WAR, Context XML hoặc watched resource | Kiểm tra HostConfig log, timestamp và script đồng bộ |
| Sửa `server.xml` nhưng Connector không đổi | Host auto-deploy không áp dụng cho config bootstrap | Restart có kiểm soát sau khi validate cấu hình |
| Đã thay WAR nhưng class cũ vẫn chạy | Sửa sai artifact, Context deploy từ XML `docBase` khác, request đến node khác | Xác định docBase, checksum, version endpoint và routing |
| Exploded directory mất file đã chỉnh tay | WAR được deploy/giải nén lại | Không sửa output exploded; sửa source và phát hành WAR mới |
| WAR báo lỗi ZIP khi deploy | File bị copy dở hoặc archive lỗi | Kiểm tra `unzip -t`, checksum và quy trình atomic promotion |
| Hai nguồn cùng đại diện một app | XML ngoài, WAR và directory có quan hệ không rõ | Xác định nguồn chính thức, tránh duplicate Context |
| Sửa web.xml nhưng không reload | autoDeploy hoặc watched resource không hoạt động như kỳ vọng | Kiểm tra HostConfig/Context config và reload chủ động |
| Thay JAR không kích hoạt reload | `reloadable=false` và file không thuộc cơ chế theo dõi đang bật | Redeploy WAR có phiên bản |
| Session mất sau redeploy | Không có persistence/replication tương thích hoặc request bị ngắt | Kiểm tra session manager, drain và rollout |
| WAR deploy được nhưng API lỗi | Context start không đồng nghĩa ứng dụng hoạt động | Smoke test, JNDI, connection pool, log và readiness |
| Manager deploy thành công nhưng autoDeploy lại can thiệp | Hai cơ chế thao tác cùng nguồn ứng dụng | Chọn một quy trình quản lý và thống nhất artifact ownership |

## 17. Bài lab: quan sát deployOnStartup và autoDeploy

Thực hiện trong Tomcat local hoặc staging dành riêng cho học tập. Không thử bằng Context phục vụ traffic production.

### Bước 1: Chuẩn bị ứng dụng nhỏ

Build `demo.war` có endpoint `/demo/version` trả về version như `v1` hoặc `v2`. Log rõ sự kiện khởi tạo và dừng web application bằng `ServletContextListener`.

Chuẩn bị các file:

~~~text
lab/
├── demo-v1.war
└── demo-v2.war
~~~

Kiểm tra hai WAR đều đọc được và xác định version bằng checksum.

### Bước 2: Chỉ deploy lúc startup

Cấu hình Host:

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      deployOnStartup="true"
      autoDeploy="false" />
~~~

Đặt bản v1 dưới tên `webapps/demo.war` trước khi start Tomcat. Khởi động và xác minh `/demo/version` trả `v1`.

Thay WAR bằng v2 trong lúc Tomcat đang chạy theo quy trình lab. Quan sát rằng Host không tự quét runtime vì `autoDeploy=false`. Sau khi restart, startup deployment có thể nhận v2. Ghi lại log và thời gian thay đổi.

### Bước 3: Bật autoDeploy

Đổi Host configuration sang `autoDeploy=true`, restart để áp dụng cấu hình mới. Thực hiện thay WAR v1 bằng v2 bằng một thao tác an toàn trong lab.

Theo dõi:

- Log phát hiện WAR thay đổi.
- Thời điểm Context dừng và khởi động lại.
- Response của `/demo/version`.
- Request bị ảnh hưởng và thời gian ngừng phục vụ.

Không giả định việc phát hiện sẽ tức thời hoặc có độ trễ cố định.

### Bước 4: Kiểm tra tổ hợp chỉ chạy autoDeploy

Đặt `deployOnStartup=false` và `autoDeploy=true` rồi restart Tomcat với `demo.war` đã nằm trong `appBase`. Quan sát Host bỏ lượt deploy startup nhưng có thể nhận diện artifact trong chu kỳ kiểm tra nền sau đó.

Ghi rõ mốc startup, mốc deploy và version response.

### Bước 5: Thử WatchedResource và reloadable

Trong lab riêng, cấu hình `WatchedResource` cho `WEB-INF/web.xml` hoặc `reloadable=true` để theo dõi class/JAR. Chỉnh đúng resource theo hướng dẫn của bài lab.

So sánh log và hành vi với lúc thay WAR:

- Thay WAR thường đi theo đường deployment.
- Thay watched resource có thể kích hoạt Context reload.
- Thay class/JAR chỉ được theo dõi theo quy tắc `reloadable` và môi trường.

Khôi phục `reloadable=false` sau lab và tránh để cơ chế này bật ngoài ý muốn trên production.

### Bước 6: Ghi kết quả

| Thử nghiệm | deployOnStartup | autoDeploy | Thay đổi | Kết quả quan sát |
|---|---|---|---|---|
| A | true | false | WAR đã có trước startup | Ghi log và version |
| B | true | false | Thay WAR lúc đang chạy | Ghi có/không redeploy |
| C | true | true | Thay WAR lúc đang chạy | Ghi thời điểm redeploy |
| D | false | true | WAR có sẵn trước startup | Ghi mốc quét nền |
| E | Theo cấu hình | true | Thay watched resource | Ghi reload/redeploy thực tế |

Kết luận nên dựa vào log và trạng thái Context của phiên bản Tomcat đã thử, không chỉ dựa vào việc endpoint trả về dữ liệu mới.

## 18. Checklist triển khai cho production

### Trước khi phát hành

- [ ] Xác định chính xác Tomcat instance, Host và `appBase`.
- [ ] Xác nhận `deployOnStartup` và `autoDeploy` đang được cấu hình đúng chính sách.
- [ ] Xác định nguồn artifact duy nhất của Context: WAR, directory hay XML + `docBase`.
- [ ] Xác minh checksum, Java/Tomcat compatibility và WAR integrity.
- [ ] Kiểm tra `unpackWARs`, `deployXML`, `copyXML`, `WatchedResource` và `reloadable` khi có sử dụng.
- [ ] Bảo đảm không có watcher hoặc pipeline khác vô tình thao tác cùng Context.
- [ ] Chuẩn bị health check, log, metric và artifact rollback.

### Trong lúc phát hành

- [ ] Upload WAR hoàn chỉnh ngoài thư mục auto-scanned trước khi promotion.
- [ ] Drain traffic nếu triển khai ảnh hưởng request đang chạy.
- [ ] Theo dõi sự kiện deploy/reload/redeploy trong log.
- [ ] Xác minh đúng context path, `docBase` và build revision.
- [ ] Không can thiệp đồng thời vào WAR và exploded directory.
- [ ] Rollout lần lượt từng node khi có nhiều replica.

### Sau khi phát hành

- [ ] Kiểm tra Manager list hoặc công cụ quan sát tương đương.
- [ ] Kiểm tra endpoint version, health/readiness và các luồng nghiệp vụ quan trọng.
- [ ] Theo dõi HTTP 5xx, latency, session, thread pool và connection pool.
- [ ] Đảm bảo không xảy ra deploy lặp ngoài dự kiến.
- [ ] Ghi nhận checksum của artifact thực tế và thời điểm deploy.
- [ ] Giữ artifact cũ cùng quy trình rollback đã xác minh.

## 19. Kết quả cần đạt

Sau bài học, người học cần có thể:

- Giải thích sự khác nhau giữa `deployOnStartup` và `autoDeploy`.
- Dự đoán hành vi cơ bản của bốn tổ hợp giá trị true/false.
- Xác định `appBase`, Context descriptor, `docBase`, WAR và exploded directory.
- Phân biệt deploy, reload, redeploy, undeploy và restart Tomcat.
- Hiểu phạm vi của `WatchedResource`, `reloadable`, `unpackWARs`, `deployXML` và `copyXML`.
- Phân tích vì sao một thay đổi file được hoặc không được phát hiện.
- Tránh redeploy ngoài ý muốn khi copy WAR và vận hành `autoDeploy=true`.
- Xây dựng quy trình phát hành chủ động với Manager, staging, rolling deployment và rollback.
- Dùng log, checksum, build revision và health check để xác minh phiên bản đang phục vụ.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 – Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): thuộc tính `autoDeploy`, `deployOnStartup`, `appBase` và chính sách Host.
- [Apache Tomcat 10.1 – Automatic Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/automatic-deployment.html): các nguồn deployment và hành vi khi artifact thay đổi.
- [Apache Tomcat 10.1 – Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `reloadable`, `WatchedResource` và Context descriptor.
- [Apache Tomcat 10.1 – Manager App HOW-TO](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): các thao tác deploy, reload, list và undeploy.
- [Apache Tomcat 10.1 – Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/): cách đóng gói và tổ chức web application.

**Nguyên tắc vận hành:** `deployOnStartup` quyết định lượt quét khi Host bắt đầu; `autoDeploy` quyết định các lượt kiểm tra trong lúc Host chạy. Cần nhìn thêm nguồn deployment, resource được theo dõi và cơ chế quản trị thực tế để xác định thay đổi nào sẽ kích hoạt reload, redeploy hay cần restart. Trong production, ưu tiên artifact đã xác minh, quyền sở hữu rõ ràng và rollout có kiểm soát.

