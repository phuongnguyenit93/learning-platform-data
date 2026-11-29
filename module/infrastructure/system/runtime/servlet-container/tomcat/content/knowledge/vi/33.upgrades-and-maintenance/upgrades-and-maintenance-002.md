# Đọc hướng dẫn chuyển đổi giữa các nhánh phiên bản

Nâng cấp Apache Tomcat không đơn thuần là thay file ZIP hoặc đổi image tag. Một nhánh Tomcat mới có thể yêu cầu Java runtime khác, triển khai Jakarta Servlet API khác, thay đổi package từ `javax.*` sang `jakarta.*`, bỏ API cũ, thay đổi cấu hình Connector, cơ chế TLS, classloading, session serialization hoặc hành vi mặc định. Ứng dụng khởi động thành công trên máy phát triển vẫn có thể lỗi khi chạy trong container mới vì dependency, WAR descriptors, JNDI hoặc integration points đã thay đổi.

Công việc quan trọng trước khi nâng cấp là **đọc và diễn giải đúng migration guide cho cặp phiên bản nguồn và đích**. Tài liệu migration thường chia theo từng release line; changelog liệt kê thay đổi theo patch; configuration reference mô tả thuộc tính của nhánh đích; tài liệu Servlet/Jakarta xác định contract nền. Nếu chỉ đọc trang “What's new” hoặc changelog của một patch, bạn có thể bỏ sót breaking changes từ nhiều nhánh trước đó.

Bài thuộc chương **Nâng cấp và bảo trì** của module học kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng web Java. Mục tiêu là giúp người vận hành xác định đúng tài liệu, xây compatibility matrix, phân loại thay đổi, truy vết tác động tới code/config/deployment/state, thiết kế migration theo giai đoạn, kiểm thử và chuẩn bị rollback.

Phạm vi ví dụ tập trung vào các nhánh Tomcat 9.0, 10.0, 10.1 và 11.0, cùng các ứng dụng Java Servlet/Jakarta Servlet. Tên API và yêu cầu JDK cụ thể phải đối chiếu với **migration guide của đúng release đích**; không dùng số phiên bản minh họa thay cho kiểm tra release thực tế.

> **Nguyên tắc:** Luôn xác định rõ **phiên bản đang chạy**, **phiên bản muốn chuyển tới**, **Java runtime**, **Servlet/Jakarta API** và **các integration points**. Migration guide là bản đồ thay đổi; nó không tự chứng minh ứng dụng của bạn tương thích.
## 1. Migration guide trả lời câu hỏi nào?

Migration guide mô tả những gì người dùng Tomcat cần xem xét khi chuyển từ một release line sang release line khác. Tài liệu có thể bao gồm:

- Yêu cầu Java tối thiểu hoặc runtime được hỗ trợ.
- Thay đổi API công khai, class/package, method hoặc behavior.
- Thay đổi cấu hình trong server.xml, context.xml, web.xml và properties.
- Thay đổi Servlet/JSP/EL/WebSocket specification.
- Thay đổi classloader, deployment, Context lifecycle hoặc defaults.
- Thay đổi bảo mật, TLS, cipher, Realm, Valve và Connector.
- Thay đổi session persistence/serialization và clustering.
- Thành phần deprecated, removed hoặc được thay bằng API mới.
- Bước chuyển đổi đặc biệt, ví dụ namespace migration hoặc cấu hình mới.

Migration guide **không** tự kiểm kê ứng dụng, phát hiện mọi dependency không tương thích, chứng minh dữ liệu session có thể deserialize hoặc xác nhận production topology hoạt động. Các việc đó cần inventory, source review và integration tests.

### 1.1. Phân biệt các loại tài liệu

| Tài liệu | Câu hỏi chính | Cách dùng |
|---|---|---|
| Migration Guide | Chuyển từ nhánh cũ sang nhánh mới cần chú ý gì? | Đọc theo đường đi phiên bản |
| Changelog | Release cụ thể đã sửa/thay đổi điều gì? | Tra patch fixes, regressions và behavior changes |
| Configuration Reference | Thuộc tính hiện hành có tên/ý nghĩa/default nào? | Đối chiếu cấu hình đích |
| API/Javadoc | API/class/method còn tồn tại và semantics ra sao? | Kiểm tra compile/runtime compatibility |
| Servlet/Jakarta specification | Container phải tuân thủ contract nào? | Xác minh application behavior |
| Security How-To/Advisories | Default và yêu cầu bảo mật đã đổi thế nào? | Rà soát hardening/certificate/secret |
| Release notes framework/library | Framework hỗ trợ Tomcat/Servlet/JDK nào? | Kiểm tra dependency compatibility |

**Không thay migration guide bằng changelog.** Changelog patch có thể rất dài nhưng không luôn tập hợp các bước cần làm từ nhánh major trước đó.

## 2. Xác định đúng cặp nguồn và đích

Trước khi mở tài liệu, lập một dòng version tuple:

~~~text
Current:
  Tomcat: 9.0.x
  Java: 11
  Servlet API: 4.0 (javax.servlet)
  Framework: Spring Framework 5.x
  Packaging: WAR on standalone Tomcat
  Session: local memory / external store (identify actual mode)

Target:
  Tomcat: 10.1.x
  Java: 17+
  Servlet API: 6.0 (jakarta.servlet)
  Framework: version supporting Jakarta Servlet 6
  Packaging: same or intentionally changed
  Session: same persistence contract or tested migration
~~~

Các số trong ví dụ chỉ minh họa một đường nâng cấp; kiểm tra exact minimum Java và framework support trong docs của release đích đang chọn.

### 2.1. Nguồn và đích không chỉ là hai số Tomcat

Ghi đủ:

- Tomcat version đầy đủ (ví dụ 9.0.x → 10.1.x).
- Java vendor, major version, build và JVM flags.
- Servlet/JSP/EL/WebSocket specification levels.
- Framework: Spring, Spring Security, Hibernate, JSF hoặc framework khác.
- Libraries trực tiếp/phụ thuộc bắc cầu có dùng Servlet APIs.
- WAR/EAR layout, shared libraries, classloader policy.
- server.xml, context.xml, web.xml và custom listeners/Valves.
- JNDI resources, Realm, session store, cluster topology.
- OS/container base image, native libraries, TLS trust stores.

### 2.2. Không nhảy qua nhánh trung gian trong tài liệu

Nếu nâng từ Tomcat 8.5 lên 10.1, phải đọc tất cả migration guides cần thiết để bao phủ thay đổi giữa hai đầu. Không giả định migration guide 10.1 sẽ liệt kê lại mọi breaking change từ 8.5.

~~~text
8.5.x -> 9.0.x -> 10.0.x -> 10.1.x
                    |
                    +-- namespace transition javax -> jakarta
~~~

Đây là sơ đồ lập kế hoạch, **không khẳng định mọi hệ thống phải chạy production qua từng nhánh trung gian**. Có thể cần test/build intermediate compatibility trong CI mà không triển khai từng bước lên production.

## 3. Đọc tài liệu chính thức theo thứ tự

Một quy trình đọc có thể lặp lại:

1. Mở migration guide của **nhánh đích**.
2. Xác định phần yêu cầu JDK, Servlet/Jakarta specification và breaking changes.
3. Mở migration guide của từng nhánh nằm giữa nguồn và đích nếu có.
4. Đọc changelog của source patch, target patch và các patch liên quan.
5. Đọc Configuration Reference của target cho những components hệ thống đang sử dụng.
6. Đọc API/Javadoc cho custom classes hoặc integration points.
7. Đọc Security How-To và advisories nếu TLS/auth/Realm/Connector bị ảnh hưởng.
8. Đọc release notes của framework/dependencies.
9. Gắn mỗi thay đổi trong docs vào một hoặc nhiều thành phần inventory.
10. Chuyển thành action có owner, test evidence và rollback condition.

### 3.1. Ưu tiên tài liệu theo câu hỏi

| Câu hỏi | Tài liệu ưu tiên |
|---|---|
| Tomcat đích yêu cầu Java nào? | Migration guide/system requirements của release |
| Servlet namespace nào? | Migration guide + Servlet specification |
| Connector attribute có còn không? | Target HTTP Connector reference |
| API method có bị bỏ? | Javadoc/deprecation notes |
| Patch đích có security fix nào? | Changelog + security advisories |
| Spring version nào hỗ trợ? | Spring compatibility/support docs |
| TLS cipher mặc định là gì? | Target SSL/TLS docs và JDK provider docs |
| Session có deserialize được không? | Manager/persistence docs và test dữ liệu |

### 3.2. Ghi nhận nguồn và phiên bản

