# Không sao chép nguyên thư mục conf cũ sang bản Apache Tomcat mới

## 1. Mục tiêu và nguyên tắc nâng cấp cấu hình

Khi nâng cấp **Apache Tomcat**, một cách làm tưởng như nhanh là cài bản mới rồi chép toàn bộ thư mục `conf` từ bản đang chạy sang bản mới. Cách làm này có thể giữ lại cấu hình cũ chưa còn phù hợp, bỏ qua thiết lập mặc định mới và làm phát sinh lỗi khó phát hiện: Connector không khởi động, TLS không bắt tay được, ứng dụng nhận sai session/cookie, classloader khác dự kiến hoặc cấu hình logging không còn tương thích.

Thư mục `conf` chứa cấu hình gắn với **phiên bản Tomcat**, **Java runtime**, cách triển khai và các tùy chỉnh của hệ thống. Một bản Tomcat mới có thể bổ sung thuộc tính, đổi giá trị mặc định, thay đổi cách xử lý một thành phần hoặc loại bỏ cấu hình cũ. Vì vậy, nâng cấp đúng cách cần bắt đầu từ bộ cấu hình mặc định của bản mới, xác định tùy chỉnh thực sự cần giữ, rồi chuyển từng thay đổi sang cấu trúc mới và kiểm thử.

Bài học thuộc chương **Nâng cấp và bảo trì** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. Sau bài này, người học có thể:

- Giải thích vì sao thư mục `conf` không phải một gói cấu hình bất biến giữa các phiên bản.
- Nhận diện vai trò của `server.xml`, `web.xml`, `context.xml`, `catalina.properties`, `logging.properties` và các file liên quan.
- Phân biệt cấu hình mặc định do bản phân phối cung cấp với cấu hình tùy chỉnh của hệ thống.
- Đối chiếu cấu hình cũ và mới, chuyển các thay đổi cần thiết có kiểm soát.
- Quản lý đường dẫn, chứng thư TLS, thông tin bí mật và khác biệt giữa `CATALINA_HOME` với `CATALINA_BASE`.
- Xây dựng kế hoạch kiểm thử, cutover và rollback cho lần nâng cấp Tomcat.

Nguyên tắc xuyên suốt là **giữ lại ý nghĩa của những tùy chỉnh còn cần thiết, đồng thời dùng cấu trúc và mặc định của phiên bản mới làm nền**. Không coi toàn bộ file cũ là tài sản phải mang sang nguyên trạng.

## 2. Vì sao copy nguyên thư mục conf gây rủi ro?

Mỗi bản phân phối Tomcat cung cấp bộ file cấu hình phù hợp với phiên bản đó. Khi nâng cấp, các file mẫu có thể đã thay đổi:

- Thêm thuộc tính để bật tính năng mới hoặc kiểm soát hành vi mới.
- Đổi mặc định nhằm cải thiện bảo mật, hiệu năng hoặc tính tương thích.
- Thay đổi tên, kiểu dữ liệu, phạm vi hay ý nghĩa của thuộc tính.
- Bỏ thành phần đã lỗi thời, thay bằng API hoặc cấu hình khác.
- Cập nhật schema XML, cấu trúc ví dụ và cách khai báo thành phần.
- Điều chỉnh cấu hình liên quan tới Java runtime mà phiên bản Tomcat mới yêu cầu.

Nếu chép nguyên `conf` cũ sang bản mới, cấu hình mới do nhà phát hành cung cấp có thể bị ghi đè. Hệ thống khi đó tiếp tục chạy theo giả định cũ, hoặc khởi động với một cấu hình không còn hợp lệ. Có những trường hợp Tomcat vẫn khởi động nhưng sử dụng giá trị mặc định khác dự kiến, nên lỗi chỉ xuất hiện dưới tải hoặc trong một tình huống ít gặp.

### 2.1. Các loại rủi ro thường gặp

| Rủi ro | Biểu hiện | Hệ quả |
|---|---|---|
| Mất cấu hình mặc định mới | File mặc định mới bị ghi đè | Bỏ lỡ cải tiến bảo mật hoặc tính năng |
| Thuộc tính không còn hợp lệ | Log cảnh báo, lỗi parse hoặc component không khởi tạo | Tomcat không khởi động hoặc cấu hình không có tác dụng |
| Giá trị mặc định đổi | Ứng dụng chạy nhưng hành vi khác | Lỗi timeout, cookie, session hoặc kết nối |
| Đường dẫn cũ không còn đúng | Không tìm thấy keystore, log, resource hoặc thư mục | Connector/app không khởi động |
| Cấu hình trùng hoặc xung đột | Hai Connector, Realm, Valve hoặc resource khai báo không phù hợp | Port conflict hoặc hành vi khó đoán |
| Thông tin bí mật bị sao chép | Password, token hoặc private key đi kèm bản config cũ | Mở rộng phạm vi lộ bí mật và khó luân chuyển |
| Cấu hình không theo phiên bản Java mới | Class/API/option không còn tương thích | Lỗi startup hoặc runtime |
| Không thể tái hiện nâng cấp | Không biết tùy chỉnh nào được giữ | Rollback và kiểm toán khó khăn |

Không phải mọi thay đổi trong file mặc định đều ảnh hưởng trực tiếp đến hệ thống. Tuy nhiên, nếu không đối chiếu, người vận hành không thể phân biệt được thay đổi nào quan trọng, thay đổi nào chỉ là ví dụ và thay đổi nào phải được chủ động chấp nhận.

