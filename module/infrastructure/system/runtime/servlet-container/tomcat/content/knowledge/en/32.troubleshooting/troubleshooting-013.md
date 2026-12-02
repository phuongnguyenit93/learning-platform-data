# Lỗi classloader và xung đột thư viện trong Apache Tomcat

Khi một ứng dụng Java chạy trên máy phát triển nhưng lỗi sau khi triển khai lên Apache Tomcat, nguyên nhân thường nằm ở khác biệt classpath, phiên bản thư viện hoặc cách các classloader nhìn thấy lớp. Những lỗi như `ClassNotFoundException`, `NoSuchMethodError`, `ClassCastException` hay `LinkageError` có thể xuất hiện dù file JAR vẫn nằm trong thư mục triển khai.

Bài học này trình bày cách Tomcat nạp lớp cho từng web application, cách nhận diện xung đột thư viện và quy trình tìm đúng JAR đang được JVM sử dụng. Các ví dụ áp dụng cho ứng dụng Java đóng gói WAR; khi thực hành, cần đối chiếu phiên bản Tomcat, JDK và Servlet API thực tế của hệ thống.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích được class identity và phạm vi nhìn thấy lớp giữa các classloader của Tomcat.
- Phân biệt các lỗi thiếu lớp, sai phiên bản API và nạp trùng cùng một lớp.
- Xác định JAR và classloader đã cung cấp một lớp tại runtime.
- Kiểm tra dependency tree, tìm lớp trùng trong nhiều JAR và sửa phạm vi dependency.
- Xử lý lỗi sau redeploy do classloader leak hoặc cache triển khai cũ.

## 1. Vì sao classloader có thể gây lỗi trên Tomcat?

JVM không xác định một lớp chỉ bằng tên đầy đủ của nó. Danh tính của một lớp được xác định bởi **tên lớp và classloader đã định nghĩa lớp đó**. Vì vậy, hai lớp cùng tên `com.example.User` nhưng được hai classloader khác nhau nạp lên vẫn là hai kiểu dữ liệu khác nhau. Một đối tượng thuộc kiểu thứ nhất không thể ép kiểu trực tiếp sang kiểu thứ hai.

Tomcat dùng nhiều classloader để cô lập mã của container và từng ứng dụng web. Mỗi web application thường có classloader riêng. Cách tổ chức này cho phép hai ứng dụng sử dụng các phiên bản thư viện khác nhau mà không nhất thiết ảnh hưởng lẫn nhau. Tuy nhiên, nếu cùng một thư viện lại xuất hiện ở nhiều tầng, hoặc một đối tượng đi qua ranh giới classloader với các kiểu dữ liệu không thống nhất, ứng dụng có thể gặp lỗi liên kết khi chạy.

### 1.1. Các tầng classloader thường gặp

Ở mức khái quát, có thể hình dung quan hệ nạp lớp như sau:

```mermaid
flowchart TD
    B[Bootstrap ClassLoader]
    S[System ClassLoader]
    C[Common ClassLoader]
    W1[Webapp ClassLoader: ứng dụng A]
    W2[Webapp ClassLoader: ứng dụng B]
    B --> S --> C
    C --> W1
    C --> W2
```

- **Bootstrap ClassLoader** nạp các lớp nền tảng của JVM.
- **System ClassLoader** nạp các lớp trên system classpath của tiến trình Tomcat.
- **Common ClassLoader** cung cấp các thư viện dùng chung của Tomcat và là cha của classloader ứng dụng trong cấu hình thông thường. Các thư viện trong vùng `lib` của Tomcat thường được đưa vào tầng này.
- **Webapp ClassLoader** nạp lớp riêng của từng ứng dụng từ `WEB-INF/classes` và các JAR trong `WEB-INF/lib`.

Tomcat có thể cấu hình thêm server loader hoặc shared loader trong `conf/catalina.properties`. Khi các loader tùy chọn này được cấu hình, sơ đồ thực tế có thể khác. Hãy kiểm tra cấu hình của chính instance đang chạy trước khi kết luận một JAR thuộc tầng nào.

### 1.2. Quy tắc delegation của Webapp ClassLoader

