# Jar scan, TLD scan và tối ưu có kiểm chứng

Khi Apache Tomcat triển khai một ứng dụng web Java, container không chỉ giải nén WAR rồi mở cổng HTTP. Nó còn cần tìm metadata để khởi tạo ứng dụng: thông tin liên quan đến Servlet pluggability, các thư viện tag cho JSP và những thành phần do framework đăng ký. Một phần công việc này là **quét JAR (JAR scanning)**. Trong ứng dụng chứa hàng trăm dependency, việc mở và kiểm tra nhiều JAR có thể đóng góp đáng kể vào thời gian khởi động, đặc biệt khi dùng ổ đĩa hoặc filesystem mạng có độ trễ cao.

Thông báo thường gặp trong log Tomcat là:

~~~text
At least one JAR was scanned for TLDs yet contained no TLDs.
Enable debug logging for this logger for a complete list of JARs
that were scanned but no TLDs were found in them.
Skipping unneeded JARs during scanning can improve startup time
and JSP compilation time.
~~~

Thông báo này là gợi ý tối ưu, **không tự nó chứng minh có lỗi deploy** và cũng không có nghĩa tất cả các JAR đã quét đều có thể bỏ qua an toàn. Một JAR không chứa Tag Library Descriptor (TLD) vẫn có thể chứa web-fragment.xml, ServletContainerInitializer hoặc class cần cho một bước khởi tạo khác. Tối ưu chỉ có giá trị khi xác định rõ loại scan, lý do JAR được quét, tính năng phụ thuộc vào kết quả scan và mức cải thiện được đo trên một workload đại diện.

Bài thuộc chương **JSP và tài nguyên** của module RUNTIME_SERVLET_CONTAINER_TOMCAT, nơi học kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng web Java: connector, vòng đời servlet, classloader, triển khai WAR, session, JNDI và thực hành production về logging, giám sát, hiệu năng, TLS và xử lý sự cố. Mục tiêu của bài là hiểu JAR/TLD scanning, cấu hình bộ lọc có phạm vi, đo thời gian trước và sau thay đổi, kiểm tra lại JSP và framework rồi đưa kết quả vào quy trình phát hành an toàn.

## 1. Những gì Tomcat cần khám phá khi deploy ứng dụng

Trong một WAR, metadata và mã nguồn có thể nằm ở nhiều nơi:

~~~text
inventory.war
├── index.jsp
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/inventory/...
│   ├── tags/
│   │   └── card.tag
│   └── lib/
│       ├── jakarta-tags-implementation.jar
│       │   └── META-INF/
│       │       └── ... .tld
│       ├── inventory-web.jar
│       │   └── META-INF/
│       │       ├── web-fragment.xml
│       │       └── services/
│       │           └── jakarta.servlet.ServletContainerInitializer
│       └── inventory-core.jar
└── assets/
    └── css/
~~~

Sơ đồ minh họa các vị trí metadata, không ngụ ý mọi thư viện nêu trên đều tồn tại trong một ứng dụng thực. Tên file .tld và cấu trúc META-INF/services phải khớp artifact thực tế.

Tomcat có các hoạt động khám phá khác nhau:

| Hoạt động | Tìm thứ gì? | Thành phần liên quan |
|---|---|---|
| TLD scan | Các Tag Library Descriptor, ánh xạ taglib URI, listener được khai báo trong TLD | JSP/Jasper, tag library |
| Servlet pluggability scan | web-fragment.xml, ServletContainerInitializer, các class phù hợp @HandlesTypes và metadata khởi tạo | Servlet container, framework |
| Annotation processing | Các annotation như @WebServlet, @WebFilter, @WebListener, tùy quy tắc deployment | Khởi tạo thành phần web |
| Class loading | Class và resource cần dùng khi chạy | WebappClassLoader và classloader cha |
| JSP compilation | Biên dịch JSP/tag file thành servlet khi cần hoặc khi precompile | Jasper, JSP compiler |

Các hoạt động này có liên quan nhưng **không đồng nhất**. Việc cấu hình bộ lọc cho một loại JAR scan không có nghĩa Tomcat ngừng nạp class từ JAR, hay một JSP đã được biên dịch sẽ không cần thư viện tương ứng lúc chạy.

## 2. JAR scanner trong Tomcat là gì?

Tomcat cung cấp cơ chế JarScanner và triển khai thường dùng org.apache.tomcat.util.scan.StandardJarScanner. Container và Jasper có thể sử dụng scanner để đi qua những nguồn JAR/directory có thể chứa metadata cần khám phá.

~~~mermaid
flowchart TD
    A[Deploy một Context] --> B[Phân tích cấu hình web application]
    B --> C[JarScanner và JarScanFilter]
    C --> D[Nhánh quét pluggability]
    C --> E[Nhánh quét TLD cho Jasper]
    D --> F[web-fragment.xml, SCI, HandlesTypes]
    E --> G[TLD và thông tin taglib]
    F --> H[Khởi tạo ứng dụng]
    G --> I[JSP/taglib sử dụng metadata]
    H --> J[Ứng dụng phục vụ request]
    I --> J
~~~

Sơ đồ mô tả trách nhiệm ở mức khái niệm; trình tự callback và mức độ quét cụ thể phụ thuộc phiên bản Tomcat, nội dung WAR và cấu hình ứng dụng. Không dùng nó để suy ra rằng mọi JAR đều được quét đúng hai lần hay TLD scan luôn xảy ra sau pluggability scan.

### 2.1. Phạm vi các nguồn được xem xét

Một scanner có thể xem xét JAR trong WEB-INF/lib, các nguồn trên classpath mà web application nhìn thấy và một số manifest/directory tùy thuộc cấu hình. Đường đi thực tế bị chi phối bởi StandardJarScanner và JarScanFilter.

Các thuộc tính hay gặp của StandardJarScanner bao gồm:

| Thuộc tính | Công dụng | Rủi ro khi thay đổi |
|---|---|---|
| scanClassPath | Cho phép xem xét classpath bên ngoài nội dung WAR theo cơ chế scanner | Có thể bỏ sót metadata nằm trong thư viện container/shared |
| scanManifest | Kiểm tra các mục Class-Path trong JAR manifest để phát hiện nguồn bổ sung | Có thể không thấy JAR chỉ được tham chiếu qua manifest |
| scanAllDirectories | Cho phép quét các directory như những nguồn có thể chứa metadata JAR | Có thể bỏ sót metadata trong directory |
| scanAllFiles | Cho phép xem xét những file có nội dung JAR dù tên không có đuôi .jar | Có thể bỏ qua các artifact đặt tên đặc biệt |
| scanBootstrapClassPath | Mở rộng việc xem xét đến bootstrap classpath khi thích hợp | Tăng phạm vi scan không cần thiết trong nhiều ứng dụng |

