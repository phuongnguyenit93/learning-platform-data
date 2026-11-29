# Tránh xung đột giữa WAR, thư mục và descriptor cùng tên

## 1. Vì sao có thể xảy ra xung đột khi triển khai?

Trong Apache Tomcat, một ứng dụng web có thể được mô tả đồng thời bằng tệp WAR, thư mục chứa nội dung đã giải nén và Context descriptor XML. Khi các thành phần này cùng tên, chúng có thể là **các biểu diễn hợp lệ của một Context**, nhưng cũng có thể gây nhầm nguồn triển khai, trùng Context, sử dụng bản ứng dụng cũ hoặc kích hoạt reload/redeploy ngoài ý muốn.

Ví dụ, trong một Tomcat instance có:

~~~text
$CATALINA_BASE/
├── conf/Catalina/localhost/
│   └── orders.xml
└── webapps/
    ├── orders.war
    └── orders/
        ├── META-INF/
        ├── WEB-INF/
        └── index.jsp
~~~

Không thể kết luận chỉ từ danh sách file rằng Tomcat đã tạo ba ứng dụng. Nếu Host đặt unpackWARs=true, thư mục orders/ có thể là đầu ra do Tomcat bung orders.war; orders.xml có thể là cấu hình của chính Context /orders. Rủi ro thực sự nảy sinh khi **các nguồn này do các quy trình khác nhau quản lý hoặc chỉ tới nội dung khác nhau**.

Để xử lý an toàn, người vận hành cần trả lời: Context path được xác định từ đâu, nội dung được lấy từ WAR hay thư mục nào, descriptor nào có hiệu lực, ai chịu trách nhiệm cập nhật artifact, và thay đổi sẽ kích hoạt reload hay redeploy?

## 2. Phân biệt ba đối tượng triển khai

| Thành phần | Ví dụ | Vai trò | Điều cần kiểm soát |
|---|---|---|---|
| WAR | webapps/orders.war | Artifact đóng gói ứng dụng, chứa WEB-INF, lớp Java, thư viện và tài nguyên | Tên, phiên bản, checksum và nguồn phát hành |
| Thư mục ứng dụng | webapps/orders/ | Cây tài nguyên của ứng dụng, có thể do Tomcat giải nén hoặc triển khai độc lập | Nguồn tạo thư mục, quyền ghi và đồng bộ với WAR |
| Context descriptor | conf/Catalina/localhost/orders.xml | XML cấu hình một Context, có thể chỉ rõ docBase, Resource, Manager, Loader | Tên file, vị trí và mức ưu tiên so với descriptor đóng gói |
| Descriptor đóng gói | META-INF/context.xml trong WAR | Cấu hình Context đi cùng artifact | Chính sách deployXML/copyXML và cấu hình bên ngoài |
| Cấu hình mặc định | conf/context.xml | Cấu hình nền cho các Context thuộc instance | Không nhầm với descriptor riêng của /orders |

WAR trả lời câu hỏi **triển khai nội dung gì**. Thư mục là một cách Tomcat truy cập nội dung đó. Context descriptor trả lời **ứng dụng được chạy với cấu hình Context nào**. Chúng không phải ba lớp ứng dụng độc lập.

Một Host có thể có nhiều Context. Hai Host khác nhau cũng có thể có Context /orders mà không xung đột, vì mỗi Host có không gian tên ứng dụng riêng. Xung đột thường nằm trong một Host và một context path cụ thể.

## 3. Context path được suy ra từ tên tệp

Khi Host tự động triển khai ứng dụng, Tomcat suy ra context name/path từ tên WAR, thư mục hoặc Context descriptor theo quy ước. Ví dụ:

| Tên artifact hoặc descriptor | Context path được phục vụ | Ý nghĩa |
|---|---|---|
| ROOT.war | / | Ứng dụng tại gốc Host, context path nội bộ rỗng |
| orders.war | /orders | Ứng dụng tại /orders |
| orders/ | /orders | Thư mục ứng dụng cùng tên |
| orders.xml | /orders | Context descriptor ứng với /orders |
| admin#reports.war | /admin/reports | Quy ước dấu # biểu thị nhánh context path |
| orders##v2.war | /orders | Phiên bản v2 trong cơ chế parallel deployment |

Ví dụ webapps/order-service.war sẽ thường tạo Context /order-service. Nếu reverse proxy đang chuyển URL /orders đến Tomcat, người dùng có thể gặp 404 dù WAR được deploy thành công.

