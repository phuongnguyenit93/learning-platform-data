# Phân biệt JAR thư viện với JAR thực thi Spring Boot chứa cấu trúc lồng

## 1. Vì sao hai tệp cùng đuôi .jar nhưng không dùng thay nhau được?

Trong hệ sinh thái JVM, cả thư viện Java và ứng dụng Spring Boot đều có thể được đóng gói thành tệp **JAR**. Tuy nhiên, JAR thư viện thường đặt class và resource ở gốc archive để JVM, Maven hoặc Gradle đưa nó vào classpath. Một **Spring Boot executable JAR** thường có cấu trúc đóng gói lồng: class ứng dụng nằm trong `BOOT-INF/classes`, còn dependency JAR nằm trong `BOOT-INF/lib`.

Ví dụ:

~~~text
orders-api-1.0.0.jar       JAR thư viện để dự án khác sử dụng
orders-service-1.0.0.jar   JAR thực thi để khởi chạy ứng dụng
~~~

Đuôi `.jar` chỉ cho biết đây là archive theo định dạng JAR/ZIP. **Tên file và phần mở rộng không cho biết nó có phải thư viện classpath thông thường hay không.** Cần xem cấu trúc bên trong, manifest, cách đóng gói và mục đích sử dụng.

Chủ đề thuộc chương **Chuẩn bị thư viện** của module DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL. Khi chuẩn bị thư viện JVM để xuất bản, nhóm cần tạo artifact mà Maven/Gradle của dự án tiêu thụ có thể resolve đúng class, resource, metadata và dependency. Nếu vô tình xuất bản JAR thực thi Spring Boot chứa cấu trúc lồng làm dependency, người dùng có thể tải được tệp nhưng không nhìn thấy class mà họ cần trên compile/runtime classpath.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện layout của JAR thư viện thông thường và executable JAR do Spring Boot đóng gói.
2. Giải thích vai trò của `BOOT-INF/classes`, `BOOT-INF/lib` và Spring Boot Loader.
3. Phân biệt `Main-Class` với `Start-Class` trong manifest của executable JAR.
4. Cấu hình Maven/Gradle tạo đúng artifact cho module thư viện và module ứng dụng.
5. Kiểm tra archive trước khi phát hành để tránh dùng nhầm JAR thực thi làm thư viện dependency.

## 2. JAR thư viện thông thường có cấu trúc gì?

Một JAR thư viện Java thường đặt các class đã biên dịch theo đúng package ngay dưới gốc archive. Ví dụ thư viện `orders-api`:

~~~text
orders-api-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/
│   └── example/
│       └── orders/
│           ├── api/
│           │   └── OrderClient.class
│           └── model/
│               └── Order.class
└── META-INF/services/
    └── com.example.orders.spi.OrderProvider
~~~

Đây là layout minh họa; `META-INF/services` chỉ xuất hiện nếu thư viện sử dụng Java Service Provider Interface. Các package và resource khác tùy mã nguồn thực tế.

Điểm quan trọng là đường dẫn class bắt đầu trực tiếp bằng `com/example/...`. Khi JAR nằm trên classpath, classloader chuẩn của JVM có thể tìm class theo tên đầy đủ như `com.example.orders.api.OrderClient`.

Một JAR thư viện thường có các đặc điểm:

- Chứa class và resource của chính thư viện ở cấp gốc archive.
- Không cần có entry point `main()` để người dùng sử dụng API.
- Có thể chứa manifest cơ bản, metadata dịch vụ, tài nguyên cấu hình hoặc thông tin build.
- Thông thường **không nhúng tất cả dependency JAR** vào trong một archive; dependency được mô tả trong POM hoặc metadata module để Maven/Gradle resolve riêng.
- Có thể được ứng dụng Java, ứng dụng Spring Boot hoặc một thư viện khác khai báo làm dependency.

### Dependency nằm trong metadata, không nhất thiết nằm trong JAR

Ví dụ POM của thư viện:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>orders-api</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
        </dependency>
    </dependencies>
</project>
~~~

POM mô tả dependency để Maven resolve thư viện cần thiết cho consumer. Vì thế, một JAR thư viện có thể nhỏ gọn, trong khi ứng dụng sử dụng nó vẫn nhận được dependency gián tiếp theo metadata.