Webapp ClassLoader của Tomcat mặc định có hành vi ưu tiên lớp trong web application đối với phần lớn lớp ứng dụng. Trước khi tự nạp lớp, nó vẫn phải ủy quyền cho các lớp nền tảng và API thuộc container theo quy tắc của Tomcat. Điều này giúp ứng dụng không thay thế tùy tiện các API mà container cung cấp, chẳng hạn Servlet API.

Có thể thay đổi thứ tự delegation bằng thuộc tính `delegate` của phần tử `Loader` trong cấu hình Context. Ví dụ:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

Khi `delegate="true"`, Webapp ClassLoader ưu tiên hỏi classloader cha trước. Cấu hình này có thể cần thiết trong một số ứng dụng phụ thuộc thư viện dùng chung của container, nhưng cũng có thể khiến ứng dụng nhận nhầm phiên bản thư viện ở tầng cha. Không bật thuộc tính này như một cách chữa lỗi chung; chỉ sử dụng khi đã xác định rõ lớp nào cần được nạp từ parent loader và đã kiểm thử toàn bộ ứng dụng.

### 1.3. Classloader của lớp và thread context classloader

`SomeType.class.getClassLoader()` cho biết classloader đã định nghĩa một lớp cụ thể. Trong khi đó, `Thread.currentThread().getContextClassLoader()` trả về thread context classloader (TCCL) của luồng hiện tại. Nhiều framework và cơ chế SPI dùng TCCL để tìm provider hoặc tài nguyên. Vì vậy, một thư viện có thể nạp được lớp của chính nó nhưng không tìm thấy provider khi TCCL đang trỏ đến loader không phù hợp.

Không nên tự ý thay đổi TCCL trong toàn bộ ứng dụng. Nếu framework yêu cầu thay đổi tạm thời, hãy lưu giá trị cũ, đặt loader cần dùng trong một phạm vi ngắn và khôi phục giá trị cũ trong `finally`.

## 2. Nhận diện lỗi qua thông báo của JVM

Hãy đọc loại exception hoặc error và dòng `Caused by` đầu tiên. Thông báo ngoài cùng đôi khi chỉ là hậu quả của lỗi xảy ra trước đó.

| Thông báo | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|
| `ClassNotFoundException` | Một thao tác nạp lớp theo tên không tìm thấy lớp. | Kiểm tra tên package, JAR runtime, dependency scope và classloader thực hiện thao tác. |
| `NoClassDefFoundError` | JVM cần một định nghĩa lớp nhưng không thể sử dụng nó tại runtime. | Tìm dependency bị thiếu; kiểm tra cả lỗi khởi tạo tĩnh trước đó như `ExceptionInInitializerError`. |
| `NoSuchMethodError` | Lớp đã được nạp nhưng không có method mà mã đang gọi. | So sánh phiên bản JAR lúc biên dịch với JAR thực tế lúc chạy. |
| `NoSuchFieldError` | Lớp runtime không có field mà mã đã biên dịch tham chiếu. | Kiểm tra JAR cũ, JAR trùng và dependency bị ghi đè. |
| `AbstractMethodError` | Lớp triển khai không cung cấp method mà runtime mong đợi. | Kiểm tra sự không tương thích giữa interface hoặc superclass và implementation. |
| `ClassCastException` với cùng tên lớp ở hai vế | Hai bản lớp cùng tên được định nghĩa bởi các classloader khác nhau. | In classloader và nguồn JAR của cả hai kiểu dữ liệu. |
| `LinkageError` hoặc `loader constraint violation` | JVM phát hiện định nghĩa hoặc quan hệ kiểu không tương thích giữa các loader. | Kiểm tra lớp trùng và kiểu dữ liệu đi qua ranh giới giữa container với ứng dụng. |
| `UnsupportedClassVersionError` | Bytecode được biên dịch bằng JDK mới hơn JDK đang chạy. | Đối chiếu target bytecode và `java -version` của tiến trình Tomcat. |
| `ServiceConfigurationError` | Không nạp được provider khai báo qua cơ chế service provider. | Kiểm tra `META-INF/services`, provider class và TCCL. |

Một lỗi `NoClassDefFoundError` không luôn có nghĩa là thiếu JAR. Nếu lớp đã gặp lỗi trong static initializer ở lần nạp đầu, những lần sử dụng tiếp theo có thể nhận `NoClassDefFoundError`. Hãy tìm lỗi đầu tiên trong log để tránh sửa nhầm dependency.

