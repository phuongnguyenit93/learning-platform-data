# Bố cục bin, conf, lib, logs, temp, webapps và work

Một bản cài đặt Apache Tomcat được chia thành các thư mục có nhiệm vụ riêng. `bin` chứa chương trình khởi động và dừng; `conf` chứa cấu hình; `lib` chứa thư viện dùng chung; `logs` lưu log; `temp` dành cho dữ liệu tạm; `webapps` chứa ứng dụng được triển khai; và `work` chứa dữ liệu làm việc do Tomcat sinh ra, chẳng hạn servlet được biên dịch từ JSP.

Hiểu đúng bố cục giúp bạn biết file nào cần chỉnh khi cấu hình connector, nơi đặt WAR, nơi tìm log khi lỗi và thư mục nào cần được bảo vệ hoặc dọn dẹp. Khi vận hành nhiều Tomcat trên cùng máy, khái niệm `CATALINA_HOME` và `CATALINA_BASE` còn giúp tách bộ cài đặt dùng chung khỏi dữ liệu riêng của từng instance.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện chức năng của `bin`, `conf`, `lib`, `logs`, `temp`, `webapps` và `work`.
- Phân biệt thư mục cài đặt `CATALINA_HOME` với thư mục instance `CATALINA_BASE`.
- Tìm đúng file cấu hình và log khi xử lý sự cố Tomcat.
- Hiểu nơi đặt thư viện dùng chung và thư viện riêng của ứng dụng.
- Triển khai WAR, nhận biết thư mục ứng dụng đã giải nén và quản lý dữ liệu sinh ra.
- Thiết lập quyền truy cập, backup và quy trình bảo trì an toàn cho một hoặc nhiều instance.

## 1. Cấu trúc thư mục của một bản phân phối Tomcat

Sau khi giải nén một bản phân phối Tomcat dạng tar.gz hoặc zip, cấu trúc thường có dạng:

```text
apache-tomcat/
├── bin/
├── conf/
├── lib/
├── logs/
├── temp/
├── webapps/
└── work/
```

Đây là bố cục của một bản cài đặt tiêu chuẩn. Một số bản phân phối từ hệ điều hành hoặc nhà cung cấp có thể đặt các thư mục ở những vị trí khác nhau, ví dụ cấu hình trong `/etc`, thư viện trong `/usr/share` và dữ liệu ghi được trong `/var`. Vì vậy hãy xác định cách Tomcat được cài đặt trước khi suy ra đường dẫn từ tên thư mục.

| Thư mục | Mục đích chính | Nội dung thường gặp |
|---|---|---|
| `bin` | Khởi động, dừng và quản lý tiến trình Tomcat | `catalina.sh`, `startup.sh`, `shutdown.sh`, `setenv.sh`, các file `.bat` trên Windows |
| `conf` | Cấu hình server, connector, logging và ứng dụng theo host | `server.xml`, `web.xml`, `context.xml`, `catalina.properties`, `logging.properties`, `tomcat-users.xml` |
| `lib` | Thư viện dùng chung ở cấp Tomcat | JAR của Tomcat và thư viện được quản trị viên bổ sung |
| `logs` | Log của Tomcat và ứng dụng nếu được cấu hình ghi tại đây | Log Catalina, access log, log Host/Context, log ứng dụng |
| `temp` | File tạm trong thời gian chạy | File upload tạm, file trung gian hoặc dữ liệu tạm do thành phần sử dụng |
| `webapps` | Application base mặc định để triển khai ứng dụng | `ROOT`, `manager`, `host-manager`, WAR và thư mục ứng dụng đã giải nén |
| `work` | Dữ liệu làm việc và file sinh ra trong quá trình chạy | Servlet sinh từ JSP, file biên dịch và cache liên quan |

Không phải mọi file trong các thư mục này đều do Tomcat tạo. Một số file được đóng gói sẵn; một số do quản trị viên hoặc công cụ triển khai thêm; một số được sinh khi server chạy. Phân biệt nguồn gốc file giúp tránh xóa nhầm cấu hình hoặc thư viện cần thiết.