Trong migration record, lưu URL/tên tài liệu, release được đọc và ngày truy cập. Tài liệu web có thể được cập nhật; tránh ghi kết luận như “Tomcat 10.1 yêu cầu Java X” mà không gắn release line và tài liệu đã kiểm tra.

## 4. Phân loại thay đổi trước khi quyết định hành động

Không phải mọi dòng trong migration guide đều là breaking change. Phân loại giúp chọn đúng test và owner.

| Nhóm | Dấu hiệu trong guide | Hành động |
|---|---|---|
| Required | “Requires”, “must”, startup constraint | Chặn migration cho tới khi đáp ứng |
| Removed | API/attribute/class đã bị xóa | Sửa code/config/dependency |
| Deprecated | Còn tồn tại nhưng không khuyến nghị | Lập kế hoạch thay, kiểm tra removal path |
| Changed default | Default behavior/value thay đổi | So effective config và behavior |
| Changed semantics | Cùng tên nhưng ý nghĩa/thứ tự khác | Viết behavior test |
| Security hardening | TLS/cookie/secret/access policy siết chặt | Đánh giá client/proxy/security compatibility |
| Bug fix | Lỗi cũ được sửa | Xác định app có phụ thuộc behavior cũ |
| Optional feature | Có component/cấu hình mới | Chỉ bật khi có yêu cầu và test |
| Internal implementation | Không phải public contract | Đo regression/performance, không phụ thuộc internals |

### 4.1. Tách deprecated khỏi removed

- **Deprecated:** API còn tồn tại nhưng đã có cảnh báo; build có thể vẫn thành công.
- **Removed:** API không còn trong binary; compile hoặc runtime có thể fail.
- **Unsupported:** Có thể vẫn chạy nhưng không nằm trong compatibility/support contract.
- **Changed default:** Không cần sửa source nhưng behavior có thể đổi.

Đừng xóa mọi cấu hình deprecated trong một đợt nếu chưa biết chúng đang được dùng thế nào. Trước tiên tìm usage, xem replacement và test tương đương.

## 5. Breaking change, behavior change và bug fix

Ba khái niệm này có tác động khác nhau.

### 5.1. Breaking change

Ví dụ:

- Package/class không còn trong API mới.
- Java baseline không đáp ứng.
- Configuration attribute bị bỏ hoặc không còn được chấp nhận.
- Dependency không tương thích Servlet namespace.
- Method signature/contract thay đổi khiến code không compile hoặc không chạy.

### 5.2. Behavior change

Ví dụ:

- Cùng cấu hình nhưng default timeout hoặc security policy đổi.
- Request parsing/validation nghiêm hơn.
- Cookie, session hoặc classloader behavior đổi.
- Logging/rotation/cleanup behavior đổi.
- Bug cũ được sửa làm timing/lifecycle khác.

Behavior change có thể làm integration test thất bại dù application compile và deploy thành công.

### 5.3. Bug fix có thể làm lộ phụ thuộc sai

Nếu ứng dụng dựa vào behavior sai của container cũ, bản mới sửa lỗi có thể khiến app không còn hoạt động như trước. Không nên cố khôi phục bug cũ bằng cách nới security hoặc cấu hình undocumented; xác định contract đúng và sửa ứng dụng.

### 5.4. Ma trận đánh giá

| Thay đổi | Compile test | Startup/deploy test | Behavior test | Security test |
|---|---:|---:|---:|---:|
| Removed Java API | Bắt buộc | Có | Có | Tùy |
| Servlet namespace | Bắt buộc | Bắt buộc | Bắt buộc | Có |
| Connector default | Không đủ | Có | Bắt buộc | Có nếu TLS |
| Cookie/session semantics | Không đủ | Có | Bắt buộc | Bắt buộc |
| TLS/cipher defaults | Không | Có | Client compatibility | Bắt buộc |
| Logging change | Không | Có | Log assertions/ops | Redaction/access |
| Performance internals | Không | Có | Load/soak | Tùy |

## 6. Namespace transition: javax.servlet sang jakarta.servlet

Một thay đổi đặc biệt quan trọng khi chuyển từ Tomcat 9 sang Tomcat 10 là namespace Jakarta EE. Tomcat 9 triển khai Servlet APIs thuộc `javax.servlet`; Tomcat 10 chuyển sang `jakarta.servlet`.

~~~java
// API cũ:
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;

// API mới:
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
~~~

Đây không phải thay đổi package chỉ trong một file. Nó ảnh hưởng source code Servlets, Filters, Listeners, wrappers, annotations `@WebServlet`/`@WebFilter`/`@WebListener`, `web.xml` namespace/version, frameworks, security libraries, validation, JSP tags, dependencies, reflection, service loading, build plugins, test utilities và mocks.

### 6.1. Không trộn hai Servlet API trong cùng ứng dụng

Một class implement `javax.servlet.Filter` không trở thành `jakarta.servlet.Filter` chỉ vì deploy lên Tomcat 10+. Đây là hai kiểu Java khác nhau. Nếu dependency vẫn compile với `javax.servlet-api`, container Jakarta không tự chuyển interface cho nó.

### 6.2. Kiểm tra dependency graph

1. Xác định dependency trực tiếp/bắc cầu đưa `javax.servlet-api` vào classpath.
2. Xác định framework release có build dành cho Jakarta.
3. Kiểm tra test libraries có đúng namespace.
4. Kiểm tra shaded/relocated JAR và shared libraries.
5. Build WAR rồi inspect `WEB-INF/lib`.
6. Deploy lên container đích và đọc startup errors.
7. Kiểm tra reflection, service loader và custom extensions.

### 6.3. Migration tool không thay compatibility review

Tomcat cung cấp migration tooling cho một số namespace transitions. Công cụ có thể transform source/binary/config trong phạm vi hỗ trợ, nhưng không tự nâng framework, xác nhận semantic changes hoặc chứng minh security behavior. Sau transform vẫn cần build, review diff và integration tests.

## 7. Java runtime và specification baseline

Tomcat release line xác định Java baseline được hỗ trợ và các specification được triển khai. Migration phải đáp ứng giao điểm tương thích của tất cả components:

~~~text
JDK version
   intersect Tomcat target requirements
   intersect Servlet/Jakarta APIs
   intersect Spring/framework support
   intersect third-party library support
   intersect OS/container image/native library support
~~~

Nếu framework yêu cầu Java mới hơn Tomcat tối thiểu, phải dùng Java theo yêu cầu cao hơn. Không chỉ hỏi “Tomcat có chạy được trên Java 17 không?” mà còn “toàn bộ application/dependencies có chạy đúng trên Java 17 không?”.

### 7.1. Kiểm tra build target và runtime target

Ghi nhận Maven/Gradle toolchain Java, `--release`/source-target bytecode, Java version của build agent và runtime, vendor/distribution, patch update, JVM options, Tomcat Native/OpenSSL compatibility, TLS providers, truststore và keystore formats.

### 7.2. Compile success không chứng minh runtime support

Code có thể compile bằng JDK mới nhưng deploy lên runtime thấp hơn rồi fail với `UnsupportedClassVersionError`. Ngược lại, bytecode cũ vẫn có thể gọi API chỉ tồn tại trên JDK mới và fail lúc chạy. Kiểm tra cả compile API surface và runtime execution.

## 8. Đọc thay đổi cấu hình: schema, semantics và defaults

Đọc migration guide xong, lập inventory cấu hình Tomcat thực tế:

- `server.xml`: Server, Service, Connector, Executor, Engine, Host.
- `context.xml`: Context, Resources, Manager, Loader, naming.
- `web.xml`: Servlet, Filter, Listener, security constraints, session config.
- JVM startup options của service/container.
- `logging.properties` và AccessLogValve.
- Realm, JNDI resources, ResourceLink, environment entries.
- TLS keystore/truststore và proxy/forwarded-header configuration.

Với mỗi thuộc tính, hỏi ba điều:

1. **Tên có còn hợp lệ không?** Có đổi tên, chuyển component, deprecated hoặc removed không?
2. **Semantics có đổi không?** Đơn vị, default, precedence, lifecycle hoặc phạm vi áp dụng?
3. **Giá trị hiệu lực là gì?** Cấu hình có được parse và áp dụng trong runtime hay bị override?

### 8.1. Ví dụ Connector và timeout

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           maxThreads="200"
           acceptCount="100" />
~~~

Không kết luận cấu hình tương thích chỉ vì XML parser chấp nhận. Đối chiếu target HTTP Connector reference cho protocol handler, timeout units, thread model, Executor association và changed defaults. `connectionTimeout` trong Tomcat XML dùng milliseconds; không copy chuỗi `20s` vào attribute vốn mong integer milliseconds.

### 8.2. Attribute không tồn tại có thể làm startup fail hoặc không có hiệu lực