## 3. Quy trình chẩn đoán có thể lặp lại

### Bước 1: Ghi nhận đúng môi trường đang chạy

Trước khi thay đổi dependency, ghi lại:

- Phiên bản Tomcat và JDK của đúng tiến trình đang phục vụ request.
- Giá trị `CATALINA_HOME` và `CATALINA_BASE` của instance.
- Tên context, đường dẫn WAR và thời điểm triển khai.
- Stack trace đầy đủ, đặc biệt là lỗi `Caused by` xuất hiện đầu tiên.
- Phiên bản artifact được build và commit hoặc release đã tạo ra artifact đó.

Đừng chỉ dựa vào JDK trong terminal đang mở. Dịch vụ Tomcat chạy dưới Windows Service, systemd hoặc tài khoản riêng có thể dùng một JDK và một `CATALINA_BASE` khác.

Trên Windows, có thể xem thông tin phiên bản bằng `version.bat` trong thư mục `bin` của Tomcat. Trên Linux hoặc Unix, dùng `version.sh`. Đối chiếu kết quả với log khởi động của đúng instance.

### Bước 2: Xác định lớp lỗi và nơi mã yêu cầu lớp

Ghi lại tên đầy đủ của lớp trong stack trace, ví dụ `org.example.client.ApiClient`. Xác định thành phần gọi thao tác nạp lớp: mã ứng dụng, framework, driver JDBC, bộ nạp plugin hay container. Điều này giúp khoanh vùng classloader cần kiểm tra.

Thêm đoạn chẩn đoán tạm thời sau vào một điểm chạy được trong ứng dụng:

```java
import java.io.IOException;
import java.net.URL;
import java.security.CodeSource;
import java.util.Enumeration;

public final class ClasspathDiagnostics {
    private ClasspathDiagnostics() {
    }

    public static void printClass(Class<?> type) {
        ClassLoader definingLoader = type.getClassLoader();
        CodeSource codeSource = type.getProtectionDomain() == null
                ? null
                : type.getProtectionDomain().getCodeSource();

        System.out.println("Class: " + type.getName());
        System.out.println("Defining loader: " + definingLoader);
        System.out.println("Code source: "
                + (codeSource == null ? "unknown" : codeSource.getLocation()));

        for (ClassLoader loader = definingLoader;
                loader != null;
                loader = loader.getParent()) {
            System.out.println("Parent chain: " + loader);
        }
        System.out.println("Parent chain: bootstrap");
    }

    public static void printResources(String resourceName) throws IOException {
        ClassLoader loader = Thread.currentThread().getContextClassLoader();
        Enumeration<URL> resources = loader == null
                ? ClassLoader.getSystemResources(resourceName)
                : loader.getResources(resourceName);

        while (resources.hasMoreElements()) {
            System.out.println("Resource: " + resources.nextElement());
        }
    }
}
```

Gọi `printClass(ApiClient.class)` để xem loader và vị trí JAR đã cung cấp lớp. Gọi `printResources("META-INF/services/com.example.spi.ClientProvider")` để liệt kê các file service descriptor nhìn thấy qua TCCL. Đường dẫn `CodeSource` có thể không có đối với một số lớp nền tảng hoặc môi trường bảo mật; khi đó hãy kết hợp với log class loading của JVM.

Nếu nghi ngờ hai kiểu dữ liệu cùng tên đến từ loader khác nhau, in cả hai:

```java
System.out.println(left.getClass().getName());
System.out.println(left.getClass().getClassLoader());
System.out.println(right.getClass().getName());
System.out.println(right.getClass().getClassLoader());
```

Hai dòng tên giống nhau nhưng classloader khác nhau là bằng chứng quan trọng của lỗi định danh kiểu. Sau khi chẩn đoán xong, gỡ endpoint hoặc log tạm có thể làm lộ cấu trúc nội bộ của ứng dụng.

### Bước 3: Kiểm tra JAR trong các vùng triển khai

Kiểm tra các vị trí có thể cung cấp thư viện:

| Vị trí | Vai trò cần xem xét |
|---|---|
| `WEB-INF/classes` | Lớp và tài nguyên được đóng gói trực tiếp trong ứng dụng. |
| `WEB-INF/lib` | Dependency riêng của WAR. |
| `${CATALINA_BASE}/lib` | Thư viện dùng chung trong instance, tùy cấu hình loader. |
| `${CATALINA_HOME}/lib` | Thư viện của bản cài đặt Tomcat, tùy cấu hình loader và cách triển khai. |
| System classpath hoặc loader tùy chọn | Các vị trí bổ sung được cấu hình cho tiến trình. |

Đọc `conf/catalina.properties` của đúng `CATALINA_BASE` để xác nhận `common.loader`, `shared.loader` và `server.loader`. Đừng giả định mọi thư mục `lib` trên máy đều thuộc instance đang gặp lỗi.

Để xem một JAR có chứa lớp đang tìm hay không:

```powershell
jar tf .\WEB-INF\lib\example-client.jar | Select-String 'org/example/client/ApiClient.class'
```

Để tìm một lớp có mặt trong nhiều JAR thuộc `WEB-INF/lib`, có thể dùng PowerShell:

```powershell
$libDir = '.\WEB-INF\lib'
$owners = @{}

Get-ChildItem -LiteralPath $libDir -Filter '*.jar' -File | ForEach-Object {
    $jar = $_
    & jar tf $jar.FullName | ForEach-Object {
        $entry = $_.Trim()
        if ($entry.EndsWith('.class')) {
            if (-not $owners.ContainsKey($entry)) {
                $owners[$entry] = [System.Collections.Generic.List[string]]::new()
            }
            $owners[$entry].Add($jar.Name)
        }
    }
}

$owners.GetEnumerator() |
    Where-Object { $_.Value.Count -gt 1 } |
    Sort-Object Key |
    ForEach-Object {
        '{0} <- {1}' -f $_.Key, ($_.Value -join ', ')
    }
```

Script trên chỉ so sánh tên entry `.class` trong các JAR ở thư mục đã chỉ định. Hãy chạy riêng cho các vùng thư viện khác nếu cần, rồi so sánh kết quả. Lớp trùng chưa chắc là lỗi: điều cần xác định là bản nào được nạp và liệu các đối tượng của hai bản có đi qua cùng một ranh giới API hay không.

### Bước 4: Kiểm tra dependency tree lúc build

Với Maven:

```bash
mvn dependency:tree -Dverbose
mvn dependency:tree -Dincludes=org.example:example-client
```

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency example-client --configuration runtimeClasspath
```

Tìm dependency được kéo vào gián tiếp, nhiều phiên bản của cùng artifact, dependency bị đánh dấu `provided` hoặc `compileOnly` nhưng thực tế lại cần ở runtime, và thư viện bị đóng gói trùng trong WAR lẫn Tomcat `lib`. Dependency tree mô tả kết quả build; nó không chứng minh JAR nào đang được classloader của Tomcat chọn. Luôn đối chiếu với vị trí JAR và `CodeSource` tại runtime.

### Bước 5: Đối chiếu API và phiên bản tương thích

Kiểm tra ba lớp phiên bản: JDK dùng để biên dịch, JDK chạy Tomcat và phiên bản thư viện thực tế. Với lỗi `NoSuchMethodError`, hãy xem chữ ký method mà mã đã biên dịch yêu cầu và đối chiếu với class trong JAR runtime. Có thể dùng `javap`:

```bash
javap -classpath path/to/library.jar -public org.example.client.ApiClient
```

Một trường hợp đặc biệt thường gặp là chuyển đổi từ `javax.*` sang `jakarta.*`. Tomcat 9 sử dụng Servlet API thuộc namespace `javax.servlet`; Tomcat 10 trở lên sử dụng namespace `jakarta.servlet`. Ứng dụng biên dịch cho một namespace không thể chạy nguyên trạng trên container cung cấp namespace còn lại. Cần build hoặc chuyển đổi ứng dụng theo đúng thế hệ Servlet API, đồng thời bảo đảm thư viện phụ thuộc cũng tương thích.

## 4. Sửa xung đột theo quyền sở hữu thư viện

Trước khi sửa, xác định mỗi thư viện thuộc về ai: JVM, Tomcat hay ứng dụng. Mỗi loại nên có một nơi cung cấp rõ ràng.

| Loại thư viện | Vị trí thường phù hợp | Lưu ý |
|---|---|---|
| Java platform API | JDK | Không đóng gói lại các lớp thuộc nền tảng Java. |
| Servlet, JSP và API container | Tomcat | Đánh dấu dependency tương ứng là `provided` hoặc `compileOnly`; không đưa Servlet API vào `WEB-INF/lib`. |
| Thư viện nghiệp vụ chỉ dùng trong một WAR | `WEB-INF/lib` | Quản lý phiên bản qua Maven hoặc Gradle và đóng gói dependency runtime đầy đủ. |
| Thư viện thật sự dùng chung giữa nhiều ứng dụng | Vùng loader dùng chung đã cấu hình | Chốt một phiên bản tương thích cho mọi ứng dụng phụ thuộc; tránh giữ thêm bản khác trong từng WAR. |
| JDBC driver | Theo cách quản lý kết nối | Driver của connection pool do Tomcat quản lý thường phải nhìn thấy từ loader của pool; ứng dụng tự quản lý kết nối có thể đóng gói driver cùng WAR. |

### 4.1. Loại bỏ dependency bị đóng gói sai

Nếu ứng dụng chạy trên Tomcat 10.1 và dùng Jakarta Servlet API tương ứng, dependency API chỉ phục vụ biên dịch nên không được đóng gói vào WAR. Ví dụ Maven:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>${jakarta.servlet.version}</version>
    <scope>provided</scope>
</dependency>
```

