# appBase, docBase và vị trí ứng dụng

Trong Apache Tomcat, appBase và docBase là hai khái niệm liên quan nhưng có phạm vi khác nhau. appBase là thư mục gốc mà một Host dùng để tìm các web application được triển khai tự động. docBase là vị trí nội dung của một web application cụ thể: một thư mục đã giải nén (exploded application) hoặc một file WAR. Khi hiểu đúng hai đường dẫn này, người vận hành có thể đặt ứng dụng đúng virtual host, xác định context path, triển khai WAR, tách artifact khỏi cấu hình và tránh deploy trùng.

Vị trí triển khai còn phụ thuộc CATALINA_BASE, cấu hình Host, cơ chế deployOnStartup và autoDeploy, cùng cách Tomcat xử lý WAR qua unpackWARs. Vì vậy, không thể nhìn thấy một file WAR trên máy rồi mặc định Tomcat đang phục vụ file đó. Tomcat chỉ deploy ứng dụng khi Host và các cơ chế triển khai được cấu hình phù hợp.

Bài học thuộc chương Triển khai ứng dụng của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Module này học kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng Java, từ connector, vòng đời servlet, classloader, WAR, session và JNDI đến TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài này tập trung vào cấu trúc thư mục và cách Tomcat ánh xạ vị trí ứng dụng thành một Context có thể truy cập qua HTTP.

## 1. Phân biệt appBase và docBase

### 1.1. appBase: thư mục chứa các ứng dụng của một Host

appBase là thuộc tính của phần tử Host trong server.xml. Nó chỉ định thư mục mà Host sử dụng để tìm web application khi triển khai từ WAR hoặc thư mục đã giải nén.

Ví dụ cấu hình:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host
        name="localhost"
        appBase="webapps"
        unpackWARs="true"
        deployOnStartup="true"
        autoDeploy="true">
    </Host>
</Engine>
~~~

Trong ví dụ này, appBase="webapps" là đường dẫn tương đối theo CATALINA_BASE. Với cấu trúc mặc định, Tomcat tìm ứng dụng trong:

~~~text
$CATALINA_BASE/webapps/
~~~

appBase có thể là đường dẫn tuyệt đối hoặc tương đối. Khi dùng đường dẫn tương đối, nó được giải quyết từ CATALINA_BASE, không phải từ thư mục làm việc hiện tại của terminal. Nếu vận hành nhiều Tomcat instance với CATALINA_BASE riêng, cùng giá trị appBase="webapps" sẽ trỏ đến thư mục webapps riêng của từng instance.

Một Host đại diện cho một virtual host trong Tomcat. Mỗi Host có thể có appBase riêng để tách ứng dụng theo hostname. Ví dụ:

~~~xml
<Engine name="Catalina" defaultHost="www.example.test">
    <Host
        name="www.example.test"
        appBase="webapps/public">
    </Host>

    <Host
        name="admin.example.test"
        appBase="webapps/admin">
    </Host>
</Engine>
~~~

Khi request được định tuyến đến Host tương ứng, Tomcat tìm Context trong phạm vi Host đó. appBase không phải URL path và cũng không phải thư mục gốc của toàn bộ Tomcat; nó là thư mục triển khai ứng dụng của một Host cụ thể.

### 1.2. docBase: vị trí nội dung của một Context

docBase (Document Base) là đường dẫn đến nội dung của một web application. Nó có thể trỏ đến:

- Một thư mục web application đã giải nén, có cấu trúc như WEB-INF, tài nguyên tĩnh và các file ứng dụng.
- Một file .war mà Tomcat có thể triển khai trực tiếp hoặc giải nén tùy unpackWARs.

Ví dụ, một web application đã giải nén:

~~~text
/srv/tomcat-apps/inventory/
├── index.html
├── assets/
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
~~~

Hoặc một WAR:

~~~text
/srv/tomcat-apps/inventory.war
~~~

Trong Context descriptor, docBase xác định vị trí cụ thể:

~~~xml
<Context docBase="/srv/tomcat-apps/inventory.war">
</Context>
~~~

docBase có thể là đường dẫn tuyệt đối hoặc đường dẫn tương đối so với appBase của Host sở hữu Context. Tuy nhiên, khi sử dụng automatic deployment với Context descriptor bên ngoài, tài liệu Tomcat khuyến nghị đặt WAR/thư mục được docBase tham chiếu ở ngoài appBase để tránh Tomcat phát hiện và deploy cùng một ứng dụng hai lần.