Đừng giải quyết lỗi tên artifact bằng cách tự thêm thuộc tính path không nhất quán vào Context descriptor. Trong automatic deployment, context path được suy ra từ tên artifact/descriptor; cách bền vững là thống nhất quy ước đặt tên và routing.

Với ROOT, tên đặc biệt ROOT.war hoặc thư mục ROOT/ biểu diễn Context gốc. Nếu có một ứng dụng ROOT khác bên cạnh /orders, chúng là hai Context riêng và có thể cùng tồn tại.

## 4. CATALINA_BASE, appBase, configBase và docBase

Bốn khái niệm quyết định Tomcat tìm ứng dụng ở đâu:

- **CATALINA_HOME**: thư mục cài đặt Tomcat, chứa mã và thư viện chung.
- **CATALINA_BASE**: cấu hình, log, webapps, work và temp của một instance cụ thể.
- **Host appBase**: thư mục Tomcat quét để tìm WAR hoặc thư mục ứng dụng, thường là webapps nằm dưới CATALINA_BASE.
- **Host configBase**: vị trí Context descriptor, thường là conf/<engine-name>/<host-name>, ví dụ conf/Catalina/localhost.
- **Context docBase**: vị trí nội dung ứng dụng thực tế, có thể là WAR hoặc thư mục, trong hoặc ngoài appBase tùy mô hình.

Ví dụ:

~~~text
/opt/tomcat/                              # CATALINA_HOME
/srv/tomcat/instance-a/                  # CATALINA_BASE
├── conf/
│   ├── server.xml
│   └── Catalina/
│       └── shop.example.com/
│           └── orders.xml             # configBase
├── webapps/                             # appBase
│   └── ROOT.war
├── logs/
├── work/
└── temp/
~~~

Cùng một máy có thể chạy nhiều instance dùng chung CATALINA_HOME nhưng CATALINA_BASE khác nhau. Vì vậy, kiểm tra file trong thư mục cài đặt chung chưa đủ để kết luận ứng dụng của instance đang chạy được lấy từ đâu. Hãy kiểm tra cấu hình service và đường dẫn CATALINA_BASE của đúng tiến trình Java.

Khi dùng descriptor ngoài chỉ định docBase, nên đặt artifact bên ngoài appBase để tránh việc Tomcat đồng thời tự phát hiện một WAR hoặc thư mục cùng nội dung theo quy tắc khác.

## 5. WAR và thư mục cùng tên: khi nào hợp lệ?

Giả sử:

~~~text
webapps/
├── orders.war
└── orders/
    ├── WEB-INF/
    └── META-INF/
~~~

Nếu unpackWARs=true, Tomcat có thể tự giải nén orders.war thành orders/. Hai mục này thường là một **cặp được Tomcat quản lý cho cùng Context**. Đây không nhất thiết là dấu hiệu trùng deployment.

Những tình huống nguy hiểm là:

1. Một pipeline phát hành WAR mới, pipeline khác đồng thời sao chép một thư mục orders/ được build từ phiên bản cũ.
2. Người vận hành sửa trực tiếp class, JSP hoặc cấu hình trong thư mục đã bung rồi sau đó Tomcat redeploy từ WAR và ghi đè thay đổi.
3. Công cụ đồng bộ hoặc antivirus thay đổi timestamp, file lock hoặc nội dung ở vị trí đang được HostConfig theo dõi.
4. Một bên xóa WAR còn bên khác kỳ vọng thư mục bung được giữ nguyên sau lần khởi động tiếp theo.
5. Hai nhóm sử dụng cùng context path mà không có quy định ai sở hữu nguồn triển khai.

Quy tắc an toàn: nếu chọn **WAR làm artifact phát hành**, xem thư mục bung là đầu ra do container quản lý. Không chỉnh sửa thủ công thư mục bung trong production. Muốn sửa ứng dụng, sửa source, build lại WAR, triển khai và kiểm tra trạng thái.

Ngược lại, nếu triển khai bằng thư mục ứng dụng độc lập, hãy dùng một thư mục hoàn chỉnh và tránh đặt thêm WAR cùng basename không cần thiết. Cần có cơ chế cập nhật và rollback rõ ràng cho thư mục đó.

## 6. Context descriptor bên ngoài là nguồn cấu hình riêng

Một Context descriptor bên ngoài thường nằm tại:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Ví dụ:

~~~xml
<Context docBase="/srv/releases/orders/orders-20261128.war">
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_SECURE_CONFIGURATION" />
</Context>
~~~

Descriptor có tên orders.xml xác định Context /orders. Thuộc tính docBase trỏ tới WAR **ngoài appBase**. Cấu hình thực tế phải dùng credential từ secret manager hoặc cơ chế property replacement phù hợp; ví dụ không chứa thông tin xác thực thật.

Mô hình này giúp quản lý WAR như artifact bất biến có version, còn descriptor quyết định bản nào đang được dùng. Tuy nhiên, mỗi khi thay docBase, cần bảo đảm tệp đích tồn tại, đúng checksum và account chạy Tomcat có quyền đọc.

**Nguy cơ double deployment:** nếu một descriptor ngoài trỏ đến WAR trong appBase nhưng tên hoặc context path của WAR không tương ứng, Tomcat có thể còn tự phát hiện WAR đó theo tên riêng và tạo một Context khác. Tránh để hai cơ chế triển khai cùng phát hiện một nội dung. Với descriptor ngoài có docBase tường minh, dùng docBase nằm ngoài appBase là mô hình dễ kiểm soát.

Không khai báo thêm các Context trùng đường dẫn trong server.xml và configBase nếu không có cơ chế quản lý chặt chẽ. Cấu hình Context trong server.xml cũng khó cập nhật linh hoạt theo quy trình deploy thông thường.

## 7. META-INF/context.xml, deployXML và copyXML

Một WAR có thể mang Context descriptor bên trong:

~~~text
orders.war
├── META-INF/
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
~~~

Tomcat có cơ chế sử dụng Context descriptor đóng gói, phụ thuộc vào chính sách Host và phiên bản. Hai thuộc tính liên quan là:

| Thuộc tính | Vai trò | Rủi ro nếu hiểu sai |
|---|---|---|
| deployXML | Kiểm soát việc xử lý descriptor do ứng dụng đóng gói | Thư viện hoặc ứng dụng kỳ vọng descriptor có hiệu lực nhưng bị vô hiệu hóa |
| copyXML | Cho phép sao chép descriptor đóng gói sang configBase trong điều kiện phù hợp | Bản descriptor đã được sao chép có thể tiếp tục có hiệu lực sau khi WAR thay đổi |

Ví dụ, bản WAR đầu tiên có META-INF/context.xml trỏ tới datasource A. Nếu Tomcat đã sao chép file này ra conf/Catalina/localhost/orders.xml, sau đó đội phát triển đưa WAR mới chứa datasource B, cấu hình bên ngoài vẫn có thể khiến ứng dụng dùng datasource A. Nhìn vào WAR mới mà bỏ qua descriptor ngoài sẽ dẫn đến chẩn đoán sai.

Khi gặp tình huống này, kiểm tra cả hai nguồn và log triển khai để biết descriptor nào thực sự được sử dụng. Không xóa bản XML bên ngoài mà chưa xác định nó có được quản lý có chủ đích hay không.

Một điều quan trọng khác: deployXML, copyXML và unpackWARs không thay thế cho việc phân quyền filesystem. Chỉ cho người hoặc pipeline được ủy quyền quyền thay đổi descriptor và artifact.

## 8. deployOnStartup, autoDeploy và unpackWARs

Một số thuộc tính Host có tác động trực tiếp đến vòng đời triển khai:

| Thuộc tính | Chức năng | Hậu quả vận hành |
|---|---|---|
| deployOnStartup | Kiểm tra và triển khai ứng dụng khi Host khởi động | Artifact có thể được nạp khi Tomcat restart |
| autoDeploy | Theo dõi thay đổi ứng dụng khi Host đang chạy | Có thể kích hoạt reload/redeploy trong thời gian chạy |
| unpackWARs | Quyết định có bung WAR thành thư mục hay không | Có thể thấy cả WAR lẫn thư mục cùng tên |
| deployXML | Chính sách chấp nhận Context descriptor đóng gói | Ảnh hưởng tới metadata Context trong WAR |
| copyXML | Chính sách sao chép Context descriptor vào configBase | Có thể để lại cấu hình ngoài artifact |

Ví dụ Host triển khai có kiểm soát:

~~~xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host
        name="shop.example.com"
        appBase="webapps"
        unpackWARs="true"
        deployOnStartup="true"
        autoDeploy="false" />
</Engine>
~~~