Không cần bật tất cả thuộc tính để “tối ưu”. Trên thực tế, mở rộng phạm vi thường làm tăng chi phí quét. Cũng không nên tắt các thuộc tính chỉ vì chưa thấy JAR cụ thể xuất hiện trong log; trước hết phải xác minh nguồn metadata mà ứng dụng phụ thuộc.

### 2.2. JarScanFilter làm gì?

JarScanFilter quyết định một JAR có cần được quét cho một mục đích cụ thể hay không. Tomcat có triển khai StandardJarScanFilter, hỗ trợ các pattern để skip hoặc scan những JAR nhất định.

Điểm then chốt là **TLD scan và pluggability scan có danh sách lọc riêng**. Một JAR có thể không cần quét TLD nhưng vẫn bắt buộc tham gia khám phá Servlet pluggability.

## 3. TLD scan: Jasper tìm tag library như thế nào?

**TLD (Tag Library Descriptor)** là XML metadata mô tả thư viện JSP tag, gồm taglib URI, thông tin tag/function và có thể cả listener. JSP dùng taglib directive để tham chiếu thư viện:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<c:out value="Tag library loaded" />
~~~

Đoạn ví dụ dùng URI của Jakarta Tags hiện đại; nó yêu cầu ứng dụng có thư viện Jakarta Tags API/implementation tương thích. Tomcat không mặc định đóng gói mọi thư viện tag phổ biến cùng bộ Servlet/JSP engine. Nếu WAR không chứa thư viện tương ứng hoặc cấu hình taglib bị loại khỏi scan, JSP có thể không biên dịch được.

### 3.1. TLD có thể nằm ở đâu?

JSP container phát hiện TLD theo các quy tắc của Jakarta Pages/JSP, điển hình gồm:

- File TLD được tham chiếu tường minh trong cấu hình deployment descriptor.
- Các file TLD hợp lệ thuộc phạm vi WEB-INF của web application.
- TLD đóng gói trong JAR, thường dưới META-INF của thư viện.

Với JSP custom tag hoặc Jakarta Tags, nếu TLD cần thiết không được phát hiện thì URI trong directive không được ánh xạ đúng. Triệu chứng có thể là lỗi không giải quyết được taglib URI khi JSP được biên dịch.

### 3.2. Vì sao Tomcat quét JAR không có TLD?

Một JAR bất kỳ trong tập nguồn quét có thể chứa TLD. Nếu chưa biết nó có hay không, Jasper phải kiểm tra theo quy tắc scan. Nhiều thư viện thuần business, JDBC, utility hoặc JSON không có TLD, nên log có thể ghi rằng một số JAR đã được quét nhưng không tìm thấy tag library.

Thông báo này là tín hiệu để **phân loại nguồn scan không cần thiết**, không phải tín hiệu để xóa JAR khỏi WAR. Một JAR không có TLD vẫn có thể chứa class runtime rất quan trọng.

### 3.3. TLD scan và thời điểm JSP được biên dịch

Tomcat/Jasper quản lý metadata taglib trong vòng đời web application và biên dịch JSP thành servlet. JSP có thể được biên dịch khi request đầu tiên truy cập, hoặc được precompile tùy quy trình. Vì vậy, khi tối ưu cần đo cả thời gian triển khai và thời gian phản hồi của lần truy cập JSP đầu tiên nếu có lazy compilation.

Không đồng nhất “JAR scan nhanh hơn” với “mọi request JSP nhanh hơn”. Nếu bottleneck chính là database, rendering, I/O hoặc biên dịch JSP ở request đầu, giảm TLD scan có thể chỉ thay đổi một phần nhỏ trong tổng thời gian.

## 4. Pluggability scan: đừng nhầm với TLD scan

Servlet specification hỗ trợ các thư viện mở rộng tự đăng ký thành phần trong quá trình khởi tạo ứng dụng. Những cơ chế thường gặp:

- META-INF/web-fragment.xml trong JAR để bổ sung metadata của web application.
- META-INF/services/jakarta.servlet.ServletContainerInitializer để khai báo implementation của ServletContainerInitializer.
- Annotation @HandlesTypes trên một initializer để Tomcat tìm những class phù hợp.
- Các annotation của Servlet API, tùy đường xử lý metadata và cấu hình deployment.

Ví dụ một framework có thể khai báo file:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

Với nội dung:

~~~text
com.example.framework.FrameworkInitializer
~~~

Tomcat xử lý metadata này như một phần của Servlet pluggability. Framework có thể dựa vào nó để đăng ký servlet, filter hoặc listener lúc Context khởi động. Nếu bỏ quét hoặc bỏ qua nhầm một JAR, ứng dụng có thể mất bước khởi tạo tự động và xuất hiện lỗi 404, filter không được cài, listener không chạy hoặc framework context không khởi tạo.

Ở Tomcat 9, tên service interface thuộc namespace javax.servlet; ở Tomcat 10.1, namespace là jakarta.servlet. Không dùng ví dụ Jakarta trên một ứng dụng Tomcat 9 mà không điều chỉnh framework, dependency và metadata.

### 4.1. “Không có TLD” vẫn có thể cần pluggability

| Nội dung JAR | TLD scan | Pluggability scan |
|---|---|---|
| Thư viện JSP tag có TLD | Thường cần | Có thể cần nếu đồng thời chứa metadata Servlet |
| Framework có ServletContainerInitializer nhưng không có TLD | Thường có thể bỏ TLD sau kiểm chứng | Cần giữ đường khám phá initializer |
| JAR có web-fragment.xml | Tùy có TLD | Có thể cần để xử lý fragment |
| Thư viện utility thuần, không metadata web | Có thể là ứng viên skip | Có thể là ứng viên skip nếu không có lớp được @HandlesTypes tham chiếu |
| JDBC driver hoặc business library | Tùy nội dung thực tế | Tùy metadata, class scan và cách framework dùng |

Không suy ra một JAR “không dùng JSP” thì có thể skip tất cả scan. Framework có thể dùng Servlet initializer dù ứng dụng không có một file JSP nào.

### 4.2. metadata-complete không phải công tắc tắt mọi scan

Trong WEB-INF/web.xml, metadata-complete="true" tác động đến cách container xử lý annotation thuộc phạm vi deployment descriptor theo Servlet specification. Nhưng nó không phải một công tắc tổng quát bảo đảm Tomcat ngừng mọi JAR scanning, ngừng khám phá SCI hoặc ngừng TLD scanning.

Tương tự, absolute-ordering trong web.xml có thể ảnh hưởng cơ chế pluggability theo quy tắc Servlet, nhưng việc dùng nó chỉ để tăng tốc có thể vô hiệu hóa thành phần framework. Phải kiểm tra cụ thể những initializer và fragment mà ứng dụng đang cần.