## 3. Executable JAR của Spring Boot có cấu trúc lồng ra sao?

Spring Boot có thể tạo **executable archive** để chạy ứng dụng bằng `java -jar`. Để chứa ứng dụng và dependency trong cùng một tệp, archive thường có cấu trúc tương tự:

~~~text
orders-service-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/
│   └── ... các lớp launcher
└── BOOT-INF/
    ├── classes/
    │   └── com/example/orders/OrdersApplication.class
    ├── lib/
    │   ├── spring-boot-*.jar
    │   ├── spring-context-*.jar
    │   └── orders-api-1.0.0.jar
    ├── classpath.idx
    └── layers.idx
~~~

Đây là layout khái niệm. Các entry tùy chọn như `classpath.idx` và `layers.idx` phụ thuộc phiên bản Spring Boot và cấu hình build. Đường dẫn lớp launcher cũng thay đổi giữa các thế hệ Spring Boot; không nên viết script phụ thuộc cứng vào một tên lớp launcher khi chưa biết phiên bản.

Ba vùng cần nhận diện:

- **Spring Boot Loader:** cung cấp launcher và cơ chế classloader hiểu cấu trúc archive lồng.
- **`BOOT-INF/classes`:** chứa class và resource của ứng dụng, không nằm ở gốc archive như JAR thư viện thông thường.
- **`BOOT-INF/lib`:** chứa các dependency JAR được đóng gói lồng để ứng dụng tự khởi chạy.

Nhờ launcher, Spring Boot có thể tìm lớp ứng dụng và dependency bên trong archive rồi khởi chạy. Đây là cách đóng gói thuận tiện để phân phối một ứng dụng độc lập, không cần yêu cầu người dùng tự chuẩn bị toàn bộ classpath.

## 4. Manifest: Main-Class và Start-Class

Executable JAR Spring Boot thường có manifest với hai thông tin quan trọng:

~~~text
Manifest-Version: 1.0
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: com.example.orders.OrdersApplication
~~~

Ví dụ trên minh họa một kiểu launcher ở các phiên bản Spring Boot mới; tên lớp cụ thể phụ thuộc phiên bản. Ý nghĩa:

- **`Main-Class`** chỉ ra lớp launcher mà JVM gọi khi thực hiện `java -jar`.
- **`Start-Class`** chỉ ra lớp ứng dụng có phương thức `main()` mà launcher sẽ khởi chạy sau khi thiết lập khả năng nạp class và dependency lồng.

Với JAR thư viện, manifest có thể chỉ chứa phiên bản manifest hoặc metadata khác; nó không bắt buộc phải có `Main-Class`. Ngược lại, chỉ có `Main-Class` không tự biến một JAR thành Spring Boot executable archive: layout và khả năng nạp dependency mới quyết định cách đóng gói vận hành.

## 5. Vì sao executable JAR không phải dependency JAR thông thường?

Classloader Java tiêu chuẩn có thể tìm class ở đường dẫn package nằm trong archive. Ví dụ, nếu JAR có:

~~~text
com/example/orders/api/OrderClient.class
~~~

thì class có thể được tìm thấy khi JAR nằm trên classpath.

Nhưng với executable JAR Spring Boot, class ứng dụng nằm ở:

~~~text
BOOT-INF/classes/com/example/orders/OrdersApplication.class
~~~

và dependency nằm bên trong:

~~~text
BOOT-INF/lib/orders-api-1.0.0.jar
~~~

Classloader thông thường **không tự động đệ quy vào JAR lồng** và không coi `BOOT-INF/classes` là gốc classpath của một thư viện bình thường. Spring Boot Loader xử lý riêng các vị trí đó khi chạy executable archive.

Vì vậy:

- `java -jar orders-service-1.0.0.jar` có thể chạy đúng nhờ Spring Boot Loader.
- Thêm chính tệp executable đó làm dependency Maven/Gradle thông thường không đảm bảo consumer truy cập được `com.example.orders.OrdersApplication` hay các API trong `BOOT-INF/lib`.
- Việc Maven/Gradle tải artifact thành công chỉ xác nhận tọa độ và repository resolve được tệp; không xác nhận cấu trúc JAR phù hợp để compile như thư viện.

