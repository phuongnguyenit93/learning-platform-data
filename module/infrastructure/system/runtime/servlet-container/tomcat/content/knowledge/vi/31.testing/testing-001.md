# Kiểm thử cấu hình và khởi động container

## 1. Mục tiêu bài học và phạm vi

Một instance Apache Tomcat có thể khởi động JVM nhưng chưa mở được cổng HTTP; Connector có thể lắng nghe TCP nhưng không hoàn tất TLS handshake; trang ROOT có thể trả 200 nhưng WAR nghiệp vụ không deploy; và ứng dụng có thể deploy thành công nhưng không đọc được JNDI DataSource khi nhận request đầu tiên. Do đó, **kiểm thử cấu hình và khởi động container** không thể chỉ là nhìn thấy một dòng “Server startup”.

Trong chương **Kiểm thử** của module vận hành Apache Tomcat, bài này thiết kế một chuỗi bằng chứng từ cấu hình tĩnh đến khả năng phục vụ request thật. Phạm vi gồm Connector, vòng đời Catalina, Host/Context và WAR deployment, classloader, session/JNDI, TLS, logging, giám sát, hiệu năng cơ bản và những tình huống dễ gây sự cố production.

Sau bài học, người đọc có thể:

- Phân biệt kiểm tra cú pháp XML, kiểm thử Catalina configtest, startup smoke test, readiness test và end-to-end test.
- Xác định đúng CATALINA_HOME, CATALINA_BASE, JAVA_HOME/JRE_HOME, user và JVM process trước khi thử.
- Dùng catalina.sh configtest hoặc catalina.bat configtest theo cách có kiểm soát, hiểu điều gì chúng **không** bảo đảm.
- Xác minh cấu hình hiệu lực của Server, Service, Connector, Engine, Host, Context, Executor, Realm, Valve và Listener.
- Kiểm tra port bindings, health qua HTTP/HTTPS, TLS certificate/SNI/ALPN, AJP trust boundary và reverse proxy headers.
- Phát hiện sai version Java/Servlet/Jakarta, classloader conflicts, lỗi deploy WAR, servlet/filter registration và JNDI.
- Thiết kế negative tests để cố ý tạo lỗi trên staging mà không phá production.
- Viết smoke script có timeout, assertion status/body và cleanup; biết khi nào nên dùng hệ thống test chuyên dụng.
- Đọc đúng startup logs, phân biệt lỗi container với lỗi của một web application.
- Kiểm thử khởi động dưới systemd, Windows Service, Docker/Kubernetes và môi trường nhiều Tomcat instances.
- Đặt acceptance gates cho CI/CD, canary, rollback và runbook xử lý sự cố.

Ví dụ dùng **Tomcat 10.1, Java 17/21, Jakarta Servlet 6.0**, cổng HTTP thử nghiệm 8080 và HTTPS 8443; đây là giá trị minh họa chứ không phải cấu hình bắt buộc. Không thực thi các lệnh khởi động/dừng service trong nội dung bài này trên production khi chưa có quyền vận hành.

## 2. Thế nào là “khởi động thành công”?

Một startup hợp lệ có nhiều mức:

~~~mermaid
flowchart TD
    A["Đúng artifact, JDK, cấu hình và quyền"]
    B["Config syntax + Catalina configtest"]
    C["JVM/process chạy và Catalina Server start"]
    D["Connector bind đúng IP/port, không lỗi TLS"]
    E["Engine/Host/Context và WAR deploy thành công"]
    F["App readiness: DB, JNDI, migrations, dependencies"]
    G["Request thật qua LB/TLS/auth trả kết quả đúng"]
    H["Quan sát ổn định + rollback được"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Mỗi bước có thể đạt dù bước sau thất bại. Chẳng hạn:

| Bằng chứng | Khẳng định được | Chưa khẳng định được |
|---|---|---|
| server.xml là XML hợp lệ | Tài liệu XML well-formed | Tomcat hiểu attribute, class và resource |
| catalina configtest thành công | Catalina parse/load phần cấu hình trong phạm vi test | Connector thực bind được; WAR usable; LB route đúng |
| Process java tồn tại | JVM còn sống | Port, Context, ứng dụng đã sẵn sàng |
| TCP connect 8080 thành công | Có listener trên địa chỉ đó | Listener đúng Tomcat, HTTP/TLS/Servlet chạy đúng |
| HTTP 200 từ / | Có một endpoint trả 200 | App nghiệp vụ /orders cũng sẵn sàng |
| /orders/health trả 200 | Health contract của app trả 200 | Tất cả user journeys, DB và auth đều hoạt động |
| Transaction test hoàn tất | Một workflow cụ thể thành công | Hệ thống chịu được peak load/failover |

**Nguyên tắc đánh giá:** mỗi test cần nêu rõ *phạm vi*, *điều kiện pass/fail*, *bằng chứng*, *cleanup* và *phạm vi tác động*. Không lấy một tín hiệu ở tầng thấp làm bảo chứng cho toàn bộ hệ thống.

### 2.1. Liveness, readiness và startup probe khác nhau

- **Startup probe:** ứng dụng đã hoàn tất giai đoạn khởi tạo quan trọng chưa? Dùng để cho hệ điều phối chờ startup ban đầu, tránh kill/restart app còn đang khởi động hợp lệ.
- **Liveness:** tiến trình còn hoạt động theo contract đã định chưa? Không nên yêu cầu database luôn khỏe nếu mục tiêu chỉ phát hiện process không thể tự phục hồi.
- **Readiness:** instance có đủ điều kiện **nhận traffic** không? Có thể phụ thuộc Servlet Context, migrations, service dependencies hoặc local warming theo hệ thống.

Tomcat thuần không tự cung cấp một endpoint readiness hợp đồng nghiệp vụ cho mọi WAR. Có thể triển khai app-specific endpoint; nếu dùng Spring Boot Actuator, cần thiết kế readiness group và bảo mật phù hợp. Không coi “server port mở” là readiness.

### 2.2. Test startup khác test chịu tải

Smoke test với vài HTTP requests chỉ chứng minh chức năng tối thiểu. Nó không chứng minh maxThreads, connection pool, heap, GC hoặc p99 chịu được tải production. Kiểm thử performance/load/failover là lớp riêng sau khi startup đã đúng.

### 2.3. Thế nào là một test có thể lặp lại?

Một kết quả đáng tin cần ghi:

~~~text
Tomcat version/build
JDK vendor/version và JVM thực chạy service
OS/container image
CATALINA_BASE và cấu hình đã version hóa
WAR name/version/checksum
Thời điểm bắt đầu/kết thúc test
HTTP endpoint/status/expected assertions
Log excerpt có giới hạn, không chứa secrets
PASS/FAIL cùng nguyên nhân và người/automation thực hiện
~~~

Không lưu password, session cookie, private key hoặc toàn bộ environment vào test artifact chỉ để tiện debug.

## 3. Các nguồn cấu hình cần kiểm thử

Tomcat có nhiều phạm vi cấu hình khác nhau. Một file sửa đúng nhưng process không đọc nó vẫn gây sự cố.

| Vị trí/nguồn | Vai trò | Bài test tương ứng |
|---|---|---|
| CATALINA_HOME | Bản cài/biên bản Tomcat engine, bin/lib | Version và checksum/trust của distribution |
| CATALINA_BASE | Cấu hình/runtime của một instance | Path, permissions, conf/logs/temp/work/webapps |
| conf/server.xml | Server/Service/Connector/Engine/Host/Realm/Cluster | XML, configtest, bind ports, routing |
| conf/context.xml | Defaults của webapp Context | Session/resources/default behavior |
| conf/Catalina/localhost/*.xml | Per-context descriptor (Host mặc định) | Context path, JNDI, docBase và deploy |
| conf/web.xml | Webapp defaults | MIME, DefaultServlet, filters, sessions |
| WEB-INF/web.xml | Descriptor của WAR | Servlet/filter/listener mappings, security |
| META-INF/context.xml | Context packaging tùy Host deploy policy | Resource/Context config thực sự được phép dùng |
| conf/catalina.properties | Common/shared/server loader, package access | Class loading, property substitution |
| conf/logging.properties | JULI logging | Startup/error logs và rotation |
| bin/setenv.sh/.bat | JVM opts/environment khi chạy qua scripts | Java options, heap, agents, sysprops |
| systemd/Windows service manager | Env, args, user, restart policy | Quyền, effective options và process lifecycle |
| Reverse proxy/LB | TLS termination, Host/path forwarding, health | End-to-end headers, routing, cookie, timeouts |
| Keystore/truststore/secrets | TLS/SSL, client auth, credentials | Certificate chain, expiry, permissions |
| JNDI Resources / external DB | Datasource/transaction/messaging | Naming lookup và connection borrow |
| WAR artifact | Classes, libraries, Servlet 6 metadata | Deploy, context init, HTTP smoke |

Tomcat có thể dùng nhiều CATALINA_BASE trên cùng CATALINA_HOME. Luôn xác định **instance đang kiểm thử** trước khi đọc kết quả hoặc copy WAR.

### 3.1. CATALINA_HOME so với CATALINA_BASE

~~~text
CATALINA_HOME=/opt/tomcat-10.1
CATALINA_BASE=/srv/tomcat/orders-node-a

CATALINA_HOME/bin/catalina.sh
CATALINA_BASE/conf/server.xml
CATALINA_BASE/logs/
CATALINA_BASE/webapps/
~~~

Đây là cấu trúc minh họa. Trong một số mô hình, home và base cùng đường dẫn; trong mô hình nhiều instance, chúng khác nhau. Một lệnh configtest với BASE sai có thể PASS cho file không liên quan bản cấu hình dự kiến.

### 3.2. Cấu hình cấp JVM và cấp webapp

JVM options -D... và environment variables của process có thể ảnh hưởng **tất cả** webapps chạy trong JVM. Trong khi đó, WEB-INF/web.xml, application.properties hoặc Context descriptors thường scope theo application/Context theo quy tắc framework.

Khi kiểm thử nhiều WAR cùng JVM, không đặt một profile hoặc credential system property chung rồi mặc định chỉ một WAR nhìn thấy. Đánh giá namespace và quyền của từng Context.

### 3.3. Source of truth của cấu hình

Hệ thống production nên có cấu hình được version hóa, kết hợp secret injection và hạ tầng quản lý theo quyền. Test cần được chạy trên **cấu hình sẽ triển khai** chứ không chỉ một bản server.xml rút gọn trong laptop.

Nếu CI xác minh một config nhưng orchestration lại thay env, mount Context descriptor hoặc JDK khác ở deploy, kết quả CI không bảo đảm production giống nhau. Cần kiểm tra drift.

## 4. Bậc thang kiểm thử cấu hình và startup

~~~mermaid
flowchart TD
    A["Static review/lint/XML parse"]
    B["catalina configtest"]
    C["Khởi động sandbox JVM"]
    D["TCP + HTTP/HTTPS/AJP policy test"]
    E["WAR/context/JNDI smoke"]
    F["End-to-end qua proxy và auth"]
    G["Failure injection + restart/redeploy"]
    H["Canary + rollout production"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

| Lớp | Tốc độ/tác động | Cái gì quan sát được? | Rủi ro bỏ sót |
|---|---|---|---|
| Static lint | Nhanh, không chạy Tomcat | XML structure, policy rules, file references | Runtime classpath, ports, DB |
| configtest | Nhanh hơn startup đầy đủ; có thể load components | Catalina config parse/initialization phạm vi test | Bind thực, WAR behavior |
| Sandbox startup | Mở JVM/ports thật trong môi trường cô lập | Connector, keystore, Context deploy | Proxy và production network |
| Functional smoke | HTTP/HTTPS/JNDI interaction | Endpoint/status/cookie/DB path | Peak/concurrency/failover |
| Security/negative | Có kiểm soát staging | Fail closed, unsafe bindings | Unknown traffic patterns |
| Production canary | Tác động giới hạn nhưng thật | Real config/traffic/proxy | Blast radius nếu không có guardrail |

Chỉ chạy unit test cho utility Java không thay thế được startup test của Tomcat. Ngược lại, không cần tải production thật chỉ để biết XML thiếu dấu đóng tag.

## 5. Preflight: đúng binary, Java runtime và permissions

Trước mọi lệnh chẩn đoán, cần xác định process và service manager đích.

### 5.1. Kiểm tra Tomcat và Java qua scripts

Linux/macOS với bộ scripts Tomcat:

~~~sh
export CATALINA_HOME=/opt/tomcat-10.1
export CATALINA_BASE=/srv/tomcat/test-instance
"$CATALINA_HOME/bin/version.sh"
java -version
~~~

Windows PowerShell, với ví dụ đường dẫn riêng:

~~~powershell
$env:CATALINA_HOME = 'C:\tomcat\apache-tomcat-10.1'
$env:CATALINA_BASE = 'C:\tomcat\instances\test'
& "$env:CATALINA_HOME\bin\version.bat"
java -version
~~~

Output java -version ở terminal chưa chắc là JVM chạy Tomcat dưới systemd/Windows Service. Với service đã khởi động, kiểm tra command line/process/service configuration hoặc Tomcat version/JVM info qua kênh quản trị bảo vệ.

### 5.2. Một số directory cần quyền thích hợp

Thường gặp:

~~~text
CATALINA_BASE/conf      đọc config, giữ bí mật
CATALINA_BASE/logs      ghi log
CATALINA_BASE/temp      ghi temporary files
CATALINA_BASE/work      ghi compiled JSP/session work
CATALINA_BASE/webapps   đọc/deploy WAR theo Host policy
~~~

Tomcat không nên chạy mặc định bằng root hoặc tài khoản admin trên production. Cần thử **bằng user/service identity thực tế** (quyền đọc keystore, ghi logs/work/temp, bind port) trong sandbox tương đương; chạy configtest thành công dưới user root có thể che lỗi permission của service account.

### 5.3. JVM options phải nhất quán

Ví dụ minh họa startup options:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx1024m"
CATALINA_OPTS="$CATALINA_OPTS -Dfile.encoding=UTF-8"
export CATALINA_OPTS
~~~

Các con số heap chỉ là ví dụ staging. Khi chạy với Windows Service, systemd, Docker hoặc Kubernetes, setenv.sh có thể **không được đọc**, vì launcher có thể không dùng catalina.sh. Hãy kiểm tra actual JVM arguments, startup env và quyền user thay vì tin rằng file setenv.sh tồn tại là đã có hiệu lực.

### 5.4. Kiểm tra cổng trước khi startup

Không giả định 8080 đang rảnh. Có thể xem listener trên Linux:

~~~sh
ss -lnt
~~~

hoặc PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
~~~

Cần đối chiếu port *và địa chỉ bind* (127.0.0.1, 0.0.0.0, IPv6) cùng process owner. Không xóa/kill process nghe trên cổng chỉ vì nó trùng cấu hình Tomcat; có thể đó là production service khác.

## 6. Kiểm thử tĩnh cho XML và cấu hình có chính sách

### 6.1. Well-formed XML là mức đầu tiên

server.xml, context.xml, web.xml có thể chứa lỗi cú pháp như thiếu dấu đóng tag hoặc attribute trùng. Có thể dùng XML parser an toàn trong CI:

~~~sh
xmllint --noout "$CATALINA_BASE/conf/server.xml"
~~~

Lệnh trên cần xmllint được cài sẵn và môi trường tin cậy; không mặc định có trên Windows hoặc Tomcat distribution. Với các nguồn XML không tin cậy, phải vô hiệu hóa external entity resolution/network access theo XML parser policy để tránh XXE.

**Giới hạn:** file XML hợp lệ không đồng nghĩa Tomcat chấp nhận className hoặc attribute value. Ví dụ tên class Valve sai, tên Executor không tồn tại, certificate alias sai hoặc default khác mong đợi đều có thể vượt qua kiểm tra cú pháp.

### 6.2. Ví dụ lỗi cú pháp

~~~xml
<!-- Sai: Connector chưa kết thúc đúng -->
<Connector port="8080"
           protocol="HTTP/1.1"
<Engine name="Catalina" defaultHost="localhost">
~~~

XML parser sẽ báo lỗi, và configtest thường không thể load cấu hình này.

### 6.3. Ví dụ XML hợp lệ nhưng cấu hình sai ý định

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="200" />
~~~

Đoạn trên hợp lệ, nhưng nếu Tomcat thực sử dụng shared Executor, maxThreads của Connector có thể không có hiệu lực. Một test chỉ parse XML sẽ không biết tiêu chí vận hành đang kỳ vọng internal pool hay shared Executor.

Một ví dụ khác: Host có autoDeploy=false; WAR được copy vào appBase sau lúc khởi động nhưng không có cơ chế deploy thủ công. XML hoàn toàn hợp lệ; Context vẫn không xuất hiện.

### 6.4. Property substitution và secrets

Tomcat cấu hình có thể dùng property replacement qua Catalina Properties/system properties tùy cơ chế và phiên bản, ví dụ giá trị cổng/đường dẫn hoặc certificate file. Một CI parser nhìn XML thô không biết process thật cung cấp giá trị gì.

Để test đầy đủ cần kiểm tra **resolved configuration** tại runtime hoặc khởi động sandbox với cùng env/secret injection, không đưa secret thẳng vào test logs. Tránh ghi giá trị password trong XML example rồi commit như production config.

### 6.5. Static security checks

Automated config policy có thể kiểm tra:

- Không bật TRACE/DirectoryListing ngoài ý muốn.
- AJP không public, có secret và chỉ accessible bởi proxy tin cậy.
- Shutdown port của Tomcat không public; có thể dùng port=-1 theo policy.
- Tomcat Manager/Host Manager không expose trên Internet.
- Connector HTTP/HTTPS bind address theo network design.
- Realm/Valve không cho bypass authentication/authorization.
- Host deployOnStartup/autoDeploy đúng quy trình phát hành.
- TLS protocols/certificates/keystore alias và secret source phù hợp.
- File permissions hợp lý; không world-readable keystore/private keys.

Không hardcode mọi giá trị mặc định thành policy mà không đối chiếu Tomcat 10.1 bản vá đang dùng và security requirements của tổ chức.

## 7. catalina configtest: kiểm tra gì và không kiểm tra gì?

Tomcat có chế độ **configtest** trong Catalina startup command. Đây là một bước kiểm tra cấu hình trước khi phát hành, đặc biệt hữu ích để phát hiện XML sai và một số lỗi load/khởi tạo components.

### 7.1. Linux/macOS

~~~sh
export CATALINA_HOME=/opt/tomcat-10.1
export CATALINA_BASE=/srv/tomcat/test-instance
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

Nếu lệnh thất bại, lưu exit code và error output; nếu PASS, vẫn phải chạy startup/HTTP smoke tests. Không giả định configtest sẽ tự khởi động một Tomcat production riêng để có thể kiểm thử tải.

### 7.2. Windows

~~~powershell
$env:CATALINA_HOME = 'C:\tomcat\apache-tomcat-10.1'
$env:CATALINA_BASE = 'C:\tomcat\instances\test'
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
$code = $LASTEXITCODE
Write-Output "Tomcat configtest exit code: $code"
if ($code -ne 0) { throw "configtest failed" }
~~~

PowerShell không tự suy từ một dòng log INFO thành test success; sử dụng exit code và kiểm tra diagnostics cụ thể. Với một số launcher/version, vẫn nên kiểm tra output STDERR/logs, vì một số sai sót cấu hình được cảnh báo nhưng không làm process trả về mã thất bại.

### 7.3. configtest kiểm tra tới đâu?

Theo Catalina startup API, configtest dùng đường load/parse để kiểm thử configuration. Nó có thể tạo/khởi tạo các đối tượng server/container và phát sinh log/warnings khi các class được load; vì vậy **không** coi nó là parser XML hoàn toàn không tác động.

Tuy nhiên configtest **không thay thế quá trình start() hoàn chỉnh và request handling thực**. Nó không chứng minh:

1. Cổng HTTP, HTTPS hoặc AJP cuối cùng bind được trong môi trường thực.
2. Reverse proxy/LB truy cập được Tomcat.
3. WAR được deploy và ServletContextListener khởi động đúng.
4. Filter/Servlet mappings được đăng ký và xử lý request đúng.
5. JNDI DataSource thực sự mượn Connection thành công.
6. TLS hostname/certificate chain/SNI handshake đúng từ client.
7. JVM còn đủ memory/threads và uptime ổn định sau startup.
8. Application readiness được đáp ứng.

Một test hợp lý là **configtest PASS + startup sandbox PASS + health/contract tests PASS**, không phải chỉ configtest PASS.

### 7.4. Nhìn cả warnings, không chỉ exit code

Những tình huống XML syntax đúng nhưng ý nghĩa sai:

- Attribute của một Tomcat component bị viết nhầm, bị bỏ qua hoặc dùng default.
- Custom Valve/Realm class không có trong effective classpath.
- Connector tham chiếu Executor sai name.
- Context descriptor được đặt nhầm Host.
- TLS keystore alias không khớp certificate.
- Host/Context WAR collision.

Tùy lỗi và thời điểm khởi tạo, có thể xuất hiện warning/error trong log, hoặc chỉ lỗi khi startup. Vì vậy pipeline nên kiểm tra known-dangerous messages trong output và có bước live smoke. Không viết quy tắc grep mọi từ WARNING là build fail vì một số warnings đã biết có thể không liên quan; cần allowlist/denylist có giải trình.

### 7.5. Chỉ sửa trong staging trước khi test

Không sửa server.xml production, chạy configtest rồi coi như có thể restart bất kỳ lúc nào. Configtest phải sử dụng bản cấu hình được sinh/tập hợp đầy đủ như deploy thật, có secrets được cấp an toàn và nằm trong sandbox/test BASE.

Tránh chạy configtest song song với test startup nếu cả hai vô tình viết chung logs/work/temp hoặc dùng cùng service files trong một CATALINA_BASE không được cách ly.

### 7.6. Ví dụ một negative test

Trong **bản sao cấu hình staging**, đổi một XML tag thành không well-formed; chạy configtest:

~~~text
Expected:
  EXIT != 0 hoặc log cho thấy parsing/startup failure được test harness đánh dấu FAIL
  Không có production config nào bị thay đổi
  Bản sao được khôi phục sau bài test
~~~

Negative test phải có oracles độc lập và cleanup. Không cố làm hỏng server.xml của node đang phục vụ traffic thật để “xem configtest có bắt được không”.

## 8. Vòng đời khởi động Tomcat và các điểm kiểm thử

Một mô hình rút gọn của quá trình start:

~~~mermaid
flowchart TD
    A["Scripts/service manager launch JVM"]
    B["Bootstrap + Catalina classloader setup"]
    C["Parse server.xml: Digester tạo Server/Service/Connector..."]
    D["Catalina.load(): initialize server components"]
    E["Server.start(): Engine/Host/Connector lifecycle"]
    F["Host deploy webapps: Contexts và WAR init"]
    G["Servlet initializer/listener/filter setup"]
    H["Connector xử lý HTTP request thật"]
    I["Readiness và traffic qua LB"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

Thứ tự chính xác của connector bind, context deployment và log messages có thể khác theo lifecycle component, Tomcat version, Host setup và concurrency; sơ đồ trên là **đường kiểm tra logic**, không phải một trace events bảo đảm hoàn toàn tuần tự.

### 8.1. Kiểm tra launcher thực

Có ít nhất bốn cách khởi chạy:

- Shell scripts: catalina.sh run/start, startup.sh.
- systemd/init wrapper, có thể dùng catalina.sh hoặc gọi java trực tiếp.
- Windows Service wrapper/Procrun.
- Container entrypoint/Kubernetes workload.

Các phương án dùng env/working directory, stdout/stderr, restart policy và shutdown behavior khác nhau. Chọn lệnh test trùng cách launch production để tránh bỏ sót vấn đề đặc thù của service manager.

### 8.2. JVM process tồn tại nhưng chưa ready

Một lệnh như:

~~~sh
pgrep -f org.apache.catalina.startup.Bootstrap
~~~

có thể tìm PID có chứa Bootstrap trong command line, nhưng không phải lúc nào cũng đúng với service wrapper hoặc embedded Tomcat; chỉ dùng như một manh mối. Kể cả process đang chạy cũng chưa chứng minh HTTP Connector đã listen.

### 8.3. Connector đã bind nhưng WAR lỗi

Tomcat cho phép một Context khởi động thất bại trong khi server/Connector vẫn chạy và Context khác vẫn phục vụ HTTP. Log startup tổng quát có thể ghi một số “Server startup in ... milliseconds”, nhưng WAR /orders có thể fail và client thấy 404/503.

CI nên xác minh **danh sách Context dự kiến** và từng ứng dụng, không chỉ một request tới ROOT hoặc Tomcat default page.

### 8.4. WAR đã deployed nhưng application chưa ready

Ví dụ ServletContextListener tạo background migration, warm cache hoặc DB pool được khởi tạo lười; deployment complete không đồng nghĩa tất cả side effects đã xong.

Với ứng dụng có external dependencies, readiness contract cần kiểm tra các tài nguyên thiết yếu theo mức chấp nhận của hệ thống, tránh khiến mọi liveness checks đồng thời query database và làm sự cố nặng thêm.

### 8.5. Lỗi ở một lớp có thể biểu hiện tại lớp khác

| Lỗi thực | Dấu hiệu người dùng thấy | Bước test tìm ra |
|---|---|---|
| Java runtime thiếu API hoặc class file version | 503/404 sau deploy | Service startup log/classloading |
| Cổng 8080 bị chiếm | Connection refused/proxy 502 | Bind check + Catalina log |
| TLS certificate sai hostname | Browser certificate warning | TLS handshake/client hostname verification |
| Filter init fail | Context unavailable | WAR startup/Filter logs |
| JNDI Resource không có | HTTP 500 tại endpoint dùng DB | JNDI smoke/borrow test |
| Reverse proxy rewrite sai path | HTTP 404 dù app hoạt động nội bộ | End-to-end qua proxy |
| LB không đánh dấu readiness | Traffic gửi tới node chưa ready | LB readiness/config test |

## 9. Cách khởi động test instance có kiểm soát

### 9.1. Dùng catalina.sh run trong terminal foreground

Với sandbox độc lập:

~~~sh
export CATALINA_HOME=/opt/tomcat-10.1
export CATALINA_BASE=/srv/tomcat/test-instance
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Chế độ foreground giúp nhìn startup output và dừng process theo session. Không chọn CATALINA_BASE của production hoặc port đang phục vụ người dùng. Khi cần chạy CI không tương tác, dùng service/container harness có quản lý process, timeout và cleanup.

### 9.2. startup.sh không có nghĩa startup đã hoàn tất

startup.sh thường kích hoạt lệnh khởi động nền và trả control về shell. Exit code của shell script có thể chỉ nói quá trình launch đã được yêu cầu; nó không chứng minh Connector lắng nghe và WAR ready.

Sau launcher cần các điều kiện độc lập:

~~~text
Process còn sống sau startup grace period
Expected bind address/port có listener
HTTP/HTTPS request kết nối và trả status phù hợp
Context/WAR startup không có fatal error
Readiness contract đạt
~~~

### 9.3. Test riêng CATALINA_BASE

Để không va chạm, tạo test instance có conf/logs/temp/work/webapps riêng, cổng riêng và không ghi vào shared production files. Không dùng một Tomcat production BASE rồi đổi port tạm thời trong cùng server.xml.

### 9.4. Một startup pass cần có timeout

Tùy WAR và migration, một ứng dụng có thể khởi động trong 5 giây hoặc lâu hơn. Pipeline nên có startup deadline được chọn theo baseline và percentile, kết hợp log + readiness. Nếu vượt deadline, đánh dấu FAIL hoặc cần triage; không chờ vô hạn.

Deadline quá ngắn làm test flaky, quá dài che lỗi treo. Nên thu duration theo phiên bản WAR và theo dõi regression.

### 9.5. Stop/cleanup là một phần của test

Sau smoke test cần:

- Gửi shutdown/drain theo cách container được vận hành.
- Xác minh cổng được giải phóng và process kết thúc.
- Kiểm tra stdout/logs cho vấn đề unclosed resources.
- Xóa test artifact và temporary files theo chính sách.
- Không kill nhầm Tomcat instance khác chỉ vì trùng tên java.

Với CI container, cleanup bằng orchestration; với VM, ghi PID từ process được test harness sở hữu và sử dụng systemd/service manager tương ứng.

## 10. Kiểm tra port bind, network và Connector

Tomcat có thể chạy nhưng không nghe đúng địa chỉ hoặc port như mong đợi. Cần kiểm tra network endpoint thực, không chỉ nhìn server.xml.

### 10.1. Kiểm tra listener ở local host

Linux:

~~~sh
ss -lnt
curl --connect-timeout 2 --max-time 5 -i http://127.0.0.1:8080/
~~~

Windows:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
curl.exe --connect-timeout 2 --max-time 5 -i http://127.0.0.1:8080/
~~~

HTTP 404 ở ROOT không nhất thiết là startup thất bại nếu không có ROOT webapp. Cần kiểm tra đúng ứng dụng/path, ví dụ /orders/health thay vì chỉ /.

### 10.2. Bind address 127.0.0.1 khác 0.0.0.0

Connector có thể được cấu hình:

~~~xml
<Connector address="127.0.0.1" port="8080" protocol="HTTP/1.1" />
~~~

Khi đó loopback health request có thể PASS nhưng request từ reverse proxy trên host khác bị refused. Đây có thể là cấu hình **đúng** nếu proxy cùng host; nếu proxy cần truy cập qua mạng, phải chọn listening address và firewall policy theo kiến trúc.

Một Connector bind trên 0.0.0.0 nghĩa là nó có thể nghe trên mọi interface IPv4 khả dụng; cần kiểm soát network exposure, không mặc định “mọi interface” là lựa chọn an toàn.

### 10.3. Kiểm thử nhiều Connectors

Một Server có thể có HTTP 8080, HTTPS 8443 và AJP 8009 (nếu sử dụng). Cần kiểm tra từng Connector theo protocol/địa chỉ/secret policy. Một Connector start thành công không bảo đảm Connector khác cũng chạy.

### 10.4. maxThreads, maxConnections, acceptCount

Các tham số này có ý nghĩa khác nhau:

- maxThreads hạn chế request-processing threads của internal Connector pool.
- maxConnections điều khiển concurrent connections do connector chấp nhận/xử lý theo implementation.
- acceptCount liên quan tới backlog khi connector không còn capacity, còn chịu OS constraints.
- Khi Connector dùng shared Executor, maxThreads ở Connector có thể không còn là giới hạn có hiệu lực; cần kiểm tra Executor thực.

Startup smoke không thể chứng minh throughput/queuing ở tải lớn. Dùng staging load test, JMX metrics (currentThreadsBusy, requestCount, errors) và proxy timings để kiểm tra capacity sau khi đã xác nhận startup.

### 10.5. HTTP status không phải một quy tắc duy nhất

Các assertions theo contract:

| Endpoint | Expected result | Giải thích |
|---|---|---|
| /orders/health/live | HTTP 200 khi app sống | Không yêu cầu mọi dependency bên ngoài |
| /orders/health/ready | HTTP 200 khi đủ điều kiện nhận traffic | 503 khi chưa ready tùy contract |
| /orders/nonexistent | 404 | Đảm bảo routing/Context hoạt động |
| /manager/html không được cấp quyền | 401/403 hoặc không có route | Không vô tình public quản trị |
| /orders/WEB-INF/web.xml | Không được trả nội dung file | Đúng security boundary Servlet |

Điều quan trọng là chọn chính xác URL/cơ chế của app; Tomcat không tự có các endpoint /orders/health/live/ready nêu trên.

### 10.6. Readiness với Host header và virtual hosts

Nếu Engine có nhiều Host theo tên, request IP/localhost không gửi Host tương ứng có thể đi tới defaultHost thay vì webapp bạn muốn kiểm tra.

Ví dụ với host nội bộ:

~~~sh
curl --resolve orders.example.internal:8080:127.0.0.1 \
     -i http://orders.example.internal:8080/orders/health/ready
~~~

Ví dụ này giúp kiểm tra routing dựa trên Host đến cùng TCP endpoint; không thay cho DNS/proxy test cuối cùng. Tránh đặt Host header được client không tin cậy cung cấp vào quyết định authorization.

## 11. Kiểm thử TLS/HTTPS: không chỉ “cổng mở”

Với HTTPS, TCP connect chỉ là một bước. Client còn cần negotiation TLS, certificate chain hợp lệ, hostname matching, key/keystore, giao thức/cipher, SNI và có thể client certificate/mTLS.

### 11.1. Cấu hình mẫu TLS trên Tomcat 10.1

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/https.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_MANAGED_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Đây là ví dụ cấu trúc, không phải hướng dẫn hardcode password production. Với Tomcat sử dụng JSSE/OpenSSL implementations, thuộc tính TLS có thể thay đổi theo kiểu cấu hình và keystore; chọn theo tài liệu 10.1 tại bản đang chạy và dùng secret provider được kiểm soát.

### 11.2. Kiểm tra keystore trước khi startup

~~~sh
keytool -list -v -storetype PKCS12 \
        -keystore /srv/tomcat/test-instance/conf/https.p12
~~~

Command có thể hỏi mật khẩu theo kênh tương tác thay vì đưa mật khẩu lên command line. Trong CI, dùng secret injection và hạn chế log; không echo password. Kiểm tra alias, private key entry, validity dates và certificate chain phù hợp SNI hostname.

### 11.3. Kiểm tra handshake, SNI và hostname từ client

Với môi trường staging:

~~~sh
openssl s_client -connect 127.0.0.1:8443 \
        -servername orders.example.internal \
        -verify_hostname orders.example.internal
~~~

Lệnh s_client hữu ích để xem certificate được server trả và chuỗi TLS negotiation. Nhưng việc một handshake có thể hoàn tất **không tự đảm bảo** toàn bộ policy chain/hostname đã được thực thi đúng trong mọi phiên bản/cú pháp openssl; cần xem verify return code, thiết lập trust anchors và dùng một HTTPS client kiểm tra certificate thực.

Ví dụ với CA nội bộ đã được phê duyệt:

~~~sh
curl --cacert /secure/ca/staging-ca.pem \
     --resolve orders.example.internal:8443:127.0.0.1 \
     -i https://orders.example.internal:8443/orders/health/ready
~~~

Không dùng curl -k/--insecure làm một bài test TLS PASS: tùy chọn ấy bỏ qua verification và có thể che expired, wrong-host hoặc untrusted certificate.

### 11.4. Các tình huống cần test

| Tình huống | Expected outcome |
|---|---|
| Certificate đúng hostname, chain trusted, còn hạn | HTTPS thành công |
| Certificate sai hostname | Client có verify phải reject |
| Certificate expired | Client reject theo trust policy |
| Keystore không tồn tại/không đọc được | Connector init/start fail, có diagnostics |
| Keystore password sai | Init certificate/key fail, không silently fallback |
| Alias sai hoặc không có private key | Không phục vụ cert đúng; startup/handshake error |
| SNI hostname A và B | Mỗi tên dùng certificate được cấu hình phù hợp |
| HTTP/2 được bật có chủ đích | Client negotiate ALPN h2 nếu server/proxy hỗ trợ |
| TLS protocol quá cũ bị cấm | Handshake bị từ chối |

Các phép thử negative TLS phải được tổ chức trên staging hoặc client giả lập, không thay thế/cố ý làm hỏng production keystore.

### 11.5. TLS termination ở reverse proxy

Nếu browser dùng HTTPS tới load balancer nhưng balancer gọi Tomcat HTTP 8080, hai vùng kiểm tra riêng:

~~~mermaid
flowchart LR
    B["Client HTTPS"]
    P["LB/Ingress TLS certificate"]
    T["Tomcat HTTP 8080"]
    A["WAR"]
    B -->|"TLS + hostname verification"| P
    P -->|"HTTP nội bộ đã kiểm soát"| T
    T --> A
~~~

Hãy test cả certificate ở proxy và các forwarded headers/secure cookie/redirect URLs mà app nhìn thấy. Không bắt Tomcat tự phục vụ HTTPS trên 8443 chỉ vì client endpoint ngoài là 443.

### 11.6. Đừng bỏ qua mTLS

Nếu Tomcat hoặc proxy yêu cầu client certificate:

- Positive: trusted client certificate có quyền được chấp nhận.
- Negative: không có cert, hết hạn hoặc không trusted thì bị từ chối.
- Chứng minh identity/authentication mapping đúng; chứng thư hợp lệ chưa tự có quyền admin.
- Không export private key ra log/ticket để debug.

## 12. Kiểm thử AJP và reverse proxy boundary

AJP là giao thức dành cho kết nối proxy-to-Tomcat ở một số deployment, không phải HTTP. Không dùng curl HTTP để “ping” trực tiếp port AJP rồi kết luận AJP fail.

### 12.1. Những điều cần kiểm tra

1. Connector AJP được bật **chỉ khi có nhu cầu** và có địa chỉ bind phù hợp.
2. secretRequired và secret được cấu hình phù hợp với Tomcat 10.1, trừ một kiến trúc đã chứng minh safe alternative.
3. Chỉ trusted proxy có quyền TCP tới cổng AJP; không expose ra Internet.
4. Proxy thực truyền đúng secret và request attributes đã được allowlist.
5. Host/context mapping và client IP/trusted headers đi đúng.
6. Khi proxy fail hoặc secret mismatch, các requests bị reject thay vì bypass.

### 12.2. Ví dụ cấu hình AJP mang tính khái niệm

~~~xml
<Connector port="8009"
           protocol="AJP/1.3"
           address="127.0.0.1"
           secretRequired="true"
           secret="REPLACE_WITH_SECURE_SHARED_SECRET" />
~~~

Ví dụ này chỉ hợp lý khi proxy và Tomcat ở cùng host hoặc cùng network namespace. Nếu proxy ở host khác, 127.0.0.1 không truy cập được từ proxy ấy. Không thay bằng 0.0.0.0 chỉ để tránh lỗi mà không thiết lập firewall/ACL và trust boundary.

### 12.3. Kiểm tra từ đường proxy thật

Test một HTTP request vào proxy endpoint, xác minh status, Host, context path, secure cookies và remote user policy. Quan sát Tomcat AJP Connector logs/request metrics. Không lấy việc port 8009 LISTEN làm bằng chứng secret/auth policy đúng.

### 12.4. Negative security test

Trên môi trường sandbox, cấu hình proxy gửi wrong secret hoặc nguồn không được allowlist; request phải bị reject theo policy. Không cố probing một AJP public server không thuộc quyền quản lý. Không lưu shared secret trong ví dụ/CI stdout.

## 13. Kiểm thử Host, Context và deployment WAR

Tomcat có cấu trúc Server → Service → Engine → Host → Context. Một WAR có thể load vào một Host khác, có Context path khác, hoặc bị descriptor override.

### 13.1. Mapping theo filename

| Artifact mẫu | Context path thường được tạo khi auto-deploy |
|---|---|
| ROOT.war | / (root context) |
| orders.war | /orders |
| orders#api.war | /orders/api |
| orders##v2.war | /orders với version v2 trong parallel deployment |

Tên version path và naming conventions chịu Tomcat deployment rules; khi Host dùng external context descriptors, mapping có thể được xác định từ descriptor, không chỉ WAR filename.

### 13.2. Test context path bằng endpoint thật

Giả sử WAR orders.war định nghĩa GET /health:

~~~sh
curl --fail-with-body --max-time 5 \
     http://127.0.0.1:8080/orders/health
~~~

--fail-with-body yêu cầu curl tương đối mới; nếu toolchain CI cũ, sử dụng -f kết hợp assertions phù hợp. Một response 404 từ /health nhưng 200 từ /orders/health có thể đơn giản là thiếu Context prefix.

### 13.3. Host defaultHost và virtual-host request

Nếu Engine defaultHost là localhost còn Host cho orders.example.internal có một WAR riêng, request tới 127.0.0.1 có thể không đến đúng Host. Dùng curl --resolve như mục 10 để test Host routing, rồi kiểm tra cấu hình ở proxy.

### 13.4. Context descriptor conflict

Tomcat có thể load Context từ:

~~~text
conf/Catalina/localhost/orders.xml
webapps/orders.war
WEB-INF/web.xml
META-INF/context.xml bên trong WAR (nếu Host policy cho phép)
~~~

Điểm quan trọng là **thứ tự ưu tiên và vai trò khác nhau**: web.xml mô tả ứng dụng Servlet, còn Context descriptor mô tả tài nguyên/container Context. Không viết cùng Context path ở nhiều chỗ trái nhau và mặc định Tomcat sẽ chọn một bản theo ý developer.

### 13.5. webapps default apps không phải test cho orders

Một Tomcat distribution có thể có ROOT/docs/examples/manager/host-manager ở các mức mặc định khác nhau. Trả 200 từ trang Tomcat default hoặc 404 vì ROOT không có là tín hiệu không đủ để biết orders.war đã chạy. Test đúng Context và kiểm tra application startup.

### 13.6. Kiểm tra classloader và library scopes

Với Tomcat 10.1, WAR dùng Jakarta Servlet APIs. Một WAR legacy dùng javax.servlet.* của Tomcat 9 có thể fail. Kiểm tra:

- JDK bytecode target.
- WEB-INF/classes và WEB-INF/lib có application libraries đầy đủ.
- Không lẫn Servlet container implementation incompatible trong WEB-INF/lib.
- JNDI JDBC driver nằm trong classloader do factory quản lý.
- Các ServletContainerInitializer/filters và annotations đã được scan.

Một lỗi ClassNotFoundException có thể xuất hiện sau khi Context được deploy về mặt file nhưng trước khi servlet được phục vụ. Xem root cause, đừng chỉ nhìn HTTP 404.

### 13.7. Auto-deploy không phải một guarantee

Nếu Host có autoDeploy=false/deployOnStartup=false, copy WAR vào appBase không tự tạo Context. Mô hình production có thể dùng Manager text API, external Context descriptors, orchestration hoặc restart có kiểm soát.

Test đường deploy **thực được chọn** và quyền của user thực hiện. Không bật autoDeploy chỉ để một smoke test PASS nếu production policy cấm.

### 13.8. Khởi động nhiều WAR có tác động lẫn nhau

Một WAR có ServletContextListener hỏng có thể không chạy nhưng những Context khác vẫn hoạt động. Ngược lại, một WAR start tạo memory/threads quá nhiều có thể ảnh hưởng toàn JVM.

Cần có expected context inventory và acceptance gate per-app. Khi deploy nhiều WAR cùng JVM, kiểm tra log theo Context name, không gom một dòng ERROR của app A thành lỗi của app B hoặc bỏ qua app A fail vì app B trả 200.

## 14. Servlet, Filter, Listener và session smoke tests

Sau khi WAR được deploy, kiểm thử ở tầng Servlet specification:

### 14.1. Servlet mapping đúng

Một endpoint có thể trả 404 vì:

- Context path/Host sai.
- Servlet URL pattern không match.
- Annotation scanning bị disable.
- Spring DispatcherServlet chưa được đăng ký.
- Security filter chuyển hướng/deny.
- Controller được scan thiếu package.

So log startup và hành vi của đúng request path. Không sửa Connector port để chữa một URL pattern sai.

### 14.2. Filter chain và authentication

Test:

~~~text
GET /orders/public/health       -> allowed theo policy
GET /orders/account            -> 401/redirect nếu chưa login
GET /orders/admin              -> 403 với account không đủ role
POST /orders/checkout          -> CSRF validation theo thiết kế
~~~

Đây là expected statuses minh họa; một ứng dụng OAuth2 có thể dùng redirect thay 401. Mục đích là kiểm tra enforcement và không có double registration của filters khi chuyển WAR.

### 14.3. Session creation/invalidation

Test session rotation sau login, cookie flags Secure/HttpOnly/SameSite, maxInactiveInterval/expiration, logout invalidation và behavior sau node restart. Nếu chạy nhiều Tomcat nodes, local sessions không tự chia sẻ; phải test stickiness, clustering hoặc external session store theo kiến trúc đã chọn.

### 14.4. Servlet async

Một endpoint dùng AsyncContext.startAsync có thể trả HTTP response muộn sau khi request thread đã được trả về pool. Kiểm thử timeout, error dispatch, client disconnect, response completion và cleanup. Đừng coi thread-return là request đã hoàn tất.

### 14.5. WAR startup hooks

ServletContextListener, framework initialization, migrations/schedulers có thể chạy khi Context startup, gây chậm hoặc fail. Test startup duration, retry policies và idempotency khi redeploy. Một @Scheduled job trong hai nodes có thể chạy hai lần dù từng Context chỉ start một lần.

### 14.6. Static/WEB-INF security

Test:

~~~text
/orders/static/app.css                 -> 200 nếu resource tồn tại/public
/orders/WEB-INF/web.xml                -> không trả nội dung file
/orders/WEB-INF/classes/...            -> không public
/orders/META-INF/...                    -> không public theo Servlet rules
~~~

Không tạo test server bằng cách tạm chuyển files bí mật khỏi WEB-INF ra static directory rồi “sau đó sẽ đưa lại”; có thể bị commit/deploy nhầm.

## 15. JNDI DataSource và external dependencies

Tomcat có thể start Connector và Context nhưng ứng dụng chỉ thực sự chạm JNDI DataSource lúc request đầu tiên.

### 15.1. Resource ở Context

Ví dụ:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="svc_orders"
              password="REPLACE_WITH_MANAGED_SECRET"
              maxTotal="20"
              maxWaitMillis="3000" />
</Context>
~~~

Đây là một cấu trúc Tomcat DataSource minh họa. Không đặt secrets thật trong repository, output command hoặc documents công khai. Nếu dùng factory pool khác, các thuộc tính cần đúng implementation.

### 15.2. Ba mức kiểm tra khác nhau

| Mức | Phép thử | Chứng minh |
|---|---|---|
| JNDI binding tồn tại | Lookup java:comp/env/jdbc/OrdersDB | Resource name/factory đăng ký được |
| Borrow Connection | dataSource.getConnection() | Pool có thể kết nối DB trong thời điểm test |
| SQL nghiệp vụ | SELECT 1 hoặc query app-safe trong transaction | Connection/query semantics và DB permission |

Không chạy một câu query có side effects trên production chỉ để kiểm tra connectivity. SELECT 1 cũng chỉ chứng minh kết nối/query đơn giản, chưa chứng minh migrations/schema/business permissions đúng.

### 15.3. Global ResourceLink

Nếu resource đặt trong GlobalNamingResources, mỗi webapp muốn dùng phải có ResourceLink phù hợp:

~~~xml
<Context>
    <ResourceLink name="jdbc/OrdersDB"
                  global="jdbc/GlobalOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

NameNotFoundException gợi ý local binding/Context descriptor sai; SQLException khi getConnection gợi ý pool/driver/auth/network/DB. Hai loại lỗi cần cách điều tra khác nhau.

### 15.4. Database down có làm fail startup không?

Không phải luôn luôn. Một DataSource có thể được khởi tạo lười và chỉ thất bại khi mượn Connection. Tương tự, framework migrations có thể làm fail-fast startup nếu bắt buộc DB sẵn sàng. Phải định nghĩa readiness policy theo app, không xem một chiến lược là mặc định cho mọi WAR.

### 15.5. Những dependencies cần test theo phạm vi

- Redis/session store nếu auth cần state bên ngoài.
- Message broker hoặc JNDI JMS resources nếu app dùng.
- DNS/TLS của remote HTTP service.
- Filesystem/mount/bucket permissions cho upload.
- Certificate/private key secrets.
- Configuration server hoặc service discovery.

Không bắt mọi liveness probe ping toàn bộ hệ thống phân tán ở mỗi giây: có thể tạo thác lỗi và làm vấn đề dependency nặng hơn.

## 16. Logs là bằng chứng khởi động, không phải chỉ để đọc sau sự cố

Tomcat dùng hệ thống logging JULI và có thể chuyển logs tới files, stdout, systemd journal hoặc container log aggregation tùy launcher. Webapp có thể dùng SLF4J/Logback/Log4j2 riêng.

### 16.1. Nguồn logs thường thấy

~~~text
CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
CATALINA_BASE/logs/localhost.YYYY-MM-DD.log
CATALINA_BASE/logs/localhost_access_log.YYYY-MM-DD.txt
stdout/stderr: catalina.out, journald hoặc container logs theo setup
application-specific log destination
~~~

File names và patterns phụ thuộc conf/logging.properties và AccessLogValve; không assume mọi Tomcat luôn có catalina.out hoặc localhost_access_log. Đọc service manager logging configuration để tìm output thực.

### 16.2. Startup logs cần quan tâm

- Java/Tomcat version, CATALINA_BASE và startup environment.
- Catalina.load và Server/Service initialization.
- ProtocolHandler init/start cho từng Connector.
- HostConfig deploy Context và WAR.
- ServletContextListener/framework ApplicationContext startup.
- Lỗi JSP scanning, classloading hoặc listener/filter registration.
- Keystore/SSLContext initialization, AJP secret/Connector config.
- JNDI Resource factory và DataSource initialization theo thời điểm.

Không suy “không có ERROR trong stdout” là thành công khi JULI ghi lỗi sang một file khác hoặc logging config thất bại.

### 16.3. Phân loại các lỗi trong startup log

| Marker | Diễn giải cần xem |
|---|---|
| SEVERE/Error starting child | Một Context/Host/Service có thể startup fail |
| LifecycleException | Một lifecycle component không init/start được |
| BindException | Port/address đã bị sử dụng hoặc bind bị cấm |
| ClassNotFoundException/NoClassDefFoundError | Library missing, classloader/JDK/namespace conflict |
| UnsupportedClassVersionError | WAR/JAR compiled cho Java mới hơn runtime |
| NamingException/NameNotFoundException | JNDI Resource name/link/factory mismatch |
| SSLHandshakeException/UnrecoverableKeyException | TLS key/truststore/alias/permissions |
| IllegalArgumentException khi parse config | Invalid attribute/value hoặc property substitution |
| JDBC SQLException | DB auth/network/pool/query layer, không nhất thiết JNDI name |

Một error log không tự chứng minh mọi WAR fail; phải xác định component/context/connector đích và liệu request vẫn hoạt động hay không.

### 16.4. Không parse logs bằng một regex duy nhất

Tomcat log formats và text có thể đổi theo phiên bản/locale. CI có thể dùng assertions dựa vào known exceptions và effective expected behavior, nhưng nên lấy **HTTP probe thành công** và **context inventory** làm test oracle chính thay vì yêu cầu một câu “Server startup in ...” xuất hiện chính xác.

### 16.5. Xác nhận AccessLogValve thực ghi

Nếu thiết kế cần access logs, hãy gửi một test request và xác minh có record với method/path/status/duration theo format được phê duyệt. Không tự ghi Authorization/Cookie/token/PII vào access log. Nếu log aggregator chưa thu được bản ghi, app vẫn có thể chạy nhưng observability chưa đạt readiness vận hành.

### 16.6. Startup log privacy

Startup exceptions có thể chứa JDBC URLs, JNDI names, stack traces hoặc file paths; test framework nên lưu excerpt đã làm sạch, có retention/access control. Không xuất toàn bộ JVM options khi chúng chứa secrets trong command line.

## 17. Kiểm thử với systemd trên Linux

Trong production Linux, Tomcat thường chạy với service account và systemd unit. Test chạy từ một developer shell chưa đủ vì systemd có environment, working directory, permissions và limits khác.

### 17.1. Kiểm tra service health và logs

Ví dụ cho unit tên tomcat-orders.service:

~~~sh
systemctl status tomcat-orders.service
systemctl is-active tomcat-orders.service
journalctl -u tomcat-orders.service --since "15 minutes ago" --no-pager
~~~

Tên unit, privileges và journald permissions tùy môi trường. Không dùng systemctl restart trên production chỉ để thử khi chưa có change window/authorization.

### 17.2. Những thuộc tính unit cần xác minh

| Unit setting | Tác động nếu sai |
|---|---|
| User/Group | Không đọc cert/conf hoặc không ghi work/logs |
| Environment/EnvironmentFile | JVM opts, CATALINA_BASE, secrets và paths không đúng |
| ExecStart | Gọi nhầm CATALINA_HOME hoặc script không tồn tại |
| WorkingDirectory | Relative config paths không đúng |
| Type | systemd hiểu readiness/process lifecycle sai |
| Restart/RestartSec | Crash loop hoặc thậm chí restart quá nhanh che lỗi |
| TimeoutStartSec/TimeoutStopSec | Kill process đang initialize/deploy hoặc không cleanup |
| LimitNOFILE/TasksMax/MemoryMax | Resource exhaustion dưới tải |
| ProtectSystem/ReadWritePaths | Không ghi temp/work/logs nếu sandbox restrictions quá chặt |

Không áp đặt Type=forking hoặc simple mà không biết launcher dùng foreground hay forking. Nếu service wrapper tự fork mà unit không theo dõi PID chính xác, systemd có thể báo active sai hoặc không kill đúng child process.

### 17.3. Restart policy không thay readiness

systemd có thể báo active khi Java process tồn tại. Nếu Connector bind thành công nhưng WAR fail, service vẫn có thể ở trạng thái active. Cần readiness probe ở tầng ứng dụng và LB admission policy bên ngoài trạng thái systemd.

### 17.4. Startup timeout

Nếu một WAR mất vài phút để migrate hoặc warm cache, TimeoutStartSec có thể hết trước khi app ready hoặc ngược lại service type báo startup complete quá sớm. Test với startup duration thực, chọn timeout hợp lý và loại bỏ work không cần thiết khỏi critical startup path khi có thể.

### 17.5. Systemd cleanup

Kiểm tra ứng dụng có stop hooks, Executor shutdown và DB pool cleanup; sau systemctl stop ở sandbox, port được giải phóng và process không còn worker orphan. Không khẳng định clean shutdown chỉ vì systemd command trả exit code 0; xem logs/process.

## 18. Windows Service và catalina.bat khác nhau

Tomcat trên Windows có thể chạy dưới service wrapper (Procrun), không đi qua cùng logic startup environment của catalina.bat được gọi thủ công.

### 18.1. Kiểm tra service configuration

~~~powershell
Get-Service -Name 'TomcatOrders'
sc.exe qc TomcatOrders
~~~

Tên service chỉ là ví dụ. Trên Windows, sc.exe là binary hệ điều hành; trong PowerShell, tránh gọi sc vì có thể là alias Set-Content.

### 18.2. Kiểm tra JVM options của Windows Service

Đừng mặc định CATALINA_OPTS trong setenv.bat đã được Windows Service wrapper sử dụng. Xem cấu hình service/procrun JVM tab hoặc command line/process options thực bằng công cụ được phép. Một Windows Service có thể cấu hình Jvm, JvmOptions, Startup/Shutdown Class, WorkingPath riêng.

### 18.3. Test file permission/keystore

Service chạy bằng LocalService/NetworkService hoặc domain service account có quyền khác terminal của administrator. Một key trong Windows certificate store hoặc file PKCS12/JKS có thể đọc được từ terminal nhưng không đọc được bởi service account. Thử startup bằng service identity thực, xác nhận quyền private key.

### 18.4. Windows paths có space và escape

Ví dụ đường dẫn:

~~~text
C:\Program Files\Apache Software Foundation\Tomcat 10.1
C:\tomcat\instances\orders
~~~

Yêu cầu quoting phù hợp trong service config và scripts. Một biến môi trường có dấu backslash hoặc space không phải lý do tự ý chuyển secrets sang một directory public để giảm lỗi permissions.

### 18.5. Kiểm tra shutdown/restart

Chỉ dùng service manager trên sandbox đã được phép:

~~~powershell
Stop-Service -Name 'TomcatOrders'
Start-Service -Name 'TomcatOrders'
~~~

Đây là lệnh mô tả test, không thực thi trên service đang phục vụ traffic. Sau restart, kiểm tra đúng PID/JVM, ports, HTTPS, WAR readiness và log files.

## 19. Docker/Kubernetes: startup test trong môi trường điều phối

Một container image có thể chứa đúng WAR và Tomcat version nhưng fail khi chạy với security context, volume mounts, environment và resource limits của cluster.

### 19.1. Không chỉ test docker build

~~~text
Image build success
    != Container starts
    != Tomcat Connector ready
    != WAR healthy
    != Kubernetes Service endpoint healthy
~~~

Build đảm bảo layer/artifact tạo thành công; cần run/deploy test.

### 19.2. File paths và non-root user

Image có thể dùng:

~~~text
/usr/local/tomcat/
  conf/
  webapps/
  logs/
  temp/
  work/
~~~

Đây là cấu trúc phổ biến của một số image Tomcat nhưng không phải chuẩn bất biến. Khi chuyển sang runAsNonRoot, cần kiểm tra ownership và write permissions ở logs/temp/work/webapps theo Host deploy policy.

Đừng test image bằng root rồi deploy production bằng non-root mà không chạy test với user/securityContext tương đương.

### 19.3. Kubernetes probes

Ví dụ ý tưởng:

~~~yaml
startupProbe:
  httpGet:
    path: /orders/health/startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /orders/health/ready
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /orders/health/live
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
~~~

Các URLs **không tồn tại mặc định** trong Tomcat; app phải triển khai chúng hoặc cấu hình health endpoint phù hợp. Ngưỡng thời gian chỉ để minh họa, phải lấy từ startup distribution và application SLO.

### 19.4. Không dùng readiness == liveness bằng mọi giá

Nếu DB ngừng hoạt động, readiness có thể trở thành false để tránh gửi requests mới tới node không phục vụ được. Nhưng nếu liveness cũng fail vì DB ngoài, Kubernetes có thể restart liên tục tất cả Tomcat pods khi DB outage, làm mất logs/in-flight work mà không sửa dependency.

Liveness nên phản ánh tình huống process bị kẹt không thể tự phục hồi; readiness phản ánh ability to serve. Startup probe bảo vệ app trong giai đoạn warm-up.

### 19.5. Graceful shutdown

Khi pod bị terminate, readiness/drain, SIGTERM và terminationGracePeriodSeconds phải đủ cho in-flight requests hoàn tất trong giới hạn an toàn, Servlet listeners và connection pools cleanup. Nếu grace period quá ngắn, pod bị SIGKILL trước khi WAR shutdown, có thể mất session in-memory và request state.

### 19.6. Version và artifact identity

Pin Tomcat image digest và JDK version, xác nhận WAR checksum được deploy. Khi image thay version tự động theo floating tag, configtest của CI có thể chạy trên một image khác với production. Gắn build metadata trong deployment logs/metrics để xác minh consistency.

### 19.7. Observability container

Log stdout/stderr có thể được thu trực tiếp bởi cluster logging; Tomcat JULI cũng có thể ghi file không được ship. Trong test, gửi một request và xác nhận startup/access/error logs tới đúng hệ thống thu thập, không cần bật debug logs chứa secrets.

## 20. Kiểm thử giới hạn tài nguyên và ổn định sau startup

Một process Tomcat có thể startup đúng ở tải thấp nhưng sụp khi traffic tăng. Sau smoke test nên có bài thử capacity baseline trên staging.

### 20.1. Những nguồn tài nguyên chính

| Resource | Mất cân bằng thường gặp | Quan sát |
|---|---|---|
| Heap | OutOfMemoryError: Java heap space, GC pressure | JMX/JFR/GC logs |
| Native memory | Direct buffers, metaspace, thread stacks | RSS/native memory/JVM diagnostics |
| Request workers | currentThreadsBusy gần limit | Tomcat ThreadPool/Executor metrics |
| TCP connections | maxConnections/backlog | Connector/OS/proxy metrics |
| JDBC pool | Active=max, waiters tăng | Pool/JNDI metrics |
| HTTP client pool | Acquire wait, socket timeout | HTTP client metrics/traces |
| File descriptors | Too many open files | OS limits/FD count |
| Disk | logs/work/temp đầy | Disk, fs permission/quotas |
| CPU/GC | startup warm-up hoặc hot paths | CPU profiling/JFR/GC logs |
| Threads/pids | unable to create native thread | Thread count, cgroup PID limits |

### 20.2. Warm-up khác steady state

JIT compilation, classloading, JSP compilation, Spring bean initialization, database pool warm-up và lazy caches có thể khiến request đầu tiên chậm. Đo startup readiness threshold và warm-up request riêng, tránh coi một request sau startup là p99 representative cho production.

### 20.3. Đừng tăng pool theo phản xạ

Nếu 200 request-processing threads đều chờ một JDBC pool 20 connections, tăng maxThreads lên 400 không làm database nhanh hơn. Dùng thread dumps, JDBC pool metrics và traces để xác định root cause. Startup/load test phải ghi cả error rate và saturation, không chỉ throughput.

### 20.4. Kiểm tra không rò rỉ sau restart/redeploy

Chạy một chu kỳ:

~~~text
Start Tomcat -> deploy WAR -> smoke
Undeploy/redeploy WAR -> smoke
Repeat vài lần -> so thread count/metaspace/heap
Stop Tomcat -> kiểm tra process/ports/resources release
~~~

Không yêu cầu số thread/heap chính xác bằng nhau sau từng lần (JVM JIT/GC/cache thay đổi), mà tìm xu hướng bất thường và Tomcat leak warnings. Một thread leak có thể chỉ xuất hiện sau nhiều lần redeploy.

### 20.5. Không biến performance test thành stress test production

Test resource limits cần sandbox/canary với request rate và data fixtures giới hạn. Không gây intentional OOM, exhaustion hoặc port saturation trên node production đang phục vụ khách hàng nếu chưa có một change/chaos plan được phê duyệt.

## 21. Tự động hóa preflight và startup smoke trong CI

Một test harness tốt có thể chạy nhiều lần, cho FAIL rõ ràng, giới hạn thời gian và không động vào instance không thuộc quyền sở hữu. Những script dưới đây là **mẫu học tập cho CATALINA_BASE sandbox**, không được copy chạy trên production chưa kiểm tra.

### 21.1. Thiết kế test harness an toàn

~~~text
Inputs:
  CATALINA_HOME, CATALINA_BASE sandbox, expected WAR Context
  expected HTTP URL, startup deadline

Actions:
  Verify paths and executable
  Catalina configtest -> assert success
  Start Tomcat test process
  Poll HTTP readiness with bounded retries
  Save sanitized logs and exit status
  Stop only process launched by the harness

Outputs:
  PASS/FAIL + duration, version, reason
  Logs có kiểm soát
~~~

Không tạo script kill mọi process có tên java hoặc delete toàn bộ thư mục /tmp/tomcat theo pattern. Test harness phải có identity của process/container nó sở hữu và isolation riêng.

### 21.2. Bash preflight với configtest

~~~sh
#!/usr/bin/env bash
set -euo pipefail

if [ -z "$CATALINA_HOME" ] || [ -z "$CATALINA_BASE" ]; then
    echo "CATALINA_HOME/CATALINA_BASE must not be empty" >&2
    exit 1
fi

test -x "$CATALINA_HOME/bin/catalina.sh"
test -f "$CATALINA_BASE/conf/server.xml"
test -d "$CATALINA_BASE/webapps"

echo "Running Tomcat configtest for test instance"
"$CATALINA_HOME/bin/catalina.sh" configtest
echo "CONFIGTEST_PASS"
~~~

Script trên **chỉ làm preflight**; nó không chứng minh port, WAR hay readiness. Với set -u, biến chưa khai báo sẽ làm script thất bại; điều kiện -z ở trên còn phát hiện biến được khai báo nhưng rỗng. Trong harness thực, cần kiểm tra resolved paths nằm trong staging workspace và user chạy đúng quyền. Không chạy script khi các biến trỏ tới production instance.

### 21.3. Ví dụ bounded readiness polling

Đoạn sau giả định Tomcat sandbox **đã được launch** bằng service/container harness khác; URL là endpoint readiness do ứng dụng tạo:

~~~sh
#!/usr/bin/env bash
set -euo pipefail

url="http://127.0.0.1:18080/orders/health/ready"
attempt=0
limit=30
ready=0

while [ "$attempt" -lt "$limit" ]; do
    attempt=$((attempt + 1))
    if curl --silent --show-error --fail \
            --connect-timeout 1 --max-time 3 \
            --output /dev/null "$url"; then
        ready=1
        break
    fi
    sleep 2
done

if [ "$ready" -ne 1 ]; then
    echo "READINESS_FAIL after $attempt attempts" >&2
    exit 1
fi

echo "READINESS_PASS"
~~~

Ở đây --fail coi HTTP 4xx/5xx là lỗi; kiểm thử phù hợp khi endpoint readiness trả 2xx chỉ khi ready. Nếu endpoint có contract cần đúng 200 và JSON body cụ thể, phải assert status/body/schema riêng, không chỉ curl exit code.

Đừng đưa Authorization Bearer token vào command line/CI logs chỉ để probe endpoint. Dùng một health endpoint chỉ accessible từ mạng quản trị phù hợp và không để lộ dữ liệu nhạy cảm.

### 21.4. Chú ý tổng deadline

30 attempts × (curl timeout tối đa 3s + sleep 2s) có thể kéo dài nhiều phút. Cần tính **total test deadline** cho CI/rollout, không chỉ max-time trên từng request. Với automation production, dùng deadline theo wall clock của test harness để tránh một process kẹt vô hạn.

### 21.5. Ví dụ PowerShell configtest + probe

~~~powershell
$ErrorActionPreference = 'Stop'
$homePath = $env:CATALINA_HOME
$basePath = $env:CATALINA_BASE

if ([string]::IsNullOrWhiteSpace($homePath) -or
    [string]::IsNullOrWhiteSpace($basePath)) {
    throw 'Missing CATALINA_HOME or CATALINA_BASE'
}

$scriptPath = Join-Path $homePath 'bin\catalina.bat'
if (-not (Test-Path -LiteralPath $scriptPath)) {
    throw 'Tomcat launcher not found'
}

& $scriptPath configtest
if ($LASTEXITCODE -ne 0) {
    throw 'CONFIGTEST_FAIL'
}

$url = 'http://127.0.0.1:18080/orders/health/ready'
$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $response = Invoke-WebRequest -Uri $url -TimeoutSec 3 -UseBasicParsing
        if ([int]$response.StatusCode -eq 200) {
            $healthy = $true
            break
        }
    } catch {
        # Chưa ready: thử lại trong khoảng thời gian bị giới hạn.
    }
    Start-Sleep -Seconds 2
}

if (-not $healthy) {
    throw 'READINESS_FAIL'
}

Write-Output 'READINESS_PASS'
~~~

Đây là sample dự kiến chạy bằng PowerShell 5.1+ trên Windows CI staging. Invoke-WebRequest/HTTP behavior khác theo PowerShell versions; xác minh script trên runner thực. Nó **không tự start/stop** Tomcat; container/service harness khác phải quản lý lifecycle sandbox. Không dùng script để probe production nếu policy không cho phép.

### 21.6. Tách configtest khỏi deployment test

Pipeline có thể tổ chức stages:

~~~mermaid
flowchart LR
    A["Config static review"]
    B["Catalina configtest"]
    C["Build WAR + verify archive"]
    D["Start isolated Tomcat"]
    E["HTTP + HTTPS/JNDI security smoke"]
    F["Stop & cleanup"]
    G["Canary deployment"]
    A --> B --> C --> D --> E --> F --> G
~~~

Ở các tổ chức có nhiều webapps, build artifact và Tomcat config có thể đến từ các pipelines khác nhau. Quan trọng là **tổng hợp đúng versions** khi integration test: WAR version X phải được deploy trên Tomcat config revision Y/JDK Z giống bản cuối cùng sẽ dùng.

### 21.7. Dùng staging database và fixtures nhỏ

Smoke tests về JNDI/DB không được sửa dữ liệu production hoặc tạo hàng trăm business records rồi quên cleanup. Dùng database test namespace, transaction rollback/fixtures, hoặc query read-only có giá trị kiểm tra rõ. Không chạy destructive migrations trong một smoke CI chia sẻ.

## 22. Failure injection: kiểm tra fail-safe thay vì chỉ happy path

Các negative tests giúp xác nhận Tomcat/ứng dụng **từ chối** cấu hình không an toàn và cung cấp tín hiệu lỗi hữu ích. Chỉ thử trên staging/sandbox do team sở hữu.

### 22.1. Ma trận thí nghiệm

| Lỗi cố ý trên bản sao staging | Bằng chứng mong đợi | Điều không được làm |
|---|---|---|
| server.xml thiếu tag đóng | XML/configtest FAIL | Sửa production server.xml |
| Connector port trùng process khác | Startup/bind FAIL có log rõ | Kill process lạ trên host |
| Sai JDK major class version | WAR ClassVersion ERROR | Tự cài JDK khác lên production |
| Không có required keystore file | TLS Connector fail hoặc handshake unavailable | Copy private key vào public webapps |
| Sai certificate hostname | HTTPS client verification FAIL | Dùng curl -k rồi ghi PASS |
| AJP thiếu required secret | Connector bị từ chối startup theo policy | Tắt secretRequired để che lỗi |
| Context descriptor sai Resource name | JNDI lookup FAIL | Đổi quyền DB bừa bãi |
| DB outage tại readiness | Ready false; liveness theo contract | Restart mọi Tomcat nodes vô hạn |
| Missing WAR class/incorrect Servlet version | Context deployment FAIL | Copy Tomcat libs ngẫu nhiên |
| Directory listing bị bật ngoài policy | Security test FAIL | Public thư mục hệ thống |
| Access log path không ghi được | Logging/permission test FAIL | Chạy Tomcat bằng root |
| TLS reverse proxy thiếu forwarded proto | Redirect/cookie test FAIL | Trust headers của client bất kỳ |
| WAR không còn deployment mapping | HTTP expected route FAIL | Kết luận do CPU/memory |
| Executor/DB pool bị giới hạn thấp | Saturation/tracing test chỉ staging | Stress trên production |
| Ứng dụng tạo thread leak khi redeploy | Resource trend/warning FAIL | Restart liên tục che leak |

### 22.2. Test khởi động bị lỗi có thể vẫn exit 0 ở launcher

Trong một số setup, shell/service manager có thể trả success cho thao tác “launch process” dù WAR thất bại sau đó. Test oracle phải là **cặp kết quả**: process lifecycle và HTTP/context readiness, không chỉ lệnh start trả exit code 0.

### 22.3. Chỉ một Context fail không phải tất cả Connector fail

Nếu application war bị lỗi init nhưng HTTP Connector vẫn hoạt động, testcase nên đánh dấu FAIL **cho app** mà không mô tả sai là Tomcat process đã chết. Alert và rollback scope phải phân biệt:

~~~text
Server process availability
Connector availability
Webapp Context availability
Business readiness
~~~

### 22.4. Kiểm tra startup timeout

Một WAR tốn 90 giây khởi tạo hợp lệ nhưng readiness deadline chỉ 30 giây có thể fail do test threshold sai. Cần xác định baseline startup distribution, đặt startup deadline có ý nghĩa và xem log để phân biệt slow-but-progressing với deadlock/hung startup.

### 22.5. Negative test về auth/management

Trên staging, yêu cầu không auth tới một endpoint protected phải bị từ chối đúng policy. Cần test Tomcat Manager/Host Manager không exposed ngoài management network, AJP không public, server info không bị lộ ngoài ý muốn và default examples/docs phù hợp policy.

Không thử brute-force password hoặc gửi payload khai thác tới dịch vụ không sở hữu; mục tiêu là verify những bảo vệ đã khai báo trên environment được phê duyệt.

### 22.6. Kiểm tra tính idempotent sau restart

Một app khởi động lại có thể chạy migration/scheduler/job registration lần nữa. Test restart nhiều lần và xác nhận các side effects (schema migration, message subscription, scheduled jobs) không nhân đôi không mong muốn. Container lifecycle đúng về mặt Servlet chưa chắc nghiệp vụ idempotent.

## 23. Năm ca sự cố thực tế để phân tích

### 23.1. Case A: configtest PASS, Tomcat không nghe 8080

**Bối cảnh:** CI chạy configtest đạt, nhưng staging Tomcat startup báo BindException.

**Bằng chứng:** một process khác đã bind địa chỉ/port mà Connector cần. Configtest đã parse cấu hình nhưng không chứng minh hoàn tất runtime binding.

**Hướng xử lý:**

1. Kiểm tra process/port owner bằng OS tools có quyền.
2. Đối chiếu Connector address/port với topology.
3. Chọn cổng staging riêng hoặc sửa deployment config có phê duyệt.
4. Restart sandbox và test HTTP.
5. Bổ sung live port bind test sau configtest.

Không xóa/kill process hiện hữu mà chưa xác minh ownership.

### 23.2. Case B: Tomcat trả 200 ở ROOT, WAR orders báo 404

**Bối cảnh:** Monitor gọi / và thấy HTTP 200, nhưng user gọi /orders/api/orders bị 404.

**Khả năng:**

- orders.war chưa được deploy theo Host autoDeploy policy.
- Context name khác (orders##v2, Context descriptor khác).
- WAR được deploy nhưng ServletContext startup fail.
- Servlet/Controller mapping không match.
- Request tới nhầm virtual Host hoặc proxy rewrite sai.

**Hướng xử lý:** kiểm tra context inventory, HostConfig logs, Context path và root-cause exceptions. Sửa readiness probe để trỏ tới đúng app, không dùng ROOT thay thế.

### 23.3. Case C: HTTPS port mở nhưng browser báo certificate error

**Bối cảnh:** 8443 LISTEN, curl -k trả HTTP 200, nhưng browser từ chối.

**Nguyên nhân gợi ý:** certificate expired, hostname mismatch, chain missing hoặc CA không trusted. Từ việc curl -k thành công không thể kết luận TLS đúng.

**Hướng xử lý:** keytool/openssl s_client với SNI, curl --cacert/host verification, kiểm tra certificate chain và server certificate selection, sau đó test lại qua proxy/host thực.

### 23.4. Case D: WAR deploy, DB lỗi ở request đầu tiên

**Bối cảnh:** Catalina startup logs có thể báo deploy thành công, readiness đơn giản trả 200, nhưng request /orders/checkout nhận 500 với SQLException.

**Nguyên nhân gợi ý:** DataSource được khởi tạo lười; JNDI lookup hoặc pool borrow chỉ được gọi khi business request chạy. Hoặc schema migration/permission chưa đúng.

**Hướng xử lý:** chia ba test JNDI lookup, Connection borrow, query read-only/contract. Cập nhật readiness policy có đo dependency thiết yếu nhưng không tạo query storm.

### 23.5. Case E: Windows Service không đọc keystore nhưng catalina.bat chạy được

**Bối cảnh:** Admin mở terminal thử catalina.bat run thì HTTPS được, nhưng Windows Service báo UnrecoverableKeyException/file permission error.

**Khả năng:** service account khác user terminal; JvmOptions/JDK khác; Windows Certificate Store private key permission không kế thừa; service working directory khác.

**Hướng xử lý:** xác minh effective service account, Java runtime/JVM options, certificate alias/key ACL và resolved file path; test lại bằng service wrapper trên staging.

Không chuyển private key vào một thư mục world-readable để “sửa nhanh”.

## 24. Troubleshooting nhanh: triệu chứng → lớp cần kiểm tra

| Triệu chứng | Nghi vấn | Bằng chứng/test đầu tiên |
|---|---|---|
| configtest XML parse FAIL | server.xml/context.xml lỗi well-formed | XML parser, dòng/cột lỗi |
| configtest PASS nhưng service không start | Port, permission, JVM options hoặc component start error | Catalina lifecycle logs + bind check |
| systemd active nhưng không có HTTP | JVM còn sống, Connector không bind | ss/curl/JMX/Connector logs |
| Windows Service fail, script CLI chạy | Service account/JvmOptions/working directory khác | Service wrapper config, certificate ACL |
| HTTP connect refused | Không có listener đúng IP/port | OS port/process owner |
| HTTP connect timeout | Firewall/proxy/routing/backlog | Network ACL, proxy log, Connector metrics |
| HTTP 404 ở ROOT | Không có ROOT app; có thể bình thường | Test đúng Context path |
| HTTP 404 ở expected WAR | Context không deploy, Host/path hoặc servlet mapping sai | HostConfig logs, Context inventory |
| HTTP 503 ở app | Context unavailable, readiness fail, dependency outage | App/Catalina logs và ready contract |
| HTTP 500 ở startup request | Bean/listener/JNDI/DB failure | Root cause/stack trace, DataSource test |
| NoClassDefFoundError | WAR missing library, classloader mismatch | WEB-INF/lib, JDK/Servlet version |
| UnsupportedClassVersionError | Build target mới hơn Tomcat JVM | Actual Java runtime, class file major |
| Servlet/Filter ClassCastException | javax.servlet/jakarta.servlet mismatch | Dependency tree, Tomcat major |
| TLS handshake fail | Keystore/key/truststore/ciphers | SSLHostConfig logs, keytool/openssl |
| Browser certificate warning | Hostname/chain/expiry/trust issue | curl --cacert, SNI verification |
| curl -k PASS, curl verify FAIL | TLS verification bị vô hiệu khi test | Bỏ -k, kiểm CA/hostname |
| AJP disabled hoặc refused | SecretRequired, bind address, proxy config | AJP logs + trusted proxy smoke |
| Redirect loop qua proxy | Scheme/Host/X-Forwarded-* processing | RemoteIpValve/proxy trust/cookie flags |
| Login thành công một node, fail node khác | Local session/stickiness/replication | Cross-node session test |
| JNDI NameNotFoundException | Resource/ResourceLink hoặc scope Context sai | JNDI lookup |
| JNDI lookup PASS, DB FAIL | Driver/pool/auth/network/schema | getConnection + read-only query |
| App chỉ fail lúc request đầu tiên | Lazy init hoặc resource thiếu | App-specific readiness + logs |
| No access logs | AccessLogValve/logging config/permission | Gửi probe rồi kiểm log sink |
| Tomcat logs không đến monitoring | JULI stdout/file shipping config sai | Collector/agent verification |
| OOM khi WAR deploy | Heap/metaspace/native memory/GC pressure | JVM logs/JFR/limits |
| Unable to create native thread | OS pids/cgroup/native memory exhaustion | Thread count/limits |
| Cổng đúng nhưng HTTPS sai vhost | SNI/Host mapping mismatch | curl --resolve + certificate |
| Sau restart có duplicate scheduled jobs | Nhiều WAR nodes/contexts hoặc listener double-start | Context inventory, job logs |
| Redeploy lâu ngày làm RAM tăng | Classloader/thread/pool leak | Tomcat leak warnings, JFR/heap |
| Kubernetes liveness restart loop | Probe lệ thuộc DB hoặc startup deadline thấp | Pod events/probe stats |
| Health 200 nhưng p99 cực cao | Endpoint không phản ánh queue/downstream | Load metrics, thread dump/traces |

### 24.1. Thứ tự ưu tiên khi điều tra

1. Đúng node/process/version/port/Context không?
2. Có error trước hoặc ngay khi Catalina.load/Server.start không?
3. Connector đã bind, protocol/TLS đúng chưa?
4. WAR deploy thành công, ServletContext đã init chưa?
5. Readiness/DB/JNDI và security chain có hoạt động không?
6. Reverse proxy và load balancer có route đến đúng instance/Host chưa?
7. Có resource saturation hoặc regression sau startup không?

Phân loại này giúp tránh tình huống sửa connectionTimeout để chữa lỗi ClassNotFoundException hoặc tăng heap để chữa TLS certificate mismatch.

### 24.2. Đừng sửa bằng cách hạ security defaults

Những workaround nguy hiểm:

- Bật AJP secretRequired=false và bind all interfaces.
- Dùng curl --insecure nhưng vẫn đánh dấu TLS gate PASS.
- Cho phép directory listing hoặc expose webapps/WEB-INF.
- Chạy Tomcat bằng root vì không đọc được keystore.
- Mở Manager với password yếu cho test deploy.
- Tin X-Forwarded-For từ bất kỳ client thay vì trusted proxy.

Khi test fail, sửa nguyên nhân và cấu hình quyền đúng; không tắt ranh giới bảo vệ để có kết quả màu xanh.

## 25. Cổng chất lượng (release gates) trong CI/CD

Trước khi triển khai một bản Tomcat config/WAR mới, có thể đặt acceptance gates:

~~~mermaid
flowchart TB
    A["PR: static review + config lint"]
    B["Configtest: load/parse"]
    C["Package: WAR/JDK/libs/version"]
    D["Integration: startup sandbox"]
    E["Functional: HTTP/TLS/JNDI/security"]
    F["Failure tests: startup/DB/TLS/port (staging)"]
    G["Canary: traffic giới hạn"]
    H{"SLO và alerts đạt?"}
    I["Rollout rộng theo lộ trình"]
    R["Rollback / sửa root cause"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Có| I
    H -->|Không| R
~~~

### 25.1. Tiêu chí PASS rõ ràng

| Gate | PASS khi | Fail khi |
|---|---|---|
| Static review | XML parse; policy baseline đạt | XML invalid, secret hardcoded, unsafe exposure |
| configtest | Tool chạy đúng BASE; diagnostics không có blocking errors | Invalid Catalina config/class load |
| Startup | Process tồn tại, bind expected ports đúng deadline | Bind fail, service exits, timeout |
| Context deploy | Mọi expected Context ở trạng thái phục vụ được | WAR fails, wrong Host/context |
| HTTP readiness | Expected status/body từ app đúng | 404/500/503 không nằm trong contract |
| HTTPS | Cert chain/hostname/expiry verified | TLS verification fail, wrong SNI |
| Security | Unauthorized routes deny đúng, WEB-INF private | Auth bypass, admin exposure |
| JNDI/DB | Lookup/borrow/query read-only theo requirement | Missing resource, pool/auth failure |
| Cleanup | Shutdown giải phóng ports/process/threads | JVM orphan, leak warnings nghiêm trọng |
| Canary | p99/5xx/resource/ready đạt ngưỡng | Regression, elevated errors, rollback trigger |

Không nên yêu cầu mọi functional test chạy lại với mỗi thay đổi nhỏ nếu chi phí quá cao, nhưng **configtest + startup/Context/HTTP smoke** là minimum hợp lý với thay đổi ảnh hưởng startup. Với TLS/AJP/security-sensitive config, cần negative/security tests bổ sung.

### 25.2. Version matrix

Khi có nhiều environments:

~~~text
Tomcat 10.1.x (patch đã xác minh)
JDK 17 hoặc 21 (runtime thực)
WAR được build cho Jakarta Servlet 6.0
Servlet filters, listeners, JSP/EL/JSTL libraries tương thích
JDBC driver/JNDI pool versions và TLS provider phù hợp
~~~

Không coi “cùng Tomcat major 10” là đủ: Tomcat 10.0 Servlet 5.0 và Tomcat 10.1 Servlet 6.0 khác nhau; Tomcat 9 dùng javax.servlet.*, Tomcat 11 dùng Servlet 6.1. Phải xác minh support matrix của WAR và framework thực.

### 25.3. Artifact provenance và kiểm soát drift

Lưu manifest:

~~~text
config_revision: <Git commit hoặc hash>
tomcat_distribution: <version + checksum>
jdk_runtime: <vendor/build>
war_artifact: <name + checksum>
proxy_config_revision: <version>
test_results: <CI run ID / timestamp>
~~~

Các dấu ngoặc trong mẫu chỉ là placeholders **trong bài học**, không phải file sẽ được deploy. Khi CI thay đổi config bằng template/secret injection, phải đối chiếu revision cuối cùng chứ không chỉ bản template chưa render.

### 25.4. Canary có nghĩa phải có rollback

Trước canary cần biết:

- Artifact/config cũ sẽ khôi phục như thế nào?
- Node nào đang canary và traffic percentage bao nhiêu?
- Session/state đang nằm ở đâu, drain in-flight requests thế nào?
- Database migrations có backward-compatible không?
- Health/rollback trigger có tự động hoặc manual được audit không?

Rollback một WAR không tự rollback database schema hay shared session state. Đừng coi copy lại file .war là đủ nếu thay đổi có side effects bên ngoài container.

## 26. Runbook sự cố khởi động Tomcat sau triển khai

### Bước 1. Đóng băng thay đổi và xác định phạm vi

Xác nhận deployment timestamp, node names, config revision, WAR checksum, JDK version và những node đã/còn chưa rollout. Tránh restart tất cả nodes ngay nếu lỗi chỉ mới trên một canary.

### Bước 2. Xác định tín hiệu client

Ghi nhận 502/503/404/500, TLS handshake error hoặc connection refused; chúng thuộc các tầng khác nhau. Xem proxy/LB logs và request path/Host thực, không chỉ URL rút gọn.

### Bước 3. Kiểm tra process và service manager

Kiểm tra systemd/Windows Service/Kubernetes status, runtime JVM, CATALINA_BASE/working directory và exit reason. Nếu service liên tục restart, lưu log của lần startup đầu tiên trước khi logs bị rotation.

### Bước 4. Xem Catalina và webapp startup logs

Tìm LifecycleException, BindException, ClassNotFoundException, NamingException, keystore error. Đọc cause chain đến nguyên nhân gốc; xác định component/Context/Connector bị ảnh hưởng.

### Bước 5. Xác nhận cấu hình thực

Đối chiếu server.xml, Context descriptor, JVM options, env/secret injection và container mounts của node lỗi với release được kiểm thử. Không in secrets, chỉ so nguồn/identity/permission.

### Bước 6. Kiểm tra port và protocol

TCP listener có tồn tại đúng IP/port không? Nếu HTTPS, kiểm certificate/hostname/SNI; nếu AJP, kiểm proxy secret/trust. Nếu proxy route tới một host sai, Tomcat có thể hoàn toàn khỏe dù client thấy 404.

### Bước 7. Kiểm tra expected Context

Xem WAR đã được deploy chưa, có ServletContextListener/filter/Servlet SCI exception không. Có thể Tomcat process active nhưng /orders không hoạt động.

### Bước 8. Kiểm tra readiness/dependencies

JNDI lookup/DB pool/Redis/messaging readiness có lỗi không? Nếu chỉ một dependency bên ngoài chết, chọn fail-safe policy của ứng dụng; không thay đổi security/authentication state để che lỗi.

### Bước 9. Chọn hành động an toàn nhất

- Nếu canary fail, ngừng đưa traffic đến canary và rollback artifact/config theo runbook.
- Nếu port conflict, sửa phân bổ port/instance theo quyền; không kill process lạ.
- Nếu keystore permissions sai, sửa ACL/secret deployment; không bỏ TLS verification.
- Nếu WAR classloader mismatch, sửa dependency/Servlet baseline, build lại.
- Nếu dependency ngoài chết, điều tra store/broker/DB và isolation; restart Tomcat có thể không giúp.

### Bước 10. Khôi phục dần

Trên sandbox/canary, chạy configtest, startup, đúng Context readiness và TLS/HTTP smoke lại. Sau đó điều phối rollout theo batch, quan sát 5xx/p99/threads/memory, để rollback nếu regress.

### Bước 11. Kiểm tra shutdown/redeploy

Xác minh process cũ và ports đã giải phóng, không tồn tại WAR hoặc listener cũ được nạp song song. Nếu Host parallel deployment có nhiều versions theo chủ đích, kiểm tra route/session handling đúng.

### Bước 12. Ghi root cause và bổ sung regression test

Ghi vấn đề cụ thể, ví dụ “systemd service user không có quyền đọc private key” hoặc “WAR compiled cho Java 21 trong Tomcat JVM 17”, thay vì “Tomcat không lên”. Thêm test/preflight tương ứng vào pipeline.

## 27. Checklist cho một Tomcat production release

1. Có danh sách expected Server/Service/Connectors/Contexts/ports theo topology.
2. CATALINA_HOME và CATALINA_BASE của instance được xác minh.
3. Distribution Tomcat có version/checksum được phê duyệt.
4. JVM vendor/version thực của service phù hợp WAR/framework/Servlet baseline.
5. File server.xml/context.xml/web.xml well-formed và được review theo policy.
6. catalina configtest chạy đúng BASE/user, có lưu exit code/diagnostics.
7. Không xem configtest là thay thế startup thực.
8. Cấu hình có nguồn sự thật/version, không drift với production render.
9. Service account có quyền đọc config/keystore và ghi logs/temp/work.
10. Không chạy Tomcat bằng root/admin trừ trường hợp đặc biệt đã kiểm soát.
11. Connector bind đúng address/port, không conflict với process khác.
12. maxThreads/Executor/maxConnections/acceptCount được hiểu và đo đúng.
13. Các Connector không cần thiết đã tắt; AJP không public, dùng secret/trust boundary.
14. Shutdown port được bảo vệ/disable theo policy.
15. TLS keystore private key/alias/expiry/hostname/chain và SNI đã được test.
16. HTTPS client verification thật, không dùng curl -k để ghi PASS.
17. Reverse proxy forwarded headers/Host/path rewrite đã test từ nguồn tin cậy.
18. Mỗi expected WAR có startup/Context test độc lập.
19. Context path và virtual Host được kiểm tra bằng URL/Host header đúng.
20. WEB-INF/META-INF internal resources không bị public.
21. WAR Jakarta Servlet API/JDK bytecode/classloader dependencies tương thích.
22. Servlet/Filter/Listener/SCI startup được xác nhận, không đăng ký trùng.
23. Authentication/authorization/CSRF/session routes đã thử positive và negative.
24. JNDI Resource/ResourceLink lookup đã thử trong đúng Context.
25. Nếu app cần DB, có borrow/query read-only test theo policy.
26. Startup và readiness không bị phụ thuộc vào endpoint/DB check gây thác lỗi.
27. Liveness, startup và readiness probes có contract/deadline riêng.
28. systemd/Windows Service/container env/JvmOptions và user được so với staging.
29. Log startup/error/access được thu tới đúng sinks, không tiết lộ secrets.
30. Có timeout, retry bound và cleanup của test harness.
31. Có negative tests cho config syntax, port conflict, TLS/JNDI/permission trên staging.
32. Đã kiểm thử graceful shutdown, redeploy và không có classloader/thread leak rõ rệt.
33. Có baseline startup duration, heap/GC, busy workers và resource limits.
34. Có performance smoke/load test phù hợp nhưng không stress production ngoài kế hoạch.
35. Canary/rollback kế hoạch rõ và tiêu chí SLO 5xx/p99 được giám sát.
36. CI artifacts lưu versions/checksums/timestamps, không lưu session cookie/private key.
37. Mọi test hoàn thành PASS ở lớp tương ứng chứ không suy từ một HTTP 200 của ROOT.
38. Khi test FAIL có runbook phân loại và không tự tắt bảo mật để pass.

## 28. Bài thực hành có hướng dẫn

### Bài 1. Từ XML parse đến configtest

1. Tạo một bản Tomcat 10.1 staging với CATALINA_BASE riêng.
2. Xác định version, JDK và những files cấu hình đang được đọc.
3. Chạy XML parser và catalina configtest trên bản cấu hình hợp lệ.
4. Tạo một bản sao server.xml lỗi syntax để kiểm tra test fail.
5. Khôi phục bản hợp lệ và ghi lại sự khác nhau giữa XML parse và Catalina load.

**Tiêu chí:** test thu exit code/log phù hợp và không làm production bị thay đổi.

### Bài 2. Start và Context path

1. Triển khai một WAR Servlet/Jakarta test với endpoint /health/ready.
2. Start Tomcat staging trên cổng 18080 theo service/container harness.
3. Test TCP/HTTP request tới đúng Context path và Host.
4. Gọi ROOT path để thấy nó có thể 404 hoặc trả default page khác.
5. Xác minh readiness test đúng app, không dựa vào ROOT.

**Tiêu chí:** status/body assertion đúng; cleanup process/ports sau bài test.

### Bài 3. TLS verification

1. Tạo staging CA và certificate/keystore theo quy trình test, không dùng prod private keys.
2. Cấu hình HTTPS Connector staging ở cổng riêng.
3. Dùng curl --cacert và --resolve kiểm tra hostname/chain.
4. Dùng wrong hostname và expired/untrusted cert trong sandbox.
5. Xác nhận các trường hợp không an toàn bị client từ chối.

**Tiêu chí:** không dùng --insecure để ghi PASS.

### Bài 4. JNDI và lazy connection

1. Tạo Resource jdbc/TestDB trong Context test.
2. Viết một endpoint nội bộ lookup DataSource.
3. Kiểm tra lookup thành công.
4. Thử getConnection tới DB test và query read-only.
5. Trong sandbox, thay resource name thành sai, chụp root cause và khôi phục.

**Tiêu chí:** phân biệt NameNotFoundException với SQLException và response readiness đúng.

### Bài 5. Service manager và permissions

1. Chạy Tomcat sandbox với service account hạn chế.
2. Test đọc conf, cert và ghi logs/temp/work.
3. Mô phỏng thiếu quyền một file test không chứa secret thật.
4. Đối chiếu kết quả giữa CLI user và service user.
5. Khôi phục ACL và xác minh startup đạt.

**Tiêu chí:** không chuyển Tomcat sang root/admin để che lỗi.

### Bài 6. Failure injection + canary gate

1. Dùng một node staging canary có traffic test giới hạn.
2. Cố ý cấu hình wrong port hoặc wrong JNDI name trong bản sao.
3. Xác minh readiness fail và canary không nhận traffic.
4. Rollback config/artifact theo version đã lưu.
5. Chạy lại configtest + startup + HTTP/TLS/DB smoke.

**Tiêu chí:** phản hồi lỗi được phân loại, rollback không xóa hoặc sửa dữ liệu ngoài phạm vi.

## 29. Kết luận

Kiểm thử cấu hình và khởi động Apache Tomcat là một **chuỗi kiểm chứng**, không phải một lệnh duy nhất. XML well-formed và catalina configtest giúp phát hiện sớm vấn đề cấu hình, nhưng chỉ startup thật mới kiểm tra được Connector bind, TLS/JVM permissions và phần lớn lifecycle. Chỉ request thật đến đúng Host/Context mới kiểm chứng được Servlet/Filter, JNDI và readiness của ứng dụng.

Ba nguyên tắc quan trọng:

1. **Đúng runtime:** kiểm tra đúng CATALINA_BASE, service user, JDK, Tomcat, artifact và network topology thực.
2. **Đúng phạm vi:** process sống, cổng mở, Context deploy và application ready là bốn kết quả khác nhau; không dùng một HTTP 200 của ROOT làm chứng chỉ cho mọi WAR.
3. **Đúng rủi ro:** negative testing trong staging, TLS verification nghiêm ngặt, credential/keystore được bảo vệ, bounded retries/timeouts và có cleanup/rollback trước production rollout.

Khi hệ thống có nhiều nodes, shared Executor, reverse proxy, sessions, JNDI và TLS, cần test cả **container riêng** lẫn **đường đi end-to-end**; kết hợp logs, metrics, traces và fault injection để bảo đảm hành vi có thể dự đoán khi startup lỗi hoặc một dependency không sẵn sàng.

## 30. Tài liệu tham khảo

- Apache Tomcat 10.1 — Introduction, CATALINA_BASE và cấu hình: https://tomcat.apache.org/tomcat-10.1-doc/introduction.html
- Apache Tomcat 10.1 — Architecture Startup: https://tomcat.apache.org/tomcat-10.1-doc/architecture/startup.html
- Apache Tomcat 10.1 — Catalina Startup API và configtest: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Catalina.html
- Apache Tomcat 10.1 — RUNNING.txt: https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt
- Apache Tomcat 10.1 — Configuration Index: https://tomcat.apache.org/tomcat-10.1-doc/config/
- Apache Tomcat 10.1 — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — AJP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html
- Apache Tomcat 10.1 — SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 — Host Container: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Manager Component: https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Apache Tomcat 10.1 — JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 — JDBC DataSource Examples: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Apache Tomcat 10.1 — Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 — Logging: https://tomcat.apache.org/tomcat-10.1-doc/logging.html
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Kubernetes — Configure Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/