Tùy component/property và release, giá trị không hợp lệ có thể sinh warning/error khi khởi động hoặc không có tác động như mong muốn. Không dựa vào việc Tomcat vẫn chạy để kết luận mọi attribute được áp dụng. Xem startup logs và kiểm tra MBeans/runtime state.

### 8.3. Đối chiếu defaults

| Nhóm | Câu hỏi |
|---|---|
| Connector | Keep-alive, request/header/body limits, URI parsing? |
| Executor | Thread counts, queue behavior, rejection? |
| TLS | Protocol/cipher/provider/certificate defaults? |
| Session | Cookie tracking, timeout, persistence? |
| Context | Reload, resource caching, classloader behavior? |
| Logging | Rotation, path, pattern, buffering? |
| Security | Default access restrictions, manager apps, headers? |

**Đừng chỉ diff hai file cấu hình.** Một default thay đổi có thể không xuất hiện trong file nào.

## 9. Configuration precedence và cách tìm giá trị hiệu lực

Một hệ thống Tomcat có thể nhận cấu hình từ:

- `$CATALINA_HOME/conf` và `$CATALINA_BASE/conf`.
- Service/container command line và JVM options.
- Environment variables hoặc container-mounted config.
- `server.xml`, Context descriptors và WAR `web.xml`.
- Java code/customizers và framework auto-configuration.
- JNDI resources hoặc external secret/config managers.
- Reverse proxy/LB/ingress settings bên ngoài Tomcat.

Cần biết file nào thực sự được process dùng. Với nhiều instances, mỗi instance có thể có `CATALINA_BASE` khác nhau dù cùng một `CATALINA_HOME`.

### 9.1. Phân biệt CATALINA_HOME và CATALINA_BASE

- `CATALINA_HOME` thường chứa bản cài đặt Tomcat và binaries.
- `CATALINA_BASE` chứa cấu hình, logs, temp, webapps và instance-specific state.
- Nhiều instances có thể chia sẻ cùng HOME nhưng dùng BASE riêng.
- Thay file trong HOME không có nghĩa instance đang đọc file đó.

### 9.2. Xác minh cấu hình đích

1. Ghi đường dẫn cấu hình effective theo process/service definition.
2. Đọc startup logs để tìm parse warnings và component startup.
3. Kiểm tra port/listener bằng OS tools.
4. Kiểm tra Connector/Executor/Manager/Valve qua JMX nếu được expose an toàn.
5. So sánh runtime values với target docs.
6. Lưu config diff đã redact secret và version/hash để tái lập.

### 9.3. Tránh mang nguyên server.xml cũ sang

Không copy toàn bộ file cũ rồi sửa một vài dòng. Dựng config đích theo schema/reference mới, port từng component được quản lý và chuyển các giá trị đã xác minh. File cũ có thể chứa attribute không còn hỗ trợ hoặc security settings đã lỗi thời.

## 10. API, custom components và classloader compatibility

Migration không chỉ ảnh hưởng Servlet API. Tomcat có các extension points như:

- Custom Valves.
- Realms.
- LifecycleListeners.
- JNDI ObjectFactory.
- Custom Resource implementations.
- Session Manager/Store.
- Authentication valves/filters.
- Custom ClassLoader hoặc shared libraries.
- Monitoring/JMX integrations.

### 10.1. Kiểm tra API bị deprecated/removed

Với mỗi custom component:

1. Xác định class kế thừa/implement API Tomcat nào.
2. Kiểm tra Javadoc target release.
3. Tìm deprecation và replacement.
4. Recompile với target libraries, không chỉ chạy bytecode cũ.
5. Chạy integration test khởi tạo component trong container thật.
6. Xác minh lifecycle start/stop/reload và resource cleanup.

### 10.2. Binary compatibility không đảm bảo behavioral compatibility

Một class có thể load được nhưng behavior thay đổi do lifecycle order, threading, callback semantics hoặc defaults. Custom Valve/Realm/Listener cần test positive/negative cases và concurrency.

### 10.3. Classloader và shared libraries

Tomcat webapp classloader có delegation rules khác classpath ứng dụng Java standalone. Nâng cấp có thể làm lộ xung đột giữa:

- JAR trong `WEB-INF/lib`.
- `$CATALINA_BASE/lib` hoặc `$CATALINA_HOME/lib`.
- JDK modules.
- Container-provided APIs.
- Framework libraries được đóng gói trùng.
- Shared libraries do nhiều WAR cùng sử dụng.

Không đưa Servlet API vào `WEB-INF/lib` theo cách khiến WAR tự mang container API không tương thích. Xác minh scope `provided`/packaging theo build tool và container target.

### 10.4. Triệu chứng classloader thường gặp

| Triệu chứng | Hướng kiểm tra |
|---|---|
| `ClassNotFoundException` | JAR thiếu, scope sai, classloader visibility |
| `NoClassDefFoundError` | Class init failure hoặc dependency thiếu ở runtime |
| `ClassCastException` dù class name giống | Cùng class được load bởi hai classloaders |
| `LinkageError`/method mismatch | Binary versions không tương thích |
| `ServiceConfigurationError` | Service provider file/class visibility |
| Leak sau redeploy | Thread/static references giữ webapp classloader |

## 11. Dependency và framework compatibility matrix

Không chỉ kiểm tra Tomcat với JDK. Framework, security library, persistence provider, logging, metrics, tracing, JDBC driver và test libraries cũng có baseline riêng.

~~~text
Application
  ├── Spring / Jakarta EE integration
  ├── Security / validation / serialization
  ├── ORM / JDBC driver / connection pool
  ├── Logging / metrics / tracing
  ├── JNDI / custom Realm / Valve
  └── Build/test plugins
           |
           v
Tomcat target + Servlet/JSP/EL/WebSocket APIs
           |
           v
JDK + OS + native libraries + container image
~~~

### 11.1. Compatibility matrix mẫu

| Thành phần | Source | Target | Evidence cần có |
|---|---|---|---|
| Tomcat | 9.0.x | 10.1.x | Migration guides/changelog |
| Java | 11 | 17 | JDK support + build/run test |
| Servlet API | 4.0 javax | 6.0 jakarta | Recompile + deployment |
| Spring Framework | 5.x | Jakarta-compatible line | Framework release notes |
| Spring Security | Existing | Compatible release | Login/CSRF/session tests |
| JDBC driver | Existing | Supported JDK/DB line | Connection/query tests |
| Logging | Existing | Compatible APIs | Startup/logging tests |
| Monitoring agent | Existing | Target JDK/Tomcat | Agent startup/JMX tests |
| Native library | Existing | Target JDK/OS | TLS/connector startup tests |

Các version trong cột chỉ minh họa. Điền version thực tế của ứng dụng và kiểm tra support policy của từng vendor/project.

### 11.2. Dùng dependency convergence và SBOM

- Xuất dependency tree và SBOM cho artifact hiện tại.
- So dependency versions trước/sau.
- Phát hiện duplicate classes, Servlet APIs và vulnerable components.
- Kiểm tra JAR nào là container-provided và JAR nào đóng trong WAR.
- Pin versions trong BOM/lockfile.
- Rebuild từ source sạch; không chỉ copy thư viện runtime cũ vào image mới.

### 11.3. Không dùng latest trong migration record

Ghi exact version, ví dụ Tomcat target patch, JDK build, framework patch và image digest. Tag mutable như `latest` khiến cùng một migration pipeline có thể chạy trên binary khác nhau ở hai thời điểm.

## 12. Kiểm tra cấu hình deployment và WAR packaging

Tomcat upgrade có thể không yêu cầu sửa source Servlet nhưng vẫn làm thay đổi cách WAR được triển khai hoặc cách container tìm resources.

Kiểm tra:

- WAR có đúng structure `WEB-INF/classes` và `WEB-INF/lib`.
- `web.xml` version/namespace và metadata completeness.
- Servlet/Filter/Listener annotations có được scan.
- `ServletContainerInitializer` và `META-INF/services` providers có được phát hiện.
- Context path và parallel deployment naming.
- External Context descriptor và per-host resources.
- DefaultServlet, welcome files, static resource caching.
- JSP/Jasper compiler/runtime compatibility.
- File permissions cho temp, work, uploads và logs.
- WAR expansion, deployment scanning và autoDeploy policy.

### 12.1. Build artifact một lần, promote cùng artifact

Một migration dễ tái lập nên:

1. Build WAR/JAR từ source commit đã xác định.
2. Lưu checksum và SBOM.
3. Test chính artifact đó trên Tomcat target.
4. Promote cùng artifact qua staging/production.
5. Không rebuild với dependency versions khác giữa các môi trường.
6. Ghi image digest và Tomcat distribution checksum.