Chọn phiên bản API khớp với phiên bản Tomcat mục tiêu. Với Tomcat 9, dùng API `javax.servlet` tương thích thay vì ví dụ Jakarta ở trên.

Nếu một dependency bắc cầu kéo theo bản thư viện không mong muốn, loại trừ dependency đó tại artifact đưa nó vào rồi khai báo phiên bản thống nhất ở cấp quản lý dependency. Ví dụ Maven:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>${legacy-client.version}</version>
    <exclusions>
        <exclusion>
            <groupId>org.example.shared</groupId>
            <artifactId>shared-api</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Sau đó khai báo một phiên bản `shared-api` đã được kiểm tra tương thích. Không loại trừ chỉ vì thấy artifact xuất hiện hai lần; cần xác nhận dependency nào thực sự cung cấp lớp mà ứng dụng cần.

### 4.2. Giữ thư viện dùng chung ở một tầng

Nếu nhiều ứng dụng cần cùng một thư viện ở Common ClassLoader, đặt một phiên bản được kiểm soát trong vùng dùng chung và loại bản trùng khỏi từng WAR. Cách làm này yêu cầu các ứng dụng tương thích với cùng phiên bản. Nếu ứng dụng A cần phiên bản mới còn ứng dụng B cần phiên bản cũ, đóng gói riêng trong từng WAR thường an toàn hơn việc ép cả hai dùng một bản chung.

Không đặt tùy tiện mọi dependency vào `CATALINA_HOME/lib`. Một thư viện được đưa lên loader cha có thể ảnh hưởng đến tất cả ứng dụng con, thay đổi thứ tự nạp lớp và làm mất khả năng cô lập phiên bản. Đặc biệt, không đưa một bản Servlet API vào `lib` để chữa lỗi ứng dụng; Tomcat phải là nơi cung cấp API container phù hợp với chính phiên bản Tomcat đó.

### 4.3. Xử lý service provider và tài nguyên trùng

Một số thư viện tìm implementation qua `ServiceLoader` và các file `META-INF/services/*`. Nhiều JAR có thể cùng khai báo provider cho một SPI. Khi đó cần kiểm tra:

- Provider class có tồn tại và tương thích với phiên bản SPI không.
- TCCL tại thời điểm gọi `ServiceLoader` có nhìn thấy provider không.
- Có nhiều phiên bản provider hoặc API bị đặt ở các loader khác nhau không.
- Công cụ đóng gói có giữ hoặc gộp đúng các file service descriptor không.

Các tài nguyên như `META-INF/web-fragment.xml`, file TLD và cấu hình logging cũng có thể xuất hiện trong nhiều JAR. Hãy kiểm tra log quét JAR của Tomcat và tài liệu của framework liên quan. Quy tắc thứ tự web fragment chỉ giải quyết thứ tự fragment trong phạm vi được định nghĩa; nó không thay thế việc sửa xung đột classpath.

## 5. Ví dụ xử lý các tình huống thường gặp

### Tình huống A: `ClassCastException` dù hai kiểu có cùng tên