## 2. `bin`: chương trình khởi động và quản lý tiến trình

Thư mục `bin` chứa script và JAR dùng để khởi động, dừng, kiểm tra hoặc chạy Tomcat. Trên Linux/Unix thường dùng script `.sh`; trên Windows có script `.bat` và công cụ `.exe` nếu bản phân phối đi kèm.

| File | Công dụng |
|---|---|
| `catalina.sh` / `catalina.bat` | Script chính điều khiển các lệnh `start`, `run`, `stop`, `configtest`, `version` và các chế độ chạy khác |
| `startup.sh` / `startup.bat` | Wrapper gọi `catalina` ở chế độ start |
| `shutdown.sh` / `shutdown.bat` | Gửi yêu cầu dừng Tomcat qua cơ chế shutdown được cấu hình |
| `setenv.sh` / `setenv.bat` | Nơi đặt biến môi trường riêng cho instance khi script hỗ trợ và file được tạo bởi người vận hành |
| `daemon.sh` | Hỗ trợ cài đặt/chạy Tomcat theo cách daemon trên các môi trường Unix phù hợp |
| `bootstrap.jar`, `tomcat-juli.jar` | Thành phần bootstrap và logging cần thiết cho runtime Tomcat |

Tên và danh sách file có thể thay đổi giữa các phiên bản hoặc gói cài đặt. `startup.sh` không phải một service manager đầy đủ: trong production, Tomcat thường được quản lý bởi systemd, Windows Service hoặc một cơ chế giám sát tiến trình tương đương.

### 2.1. Các biến môi trường quan trọng

- `JAVA_HOME`: đường dẫn tới JDK được dùng để chạy Tomcat, nếu runtime yêu cầu cấu hình biến này.
- `JRE_HOME`: có thể được dùng để chỉ runtime Java trong các cấu hình tương thích; cách lựa chọn giữa `JAVA_HOME` và `JRE_HOME` phụ thuộc script và phiên bản.
- `CATALINA_HOME`: thư mục chứa bản cài đặt Tomcat.
- `CATALINA_BASE`: thư mục dữ liệu/cấu hình của một instance Tomcat.
- `CATALINA_OPTS`: tùy chọn JVM dành cho tiến trình Tomcat, thường dùng để cấu hình heap, GC và system properties của server.
- `JAVA_OPTS`: tùy chọn JVM mà các script có thể dùng cho cả lệnh server và một số lệnh phụ trợ; cần chọn biến phù hợp với mục đích.

Ví dụ trên Linux:

```bash
export JAVA_HOME=/opt/jdk
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/catalog
export CATALINA_OPTS="-Xms1g -Xmx2g -Dfile.encoding=UTF-8"

"$CATALINA_HOME/bin/catalina.sh" configtest
"$CATALINA_HOME/bin/catalina.sh" start
```

Ví dụ trên Windows PowerShell:

```powershell
$env:JAVA_HOME = 'C:\Java\jdk'
$env:CATALINA_HOME = 'C:\Tomcat\apache-tomcat'
$env:CATALINA_BASE = 'D:\Tomcat\catalog'
$env:CATALINA_OPTS = '-Xms1g -Xmx2g -Dfile.encoding=UTF-8'

& "$env:CATALINA_HOME\bin\catalina.bat" configtest
& "$env:CATALINA_HOME\bin\catalina.bat" start
```

`configtest` kiểm tra cú pháp/cấu hình mà Tomcat có thể kiểm tra ở thời điểm chạy lệnh; nó không thay thế việc khởi động thử và kiểm tra ứng dụng thực tế. Trong production, nên cấu hình biến môi trường trong service unit hoặc file `setenv` thích hợp thay vì chỉ đặt tạm trong một terminal.

Không ghi mật khẩu, token hoặc khóa riêng trực tiếp vào script có quyền đọc rộng. Giới hạn quyền đọc file cấu hình bí mật và ưu tiên cơ chế quản lý secret của môi trường triển khai.