## 5. File cấu hình liên quan đến JAR scan

Với Tomcat 10.1, các vị trí cấu hình thường gặp:

| Vị trí | Phạm vi | Dùng khi |
|---|---|---|
| $CATALINA_BASE/conf/catalina.properties | Mặc định scan/filter cho instance, khi dùng các system property tương ứng | Muốn quản lý các danh sách mặc định ở cấp instance |
| $CATALINA_BASE/conf/context.xml | Context defaults được nhiều ứng dụng thừa hưởng | Muốn áp chính sách chung cho các Context |
| $CATALINA_BASE/conf/Catalina/localhost/inventory.xml | Descriptor bên ngoài của một ứng dụng trên Host mặc định | Muốn kiểm soát một Context riêng |
| META-INF/context.xml trong WAR | Cấu hình đóng gói cùng ứng dụng, nếu Host cho phép | Khi application được phép mang theo cấu hình Tomcat-specific |

Trong cấu hình khác mặc định, tên Engine/Host và xmlBase có thể khác Catalina/localhost. Descriptor bên ngoài của Context có quyền ưu tiên hơn descriptor trong WAR theo quy tắc triển khai Tomcat; do đó cần xác định file **thực sự có hiệu lực** trước khi sửa.

Các thuộc tính trong server.xml của Host như deployXML, copyXML, autoDeploy và deployOnStartup ảnh hưởng đến cách Tomcat lấy cấu hình/deploy ứng dụng. Chúng không trực tiếp đồng nghĩa với việc tắt TLD scan.

## 6. JarScanFilter: cấu hình bỏ qua một cách có mục tiêu

StandardJarScanFilter cung cấp bốn nhóm pattern:

| Thuộc tính | Tác dụng |
|---|---|
| tldSkip | Những JAR có tên phù hợp pattern được loại khỏi TLD scan theo quy tắc filter |
| tldScan | Những JAR có tên phù hợp pattern được chỉ định để TLD scan theo quy tắc filter |
| pluggabilitySkip | Những JAR có tên phù hợp pattern được loại khỏi Servlet pluggability scan |
| pluggabilityScan | Những JAR có tên phù hợp pattern được chỉ định để pluggability scan |

Ngoài ra, các thuộc tính kiểm soát giá trị mặc định của filter có thể ảnh hưởng JAR không khớp pattern cụ thể. Không suy đoán thứ tự ưu tiên của skip/scan hoặc mặc định cho tất cả nhánh Tomcat; hãy đối chiếu tài liệu Jar Scan Filter và kiểm tra log sau cấu hình.

### 6.1. Ví dụ tối ưu ở một Context

Giả sử qua kiểm tra đã chứng minh inventory-math-1.4.jar và inventory-json-2.2.jar không chứa TLD, không có Servlet initializer/web fragment và không thuộc tập class cần quét cho @HandlesTypes. Có thể cân nhắc:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <JarScanner
        className="org.apache.tomcat.util.scan.StandardJarScanner">
        <JarScanFilter
            className="org.apache.tomcat.util.scan.StandardJarScanFilter"
            tldSkip="inventory-math-1.4.jar,inventory-json-2.2.jar"
            pluggabilitySkip="inventory-math-1.4.jar,inventory-json-2.2.jar" />
    </JarScanner>
</Context>
~~~

Đây là ví dụ cho **ứng dụng giả định đã được phân tích**, không phải khuyến nghị copy vào một hệ thống bất kỳ. Nếu thư viện có TLD, web-fragment, initializer, provider hoặc class mà framework cần quét, loại nó khỏi loại scan liên quan có thể gây lỗi. Pattern nên gắn với artifact được kiểm soát; sau nâng version phải kiểm tra lại chính sách vì tên và metadata có thể thay đổi.

Đặc biệt, khi khai báo riêng tldSkip hoặc pluggabilitySkip trong Context, **không mặc định rằng Tomcat tự nối danh sách mới vào mọi giá trị skip có sẵn**. Phải kiểm tra cách giá trị mặc định/system property được áp dụng trong phiên bản Tomcat đang chạy. Một danh sách override quá hẹp có thể khiến các JAR vốn bị bỏ qua theo mặc định được quét trở lại, làm startup chậm hơn.

### 6.2. Cấu hình danh sách ở cấp instance

File conf/catalina.properties của Tomcat thường có những property:

~~~text
tomcat.util.scan.StandardJarScanFilter.jarsToSkip
tomcat.util.scan.StandardJarScanFilter.jarsToScan
~~~

Đây là **tên khóa cấu hình**, chưa phải các dòng property hoàn chỉnh. Trong instance thực tế, đọc và giữ nguyên danh sách do bản phân phối Tomcat đang dùng cung cấp, rồi **bổ sung có kiểm chứng** những pattern cần thiết vào danh sách đó.

Ví dụ cách ghi một đề xuất thay đổi:

~~~text
Trước: jarsToSkip gồm danh sách mặc định của bản Tomcat đang chạy
Sau:   giữ toàn bộ danh sách mặc định;
       bổ sung inventory-math-1.4.jar và inventory-json-2.2.jar
~~~

Không thay toàn bộ jarsToSkip bằng vài tên JAR từ một blog hoặc từ một bài học. Những danh sách này có thể thay đổi qua phiên bản Tomcat và môi trường. jarsToScan cũng cần được xem xét khi một thư viện có metadata bắt buộc nhưng bị pattern mặc định loại khỏi scan.

### 6.3. Cách đặt tên pattern

Pattern được áp dụng trên tên JAR theo quy tắc của StandardJarScanFilter. Thông thường có thể dùng wildcard để khớp một dải version:

~~~text
inventory-math-*.jar
inventory-json-*.jar
~~~

Wildcard giúp tránh sửa cấu hình mỗi lần version đổi, nhưng phạm vi quá rộng có thể vô tình bỏ qua một bản thư viện mới được bổ sung TLD/initializer. Khi ưu tiên an toàn, dùng tên JAR cụ thể để bắt đầu; khi chuyển sang wildcard, yêu cầu pipeline kiểm tra metadata của artifact ở mỗi lần cập nhật.

## 7. StandardJarScanner: điều chỉnh phạm vi scan

Ngoài danh sách lọc JAR, Tomcat có thể điều chỉnh cách StandardJarScanner tìm nguồn metadata. Ví dụ:

~~~xml
<Context>
    <JarScanner
        className="org.apache.tomcat.util.scan.StandardJarScanner"
        scanManifest="false" />
</Context>
~~~

Chỉ dùng cấu hình này khi đã xác nhận ứng dụng **không cần** metadata được tìm qua các mục Class-Path trong manifest của các JAR liên quan. Tắt scanManifest không đồng nghĩa classloader sẽ bỏ qua mọi manifest lúc nạp class; nó giới hạn một đường khám phá của scanner.