### 1.3. Bảng so sánh

| Tiêu chí | appBase | docBase |
|---|---|---|
| Thuộc về | Host | Một Context |
| Mục đích | Thư mục để Host phát hiện ứng dụng | Vị trí nội dung của ứng dụng cụ thể |
| Có thể trỏ đến | Thư mục chứa nhiều WAR/thư mục ứng dụng | Một WAR hoặc một thư mục ứng dụng |
| Phạm vi | Một virtual host | Một web application |
| Vị trí cấu hình | server.xml, phần tử Host | Context descriptor hoặc Context cấu hình tĩnh |
| Ví dụ | $CATALINA_BASE/webapps | /srv/tomcat-apps/inventory.war |

Hãy nhớ: appBase trả lời câu hỏi “Host tìm ứng dụng ở đâu?”, còn docBase trả lời “Context này lấy nội dung ứng dụng từ đâu?”.

## 2. Cấu trúc thư mục triển khai mặc định

Một Tomcat instance thường có cấu trúc:

~~~text
$CATALINA_BASE/
├── conf/
│   ├── server.xml
│   ├── web.xml
│   └── Catalina/
│       └── localhost/
├── logs/
├── temp/
├── webapps/
│   ├── ROOT/
│   ├── docs/
│   ├── examples/
│   └── manager/
├── work/
└── ...
~~~

Với Host mặc định localhost và appBase="webapps", Tomcat có thể triển khai các WAR hoặc thư mục ứng dụng nằm trong $CATALINA_BASE/webapps, tùy chính sách deploy của Host. Khi giải nén bản phân phối Tomcat tiêu chuẩn, CATALINA_BASE thường trùng với CATALINA_HOME; trong triển khai nhiều instance, hai thư mục này có thể tách riêng.

Phân biệt:

- CATALINA_HOME: nơi chứa bộ binary và thư viện phân phối Tomcat.
- CATALINA_BASE: nơi chứa cấu hình, log, ứng dụng và dữ liệu runtime của một instance.
- appBase: thư mục triển khai của một Host, thường nằm dưới CATALINA_BASE.
- docBase: nguồn nội dung của một Context cụ thể.

Không nên giả định ứng dụng luôn nằm trong $CATALINA_HOME/webapps. Nếu CATALINA_BASE được đặt riêng hoặc Host có appBase tùy chỉnh, vị trí thực tế có thể khác.

## 3. Các hình thức nội dung ứng dụng

Tomcat có thể triển khai web application từ WAR hoặc thư mục đã giải nén.

### 3.1. WAR archive

WAR là file ZIP theo cấu trúc web application. Một ví dụ:

~~~text
inventory.war
├── index.html
├── assets/
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
        ├── application.jar
        └── dependency.jar
~~~

WAR là artifact thuận tiện cho CI/CD vì có thể version hóa, checksum, lưu trong artifact repository và triển khai nhất quán giữa các môi trường. Khi đặt inventory.war trong appBase, Tomcat có thể suy ra context path /inventory từ tên file nếu không có Context descriptor riêng ánh xạ khác.

### 3.2. Exploded application

Exploded application là WAR đã được giải nén thành thư mục:

~~~text
webapps/
└── inventory/
    ├── index.html
    ├── assets/
    └── WEB-INF/
        ├── web.xml
        ├── classes/
        └── lib/
~~~

Tomcat có thể deploy trực tiếp thư mục này. Cách triển khai này tiện khi phát triển hoặc cần kiểm tra nội dung đã giải nén, nhưng production nên quản lý artifact và thay đổi thư mục theo một quy trình có kiểm soát. Sửa trực tiếp class hoặc file trong thư mục đang chạy có thể tạo trạng thái không nhất quán và làm khó việc rollback.

### 3.3. unpackWARs điều khiển việc giải nén

Thuộc tính unpackWARs của Host điều khiển Tomcat có giải nén WAR trong appBase thành thư mục hay không.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    unpackWARs="true">
</Host>
~~~

- unpackWARs="true": Tomcat giải nén WAR vào thư mục tương ứng; đây là mặc định thường gặp.
- unpackWARs="false": Tomcat có thể chạy ứng dụng trực tiếp từ WAR mà không tạo thư mục exploded.

Khi bật unpackWARs, nếu WAR được triển khai lại, Tomcat có thể xóa và tạo lại thư mục giải nén từ WAR theo quy tắc automatic deployment. Vì vậy, không coi thư mục exploded được sinh ra là nguồn artifact độc lập nếu WAR vẫn là nguồn triển khai.