## 3. `conf`: cấu hình Tomcat và ứng dụng

`conf` là nơi quan trọng nhất khi cần thay đổi cách Tomcat lắng nghe kết nối, định tuyến request, nạp thư viện và ghi log. Các file thường gặp:

| File hoặc đường dẫn | Nội dung |
|---|---|
| `server.xml` | Cấu trúc Server/Service/Engine/Host, Connector, cổng, TLS, giới hạn kết nối và một số thành phần cấp server |
| `web.xml` | Deployment descriptor mặc định ở cấp Tomcat; thiết lập mặc định áp dụng cho web application theo quy tắc Servlet |
| `context.xml` | Context mặc định hoặc cấu hình Context theo phạm vi tương ứng |
| `catalina.properties` | Thuộc tính hệ thống và cấu hình class loader, gồm các danh sách JAR cần scan hoặc bỏ qua |
| `logging.properties` | Cấu hình JULI/logging mặc định của Tomcat |
| `tomcat-users.xml` | User, role và thông tin xác thực cho các thành phần quản trị dùng Realm được cấu hình phù hợp |
| `conf/Catalina/localhost/` | Context descriptor theo Host, thường có file XML riêng cho từng ứng dụng |

### 3.1. `server.xml`

`server.xml` định nghĩa cấu trúc runtime ở cấp server. Ví dụ một phần cấu hình tối giản:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8080"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            connectionTimeout="20000"
            redirectPort="8443" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true" />
        </Engine>
    </Service>
</Server>
```

Đây là đoạn minh họa quan hệ giữa Server, Service, Connector, Engine và Host. Cấu hình thực tế cần dùng đúng cú pháp và thuộc tính của phiên bản Tomcat đang cài. Không thay toàn bộ `server.xml` chỉ để sửa một cổng hoặc một thuộc tính; hãy chỉnh đúng phần tử cần thiết và kiểm tra cấu hình trước khi restart.

### 3.2. Cấu hình Context và ứng dụng

Một ứng dụng có thể có deployment descriptor `META-INF/context.xml` bên trong ứng dụng, hoặc Context descriptor riêng trong `conf/<Engine>/<Host>/`. Ví dụ, với Engine `Catalina` và Host `localhost`, file `conf/Catalina/localhost/catalog.xml` có thể cấu hình Context cho ứng dụng `catalog`.

```xml
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
    <Resource
        name="jdbc/CatalogDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        maxTotal="40"
        maxIdle="10"
        maxWaitMillis="10000"
        driverClassName="com.example.jdbc.Driver"
        url="jdbc:example://db.internal/catalog"
        username="catalog_app"
        password="replace-with-managed-secret" />