Nếu build lại giữa staging và production, test staging không còn chứng minh binary production giống nhau.

### 12.2. WAR deploy thành công chưa đủ

Startup success chỉ chứng minh container có thể deploy Context. Cần test request thực, mapping, Filter chain, security, JNDI, sessions, error pages, JSP/static resources nếu dùng, và undeploy/redeploy lifecycle.

## 13. Session, persistence và serialization trong migration

Một Tomcat upgrade có thể làm thay đổi JDK, class definitions, session Manager, serialization behavior hoặc clustering protocol. Session state là dữ liệu runtime; không mặc định nó tương thích giữa hai nhánh.

Câu hỏi cần trả lời:

- Session đang lưu local memory, persistent Manager, database, Redis hay Tomcat Cluster?
- Có session đang sống qua rolling upgrade không?
- Session attributes có Serializable và có class version phụ thuộc?
- Class nào được serialize bởi application, framework hoặc security context?
- Có lưu object implementation nội bộ của framework trong session không?
- Session replication giữa nodes chạy hai Tomcat versions có được hỗ trợ không?
- Cookie name/path/domain/route suffix có đổi?
- Failover/restart có yêu cầu giữ login/cart state không?

### 13.1. Không giả định rolling upgrade session tương thích

Nếu old/new nodes dùng class hoặc serialization format khác, một node có thể không deserialize session do node kia ghi. Đối với cluster, kiểm tra tài liệu Manager/cluster và chạy interoperability tests với **đúng cặp phiên bản**. Nếu không có cam kết tương thích, chọn maintenance window, drain sessions, externalize state hoặc chấp nhận re-authentication theo policy.

### 13.2. Giảm coupling session

Ưu tiên lưu dữ liệu session gọn, versioned và serializable; tránh lưu object graph lớn hoặc implementation classes của framework. Business data quan trọng nên ở durable store với transaction, không chỉ dựa vào HttpSession.

### 13.3. Session migration test

- Tạo test session bằng node nguồn.
- Ghi marker không nhạy cảm và xác định session ID/cookie an toàn.
- Chuyển request qua node đích theo đúng failover design.
- Kiểm tra deserialize, attributes, auth state, timeout và invalidation.
- Test cả session mới tạo trên node đích.
- Không đưa raw session ID hoặc serialized session dump vào logs.

## 14. Connector, TLS và reverse proxy compatibility

Sau khi đổi Tomcat/JDK, kiểm tra lại từng HTTP/AJP Connector và các hop proxy. Không chỉ so file server.xml; TLS defaults phụ thuộc cả JDK provider, native library và proxy.

### 14.1. HTTP Connector

Kiểm tra protocol handler (NIO, NIO2 hoặc APR/native path), address/port/bind interface, firewall rules, maxThreads/shared Executor/maxConnections/acceptCount, connectionTimeout/keepAliveTimeout, request body/header limits, URI parsing, HTTP/2/ALPN và AJP secret/address binding nếu AJP tồn tại.

### 14.2. TLS và certificate

- JDK version/provider có hỗ trợ protocol/cipher cần thiết không?
- Tomcat Native/OpenSSL version có tương thích target JDK/OS?
- Certificate chain, SAN, expiry và keystore format có hợp lệ?
- TLS protocol/cipher defaults có thay đổi không?
- SNI virtual hosts và multiple certificates có hoạt động?
- Client legacy còn dùng protocol/cipher đã bị loại bỏ?
- Proxy→Tomcat dùng HTTP hay HTTPS, có xác minh backend certificate không?

**Không hạ TLS security để né incompatibility** nếu chưa xác định client nào và vì sao. Thay client hoặc certificate/proxy policy theo tiêu chuẩn an toàn; exception phải có thời hạn và owner.

### 14.3. Reverse proxy và forwarded headers

Nâng Tomcat có thể làm thay đổi behavior hoặc cấu hình liên quan RemoteIpValve, access logging và request scheme/client address. Kiểm tra trusted proxy ranges, header normalization, X-Forwarded-For/Proto, public Host/path rewrite, redirect Location, cookie Path, LB health path, keep-alive timeout, body limits và client IP trong AccessLogValve.

### 14.4. Test qua cả hai hop

Một test trực tiếp tới Tomcat không chứng minh public TLS/proxy behavior. Test riêng:

1. Client → public LB HTTPS.
2. LB → Tomcat upstream.
3. Tomcat → external dependencies.

Nếu production terminate TLS ở LB, kiểm tra public certificate ở LB và backend protocol/certificate ở hop nội bộ theo topology.

## 15. Security changes và hardening

Migration guide/changelog có thể siết security defaults, loại bỏ cipher/protocol yếu, thay đổi access restrictions hoặc sửa lỗi bảo mật. Hãy xem security là một workstream riêng.

### 15.1. Rà soát security surface

- Tomcat Manager/Host Manager apps, roles và remote access.
- Shutdown port, JMX remote và monitoring endpoints.
- AJP/HTTP Connector bind addresses và secret.
- Default web.xml, directory listing, error reports và server banner.
- TLS versions/ciphers, certificate validation, trust stores.
- Realm/authentication, password digests và role mappings.
- AccessLogValve pattern và PII/session data.
- File permissions của config, secrets, webapps, logs, temp.
- User chạy Tomcat, process capabilities và container permissions.
- Native library supply chain và vulnerability status.

### 15.2. Không sao chép security exception cũ

Nếu source branch cho phép protocol/cipher/attribute đã bị target loại bỏ, đừng tự bật compatibility flags chỉ để test pass. Xác định dependency/client cũ; lập phương án thay thế và kiểm tra theo policy. Exception chỉ dùng khi target docs hỗ trợ rõ, risk được phê duyệt và có expiry.

### 15.3. Security regression tests

- Anonymous vs authenticated endpoints.
- Role/authorization boundaries.
- CSRF, session fixation và logout.
- Cookie Secure/HttpOnly/SameSite.
- TLS certificate/hostname verification.
- Request parsing/body limits và proxy trust.
- Manager/JMX/AJP không bị public expose.
- Access logs không ghi token/session IDs.
- Default error pages không lộ stack traces/configuration.

## 16. Logging, monitoring và operational integrations

Nâng cấp có thể đổi JULI logging, logging APIs, JMX object names/attributes, metrics exporters hoặc monitoring agent compatibility.

### 16.1. Kiểm tra logging

- File path và owner/permissions.
- Rotation, retention, timezone và log format.
- Console/stdout behavior trong containers.
- JULI handlers và application logging bridge.
- AccessLogValve pattern, request attributes và remote IP.
- Error logs khi startup/deploy/Connector fails.
- Redaction và privacy policy.
- Disk usage/inodes và log shipper parsing.

### 16.2. Kiểm tra monitoring

- JMX MBeans có đổi ObjectName/attribute?
- Exporter/agent có hỗ trợ target JDK/Tomcat?
- Metric unit/name/labels có đổi?
- Alert threshold có còn hợp lý với default mới?
- Thread/Executor/connection metrics có semantics khác?
- Session Manager/cluster metrics còn được thu thập?
- Health/readiness endpoints có phụ thuộc dependency khác sau upgrade?

Không chỉ kiểm tra dashboard còn hiển thị dữ liệu; so giá trị thực tế với JMX/runtime và bảo đảm alert phát hiện được lỗi mới.

### 16.3. Baseline trước và sau

Lưu baseline có cùng workload và time window:

- Request rate, p50/p95/p99 latency, 4xx/5xx.
- Busy threads/Executor queue/connections.
- CPU, RSS, heap, GC pauses.
- DB pool active/idle/waiters và query latency.
- Session count, login errors, replication errors.
- TLS handshake failures và upstream resets.
- Startup/redeploy time, log volume và disk.

## 17. Performance compatibility: không chỉ nhìn benchmark trung bình

Một nhánh Tomcat mới có thể thay đổi protocol handling, TLS, classloading, garbage collection interactions hoặc thread model. Kết quả performance cần so sánh trong điều kiện kiểm soát.

### 17.1. Thiết kế benchmark công bằng

- Dùng cùng hardware/container limits và JDK policy phù hợp.
- Pin chính xác Tomcat, JDK, application artifact và dependencies.
- Dùng cùng dataset, DB snapshot và network topology.
- Warm up trước khi đo.
- Chạy cùng concurrency, request mix và duration.
- So p50/p95/p99, throughput goodput, errors và saturation.
- Lặp lại để hiểu variance; tránh kết luận từ một run.
- Kiểm tra GC/CPU/threads/DB waits khi kết quả khác.

### 17.2. Các dấu hiệu cần giải thích

