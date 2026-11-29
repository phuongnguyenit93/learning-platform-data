# Kiểm thử WAR trên cùng nhánh Tomcat mục tiêu

Một ứng dụng Java có thể vượt qua toàn bộ unit test, build thành WAR thành công, thậm chí chạy đúng với Tomcat nhúng, nhưng vẫn gặp lỗi khi triển khai lên Tomcat production: thiếu thư viện trong WEB-INF/lib, dùng sai namespace Servlet, không tìm thấy JNDI Resource, một Filter không được đăng ký, JSP biên dịch lỗi, hoặc một thay đổi giữa các bản vá Tomcat làm hành vi HTTP khác kỳ vọng. **Bước kiểm thử WAR trên cùng nhánh Tomcat mục tiêu** nhằm phát hiện những khác biệt ở chính ranh giới giữa *artifact được phát hành* và *Servlet container thực sự chạy nó*.

Nguyên tắc không chỉ là "chạy được trên Tomcat", mà là: **lấy đúng file WAR đã xây và dự định phát hành, triển khai nó vào một Tomcat thuộc cùng dòng phiên bản với mục tiêu, trên Java/configuration tương ứng, rồi kiểm chứng các hành vi và điều kiện khởi động mà production phụ thuộc vào**. Sau kiểm thử cần giữ được bằng chứng về WAR checksum, Tomcat build, JDK, Context/Connector/JNDI, test results và lỗi phát sinh; nếu đổi artifact hay runtime sau đó thì kết quả cũ không tự áp dụng.

Bài thuộc chương **Kiểm thử** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Theo lộ trình học kiến trúc và vận hành Apache Tomcat như servlet container cho Java web applications, bài nối kiến thức Connector, vòng đời Servlet, classloader, WAR deployment, session, JNDI, TLS, logging, monitoring, hiệu năng và xử lý sự cố production thành **một cổng kiểm chứng triển khai**. Ví dụ chủ yếu dùng **Apache Tomcat 10.1.x, Jakarta Servlet 6.0 và JDK 17**; đó là *một tổ hợp minh họa*, không phải quy tắc cho mọi dự án. Đường dẫn, hostname, credentials và tên API đều giả định, không đại diện một hệ thống cụ thể.

## 1. Mục tiêu học tập và định nghĩa hoàn thành

Học xong, người đọc cần:

- Phân biệt *dòng Tomcat mục tiêu* với một bản vá/build cụ thể, và phân biệt Servlet API compatibility với runtime compatibility.
- Chọn đúng tổ hợp WAR, Tomcat, JDK, cấu hình Host/Context/Connector, Realm/JNDI, filesystem và phụ thuộc bên ngoài.
- Kiểm tra WAR archive thật: META-INF, WEB-INF/classes, WEB-INF/lib, web.xml, fragments, ServletContainerInitializer, annotation discovery và runtime libraries.
- Deploy đúng WAR bằng một môi trường Tomcat sạch, theo dõi Context startup và xác minh URL mapping cùng HTTP contract bằng client thật.
- Thiết kế ma trận test tích hợp: Servlet, Filter, JSP, session, authentication, authorization, multipart, async, WebSocket, DB/JNDI, TLS/proxy.
- Dùng CI để chạy kiểm thử sau khi đã đóng gói WAR, tạo evidence, không âm thầm bỏ qua lỗi hoặc test artifact khác với thứ được phát hành.
- Kiểm chứng nâng cấp patch trong cùng nhánh, rollout hỗn hợp phiên bản, rollback và tài nguyên/cleanup sau nhiều vòng deploy.
- Nhận diện những nội dung test trên một node chưa chứng minh: khả năng chịu tải production, failover nhiều node, network partition và chất lượng mọi quy trình nghiệp vụ.

**Tiêu chí hoàn thành tối thiểu:** một WAR có checksum cố định đã chạy thành công trong Tomcat target-line environment; Context báo khởi tạo thành công; các endpoint/negative/security tests quan trọng pass; log không có startup/deployment exception bị bỏ qua; runtime/test versions được lưu; có cơ chế từ chối phát hành khi một điều kiện bắt buộc không đạt.

## 2. "Cùng nhánh Tomcat mục tiêu" chính xác là gì?

Trong thực hành, cần ghi rõ **dòng phiên bản có cả minor branch**, ví dụ Tomcat 10.1.x thay vì chỉ nói Tomcat 10. Dòng 10.0.x và 10.1.x không phải một bộ runtime hoàn toàn thay thế nhau được. Cùng nhánh là điều kiện cần cho nhiều test, nhưng một số lỗi chỉ xuất hiện tại một bản vá/build cụ thể, nên càng gần production càng tốt.

### 2.1. Phân biệt bốn mức độ tương đồng

| Mức | Ví dụ giả định | Ý nghĩa | Giới hạn |
|---|---|---|---|
| Cùng họ sản phẩm | Tomcat 9 với Tomcat 11 | Đều là Tomcat | Không bảo đảm tương thích API/namespace |
| Cùng major | 10.0.x và 10.1.x | Cùng major 10 | Servlet/Jakarta APIs và minimum Java khác |
| Cùng nhánh minor | 10.1.6x và một bản 10.1.y khác | Cùng nhánh 10.1.x | Patch fixes/config defaults vẫn có thể khác |
| Cùng exact build | 10.1.x với cùng binary/digest | Runtime container giống mức artifact | JDK/OS/config/dependencies vẫn có thể khác |

Với một WAR sẽ chạy trên Tomcat 10.1.x production, một test dùng Tomcat 9.0 hoặc 11.0 **không thay thế** release gate trên 10.1.x. Ngay cả test dùng 10.1.x nhưng khác patch target, vẫn cần cân nhắc regression tests trên **đúng patch đã chọn triển khai**.

### 2.2. Bản đồ API các dòng Tomcat

| Dòng | Servlet specification | Namespace điển hình | Java tối thiểu theo tài liệu migration |
|---|---|---|---|
| Tomcat 9.0.x | Java Servlet 4.0 | javax.servlet.* | Java 8 |
| Tomcat 10.0.x | Jakarta Servlet 5.0 | jakarta.servlet.* | Java 8 |
| Tomcat 10.1.x | Jakarta Servlet 6.0 | jakarta.servlet.* | Java 11 |
| Tomcat 11.0.x | Jakarta Servlet 6.1 | jakarta.servlet.* | Java 17 |

**Không dùng bảng này thay thế kiểm tra phiên bản hiện đang được hỗ trợ hoặc bản vá bảo mật hiện hành.** Tình trạng support và available patch thay đổi theo thời gian. Trước khi chọn nhánh production cần tham khảo trang chính thức "Which Version Do I Want?" và migration guide của Tomcat tại thời điểm phát hành.

### 2.3. Sai namespace là lỗi cấu trúc, không phải lỗi cấu hình nhỏ

~~~text
WAR được compile với javax.servlet.Filter
                   ↓
Deploy lên Tomcat 10.1, API cần jakarta.servlet.Filter
                   ↓
ClassNotFoundException / NoClassDefFoundError /
ClassCastException / startup failure (tùy đường chạy)
~~~

Việc WAR build xanh với thư viện Servlet API javax trên test classpath **không chứng minh** runtime jakarta của Tomcat 10.1 sẽ nạp được class. Khi di chuyển giữa hai hệ namespace, cần migration thư viện/framework và WAR contract chứ không chỉ thay server.xml hoặc thêm một JAR API không tương thích vào WEB-INF/lib.

### 2.4. Cùng nhánh nhưng khác patch có thể khác gì?

- Bản sửa lỗi HTTP parsing, header/cookie processing, path normalization hoặc multipart.
- Thay đổi behavior/bản sửa ở Servlet/JSP/WebSocket implementation.
- Cảnh báo, mặc định bảo mật, giới hạn resource hoặc thuộc tính config.
- Thay đổi third-party components được Tomcat bundle hoặc class scanning behavior.
- Mối tương tác với JVM, TLS provider và native libraries trong bản phân phối.

Do đó, quản lý ma trận hai chiều: **release của WAR** và **patch của Tomcat/JDK runtime**. Khi nâng riêng patch Tomcat, chạy lại test phù hợp mà không giả định “WAR không đổi thì không thể có regression”.

## 3. Release artifact là đơn vị kiểm thử, không phải thư mục source

### 3.1. Chuỗi bằng chứng

~~~mermaid
flowchart LR
    SRC[Source revision] --> B[Reproducible build]
    B --> W[Immutable WAR + SHA-256]
    W --> E[Test target Tomcat/JDK/config]
    E --> T[Smoke, security, DB, integration]
    T --> G{Release gate PASS?}
    G -->|Có| R[Promote cùng WAR digest]
    G -->|Không| F[Giữ artifact, sửa và rebuild]
~~~

Nếu hệ thống build lại WAR từ source ngay trước production, ngay cả cùng Git commit, kết quả có thể khác do dependency resolution, generated assets, plugin/JDK versions hoặc build timestamps. **Không tự suy rằng hai WAR cùng Git SHA là cùng artifact bytes.** Cách chặt chẽ là kiểm thử một WAR checksum đã biết và promote chính bytes đó.

### 3.2. Ghi metadata tối thiểu

| Nhóm | Giá trị cần lưu |
|---|---|
| Source | Git commit/tag, branch, thay đổi build dependencies |
| Build | JDK, Maven/Gradle, build plugins, dependency lock/BOM |
| WAR | Tên artifact, SHA-256, kích thước, manifest/build version |
| Target Tomcat | Nhánh 10.1.x, exact patch/build/binary digest |
| JVM | Vendor, exact JDK version, JVM options và GC |
| Deployment | Context path, Host, config descriptors, deploy mode |
| Runtime | CATALINA_HOME/BASE, OS/container image/digest, Connector/TLS |
| Services | Database type/version, JNDI Resource, auth provider/stubs |
| Result | Test suite/version, pass/fail, timing, trace/log locations |

Lưu metadata cùng CI release record hoặc deployment manifest, không chèn password/secret vào manifest. Khi có lỗi production, metadata này cho phép tái hiện **cùng một cặp WAR/runtime** thay vì đoán từ tên image tag.

### 3.3. Cách tính checksum sau build

Trên máy build Linux có sha256sum:

~~~bash
sha256sum target/inventory.war
~~~

Trong PowerShell có thể dùng Get-FileHash với SHA256; không bắt buộc dùng sha256sum trên Windows. Tên target/inventory.war chỉ là ví dụ, phải chọn đường output đúng Maven/Gradle project. Kiểm tra lại hash sau khi artifact được upload/download qua registry/artifact store, không chỉ trước khi upload.

### 3.4. Source build test và WAR test là hai phép thử khác nhau

Một unit test gọi Java method hoặc Servlet.doGet bằng mock có thể kiểm tra logic nghiệp vụ. Nhưng chỉ có WAR test mới thực sự kiểm tra **artifact packaging, container classloading, descriptor/annotation registration, HTTP mapping và deployment lifecycle**. Cần giữ cả hai: unit test để phản hồi nhanh, WAR test để kiểm tra container contract, E2E để kiểm tra topology thực.

## 4. Ma trận tương thích cần khóa trước khi chạy

Đặt một hồ sơ "target deployment contract" thay vì nói chung "chạy trên Tomcat".

### 4.1. Ví dụ target contract

~~~yaml
# Dữ liệu minh họa; không phải file cấu hình bắt buộc của Tomcat.
application: inventory
artifact: inventory.war
artifact_sha256: "SHA256_TU_BUILD"
target_context: /inventory
tomcat_branch: "10.1.x"
tomcat_exact_version: "VER_DA_DUOC_PHE_DUYET"
java_vendor: "VENDOR_DA_CHON"
java_version: "17.x"
environment: staging
deployment_mode: "WAR_to_external_Tomcat"
connector:
  protocol: http
  port: 8080
  behind_reverse_proxy: true
database:
  engine: PostgreSQL
  version: "BAN_DUOC_CHON"
session:
  strategy: local_or_cluster_or_external
~~~

Đoạn YAML là **mẫu trình bày metadata**, không phải lời khuyên lưu password/JDBC secret tại đây. Phải dùng image digest/binary checksum cho Tomcat nếu quy trình cần reproducibility; một Docker tag như tomcat:10.1 trỏ tới bản vá thay đổi theo thời gian.

### 4.2. Các trục cần so khớp

| Trục | Nếu không khớp, test có thể bỏ sót |
|---|---|
| Tomcat branch/exact patch | API/mapping/behavior fixes và regression theo patch |
| Java vendor/version | Bytecode, TLS providers, GC, reflection, JVM flags |
| Servlet/Jakarta versions | Namespace, removed APIs, binary linkage |
| WAR bits và runtime JARs | ClassNotFound, NoSuchMethod, duplicate APIs |
| Context/Host descriptors | Mapping, ResourceLinks, cookies, session |
| Connector | Header/body limits, compression, HTTP/2, TLS |
| JNDI/Realm | Authentication/DB resources và driver placement |
| Filesystem/user | WAR unpack, temp, JSP compile, logs, permissions |
| Proxy/LB | Forwarded scheme, redirects, Secure cookies, routing |
| Database | SQL dialect, migrations, constraints, transactions |
| Cluster/session | Failover, sticky affinity, serialized state compatibility |

Không cần clone production data hoặc network secrets để đạt parity; mục tiêu là **tương đương về behavior, phiên bản, giới hạn và trust boundaries** với dữ liệu giả an toàn.

### 4.3. Mức độ parity và ghi rõ khoảng trống

Một test container Tomcat 10.1.x cùng JDK/WAR nhưng chỉ chạy HTTP localhost và không có JNDI/Realm/Proxy có thể PASS. Điều đó chứng minh đường deployment nhỏ này hoạt động, **không** chứng minh production config đầy đủ. Báo cáo phải ghi "đã kiểm tra" và "chưa kiểm tra", không gộp mọi outcome thành một nhãn compatibility duy nhất.

## 5. Một chiến lược kiểm thử nhiều tầng

| Tầng | Mục tiêu | Chi phí tương đối | Gate điển hình |
|---|---|---|---|
| Unit/Component | Logic Java, validation, mapping | Thấp | Mỗi commit |
| Embedded Servlet/Tomcat | HTTP request thật qua Tomcat API/config đã chọn | Thấp-vừa | Mỗi PR |
| WAR on exact target branch | Artifact packaging + target container lifecycle | Vừa | Release candidate |
| WAR + real DB/JNDI/Realm | End-to-end server integration với phụ thuộc quan trọng | Vừa-cao | Release gate |
| Proxy/TLS/cluster deployment | Nginx/HAProxy, certificates, affinity, failover | Cao | Staging trước rollout |
| Performance/soak/canary | Capacity, memory, latency, lifecycle leaks | Cao | Risk-based/major change |

Đây là cách xây **nhiều bằng chứng bổ sung**. Không ép mọi test chạy trên cả cụm HA cho mỗi commit, nhưng cũng không cho phép một unit test xanh thay thế WAR deployment gate khi chuẩn bị phát hành.

### 5.1. Những lỗi các tầng khác nhau phát hiện

- Unit test: phép tính VAT/validation sai.
- Embedded Servlet test: Filter response header hoặc Servlet mapping đăng ký programmatically sai.
- WAR deployment test: web.xml, classloader, annotations, JAR packaging hoặc listener init lỗi.
- Real DB test: JDBC URL/JNDI, driver, migrations, SQL types hoặc transaction boundaries sai.
- Proxy/TLS test: Location sai scheme, Secure cookie mất hoặc request-size limit khác.
- Cluster test: session replication lag, rolling deploy class compatibility, failover route.
- Soak test: Metaspace/classloader retention sau redeploy và heap/threads tăng theo thời gian.