</Context>
```

Ví dụ trên chỉ minh họa vị trí cấu hình Context và JNDI Resource; tên driver, factory, thuộc tính pool, kiểu `javax`/`jakarta` và cách cấp secret phải phù hợp với Tomcat, JDBC driver và ứng dụng thực tế. Tránh để thông tin xác thực dạng rõ trong file có thể bị đưa vào source control hoặc đọc bởi tài khoản không liên quan.

### 3.3. Cấu hình logging

`logging.properties` thường cấu hình JULI handlers và logger của Tomcat. Ứng dụng có thể dùng logging framework riêng và ghi ra vị trí khác. Vì vậy, không phải mọi log đều tự động nằm trong cùng một file.

Các log thường gặp gồm log khởi động/dừng Catalina, log của Host/Context, log ứng dụng và access log nếu Access Log Valve được bật. Tên file, định dạng và nơi ghi phụ thuộc logging configuration. Trên một số bản phân phối Unix, `catalina.out` là file nhận stdout/stderr do script hoặc service redirect; không nên giả định file này luôn tồn tại trên mọi hệ điều hành.

## 4. `lib`: thư viện dùng chung và phạm vi class loader

Thư mục `lib` ở cấp Tomcat chứa các JAR được dùng chung bởi runtime hoặc được nạp bởi class loader chung theo cấu hình. Nó thường chứa thư viện của Tomcat; quản trị viên có thể bổ sung JDBC driver hoặc thư viện cần chia sẻ giữa nhiều ứng dụng nếu kiến trúc cho phép.

Thư viện riêng của một web application thường nằm trong:

```text
webapps/catalog/WEB-INF/lib/
```

Các lớp đã biên dịch của ứng dụng nằm trong `WEB-INF/classes/`. Những lớp và JAR này thuộc phạm vi class loader của web application theo quy tắc nạp lớp của Tomcat và Servlet.

| Vị trí | Phạm vi sử dụng | Khi nào phù hợp? |
|---|---|---|
| `$CATALINA_BASE/lib` | Thư viện chung của instance | Khi nhiều ứng dụng trong cùng instance cần dùng chung một thư viện hoặc JDBC driver |
| `$CATALINA_HOME/lib` | Thư viện chung trong bản cài đặt dùng chung | Khi muốn chia sẻ thư viện cùng bộ cài đặt giữa các instance và đã đánh giá tác động nâng cấp |
| `WEB-INF/lib` | Thư viện riêng của một ứng dụng | Khi dependency chỉ thuộc về ứng dụng đó hoặc các ứng dụng cần phiên bản khác nhau |
| `WEB-INF/classes` | Class và resource riêng của ứng dụng | Khi chứa mã ứng dụng và resource đã biên dịch/đóng gói |

Trong mô hình nhiều `CATALINA_BASE`, thư viện trong `CATALINA_BASE/lib` cho phép mỗi instance có bộ thư viện chung riêng. Thư viện trong `CATALINA_HOME/lib` có thể được các instance dùng chung tùy cấu hình Common class loader. Cách nạp lớp cụ thể còn phụ thuộc `conf/catalina.properties` và phiên bản Tomcat.

Đưa một JAR lên thư mục dùng chung có thể ảnh hưởng tới mọi ứng dụng nạp thư viện đó. Nếu hai ứng dụng cần hai phiên bản không tương thích của cùng thư viện, đặt cả hai vào common class loader có thể gây xung đột. Ưu tiên đóng gói dependency riêng trong `WEB-INF/lib` khi không có lý do rõ ràng để chia sẻ.

## 5. `logs`: nơi tìm bằng chứng khi vận hành

`logs` là thư mục mặc định thường dùng để lưu log của Tomcat. Tên file thực tế phụ thuộc cấu hình logging, Access Log Valve, hệ điều hành và service manager.

| Nhóm log | Nội dung nên tìm |
|---|---|
| Catalina/startup | Connector có bind được cổng không, ProtocolHandler có khởi động không, ứng dụng có deploy thành công không |
| Host/Context | Lỗi deploy một ứng dụng, Context không khởi tạo, lỗi listener hoặc resource |
| Access log | URI, status, thời gian xử lý, số byte và thông tin client theo pattern đã cấu hình |
| Ứng dụng | Stack trace, lỗi nghiệp vụ, kết nối database hoặc dịch vụ phụ thuộc |
| GC/JVM | Pause time, allocation pressure, heap và dấu hiệu rò rỉ bộ nhớ nếu đã bật log/monitoring tương ứng |

Khi điều tra một request lỗi, ghép thời điểm trong access log với log Catalina và log ứng dụng. Nếu có request ID/correlation ID, hãy truyền ID qua reverse proxy và ứng dụng để tìm các dòng liên quan.

Không để log tăng vô hạn. Cấu hình rotation, retention và giới hạn dung lượng phù hợp; theo dõi dung lượng đĩa. Log có thể chứa URI, địa chỉ IP, thông tin lỗi và dữ liệu nhạy cảm do ứng dụng ghi ra, vì vậy quyền đọc log cũng cần được kiểm soát.

## 6. `temp`: dữ liệu tạm trong thời gian chạy

`temp` là vị trí cho các file tạm mà runtime hoặc thành phần liên quan tạo ra. Một số API Java sử dụng thư mục tạm của JVM; Tomcat cũng có thể dùng `CATALINA_TMPDIR` hoặc cấu hình liên quan để xác định vị trí. Đường dẫn thực tế có thể được chỉ định qua biến môi trường hoặc system property, nên cần kiểm tra tiến trình đang chạy thay vì chỉ nhìn thư mục mặc định.

Các lưu ý vận hành:

- Tài khoản chạy Tomcat cần quyền tạo, đọc và xóa file trong thư mục tạm.
- Nên đặt `temp` trên filesystem có đủ dung lượng và chính sách dọn dẹp phù hợp.
- Không dùng thư mục tạm làm nơi lưu file nghiệp vụ lâu dài hoặc dữ liệu cần backup.
- Không xóa file trong `temp` khi Tomcat đang chạy nếu chưa biết thành phần nào đang sử dụng chúng.

Khi hết dung lượng đĩa hoặc lỗi quyền ghi, ứng dụng có thể thất bại khi upload, xử lý file hoặc tạo tài nguyên tạm. Hãy kiểm tra dung lượng, inode (trên hệ thống hỗ trợ), quyền sở hữu và log của ứng dụng.

## 7. `webapps`: application base và triển khai WAR

`webapps` là `appBase` mặc định của Host trong bản cài đặt tiêu chuẩn. Mỗi ứng dụng có thể được triển khai dưới dạng WAR hoặc thư mục đã giải nén (exploded directory).

Ví dụ:

```text
webapps/
├── ROOT/
├── catalog.war
├── catalog/
│   ├── index.jsp
│   └── WEB-INF/
│       ├── web.xml
│       ├── classes/
│       └── lib/
├── manager/
└── host-manager/
```

Tên context path mặc định thường được suy ra từ tên WAR hoặc thư mục ứng dụng. `ROOT` tương ứng với context path gốc `/`. Quy tắc định danh có ngoại lệ và có thể bị ảnh hưởng bởi Context descriptor, vì vậy hãy xác minh cấu hình Host/Context khi tên file không khớp đường dẫn truy cập.

### 7.1. Triển khai WAR

Khi `autoDeploy` và các tùy chọn triển khai tương ứng được bật, Host có thể phát hiện WAR hoặc thư mục ứng dụng mới/thay đổi trong `appBase`. `unpackWARs="true"` cho phép Tomcat giải nén WAR thành thư mục ứng dụng. Khi `unpackWARs="false"`, ứng dụng có thể được chạy trực tiếp từ WAR tùy cấu hình và phiên bản.

Quy trình triển khai cơ bản:

1. Tạo WAR từ pipeline build đã kiểm thử.
2. Xác minh tên artifact và phiên bản release.
3. Sao lưu hoặc giữ lại artifact hiện tại để có thể rollback.
4. Đưa WAR vào `appBase` hoặc dùng công cụ triển khai được tổ chức phê duyệt.
5. Theo dõi log deploy và kiểm tra health endpoint, luồng đăng nhập và chức năng chính.
6. Nếu deploy lỗi, đọc log Context/Host/Catalina và khôi phục artifact trước đó theo quy trình release.

Không chỉnh sửa trực tiếp file đã giải nén trong `webapps` để vá production nếu pipeline release quản lý WAR. Những chỉnh sửa như vậy dễ bị ghi đè ở lần deploy sau và khiến artifact chạy khác với artifact đã kiểm thử.

### 7.2. `appBase` có thể nằm ngoài `webapps`

Host có thể khai báo `appBase` tới một đường dẫn khác. Khi đó ứng dụng không nhất thiết nằm dưới `CATALINA_BASE/webapps`. Context descriptor riêng cũng có thể trỏ tới một `docBase` khác. Để tìm ứng dụng, hãy đọc cấu hình Host và Context có hiệu lực thay vì mặc định mọi ứng dụng đều ở `webapps`.

Các ứng dụng quản trị như Manager và Host Manager thường có trong bản phân phối chuẩn, nhưng production nên giới hạn hoặc gỡ triển khai nếu không cần; nếu sử dụng, phải kiểm soát quyền truy cập, tài khoản, mạng quản trị và cấu hình bảo mật.

## 8. `work`: file được sinh trong quá trình chạy

`work` là thư mục dữ liệu làm việc của Tomcat. Một ví dụ phổ biến là mã servlet được sinh ra và biên dịch từ JSP. Khi JSP thay đổi, Tomcat có thể tạo lại lớp servlet tương ứng; file biên dịch và dữ liệu trung gian thường xuất hiện dưới cây thư mục của ứng dụng trong `work`.

Ví dụ dạng khái quát:

```text
work/
└── Catalina/
    └── localhost/
        └── catalog/
            └── org/apache/jsp/
                ├── index_jsp.java
                └── index_jsp.class
