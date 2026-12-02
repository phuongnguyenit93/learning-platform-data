# Dependency scan, annotation scan và thời gian khởi động

## 1. Ba hoạt động khác nhau nhưng có liên hệ

Khi đóng gói và triển khai ứng dụng Java lên Tomcat, có ba hoạt động thường bị gọi chung là “scan”:

- **Dependency scan (SCA):** phân tích thư viện trực tiếp và bắc cầu mà ứng dụng sử dụng để phát hiện lỗ hổng đã biết, license không phù hợp, thư viện lỗi thời hoặc rủi ro chuỗi cung ứng phần mềm. Hoạt động này thường chạy trong CI/CD trước khi phát hành.
- **Runtime JAR scanning:** Tomcat quét JAR và metadata trong ứng dụng hoặc classpath để tìm `ServletContainerInitializer`, `web-fragment.xml`, annotation, tag library descriptor (TLD) và các thành phần cần thiết cho triển khai web.
- **Application startup:** Tomcat khởi tạo JVM và container, triển khai WAR, tạo classloader, xử lý descriptor/annotation, gọi listener và khởi tạo Servlet hoặc framework. Việc scan có thể chiếm một phần đáng kể thời gian này.

Ba hoạt động có thể cùng đọc artifact và danh sách thư viện, nhưng mục tiêu khác nhau. SCA tìm rủi ro bảo mật và license; runtime scanning tìm metadata để container biết cách triển khai ứng dụng; startup là toàn bộ quá trình đưa instance và ứng dụng vào trạng thái phục vụ.

Không nên tắt runtime scanning để thay thế dependency scan. Tắt scan có thể làm ứng dụng mất Servlet, Filter, Listener, taglib hoặc thư viện tích hợp; đồng thời không phát hiện hay xử lý CVE trong dependency. Ngược lại, SCA thành công không chứng minh ứng dụng sẽ deploy đúng trên Tomcat.

## 2. Dependency scan (SCA) trước khi phát hành

Ứng dụng WAR thường chứa thư viện riêng trong `WEB-INF/lib`, class trong `WEB-INF/classes` và metadata triển khai trong `WEB-INF`. Các thư viện có thể kéo theo dependency bắc cầu: thư viện A phụ thuộc B, B lại phụ thuộc C. Vì vậy, chỉ đọc danh sách dependency khai báo trực tiếp trong `pom.xml` hoặc `build.gradle` là chưa đủ.

SCA (Software Composition Analysis) xây dựng hoặc đọc dependency graph rồi đối chiếu phiên bản thư viện với nguồn dữ liệu lỗ hổng và license. Một quy trình có thể kiểm tra:

- CVE và advisory bảo mật áp dụng cho phiên bản dependency.
- Dependency bắc cầu, dependency bị kéo vào ngoài dự kiến và phiên bản trùng lặp.
- License có đáp ứng chính sách phân phối của tổ chức không.
- Thư viện đã ngừng bảo trì, có bản vá mới hoặc có nguồn phát hành đáng tin cậy không.
- Artifact cuối cùng có chứa thư viện ngoài dependency graph đã khai báo không.

Ví dụ, ứng dụng khai báo một thư viện JSON ở phiên bản mới nhưng dependency bắc cầu lại kéo vào một phiên bản logging cũ có CVE. Nếu chỉ rà soát dependency trực tiếp, vấn đề này có thể bị bỏ sót.

SCA nên được chạy ở nhiều thời điểm: khi pull request thay đổi dependency, trong pipeline build, và trên artifact đã đóng gói trước khi phát hành. Quét cả dependency graph và WAR cuối cùng giúp phát hiện khác biệt giữa cấu hình build và nội dung thực tế được deploy.

## 3. Kiểm tra dependency trong Maven và Gradle

Với Maven, `dependency:tree` giúp xem cấu trúc dependency và đường dẫn một thư viện được kéo vào. Ví dụ:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:example-library
```

Các lệnh này hiển thị dependency graph, không tự thực hiện vulnerability scan. Có thể tích hợp plugin SCA, chẳng hạn OWASP Dependency-Check, trong pipeline Maven:

```bash
mvn org.owasp:dependency-check-maven:check
```

Với Gradle, xem dependency theo configuration:

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency example-library --configuration runtimeClasspath
```