Log hiển thị:

```text
com.example.model.User cannot be cast to com.example.model.User
```

Ứng dụng đang nhận một `User` được tạo từ thư viện ở tầng Common, sau đó ép kiểu sang `User` được đóng gói trong `WEB-INF/lib`. Tên lớp giống nhau nhưng classloader định nghĩa khác nhau nên JVM coi chúng là hai kiểu riêng.

Cách xử lý:

1. In classloader và `CodeSource` của cả hai kiểu.
2. Tìm JAR chứa `com/example/model/User.class` ở vùng dùng chung và trong WAR.
3. Chọn một nơi sở hữu kiểu dữ liệu này. Nếu đây là API dùng chung, mọi phía phải dùng cùng một định nghĩa có thể nhìn thấy qua cùng loader.
4. Nếu hai ứng dụng cần phiên bản riêng, tránh truyền trực tiếp đối tượng của lớp nội bộ qua ranh giới loader; dùng API ổn định hoặc chuyển dữ liệu qua DTO/interface được đặt ở tầng chung phù hợp.

### Tình huống B: `NoSuchMethodError` sau khi triển khai

Ứng dụng được biên dịch với phiên bản mới của `example-client`, nhưng Tomcat lại nạp bản cũ từ `CATALINA_BASE/lib`. Build thành công vì dependency lúc biên dịch có method đó; runtime thất bại vì class được chọn không có method.

Cách xử lý:

1. Dùng `CodeSource` xác định JAR đang cung cấp lớp.
2. So sánh dependency tree với nội dung WAR và thư mục `lib` của instance.
3. Quyết định thư viện thuộc ứng dụng hay container.
4. Gỡ bản cũ khỏi đúng vị trí sở hữu, đồng bộ phiên bản và triển khai lại artifact mới.
5. Kiểm tra lại nguồn JAR sau khi khởi động; không coi việc server hết báo lỗi ngay sau khi xóa file là bằng chứng đầy đủ.

### Tình huống C: `ClassNotFoundException: javax.servlet...` trên Tomcat 10

Ứng dụng được biên dịch cho namespace `javax.servlet` nhưng triển khai lên Tomcat 10 trở lên, nơi Servlet API dùng namespace `jakarta.servlet`. Việc thêm một JAR `javax.servlet-api` vào `WEB-INF/lib` không biến ứng dụng thành ứng dụng Jakarta và có thể tạo thêm xung đột API.

Cách xử lý là dùng phiên bản ứng dụng hoặc quy trình chuyển đổi tương thích với Jakarta, cập nhật các thư viện phụ thuộc liên quan, build lại WAR và triển khai lên đúng thế hệ Tomcat. Nếu cần duy trì ứng dụng `javax.servlet`, hãy chạy nó trên container tương thích với namespace đó trong thời gian chuyển đổi.

### Tình huống D: Ứng dụng chỉ lỗi sau nhiều lần redeploy

Lần triển khai đầu chạy bình thường nhưng các lần redeploy sau xuất hiện lỗi kiểu dữ liệu, thread cũ hoặc cảnh báo ứng dụng cũ chưa được thu hồi. Nguyên nhân có thể là code của web application còn được tham chiếu sau khi Webapp ClassLoader đáng lẽ phải bị hủy.

Các nguồn tham chiếu phổ biến gồm:

- Thread do ứng dụng tự tạo nhưng không dừng khi undeploy.
- `ThreadLocal` giữ đối tượng thuộc classloader cũ.
- Static registry, callback, timer hoặc executor giữ lớp của ứng dụng.
- JDBC driver hoặc logging framework được đăng ký toàn cục nhưng không được dọn đúng vòng đời.
- Framework giữ cache hoặc listener tham chiếu đến lớp đã undeploy.

Đặt việc giải phóng tài nguyên trong vòng đời ứng dụng, thường qua `ServletContextListener.contextDestroyed`. Dừng executor, hủy timer, gỡ listener, xóa `ThreadLocal` trên các luồng do ứng dụng quản lý và đóng tài nguyên mà ứng dụng sở hữu. Không dừng tùy tiện thread do Tomcat hoặc ứng dụng khác quản lý.