scanClassPath="false" có thể giảm quét các thư viện nằm ngoài WAR, nhưng phải chứng minh không có TLD hoặc pluggability metadata cần thiết từ vùng classpath dùng chung. Với hệ thống có nhiều web application và thư viện đặt ở Common loader, thay đổi này cần được kiểm thử theo từng Context.

Các lựa chọn như scanAllDirectories hoặc scanAllFiles phù hợp khi có layout đặc biệt. Không bật hoặc tắt chỉ vì một ví dụ trên Internet cho rằng chúng “nhanh hơn”; phải xuất phát từ cách WAR và thư viện thực tế được đóng gói.

## 8. Tìm bằng chứng trước khi loại JAR khỏi scan

### 8.1. Đọc log TldScanner

Jasper thường ghi thông báo khi scan JAR mà không thấy TLD. Muốn xác định tên JAR và đường dẫn liên quan, có thể bật logging chi tiết **có thời hạn** trong cấu hình JULI của đúng Tomcat instance, chẳng hạn trong $CATALINA_BASE/conf/logging.properties:

~~~properties
org.apache.jasper.servlet.TldScanner.level = FINE
org.apache.tomcat.util.scan.StandardJarScanner.level = FINE
~~~

Tên logger, mức FINE/FINEST và lượng thông tin có thể khác theo phiên bản Tomcat. Bật mức log phù hợp với tài liệu phiên bản đang dùng và xác minh thông tin thực tế được ghi. Cần restart hoặc áp dụng cơ chế reconfiguration logging đang được môi trường hỗ trợ để thay đổi có hiệu lực; đừng mặc định sửa file là logger đang chạy tự đổi mức.

Chỉ nên bật trong staging hoặc cửa sổ chẩn đoán ngắn có kiểm soát. Chi tiết của scanner có thể tạo log lớn, có đường dẫn filesystem và tên artifact. Sau khi thu thập dữ liệu, trả logger về mức vận hành bình thường.

Theo dõi:

- Tên Context và thời điểm bắt đầu triển khai.
- Các JAR được TLD scanner xem xét.
- JAR có hoặc không có TLD.
- Cảnh báo liên quan đến taglib hoặc JSP compilation.
- Thời gian deploy của Context trong log container.
- Lỗi khởi tạo ServletContainerInitializer, web fragment hoặc annotation.

Một dòng thông báo “JAR được scan nhưng không có TLD” **chưa đủ để quyết định pluggabilitySkip**. Nó chỉ có giá trị cho câu hỏi về TLD, còn khía cạnh pluggability phải được đánh giá riêng.

### 8.2. Đọc log của đúng Context

Trong một Tomcat instance có thể có nhiều WAR và nhiều Host. Log startup thường trộn thông tin của các ứng dụng. Ghi nhận:

~~~text
Instance:  inventory-staging-01
CATALINA_BASE: /opt/tomcat/staging
Host:      localhost
Context:   /inventory
WAR:       inventory.war
Timestamp: thời điểm redeploy có kiểm soát
~~~

Nếu không xác định đúng Context, có thể thấy JAR của ứng dụng khác trong log rồi tạo bộ lọc không áp dụng cho bài toán cần xử lý. Với nhiều worker hoặc server dùng chung log aggregator, gắn thêm instance ID, pod ID hoặc deployment ID khi có thể.

### 8.3. Kiểm tra metadata của artifact đã triển khai

Với artifact WAR, trước tiên liệt kê thư viện:

~~~bash
jar tf inventory.war | grep '^WEB-INF/lib/'
~~~

Với Windows PowerShell:

~~~powershell
jar tf inventory.war | Select-String '^WEB-INF/lib/'
~~~

Để xem một JAR nằm trong WAR, hãy trích xuất nó trong **thư mục kiểm thử tạm** hoặc tải JAR từ artifact repository. Không thao tác trực tiếp trên thư mục exploded đang được Tomcat quản lý.

Sau đó, ví dụ với một file JAR:

~~~bash
jar tf inventory-web.jar | grep -E \
  '(^META-INF/.*[.]tld$|^META-INF/web-fragment[.]xml$|^META-INF/services/)'
~~~

Kết quả giúp tìm những dấu hiệu phổ biến về TLD, Servlet fragment và service provider. Tuy nhiên, một JAR không chứa các file này **vẫn có thể chứa class mà @HandlesTypes trên initializer ở JAR khác cần phát hiện**. Vì vậy, kiểm tra metadata tĩnh là bước sàng lọc, chưa phải chứng minh tuyệt đối rằng pluggability scan không cần JAR đó.

Ngoài ra, một custom tag dùng tag file dưới WEB-INF/tags hoặc một TLD được khai báo tường minh không nhất thiết xuất hiện trong kết quả scan META-INF của JAR. Phải kiểm thử những JSP/tag được ứng dụng thực sự sử dụng.

### 8.4. Xác định JAR từ Tomcat lib hay WEB-INF/lib

Tập thư viện mà scanner xem xét có thể bao gồm classpath được thấy qua Common classloader. Cần đối chiếu:

~~~text
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
WEB-INF/lib/ của chính ứng dụng
~~~

Không vội xóa hoặc di chuyển JAR từ Common lib vì kết quả có thể tác động mọi web application trên instance. Với ứng dụng nhiều WAR, thay đổi một JAR ở phạm vi container phải được kiểm thử trên các Context liên quan, không chỉ Context đang đo.

## 9. Xây dựng danh sách ứng viên skip

Một danh sách JAR tối ưu tốt cần có **lý do** và **bằng chứng** cho từng mục. Mẫu bảng đánh giá:

| JAR | Có TLD? | Có web-fragment/SCI? | Được @HandlesTypes tham chiếu? | Quyết định |
|---|---|---|---|---|
| inventory-tags.jar | Có | Chưa xác định | Chưa xác định | Không skip TLD |
| framework-web.jar | Không | Có SCI | Có thể | Chỉ cân nhắc tldSkip |
| inventory-json.jar | Không | Không thấy | Cần kiểm chứng | Ứng viên tldSkip; chưa skip pluggability |
| inventory-math.jar | Không | Không thấy | Đã kiểm chứng không | Có thể thử skip cả hai scan |

Tên JAR ở bảng chỉ minh họa cho quy trình phân loại. Kết luận về một artifact thực tế phải dựa trên nội dung phiên bản đó, cấu hình framework và thử nghiệm hồi quy.

### 9.1. Bắt đầu từ thay đổi ít rủi ro nhất

Một thứ tự hợp lý:

1. Ghi nhận baseline và log chi tiết để biết JAR nào bị quét không cần thiết.
2. Với JAR xác nhận không có TLD, thử **chỉ tldSkip**, giữ nguyên pluggability.
3. Đo lại và kiểm thử mọi trang JSP/taglib sử dụng thực tế.
4. Chỉ khi có bằng chứng độc lập về pluggability, mới thử pluggabilitySkip.
5. Nếu JAR chỉ xuất hiện từ manifest/classpath bên ngoài, cân nhắc scanManifest hoặc scanClassPath trên một Context kiểm thử riêng.
6. Triển khai canary và quan sát sau thay đổi.

Trình tự này giúp dễ biết thay đổi nào gây lỗi và mỗi thay đổi mang lại lợi ích ra sao. Nếu đồng thời thay thư viện, phiên bản Tomcat, bộ JSP compiler và cấu hình scan thì không thể phân biệt phần nào tạo cải thiện hoặc regression.

### 9.2. Khi nào nên ưu tiên sửa packaging?

Đôi khi nguyên nhân chi phí scan lớn là WAR đóng gói thừa dependency:

- Build kéo theo thư viện test vào runtime.
- Hai version khác nhau của cùng library cùng nằm trong WAR.
- Servlet API do Tomcat cung cấp lại được đóng gói vào WEB-INF/lib.
- Một starter hoặc bundle quá lớn chứa nhiều module không dùng.
- Thư viện đã được shading vào JAR khác nhưng JAR gốc vẫn tồn tại.

Nếu một JAR không cần thiết cho runtime thì loại nó khỏi artifact bằng dependency management thường tốt hơn là giữ lại và chỉ bỏ qua scan. Tuy nhiên, việc loại JAR khỏi WAR tác động trực tiếp đến class loading và cần kiểm thử độc lập. Bài toán tối ưu scanner không nên được dùng để che lỗi dependency packaging.

## 10. Đo hiệu năng trước và sau thay đổi

Tối ưu không được coi là thành công chỉ vì log “không thấy JAR được quét nữa”. Cần đo thời gian và kiểm tra chức năng. Đối với Tomcat, ít nhất nên xem:

| Chỉ số | Cần trả lời |
|---|---|
| Thời gian deploy Context | Tổng thời gian từ khi Tomcat bắt đầu deploy đến khi Context hoàn tất |
| Thời gian TLD scan | Bao nhiêu thời gian được dùng để tìm TLD, nếu có bằng chứng từ logger/profiler |
| Thời gian pluggability/annotation processing | Còn scan những JAR nào và mất bao lâu? |
| Thời gian Tomcat startup tổng thể | Thay đổi có cải thiện toàn instance hay chỉ một Context? |
| JSP first-hit latency | Lần đầu gọi JSP sau deploy có nhanh hơn không? |
| JSP steady-state latency | Thay đổi có ảnh hưởng đến request sau khi JSP đã compile? |
| CPU, I/O, heap và GC | Có chuyển chi phí từ startup sang chỗ khác không? |
| Số JAR mở/được scan | Đã thực sự giảm số nguồn phải xem xét chưa? |
| Tỷ lệ lỗi và startup failures | Có mất taglib, initializer, listener hay servlet không? |

### 10.1. Đo trong môi trường có thể so sánh

Giữ cố định các biến quan trọng:

- Cùng phiên bản Tomcat và JDK, cùng JVM options.
- Cùng WAR checksum và các thư viện ở Common loader.
- Cùng cấu hình Host/Context ngoại trừ đúng thay đổi scanner đang thử.
- Cùng số Context deploy trong instance.
- Cùng loại ổ đĩa/filesystem, CPU/memory limit và số node.
- Cùng điều kiện warm/cold filesystem cache theo từng nhóm phép đo.
- Cùng cách truy cập JSP, cùng số request và workload.

Đo nhiều lần, ví dụ 7–10 lượt baseline và 7–10 lượt candidate. Dùng median hoặc phân vị phù hợp thay vì chọn một lần chạy nhanh nhất. Chú ý độ lệch do cache của hệ điều hành, JVM warmup, antivirus hoặc shared disk/network. Không hứa mức cải thiện cố định như “giảm 50% startup” nếu chưa đo đúng hệ thống.

### 10.2. Phân biệt các thời gian đo

Trong log Tomcat, dòng dạng:

~~~text
Deployment of web application archive [.../inventory.war]
has finished in [N] ms
~~~

cho biết thời gian triển khai mà Tomcat ghi nhận theo hoạt động deploy tương ứng. Đây **không phải toàn bộ thời gian JVM startup** và cũng **không đồng nghĩa thời gian TLD scan**. Nếu muốn quy chi phí chi tiết, phải kết hợp log scanner/Jasper, profiling hoặc Java Flight Recorder theo khả năng môi trường.

Nếu dùng external Context XML, deploy có thể được ghi theo descriptor thay vì tên WAR. Hãy theo dõi tên Context và marker tương ứng, không hardcode một chuỗi log duy nhất.

### 10.3. Bảng ghi kết quả thực nghiệm

Điền số đo thực tế, kèm đơn vị và điều kiện:

| Metric | Baseline | Candidate | Diễn giải |
|---|---:|---:|---|
| Median deploy Context (ms) | Điền số đo | Điền số đo | Cải thiện hay chậm hơn |
| p95 deploy Context (ms) | Điền số đo | Điền số đo | Độ ổn định giữa các lần chạy |
| Median first-hit JSP (ms) | Điền số đo | Điền số đo | Tác động đến biên dịch JSP đầu tiên |
| Số JAR được kiểm tra cho TLD | Điền số đo | Điền số đo | Đã giảm phạm vi thật không |
| JVM CPU during startup (%) | Điền số đo | Điền số đo | Có thay đổi tải CPU không |
| Failed JSP/initializer smoke test | Điền số đo | Điền số đo | Phải bằng 0 theo test suite |

Không kết luận thành công từ một chỉ số khi độ đúng đã bị ảnh hưởng. Nếu deploy nhanh hơn nhưng một tag library không được tìm thấy, thay đổi phải bị coi là regression và rollback.

### 10.4. Công thức so sánh

Với cùng một đơn vị thời gian:

~~~text
Tỷ lệ giảm thời gian (%) =
    (median_baseline - median_candidate)
    / median_baseline * 100
~~~

Chỉ tính nếu median_baseline lớn hơn 0. Nếu giá trị âm, cấu hình mới làm chậm hơn; không nên diễn giải thành “tăng tốc”. Cũng cần xem độ biến thiên số đo để không đưa ra kết luận mạnh từ chênh lệch nhỏ hơn nhiễu môi trường.

## 11. Kiểm chứng chức năng sau tối ưu

### 11.1. Bộ smoke test tối thiểu

Sau mỗi thay đổi scan/filter, kiểm tra:

1. Context khởi động mà không có lỗi listener, servlet hoặc framework initializer.
2. JSP đơn giản không dùng taglib vẫn compile và trả HTTP response đúng.
3. JSP dùng Jakarta Tags/JSTL tương ứng phiên bản đang triển khai hoạt động.
4. JSP dùng custom tag, tag file và taglib do ứng dụng tự khai báo hoạt động.
5. Servlet/Filter/Listener được đăng ký bằng annotation vẫn được gọi theo mapping.
6. Framework khởi tạo thông qua ServletContainerInitializer vẫn hoạt động.
7. Các web-fragment cần thiết vẫn đóng góp metadata đúng quy tắc.
8. Session, authentication, authorization và các filter bảo mật không bị bỏ qua.
9. Static resource, JSP include/forward và error page hoạt động.
10. Các ứng dụng khác trong cùng Tomcat vẫn hoạt động nếu thay cấu hình cấp instance.

Đừng chỉ gọi trang root hoặc endpoint health trả về 200 nếu endpoint đó không chạm đến JSP hay framework extension mà scan đang ảnh hưởng. Cần một test **đúng đường metadata**.

### 11.2. JSP kiểm tra TLD

Với ứng dụng đã có Jakarta Tags tương thích, một JSP kiểm thử có thể gồm:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<html>
<body>
    <p>JSP compiled</p>
    <c:out value="TLD detected" />
</body>
</html>
~~~

Chỉ dùng URL này trong môi trường kiểm thử hoặc route được bảo vệ. Nếu thư viện Jakarta Tags chưa nằm trong WAR, test sẽ không chạy; khi đó phải dùng đúng tag library thật của ứng dụng. Tomcat cung cấp Jasper nhưng không tự cung cấp mọi taglib.

Nếu đổi tldSkip mà JSP báo taglib URI không thể giải quyết, xác định JAR chứa TLD và bỏ pattern đang chặn nó. Nếu vấn đề do dependency bị thiếu hoặc dùng sai namespace, sửa packaging trước khi kết luận scanner có lỗi.

### 11.3. Kiểm tra Servlet pluggability

Chọn một endpoint hoặc chức năng mà ứng dụng biết chắc được đăng ký qua ServletContainerInitializer hoặc web-fragment. Kiểm tra listener/filter hoặc servlet của framework thật sự được tạo và thực thi, đồng thời xem log startup về initializer.

Một ứng dụng có thể chạy một số URL tĩnh ngay cả khi framework initialization không hoàn chỉnh. Vì vậy, test cần bao phủ những mapping, security filter và lifecycle callback có phụ thuộc vào pluggability.

### 11.4. Kiểm tra khi reload và redeploy

Test cả lần khởi động mới lẫn khi Context được reload/redeploy theo chính sách vận hành. Không giả định cache scan còn lại của deployment cũ phản ánh kết quả deployment mới. Nếu sử dụng Context descriptor bên ngoài, xác minh đúng descriptor đang có hiệu lực thay vì file META-INF/context.xml trong WAR.

## 12. Phân tích những trường hợp lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần tìm |
|---|---|---|
| Log báo quét JAR không có TLD | Scanner kiểm tra các JAR không chứa metadata taglib | TldScanner logger và danh sách JAR thực tế |
| JSP không nhận ra taglib URI sau thay đổi | TLD cần thiết bị lọc, dependency thiếu hoặc URI sai phiên bản | JAR chứa TLD, tldSkip/tldScan, JSP compiler stack trace |
| Framework không tự đăng ký servlet/filter | Pluggability scan bỏ qua SCI, web-fragment hoặc class liên quan | META-INF/services, web-fragment, @HandlesTypes, log Context |
| Một số URL 404 sau khi tối ưu | Servlet mapping khởi tạo tự động bị thiếu | Mapping đã đăng ký và framework startup log |
| Filter bảo mật không chạy | Filter được cài qua initializer/fragment đã bị bỏ qua | Request security smoke test và log đăng ký filter |
| Startup chậm hơn sau tldSkip | Override danh sách skip mặc định, vô tình quét lại nhiều JAR | Danh sách filter hiệu lực, số JAR được scan trước/sau |
| Chỉ một WAR lỗi | Context-level JarScanner/JarScanFilter khác hoặc dependency riêng | Descriptor có hiệu lực và artifact của Context đó |
| Nhiều WAR cùng lỗi sau chỉnh catalina.properties | Thay danh sách instance-wide ảnh hưởng mọi Context | Diff cấu hình và log startup từng ứng dụng |
| JSP đầu tiên chậm nhưng deploy không chậm | JSP compile lần đầu, I/O hoặc JIT | Thời gian first-hit, log Jasper, CPU profile |
| Tomcat process còn sống nhưng Context không start | Exception trong initializer, listener hoặc metadata parsing | Stack trace đầu tiên trong localhost/catalina log |
| Scan không giảm dù đã đổi pattern | Tên JAR không khớp, sai file cấu hình hoặc config chưa nạp | Base name JAR, XML base, restart/redeploy và debug log |

### 12.1. Lỗi “The absolute uri ... cannot be resolved”

Ví dụ JSP compiler thông báo không giải quyết được URI taglib. Phải phân biệt:

- JSP dùng URI của thư viện tag cũ, còn artifact đã chuyển sang namespace/version khác.
- Thư viện Jakarta Tags/JSTL chưa được đóng gói trong WAR.
- TLD hiện diện nhưng đường khám phá đã bị loại do tldSkip hoặc cấu hình scan.
- TLD không tồn tại trong artifact hiện tại, dù có trong source cũ.
- Một Context descriptor bên ngoài đang ghi đè cấu hình JarScanner trong WAR.

Cách xử lý: kiểm tra taglib URI, liệt kê TLD trong artifact thật, xem pattern tldSkip/tldScan và log Jasper. Chỉ loại bỏ filter nếu bằng chứng cho thấy filter đang làm mất TLD; nếu dependency không tồn tại thì phải sửa WAR.

### 12.2. SCI hoặc listener không chạy

Khi một ServletContainerInitializer không được tìm thấy, ứng dụng có thể không có servlet mapping đúng nhưng Tomcat vẫn báo deploy thành công. Cần xác định:

1. JAR chứa META-INF/services của initializer có được đóng gói không?
2. Service interface đúng namespace javax hay jakarta theo Tomcat?
3. JAR có bị pluggabilitySkip không?
4. Một web-fragment/absolute-ordering có làm thay đổi cơ chế khám phá không?
5. Initializer có thực sự chạy và đăng ký các thành phần cần thiết không?
6. Một class do @HandlesTypes yêu cầu có bị bỏ scan hoặc lỗi nạp không?

Không kết luận mọi trường hợp SCI không chạy đều do JarScanFilter. Sai phiên bản framework, xung đột classloader hoặc lỗi khởi tạo cũng có thể gây cùng triệu chứng.