Với autoDeploy=false, việc sao chép một WAR mới vào appBase **không đủ** để chắc chắn ứng dụng đang chạy đã cập nhật. Cần cơ chế redeploy/restart theo quy trình đang dùng. Với autoDeploy=true, hệ thống có thể phản ứng khi nhận thấy file thay đổi, vì vậy càng cần tránh ghi artifact dở dang trực tiếp vào vị trí được theo dõi.

Không suy ra một thứ tự ưu tiên đơn giản như “WAR luôn thắng directory” cho mọi trường hợp. HostConfig có quy tắc xử lý descriptor, WAR, directory và tài nguyên theo dõi; hành vi cụ thể phụ thuộc phiên bản, tên artifact, đường dẫn docBase và trạng thái trước đó.

## 9. Phân biệt deploy, reload, redeploy và undeploy

| Thao tác | Điều xảy ra | Ảnh hưởng cần đánh giá |
|---|---|---|
| Deploy | Tạo một Context từ artifact/descriptor | Ứng dụng bắt đầu khởi tạo và phục vụ |
| Reload | Nạp lại một phần vòng đời Context và thành phần ứng dụng | Listener, Servlet và classloader có thể được tạo lại |
| Redeploy | Gỡ deployment cũ và triển khai theo nguồn được chọn | Có thể làm gián đoạn request và session |
| Undeploy | Loại Context khỏi Host | URL ứng dụng không còn được phục vụ |

Thay đổi một file trong WEB-INF/classes, đổi WAR hoặc chỉnh descriptor có thể kích hoạt các hành động khác nhau theo quy tắc theo dõi thay đổi. Không mặc định bất kỳ chỉnh sửa nào trong thư mục bung WAR đều tương đương phát hành một version mới.

Nếu ứng dụng quản lý HttpSession trong memory, reload/redeploy có thể ảnh hưởng session. Nếu có session persistence hoặc replication, cần kiểm tra cơ chế và khả năng tương thích giữa bản cũ và mới. Trong production, nên thực hiện readiness/draining trước khi thay đổi node có traffic.

## 10. Tình huống hợp lệ và tình huống có rủi ro

| Tổ hợp artifact | Đánh giá | Hướng xử lý |
|---|---|---|
| orders.war cùng orders/ do Tomcat bung | Thường hợp lệ | Xem WAR là nguồn; không sửa directory trực tiếp |
| Chỉ có orders/ độc lập | Hợp lệ nếu chủ đích | Quản lý directory qua pipeline rõ ràng |
| orders.xml trỏ WAR ngoài appBase | Hợp lệ và dễ kiểm soát | Descriptor làm nguồn quyết định docBase |
| orders.xml trỏ tới WAR khác tên trong appBase | Dễ double deploy | Đưa docBase ra ngoài appBase hoặc hợp nhất nguồn |
| orders.xml ngoài cùng META-INF/context.xml trong WAR | Có thể hợp lệ nhưng dễ lệch cấu hình | Kiểm tra descriptor hiệu lực và copyXML |
| orders.war và orders##v2.war | Có thể là parallel deployment có chủ đích | Kiểm tra version và session behavior |
| ROOT.war và orders.war | Hai Context khác nhau | Kiểm tra routing từng URL |
| Hai pipeline cùng cập nhật orders.war/orders/ | Xung đột ownership | Chỉ định một pipeline sở hữu Context |

Nếu file cùng tên xuất hiện, trước tiên xác minh **quan hệ của chúng với nhau**. Xóa thư mục orders/ khi Tomcat đang chạy có thể gây tác động khác nhau tùy cấu hình deploy; xóa descriptor ngoài cũng có thể làm mất Resource của ứng dụng.

## 11. Parallel deployment với dấu ##

Tomcat hỗ trợ nhiều phiên bản của một ứng dụng cùng context path:

~~~text
webapps/
├── orders##20261101.war
└── orders##20261128.war
~~~

Hai WAR này tương ứng các phiên bản song song của /orders. Tomcat có cơ chế chọn bản phù hợp với request/session theo chức năng parallel deployment. Đây là khả năng chính thức, không đồng nghĩa với lỗi trùng Context.

Tuy nhiên, song song hai phiên bản tạo ra thêm yêu cầu:

- Hai bản phải tương thích với database schema hoặc migration trong thời gian cùng hoạt động.
- Session tồn tại trên bản cũ không tự bảo đảm đọc được trên bản mới.
- Các background job và event consumer cần tránh chạy trùng tác vụ hoặc xử lý dữ liệu không tương thích.
- Có kế hoạch loại bỏ bản cũ sau khi hoàn tất chuyển đổi.

Không dùng tên có ## nếu mục tiêu chỉ là thay một WAR. Nếu áp dụng parallel deployment, phải xem đây là chiến lược phát hành có kiểm thử và chính sách phiên bản rõ ràng.

## 12. Chọn một nguồn triển khai có thẩm quyền

Ba mô hình phổ biến:

### Mô hình A: WAR trong appBase

~~~text
webapps/
└── orders.war
~~~

Để Tomcat quản lý việc bung WAR nếu unpackWARs=true. Pipeline phát hành chỉ quản lý WAR; directory bung không phải nơi sửa trực tiếp. Đây là cách đơn giản cho ứng dụng không cần Context descriptor bên ngoài.

### Mô hình B: Thư mục triển khai trực tiếp

~~~text
webapps/
└── orders/
    └── WEB-INF/
~~~

Pipeline quản lý nguyên cây thư mục ứng dụng. Tránh đặt thêm orders.war song song nếu không có nhu cầu rõ ràng. Các lần phát hành nên tạo cây thư mục hoàn chỉnh, không copy dở dang khi autoDeploy đang quan sát thay đổi.

### Mô hình C: Descriptor ngoài + docBase ngoài

~~~text
conf/Catalina/localhost/orders.xml
/srv/releases/orders/orders-20261128.war
~~~

Descriptor quyết định version WAR được nạp; artifact đặt ngoài appBase để tránh cơ chế tự phát hiện tạo thêm Context ngoài dự kiến. Mô hình phù hợp khi cần tách cấu hình môi trường hoặc quản lý nhiều phiên bản artifact theo release directory.

Điểm chung của cả ba mô hình: **một Context nên có một nguồn deploy được quản lý rõ ràng**. Không để cả pipeline WAR, script copy directory và thao tác chỉnh XML thủ công cùng quyết định nội dung production.

## 13. Quy trình phát hành an toàn

Một quy trình triển khai thường gồm:

1. **Build WAR bất biến:** version cố định, lưu checksum SHA-256, kết quả test và thông tin dependency.
2. **Đọc cấu hình hiện hành:** xác nhận đúng CATALINA_BASE, Host, appBase, configBase, docBase và trạng thái autoDeploy.
3. **Kiểm kê artifact cũ:** WAR, directory bung, descriptor ngoài, file META-INF/context.xml trong WAR nếu có.
4. **Backup theo mục tiêu rollback:** lưu artifact và descriptor của bản trước; dữ liệu nghiệp vụ cần backup riêng.
5. **Đưa WAR đầy đủ đến vị trí triển khai:** staging ngoài vị trí được theo dõi rồi chuyển có kiểm soát, tránh copy trực tiếp file chưa hoàn chỉnh.
6. **Kích hoạt deploy/redeploy/restart:** tùy chính sách Tomcat, không phụ thuộc vào giả định file đã thay đổi sẽ tự có hiệu lực.
7. **Xác minh:** log HostConfig, health/readiness, build identifier, HTTP status và các dependency chính.
8. **Theo dõi và rollback:** lỗi 404/500/503, latency, session, heap và tài nguyên cho đến khi bản mới ổn định.

Với hệ thống nhiều node, nên drain traffic và cập nhật từng node. Nếu để tất cả node redeploy đồng thời, session memory hoặc request đang chạy có thể bị ảnh hưởng. Khi dùng reverse proxy, hãy xác nhận proxy trỏ đúng Host/port/backend trước khi kết luận Tomcat không nạp đúng WAR.

Chuyển file nguyên tử chỉ được đảm bảo theo điều kiện filesystem và cách thay file cụ thể; không nên mặc định mọi thao tác copy/rename đều an toàn trên mọi hệ điều hành.

## 14. Kiểm tra filesystem đúng instance

Ví dụ CATALINA_BASE là /srv/tomcat/instance-a. Để kiểm tra các nguồn của Context /orders:

~~~bash
ls -lah /srv/tomcat/instance-a/webapps/
ls -lah /srv/tomcat/instance-a/conf/Catalina/localhost/

find /srv/tomcat/instance-a/webapps -maxdepth 1 \
  -name 'orders*' -print