| Quan sát | Hướng điều tra |
|---|---|
| p99 tăng, throughput không đổi | Queueing, GC, lock, downstream latency |
| CPU tăng mạnh | TLS/serialization/GC/code path |
| Busy threads tăng | Blocking downstream hoặc worker saturation |
| Connections tăng | Keepalive/pool reuse/client behavior |
| Startup chậm hơn | Class scanning, JSP compilation, resource loading |
| RSS tăng nhưng heap tương đương | Native/direct buffers, metaspace, thread stacks |
| Error 4xx tăng | Request parsing/default/security behavior |
| TLS handshake fail | Client compatibility, cert, provider |

### 17.3. Không tune trước khi biết thay đổi nào gây regression

Nếu upgrade làm p99 tăng, trước tiên so config/defaults, JDK/GC, DB/query và request mix. Không thay cùng lúc maxThreads, heap, keep-alive và TLS cipher rồi mất khả năng xác định yếu tố nào tác động.

## 18. Cluster, replication và mixed-version operation

Rolling upgrade của nhiều Tomcat nodes khó hơn nâng một server đơn lẻ. Cần kiểm tra Tribes channel protocol/membership, Session Manager replication semantics, serialization compatibility giữa old/new nodes, cluster transport/TLS PSK/native library, member IDs/secure ports/network policies, LB sticky route/health/drain và version skew support.

### 18.1. Không giả định mixed-version cluster được hỗ trợ

Nếu docs không xác nhận old/new nodes có thể trao đổi cluster messages hoặc session state tương thích, không rolling upgrade trực tiếp trên cùng cluster. Chọn một trong các chiến lược:

- Maintenance window và nâng toàn cụm cùng lúc.
- Tạo cluster mới rồi chuyển traffic theo blue/green.
- Tách session state khỏi Tomcat replication nếu kiến trúc hỗ trợ.
- Cho người dùng re-authenticate khi chấp nhận được.
- Chạy interoperability test trên đúng cặp versions trước production.

### 18.2. Drain node trước khi thay phiên bản

1. Ngừng đưa request mới vào node theo LB drain policy.
2. Chờ requests đang chạy hoàn tất trong deadline.
3. Đánh giá sessions sticky/in-memory và background jobs.
4. Xác nhận session persistence/replication theo thiết kế.
5. Dừng Tomcat sạch và kiểm tra process/ports.
6. Thay binary/config/deploy artifact đã kiểm chứng.
7. Start node, đợi readiness và smoke tests.
8. Chỉ đưa node vào LB khi health và capacity đạt.
9. Theo dõi member view/session continuity khi có cluster.
10. Lặp lại theo rollout plan đã phê duyệt.

## 19. Data compatibility và rollback không chỉ là đổi binary

Một migration có thể thay đổi schema database, serialized session, persistent Store, JNDI resource hoặc format file runtime. Rollback binary không tự hoàn tác dữ liệu.

### 19.1. Kiểm tra stateful components

- Database schema migration có backward compatible không?
- Có application release cũ còn chạy song song?
- Session data format có được old version đọc lại?
- File uploads/cache/index có được target thay đổi format?
- JNDI resource name/type có đổi?
- TLS certificate/secret rotation có ảnh hưởng old nodes?
- Log/metrics schema có thay đổi consumer?
- Scheduled jobs có chạy hai lần trong blue/green?

### 19.2. Expand-contract cho database

1. **Expand:** thêm schema/column/index tương thích với code cũ.
2. Deploy code mới có thể đọc schema cũ và mới.
3. Backfill dữ liệu có kiểm soát.
4. Chuyển traffic và quan sát.
5. **Contract:** chỉ xóa cột/API cũ sau khi rollback window kết thúc.

Không chạy destructive schema migration trước khi biết old binary còn có thể rollback hay không.

### 19.3. Rollback plan phải xác định data boundary

Trả lời trước:

- Binary cũ có chạy được trên JDK/container image hiện tại?
- Config cũ có tương thích với Tomcat target sau rollback?
- Session/cached state do bản mới ghi có được bản cũ đọc?
- Database schema có còn tương thích?
- Certificate/PSK có còn hiệu lực?
- Có cần restore snapshot hay chỉ redeploy old artifact?
- Ai quyết định rollback và ngưỡng kích hoạt?

## 20. Quy trình migration theo giai đoạn

Một migration tốt có các giai đoạn với điều kiện vào/ra rõ ràng. Không nên biến việc đọc guide thành checklist không có owner.

~~~mermaid
flowchart TD
    I["Inventory source environment"] --> G["Read migration guides"]
    G --> A["Assess impact and compatibility"]
    A --> B["Build target image/runtime"]
    B --> T["Compile and automated tests"]
    T --> D["Deploy to isolated target"]
    D --> V["Integration/security/performance validation"]
    V --> P["Canary or blue-green rollout"]
    P --> M["Monitor and decide"]
    M --> R["Complete migration"]
    M --> X["Rollback / remediation"]
~~~

### 20.1. Phase 1 — Inventory và baseline

- Chụp chính xác Tomcat/JDK/framework versions và image digest.
- Ghi CATALINA_HOME/BASE, Connector/Host/Context, JVM flags.
- Xuất dependency tree/SBOM và artifact checksum.
- Liệt kê custom Valves/Realms/Listeners/Factories.
- Ghi JNDI, session, clustering, TLS và proxy architecture.
- Thu baseline traffic, errors, p95/p99, CPU/GC/DB/session metrics.
- Xác định data owner, application owner và change authority.

**Exit criteria:** có source-of-truth cho runtime, config, artifact và stateful dependencies.

### 20.2. Phase 2 — Impact assessment

Tạo change register. Mỗi mục migration guide được ánh xạ thành trích dẫn/tên tài liệu và release section, nhóm thay đổi, thành phần bị ảnh hưởng, mức độ, owner/remediation, test evidence và rollback condition.

**Exit criteria:** không còn breaking changes chưa có owner/plan; mọi risk cao có quyết định rõ.

### 20.3. Phase 3 — Build target environment

- Pin target Tomcat distribution và JDK image.
- Render cấu hình theo target reference.
- Rebuild application/dependencies cho namespace/spec đích.
- Cập nhật custom extensions/agents/native libraries.
- Tạo secrets/certificates theo lifecycle policy.
- Dùng cùng artifact đã checksum cho các môi trường.
- Giữ source environment còn khả năng khôi phục.

**Exit criteria:** clean build, dependency scan và target Tomcat startup pass.

### 20.4. Phase 4 — Test compatibility

Chạy compile/unit, WAR deployment, Servlet integration, JNDI/session/security, Connector/proxy, cluster, load/soak và rollback tests theo scope. Không bỏ qua test chỉ vì ứng dụng mở được trang home.

**Exit criteria:** acceptance criteria pass, critical errors bằng 0, performance/security regression được chấp nhận hoặc có mitigation đã duyệt.

### 20.5. Phase 5 — Rollout và observe

Chọn maintenance window, canary, blue/green hoặc rolling tùy khả năng tương thích state. Drain old nodes, deploy target, readiness/smoke, tăng traffic từng bước và theo dõi workload đại diện.

**Exit criteria:** SLO, business flows, session, dependency và security signals ổn định trong observation window.

### 20.6. Phase 6 — Close và decommission

Chốt migration record và exact target versions, cập nhật runbooks/monitoring/CMDB/SBOM, thu hồi old credentials/unused endpoints, decommission old nodes sau rollback window, lưu evidence theo retention và giao follow-up owner.

## 21. Test strategy: mỗi thay đổi cần loại bằng chứng tương ứng

| Test layer | Mục tiêu | Ví dụ |
|---|---|---|
| Compile/static | API/source/dependency compatibility | Recompile WAR, dependency convergence |
| Startup | JVM/container/config parse | Tomcat starts, Connector binds |
| Deployment | WAR/context/lifecycle | Context starts, Servlet/Filter/SCI loaded |
| Functional | User-facing contract | Login, forms, upload, redirects |
| Protocol | HTTP/TLS/Connector | TLS, headers, URI, keep-alive |
| Security | Hardening and access control | AuthZ, CSRF, cookies, certificate |
| Stateful | Session/data | Session continuity, JNDI, database |
| Cluster | Multi-node behavior | Membership, replication, failover |
| Performance | Capacity and latency | Load, soak, p95/p99, GC |
| Recovery | Rollback and restart | Old binary/config/data compatibility |

### 21.1. Smoke tests không thay acceptance tests

Một endpoint trả 200 chỉ chứng minh một request path. Acceptance phải cover business critical flows và negative cases. Ví dụ login thành công cần test thêm role mismatch, session expiry, logout, CSRF và failover nếu ứng dụng có cluster.

### 21.2. Test exact target topology