**Mục đích của bài này là WAR deployment test trên đúng nhánh Tomcat**, đồng thời chỉ ra khi nào bắt buộc mở rộng sang các tầng bên ngoài để bảo đảm release contract.

## 6. Chọn môi trường Tomcat kiểm thử

### 6.1. Ba cách dựng target runtime

| Cách | Khi phù hợp | Cần chú ý |
|---|---|---|
| Tomcat binary distribution riêng trên VM/CI agent | Muốn kiểm tra scripts, CATALINA_BASE, server.xml, service user | Cô lập instance/ports/work/logs, cleanup |
| Official Tomcat container image | Muốn CI tạo/bỏ môi trường nhanh, cố định runtime image | Pin exact version/digest, inject config, map ports |
| Tomcat instance staging được quản lý | Muốn kiểm tra LB/JNDI/Realm/OS/proxy gần production | Có isolation, không deploy đè ứng dụng dùng chung |

Một Tomcat nhúng được khởi tạo bằng new Tomcat() và addContext có thể không chạy deployment descriptors đầy đủ như một WAR trên Tomcat phân phối riêng. Với mục tiêu bài này, **khởi chạy chính Tomcat distribution/official image rồi triển khai WAR artifact** là ưu tiên. Nếu dùng embedded addWebapp để test WAR, vẫn cần ghi rõ những phần không tương đương với server.xml/Context/config của production.

### 6.2. CATALINA_HOME và CATALINA_BASE

CATALINA_HOME là binaries/shared libraries của một Tomcat release. CATALINA_BASE là cấu hình và runtime data của instance: conf, logs, temp, work, webapps.

~~~text
/opt/apache-tomcat-10.1.x/  <- CATALINA_HOME
/srv/tomcat-tests/run-123/ <- CATALINA_BASE
  conf/
    server.xml
    web.xml
    catalina.properties
    context.xml
    logging.properties
  webapps/
    inventory.war
  logs/
  temp/
  work/
~~~

Đây là cấu trúc minh họa. Tomcat BASE cần các file cấu hình bắt buộc hợp lệ, không chỉ tạo một thư mục rỗng. Nếu kiểm thử binary deployment giống production, chuẩn bị BASE theo config được version-control (secrets cấp riêng), không sao chép nguyên CATALINA_BASE production chứa JNDI credentials hoặc private keys vào CI.

### 6.3. Isolation thật là gì?

Mỗi job nên có:

- Một BASE/work/temp/logs riêng, không dùng chung giữa các build song song.
- Port được cấp phát hoặc phân vùng rõ, không hardcode một cổng đang chạy ứng dụng khác.
- WAR đúng hash trong một thư mục deploy kiểm soát.
- Database/schema và test fixtures riêng, hoặc shared service có namespace isolation.
- Credentials test và quyền filesystem tối thiểu.
- Giới hạn CPU/RAM/disk và timeout cleanup.
- Cách thu logs, exit codes và bundle evidence khi thất bại.

Không deploy file WAR thử nghiệm vào Host appBase production chỉ vì đường dẫn đó đang dễ truy cập. Một test có thể vô tình kích hoạt autoDeploy và khiến application thật bị thay thế.

### 6.4. Exact target build và việc pin image

Các image tags dạng tomcat:10.1 hoặc tomcat:10.1-jdk17-temurin có thể được cập nhật khi upstream ra patch mới. Với CI release gate muốn tái hiện:

~~~text
TARGET_TOMCAT_BRANCH=10.1.x
TARGET_TOMCAT_EXACT_VERSION=<ban-va-da-chon>
TARGET_IMAGE_DIGEST=<sha256-digest-trusted>
TARGET_JDK_VENDOR=<vendor>
TARGET_JDK_VERSION=<exact-build>
~~~

Ví dụ trên là bảng giá trị logic; không trực tiếp chạy như một EnvironmentFile. Trong Docker/Testcontainers, chọn image từ approved registry và kiểm tra image digest; cùng tag nhưng digest đổi thì cần test lại. Việc pin digest không bỏ nghĩa vụ cập nhật các bản vá bảo mật và quét image.

### 6.5. Runtime configuration khác test tool configuration

Tomcat test runtime thường có **JVM server process** riêng với process chạy Maven/Gradle/JUnit. Maven có thể chạy Java 21, nhưng WAR deploy lên Tomcat dùng JDK 17. Kiểm tra cả hai runtime; đừng kết luận từ mvn -version rằng JVM bên trong Tomcat image cũng là Java 21.

## 7. Kiểm tra WAR archive trước khi triển khai

### 7.1. Kiểm tra file và archive integrity

~~~bash
test -s target/inventory.war
sha256sum target/inventory.war
unzip -t target/inventory.war
jar tf target/inventory.war
~~~

Lệnh unzip -t kiểm tra archive ZIP integrity cơ bản, **không** chứng minh các classes có thể load. jar tf cho phép xem cấu trúc, không thực thi Servlet initializer. Trên Windows dùng tools tương đương. Không giải nén một WAR từ nguồn không tin cậy lên filesystem tùy ý; kiểm tra provenance, signature/digest và giới hạn file size trước.

### 7.2. Cấu trúc WAR cần quan sát

~~~text
inventory.war
  META-INF/
    MANIFEST.MF
    context.xml             # Chỉ khi ứng dụng chủ đích đóng gói Context descriptor
  WEB-INF/
    web.xml                 # Có thể không tồn tại nếu app dùng registration/annotations
    classes/
      com/example/...
    lib/
      app-dependency-*.jar
  static/
  ...
~~~

Đây là bố cục ví dụ; ứng dụng không JSP hoặc không có META-INF/context.xml vẫn hoàn toàn hợp lệ. Một Spring Boot executable WAR có thể có thêm các thư mục đặc thù và nested launcher classes. Đừng áp một cấu trúc giả vào mọi WAR; hãy đối chiếu đặc tả Servlet và framework/packaging thực tế.

### 7.3. Kiểm tra thiếu hoặc thừa thư viện

Những điều cần xem:

- WAR có code application và runtime dependencies cần thiết trong WEB-INF/classes và WEB-INF/lib không?
- Jakarta Servlet API có vô tình bị đóng gói thành một bản khác với Tomcat container API không?
- JDBC driver do Tomcat JNDI tạo DataSource có được đặt ở classloader phù hợp không?
- Logger bridges, SLF4J bindings hoặc JSON libraries có duplicate versions không?
- Các JAR dành riêng compile/test (Mockito, JUnit, Testcontainers) có lọt vào WAR production không?
- Có jar chỉ dùng Java 21 bytecode trong khi Tomcat process dùng Java 17 không?
- File cấu hình có hardcode localhost/production credentials hoặc profile sai không?

Trong WAR deploy lên external Tomcat, dependency Jakarta Servlet API thường có Maven scope provided. Tuy nhiên một số libraries có namespace jakarta.* mà **Tomcat không cung cấp** (ví dụ persistence/JAX-RS implementation) cần được đóng gói hoặc cung cấp riêng theo contract, không đánh dấu tất cả Jakarta dependencies là provided.

### 7.4. Manifest và checksum không thay thế nhau

Một MANIFEST.MF ghi Implementation-Version=1.2.3 hữu ích nhưng không xác định duy nhất bytes nếu có rebuild không deterministic. SHA-256 giúp xác minh đúng artifact đi qua pipeline; hash **không** chứng minh artifact an toàn hay functional. Phải kết hợp provenance/signature, dependency scan, test runtime và manual approval đúng chính sách.

### 7.5. ZIP slip và archive policy

WAR là ZIP archive; nếu xây pipeline giải nén thủ công, cần chống entries chứa đường dẫn traversal hoặc absolute paths, giới hạn extracted size và số files để tránh ZIP bomb. Sử dụng Tomcat deployment với artifact đã được kiểm duyệt thay vì viết một unzip script chạy với quyền root trên arbitrary uploaded WAR.

### 7.6. Kiểm tra bytecode version

Java class file major version phản ánh minimum runtime có khả năng load bytecode:

| Java | Class file major version |
|---:|---:|
| 8 | 52 |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |

Khi WAR build bằng javac 21 nhưng chạy trên JDK 17, class major 65 gây UnsupportedClassVersionError. Dùng javap -verbose cho class nghi vấn hoặc build tool compiler release configuration; kiểm tra cả **transitive JAR dependencies**, không chỉ application classes.

Nếu ứng dụng build bằng JDK 21 với --release 17, cần đảm bảo các Java APIs và thư viện runtime tương thích với Java 17; class version 61 là điều kiện quan trọng nhưng chưa bảo đảm toàn bộ behavior.

## 8. Tomcat deploy: appBase, Context path và phiên bản song song

### 8.1. Deployment trên lúc khởi động

Theo Tomcat deployer guide, Host có appBase, thường là thư mục webapps của CATALINA_BASE. Khi deployOnStartup=true, Tomcat có thể triển khai Context descriptors, exploded webapps và WARs từ appBase theo quy tắc riêng.

Ví dụ:

~~~text
CATALINA_BASE/webapps/inventory.war
                         ↓
Context path /inventory (khi không có descriptor/config đặc biệt)
                         ↓
GET http://127.0.0.1:8080/inventory/health/ready
~~~

Đường URL trong ví dụ là endpoint giả định do ứng dụng tự tạo. Không coi /health/ready là endpoint built-in của Tomcat. Nếu WAR được tên ROOT.war, Context root có thể là ""; nếu có versioned WAR filename hoặc Context descriptor riêng, cách suy tên/path cần theo chính xác quy tắc Tomcat.

### 8.2. deployOnStartup, autoDeploy và unpackWARs

| Host option | Hành vi liên quan test |
|---|---|
| deployOnStartup | Có scan/deploy apps khi Tomcat khởi động |
| autoDeploy | Có phát hiện deployment changes khi Tomcat đang chạy |
| unpackWARs | Có giải nén WAR vào thư mục exploded |
| deployXML | Cho phép ứng dụng sử dụng Context descriptor theo policy |
| appBase | Thư mục nền cho Host deployments |

Cùng WAR có thể cần quyền filesystem khác nếu unpackWARs=true. Nếu production đặt webapps read-only và pre-extract artifact, còn CI để Tomcat tự unpack, việc test pass chỉ chứng minh mô hình CI. Phải kiểm tra **mô hình deployment giống mục tiêu** khi bản phát hành phụ thuộc quyền và thư mục runtime.

### 8.3. Không dùng autoDeploy một cách vô tình

Đang test mà copy file WAR vào appBase của Tomcat đang phục vụ ứng dụng thật có thể dẫn đến Context reload/redeploy tự động, mất in-flight requests/session hoặc làm hai pipeline tranh nhau thay artifact. Để test nhất quán:

1. Khởi động một target Tomcat hoàn toàn riêng.
2. Cấp artifact vào vị trí kiểm soát trước startup, hoặc dùng deployer API đã được bảo vệ.
3. Quyết định rõ deployOnStartup/autoDeploy/unpackWARs theo target.
4. Chờ Context thực sự ready; không chờ sleep mù quáng.
5. Khi kết thúc, dừng/loại bỏ **đúng instance test**, không xóa nhầm WAR dùng chung.

### 8.4. Tomcat Manager: tiện nhưng cần bảo vệ

Tomcat Manager có text API như /manager/text/deploy và /manager/text/list nếu Manager application đã được cài và user có role manager-script. Đây là một giao diện quản trị nhạy cảm. Trên môi trường test riêng có thể dùng nó để tự động deploy và lấy kết quả FAIL/OK, nhưng không expose Manager ra Internet hoặc cấp manager-script cho application user.

Trong nhiều CI jobs, **copy WAR vào clean appBase rồi startup** đơn giản và ít quyền hơn việc bật Manager. Nếu bắt buộc dùng Manager, dùng network isolation/TLS, credentials ngắn hạn, role tối thiểu, không log password và kiểm tra status/body response của mỗi command.

### 8.5. Context descriptor và pathname

Một ứng dụng có thể định nghĩa META-INF/context.xml hoặc config descriptor ở CATALINA_BASE/conf/Catalina/localhost/inventory.xml. Những file này có thể thay đổi docBase, JNDI Resources, session Manager, valves và path. Khi kiểm tra WAR:

- Ghi rõ descriptor nào được phép/được dùng ở target.
- Đọc behavior của deployXML/copyXML theo Tomcat version.
- Không tin một Context descriptor do WAR không được kiểm soát tự quyết định shared resources hoặc file paths.
- Kiểm chứng Context thực sự được deploy với **tên/path** mong muốn.

Không đặt Context path trong server.xml theo cách gây double deployment khi có WAR cùng tên trong appBase mà không hiểu Host rules.

### 8.6. Parallel deployment versioned WAR

Tomcat hỗ trợ parallel deployment thông qua version naming convention, chẳng hạn ứng dụng có các bản đánh version được chọn theo session routing semantics. Điều này khác với việc **nâng patch Tomcat 10.1.x**: một thứ là **phiên bản WAR/Context**, thứ kia là **phiên bản servlet container**.

Nếu production dùng parallel deployment, test đúng versioned Context filename, session behavior, route switching và xử lý session objects giữa hai WAR versions. Một WAR inventory.war đơn lẻ trong test không chứng minh toàn bộ parallel deployment workflow an toàn.

## 9. Config/runtime parity có ảnh hưởng lớn nhất

### 9.1. server.xml và Connector

Một WAR có thể chạy khác vì các Connector properties:

- HTTP/HTTPS port và bind address.
- maxThreads, maxConnections, acceptCount và connectionTimeout.
- maxHttpRequestHeaderSize, maxParameterCount và request body parsing limits.
- Compression, keep-alive, character encoding, allowTrace.
- HTTP/2 UpgradeProtocol, ALPN và TLS provider.
- RemoteIpValve để xử lý forwarded headers từ proxy được tin.

Không bật toàn bộ production ports hoặc certificates trên một CI agent. Mục tiêu là dùng **giá trị tương đương về behavior/limits** trong môi trường an toàn, còn public TLS/proxy cần test riêng với topology thích hợp.

### 9.2. Host, Engine và access logs

Host/Engine config có thể ảnh hưởng virtual host mapping, appBase, jvmRoute, AccessLogValve, security valves và classloading. Test HTTP tới localhost default Host chưa chắc chứng minh production Host header hoặc Context routing đúng. Nếu ứng dụng yêu cầu multiple domains, thiết lập Host/headers và assert kết quả.

### 9.3. Realm và authentication

Container-managed BASIC/FORM/CLIENT-CERT auth phụ thuộc Realm, web.xml security constraints và Connector/TLS. Nếu test chỉ gọi Servlet public endpoint và không tạo Realm, không thể kết luận role-based authorization hoạt động. Dùng test accounts/Realm tương ứng hoặc test integration với hệ auth staging được phép.

### 9.4. JNDI Resource và shared libraries

WAR có thể lookup java:comp/env/jdbc/Inventory, nhưng Tomcat Context resource chỉ có ở production CATALINA_BASE. Một test deployment thiếu Resource có thể startup fail ngay hoặc tại request đầu tiên; ngược lại test tự inject DataSource bằng code **không chứng minh** Tomcat JNDI name/mapping đúng.

Với Tomcat-managed connection pools, kiểm tra Resource config, factory class, JDBC driver placement tại Common/Webapp classloader phù hợp, pool properties và quyền credential. Dùng database test/staging, không sao chép production password sang CI.

### 9.5. application profile và configuration precedence