**Một executable JAR có thể chạy được nhưng vẫn là một dependency không phù hợp với classpath thông thường.**

## 6. So sánh hai loại artifact

| Tiêu chí | JAR thư viện | Spring Boot executable JAR |
| --- | --- | --- |
| Mục tiêu | Cung cấp API, class, resource cho dự án khác | Chạy một ứng dụng hoàn chỉnh |
| Class ứng dụng/thư viện | Ở gốc archive theo package | Trong `BOOT-INF/classes` |
| Dependency | Khai báo trong POM/Gradle metadata, resolve riêng | Thường được đóng gói trong `BOOT-INF/lib` |
| Launcher | Không bắt buộc | Có Spring Boot Loader và manifest phù hợp |
| `java -jar` | Chỉ chạy nếu JAR có entry point và cấu hình phù hợp | Là cách chạy thông dụng |
| Dùng làm dependency thông thường | Có, nếu artifact và metadata đúng | Không nên dùng trực tiếp như thư viện classpath |
| Cách kiểm tra | Xem package ở gốc, POM và API | Xem BOOT-INF, manifest và thử khởi chạy |

Đuôi file, tên artifact hoặc việc nó có phải file ZIP hợp lệ **không đủ** để phân biệt. Hãy kiểm tra cấu trúc archive và mục tiêu phát hành.

## 7. Chuẩn bị dự án: tách module thư viện khỏi module ứng dụng

Một thiết kế rõ ràng thường tách code dùng chung thành module thư viện, còn module ứng dụng chịu trách nhiệm khởi chạy Spring Boot.

Ví dụ cấu trúc multi-module:

~~~text
orders-platform/
├── pom.xml
├── orders-api/
│   ├── pom.xml
│   └── src/main/java/com/example/orders/api/...
└── orders-service/
    ├── pom.xml
    └── src/main/java/com/example/orders/OrdersApplication.java
~~~

Root POM đóng vai trò aggregator:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>orders-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <modules>
        <module>orders-api</module>
        <module>orders-service</module>
    </modules>
</project>
~~~

Module `orders-api` tạo JAR thư viện bình thường. Module `orders-service` phụ thuộc vào API đó và áp dụng Spring Boot plugin để tạo executable JAR. Cách tổ chức này giúp các dự án khác tiêu thụ `orders-api` mà không phải kéo theo launcher hoặc cấu trúc runtime của ứng dụng.

### POM của module thư viện

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>orders-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>orders-api</artifactId>
    <packaging>jar</packaging>
</project>
~~~

Module này không cần áp dụng Spring Boot repackage. Khi phát hành lên Maven Central, cần bổ sung metadata POM, thông tin SCM/giấy phép, sources/Javadoc, chữ ký và cấu hình publisher theo yêu cầu.

### POM của module ứng dụng

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>orders-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>orders-service</artifactId>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>orders-api</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

POM chỉ minh họa mối quan hệ module; trong dự án thực tế cần quản lý version plugin và dependency Spring Boot theo BOM/parent phù hợp. Plugin repackage chỉ áp dụng cho module ứng dụng có entry point.

## 8. Maven Spring Boot repackage và classifier

Spring Boot Maven Plugin có goal `repackage` để biến archive ứng dụng thành executable archive. Theo cấu hình thông thường, archive được repackaged có thể thay thế artifact chính; bản gốc được giữ lại với hậu tố `.original` trong thư mục build.

Nếu cần giữ cả JAR thường và JAR thực thi trong cùng module, có thể gắn classifier cho bản executable:

~~~xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <configuration>
        <classifier>exec</classifier>
    </configuration>
</plugin>
~~~

Với cấu hình classifier, artifact repackaged được đính kèm dưới classifier `exec`, còn artifact JAR ban đầu giữ vai trò artifact chính. Ví dụ đầu ra có thể tương tự:

~~~text
orders-service-1.0.0.jar
orders-service-1.0.0-exec.jar
~~~