## 3. Hiểu cấu trúc cấu hình và ownership

### 3.1. Các file chính trong conf

| File/thư mục | Vai trò | Điều cần rà soát khi nâng cấp |
|---|---|---|
| `server.xml` | Cấu hình Server, Service, Engine, Host, Connector, Realm, Valve, Listener và Resource tùy bố trí | Connector, TLS, port, proxy, Host, access log, thread pool, resource |
| `web.xml` | Deployment descriptor mặc định áp dụng ở cấp container cho web application | MIME mapping, welcome file, session config, servlet/filter mặc định và security constraint |
| `context.xml` | Cấu hình Context mặc định cho ứng dụng | Resource, watched resource, cookie, reload và các thuộc tính context |
| `catalina.properties` | Thuộc tính hệ thống/container, package/classloader và cơ chế scanning | Common loader, shared loader, package list, JAR scanning |
| `logging.properties` | Cấu hình JULI logging của Tomcat | Handler, level, formatter, đường dẫn và rotation |
| `tomcat-users.xml` | User, role cho các thành phần như Manager/Host Manager khi được cấu hình | Tài khoản quản trị, role và chính sách truy cập |
| `catalina.policy` | Policy cho Java Security Manager trong môi trường/phiên bản còn sử dụng cơ chế này | Chỉ chuyển nếu hệ thống thực sự dùng và phiên bản Java/Tomcat còn hỗ trợ |
| `Catalina/localhost/*.xml` | Context descriptor riêng từng ứng dụng theo Host mặc định phổ biến | Context path, Resource, docBase và override |
| `jaspic-providers.xml` | Cấu hình provider JASPIC khi ứng dụng sử dụng | Provider, classpath và tương thích thư viện |

Danh sách trên là các thành phần thường gặp, không phải mọi cài đặt đều có đủ tất cả file. Cấu trúc và vai trò cụ thể cần đối chiếu với tài liệu của phiên bản đích. Không tự tạo file chỉ vì thấy nó trong một bản phân phối khác.

### 3.2. Cấu hình mặc định và cấu hình tùy chỉnh

Hãy phân loại từng giá trị trước khi chuyển:

1. **Mặc định chưa chỉnh:** giống file mẫu của phiên bản cũ và không có yêu cầu riêng. Thường nên để bản mới giữ giá trị mặc định của nó.
2. **Tùy chỉnh còn cần:** thay đổi có mục đích như cổng, bind address, TLS, proxy, access log, JNDI hoặc giới hạn request. Cần chuyển có chọn lọc và ghi rõ lý do.
3. **Tùy chỉnh đã lỗi thời:** thiết lập chỉ phục vụ hệ thống cũ, thành phần đã bỏ hoặc không còn được sử dụng. Không chuyển sang nếu không có yêu cầu tương thích được xác nhận.
4. **Tùy chỉnh chưa rõ nguồn gốc:** không biết ai thêm và vì sao. Cần điều tra qua lịch sử thay đổi, cấu hình vận hành hoặc owner ứng dụng trước khi quyết định.

Không nên dùng việc “khác file mặc định” làm lý do tự động giữ một dòng. Một thay đổi có thể là workaround tạm thời từ nhiều năm trước; chuyển nguyên nó sang bản mới có thể duy trì lỗi hoặc tạo rủi ro mới.

### 3.3. CATALINA_HOME và CATALINA_BASE

Tomcat hỗ trợ tách:

- `CATALINA_HOME`: thư mục chứa bản cài đặt/runtime Tomcat, gồm các file chương trình và thư viện phân phối.
- `CATALINA_BASE`: thư mục chứa cấu hình, log, web applications, work và các dữ liệu thuộc instance.

Một số cài đặt dùng chung một HOME cho nhiều instance BASE. Trong mô hình này, cấu hình của instance nằm dưới `CATALINA_BASE/conf`. Khi nâng cấp runtime, không trộn file cấu hình instance cũ vào HOME mới một cách tùy tiện.

Ví dụ:

```text
/opt/tomcat/
├── tomcat-9.0.x/              # CATALINA_HOME cũ
├── tomcat-10.1.x/             # CATALINA_HOME mới
└── instances/
    └── inventory/             # CATALINA_BASE của instance
        ├── conf/
        ├── logs/
        ├── temp/
        ├── webapps/
        └── work/
```

Khi nâng cấp, có thể thay HOME sang bản mới trong khi giữ BASE, nhưng **conf trong BASE vẫn cần được rà soát và merge theo phiên bản**. Giữ nguyên BASE không đồng nghĩa giữ nguyên toàn bộ cấu hình. Với mô hình triển khai khác, hãy xác định rõ đường dẫn runtime và instance đang thực sự dùng bằng service definition, environment và process command line.

## 4. Quy trình nâng cấp cấu hình có kiểm soát

Một quy trình thực tế gồm các giai đoạn:

```mermaid
flowchart TD
    A["Xác định phiên bản nguồn và đích"] --> B["Backup và đóng băng cấu hình hiện tại"]
    B --> C["Chuẩn bị conf mặc định của bản mới"]
    C --> D["Diff từng file và phân loại thay đổi"]
    D --> E["Chuyển tùy chỉnh còn cần sang cấu trúc mới"]
    E --> F["Kiểm tra đường dẫn, secret và quyền file"]
    F --> G["Validate XML và khởi động staging"]
    G --> H{"Test chức năng và vận hành đạt?"}
    H -- "Không" --> I["Điều tra, sửa hoặc rollback"]
    I --> E
    H -- "Có" --> J["Phê duyệt cutover và triển khai"]
    J --> K["Theo dõi, lưu cấu hình và bằng chứng"]
```