```

Tên thư mục và file thực tế phụ thuộc Engine, Host, Context, Jasper và phiên bản Tomcat. Đây là dữ liệu được sinh lại từ ứng dụng hoặc JSP, không phải source code chuẩn để quản lý phiên bản.

Nếu gặp lỗi JSP compile, có thể kiểm tra log Jasper và nội dung sinh ra trong `work` để hiểu mã nào được biên dịch. Khi cần thử tái tạo cache, chỉ thực hiện sau khi xác định đúng `CATALINA_BASE`, dừng instance phù hợp và kiểm tra phạm vi xóa. Xóa nhầm `work` của instance khác hoặc xóa trong khi server đang sử dụng có thể làm gián đoạn ứng dụng.

Không lưu dữ liệu người dùng, upload hoặc file cần tồn tại lâu dài trong `work`. Hãy lưu dữ liệu nghiệp vụ ở storage phù hợp, bên ngoài thư mục sinh tự động của container.

## 9. Phân biệt `CATALINA_HOME` và `CATALINA_BASE`

`CATALINA_HOME` là thư mục chứa bản cài đặt Tomcat: script, JAR runtime và thư viện phân phối. `CATALINA_BASE` là thư mục chứa cấu hình và dữ liệu của một instance cụ thể. Khi chỉ chạy một instance, hai biến có thể cùng trỏ tới một thư mục. Khi chạy nhiều instance cùng phiên bản, chúng thường được tách ra.

### 9.1. Một instance

```text
/opt/apache-tomcat/
├── bin/       # script và runtime
├── conf/      # cấu hình instance
├── lib/       # thư viện chung
├── logs/      # log
├── temp/      # dữ liệu tạm
├── webapps/   # ứng dụng
└── work/      # dữ liệu sinh ra
```

Trong cách cài đặt đơn giản, `CATALINA_HOME` và `CATALINA_BASE` có thể cùng là `/opt/apache-tomcat`.

### 9.2. Nhiều instance dùng chung một bộ cài đặt

```text
/opt/apache-tomcat/                 # CATALINA_HOME
├── bin/
└── lib/

