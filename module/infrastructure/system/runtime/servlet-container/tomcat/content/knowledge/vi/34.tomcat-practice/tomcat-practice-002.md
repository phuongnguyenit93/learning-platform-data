# Đóng gói và triển khai ứng dụng Servlet tối thiểu

Một ứng dụng Servlet chỉ có thể chạy khi được đặt trong một servlet container tương thích. Apache Tomcat đảm nhiệm việc nhận HTTP request, tìm Servlet theo URL mapping, quản lý vòng đời Servlet và trả HTTP response. Để kiểm chứng luồng này, ta sẽ tạo một ứng dụng Java nhỏ, đóng gói thành tệp WAR rồi triển khai lên Tomcat.

Bài thực hành đi theo một quy trình hoàn chỉnh: chuẩn bị dự án Maven, khai báo Servlet API đúng phiên bản, viết Servlet và trang HTML, build WAR, triển khai, gửi request kiểm tra, đọc log và gỡ ứng dụng. Ví dụ chọn Tomcat 10.1 cùng Jakarta Servlet 6.0. Đây là tổ hợp phù hợp để học cách triển khai ứng dụng Servlet hiện đại trên Tomcat.

## 1. Mục tiêu và môi trường thực hành

Sau khi hoàn thành, bạn có thể:

- Giải thích vai trò của WAR và servlet container trong quá trình triển khai ứng dụng Java web.
- Tạo Servlet bằng annotation @WebServlet và xử lý HTTP GET.
- Khai báo Servlet API là dependency do container cung cấp.
- Đóng gói dự án Maven thành WAR và kiểm tra nội dung artifact.
- Triển khai WAR vào Tomcat, xác định context path và kiểm tra endpoint.
- Tìm lỗi triển khai thông qua log và trạng thái HTTP.

Môi trường được dùng trong bài:

| Thành phần | Lựa chọn |
|---|---|
| JDK | JDK 11 trở lên |
| Build tool | Apache Maven 3.8 trở lên |
| Servlet container | Apache Tomcat 10.1.x |
| Servlet API | Jakarta Servlet 6.0 |
| Artifact | WAR |
| HTTP endpoint | /hello |

Tomcat 10.1 yêu cầu Java 11 trở lên và triển khai Jakarta Servlet 6.0. Bạn cần kiểm tra phiên bản JDK và Tomcat thực tế trước khi bắt đầu:

~~~bash
java -version
mvn -version
$CATALINA_HOME/bin/catalina.sh version
~~~

Trên Windows, lệnh kiểm tra Tomcat là:

~~~powershell
& "$env:CATALINA_HOME\bin\catalina.bat" version
~~~

Các ví dụ Linux/macOS dùng catalina.sh; Windows dùng catalina.bat. Hãy đặt biến CATALINA_HOME trỏ đến thư mục cài đặt Tomcat. Nếu đang dùng một CATALINA_BASE riêng, các thư mục cấu hình, ứng dụng và log của instance nằm dưới CATALINA_BASE.

**Chú ý tương thích API:** Tomcat 9 sử dụng Servlet API thuộc namespace javax.servlet; Tomcat 10 trở lên chuyển sang namespace jakarta.servlet. Không thể lấy ứng dụng biên dịch với jakarta.servlet rồi triển khai trực tiếp lên Tomcat 9. Nếu dự án bắt buộc dùng Tomcat 9, cần dùng javax.servlet:javax.servlet-api:4.0.1 và đổi import trong mã nguồn sang javax.servlet.*. Không trộn hai namespace trong cùng một ứng dụng.

## 2. Tạo cấu trúc dự án Maven

Tạo thư mục dự án tên minimal-servlet với cấu trúc:

~~~text
minimal-servlet/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── vn/
        │       └── example/
        │           └── HelloServlet.java
        └── webapp/
            └── index.html
~~~

Maven dùng src/main/java cho mã nguồn Java và src/main/webapp cho nội dung web. Khi build với packaging là war, Maven tập hợp các thành phần này thành một web application archive có cấu trúc mà Tomcat hiểu được.

Tạo file pom.xml:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>minimal-servlet</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>11</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <finalName>minimal-servlet</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>11</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Một số cấu hình cần hiểu rõ:

- packaging=war yêu cầu Maven tạo web application archive thay vì JAR thông thường.
- jakarta.servlet-api cung cấp các kiểu dữ liệu như HttpServlet, HttpServletRequest và HttpServletResponse để biên dịch mã nguồn.
- scope=provided cho biết dependency này có sẵn trong môi trường chạy. Tomcat cung cấp Servlet API, vì vậy ứng dụng không nên đóng gói một bản Servlet API riêng trong WEB-INF/lib.
- maven.compiler.release=11 giới hạn bytecode và API Java được phép sử dụng ở mức Java 11.
- failOnMissingWebXml=false cho phép dự án không có web.xml vì Servlet sẽ được khai báo bằng annotation.

Tên file WAR được cố định thành minimal-servlet.war qua finalName. Khi triển khai file này vào thư mục webapps, Tomcat thường dùng tên file làm context path, tức ứng dụng có địa chỉ bắt đầu bằng /minimal-servlet.

## 3. Viết Servlet xử lý HTTP GET

Tạo file src/main/java/vn/example/HelloServlet.java:

~~~java
package vn.example;

import java.io.IOException;
import java.io.PrintWriter;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet(name = "HelloServlet", urlPatterns = "/hello")
public class HelloServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain;charset=UTF-8");

        String name = request.getParameter("name");
        if (name == null || name.isBlank()) {
            name = "Tomcat";
        }

        PrintWriter writer = response.getWriter();
        writer.println("Hello, " + name + "!");
        writer.println("Servlet container: Apache Tomcat");
    }
}
~~~

Lớp HelloServlet kế thừa HttpServlet. Annotation @WebServlet đăng ký Servlet với container và ánh xạ URL /hello trong phạm vi ứng dụng. Khi request GET đến URL này, Tomcat gọi phương thức doGet().

Phương thức nhận hai đối tượng do container tạo và truyền vào:

- HttpServletRequest chứa thông tin request như tham số, header, method và URI.
- HttpServletResponse cho phép thiết lập status, header, content type và nội dung trả về.

Ứng dụng đọc tham số name; nếu không có thì dùng giá trị mặc định. Response đặt content type là text/plain và charset UTF-8 trước khi lấy writer để ghi nội dung.

Servlet instance thường được container tạo và phục vụ nhiều request. Các request đồng thời có thể đi vào cùng một instance thông qua các luồng khác nhau. Vì vậy, không lưu dữ liệu riêng của request vào field có thể thay đổi trong Servlet. Hãy giữ dữ liệu request trong biến cục bộ hoặc một phạm vi lưu trữ có quản lý vòng đời phù hợp.

## 4. Tạo trang web để gọi Servlet

Tạo file src/main/webapp/index.html:

~~~html
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Ứng dụng Servlet tối thiểu</title>
</head>
<body>
    <h1>Ứng dụng Servlet tối thiểu</h1>
    <p>Tomcat đang phục vụ nội dung tĩnh của ứng dụng.</p>
    <p><a href="hello?name=Servlet">Gọi HelloServlet</a></p>
</body>
</html>
~~~

Khi người dùng mở trang chủ của ứng dụng, Tomcat trả về nội dung tĩnh index.html. Đường dẫn tương đối hello?name=Servlet được trình duyệt phân giải bên trong context path hiện tại và gọi Servlet.

Ứng dụng này dùng annotation để khai báo mapping nên không cần tự tạo web.xml. Trong dự án lớn, bạn có thể dùng deployment descriptor để khai báo Servlet, filter, listener, security constraint hoặc cấu hình khác. Khi chuyển một mapping từ annotation sang web.xml, hãy kiểm tra để không tạo cấu hình trùng lặp hoặc xung đột.

## 5. Build và kiểm tra WAR

Mở terminal tại thư mục gốc minimal-servlet, chạy:

~~~bash
mvn clean package
~~~

Nếu build thành công, Maven tạo:

~~~text
target/
└── minimal-servlet.war
~~~

Kiểm tra cấu trúc WAR:

~~~bash
jar tf target/minimal-servlet.war
~~~

Trong danh sách kết quả, cần thấy các thành phần tương tự:

~~~text
index.html
WEB-INF/classes/vn/example/HelloServlet.class
~~~