Việc chạy trực tiếp từ WAR có thể giảm số lượng file được bung ra, nhưng không phải lúc nào cũng phù hợp với mọi ứng dụng hoặc quy trình vận hành. Hãy kiểm thử truy cập tài nguyên, thư viện, JSP và hành vi cập nhật trên đúng phiên bản Tomcat.

## 4. Context path được suy ra từ tên WAR hoặc thư mục

Khi Host triển khai tự động từ appBase, tên WAR hoặc tên thư mục thường xác định context path. Quy tắc cơ bản:

| Tên file/thư mục | Context path |
|---|---|
| ROOT.war hoặc ROOT/ | / (context path rỗng) |
| inventory.war hoặc inventory/ | /inventory |
| admin.war hoặc admin/ | /admin |
| admin#api.war hoặc admin#api/ | /admin/api |

Ứng dụng root dùng tên ROOT viết hoa. Không dùng root.war nếu mục tiêu là root context theo quy tắc tên mặc định.

Ví dụ:

~~~text
$CATALINA_BASE/webapps/
├── ROOT.war
├── inventory.war
└── admin#api.war
~~~

Các context path tương ứng là /, /inventory và /admin/api.

### 4.1. Parallel deployment và version suffix

Tomcat hỗ trợ triển khai nhiều phiên bản của cùng một context bằng hậu tố ##version:

~~~text
inventory##001.war
inventory##002.war
~~~

Cả hai artifact có context path /inventory, nhưng có version identifier khác nhau. Cơ chế parallel deployment cho phép session mới được phục vụ bởi phiên bản mới trong khi session gắn với phiên bản cũ có thể tiếp tục được xử lý theo quy tắc của Tomcat. Cơ chế này hữu ích cho một số chiến lược nâng cấp, nhưng cần kiểm thử session, cookie, dữ liệu dùng chung và việc gỡ phiên bản cũ.

Version identifier được so sánh theo chuỗi, không phải số nguyên. Ví dụ ##11 được xếp trước ##2 theo thứ tự chuỗi; nếu dùng số, nên zero-pad như ##002 và ##011.

### 4.2. Tên file descriptor bên ngoài

Nếu dùng Context descriptor bên ngoài trong XML base của Host, tên file cũng xác định context path:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/
├── ROOT.xml
├── inventory.xml
└── admin#api.xml
~~~

Với descriptor được Tomcat tự động phát hiện trong XML base, không thêm thuộc tính path vào phần tử Context. Context path được suy ra từ tên file XML. Điều này giúp tên ứng dụng nhất quán giữa WAR, thư mục và descriptor.

## 5. Cơ chế deployOnStartup và autoDeploy

Hai thuộc tính này quyết định thời điểm Tomcat phát hiện và triển khai ứng dụng.

### 5.1. deployOnStartup

deployOnStartup thuộc Host và quyết định Tomcat có deploy các ứng dụng được tìm thấy khi Host khởi động hay không. Giá trị mặc định thường là true.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true">
</Host>
~~~

Khi bật, Tomcat quét các Context descriptor trong XML base, WAR và thư mục ứng dụng theo quy tắc deploy. Nếu đặt false, việc khởi động Host không tự triển khai các ứng dụng theo cơ chế startup scan đó.

### 5.2. autoDeploy

autoDeploy cũng thuộc Host. Khi true, Tomcat theo dõi appBase và XML base trong lúc đang chạy để phát hiện ứng dụng mới hoặc thay đổi cần reload/redeploy. Giá trị mặc định thường là true.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    autoDeploy="true">
</Host>
~~~

Automatic deployment cần background processing của Host; cấu hình mặc định thường đã bật cơ chế này. Khi WAR mới được đặt vào appBase, Tomcat có thể deploy nó mà không cần restart toàn instance. Khi file đã triển khai thay đổi, Tomcat quyết định reload hoặc redeploy tùy loại tài nguyên thay đổi.

### 5.3. Phân biệt deploy, reload và redeploy

| Hành động | Ý nghĩa |
|---|---|
| Deploy | Tạo Context mới và khởi tạo web application |
| Reload | Dừng rồi khởi động lại Context hiện tại, nạp lại class và cấu hình ứng dụng theo cơ chế reload |
| Redeploy | Hủy Context cũ rồi tạo Context mới từ tài nguyên triển khai |