### 12.3. Chi phí chuyển từ startup sang request đầu

Nếu tối ưu chỉ làm deploy nhanh hơn nhưng khiến JSP hoặc framework thực hiện thêm discovery lúc request đầu, người dùng có thể thấy độ trễ lớn tại lần truy cập đầu. Đo startup và first-hit JSP cùng nhau; nếu chiến lược precompile hoặc warmup được dùng, phải tính cả chi phí đó vào thời gian sẵn sàng (readiness).

### 12.4. Không có cải thiện dù giảm số JAR

Giảm số JAR được TLD scan không đồng nghĩa giảm thời gian đáng kể nếu bottleneck nằm ở:

- Mở kết nối database khi khởi tạo framework.
- ApplicationContext thực hiện component scanning và tạo bean.
- Migration database, cache warmup hoặc tải dữ liệu ban đầu.
- Nhiều JSP được biên dịch trước và yêu cầu CPU lớn.
- Filesystem cache đã nóng, chi phí scan vốn rất thấp.
- Shared CPU quota hoặc I/O contention trong container.

Khi đó, tiếp tục đo profiler/JFR và startup log để tìm thành phần tốn thời gian thực sự; không mở rộng danh sách skip để săn tìm một mức tăng tốc chưa có căn cứ.

## 13. Tối ưu trong hệ thống nhiều ứng dụng hoặc container

Một Tomcat instance có thể chứa nhiều WAR và các JAR chung. Nếu đặt thay đổi ở conf/context.xml hoặc catalina.properties, hiệu ứng có thể lan sang nhiều Context. Một thư viện không chứa TLD trong ứng dụng Inventory có thể lại có vai trò pluggability trong ứng dụng khác.

Vì vậy:

- Ưu tiên cấu hình **theo Context** khi thử nghiệm và khi các ứng dụng có dependency khác nhau.
- Chỉ chuyển một pattern sang cấu hình instance-wide sau khi có kiểm kê và kiểm thử tất cả Context chịu ảnh hưởng.
- Ghi nhận phiên bản Tomcat và image digest của mỗi instance; danh sách mặc định có thể thay đổi khi nâng cấp.
- Với các instance độc lập, giữ cấu hình trong source quản lý hạ tầng để rollout/rollback có truy vết.
- Không dùng một file catalina.properties chung cho nhiều instance nếu chưa kiểm soát sự khác biệt artifact.

### 13.1. Container image và filesystem

Trong môi trường container, WAR và Tomcat library thường là các layer của image; thời gian scan có thể thay đổi tùy cache layer, filesystem overlay, số container khởi động đồng thời và hạn mức I/O. Vì vậy, so sánh một lần chạy local với một lần chạy trong Kubernetes không đủ để kết luận.

Hãy đo trên image, tài nguyên và topology gần production. Đối với pod startup/readiness, phân biệt Tomcat process đã lắng nghe Connector với Context đã khởi động và các JSP/framework endpoint cần thiết đã sẵn sàng.

### 13.2. Nhiều instance cùng khởi động

Một deployment đồng thời nhiều pod hoặc VM có thể tạo I/O contention trong khi scan. Nếu thời gian startup chậm chỉ khi mở rộng số node, cần đánh giá tài nguyên chia sẻ và rollout concurrency trước khi kết luận scanner là nguyên nhân.

Tối ưu JAR scan có thể giúp giảm số file cần mở, nhưng một canary khỏe khi khởi động đơn lẻ chưa chứng minh rollout hàng loạt sẽ có thời gian tương đương.

### 13.3. Nâng cấp Tomcat và danh sách mặc định

Danh sách JAR skip/scan mặc định đi kèm Tomcat có thể được cập nhật giữa các bản phát hành. Khi nâng cấp:

1. So sánh các property scan của bản Tomcat cũ và mới.
2. Giữ những thay đổi tổ chức đã đo được cùng lý do của chúng.
3. Loại bỏ workaround không còn cần thiết.
4. Rà soát lại JAR mới trong WAR, framework và classpath.
5. Chạy lại smoke test JSP và pluggability trước khi mở traffic.

Đừng copy nguyên danh sách skip cũ đè lên bản Tomcat mới mà không phân tích diff.

## 14. Tình huống thực hành: giảm thời gian deploy ứng dụng Inventory

Giả sử một ứng dụng Inventory chạy Tomcat 10.1, có trang JSP dùng Jakarta Tags và nhiều dependency business. Deploy log cho thấy giai đoạn deploy tương đối dài; TldScanner ghi nhiều JAR đã quét mà không có TLD.

**Điều kiện ban đầu:** Tomcat 10.1 và JDK tương thích, cùng WAR checksum, cùng instance staging; ứng dụng hiện hoạt động đầy đủ. Nhóm vận hành có thể can thiệp Context descriptor riêng của Inventory và phục hồi phiên bản trước nếu kiểm thử thất bại.

### Bước 1: Ghi baseline

Đo nhiều lần deploy và truy cập JSP đầu tiên. Lưu log cho từng lượt, thời gian deployment, thời gian JSP first-hit và lỗi/timeout. Đồng thời ghi phiên bản JDK, Tomcat, WAR checksum và cấu hình JVM. Không sử dụng số đo của một lần duy nhất.

### Bước 2: Phân loại JAR

Trong danh sách TLD scan, tìm thấy:

~~~text
inventory-math-1.4.jar       Không phát hiện TLD
inventory-json-2.2.jar       Không phát hiện TLD
jakarta-tags-impl-3.x.jar    Có TLD dùng bởi JSP
framework-web-6.x.jar       Có ServletContainerInitializer
~~~

Đây là dữ liệu **giả định để minh họa cách phân loại**, chưa phải kết quả đo trên bất kỳ hệ thống thật nào. Không suy từ tên JAR mà phải kiểm tra nội dung artifact. Giả định thêm rằng các class của inventory-math và inventory-json không cần được tìm bởi @HandlesTypes trong ứng dụng.

### Bước 3: Thử chỉ bỏ TLD scan

Đầu tiên chọn tldSkip cho inventory-math và inventory-json, còn pluggability vẫn giữ nguyên. Cập nhật đúng Context descriptor có hiệu lực, bảo đảm chính sách skip mặc định không bị mất ngoài ý muốn. Deploy lại trong staging.

Nếu JSP dùng Jakarta Tags vẫn compile, framework vẫn khởi tạo và số JAR TLD scan giảm, ghi lại thời gian deploy/JSP so với baseline. Nếu không có cải thiện có ý nghĩa, không cần mở rộng thay đổi.

### Bước 4: Xác minh pluggability độc lập