Vì dự án này không khai báo web.xml, WAR có thể không chứa WEB-INF/web.xml. Servlet API hiện đại hỗ trợ annotation scanning nên Tomcat vẫn nhận diện mapping @WebServlet. Nếu một dự án cần deployment descriptor, hãy tạo file src/main/webapp/WEB-INF/web.xml và quản lý mapping trong đó theo cấu hình của dự án.

Kiểm tra các điểm sau trước khi triển khai:

1. File WAR tồn tại và có kích thước lớn hơn 0.
2. File HelloServlet.class nằm đúng package trong WEB-INF/classes.
3. File index.html nằm ở thư mục gốc của WAR.
4. Servlet API không bị đóng gói như một thư viện ứng dụng trong WEB-INF/lib.
5. Build không có lỗi biên dịch hoặc cảnh báo tương thích API cần xử lý.

Nếu cần kiểm tra checksum để lưu dấu artifact, dùng:

~~~bash
sha256sum target/minimal-servlet.war
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\target\minimal-servlet.war"
~~~

Checksum giúp xác định chính xác file WAR đã triển khai. Nếu hai môi trường được cho là dùng cùng một bản build, checksum là một trong các bằng chứng đơn giản để đối chiếu.

## 6. Triển khai ứng dụng lên Tomcat

### 6.1. Triển khai bằng thư mục webapps

Đây là cách triển khai đơn giản phù hợp với môi trường thực hành. Tomcat theo dõi thư mục ứng dụng của Host, thường là webapps. Khi đặt WAR vào thư mục này, Tomcat có thể tự triển khai ứng dụng theo cấu hình Host.

Trước tiên, xác định đúng instance Tomcat. Nếu không cấu hình CATALINA_BASE, Tomcat thường dùng CATALINA_HOME làm base mặc định. Nếu đã thiết lập CATALINA_BASE riêng, hãy đặt WAR vào webapps của base đó.

Một CATALINA_BASE riêng phải được khởi tạo với cấu hình Tomcat hợp lệ, đặc biệt là thư mục conf và server.xml. Không trỏ biến này đến một thư mục trống rồi kỳ vọng Tomcat tự lấy toàn bộ cấu hình từ CATALINA_HOME.

Ví dụ trên Linux/macOS:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-10.1
# Nếu dùng base riêng, đặt CATALINA_BASE trước khi chạy các lệnh.
# export CATALINA_BASE=/opt/tomcat-instances/lab

"$CATALINA_HOME/bin/catalina.sh" configtest

if [ -n "${CATALINA_BASE:-}" ]; then
    WEBAPPS_DIR="$CATALINA_BASE/webapps"
else
    WEBAPPS_DIR="$CATALINA_HOME/webapps"
fi

mkdir -p "$WEBAPPS_DIR"
cp target/minimal-servlet.war "$WEBAPPS_DIR/minimal-servlet.war"

"$CATALINA_HOME/bin/catalina.sh" run
~~~

Lệnh configtest kiểm tra khả năng đọc cấu hình trước khi khởi động. Lệnh run chạy Tomcat ở foreground, giúp bạn quan sát log trực tiếp trong terminal. Mở một terminal khác để gửi request kiểm tra. Dùng Ctrl+C ở terminal đang chạy Tomcat để dừng instance trong môi trường thực hành.

Trên Windows PowerShell, có thể triển khai bằng:

~~~powershell
$webapps = if ($env:CATALINA_BASE) {
    Join-Path $env:CATALINA_BASE "webapps"
} else {
    Join-Path $env:CATALINA_HOME "webapps"
}

New-Item -ItemType Directory -Force -Path $webapps | Out-Null
Copy-Item -LiteralPath ".\target\minimal-servlet.war" -Destination (Join-Path $webapps "minimal-servlet.war")

& "$env:CATALINA_HOME\bin\catalina.bat" configtest
& "$env:CATALINA_HOME\bin\catalina.bat" run
~~~

Nếu đang chạy Tomcat như một Windows Service, việc khởi động và dừng service phụ thuộc cách cài đặt. Hãy triển khai WAR vào đúng CATALINA_BASE của service và xem log của instance đó.

Với cấu hình mặc định, Tomcat có thể tự bung WAR thành thư mục webapps/minimal-servlet. Thuộc tính unpackWARs trong cấu hình Host quyết định việc bung WAR; autoDeploy ảnh hưởng đến việc phát hiện và triển khai ứng dụng khi Tomcat đang chạy. Hành vi thực tế phụ thuộc cấu hình của instance.