Nếu production dùng external Tomcat với custom Realm, JNDI, TLS, shared Executor và reverse proxy, một test Spring Boot embedded Tomcat không chứng minh các component external đó tương thích. Dựng staging topology càng gần production càng tốt, hoặc mô tả rõ những khác biệt chưa kiểm chứng.

### 21.3. Test upgrade từ state thật

Fresh install chỉ kiểm tra target startup. Upgrade cần kiểm tra config cũ, deployed WAR, persisted files, session state, certificates/secrets và data đang tồn tại. Chuẩn bị snapshot/clone đã sanitize để test migration path.

## 22. Migration test matrix theo thành phần

| Thành phần | Kiểm tra trước/sau | Điều kiện PASS |
|---|---|---|
| JDK | Version, flags, GC, native | JVM khởi động, không có unsupported options |
| Tomcat | Binary, startup, shutdown | Không startup errors; clean stop |
| Connector | Port, protocol, timeout, limits | Runtime values đúng và HTTP tests pass |
| Host/Context | Host/path/deployment | WAR deploy đúng Context |
| Servlet/JSP | APIs, mappings, JSP compile | Routes/rendering đúng |
| Filters/Listeners | Registration/order/lifecycle | Auth/encoding/cleanup đúng |
| JNDI/Realm | Resource lookup/auth | Lookup/login/authorization pass |
| TLS/proxy | Cert, SNI, forwarded headers | Public và upstream hops pass |
| Session | Cookie/timeout/persistence | Continuity theo policy |
| Cluster | Membership/replication | Mixed-version support được chứng minh hoặc không trộn |
| Logging | JULI/access/app logs | Rotation, fields, redaction pass |
| JMX/metrics | MBeans/exporters | Metrics có giá trị và alerts đúng |
| OS/container | UID, memory, ports, disk | Resource/security policy pass |
| Rollback | Old binary/config/data | Rollback diễn tập thành công |

## 23. Canary, rolling và blue-green: chọn theo state

### 23.1. Canary

Chuyển một phần traffic tới node/version mới để quan sát. Phù hợp khi session/state có thể chia sẻ hoặc không yêu cầu interoperability nguy hiểm, LB route theo node/version, metrics đủ chi tiết và rollback nhanh.

Canary không an toàn nếu old/new nodes không thể chia sẻ session/cluster messages mà request có thể đi luân phiên giữa chúng.

### 23.2. Rolling

Thay từng node trong cùng pool. Chỉ chọn khi version skew được support, session/cluster protocol tương thích, LB drain/readiness hoạt động, đủ N-1 capacity, data schema tương thích ngược và old/new nodes cùng phục vụ được user/session contract.

### 23.3. Blue-green

Dựng pool mới tách biệt, test rồi chuyển traffic. Phù hợp khi cần cô lập binary/config, nhưng stateful data vẫn có thể dùng chung và cần compatibility. Blue-green không tự giải quyết session serialization hoặc database schema conflicts.

### 23.4. Maintenance window

Dùng khi có breaking namespace, incompatible sessions, protocol/cluster change hoặc cần stop toàn bộ nodes. Chuẩn bị user notice, drain, backup, data migration, restart sequence và rollback trigger.

## 24. Readiness, liveness và traffic cutover

Nâng cấp làm thay đổi thời gian startup, Context initialization hoặc dependency warm-up. Readiness chỉ cho phép traffic khi ứng dụng có thể phục vụ contract; liveness xác định process cần restart, không nên phụ thuộc mọi remote dependency theo cách tạo restart storm.

### 24.1. Trình tự cutover

1. Deploy node/pool mới nhưng chưa nhận user traffic.
2. Xác minh Tomcat process, Connector, Context và application readiness.
3. Chạy smoke tests read-only và business test data riêng.
4. Kiểm tra TLS, proxy headers, JNDI và session policy.
5. Kiểm tra metrics/logging/alerts.
6. Chuyển một phần traffic.
7. So p95/p99, errors, CPU/GC, DB waits và session failures.
8. Tăng traffic theo gate đã định.
9. Chỉ decommission pool cũ sau rollback window.

### 24.2. Đừng dùng liveness để ép restart do dependency outage

Nếu DB down, app readiness có thể fail theo policy; nhưng liveness restart liên tục mọi Tomcat nodes có thể làm connection storm nặng hơn. Probe semantics phải phản ánh đúng mục tiêu và khả năng phục hồi.

## 25. Rollback: thiết kế trước khi bắt đầu

Rollback plan cần là quy trình có thể diễn tập, không phải dòng “revert image tag”.

### 25.1. Điều kiện rollback

Định nghĩa threshold cụ thể trước change:

- 5xx hoặc authentication failures vượt ngưỡng.
- p95/p99 vượt SLO trong thời gian quy định.
- Startup/Context failures trên một tỷ lệ node.
- Session loss/serialization errors.
- TLS handshake hoặc upstream connect failures.
- Database pool/queue saturation.
- Security regression hoặc data integrity risk.

Threshold phải dựa SLO và baseline của hệ thống, không dùng số mẫu cho mọi workload.

### 25.2. Quy trình rollback

1. Incident/change owner xác nhận trigger.
2. Dừng rollout/tắt canary.
3. Route traffic về pool cũ nếu pool cũ còn healthy.
4. Drain pool mới và tránh nhận thêm writes nếu cần.
5. Xác định session/state đã được bản mới ghi.
6. Rollback binary/config/JDK/container theo plan.
7. Đảm bảo database/schema và secrets còn tương thích với old version.
8. Smoke test các business flows.
9. Theo dõi error/latency/session và data integrity.
10. Ghi lại những dữ liệu không thể rollback và remediation.

### 25.3. Roll-forward có thể an toàn hơn rollback

Nếu target đã ghi dữ liệu không tương thích ngược hoặc schema đã contract, rollback có thể gây mất dữ liệu. Khi đó sửa lỗi và roll-forward có thể an toàn hơn, với quyết định của owner/incident commander. Phải biết trước điểm không thể quay lại.

## 26. Ví dụ migration record

Một record có thể được tổ chức như sau:

~~~yaml
migration:
  id: tomcat-branch-upgrade-2026-01
  source:
    tomcat: 9.0.x
    java: 11
    servlet: 4.0
  target:
    tomcat: 10.1.x
    java: 17
    servlet: 6.0
  strategy: blue-green
  changes:
    - id: namespace
      category: breaking
      impact: application-and-dependencies
      owner: application-team
      action: migrate-servlet-api-to-jakarta
      evidence:
        - clean-build
        - dependency-scan
        - war-deployment-test
    - id: connector-defaults
      category: changed-default
      impact: container-config
      owner: platform-team
      action: compare-effective-connector-values
      evidence:
        - startup-log-review
        - jmx-validation
        - http-load-test
  rollback:
    trigger: "predefined SLO or critical functional regression"
    old_artifact_retained: true
    database_backward_compatible: true
~~~

Đây là **schema minh họa**, không phải file cấu hình Tomcat. Không điền version, owner hay rollback condition giả vào change record thật. Lưu document references, checksums, test run IDs và approval evidence theo quy trình tổ chức.

## 27. Bài lab: đọc migration guide và lập compatibility matrix

**Mục tiêu:** luyện cách chuyển một phát hiện trong migration guide thành action/test có thể kiểm chứng.

### 27.1. Chuẩn bị

- Một Tomcat lab source version và target version đã chọn.
- JDK source/target tương ứng, framework demo và WAR mẫu.
- Migration guide, changelog, target config reference.
- Config files đã sanitize; dependency tree/SBOM.
- Một staging database với dữ liệu giả.
- Không dùng production secrets hoặc user sessions.

### 27.2. Bước thực hiện

1. Ghi source/target version tuple.
2. Đọc migration guide của target và các nhánh trung gian.
3. Đánh dấu các dòng Required/Removed/Deprecated/Changed default/Security.
4. Lập compatibility matrix cho JDK, Servlet API, framework và dependencies.
5. So source config với target reference.
6. Rebuild WAR và inspect namespace/dependency scope.
7. Deploy lên Tomcat target mới trong môi trường cô lập.
8. Chạy Servlet, JNDI, session, TLS, logging và JMX smoke tests.
9. Chạy load test có giới hạn và so baseline.
10. Diễn tập rollback về source environment hoặc chứng minh điểm không thể rollback.
11. Ghi migration record với evidence và unresolved risks.

### 27.3. Điều kiện PASS

- Mọi required changes có action/owner.
- Không có dependency javax/jakarta mismatch chưa xử lý.
- Target Tomcat/JDK startup và WAR deploy thành công.
- Functional/security/session/connector tests pass.
- Metrics và logging hoạt động.
- Rollback path được kiểm chứng hoặc risk được phê duyệt.
- Không dùng dữ liệu thật/secret trong test artifacts.