Biến APP_ENV, SPRING_PROFILES_ACTIVE, JAVA_OPTS/CATALINA_OPTS và setenv.sh/systemd EnvironmentFile có thể quyết định profile, logger, backend URL và feature flags. Một WAR identical hash nhưng chạy trên profile khác vẫn có behavior khác. Test nên log **profile identifier an toàn** và các options quan trọng đã có hiệu lực; không in full environment hoặc secrets.

### 9.6. Native library/JNI/JDK crypto

Một app sử dụng native compression, OpenSSL-backed TLS, image processing hoặc Kerberos có thể hoạt động khác giữa JDK/OS distributions. Tomcat 10.1.x branch parity chưa đủ nếu production sử dụng native stack khác. Với tính năng đó, chọn image/JDK/vendor/architecture tương thích và thêm mục kiểm thử tương ứng; ghi rõ việc **không** cover native integration nếu staging thiếu thành phần đó.

## 10. Một quy trình WAR smoke test trên Tomcat độc lập

Đây là mô hình thử trong **staging/CI instance được phép**. Không áp dụng lên production Host hoặc service Tomcat khác. Các đường dẫn, port và endpoint cần thay đúng môi trường được quản lý, tránh thao tác xóa/thay WAR khi chưa xác nhận đường đích.

### 10.1. Các điều kiện trước test

Giả sử đã được hệ thống chuẩn bị sẵn:

~~~text
WAR under test: /ci/artifacts/inventory.war
Tomcat HOME:    /opt/ci/apache-tomcat-10.1.x
Tomcat BASE:    /ci/work/tomcat-inventory-run-001
JDK:            /opt/ci/jdk-17
Connector:      127.0.0.1:18080
Context:        /inventory
Readiness URL:  http://127.0.0.1:18080/inventory/health/ready
~~~

Các giá trị chỉ minh họa, **không phải đường dẫn hay endpoint đã được kiểm tra có tồn tại**. Trên runner thật cần tạo BASE hợp lệ, inject server.xml/test credentials, sử dụng port được cấp phát để tránh trùng job và chuẩn bị cleanup khi bị lỗi.

### 10.2. Verify đúng Tomcat branch và Java

~~~bash
/opt/ci/apache-tomcat-10.1.x/bin/catalina.sh version
/opt/ci/jdk-17/bin/java -version
sha256sum /ci/artifacts/inventory.war
~~~

Không xem tên folder apache-tomcat-10.1.x là bằng chứng version thực; gọi chính script/binary và lưu output. Khi test dùng container, xác minh image digest, Java runtime bên trong container và startup log; Java version của CI host không nhất thiết giống Java trong container.

### 10.3. Đặt WAR trong appBase được kiểm soát

~~~bash
install -m 0644 \
  /ci/artifacts/inventory.war \
  /ci/work/tomcat-inventory-run-001/webapps/inventory.war
~~~

Lệnh chỉ được chạy sau khi base directory là thư mục test đã provision và người thực thi có quyền. Nếu target Host/appBase đặt ở vị trí khác hoặc Context descriptor trỏ docBase riêng, phải dùng đúng path. Không dùng recursive delete trên một folder suy ra từ biến chưa validate.

### 10.4. Kiểm tra XML container trước khi chạy

~~~bash
CATALINA_HOME=/opt/ci/apache-tomcat-10.1.x \
CATALINA_BASE=/ci/work/tomcat-inventory-run-001 \
JAVA_HOME=/opt/ci/jdk-17 \
  /opt/ci/apache-tomcat-10.1.x/bin/catalina.sh configtest
~~~

configtest giúp kiểm tra phần cấu hình Tomcat ở mức parser/startup configuration mà command hỗ trợ. Nó **không** thực thi mọi request, không đảm bảo tất cả webapp listeners khởi tạo thành công, không kết nối mọi dependency và không thay thế deployment smoke test.

### 10.5. Khởi động, đọc lỗi, xác minh Context

Trong CI có process supervisor/cleanup riêng, có thể khởi chạy Tomcat foreground bằng catalina.sh run và capture stdout/stderr vào log pipeline. Trên VM staging có systemd, dùng systemctl để quản lý process tương ứng. **Đừng** thêm startup.sh vào một script rồi bỏ mặc PID; một test bị fail phải vẫn dừng được Tomcat instance của chính nó.

Sau khi start, cần hai loại điều kiện:

1. **Process/Connector health:** main JVM sống, port bind, startup logs không có lỗi fatal.
2. **Application readiness:** đúng Context /inventory đã start, Servlet/filter/listener quan trọng init thành công và endpoint readiness trả kết quả mong muốn.

Một test runner nên chờ readiness bằng **polling có deadline**, ví dụ thử lại trong tối đa 90 giây, không dùng sleep 60 giây cố định rồi giả định ứng dụng luôn sẵn sàng. Nếu hết deadline, thu logs và fail pipeline; không bỏ qua để test tiếp khi server chưa ready.

### 10.6. Gửi request HTTP thật

~~~bash
curl --fail --silent --show-error \
  --max-time 5 \
  --output /dev/null \
  --write-out 'http_code=%{http_code}\n' \
  http://127.0.0.1:18080/inventory/health/ready
~~~

Ví dụ dùng curl trên Linux và giả định readiness trả 2xx. **curl --fail** khiến command fail với HTTP 4xx/5xx, nhưng một 3xx redirect hoặc status 204 có thể vẫn được xử lý theo rule riêng; để kiểm tra chính xác, phải assert status, headers và body theo hợp đồng của ứng dụng.

Nếu endpoint trả 200 dù chưa kết nối DB hoặc Context còn initializing, test này có thể false positive. Thiết kế readiness rõ và bổ sung integration requests cho những dependency đã cam kết.

### 10.7. Kết thúc và dọn môi trường

Teardown cần:

- Dừng đúng JVM/Tomcat instance được khởi tạo, theo supervisor/systemd/container runtime.
- Đóng client sockets, DB fixtures, mock services và background tasks.
- Lưu logs và diagnostic artifacts theo mức quyền/retention.
- Xóa hoặc dispose chỉ **test-owned** BASE/container/database, không xóa bất kỳ Tomcat application đang phục vụ nào.
- Đảm bảo no port listener hoặc orphan Java process còn lại sau test.

Không để một integration test fail làm các CI jobs sau gặp BindException do process cũ vẫn chiếm cổng.

## 11. Chứng minh Context đã deploy thành công

### 11.1. Những mốc cần phân biệt

~~~mermaid
flowchart TD
    A[Tomcat JVM process started] --> B[Connector bound]
    B --> C[Host finds WAR or Context descriptor]
    C --> D[WAR unpack / class scanning]
    D --> E[ServletContainerInitializer / listeners / filters initialized]
    E --> F[Context reports started]
    F --> G[HTTP readiness checks]
    G --> H[Business integration requests]
~~~

Các mốc có thể đan xen hoặc song song tùy Tomcat configuration. Sơ đồ biểu diễn **mức bằng chứng tăng dần**, không định nghĩa thứ tự tuyệt đối của mọi startup callback. Mốc "Connector bound" có thể xảy ra dù một Context fail; vì vậy không stop ở bước B.

### 11.2. Những failure mà process health không phát hiện

- web.xml parse fail hoặc Servlet API version không khớp.
- ServletContainerInitializer ném exception, filter/listener class missing.
- Spring ApplicationContext fail nhưng JVM còn sống phục vụ Context khác.
- JNDI Resource không tồn tại hoặc JDBC credentials sai.
- JSP compilation bị lỗi chỉ khi request đầu tiên.
- Authentication Realm/roles sai nhưng public health vẫn 200.
- WAR giải nén chưa hoàn tất hoặc filesystem không cho ghi.

### 11.3. Readiness endpoint không có sẵn trong Tomcat

Tomcat không tự tạo endpoint /inventory/health/ready. Nếu ứng dụng dùng Spring Boot Actuator, endpoint có thể là /actuator/health hoặc readiness group path theo config, nhưng đường dẫn/điều kiện khác nhau. Khi thiết kế smoke test, chọn **một endpoint thật** đã được ứng dụng cam kết và có quyền truy cập phù hợp.

Liveness nên phản ánh JVM/app process có thể tiếp tục hoạt động, còn readiness phản ánh ứng dụng có thể nhận traffic theo policy. Không làm liveness fail vì một remote DB tạm unavailable khiến hệ orchestrator restart toàn bộ nodes và tạo outage lớn hơn.

### 11.4. Kiểm tra deployment logs

Tomcat có JULI logs ở CATALINA_BASE/logs, stdout/stderr của catalina.sh run hoặc journal/container log tùy triển khai. Bằng chứng cần:

- Tomcat exact version và Java runtime trong startup logs.
- Host deployer đã tìm đúng WAR/path.
- Không có deployment-specific ERROR/SEVERE với root cause.
- ServletContextListener, framework init, JNDI và filter bootstrap thành công.
- Endpoint test trả contract; startup log success chưa thay request test.

Không kiểm tra bằng cách grep “SEVERE” rồi tự động coi mọi test fail: có thể có expected negative test hoặc thư viện log một sự kiện không ảnh hưởng; ngược lại một startup failure có thể nằm ở log khác. Kết hợp Context state, exception capture và assertions có chủ đích.

### 11.5. Manager text API và quyền

Trong **test-only Tomcat** đã bật Manager với quyền phù hợp, /manager/text/list có thể hiển thị apps và state. Nhưng việc Manager trả "running:true" không chứng minh database/API contracts. Không mở Manager ra public chỉ để CI đọc state; nếu không cần Manager, dùng direct HTTP checks và JMX nội bộ đã được bảo vệ.

## 12. Servlet, Filter và Listener phải được test từ WAR thực

### 12.1. Test chính xác web.xml và annotation discovery

Nếu deploy WAR có:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
          https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <display-name>Inventory</display-name>
    <session-config>
        <session-timeout>30</session-timeout>
    </session-config>
</web-app>
~~~

Đây là ví dụ descriptor hợp lệ cho nhánh Servlet 6.0, nhưng nhiều ứng dụng dùng annotations hoặc framework registration không cần web.xml. **Không thêm một web.xml giả trong test làm khác artifact production**. Kiểm tra chính WAR đã build, bao gồm ServletContainerInitializer, web-fragment.xml và metadata-complete behavior nếu có.

### 12.2. Test Servlet mapping/context path

| Request | Kỳ vọng minh họa |
|---|---|
| GET /inventory/api/items | 200 và schema đúng |
| GET /inventory/api/items/unknown | 404 theo API contract |
| GET /api/items | 404 nếu app chỉ ở /inventory |
| POST /inventory/api/items với JSON hợp lệ | 201/202 theo contract |
| POST sai Content-Type | 400/415/422 theo API contract |
| TRACE/unsupported methods | Được xử lý theo security/method policy |

Không hardcode mọi endpoint phải trả status cố định của Tomcat. Một framework có thể map errors bằng ControllerAdvice hoặc ErrorPage; mục tiêu test là **contract người dùng/khách hàng** chứ không phụ thuộc message string của một exception.

### 12.3. Test Filter order và dispatcher types

Một ứng dụng có SecurityFilter → CorrelationFilter → Servlet. Hãy kiểm tra cả đường thành công và đường lỗi; xác minh:

- Security Filter chạy trên URL/method đã khai báo.
- Role checks trả 401/403 đúng và không lộ dữ liệu.
- Correlation ID được đưa vào response/log theo contract.
- Exception/Error dispatch có mappings mong muốn.
- Async dispatch được cấu hình DispatcherType.ASYNC và asyncSupported khi cần.

Nếu unit test tự gọi doFilter bằng mocks, nó không xác minh Tomcat đã **đăng ký** Filter vào đúng mapping hoặc web.xml version.

### 12.4. ServletContextListener và startup failure

ServletContextListener có thể mở cache, cấu hình clients hoặc kiểm tra DB. Một exception lúc contextInitialized có thể làm Context fail trong khi Tomcat JVM vẫn running. Test phải intentionally verify:

- Happy path: resources sẵn sàng, endpoint hoạt động.
- Dependency lỗi: startup/readiness fail có cause rõ, không trả 200 sai.
- Khi Context stop/undeploy: scheduler, JDBC pool, HTTP client, ThreadLocal resources được cleanup.

### 12.5. Test Servlet initializers và discovery

Frameworks như Spring triển khai thông qua ServletContainerInitializer hoặc WebApplicationInitializer. Một WAR chạy trên external Tomcat có thể khác với main() chạy embedded Boot. Nếu Servlet initializer không được tìm thấy vì JAR packaging/web fragments hoặc classpath isolation, server vẫn start nhưng API có thể 404. Test WAR deployment phải phát hiện điều đó qua **real Servlet registration**.

### 12.6. Encoding và đường dẫn lạ

Test Unicode trong path/query/form, percent-encoded slashes/backslashes, semicolon path parameters khi relevant, Content-Type charset và path traversal attempts. Những hành vi này chịu influence của Tomcat Connector version/config và framework routing. Thay vì chỉ assert “request bị reject”, xác minh request không vượt authorization boundaries hoặc đọc file ngoài phạm vi.

## 13. Kiểm thử HTTP contract có ý nghĩa

### 13.1. Assert status, header, body và side effect

| Thành phần | Cần khẳng định | Điểm cần tránh |
|---|---|---|
| Status | 200/201/204/4xx/5xx theo API | Coi mọi 200 là thành công nghiệp vụ |
| Content-Type | application/json, charset | So thứ tự parameter/header không quan trọng |
| JSON body | Field, type, schema, error code | So nguyên string JSON khác whitespace |
| Location | Redirect đúng origin/path | Lấy internal Tomcat URL trong redirect |
| Set-Cookie | Secure/HttpOnly/Path/SameSite nếu dùng | Assert raw JSESSIONID cố định |
| Cache-Control | no-store với dữ liệu nhạy cảm | Coi Tomcat tự cấu hình cho mọi Servlet |
| Security headers | Header được app/proxy sở hữu | Test ở sai lớp (localhost vs ingress) |
| DB side effect | Row/transaction/idempotency đúng | Chỉ assert HTTP 200 |
| Log/trace | Request ID và application error | Log Authorization/Cookie/secret |

Đối với async API trả 202, cần kiểm tra job status/result sau đó; không giả định 202 nghĩa là công việc đã hoàn tất. Đối với DELETE trả 204, body rỗng là một phần contract.

### 13.2. Negative cases bắt buộc

- Thiếu Authorization hoặc session cookie.
- Có authentication nhưng không có quyền với tài nguyên.
- Request body thiếu trường bắt buộc, JSON malformed, Content-Type sai.
- Unsupported HTTP method, path không tồn tại.
- Quá giới hạn header/body/parameter count.
- Multipart file quá lớn và filename chứa traversal.
- Request có Unicode/control characters không hợp lệ.
- Client disconnect, timeout/retry, duplicate POST khi nghiệp vụ có side effects.

Không chạy payload fuzzing không giới hạn trên shared CI/production service. Test inputs phải có mức độ/băng thông kiểm soát để không làm hết RAM/disk hoặc gây DoS.

### 13.3. Test error contract, không test text của Catalina exception

Tomcat patch có thể thay đổi wording của stack trace hoặc default error page. Nếu ứng dụng muốn một API lỗi JSON ổn định, test chính status/schema/code. Không ràng buộc build vào một chuỗi exception mặc định không nằm trong public contract, trừ khi đó là mục tiêu specifically khi kiểm thử patch behavior.

### 13.4. Dùng request thật qua HTTP Connector