### 6.2. Xác định context path

Context path thường được lấy từ tên WAR:

| Tên artifact | Context path | URL trang chủ |
|---|---|---|
| minimal-servlet.war | /minimal-servlet | /minimal-servlet/ |
| ROOT.war | / | / |
| customer-portal.war | /customer-portal | /customer-portal/ |

Với WAR hiện tại, URL đầy đủ trong môi trường cục bộ mặc định là:

~~~text
http://localhost:8080/minimal-servlet/
http://localhost:8080/minimal-servlet/hello
~~~

Nếu Tomcat dùng cổng khác, thay 8080 bằng cổng Connector thực tế. Nếu ứng dụng được triển khai dưới một context path tùy chỉnh qua Context descriptor, hãy dùng context path đã cấu hình thay vì suy ra từ tên WAR.

### 6.3. Triển khai qua Tomcat Manager

Tomcat Manager có thể triển khai WAR từ giao diện web hoặc qua endpoint quản trị. Đây là lựa chọn tiện lợi cho môi trường phát triển và kiểm thử có kiểm soát.

Trước khi dùng Manager, cần cấu hình tài khoản và role phù hợp trong conf/tomcat-users.xml của đúng Tomcat instance. Chỉ cấp role cần thiết cho thao tác; không dùng tài khoản quản trị toàn quyền cho ứng dụng thông thường. Manager không nên được mở công khai ra Internet. Hãy giới hạn địa chỉ truy cập, dùng HTTPS khi truy cập qua mạng và bảo vệ thông tin đăng nhập.

Trong môi trường tự động hóa, có thể dùng giao diện script của Manager với tài khoản có quyền manager-script. Không ghi username/password vào mã nguồn hoặc log CI; sử dụng secret store của pipeline. Nếu chính sách môi trường không cho phép Manager, triển khai qua quy trình phát hành hoặc thư mục ứng dụng được quản lý.

## 7. Kiểm tra ứng dụng sau triển khai

Gửi request đến trang chủ:

~~~bash
curl -i http://localhost:8080/minimal-servlet/
~~~

Kết quả mong đợi là HTTP 200 và nội dung HTML có tiêu đề “Ứng dụng Servlet tối thiểu”. Tiếp theo gọi Servlet:

~~~bash
curl -i "http://localhost:8080/minimal-servlet/hello"
~~~

Response dự kiến:

~~~text
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Hello, Tomcat!
Servlet container: Apache Tomcat
~~~

Thử truyền query parameter:

~~~bash
curl -i "http://localhost:8080/minimal-servlet/hello?name=Lan"
~~~

Nội dung dự kiến:

~~~text
Hello, Lan!
Servlet container: Apache Tomcat
~~~

Có thể kiểm tra trực tiếp trên trình duyệt bằng cách mở trang chủ rồi nhấn liên kết gọi Servlet. Nếu trang chủ hoạt động nhưng endpoint /hello trả 404, cần kiểm tra mapping annotation và log triển khai. Nếu cả hai URL đều trả 404, hãy kiểm tra context path, tên WAR và đúng Tomcat instance.

Không chỉ dựa vào HTTP 200 để kết luận ứng dụng đã sẵn sàng cho production. Bài thực hành này chỉ xác minh một luồng HTTP GET cơ bản. Ứng dụng thực tế còn cần kiểm tra dữ liệu, session, xác thực, phân quyền, TLS, kết nối dịch vụ và hành vi dưới tải.

## 8. Hiểu luồng xử lý và vòng đời Servlet

Khi request đến Tomcat, luồng xử lý ở mức khái quát như sau:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Connector
    participant H as Host / Context
    participant S as HelloServlet
    C->>T: HTTP GET /minimal-servlet/hello
    T->>H: Chuyển request vào web application
    H->>S: Tìm Servlet mapping /hello
    S->>S: doGet(request, response)
    S-->>H: Ghi nội dung response
    H-->>T: Hoàn tất response
    T-->>C: HTTP 200 + response body
~~~

Servlet container quản lý vòng đời của Servlet:

1. **Load và instantiate:** container nạp lớp Servlet và tạo instance khi cần theo cấu hình tải lớp.
2. **Khởi tạo:** container gọi init() một lần cho instance trước khi phục vụ request.
3. **Phục vụ request:** container gọi service(); với HttpServlet, phương thức này phân phối theo HTTP method đến doGet(), doPost() và các phương thức tương ứng.
4. **Hủy:** khi ứng dụng bị undeploy hoặc container dừng, container gọi destroy() để Servlet giải phóng tài nguyên.

Trong ví dụ, ta chỉ override doGet(); các bước quản lý instance vẫn do Tomcat thực hiện. Không tự tạo thread để xử lý request nếu chưa có yêu cầu rõ ràng và cơ chế quản lý vòng đời phù hợp. Không đóng tài nguyên do container quản lý. Với kết nối database hoặc tài nguyên dùng chung, hãy sử dụng cơ chế pool/JNDI thích hợp và giải phóng tài nguyên mượn theo đúng hợp đồng.

## 9. Đọc log khi triển khai gặp lỗi

Khi WAR được triển khai, Tomcat ghi thông tin khởi động và triển khai vào log. Vị trí log thường nằm trong:

~~~text
$CATALINA_BASE/logs/
~~~

Các file thường gặp gồm catalina.out trên môi trường Unix nếu cấu hình khởi chạy ghi stdout/stderr vào file, các file log theo ngày và log ứng dụng. Tên file cụ thể phụ thuộc logging configuration và cách chạy Tomcat.

Khi điều tra, hãy xem log của đúng instance và đúng khoảng thời gian:

- Log khởi động để xác nhận Tomcat dùng đúng JDK, cổng và cấu hình.
- Log Host/Context để biết WAR có được phát hiện và triển khai thành công không.
- Log ứng dụng để tìm exception phát sinh trong quá trình khởi tạo hoặc xử lý request.
- Access log nếu được bật để xác nhận request đã đến Tomcat, URL và HTTP status.

Bảng sau tổng hợp các lỗi thường gặp:

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| HTTP 404 ở mọi URL của ứng dụng | WAR chưa được triển khai, sai tên/context path hoặc đang gọi nhầm instance | Kiểm tra thư mục webapps, log triển khai, cổng và CATALINA_BASE |
| Trang chủ 200 nhưng /hello là 404 | Sai urlPatterns, annotation không được phát hiện hoặc class không nằm trong WAR | Kiểm tra @WebServlet, cấu trúc WEB-INF/classes và log khởi tạo |
| HTTP 500 | Exception trong Servlet hoặc lỗi khởi tạo ứng dụng | Đọc stack trace trong log tại thời điểm request |
| NoClassDefFoundError: jakarta/servlet/... | Ứng dụng được triển khai trên container không cung cấp Jakarta Servlet API tương ứng hoặc cấu hình classloader sai | Kiểm tra phiên bản Tomcat và namespace API |
| ClassNotFoundException: javax.servlet... | Ứng dụng dùng API javax.servlet nhưng runtime không tương thích hoặc dependency thiếu khi biên dịch | Kiểm tra mục tiêu Tomcat 9 hay Tomcat 10+ và dependency |
| UnsupportedClassVersionError | Bytecode được biên dịch bằng Java mới hơn JRE đang chạy Tomcat | Đối chiếu maven.compiler.release và java -version của tiến trình Tomcat |
| Tomcat không khởi động | Cổng đã được sử dụng, cấu hình XML sai, thiếu quyền hoặc JDK không phù hợp | Chạy configtest, kiểm tra log và quyền thư mục |
| WAR không được bung hoặc triển khai | Quyền ghi, dung lượng, WAR hỏng hoặc cấu hình Host | Kiểm tra checksum, quyền webapps, log triển khai và unpackWARs |

Một lỗi quan trọng là chạy Maven bằng một JDK nhưng Tomcat service lại chạy bằng JDK khác. Lệnh java -version trong terminal chỉ phản ánh Java trên PATH của terminal đó. Để xác định Java mà Tomcat thực sự dùng, kiểm tra startup log, thông tin tiến trình hoặc lệnh version chạy trong đúng môi trường service/container.

## 10. Cập nhật ứng dụng và rollback