Tên thực tế tùy artifactId, version, classifier và cấu hình build. Đây là lựa chọn hữu ích khi có lý do rõ ràng để phân phối cả archive classpath thông thường và executable archive. Tuy nhiên, **không nên mặc định JAR chính của một module ứng dụng là thư viện API**; nếu có code dùng chung, module thư viện riêng vẫn dễ hiểu và dễ bảo trì hơn.

## 9. Cấu hình Gradle: java-library cho thư viện, Spring Boot cho ứng dụng

Với Gradle, module thư viện có thể sử dụng plugin `java-library`:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("org.slf4j:slf4j-api:2.0.16")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.2")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

Đoạn mã dùng Kotlin DSL. `api` dành cho dependency có API cần lộ ra compile classpath của consumer; `implementation` dành cho dependency phục vụ triển khai nội bộ. Plugin `maven-publish` và publication từ component Java tạo metadata xuất bản theo cấu hình repository được khai báo riêng. Đây là ví dụ về cấu trúc thư viện; phát hành lên Maven Central vẫn cần tích hợp quy trình Central Publisher Portal và các yêu cầu chữ ký/metadata.

Module ứng dụng Spring Boot sử dụng plugin Spring Boot và Java:

~~~kotlin
plugins {
    java
    id("org.springframework.boot")
}

dependencies {
    implementation(project(":orders-api"))
    implementation("org.springframework.boot:spring-boot-starter")
}
~~~

Ví dụ giả định phiên bản plugin Spring Boot đã được quản lý ở cấu hình plugin cấp settings/root. Task `bootJar` tạo executable archive; task `jar` là đầu ra JAR Java thông thường. Trạng thái mặc định và cách cấu hình hai task có thể khác theo plugin/phiên bản và cấu hình dự án, nên cần xem task thực tế trước khi dựa vào tên tệp.

Nếu thật sự cần cả hai loại archive:

~~~kotlin
tasks.jar {
    enabled = true
}

tasks.bootJar {
    archiveClassifier.set("exec")
}
~~~

Đoạn cấu hình minh họa ý định giữ JAR thường và đặt classifier cho executable JAR. Hãy xác minh kết quả task với phiên bản Spring Boot Gradle Plugin đang dùng, đặc biệt nếu dự án đã tùy chỉnh classifier hoặc trạng thái task.

## 10. Kiểm tra cấu trúc JAR trước khi phát hành

Không nên chỉ dựa vào việc build thành công hoặc tên file. Dùng JDK để liệt kê nội dung archive:

~~~bash
jar tf build/libs/orders-api-1.0.0.jar
jar tf build/libs/orders-service-1.0.0-exec.jar
~~~

Đường dẫn đầu ra tùy build tool. Với Maven thường là `target/`, còn Gradle thường là `build/libs/`.

| Kiểm tra | JAR thư viện | Spring Boot executable JAR |
| --- | --- | --- |
| Package class chính | `com/example/...class` ở gốc | `BOOT-INF/classes/com/example/...class` |
| Dependency JAR | Thường không nhúng trong archive | Thường có dưới `BOOT-INF/lib/` |
| Boot Loader | Không cần | Có lớp launcher phù hợp |
| Manifest | Có thể chỉ là manifest cơ bản | Có `Main-Class` và `Start-Class` theo cấu hình Boot |
| Thử `java -jar` | Không phải yêu cầu đối với library | Là phép thử khởi chạy thông dụng |

Có thể đọc manifest bằng cách giải nén entry `META-INF/MANIFEST.MF` trong một thư mục tạm rồi mở tệp. Ví dụ dùng công cụ JDK:

~~~bash
jar xf build/libs/orders-service-1.0.0-exec.jar META-INF/MANIFEST.MF
~~~

Lệnh này tạo tệp manifest trong thư mục hiện tại; nên chạy trong thư mục tạm để tránh ghi đè dữ liệu dự án. Đối chiếu `Main-Class` và `Start-Class` với phiên bản Spring Boot đang dùng.

Đối với executable archive, chạy thử:

~~~bash
java -jar build/libs/orders-service-1.0.0-exec.jar
~~~

