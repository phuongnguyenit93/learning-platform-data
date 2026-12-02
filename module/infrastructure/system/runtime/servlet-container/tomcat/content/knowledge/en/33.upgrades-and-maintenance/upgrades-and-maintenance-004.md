# Kiểm tra JSP, WebSocket, thư viện và API liên quan

## 1. Mục tiêu bài học và phạm vi

Một lần nâng cấp Apache Tomcat có thể không làm ứng dụng lỗi ngay khi khởi động. WAR vẫn deploy, trang đăng nhập vẫn trả HTTP 200, nhưng một JSP cũ chỉ lỗi khi người dùng mở trang có custom tag; WebSocket vẫn bắt tay thành công nhưng rớt kết nối sau một thời gian idle; một thư viện authentication hoặc filter không tương thích chỉ phát sinh lỗi khi đi qua luồng bảo mật; hoặc một API đã deprecated bị loại bỏ trong Servlet/JSP/EL phiên bản mới khiến ứng dụng lỗi lúc biên dịch hay runtime.

Vì vậy, kiểm tra sau nâng cấp phải bao phủ **JSP/Jasper, WebSocket, thư viện ứng dụng và các API nền tảng liên quan**. Bài học thuộc chương **Nâng cấp và bảo trì** của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Trọng tâm là xây dựng ma trận tương thích, kiểm kê dependency, kiểm thử chức năng đặc thù và phát hiện lỗi trước khi chuyển traffic production.

Sau bài học, người đọc có thể:

- Đối chiếu phiên bản Tomcat với Java, Servlet, Jakarta Pages/JSP, Expression Language, WebSocket và các API liên quan.
- Nhận diện thay đổi namespace từ javax.* sang jakarta.* khi chuyển Tomcat 9 lên Tomcat 10+.
- Phân biệt API do container cung cấp với implementation/thư viện ứng dụng phải đóng gói trong WAR.
- Kiểm tra JSP bằng Jasper, precompile, taglib/TLD, JSTL, custom tags, EL và classpath.
- Kiểm thử WebSocket handshake, endpoint lifecycle, message, close, timeout, proxy upgrade, TLS, authentication và reconnect.
- Kiểm kê các thư viện servlet filters, listeners, security, JSON, validation, logging, JDBC và custom container integrations.
- Phát hiện duplicate API JAR, javax/jakarta mixing, dependency mediation sai và lỗi classloader.
- Dùng dependency tree, archive inspection, bytecode scanning và integration tests để tạo bằng chứng tương thích.
- Thiết kế regression suite trước/sau nâng cấp và rollout có canary, observability, rollback.
- Viết runbook phân loại các lỗi JSP compilation, TLD scanning, WebSocket 404/400/502/close, ClassNotFoundException và NoSuchMethodError.

Các ví dụ chính sử dụng Tomcat 10.1 và Tomcat 11 theo tài liệu hiện hành. Khi cần minh họa ứng dụng legacy, bài cũng nhắc Tomcat 9.0. Tomcat 10.0 đã bị superseded/end-of-life; không chọn nhánh này cho triển khai mới. Luôn xác minh bản vá Tomcat, JDK, framework và dependencies thực tế trước khi chốt ma trận hỗ trợ.

## 2. Bắt đầu bằng ma trận tương thích phiên bản

Tomcat không phải một Java EE/Jakarta EE application server đầy đủ. Nó cung cấp các phần Servlet container cùng JSP/Jakarta Pages, EL, WebSocket và một số APIs liên quan. Vì vậy, nâng Tomcat có thể thay đổi contract mà WAR nhìn thấy, dù source code ứng dụng không đổi.

### 2.1. Ma trận các nhánh Tomcat quan trọng

| Tomcat | Java tối thiểu | Servlet | JSP / Jakarta Pages | EL | WebSocket | Namespace nền tảng |
|---|---:|---|---|---|---|---|
| 9.0.x | 8 | Servlet 4.0 | JSP 2.3 | EL 3.0 | WebSocket 1.1 | javax.* |
| 10.0.x | 8 | Servlet 5.0 | Pages 3.0 | EL 4.0 | WebSocket 2.0 | jakarta.* |
| 10.1.x | 11 | Servlet 6.0 | Pages 3.1 | EL 5.0 | WebSocket 2.1 | jakarta.* |
| 11.0.x | 17 | Servlet 6.1 | Pages 4.0 | EL 6.0 | WebSocket 2.2 | jakarta.* |

Tomcat 10.0 là nhánh chuyển tiếp đã kết thúc vòng đời hỗ trợ; bảng giữ lại để giải thích khác biệt khi đọc dependency hoặc migration notes cũ. Với dự án mới, ưu tiên một nhánh Tomcat đang được hỗ trợ và tương thích với framework.

### 2.2. Vì sao không thể chỉ so major version?

Tomcat 10.0 và 10.1 cùng bắt đầu bằng số 10 nhưng cung cấp Servlet/JSP/EL/WebSocket versions khác nhau. Tomcat 10.1 cũng yêu cầu Java 11, trong khi Tomcat 10.0 chấp nhận Java 8. Tomcat 11 nâng baseline lên Java 17 và các APIs mới hơn.

Một thư viện compile được trên Java 17 chưa chắc tương thích Servlet 6.1; một ứng dụng dùng jakarta.servlet có thể vẫn fail trên Tomcat 11 nếu thư viện gọi phương thức đã bị loại khỏi JSP/EL API. Cần kiểm tra **cả Java runtime lẫn specification APIs**.

### 2.3. Một tổ hợp kiểm thử minh họa

~~~text
Target container: Apache Tomcat 10.1.x
JDK runtime:      Java 17 hoặc 21
Servlet API:      6.0
Pages/JSP:        3.1
Expression Lang:  5.0
WebSocket API:    2.1
Application:      WAR đã build theo Jakarta namespace
JSTL:             Jakarta Tags 3.0 API + implementation tương thích
~~~

Đây là một target matrix, không phải yêu cầu mọi ứng dụng phải dùng JSTL hoặc WebSocket. Nếu ứng dụng không có JSP hay WebSocket, vẫn cần kiểm tra thư viện và API mà nó sử dụng.

### 2.4. Kiểm tra Java thực sự chạy Tomcat

Lệnh java -version trong terminal có thể không phải JVM mà Windows Service/systemd/container sử dụng. Đọc actual process arguments, service configuration hoặc startup logs. Đối chiếu:

- Java vendor và version.
- JVM options và module/classpath.
- Bytecode target của WAR và dependency JAR.
- Compiler/JDK dùng khi precompile JSP.
- Các thư viện JNI/Tomcat Native nếu ứng dụng phụ thuộc.

Nếu WAR được build với bytecode Java mới hơn JVM Tomcat, lỗi có thể xuất hiện dưới dạng UnsupportedClassVersionError trước khi tới JSP/WebSocket logic.

## 3. Hiểu ranh giới API và implementation

Tomcat cung cấp implementation cho các APIs thuộc phạm vi Servlet container. Ứng dụng thường phải mang các thư viện nghiệp vụ, JSTL, framework và thư viện bên thứ ba trong WEB-INF/lib.

### 3.1. Phân loại dependency

| Nhóm | Ví dụ | Ai cung cấp khi WAR chạy trên Tomcat? | Kiểm tra |
|---|---|---|---|
| Servlet API | jakarta.servlet | Tomcat | Compile scope phù hợp, không đóng implementation/API trùng |
| JSP API | jakarta.servlet.jsp | Tomcat | Đúng phiên bản Pages |
| EL API | jakarta.el | Tomcat | Không package bản EL xung đột |
| WebSocket server API | jakarta.websocket.server | Tomcat | Đúng WebSocket spec |
| Jasper/JSP engine | org.apache.jasper | Tomcat | Không nhúng Jasper khác version vào WAR |
| JSTL API + implementation | jakarta.servlet.jsp.jstl | Thường do ứng dụng mang | Có cả API và implementation tương thích |
| Spring MVC/Security hoặc framework | org.springframework.* | Ứng dụng mang | BOM/framework support matrix |
| JSON/validation/ORM | Jackson, Hibernate, Validator | Ứng dụng mang | Kiểm dependency graph và runtime |
| JDBC driver | PostgreSQL/MySQL driver | App hoặc Tomcat JNDI layer, tùy kiến trúc | Xác định classloader sở hữu DataSource |
| Custom filters/tags/endpoints | Mã của ứng dụng | Ứng dụng mang | Compile và integration tests |

### 3.2. Provided không đồng nghĩa với toàn bộ thư viện web

Với Maven, Servlet/JSP/EL/WebSocket APIs mà external Tomcat cung cấp thường dùng scope provided. Với Gradle, cấu hình compileOnly/provided tương ứng theo test runtime requirements. Spring MVC, JSTL implementation, JSON libraries và các application dependencies không tự nhiên được Tomcat cung cấp.

Nếu package thêm một bản jakarta.servlet-api khác version vào WEB-INF/lib, classloading có thể gây LinkageError, ClassCastException hoặc NoSuchMethodError. Nếu đặt Spring/JSTL implementation thành provided nhầm, ứng dụng lại thiếu class khi chạy.

### 3.3. WEB-INF/lib và CATALINA_BASE/lib

- WEB-INF/lib: thư viện riêng của một WAR, thường là lựa chọn mặc định để giữ version isolation.
- CATALINA_BASE/lib hoặc CATALINA_HOME/lib: thư viện common/server classloader, có thể được nhiều WAR và Tomcat components cùng nhìn thấy.
- JDK modules: APIs có sẵn trong Java runtime, không đóng vào WAR như một thư viện thông thường.

Không copy JSTL, servlet-api, Jasper hoặc một Spring JAR vào CATALINA_BASE/lib để chữa lỗi ClassNotFoundException trước khi xác định classloader nào cần nó. Một thư viện dùng chung có thể làm nhiều WAR bị khóa vào cùng một version.

### 3.4. Tomcat internal API không phải contract ứng dụng ổn định

Mã ứng dụng hoặc plugin truy cập org.apache.catalina.*, org.apache.coyote.*, org.apache.jasper.* internals có rủi ro cao khi nâng Tomcat. Những packages này không phải toàn bộ đều là APIs portable của Jakarta EE. Nếu có custom Valve, Realm, LifecycleListener, Loader hoặc integration phụ thuộc internals, cần đọc migration guide/Javadoc/changelog và compile lại theo target version.

## 4. Namespace javax và jakarta: điểm gãy lớn khi nâng Tomcat