/srv/tomcat/catalog/                # CATALINA_BASE của instance catalog
├── conf/
├── lib/
├── logs/
├── temp/
├── webapps/
└── work/

/srv/tomcat/admin/                  # CATALINA_BASE của instance admin
├── conf/
├── lib/
├── logs/
├── temp/
├── webapps/
└── work/
```

Hai instance dùng chung binary ở `CATALINA_HOME`, nhưng có cổng, cấu hình, log, ứng dụng và dữ liệu làm việc riêng. Mỗi instance phải có các cổng không xung đột, bao gồm cổng HTTP/HTTPS, shutdown và AJP nếu được bật. Không bật AJP hoặc cổng shutdown trên mạng không tin cậy.

Lợi ích của cách tách này:

- Nâng cấp binary có thể được thực hiện tập trung, sau khi kiểm tra tương thích và kế hoạch rollback.
- Mỗi instance có cấu hình, log, webapp, thư viện chung và quyền truy cập riêng.
- Có thể restart hoặc triển khai ứng dụng cho từng instance độc lập.
- Dễ phân biệt dữ liệu runtime của từng dịch vụ.

Tuy nhiên, hai instance vẫn chia sẻ CPU, RAM, filesystem và có thể chia sẻ lỗi từ cùng một bản binary hoặc thư viện trong `CATALINA_HOME/lib`. Tách `CATALINA_BASE` không tự tạo ra cô lập tài nguyên ở mức hệ điều hành.

### 9.3. Những đường dẫn được xác định từ BASE

Khi `CATALINA_BASE` khác `CATALINA_HOME`, Tomcat sử dụng các thư mục instance như `conf`, `logs`, `temp`, `webapps` và `work` dưới BASE. Thư viện chung có thể được tìm trong BASE/lib và HOME/lib theo cấu hình class loader. Một số thành phần runtime vẫn lấy từ HOME, chẳng hạn bootstrap JAR và script.

Ví dụ cấu hình khởi chạy hai instance trên Linux:

```bash
export CATALINA_HOME=/opt/apache-tomcat