Với Standard Manager mặc định, reload có thể giữ session theo cơ chế persistence; redeploy thông thường không giữ các session trong bộ nhớ. Hành vi còn phụ thuộc Session Manager và cấu hình lưu trữ/replication. Không giả định mọi cách deploy lại đều giữ phiên đăng nhập.

### 5.4. Khi nào nên tắt automatic deployment?

Trong production, có thể chọn tắt autoDeploy nếu muốn mọi thay đổi được triển khai qua một quy trình phát hành rõ ràng. Tuy nhiên, phải có cơ chế khác để deploy ứng dụng khi khởi động hoặc triển khai từ hệ thống quản trị.

Một cấu hình tham khảo:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="false"
    unpackWARs="true">
</Host>
~~~

Ở cấu hình này, ứng dụng trong appBase vẫn được deploy lúc Host khởi động, nhưng Tomcat không tự theo dõi thay đổi khi đang chạy. Việc cập nhật WAR cần đi theo quy trình triển khai đã chọn, ví dụ Manager hoặc orchestration.

Không tắt cả deployOnStartup lẫn autoDeploy rồi kỳ vọng Tomcat tự tìm ứng dụng trong appBase. Hãy hiểu rõ cơ chế triển khai đang dùng trước khi thay đổi.

## 6. Triển khai đơn giản từ appBase

Đây là cách phù hợp cho ứng dụng có context path tương ứng với tên WAR.

Giả sử:

- CATALINA_BASE=/opt/tomcat/instance-a
- Host dùng appBase="webapps"
- WAR có tên inventory.war
- deployOnStartup="true"

Đặt artifact:

~~~text
/opt/tomcat/instance-a/webapps/inventory.war
~~~

Khi Host deploy, context path được suy ra là /inventory. Nếu unpackWARs="true", Tomcat thường tạo thư mục:

~~~text
/opt/tomcat/instance-a/webapps/inventory/
~~~

Ứng dụng được truy cập theo URL tương ứng với Host và Connector, ví dụ:

~~~text
http://localhost:8080/inventory/
~~~

Nếu muốn ứng dụng phục vụ tại /, dùng ROOT.war hoặc thư mục ROOT. Nếu đổi tên WAR, context path mặc định cũng thay đổi theo.

### 6.1. Ví dụ kiểm tra trên Linux

~~~bash
export CATALINA_BASE=/opt/tomcat/instance-a

# Kiểm tra artifact đã được đặt vào appBase.
ls -l "$CATALINA_BASE/webapps/inventory.war"

# Theo dõi log deploy/start của instance.
tail -f "$CATALINA_BASE/logs/catalina.out"
~~~

Tên và nội dung log phụ thuộc cấu hình logging và cách khởi chạy. Với Tomcat chạy foreground, cần theo dõi console; không giả định mọi hệ thống đều có catalina.out.

### 6.2. Ví dụ kiểm tra trên Windows PowerShell

~~~powershell
$env:CATALINA_BASE = 'C:\tomcat\instance-a'

Get-Item "$env:CATALINA_BASE\webapps\inventory.war"
Get-ChildItem "$env:CATALINA_BASE\logs"
~~~

Sau khi deploy, kiểm tra log của đúng instance và gọi endpoint ứng dụng. Không dùng sự tồn tại của file exploded làm bằng chứng duy nhất rằng Context đã start thành công.

## 7. Dùng docBase bên ngoài appBase

Có trường hợp artifact được lưu ở thư mục release riêng, ngoài thư mục appBase. Khi đó, có thể tạo Context descriptor bên ngoài WAR trong XML base của Host.

Ví dụ cấu trúc:

~~~text
/opt/tomcat/instance-a/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── inventory.xml
└── webapps/
    └── ROOT.war

/srv/releases/inventory/
└── inventory-2.4.0.war
~~~

Nội dung inventory.xml:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context docBase="/srv/releases/inventory/inventory-2.4.0.war">
    <!-- Context-specific configuration -->
</Context>
~~~

Tên inventory.xml xác định context path /inventory; docBase trỏ đến WAR bên ngoài appBase. Với cấu hình automatic deployment, đây là cách rõ ràng để giữ artifact trong thư mục release riêng mà vẫn cho Tomcat quản lý Context.

### 7.1. Vì sao docBase ngoài appBase?

Khi autoDeploy đang hoạt động, Host quét appBase để tìm WAR và thư mục ứng dụng. Nếu cùng một ứng dụng vừa được khai báo bởi descriptor bên ngoài vừa xuất hiện trong appBase, Tomcat có thể phát hiện hai nguồn và gây lỗi deploy trùng hoặc hành vi không mong muốn.