### 4.1. Ghi lại phiên bản và cấu hình thực tế

Trước khi sửa, thu thập:

- Phiên bản Tomcat nguồn và phiên bản đích, phiên bản Java đang chạy và Java yêu cầu của bản đích.
- Giá trị thực tế của `CATALINA_HOME`, `CATALINA_BASE`, biến môi trường và command line.
- Danh sách file cấu hình có chỉnh sửa, file Context descriptor và các đường dẫn bên ngoài được tham chiếu.
- Cổng, Connector, TLS, proxy, Realm, JNDI, logging, access log, session và resource.
- Cấu hình service manager, startup options, JVM options và các secret được inject từ môi trường.
- Các kiểm tra health, smoke test, SLO và quy trình rollback đang dùng.

Đừng giả định file trên ổ đĩa chính là file process đang đọc. Một service có thể chạy bằng BASE khác, dùng file môi trường khác hoặc được quản lý bởi container/orchestrator.

### 4.2. Sao lưu và tạo baseline có thể khôi phục

Sao lưu toàn bộ cấu hình hiện tại, ghi nhận owner/permission và lưu checksum hoặc version control. Backup phải được bảo vệ như dữ liệu nhạy cảm vì có thể chứa password, đường dẫn private key hoặc thông tin nội bộ.

Ví dụ trên Linux, thay các đường dẫn mẫu bằng thư mục đã xác định trong inventory:

```bash
cp -a /srv/tomcat-instance/conf /secure-backup/conf-before-upgrade
find /srv/tomcat-instance/conf -type f -print0 \
  | sort -z \
  | xargs -0 sha256sum > /secure-backup/conf-before-upgrade.sha256
```

Ví dụ này minh họa lưu baseline; trong production cần xác nhận filesystem, ACL, ownership và chính sách backup thực tế. Không đưa file backup có secret lên repository công khai.

### 4.3. Cài bản mới và giữ bộ conf nguyên bản

Giải nén/cài đặt bản Tomcat mới vào thư mục riêng. Giữ nguyên `conf` do bản phân phối mới cung cấp để làm **baseline đích**. Không ghi đè baseline này bằng toàn bộ thư mục cũ.

Nếu dùng CATALINA_BASE tách biệt, tạo hoặc cập nhật BASE theo cách hỗ trợ của bản Tomcat mới và giữ bản conf mặc định tương ứng. Có thể dùng một BASE staging riêng để thử nghiệm, nhờ đó không làm thay đổi instance hiện tại.

Không lấy một file cấu hình từ bản mới hơn hoặc cũ hơn ngẫu nhiên rồi trộn vào. Phiên bản đích phải khớp chính xác với bộ runtime sẽ chạy.

### 4.4. Diff từng file và giải thích mỗi thay đổi

So sánh file cùng vai trò giữa bản cũ và bản mới, đồng thời đối chiếu với cấu hình đang chạy. Có thể dùng công cụ diff văn bản, XML-aware diff hoặc hệ thống quản lý cấu hình. Không chỉ so sánh tên file; một số cấu hình được include hoặc tham chiếu từ file khác.

Ví dụ:

```bash
diff -u old-conf/server.xml new-conf/server.xml
diff -u old-conf/web.xml new-conf/web.xml
diff -u old-conf/context.xml new-conf/context.xml
diff -u old-conf/catalina.properties new-conf/catalina.properties
diff -u old-conf/logging.properties new-conf/logging.properties
```

Mỗi khác biệt cần trả lời ba câu hỏi:

1. Ai hoặc thành phần nào cần thay đổi này?
2. Nó còn cần trên phiên bản mới không, và có cách cấu hình mới nào thay thế?
3. Test nào chứng minh việc giữ, đổi hoặc bỏ thiết lập là đúng?

Không đưa các file cũ chưa chỉnh vào bản mới chỉ để “đủ bộ”. Với file không có tùy chỉnh cần giữ, để nguyên bản mặc định mới là lựa chọn rõ ràng và dễ bảo trì.

## 5. Chuyển từng loại cấu hình

### 5.1. server.xml: Connector, Engine, Host và thành phần server

`server.xml` thường là file quan trọng nhất vì chứa cấu trúc Server/Service và Connector. Khi chuyển, tập trung vào các giá trị thực sự tùy chỉnh:

- Port, address/bind address, protocol handler và scheme.
- TLS certificate/keystore, alias, protocol/cipher policy và client authentication nếu dùng.
- Proxy attributes như `proxyName`, `proxyPort`, `scheme`, `secure` hoặc cấu hình tương ứng của phiên bản.
- Giới hạn kết nối, thread, request body, timeout và keep-alive.
- Engine/Host, default host, appBase, deploy behavior và Valve.
- Realm, JNDI Resource, naming factory và resource link.
- AccessLogValve, pattern, directory và rotation.

Chuyển những phần này vào cấu trúc `server.xml` mới; không thay toàn bộ file mới bằng file cũ. Xác nhận mỗi thuộc tính tồn tại và có cùng ý nghĩa trong phiên bản đích. Nếu có thuộc tính đã bị loại bỏ hoặc đổi, tìm cấu hình thay thế từ tài liệu migration/changelog chính thức của phiên bản.