Ví dụ với executor do ứng dụng tạo:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class ExecutorCleanupListener implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(4);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) {
            return;
        }

        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Ví dụ dùng `jakarta.servlet` cho Tomcat 10 trở lên; với Tomcat 9, thay hai import Servlet bằng namespace `javax.servlet` tương ứng. Trong ứng dụng thực tế, chọn kích thước pool theo tải và giới hạn tài nguyên, đồng thời đăng ký listener theo cách ứng dụng đang quản lý component. Với ứng dụng dùng Spring hoặc framework khác, ưu tiên lifecycle hook và cơ chế quản lý task của framework thay vì tạo thêm listener trùng lặp.

## 6. Làm sạch và triển khai lại an toàn

Sau khi sửa dependency, cần bảo đảm Tomcat thực sự chạy artifact mới. Một quy trình triển khai có kiểm soát:

1. Build WAR mới từ dependency đã được chốt phiên bản; lưu checksum hoặc mã build để nhận diện artifact.
2. Dừng hoặc undeploy đúng context theo quy trình vận hành của hệ thống.
3. Xác nhận không còn tiến trình hoặc instance khác phục vụ cùng context bằng artifact cũ.
4. Thay WAR và thư mục ứng dụng đã bung tương ứng. Chỉ xóa cache `work` của đúng host/context khi cần làm mới JSP hoặc dữ liệu biên dịch của context đó.
5. Khởi động hoặc deploy lại, theo dõi log từ đầu quá trình khởi động và lần request đầu tiên.
6. Dùng endpoint kiểm tra nội bộ hoặc log chẩn đoán để xác nhận lớp đang đến từ JAR mong muốn.

Không xóa toàn bộ `CATALINA_BASE`, `CATALINA_HOME/lib` hoặc thư mục `work` dùng chung chỉ để thử vận may. Những thư mục đó có thể chứa dữ liệu của các ứng dụng khác hoặc cấu hình cần thiết. Nếu có nhiều instance Tomcat, phải xác nhận đúng `CATALINA_BASE` trước khi thay WAR hoặc dọn cache.

## 7. Checklist xác minh sau khi sửa

- [ ] Tomcat và JDK runtime đúng với phiên bản đã dùng để kiểm thử artifact.
- [ ] Không đóng gói Servlet/JSP API hoặc lớp nền tảng mà container cung cấp.
- [ ] Mỗi dependency quan trọng có phiên bản runtime được xác định rõ.
- [ ] Không còn bản thư viện cũ ở Common ClassLoader ghi đè hoặc xung đột với bản ứng dụng.
- [ ] Các kiểu dữ liệu đi qua ranh giới module hoặc ứng dụng được định nghĩa nhất quán.
- [ ] Service provider và tài nguyên cấu hình được tìm thấy từ TCCL phù hợp.
- [ ] WAR mới được triển khai vào đúng instance và context.
- [ ] Ứng dụng khởi động, xử lý request đại diện và thực hiện các luồng tích hợp quan trọng.
- [ ] Có thể undeploy/redeploy theo quy trình mà không để lại thread hoặc tham chiếu của classloader cũ.

Nên kiểm tra tối thiểu một lần khởi động sạch và một chu kỳ redeploy trong môi trường gần production. Nếu lỗi chỉ xuất hiện dưới tải hoặc sau nhiều lần redeploy, bổ sung kiểm tra theo đúng điều kiện tái hiện thay vì kết luận từ một lần khởi động thành công.

## 8. Nguyên tắc vận hành lâu dài

Giữ dependency được khai báo và khóa phiên bản trong hệ thống build; tránh chép JAR thủ công vào nhiều thư mục. Quản lý thư viện dùng chung như một thành phần nền tảng có chủ sở hữu, phiên bản và lịch kiểm thử rõ ràng. Khi nâng Tomcat hoặc JDK, kiểm tra lại namespace Servlet, bytecode target, driver JDBC, framework và các API container.

Khi gặp lỗi classloading, hãy đi từ bằng chứng runtime: tên lớp, classloader định nghĩa, vị trí JAR, phiên bản JAR và luồng gọi đã yêu cầu lớp. Sau khi xác định được bản thư viện thực sự được nạp, việc chọn nơi đặt dependency và sửa cấu hình sẽ có cơ sở rõ ràng hơn, đồng thời giảm nguy cơ tạo thêm xung đột cho các ứng dụng khác trên cùng Tomcat.