Tài liệu Tomcat khuyến nghị rằng khi dùng automatic deployment, docBase trong Context XML nên nằm ngoài thư mục appBase. Nếu cần dùng một tên file WAR khác với context path hoặc đặt artifact ở vị trí riêng, hãy dùng descriptor bên ngoài và đường dẫn docBase bên ngoài appBase.

### 7.2. docBase tương đối

docBase có thể là đường dẫn tương đối với appBase của Host:

~~~xml
<Context docBase="../releases/inventory/inventory.war">
</Context>
~~~

Trong ví dụ, Tomcat giải quyết đường dẫn tương đối theo appBase. Tuy nhiên, đường dẫn tương đối dễ gây nhầm lẫn khi chuyển môi trường hoặc tách CATALINA_BASE. Với cấu hình production, đường dẫn tuyệt đối thường dễ kiểm tra hơn.

### 7.3. docBase trỏ đến thư mục exploded bên ngoài

Không nhất thiết phải dùng WAR. Context descriptor có thể trỏ đến thư mục đã giải nén:

~~~xml
<Context docBase="/srv/releases/inventory/current">
</Context>
~~~

Thư mục current cần có cấu trúc web application hợp lệ, ví dụ WEB-INF/classes, WEB-INF/lib, tài nguyên tĩnh và WEB-INF/web.xml nếu ứng dụng sử dụng file này. Đảm bảo user chạy Tomcat có quyền đọc toàn bộ nội dung cần thiết.

Nếu dùng symbolic link cho docBase, thay đổi đích symlink có thể không được áp dụng chỉ bằng reload Context; cần undeploy/redeploy hoặc restart theo hướng dẫn Tomcat. Hãy kiểm thử chiến lược symlink trước khi dùng cho rollout production.

## 8. Context descriptor và vị trí cấu hình

Mỗi Host có XML base (configBase) để chứa Context descriptor bên ngoài. Với cấu hình mặc định, đường dẫn thường là:

~~~text
$CATALINA_BASE/conf/[engine_name]/[host_name]/
~~~

Ví dụ Engine Catalina, Host localhost:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
~~~

File XML này chứa một phần tử gốc Context. Tên file xác định context path, còn docBase xác định nội dung ứng dụng nếu cần trỏ đến vị trí khác.

Ví dụ:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context docBase="/srv/releases/inventory/inventory.war">
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/inventory"
        username="INJECT_USERNAME"
        password="INJECT_SECRET" />
</Context>
~~~

Đây là ví dụ cấu trúc cho Tomcat 9 dùng namespace javax.sql.DataSource; với Tomcat 10/11, phần DataSource vẫn là API Java SE javax.sql, không phải Servlet namespace. Driver và pool factory phải có trong classloader phù hợp. Không ghi mật khẩu thật trong file được commit vào repository; hãy dùng cơ chế quản lý secret của môi trường.

Không đặt thuộc tính path trong Context descriptor được tự động deploy từ XML base hoặc trong META-INF/context.xml của ứng dụng. Tomcat suy ra path từ tên file. Khai báo Context trực tiếp trong server.xml có quy tắc khác và không được khuyến nghị cho triển khai thông thường.

## 9. Các quy tắc quan trọng để tránh deploy trùng

Automatic deployment kết hợp nhiều loại tài nguyên: Context XML, WAR và thư mục exploded. Các tài nguyên cùng một ứng dụng phải dùng base name tương ứng. Tomcat tìm Context descriptor trong XML base trước, sau đó tìm WAR trong appBase, rồi tìm thư mục trong appBase chưa được nhận diện ở các bước trước.

Một số tình huống dễ gây lỗi:

**Tình huống A: WAR trong appBase và Context XML bên ngoài trỏ vào chính WAR đó.**

Nếu inventory.war nằm trong appBase và inventory.xml cũng khai báo docBase trỏ tới inventory.war, Tomcat có thể phát hiện cùng ứng dụng qua nhiều nguồn. Khi automatic deployment đang bật, hãy chọn một cách triển khai rõ ràng.

**Tình huống B: Context path khác tên WAR nhưng WAR vẫn nằm trong appBase.**

Nếu WAR tên inventory.war nhưng muốn deploy tại /stock, không nên đặt WAR ở appBase rồi tạo stock.xml trỏ vào WAR đó trong cùng appBase. Hãy đặt WAR ngoài appBase và tạo descriptor stock.xml với docBase trỏ đến artifact bên ngoài.