Ví dụ Connector HTTP đơn giản (chỉ minh họa, không phải cấu hình production đầy đủ):

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
```

Khi chuyển Connector cũ, đừng chỉ giữ các dòng có vẻ quan trọng. Đối chiếu cả những thuộc tính vắng mặt vì bản mới có thể đã đổi default. Kiểm tra Connector có khởi động, port có bind đúng interface và request có đi qua đúng proxy path hay không.

### 5.2. TLS và keystore

TLS là khu vực có rủi ro cao vì cấu hình có thể tham chiếu keystore, certificate chain, private key và mật khẩu. Khi nâng cấp:

- Xác nhận format keystore/truststore, provider, alias và certificate chain được Java/Tomcat mới hỗ trợ.
- Xác nhận đường dẫn file được phân giải theo runtime/BASE thực tế; đường dẫn tương đối có thể đổi nghĩa khi working directory khác.
- Xác nhận service account có quyền đọc file, nhưng không mở quyền rộng hơn cần thiết.
- Kiểm tra certificate còn hạn, SAN phù hợp hostname và private key đúng với certificate.
- Xem lại protocol/cipher và client authentication theo policy bảo mật hiện hành.
- Lấy secret từ secret manager hoặc cơ chế inject an toàn; tránh hard-code mật khẩu vào file được commit.

Không copy nguyên keystore cũ sang thư mục conf mới chỉ vì đường dẫn trong XML đang trỏ tới đó. Có thể giữ kho chứng thư ở vị trí quản lý riêng, cập nhật đường dẫn và quyền truy cập rõ ràng. Nếu phải chuyển file, dùng kênh bảo mật, kiểm tra checksum và giới hạn người có quyền đọc.

Sau khi nâng cấp, kiểm tra cả handshake thành công lẫn trường hợp certificate không hợp lệ/hostname không khớp theo chính sách test. Một trang HTTP hoạt động không chứng minh TLS Connector đã được cấu hình đúng.

### 5.3. web.xml và cấu hình mặc định của web application

`conf/web.xml` áp dụng các thiết lập mặc định ở cấp container cho web application. Nó có thể chứa servlet mapping, MIME mapping, welcome files, session configuration, error page hoặc security constraint tùy phiên bản.

Nếu file cũ được tùy chỉnh, hãy xác định phần nào là yêu cầu toàn container và phần nào nên chuyển vào `WEB-INF/web.xml` của từng ứng dụng. Tránh dùng file mặc định toàn cục để sửa một vấn đề riêng của một WAR.

Khi chuyển:

- So sánh mapping mặc định và cách ứng dụng khai báo Servlet/JSP.
- Xác nhận welcome file và MIME type vẫn phù hợp.
- Kiểm tra session cookie, timeout và tracking mode nếu có tùy chỉnh.
- Xác nhận error page/security constraint không làm thay đổi phạm vi bảo vệ ngoài dự kiến.
- Không mang các khai báo mặc định cũ sang nếu phiên bản mới đã cung cấp hành vi đó hoặc đã thay đổi cách cấu hình.

### 5.4. context.xml và context descriptor theo ứng dụng

`conf/context.xml` thường cung cấp default Context cho các web application. Context descriptor riêng theo Host, ví dụ `conf/Catalina/localhost/inventory.xml`, có thể override hoặc khai báo resource riêng.

Phân biệt:

- Thiết lập chung cho tất cả ứng dụng: cân nhắc `conf/context.xml`.
- Thiết lập chỉ dành cho một ứng dụng: cân nhắc Context descriptor của ứng dụng hoặc cấu hình triển khai phù hợp.
- Thiết lập thuộc chính ứng dụng: ưu tiên cấu hình trong WAR nếu cần đóng gói và version cùng ứng dụng.

Rà soát `docBase`, Resource, JNDI, watched resources, session cookie và thuộc tính reload/override. Đường dẫn tuyệt đối cũ có thể trỏ tới thư mục không còn tồn tại ở môi trường mới. Không chuyển một Resource toàn cục sang cấu hình từng app nếu điều đó làm thay đổi ownership hoặc vòng đời pool.

### 5.5. catalina.properties và classloader/scanning

File `catalina.properties` có thể ảnh hưởng common/shared loader, danh sách package, JAR scanning và các thuộc tính container. Đây là nơi thay đổi có thể làm ứng dụng nhìn thấy hoặc không nhìn thấy thư viện, hoặc thay đổi thời gian startup.

Trước khi chuyển:

- Xác định ứng dụng/thư viện nào phụ thuộc vào classloader path tùy chỉnh.
- Kiểm tra thư viện có bị đóng gói trùng giữa `CATALINA_HOME/lib`, `CATALINA_BASE/lib` và `WEB-INF/lib` hay không.
- Xác nhận danh sách package/JAR scan vẫn cần thiết trên phiên bản mới.
- Đánh giá tác động của việc thay đổi common/shared loader lên tất cả webapp trong cùng instance.
- Không thêm toàn bộ thư viện ứng dụng vào common classloader chỉ để giải quyết lỗi class loading riêng của một WAR.

Một thay đổi classloader có thể khiến một ứng dụng chạy được nhưng gây xung đột dependency ở ứng dụng khác. Kiểm thử nhiều webapp trong cùng Tomcat nếu dùng chung runtime.

### 5.6. logging.properties và access log

`logging.properties` cấu hình JULI logger/handler của Tomcat; `AccessLogValve` thường được khai báo trong `server.xml` hoặc cấu hình Host. Hai cơ chế có liên quan nhưng không thay thế nhau.

Khi nâng cấp, rà soát:

- Logger name và level, handler được gắn vào logger nào.
- Formatter, encoding, timestamp và timezone.
- Thư mục log, rotation, retention và quyền ghi của service account.
- Access log pattern, request ID, response status, thời lượng và bytes.
- Dung lượng filesystem và hệ thống thu thập log bên ngoài.

Không để mọi logger ở DEBUG/TRACE trong production chỉ để kiểm tra nâng cấp; lượng log có thể tăng nhanh và che khuất lỗi quan trọng. Sau cutover, xác nhận log startup, access log và log ứng dụng đều được ghi tới nơi mong đợi.

### 5.7. tomcat-users.xml, Realm và tài khoản quản trị

Nếu dùng Tomcat Manager/Host Manager, rà soát role, user và phương thức xác thực. Không copy danh sách user cũ nếu tài khoản không còn cần hoặc secret đã quá hạn. Giới hạn Manager vào mạng quản trị, yêu cầu xác thực mạnh và phân quyền tối thiểu.

Một file `tomcat-users.xml` không có user/role cần thiết có thể làm automation deploy thất bại; ngược lại, copy file cũ có thể giữ lại tài khoản có quyền cao mà không ai còn quản lý. Cần có owner, vòng đời tài khoản và cách luân chuyển secret.

Nếu Realm lấy dữ liệu từ LDAP/JDBC hoặc hệ thống ngoài, kiểm tra URL, TLS trust, credential, timeout và mapping role. Kiểm thử cả đăng nhập thành công, thất bại và từ chối quyền.

### 5.8. catalina.policy và cấu hình bảo mật cũ

Chỉ chuyển `catalina.policy` khi runtime thực sự sử dụng cơ chế Security Manager tương ứng và phiên bản Java/Tomcat đích còn hỗ trợ cấu hình đó. Mô hình bảo mật của Java đã thay đổi theo các phiên bản; không mặc định rằng một policy file cũ vẫn có tác dụng hoặc còn được hỗ trợ.

Nếu môi trường không dùng cơ chế này, không sao chép policy cũ chỉ vì file có trong thư mục conf. Đánh giá thay thế bằng quyền hệ điều hành, container isolation, secret management, network policy và quyền truy cập file phù hợp.

### 5.9. Phân biệt chuyển cấu hình với migration ứng dụng

Chuyển `conf` không tự động chuyển đổi mã nguồn hoặc dependency của WAR. Một bước nâng cấp lớn có thể đồng thời thay đổi phiên bản Servlet/Jakarta EE và yêu cầu Java tối thiểu. Ví dụ, Tomcat 10 chuyển namespace API từ `javax.servlet` sang `jakarta.servlet`; WAR biên dịch cho Tomcat 9 không mặc định chạy nguyên trạng trên Tomcat 10.1. Cần lập kế hoạch migration ứng dụng, dependency và kiểm thử riêng, sau đó mới xác nhận tổ hợp runtime, cấu hình và artifact tương thích.

Không cố khắc phục lỗi namespace hoặc API bằng cách thêm JAR ngẫu nhiên vào `CATALINA_HOME/lib` hay sửa `server.xml`. Đó là vấn đề tương thích ứng dụng, có thể cần cập nhật mã nguồn, thư viện và quy trình build.

## 6. Đường dẫn, biến môi trường và quyền truy cập

Nhiều lỗi sau nâng cấp đến từ đường dẫn tương đối hoặc giả định thư mục làm việc. Hãy ghi rõ:

- File cấu hình nào đang được đọc từ `CATALINA_BASE`.
- Đường dẫn log, temp, work, appBase, docBase và keystore.
- Biến môi trường được service manager truyền vào process.
- User/group chạy Tomcat và quyền đọc/ghi từng thư mục.
- Mount, symlink, volume và path khác nhau giữa máy cũ/mới.

Ưu tiên đường dẫn rõ ràng, ổn định và quản lý theo môi trường. Tránh hard-code đường dẫn máy phát triển hoặc dùng symlink trỏ tới thư mục của bản cài cũ sau khi bản cũ đã bị xóa.

Ví dụ kiểm tra trên Linux (thay đường dẫn mẫu bằng BASE thực tế):

```bash
id
ls -ld /srv/tomcat-instance /srv/tomcat-instance/conf /srv/tomcat-instance/logs
find /srv/tomcat-instance/conf -type f -print
```

Chạy kiểm tra dưới đúng user/service account của Tomcat. Kết quả từ tài khoản quản trị có thể truy cập được file mà service account không đọc được. Đối chiếu thêm environment và command line của process để xác định HOME/BASE mà service thực sự dùng.

## 7. Quản lý secret và chứng thư trong quá trình nâng cấp

Các file cấu hình có thể chứa hoặc tham chiếu:

- Password cho JNDI Resource, JDBC pool, LDAP hoặc SMTP.
- User/role của Manager.
- Keystore/truststore password, private key và certificate.
- Token hoặc credential của hệ thống log/monitoring.

Khi sao lưu, diff hoặc review cấu hình, tránh đưa secret dạng rõ vào log CI, pull request hoặc tài liệu. Có thể dùng biến môi trường, secret store, file được mount với permission chặt hoặc cơ chế credential injection được nền tảng hỗ trợ. Cách tham chiếu phải tương thích với cách Tomcat/ứng dụng đọc cấu hình; không giả định mọi thuộc tính XML tự động expand environment variable.

Nếu secret cũ phải được giữ để đảm bảo rollback, quản lý nó trong kho secret với quyền hạn và thời hạn rõ ràng. Nếu đã lộ trong repository/log hoặc được sao chép ra ngoài phạm vi tin cậy, thực hiện luân chuyển theo quy trình bảo mật. Xóa file backup không thay thế việc rotate secret đã bị lộ.

## 8. So sánh cấu hình có thể lặp lại

### 8.1. Tạo bảng inventory

Trước khi merge, lập danh mục:

| File | Có tùy chỉnh? | Owner | Mục đích | Quyết định |
|---|---|---|---|---|
| server.xml | Có | Platform | HTTP/HTTPS Connector và proxy | Chuyển có chọn lọc |
| context.xml | Có | Platform | JNDI Resource dùng chung | Đánh giá tương thích |
| Catalina/localhost/inventory.xml | Có | App team | Resource riêng ứng dụng | Chuyển và test WAR |
| logging.properties | Có | Operations | JULI handlers | Merge theo format mới |
| tomcat-users.xml | Có | Security/Platform | Manager account | Rà soát user/role |
| catalina.properties | Không | Platform | Chưa thay mặc định | Giữ bản mới |

Đây là bảng ví dụ. Inventory thật phải được tạo từ cấu hình instance đang chạy và người sở hữu thực tế.

### 8.2. Dùng diff và version control

Một cách đơn giản:

```bash
diff -u old-conf/server.xml new-conf/server.xml
diff -u old-conf/web.xml new-conf/web.xml
diff -u old-conf/context.xml new-conf/context.xml
diff -u old-conf/catalina.properties new-conf/catalina.properties
diff -u old-conf/logging.properties new-conf/logging.properties
```

Với XML, nên dùng công cụ hiểu cấu trúc để phân biệt thay đổi thứ tự/format với thay đổi giá trị. Dù công cụ diff hiển thị khác biệt, quyết định giữ/bỏ vẫn cần người hiểu chức năng xác nhận.

Đưa cấu hình đã merge vào version control riêng tư hoặc hệ thống quản lý cấu hình có kiểm soát quyền. Mỗi commit nên ghi:

- Phiên bản Tomcat nguồn và đích.
- File/setting thay đổi.
- Lý do và owner.
- Test đã chạy và kết quả.
- Cách rollback.

Không commit password, private key hoặc secret thật. Nếu cần mẫu cấu hình, dùng placeholder rõ ràng và ghi cơ chế inject secret.

### 8.3. Ví dụ quyết định merge

Giả sử `server.xml` cũ có Connector:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    URIEncoding="UTF-8"
    connectionTimeout="20000" />
```