CATALINA_BASE=/srv/tomcat/catalog \
  "$CATALINA_HOME/bin/catalina.sh" start

CATALINA_BASE=/srv/tomcat/admin \
  "$CATALINA_HOME/bin/catalina.sh" start
```

Trong thực tế, service manager nên khai báo `CATALINA_BASE` và biến JVM cho từng service một cách rõ ràng. Lệnh trên chỉ minh họa việc chọn BASE cho từng lần chạy; mỗi instance vẫn cần bộ cấu hình riêng và cổng không trùng.

## 10. Quyền truy cập và an toàn dữ liệu

Tomcat nên chạy bằng tài khoản hệ điều hành riêng, có quyền tối thiểu cần thiết. Tài khoản này thường cần đọc binary và cấu hình, đọc thư viện, đọc ứng dụng đã triển khai, đồng thời ghi vào `logs`, `temp`, `work` và những vị trí ứng dụng thực sự cần ghi.

| Vị trí | Quyền vận hành thường cần |
|---|---|
| `bin`, `lib` | Tài khoản chạy service có quyền đọc/thực thi cần thiết; chỉ tài khoản triển khai/quản trị được sửa |
| `conf` | Tomcat cần đọc; chỉ nhóm quản trị triển khai được sửa; file secret cần hạn chế quyền chặt hơn |
| `logs` | Tomcat cần ghi; người vận hành được đọc theo vai trò |
| `temp`, `work` | Tomcat cần đọc/ghi/xóa trong phạm vi instance |
| `webapps` | Tomcat cần đọc; quy trình deploy có quyền ghi; hạn chế quyền sửa trực tiếp trong production |

Không chạy Tomcat bằng tài khoản `root` hoặc Administrator nếu không có yêu cầu đặc biệt đã được đánh giá. Không cấp quyền ghi toàn bộ cây cài đặt cho tài khoản runtime nếu chỉ cần ghi log và dữ liệu tạm. Quyền quá rộng làm tăng tác động nếu ứng dụng web bị khai thác.

### 10.1. Những gì cần backup

Một bản backup hữu ích thường bao gồm:

- Cấu hình instance trong `CATALINA_BASE/conf` và các file cấu hình ngoài được tham chiếu.
- Artifact WAR hoặc source artifact đúng phiên bản đã triển khai.
- Thư viện bổ sung trong BASE/lib hoặc HOME/lib và thông tin phiên bản của chúng.
- File dữ liệu ngoài mà ứng dụng quản lý, cấu hình secret theo chính sách bảo mật và dữ liệu nghiệp vụ ở hệ thống lưu trữ riêng.
- Cấu hình service manager, biến môi trường và thông tin về phiên bản Java/Tomcat.

`logs`, `temp` và `work` thường không phải nguồn dữ liệu nghiệp vụ chuẩn. Chính sách backup có thể giữ log theo yêu cầu kiểm toán/điều tra; `temp` và `work` thường được tái tạo. Không nên backup mỗi thư mục `webapps` rồi cho rằng đã có thể khôi phục toàn bộ dịch vụ: cấu hình, secret, thư viện, database và các phụ thuộc ngoài cũng cần được quản lý.

## 11. Bài tập thực hành: tìm đúng file và lần theo ứng dụng

Giả sử một instance Tomcat được cài ở `/opt/apache-tomcat`, chạy với `CATALINA_BASE=/srv/tomcat/catalog` và phục vụ ứng dụng `catalog`.

Thực hiện các bước sau trong môi trường lab:

1. Xác định script khởi động đang được service manager gọi và giá trị `CATALINA_HOME`, `CATALINA_BASE`, `JAVA_HOME`.
2. Tìm Connector đang lắng nghe trong `/srv/tomcat/catalog/conf/server.xml`; ghi lại cổng, ProtocolHandler và timeout.
3. Xác định `appBase` của Host. Kiểm tra WAR hoặc thư mục ứng dụng `catalog` có nằm ở vị trí đó không.
4. Tìm Context descriptor nếu ứng dụng có file riêng trong `conf/Catalina/localhost/`.
5. Xác định dependency của ứng dụng nằm trong `WEB-INF/lib` hay được chia sẻ từ BASE/lib/HOME/lib.
6. Gửi một request thử nghiệm và đối chiếu access log với log Catalina/ứng dụng.
7. Tìm thư mục `work` của Context để nhận diện file JSP đã sinh ra; không sửa hoặc xóa file khi instance đang chạy.
8. Kiểm tra quyền ghi của tài khoản Tomcat đối với logs, temp và work; xác minh các thư mục cấu hình và binary không cho tài khoản runtime sửa tùy tiện.

Bạn nên có thể trả lời: request được nhận ở cổng nào, ứng dụng được deploy từ đâu, cấu hình Context nằm ở đâu, log nào ghi request, và file JSP biên dịch xuất hiện ở đâu. Nếu không tìm thấy ứng dụng trong `webapps`, hãy kiểm tra `appBase` và `docBase` hiệu lực trước khi kết luận deploy bị thiếu.

## 12. Checklist khi vận hành

- [ ] Ghi nhận phiên bản Tomcat, Java, cách cài đặt và giá trị HOME/BASE.
- [ ] Xác nhận service manager khởi động đúng instance và đúng file cấu hình.
- [ ] Kiểm tra `server.xml`, Context descriptor, logging và các secret có quyền truy cập phù hợp.
- [ ] Xác nhận JAR dùng chung nằm đúng phạm vi; tránh xung đột phiên bản giữa ứng dụng.
- [ ] Xác định `appBase`, `docBase`, cách triển khai WAR và chính sách unpack/auto deploy.
- [ ] Đảm bảo logs có rotation/retention và filesystem đủ dung lượng.
- [ ] Đảm bảo temp/work ghi được và không chứa dữ liệu nghiệp vụ cần lưu lâu dài.
- [ ] Giới hạn quyền sửa binary, cấu hình và webapp cho tài khoản triển khai.
- [ ] Có backup cấu hình, artifact, thư viện bổ sung và dữ liệu ứng dụng cần thiết.
- [ ] Kiểm tra khả năng rollback và xác minh health sau mỗi lần deploy.

## 13. Kết luận

`bin` điều khiển tiến trình; `conf` quyết định cách server và ứng dụng được cấu hình; `lib` chứa thư viện dùng chung; `logs` lưu bằng chứng vận hành; `temp` giữ file tạm; `webapps` là nơi triển khai ứng dụng theo appBase mặc định; và `work` chứa dữ liệu được sinh ra khi chạy, đặc biệt là kết quả biên dịch JSP.

Trong một instance đơn giản, các thư mục này thường nằm dưới cùng một bản cài đặt. Trong hệ thống nhiều instance, hãy tách `CATALINA_HOME` dùng chung khỏi từng `CATALINA_BASE` để quản lý cấu hình, ứng dụng, log và dữ liệu runtime riêng. Khi tìm file hoặc điều tra sự cố, hãy xác minh HOME, BASE, appBase, docBase và cấu hình logging đang có hiệu lực; các đường dẫn mặc định chỉ là điểm bắt đầu để kiểm tra.