## 28. Bài lab: so sánh Connector và TLS defaults

**Mục tiêu:** chứng minh cấu hình được parse và giá trị runtime đúng theo target.

1. Ghi source Connector XML, SSLHostConfig và JVM/native versions.
2. Đọc target HTTP Connector và SSL/TLS reference.
3. Tạo target config trong lab, chỉ giữ thuộc tính đã xác minh.
4. Khởi động Tomcat; lưu startup warnings/errors.
5. Kiểm tra actual listening address/port.
6. Dùng JMX/runtime tools xem Connector/Executor values.
7. Kiểm tra TLS certificate/SNI/protocol bằng client được phép.
8. Gửi HTTP request với method/path/headers hợp lệ và invalid.
9. So p95/p99, connection counts, handshake failures và errors.
10. Restore lab config và ghi diff.

Không dùng `openssl s_client` với tùy chọn bỏ certificate verification để đánh dấu TLS test pass. Nếu certificate không tin cậy, đó là test failure cần được giải thích.

## 29. Bài lab: session và rolling upgrade compatibility

**Mục tiêu:** không mặc định session data giữa hai version có thể đọc lẫn nhau.

1. Dùng hai Tomcat nodes trong lab, source và target versions theo kế hoạch.
2. Kiểm tra docs về mixed-version cluster/Manager compatibility.
3. Tạo test session với marker vô hại trên source node.
4. Chuyển request sang target node qua LB/sticky route theo scenario.
5. Quan sát membership, serialization/deserialization và session state.
6. Tạo session mới ở target; kiểm tra behavior nếu request quay lại source.
7. Test session expiry/logout và cookie flags.
8. Nếu có lỗi incompatibility, ghi rõ mixed-version operation không được support và chọn phương án cutover phù hợp.
9. Dừng nodes, xóa session/test data và secrets tạm.

Không đưa raw JSESSIONID hoặc serialized session dump vào report.

## 30. Bài lab: dependency graph và namespace transition

**Mục tiêu:** phát hiện dependency dùng Servlet namespace cũ trước khi deploy lên Tomcat Jakarta.

### 30.1. Chuẩn bị

- Một WAR lab dựa trên Servlet API cũ và một nhánh code đã chuyển Jakarta.
- Build tool và dependency tree.
- Một số library demo dùng Servlet types trong public method signatures.
- Tomcat target riêng trong lab.

### 30.2. Bước thực hiện

1. Xuất dependency tree của source artifact.
2. Tìm các dependency chứa `javax.servlet` và xác định lý do chúng xuất hiện.
3. Kiểm tra compile scope, runtime scope, `WEB-INF/lib` và shared libraries.
4. Nâng framework/library lên bản hỗ trợ Jakarta.
5. Chuyển source imports, annotations và descriptors.
6. Rebuild từ clean workspace.
7. Inspect WAR và dependency report.
8. Deploy lên Tomcat target, đọc startup logs.
9. Test Servlet, Filter, Listener, security và JSP nếu có.
10. Ghi các dependency chưa có bản tương thích và quyết định thay thế/remediation.

### 30.3. Điều kiện PASS

- Không còn dependency Servlet namespace cũ ngoài ngoại lệ đã xác định.
- Build và deployment trên target thành công.
- Không có duplicate Servlet APIs trong WAR.
- Các integrations có Servlet types đều pass.
- Không dùng binary transformation như bằng chứng duy nhất.

## 31. Bài lab: rollback và backward-compatible data

**Mục tiêu:** kiểm tra rollback thực sự có thể thực hiện sau khi phiên bản mới đã ghi dữ liệu.

1. Clone database/schema test đã sanitize.
2. Giữ lại artifact và config source version.
3. Triển khai target version và thực hiện một số writes test.
4. Kiểm tra schema/data changes do target tạo.
5. Thử chạy source version với dữ liệu mới trên clone.
6. Ghi lại lỗi deserialize/schema/behavior nếu có.
7. Nếu rollback không tương thích, thử expand-contract hoặc roll-forward plan.
8. Khôi phục clone về snapshot và xác nhận data integrity.
9. Ghi rõ điểm không thể rollback và approval cần có.

Không chạy destructive downgrade trên database production để “xem có hoạt động không”. Lab phải dùng bản sao dữ liệu và có owner phê duyệt.

## 32. Case study: nâng Tomcat 9 lên 10.1 và bỏ sót namespace

**Bối cảnh giả định:** Đội vận hành thay Tomcat 9 bằng Tomcat 10.1 và giữ nguyên WAR. Container khởi động, nhưng Context deployment thất bại; log có class/interface incompatibility.

### 32.1. Điều tra

1. Tomcat process và Connector đều khởi động.
2. Context của ứng dụng không deploy thành công.
3. Dependency tree cho thấy một custom Filter vẫn implement `javax.servlet.Filter`.
4. WAR dùng `jakarta.servlet` API của container đích.
5. Hai interface không tương thích ở binary level; filter cũ không thể được container Jakarta coi là Servlet Filter hợp lệ.

### 32.2. Sai lầm ban đầu

- Chỉ đổi Tomcat binary.
- Chỉ đổi một số imports trong source.
- Không kiểm tra dependency bắc cầu và shared libraries.
- Chỉ chạy một smoke test tới root host, không kiểm tra Context deployment.
- Không đọc migration guide cho namespace transition.

### 32.3. Cách khắc phục

- Nâng custom Filter/library lên bản Jakarta-compatible hoặc thay thế.
- Kiểm tra toàn bộ dependency graph và test utilities.
- Rebuild WAR sạch, inspect classpath/WEB-INF/lib.
- Deploy trên Tomcat 10.1 staging.
- Test filter mappings, security, session, error dispatch và business routes.
- Giữ old Tomcat/WAR artifact và data contract trong rollback window.

**Bài học:** Tomcat process và Connector có thể khỏe trong khi WAR không tương thích. Migration phải xác minh container **và** application deployment.

## 33. Case study: TLS default thay đổi làm một client cũ thất bại

**Bối cảnh giả định:** Sau khi nâng JDK/Tomcat, đa số clients vẫn kết nối HTTPS nhưng một thiết bị legacy báo handshake failure.

### 33.1. Khoanh vùng

- DNS/TCP tới public endpoint pass.
- Certificate chain hợp lệ cho client hiện đại.
- Handshake failure chỉ xuất hiện từ client dùng TLS/cipher cũ.
- Proxy TLS logs chỉ ra protocol/cipher negotiation không có điểm chung.
- Tomcat internal HTTP hop không liên quan nếu TLS terminate tại LB.

### 33.2. Cách xử lý

1. Xác định TLS termination point và client capability thực tế.
2. Đối chiếu target JDK/provider/Tomcat TLS defaults.
3. Kiểm tra certificate/SNI/cipher/protocol và security policy.
4. Ưu tiên nâng client hoặc thiết bị.
5. Nếu cần compatibility exception, đánh giá risk và phê duyệt policy với expiry.
6. Test handshake từ đúng client class và test regression sau thay đổi.
7. Không tắt certificate verification hoặc bật TLS yếu trên mọi Connector chỉ để một client kết nối.

## 34. Runbook: đọc migration guide và đưa ra quyết định

### Trước khi đọc

1. Ghi source/target versions đầy đủ.
2. Xác định Java, Servlet/Jakarta, framework và packaging.
3. Thu inventory cấu hình, custom components, JNDI, sessions, TLS và cluster.
4. Chốt mục tiêu migration và compatibility requirements.

### Khi đọc guide

1. Đọc release requirements và Java baseline.
2. Đọc breaking/removal/deprecation sections.
3. Đọc config/API changes và changed defaults.
4. Đọc security and behavior changes.
5. Theo dõi các nhánh trung gian từ source tới target.
6. Đọc changelog patches liên quan.
7. Đối chiếu target config reference và Javadoc.
8. Kiểm tra framework/dependency support statements.
9. Ghi mỗi thay đổi thành task/test/owner.

### Trước khi rollout

1. Clean build và dependency/SBOM scan.
2. Deploy target trên isolated staging.
3. Test Connector, Servlet, WAR, JNDI, session, security, proxy, logging, JMX.
4. Benchmark và soak với workload tương đương.
5. Diễn tập rollback trên binary/config/data clone.
6. Chốt thresholds, observation window, owners và change approval.

### Sau rollout

1. Canary/traffic shift theo strategy đã chọn.
2. So SLO/error/latency/saturation với baseline.
3. Kiểm tra login/session/failover và business data.
4. Giữ rollback artifacts cho tới khi hết rollback window.
5. Cập nhật runbooks, inventory, SBOM và decommission old environment theo change record.