Bản mới có cấu trúc mẫu khác và bổ sung thuộc tính mới. Đừng thay file mới bằng đoạn cũ. Hãy xác định yêu cầu còn tồn tại:

- Port 8080 còn là port mong muốn không?
- Protocol handler cũ có còn phù hợp?
- URI encoding hiện đã là mặc định hoặc cần giữ rõ ràng vì tương thích?
- Timeout có phù hợp với proxy và SLA hiện tại?
- Có giới hạn body, thread hoặc TLS nào cần cấu hình theo phiên bản mới?

Sau đó chỉ thêm các thiết lập đã xác nhận vào Connector của bản mới. Ví dụ minh họa này không khẳng định mọi thuộc tính đều cần khai báo tường minh; hãy dùng tài liệu của phiên bản đích để quyết định.

## 9. Kiểm tra tính hợp lệ trước khi khởi động

Không có một lệnh XML validation chung có thể chứng minh toàn bộ cấu hình Tomcat đúng. Cần kết hợp nhiều tầng:

1. Kiểm tra XML well-formed và encoding.
2. Kiểm tra cấu trúc/thuộc tính theo phiên bản Tomcat đích.
3. Kiểm tra file/keystore/secret tham chiếu tồn tại và service account có quyền.
4. Kiểm tra port không bị tiến trình khác chiếm.
5. Khởi động staging bằng đúng Java, HOME, BASE và service definition dự kiến.
6. Đọc toàn bộ log startup để phát hiện warning, property không nhận biết, resource không khởi tạo và lỗi TLS.
7. Thử health endpoint, deploy WAR, JNDI, authentication, logging và kết nối downstream.