**Tình huống C: Khai báo Context trong server.xml và vẫn bật automatic deployment.**

Nếu Context đã được khai báo tĩnh trong server.xml nhưng WAR/thư mục tương ứng vẫn được Host quét từ appBase, ứng dụng có thể được deploy hai lần. Nếu chọn khai báo tĩnh, cần quản lý autoDeploy và deployOnStartup có chủ đích, đồng thời kiểm tra tài liệu đúng phiên bản.

**Tình huống D: WAR và thư mục exploded cùng tồn tại.**

Tomcat có quy tắc xử lý cụ thể theo unpackWARs, thời điểm thay đổi và thứ tự automatic deployment. Khi unpackWARs=true, thư mục exploded có thể được tạo lại từ WAR khi WAR thay đổi. Không chỉnh sửa thư mục exploded như nguồn phát hành độc lập nếu WAR vẫn là artifact chuẩn.

## 10. Chọn mô hình triển khai theo nhu cầu

| Nhu cầu | Mô hình gợi ý | Lý do |
|---|---|---|
| Ứng dụng đơn giản, context path theo tên artifact | WAR đặt trong appBase | Ít cấu hình, dễ hiểu |
| Muốn chạy thư mục exploded trong môi trường phát triển | Thư mục ứng dụng trong appBase | Dễ quan sát nội dung và debug |
| Artifact nằm trong thư mục release riêng | Context XML bên ngoài appBase + docBase ngoài appBase | Tách artifact khỏi thư mục auto-scan |
| Context path không trùng tên WAR | Descriptor bên ngoài appBase, WAR ngoài appBase | Tránh deploy trùng và ánh xạ rõ ràng |
| Cần triển khai song song hai phiên bản | Tên artifact có ##version | Hỗ trợ parallel deployment |
| Nhiều virtual host | Mỗi Host có appBase phù hợp | Tách tập ứng dụng theo hostname |
| Muốn phát hành có kiểm soát, không tự deploy khi file thay đổi | deployOnStartup theo kế hoạch và autoDeploy=false | Tránh scanner tự phản ứng ngoài cửa sổ release |

Không có một mô hình phù hợp cho mọi hệ thống. Hãy bắt đầu từ context path, vị trí artifact, cơ chế release, số lượng Host và cách Tomcat được quản lý.

## 11. Bảo mật và quyền truy cập thư mục

appBase là thư mục có ý nghĩa đặc biệt: khi automatic deployment bật, việc thêm WAR hoặc thư mục ứng dụng có thể làm Tomcat triển khai mã mới. Vì vậy, quyền ghi vào appBase tương đương một quyền triển khai ứng dụng.

Các nguyên tắc cần áp dụng:

- Chỉ tài khoản triển khai hoặc pipeline được kiểm soát mới có quyền ghi vào appBase.
- Tài khoản Tomcat chỉ có quyền đọc artifact và ghi các thư mục runtime cần thiết theo thiết kế.
- Không cho người dùng không tin cậy upload file trực tiếp vào appBase.
- Không lưu file upload, backup, secret hoặc file tạm của ứng dụng trong appBase nếu chúng có thể bị nhận diện nhầm là ứng dụng.
- Giữ WAR và Context descriptor trong hệ thống quản lý artifact/configuration có version và audit.
- Không dùng quyền ghi rộng cho toàn bộ CATALINA_BASE.
- Tách appBase và CATALINA_BASE giữa các instance nếu cần cô lập vòng đời và quyền triển khai.
- Không để nhiều Tomcat instance cùng quản lý một thư mục appBase dùng chung nếu chưa thiết kế rõ việc deploy, unpack, lock và cleanup.

Nếu WAR đến từ nguồn bên ngoài, kiểm tra checksum, chữ ký/artifact provenance, dependency và quy trình phê duyệt trước khi đưa vào appBase. Quyền ghi appBase có thể tương đương quyền thực thi mã trong JVM Tomcat.