## 35. Anti-patterns khi đọc migration guide

| Anti-pattern | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ đọc changelog patch cuối | Bỏ sót major migration changes | Đọc guide theo từng nhánh |
| Chỉ so Tomcat versions | Bỏ qua Java/Servlet/framework | Lập version tuple |
| Đổi Tomcat mà không đổi javax dependencies | WAR không deploy hoặc linkage errors | Dependency graph + Jakarta migration |
| Copy server.xml cũ nguyên vẹn | Attribute/default/security không còn phù hợp | Rebuild config theo target reference |
| Chỉ test trang home | Bỏ sót JNDI/session/Filter/Realm | Acceptance matrix |
| Giả định mixed-version cluster | Session/Tribes protocol incompatibility | Verify support hoặc tách cluster |
| Rolling upgrade mà không test session | Session loss/deserialization failures | Interoperability test/drain |
| Chỉ rollback binary | Schema/state/secret không tương thích | Rollback data boundary |
| Chỉ benchmark throughput trung bình | Bỏ qua tail latency/saturation | So p95/p99/errors/resources |
| Dùng latest tags | Không tái lập được binary | Pin exact versions/digests |
| Bỏ qua deprecated APIs | Nâng cấp sau khó hơn, removal bất ngờ | Remediation register |
| Tắt TLS/auth để migration pass | Giảm bảo mật | Sửa client/config theo target contract |
| Không kiểm tra monitoring | Mất khả năng phát hiện lỗi | JMX/exporter/alert validation |
| Đánh dấu migration xong sau startup | Chưa chứng minh behavior | Acceptance, performance, recovery gates |

## 36. Checklist trước khi phê duyệt migration

### Version và tài liệu

- [ ] Source và target Tomcat versions đã được pin chính xác.
- [ ] Đã đọc migration guides cho mọi nhánh cần đi qua.
- [ ] Đã đọc changelog patch và target configuration reference.
- [ ] Java/JDK vendor/build và Servlet/Jakarta specification đã xác minh.
- [ ] Framework/dependency support matrix đã được cập nhật.
- [ ] Mỗi kết luận quan trọng có nguồn và release cụ thể.

### Ứng dụng và dependency

- [ ] Dependency tree/SBOM được lưu.
- [ ] Namespace javax/jakarta đã được rà soát.
- [ ] Custom Valves/Realms/Listeners/Factories đã compile và test.
- [ ] WAR descriptors/annotations/SCI/JSP đã test.
- [ ] Shared libraries/classloader conflicts đã kiểm tra.
- [ ] JNDI/DataSource/Realm và integration agents hoạt động.

### Cấu hình và security

- [ ] server.xml/context.xml/web.xml được đối chiếu target schema/reference.
- [ ] Changed defaults và effective values đã kiểm chứng.
- [ ] Connector/Executor/HTTP limits/timeout đã test.
- [ ] TLS/SNI/cipher/certificate/native libraries đã test.
- [ ] Proxy/RemoteIpValve/forwarded headers đúng trust boundary.
- [ ] Manager/JMX/AJP/Shutdown access được giới hạn.
- [ ] Logs/metrics không lộ secrets/session IDs/PII.
- [ ] File permissions và runtime user phù hợp.

### Stateful behavior và performance

- [ ] Session serialization/persistence/cookie/timeout đã test.
- [ ] Mixed-version cluster được support hoặc đã tránh triển khai đồng thời.
- [ ] DB schema expand-contract và backward compatibility được đánh giá.
- [ ] Performance baseline cùng workload đã có.
- [ ] p95/p99, throughput, CPU/GC/DB waits/session errors đạt acceptance.
- [ ] Startup/redeploy/stop cleanup được kiểm tra.

### Rollout và recovery

- [ ] Canary/rolling/blue-green/maintenance strategy phù hợp state.
- [ ] LB drain/readiness/liveness được xác minh.
- [ ] Artifact/config/JDK/image digests được lưu.
- [ ] Rollback binary/config/data đã diễn tập.
- [ ] Rollback trigger/owner/observation window rõ ràng.
- [ ] Có kế hoạch roll-forward nếu data không thể rollback.
- [ ] Monitoring, alerting, runbooks và support owners đã cập nhật.
- [ ] Old environment chỉ decommission sau rollback window.

### 36.1. Kiểm tra vòng đời hỗ trợ và EOL

- Xác minh nhánh nguồn còn trong thời gian nhận security fixes hay đã hết vòng đời hỗ trợ.
- Kiểm tra nhánh đích còn được Apache Tomcat duy trì và có patch line phù hợp cho production.
- Không chỉ chọn phiên bản mới nhất; chọn nhánh được hỗ trợ, đáp ứng Java/framework constraints và policy của tổ chức.
- Ghi ngày kết thúc hỗ trợ dự kiến, lịch rà soát patch và người chịu trách nhiệm nâng cấp tiếp theo.
- Nếu cần ở lại nhánh cũ vì dependency, ghi exception/risk, biện pháp giảm thiểu và ngày hết hạn; không coi exception là trạng thái dài hạn.
- Đối chiếu trang chọn phiên bản Tomcat và thông báo security của dự án trước khi chốt target.

## 37. Kết quả cần đạt sau bài học

Sau khi hoàn thành, người học có thể:

1. Phân biệt Migration Guide, Changelog, Configuration Reference, Javadoc và specification.
2. Xác định source/target version tuple gồm Tomcat, Java, Servlet, framework và dependencies.
3. Lập đường đọc tài liệu qua các nhánh trung gian.
4. Phân loại required, removed, deprecated, changed default, behavior và security changes.
5. Giải thích tác động javax.servlet → jakarta.servlet tới source, binary, framework và dependency graph.
6. Kiểm tra Java/Jakarta baseline và compatibility matrix.
7. Đọc thay đổi server.xml, Context, WAR, Connector, TLS, Realm, JNDI và classloader.
8. Đánh giá session serialization, cluster mixed-version và data backward compatibility.
9. Thiết kế migration phases, test matrix, canary/rolling/blue-green và rollback plan.
10. Dùng evidence để xác nhận target runtime, behavior, security, performance và monitoring.
11. Viết migration record và runbook có owner, source, test evidence và rollback boundary.

**Kết luận:** Đọc migration guide hiệu quả là chuyển từng thay đổi của release thành một quyết định có thể kiểm chứng: thành phần nào bị ảnh hưởng, cần sửa gì, test nào chứng minh tương thích và rollback còn an toàn tới đâu. Khi kết hợp migration guide với changelog, configuration reference, dependency inventory và test trên đúng topology, nâng cấp Tomcat trở thành một quy trình có kiểm soát thay vì một lần thay binary rồi hy vọng ứng dụng tiếp tục chạy.

## Tài liệu tham khảo

- [Apache Tomcat 9.0 — Migration Guide](https://tomcat.apache.org/migration-9.html): chuyển đổi và thay đổi trong nhánh 9.0.
- [Apache Tomcat 10.0 — Migration Guide](https://tomcat.apache.org/migration-10.html): chuyển từ Java EE namespace sang Jakarta EE và các thay đổi của nhánh 10.0.
- [Apache Tomcat 10.1 — Migration Guide](https://tomcat.apache.org/migration-10.1.html): thay đổi cần xem xét khi chuyển lên nhánh 10.1.
- [Apache Tomcat 11.0 — Migration Guide](https://tomcat.apache.org/migration-11.0.html): yêu cầu và thay đổi của nhánh 11.0.
- [Apache Tomcat 10.1 — Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): thay đổi/fixes theo release cụ thể.
- [Apache Tomcat 10.1 — Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/): cấu hình target cho Connector, Executor, Context, Host, Realm, Valves.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): protocol handler, connection limits và timeout.
- [Apache Tomcat 10.1 — SSL/TLS How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): TLS connectors, certificates và SSLHostConfig.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): webapp/container classloader behavior.
- [Apache Tomcat 10.1 — Clustering How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): session replication và cluster deployment.
- [Apache Tomcat — Jakarta EE Migration Tool](https://tomcat.apache.org/download-migration.cgi): tooling hỗ trợ namespace migration.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet API contract.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/): specification baseline của các container hỗ trợ Servlet 6.1.
- [Apache Tomcat 10.1 — System Requirements](https://tomcat.apache.org/tomcat-10.1-doc/setup.html): Java/runtime prerequisites.
- [Apache Tomcat 11.0 — System Requirements](https://tomcat.apache.org/tomcat-11.0-doc/setup.html): Java/runtime prerequisites của nhánh 11.
- [Apache Tomcat — Which Version?](https://tomcat.apache.org/whichversion.html): lựa chọn nhánh theo yêu cầu Java/specification và vòng đời phát hành.