Một XML parser chỉ xác nhận cú pháp XML. Nó không xác nhận Connector có thuộc tính hợp lệ, keystore có password đúng hoặc JNDI Resource kết nối được.

Ví dụ kiểm tra XML well-formed với Python có sẵn trên máy vận hành:

```bash
python -c "import xml.etree.ElementTree as E; E.parse('conf/server.xml'); print('XML OK')"
```

Lệnh này chỉ kiểm tra XML parse được, không phải validator schema hay validator cấu hình Tomcat. Có thể kiểm tra các file XML khác tương tự; sau đó vẫn phải khởi động Tomcat bản đích trong staging.

### 9.1. Kiểm tra TLS và network

Sau khi staging khởi động:

```bash
curl -vk https://127.0.0.1:8443/
```

Lệnh `-k` chỉ hữu ích cho phép thử chẩn đoán ban đầu vì bỏ qua xác minh certificate; không dùng làm tiêu chí PASS cuối. Kiểm tra hostname/SAN và trust chain bằng hostname thực tế, cấu hình CA phù hợp. Dùng `openssl s_client` hoặc công cụ tương đương để xem certificate chain, protocol và handshake khi cần.

Kiểm tra port bằng công cụ hệ điều hành, xác nhận Connector bind đúng địa chỉ và firewall/load balancer route tới instance mới. Một Connector khởi động trên loopback nhưng production yêu cầu bind interface khác vẫn có thể làm dịch vụ không truy cập được.