Các test dùng Java HttpClient, RestAssured, curl hoặc client framework đều có thể phù hợp, miễn là **request đi qua HTTP listener của Tomcat target**. Chỉ gọi trực tiếp một Servlet method bằng mock HttpServletRequest/Response không kiểm tra request parser, Context routing, Filter chain, session cookie hoặc Connector limits.

## 14. Classloader và binary linkage: lỗi WAR hay gặp nhất

### 14.1. Nơi lớp được nạp quyết định behavior

Tomcat tách phần classloader của container và từng web application. Ở mức khái quát:

~~~text
JVM / Bootstrap classes
     |
System + Common classes (Tomcat shared / HOME/lib hoặc BASE/lib)
     |
WebappClassLoader của /inventory
     |-- WEB-INF/classes
     |-- WEB-INF/lib/*.jar
~~~

Hình này là sơ đồ học thuật đơn giản hóa; chi tiết delegation, các packages container luôn ưu tiên, shared/common và classloading order được mô tả chính xác hơn trong Tomcat Class Loader How-To. **Không được suy** rằng WEB-INF/lib có thể thay thế mọi Jakarta Servlet implementation của container chỉ bằng cách đóng gói JAR mới hơn.

### 14.2. Các lỗi phải đọc root cause

| Thông điệp | Một số nguyên nhân khả dĩ |
|---|---|
| ClassNotFoundException | Class không có ở classloader tìm kiếm, packaging thiếu |
| NoClassDefFoundError | Dependency/linkage hoặc lỗi init class ở runtime |
| NoSuchMethodError | Binary ABI version mismatch giữa compile và runtime |
| AbstractMethodError | Interface/implementation compatibility sai |
| ClassCastException | Hai loader nạp cùng class name thành class identity khác, hoặc type mismatch |
| UnsupportedClassVersionError | Bytecode yêu cầu Java mới hơn |
| LinkageError | Duplicate/incompatible definitions hoặc linkage constraints |
| ExceptionInInitializerError | Static initialization throw, thường có nguyên nhân phía sau |
| ServiceConfigurationError | ServiceLoader provider/classpath/service descriptor lỗi |

Đừng chữa tất cả bằng cách copy JAR vào CATALINA_HOME/lib. Điều đó có thể phá isolation giữa webapps, làm một WAR khác lỗi và khiến rollback khó hơn. Xác định dependency *thuộc container hay WAR*, mức scope chính xác và runtime classloader.

### 14.3. JDBC driver/JNDI là trường hợp đặc biệt

Một DataSource được tạo bởi Tomcat JNDI pool có thể cần JDBC driver ở nơi classloader của Tomcat nhìn thấy. Trong khi đó, ứng dụng tự tạo DataSource có thể load driver từ WEB-INF/lib theo framework của nó. Hãy kiểm tra đúng model production; không thêm driver vào cả hai nơi rồi cho rằng chắc chắn an toàn.

### 14.4. Test dependency drift

Trên cùng một WAR hash, chạy:

- Tomcat target patch với bộ libraries được production quản lý.
- Một baseline để đối chiếu khi nâng target patch.
- JDK target exact build.

Kiểm tra startup logs, endpoint/DB functions và dependency tree từ build, không chỉ lỗi trực tiếp. Nếu classloading scan thành công nhưng code path hiếm mới gọi một thư viện, integration suite phải đi vào tính năng đó; startup smoke không đảm bảo mọi class được load sẵn.

## 15. JNDI và database: bài test "WAR chạy được" không thể bỏ qua

### 15.1. Java naming context và Resource

Một WAR có thể dùng:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Inventory");
~~~

Đây là API Java SE JNDI và DataSource; **javax.naming và javax.sql vẫn là tên package đúng** khi dùng Tomcat 10.1/Jakarta Servlet. Không đổi chúng thành jakarta.naming hoặc jakarta.sql. Đây chỉ là ví dụ lookup và cần xử lý NamingException/connection lifecycle trong code thật.

### 15.2. Resource declaration phải đúng mô hình

Ví dụ khai báo resource trong Context descriptor test-only của Tomcat:

~~~xml
<Context>
    <Resource name="jdbc/Inventory"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://test-db:5432/inventory_test"
              username="inventory_test"
              password="INJECT_SECURELY"
              maxTotal="12"
              maxIdle="4"
              maxWaitMillis="3000" />
</Context>
~~~

Đây là **cấu trúc tham khảo** cho một JDBC pool theo implementation/config Tomcat, không phải credential thật hoặc chính sách có thể copy trực tiếp vào production. Property support của resource factory/pool tùy Tomcat module; cần kiểm tra DataSource factory đang dùng, driver được load đúng và test DB host reachable. Thay giá trị password bằng secret injection được phê duyệt, không commit vào WAR/config versioned.

### 15.3. Real database hay fake database?

| Mục tiêu test | Phương án phù hợp |
|---|---|
Mapping HTTP/Filter logic, không cần SQL | Fake repository |
| Kiểm tra migration/SQL types/locks/unique indexes | DB engine thật dạng staging/container |
| Kiểm tra Tomcat JNDI Resource | Context descriptor thật + DataSource thật/test |
| Test khi DB unreachable | Stub fault/cắt kết nối trên test-only DB |
| Performance SQL under load | Dedicated performance environment |

Nếu production dùng PostgreSQL, H2 có thể không tái hiện JSONB, locking, collation, sequence behavior, query planner và transaction isolation. Một WAR test với H2 vẫn hữu ích nhưng không chứng minh PostgreSQL integration.

### 15.4. Test cases quan trọng

- Resource name có đúng java:comp/env/jdbc/Inventory không?
- JDBC driver thực có thể được Tomcat load không?
- Pool tạo connection thành công, authentication đúng và không leak sau requests?
- Migrations chạy đúng version và schema sạch?
- Foreign key/unique/transaction semantics đúng?
- Query timeout, pool exhaustion và retry được map thành error contract?
- Shutdown/undeploy đóng pool hoặc cleanup theo owner/lifecycle?

**Một API health trả 200 khi DB connection còn chưa được mở** có thể làm test deployment pass sai. Nếu database là dependency thiết yếu, readiness phải kiểm tra nó theo policy không quá tốn tài nguyên, đồng thời test một transaction thực ở bước integration.

### 15.5. WAR deployment khác Spring Boot injection

Nếu WAR production dựa vào JNDI Container resource nhưng unit test/Spring Boot integration dùng application.properties tạo datasource tự động, hai test đang xác minh hai đường cấu hình khác nhau. Release gate cần ít nhất một case chạy **đúng đường JNDI** hoặc tài liệu hóa rõ production không dùng JNDI.

## 16. Session, cookies và tính đúng của trạng thái

### 16.1. Session qua nhiều requests

Khi ứng dụng sử dụng HttpSession, test phải gửi lại cookie của request trước:

~~~bash
# Cookie jar chỉ dành cho môi trường test được kiểm soát.
curl --silent --show-error \
  --cookie-jar ./inventory-cookies.txt \
  http://127.0.0.1:18080/inventory/test/session-counter

curl --silent --show-error \
  --cookie ./inventory-cookies.txt \
  http://127.0.0.1:18080/inventory/test/session-counter
~~~

Đường /test/session-counter là endpoint minh họa và **chỉ nên được deploy trong fixture staging**, không mở endpoint diagnostics trong WAR production ngoài chủ đích. Cookie jar có JSESSIONID nên là credential; phải bảo vệ permission và xóa đúng file test khi xong, không đưa vào CI artifacts công khai.

### 16.2. Assertions nên có

- Client A giữ session qua hai requests; client B dùng cookie jar khác không nhìn state của A.
- Session timeout/invalidate hoạt động theo policy.
- Login có session ID rotation/changeSessionId nếu flow yêu cầu chống session fixation.
- Cookie Path phù hợp /inventory, Secure/HttpOnly/SameSite theo HTTPS/security policy.
- Logout không để session cũ tiếp tục có quyền khi security policy yêu cầu.
- Session attributes phục hồi đúng trên node mới nếu production có replication/external session store.

Một WAR test trên **một** Tomcat target chỉ chứng minh local session behavior; không tự chứng minh tính sẵn sàng của DeltaManager/BackupManager hay session affinity trên LB.

### 16.3. Những lỗi trong rolling deployment

WAR v1 tạo Serializable session DTO; WAR v2 đổi serialVersionUID, package, field type hoặc business semantics. Khi hai versions chạy đồng thời, failover có thể xuất hiện InvalidClassException hoặc một trạng thái deserialize được nhưng không còn hợp lệ. Một test một bản WAR/với một node chưa cover được.

Nếu production dùng parallel deployment hoặc rolling upgrade, thêm test **v1→v2 và v2→v1**, xử lý logout/cart/auth và session expiration. Đừng chỉ thử login mới trên version mới rồi cho rằng mọi session cũ an toàn.

### 16.4. Concurrent requests và lost update

Hai requests cùng session có thể đọc cùng cart version rồi ghi đè nhau, ngay cả khi tất cả nằm trên một JVM. HttpSession không phải transactional database. Các trường hợp checkout, tồn kho hoặc thanh toán cần authoritative DB, optimistic locking/idempotency, không dựa vào replication để tự merge conflicts.

## 17. JSP, JSTL, TLD và các phần dễ bị bỏ sót

### 17.1. JSP compile thường xảy ra khi request

Một WAR có nhiều JSP có thể deploy thành công nhưng đến khi GET /inventory/views/report.jsp mới trigger Jasper compilation. Nếu thiếu tag library, imports hoặc có expression syntax không tương thích, lỗi chỉ xuất hiện lúc đó.

Test tối thiểu:

- JSP entry points/critical views trả 2xx và render đúng.
- JSTL và TLD tags được scan/nạp từ JARs phù hợp.
- EL evaluation, escaping và Unicode không lỗi.
- Không lộ source JSP như static file khi JSP mapping/servlet sai.
- JSP work directory writable trong môi trường dùng production-style permissions.

Nếu application chỉ có REST JSON và không có JSP, không cần dựng cả JSP suite. Tuy nhiên nếu dùng legacy JSP, việc test một API JSON endpoint không đại diện phần view.

### 17.2. Jar/TLD scan và startup time

Tomcat có JarScanner/Pluggability/TLD discovery; thay đổi nhánh/patch hoặc library layout có thể thay startup time hoặc discovered providers. Khi nâng patch Tomcat, theo dõi số JARs scanned, các warning startup, ServletContainerInitializers và JSP results. Không tối ưu JarScanFilter bằng cách skip ngẫu nhiên các JAR có thể chứa providers/taglibs cần thiết.

### 17.3. Static resources và WEB-INF

Test CSS/JS/assets cần trả đúng Content-Type/cache controls; các resources nhạy cảm trong WEB-INF không được đọc trực tiếp qua URL. Nếu security config gắn DefaultServlet và cache policies khác production, một test addContext đơn giản có thể không phản ánh đúng; WAR test với Host/default web.xml tương ứng sẽ phát hiện.

### 17.4. WebSocket endpoint

Nếu WAR có Jakarta WebSocket endpoint:

- Tomcat target có WebSocket implementation phù hợp nhánh.
- Endpoint discovery hoạt động khi WAR deploy.
- HTTP Upgrade handshake đúng, subprotocol/origin/auth policy.
- Text/binary frames, close code và resource cleanup đúng.
- Nếu đằng sau proxy, thêm test Upgrade headers/idle timeout ở proxy stage.

Một HTTP GET 200 tới trang chủ không chứng minh WebSocket endpoint đã được register.

### 17.5. Async Servlet và SSE

Test asyncSupported, DispatcherType.ASYNC, AsyncContext.complete, timeout/error callbacks, client disconnect/cancel. Với SSE long-lived connection, đọc một số events trong giới hạn thời gian rồi đóng connection; không dùng BodyHandlers.ofString chờ stream vô hạn kết thúc.

## 18. Authentication/authorization và proxy boundaries

### 18.1. Các đường xác thực cần test

| Kịch bản | Kết quả theo contract |
|---|---|
| Public endpoint, anonymous | Được phục vụ bình thường |
| Private endpoint, anonymous | 401 hoặc login redirect |
| Authenticated user, thiếu role | 403 |
| Authenticated user, đủ role | 2xx với đúng dữ liệu được phép |
| Session hết hạn | Không tiếp tục dùng quyền cũ |
| Logout và reuse cookie | Bị từ chối khi policy yêu cầu |
| CSRF thiếu/sai trên state-changing request | Bị chặn khi dùng session+CSRF protection |
| HTTP header spoofing | Không bypass trusted proxy/auth rules |

Không hardcode 401/403 nếu ứng dụng có FORM authentication redirect khác, nhưng phải xác định và assert hợp đồng bảo mật của **đường deploy thật**. Một test chỉ verify login 200 không phát hiện insecure direct object reference nếu user A đọc order của user B.

### 18.2. Security constraint trong web.xml

Tomcat container-managed auth có thể dựa vào security-constraint, login-config, security-role và Realm. Khi WAR được deploy đúng branch, test chính các URL/method/role constraints; để ý uncovered HTTP methods, empty auth-constraint và yêu cầu CONFIDENTIAL. Không giả định mọi static file hoặc alternative HTTP method được bảo vệ chỉ vì GET private endpoint đã test.

### 18.3. Reverse proxy TLS termination

Nếu production có TLS tại Nginx/HAProxy/Ingress và Tomcat nhận HTTP nội bộ:

~~~text
Browser --HTTPS--> Reverse proxy --HTTP--> Tomcat /inventory
~~~

Tomcat cần hiểu Host/Scheme/client IP khi Redirect/Absolute URL/Cookie logic phụ thuộc proxy; RemoteIpValve hoặc framework forwarded headers chỉ nên tin proxy được cấu hình. Một test local HTTP không có proxy có thể pass dù production redirect sang http://internal:8080 hoặc thiếu Secure cookies.

Tách hai gates:

- **WAR/target Tomcat gate:** HTTP behavior tới Connector của Tomcat thật.
- **Proxy/TLS gate:** request đi từ client qua proxy/TLS với certificate/forwarded-header policy tương ứng.

### 18.4. Header parsing, path normalization và security regressions

Khi nâng Tomcat patch, kiểm thử thêm những cases đã được migration/security advisories liên quan:

- Encoded path separators và normalization.
- Oversized headers, invalid Transfer-Encoding hoặc framing ambiguity ở mức kiểm soát.
- Cookie parsing/SameSite/Partitioned flags khi ứng dụng dùng.
- HTTP method constraints/TRACE policy.
- Request smuggling boundaries khi có reverse proxy.

Chỉ chạy test security/fuzzing có kiểm soát trong môi trường riêng; không phát sinh lưu lượng nguy hiểm vào production hoặc external services không được ủy quyền.

## 19. Maven Failsafe: chạy test WAR sau khi package

### 19.1. Vì sao không đặt WAR test trong compile/test phase?

Maven WAR artifact thường được tạo ở **package phase**. Các unit tests (Surefire) ở phase test chạy **trước** package, nên một test cần mở target/inventory.war tại phase test có thể lấy file từ build trước hoặc không tìm thấy. Tình huống nguy hiểm hơn: test xanh vì dùng WAR cũ không phải artifact của commit hiện tại.

Các integration tests cần WAR đã tạo nên chạy ở integration-test/verify phase, hoặc build trước thành artifact riêng rồi đưa digest chính xác cho một pipeline test riêng. Không dùng một file cũ trong target chỉ vì nó tồn tại.

### 19.2. Cấu hình Maven Failsafe mẫu

Ví dụ phần POM khi project packaging=war:

~~~xml
<packaging>war</packaging>

<build>
    <finalName>inventory</finalName>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
                <systemPropertyVariables>
                    <warUnderTest>target/inventory.war</warUnderTest>
                    <tomcatTargetVersion>10.1.62</tomcatTargetVersion>
                    <tomcatTargetImage>tomcat:10.1.62-jdk17-temurin</tomcatTargetImage>
                </systemPropertyVariables>
            </configuration>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

**Version, image tag và path trên chỉ để minh họa một target Tomcat 10.1.x, không phải cấu hình vĩnh viễn.** Đặc biệt, image tag có thể thay đổi, và CI production-grade nên pin digest của image đã được phê duyệt, so với exact target runtime; không dùng bản release cũ đã có CVE chỉ vì bài viết từng minh họa nó. POM thực tế còn cần JUnit Jupiter, Testcontainers, Maven WAR Plugin và dependency management đúng dự án.

Nếu plugin config đã có inherited includes/excludes, kiểm tra những class *IT thực sự được Failsafe khám phá. failIfNoTests=true giúp phát hiện trường hợp không tìm thấy bài test; không dùng skipITs hoặc maven.test.skip trên release gate mà không có phê duyệt.

### 19.3. Chạy đầy đủ Maven lifecycle

~~~bash
mvn --batch-mode --no-transfer-progress clean verify
~~~

Với cấu hình thông thường, package diễn ra trước integration-test. Failsafe kiểm tra kết quả tại verify, đồng thời cho phép các công việc teardown ở post-integration-test diễn ra theo lifecycle. Chỉ chạy mvn integration-test rồi dừng **không** thực hiện đủ giai đoạn verify, và có thể bỏ qua cleanup được gắn vào post-integration-test.

Không coi build PASS nếu báo cáo có 0 tests executed, bị skip toàn bộ hoặc test đã tự đổi chế độ sang MockMvc mà không khởi chạy Tomcat mục tiêu.

### 19.4. Tách tên unit/integration tests

Một convention phổ biến:

~~~text
src/test/java/.../InventoryServiceTest.java   -> unit, Surefire
src/test/java/.../WarOnTargetTomcatIT.java     -> integration, Failsafe
~~~

Đây là convention, không phải quy tắc bất biến. Kiểm tra actual plugin includes/excludes và JUnit engine version; sự phát hiện test cần được xác minh trong CI reports.

### 19.5. Nếu dùng Gradle

Gradle không tự dựng một task integrationTest chỉ vì Java class kết thúc bằng IT. Cần cấu hình test suite/source set hoặc JVM Test Suite Plugin phù hợp phiên bản Gradle, đảm bảo nhiệm vụ package WAR chạy trước integration tests và WAR path được truyền vào test JVM đúng. Có thể tách tests theo tags hoặc named suite; không đoán rằng Gradle test task đang mở WAR được build ở tương lai.

### 19.6. Build reproducibility và dependencies

- Lock plugin/dependency versions theo policy.
- Không tải ngẫu nhiên SNAPSHOT/unpinned artifacts trong release build.
- Dùng approved Maven repositories, provenance/scanning.
- Build và kiểm tra WAR checksum một lần; promote chính artifact đó.
- Nếu WAR được ký, kiểm tra chữ ký/trust chain theo cơ chế tổ chức.
- Lưu JDK/Maven versions của build và JDK/Tomcat exact target của test riêng.

Lưu ý **WAR checksum khác nhau không nhất thiết nghĩa source code khác** nếu build embeds timestamps/generation noise; nhưng với promotion gate, phải coi chúng là artifacts khác và kiểm thử lại hoặc xác minh tính tương đương qua quy trình reproducible build được thiết kế.

## 20. Ví dụ JUnit + Testcontainers: WAR trên Tomcat 10.1.x thật

Đây là một khung kiểm thử có thể điều chỉnh cho dự án Java 17/JUnit Jupiter, dùng Testcontainers GenericContainer để khởi động official Tomcat image và copy **WAR đã được package** vào appBase. Nó kiểm chứng HTTP thật qua Tomcat, không gọi Servlet mock.

### 20.1. Điều kiện để ví dụ có hiệu lực

- Docker/compatible container runtime có sẵn, Testcontainers kết nối được và CI cho phép chạy containers.
- WAR file target/inventory.war đã được tạo ở package và là artifact phát hành.
- App WAR cung cấp một readiness endpoint thật tại /inventory/health/ready trả HTTP 200 khi app đã sẵn sàng.
- Image Tomcat version được chọn trùng nhánh và patch target, JDK được chọn đúng.
- Test classpath có JUnit Jupiter, org.testcontainers junit-jupiter, core module và các phụ thuộc phù hợp.
- Không cần JNDI/Realm ngoài app cho fixture nhỏ này; nếu production cần, phải mount thêm config/resources hoặc dùng test khác.

### 20.2. JUnit test mẫu

~~~java
package com.example.inventory.it;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
final class WarOnTargetTomcatIT {
    private static final String EXPECTED_VERSION =
            System.getProperty("tomcatTargetVersion");
    private static final String TARGET_IMAGE =
            System.getProperty("tomcatTargetImage");
    private static final Path WAR = Path.of(
            System.getProperty("warUnderTest"))
            .toAbsolutePath();

    @Container
    static GenericContainer<?> tomcat = new GenericContainer<>(
            DockerImageName.parse(TARGET_IMAGE))
            .withCopyFileToContainer(
                    MountableFile.forHostPath(WAR),
                    "/usr/local/tomcat/webapps/inventory.war")
            .withExposedPorts(8080)
            .waitingFor(Wait.forHttp("/inventory/health/ready")
                    .forPort(8080)
                    .forStatusCode(200)
                    .withStartupTimeout(Duration.ofSeconds(120)));

    @Test
    void usesTargetTomcatVersion() throws Exception {
        org.testcontainers.containers.Container.ExecResult version =
                tomcat.execInContainer(
                "/usr/local/tomcat/bin/catalina.sh", "version");
        assertEquals(0, version.getExitCode());
        String output = version.getStdout() + version.getStderr();
        assertTrue(output.contains("Apache Tomcat/" + EXPECTED_VERSION),
                "Tomcat runtime không khớp target version");
    }

    @Test
    void warReallyServesHttpOnTargetTomcat() throws Exception {
        String origin = "http://" + tomcat.getHost()
                + ":" + tomcat.getMappedPort(8080);
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create(origin + "/inventory/health/ready"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        assertEquals(200, response.statusCode());
    }
}
~~~

**Lưu ý khi triển khai:** org.testcontainers.containers.Container (giao diện có nested type ExecResult) khác với annotation @Container của org.testcontainers.junit.jupiter. Ví dụ dùng tên đầy đủ cho ExecResult để tránh xung đột import. Class cần được biên dịch và chạy với đúng Testcontainers/JUnit dependency versions mà dự án khóa; tài liệu chỉ trình bày mẫu, không tuyên bố đã thực thi nó trong môi trường thực.

### 20.3. Một test đầy đủ cần được mở rộng

Đoạn trên xác minh Tomcat exact version và readiness HTTP 200, **không** tự chứng minh mọi API contracts. Hãy thêm các request tới những endpoint quan trọng và kiểm tra JSON schema/role restrictions, state, database rows và logs.

Ví dụ một test endpoint đúng Context path:

~~~java
HttpRequest request = HttpRequest.newBuilder(
        URI.create(origin + "/inventory/api/items/unknown"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
assertEquals(404, response.statusCode());
~~~

Đây là snippet đặt trong test method có origin/client đã khởi tạo và **giả định** API quy định 404 cho item unknown. Không dùng như một assertion phổ quát cho mọi framework.

### 20.4. Cách bảo đảm dùng đúng WAR

File WAR được truyền vào Testcontainers phải là artifact đã đóng gói trong cùng pipeline. Nếu WAR path không tồn tại, test **phải fail** thay vì tự lấy bất kỳ WAR cũ nào. Có thể validate exists/isRegularFile trước khi khởi tạo container và ghi SHA-256 vào report. Sau khi build, artifact promotion chỉ dùng chính WAR đó.

Trong môi trường container runtime remote hoặc Docker-in-Docker, MountableFile.forHostPath dùng file từ **test runner's accessible filesystem** và Testcontainers sẽ quản lý copy; đường dẫn inside container phải đúng appBase của image đang dùng. Nếu target image thay CATALINA_BASE, /usr/local/tomcat/webapps có thể không còn đúng, cần sửa theo image contract và xác minh Context path.

### 20.5. Tại sao phải pin image digest?

Ví dụ tomcat:10.1.62-jdk17-temurin là một tag có tên phiên bản nhưng không tự chứng minh bytes bất biến. Registry có thể tái phát hành cùng tag; để bảo toàn release gate hãy ghi nhận digest và pin approved digest trong CI. Test version command vẫn cần thiết, nhưng nó không chứng minh mọi OS/native libraries hoàn toàn giống nếu image khác digest.

### 20.6. Startup waiting và diagnostics

Wait.forHttp tới readiness endpoint có startup timeout giúp test không chờ vô hạn. Tuy nhiên nếu Context fail, logs cần được giữ để biết lỗi. Một CI runner có thể capture tomcat.getLogs() sau failure hoặc sử dụng logging consumer theo test framework, scrub secrets và giới hạn log size. Không ghi full environment hoặc JSESSIONID vào reports.

### 20.7. Không coi container image là production toàn bộ

Một official Tomcat image mặc định có thể không có same server.xml, JNDI Resources, SSLHostConfig, users, Realm, Common/lib libraries, systemd flags và filesystem permissions như production. Nếu chúng quan trọng, tạo **runtime test image/config** từ những cấu hình đã được duyệt, áp test secrets và verify behavior. Một standalone WAR test trong default image là gate tốt cho packaging, nhưng cần nêu rõ parity gap.

## 21. Kiểm thử khi nâng bản vá trong cùng nhánh

Một chiến lược release gate tốt nên kiểm thử hai loại thay đổi độc lập:

1. **WAR mới, Tomcat không đổi:** kiểm tra ứng dụng/packaging mới trên exact runtime production dự định dùng.
2. **Tomcat patch mới, WAR không đổi:** kiểm tra compatibility/regression của runtime mới với WAR đang chạy.

Khi cả hai cùng đổi, test phải bao phủ **cặp artifact mới + runtime mới** và cân nhắc rollback paths. Không lấy một kết quả test với WAR cũ hoặc Tomcat cũ để chứng minh cặp mới đã pass.

### 21.1. Ma trận bốn tổ hợp

| WAR | Runtime | Câu hỏi được trả lời |
|---|---|---|
| W_old | T_old | Baseline hiện hữu |
| W_new | T_old | WAR mới tương thích runtime đang vận hành không? |
| W_old | T_new | Runtime patch mới có làm WAR hiện hữu regression không? |
| W_new | T_new | Cặp chuẩn bị phát hành có hoạt động không? |

T_old và T_new **phải là những bản được xác định cụ thể**, ví dụ cùng nhánh 10.1.x với patch cũ và patch mới. Một chiến lược rollback chỉ kiểm tra W_new/T_new chưa biết behavior nếu phải quay về W_old/T_old nhưng database/session schema đã đổi.

### 21.2. Backwards compatibility trong patch line

Nhánh 10.1.x thường bảo trì tính tương thích trong phạm vi đặc tả được hỗ trợ, nhưng bản vá có thể sửa hành vi trước đây sai hoặc thay defaults vì bảo mật. Do đó:

- Đọc changelog/migration guidance/security advisories của **đúng patch dự kiến nâng**.
- Chạy các regression cases liên quan parser, cookies, static resources, JSP, sessions và TLS.
- Đối chiếu exact JDK build và native dependencies theo deployment target.
- Không bỏ qua deprecated APIs/metadata behavior dựa trên giả định patch chỉ sửa CVE.

**Compatibility là một giả thuyết cần kiểm chứng, không phải lời hứa rằng mọi cấu hình ngoài chuẩn tiếp tục hoạt động mãi.**

### 21.3. Khi target branch thay đổi

Nếu nâng Tomcat 9.0 → 10.1 hoặc 10.1 → 11.0, đó là migration giữa các nhánh với Servlet/Java requirements khác. Phải mở rộng phạm vi test tới API namespace/removed methods, JSP/EL/WebSocket APIs, JDK minimum, XML descriptors, classloader/Realm và framework compatibility. **Test cùng nhánh cũ chưa đủ** để chứng minh một migration nhánh mới.

Tomcat migration guide khuyến nghị không copy nguyên configuration của major version cũ vào major version mới; sử dụng default config của bản mới rồi chuyển những tùy chỉnh cần thiết sau khi review. Với patch nâng trong cùng nhánh, vẫn cần kiểm tra defaults/security behavior thay đổi.

### 21.4. Nâng patch phải có quyết định security riêng

Không nên cố giữ một patch rất cũ chỉ vì WAR test từng pass ở đó. Khi có security fix, phải chọn target patch đáp ứng chính sách bảo mật rồi test tương thích và rollout. Nếu kết quả fail, cần root-cause/fix app/config; không tùy ý bỏ bản vá bảo mật chỉ để CI xanh.

### 21.5. Cảnh báo biến số ngoài Tomcat

Một thay đổi test result khi T_new dùng JDK 21 còn T_old dùng JDK 17 **không đủ** quy kết nguyên nhân cho Tomcat patch. Khi muốn isolate:

- Giữ WAR và JDK/OS/config tương đương, chỉ thay Tomcat patch.
- Sau đó test tổ hợp JDK mới nếu đó cũng là mục tiêu.
- Ghi image digest và thay đổi bên trong base image.

Nếu không thể giữ tất cả biến như nhau, nêu rõ khác biệt và đánh giá theo rủi ro, không đưa ra causal claim quá mức.

## 22. Ma trận release gate theo tính năng WAR

Một test suite nên ưu tiên những phần ứng dụng **thực sự sử dụng**. Bảng dưới đây giúp chọn các case thay vì chạy một checklist quá rộng nhưng hời hợt.

| Tính năng | Test trên target WAR/Tomcat | Bằng chứng PASS |
|---|---|---|
| WAR packaging | Artifact checksum và archive integrity | SHA-256, manifest, archive kiểm tra |
| Servlet startup | WAR được deploy vào đúng Context | Context state + app readiness |
| URL mapping | GET/POST đúng API paths | Status/schema/side effects |
| Filter chain | Auth/error/async dispatch | Correct role, ordering, headers |
| Servlet listeners | Startup và shutdown lifecycle | Resources sẵn sàng, cleanup |
| Security constraints | BASIC/FORM/CLIENT-CERT nếu dùng | 401/403/redirect và access tests |
| HttpSession | Cookie, Path, timeout, invalidate | State continuity qua requests |
| JSP/JSTL | Render views/taglibs | Jasper compile và expected HTML |
| Static resources | JS/CSS/assets, WEB-INF isolation | Content-Type/cache/security |
| JSON/form encoding | Unicode, malformed input | Correct parse/error |
| Multipart upload | Small/big files, temp cleanup | Quotas và response đúng |
| Async/SSE | Complete/timeout/disconnect | Không treo/leaked threads |
| WebSocket | Upgrade/frames/close | Handshake và protocol contract |
| JNDI DataSource | Lookup/pool/query | DB transaction/cleanup |
| Spring context | Bootstrapping external WAR | Controllers/Filters initialized |
| TLS/HTTP2 | Nếu Connector phục vụ trực tiếp | Negotiated protocol/cert validation |
| Proxy headers | Nếu dùng reverse proxy | Trusted source/scheme/redirect đúng |
| Session failover | Nếu có nhiều nodes | RPO/RTO/session continuity |
| Observability | JULI/access logs/JMX/metrics | Có telemetry đúng và không lộ secret |
| Classloader lifecycle | Reload/redeploy khi có yêu cầu | No retained old loaders/threads |

### 22.1. Gate mức tối thiểu và gate mức đủ

**Gate tối thiểu** cho một WAR API đơn giản: đúng artifact hash/runtime version, Context ready, một endpoint public, một endpoint authenticated, một unauthorized/forbidden case, database query nếu bắt buộc, HTTP error contract, logs không có lỗi startup.

**Gate mức đủ** cho ứng dụng legacy dùng JSP/JNDI/Container-managed auth: ngoài các case trên phải thêm Jasper/TLD scan, JNDI/Realm/roles, session cookie, Context descriptors, resource permissions và cleanup sau undeploy. Nếu có proxy TLS hoặc cluster, cần thêm integration topology tương ứng.

### 22.2. Ưu tiên theo rủi ro thay vì chỉ test count

10.000 unit assertions có thể không phát hiện việc một WAR không khởi tạo được trên Tomcat 10.1 vì javax.* filter. Một integration test fail có giá trị hơn nếu nó tái hiện đúng ranh giới triển khai. Đặt câu hỏi: "Lỗi nào chỉ xuất hiện khi chạy WAR này trên runtime này?" rồi thiết kế test tới đúng boundary đó.

### 22.3. Assertions không nên quá mong manh

- Không assert stack trace text phụ thuộc patch nếu không là contract.
- Không assert JSESSIONID cụ thể hoặc thứ tự JSON keys.
- Không dựa vào delay cố định/lịch scheduler.
- Không dùng HTTP 200 của Tomcat ROOT webapp như bằng chứng /inventory ready.
- Không dựa vào User-Agent hoặc Server response header để suy Tomcat exact version.
- Không test trống do skip hoặc hardcoded fallback service URL.

## 23. CI/CD release pipeline và artifact promotion

### 23.1. Flow khuyến nghị

~~~mermaid
flowchart TD
    S[Source revision] --> U[Unit and static tests]
    U --> P[Package WAR]
    P --> H[Record WAR SHA-256 and SBOM]
    H --> V[Select approved Tomcat exact patch/JDK]
    V --> C[Create isolated Tomcat runtime]
    C --> D[Deploy exact WAR]
    D --> R[Readiness and HTTP contract tests]
    R --> J[JNDI/DB/auth/proxy tests as needed]
    J --> G{All required gates pass?}
    G -->|No| F[Reject release and keep evidence]
    G -->|Yes| A[Promote exact WAR digest]
    A --> O[Staging canary / production rollout]
    O --> M[Monitor SLO and rollback thresholds]
~~~

### 23.2. Không "rebuild" sau khi test

Nếu pipeline kiểm tra WAR A rồi chạy lại mvn package ra WAR B cho production, cần chứng minh B trùng digest A hoặc test B lại. Một số build plugins tạo output không deterministic; cùng source commit chưa đủ. Quy trình promotion tốt giữ một **immutable artifact reference + checksum** qua staging và production.

### 23.3. Bằng chứng phát hành tối thiểu

~~~text
release-id             = inventory-2026-11-RC
source-revision        = COMMIT_ID
war-sha256             = SHA256_FROM_BUILD
tomcat-line            = 10.1.x
tomcat-exact-build     = PATCH_FROM_RUNTIME
tomcat-image-digest    = APPROVED_DIGEST
jdk-version            = EXACT_JDK_BUILD
test-suite-id          = WAR_TARGET_IT_SUITE
test-count             = POSITIVE_NONZERO
test-failures          = 0
deployment-context     = /inventory
readiness-result       = PASS
security-contract      = PASS
database-contract      = PASS_OR_NOT_APPLICABLE
release-decision       = PASS_OR_BLOCK
~~~

Mọi trường là **metadata minh họa**, không phải thông tin đang có thật. Đối với fields NOT_APPLICABLE, cần lý do; không gắn PASS cho một test chưa thực hiện.

### 23.4. Chặn "tests skipped" một cách chủ động

Cần kiểm tra:

- Failsafe reports có test classes đúng và test count lớn hơn 0.
- Không bật skipITs/maven.test.skip/skipTests ở release profile.
- Docker/Testcontainers runtime không bị skip nếu không có daemon.
- Endpoint test không âm thầm fallback về local dev server đã chạy sẵn.
- Target image version assertion thực sự được thực hiện.
- Không dùng giả lập JNDI khi release contract đòi JNDI Container thực.

Nếu container runtime không chạy, pipeline nên **FAIL rõ** hoặc chuyển tới một test runner khác được định nghĩa trước và vẫn đảm bảo parity, không tự đánh dấu thành công.

### 23.5. Debug artifacts và retention

Giữ khi fail: deployment logs, Catalina/JULI errors, Failsafe XML reports, WAR hash, Tomcat/JDK versions, HTTP response summary, thread dump có kiểm soát nếu cần, container exit code. Tránh lưu raw cookies, passwords, JWTs, heap dumps chứa PII hoặc unredacted environment. Nếu lưu heap dump/JFR, phải có chính sách mã hóa/quyền/retention riêng.

### 23.6. Phân loại thất bại để giảm thời gian sửa

| Loại gate FAIL | Ví dụ | Nhóm cần xử lý |
|---|---|---|
| Artifact | WAR corrupt/missing | Build/dependency team |
| Version | JDK/Tomcat không đúng | Platform/release pipeline |
| Startup | Context fail, class missing | App/runtime integration |
| Security | Anonymous vào private endpoint | App/security |
| Database | JNDI/SQL/migration fail | Data/platform/app |
| Proxy/TLS | Cookie/redirect sai | Networking/platform |
| Performance | p99/heap vượt baseline | Performance/SRE |
| CI harness | Port collision/Docker unavailable | Test infrastructure |

Phân biệt **harness failure** và **application failure**; cả hai đều phải block release khi không có bằng chứng đủ. Một "infra flaky" chưa có root cause không tự cấp phép bypass test bảo mật.

## 24. Hiệu năng, bộ nhớ và tài nguyên trong WAR test

### 24.1. Chạy được không nghĩa là chịu được tải

Một API hoạt động với 10 requests trên runner có thể bị nghẽn trong production vì maxThreads/maxConnections, database pool, GC, direct buffers, Servlet async queue hoặc kích thước HttpSession. WAR test cần một tập **smoke/performance baseline** theo rủi ro, nhưng không được diễn giải throughput của CI runner thành năng lực production nếu phần cứng/topology không tương đương.

Các mục nên đo:

- Startup time cho Context và thời gian readiness.
- HTTP p50/p95/p99 theo loại endpoint (read-only, write, upload).
- Request error rate, timeout và thread pool saturation.
- Heap used/after-GC, allocated bytes, GC pause và process RSS.
- Live threads/fd count, DB pool connections/queued requests.
- Session count/size, multipart temp disk usage và log volume.
- CPU throttling/GC behavior nếu container limit khác VM.

### 24.2. Warm-up và đo benchmark có kiểm soát

JIT compilation, database caches, classloading và JSP compilation làm những requests đầu khác steady state. Khi so sánh Tomcat patch:

1. Khởi động với WAR/config/JDK cố định.
2. Chạy warm-up vừa đủ và ghi cả startup/cold-path measurements.
3. Chạy workload có phân phối endpoint/input size thực tế.
4. So sánh percentiles và error rates với baseline, không chỉ average.
5. Lặp lại các runs để giảm nhiễu môi trường.

Không chạy load quá lớn trên shared CI agent nếu nó ảnh hưởng các jobs khác. Với benchmark chính xác, dùng dedicated environment và ghi CPU/memory/network topology.

### 24.3. Redeploy loop và classloader leak

Chính lúc WAR được undeploy/redeploy, Tomcat có thể giữ WebappClassLoader cũ vì app chưa dừng ThreadLocal, scheduler, HTTP client, JDBC driver hoặc logging handlers. Một release gate nâng Tomcat patch nên có test lifecycle theo yêu cầu:

~~~text
Deploy WAR v1 -> warm-up -> collect baseline class count/metaspace
Undeploy       -> verify Context stop, app executors closed
Redeploy WAR   -> verify new requests and classloader activity
Repeat bounded times -> observe after-GC trends and live classloaders
~~~

Không kết luận leak chỉ vì Metaspace *reserved* không giảm sau một lần redeploy. Đo loaded/unloaded class count, committed/used Metaspace, live classloaders và heap GC roots khi có nghi vấn. Vòng thử phải giới hạn số lần và không cố gây JVM OOME trên production.

### 24.4. Chi phí WAR unpack, work và temp

WAR lớn có thể tạo disk/IO spike khi unpackWARs=true; JSP work files hoặc Servlet multipart buffers có thể làm đầy filesystem hạn chế của container. Theo dõi disk used, file count, startup time và permissions. Một test chạy với unpackWARs=false nhưng production true có thể bỏ sót quyền ghi/disk quota; cần khớp deployment mode.

### 24.5. Hiệu năng theo Tomcat patch và JDK

Nếu một patch có thay đổi request parser/security behavior, request latency hoặc error rate có thể thay đổi. So sánh có kiểm soát T_old/T_new với WAR/JDK/OS/config cố định trước khi quy nguyên nhân cho Tomcat patch. Nếu JDK cũng đổi, tách một trục test khác.

### 24.6. Không biến JUnit test thành phép stress vô hạn

JUnit integration test nên nhanh, deterministic và có hard timeout. Một test lặp đến khi hệ thống OOMKilled làm CI failure không rõ ràng và có thể làm mất logs. Dành stress/soak/fault injection cho test environment có quota, monitoring và rollback riêng; chúng có thể là release gate khi rủi ro business yêu cầu.

## 25. Các failure scenarios cần thử có giới hạn

### 25.1. Khi Context startup thất bại

Trên fixture test-only có thể chủ động tạo một dependency không sẵn sàng, ví dụ JNDI name sai. Mục tiêu:

- Tomcat report đúng startup failure hoặc application readiness false.
- Không chuyển traffic vào Context chưa sẵn sàng.
- Root cause có trong logs mà không lộ credentials.
- Khi khôi phục config, deploy lại được và cleanup resources.

Không phá database production hoặc shared staging để tạo lỗi giả.

### 25.2. Khi một request timeout

Stub một downstream API trả chậm có giới hạn và xác minh:

- HTTP client/application có timeout thực.
- Error contract trả 503/504/5xx theo policy, không treo vô hạn.
- Thread/connection/async task được giải phóng.
- Retry không tạo duplicate side effects hoặc retry storm.

Nếu lỗi được Tomcat Connector tạo thay vì application framework, test status/body ở boundary đúng và ghi lại layer sở hữu timeout.

### 25.3. Khi client đóng kết nối giữa response

Các endpoints streaming/download nên giải phóng InputStream, file handles, async contexts và references khi client hủy request. Trong test có thể chủ động đóng HTTP connection giữa chừng với file giả nhỏ. Không cố gửi traffic hàng GB hoặc tạo hàng nghìn sockets vào host chung.

### 25.4. Khi request vượt giới hạn

Kiểm tra form parameters, HTTP header sizes, multipart file/request size, JSON depth/payload. Các limit có thể ở proxy, Tomcat Connector, Servlet multipart config và application layer khác nhau. Mục tiêu là xử lý giới hạn an toàn, không OOME/DoS và không ghi file vượt quota.

Tomcat Connector maxPostSize **không** là trần chung đơn giản cho mọi request body: nó chủ yếu chi phối form parameter parsing theo cấu hình. Đừng dùng một test multipart lớn rồi kết luận đã xác nhận mọi JSON request-size policies.

### 25.5. Khi session bị invalidate hoặc ID thay đổi

Đăng nhập, đổi session ID, logout rồi thử dùng cookie cũ theo test-only user. Với cluster (nếu production có), cần test replica lag và revocation semantics riêng. Không giữ nguyên raw JSESSIONID trong CI logs hoặc chia sẻ ngoài nhóm có quyền.

### 25.6. Khi deploy WAR khác version

Test W_old→W_new với class/schema compatibility, session DTOs, database migrations và rollback. Nếu production dùng canary nodes, test traffic chuyển qua nodes có nhiều WAR versions như topology thực. Một startup success cho W_new chưa đủ chứng minh warm user sessions hoạt động.

### 25.7. Khi disk/full hoặc file permissions sai

Chỉ trên fixture cô lập, dùng volume/file permissions test-specific để chứng minh app xử lý thiếu quyền work/temp/logs đúng và có cảnh báo. Không cố làm đầy disk của CI host hoặc production node; dùng quotas được quản lý.

### 25.8. Khi Tomcat shutdown

Kiểm tra Context destroyed callbacks, DataSource, executor, scheduled jobs, WebSocket connections và file handles được đóng. Nếu JVM còn sống sau shutdown do non-daemon threads, test teardown phải fail/ghi bằng chứng; không bỏ qua bằng cách force-kill không lưu root cause.

## 26. Bài thực hành: một release candidate WAR trên target Tomcat

Đây là bài lab triển khai được ở staging/CI riêng. Chỉ thực hiện khi có quyền sử dụng Tomcat instance, Docker image/registry, database test và dữ liệu giả. **Không thay production WAR** hoặc gửi test traffic tới tài khoản thật.

### 26.1. Chuẩn bị

Ví dụ hệ thống Inventory:

~~~text
Release candidate: Inventory WAR build RC-17
Target Tomcat: 10.1.x, exact patch được tổ chức chọn
Target JDK: 17.x, vendor được tổ chức chọn
Deployment: /inventory trên Tomcat distribution
Critical endpoints:
  GET  /inventory/health/ready
  GET  /inventory/api/items
  POST /inventory/api/items
Dependencies:
  JNDI jdbc/Inventory -> PostgreSQL test
Security:
  GET /inventory/admin/reports chỉ dành cho REPORTER/ADMIN
~~~

Các endpoints, roles và versions là **bài tập tưởng tượng**, không phải bằng chứng service Inventory đang tồn tại.

### 26.2. Bước 1 — khóa inputs

Ghi source SHA, WAR SHA-256, Tomcat binary/image digest, JDK version và config fingerprint. Tạo test run ID. Bảo đảm không có người/build job khác thay WAR khi đang test; nếu artifact không immutable, test phải so hash trước/sau.

### 26.3. Bước 2 — kiểm tra packaging

- WAR tồn tại, archive có thể đọc và checksum khớp artifact store.
- META-INF/WEB-INF cấu trúc hợp lệ cho ứng dụng.
- Không có Javax Servlet API JAR sai trong WAR target Jakarta.
- Không có duplicate logging/JDBC drivers không chủ ý.
- Build compiler target tương thích JDK 17.
- Context path/deployment descriptor đúng.

**PASS:** đủ metadata và artifact không corrupt; chưa coi ứng dụng đã functional.

### 26.4. Bước 3 — dựng target runtime

Tạo Tomcat 10.1.x exact patch/JDK 17 với BASE riêng hoặc image pin digest. Bật cấu hình Host/Connector/Context/JNDI/Realm đã được duyệt cho test. Phân quyền và giới hạn memory/disk hợp lý; không mở admin ports ra public.

**PASS:** Tomcat version/JDK match expected, config parse được, đúng server instance riêng.

### 26.5. Bước 4 — deploy cùng WAR đã khóa

Copy WAR vào appBase/đường deploy được kiểm soát, khởi động Tomcat, chờ Context /inventory trong deadline. Khi fails, giữ Catalina/Host deployment logs và dừng test. Không thay WAR bằng một artifact khác sau khi gặp lỗi mà vẫn giữ cùng release record.

**PASS:** Context start đúng, readiness endpoint đạt hợp đồng.

### 26.6. Bước 5 — thử HTTP/Servlet contracts

| Request | Kỳ vọng bài lab |
|---|---|
| GET /inventory/health/ready | 200 khi Context/DB thiết yếu ready |
| GET /inventory/api/items | 200 JSON array/object schema đúng |
| POST /inventory/api/items hợp lệ | 201 và DB row phù hợp |
| POST invalid JSON | 400 theo app error schema |
| GET /inventory/admin/reports anonymous | 401/redirect theo auth contract |
| GET reports user thường | 403 |
| GET reports REPORTER | 2xx và không lộ dữ liệu ngoài quyền |
| GET /inventory/unknown | 404 |

Những status là **expected contract của bài lab**. Nếu ứng dụng thật dùng API khác, thay assertions tương ứng. Không gọi endpoint POST vào production database.

### 26.7. Bước 6 — thử deployment lifecycle

Ngừng Tomcat/Context test; kiểm tra threads/pool/resource cleanup. Nếu hệ thống dùng JSP hoặc session, thêm warm JSP render và cookie persistence. Nếu deploy pipeline có hot deploy/parallel deployment, test version-switch theo đúng topology.

### 26.8. Bước 7 — chạy so sánh patch

Nếu đang nâng Tomcat patch, giữ WAR SHA và JDK/config như nhau, triển khai lên T_old/T_new trong hai môi trường độc lập. Chạy cùng suite, so status/schema/security/latency/startup logs. Nếu một phiên bản fail, thu evidence cụ thể rồi khoanh vùng Tomcat change vs config drift.

### 26.9. Bước 8 — quyết định release

Điều kiện PASS:

- Không có required tests bị skip, số tests executed lớn hơn 0.
- WAR hash không đổi, Tomcat/JDK đúng phiên bản mục tiêu.
- Application readiness đạt, không có deployment exception nghiêm trọng.
- Security/DB/HTTP critical cases pass.
- Có logs và metrics cơ bản; resource cleanup đúng.
- Không có regression chưa được chấp thuận so với baseline.

Nếu thiếu Docker, DB hoặc test credentials cần thiết, kết quả là **BLOCKED hoặc FAILED**, không phải PASS. Tạo ticket nêu rõ lỗ hổng kiểm thử và người chịu trách nhiệm; không tự đổi cấp độ gate để release.

## 27. Troubleshooting: WAR fail trên Tomcat mục tiêu

### 27.1. Cây quyết định điều tra

~~~mermaid
flowchart TD
    A[WAR test FAIL] --> B{Đúng WAR hash / Tomcat / JDK?}
    B -->|Không| C[Chỉnh artifact/runtime selection và chạy lại]
    B -->|Có| D{Tomcat JVM process start?}
    D -->|Không| E[JVM flags, CATALINA_HOME/BASE, permissions, ports]
    D -->|Có| F{Context đã deploy/started?}
    F -->|Không| G[web.xml, SCI, classpath, JNDI, listener logs]
    F -->|Có| H{Readiness endpoint 2xx đúng contract?}
    H -->|Không| I[DB/auth/config/Context path/health implementation]
    H -->|Có| J{HTTP/security/integration tests PASS?}
    J -->|Không| K[Mapping, filters, session, JSP, data, proxy]
    J -->|Có| L[Kiểm tra performance/cleanup và release evidence]
~~~

Mỗi nhánh cần kiểm tra bằng chứng thực trước khi đổi cấu hình. Tránh sửa 5 JVM flags, Context descriptor và WAR dependency cùng lúc: nếu test bắt đầu pass, sẽ không biết root cause và có nguy cơ tạo lỗi mới.

### 27.2. WAR không xuất hiện tại Context mong muốn

Kiểm tra:

- WAR thực nằm trong Host appBase phù hợp chưa?
- Host deployOnStartup/autoDeploy/unpackWARs là gì?
- Tên WAR là inventory.war, ROOT.war hay versioned WAR?
- Có external descriptor trong conf/Catalina/localhost ảnh hưởng docBase/path không?
- Context path có trùng một application khác không?
- Có file exploded cũ được ưu tiên/được redeploy từ WAR khác không?

**Không đoán path từ tên WAR khi có Context descriptor/parallel deployment.** Dùng deployment logs/Manager list (nếu được phép) và request đúng URL để xác minh.

### 27.3. Javax/jakarta namespace mismatch

Triệu chứng có thể là NoClassDefFoundError: javax/servlet/Filter hoặc Type compatibility error trên Tomcat 10.1.

Hướng xử lý:

1. Xác định WAR/framework/dependencies target Jakarta Servlet 6.
2. Kiểm tra libs bên trong WEB-INF/lib và Servlet API scope.
3. Đọc cause stack trace: class nào đang yêu cầu javax.*, từ JAR nào?
4. Thay bằng bản Jakarta-compatible của thư viện/framework.
5. Rebuild WAR, tính hash mới và chạy lại target Tomcat test.

Không chỉ chèn servlet-api 4.x vào Tomcat 10.1 để “bổ sung class thiếu”, vì nó không làm javax.servlet.Filter trở thành jakarta.servlet.Filter.

### 27.4. UnsupportedClassVersionError

WAR hoặc transitive library có bytecode cao hơn JDK đang chạy. Đọc major version, runtime Java version và Maven/Gradle compiler target. Nếu production chốt Java 17, hãy compile các artifacts tương thích hoặc nâng cả runtime theo policy; **chạy test JVM Java 21 không chứng minh Tomcat runtime Java 17 load được bytecode đó**.

### 27.5. NoSuchMethodError sau deploy

Ứng dụng compile với version X của thư viện nhưng Tomcat runtime nạp version Y từ Common/lib hoặc WEB-INF/lib. Kiểm tra classloader tree, duplicated packages, actual JAR loaded, dependency mediation/BOM. Đừng coi sửa package import của source là đủ; lỗi thường là binary linkage với library khác version.

### 27.6. Context fail do JNDI Resource

Triệu chứng: NamingException, NameNotFoundException, SQLException hoặc driver class missing. Kiểm tra exact java:comp/env resource name, Context descriptor đang được dùng, factory/driver placement, database host/port và test credentials. Nếu app muốn fail fast khi thiếu DB, Context/readiness phải thể hiện lỗi; nếu policy cho phép degrade, test phải assert chức năng nào bị giảm.

### 27.7. WAR deploy nhưng mọi API trả 404

Một khả năng: ServletContainerInitializer/web-fragment scanning thất bại, SpringBootServletInitializer chưa được cấu hình cho external WAR, endpoint mapping còn ở context path khác, hoặc test gọi nhầm Host. Đừng chỉ kiểm tra port 8080 đang mở.

### 27.8. Chỉ JSP routes fail

Kiểm tra Jasper/JSP engine target, tag libraries/TLDs, EL version, JSP imports, web.xml/default servlet, WAR resources và BASE/work write access. Đối với lỗi xảy ra lúc first request, startup log có thể không chứa cause; cần gửi HTTP tới JSP route và đọc compilation logs.

### 27.9. WAR startup thành công nhưng session mất

Kiểm tra cookie Path/Domain/Secure/HttpOnly/SameSite, HTTP vs HTTPS, client cookie jar, session timeout, changeSessionId và Context path. Một client test HTTP với Secure-only cookie có thể không gửi lại cookie, đó là behavior đúng; muốn test security cookie hãy dùng HTTPS setup thực.

### 27.10. Error 413/400/500 khi upload

Xác định layer từ chối request: reverse proxy limit, Tomcat Connector parsing, Servlet multipart limits, application validation, disk full hoặc maxPartCount. Đừng chỉ tăng maxPostSize nếu lỗi do raw JSON body hoặc proxy body limit. Giữ file fixtures bounded và cleanup temp dir.

### 27.11. Timeout trong CI nhưng chạy local pass

Có thể do:

- CPU/RAM/disk quota khác và startup/class scanning chậm.
- Test runner copy WAR và khởi động Tomcat đồng thời nhiều jobs.
- Docker host/network DNS/firewall không truy cập được test database.
- Port conflict/Context path trùng/cleanup không đúng.
- Credentials/config fixture thiếu, Tomcat đang retry khởi tạo.
- Readiness endpoint đang đợi một service chưa sẵn sàng.

Tăng timeout chỉ khi đo startup hợp lệ cần thời gian lâu hơn, không dùng sleep lớn để che deadlock. Ghi thời điểm start/first socket/Context ready và root cause trong logs.

### 27.12. Thread leak sau undeploy

Nếu repeated deploy làm test JVM/container vẫn giữ threads/sessions/classloaders, kiểm tra ServletContextListener.contextDestroyed, scheduler/executor shutdown, ThreadLocal.remove, JDBC driver deregistration và logging handlers. Một process bị force killed sau mỗi test có thể che leak mà production rolling deploy sẽ gặp.

### 27.13. Header/security behavior khác khi chạy qua proxy

Local Tomcat test pass, production HTTPS redirect/cookie sai. Kiểm tra trusted proxy config, RemoteIpValve, Forwarded/X-Forwarded headers, secure cookie và Host header. Nếu sự cố chỉ xuất hiện ở proxy layer, mở rộng integration test topology thay vì khẳng định Tomcat WAR test tự bao phủ TLS termination.

### 27.14. CI artifact không khớp WAR phát hành

Nếu Maven test chạy với target/inventory.war nhưng deploy pipeline lấy artifact từ module khác, hoặc rebuild sau test, một release PASS không còn tin cậy. So sánh SHA-256 sau từng bước và dừng promotion khi hash khác. Không lấy file gần tên nhất hoặc version string giống nhau làm cơ sở thay artifact.

## 28. Case studies: 10 tình huống release gate phát hiện lỗi

Các case study là tình huống giả định để luyện cách đọc bằng chứng, **không phải dữ liệu sự cố có thật**.

### 28.1. Case A — Unit tests xanh, Tomcat 10.1 không load WAR

WAR được build từ ứng dụng Servlet legacy có javax.servlet.Filter. Unit tests dùng mocks/cũ vẫn pass. Khi deploy vào Tomcat 10.1, Filter startup ném NoClassDefFoundError.

**Bằng chứng:** test harness ghi Tomcat 10.1 exact version, WAR SHA, stack trace class javax.servlet.Filter. **Sửa:** migrate dependency/framework tới Jakarta, rebuild WAR và chạy lại. Không sửa server.xml hoặc thêm Javax Servlet API JAR như cách vá.

### 28.2. Case B — WAR chạy trên embedded Tomcat nhưng external Tomcat 404

Spring Boot main() chạy embedded web server và controllers hoạt động. WAR release không có initializer tương ứng hoặc packaging/scope sai, standalone Tomcat không khởi tạo Spring DispatcherServlet.

**Bằng chứng:** Connector active nhưng /inventory/api/items trả 404; logs thiếu framework init. **Sửa:** kiểm tra SpringBootServletInitializer, external WAR packaging và framework version; thêm WAR-target integration test, không chỉ RANDOM_PORT.

### 28.3. Case C — JNDI connection chỉ lỗi trong production

Dev dùng Spring DataSource bean với H2; production WAR lookup java:comp/env/jdbc/Inventory. Build/embedded tests pass, external Tomcat báo NameNotFoundException hoặc JDBC driver not found.

**Bằng chứng:** Context descriptor/test Tomcat thiếu Resource hoặc driver placement. **Sửa:** WAR-target JNDI test cùng cấu hình naming/resource, test DB engine tương ứng. Không đưa real production password vào test config.

### 28.4. Case D — Patch Tomcat sửa cookie behavior làm login fail

Một bản patch trong cùng nhánh làm parsing/validation chuẩn hơn, ứng dụng phụ thuộc vào một cookie format không hợp lệ. Test T_old/W_old pass, T_new/W_old login fail.

**Phân tích:** bản vá có thể sửa behavior trước đây không chuẩn. **Giải pháp:** đọc changelog/security advisory, sửa cookie generation/handling cho chuẩn và test lại, không mặc định rollback security patch vô thời hạn.

### 28.5. Case E — JSP chỉ lỗi khi lần đầu mở màn hình

WAR init thành công và health 200; customer lần đầu mở report.jsp gặp HTTP 500 do JSP tag library class missing. WAR target test chỉ kiểm tra API JSON nên bỏ sót.

**Sửa:** thêm critical JSP warm-up/render tests, kiểm tra WEB-INF/lib/TLD/Jasper và work dir. Không chỉ dựa vào application readiness nếu nó không exercise JSP code paths.

### 28.6. Case F — Tomcat có port nhưng Context startup fail

JVM lên, Connector nhận 8080, systemctl/container reports healthy. ServletContextListener lỗi vì DB connection pool không có credential. CI thử GET / Tomcat default page nên báo success.

**Sửa:** dùng readiness path thuộc /inventory và một DB-backed integration request; Context failure phải làm release gate fail. Không dùng root Tomcat splash page làm health của WAR.

### 28.7. Case G — Deploy thành công nhưng role restriction sai

WAR có SecurityFilter mapping thiếu /admin/* hoặc web.xml security-constraint chưa bao phủ một HTTP method. Public health và normal GET pass, anonymous user có thể truy cập private resource.

**Sửa:** thêm negative tests cho authentication, authorization, phương thức và path variants theo spec, chạy trên target WAR thật. Không chỉ assert thành công khi login admin.

### 28.8. Case H — Một WAR cũ lọt vào release

CI build từ source commit mới nhưng Failsafe lấy target/inventory.war từ build trước vì test ở phase sai; production pipeline lấy WAR mới sau Maven package. Test xanh không thuộc artifact phát hành.

**Sửa:** chạy clean verify sau khi package, truyền artifact path rõ, tính hash, so với artifact promotion, fail khi file không tồn tại hoặc hash khác. Không giữ một kết quả PASS nếu artifact bị thay.

### 28.9. Case I — Hot redeploy gây Metaspace tăng

Trong staging, Context được redeploy nhiều lần và Tomcat log cảnh báo webapp started thread không được dừng; Metaspace/classloader count tăng. Người vận hành chỉ thử cold startup nên không thấy.

**Sửa:** thêm bounded repeated redeploy tests, cleanup ThreadLocal/schedulers/clients, xác minh class unloading và app state. Tăng MaxMetaspaceSize có thể chỉ trì hoãn lỗi nếu vẫn giữ classloader cũ.

### 28.10. Case J — Local Tomcat HTTP pass nhưng ingress HTTPS redirect lỗi

WAR chạy và Servlet mapping đúng trên localhost:8080. Qua ingress TLS, absolute redirects trỏ về http://internal:8080, cookie Secure không khớp và người dùng mất session.

**Sửa:** thêm proxy/TLS release gate với trust boundary/RemoteIpValve phù hợp, kiểm tra Location, Cookie và authentication. Test WAR trên cùng Tomcat branch vẫn có giá trị, nhưng chỉ bao phủ **HTTP hop bên trong**.

## 29. Những ngộ nhận thường làm release gate thất bại

**“Tomcat nào chạy WAR cũng tương đương.”** Không. Khác major/minor branch, Servlet API, namespace, minimum Java và config behavior.

**“Tomcat 10.0.x và 10.1.x là cùng nhánh tương thích tuyệt đối.”** Không. Một nhánh dùng Servlet 5.0 và nhánh kia dùng Servlet 6.0 với các API differences; ghi chính xác 10.1.x.

**“Test trên Tomcat 11 có thể thay release gate Tomcat 10.1.”** Không. 11 có Servlet 6.1/Java requirements khác; ứng dụng chạy trên 11 không tự chứng minh chạy đúng 10.1.

**“Test cùng nhánh thì không cần quan tâm patch.”** Sai. Patch có thể sửa security/behavior, defaults, performance và regression; cần kiểm tra exact target khi có rủi ro.

**“Chỉ cần biết image tag, không cần version bên trong.”** Không. Tags có thể cập nhật hoặc mirror sai; kiểm tra digest/version runtime.

**“WAR build xanh nghĩa là Tomcat load được.”** Không. Packaging, runtime linkage, Servlet initializer và deployment descriptors chưa được kiểm tra.

**“Mọi lỗi ClassNotFound chỉ cần copy JAR vào lib.”** Không. Cần xác định library ownership, scope và classloader; thêm vào Common/lib có thể tạo xung đột.

**“WAR chứa javax.servlet-api vẫn sẽ chạy trên Tomcat 10.1 nếu thêm dependency.”** Không. Javax và Jakarta Servlet types là những types khác nhau; cần ứng dụng/framework tương thích.

**“Java 21 compile được tức Java 17 load được.”** Không. Bytecode/Java API levels phải tương thích runtime Java 17.

**“Maven dùng Java 17 thì Tomcat container chắc chắn dùng Java 17.”** Không. Build process và server process có thể khác JVM/vendor/version.

**“Một WAR cùng tên ở staging và production là cùng artifact.”** Không. So checksum/digest mới biết bytes thực sự trùng.

**“Release WAR có thể rebuild sau test mà không cần so hash.”** Không. Nếu bits khác, kết quả test trước không tự áp dụng.

**“Cứ có WAR trong webapps là Context chắc chắn start.”** Không. deployOnStartup, descriptor, Host, permissions, classloading và listener init quyết định.

**“unpackWARs chỉ ảnh hưởng tốc độ, không ảnh hưởng behavior.”** Có thể thay filesystem write requirements, work paths và deployment races.

**“Tomcat process active là WAR healthy.”** Không. Context startup fail vẫn có thể để Connector/process sống.

**“GET / trả 200 là test /inventory đã pass.”** Không. Có thể đang trả root/default webapp.

**“Spring Boot embedded RANDOM_PORT chứng minh external WAR packaging đúng.”** Không. Hai hình thức bootstrap/classloading khác nhau; phải deploy WAR thực.

**“web.xml có thể bỏ qua vì framework đã dùng annotations.”** Có thể đúng với ứng dụng cụ thể, nhưng phải kiểm tra actual WAR/ServletContainerInitializer và security/session config của nó.

**“Tomcat tự cung cấp mọi thư viện Jakarta.”** Không. Nó triển khai một tập specifications; JPA/JAX-RS framework cần runtime riêng tùy ứng dụng.

**“javax.sql.DataSource phải đổi thành jakarta.sql.DataSource khi lên Tomcat 10.”** Không. javax.sql thuộc Java SE.

**“JNDI lookup xanh với mock chứng minh production JNDI Resource đúng.”** Không. Cần test naming/container resource path nếu production dùng nó.

**“Chỉ test PostgreSQL qua H2 là đủ.”** H2 có SQL dialect/locking/collation khác; những case critical cần engine gần production.

**“Mọi Servlet/filter đã init thì JSP cũng chắc chắn compile.”** Không. JSP compilation thường chỉ được kích hoạt khi request.

**“HTTP response 200 chứng minh WebSocket protocol hoạt động.”** Không. Phải kiểm tra Upgrade và frames.

**“HTTP/2 được test vì HttpClient hỗ trợ HTTP/2.”** Client có thể dùng HTTP/1.1; phải assert negotiated version.

**“Một GET với cookie đủ để chứng minh session HA.”** Không. Cần nhiều nodes, replication/external store và failure tests.

**“Một test login admin chứng minh authorization đúng.”** Không. Phải test anonymous, forbidden users, object-level access và method variants.

**“HSTS/Cookie Secure đã test trên localhost HTTP thì proxy TLS chắc chắn đúng.”** Không. Phải test HTTPS/forwarded headers ở trust boundary đúng.

**“Cứ tăng startup timeout là sửa được lỗi WAR deploy chậm.”** Không. Có thể dependency retry vô hạn, deadlock, classpath scan và permission issues.

**“Có chữ SEVERE trong log là mọi test phải fail.”** Không. Cần xác định expected/actual root cause; một số test lỗi intentional, còn lỗi không log SEVERE cũng có thể làm readiness sai.

**“Maven mvn integration-test đã chạy đủ cleanup và verify.”** Không. Dùng mvn verify để đi qua post-integration-test và kết luận Failsafe results.

**“CI xanh nghĩa integration tests đã chạy.”** Không. Nếu tests bị skip/discovery zero, pipeline cần fail hoặc báo BLOCKED.

**“Testcontainers image mặc định giống server.xml production.”** Không. Phải mount/configure cùng các contract quan trọng.

**“WAR test một lần đủ cho mọi nâng patch Tomcat sau này.”** Không. Runtime thay đổi cần regression test phù hợp.

**“Nâng cả Tomcat và JDK, rồi performance giảm thì chắc tại Tomcat.”** Không đủ bằng chứng; cần isolate variables.

**“Không cần theo dõi cleanup vì container sẽ bị hủy.”** Force destroy có thể che classloader/thread leaks khi production hot redeploy; hãy test lifecycle riêng nếu workflow có yêu cầu.

**“Tomcat branch compatibility test là penetration test.”** Không. Nó có thể bao security cases nhưng không thay security review, threat modeling hoặc pentest.

**“WAR chạy được nghĩa là có HA và zero session loss.”** Không. Cần thiết kế và thử cluster/LB/external store/RPO riêng.

## 30. Checklist release candidate trên nhánh Tomcat mục tiêu

### 30.1. Xác định target

- [ ] Dòng Tomcat được ghi đầy đủ (ví dụ 10.1.x), không chỉ major "10".
- [ ] Exact Tomcat patch/build/image digest đã được chốt, còn nằm trong security support policy.
- [ ] JDK vendor/exact version/architecture đã được chốt.
- [ ] Tương thích Servlet/Jakarta API được đối chiếu với nhánh mục tiêu.
- [ ] Có migration guide/changelog/security advisories của target patch được xem xét.
- [ ] Target Context/Host, Connector và database requirements được tài liệu hóa.
- [ ] Có ma trận WAR cũ/mới và Tomcat cũ/mới khi nâng patch.

### 30.2. Artifact và build

- [ ] Release WAR đã được package, path rõ và kiểm tra integrity.
- [ ] Tính/lưu SHA-256 và chứng minh artifact promote trùng WAR đã test.
- [ ] WAR package đúng WEB-INF/classes, WEB-INF/lib, web.xml/annotations theo project.
- [ ] Không đóng gói Servlet API sai namespace/đúp version vào WEB-INF/lib.
- [ ] Các runtime dependencies khác không thiếu, không có duplicate jars bất thường.
- [ ] Bytecode/compiler release tương thích target Java.
- [ ] Manifest/build metadata và dependencies/scanning được ghi lại.
- [ ] Không có test tools/secrets/debug endpoints lọt vào WAR production.

### 30.3. Môi trường Tomcat

- [ ] CATALINA_HOME/BASE, host appBase, deployOnStartup/autoDeploy/unpackWARs đúng contract.
- [ ] Config server.xml, context descriptors và default web.xml phù hợp target.
- [ ] Tomcat chạy đúng instance riêng; không đụng shared/production appBase.
- [ ] Filesystem user/permissions/SELinux/AppArmor phù hợp deploy mode.
- [ ] Connector port và bind address đúng, không conflict.
- [ ] JNDI Resources, driver, Realm và credentials test được provision khi cần.
- [ ] JVM flags/heap/native memory budget phù hợp test và target runtime.
- [ ] Logs, temp, work directories có quota và cleanup.
- [ ] Versions được xác minh từ process/image, không chỉ filename/tag.

### 30.4. Startup và deployment

- [ ] Tomcat configtest/validation hoàn tất trong phạm vi hỗ trợ.
- [ ] WAR được đưa vào appBase/docBase đúng bằng bytes release candidate.
- [ ] Context path được xác minh từ deployment state, không chỉ suy tên file.
- [ ] ServletContainerInitializer, listeners, Filter registration không fail.
- [ ] Readiness endpoint của đúng webapp trả contract trong deadline.
- [ ] Không có NotSerializable/ClassNotFound/NoSuchMethod/NoClassDef liên quan deployment.
- [ ] Nếu JSP dùng, Jasper compile các critical views thành công.
- [ ] Không coi JVM active/Connector bound là bằng chứng duy nhất app healthy.

### 30.5. HTTP và security

- [ ] Happy path status/headers/JSON/body/DB side effects pass.
- [ ] Unsupported method/missing path/malformed JSON trả lỗi hợp đồng.
- [ ] UTF-8, form/multipart/oversize handling được kiểm thử.
- [ ] Anonymous/forbidden/authorized role flows được kiểm tra riêng.
- [ ] Cookie Path/Secure/HttpOnly/SameSite, login/logout/session invalidation đúng.
- [ ] Không có object-level authorization bypass, không lộ stack trace/secret.
- [ ] Asynchronous paths, SSE/WebSocket/JSP được test nếu ứng dụng sử dụng.
- [ ] Proxy/TLS/Forwarded header policy được kiểm tra ở đúng topology khi có.

### 30.6. Database/session/rollout

- [ ] JNDI name, pool, JDBC driver và query thực đạt contract.
- [ ] Migrations và DB constraints đã được test với DB engine phù hợp.
- [ ] Test data isolated, không có production credentials hoặc database mutation.
- [ ] Session state qua nhiều HTTP requests hoạt động với cookie jar đúng.
- [ ] Nếu có cluster, session failover/stickiness được kiểm tra ở test riêng.
- [ ] Versioned/parallel WAR deployment và session DTO compatibility được test khi rollout cần.
- [ ] Rollback plan có xem xét schema DB và session state từ version mới.
- [ ] Không có hot-redeploy lifecycle leak chưa được chấp nhận.

### 30.7. CI/CD và evidence

- [ ] WAR được build trước phase integration tests và artifact path chính xác.
- [ ] Maven Failsafe/Gradle suite phát hiện đủ tests; test count lớn hơn 0.
- [ ] Không có required tests bị skip hoặc silent fallback.
- [ ] Docker/VM runtime thiếu thì test fail hoặc báo BLOCKED, không PASS.
- [ ] Có startup/request/cleanup deadlines và logs thu đúng instance.
- [ ] Test run metadata gồm WAR SHA, Tomcat/JDK exact version, config ID, suite ID.
- [ ] Required gates PASS: runtime/version, readiness, HTTP, security, DB nếu cần.
- [ ] Performance/startup/memory không regression vượt threshold được chấp thuận.
- [ ] Artifacts/logs được scrub secrets, có permissions/retention phù hợp.
- [ ] Có release decision và owner; không phát hành khi còn blocker chưa được duyệt.

### 30.8. Sau khi đã pass và promote

- [ ] Production/staging nhận **cùng WAR checksum** đã kiểm chứng.
- [ ] Tomcat patch/JDK/config ở rollout khớp target contract hoặc chênh lệch đã được đánh giá.
- [ ] Rollout theo canary/one node at a time khi HA yêu cầu.
- [ ] LB/readiness chỉ đưa traffic vào node đã start Context đầy đủ.
- [ ] Có dashboards 5xx, p95/p99, GC/RSS, session/login errors và DB saturation.
- [ ] Rollback command/artifact/config versions có sẵn và đã được rehearsal.
- [ ] Không dùng systemctl restart toàn cụm đồng thời nếu làm mất availability/session.

## 31. Tài liệu tham khảo chính thức và hướng đọc

- [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion.html): các dòng Tomcat được hỗ trợ và đối chiếu Servlet/JSP/WebSocket.
- [Apache Tomcat — Migration Guides](https://tomcat.apache.org/migration): các thay đổi giữa major/minor versions, upgrade guidance.
- [Apache Tomcat 10.1 — Migration Guide](https://tomcat.apache.org/migration-10.1.html): Java 11+ requirement, Servlet 6.0 và behavior thay đổi từ 10.0.
- [Apache Tomcat 11.0 — Migration Guide](https://tomcat.apache.org/migration-11.0.html): Java 17+ requirement và Servlet 6.1.
- [Apache Tomcat 10.1 — Web Application Deployment](https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html): appBase, deployOnStartup, autoDeploy, unpackWARs và Context naming.
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): WAR deploy/list/undeploy qua Manager text API, quyền và failure messages.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, deployOnStartup, unpackWARs và dynamic deployment.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): docBase, Context descriptor, resources và webapp lifecycle.
- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connector limits, methods, encoding, compression và TLS/HTTP2.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Common vs Webapp classloaders, library placement và delegation.
- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): javax.sql.DataSource, resource definitions, lookup và classloader.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, logging.properties, các đường log và ứng dụng.
- [Apache Tomcat 10.1 — Memory Leak Protection](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): JreMemoryLeakPreventionListener và một số classloader lifecycle mitigations.
- [Apache Tomcat 10.1 — Parallel Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html#Automatic_Application_Deployment): context version naming và deployment behavior.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet registration, web.xml, Filters, Listeners, sessions, async, multipart và security constraints.
- [Oracle Java 17 — java command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): Java runtime flags và version compatibility.
- [Oracle Java 17 — javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): class bytecode inspection.
- [JUnit 5 User Guide](https://docs.junit.org/5.12.2/user-guide/): Jupiter tests, lifecycle, assertions, extensions.
- [Testcontainers for Java — GenericContainer and startup checks](https://java.testcontainers.org/features/creating_container/): isolated container tests, HTTP wait strategies và lifecycle.
- [Testcontainers for Java — Copying files to containers](https://java.testcontainers.org/features/files/): MountableFile và file copy behavior.
- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/index.html): integration-test/post-integration-test/verify lifecycle.
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): cấu hình integration-test và verify, JUnit Platform.
- [Gradle JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): phân chia test suites và task dependencies.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): negative/security tests cho auth, session và access control.

Các tài liệu trên phục vụ **xác định behavior và cách cấu hình của runtime cụ thể**. Những URLs không thay thế việc khóa target patch/JDK/config và thực sự chạy WAR artifact. Một số trang ở đường docs/10.1 có thể tự cập nhật sang patch mới nhất trong nhánh: khi cần tái hiện lỗi ở patch cũ, giữ release artifact/checksum và changelog tương ứng. Các đoạn lệnh/Java/XML trong bài là ví dụ tham khảo, chưa được chạy/biên dịch ngay trong quá trình soạn tài liệu; phải điều chỉnh chính xác cho dự án, quyền truy cập và công cụ đang sử dụng.

**Kết luận:** Kiểm thử WAR trên cùng nhánh Tomcat mục tiêu là **một cổng kiểm tra tính tương thích của artifact đã đóng gói với runtime thật**, không phải một unit test bổ sung cho có. Hãy khóa SHA-256 của WAR, exact Tomcat patch/JDK và cấu hình quan trọng; deploy trên Tomcat target-line cách ly; xác minh Context startup và Servlet/Filter/JNDI/JSP/HTTP/security behavior thực; chặn release khi required tests chưa chạy hoặc fail; rồi promote **chính WAR đã qua gate**. Khi nâng patch Tomcat, đối chiếu các tổ hợp WAR cũ/mới với runtime cũ/mới, đọc migration/security advisories và đo regression trên workload phù hợp. Đây là nền tảng thực tế để giảm lỗi triển khai WAR Java lên Tomcat production, nhưng vẫn cần proxy/TLS, database, performance và clustering tests ở các tầng tương ứng để đưa ra kết luận đầy đủ về availability và business correctness.