Tomcat 9 là nhánh cuối trong nhóm này sử dụng các Java EE package names như javax.servlet, javax.servlet.jsp, javax.el và javax.websocket. Từ Tomcat 10, các APIs tương ứng chuyển sang jakarta.*.

### 4.1. Các package thường phải đổi

| Tomcat 9 / Java EE | Tomcat 10+ / Jakarta EE |
|---|---|
| javax.servlet.* | jakarta.servlet.* |
| javax.servlet.jsp.* | jakarta.servlet.jsp.* |
| javax.el.* | jakarta.el.* |
| javax.websocket.* | jakarta.websocket.* |
| javax.security.auth.message.* | jakarta.security.auth.message.* |
| javax.annotation.* (API Jakarta tương ứng) | jakarta.annotation.* |

### 4.2. Không phải mọi javax.* đều đổi

Các packages thuộc Java SE vẫn giữ namespace javax, ví dụ:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;
import javax.crypto.Cipher;
import javax.net.ssl.SSLContext;
~~~

Không đổi các imports này thành jakarta.naming hoặc jakarta.sql. Migration phải dựa trên specification package thực sự chuyển sang Jakarta, không phải search/replace mọi chuỗi javax.

### 4.3. Ví dụ Servlet Filter

Legacy Tomcat 9:

~~~java
import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;
~~~

Tomcat 10.1:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
~~~

Tên class và method có thể giống nhau, nhưng JVM coi hai interface là hai binary types khác nhau. Một filter compile với javax.servlet.Filter không thể được Tomcat 10.1 đăng ký như jakarta.servlet.Filter chỉ bằng đổi tên file WAR.

### 4.4. JSP imports và custom tag handlers

JSP source có thể chứa:

~~~jsp
<%@ page import="javax.servlet.http.HttpServletRequest" %>
~~~

Trên Tomcat 10.1, phải dùng package Jakarta:

~~~jsp
<%@ page import="jakarta.servlet.http.HttpServletRequest" %>
~~~

Custom tag handlers, tag files, EL functions và TLD metadata cũng phải được kiểm tra. Một trang JSP không dùng trực tiếp Servlet API vẫn có thể phụ thuộc một custom tag library dùng javax.servlet.jsp.tagext.

### 4.5. WebSocket imports

Legacy:

~~~java
import javax.websocket.OnMessage;
import javax.websocket.server.ServerEndpoint;
~~~

Jakarta:

~~~java
import jakarta.websocket.OnMessage;
import jakarta.websocket.server.ServerEndpoint;
~~~

Kiểm tra cả endpoint annotations, Configurator, Encoder/Decoder, Session, RemoteEndpoint, client API và các thư viện WebSocket framework.

### 4.6. XML descriptors và schemas

Kiểm tra WEB-INF/web.xml, JSP tag files, TLD, web-fragment.xml, validation descriptors và XML namespace/schema. Một descriptor cũ có thể vẫn được chấp nhận một phần, nhưng schema/version cũ hoặc namespace sai có thể khiến metadata không được xử lý như mong đợi.

Không chỉ thay URL schema bằng find/replace. Đọc schema version và migration guide của Servlet/JSP target, sau đó validate descriptor trong đúng Tomcat.

## 5. Lập dependency inventory trước khi nâng cấp

Một WAR thường có dependency trực tiếp và transitive. JSP, WebSocket và các API có thể được mang vào bởi framework chứ không nằm trong dependencies mà developer nhìn thấy ngay.

### 5.1. Tập hợp bằng chứng

Với Maven:

~~~sh
./mvnw dependency:tree
./mvnw help:effective-pom
~~~

Với Gradle:

~~~sh
./gradlew dependencies
./gradlew dependencyInsight --dependency jakarta.servlet
~~~

Inspect WAR:

~~~sh
jar tf target/orders.war
~~~

Tìm các JAR trong WEB-INF/lib, classes và descriptors. Không chỉ dựa vào tên artifact; mở dependency metadata và xem package classes thực tế.

### 5.2. Kiểm tra các nhóm dependency đặc biệt

- Servlet/JSP/EL/WebSocket APIs.
- JSTL API và implementation.
- Spring MVC, Spring Security, Spring Framework và framework adapters.
- JSF hoặc thư viện view technology khác nếu ứng dụng có.
- Custom tags, tag handlers, EL functions và TLD.
- JSON/XML serialization và validation.
- Logging bridges/bindings.
- JDBC drivers, transaction managers, JNDI integration.
- Authentication libraries, SSO/OIDC/SAML adapters.
- HTTP clients, WebSocket clients, reverse-proxy integrations.
- Custom Tomcat Valves/Realms/Listeners và monitoring agents.

### 5.3. Phát hiện duplicate API

Ví dụ các file không nên có nhiều phiên bản xung đột trong WEB-INF/lib:

~~~text
javax.servlet-api-*.jar
jakarta.servlet-api-*.jar
servlet-api-*.jar
tomcat-embed-core-*.jar
jakarta.websocket-api-*.jar
jakarta.servlet.jsp-api-*.jar
~~~

Danh sách trên là các dấu hiệu cần kiểm tra, không phải quy tắc rằng mọi artifact cùng tên đều sai. Một executable Spring Boot WAR có thể đặt embedded Tomcat ở WEB-INF/lib-provided; một WAR deploy lên Tomcat standalone có classpath khác. Phải xem đúng archive layout và runtime mode.

### 5.4. Scan bytecode thay vì chỉ grep source

Code cũ có thể nằm trong JAR third-party, generated classes, JSP precompiled servlet hoặc shaded artifact. Dùng dependency tree, jar listing và bytecode tools như jdeps/ASM-based scanners để phát hiện references đến javax.servlet, javax.servlet.jsp, javax.el, javax.websocket và các Tomcat internal APIs.

Ví dụ với JDK:

~~~sh
jdeps --recursive --ignore-missing-deps target/dependency/example-library.jar
~~~

jdeps giúp xem package dependencies nhưng không thay thế runtime integration test, cũng không luôn tìm được tên class tạo động qua reflection, strings, XML descriptors hoặc service metadata.

### 5.5. Đánh dấu owner cho mỗi dependency

Mỗi dependency nên có:

| Trường | Câu hỏi |
|---|---|
| Artifact/version | WAR đang đóng gói bản nào? |
| Direct/transitive | Ai kéo nó vào? |
| Namespace | javax hay jakarta? Java SE hay Jakarta API? |
| Runtime owner | Tomcat, JDK, WAR hay common classloader? |
| Usage | JSP, WebSocket, Servlet, security hay business? |
| Compatibility evidence | Vendor support matrix, release notes, tests? |
| Replacement plan | Nếu không tương thích, nâng hay thay? |

Một thư viện không còn được duy trì mà chỉ hoạt động do binary accident không nên được đánh dấu compatible chỉ vì deploy không lỗi.
## 6. JSP và Jasper: kiểm tra cả compile time lẫn request time

Tomcat 10.1 sử dụng Jasper 2 để thực thi Jakarta Pages 3.1. JSP không đơn giản là một file HTML được đọc trực tiếp: Jasper dịch JSP/tag files thành Java servlet source, compile thành class và container nạp class đó để xử lý request.

~~~mermaid
flowchart TD
    A["Browser request JSP"]
    B["Tomcat JspServlet / Jasper"]
    C["Parse JSP directives, EL, taglibs, includes"]
    D["Generate Java servlet source"]
    E["Compile JSP servlet"]
    F["Load class từ webapp classloader"]
    G["Execute service() và trả HTML"]
    A --> B --> C --> D --> E --> F --> G
~~~

Nếu JSP chưa được compile, lỗi chỉ có thể xuất hiện ở lần truy cập đầu tiên. Vì vậy, smoke test chỉ gọi trang chủ hoặc API JSON sẽ không chứng minh toàn bộ JSP đã tương thích.

### 6.1. Những gì thay đổi khi nâng Tomcat?

- JSP specification và Jasper compiler thay đổi.
- EL API và semantics của một số expressions thay đổi.
- Tag library descriptors và custom tag handlers có thể không tương thích namespace.
- Classpath của JSP compiler có thể khác do dependency scopes hoặc classloader.
- Java compiler/JDK target của JSP generated servlets phải tương thích JVM.
- JSP cache/work directory cũ có thể chứa class sinh ra từ Jasper/Tomcat phiên bản trước.

### 6.2. Kiểm tra các loại JSP page

Inventory JSP page thông thường, fragments, static/dynamic includes, tag files trong WEB-INF/tags, custom tag handlers/TLD, scriptlets, EL expressions, implicit objects và custom functions. Một JSP include có thể không được compile cho tới khi trang cha được gọi; test tất cả các route và role có thể mở trang đó.

### 6.3. Precompile JSP trước release

Precompile có ích để phát hiện syntax, imports, EL và tag errors trong CI thay vì để người dùng đầu tiên kích hoạt compile. Tomcat Jasper có công cụ JSPC; Tomcat docs mô tả Ant task thông qua catalina-tasks.xml.

Ví dụ cấu trúc build:

~~~xml
<project name="JSP precompile" default="all">
    <import file="/opt/tomcat/bin/catalina-tasks.xml"/>
    <target name="jspc">
        <jasper validateXml="true"
                uriroot="/workspace/orders"
                webXmlInclude="/workspace/orders/WEB-INF/generated_web.xml"
                outputDir="/workspace/orders/WEB-INF/src"
                addWebXmlMappings="true"/>
    </target>
    <target name="compile">
        <!-- Compile generated servlet sources with the target JDK
             and the exact WAR/Tomcat API classpath. -->
    </target>
    <target name="all" depends="jspc,compile"/>
</project>
~~~

Đây là ví dụ minh họa cách dùng Jasper Ant task; phần compile thực tế phải lấy classpath từ đúng WAR và target container. Không copy một generated_web.xml từ build cũ rồi mặc định mapping vẫn hợp lệ. Nếu dùng JSPC trong CI, phải đóng gói generated classes/mappings đúng quy trình và thử deploy artifact sau precompile.

### 6.4. Không tái sử dụng JSP generated classes qua major/minor upgrade

Jasper docs khuyến nghị generate và compile lại JSP khi chuyển Tomcat release. Dữ liệu trong CATALINA_BASE/work là cache/runtime output, không phải nguồn artifact ổn định. Khi nâng cấp:

1. Dừng/undeploy theo quy trình.
2. Build lại/precompile JSP bằng toolchain của target Tomcat.
3. Deploy artifact đã tạo với mapping tương ứng.
4. Trong test sandbox, xóa cache/work của đúng Context nếu cần để xác nhận compile sạch.
5. Kiểm tra request thực và startup logs.

Không xóa toàn bộ CATALINA_BASE/work trên production đang chạy chỉ để “dọn JSP”; thao tác có thể ảnh hưởng nhiều webapps và gây compile storm.

### 6.5. JSP compiler target phải khớp JDK runtime

Jasper có các tham số compilerSourceVM/compilerTargetVM và mặc định phụ thuộc Tomcat release. Nếu JSP được compile thành class file mới hơn JVM đang chạy, sẽ có UnsupportedClassVersionError. Cần pin Java toolchain và target trong build/test, không chỉ đọc JAVA_HOME của shell.

### 6.6. Production settings của Jasper

| Tham số | Ý nghĩa | Kiểm tra khi nâng cấp |
|---|---|---|
| development | Kiểm tra JSP thay đổi trên request | Production thường tắt nếu không cần dynamic development |
| checkInterval | Background recompile khi development=false | Có phù hợp deployment model không |
| modificationTestInterval | Tần suất check source ở development mode | Tránh compile/check quá thường xuyên |
| keepgenerated | Giữ Java source được sinh | Hỗ trợ debug, cân nhắc disk/source exposure |
| scratchdir | Nơi Jasper ghi output | Quyền ghi, disk capacity, isolation |
| compilerSourceVM/TargetVM | Java source/bytecode JSP | Khớp JDK/runtime target |
| xpoweredBy | Header nhận diện generated servlet | Không bật nếu không cần |
| maxLoadedJsps/jspIdleTimeout | Giới hạn JSP loaded/unload | Kiểm memory behavior và workload |

Không thay đổi đồng loạt tất cả Jasper settings khi nâng cấp. Trước hết cần kiểm compile/functional correctness, sau đó benchmark các tùy chọn hiệu năng trên staging.

### 6.7. Kiểm thử JSP không phụ thuộc browser manual

Tạo danh sách URL/role bao phủ JSP, kiểm tra status, content type, expected fragments và các dữ liệu đã được làm sạch. Một trang trả 200 nhưng hiển thị nguyên EL expression chưa được xử lý có thể là tag/EL processing failure; cần assert nội dung hoặc DOM semantics, không chỉ status.

### 6.8. Encoding và output

Kiểm tra pageEncoding, response charset, request encoding, JSTL formatting locale, timezone, number/date formats và non-ASCII content. Một upgrade có thể làm lộ lỗi encoding đã tồn tại, nhất là JSP source chứa tiếng Việt hoặc dữ liệu nhập từ legacy systems.

## 7. JSTL, TLD, custom tags và EL

Tomcat cung cấp Jasper, JSP API và EL implementation phù hợp spec của Tomcat. **Tomcat không mặc định cung cấp một JSTL implementation cho mọi ứng dụng**. Ứng dụng cần thư viện Jakarta Tags tương thích thì phải khai báo API và implementation phù hợp.

### 7.1. JSTL 3.0 trên Tomcat 10.1

Tomcat 10.1 dùng Jakarta Pages 3.1/EL 5.0. Một ứng dụng Jakarta Tags 3.0 có thể khai báo API và implementation tương thích như ví dụ:

~~~xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet.jsp.jstl</groupId>
        <artifactId>jakarta.servlet.jsp.jstl-api</artifactId>
        <version>3.0.2</version>
    </dependency>
    <dependency>
        <groupId>org.glassfish.web</groupId>
        <artifactId>jakarta.servlet.jsp.jstl</artifactId>
        <version>3.0.1</version>
    </dependency>
</dependencies>
~~~

Các version trên là một tổ hợp ví dụ đã công bố, không phải tuyên bố đây luôn là bản mới nhất hoặc đã được tổ chức phê duyệt về security. Kiểm tra dependency advisory, Maven metadata và release notes trước khi chốt version. Với Tomcat standalone, các thư viện JSTL của ứng dụng thường phải nằm trong WEB-INF/lib.

### 7.2. Taglib URIs

Jakarta Tags 3.0 dùng các URNs:

~~~jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="fmt" uri="jakarta.tags.fmt" %>
<%@ taglib prefix="fn" uri="jakarta.tags.functions" %>
~~~

Specification Jakarta Tags 3.0 vẫn cho phép một số URIs legacy java.sun.com được sử dụng để tương thích. Tuy nhiên, với migration mới nên chuyển sang URNs chuẩn của Jakarta Tags, kiểm tra cả TLD và code generated/templating.

### 7.3. JSTL API thiếu implementation

Nếu JSP compile báo không resolve taglib, hoặc runtime ném NoClassDefFoundError cho jakarta.servlet.jsp.jstl.*, kiểm tra cả API và implementation. Chỉ có API JAR có thể chưa đủ để cung cấp tag handlers/TLD. Ngược lại, một implementation cũ dựa trên javax.servlet.jsp.jstl không tương thích với Jakarta namespace.

### 7.4. JarScanner và TLD scanning

Tomcat JarScanner tìm JAR/resources để phát hiện TLD, web-fragment.xml và metadata cần cho webapp initialization. Nếu cấu hình tldSkip/pluggabilitySkip quá rộng, một tag library hoặc ServletContainerInitializer có thể bị bỏ qua. Khi đó startup có thể nhanh hơn nhưng app không còn chức năng.

Kiểm tra JAR JSTL/custom tag có ở WEB-INF/lib không; TLD có trong đúng JAR/resources không; taglib URI có khớp TLD declaration; catalina.properties hoặc Context JarScanner có skip JAR cần thiết; một JAR có web-fragment/SCI metadata bị skip hay không.

Không dùng wildcard skip mọi JAR để tăng tốc startup trước khi có profiling và test coverage.

### 7.5. EL behavior

Kiểm tra property resolution, nested bean properties, null/missing properties, method expressions, function mappings, coercion giữa String/number/enum/boolean/date, attribute quoting, escaping và unknown identifiers. Kiểm tra cả EL expressions trong custom tags và tag files.

Tomcat 10.1 EL 5.0 có các thay đổi so với EL 4.0, trong đó có generics và loại bỏ API deprecated. Tomcat 11 EL 6.0 loại bỏ các thành phần deprecated của EL 5.0. Kiểm tra cả source imports lẫn các libraries biên dịch EL functions.

### 7.6. Custom tag lifecycle và pooling

Jasper có thể pool custom tag handler instances. Nếu tag handler lưu state trong field nhưng không reset ở lifecycle đúng, việc reuse có thể làm rò dữ liệu giữa requests. Regression test nên chạy cùng một JSP với các users/values khác nhau liên tiếp, kiểm tra không có state cũ xuất hiện.

### 7.7. Scriptlets và legacy JSP

Scriptlet code phụ thuộc Servlet/JSP APIs trực tiếp nên dễ bị namespace/API removals ảnh hưởng. Ưu tiên chuyển business logic sang controller/service và dùng EL/taglibs cho view. Khi chưa thể refactor, phải compile toàn bộ JSP và test mọi imports/methods sau upgrade.

## 8. WebSocket: kiểm tra từ handshake tới vòng đời session

Tomcat 10.1 implement Jakarta WebSocket 2.1 theo RFC 6455. WebSocket không phải chỉ là một HTTP endpoint trả 101: nó chuyển từ HTTP handshake sang một kết nối hai chiều tồn tại lâu, có state, buffers, timeouts, close semantics và tác động tới load balancer.

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant P as Reverse Proxy
    participant T as Tomcat Connector
    participant E as WebSocket Endpoint
    B->>P: HTTP Upgrade request
    P->>T: Forward Upgrade + Connection headers
    T->>E: Resolve endpoint and handshake
    E-->>T: Handshake accepted
    T-->>P: HTTP 101 Switching Protocols
    P-->>B: HTTP 101
    loop WebSocket session
        B->>E: Text / binary message
        E-->>B: Response / event
    end
    B->>E: Close frame
    E-->>B: Close response
~~~

### 8.1. Server endpoint annotation

~~~java
package com.example.orders.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
import java.io.IOException;

@ServerEndpoint("/ws/notifications")
public class NotificationEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Register session with application-owned connection registry.
    }

    @OnMessage
    public void onMessage(String message, Session session)
            throws IOException {
        session.getBasicRemote().sendText("received");
    }

    @OnClose
    public void onClose(Session session) {
        // Remove session and release application-owned resources.
    }
}
~~~

Đây là ví dụ API, không phải một implementation production đầy đủ. Trong hệ thống thật cần authentication/authorization, validation, message size limits, backpressure, concurrency policy, session registry cleanup và kiểm tra quyền của từng message.

### 8.2. Handshake test

Một handshake đúng thường có HTTP request với Upgrade: websocket và Connection: Upgrade; Sec-WebSocket-Key và Sec-WebSocket-Version hợp lệ; server chấp nhận với HTTP 101 Switching Protocols; Sec-WebSocket-Accept hợp lệ; client/server sau đó gửi và nhận frame theo protocol.

HTTP 101 chỉ chứng minh handshake đã được chấp nhận. Cần gửi text/binary messages, kiểm tra response, ping/pong, close code và reconnect.

### 8.3. Reverse proxy phải hỗ trợ Upgrade

Nginx/Apache HTTPD/LB/Ingress phải chuyển tiếp đúng các Upgrade/Connection headers và giữ kết nối đủ lâu. Nếu proxy chỉ xử lý HTTP request/response ngắn, WebSocket có thể bị downgrade, trả 400/426/502 hoặc đóng ngay sau handshake.

Kiểm tra HTTP/1.1 Upgrade path hoặc cơ chế WebSocket tương ứng của proxy; idle/read/send timeouts ở proxy và Tomcat; TLS termination ws:// hay wss:// theo URL public; Host/Origin/Context path rewrite; LB stickiness nếu session/state đang nằm trong một node.

### 8.4. WSS và TLS

Nếu client truy cập wss://, kiểm tra certificate, hostname verification, trust chain, SNI và proxy TLS termination. Một HTTP endpoint hoạt động không chứng minh WSS hoạt động. Không tắt certificate verification trong test.

### 8.5. Origin, authentication và authorization

WebSocket handshake có thể mang cookies hoặc headers xác thực tùy client. Kiểm tra Origin allowlist và chính sách cross-origin; session cookie Secure/HttpOnly/SameSite/Path; authentication tại handshake; authorization theo từng message/topic/channel; token expiry; không log token/cookie hoặc message payload nhạy cảm.