find /srv/tomcat/instance-a/conf/Catalina/localhost \
  -maxdepth 1 -name 'orders*.xml' -print
~~~

Nếu có WAR, xem cấu trúc và metadata bên trong:

~~~bash
jar tf /srv/tomcat/instance-a/webapps/orders.war \
  | grep -E '^(META-INF/context.xml|WEB-INF/web.xml|WEB-INF/lib/)'
sha256sum /srv/tomcat/instance-a/webapps/orders.war
~~~

Nếu có orders.xml bên ngoài, đọc docBase và kiểm tra WAR/thư mục đích thực sự tồn tại. Đừng chỉ đối chiếu filename; cần so sánh checksum và build identifier để biết đúng phiên bản. Không xóa directory, WAR hoặc descriptor khi chưa xác định nguồn nào có thẩm quyền.

Các đường dẫn là ví dụ, hãy thay bằng đường dẫn thật của service đang chạy.

## 15. Dùng log HostConfig để truy nguồn deploy

Tomcat thường ghi sự kiện triển khai trong log Catalina, có thể bao gồm các thao tác như deployWAR, deployDirectory, deployDescriptor, reload hoặc undeploy. Tên logger và nội dung chi tiết phụ thuộc phiên bản và cấu hình log.

Ví dụ:

~~~bash
grep -Ei 'HostConfig|orders|deploy|reload|undeploy' \
  /srv/tomcat/instance-a/logs/catalina*.log
~~~

Các câu hỏi cần trả lời từ log:

- Artifact hoặc descriptor nào được phát hiện đầu tiên?
- Context nào được tạo, tại host/path nào?
- Có một hay nhiều lần reload/redeploy sau khi file thay đổi?
- Có lỗi khi nạp WAR, listener, JNDI Resource hoặc Servlet không?
- Timestamp của sự kiện có khớp với pipeline phát hành không?

Nếu thấy cả deployWAR và deployDirectory trong log, chưa thể khẳng định là lỗi. Cần đọc toàn bộ chuỗi sự kiện cùng thời điểm và đối chiếu với cấu hình unpackWARs.

Kiểm tra endpoint backend để tránh tác động từ DNS/proxy:

~~~bash
curl -i -H "Host: shop.example.com" \
  http://127.0.0.1:8080/orders/health
~~~

Status 200 cho biết endpoint phản hồi, nhưng chưa chắc là đúng build. Với production, nên có một build identifier nội bộ hoặc metric deployment để xác minh phiên bản đang chạy.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Khả năng gây lỗi | Hướng điều tra |
|---|---|---|
| Sau deploy vẫn chạy version cũ | Chưa redeploy, descriptor vẫn trỏ WAR cũ, proxy trỏ nhầm node | Kiểm tra autoDeploy, docBase, checksum và backend thực tế |
| Báo trùng Context hoặc ứng dụng xuất hiện dưới hai path | Descriptor và artifact trong appBase tạo hai nguồn deploy | Kiểm kê tên Context, docBase và configBase |
| Thư mục bung bị thay đổi sau restart | Tomcat giải nén lại từ WAR | Đừng sửa directory bung; sửa source và build WAR |
| Descriptor trong WAR đổi nhưng cấu hình không đổi | Có descriptor ngoài từ trước hoặc copyXML | Đối chiếu configBase và META-INF/context.xml |
| URL /orders trả 404 dù deploy thành công | WAR có tên khác, Context chưa được nạp hoặc mapping không đúng | Xem tên artifact, log deploy và Context path |
| Redeploy lặp lại không rõ lý do | File bị đồng bộ/ghi liên tục khi autoDeploy=true | Kiểm tra timestamp, pipeline và log HostConfig |
| Một nhóm người dùng còn ở bản cũ | Parallel deployment giữ version cũ theo session | Kiểm tra các WAR có ## và chính sách session |
| Ứng dụng lỗi datasource sau restart | Descriptor hoặc docBase được lấy từ môi trường không đúng | Kiểm tra CATALINA_BASE, Resource và log khởi tạo |
| Chỉ một node phục vụ bản cũ | Rollout chưa đồng bộ giữa các instance | Kiểm tra manifest phiên bản và từng backend riêng |

Để tìm nhanh điểm sai, đi theo thứ tự: **instance → Host → context path → configBase → docBase → WAR/thư mục → log HostConfig → endpoint thực tế**. Trình tự này giúp phân biệt lỗi triển khai với lỗi Servlet hoặc reverse proxy.