## 12. Troubleshooting: Tomcat không tìm thấy hoặc không deploy ứng dụng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| WAR có trên máy nhưng URL trả 404 | WAR nằm ngoài appBase hoặc Host không deploy file | Kiểm tra appBase thực tế, Host và deployOnStartup/autoDeploy |
| Ứng dụng deploy ở URL khác dự kiến | Tên WAR/thư mục xác định context path khác | Kiểm tra ROOT, dấu #, tên file và descriptor |
| Một hostname không thấy ứng dụng | WAR nằm trong appBase của Host khác | Kiểm tra Host header, Engine và appBase của virtual host |
| WAR không được deploy khi Tomcat start | deployOnStartup=false hoặc Host không nhận diện artifact | Kiểm tra cấu hình Host và startup log |
| WAR mới không được phát hiện khi Tomcat đang chạy | autoDeploy=false, background processing tắt hoặc scanner chưa nhận thay đổi | Kiểm tra Host config và log automatic deployment |
| Context XML deploy nhưng ứng dụng không start | docBase sai, file không tồn tại hoặc không có quyền đọc | Kiểm tra đường dẫn tuyệt đối/relative, cấu trúc WAR/thư mục và quyền |
| Ứng dụng deploy hai lần hoặc lỗi duplicate | WAR/DIR trong appBase trùng với Context XML hoặc Context tĩnh | Kiểm tra XML base, appBase, docBase và server.xml |
| WAR được deploy nhưng không có thư mục giải nén | unpackWARs=false | Kiểm tra Host attribute; ứng dụng có thể đang chạy trực tiếp từ WAR |
| WAR mới nhưng code cũ vẫn chạy | WAR chưa được thay đúng artifact, scanner chưa redeploy hoặc thư mục exploded là nguồn hiện tại | Kiểm tra timestamp, checksum, deploy log và quy tắc redeploy |
| Tomcat không đọc được WAR | Quyền file, file bị hỏng hoặc filesystem lỗi | Kiểm tra user service, ZIP/WAR integrity và log |
| Ứng dụng root không xuất hiện | Dùng sai tên ROOT hoặc có Context root khác | Kiểm tra ROOT.war, ROOT/, ROOT.xml |

### 12.1. Quy trình chẩn đoán theo thứ tự

1. Xác định đúng PID và CATALINA_BASE của Tomcat đang phục vụ request.
2. Xác định request được định tuyến đến Engine/Host nào qua hostname.
3. Đọc appBase và xmlBase thực tế của Host trong server.xml.
4. Kiểm tra tên WAR/thư mục hoặc Context XML và context path được suy ra.
5. Kiểm tra deployOnStartup, autoDeploy, unpackWARs và deployIgnore nếu có.
6. Nếu dùng Context XML, xác minh docBase tồn tại, đúng loại và nằm ngoài appBase khi dùng automatic deployment.
7. Đọc log catalina, log Host và log ứng dụng để tìm lỗi deploy hoặc startup.
8. Gọi đúng URL context path và Host header; xác minh endpoint nghiệp vụ.

Không restart Tomcat ngay khi thấy 404. 404 có thể do sai context path, sai virtual host, Context chưa deploy hoặc ứng dụng không có tài nguyên tại URL. Xác định tầng lỗi trước khi thay đổi cấu hình.

## 13. Quy trình phát hành WAR an toàn

Một quy trình triển khai có kiểm soát cho ứng dụng inventory có thể gồm:

1. Build WAR trong CI với version rõ ràng.
2. Chạy test và kiểm tra artifact trước khi phát hành.
3. Đưa WAR đến đúng Host và appBase, hoặc đến thư mục release ngoài appBase nếu dùng Context descriptor.
4. Dùng cách thay file an toàn để Tomcat không đọc một WAR đang được copy dở; có thể upload vào file tạm ngoài vùng scan rồi đổi tên nguyên tử khi hoàn tất trên cùng filesystem.
5. Theo dõi log để xác nhận deploy/redeploy hoàn tất.
6. Kiểm tra context path, health endpoint, kết nối database/JNDI và các dependency bắt buộc.
7. Chỉ đưa node vào load balancer khi ứng dụng sẵn sàng.
8. Giữ artifact trước đó để rollback theo quy trình.

Khi autoDeploy=true, Tomcat có thể phát hiện file ngay khi nó xuất hiện hoặc thay đổi. Vì vậy, việc copy trực tiếp một file WAR lớn vào appBase có thể khiến scanner nhìn thấy artifact chưa hoàn chỉnh. Quy trình staging rồi rename giúp giảm nguy cơ này.

Khi redeploy, session trong Standard Manager mặc định có thể không được giữ lại. Nếu ứng dụng cần giữ phiên đăng nhập, hãy đánh giá session persistence, replication, parallel deployment hoặc chiến lược rollout ở cấp load balancer. Không giả định chỉ thay WAR là không ảnh hưởng người dùng.

## 14. Ví dụ tổng hợp: hai Host, hai appBase và một ứng dụng ngoài appBase