## 10. Kiểm thử chức năng và vận hành sau nâng cấp

Kiểm thử không chỉ tập trung vào trang chủ. Cấu hình Tomcat ảnh hưởng nhiều hành vi dùng chung:

| Nhóm | Kiểm tra |
|---|---|
| Connector/HTTP | Port, bind address, HTTP method, keep-alive, redirect và timeout |
| TLS | Handshake, certificate chain, hostname, protocol và client auth nếu có |
| Virtual host/proxy | Host routing, forwarded headers, context prefix và remote IP |
| WAR/context | Deploy, undeploy, reload, context path và startup listener |
| Servlet/JSP | Mapping, welcome file, error page và encoding |
| Session/cookie | Cookie name/path/domain, Secure, HttpOnly, SameSite và timeout |
| JNDI/resource | Datasource, pool, transaction, credentials và connection cleanup |
| Authentication | Realm, LDAP/JDBC, role mapping và quyền truy cập |
| Logging | Catalina log, application log, access log, rotation và collector |
| Classloader/scanning | Dependency visibility, startup time, JAR scan và leak warning |
| Shutdown | Graceful stop, thread cleanup và thời gian thoát JVM |
| Capacity | Thread pool, connection, memory, file descriptor và response latency |

So sánh với baseline trước nâng cấp bằng cùng test, dữ liệu và tải. Nếu có thay đổi hành vi mặc định, ghi rõ thay đổi đó là chấp nhận được hay phải cấu hình tương thích.

### 10.1. Smoke test ví dụ

```bash
curl -fsS http://127.0.0.1:8080/inventory/health
curl -fsS https://inventory.example.test/inventory/api/health
curl -sS -o /dev/null https://inventory.example.test/inventory/assets/app.css
```

Thay URL bằng endpoint thực tế. Không dùng tùy chọn bỏ qua kiểm tra certificate trong test TLS chính thức; cấu hình trust store hoặc CA đúng để xác minh certificate. Kiểm tra status, body, response headers và log, không chỉ exit code của lệnh.

## 11. Kế hoạch cutover và rollback

### 11.1. Trước cutover

- Hoàn tất staging với đúng artifact, cấu hình và Java version dự kiến.
- Lưu backup config cũ, artifact cũ, service definition và dữ liệu cần khôi phục.
- Xác nhận database/schema compatibility và migration ứng dụng nằm trong kế hoạch riêng.
- Chuẩn bị health check, smoke test, metrics, log dashboard và người chịu trách nhiệm.
- Xác nhận rollback có thể thực hiện trong thời gian cho phép và không phụ thuộc một secret đã bị thay đổi không thể khôi phục.

### 11.2. Triển khai

Một phương án ít rủi ro là chạy song song instance mới ở port/host riêng, kiểm tra nội bộ rồi chuyển traffic. Nếu hạ tầng không hỗ trợ blue/green, dùng cửa sổ bảo trì và drain request trước khi dừng instance cũ.

Trong cutover, theo dõi:

- Startup/deploy error và warning.
- Tỷ lệ HTTP 4xx/5xx, latency, connection reset và timeout.
- TLS handshake và lỗi xác thực.
- JNDI/database pool và downstream connection.
- Heap, GC, thread count, open file descriptor.
- Access log và application log.

### 11.3. Điều kiện rollback

Rollback khi có một trong các tình huống đã định trước, ví dụ:

- Tomcat mới không khởi động ổn định hoặc không deploy được ứng dụng.
- TLS, authentication, JNDI hoặc route chính không hoạt động.
- Lỗi 5xx/timeout vượt ngưỡng hoặc latency vượt SLO.
- Log cho thấy lỗi cấu hình có ảnh hưởng dữ liệu hoặc bảo mật.
- Không thể hoàn thành smoke test trong cửa sổ cutover.

Rollback phải khôi phục đồng bộ **runtime, cấu hình, artifact và service definition** về một tổ hợp đã biết hoạt động. Không chỉ thay symlink HOME về bản cũ rồi giữ một bộ conf đã được sửa cho bản mới. Kiểm tra migration database hoặc dữ liệu có thể làm rollback phức tạp; xử lý theo kế hoạch tương thích dữ liệu riêng.

## 12. Các lỗi nâng cấp cấu hình thường gặp

**Chép đè server.xml mới bằng server.xml cũ.** Cách làm này có thể loại bỏ thuộc tính mới, giữ cấu hình lỗi thời và làm khó phát hiện khác biệt. Hãy merge các Connector/Host/Resource tùy chỉnh vào file đích.

**Giữ toàn bộ context.xml vì có một JNDI Resource cần thiết.** Resource đó có thể cần chuyển, nhưng các default khác không nhất thiết còn phù hợp. Tách từng khai báo và xác định scope.

**Đổi CATALINA_HOME nhưng quên CATALINA_BASE.** Service tiếp tục đọc cấu hình instance cũ hoặc một BASE khác với dự kiến. Kiểm tra environment và process command line.

**Copy keystore vào conf mới rồi commit cả password.** Secret bị nhân bản và mở rộng phạm vi lộ. Quản lý certificate và password riêng, giới hạn permission và rotate khi cần.

**Đưa mọi thư viện vào common loader để sửa lỗi ClassNotFoundException.** Điều này có thể tạo xung đột giữa các WAR. Xác định dependency owner và classloader phù hợp.