Kiểm tra log khởi động và health check phù hợp. Với thư viện, kiểm chứng bằng cách đưa JAR vào một **consumer project** và import class public từ package gốc; build và test consumer sẽ phát hiện trường hợp archive tải được nhưng không expose class đúng cách.

### Câu hỏi khi đọc cấu trúc

- Nếu thấy `BOOT-INF/classes`, đó là dấu hiệu archive theo layout executable Spring Boot.
- Nếu thấy nhiều dependency JAR dưới `BOOT-INF/lib`, chúng đang được đóng gói lồng để launcher xử lý.
- Nếu không có `BOOT-INF` và class ở gốc theo package, đó là hình dạng thường gặp của library JAR.
- Nếu JAR không có `BOOT-INF` nhưng có `Main-Class`, nó có thể là executable JAR kiểu khác; không nên chỉ dựa vào manifest để kết luận đó là thư viện hay Boot archive.

## 11. Những lỗi đóng gói và tiêu thụ thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Consumer tải dependency thành công nhưng không import được class | Class nằm trong `BOOT-INF/classes` thay vì gốc archive | Xuất bản library JAR riêng từ module thư viện |
| Chạy `java -jar app.jar` thành công nhưng compile consumer thất bại | Executable archive dùng Boot Loader để chạy, không phải classpath library chuẩn | Tách API/logic dùng chung thành module Java library |
| JAR có class nhưng thiếu dependency lúc runtime | POM/Gradle metadata không khai báo dependency cần thiết | Khai báo dependency và scope phù hợp |
| Thư viện kéo theo quá nhiều dependency compile | Dùng `api`/scope công khai quá rộng | Chuyển dependency nội bộ sang `implementation`/scope phù hợp |
| Repackage làm mất artifact JAR gốc mong muốn | Plugin thay artifact chính bằng executable archive | Dùng classifier khi cần cả hai, hoặc tách module |
| Upload thành công nhưng người dùng tải nhầm archive | Cùng GAV/classifier hoặc tên file gây nhầm lẫn | Kiểm tra POM, classifier, archive và hướng dẫn consumer |
| JAR thực thi chạy trên máy phát triển nhưng lỗi trong môi trường khác | Runtime JDK, profile hoặc cấu hình ngoài archive khác nhau | Kiểm tra toolchain, cấu hình runtime và thử trong môi trường mục tiêu |

### Vì sao không nên nhúng toàn bộ dependency vào library JAR?

Một thư viện Maven thông thường nên mô tả dependency trong POM. Nếu tự giải nén dependency rồi ghép class vào cùng JAR, có thể xảy ra:

- Trùng class hoặc resource giữa các thư viện.
- Mất metadata, chữ ký hoặc nội dung service loader.
- Khó xác định version dependency thực sự được sử dụng.
- Tạo một artifact không còn phản ánh đúng dependency graph mà Maven/Gradle quản lý.

Có kỹ thuật tạo shaded/uber JAR cho mục tiêu phân phối cụ thể, nhưng đó là lựa chọn đóng gói riêng, cần quản lý relocation và metadata cẩn thận. Nó không đồng nghĩa với cấu trúc nested executable JAR của Spring Boot và không nên được dùng thay library JAR một cách vô thức.

## 12. Quy trình chuẩn bị và kiểm chứng artifact

Với một thư viện JVM dự định phát hành trên Maven Central, quy trình có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Xác định code dùng chung và entry point ứng dụng"] --> B{"Artifact cần phát hành là gì?"}
    B -->|Thư viện| C["Build JAR class ở gốc + POM metadata"]
    B -->|Ứng dụng Spring Boot| D["Build executable JAR với BOOT-INF"]
    C --> E["Kiểm tra archive và dependency metadata"]
    D --> F["Kiểm tra launcher, manifest và java -jar"]
    E --> G["Consumer Maven/Gradle độc lập import API"]
    G --> H["Chuẩn bị sources/Javadoc, chữ ký và release metadata"]
    H --> I["Central Publisher Portal: upload, validate, publish"]
    I --> J["Consumer sạch resolve đúng GAV từ Maven Central"]
~~~