Sau khi kiểm tra web-fragment, SCI, @HandlesTypes và test framework, nếu hai library giả định không cần loại scan này, có thể thử thêm pluggabilitySkip ở một lượt thí nghiệm khác. Rồi đo và chạy lại toàn bộ test.

Không bỏ pluggabilityScan của framework-web chỉ vì framework-web không có TLD. Tối ưu nhầm có thể làm framework không đăng ký Servlet/Filter nhưng trang JSP tĩnh vẫn hoạt động.

### Bước 5: Đặt điều kiện chấp nhận

Thay đổi chỉ được coi là đạt khi:

- Không có lỗi TLD resolution hay JSP compiler mới.
- ServletContainerInitializer, listener/filter và endpoint framework hoạt động.
- Chỉ số deploy hoặc first-hit được cải thiện có thể lặp lại qua nhiều lượt.
- Không có tăng đáng kể CPU/memory/GC, error hoặc timeout.
- Quy trình rollback đã được thử.

Nếu tốc độ chỉ tăng trong mức nhiễu, có thể chọn giữ cấu hình mặc định để giảm chi phí vận hành. Không có yêu cầu phải dùng mọi tùy chọn tối ưu của Tomcat.

## 15. Rollout và rollback trong production

Một thay đổi scan có thể ảnh hưởng việc ứng dụng khởi tạo; đây là thay đổi runtime behavior cần được triển khai như cấu hình ứng dụng bình thường.

1. Chuẩn bị một bản Context descriptor hoặc cấu hình scan đã được version hóa.
2. Lưu bản cấu hình hiện tại và bản WAR đã kiểm thử.
3. Thử trên staging với artifact production tương đương.
4. Chạy bộ smoke test JSP, taglib, SCI, listener/filter và authentication.
5. Triển khai canary trên một instance/pod khi kiến trúc cho phép.
6. Đo deployment, first-hit JSP, readiness, lỗi và latency sau release.
7. Mở rộng dần nếu đạt điều kiện chấp nhận.
8. Nếu lỗi, hoàn nguyên cấu hình scan và thực hiện redeploy/restart theo cơ chế nạp cấu hình của hệ thống.

Với thay đổi trong conf/catalina.properties ở cấp instance, thường cần khởi động lại Tomcat để cấu hình mặc định mới có hiệu lực. Với Context descriptor bên ngoài, thay đổi có thể kích hoạt redeploy khi autoDeploy bật, tùy hành vi Host và tài nguyên deploy. Cần đánh giá ảnh hưởng tới session, request đang xử lý và các Context khác.

Không chỉnh tay nhiều tập tin configuration trên một node đang phục vụ traffic rồi thử đi thử lại. Dùng bản cấu hình có thể tái lập và theo dõi deployment ID giúp xác định đúng nguyên nhân.

## 16. Checklist kiểm chứng tối ưu JAR/TLD scan

- [ ] Đã xác nhận đúng CATALINA_BASE, Host, Context và phiên bản Tomcat/JDK.
- [ ] Đã phân biệt TLD scan với Servlet pluggability/annotation processing.
- [ ] Đã ghi baseline deploy, JSP first-hit và tình trạng lỗi trước khi sửa.
- [ ] Đã bật logging chẩn đoán có thời hạn và có thể tắt lại.
- [ ] Đã xác định JAR được quét theo đúng artifact đang chạy.
- [ ] Từng JAR định skip TLD đã được kiểm tra không có TLD cần dùng.
- [ ] Từng JAR định skip pluggability đã được kiểm tra SCI, fragment, @HandlesTypes và phụ thuộc framework.
- [ ] Đã giữ đúng danh sách skip mặc định khi thêm policy mới.
- [ ] Đã xác minh tldScan/pluggabilityScan cho JAR cần khám phá bắt buộc.
- [ ] Đã xác minh đúng Context descriptor có hiệu lực.
- [ ] Không thay đổi đồng thời JDK, framework, Tomcat và WAR trong cùng phép thử.
- [ ] JSP, taglib URI, custom tag và tag file được kiểm tra thực tế.
- [ ] SCI, listener, servlet, filter, session và security behavior được smoke test.
- [ ] Các Context khác được kiểm thử nếu thay đổi có phạm vi instance-wide.
- [ ] Thời gian deploy/first-hit được đo nhiều lần trong cùng điều kiện.
- [ ] Đã so sánh CPU, I/O, heap, GC, error rate và readiness.
- [ ] Có canary, nhật ký cấu hình, điều kiện chấp nhận và rollback.
- [ ] Không còn diagnostic logging dư thừa trong production.

## 17. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - The Jar Scanner Component](https://tomcat.apache.org/tomcat-10.1-doc/config/jar-scanner.html): thuộc tính và phạm vi của StandardJarScanner.
- [Apache Tomcat 10.1 - The Jar Scan Filter Component](https://tomcat.apache.org/tomcat-10.1-doc/config/jar-scan-filter.html): tldSkip, tldScan, pluggabilitySkip, pluggabilityScan và chính sách filter.
- [Apache Tomcat 10.1 - Jasper 2 JSP Engine How-To](https://tomcat.apache.org/tomcat-10.1-doc/jasper-howto.html): xử lý và cấu hình JSP/Jasper.
- [Apache Tomcat 10.1 - The Context Container](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context XML, cấu hình component và thứ tự ưu tiên descriptor.
- [Apache Tomcat 10.1 - Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): phạm vi WEB-INF/lib và classpath Common.
- [Apache Tomcat 10.1 - Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, cấu hình logger và log runtime.
- [Jakarta Server Pages 3.1 Specification](https://jakarta.ee/specifications/pages/3.1/): TLD, taglib URI và quy tắc JSP.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): web-fragment, ServletContainerInitializer, annotation và cơ chế pluggability.

Các ví dụ được định hướng theo Tomcat 10.1/Jakarta Servlet 6.0 và Jakarta Pages 3.1. Các nhánh Tomcat khác có thể dùng namespace, version JSP hoặc cấu hình scan khác. Trước khi triển khai, đối chiếu tài liệu đúng nhánh Tomcat, file cấu hình thật và nội dung artifact đang phát hành.

JarScanner và TldScanner giúp Tomcat/Jasper khám phá metadata cần thiết cho JSP và quá trình khởi tạo web application. Khi ứng dụng có nhiều thư viện, giới hạn scan có chọn lọc có thể giảm chi phí khởi động, nhưng skip sai có thể làm mất taglib hoặc ngăn framework đăng ký thành phần. Cách tối ưu đáng tin cậy là **quan sát JAR được quét, phân loại metadata, thay đổi một yếu tố mỗi lần, kiểm thử đúng chức năng và đo lặp lại bằng số liệu thực tế**. Kết quả tốt phải vừa giảm chi phí có thể đo được vừa giữ nguyên hành vi ứng dụng.