Các lệnh trên giúp điều tra phiên bản và nguồn dependency. Để quét CVE, dự án cần tích hợp một plugin hoặc scanner SCA phù hợp, ví dụ task `dependencyCheckAnalyze` khi đã khai báo và cấu hình plugin Dependency-Check.

Ví dụ khai báo một dependency trong Maven:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>example-library</artifactId>
    <version>2.4.1</version>
</dependency>
```

Với Gradle:

```groovy
dependencies {
    implementation 'org.example:example-library:2.4.1'
}
```

Tên và phiên bản trong ví dụ chỉ minh họa. Hãy dùng phiên bản đã được kiểm tra tương thích với Java, framework và Tomcat mục tiêu. Không nâng cấp hàng loạt chỉ dựa vào số phiên bản mới nhất; cần chạy test và kiểm tra thay đổi API/behavior.

## 4. Quét WAR cuối cùng và tạo SBOM

Artifact được phát hành có thể khác với dependency graph trong source do shading, plugin đóng gói, dependency scope, profile build hoặc bước copy file thủ công. Vì vậy, cần quét WAR cuối cùng bên cạnh việc quét source/build graph.

Có thể kiểm tra cấu trúc WAR bằng:

```bash
jar tf target/orders.war
```

Các thư viện ứng dụng thường nằm trong `WEB-INF/lib/`. Hãy kiểm tra xem WAR có chứa nhầm Servlet API, JSP API hoặc thư viện container vốn phải do Tomcat cung cấp không. Với Maven, dependency API do container cung cấp thường được khai báo scope `provided`; với Gradle có thể dùng configuration `providedCompile`/`compileOnly` tùy plugin và cách build WAR.

SBOM (*Software Bill of Materials*) là danh mục thành phần phần mềm có trong artifact, thường chứa tên, phiên bản, định danh package và quan hệ dependency. SBOM ở định dạng CycloneDX hoặc SPDX giúp đội vận hành xác định ứng dụng nào bị ảnh hưởng khi một thư viện công bố CVE mới.

Pipeline phát hành nên lưu SBOM gắn với đúng digest của WAR/container image được deploy. Nếu build lại cùng source nhưng dependency repository thay đổi, artifact và SBOM có thể khác. Dùng dependency lock hoặc quy trình version pinning phù hợp để tăng khả năng tái lập.

SCA có thể đưa ra false positive hoặc thiếu thông tin về một package nội bộ. Khi xử lý phát hiện, cần ghi nhận package, phiên bản, đường dẫn dependency, advisory, mức độ ảnh hưởng và quyết định khắc phục. Chỉ suppress khi có lý do được xem xét và có thời hạn rà soát; không xóa cảnh báo chỉ để pipeline chuyển xanh.

## 5. Dependency scope và thư viện do Tomcat cung cấp

Không phải mọi thư viện cần khi compile đều nên đóng gói trong WAR. Servlet container đã cung cấp các API mà ứng dụng triển khai dựa trên, chẳng hạn Servlet API. Nếu đóng gói thêm một bản `servlet-api.jar` trong `WEB-INF/lib`, ứng dụng có thể gặp xung đột classloader hoặc lỗi kiểu dữ liệu giữa API do container cung cấp và API nằm trong ứng dụng.

Với ứng dụng dùng Tomcat 10 trở lên, namespace Servlet là `jakarta.servlet`; Tomcat 9 dùng namespace `javax.servlet`. Đây là thay đổi tương thích quan trọng. Không thể chỉ thay dependency version rồi mong ứng dụng `javax.*` chạy nguyên trạng trên container `jakarta.*`; cần chuyển đổi mã nguồn, thư viện và descriptor theo phiên bản đích.

Hãy phân biệt ba nơi đặt thư viện:

| Vị trí | Phạm vi nhìn thấy | Cách sử dụng |
|---|---|---|
| `$CATALINA_HOME/lib` | Dùng chung cho Tomcat instance dùng bộ cài đó. | Thư viện container hoặc tích hợp cấp máy chủ; thay đổi có thể ảnh hưởng nhiều ứng dụng. |
| `$CATALINA_BASE/lib` | Thư viện bổ sung của instance theo cách Tomcat nạp common class loader. | Driver hoặc thư viện dùng chung cho các ứng dụng trong instance khi có chủ đích. |
| `WEB-INF/lib` | Thư viện của một web application. | Dependency riêng của WAR; thường được cô lập theo classloader ứng dụng. |

Đặt một thư viện ở classpath chung có thể khiến nhiều ứng dụng dùng cùng phiên bản, nhưng cũng mở rộng phạm vi ảnh hưởng khi nâng cấp hoặc có CVE. Đặt trong `WEB-INF/lib` giúp ứng dụng quản lý phiên bản riêng nhưng có thể làm tăng dung lượng và số JAR cần scan. Cần quyết định dựa trên ranh giới sở hữu và tương thích, không chỉ dựa vào việc giảm số file.

## 6. Tomcat runtime JAR scanning làm gì?

Tomcat cần kiểm tra JAR và metadata để xây dựng cấu hình web application. Một số mục tiêu scan quan trọng:

| Loại scan | Metadata hoặc thành phần | Mục đích |
|---|---|---|
| Pluggability scan | `ServletContainerInitializer`, `@HandlesTypes`, `web-fragment.xml` | Phát hiện thư viện tích hợp Servlet, fragment và thành phần cần đăng ký vào ứng dụng. |
| Annotation scan | `@WebServlet`, `@WebFilter`, `@WebListener` và annotation liên quan | Tìm khai báo Servlet component trong class của ứng dụng. |
| TLD scan | File `META-INF/*.tld` trong JAR hoặc vị trí web app | Tìm tag library descriptor dùng bởi JSP. |
| Classpath/manifest scan | JAR được tham chiếu qua classpath hoặc manifest | Phát hiện các JAR liên quan theo chính sách scanner. |

Một JAR có thể cần scan cho pluggability nhưng không cần scan TLD, hoặc ngược lại. Vì vậy Tomcat phân biệt các loại scan và hỗ trợ filter theo mục đích. Không nên xem “skip một JAR” là thao tác vô hại: nếu JAR chứa `ServletContainerInitializer`, web fragment hoặc TLD cần thiết, việc bỏ qua có thể làm thay đổi hành vi ứng dụng.

Runtime scanning không phải trình phân tích CVE. Tomcat không dùng quá trình tìm annotation hoặc TLD để xác định dependency có lỗ hổng bảo mật hay không. Việc quét lỗ hổng cần được thực hiện bởi SCA và quy trình quản lý bản vá.

## 7. Annotation scan trong ứng dụng Servlet

Servlet API hỗ trợ khai báo component bằng annotation. Ví dụ:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(urlPatterns = "/health", loadOnStartup = 1)
public class HealthServlet extends HttpServlet {
    // Xử lý health request
}
```

Các annotation thường gặp gồm:

- `@WebServlet`: khai báo Servlet và URL mapping.
- `@WebFilter`: khai báo Filter và URL mapping/dispatcher type.
- `@WebListener`: khai báo listener của ServletContext, session hoặc request.
- `@MultipartConfig`: cấu hình xử lý multipart cho Servlet.
- `@ServletSecurity`: khai báo một số chính sách bảo mật cho Servlet.

Tomcat cần phát hiện những class này trong ứng dụng để xây dựng cấu hình triển khai. Nếu annotation scan bị bỏ qua hoặc metadata được đánh dấu là hoàn chỉnh, component chỉ được khai báo bằng annotation có thể không được đăng ký như mong đợi.

Có thể khai báo cùng loại component trong `WEB-INF/web.xml`. Nếu một component xuất hiện ở nhiều nguồn, cần hiểu quy tắc hợp nhất và định danh, tránh mapping trùng hoặc cấu hình mâu thuẫn. Với ứng dụng lớn, descriptor tường minh có thể giúp kiểm soát cấu hình, còn annotation giúp component gần mã nguồn hơn. Dự án nên chọn quy ước rõ ràng.

## 8. ServletContainerInitializer và web-fragment.xml

Thư viện tích hợp Servlet có thể cung cấp `ServletContainerInitializer` (SCI). Container phát hiện SCI qua cơ chế service provider, thường được khai báo trong:

```text
META-INF/services/jakarta.servlet.ServletContainerInitializer
```

Đối với API cũ, tên service provider dùng namespace `javax.servlet.ServletContainerInitializer`. SCI có thể đăng ký Servlet, Filter, Listener hoặc xử lý các class được chỉ định qua `@HandlesTypes`.

Ví dụ khai báo service provider chứa tên lớp triển khai:

```text
com.example.integration.ExampleInitializer
```

Một thư viện cũng có thể đóng gói `META-INF/web-fragment.xml` để bổ sung cấu hình web như Servlet, Filter, Listener hoặc mapping. Tomcat cần tìm và xử lý fragment theo quy tắc Servlet và thứ tự được cấu hình.

Khi SCI hoặc web fragment không được phát hiện, framework tích hợp có thể không khởi tạo, filter bảo mật không được đăng ký hoặc servlet mapping bị thiếu. Nếu tối ưu startup bằng cách bỏ qua JAR, phải kiểm tra các thành phần tích hợp của thư viện đó trước.

## 9. TLD scan và JSP

JSP tag library được mô tả bởi TLD (*Tag Library Descriptor*). Thư viện tag thường đặt descriptor tại `META-INF/*.tld` bên trong JAR. Tomcat tìm các descriptor để biết URI của taglib và các tag/validator tương ứng.

Nếu ứng dụng dùng JSP và taglib từ thư viện, việc bỏ qua TLD scan đối với JAR đó có thể khiến JSP không tìm thấy tag library hoặc báo lỗi khi compile/render. Nếu ứng dụng hoàn toàn không dùng JSP/taglib, có thể xem xét giảm phạm vi TLD scan sau khi kiểm tra các dependency.

Không đồng nhất TLD scan với annotation scan. Một JAR có thể không có TLD nhưng vẫn chứa SCI hoặc web fragment; ngược lại, một JAR chỉ cung cấp taglib có thể cần TLD scan nhưng không cần pluggability scan. Filter cần phản ánh đúng loại metadata mà thư viện cung cấp.

## 10. metadata-complete và absolute-ordering

`metadata-complete` trong `WEB-INF/web.xml` cho biết descriptor có được xem là đầy đủ đối với metadata triển khai của ứng dụng hay không. Khi đặt `metadata-complete="true"`, container không xử lý các khai báo annotation và web fragment theo cách thông thường của Servlet deployment. Điều này có thể giảm một phần công việc scan, nhưng cũng khiến component chỉ được khai báo bằng annotation/fragment không xuất hiện.

Ví dụ descriptor:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0"
         metadata-complete="true">
    <!-- Khai báo Servlet, Filter, Listener tường minh tại đây. -->
</web-app>
```

Ví dụ dùng Servlet 6.0/Jakarta namespace. Với Tomcat 9, cần dùng descriptor và schema tương ứng `javax`/Servlet phiên bản cũ.

Không nên hiểu `metadata-complete` là công tắc tắt mọi hoạt động quét JAR của Tomcat. Các cơ chế như SCI hoặc TLD có mục tiêu và quy tắc riêng; hành vi cụ thể phụ thuộc loại scan, descriptor, phiên bản và cấu hình. Trước khi dùng thuộc tính này để tối ưu, cần kiểm tra framework, taglib, listener và các thư viện tích hợp.

`absolute-ordering` trong `web.xml` cho phép ứng dụng xác định thứ tự hoặc tập `web-fragment.xml` được xét. Nếu bỏ qua fragment mà thư viện cần, ứng dụng có thể mất cấu hình được thư viện đóng góp. Khi cần bao gồm các fragment không liệt kê tường minh, phần tử `<others/>` có vai trò trong quy tắc ordering. Hãy kiểm tra cấu trúc descriptor theo schema Servlet tương ứng.

## 11. JarScanner và JarScanFilter của Tomcat

Tomcat sử dụng `JarScanner` để tìm các JAR cần kiểm tra và `JarScanFilter` để quyết định JAR nào được scan cho từng mục đích. Cấu hình filter có thể được đặt trong Context hoặc qua thuộc tính hệ thống/cấu hình Tomcat tùy phiên bản.

Ví dụ cấu hình ở Context descriptor:

```xml
<Context>
    <JarScanner>
        <JarScanFilter
            defaultTldScan="true"
            defaultPluggabilityScan="true"
            tldSkip="some-unneeded-library-*.jar"
            pluggabilitySkip="some-unneeded-library-*.jar" />
    </JarScanner>
</Context>
```

Ví dụ trên minh họa cấu trúc và thuộc tính filter; hãy đối chiếu tên thuộc tính, khả năng wildcard và mặc định của đúng phiên bản Tomcat. Các danh sách skip/scan có thể cấu hình riêng cho TLD và pluggability. Chỉ thêm JAR vào skip list sau khi đã xác minh không chứa metadata mà ứng dụng cần.

Tomcat cũng có các thuộc tính trong `conf/catalina.properties` liên quan đến `StandardJarScanFilter`, ví dụ:

```properties
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=...
tomcat.util.scan.StandardJarScanFilter.jarsToScan=...
```

Các property này có phạm vi rộng hơn khi áp dụng cho instance, vì vậy thay đổi có thể ảnh hưởng nhiều ứng dụng. Trước khi chỉnh, đọc cấu hình hiện tại và tài liệu phiên bản; không ghi đè toàn bộ danh sách mặc định bằng một danh sách ngắn vô tình bỏ mất các ngoại lệ cần thiết.

## 12. Những nguyên nhân làm startup chậm

Startup time của một ứng dụng Tomcat thường gồm nhiều giai đoạn:

1. JVM khởi động, nạp class lõi và xử lý tham số runtime.
2. Tomcat bootstrap và tạo Server, Service, Connector, Engine, Host.
3. HostConfig phát hiện và triển khai WAR/thư mục ứng dụng.
4. Giải nén WAR nếu `unpackWARs` được bật.
5. Tạo web application classloader và nạp thư viện.
6. Scan JAR, annotation, SCI, web fragment và TLD.
7. Đọc `web.xml`, Context descriptor, cấu hình bảo mật và tài nguyên.
8. Gọi ServletContextListener, SCI, framework bootstrap và các bước khởi tạo ứng dụng.
9. Khởi tạo Servlet có `load-on-startup`, connection pool, cache hoặc tác vụ warm-up.

Các nguyên nhân phổ biến làm startup kéo dài:

- WAR lớn, nhiều JAR hoặc nhiều class cần kiểm tra.
- Nhiều dependency có SCI, `@HandlesTypes`, web fragment hoặc TLD.
- Annotation scan phải duyệt nhiều class trong ứng dụng và thư viện.
- Framework khởi tạo nhiều bean, quét package rộng hoặc tạo proxy.
- Listener gọi database/API ngoài đồng bộ trong lúc Context startup.
- Kết nối database chậm, DNS lookup, secret store hoặc remote configuration timeout.
- Giải nén WAR trên ổ đĩa chậm, antivirus scan hoặc storage có I/O cao.
- Nhiều ứng dụng được deploy đồng thời khi Tomcat khởi động.
- JVM cold start, class verification, JIT warm-up hoặc thiếu CPU/memory.

Không phải mọi startup chậm đều do JarScanner. Nếu phần lớn thời gian nằm trong kết nối database hoặc framework bootstrap, bỏ qua JAR không giải quyết được nút thắt.

## 13. Đo thời gian khởi động theo từng lớp

Trước khi tối ưu, cần đo baseline trong điều kiện có thể lặp lại. Ghi nhận ít nhất:

- Thời gian từ khi service được gọi đến khi JVM process bắt đầu.
- Thời gian Tomcat hoàn thành startup; log Catalina thường ghi thời gian startup server.
- Thời gian từng Context deploy/khởi tạo, nếu log ứng dụng hoặc framework có timestamp.
- Thời gian health endpoint chuyển từ `STARTING` sang `READY`.
- Thời gian warm-up request đầu tiên và latency của các request tiếp theo.

Các mốc này khác nhau. Tomcat báo server startup hoàn tất không nhất thiết đồng nghĩa mọi chức năng nghiệp vụ đã warm-up xong. Ứng dụng có thể hoàn thành Context startup nhưng còn tải cache bất đồng bộ; readiness nên chỉ chuyển sang thành công khi đã sẵn sàng theo hợp đồng dịch vụ.

Để điều tra:

1. Thu thập log startup có timestamp và bật log chi tiết phù hợp cho HostConfig/JarScanner khi cần.
2. So sánh thời gian deploy của từng Context và xác định giai đoạn chiếm nhiều thời gian.
3. Dùng Java Flight Recorder (JFR) hoặc profiler trong môi trường kiểm thử để xem CPU, class loading, I/O, lock và GC.
4. Kiểm tra DNS, database connection, secret manager và các API được gọi trong listener/bootstrap.
5. So sánh cold start và warm start, đồng thời giữ nguyên artifact, JVM options và tải máy.

Không bật log scan quá chi tiết liên tục trong production nếu gây nhiều I/O hoặc làm lộ đường dẫn nội bộ. Chỉ bật trong cửa sổ điều tra và tắt sau khi thu thập đủ dữ liệu.

## 14. Tối ưu dependency và số lượng JAR

Giảm dependency không cần thiết có thể cải thiện bảo mật, kích thước WAR, class loading và thời gian scan. Trước khi loại bỏ một thư viện:

- Kiểm tra dependency graph để biết thư viện nào kéo nó vào.
- Kiểm tra ứng dụng có gọi class/API của thư viện trực tiếp hoặc qua reflection không.
- Kiểm tra framework có phát hiện thư viện bằng SCI, annotation, service loader hoặc resource file không.
- Kiểm tra thư viện có TLD, web fragment hoặc cấu hình được nạp tự động không.
- Chạy test tích hợp và deploy trên đúng phiên bản Tomcat mục tiêu.

Không xóa một JAR chỉ vì không thấy import trong source. Framework có thể nạp class bằng reflection, `ServiceLoader`, dependency injection hoặc resource trong `META-INF`. Một dependency không xuất hiện trong import vẫn có thể cần cho runtime.

Với Maven, dùng `dependency:tree` và `dependency:analyze` như tín hiệu hỗ trợ, nhưng kết quả không thay thế test runtime vì reflection và framework scanning có thể không được phân tích tĩnh nhận biết. Với Gradle, dùng `dependencyInsight` để truy nguồn dependency và dependency locking để ổn định phiên bản.

## 15. Tối ưu JarScanner một cách an toàn

Tomcat có thể bỏ qua một số JAR không cần scan cho một mục tiêu cụ thể. Việc tối ưu nên dựa trên bằng chứng:

1. Ghi nhận baseline startup và danh sách JAR được scan.
2. Xác định JAR nào thực sự chứa metadata cần cho ứng dụng: SCI, web fragment, annotation hoặc TLD.
3. Xác định loại scan nào cần giữ; một JAR có thể chỉ cần TLD scan hoặc chỉ cần pluggability scan.
4. Thêm từng JAR đã xác minh vào skip list thích hợp, không dùng wildcard rộng khi chưa hiểu tập file khớp.
5. Restart và kiểm tra log deploy, Servlet/Filter/Listener mapping, JSP taglib, framework bootstrap và endpoint nghiệp vụ.
6. Chạy test tích hợp, so sánh startup time và giữ khả năng rollback.

Không đặt tất cả JAR vào `pluggabilitySkip` hoặc `tldSkip` chỉ để giảm vài giây startup. Cách đó có thể làm mất tích hợp bảo mật, listener, filter, taglib hoặc chức năng framework mà lỗi chỉ xuất hiện ở một luồng hiếm.

Nếu ứng dụng có thể dùng `metadata-complete="true"` vì mọi metadata đã được khai báo tường minh, hãy kiểm tra kỹ SCI và các thư viện tích hợp. Không bật thuộc tính này chỉ dựa trên giả định rằng ứng dụng không dùng annotation trong mã nguồn; thư viện bên thứ ba cũng có thể dùng annotation hoặc fragment.

## 16. Tối ưu quá trình deploy và khởi tạo ứng dụng

Các biện pháp sau thường giúp rút ngắn startup mà ít ảnh hưởng đến semantics triển khai:

- Loại dependency không dùng và tránh đóng gói trùng thư viện container.
- Thu hẹp package scan của framework theo package ứng dụng thay vì quét toàn classpath nếu framework hỗ trợ.
- Tránh thực hiện remote call không cần thiết trong `ServletContextListener` hoặc SCI.
- Đặt timeout hữu hạn cho database, DNS, secret store và API bootstrap.
- Nạp cache theo chiến lược rõ ràng; phân biệt dữ liệu bắt buộc để READY với dữ liệu có thể warm-up sau.
- Dùng `load-on-startup` chỉ cho Servlet cần khởi tạo trước request đầu tiên.
- Hạn chế số ứng dụng không cần thiết trong cùng Tomcat instance.
- Cân nhắc `unpackWARs` và tốc độ storage theo cách triển khai; kiểm tra I/O và quyền ghi.
- Nếu có nhiều ứng dụng, đánh giá chính sách deploy/start song song theo phiên bản và khả năng tài nguyên.

Khởi tạo song song có thể rút ngắn thời gian tổng nếu các tác vụ độc lập và máy còn CPU/I/O. Tuy nhiên, nếu tất cả ứng dụng đồng thời kết nối database hoặc tải cache, startup song song có thể tạo burst lên dependency và kéo dài thời gian hoàn tất. Đo tải và giới hạn concurrency trước khi thay đổi.

Không trì hoãn mọi bước khởi tạo để làm log startup ngắn hơn. Nếu ứng dụng trả request lỗi trong khi dependency thiết yếu chưa sẵn sàng, startup time có vẻ tốt nhưng dịch vụ thực tế chưa phục vụ được. Hãy dùng readiness để biểu diễn trạng thái phục vụ và đo riêng thời điểm đó.

## 17. Tương thích phiên bản Tomcat và Jakarta EE

Runtime scan và startup phụ thuộc phiên bản Tomcat, Servlet API và Java runtime. Khi nâng cấp:

- Kiểm tra phiên bản Java tối thiểu mà Tomcat mới yêu cầu.
- Kiểm tra namespace `javax.servlet` hay `jakarta.servlet`.
- Kiểm tra phiên bản `web.xml`, `web-fragment.xml` và schema.
- Kiểm tra SCI của thư viện có dùng đúng service provider namespace không.
- Kiểm tra thư viện framework có hỗ trợ Servlet/Jakarta version của container không.
- Kiểm tra thay đổi mặc định của JarScanner, CookieProcessor, classloader và bảo mật.

Tomcat 10 chuyển sang Jakarta namespace; Tomcat 9 thuộc thế hệ `javax`. Một WAR biên dịch với `jakarta.servlet` không thể chạy trực tiếp trên Tomcat 9 như một WAR `javax` thông thường. Cần dùng phiên bản dependency/framework phù hợp hoặc thực hiện chuyển đổi có kiểm thử.

Đừng lấy cấu hình `catalina.properties` hoặc skip list từ một phiên bản Tomcat cũ rồi áp dụng nguyên trạng cho phiên bản mới. Mặc định scan và thư viện tích hợp có thể thay đổi; cấu hình cũ có thể bỏ sót metadata mới hoặc không còn cần thiết.

## 18. Xử lý sự cố dependency scan và runtime scan

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| SCA báo CVE trong dependency bắc cầu | Một thư viện trực tiếp kéo phiên bản gián tiếp có lỗ hổng. | Xem dependency path, nâng dependency cha hoặc override phiên bản có kiểm thử. |
| Scanner source không phát hiện thư viện có trong WAR | Artifact được copy/shade thủ công hoặc dependency không nằm trong build graph. | Quét WAR cuối cùng, tạo SBOM từ artifact và rà soát nội dung `WEB-INF/lib`. |
| Servlet/Filter khai báo bằng annotation không hoạt động | Annotation scan bị tắt/ảnh hưởng bởi metadata-complete hoặc class không nằm trong phạm vi ứng dụng. | Kiểm tra `web.xml`, metadata-complete, class packaging và log deploy. |
| Framework không khởi tạo khi deploy | SCI không được phát hiện, service provider thiếu hoặc JAR bị skip pluggability scan. | Kiểm tra `META-INF/services`, JAR filter và log JarScanner/Context. |
| JSP báo không tìm thấy taglib | TLD nằm trong JAR bị skip TLD scan hoặc descriptor sai. | Kiểm tra `META-INF/*.tld`, TLD URI và `tldSkip`/`tldScan`. |
| Context startup kéo dài do scan | WAR có nhiều JAR/class hoặc filter scan quá rộng. | Bật log scan có kiểm soát, đo thời gian và tối ưu từng JAR đã xác minh. |
| Startup chậm nhưng scan hoàn tất nhanh | Framework bootstrap, database, DNS, I/O hoặc listener là nút thắt. | Dùng timestamp/JFR và đo từng bước khởi tạo. |
| Ứng dụng chạy trên Tomcat 9 nhưng lỗi trên Tomcat 10 | Không tương thích `javax`/`jakarta` hoặc thư viện chưa hỗ trợ Jakarta. | Kiểm tra bytecode, dependency, descriptor và SCI namespace. |
| Startup nhanh nhưng request đầu tiên rất chậm | Lazy initialization, JIT hoặc cache warm-up diễn ra khi nhận traffic. | Đo cold request, thiết kế warm-up có giới hạn và readiness phù hợp. |

Khi điều tra, không xóa skip list hoặc bật/tắt mọi scan cùng lúc. Thay đổi từng cấu hình, đọc log Context cụ thể và kiểm tra component nào không còn được đăng ký.

## 19. Checklist CI/CD và production

**Trước khi phát hành**

- Quét dependency trực tiếp và bắc cầu bằng SCA.
- Quét artifact WAR/container image cuối cùng.
- Rà soát CVE, license, dependency không dùng và phiên bản lỗi thời.
- Tạo SBOM gắn với đúng digest artifact.
- Xác nhận không đóng gói Servlet/JSP API mà Tomcat phải cung cấp.
- Kiểm tra tương thích Java, Tomcat, Servlet namespace và framework.

**Trong quá trình triển khai**

- Xác định JAR nào cần pluggability scan, annotation scan và TLD scan.
- Giữ `JarScanner`/`JarScanFilter` theo mặc định cho đến khi có dữ liệu tối ưu.
- Chỉ dùng `metadata-complete` hoặc skip list sau khi kiểm tra metadata của ứng dụng và dependency.
- Đo thời gian JVM, Tomcat startup, Context deploy, readiness và request đầu tiên riêng biệt.
- Đặt timeout hữu hạn cho các bước bootstrap phụ thuộc mạng.

**Sau triển khai**

- Kiểm tra log deploy không có cảnh báo scan hoặc lỗi SCI/fragment/TLD ngoài dự kiến.
- Xác nhận Servlet, Filter, Listener, JSP taglib và framework bootstrap hoạt động.
- Kiểm tra readiness chỉ thành công khi dependency bắt buộc sẵn sàng.
- Theo dõi startup time, deployment failure, class loading, CPU, I/O và GC.
- Lưu lại cấu hình scan đã kiểm chứng và quy trình rollback.

Dependency scan bảo vệ chuỗi cung ứng phần mềm; runtime JAR/annotation scan giúp Tomcat khám phá metadata để triển khai ứng dụng; startup time phản ánh toàn bộ quá trình đưa container và ứng dụng vào trạng thái phục vụ. Khi tách rõ ba hoạt động, quét đúng artifact, giữ các metadata cần thiết và đo từng giai đoạn, đội vận hành có thể cải thiện bảo mật và thời gian khởi động mà không làm mất chức năng của ứng dụng.