Không phải mọi executable application đều cần xuất bản như thư viện dependency. Nếu mục tiêu là cung cấp API tái sử dụng, hãy phát hành **module library** với tọa độ và metadata riêng. Nếu cần phân phối ứng dụng chạy độc lập, dùng executable archive và hướng dẫn chạy/triển khai tương ứng.

### Checklist trước khi giao artifact

- [ ] Đã xác định rõ artifact là library hay application executable.
- [ ] Library JAR có class/resource ở gốc theo package.
- [ ] POM hoặc Gradle publication mô tả dependency đúng với API/runtime.
- [ ] Executable Spring Boot JAR có layout lồng, launcher và manifest phù hợp.
- [ ] Không dùng nhầm executable archive làm dependency classpath thông thường.
- [ ] Đã kiểm tra GAV, classifier và tên file trong thư mục build.
- [ ] Consumer test đã resolve và sử dụng API nếu artifact là thư viện.
- [ ] Đã chuẩn bị metadata, sources/Javadoc và chữ ký theo yêu cầu phát hành.
- [ ] Sau publish, một consumer độc lập đã kiểm tra đúng GAV từ repository mục tiêu.

## 13. Bài tập tự kiểm tra

**Câu 1.** Hai file đều có đuôi `.jar`. Dấu hiệu nào giúp nhận diện executable Spring Boot JAR?

*Gợi ý:* Tìm `BOOT-INF/classes`, `BOOT-INF/lib`, lớp Boot Loader và manifest có launcher.

**Câu 2.** Vì sao ứng dụng có thể chạy được bằng `java -jar app.jar` nhưng một ứng dụng khác không import được class trong cùng JAR đó?

*Gợi ý:* Boot Loader hiểu cấu trúc nested archive, trong khi classloader chuẩn không tự động coi `BOOT-INF/classes` và JAR bên trong `BOOT-INF/lib` là classpath dependency thông thường.

**Câu 3.** Một nhóm muốn hai dự án cùng dùng class `OrderClient`. Nên đặt class ở module nào?

*Gợi ý:* Tách thành module thư viện, tạo JAR với package ở gốc và metadata dependency rõ ràng. Module ứng dụng Spring Boot chỉ phụ thuộc vào library đó.

**Câu 4.** Maven Spring Boot Plugin repackage artifact chính, nhưng nhóm cần giữ cả JAR gốc và executable JAR. Có thể làm gì?

*Gợi ý:* Dùng classifier cho archive repackaged hoặc tách module; kiểm tra tên artifact và classifier trước khi publish.

**Câu 5.** Một JAR có `Main-Class` nhưng không có `BOOT-INF`. Có thể kết luận đó là library JAR không?

*Gợi ý:* Không. Nó có thể là executable JAR kiểu thông thường. Phải xem package class, dependency, mục tiêu đóng gói và cách consumer sử dụng.

**Câu 6.** Nếu consumer tải được artifact từ Maven Central nhưng không import được API, cần kiểm tra gì trước?

*Gợi ý:* Kiểm tra nội dung JAR, đường dẫn package, classifier, POM và xem artifact có phải executable Boot archive bị dùng nhầm hay không.

## 14. Tài liệu chính thức để tra cứu

- Spring Boot Reference — Packaging Executable Archives: https://docs.spring.io/spring-boot/reference/packaging/index.html
- Spring Boot Maven Plugin — Repackage: https://docs.spring.io/spring-boot/maven-plugin/packaging.html
- Spring Boot Gradle Plugin — Packaging Executable Archives: https://docs.spring.io/spring-boot/gradle-plugin/packaging.html
- Apache Maven — Introduction to the POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Gradle User Manual — The Java Library Plugin: https://docs.gradle.org/current/userguide/java_library_plugin.html
- Gradle User Manual — The Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/

**Điều cần ghi nhớ:** Library JAR đặt class và resource ở gốc archive để dự án khác dùng trên classpath; executable Spring Boot JAR đặt class trong `BOOT-INF/classes` và dependency trong `BOOT-INF/lib` để Spring Boot Loader khởi chạy. Hãy tách module thư viện và module ứng dụng khi cần tái sử dụng code, rồi kiểm tra cấu trúc archive, POM và consumer thực tế trước khi phát hành.