## 17. Session, readiness và tác động của redeploy

Reload hoặc redeploy có thể thay classloader và vòng đời ứng dụng; trạng thái HttpSession trong bộ nhớ có thể bị ảnh hưởng theo Session Manager. Không giả định mọi phiên đăng nhập, giỏ hàng hoặc tác vụ nền luôn sống qua một lần thay WAR.

Quy trình an toàn khi có traffic:

1. Đánh dấu instance không sẵn sàng nhận request mới.
2. Chờ load balancer loại instance khỏi pool và drain request đang chạy.
3. Deploy/redeploy đúng Context theo quy trình.
4. Chờ bootstrap, datasource, cache và health/readiness hoàn tất.
5. Xác nhận build identifier rồi mới đưa instance vào pool.

Nếu dùng parallel deployment, phải kiểm thử session và tương thích dữ liệu qua hai phiên bản. Không xem dấu hiệu WAR đã xuất hiện trên đĩa là điều kiện hoàn tất release.

## 18. Quyền ghi và kiểm soát an toàn

WAR, thư mục đã bung và Context descriptor đều có thể tác động đến mã hoặc tài nguyên mà Tomcat thực thi. Vì vậy:

- Giới hạn quyền ghi vào appBase, configBase và thư mục release cho pipeline/operator được ủy quyền.
- Tránh cho phép người dùng tải file vào thư mục được Tomcat tự động triển khai.
- Không lưu secret rõ trong XML, WAR hoặc repository; dùng kho bí mật hoặc cấu hình bảo vệ phù hợp.
- Giới hạn quyền sử dụng Tomcat Manager và thao tác deploy/undeploy.
- Theo dõi ai phát hành, lúc nào, checksum artifact nào và cấu hình descriptor nào.
- Không sử dụng chmod 777 để chữa lỗi quyền; cấp đúng quyền tối thiểu cho user chạy Tomcat.

Nếu một thư mục có thể ghi bởi tài khoản không đáng tin cậy, attacker có khả năng thay đổi JSP/class hoặc descriptor và ảnh hưởng việc thực thi ứng dụng. Kiểm soát pipeline và permission quan trọng không kém quy tắc tên Context.

## 19. Checklist triển khai production

**Trước khi triển khai**

- Xác nhận đúng CATALINA_BASE, Engine, Host, appBase và configBase.
- Xác định context path theo tên WAR/directory/descriptor.
- Chỉ định một nguồn artifact và cấu hình có thẩm quyền.
- Kiểm tra deployOnStartup, autoDeploy, unpackWARs, deployXML và copyXML.
- Kiểm tra WAR, directory hoặc descriptor cũ cùng tên.
- Lưu checksum, bản phát hành và phương án rollback.

**Trong khi triển khai**

- Đảm bảo artifact được copy đầy đủ trước khi Tomcat nạp.
- Không chỉnh thủ công nội dung directory bung từ WAR.
- Thay đổi descriptor hoặc docBase có kiểm soát, không trộn nhiều nguồn deploy.
- Dùng cơ chế restart/redeploy phù hợp với chính sách Host.
- Quan sát log để phát hiện Context được tạo từ nguồn ngoài ý muốn.

**Sau khi triển khai**

- Xác minh đúng Context path, Host và build identifier.
- Kiểm tra health/readiness, request thực tế, status code và error log.
- Kiểm tra không có reload/redeploy lặp lại.
- Theo dõi session, throughput, latency và tài nguyên.
- Ghi lại artifact, checksum, descriptor và thời điểm release.

## 20. Kết luận

WAR và thư mục cùng tên thường là một cặp hợp lệ khi Tomcat tự giải nén WAR. Context descriptor cùng tên cũng có thể là cấu hình hợp lệ cho chính ứng dụng đó. Xung đột xảy ra khi nhiều nguồn nội dung hoặc quy trình triển khai cùng cố điều khiển một Context mà không có chủ sở hữu rõ ràng.

Cách phòng tránh là thống nhất context name, biết chính xác appBase và docBase, quản lý descriptor đúng vị trí, hiểu autoDeploy/unpackWARs, không sửa trực tiếp thư mục bung và xác minh nguồn triển khai bằng log, checksum và endpoint. Một bản phát hành chỉ hoàn tất khi đúng Context, đúng artifact và đúng cấu hình đã thực sự sẵn sàng phục vụ.