**Chỉ kiểm tra Tomcat có khởi động.** Startup thành công không chứng minh TLS, JNDI, session, logging, proxy và shutdown đúng. Dùng ma trận smoke test.

**Dùng cấu hình từ một phiên bản trung gian không đúng bản đích.** Các file mẫu và thuộc tính phải khớp chính xác runtime đích; đối chiếu migration notes cho mọi bước nhảy phiên bản.

**Rollback không đồng bộ.** Runtime cũ chạy với cấu hình mới hoặc ngược lại có thể tiếp tục lỗi. Chuẩn bị một bộ runtime/config/artifact đã kiểm chứng để rollback cùng nhau.

## 13. Checklist nâng cấp conf

| Hạng mục | Câu hỏi xác nhận |
|---|---|
| Phiên bản | Đã xác định rõ Tomcat/Java nguồn và đích? |
| Runtime path | Đã biết HOME, BASE và service thực sự dùng? |
| Backup | Đã lưu conf, permission, owner và baseline an toàn? |
| Defaults | Đã giữ nguyên bộ conf mặc định của bản mới? |
| Diff | Mọi thay đổi được phân loại và có owner/lý do? |
| server.xml | Connector, TLS, Host, Valve, Realm và Resource được rà soát? |
| web.xml/context | Thiết lập toàn cục và từng ứng dụng có đúng scope? |
| Classloader | Common/shared loader và scanning không gây xung đột? |
| Logging | Handler, access log, path, rotation và collector hoạt động? |
| Secrets | Password/private key không bị commit hoặc copy không kiểm soát? |
| Permissions | Service account đọc/ghi đúng file và thư mục? |
| Staging | Khởi động bằng đúng runtime/config/artifact đích? |
| Regression | API, TLS, session, JNDI, logging và shutdown đã test? |
| Rollback | Có thể phục hồi cả runtime, config, artifact và service? |

## 14. Bài thực hành

**Bối cảnh:** Một instance Tomcat đang chạy ứng dụng `inventory.war`. Hệ thống chuẩn bị nâng cấp từ một bản Tomcat cũ lên bản đích được tổ chức phê duyệt. Instance hiện có tùy chỉnh HTTP/HTTPS Connector, access log, JNDI datasource và context path.

Thực hiện trong môi trường lab:

1. Ghi lại phiên bản Tomcat, Java, `CATALINA_HOME`, `CATALINA_BASE` và service definition.
2. Sao lưu `conf` hiện tại, ghi checksum và tạo inventory file/setting có tùy chỉnh.
3. Cài bản Tomcat đích riêng, giữ nguyên bộ conf mặc định của nó.
4. Diff các file liên quan; lập bảng từng thay đổi gồm giá trị cũ, giá trị mới, lý do, owner và quyết định.
5. Chuyển Connector, TLS, JNDI và logging cần thiết vào cấu trúc mới; kiểm tra đường dẫn và secret.
6. Khởi động staging bằng đúng Java và BASE; đọc log, xác minh port, TLS, context, datasource và access log.
7. Chạy smoke/regression test, thử graceful shutdown và redeploy.
8. Giả lập một lỗi cấu hình trong staging để thực hành rollback; xác nhận bộ cũ hoạt động với cấu hình cũ.

Mẫu bảng ghi quyết định:

| File/setting | Giá trị nguồn | Giá trị mặc định đích | Quyết định | Lý do/test |
|---|---|---|---|---|
| server.xml / port | 8080 | Giá trị mẫu bản mới | Giữ 8080 | Port do proxy upstream đang dùng |
| server.xml / TLS | Keystore cũ | Connector TLS mẫu mới | Chuyển có điều chỉnh | Kiểm tra cert và handshake |
| context.xml / JNDI | Datasource inventory | Chưa khai báo | Chuyển resource | Test lấy connection và query |
| logging.properties | Handler tùy chỉnh | Handler mới | Merge có chọn lọc | Test log và rotation |
| catalina.properties | Không sửa | Mặc định mới | Giữ mặc định mới | Không có dependency custom |

Các giá trị trong bảng là minh họa, không phải cấu hình áp dụng cho mọi hệ thống. Chỉ đánh dấu hoàn tất khi có kết quả thực tế và log/test làm bằng chứng.

## 15. Tiêu chí hoàn thành

Một lần nâng cấp cấu hình được xem là sẵn sàng khi:

- Đã xác định đúng phiên bản nguồn/đích, Java runtime và cấu hình instance đang hoạt động.
- Đã bảo toàn bộ conf mặc định của bản mới và chỉ chuyển những tùy chỉnh còn cần thiết.
- Mỗi thay đổi có lý do, owner, scope và kiểm thử tương ứng.
- Đã rà soát server.xml, context/web defaults, classloader, logging, TLS, Realm và resource theo mức sử dụng thực tế.
- Đường dẫn, permission, secret và chứng thư phù hợp môi trường mới.
- Tomcat staging khởi động sạch, deploy WAR và vượt qua smoke/regression test.
- Graceful shutdown và rollback đã được thực hành.
- Cấu hình đã merge được lưu versioned, có backup và có thể tái tạo.

Nâng cấp Tomcat là cơ hội để xem lại cấu hình đang chạy và loại bỏ những tùy chỉnh không còn cần thiết. Dùng bộ cấu hình mới làm nền, chuyển từng thay đổi có chủ đích và kiểm chứng bằng staging sẽ giúp hệ thống tận dụng được cải tiến của phiên bản mới mà vẫn giữ các yêu cầu vận hành đã được xác nhận.