Khi sửa Servlet, hãy build lại WAR và lưu checksum của artifact mới. Trong môi trường thực hành, có thể dừng Tomcat, thay WAR rồi khởi động lại để bảo đảm quá trình triển khai rõ ràng:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" stop
cp target/minimal-servlet.war "$CATALINA_HOME/webapps/minimal-servlet.war"
"$CATALINA_HOME/bin/catalina.sh" start
~~~

Ví dụ trên giả định CATALINA_BASE mặc định trùng với CATALINA_HOME. Nếu dùng base riêng, thay đường dẫn đích bằng $CATALINA_BASE/webapps. Với môi trường đang chạy thật, cần theo quy trình phát hành của hệ thống để tránh thay file trong lúc request đang được xử lý hoặc làm mất dữ liệu cần giữ.

Trước khi thay artifact, lưu lại WAR hiện tại và checksum. Nếu bản mới gây lỗi, dừng hoặc undeploy bản mới theo quy trình, khôi phục WAR đã lưu, triển khai lại và xác minh endpoint. Mỗi bản phát hành nên có version hoặc build identifier để log, manifest và artifact có thể liên hệ với nhau.

Không chỉnh trực tiếp file class trong thư mục đã bung WAR để sửa lỗi. Thay đổi như vậy không được quản lý cùng artifact, có thể bị ghi đè khi redeploy và khiến môi trường không thể tái tạo. Hãy sửa mã nguồn, build lại WAR và phát hành artifact mới.

## 11. Gỡ ứng dụng sau thực hành

Dừng Tomcat nếu instance chỉ dùng cho bài lab. Nếu Tomcat còn phục vụ ứng dụng khác, chỉ undeploy ứng dụng minimal-servlet theo quy trình phù hợp.

Với môi trường thực hành dùng thư mục webapps, có thể dừng Tomcat rồi xóa WAR và thư mục đã bung:

~~~bash
rm -f "$CATALINA_HOME/webapps/minimal-servlet.war"
rm -rf "$CATALINA_HOME/webapps/minimal-servlet"
~~~

Nếu dùng CATALINA_BASE riêng, thay đường dẫn bằng thư mục webapps của base đó. Chỉ xóa đúng ứng dụng của bài thực hành; không xóa toàn bộ thư mục webapps hoặc thư mục dữ liệu của instance đang dùng chung.

## 12. Bài tập mở rộng và tiêu chí hoàn thành

Sau khi hoàn thành luồng GET cơ bản, có thể mở rộng bài thực hành theo các hướng:

- Thêm doPost() để nhận dữ liệu form và kiểm tra cách Servlet xử lý HTTP method.
- Thêm một Servlet thứ hai với URL mapping khác để quan sát cách Tomcat định tuyến request.
- Thêm filter ghi thời gian xử lý request và correlation ID.
- Khai báo một listener để quan sát sự kiện khởi tạo và hủy web application.
- Tạo một bản WAR mới, lưu checksum, triển khai và thực hiện rollback để kiểm chứng quy trình phát hành.
- Thử triển khai cùng ứng dụng trên Tomcat 9 sau khi chuyển API sang javax.servlet, rồi so sánh khác biệt với Tomcat 10.1.

Checklist hoàn thành:

- [ ] JDK, Maven và Tomcat đã được xác định phiên bản.
- [ ] Dự án Maven khai báo packaging=war và Servlet API đúng namespace.
- [ ] Servlet HelloServlet biên dịch thành công và có mapping /hello.
- [ ] WAR chứa trang HTML và lớp Servlet trong đúng cấu trúc.
- [ ] Servlet API được khai báo với scope provided.
- [ ] Tomcat triển khai WAR thành context path dự kiến.
- [ ] Request đến trang chủ và endpoint Servlet trả kết quả mong đợi.
- [ ] Đã biết cách đọc log, nhận diện các lỗi 404, 500 và lỗi tương thích Java/API.
- [ ] Đã biết cách thay artifact, xác minh phiên bản và rollback trong môi trường thực hành.

Qua bài thực hành này, bạn đã đi hết vòng đời cơ bản của một ứng dụng Servlet: viết mã nguồn, khai báo API, đóng gói WAR, triển khai lên Tomcat, nhận HTTP request và trả response. Đây là nền tảng để tiếp tục học cấu hình Context, Filter, Listener, session, JNDI, bảo mật và vận hành ứng dụng Tomcat trong môi trường production.