Giả sử Tomcat phục vụ hai hostname:

- www.example.test dùng appBase /srv/tomcat/public-webapps.
- admin.example.test dùng appBase /srv/tomcat/admin-webapps.
- Ứng dụng inventory cần triển khai tại /inventory nhưng artifact được lưu trong thư mục release riêng.

Phần cấu hình Host:

~~~xml
<Engine name="Catalina" defaultHost="www.example.test">
    <Host
        name="www.example.test"
        appBase="/srv/tomcat/public-webapps"
        deployOnStartup="true"
        autoDeploy="true"
        unpackWARs="true" />

    <Host
        name="admin.example.test"
        appBase="/srv/tomcat/admin-webapps"
        deployOnStartup="true"
        autoDeploy="true"
        unpackWARs="true" />
</Engine>
~~~

Descriptor của inventory đặt tại:

~~~text
$CATALINA_BASE/conf/Catalina/www.example.test/inventory.xml
~~~

Nội dung:

~~~xml
<Context docBase="/srv/releases/inventory/inventory-2.4.0.war">
</Context>
~~~

WAR nằm ngoài appBase của Host. Tên inventory.xml xác định context path /inventory; docBase trỏ đến artifact. Khi request có hostname www.example.test và path /inventory/..., Engine chọn Host, Host chọn Context, rồi ứng dụng xử lý request.

Mô hình này tách ba vai trò:

- appBase: thư mục ứng dụng tự động phát hiện của từng Host.
- inventory.xml: định nghĩa Context và context path trong XML base.
- docBase: vị trí artifact thực tế được Context sử dụng.

## 15. Checklist trước khi triển khai production

- [ ] Đã xác định đúng CATALINA_BASE của instance.
- [ ] Đã xác định Engine và Host nhận request.
- [ ] appBase trỏ đến thư mục đúng và quyền truy cập phù hợp.
- [ ] Đã phân biệt artifact là WAR hay thư mục exploded.
- [ ] Đã xác định context path theo tên WAR/thư mục hoặc Context XML.
- [ ] Đã kiểm tra tên ROOT, dấu # và ##version nếu có.
- [ ] Đã hiểu unpackWARs và trạng thái thư mục exploded.
- [ ] Đã chọn chính sách deployOnStartup và autoDeploy có chủ đích.
- [ ] Nếu dùng Context descriptor bên ngoài, file nằm trong XML base đúng Engine/Host.
- [ ] docBase tồn tại, đúng loại và có quyền đọc.
- [ ] Khi dùng automatic deployment, docBase của Context XML nằm ngoài appBase để tránh deploy trùng.
- [ ] Không đặt path trong Context descriptor tự động deploy.
- [ ] Không có WAR, thư mục và Context XML cạnh tranh cho cùng một ứng dụng.
- [ ] Quyền ghi appBase được giới hạn cho pipeline/tài khoản triển khai.
- [ ] Có log deploy, health check, artifact checksum và phương án rollback.
- [ ] Đã đánh giá tác động redeploy tới session và request đang xử lý.

## 16. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, deployOnStartup, autoDeploy, unpackWARs và quy tắc automatic deployment.
- [Apache Tomcat 10.1 - Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): docBase, context path, tên descriptor và quy tắc tránh deploy trùng.
- [Apache Tomcat 10.1 - Automatic Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/automatic-deployment.html): cách Tomcat xử lý WAR, thư mục, XML descriptor và thay đổi khi đang chạy.
- [Apache Tomcat 10.1 - Deployment How-To](https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html): triển khai tĩnh, động, WAR và exploded application.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): deploy và quản lý web application bằng Manager.

Các ví dụ sử dụng cấu trúc cấu hình Tomcat 10.1. Giá trị mặc định và hành vi có thể thay đổi theo phiên bản, cấu hình Host và cách triển khai. Trước khi áp dụng, hãy đối chiếu tài liệu đúng nhánh Tomcat đang vận hành.

appBase là vùng Host quét để tìm ứng dụng; docBase là nguồn nội dung của một Context. Với triển khai đơn giản, đặt WAR có tên phù hợp trong appBase để Tomcat suy ra context path. Khi cần tách artifact khỏi appBase hoặc dùng context path khác tên WAR, dùng Context descriptor bên ngoài với docBase nằm ngoài appBase. Kết hợp đúng deployOnStartup, autoDeploy, unpackWARs, tên file và quyền thư mục giúp quá trình triển khai dễ kiểm soát, tránh deploy trùng và hỗ trợ rollback trong production.