Không xem Origin header là cơ chế authentication duy nhất; clients không phải browser có thể tự đặt header.

### 8.6. Session timeout, buffers và write timeout

Tomcat 10.1 có các WebSocket-specific settings cho blocking send timeout, session close timeout, read/write idle timeout và message buffers. Một số default quan trọng theo tài liệu Tomcat 10.1:

| Setting | Default trong Tomcat 10.1 docs | Cần kiểm tra |
|---|---:|---|
| Blocking send timeout | 20.000 ms | Client chậm, mạng nghẽn, send bị block |
| Session close wait | 30.000 ms | Peer có gửi close frame hay không |
| Abnormal close write timeout | 50 ms | Shutdown/error cleanup |
| Whole text/binary message buffer | 8 KiB | Message lớn, memory pressure |
| Client connect IO timeout | 5.000 ms | Handshake/network delay |

Không tăng buffer lên rất lớn để chữa một message bị cắt mà không xem memory impact. Khi dùng MessageHandler.Whole, toàn message có thể cần được buffer; Partial handler phù hợp hơn cho luồng lớn/streaming nếu app xử lý chunk an toàn.

### 8.7. Lifecycle và resource cleanup

Test @OnOpen, @OnMessage, @OnError, @OnClose hoặc endpoint lifecycle tương ứng. Sau close/redeploy, session registry không giữ references tới endpoint cũ; executor/async tasks của app được dừng; user/session subscription được unregister; message queue không tiếp tục gửi tới session đã đóng; reconnect không tạo duplicate subscriptions.

### 8.8. Kiểm thử tải và mạng không ổn định

Test nhiều connections đồng thời, reconnect burst, client disconnect đột ngột, slow reader, message lớn, idle timeout và node restart. Theo dõi open sessions, active connections, send queue, thread usage, heap/buffers và close codes. Đừng chỉ benchmark một client gửi một message rồi kết luận WebSocket tương thích.

## 9. Kiểm tra API WebSocket và dependencies

### 9.1. WebSocket server API và client API

Ứng dụng có thể vừa cung cấp endpoint server vừa gọi một WebSocket server khác bằng client API. Kiểm tra cả hai dependency sets:

- Server API và container implementation do Tomcat cung cấp.
- Client API/implementation nếu ứng dụng tự mở outbound WebSocket.
- Framework adapters và JSON codecs.
- TLS/truststore configuration của WebSocket client.

Tomcat 10.1 WebSocket 2.1 thay đổi packaging API JAR để loại duplicate classes giữa server API và client API. Nếu WAR hoặc common lib chứa một bản API cũ, có thể phát sinh class duplication hoặc linkage errors.

### 9.2. Không đóng API server vào WAR nếu container cung cấp

Trong WAR deploy trên Tomcat 10.1, Jakarta WebSocket server API được cung cấp bởi Tomcat. Nếu build đóng thêm một phiên bản jakarta.websocket-api không tương thích vào WEB-INF/lib, endpoint có thể gặp ClassCastException, NoSuchMethodError hoặc lỗi SCI/annotation discovery.

Nếu ứng dụng cần WebSocket client API để gọi ra ngoài, xác định chính xác artifact client API và implementation cần thiết; không thêm một aggregate server API bundle tùy tiện.

### 9.3. Test WebSocket client outbound

Nếu WAR mở outbound WebSocket:

1. Test DNS và TCP tới remote host.
2. Test TLS trust/hostname cho wss://.
3. Test handshake/authentication.
4. Test connect timeout và redirect behavior.
5. Test message serialization, reconnect/backoff và close.
6. Test resource cleanup khi WAR undeploy hoặc Tomcat shutdown.

Một WebSocket client có thể tiếp tục giữ threads/sockets sau khi Context undeploy nếu application không đóng session và executor đúng lifecycle.

### 9.4. Timeout không đồng nghĩa một giá trị cho mọi tầng

Phân biệt:

- Client connect timeout tới server.
- Proxy upstream connect timeout.
- HTTP upgrade/handshake timeout.
- WebSocket blocking send timeout.
- Read idle timeout.
- Write idle timeout.
- Session max idle timeout.
- Load balancer idle timeout.
- Application heartbeat interval.

Nếu LB đóng socket sau 60 giây idle nhưng Tomcat cho phép session tồn tại 30 phút, client sẽ thấy disconnect trước timeout của container. Thiết kế heartbeat/idle policy phải thống nhất các tầng và không tạo heartbeat storm.

### 9.5. Backpressure và message size

Kiểm thử:

- Message nhỏ và lớn ở giới hạn cho phép.
- Message vượt giới hạn bị reject/close theo policy.
- Client đọc chậm.
- Server gửi burst messages.
- Concurrent messages cùng session.
- Binary payload, UTF-8, fragmentation và malformed frames.

Không dùng memory buffer không giới hạn. Giới hạn payload, queue length, per-user connections và concurrent sessions theo capacity.

### 9.6. Close codes và reconnect

Test close bình thường, abnormal close, server shutdown, client network loss, idle timeout, authentication expiry và deployment restart. Client cần phân biệt reconnectable với permanent failure, dùng exponential backoff/jitter và tránh reconnect storm khi toàn cluster vừa restart.

### 9.7. Session affinity và clustering

WebSocket connection là một kết nối lâu dài tới một node. LB thường chọn node tại handshake; khi socket đã được upgrade, connection tiếp tục ở node đó. Nếu session hoặc application state nằm trong heap node, reconnect tới node khác có thể không có state. Test sticky sessions, external session store, cluster broadcast và node failure theo kiến trúc thật.

## 10. Kiểm tra thư viện Servlet, Security và framework

Nhiều lỗi nâng Tomcat không xuất hiện ở JSP hoặc WebSocket API trực tiếp mà nằm trong các thư viện phụ thuộc chúng.

### 10.1. Servlet filters, listeners và initializers

Kiểm tra mọi class implements Filter, ServletContextListener, HttpSessionListener, ServletContainerInitializer và WebApplicationInitializer:

- Imports có đúng javax/jakarta namespace?
- Method signatures có tương thích Servlet version?
- Annotation scanning và web.xml registration có bị duplicate?
- Filter order và dispatcher types có thay đổi?
- Startup/shutdown hooks có hoạt động sau redeploy?

Một Filter compile thành công nhưng không được scan/register có thể làm security behavior biến mất mà app vẫn trả 200.

### 10.2. Security framework

Kiểm tra Spring Security hoặc framework tương ứng với Servlet baseline của target Tomcat. Test login/logout, session fixation protection, CSRF, CORS, forwarded headers, authentication entry points, authorization matchers và async dispatch.

Nếu security filter phụ thuộc servlet API cũ, nâng framework/dependency theo support matrix; không thêm cả javax.servlet-api và jakarta.servlet-api vào WAR để “cho đủ”.

### 10.3. Authentication, SSO và container-managed security

Nếu ứng dụng sử dụng FORM/BASIC auth, JASPIC, custom Realm, SSO valve hoặc identity integration, kiểm tra API version và vendor support. Tomcat 10.1 implement Jakarta Authentication 3.0; Tomcat 11 nâng lên 3.1. Custom authentication modules có thể phụ thuộc package namespace hoặc API đã thay đổi.

### 10.4. JSON, validation và serialization

Test:

- JSON request/response với Unicode, dates, enums và null.
- Validation annotations và message bundles.
- Java records/generics/reflection nếu framework sử dụng.
- Serialization của session state hoặc WebSocket payload.
- Backward compatibility của message schema giữa các nodes.

Một lỗi Jackson/validation không phải lỗi Tomcat core, nhưng có thể chỉ lộ khi framework nâng để tương thích Servlet API mới.

### 10.5. JDBC, JNDI và transaction integrations

Nếu DataSource do Tomcat JNDI quản lý, kiểm tra JDBC driver và pool classloader. Nếu application tự quản pool, kiểm tra driver trong WAR. Kiểm tra transaction manager, connection lifecycle và cleanup sau undeploy. Không copy driver nhiều phiên bản vào cả common lib và WEB-INF/lib nếu không có lý do rõ.

### 10.6. Logging bridges và bindings

Kiểm tra SLF4J API/implementation, JULI bridge, Log4j2/Logback và version alignment. Duplicate bindings có thể khiến logs biến mất hoặc đổ về sink khác; log classloader conflict có thể làm startup fail. Xác nhận logs từ JSP compilation và WebSocket lifecycle vẫn tới đúng nơi.

### 10.7. Framework support matrix

Trước khi đổi Tomcat, xác định:

| Thành phần | Bằng chứng cần có |
|---|---|
| Spring Boot / Spring Framework | Phiên bản hỗ trợ target Servlet/JDK |
| Spring Security | Hỗ trợ namespace và servlet baseline |
| Hibernate/JPA provider | Hỗ trợ JDK/framework/Jakarta namespace |
| JSF/CDI/JAX-RS nếu có | Container integration và spec level |
| JSTL/tag libraries | Jakarta Tags 3.0 hoặc phiên bản phù hợp |
| WebSocket framework | Jakarta WebSocket 2.1/2.2 phù hợp |
| JDBC driver | JDK/TLS/DB support |
| Agent/monitoring | Tomcat/JDK bytecode instrumentation support |

Không suy compatibility từ một thư viện compile thành công. Kiểm vendor release notes, test matrix và runtime integration.

## 11. Tự động kiểm tra WAR trước khi deploy

### 11.1. Xem nội dung WAR

~~~sh
jar tf target/orders.war
~~~

Kiểm tra:

~~~text
WEB-INF/classes/
WEB-INF/lib/
WEB-INF/web.xml (nếu có)
WEB-INF/tags/
WEB-INF/*.tld (nếu ứng dụng có TLD)
META-INF/
~~~

Tìm JSTL API/implementation, custom tag libraries, framework JARs và các API có nguy cơ duplicate.

### 11.2. Tìm package legacy

Có thể giải nén WAR vào thư mục build tạm và scan bytecode/resources:

~~~sh
jdeps --recursive --ignore-missing-deps extracted/WEB-INF/lib/example.jar
~~~

Không chỉ grep chuỗi javax trong binary archive rồi fail ngay; javax.sql, javax.naming, javax.crypto vẫn là Java SE. Rule scanner cần allowlist package Java SE và tập trung vào Jakarta specifications đã chuyển namespace.

### 11.3. Kiểm tra API classes không bị đóng nhầm

Trong WAR target Tomcat 10.1, inspect WEB-INF/lib để tìm:

- javax.servlet-api hoặc servlet-api legacy.
- jakarta.servlet-api khác version container.
- jakarta.servlet.jsp-api / jakarta.el-api không phù hợp.
- jakarta.websocket server API duplicate.
- tomcat-embed-core, tomcat-embed-jasper hoặc Jasper khác version nếu không phải executable WAR layout được chủ đích hỗ trợ.

Nếu ứng dụng dùng executable WAR, cần hiểu riêng WEB-INF/lib-provided. Không đánh dấu lỗi chỉ vì thấy embedded container trong lib-provided của executable archive; kiểm tra mode triển khai.

### 11.4. Dependency convergence

Với Maven:

~~~sh
./mvnw dependency:tree -Dverbose
./mvnw dependency:analyze
~~~

Với Gradle:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.websocket --configuration runtimeClasspath
~~~

Kiểm tra version mediation và dependency exclusions. Một module có thể compile với API 6.1 trong khi WAR runtime lại kéo API 6.0 hoặc ngược lại.

### 11.5. Scan descriptors và TLD

Đọc web.xml, web-fragment.xml, TLD và JSP imports. Xác nhận schema version, namespace, listener/filter mappings, taglib URI và Servlet version metadata. Nếu Tomcat JarScanner có tldSkip/pluggabilitySkip tùy chỉnh, test các JAR bị skip có chứa TLD/SCI hay không.

### 11.6. Kiểm tra license và provenance

Nâng library có thể kéo thêm implementation/transitive dependencies. Kiểm tra license obligations, SBOM, vulnerability advisories, artifact origin và checksum. Không lấy một JAR tải thủ công không có provenance rồi đặt vào WEB-INF/lib để vượt dependency resolution.

### 11.7. Đầu ra kiểm kê nên có

~~~text
target-tomcat: 10.1.x
target-jdk: 17+
servlet: 6.0
pages: 3.1
el: 5.0
websocket: 2.1
war-sha256: <recorded by CI>
javax-legacy-references: <reviewed count>
duplicate-container-apis: <none or approved exceptions>
jstl-api-and-impl: <present if used>
custom-tomcat-integrations: <reviewed list>
~~~

Các giá trị trong ngoặc nhọn là placeholder của báo cáo CI, không phải nội dung để commit như kết quả thật.

## 12. Thiết kế regression test cho JSP và WebSocket

Một bộ test chỉ compile Java classes không đủ. JSP được Jasper biên dịch theo cơ chế riêng; WebSocket cần handshake và kết nối hai chiều; TLD và ServletContainerInitializer được phát hiện trong quá trình scan/deploy.

### 12.1. Test matrix

| Test layer | JSP | WebSocket | Library/API |
|---|---|---|---|
| Compile/build | JSPC, tag handlers, EL functions | Endpoint/client imports | Compile source và dependency resolution |
| Archive inspection | TLD, tag JARs, generated classes | API/server/client artifacts | WEB-INF/lib và duplicate API |
| Container startup | Jasper initializer/TLD scan | WebSocket SCI/endpoint scan | Servlet filters/listeners/SCI |
| Functional | Render pages, includes, forms | 101, send/receive, ping/pong | Auth, serialization, JNDI, logging |
| Negative | Missing tag, malformed EL trong test | Bad Origin, auth fail, oversized frame | Wrong classpath/version |
| Load/soak | JSP compilation/warm cache | Concurrent sessions/reconnect | Heap, classloader, thread/pool |
| Redeploy | Recompile và cache cleanup | Session close/resource cleanup | Listener/filter lifecycle |

### 12.2. So sánh baseline và target

Giữ một môi trường baseline chạy Tomcat hiện tại và một môi trường target chạy Tomcat mới. Cùng một WAR/dependency set nếu migration chưa bắt buộc thay app; nếu phải đổi namespace hoặc framework, lưu rõ artifact version nào thuộc mỗi test run.

So sánh:

- Compile/test results.
- JSP compile time và first-request latency.
- HTTP status/body và rendered DOM snapshots.
- WebSocket handshake success, message round-trip, close codes.
- Session count, connection count, CPU, heap, GC và thread usage.
- Startup/deploy/redeploy duration.
- Logs/errors/warnings và security behavior.

Không so chỉ một screenshot của trang chủ; cần danh sách route và state dữ liệu có thể lặp lại.

### 12.3. JSP regression catalog

Tạo một catalog gồm:

1. Mỗi JSP page được route tới từ navigation hoặc controller.
2. Mỗi tag file/custom tag/TLD được sử dụng.
3. Static và dynamic includes.
4. Các JSP có EL expressions phức tạp hoặc custom functions.
5. Các page dùng JSTL core, formatting, functions, XML hoặc SQL tags nếu có.
6. Các trang phụ thuộc role, locale, timezone hoặc session state.
7. Error pages và JSP fragments chỉ xuất hiện trong nhánh ít được dùng.

Với mỗi page, ghi URL, auth role, test fixture, expected status/content type và các nội dung quan trọng cần xác nhận.

### 12.4. WebSocket regression catalog

| Kịch bản | Điều cần xác nhận |
|---|---|
| Connect bình thường | Handshake 101 và endpoint đúng |
| Gửi text | Server nhận và phản hồi đúng schema |
| Gửi binary | Buffer/decoder và payload integrity |
| Ping/pong | Connection vẫn sống theo protocol |
| Close bình thường | Close code/reason và cleanup |
| Client disconnect | Session registry được dọn |
| Unauthorized | Handshake hoặc message bị từ chối |
| Wrong Origin | Chính sách origin được thực thi |
| Large message | Limit và close behavior đúng |
| Slow consumer | Backpressure/timeout không gây OOM |
| Reconnect | Không duplicate subscriptions |
| Rolling restart | Client reconnect và state recovery theo design |
| Proxy/WSS | Upgrade, TLS, Host và timeout đúng |

### 12.5. Test auth tại cả handshake và message

Một endpoint có thể xác thực lúc handshake rồi vẫn cần authorization cho từng channel/message. Test token hết hạn khi connection còn mở, user bị disable, role thay đổi và message truy cập tài nguyên ngoài quyền. Không chỉ test connect thành công.

### 12.6. Test nhiều browser/client stacks

WebSocket client behavior có thể khác nhau về cookies, Origin, subprotocol, compression và reconnect. Kiểm thử browser thực tế, backend client library và proxy path nếu ứng dụng hỗ trợ nhiều loại client.

## 13. Migration từ Tomcat 9 lên Tomcat 10+

Nâng Tomcat 9 lên 10 không chỉ là thay distribution. Thay đổi lớn nhất là namespace APIs từ javax sang jakarta; các JAR đã compile với Java EE 8 có thể không tương thích binary với Jakarta APIs.

### 13.1. Chia migration thành hai công việc

1. **Platform migration:** Tomcat, JDK, Servlet/JSP/EL/WebSocket APIs, server configuration, connectors và deployment model.
2. **Application migration:** source code, third-party libraries, JSP/taglibs, WebSocket endpoints, descriptors và framework versions.

Giữ hai loại thay đổi riêng trong kế hoạch và commit/test results để có thể xác định lỗi thuộc platform hay application.

### 13.2. Dùng Tomcat Migration Tool như một trợ giúp

Apache cung cấp Tomcat Migration Tool for Jakarta EE để chuyển đổi một số Java EE application artifacts sang Jakarta namespace. Tomcat cũng hỗ trợ legacyAppBase deployment flow trong những cấu hình phù hợp. Công cụ có thể hữu ích với class files, descriptors và resources được hỗ trợ.

Nhưng migration tool không thay thế:

- Nâng framework/dependencies lên bản Jakarta-compatible.
- Sửa reflection strings, external configuration, custom scripts và code sinh động.
- Thay thế thư viện đã ngừng hỗ trợ.
- Xác minh JSP/TLD/JSTL và WebSocket.
- Kiểm tra API methods bị loại bỏ hoặc behavior thay đổi.
- Functional/security/load tests.

Luôn lưu artifact gốc và kết quả convert riêng; không ghi đè source WAR duy nhất.

### 13.3. Quy trình migration đề xuất

1. Kiểm kê tất cả WARs, JSPs, tag libraries, WebSocket endpoints và dependencies.
2. Chọn target Tomcat/JDK và lập specification matrix.
3. Nâng framework và thư viện có bản Jakarta-compatible.
4. Chuyển source imports, descriptors, annotations, TLD và JSP tag handlers.
5. Build lại WAR với target API; không dựa vào binary cũ.
6. Chạy static scans và dependency convergence.
7. Precompile JSP bằng Jasper của target Tomcat.
8. Deploy sandbox và chạy Servlet/JSP/WebSocket regression suite.
9. Test JNDI/security/proxy/TLS/session/monitoring.
10. Canary, đo SLO, giữ rollback artifact/config và rollout theo batch.

### 13.4. Không copy server.xml giữa major versions một cách máy móc

Migration guide Tomcat khuyến nghị bắt đầu từ configuration mặc định của bản Tomcat mới khi chuyển major version, sau đó áp dụng lại các cấu hình cần thiết. Các Connector attributes, Host/Context defaults, TLS options và deprecated settings có thể thay đổi.

Đây là phần nâng cấp container configuration, song song với kiểm tra JSP/WebSocket/library. Không dùng một server.xml cũ làm chứng cứ rằng mọi defaults đã tương thích.

## 14. Migration từ Tomcat 10.1 lên Tomcat 11

Tomcat 11 dùng Servlet 6.1, Pages 4.0, EL 6.0 và WebSocket 2.2, yêu cầu Java 17 trở lên. Đây là một lần nâng specification APIs ngay cả khi namespace vẫn là jakarta.*.

### 14.1. Không có namespace change nhưng vẫn có binary breaks

Một ứng dụng đã dùng jakarta.* không tự động tương thích với Tomcat 11. Migration guide nêu các API deprecated trong Servlet 6.0/JSP 3.1/EL 5.0 đã bị loại bỏ ở các phiên bản tiếp theo. Thư viện gọi những method đó có thể compile fail hoặc NoSuchMethodError.

### 14.2. Kiểm tra các thay đổi cần chú ý

- Java 17 là baseline.
- Servlet 6.1 thay đổi/clarify một số request, header và parameter parsing behaviors.
- Pages 4.0 loại bỏ các APIs deprecated từ 3.1.
- EL 6.0 loại bỏ các APIs deprecated từ 5.0.
- WebSocket 2.2 có các thay đổi về API/security integration.
- Tomcat internal APIs không binary-compatible hoàn toàn.
- Support SecurityManager đã bị loại khỏi Tomcat 11.

### 14.3. Test compile lại toàn bộ JSP và custom tags

Một JSP precompiled từ Tomcat 10.1 không nên được coi là artifact portable sang Tomcat 11. Chạy JSPC/precompile bằng target Jasper, compile generated classes, deploy WAR mới và test lại mọi JSP route.

### 14.4. Test WebSocket client configuration

Tomcat 10.1 WebSocket 2.1 đã có thay đổi packaging API và cách cấu hình SSLContext cho client. Một số cách cấu hình TLS cũ qua user properties bị deprecated và được loại bỏ trong Tomcat 11. Nếu ứng dụng tự tạo WebSocket client, kiểm tra API ClientEndpointConfig.getSSLContext và hostname verification, truststore, authentication.

### 14.5. Custom Tomcat components

Nếu có custom Valve, Realm, LifecycleListener, protocol handler, WebSocket extension hoặc code import Catalina internals, compile và test riêng trên Tomcat 11. Không dùng kết quả của WAR regression để suy ra custom server extension cũng tương thích.

## 15. Kiểm thử Tomcat trong CI và staging

### 15.1. Pipeline gợi ý

~~~mermaid
flowchart LR
    A["Inventory + target matrix"]
    B["Dependency scan + compile"]
    C["JSP precompile"]
    D["Package WAR + inspect"]
    E["Deploy target Tomcat"]
    F["JSP/WebSocket/API regression"]
    G["Security + load + redeploy"]
    H["Canary + rollback"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

### 15.2. Test container phải dùng đúng version

CI nên chạy target Tomcat version và JDK giống môi trường staging/production dự kiến. Nếu production dùng external CATALINA_BASE config, JNDI resources, reverse proxy và custom libraries, test integration phải mô phỏng các thành phần quan trọng này.

Một embedded Tomcat test trong Spring Boot không thay thế deployment test trên Tomcat standalone nếu production chạy external container.

### 15.3. Test JSP cold start và warm request

Đo:

- First request sau deploy khi JSP chưa compile.
- Request tiếp theo khi servlet class đã loaded.
- First request sau khi xóa work cache trong sandbox.
- JSP có includes/custom tags/JSTL phức tạp.
- Lỗi compile được trả về/log như thế nào.

Không dùng warm request duy nhất để kết luận Jasper compile đã ổn sau upgrade.

### 15.4. Test WebSocket qua proxy thật

Chạy test client từ đường mạng giống browser/client thực, qua load balancer/Ingress/reverse proxy. Đo handshake success, message latency, disconnect reasons, idle timeout và reconnect. Test trực tiếp tới Tomcat chỉ là một test layer.

### 15.5. Test redeploy và shutdown

Thực hiện nhiều vòng undeploy/redeploy trên staging:

- JSP generated classes được tạo lại đúng.
- WebSocket sessions đóng theo policy.
- Endpoint resources/executors được giải phóng.
- Classloader cũ không bị giữ bởi static references/common libraries.
- Thread count, heap/metaspace và open sockets không tăng vô hạn.

### 15.6. Test mixed-version rolling deployment

Nếu hai phiên bản WAR cùng chạy trong một khoảng thời gian:

- JSON/REST contract giữa versions phải tương thích.
- WebSocket message schema và close/reconnect behavior phải tương thích.
- Session serialization không được phụ thuộc class không tương thích.
- Shared database schema migration cần backward-compatible.
- Client có thể reconnect tới node mới mà không mất state ngoài dự kiến.

### 15.7. Không chỉ chạy test một lần

JSP compilation, WebSocket reconnect và classloader leaks có thể phụ thuộc thời điểm. Chạy repeat tests/soak tests đủ lâu để bắt các vấn đề lifecycle và idle timeout. Tần suất phải phù hợp môi trường, không tạo load không cần thiết lên shared staging.

## 16. Ma trận troubleshooting JSP và Jasper

| Triệu chứng | Nguyên nhân ưu tiên | Bằng chứng/hướng kiểm tra |
|---|---|---|
| JSP trả 500 ngay lần đầu | Jasper compile error, missing import/API | Catalina/Jasper stack trace, generated source |
| JSP chạy trước upgrade, fail sau | JSP/Pages/EL API change | Recompile toàn bộ JSP trên target |
| Unable to find taglib / URI cannot be resolved | TLD không scan, JSTL thiếu API/implementation | WEB-INF/lib, TLD, JarScanner filters |
| NoClassDefFoundError jakarta.servlet.jsp.jstl | Thiếu JSTL API hoặc impl | Dependency tree và archive |
| ClassCastException giữa javax/jakarta | Mixed namespace libraries | Scan bytecode, thay dependency |
| EL expression không resolve | EL version/unknown identifier/property mismatch | Compile + render assertions |
| JSP báo UnsupportedClassVersionError | Generated servlet bytecode mới hơn JVM | Jasper compiler target/JDK runtime |
| JSP compile chậm sau deploy | Cold compilation, nhiều TLD/JAR scan | Startup/first-request metrics, precompile |
| JSP 404 | Context path/mapping hoặc file deploy sai | Host/Context route, WAR contents |
| Custom tag state rò giữa requests | Tag handler pooling/state không reset | Concurrent/repeated user tests |
| JSP source fragment lộ trong error | Debug/source display settings | Jasper error config và security review |
| JSP generated classes cũ sau upgrade | Work cache reused | Clean test BASE, regenerate |

### 16.1. Phân biệt compile error và classloader error

JSP compile error thường có thông tin line/source và tên JSP/tag file. Classloader error có thể xuất hiện sau khi JSP đã compile nhưng generated servlet nạp một dependency thiếu hoặc sai version. Cần giữ full cause chain và kiểm tra generated source/classpath.

### 16.2. Kiểm tra TLD scanning

Nếu JSP báo không tìm thấy taglib:

1. Xác minh API và implementation JAR của tag library có trong WEB-INF/lib.
2. Kiểm tra TLD thực sự nằm trong JAR hoặc WEB-INF.
3. Xác minh URI trong JSP khớp URI trong TLD.
4. Kiểm tra JarScanner tldSkip/tldScan và catalina.properties.
5. Đọc startup logs để xem TLD scanner có parse lỗi XML hoặc skip JAR không.

Không sửa URI taglib trước khi biết TLD nào đang cung cấp nó.

### 16.3. Clean work directory đúng phạm vi

Trong sandbox, có thể xóa work cache của Context để buộc Jasper compile lại. Trong production, cần undeploy/drain theo quy trình và xác định chính xác Context/work directory. Không xóa chung CATALINA_BASE/work nếu có nhiều ứng dụng đang chạy.

## 17. Ma trận troubleshooting WebSocket

| Triệu chứng | Nguyên nhân ưu tiên | Kiểm tra |
|---|---|---|
| HTTP 404 khi mở ws URL | Endpoint không được scan, path/context sai | Endpoint mapping, SCI, Context path |
| HTTP 400/426 | Upgrade headers/version/proxy config | Raw handshake headers |
| HTTP 401/403 | Auth, Origin, CSRF/security filter | Handshake security policy |
| HTTP 502/504 | Proxy không hỗ trợ Upgrade hoặc upstream timeout | Proxy logs/upstream path |
| Handshake 101 nhưng message fail | Endpoint/message handler/serialization | Client-server frame test |
| Text hoạt động, binary fail | Decoder/buffer/partial handler | Payload type/size/config |
| Socket đóng sau 30/60 giây | LB/proxy idle timeout | Timeout alignment/heartbeat |
| Disconnect sau redeploy | Context lifecycle và session close | Close code, endpoint cleanup |
| WSS fail nhưng WS pass | TLS/SNI/trust/hostname | Certificate verification |
| Reconnect tạo duplicate subscriptions | Cleanup/idempotency | Session registry and listener logic |
| Load cao gây OOM | Message buffers/queues/connections | Heap, buffer limits, backpressure |
| Một node hoạt động, node khác fail | Node config/cert/version/state khác | Per-node config and deployment |

### 17.1. Đọc close code

Ghi close code, reason, initiator và thời điểm. Phân biệt normal closure, going away, protocol error, policy violation, message too big và abnormal closure. Không chỉ log “WebSocket disconnected”; nếu client tự reconnect, có thể che một lỗi liên tục ở server.

### 17.2. Timeout ở proxy và Tomcat

So sánh proxy upstream read/send timeout, LB idle timeout, Tomcat WebSocket read/write idle timeout và application heartbeat interval. Nếu heartbeat interval lớn hơn idle timeout của LB, connection có thể bị đóng dù Tomcat chưa hết session timeout. Đặt các giá trị dựa trên traffic, capacity và network behavior.

### 17.3. Test đúng protocol path

Không dùng HTTP GET thông thường tới WebSocket endpoint để kết luận WebSocket hỏng. Cần một WebSocket client gửi Upgrade handshake đúng protocol, xác minh 101 rồi gửi/nhận frame. Khi đi qua proxy, test chính public URL/proxy route.

## 18. Lỗi thư viện và API thường gặp sau upgrade

| Exception/triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| ClassNotFoundException javax.servlet.* | Library legacy chưa migrate | Nâng/thay Jakarta-compatible library |
| ClassNotFoundException jakarta.* | WAR thiếu dependency hoặc API version sai | Dependency tree và archive inspect |
| NoSuchMethodError | Compile/runtime API không cùng version | Converge dependencies, rebuild |
| AbstractMethodError | Implementation cũ không implement method mới | Nâng implementation |
| LinkageError | Duplicate API/classes hoặc classloader mismatch | Loại trùng JAR, kiểm common lib |
| ClassCastException giữa cùng tên class | Hai classloader hoặc javax/jakarta type khác nhau | Kiểm source/classloader owner |
| ServletContainerInitializer không chạy | JAR scan/SCI metadata bị skip | JarScanner, service metadata |
| Filter/Listener không đăng ký | Annotation/descriptors/SCI mismatch | web.xml, fragments, scan logs |
| JSTL LoopTag/TagSupport thiếu | API/implementation không tương thích | Dùng Jakarta Tags đúng phiên bản |
| JSP method deprecated removed | Tomcat target loại API cũ | Sửa code hoặc nâng library |
| WebSocket Endpoint không được phát hiện | API namespace/SCI/annotation scan | Kiểm endpoint imports và startup logs |
| Duplicate JSON provider | Nhiều implementations trên classpath | Dependency convergence |
| Logging binding conflict | Bridge/binding versions trùng | Chỉ giữ cấu hình logging dự kiến |
| Custom Valve/Realm không load | Dùng Tomcat internal API cũ | Port/compile lại theo Tomcat target |

### 18.1. NoSuchMethodError khác ClassNotFoundException

ClassNotFoundException thường cho thấy class cần thiết không có trong classloader. NoSuchMethodError thường có class được load nhưng runtime class không có method mà code đã compile mong đợi. Cả hai đều cần kiểm dependency graph và classloader, nhưng không nên xử lý như cùng một lỗi.

### 18.2. ClassCastException dù tên class giống nhau

Trong Java, type identity gồm tên class và classloader định nghĩa nó. Hai class cùng tên nhưng được nạp bởi webapp loader và common loader có thể không tương thích. Ngoài ra, javax.servlet.Filter và jakarta.servlet.Filter là hai types khác nhau dù cấu trúc method tương tự.

### 18.3. Tìm JAR bị kéo transitively

Dependency tree thường chỉ ra thư viện nào mang một API cũ vào WAR. Loại bỏ dependency bằng exclusion chỉ khi biết thư viện nào thay thế và test đầy đủ. Exclusion bừa bãi có thể làm mất service provider, JSON provider, tag handler hoặc ServletContainerInitializer.

## 19. Các anti-pattern trong nâng cấp JSP/WebSocket/API

### 19.1. Chỉ deploy WAR và xem trang chủ

Trang chủ có thể không dùng JSP/JSTL/WebSocket. Phải test các feature routes và endpoints đặc thù.

### 19.2. Search/replace mọi javax thành jakarta

Điều này làm hỏng Java SE packages như javax.sql và javax.naming, đồng thời không cập nhật binary dependencies. Chuyển namespace theo specification, sau đó nâng thư viện và build lại.

### 19.3. Đưa mọi API JAR vào WEB-INF/lib

Container đã cung cấp Servlet/JSP/EL/WebSocket APIs. Đóng duplicate APIs vào WAR tạo classloader conflicts. Xác định runtime owner trước khi chọn scope.

### 19.4. Chỉ có JSTL API mà thiếu implementation

API định nghĩa contracts; implementation cung cấp tag handlers/TLD behavior. Nếu container không cung cấp JSTL, cần package cả hai thành phần tương thích.

### 19.5. Bỏ qua TLD scan để tăng tốc

Skip JAR có thể làm startup nhanh nhưng bỏ mất TLD/SCI/web fragments. Profile trước, điều chỉnh danh sách scan có chủ đích và test từng library.

### 19.6. Chỉ test WebSocket handshake

HTTP 101 chưa chứng minh message, timeout, close, reconnect và proxy path. Test cả vòng đời session.

### 19.7. Tăng buffer/timeout không giới hạn

Tăng WebSocket buffers hoặc session timeout có thể tăng memory usage và giữ connection chết lâu hơn. Đặt giới hạn và test slow clients.

### 19.8. Dùng Tomcat migration tool như phép bảo đảm

Tool hỗ trợ chuyển một số artifacts, không tự nâng framework hoặc sửa logic. Compile và regression test vẫn bắt buộc.

### 19.9. Giữ JSP generated classes từ Tomcat cũ

Generated servlets phụ thuộc Jasper/API target. Regenerate/recompile khi đổi Tomcat.

### 19.10. Copy toàn bộ Tomcat lib sang WAR

Điều này phá ranh giới container/app, tạo duplicate implementations và làm khó vá bảo mật. Package chỉ thư viện ứng dụng cần.

## 20. Runbook khi JSP hoặc WebSocket lỗi sau upgrade

### Bước 1. Xác định phiên bản thực

Ghi Tomcat version, JDK runtime, CATALINA_BASE, WAR checksum, framework/dependency versions và node lỗi. Đảm bảo logs thuộc đúng instance.

### Bước 2. Phân loại tầng lỗi

- JSP compile/render.
- TLD/JSTL/EL resolution.
- WebSocket handshake/proxy.
- WebSocket message/lifecycle.
- Dependency/classloader/API.
- Authentication/security.
- External resources như JNDI/JDBC.

### Bước 3. Thu root cause

Đọc Catalina logs, localhost/context logs và application logs. Giữ exception cause chain, JSP page/line, WebSocket close code và request correlation ID. Không log tokens/cookies/message payload nhạy cảm.

### Bước 4. Kiểm tra WAR

Xem WEB-INF/lib, WEB-INF/classes, TLDs, descriptors, JSTL API/implementation và duplicate APIs. Kiểm tra đúng artifact đã deploy, không nhầm file cũ hoặc node cũ.

### Bước 5. Compile lại JSP trên target

Chạy JSPC/precompile bằng Jasper của target Tomcat/JDK. Nếu compile fail, xử lý source/import/TLD/EL trước khi điều tra performance.

### Bước 6. Test WebSocket direct và qua proxy

Test trực tiếp tới Tomcat trước, sau đó test qua LB/Ingress. So status handshake, headers, TLS, message round-trip, timeout và close behavior để khoanh vùng.

### Bước 7. Kiểm dependency graph và classloaders

Tìm javax/jakarta references, duplicate APIs, NoSuchMethodError và transitive dependency cũ. Xác định JAR thuộc WAR hay common classloader.

### Bước 8. So sánh với baseline

Chạy cùng test với Tomcat cũ trong sandbox. Nếu chỉ target fail, so specification/API changes, JSP generated classes, JarScanner filters và dependency versions. Không rollback dependency hoặc Tomcat một cách ngẫu nhiên.

### Bước 9. Khôi phục theo blast radius nhỏ

Nếu lỗi chỉ ở một WAR/feature, cô lập route/traffic hoặc rollback artifact theo quy trình. Nếu lỗi ở shared Tomcat library, đánh giá mọi WAR dùng common classloader. Giữ sessions/connection handling phù hợp khi drain.

### Bước 10. Re-test và ghi regression

Sau fix, chạy lại JSP compile, WebSocket lifecycle, API/security tests và redeploy. Ghi root cause cụ thể, thêm test tự động và lưu artifact/config revision.

## 21. Các tình huống sự cố để luyện chẩn đoán

### 21.1. Case A: JSP 500 sau khi nâng Tomcat 9 lên 10.1

**Bối cảnh:** Ứng dụng deploy được và REST APIs hoạt động, nhưng một trang JSP có custom tag báo ClassNotFoundException.

**Dấu hiệu:** Stack trace nhắc javax.servlet.jsp.tagext.TagSupport hoặc một lớp JSTL cũ.

**Nguyên nhân:** WAR vẫn đóng gói thư viện custom tag/JSTL compile theo Java EE namespace. Tomcat 10.1 dùng jakarta.servlet.jsp.tagext.

**Cách xử lý:**

1. Kiểm tra dependency tree và WEB-INF/lib.
2. Xác định JAR sở hữu custom tag handler.
3. Nâng implementation lên Jakarta-compatible hoặc migrate source.
4. Precompile JSP bằng Jasper target.
5. Test page, includes, tag lifecycle và user isolation.

### 21.2. Case B: Taglib URI không resolve

**Bối cảnh:** Sau khi thay Tomcat, JSP báo không tìm thấy JSTL core tag library.

**Dấu hiệu:** API JAR có trong WAR nhưng không có implementation hoặc TLD bị JarScanner skip; hoặc JSP vẫn khai báo URI cũ trong khi library mới không cung cấp mapping mong đợi.

**Cách xử lý:** kiểm API + implementation, TLD contents, URI, JarScanner filters và startup logs. Không copy một file TLD rời vào WEB-INF/lib để che lỗi packaging.

### 21.3. Case C: JSP compile thành công nhưng EL output sai

**Bối cảnh:** Trang trả 200 nhưng một số property không render, hoặc giá trị null/enum/date khác trước.

**Nguyên nhân có thể:** EL version change, bean getter visibility, type coercion, custom function signature hoặc property name khác.

**Cách xử lý:** tạo fixtures deterministic, assert rendered output/DOM, kiểm EL expressions và custom functions trên target runtime.

### 21.4. Case D: WebSocket 101 nhưng đóng sau một phút

**Bối cảnh:** Kết nối thành công qua LB, nhưng client idle khoảng 60 giây thì bị đóng.

**Nguyên nhân:** LB/proxy idle timeout ngắn hơn application heartbeat hoặc Tomcat WebSocket idle timeout.

**Cách xử lý:** thu close code/reason, so timeout ở client, LB, proxy và Tomcat; chọn heartbeat interval thấp hơn giới hạn idle nhưng tránh heartbeat storm; kiểm lại qua public path.

### 21.5. Case E: WebSocket endpoint không được scan

**Bối cảnh:** WAR start bình thường, nhưng WebSocket path trả 404.

**Nguyên nhân:** Endpoint class dùng javax.websocket, API JAR sai scope/version, SCI metadata bị skip hoặc endpoint mapping không được đăng ký.

**Cách xử lý:** scan bytecode/imports, kiểm dependency tree, JarScanner/pluggabilityScan, startup logs và Context path. Test một endpoint tối giản trong WAR target trước khi điều tra proxy.

### 21.6. Case F: Tomcat 11 báo NoSuchMethodError

**Bối cảnh:** WAR Jakarta chạy trên Tomcat 10.1, nhưng fail trên Tomcat 11.

**Nguyên nhân:** Framework hoặc custom library gọi API deprecated đã bị loại bỏ trong Servlet/JSP/EL 6.1/4.0/6.0 hoặc dùng một Tomcat internal method cũ.

**Cách xử lý:** đọc migration guide, compile lại trên target API, nâng thư viện và thay custom internal integrations. Không thêm JAR Tomcat 10.1 vào Tomcat 11 common lib để khôi phục method.

### 21.7. Case G: WebSocket chỉ fail trên một node

**Bối cảnh:** Một node nhận connections, node khác trả 500/502 hoặc close ngay.

**Nguyên nhân:** WAR/checksum khác, certificate/truststore khác, reverse proxy path khác, dependency drift, memory limits hoặc JNDI/config per-node.

**Cách xử lý:** so artifact checksum, Tomcat/JDK versions, Context config, certificate, WebSocket settings và logs. Không sửa client retry để che node drift.

## 22. Bài thực hành có hướng dẫn

Các bài thực hành chạy trong sandbox/staging với WAR và dữ liệu test, không thay đổi production.

### Bài 1. Lập compatibility matrix

1. Chọn một WAR đang chạy trên Tomcat 9 hoặc 10.1.
2. Xác định JDK, Servlet, JSP, EL, WebSocket và framework versions.
3. Liệt kê dependency trực tiếp/transitive và namespace.
4. Chọn target Tomcat và đối chiếu API levels.
5. Ghi thư viện nào cần nâng, migrate, thay thế hoặc loại bỏ.

**Tiêu chí:** có matrix rõ ràng cho từng API và bằng chứng tương thích của từng dependency quan trọng.

### Bài 2. Kiểm tra JSP/JSTL

1. Chọn JSP có JSTL, custom tag, include và EL expressions.
2. Xác minh API/implementation JAR trong WAR.
3. Chạy Jasper JSPC trên target Tomcat.
4. Deploy WAR và gọi từng page/role.
5. Assert rendered output, locale/encoding và tag state.

**Tiêu chí:** không còn compile errors, taglib resolution errors hoặc output sai so với baseline.

### Bài 3. WebSocket handshake và lifecycle

1. Deploy một Jakarta WebSocket endpoint trên Tomcat target.
2. Dùng WebSocket client test handshake và HTTP 101.
3. Gửi text/binary, ping/pong và close.
4. Thử unauthorized Origin/auth, message quá lớn và client disconnect.
5. Redeploy WAR và xác minh session/resource cleanup.

**Tiêu chí:** handshake, message, authorization, close và reconnect theo contract.

### Bài 4. Test qua reverse proxy

1. Đưa Tomcat staging sau reverse proxy/Ingress.
2. Cấu hình proxy chuyển tiếp Upgrade/Connection.
3. Test WS và WSS qua public URL.
4. Điều chỉnh idle timeout/heartbeat.
5. Test node drain và reconnect.

**Tiêu chí:** không chỉ direct connection mà proxy path thật cũng đạt.

### Bài 5. Tìm duplicate API và legacy namespace

1. Chạy dependency tree/effective POM.
2. Inspect WEB-INF/lib và common lib.
3. Scan bytecode/descriptors để tìm javax.servlet/jsp/el/websocket.
4. Phân loại javax Java SE và Jakarta specification APIs.
5. Loại duplicate/migrate dependency rồi chạy lại tests.

**Tiêu chí:** không có duplicate container APIs không được phê duyệt; mọi legacy references có owner và migration plan.

### Bài 6. Migrate thử Tomcat 10.1 lên 11

1. Dùng branch staging, JDK 17+ và Tomcat 11.
2. Build WAR mới theo Servlet 6.1/Pages 4.0/EL 6.0/WebSocket 2.2.
3. Precompile JSP, test taglibs và WebSocket.
4. Chạy dependency/security tests và custom components.
5. Ghi API removals và sửa libraries trước canary.

**Tiêu chí:** WAR chạy đúng target, không dựa vào Tomcat internal JARs cũ.

## 23. Checklist trước khi nâng cấp Tomcat

1. Ghi Tomcat version hiện tại và target version cụ thể, không chỉ major.
2. Xác nhận JDK tối thiểu và JVM thực chạy service.
3. Có Servlet/JSP/EL/WebSocket specification matrix.
4. Kiểm tra nhánh Tomcat có còn được hỗ trợ.
5. Kiểm tra framework support matrix và release notes.
6. Inventory tất cả WARs, JSPs, tag files, TLDs và WebSocket endpoints.
7. Inventory Servlet filters/listeners/initializers và custom Tomcat components.
8. Lập dependency tree và ghi owner/version cho mọi API quan trọng.
9. Scan javax/jakarta references, không search/replace mọi javax.
10. Kiểm tra duplicate servlet/JSP/EL/WebSocket API JARs.
11. Kiểm tra JSTL API và implementation có đủ, đúng namespace.
12. Kiểm tra TLD scanning và JarScanner skip lists.
13. Precompile JSP bằng Jasper của target Tomcat.
14. Compile lại custom tags, EL functions và generated JSP servlets.
15. Test JSP routes, role, locale, encoding và output.
16. Test WebSocket handshake 101 và message round-trip.
17. Test WebSocket auth, Origin, close, idle timeout và reconnect.
18. Test WebSocket qua reverse proxy/LB và WSS/TLS.
19. Test large messages, slow readers, backpressure và connection limits.
20. Test WebSocket client outbound nếu ứng dụng có sử dụng.
21. Kiểm tra JDBC/JNDI classloader và dependency placement.
22. Kiểm tra security frameworks, SSO, filters và authorization.
23. Kiểm tra logging bridges, JSON/validation/serialization libraries.
24. Kiểm tra custom Valve/Realm/Listener dùng Tomcat internal APIs.
25. Inspect WAR layout và checksum artifact.
26. Deploy trên đúng target Tomcat/JDK trong staging.
27. Test cold start, warm requests, redeploy và shutdown.
28. Test nhiều nodes/rolling deployment/session compatibility.
29. Theo dõi heap, metaspace, threads, open WebSocket sessions và errors.
30. Có canary, SLO gates, rollback WAR/config và DB compatibility plan.

## 24. Câu hỏi tự ôn tập

**Câu 1.** Vì sao một WAR chạy trên Tomcat 9 không thể chỉ đổi server sang Tomcat 10 rồi giữ nguyên mọi JAR?

**Gợi ý:** Servlet/JSP/EL/WebSocket APIs chuyển từ javax sang jakarta; binary types khác nhau và thư viện cũ phải được migrate/nâng.

**Câu 2.** Những APIs nào do Tomcat 10.1 cung cấp và thường không nên đóng vào WEB-INF/lib?

**Gợi ý:** Servlet 6.0, JSP 3.1, EL 5.0, WebSocket 2.1 APIs/implementations. JSTL implementation và application frameworks không tự được Tomcat cung cấp.

**Câu 3.** Vì sao chỉ có JSTL API JAR có thể vẫn gây lỗi taglib?

**Gợi ý:** API định nghĩa types; implementation cung cấp tag handlers/TLD behavior cần thiết. Cần cả hai nếu target container không cung cấp implementation.

**Câu 4.** Jasper precompile giúp phát hiện vấn đề nào?

**Gợi ý:** JSP syntax, imports, taglibs, EL và compiler/classpath issues trước khi request đầu tiên của người dùng chạy.

**Câu 5.** Vì sao không nên dùng JSP generated classes từ Tomcat cũ sau upgrade?

**Gợi ý:** Generated servlet phụ thuộc Jasper và target API; cần regenerate/recompile bằng target Tomcat.

**Câu 6.** HTTP 101 có chứng minh WebSocket feature hoạt động đầy đủ không?

**Gợi ý:** Không. Cần test messages, ping/pong, close, timeout, proxy, TLS, authentication và reconnect.

**Câu 7.** Vì sao WebSocket hoạt động trực tiếp tới Tomcat nhưng fail qua LB?

**Gợi ý:** Proxy có thể không forward Upgrade/Connection headers, timeout quá ngắn, sai Host/path/TLS hoặc routing.

**Câu 8.** Một NoSuchMethodError sau nâng Tomcat 11 thường gợi ý điều gì?

**Gợi ý:** Runtime API/library khác version với compile-time hoặc method deprecated đã bị loại khỏi target API.

**Câu 9.** Tại sao không nên skip tất cả JAR trong TLD scanning?

**Gợi ý:** Có thể bỏ qua TLD, web fragments hoặc ServletContainerInitializer cần thiết cho application.

**Câu 10.** Tomcat 11 vẫn dùng jakarta.*; vì sao vẫn cần migration tests từ Tomcat 10.1?

**Gợi ý:** Specification versions tăng; APIs deprecated bị loại bỏ, Java baseline tăng và internal APIs thay đổi.

## 25. Kết luận

Kiểm tra JSP, WebSocket, thư viện và API liên quan là một phần bắt buộc của nâng cấp Tomcat. WAR deploy thành công chỉ chứng minh container có thể nhận artifact và khởi tạo một phần application; nó không chứng minh Jasper có thể compile mọi JSP, JSTL/TLD được phát hiện, WebSocket giữ kết nối qua proxy hoặc toàn bộ dependency graph tương thích.

Quy trình đáng tin cậy bắt đầu bằng ma trận Tomcat/JDK/Servlet/Pages/EL/WebSocket, sau đó kiểm kê dependency và namespace, compile/precompile JSP, test WebSocket theo vòng đời, kiểm tra API/classloader, chạy regression suite trên đúng Tomcat target và rollout có canary. Với chuyển major version, cần đánh giá cả application libraries và Tomcat internal integrations.

Tomcat 9 lên 10+ có bước chuyển namespace javax sang jakarta. Tomcat 10.1 lên 11 không đổi namespace nhưng nâng Servlet, Pages, EL và WebSocket specifications, đồng thời loại bỏ nhiều APIs deprecated. Không có một lần đổi version server nào thay thế được việc build lại, kiểm thử chức năng và quan sát hành vi thực tế.

## 26. Tài liệu tham khảo chính thức

- Apache Tomcat — Which Version Do I Want?: https://tomcat.apache.org/whichversion
- Apache Tomcat — General Migration Guide: https://tomcat.apache.org/migration
- Apache Tomcat 10.1 — Migration Guide: https://tomcat.apache.org/migration-10.1.html
- Apache Tomcat 11 — Migration Guide: https://tomcat.apache.org/migration-11.0.html
- Apache Tomcat 10.1 — Jasper 2 JSP Engine How-To: https://tomcat.apache.org/tomcat-10.1-doc/jasper-howto.html
- Apache Tomcat 10.1 — WebSocket How-To: https://tomcat.apache.org/tomcat-10.1-doc/web-socket-howto.html
- Apache Tomcat 10.1 — Jar Scanner Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/jar-scanner.html
- Apache Tomcat 10.1 — Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 — Application Developer's Guide / Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Jakarta Standard Tag Library 3.0: https://jakarta.ee/specifications/tags/3.0/
- Jakarta Servlet Specifications: https://jakarta.ee/specifications/servlet/
- Jakarta Server Pages Specifications: https://jakarta.ee/specifications/pages/
- Jakarta Expression Language Specifications: https://jakarta.ee/specifications/expression-language/
- Jakarta WebSocket Specifications: https://jakarta.ee/specifications/websocket/
- Apache Tomcat Migration Tool for Jakarta EE: https://tomcat.apache.org/migration-tool.html
